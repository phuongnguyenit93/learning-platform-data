# Chỉ số hệ điều hành: CPU, RAM, file descriptor và socket

Apache Tomcat là một **tiến trình JVM**. Dù bộ đếm request, session và thread của Tomcat có vẻ bình thường, server vẫn có thể chậm hoặc ngừng phục vụ vì CPU bị giới hạn bởi container, RAM ngoài Java heap tăng, tiến trình chạm trần file descriptor, hoặc hàng nghìn socket rơi vào trạng thái bất thường. Vì vậy giám sát Tomcat production cần đặt chỉ số của **hệ điều hành** cạnh chỉ số **JVM và Connector**, rồi kết luận dựa trên quan hệ giữa chúng chứ không chỉ nhìn một biểu đồ.

Bài học thuộc chương **Giám sát** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, hướng đến kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng Java. Bốn nhóm chính gồm **CPU, RAM, file descriptor (FD) và socket**. Phạm vi thực hành chủ yếu trên Linux; với Windows, tên counter và công cụ khác nhưng nguyên tắc phân biệt host/process/JVM vẫn tương tự.

Mục tiêu sau bài:

1. Xác định chính xác một metric mô tả **host, container/cgroup, tiến trình Tomcat hay chính JVM**.
2. Đọc CPU utilization, quota/throttling, load và CPU time mà không nhầm chúng với nhau.
3. Phân biệt memory available, RSS, Java heap, native/direct memory và giới hạn cgroup.
4. Hiểu FD limit, số FD đang mở và quan hệ giữa FD với kết nối TCP/file/tài nguyên hệ điều hành.
5. Đọc trạng thái socket, backlog, lỗi kết nối và dấu hiệu leak hoặc quá tải.
6. Liên kết OS metrics với JMX, access log, GC/threads, HTTP latency và cấu hình Tomcat.
7. Thiết lập cách lấy mẫu, cảnh báo và quy trình chẩn đoán an toàn cho production.

## 1. Bốn phạm vi đo phải phân biệt

Trong một máy có nhiều ứng dụng hoặc một cụm Kubernetes, câu hỏi **“CPU 95% là CPU của ai?”** quan trọng hơn chính giá trị 95%.

| Phạm vi | Ví dụ số liệu | Câu hỏi trả lời |
|---|---|---|
| **Host/VM** | CPU tổng, MemAvailable, disk I/O, socket toàn máy | Máy chủ có cạn tài nguyên hay không? |
| **Container/cgroup** | memory.current, memory.max, cpu.stat, cpu.max | Workload có chạm giới hạn được cấp không? |
| **Tiến trình Tomcat/PID** | CPU time, RSS, FD count, số thread, TCP sockets | Chính JVM Tomcat tiêu thụ bao nhiêu? |
| **JVM/Tomcat runtime** | Heap, non-heap, GC pause, busy threads, request latency | Thành phần Java/Connector nào gây ra hoặc chịu ảnh hưởng? |

Một host có thể còn 16 GiB RAM nhưng container Tomcat với giới hạn 2 GiB đã bị OOM kill. Ngược lại, một tiến trình Java có RSS lớn vì direct buffers và memory-mapped files trong khi **heap used** còn thấp. Tương tự, node CPU có vẻ chỉ tải 30% nhưng một container bị CPU quota throttling mạnh.

~~~mermaid
flowchart TD
    U["HTTP clients"] --> P["Proxy / Load balancer"]
    P --> T["Tomcat Connector"]
    T --> J["JVM: heap, GC, threads, direct buffers"]
    J --> OS["Linux process: CPU time, RSS, FD, sockets"]
    OS --> CG["cgroup: CPU quota, memory limit, pids"]
    CG --> H["Host/VM: CPU, RAM, kernel, network"]
    T -. "JMX / access log / request metrics" .-> OBS["Telemetry / dashboards"]
    J -. "JVM metrics" .-> OBS
    OS -. "/proc / process exporter" .-> OBS
    CG -. "cgroup / container metrics" .-> OBS
    H -. "node exporter / host tools" .-> OBS
~~~

**Quy tắc chẩn đoán:** luôn ghi nhãn metric với instance, node, container, PID hoặc service identity. Khi một JVM restart, PID và counter cumulative có thể thay đổi; dashboard không được nhầm chuỗi counter mới với phần tiếp nối của tiến trình trước.

## 2. Xác định đúng Tomcat instance và môi trường

Trước khi chạy công cụ, xác nhận **PID** thuộc Tomcat nào, CATALINA_BASE nào và nó đang sống trên host hoặc container nào. Đây là bước quan trọng khi một host có nhiều JVM hoặc nhiều instance Tomcat dùng chung CATALINA_HOME.

~~~bash
# Linux: đọc danh sách JVM có quyền quan sát.
jcmd -l

# Hoặc xem lệnh khởi động Tomcat và PID.
ps -eo pid,ppid,user,etime,%cpu,%mem,args | grep '[o]rg.apache.catalina.startup.Bootstrap'

# Ví dụ nếu PID đã xác nhận là 12345:
ps -p 12345 -o pid,ppid,etime,stat,nlwp,%cpu,%mem,rss,vsz,args
~~~

Các lệnh ở trên **chỉ đọc**. Trong thực tế, process command line hoặc JVM properties đôi khi chứa đường dẫn/giá trị nhạy cảm vì cách ứng dụng được khởi động; không copy nguyên output vào ticket/chat. Nếu Tomcat dùng service wrapper hoặc custom main class, chuỗi Bootstrap có thể không xuất hiện như ví dụ.

### Linux host và Kubernetes khác nhau ở đâu?

Trên host, lệnh ps, top, ss và /proc có thể thấy các process theo quyền quan sát của OS. Trong container, PID namespace và network namespace quyết định lệnh nhìn thấy **những process/socket nào**; một số metric đọc từ /proc là ở cấp host, trong khi cgroup thể hiện giới hạn của container. Không tự coi số liệu free hoặc top trong container là giới hạn memory/cpu thực của pod.

Đối với Kubernetes, gắn metric với **namespace, pod, container, node** và thời điểm rollout. Một Pod có thể chứa nhiều container (Tomcat, sidecar exporter, proxy); tổng memory của Pod khác memory của tiến trình Tomcat.

### Ghi điểm chuẩn khi hệ thống đang khỏe

Khi chưa có incident, lấy baseline cho cùng khung giờ và kiểu tải:

- Throughput HTTP (requests/s), p50/p95/p99 latency, 4xx/5xx.
- Host CPU, process CPU, throttling cgroup và load.
- Host MemAvailable, process RSS, JVM heap/GC và container working set.
- FD count/max, kết nối ESTABLISHED/CLOSE_WAIT/TIME_WAIT, socket errors.
- Tomcat busy/current threads, maxConnections, queue tại proxy và node.

Không đặt cảnh báo chỉ từ một “ngưỡng vàng” chung cho mọi workload. Một ứng dụng streaming/WebSocket có hành vi FD/socket khác ứng dụng HTTP request ngắn; batch import có CPU/RSS khác API đọc dữ liệu.

## 3. CPU: utilization, CPU time, load và iowait

CPU utilization thể hiện tỷ lệ thời gian CPU thực hiện công việc trong một khoảng. Nó khác **thời gian CPU tích lũy của tiến trình**, **load average** và **iowait**.

| Metric | Bản chất | Diễn giải đúng |
|---|---|---|
| Host CPU utilization | Phân bố thời gian CPU của các core | Mức bận chung của host, gồm các workload khác |
| Process CPU time | Tổng số giây CPU tích lũy của các thread trong process | Counter tăng theo thời gian, nên dùng rate |
| Process CPU utilization | Rate CPU time trên wall time | Có thể vượt 100% nếu quy ước 100% = 1 core |
| Load average | Trung bình số task runnable hoặc chờ I/O không ngắt được trên Linux | Không phải phần trăm CPU |
| iowait | Thời gian CPU idle trong khi có I/O chờ theo kernel accounting | Không tự xác định được service nào đang lỗi I/O |
| CPU throttling | Thời gian/chu kỳ cgroup bị quota ngăn chạy | Có thể cao dù host CPU chưa đầy |
| CPU steal | Thời gian VM muốn chạy nhưng hypervisor cấp cho workload khác | Gợi ý contention tại tầng ảo hóa |

### Lệnh quan sát nhanh

~~~bash
# Tải host trong các khoảng lấy mẫu, mỗi giây một lần.
vmstat 1 5

# Xem CPU toàn máy và theo tiến trình; thoát khi đã đủ mẫu.
top

# Nếu sysstat đã cài, xem CPU của đúng PID.
pidstat -p 12345 -u 1 5

# Load average và uptime.
uptime
~~~

Trong output vmstat, các cột như us (user), sy (system), id (idle), wa (iowait), st (steal) mang ý nghĩa cấp CPU/host. **Dòng đầu** của một số lệnh có thể là trung bình từ lần boot, không phải khoảng một giây vừa qua; cần xem các dòng mẫu tiếp theo.

### Tại sao process CPU có thể là 250%?

Nhiều công cụ Linux quy ước **100% process CPU tương đương một logical CPU bận trọn khoảng đo**. Ví dụ, nếu các thread của Tomcat dùng 2,5 CPU-seconds trong một giây wall time, process CPU là **250%** theo quy ước đó. Trên host 8 logical CPUs, nó tương đương khoảng 31,25% tổng công suất CPU của host, trước khi tính quota/cgroup.

