# Đối chiếu số liệu JVM với hệ điều hành trước khi kết luận rò rỉ

## 1. Vì sao một chỉ số memory không đủ để kết luận leak?

Khi process Java tăng bộ nhớ, câu hỏi đầu tiên không nên là “GC có bị lỗi không?” mà là **phần bộ nhớ nào đang tăng, được ai cấp phát và có được giải phóng hay tái sử dụng không?**

Một JVM process sử dụng nhiều vùng nhớ khác nhau:

- Java heap chứa object được quản lý bởi garbage collector.
- Metaspace chứa metadata của class và class loader.
- Code cache chứa mã máy do JIT compiler sinh ra.
- Thread stack và các cấu trúc native gắn với platform thread.
- Direct buffer và native allocation.
- JNI/native library allocation.
- Memory-mapped file, shared library và các vùng mapping khác.

Trong khi đó, hệ điều hành báo các chỉ số như virtual size, resident set, private bytes, commit, shared pages và memory của cgroup. Các chỉ số này có phạm vi và cách tính khác nhau.

Một process có RSS tăng nhưng heap sau GC ổn định chưa đủ để kết luận native memory leak. RSS có thể tăng vì direct buffer, thread stack, metaspace, code cache, JNI allocation, page residency hoặc file-backed mapping. Ngược lại, heap used tăng cũng chưa đủ kết luận leak nếu workload đang giữ cache, queue hoặc dữ liệu nghiệp vụ hợp lệ.

Mục tiêu của bài là ghép các số liệu JVM với số liệu OS/container theo cùng thời điểm, xác định vùng nào tăng, kiểm tra xu hướng và tìm chủ sở hữu của allocation trước khi kết luận.

## 2. Phân biệt các chỉ số memory cơ bản

### 2.1. Heap used, committed và max

Các số liệu heap thường có ý nghĩa:

- **Used:** dung lượng heap đang được sử dụng theo cách JVM báo cáo; có thể gồm object chết chưa được collection thu hồi.
- **Committed:** dung lượng JVM đã commit để heap sử dụng.
- **Max:** giới hạn heap tối đa JVM có thể sử dụng theo cấu hình/runtime.

Sau một collection, heap used thường giảm nếu collector thu hồi được object. Heap committed hoặc RSS không nhất thiết giảm cùng lúc vì JVM có thể giữ lại vùng đã commit để tái sử dụng.

### 2.2. Non-heap không đồng nghĩa với toàn bộ native memory

JMX MemoryMXBean báo heap và non-heap memory theo định nghĩa JVM. Non-heap thường gồm các pool như Metaspace và Code Cache tùy runtime.

Nhưng non-heap không phải là toàn bộ memory ngoài heap. Direct buffer, thread stack, JNI allocation, native library và memory mapping có thể nằm ngoài các pool non-heap mà JMX báo.

Vì vậy, không thể lấy heap used cộng non-heap used rồi coi đó là tổng RSS hoặc tổng native memory.

### 2.3. Virtual size, RSS, PSS và private memory

| Chỉ số | Ý nghĩa khái quát | Điều cần lưu ý |
|---|---|---|
| Virtual size / VSZ | Tổng không gian địa chỉ ảo process đã map/reserve | Có thể gồm vùng chưa resident hoặc chưa commit theo nghĩa vật lý |
| RSS / Working Set | Các trang hiện đang resident trong RAM | Có thể tính cả shared pages; không phải toàn bộ private memory |
| PSS | Shared page được chia theo tỷ lệ giữa các process dùng chung | Hữu ích khi phân tích chi phí thực của shared mapping trên Linux |
| Private bytes / private commit | Bộ nhớ commit riêng của process trên Windows | Không tương đương RSS; cần xem đúng counter |
| Commit size | Lượng bộ nhớ hệ thống cam kết hỗ trợ | Có thể khác RAM đang resident |

Không so sánh hai chỉ số khác định nghĩa như thể chúng phải bằng nhau. Ví dụ RSS có thể thấp hơn virtual size rất nhiều vì process reserve address space nhưng chưa chạm toàn bộ trang.

### 2.4. RSS tăng không đồng nghĩa allocation mới vẫn còn sống

Một số allocator native giữ lại arena hoặc page đã cấp cho process để tái sử dụng thay vì trả ngay cho OS. Sau khi object/native block được giải phóng, RSS có thể không giảm tức thì.

