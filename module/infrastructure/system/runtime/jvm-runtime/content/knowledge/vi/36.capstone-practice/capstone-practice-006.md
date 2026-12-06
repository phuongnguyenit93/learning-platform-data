# Đối chiếu heap, Metaspace, direct memory và RSS trên cùng tiến trình

Một JVM process dùng nhiều vùng nhớ với cách quản lý và cách đo khác nhau. Heap chứa Java objects; Metaspace lưu class metadata; direct buffers và các thư viện JNI có thể dùng native memory; thread stacks, code cache và cấu trúc nội bộ của HotSpot cũng nằm ngoài heap. Hệ điều hành lại quan sát tiến trình qua các metric như RSS và PSS. Vì các metric này nhìn cùng một tiến trình từ những góc độ khác nhau, việc đọc riêng từng con số hoặc cộng chúng lại có thể dẫn đến kết luận sai.

Để điều tra memory pressure, cần lấy các số liệu trên cùng PID và gần cùng thời điểm, hiểu rõ ý nghĩa của used, committed, reserved và resident, sau đó đối chiếu JVM metrics với NMT, OS mappings và cgroup counters. Heap used tăng không có nghĩa RSS tăng cùng tỷ lệ; RSS tăng không chứng minh Java heap leak; NMT ổn định cũng không loại trừ native allocation của thư viện bên thứ ba.

Bài học thuộc phần Thực hành tổng hợp của module RUNTIME_JVM_RUNTIME. Nội dung xây dựng quy trình thực hành để thu thập và đối chiếu heap, Metaspace, direct memory và RSS trên cùng tiến trình, nhận diện nguồn memory growth, tránh double counting và lập báo cáo có thể kiểm chứng.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt Java heap, Metaspace, direct memory, native memory và RSS/PSS.
- Đọc heap used, committed và max bằng JVM management APIs hoặc jcmd.
- Đọc Metaspace và class-space metrics, đồng thời nhận diện class loader retention.
- Theo dõi direct và mapped buffer bằng BufferPoolMXBean.
- Lấy RSS/PSS và memory mappings của đúng process trên Linux.
- Đối chiếu process RSS với cgroup memory trong container.
- Dùng NMT đúng phạm vi và hiểu những allocation nó không theo dõi.
- Thu thập snapshot đồng bộ để tránh so sánh các thời điểm khác nhau.
- Giải thích các mẫu số liệu thường gặp mà không cộng trùng metric.
- Viết báo cáo memory accounting với bằng chứng, giả thuyết và giới hạn kết luận.

## 1. Bản đồ bộ nhớ của một JVM process

Một JVM process không chỉ có Java heap. Mô hình khái quát:

~~~text
JVM process
|
+-- Java heap
|   +-- Java objects
|   +-- arrays
|   +-- object graphs
|
+-- Metaspace / compressed class space
|   +-- class metadata
|   +-- class loader related metadata
|
+-- Direct / mapped buffers
|   +-- direct ByteBuffer backing memory
|   +-- mapped file regions
|
+-- HotSpot native memory
|   +-- thread stacks
|   +-- code cache
|   +-- GC structures
|   +-- compiler and runtime structures
|
+-- Native libraries / JNI
|   +-- malloc/new allocations
|   +-- native allocator arenas
|   +-- library-specific caches
|
+-- OS mappings and shared pages
    +-- shared libraries
    +-- file-backed mappings
    +-- other process mappings
~~~

Các vùng trên có thể được đo bởi những công cụ khác nhau. Một số metric là thành phần của metric khác; ví dụ RSS là tổng trang resident của process, nên có thể bao gồm trang heap, Metaspace, direct buffer, thread stack và native library.

### 1.1. Bốn khái niệm cần phân biệt

- **Heap:** vùng JVM quản lý để lưu Java objects. GC theo dõi reachability và thu hồi object không còn reachable.
- **Metaspace:** vùng native memory dùng cho class metadata trong HotSpot. Class loader và class unloading ảnh hưởng vòng đời của vùng này.
- **Direct memory:** vùng backing memory ngoài Java heap được dùng bởi direct buffers và một số API. Direct buffer wrapper vẫn là Java object trên heap.
- **RSS:** lượng trang của process hiện resident trong RAM theo cách hệ điều hành báo cáo. RSS không phân loại theo khái niệm Java.

### 1.2. Một metric không trả lời mọi câu hỏi

