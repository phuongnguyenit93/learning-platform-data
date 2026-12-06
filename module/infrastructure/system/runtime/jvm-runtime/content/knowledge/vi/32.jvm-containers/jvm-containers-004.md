# Dành ngân sách cho stack, Metaspace, code cache và native memory

Khi chạy Java trong container, Java heap chỉ là một phần của memory footprint. JVM còn cần vùng nhớ cho metadata của class, mã máy do JIT sinh ra, stack của platform threads, direct buffers, GC/JIT structures và các thành phần native khác. JNI, FFM, thư viện native, memory mapping và allocator của hệ điều hành cũng có thể làm process tăng memory dù heap gần như không đổi.

Nếu chỉ đặt Xmx bằng một tỷ lệ lớn của container memory, process có thể chạm cgroup limit trước khi heap đầy. Ngược lại, nếu giảm heap để tránh OOM mà không xác định nhóm memory thực sự tăng, ứng dụng có thể GC nhiều hơn nhưng vẫn tiếp tục bị OOM kill.

Cần lập ngân sách theo từng nhóm:

- **Thread stacks:** vùng stack cho platform threads, gồm stack frames, local variables và native call frames.
- **Metaspace:** metadata của class và class loader được HotSpot quản lý trong native memory; compressed class space là vùng liên quan khi compressed class pointers được dùng.
- **Code cache:** vùng native memory lưu mã máy đã biên dịch bởi JIT cùng các stub/runtime code liên quan.
- **Native memory khác:** direct buffers, JNI/FFM allocations, GC/JIT structures, native libraries, memory mappings và các allocation ngoài heap.
- **Headroom của container:** phần dành cho biến động workload, page tables/kernel accounting, file cache, sidecars nếu cùng cgroup và các khoản không được JVM metrics mô tả đầy đủ.

Bài học này giải thích cách các vùng memory hoạt động, cách đọc reserved/committed/used/resident, cách chọn flags như Xss, MaxMetaspaceSize, ReservedCodeCacheSize và MaxDirectMemorySize, đồng thời xây dựng quy trình đo lường để đặt Xmx an toàn trong giới hạn container.

## 1. Vì sao cần ngân sách ngoài heap?

Java heap là nơi JVM cấp phát phần lớn object Java. Tuy nhiên, một process Java còn có nhiều vùng memory khác:

~~~text
Container memory limit
|
+-- Java heap
|
+-- Metaspace / compressed class space
|
+-- JIT code cache
|
+-- Platform thread stacks
|
+-- Direct and mapped buffers
|
+-- GC / JIT / JVM native structures
|
+-- JNI / FFM / native libraries
|
+-- Memory-mapped files / file cache / kernel accounting
|
+-- Sidecars or other processes in the same cgroup
|
+-- Safety headroom
~~~

Sơ đồ thể hiện các nhóm cần xem xét, không phải một phép cộng trực tiếp các metric. Một số metric có phạm vi chồng lấp: heap resident pages nằm trong RSS; direct buffer pages cũng có thể nằm trong RSS; NMT committed không đồng nghĩa resident; cgroup accounting có thể tính file cache và kernel memory.

### 1.1. Heap max không phải process memory limit

Giả sử container có memory limit 6 GiB và JVM được cấu hình Xmx=5 GiB. Ngoài heap, process có thể cần:
- Metaspace và compressed class space.
- Code cache.
- Stack cho hàng trăm platform threads.
- Direct buffers cho network hoặc file I/O.
- GC/JIT native structures.
- JNI/FFM và native libraries.

Tổng memory được cgroup tính có thể vượt 6 GiB dù heap used chỉ 3 GiB. Kernel có thể reclaim, throttle hoặc OOM kill process trước khi JVM ném Java heap space.

### 1.2. Giảm Xmx không tự động sửa native memory growth

Nếu heap sau GC ổn định nhưng RSS/cgroup memory tiếp tục tăng, giảm Xmx có thể không giải quyết nguyên nhân. Hãy kiểm tra:
- Số platform threads và stack footprint.
- Metaspace và số class/class loaders.
- Code cache usage.
- Direct buffer pools.
- NMT categories.
- Native allocations từ JNI/FFM.
- Memory mapping và file cache.

Một ngân sách tốt bắt đầu bằng phép đo, sau đó mới phân bổ giới hạn.

## 2. Reserved, committed, used và resident

Bốn khái niệm này thường bị dùng lẫn lộn.

| Khái niệm | Ý nghĩa | Không có nghĩa là |
|---|---|---|
| Reserved | JVM hoặc process dành trước một vùng địa chỉ ảo | Tất cả trang đã có backing hoặc đang nằm trong RAM |
| Committed | Vùng memory đã được commit/backing theo semantics của JVM/OS | Toàn bộ vùng đã được chạm tới hoặc resident |
| Used | Phần đang được allocator hoặc JVM tính là sử dụng | Số trang vật lý hiện có trong RAM |
| Resident (RSS) | Trang hiện resident và được ánh xạ vào process | Memory độc quyền của process hoặc tổng cgroup usage |

### 2.1. Reserved address space

JVM có thể reserve một vùng địa chỉ ảo lớn để có không gian phát triển heap, Metaspace hoặc code cache. Reserve thường không đồng nghĩa chiếm cùng lượng physical RAM.

Một process 64-bit có thể reserve vùng address space lớn hơn nhiều so với memory limit container. Điều đó không tự động là memory leak. Tuy nhiên, address space vẫn hữu hạn và các giới hạn mapping/fragmentation có thể quan trọng.

### 2.2. Committed memory

Committed mô tả lượng memory mà JVM/allocator đã cam kết sử dụng theo cách triển khai cụ thể. Nó có thể cần backing từ OS, nhưng không nhất thiết mọi page đều đã resident cùng lúc.

