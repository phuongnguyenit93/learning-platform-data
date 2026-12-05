# Memory request, memory limit và ngân sách tổng của tiến trình

Một Java process chạy trong container sử dụng nhiều vùng nhớ ngoài Java heap: metaspace, code cache, thread stacks, direct buffers, cấu trúc của garbage collector, JIT compiler, thư viện native, JNI allocation, memory-mapped file và page cache do cgroup tính phí. Vì vậy, đặt -Xmx bằng memory limit của container là một lỗi cấu hình phổ biến: heap có thể chưa đầy nhưng toàn bộ container đã chạm ngưỡng và bị kernel OOM kill.

Cần phân biệt ba khái niệm. Memory request là lượng bộ nhớ Kubernetes dùng để lập lịch và tính QoS; memory limit là giới hạn mà runtime thực thi qua cgroup; còn ngân sách JVM process là cách phân bổ limit đó cho heap và các vùng memory khác. Ngân sách phải có headroom cho biến động tải, native allocation và memory accounting của hệ điều hành.

## 1. Memory request và memory limit trong container

Trong Kubernetes, memory request và memory limit có mục đích khác nhau.

| Thuộc tính | Vai trò | Điều không nên suy diễn |
| --- | --- | --- |
| memory request | Scheduler dùng để quyết định node có đủ tài nguyên để đặt Pod hay không; cũng ảnh hưởng QoS và hành vi khi node thiếu memory | Không phải giới hạn cứng cho process |
| memory limit | Giới hạn memory container được phép sử dụng theo cgroup | Không phải dung lượng heap Java |
| JVM heap maximum | Giới hạn trên của Java heap | Không bao gồm toàn bộ native/off-heap/process memory |
| Process RSS | Các trang memory của process hiện đang resident | Không đồng nhất với cgroup memory usage |
| cgroup memory usage | Memory được tính phí cho cgroup theo kernel | Không đồng nhất với heap used hoặc RSS đơn lẻ |

### 1.1. Memory request

Request là mức memory mà workload khai báo để scheduler tính khả năng đặt Pod lên node. Scheduler cộng requests của các workload đã được đặt và so sánh với allocatable resources.

Request giúp lập lịch có dự trù, nhưng không tự giới hạn process chỉ được dùng đúng lượng đó. Một container có thể sử dụng vượt request nếu node và cgroup limit còn cho phép. Khi node chịu memory pressure, request cũng tham gia vào việc đánh giá QoS và lựa chọn workload có thể bị eviction.

Request là lượng tài nguyên scheduler tính vào khả năng allocatable của node; nó không phải một vùng RAM vật lý được ghim riêng cho container. Vì thế, request thấp hơn usage thực tế kéo dài có thể làm node overcommit dù từng container chưa vượt limit.

Không nên đặt request quá thấp chỉ để tăng mật độ Pod. Request thấp có thể khiến node bị overcommit và làm ứng dụng dễ bị ảnh hưởng khi memory pressure xuất hiện.

### 1.2. Memory limit

Limit được container runtime triển khai bằng cgroup. Khi memory usage tiến gần hoặc vượt limit, kernel có thể reclaim memory; nếu không thể giải phóng đủ, cgroup có thể đi vào tình trạng OOM và một process trong cgroup bị kill.

Đây là giới hạn memory của container, không phải giới hạn riêng cho Java heap. Nếu container có nhiều process, tất cả process trong cùng cgroup cùng tiêu thụ ngân sách đó.

### 1.3. Ví dụ khai báo Kubernetes

~~~yaml
resources:
  requests:
    memory: "1536Mi"
  limits:
    memory: "2Gi"
~~~

Ví dụ trên yêu cầu scheduler dự trù 1536 MiB và giới hạn container ở 2 GiB. Nó không có nghĩa JVM được phép dùng heap 2 GiB. JVM còn cần native memory và container còn có thể có process phụ.