Đừng đối chiếu process CPU 250% với host CPU 80% và kết luận dashboard sai; chúng thường dùng **mẫu số khác nhau**.

### CPU time và tần suất lấy mẫu

Một counter như process_cpu_seconds_total tích lũy theo thời gian. Nếu tăng từ 900 lên 912 CPU-seconds trong 6 giây thực, process đã dùng trung bình 2 core:

~~~text
(912 - 900) CPU-seconds / 6 wall-seconds = 2 CPU cores
~~~

Cần lấy **rate** counter thay vì so trực tiếp giá trị tích lũy giữa các JVM. Khi process restart, counter reset; một hệ thống metrics phù hợp sẽ xử lý reset khi tính rate.

## 4. CPU quota và throttling trong container

Trong Kubernetes hoặc container runtime, CPU có thể bị giới hạn bằng cgroup quota. Hai chỉ số phải đọc song song: **CPU thực tiêu thụ** và **thời gian/chu kỳ bị throttling**.

Với Linux cgroup v2, thông tin có thể nằm tại đường cgroup tương ứng với tiến trình:

~~~bash
# Gợi ý định vị cgroup membership, tùy namespace/permission.
cat /proc/12345/cgroup

# Ví dụ đọc trong container nếu /sys/fs/cgroup được mount tương ứng.
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

Ví dụ cpu.max:

~~~text
50000 100000
~~~

Giá trị này minh họa quota 50.000 microseconds trên period 100.000 microseconds, tức trung bình **0,5 CPU core**. Nếu dòng bắt đầu bằng max, cgroup đó không áp quota CPU ở tầng tương ứng; vẫn có thể có hạn chế bởi cgroup tổ tiên, resource requests/limits hoặc các workload khác.

Trong cpu.stat (cgroup v2), thường có các counter như nr_periods, nr_throttled và throttled_usec. Phải tính **delta trên một khoảng**, không dùng tổng tích lũy từ khi container tạo làm biểu đồ “hiện tại”.

### Ví dụ CPU throttling không rõ từ host dashboard

Tomcat chạy trong Pod được giới hạn 0,5 core. Một request cần khoảng 0,2 CPU-second để xử lý JSON. Khi nhiều request cùng tới, thời gian hoàn thành tăng vì quota bị dùng hết, dù node Kubernetes còn nhiều CPU nhàn rỗi.

Dấu hiệu:

1. Request latency tăng và hàng đợi xử lý có thể kéo dài.
2. Process CPU gần mức quota, nhưng host CPU utilization không cao.
3. nr_throttled/throttled_usec tăng ở cùng khoảng tải.
4. GC, JSON parsing hoặc công việc nặng CPU có thể bị ảnh hưởng.

Không kết luận cứ thấy throttling là phải tăng CPU limit. Cần đối chiếu throughput, latency, baseline, CPU demand, code hotspots và chi phí; một vài chu kỳ bị throttle trong khoảng ngắn chưa đồng nghĩa sự cố.

**Chú ý môi trường:** cgroup v1 sử dụng các file/đơn vị khác (ví dụ cpu.cfs_quota_us, cpu.cfs_period_us, cpu.stat), nên không chạy cứng lệnh cgroup v2 rồi khẳng định “không có quota” khi file không tồn tại.

## 5. Liên hệ CPU với thread, GC và HTTP latency của Tomcat

Khi CPU cao, trước hết xác định nó đến từ **application code**, **GC**, **TLS/compression**, hay **công việc kernel**, rồi mới cân nhắc chỉnh maxThreads.

~~~text
CPU cao
  |
  +-- Process Tomcat CPU cũng cao?
  |     |
  |     +-- Có: lấy thread-level CPU, JVM GC metrics/thread dump.
  |     |       Kiểm tra hot loops, JSON, regex, encryption, GC, logging.
  |     |
  |     +-- Không: xem process khác, system CPU, iowait, steal.
  |
  +-- Container quota/throttling cao?
  |     |
  |     +-- Có: đối chiếu cpu.max, cpu.stat, tải thực, latency.
  |
  +-- Busy threads / backlog / HTTP latency tăng?
        |
        +-- Có: kiểm tra thread state, downstream và connection capacity.
~~~

Một Tomcat Connector có 200 worker threads nhưng CPU process chỉ tiêu thụ 0,4 core **không chứng minh 200 threads đang bận xử lý CPU**. Chúng có thể BLOCKED, WAITING, chờ database hoặc network I/O. Ngược lại, process CPU có thể rất cao do một vài thread xử lý tính toán nặng trong khi busy worker count chưa đạt trần.

### Xem CPU theo thread một cách có kiểm soát

~~~bash
# Linux: lấy mẫu CPU per-thread của đúng JVM.
pidstat -t -p 12345 -u 1 5

# Thread dump có thể lớn, nhạy cảm và ảnh hưởng nhẹ đến tiến trình.
# Chỉ chạy khi được phép trong quy trình sự cố.
jcmd 12345 Thread.print
~~~

Để đối chiếu Linux TID với Java thread trong dump, một số định dạng thread dump có **nid ở hệ hexadecimal**. Cần đổi TID decimal sang hex rồi tìm đúng nid, nhưng không dựa vào tên thread như bằng chứng duy nhất vì thread name được tái sử dụng hoặc tùy biến.

### GC không tự giải thích mọi CPU spike

Đặt cạnh process CPU các chỉ số JVM:

- Java heap used/committed/max.
- GC count, pause time, allocation rate.
- Số thread runnable/blocked/waiting.
- Throughput HTTP, p95/p99 latency và Tomcat busy threads.

Nếu CPU tăng cùng allocation rate và GC pause, xem heap pressure, object allocation hoặc rò rỉ. Nếu CPU tăng nhưng GC không đổi, có thể là code, compression, TLS hoặc logging. Nếu latency tăng mà CPU thấp, ưu tiên tìm lock contention, I/O, database pool, downstream timeout hoặc throttling trước khi tinh chỉnh heap.

## 6. RAM: không đồng nhất free, available, RSS và Java heap

**RAM là chỉ số dễ bị hiểu nhầm nhất** khi giám sát Tomcat, nhất là trong container.

| Thuật ngữ | Phạm vi | Diễn giải |
|---|---|---|
| MemTotal | Host | Tổng physical memory mà OS báo |
| MemFree | Host | Bộ nhớ hoàn toàn rảnh tại thời điểm đo |
| MemAvailable | Host | Ước lượng bộ nhớ có thể cấp cho workload mà chưa cần swap mạnh |
| Buffers/Cached | Host | Page cache/buffer của kernel; nhiều phần có thể thu hồi khi cần |
| RSS (Resident Set Size) | Process | Số trang bộ nhớ của process đang resident trong RAM, gồm nhiều loại vùng nhớ |
| VSZ/VIRT | Process | Virtual address space được ánh xạ/đặt chỗ, không phải RAM thực đã dùng |
| Java heap used | JVM | Dung lượng object heap đang sử dụng |
| Java heap committed | JVM | Bộ nhớ heap JVM đã commit |
| Java heap max | JVM | Giới hạn heap theo cấu hình/ergonomics |
| Native/direct/metaspace/thread stack | JVM + OS | Bộ nhớ ngoài Java heap, có thể đóng góp đáng kể vào RSS |
| memory.current / memory.max | cgroup v2 | Tổng sử dụng và limit trong cgroup theo kernel accounting |

Một host với MemFree thấp vẫn có thể vận hành bình thường nếu nhiều RAM đang được dùng làm page cache và **MemAvailable cao**. Ngược lại, nếu MemAvailable thấp kéo dài, swap activity cao hoặc host bắt đầu reclaim mạnh, đó là tín hiệu áp lực memory cần điều tra.

### Lệnh đo memory của host và tiến trình

~~~bash
# Tổng quan host: chú ý cột available.
free -h

# Memory counters theo /proc của hệ điều hành.
grep -E 'MemTotal|MemFree|MemAvailable|Buffers|Cached|SwapTotal|SwapFree' /proc/meminfo

# RSS, VSZ và tỷ lệ RAM của Tomcat PID.
ps -p 12345 -o pid,rss,vsz,%mem,etime,cmd

# Chi tiết process, cần quyền đọc tương ứng.
grep -E 'VmRSS|VmHWM|VmSize|VmSwap|Threads|FDSize' /proc/12345/status
~~~

Các trường VmRSS/VmHWM (đơn vị kB theo procfs), RSS và VSZ không dùng cùng đơn vị trong mọi công cụ. Không cộng trực tiếp những giá trị khác kiểu hoặc khác đơn vị. **FDSize là dung lượng bảng FD được cấp**, không phải số FD thực đang mở.

### Vì sao RSS khác heap used?

Một mô hình hữu ích:

~~~text
Tomcat process RSS (xấp xỉ, không phải phép cộng luôn chính xác)
  = resident Java heap
  + resident metaspace/class metadata
  + resident code cache/JIT
  + thread stack pages
  + direct/native buffers và native allocations
  + mapped libraries/files + các trang chia sẻ
  +/- cách kernel/công cụ tính shared/mapped resident memory
~~~

