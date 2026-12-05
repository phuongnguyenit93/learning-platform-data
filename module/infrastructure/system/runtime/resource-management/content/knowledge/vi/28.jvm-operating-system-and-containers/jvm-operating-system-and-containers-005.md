# Dự phòng thread stack, metaspace, code cache và direct memory

## 1. Vì sao heap không đại diện cho toàn bộ bộ nhớ JVM?

Một JVM chạy trong container cần nhiều vùng nhớ ngoài Java heap. Ngoài object được cấp phát bằng new, process còn dùng thread stack, metaspace để lưu class metadata, code cache cho mã máy do JIT biên dịch, direct memory cho I/O và các vùng native do JVM, JNI, thư viện hệ thống hoặc allocator cấp phát.

Vì vậy, container có memory limit 2 GiB không thể mặc định đặt `-Xmx2g` rồi mong JVM chạy ổn định. Heap có thể chưa đầy nhưng process vẫn bị cgroup OOM kill do direct buffer, thread stack, metaspace, native allocation hoặc file-backed memory làm tổng memory charge vượt giới hạn.

Trong module RUNTIME_RESOURCE_MANAGEMENT, việc quản lý CPU và bộ nhớ phải tính cả vòng đời cấp phát, giới hạn và thu hồi của thread, file, socket, connection pool và buffer. Bài này tập trung vào bốn vùng native/JVM thường bị bỏ sót trong capacity planning: thread stack, metaspace, code cache và direct memory; cách đọc chúng trong JVM và container; cùng cách dự phòng tổng memory budget.

## 2. Bản đồ bộ nhớ của một JVM process

Một JVM process thường sử dụng các nhóm sau:

| Nhóm | Nội dung | Ví dụ giới hạn/quan sát |
|---|---|---|
| Java heap | Object, array và phần lớn dữ liệu ứng dụng | `-Xms`, `-Xmx`, heap used/committed |
| Thread stack | Stack frame, local variable và call state của từng platform thread | `-Xss`, số thread, NMT Thread |
| Metaspace | Class metadata, method metadata và cấu trúc liên quan | `-XX:MaxMetaspaceSize`, Metaspace used/committed |
| Compressed class space | Class metadata trong vùng địa chỉ riêng khi compressed class pointers được dùng | `-XX:CompressedClassSpaceSize` |
| Code cache | Mã máy đã biên dịch bởi JIT và một số stub/runtime code | `-XX:ReservedCodeCacheSize` |
| Direct memory | ByteBuffer/direct buffer và một số vùng off-heap | `-XX:MaxDirectMemorySize`, BufferPoolMXBean |
| JVM/native internals | GC structures, compiler, symbols, class space phụ trợ, thread-local allocation và runtime | Native Memory Tracking |
| JNI/native libraries | C/C++ allocation, TLS, compression, database driver và thư viện khác | NMT có thể không bao phủ toàn bộ |
| Memory mapping và file cache | Mapped file, shared library, page cache và memory do kernel charge | RSS, `/proc`, cgroup memory stats |

Bảng này là bản đồ khái niệm, không phải phép cộng trực tiếp giữa mọi số đo. Một số vùng được reserve địa chỉ ảo trước nhưng chỉ commit hoặc resident một phần; shared library có thể được map vào nhiều process; cgroup memory accounting còn có quy tắc riêng cho anonymous, file cache và kernel memory.

## 3. Reserved, committed, used và resident khác nhau

Khi đọc số liệu native memory, cần phân biệt:

- **Reserved:** JVM hoặc allocator giữ một vùng địa chỉ ảo để có thể sử dụng sau này. Chưa có nghĩa toàn bộ vùng đã chiếm RAM vật lý.
- **Committed:** vùng đã được hệ điều hành/JVM cam kết cho việc sử dụng theo cơ chế của vùng đó. Committed không luôn đồng nghĩa mọi page đã resident.
- **Used:** phần đang chứa dữ liệu hoặc đang được sử dụng theo metric của vùng đó.
- **RSS:** resident set size, lượng page của process hiện đang resident trong RAM theo cách kernel báo cáo.
- **Container memory usage:** lượng memory được cgroup tính cho container/cgroup; có thể gồm anonymous memory, file cache và một số khoản kernel charge tùy phiên bản/kernel.

Không so `-Xmx` với RSS rồi kết luận phần chênh lệch chính là leak. Heap committed, native committed, mapped file, shared pages và cgroup accounting có thể khác nhau.

### 3.1. Vì sao reserved lớn nhưng RSS thấp?

