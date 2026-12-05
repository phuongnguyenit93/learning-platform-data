# Dùng jcmd để kiểm tra trạng thái JVM và thu thập chẩn đoán

## 1. Vai trò của jcmd khi điều tra cạn tài nguyên

`jcmd` là công cụ dòng lệnh của JDK dùng để gửi diagnostic command tới một Java Virtual Machine đang chạy trên cùng máy. Công cụ có thể đọc thông tin cấu hình/runtime, lấy heap summary, thread dump, class histogram, Native Memory Tracking (NMT) và điều khiển Java Flight Recorder (JFR) nếu JVM hỗ trợ.

Khi service gặp CPU cao, heap tăng, thread tăng, GC kéo dài hoặc nghi ngờ native memory pressure, `jcmd` giúp thu thập bằng chứng từ bên trong JVM. Các dữ liệu này trả lời câu hỏi JVM đang quản lý heap, class, thread và runtime ra sao.

`jcmd` không thay thế công cụ của hệ điều hành. Nó không phải công cụ tổng quát để đếm toàn bộ file descriptor, xem TCP state, đo cgroup memory charge hay xác định kernel OOM killer đã chọn process nào. Điều tra đầy đủ cần ghép dữ liệu JVM với `/proc`, cgroup, `ss`, container runtime và application metrics.

Một nguyên tắc thực tế: bắt đầu bằng lệnh ít tác động để xác định JVM và cấu hình; sau đó mới lấy thread dump, NMT hoặc JFR; chỉ tạo class histogram/heap dump khi giả thuyết cần dữ liệu sâu hơn và đã chuẩn bị dung lượng lưu trữ.

## 2. jcmd hoạt động với JVM như thế nào?

`jcmd` dùng cơ chế Attach API của HotSpot để gửi diagnostic command tới process đích. Lệnh được thực thi trong ngữ cảnh JVM đang chạy và trả kết quả về terminal hoặc file mà operator redirect.

Các điều kiện thường cần:

- JVM đích chạy trên cùng host/kernel context mà công cụ có thể attach tới.
- User thực thi `jcmd` có quyền phù hợp với process đích; trên Linux thường cần cùng effective user, cùng namespace phù hợp và quyền truy cập attach.
- Attach mechanism của target JVM được bật.
- Runtime image có công cụ `jcmd`, hoặc operator dùng JDK tool tương thích từ môi trường có thể truy cập target process.
- JDK vendor/version và command set tương thích với JVM đích.

Nếu JVM được khởi chạy với `-XX:+DisableAttachMechanism`, attach command sẽ không hoạt động. Một số môi trường bảo mật/container cũng hạn chế attach qua namespace, filesystem, ptrace policy hoặc quyền process. Native image và một số JVM không phải HotSpot có thể không hỗ trợ cùng command set.

Không nên coi `jcmd` là remote management protocol. Nó chủ yếu dùng để attach process local. Nếu cần quan sát từ xa, dùng JMX/JFR streaming hoặc telemetry được cấu hình có xác thực và kiểm soát truy cập.

## 3. Tìm đúng JVM process

Chạy `jcmd -l` để liệt kê các JVM process mà công cụ nhìn thấy:

```bash
jcmd -l
```

Output thường có PID và main class/JAR hoặc thông tin launch của process. Sau đó kiểm tra PID bằng hệ điều hành:

```bash
ps -fp 12345
cat /proc/12345/status
```

Không giả định PID trong container bằng PID trên host. Với PID namespace, cùng process có thể có PID khác nhau ở host và container. Trường `NSpid` trong `/proc/<host-pid>/status` có thể giúp đối chiếu các namespace PID.

Trong Kubernetes, nếu JVM là PID 1 trong container, có thể chạy `jcmd -l` và `jcmd 1 ...` bên trong container bằng đúng user. Nếu chạy từ host, phải xác định PID host và quyền attach tương ứng. Chạy `jcmd` trong container khác không tự động nhìn thấy JVM chỉ vì chúng ở cùng Pod; container có thể có PID namespace hoặc mount namespace riêng.