Đơn vị MiB và GiB trong Kubernetes là đơn vị nhị phân. Khi làm ngân sách, hãy dùng nhất quán MiB để tránh nhầm giữa MB/GB thập phân và MiB/GiB nhị phân.

### 1.4. QoS và node pressure

Kubernetes phân loại Pod theo QoS dựa trên requests/limits của các container. Để Pod thuộc Guaranteed, mọi container trong Pod phải khai báo CPU và memory request cùng limit, và request phải bằng limit cho từng resource. Burstable có khai báo request/limit nhưng không thỏa điều kiện Guaranteed; BestEffort không khai báo request/limit.

QoS ảnh hưởng thứ tự ưu tiên khi node thiếu tài nguyên, nhưng không thay thế việc đặt limit và ngân sách trong container. Pod có memory request hợp lý vẫn có thể bị container OOM kill nếu vượt limit riêng.

## 2. Cgroup là nơi giới hạn memory được thực thi

Trên Linux, container thường dựa vào cgroup để accounting và giới hạn tài nguyên. JVM hiện đại có thể đọc container memory limit để điều chỉnh ergonomics, nhưng cgroup vẫn là lớp thực thi cuối cùng.

### 2.1. Cgroup v2

Các file thường hữu ích trong cgroup v2:

| File | Ý nghĩa |
| --- | --- |
| memory.current | Memory hiện đang được tính phí cho cgroup |
| memory.max | Hard limit của cgroup; giá trị max biểu thị không đặt hard limit ở cấp cgroup này |
| memory.high | Ngưỡng pressure để kernel bắt đầu throttle/reclaim mạnh hơn theo cấu hình |
| memory.peak | Mức usage cao nhất nếu kernel hỗ trợ |
| memory.events | Bộ đếm các sự kiện như high, max, oom và oom_kill |
| memory.stat | Phân rã usage, ví dụ anon, file, kernel và slab |

Ví dụ đọc trong container nếu quyền và mount cho phép:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Đường dẫn cgroup thực tế có thể khác tùy runtime và cách mount namespace. Không giả định mọi container đều có cùng layout.

### 2.2. Cgroup v1

Ở hệ thống dùng cgroup v1, các tên file thường gặp gồm:
- memory.usage_in_bytes
- memory.limit_in_bytes
- memory.stat
- memory.failcnt
- memory.oom_control

Tên và khả năng có mặt phụ thuộc kernel, hierarchy và runtime. Hãy xác định phiên bản cgroup trước khi viết script giám sát.

### 2.3. Cgroup memory không chỉ là Java heap

Cgroup có thể tính phí:
- Anonymous memory của heap và native allocation.
- File-backed page cache.
- Một số kernel memory và slab.
- Memory của các process khác trong cùng cgroup.
- Memory mapping và trang đang resident theo accounting của kernel.

Vì vậy, memory.current có thể cao hơn heap used cộng RSS của Java process. Cần xem memory.stat để hiểu thành phần, không suy luận OOM chỉ từ một chỉ số.

### 2.4. Working set không phải hard limit

Một số dashboard Kubernetes hiển thị working set hoặc container memory usage từ cAdvisor/runtime. Working set có thể loại trừ một phần inactive file cache theo cách tính của công cụ. Nó hữu ích cho monitoring nhưng không thay thế cgroup limit và event counters.

Khi điều tra sát limit, đối chiếu:
- memory.current và memory.max.
- memory.stat.
- Process RSS.
- JVM heap/metaspace/direct buffer metrics.
- Container termination reason và OOM events.

## 3. Vì sao -Xmx không phải memory limit?

-Xmx giới hạn kích thước tối đa của Java heap. Process còn dùng nhiều vùng nhớ khác mà -Xmx không kiểm soát.

~~~text
Container memory limit
+------------------------------------------------------+
| Java heap                                            |
| Metaspace                                             |
| Code cache / JIT                                     |
| Thread stacks                                        |
| Direct / mapped buffers                              |
| GC and JVM native structures                         |
| JNI / native libraries / allocator                   |
| mmap and file-backed pages                           |
| Other processes and cgroup-charged memory            |
| Safety headroom                                      |
+------------------------------------------------------+
~~~

