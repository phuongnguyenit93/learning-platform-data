# Heap leak, native memory và RSS theo thời gian

Một ứng dụng Java có thể không tăng nhiều heap sau mỗi lần garbage collection (GC), nhưng bộ nhớ resident của process vẫn tăng đều và cuối cùng bị container OOM kill. Trường hợp khác, heap used tăng dần qua từng chu kỳ tải, GC chạy thường xuyên hơn nhưng không thu hồi được phần lớn object. Hai biểu hiện này đều được gọi chung là “memory leak” trong báo cáo vận hành, nhưng nguyên nhân và cách điều tra khác nhau.

Để kiểm thử độ tin cậy, cần theo dõi ít nhất ba góc nhìn:

- **Java heap:** vùng bộ nhớ JVM quản lý cho object Java.
- **Native memory:** bộ nhớ ngoài Java heap, do JVM, thư viện native, JNI, allocator hoặc hệ điều hành cấp phát.
- **RSS (Resident Set Size):** lượng trang bộ nhớ của process hiện đang resident trong RAM theo cách đo của hệ điều hành.

Heap, native memory và RSS có quan hệ nhưng không đồng nhất. Tham số -Xmx giới hạn maximum Java heap, không phải giới hạn tổng bộ nhớ process. Một JVM có heap dưới giới hạn vẫn có thể vượt container memory limit do metaspace, thread stacks, direct buffers, code cache, native library hoặc các allocation khác.

Bài học này thuộc chương **JVM và ứng dụng Java** của module **kiểm thử độ tin cậy**, tập trung vào **Heap leak, native memory và RSS theo thời gian**. Mục tiêu là thiết kế phép đo dài hạn, phân biệt tăng trưởng bình thường với leak, xác định nguồn memory growth và chứng minh ứng dụng phục hồi sau tải hoặc restart. Kết quả cần liên hệ với memory SLI/SLO, giới hạn container, thời gian ổn định và bằng chứng tránh OOM trong soak test.

## 1. Phân biệt heap, native memory, virtual memory và RSS

### 1.1. Java heap

Java heap là vùng JVM dùng để cấp phát phần lớn object Java. Các vùng và cách quản lý phụ thuộc garbage collector:
- Eden và survivor spaces ở các collector generational.
- Old generation hoặc vùng tương đương chứa object sống lâu.
- Region-based heap ở G1.
- Heap regions và allocation spaces theo collector được chọn.

Các metric thường gặp:
- **Heap used:** lượng heap đang được sử dụng tại thời điểm đo.
- **Heap committed:** lượng heap JVM đã commit và sẵn sàng sử dụng.
- **Heap max:** giới hạn heap tối đa theo cấu hình/runtime.
- **Post-GC used:** lượng heap còn được giữ sau khi GC hoàn tất.

Heap used có thể tăng trong một chu kỳ allocation rồi giảm sau GC. Một xu hướng leak đáng chú ý là post-GC used tăng qua nhiều chu kỳ tải tương đương mà không đạt plateau.

### 1.2. Native memory

Native memory là bộ nhớ không nằm trong Java heap. Các nguồn phổ biến:
- Metaspace lưu metadata của class.
- Compressed class space.
- JIT code cache.
- Thread stacks.
- Direct byte buffers và mapped buffers.
- JNI và thư viện native.
- GC structures, compiler, symbol tables và JVM internal structures.
- Native allocator arenas, fragmentation và memory retained by allocator.

Native memory có thể tăng dù heap used ổn định. Ví dụ, mỗi lần tạo thread mới có thể cấp phát stack native; mỗi lần tạo direct buffer có thể cấp phát vùng off-heap; classloader không được giải phóng có thể giữ metadata trong metaspace.

### 1.3. Virtual memory và RSS

- **Virtual size / virtual address space:** không gian địa chỉ process đã ánh xạ hoặc dành trước. Nó có thể lớn hơn đáng kể lượng RAM thực sự đang resident.
- **RSS:** các trang hiện đang resident trong RAM và được tính cho process theo quy tắc của OS.
- **PSS:** phân bổ trang dùng chung theo tỷ lệ giữa các process, hữu ích khi muốn tránh tính toàn bộ shared pages cho từng process.
- **Private bytes / private dirty:** vùng private của process, tùy công cụ và OS.

RSS không phải phép cộng đơn giản của heap used và các metric native. Heap committed có thể chứa các trang chưa resident; shared library có thể được tính vào RSS; allocator có thể giữ trang đã giải phóng để tái sử dụng; memory mapping và file-backed pages có thể xuất hiện theo cách riêng.

### 1.4. Bảng phân biệt

| Góc nhìn | Đo điều gì? | Leak thường biểu hiện |
|---|---|---|
| Heap used | Object đang chiếm heap | Post-GC baseline tăng |
| Heap committed | Heap JVM đã commit | Tăng rồi plateau hoặc tiếp tục tăng |
| Metaspace | Class metadata | Tăng cùng số class/classloader |
| Direct buffer | Buffer off-heap | Direct memory used tăng |
| Thread count/stack | Số thread và stack native | Thread count tăng hoặc không giảm |
| NMT | Các nhóm native allocation JVM theo dõi | Một category tăng qua baseline diff |
| RSS | Trang resident của process | Working set tăng theo thời gian |
| Container memory | Bộ nhớ bị tính vào cgroup/container | Tiệm cận limit dù heap còn headroom |

Không kết luận nguồn leak từ một metric duy nhất. Cần đối chiếu heap, native, process và container theo cùng timeline.

## 2. Memory growth bình thường và leak

Không phải mọi đường biểu diễn đi lên đều là leak.

### 2.1. Warm-up và cache growth

