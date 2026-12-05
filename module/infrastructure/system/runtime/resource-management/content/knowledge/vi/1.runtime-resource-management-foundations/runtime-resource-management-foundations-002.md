# Phân biệt tài nguyên JVM, tiến trình, hệ điều hành và container

## Vì sao phải phân biệt các lớp tài nguyên?

Một ứng dụng Java chạy trong container đồng thời chịu sự quản lý của JVM, tiến trình hệ điều hành, kernel và cơ chế giới hạn tài nguyên của container. Các lớp này có liên hệ với nhau nhưng không đo cùng một phạm vi. Ví dụ, bộ nhớ heap là một phần bộ nhớ của tiến trình; bộ nhớ tiến trình lại chỉ là một phần mức sử dụng bộ nhớ của container; và container tiếp tục chia sẻ máy chủ với những workload khác.

Nếu chỉ nhìn một chỉ số, ta dễ chẩn đoán sai. Heap có thể còn thấp trong khi container đã gần chạm giới hạn bộ nhớ. JVM có thể báo số CPU khả dụng lớn hơn số CPU mà container thực sự được phép sử dụng. Một ứng dụng có thể không tạo thêm đối tượng Java nhưng vẫn cạn file descriptor vì mở quá nhiều socket.

Trong quản lý tài nguyên runtime, cần xác định rõ **tài nguyên thuộc lớp nào, ai cấp phát, ai thu hồi, giới hạn được áp dụng ở đâu và chỉ số đang quan sát đo phạm vi nào**. Cách nhìn này giúp đặt giới hạn heap, thread pool, connection pool và buffer hợp lý; đồng thời tìm đúng nguyên nhân khi ứng dụng nghẽn hoặc rò rỉ tài nguyên.

## 1. Bức tranh phân cấp

Có thể hình dung các lớp tài nguyên theo sơ đồ sau:

```mermaid
flowchart TB
    HOST[Máy chủ và kernel hệ điều hành]
    CG[Cgroup / container: phạm vi tính toán và giới hạn]
    PROC[Tiến trình JVM với một PID]
    JVM[JVM runtime]
    HEAP[Java heap]
    NONHEAP[Metaspace và code cache]
    DIRECT[Direct buffer và vùng nhớ native]
    THREAD[Platform thread, virtual thread và stack]
    OSRES[File descriptor, socket, mapping và tài nguyên tiến trình]
    OTHER[Các tiến trình khác trong container]

    HOST --> CG
    CG --> PROC
    CG --> OTHER
    PROC --> JVM
    PROC --> OSRES
    JVM --> HEAP
    JVM --> NONHEAP
    JVM --> DIRECT
    JVM --> THREAD
```

Sơ đồ thể hiện quan hệ khái niệm, không phải mọi container chỉ có một tiến trình hoặc mọi vùng nhớ đều do JVM quản lý. Một container có thể chạy nhiều tiến trình. Một tiến trình JVM sử dụng cả vùng nhớ do JVM quản lý lẫn tài nguyên do thư viện native và hệ điều hành cấp phát.

| Lớp | Phạm vi quản lý | Ví dụ tài nguyên | Câu hỏi cần trả lời |
|---|---|---|---|
| JVM | Runtime và các thành phần Java trong một JVM | Heap, GC, metaspace, code cache, buffer pool, thread | JVM đang dùng bao nhiêu heap? GC có thường xuyên không? Có quá nhiều thread không? |
| Tiến trình | Một chương trình đang chạy, được hệ điều hành nhận diện bằng PID | Không gian địa chỉ, RSS, CPU time, thread của tiến trình, file descriptor, socket | Tiến trình chiếm bao nhiêu RAM thực? Có bao nhiêu thread và file đang mở? |
| Hệ điều hành | Kernel và toàn bộ workload trên máy chủ | CPU, RAM, page cache, scheduler, file system, socket, giới hạn người dùng | Máy chủ còn tài nguyên không? Workload nào đang tranh chấp? |
| Container | Nhóm tiến trình được cô lập và thường bị giới hạn bằng cgroup | CPU quota, memory limit, PID limit, I/O limit | Container còn bao nhiêu ngân sách trước khi bị throttling hoặc OOM? |