Nếu container limit là 2 GiB và Xmx cũng là 2 GiB, chỉ riêng heap có thể tiêu thụ gần hết ngân sách. Metaspace, direct memory, thread stacks và native allocation sẽ đẩy cgroup vượt limit trước khi heap đạt Xmx.

### 3.1. Heap used, committed và maximum

Cần phân biệt:
- Heap used: dung lượng object đang sử dụng.
- Heap committed: dung lượng JVM đã commit cho heap và có thể sử dụng.
- Heap max: giới hạn tối đa của heap.

Heap max không đồng nghĩa toàn bộ lượng đó đã resident trong RSS. JVM có thể reserve address space và commit dần. Tuy nhiên, khi workload tăng, heap có thể commit thêm và làm cgroup usage tăng.

### 3.2. Reserved, committed và resident

Các khái niệm này khác nhau:
- Reserved: address space được giữ trước; không nhất thiết đã chiếm physical memory.
- Committed: memory được JVM/OS chuẩn bị để sử dụng; mức accounting phụ thuộc loại vùng nhớ.
- Resident: trang hiện có trong physical memory.
- Cgroup charged: trang được tính vào ngân sách cgroup theo accounting của kernel.

Không cộng tất cả số reserved như thể chúng đều là RSS; cũng không bỏ qua native committed memory chỉ vì heap used thấp.

## 4. Các vùng memory ngoài heap

### 4.1. Metaspace

Metaspace lưu metadata của class và được cấp phát ngoài heap. Số lượng class loader, dynamic proxy, generated class, framework metadata và classloader leak có thể làm metaspace tăng.

Có thể đặt giới hạn bằng:

~~~text
-XX:MaxMetaspaceSize=192m
~~~

Đây chỉ là ví dụ. Giới hạn quá thấp có thể gây OutOfMemoryError: Metaspace. Nếu không đặt cap, metaspace vẫn bị giới hạn gián tiếp bởi memory của process/container và khả năng cấp phát native.

### 4.2. Code cache và JIT

JIT compiler biên dịch bytecode thành native code và lưu trong code cache. Có thể quan sát/cấu hình bằng các option như:

~~~text
-XX:ReservedCodeCacheSize=128m
~~~

Giá trị phù hợp phụ thuộc ứng dụng, compiler mode và JDK. Đừng đặt quá thấp khiến code cache đầy và ảnh hưởng tối ưu hóa.

### 4.3. Thread stacks

Platform thread có stack riêng. Cấu hình -Xss ảnh hưởng kích thước stack mỗi thread:

~~~text
-Xss512k
~~~

Ước lượng bảo thủ cho ngân sách có thể dùng:

~~~text
platform thread stack budget
    ≈ platform thread count × configured stack size
~~~

Đây là envelope để dự trù, không phải dự báo chính xác RSS. Stack pages có thể được commit theo mức sử dụng; guard pages và cách triển khai JVM/OS cũng ảnh hưởng. Tuy vậy, hàng nghìn platform thread có thể tạo native memory pressure đáng kể.

Ví dụ với -Xss512k, ngân sách 96 MiB tương đương khoảng 192 stack theo phép nhân bảo thủ. Nếu process có nhiều platform thread hơn, phải tăng budget hoặc xem lại số thread/stack size; không lấy số thread trung bình để bỏ qua peak.

Virtual thread không cấp một native stack cố định như platform thread cho mỗi task; stack của virtual thread được quản lý theo cơ chế riêng và phần lớn liên quan heap. Nhưng carrier threads vẫn có stack, còn object graph của hàng nghìn virtual task vẫn tiêu thụ heap.

### 4.4. Direct và mapped buffers

NIO direct buffers dùng native memory để hỗ trợ I/O. Mapped buffers ánh xạ file vào address space; trang được truy cập có thể được tính vào memory accounting.