Khi đo, hãy đọc đúng semantics của công cụ:
- NMT báo reserved/committed theo category của HotSpot.
- MemoryMXBean báo used/committed/max cho heap hoặc non-heap pools.
- OS báo RSS/PSS và process committed/private bytes theo platform.
- Cgroup báo memory accounting của nhóm process.

Không cộng committed từ NMT vào RSS như hai nhóm độc lập.

### 2.3. Used memory

Used có nghĩa khác nhau tùy vùng:
- Heap used: heap space đang được tính là dùng cho objects.
- Metaspace used: metadata đang được quản lý.
- Code cache used: vùng code cache đang chứa code.
- Direct buffer memoryUsed: memory được buffer pool báo.
- Thread stack không có một chỉ số used chung đáng tin cậy qua mọi JVM/OS.

Một số vùng có thể có committed lớn nhưng used thấp; vùng khác có thể tăng theo số thread hoặc class loader.

### 2.4. Resident memory

RSS đo trang resident của một process. RSS có thể gồm:
- Heap pages.
- Metaspace pages.
- Code cache pages.
- Thread stack pages đã chạm.
- Direct buffer pages.
- Shared libraries và mapped files.

RSS không cho biết trang nào thuộc nhóm JVM nào nếu không dùng thêm NMT, smaps hoặc profiler. Tổng RSS của nhiều process cũng có thể đếm trùng shared pages.

### 2.5. Cgroup memory

Cgroup memory.current/memory usage có phạm vi container hoặc cgroup. Nó có thể bao gồm anonymous memory, file cache, kernel memory và process khác trong cùng cgroup theo accounting của kernel.

Do đó, cgroup memory có thể khác RSS của JVM process. Nếu pod có nhiều container, hãy phân biệt container cgroup với pod-level hoặc parent cgroup.

## 3. Thread stacks của platform threads

Mỗi platform thread thường được ánh xạ tới một OS thread. OS thread cần stack để lưu:
- Java/native call frames.
- Local variables và operand-related frame data.
- Return addresses và register spill.
- Native function frames khi đi qua JNI hoặc runtime code.
- Guard pages và cấu trúc quản lý stack tùy OS/JVM.

### 3.1. Xss và kích thước stack

Flag Xss đặt kích thước stack cho mỗi thread do HotSpot quản lý theo cấu hình. Ví dụ:

~~~shell
-Xss1m
~~~

Nếu cấu hình 1 MiB và process có 300 platform threads, tổng vùng stack được reserve có thể ở mức hàng trăm MiB, chưa kể guard pages và overhead khác. Tuy nhiên, không phải toàn bộ 300 MiB đều resident; chỉ các trang được chạm mới có thể xuất hiện trong RSS.

Kích thước mặc định phụ thuộc OS, architecture, JDK và vendor. Không giả định mọi nền tảng đều dùng 1 MiB. Xác minh flag và đo trên runtime mục tiêu.

### 3.2. Stack quá nhỏ và StackOverflowError

Giảm Xss làm giảm vùng stack reserve cho mỗi platform thread, nhưng nếu quá nhỏ có thể gây:
- StackOverflowError với call depth lớn.
- Native call không đủ stack.
- Framework/proxy/recursion path thất bại.
- Crash hoặc lỗi khó dự đoán trong native code nếu ABI/runtime assumptions bị vi phạm.

Không giảm Xss chỉ để làm đẹp RSS. Hãy đo số thread, stack behavior và call depth trước khi thay đổi.

### 3.3. Số lượng thread nhân với stack size

Một ước lượng ban đầu:

~~~text
Platform thread stack reservation
  ≈ platform_thread_count × configured_stack_size
~~~

Đây là ước lượng vùng stack được reserve, không phải dự báo RSS chính xác. Actual committed/resident phụ thuộc stack pages được chạm, guard pages, OS behavior và native calls.

Ví dụ:
- 100 threads × 1 MiB ≈ 100 MiB reservation.
- 500 threads × 1 MiB ≈ 500 MiB reservation.
- 500 threads × 512 KiB ≈ 250 MiB reservation.

Thread count cao còn kéo theo native thread metadata, scheduler overhead, TLS, file descriptors/sockets và các resource khác.

### 3.4. Native thread creation failure

JVM có thể ném:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Nguyên nhân có thể là:
- Không đủ native memory cho stack hoặc thread structures.
- PID/thread limit của cgroup hoặc OS.
- Process limit như ulimit hoặc service manager limits.
- Quá nhiều platform threads.
- Xss quá lớn so với số thread.
- Host không thể tạo thêm task/thread.

Heap còn nhiều chỗ không loại trừ lỗi này. Kiểm tra thread count, cgroup pids.current/pids.max, OS limits, Xss và native memory.

### 3.5. Kiểm soát thread pools

Giảm số thread thường hiệu quả hơn giảm stack size một cách mù quáng:
- Dùng bounded executor.
- Giới hạn queue.
- Đặt timeout và cancellation.
- Tránh thread-per-request không kiểm soát.
- Đóng executor khi lifecycle kết thúc.
- Theo dõi thread count theo thời gian.
- Kiểm tra ThreadLocal giữ object lớn.

Với workload I/O-bound, virtual threads có thể giảm nhu cầu tạo nhiều platform threads, nhưng vẫn cần giới hạn concurrency tới database và downstream.

## 4. Virtual threads và stack budgeting

Virtual thread không tương đương một platform thread riêng cho mỗi task. Virtual threads được schedule lên carrier platform threads. Stack/continuation state của virtual thread được quản lý theo cơ chế runtime và lưu dưới dạng stack chunks trong heap, có thể co giãn theo nhu cầu.

Điều này thay đổi cách lập ngân sách:
- Không nhân số virtual threads với Xss như platform threads.
- Carrier threads vẫn là platform threads và có native stacks.
- Stack chunks của virtual threads tiêu thụ Java heap.
- Task giữ object, buffers và context vẫn tiêu thụ memory.
- Pinning hoặc native/blocking interactions có thể giữ carrier thread bận theo điều kiện runtime.
- Số virtual threads lớn không đồng nghĩa downstream capacity lớn hơn.

