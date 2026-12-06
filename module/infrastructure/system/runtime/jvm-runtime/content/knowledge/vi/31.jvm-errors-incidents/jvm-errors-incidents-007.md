# Thu thập heap dump, log và bằng chứng khi xảy ra OOM

Khi một JVM gặp OutOfMemoryError (OOME) hoặc process bị hệ điều hành/container kết thúc vì thiếu bộ nhớ, việc đầu tiên cần làm là bảo toàn bằng chứng đủ để trả lời ba câu hỏi: loại bộ nhớ nào đã cạn, điều gì làm mức sử dụng tăng và process đã thất bại theo cơ chế nào. Một heap dump hữu ích cho object trên Java heap, nhưng không giải thích đầy đủ mọi loại OOM. GC log cho biết lịch sử thu gom; JFR giúp tìm allocation và hoạt động runtime; thread dump, Native Memory Tracking (NMT), số liệu hệ điều hành và cgroup bổ sung phần bộ nhớ nằm ngoài Java heap.

Bài học này hướng dẫn chuẩn bị JVM trước sự cố, thu thập dữ liệu khi JVM còn sống, xử lý trường hợp process đã chết đột ngột và ghép các nguồn thành một timeline điều tra. Trọng tâm là giữ lại dữ liệu gốc, ghi rõ thời điểm/PID/JDK/flags, tránh làm mất bằng chứng vì heap dump không ghi được hoặc vì log bị xoay vòng.

## 1. Phân biệt OOME trong JVM và OOM kill của hệ điều hành

### 1.1 OutOfMemoryError không chỉ có một nguyên nhân

`OutOfMemoryError` là lỗi Java được JVM ném khi không thể đáp ứng một yêu cầu cấp phát hoặc một giới hạn runtime liên quan. Thông điệp thường giúp khoanh vùng, nhưng cần xác nhận bằng metrics và dump.

| Thông điệp thường gặp | Khu vực cần điều tra đầu tiên | Bằng chứng hữu ích |
|---|---|---|
| `Java heap space` | Java heap không còn đủ chỗ cho allocation; có thể do live set lớn, leak, heap quá nhỏ hoặc allocation burst. | Heap dump, class histogram, GC log, JFR allocation. |
| `GC overhead limit exceeded` | JVM dành phần lớn thời gian cho GC nhưng thu hồi được rất ít heap. | GC log, heap dump, allocation/live-set trend. |
| `Metaspace` | Class metadata/native memory dành cho class metadata tăng hoặc giới hạn metaspace bị chạm. | Class loading/unloading log, class-loader stats, NMT. |
| `Compressed class space` | Không gian lưu compressed class pointers đã cạn hoặc đạt giới hạn. | Class-loader stats, class unloading, JVM flags. |
| `Direct buffer memory` | Direct `ByteBuffer` hoặc native buffer không được giải phóng kịp, hoặc giới hạn direct memory bị chạm. | JFR allocation, NMT, direct-buffer metrics, heap dump để tìm wrapper/reference. |
| `unable to create native thread` | Không tạo thêm OS thread được vì PID/thread limit, native memory, stack reservation/commit hoặc giới hạn OS. | Thread dump, thread count, NMT, cgroup `pids`, OS limits. |
| `Requested array size exceeds VM limit` | Yêu cầu array vượt giới hạn kích thước mà JVM hỗ trợ. | Stack trace, input size, allocation call path. |

Thông điệp không phải lúc nào cũng nêu toàn bộ root cause. Ví dụ `Java heap space` có thể do heap quá nhỏ so với workload hợp lệ, hoặc do object bị giữ ngoài ý muốn. Cần phân biệt hai trường hợp bằng retained object graph và yêu cầu nghiệp vụ.

### 1.2 OOM kill không nhất thiết tạo Java exception

Hệ điều hành hoặc container runtime có thể kill process khi vượt memory limit. Trong Linux, OOM killer thường kết thúc process bằng `SIGKILL`; JVM không có cơ hội ném `OutOfMemoryError`, ghi shutdown hook hoặc tự tạo heap dump.

Dấu hiệu thường gặp:

- Container status báo `OOMKilled` hoặc termination reason tương đương.
- Process exit code thường là 137 trong môi trường container, nhưng phải xác minh signal/status thực tế; không dùng riêng mã này làm bằng chứng duy nhất.
- Log ứng dụng dừng đột ngột, không có stack trace OOME hoặc shutdown log.
- Cgroup memory events tăng, đặc biệt bộ đếm `oom`/`oom_kill` trên cgroup v2.
- Kernel log hoặc node metrics ghi nhận OOM kill.

Heap dump on OOME không giúp nếu process bị SIGKILL trước khi JVM xử lý exception. Vì vậy cần thu thập memory metrics và recording trước sự cố, không chỉ trông chờ dump hậu kiểm.

### 1.3 Java heap, native memory và RSS là các đại lượng khác nhau

Java heap là nơi chứa object do GC quản lý. Process memory còn có:

- Metaspace và compressed class space.
- Code cache chứa mã máy JIT.
- Thread stacks và cấu trúc native cho thread.
- Direct buffers, JNI/native allocations và thư viện native.
- GC structures, compiler/runtime data, memory mapping và shared libraries.
- Bộ nhớ file-backed/shared, page cache và các thành phần khác tùy hệ điều hành.

`-Xmx` chỉ giới hạn Java heap tối đa. Nó không phải giới hạn tổng RSS của process. Một process có thể bị OOM kill dù heap used thấp hơn `-Xmx`, vì tổng native/committed memory cộng các process khác vượt container/host limit.

## 2. Chuẩn bị trước sự cố

### 2.1 Bật heap dump tự động khi OOME