Ngoài ra, page đã được chạm có thể tiếp tục resident cho đến khi OS reclaim. Do đó, cần phân biệt:
- Bộ nhớ vẫn được ứng dụng tham chiếu.
- Bộ nhớ đã free nhưng allocator giữ để tái sử dụng.
- Bộ nhớ mapped/resident do file hoặc shared library.
- Bộ nhớ thuộc kernel/cgroup accounting nhưng không phải Java heap.

Xu hướng theo thời gian, allocation/free counter và profile quan trọng hơn một snapshot đơn lẻ.

## 3. Mô hình các vùng nhớ của JVM process

### 3.1. Java heap

Heap chứa object Java thông thường. GC log, MemoryMXBean, MemoryPoolMXBean, heap histogram và heap dump là các nguồn chính để phân tích heap.

Dấu hiệu cần điều tra:
- Heap after-GC tăng dần qua các chu kỳ tương đương.
- Retained size của cache/queue/map tăng theo thời gian.
- Object không còn cần thiết vẫn reachable từ GC roots.
- Allocation rate cao làm heap đầy nhanh dù after-GC ổn định.

Heap leak thường là object vẫn reachable ngoài ý muốn. Heap dump và dominator tree giúp tìm object giữ reference chain.

### 3.2. Metaspace và class loader

Metaspace chứa class metadata. Bộ nhớ có thể tăng khi ứng dụng load thêm class, tạo nhiều class loader hoặc sinh class động.

Các nguồn tăng thường gặp:
- Redeploy ứng dụng nhưng class loader cũ vẫn còn reachable.
- Dynamic proxy, bytecode generation hoặc framework tạo nhiều class.
- Plugin/script engine tạo class loader theo request hoặc tenant.
- Class loader leak giữ toàn bộ class metadata và object liên quan.

JMX có thể báo Metaspace/Compressed Class Space pool. jcmd VM.classloader_stats giúp xem thống kê class loader trên HotSpot. Nếu class loader count và metadata tăng qua các đợt deploy, cần kiểm tra reference giữ class loader cũ.

### 3.3. Code cache

JIT compiler lưu mã máy đã biên dịch trong code cache. Code cache tăng khi JVM compile nhiều method hoặc workload làm phát sinh nhiều compiled code.

Code cache không phải Java heap. Có thể xem memory pool qua JMX và flags/runtime diagnostics. Code cache đầy có thể làm JIT compilation bị hạn chế, nhưng không nên nhầm với heap leak.

### 3.4. Thread stack và native thread structures

Mỗi platform thread thường có native thread tương ứng và stack riêng. Tổng ngân sách stack phụ thuộc thread count, stack size, OS và cách reserve/commit.

Nếu thread count tăng, RSS hoặc virtual memory có thể tăng dù heap ổn định. Thread leak, executor tạo lặp lại hoặc thread bị block lâu có thể là nguồn tăng.

Virtual thread không tương đương một native thread cho mỗi virtual thread; khi phân tích OS thread count cần phân biệt carrier/platform thread với virtual thread count ở tầng Java.

### 3.5. Direct buffer và native allocation

ByteBuffer.allocateDirect cấp phát payload ngoài Java heap. Object wrapper vẫn ở heap nhưng dữ liệu backing nằm trong native memory.

Các nguồn khác:
- JNI code gọi malloc/native allocator.
- Netty hoặc thư viện networking quản lý direct buffer/pool riêng.
- Compression, crypto, database driver hoặc media library dùng native memory.
- Memory-mapped file qua FileChannel.map.
- Native runtime hoặc agent cấp phát memory.

GC có thể thu hồi wrapper/reference khi không còn reachable, nhưng native memory được giải phóng theo cơ chế cleaner/allocator tương ứng và thời điểm có thể không trùng với lần heap collection mà ta quan sát.

## 4. Đọc số liệu JVM bằng JMX

### 4.1. MemoryMXBean và MemoryPoolMXBean

Ví dụ Java lấy heap, non-heap và các memory pool:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

public final class JvmMemorySnapshot {
    private static void printUsage(String name, MemoryUsage usage) {
        if (usage == null) {
            return;
        }
        System.out.printf(
            "%s used=%d committed=%d max=%d%n",
            name, usage.getUsed(), usage.getCommitted(), usage.getMax()
        );
    }