Một thread stack có thể reserve một vùng address space lớn nhưng chỉ chạm một phần page. Direct buffer hoặc metaspace cũng có thể có reserved capacity lớn hơn phần đang sử dụng. Ngược lại, một vùng native có thể tăng RSS mà không hiện rõ trong Java heap histogram.

Khi điều tra, xem nhiều lớp số liệu cùng lúc: JVM subsystem metrics, NMT, process RSS và cgroup memory. Không dùng một con số đơn lẻ làm đại diện cho toàn bộ process.

## 4. Thread stack: bộ nhớ theo số lượng thread

Mỗi platform thread của JVM có stack riêng. Stack chứa stack frame của method, return address, local variable và dữ liệu phục vụ lời gọi lồng nhau. Stack thường được reserve khi thread được tạo và commit theo nhu cầu, tùy JVM và OS.

Nếu có nhiều thread, tổng vùng stack có thể trở thành một phần lớn của native memory. Ví dụ, 500 platform thread với stack size cấu hình 1 MiB tạo ra khoảng 500 MiB stack address-space reservation theo phép nhân đơn giản; lượng committed/RSS thực tế có thể thấp hơn, nhưng không nên bỏ qua khi lập ngân sách.

### 4.1. `-Xss` giới hạn stack mỗi thread

Có thể đặt stack size của platform thread bằng:

    -Xss512k

hoặc:

    -Xss1m

Giảm `-Xss` có thể giảm reservation/commit tiềm năng trên mỗi thread, nhưng stack quá nhỏ có thể gây `StackOverflowError`, nhất là với recursion sâu, framework có call chain dài hoặc native call cần stack.

Không chọn `-Xss` chỉ để giảm memory. Kiểm thử với workload thực, call depth lớn, exception path và thư viện JNI/native đang dùng. Giá trị mặc định phụ thuộc JVM, OS và kiến trúc.

### 4.2. Thread count cũng bị giới hạn bởi hệ điều hành

Tạo thread có thể thất bại dù Java heap còn nhiều. Các giới hạn có thể đến từ:
- Linux PID/thread limit của cgroup (`pids.max`).
- User process/thread limit (`ulimit -u`, RLIMIT_NPROC).
- Kernel thread/PID capacity.
- Virtual address space và native memory.
- Stack reservation/commit.
- Container memory limit.
- JVM hoặc thư viện native có giới hạn nội bộ.

Lỗi thường gặp là `OutOfMemoryError: unable to create native thread`. Đây không nhất thiết là Java heap OOM; cần kiểm tra số thread, stack, PID cgroup và native memory.

### 4.3. Đếm thread theo loại

Thread count của JVM gồm nhiều nhóm:
- Application/platform threads.
- GC threads.
- JIT compiler threads.
- VM service threads.
- Cleaner, reference handler và notification threads.
- Framework, driver và agent threads.

Chỉ đếm thread do ứng dụng tạo có thể đánh giá thiếu tổng số thread thực tế. Dùng `jcmd <pid> Thread.print` hoặc thread dump, `ThreadMXBean` và `/proc/<pid>/status` để đối chiếu.

## 5. Platform threads và virtual threads

Platform thread thường gắn với OS thread trong suốt thời gian tồn tại. Mỗi thread có stack native riêng và tiêu thụ tài nguyên kernel/JVM.

Virtual thread là thread nhẹ do Java runtime quản lý và được mount lên platform thread (carrier) khi chạy. Không nên tính một virtual thread như một OS thread có stack native đầy đủ. Tuy vậy, virtual thread vẫn giữ Java state, continuation/stack chunks và object context trên heap; khi bị pin hoặc khi code dùng native/monitor theo điều kiện của JDK, carrier có thể bị chiếm lâu hơn dự kiến.

Virtual threads giảm chi phí tạo nhiều task đồng thời trong một số workload blocking, nhưng không làm biến mất giới hạn:
- Database connection pool.
- Remote API concurrency.
- File descriptor và socket.
- Heap giữ continuation/request context.
- Native stack của carrier platform threads.
- CPU capacity và downstream rate limit.

Vẫn cần semaphore, connection pool cap, admission control và deadline. Không dùng số virtual thread lớn làm lý do bỏ giới hạn in-flight work.

## 6. Metaspace: nơi JVM lưu class metadata

Metaspace lưu metadata của class như cấu trúc class, method metadata và dữ liệu runtime liên quan. Trong HotSpot hiện đại, metaspace nằm ngoài Java heap và sử dụng native memory.

Class metadata thường được gắn với class loader. Khi class loader không còn reachable và class có thể unload, metadata tương ứng có thể được thu hồi trong quá trình class unloading/GC phù hợp.

### 6.1. Vì sao metaspace tăng?

