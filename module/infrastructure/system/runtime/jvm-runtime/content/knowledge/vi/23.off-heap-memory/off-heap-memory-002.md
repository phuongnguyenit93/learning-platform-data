# Metaspace, code cache, stack và bộ nhớ phục vụ GC

## 1. Bức tranh bộ nhớ ngoài heap trong JVM

Java heap chỉ là một phần trong bộ nhớ của một JVM process. JVM còn cần native memory cho class metadata, mã máy do JIT tạo ra, stack của platform thread, cấu trúc nội bộ của garbage collector và nhiều thành phần runtime khác.

Các vùng này có vòng đời và cách quản lý khác nhau:

- **Metaspace** giữ metadata của class và cấu trúc liên quan đến class loader.
- **Code cache** giữ mã máy đã biên dịch, stub và một số vùng code do runtime tạo.
- **Thread stack** giữ frame của method đang chạy, local variable, operand stack và dữ liệu phục vụ lời gọi native.
- **GC auxiliary memory** giữ metadata và cấu trúc hỗ trợ marking, remembered set, card table, region, relocation và worker.
- **Runtime/compiler memory** phục vụ JIT compiler, symbol, arena, interpreter, service thread và các thành phần HotSpot khác.

Các vùng này thường nằm ngoài Java heap. Một số có thể được phản ánh trong JMX non-heap pools hoặc Native Memory Tracking (NMT); một số allocation từ thư viện bên thứ ba có thể không được NMT bao phủ.

Khi process RSS tăng nhưng heap used ổn định, cần xem các vùng này trước khi kết luận heap leak. Khi heap còn nhiều chỗ nhưng process không tạo thêm thread hoặc báo Metaspace/CodeCache exhaustion, nguyên nhân có thể nằm ở giới hạn native memory hoặc giới hạn riêng của từng vùng.

## 2. Reserved, committed và resident là ba khái niệm khác nhau

### 2.1. Reserved address space

Reserved là vùng địa chỉ ảo JVM dành trước cho một mục đích. Việc reserve không đồng nghĩa toàn bộ vùng đó đã có backing pages trong RAM.

Ví dụ, JVM có thể reserve một vùng address space lớn cho heap, compressed class space hoặc code cache để runtime có không gian phát triển về sau.

### 2.2. Committed memory

Committed là phần vùng nhớ mà JVM/OS đã commit theo mô hình quản lý của runtime. Phần này có thể được sử dụng cho allocation hoặc được bảo đảm backing theo cơ chế của hệ điều hành.

Committed vẫn không đồng nghĩa toàn bộ đang resident trong RAM. Một số trang có thể chưa được chạm hoặc đã bị swap/reclaim.

### 2.3. Resident memory

Resident Set Size (RSS) là các trang hiện đang resident trong RAM theo cách OS đo. RSS có thể bao gồm shared pages và file-backed pages, tùy công cụ và hệ điều hành.

Vì vậy:

- Reserved không phải RSS.
- Committed không nhất thiết bằng RSS.
- JMX used không phải tổng native memory.
- NMT reserved/committed không được cộng thẳng với RSS vì các phạm vi có thể chồng lấp.

Một snapshot chỉ có ý nghĩa khi biết metric đang đo phạm vi nào.

## 3. Metaspace chứa gì?

### 3.1. Class metadata

Metaspace là vùng native memory của HotSpot dùng để lưu metadata của class đã được nạp, chẳng hạn cấu trúc mô tả class, method, field, constant pool metadata và dữ liệu nội bộ liên quan.

Java object instance vẫn nằm trên heap. Ví dụ một instance của Customer nằm trên heap; metadata mô tả class Customer nằm trong Metaspace.

Khi ứng dụng load nhiều class, tạo class động hoặc giữ nhiều class loader, Metaspace có thể tăng dù heap object count không tăng tương ứng.

### 3.2. Từ PermGen sang Metaspace

