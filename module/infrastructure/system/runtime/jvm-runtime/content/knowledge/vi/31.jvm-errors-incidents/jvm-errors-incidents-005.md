# Thiếu direct memory, native memory hoặc khả năng tạo luồng

Một JVM có thể gặp lỗi bộ nhớ dù Java heap vẫn còn nhiều dung lượng. Nguyên nhân có thể nằm ở direct buffers, native allocations, thread stacks, Metaspace, code cache hoặc giới hạn tài nguyên của hệ điều hành/container. Ba biểu hiện thường bị nhầm lẫn là:

- **Thiếu direct memory:** ứng dụng không thể cấp phát thêm direct buffer qua NIO vì đã chạm giới hạn direct memory hoặc không còn native memory phù hợp.
- **Thiếu native/process memory:** JVM hoặc thư viện native không thể lấy thêm bộ nhớ từ hệ điều hành, hoặc process/container đã chạm giới hạn tổng.
- **Không tạo được luồng:** JVM không thể tạo thêm platform thread vì thiếu native memory/stack space hoặc đã chạm giới hạn thread/process của OS/container.

Các trường hợp này có thể cùng xuất hiện. Ví dụ, mỗi platform thread cần stack và native bookkeeping; tạo quá nhiều thread có thể làm process hết native memory. Một ứng dụng dùng nhiều direct buffers cũng có thể chạm container memory limit dù heap occupancy thấp. Vì vậy, không thể chỉ nhìn heap graph rồi kết luận bộ nhớ còn đủ.

Bài học thuộc chương **Lỗi và sự cố JVM** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; bài này tập trung vào direct memory, native memory và khả năng tạo luồng, cùng cách phân biệt giới hạn JVM với giới hạn OS/container.

Sau bài học, bạn có thể:

- Phân biệt Java heap, direct buffers, mapped buffers và native memory.
- Nhận diện OutOfMemoryError do direct buffer memory và lỗi tạo native thread.
- Đọc DirectByteBuffer pool metrics bằng BufferPoolMXBean.
- Hiểu phạm vi và giới hạn của MaxDirectMemorySize.
- Dùng Native Memory Tracking (NMT) để theo dõi các nhóm native memory HotSpot.
- Phân biệt native memory exhaustion với cgroup/container OOM kill.
- Điều tra thread count, stack size, PID limits và OS resource limits.
- Hiểu tác động của platform threads và virtual threads đến tài nguyên native.
- Tìm direct-buffer leaks, native leaks và thread leaks.
- Chọn biện pháp khắc phục dựa trên bằng chứng, sau đó xác nhận bằng metrics và workload.

## 1. Bức tranh bộ nhớ của một JVM process

Java heap chỉ là một phần của memory footprint. Một process JVM còn dùng nhiều vùng native memory do HotSpot, class loading, compiler, garbage collector, threads và thư viện native quản lý.

~~~mermaid
flowchart TD
    A[JVM process memory] --> B[Java heap]
    A --> C[Native memory]
    C --> D[Metaspace]
    C --> E[JIT code cache]
    C --> F[Platform thread stacks]
    C --> G[GC và JVM internal structures]
    C --> H[Direct buffers / mapped regions]
    C --> I[JNI / native libraries / FFM]
    A --> J[OS và container accounting]
~~~

Sơ đồ là mô hình khái niệm. Cách phân loại và accounting cụ thể phụ thuộc JDK, OS, allocator và container runtime. Một số vùng có thể được ánh xạ hoặc tính vào nhiều góc nhìn khác nhau như virtual address space, committed memory và resident set.

### 1.1. Các vùng cần phân biệt

| Vùng | Chứa gì? | Công cụ/metric thường dùng |
|---|---|---|
| Java heap | Java objects và arrays. | GC logs, heap usage, heap dump. |
| Direct buffer memory | Bộ nhớ ngoài heap được NIO direct buffers sử dụng. | BufferPoolMXBean, direct buffer metrics, MaxDirectMemorySize. |
| Mapped memory | Vùng địa chỉ ánh xạ file hoặc vùng mapped buffer. | BufferPoolMXBean mapped pool, OS map/RSS metrics. |
| Metaspace | Class metadata. | Metaspace metrics, class loading/unloading, NMT. |
| Code cache | JIT compiled code và VM code blobs. | Compiler/code cache diagnostics. |
| Thread stacks | Stack cho platform threads và native thread state. | Thread count, -Xss, OS process/thread metrics. |
| JNI/FFM/native libraries | Native allocations và memory segments. | NMT trong phạm vi được theo dõi, native profiler, thư viện metrics. |
| Process/container footprint | Tổng memory được OS/container tính cho process. | RSS, cgroup memory.current, container metrics. |

Không cộng các số liệu từ nhiều công cụ một cách máy móc. Ví dụ, direct buffer memory, mapped file pages và RSS có cách tính khác nhau; một vùng được reserve không nhất thiết đã resident trong RAM.

### 1.2. Reserved, committed và resident

- **Reserved:** không gian địa chỉ ảo được giữ trước cho một mục đích.
- **Committed:** vùng nhớ đã được hệ điều hành/JVM chuẩn bị để sử dụng theo cơ chế của runtime.
- **Resident (RSS):** các trang đang có mặt trong RAM theo cách OS báo cáo.
- **Used:** phần đang được subsystem quản lý là đã sử dụng; ý nghĩa cụ thể phụ thuộc metric.

Một vùng address space lớn được reserve không đồng nghĩa process đang tiêu thụ cùng lượng RAM vật lý. Ngược lại, native allocation có thể làm RSS/container usage tăng mà Java heap used không thay đổi.

## 2. Thiếu direct memory

