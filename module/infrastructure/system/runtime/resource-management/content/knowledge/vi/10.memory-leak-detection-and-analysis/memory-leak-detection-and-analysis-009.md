# Phân biệt tăng bộ nhớ native với tăng heap

Khi memory của một JVM tăng dần, nhóm vận hành thường nhìn thấy một trong hai tín hiệu: heap used tăng, hoặc RSS/memory của container tăng. Hai tín hiệu này có liên quan nhưng không giống nhau. Heap là vùng nhớ JVM dùng cho object Java; native memory còn gồm metaspace, code cache, thread stack, direct buffer, vùng cấp phát từ JNI/FFM/thư viện native và các vùng runtime khác. Bộ nhớ ánh xạ file và một số tài nguyên do kernel quản lý cũng có thể ảnh hưởng đến số đo tiến trình hoặc container.

Nếu chỉ nhìn heap dashboard, một native leak có thể bị bỏ sót. Nếu chỉ nhìn RSS, một đợt tăng do file mapping, page cache hoặc allocator giữ page để tái sử dụng có thể bị kết luận nhầm là leak. Chẩn đoán cần đối chiếu nhiều góc nhìn: heap sau GC, native memory của JVM, direct buffer, số thread, RSS/PSS, memory accounting của container và hoạt động cấp phát/thu hồi theo thời gian.

Bài học thuộc phạm vi **RUNTIME_RESOURCE_MANAGEMENT**: quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer; kiểm soát vòng đời cấp phát/thu hồi, timeout và giới hạn tải; theo dõi JVM/container để xử lý nghẽn hoặc rò rỉ. Trọng tâm là phân biệt tăng heap với tăng native memory, xác định nguồn tăng và chọn công cụ phù hợp để xác minh.

## 1. Heap, native memory và bộ nhớ container

Một tiến trình Java không chỉ sử dụng Java heap. Các nhóm chính gồm:

| Nhóm | Thành phần thường gặp | Nơi quan sát |
|---|---|---|
| Java heap | Object, array, collection, DTO, entity | Heap MXBean, GC log, heap dump |
| JVM non-heap | Metaspace, code cache và một số memory pool JVM | MemoryPoolMXBean, MemoryMXBean |
| Native memory của JVM | Thread stack, GC/JIT structures, internal allocations | Native Memory Tracking (NMT), RSS |
| Direct/off-heap buffer | NIO direct buffer, buffer pool của networking framework | BufferPoolMXBean, metric của thư viện, RSS |
| Native library | JNI, FFM, compression, crypto, database/network driver | NMT nếu có theo dõi, native profiler, RSS |
| File-backed mapping | Mapped file, shared library, memory-mapped data | smaps, pmap, cgroup metrics |
| Kernel/resource memory | Socket buffer, một phần kernel memory và page cache | cgroup memory statistics, hệ điều hành |

Heap dump chủ yếu mô tả object graph trên heap. Nó không cho biết đầy đủ native allocation hoặc kernel memory. Ngược lại, RSS là số trang bộ nhớ đang resident của tiến trình, có thể bao gồm trang heap, native, file mapping và thư viện dùng chung; RSS không cho biết object nào đang giữ bộ nhớ.

Trong container, memory usage có thể bao gồm cả memory được tính vào cgroup như page cache hoặc một số khoản kernel memory. Vì vậy, số liệu container có thể cao hơn RSS của riêng JVM. Phạm vi accounting tùy kernel, cgroup version và cấu hình.

## 2. Phân biệt các đại lượng thường bị nhầm

