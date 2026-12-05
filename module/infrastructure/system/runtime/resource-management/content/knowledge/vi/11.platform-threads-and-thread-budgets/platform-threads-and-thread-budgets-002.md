# Chi phí stack và tài nguyên native cho mỗi thread

Một platform thread trong Java không chỉ là một đối tượng Thread trên heap. Trên các JVM phổ biến, mỗi platform thread thường gắn với một native thread của hệ điều hành. Native thread cần stack riêng, cấu trúc quản lý trong runtime và kernel, thread-local storage, trạng thái scheduler cùng các tài nguyên phụ trợ. Khi ứng dụng tạo hàng nghìn thread, chi phí có thể tăng đáng kể dù heap used vẫn thấp.

Stack của thread thường được reserve một vùng địa chỉ ảo theo kích thước cấu hình, nhưng không phải toàn bộ vùng đó luôn resident trong RAM. Phần stack đã được chạm tới, native metadata, guard pages, cấu trúc kernel và các vùng runtime mới quyết định tổng chi phí thực tế. Vì vậy, không thể lấy số thread nhân với -Xss rồi coi kết quả là RSS chính xác.

Bài học này giải thích chi phí của platform thread, cách đo stack reservation và native memory, giới hạn tạo thread ở Linux/container, cách đặt ngân sách thread và sự khác biệt với virtual thread.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, mục tiêu là kiểm soát số thread và bộ nhớ đi kèm, tránh cạn native memory hoặc PID limit, đồng thời chọn concurrency phù hợp với CPU, I/O và các pool tài nguyên khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt Java Thread, platform thread và native OS thread.
- Giải thích stack reservation, committed stack và resident stack pages.
- Nhận diện các thành phần native/kernel khác ngoài stack cho mỗi thread.
- Ước lượng ngân sách stack theo số platform thread và -Xss.
- Đo thread count, native memory và RSS bằng JVM/Linux/cgroup tools.
- Chẩn đoán lỗi không tạo được native thread và giới hạn PID.
- Thiết kế thread pool, queue và concurrency budget có giới hạn.
- So sánh chi phí platform thread với virtual thread.
- Phát hiện thread leak và đánh giá tác động của ThreadLocal.

## 1. Java thread và native thread

Java cung cấp abstraction java.lang.Thread, nhưng cách ánh xạ xuống hệ điều hành phụ thuộc loại thread và JVM.

### 1.1. Platform thread

Platform thread là loại thread truyền thống của Java. Trên HotSpot/Linux, một platform thread thường ánh xạ một-một với native thread do hệ điều hành quản lý. Khi platform thread chạy, OS scheduler lập lịch native thread trên CPU.

Một platform thread thường có:

- Java Thread object và các metadata liên quan trên heap.
- Native thread handle và cấu trúc quản lý trong JVM.
- Native stack cho lời gọi Java/JNI/native.
- Thread-local storage và dữ liệu runtime.
- Kernel task/thread structure, scheduling state và accounting.
- Stack guard pages hoặc vùng bảo vệ theo implementation.

Không phải mọi thành phần trên đều có một kích thước cố định. Chi phí thay đổi theo OS, kiến trúc, JVM, JDK, thư viện native, kích thước stack và số trang thực sự được chạm tới.

### 1.2. Java object không phải toàn bộ thread

Đối tượng Thread nằm trên Java heap nhưng chỉ là một phần đại diện của thread. Khi gọi start(), JVM và OS cần tạo execution context native. Do đó:

- Heap có thể còn nhiều chỗ nhưng native thread creation vẫn thất bại.
- GC không thể thay thế việc kết thúc thread và giải phóng tài nguyên native.
- Giữ tham chiếu tới Thread object và giữ native thread đang chạy là hai vấn đề khác nhau.
- Một thread đã kết thúc có thể vẫn còn đối tượng Java được tham chiếu, nhưng stack/native execution resources của nó được giải phóng theo vòng đời runtime.

### 1.3. Virtual thread

Virtual thread là abstraction thread nhẹ được JVM lập lịch trên một nhóm carrier platform threads. Nhiều virtual thread có thể luân phiên chạy trên một số ít native threads.