Có thể quan sát direct/mapped pool qua BufferPoolMXBean hoặc JMX. Một giới hạn thường dùng cho NIO direct memory là:

~~~text
-XX:MaxDirectMemorySize=256m
~~~

Giới hạn này không phải cap cho mọi loại native memory. Thư viện như Netty có allocator và cấu hình riêng tùy phiên bản/implementation; JNI hoặc native library cũng có thể cấp phát ngoài giới hạn NIO direct buffer.

### 4.5. GC và JVM native structures

JVM cần native memory cho:
- GC remembered sets, marking/card tables và region metadata.
- Thread-local allocation buffers và runtime structures.
- Compiler, symbol table và internal bookkeeping.
- Synchronization, safepoint và runtime metadata.
- JVM service threads.

Chi phí thay đổi theo collector, heap size, số thread, số region và JDK. Không nên dùng một tỷ lệ cố định cho mọi ứng dụng.

### 4.6. JNI và native libraries

Ứng dụng có thể cấp phát qua JNI, malloc hoặc thư viện native như compression, cryptography, image processing, database driver và telemetry agent. Những allocation này có thể không nằm trong Java heap và có thể không được mọi công cụ JVM theo dõi đầy đủ.

Thư viện native phải có ownership và cleanup rõ ràng. Native leak có thể làm cgroup OOM dù heap graph không tăng.

### 4.7. mmap, file cache và kernel memory

File-backed mapping, file I/O và page cache có thể góp phần vào cgroup memory. Một ứng dụng streaming file lớn hoặc memory-map nhiều segment có thể tạo pressure dù Java heap nhỏ.

Cgroup accounting còn có thể bao gồm một số kernel memory. Dự trù headroom thay vì dùng toàn bộ limit cho JVM-managed pools.

## 5. Lập ngân sách tổng của tiến trình

Bắt đầu từ container memory limit, sau đó phân bổ cho các vùng memory và giữ headroom.

Một mô hình:

~~~text
container memory limit
    >= heap budget
     + metaspace budget
     + code cache budget
     + thread stack budget
     + direct/mapped buffer budget
     + JVM/GC native budget
     + JNI/native library budget
     + file cache/kernel/other process budget
     + safety headroom
~~~

Đây là ngân sách vận hành, không phải công thức accounting chính xác của kernel. Một số vùng có thể chồng lấp trong metric hoặc được commit/resident theo thời gian; mục tiêu là không đặt heap và các cap khác vượt quá giới hạn tổng.

### 5.1. Ví dụ ngân sách container 2 GiB

Giả sử container có memory limit 2 GiB = 2048 MiB. Một ngân sách minh họa:

| Hạng mục | Budget |
| --- | ---: |
| Java heap maximum | 900 MiB |
| NIO direct buffers | 256 MiB |
| Metaspace | 128 MiB |
| Platform thread stacks | 96 MiB |
| Code cache | 64 MiB |
| GC/JIT/JVM native structures | 160 MiB |
| JNI và native libraries | 128 MiB |
| mmap, page cache, kernel và process phụ | 128 MiB |
| Safety headroom | 188 MiB |
| **Tổng** | **2048 MiB** |

Các số trên chỉ là ví dụ để minh họa cách cộng ngân sách. Chúng phải được thay bằng số đo từ workload, JDK, collector, thư viện và số thread thực tế.

Headroom không phải vùng memory đã cấp phát. Nó là phần dự phòng cho burst, page accounting, native allocation chưa đo hết, startup/compilation, GC transition và sai số quan sát.

### 5.2. Không đặt mọi cap bằng đúng budget dự kiến

Nếu dự kiến metaspace dùng 128 MiB thì đặt MaxMetaspaceSize đúng 128 MiB có thể quá sát. Cần kiểm tra peak thực tế và thêm margin. Tương tự, MaxDirectMemorySize không bao phủ mọi direct/native allocation của thư viện.

