# Đối chiếu chỉ số JVM với công cụ tiến trình và hệ điều hành

## 1. Mục tiêu điều tra: nối số liệu JVM với bằng chứng bên ngoài

Khi service chậm, tăng memory, tạo nhiều thread hoặc cạn socket, một dashboard JVM riêng lẻ thường chưa đủ để xác định nguyên nhân. JVM mô tả trạng thái heap, GC, thread và runtime; hệ điều hành mô tả CPU time, resident memory, I/O, file descriptor và socket; cgroup mô tả tài nguyên bị tính cho container. Các nguồn đo những lớp khác nhau của cùng một process.

Điều tra cần trả lời:

- JVM đang dùng heap, metaspace, direct buffer và thread như thế nào?
- Process Java đang tiêu thụ CPU, RSS, I/O và file descriptor bao nhiêu?
- Container đang bị giới hạn hoặc pressure ở CPU/memory/PID ra sao?
- Số liệu có tăng cùng thời điểm hay chỉ trùng nhau trong một snapshot?
- Thay đổi nào xảy ra trước: allocation, GC, queue growth, CPU throttling hay request latency?
- Có bằng chứng nào phân biệt leak, workload burst, cấu hình sai và giới hạn hạ tầng?

Không cộng hoặc so sánh trực tiếp các số liệu khác phạm vi. Heap used là một phần của memory JVM; RSS là trang bộ nhớ resident của process; cgroup memory current là memory được tính cho nhóm process. Ba số có thể khác nhau mà không có metric nào sai.

## 2. Ba lớp quan sát và phạm vi của mỗi lớp

| Lớp | Nguồn thường dùng | Điều nó đo | Giới hạn cần nhớ |
|---|---|---|---|
| JVM | JMX, MXBeans, jstat, jcmd, GC log, JFR | Heap, GC, class loading, Java thread, runtime flags | Không thấy mọi native allocation hoặc tài nguyên kernel |
| Process | ps, top, pidstat, /proc/PID, lsof | CPU time, RSS, thread/task, FD, I/O của process | Không tự phân biệt object Java hoặc từng pool |
| Container/node | cgroup, vmstat, mpstat, iostat, sar, node metrics | Quota, throttling, memory pressure, CPU và I/O contention | Có thể bao gồm sidecar/process khác hoặc tải của node |

JMX thường cung cấp gauge hiện tại, counter tích lũy hoặc histogram do agent/exporter tạo ra. jstat và jcmd là snapshot/diagnostic command. Công cụ hệ điều hành thường lấy mẫu theo khoảng thời gian. Cần xác định metric là current value, cumulative counter, rate hay percentile trước khi so sánh.

Ghi rõ PID Java, container name, Pod UID, image digest, node, process start time và thời điểm deploy. PID có thể được tái sử dụng sau restart; không ghép dữ liệu chỉ bằng PID nếu process start time khác nhau.

## 3. Thiết lập mốc thời gian và baseline

Trước khi điều tra, xác định cửa sổ có sự cố và lấy baseline cùng loại tải khi service khỏe.

Thu thập:

- Thời điểm bắt đầu tăng latency/error và thời điểm restart/OOM.
- Request rate, concurrency, payload size và queue depth.
- CPU, memory, GC, thread và pool metrics.
- Process start time, PID và container restart count.
- Cgroup CPU/memory/PID limits và các counter throttling/OOM.
- Deploy/config change, autoscaling, rollout và hoạt động batch định kỳ.

Dùng timestamp đồng bộ giữa application log, JFR, GC log, Prometheus và hệ điều hành. Nếu nguồn dùng timezone hoặc độ phân giải khác nhau, chuẩn hóa trước khi ghép. Đối với elapsed time trong code, dùng monotonic clock; timestamp wall clock chỉ để liên hệ sự kiện giữa các hệ thống.

Đừng kết luận từ hai snapshot cách nhau quá xa. Ví dụ heap used có thể giảm sau GC trong khi RSS chưa giảm vì allocator/JVM giữ lại vùng memory đã commit. Lấy mẫu đủ dày để thấy thứ tự sự kiện, nhưng không tạo polling quá dày gây thêm tải.

Một baseline hữu ích có cả trạng thái idle, steady-state và peak workload. Ghi median, p95/p99 hoặc max theo đúng loại metric; không so sánh p99 của một cửa sổ với max của cửa sổ khác.

## 4. Xác định đúng process và đúng container

Trong Linux, tìm PID process Java và command line:

~~~sh
ps -eo pid,ppid,user,lstart,etime,stat,%cpu,%mem,rss,vsz,args
pgrep -a java
~~~

Trong container, PID nhìn từ host có thể khác PID trong PID namespace. Lệnh chạy bên trong container thường thấy PID 1 cho Java, trong khi node thấy PID host khác. Xác minh mapping bằng runtime/container tooling và không ghép metric host PID với PID container một cách tùy tiện.

Trên Kubernetes, lấy Pod và container cụ thể:

~~~sh
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE -o json
~~~

Đối chiếu container name, imageID, restart count, node, start time và termination reason. Nếu Pod có sidecar, init container hoặc process phụ, xác định metric nào thuộc từng container và metric nào thuộc cả Pod/node.

Trong Docker, có thể xem PID host và cấu hình container bằng docker inspect. Khi dùng exec vào container, nhớ rằng các lệnh chỉ thấy namespace và công cụ được image cung cấp. Không coi PID 1 của container là PID 1 của host.

## 5. Chọn công cụ theo câu hỏi