Các JVM HotSpot thường hỗ trợ:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/myapp/heapdumps
```

Ví dụ chạy ứng dụng:

```bash
java \
  -Xms512m -Xmx2g \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/log/myapp/heapdumps \
  -jar app.jar
```

`HeapDumpPath` có thể là đường dẫn file cụ thể hoặc thư mục tùy JVM/version; kiểm tra behavior của runtime đang dùng. Nếu dùng thư mục, bảo đảm thư mục tồn tại, có quyền ghi và đủ dung lượng. Nên đặt dump trên volume có quota/retention phù hợp, không để heap dump lấp đầy filesystem root.

Heap dump có thể gần bằng hoặc lớn hơn đáng kể so với phần heap đang dùng, tùy object graph và format. Chụp dump cần thời gian, I/O và có thể gây pause đáng kể. Hãy thử nghiệm trong môi trường staging với heap size gần production.

### 2.2 Fatal error log

HotSpot có thể ghi fatal error log khi JVM gặp lỗi nghiêm trọng như native crash hoặc một số fatal VM error:

```bash
-XX:ErrorFile=/var/log/myapp/hs_err_pid%p.log
```

File thường có tên `hs_err_pid...log`, chứa thông tin về JVM, OS, thread hiện tại, native frames, loaded libraries và một số vùng memory. Đây không phải log cho mọi `OutOfMemoryError`; một Java heap OOME thông thường không nhất thiết tạo fatal error log.

Nếu JVM crash hoặc native code gây lỗi, giữ cả `hs_err` file và core dump/minidump nếu môi trường được cấu hình tạo chúng. Core dump có thể rất lớn và chứa dữ liệu nhạy cảm.

### 2.3 GC log bằng Unified Logging

Với JDK hiện đại hỗ trợ Unified Logging:

```bash
-Xlog:gc*,safepoint:file=/var/log/myapp/gc.log:time,uptime,level,tags:filecount=10,filesize=20M
```

Lệnh đầy đủ minh họa:

```bash
java \
  -Xms512m -Xmx2g \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/log/myapp/heapdumps \
  -XX:ErrorFile=/var/log/myapp/hs_err_pid%p.log \
  -Xlog:gc*,safepoint:file=/var/log/myapp/gc.log:time,uptime,level,tags:filecount=10,filesize=20M \
  -jar app.jar
```

GC log cần có timestamp để ghép với application log, JFR và OS metrics. `uptime` hữu ích để xem timeline trong process; `time` giúp đối chiếu với hệ thống log. Rotation tránh log tăng vô hạn, nhưng phải giữ đủ số file và thời lượng để bao phủ giai đoạn trước sự cố.

JDK 8 sử dụng các cờ logging khác; không sao chép cú pháp `-Xlog` sang runtime cũ mà không kiểm tra. Luôn ghi lại phiên bản JVM và toàn bộ command line.

### 2.4 Bật Native Memory Tracking khi cần điều tra native memory

NMT phải được bật khi JVM khởi động:

```bash
-XX:NativeMemoryTracking=summary
```

Hoặc `detail` để có phân loại sâu hơn với overhead cao hơn. NMT có overhead về memory/CPU và không ghi nhận mọi allocation của thư viện native bên thứ ba; nó là một nguồn bằng chứng, không phải bản kê hoàn hảo toàn bộ RSS.

Sau khi bật, có thể lấy baseline và diff bằng `jcmd`:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
```

Ở một thời điểm sau:

```bash
jcmd <pid> VM.native_memory summary.diff
```

Nếu NMT không được bật lúc startup, không thể bật ngược cho process đang chạy để khôi phục dữ liệu lịch sử. Hãy ghi nhận rõ trong incident report rằng NMT không có sẵn.

### 2.5 Bật JFR recording phù hợp

JFR giúp lưu sự kiện runtime trước khi OOM xảy ra. Có thể khởi động recording từ command line:

```bash
-XX:StartFlightRecording=name=oom-diagnostics,settings=profile,disk=true,dumponexit=true,maxage=2h,maxsize=512m,filename=/var/log/myapp/oom-diagnostics.jfr
```

Hoặc attach vào JVM đang chạy:

```bash
jcmd <pid> JFR.start name=oom-diagnostics settings=profile disk=true
```

Sau đó dump recording khi phát hiện dấu hiệu bất thường:

```bash
jcmd <pid> JFR.dump name=oom-diagnostics filename=/var/log/myapp/oom-before-oom.jfr
```

JFR settings `profile` cân bằng độ chi tiết và overhead cho nhiều tình huống, nhưng vẫn cần đánh giá trên workload thực. Recording có thể chứa tên class/method, path, hostname, query hoặc dữ liệu ứng dụng tùy event; bảo vệ file như dữ liệu production nhạy cảm.

Để recording có sẵn trước một cú kill đột ngột, dùng disk recording/continuous recording theo hỗ trợ của JDK và kiểm tra cách flush/rotation của bản runtime. `dumponexit` chỉ giúp khi JVM có cơ hội thoát bình thường; nó không đảm bảo file cuối cùng được ghi khi process bị SIGKILL.

### 2.6 Kiểm tra dung lượng, quyền và retention

Trước khi bật dump tự động:

- Xác minh thư mục tồn tại và user chạy JVM có quyền ghi.
- Dành dung lượng cho ít nhất một heap dump và log/recording đồng thời.
- Xác định volume còn tồn tại sau khi container bị thay thế.
- Đặt quota/retention để dump cũ không lấp đầy volume.
- Bảo vệ file bằng quyền truy cập tối thiểu và mã hóa khi lưu/chuyển nếu chính sách yêu cầu.
- Thử một OOME có kiểm soát trên staging để xác minh dump thực sự được tạo và mở được.