Direct buffers là các buffers có nội dung nằm ngoài Java heap và được truy cập qua API NIO. Chúng hữu ích khi I/O stack hoặc native code có thể làm việc trực tiếp với vùng nhớ đó, giảm một số bước copy trong những đường đi phù hợp.

### 2.1. Tạo direct buffer

Ví dụ:

~~~java
import java.nio.ByteBuffer;

public final class DirectBufferExample {
    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(16 * 1024 * 1024);
        buffer.putInt(42);
        buffer.flip();
        System.out.println(buffer.getInt());
    }
}
~~~

ByteBuffer.allocateDirect yêu cầu vùng nhớ ngoài heap. Object ByteBuffer wrapper vẫn là object Java trên heap; nội dung buffer nằm trong vùng nhớ native được quản lý bởi implementation của JDK.

Direct buffer không mặc nhiên nhanh hơn heap buffer trong mọi tình huống. Lợi ích phụ thuộc I/O path, số lần copy, kích thước dữ liệu, lifetime và cách ứng dụng sử dụng buffer.

### 2.2. Dấu hiệu direct memory exhaustion

Một thông báo thường gặp của HotSpot/NIO có dạng:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
(allocated: ..., limit: ...)
~~~

Thông điệp thường cho biết request allocation, tổng direct memory đang được tính và giới hạn direct memory. Cách ghi chính xác phụ thuộc JDK.

Nguyên nhân có thể gồm:

- Direct buffers còn reachable quá lâu.
- Ứng dụng tạo buffer mới với tốc độ cao hơn tốc độ release.
- Pool không có giới hạn hoặc không trả buffer đúng lifecycle.
- Buffer lớn hoặc burst allocation vượt giới hạn.
- Nhiều subsystem cùng dùng direct buffers.
- Direct memory cap được đặt thấp hơn nhu cầu hợp lệ.
- Process đã chịu native memory pressure dù direct pool chưa chạm cap.

### 2.3. MaxDirectMemorySize

HotSpot hỗ trợ option:

~~~bash
java -XX:MaxDirectMemorySize=512m -jar app.jar
~~~

Giá trị 512 MiB chỉ là ví dụ, không phải khuyến nghị mặc định. Option này đặt giới hạn cho các direct-buffer allocations được quản lý qua cơ chế NIO tương ứng; nó không đặt giới hạn cho mọi native allocation của JNI, native libraries hoặc mọi vùng off-heap.

Nếu không khai báo rõ, giá trị mặc định được runtime quyết định và có thể phụ thuộc JDK/implementation. Không giả định direct-memory limit luôn bằng Xmx trên mọi vendor/version. Kiểm tra flags/runtime diagnostics và đo Direct buffer pool thực tế.

Tăng MaxDirectMemorySize không tự cấp phát trước toàn bộ vùng đó, nhưng có thể cho phép process dùng thêm native memory khi workload cần. Phải tính cùng heap, Metaspace, code cache, thread stacks, native libraries và container memory limit.

### 2.4. Direct memory cap và native memory exhaustion khác nhau

Có hai tình huống:

1. Direct buffer pool chạm MaxDirectMemorySize trong khi OS/container vẫn còn memory. NIO có thể từ chối allocation vì đã chạm cap.
2. Process/container hết native memory hoặc không thể cấp phát vùng phù hợp trước khi direct buffer cap đạt tới. Khi đó lỗi có thể xuất hiện ở native allocation hoặc tạo thread, dù direct pool vẫn còn dưới giới hạn.

Vì vậy, luôn đọc cả direct buffer pool metrics và process/container memory.

## 3. Theo dõi direct và mapped buffers

JDK cung cấp BufferPoolMXBean để đọc số lượng và dung lượng các buffer pools mà runtime công bố.

### 3.1. Đọc BufferPoolMXBean

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class BufferPoolReport {
    public static void main(String[] args) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.printf(
                    "pool=%s count=%d memoryUsed=%d totalCapacity=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getMemoryUsed(),
                    pool.getTotalCapacity());
        }
    }
}
~~~

Các pool thường có tên như direct và mapped, nhưng tên/chi tiết có thể thay đổi theo JDK. Kiểm tra output thực tế.

Các trường:

- getCount(): số buffers trong pool theo cách runtime báo cáo.
- getMemoryUsed(): bộ nhớ mà pool ước tính đang dùng.
- getTotalCapacity(): tổng capacity của các buffers trong pool.

Memory used và total capacity có thể khác nhau vì alignment, page rounding hoặc accounting của implementation. Không giả định hai giá trị phải bằng nhau.

### 3.2. Export metrics

Có thể xuất các metric tương ứng:

- direct buffer count.
- direct buffer memory used.
- direct buffer total capacity.
- mapped buffer count.
- mapped memory used/capacity nếu runtime cung cấp.

Gắn metric với service instance, JVM start time và workload. Theo dõi trend, peak và tốc độ tăng thay vì chỉ xem một snapshot.

### 3.3. Phân biệt direct với mapped

Direct buffers thường được tạo qua ByteBuffer.allocateDirect. MappedByteBuffer thường gắn với vùng file được ánh xạ vào address space.

Mapped memory có thể làm tăng virtual mapping và resident file-backed pages theo cách khác direct buffer allocation. Đừng giả định MaxDirectMemorySize kiểm soát mọi mapped region hoặc rằng mapped pool và direct pool có cùng semantics.

Kiểm tra BufferPoolMXBean, OS mappings, file descriptor usage và API cụ thể được dùng.

## 4. Vòng đời direct buffer và rò rỉ bộ nhớ