| Câu hỏi | JVM | Process/OS | Container |
|---|---|---|---|
| Heap tăng vì đâu? | JMX MemoryPool, jstat, GC log, JFR | RSS/smaps để đối chiếu | memory.current và memory.stat |
| CPU process cao? | JFR, thread dump, ThreadMXBean | pidstat, top -H, /proc/PID/task | cpu.stat, cpu.max |
| Nhiều thread? | ThreadMXBean, jcmd Thread.print | /proc/PID/status, task count | pids.current/max |
| Native memory tăng? | NMT, direct buffer metrics | RSS, smaps_rollup | memory.current/stat |
| FD/socket tăng? | Pool/client metrics | lsof, /proc/PID/fd, ss | PID/container FD view |
| I/O chậm? | Application latency, JFR | pidstat -d, iostat, vmstat | storage/network metrics |
| Process bị kill? | GC/error log nếu còn | kernel log, process exit | OOMKilled, memory.events |

Dùng nhiều công cụ để xác minh cùng một giả thuyết. Ví dụ, JMX báo heap ổn nhưng RSS tăng thì kiểm tra NMT, direct buffer, thread count và cgroup memory; không kết luận ngay rằng JVM bị memory leak.

## 6. Thu thập snapshot an toàn

Bắt đầu bằng lệnh đọc nhẹ, giới hạn số lần và thời gian chạy:

~~~sh
date -Is
ps -p PID -o pid,ppid,lstart,etime,stat,%cpu,%mem,rss,vsz,nlwp,args
cat /proc/PID/status
cat /proc/PID/limits
~~~

Trong đó:

- /proc/PID/status có VmRSS, VmSize, Threads và các trường trạng thái process.
- /proc/PID/limits có soft/hard limits như Max open files.
- nlwp trong ps thường biểu thị số lightweight process/task, hữu ích để so với thread count.
- RSS thường được biểu diễn theo KB trong /proc; kiểm tra đơn vị trước khi chuyển đổi.

Snapshot chỉ cho biết một thời điểm. Lấy lại cùng nhóm lệnh theo chu kỳ để quan sát xu hướng, đồng thời ghi timestamp. Nếu PID đã biến mất hoặc đổi start time, đánh dấu chuỗi quan sát bị ngắt thay vì nối dữ liệu cũ với process mới.

Không chạy heap dump, class histogram hoặc profiler nặng ngay ở bước đầu. Chúng có thể tạo safepoint, pause, CPU hoặc disk I/O đáng kể. Bắt đầu từ metric nhẹ, thu hẹp giả thuyết rồi mới chọn diagnostic có chi phí phù hợp.

## 7. Đọc các MXBean quan trọng của JVM

JMX cung cấp các MXBean chuẩn để quan sát runtime. Cần hiểu mỗi bean phản ánh một phần trạng thái:

| Bean | Chỉ số đáng chú ý | Cách dùng |
|---|---|---|
| MemoryMXBean | HeapMemoryUsage, NonHeapMemoryUsage | Theo dõi heap/non-heap tổng |
| MemoryPoolMXBean | used, committed, max theo pool | Tìm pool Eden, Survivor, Old Gen, Metaspace hoặc Code Cache đang tăng |
| GarbageCollectorMXBean | CollectionCount, CollectionTime | Tính số lần GC và thời gian tích lũy theo delta |
| ThreadMXBean | ThreadCount, PeakThreadCount, DaemonThreadCount, TotalStartedThreadCount | Theo dõi thread hiện tại, peak và tốc độ tạo thread |
| ClassLoadingMXBean | LoadedClassCount, TotalLoadedClassCount, UnloadedClassCount | Phát hiện class loading tăng liên tục hoặc unload bất thường |
| CompilationMXBean | TotalCompilationTime nếu hỗ trợ | Đối chiếu JIT activity và CPU |
| BufferPoolMXBean | count, totalCapacity, memoryUsed theo buffer pool | Theo dõi direct/mapped buffer mà JVM công bố |
| OperatingSystemMXBean | availableProcessors và extension metrics tùy JDK | Đối chiếu processor và process/system load |

MemoryUsage có các trường used, committed, max. committed là vùng JVM đã cam kết cho pool; used là phần đang sử dụng; max có thể không xác định và được biểu diễn bằng -1. Không cộng max của mọi pool một cách máy móc vì cách pool được quản lý phụ thuộc collector và JVM.

BufferPoolMXBean giúp quan sát direct và mapped buffer do JVM quản lý. Nó không bao quát mọi native allocation từ JNI hoặc thư viện bên thứ ba. Nếu direct memory metrics tăng cùng RSS, hãy đối chiếu với NMT và cgroup memory.

## 8. Counter tích lũy: so sánh delta thay vì giá trị tuyệt đối

Nhiều MXBean trả counter từ lúc JVM khởi động, chẳng hạn GC count/time, total loaded classes và total started threads. Giá trị lớn sau nhiều ngày không tự chứng minh sự cố.

Tính rate trong cửa sổ bằng chênh lệch counter chia cho thời gian giữa hai lần lấy mẫu:

~~~text
rate = (counter_at_t2 - counter_at_t1) / (t2 - t1)
~~~

Ví dụ GC time rate là delta GC time chia cho delta wall time. Đây là tỷ lệ thời gian tích lũy mà các collector báo cáo trong cửa sổ. Nó không nhất thiết bằng phần trăm CPU process, vì GC có thể chạy song song trên nhiều thread và counter semantics khác nhau giữa collector.