Container không phải một máy ảo có kernel riêng. Trên Linux, container thường dựa vào **namespace** để cô lập góc nhìn về tiến trình, mạng, mount và các tài nguyên khác; **cgroup** để theo dõi và áp giới hạn sử dụng tài nguyên. Các container trên cùng máy chủ vẫn chia sẻ kernel và phần cứng.

## 2. Tài nguyên ở lớp JVM

JVM quản lý vòng đời của nhiều tài nguyên phục vụ thực thi mã Java. Một số tài nguyên được quản lý trực tiếp bởi garbage collector (GC); một số khác nằm ngoài heap hoặc được cấp phát thông qua hệ điều hành.

### 2.1. Java heap

Heap là vùng nhớ dùng để lưu phần lớn object và array được tạo bởi ứng dụng Java. GC theo dõi object còn được tham chiếu và thu hồi vùng nhớ có thể tái sử dụng. Heap có các khái niệm thường gặp:

- **Used**: lượng heap đang được sử dụng tại thời điểm đo.
- **Committed**: lượng heap JVM đã cam kết có thể sử dụng từ hệ điều hành.
- **Max**: giới hạn heap tối đa mà JVM được cấu hình cho phép.

Các tùy chọn `-Xms` và `-Xmx` lần lượt cấu hình heap ban đầu và heap tối đa. Heap tăng cao có thể do lưu lượng tăng, giữ tham chiếu ngoài ý muốn, cache không giới hạn hoặc cấu trúc dữ liệu có vòng đời quá dài. GC có thể thu hồi object không còn được tham chiếu, nhưng không thể giải quyết một cache vẫn giữ object sống.

Ví dụ đọc nhanh một số giá trị heap trong Java:

```java
Runtime runtime = Runtime.getRuntime();

long heapMax = runtime.maxMemory();
long heapCommitted = runtime.totalMemory();
long heapFreeInCommitted = runtime.freeMemory();
long heapUsedApprox = heapCommitted - heapFreeInCommitted;

System.out.printf("Heap used: %d MiB%n", heapUsedApprox / 1024 / 1024);
System.out.printf("Heap committed: %d MiB%n", heapCommitted / 1024 / 1024);
System.out.printf("Heap max: %d MiB%n", heapMax / 1024 / 1024);
```

Các giá trị này mô tả heap của JVM, không phải toàn bộ RAM của tiến trình hay container. Chúng cũng không thay thế các chỉ số GC và biểu đồ theo thời gian.

### 2.2. Non-heap và vùng nhớ ngoài heap

Tên gọi **non-heap** trong các API quản lý bộ nhớ của JVM không đồng nghĩa với toàn bộ bộ nhớ nằm ngoài heap. Non-heap thường bao gồm các vùng như:

- **Metaspace**: metadata của class được nạp. Việc nạp class động hoặc giữ class loader lâu hơn cần thiết có thể làm vùng này tăng.
- **Compressed class space**: vùng liên quan đến metadata class khi cơ chế compressed class pointers được sử dụng.
- **Code cache**: mã máy được JIT compiler tạo ra để tăng tốc thực thi.
- **Bộ nhớ nội bộ khác của JVM**: cấu trúc phục vụ GC, compiler và runtime.

Ngoài ra còn có các vùng nhớ native hoặc off-heap, chẳng hạn:

- Direct buffer được tạo qua `ByteBuffer.allocateDirect()`.
- Bộ nhớ do JNI hoặc thư viện native cấp phát.
- Vùng file được ánh xạ vào không gian địa chỉ qua memory mapping.
- Bộ nhớ cho một số thành phần I/O, TLS, compression hoặc thư viện bên thứ ba.