Các nguyên nhân thường gặp:
- Ứng dụng tạo class động liên tục.
- Proxy, bytecode generation hoặc scripting tạo nhiều class.
- Hot reload/deploy tạo class loader mới nhưng loader cũ vẫn bị giữ reference.
- ThreadLocal, static field, callback hoặc registry giữ object từ class loader cũ.
- Framework/agent tạo class với cache không có eviction.
- Class unloading không xảy ra hoặc không đủ thường xuyên.

Metaspace tăng liên tục sau mỗi lần redeploy là dấu hiệu cần điều tra classloader retention, không nên chỉ tăng cap để che vấn đề.

### 6.2. `-XX:MaxMetaspaceSize`

Có thể đặt giới hạn:

    -XX:MaxMetaspaceSize=192m

Khi metaspace tiến gần giới hạn, JVM có thể thực hiện GC/class unloading để thu hồi metadata không còn dùng. Nếu không đủ khả năng thu hồi, ứng dụng có thể gặp `OutOfMemoryError: Metaspace`.

Giới hạn quá thấp làm ứng dụng không khởi động được hoặc lỗi khi tạo class/proxy mới. Đặt cap dựa trên baseline sau warmup, số class, framework, agent, hot deploy và peak load.

### 6.3. Compressed class space

Khi compressed class pointers được bật, JVM có thể dùng một vùng compressed class space riêng. `-XX:CompressedClassSpaceSize` đặt kích thước vùng này trong các JVM hỗ trợ tùy chọn đó.

Đừng cộng máy móc `MaxMetaspaceSize` và `CompressedClassSpaceSize` như hai pool độc lập hoàn toàn nếu implementation đã tính vùng class space bên trong giới hạn metaspace. Kiểm tra NMT và tài liệu của đúng JVM build để hiểu reservation/commit thực tế.

## 7. Classloader leak và cách chẩn đoán metaspace

Một class loader có thể không được thu hồi nếu còn reference từ:
- Static registry hoặc singleton.
- ThreadLocal trên thread sống lâu.
- Thread context class loader.
- Timer, executor hoặc callback chưa hủy.
- JDBC driver hoặc logging/plugin registry.
- Cache giữ `Class`, `Method`, proxy hoặc instance.
- Native code giữ global reference tới Java object.

Khi redeploy, class loader mới được tạo nhưng loader cũ vẫn sống; metaspace tăng theo từng chu kỳ.

Các bước điều tra:
1. Theo dõi Metaspace used/committed sau warmup và sau mỗi redeploy.
2. Dùng class histogram hoặc classloader statistics nếu JVM hỗ trợ.
3. Lấy heap dump để tìm đường reference giữ class loader.
4. Kiểm tra thread context class loader và ThreadLocal.
5. Xác nhận executor/timer/listener của deployment cũ đã shutdown.
6. Kiểm tra agent, proxy generator và cache class động.

`MaxMetaspaceSize` chỉ đặt giới hạn. Nó không sửa classloader leak.

## 8. Code cache: bộ nhớ cho mã máy JIT

JVM JIT compiler biên dịch bytecode nóng thành mã máy để tăng hiệu năng. Mã đã biên dịch và một số runtime stub được lưu trong code cache, thường nằm ngoài Java heap.

Khi code cache gần đầy, JVM có thể không còn đủ chỗ cho compilation mới. Tùy JVM/version và cấu hình, compiler có thể giảm hoạt động hoặc dừng biên dịch một số method; hiệu năng có thể giảm dù heap còn dư.

### 8.1. `-XX:ReservedCodeCacheSize`

Ví dụ:

    -XX:ReservedCodeCacheSize=128m

Đây là giới hạn reservation của code cache trong các HotSpot JVM hỗ trợ flag này. `-XX:InitialCodeCacheSize` có thể điều chỉnh kích thước ban đầu. Cần xác nhận tên/semantics flag theo JVM vendor và phiên bản.

Đặt quá thấp có thể làm code cache đầy khi ứng dụng có nhiều method, framework, proxy hoặc workload JIT lớn. Đặt quá cao cũng làm tăng reservation và có thể ảnh hưởng memory budget của container.

### 8.2. Theo dõi code cache

Có thể quan sát qua:
- `jcmd <pid> Compiler.codecache`.
- JMX `MemoryPoolMXBean` cho code cache pools nếu JVM expose.
- JFR compilation/code cache events.
- JVM log liên quan compiler/code cache.

Theo dõi used, max, free và xu hướng tăng sau warmup. Đừng kết luận code cache leak chỉ từ reservation cao; xem used và trạng thái compilation.

