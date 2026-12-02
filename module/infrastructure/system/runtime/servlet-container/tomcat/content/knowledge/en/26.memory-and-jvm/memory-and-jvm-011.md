# Cạn file descriptor, socket và bộ nhớ native

Một Apache Tomcat có thể vẫn còn Java heap trống nhưng ngừng chấp nhận request mới, báo **Too many open files**, không kết nối được database, hoặc bị hệ điều hành kết thúc mà không ghi được Java stack trace. Các triệu chứng này thường liên quan đến những tài nguyên **bên ngoài Java heap**: file descriptor (FD), TCP socket, native/direct memory, thread stack và giới hạn bộ nhớ của container. Tăng -Xmx hoặc maxThreads một cách máy móc không giải quyết được, thậm chí có thể làm sự cố nặng hơn.

Bài thuộc chương **Bộ nhớ và JVM** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, với bối cảnh Tomcat là servlet container chạy ứng dụng web Java có Connector, triển khai WAR, JNDI, TLS, session, logging và workload production. Trọng tâm là **nhận diện đúng tài nguyên đã cạn, điều tra theo lớp OS → JVM → Tomcat → ứng dụng, giảm tác động an toàn và sửa nguyên nhân gốc**.

Phần thực hành dùng Linux/HotSpot hoặc OpenJDK làm ví dụ. Đường dẫn procfs, thuộc tính JVM, cgroup và số liệu chính xác tùy phiên bản, hệ điều hành, JDK vendor, Tomcat Connector và cách chạy như systemd/Docker/Kubernetes. Tất cả ví dụ cấu hình phải kiểm chứng trên môi trường thực; không dùng các ngưỡng minh họa như một tiêu chuẩn production mặc định.

## 1. Ba nhóm tài nguyên liên quan nhưng không đồng nhất

| Tài nguyên | Đơn vị đo | Ai cấp phát/quản lý? | Dấu hiệu cạn điển hình |
|---|---|---|---|
| File descriptor | Số FD mở của process | Linux kernel, process và thư viện | Too many open files, không mở được file hoặc accept socket |
| TCP/Unix socket | Connection/socket theo trạng thái, cổng, queue | Kernel TCP/IP stack và ứng dụng | Connection refused/timeout/reset, CLOSE_WAIT tăng, không kết nối outbound |
| Native memory | Byte resident/committed/reserved tùy counter | JVM, native libraries, kernel, cgroup | OOME native/direct/thread, RSS tăng, cgroup OOMKilled |

Ba nhóm có giao điểm: một socket đang mở thường dùng **một FD** trong tiến trình sở hữu; mỗi socket có chi phí bộ nhớ tại JVM và kernel; mỗi thread cần stack và cấu trúc native; mỗi buffer/file mapping có thể tăng RSS hoặc cgroup memory. Nhưng:

- **Mỗi FD không nhất thiết là socket.** File log, pipe, eventfd, epoll và file stream cũng dùng FD.
- **Mỗi socket trong TIME_WAIT không nhất thiết còn FD của Tomcat.** Kernel có thể giữ trạng thái TCP sau khi ứng dụng đã đóng descriptor.
- **Java heap không phản ánh toàn bộ native memory.** Metaspace, code cache, thread stacks, direct buffers và malloc của thư viện có thể làm RSS tăng.
- **Native memory cao không đồng nghĩa FD leak.** Một workload có thể giữ số FD ổn định nhưng tích lũy direct buffers hoặc thread stacks.
- **FD/socket còn dư không loại trừ network exhaustion.** NAT/conntrack, ephemeral port, backlog hoặc upstream service có thể là nút thắt.

### Ví dụ sự cố kết hợp

Một API upload mở FileInputStream nhưng quên đóng trong nhánh exception. FD tăng theo request; log handler bắt đầu báo không mở được file; Tomcat không accept thêm socket; client thấy 502 từ proxy. Đồng thời heap usage vẫn bình thường, khiến dashboard chỉ theo heap cho cảm giác hệ thống khỏe. Trong một sự cố khác, số FD không đổi nhưng hàng nghìn connection được giữ với buffer quá lớn khiến container bị OOMKilled.

**Bước đầu tiên luôn là định danh tài nguyên thực sự hết**, không lựa chọn JVM option từ tên lỗi HTTP cuối cùng.

## 2. Tài nguyên được tiêu thụ ở những lớp nào?

~~~mermaid
flowchart TD
    C["Clients / load balancer"] --> N["Kernel network stack: listen backlog, TCP state"]
    N --> K["Socket FDs trong Tomcat process"]
    K --> CO["Tomcat Connector: connections, buffers, worker threads"]
    CO --> S["Servlet / WebSocket / filters"]
    S --> O["Outbound HTTP / DB / cache / broker clients"]
    S --> F["File stream / multipart temp / log / resource"]
    O --> K
    F --> D["FD table và filesystem"]
    CO --> M["Heap, direct/native buffers, thread stacks"]
    S --> M
    M --> G["RSS và cgroup memory limit"]
    N --> G
    K --> L["RLIMIT_NOFILE"]
~~~

Tomcat Connector có những giới hạn như **maxConnections**, **acceptCount** và **maxThreads/Executor**, nhưng chúng giới hạn **những phần khác nhau**:

| Giới hạn | Tác động chủ yếu | Không phải |
|---|---|---|
| maxConnections | Số connection Connector có thể quản lý theo phiên bản/protocol | Toàn bộ FD của JVM |
| acceptCount | Hàng đợi connection chờ được accept khi hệ thống bận theo ngữ nghĩa Connector/OS | Hàng đợi nghiệp vụ Servlet |
| maxThreads hoặc Executor | Số thread xử lý công việc theo cấu hình | Số TCP connections |
| connectionTimeout/keepAliveTimeout | Giới hạn thời gian theo giai đoạn connection/request | Deadline cho mọi giao dịch và socket outbound |
| RLIMIT_NOFILE | Trần số FD process được phép mở | Giới hạn riêng HTTP client connections |
| -Xmx | Giới hạn tối đa Java heap | Tổng giới hạn RAM của JVM/container |
| memory.max của cgroup | Trần memory charge trong cgroup tương ứng | Java heap max |

Trong HTTP/1.1 keep-alive, một connection nhàn rỗi thường không chiếm một worker thread liên tục; trong WebSocket, socket có thể tồn tại hàng giờ. HTTP/2 có multiplexing, nên **request count, stream count, connection count và FD count không đồng nhất**. Đối chiếu metrics thực tế thay vì quy đổi cố định một request thành một thread và một FD.

## 3. File descriptor là gì?

Trên Linux, một process tham chiếu tài nguyên đã mở bằng các số nguyên không âm như 0, 1, 2, 3... Trong đó 0/1/2 thường là stdin, stdout và stderr. Các FD khác có thể trỏ tới:

- Socket TCP inbound của Tomcat HTTP/HTTPS Connector.
- Socket outbound tới database, Redis, HTTP API, message broker.
- File log của JULI, Logback, Log4j2 hoặc application.
- File nội dung, temporary upload, thư viện/JAR hoặc file mmap.
- Pipe, eventfd, epoll và các cơ chế runtime/event loop khác.

Giới hạn **per-process** thường là RLIMIT_NOFILE, có *soft limit* hiện hành và *hard limit* cao nhất mà process có thể tự tăng soft trong phạm vi quyền. Linux còn có giới hạn file handles cấp hệ thống và áp lực tài nguyên kernel.

### Đọc FD của đúng Tomcat PID

~~~bash
# Thay 12345 bằng PID Tomcat đã xác minh.
ls -U /proc/12345/fd | wc -l
grep 'Max open files' /proc/12345/limits
grep -E 'FDSize|Threads|VmRSS|VmHWM' /proc/12345/status

# Giới hạn/tổng file handles cấp hệ thống, đọc theo kernel version.
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
~~~

**FDSize không phải số FD đang mở**: đây là kích thước bảng descriptor đã cấp. Đếm các entry trong /proc/PID/fd mới gần với số descriptor đang mở tại thời điểm lấy mẫu; nó có thể dao động trong lúc liệt kê. Kết quả ulimit -n trong shell của người vận hành cũng **không chứng minh** soft limit của Tomcat service đã chạy.

Ví dụ nếu process có 7.600 FD đang mở trên soft limit 8.192:

~~~text
7.600 / 8.192 x 100% = 92,77%
~~~

Đây là tín hiệu nguy cơ hết headroom, **chưa phải bằng chứng leak**. Một Tomcat phục vụ nhiều WebSocket sessions có thể hợp lệ giữ nhiều FD. Cần phân loại FD, quan sát số connection, traffic và tốc độ tăng/giảm sau khi tải hạ.

### Xem loại FD

~~~bash
# Output có thể lộ đường dẫn hoặc peer IP; xem tại môi trường có quyền.
ls -l /proc/12345/fd

# Nếu lsof được cài đặt:
lsof -nP -p 12345
~~~

Số dòng của lsof **không nhất thiết bằng số FD** vì công cụ có thể hiển thị memory mappings, cwd, root và các entry không phải numeric FD. Khi cần tỷ trọng socket/file/pipe, lọc đúng loại descriptor hoặc dùng exporter có phân loại rõ ràng.

## 4. Các lỗi khi cạn FD: EMFILE và ENFILE

Lỗi kinh điển:

~~~text
java.io.IOException: Too many open files
java.net.SocketException: Too many open files
~~~

Trên Linux, có hai lớp lỗi cần phân biệt:

- **EMFILE:** process đã đạt giới hạn số descriptor nó được phép mở.
- **ENFILE:** hệ thống đạt giới hạn open-file table/kernel file handles; nhiều process có thể cùng chịu ảnh hưởng.

Trong log Java, thông điệp không phải lúc nào cũng đủ để xác định errno cuối; dùng **/proc/PID/limits, open FD count và file-nr** cùng các process khác để điều tra.

Hệ quả có thể lan rộng:

1. Tomcat không accept được connection mới hoặc không tạo socket outbound.
2. JDBC pool không mở được connection mới tới database.
3. File log mới không mở được hoặc rotation thất bại.
4. Upload parser không tạo được temporary file.
5. Monitoring agent không truy cập được một số tài nguyên để phát metrics.
6. Proxy trả 502/503/504 vì không kết nối được backend, dù Java heap còn trống.

**Không phải HTTP 502 nào cũng do FD.** Proxy có thể gặp DNS/TLS/route/downstream timeout; cần bằng chứng từ Tomcat và hệ điều hành trước khi kết luận.

## 5. Socket TCP và các trạng thái quan trọng

Socket là endpoint giao tiếp; với TCP, connection có vòng đời và trạng thái do kernel quản lý.

| Trạng thái | Ý nghĩa | Khi nào đáng chú ý? |
|---|---|---|
| LISTEN | Server socket chờ kết nối đến | Port 8080/8443 có thực sự lắng nghe đúng interface? |
| SYN_RECV | Đang ở giai đoạn TCP handshake phía server | Tăng bất thường cùng ListenDrops/retransmits |
| ESTABLISHED | Đường TCP đã thiết lập | Bình thường với keep-alive, WebSocket và outbound pools |
| CLOSE_WAIT | Peer gửi FIN, phía local chưa đóng socket xong | Tăng kéo dài theo PID có thể chỉ ra cleanup chậm/leak |
| FIN_WAIT1/FIN_WAIT2 | Phía local đã bắt đầu đóng và chờ giai đoạn tiếp theo | Quan sát khi socket tồn lâu hơn kỳ vọng |
| TIME_WAIT | Kernel giữ trạng thái sau close theo quy tắc TCP | Có thể cao mà không có FD leak |
| LAST_ACK | Đang chờ ACK cuối trong close handshake | Tăng kéo dài cần xem peer/network |

~~~bash
ss -s
ss -ltn '( sport = :8080 )'
ss -tan '( sport = :8080 or dport = :8080 )'
ss -tan state close-wait
ss -tan state time-wait

# Thêm tiến trình khi có quyền; tránh chia sẻ peer IP nhạy cảm.
ss -tnp
~~~

**CLOSE_WAIT lâu** thường có nghĩa local application vẫn cần đóng socket, nhưng một snapshot CLOSE_WAIT duy nhất chưa chứng minh leak. **TIME_WAIT** là trạng thái do kernel duy trì khi kết nối đã đóng theo quy tắc TCP; không tính toàn bộ TIME_WAIT của host thành FD của JVM. Phân biệt socket trên đúng network namespace, PID, cổng local/remote và thời điểm.

### Nhìn từ Tomcat Connector

Nếu HTTP Connector quản lý nhiều keep-alive connections, số ESTABLISHED có thể lớn hơn số request đang chạy. Với WebSocket, một kết nối ESTABLISHED dài hạn là bình thường nếu vẫn có heartbeat và memory/FD budget. Nếu ESTABLISHED tăng nhưng số sessions không tăng, kiểm tra HTTP keep-alive, outbound sockets, idle timeouts, authentication handshakes và cách exporter đo.

## 6. Cạn ephemeral port, NAT/conntrack và connection churn

Tomcat còn là **TCP client** khi truy cập database, Redis, HTTP API hoặc broker. Một outbound connection thường được nhận diện bởi:

~~~text
(source IP, source port, destination IP, destination port)
~~~

Nếu ứng dụng mở/đóng quá nhiều TCP connections đến cùng đích, source ports trong một namespace/IP hoặc NAT mapping có thể trở thành giới hạn. TIME_WAIT và kết nối đang hoạt động ảnh hưởng khả năng tái sử dụng cổng theo quy tắc TCP/kernel.

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range

# Ví dụ xem kết nối tới PostgreSQL ở cổng 5432.
ss -tan '( dport = :5432 or sport = :5432 )'

# Kernel TCP counters; đối chiếu delta theo thời gian.
cat /proc/net/netstat
cat /proc/net/snmp
~~~

Số TIME_WAIT cao **không tự chứng minh** hết ephemeral ports. Cần xem local/remote 4-tuple, connection creation rate, dải cổng, NAT/conntrack capacity, lỗi connect thực và connection pool. Với hệ thống có proxy/Service Mesh/Kubernetes, conntrack hoặc NAT gateway có thể cạn trước cả FD của Tomcat.

Biện pháp thường hiệu quả hơn chỉnh sysctl TCP là **tái sử dụng HTTP/database connections**, đặt pool và concurrency hợp lý, tránh client tạo HttpClient mới mỗi request và dùng retry/backoff có giới hạn. Không chỉnh tcp_tw_reuse, tcp_fin_timeout hoặc ép tái sử dụng cổng theo hướng dẫn cũ khi chưa hiểu kernel version và tác động bảo mật/vận hành.

## 7. Bộ nhớ JVM nằm ở đâu ngoài Java heap?

JVM dùng nhiều vùng bộ nhớ khác nhau. **Heap used thấp không chứng minh tổng bộ nhớ tiến trình còn an toàn**.

| Vùng | Chức năng | Chỉ số/công cụ thường dùng |
|---|---|---|
| Java heap | Các Java objects do GC quản lý | MemoryMXBean, GC metrics, JFR, jcmd |
| Metaspace/class metadata | Metadata class/classloader và structures liên quan | JMX MemoryPool, NMT |
| Code cache/JIT | Mã máy đã biên dịch và metadata | JIT/code cache metrics, NMT |
| Java thread stacks và native thread data | Stack/cấu trúc hệ điều hành cho threads | Thread count, /proc, NMT |
| Direct/native buffers | ByteBuffer.allocateDirect, NIO/TLS và native libraries | BufferPoolMXBean, NMT, RSS |
| JNI và malloc ngoài JVM | Thư viện native hoặc framework có allocation riêng | Process RSS, smaps, native profilers |
| Memory-mapped files/libraries | mmap và file-backed pages | /proc/PID/smaps_rollup, pmap |
| Kernel socket memory | TCP buffers/state do kernel quản lý | Kernel/cgroup/network metrics |

### Ba đại lượng dễ bị nhầm

- **Reserved:** không gian địa chỉ hoặc vùng được đặt trước, chưa chắc đã dùng RAM.
- **Committed:** bộ nhớ đã được JVM/OS cam kết theo một hình thức nào đó; không nhất thiết toàn bộ đang resident.
- **Resident (RSS):** các physical pages của process hiện trong RAM; có thể gồm shared/file-backed pages.

Do đó:

~~~text
RSS != Java heap used
RSS != tổng NMT committed trong mọi trường hợp
VSZ/VIRT != RAM thực đã tiêu thụ
~~~