Các vùng này có cơ chế cấp phát và thu hồi khác nhau. Direct buffer có thể được theo dõi qua `BufferPoolMXBean`; việc giải phóng thường gắn với vòng đời của đối tượng và cơ chế dọn dẹp của JVM, vì vậy không nên giả định bộ nhớ được trả lại ngay khi biến Java ra khỏi scope. Với JNI hoặc thư viện native, ứng dụng có thể phải gọi hàm giải phóng tương ứng một cách tường minh.

### 2.3. Thread và stack

Thread là đơn vị thực thi của ứng dụng. Với **platform thread**, các JVM phổ biến ánh xạ thread Java sang thread do hệ điều hành lập lịch. Mỗi thread có chi phí quản lý và vùng stack riêng; cấu hình `-Xss` ảnh hưởng kích thước stack cho platform thread. Tạo quá nhiều thread có thể làm tăng bộ nhớ native, số thread của tiến trình và áp lực lên scheduler.

**Virtual thread** (có từ Java 21) được JVM lập lịch ở mức người dùng và có thể có số lượng lớn hơn platform thread. Nhiều virtual thread có thể luân phiên chạy trên một nhóm carrier thread. Vì vậy, không nên lấy số virtual thread nhân với `-Xss` để ước lượng bộ nhớ như cách ước lượng platform thread; vẫn cần theo dõi carrier thread, tác vụ bị block và tài nguyên mà mỗi tác vụ giữ.

Thread cũng giữ gián tiếp nhiều tài nguyên khác: request đang xử lý, buffer, kết nối cơ sở dữ liệu, lock hoặc dữ liệu trong `ThreadLocal`. Một thread pool không giới hạn có thể làm tăng đồng thời cả số thread, lượng request đang sống và số kết nối cần dùng.

### 2.4. Tài nguyên JVM sử dụng nhưng không thuộc heap

JVM và ứng dụng Java còn sử dụng file descriptor, socket, kết nối trong connection pool và buffer I/O. Những tài nguyên này thường được hệ điều hành cấp phát hoặc quản lý. JVM cung cấp API để ứng dụng sử dụng chúng, nhưng không có nghĩa GC sẽ tự động giải phóng đúng lúc mọi tài nguyên.

Ví dụ, `InputStream`, `Socket`, `FileChannel` hoặc JDBC `Connection` cần được đóng theo đúng vòng đời. Với tài nguyên triển khai `AutoCloseable`, nên ưu tiên `try-with-resources`:

```java
var path = java.nio.file.Path.of("input.txt");
try (var input = java.nio.file.Files.newInputStream(path)) {
    // Đọc dữ liệu và xử lý trong phạm vi tài nguyên còn mở.
}
```

Connection pool và thread pool cần có kích thước tối đa, hàng đợi có giới hạn và timeout. Nếu chỉ tạo thêm worker hoặc kết nối khi tải tăng, hệ thống có thể chuyển một điểm nghẽn thành nhiều điểm nghẽn khác.

## 3. Tài nguyên ở lớp tiến trình

Tiến trình là một thực thể đang chạy mà hệ điều hành quản lý. Một JVM đang chạy thường tương ứng với một tiến trình có PID. Từ góc nhìn hệ điều hành, tiến trình bao gồm toàn bộ phần thực thi của JVM, thư viện native, thread và các vùng nhớ được ánh xạ vào tiến trình.

### 3.1. Không gian địa chỉ, RSS và bộ nhớ heap

Các công cụ hệ điều hành thường hiển thị nhiều số đo bộ nhớ khác nhau:

- **Virtual size (VSZ/VIRT)**: tổng không gian địa chỉ ảo mà tiến trình đã ánh xạ hoặc dành chỗ. Một vùng được reserve không nhất thiết đã chiếm lượng RAM vật lý tương ứng.
- **Resident Set Size (RSS)**: lượng trang nhớ của tiến trình hiện đang nằm trong RAM. RSS có thể bao gồm heap, vùng native, stack, thư viện và trang file được ánh xạ.
- **Heap used**: lượng object đang sử dụng trong Java heap theo góc nhìn JVM.

