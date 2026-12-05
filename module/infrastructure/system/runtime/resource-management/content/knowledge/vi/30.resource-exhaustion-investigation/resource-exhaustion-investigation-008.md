# Điều tra số descriptor tăng, socket giữ lâu và direct memory tăng

Khi một JVM service chạy lâu, số file descriptor (FD), socket đang mở hoặc direct memory tăng dần, cần xác định resource nào thực sự đang được giữ và thành phần nào sở hữu vòng đời của nó. Ba tín hiệu này có liên quan nhưng không đồng nghĩa: một socket thường tiêu thụ một FD trong process, còn direct memory là vùng native memory được Java quản lý qua các buffer hoặc allocator; chúng có thể cùng tăng vì request bị treo, nhưng cũng có thể tăng độc lập.

Một dashboard chỉ cho thấy open FD tăng, TCP connections tăng hoặc RSS tăng chưa đủ để kết luận có leak. HTTP keep-alive, connection pool, TLS, DNS, file watcher, logging, memory mapping, direct buffer pool và tải tăng đều có thể làm các con số tăng hợp lệ. Cần lấy baseline, phân loại resource, quan sát xu hướng sau khi tải giảm, rồi nối resource với owner và lifecycle cụ thể.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học hướng dẫn người học điều tra ba nhóm dấu hiệu: FD tăng bất thường, socket tồn tại lâu hoặc chuyển sang trạng thái TCP bất thường, và direct/native memory tăng. Trọng tâm là thu thập bằng chứng ở Linux, container và JVM; nhận diện leak so với pooling/cache có chủ đích; sửa đúng vòng đời cấp phát/thu hồi; và kiểm chứng rằng resource trở về mức ổn định sau khi xử lý.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt file descriptor, socket, TCP connection, connection pool lease và request đang chạy.
- Phân biệt FD leak với số socket tăng hợp lệ do traffic hoặc keep-alive.
- Đọc FD của process qua procfs, lsof và process limits.
- Phân loại socket theo TCP state và remote endpoint bằng ss.
- Giải thích CLOSE_WAIT, TIME_WAIT, ESTABLISHED, SYN_SENT và FIN_WAIT.
- Đọc BufferPoolMXBean để theo dõi direct buffer count, memory used và total capacity.
- Phân biệt Java heap, direct buffer memory, native memory, RSS và cgroup memory.
- Dùng Native Memory Tracking (NMT), JFR và JVM diagnostics đúng phạm vi.
- Điều tra DirectByteBuffer, JNI/native allocation và allocator có pooling.
- Kiểm tra ownership, close/release và cancellation trong Java/Netty.
- Thiết kế baseline, giả thuyết, phép đo trước/sau và tiêu chí xác nhận remediation.
- Viết incident runbook để giảm rủi ro khi FD hoặc native memory gần chạm limit.

## 1. Nhìn đúng ba loại resource

### 1.1. File descriptor là handle trong process

Trên Linux, file descriptor là một số nguyên mà process dùng để tham chiếu tới một open file description hoặc resource tương ứng. FD có thể đại diện cho:

- File thường, log file và file tạm.
- TCP/UDP/Unix domain socket.
- Pipe và FIFO.
- Eventfd, epoll và một số kernel object.
- Device hoặc descriptor được thư viện native mở.

FD là tài nguyên theo process và chịu ảnh hưởng của RLIMIT_NOFILE. Một process có thể hết FD dù node vẫn còn nhiều FD khả dụng.

### 1.2. Socket và TCP connection

Socket là endpoint giao tiếp. Một TCP socket đã connect thường có một FD trong process sở hữu nó. Tuy nhiên, số socket không bằng số request:

- HTTP/1.1 keep-alive có thể dùng lại một connection cho nhiều request theo lượt.
- HTTP/2 multiplex nhiều stream trên một TCP connection.
- Một pool có thể giữ socket idle nhưng vẫn mở.
- Một socket listener không tương ứng với một request.
- Socket ở TIME_WAIT thường đã được process đóng; trạng thái này được kernel giữ để bảo vệ TCP lifecycle và không còn là FD đang mở của process.

Vì vậy, số TCP entries trong ss không thể dùng thay cho số open FD của process.

### 1.3. Direct memory và native memory

Direct ByteBuffer có thể giữ vùng memory ngoài Java heap để I/O hiệu quả hơn. Java object đại diện buffer vẫn nằm trong heap, còn phần payload có thể nằm trong native memory.

Các nguồn native memory khác gồm:

- JVM structures, Metaspace và code cache.
- Thread stacks.
- JNI hoặc thư viện native.
- TLS, compression, database driver và networking libraries.
- Memory-mapped file.
- Allocator/pool do framework quản lý.

Direct memory tăng không nhất thiết là Java heap tăng. RSS hoặc cgroup memory tăng cũng không đủ để kết luận direct buffer bị leak.

## 2. Baseline trước khi điều tra

Trước khi restart hoặc thay đổi pool limit, ghi lại cùng một cửa sổ thời gian:

- Thời điểm, PID, container, node và replica.
- Request rate, in-flight requests, goodput và p95/p99 latency.
- Open FD hiện tại và RLIMIT_NOFILE.
- FD theo loại target: socket, file, pipe, anon_inode, deleted file.
- Socket count theo TCP state và remote endpoint.
- Connection pool active, idle, pending acquire và timeout.
- Direct buffer count, memoryUsed và totalCapacity.
- Heap used/committed/max, GC activity và allocation rate.
- Process RSS, container memory.current/working set và memory limit.
- JVM version, startup flags, NMT state và framework allocator metrics.

### 2.1. Lấy mẫu theo thời gian

Một snapshot không chứng minh leak. Lấy nhiều mẫu ở các mốc:

1. Sau startup và warm-up.
2. Sau khi traffic ổn định.
3. Trong peak load.
4. Sau khi traffic giảm và in-flight work đã drain.
5. Sau một khoảng idle đủ dài để pool/cache cleanup hoàn tất.

Nếu resource tăng theo request rồi trở về plateau ổn định, đó có thể là pooling/caching. Nếu nó tăng theo tổng request đã xử lý và không giảm sau khi owner đã kết thúc, cần điều tra retention hoặc leak.

### 2.2. Dùng delta thay vì chỉ nhìn tổng

Với counter hoặc gauge lấy theo thời gian, so sánh:

\[
\Delta FD = FD_{t_2} - FD_{t_1}
\]

\[
\Delta Direct = DirectMemory_{t_2} - DirectMemory_{t_1}
\]

Đặt các delta cạnh traffic, pool activity, GC và thời gian drain. Không so sánh hai mẫu từ các PID khác nhau mà không ghi nhận process restart.

### 2.3. Không làm mất bằng chứng

Restart process thường giải phóng FD và native memory, nhưng cũng xóa bằng chứng ownership. Nếu sự cố cho phép, thu thập:

- FD inventory và socket states.
- JVM metrics và NMT summary.
- Thread dump/JFR nếu cần.
- Pool metrics và log timeout/rejection.
- Container memory và cgroup data.

Sau đó mới restart hoặc scale/recycle theo runbook. Trong tình huống sắp OOM hoặc không nhận được traffic, ưu tiên khôi phục dịch vụ theo quy trình incident của hệ thống.

## 3. Điều tra open file descriptor

### 3.1. Đếm FD của một process

Trên Linux:

~~~bash
PID=12345
ls -1 /proc/$PID/fd | wc -l
cat /proc/$PID/limits
~~~

Mục Open files trong proc limits cho biết soft/hard limit của process. Thay PID bằng process Java trong container hoặc host PID tương ứng.

Nếu open FD tiến gần soft limit, ứng dụng có thể nhận lỗi Too many open files khi mở file hoặc socket mới. Hard limit và cách container runtime đặt ulimit cũng cần được kiểm tra.

Ngoài giới hạn theo process, kiểm tra file handle budget toàn node:

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

file-max là giới hạn file handles toàn hệ thống. file-nr có ba trường: số handle đã cấp phát, số handle tự do trong nhóm đã cấp phát (trên kernel hiện đại thường là 0), và giới hạn tối đa. Đây là phạm vi khác RLIMIT_NOFILE. Nếu node chạm global limit, nhiều process có thể gặp lỗi dù từng process chưa chạm soft limit.

### 3.2. Xem FD đang trỏ tới đâu

~~~bash
ls -l /proc/$PID/fd
lsof -nP -p $PID
~~~

Các symlink trong procfs có thể cho biết:

- Đường dẫn file.
- Socket inode.
- Pipe inode.
- anon_inode hoặc eventpoll.
- File đã bị unlink nhưng process vẫn giữ mở, thường hiển thị deleted.

Lệnh lsof giúp tổng hợp FD theo process, type, device và name. Trên container tối giản có thể chưa cài lsof; procfs vẫn là nguồn kiểm tra cơ bản.

### 3.3. Phân nhóm FD

Không chỉ đếm tổng. Phân loại theo:

| Nhóm | Ví dụ | Hướng kiểm tra |
|---|---|---|
| Regular file | Log, temp file, upload | Stream/reader/writer ownership, rotation |
| Socket | TCP, UDP, Unix socket | Pool, peer state, close lifecycle |
| Pipe | Process pipe, subprocess | Process lifecycle và stream drain |
| anon_inode | eventpoll, eventfd | Selector/event loop/library ownership |
| Deleted file | Log/temp đã unlink | Process còn giữ FD, rotation/reopen |
| Device/other | Device hoặc native handle | Native library và cleanup API |

### 3.4. File deleted nhưng vẫn mở

Xóa file khỏi filesystem không giải phóng dung lượng nếu process vẫn giữ FD mở. lsof có thể hiển thị file name kèm deleted. Đây là nguyên nhân phổ biến khiến disk usage cao dù file không còn xuất hiện trong directory listing.

Kiểm tra:

- Log rotation có yêu cầu process reopen file không?
- Writer có giữ stream cũ sau rotation không?
- Temp file có được close trước khi unlink không?
- Có memory mapping còn sống giữ file mapping không?

Đừng dùng xóa file hoặc restart như cách sửa vòng đời. Sửa owner để đóng descriptor và reopen file đúng thời điểm.

### 3.5. FD count theo thời gian

Theo dõi open FD của cùng PID. Khi process restart, PID có thể thay đổi và count trở về thấp; cần ghép với process start time hoặc container identity để không hiểu nhầm restart là leak đã được khắc phục.

Một FD leak thường có đặc điểm: số open FD tăng theo số operation đã thực hiện và không trở về baseline sau khi operation hoàn tất. Pool socket hoặc file watcher có thể tăng khi tải tăng nhưng dừng ở một plateau có giới hạn.

## 4. Điều tra socket và TCP state

### 4.1. Liệt kê socket

~~~bash
ss -s
ss -tanp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
~~~

ss hiển thị socket state, local/peer address, port, queue và process mapping khi đủ quyền. Với UDP hoặc Unix socket, dùng tùy chọn phù hợp và kiểm tra riêng vì TCP state không áp dụng.

### 4.2. ESTABLISHED

ESTABLISHED là TCP connection đang tồn tại. Nhiều ESTABLISHED connections có thể hợp lệ khi:

- HTTP keep-alive pool giữ connection idle.
- Service có nhiều downstream.
- HTTP/2 dùng một số connection lâu dài với nhiều stream.
- WebSocket hoặc streaming connection cần tồn tại lâu.

Đối chiếu số ESTABLISHED với pool max, active/idle count, remote endpoint, request concurrency và traffic. Nếu số connection tăng vượt pool max hoặc không giảm sau drain, kiểm tra socket creation/close path.