Nếu có nhiều JVM, không dùng PID 0 trong production một cách tùy tiện. PID 0 có thể áp dụng command cho mọi JVM mà công cụ phát hiện, làm tăng phạm vi tác động ngoài ý muốn. Chọn đúng PID và xác nhận command line trước khi lấy dump.

## 4. Kiểm tra phiên bản và command được hỗ trợ

Trước khi dùng một command cụ thể, hỏi chính JVM đích:

```bash
jcmd 12345 help
jcmd 12345 help VM.version
jcmd 12345 help GC.heap_dump
```

`help` không tham số liệt kê command target hỗ trợ. `help <command>` cho biết cú pháp và option của command đó trong JVM hiện tại.

Command set thay đổi theo JDK version, vendor, collector và build. Một số command chỉ có trong HotSpot hoặc yêu cầu tính năng đã bật lúc startup. Vì vậy, tài liệu của một JDK khác không đủ để khẳng định target hỗ trợ command/option đó.

Kiểm tra công cụ và target:

```bash
jcmd -h
jcmd 12345 VM.version
jcmd 12345 VM.info
```

Nên dùng `jcmd` từ JDK cùng major version hoặc bản phân phối tương thích với target. Không thay thế bằng một binary bất kỳ trong PATH khi đang xử lý incident production.

## 5. Kiểm tra thông tin JVM và cấu hình khởi chạy

Các command thường hữu ích:

```bash
jcmd 12345 VM.version
jcmd 12345 VM.uptime
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 VM.flags -all
jcmd 12345 VM.system_properties
jcmd 12345 VM.info
```

Ý nghĩa:

| Command | Thông tin |
|---|---|
| `VM.version` | Phiên bản JVM/runtime |
| `VM.uptime` | Thời gian JVM đã chạy |
| `VM.command_line` | Main class/JAR và arguments khởi chạy mà JVM ghi nhận |
| `VM.flags` | Các VM flag đang có hiệu lực |
| `VM.flags -all` | Giá trị flag rộng hơn, gồm trạng thái/default và thông tin liên quan tùy build |
| `VM.system_properties` | System properties của process |
| `VM.info` | Thông tin runtime/VM tổng quát |

Những command này giúp xác nhận `-Xms`, `-Xmx`, collector, direct memory limit, NMT, GC logging và các flag mà operator nghĩ rằng đã cấu hình. Luôn kiểm tra giá trị thực tế trên process thay vì chỉ đọc manifest/Deployment YAML.

`VM.command_line` và `VM.system_properties` có thể chứa token, password, URL có credential hoặc thông tin nhạy cảm. Không dán output nguyên vẹn vào ticket/chat công khai; hãy lọc/redact trước khi lưu hoặc chia sẻ.

## 6. Kiểm tra heap hiện tại bằng GC.heap_info

`GC.heap_info` cho summary heap của JVM:

```bash
jcmd 12345 GC.heap_info
```

Output phụ thuộc garbage collector và JDK version. Nó có thể cho biết heap capacity/used, region hoặc generation details. Hãy đọc output theo collector đang dùng; không so sánh trực tiếp tên region của G1 với generation của collector khác.

Một snapshot heap hữu ích để trả lời:

- Heap used đang gần `-Xmx` hay còn nhiều headroom?
- Heap committed có tăng theo thời gian không?
- Old generation/old regions có tăng sau mỗi đợt traffic không?
- Có dấu hiệu allocation pressure hoặc live set cao không?

Một snapshot không chứng minh leak. Lấy số liệu theo thời gian, đối chiếu GC log/JFR và so sánh sau khi workload hạ. Heap used trước GC có thể cao do object tạm; live set sau GC mới hữu ích hơn để đánh giá object còn được giữ.

`GC.heap_info` không đo toàn bộ process memory. Direct buffer, metaspace, thread stack, JNI/native allocator và file mapping cần công cụ/metric riêng.

## 7. Lấy class histogram

`GC.class_histogram` thống kê số lượng object và tổng bytes theo class:

```bash
jcmd 12345 GC.class_histogram
```