| Đại lượng | Ý nghĩa | Không thể kết luận điều gì chỉ từ nó |
|---|---|---|
| Heap used | Byte heap đang được object sử dụng tại thời điểm lấy mẫu | Không đại diện cho tổng memory tiến trình |
| Heap committed | Dung lượng heap JVM đã cam kết có thể dùng | Không đồng nghĩa toàn bộ đã resident trong RAM |
| Heap max | Trần heap, thường do Xmx hoặc ergonomics xác định | Không phải memory limit của container |
| Non-heap used | Memory pool non-heap JVM báo cáo | Không bao gồm mọi native allocation |
| Direct buffer memory | Capacity/usage của buffer pool mà JVM expose | Không bao gồm mọi vùng native do thư viện tự quản lý |
| Virtual size (VSZ/VmSize) | Không gian địa chỉ ảo được map/reserve | Không phải lượng RAM thực tế đang dùng |
| RSS | Trang resident của tiến trình | Không xác định được ownership hoặc nguyên nhân tăng |
| PSS | Trang resident chia sẻ được phân bổ theo tỷ lệ cho các tiến trình | Không phải phép đo heap hay native allocation cụ thể |
| cgroup memory current | Memory đang được tính cho cgroup/container | Không nhất thiết bằng RSS của một tiến trình |

Ví dụ, JVM có heap max 2 GiB nhưng heap used sau GC chỉ 700 MiB. Nếu RSS tăng từ 1,2 GiB lên 1,8 GiB trong khi heap live set ổn định, cần điều tra native memory, direct buffer, thread, mapping hoặc allocator. Không nên tăng Xmx chỉ vì container đang dùng nhiều memory.

Ngược lại, RSS tăng cùng heap used sau GC và số lượng object giữ lại tăng là dấu hiệu nghiêng về heap retention/leak. Vẫn cần heap dump hoặc allocation/retention profile để xác định object nào giữ bộ nhớ.

## 3. Dấu hiệu tăng heap và tăng native memory

### 3.1. Dấu hiệu nghiêng về heap leak

- Heap used sau các chu kỳ GC tương đương tăng dần qua thời gian dưới tải tương tự.
- Old generation hoặc live set sau GC tăng liên tục.
- Số lượng instance của một số class tăng theo request, tenant, session hoặc batch.
- Heap dump cho thấy object còn được giữ bởi static field, cache, listener, ThreadLocal, queue hoặc collection dài hạn.
- RSS tăng cùng xu hướng heap used/committed.

Một allocation burst có thể làm heap used tăng mạnh rồi giảm sau GC. Điều đó chưa phải leak nếu live set trở lại mức ổn định và không tăng theo từng chu kỳ tải.

### 3.2. Dấu hiệu nghiêng về native memory growth

- Heap used sau GC tương đối ổn định nhưng RSS hoặc cgroup memory tăng.
- Direct buffer count, total capacity hoặc memory used tăng liên tục.
- Số platform thread tăng, kéo theo nhu cầu stack và cấu trúc native.
- Metaspace hoặc code cache tăng cùng class loading/JIT activity.
- NMT cho thấy một category native tăng theo baseline diff.
- Native library hoặc JNI/FFM handle/buffer được tạo nhưng không được giải phóng.
- Số file mapping, mapped pages hoặc file-backed RSS tăng.

Đây là dấu hiệu định hướng, không phải bằng chứng cuối cùng. Ví dụ, RSS có thể tăng do allocator giữ page để tái sử dụng dù ứng dụng đã free allocation; cgroup memory có thể tăng do page cache hoặc socket memory; direct buffer có thể tăng tạm thời trong lúc tải tăng.

### 3.3. Khi cả heap và native cùng tăng

Một request có thể đồng thời tạo object heap và cấp phát direct/native buffer. Ví dụ, pipeline upload có thể giữ metadata/DTO trên heap, byte buffer ngoài heap, file mapping và socket buffer. Nếu request bị giữ lâu hoặc concurrency tăng, cả hai nhóm cùng tăng.

Trong trường hợp này, hãy tách theo từng lớp và theo thời gian: heap live set, direct buffer pool, thread count, NMT categories, RSS mapping và cgroup memory. Một số liệu tổng không đủ để quy nguyên nhân cho một thành phần.

## 4. Dùng xu hướng sau GC để đọc heap

Heap used tại một thời điểm phụ thuộc lượng object vừa cấp phát và thời điểm GC. Để đánh giá leak, cần quan sát live set sau các chu kỳ GC tương đương, không so sánh hai điểm tùy ý trong một chu kỳ.

Ví dụ:

| Thời điểm | Heap used trước GC | Heap used sau GC |
|---|---:|---:|
| T0 | 1.400 MiB | 620 MiB |
| T1 | 1.520 MiB | 640 MiB |
| T2 | 1.610 MiB | 655 MiB |
| T3 | 1.700 MiB | 980 MiB |