### 4.3. CLOSE_WAIT

CLOSE_WAIT xuất hiện khi peer đã gửi FIN và kernel báo ứng dụng rằng phía bên kia đóng kết nối; local application chưa đóng socket của mình. Một số lượng CLOSE_WAIT lớn kéo dài thường chỉ ra code chưa close socket hoặc chưa hoàn tất cleanup khi peer disconnect.

Kiểm tra:

- HTTP response/body đã được consume hoặc close chưa?
- Client response stream có được đóng trong finally/try-with-resources không?
- Cancellation hoặc timeout có đi tới socket owner không?
- Exception path có bỏ qua close không?
- Pool có giữ lease sau khi request kết thúc không?

CLOSE_WAIT là tín hiệu cần tìm local owner. Tăng timeout hoặc tăng FD limit không giải quyết nguyên nhân.

### 4.4. TIME_WAIT

TIME_WAIT thường xuất hiện ở phía đã chủ động đóng TCP connection. Kernel giữ trạng thái này một khoảng thời gian theo TCP để xử lý segment trễ và bảo đảm an toàn khi tái sử dụng tuple.

TIME_WAIT cao có thể phản ánh connection churn: ứng dụng liên tục mở/đóng outbound socket thay vì reuse pool. Tuy nhiên TIME_WAIT không còn là FD đang mở trong process sau khi close; đừng cộng nó vào open FD count như thể process vẫn giữ socket.

Điều tra:

- Có tạo client/connection pool mới cho mỗi request không?
- Keep-alive có bị tắt hoặc response không được consume?
- Retry có tạo connection mới theo burst không?
- DNS/service discovery thay đổi endpoint liên tục không?
- Ephemeral port range và NAT/conntrack capacity có bị áp lực không?

### 4.5. SYN_SENT và SYN_RECV

SYN_SENT có thể tăng khi client mở nhiều kết nối nhưng handshake chưa hoàn tất. Nguyên nhân có thể là remote endpoint không phản hồi, network path, firewall, connection storm hoặc backlog phía server.

SYN_RECV ở server thể hiện kết nối đang ở giai đoạn bắt tay. Tăng mạnh có thể liên quan đến backlog/traffic burst hoặc network behavior. Đây không phải bằng chứng FD leak riêng của JVM.

### 4.6. FIN_WAIT và LAST_ACK

FIN_WAIT thường liên quan tới TCP close handshake. Nếu tồn tại lâu bất thường, kiểm tra peer behavior, network path và ứng dụng đóng socket. LAST_ACK cho biết endpoint đang chờ ACK cuối cùng sau khi gửi FIN.

Không xử lý các trạng thái này bằng cách kill connection hàng loạt nếu chưa hiểu peer và lifecycle; điều đó có thể làm retry storm hoặc mất request.

### 4.7. Queue và socket memory

ss có thể hiển thị Recv-Q/Send-Q và memory information tùy tùy chọn/kernel. Queue lớn có thể cho biết ứng dụng đọc/ghi chậm hoặc peer không nhận dữ liệu. Socket memory cũng góp vào kernel/container accounting theo môi trường.

Phân biệt:

- Nhiều socket và mỗi socket có ít data.
- Ít socket nhưng Send-Q/Recv-Q lớn.
- Socket giữ lâu do keep-alive hợp lệ.
- Socket bị giữ vì request/body chưa được consume hoặc close.

## 5. Tách FD leak, socket churn và connection pool

| Dấu hiệu | FD leak | Socket churn | Pool giữ connection |
|---|---|---|---|
| Open FD | Tăng và không giảm | Có thể dao động | Tăng tới plateau |
| TIME_WAIT | Không phải dấu hiệu chính | Thường tăng | Thường thấp hơn khi reuse tốt |
| CLOSE_WAIT | Có thể tăng nếu local chưa close | Không nhất thiết | Có thể tăng nếu response lifecycle lỗi |
| Pool metrics | Có thể không khớp với socket | Tạo/close rate cao | Active/idle trong giới hạn |
| Sau khi tải giảm | FD vẫn cao | TIME_WAIT giảm dần theo TCP timeout | Idle pool ổn định hoặc eviction |

Một số pattern:

- FD tăng, socket không tăng: kiểm tra file, pipe, eventfd, deleted file và native library.
- Socket ESTABLISHED tăng cùng pool active: có thể tải/concurrency tăng hợp lệ.
- Socket ESTABLISHED tăng nhưng pool metrics không tăng: tìm client/pool khác, connection bị tạo ngoài pool hoặc metrics thiếu.
- CLOSE_WAIT tăng: tìm response/socket cleanup path.
- TIME_WAIT tăng, open FD không tăng: nghi connection churn hơn là FD leak.
- FD và direct memory cùng tăng: tìm request/stream bị giữ lâu, allocator retention hoặc cleanup bị bỏ sót; không mặc định một leak duy nhất.

## 6. Theo dõi direct buffer bằng JVM metrics

### 6.1. BufferPoolMXBean

JVM cung cấp BufferPoolMXBean cho các buffer pool như direct và mapped. Với pool direct, ba chỉ số hữu ích là:

- count: số buffer trong pool.
- memoryUsed: lượng memory được pool báo cáo đang sử dụng.
- totalCapacity: tổng capacity của các buffer.

Có thể truy cập qua ManagementFactory:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d memoryUsed=%d totalCapacity=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity());
}
~~~

Theo dõi direct và mapped pool riêng. memoryUsed là metric của buffer pool; không phải toàn bộ native memory của process và cũng không nhất thiết bằng RSS.

Theo contract của BufferPoolMXBean, một số giá trị có thể là -1 nếu runtime không cung cấp số liệu tương ứng. Khi export metric, xử lý -1 như unavailable/unknown thay vì ghi thành số memory âm hoặc coi là zero.