### 8.3. Code cache không phải metaspace

Metaspace lưu metadata của class; code cache lưu mã máy JIT. Tăng class count có thể gián tiếp làm tăng compilation, nhưng hai vùng có giới hạn và triệu chứng khác nhau. Chẩn đoán theo đúng subsystem thay vì gộp tất cả thành "native memory".

## 9. Direct memory: vùng nhớ ngoài heap cho buffer

`ByteBuffer.allocateDirect()` tạo direct buffer, thường được dùng cho I/O native và các pipeline cần giảm một số lần copy. Direct buffer không nằm trong Java heap như byte array thông thường, nhưng vẫn tiêu thụ native memory và được quản lý vòng đời thông qua JVM/DirectByteBuffer implementation.

Ví dụ:

    ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);

Buffer có capacity 1 MiB. Nếu ứng dụng tạo nhiều buffer mà không giới hạn hoặc giữ reference quá lâu, direct memory có thể tăng mạnh trong khi heap usage trông vẫn thấp.

### 9.1. `-XX:MaxDirectMemorySize`

Có thể đặt giới hạn cho direct buffer allocations được quản lý theo cơ chế của JVM:

    -XX:MaxDirectMemorySize=256m

Flag này không phải giới hạn toàn bộ native/off-heap memory. JNI, Unsafe, Foreign Function & Memory API, thư viện Netty/native allocator, mmap và nhiều thư viện C có thể cấp phát native memory theo cơ chế riêng.

Do đó, không suy luận rằng `MaxDirectMemorySize=256m` nghĩa process không thể dùng hơn 256 MiB ngoài heap.

### 9.2. Direct buffer lifecycle

Một direct buffer cần lifecycle rõ:
- Allocate hoặc borrow từ pool.
- Dùng trong operation sở hữu nó.
- Không để view/duplicate/slice thoát khỏi lease.
- Return về pool hoặc bỏ reference khi hoàn tất.
- Zero dữ liệu nhạy cảm nếu policy yêu cầu.
- Theo dõi tổng capacity và số buffer đang giữ.

`clear()` chỉ reset position/limit; nó không zero byte và không giải phóng direct memory. Bỏ reference cũng không bảo đảm native memory được thu hồi ngay lập tức; thời điểm phụ thuộc GC/cleaner/JVM implementation.

### 9.3. ByteBuffer view và shared backing storage

`slice()`, `duplicate()` và read-only view thường chia sẻ backing storage với buffer gốc. Nếu return buffer gốc về pool trong khi view còn được dùng, borrower mới có thể ghi đè dữ liệu view cũ đang đọc.

Lease phải sống tới khi mọi consumer/view hoàn tất. Nếu cần dữ liệu độc lập lâu hơn, copy sang vùng nhớ do consumer sở hữu.

## 10. Phân biệt direct buffer với native allocation khác

Các nguồn native memory thường gặp:
- DirectByteBuffer từ `allocateDirect()`.
- Netty pooled/unpooled allocator.
- JNI malloc/new.
- Unsafe hoặc Foreign Memory API.
- Memory-mapped file.
- TLS/compression/database native library.
- Thread stack và JVM runtime structures.

Không phải mọi nguồn đều bị giới hạn bởi `MaxDirectMemorySize`, và không phải mọi nguồn đều xuất hiện đầy đủ trong BufferPoolMXBean.

Nếu direct buffer metric ổn định nhưng RSS tăng, hãy xem NMT, native allocator, mmap, JNI và cgroup file memory. Nếu NMT không giải thích được toàn bộ RSS, cần kiểm tra thư viện native và hệ điều hành.

## 11. Tổng memory budget trong container

Container memory limit áp dụng cho cgroup, không chỉ Java heap. Một budget cần tính:
- Heap max/committed.
- Thread stacks.
- Metaspace và compressed class space.
- Code cache.
- Direct memory.
- GC/JIT/JVM native structures.
- JNI/native libraries và allocator fragmentation.
- Mapped files, file cache và kernel memory charge.
- Sidecar hoặc process khác nếu nằm cùng cgroup.
- Safety margin cho burst và shutdown.

Không đặt `-Xmx` bằng container memory limit. Nếu heap chạm toàn bộ limit, JVM không còn chỗ cho thread stack, direct buffer, metaspace và native runtime.

### 11.1. Ví dụ budget 2 GiB

Bảng sau chỉ là ví dụ lập kế hoạch ban đầu cho một service; phải thay bằng số đo của workload và đúng cách cgroup accounting:

| Hạng mục | Budget minh họa |
|---|---:|
| Java heap max (`-Xmx`) | 900 MiB |
| Direct buffer cap | 192 MiB |
| Metaspace cap | 160 MiB |
| Code cache reserve | 96 MiB |
| Thread stack planning envelope | 256 MiB |
| GC/JIT/JVM/JNI/native library/allocator headroom | 240 MiB |
| OS/file cache/safety margin | 204 MiB |
| **Tổng** | **2.048 MiB** |

Ví dụ stack envelope 256 MiB có thể tương ứng 256 platform thread với `-Xss1m` ở mức reservation sơ bộ. Committed/RSS thực tế có thể khác. Các vùng reserved cũng không nhất thiết cộng thẳng vào cgroup memory.current; bảng này là envelope bảo thủ để không bỏ sót ngân sách.

Nếu service cần thêm thread hoặc direct buffer, phải lấy phần đó từ budget khác hoặc tăng container limit có kiểm soát. Không giữ mọi cap ở mức tối đa rồi kỳ vọng tất cả subsystem cùng đạt max đồng thời mà không có headroom.

### 11.2. Budget theo replica và fleet

Nếu mỗi pod có memory limit 2 GiB và triển khai 30 pod, fleet có thể cần tới 60 GiB cgroup memory, chưa tính sidecar/daemon và hệ thống nền tảng. Downstream connection/thread cũng tăng theo số replica.

Capacity planning cần nhìn cả per-container và toàn fleet. Scale out không làm tổng memory hoặc connection của hệ thống giảm.

## 12. Cgroup memory và container awareness

Trong Linux container, cgroup giới hạn tài nguyên của nhóm process. Với cgroup v2, các file thường dùng gồm:
- `memory.max`: hard limit memory của cgroup.
- `memory.current`: memory hiện đang được charge.
- `memory.high`: ngưỡng pressure/throttling/reclaim trước hard limit.
- `memory.events`: các sự kiện như high, max, oom và oom_kill.
- `memory.stat`: breakdown anonymous, file và một số loại memory.
- `pids.max` và `pids.current`: giới hạn/số process và thread được tính trong cgroup.

Đường dẫn thực tế phụ thuộc mount namespace, cgroup driver và runtime container. Trong cgroup v1, tên file và semantics khác.

### 12.1. JVM container support

Các JVM hiện đại có khả năng nhận diện container limits khi container support được bật. HotSpot có thể dùng memory/CPU limit để tính một số ergonomic defaults như heap sizing hoặc processor count.

Không giả định mọi JDK vendor/build đều có cùng behavior. Xác nhận:
- JDK version và vendor.
- Container support flags/diagnostic output.
- `Runtime.getRuntime().maxMemory()` hoặc `-XshowSettings:system`.
- Cgroup memory/pid limit thực tế.
- Heap flags có override ergonomic defaults hay không.

JVM nhận diện memory limit không có nghĩa tự động phân bổ đúng budget cho mọi native subsystem.

### 12.2. `MaxRAMPercentage` và heap sizing

Có thể dùng `-XX:MaxRAMPercentage` để đặt tỷ lệ heap tối đa so với memory được JVM nhận diện. Đây vẫn là heap target, không phải tỷ lệ dành cho toàn bộ JVM process.

Ví dụ:

    -XX:MaxRAMPercentage=50

Nếu container có 2 GiB, heap max có thể được tính quanh 1 GiB theo quy tắc và giới hạn khác của JVM. Phần còn lại vẫn cần đủ cho native memory, stack, metaspace, code cache, direct buffer và OS charge.

Đo heap max thực tế sau khi JVM khởi động; không suy từ container limit mà bỏ qua ergonomics và các flag khác.

## 13. Native Memory Tracking (NMT)

Native Memory Tracking là tính năng HotSpot để theo dõi một số nhóm native memory của JVM. Bật từ lúc JVM khởi động:

    -XX:NativeMemoryTracking=summary

Hoặc mức chi tiết hơn:

    -XX:NativeMemoryTracking=detail

NMT có overhead về memory/CPU và không bao phủ mọi allocation native của thư viện bên ngoài JVM. Chọn mức phù hợp cho môi trường chẩn đoán; kiểm tra overhead trước khi bật thường trực trên workload nhạy latency.

### 13.1. Đọc summary

Có thể dùng:

    jcmd <pid> VM.native_memory summary scale=MB

Lệnh cho thấy reserved/committed theo category như Java Heap, Class, Thread, Code, GC, Compiler, Internal, Symbol và các nhóm khác tùy JVM.

NMT summary giúp biết category nào tăng; nó không luôn chỉ ra object/call site chính xác.

### 13.2. Baseline và diff