Trước Java 8, HotSpot dùng Permanent Generation (PermGen) cho một phần class metadata. Java 8 loại bỏ PermGen và chuyển class metadata sang native memory với tên Metaspace.

Sự thay đổi này không có nghĩa class metadata trở nên vô hạn. Metaspace vẫn bị giới hạn bởi native memory, giới hạn process/container và cấu hình như MaxMetaspaceSize.

Các bài hướng dẫn cũ dùng PermSize hoặc MaxPermSize không áp dụng cho HotSpot Java 8 trở lên. Cần kiểm tra đúng JDK và vendor trước khi dùng flag.

### 3.3. Compressed Class Space

Khi compressed class pointers được bật và runtime hỗ trợ, HotSpot có thể dành một vùng riêng gọi là Compressed Class Space để lưu một phần class metadata có thể được tham chiếu bằng compressed class pointer.

Vùng này có thể được cấu hình bằng CompressedClassSpaceSize. Nó liên quan đến cơ chế compressed class pointers và không phải là giới hạn tổng thể của mọi Metaspace allocation.

Không phải mọi JDK/vendor/kiến trúc đều có cùng layout. Hãy đọc flags thực tế và NMT output của process đang chạy.

## 4. Vòng đời Metaspace gắn với class loader

### 4.1. Class được nạp và metadata được tạo

Khi class loader định nghĩa một class, JVM tạo metadata tương ứng và gắn nó với vòng đời class loader. Class loader còn được giữ reachable thì các class do nó định nghĩa thường vẫn được giữ.

Một ứng dụng server có thể có nhiều class loader: bootstrap, platform, application, plugin, framework, module hoặc class loader do ứng dụng tự tạo.

### 4.2. Khi nào class metadata được thu hồi?

Class unloading thường xảy ra khi class loader có thể được thu hồi và JVM thực hiện một chu kỳ hỗ trợ class unloading. Điều kiện cụ thể phụ thuộc collector, JDK và trạng thái reachability.

Không thể chỉ bỏ một reference đến Class object rồi giả định metadata lập tức được giải phóng. Class loader và các object liên quan phải không còn được giữ bởi GC roots, thread context class loader, static reference, ThreadLocal, JNI handle hoặc những cấu trúc khác.

### 4.3. Class loader leak

Một class loader leak xảy ra khi class loader cũ lẽ ra phải kết thúc vòng đời nhưng vẫn được giữ reachable. Ví dụ:
- Ứng dụng được redeploy nhưng thread do ứng dụng tạo vẫn chạy và giữ context class loader cũ.
- Static registry trong thư viện dùng chung giữ object từ class loader ứng dụng.
- ThreadLocal gắn với worker sống lâu giữ object của class loader đã bị thay thế.
- Listener, callback hoặc driver registration không được unregister.
- Plugin manager giữ reference tới plugin class hoặc class loader sau khi unload.

Dấu hiệu thường gặp là số class loader hoặc loaded class tăng qua mỗi lần redeploy, Metaspace sau các chu kỳ tương đương không trở về mức ổn định và heap dump cho thấy reference chain giữ class loader cũ.

### 4.4. Nhiều class không tự động đồng nghĩa leak

Framework có thể load nhiều class lúc warmup rồi giữ ổn định. Proxy, lambda, generated accessor hoặc instrumentation cũng có thể làm class count tăng hợp lệ.

Cần quan sát xu hướng sau warmup và qua nhiều chu kỳ triển khai/tải. Chỉ kết luận leak khi class loader hoặc metadata không còn cần thiết nhưng vẫn bị giữ.

## 5. Cấu hình và giới hạn Metaspace

### 5.1. MetaspaceSize không phải hard cap

Một số flag quan trọng:

- MetaspaceSize: ngưỡng ban đầu liên quan đến việc kích hoạt metadata GC/capacity expansion policy; không phải giới hạn tối đa của Metaspace.
- MaxMetaspaceSize: giới hạn tối đa Metaspace theo runtime hỗ trợ.
- CompressedClassSpaceSize: kích thước vùng compressed class space khi cơ chế compressed class pointers được sử dụng.
- MinMetaspaceFreeRatio và MaxMetaspaceFreeRatio: các ngưỡng ảnh hưởng mục tiêu dung lượng trống sau metadata collection trong một số HotSpot version.

Ý nghĩa chi tiết và default có thể thay đổi theo JDK. Không sao chép giá trị từ một phiên bản khác mà không kiểm tra flags thực tế.

### 5.2. Vì sao tăng MaxMetaspaceSize có thể chỉ trì hoãn lỗi?

Nếu class loader leak khiến metadata tiếp tục tích lũy, tăng MaxMetaspaceSize chỉ kéo dài thời gian tới OutOfMemoryError: Metaspace. Cần tìm class loader giữ metadata và sửa lifecycle.

Nếu workload hợp lệ load nhiều class và giới hạn hiện tại quá thấp, tăng cap có thể phù hợp sau khi xác nhận process/container còn đủ native memory.

### 5.3. Dấu hiệu Metaspace exhaustion

Một lỗi thường gặp:

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

Một lỗi liên quan compressed class space có thể có thông báo riêng, tùy runtime. Khi gặp lỗi:
- Ghi lại JDK flags và NMT baseline/diff nếu đã bật.
- Xem Metaspace/Compressed Class Space pool usage.
- Kiểm tra class loaded/unloaded count và class loader statistics.
- Kiểm tra class unloading trong GC log.
- Lấy heap dump nếu cần tìm reference giữ class loader.
- Kiểm tra process RSS và container memory để xác định native headroom.

Đừng chỉ tăng cap trước khi biết metadata tăng do workload hợp lệ hay do class loader bị giữ ngoài ý muốn.

## 6. Công cụ quan sát Metaspace và class loader

### 6.1. JMX MemoryPoolMXBean

MemoryPoolMXBean có thể hiển thị pool như Metaspace và Compressed Class Space trên HotSpot. Tên pool phụ thuộc JDK và JVM vendor.

Lấy usage nhiều lần để quan sát used, committed và max. Các giá trị này giúp nhìn xu hướng nhưng không trực tiếp cho biết class loader nào giữ metadata.

### 6.2. jcmd class loader statistics

HotSpot cung cấp diagnostic command:

~~~bash
jcmd <pid> VM.classloader_stats
~~~

Output có thể giúp so sánh class loader, số class và metadata theo loader. Cú pháp và chi tiết output phụ thuộc JDK.

Kết hợp với class loading/unloading log:

~~~bash
-Xlog:class+load=info,class+unload=info
~~~

Class load log có thể rất lớn trên ứng dụng dùng nhiều framework hoặc dynamic class generation. Bật trong cửa sổ điều tra có kiểm soát, quản lý rotation và tắt khi không còn cần.

### 6.3. NMT cho nhóm Class

NMT có thể phân loại native memory của JVM, trong đó có nhóm Class và các nhóm liên quan. Bật từ lúc khởi động:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Sau khi process chạy ổn định, đặt baseline:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Sau một khoảng thời gian hoặc sau redeploy:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

NMT có overhead và không bao phủ mọi allocation của native library bên thứ ba. Nếu NMT chưa được bật từ startup, không thể khôi phục số liệu lịch sử bằng cách bật giữa chừng.

## 7. Code cache chứa gì?

### 7.1. Mã máy do JIT compiler sinh ra

JVM ban đầu có thể thông dịch bytecode. Khi method hoặc loop đủ nóng, JIT compiler như C1/C2 có thể biên dịch thành mã máy để thực thi nhanh hơn.

Code cache là vùng memory dành cho mã máy đã biên dịch và một số stub/runtime code. Nó khác Java heap: method code không phải object Java thông thường và không được thu hồi như object heap.