Trên các HotSpot build hỗ trợ, option `-all` yêu cầu tính cả object không còn reachable theo cách histogram mặc định có thể loại trừ:

```bash
jcmd 12345 GC.class_histogram -all
```

Luôn kiểm tra `jcmd <pid> help GC.class_histogram` vì option và semantics có thể khác theo phiên bản. Trên HotSpot, histogram mặc định có thể yêu cầu Full GC trước khi thống kê; option `-all` thay đổi phạm vi object và có thể tránh bước Full GC đó theo semantics của command. Cả hai cách đều có thể cần safepoint/duyệt heap và gây pause hoặc overhead đáng kể, nhất là heap lớn. Không chạy liên tục theo chu kỳ ngắn trên production khi chưa đánh giá tác động.

Đọc histogram:

- Nhiều `byte[]`/`char[]` có thể phản ánh payload, cache hoặc buffer trên heap.
- Nhiều `String`/collection có thể là metadata, cache key hoặc queue backlog.
- Nhiều object của một DTO có thể đến từ request in-flight hoặc batch lớn.
- Nhiều classloader/proxy class có thể gợi ý dynamic class generation hoặc classloader retention.

Histogram chỉ cho biết loại và số lượng object, không cho biết ai đang giữ reference. Để tìm nguyên nhân retention, cần heap dump và phân tích dominator/reference path bằng công cụ phù hợp.

## 8. Lấy heap dump có kiểm soát

`GC.heap_dump` tạo heap dump để phân tích object graph:

```bash
jcmd 12345 GC.heap_dump /var/diagnostics/heap-incident.hprof
```

Một số HotSpot version hỗ trợ option như `-all` hoặc `-gz`; xem `help GC.heap_dump` của target trước khi dùng. Theo semantics HotSpot phổ biến, heap dump mặc định có thể yêu cầu Full GC; `-all` yêu cầu dump cả object unreachable và thay đổi hành vi GC đó. Ví dụ với bản hỗ trợ gzip:

```bash
jcmd 12345 GC.heap_dump -gz=1 /var/diagnostics/heap-incident.hprof.gz
```

Heap dump có thể rất lớn, gần với dung lượng heap object được dump, và có thể gây pause/CPU/disk I/O đáng kể. Đường dẫn được JVM đích ghi trong filesystem/mount namespace mà process nhìn thấy; một path tồn tại trên host chưa chắc tồn tại hoặc writable bên trong container. Trước khi chạy:

1. Xác nhận heap dump thực sự cần thiết và có phê duyệt vận hành theo quy trình nội bộ.
2. Kiểm tra disk free, volume quota, inode và quyền ghi của user JVM.
3. Chọn volume chẩn đoán có dung lượng đủ, không dùng writable layer nhỏ mặc định.
4. Bảo vệ file vì dump có thể chứa dữ liệu người dùng, token, nội dung request và thông tin nhạy cảm.
5. Xác định cách copy dump ra nơi phân tích an toàn và retention/xóa sau khi xử lý.
6. Không tạo nhiều dump đồng thời hoặc lặp lại dày đặc khi process đang chịu memory pressure.

Heap dump là snapshot Java heap; nó không thay thế NMT/RSS/cgroup evidence. Nếu process bị kernel `SIGKILL`, JVM không có cơ hội thực thi `GC.heap_dump` sau sự kiện. Muốn có bằng chứng trước incident, cần cấu hình heap dump on Java OOME hoặc thu thập định kỳ có kiểm soát.

## 9. Thread dump bằng Thread.print

`Thread.print` in danh sách Java thread, trạng thái và stack trace:

```bash
jcmd 12345 Thread.print
```

Có thể dùng `-l` để yêu cầu thông tin bổ sung về ownable synchronizers/lock:

```bash
jcmd 12345 Thread.print -l
```

Kiểm tra help của target để xác nhận option. Thread dump giúp tìm:

- Thread tăng bất thường hoặc pool không giới hạn.
- Nhiều thread `BLOCKED` chờ cùng monitor.
- Thread `WAITING`/`TIMED_WAITING` do queue, future, lock hoặc sleep.
- Nhiều thread cùng chờ socket/JDBC/HTTP I/O.
- Deadlock hoặc lock contention.
- Worker giữ connection/buffer trong thời gian dài.