Sau warmup, tạo baseline:

    jcmd <pid> VM.native_memory baseline

Sau một khoảng tải hoặc sau redeploy:

    jcmd <pid> VM.native_memory summary.diff scale=MB

So sánh giúp phát hiện Thread, Class, Code, GC hoặc Internal tăng bất thường.

Chạy cùng một loại workload và cùng giai đoạn lifecycle để so sánh có ý nghĩa. Nếu baseline được tạo trước warmup, JIT/class loading bình thường có thể trông như leak.

### 13.3. NMT không giải thích toàn bộ RSS

NMT theo dõi allocation qua những đường mà HotSpot instrument. Native library tự gọi malloc, memory mapping hoặc allocator riêng có thể không hiện đầy đủ. Nếu RSS/cgroup usage tăng mà NMT không tăng tương ứng, kiểm tra:
- JNI/native library.
- Netty hoặc allocator bên thứ ba.
- mmap và mapped file.
- libc arena/fragmentation.
- File cache/kernel charge.
- Shared memory và sidecar trong cùng cgroup.

## 14. Các lệnh chẩn đoán thường dùng

Một số lệnh HotSpot/JDK hữu ích:

    jcmd <pid> VM.native_memory summary scale=MB
    jcmd <pid> VM.native_memory baseline
    jcmd <pid> VM.native_memory summary.diff scale=MB
    jcmd <pid> Thread.print
    jcmd <pid> Compiler.codecache
    jcmd <pid> VM.classloader_stats
    jcmd <pid> GC.class_histogram

Các lệnh có thể khác theo JDK vendor/version và quyền attach. Chạy trong container hoặc namespace có thể cần đúng PID, user và attach permissions.

Đối chiếu với OS:
- `/proc/<pid>/status`: VmRSS, VmSize, Threads.
- `/proc/<pid>/smaps_rollup`: RSS/PSS và breakdown nếu được phép.
- `/sys/fs/cgroup/memory.current`, `memory.max`, `memory.stat`, `memory.events`.
- `/sys/fs/cgroup/pids.current`, `pids.max`.

Không chạy heap histogram hoặc detail diagnostics quá thường xuyên trên production nếu overhead chưa được đánh giá.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Vùng cần kiểm tra | Dấu hiệu/đầu mối |
|---|---|---|
| `unable to create native thread` | Thread stack, PID limit, native memory | Thread count, `pids.current`, NMT Thread |
| `OutOfMemoryError: Metaspace` | Metaspace/class loader | Metaspace used, class count, loader retention |
| Code cache full / compilation warning | Code cache/JIT | Used/free code cache, compiler activity |
| `OutOfMemoryError: Direct buffer memory` | Direct memory | BufferPoolMXBean, direct cap, buffer lifecycle |
| Heap còn dư nhưng container OOMKilled | Native/off-heap/cgroup | RSS, memory.current, NMT, memory.stat |
| RSS tăng nhưng NMT ổn định | Native library/mmap/file cache | smaps, allocator, JNI và cgroup stats |
| Thread count tăng sau mỗi deploy | Thread/classloader lifecycle | Thread dump, context classloader, executor shutdown |
| Direct memory tăng sau tải rồi không giảm | Buffer retention/pool | Pool metrics, lease leak, stale views, cleaner lifecycle |

Không kết luận leak chỉ từ một snapshot. Thu thập baseline sau warmup, theo dõi xu hướng trong cùng workload và kiểm tra xem memory có trở về plateau sau khi tải giảm hay không.

## 16. Thread stack budget và kiểm soát thread growth

Ước lượng ban đầu:

    stack reservation envelope ≈ platform thread count × -Xss

Đây là phép tính capacity planning, không phải dự báo RSS chính xác. Một số thread có stack committed thấp hơn reservation; native call và call depth có thể làm committed tăng.

Kiểm soát thread growth bằng:
- Thread pool có maximum size.
- Queue bounded và rejection policy.
- Không tạo thread mới cho mỗi request.
- Giới hạn concurrency theo dependency.
- Shutdown executor khi component dừng.
- Tránh thread leak từ timer, listener, driver và application redeploy.
- Dùng virtual thread khi workload phù hợp nhưng vẫn giới hạn downstream resource.

Nếu thread count tăng liên tục, xem thread name, stack trace và owner. Đừng chỉ giảm `-Xss` để che thread leak.

## 17. Metaspace budget và class unloading

Để dự phòng metaspace:
- Đo class count và Metaspace used/committed sau warmup.
- Đo mức tăng khi load module/plugin/tenant mới.
- Kiểm tra class unloading sau redeploy hoặc unload plugin.
- Giới hạn class generation và cache proxy.
- Dọn ThreadLocal, thread context class loader và listener.
- Đặt `MaxMetaspaceSize` với headroom cho peak class loading.
- Theo dõi compressed class space nếu bật compressed class pointers.