Ví dụ, một triệu virtual threads đang chờ I/O không tạo một triệu OS thread stacks. Nhưng nếu mỗi task giữ 16 KiB object state, tổng retained heap có thể rất lớn. Virtual threads giảm chi phí thread scheduling ở một số workload, không loại bỏ memory budgeting.

### 4.1. Carrier threads

Carrier threads là platform threads thực thi virtual threads. Số lượng carrier thường nhỏ hơn nhiều số virtual threads, nhưng vẫn cần theo dõi:
- Carrier thread count.
- Carrier stack size.
- Scheduler parallelism.
- Blocking/pinning behavior.
- CPU quota.
- Task backlog.

Không tăng carrier count vô hạn để xử lý queue backlog; đặt admission control và backpressure.

### 4.2. Virtual thread stack chunks

Stack chunks được quản lý trong heap và có thể thay đổi kích thước theo call stack. Chúng không được điều khiển trực tiếp bằng Xss theo cách platform thread native stack được điều khiển.

Vì vậy, heap sizing vẫn quan trọng với ứng dụng virtual-thread-heavy. Nếu số task đang chờ rất lớn và mỗi task giữ nhiều local object/reference, heap có thể tăng dù platform thread count thấp.

## 5. Metaspace và class metadata

Từ JDK 8, HotSpot chuyển class metadata ra khỏi PermGen và quản lý trong native memory bằng Metaspace. Metaspace lưu metadata phục vụ class loading, linking và runtime type information.

Các yếu tố làm Metaspace tăng:
- Nạp nhiều class.
- Framework tạo proxy hoặc generated classes.
- Dynamic language/runtime generation.
- Plugin architecture.
- Nhiều class loaders.
- Class loader không được giải phóng.
- Redeploy/reload lặp lại nhưng loader cũ còn được giữ sống.

### 5.1. Class loader và vòng đời metadata

Metadata gắn với class loader. Khi class loader không còn reachable và JVM có thể unload các class do loader đó định nghĩa, metadata tương ứng có thể được thu hồi.

Nếu một static registry, ThreadLocal, thread context class loader, callback hoặc global reference giữ class loader sống, class metadata không thể được unload.

Một ứng dụng server có thể tăng Metaspace sau mỗi lần reload nếu class loader cũ bị giữ bởi:
- Thread còn sống.
- Executor hoặc scheduled task.
- JDBC driver registration.
- Logging framework.
- MBean hoặc listener registry.
- JNI global reference.
- Cache giữ Class, Method hoặc ClassLoader.

### 5.2. MaxMetaspaceSize

Flag:

~~~shell
-XX:MaxMetaspaceSize=512m
~~~

đặt giới hạn cho Metaspace. Nếu giới hạn quá thấp, JVM có thể phải GC/class unloading thường xuyên hơn hoặc ném OutOfMemoryError: Metaspace khi không thể cấp phát thêm metadata.

Nếu không đặt giới hạn, Metaspace vẫn bị ràng buộc bởi native memory và process/container limits. Không có nghĩa nó tăng vô hạn mà không có hậu quả.

Chọn giới hạn dựa trên:
- Class count.
- Metaspace used/committed.
- Class loading/unloading rate.
- Số class loaders.
- Framework/proxy generation.
- Headroom trong container.

### 5.3. Compressed class space

Khi compressed class pointers được dùng, HotSpot có thể reserve một vùng compressed class space riêng. Flag thường gặp:

~~~shell
-XX:CompressedClassSpaceSize=1g
~~~

Giá trị này điều khiển kích thước vùng compressed class space được reserve theo semantics HotSpot; nó không có nghĩa 1 GiB đã resident hoặc committed ngay từ đầu.

Compressed class space có giới hạn và accounting riêng liên quan tới Metaspace. Khi chẩn đoán, phân biệt:
- Metaspace.
- Compressed class space.
- Reserved address space.
- Committed metadata memory.

Không tăng CompressedClassSpaceSize nếu chưa thấy class space exhaustion hoặc bằng chứng phù hợp.

### 5.4. Theo dõi class loading và Metaspace

Có thể dùng:

~~~shell
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_stats
jcmd <pid> VM.native_memory summary scale=MB
~~~

Một số command phụ thuộc JDK/build và có thể cần flags hoặc diagnostic support. Bổ sung:
- ClassLoadingMXBean loaded/total/unloaded class counts.
- MemoryPoolMXBean cho Metaspace và Compressed Class Space nếu được expose.
- GC logs về metadata threshold/class unloading.
- Heap dump để tìm đường tham chiếu giữ class loader.

### 5.5. Dấu hiệu class loader leak

Dấu hiệu thường gặp:
- Metaspace used tăng sau mỗi redeploy.
- Loaded class count tăng nhưng unloaded class count thấp.
- Số class loaders tồn tại tăng.
- Heap dump có nhiều loader cũ còn reachable.
- Old generation chứa registry/cache giữ Class hoặc ClassLoader.

Tăng MaxMetaspaceSize có thể trì hoãn OOME nhưng không sửa leak. Hãy tìm reference path giữ loader sống và đóng resource của plugin/application khi undeploy.

## 6. Code cache của JIT

JIT compiler biên dịch bytecode thành machine code. Code cache là vùng native memory HotSpot dùng để lưu mã máy đã biên dịch và một số stub/runtime code.

Code cache khác Java heap:
- Java objects nằm trong heap.
- Compiled methods nằm trong code cache.
- JIT compiler threads dùng thêm native memory và CPU.
- Code cache có thể đầy dù heap còn nhiều chỗ.

### 6.1. ReservedCodeCacheSize

Một flag thường gặp:

~~~shell
-XX:ReservedCodeCacheSize=256m
~~~