### 6.2. Đọc xu hướng

Nếu count và memoryUsed tăng theo traffic rồi dừng ở plateau, allocator có thể đang giữ buffer để tái sử dụng. Nếu memoryUsed tiếp tục tăng qua nhiều chu kỳ tải và không giảm sau drain/cleanup, kiểm tra reference retention, buffer ownership hoặc pool behavior.

totalCapacity và memoryUsed không nhất thiết bằng nhau. Một buffer có thể có capacity lớn nhưng chỉ một phần đang chứa dữ liệu; memory accounting của direct buffer vẫn liên quan allocation capacity, không chỉ số byte payload đang dùng.

### 6.3. JMX và metric export

Có thể expose các thuộc tính BufferPoolMXBean qua JMX hoặc Micrometer/JMX exporter. Ghi rõ đơn vị byte và đặt tên metric nhất quán. Tạo dashboard theo pool name và instance, rồi aggregate theo service.

Không tạo label cardinality cao theo buffer identity hoặc request ID. Các metric count/bytes nên là gauge; nếu muốn đo allocation/free rate, cần instrument riêng thay vì lấy delta của gauge rồi gọi đó là counter.

## 7. Direct memory khác heap và RSS

### 7.1. Java heap

Heap chứa object Java, gồm wrapper như DirectByteBuffer và các object giữ reference tới buffer. Heap dump có thể giúp tìm object graph đang giữ wrapper, nhưng không cho thấy toàn bộ native payload như một mảng byte trên heap.

### 7.2. Direct buffer memory

ByteBuffer.allocateDirect tạo buffer ngoài heap. Wrapper và Cleaner/attachment giữ metadata và vòng đời tham chiếu. Memory có thể được giải phóng khi buffer không còn reachable và cleanup diễn ra, nhưng thời điểm cleanup không đồng bộ với việc method kết thúc.

Không dựa vào System.gc() như một cơ chế quản lý resource. GC có thể không chạy ngay, và việc ép GC không thay thế ownership/close/release rõ ràng.

### 7.3. MaxDirectMemorySize

Flag -XX:MaxDirectMemorySize có thể giới hạn lượng direct buffer memory mà các API/JDK implementation tương ứng quản lý. Kiểm tra JDK cụ thể và giá trị mặc định của runtime; không giả định flag này giới hạn mọi native allocation.

Nó không giới hạn JNI malloc tùy ý, mọi allocator bên thứ ba, toàn bộ Metaspace, thread stack hoặc toàn bộ RSS. Nếu container memory limit quá gần Xmx cộng direct memory cap, process vẫn có thể OOM do các vùng native khác.

### 7.4. RSS và cgroup memory

RSS phản ánh các page resident của process; cgroup memory có thể tính thêm file cache, kernel memory hoặc shared usage tùy phiên bản/configuration. Một số native allocation có thể chưa resident hoặc có accounting khác.

So sánh cùng lúc:

- Heap used/committed.
- Direct buffer memoryUsed.
- Mapped buffer metrics.
- NMT categories.
- Process RSS.
- Cgroup memory.current/working set.

Nếu RSS tăng nhưng heap và direct pool ổn định, mở rộng điều tra sang native library, thread stacks, mmap, allocator pool và page cache.

## 8. Native Memory Tracking

### 8.1. Bật NMT

Native Memory Tracking cần được bật khi JVM khởi động. Ví dụ:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Mức detail cung cấp nhiều thông tin hơn nhưng có thể có overhead cao hơn. Chọn mức theo nhu cầu và đo overhead trong môi trường phù hợp. Không thể bật NMT đầy đủ sau khi JVM đã chạy.

### 8.2. Lấy summary

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

Để so sánh thay đổi, lấy baseline rồi xem diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Chạy baseline tại thời điểm ổn định, sau đó lấy diff trong cùng process sau một khoảng tải/idle đã xác định.

### 8.3. NMT cho biết gì?

NMT phân loại một số vùng memory do JVM theo dõi, ví dụ Java Heap, Class/Metaspace, Thread, Code, GC, Compiler và Internal. Kết quả giúp phát hiện nhóm native JVM tăng và phân biệt với heap.

NMT không phải profiler bao quát mọi malloc của mọi thư viện native bên thứ ba. Không thấy một allocation trong NMT không chứng minh allocation đó không tồn tại.

### 8.4. Kết hợp NMT với BufferPoolMXBean

Nếu direct buffer memory tăng và NMT category liên quan cũng tăng, dùng hai nguồn để đối chiếu xu hướng. Nếu BufferPoolMXBean tăng nhưng NMT không giải thích đầy đủ, có thể do cách tracking hoặc JDK implementation; tiếp tục xem allocator/framework metrics và RSS.

Nếu NMT native categories tăng nhưng direct buffer pool ổn định, điều tra thread stack, class metadata, code cache, GC, JNI hoặc thư viện native.

## 9. JFR, heap dump và các công cụ bổ trợ

### 9.1. Java Flight Recorder

JFR hữu ích để quan sát allocation trên heap, GC, thread activity, socket I/O và các sự kiện JVM theo thời gian. Nó giúp nối workload với hoạt động Java nhưng không thay thế FD inventory hoặc native allocator profiling.

Ví dụ bắt đầu một recording có thời hạn:

~~~bash
jcmd <pid> JFR.start name=resource-investigation settings=profile duration=120s filename=/tmp/resource-investigation.jfr
~~~

Kiểm tra cú pháp và quyền ghi file theo JDK đang chạy. Recording profile có overhead; điều chỉnh duration/settings và dùng trong môi trường cho phép.

### 9.2. Heap dump

Heap dump giúp tìm object đang giữ DirectByteBuffer wrapper, channel, stream hoặc request context. Nó không chứa toàn bộ native memory payload và không cho biết mọi allocation được tạo trực tiếp qua JNI.