Budget là tổng envelope; cap từng vùng cần có khoảng an toàn và không cộng vượt container limit.

### 5.3. Tính cả process phụ

Nếu container chạy init/side process lâu dài, log shipper hoặc helper process trong cùng cgroup, memory của chúng cũng có thể được tính vào limit container. Trong Kubernetes, sidecar là container riêng với resource limit riêng, nhưng Pod-level capacity và node pressure vẫn cần được xem xét ở cấp Pod/node.

Không lập ngân sách chỉ dựa trên JVM nếu cgroup chứa nhiều process.

## 6. Chọn Xmx và JVM ergonomics trong container

JVM hiện đại có khả năng nhận biết container/cgroup limits trên các nền tảng và phiên bản hỗ trợ. JVM có thể dùng giới hạn đó để chọn heap ergonomics, nhưng cần xác minh JDK, flags và runtime thực tế.

### 6.1. MaxRAMPercentage

Một cách cấu hình heap theo tỷ lệ memory mà JVM nhận diện:

~~~text
-XX:MaxRAMPercentage=45
~~~

Tỷ lệ này dùng để tính heap maximum theo nguồn memory mà JVM coi là available. Nó không tự dành ngân sách cho metaspace, direct buffers, stacks, JNI hoặc page cache.

Không mặc định giá trị phần trăm của JVM phù hợp workload. Xác minh bằng cờ runtime và đo container usage.

### 6.2. Xms và Xmx

-Xms đặt initial/minimum heap theo semantics JVM; -Xmx đặt maximum heap. Xms quá lớn có thể làm startup/steady-state memory footprint cao hơn và giảm khả năng thích nghi trong container nhỏ.

Chọn Xms theo latency/GC requirements và cách JVM commit heap; không nhất thiết luôn bằng Xmx trong môi trường có giới hạn memory chặt.

### 6.3. UseContainerSupport

Trên các JDK/Linux có hỗ trợ container awareness, JVM có thể đọc cgroup limits để điều chỉnh memory và CPU ergonomics. Cờ UseContainerSupport và cách nhận diện cgroup phụ thuộc JDK/vendor/version.

Không chỉ dựa vào việc JVM khởi động thành công. Kiểm tra:
- JVM nhận diện bao nhiêu memory.
- Max heap thực tế.
- CPU count/quota mà JVM nhìn thấy.
- Cgroup version và mount path.
- Các flags đang active.

Có thể dùng:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Và các công cụ như jcmd VM.flags hoặc VM.info tùy JDK.

### 6.4. Không để heap percentage tiêu hết native budget

Nếu container limit là 2 GiB và heap percentage được đặt quá cao, heap maximum có thể chiếm phần lớn limit. Native allocations và cgroup-charged memory còn lại sẽ không có headroom.

Chọn MaxRAMPercentage sau khi lập ngân sách các vùng ngoài heap, không chọn trước rồi mới tìm cách ép native memory vào phần còn lại.

## 7. Đặt cap cho các vùng quan trọng

Các flag minh họa sau không phải bộ cấu hình dùng chung cho mọi ứng dụng:

~~~text
-Xms512m
-Xmx900m
-XX:MaxMetaspaceSize=128m
-XX:MaxDirectMemorySize=256m
-XX:ReservedCodeCacheSize=64m
-Xss512k
~~~

Trước khi áp dụng:
- Xác nhận JDK và collector hỗ trợ option.
- Đo peak class metadata.
- Đo direct buffer usage và native library allocation.
- Đo platform thread count.
- Kiểm tra stack depth và recursion.
- Kiểm tra Netty/driver/agent có allocator cap riêng.
- Load test trong đúng container limit.

Không phải mọi native memory đều có flag cap tương ứng. Một số vùng chỉ có thể kiểm soát qua library config, application concurrency hoặc giới hạn container tổng.

## 8. Quan sát memory từ JVM và container

Không có một metric đơn lẻ đủ để kết luận process còn an toàn. Kết hợp các lớp quan sát.