Flag này giới hạn kích thước code cache được reserve theo HotSpot. InitialCodeCacheSize có thể điều khiển kích thước ban đầu trong các cấu hình hỗ trợ.

Code cache thường phát triển/commit theo nhu cầu. Reserved capacity không đồng nghĩa toàn bộ vùng đã resident.

### 6.2. Code cache segmentation

Với tiered compilation và segmented code cache, HotSpot có thể chia code cache thành các nhóm như:
- Non-nmethods: stubs và code runtime không thuộc compiled Java methods thông thường.
- Profiled nmethods: một số compiled methods ở tier có profiling.
- Non-profiled nmethods: compiled methods tối ưu hơn không cần cùng loại profiling data.

Tên và cách phân vùng phụ thuộc JDK/HotSpot configuration. Đọc output của runtime thực tế thay vì giả định mọi build có layout giống nhau.

### 6.3. Code cache đầy

Khi code cache gần đầy hoặc đầy:
- JIT có thể khó cấp phát vùng cho compiled code mới.
- Code cache sweeper có thể loại bỏ code không còn dùng theo cơ chế runtime.
- Compilation có thể bị trì hoãn hoặc dừng trong một số tình huống.
- Hiệu năng có thể giảm do method tiếp tục chạy ở tier thấp hơn hoặc interpreter.
- JVM có thể ghi cảnh báo CodeCache is full hoặc compiler disabled.

Không kết luận code cache là bottleneck chỉ từ usage cao. Cần xem compilation activity, sweeper, warnings và performance.

### 6.4. Kiểm tra code cache

Có thể dùng:

~~~shell
jcmd <pid> Compiler.codecache
~~~

Ngoài ra:
- JMX MemoryPoolMXBean có thể expose pool Code Cache.
- Unified logging/compiler diagnostics tùy JDK.
- NMT category Code cho reserved/committed accounting.
- JFR compilation events giúp xem JIT activity.

Nếu code cache thường xuyên đầy, kiểm tra workload method churn, dynamic class generation, compilation behavior và flags trước khi tăng giới hạn.

## 7. Native memory ngoài Metaspace và code cache

Native memory là một phạm vi rộng hơn các vùng JVM quản lý riêng. Các nguồn thường gặp:

| Nguồn | Ví dụ | Cách quan sát |
|---|---|---|
| Direct buffers | NIO ByteBuffer.allocateDirect | BufferPoolMXBean |
| Memory mapping | FileChannel.map, mapped buffers | Buffer pools, process mappings, smaps |
| JNI | malloc/new trong native library | NMT nếu được track, native profiler, library metrics |
| FFM | Arena/native segments và downcalls | Application instrumentation, native allocator metrics |
| GC structures | Remembered sets, mark bitmaps, region metadata | NMT GC, GC logs |
| JIT/compiler | Compiler structures và code cache | NMT Compiler/Code, compiler diagnostics |
| Thread stacks | OS thread stacks | Thread count, Xss, RSS/smaps |
| Native libraries | OpenSSL, compression, database client | NMT nếu track, smaps, library tooling |
| Allocator overhead | libc malloc arenas, fragmentation | RSS/PSS, allocator-specific metrics |
| File cache/kernel | File-backed pages, sockets, kernel memory | Cgroup memory.stat và host metrics |

### 7.1. Direct buffers

NIO direct buffers cấp phát memory ngoài heap để hỗ trợ I/O paths. Có thể xem qua BufferPoolMXBean:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println(
        pool.getName()
        + " count=" + pool.getCount()
        + " capacity=" + pool.getTotalCapacity()
        + " used=" + pool.getMemoryUsed()
    );
}
~~~

Các pool thường có tên direct và mapped. totalCapacity và memoryUsed có thể khác nhau do alignment/allocator overhead.

Flag:

~~~shell
-XX:MaxDirectMemorySize=768m
~~~

có thể giới hạn direct buffer memory theo cơ chế JDK/HotSpot. Flag này không giới hạn mọi native allocation của JNI, FFM hoặc thư viện bên thứ ba.

### 7.2. JNI và FFM allocations

JNI code có thể gọi malloc/new hoặc allocator riêng. FFM cho phép quản lý native memory qua Arena và MemorySegment, nhưng tổng native memory vẫn cần được quản lý theo lifecycle.

Các lỗi thường gặp:
- Không free native allocation.
- Arena sống lâu hơn dự kiến.
- Native pointer giữ reference tới vùng đã đóng.
- Buffer pool không có giới hạn.
- Native library giữ global cache.
- Allocation tăng theo request nhưng không giảm.

Thiết kế ownership rõ ràng:
- Ai cấp phát?
- Ai giải phóng?
- Lifetime kết thúc khi nào?
- Thread nào có quyền truy cập?
- Có thể close/cancel khi shutdown không?
- Có giới hạn tổng và per-request không?

### 7.3. Memory mapping

Memory-mapped file có thể chiếm virtual address space và làm RSS/cgroup file accounting tăng khi pages được chạm. Không phải mọi mapped byte đều resident ngay lập tức.

Kiểm tra process mappings và cgroup memory.stat để phân biệt anonymous memory với file-backed memory. Nếu dùng mapped buffers, xác định lifecycle, unmap semantics theo JDK và dung lượng file.

### 7.4. Allocator fragmentation

Native allocator có thể giữ arena hoặc pages sau khi application free memory. Vì vậy, native allocation được giải phóng không đảm bảo RSS giảm ngay lập tức.

Nếu NMT hoặc application metrics giảm nhưng RSS không giảm:
- Xem allocator fragmentation/retention.
- Kiểm tra memory mappings.
- Xem page residency và cgroup accounting.
- So sánh theo thời gian sau idle.
- Dùng native allocator diagnostics nếu thư viện hỗ trợ.

Không gọi đây là leak nếu chưa xác định allocation vẫn còn reachable/allocated. Có thể là allocator giữ pages để tái sử dụng.