Không lấy một phép trừ như RSS - heap used rồi gọi toàn bộ phần dư là memory leak. Hãy phân nhóm memory, so với baseline cùng workload và xem xu hướng sau khi request/connection giảm.

## 8. Direct buffers và OutOfMemoryError ngoài heap

Tomcat dùng NIO/Connector, TLS và network buffers để vận chuyển dữ liệu. Application cũng có thể dùng ByteBuffer.allocateDirect hoặc thư viện native. Direct buffers dùng native memory, có thể bị giới hạn bởi policy như -XX:MaxDirectMemorySize theo HotSpot/JDK, và việc reclaim phụ thuộc cơ chế runtime, references cùng quá trình GC/cleanup.

Thông điệp có thể gặp:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
java.lang.OutOfMemoryError: Direct buffer memory
~~~

Chữ lỗi phụ thuộc JDK, không dùng substring cố định để suy ra tất cả nguyên nhân. Một lỗi có thể xảy ra dù heap còn trống, vì native direct-buffer budget/available native memory đã thiếu.

### Direct buffer pool metrics

JVM hỗ trợ BufferPoolMXBean trong nhiều runtime để quan sát số lượng buffer và memory used/capacity của các pools như direct hoặc mapped:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf("%s count=%d used=%d capacity=%d%n",
        pool.getName(), pool.getCount(),
        pool.getMemoryUsed(), pool.getTotalCapacity());
}
~~~

Đây là code quan sát, không phải định mức hoặc cảnh báo được cấu hình sẵn. Số liệu BufferPoolMXBean có thể **không bao trùm mọi native allocation** của Tomcat, TLS/JNI hoặc third-party library. Nếu direct pool used ổn định mà RSS vẫn tăng, cần điều tra các vùng khác thay vì khẳng định không có native-memory issue.

### Điều chỉnh MaxDirectMemorySize có an toàn?

Không đặt -XX:MaxDirectMemorySize bằng toàn bộ cgroup limit. Nếu cho direct buffers quá nhiều, cộng với heap, metaspace, threads và native allocations khác có thể khiến container bị OOMKilled. Nếu limit quá nhỏ, ứng dụng có thể bị Direct buffer memory trước khi RAM thực sự đầy. Hãy đo peak direct usage, số connections, message sizes và phần headroom, rồi thay đổi theo canary.

## 9. Thread stacks và lỗi không tạo được native thread

Mỗi Java platform thread thường có một OS/native thread cùng các resources liên quan. Khi tạo quá nhiều threads, hệ thống có thể hết memory cho stacks/structures hoặc chạm process/user/pids cgroup limits:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
pthread_create failed (EAGAIN)
~~~

Nguyên nhân khả dĩ không chỉ là “thiếu heap”:

- Thread pool tăng không giới hạn do application tạo thread mỗi request.
- Các executor/background jobs không được shutdown khi redeploy.
- Cgroup pids.max, RLIMIT_NPROC hoặc giới hạn số threads/tasks khác bị chạm.
- Native memory cho thread stack và các cấu trúc liên quan bị thiếu.
- Container/host memory pressure hoặc hạn chế quyền/cấu hình JVM.

~~~bash
# Số thread Linux của tiến trình.
grep -E '^Threads:' /proc/12345/status
ls /proc/12345/task | wc -l

# Cgroup v2 nếu áp dụng.
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events

# Đọc JVM thread dump có kiểm soát.
jcmd 12345 Thread.print
~~~

Các file cgroup phải thuộc **đúng cgroup của Tomcat**; không đọc root cgroup trên host rồi gán kết quả cho container. Những giới hạn thread theo JDK/platform khác nhau, và virtual threads (khi ứng dụng/JDK/Tomcat hỗ trợ) có mô hình khác platform threads; tuy vậy virtual threads **không xóa chi phí CPU, stack của carrier threads hoặc giới hạn socket/FD**.

**Giảm -Xss có thể giảm vùng stack reserve mỗi platform thread** nhưng có nguy cơ StackOverflowError đối với call stack sâu; không áp dụng một giá trị nhỏ tùy tiện để “tạo được nhiều thread hơn”. Tốt hơn là sửa việc tạo threads không giới hạn và quản lý Executor lifecycle.

## 10. Container OOMKilled khác Java OutOfMemoryError

Trong Kubernetes, một Pod có thể bị kill bởi **kernel/cgroup OOM** mà JVM không kịp ném OutOfMemoryError hoặc viết heap dump. Phân biệt:

| Trường hợp | Bằng chứng | Phương pháp điều tra |
|---|---|---|
| Java heap OOME | Java exception, heap used gần Xmx, GC pressure | Heap dump theo policy, allocation/class histogram, GC logs |
| Direct memory OOME | Exception liên quan direct buffer | BufferPoolMXBean, MaxDirectMemorySize, native buffers |
| Metaspace OOME | OutOfMemoryError: Metaspace | Class count, classloader lifecycle, NMT |
| Native thread OOME | unable to create native thread, pthread_create failure | Thread count, pids cgroup, stacks, OS limits |
| Kernel/cgroup OOM kill | Container báo OOMKilled/SIGKILL, memory.events oom_kill tăng | cgroup memory.current/max, RSS, kernel logs và đồng cư trú |

Ví dụ cgroup v2:

~~~bash
# Đường dẫn minh họa khi đang ở cgroup tương ứng.
cat /proc/12345/cgroup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.pressure
~~~

**memory.current không phải Java heap used**; nó phản ánh cgroup accounting (có thể gồm anonymous memory, file cache, kernel memory và những process khác thuộc cgroup). **memory.max=max** chỉ cho thấy cgroup đó không có hard cap trực tiếp, không loại trừ cgroup tổ tiên hoặc giới hạn ở nơi khác.

Không cấp Xmx bằng 100% memory limit container. Cần dự phòng memory cho direct buffers, metaspace, code cache, thread stacks, JVM native allocations, JNI, TLS, file-backed pages và các thành phần chạy trong cùng quota. Phần trăm headroom cần **đo theo workload**, không áp một con số cố định cho mọi Tomcat.

## 11. RSS, smaps và Native Memory Tracking

Quan sát một process Linux:

~~~bash
ps -p 12345 -o pid,rss,vsz,%mem,nlwp,etime,cmd
grep -E 'VmRSS|VmHWM|VmSwap|VmSize|Threads' /proc/12345/status

# Nếu kernel/quyền cho phép.
cat /proc/12345/smaps_rollup
~~~

**VmHWM** là peak RSS quan sát được theo procfs. RSS có thể chứa cả trang file-backed/shared; không cộng RSS của nhiều JVM để suy ra chính xác physical RAM nếu có shared pages.

### Bật Native Memory Tracking (NMT)

Với HotSpot/OpenJDK hỗ trợ, NMT giúp phân loại bộ nhớ mà JVM quản lý. Thường cần kích hoạt **trước khi JVM khởi động**:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Khi đã bật:

~~~bash
# Lấy snapshot tổng hợp.
jcmd 12345 VM.native_memory summary scale=MB

# Thiết lập baseline để so sự thay đổi sau khoảng tải.
jcmd 12345 VM.native_memory baseline

# Đọc chênh lệch so với baseline.
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

NMT có overhead; mức detail còn tốn nhiều chi phí hơn summary. Nó **không thể hiện đầy đủ mọi native allocation từ thư viện ngoài JVM**, nên NMT reported committed không bắt buộc bằng RSS/cgroup memory. Không cố bật NMT động bằng một lệnh jcmd nếu runtime yêu cầu bật ở startup; điều đó có thể đòi restart có kế hoạch.

### Đọc NMT đúng cách

- Nếu Thread category tăng cùng thread count, xem Executor lifecycle và số thread hiện tại.
- Nếu Class/Metaspace tăng sau mỗi redeploy, cân nhắc classloader leak và static references.
- Nếu Arena/Internal/Other tăng, cần thêm số liệu cụ thể và profiler trước khi kết luận.
- Nếu NMT tương đối ổn định nhưng RSS tiếp tục tăng, xem native libraries/JNI, mmap, page cache hoặc những loại memory NMT không theo dõi đầy đủ.
- Nếu RSS tăng theo thời điểm nhiều WebSocket/TLS connections, xem buffer ownership và native/direct pools.