Ở T0–T2, live set tăng nhẹ; cần xem tải và cache có thay đổi không. T3 có bước tăng lớn sau GC, đáng điều tra hơn. Tuy nhiên, đây vẫn có thể là cache được làm nóng hoặc workload mới giữ dữ liệu hợp lệ, không nhất thiết là leak.

Hãy đối chiếu với:

- Request rate, payload size, số session và tenant.
- Cache size, eviction count và TTL.
- Queue depth và tuổi phần tử lâu nhất.
- Số task đang chạy hoặc chờ.
- Số lượng class instance theo heap histogram.
- Allocation rate và GC frequency.

Không chủ động ép Full GC trên production chỉ để lấy một con số live set nếu chưa đánh giá tác động. Full GC có thể tạo pause lớn và làm thay đổi hành vi hệ thống. Ưu tiên GC log, metric tự nhiên hoặc một môi trường tái hiện có kiểm soát.

## 5. Đọc heap bằng MXBean, histogram và heap dump

### 5.1. MemoryMXBean

MemoryMXBean cho biết heap và non-heap usage JVM expose:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
MemoryUsage nonHeap =
        ManagementFactory.getMemoryMXBean().getNonHeapMemoryUsage();

System.out.printf(
        "heap used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax());
System.out.printf(
        "nonHeap used=%d committed=%d max=%d%n",
        nonHeap.getUsed(), nonHeap.getCommitted(), nonHeap.getMax());
~~~

Non-heap usage ở đây không phải toàn bộ native memory. Nó phản ánh các memory pool non-heap mà JVM quản lý và expose, chẳng hạn metaspace/code cache tùy JDK. Không lấy giá trị non-heap rồi cộng với heap để kết luận đó là tổng RSS.

### 5.2. Class histogram

Histogram giúp thấy số instance và tổng shallow size theo class. Có thể lấy bằng công cụ JVM:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histogram hữu ích để nhận ra class nào tăng instance count hoặc shallow size. Nó không cho biết đầy đủ retained size và đường tham chiếu giữ object. Một class có shallow size nhỏ vẫn có thể giữ một object graph lớn thông qua field hoặc collection.

### 5.3. Heap dump và retained references

Khi xu hướng heap live set cho thấy bất thường, có thể tạo heap dump để phân tích dominator tree, retained size và path to GC roots. Ví dụ:

~~~bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
~~~

Heap dump có thể gây pause, tiêu thụ disk đáng kể và chứa dữ liệu nhạy cảm của ứng dụng. Hãy kiểm tra dung lượng lưu trữ, quyền truy cập, chính sách bảo vệ dữ liệu và tác động vận hành trước khi tạo trên production. Nếu có thể, tái hiện trên staging với dữ liệu đã được làm sạch.

Heap dump không giải thích trực tiếp direct/native memory. Nếu heap dump không cho thấy object graph tăng nhưng RSS tiếp tục tăng, cần chuyển sang điều tra native và container.

## 6. Native Memory Tracking của HotSpot

Native Memory Tracking (NMT) giúp phân loại một phần native memory do HotSpot quản lý. Các nhóm có thể gồm Java Heap, Class, Thread, Code, GC, Compiler, Internal và các category khác tùy JDK.

NMT phải được bật khi khởi động JVM. Ví dụ:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Hoặc chế độ detail khi cần thông tin sâu hơn:

~~~bash
-XX:NativeMemoryTracking=detail
~~~

Chế độ detail thường có overhead lớn hơn summary. NMT không theo dõi mọi allocation của thư viện native bên thứ ba, mọi allocation từ JDK class library hoặc memory do kernel quản lý. Vì vậy, NMT không phải phép đo đầy đủ toàn bộ RSS.

### 6.1. Lấy baseline và so sánh

Sau khi JVM khởi động và đạt trạng thái baseline phù hợp:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Sau một khoảng thời gian hoặc sau một đợt tải:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

Diff cho biết category nào tăng so với baseline. Nếu Thread tăng cùng số thread, hãy kiểm tra executor và thread leak. Nếu Class tăng, kiểm tra class loading/metaspace. Nếu Internal hoặc một category khác tăng, cần đọc chi tiết theo JDK và xác định allocation path.

Baseline phải được lấy ở trạng thái có thể so sánh. Nếu lấy trước warm-up rồi so với sau khi JIT/class loading hoàn tất, chênh lệch có thể là tăng trưởng bình thường của JVM.

### 6.2. Cách diễn giải NMT

NMT thường hiển thị reserved và committed. Reserved là vùng địa chỉ ảo JVM dành trước; committed là phần JVM đã commit để sử dụng. Các giá trị này không đồng nhất với RSS hoặc cgroup memory.

Nếu NMT category tăng cùng RSS, đó là bằng chứng hữu ích để thu hẹp vùng nghi vấn. Nếu RSS tăng nhưng NMT ổn định, chưa thể kết luận không có native leak; có thể allocation nằm ngoài phạm vi NMT như thư viện bên thứ ba, direct buffer, mapping hoặc kernel.

NMT cũng có overhead và không thể bật hồi tố cho một JVM đang chạy nếu lúc khởi động chưa bật. Hãy đánh giá chi phí trước khi bật trong production và duy trì cùng cấu hình khi so sánh các lần đo.

## 7. Theo dõi direct buffer và off-heap pool

NIO direct buffer và một số networking framework sử dụng memory ngoài heap. JVM expose một số buffer pool qua BufferPoolMXBean:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d capacity=%d memoryUsed=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed());
}
~~~

