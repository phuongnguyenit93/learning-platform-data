# Thu thập bộ bằng chứng tối thiểu trước khi đổi cấu hình hoặc khởi động lại

## 1. Mục tiêu của việc thu thập bằng chứng

Khi JVM có latency tăng, GC bất thường, thread bị treo, memory tăng hoặc process mất ổn định, đổi flag, tăng heap hoặc restart có thể làm triệu chứng biến mất tạm thời nhưng cũng xóa trạng thái quan trọng để tìm nguyên nhân.

Trước khi thay đổi cấu hình hoặc restart, hãy thu thập một bộ bằng chứng đủ nhỏ để trả lời:

1. Process nào đang gặp vấn đề, chạy phiên bản ứng dụng và JDK nào?
2. Sự cố bắt đầu khi nào, ảnh hưởng tới thành phần và SLO nào?
3. Heap, non-heap, native memory, CPU, thread và container đang ở trạng thái nào?
4. GC, thread hoặc runtime event nào trùng với thời điểm triệu chứng?
5. Có artifact nào cần giữ lại để phân tích sâu hơn?
6. Bằng chứng nào đã được thu thập, bằng lệnh nào và vào thời điểm nào?

Bộ bằng chứng tối thiểu không phải là thu thập mọi dump có thể có. Đó là tập dữ liệu ít tác động, có timestamp và đủ ngữ cảnh để người khác tái dựng diễn biến. Chỉ lấy heap dump, core dump hoặc native profiler khi câu hỏi điều tra yêu cầu và môi trường có thể chịu tác động.

## 2. Nguyên tắc trước khi chạy lệnh chẩn đoán

### 2.1. Ghi lại trạng thái trước khi can thiệp

Không đổi heap size, GC flags, thread pool, environment variable, deployment manifest hoặc resource limit trước khi ghi lại cấu hình hiện tại. Không restart chỉ để “làm sạch” trạng thái nếu chưa lưu log và snapshot có giá trị.

Nếu hệ thống đang có nguy cơ ảnh hưởng nghiêm trọng tới người dùng, ưu tiên quy trình ứng phó sự cố và khôi phục dịch vụ. Khi có thể, lấy bộ bằng chứng nhanh trước thao tác phục hồi và ghi rõ những gì không kịp thu thập.

### 2.2. Bắt đầu bằng lệnh ít tác động

Thứ tự khuyến nghị:

1. Ghi timestamp, incident ID, host/container, build và PID.
2. Lấy snapshot OS, process và cgroup.
3. Lấy JVM version, command line, flags và heap info.
4. Sao lưu GC log hiện có và metric dashboard.
5. Lấy một số thread dump có khoảng cách thời gian.
6. Ghi JFR ngắn nếu runtime hỗ trợ và tài nguyên cho phép.
7. Chỉ sau đó cân nhắc histogram, heap dump, NMT detail hoặc native profiler.

Một số lệnh attach/JMX vẫn có chi phí và yêu cầu quyền truy cập. Đừng chạy cùng lúc nhiều công cụ nặng trên process đang quá tải.

### 2.3. Đồng bộ timestamp

Ghi thời gian theo ISO 8601 kèm timezone:

~~~text
2026-12-05T14:32:10Z
2026-12-05T21:32:10+07:00
~~~

Đồng bộ thời gian của host, container log, application log và monitoring system. Nếu đồng hồ lệch, khó đối chiếu chính xác GC pause với request latency hoặc CPU throttling.

Ghi cả thời điểm bắt đầu/kết thúc mỗi lệnh và thời lượng thực thi. Với sự cố ngắn, sai lệch vài giây có thể làm mất tương quan quan trọng.

### 2.4. Bảo vệ dữ liệu và quyền truy cập

Thread dump, heap dump, JFR và application log có thể chứa:
- Token, cookie, session ID hoặc header xác thực.
- SQL, URL, query parameter và payload nghiệp vụ.
- Email, số điện thoại hoặc dữ liệu cá nhân.
- Đường dẫn file, tên host, internal endpoint.
- Dữ liệu nhạy cảm còn trong object heap.