    public static void main(String[] args) {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        printUsage("heap", memory.getHeapMemoryUsage());
        printUsage("nonHeap", memory.getNonHeapMemoryUsage());

        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            printUsage("pool:" + pool.getName(), pool.getUsage());
        }
    }
}
~~~

Giá trị max có thể là -1 nếu không xác định. Memory pool names và cách nhóm pool phụ thuộc collector/JDK.

### 4.2. BufferPoolMXBean cho direct và mapped buffer

Có thể quan sát buffer pool qua BufferPoolMXBean:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class BufferPoolSnapshot {
    public static void print() {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.printf(
                "%s count=%d memoryUsed=%d totalCapacity=%d%n",
                pool.getName(),
                pool.getCount(),
                pool.getMemoryUsed(),
                pool.getTotalCapacity()
            );
        }
    }
}
~~~

Các pool thường có tên như direct và mapped, nhưng tên và hỗ trợ phụ thuộc JDK. memoryUsed và totalCapacity là hai chỉ số khác nhau; chúng không nhất thiết bằng RSS hay số byte đã commit bởi OS.

Nếu direct buffer count/capacity tăng liên tục và không ổn định sau khi workload kết thúc, hãy kiểm tra vòng đời buffer, reference, pool cache và cleaner. Một pool có thể giữ buffer để tái sử dụng nên số liệu không nhất thiết về 0.

### 4.3. ThreadMXBean và thread count

Thread count giúp phát hiện native stack growth:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class ThreadSnapshot {
    public static void print() {
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        System.out.printf(
            "live=%d peak=%d started=%d daemon=%d%n",
            threads.getThreadCount(),
            threads.getPeakThreadCount(),
            threads.getTotalStartedThreadCount(),
            threads.getDaemonThreadCount()
        );
    }
}
~~~

Nếu live thread count tăng đồng thời RSS/virtual size tăng, hãy xem thread dump và OS thread count. Nhưng không kết luận toàn bộ chênh lệch memory đều là stack; thread còn có runtime structures và TLS.

### 4.4. JMX là snapshot, không phải allocation trace

JMX giúp trả lời “hiện tại pool đang dùng bao nhiêu?” nhưng thường không chỉ ra call path đã cấp phát vùng nhớ. Để tìm nguồn allocation, cần JFR, profiler, NMT detail, heap dump hoặc công cụ native phù hợp.

Thu thập snapshot theo chu kỳ và giữ timestamp đồng bộ với OS metrics. Một snapshot đơn lẻ không cho biết vùng nhớ tăng nhanh hay đã ổn định từ lâu.

## 5. Native Memory Tracking (NMT)

### 5.1. NMT theo dõi gì?

Native Memory Tracking là tính năng của HotSpot giúp phân loại một số nhóm native memory do JVM quản lý, chẳng hạn:
- Java Heap.
- Class/Metaspace.
- Thread.
- Code.
- GC.
- Compiler.
- Internal.
- Symbol và các nhóm runtime khác.

NMT hữu ích để xác định nhóm nào tăng giữa hai thời điểm. Nó có overhead và không bao phủ mọi allocation do thư viện native bên thứ ba tự thực hiện.

### 5.2. Bật NMT từ lúc JVM khởi chạy

NMT phải được bật khi JVM khởi động; không thể bật hồi tố cho các allocation đã xảy ra.

Chế độ summary:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Chế độ detail cung cấp thêm call-site information nhưng overhead và lượng dữ liệu lớn hơn:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

Chọn mức theo nhu cầu và đánh giá overhead trước khi dùng trên production.

### 5.3. Lấy baseline và so sánh delta

Sau khi ứng dụng ổn định:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Sau một khoảng tải:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

Nếu bật detail, có thể xem chi tiết và diff theo hỗ trợ của JDK:

~~~bash
jcmd <pid> VM.native_memory detail
jcmd <pid> VM.native_memory detail.diff
~~~

NMT phân biệt reserved và committed trong một số nhóm. Reserved là vùng address space JVM dành trước; committed là phần đã commit theo cách runtime báo cáo. Không được cộng reserved vào RSS như thể toàn bộ đã nằm trong RAM.

### 5.4. Giới hạn của NMT