## 8. Native Memory Tracking

Native Memory Tracking (NMT) là cơ chế HotSpot theo dõi một số nhóm native memory do JVM quản lý. NMT cần được bật khi JVM khởi động.

### 8.1. Bật NMT

Mức summary:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Mức detail:

~~~shell
-XX:NativeMemoryTracking=detail
~~~

Detail có thể có overhead cao hơn. Đánh giá overhead trong môi trường tương tự production trước khi bật rộng.

### 8.2. Đọc summary

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

NMT thường hiển thị reserved và committed theo category như:
- Java Heap.
- Class.
- Thread.
- Code.
- GC.
- Compiler.
- Internal.
- Symbol.
- Arena Chunk.
- Module và các category khác theo JDK.

Đây là accounting của HotSpot, không phải RSS. Java Heap category có thể trùng phạm vi với heap metrics khác; không cộng hai lần.

### 8.3. Baseline và diff

Đặt baseline:

~~~shell
jcmd <pid> VM.native_memory baseline
~~~

Sau một khoảng workload:

~~~shell
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff giúp tìm category tăng. Ví dụ:
- Thread tăng cùng số platform threads.
- Class tăng cùng dynamic class loading.
- Code tăng khi JIT compilation tăng.
- GC tăng theo collector structures hoặc heap configuration.

Lấy baseline sau startup ổn định và ghi rõ thời điểm. Một diff không có baseline phù hợp có thể gây diễn giải sai.

### 8.4. Giới hạn của NMT

NMT không theo dõi đầy đủ:
- Mọi malloc/new từ JNI code.
- Mọi native library allocator.
- Kernel memory.
- File cache.
- Một số allocations của third-party runtime.
- Mọi loại memory mapping.

NMT thấp không chứng minh process không có native memory growth. Nếu RSS/cgroup tăng nhưng NMT không giải thích được, xem smaps, allocator metrics, BufferPoolMXBean và native library instrumentation.

## 9. Đọc các metric JVM và OS cùng nhau

### 9.1. JVM metrics

Các nguồn hữu ích:
- MemoryMXBean: heap và non-heap usage.
- MemoryPoolMXBean: từng heap/non-heap pool như Metaspace, Code Cache theo runtime.
- BufferPoolMXBean: direct và mapped buffers.
- ThreadMXBean: platform thread count và peak count.
- ClassLoadingMXBean: loaded/total/unloaded class counts.
- jcmd: heap, classloader, compiler và NMT diagnostics.
- JFR: allocation, compilation, thread, GC và custom events.

### 9.2. Linux process metrics

Có thể xem:

~~~shell
grep -E 'VmRSS|VmHWM|VmSize|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

smaps_rollup có thể cung cấp RSS, PSS, private/shared pages và một số thông tin khác tùy kernel.

### 9.3. Cgroup v2 metrics

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Đường dẫn có thể khác khi process ở nested cgroup. Đọc đúng cgroup path và parent limits.

### 9.4. Windows metrics

Trên Windows, các metric hữu ích có thể gồm:
- Process Private Bytes.
- Working Set.
- Virtual Bytes.
- System committed bytes và commit limit.
- Thread count.
- Handle count.

Working Set trên Windows không đồng nghĩa Kubernetes/cAdvisor working set. Private Bytes, Working Set và JVM committed cũng có semantics khác nhau. Đối chiếu với công cụ Windows và runtime cụ thể.

## 10. Lập memory budget theo container

Một ngân sách phải bắt đầu từ memory limit thực tế, sau đó phân bổ cho heap và các nhóm ngoài heap.

### 10.1. Công thức khái niệm

~~~text
Container memory limit
  >= Java heap working budget
   + Metaspace / compressed class space budget
   + Code cache budget
   + Platform thread stack budget
   + Direct / mapped buffer budget
   + Other JVM and native allocations
   + File cache / kernel / other cgroup processes
   + Safety headroom
~~~

Đây là mô hình phân bổ planning, không phải công thức cộng trực tiếp các metric RSS, NMT và JMX. Khi đo, phải tránh double-counting những vùng đã nằm trong RSS hoặc cgroup accounting.

### 10.2. Ví dụ ngân sách cho container 8 GiB

Giả sử một service có memory limit 8 GiB. Sau khi đo workload đại diện, nhóm vận hành đặt budget ban đầu:

| Nhóm | Budget minh họa |
|---|---:|
| Java heap tối đa | 4.00 GiB |
| Metaspace và class metadata | 0.45 GiB |
| Code cache | 0.25 GiB |
| Platform thread stacks | 0.35 GiB |
| Direct/mapped buffers | 0.75 GiB |
| GC/JIT/JVM và native libraries khác | 0.75 GiB |
| File cache/kernel/process phụ cùng cgroup | 0.45 GiB |
| Safety headroom | 1.00 GiB |
| **Tổng** | **8.00 GiB** |

Đây là ví dụ minh họa, không phải khuyến nghị tỷ lệ mặc định. Budget cần được thay bằng số đo peak và behavior của JDK/OS thực tế.

Một cấu hình ban đầu có thể cân nhắc:

~~~shell
-Xmx4g
-Xss1m
-XX:MaxMetaspaceSize=460m
-XX:ReservedCodeCacheSize=256m
-XX:MaxDirectMemorySize=768m
-XX:NativeMemoryTracking=summary
~~~

Các giới hạn này không tạo thành một bảo đảm cứng rằng process luôn nằm dưới 8 GiB:
- Xmx là heap maximum, không phải resident heap.
- MaxMetaspaceSize giới hạn Metaspace nhưng không mô tả mọi class-related native allocation.
- ReservedCodeCacheSize là capacity giới hạn code cache.
- MaxDirectMemorySize chỉ áp dụng direct buffer memory theo cơ chế JDK.
- Xss là stack size cho platform threads; số thread và resident pages vẫn thay đổi.
- JNI/FFM/native libraries và OS accounting vẫn cần được đo.