Direct buffer không được thu hồi theo cùng cách object heap thông thường. Wrapper Java có thể trở nên unreachable, sau đó cơ chế cleanup/cleaner của runtime mới giải phóng native region. Thời điểm thu hồi không được bảo đảm ngay khi method kết thúc.

### 4.1. Giữ reference quá lâu

Ví dụ pool/cache giữ buffers không giới hạn:

~~~java
final class BufferRegistry {
    private static final List<ByteBuffer> BUFFERS = new ArrayList<>();

    static void retain(ByteBuffer buffer) {
        BUFFERS.add(buffer);
    }
}
~~~

Nếu buffer được giữ mãi trong static collection, GC không thể coi wrapper là unreachable và native region vẫn được giữ.

### 4.2. Pool phải có giới hạn và ownership

Một buffer pool cần xác định:

- Capacity tối đa và kích thước bucket.
- Ai sở hữu buffer tại từng thời điểm.
- Khi nào buffer được trả lại.
- Có reset position/limit/contents không.
- Cách xử lý khi consumer giữ buffer quá lâu.
- Hành vi khi pool hết buffer: wait, reject, allocate tạm hay backpressure.
- Cách giải phóng pool khi service shutdown.

Pool không giới hạn chỉ chuyển allocation churn thành retention growth.

### 4.3. Không dựa vào System.gc()

System.gc() chỉ là yêu cầu JVM cân nhắc collection; nó không phải API giải phóng direct buffer ngay lập tức và không nên dùng như cơ chế lifecycle.

Không dùng reflection hoặc JDK internal Unsafe cleaner APIs để ép giải phóng buffer trong code ứng dụng thông thường. Những cách đó có thể không được hỗ trợ và dễ gây use-after-free nếu buffer vẫn đang được sử dụng.

### 4.4. Quản lý native memory tường minh

Nếu ứng dụng tự quản lý native memory, ưu tiên API có ownership/lifetime rõ:

- JNI code phải có quy tắc cấp phát và free đối xứng.
- Native resource cần close/release ở đúng owner.
- Foreign Function & Memory API trên JDK phù hợp cung cấp Arena/MemorySegment để giới hạn lifetime.
- File mappings cần lifecycle và giới hạn số mapping rõ ràng.

Không để native address thoát khỏi scope đã quản lý.

## 5. Native memory ngoài direct buffers

Native memory là khái niệm rộng hơn direct memory. Process JVM có thể dùng native memory cho:

- Metaspace và class metadata.
- JIT code cache.
- Thread stacks.
- GC data structures và internal runtime structures.
- Direct/mapped buffers.
- JNI/native libraries.
- Compression, cryptography, database drivers và networking libraries.
- Foreign memory segments.
- Native allocators hoặc memory-mapped regions do ứng dụng tạo.

Một số allocation được HotSpot theo dõi, một số do thư viện native hoặc OS quản lý. Do đó, không có một metric duy nhất bao phủ hoàn toàn mọi native allocation.

### 5.1. Dấu hiệu native memory pressure

- RSS/process memory tăng dù heap used ổn định.
- Container memory.current tiến sát memory.max.
- Native allocation thất bại.
- Tạo thread mới thất bại.
- Process bị kernel/container OOM killer kết thúc.
- Direct buffer pool không tăng tương ứng với process memory growth.
- NMT cho thấy một nhóm HotSpot native memory tăng theo thời gian.

Các dấu hiệu này cần được đối chiếu. Ví dụ RSS có thể tăng do file-backed mapped pages hoặc page cache; không phải mọi RSS growth đều là native leak.

### 5.2. Java heap còn trống không chứng minh process còn memory

Giả sử:

- Xmx = 4 GiB.
- Heap used = 1.5 GiB.
- Direct buffers = 1 GiB.
- Thread stacks và native runtime = 1.5 GiB.
- Native libraries/mapped pages = 1.5 GiB.

Tổng process/container footprint có thể vượt 5 GiB dù heap còn hơn 2 GiB capacity. Các số chỉ minh họa; accounting thực tế không cộng đơn giản do reserved/committed/RSS và page sharing.

### 5.3. Container memory limit

Trong container, kernel có thể giới hạn tổng memory của cgroup. JVM có thể không nhận được native allocation dù heap chưa chạm Xmx. Nếu vượt limit, kernel/container runtime có thể kill process thay vì JVM ném một Java OutOfMemoryError có stack trace.

Với cgroup v2, các file thường dùng gồm:

- memory.current: memory hiện được tính cho cgroup.
- memory.max: giới hạn memory.
- memory.events: số lần xảy ra một số memory events, bao gồm OOM-related counters.
- pids.current: số tasks/threads hiện tại trong cgroup.
- pids.max: giới hạn tasks/threads.

Vị trí mount và quyền đọc phụ thuộc container/runtime. Cgroup v1 dùng các file controller khác.

## 6. Native Memory Tracking (NMT)

Native Memory Tracking là cơ chế HotSpot theo dõi một số nhóm native memory do JVM quản lý. NMT hữu ích để xem xu hướng và nhóm nào tăng; nó không phải công cụ đo mọi allocation native trong process.

### 6.1. Bật NMT lúc khởi động

NMT phải được bật khi JVM khởi động:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Hoặc mức chi tiết hơn:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

Detail thường có overhead lớn hơn summary. Chọn mức theo nhu cầu và đánh giá trong môi trường phù hợp.

Không thể bật đầy đủ NMT hồi tố cho một JVM đã chạy mà không khởi động với flag này.

### 6.2. Xem summary

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

Output có thể chứa reserved/committed theo các nhóm như Java Heap, Class, Thread, Code, GC, Compiler, Internal và Other tùy runtime.

Đọc theo:

- Reserved: address space được giữ.
- Committed: vùng đã commit.
- Chênh lệch giữa các lần đo.
- Nhóm tăng bất thường theo thời gian.

### 6.3. Lấy baseline và diff

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Sau một khoảng workload:

~~~bash
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff giúp tìm nhóm memory tăng giữa hai thời điểm. Đảm bảo workload và thời gian đo được ghi lại để diễn giải.

### 6.4. Detail mode

Nếu NMT detail đã bật lúc startup:

~~~bash
jcmd <pid> VM.native_memory detail
~~~

Detail có thể cung cấp call-site information cho các allocation được HotSpot theo dõi. Output lớn và overhead cao hơn; dùng có mục tiêu.

### 6.5. Giới hạn của NMT

NMT không theo dõi đầy đủ:

- Mọi malloc/free do bên thứ ba thực hiện.
- Native allocations từ thư viện không tích hợp với tracking của HotSpot.
- Mọi vùng memory-mapped/file-backed theo cách có thể quy về một owner Java.
- Toàn bộ accounting của kernel/container.

NMT cũng không thay thế direct BufferPoolMXBean metrics hoặc OS process memory metrics. Nếu RSS tăng nhưng NMT không giải thích được, điều tra native libraries, JNI, mapped regions và OS.

## 7. Điều tra process/container memory trên Linux

Các lệnh sau là ví dụ cho Linux. Quyền đọc, cgroup layout và distro có thể khác.

### 7.1. Xem process memory và thread count

~~~bash
cat /proc/<pid>/status
~~~

Các trường đáng chú ý:

- VmSize: virtual memory size.
- VmRSS: resident set size.
- VmData: data segment theo cách kernel báo cáo.
- Threads: số threads trong process.

Có thể xem thêm:

~~~bash
ps -o pid,nlwp,rss,vsz,comm -p <pid>
~~~

NLWP là số lightweight processes/threads của process theo ps.

### 7.2. Xem process limits

~~~bash
cat /proc/<pid>/limits
~~~

Kiểm tra các giới hạn liên quan số process/tasks, address space, open files và stack tùy hệ thống. Giá trị từ shell hiện tại không nhất thiết phản ánh đầy đủ limits của process đã chạy; đọc /proc/<pid>/limits để kiểm tra process cụ thể.

### 7.3. Xem cgroup memory

Trên cgroup v2, xác định cgroup của process từ /proc/<pid>/cgroup, rồi đọc các file trong directory tương ứng:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

Đường dẫn ví dụ ở root cgroup; container có thể có nested cgroup directory. Đọc đúng path được chỉ ra bởi process cgroup membership.

### 7.4. Xem cgroup PID limit

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Nếu pids.current tiến sát pids.max, tạo platform thread mới có thể thất bại dù memory còn đủ. Cgroup PID controller đếm tasks, thường bao gồm threads.

### 7.5. Kiểm tra kernel/container OOM

Kiểm tra container status/events và kernel logs nếu có quyền:

~~~bash
dmesg -T | grep -i -E 'oom|killed process'
~~~

Trong Kubernetes, xem pod/container last state và reason như OOMKilled cùng exit code. Exit 137 thường biểu thị process nhận SIGKILL, nhưng không tự chứng minh nguyên nhân là OOM; đối chiếu cgroup events và node/kernel evidence.

## 8. Không tạo được platform thread

Platform thread trong Java thường tương ứng với OS thread. JVM cần yêu cầu hệ điều hành tạo native thread và chuẩn bị stack/runtime state.

### 8.1. Thông báo thường gặp

Một lỗi có thể xuất hiện:

~~~text
java.lang.OutOfMemoryError: unable to create native thread:
possibly out of memory or process/resource limits reached
~~~

Thông báo này không chỉ có nghĩa RAM vật lý đã hết. OS có thể từ chối tạo thread vì:

- Process/user đã chạm thread/process limit.
- Cgroup pids.max đã đạt.
- systemd TasksMax hoặc container PID limit đã đạt.
- Native memory hoặc address space không đủ cho stack và thread structures.
- OS/kernel không còn tài nguyên phù hợp.
- Số lượng threads đã tăng không giới hạn.

### 8.2. Thread stack và -Xss

Mỗi platform thread có stack riêng. Option thường dùng:

~~~bash
java -Xss512k -jar app.jar
~~~

512 KiB chỉ là ví dụ. Stack size ảnh hưởng bộ nhớ address space/commit và khả năng xử lý call depth. Stack thực tế có thể được reserve/commit theo cách phụ thuộc OS/JVM.

Giảm -Xss có thể cho phép tạo nhiều threads hơn trong một số trường hợp, nhưng stack quá nhỏ có thể gây StackOverflowError trong code có recursion sâu, call chains lớn hoặc native/JNI frames. Chỉ thay đổi sau khi đo và kiểm thử workload thực.

### 8.3. Thread count tăng không kiểm soát

Các nguyên nhân thường gặp:

- Tạo new Thread cho mỗi request mà không giới hạn.
- Executor tạo threads không giới hạn hoặc queue không giới hạn.
- Thread bị giữ bởi blocking I/O quá lâu.
- Scheduled tasks hoặc retry tạo thêm worker.
- Thread leak do lifecycle không shutdown.
- Mỗi tenant/plugin tạo executor riêng không có quota.

Thread leak có thể làm native stack memory tăng, scheduling overhead cao và cuối cùng khiến OS từ chối thread mới.

### 8.4. Thread dump để điều tra

Chụp thread dump:

~~~bash
jcmd <pid> Thread.print -l
~~~

Hoặc:

~~~bash
jstack -l <pid>
~~~