| Metric | Trả lời câu hỏi | Không trả lời trực tiếp |
|---|---|---|
| Heap used | Java heap đang dùng bao nhiêu theo JVM? | Native memory của JNI library đang dùng bao nhiêu? |
| Metaspace used | Class metadata usage được JVM báo là bao nhiêu? | RSS của riêng Metaspace là bao nhiêu? |
| Direct buffer memoryUsed | Buffer pool được JVM công bố đang dùng bao nhiêu? | Mọi native allocation của process là bao nhiêu? |
| NMT committed | HotSpot đã commit bao nhiêu trong các category được theo dõi? | Tổng RAM resident của process |
| RSS | Bao nhiêu trang của process đang resident? | Object nào giữ heap sống? |
| PSS | Resident pages được phân bổ theo tỷ lệ shared pages ra sao? | Phân loại memory theo JVM subsystem |
| cgroup memory.current | Cgroup đang bị tính bao nhiêu memory? | Chỉ riêng một JVM process dùng bao nhiêu heap? |

## 2. Đọc heap metrics

Java heap chứa object và array. JVM quản lý vùng này bằng collector được cấu hình hoặc chọn tự động.

### 2.1. Used, committed và max

Heap usage thường có ba giá trị:

- **used:** lượng heap đang được sử dụng theo số liệu JVM tại thời điểm lấy mẫu.
- **committed:** lượng heap mà JVM đã commit để có thể dùng.
- **max:** giới hạn heap tối đa mà JVM có thể dùng theo cấu hình/runtime; có thể không xác định trong một số trường hợp.

Thông thường:

\[
\text{used} \leq \text{committed} \leq \text{max}
\]

Đây là quan hệ thường gặp, nhưng cần đọc giá trị thực tế và cách JVM/collector báo cáo.

Used không đồng nghĩa với live set sau GC. Trước GC, used có thể bao gồm object đã chết nhưng chưa được thu gom. Sau một chu kỳ GC, used thường giảm và có thể gần hơn với lượng object còn sống, nhưng kết quả phụ thuộc collector, thời điểm và mức độ concurrent collection.

### 2.2. Lấy heap usage bằng jcmd

Với HotSpot:

~~~bash
jcmd <pid> GC.heap_info
~~~

Lệnh này cho thông tin heap theo collector và JDK đang chạy. Đầu ra có thể khác giữa G1, Parallel, ZGC, Shenandoah và các phiên bản JDK.

Có thể lấy thêm JVM flags:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Điều này giúp xác định Xms, Xmx, collector và các flag ảnh hưởng heap.

### 2.3. Đọc heap qua Management API

Java Management API cung cấp MemoryMXBean:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class HeapSnapshot {
    public static void print() {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.printf(
                "heap used=%d committed=%d max=%d%n",
                heap.getUsed(),
                heap.getCommitted(),
                heap.getMax());
    }
}
~~~

Các giá trị trả về tính bằng byte. Nếu max là -1, JVM không cung cấp giới hạn xác định qua metric đó; không diễn giải -1 thành memory bằng 0.

### 2.4. Heap used tăng có phải leak không?

Không nhất thiết. Heap used có thể tăng vì:

- Allocation burst chưa đến kỳ GC.
- Cache đang warmup.
- Tải hoặc concurrency tăng.
- Live set thực sự tăng do object retention.
- Collector chưa hoàn tất concurrent cycle.

Để tìm leak, quan sát xu hướng sau các chu kỳ GC tự nhiên, heap histogram, heap dump và root paths. Không ép System.gc() trong production chỉ để lấy một con số đẹp; thao tác đó thay đổi hành vi đang điều tra và không bảo đảm mọi object sẽ được thu hồi.

## 3. Đọc Metaspace và class-space metrics

Metaspace là native memory dùng để lưu class metadata trong HotSpot. Nó không nằm trong Java heap. Việc nạp class và vòng đời class loader ảnh hưởng đến mức sử dụng Metaspace.

### 3.1. Used, committed và reserved

Tương tự các vùng memory khác, Metaspace có thể được nhìn qua các giá trị usage và NMT:

- Used: phần metadata đang được sử dụng theo cách JVM báo cáo.
- Committed: phần memory JVM đã commit cho Metaspace.
- Reserved: không gian địa chỉ đã reserve cho vùng tương ứng.

Reserved không phải RAM resident. Committed cũng không đồng nghĩa RSS.

### 3.2. Lấy Metaspace qua MemoryPoolMXBean

Tên memory pool thay đổi theo JVM/version, vì vậy không nên hardcode duy nhất một tên:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

public final class MetaspaceSnapshot {
    public static void print() {
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            String name = pool.getName();
            if (name.toLowerCase().contains("meta")
                    || name.toLowerCase().contains("class")) {
                MemoryUsage usage = pool.getUsage();
                if (usage != null) {
                    System.out.printf(
                            "%s used=%d committed=%d max=%d%n",
                            name,
                            usage.getUsed(),
                            usage.getCommitted(),
                            usage.getMax());
                }
            }
        }
    }
}
~~~

Các pool thường gặp trên HotSpot gồm Metaspace và Compressed Class Space, nhưng tên và khả năng hiển thị phụ thuộc runtime.