Nếu counter giảm, reset hoặc process start time đổi, có thể JVM đã restart hoặc counter không còn cùng chuỗi. Bắt đầu một time series mới và gắn với process identity mới.

Đối với gauge như heap used hoặc thread count, lưu giá trị theo thời gian và thống kê peak/percentile. Đối với cumulative counter, chuyển thành rate/delta trước khi vẽ dashboard.

## 9. Kiểm tra heap và GC bằng jstat

jstat đọc một số performance counter của HotSpot. Ví dụ:

~~~sh
jstat -gcutil PID 1000 10
jstat -gc PID 1000 10
jstat -gccapacity PID 1000 10
~~~

- -gcutil hiển thị phần trăm sử dụng các vùng heap và counter GC.
- -gc hiển thị dung lượng và counter chi tiết hơn.
- -gccapacity giúp xem capacity của các vùng heap.

Các cột và ý nghĩa cụ thể có thể thay đổi theo collector và JDK. Đọc header output của chính phiên bản đang chạy, không copy dashboard column mapping từ một JDK khác.

Khi điều tra Old Gen tăng:

1. Lấy mẫu qua nhiều chu kỳ GC.
2. Xem Old Gen có giảm sau major/mixed/full collection không.
3. Đối chiếu GC count/time và allocation rate.
4. Xem RSS/cgroup memory có tăng cùng heap hay không.
5. Nếu cần, dùng JFR hoặc heap analysis theo quy trình an toàn.

Old Gen tăng trước GC rồi giảm sau GC có thể là workload bình thường. Post-GC occupancy tăng dần qua nhiều chu kỳ có thể gợi ý retention/leak, nhưng cần loại trừ cache warm-up, traffic growth và classloader lifecycle.

jstat thường nhẹ hơn heap dump nhưng vẫn là sampling tool. Không chạy nhiều tiến trình jstat với chu kỳ quá ngắn trên một fleet lớn.

## 10. Dùng jcmd theo mức độ tác động

jcmd cung cấp diagnostic command cho JVM. Chọn lệnh theo chi phí:

| Lệnh | Mục đích | Lưu ý |
|---|---|---|
| VM.command_line | Xem command line của VM | Thường nhẹ |
| VM.flags / VM.flags -all | Xem effective flags | Thường nhẹ |
| GC.heap_info | Snapshot heap | Nhẹ hơn heap dump |
| Thread.print | Thread dump | Có thể tạo output lớn và cần safepoint |
| VM.native_memory summary | Xem NMT summary | Cần bật NMT lúc startup |
| GC.class_histogram | Histogram theo class | Có thể tốn CPU/safepoint, tùy option/runtime |
| GC.heap_dump | Tạo heap dump | Có thể pause, tạo file lớn và chứa dữ liệu nhạy cảm |
| JFR.start / JFR.dump | Bắt và xuất flight recording | Cần giới hạn duration, size và nơi lưu |

Ví dụ thu thập snapshot cơ bản:

~~~sh
jcmd PID VM.command_line
jcmd PID VM.flags -all
jcmd PID GC.heap_info
jcmd PID Thread.print
~~~

Trước khi chạy lệnh nặng, xác nhận dung lượng disk, quyền truy cập, tác động pause và chính sách dữ liệu. Dùng timeout ở phía orchestration nếu công cụ có hỗ trợ; không tự kill process Java chỉ vì diagnostic command chậm.

## 11. GC log: nối hoạt động collector với latency và CPU

GC log cho biết thời điểm, loại collection, pause duration, heap before/after và một số thông tin concurrent phase. Cách bật logging phụ thuộc JDK:

- JDK 9 trở lên thường dùng unified logging qua -Xlog:gc*.
- JDK 8 dùng các flag GC logging legacy; cú pháp phụ thuộc update/vendor.

Không thêm flag mới vào process production đang chạy nếu cần restart chỉ để lấy log, trừ khi thay đổi đã được phê duyệt. Với service đã có GC log, giữ timestamp, rotation và retention phù hợp.

Khi phân tích:

- Tần suất young/mixed/full GC và tổng pause time.
- Heap occupancy trước/sau collection.
- Old Gen sau collection có tăng theo thời gian không.
- Concurrent cycle kéo dài cùng CPU throttling hay không.
- Allocation failure hoặc evacuation failure.
- Humongous allocation, promotion pressure và metaspace growth nếu collector báo.

GC pause tăng cùng request latency là một tương quan cần kiểm tra. Xem trace/request timeline để biết latency có trùng pause hay không; không kết luận GC là nguyên nhân chỉ vì hai metric cùng cao trong một giờ.

## 12. JFR để nối allocation, thread và CPU

Java Flight Recorder có thể cung cấp timeline về allocation, GC, thread scheduling, monitor contention, socket/file I/O và execution sample, tùy JDK version, recording settings và event configuration.

Ví dụ ghi ngắn một recording trong JVM hỗ trợ JFR:

~~~sh
jcmd PID JFR.start name=resource-investigation settings=profile duration=60s filename=/tmp/resource-investigation.jfr
~~~

Kiểm tra cú pháp và khả năng hỗ trợ trên đúng JDK. Nếu recording được lưu sau khi kết thúc, lấy file theo quy trình an toàn; không để file JFR lớn tích tụ trong ephemeral storage.

JFR giúp trả lời:

- Thread nào tiêu thụ CPU hoặc bị block?
- Allocation hot spot nằm ở class/method nào?
- GC event và allocation burst có trùng thời điểm latency tăng?
- Có monitor contention hoặc socket/file I/O chậm?
- Thread bị park, sleep hay chờ lock trong bao lâu?