Vì có các vùng mapping dùng chung và khái niệm resident/committed khác nhau, **không được lấy RSS trừ heap used và gọi toàn bộ hiệu số là memory leak**. Cần so sánh xu hướng theo workload, baseline và từng nhóm bộ nhớ.

## 7. Memory giới hạn bởi cgroup và cơ chế OOM

Tomcat trong container có thể gặp **cgroup OOM kill** dù host còn nhiều RAM. Với cgroup v2, khi đường dẫn tương ứng có sẵn:

~~~bash
cat /proc/12345/cgroup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure
~~~

Ví dụ memory.max có giá trị 2147483648 nghĩa là **2 GiB**. Giá trị max biểu thị không giới hạn bởi **cgroup đó**, nhưng cgroup tổ tiên hoặc cấu hình hạ tầng khác vẫn có thể đặt giới hạn. memory.current là số liệu kernel accounting của cgroup, có thể bao gồm anonymous memory, file cache và các loại memory khác; không phải heap JVM.

Trong memory.events, các counter như high, max, oom và oom_kill giúp nhận diện tình huống chạm ngưỡng hoặc bị OOM kill. Cần xem **delta theo thời gian** và ngữ cảnh node/pod, không kết luận chỉ từ giá trị counter tích lũy khác 0.

### Phân biệt hai loại “hết bộ nhớ”

| Hiện tượng | Dấu hiệu | Hướng điều tra |
|---|---|---|
| **Java OutOfMemoryError** | JVM ném exception như Java heap space, Metaspace, Direct buffer memory | Heap/native sizing, GC, leak, classloader và các loại memory JVM |
| **Kernel/cgroup OOM kill** | Tiến trình bị SIGKILL hoặc container báo OOMKilled, có thể không có Java stack trace | cgroup limit/events, RSS, page cache, sibling processes, JVM max heap |

Container có thể chết mà **không kịp ghi Java OutOfMemoryError**. Ngược lại, ứng dụng có thể ném Java heap space OOME khi heap chạm -Xmx dù cgroup còn headroom. Hãy kết hợp status của runtime/container, kernel/cgroup counters và JVM metrics.

### Java heap max và container memory limit

Không cấp -Xmx bằng đúng toàn bộ memory limit của container mà bỏ qua metaspace, direct memory, thread stacks, JIT/code cache, native libraries, buffers và file cache. Ví dụ container giới hạn 2 GiB nhưng Xmx=2 GiB có thể bị OOM kill trước khi heap đạt max.

Mức headroom phải dựa vào số thread, TLS/NIO buffers, native libraries, class count, traffic và thời điểm tải cao. Đừng đưa một công thức cố định như “Xmx luôn bằng 75% limit” thành chuẩn tuyệt đối cho mọi ứng dụng.

### Memory Pressure Stall Information (PSI)

Linux PSI (nếu kernel/cgroup hỗ trợ) giúp đo **thời gian task bị trì hoãn do áp lực tài nguyên**, ví dụ memory.pressure. Một dashboard có memory.current cao nhưng không có OOM và PSI thấp có thể khác hẳn một workload đang reclaim stall mạnh. PSI hữu ích để nhận diện áp lực thực, nhưng cần tìm hiểu ý nghĩa avg10/avg60/avg300 và total theo tài liệu kernel trước khi đặt alert.

## 8. Điều tra native memory, direct buffers và thread stacks

Ngoài heap, Tomcat sử dụng nhiều bộ nhớ native: socket/TLS, direct byte buffers, class metadata, JIT code và thread stacks. Những ứng dụng dùng JNI, Netty, thư viện nén, image processing hoặc database drivers có thể có thêm allocations ngoài heap.

### Native Memory Tracking (NMT)

Với HotSpot/OpenJDK hỗ trợ, **Native Memory Tracking** giúp phân loại memory do JVM quản lý. Cần **bật từ lúc JVM start**, ví dụ với một trong các mức phù hợp:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Sau khi bật và tiến trình đang chạy, công cụ quản trị có thể đọc:

~~~bash
jcmd 12345 VM.native_memory summary scale=MB
~~~

NMT không bao phủ mọi allocation do thư viện native bên thứ ba tạo và có overhead, đặc biệt ở mức detail. Đừng chạy lệnh rồi coi kết quả NMT là bằng toàn bộ RSS; so sánh thêm /proc/PID/smaps_rollup (khi kernel/quyền hỗ trợ), heap/GC, thread count và native allocations khác.

~~~bash
# Một số kernel cung cấp số liệu memory mapping tổng hợp.
cat /proc/12345/smaps_rollup
~~~

### Thread stacks có thể đáng kể

Giả sử JVM có nhiều trăm hoặc hàng nghìn threads, mỗi thread có vùng stack được reserve, stack resident cộng dồn và bộ nhớ native của thread cũng tăng. Số thread cao không đồng nghĩa 100% stack reserve trở thành RSS, nhưng có thể góp phần đáng kể vào memory pressure.

Theo dõi đồng thời:

- Số Java/native threads và Tomcat busy threads.
- Heap, GC, metaspace, direct buffers.
- Process RSS, VmHWM và cgroup memory.current.
- Disk/page cache, upload temp files và traffic.

Khi RSS tăng sau mỗi lần redeploy, một khả năng là **classloader leak** hoặc thread/background task giữ tham chiếu WAR cũ, nhưng cần bằng chứng heap/classloader/thread trước khi kết luận. Không restart liên tục để xóa dấu hiệu mà chưa có bản ghi baseline và giải pháp căn nguyên.

## 9. File descriptor: tài nguyên dùng chung cho socket, file và pipe

Trên Linux, **file descriptor (FD)** là một số nguyên đại diện cho tài nguyên đã mở bởi process: regular file, socket, pipe, eventfd, epoll instance, v.v. Mỗi connection TCP thường có một socket FD trong tiến trình đang sở hữu nó. Tomcat còn mở log files, JAR/files, temporary files, pipes và các đối tượng native khác.

FD được cấp phát trong phạm vi tiến trình, và hệ điều hành có giới hạn **per-process** và **system-wide**. Chạm trần có thể khiến Tomcat không accept kết nối mới, không mở được file upload/log hoặc ném lỗi hệ điều hành như **Too many open files**.

### Đếm FD của đúng Tomcat process

~~~bash
# Đếm số entry file descriptor đang mở của PID đã xác nhận.
ls -U /proc/12345/fd | wc -l

# Xem soft/hard open-file limits của chính process, không phải shell hiện tại.
grep 'Max open files' /proc/12345/limits

# Thống kê hệ thống (ngữ nghĩa kernel version có thể khác).
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
~~~

Số file descriptor **đang mở** được đếm qua /proc/PID/fd. **FDSize** trong /proc/PID/status biểu thị số slot đã được cấp phát cho bảng descriptor, không phải open FD count; đừng nhầm nó là số kết nối. Việc liệt kê có thể thiếu một số entry trong race do FD được mở/đóng trong lúc đọc.

Trên Linux, giới hạn RLIMIT_NOFILE có **soft limit** đang áp dụng và **hard limit** tối đa mà tiến trình có thể nâng soft lên trong giới hạn quyền. Kết quả chạy ulimit -n từ shell quản trị hiện tại **không chứng minh** Tomcat service đang dùng cùng limit.

### Ví dụ đọc tỷ lệ FD

Giả sử một JVM đang có 7.200 FD và soft limit là 8.192:

~~~text
open_fds / soft_limit = 7200 / 8192 ~= 87.9%
~~~

Đây là mức cần điều tra, nhưng không phải cứ 88% là leak. Một ứng dụng sử dụng nhiều WebSocket connections hoặc có nhiều outbound keep-alive connections có thể cố ý duy trì số FD cao. Cần xem **đường tăng theo thời gian**, tải người dùng, loại descriptor và khoảng headroom cho spike/restart/drain.

### Xem loại FD mà không làm lộ dữ liệu

~~~bash
# Chỉ chạy khi được cấp quyền đọc procfs của process.
# Output có thể chứa đường dẫn file/Unix socket nhạy cảm.
ls -l /proc/12345/fd

# Liệt kê file/socket theo PID nếu lsof đã cài.
lsof -nP -p 12345
~~~

Nếu cần đếm theo loại, nên dùng một script/hệ thống giám sát đã được thẩm định để phân loại socket/file/pipe, tránh xuất toàn bộ đường dẫn vào ticket. **Số lượng dòng lsof không nhất thiết bằng FD count** vì lsof có thể hiển thị các đối tượng bổ sung như memory-mapped files và working directory; cần lọc đúng FD column để đếm.

## 10. Chẩn đoán FD leak và cấu hình giới hạn

Một FD leak điển hình là ứng dụng tạo tài nguyên liên tục nhưng không đóng, ví dụ:

- InputStream/FileInputStream không được đóng trong mọi nhánh exception.
- File upload/temp stream bị giữ sau request bị hủy.
- Outbound HTTP connection hoặc database connection bị leak trong thư viện/ứng dụng.
- WebSocket session và tài nguyên đi kèm không được giải phóng sau disconnect.
- Một bộ watcher/selector hoặc handler được tạo lặp lại sau redeploy.

**Không phải mọi FD tăng đều do code leak.** Tomcat giữ connection lâu theo keep-alive, proxy mở nhiều connection, các client WebSocket online tăng hoặc quá nhiều inbound requests cũng làm FD tăng hợp lệ.