### 3.3. Khi Metaspace tăng

Nguyên nhân có thể gồm:

- Ứng dụng nạp thêm class hợp lệ khi startup hoặc warmup.
- Framework tạo proxy hoặc generated class.
- Plugin được nạp bởi class loader riêng.
- Class loader cũ không được thu hồi vì còn reference sống.
- Redeploy/reload lặp lại làm tích lũy class loader.

Nếu Metaspace tăng qua nhiều lần reload, kiểm tra class loader lifecycle, static references, thread context class loader, JNI global references và callback registry.

### 3.4. Giới hạn Metaspace

Có thể cấu hình giới hạn bằng MaxMetaspaceSize và các tùy chọn liên quan class space, nhưng giới hạn quá thấp có thể gây OutOfMemoryError: Metaspace hoặc lỗi class loading. Không giảm giới hạn chỉ để giảm RSS nếu chưa hiểu nhu cầu class metadata và class unloading.

### 3.5. Công cụ JVM

~~~bash
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_histogram
~~~

Khả năng và cú pháp phụ thuộc JDK. Class loader statistics giúp nhìn số lượng class và class loader; histogram giúp xem object Java. Heap dump và GC root analysis cần thiết khi tìm đường reference giữ class loader.

## 4. Đọc direct memory và buffer pools

Direct ByteBuffer có wrapper object nằm trên heap, trong khi backing memory thường nằm ngoài heap. MappedByteBuffer liên kết với vùng file mapping.

### 4.1. Direct buffer không phải toàn bộ off-heap

Direct memory metric chỉ phản ánh các buffer pool mà JVM công bố. Nó không bao gồm mọi malloc/new của JNI library, mọi allocator riêng hoặc tất cả native memory của process.

Vì vậy, direct memory ổn định không loại trừ native memory leak.

### 4.2. BufferPoolMXBean

Java cung cấp BufferPoolMXBean để theo dõi các buffer pool:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class BufferPoolSnapshot {
    public static void print() {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {
            System.out.printf(
                    "%s count=%d capacity=%d memoryUsed=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getTotalCapacity(),
                    pool.getMemoryUsed());
        }
    }
}
~~~

Các trường:

- count: số buffer trong pool.
- totalCapacity: tổng capacity được báo cáo.
- memoryUsed: memory được pool báo là đang dùng.

Pool phổ biến có tên direct và mapped, nhưng danh sách cụ thể phụ thuộc JVM. Giá trị có thể không phản ánh toàn bộ allocation ngoài heap của ứng dụng.

### 4.3. Capacity khác memoryUsed

Capacity là dung lượng logic mà các buffer cung cấp cho ứng dụng. MemoryUsed là lượng memory mà pool báo đã dùng. Hai giá trị có thể khác nhau do alignment, allocation granularity hoặc implementation.

Không coi totalCapacity là RSS của direct buffer.

### 4.4. Direct buffer lifetime

Direct buffer backing memory có thể tiếp tục được giữ khi wrapper object còn reachable hoặc khi runtime chưa giải phóng vùng nhớ theo cơ chế của nó. Nếu ứng dụng giữ buffer trong cache hoặc queue, direct memory có thể tăng dù heap used không lớn.

Kiểm tra:

- Số lượng direct buffer.
- Tổng capacity và memoryUsed.
- Object graph giữ wrapper buffer.
- Buffer có bị giữ trong queue sau khi request kết thúc không.
- Có tạo buffer nhỏ liên tục thay vì tái sử dụng pool không.

Không dựa vào việc buffer wrapper biến mất khỏi local variable để kết luận backing memory đã được giải phóng ngay.

## 5. Đọc RSS và PSS từ hệ điều hành

RSS là tổng các trang của process hiện resident trong RAM. Nó có thể bao gồm heap pages, Metaspace, direct buffer, thread stacks, code cache, native allocations, shared libraries và file mappings.

### 5.1. Linux: /proc/PID/status

~~~bash
grep -E 'VmSize|VmRSS|VmPeak|VmHWM|Threads' /proc/<pid>/status
~~~

Các trường thường hữu ích:

- VmSize: virtual address space size.
- VmRSS: resident set size.
- VmPeak: mức virtual size cao nhất.
- VmHWM: high-water mark của RSS.
- Threads: số thread của process.

Đây là số liệu process-level. VmRSS không cho biết phần nào là heap hoặc Metaspace.

### 5.2. Linux: smaps_rollup

~~~bash
cat /proc/<pid>/smaps_rollup
~~~

Trên kernel hỗ trợ, file này tổng hợp memory mappings của process, thường có:

- Rss.
- Pss.
- Shared_Clean/Dirty.
- Private_Clean/Dirty.
- Anonymous.
- Swap.