Sau startup, ứng dụng có thể:
- Load class và tạo metadata.
- JIT compile các method thường dùng.
- Khởi tạo connection pool.
- Điền cache.
- Tạo thread worker.
- Cấp phát buffer để tái sử dụng.
- Tăng heap committed khi tải tăng.

Nếu workload và cache có giới hạn, bộ nhớ thường tiến đến một plateau. Một cache không giới hạn hoặc key cardinality tăng liên tục có thể biến warm-up thành leak logic.

### 2.2. Allocation churn

Allocation rate cao có thể làm GC chạy nhiều nhưng không nhất thiết tạo leak. Nếu object ngắn hạn được thu hồi và post-GC used trở về gần baseline, vấn đề có thể là allocation pressure hoặc throughput chứ không phải retained-memory leak.

Theo dõi:
- Allocation bytes/sec.
- Object allocation rate theo class.
- GC frequency và pause.
- Post-GC heap used.
- Application throughput và latency.

### 2.3. Leak theo thời gian

Một leak thường có một hoặc nhiều dấu hiệu:
- Post-GC heap baseline tăng liên tục.
- Số object sống tăng theo số request hoặc số chu kỳ.
- Một collection/static map giữ object không còn cần thiết.
- Classloader hoặc class count tăng không giới hạn.
- Direct buffer used tăng và không giảm.
- Thread count tăng qua mỗi lần xử lý.
- Native category hoặc RSS tăng đều dù workload lặp lại.
- Sau khi ngừng tải, memory không quay về vùng ổn định.

### 2.4. Plateau và slope

Một bài soak test nên phân biệt:
- **Warm-up phase:** tăng trưởng ban đầu được dự đoán.
- **Steady-state phase:** workload ổn định, bộ nhớ dao động quanh vùng giới hạn.
- **Leak phase:** baseline tăng có xu hướng theo thời gian hoặc theo số operation.
- **Recovery phase:** sau khi dừng tải hoặc gỡ fault, memory có giảm hoặc đạt plateau mới không?

Một plateau cao hơn baseline ban đầu chưa chắc là leak; có thể cache đã được điền. Một plateau tiếp tục dịch lên sau mỗi vòng workload giống nhau là tín hiệu cần điều tra.

## 3. Đọc các metric heap đúng cách

### 3.1. Used, committed và max

Ví dụ một JVM có:
- Heap max: 4 GiB.
- Heap committed: 3 GiB.
- Heap used trước GC: 2,7 GiB.
- Heap used sau GC: 1,4 GiB.

Khoảng chênh giữa pre-GC và post-GC phản ánh object có thể thu hồi trong lần GC đó, nhưng không cho biết object nào bị giữ. Heap committed không phải số byte object đang sống; JVM có thể giữ heap đã commit để tái sử dụng.

Không dùng heap committed như leak proof nếu chỉ thấy nó tăng trong warm-up. Hãy theo dõi post-GC used và class/object retention.

### 3.2. Post-GC baseline

Đo sau các chu kỳ GC tương đương giúp giảm nhiễu do object tạm thời. Tuy nhiên:
- Không ép full GC liên tục trong production chỉ để tạo đường baseline.
- Full GC có thể làm thay đổi hành vi và pause.
- Một số object vẫn còn reachable do cache hoặc in-flight work hợp lệ.
- Concurrent collector có thể có thời điểm metric chưa phản ánh trạng thái cuối.
- So sánh cần cùng workload, thời điểm và trạng thái ứng dụng.

Trong test có kiểm soát, có thể tạo snapshot sau một điểm quiescence và một chu kỳ GC đã hoàn tất. Ghi rõ cách tạo snapshot để so sánh được giữa các run.

### 3.3. Heap occupancy và GC

Theo dõi:
- Allocation rate.
- Live data size sau GC.
- Old-generation occupancy.
- GC pause p95/p99.
- GC frequency.
- Promotion rate.
- Humongous allocation nếu dùng G1.
- Evacuation failure hoặc allocation failure.
- Time spent in GC.

Một ứng dụng có thể không leak nhưng allocation churn khiến CPU tiêu tốn nhiều cho GC. Ngược lại, leak có thể tăng chậm và chưa gây GC pressure rõ trong một test ngắn.

## 4. Các dạng heap leak thường gặp

### 4.1. Collection không giới hạn

Ví dụ:
- Static Map giữ mọi request ID.
- List lưu lịch sử mà không có retention.
- Cache không có size/TTL limit.
- Registry giữ listener đã deregister.
- Retry queue trong memory không có cap.

Object vẫn reachable nên GC không thể thu hồi.

### 4.2. Listener, callback và subscription

Một component đăng ký listener vào singleton/event bus rồi bị dispose nhưng không unregister. Listener giữ reference đến object graph lớn, khiến toàn bộ session/request state còn sống.

Kiểm tra:
- Register/unregister pair.
- Listener count qua lifecycle.
- Reference chain từ static root.
- Subscription cancellation khi timeout/cancel.

### 4.3. ThreadLocal và thread pool

Thread pool tái sử dụng thread. Nếu ThreadLocal giữ request context, security context hoặc buffer và không gọi remove(), dữ liệu có thể sống lâu hơn request.

Kiểm tra:
- ThreadLocal values.
- Thread pool lifecycle.
- Context cleanup trong finally.
- Worker thread reuse qua nhiều request.
- Classloader references từ thread.

### 4.4. Classloader leak

Ứng dụng server, plugin hoặc hot-reload có thể tạo classloader mới nhưng classloader cũ vẫn được giữ bởi:
- Static reference.
- Thread context classloader.
- ThreadLocal.
- Timer/task.
- Logging framework registry.
- JDBC driver hoặc MBean registration.
- Native callback.