Code cache có thể chứa:
- Compiled method code.
- Runtime stubs và adapters.
- Một số entry hoặc trampoline phục vụ lời gọi method.
- Mã được sinh ra bởi compiler/runtime hoặc instrumentation.

Chi tiết phụ thuộc HotSpot version và cấu hình compiler.

### 7.2. Code cache thay đổi theo workload

Khi ứng dụng warmup, JIT biên dịch thêm method và code cache tăng. Khi code cache đầy, JVM có thể phải sweep hoặc loại bỏ một số compiled method không còn phù hợp; trong tình huống thiếu chỗ, compilation mới có thể bị hạn chế.

Code cache tăng trong giai đoạn warmup rồi ổn định có thể là bình thường. Tăng liên tục do sinh quá nhiều method/class động hoặc workload biến động cần được điều tra.

### 7.3. Segmented code cache

Các HotSpot version mới có thể chia code cache thành các vùng/heap riêng cho loại compiled code khác nhau, ví dụ non-profiled, profiled và non-nmethod code. Cách phân vùng phụ thuộc JDK và tiered compilation.

Vì vậy, không chỉ xem một con số tổng nếu runtime cung cấp thống kê theo từng code heap. Một phân vùng có thể cạn trước khi vùng khác còn nhiều chỗ.

## 8. Cấu hình và dấu hiệu code cache đầy

### 8.1. Các flag liên quan

Một số flag HotSpot thường gặp:
- ReservedCodeCacheSize: dung lượng tối đa được reserve cho code cache.
- InitialCodeCacheSize: dung lượng ban đầu.
- Một số flag liên quan segmented code cache hoặc compiler có thể tồn tại tùy JDK.

Không tăng ReservedCodeCacheSize chỉ vì thấy code cache used cao trong warmup. Trước tiên xác định code cache có chạm giới hạn, compiler có bị disable hay không và memory budget process còn đủ không.

### 8.2. Dấu hiệu code cache pressure

Có thể thấy cảnh báo dạng:

~~~text
CodeCache is full. Compiler has been disabled.
~~~

Tùy JDK, JVM có thể ngừng hoặc hạn chế JIT compilation khi không còn vùng phù hợp. Ứng dụng vẫn có thể tiếp tục chạy bằng interpreted code hoặc compiled code còn lại, nhưng throughput/CPU có thể xấu đi.

Cần kiểm tra:
- Code cache used/free và phân vùng nếu có.
- Compilation activity trước/sau thời điểm cảnh báo.
- Số lượng class/method được sinh động.
- Instrumentation/agent có tạo nhiều code không.
- JDK version và compiler flags.

### 8.3. Quan sát code cache

HotSpot có thể cung cấp:

~~~bash
jcmd <pid> Compiler.codecache
~~~

JMX MemoryPoolMXBean cũng có thể hiển thị Code Cache hoặc các pool như CodeHeap tùy JDK.

Có thể kiểm tra command khả dụng trước khi chạy:

~~~bash
jcmd <pid> help
~~~

Không giả định tên pool hoặc command giống nhau trên mọi vendor/JDK.

## 9. Stack của platform thread

### 9.1. Stack frame giữ gì?

Mỗi platform thread có execution stack riêng. Khi gọi method, JVM tạo frame chứa dữ liệu phục vụ method invocation, chẳng hạn local variables, operand stack, constant pool reference cần thiết và return state.

Khi method kết thúc, frame được pop. Stack tăng/giảm theo độ sâu call chain và cách runtime triển khai.

Stack không phải Java heap. Tăng số platform thread có thể tăng native memory ngay cả khi mỗi thread không giữ nhiều object trên heap.

### 9.2. Xss và kích thước stack

Flag -Xss đặt kích thước stack cho thread theo runtime. Giá trị mặc định phụ thuộc OS, kiến trúc, JDK và launcher.