Tìm:

- Nhiều DirectByteBuffer wrapper còn reachable.
- Reference chain từ cache, queue, session hoặc request object.
- Attachment/parent buffer giữ vùng backing memory.
- Stream/channel chưa được close và object graph giữ nó.

Heap dump có thể lớn và tạo pause/IO; chỉ lấy theo incident procedure và lưu trữ an toàn.

### 9.3. OS-level profiling

Khi RSS tăng nhưng JVM metrics không giải thích được, dùng công cụ native profiling phù hợp với OS/kernel và quyền vận hành. Có thể xem process maps/smaps, allocator statistics hoặc profiler có khả năng theo dõi native allocations.

Không kết luận từ một lệnh pmap hoặc RSS snapshot. So sánh cùng PID qua thời gian và phân biệt anonymous memory, file-backed mapping, shared pages và thread stacks.

## 10. Điều tra DirectByteBuffer và Java resource lifecycle

### 10.1. allocateDirect

ByteBuffer.allocateDirect cấp phát memory ngoài heap. Nếu code tạo direct buffer liên tục và giữ reference trong collection, queue, cache hoặc callback, memory không thể được thu hồi.

Kiểm tra:

- Có tạo buffer mới cho mỗi request không?
- Có cache buffer nhưng không có eviction/maximum bytes không?
- Có queue giữ ByteBuffer sau khi request kết thúc không?
- Slice/duplicate có giữ backing buffer lớn hơn dự kiến không?
- Có retain reference trong async callback hoặc retry state không?

### 10.2. Channel và stream

FileChannel, SocketChannel, InputStream, OutputStream và HTTP response body cần ownership rõ ràng. Dùng try-with-resources cho resource triển khai AutoCloseable:

~~~java
try (var channel = java.nio.channels.FileChannel.open(path)) {
    // Read or write using the channel.
}
~~~

Đảm bảo close chạy trên cả normal path, exception path và cancellation. Nếu ownership chuyển sang component khác, ghi rõ component nào chịu trách nhiệm đóng.

### 10.3. ByteBuffer không phải AutoCloseable

Direct ByteBuffer chuẩn không cung cấp close() phổ quát như stream/channel. Không giả định try-with-resources sẽ giải phóng backing memory của ByteBuffer. Quản lý bằng reference lifetime, bounded pool hoặc allocator có API release rõ ràng.

Tránh dùng internal/unsupported cleaner API như một giải pháp mặc định. Nếu cần deterministic release, dùng abstraction có contract cleanup được hỗ trợ bởi library/JDK đang dùng.

### 10.4. Slice và duplicate

slice/duplicate tạo view có thể chia sẻ backing memory với buffer gốc. Một view nhỏ có thể giữ toàn bộ allocation lớn sống lâu hơn dự kiến. Nếu lưu view vào cache/queue lâu dài, kiểm tra retention của parent/backing buffer.

### 10.5. Cancellation và timeout

Timeout của request không tự động đóng mọi resource. Khi timeout:

- Dừng nhận thêm input.
- Hủy operation đang chạy nếu API hỗ trợ.
- Đóng response body/channel/socket theo ownership.
- Hủy timer/callback/subscription.
- Release buffer hoặc permit của allocator.
- Không để async continuation giữ reference vô thời hạn.

Kiểm tra cancellation propagation từ HTTP request qua service call, executor và downstream client.

## 11. Netty và allocator có reference counting

Một số framework networking dùng pooled direct memory và reference counting. Khi đó lifecycle khác với ByteBuffer chuẩn.

### 11.1. retain/release

Với reference-counted buffer, mỗi retain tăng reference count và mỗi release tương ứng phải giảm một lần. Khi reference count về zero, allocator có thể tái sử dụng hoặc giải phóng vùng memory.

Kiểm tra:

- Mỗi retain có release tương ứng không?
- Ownership có được chuyển qua pipeline đúng cách không?
- Exception/cancel path có release buffer không?
- Có release hai lần hoặc dùng buffer sau khi release không?
- Async callback có giữ buffer sau khi framework đã release không?

### 11.2. Leak detector

Netty có ResourceLeakDetector với các mức kiểm tra khác nhau. Dùng mức nâng cao trong test/staging hoặc điều tra có kiểm soát; mức chi tiết có thể tăng overhead. Log leak cần được đọc cùng allocation/last access hints và ownership flow.

Không bật chế độ tốn kém trên mọi production instance vô thời hạn nếu chưa đánh giá overhead.

### 11.3. Pooled allocator không đồng nghĩa leak

Pooled allocator có thể giữ memory đã cấp phát để tái sử dụng. RSS/direct memory có thể duy trì ở plateau sau khi traffic giảm thay vì trả ngay về OS. Cần xem allocator active/used/arena/chunk metrics và leak detector trước khi kết luận.

Một pool vẫn phải có giới hạn/eviction phù hợp. Nếu pooled memory tăng không giới hạn theo workload hoặc vượt budget, điều tra pool configuration, fragmentation và allocation pattern.

## 12. JNI và native library

### 12.1. Native allocation không có Java owner rõ

JNI hoặc thư viện native có thể cấp phát qua malloc hoặc allocator riêng. Nếu thiếu free/destroy tương ứng, RSS tăng nhưng heap và direct buffer pool có thể ổn định.

Kiểm tra API lifecycle:

- create/open có cặp destroy/close/free không?
- Object Java có Cleaner/finalizer hoặc explicit close contract không?
- Native handle có được lưu và đóng khi exception không?
- Callback/native thread có giữ object hoặc buffer không?
- Library có cache/pool native memory có giới hạn không?

### 12.2. Cleaner và finalization

Cleaner/finalization là cơ chế fallback cho một số resource, không nên thay thế explicit close. Thời điểm cleanup phụ thuộc GC/implementation và không đảm bảo đáp ứng thời gian thu hồi cần thiết khi tài nguyên khan hiếm.