Virtual thread không cần một native OS thread và một native stack đầy đủ riêng cho toàn bộ vòng đời. Stack continuation của nó được lưu trong các heap chunk và có thể tăng/giảm theo nhu cầu. Khi virtual thread park ở thao tác hỗ trợ unmount, carrier thread có thể được dùng để chạy virtual thread khác.

Virtual thread làm thay đổi mô hình chi phí theo thread, nhưng không loại bỏ chi phí của dữ liệu được giữ bởi mỗi tác vụ, ThreadLocal, socket, file descriptor, connection lease hay các thao tác native đang chạy.

## 2. Stack của platform thread

Mỗi platform thread cần vùng stack để lưu frame của phương thức, biến cục bộ, thông tin trả về, tham số và dữ liệu phục vụ lời gọi native. Stack thường được cấp phát theo cơ chế tăng trưởng trong một vùng giới hạn.

### 2.1. Stack size và -Xss

Với HotSpot, tùy chọn -Xss cấu hình kích thước stack cho Java thread. Ví dụ:

~~~shell
java -Xss1m -jar service.jar
~~~

Lệnh minh họa cấu hình stack danh nghĩa 1 MiB cho mỗi Java platform thread trên môi trường hỗ trợ. Giá trị mặc định phụ thuộc nền tảng/JVM; hãy kiểm tra tài liệu và cấu hình thực tế của JDK đang chạy.

Stack quá nhỏ có thể gây StackOverflowError, đặc biệt khi có call depth lớn, recursion hoặc frame native đáng kể. Stack quá lớn làm tăng vùng địa chỉ ảo cần reserve cho mỗi thread và có thể làm giới hạn số thread đạt được thấp hơn.

Không nên giảm -Xss chỉ để tăng thread count trước khi kiểm thử call depth, thư viện, JNI và các đường gọi hiếm. Một cấu hình stack phù hợp cần đáp ứng workload thực tế và có headroom.

### 2.2. Reserved, committed và resident stack

Ba khái niệm cần tách biệt:

- **Reserved stack:** vùng địa chỉ ảo được dành cho stack theo kích thước và implementation.
- **Committed stack:** phần vùng stack mà runtime/OS đã làm sẵn sàng cho việc sử dụng theo cơ chế quản lý bộ nhớ.
- **Resident stack:** các trang stack hiện đang nằm trong RAM.

Thread có thể reserve một vùng stack lớn nhưng chỉ chạm một phần nhỏ. Demand paging khiến RSS thường thấp hơn tổng stack reservation. Khi call depth tăng, thread chạm thêm trang và resident memory có thể tăng.

Guard pages được dùng để phát hiện hoặc ngăn stack vượt giới hạn. Các trang bảo vệ thường không phải phần dữ liệu stack resident có thể sử dụng; đừng cộng chúng như dung lượng stack đang hoạt động.

### 2.3. Công thức ước lượng reservation

Ước lượng sơ bộ tổng stack reservation của N platform threads:

**Stack reservation ≈ N × stack size cấu hình**

Ví dụ, nếu có 800 platform threads và stack size danh nghĩa là 1 MiB:

800 × 1 MiB = **800 MiB virtual address reservation**.

Đây là ước lượng vùng địa chỉ stack, không phải 800 MiB RSS. RSS stack thực tế phụ thuộc số trang mỗi thread đã chạm, stack growth, OS/JVM implementation và hoạt động của thread.

Nếu giảm stack size xuống 512 KiB, reservation danh nghĩa theo mô hình giảm còn khoảng 400 MiB. Tuy nhiên, thay đổi chỉ an toàn khi mọi đường gọi vẫn nằm trong giới hạn stack mới.

### 2.4. Resident stack không giống reservation

Giả sử 800 thread đều reserve 1 MiB nhưng mỗi thread chỉ chạm trung bình 96 KiB stack pages. Phần resident stack ước lượng có thể gần:

800 × 96 KiB = **75 MiB**.

Con số thực tế có thể khác do page granularity, guard pages, native frames, stack growth và cách kernel báo cáo. Ví dụ này chỉ minh họa vì sao không thể dùng tổng -Xss để dự đoán RSS.

## 3. Những tài nguyên native khác cho mỗi platform thread

Stack là thành phần dễ thấy nhất nhưng không phải chi phí duy nhất.