Một thread dump là snapshot. Để phân biệt thread đang tiến triển với thread bị kẹt, lấy một vài dump cách nhau một khoảng phù hợp và so sánh stack/state. Nếu cùng thread ID lặp lại cùng stack trong thời gian dài, có thể là blocking hoặc hot loop; cần đối chiếu CPU time/OS thread và application trace.

Thread dump có thể chứa tên thread, URL, SQL, path hoặc dữ liệu trong stack/local context tùy cách ứng dụng log. Bảo vệ output và redact trước khi chia sẻ.

## 10. Phân tích CPU cao bằng thread dump và JFR

Khi CPU process cao:

1. Dùng công cụ OS như `top -H -p <pid>` hoặc `pidstat -t` để tìm native thread đang dùng CPU.
2. Lấy `Thread.print` để xem stack của các Java thread.
3. Map OS TID sang `nid` trong thread dump bằng cách đổi TID decimal sang hexadecimal nếu JVM hiển thị native ID dạng hex.
4. Xem stack lặp lại, vòng lặp nóng, serialization, regex, GC worker hoặc lock contention.
5. Nếu cần phân tích theo thời gian, thu JFR profile recording trong một cửa sổ ngắn.

Ví dụ chuyển TID decimal sang hex trên Linux shell:

```bash
printf '%x\n' 12345
```

Kết quả hex có thể so với `nid=0x...` trong thread dump. Việc mapping phụ thuộc runtime/OS; không nhầm Java thread ID với native TID.

Thread dump không phải CPU profile. Một stack xuất hiện trong dump không cho biết thread đã tiêu thụ bao nhiêu CPU trong khoảng thời gian trước đó. Dùng JFR hoặc profiler khi cần sampling CPU/allocation.

## 11. Native Memory Tracking

HotSpot Native Memory Tracking (NMT) phân loại một phần native memory do JVM quản lý. NMT phải được bật khi JVM khởi động, ví dụ:

```bash
-XX:NativeMemoryTracking=summary
```

Hoặc `detail` nếu cần breakdown sâu hơn và chấp nhận overhead. Sau khi bật, kiểm tra:

```bash
jcmd 12345 VM.native_memory summary scale=MB
```

Để tạo baseline rồi xem thay đổi:

```bash
jcmd 12345 VM.native_memory baseline
# Sau một khoảng workload hoặc một giai đoạn điều tra
jcmd 12345 VM.native_memory summary.diff scale=MB
```

Các lệnh `baseline`, `summary`, `detail` và `*.diff` phải theo đúng cú pháp target báo trong `help VM.native_memory`. Nếu NMT chưa bật từ startup, command có thể báo tracking chưa được bật; không thể dùng jcmd để khôi phục allocation history đã xảy ra trước đó.

NMT có thể giúp quan sát nhóm `Thread`, `Class`, `Code`, `GC`, `Internal`, `Arena Chunk` và các vùng JVM khác tùy version. Nó không bao phủ mọi JNI/native library allocation, kernel memory, page cache hay toàn bộ RSS. So sánh NMT với `/proc/<pid>/smaps_rollup`, RSS và cgroup memory để tìm phần chênh lệch.

NMT `detail` có overhead lớn hơn `summary`; chỉ bật mức chi tiết cần thiết và kiểm thử trong điều kiện tải gần production.

## 12. Dùng JFR để thu thập chẩn đoán theo thời gian

Java Flight Recorder ghi các event runtime như CPU sampling, allocation, GC, thread park/monitor contention, class loading và socket/file I/O events tùy settings/JDK. JFR hữu ích khi một snapshot không đủ để hiểu diễn biến.

Kiểm tra recording hiện có:

```bash
jcmd 12345 JFR.check
```

Bắt đầu recording profile trong thời gian giới hạn:

```bash
jcmd 12345 JFR.start name=resource-incident settings=profile duration=5m filename=/var/diagnostics/resource-incident.jfr
```