Theo dõi xu hướng của:

- Count: số buffer đang được pool báo cáo.
- Total capacity: tổng capacity logic của buffer.
- Memory used: lượng memory mà pool báo cáo đang sử dụng.

Không phải mọi thư viện native đều dùng pool được expose qua BufferPoolMXBean. Một framework có thể quản lý allocator riêng và cần metric riêng của framework.

Nếu direct buffer tăng:

1. Kiểm tra số request/network connection đồng thời.
2. Xem buffer có được release đúng vòng đời hay không.
3. Kiểm tra queue/backlog có giữ buffer hoặc payload lâu không.
4. Đối chiếu allocation/release metric của thư viện.
5. Kiểm tra direct memory limit và container headroom.

DirectByteBuffer có thể phụ thuộc cơ chế cleanup và thời điểm GC nếu không được giải phóng tường minh qua API/thư viện phù hợp. Đừng dựa vào GC như một chính sách thu hồi đúng thời hạn cho buffer lớn, buffer pool hoặc resource có ownership riêng.

## 8. Thread stack và native thread growth

Mỗi platform thread thường có stack và cấu trúc native đi kèm. Nếu số thread tăng không kiểm soát, memory native có thể tăng dù heap live set gần như không đổi.

Theo dõi:

- Số thread hiện tại và peak thread count.
- Thread count theo nhóm: executor, scheduler, HTTP client, database driver, GC/JIT và agent.
- Thread được tạo mới theo thời gian và thread đã kết thúc.
- Kích thước stack cấu hình và số platform thread.
- NMT category Thread và RSS.

Có thể xem thread dump:

~~~bash
jcmd <pid> Thread.print
~~~

Nếu thread count tăng đều, tìm nguồn tạo thread và xác định vì sao thread không kết thúc. Các nguyên nhân thường gặp gồm tạo executor theo request mà không shutdown, thread factory tạo thread vô hạn, scheduler bị tạo lặp hoặc thư viện tạo thread nền nhưng component không được đóng.

Không giảm Xss một cách vội vàng để che memory growth. Stack quá nhỏ có thể gây StackOverflowError. Trước tiên cần giới hạn số thread, dùng bounded executor, tái sử dụng worker và đóng executor theo lifecycle.

Virtual thread không có một native stack cố định cho mỗi virtual thread như platform thread. Tuy nhiên, chúng vẫn có thể giữ heap object, request context, buffer và tài nguyên trong lúc chờ. Tăng số virtual thread vẫn có thể làm heap và native resource usage tăng nếu công việc bị giữ hoặc không có giới hạn tải.

## 9. Metaspace, classloader và code cache