### Phân biệt nhu cầu kết nối và leak

| Quan sát | Gợi ý | Bước xác minh |
|---|---|---|
| FD tăng cùng active HTTP/WebSocket connections | Tải và số socket hợp lệ tăng | Theo dõi FD và socket cùng thời điểm |
| Request giảm mạnh nhưng FD không giảm qua nhiều idle timeout | Có thể tồn connection/resource bị giữ | Phân loại FD và age của socket |
| FD tăng sau mỗi đợt redeploy | Có thể classloader/thread/resource leak | So sánh handle types, thread count, cleanup callbacks |
| Nhiều FD là regular files | Có thể leak stream/file hoặc log files | Lọc các path theo quyền và code paths |
| Nhiều socket CLOSE_WAIT do Tomcat sở hữu | Peer đóng nhưng ứng dụng chưa hoàn tất close | Xác định outbound/inbound owner và lifecycle |
| Nhiều TIME_WAIT toàn host | Nhiều kết nối TCP ngắn đã đóng | Phân biệt với FD mở của process và cổng nguồn |

### systemd và LimitNOFILE

Khi Tomcat được khởi động bởi systemd, **LimitNOFILE** trong unit/service overrides có thể quyết định RLIMIT_NOFILE của process. Ví dụ tham khảo:

~~~ini
[Service]
LimitNOFILE=65536
~~~

Đây là trích đoạn cấu hình unit, **không phải một lệnh để thực thi ngay trên production**. Nếu tăng limit, cần sửa unit trong quy trình cấu hình/triển khai, reload service manager và restart tiến trình theo kế hoạch, sau đó kiểm tra lại /proc/PID/limits. Không chỉ gõ ulimit -n trong terminal đang mở rồi kỳ vọng limit của Tomcat đã chạy tự đổi.

**Tăng RLIMIT_NOFILE không sửa leak.** Nó chỉ tăng trần mà process có thể tiếp cận; cần xác định vì sao FD count không ổn định và kiểm soát kết nối đồng thời, file streams, timeout và cleanup.

### system-wide FD capacity

Linux có giới hạn tài nguyên file handles ở cấp kernel và nhiều mức khác ở môi trường container. Một host có thể chịu ảnh hưởng bởi nhiều JVM, proxy hoặc sidecars. Khi lỗi xuất hiện ở nhiều process cùng lúc, kiểm tra system-level pressure và số lượng handles sử dụng trên host, không chỉ soft limit của Tomcat.

Không tăng sysctl tùy tiện khi chưa đo khả năng bộ nhớ/OS và ảnh hưởng của ứng dụng khác. Nếu cạn FD cùng lúc với RAM pressure, tăng FD ceiling có thể cho phép nhiều connection hơn và tiếp tục đẩy memory cao.

## 11. TCP socket và trạng thái kết nối

Một TCP connection có thể ở nhiều trạng thái trong vòng đời. Khi giám sát, phải phân biệt **socket do process Tomcat đang sở hữu** với **TCP state thuộc network namespace của host/container**.

| Trạng thái | Ý nghĩa tổng quan | Khi nào cần chú ý? |
|---|---|---|
| LISTEN | Server socket đang chờ connection mới | Port 8080/8443 có listen đúng interface không? |
| SYN_RECV | Server đã nhận SYN và đang trong handshake TCP | Tăng cao có thể liên quan connection surge/network attack |
| ESTABLISHED | TCP connection đã thiết lập | Bình thường cho HTTP keep-alive, WebSocket, DB outbound |
| CLOSE_WAIT | Local TCP nhận FIN từ peer, đang chờ ứng dụng đóng socket | Nhiều và kéo dài gợi ý close/cleanup chưa hoàn tất |
| FIN_WAIT1 / FIN_WAIT2 | Local đã chủ động đóng và đang chờ các bước kết thúc TCP | Tăng bất thường cần kiểm tra network/peer/timeout |
| TIME_WAIT | TCP giữ trạng thái sau khi đóng để đảm bảo an toàn protocol | Có thể rất nhiều dù process đã đóng FD |
| LAST_ACK | Local chờ ACK cuối sau FIN | Nhiều kéo dài có thể phản ánh network/peer issues |

**TIME_WAIT không đồng nghĩa FD leak trong JVM**: socket TIME_WAIT có thể được kernel giữ sau khi application đã đóng descriptor. Ngược lại, CLOSE_WAIT kéo dài gắn với process cần được điều tra để xem code có quên close hay bị mắc kẹt ở bước hoàn tất request.

### Lệnh thống kê socket

~~~bash
# Tổng quan socket theo namespace hiện tại.
ss -s

# TCP listeners và listening queue.
ss -ltn

# TCP connection liên quan port HTTP nội bộ 8080.
ss -tan '( sport = :8080 or dport = :8080 )'

# Xem socket states cụ thể; đôi khi cần quyền cao để thấy PID.
ss -tan state close-wait

# Chỉ liệt kê các socket liên quan tiến trình nếu được phép.
ss -tnp
~~~

ss -s có thể báo tổng theo socket state/protocol, không nhất thiết đúng số FD thuộc JVM. Cùng một process có thể tạo outbound connections tới database, cache, broker; thống kê chỉ port 8080 sẽ **không thấy** những socket outbound này.

### Ví dụ “nhiều ESTABLISHED” không nhất thiết là lỗi

Tomcat phục vụ ứng dụng với hàng nghìn WebSocket connections dài hạn. Phần lớn kết nối sẽ ở trạng thái ESTABLISHED trong một thời gian dài. Đó có thể là hành vi dự kiến nếu:

- Số active WebSocket sessions cũng tăng tương ứng.
- RSS/native memory, FD count và CPU vẫn trong ngân sách.
- Heartbeat/idle timeout được quản lý đúng.
- Handshake success, event delivery và disconnect rate bình thường.

Ngược lại, nếu số ESTABLISHED tăng nhưng active sessions không khớp, các socket có thể đang trong handshake chưa hoàn tất, kết nối HTTP keep-alive không được thống kê như WebSocket, hoặc phát sinh từ dịch vụ outbound. Cần phân loại bằng local/remote address, port và process ownership trước khi sửa Connector.

## 12. Listening backlog, connection errors và giới hạn Tomcat Connector

Tomcat có các thuộc tính như **maxConnections**, **acceptCount**, **maxThreads** (hoặc Executor) và timeout; chúng điều khiển những mặt khác nhau của công suất HTTP Connector.

| Khái niệm | Ý nghĩa thực tế | Không nên nhầm với |
|---|---|---|
| maxConnections | Giới hạn connections do Connector quản lý theo protocol/implementation | Worker thread count hoặc open FD count toàn process |
| acceptCount | Kích thước hàng đợi connection chờ khi không thể nhận thêm theo điều kiện của Connector/OS | Số request đã vào Servlet queue |
| maxThreads / Executor | Số thread có thể xử lý công việc theo cơ chế connector pool | MaxConnections hay cổng TCP listen |
| connectionTimeout | Timeout cho một số hoạt động đọc/thiết lập connection | Deadline cứng cho mọi request |
| keepAliveTimeout | Idle timeout giữa các HTTP keep-alive requests | WebSocket idle timeout của ứng dụng |
| OS listen backlog | Hàng đợi tại kernel socket chờ được accept | Tất cả connections ESTABLISHED |

### Quan sát kernel listen queue

~~~bash
# Trên Linux, đối với listening socket thường có:
# Recv-Q: số connection đã hoàn tất TCP handshake đang chờ accept.
# Send-Q: giới hạn backlog được cấu hình/áp dụng, tùy kernel/tool.
ss -ltn '( sport = :8080 )'

# Kernel network counters, xem delta chứ không chỉ tổng.
cat /proc/net/netstat
cat /proc/net/snmp
~~~

Nếu Recv-Q thường xuyên chạm Send-Q và counters như TcpExt ListenOverflows/ListenDrops tăng, có thể đang gặp **accept backlog pressure**. Nhưng cần đối chiếu Nginx/ingress upstream connection errors, SYN retransmits, số active connections và JVM CPU/GC.

Số liệu hàng đợi/listen có thể thay đổi rất nhanh, và **không phải mọi kernel/tool hiển thị giống nhau**. Một lần ss có Recv-Q=0 không chứng minh hệ thống không từng quá tải. Sử dụng sampling/counters theo khoảng và load test được phép để kiểm tra.

### Khi request chậm nhưng FD/socket còn thấp

Nếu busy thread count cao, latency tăng, FD count vẫn thấp và CPU thấp, bottleneck có thể là code waiting/blocked, database pool, lock hoặc downstream calls. Tăng maxConnections không giải quyết nút thắt đó. Nếu socket ESTABLISHED và FD tăng rất cao nhưng busy threads thấp, có thể là nhiều keep-alive/WebSocket idle connections hoặc idle timeout quá dài.

Không thay đồng thời maxConnections, acceptCount, maxThreads và OS backlog rồi không biết tác động từ yếu tố nào. Hãy đo baseline, tăng tải có kiểm soát, ghi policy trước/sau và kiểm tra cả 503/connect timeout lẫn memory/FD headroom.

## 13. Socket outbound, TIME_WAIT và giới hạn cổng nguồn