Dấu hiệu:
- Loaded class count tăng sau mỗi redeploy.
- Metaspace tăng.
- Classloader không được collect.
- Heap dump có đường reference đến classloader cũ.

### 4.5. Object cache và session

Cache/session có thể hợp lệ nhưng thiếu eviction, TTL hoặc giới hạn cardinality. Cần phân biệt:
- Cache hit/miss.
- Entry count.
- Weight/size.
- Expiry.
- Eviction count.
- Key cardinality theo tenant.
- Object retention size.

Cache tăng theo traffic không đồng nghĩa leak nếu có giới hạn và eviction hoạt động.

## 5. Native memory: các nguồn cần điều tra

### 5.1. Metaspace và class metadata

Metaspace lưu metadata cho class. Tăng trưởng có thể đến từ:
- Dynamic class generation.
- Proxy/lambda generation trong một số pattern.
- Classloader tạo mới liên tục.
- Hot reload/deployment không giải phóng loader cũ.
- Framework scan/generate class theo request hoặc tenant.

Metric:
- Metaspace used/committed.
- Compressed class space.
- Loaded/unloaded class count.
- Classloader count nếu có instrument.
- NMT category Class và Class space.

Một lần tăng class count trong warm-up có thể bình thường. Tăng theo mỗi tenant/request/redeploy mà không unload là tín hiệu cần kiểm tra.

### 5.2. Direct ByteBuffer và mapped buffer

ByteBuffer.allocateDirect() cấp phát bộ nhớ ngoài heap. Buffer object trên heap chỉ giữ reference/metadata; vùng dữ liệu lớn nằm off-heap.

Dấu hiệu:
- Heap used tương đối ổn định.
- Direct buffer pool used tăng.
- RSS tăng.
- Buffer không được giải phóng do reference còn sống hoặc cleanup bị trì hoãn.
- Application giữ buffer trong pool không có giới hạn.

Theo dõi BufferPoolMXBean cho các pool như direct và mapped:
- Count.
- Memory used.
- Total capacity.

Direct memory limit có thể được điều khiển bởi cấu hình JVM như MaxDirectMemorySize tùy runtime. Không giả định limit này bao phủ mọi native allocation.

### 5.3. Thread stacks

Mỗi platform thread thường có stack native được reserve/commit theo runtime và OS. Thread count tăng có thể làm native memory và RSS tăng.

Theo dõi:
- Live thread count.
- Peak thread count.
- Thread creation rate.
- Thread stack configuration (Xss).
- Thread dump và thread owner.
- Executor queue/worker lifecycle.

Một pool tạo worker theo tải nhưng không có giới hạn có thể làm thread count và stack memory tăng. Virtual threads có mô hình stack khác platform threads; không áp dụng phép nhân stack size của platform thread cho virtual thread một cách máy móc.

### 5.4. JNI và native libraries

JNI hoặc thư viện native có thể cấp phát qua malloc, mmap hoặc allocator riêng. Lỗi thường gặp:
- Cấp phát nhưng không free.
- Free ở nhánh code không được chạy.
- Ownership transfer không rõ.
- Native handle bị mất.
- Callback giữ native resource.
- Buffer native được cache không giới hạn.
- Library có allocator arena giữ trang để tái sử dụng.

NMT không nhất thiết ghi nhận mọi allocation từ thư viện bên thứ ba hoặc mọi vùng do OS cấp. Nếu RSS tăng mà NMT không giải thích được, cần dùng profiler native/OS phù hợp và kiểm tra thư viện JNI.

### 5.5. JIT code cache và JVM internal structures

JIT compiler tạo machine code trong code cache. JVM cũng cần native structures cho GC, compiler, symbols, monitoring và runtime. Chúng có thể tăng khi warm-up hoặc khi workload tạo nhiều code/metadata.

Theo dõi:
- Code cache used/free.
- Compilation count.
- NMT Code, Compiler, GC, Internal, Class.
- JVM version và collector configuration.

Không quy mọi native growth cho leak ứng dụng. So sánh theo phase và baseline sau warm-up.

### 5.6. Allocator fragmentation và retained pages

Một native allocation được free không đồng nghĩa RSS giảm ngay. Allocator có thể giữ memory arena để tái sử dụng; trang có thể vẫn resident hoặc bị phân mảnh khiến không trả lại OS.

Phân biệt:
- Live native allocation vẫn tăng: nghi leak.
- Allocation đã free nhưng allocator giữ lại: retained/fragmented memory.
- RSS giảm chậm hoặc không giảm nhưng workload tiếp theo tái sử dụng vùng đó: có thể là allocator behavior.
- RSS tiếp tục tăng qua các vòng workload giống nhau: cần điều tra sâu hơn.

Cần so sánh live allocation profiler, allocator stats, NMT và RSS thay vì kết luận chỉ từ RSS.

## 6. RSS và container memory theo thời gian

### 6.1. RSS là tín hiệu tổng hợp

RSS có thể tăng do:
- Heap pages được chạm lần đầu.
- Direct buffers.
- Thread stacks.
- Metaspace/code cache.
- JNI/native library allocations.
- Shared library mappings.
- File-backed mappings.
- Allocator giữ pages resident.

RSS tăng trong warm-up có thể bình thường. Điều cần quan sát là slope sau warm-up, mức plateau, headroom so với limit và phản ứng khi tải giảm.

### 6.2. Container memory limit

Trong container, process có thể bị OOM kill khi memory cgroup chạm limit dù Java heap chưa đạt Xmx. Ngoài JVM, container còn có thể chứa sidecar, agent hoặc process phụ.