Tùy JDK và môi trường, jcmd thường là lựa chọn thuận tiện. Đếm threads theo tên/pool prefix và nhóm stack traces để tìm:

- Nhiều thread cùng chờ một queue hoặc socket.
- Worker threads bị block lâu.
- Threads thuộc executor đã ngừng sử dụng.
- Nhiều thread có cùng call path được tạo lặp lại.
- Threads không còn tiến triển qua nhiều dumps.

Một dump là snapshot. Lấy vài dumps cách nhau vài giây trong incident để xem thread nào tiến triển và thread nào tăng thêm.

## 9. OS và container limits cho threads

### 9.1. Linux RLIMIT_NPROC

Trên Linux, RLIMIT_NPROC giới hạn số process/tasks theo real user ID; threads cũng được tính vào số tasks trong ngữ cảnh này. Giá trị có thể được cấu hình qua PAM, service manager hoặc shell limits.

Kiểm tra:

~~~bash
ulimit -u
cat /proc/<pid>/limits
~~~

Giá trị từ shell không nhất thiết phản ánh limits của service process nếu service được khởi chạy bởi systemd/container runtime với cấu hình khác.

### 9.2. systemd TasksMax

Service chạy dưới systemd có thể bị giới hạn tasks bởi TasksMax. Kiểm tra cấu hình unit và cgroup tương ứng. Tăng limit chỉ khi node có capacity và thread count được kiểm soát.

### 9.3. cgroup pids controller

Trong container, pids.max có thể thấp hơn host-wide limits. Khi đạt giới hạn, clone/thread creation có thể thất bại dù host còn nhiều RAM.

### 9.4. Windows và các OS khác

Windows không dùng Linux cgroup/PID file layout. Dùng Task Manager, Process Explorer, Performance Monitor hoặc công cụ hệ thống để quan sát thread count, commit charge, virtual memory và process limits. Đối chiếu JVM error với OS event logs.

Không áp dụng lệnh Linux cho Windows hoặc giả định mọi OS có cùng một thread limit.

## 10. Platform threads và virtual threads

Virtual threads (Java 21 trở lên là tính năng chính thức) giúp biểu diễn nhiều concurrent tasks mà không cần một OS thread cho mỗi task. JVM scheduler chạy virtual threads trên một tập carrier platform threads.

### 10.1. Virtual threads giảm một loại áp lực

Với blocking operations được hỗ trợ, virtual thread có thể unmount khỏi carrier trong khi chờ, cho phép carrier chạy virtual thread khác. Điều này giúp scale workload nhiều tác vụ chờ I/O mà không tạo số platform threads tương ứng.

### 10.2. Virtual threads không loại bỏ mọi giới hạn

- Carrier threads vẫn là OS threads.
- Database connections, HTTP connection pools, file descriptors và downstream concurrency vẫn hữu hạn.
- Native calls hoặc tình huống pinning có thể giữ carrier trong một số JDK/operation.
- CPU-bound tasks vẫn cần CPU capacity.
- Native libraries có thể tạo threads riêng.
- Quá nhiều in-flight tasks vẫn tiêu thụ heap, buffers và request state.

Virtual threads giảm chi phí platform-thread-per-task; chúng không làm native memory hoặc downstream capacity trở nên vô hạn.

### 10.3. Dùng semaphore để giới hạn dependency

Ví dụ giới hạn số operation đồng thời tới dependency:

~~~java
import java.util.concurrent.Semaphore;

public final class RemoteGate {
    private final Semaphore permits = new Semaphore(40);

    public Result callRemote(Request request) throws InterruptedException {
        permits.acquire();
        try {
            return invokeRemote(request);
        } finally {
            permits.release();
        }
    }

    private Result invokeRemote(Request request) {
        return new Result();
    }
}
~~~

Ví dụ cần bổ sung timeout/deadline và cancellation phù hợp trong ứng dụng thực. Semaphore giới hạn concurrency của dependency; nó không quản lý thread pool hay memory lifecycle.

### 10.4. Không pool virtual threads chỉ để tái sử dụng

Virtual-thread-per-task executor là pattern phổ biến. Thay vì giới hạn số virtual threads bằng pool size, hãy giới hạn tài nguyên thực sự khan hiếm bằng semaphore, connection pool hoặc bulkhead. Với CPU-intensive work, cần giới hạn parallelism theo CPU capacity.

## 11. Phân biệt các loại lỗi qua triệu chứng

| Triệu chứng | Khả năng chính | Bằng chứng cần lấy |
|---|---|---|
| Cannot reserve direct buffer memory | Direct buffer cap hoặc native allocation pressure | Direct BufferPoolMXBean, MaxDirectMemorySize, process/cgroup memory. |
| unable to create native thread | OS thread/PID limit hoặc native memory/stack shortage | Thread count, pids.current/max, process limits, NMT, RSS. |
| Process bị OOMKilled, không có Java OOME | Container/kernel memory limit | memory.events, pod/container state, kernel logs, RSS. |
| RSS tăng nhưng heap used ổn định | Native/mapped/direct/thread/library memory | NMT diff, buffer pools, thread count, OS mappings. |
| Direct pool tăng liên tục | Buffer retention/leak hoặc workload growth | BufferPoolMXBean trend, allocation paths, pool lifecycle. |
| Metaspace OOME | Class metadata/classloader retention | Metaspace stats, class loading/unloading, heap/classloader evidence. |
| Heap OOME | Java object retention/allocation | GC logs, heap dump, dominator tree. |

### 11.1. Direct buffer OOME nhưng process còn memory

Nếu DirectByteBuffer pool đã chạm MaxDirectMemorySize, tăng Xmx không giúp. Cần xác định buffer lifecycle và direct cap. Nếu workload hợp lệ cần nhiều hơn, đánh giá tăng cap cùng container memory budget.