### 12.3. Native memory ngoài NMT

Nếu NMT không giải thích RSS tăng, kiểm tra native allocator metrics, JNI wrapper, library-specific stats và OS process mappings. Ghi nhận phiên bản thư viện và thay đổi gần nhất để khoanh vùng regression.

## 13. Phân tích tương quan giữa FD, socket và direct memory

### 13.1. Cả ba cùng tăng

Một request/stream có thể đồng thời giữ socket, response body và direct buffer. Nếu consumer chậm hoặc cancellation không propagate, cả FD, socket và direct memory có thể tăng cùng nhau.

Điều tra một request lifecycle:

1. Socket được tạo hoặc lease từ pool.
2. Response/body hoặc stream được mở.
3. Buffer được allocate/retain.
4. Consumer đọc hoặc ghi.
5. Operation hoàn tất, timeout hoặc cancel.
6. Socket/body được close/release.
7. Buffer reference hoặc ref count được giải phóng.

Tìm điểm lifecycle nào bị bỏ qua hoặc chậm bất thường.

### 13.2. FD tăng, direct memory ổn định

Ưu tiên phân loại FD: file, deleted file, pipe, eventfd và socket. Nếu socket không tăng, xem log writer, temp file, file watcher, subprocess hoặc native handles.

### 13.3. Socket tăng, FD tăng, direct memory ổn định

Kiểm tra connection pool creation, keep-alive, CLOSE_WAIT, connection churn và retry. Có thể là pool mới được tạo mỗi request hoặc response body không được consume/close.

### 13.4. Direct memory/RSS tăng, FD ổn định

Kiểm tra direct buffer retention, pooled allocator, JNI/native allocation, mmap và thread stacks. So sánh BufferPoolMXBean với NMT và process mappings.

### 13.5. Heap tăng nhưng direct memory ổn định

Kiểm tra Java object retention, queue/cache, response body wrapper, ByteBuffer wrapper, request context và GC behavior. Heap tăng có thể là nguyên nhân giữ direct buffer wrapper, dù native payload mới là phần memory lớn.

## 14. Quy trình điều tra theo giả thuyết

### Bước 1: xác nhận resource đang chạm giới hạn nào

Xác định process FD soft limit, container memory limit, node pressure, direct memory cap nếu có, và số socket/connection. Ghi mức hiện tại và tốc độ tăng.

### Bước 2: xác định scope

So sánh giữa replicas:

- Một Pod tăng hay mọi Pod đều tăng?
- Chỉ một node/zone hay toàn fleet?
- Chỉ sau rollout/version change hay theo traffic?
- Chỉ một downstream endpoint hay tất cả?

Một Pod khác biệt có thể gợi ý local leak, traffic skew hoặc node issue.

### Bước 3: phân loại resource

FD inventory, TCP state, BufferPoolMXBean và NMT tạo bức tranh ban đầu. Không gộp socket count vào FD count hoặc direct memory vào heap.

### Bước 4: nối resource với owner

Tìm class, pool, client, channel, stream, allocator, JNI library hoặc subsystem chịu trách nhiệm. Dùng thread dump, JFR, heap dump và library metrics tùy giả thuyết.

### Bước 5: kiểm tra lifecycle

Xác định success, exception, timeout, retry, cancellation, shutdown và scale-in path. Kiểm tra resource có được close/release đúng owner không.

### Bước 6: kiểm tra tải và pool policy

Đối chiếu peak traffic, concurrency, pool max, idle timeout, eviction, buffer cache, queue capacity và payload size. Pool hợp lệ cần có upper bound và plateau.

### Bước 7: sửa nhỏ, đo lại

Thay đổi một yếu tố mỗi lần: close path, pool cap, timeout, cancellation, allocator limit hoặc connection reuse. Canary hoặc test tải có kiểm soát trước khi rollout rộng.

### Bước 8: xác nhận recovery

Sau khi tải giảm và work drain:

- Open FD trở về plateau dự kiến.
- CLOSE_WAIT không tiếp tục tích lũy.
- ESTABLISHED connections nằm trong pool/traffic budget.
- TIME_WAIT giảm theo TCP lifecycle.
- Direct buffer memory trở về plateau/allocator baseline hợp lý.
- RSS/cgroup memory không tiếp tục tăng không giải thích được.
- Error rate, p99 và pool wait ổn định.

## 15. Ví dụ: FD tăng và CLOSE_WAIT tăng sau khi gọi HTTP

Giả sử một JVM service có open FD tăng từ 600 lên 3500 trong giờ cao điểm. ss cho thấy CLOSE_WAIT tăng liên tục; connection pool active không tăng tương ứng.

Quy trình:

1. Ghi PID, RLIMIT_NOFILE và inventory FD.
2. Lọc socket của process và nhóm theo peer/state.
3. Xác định phần lớn CLOSE_WAIT thuộc cùng một remote API.
4. Kiểm tra HTTP client code path khi response status lỗi.
5. Phát hiện error path đọc headers rồi bỏ qua close response body.
6. Sửa ownership bằng try-with-resources hoặc API close phù hợp.
7. Chạy test success, non-2xx, timeout, retry và cancellation.
8. Theo dõi CLOSE_WAIT và open FD trong soak test.

Nếu CLOSE_WAIT ngừng tăng và FD ổn định sau drain, giả thuyết được hỗ trợ. Không chỉ tăng ulimit hoặc recycle Pod rồi kết luận đã sửa.

## 16. Ví dụ: TIME_WAIT cao nhưng open FD ổn định

Một service tạo nhiều outbound TCP connections tới một endpoint. Open FD không tăng dài hạn, nhưng TIME_WAIT tăng mạnh và ephemeral ports/NAT chịu áp lực.