Metaspace là native memory dùng cho class metadata. Nếu metaspace tăng cùng số class loaded, hãy kiểm tra:

- Dynamic proxy, bytecode generation và framework tạo class.
- Classloader được tạo theo request/deployment nhưng không được thu hồi.
- Thread, static field, cache hoặc callback giữ classloader cũ.
- Redeploy/reload nhiều lần trong cùng JVM.

Classloader leak có thể làm metaspace tăng trong khi heap used không thể hiện rõ nguồn gốc. Heap dump vẫn hữu ích vì object classloader và đường tham chiếu giữ nó nằm trên heap, dù phần metadata class nằm ngoài heap.

Code cache chứa mã máy JIT và có thể thay đổi theo warm-up, số method nóng và compiler activity. Code cache tăng trong giai đoạn warm-up rồi ổn định thường không phải leak. Theo dõi code cache used/free và compiler state trước khi kết luận.

## 10. JNI, FFM và thư viện native

JNI, Foreign Function and Memory API, compression/crypto library, database driver hoặc networking library có thể cấp phát native memory ngoài phạm vi heap. Cần xác định ownership và cặp API tạo/hủy của từng thư viện.

Các dấu hiệu cần kiểm tra:

- Số native handle tăng nhưng không giảm sau khi request hoàn tất.
- Buffer hoặc segment được cấp phát nhưng arena/owner không đóng.
- Native library giữ pointer sau khi hàm trả về nhưng Java kết thúc arena quá sớm hoặc không có quy trình release.
- Callback được đăng ký nhiều lần nhưng không unregister.
- Một đường lỗi bỏ qua hàm destroy/release.
- Native allocator giữ lại page sau khi free để tái sử dụng.

Với FFM, rà soát Arena lifetime và ownership của MemorySegment. Với JNI hoặc API thư viện riêng, rà soát cặp allocate/free, create/destroy, open/close. Không gọi free từ allocator khác với allocator đã cấp phát. Không giả định NMT nhìn thấy mọi allocation của thư viện bên thứ ba.

Nếu heap ổn định, NMT không giải thích phần RSS tăng và direct buffer metrics cũng ổn định, cần xem native allocation profiler, allocator metrics hoặc công cụ hệ điều hành phù hợp. Có thể cần phối hợp với nhà cung cấp thư viện để xác định API nào giữ allocation.

## 11. Memory mapping, page cache và allocator fragmentation

### 11.1. File mapping

Memory-mapped file làm trang file được đưa vào không gian địa chỉ tiến trình. Khi ứng dụng truy cập nhiều trang, RSS hoặc cgroup memory có thể tăng. Đây không nhất thiết là native leak; dữ liệu có thể là file-backed page được hệ điều hành cache.

Trên Linux, có thể xem chi tiết mapping và RSS theo vùng trong:

~~~bash
cat /proc/<pid>/smaps_rollup
cat /proc/<pid>/smaps
~~~

smaps giúp phân biệt anonymous pages với file-backed/shared mappings và cho biết RSS/PSS theo mapping. Cần hiểu file path, shared library, mapped file và quyền truy cập tương ứng. Không xóa mapping khi segment còn được sử dụng.

### 11.2. Page cache và cgroup

Với cgroup v2, các file như memory.current, memory.stat và memory.events giúp quan sát memory được tính cho cgroup và một số phân loại. memory.current có thể khác RSS vì accounting có thể bao gồm file cache và các khoản khác.

Nếu container memory tăng nhưng RSS JVM ổn định, xem memory.stat để kiểm tra file, anon và các category kernel được kernel cung cấp. Tên trường và accounting chi tiết có thể thay đổi theo kernel. Cgroup v1 dùng đường dẫn và metric khác.

### 11.3. Allocator fragmentation và retained pages

Một native allocator có thể giữ page sau khi ứng dụng free object để phục vụ allocation sau nhanh hơn. Khi đó, số allocation còn sống có thể giảm nhưng RSS không giảm tương ứng. Fragmentation cũng có thể khiến các page không được trả lại hệ điều hành dù tổng vùng trống bên trong allocator còn đáng kể.

Đây là khác biệt giữa leak và high-water/fragmentation:

- **Leak:** allocation hoặc resource vẫn còn được giữ và không thể tái sử dụng/giải phóng theo lifecycle mong muốn.
- **Retained pages:** allocator giữ vùng nhớ trống để tái sử dụng; RSS có thể cao nhưng không nhất thiết tăng mãi.
- **Fragmentation:** vùng trống bị chia nhỏ khiến allocator khó trả page về hệ điều hành hoặc khó dùng cho allocation lớn.

Để phân biệt, cần xem allocator statistics/profiler nếu có, số allocation đang sống, xu hướng RSS sau khi tải giảm và khả năng tái sử dụng memory trong một đợt tải kế tiếp. Không kết luận leak chỉ vì RSS không trở về đúng baseline ngay sau khi tải kết thúc.

## 12. RSS, PSS và số liệu container

Trên Linux:

- RSS là tổng trang resident của tiến trình, gồm anonymous, file-backed và shared pages.
- PSS phân bổ trang shared theo tỷ lệ giữa các tiến trình cùng map trang đó.
- VSZ là không gian địa chỉ ảo; một vùng reserve lớn không có nghĩa đã chiếm RAM tương ứng.

Có thể xem:

~~~bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
~~~

Các công cụ và trường có thể khác theo kernel/distribution. Khi chạy trong container, xác định PID đúng trong namespace và đọc cgroup mà container đang dùng.

Đối chiếu ba cấp:

1. **JVM:** heap, non-heap, direct buffer, NMT và thread count.
2. **Process:** RSS/PSS, mapping, anonymous/file-backed pages.
3. **Container:** memory current/limit, memory.stat, OOM events.

Nếu chỉ process RSS tăng, xem mapping và native allocation. Nếu container memory tăng nhưng process RSS không tăng tương ứng, kiểm tra page cache, kernel/socket memory hoặc tiến trình khác trong cùng cgroup. Nếu heap used tăng cùng RSS, ưu tiên điều tra object retention.

## 13. Bảng chẩn đoán nhanh

| Quan sát | Nguồn nghi vấn | Bước xác minh |
|---|---|---|
| Heap live set tăng, RSS tăng | Heap retention/leak | Heap histogram, heap dump, dominator tree |
| Heap ổn định, direct buffer tăng | Direct buffer hoặc network allocator | BufferPoolMXBean và metric thư viện |
| Heap ổn định, NMT Thread tăng, thread count tăng | Platform thread/stack growth | Thread dump, executor lifecycle, thread factory |
| Heap ổn định, NMT Class/Metaspace tăng | Class loading/classloader leak | Class count, classloader references, heap dump |
| Heap ổn định, NMT Code tăng trong warm-up rồi dừng | JIT/code cache growth | Code cache metrics, compiler state |
| Heap và NMT ổn định, RSS tăng | Third-party native, mapping hoặc allocator | smaps, native profiler, allocator stats |
| RSS ổn định, cgroup memory tăng | Page cache, kernel/socket memory hoặc process khác | memory.stat, memory.events, danh sách process |
| RSS tăng khi tải tăng rồi ổn định khi tải giảm | Working set hoặc allocator retention | Lặp tải, xem allocation sống và allocator metrics |
| RSS tăng mãi dù tải tương đương | Leak hoặc resource không được release | Baseline/diff, native profiler, lifecycle audit |
| OOMKilled khi heap chưa đầy | Native/cgroup memory pressure | cgroup metrics, NMT, RSS/PSS, memory.stat |

## 14. Quy trình điều tra theo thời gian

Một lần đo không đủ để chứng minh leak. Hãy tạo chuỗi dữ liệu có timestamp và tải tương đương:

1. **Ghi nhận baseline:** JDK, JVM flags, Xms/Xmx, container limit, số replica, workload và trạng thái warm-up.
2. **Thu thập heap metrics:** used/committed/max, GC logs, live set sau GC và allocation rate.
3. **Thu thập native/JVM metrics:** NMT baseline, non-heap pools, direct/mapped buffer, thread count.
4. **Thu thập OS/container metrics:** RSS/PSS, smaps, cgroup memory current/stat/events, OOM events.
5. **Tạo tải lặp lại:** chạy workload có kích thước và concurrency tương tự; ghi lại khi tải tăng, ổn định và giảm.
6. **So sánh xu hướng:** xác định nhóm nào tăng cùng thời điểm và có trở về mức ổn định sau khi tải giảm không.
7. **Khoanh vùng owner:** heap dump cho object graph; NMT diff cho JVM category; buffer metrics cho direct memory; smaps/profiler cho native/mapping.
8. **Kiểm tra lifecycle:** arena, close/release, executor shutdown, classloader, callback, file mapping và connection/buffer pool.
9. **Thử giả thuyết:** thay đổi một yếu tố trong môi trường kiểm soát, lặp lại workload và xem đường tăng có biến mất không.
10. **Đặt regression guard:** metric, alert và test lặp create/use/close để phát hiện xu hướng tăng lại.

Khi lấy dữ liệu, đồng bộ timestamp giữa GC log, NMT, process metrics và cgroup. Nếu các mẫu lệch thời điểm, việc đối chiếu có thể tạo ra chênh lệch giả.

## 15. Phân biệt leak với tăng trưởng hợp lệ

Không phải mọi đường tăng đều là leak. Một ứng dụng có thể cần thêm memory trong các trường hợp:

- Cache được làm nóng và đạt capacity giới hạn.
- JIT compiler biên dịch method trong giai đoạn warm-up.
- Class loading tăng khi framework khởi tạo.
- Buffer pool mở rộng để đáp ứng tải đỉnh.
- File mapping được truy cập nhiều hơn.
- Số thread tăng đến mức worker pool đã cấu hình.

Một tăng trưởng hợp lệ thường đạt plateau khi workload và cấu hình ổn định. Leak thường tiếp tục tăng qua các chu kỳ tải tương đương hoặc không giảm/không thể tái sử dụng theo vòng đời mong muốn.

Hãy đánh giá:

- Có giới hạn capacity rõ ràng không?
- Sau khi tải giảm, số resource sống có giảm hoặc ổn định không?
- Lặp lại cùng workload có tạo baseline cao hơn mỗi lần không?
- Có object/native handle nào giữ tham chiếu hoặc owner không?
- Tăng trưởng có tỷ lệ với request count, số lần deploy, số connection hoặc số file không?

Không yêu cầu memory luôn quay về đúng baseline ban đầu. JVM, GC và allocator có thể giữ vùng đã commit hoặc resident để tái sử dụng. Điều cần xác định là lượng memory đang được giữ có tăng không giới hạn hay có một mức plateau phù hợp với workload.

## 16. Các kiểu lỗi và dấu hiệu OOM

Các thông báo lỗi giúp định hướng vùng cạn tài nguyên:

| Dấu hiệu | Vùng có thể cạn | Hướng điều tra |
|---|---|---|
| OutOfMemoryError: Java heap space | Heap | Heap live set, histogram, heap dump |
| GC overhead limit exceeded | Heap/GC pressure | Allocation rate, live set, GC log |
| OutOfMemoryError: Metaspace | Metaspace | Class count, classloader, metaspace usage |
| OutOfMemoryError: Direct buffer memory | Direct buffer limit/availability | BufferPoolMXBean, direct memory lifecycle |
| unable to create native thread | Native memory hoặc giới hạn OS/thread | Thread count, stack, process limits, cgroup |
| Native allocation failure hoặc process crash | Native allocator/JVM/native library | NMT, RSS, native profiler, core dump nếu có |
| Container OOMKilled | Cgroup/container memory limit | memory.events, memory.stat, RSS/PSS, non-heap |

OutOfMemoryError không đồng nghĩa luôn là heap đầy. Container OOMKilled có thể xảy ra mà JVM không kịp phát sinh Java exception. Khi đó cần xem trạng thái container và kernel/cgroup event.

## 17. Metrics và cảnh báo nên có