**NMT là công cụ đặt giả thuyết có bằng chứng**, không phải nút “chẩn đoán mọi memory leak”.

## 12. Khi cạn tài nguyên, lỗi có thể lan từ native đến Java

Một chuỗi lỗi production dễ gặp:

~~~mermaid
flowchart TD
    A["Upload/stream hoặc outbound connection không đóng"] --> B["FD count và socket state tăng"]
    B --> C["FD gần RLIMIT_NOFILE"]
    C --> D["Tomcat accept/connect/open file thất bại"]
    D --> E["HTTP errors, proxy 502/503, log handler lỗi"]
    E --> F["Client retry gây thêm tải"]
    F --> B
    B --> G["Buffers/native memory/thread state tích lũy"]
    G --> H["RSS/cgroup memory chạm limit"]
    H --> I["OOMKilled hoặc JVM native allocation failure"]
~~~

Chuỗi trên là một **kịch bản khả dĩ**, không phải mọi sự cố FD đều dẫn đến native OOM hoặc ngược lại. Điểm quan trọng là feedback loop: retries không giới hạn từ client, proxy hoặc application có thể tăng thêm connection churn và tải khi backend đã thiếu tài nguyên.

Các biện pháp bảo vệ phải phối hợp: admission control, bounded concurrency, timeouts có cơ sở, bounded queues, cleanup đúng lifecycle, circuit breaker, retries có backoff và metrics cảnh báo sớm.

## 13. Tránh leak file stream bằng quản lý vòng đời đúng

Ví dụ code rủi ro:

~~~java
InputStream in = Files.newInputStream(filePath);
byte[] content = in.readAllBytes();   // Không đóng nếu exception xảy ra.
return content;
~~~

Ngoài nguy cơ stream không được đóng, readAllBytes còn có thể đưa toàn bộ file lớn vào heap. Cách viết an toàn hơn ở mức lifecycle:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileReader {
    public byte[] readSmallFile(Path filePath) throws IOException {
        // Chỉ dùng readAllBytes cho file có size limit hợp lý.
        try (InputStream input = Files.newInputStream(filePath)) {
            return input.readAllBytes();
        }
    }
}
~~~

try-with-resources sẽ gọi close kể cả khi đọc thất bại. **Ví dụ vẫn không phù hợp cho file không giới hạn kích thước**: cần size cap, streaming và kiểm soát quyền/path để bảo vệ heap và dữ liệu. Với multipart uploads, phải đảm bảo parser/temp file cleanup sau thành công, lỗi, cancel và timeout; không chỉ đóng stream thành công.

### Log appender và resource khi redeploy

Một WAR có thể tạo background logging appender, watcher hoặc thread riêng. Khi Context stop/redeploy, tài nguyên đó phải được shutdown theo framework lifecycle. Nếu một thread hoặc static registry giữ reference tới classloader cũ, file handlers/FD và native memory có thể tăng dần qua các lần deploy. Tomcat có một số cảnh báo leak, nhưng không thể bảo đảm đóng mọi tài nguyên mà code ứng dụng tự tạo.

## 14. Outbound HTTP, JDBC và connection pool leak

Một Servlet gọi nhiều dịch vụ downstream có thể làm tăng số socket outbound nhanh hơn số HTTP connections inbound. Hai nhóm lỗi phổ biến là:

1. **Tạo client/pool mới trên mỗi request**, bỏ qua connection reuse và lifecycle shutdown.
2. **Lấy connection/stream từ pool nhưng không trả lại** khi exception hoặc timeout xảy ra.

### Ví dụ dùng HttpClient được tái sử dụng

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogClient {
    // Được tạo tại lifecycle của service, không tạo lại cho từng request.
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

    public String fetch(String url) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();
        return client.send(request,
            HttpResponse.BodyHandlers.ofString()).body();
    }
}
~~~

Ví dụ giả định URL **đã được allowlist/kiểm soát**; không đưa URL tùy ý từ người dùng vào HttpClient vì có thể tạo SSRF. Nó cũng chưa bao gồm rate limit, metrics, retry budget và cách đóng client theo lifecycle/JDK cụ thể. Các client libraries có pool/cơ chế close khác nhau; cần dùng đúng API của library/version. Tái sử dụng client **không loại bỏ** nhu cầu giới hạn số request đồng thời và timeout.

### JDBC pool

Trong Tomcat, JDBC DataSource có thể được khai báo qua JNDI hoặc một framework. Đối tượng Connection lấy từ pool phải được **trả lại sau mỗi đơn vị công việc**, thường bằng close trong try-with-resources:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long id) throws Exception {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                 "SELECT 1 FROM orders WHERE id = ?")) {
            statement.setLong(1, id);
            try (ResultSet result = statement.executeQuery()) {
                return result.next();
            }
        }
    }
}
~~~

Với pooled Connection, close thường **trả logical connection về pool** thay vì buộc đóng TCP ngay. Nếu quên close, pool có thể cạn và requests chờ, dù FD của JVM chưa đạt RLIMIT_NOFILE. Một số pool có leak detection và metrics riêng; cần đọc **active/idle/pending connections, max pool size, acquisition timeout** cùng socket count.

Không tăng pool max vô hạn để chữa lỗi “Connection is not available”. Pool lớn hơn có thể làm database quá tải và tăng FD/native memory phía cả Tomcat lẫn database.

## 15. Servlet async, WebSocket và cancellation

Các workload dài hạn cần đặc biệt chú ý **đóng tài nguyên trên mọi nhánh kết thúc**:

- Servlet async phải gọi complete hoặc dispatch theo giao thức và cleanup khi timeout/error.
- Stream upload phải đóng input/output và dọn temp files khi client hủy.
- WebSocket Session cần được gỡ khỏi registry và queue; connection timeout/close/error phải được xử lý.
- ScheduledExecutorService hoặc ExecutorService do WAR tạo cần shutdown khi Context dừng.
- Listener, Timer, WatchService, file observer và driver/resource registry cần unregister.
- Outbound HTTP/database calls phải có timeout/connection cleanup ngay cả khi caller đã hủy request.

Một antipattern:

~~~text
@OnOpen -> tạo Thread mới và mở socket outbound
@OnClose -> không làm gì
deploy lại WAR -> thread cũ và socket tiếp tục sống
~~~

Sau nhiều lần redeploy, số thread, FD và native memory có thể tăng; classloader cũ còn bị giữ nên metaspace cũng tăng. Nên quản lý resources bằng service có lifecycle rõ, bounded executors, explicit cancellation, close callbacks và metric active-resource-count.

### Cẩn trọng với callback không chắc chắn chạy

Mạng bị ngắt đột ngột, JVM bị SIGKILL hoặc container OOMKilled có thể khiến cleanup callback không chạy theo thứ tự mong đợi. Hệ thống phải chịu được việc peer mất kết nối, socket timeout và tài nguyên phân tán còn tồn một thời gian; đặt deadline/TTL/heartbeat tương ứng thay vì chỉ dựa vào một callback Java.

## 16. Backpressure: tránh tăng cả FD lẫn native memory

Giới hạn request size và maxThreads không đủ khi quá nhiều request giữ socket lâu hoặc outbound retries tăng. Một kế hoạch bảo vệ cần phân biệt:

| Giới hạn | Mục tiêu | Ví dụ áp dụng |
|---|---|---|
| Request rate | Số request mới theo thời gian | Edge/API gateway rate limit |
| In-flight concurrency | Số công việc đồng thời | Semaphore, bounded executor, ingress limit |
| Connection count | Số TCP/WebSocket connections sống | Connector maxConnections, per-user limits |
| Queue depth/bytes | Số công việc/thông điệp đang chờ | Bounded queue, backpressure |
| Request/message size | Byte một request/message | Proxy body cap, Servlet multipart, WS limits |
| Timeout/deadline | Thời gian sống tối đa theo giai đoạn | Client connect/read, pool acquire, application processing |
| Retries | Số lần thử lại và khoảng nghỉ | Exponential backoff + jitter + circuit breaker |
| Resource quota | Tổng số byte/file/connection mỗi tenant | Application quota + atomic accounting |

Nếu một downstream database chậm, tăng HTTP concurrency có thể khiến Tomcat giữ thêm threads, sockets và memory; sau đó retries khiến downstream càng chậm. Đây là **cascading failure**. Ưu tiên bounded concurrency và fail-fast có kiểm soát ở nơi hợp lý, cùng với bảo vệ cho downstream.