Nếu dump path nằm trong writable layer ephemeral của container, file có thể biến mất khi container bị xóa. Dùng persistent volume hoặc cơ chế upload an toàn đã được kiểm thử.

## 3. Thu thập khi JVM còn sống và đang có dấu hiệu OOM

### 3.1 Xác định đúng process

```bash
jcmd -l
ps -p <pid> -o pid,ppid,nlwp,%cpu,%mem,rss,vsz,etime,args
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.version
```

Ghi PID, start time, command line, JDK build, collector, `-Xms/-Xmx`, container limit và thời điểm lấy mẫu. Trong môi trường có nhiều JVM, đừng chỉ dựa vào tên process.

### 3.2 Chụp snapshot heap nhẹ trước

```bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
```

`GC.heap_info` cho biết trạng thái heap theo implementation. `GC.class_histogram` giúp xem class nào có nhiều instance/bytes. Histogram có thể gây tác động đáng kể tùy JVM/option và trạng thái heap; không chạy liên tục theo chu kỳ ngắn trên production.

Nếu có thể, lấy hai histogram cách nhau một khoảng có ghi nhận workload để xác định class nào tăng. Histogram không cho biết đường tham chiếu giữ object; dùng heap dump khi cần retained graph.

### 3.3 Chụp heap dump chủ động

```bash
jcmd <pid> GC.heap_dump /var/log/myapp/heap-before-restart.hprof
```

Heap dump chủ động có thể làm JVM pause trong lúc ghi, tiêu thụ I/O và cần dung lượng lớn. Cần cân nhắc tải hệ thống và nguy cơ làm sự cố nghiêm trọng hơn. Nếu heap đang gần cạn, việc tạo dump vẫn có thể thất bại do thiếu native memory hoặc disk space.

Một heap dump chứa object graph, field values và có thể có dữ liệu nhạy cảm như token, session, PII hoặc payload. Chỉ người được phép mới nên truy cập.

### 3.4 Lấy thread dump

```bash
jcmd <pid> Thread.print -l > /var/log/myapp/threads-1.txt
```

Có thể lấy thêm hai snapshot cách nhau 5–10 giây nếu JVM còn đủ ổn định:

```bash
jcmd <pid> Thread.print -l > /var/log/myapp/threads-2.txt
jcmd <pid> Thread.print -l > /var/log/myapp/threads-3.txt
```

So sánh thread state, stack traces, số thread, lock owner và các thread chờ allocation/GC/lock. Thread dump không đo heap object retention; nó giúp hiểu concurrency, thread explosion, deadlock hoặc thread đang bị chặn.

Trên Linux/Unix, `kill -3 <pid>` thường yêu cầu HotSpot ghi thread dump vào stdout/stderr mà không kết thúc process. Hành vi và nơi ghi phụ thuộc JVM/platform; xác nhận log destination trước khi dùng. Không dùng `kill -9` để “lấy dump”: SIGKILL kết thúc process ngay.

### 3.5 Chụp JFR trước khi process mất khả năng phản hồi

```bash
jcmd <pid> JFR.dump name=oom-diagnostics filename=/var/log/myapp/oom-snapshot.jfr
```

Nếu recording chưa chạy, có thể bắt đầu sớm:

```bash
jcmd <pid> JFR.start name=oom-diagnostics settings=profile disk=true
```

Nếu process đã quá thiếu memory hoặc không xử lý được attach request, lệnh có thể treo/thất bại. Đây là lý do nên bật recording trước khi sự cố xảy ra.

## 4. Thu thập dữ liệu bên ngoài JVM

### 4.1 Linux process memory

Khi process còn tồn tại:

```bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
ps -p <pid> -o pid,rss,vsz,nlwp,%mem,%cpu,etime,args
```

Các trường hữu ích trong `/proc/<pid>/status` gồm `VmRSS`, `VmSize`, `VmPeak`, `Threads` và các thông tin liên quan. `smaps_rollup` giúp tách RSS/PSS theo loại mapping trên Linux kernel hỗ trợ. PSS phân bổ phần shared mapping theo tỷ lệ; RSS cộng toàn bộ resident pages kể cả shared pages.

Lưu ý: `/proc/<pid>` biến mất khi process đã chết. Thu thập định kỳ hoặc dùng monitoring agent để giữ lịch sử.

### 4.2 Cgroup v2

Trong container Linux dùng cgroup v2, đọc các file thuộc cgroup của process/container:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

Đường dẫn thực tế có thể nằm dưới một cgroup con, không nhất thiết là root `/sys/fs/cgroup`. `memory.current` là mức sử dụng hiện tại; `memory.max` là giới hạn; `memory.events` có các bộ đếm như `high`, `max`, `oom`, `oom_kill` tùy kernel/cgroup version. Lưu giá trị trước/sau để thấy bộ đếm tăng trong khoảng incident.

Trên cgroup v1, tên file và hierarchy khác. Dùng đúng cgroup path của container/pod thay vì giả định một đường dẫn cố định.

### 4.3 OS memory và áp lực node

```bash
free -m
vmstat 1 10
cat /proc/meminfo
dmesg -T | grep -i -E 'oom|killed process|out of memory'
```

Kernel log có thể bị giới hạn quyền truy cập hoặc chuyển sang journald/cloud logging. Trên hệ thống dùng systemd, có thể tra `journalctl -k` trong khoảng thời gian incident. Ghi nhận cả memory pressure ở node; process có thể bị kill do cạnh tranh với workload khác dù bản thân heap không tăng nhiều.

### 4.4 Thread/PID limits

Khi gặp `unable to create native thread`, thu:

- Số thread JVM từ `jcmd Thread.print -l` hoặc `Threads` trong `/proc/<pid>/status`.
- `pids.current`/`pids.max` trong cgroup.
- `ulimit -u`, systemd `TasksMax` và giới hạn process/thread của user.
- NMT thread category và stack reservation nếu NMT được bật.
- OS memory headroom và stack size JVM (`-Xss`).

Số lượng thread lớn có thể làm cạn PID quota hoặc native memory. Tăng `-Xmx` không giải quyết vấn đề này và còn làm tổng memory pressure nặng hơn.

### 4.5 Windows

Trên Windows, thu thập process Working Set/Private Bytes, commit charge, handle count, thread count và memory pressure bằng Performance Monitor, Resource Monitor hoặc công cụ quản trị được tổ chức hỗ trợ. Lưu process dump nếu quy trình vận hành cho phép và ghi rõ tool/version/options. Không diễn giải Windows Working Set như Java heap; đây là chỉ số memory resident của process.

## 5. Chẩn đoán theo loại OOM

### 5.1 Java heap space

Thu thập:

1. Heap dump và class histogram.
2. GC log trước OOME.
3. JFR allocation samples.
4. `VM.flags`, `GC.heap_info` và throughput/latency.

Trong MAT hoặc công cụ tương đương:

- Xem Histogram để tìm class chiếm nhiều instance/bytes.
- Xem Dominator Tree và Retained Heap để tìm owner giữ object graph.
- Dùng Path to GC Roots để xác định static field, thread, cache, queue hoặc registry giữ object.
- Phân biệt live set hợp lệ với dữ liệu bị giữ ngoài lifecycle.

Nếu live set hợp lệ lớn hơn heap budget, cần sizing/partitioning hoặc giảm working set. Nếu object bị giữ sai, sửa lifecycle/reference; tăng `-Xmx` chỉ trì hoãn sự cố.

### 5.2 GC overhead limit exceeded

Đây thường là dấu hiệu JVM liên tục chạy GC nhưng giải phóng được rất ít heap. Đọc chuỗi GC log:

- Heap before/after mỗi collection.
- Tần suất GC và thời gian pause.
- Old occupancy, humongous regions và live set.
- Có Full GC lặp lại không.
- Allocation rate có vượt khả năng thu hồi không.

Heap dump giúp tìm retained objects. JFR giúp tìm allocation hot spots. Không chỉ tắt `UseGCOverheadLimit` để che triệu chứng; nếu không còn headroom, ứng dụng có thể tiếp tục OOM hoặc bị kill.

### 5.3 Metaspace và class loader

Metaspace chứa class metadata ngoài Java heap. Khi class loader tồn tại lâu hoặc liên tục tạo loader mới mà không unload được, metadata có thể tích lũy.

Thu thập:

```bash
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_histogram
```

Kết hợp class loading/unloading log và JFR class load/unload events nếu có. Dùng heap dump để tìm `Class<?>`, instance, thread context class loader, static registry hoặc cache giữ defining class loader.

Tăng `MaxMetaspaceSize` có thể tạo thêm headroom nhưng không sửa class loader leak. Kiểm tra plugin lifecycle, listener deregistration, ThreadLocal, thread và framework caches.

### 5.4 Direct buffer memory

Direct buffer dùng native memory ngoài Java heap. Heap dump có thể chỉ hiển thị wrapper `DirectByteBuffer` và reference tới cleaner/attachment; nó không nhất thiết thể hiện toàn bộ native bytes đã commit.

Thu thập:

- Direct/mapped buffer pool metrics qua `BufferPoolMXBean` nếu ứng dụng expose.
- JFR allocation/GC events và heap dump để xem wrapper/reference.
- NMT nếu có phân loại liên quan.
- RSS/PSS và cgroup memory.
- `-XX:MaxDirectMemorySize` nếu được cấu hình.

Kiểm tra buffer lifecycle, slice/duplicate attachment, cache, pooling và code giữ reference. Không gọi `System.gc()` định kỳ như một giải pháp mặc định; cleanup timing và behavior phụ thuộc implementation/runtime.

### 5.5 Unable to create native thread

Đây có thể là PID/thread limit, thiếu native memory cho stack/structures hoặc giới hạn OS. Chụp thread dump nếu JVM còn phản hồi, lấy `pids.current`, `pids.max`, `Threads`, `ulimit` và NMT thread category. Tìm thread pool không bounded, thread-per-request, executor không shutdown hoặc scheduler tạo thread vô hạn.

Giảm số thread hoặc dùng pool có giới hạn thường đúng hướng hơn tăng heap. Virtual threads có thể giảm chi phí cho nhiều tác vụ blocking trong một số workload, nhưng vẫn cần giới hạn concurrency, file descriptors, downstream capacity và native resources.

### 5.6 Process bị OOMKilled/SIGKILL

Nếu không có Java stack trace:

1. Kiểm tra container termination reason và exit status.
2. Lấy cgroup `memory.events`, `memory.current`, `memory.max` từ node/collector đã lưu.
3. Xem kernel OOM log hoặc platform event.
4. Khôi phục GC log, JFR disk recording và process memory metrics từ persistent volume/monitoring.
5. Kiểm tra heap max cộng native memory so với container limit.
6. So sánh thời điểm kill với traffic, deployment, sidecar và workload khác.

Không kết luận `Java heap space` nếu không có OOME evidence. Có thể process bị kill khi heap vẫn còn chỗ vì RSS/cgroup usage đã vượt limit.

## 6. Dùng jcmd theo thứ tự ưu tiên

`jcmd` thường là công cụ attach hữu ích cho HotSpot. Chỉ chạy command được runtime hỗ trợ; kiểm tra:

```bash
jcmd <pid> help
```