Nếu cần dump một recording đang chạy:

```bash
jcmd 12345 JFR.dump name=resource-incident filename=/var/diagnostics/resource-incident-partial.jfr
```

Dừng recording khi đã thu đủ:

```bash
jcmd 12345 JFR.stop name=resource-incident
```

JFR command/options/settings phụ thuộc JDK version. Hãy xác nhận bằng `help JFR.start`, `help JFR.dump` và `help JFR.stop`. `profile` thường thu nhiều event hơn cấu hình continuous/low-overhead mặc định; giới hạn duration, max size/age và lưu file trên volume phù hợp.

Recording có thể chứa thông tin nhạy cảm như class/method names, file path, socket endpoint, SQL hoặc event payload tùy cấu hình. Hạn chế quyền đọc, lọc dữ liệu và xóa theo retention policy.

## 13. Mức tác động của diagnostic command

Mức tác động phụ thuộc heap size, collector, JDK build, process load và loại command. Bảng sau là phân loại định tính để lập thứ tự thu thập, không phải cam kết latency:

| Nhóm | Ví dụ | Cách sử dụng |
|---|---|---|
| Thường nhẹ | `VM.version`, `VM.uptime`, `VM.flags`, `VM.info` | Bắt đầu điều tra và xác nhận runtime/config |
| Snapshot có output lớn | `Thread.print`, `GC.heap_info`, `VM.native_memory summary` | Thu khi cần; bảo vệ output và tránh lặp quá dày |
| Có thể cần safepoint/duyệt nhiều dữ liệu | `GC.class_histogram`, `GC.heap_dump` | Chỉ chạy khi có giả thuyết, cân nhắc pause và Full GC |
| Ghi dữ liệu theo thời gian | `JFR.start`, `JFR.dump`, `JFR.stop` | Giới hạn duration/size/age và kiểm tra recording overhead |

Ngay cả command thường nhẹ cũng có thể chậm khi JVM đang CPU-starved, safepoint bị trì hoãn hoặc attach listener không phản hồi. Tránh chạy nhiều diagnostic command nặng đồng thời.

## 14. jcmd và các công cụ khác của JDK

`jcmd` là một điểm vào cho nhiều diagnostic command. Các công cụ khác vẫn có vai trò:

| Công cụ | Dùng khi |
|---|---|
| `jcmd` | Gửi command tới JVM đang chạy, lấy heap/thread/NMT/JFR data |
| `jstack` | Lấy thread dump theo cách truyền thống; một số môi trường ưu tiên `jcmd Thread.print` |
| `jmap` | Một số thao tác heap/histogram; command và support phụ thuộc JVM version |
| `jstat` | Theo dõi GC/class loading counters theo chu kỳ, nếu JVM hỗ trợ |
| `jfr` | In/inspect/assemble JFR recording file ngoài process |
| JMX | Export runtime metrics và MBean state qua endpoint được bảo vệ |
| `jconsole`/Mission Control | Phân tích interactive qua JMX/JFR tùy môi trường |

Không chạy nhiều công cụ cùng lúc để thực hiện cùng một thao tác nặng, ví dụ hai heap dump hoặc histogram đồng thời. Điều đó có thể làm tăng safepoint, CPU và disk pressure.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Command jcmd khởi đầu | Bằng chứng cần ghép |
|---|---|---|
| Heap used tăng liên tục | `GC.heap_info`, `GC.class_histogram` | GC log, heap dump, allocation/retention analysis |
| Nghi heap leak | `GC.class_histogram`, sau đó heap dump nếu cần | Dominator tree, reference path, cache/queue metrics |
| CPU cao | `Thread.print`, JFR profile | `top -H`, `pidstat`, CPU throttling/container metrics |
| Thread tăng hoặc không tạo được thread | `Thread.print -l`, `VM.native_memory summary` | `/proc/<pid>/status`, `pids.current/max`, executor metrics |
| Native memory tăng | `VM.native_memory summary.diff` nếu NMT đã bật | RSS/PSS, `smaps_rollup`, direct buffer metrics, cgroup |
| GC pause dài | `GC.heap_info`, JFR | GC logs, allocation rate, live set, CPU/CPU throttling |
| Class/metaspace tăng | `VM.classloader_stats` nếu target hỗ trợ, `GC.class_histogram` | Class loading/unloading, classloader lifecycle |
| Process bị OOMKilled | Thu thập trước incident; sau kill không attach được | cgroup events, kernel log, container termination state |
| FD/socket tăng | jcmd không đủ để phân loại FD | `/proc/<pid>/fd`, `lsof`, `ss`, JMX FD gauge |