Stack thường có vùng address space được reserve và các trang được commit/chạm theo cách OS/JVM quản lý. Vì vậy, thread count nhân với Xss chỉ là một ước lượng ngân sách thô, không phải RSS chính xác.

Giảm Xss có thể giảm ngân sách stack cho nhiều platform thread, nhưng tăng nguy cơ StackOverflowError nếu call depth hoặc native frame lớn. Chỉ điều chỉnh sau khi đo thread count, stack usage và kiểm thử đường gọi sâu.

### 9.3. StackOverflowError và native thread exhaustion khác nhau

StackOverflowError thường xảy ra khi một thread dùng hết stack do đệ quy sâu hoặc call chain quá lớn. Đây là lỗi trong stack của thread cụ thể.

Ngược lại, lỗi tạo thread native có thể xuất hiện khi process/OS/container không còn đủ tài nguyên để tạo thêm platform thread. Một thông báo thường gặp là:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Nguyên nhân có thể là quá nhiều thread, giới hạn PID/process, memory pressure, stack reservation/commit hoặc giới hạn OS. Tăng heap không giải quyết trực tiếp vấn đề này.

## 10. Virtual thread và stack memory

### 10.1. Virtual thread không dùng một native stack cố định cho mỗi thread

Virtual thread được JVM scheduler quản lý và có thể được mount lên carrier platform thread khi chạy, rồi unmount khi bị suspend ở các điểm hỗ trợ.

Stack của virtual thread được biểu diễn bằng các stack chunk được quản lý trong Java heap, thay vì cấp một native stack cố định như platform thread. Vì vậy, tạo hàng trăm nghìn virtual thread không đồng nghĩa tạo số lượng native thread tương ứng.

### 10.2. Carrier thread vẫn dùng platform stack

Virtual thread thực thi trên carrier platform thread. Số carrier thread và các platform thread khác vẫn tiêu thụ native stack và tài nguyên OS.

Khi phân tích:
- Đếm virtual thread ở tầng Java.
- Đếm platform/native thread ở OS.
- Quan sát scheduler/carrier pool.
- Phân biệt stack chunk trên heap với native stack của carrier.

### 10.3. Giới hạn và khác biệt phiên bản

Virtual thread có thể bị giới hạn bởi tài nguyên khác như heap cho stack chunk, scheduler, file descriptor, socket, database connection và concurrency limit. Một số tương tác native hoặc synchronization có thể ảnh hưởng khả năng unmount tùy JDK version.

Không dùng mô hình “mỗi virtual thread tiêu thụ X KiB native stack” để tính ngân sách. Đo trên JDK mục tiêu và workload thực tế.

## 11. Bộ nhớ phục vụ garbage collector

### 11.1. GC cần metadata ngoài object heap

Collector phải lưu trạng thái và cấu trúc để biết object nào sống, vùng nào cần quét, reference nào đi qua ranh giới region/generation và object nào cần di chuyển.

Tùy collector, các cấu trúc có thể gồm:
- Mark bitmap hoặc mark metadata.
- Card table và remembered set.
- Region/page metadata.
- Work queue và marking stack.
- Evacuation/relocation metadata.
- Forwarding information hoặc relocation table.
- Per-thread GC buffers và task queues.
- Metadata phục vụ barrier và concurrent phase.

Một số cấu trúc nằm trong native memory, một số có thể nằm ở vùng heap hoặc được quản lý theo cách riêng của collector. Không có một tỷ lệ overhead cố định áp dụng cho mọi GC.

### 11.2. G1 và remembered set

G1 chia heap thành region. Remembered set giúp xác định reference từ region khác đi vào region đang được thu gom, giảm việc phải quét toàn bộ heap trong một số pha.

Remembered set và card refinement có thể dùng thêm memory và CPU. Workload có nhiều ghi reference giữa các region có thể làm remembered-set work tăng.

Nếu NMT nhóm GC tăng, cần đối chiếu GC log, region count, remembered-set/card processing và workload reference mutation. Không kết luận chỉ từ một snapshot NMT.