Theo dõi:
- Container memory current/working set theo nền tảng.
- Memory limit.
- Memory events/OOM kill count.
- Process RSS và PSS.
- Heap used/committed/max.
- Native categories.
- Sidecar/agent memory.
- File cache và memory accounting của cgroup.

Với cgroup v2, các file như memory.current, memory.max, memory.events và memory.stat có thể cung cấp thông tin. Tên và semantics cần kiểm tra theo runtime/container platform.

### 6.3. Headroom

Không cấu hình Xmx bằng toàn bộ container limit. Cần chừa chỗ cho:
- Metaspace và class space.
- Thread stacks.
- Direct/mapped buffers.
- Code cache.
- GC/JIT/JVM native structures.
- JNI/native libraries.
- Agent/profiler/sidecar nếu nằm cùng container.
- Memory accounting và burst headroom.

Một ngân sách minh họa:

| Thành phần | Ngân sách ví dụ |
|---|---:|
| Java heap max | 4 GiB |
| Metaspace/class metadata | 0,5 GiB |
| Direct/mapped buffers | 0,75 GiB |
| Thread stacks | 0,5 GiB |
| Code cache và JVM native | 0,5 GiB |
| JNI/native libraries/allocator | 0,75 GiB |
| Headroom | 1 GiB |
| Tổng container budget | 8 GiB |

Đây chỉ là ví dụ lập kế hoạch, không phải công thức cộng RSS chính xác. Các nhóm có thể chồng lấn hoặc được accounting khác nhau. Cần đo trên runtime thực tế và giữ headroom theo peak, không chỉ average.

## 7. Công cụ đo heap và native memory

### 7.1. JVM metrics qua JMX/MXBeans

Có thể thu thập:
- MemoryMXBean: heap/non-heap usage.
- MemoryPoolMXBean: từng memory pool.
- BufferPoolMXBean: direct/mapped buffers.
- ThreadMXBean: live/peak thread count.
- ClassLoadingMXBean: loaded/unloaded class count.
- Garbage Collector MXBeans: collection count/time.

Ưu điểm:
- Dễ scrape định kỳ.
- Phù hợp dashboard và soak trend.
- Có thể gắn với application metrics.

Giới hạn:
- Không cho biết đầy đủ object retention path.
- Non-heap không đồng nghĩa toàn bộ native memory.
- Một số pool và metric khác nhau theo JVM/collector.

### 7.2. jcmd

Một số lệnh hữu ích:
- jcmd <pid> GC.heap_info: thông tin heap.
- jcmd <pid> GC.class_histogram: histogram class/object.
- jcmd <pid> GC.heap_dump <file>: heap dump để phân tích.
- jcmd <pid> VM.native_memory summary: NMT summary nếu đã bật.
- jcmd <pid> VM.native_memory detail: chi tiết NMT nếu đã bật ở mức phù hợp.
- jcmd <pid> VM.native_memory baseline: tạo baseline.
- jcmd <pid> VM.native_memory summary.diff: so sánh với baseline.
- jcmd <pid> Thread.print: thread dump.
- jcmd <pid> JFR.start ...: bắt đầu Java Flight Recorder theo cấu hình hỗ trợ.

Các diagnostic command có thể gây pause, tạo file lớn hoặc thêm overhead. Chạy trong môi trường test và đánh giá tác động trước khi dùng trên hệ thống nhạy cảm.

### 7.3. Native Memory Tracking (NMT)

NMT cần được bật khi JVM khởi động, ví dụ:
- -XX:NativeMemoryTracking=summary
- -XX:NativeMemoryTracking=detail

Sau khi bật, có thể tạo baseline rồi lấy summary.diff để xem category nào tăng. detail cung cấp nhiều thông tin hơn nhưng có overhead cao hơn summary.

NMT theo dõi các nhóm native allocation mà HotSpot/JVM biết đến. Nó không phải bộ đếm toàn diện cho mọi allocation của mọi native library hoặc toàn bộ memory accounting của OS. Nếu RSS tăng mà NMT không tăng tương ứng, tiếp tục kiểm tra direct buffers, JNI, allocator, mappings và container metrics.

### 7.4. Heap dump và dominator tree

Heap dump giúp tìm object đang giữ memory:
- Histogram cho biết class nào có nhiều instance/bytes.
- Dominator tree cho biết object nào giữ phần lớn retained heap.
- GC roots và reference paths cho biết vì sao object còn reachable.
- Comparison giữa hai dump cho thấy retained object growth.

Chụp dump tại các thời điểm tương đương sau warm-up và sau nhiều vòng workload. Heap dump có thể chứa dữ liệu nhạy cảm; lưu trữ và chia sẻ theo policy phù hợp.

### 7.5. Java Flight Recorder (JFR)

JFR có thể giúp quan sát:
- Allocation events.
- Object allocation samples.
- GC pauses và heap summary.
- Thread allocation/CPU.
- Class loading.
- Locks và thread activity.
- File/socket/native-related events tùy JDK và event configuration.

JFR allocation profiling hữu ích để tìm nơi tạo object; heap dump hữu ích để tìm object đang được giữ. Đây là hai câu hỏi khác nhau.

### 7.6. Công cụ OS và container

Tùy hệ điều hành:
- Linux: /proc/<pid>/status, /proc/<pid>/smaps_rollup, pmap, ps, top.
- Linux/container: cgroup memory files và container runtime metrics.
- Windows: Process Working Set, Private Bytes, commit size và performance counters.
- macOS: Activity Monitor, vmmap và process memory tools.

Tên metric không đồng nhất giữa OS. Khi so sánh, ghi rõ công cụ, field và semantics thay vì gọi tất cả là RSS.