PSS phân bổ chi phí shared pages giữa các process theo tỷ lệ mapping. Khi nhiều JVM cùng dùng shared libraries hoặc CDS archive, PSS có thể hữu ích hơn RSS để ước lượng chi phí riêng của từng process.

### 5.3. Xem từng mapping

~~~bash
cat /proc/<pid>/maps
cat /proc/<pid>/smaps
pmap -x <pid>
~~~

Các lệnh giúp liên hệ vùng memory với shared library, heap mapping, file mapping và anonymous mapping. Để hiểu một vùng cụ thể, đối chiếu địa chỉ và pathname với NMT detail hoặc library map nếu có.

### 5.4. RSS không phải private memory

RSS có thể tính các trang shared library trong mỗi process. Khi cộng RSS của nhiều process, trang dùng chung có thể bị tính nhiều lần. PSS phân bổ phần shared pages, còn Private_* trong smaps cho biết các trang chỉ thuộc process đó theo cách kernel báo cáo.

Không dùng tổng RSS của nhiều JVM để kết luận tổng RAM vật lý duy nhất nếu các process chia sẻ trang.

## 6. Đọc memory của container

Trong container, process RSS và cgroup memory không phải cùng một metric.

### 6.1. Cgroup v2

Các file thường gặp:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

- memory.current: memory hiện được tính cho cgroup.
- memory.max: giới hạn memory của cgroup.
- memory.peak: mức cao nhất nếu kernel hỗ trợ.
- memory.stat: phân loại một số loại memory được kernel accounting.
- memory.events: các sự kiện như high/max/oom/oom_kill tùy kernel.

Đường dẫn cgroup của container có thể không phải /sys/fs/cgroup ở root. Xác định đúng cgroup mà process thuộc về trước khi đọc.

### 6.2. Cgroup có thể gồm nhiều process

memory.current có thể bao gồm các process khác trong cùng cgroup, file cache và một số loại kernel memory theo accounting của kernel. Nếu sidecar hoặc helper process cùng cgroup, số liệu không chỉ thuộc JVM.

### 6.3. Phân biệt OOM process và OOM cgroup

Process có thể bị OOM killer kết thúc dù heap chưa đạt Xmx, vì tổng memory được tính trong cgroup vượt giới hạn. Kiểm tra memory.events, Pod/container status, kernel logs và exit reason.

Không suy ra OOM chỉ từ exit code hoặc một RSS snapshot.

## 7. NMT bổ sung góc nhìn nào?

Native Memory Tracking theo dõi một phần native memory do HotSpot quản lý. Nó có thể chia theo category như Java Heap, Class, Thread, Code, GC, Compiler, Internal và các vùng khác tùy JDK.

### 7.1. Bật NMT từ startup

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
~~~

Hoặc detail mode:

~~~bash
java -XX:NativeMemoryTracking=detail -jar application.jar
~~~

NMT phải được bật từ lúc JVM khởi chạy. Không thể bật hồi tố để theo dõi các allocation đã xảy ra.

### 7.2. Lấy summary và diff

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Detail mode có thể cung cấp call-site information sâu hơn cho allocation được theo dõi:

~~~bash
jcmd <pid> VM.native_memory detail
jcmd <pid> VM.native_memory detail.diff scale=MB
~~~

### 7.3. NMT không bao phủ mọi native allocation

NMT không phải native heap profiler toàn tiến trình. JNI library hoặc thư viện bên thứ ba có thể gọi malloc/new hoặc dùng allocator riêng mà không được NMT theo dõi đầy đủ. Một số allocation của JDK class libraries cũng có thể nằm ngoài phạm vi.

Nếu RSS tăng nhưng NMT ổn định, cần xem:

- Direct/mapped buffers.
- JNI/native library allocations.
- Native allocator arenas và fragmentation.
- Memory mappings.
- Thread stacks hoặc số lượng thread.
- Shared/file-backed pages.

### 7.4. Overhead và phạm vi kết luận

NMT có overhead về CPU/memory; detail thường tốn hơn summary. Chọn mode theo mục tiêu và đo tác động. Khi báo cáo, ghi rõ NMT mode, thời điểm bật và category được quan sát.

## 8. Thu thập snapshot trên cùng tiến trình

Đây là bước cốt lõi của bài thực hành. Các số liệu chỉ có thể đối chiếu khi cùng process, cùng khoảng thời gian và cùng trạng thái workload.

### 8.1. Ghi định danh process

Trước khi lấy mẫu, ghi:

- PID trên host.
- PID trong container namespace nếu khác.
- Process start time.
- JDK vendor/version/build.
- Application build/image digest.
- JVM command line và flags.
- Cgroup path.
- Native libraries quan trọng.