### 11.3. Parallel và Serial collector

Serial và Parallel GC có cấu trúc metadata và worker khác nhau. Parallel GC có thể sử dụng nhiều GC worker và task queue; mỗi worker cũng có thread stack và runtime structures.

Số worker tăng có thể tăng native thread/resource footprint và memory cho queue/buffer. Tuy nhiên, chi phí thực tế phụ thuộc heap, JDK và cấu hình.

### 11.4. ZGC và Shenandoah

Các collector concurrent/low-pause như ZGC và Shenandoah dùng barrier và metadata riêng để theo dõi trạng thái object, marking và relocation trong khi application thread vẫn hoạt động.

Cấu trúc nội bộ và cách quản lý address space thay đổi đáng kể giữa JDK versions. Cần dùng NMT, GC log, JFR và tài liệu đúng phiên bản thay vì suy luận từ tên category.

### 11.5. GC worker cũng dùng stack

GC worker là thread của JVM. Khi số worker tăng, process có thể dùng thêm native thread stack và thread-local/runtime metadata. Vì thế, cấu hình GC worker vừa ảnh hưởng CPU vừa ảnh hưởng native memory.

## 12. Các vùng native/runtime khác cần nhận diện

Ngoài bốn nhóm chính, process có thể dùng memory cho:
- C1/C2 compiler và compiler arena.
- Symbol table, string table và runtime metadata.
- JVMTI agent, Java agent và instrumentation.
- JNI/native library allocation.
- Direct buffer và mapped buffer.
- Native thread, synchronization structure và service thread.
- NMT bookkeeping nếu NMT được bật.
- Shared library, mapped file và OS runtime.

Một số vùng này được NMT phân loại, một số không. Heap dump không liệt kê trực tiếp mọi native allocation. Nên xem đây là một bản đồ các nguồn có thể góp phần vào process footprint.

## 13. Đối chiếu JMX, NMT và OS metrics

### 13.1. JMX memory pools

MemoryPoolMXBean có thể cung cấp usage của:
- Metaspace.
- Compressed Class Space.
- Code Cache hoặc CodeHeap.
- Các pool heap của collector.

Tên pool phụ thuộc JDK và collector. MemoryMXBean non-heap usage không đại diện toàn bộ native memory.

### 13.2. NMT summary và diff

Bật NMT từ startup:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Lấy snapshot:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT có thể phân loại nhóm Class, Code, Thread, GC, Compiler, Internal và một số nhóm khác. Reserved và committed là hai cột khác nhau.

NMT có overhead và không bao phủ mọi allocation của native library bên thứ ba. Dùng nó để xem xu hướng nhóm JVM, không xem là phép đo RSS tổng thể.

### 13.3. OS process metrics

Linux:

~~~bash
ps -p <pid> -o pid,rss,vsz,nlwp,%cpu,%mem,args
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

Container cgroup v2:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Đường dẫn thực tế có thể nằm trong subdirectory của cgroup mount. Cgroup memory có thể bao gồm file cache, kernel memory và process khác trong cùng group.

### 13.4. Tương quan theo timestamp

Lấy các snapshot theo cùng chu kỳ và ghi timestamp:
- Metaspace/Compressed Class Space.
- Code cache used/free.
- Platform thread count.
- GC NMT category.
- Process RSS/PSS/VSZ.
- Cgroup memory và PID usage.
- Class load/unload và compilation activity.

Một metric tăng riêng lẻ chưa xác định nguồn. Hãy xem metric nào tăng trước, có tương quan với workload/deploy hay không và có ổn định sau warmup hay không.

## 14. Chẩn đoán theo dấu hiệu lỗi