NMT không phải bộ đếm tổng quát cho mọi native allocation. Một thư viện JNI tự gọi allocator hoặc map file có thể không xuất hiện đầy đủ trong nhóm NMT tương ứng.

Nếu RSS tăng nhưng NMT ổn định:
- Kiểm tra direct/mapped buffer qua BufferPoolMXBean.
- Kiểm tra native library/JNI allocation bằng profiler hoặc allocator diagnostics.
- Kiểm tra memory-mapped file và shared mapping.
- Kiểm tra cgroup file cache/kernel memory.
- Kiểm tra allocator fragmentation/arena retention.

Không kết luận “OS sai” chỉ vì NMT không khớp RSS; hai công cụ đo các phạm vi khác nhau.

## 6. Đo process memory trên Linux

### 6.1. Lấy snapshot process

Các lệnh thường dùng:

~~~bash
# RSS, virtual size và số thread
ps -o pid,rss,vsz,nlwp,comm -p <pid>

# Tổng quan memory và thread của process
grep -E 'VmPeak|VmSize|VmRSS|VmHWM|VmData|VmStk|VmSwap|Threads' /proc/<pid>/status

# Tổng hợp mapping theo process
cat /proc/<pid>/smaps_rollup
~~~

Đơn vị của một số trường trong /proc/<pid>/status là KiB. VmSize là virtual size; VmRSS là resident set; VmHWM là peak RSS. Các trường và khả năng chi tiết phụ thuộc kernel.

### 6.2. RSS, PSS và private clean/dirty

smaps_rollup có thể cung cấp:
- Rss: tổng resident pages.
- Pss: resident pages được chia theo tỷ lệ mapping share.
- Private_Clean/Private_Dirty.
- Shared_Clean/Shared_Dirty.
- Swap.

PSS hữu ích khi process dùng nhiều shared library hoặc shared mapping. Private dirty tăng có thể gợi ý private pages tăng, nhưng cần đối chiếu mapping và nguồn cấp phát.

Để xem từng mapping, dùng /proc/<pid>/smaps hoặc pmap -x <pid>. Phân tích mapping giúp phân biệt anonymous memory, heap, stack, file-backed mapping và shared library.

### 6.3. Không đọc VSZ như RAM đang dùng

Một JVM có thể reserve vùng address space lớn cho heap hoặc compressed class space. VSZ tăng không nhất thiết làm RSS tăng tương ứng.

Ngược lại, anonymous pages đã được chạm có thể làm RSS tăng dù heap used không đổi. Luôn xem RSS/PSS và mapping, không dùng VSZ làm đại diện duy nhất cho memory pressure.

### 6.4. Kiểm tra thread và stack mapping

So sánh:
- Threads trong /proc/<pid>/status.
- nlwp trong ps.
- Stack mapping trong smaps.
- Thread dump JVM.

Nếu số OS thread tăng cùng stack mappings, kiểm tra thread leak hoặc executor lifecycle. Stack reservation/commit phụ thuộc OS/JVM nên không nhân thread count với Xss rồi coi đó là RSS chính xác.

## 7. Đối chiếu memory accounting của cgroup/container

### 7.1. Xác định cgroup của process

Trên Linux:

~~~bash
cat /proc/<pid>/cgroup
~~~

Đường dẫn cgroup và mount point phụ thuộc cgroup v1/v2, namespace và container runtime. Không giả định file ở /sys/fs/cgroup root luôn tương ứng đúng process nếu container dùng subdirectory.

### 7.2. Cgroup v2 memory metrics

Các file thường cần xem trong cgroup tương ứng:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Nếu process thuộc một sub-cgroup, thay đường dẫn bằng cgroup thực tế.

- memory.current: memory hiện đang được charge cho cgroup.
- memory.max: giới hạn cgroup; giá trị max có nghĩa không đặt giới hạn tại cấp đó.
- memory.events: các sự kiện như high/max/oom/oom_kill tùy kernel.
- memory.stat: phân rã một số loại memory như anon, file, kernel và các thành phần khác.

Cgroup memory không chỉ là Java heap hay process RSS. File cache, kernel memory và các process khác trong cùng cgroup có thể góp phần vào tổng charge.

### 7.3. Phân biệt anon và file cache