Tomcat không chỉ **nhận** HTTP connections. Nó cũng là TCP client khi kết nối tới database, Redis, message broker, object storage hoặc downstream HTTP services. Nhiều lỗi “Tomcat không còn kết nối được” xảy ra ở đường **outbound**, không liên quan trực tiếp tới acceptCount của Connector inbound.

Một kết nối outbound TCP thường được nhận diện bởi bộ bốn:

~~~text
(source IP, source port, destination IP, destination port)
~~~

Hệ điều hành cấp source port phù hợp (thường là ephemeral port). Nếu ứng dụng mở và đóng quá nhiều kết nối ngắn tới cùng destination, số cổng nguồn có thể trở thành nút thắt tại namespace/NAT cụ thể, nhất là khi nhiều connection còn TIME_WAIT.

### Quan sát pool outbound và kết nối lỗi

~~~bash
# Kiểm tra kết nối TCP tới database port 5432 trong namespace hiện tại.
ss -tan '( dport = :5432 or sport = :5432 )'

# Thống kê network counters qua thời gian nếu có nstat (iproute2).
nstat -az

# Tham khảo dải ephemeral ports của Linux.
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

Không tự quy kết cứ nhiều TIME_WAIT là “cạn port”: phải kiểm tra dải port, destination fan-out, NAT, các lỗi connect cụ thể và tình trạng connection pool. Với client HTTP hoặc database, nên dùng pooling/keep-alive, idle timeout và bounded concurrency đúng cách thay vì tăng mọi sysctl.

### CLOSE_WAIT khi remote peer đóng trước

Khi một outbound socket của Tomcat ở CLOSE_WAIT lâu, peer đã gửi FIN nhưng application hoặc thư viện bên Tomcat chưa đóng phần local. Có thể do stream/socket không được đóng, job bị treo hoặc lỗi cleanup. Hãy xác định socket thuộc **PID nào** và endpoint nào trước khi chỉ ra code; một CLOSE_WAIT ngắn là bình thường.

Đừng dùng lệnh hủy hàng loạt socket production chỉ vì thấy một bảng trạng thái TCP “xấu”; có thể làm gián đoạn transactions và che nguyên nhân. Giải pháp gốc nằm ở lifecycle của connection, timeout và backpressure.

### Connection tracking và lớp NAT

Hệ thống Kubernetes, cloud NAT hoặc firewall stateful có thể có **conntrack table** với capacity riêng. Một Pod Tomcat bị connection timeout không nhất thiết do hết FD trong JVM; node hoặc thiết bị mạng có thể đang chạm giới hạn conntrack, NAT mapping hoặc idle timeout. Vì thế cần liên hệ số liệu node/network infrastructure, không chỉ /proc/PID/fd và Tomcat Connector.

## 14. Kết hợp số liệu OS, JVM, Tomcat và ứng dụng

Một dashboard hiệu quả phải nối **triệu chứng người dùng** với **tài nguyên bên dưới**:

~~~mermaid
flowchart TD
    R["p95 / p99 HTTP latency, 5xx, throughput"] --> TC["Tomcat: busy/current threads, connections, requests"]
    TC --> CPU["CPU: host, process, quota throttling"]
    TC --> RAM["RAM: RSS, heap/GC, native, cgroup"]
    TC --> FD["FD: open count / soft limit, FD types"]
    TC --> NET["Socket: states, backlog, retransmit"]
    CPU --> DIAG["Thread CPU và GC / profiling"]
    RAM --> DIAG
    FD --> DIAG
    NET --> DIAG
    DIAG --> ROOT["Giả thuyết + kiểm chứng nguyên nhân"]
~~~

### Bộ metric theo từng câu hỏi

| Câu hỏi | Metric OS/container | Metric Tomcat/JVM giúp diễn giải |
|---|---|---|
| Vì sao latency tăng dù CPU host thấp? | cgroup throttling, process CPU, memory PSI | GC pause, busy threads, queue, downstream latency |
| Vì sao container bị OOMKilled? | memory.current/max/events, process RSS | Heap max/used, direct pool, metaspace, thread count |
| Vì sao không nhận thêm kết nối mới? | open FD/limit, LISTEN Recv-Q, socket errors | maxConnections, active connections, busy threads |
| Vì sao socket CLOSE_WAIT tăng? | Socket states theo PID/remote | Client pools, timeout, async cleanup, request failures |
| Vì sao CPU tăng khi không có request? | Process/thread CPU, host iowait/steal | GC, scheduled jobs, background threads, logging |
| Vì sao request 503 xuất hiện khi tăng tải? | CPU quota, backlog, FD headroom | Connector saturation, Executor queue, proxy upstream errors |
| Vì sao WebSocket bị ngắt bất thường? | Established sockets, FD trend, TCP resets | WS active sessions, heartbeat, proxy idle timeout |

**Không đối chiếu biểu đồ khác thời điểm/nhãn.** Một process CPU metric trên node A không thể giải thích trực tiếp request đến node B, và cgroup metrics cũ từ Pod đã terminate không nên gộp như container đang chạy.

### MBeans của Tomcat và JVM

Tomcat thường cung cấp MBeans cho **ThreadPool**, **GlobalRequestProcessor**, Connector hoặc các thành phần Catalina; JVM có các MXBeans cho Memory, Threads và Garbage Collection. Nên liên hệ:

- **CurrentThreadsBusy** với thời gian chờ request và CPU.
- **ConnectionCount** hoặc connection metrics mà Connector đang xuất với số socket thực tế theo port.
- **RequestCount/ErrorCount/ProcessingTime** với access logs và p95/p99 latency của ứng dụng.
- **HeapMemoryUsage và GarbageCollector counters** với RSS, memory.current và CPU.

Tên MBean, object name và thuộc tính thực tế thay đổi giữa HTTP/1.1, NIO, HTTP/2, Executor dùng chung và nhánh Tomcat. Không đoán duy nhất một MBean name cho mọi instance; kiểm tra JMX trong môi trường đang dùng.

**Bảo vệ JMX remote:** đây là management interface nhạy cảm. Ưu tiên exporter/agent có quyền tối thiểu, TLS/auth và giới hạn mạng nếu cần JMX từ xa; không public cổng JMX chỉ để xây dashboard.

## 15. Thu thập bằng Prometheus, exporters và cgroup metrics

Một kiến trúc giám sát điển hình:

~~~text
Linux node
  -> node_exporter         : CPU/host memory/network/filefd
Container / Kubernetes
  -> cAdvisor / kubelet    : CPU usage, throttling, memory, container identity
Tomcat JVM
  -> JVM metrics exporter  : heap/GC/process/thread metrics
Tomcat Connector
  -> JMX exporter / agent  : thread pool, request/connection counters
Application
  -> business metrics      : request latency, errors, queue, subscriptions
                    |
                    v
             Prometheus/OTel collector
                    |
                    v
             Dashboards + alerts
~~~

Đây là mô hình tham khảo, không bắt buộc dùng cả node_exporter, cAdvisor, JMX exporter và một agent khác nếu chúng tạo ra metric trùng. Tên metric chính xác phụ thuộc exporter, phiên bản và cấu hình, cần kiểm tra trực tiếp bằng metric discovery.

### Một số metric Prometheus thường gặp

| Metric tham khảo | Đơn vị/loại | Phạm vi |
|---|---|---|
| node_cpu_seconds_total | Counter CPU seconds theo mode/core | Host/node |
| node_memory_MemAvailable_bytes | Gauge bytes | Host/node |
| process_cpu_seconds_total | Counter CPU seconds | Một process được instrument |
| process_resident_memory_bytes | Gauge bytes | Một process được instrument |
| process_open_fds | Gauge số lượng descriptor | Process, khi exporter cung cấp |
| process_max_fds | Gauge giới hạn descriptor | Process, khi exporter cung cấp |
| container_cpu_usage_seconds_total | Counter CPU seconds | Container theo metrics pipeline |
| container_cpu_cfs_throttled_periods_total | Counter số period bị throttle | Container/cgroup; có thể vắng/đổi tên |
| container_cpu_cfs_periods_total | Counter số period | Container/cgroup; có thể vắng/đổi tên |
| container_memory_working_set_bytes | Gauge bytes | Container; **khác** Java heap và không phải RSS thuần |

Các metric dạng process_* không luôn được xuất bởi mọi JVM exporter; có thể cần exporter cấp process. Các metric container_* có thể khác nhau theo cgroup v1/v2, kubelet, cAdvisor và phiên bản monitoring stack. **Không coi bảng này là schema đảm bảo**.

### Ví dụ PromQL có giải thích đơn vị

~~~promql
# CPU tiêu thụ của process theo đơn vị CPU core trung bình
rate(process_cpu_seconds_total{job="tomcat"}[5m])
~~~

Nếu giá trị là 1.5, process đang dùng trung bình khoảng **1,5 CPU cores** trong khoảng, không phải 1,5% host CPU. Để chia cho quota/capacity, cần dùng mẫu số đúng theo container và phân biệt requested CPU với CPU limit.

~~~promql
# Phần trăm giới hạn FD mà process đang sử dụng.
100 * process_open_fds{job="tomcat"}
  / process_max_fds{job="tomcat"}
~~~

Mẫu số phải lớn hơn 0 và hai metric phải có nhãn matching cho đúng process/instance. Với Kubernetes exporter thay đổi PID sau restart, dùng các nhãn nhận dạng process phù hợp và cảnh giác khi metric đã stale.

