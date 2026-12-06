# Phân biệt class histogram, heap dump, thread dump và bản ghi JFR

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Chọn đúng công cụ khi cần điều tra memory growth, object retention, thread blocking, deadlock, CPU spike hoặc GC latency.
- Phân biệt class histogram, heap dump, thread dump và Java Flight Recorder (JFR) theo loại dữ liệu, độ sâu và chi phí thu thập.
- Dùng `jcmd` để lấy histogram, heap dump, thread dump và tạo/kiểm tra/dừng JFR recording.
- Đọc histogram theo số instance và shallow bytes mà không nhầm với retained heap.
- Dùng heap dump để lần theo dominator, retained size và GC roots.
- Đọc thread dump để tìm trạng thái thread, stack, monitor owner, lock cycle và dấu hiệu thread pool bị nghẽn.
- Dùng JFR để xem timeline của CPU, allocation, GC, thread scheduling, lock contention và exception theo event được bật.
- Lập thứ tự thu thập bằng chứng phù hợp với mức độ ảnh hưởng tới production.
- Bảo vệ dump và recording vì chúng có thể chứa dữ liệu nhạy cảm của ứng dụng.

## 1. Bốn loại bằng chứng trả lời bốn nhóm câu hỏi

Khi một Java service có vấn đề, không có một artifact duy nhất giải thích được mọi nguyên nhân. Mỗi công cụ quan sát một lát cắt khác nhau của JVM:

| Artifact | Dữ liệu chính | Câu hỏi phù hợp |
|---|---|---|
| Class histogram | Số instance và shallow bytes theo class tại một thời điểm | Class nào đang chiếm nhiều object hoặc shallow heap? |
| Heap dump | Object graph, reference, GC roots, dominator và retained heap | Vì sao object vẫn còn reachable và vùng heap nào sẽ được giải phóng nếu bỏ một root? |
| Thread dump | Thread state, Java stack, monitor/synchronizer và quan hệ chờ | Thread nào đang chạy, block, wait hoặc deadlock? |
| JFR recording | Chuỗi event theo thời gian: CPU samples, allocation, GC, thread, lock, exception và compiler tùy cấu hình | Điều gì xảy ra trước/trong/sau sự cố và chi phí tập trung ở đâu? |

Một cách nhớ hữu ích:

- Histogram cho biết **có bao nhiêu object theo class**.
- Heap dump cho biết **object nào giữ object nào**.
- Thread dump cho biết **thread đang ở đâu và chờ điều gì**.
- JFR cho biết **điều gì đã xảy ra theo timeline**.

Các công cụ bổ sung nhau. Histogram có thể chỉ ra một class đáng chú ý nhưng không chỉ ra GC root; heap dump cho thấy đường giữ object nhưng thường không giải thích toàn bộ lịch sử tạo object; thread dump cho thấy stack tại thời điểm chụp nhưng không phải profile CPU theo thời gian; JFR có timeline nhưng không thay thế đầy đủ object graph của heap dump.

## 2. Chuẩn bị trước khi thu thập

Trước khi chạy diagnostic command, ghi lại:

- PID của JVM và container/pod hoặc host đang chạy nó.
- JDK vendor, version, collector và các JVM flags quan trọng.
- Thời điểm theo timezone rõ ràng, uptime và giai đoạn workload.
- Triệu chứng: heap tăng, RSS tăng, request chậm, CPU cao, thread pool cạn hay GC pause dài.
- Tình trạng disk, dung lượng trống và nơi lưu artifact.
- Mức độ nhạy cảm của dữ liệu có thể nằm trong dump/recording.