Trong memory.stat, anonymous memory thường liên quan heap/native anonymous mapping/stack; file memory liên quan page cache và file-backed mapping. Kernel memory có thể gồm một số cấu trúc kernel được charge.

Nếu memory.current tăng nhưng process RSS ổn định, xem memory.stat, process cùng cgroup và file cache. Có thể nguồn tăng nằm ở sidecar hoặc file I/O, không phải JVM.

Nếu cgroup oom_kill tăng, process có thể bị OS kết thúc mà không có Java OutOfMemoryError. Cần xem container events và kernel/runtime logs.

### 7.4. CPU throttling cũng ảnh hưởng phép đo memory

GC và application thread bị throttling có thể kéo dài thời gian object/task tồn tại, làm queue và in-flight request tích tụ. Điều này có thể làm live set và memory tăng gián tiếp.

Do đó, khi phân tích memory growth trong container, đối chiếu CPU quota/throttling và queue depth, không chỉ memory counters.

## 8. Đối chiếu trên Windows

Trên Windows, các chỉ số thường được dùng gồm:
- Working Set: các trang process đang resident.
- Private Working Set: phần working set riêng.
- Private Bytes: private committed memory.
- Commit Size: bộ nhớ commit được gán cho process.
- Virtual Size: không gian địa chỉ ảo.

Có thể lấy snapshot cơ bản bằng PowerShell:

~~~powershell
$process = Get-Process -Id <pid>
[pscustomobject]@{
    Id = $process.Id
    ProcessName = $process.ProcessName
    WorkingSet64 = $process.WorkingSet64
    PrivateMemorySize64 = $process.PrivateMemorySize64
    VirtualMemorySize64 = $process.VirtualMemorySize64
    ThreadCount = $process.Threads.Count
}
~~~

Tên property và cách hiển thị phụ thuộc .NET/PowerShell version. Dùng Performance Monitor để theo dõi counters theo thời gian và VMMap/Sysinternals nếu cần phân rã virtual memory theo loại mapping.

Không so sánh Working Set trực tiếp với heap used. Working Set là resident memory của process; heap used là object memory theo JVM. Private Bytes cũng khác RSS vì không tính theo cùng một định nghĩa.

## 9. Direct buffer và memory-mapped file

### 9.1. Direct ByteBuffer

ByteBuffer.allocateDirect tạo buffer có payload nằm ngoài heap:

~~~java
import java.nio.ByteBuffer;

public final class DirectBufferExample {
    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024 * 1024);
        buffer.putInt(0, 123);
        System.out.println(buffer.getInt(0));
    }
}
~~~

Object ByteBuffer vẫn là Java object, nhưng backing memory không nằm trong Java heap. Vì vậy:
- Heap used có thể tăng rất ít so với payload direct buffer.
- Process RSS/native memory có thể tăng đáng kể khi buffer pages được chạm.
- Buffer pool metrics giúp quan sát count/capacity/memoryUsed.
- Giải phóng phụ thuộc vòng đời wrapper và cơ chế cleaner/runtime; không nên dựa vào GC timing như một API deterministic free.

### 9.2. Giới hạn direct memory

HotSpot có flag MaxDirectMemorySize để đặt giới hạn cho direct buffer allocation theo runtime hỗ trợ. Giá trị mặc định và cách xác định có thể phụ thuộc JDK. Kiểm tra flags và tài liệu đúng phiên bản.

Direct buffer allocation có thể thất bại dù heap còn nhiều chỗ nếu direct memory limit hoặc native memory budget đã cạn. Thông báo lỗi thường khác heap OOME; cần đọc exception và BufferPoolMXBean cùng RSS.

### 9.3. Memory-mapped file

FileChannel.map tạo mapping vào address space process. Trang file có thể chỉ trở thành resident khi được truy cập. Memory mapping có thể làm VSZ tăng trước RSS; khi pages được chạm, RSS và cgroup file memory có thể tăng.

Khi mapping được unmap/đóng, OS có thể reclaim pages theo chính sách riêng. File cache vẫn có thể tồn tại sau khi process không còn dùng mapping; điều này không tự chứng minh leak trong JVM.

### 9.4. Pooling và retention

Một thư viện có thể giữ direct buffer trong pool để tái sử dụng. MemoryUsed không giảm về 0 sau khi request hoàn tất có thể là hành vi pooling có chủ đích.