`VM.classloader_stats` là command HotSpot có thể có ở một số version; kiểm tra `help` trước khi dùng. Không coi bảng này là danh sách command bảo đảm tồn tại trên mọi JVM.

## 16. Thu thập bằng chứng trước khi process chết

Khi nghi OOM hoặc native memory exhaustion, process có thể chết trước khi operator kịp attach. Nên chuẩn bị trước:

- GC logging có timestamp và rotation/retention.
- Heap dump on Java OOME nếu dung lượng và dữ liệu nhạy cảm cho phép.
- NMT `summary` hoặc `detail` từ startup nếu cần native memory breakdown.
- JFR continuous/low-overhead recording với max age/size hợp lý.
- JVM flags/version/command line đã được lưu an toàn.
- Thread/heap/direct buffer/FD/pool metrics được export ra hệ thống ngoài process.
- Container memory/PID cgroup events và restart/termination reasons.

Không dựa vào shutdown hook để ghi chẩn đoán khi process có thể bị `SIGKILL`. Kernel kill không cho JVM chạy hook. Heap dump on OOME chỉ áp dụng cho Java OOME khi JVM còn khả năng thực thi; nó không tự tạo dump khi kernel kill process.

## 17. Thu thập output an toàn

Output command có thể dài. Redirect vào file có tên gắn với incident/time, nhưng chọn thư mục có quota và quyền truy cập phù hợp:

```bash
mkdir -p /var/diagnostics
jcmd 12345 VM.info > /var/diagnostics/vm-info.txt
jcmd 12345 Thread.print -l > /var/diagnostics/threads.txt
jcmd 12345 GC.heap_info > /var/diagnostics/heap-info.txt
```

Không ghi tất cả output vào writable layer nhỏ của container nếu volume đó có quota thấp. Kiểm tra disk space trước heap dump/JFR recording; output lớn có thể làm đầy disk, khiến log/temp write thất bại và tạo incident thứ hai.

Giới hạn quyền file theo nguyên tắc least privilege. Thread dump, system properties, heap dump và JFR có thể chứa dữ liệu nhạy cảm. Không gửi trực tiếp lên ticket/chat bên ngoài nếu chưa redact và tuân thủ policy.

## 18. Các lỗi thường gặp khi chạy jcmd

| Lỗi/tình huống | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| PID không xuất hiện trong `jcmd -l` | Sai namespace, process không phải JVM/HotSpot, quyền hoặc attach không hỗ trợ | Xác nhận PID/namespace, kiểm tra runtime và chạy trong đúng container/user |
| `AttachNotSupportedException` | Attach listener không khả dụng, target không phản hồi, attach bị disable hoặc quyền bị chặn | Kiểm tra startup flag, user, namespace, target health và JDK compatibility |
| `Operation not permitted` | User/capability/security policy không cho attach | Dùng đúng user/host context và quy trình operator được phép |
| `No such process` | PID sai hoặc process đã restart/thoát | Xác nhận PID mới, container restart count và timestamp |
| `Unknown diagnostic command` | Target JDK không hỗ trợ command | Chạy `jcmd <pid> help` và dùng command tương ứng version |
| `Native memory tracking is not enabled` | NMT chưa bật khi startup | Bật cho lần restart tiếp theo, không giả định có lịch sử cũ |
| Không ghi được dump/recording | Path không tồn tại, permission, volume read-only hoặc disk/quota đầy | Chọn path writable có đủ dung lượng và kiểm tra quota |
| Command trả chậm | Target đang safepoint/GC/CPU starvation hoặc command nặng | Đánh giá tác động, chờ có giới hạn hoặc dừng thao tác theo runbook |