### 10.3. Ước lượng stack budget

Giả sử có 200 platform threads và Xss=1 MiB:
- Stack reservation xấp xỉ 200 MiB.
- Guard pages và thread metadata làm tổng native footprint tăng thêm.
- Resident stack pages có thể thấp hơn reservation nếu nhiều stack chưa chạm hết.
- Native calls hoặc deep call paths có thể làm nhiều stack pages resident hơn.

Nếu thread count tăng lên 600, reservation có thể tăng xấp xỉ 600 MiB. Cần xem thread pool sizing trước khi tăng Xss hoặc container limit.

### 10.4. Headroom không phải phần thừa có thể bỏ qua

Headroom dành cho:
- Traffic burst và allocation spikes.
- Class loading hoặc JIT compilation sau deploy.
- GC/native structures thay đổi theo workload.
- Memory mapping và file cache.
- Kernel accounting và socket buffers.
- Sidecar hoặc process khác nếu cùng cgroup.
- Tăng tạm thời khi rollout có old/new replicas overlap.

Không thiết kế budget sát 100% memory limit. Một container hoạt động bình thường ở steady state vẫn có thể bị OOM khi burst hoặc rollout.

## 11. Chọn giới hạn cho từng vùng

### 11.1. Xss

Chọn dựa trên:
- Số platform threads thực tế.
- Call depth và framework stack usage.
- Native/JNI call requirements.
- StackOverflowError history.
- Native thread creation limits.

Thay đổi Xss cần test cả deep recursion, framework interceptors, native code và shutdown paths. Giảm stack có thể tiết kiệm reservation nhưng tăng rủi ro stack overflow.

### 11.2. MaxMetaspaceSize

Chọn dựa trên:
- Metaspace used/committed ở steady state.
- Peak class loading khi startup/rollout.
- Dynamic proxy/class generation.
- Plugin/reload behavior.
- Class unloading rate.
- Growth trend trong soak test.

Đặt cap quá thấp có thể tạo OOME hoặc tăng GC pressure. Không đặt cap để che class loader leak.

### 11.3. CompressedClassSpaceSize

Chỉ điều chỉnh khi có bằng chứng class space là giới hạn. Kiểm tra compressed class pointers và output của JVM. Reserve lớn hơn không có nghĩa phải commit toàn bộ memory, nhưng vẫn ảnh hưởng address space planning.

### 11.4. ReservedCodeCacheSize

Đặt đủ cho workload, compiler behavior và JDK. Theo dõi:
- Used/committed code cache.
- Free capacity.
- CodeCache full warnings.
- Compilation disabled events.
- Sweeper activity.
- JIT compilation rate.

Code cache quá nhỏ có thể ảnh hưởng performance. Quá lớn có thể reserve address space và làm memory planning thiếu chính xác nếu nhầm reserved với resident.

### 11.5. MaxDirectMemorySize

Chọn theo tổng direct buffer capacity, concurrent I/O và buffer lifecycle. Theo dõi BufferPoolMXBean count/capacity/memoryUsed.

Nếu direct buffer usage tăng liên tục, tìm leak hoặc pool retention. Tăng giới hạn chỉ làm chậm thời điểm thất bại nếu allocation không được giải phóng.

### 11.6. JNI/FFM native allocation

Các vùng này thường cần quota/application-level accounting riêng. Thiết kế:
- Maximum allocation per request.
- Maximum total allocation.
- Arena/resource scope.
- Deterministic close/free.
- Metrics cho bytes allocated/freed.
- Timeout và cancellation.
- Native allocator diagnostics.

Không giả định Xmx hoặc MaxDirectMemorySize giới hạn JNI/FFM allocations.

## 12. Quy trình chẩn đoán theo triệu chứng

### 12.1. Heap ổn định nhưng RSS tăng

Khả năng:
- Metaspace tăng.
- Thread count tăng.
- Direct buffers tăng.
- JNI/native allocation tăng.
- File-backed mapping hoặc allocator giữ pages.

Kiểm tra:
1. Heap post-GC.
2. NMT baseline/diff.
3. BufferPoolMXBean.
4. Thread count và Xss.
5. ClassLoadingMXBean và classloader stats.
6. smaps_rollup và cgroup memory.stat.
7. Native library metrics.

### 12.2. Metaspace tăng sau mỗi redeploy

Khả năng:
- Class loader cũ còn reachable.
- Thread hoặc ThreadLocal giữ context class loader.
- Static registry/listener chưa deregister.
- Plugin resources chưa close.

Kiểm tra:
- VM.classloader_stats.
- Loaded/unloaded class counts.
- Heap dump và Path to GC Roots.
- Metaspace used/committed trend.
- Redeploy cycle trong soak test.

### 12.3. Code cache gần đầy

Khả năng:
- ReservedCodeCacheSize quá nhỏ.
- Workload có nhiều generated code.
- Compilation churn.
- Code cache sweeper không giải phóng đủ nhanh theo workload.

Kiểm tra:
- Compiler.codecache.
- JMX Code Cache pool.
- JFR compilation events.
- Unified compiler logs khi cần.
- CodeCache full warnings.

Tăng giới hạn chỉ sau khi xác minh container headroom và behavior.

### 12.4. OOME unable to create native thread

Kiểm tra:
- Thread count và growth.
- Xss.
- pids.current/pids.max.
- ulimit hoặc service manager limits.
- NMT Thread category.
- CPU quota và executor queue.

Heap dump có thể không giải thích được lỗi tạo native thread. Thread dump và OS/cgroup process limits thường quan trọng hơn.

### 12.5. Direct buffer memory OOME

Kiểm tra:
- BufferPoolMXBean direct pool.
- MaxDirectMemorySize.
- Buffer count/capacity/used.
- Pool release/eviction.
- Netty hoặc framework allocator metrics nếu dùng.
- RSS/cgroup current.