### 8.1. Heap

Theo dõi:
- Heap used, committed và max.
- Old generation occupancy.
- Allocation rate.
- GC frequency và pause.
- Promotion rate.
- Post-GC live set.

Heap gần Xmx sau GC có thể là dấu hiệu heap pressure; nhưng heap thấp không chứng minh container còn đủ memory.

### 8.2. Direct và mapped buffer

BufferPoolMXBean cung cấp count, total capacity và memory used cho các buffer pool được JVM expose. Theo dõi direct và mapped riêng.

Với Netty, xem allocator metrics theo version và cấu hình. Một pooled allocator có thể giữ vùng memory để reuse sau khi buffer được release; usage/reserved memory có thể không giảm ngay.

### 8.3. Native Memory Tracking

Có thể bật Native Memory Tracking (NMT) khi khởi động JVM:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Sau đó dùng:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT có overhead và không theo dõi mọi allocation của mọi thư viện native. Nó hữu ích để phân loại JVM native categories, nhưng cần đối chiếu với RSS, cgroup và library-specific metrics.

### 8.4. Thread count và stack

Theo dõi:
- Số platform thread.
- Số virtual thread nếu workload sử dụng.
- Thread state.
- Thread creation rate.
- Native thread creation failure.
- Stack size configuration.
- Thread dump khi có starvation.

Một đợt tăng thread có thể làm native memory tăng dù heap ổn định.

### 8.5. Cgroup và process

Đối chiếu:
- memory.current và memory.max.
- memory.events và OOM kill counter.
- memory.stat: anon/file/kernel/slab.
- Process RSS và virtual size.
- Heap/direct/metaspace.
- Container restart count và termination reason.

Khi Kubernetes báo OOMKilled, kiểm tra container state/lastState và event. Exit code 137 thường gợi ý SIGKILL nhưng tự nó không chứng minh nguyên nhân là cgroup OOM; cần đối chiếu OOMKilled và cgroup/kernel events.

## 9. Phân biệt các loại OutOfMemory

| Triệu chứng | Vùng liên quan | Dấu hiệu cần kiểm tra |
| --- | --- | --- |
| Java heap space | Heap | Heap dump, live set, allocation và GC |
| GC overhead limit exceeded | Heap/GC pressure | GC liên tục nhưng thu hồi ít |
| Direct buffer memory | NIO direct memory | BufferPoolMXBean, direct memory cap, ByteBuf lifecycle |
| Metaspace | Class metadata | Classloader count, dynamic class generation, MaxMetaspaceSize |
| Unable to create native thread | Native thread/resource limit | Thread count, Xss, PID limit, memory, ulimit |
| Container OOMKilled | Cgroup/container total | memory.current/max/events, native/heap/RSS |
| Native library allocation failure | Native memory | NMT, library metrics, RSS, allocator profiling |

Java OutOfMemoryError thường cho JVM cơ hội ném exception và có thể ghi heap dump nếu cấu hình. Cgroup OOM kill có thể kết thúc process ngay mà JVM không kịp tạo heap dump hoặc chạy shutdown hook.

### 9.1. Heap dump không giải thích toàn bộ container OOM

Heap dump mô tả object trên Java heap. Nó không hiển thị đầy đủ:
- Native malloc của thư viện.
- Thread stacks.
- Direct memory ngoài heap.
- File cache và kernel charge.
- Memory của process khác trong cgroup.

Nếu heap dump không cho thấy leak nhưng container vẫn OOM, mở rộng điều tra sang native và cgroup.

### 9.2. Exit code và restart

Khi process bị SIGKILL, shell/container runtime thường báo exit code 137. Hãy kiểm tra termination reason OOMKilled, event và cgroup counters trước khi kết luận. Pod eviction do node pressure là một cơ chế khác với container vượt memory limit.

## 10. Memory request nên dựa trên usage thực tế

Request nên phản ánh mức memory mà workload cần trong điều kiện vận hành bình thường và tải đại diện, có tính đến peak và độ ổn định.