Nếu process đang treo nặng, một command attach có thể timeout hoặc không hoàn tất. Đừng lặp command nặng liên tục; thu thập OS metrics và container evidence song song.

## 19. Quy trình điều tra thực tế

Một trình tự thực dụng khi service chậm hoặc cạn tài nguyên:

1. **Xác định target:** PID, container, namespace, user, JDK version và thời điểm incident.
2. **Xác nhận attach:** `jcmd -l`, `VM.version`, `VM.uptime`; nếu thất bại, ghi nhận nguyên nhân thay vì thử ngẫu nhiên.
3. **Lưu cấu hình:** `VM.command_line`, `VM.flags`, `VM.info` sau khi redact secret.
4. **Lấy snapshot ít tác động:** `GC.heap_info`, `Thread.print` và các metrics đang có.
5. **Chọn giả thuyết:** heap retention, thread leak, CPU hot loop, native memory, classloader hoặc I/O blocking.
6. **Thu dữ liệu sâu phù hợp:** NMT diff, JFR profile, class histogram hoặc heap dump.
7. **Đối chiếu OS/container:** RSS/PSS, cgroup memory, PID count, FD/socket, CPU throttling và restart reason.
8. **Gắn thời gian:** lưu timestamp, uptime, deploy version, traffic và command duration để so sánh.
9. **Bảo vệ artifact:** xác định quyền, vị trí, checksum nếu cần, retention và cách chuyển file an toàn.
10. **Kết luận theo bằng chứng:** phân biệt triệu chứng JVM, process và kernel; không suy ra leak chỉ từ một snapshot.

## 20. Ví dụ: heap tăng nhưng process RSS tăng nhanh hơn

Giả sử `GC.heap_info` cho thấy heap used ổn định quanh 1,2 GiB, nhưng RSS tăng từ 1,8 GiB lên 3,0 GiB trong cùng workload.

Hướng điều tra:

1. Kiểm tra `VM.flags` để xác nhận `-Xmx`, NMT và direct memory config.
2. Nếu NMT bật, lấy `VM.native_memory summary` và so với baseline/diff.
3. Đo `BufferPoolMXBean` để xem direct/mapped buffers.
4. Xem thread count và NMT `Thread` category để phát hiện thread stack growth.
5. Đối chiếu `/proc/<pid>/smaps_rollup`, RSS/PSS và cgroup `memory.current`.
6. Kiểm tra JNI/native library, allocator, memory mapping và page cache.

Nếu NMT không tăng nhưng RSS tăng, không kết luận số liệu sai. NMT không bao phủ mọi native allocation và kernel/page cache. Cần dùng OS-level evidence hoặc profiler/allocator instrumentation phù hợp.

## 21. Ví dụ: thread count tăng và CPU thấp

Nếu thread count tăng nhưng CPU thấp, nhiều thread có thể đang chờ I/O, connection pool, monitor hoặc queue. Lấy:

```bash
jcmd 12345 Thread.print -l > /var/diagnostics/threads-1.txt
jcmd 12345 VM.native_memory summary scale=MB
```

Sau một khoảng quan sát phù hợp, lấy thread dump thứ hai và so sánh thread ID, state, stack. Đối chiếu executor active/queue, JDBC pending, HTTP pending, socket state và `pids.current`.

Nếu nhiều thread cùng chờ `DataSource.getConnection()`, nguyên nhân có thể là pool saturation hoặc connection lease bị giữ lâu. Nếu thread tăng theo request và không giảm sau traffic hạ, kiểm tra thread-per-request design, executor lifecycle và thread leak.

## 22. Ví dụ: CPU cao nhưng heap ổn định

Heap ổn định không loại trừ CPU bottleneck. Dùng JFR profile trong cửa sổ ngắn và thread dump để xem:

- Hot method và stack sampling.
- Allocation rate dù live heap ổn định.
- GC worker CPU và pause.
- Monitor contention hoặc thread park.
- Serialization/compression/regex hoặc vòng lặp xử lý dữ liệu lớn.
- CPU throttling do container quota.