PID có thể được tái sử dụng sau khi process kết thúc. Không chỉ dựa vào PID; ghi process start time hoặc container identity để tránh ghép nhầm hai process.

### 8.2. Đồng bộ timestamp

Ghi timestamp UTC cho mỗi snapshot. Khi đo elapsed time trong cùng một process hoặc harness, dùng monotonic clock; khi ghép nhiều công cụ, ghi wall-clock timestamp và xác định timezone.

Các lệnh jcmd, đọc /proc và đọc cgroup không xảy ra chính xác cùng một nanosecond. Thực hiện chúng liên tiếp trong một cửa sổ ngắn, ghi thời điểm bắt đầu/kết thúc từng lệnh và tránh workload thay đổi đột ngột giữa các lần đọc.

### 8.3. Bộ lệnh lấy JVM metrics

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary scale=MB
~~~

Lệnh NMT chỉ hoạt động nếu NMT đã bật. Có thể thu BufferPoolMXBean và MemoryPoolMXBean từ một endpoint metrics hoặc diagnostic code trong ứng dụng.

### 8.4. Bộ lệnh lấy OS metrics trên Linux

~~~bash
date -u
grep -E 'VmSize|VmRSS|VmPeak|VmHWM|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
~~~

Thay cgroup path bằng đường dẫn thực tế của process. Nếu dùng cgroup v1, tên file và cách tổ chức khác.

### 8.5. Lấy nhiều snapshot

Một snapshot cho biết trạng thái tại một thời điểm. Để nhận diện xu hướng:

1. Lấy baseline sau khi ứng dụng warmup.
2. Ghi các metrics JVM và OS.
3. Chạy một workload xác định.
4. Lấy snapshot khi tải đang chạy.
5. Dừng workload và chờ trạng thái idle.
6. Lấy snapshot sau idle.
7. Lặp lại cùng batch để xem mức tăng có tích lũy không.

Không ép GC trước mỗi snapshot trong phép đo chính. Nếu cần kiểm tra live set sau GC, làm một thí nghiệm riêng trong môi trường kiểm soát và ghi rõ việc đó có thể làm thay đổi trạng thái hệ thống.

## 9. Đọc số liệu mà không cộng trùng

Heap, Metaspace và direct memory là các subsystem metrics. RSS là metric tổng hợp theo resident pages. Do đó, không cộng:

\[
\text{heap used} + \text{Metaspace used} + \text{direct memory} + \text{RSS}
\]

để ra tổng memory process. RSS đã có thể chứa các trang resident thuộc heap, Metaspace và direct buffers; cộng tiếp sẽ đếm trùng.

### 9.1. Mô hình quan hệ khái niệm

~~~text
RSS của process
|
+-- Trang heap đang resident
+-- Trang Metaspace đang resident
+-- Trang direct/mapped buffer đang resident
+-- Trang thread stack đang resident
+-- Trang code cache và JVM runtime đang resident
+-- Trang native library/allocator đang resident
+-- Shared libraries và file mappings đang resident

JVM metrics mô tả subsystem usage.
RSS mô tả resident pages của toàn process.
~~~

Đây là mô hình khái niệm, không phải phép cộng chính xác giữa các metric. Trang shared, lazy allocation, reserved/committed và cách kernel accounting làm cho việc quy đổi từng byte phức tạp hơn.

### 9.2. Ví dụ số liệu

Bảng dưới đây là số liệu giả định tại cùng một thời điểm:

| Metric | Giá trị |
|---|---:|
| Heap used | 420 MiB |
| Heap committed | 768 MiB |
| Heap max | 1,024 MiB |
| Metaspace used | 110 MiB |
| Metaspace committed | 140 MiB |
| Direct buffer memoryUsed | 160 MiB |
| NMT committed | 1,080 MiB |
| Process RSS | 1,250 MiB |
| Process PSS | 1,190 MiB |
| Cgroup memory.current | 1,410 MiB |

Không cộng các số trên. Một phần heap, Metaspace và direct buffer đã nằm trong RSS; NMT cũng có thể bao gồm category liên quan các vùng này. Cgroup có thể bao gồm file cache hoặc process khác.

### 9.3. Vì sao RSS không bằng tổng heap used và direct memory?

- Heap used là object usage, không phải resident pages.
- Heap committed có thể chứa trang chưa được chạm tới.
- Direct memoryUsed là metric buffer pool, không nhất thiết bằng RSS backing pages.
- RSS còn có Metaspace, stacks, code cache, native libraries và mappings.
- Shared pages và page residency phụ thuộc OS.

### 9.4. Vì sao cgroup memory.current có thể cao hơn RSS?

- Cgroup có thể chứa nhiều process.
- File cache được tính vào cgroup.
- Kernel memory hoặc socket memory có thể được accounting.
- Memory của sidecar/helper process cùng cgroup.
- Cgroup counters và process RSS có phạm vi khác nhau.