Cách tiếp cận:
1. Chạy workload đại diện qua startup, warmup và steady state.
2. Đo cgroup usage, working set, RSS và JVM pools.
3. Ghi nhận peak theo chu kỳ batch/GC.
4. Đánh giá memory khi autoscaling và rolling update.
5. Chọn request phù hợp với mức sử dụng dự kiến và mục tiêu scheduling.
6. Kiểm tra node allocatable và tổng requests của workload.
7. Điều chỉnh sau khi quan sát production.

Không lấy Xmx làm memory request. Xmx là heap ceiling; request cần phản ánh footprint container/process thực tế.

## 11. Memory limit và headroom khi GC hoặc tải tăng

Memory usage có thể tăng đột ngột trong các tình huống:
- Heap commit hoặc allocation burst.
- Concurrent GC cần native structures.
- Class loading/JIT warmup.
- Nhiều thread được tạo cùng lúc.
- Direct buffer burst.
- Large file mapping hoặc page cache.
- Agent/telemetry/native library tăng allocation.
- Batch job chạy đồng thời với request traffic.

Nếu ngân sách sát limit, một peak ngắn có thể kích hoạt OOM kill. Headroom phải được giữ cho peak và biến động accounting, không chỉ mức trung bình.

### 11.1. Không dùng toàn bộ limit cho các cap

Các cap heap/direct/metaspace/code cache là giới hạn riêng. Tổng cap không được cộng bằng container limit rồi bỏ qua thread stacks, JVM native, page cache và safety margin.

Một cấu hình an toàn có thể để heap maximum thấp hơn đáng kể so với limit để dành phần còn lại cho native và biến động.

### 11.2. Startup có footprint khác steady state

Startup có thể tải class, tạo thread, compile code, mở connection và nạp cache. Warmup có thể tạo peak khác steady state. Đo cả cold start, warmup, peak traffic và shutdown; không chỉ đo sau khi service chạy ổn định lâu dài.

## 12. Sidecar, nhiều process và ngân sách Pod

Nếu JVM chạy cùng container với process phụ, cgroup container tính memory của tất cả process trong container. Nếu Pod có sidecar container riêng, mỗi container thường có requests/limits riêng; Pod vẫn cần được lập lịch và vận hành dựa trên tổng tài nguyên các container.

Ví dụ:
- Application JVM container: 2 GiB limit.
- Log/metrics sidecar: 256 MiB limit.
- Proxy sidecar: 512 MiB limit.

Tổng nhu cầu Pod có thể lớn hơn 2 GiB dù JVM container chỉ có limit 2 GiB. Không gộp các limit riêng thành một ngân sách heap chung; phân bổ đúng container và kiểm tra Pod/node capacity.

## 13. Quy trình điều tra container memory tăng

1. Xác nhận container limit và request thực tế.
2. Kiểm tra cgroup version, memory.current, memory.max và memory.events.
3. Xem memory.stat để phân biệt anon, file và kernel/slab.
4. Kiểm tra heap used/committed/max và post-GC live set.
5. Kiểm tra metaspace, code cache và direct/mapped buffer pools.
6. Kiểm tra thread count, stack size và PID limits.
7. Bật/đọc NMT nếu đã cấu hình.
8. Đối chiếu process RSS và memory của process phụ.
9. Xác định peak xảy ra lúc startup, batch, GC, traffic burst hay shutdown.
10. Thay đổi một budget/limit mỗi lần và load test lại.

### 13.1. Heap thấp nhưng cgroup memory cao

Khả năng:
- Direct buffer hoặc Netty allocator.
- Native/JNI allocation.
- Thread stacks.
- Mapped file/page cache.
- Metaspace/code cache.
- Process phụ hoặc kernel charge.

Không tăng Xmx trong tình huống này. Trước hết xác định vùng memory đang tăng.

### 13.2. Heap cao và cgroup gần limit