Do đó, RSS thường lớn hơn heap used. RSS cũng không phải phép cộng đơn giản của mọi RSS trong hệ thống vì các tiến trình có thể chia sẻ trang nhớ. Khi phân tích container, cần xem thêm số đo cgroup thay vì cộng RSS rồi xem đó là tổng bộ nhớ chính xác.

Một cách đối chiếu hữu ích là:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Heap used tăng cùng RSS | Object sống lâu, cache tăng, lưu lượng hoặc dữ liệu xử lý tăng |
| Heap ổn định nhưng RSS tăng | Direct buffer, metaspace, thread stack, JNI/native allocation, memory mapping hoặc phân mảnh allocator |
| RSS của JVM thấp nhưng bộ nhớ container cao | Tiến trình phụ, sidecar, page cache hoặc shared memory trong cùng cgroup |
| VSZ tăng mạnh nhưng RSS không tăng tương ứng | Vùng nhớ được reserve hoặc mapping nhưng chưa có nhiều trang resident |

### 3.2. CPU, thread và file descriptor

Tiến trình có CPU time, số thread và tập file descriptor riêng. CPU usage của tiến trình phản ánh thời gian CPU mà các thread của tiến trình đã sử dụng trong khoảng đo. Con số này không tự nói lên tiến trình có đang bị giới hạn bởi container hay đang tranh chấp CPU với workload khác.

File descriptor là số nguyên mà tiến trình dùng để tham chiếu file, socket, pipe và một số tài nguyên I/O. Một socket mạng đang mở thường chiếm một file descriptor. Khi ứng dụng không đóng stream hoặc socket, số descriptor có thể tăng cho đến khi chạm giới hạn của tiến trình hoặc hệ thống. Hậu quả có thể là lỗi mở file, tạo socket hoặc chấp nhận kết nối mới.

Trên Linux, giới hạn file descriptor của tiến trình thường chịu ảnh hưởng của `RLIMIT_NOFILE`, có thể xem bằng `ulimit -n` trong shell chạy ứng dụng hoặc công cụ quản trị phù hợp. Giới hạn này khác với giới hạn số process/thread của cgroup.

## 4. Tài nguyên ở lớp hệ điều hành

Kernel quản lý tài nguyên phần cứng và cung cấp các cơ chế để tiến trình sử dụng chúng:

- **CPU và scheduler**: phân phối thời gian chạy giữa các thread có thể chạy được.
- **Bộ nhớ ảo và RAM vật lý**: ánh xạ trang nhớ, thu hồi trang, xử lý page fault và phối hợp với cơ chế OOM.
- **Page cache**: giữ dữ liệu file trong RAM để tăng tốc truy cập. Bộ nhớ cache có thể được thu hồi khi cần, nhưng vẫn có thể được tính vào mức sử dụng bộ nhớ của cgroup.
- **File system và block I/O**: quản lý file, thiết bị lưu trữ và hàng đợi I/O.
- **Network stack**: quản lý socket, buffer mạng, bảng định tuyến và tài nguyên liên quan.
- **Giới hạn tiến trình/người dùng**: ví dụ số file descriptor, số process hoặc giới hạn không gian địa chỉ.

Chỉ số ở cấp máy chủ cho biết tình trạng tổng thể của host. Một host còn nhiều RAM không đảm bảo một container còn nhiều RAM, vì container có thể đã chạm `memory.max`. Tương tự, CPU host có thể còn nhàn rỗi ở mức tổng thể trong khi một container đã chạm quota CPU của chính nó.

Khi điều tra, cần xác định metric lấy từ host hay từ tiến trình. Ví dụ, `free` mô tả bộ nhớ của máy chủ; `ps` mô tả một tiến trình; metric cgroup mô tả nhóm tiến trình bị giới hạn. Ba số đo này trả lời ba câu hỏi khác nhau.

## 5. Tài nguyên ở lớp container

Container gom một hoặc nhiều tiến trình vào một phạm vi cô lập. Trên Linux, cgroup cho phép kernel theo dõi và áp giới hạn cho phạm vi đó. Các giới hạn thường gặp gồm CPU, bộ nhớ, số process/thread và I/O. Đường dẫn cgroup và cách hiển thị chỉ số có thể khác giữa cgroup v1, cgroup v2 và môi trường triển khai.