### 11.2. Thread creation failure nhưng heap còn trống

Đếm platform threads, kiểm tra pids.max, RLIMIT_NPROC, TasksMax và stack/native memory. Heap free không cho biết OS còn khả năng tạo thread.

### 11.3. Container OOMKilled mà JVM không ghi OOME

Kernel có thể kill process trước khi JVM có cơ hội tạo exception hoặc flush log. Kiểm tra container status, memory.events và node logs; so sánh memory.current với memory.max.

## 12. Native Memory Tracking và OS metrics không thay thế nhau

NMT giúp theo dõi một số allocation do HotSpot quản lý. OS/cgroup metrics phản ánh memory theo accounting của hệ điều hành. BufferPoolMXBean phản ánh buffer pools được JVM công bố.

Ba góc nhìn này bổ sung cho nhau:

| Câu hỏi | Nguồn bằng chứng |
|---|---|
| Direct buffer pool có tăng không? | BufferPoolMXBean direct/mapped. |
| HotSpot native memory group nào tăng? | NMT summary/detail/diff. |
| Process RSS/virtual size tăng bao nhiêu? | /proc, OS process metrics. |
| Container có gần memory limit không? | cgroup memory.current/max/events. |
| Thread count tăng không? | Thread dump, /proc status, OS process tools. |
| PID cgroup đã chạm giới hạn chưa? | pids.current/max. |
| Native library allocation nào tăng? | Native profiler/library instrumentation; NMT có thể không bao phủ. |

Nếu OS RSS tăng nhưng NMT không tăng tương ứng, điều đó không chứng minh NMT sai; allocation có thể nằm ngoài phạm vi tracking của HotSpot.

## 13. Quy trình điều tra incident

1. **Ghi lại lỗi chính xác:** full OOME message, stack trace, timestamp và JVM exit status.
2. **Xác định vùng liên quan:** direct buffer, native memory, thread creation, heap hay Metaspace.
3. **Ghi nhận runtime:** JDK vendor/version, startup flags, OS/container và resource limits.
4. **Đọc heap metrics:** heap used/committed/max và GC logs để loại trừ hoặc xác nhận heap pressure.
5. **Đọc direct pools:** count, memoryUsed và totalCapacity cho direct/mapped.
6. **Đọc NMT:** summary và diff nếu NMT đã bật.
7. **Đọc process/container:** RSS, virtual size, memory.current/max/events.
8. **Đọc thread/PID:** thread count, thread dump, pids.current/max, process limits.
9. **Lập xu hướng:** so sánh baseline với thời điểm lỗi; tìm nhóm tăng liên tục hoặc burst.
10. **Xác định owner/lifecycle:** ai tạo buffer/thread/native allocation và ai chịu trách nhiệm release/shutdown?
11. **Thử một thay đổi có mục tiêu:** giới hạn concurrency, sửa release, tăng cap có cơ sở hoặc điều chỉnh OS/container limit.
12. **Kiểm thử tải dài hạn:** quan sát memory/thread count qua nhiều chu kỳ workload.
13. **Xác nhận recovery:** lỗi biến mất, resource usage ổn định và process còn headroom.

## 14. Khắc phục theo nguyên nhân

| Nguyên nhân | Hướng xử lý | Điều cần xác nhận |
|---|---|---|
| Direct buffers bị giữ lâu | Sửa ownership/reference lifecycle; giới hạn cache/pool. | Direct pool usage giảm hoặc ổn định sau workload. |
| Direct cap thấp hơn nhu cầu | Tính lại MaxDirectMemorySize và tổng memory budget. | Không vượt container limit; direct OOME không tái diễn. |
| Buffer pool không giới hạn | Bounded pool, backpressure, eviction và close lifecycle. | Capacity/pending wait có giới hạn. |
| JNI/native leak | Audit allocate/free, native library versions và ownership. | Native profiler/NMT/OS trend ổn định. |
| FFM segments không được close | Dùng Arena/scope và try-with-resources phù hợp. | Segment lifetime kết thúc đúng lúc. |
| Thread leak | Shutdown executor, scheduler, plugin threads; sửa lifecycle. | Thread count trở về baseline sau workload/redeploy. |
| Tạo quá nhiều platform threads | Bounded executor hoặc virtual threads phù hợp; giới hạn dependency. | Thread count, queue và downstream concurrency ổn định. |
| Stack quá lớn | Đánh giá -Xss trong staging và call depth. | Không có StackOverflowError; native footprint phù hợp. |
| PID limit quá thấp | Điều chỉnh cgroup/systemd/OS limit khi host còn capacity. | pids.current có headroom và memory vẫn an toàn. |
| Container memory limit quá thấp | Tính lại heap + native budget hoặc tăng limit có cơ sở. | Không bị OOMKilled và node có capacity. |

### 14.1. Không chỉ tăng giới hạn

Tăng MaxDirectMemorySize, Xss/PID limit hoặc container memory có thể làm triệu chứng biến mất tạm thời nhưng không sửa leak hoặc unbounded growth. Trước khi tăng, phải biết resource nào tăng, tốc độ tăng, owner và mức headroom còn lại.

### 14.2. Không giảm Xss một cách mù quáng

Stack size quá nhỏ có thể biến lỗi thread creation thành StackOverflowError hoặc lỗi native khó chẩn đoán. Đo call depth và kiểm thử code có recursion, framework proxies, reflection và JNI.

### 14.3. Không tạo thêm threads khi downstream đã bão hòa

Nếu request threads đang chờ DB/HTTP, tăng thread count có thể làm tăng in-flight requests và pressure lên dependency. Giới hạn concurrency và đặt deadline có thể hiệu quả hơn.