Lưu artifact vào vị trí có quyền truy cập giới hạn, tuân thủ chính sách retention và không đính kèm công khai. Nếu cần chia sẻ, dùng kênh nội bộ được phê duyệt và xử lý dữ liệu nhạy cảm theo quy định.

## 3. Mô tả sự cố trước khi thu thập

### 3.1. Ghi triệu chứng có thể đo

Tránh ghi “JVM chậm” hoặc “memory leak” mà không có số liệu. Hãy ghi request/job bị ảnh hưởng, thời điểm bắt đầu, tần suất, p50/p95/p99 latency, throughput, error/timeout rate, queue depth, in-flight request, CPU, throttling, memory pressure, GC pause và process RSS nếu đã có.

### 3.2. Tạo timeline

| Thời điểm | Sự kiện | Nguồn |
|---|---|---|
| T0 | Bắt đầu tăng p99 | APM/dashboard |
| T1 | Deployment hoặc traffic burst | Release/traffic log |
| T2 | GC pause hoặc concurrent cycle | GC log/JFR |
| T3 | Thread count/queue depth tăng | JVM/OS metrics |
| T4 | Restart hoặc thay đổi cấu hình | Deployment/audit log |

Không giả định sự kiện xảy ra gần nhau có quan hệ nhân quả. Timeline dùng để xác định phần cần kiểm chứng.

### 3.3. Ghi những thay đổi gần đây

Ghi deployment/rollback/feature flag, JDK update, JVM flags, heap size, collector change, traffic mix, batch schedule, cache warmup, dependency/database/network change, container CPU/memory limit, node migration, autoscaling, restart count và OOM event.

Thông tin này giúp giải thích vì sao baseline hiện tại khác lần chạy bình thường.

## 4. Nhận diện đúng process và runtime

### 4.1. Tìm PID và JVM process

Trên host có thể có nhiều Java process. Xác định PID bằng process list và đối chiếu command line, container/pod và service name. Không dùng PID cũ sau restart vì hệ điều hành có thể tái sử dụng PID.

HotSpot cung cấp:

~~~bash
jcmd -l
~~~

Lệnh liệt kê các JVM process mà công cụ có thể attach. Trong container, chạy jcmd ở đúng PID namespace hoặc đúng container. Nếu attach không thấy process, kiểm tra quyền user, namespace, JDK tool availability và cơ chế attach bị disable.

### 4.2. Ghi JDK và JVM version

Với PID đã xác định:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.flags -all
~~~

Ghi vendor/build JDK, JVM implementation, command line thực tế, heap/collector flags, flags container/NMT/JFR/logging và option được set qua environment hoặc launcher nếu không hiện đủ trong command line.

Không chỉ dựa vào file cấu hình mong muốn. Process đang chạy có thể dùng command line khác do wrapper, deployment template hoặc environment override.

### 4.3. Lưu thông tin ứng dụng

Ghi application build/version, commit hoặc image digest, config revision và deployment ID từ hệ thống triển khai. Đây là metadata của ứng dụng, không phải lúc nào cũng có thể suy ra từ JVM.

Nếu ứng dụng cung cấp health/info endpoint, chỉ truy vấn endpoint đã được phép và không làm lộ secrets. Lưu version/build cùng timestamp.

## 5. Snapshot hệ điều hành trên Linux

### 5.1. Ghi host và thời gian

~~~bash
date -Is
hostname
uname -a
uptime
free -h
vmstat 1 5
~~~

Các lệnh này giúp ghi thời gian, host/kernel, uptime, memory tổng quan và một chuỗi quan sát CPU/memory/swap. vmstat cần được đọc theo cột và khoảng lấy mẫu; dòng đầu có thể là trung bình từ lúc boot tùy phiên bản.

### 5.2. Snapshot process

~~~bash
ps -p <pid> -o pid,ppid,lstart,etime,%cpu,%mem,rss,vsz,nlwp,args
cat /proc/<pid>/status
cat /proc/<pid>/limits
~~~