Kiểm tra:
- Pool có giới hạn không?
- Có eviction hoặc trim policy không?
- Count/capacity ổn định sau warmup hay tăng vô hạn?
- Có buffer bị giữ bởi request/task chưa hoàn tất?
- Có metric riêng của thư viện để xem arena/chunk/cache?

Chỉ gọi là leak khi có bằng chứng tài nguyên không còn cần thiết vẫn bị giữ hoặc allocator không thể tái sử dụng theo thiết kế.

## 10. JNI và native library allocation

### 10.1. Vì sao native leak không xuất hiện trong heap dump?

JNI code hoặc native library có thể gọi malloc, new, allocator riêng hoặc map memory. Các block này không phải Java object nên heap dump không liệt kê chúng như object graph.

Một Java wrapper có thể vẫn reachable hoặc đã unreachable trong khi native allocation tương ứng có vòng đời riêng. Nếu wrapper được thu hồi nhưng native resource không được release đúng cách, process memory có thể tăng dù heap after-GC ổn định.

### 10.2. Những nguồn cần kiểm tra

- JNI code thiếu cặp allocate/free.
- Native handle không được close.
- Cleaner/finalization-based cleanup không kịp hoặc không được thiết kế đúng.
- Thư viện native giữ cache/arena.
- Native allocator fragmentation.
- Library tạo thread hoặc mapping riêng.
- Compression, crypto, database driver và networking native transport.

### 10.3. Công cụ native

Tùy OS và allocator, có thể cần:
- Native allocation profiler.
- AddressSanitizer/LeakSanitizer trong build test phù hợp.
- Valgrind/Massif trên Linux khi workload và môi trường cho phép.
- Heap profiler của allocator (jemalloc/tcmalloc) nếu thư viện dùng chúng.
- Vendor-specific diagnostics cho JNI/native library.

Các công cụ này có overhead đáng kể và thường phù hợp với test/reproduction riêng. NMT không thay thế profiler cho mọi thư viện native.

### 10.4. Đóng resource một cách tường minh

Đối với file, socket, channel, native handle và resource có API close, ưu tiên quản lý vòng đời tường minh:

~~~java
try (var channel = java.nio.channels.FileChannel.open(
        java.nio.file.Path.of("data.bin"),
        java.nio.file.StandardOpenOption.READ)) {
    // Đọc dữ liệu và đóng channel khi rời scope.
}
~~~

Cleaner/finalizer không nên là cơ chế chính để giải phóng tài nguyên có giới hạn. Hãy đóng resource theo lifecycle của ứng dụng.

## 11. Phân biệt các dạng memory growth

| Dạng tăng | Số liệu thường thấy | Bước điều tra tiếp theo |
|---|---|---|
| Java heap retention | Heap after-GC tăng; retained size/dominator tăng | Heap dump, GC roots, cache/queue lifecycle |
| Allocation churn | Allocation rate cao; after-GC tương đối ổn định | JFR allocation profile, hot call path |
| Metaspace/class loader | Metaspace và class loader count tăng | VM.classloader_stats, class unloading, redeploy lifecycle |
| Code cache | Code cache used tăng | Code cache pool/flags, compilation activity |
| Direct buffer | BufferPool memoryUsed/capacity và RSS tăng | Buffer lifecycle, pool metrics, direct memory limit |
| Thread stack | Thread count và stack/virtual memory tăng | Thread dump, executor lifecycle, Xss |
| JNI/native allocation | RSS/private memory tăng, heap/NMT có thể ổn định | Native profiler, JNI ownership, allocator metrics |
| Memory-mapped/file cache | VSZ/RSS hoặc cgroup file tăng | smaps, memory.stat, mapping lifecycle |
| Allocator retention/fragmentation | RSS cao dù application allocation giảm | Allocator stats, reuse behavior, long observation |
| Cgroup/sidecar memory | Cgroup current tăng nhưng JVM process metrics ít đổi | memory.stat, process list, sidecar/kernel charge |

Các dấu hiệu trong bảng là gợi ý, không phải bằng chứng tuyệt đối. Một process có thể có nhiều nguồn tăng đồng thời.

## 12. Quy trình điều tra trước khi kết luận leak

### 12.1. Đồng bộ thời gian và workload