### Đừng đánh đồng thread và connection

NIO Connector có thể quản lý nhiều connections hơn số worker threads. Tuy nhiên mỗi connection vẫn có OS socket, FD và buffers. Với WebSocket/TLS, chi phí giữ connection có thể đáng kể dù callback threads không bận. Khi tăng maxConnections, phải kiểm tra **RLIMIT_NOFILE, native memory, TLS buffers, cgroup limit, proxy capacity và node failover headroom**.

## 17. Tính ngân sách FD, socket và native memory

Một capacity budget cần bắt đầu từ workload thực tế:

~~~text
FD budget ~ inbound connection FDs
          + outbound pool connection FDs
          + file/log/temp/selector/pipe FDs
          + diagnostic/rotation/redeploy headroom

Native memory budget ~ metaspace + JIT/code cache + thread stacks
                     + direct/TLS/network buffers + JVM internals
                     + native libraries + runtime headroom

Container total memory ~ heap resident + native resident
                       + file/cache/kernel accounting
                       + other processes in the same cgroup
~~~

Các công thức là **mô hình sizing thô**, không phải phép cộng chính xác do shared mappings, reserved vs committed, kernel ownership và từng loại connection khác nhau.

### Ví dụ ngân sách FD

Giả sử một instance có:

- 4.000 WebSocket connections.
- 900 HTTP keep-alive connections.
- 300 outbound database/HTTP/Redis sockets.
- 200 FD cho log, files, temp, eventfd, epoll và thành phần khác.

Ước lượng sơ bộ:

~~~text
4.000 + 900 + 300 + 200 = 5.400 FD
~~~

Nếu soft RLIMIT_NOFILE là 8.192, còn khoảng 2.792 FD trước trần theo ước lượng; **đó chưa phải headroom đảm bảo** khi có TLS handshake burst, uploads, old connections chưa được đóng hoặc instance khác đang được drain. Một host phục vụ nhiều instance và proxy còn cần ngân sách FD riêng ở các process đó.

### Ví dụ chi phí buffer theo connection

Giả sử 4.000 connections giữ trung bình thêm **24 KiB native/user-space buffers mỗi connection** theo số liệu thử nghiệm:

~~~text
4.000 x 24 KiB = 96.000 KiB ~= 93,75 MiB
~~~

Con số chỉ minh họa phép tính. **Không có quy tắc mỗi WebSocket/Tomcat connection luôn dùng 24 KiB**. Chi phí có thể khác theo HTTP/2, TLS, send/receive buffers, compressor, message queue, JDK và kernel. Phải đo thực tế bằng tăng connection có kiểm soát và quan sát RSS/direct pool/cgroup memory.

### Failover budget

Nếu một node đang giữ 5.000 connections và cụm có ba node, khi node đó rời cluster, số clients reconnect có thể đẩy tải lên hai node còn lại. Headroom phải tính cho **reconnect storm, TLS handshakes, session rehydration và outbound pools**, không chỉ steady-state. Có thể cần connection admission, jittered reconnect và scale trước rolling deployment.

## 18. Cấu hình giới hạn tại systemd, container và Tomcat

### systemd LimitNOFILE

Với Tomcat chạy dưới systemd, RLIMIT_NOFILE có thể đặt trong service unit hoặc override:

~~~ini
[Service]
LimitNOFILE=65536
~~~

Đây là trích đoạn cấu hình, không phải yêu cầu tăng mọi Tomcat lên 65.536. Sau thay đổi unit có thể cần daemon-reload và restart service theo runbook; **không** giả định ulimit -n trong shell đang mở tác động đến process đã chạy. Xác minh lại /proc/PID/limits.

### Docker/Kubernetes

Trong container, giới hạn FD có thể đến từ container runtime/OCI rlimits và chính sách host. Kubernetes không có một trường Pod spec phổ quát tên ulimit để tùy ý sửa RLIMIT_NOFILE ở mọi runtime; cách cấu hình phụ thuộc runtime, image/entrypoint và chính sách cluster. Kiểm tra trực tiếp giới hạn của PID bên trong container.

Giới hạn memory/CPU/pids của cgroup có thể thấp hơn khả năng host. Khi tăng FD ceiling hoặc maxConnections nhưng không tăng memory headroom, tiến trình có thể không còn báo EMFILE nhưng lại OOMKilled vì nhiều sockets/buffers hơn.

### Tomcat Connector

~~~xml
<!-- Ví dụ định hướng capacity, không phải preset production -->
<Connector port="8080"
           protocol="HTTP/1.1"
           maxConnections="4000"
           acceptCount="200"
           connectionTimeout="20000"
           keepAliveTimeout="15000" />
~~~

Ví dụ không đặt maxThreads để tránh gợi ý rằng một con số thread luôn đúng; nếu dùng Executor chung, maxThreads ở từng Connector có thể không quyết định capacity như kỳ vọng. Tùy phiên bản/protocol, các thuộc tính và mặc định khác nhau.

**Không có cấu hình duy nhất giải quyết FD, socket và native memory cùng lúc.** maxConnections và timeout hỗ trợ bảo vệ inbound; outbound pools, open files, worker threads và JNI allocations vẫn do ứng dụng/runtime khác quản lý.

## 19. Theo dõi chỉ số nào để phát hiện trước khi cạn?

| Nhóm | Chỉ số | Điều cần quan sát |
|---|---|---|
| File descriptors | open FD count, soft/hard limit, tốc độ tăng | Headroom còn lại và leak trend |
| Socket states | ESTABLISHED, CLOSE_WAIT, TIME_WAIT, LISTEN | Vòng đời connections theo PID/port |
| Kernel networking | ListenDrops, ListenOverflows, TCP retransmits/resets | Backlog/network path pressure |
| Outbound pools | Active/idle/pending, acquire timeout, connection errors | Pool saturation và leak |
| Tomcat | maxConnections, current/busy threads, request/error rate | Nút thắt Connector/Executor |
| JVM heap | Used/committed/max, GC pause, allocation rate | Heap pressure và GC |
| Native/direct memory | Buffer pools, NMT categories, thread count | Tăng native allocations |
| Process/OS | RSS, VmHWM, VmSwap, memory PSI, FD types | Tài nguyên thực của tiến trình |
| Cgroup | memory.current/max/events, pids.current/max, CPU throttling | Limits và kernel OOM |
| User impact | p95/p99 latency, 5xx/502, connect failures | Dịch vụ có bị ảnh hưởng không? |

Các metrics cần gắn với **đúng PID, node, container, Context, ứng dụng và khung thời gian**. Nếu Pod restart, counters tích lũy reset; dashboard phải xử lý reset. Nếu chỉ có số FD toàn host mà Tomcat lỗi, chưa thể quy nguyên nhân cho JVM. Nếu process RSS tăng nhưng memory.current không tăng tương ứng, xem nguồn dữ liệu/cgroup, shared mappings và các process liên quan.

### Một số tên metrics có thể gặp

~~~text
process_open_fds
process_max_fds
process_resident_memory_bytes
process_cpu_seconds_total
container_memory_working_set_bytes
jvm_buffer_memory_used_bytes
jvm_threads_live_threads
~~~

**Tên metrics không được bảo đảm** ở mọi JMX exporter/Prometheus/Micrometer version. Ví dụ jvm_buffer_memory_used_bytes chỉ xuất hiện nếu instrumentation tương ứng được bật; process_open_fds trên Windows có thể không tồn tại hoặc có semantics khác. Luôn kiểm tra metric discovery và nhãn thực trước khi xây alert.

### PromQL kiểm tra tỷ lệ FD đã dùng

~~~promql
100 * process_open_fds{job="tomcat"}
    / process_max_fds{job="tomcat"}
~~~

Cần đảm bảo các vector khớp nhãn instance/process và mẫu số lớn hơn 0. Tỷ lệ FD gần 90% là một **tín hiệu capacity**, không phải kết luận leak. Ghép với FD growth rate, request/connection count và timeouts.

### Tăng native memory nhưng throughput không tăng?

Đặt đồ thị **process RSS + cgroup memory + JVM heap + BufferPool + thread count + WebSocket active sessions** cùng một trục thời gian. Nếu RSS tăng qua từng deploy trong khi load không đổi, tìm classloader/thread/resource leaks. Nếu native memory tăng cùng số active connections và giảm khi connections đóng, có thể là chi phí capacity dự kiến. Nếu RSS không giảm ngay sau GC, cũng chưa đủ chứng minh leak vì JVM allocator có thể giữ memory đã cấp phát để tái sử dụng.