## 15. Foreign Function & Memory API và native lifecycle

Trên JDK 22 trở lên, Foreign Function & Memory (FFM) API đã là API chính thức để làm việc với native memory và native functions. Các JDK trước đó có phiên bản incubator/preview với contract khác.

### 15.1. Arena quản lý lifetime

Ví dụ cấp phát vùng nhớ có scope:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class NativeSegmentExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(1024);
            segment.set(ValueLayout.JAVA_BYTE, 0, (byte) 42);
            byte value = segment.get(ValueLayout.JAVA_BYTE, 0);
            System.out.println(value);
        }
    }
}
~~~

Khi try-with-resources kết thúc, Arena được đóng và segment thuộc scope đó không còn hợp lệ. Chọn confined/shared arena theo thread-access model và API JDK mục tiêu.

### 15.2. JNI ownership

JNI code phải quy định rõ:

- Hàm nào cấp phát memory.
- Bên nào sở hữu pointer.
- Ai gọi free và ở thời điểm nào.
- Pointer có thể được Java giữ qua callback hay không.
- Điều gì xảy ra khi exception hoặc cancellation.

Không giữ native pointer sau khi owner đã giải phóng vùng nhớ. Use-after-free và double-free có thể gây crash ngoài cơ chế Java exception.

### 15.3. Memory-mapped files

Mapped buffers có thể giữ file mappings và file resources. Giới hạn số mappings, quản lý file channel lifecycle và tránh giữ mapping lâu hơn cần thiết. Cơ chế unmap trực tiếp phụ thuộc JDK/API; tránh dựa vào internal cleaner APIs.

## 16. Monitoring và alerting

Nên theo dõi các nhóm metric:

| Nhóm | Metrics |
|---|---|
| Heap | used, committed, max, post-GC occupancy, GC time. |
| Direct buffers | direct count, memory used, total capacity. |
| Mapped buffers | mapped count, memory used/capacity nếu có. |
| Native memory | NMT committed/reserved theo nhóm, process RSS. |
| Container | memory.current/max/events, OOM counters. |
| Threads | platform thread count, peak count, thread start/failure rate. |
| PID limits | pids.current/max, systemd TasksMax hoặc OS limits. |
| Application | request rate, concurrency, queue depth, latency, errors. |

### 16.1. Cảnh báo theo xu hướng

Alert có thể kết hợp:

- Direct pool usage tăng liên tục hoặc gần cap.
- RSS tăng trong khi heap stable.
- NMT group tăng không trở về baseline.
- Thread count tăng không giảm sau workload.
- pids.current gần pids.max.
- memory.current gần memory.max.
- Native allocation/thread creation errors.

Đặt ngưỡng theo workload và container size. Một tỷ lệ cố định không phù hợp cho mọi ứng dụng.

### 16.2. JFR và thread events

JFR có thể ghi thread start/end, parks, CPU samples và một số runtime events tùy JDK/profile. Kiểm tra event availability bằng:

~~~bash
jcmd <pid> JFR.start name=resource-pressure settings=profile duration=120s filename=resource-pressure.jfr
jfr summary resource-pressure.jfr
jfr metadata resource-pressure.jfr
~~~

JFR không phải công cụ đo tổng quát mọi native malloc của bên thứ ba. Dùng NMT, OS/cgroup metrics và native profiler bổ sung khi cần.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Heap còn trống nghĩa process còn memory. | Native memory, direct buffers, stacks và container limit vẫn có thể cạn. |
| MaxDirectMemorySize giới hạn mọi off-heap memory. | Nó áp dụng cho direct-buffer allocations qua cơ chế tương ứng, không phải mọi JNI/native allocation. |
| Tăng Xmx sửa direct buffer OOME. | Xmx điều khiển Java heap, không thay direct memory cap. |
| RSS bằng tổng Java heap used. | RSS còn gồm native, stacks, mappings và các vùng khác. |
| Reserved memory đã chiếm hết RAM. | Reserved là address space; committed/resident là các góc nhìn khác. |
| NMT thấy mọi native allocation. | NMT theo dõi các nhóm HotSpot có instrumentation, không bao phủ mọi thư viện native. |
| Direct buffer được giải phóng ngay khi biến local hết scope. | Wrapper cần trở nên unreachable và cleanup không được đảm bảo tức thời. |
| System.gc() là cách giải phóng direct memory. | Không bảo đảm thời điểm và không phải lifecycle strategy. |
| Native thread OOME luôn do RAM vật lý hết. | PID/thread limits, stack/address space hoặc kernel resources cũng có thể gây lỗi. |
| Giảm Xss luôn an toàn. | Stack quá nhỏ có thể gây StackOverflowError hoặc native failures. |
| Virtual threads không có giới hạn tài nguyên. | Carrier threads, heap, native resources và downstream capacity vẫn hữu hạn. |
| OOMKilled luôn có Java OutOfMemoryError trong log. | Kernel có thể SIGKILL process trước khi JVM ghi exception. |
| Tăng thread pool giải quyết queue backlog. | Nếu downstream chậm, thêm threads có thể khuếch đại tải. |

## 18. Checklist chẩn đoán