RSS là resident memory, không phải heap used. VSZ là virtual address space, có thể gồm vùng reserve. NLWP/Threads là số OS thread. /proc/<pid>/limits cho biết giới hạn tài nguyên như open files và process limits.

Không nhân thread count với Xss rồi coi kết quả là RSS chính xác; stack có thể reserve và commit theo cách khác nhau.

### 5.3. Memory mapping

~~~bash
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
~~~

smaps_rollup tóm tắt RSS/PSS và private/shared pages. pmap -x giúp xem từng mapping. Một số hệ thống có thể không cài pmap hoặc hạn chế quyền đọc.

Nếu RSS tăng nhưng heap ổn định, mapping và private dirty pages có thể gợi ý nguồn tăng. Cần kết hợp NMT, direct buffer và native profiler để xác định chủ sở hữu.

### 5.4. CPU và thread tại OS

~~~bash
top -H -p <pid>
ps -L -p <pid> -o pid,tid,psr,stat,pcpu,comm
~~~

Dùng để tìm OS thread đang tiêu thụ CPU hoặc trạng thái bất thường. TID trong Linux có thể đối chiếu với native thread ID trong thread dump sau khi đổi hệ cơ số theo cách JVM hiển thị. Đừng kết luận chỉ từ một snapshot; lấy mẫu vài lần để thấy thread có tiếp tục bận hay không.

## 6. Snapshot hệ điều hành trên Windows

PowerShell có thể lấy snapshot process:

~~~powershell
Get-Date -Format o
Get-Process -Id <pid> | Select-Object Id, ProcessName, CPU, WorkingSet64, PrivateMemorySize64, VirtualMemorySize64, HandleCount, Threads
~~~

Lấy command line và executable path qua CIM:

~~~powershell
Get-CimInstance Win32_Process -Filter "ProcessId = <pid>" |
    Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine, CreationDate
~~~

Working Set là trang process đang resident; PrivateMemorySize là private committed memory theo API process; VirtualMemorySize là virtual address space. Thread và handle count là các tài nguyên process đang giữ.

Dùng Performance Monitor để ghi counters theo thời gian, chẳng hạn process private bytes, working set, thread count, CPU và system commit. Tên counter có thể khác theo locale và Windows version.

## 7. Thu thập heap và GC metrics ít tác động

### 7.1. Heap snapshot qua jcmd

~~~bash
jcmd <pid> GC.heap_info
~~~

Lệnh cung cấp thông tin heap theo collector/JDK. Ghi cả timestamp và output nguyên bản.

JMX MemoryMXBean/MemoryPoolMXBean có thể cung cấp used/committed/max và pool usage. Lấy snapshot nhiều lần theo khoảng thời gian để thấy xu hướng; một con số đơn lẻ không phân biệt được allocation churn với retained live set.

### 7.2. GC log hiện có

Tìm GC log của process đang chạy và sao chép phần liên quan đến incident window. Giữ nguyên timestamp, tag, rotation segment và file name. Không chỉ trích một dòng pause nếu cần hiểu cả chu kỳ concurrent hoặc full GC.

Đối chiếu collection cause và loại collector event, heap before/after/capacity, pause duration, concurrent cycle start/end, promotion, old occupancy, evacuation failure nếu được log, safepoint wait và time spent at safepoint.

Nếu logging chưa bật, không thể tái tạo đầy đủ lịch sử GC bằng cách restart sau sự cố. Ghi rõ khoảng dữ liệu bị thiếu; lên kế hoạch bật logging cho lần chạy tiếp theo sau khi đã lưu bằng chứng hiện tại.

### 7.3. Bật logging cho lần khởi chạy sau

Với JDK 9 trở lên:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Với JDK 8:

~~~bash
-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log
~~~

Cú pháp và tag phụ thuộc JDK. Kiểm tra log volume, rotation, dung lượng disk và chính sách lưu trước khi áp dụng.

## 8. Thu thập thread dump

### 8.1. Lấy thread dump bằng jcmd

~~~bash
jcmd <pid> Thread.print -l
~~~