## 8. Quy trình điều tra heap leak

### Bước 1: Xác nhận trend

Thu thập heap used, committed, max, GC count/time và post-GC baseline. So sánh các cửa sổ workload giống nhau. Xác minh metric không bị reset khi process restart.

### Bước 2: Tái tạo workload

Dùng cùng:
- Build/config.
- Dataset và seed.
- Request mix.
- Arrival rate/concurrency.
- Warm-up duration.
- Test duration.
- Cache state.
- GC configuration.

Nếu workload thay đổi giữa các run, so sánh heap baseline có thể sai lệch.

### Bước 3: Tạo heap snapshot

Chụp histogram hoặc heap dump sau warm-up và sau một số chu kỳ tương đương. Không chỉ so total heap; so:
- Instance count theo class.
- Shallow size và retained size.
- Dominator.
- GC root path.
- Collection/cache/listener/thread-local growth.

### Bước 4: Tìm owner giữ object

Đi theo reference path:
- Static fields.
- Singleton registry.
- ThreadLocal.
- Listener/subscription.
- Cache/map/list.
- Classloader.
- Executor/task queue.
- In-flight request hoặc future chưa hoàn tất.

Xác định object có đáng lẽ phải được giải phóng sau request/session/task không.

### Bước 5: Sửa và xác minh

Sau fix:
- Chạy lại cùng workload.
- So post-GC baseline.
- Xác minh retained object count ổn định.
- Kiểm tra throughput và latency không suy giảm.
- Chạy đủ lâu để leak slope trước đó có cơ hội xuất hiện.
- Kiểm tra cleanup khi cancellation, timeout và process shutdown.

## 9. Quy trình điều tra native memory và RSS growth

### Bước 1: Đối chiếu timeline

Cùng một thời điểm, thu:
- RSS/PSS hoặc working set.
- Container memory current/limit.
- Heap used/committed.
- Metaspace/code cache.
- Direct/mapped buffer pools.
- Thread count.
- NMT summary/diff.
- Class count và GC events.

### Bước 2: Xác định phần tăng

- Heap tăng cùng RSS: kiểm tra object retention leak.
- Direct buffer tăng: kiểm tra allocation/release và pool limits.
- Metaspace tăng cùng classloader count: kiểm tra dynamic class loading/unload.
- Thread count tăng: kiểm tra thread lifecycle và executor bounds.
- NMT category tăng: xác định allocation stack/category.
- RSS tăng nhưng heap/NMT ổn định: kiểm tra JNI, allocator, memory mappings, shared/file pages và OS accounting.

### Bước 3: Dùng baseline diff

Bật NMT từ startup trong test build. Lấy baseline sau warm-up, chạy workload, sau đó lấy summary diff ở các mốc thời gian. So sánh các category thay đổi.

Đừng so sánh NMT snapshot của hai process khác nhau mà không chuẩn hóa build, JVM flags và startup phase.

### Bước 4: Kiểm tra allocation/free behavior

Nếu có JNI hoặc native library:
- Kiểm tra cặp allocate/free.
- Kiểm tra mọi error/exception path.
- Kiểm tra ownership transfer.
- Dùng native allocation profiler hoặc sanitizer trong môi trường phù hợp.
- Kiểm tra allocator statistics và fragmentation.
- Xác minh memory có được tái sử dụng sau workload lặp lại.

### Bước 5: Xác minh sau khi tải giảm

Dừng hoặc giảm workload theo kế hoạch:
- Heap có thể giảm sau GC.
- Direct buffer pool có thể giảm khi buffer được release/cleaner xử lý.
- Thread count có thể giảm nếu pool có idle timeout.
- RSS có thể không giảm ngay vì allocator giữ pages.
- Container memory có thể còn file cache.

Đánh giá xem memory đạt plateau an toàn và workload tiếp theo không tiếp tục làm baseline dịch lên. Không bắt buộc RSS phải trở về đúng giá trị startup nếu allocator có chủ đích giữ memory để tái sử dụng.

## 10. Phân biệt leak, cache growth và allocator retention

| Quan sát | Giả thuyết | Cách xác minh |
|---|---|---|
| Post-GC heap tăng liên tục | Heap retention leak | Heap dump, dominator, GC roots |
| Heap ổn định, direct pool tăng | Direct buffer retention | BufferPoolMXBean, owner/reference |
| Heap ổn định, thread count tăng | Thread leak | Thread dump, executor lifecycle |
| Metaspace tăng sau mỗi redeploy | Classloader leak | Classloader references, class unload |
| RSS tăng rồi plateau sau warm-up | Warm-up/allocator reserve | Lặp workload và so plateau |
| RSS tăng, NMT ổn định | JNI/allocator/mapping/OS memory | Native profiler, smaps, library audit |
| RSS không giảm sau load nhưng live allocations giảm | Allocator giữ pages | Allocator stats, workload reuse |
| Heap và RSS cùng tăng theo cache entries | Cache không bounded | Entry count, eviction, retained heap |

Một chẩn đoán tốt có thể kết luận “native allocation growth chưa được giải thích” thay vì gán nhầm thành heap leak. Giữ giả thuyết mở cho đến khi có bằng chứng.

## 11. Thiết kế soak test cho memory reliability

### 11.1. Các phase

1. **Startup:** khởi động process, ghi memory baseline.
2. **Warm-up:** chạy workload đủ để load class, JIT và điền cache.
3. **Steady load:** duy trì profile đại diện trong thời gian dài.
4. **Peak/burst:** tăng tải có kiểm soát để kiểm tra allocation và memory headroom.
5. **Idle/recovery:** giảm tải hoặc dừng workload, quan sát cleanup.
6. **Repeat cycle:** chạy lại cùng profile để phát hiện baseline drift.
7. **Restart cycle:** restart process có kế hoạch và xác minh state/recovery nếu bài test cần.