| Nhóm | Metric |
|---|---|
| Heap | Used, committed, max, post-GC live set, allocation rate |
| GC | Collection count/time, pause duration, promotion, concurrent cycle |
| Non-heap | Metaspace used, code cache used |
| Direct buffer | Count, total capacity, memory used theo pool |
| Thread | Live/peak thread count, thread count theo executor |
| Native/JVM | NMT category committed/reserved và baseline diff khi bật |
| Process | RSS, PSS, anonymous/file-backed mapping |
| Container | memory.current, memory limit, memory.stat, memory.events |
| Workload | Request size, concurrency, queue depth, connection count, file mapping |

Đặt cảnh báo theo xu hướng và tỷ lệ so với limit, không chỉ một ngưỡng tuyệt đối. Ví dụ, cảnh báo khi RSS tăng liên tục trong khi heap live set ổn định, hoặc khi direct buffer/Thread category tăng qua nhiều chu kỳ tải tương đương.

Không đưa request ID, tên file tự do, classloader identity hoặc user ID vào label metric có cardinality cao. Dùng route, operation, pool name hoặc category đã chuẩn hóa; chi tiết từng sự cố nên được tra qua log/trace có kiểm soát.

## 18. Những sai lầm thường gặp

1. **Coi RSS là heap:** RSS bao gồm nhiều loại trang resident ngoài heap.
2. **Coi heap committed là RAM đã dùng:** committed và RSS có ý nghĩa khác nhau.
3. **Dùng heap dump để tìm mọi native leak:** heap dump không mô tả đầy đủ allocation native hoặc kernel.
4. **Dùng NMT như số đo toàn bộ native memory:** NMT không theo dõi mọi thư viện bên thứ ba và kernel allocation.
5. **Kết luận leak từ một snapshot:** cần xu hướng qua thời gian và tải tương đương.
6. **Ép Full GC trên production để kiểm tra:** có thể gây pause lớn và làm thay đổi trạng thái đang điều tra.
7. **Tăng Xmx khi RSS tăng:** có thể làm giảm headroom và khiến container OOM sớm hơn.
8. **Bỏ qua direct buffer và thread stack:** cả hai có thể làm native memory tăng mà heap ổn định.
9. **Nhầm file-backed page với anonymous leak:** cần đọc smaps và cgroup memory.stat.
10. **Nhầm allocator giữ page với allocation còn sống:** cần xem allocator statistics hoặc native profiler.
11. **Không đồng bộ timestamp:** làm dữ liệu JVM, process và container khó đối chiếu.
12. **Không kiểm tra lifecycle:** arena, callback, executor, mapping hoặc native handle có thể không được đóng.

## 19. Checklist hoàn tất điều tra

- Đã xác nhận JDK, JVM flags, Xms/Xmx, memory limit và cgroup version.
- Đã phân biệt heap used/committed/max, non-heap, direct buffer, RSS/PSS và container memory.
- Đã thu thập chuỗi metric có timestamp qua warm-up, tải đỉnh và giai đoạn tải giảm.
- Đã so sánh live heap sau GC ở các workload tương đương.
- Đã kiểm tra histogram/heap dump khi có bằng chứng heap retention.
- Đã bật và đọc NMT nếu cần, đồng thời hiểu giới hạn coverage của nó.
- Đã kiểm tra BufferPoolMXBean, thread count, metaspace và code cache.
- Đã phân tích smaps/cgroup khi RSS và container memory khác nhau.
- Đã kiểm tra native library, FFM/JNI ownership, arena lifetime, callback và allocator.
- Đã phân biệt leak với cache warm-up, file page cache và allocator fragmentation.
- Đã tái hiện bằng tải lặp lại và xác minh giả thuyết bằng một thay đổi có kiểm soát.
- Đã thêm metric/alert hoặc test vòng đời để ngăn sự cố tái diễn.

Phân biệt tăng heap với tăng native memory đòi hỏi đối chiếu nhiều lớp đo lường. Heap live set và heap dump giúp tìm object bị giữ; NMT, direct buffer metrics và thread count giúp phân loại phần JVM native; RSS/PSS, smaps và cgroup metrics cho thấy bộ nhớ resident và accounting của hệ điều hành. Khi kết hợp các tín hiệu theo thời gian, nhóm vận hành có thể xác định nguồn tăng, tránh nhầm tăng trưởng hợp lệ với leak và xử lý đúng vùng tài nguyên đang bị giữ.