### 5.1. Giới hạn CPU

CPU request và CPU limit trong Kubernetes có ý nghĩa khác nhau:

- **Request** là lượng CPU dùng để scheduler tính toán khi xếp Pod lên node và là cơ sở cho trọng số chia sẻ CPU trong một số tình huống tranh chấp.
- **Limit** là mức CPU tối đa container được phép sử dụng trong một khoảng thời gian. Khi chạm quota, tiến trình có thể bị throttling dù node vẫn còn CPU nhàn rỗi.

Throttling làm tăng thời gian hoàn thành request và độ trễ. Một ứng dụng có thể có số thread runnable lớn, CPU usage bị chặn ở mức giới hạn và thông lượng không tăng dù tăng số worker. Tăng thread pool trong tình huống này thường làm tăng cạnh tranh và hàng đợi.

JVM hiện đại có hỗ trợ nhận biết giới hạn container, nhưng hành vi phụ thuộc phiên bản JDK, nhà cung cấp, tùy chọn JVM và cấu hình runtime. `Runtime.getRuntime().availableProcessors()` hữu ích để biết JVM đang nhìn thấy bao nhiêu bộ xử lý khả dụng; vẫn cần đối chiếu với CPU request/limit và metric throttling thực tế.

### 5.2. Giới hạn bộ nhớ

Memory limit của container áp dụng lên phạm vi cgroup. Nó không chỉ tính Java heap mà có thể bao gồm bộ nhớ anonymous, page cache, shared memory và mức dùng của các tiến trình khác trong cùng cgroup, tùy cách kernel và cấu hình ghi nhận.

Vì vậy, cấu hình `-Xmx` bằng đúng memory limit thường rất rủi ro. Ngoài heap, JVM còn cần metaspace, code cache, stack, GC structure, direct buffer và native allocation. Bên trong container có thể còn có agent hoặc tiến trình phụ; Pod cũng có thể chứa sidecar ở container khác, và mức dùng của sidecar cần được tính đến khi xem metric cấp Pod. Khi tổng mức dùng vượt giới hạn, kernel có thể kích hoạt OOM trong cgroup và container bị kết thúc; Kubernetes có thể hiển thị trạng thái như `OOMKilled`.

Khi lập ngân sách bộ nhớ, hãy dành phần headroom cho các thành phần ngoài heap và biến động tải. Không có một tỷ lệ heap cố định phù hợp cho mọi ứng dụng: tỷ lệ phụ thuộc số thread, lượng direct buffer, thư viện native, workload, GC và giới hạn container.

### 5.3. Giới hạn process/thread và I/O

Cgroup có thể giới hạn số process và thread được tạo trong nhóm. Trên Linux, thread native cũng tiêu thụ tài nguyên kernel và thường được tính vào giới hạn PID của cgroup. Một ứng dụng tạo quá nhiều platform thread có thể gặp lỗi tạo thread mới dù heap vẫn còn.

I/O cũng có thể bị giới hạn hoặc tranh chấp. Một ứng dụng có thể có CPU và heap còn dư nhưng vẫn chậm do storage latency, giới hạn IOPS/băng thông, network congestion hoặc connection pool cạn. Vì vậy, đánh giá tài nguyên runtime cần nhìn cả CPU, memory, thread, file descriptor, socket, connection pool và buffer.

## 6. Đối chiếu các chỉ số theo lớp