| Thành phần | Vai trò | Ảnh hưởng bộ nhớ |
|---|---|---|
| Native thread structure | Đại diện thread trong JVM/OS | Native memory và kernel memory |
| Thread-local storage | Lưu dữ liệu theo native thread | Metadata và các giá trị được gắn với thread |
| JVM thread metadata | Trạng thái, liên kết runtime, monitor và dữ liệu nội bộ | Native memory/heap tùy thành phần |
| Kernel task structure | Scheduling, accounting, signal và trạng thái OS | Kernel memory |
| Stack mapping | Stack cho Java/native frames | Virtual reservation và resident pages |
| Guard pages | Phát hiện stack overflow | Vùng địa chỉ bảo vệ |
| Per-thread buffers | Buffer do thư viện hoặc runtime gắn với thread | Native hoặc heap memory |

Không có một con số byte cố định áp dụng cho mọi thread. Ví dụ, thread chạy TLS/network, JDBC driver hoặc thư viện native có thể giữ thêm buffer và ThreadLocal; một thread worker idle có thể giữ ít dữ liệu hơn nhưng vẫn giữ stack và cấu trúc native.

### 3.1. ThreadLocal và dữ liệu theo thread

ThreadLocal lưu giá trị gắn với thread. Với platform thread pool, giá trị có thể tồn tại suốt thời gian worker sống, kể cả giữa các request. Nếu value giữ buffer lớn, security context hoặc object graph, mỗi worker có thể giữ một bản sao.

Ví dụ, 500 worker cùng giữ một buffer 256 KiB sẽ giữ khoảng:

500 × 256 KiB = **125 MiB**.

Đây là bộ nhớ của các value, chưa bao gồm overhead của map, key và thread. Hãy xóa hoặc thay thế ThreadLocal value đúng vòng đời, đặc biệt trong thread pool dùng chung giữa nhiều request.

### 3.2. Native library và JNI

Native code có thể tạo thêm buffer, handle, TLS state hoặc cấu trúc riêng cho từng thread. Một số thư viện yêu cầu attach native thread vào JVM; vòng đời attach/detach phải được quản lý đúng. Thread do native code tạo không được bỏ quên việc detach khi kết thúc theo hợp đồng JNI.

Native allocation không nhất thiết xuất hiện trong Java heap hoặc được NMT theo dõi đầy đủ. Khi RSS tăng nhưng heap ổn định, cần đối chiếu OS metrics và profiler native phù hợp.

### 3.3. Kernel memory và PID accounting

Mỗi native thread thường được kernel quản lý như một task có PID/TID và scheduling state. Kernel cần memory cho task metadata, stack/kernel structures và accounting. Các chi phí này không nằm trong Java heap; một phần có thể được tính vào cgroup memory tùy kernel/configuration.

Thread count còn tiêu thụ PID/task budget. Vì vậy, giới hạn thread có thể đến từ cgroup pids.max hoặc giới hạn hệ điều hành trước khi container hết heap.

## 4. Ngân sách bộ nhớ theo số platform thread

Phải lập hai ngân sách riêng vì virtual reservation và resident memory là hai góc nhìn khác nhau, không được cộng chúng vào cùng một tổng:

**Virtual address budget ≈ N × stack reservation per platform thread + các mapping ảo khác**

**Resident memory budget ≈ Σ resident stack pages + native per-thread structures + per-thread data + phần kernel memory được charge**

Virtual address budget giúp dự đoán áp lực không gian địa chỉ và một số giới hạn mapping. Resident memory budget gần hơn với RAM thực tế và container charge; cần đo thay vì giả định một hệ số chung. Stack pages có thể nằm trong cả vùng reservation và resident view, vì vậy không cộng hai đại lượng đó với nhau.

### 4.1. Ví dụ ngân sách

Giả sử dịch vụ có:

- 600 platform threads.
- Stack size cấu hình 1 MiB.
- Resident stack trung bình đo được khoảng 120 KiB/thread.
- ThreadLocal/buffer và dữ liệu phụ trợ trung bình 80 KiB/thread.

Ước lượng:

| Khoản | Phép tính | Dung lượng |
|---|---:|---:|
| Stack reservation | 600 × 1 MiB | 600 MiB virtual |
| Resident stack | 600 × 120 KiB | 70,3 MiB |
| Per-thread data | 600 × 80 KiB | 46,9 MiB |

Ngoài các khoản trên còn có native thread structures, kernel memory, JVM metadata và các buffer không được tính trong giả định. Bảng này không phải công thức suy ra RSS chính xác; dùng để lập giả thuyết rồi đo lại bằng NMT và OS tools.

### 4.2. Thread budget phải nằm trong container budget

Container memory budget cần tính:

- Java heap.
- Metaspace và code cache.
- Platform thread stacks và native thread overhead.
- Direct buffers và JNI/native allocations.
- GC/JIT/runtime structures.
- File-backed pages, page cache và kernel memory được charge.
- Sidecar/process phụ.
- Headroom cho burst, rollout và biến động tải.

Tăng -Xss, thread count hoặc ThreadLocal footprint có thể đẩy container tới memory limit dù heap không thay đổi. Cần đo memory.current/RSS cùng thread metrics.

## 5. Giới hạn tạo thread ở Linux và container

Tạo native thread cần cả tài nguyên bộ nhớ và quota hệ điều hành. Khi chạm giới hạn, Thread.start() có thể thất bại dù Java heap vẫn còn nhiều chỗ.

### 5.1. Lỗi thường gặp

Các biểu hiện có thể gồm:

- java.lang.OutOfMemoryError: unable to create native thread.
- JVM log lỗi pthread_create hoặc lỗi hệ thống như EAGAIN.
- Thread pool không thể tạo worker mới.
- Process không tạo được task/thread dù CPU còn thấp.

EAGAIN có thể liên quan giới hạn số process/thread của user, PID limit, giới hạn hệ thống hoặc không đủ tài nguyên để tạo stack/native structures. Không nên kết luận nguyên nhân chỉ từ thông báo Java.

### 5.2. Giới hạn hệ điều hành

Các giới hạn Linux cần kiểm tra:

- RLIMIT_NPROC, thường quan sát qua ulimit -u, giới hạn số process/task của user theo chính sách hệ thống.
- RLIMIT_AS, thường quan sát qua ulimit -v, giới hạn virtual address space của process trên hệ thống áp dụng giới hạn này; stack reservation mới có thể thất bại dù RSS còn thấp.
- /proc/sys/kernel/threads-max, giới hạn tổng số thread trên host.
- pid_max, không gian PID khả dụng.
- Giới hạn tài nguyên và memory của container.
- Khả năng cấp phát stack/native memory.

Tên và hành vi cụ thể phụ thuộc kernel, namespace và cấu hình hệ thống.

### 5.3. Cgroup PID controller

Trong cgroup v2:

- pids.current cho biết số task hiện tại được tính trong cgroup.
- pids.max đặt giới hạn task tối đa; giá trị max biểu thị không giới hạn ở cấp đó.
- pids.events có thể cho biết số lần fork/thread creation bị từ chối do PID limit.

Ví dụ:

~~~shell
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
~~~

Đường dẫn thực tế có thể lồng theo pod/container. Với cgroup v1, PID controller có đường dẫn và cách mount khác.

### 5.4. Thread count của process

Trên Linux, có thể xem:

~~~shell
grep Threads /proc/PID/status
ls /proc/PID/task
ps -o pid,nlwp,cmd -p PID
~~~

Threads/NLWP cho biết số thread của process tại thời điểm lấy mẫu. /proc/PID/task chứa thư mục theo từng TID. Các số này bao gồm JVM internal threads và native threads trong process, không chỉ worker thread do ứng dụng tạo.

## 6. Đo stack và native thread memory

Cần kết hợp metric từ JVM và hệ điều hành. Không có một nguồn duy nhất bao phủ mọi thành phần.

### 6.1. ThreadMXBean

java.lang.management.ThreadMXBean cung cấp các chỉ số như:

- getThreadCount(): số platform threads đang sống được MXBean quản lý.
- getPeakThreadCount(): số thread sống lớn nhất kể từ khi JVM bắt đầu hoặc peak được reset.
- getTotalStartedThreadCount(): tổng số platform thread đã được tạo.
- getDaemonThreadCount(): số daemon thread đang sống.