Kiểm tra:

- HTTP client/pool có được tạo lại theo request không?
- Keep-alive có bị tắt bởi client/proxy/server không?
- Retry có tạo connection mới không?
- Response body có được consume để connection reuse không?
- DNS hoặc endpoint rotation có làm pool churn không?

Giải pháp thường là reuse client/pool, đóng response đúng cách, điều chỉnh keep-alive/lifetime và giới hạn connection creation rate. Kiểm chứng bằng số connection mới/giây, TIME_WAIT trend, latency và remote errors.

## 17. Ví dụ: direct memory tăng nhưng heap ổn định

Giả sử heap used sau GC vẫn gần 1 GiB, nhưng BufferPoolMXBean direct memory tăng từ 300 MiB lên 2,5 GiB và container RSS tăng tương ứng.

Quy trình:

1. Ghi count, memoryUsed và totalCapacity của direct pool.
2. Xem allocator/framework metrics nếu có.
3. Dùng NMT baseline/diff để kiểm tra JVM native categories.
4. Lấy heap dump có kiểm soát để tìm DirectByteBuffer wrappers còn reachable.
5. Truy ngược reference chain tới queue, cache hoặc async callback.
6. Kiểm tra buffer có được release/evict khi task cancel hoặc kết thúc không.
7. Thử tải cố định rồi idle để xem direct memory có plateau hay tiếp tục tăng.
8. Đặt byte budget và giới hạn pending work để bảo vệ container.

Nếu direct pool memory tăng nhưng số wrapper reachable không giải thích được, kiểm tra pooled allocator, Cleaner timing, native library và cách JDK báo cáo. Không kết luận chỉ từ heap dump.

## 18. Công cụ và lệnh điều tra tham khảo

| Mục tiêu | Công cụ | Câu hỏi |
|---|---|---|
| Đếm FD | procfs, lsof | Process giữ bao nhiêu FD và loại gì? |
| FD limit | /proc/PID/limits, ulimit | Soft/hard limit là bao nhiêu? |
| TCP states | ss | ESTABLISHED/CLOSE_WAIT/TIME_WAIT tăng ở peer nào? |
| Socket summary | ss -s | Tổng TCP/UDP và state trend ra sao? |
| Direct buffers | BufferPoolMXBean/JMX | Direct/mapped count và bytes tăng thế nào? |
| JVM native | jcmd VM.native_memory | Native category nào tăng? |
| JVM events | JFR | GC, allocation, thread và socket activity có gì bất thường? |
| Object retention | Heap dump | Object/reference nào giữ wrapper hoặc stream? |
| Container memory | cgroup metrics | RSS/working set có gần limit không? |
| Native mapping | proc maps/smaps, native profiler | Anonymous/file-backed mappings nào tăng? |

### 18.1. Lệnh Linux mẫu

~~~bash
PID=12345

cat /proc/$PID/limits
ls -1 /proc/$PID/fd | wc -l
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
lsof -nP -p $PID
ss -s
ss -tanp
ss -tan state close-wait
ss -tan state time-wait
jcmd $PID VM.native_memory summary scale=MB
~~~

Các lệnh có thể cần quyền cùng user hoặc quyền root. Trên container, PID namespace và mount namespace có thể làm đường dẫn khác với host. Chạy trong đúng namespace hoặc dùng host PID đã xác minh.

## 19. Cách đặt alert và dashboard

Theo dõi đồng thời:

- Open FD / soft limit và tốc độ tăng FD.
- FD theo type và deleted-open file count.
- Socket count theo state và remote endpoint.
- CLOSE_WAIT count và tuổi của socket nếu có thể quan sát.
- Connection pool active/idle/pending/acquire timeout.
- Connection creation/close rate.
- Direct buffer count, memoryUsed và totalCapacity.
- Mapped buffer metrics.
- Heap after GC, allocation rate, GC pause.
- NMT categories khi đã bật.
- RSS, cgroup memory.current/working set và memory limit.

### 19.1. Alert theo tỷ lệ

Ví dụ:

\[
FD_{\text{utilization}} =
\frac{FD_{\text{open}}}{FD_{\text{soft limit}}}
\]

Alert cần tính cả headroom và tốc độ tăng. Một process còn 30% FD headroom nhưng tăng 500 FD mỗi phút có thể sắp chạm limit.

### 19.2. Alert theo tốc độ và plateau

Không alert chỉ vì direct memory hoặc socket count lớn. Một pool có thể có baseline cao nhưng ổn định. Alert hữu ích hơn khi:

- Resource tăng liên tục trong cửa sổ đủ dài.
- Resource không giảm sau khi traffic giảm và work drain.
- CLOSE_WAIT tăng kéo dài.
- FD utilization gần limit.
- Direct memory tiến gần cap hoặc container memory limit.
- Pool pending/acquire timeout tăng cùng resource growth.

### 19.3. Aggregate và per-instance

Dashboard cần tổng fleet và drill-down per Pod. Aggregate có thể che một replica leak nếu replica khác thấp; per-Pod chart giúp tìm outlier. Ghi thêm restart count/PID start time để tách reset do restart khỏi recovery thật.

## 20. Biện pháp phòng ngừa

### 20.1. Ownership rõ

Mỗi file, stream, channel, socket và response body có một owner chịu trách nhiệm đóng. Ownership chuyển giao phải rõ và có test cho exception/cancel path.

### 20.2. Bounded pool và cache

Đặt max size, max bytes, idle timeout, lifetime, eviction và backpressure cho pool/cache. Không giữ connection hoặc direct buffer vô hạn chỉ để tránh allocation.

### 20.3. Reuse client và connection

Tái sử dụng HTTP client, database pool và channel phù hợp với framework. Tránh tạo client/pool theo request. Dùng keep-alive khi đúng với server/proxy policy.

### 20.4. Timeout và cancellation