Khả năng:
- Heap budget quá lớn.
- Live set tăng hoặc leak.
- Allocation burst làm heap commit.
- Native budget bị bỏ sót.
- Thread/direct memory đồng thời tăng.

Xem post-GC live set, allocation rate, GC logs và các vùng ngoài heap trước khi quyết định tăng hay giảm Xmx.

### 13.3. Container OOM mà JVM không ghi OutOfMemoryError

Có thể kernel đã kill process trước khi JVM phát hiện hoặc xử lý allocation failure. Kiểm tra OOMKilled, memory.events, node pressure và cgroup accounting. Heap dump có thể không tồn tại vì JVM không có cơ hội ghi.

## 14. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đặt Xmx bằng container limit | Native memory đẩy cgroup vượt limit | Dành ngân sách cho mọi vùng và headroom |
| Dùng request như hard cap | Hiểu sai scheduling và runtime enforcement | Phân biệt request với limit |
| Chỉ theo dõi heap used | Bỏ sót direct/native/page cache | Theo dõi cgroup và JVM pools |
| Cộng reserved memory như RSS | Ước lượng sai footprint | Phân biệt reserved/committed/resident |
| Bỏ qua thread stacks | Native memory tăng theo thread count | Giới hạn thread và dự trù Xss |
| Đặt MaxDirectMemorySize rồi nghĩ mọi native memory đã bị cap | JNI/Netty/native allocator vẫn có thể cấp phát riêng | Kiểm tra allocator/library config |
| Không để safety headroom | Peak ngắn gây OOM kill | Giữ margin và test burst |
| Dùng heap dump để giải thích mọi OOM | Bỏ sót native/cgroup charge | Kết hợp NMT, RSS và cgroup |
| Tăng request để sửa container OOM | Không thay đổi hard limit | Điều chỉnh limit và process budget |
| Dựa vào exit code 137 để kết luận OOM | Có thể nhầm SIGKILL với nguyên nhân khác | Kiểm tra OOMKilled và kernel/cgroup events |
| Bỏ qua process phụ | Ngân sách container bị tính thiếu | Đo mọi process trong cgroup |
| Chỉ đo steady state | Bỏ sót startup/warmup/batch peak | Đo toàn bộ lifecycle |

## 15. Checklist lập ngân sách JVM/container

- [ ] Xác định memory request và memory limit của từng container.
- [ ] Xác định cgroup v1/v2 và đường dẫn accounting thực tế.
- [ ] Không đặt Xmx bằng memory limit.
- [ ] Lập ngân sách heap, metaspace, code cache và thread stacks.
- [ ] Lập ngân sách direct/mapped buffers và native allocator.
- [ ] Tính JNI, JVM/GC/JIT structures và thư viện native.
- [ ] Tính file cache, kernel charge và process phụ.
- [ ] Giữ safety headroom cho burst và sai số đo.
- [ ] Kiểm tra UseContainerSupport và JVM ergonomics theo JDK.
- [ ] Xác minh MaxRAMPercentage, Xms, Xmx và các cap runtime.
- [ ] Đo heap, direct/mapped pools, metaspace, thread và NMT.
- [ ] Đo cgroup memory.current/max/events/stat và RSS.
- [ ] Phân biệt Java OutOfMemoryError với cgroup OOM kill.
- [ ] Đo startup, warmup, steady state, peak traffic và shutdown.
- [ ] Load test trong đúng container limit và số replica dự kiến.

Memory request giúp Kubernetes lập lịch; memory limit là ranh giới cgroup; còn Xmx chỉ giới hạn Java heap. Một JVM ổn định trong container cần ngân sách cho heap, metaspace, code cache, thread stacks, direct/mapped buffers, GC/JIT, JNI/native libraries, file cache và process phụ, đồng thời giữ headroom. Khi đo cả JVM pools lẫn cgroup accounting và kiểm tra OOM events, đội vận hành có thể phân biệt heap pressure với native/container pressure và đặt giới hạn phù hợp với workload thực tế.