Heap có thể còn nhiều chỗ vì direct buffers nằm ngoài heap.

## 13. Bộ lệnh thu thập diagnostics

### 13.1. JVM flags và heap

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
~~~

### 13.2. Thread và class loaders

~~~shell
jcmd <pid> Thread.print
jcmd <pid> VM.classloader_stats
~~~

Một số lệnh phụ thuộc JDK/vendor và quyền attach. Dùng jcmd help để xác minh command khả dụng.

### 13.3. Code cache và NMT

~~~shell
jcmd <pid> Compiler.codecache
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT cần bật từ startup. Nếu chưa bật, không thể lấy đầy đủ historical accounting hồi tố.

### 13.4. GC logging và JFR

JDK 9+ có thể bật GC logging:

~~~shell
-Xlog:gc*=info,safepoint=info:file=/diagnostics/gc.log:time,uptime,level,tags
~~~

Có thể dùng JFR để theo dõi allocation, compilation, GC, threads và custom application events. Lưu recording ra volume bền vững hoặc dump định kỳ để không mất dữ liệu khi container bị kill.

### 13.5. Linux process và cgroup

~~~shell
grep -E 'VmRSS|VmHWM|VmSize|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Đọc đúng cgroup path từ process. Đường dẫn ví dụ có thể khác ở nested cgroups hoặc cgroup v1.

## 14. Tình huống thực tế

### 14.1. Service có 1.000 platform threads

Container limit 4 GiB, Xmx=2 GiB, Xss=1 MiB. Thread count tăng lên 1.000.

Ước lượng stack reservation có thể lên khoảng 1 GiB, chưa tính guard pages, thread metadata và native resources. Nếu nhiều stack pages được chạm, RSS có thể tăng đáng kể.

Cách xử lý:
1. Xác định vì sao thread count cao.
2. Kiểm tra thread dump và executor configuration.
3. Giới hạn pool và queue.
4. Đánh giá virtual threads nếu workload chủ yếu blocking I/O.
5. Không giảm Xss trước khi test stack depth và native calls.
6. Tính lại memory budget.

### 14.2. Metaspace tăng sau mỗi lần reload plugin

Dấu hiệu:
- Heap used sau GC gần như ổn định.
- Metaspace tăng sau mỗi reload.
- Class loader count tăng.
- Unloaded class count thấp.

Cách xử lý:
1. Lấy VM.classloader_stats.
2. Dùng heap dump tìm reference giữ loader.
3. Kiểm tra ThreadLocal, thread context class loader, static registry và listener.
4. Đóng executor, deregister driver/listener và clear references khi unload.
5. Chạy soak test qua nhiều chu kỳ reload.

### 14.3. Code cache full trong service có generated classes

Dấu hiệu:
- Log có CodeCache is full.
- Compiler warnings hoặc compilation disabled.
- Heap còn nhiều.
- Latency/throughput thay đổi sau thời gian chạy.

Cách xử lý:
1. Lấy Compiler.codecache.
2. Xem JMX Code Cache pool.
3. Xác định dynamic code generation và compilation churn.
4. Kiểm tra ReservedCodeCacheSize và JDK flags.
5. Đánh giá headroom trước khi tăng capacity.
6. Benchmark warm-up và steady state sau thay đổi.

### 14.4. Direct buffer OOME nhưng heap còn trống

Dấu hiệu:
- OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory.
- Heap used thấp.
- BufferPoolMXBean direct memoryUsed gần giới hạn.
- RSS/cgroup memory tăng.

Cách xử lý:
1. Đo direct pool count/capacity/used.
2. Kiểm tra MaxDirectMemorySize.
3. Xem allocator metrics của framework.
4. Kiểm tra buffer release và reference lifecycle.
5. Giới hạn buffer pool/concurrency.
6. Chỉ tăng cap nếu container còn native headroom được đo.

## 15. Checklist trước khi triển khai

### Thread stacks
- [ ] Platform thread count và peak count đã được đo.
- [ ] Xss được xác minh trên đúng JDK/OS.
- [ ] Thread pools và queues có giới hạn.
- [ ] Virtual thread state được phân biệt với carrier stacks.
- [ ] pids/thread limits được kiểm tra.
- [ ] StackOverflowError và native call paths đã được test.

### Metaspace
- [ ] Metaspace used/committed và peak đã được đo.
- [ ] Class loading/unloading trend được quan sát.
- [ ] Class loader lifecycle có owner rõ ràng.
- [ ] Generated classes/proxies được tính vào budget.
- [ ] MaxMetaspaceSize chỉ đặt theo evidence.
- [ ] Compressed class space được kiểm tra nếu dùng compressed class pointers.

### Code cache
- [ ] Code cache capacity và usage được theo dõi.
- [ ] Compiler.codecache hoặc JMX pool đã được kiểm tra.
- [ ] CodeCache full warnings được giám sát.
- [ ] ReservedCodeCacheSize phù hợp workload và headroom.