Một chuỗi thu thập thực tế:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> Thread.print -l
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.native_memory summary
```

Không phải command nào cũng có trong mọi JVM/vendor. `VM.native_memory` yêu cầu NMT đã bật. Một số lệnh có thể gây safepoint/pause hoặc tốn tài nguyên; khi JVM đang suy kiệt, ưu tiên lấy thông tin rẻ và có giá trị trước.

Khi cần dump:

```bash
jcmd <pid> GC.heap_dump /var/log/myapp/heap.hprof
jcmd <pid> JFR.dump name=oom-diagnostics filename=/var/log/myapp/incident.jfr
```

Ghi lại lệnh, timestamp, exit status và output. Nếu command thất bại, giữ nguyên thông báo lỗi; đừng lặp lại dồn dập khi JVM đang không ổn định.

## 7. Ghép bằng chứng thành một timeline

### 7.1 Chuẩn hóa timestamp

Ghi rõ timezone của application log, GC log, container event và OS log. Dùng cả wall-clock timestamp và JVM uptime nếu có. Đồng hồ host/container có thể lệch hoặc được đồng bộ; không ghép hai log chỉ bằng thứ tự dòng.

### 7.2 Timeline mẫu

| Thời điểm | Nguồn | Quan sát | Ý nghĩa ban đầu |
|---|---|---|---|
| T-30 phút | JFR | Allocation rate tăng theo số request. | Có thể do traffic hoặc allocation/request tăng. |
| T-20 phút | GC log | Young GC thường xuyên hơn; post-GC live set bắt đầu tăng. | Survival/retention cần điều tra. |
| T-10 phút | Metrics | RSS và cgroup memory tăng; heap used tăng ít hơn RSS. | Có thể có native memory ngoài heap. |
| T-3 phút | GC log | Old occupancy cao, Full GC thu hồi ít. | Live set lớn hoặc retention. |
| T-1 phút | App log | Latency tăng, timeout và retry tăng. | Áp lực bộ nhớ có thể làm hệ thống chậm thêm. |
| T0 | Container event | `OOMKilled`, process exit 137. | Có thể là kernel/cgroup kill, không phải Java OOME. |

Bảng là ví dụ minh họa. Incident thực tế cần số liệu gốc, không tự tạo mốc hoặc suy diễn khi thiếu log.

### 7.3 Câu hỏi khi đối chiếu

- Allocation rate bắt đầu tăng trước hay sau traffic spike?
- Post-GC live set tăng hay chỉ heap used trước GC tăng?
- RSS tăng cùng heap hay tách khỏi heap?
- Metaspace, direct buffers, thread count hoặc code cache có xu hướng tăng không?
- Cgroup memory events có ghi nhận `oom_kill` không?
- Có Full GC, evacuation failure hoặc GC pause kéo dài trước khi process chết không?
- Deployment, config change, plugin reload hoặc traffic mix có thay đổi không?

## 8. Quy trình incident response

### 8.1 Trước incident

1. Thiết lập GC log rotation và timestamp.
2. Bật `HeapDumpOnOutOfMemoryError` với dump path có đủ dung lượng/quyền.
3. Cấu hình fatal error log path.
4. Chạy JFR recording với retention và storage được kiểm soát.
5. Bật NMT nếu cần điều tra native memory và chấp nhận overhead.
6. Thu metrics heap, RSS/PSS, direct buffers, thread count, cgroup memory/PID và GC.
7. Kiểm thử khả năng tạo, lưu, chuyển và mở heap dump trong staging.
8. Xác định ai được quyền truy cập dump và thời hạn lưu trữ.

### 8.2 Khi có cảnh báo memory pressure nhưng JVM còn sống

1. Ghi timestamp, PID, container/pod ID và deployment version.
2. Lấy JVM version, flags, heap info và process/cgroup metrics.
3. Lấy JFR snapshot và GC log hiện tại.
4. Lấy class histogram và thread dump nếu chi phí cho phép.
5. Chụp heap dump khi có đủ disk/memory headroom và cần phân tích object graph.
6. Không restart trước khi xác định dữ liệu nào cần bảo toàn, trừ khi cần khôi phục dịch vụ khẩn cấp.

### 8.3 Khi JVM đã bị kill hoặc crash

1. Bảo toàn container/pod termination details, exit code và platform events.
2. Lấy log từ persistent volume/central logging, gồm GC/JFR/application logs.
3. Tìm heap dump tự động và `hs_err_pid`/core dump nếu có.
4. Lưu cgroup/kernel/node memory metrics trong khoảng incident.
5. Xác định process chết do Java OOME, fatal VM/native crash hay OS OOM kill.
6. Tạo bản sao read-only của evidence, tính checksum và ghi nguồn/thời điểm.

### 8.4 Sau khi khôi phục dịch vụ

1. Phân tích heap dump trên máy có đủ RAM, không trên production JVM.
2. Dùng JFR để tìm allocation call paths và GC events.
3. Dùng NMT/OS metrics để điều tra phần memory ngoài heap.
4. Xác định root cause và điều kiện tái hiện.
5. Sửa retention/allocation/thread/native resource hoặc sizing phù hợp.
6. Chạy load test/staging với giới hạn gần production.
7. Xác minh alert và evidence pipeline cho lần sau.

## 9. Phân tích heap dump an toàn và có hệ thống

### 9.1 Heap dump cho biết gì?

Heap dump thường chứa object instances, class metadata cần thiết để giải thích object graph, field references và quan hệ reachability tại thời điểm dump. Công cụ như Eclipse MAT có thể hiển thị:

- Histogram theo class.
- Shallow heap và retained heap.
- Dominator tree.
- Paths to GC Roots.
- Leak suspects và query về collection/map.

Heap dump không phải ảnh chụp toàn bộ native memory. Nó không thay thế NMT, OS metrics hoặc cgroup metrics.

### 9.2 Phân tích theo câu hỏi

1. Class nào chiếm nhiều bytes/instances?
2. Object nào có retained heap lớn?
3. GC root nào giữ object graph?
4. Owner đó có đúng lifecycle không?
5. Object có phải cache/queue/session hợp lệ không?
6. Có class loader hoặc thread giữ object không?
7. Snapshot có được chụp sau Full GC hay tại thời điểm heap đang có nhiều temporary objects?

Không chỉ nhìn object lớn nhất. Nhiều object nhỏ bị giữ trong map/collection có thể tạo retained heap rất lớn.

### 9.3 So sánh nhiều dump

Nếu có `heap-before.hprof` và `heap-after.hprof`, so sánh số instance, retained heap và dominator changes. Dùng cùng công cụ/version và hiểu rằng snapshot có thể khác do workload, GC phase và thời điểm. Một dump đơn lẻ không chứng minh xu hướng tăng theo thời gian.

## 10. Native Memory Tracking và giới hạn của nó

### 10.1 NMT theo dõi gì?

NMT phân loại một số vùng native memory do HotSpot quản lý, ví dụ Java heap reservation/commit, class, thread, code, GC và internal categories. Nó hữu ích để thấy category nào tăng qua thời gian.

Ví dụ:

```bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory detail
jcmd <pid> VM.native_memory summary.diff
```

Mức chi tiết phụ thuộc `-XX:NativeMemoryTracking=summary` hay `detail` đã bật từ startup. Có thể lấy baseline trước workload rồi diff sau workload.

### 10.2 NMT không bằng RSS

NMT không theo dõi mọi allocation của mọi native library và không nhất thiết khớp với RSS. RSS còn chịu ảnh hưởng page residency, shared mappings, allocator behavior và OS reclaim. Nếu NMT ổn định nhưng RSS tăng, tiếp tục xem native library, direct memory, mapped files, shared memory và OS-level evidence.

### 10.3 Overhead và cách dùng

NMT có overhead, đặc biệt ở mức `detail`. Dùng summary trước nếu mục tiêu chỉ là phân loại xu hướng; chỉ bật detail khi cần thêm dữ liệu và đã đánh giá chi phí. Không bật NMT sau khi process đã chạy rồi kỳ vọng có baseline từ quá khứ.

## 11. Bảo toàn, đặt tên và bảo mật bằng chứng

### 11.1 Quy tắc đặt tên

Tên file nên cho biết service, environment, instance, incident và thời điểm:

```text
service-env-pod-or-host-incidentId-utcTimestamp-artifact.ext
```

Ví dụ:

```text
orders-prod-pod7-INC4821-20261205T091500Z-gc.log
orders-prod-pod7-INC4821-20261205T091500Z-heap.hprof
orders-prod-pod7-INC4821-20261205T091500Z-recording.jfr
orders-prod-pod7-INC4821-20261205T091500Z-threads.txt
```

Không đưa token, customer ID hoặc dữ liệu cá nhân vào tên file.

### 11.2 Manifest evidence

Kèm một manifest văn bản cho mỗi incident:

```text
incident_id: INC4821
service: orders
environment: production
host_or_pod: pod7
pid: 1842
jdk: vendor/version/build
collector: G1
heap_max: 2g
container_memory_limit: 3Gi
artifact: orders-prod-pod7-INC4821-20261205T091500Z-heap.hprof
captured_at_utc: 2026-12-05T09:15:00Z
captured_by: oncall-role
sha256: <computed checksum>
```

Đây là mẫu; điền giá trị thực và không tự suy đoán field thiếu. Lưu cả command đã chạy, exit status, stderr và tool version.

### 11.3 Kiểm tra checksum

Trên Linux:

```bash
sha256sum heap.hprof gc.log recording.jfr threads.txt
```

Trên PowerShell:

```powershell
Get-FileHash .\heap.hprof -Algorithm SHA256
```

Checksum giúp xác nhận file không bị thay đổi khi sao chép/chuyển giao; nó không chứng minh file không chứa dữ liệu nhạy cảm.

### 11.4 Dữ liệu nhạy cảm trong dump

Heap dump/JFR/thread dump có thể chứa:

- Access token, API key, password hoặc secret trong object field.
- Session, cookie, request payload và PII.
- SQL/query, URL, hostname, file path và tên tenant.
- Stack trace, class names và thông tin kiến trúc nội bộ.

Giới hạn quyền truy cập, mã hóa khi lưu/truyền, dùng kênh chuyển file được phê duyệt và đặt retention/deletion policy. Không tải dump production lên dịch vụ công cộng hoặc gửi qua kênh chat/email không được phép.

## 12. Khi heap dump không được tạo

### 12.1 Các nguyên nhân phổ biến

- Dump path không tồn tại hoặc JVM không có quyền ghi.
- Disk/quota đầy hoặc inode hết.
- Process bị SIGKILL trước khi JVM xử lý OOME.
- JVM không còn đủ native memory/OS resources để hoàn tất dump.
- Container bị xóa và writable layer ephemeral mất theo.
- Dump quá lớn hoặc quá trình ghi bị gián đoạn.
- Flag không được áp dụng cho process đang chạy hoặc sai cú pháp theo JDK/vendor.

### 12.2 Bằng chứng thay thế

Nếu không có heap dump, vẫn có thể điều tra bằng:

- GC log đã lưu liên tục.
- JFR disk recording được dump/flush trước sự cố.
- Class histogram chụp trước OOM.
- NMT baseline/diff nếu bật từ startup.
- Thread dump và process/cgroup metrics.
- Kernel OOM logs, container events và platform metrics.
- Application metrics: request rate, queue depth, cache size, active sessions, buffer pools.

Thiếu heap dump phải được ghi rõ trong report. Không tái dựng object graph từ một vài con số RSS hoặc GC pause.

## 13. Ví dụ cấu hình và kiểm tra trước khi phát hành

### 13.1 Bộ cờ minh họa cho HotSpot

```bash
java \
  -Xms1g -Xmx2g \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/log/myapp/heapdumps \
  -XX:ErrorFile=/var/log/myapp/hs_err_pid%p.log \
  -XX:NativeMemoryTracking=summary \
  -XX:StartFlightRecording=name=oom-diagnostics,settings=profile,disk=true,dumponexit=true,maxage=2h,maxsize=512m,filename=/var/log/myapp/oom-diagnostics.jfr \
  -Xlog:gc*,safepoint:file=/var/log/myapp/gc.log:time,uptime,level,tags:filecount=10,filesize=20M \
  -jar app.jar