Các chỉ số này hữu ích để phát hiện thread count tăng và churn tạo thread. ThreadMXBean truyền thống không phải công cụ đếm toàn bộ virtual threads; cần dùng công cụ phù hợp với JDK và loại thread đang điều tra.

### 6.2. Native Memory Tracking

HotSpot Native Memory Tracking (NMT) có thể thống kê một số vùng native của JVM, bao gồm nhóm Thread và Thread Stack. Bật khi khởi động:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Sau đó:

~~~shell
jcmd PID VM.native_memory summary scale=MB
~~~

Nếu cần chi tiết hơn, có thể bật detail từ lúc khởi động và dùng VM.native_memory detail. NMT có overhead và chỉ theo dõi các vùng HotSpot instrument; nó không phải phép đo đầy đủ cho mọi native library hoặc kernel memory.

Đọc Thread/Thread Stack ở cả reserved và committed nếu phiên bản JVM cung cấp. Reserved phản ánh vùng được giữ cho thread stack; committed phản ánh phần runtime báo đã commit. Hai giá trị không đồng nghĩa RSS.

Có thể lấy baseline rồi so sánh:

~~~shell
jcmd PID VM.native_memory baseline
jcmd PID VM.native_memory summary.diff scale=MB
~~~

So sánh trước/sau khi tăng tải hoặc tạo worker giúp xem nhóm Thread Stack tăng bao nhiêu.

### 6.3. /proc và smaps

Các lệnh Linux hữu ích:

~~~shell
grep -E 'Threads|VmSize|VmRSS|VmHWM' /proc/PID/status
cat /proc/PID/smaps_rollup
pmap -x PID
~~~

smaps_rollup và smaps giúp xem RSS/PSS, anonymous/file-backed pages và mapping. Stack mappings có thể xuất hiện với tên [stack] hoặc mapping theo TID tùy kernel; không dựa vào một tên duy nhất để tìm mọi stack.

### 6.4. Thread dump

Thread dump giúp xác định thread nào đang chạy, chờ, blocked hoặc lặp lại cùng stack. Nó không đo trực tiếp số byte stack resident. Kết hợp thread dump với NMT, /proc, thread count và heap/native metrics để nối hành vi với chi phí bộ nhớ.

## 7. Thread pool và concurrency budget

Tạo thread cho mỗi request hoặc mỗi công việc không giới hạn có thể khiến thread count, stack reservation và native memory tăng theo tải. Thread pool giúp kiểm soát số worker, nhưng chỉ hiệu quả khi queue và admission cũng có giới hạn.

### 7.1. Pool size không phải queue size

Một executor có:

- Số worker tối đa.
- Queue giữ task đang chờ.
- Chính sách từ chối hoặc backpressure.
- Chính sách shutdown và thời gian chờ kết thúc.

Giới hạn worker kiểm soát số platform threads đang hoạt động. Queue vẫn có thể giữ object graph của hàng nghìn task, request context và payload; do đó queue cần giới hạn theo số phần tử và byte nếu payload biến thiên lớn.

### 7.2. Tránh unbounded queue

Executors.newFixedThreadPool() sử dụng queue không giới hạn. Nếu arrival rate cao hơn throughput, queue có thể tăng mãi, giữ object và làm latency/bộ nhớ tăng dù số worker không đổi.

Với workload có thể quá tải, cân nhắc ThreadPoolExecutor với queue bounded và rejection policy phù hợp:

~~~java
int workers = 32;
int queueCapacity = 500;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Đây là ví dụ cấu hình, không phải con số khuyến nghị cho mọi service. Chọn worker count từ CPU/I/O profile và chọn queue capacity từ memory budget, latency SLO và khả năng hấp thụ burst. Rejection phải được xử lý ở tầng ứng dụng, ví dụ trả lỗi quá tải, retry có backoff hoặc áp dụng backpressure.

### 7.3. Sizing theo loại workload

Với CPU-bound workload, tăng số worker vượt xa số CPU khả dụng thường chỉ làm tăng context switching và contention. Bắt đầu gần số core khả dụng, sau đó benchmark với workload thực tế.

Với I/O-bound workload, có thể cần nhiều worker hơn số core vì một phần thread đang chờ I/O. Tuy nhiên, giới hạn thực tế còn phụ thuộc:

- Connection pool và giới hạn DB.
- Số socket/file descriptor.
- Remote API rate limit.
- Memory mỗi request đang giữ.
- Timeout và thời gian giữ tài nguyên.
- Queueing delay và SLO latency.

Không tăng thread count để che giấu một dependency chậm hoặc pool cạn. Nhiều thread chờ có thể làm tăng stack/native memory mà không tăng throughput.

### 7.4. Một ngân sách concurrency thống nhất

Thread budget nên được phối hợp với các pool khác:

- Worker threads.
- DB connections.
- HTTP client connections.
- File/socket descriptors.
- Semaphore giới hạn tài nguyên đắt.
- Queue và batch đang chờ.

Nếu 200 worker đồng thời đều cần DB connection nhưng pool chỉ có 30 kết nối, phần lớn worker có thể chờ connection trong khi vẫn giữ stack và request context. Có thể giới hạn concurrency tại semaphore hoặc điều chỉnh cấu trúc xử lý để không giữ thread/tài nguyên lâu hơn cần thiết.

## 8. Virtual threads thay đổi chi phí ra sao?

Virtual threads, được chuẩn hóa từ Java 21, cho phép tạo nhiều thread logic mà không cần tạo một native thread cho mỗi thread logic.

### 8.1. Stack chunk trên heap

Stack của virtual thread được biểu diễn bằng continuation stack chunks trên Java heap. Chúng có thể tăng theo độ sâu call stack và được thu hồi khi virtual thread kết thúc, nếu không còn tham chiếu giữ lại.

Vì vậy, virtual threads giảm chi phí native stack reservation theo số thread logic. Tuy nhiên, stack chunks vẫn dùng heap; nếu hàng trăm nghìn virtual threads cùng giữ context, payload hoặc stack sâu, heap và GC vẫn chịu áp lực.

### 8.2. Carrier threads

Virtual thread khi chạy được mount lên một carrier platform thread. Scheduler dùng một nhóm carrier để thực thi nhiều virtual threads. Khi virtual thread park ở thao tác hỗ trợ unmount, carrier có thể chạy virtual thread khác.

Số carrier vẫn tạo ra native threads, stack và native overhead. Virtual threads giảm số native threads cần thiết so với số tác vụ đồng thời, nhưng không làm số carrier bằng không.

### 8.3. Pinning

Một số hoạt động có thể khiến virtual thread tiếp tục chiếm carrier thay vì unmount trong lúc chờ. Tình huống này thường được gọi là pinning.

- Trên JDK trước 24, chờ khi đang giữ intrinsic monitor trong một số đường synchronized có thể pin carrier.
- Từ JDK 24, JEP 491 thay đổi cách JVM quản lý monitor để loại bỏ phần lớn pinning do synchronized.
- Native/foreign calls hoặc các trường hợp runtime đặc thù vẫn có thể giữ carrier; cần kiểm tra JDK và profiler đang dùng.

Khi virtual threads không tăng throughput như kỳ vọng, hãy kiểm tra pinned-thread events, thời gian carrier bận, blocking native calls và scheduler parallelism. Không áp dụng lời khuyên về pinning của một phiên bản JDK cho mọi phiên bản.

### 8.4. Không dùng virtual thread pool như platform thread pool

Virtual thread được thiết kế để tạo theo từng task và kết thúc khi task hoàn tất. Thường không cần pool để tái sử dụng virtual thread. Hãy giới hạn tài nguyên khan hiếm bằng semaphore, connection pool hoặc rate limiter thay vì cố định số virtual threads.

Ví dụ:

~~~java
Semaphore permits = new Semaphore(40);

void callLimitedService(Request request) throws InterruptedException {
    permits.acquire();
    try {
        invokeRemoteService(request);
    } finally {
        permits.release();
    }
}
~~~

Semaphore giới hạn tối đa 40 lời gọi đồng thời tới dependency, dù ứng dụng có thể tạo nhiều virtual threads hơn. Giá trị cần dựa trên capacity của dependency và latency budget.

### 8.5. ThreadLocal với virtual threads