Không gộp warm-up vào steady-state trend nếu mục tiêu là đo leak chậm.

### 11.2. Workload cần đa dạng

Bao phủ:
- Request path phổ biến và ít phổ biến.
- Payload nhỏ/lớn.
- Nhiều tenant/key cardinality.
- Long-lived session và short-lived request.
- Timeout/cancellation.
- Error/retry path.
- Streaming hoặc large buffer nếu có.
- Redeploy/restart nếu ứng dụng hỗ trợ.
- Concurrency và burst.

Một workload chỉ đọc cache nóng có thể bỏ sót leak trong error path hoặc request cancellation.

### 11.3. Đo theo operation và theo thời gian

Ngoài thời gian, ghi memory theo:
- Số logical requests.
- Số messages.
- Số session tạo/hủy.
- Số connection mở/đóng.
- Số classloader/redeploy.
- Số direct buffers cấp phát/giải phóng.
- Số thread tạo/hủy.

Nếu memory tăng theo số operation hơn là theo thời gian, có thể xác định rõ leak rate trên mỗi operation.

## 12. Định lượng memory growth

### 12.1. Slope theo thời gian

Trong steady-state window, ước lượng xu hướng:

\[
s_t = \frac{M_{end}-M_{start}}{\Delta t}
\]

Trong đó M có thể là post-GC heap, direct memory hoặc RSS. Đơn vị có thể là MiB/giờ.

### 12.2. Growth theo operation

Nếu có N logical operations:

\[
s_o = \frac{M_{end}-M_{start}}{N}
\]

Đơn vị là bytes/operation hoặc KiB/1.000 operations. Chỉ số này hữu ích khi run có tốc độ tải khác nhau.

### 12.3. So sánh baseline nhiều chu kỳ

Chụp baseline sau mỗi cycle có cùng workload. Nếu baseline tăng:
- Kiểm tra warm-up chưa hoàn tất.
- Kiểm tra cache cardinality.
- Kiểm tra request/session cleanup.
- Kiểm tra thread/classloader/direct buffer.
- Kiểm tra workload có vô tình tạo dữ liệu mới mỗi vòng.

Một slope dương nhỏ có thể là nhiễu hoặc xu hướng thật. Dùng nhiều mốc, regression/robust trend và confidence band phù hợp; không kết luận từ hai điểm đo đơn lẻ.

### 12.4. Headroom và projected exhaustion

Nếu memory tăng gần tuyến tính trong một cửa sổ ngắn, có thể ước lượng thời gian đến limit:

\[
T_{limit} \approx \frac{M_{limit}-M_{current}}{s_t}
\]

Đây chỉ là ngoại suy khi workload, allocation rate và slope ổn định. Không dùng dự báo tuyến tính qua warm-up, cache eviction hoặc GC phase thay đổi. Với memory leak, đây là chỉ báo rủi ro để quyết định thời gian test và stop condition, không phải dự báo production chắc chắn.

## 13. JVM flags và cấu hình cần ghi nhận

Mỗi run nên lưu:
- JDK vendor/version/build.
- GC algorithm và flags.
- -Xms, -Xmx.
- -Xss.
- -XX:MaxMetaspaceSize nếu cấu hình.
- -XX:MaxDirectMemorySize nếu cấu hình.
- Code cache settings nếu tùy chỉnh.
- NMT mode.
- Container memory request/limit.
- CPU limit và processor count JVM nhìn thấy.
- Native library versions.
- Agent/profiler flags.
- Framework/server configuration.

Ví dụ flags chẩn đoán trong môi trường test:

~~~text
-Xms2g
-Xmx4g
-Xss1m
-XX:NativeMemoryTracking=summary
-Xlog:gc*:file=logs/gc.log:time,uptime,level,tags
~~~

Đây là ví dụ, không phải cấu hình khuyến nghị cho mọi service. NMT và logging có overhead; cần đo ảnh hưởng của instrumentation. Không thay flags giữa hai run khi đang so sánh leak nếu không ghi rõ thay đổi.

## 14. Ví dụ: heap ổn định nhưng RSS tăng

Giả sử sau warm-up:
- Heap post-GC giữ quanh 1,2 GiB.
- Heap max là 4 GiB.
- Direct buffer used tăng từ 200 MiB lên 900 MiB.
- Thread count ổn định.
- Metaspace ổn định.
- RSS tăng từ 2,8 GiB lên 4,1 GiB.

Giả thuyết ưu tiên là direct buffer growth hoặc một nguồn native khác, không phải heap retention. Bước tiếp theo:
1. Kiểm tra BufferPoolMXBean direct/mapped count và memory used.
2. So sánh buffer allocation với release/cleanup.
3. Xác định code path giữ reference đến buffer.
4. Kiểm tra pool có giới hạn và eviction không.
5. Lấy NMT baseline diff.
6. Nếu NMT không giải thích, dùng native/OS profiler để tìm allocation ngoài phạm vi NMT.
7. Chạy lại cùng workload sau fix và xác minh direct memory/RSS plateau.

Không kết luận direct buffer là nguyên nhân duy nhất chỉ từ tương quan; cần xác nhận bằng allocation ownership hoặc thử nghiệm can thiệp.

## 15. Ví dụ: metaspace tăng sau mỗi lần redeploy

Một service triển khai plugin tạo classloader riêng cho mỗi version. Sau mỗi redeploy:
- Loaded class count tăng.
- Metaspace used tăng.
- Heap histogram cho thấy object ClassLoader cũ còn reachable.
- Thread context classloader của worker giữ reference đến loader cũ.