JFR sample không phải lúc nào cũng là trace đầy đủ của mọi event. Sampling có thể bỏ lỡ sự kiện ngắn; cấu hình profile có overhead. Chọn recording duration và event set theo câu hỏi điều tra.

## 13. Đo CPU process bằng pidstat và top

Để biết process Java thực sự tiêu thụ CPU theo thời gian, dùng pidstat:

~~~sh
pidstat -u -p PID 1 10
pidstat -w -p PID 1 10
~~~

- -u lấy CPU utilization của process.
- -w lấy voluntary và nonvoluntary context switch.
- Khoảng 1 giây trong 10 lần lấy mẫu là ví dụ; chọn chu kỳ theo độ dài sự cố.

Có thể xem từng thread:

~~~sh
top -H -p PID
pidstat -t -u -p PID 1 10
~~~

top -H và pidstat -t giúp tìm native thread đang tiêu thụ CPU. Đối chiếu thread ID với Java thread dump hoặc JFR. Linux TID thường ở dạng số thập phân; một số thread dump biểu diễn native ID ở dạng hexadecimal, cần chuyển đổi đúng trước khi ghép.

%CPU của process phụ thuộc cách công cụ hiển thị và cấu hình mode. Trên Linux, một process có thể hiển thị hơn 100% khi dùng nhiều core. Đọc header/tool mode và so với CPU quota/cpuset trước khi kết luận process vượt limit.

CPU cao trong process không nhất thiết do request handler. GC worker, JIT compiler, compression, crypto, logging, agent hoặc busy loop cũng có thể tiêu thụ CPU. Dùng JFR/thread dump để tìm loại thread và stack tương ứng.

## 14. Đọc /proc/PID để đối chiếu memory và thread

Các file /proc cung cấp dữ liệu kernel về process:

~~~sh
cat /proc/PID/status
cat /proc/PID/stat
cat /proc/PID/limits
cat /proc/PID/io
~~~

Một số trường hữu ích:

| File/field | Ý nghĩa |
|---|---|
| VmSize | Virtual address space |
| VmRSS | Resident set size |
| RssAnon | Resident anonymous memory |
| RssFile | Resident file-backed memory |
| VmSwap | Swap được tính cho process nếu có |
| Threads | Số kernel task/thread của process |
| voluntary_ctxt_switches | Context switch tự nguyện |
| nonvoluntary_ctxt_switches | Context switch bị scheduler chuyển |
| /proc/PID/io | Số byte read/write theo accounting của kernel |

Các trường và accounting có thể khác theo kernel. VmRSS là số liệu resident gần đúng tại thời điểm đọc, không phải heap usage. VmSize bao gồm virtual mappings, không đồng nghĩa RAM vật lý đang dùng.

So sánh Threads trong /proc/PID/status với ThreadMXBean.getThreadCount(). Chúng có thể lệch vì JVM có virtual thread, native thread, timing khác nhau hoặc process có thread ngoài JVM. Không kỳ vọng mọi virtual thread đều xuất hiện như một kernel task.

## 15. Phân tích RSS bằng smaps và pmap

Khi RSS tăng mà heap không tăng tương ứng, cần xem mapping nào chiếm memory:

~~~sh
cat /proc/PID/smaps_rollup
pmap -x PID
~~~

smaps_rollup tổng hợp RSS/PSS và một số thông tin mapping nếu kernel hỗ trợ. pmap -x hiển thị mapping theo process. Dùng để tìm xu hướng anonymous/file-backed memory, shared pages và mapping lớn.

- RSS tính toàn bộ trang resident được map vào process; shared page có thể được tính vào RSS của nhiều process.
- PSS chia sẻ chi phí shared page theo tỷ lệ mapping và hữu ích hơn khi phân bổ giữa nhiều process.
- Private clean/dirty và shared clean/dirty giúp phân biệt loại trang, nhưng không xác định trực tiếp object Java nào đang giữ chúng.

Nếu RSS tăng, heap used ổn định:

1. Kiểm tra direct/mapped buffer metrics.
2. Xem NMT summary/diff nếu NMT đã bật.
3. So sánh RssAnon, RssFile và PSS.
4. Kiểm tra thread count và stack.
5. Xem JNI/native library, allocator, memory mapping và process phụ.
6. Đối chiếu cgroup memory.current/stat.

Không cộng RSS của các process để suy ra cgroup usage mà không xử lý shared pages và memory được tính ngoài process. Không coi PSS hoặc RSS là con số thay thế hoàn hảo cho cgroup accounting.

## 16. Theo dõi I/O và CPU pressure trên node

Một process có thể chậm do storage hoặc node pressure dù CPU và heap không cao.

Các lệnh hữu ích:

~~~sh
pidstat -d -p PID 1 10
iostat -xz 1 10
vmstat 1 10
mpstat -P ALL 1 10
~~~

- pidstat -d: I/O của process theo interval nếu kernel cung cấp.
- iostat -xz: throughput, queue và latency thiết bị block.
- vmstat: runnable task, blocked task, swap, paging, interrupt và CPU state.
- mpstat: CPU utilization theo processor.

Nếu service ghi log, spill file hoặc heap dump vào cùng volume, I/O có thể ảnh hưởng request latency. Container storage layer, network filesystem và ephemeral volume có thể có đặc tính khác local disk.