~~~promql
# Host CPU non-idle time theo quy ước (bao gồm các mode không idle).
100 * (1 - avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
))
~~~

Đây là **non-idle ratio** của host, không riêng Tomcat và không tách riêng iowait/steal. Khi điều tra, vẽ từng CPU mode thay vì kết luận toàn bộ non-idle là CPU thực thi tính toán.

~~~promql
# Ví dụ tỷ lệ chu kỳ CFS bị throttled khi pipeline có hai counter.
rate(container_cpu_cfs_throttled_periods_total{container="tomcat"}[5m])
/
rate(container_cpu_cfs_periods_total{container="tomcat"}[5m])
~~~

Giá trị này là **phần chu kỳ bị throttled**, không phải phần trăm tổng thời gian wall-clock bị trì hoãn. Cần loại bỏ các chuỗi có mẫu số bằng 0, gắn nhãn namespace/pod phù hợp và kiểm tra thời gian tăng ở các metrics khác trước khi alert. Hãy tránh aggregate tất cả Pod/containers không cùng policy thành một tỷ lệ không giải thích được.

### Tránh biểu đồ đúng nhưng kết luận sai

- **Host memory available** không phải memory headroom còn lại của một Pod bị limit 1 GiB.
- **process_resident_memory_bytes** không phải Java heap used.
- **process_open_fds** không phải số TCP connections của Tomcat.
- **container_memory_working_set_bytes** không phải tất cả RAM không reclaimable và không phải heap.
- **node network sockets** có thể gồm nhiều process, proxy và container.
- **ConnectionCount của Tomcat** có thể khác số ESTABLISHED trên OS do handshake/keep-alive/HTTP2/protocol/namespace.

Ưu tiên một dashboard có các nhóm rõ ràng: **USER IMPACT**, **TOMCAT**, **PROCESS**, **CONTAINER**, **HOST**, thay vì vẽ toàn bộ lên một biểu đồ có trục % không rõ mẫu số.

## 16. Thiết kế cảnh báo từ tác động người dùng đến tài nguyên

Một cảnh báo tốt phải trả lời: **Điều gì đang xấu đi? Ở node/process nào? Có ảnh hưởng người dùng? Người trực ca phải làm gì tiếp theo?**

Không nên tạo hàng trăm cảnh báo chỉ vì mỗi OS metric có thể đặt ngưỡng. Những ngưỡng dưới đây là **gợi ý bắt đầu**, cần hiệu chỉnh từ baseline, tải cao điểm, SLO và ngân sách tài nguyên thật.

| Nhóm | Điều kiện gợi ý | Bằng chứng cần ghép | Hành động đầu tiên |
|---|---|---|---|
| CPU saturation | Process gần CPU quota nhiều phút, hoặc host CPU non-idle cao kéo dài | p95 latency, queue, busy threads, throttling | Xác định host hay cgroup đang chạm trần |
| CPU throttling | Throttled periods/time tăng mạnh so baseline | CPU usage, quota, JVM GC, request latency | Đánh giá CPU demand và scheduling |
| Host RAM pressure | MemAvailable thấp kéo dài kèm reclaim/PSI hoặc swap activity | RSS các process, OOM logs, kernel events | Xác định process nào gây áp lực |
| Container memory pressure | memory.current tiến sát memory.max cùng memory.events tăng | Tomcat RSS/heap/native, pod restarts | Phân loại heap vs native vs page cache |
| FD near limit | Open FD chiếm tỷ lệ cao của soft limit trong một khoảng, xu hướng tiếp tục tăng | FD type, sockets, active connections | Phân loại FD và kiểm tra headroom |
| CLOSE_WAIT leak suspicion | CLOSE_WAIT thuộc Tomcat tăng kéo dài khi tải ổn định/giảm | FD count, outbound remote ports, connection pool | Tìm code path không close |
| Accept backlog pressure | ListenOverflows/ListenDrops tăng cùng connection errors | Recv-Q, acceptCount/maxConnections, CPU/GC | Kiểm tra Connector và traffic surge |
| Network retrans/reset | Retransmits/reset tăng vượt baseline | Proxy upstream errors, latency, network devices | Khoanh vùng tuyến mạng/peer |
| Missing metrics | Một instance không còn xuất metrics dù app còn chạy | Scrape status, health, rollout events | Phân biệt exporter outage và process outage |

### Vì sao phải dùng nhiều tín hiệu?

Giả sử FD utilization chạm 80% nhưng số user online tăng theo dự kiến, latency tốt và FD giảm về bình thường sau giờ cao điểm: đây có thể là cảnh báo **capacity planning**, không phải incident khẩn cấp. Nhưng FD utilisation tăng từ 50% lên 95% trong 10 phút trong khi throughput không đổi và CLOSE_WAIT tăng liên tục là tình huống đáng điều tra ngay.

Tương tự, CPU non-idle 90% trong một job batch theo lịch có thể chấp nhận được, trong khi 35% CPU host nhưng container Tomcat bị quota throttle và p99 latency tăng gấp ba cần ưu tiên xử lý.

### Rate và duration quan trọng hơn một snapshot

Đối với counters, dùng delta/rate. Đối với gauges, dùng window và trend. Tránh cảnh báo dựa trên một mẫu lẻ do spike ngắn, restart hoặc scrape jitter. Với sự kiện thật sự nghiêm trọng như OOMKilled hay app unavailable, có thể cảnh báo ngay kết hợp với kiểm tra xác thực tình trạng.

Một alert nên chứa **service, namespace/pod hoặc host, dashboard link, thời gian bắt đầu, metric bị tác động và runbook link**, không chứa raw credentials hoặc query log nhạy cảm.

### Đừng ép mọi metric thành %

- CPU process rate: **CPU cores** tiêu thụ.
- CPU quota usage: tỷ lệ CPU cores được cấp.
- CPU throttling: tỷ lệ period hoặc thời gian bị trì hoãn (hai khái niệm khác nhau).
- Memory: bytes hoặc GiB, và tỷ lệ so limit đúng cấp.
- FD: open descriptors và phần trăm soft limit.
- Sockets: số connection theo trạng thái và rate network errors.
- HTTP: requests/s, error ratio, latency quantiles.

Trục biểu đồ không có đơn vị dễ dẫn đến báo động giả hoặc bỏ sót lỗi.

## 17. Tình huống A: p99 tăng nhưng CPU node chỉ 25%

**Bối cảnh:** Một Tomcat Pod phục vụ API tra cứu. p99 latency từ 150 ms lên 1,4 s khi traffic tăng. Dashboard của Kubernetes node báo CPU utilization ~25%, nhưng application vẫn chậm.

**Dấu vết:**

~~~text
Node CPU non-idle           ~25%
Tomcat container CPU limit  0.5 core
Tomcat process CPU rate     ~0.48 core
CFS nr_throttled            tăng rõ theo tải
Tomcat request p99          1.4 seconds
~~~

**Diễn giải:** CPU node còn dư không có nghĩa container được phép dùng hết phần dư. Một container có quota 0,5 core có thể bị giới hạn đúng lúc workload cần nhiều CPU hơn. Đây là **giả thuyết mạnh** nếu throttling và latency tăng cùng nhau.

**Quy trình xử lý:**

1. Xác nhận process, Pod và cgroup label của metrics cùng một instance.
2. Đọc CPU limit/requests và cpu.max/cpu.stat hoặc exporter tương đương.
3. So sánh process CPU rate với quota, throttled periods/time và p99 theo cùng khung 5–15 phút.
4. Xem GC, JSON parsing, thread CPU và các job nền để loại trừ CPU work không cần thiết.
5. Thử điều chỉnh quota hoặc tối ưu CPU hotspots trong staging/canary, kiểm tra latency và chi phí.
6. Nếu workload cần scale ngang, kiểm tra số Pod, traffic distribution và headroom của node.

**Không** tăng maxThreads như bước đầu khi CPU quota đang là giới hạn chính; thêm threads có thể tăng contention. Cũng không hạ timeout HTTP để che việc p99 tăng.

## 18. Tình huống B: container OOMKilled nhưng Java heap chưa đầy

**Bối cảnh:** Tomcat giới hạn memory 2 GiB, heap max khoảng 1,2 GiB. Trước khi container restart, heap used dao động quanh 700–900 MiB, nhưng runtime ghi OOMKilled.

**Số liệu giả định:**

~~~text
Container memory.max         2 GiB
Container memory.current     gần 2 GiB
JVM heap used                850 MiB
Process RSS                  1.8 GiB
Java threads                 700
Memory events: oom_kill      +1
~~~

**Diễn giải:** Heap chưa đầy không loại trừ cgroup OOM. Có thể có direct/native buffers, metaspace, JIT, thread stacks, file cache trong cgroup hoặc process khác chung cgroup. RSS còn thấp hơn memory.current vì kernel accounting của cgroup có thể gồm nhiều loại memory khác.

**Quy trình xử lý:**