Kiểm tra PID trước khi chạy lệnh:

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
```

`jcmd -l` liệt kê các JVM mà user hiện tại có thể quan sát. Trong container, cần chạy ở đúng PID namespace hoặc dùng cơ chế attach mà môi trường cho phép. PID có thể được tái sử dụng sau khi process kết thúc; xác nhận command line và start time để tránh nhắm nhầm tiến trình.

Các ví dụ bên dưới dùng `jcmd`, công cụ đi kèm JDK. Cú pháp và option có thể thay đổi theo JDK/vendor; kiểm tra lệnh khả dụng trên đúng tiến trình bằng:

```bash
jcmd <pid> help
jcmd <pid> help GC.class_histogram
jcmd <pid> help GC.heap_dump
jcmd <pid> help Thread.print
jcmd <pid> help JFR.start
```

Không chạy một loạt lệnh nặng theo thói quen. Chọn artifact dựa trên câu hỏi cần trả lời và mức ảnh hưởng chấp nhận được.

## 3. Class histogram: đếm object theo class

### 3.1. Histogram hiển thị điều gì?

Class histogram thống kê các object theo class. Output thường có các cột:

- **Instances:** số instance được tính cho class.
- **Bytes:** tổng shallow size của các instance thuộc class.
- **Class:** tên class hoặc loại object.

Ví dụ minh họa:

```text
 num     #instances         #bytes  class
------------------------------------------------
   1:        850000       68000000  byte[]
   2:        420000       33600000  java.lang.String
   3:        180000       14400000  com.example.Order
   4:         90000        7200000  java.util.HashMap$Node
   5:         25000        4000000  char[]