Nếu ứng dụng dùng plugin hoặc hot reload, test nhiều chu kỳ load/unload. Một lần khởi động sạch không thể phát hiện classloader leak sau 20 lần redeploy.

## 18. Code cache budget và JIT warmup

Code cache cần đủ cho method được JIT compile và runtime stubs. Workload khác nhau có số lượng method nóng khác nhau; framework/proxy generation và agent cũng có thể ảnh hưởng.

Theo dõi code cache sau warmup và trong peak workload. Nếu code cache đầy:
- Xác định pool/segment nào đầy nếu JVM expose.
- Kiểm tra compilation log/JFR.
- Xem số method được compile và deoptimized.
- Xác nhận agent/instrumentation có tạo nhiều compiled code không.
- Điều chỉnh `ReservedCodeCacheSize` sau khi đo, không tăng vô hạn.

Tăng code cache có thể cải thiện compilation headroom nhưng làm giảm phần budget dành cho các native subsystem khác.

## 19. Direct memory budget và pool ownership

Đặt direct memory cap chỉ là một lớp bảo vệ. Ứng dụng vẫn cần pool/allocator budget theo:
- Maximum pooled bytes.
- Maximum buffer capacity.
- Maximum concurrent leases.
- Maximum retained idle bytes.
- Maximum payload size.
- Allocation rate và reuse rate.
- Timeout/lease duration.
- Shutdown cleanup.

Khi return buffer:
- Xác nhận operation và mọi view đã hoàn tất.
- Reset state theo contract.
- Zero dữ liệu nhạy cảm nếu cần.
- Không giữ stale reference.
- Loại buffer hỏng hoặc vượt retention budget.
- Theo dõi active/idle bytes và lease age.

Không cho pool giữ mọi buffer từng được cấp phát. Idle pool cần maximum bytes/entry và eviction policy.

## 20. Ví dụ cấu hình JVM trong container

Một cấu hình minh họa cho container 2 GiB:

    java \
      -Xms512m \
      -Xmx900m \
      -Xss1m \
      -XX:MaxMetaspaceSize=160m \
      -XX:ReservedCodeCacheSize=96m \
      -XX:MaxDirectMemorySize=192m \
      -XX:NativeMemoryTracking=summary \
      -jar app.jar

Đây không phải cấu hình mặc định nên copy vào production. Các giá trị phải được điều chỉnh theo:
- Số platform thread và stack depth.
- Số class/framework/agent.
- Code cache usage sau warmup.
- Direct buffer peak và pool retention.
- JNI/native library allocation.
- GC collector và native overhead.
- Cgroup memory limit và safety margin.

Nếu container limit thay đổi, hãy tính lại toàn bộ budget. Đặt `-Xmx` cố định có thể bỏ qua khả năng container nhỏ hơn ở môi trường khác.

### 20.1. Kiểm tra sau khi khởi động

Xác minh:
- JVM nhận diện đúng container memory limit.
- Heap max thực tế đúng dự kiến.
- NMT categories ở baseline hợp lý.
- Thread count không vượt PID/thread budget.
- Metaspace và code cache có headroom.
- Direct buffer pool không vượt cap.
- `memory.current` còn safety margin dưới `memory.max`.
- Không có OOM event hoặc PID limit event.

## 21. Kiểm thử capacity và failure boundary

Các test nên bao gồm:
- Tăng platform thread tới giới hạn thiết kế và đo RSS/stack/native memory.
- Tạo thread burst để xác nhận `unable to create native thread` được xử lý và alert.
- Load/unload classloader nhiều chu kỳ để kiểm tra metaspace trở về plateau.
- Tạo class/proxy động dưới peak workload.
- Làm nóng JIT và theo dõi code cache usage.
- Cấp direct buffer đến budget rồi xác nhận allocation bị giới hạn.
- Return/reuse buffer và kiểm tra lease, stale view, zeroization.
- So sánh heap usage, NMT, RSS và cgroup memory.
- Giả lập JNI/native allocation hoặc mmap để nhận diện phần NMT không bao phủ.
- Restart container và xác nhận memory baseline sau startup.
- Chạy stress test dưới memory limit thực tế, không chỉ trên host lớn.
- Theo dõi `memory.events`, OOM kill và PID limit trong suốt test.

Test phải có cả steady state và burst; đo sau warmup và sau khi tải giảm. Không dùng một lần GC cưỡng bức làm bằng chứng memory leak đã được sửa.