## 10. Chẩn đoán theo mẫu số liệu

Không kết luận chỉ từ một metric. Hãy xem metric nào thay đổi cùng thời điểm và metric nào ổn định.

### 10.1. Heap used tăng và RSS tăng

Khả năng:

- Live set tăng do object retention.
- Cache hoặc queue giữ object.
- Workload/concurrency tăng.
- Allocation burst chưa được GC.

Bằng chứng tiếp theo:

- GC log và post-GC heap occupancy.
- Heap histogram.
- Heap dump và path to GC roots.
- Allocation profile/JFR.

Nếu heap used giảm sau GC nhưng RSS không giảm, có thể JVM giữ committed pages để tái sử dụng hoặc OS chưa reclaim các trang.

### 10.2. Metaspace tăng qua các lần reload

Khả năng:

- Class loader cũ còn reachable.
- Plugin callback hoặc JNI global reference giữ object/class loader.
- Framework tạo class động liên tục.
- Class unloading chưa xảy ra hoặc chưa đủ điều kiện.

Bằng chứng tiếp theo:

- VM.classloader_stats.
- Class loading/unloading logs.
- Heap dump và class loader root path.
- Kiểm tra thread context class loader, static registry và JNI global references.

### 10.3. Direct buffer memory tăng và RSS tăng

Khả năng:

- Direct buffer wrapper bị giữ sống.
- Buffer pool tăng theo tải hoặc cache.
- Buffer allocation không được tái sử dụng.
- Mapped buffers giữ file mappings.

Bằng chứng tiếp theo:

- BufferPoolMXBean count/capacity/memoryUsed.
- Heap dump tìm ByteBuffer wrappers và owner.
- Kiểm tra queue/cache và vòng đời request.
- OS smaps để xem anonymous/file-backed mappings.

### 10.4. Heap, Metaspace và direct buffer ổn định nhưng RSS tăng

Khả năng:

- JNI/native library malloc leak.
- Native allocator arena/fragmentation.
- Thread stack hoặc số thread tăng.
- File mapping hoặc shared mapping thay đổi.
- Native runtime subsystem khác.

Bằng chứng tiếp theo:

- NMT summary/detail diff nếu bật.
- Thread count và NMT Thread category.
- smaps/smaps_rollup và pmap.
- Native heap profiler phù hợp allocator.
- Source audit các cặp malloc/free, new/delete hoặc create/destroy.

NMT ổn định không loại trừ native leak ngoài phạm vi tracking.

### 10.5. RSS ổn định nhưng cgroup memory tăng

Khả năng:

- File cache hoặc kernel memory tăng.
- Sidecar/worker process khác trong cùng cgroup tăng memory.
- Cgroup path bao gồm nhiều process.

Bằng chứng tiếp theo:

- memory.stat và memory.events.
- Process list trong cgroup.
- RSS/PSS của từng process.
- Container runtime metrics.

### 10.6. NMT Thread và RSS cùng tăng

Khả năng:

- Platform thread tăng.
- Thread pool không giới hạn hoặc không thu hồi worker.
- Native-created thread không detach/terminate.
- Thread stack size lớn.

Bằng chứng tiếp theo:

- Thread dump.
- OS Threads count.
- /proc/<pid>/task trên Linux.
- Executor lifecycle và native thread creation code.

## 11. Thực hành: thu thập snapshot và lập bảng đối chiếu

### 11.1. Chuẩn bị

Chọn một JVM service chạy trong môi trường lab. Ghi PID, JDK, flags, container limit và application build. Nếu muốn dùng NMT, khởi chạy JVM với:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Không thể bật NMT hồi tố trên process đang chạy với NMT off.

### 11.2. Snapshot A: sau warmup

Chờ service đạt readiness và workload warmup hoàn tất. Lấy:

- Heap usage.
- Metaspace pools.
- Direct/mapped buffer pools.
- NMT summary.
- RSS/PSS.
- Cgroup current/max/stat.
- Thread count.

Ghi timestamp UTC và trạng thái workload.

### 11.3. Snapshot B: trong tải

Chạy batch request có số lượng và payload cố định. Trong khi tải chạy, lấy cùng nhóm metrics. Ghi concurrency và thời lượng.

### 11.4. Snapshot C: sau idle

Dừng batch, chờ hệ thống ổn định. Lấy lại toàn bộ metrics. Không ép GC trong lần đo chính.

### 11.5. Lặp lại

Chạy lại cùng batch ít nhất vài lần. Nếu direct memory hoặc RSS tăng đều sau từng batch mà không giảm khi idle, điều tra retention hoặc native allocation. Nếu tăng rồi ổn định, có thể là cache/allocator warmup; cần thêm bằng chứng trước khi gọi là leak.