Đặt connect, read, response, acquire và overall deadline phù hợp. Cancellation phải đi tới stream/socket/buffer owner và release resource. Timeout chỉ dừng chờ ở caller nếu không propagate.

### 20.5. Byte-based backpressure

Giới hạn tổng pending bytes, không chỉ số task. Dùng weighted semaphore hoặc allocator budget cho payload lớn và streaming. Hủy hoặc từ chối công việc mới khi đã chạm budget.

### 20.6. Direct memory budget

Theo dõi direct buffer pool, đặt MaxDirectMemorySize khi phù hợp, giới hạn allocator/queue và giữ headroom cho native memory khác. Đừng đặt direct cap bằng toàn bộ container memory còn trống.

### 20.7. Test soak và lifecycle

Test dài hạn với traffic ổn định, spike, timeout, remote disconnect, cancellation, retry và graceful shutdown. Theo dõi FD, socket state, direct memory và RSS qua nhiều chu kỳ tải.

## 21. Incident runbook

**1. Xác định mức độ.** FD gần limit, container gần OOM, request fail hoặc connection storm? Nếu cần, giảm traffic/scale theo policy đã phê duyệt.

**2. Giữ bằng chứng.** Ghi PID, limits, FD inventory, ss output, BufferPoolMXBean, NMT, RSS và pool metrics.

**3. Phân loại.** FD loại gì, socket state nào, direct/native pool nào đang tăng?

**4. Khoanh vùng.** Một Pod, một node, một remote peer hay toàn fleet?

**5. Lập giả thuyết.** Leak ownership, pool không bounded, churn, cancellation không propagate, native allocator hoặc traffic skew.

**6. Thực hiện mitigation an toàn.** Giảm concurrency, đóng/drain đúng cách, giới hạn admission hoặc recycle theo incident procedure nếu cần.

**7. Sửa nguyên nhân.** Bổ sung close/release, sửa ownership, reuse pool, giới hạn bytes/connections hoặc sửa native lifecycle.

**8. Kiểm chứng.** Chạy test success/error/timeout/cancel/peer disconnect và soak; xác nhận resource plateau và không tiếp tục tăng.

**9. Cập nhật vận hành.** Dashboard, alert, capacity budget, regression test và runbook.

## 22. Những nhầm lẫn thường gặp

- **Mọi FD tăng đều là socket leak:** FD có thể là file, pipe, eventfd hoặc native handle.
- **TIME_WAIT là FD leak:** TIME_WAIT thường tồn tại sau khi process đã close socket.
- **CLOSE_WAIT do peer chưa đóng:** peer đã gửi FIN; local application chưa đóng phần socket của mình.
- **ESTABLISHED luôn là leak:** keep-alive, HTTP/2, WebSocket và pool có thể giữ connection hợp lệ.
- **Socket count bằng request count:** multiplexing và pooling làm quan hệ này khác nhau.
- **Heap ổn định nghĩa là memory ổn định:** direct/native, mmap và thread stack có thể tăng.
- **RSS tăng chứng minh direct buffer leak:** RSS còn gồm nhiều vùng memory khác.
- **NMT bao phủ mọi native allocation:** thư viện native bên thứ ba có thể nằm ngoài phạm vi tracking.
- **System.gc giải phóng direct memory ngay:** cleanup không phải API lifecycle xác định.
- **ByteBuffer chuẩn có close:** DirectByteBuffer không có close contract phổ quát.
- **Pooled memory không trả OS là leak:** allocator có thể giữ pool để tái sử dụng; cần kiểm tra plateau và bound.
- **Timeout tự đóng socket:** cancellation phải được truyền tới owner.
- **Tăng ulimit là sửa leak:** nó chỉ tăng ngưỡng và trì hoãn sự cố nếu resource vẫn tích lũy.
- **Restart xác nhận đã sửa:** restart chỉ reset process state; cần soak test sau remediation.

## 23. Checklist điều tra

- [ ] Đã ghi PID, container, node, start time và resource limits.
- [ ] Đã lấy nhiều mẫu cùng một process qua các giai đoạn tải.
- [ ] Đã đếm FD và phân loại socket/file/pipe/anon_inode/deleted file.
- [ ] Đã đọc RLIMIT_NOFILE và open FD headroom.
- [ ] Đã phân loại TCP state và remote endpoint.
- [ ] Đã phân biệt CLOSE_WAIT với TIME_WAIT.
- [ ] Đã đối chiếu socket count với connection pool metrics.
- [ ] Đã đọc direct/mapped BufferPoolMXBean metrics.
- [ ] Đã đối chiếu heap, NMT, RSS và cgroup memory.
- [ ] Đã kiểm tra allocator/JNI/native library nếu NMT không giải thích.
- [ ] Đã kiểm tra Java resource ownership ở success/error/timeout/cancel path.
- [ ] Đã kiểm tra Netty refCnt/retain/release nếu framework dùng reference counting.
- [ ] Đã thu thập bằng chứng trước restart khi điều kiện cho phép.
- [ ] Đã sửa một nguyên nhân có thể kiểm chứng.
- [ ] Đã chạy soak test và xác nhận FD/socket/direct memory đạt plateau.
- [ ] Đã bổ sung dashboard, alert và regression coverage.

Điều tra resource tăng bất thường phải tách FD, socket state và direct/native memory thành các phép đo riêng. FD leak được chứng minh bằng handle tăng không được đóng; socket churn được nhận diện qua tốc độ tạo/đóng và TIME_WAIT; socket chưa được local app đóng thường thể hiện qua CLOSE_WAIT; direct buffer retention được kiểm tra bằng BufferPoolMXBean và ownership/reference path. Kết hợp procfs/lsof/ss với JVM metrics, NMT, JFR và test lifecycle giúp tìm đúng owner, sửa đúng đường cleanup và xác nhận resource ổn định sau khi tải drain.