Output thường chứa thread name và trạng thái, Java stack trace, monitor đang giữ hoặc chờ, lock information khi được hỗ trợ, native thread ID và một số metadata runtime.

Thread dump là snapshot. Nó không tự chứng minh deadlock hoặc nguyên nhân latency.

### 8.2. Lấy nhiều snapshot có khoảng cách

Một dump đơn lẻ có thể bắt đúng khoảnh khắc thread chờ bình thường. Với nghi ngờ deadlock, lock contention hoặc thread bị kẹt, lấy khoảng ba snapshot cách nhau khoảng 5–10 giây, nếu process và tải cho phép.

So sánh thread giữ nguyên stack qua các lần dump, thread liên tục chờ cùng monitor/ownable synchronizer, lock owner có tiến triển hay không, số thread RUNNABLE/BLOCKED/WAITING/TIMED_WAITING và pool worker có bị cạn hoặc queue tăng không.

Không tạo dump liên tục mỗi giây trên process đang quá tải. Giữ số lượng vừa đủ để so sánh và tránh gây thêm I/O.

### 8.3. Tìm deadlock và thread starvation

Dấu hiệu cần điều tra:
- Deadlock report trong dump.
- Nhiều thread BLOCKED trên cùng lock.
- Thread pool worker đều chờ một dependency.
- Thread RUNNABLE tiêu thụ CPU cao trong cùng stack.
- Producer tiếp tục tạo task trong khi consumer không tiến triển.
- Thread count tăng liên tục sau mỗi request/deployment.

Phân biệt thread deadlock, lock contention, dependency stall và thread pool starvation. Chúng có biểu hiện gần nhau nhưng cách xử lý khác nhau.

### 8.4. Thread dump không thay thế JFR

Thread dump cho stack snapshot; JFR có thể cho timeline về thread park, monitor contention, CPU sample, allocation và GC event tùy recording. Dùng cả hai khi cần nối trạng thái thread với thời gian và tải.

## 9. Thu thập Java Flight Recorder

### 9.1. Khi nào dùng JFR?

JFR hữu ích khi cần timeline có chi phí thấp tương đối so với một số profiler khác, tùy JDK và recording configuration. Nó có thể ghi GC/GC phase, heap summary/allocation samples, CPU execution samples, thread park/monitor contention/thread lifecycle, class loading/compilation/exception và socket/file I/O event nếu cấu hình hỗ trợ.

JFR không tự động ghi mọi event ở mọi mức chi tiết. Kiểm tra JDK version, recording settings và event metadata.

### 9.2. Ghi recording có thời lượng giới hạn

Ví dụ với JDK có hỗ trợ JFR qua jcmd:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=incident.jfr
~~~

Sau khi hoàn tất:

~~~bash
jfr summary incident.jfr
jfr print --categories "GC,Java Application" incident.jfr
~~~

Cú pháp jfr print và category filter thay đổi theo JDK. Nếu recording đã được tạo trong memory hoặc chưa có filename, dùng JFR.dump theo tên recording và cú pháp của runtime.

### 9.3. Không dùng profile recording quá nặng mặc định

Profile settings có thể bật nhiều event hơn default settings. Thời lượng dài, stack trace sâu hoặc event threshold thấp có thể làm tăng overhead và kích thước file.

Bắt đầu bằng recording ngắn, có câu hỏi rõ. Nếu cần phân tích chi tiết, điều chỉnh settings có chủ đích và đo overhead trên staging trước.

### 9.4. Lưu metadata của recording

Ghi JDK vendor/version, recording name/settings/thời lượng, thời điểm bắt đầu/kết thúc, PID và host/container, event bật/tắt nếu custom, kích thước file và checksum.

Không coi allocation sample là tổng allocation chính xác. JFR sampling phù hợp tìm call path nổi bật; cần counter hoặc profiler chuyên dụng nếu cần tổng byte chính xác.

## 10. Heap histogram và heap dump: bằng chứng nặng hơn

### 10.1. Histogram trước heap dump