Đối chiếu process I/O với node/device I/O. Một process có write thấp nhưng thiết bị vẫn bận có thể do workload khác. Ngược lại, iostat cho thấy device latency cao chưa chứng minh Java process là nguồn tạo I/O.

Kiểm tra cgroup I/O controller nếu cần phân biệt workload của container với node; tên file và metric phụ thuộc cgroup version và runtime.

## 17. File descriptor và socket

Số FD của process có thể lấy từ:

~~~sh
ls /proc/PID/fd | wc -l
cat /proc/PID/limits
lsof -p PID
~~~

lsof không có sẵn trong mọi image và có thể tốn thời gian khi process mở rất nhiều FD. Dùng /proc/PID/fd để snapshot nhanh, rồi chọn lsof khi cần phân loại file, pipe, socket và deleted-but-open file.

Kiểm tra socket:

~~~sh
ss -tanp
ss -s
~~~
ss có thể cho biết TCP state, listening socket và connection count. Quyền truy cập PID/process information phụ thuộc user và network namespace.

Đối chiếu FD/socket count với metric connection pool, HTTP client pool, request in-flight và thread đang chờ I/O. Một FD là kernel handle; một HTTP/2 stream hoặc request không nhất thiết tương ứng một socket riêng. Connection pool lease cũng khác số TCP connection.

Nếu FD tăng đều nhưng connection pool size không tăng, kiểm tra file/log/pipe, DNS/TLS, socket ngoài pool hoặc leak ở native library. Nếu CLOSE_WAIT tăng, tìm phía local chưa đóng socket sau khi peer đóng. Nếu TIME_WAIT tăng, xem connection churn và ephemeral port behavior thay vì kết luận FD leak ngay.

## 18. Công cụ hệ điều hành trong container tối giản

Image production có thể không có ps, top, pidstat, lsof, ss hoặc shell. Không thêm package trực tiếp vào container đang chạy nếu quy trình release không cho phép.

Có thể dùng:

- /proc và cgroup files đã được mount.
- kubectl exec cho các lệnh có sẵn trong image.
- Ephemeral debug container hoặc node diagnostic tool theo chính sách cluster.
- Metrics agent đã triển khai trên node/container.
- JFR/JMX từ process Java nếu được bật và bảo vệ.

Khi dùng debug container, xác minh nó nhìn đúng PID namespace, network namespace và cgroup cần điều tra. Công cụ chạy trong debug container có thể chỉ phản ánh chính debug process nếu namespace không được chia sẻ đúng.

Không coi resource usage của debug container là usage của Java container. Ghép theo container ID, PID mapping và cgroup path. Ghi lại thời điểm debug container được thêm vì chính nó cũng tiêu thụ CPU/memory.

## 19. Đối chiếu process với cgroup và node

Process metrics không cho biết toàn bộ tài nguyên bị tính cho container. Trên Linux cgroup v2, kiểm tra các file đã xác định theo membership và mount:

~~~sh
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

- memory.current cho biết memory đang được tính cho cgroup.
- memory.events cho biết các sự kiện pressure/limit/OOM theo counter của controller.
- cpu.stat có usage và throttling counters.
- pids.current/pids.max cho biết mức dùng và giới hạn task trong cgroup.

Đọc delta của counter qua các interval. Nếu oom_kill tăng trong cửa sổ restart, đó là bằng chứng mạnh về cgroup OOM kill. Nếu memory.current sát memory.max nhưng không có OOM event, service có thể đang gần ngưỡng và cần kiểm tra xu hướng/ancestor limit.

Trên cgroup v1, tên file và cách biểu diễn khác; lấy đúng controller mount, ví dụ memory.usage_in_bytes, memory.limit_in_bytes, memory.failcnt, cpu.stat hoặc cpuacct.stat, cpu.cfs_quota_us và cpu.cfs_period_us. Không copy path của cgroup v2 sang v1.

Nếu có Linux Pressure Stall Information (PSI), xem /proc/pressure/cpu, /proc/pressure/memory và /proc/pressure/io hoặc file pressure tương ứng của cgroup. PSI thể hiện thời gian task bị stall do resource pressure; đọc avg10/avg60/avg300 và total theo đúng semantics. PSI cao cùng latency tăng giúp nhận diện pressure ngay cả khi utilization trung bình không đạt 100%.

Ở Kubernetes, đối chiếu với Pod events, restart reason, OOMKilled và node condition. Container memory limit, Pod eviction do node pressure và node-level OOM là các sự kiện khác nhau; không gộp thành một nguyên nhân duy nhất.

## 20. Ma trận đối chiếu JVM và hệ điều hành

| Dấu hiệu JVM | Dấu hiệu process/OS | Diễn giải cần kiểm chứng |
|---|---|---|
| Heap used tăng | RSS và cgroup memory tăng | Heap retention/allocation có thể là nguồn tăng |
| Heap used ổn, RSS tăng | RssAnon hoặc mapping tăng | Native allocation, direct buffer, thread stack hoặc allocator |
| Heap committed tăng, used ổn | RSS có thể tăng hoặc giữ nguyên | JVM mở rộng vùng commit; chưa đủ kết luận leak |
| GC time tăng | CPU process hoặc throttling tăng | GC work có thể cạnh tranh CPU; xem JFR và cpu.stat |
| ThreadMXBean tăng | Threads/pids.current tăng | Platform thread growth hoặc thread leak có thể xảy ra |
| ThreadMXBean ổn, pids tăng | OS task tăng | Native thread/process phụ hoặc khác biệt namespace |
| BufferPool memoryUsed tăng | RSS/cgroup memory tăng | Direct/mapped buffer có thể đóng góp |
| FD/socket count tăng | Pool metric ổn định | File, pipe, native socket hoặc client ngoài pool |
| Request latency tăng | CPU không cao, I/O wait/PSI tăng | Storage/network/node pressure hoặc dependency wait |
| JVM không log OOME | Pod OOMKilled, oom_kill counter tăng | Kernel kill process trước khi JVM ghi lỗi |