Thu thập JVM và OS metrics cùng timestamp, cùng sampling interval. Ghi lại traffic, request concurrency, queue depth, deployment/restart, cache warmup và batch phase.

So sánh các cửa sổ workload tương đương. Nếu tải tăng gấp đôi, RSS tăng cũng có thể là hệ quả hợp lệ của nhiều request in-flight.

### 12.2. Bước 1: xác định phạm vi tăng

Hỏi:
- Heap used có tăng không?
- Heap after-GC có tăng không?
- Non-heap pool nào tăng?
- BufferPool memoryUsed/capacity có tăng không?
- NMT category nào tăng?
- RSS/PSS/private bytes có tăng không?
- Cgroup anon/file/kernel phần nào tăng?
- Có thread count hoặc mapping count tăng không?

Không gộp tất cả thành một metric memory.

### 12.3. Bước 2: phân loại heap hay ngoài heap

Nếu heap after-GC tăng:
- Lấy histogram/heap dump.
- Xem retained size và dominator tree.
- Tìm GC root giữ object.
- Kiểm tra cache, static field, ThreadLocal, queue, listener và class loader.

Nếu heap ổn định nhưng RSS tăng:
- Xem NMT summary.diff.
- Xem BufferPoolMXBean.
- Kiểm tra thread count/stack.
- Xem metaspace/code cache.
- Đối chiếu /proc/<pid>/smaps_rollup hoặc Windows private/working set.
- Kiểm tra native library và memory mapping.

### 12.4. Bước 3: tìm tốc độ tăng và chủ sở hữu

Một leak thường biểu hiện bằng xu hướng tăng qua các chu kỳ workload tương đương hoặc qua nhiều giờ/ngày. Nhưng allocator cache có thể tăng lúc warmup rồi ổn định.

Tìm:
- Delta bytes/minute hoặc bytes/request.
- Pool count/capacity qua thời gian.
- Allocation/free count nếu công cụ hỗ trợ.
- Class loader/thread/mapping count.
- Native allocation call site.
- Ownership/lifecycle của object hoặc handle.

### 12.5. Bước 4: kiểm tra giải phóng và tái sử dụng

Không chỉ hỏi “có giảm về 0 không?”. Hỏi:
- Resource có được close/free theo API không?
- Pool có giữ để tái sử dụng theo thiết kế không?
- Allocator có thể tái sử dụng block cho allocation tiếp theo không?
- Có giới hạn/eviction policy không?
- Sau khi tải giảm và chờ đủ lâu, usage có ổn định không?
- Có process/cgroup khác góp phần vào memory charge không?

Một pool ổn định ở mức high-water mark có thể là retention có chủ đích. Một pool tiếp tục tăng sau mỗi đợt tải và không có giới hạn là dấu hiệu cần điều tra sâu.

### 12.6. Bước 5: tạo reproduction có kiểm soát

Giảm bài toán thành workload nhỏ:
- Lặp lại request/task gây tăng memory.
- Đo baseline trước và sau mỗi batch.
- Chụp JVM metrics, NMT, RSS/cgroup và allocation profile.
- Dừng tạo tải, quan sát khả năng ổn định/reuse.
- Thử đóng resource rõ ràng hoặc tắt thành phần nghi ngờ.
- So sánh với build có fix trong cùng điều kiện.

Không chạy stress/OOM test trên production chỉ để chứng minh leak.

## 13. Công cụ và lệnh tổng hợp

### 13.1. HotSpot command

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.classloader_stats
jcmd <pid> Thread.print -l
jcmd <pid> JFR.start name=memory-investigation settings=profile duration=60s filename=memory.jfr
jfr summary memory.jfr
~~~

Các lệnh và output phụ thuộc JDK/vendor. NMT phải được bật lúc JVM khởi chạy. Heap histogram/dump và một số lệnh có thể gây pause hoặc tiêu thụ thêm memory; cân nhắc môi trường và thời điểm.

### 13.2. Linux snapshot

~~~bash
ps -o pid,rss,vsz,nlwp,comm -p <pid>
grep -E 'VmPeak|VmSize|VmRSS|VmHWM|VmData|VmStk|VmSwap|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
cat /proc/<pid>/cgroup
~~~

Với cgroup v2, kiểm tra trong cgroup thực tế:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Đường dẫn có thể nằm dưới subdirectory; xác định từ /proc/<pid>/cgroup và mount namespace.