ThreadLocal value gắn với từng virtual thread có thể làm heap tăng nếu số virtual threads đồng thời lớn hoặc value giữ object graph lớn. Đừng chuyển nguyên thiết kế ThreadLocal cache từ platform thread pool sang virtual thread mà không đánh giá lại vòng đời.

Dữ liệu theo request có thể được truyền rõ qua tham số hoặc context phù hợp. Nếu dùng ThreadLocal, xóa giá trị khi kết thúc và tránh lưu buffer lớn hoặc object có vòng đời dài.

## 9. Phát hiện thread leak và thread churn

Thread leak xảy ra khi ứng dụng tạo thread nhưng không kết thúc đúng lúc, hoặc tạo worker/loop mới mà không quản lý vòng đời. Thread churn là tạo và kết thúc thread liên tục với tần suất cao.

### 9.1. Dấu hiệu thread leak

- Thread count tăng theo thời gian và không giảm sau khi tải hạ.
- Nhiều thread có tên hoặc stack giống nhau nhưng không có lý do nghiệp vụ.
- Số daemon/non-daemon thread tăng bất thường.
- NMT Thread Stack reservation tăng.
- RSS hoặc VmSize tăng cùng số thread.
- Process tiến gần pids.max hoặc RLIMIT_NPROC.

### 9.2. Dấu hiệu thread churn

- getTotalStartedThreadCount() tăng nhanh.
- Thread count tức thời có thể ổn định nhưng CPU dùng nhiều cho create/teardown.
- Log hoặc profiler cho thấy thread được tạo theo từng request.
- NMT và RSS có thể dao động theo burst.

### 9.3. Quy trình điều tra

1. Ghi thread count hiện tại, peak và total started.
2. Lấy thread dump ở nhiều thời điểm để so sánh tên, trạng thái và stack.
3. Xem executor, scheduler, timer và thread factory có tạo thread lặp lại không.
4. Kiểm tra thread có bị block vô hạn, chờ queue hoặc giữ lock không.
5. Đối chiếu NMT Thread/Thread Stack và process RSS/PSS.
6. Kiểm tra ThreadLocal, native attach/detach và vòng đời thư viện.
7. Xác nhận thread count ổn định sau khi tải giảm hoặc service shutdown.

## 10. Các lỗi thiết kế thường gặp

- **Tạo platform thread cho mỗi request không giới hạn:** stack reservation, native metadata và PID tăng theo tải.
- **Cho rằng -Xss là RSS của mỗi thread:** stack có thể chỉ resident một phần.
- **Giảm -Xss không kiểm thử:** có thể gây StackOverflowError trong đường gọi sâu.
- **Chỉ nhìn heap:** bỏ qua native stack, kernel memory và PID quota.
- **Tăng thread pool để tăng throughput:** CPU-bound work có thể chỉ tăng context switching.
- **Dùng unbounded queue:** worker count ổn định nhưng queue giữ object graph không giới hạn.
- **Giữ ThreadLocal qua nhiều request:** buffer hoặc context cũ bị giữ trong worker lâu hơn dự kiến.
- **Không shutdown executor:** worker và native threads sống sau khi thành phần sở hữu đã kết thúc.
- **Dùng virtual threads nhưng không giới hạn dependency:** số lời gọi DB/remote đồng thời có thể vượt capacity.
- **Giữ object lớn trong mỗi virtual thread:** stack native giảm nhưng heap retention vẫn tăng.
- **Bỏ qua native/foreign calls:** virtual thread có thể giữ carrier trong lúc chờ.
- **Đồng nhất ThreadMXBean count với mọi loại thread:** công cụ cần phù hợp với platform hay virtual threads.

## 11. Quy trình xây dựng thread budget

**1. Liệt kê nguồn thread.** Ghi worker pool, scheduler, HTTP server, client, GC/JIT, agent và native library.

**2. Phân loại thread.** Tách platform threads, virtual threads, carrier threads và native threads được tạo ngoài Java.

**3. Đo baseline.** Thu current/peak/total thread count, -Xss, NMT Thread/Thread Stack, RSS/PSS và cgroup PID/memory metrics.

**4. Xác định concurrency cần thiết.** Dựa trên CPU-bound/I/O-bound profile, dependency capacity, timeout và latency SLO.