Bảng này là tập giả thuyết để kiểm tra, không phải quy tắc kết luận tự động. Một số metric có thể tăng vì cùng một workload, nhưng chưa chắc metric này gây ra metric kia.

## 21. Ca điều tra: heap tăng và RSS tăng

Giả thuyết: ứng dụng giữ nhiều object hơn hoặc allocation vượt khả năng thu hồi.

Thu thập:

1. Heap used/committed/max và MemoryPoolMXBean theo thời gian.
2. jstat qua nhiều GC cycle hoặc GC log hiện có.
3. Post-GC Old Gen occupancy.
4. RSS/PSS và cgroup memory.current.
5. Allocation profile/JFR hoặc heap dump nếu cần và được phép.

Diễn giải:

- Heap used tăng trước GC nhưng post-GC trở về baseline: có thể là allocation burst bình thường.
- Post-GC Old Gen tăng qua nhiều cycle: kiểm tra cache, collection, listener, ThreadLocal, static reference và classloader retention.
- Heap tăng cùng RSS: heap có thể là phần đáng kể của memory growth; vẫn cần xem native/cgroup.
- Heap giảm sau GC nhưng RSS không giảm: JVM hoặc allocator có thể giữ lại vùng memory đã commit; kiểm tra committed, NMT và smaps trước khi kết luận leak.

Nếu tạo heap dump, dự trù disk bằng hoặc lớn hơn heap dump dự kiến, bảo vệ file vì có thể chứa dữ liệu nhạy cảm, và kiểm tra tác động pause trước khi chạy.

## 22. Ca điều tra: RSS tăng nhưng heap ổn định

Giả thuyết: memory tăng nằm ngoài heap hoặc ngoài Java object graph.

Thứ tự kiểm tra:

1. So sánh heap used, committed và max.
2. Xem BufferPoolMXBean direct/mapped buffer.
3. Xem NMT summary/diff nếu đã bật.
4. So sánh RssAnon, RssFile, PSS và smaps_rollup.
5. Kiểm tra thread count, Xss và stack growth.
6. Kiểm tra JNI/native library, mmap, allocator và sidecar/process phụ.
7. So sánh process RSS với cgroup memory.current/stat.

Ví dụ:

- Direct buffer tăng cùng BufferPool memoryUsed: kiểm tra lifecycle release và giới hạn direct memory.
- RssAnon tăng nhưng NMT ổn: native library hoặc allocator ngoài vùng NMT theo dõi có thể là nguyên nhân.
- RssFile tăng: xem file mapping, shared library, page cache và cách kernel tính cgroup.
- Thread count tăng cùng RSS: kiểm tra platform thread và stack.
- RSS process ổn nhưng cgroup memory tăng: tìm process khác hoặc memory được tính ở cấp cgroup.

Không dùng Xmx để giải thích mọi memory growth. Xmx chỉ giới hạn Java heap, không phải toàn bộ memory container.

## 23. Ca điều tra: CPU cao hoặc latency tăng

Bắt đầu bằng cách xác định CPU cao ở process, container hay node:

1. Lấy pidstat -u theo interval và xác nhận PID/start time.
2. Xem cpu.stat để kiểm tra throttling delta.
3. Xem mpstat/vmstat để phân biệt process bận với node contention.
4. Dùng top -H/pidstat -t để tìm TID tiêu thụ CPU.
5. Đối chiếu TID với thread dump hoặc JFR execution samples.
6. Kiểm tra GC time, JIT compilation, request rate và queue depth.

Các mẫu thường gặp:

- CPU process cao, throttling thấp: có thể là CPU-bound workload, busy loop, GC hoặc JIT.
- CPU process cao, cpu.stat throttling tăng: container chạm quota; thêm worker có thể làm contention nặng hơn.
- CPU process thấp, node CPU bận: service có thể bị chậm do scheduler contention.
- CPU thấp nhưng latency cao và I/O wait/PSI tăng: kiểm tra disk, network, lock hoặc dependency wait.
- GC time tăng cùng CPU: xem JFR và GC log để biết collector có thực sự tiêu thụ phần lớn CPU hay không.

CPU percentage là utilization trong cửa sổ, còn process CPU time là counter tích lũy. So sánh delta CPU time với elapsed time và số core/quota theo cùng đơn vị. Không dùng một snapshot top để giải thích một spike đã xảy ra trước đó.

## 24. Ca điều tra: thread count hoặc PID tăng

Đối chiếu ba nguồn:

- ThreadMXBean ThreadCount và TotalStartedThreadCount.
- /proc/PID/status Threads hoặc ps nlwp.
- cgroup pids.current/pids.max.

Nếu cả ba tăng cùng nhau, kiểm tra thread pool không bounded, thread-per-request, retry/blocking và thread leak. Dùng Thread.print hoặc JFR để phân nhóm stack/state.

Nếu OS Threads tăng nhưng ThreadMXBean ổn định, xem native thread từ JNI, profiler/agent, process phụ hoặc khác biệt PID namespace. Nếu ThreadMXBean tăng nhưng pids không tăng tương ứng, kiểm tra virtual threads và xác định metric đang đếm loại thread nào.