Histogram cho số instance và shallow bytes theo class. Trên HotSpot:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Tùy chọn và semantics thay đổi theo JDK; một số chế độ có thể yêu cầu xử lý GC hoặc bao gồm object unreachable. Đọc help của runtime trước khi chạy.

Histogram có thể tiêu tốn CPU và gây pause đáng kể trên heap lớn. Chỉ lấy khi cần xác định class nào chiếm heap hoặc heap dump chưa cần thiết.

### 10.2. Heap dump

Ví dụ:

~~~bash
jcmd <pid> GC.heap_dump /secure/path/incident.hprof
~~~

Heap dump hữu ích để phân tích object graph, retained size, dominator tree và paths to GC roots. Nhưng nó có thể gây pause hoặc kích hoạt công việc GC tùy command/options/JDK, tạo file rất lớn, cần thêm disk/I/O và chứa credentials, token, session hoặc dữ liệu người dùng.

Trước khi chạy, kiểm tra dung lượng disk, quyền ghi, vị trí bảo mật, tác động tới latency và khả năng chấp nhận pause. Kiểm tra cú pháp help của GC.heap_dump trên JDK mục tiêu để xác nhận option.

### 10.3. Không restart trước khi dump nếu heap state là bằng chứng

Heap dump sau restart chỉ mô tả process mới hoặc trạng thái sau khi dữ liệu cũ đã mất. Nếu nghi heap retention/leak, thu thập histogram/dump khi process còn ở trạng thái gặp lỗi, nếu an toàn và được phép.

Nếu không thể lấy dump, ghi lý do và giữ GC log, heap metrics, JFR và các snapshot còn lại.

## 11. Native memory và container evidence

### 11.1. NMT chỉ có nếu bật lúc khởi chạy

Kiểm tra trạng thái và lấy summary:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Nếu NMT đã được bật, có thể tạo baseline và diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT không thể bật hồi tố cho allocation đã xảy ra và không bao phủ mọi native allocation của thư viện bên thứ ba. Nếu NMT chưa bật, ghi nhận khoảng trống và cân nhắc bật ở lần chạy tiếp theo.

### 11.2. Direct buffer và class loader

Nếu memory growth nằm ngoài heap:
- Lấy BufferPoolMXBean count, memoryUsed và totalCapacity.
- Lấy Metaspace/Code Cache pool usage.
- Dùng lệnh jcmd VM.classloader_stats nếu nghi class loader tăng.
- Kiểm tra thread count và native stack.
- Đối chiếu RSS/PSS/private pages và memory mapping.

Không cộng các pool JVM thành RSS vì chúng đo phạm vi khác nhau.

### 11.3. Cgroup v2

Sau khi xác định cgroup path của process, lấy:

~~~bash
cat /proc/<pid>/cgroup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

Nếu process nằm trong subdirectory, thay /sys/fs/cgroup bằng mount path và cgroup path thực tế. Các file memory/cpu phản ánh charge và quota của cgroup; có thể bao gồm process khác, file cache và kernel memory.

Ghi OOM/oom_kill event, CPU throttling và memory current cùng timestamp. Nếu container bị OOM-kill, JVM có thể không kịp ghi OutOfMemoryError.

## 12. Chọn bằng chứng theo triệu chứng

| Triệu chứng | Bộ bằng chứng đầu tiên | Bằng chứng nâng cao nếu cần |
|---|---|---|
| p99 tăng, throughput giảm | APM, GC log, CPU/CPU throttling, JFR ngắn | Thread dump, profiler |
| CPU process cao | OS per-thread CPU, JFR execution samples, thread dump | Native profiler/perf |
| Thread bị treo hoặc request không tiến triển | 3 thread dump có khoảng cách, lock/queue metrics | JFR monitor/park events |
| Heap tăng sau GC | Heap metrics, GC log, histogram | Heap dump, dominator tree |
| RSS tăng nhưng heap ổn định | RSS/PSS, NMT, BufferPoolMXBean, thread count, cgroup stat | Native allocation profiler, mapping analysis |
| Full GC/OOM | GC log, heap info, flags, cgroup memory events | Heap dump, JFR, NMT |
| Container restart/OOM-kill | Pod/container events, cgroup memory, process exit status | Kernel/runtime logs, core dump nếu được phép |
| Startup chậm | Startup log, JDK flags, class loading/JFR | Class load trace, filesystem/network diagnostics |