## 20. Runbook 15 phút đầu: Tomcat đang không nhận kết nối

### Bước 1: ghi nhận tác động và kiểm tra điều phối traffic

Ghi rõ thời gian UTC, service, instance/pod, đường dẫn, HTTP status/error từ proxy, request ID và thời điểm deploy mới nhất. Xem:

- Proxy có lỗi **upstream connect refused/timeout** hay Tomcat thực sự trả 503?
- Sự cố chỉ ở một node, một route, một client subnet hay toàn cụm?
- Số connection/requests, busy threads và p95/p99 latency thay đổi ra sao?
- Có restart/OOMKilled, đứt kết nối database, thay đổi network policy hoặc certificates không?

Không suy một mã 502 đơn lẻ thành lỗi JVM. Nếu proxy không liên hệ được Tomcat, có thể là mạng, DNS, TLS, backend chưa listen, backlog hoặc cạn tài nguyên.

### Bước 2: xác nhận đúng process

~~~bash
# Đọc danh sách Tomcat JVM nếu được phép.
jcmd -l
ps -eo pid,ppid,user,etime,%cpu,%mem,args | grep '[o]rg.apache.catalina.startup.Bootstrap'

# PID đã xác nhận là 12345 trong các ví dụ sau.
ps -p 12345 -o pid,ppid,stat,nlwp,%cpu,%mem,rss,vsz,etime
~~~

Trong Kubernetes hoặc systemd, kiểm tra PID/process identity và CATALINA_BASE đúng instance. Các lệnh có thể hiện JVM options chứa secret nếu tổ chức cấu hình sai; **không dán raw process command line vào ticket công khai**.

### Bước 3: chụp snapshot FD và socket

~~~bash
ls -U /proc/12345/fd | wc -l
grep 'Max open files' /proc/12345/limits
ss -s
ss -ltn '( sport = :8080 )'
ss -tan state close-wait

# Thống kê sockets theo PID khi có quyền và dữ liệu không nhạy cảm.
ss -tnp
~~~

Nếu open FD gần soft limit, phân loại FD. Nếu CLOSE_WAIT tăng bền vững thuộc JVM, kiểm tra cleanup outbound. Nếu listener Recv-Q tăng, xem accept backlog và proxy upstream errors. Một snapshot không đủ; lấy mẫu lặp sau 30–60 giây để biết trend nếu môi trường cho phép.

### Bước 4: chụp snapshot memory và thread

~~~bash
grep -E 'VmRSS|VmHWM|VmSwap|VmSize|Threads' /proc/12345/status
grep -E 'MemAvailable|SwapFree' /proc/meminfo

# Cgroup v2 nếu được mount và trỏ đúng cgroup.
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max

# Chỉ khi JDK tools và quyền phù hợp.
jcmd 12345 VM.native_memory summary scale=MB
~~~

Nếu NMT chưa được bật, lệnh NMT sẽ báo không khả dụng; **đó không phải lỗi cần sửa nóng bằng restart JVM giữa incident**. Khi thread count cao, xem pids cgroup/limits; khi memory.current gần max, đối chiếu RSS/heap/direct pools.

### Bước 5: xác định hướng khắc phục trước khi chạm cấu hình

| Dấu hiệu chính | Hướng điều tra tiếp |
|---|---|
| FD gần limit và regular files tăng | Stream/temp/log/resource leak |
| FD gần limit và socket CLOSE_WAIT tăng | Outbound socket/client cleanup |
| FD cao nhưng ESTABLISHED khớp số online clients | Capacity/connect timeout, headroom và admission |
| FD bình thường, listener backlog tăng | CPU/GC/Connector saturation hoặc burst traffic |
| Heap bình thường, RSS + direct pool tăng | Native buffers/threads/classloader/JNI |
| cgroup memory.events oom_kill tăng | Container memory pressure/OOM |
| Native thread OOME và Threads/pids cao | Executor leak, stack/pids limit |
| Connection errors outbound với TIME_WAIT cao | Client pooling, ephemeral port/NAT/conntrack |

### Bước 6: giảm tác động có kiểm soát

Cân nhắc rate/admission limit, tạm dừng traffic gây leak, cô lập một node lỗi, rollback deployment mới, scale trong phạm vi tài nguyên còn lại hoặc restart có **draining** sau khi thu thập đủ chứng cứ. Thay đổi phải có tiêu chí hồi phục, kế hoạch rollback và theo dõi metrics. **Không tăng toàn bộ FD/threads/connections/memory limits cùng lúc**, vì một loại tài nguyên được nới có thể đẩy tải sang loại khác.

## 21. Tình huống A: Too many open files sau một đợt upload

**Bối cảnh:** API POST /documents/upload ở Tomcat nhận nhiều file. Sau khoảng một giờ, người dùng nhận 503, log báo Too many open files và file log mới không mở được.

Quan sát giả định:

~~~text
Tomcat process open FD      8.100
Process soft RLIMIT_NOFILE  8.192
Active HTTP connections    400
JVM heap used              vẫn bình thường
Open regular file FDs      tăng sau mỗi upload fail
~~~

**Phân tích:** FD count cao không được giải thích bằng 400 HTTP connections; regular file descriptors tăng có thể do stream/parser/upload staging không được đóng ở nhánh exception.

**Các bước:**

1. Xác định instance thật và timestamp sự cố; tránh xoá file/log ngay khi incident đang diễn ra.
2. Đếm và phân loại FD theo PID trong môi trường được phép; tìm loại path/temp file nào tăng.
3. Đối chiếu upload success/failure, cancellation và tần suất exception.
4. Tìm trong code: stream không nằm trong try-with-resources, temp file không được dọn ở finally/onError, cleanup chỉ ở success.
5. Giới hạn upload concurrent và tổng byte, giữ temp storage có quota.
6. Sửa resource lifecycle, kiểm thử lỗi/cancel/timeout và xác nhận FD trở về baseline.
7. Chỉ tăng RLIMIT_NOFILE nếu capacity còn thiếu sau khi đã xử lý leak và đo peak thật.

**Không** cho rằng việc thêm 32 GiB heap sẽ giải quyết EMFILE. Heap và FD là giới hạn khác nhau.

## 22. Tình huống B: CLOSE_WAIT tăng do outbound HTTP client

**Bối cảnh:** Một Servlet gọi dịch vụ thanh toán qua HTTP. Service phía xa thường đóng kết nối sau timeout; phía Tomcat tích lũy hàng nghìn CLOSE_WAIT.

Số liệu minh họa:

~~~text
Web traffic                      ổn định
Tomcat FD count                  tăng đều
Outbound socket CLOSE_WAIT       tăng trên cùng remote destination
Connection pool active/pending   tăng bất thường
Connector inbound connections    chưa chạm maxConnections
~~~

**Giả thuyết:** HTTP client/response stream chưa được đóng đúng trong nhánh error, hoặc pool không giải phóng connection. Nhưng phải xác minh PID/port và thư viện: CLOSE_WAIT ngắn có thể là trạng thái thoáng qua hoàn toàn hợp lệ.

**Cách xử lý:**

1. Phân loại sockets theo remote IP/port, trạng thái và tiến trình.
2. Đọc pool active/idle/leased/pending metrics, timeout và request error rate.
3. Kiểm tra response body/stream có được consume hoặc close đúng theo client library hay không.
4. Xem code retry: có tạo request mới trước khi đóng response trước đó?
5. Chuẩn hoá client lifecycle, timeout và bounded pool; thử dưới downstream failure injection.
6. Theo dõi FD và CLOSE_WAIT sau khi traffic giảm, không chỉ sau một restart.

Tăng maxConnections của Tomcat Connector **không giải quyết** leak outbound. Nếu phải giảm tác động bằng restart, thực hiện drain theo runbook vì có thể mất WebSocket sessions và các request đang chạy.

## 23. Tình huống C: Direct buffer memory OOME khi heap còn trống

**Bối cảnh:** Một ứng dụng streaming qua Tomcat NIO, dùng direct ByteBuffers và WebSocket messages. Khi throughput tăng, log xuất hiện Direct buffer memory trong khi heap chỉ sử dụng 55% Xmx.