| Triệu chứng | Vùng nghi ngờ | Bằng chứng tiếp theo |
|---|---|---|
| OutOfMemoryError: Metaspace | Class metadata/class loader lifecycle | Metaspace pool, class loader stats, class unload log, heap dump |
| OutOfMemoryError: Compressed class space | Compressed class space | Flags, pool usage, class loading/unloading |
| CodeCache is full | JIT code cache | Compiler.codecache, JMX CodeHeap, compilation activity |
| OutOfMemoryError: unable to create native thread | Native thread/stack/OS limits | Thread dump, OS thread count, pids.current/max, RSS, limits |
| StackOverflowError | Stack của thread cụ thể | Stack trace, recursion/call depth, Xss |
| RSS tăng nhưng heap ổn định | Metaspace/code/thread/GC/JNI/native | NMT diff, JMX pools, OS mappings, buffer metrics |
| NMT GC category tăng | GC metadata/worker structures | GC log, collector activity, worker count, heap/region behavior |
| Class count tăng sau redeploy | Class loader retention hoặc dynamic generation | VM.classloader_stats, class unload log, heap dump |

Một lỗi có thể có nhiều nguyên nhân đồng thời. Đọc thông báo lỗi cùng timestamp, flags và process limits trước khi đổi cấu hình.

## 15. Ví dụ điều tra Metaspace tăng sau redeploy

Giả sử một ứng dụng server redeploy nhiều lần. Heap used sau GC tương đối ổn định nhưng Metaspace committed tăng sau mỗi lần deploy.

Quy trình:

1. Ghi JDK version, collector, Metaspace flags và thời điểm deploy.
2. Lấy JMX Metaspace/Compressed Class Space usage.
3. Lấy NMT baseline/diff nếu đã bật từ startup.
4. Chạy VM.classloader_stats trước và sau redeploy.
5. Bật class unload log trong một cửa sổ kiểm tra.
6. Nếu loader cũ vẫn tồn tại, lấy heap dump để tìm GC root giữ loader.
7. Kiểm tra thread context class loader, ThreadLocal, static registry, listener và executor.
8. Sửa lifecycle: dừng thread, remove listener, clear registry và đóng resource thuộc ứng dụng cũ.
9. Chạy lại nhiều chu kỳ redeploy và xác nhận class loader/Metaspace ổn định.

Tăng MaxMetaspaceSize chỉ làm thời gian tới OOME dài hơn nếu class loader cũ vẫn bị giữ. Phải sửa reference/lifecycle mới xử lý được nguyên nhân.

## 16. Ví dụ điều tra code cache và native thread

### 16.1. Code cache saturation

Một service có nhiều generated method hoặc instrumentation. Sau warmup, log xuất hiện CodeCache is full và compilation bị hạn chế.

Kiểm tra:
- Compiler.codecache và CodeHeap usage.
- Số class/method được sinh động.
- Agent/instrumentation và framework proxy generation.
- JDK version, tiered compilation và ReservedCodeCacheSize.
- Throughput, CPU và compilation activity trước/sau cảnh báo.

Chỉ tăng ReservedCodeCacheSize nếu đã xác nhận code cache là giới hạn, process còn native memory budget và thử nghiệm cho thấy compilation được phục hồi mà không gây áp lực memory khác.

### 16.2. Native thread exhaustion

Một service tạo executor mới cho từng request và không shutdown. Heap có thể không tăng nhiều, nhưng platform thread count và RSS tăng.

Kiểm tra:
- Thread dump và OS thread count.
- ThreadMXBean count và peak.
- pids.current/pids.max hoặc OS process/thread limits.
- Stack size và native memory.
- Executor lifecycle và thread creation path.

Sửa bằng cách tái sử dụng bounded executor, đặt concurrency limit và shutdown đúng lifecycle. Giảm Xss chỉ là biện pháp sizing sau khi đã kiểm tra stack usage; nó không sửa thread leak.

## 17. Quy trình điều tra tổng hợp