### 13.3. Windows snapshot

~~~powershell
$process = Get-Process -Id <pid>
$process | Select-Object Id, ProcessName, WorkingSet64, PrivateMemorySize64, VirtualMemorySize64
$process.Threads.Count
~~~

Kết hợp Performance Monitor hoặc VMMap để phân tích chi tiết mapping và private/shared pages.

## 14. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| RSS tăng nghĩa là Java heap leak | RSS bao gồm nhiều loại resident memory ngoài heap |
| Heap used + non-heap used bằng process memory | JMX không bao gồm mọi native allocation, mapping và shared page |
| VSZ lớn nghĩa là process đang dùng từng đó RAM | Virtual address space có thể được reserve/map nhưng chưa resident |
| Heap after-GC ổn định chứng minh không có leak | Direct buffer, JNI, thread, metaspace và mapping vẫn có thể tăng |
| NMT là tổng native memory chính xác | NMT không bao phủ mọi allocation của thư viện bên thứ ba |
| GC sẽ giải phóng direct buffer ngay | Cleanup phụ thuộc wrapper/cleaner và allocator lifecycle |
| RSS không giảm sau khi free chứng minh leak | Allocator có thể giữ arena/page để tái sử dụng; OS có thể reclaim sau |
| Container memory chỉ là RSS của JVM | Cgroup có thể tính file cache, kernel và process khác |
| Thread count tăng chỉ là heap tăng | Platform thread còn dùng native stack và runtime resources |
| Heap dump cho thấy mọi native allocation | Heap dump tập trung vào Java heap object graph |
| Memory pool không về 0 nghĩa là leak | Pool có thể giữ capacity để reuse |
| Một snapshot đủ để kết luận | Cần trend, workload context, ownership và allocation/free evidence |

## 15. Mẫu báo cáo điều tra memory growth

Ghi kết quả theo một mẫu thống nhất:

~~~text
Incident / experiment:
Application build:
JDK vendor/version:
OS/kernel:
Container/cgroup:
Observation window:
Workload and traffic:

JVM:
  Heap used/committed/max:
  Heap after-GC trend:
  Non-heap pools:
  Direct/mapped buffer:
  Thread count:
  NMT baseline/diff:

Operating system:
  RSS/PSS/private bytes:
  Virtual size:
  Anonymous/file/kernel memory:
  Thread count:
  Mapping summary:

Growth rate:
Suspected owner:
Evidence:
Alternative explanations:
Reproduction:
Release/cleanup behavior:
Decision: LEAK CONFIRMED / EXPECTED RETENTION / INCONCLUSIVE
Next action:
~~~

Chỉ dùng LEAK CONFIRMED khi có bằng chứng về resource/object không còn cần thiết nhưng vẫn bị giữ hoặc không được giải phóng theo lifecycle dự kiến. Nếu chỉ thấy RSS tăng mà chưa xác định owner, ghi INCONCLUSIVE.

## 16. Ghi nhớ

JVM và hệ điều hành nhìn memory qua các lăng kính khác nhau. Heap used, non-heap pools, NMT, direct buffer metrics, thread count, RSS/PSS/private bytes, virtual size và cgroup memory không đo cùng một phạm vi. Không thể cộng hoặc thay thế chúng một cách tùy tiện.

Khi process Java tăng memory, hãy đồng bộ timestamp và workload, xác định metric nào tăng, phân loại heap/non-heap/native/mapping/container, rồi tìm tốc độ tăng và chủ sở hữu. Heap after-GC tăng gợi ý retention trong Java heap; RSS tăng trong khi heap ổn định yêu cầu kiểm tra direct buffer, thread stack, metaspace, JNI/native allocation, mapping, allocator và cgroup accounting.

Chỉ kết luận leak khi có evidence về object hoặc resource không còn cần thiết nhưng vẫn bị giữ, hoặc allocation không được giải phóng/tái sử dụng theo thiết kế. Nếu chưa tìm được owner, tiếp tục đo và ghi nhận là chưa đủ bằng chứng. Đối chiếu nhiều lớp số liệu giúp tránh sửa nhầm GC khi nguyên nhân nằm ở native library, buffer pool, thread lifecycle hoặc memory accounting của hệ điều hành.