Ví dụ:

~~~text
Heap max                   1.5 GiB
Heap used                  0.8 GiB
Direct pool used           tăng theo active streams
RSS                        tăng nhanh
Process FD                 dưới giới hạn
~~~

**Giải thích:** Direct buffer memory nằm ngoài Java heap. Nếu code/transport giữ buffer lâu hoặc số streams/messages đang chờ không giới hạn, direct pool hoặc native memory có thể cạn. FD dưới limit không loại trừ lỗi.

**Cách xử lý:**

1. Xác minh exception đầy đủ, JDK và chính sách direct memory hiện hành.
2. Theo dõi BufferPoolMXBean, RSS, cgroup memory, active streams, send queue và message sizes.
3. Tìm allocations hoặc buffer ownership; xác minh buffer được giải phóng khi connection close/failure.
4. Đặt bounded in-flight messages/bytes và slow-consumer policy, giảm buffer retention.
5. Kiểm thử MaxDirectMemorySize, Xmx và native headroom **cùng nhau** theo canary.
6. Đo response latency và throughput để không sửa OOME bằng cách làm tất cả request chậm hơn.

Đừng gọi System.gc() sau mỗi request để “giải phóng direct memory”; đó không phải chiến lược resource lifecycle và có thể gây latency/GC overhead lớn.

## 24. Tình huống D: unable to create native thread sau redeploy

**Bối cảnh:** Sau vài lần redeploy WAR, Tomcat tạo thread mới thất bại. Heap và FD chưa quá cao, nhưng thread count tăng theo từng lần deploy.

**Giả thuyết:** Mỗi phiên bản WAR tạo ScheduledExecutorService hoặc thread nền mà không shutdown; classloader cũ bị giữ bởi thread còn sống. Ngoài ra pids cgroup có thể đã gần limit.

**Cách điều tra:**

1. So sánh thread count trước/sau deploy, chú ý thread names, stacks và lifecycle.
2. Đọc /proc/PID/status, /proc/PID/task và pids.current/max của đúng cgroup.
3. Dùng Thread.print/JFR có kiểm soát để xác định thread tạo bởi ứng dụng/libraries.
4. Kiểm tra ContextListener/PreDestroy/managed lifecycle và executor shutdown/awaitTermination.
5. Kiểm tra metaspace và NMT Thread/Class categories nếu đã bật.
6. Đưa bản sửa vào staging và chạy nhiều chu kỳ deploy/redeploy với cùng số threads.

Không cố chữa bằng cách tăng maxThreads/Executor của Tomcat hoặc giảm -Xss cực thấp nếu nguồn tăng threads đến từ những executor mất kiểm soát.

## 25. Tình huống E: JVM bị OOMKilled mà không có Java exception

**Bối cảnh:** Pod Tomcat memory limit 2 GiB. Java heap used chỉ 850 MiB, nhưng Pod bị OOMKilled lúc traffic tăng. Log Java dừng đột ngột, không có OutOfMemoryError.

Số liệu giả định:

~~~text
memory.max               2 GiB
memory.current           ~2 GiB trước kill
memory.events oom_kill   +1
Process RSS              ~1.8 GiB
Heap used                ~850 MiB
Threads                  ~650
~~~

**Nhận định:** Đây là dấu hiệu **kernel/cgroup OOM**, không phải chắc chắn heap leak. Phần ngoài heap có thể gồm direct buffers, metaspace, stacks, JVM internals, file-backed pages và memory của workload cùng cgroup.

**Cách xử lý:**

1. Xác nhận Pod reason/OOMKilled và memory.events; kiểm tra restart timestamps.
2. So sánh process RSS, heap/GC, direct pool, thread count và các native allocations khác.
3. Kiểm tra memory.current/max/stat và cgroup có chứa process phụ hay sidecar không.
4. Nếu NMT đã bật, so sánh Thread/Class/Other; chấp nhận rằng NMT không đo mọi vùng native.
5. Giảm concurrency/buffer footprint hoặc tăng memory limit/headroom có căn cứ.
6. Bảo đảm Xmx và phần native budget không cùng tiêu hết container limit.
7. Chạy canary/soak test và kiểm tra memory.events không tăng dưới tải tương đương.

Không kích hoạt heap dump hàng gigabyte trên mọi pod lúc CPU/disk đang bão hòa chỉ để tìm một lỗi có thể nằm ngoài Java heap.

## 26. Tình huống F: resource leak xuất hiện sau nhiều lần reload WAR

**Bối cảnh:** Cùng một Tomcat instance chạy hàng tuần với lượng traffic tương đương. Mỗi lần redeploy /orders, RSS và số thread tăng một chút, trong khi heap used sau full GC có thể tăng hoặc không. Số socket outbound cũng tăng theo từng bản WAR.

**Giả thuyết:** Classloader của phiên bản cũ vẫn còn được tham chiếu bởi threads, JDBC drivers, timers, caches, static registries hoặc logging appenders. Một số object/tài nguyên tiếp tục tồn tại ngoài vòng đời Context.

**Cách kiểm chứng:**

1. Lấy baseline trước deploy: thread count, FD count/type, BufferPool, heap/classes, RSS, cgroup memory.
2. Deploy lại một lần trong staging, giữ traffic gần tương đương, đọc lại metrics.
3. Lặp ba đến năm lần để xem mức tăng là một bước tạm thời hay **xu hướng tích lũy**.
4. Đối chiếu Thread.print/NMT, warnings từ Tomcat liên quan webapp stop, classloader instances và application cleanup hooks.
5. Xác định resources thuộc WAR cũ (classloader, thread name, logger, outbound pool); **không** lấy việc RSS không giảm ngay làm bằng chứng duy nhất.
6. Bổ sung shutdown/close/unregister tại đúng lifecycle, xử lý exceptions khi dọn tài nguyên và có timeout cho background tasks.
7. Chạy lại soak/redeploy test, xác nhận resource count ổn định và không ảnh hưởng những WAR khác trên cùng JVM.

**Giới hạn chẩn đoán:** Heap dump có thể hữu ích để xác định references giữ classloader nhưng không phản ánh toàn bộ native memory; NMT có thể chỉ ra tăng trong Class/Thread categories nhưng không tự xác định code nào giữ references. Hai nguồn dữ liệu bổ sung nhau.

## 27. Hướng sửa theo loại giới hạn, tránh chữa sai lớp

| Nguyên nhân đã xác minh | Can thiệp ưu tiên | Không nên làm như biện pháp duy nhất |
|---|---|---|
| File/stream FD leak | Close/cleanup đúng nhánh success/error/cancel | Chỉ tăng ulimit |
| Outbound pool leak | Trả connection/response về pool, bounded concurrency | Tăng Tomcat maxConnections |
| Số WebSocket hợp lệ vượt capacity | Admission, per-user limit, scale và tăng FD/memory budget có kiểm chứng | Cấm đo socket, tăng mọi giới hạn |
| Ephemeral ports/NAT cạn | Connection reuse/pool, hạn chế churn và retries, kiểm tra gateway | Chỉnh sysctl TIME_WAIT tùy tiện |
| Accept backlog saturation | Kiểm tra capacity/CPU/GC, maxConnections/acceptCount và proxy limits | Tăng backlog vô hạn |
| Direct buffers tăng | Bounded queues, đúng buffer lifecycle, cấu hình native headroom | Tăng -Xmx |
| Nhiều native threads | Dọn Executor/threads, pids budget, thread-pool design | Hạ -Xss cực thấp |
| Metaspace/classloader leak | Sửa lifecycle/references giữ WAR cũ | Chỉ tăng MaxMetaspaceSize |
| cgroup OOMKilled | Phân loại heap/native/cache/process, thêm headroom hoặc giảm tải | Kết luận heap leak chỉ từ OOMKilled |
| Log handler không mở file | Xem FD/disk/permissions và logger lifecycle | Tắt toàn bộ logging |

Một giải pháp tốt phải **giảm tốc độ tăng tài nguyên bất thường** hoặc chứng minh tài nguyên được tiêu thụ hợp lệ trong capacity budget. Restart chỉ làm giảm triệu chứng nhất thời nếu code tiếp tục leak. Ngược lại, không nên trì hoãn mitigation như drain/restart khi người dùng đang bị ảnh hưởng nghiêm trọng, miễn là đã lưu đủ chứng cứ theo chính sách.