Bảng này giúp chọn đúng công cụ. Không thu heap dump cho mọi sự cố CPU, và không lấy thread dump làm bằng chứng duy nhất cho memory leak.

## 13. Bộ bằng chứng tối thiểu theo thứ tự thực hiện

Một bộ capture ban đầu thường gồm:

1. Incident ID, timestamp, host/pod/container, PID, application build.
2. JDK version, JVM command line và flags.
3. OS/process snapshot: CPU, RSS/VSZ, thread count, limits.
4. Cgroup memory/CPU counters nếu chạy trong container.
5. JVM heap info và metrics dashboard tại cùng thời điểm.
6. GC log hiện có bao phủ incident window.
7. Khoảng ba thread dump nếu nghi thread/lock/CPU.
8. JFR ngắn nếu có hỗ trợ và overhead chấp nhận được.
9. NMT summary nếu đã bật.
10. Histogram/heap dump/native profiler chỉ khi giả thuyết yêu cầu.

Không phải mọi sự cố đều cần đủ mười mục. Chọn tập con tối thiểu phù hợp với triệu chứng và ghi rõ mục nào chưa lấy được.

## 14. Lưu artifact, checksum và manifest

### 14.1. Quy ước tên file

Dùng incident ID, host/pod, PID và timestamp trong tên file. Ví dụ:

~~~text
INC-4821-api-7d9f-pid-1842-20261205T143210Z-jvm-flags.txt
INC-4821-api-7d9f-pid-1842-20261205T143215Z-thread-01.txt
INC-4821-api-7d9f-pid-1842-20261205T143225Z-thread-02.txt
INC-4821-api-7d9f-pid-1842-20261205T143235Z-thread-03.txt
INC-4821-api-7d9f-pid-1842-20261205T143300Z-incident.jfr
~~~

Không dùng tên chung như dump.txt hoặc latest.log nếu có nhiều instance.

### 14.2. Tạo checksum

Linux:

~~~bash
sha256sum *.txt *.log *.jfr *.hprof
~~~

Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -Path .\*
~~~

Checksum giúp phát hiện artifact bị thay đổi khi sao chép. Nó không chứng minh nội dung đúng hoặc đầy đủ; cần giữ cả nguồn, timestamp và command line đã tạo file.

### 14.3. Manifest bằng chứng

Mỗi artifact nên có file name và SHA-256, PID/host/pod/container, JDK version và application build, timestamp bắt đầu/kết thúc, command hoặc dashboard query đã dùng, người/công cụ thu thập, mức tác động dự kiến và ghi chú lỗi/phần thiếu/dữ liệu đã redacted.

## 15. Mẫu lệnh capture nhanh

### 15.1. Linux và HotSpot

Ví dụ dưới đây là khung thao tác; thay PID, incident ID và thư mục lưu theo môi trường:

~~~bash
date -Is
hostname
uname -a
uptime
free -h
ps -p <pid> -o pid,ppid,lstart,etime,%cpu,%mem,rss,vsz,nlwp,args
cat /proc/<pid>/status
cat /proc/<pid>/limits
cat /proc/<pid>/cgroup
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
jcmd <pid> VM.native_memory summary
~~~

Lệnh NMT có thể báo không khả dụng nếu chưa bật từ startup. Không coi lỗi đó là bằng chứng memory ổn định.

### 15.2. Windows và HotSpot

PowerShell:

~~~powershell
Get-Date -Format o
Get-ComputerInfo | Select-Object CsName, WindowsProductName, OsVersion
Get-Process -Id <pid> | Select-Object Id, ProcessName, CPU, WorkingSet64, PrivateMemorySize64, VirtualMemorySize64, HandleCount, Threads
Get-CimInstance Win32_Process -Filter "ProcessId = <pid>" |
    Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine, CreationDate
~~~