Tìm các nhóm thread:

- RUNNABLE và CPU hot stack.
- BLOCKED trên monitor.
- WAITING/TIMED_WAITING do queue, semaphore, socket hoặc scheduler.
- Thread pool worker idle so với active.
- Thread mới được tạo liên tục nhưng không kết thúc.

Thread dump là snapshot; lấy hai hoặc ba dump cách nhau một khoảng ngắn có thể phân biệt thread đang tiến triển với thread bị kẹt. Không kết luận deadlock chỉ từ một thread ở BLOCKED; tìm vòng chờ monitor hoặc dependency tương ứng.

## 25. Ca điều tra: FD/socket tăng hoặc cạn

Kết hợp:

- FD count từ /proc/PID/fd.
- Loại FD qua lsof hoặc symlink trong /proc/PID/fd.
- Socket state từ ss.
- Connection pool active/idle/pending.
- Request in-flight, timeout và thread chờ I/O.

Nếu FD count tăng mà pool size không tăng, kiểm tra file, pipe, log, deleted-but-open file, native socket và thư viện bên ngoài. Nếu socket count tăng cùng retry rate, kiểm tra retry storm và connection churn. Nếu CLOSE_WAIT tăng, tìm nơi ứng dụng chưa close socket sau khi peer đóng. Nếu TIME_WAIT tăng, xem tần suất tạo/đóng connection và ephemeral port range.

Không nhầm:

- FD count với TCP connection count.
- TCP connection count với HTTP/2 stream count.
- Connection pool size với pool lease đang được request sử dụng.
- TIME_WAIT với socket leak.
- CLOSE_WAIT với lỗi ở remote peer mà không xem lifecycle local.

Một connection pool có thể giữ socket idle có chủ đích. So sánh với configured max, idle timeout, pending acquire và xu hướng theo thời gian trước khi gọi là leak.

## 26. Đối chiếu trên Windows

Trên Windows host hoặc Windows container, vẫn giữ nguyên nguyên tắc so sánh JVM với process và hệ điều hành; chỉ thay công cụ OS.

Ví dụ PowerShell:

~~~powershell
Get-Process -Id PID |
  Format-List Id,StartTime,CPU,WorkingSet64,PrivateMemorySize64,HandleCount,Threads

Get-NetTCPConnection -OwningProcess PID
~~~

Các thuộc tính thường hữu ích:

- CPU là thời gian CPU tích lũy của process; lấy delta theo khoảng thời gian để tính rate.
- WorkingSet64 gần với resident working set, không phải Java heap.
- PrivateMemorySize64 là private bytes theo accounting của Windows, không phải toàn bộ memory container.
- HandleCount là số handle của process, không đồng nghĩa số TCP connection.
- Threads là số OS thread của process.

Performance Monitor hoặc Get-Counter có thể lấy Process, Thread, Memory, Processor và network counters theo interval. Tên counter có thể được bản địa hóa theo ngôn ngữ Windows. Process Explorer hữu ích để xem thread, handle và memory mapping khi được phép.

Đối chiếu CPU time, working set, private bytes và handle count với JMX/JFR. Không áp dụng trực tiếp RSS, /proc/PID hay cgroup file semantics của Linux cho Windows.

## 27. Runbook điều tra sự cố cạn tài nguyên

Thực hiện theo thứ tự từ bằng chứng ít tác động tới diagnostic sâu:

1. Xác định service, Pod/container, image digest, PID và process start time.
2. Ghi thời điểm sự cố, request rate, latency, error rate và restart/OOM reason.
3. Lấy snapshot JVM: heap pools, GC counters, thread count, buffer pools và effective flags.
4. Lấy snapshot process: CPU time, RSS, thread/task count, FD và I/O.
5. Lấy snapshot cgroup/node: memory current/events, CPU throttling, PID usage, PSI và device pressure nếu có.
6. Chuẩn hóa timestamp và đơn vị; tính delta cho counter.
7. Chọn một giả thuyết có thể kiểm chứng, ví dụ heap retention, native growth, CPU throttling hoặc FD leak.
8. Chạy diagnostic tương ứng: jstat, jcmd, thread dump, JFR, smaps hoặc lsof/ss.
9. So sánh với baseline cùng loại tải và kiểm tra thay đổi deploy/config.
10. Ghi bằng chứng, giả thuyết đã loại trừ, nguyên nhân có xác suất cao và bước xác minh tiếp theo.

Không chạy đồng thời nhiều heap dump, class histogram hoặc profiler nặng trên toàn bộ replica. Chọn một instance đại diện nếu điều kiện cho phép, giới hạn thời gian và ghi lại tác động của chính hoạt động điều tra.

Khi service đang gần OOM hoặc bị throttling mạnh, ưu tiên thu thập snapshot nhẹ và bảo toàn khả năng phục vụ. Một diagnostic command gây pause hoặc ghi file lớn có thể làm sự cố trầm trọng hơn.

## 28. Ghi bằng chứng để người khác có thể tái hiện

Mỗi lần điều tra nên lưu một bản ghi ngắn, có thể đối chiếu giữa các nhóm:

| Trường | Giá trị cần ghi |
|---|---|
| Incident/window | ID sự cố, start/end time và timezone |
| Workload | Request rate, concurrency, payload, batch activity |
| Runtime identity | Image digest, JDK vendor/version/build, application build |
| Process identity | Container, PID, process start time, restart count |
| JVM | Heap used/committed/max, GC delta, thread count, buffer pool |
| Process | CPU time delta, CPU%, RSS/PSS, task count, FD, I/O |
| Container/node | cgroup memory/current/events, CPU quota/throttling, PID limit, PSI |
| Diagnostic | Tool, command, timestamp, duration và output location |
| Result | Giả thuyết, bằng chứng ủng hộ/phản bác và bước tiếp theo |

Ghi đơn vị rõ ràng: bytes hay MiB, milliseconds hay seconds, cumulative count hay rate, process hay container. Nếu dùng Prometheus, ghi tên metric và label scope; nếu dùng jstat, lưu header output cùng JDK version.

Không lưu token, environment đầy đủ, heap dump hoặc JFR recording ở nơi công khai. Gắn quyền truy cập, retention và quy trình xóa cho artifact chứa dữ liệu ứng dụng. Chỉ giữ phần output cần thiết để tái hiện kết luận.

## 29. Những sai lầm thường gặp khi đối chiếu metric

- **So heap used với RSS như hai số tương đương:** RSS còn chứa native, mapped và các trang khác.
- **Coi committed là used:** JVM có thể giữ vùng memory đã commit sau GC.
- **Coi RSS bằng cgroup memory:** cgroup có thể tính memory ngoài process và shared/page cache theo controller.
- **Cộng RSS của nhiều process:** shared pages có thể bị đếm lặp.
- **Đọc counter tích lũy như rate:** cần tính delta theo thời gian.
- **Ghép dữ liệu chỉ bằng PID:** PID có thể được tái sử dụng sau restart.
- **So sánh snapshot khác cửa sổ:** không xác định được thứ tự sự kiện.
- **Coi mọi thread của JVM là OS task:** virtual thread không có một native thread cố định.
- **Coi CPU% là cùng semantics ở mọi tool:** cần biết cách chuẩn hóa theo core và quota.
- **Coi GC time là CPU utilization:** GC có thể chạy song song trên nhiều thread.
- **Kết luận leak từ một lần Old Gen cao:** cần post-GC trend qua nhiều cycle và workload baseline.
- **Kết luận native leak từ RSS tăng:** cần loại trừ direct buffer, mapping, thread stack, allocator và cgroup accounting.
- **Coi FD count là connection pool size:** FD còn có file, pipe và socket ngoài pool.
- **Chạy heap dump/class histogram quá sớm:** diagnostic có thể gây pause, CPU và disk pressure.
- **Chạy tool trong debug container rồi gán metric cho Java:** namespace và cgroup có thể khác.
- **Bỏ qua sidecar hoặc process phụ:** chúng có thể tiêu thụ tài nguyên cùng Pod hoặc cgroup.
- **Bỏ qua image/JDK identity:** metric semantics và diagnostic command có thể khác giữa version.
- **Không lưu đơn vị và timestamp:** bằng chứng không thể ghép hoặc tái hiện đáng tin cậy.

## 30. Checklist hoàn tất điều tra

- [ ] Xác định đúng service, container, image digest, PID và process start time.
- [ ] Ghi lại thời điểm sự cố, timezone, request rate và latency.
- [ ] Thu thập JVM heap, pool, GC, thread và buffer metrics.
- [ ] Lấy effective JVM flags và JDK version/build.
- [ ] Thu thập process CPU time, RSS/PSS, thread/task, FD và I/O.
- [ ] Thu thập cgroup memory/CPU/PID limits và pressure counters.
- [ ] Xác minh node pressure, device I/O và Pod restart/OOM events.
- [ ] Chuẩn hóa timestamp, đơn vị và scope của mọi metric.
- [ ] Tính delta/rate cho counter tích lũy.
- [ ] So sánh với baseline cùng workload.
- [ ] Viết giả thuyết có thể bác bỏ và chọn diagnostic ít tác động nhất.
- [ ] Đối chiếu ít nhất hai nguồn độc lập cho nguyên nhân chính.
- [ ] Ghi rõ metric nào là tương quan, metric nào là bằng chứng trực tiếp.
- [ ] Đánh giá tác động của heap dump, JFR, thread dump hoặc profiler.
- [ ] Lưu evidence an toàn cùng process/container identity.
- [ ] Ghi kết luận, nguyên nhân còn chưa chắc chắn và bước xác minh tiếp theo.
- [ ] Không thay Xmx, worker count hoặc resource limit trước khi xác định bottleneck.
- [ ] Kiểm tra lại sau remediation bằng cùng cửa sổ và workload tương đương.

## 31. Nguyên tắc kết luận

Điều tra cạn tài nguyên cần ghép ba lớp bằng chứng: metric JVM cho biết runtime và object/pool; công cụ process cho biết CPU, resident memory, thread, FD và I/O; cgroup/node cho biết giới hạn và pressure thực tế. Mỗi lớp có scope, đơn vị và thời điểm đo riêng.

Một kết luận đáng tin cậy cần nhận diện đúng process, tính delta cho counter, so sánh cùng cửa sổ tải và xác minh giả thuyết bằng ít nhất một nguồn độc lập. Heap ổn định không chứng minh memory ổn định; CPU thấp không loại trừ throttling hoặc I/O wait; thread count JVM không nhất thiết bằng kernel task count.

Bắt đầu bằng snapshot nhẹ, thu hẹp nguyên nhân rồi mới dùng JFR, thread dump, histogram hoặc heap dump. Ghi lại identity, timestamp, command, đơn vị và tác động của diagnostic để người khác có thể tái hiện.