Đối chiếu JFR với `top -H`, `pidstat`, container CPU throttling và request latency. Nếu process bị cgroup CPU throttle, thread có thể tiến triển chậm dù code không có lock contention.

## 23. Những sai lầm thường gặp

- **Coi jcmd là công cụ remote:** nó attach process local; remote cần JMX/JFR/telemetry có bảo vệ.
- **Chạy PID 0 trên production:** có thể gửi command tới nhiều JVM. Chọn PID cụ thể.
- **Dùng sai PID trong container:** host/container PID namespace khác nhau. Xác định namespace và user.
- **Dùng JDK bất kỳ:** command/option có thể không tương thích. Hỏi `help` của target.
- **Giả định mọi JVM hỗ trợ NMT/JFR:** kiểm tra vendor/version và startup flags.
- **Chạy heap dump/histogram liên tục:** có thể gây pause, CPU và disk pressure. Bắt đầu bằng snapshot nhẹ.
- **Cho rằng heap dump giải thích toàn bộ RSS:** dump chỉ phản ánh Java heap; native/OS cần dữ liệu riêng.
- **Cho rằng NMT bằng RSS:** NMT không bao phủ mọi native/JNI/kernel allocation.
- **Coi thread dump là CPU profile:** snapshot stack không đo CPU time; dùng JFR/OS profiling.
- **Lưu output không kiểm soát:** command line/properties/dump có thể chứa secret hoặc dữ liệu cá nhân.
- **Đợi process OOM kill rồi mới chạy jcmd:** process đã chết thì không attach được. Chuẩn bị telemetry từ trước.
- **Không kiểm tra disk quota:** heap dump/JFR có thể làm đầy volume và gây sự cố thứ cấp.
- **Suy luận leak từ một snapshot:** phải so sánh trend, workload và resource owner.

## 24. Checklist vận hành

- Đã xác nhận đúng PID, container, namespace, user và JDK version chưa?
- Target có hỗ trợ Attach API và attach mechanism đang bật không?
- Đã chạy `jcmd <pid> help` để kiểm tra command/option chưa?
- Đã lưu VM version, command line và flags thực tế một cách an toàn chưa?
- Heap summary có được so sánh theo thời gian và GC log không?
- Thread dump có được đối chiếu với OS thread/CPU và pool metrics không?
- NMT đã được bật từ startup nếu cần native memory diagnosis chưa?
- JFR recording có duration/max size và retention giới hạn không?
- Heap dump có đủ disk, permission, privacy và retention không?
- Output có được redact secret và dữ liệu nhạy cảm trước khi chia sẻ không?
- Có OS/container evidence cho RSS, cgroup, PID, FD, socket và CPU throttling không?
- Đã tránh command nặng đồng thời hoặc lặp lại quá dày chưa?
- Có telemetry ngoài process để giữ bằng chứng khi JVM bị `SIGKILL` không?
- Kết luận có phân biệt Java heap, JVM native, process RSS và cgroup accounting không?

## 25. Kết luận

`jcmd` là công cụ chẩn đoán trực tiếp JVM đang chạy. Các command như `VM.version`, `VM.flags`, `GC.heap_info`, `GC.class_histogram`, `Thread.print`, `VM.native_memory` và `JFR.*` giúp xác định cấu hình, heap, object, thread, native memory và hoạt động runtime. Hãy dùng `help` của target để xác nhận command/option theo đúng JDK version.

Trong production, bắt đầu bằng lệnh ít tác động, chọn đúng PID/user/namespace và giới hạn thời gian/khối lượng dữ liệu. Heap dump, histogram và NMT detail có thể gây pause hoặc overhead; dump/recording cần disk quota, quyền truy cập và retention rõ ràng. `jcmd` không đo thay toàn bộ hệ điều hành: ghép kết quả với RSS/PSS, cgroup events, FD/socket, PID limit, CPU throttling và application pool metrics. Khi process có thể bị OOM kill, hãy chuẩn bị GC log, NMT, JFR và telemetry từ trước vì sau `SIGKILL` không còn JVM để attach và thu thập.