### 11.6. Bảng ghi nhận

| Snapshot | Heap used | Heap committed | Metaspace used | Direct memory | NMT committed | RSS | PSS | Cgroup current |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Sau warmup | | | | | | | | |
| Trong batch 1 | | | | | | | | |
| Sau idle 1 | | | | | | | | |
| Trong batch 2 | | | | | | | | |
| Sau idle 2 | | | | | | | | |

Đơn vị phải thống nhất, ví dụ MiB. Nếu metric không có, ghi N/A thay vì tự suy ra.

## 12. Ví dụ Java thu thập subsystem metrics

Đoạn code sau in heap, các memory pools và buffer pools. Nó không lấy RSS; RSS phải được lấy từ OS hoặc container metrics.

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

public final class ProcessMemorySnapshot {
    public static void printJvmMetrics() {
        long now = System.currentTimeMillis();
        System.out.println("snapshot_epoch_ms=" + now);

        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
        printUsage("heap", heap);

        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            MemoryUsage usage = pool.getUsage();
            if (usage != null) {
                printUsage("pool." + pool.getName(), usage);
            }
        }

        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {
            System.out.printf(
                    "buffer.%s count=%d capacity=%d memoryUsed=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getTotalCapacity(),
                    pool.getMemoryUsed());
        }
    }

    private static void printUsage(String name, MemoryUsage usage) {
        System.out.printf(
                "%s used=%d committed=%d max=%d%n",
                name,
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    }
}
~~~

Trong môi trường nhiều thread, các bean được đọc lần lượt nên không tạo ra một snapshot nguyên tử của toàn JVM. Ghi timestamp và lấy OS metrics ngay sau đó trong một cửa sổ ngắn. Nếu cần độ chính xác cao hơn, xây dựng một collector ghi thời gian bắt đầu/kết thúc từng lần đọc.

## 13. Thực hành với jcmd và Linux

### 13.1. Xác định đúng JVM

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
~~~

Xác nhận PID thuộc đúng container/service và process start time.

### 13.2. Lấy heap và NMT

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary scale=MB
~~~

Nếu NMT chưa bật, ghi nhận unavailable. Không diễn giải output lỗi thành số liệu bằng 0.

### 13.3. Lấy process RSS/PSS

~~~bash
grep -E 'VmSize|VmRSS|VmHWM|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

### 13.4. Lấy cgroup

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

Đường dẫn ví dụ giả định cgroup v2 được mount ở root. Với container runtime khác, cần tìm đúng cgroup path qua process membership và mount layout.

## 14. Các giới hạn khi diễn giải

### 14.1. Không phải snapshot nguyên tử

jcmd, MXBeans, /proc và cgroup được đọc ở các thời điểm hơi khác nhau. Nếu workload biến động nhanh, các số liệu có thể không khớp hoàn toàn. Ghi timestamp cho từng nguồn và lấy trong cửa sổ ngắn.

### 14.2. Metric có semantics riêng

Heap used, Metaspace used, BufferPool memoryUsed, NMT committed và RSS không cùng định nghĩa. Không so sánh trực tiếp như các số cùng loại.

### 14.3. Shared pages

RSS tính trang resident của process theo cách OS báo, có thể tính cả shared pages. PSS phân bổ shared pages. Khi đánh giá tổng chi phí nhiều JVM, xem PSS và cgroup-level accounting.

### 14.4. Allocator retention

Native allocator có thể giữ trang đã free để tái sử dụng. RSS không giảm ngay không đủ chứng minh leak. Cần xem live allocation profile hoặc xu hướng dài hạn.

### 14.5. NMT có vùng mù

NMT theo dõi một phần allocation của HotSpot, không phải mọi malloc/new của JNI library. Khi RSS tăng mà NMT ổn định, chuyển sang native allocator profiler và OS mappings.

### 14.6. JMX metrics có thể khác giữa vendor

Tên pool, mức chi tiết và một số metric phụ thuộc JDK vendor/version. Ghi runtime chính xác và không hardcode giả định từ một collector vào mọi JVM.

## 15. Những nhầm lẫn thường gặp