## 22. Quy trình điều tra khi container gần OOM

Khi `memory.current` tiến gần `memory.max`:

1. Xác nhận đúng cgroup/container và memory limit.
2. Xem `memory.events`, `memory.stat` và xu hướng `memory.current`.
3. Đọc heap used/committed/max.
4. Đọc NMT summary và diff nếu đã bật.
5. Kiểm tra thread count, stack configuration và `pids.current`.
6. Kiểm tra Metaspace, class count và classloader retention.
7. Kiểm tra code cache used/free.
8. Kiểm tra direct buffer pool và allocator metrics.
9. Đối chiếu RSS/PSS, mmap, JNI/native library và file cache.
10. Xác định subsystem tăng theo thời gian hay tăng theo tải.
11. Áp dụng giới hạn phù hợp: thread pool, direct pool, metaspace/code cache cap hoặc payload budget.
12. Giữ safety margin và theo dõi sau khi traffic trở về bình thường.

Nếu process bị OOMKilled trước khi JVM ghi heap dump hoặc log, dùng cgroup events, container runtime metrics, NMT/log đã thu thập trước đó và core/diagnostic data phù hợp. Không chờ đến lúc OOM mới bật mọi công cụ chẩn đoán.

## 23. Những lỗi thường gặp

1. Đặt `-Xmx` bằng toàn bộ container memory limit.
2. Coi heap là toàn bộ memory của JVM.
3. Cộng reserved memory như thể tất cả đã resident.
4. Bỏ qua thread stack khi tạo nhiều platform thread.
5. Giảm `-Xss` quá thấp và gây StackOverflowError.
6. Chỉ đếm application thread, bỏ qua JVM/GC/JIT/driver threads.
7. Cho rằng virtual thread không tiêu thụ memory hoặc không cần concurrency cap.
8. Tăng `MaxMetaspaceSize` để che classloader leak.
9. Nhầm metaspace với code cache.
10. Đặt code cache quá thấp và làm JIT hết chỗ.
11. Nghĩ `MaxDirectMemorySize` giới hạn mọi native allocation.
12. Nghĩ `clear()` giải phóng hoặc zero direct buffer.
13. Để slice/duplicate thoát khỏi buffer lease.
14. Chỉ xem heap histogram khi RSS tăng.
15. Cho rằng NMT bao phủ mọi JNI/native library allocation.
16. Không theo dõi cgroup memory và PID limit.
17. Không dự phòng memory cho file cache/kernel/sidecar.
18. Chỉ kiểm thử trên host, không kiểm thử dưới container limit thực.
19. Đặt cap theo từng replica mà quên tổng fleet.
20. Không giữ baseline NMT sau warmup để so sánh.

## 24. Checklist thiết kế và vận hành

Trước khi triển khai JVM trong container, hãy xác nhận:

- Heap max nhỏ hơn container memory limit và có native headroom.
- Thread stack budget được tính theo platform thread count và `-Xss`.
- OS PID/thread limit được kiểm tra cùng JVM thread count.
- Virtual thread được tính theo heap/context và carrier thread, không nhầm với OS thread.
- Metaspace có baseline, headroom và `MaxMetaspaceSize` phù hợp.
- Classloader unload được kiểm tra sau redeploy/plugin lifecycle.
- Compressed class space được hiểu theo JVM version/flags.
- Code cache đủ cho JIT workload và có metric used/free.
- Direct memory có cap và allocator/pool budget riêng.
- JNI, Unsafe, FFM, mmap và native libraries được tính ngoài direct buffer cap.
- Reserved/committed/used/RSS/cgroup usage không bị đánh đồng.
- NMT được bật ở mức phù hợp khi cần chẩn đoán.
- `jcmd`, thread dump và cgroup metrics có thể thu thập trong container.
- `memory.current`, `memory.max`, `memory.events`, `pids.current` được giám sát.
- Có safety margin cho native allocation, file cache và burst.
- Capacity được tính theo replica và fleet.
- Stress test chạy dưới memory/PID limit tương tự production.
- Có alert trước khi chạm OOM/PID exhaustion.

Thread stack, metaspace, code cache và direct memory đều nằm ngoài Java heap nhưng cùng cạnh tranh ngân sách của process/container. `-Xmx` không giới hạn chúng; mỗi vùng cần cap, metric và lifecycle riêng. Hãy dự phòng native headroom, theo dõi NMT cùng RSS/cgroup, giới hạn thread và buffer pool, kiểm tra classloader/JIT growth và thử tải dưới container limit thật để tránh tình trạng heap còn trống nhưng process vẫn bị OOM kill.