**5. Tính reservation.** Ước lượng N × stack size cho platform threads; ghi rõ đây là virtual reservation, không phải RSS. Kiểm tra cả giới hạn virtual address space nếu hệ thống áp dụng.

**6. Đo resident và per-thread data.** Dùng NMT, smaps, ThreadLocal audit và profiling để ước lượng chi phí thực.

**7. Giới hạn worker và queue.** Đặt max threads, bounded queue, rejection/backpressure và semaphore cho dependency.

**8. Kiểm tra giới hạn hệ thống.** Đối chiếu pids.max, pids.current, RLIMIT_NPROC, host thread limits và container memory.

**9. Kiểm thử burst và shutdown.** Xác nhận không tạo thread vô hạn, không giữ queue quá lớn và executor kết thúc đúng.

**10. Theo dõi sau triển khai.** Cảnh báo thread count tăng bất thường, native memory, RSS, PID pressure, queue depth và request latency.

## 12. Ví dụ tính ngân sách cho một dịch vụ

Giả sử một service có 16 vCPU và đang chạy:

- 48 platform worker threads cho xử lý I/O.
- 16 platform threads cho tác vụ CPU-bound.
- 20 platform threads cho scheduler, server và thư viện.
- -Xss1m.
- ThreadLocal và buffer phụ trợ đo được trung bình 64 KiB trên mỗi worker thread của ứng dụng (64 worker).

Tổng platform threads giả định: 48 + 16 + 20 = **84 threads**.

Stack reservation danh nghĩa:

84 × 1 MiB = **84 MiB virtual reservation**.

Per-thread data của 64 worker ứng dụng:

64 × 64 KiB = **4 MiB**.

Các con số trên chưa bao gồm resident stack pages, native structures, kernel memory, GC/JIT threads phát sinh ngoài giả định, socket buffers hoặc các thành phần khác. Hãy dùng NMT và OS metrics để đo phần thực tế.

Nếu ứng dụng tăng I/O workers từ 48 lên 400 mà throughput không tăng, stack reservation danh nghĩa tăng thêm khoảng 352 MiB. Native thread overhead và PID usage cũng tăng; nếu các worker chủ yếu chờ cùng một connection pool, việc tăng thread không giải quyết nút thắt.

Với virtual threads, có thể tạo nhiều tác vụ chờ I/O hơn mà không tạo một native stack cho từng tác vụ. Tuy nhiên, vẫn phải giới hạn số tác vụ đồng thời truy cập DB, remote API và file bằng semaphore/pool; đồng thời kiểm soát heap object và ThreadLocal theo từng virtual thread.

## 13. Checklist vận hành

- [ ] Đã phân biệt platform threads, virtual threads, carrier và native threads.
- [ ] Đã ghi -Xss và xác minh giá trị thực trên JDK/OS.
- [ ] Đã tách stack reservation khỏi committed và resident stack.
- [ ] Đã đo thread count, peak count và total started.
- [ ] Đã kiểm tra NMT Thread và Thread Stack.
- [ ] Đã đối chiếu RSS/PSS và /proc/PID/smaps_rollup.
- [ ] Đã kiểm tra pids.current, pids.max, pids.events và giới hạn user/system.
- [ ] Đã giới hạn platform thread pool và queue.
- [ ] Đã kiểm tra ThreadLocal và per-thread buffers.
- [ ] Đã có chính sách shutdown cho executor/scheduler.
- [ ] Đã giới hạn concurrency theo DB pool, remote API và file/socket budget.
- [ ] Đã kiểm tra pinning và native calls nếu dùng virtual threads.
- [ ] Đã kiểm thử burst, thread creation failure và shutdown.
- [ ] Đã theo dõi memory, PID pressure, queue và latency cùng lúc.

Chi phí của platform thread gồm stack reservation, resident stack pages, native/runtime metadata, kernel structures và dữ liệu gắn với thread. Số thread càng lớn thì reservation và PID usage càng tăng, nhưng RSS thực tế phụ thuộc mức stack được chạm và các thành phần native đang giữ. Đo cả JVM lẫn hệ điều hành, giới hạn concurrency và quản lý vòng đời thread giúp dịch vụ duy trì throughput mà không vượt ngân sách bộ nhớ hoặc giới hạn hệ thống.