1. **“RSS là heap size.”** Không đúng. RSS bao gồm mọi trang resident của process, không chỉ heap.
2. **“Heap used cộng Metaspace cộng direct memory bằng RSS.”** Không đúng. RSS có thể bao gồm các trang thuộc các vùng đó và nhiều vùng khác.
3. **“Committed bằng resident.”** Không đúng. Committed không đồng nghĩa trang đã resident trong RAM.
4. **“Reserved là RAM đã sử dụng.”** Không đúng. Reserved chủ yếu là virtual address space.
5. **“Metaspace nằm trong Java heap.”** Không đúng. Metaspace là native memory.
6. **“Direct memory chỉ có một nguồn.”** Không đúng. BufferPoolMXBean chỉ phản ánh các buffer pool được JVM công bố, không phải mọi native allocation.
7. **“NMT ổn định nghĩa là không có native leak.”** Không đúng. Allocation của JNI library có thể nằm ngoài tracking.
8. **“Cgroup memory.current bằng process RSS.”** Không đúng. Cgroup có thể tính nhiều process, file cache và kernel memory.
9. **“RSS tăng sau free chứng minh leak.”** Không đủ. Allocator có thể giữ arena hoặc page để tái sử dụng.
10. **“Một snapshot đủ tìm nguyên nhân.”** Không đủ. Cần xu hướng qua warmup, tải và idle.
11. **“System.gc() tạo snapshot live set chính xác.”** Không nên giả định như vậy. GC có thể không chạy đầy đủ theo mong muốn và thao tác làm thay đổi trạng thái.
12. **“NMT detail sẽ thấy mọi allocation native.”** Không đúng. Detail chỉ bổ sung thông tin cho vùng NMT theo dõi.
13. **“Tổng RSS của nhiều JVM là tổng RAM vật lý duy nhất.”** Có thể đếm trùng shared pages; xem PSS hoặc cgroup accounting.
14. **“Metaspace tăng luôn là class loader leak.”** Không đúng. Class loading hợp lệ, proxy generation và warmup cũng làm tăng usage.

## 16. Mẫu báo cáo memory accounting

Một báo cáo hữu ích nên ghi:

~~~text
Service / build:
JDK vendor/version/build:
PID / container / cgroup:
Process start time:
JVM flags:
NMT mode:
Workload state:
Snapshot timestamp (UTC):

JVM:
  Heap used / committed / max:
  Metaspace used / committed:
  Compressed class space:
  Direct buffer count / capacity / memoryUsed:
  Mapped buffer count / capacity / memoryUsed:
  NMT reserved / committed by category:

OS:
  RSS:
  PSS:
  Private / shared pages:
  Thread count:
  Relevant mappings:

Container:
  memory.current:
  memory.max:
  memory.stat:
  memory.events:

Interpretation:
  Metrics increasing:
  Metrics stable:
  Candidate memory source:
  Evidence supporting the hypothesis:
  Evidence still missing:
  Next experiment:
~~~

Ghi rõ đơn vị cho mọi giá trị. Không trộn MB và MiB trong cùng bảng nếu không quy đổi. Nếu không có metric, ghi N/A.

## 17. Checklist hoàn thành bài thực hành

- Đã xác định đúng PID, process start time và container identity.
- Đã ghi JDK vendor/version/build và JVM flags.
- Đã lấy heap used/committed/max.
- Đã lấy Metaspace và class-space metrics.
- Đã lấy direct/mapped buffer metrics.
- Đã xác nhận NMT mode và ghi rõ nếu NMT không bật.
- Đã lấy RSS/PSS và memory mappings từ OS.
- Đã lấy cgroup memory.current/max/stat/events nếu chạy trong container.
- Đã đồng bộ timestamp và trạng thái workload.
- Đã lấy snapshot sau warmup, trong tải và sau idle.
- Đã lặp lại workload để xác định xu hướng.
- Đã tránh cộng trùng subsystem metrics với RSS/NMT.
- Đã phân biệt allocator retention với allocation leak.
- Đã chọn công cụ tiếp theo dựa trên metric đang tăng.
- Đã ghi giới hạn dữ liệu và mức độ chắc chắn của kết luận.

## Kết luận

Đối chiếu heap, Metaspace, direct memory và RSS đòi hỏi hiểu đúng phạm vi của từng metric. Heap used mô tả object heap; Metaspace phản ánh class metadata; BufferPoolMXBean mô tả các direct/mapped buffer pool được JVM công bố; RSS/PSS mô tả trang resident của process theo hệ điều hành. NMT bổ sung góc nhìn về một phần native memory do HotSpot quản lý, còn cgroup counters phản ánh memory được tính cho toàn cgroup.

Hãy lấy các số liệu trên cùng PID và trong một cửa sổ thời gian ngắn, ghi timestamp và trạng thái workload, sau đó so sánh qua warmup, tải và idle. Không cộng heap, Metaspace, direct memory, NMT và RSS như các khoản độc lập vì chúng có thể chồng lấn. Khi heap ổn định nhưng RSS tăng, điều tra native libraries, allocator, thread stacks và mappings; khi Metaspace tăng, kiểm tra class loader lifecycle; khi direct memory tăng, kiểm tra buffer ownership. Kết luận chỉ đáng tin khi các metric, timeline và bằng chứng bổ sung cùng hỗ trợ một giả thuyết có thể kiểm chứng.