### Native memory
- [ ] Direct/mapped buffer pools được theo dõi.
- [ ] MaxDirectMemorySize được tính trong budget.
- [ ] JNI/FFM ownership và release rõ ràng.
- [ ] NMT được bật nếu cần diagnostics.
- [ ] RSS/PSS và cgroup memory được đối chiếu.
- [ ] File cache, kernel và sidecars được xem xét.
- [ ] Có headroom cho burst và rollout.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Xmx là toàn bộ memory của JVM | Heap chỉ là một vùng trong process/container |
| Reserved bằng RSS | Reserved là address space; RSS là resident pages |
| Committed bằng resident | Committed và resident có semantics khác |
| Mỗi platform thread chỉ tốn đúng Xss RAM | Xss chủ yếu mô tả stack sizing; actual resident pages và overhead thay đổi |
| Virtual thread cần một native stack Xss riêng | Virtual thread stack chunks được quản lý trong heap; carrier threads có native stacks |
| Giảm Xss luôn an toàn | Có thể gây StackOverflowError hoặc native stack problems |
| Metaspace nằm trong Java heap | Metaspace là native memory trong HotSpot |
| Tăng MaxMetaspaceSize sửa class loader leak | Nó chỉ trì hoãn giới hạn; phải tìm loader còn reachable |
| CompressedClassSpaceSize là memory resident ngay lập tức | Đây là vùng capacity/reservation theo JVM semantics |
| Code cache thuộc heap | Compiled machine code nằm trong native code cache |
| Code cache đầy nghĩa heap đầy | Hai vùng độc lập |
| MaxDirectMemorySize giới hạn mọi native allocation | Nó chỉ áp dụng direct buffers theo cơ chế JDK |
| NMT là toàn bộ native memory | NMT không theo dõi đầy đủ JNI/native libraries/kernel/file cache |
| RSS tăng chắc chắn là Java leak | Có thể do stack, mappings, allocator, native code hoặc file cache |
| NMT committed có thể cộng với RSS | Hai metric có thể mô tả cùng memory ở phạm vi khác nhau |
| Heap dump giải thích được mọi OOM | Heap dump không mô tả đầy đủ native allocations hoặc cgroup accounting |
| Container memory limit có thể dùng hết cho heap | Cần budget cho native memory, kernel accounting và headroom |

## 17. Quy trình ra quyết định

1. **Xác định giới hạn:** lấy container memory limit và cgroup path thực tế.
2. **Ghi runtime identity:** JDK vendor/build, OS, architecture, container runtime.
3. **Đo heap:** used/committed/max, post-GC live set và allocation rate.
4. **Đo threads:** platform thread count, peak count, Xss và PID limits.
5. **Đo Metaspace:** used/committed, class loading/unloading và class loader count.
6. **Đo code cache:** capacity, used, committed và compiler warnings.
7. **Đo direct buffers:** count, total capacity và memoryUsed.
8. **Bật/đọc NMT:** summary/diff theo category nếu đã bật từ startup.
9. **Đọc process metrics:** RSS/PSS, mappings và thread count.
10. **Đọc cgroup metrics:** current, peak, memory.stat, memory.events và pids.
11. **Phân biệt reserved/committed/resident:** tránh cộng trùng.
12. **Lập budget:** heap + các vùng ngoài heap + OS/cgroup accounting + headroom.
13. **Điều chỉnh một biến:** Xmx, Xss, Metaspace cap, code cache cap, direct buffer cap hoặc pool size.
14. **Benchmark lại:** startup, steady state, burst, soak và shutdown.
15. **Xác minh incident behavior:** OOME, OOM kill, thread creation failure và code cache exhaustion.
16. **Ghi cấu hình đã kiểm chứng:** lưu flags, metrics baseline và giới hạn workload.

## 18. Ghi nhớ

- Java heap không phải toàn bộ memory footprint của JVM hoặc container.
- Phân biệt reserved address space, committed memory, used memory và resident pages.
- Platform threads cần native stacks; stack reservation tăng theo thread count và Xss.
- Xss quá nhỏ có thể gây StackOverflowError hoặc native call failures.
- Virtual threads dùng stack chunks trong heap và chạy trên carrier platform threads; không nhân virtual thread count với Xss.
- Thread count cao còn tiêu thụ native metadata, PID slots, scheduler và các resource khác.
- Metaspace lưu class metadata trong native memory; class loader lifecycle quyết định khả năng unload.
- MaxMetaspaceSize giới hạn Metaspace nhưng không sửa class loader leak.
- Compressed class space có capacity/reservation riêng; không đồng nhất với resident memory.
- Code cache lưu compiled machine code và stubs; ReservedCodeCacheSize giới hạn capacity.
- Code cache full có thể làm compilation bị hạn chế và ảnh hưởng performance dù heap còn trống.
- Direct buffers nằm ngoài heap; BufferPoolMXBean giúp theo dõi direct/mapped pools.
- MaxDirectMemorySize không giới hạn mọi JNI/FFM/native allocation.
- NMT theo dõi một số HotSpot native categories, không phải toàn bộ process hoặc cgroup memory.
- RSS/PSS, NMT, JMX và cgroup metrics có phạm vi khác nhau; không cộng cơ học.
- Lập ngân sách cho heap, stacks, Metaspace, code cache, buffers, native libraries, kernel/file cache và safety headroom.
- Đặt Xmx sau khi đo native footprint và peak memory; không dùng toàn bộ container limit cho heap.
- Chẩn đoán heap ổn định nhưng RSS tăng bằng NMT, classloader stats, thread count, BufferPoolMXBean, smaps và cgroup metrics.
- Benchmark cả startup, steady state, burst, soak và rollout để xác nhận budget.

Khi JVM trong container tiến gần memory limit, hãy phân rã footprint theo vùng trước khi thay đổi Xmx. Thread stacks phụ thuộc platform thread count và Xss; Metaspace phụ thuộc class metadata và class loader lifecycle; code cache phụ thuộc JIT compilation; native memory còn gồm buffers, JNI/FFM, libraries và OS accounting. Đối chiếu reserved/committed/used với RSS và cgroup metrics, rồi dành headroom cho burst. Cách làm này giúp tránh OOM kill, native thread failure và suy giảm hiệu năng do code cache hoặc Metaspace cạn.

## Tài liệu tham khảo

- Java launcher and JVM options: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- HotSpot Virtual Machine Guide: https://docs.oracle.com/en/java/javase/25/vm/
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html
- Java Memory Management APIs: https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/package-summary.html
- BufferPoolMXBean: https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/BufferPoolMXBean.html
- Java Thread API: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html
- Java Virtual Threads guide: https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html
- Linux cgroup v2 memory controller: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux proc process status: https://man7.org/linux/man-pages/man5/proc_pid_status.5.html
- Linux proc smaps: https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html