Điều tra:
1. Chụp classloader statistics trước và sau redeploy.
2. Kiểm tra worker threads và ThreadLocal.
3. Kiểm tra listener, timer, MBean và logging registry.
4. Xác minh plugin unregister/close resources.
5. Đảm bảo executor thuộc plugin được shutdown.
6. Chạy nhiều chu kỳ deploy/undeploy.
7. Xác minh class unloading và metaspace đạt plateau.

Một lần redeploy làm metaspace tăng là bình thường nếu class mới được load. Tăng mãi qua các chu kỳ và không unload mới là dấu hiệu cần điều tra.

## 16. Metric, evidence và dashboard

### 16.1. Metric tối thiểu

| Nhóm | Metric |
|---|---|
| Heap | Used, committed, max, post-GC baseline |
| GC | Count, pause, allocation rate, promotion |
| Classes | Loaded/unloaded count, classloader count |
| Metaspace | Used, committed, max |
| Direct/mapped | Count, capacity, memory used |
| Threads | Live, peak, created, terminated |
| NMT | Category committed/reserved và baseline diff |
| Process | RSS, PSS, private bytes/working set |
| Container | Current, limit, OOM events, memory.stat |
| Workload | RPS, logical operations, concurrency, errors |
| Reliability | p95/p99 latency, restart count, recovery time |

### 16.2. Dashboard cần cùng timeline

Đặt các đường metric trên cùng trục thời gian và đánh dấu:
- Startup/warm-up end.
- Workload phase transitions.
- Peak/burst.
- GC events.
- Fault injection.
- Deployment/restart.
- Memory snapshot.
- OOM/restart.
- Recovery/stable window.

Không so RSS ở một cửa sổ với heap metric ở cửa sổ khác. Đồng bộ timestamp và ghi rõ scrape interval.

### 16.3. Evidence bundle

Lưu:
- Run ID và scenario ID.
- Build/JDK/GC/JVM flags.
- Container limit và node identity.
- Workload manifest và seed.
- Heap metric time series.
- NMT baseline/diff.
- JFR recordings.
- Heap dumps/histograms nếu có.
- Thread dumps.
- OS/container memory metrics.
- GC logs.
- Fault/restart timeline.
- Analysis notes và checksum/digest.

Heap dump và JFR có thể chứa dữ liệu nhạy cảm hoặc payload; áp dụng quyền truy cập, redaction và retention phù hợp.

## 17. Kịch bản fault injection cho memory reliability

| Kịch bản | Cách tạo điều kiện | Điều cần xác minh |
|---|---|---|
| Request retention | Gửi request lớn rồi cancel/timeout | Object và buffer được release |
| Thread growth | Burst tạo worker/task | Thread count/pool có giới hạn |
| Cache cardinality | Tạo nhiều key/tenant | Cache eviction/TTL hoạt động |
| Classloader churn | Deploy/undeploy plugin trong test | Classloader cũ được unload |
| Direct buffer churn | Lặp allocate/release buffer | Direct memory đạt plateau |
| Native allocation | Dùng test JNI fixture có cấp phát/giải phóng | Native live allocation không tăng |
| Dependency stall | Giữ request in-flight lâu | Queue, thread và buffer không tăng vô hạn |
| Consumer backlog | Tăng message ingress rồi phục hồi | Backlog drain, memory không leak |
| Restart cycle | Restart process theo lịch | Recovery không tạo retained state ngoài dự kiến |
| Long soak | Duy trì workload nhiều giờ | Post-GC baseline và RSS ổn định |

Fault injection phải chạy trong môi trường cô lập, với giới hạn memory và stop condition. Không cố ý gây OOM trên node dùng chung hoặc production.

## 18. Mẫu experiment manifest

~~~yaml
experiment_id: REL-JVM-MEMORY-001
scenario: heap-native-rss-long-running-trend
environment: isolated-reliability-test

runtime:
  jdk_vendor: recorded-at-run
  jdk_version: recorded-at-run
  gc: recorded-at-run
  xms: 2g
  xmx: 4g
  xss: 1m
  nmt: summary
  container_memory_limit: 8Gi

phases:
  warmup_minutes: 30
  steady_load_minutes: 240
  peak_burst_minutes: 15
  recovery_minutes: 30
  repeat_cycles: 3

workload:
  target_rps: 200
  operation_mix:
    read: 60
    write: 30
    large_payload: 10
  concurrency: 80
  seed: 1701

observations:
  interval_seconds: 10
  metrics:
    - heap_used
    - heap_committed
    - post_gc_heap_used
    - metaspace_used
    - direct_buffer_used
    - mapped_buffer_used
    - loaded_class_count
    - live_thread_count
    - nmt_category_diff
    - process_rss
    - process_pss
    - container_memory_current
    - container_oom_events
    - allocation_rate
    - gc_pause
    - p99_latency

acceptance:
  - Post-GC heap reaches a stable band after warmup
  - Native categories do not show unexplained monotonic growth
  - RSS remains below approved headroom threshold
  - No OOM kill or unexpected process restart
  - Thread and buffer counts remain bounded
  - Latency and throughput remain within SLO
  - Memory reaches a stable recovery window after load reduction

stop_conditions:
  - Container memory crosses safety threshold
  - OOM event or unexpected process restart
  - Post-GC heap growth exceeds approved slope
  - Direct/native memory exceeds configured budget
  - Evidence collection fails
  - Critical latency/error SLI exceeds stop threshold

evidence:
  - JVM metrics time series
  - GC logs
  - NMT baseline and diffs
  - JFR recording
  - Heap histogram/dump when approved
  - OS/container memory samples
  - Workload and restart timeline
  - Run manifest and artifact digests