| Câu hỏi | Chỉ số ở JVM | Chỉ số ở tiến trình/OS | Chỉ số ở container |
|---|---|---|---|
| Bộ nhớ Java đang dùng? | Heap used/committed/max, GC | RSS, VSZ, mapping, native memory | Memory current/working set so với memory limit |
| Bộ nhớ ngoài heap có tăng? | Metaspace, code cache, BufferPoolMXBean, NMT nếu bật | RSS, thread stack, mapping, native allocation | Cgroup memory và OOM event |
| Có quá nhiều thread? | ThreadMXBean, số platform/virtual thread | Số thread của PID, trạng thái thread | PID/thread count và giới hạn cgroup |
| CPU có nghẽn? | JFR, CPU time theo thread, GC activity | CPU time, runnable thread, scheduler | CPU quota, throttling và CPU usage |
| Có rò rỉ kết nối/file? | Số connection trong pool, metric ứng dụng | Số FD, socket, trạng thái TCP | Giới hạn PID/FD liên quan và metric mạng của container |
| I/O có chậm? | Thời gian chờ DB, HTTP, file; độ dài hàng đợi | I/O wait, socket và disk stats | I/O throttling hoặc giới hạn tài nguyên lưu trữ |

Điều quan trọng là ghép các số đo có cùng mốc thời gian. So sánh heap lúc 10:00 với RSS lúc 10:10 có thể dẫn đến kết luận sai nếu tải hoặc GC đã thay đổi giữa hai thời điểm.

## 7. Cách quan sát từng lớp

Không có một công cụ đơn lẻ nhìn thấy toàn bộ tài nguyên. Nên kết hợp metric JVM, metric tiến trình và metric container.

### 7.1. Từ JVM

- Dùng `MemoryMXBean` để quan sát heap và non-heap.
- Dùng `BufferPoolMXBean` để theo dõi các buffer pool, bao gồm direct buffer trên các JVM hỗ trợ.
- Dùng `ThreadMXBean` để quan sát số thread và một số thông tin CPU theo thread.
- Theo dõi GC pause, allocation rate, heap after GC và class loading.
- Dùng Java Flight Recorder (JFR) khi cần phân tích CPU, allocation, lock contention, thread và I/O theo sự kiện.
- Có thể bật Native Memory Tracking (NMT) khi khởi động JVM bằng `-XX:NativeMemoryTracking=summary` hoặc `detail`, rồi dùng `jcmd <pid> VM.native_memory summary` để xem phân bổ native memory mà NMT theo dõi. NMT có overhead và không bao quát mọi allocation từ thư viện native bên thứ ba.