Nếu jcmd có trong PATH:

~~~powershell
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
~~~

Redirect output vào file có timestamp và bảo vệ thư mục chứa artifact.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Restart ngay khi thấy chậm | Mất thread/heap/process state | Lấy snapshot nhanh trước nếu an toàn |
| Đổi nhiều flag trước khi lưu baseline | Không biết cấu hình cũ và nguyên nhân | Lưu command line, flags và config revision |
| Chỉ lấy một thread dump | Không biết thread có tiến triển không | Lấy vài snapshot cách nhau |
| Chỉ nhìn heap used | Bỏ qua native/off-heap/container memory | Đối chiếu JVM với OS/cgroup |
| Bật heap dump trong mọi incident | Pause, disk pressure và rò rỉ dữ liệu nhạy cảm | Chỉ dump khi giả thuyết cần object graph |
| Coi NMT là tổng native memory | Bỏ sót native library bên thứ ba | Kết hợp BufferPool, RSS và native profiler |
| Bật GC logging sau khi restart rồi coi là lịch sử | Không có dữ liệu trước restart | Giữ log hiện có và ghi rõ khoảng thiếu |
| Lấy artifact không có timestamp | Khó đối chiếu log và metrics | Đồng bộ thời gian và đặt tên có incident ID |
| Chia sẻ dump công khai | Lộ token/session/payload | Lưu và chia sẻ theo quyền hạn |
| Thu thập quá nhiều công cụ cùng lúc | Tăng overhead và làm nhiễu sự cố | Từ ít tác động đến nặng hơn |
| Không ghi command đã chạy | Không thể tái lập hoặc kiểm chứng | Lưu manifest, output và checksum |

## 17. Checklist trước khi đổi cấu hình hoặc restart

- [ ] Ghi incident ID, timestamp, host/pod, PID và application build.
- [ ] Lưu JDK version, JVM command line và flags hiện tại.
- [ ] Chụp OS/process snapshot và resource limits.
- [ ] Chụp cgroup memory/CPU metrics nếu có.
- [ ] Lưu heap info, GC metrics và GC log hiện có.
- [ ] Lấy thread dump nếu triệu chứng liên quan thread/lock/CPU.
- [ ] Lấy JFR ngắn nếu phù hợp và runtime hỗ trợ.
- [ ] Chỉ lấy heap dump/NMT detail/native profile khi cần và đã đánh giá tác động.
- [ ] Ghi rõ artifact nào không thu thập được và lý do.
- [ ] Tạo manifest/checksum và lưu an toàn.
- [ ] Ghi lại cấu hình cũ trước khi thay đổi.
- [ ] Sau thay đổi/restart, lưu timestamp, revision mới và kết quả health check để so sánh.

Nếu không thể hoàn tất mọi mục trong thời gian cho phép, ưu tiên identity/configuration, OS/JVM snapshot, GC log và thread dump phù hợp triệu chứng. Ghi lại giới hạn dữ liệu để người phân tích không suy diễn quá mức.

## 18. Ghi nhớ

Bằng chứng tốt phải có ngữ cảnh, timestamp, nguồn và mức tác động. Trước khi đổi cấu hình hoặc restart, hãy nhận diện đúng process/JDK, ghi command line/flags, chụp OS/JVM/container metrics, lưu GC log hiện có và lấy thread dump hoặc JFR phù hợp với triệu chứng.

Heap dump, histogram chi tiết, NMT detail và native profiler có thể cung cấp bằng chứng sâu hơn nhưng cũng có chi phí về pause, CPU, disk và bảo mật. Chỉ dùng chúng khi câu hỏi điều tra cần đến và process có thể chịu tác động.

Không kết luận từ một chỉ số đơn lẻ. Ghép timeline giữa APM, GC log, thread dump, JFR, process metrics và cgroup events. Lưu command, timestamp, artifact và checksum; ghi rõ phần thiếu. Sau khi evidence đã được bảo toàn, mới thực hiện thay đổi hoặc restart theo quy trình sự cố và so sánh trạng thái sau can thiệp với baseline.