- Full error message và stack trace là gì?
- JVM có ghi direct buffer memory OOME hay unable to create native thread không?
- JDK vendor/version và startup flags là gì?
- Heap used/committed/max có thực sự chạm giới hạn không?
- BufferPoolMXBean direct/mapped count, memoryUsed và totalCapacity ra sao?
- MaxDirectMemorySize được đặt hay dùng runtime default?
- NMT đã bật chưa; nhóm nào tăng giữa baseline và incident?
- Process RSS/VmSize và container memory.current/max ra sao?
- memory.events có OOM counter tăng không?
- Thread count hiện tại và peak là bao nhiêu?
- pids.current/max, RLIMIT_NPROC và TasksMax có headroom không?
- Thread dumps có cho thấy thread leak hoặc blocking lâu không?
- Direct buffers/pools có ownership và release lifecycle rõ không?
- JNI/native/FFM allocations có allocate/free hoặc close đối xứng không?
- Có workload burst hoặc concurrency tăng trước incident không?
- Thay đổi có được kiểm chứng bằng long-running load test không?

## 19. Bài thực hành: phân loại một sự cố native resource

Mục tiêu là xác định lỗi thuộc direct memory, native/process memory hay khả năng tạo platform threads.

### 19.1. Ghi baseline

Trên staging, ghi:

- JDK vendor/version và JVM flags.
- Heap used/committed/max.
- Direct/mapped BufferPoolMXBean metrics.
- Thread count.
- Process RSS/virtual size.
- Container memory và PID limits.
- NMT summary nếu đã bật.

### 19.2. Tạo workload direct buffer có giới hạn

Viết test tạo direct buffers theo nhiều kích thước, giữ references có chủ đích và quan sát pool metrics. Chạy trong process test riêng với giới hạn direct memory nhỏ có chủ đích. Không chạy bài thử làm cạn memory trên production.

Ví dụ khởi chạy:

~~~bash
java -XX:MaxDirectMemorySize=64m -jar direct-buffer-lab.jar
~~~

Giá trị 64 MiB chỉ dành cho lab. Quan sát thời điểm pool usage tiến gần cap và thông báo khi allocation bị từ chối.

### 19.3. Quan sát NMT và process metrics

Khởi chạy một JVM test với:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Lấy baseline và diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary scale=MB
~~~

Sau workload, chạy summary.diff và so sánh với RSS/cgroup. Ghi rõ nhóm nào NMT theo dõi được và phần chênh lệch chưa giải thích.

### 19.4. Quan sát thread creation

Trong môi trường test có PID limit an toàn, tạo platform threads với workload được giới hạn và theo dõi:

- Thread count.
- pids.current/max.
- RSS và native memory.
- Stack size.
- Lỗi khi start thread.

Không cố tạo thread vô hạn hoặc làm ảnh hưởng host dùng chung.

### 19.5. Viết kết luận

Với mỗi thử nghiệm, ghi:

- Error message.
- JVM/OS/container limits.
- Direct pool metrics.
- NMT summary/diff.
- RSS/cgroup metrics.
- Thread count/PID usage.
- Root cause.
- Remediation.
- Kết quả sau khi chạy lại cùng workload.

## 20. Tự kiểm tra

**Tình huống 1:** Java heap còn 2 GiB nhưng allocateDirect ném Cannot reserve direct buffer memory. Cần xem gì?

**Gợi ý:** BufferPoolMXBean direct usage, MaxDirectMemorySize và process/container native memory.

**Tình huống 2:** Direct pool còn dưới cap nhưng process bị OOMKilled. Có thể do đâu?

**Gợi ý:** Native libraries, thread stacks, mapped pages hoặc các vùng khác làm cgroup memory vượt limit.

**Tình huống 3:** JVM ném unable to create native thread trong khi heap used thấp. Kiểm tra gì?

**Gợi ý:** Thread count, pids.current/max, RLIMIT_NPROC, TasksMax, stack size và native memory headroom.

**Tình huống 4:** NMT không tăng nhưng RSS tăng liên tục. Kết luận gì?

**Gợi ý:** Chưa thể kết luận leak ở HotSpot. Kiểm tra native libraries/JNI, mapped regions và OS accounting vì NMT không bao phủ mọi allocation.

**Tình huống 5:** Direct buffer wrapper không còn biến local. Native memory có được giải phóng ngay không?

**Gợi ý:** Không được bảo đảm. Wrapper phải unreachable và cleanup/cleaner hoạt động theo runtime lifecycle.

**Tình huống 6:** Giảm Xss giúp tạo thêm threads nhưng sau đó có StackOverflowError. Vì sao?

**Gợi ý:** Stack budget đã thấp hơn nhu cầu call depth/recursion của workload.

**Tình huống 7:** Dùng virtual threads nhưng DB pool vẫn hết connection. Vì sao?

**Gợi ý:** Virtual threads không tăng database connection capacity; cần giới hạn concurrency tới dependency.

**Tình huống 8:** Container thoát với exit 137 nhưng không có Java OOME. Cần tìm bằng chứng nào?

**Gợi ý:** Container OOMKilled state, cgroup memory.events, memory.current/max và kernel logs.

## Kết luận

Thiếu direct memory, native memory và khả năng tạo luồng là ba biểu hiện khác nhau của resource pressure ngoài Java heap. Direct buffer OOME cần được đối chiếu với BufferPoolMXBean và MaxDirectMemorySize; native memory pressure cần nhìn NMT cùng RSS và cgroup memory; lỗi tạo native thread cần kiểm tra thread count, stack size, PID limits và OS resources. NMT chỉ theo dõi các nhóm HotSpot có instrumentation, còn direct buffers, JNI/native libraries, mapped regions và container accounting cần các nguồn metrics bổ sung. Platform threads tiêu thụ OS thread và stack resources; virtual threads giảm số carrier cần cho nhiều tác vụ blocking nhưng không loại bỏ giới hạn CPU, native memory hay downstream pools. Hãy xác định đúng resource owner, đo xu hướng qua cùng workload, sửa lifecycle/concurrency trước khi tăng giới hạn và xác nhận process còn headroom sau thay đổi.