1. Xác nhận đó là kernel/cgroup OOM kill, không chỉ Java OutOfMemoryError.
2. Lấy timestamp restart, memory.current/max/events, RSS và heap/GC trước sự cố nếu telemetry còn lưu.
3. Kiểm tra thread count, direct buffer pools, NMT (nếu đã bật) và công việc upload/streaming.
4. Xem có sidecar hoặc process khác dùng chung memory cgroup không.
5. Đối chiếu tài nguyên thay đổi gần đây: maxThreads, connection count, upload size, application version.
6. Thử giảm native pressure/queue hoặc tăng memory headroom có căn cứ trong staging.
7. Kiểm tra sau rollout bằng RSS, cgroup events, p95 latency và GC—not chỉ heap graph.

Đừng tự kết luận có “memory leak JVM” từ một lần OOMKilled. Nếu RSS tăng đều khi heap ổn định, hãy kiểm tra native memory và số connection/threads theo thời gian. Heap dump có thể chứa dữ liệu nhạy cảm và tạo tải; chỉ thu thập theo quy trình đã được phê duyệt.

## 19. Tình huống C: Tomcat báo Too many open files

**Bối cảnh:** Đang giờ cao điểm, các request mới nhận 503 hoặc lỗi kết nối. Trong log của ứng dụng/Connector xuất hiện thông báo kiểu **Too many open files**. FD count của JVM tăng dần suốt hai giờ.

**Quan sát minh họa:**

~~~text
Tomcat process soft FD limit     8192
Open FDs                        8000+
Active user requests            gần như không đổi
Outbound sockets CLOSE_WAIT     tăng qua nhiều kỳ lấy mẫu
Listener port                   vẫn LISTEN nhưng lỗi accept xuất hiện
~~~

**Diễn giải:** Có thể application hoặc thư viện HTTP client chưa đóng connection sau khi remote peer đóng. Nhưng còn cần phân loại descriptor, vì log files/temporary files cũng có thể gây FD exhaustion.

**Quy trình xử lý:**

1. Đọc /proc/PID/limits và đếm /proc/PID/fd của đúng Tomcat instance.
2. Dùng ss/lsof trong phạm vi được phép để phân loại socket/file/pipe và remote endpoints.
3. So sánh FD count, CLOSE_WAIT, HTTP throughput, active connections và các lần deploy.
4. Tìm code path mở connection/stream, exception path, pool timeout/cleanup.
5. Khi cần biện pháp giảm tác động, cân nhắc giảm concurrency, loại bỏ node bị lỗi khỏi cân bằng tải hoặc restart có kiểm soát sau khi thu thập bằng chứng.
6. Sửa resource lifecycle, dùng try-with-resources và pool/client timeout đúng cách; test regression.
7. Chỉ tăng LimitNOFILE khi đã kiểm tra capacity và thấy limit thật sự thiếu, không dùng nó thay cho việc sửa leak.

**Chú ý:** TCP TIME_WAIT toàn host cao không chứng minh descriptor của Tomcat bị leak. Phải xác định ownership và trạng thái socket thật.

## 20. Tình huống D: tăng request bất ngờ gây connection timeout

**Bối cảnh:** Trong một đợt traffic surge, client báo connection timeout, trong khi request đi vào Tomcat thành công vẫn có latency không quá cao. Access log của Tomcat thiếu một số request mà proxy đã nhận.

**Giả thuyết:** Connections đang bị rơi ở đường network/accept queue trước khi Tomcat xử lý được HTTP request. Cần phân biệt vấn đề ở proxy, kernel backlog, FD limit, maxConnections và GC.

**Quy trình xử lý:**

1. Tìm proxy upstream connect errors/timeouts, retries, connection pools và rate limit.
2. Quan sát listener Recv-Q/Send-Q, ListenOverflows/ListenDrops hoặc những TCP counters liên quan.
3. Xem Tomcat active connections, busy threads, process CPU, cgroup throttling và GC pause.
4. Kiểm tra maxConnections, acceptCount, thread Executor, keep-alive và OS backlog phù hợp.
5. Nếu request không tới Tomcat, đừng chỉ dựa vào Servlet access log để xác định nguyên nhân.
6. Thử cùng một traffic pattern trong môi trường được phép, thay một biến mỗi lần.
7. Duy trì biện pháp bảo vệ overload: admission/rate control, health checks và upstream timeout phù hợp.

Không bật mọi giới hạn lên giá trị vô hạn. Tăng backlog giúp hấp thụ burst ngắn ở một số tình huống nhưng **không tạo thêm CPU, RAM hoặc khả năng xử lý request bền vững**.

## 21. Tình huống E: nhiều TIME_WAIT sau khi gọi downstream

**Bối cảnh:** Mỗi request HTTP đến Tomcat tạo một HTTP client mới để gọi một service thanh toán, rồi đóng ngay. Khi traffic tăng, số TIME_WAIT và lỗi kết nối outbound tăng; proxy inbound và Tomcat Connector vẫn có vẻ khỏe.

**Giả thuyết:** Connection churn phía **Tomcat → downstream** làm tăng TCP setup/teardown và có thể gây áp lực ephemeral port/NAT/conntrack.

**Quy trình xử lý:**

1. Dùng ss hoặc metrics để xác định local/remote port và destination tạo nhiều short-lived connections.
2. Xác minh số connection mới/s, TIME_WAIT trend, errors, throughput và port range của node/namespace.
3. Kiểm tra HTTP client pool, keep-alive policy, DNS/TLS reuse, timeout và connection lifecycle.
4. Tối ưu tái sử dụng connection và giới hạn concurrency theo downstream capacity.
5. Nếu traffic đi qua NAT/gateway, đối chiếu conntrack/NAT limits và metrics phía mạng.
6. Kiểm tra retry/circuit breaker; retry không giới hạn có thể tự khuếch đại connection churn.

Không chỉnh tcp_tw_reuse, tcp_fin_timeout hoặc các sysctl TCP từ một bài viết cũ mà không hiểu kernel version và ảnh hưởng hệ thống. Ưu tiên sửa thiết kế connection pool trước.

## 22. Runbook: chẩn đoán Tomcat chậm hoặc mất kết nối trong 15 phút đầu

Trong một incident production, hành động đầu tiên là **thu thập bằng chứng và giảm ảnh hưởng có kiểm soát**, không thay đổi một loạt JVM/OS/Connector limits.

### A. Khoanh vùng ảnh hưởng người dùng

Ghi:

- Mốc thời gian UTC bắt đầu lỗi; route/method, Host, môi trường và vùng mạng bị ảnh hưởng.
- Tỷ lệ 4xx/5xx và p95/p99 latency; throughput, request ID có thể tái hiện.
- Node/Pod/instance đang nhận traffic; các thay đổi deploy/config gần thời điểm lỗi.
- Status ở proxy, upstream connect errors, Tomcat access logs và application errors.

### B. Lấy snapshot tài nguyên của đúng PID

Các lệnh Linux dưới đây **chỉ đọc**, là gợi ý khi được cấp quyền truy cập host/container đúng instance:

~~~bash
# Thay 12345 bằng PID đã xác định từ service inventory.
ps -p 12345 -o pid,ppid,stat,nlwp,%cpu,%mem,rss,vsz,etime

# Đo host CPU/memory trong các khoảng thời gian ngắn.
vmstat 1 5
free -h

# FD và soft/hard limit của chính Tomcat.
ls -U /proc/12345/fd | wc -l
grep 'Max open files' /proc/12345/limits

# Socket summary và listener queue của port 8080.
ss -s
ss -ltn '( sport = :8080 )'

# Trong cgroup v2 phù hợp:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

Đường /sys/fs/cgroup trong container có thể trỏ đến cgroup đã namespace hóa; trên host cần tìm **đúng cgroup của PID**, không đọc root cgroup rồi suy ra quota của Pod. Các file không tồn tại trên cgroup v1 hoặc hệ điều hành khác; khi đó dùng phương pháp tương ứng thay vì báo quota bằng 0.

Không chạy đồng loạt các lệnh nặng như heap dump, tracing toàn bộ network packets hoặc lsof khổng lồ trên mọi node lúc cao điểm. Một số dữ liệu có thể chứa thông tin nhạy cảm. Tách **snapshot nhẹ để khoanh vùng** khỏi **phân tích chuyên sâu cần phê duyệt**.

### C. Đối chiếu ba biểu đồ trong cùng cửa sổ

1. **User impact:** p95/p99 HTTP latency, errors, connection failures.
2. **Tomcat runtime:** busy/current threads, requests, connections, heap/GC, process CPU.
3. **OS/container:** CPU throttle, RSS/memory limit, FD/open limit, TCP states/backlog.

Nếu latency tăng trước CPU, có thể tài nguyên downstream bị lỗi; nếu FD và CLOSE_WAIT tăng trước 503, nghi ngờ leak; nếu memory.current gần max trước OOMKilled, kiểm tra memory pressure; nếu process CPU chạm quota cùng throttling, tìm CPU demand.

### D. Quyết định giảm tác động

Tùy root cause và quy trình change management:

- Giảm traffic/admission hoặc rate limit theo route gặp quá tải.
- Loại một instance bất thường khỏi load balancer và drain connections nếu còn instance khỏe.
- Rollback phiên bản ứng dụng gây leak/spike khi có bằng chứng.
- Tăng quota/replicas có căn cứ nếu workload vượt công suất đã cấp.
- Restart instance **sau khi thu thập đủ chứng cứ cần thiết**, có kế hoạch tránh mất session/kết nối.