Một số lệnh hỗ trợ kiểm tra nhanh:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
jstat -gcutil <pid> 1000
```

Lệnh NMT chỉ cung cấp dữ liệu hữu ích khi NMT đã được bật lúc JVM khởi động. Quyền truy cập `jcmd` cũng cần phù hợp với user và môi trường chạy tiến trình.

### 7.2. Từ tiến trình và hệ điều hành

Trên Linux, có thể dùng các lệnh sau để xem thông tin tiến trình:

```bash
ps -o pid,ppid,rss,vsz,nlwp,pcpu,comm -p <pid>
cat /proc/<pid>/status
ls /proc/<pid>/fd | wc -l
```

`rss` cho biết bộ nhớ resident của tiến trình; `nlwp` thường thể hiện số thread; `/proc/<pid>/status` cung cấp thêm thông tin như `VmRSS` và `Threads`. Danh sách trong `/proc/<pid>/fd` giúp đếm file descriptor đang mở. Có thể dùng `lsof -p <pid>` hoặc `ss` để điều tra file và socket chi tiết hơn nếu công cụ được cài đặt và có đủ quyền.

Các lệnh này quan sát tiến trình trên host hoặc trong namespace mà người chạy lệnh nhìn thấy. Khi chạy bên trong container, PID và góc nhìn file system có thể khác so với host.

### 7.3. Từ container/cgroup

Với cgroup v2 trên Linux, các file sau thường cung cấp thông tin hữu ích khi mount cgroup được hiển thị tại `/sys/fs/cgroup`:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

`memory.current` cho biết lượng bộ nhớ hiện tại của cgroup; `memory.max` là giới hạn, trong đó giá trị `max` biểu thị không đặt giới hạn tại file đó. `cpu.max` thể hiện quota và period; `cpu.stat` có các bộ đếm liên quan đến throttling. `pids.current` và `pids.max` cho biết số PID hiện tại và giới hạn.

Trong Kubernetes, `kubectl top pod` hoặc `kubectl top pod --containers` giúp xem mức sử dụng ở mức Pod hoặc từng container nếu Metrics Server có sẵn. `kubectl describe pod` và sự kiện của Pod hỗ trợ kiểm tra giới hạn, trạng thái restart và nguyên nhân như OOMKilled. Các lệnh cgroup ở trên là ví dụ cho cgroup v2; cần xác định đúng mount/path và phiên bản cgroup của node trước khi tự động hóa việc thu thập.

## 8. Ví dụ chẩn đoán: container bị OOM dù heap chưa đầy

Giả sử một dịch vụ Java chạy trong container có memory limit 1 GiB. Dashboard cho thấy heap used thấp hơn nhiều so với `-Xmx`, nhưng container bị OOMKilled.

Không nên kết luận ngay rằng số liệu heap sai. Hãy kiểm tra theo thứ tự:

1. **Xác nhận phạm vi và thời điểm**: lấy memory current, memory limit và OOM event của đúng container tại thời điểm sự cố. Xác định container có tiến trình phụ hoặc sidecar nào cùng phạm vi đo hay không.
2. **Đối chiếu heap với RSS**: nếu heap thấp nhưng RSS của JVM cao, phần chênh lệch có thể nằm ở metaspace, code cache, direct buffer, thread stack, JNI/native allocation hoặc memory mapping.
3. **Kiểm tra thread và buffer**: xem số platform thread, cấu hình `-Xss`, số direct buffer, mức sử dụng connection pool và các hàng đợi giữ request.
4. **Kiểm tra native memory**: nếu NMT đã được bật, xem phân bổ native memory của JVM. Kết hợp JFR, metric buffer pool và công cụ hệ điều hành để khoanh vùng.
5. **Lập lại ngân sách**: so sánh `-Xmx` với memory limit, đồng thời dành dung lượng cho non-heap, native, stack, page cache, tiến trình phụ và headroom. Điều chỉnh heap hoặc giới hạn các tài nguyên tăng không kiểm soát.

Ví dụ, container có giới hạn 1 GiB nhưng cấu hình `-Xmx` 900 MiB sẽ chỉ còn khoảng 124 MiB danh nghĩa cho tất cả phần còn lại. Đây thường là headroom quá nhỏ cho một JVM thực tế. Con số phù hợp cần được xác định bằng đo đạc dưới tải đại diện, không chỉ bằng phép trừ cấu hình.

## 9. Ví dụ chẩn đoán: CPU host còn dư nhưng ứng dụng vẫn chậm

Một dịch vụ có CPU usage gần chạm mức limit và `cpu.stat` cho thấy throttling tăng. Host vẫn còn CPU nhàn rỗi, nhưng container bị giới hạn quota nên các thread runnable phải chờ lượt được chạy.

Trong trường hợp này, cần đối chiếu CPU limit, throttling, độ dài hàng đợi, thời gian xử lý request và số worker. Nếu tăng thread pool trong khi CPU quota không đổi, số tác vụ cạnh tranh có thể tăng mà thông lượng không cải thiện. Hướng xử lý có thể là giảm công việc CPU trên mỗi request, điều chỉnh mức song song, cải thiện thuật toán hoặc thay đổi CPU limit sau khi đánh giá năng lực node và yêu cầu triển khai.

## 10. Nguyên tắc quản lý vòng đời và giới hạn

Phân biệt đúng lớp tài nguyên giúp đặt kiểm soát ở nơi có hiệu lực:

| Tài nguyên | Kiểm soát trong ứng dụng/JVM | Kiểm soát ở hệ điều hành/container |
|---|---|---|
| Heap | `-Xms`, `-Xmx`, tối ưu cấu trúc dữ liệu và vòng đời object | Memory limit phải đủ chỗ cho toàn bộ tiến trình và phần dùng chung |
| Direct/off-heap | Giới hạn buffer, quản lý vòng đời, giải phóng native allocation đúng API | Theo dõi RSS và cgroup memory; dành headroom ngoài heap |
| Thread | Thread pool hữu hạn, hàng đợi hữu hạn, timeout, backpressure | Theo dõi thread/PID limit và CPU quota |
| File/socket | `try-with-resources`, đóng đúng lúc, giới hạn số kết nối | `RLIMIT_NOFILE`, giới hạn hệ thống và metric socket |
| Connection pool | Max size, acquisition timeout, idle/lifetime timeout | CPU, network, giới hạn kết nối của dịch vụ đích |
| Buffer/cache | Kích thước tối đa, eviction, TTL và chính sách backpressure | Memory limit và theo dõi áp lực bộ nhớ |

Một số nguyên tắc thực hành:

1. **Giới hạn nơi cấp phát**: thread pool, connection pool, queue, cache và buffer cần có mức tối đa phù hợp với ngân sách của container.
2. **Thu hồi theo đúng chủ sở hữu**: đóng socket/file/connection; giải phóng native memory theo API; bỏ tham chiếu không còn cần thiết để GC có thể thu hồi object.
3. **Đặt timeout và backpressure**: không để request chờ vô hạn trong queue hoặc giữ kết nối trong thời gian không cần thiết.
4. **Chừa headroom**: không dùng toàn bộ memory limit cho heap; tính cả non-heap, native, stack, tiến trình phụ và dao động khi tải tăng.
5. **Đo ở nhiều lớp**: ghép metric JVM với RSS, cgroup memory, CPU throttling, thread/PID và I/O để xác định nguyên nhân.
6. **Kiểm tra trong môi trường triển khai thật**: xác minh JDK có nhận biết container, giới hạn CPU/memory thực tế, cgroup version và cách nền tảng thu thập metric.

## 11. Những nhầm lẫn thường gặp

- **“Heap còn trống nghĩa là container còn RAM.”** Sai: heap chỉ là một phần bộ nhớ của JVM; container còn tính các vùng native, tiến trình khác và một số loại cache/bộ nhớ dùng chung.
- **“RSS chính là heap.”** Sai: RSS đo trang nhớ resident của tiến trình, bao gồm nhiều vùng ngoài heap.
- **“Container là một tiến trình.”** Không nhất thiết: container có thể chạy nhiều tiến trình; một Pod trong Kubernetes cũng có thể chứa nhiều container.
- **“Host còn CPU thì container không thể bị nghẽn CPU.”** Sai: container có thể chạm quota và bị throttling trước khi host hết CPU.
- **“GC sẽ đóng file và socket.”** Sai: GC quản lý object Java; tài nguyên hệ điều hành cần được đóng theo hợp đồng API và vòng đời ứng dụng.
- **“Tăng thread luôn làm tăng throughput.”** Sai: thread tiêu thụ tài nguyên và có thể làm tăng tranh chấp CPU, bộ nhớ, kết nối hoặc dịch vụ phụ thuộc.
- **“CPU request là mức CPU tối đa.”** Sai: request phục vụ lập lịch và chia sẻ tài nguyên; limit mới là giới hạn sử dụng được cấu hình cho container.

## Kết luận

JVM quản lý runtime và heap; tiến trình là phạm vi mà hệ điều hành cấp CPU, không gian địa chỉ, thread và file descriptor; kernel quản lý tài nguyên toàn máy; container gom các tiến trình vào phạm vi cô lập và áp giới hạn như CPU, memory, PID hoặc I/O. Các lớp có liên hệ nhưng số đo của chúng không thể thay thế cho nhau.

Khi vận hành ứng dụng Java, hãy luôn đặt mỗi chỉ số vào đúng phạm vi, quản lý vòng đời tài nguyên tại nơi cấp phát và đối chiếu metric JVM với tiến trình, hệ điều hành và container. Đây là nền tảng để đặt giới hạn tải, timeout, pool và buffer phù hợp, đồng thời phân biệt được heap pressure, native memory growth, thread exhaustion, file/socket leak, CPU throttling và container OOM.