1. **Xác nhận process:** ghi PID, JDK vendor/version, command line và flags.
2. **Lập baseline:** lấy JMX pools, NMT summary, RSS/VSZ, thread count và cgroup metrics.
3. **Xác định vùng tăng:** Metaspace, Code Cache, Thread, GC hay nhóm native khác.
4. **Tìm nguyên nhân lifecycle:** class loader, JIT/code generation, thread/executor hoặc collector activity.
5. **Đối chiếu timeline:** deploy, warmup, traffic, GC cycle, compilation và thread creation.
6. **Thu thập bằng chứng sâu hơn:** classloader stats, JFR, class load/unload log, thread dump hoặc heap dump khi cần.
7. **Kiểm tra giới hạn:** MaxMetaspaceSize, CompressedClassSpaceSize, ReservedCodeCacheSize, Xss, OS PID limits và container memory.
8. **Thử thay đổi có kiểm soát:** thay một cấu hình hoặc sửa một lifecycle issue, giữ workload tương đương.
9. **Đo lại:** JMX, NMT, RSS, cgroup, error rate, throughput và latency.
10. **Xác nhận ổn định:** chạy qua warmup, tải cao và nhiều chu kỳ deploy/request phù hợp.

## 18. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| Heap còn trống nghĩa là process còn đủ memory | Native memory, thread stack và giới hạn OS/container vẫn có thể cạn |
| MetaspaceSize là giới hạn tối đa | MaxMetaspaceSize mới là hard cap theo runtime |
| Class metadata được giải phóng ngay khi bỏ Class reference | Class loader phải đủ điều kiện unload và GC phải thực hiện class unloading |
| Tăng MaxMetaspaceSize sửa class loader leak | Nó chỉ trì hoãn exhaustion nếu metadata tiếp tục bị giữ |
| Code cache là Java heap | Code cache là vùng dành cho compiled code/runtime code |
| Code cache tăng trong warmup luôn là leak | JIT compilation thường làm code cache tăng rồi ổn định |
| Mỗi thread chỉ tốn Xss bytes RSS | Stack reservation/commit và native structures phụ thuộc OS/JVM |
| Virtual thread có một native stack riêng như platform thread | Stack chunk của virtual thread được quản lý trong heap; carrier vẫn là platform thread |
| StackOverflowError và unable to create native thread là cùng lỗi | Một lỗi do stack của thread; lỗi kia do không tạo thêm native thread/tài nguyên |
| GC memory overhead có tỷ lệ cố định | Cấu trúc phụ thuộc collector, heap, workload và JDK |
| NMT bằng tổng RSS | NMT chỉ theo dõi các nhóm JVM mà nó instrument; phạm vi khác OS |
| Reserved memory đã chiếm RAM | Reserved address space không đồng nghĩa resident pages |

## 19. Ghi nhớ

Metaspace giữ class metadata và gắn chặt với vòng đời class loader; code cache giữ mã máy do JIT tạo; platform thread dùng native stack; virtual thread dùng stack chunk được quản lý trong heap và chạy trên carrier platform thread; GC cần metadata và cấu trúc phụ trợ tùy collector.

Khi process tăng memory ngoài heap, hãy phân biệt reserved, committed và resident. Dùng JMX để quan sát pool, NMT để theo dõi một số nhóm native của HotSpot, jcmd để xem class loader/code cache/thread và OS/cgroup metrics để xác định footprint thực tế. Các số liệu này bổ sung cho nhau, không thể cộng trực tiếp thành một tổng duy nhất.

Chỉ điều chỉnh MaxMetaspaceSize, CompressedClassSpaceSize, ReservedCodeCacheSize hoặc Xss sau khi đã xác định vùng bị giới hạn và kiểm tra native/container headroom. Nếu nguyên nhân là class loader leak, code generation không kiểm soát hoặc thread lifecycle sai, cần sửa vòng đời tài nguyên thay vì chỉ tăng giới hạn. Đo lại trên cùng workload và theo dõi qua nhiều chu kỳ để xác nhận vấn đề đã được giải quyết.