```

Đây là ví dụ cấu hình, không phải cờ mặc định tối ưu cho mọi service. Điều chỉnh heap theo container budget; kiểm tra path, permissions, disk capacity, JDK support và JFR retention. Không đặt `-Xmx` sát memory limit mà không tính native overhead.

### 13.2 Kiểm tra flags thực tế

```bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
```

Xác minh flags đã được process nhận. Cấu hình trong Helm chart hoặc systemd unit không chứng minh JVM thực sự khởi động với các option đó; có thể entrypoint hoặc wrapper đã ghi đè.

### 13.3 Kiểm thử OOME có kiểm soát

Trên staging, tạo một chương trình test chỉ giữ array để làm đầy heap nhỏ. Xác minh JVM tạo heap dump ở đúng path, file có kích thước hợp lý và mở được bằng MAT. Không chạy thử nghiệm này trên production hoặc node dùng chung không có giới hạn tài nguyên.

Sau thử nghiệm, xác minh log rotation, JFR recording và retention. Kiểm tra container/pod replacement vẫn giữ được artifacts theo thiết kế.

## 14. Runbook rút gọn cho on-call

### Nếu JVM còn sống

1. Ghi UTC time, PID, pod/host, release version và symptom.
2. Kiểm tra `GC.heap_info`, `VM.flags`, RSS và cgroup memory.
3. Dump JFR và GC log hiện tại.
4. Lấy class histogram và thread dump nếu JVM còn phản hồi.
5. Chụp heap dump khi có đủ disk/headroom và lợi ích lớn hơn tác động.
6. Giữ process sống nếu có thể để lấy snapshot tiếp theo; nếu cần restart để phục hồi dịch vụ, bảo toàn artifact trước.

### Nếu container đã OOMKilled

1. Lưu termination reason, exit code, pod events và container logs trước khi pod bị dọn.
2. Lấy cgroup/node memory events và kernel log từ platform.
3. Tìm GC log, JFR, heap dump và NMT snapshot trên persistent storage.
4. Xác định OOM kill so với Java OOME/fatal crash.
5. Ghi rõ artifact nào không có và tại sao.

### Nếu có Java heap OOME

1. Xác nhận stack trace và loại OOME.
2. Tìm heap dump tự động; xác minh file hoàn chỉnh.
3. Đọc GC log để biết live set và collection history.
4. Dùng MAT tìm dominator/GC roots.
5. Dùng JFR tìm allocation source và đối chiếu workload.

### Nếu native/thread/direct memory OOM

1. Không chỉ phân tích heap dump.
2. Kiểm tra NMT, RSS/PSS, cgroup memory, direct buffers, thread count và PID limits.
3. Xem `unable to create native thread`, direct buffer metrics, metaspace và loaded class count.
4. Tìm native library, thread pool, buffer pool hoặc class loader tăng bất thường.

## 15. Mẫu báo cáo incident

```text
Incident ID:
Service / environment:
Host / pod / container:
PID / process start time:
JDK vendor / version / build:
Collector:
JVM flags (-Xms, -Xmx, NMT, JFR, heap dump):
Container memory / PID limits:

Failure classification:
- Java OOME / Native allocation failure / OS OOM kill / JVM fatal crash / Unknown
- Exact message / exit status / termination reason:

Timeline (UTC):
- First memory pressure signal:
- GC/JFR changes:
- RSS/cgroup changes:
- OOME or kill time:

Evidence captured:
- GC log:
- JFR:
- Heap dump:
- Thread dump:
- Histogram:
- NMT:
- OS/cgroup/kernel metrics:
- hs_err/core dump:

Evidence missing and reason:

Initial findings:
- Heap live set / retained objects:
- Allocation hot spots:
- Metaspace / direct memory / thread findings:
- GC behavior:
- RSS vs heap difference:

Root cause confidence:
Mitigation:
Permanent fix:
Verification plan:
Evidence location / access owner / retention:
```

Ghi rõ đâu là quan sát, đâu là giả thuyết và đâu là kết luận đã được xác minh. Nếu chưa có heap dump hoặc NMT, nêu giới hạn thay vì khẳng định một loại leak cụ thể.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Mọi OOM đều tạo `OutOfMemoryError`. | OS/container có thể SIGKILL process mà JVM không kịp ném exception. |
| Heap dump giải thích mọi loại OOM. | Heap dump chủ yếu cho object graph trên Java heap; native memory cần NMT/OS/cgroup evidence. |
| `-Xmx` là giới hạn tổng memory của process. | `-Xmx` chỉ giới hạn Java heap; RSS còn native/runtime/stack/mapping. |
| `HeapDumpOnOutOfMemoryError` luôn tạo được dump. | Disk, permissions, native memory, process kill và container lifecycle có thể làm dump thất bại. |
| `hs_err_pid` xuất hiện với mọi OOME. | Fatal error log chủ yếu dành cho fatal VM/native crash, không phải mọi Java OOME. |
| `dumponexit` lưu JFR kể cả SIGKILL. | JVM cần cơ hội thoát/flush; SIGKILL có thể ngăn hoàn tất recording. |
| Heap used thấp hơn Xmx nghĩa process không thể OOM. | Metaspace, direct buffers, thread stacks, native libraries và cgroup limit vẫn có thể làm process bị kill. |
| Histogram cho biết ai giữ object. | Histogram chỉ đếm class/bytes; cần heap dump và Path to GC Roots để tìm owner. |
| NMT bằng RSS. | NMT chỉ phân loại một phần native memory HotSpot quản lý; RSS do OS đo và có phạm vi khác. |
| Tắt GC overhead limit là fix. | Nó che một tín hiệu; heap vẫn có thể cạn hoặc process vẫn bị OOM kill. |
| Tăng heap luôn giải quyết OOM. | Chỉ có ích nếu live set hợp lệ và container/host có đủ memory headroom. |
| Restart xong là incident đã được điều tra. | Restart có thể xóa PID/cgroup/process evidence; phải bảo toàn log và artifacts trước khi chúng biến mất. |

## 17. Checklist bảo toàn bằng chứng

### Trước sự cố

- [ ] GC log có timestamp và rotation.
- [ ] `HeapDumpOnOutOfMemoryError` và dump path đã được staging-test.
- [ ] Fatal error log path đã được cấu hình.
- [ ] JFR recording/retention phù hợp đã được kiểm tra.
- [ ] NMT đã bật nếu cần theo dõi native memory.
- [ ] Có metrics heap, RSS/PSS, direct buffers, thread/PID và cgroup memory.
- [ ] Dump volume đủ dung lượng, quyền ghi và tồn tại qua container restart.

### Trong sự cố

- [ ] Ghi PID, JDK, flags, pod/host và UTC timestamp.
- [ ] Lưu GC log, JFR, heap info và histogram.
- [ ] Lấy thread dump khi cần.
- [ ] Chụp heap dump nếu còn đủ headroom và process phản hồi.
- [ ] Thu NMT, RSS/PSS, cgroup events và OS/kernel logs.
- [ ] Ghi command, exit status và lỗi của từng lần thu thập.

### Sau sự cố

- [ ] Phân loại Java OOME, native OOM, OS OOM kill hay fatal crash.
- [ ] Kiểm tra tính toàn vẹn và checksum của artifacts.
- [ ] Phân tích heap dump bằng dominator/GC roots.
- [ ] Đối chiếu JFR allocation với GC timeline và workload.
- [ ] Phân tích native memory/thread/direct buffer khi heap không giải thích RSS.
- [ ] Ghi bằng chứng thiếu, mức độ tin cậy và kế hoạch xác minh.
- [ ] Bảo vệ dữ liệu nhạy cảm và áp dụng retention policy.

## 18. Những điểm cần ghi nhớ

- OOME trong Java và OOM kill của OS/container là hai failure mode khác nhau; OOM kill có thể không tạo Java stack trace hoặc heap dump.
- Heap dump giúp tìm object graph và GC roots trên Java heap, nhưng không giải thích đầy đủ metaspace, direct memory, thread stacks hoặc native library allocations.
- GC log cho biết collection history/live-set trend; JFR giúp tìm allocation/runtime events; heap dump xác định object nào đang được giữ.
- `-XX:+HeapDumpOnOutOfMemoryError` và `HeapDumpPath` cần được kiểm thử về quyền ghi, dung lượng và persistence.
- `-XX:ErrorFile` tạo fatal error log trong các trường hợp fatal VM error; nó không phải OOME log tổng quát.
- JFR disk recording cần được cấu hình trước sự cố; `dumponexit` không bảo đảm flush khi SIGKILL.
- NMT phải bật từ startup và chỉ phản ánh các category HotSpot theo dõi; không đồng nghĩa RSS.
- Cgroup memory/PID events, kernel log, process RSS/PSS và thread count là bằng chứng quan trọng khi điều tra container OOM.
- Ghi PID, JDK/build, flags, UTC timestamp, command, exit status và checksum để ghép timeline, bảo toàn artifacts.
- Heap dump/JFR/thread dump có thể chứa secret, token và PII; kiểm soát truy cập, mã hóa và retention.
- Khi không có heap dump, GC log, JFR, histogram, NMT và OS metrics vẫn có thể thu hẹp nguyên nhân, nhưng phải ghi rõ giới hạn bằng chứng.

Một cuộc điều tra OOM đáng tin cậy bắt đầu từ việc phân loại failure mode, sau đó ghép heap, GC, JFR và OS/container metrics trên cùng timeline. Hãy cấu hình evidence pipeline trước khi production gặp sự cố, thử nghiệm khả năng ghi dump và lưu artifact ra storage bền vững. Khi phân tích, chỉ kết luận trong phạm vi dữ liệu thực sự chứng minh: heap dump cho biết ai giữ object trên heap; NMT và OS metrics giúp giải thích native/process memory; cgroup và kernel events xác nhận OOM kill. Cách làm này giúp xác định root cause mà không nhầm heap exhaustion với toàn bộ process memory exhaustion.

## 19. Tài liệu tham khảo

- [Java Launcher — `-XX` options and troubleshooting](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html) — các tùy chọn JVM như heap dump, error file và recording.
- [jcmd documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — diagnostic commands cho JVM đang chạy.
- [Java Flight Recorder runtime guide](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — recording và event data.
- [Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html) — bật và đọc NMT.
- [Eclipse Memory Analyzer](https://eclipse.dev/mat/) — phân tích heap dump, dominator tree và GC roots.