Không thực hiện hotfix “tăng mọi limit” mà chưa hiểu memory/FD/CPU headroom; việc nới một giới hạn có thể gây sự cố nặng hơn ở tài nguyên khác.

## 23. Tính ngân sách tài nguyên và kiểm thử tải

Một bài capacity planning cần đi từ **tải dự kiến** đến **ngân sách host/container/Connector**, không dựa trên một lần top hoặc ss.

### Ví dụ ước lượng FD cho kết nối dài hạn

Giả sử một node Tomcat dự kiến phục vụ:

- 5.000 WebSocket connections đang mở.
- 800 HTTP keep-alive connections.
- 200 socket outbound qua các connection pools.
- Vài trăm descriptors cho logs, JAR/files, epoll, pipes, monitoring và công việc tạm.

Số FD tối thiểu theo lý thuyết đã **lớn hơn 6.000**, và có thể cao hơn theo implementation/tải đồng thời. Nếu soft limit chỉ 8.192, mức headroom cho spike và đổi vai trò node tương đối hẹp. Cần kiểm thử với concurrency thật và quan sát open FD, socket states, RSS và GC.

Đây chỉ là phương pháp **ước lượng**: không nên cộng một cách chính xác 1 socket = 1 FD trong mọi trạng thái/kernel (ví dụ TIME_WAIT có thể không còn FD của process), và không phải mọi HTTP/2/WebSocket use case có cùng mapping request/connection.

### Memory budget cho connection

Một connection không có “RAM cố định” áp dụng mọi phiên bản Tomcat/JVM. Bộ nhớ tùy TLS, NIO buffers, extension, message queue, object state, authentication/session và client traffic.

Một phép thử có kiểm soát:

1. Đo RSS/cgroup memory.current ở baseline khi có ít connection.
2. Tăng số connection theo các mức 500 → 1.000 → 2.000 trong staging được phép.
3. Giữ message size/heartbeat pattern gần workload thật.
4. Theo dõi delta RSS, heap, native/direct memory, FD, CPU, GC, queue và latency.
5. Đo sau disconnect để xem memory/FD có trở về baseline trong thời gian hợp lý không.
6. Dùng slope giữa những mức để ước lượng capacity và giữ thêm headroom cho upload, GC, thread spikes và failover.

Không extrapolate tuyến tính mãi từ 100 sockets lên 100.000 sockets vì cache, buffers, load balancing, kernel limits và garbage collector có thể có **ngưỡng phi tuyến**.

### Xây bộ test có thể lặp

| Phép thử | Thay đổi | Chỉ số cần quan sát |
|---|---|---|
| HTTP burst | Tăng requests/s trong cửa sổ ngắn | CPU, throttling, backlog, 503, p99 |
| CPU-bound operation | Gửi payload hợp lệ nhưng cần tính toán | Thread CPU, core usage, GC, latency |
| Memory-intensive request | Dùng fixture hợp lệ lớn hơn bình thường | Heap, RSS, cgroup memory, GC, temp disk |
| WebSocket idle connections | Tăng số connection nhưng ít message | FD count, socket ESTABLISHED, native memory |
| Slow clients | Gửi/nhận chậm trong staging | Socket lifetime, queues, send timeout, FD |
| Downstream failure | Giả lập timeout database/API | Busy threads, outbound connections, CLOSE_WAIT |
| Rolling restart | Drain/redeploy một node | Connection loss, reconnect, FD release, metrics identity |

Chỉ thực hiện phép thử tải trong môi trường được ủy quyền, có giới hạn và phương án dừng. Không coi stress test production không có kế hoạch là một bước chẩn đoán mặc định.

## 24. Lưu ý hệ điều hành và nền tảng khác Linux

Các ví dụ /proc, ss và cgroup là **công cụ Linux**, không phải cú pháp áp dụng chung cho Windows.

Trên Windows, người vận hành có thể dùng Task Manager, Resource Monitor, Performance Monitor (PerfMon), PowerShell và JVM/JMX metrics. Khái niệm gần với FD count là **process handle count**, nhưng Windows handles không có semantics hoàn toàn giống Linux file descriptors. Working Set/Private Bytes cũng không đồng nhất tuyệt đối với Linux RSS. Trạng thái TCP, connection count và memory pressure có thể quan sát qua OS counters và công cụ phù hợp.

Trên VM, cần tính đến **CPU steal** hoặc contention của hypervisor. Trong Kubernetes, cần xác nhận node host, container identity và cgroup version; một máy có nhiều Pods có thể chạm host-level limits trước khi mỗi Pod đạt trần riêng.

Điểm bất biến trên mọi nền tảng: luôn chỉ rõ **phạm vi, đơn vị, nguồn dữ liệu, tần suất mẫu và ngân sách tài nguyên** khi đặt biểu đồ hoặc cảnh báo.

## 25. Checklist giám sát CPU, RAM, FD và socket của Tomcat

1. Xác định PID, CATALINA_BASE, node, namespace/pod/container và bản Tomcat đang chạy.
2. Có dashboard user impact với HTTP latency p95/p99, error ratio, throughput.
3. Theo dõi host CPU theo từng mode, không chỉ tổng phần trăm.
4. Theo dõi process CPU seconds/rate và đối chiếu quota CPU container.
5. Giám sát cgroup throttling và so với thời điểm p99 tăng.
6. Theo dõi MemAvailable host và cgroup memory.current/max/events của workload.
7. Phân biệt RSS, VSZ, JVM heap used/committed/max, metaspace, direct/native memory.
8. Theo dõi GC pause, allocation, thread counts và memory pressure PSI nếu được hỗ trợ.
9. Đo open FDs của đúng Tomcat process và soft/hard limit, không dùng FDSize làm FD count.
10. Theo dõi FD growth rate, loại descriptor và headroom vào giờ cao điểm.
11. Theo dõi TCP states theo namespace/PID và port inbound/outbound phù hợp.
12. Không nhầm TIME_WAIT toàn host với socket FD leak của Tomcat.
13. Quan sát LISTEN backlog/ListenDrops và upstream connection errors.
14. So sánh maxConnections, acceptCount, Executor/maxThreads với dấu hiệu OS saturation.
15. Kiểm tra outbound connection pools, port churn, NAT/conntrack khi lỗi kết nối downstream.
16. Giữ các metric JVM, Tomcat Connector, container và host có cùng nhãn instance/time.
17. Đặt alert kết hợp ảnh hưởng người dùng, trend và tài nguyên, tránh báo giả từ một snapshot.
18. Xử lý counter reset, PID/container restart và metric mất khi rollout.
19. Thu thập thông tin nhạy cảm tối thiểu; không xuất heap dumps, paths, token hoặc process args vào dashboard công khai.
20. Kiểm chứng bằng load test có kiểm soát, đo cả recovery sau khi traffic giảm.
21. Có runbook để khoanh vùng CPU, RAM, FD, socket trước khi thay đổi limits.
22. Sau mỗi thay đổi cấu hình/JDK/Tomcat/OS, xác nhận baseline và tính đúng đắn của exporter.

## 26. Tài liệu tham khảo

- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Executor Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Linux kernel documentation — Control Group v2: https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html
- Linux proc filesystem manual: https://man7.org/linux/man-pages/man5/proc.5.html
- Linux proc_pid_limits manual: https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html
- Linux ss manual: https://man7.org/linux/man-pages/man8/ss.8.html
- Java Native Memory Tracking documentation (tra đúng JDK): https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html
- Prometheus Node Exporter: https://github.com/prometheus/node_exporter
- Prometheus PromQL functions (rate): https://prometheus.io/docs/prometheus/latest/querying/functions/

Tài liệu tham khảo là điểm bắt đầu để đối chiếu **phiên bản thật** của Tomcat, JDK, Linux kernel và monitoring exporters trong môi trường. Cgroup v1 và v2 có đường file khác nhau; các nhánh Tomcat, Connector protocol và JVM khác nhau có thể thay đổi tên MBean/counter và hành vi capacity. Không triển khai sysctl, ulimit, -Xmx hay Connector settings chỉ dựa trên một con số ví dụ mà chưa đo tác động.

## Kết luận

Giám sát Tomcat production phải quan sát **CPU, RAM, file descriptor và socket** trong bối cảnh của **host, cgroup/container, process JVM và Tomcat Connector**. CPU usage cao có thể do code hoặc GC, nhưng CPU node thấp vẫn không loại trừ throttling của container. Heap còn trống không loại trừ RSS/native pressure hay cgroup OOM. Số FD cao không mặc nhiên là leak, và nhiều TIME_WAIT không mặc nhiên bằng số socket FD Tomcat còn mở. Một kết luận đáng tin luôn dựa trên **trends theo thời gian, đúng mẫu số/đơn vị, metrics nhiều tầng và ảnh hưởng thực lên HTTP latency, lỗi kết nối, session và tài nguyên**.

Khi xác định được nguyên nhân, hãy sửa đúng lớp: tối ưu code/GC hoặc quota cho CPU, quản lý heap/native/threads và memory limit cho RAM, đóng resource và đặt FD headroom cho descriptor, điều chỉnh connection lifecycle, backpressure và network policies cho socket. Mục tiêu cuối cùng không phải chỉ có dashboard đẹp mà là **phát hiện sớm, chẩn đoán chính xác và khôi phục dịch vụ mà không tạo thêm rủi ro production**.