```

Các con số trên chỉ là ví dụ. Kích thước thực tế phụ thuộc object layout, compressed references, alignment, JDK và kiến trúc.

**Shallow size** là phần bộ nhớ của chính object, không cộng toàn bộ object mà nó tham chiếu. Một `HashMap` có shallow size nhỏ hơn tổng map entries và object graph mà map giữ. Vì vậy, histogram không cho biết retained heap của một class.

### 3.2. Lấy histogram bằng jcmd

```bash
jcmd <pid> GC.class_histogram
```

Tùy JDK, command có thể hỗ trợ option `-all` để tính cả object unreachable:

```bash
jcmd <pid> GC.class_histogram -all
```

Không dùng `-all` nếu chưa hiểu khác biệt và chi phí. Histogram mặc định và histogram bao gồm unreachable objects trả lời câu hỏi khác nhau; kiểm tra help của đúng JDK để biết semantics và option hiện hành.

### 3.3. Histogram phù hợp khi nào?

- Cần khoanh vùng nhanh class có số instance hoặc shallow bytes tăng.
- Muốn so sánh trước/sau một workload.
- Cần kiểm tra một class có tăng bất thường sau deploy hoặc sau một đợt request.
- Muốn xác định có nhiều `byte[]`, `String`, collection node, proxy hoặc object domain được tạo ra.

### 3.4. So sánh hai histogram

Lấy hai snapshot trong cùng một JVM, cùng trạng thái workload và cách nhau một khoảng thời gian. So sánh delta instance và bytes theo class.

Ví dụ:

| Class | Snapshot A | Snapshot B | Chênh lệch |
|---|---:|---:|---:|
| `byte[]` instances | 300.000 | 500.000 | +200.000 |
| `Order` instances | 40.000 | 90.000 | +50.000 |
| `HashMap$Node` instances | 25.000 | 80.000 | +55.000 |

Tăng số object không tự động là leak. Workload có thể đang tạo thêm cache entries hoặc dữ liệu hợp lệ. Hãy xem object count có ổn định sau khi tải giảm và sau các chu kỳ GC hay không.

### 3.5. Giới hạn của histogram

- Không có reference graph đầy đủ.
- Không xác định GC root nào giữ object.
- Bytes là shallow size, không phải retained size.
- Một class có shallow bytes thấp vẫn có thể giữ một object graph rất lớn.
- Một snapshot không phân biệt allocation churn với object retention.
- Việc quét heap có thể tốn thời gian và ảnh hưởng latency; mức ảnh hưởng tùy heap size, collector, option và JDK.

Histogram là công cụ khoanh vùng. Nếu cần giải thích tại sao object còn sống, chuyển sang heap dump.

## 4. Heap dump: xem object graph và đường giữ object

### 4.1. Heap dump chứa gì?

Heap dump là snapshot mô tả object trong Java heap và các quan hệ reference tại thời điểm thu thập. Định dạng thường dùng là HPROF. Công cụ phân tích có thể dựng:

- Histogram theo class.
- Dominator tree.
- Shallow size và retained size.
- Incoming/outgoing references.
- GC roots và đường reference giữ object reachable.
- Object graph của collection, cache, listener, thread-local và domain object.

Heap dump hữu ích khi cần trả lời: “Object này còn sống vì ai đang giữ nó?” hoặc “Nếu loại bỏ reference này thì bao nhiêu heap có thể được giải phóng?”

### 4.2. Shallow size và retained size

- **Shallow size:** bộ nhớ trực tiếp của một object.
- **Retained size:** lượng heap có thể được giải phóng nếu object/dominator đó không còn giữ phần object graph mà nó chi phối, theo mô hình phân tích của công cụ.

Ví dụ, một cache manager có shallow size vài trăm byte nhưng giữ hàng triệu entry. Retained size của cache manager có thể rất lớn. Histogram chỉ cho thấy số instance và shallow bytes; dominator tree trong heap dump mới giúp tìm owner giữ graph.

### 4.3. Lấy heap dump bằng jcmd

```bash
jcmd <pid> GC.heap_dump /secure-dumps/service-heap.hprof
```

Command và option hỗ trợ thay đổi theo JDK. Một số bản có option như `-all` để bao gồm object unreachable, `-gz` để nén output hoặc `-overwrite` để cho phép ghi đè file. Kiểm tra `jcmd <pid> help GC.heap_dump` trước khi dùng.

Mặc định, heap dump có thể yêu cầu một full GC trước khi ghi để giảm object unreachable; option bao gồm tất cả object có thể thay đổi hành vi này. Không dựa vào giả định đó giữa các JDK: kiểm tra help và quan sát tác động của command trong môi trường đích.

### 4.4. Heap dump có chi phí cao

Heap dump có thể:

- Tạm dừng application trong quá trình snapshot/GC/ghi file.
- Tạo I/O lớn và làm tăng disk usage.
- Cần dung lượng file gần với quy mô heap được dump, đôi khi lớn hơn đáng kể tùy dữ liệu và format.
- Tạo áp lực lên filesystem, container ephemeral storage hoặc volume.
- Chứa dữ liệu nhạy cảm như token, thông tin cá nhân, nội dung request, cache và object domain.

Trước khi chụp, kiểm tra disk space, nơi lưu, quyền truy cập, retention và quy trình chuyển file. Không ghi dump vào thư mục public hoặc volume có quyền truy cập rộng.

### 4.5. Phân tích heap dump

Các công cụ thường dùng:

- Eclipse Memory Analyzer (MAT): histogram, dominator tree, retained heap, leak suspects và GC roots.
- VisualVM hoặc công cụ phân tích heap tương thích HPROF.
- Một số workflow JDK có thể dùng `jhat` trong JDK cũ, nhưng công cụ này đã bị loại khỏi các JDK hiện đại; không xây workflow mới phụ thuộc nó.

Quy trình cơ bản trong MAT:

1. Mở file HPROF và chờ parser hoàn tất.
2. Xem histogram để tìm class có số lượng hoặc shallow bytes đáng chú ý.
3. Mở dominator tree và sắp xếp theo retained heap.
4. Kiểm tra nhóm object có retained heap lớn.
5. Dùng “Path to GC Roots” để tìm reference chain giữ object.
6. Loại trừ weak/soft/phantom reference theo ngữ cảnh và kiểm tra root thực tế.
7. Đối chiếu với source code để tìm owner/lifecycle sai.

Không kết luận leak chỉ vì một dominator lớn. Cache có giới hạn hoặc dữ liệu đang hoạt động có thể hợp lệ. So sánh với expected capacity, workload và thời gian sống của object.

## 5. Thread dump: snapshot trạng thái và stack của thread

### 5.1. Thread dump chứa gì?

Thread dump thường liệt kê:

- Tên thread, thread ID và trạng thái Java.
- Stack trace tại thời điểm chụp.
- Monitor đang chờ hoặc đang giữ.
- Thread owner của lock nếu có.
- Một số ownable synchronizer và thông tin deadlock.
- Thông tin native thread ID trên một số runtime.

Thread dump phù hợp khi request bị treo, thread pool hết worker, lock contention tăng, deadlock, thread leak hoặc application có nhiều thread ở trạng thái WAITING/BLOCKED.

### 5.2. Lấy thread dump bằng jcmd

```bash
jcmd <pid> Thread.print
```

Để hiển thị thêm thông tin lock/ownable synchronizer nếu JDK hỗ trợ:

```bash
jcmd <pid> Thread.print -l
```

Kiểm tra help của đúng JDK để biết option. Có thể dùng `jstack -l <pid>` trên các JDK có công cụ này. Trên một số hệ điều hành Unix-like, signal `QUIT` (thường `kill -3 <pid>`) yêu cầu HotSpot in thread dump ra process output; cách thu output phụ thuộc cách service quản lý stdout/stderr.

### 5.3. Hiểu các trạng thái thread

| Trạng thái | Ý nghĩa điển hình | Cần xem gì tiếp? |
|---|---|---|
| `RUNNABLE` | Có thể đang chạy Java/native code hoặc sẵn sàng chạy | CPU usage, stack, native wait channel |
| `BLOCKED` | Đang chờ monitor lock | Lock owner và thread đang giữ monitor |
| `WAITING` | Chờ vô thời hạn một điều kiện/signal | Stack frame, queue, future, latch hoặc condition |
| `TIMED_WAITING` | Chờ có timeout | Timeout policy, scheduler và nơi gọi wait/sleep |
| `TERMINATED` | Thread đã kết thúc; thường không còn xuất hiện trong snapshot | Xem lifecycle và thread creation source |

`RUNNABLE` không bảo đảm thread đang tiêu thụ CPU. Thread có thể đang ở native method hoặc chờ kernel. Đối chiếu CPU time, OS thread state, `wchan` và native stack nếu cần.

### 5.4. Đọc stack và lock ownership

Khi nhiều thread `BLOCKED` cùng monitor:

1. Tìm thread giữ monitor (owner).
2. Đọc stack của owner để xác định method đang giữ lock.
3. Kiểm tra owner có thực hiện I/O, gọi remote service hoặc chờ lock khác trong synchronized block không.
4. Xem các thread chờ có cùng code path hay không.
5. Lặp lại dump sau vài giây để xác định trạng thái có kéo dài.

Nếu owner ở `RUNNABLE` và stack không tiến triển, có thể code đang chạy lâu hoặc loop. Nếu owner chờ native call, các thread khác có thể bị block gián tiếp do monitor được giữ qua JNI.

### 5.5. Deadlock

Deadlock thường thể hiện bằng chuỗi thread chờ lock vòng tròn. Thread dump HotSpot có thể in phần `Found one Java-level deadlock` hoặc thông tin tương tự.

Ví dụ logic:

```text
Thread-A holds Lock-1, waits for Lock-2
Thread-B holds Lock-2, waits for Lock-1
```

Đây là ví dụ khái niệm. Với deadlock phức tạp, vẽ đồ thị thread-lock để thấy chu trình. Không phải mọi request treo đều là deadlock; thread có thể chờ tài nguyên chậm, queue không có producer hoặc condition không bao giờ được signal.

### 5.6. Nên lấy nhiều thread dump

Một dump là snapshot. Lấy 3 dump cách nhau vài giây có thể giúp phân biệt:

- Thread đang chạy lâu ở cùng stack.
- Thread đang tiến triển qua các frame khác nhau.
- Thread chờ cùng lock trong thời gian dài.
- Thread pool có worker mới liên tục hoặc queue không được xử lý.

Không lấy dump liên tục ở tần suất cao. Mỗi lần chụp đều có chi phí và có thể làm nặng một tiến trình đang quá tải.

## 6. JFR: ghi lại timeline của JVM

### 6.1. JFR khác snapshot như thế nào?

Java Flight Recorder ghi các event có timestamp trong một khoảng thời gian. Tùy JDK, settings và event được bật, recording có thể chứa:

- CPU execution samples và thread scheduling.
- Allocation samples/events.
- Garbage collection và GC phase.
- Safepoint và VM operation.
- Monitor contention và thread park.
- Class loading, compilation và deoptimization.
- Exception, socket/file I/O và các event runtime khác.

JFR giúp thấy diễn biến trước, trong và sau sự cố. Nó đặc biệt hữu ích khi vấn đề chỉ xảy ra thoáng qua và không thể dự đoán thời điểm để chụp dump.

JFR không mặc định ghi mọi instruction, mọi allocation hoặc toàn bộ object graph. Recording phụ thuộc event configuration, threshold, stack trace setting và buffer policy. Nó không thay thế heap dump khi cần dominator tree hoặc GC root path.

### 6.2. Bắt đầu recording bằng jcmd

```bash
jcmd <pid> JFR.check
jcmd <pid> JFR.start name=runtime-diagnostic settings=profile duration=120s filename=/secure-dumps/runtime-diagnostic.jfr
```

`profile` là cấu hình phổ biến cho điều tra có mục tiêu; mức event và overhead phụ thuộc JDK. Có thể chọn settings khác phù hợp yêu cầu, ví dụ cấu hình mặc định nhẹ hơn cho recording dài. Kiểm tra `jcmd <pid> help JFR.start` và settings file trên JDK đang chạy.

Nếu muốn điều khiển thời điểm dump thủ công, có thể start recording không đặt duration rồi dump/stop sau:

```bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.dump name=incident filename=/secure-dumps/incident.jfr
jcmd <pid> JFR.stop name=incident
```

Lệnh `JFR.dump` tạo file recording tại thời điểm dump; `JFR.stop` dừng recording. Có thể dùng `JFR.check` để xem recording đang hoạt động.

### 6.3. Dùng JFR liên tục hoặc theo thời gian ngắn

Hai kiểu thường gặp:

- **Continuous recording:** ghi vòng đệm với dung lượng/thời gian giới hạn, giữ lại cửa sổ gần nhất để có thể dump khi incident xảy ra.
- **Time-bounded recording:** ghi trong một khoảng thời gian có mục tiêu, ví dụ 1–5 phút khi tái hiện latency spike.

Continuous recording hữu ích khi sự cố khó tái hiện, nhưng phải đặt giới hạn disk/buffer và quy tắc dump. Time-bounded recording giúp giới hạn dung lượng và chi phí nhưng có thể bỏ lỡ sự cố xảy ra ngoài cửa sổ.

### 6.4. Đọc recording

Có thể xem summary bằng `jfr` command-line tool:

```bash
jfr summary /secure-dumps/runtime-diagnostic.jfr
jfr print --events jdk.GarbageCollection,jdk.ExecutionSample /secure-dumps/runtime-diagnostic.jfr
```

Tên event và option của `jfr print` phụ thuộc JDK. Java Mission Control (JMC) cung cấp giao diện timeline, event browser, thread/CPU views, allocation và GC analysis.

Khi phân tích:

1. Xác định khoảng thời gian incident theo timestamp.
2. Xem CPU load và execution samples theo thread/method.
3. Xem allocation pressure và class tạo nhiều object.
4. Đối chiếu GC pauses, concurrent phases và safepoint.
5. Xem monitor contention, thread park và I/O nếu event được bật.
6. So sánh trước/sau incident, tránh chỉ nhìn một event riêng lẻ.

### 6.5. JFR overhead và giới hạn

JFR được thiết kế cho production diagnostics với overhead thấp trong cấu hình phù hợp, nhưng overhead không bằng zero. Event dày, stack trace sâu, allocation profiling và recording kéo dài có thể tăng CPU, memory hoặc disk I/O.

Chọn settings theo câu hỏi, giới hạn thời gian/dung lượng, kiểm tra recording health và đo tác động trên workload đại diện. Nếu cần allocation detail cao, chỉ bật ở cửa sổ điều tra có mục tiêu.

## 7. So sánh bốn công cụ theo chi phí và độ sâu

| Tiêu chí | Histogram | Heap dump | Thread dump | JFR |
|---|---|---|---|---|
| Kiểu dữ liệu | Aggregate theo class | Object graph tại snapshot | Thread/stack/lock snapshot | Event timeline |
| Retained heap/GC roots | Không | Có, qua analyzer | Không | Không thay thế heap dump |
| CPU/method timeline | Không | Không | Chỉ stack tại thời điểm chụp | Có, theo sample/event |
| Deadlock/lock owner | Không | Không | Có thể phát hiện và phân tích | Có thể ghi contention/park events |
| Allocation trend | Chỉ so sánh snapshot | Snapshot object hiện có | Không | Có event/sample tùy settings |
| Kích thước artifact | Thường nhỏ | Thường lớn | Thường nhỏ đến vừa | Nhỏ đến vừa, tùy duration/settings |
| Tác động điển hình | Có thể quét heap và ảnh hưởng pause | Cao; I/O/disk/GC/pause đáng kể | Thường thấp hơn dump heap, nhưng vẫn có chi phí | Thấp trong cấu hình phù hợp, tăng theo event detail |
| Dùng đầu tiên khi | Cần khoanh vùng class | Cần biết ai giữ object | Thread bị treo/lock contention | Cần timeline hoặc bắt sự cố thoáng qua |

Không có thứ tự cứng cho mọi incident. Với CPU spike, JFR thường hữu ích trước heap dump. Với deadlock, thread dump là bằng chứng trực tiếp hơn. Với memory retention, histogram có thể khoanh vùng trước khi chụp heap dump.

## 8. Chọn công cụ theo triệu chứng

| Triệu chứng | Bắt đầu bằng | Bằng chứng tiếp theo |
|---|---|---|
| Heap usage tăng sau mỗi batch | Class histogram ở nhiều mốc | Heap dump, dominator tree, GC roots |
| Một class có số instance tăng bất thường | Histogram | Heap dump để tìm owner và reference chain |
| RSS tăng nhưng heap ổn định | NMT/OS metrics và BufferPoolMXBean | JFR, native profiler, OS memory maps |
| Request treo, worker pool hết thread | Nhiều thread dump | JFR thread/park/lock events và OS metrics |
| CPU spike | JFR execution samples | OS profiler, thread CPU time và code path |
| Deadlock | Thread dump với lock info | Phân tích lock graph và sửa lock ordering |
| GC pause hoặc allocation spike | JFR + GC log | Histogram/heap dump nếu retention là nguyên nhân |
| Class loading tăng liên tục | ClassLoadingMXBean/JFR | Heap dump để tìm class loader retention |

## 9. Quy trình thu thập theo mức độ ảnh hưởng

### 9.1. Bước 1: dữ liệu tổng quan, chi phí thấp

- Ghi PID, JDK, flags, uptime và timestamp.
- Lấy MXBean snapshot: heap/non-heap, pool, thread count, loaded classes, GC counters.
- Kiểm tra OS/container CPU, RSS, memory limit và disk space.
- Nếu có JFR continuous recording, kiểm tra recording đang chạy và cửa sổ dữ liệu còn lại.

### 9.2. Bước 2: snapshot ngắn

- Với thread/latency: lấy 2–3 thread dump cách nhau vài giây.
- Với class growth: lấy histogram và so sánh với baseline hoặc snapshot trước.
- Với CPU: lấy JFR time-bounded recording trước khi triệu chứng biến mất.

### 9.3. Bước 3: artifact sâu

- Chỉ lấy heap dump khi cần object graph/retained size/GC roots.
- Kiểm tra disk capacity và thời gian pause chấp nhận được.
- Lưu dump vào vị trí hạn chế truy cập.
- Ghi lại option đã dùng, đặc biệt việc có bao gồm unreachable objects hay không.

### 9.4. Bước 4: phân tích và đối chiếu

- Histogram: class nào tăng?
- Heap dump: object nào giữ graph và qua GC root nào?
- Thread dump: thread nào đang block, wait hoặc giữ lock?
- JFR: sự kiện nào xảy ra trước khi latency/CPU/GC thay đổi?
- OS/NMT: process memory và CPU có khớp với góc nhìn JVM không?

### 9.5. Bước 5: xác minh giả thuyết

Một giả thuyết tốt phải nối được triệu chứng với bằng chứng. Ví dụ: “Cache key không được expire” cần thấy cache owner trong dominator tree, số entry tăng theo workload và retained heap lớn; chỉ nhìn histogram có nhiều `HashMap$Node` chưa đủ.

Sau khi sửa, chạy cùng workload và thu lại artifact tương đương để xác minh. Không so sánh hai lần đo có JDK, collector, heap size hoặc workload khác nhau mà không điều chỉnh cho khác biệt đó.

## 10. Ví dụ điều tra memory growth

Một service có heap sau GC tăng qua từng đợt xử lý. Quy trình có thể là:

1. Lấy histogram ở thời điểm ổn định sau warm-up.
2. Chạy một batch đại diện và lấy histogram lần nữa.
3. Thấy `OrderCacheEntry` tăng đáng kể cùng `byte[]`.
4. Chụp heap dump ở thời điểm tăng cao.
5. Trong MAT, mở dominator tree và thấy cache registry giữ phần lớn `OrderCacheEntry`.
6. Dùng Path to GC Roots để tìm static registry giữ cache manager.
7. Đối chiếu code: eviction chỉ chạy khi một scheduler được đăng ký; scheduler đã bị shutdown trong một lifecycle path.
8. Sửa lifecycle/eviction và chạy lại batch.
9. So sánh histogram, retained heap và heap-after-GC để xác minh object count ổn định.

Tên class và nguyên nhân trong ví dụ là giả định. Histogram tìm nhóm object; heap dump mới cung cấp đường giữ object; source code xác nhận lỗi lifecycle.

## 11. Ví dụ điều tra thread pool bị nghẽn

Một API bắt đầu timeout dù CPU không cao:

1. Lấy 3 thread dump cách nhau 5 giây.
2. Thấy phần lớn worker ở `WAITING` trên queue hoặc `BLOCKED` cùng một monitor.
3. Xác định owner thread và stack đang giữ monitor.
4. Nếu owner ở native method, đối chiếu OS TID và wait channel để xem native I/O có block không.
5. Lấy JFR recording để xem thread park, monitor contention, socket/file I/O và thời gian event.
6. Đối chiếu pool active count, queue depth, request latency và timeout.
7. Sửa lock scope hoặc native timeout, rồi xác minh số worker có thể nhận task trở lại.

Thread dump cho thấy trạng thái/stack tại snapshot; JFR giúp xác định thời gian và chuỗi event; metrics ứng dụng xác nhận tác động lên pool.

## 12. Ví dụ điều tra CPU spike

CPU tăng cao trong 30 giây rồi tự giảm. Heap dump thường không phải lựa chọn đầu tiên vì nó không cho biết method nào tiêu thụ CPU theo thời gian.

1. Bắt đầu JFR recording trong cửa sổ có spike.
2. Xem execution samples theo thread và method.
3. Xác định thread CPU-bound và call path chi phối.
4. Nếu stack có native method, dùng OS/native profiler để phân tích phần C/C++.
5. Đối chiếu JIT compilation/deoptimization, allocation và GC events trong cùng timeline.
6. Nếu nghi object retention là nguyên nhân gián tiếp, sau đó mới lấy histogram/heap dump.

## 13. Lưu trữ và bảo vệ artifact

Heap dump, JFR và thread dump có thể chứa dữ liệu nhạy cảm:

- Heap dump có thể chứa password/token trong String, request body, cache, session và dữ liệu cá nhân.
- JFR có thể chứa stack trace, tên class/method, thread name, URI hoặc event payload tùy event/configuration.
- Thread dump có thể chứa SQL, URL, path, argument hoặc dữ liệu được nhúng trong stack/logging context.
- Histogram ít dữ liệu hơn nhưng vẫn tiết lộ tên class, package và cấu trúc nội bộ.

Quy tắc xử lý:

- Lưu vào thư mục/volume có ACL giới hạn.
- Dùng tên file có PID, timestamp và incident ID, không chứa secret.
- Mã hóa khi lưu/truyền nếu chính sách yêu cầu.
- Chuyển artifact qua kênh được phê duyệt; không upload lên dịch vụ công cộng.
- Chỉ cấp quyền cho người cần phân tích.
- Xóa theo retention policy sau khi điều tra.
- Ghi nhận ai đã thu thập, thời điểm, command và option đã dùng.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Coi histogram bytes là retained heap | Đánh giá sai object giữ nhiều memory | Dùng heap dump và dominator/retained size |
| Chụp heap dump cho mọi incident | Pause, I/O và disk pressure không cần thiết | Chọn artifact theo câu hỏi và mức ảnh hưởng |
| Coi thread `RUNNABLE` luôn dùng CPU | Bỏ qua native wait hoặc kernel blocking | Đối chiếu OS TID, CPU và native stack |
| Dùng một thread dump để kết luận deadlock | Nhầm trạng thái chờ tạm thời với deadlock | Lấy nhiều snapshot và đọc lock ownership/cycle |
| Coi JFR là heap dump | Không tìm được GC roots/dominator graph | Dùng JFR cho timeline, heap dump cho object graph |
| Bật mọi JFR event với stack trace sâu | Tăng overhead và dung lượng recording | Chọn settings/event theo giả thuyết |
| So sánh histogram khác workload | Nhầm object growth bình thường với leak | Giữ workload và trạng thái runtime tương đương |
| Không kiểm tra disk trước heap dump | Có thể làm đầy volume hoặc làm service gặp sự cố | Ước lượng kích thước, kiểm tra dung lượng và quota |
| Ghi dump vào thư mục public | Lộ dữ liệu ứng dụng | Dùng storage hạn chế quyền và retention rõ |
| Không ghi lại option/command | Không thể diễn giải đúng sự khác biệt giữa các artifact | Lưu metadata thu thập cùng incident |

## 15. Quy trình chọn và thu thập artifact

1. **Xác định triệu chứng:** memory, thread/lock, CPU, GC, class loading hay I/O.
2. **Xác nhận process:** PID, JDK version, uptime, collector và container identity.
3. **Chọn snapshot nhẹ:** MXBean, OS metrics và JFR recording đang có.
4. **Chọn artifact đầu tiên:** histogram cho class count; thread dump cho lock/stack; JFR cho timeline.
5. **Thu thập lặp lại khi cần:** histogram/thread dump theo các mốc có timestamp để xem xu hướng.
6. **Nâng mức bằng chứng:** heap dump nếu cần retained graph/GC roots; JFR detail nếu cần event sâu hơn.
7. **Kiểm tra tác động:** pause, CPU, disk, container ephemeral storage và request latency.
8. **Bảo vệ dữ liệu:** quyền truy cập, mã hóa, retention và kênh chia sẻ.
9. **Phân tích theo câu hỏi:** không trộn shallow size, retained size, thread state và event duration.
10. **Đối chiếu nhiều nguồn:** MXBean, GC log, JFR, dump, NMT và OS/container metrics.
11. **Ghi giả thuyết và bằng chứng:** nêu điều gì đã chứng minh, điều gì mới chỉ là khả năng.
12. **Xác minh sau sửa:** chạy cùng workload và so sánh artifact tương đương.

## 16. Tự kiểm tra sau bài học

1. Class histogram cho biết những thông tin nào và không cho biết điều gì về object graph?
2. Shallow size khác retained size như thế nào?
3. Khi nào nên chụp heap dump và vì sao nó có thể ảnh hưởng production?
4. Dominator tree và Path to GC Roots giúp trả lời câu hỏi nào?
5. Thread dump chứa thông tin gì về stack, state và lock ownership?
6. Vì sao `RUNNABLE` không đồng nghĩa đang dùng CPU?
7. Vì sao nên lấy nhiều thread dump cách nhau vài giây?
8. JFR ghi loại dữ liệu nào và vì sao nó không thay thế heap dump?
9. Khi điều tra CPU spike, vì sao JFR thường hữu ích hơn heap dump?
10. Khi nào histogram là bước đầu phù hợp trước heap dump?
11. Những yếu tố nào quyết định overhead của JFR recording?
12. Cần ghi lại metadata nào để so sánh các artifact đúng cách?
13. Dump/recording có thể chứa dữ liệu nhạy cảm nào?
14. Làm sao xác minh một giả thuyết memory leak bằng nhiều nguồn bằng chứng?

## Tài liệu tham khảo

- [Java SE 27 `jcmd` documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html)
- [Java SE 27 `jfr` documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
- [Java Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html)

## Ghi nhớ

Class histogram là snapshot aggregate theo class, cho biết instance count và shallow bytes; nó không cho biết GC root hay retained heap. Heap dump ghi object graph để phân tích dominator, retained size và đường reference giữ object, nhưng có thể gây pause, I/O lớn và tạo file nhạy cảm. Thread dump cho biết thread state, stack và lock ownership tại một thời điểm; lấy nhiều snapshot để phân biệt trạng thái kéo dài với chờ tạm thời. JFR ghi event timeline như CPU samples, allocation, GC, safepoint, lock và I/O tùy settings; nó phù hợp để tìm diễn biến theo thời gian nhưng không thay thế heap dump khi cần object graph. Chọn công cụ theo triệu chứng, xác nhận PID/JDK, ghi timestamp và options, kiểm tra disk/overhead, bảo vệ artifact và kết hợp nhiều nguồn bằng chứng trước khi kết luận.