~~~

Các giá trị trong manifest là ví dụ. Cần chọn workload, duration, memory budget và threshold theo baseline của service, giới hạn môi trường và SLO đã phê duyệt.

## 19. Tiêu chí đạt và điều kiện dừng

### Tiêu chí đạt

- Heap post-GC đạt plateau trong steady-state window.
- Không có retained object growth không giải thích được.
- Metaspace/classloader growth phù hợp với lifecycle.
- Direct/mapped buffer usage có giới hạn và được giải phóng theo contract.
- Thread count và executor size không tăng không kiểm soát.
- Native memory trend có thể giải thích bằng NMT/profiler/OS evidence.
- RSS và container memory giữ headroom qua peak workload.
- Không có OOM kill hoặc restart ngoài kế hoạch.
- Sau khi giảm tải, memory đạt stable band phù hợp với allocator/runtime behavior.
- Workload tiếp theo không làm baseline tiếp tục dịch lên.
- Latency, throughput và error SLI vẫn đạt mục tiêu.
- Evidence đủ để tái lập và so sánh giữa các build.

### Điều kiện dừng

- Container memory vượt safety threshold.
- OOM kill hoặc process restart ngoài kế hoạch.
- Heap/native growth vượt giới hạn dừng.
- Direct buffer/thread/cache cardinality tăng không giới hạn.
- GC pause hoặc latency vượt critical SLO.
- Test gây ảnh hưởng ra ngoài môi trường cô lập.
- Diagnostic capture làm process mất ổn định.
- Không thể thu thập evidence đủ tin cậy để tiếp tục.

Dừng test trước khi memory chạm hard limit. Không chờ OOM mới coi là failure; safety threshold phải chừa khoảng cho thời gian alert, stop và cleanup.

## 20. Những sai lầm thường gặp

- **Coi Xmx là process memory limit:** native memory và các thành phần khác vẫn cần RAM.
- **Gọi mọi RSS growth là heap leak:** RSS có thể tăng từ direct buffers, stacks, mappings hoặc allocator.
- **Chỉ nhìn heap used trước GC:** allocation churn có thể bị hiểu nhầm là leak.
- **Không so post-GC baseline:** bỏ lỡ retained object growth chậm.
- **Ép full GC liên tục:** thay đổi hành vi và tạo pause không đại diện.
- **Coi NMT là toàn bộ native memory:** JNI/third-party/OS allocations có thể không được ghi nhận đầy đủ.
- **Bỏ qua direct buffers:** heap ổn định không bảo đảm off-heap ổn định.
- **Bỏ qua thread stacks:** thread leak có thể làm RSS tăng.
- **So sánh run khác JDK/GC/flags:** khác biệt runtime làm trend khó diễn giải.
- **Không tách warm-up và steady state:** cache/JIT growth bị kết luận nhầm.
- **Yêu cầu RSS phải về startup baseline:** allocator có thể giữ memory để tái sử dụng.
- **Không theo dõi container OOM events:** process có thể bị kill dù heap còn thấp.
- **Chụp heap dump không bảo vệ dữ liệu:** artifact có thể chứa thông tin nhạy cảm.
- **Chỉ đo average:** peak và p99 memory pressure có thể gây OOM.
- **Không có stop threshold:** test có thể làm cạn node hoặc ảnh hưởng workload khác.

## 21. Checklist kiểm thử heap leak, native memory và RSS

- [ ] Đã ghi JDK, GC, JVM flags, container limit và native library versions.
- [ ] Đã tách heap used, committed, max và post-GC baseline.
- [ ] Đã phân biệt warm-up, steady state, peak và recovery.
- [ ] Đã thu GC, allocation rate và retained object evidence.
- [ ] Đã kiểm tra cache, listener, ThreadLocal và classloader lifecycle.
- [ ] Đã đo metaspace, direct/mapped buffers và thread count.
- [ ] Đã bật NMT phù hợp từ startup nếu cần native diagnosis.
- [ ] Đã hiểu giới hạn coverage của NMT.
- [ ] Đã đối chiếu NMT với RSS/PSS và container memory.
- [ ] Đã kiểm tra JNI/native allocation và allocator retention khi cần.
- [ ] Đã dùng cùng workload/seed/config cho các run so sánh.
- [ ] Đã đo memory theo thời gian và theo logical operation.
- [ ] Đã có headroom, stop threshold và OOM event monitoring.
- [ ] Đã xác minh memory plateau sau load/recovery và qua repeat cycles.
- [ ] Đã kiểm tra latency/throughput SLO khi instrumentation bật.
- [ ] Heap dump/JFR/logs có access control và retention phù hợp.
- [ ] Có Run ID, timeline, manifest và evidence bundle đầy đủ.

## 22. Ghi nhớ

Heap leak, native memory growth và RSS growth là ba tín hiệu liên quan nhưng không thể thay thế cho nhau. Heap leak thường thể hiện qua object còn reachable và post-GC baseline tăng; native growth có thể đến từ metaspace, direct buffers, stacks, JNI hoặc JVM internals; RSS phản ánh trang resident của process theo cách accounting của OS.

Hãy tách warm-up khỏi steady state, đo đồng bộ JVM và OS/container, tạo baseline sau các chu kỳ tải tương đương, rồi dùng heap dump/JFR cho object retention và NMT/native tooling cho vùng ngoài heap. Kiểm thử cần có headroom, stop threshold và recovery window. Chỉ kết luận đạt khi memory trend ổn định trong workload đại diện, không có OOM/restart ngoài kế hoạch và SLI/SLO cùng evidence có thể truy vết.