## 28. Kiểm thử hồi quy và soak test có kiểm soát

Các leak thường chỉ lộ sau hàng nghìn request, nhiều giờ giữ connection hoặc vài đợt redeploy. Unit test đóng stream là cần thiết nhưng **chưa đủ** để chứng minh toàn runtime không leak.

### Ma trận test

| Phép thử | Kịch bản | Điều kiện đạt |
|---|---|---|
| HTTP keep-alive | Nhiều clients gửi request lặp lại | FD/socket ổn định theo active connections |
| WebSocket idle | Tăng số connection, giữ idle rồi đóng | FD/queues giảm sau đóng và timeout |
| Upload success/failure | File nhỏ/lớn, parser reject, client cancel | Không còn open file/temp leak theo thời gian |
| Outbound downstream timeout | DB/API giả lập chậm/lỗi | Pool active/pending trở lại baseline |
| Exception path | Exception ở giữa đọc/ghi file hoặc JDBC | Các resources vẫn được close |
| High connection churn | Nhiều kết nối ngắn có giới hạn | Không cạn ephemeral port/NAT và retry budget |
| Native buffer stress | Streaming message lớn trong quota | Direct pool/RSS có trần kiểm soát |
| Multi-redeploy | Nhiều vòng stop/start Context | Thread/FD/classloader không tăng tích lũy |
| Rolling restart | Drain một node khi vẫn có traffic | Reconnect có backoff, node còn lại đủ headroom |
| Memory pressure | Tăng tải đến ngưỡng được phép | Có backpressure thay vì OOMKilled |

### Tiêu chí đo

1. So sánh **cùng load profile và cùng phiên bản runtime**.
2. Đọc open FD, các loại FD, socket states, count theo outbound destination.
3. Đọc process RSS, direct BufferPool, JVM heap/GC, thread count, memory.events.
4. Đọc Tomcat connections/busy threads, request p99 và 5xx.
5. Sau khi dừng tải/đóng client, theo dõi đủ lâu để timeout/GC/cleanup có cơ hội hoạt động.
6. Lặp lại ở nhiều vòng để phân biệt cache warm-up với leak bền vững.
7. Không mặc định RSS phải về đúng số byte ban đầu: memory allocator/JVM có thể giữ committed regions để tái sử dụng.
8. Nếu resource vẫn tăng không có giới hạn qua nhiều vòng, thu thập stack/heap/NMT theo quy trình và khoanh vùng component.

**Chỉ chạy load/soak test trên môi trường được cấp quyền, có quota và tiêu chí dừng.** Không gửi hàng vạn socket hoặc payload lớn vào production chỉ để tái hiện EMFILE/OOM.

### Một phép đo giúp phân biệt leak và capacity

Ví dụ tải tăng từ 1.000 lên 3.000 WebSocket connections, FD tăng gần tương ứng; sau khi disconnect, FD giảm về mức ban đầu trừ một số kết nối pool vẫn sống. Đây có thể là hành vi hợp lệ. Nếu sau mỗi chu kỳ open/close số FD “đáy” tăng từ 200 lên 400 rồi 600 dù không có connection đang chạy, đó là tín hiệu leak cần tìm nguyên nhân.

## 29. Checklist production: bảo vệ FD, socket và native memory

1. Xác định đúng Tomcat PID, CATALINA_BASE, Context, JVM vendor/version và node/container.
2. Đo **số FD mở thực**, soft/hard RLIMIT_NOFILE và phân loại file/socket/pipe.
3. Không dùng FDSize làm FD count hoặc dùng ulimit của shell thay cho limit của process.
4. Phân biệt EMFILE với ENFILE qua số liệu process/system.
5. Theo dõi socket states theo đúng network namespace và ownership, không nhầm TIME_WAIT với FD leak.
6. Theo dõi CLOSE_WAIT dài hạn cùng lỗi downstream và pool active/leased/pending.
7. Bảo vệ outbound clients bằng connection reuse, bounded pools, timeouts và retry budgets.
8. Đặt admission/concurrency/connection limits cho HTTP, WebSocket và những route tốn tài nguyên.
9. Tính headroom FD đủ cho peak, failover, TLS/reconnect burst và file/log/temp resources.
10. Theo dõi RSS, VmHWM, cgroup memory.current/max/events song song với JVM heap/GC.
11. Theo dõi direct buffer pools, thread count, metaspace và NMT nếu đã bật.
12. Không cấp -Xmx hoặc direct memory budget bằng toàn bộ container memory limit.
13. Xác minh pids cgroup và native thread budget trước khi tăng Executor/maxThreads.
14. Đảm bảo stream, socket, JDBC Connection, AsyncContext và temporary resources được cleanup trên mọi nhánh lỗi.
15. Đảm bảo logger, schedulers, background executors và classloader-dependent resources được shutdown khi redeploy.
16. Giám sát ListenDrops/ListenOverflows, client resets, upstream connect failures và 5xx ở proxy.
17. Kiểm tra connection churn, ephemeral port range và NAT/conntrack khi outbound connect lỗi.
18. Có dashboard cùng nhãn/time cho user impact, Tomcat Connector, JVM, process và cgroup.
19. Có cảnh báo dựa trên **xu hướng và headroom**, không chỉ một snapshot hoặc ngưỡng chung cho mọi service.
20. Không bật remote JMX công khai để lấy metrics; bảo vệ endpoint giám sát và dữ liệu diagnostic.
21. Hạn chế quyền truy cập lsof, /proc, JFR, heap dump và crash logs vì chúng có thể chứa thông tin nhạy cảm.
22. Chạy test nhiều connection, cancel/upload error, downstream failure và redeploy nhiều vòng trong staging.
23. Khi incident, thu thập bằng chứng nhẹ trước; không ép heap dump hoặc profiling nặng không có kế hoạch.
24. Chọn một thay đổi mỗi lần, có canary, rollback và chứng minh sau sửa resource trend đã ổn định.

## 30. Tài liệu tham khảo

- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Executor Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Apache Tomcat 10.1 — Memory Leak Protection: https://tomcat.apache.org/tomcat-10.1-doc/memoryleakprotection.html
- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Linux proc PID limits: https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html
- Linux proc PID fd: https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html
- Linux ss manual: https://man7.org/linux/man-pages/man8/ss.8.html
- Linux getrlimit/setrlimit: https://man7.org/linux/man-pages/man2/getrlimit.2.html
- Linux socket TCP states: https://man7.org/linux/man-pages/man7/tcp.7.html
- Linux cgroup v2 (memory, CPU và pids): https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html
- Oracle Java 21 — Native Memory Tracking: https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html
- Java SE — BufferPoolMXBean: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/BufferPoolMXBean.html
- Java SE — java.net.http HttpClient: https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html

Các đường dẫn là điểm bắt đầu tra cứu, không xác nhận môi trường đang chạy bản Tomcat/JDK/kernel tương ứng. Hãy đối chiếu tài liệu đúng nhánh/bản vá, Connector handler (NIO, HTTP/2, TLS), startup wrapper, cgroup v1/v2, container runtime và networking policy trước khi thay bất kỳ thông số nào.

## Kết luận

**File descriptor, socket và native memory là những ngân sách riêng nhưng có thể làm nhau cạn nhanh hơn** trong một JVM Tomcat. Một socket thường cần FD và buffers; một workload nhiều connections có thể tăng cả FD, RSS và kernel memory; một executor tạo thread không giới hạn có thể chạm native/pids limit dù Java heap còn trống. Ngược lại, nhiều TIME_WAIT không tự chứng minh FD leak, và RSS cao không thể kết luận chỉ từ -Xmx.

Khi sự cố xảy ra, hãy xác nhận **đúng tài nguyên đã cạn**, đọc các giới hạn và số liệu thực ở **process, JVM, cgroup, Connector và network**, rồi phân biệt **tải hợp lệ vượt capacity** với **resource leak hoặc connection churn bất thường**. Giải pháp lâu dài là vòng đời đóng tài nguyên đúng, bounded concurrency, timeout, retries có kiểm soát, ngân sách native/FD có headroom và kiểm thử sau lỗi/redeploy. **Tăng limit chỉ có ý nghĩa khi nguyên nhân được hiểu và khả năng CPU/RAM/network đi kèm đã được tính đủ**.
