# Đối chiếu heap với NMT khi RSS tăng mà heap ổn định

## Mục tiêu bài học

Một JVM có thể giữ heap usage gần như ổn định sau nhiều chu kỳ GC trong khi RSS của process vẫn tăng đều. Khi đó, chỉ nhìn heap dashboard sẽ không giải thích được mức memory tăng thêm. Phần chênh lệch có thể đến từ native memory do HotSpot quản lý, direct buffer, thread stacks, code cache, Metaspace, JNI hoặc thư viện native, memory mapping, page cache, allocator fragmentation hay accounting của container.

Native Memory Tracking (NMT) cung cấp một góc nhìn về các vùng native memory mà HotSpot theo dõi. RSS và các metric của hệ điều hành lại phản ánh những trang memory đang resident hoặc được tính vào process/container theo cách riêng. Hai nguồn dữ liệu bổ sung cho nhau nhưng không đo cùng một đại lượng. NMT reserved không phải memory đang resident; NMT committed cũng không đồng nghĩa với RSS; heap used không bao gồm toàn bộ native memory.

Bài học này hướng dẫn một quy trình đối chiếu ba lớp dữ liệu: heap, NMT và OS/container. Bạn sẽ xác định đúng process, lấy baseline và diff, đọc các category NMT, phân rã RSS bằng procfs hoặc công cụ hệ điều hành, rồi dùng các pattern để khoanh vùng nguyên nhân. Mục tiêu là đưa ra giả thuyết có thể kiểm chứng, không gắn nhãn memory leak chỉ từ một đường biểu đồ.

Sau bài học, bạn có thể:

- Phân biệt heap used/committed, NMT reserved/committed và RSS/PSS.
- Giải thích vì sao RSS tăng trong khi heap ổn định.
- Bật NMT đúng lúc và lấy baseline/diff bằng jcmd.
- Đọc các category Thread, Class, Code, GC, Compiler, Internal, Other và Arena.
- Đối chiếu NMT với BufferPoolMXBean, thread count, Metaspace và Code Cache.
- Phân rã RSS theo anonymous, file-backed, shared và mapped memory trên Linux.
- Đọc cgroup memory usage khi process chạy trong container.
- Nhận diện native leak, allocator retention, fragmentation và memory mapping.
- Thiết kế phép đo theo cùng process, cùng workload và cùng timeline.
- Viết kết luận có bằng chứng và nêu rõ phần memory NMT không theo dõi.

## 1. Bắt đầu từ đúng câu hỏi

Khi heap ổn định nhưng RSS tăng, câu hỏi cần trả lời không chỉ là “memory nào đang tăng?”. Cần phân biệt:

1. JVM đang commit thêm native memory nào?
2. OS đang làm resident thêm những trang nào?
3. Container đang tính thêm loại memory nào?
4. Memory mới được cấp phát và còn được sử dụng, hay đã được free nhưng allocator giữ lại?
5. Xu hướng có tiếp tục tăng sau khi workload dừng và cleanup hoàn tất không?

Một process có thể tăng RSS mà không có leak. Ví dụ, allocator có thể giữ page để tái sử dụng, file mapping có thể được truy cập khiến page trở thành resident, hoặc thread pool có thể tạo thêm worker theo tải. Ngược lại, một native leak thực sự có thể không xuất hiện trong heap dump và cũng không được NMT theo dõi nếu allocation đến từ thư viện ngoài phạm vi NMT.

### 1.1. Ba lớp quan sát

~~~text
                    JVM application
                          |
          +---------------+---------------+
          |               |               |
       Java heap      HotSpot native   External native
       objects        memory           libraries / JNI
          |               |               |
    MemoryMXBean          NMT         library-specific tools
          |               |               |
          +---------------+---------------+
                          |
                  Operating system
                          |
             RSS / PSS / mappings / pages
                          |
                   Container cgroup
                  memory.current/stat
~~~

Mỗi lớp có phạm vi và cách accounting riêng:

- Heap metrics mô tả các heap pool do JVM expose.
- NMT theo dõi một số allocation và vùng memory nội bộ của HotSpot.
- OS metrics phản ánh memory mappings, resident pages, shared pages và các loại memory khác.
- Container metrics có thể bao gồm memory ngoài process RSS, ví dụ page cache hoặc kernel memory theo cấu hình cgroup.

Không cộng các con số từ ba lớp như thể chúng là ba phần độc lập.

### 1.2. Định nghĩa vấn đề trước khi thu dữ liệu

Ghi rõ:

- RSS tăng bao nhiêu và trong khoảng thời gian nào?
- Heap used đang ổn định ở thời điểm nào: trước GC, sau GC hay trung bình?
- Process có cùng PID và cùng uptime không?
- Có thay đổi traffic, concurrency, thread count hoặc deployment không?
- Process chạy trực tiếp trên host hay trong container?
- Memory limit và CPU quota có thay đổi không?
- RSS là metric từ process hay memory usage của cả container?

Nếu không cố định được các điều kiện này, so sánh giữa hai snapshot có thể không có ý nghĩa.

## 2. Hiểu đúng các đại lượng memory

### 2.1. Heap used

Heap used là số byte object đang chiếm dụng trong heap theo accounting của JVM tại thời điểm đọc. Trước một lần GC, giá trị có thể bao gồm object không còn reachable nhưng chưa được thu hồi.

Để đánh giá live set, xem xu hướng heap sau các collection có thể so sánh được. Không ép Full GC trong production chỉ để tạo một điểm dữ liệu đẹp; việc đó có thể làm thay đổi workload và latency.

Heap used ổn định không có nghĩa toàn bộ Java process memory ổn định. Thread stacks, Metaspace, Code Cache, direct buffers, GC structures và native libraries nằm ngoài heap.

### 2.2. Heap committed

Heap committed là dung lượng heap mà JVM đã commit để có thể sử dụng theo cơ chế quản lý của runtime. Nó có thể lớn hơn heap used.

Committed heap không đồng nghĩa với RSS. Một phần vùng đã commit có thể chưa có resident pages; OS có thể chỉ đưa page vào RAM khi được truy cập. Ngược lại, RSS có thể tăng vì native hoặc mapped memory dù heap committed không đổi.

### 2.3. NMT reserved

Reserved là vùng address space mà JVM dành trước cho một mục đích. Reservation không có nghĩa toàn bộ vùng đó đã được cấp physical memory hoặc đang resident.

Một vùng virtual address lớn có thể được reserve nhưng chỉ commit một phần. Vì vậy, không dùng tổng reserved để giải thích trực tiếp RSS.

### 2.4. NMT committed

NMT committed mô tả phần memory đã commit trong các vùng mà NMT theo dõi. Đây là góc nhìn hữu ích để biết HotSpot đã commit thêm bao nhiêu memory theo category.

Tuy nhiên, NMT committed không phải phép đo RSS. Nó không cho biết tất cả các page đó đang resident tại thời điểm lấy mẫu; cũng không bao gồm đầy đủ mọi allocation từ thư viện native bên ngoài phạm vi NMT.

### 2.5. RSS

Resident Set Size là lượng memory pages của process hiện đang resident trong RAM theo cách OS báo cáo. RSS có thể bao gồm:

- Anonymous pages.
- Heap và native allocations đã fault vào RAM.
- Thread stacks đang resident.
- File-backed mappings đang resident.
- Shared pages được ánh xạ vào process.
- Các vùng runtime và thư viện.

RSS thường tính toàn bộ shared pages trong RSS của từng process đang map chúng. Vì vậy, cộng RSS của nhiều process có thể đếm trùng shared pages.

### 2.6. PSS

Proportional Set Size phân bổ shared pages theo tỷ lệ số process đang chia sẻ page đó. PSS thường hữu ích hơn khi phân tích phần memory process thực sự chịu trách nhiệm trong môi trường có nhiều shared mappings.

PSS không phải lúc nào cũng được expose qua mọi công cụ/platform. Trên Linux, có thể đọc từ smaps hoặc smaps_rollup nếu kernel hỗ trợ và quyền truy cập cho phép.

### 2.7. Virtual size và committed address space

Virtual size biểu diễn vùng address space được map hoặc reserve theo cách OS report. Một process 64-bit có thể có virtual address space rất lớn mà không dùng lượng RAM tương ứng.

Đừng kết luận memory leak chỉ vì virtual size lớn. Cần phân biệt reserved, committed, resident và cgroup-accounted memory.

### 2.8. Bảng phân biệt

| Đại lượng | Nguồn | Ý nghĩa | Không nên suy ra |
|---|---|---|---|
| Heap used | MemoryMXBean | Object memory đang dùng trong heap | Tổng process memory |
| Heap committed | MemoryMXBean | Heap capacity đã commit | RSS chính xác |
| NMT reserved | NMT | Address space HotSpot reserve | Physical memory đã dùng |
| NMT committed | NMT | Memory HotSpot commit trong vùng theo dõi | Toàn bộ RSS |
| RSS | OS | Resident pages của process | Tổng memory độc quyền của process |
| PSS | OS | Shared pages được phân bổ tỷ lệ | Heap live set |
| cgroup memory.current | cgroup | Memory đang tính cho cgroup | Chỉ riêng Java heap hoặc process RSS |

## 3. Vì sao RSS tăng khi heap ổn định?

Có nhiều nhóm nguyên nhân. Hãy phân loại trước khi chọn công cụ.

### 3.1. HotSpot native memory tăng

Các vùng HotSpot có thể tăng ngoài heap:

- Thread stacks và native thread structures.
- Metaspace/class metadata.
- Code Cache chứa compiled code.
- GC internal structures.
- Compiler data structures.
- Internal runtime structures.
- Symbol, arena và bookkeeping allocations.
- Một số native buffers hoặc vùng runtime khác.

Các category này có thể được NMT phản ánh ở những nhóm tương ứng. Đọc diff để tìm category tăng thay vì chỉ nhìn tổng.

### 3.2. Direct và mapped buffers

Direct ByteBuffer có backing memory ngoài Java heap. Java object wrapper có thể nhỏ trong heap trong khi native buffer lớn hơn nhiều.

MappedByteBuffer ánh xạ file vào address space. Khi các page được truy cập, RSS có thể tăng do file-backed pages resident.

Dùng BufferPoolMXBean để theo dõi direct/mapped buffer pools mà JVM expose. Tuy nhiên, không giả định bean này đo mọi native buffer do JNI hoặc thư viện bên thứ ba tạo.

### 3.3. JNI và thư viện native

Thư viện native có thể dùng malloc, mmap, allocator riêng hoặc API hệ điều hành. Ví dụ:

- Compression/image/video libraries.
- TLS/crypto providers.
- Database/network native drivers.
- Native caches.
- JNI code tự quản lý buffer.
- Allocator như jemalloc, tcmalloc hoặc mimalloc.

Các allocation này có thể không xuất hiện đầy đủ trong NMT. Nếu RSS tăng nhưng NMT gần như ổn định, cần điều tra ngoài HotSpot.

### 3.4. Thread stacks và native threads

Mỗi thread native có thể cần stack và runtime structures. Nếu thread count tăng, reserved/committed stack memory có thể tăng dù heap không đổi.

Thread pool giữ worker sống sau workload có thể là hành vi hợp lệ. Thread leak thường thể hiện qua số thread tăng không giới hạn, executor không shutdown hoặc native worker không được kết thúc.

So sánh ThreadMXBean count, OS thread count và NMT Thread category. Lưu ý stack size cấu hình không đồng nghĩa toàn bộ stack đã resident.

### 3.5. Allocator retention và fragmentation

Khi ứng dụng free native allocation, allocator có thể giữ các page trong arena/cache để tái sử dụng thay vì trả ngay về OS. RSS có thể giữ ở mức cao hoặc tăng đến một plateau dù live allocation đã giảm.

Fragmentation có thể làm nhiều vùng memory còn trống nhưng không đủ điều kiện trả lại OS hoặc tái sử dụng cho allocation khác. Đây là khác biệt giữa:

- Bytes ứng dụng còn sử dụng.
- Bytes allocator đang giữ.
- Bytes đã trả lại OS.
- Resident pages được OS tính vào RSS.

RSS không giảm ngay sau free không tự chứng minh leak.

### 3.6. File-backed mappings và page cache

File mapping, JAR, shared libraries, database files hoặc memory-mapped data có thể làm RSS tăng khi pages được truy cập. Page cache cũng có thể ảnh hưởng container accounting.

Phân biệt anonymous RSS với file-backed RSS bằng smaps/smaps_rollup. Nếu file-backed tăng, xem mapping path và hoạt động truy cập file.

### 3.7. Metaspace và classloader activity

Metaspace là native memory dùng cho class metadata. Class loading liên tục, dynamic proxies, generated classes hoặc classloader không được giải phóng có thể làm Metaspace tăng.

Heap có thể không tăng rõ nếu số object wrapper nhỏ hoặc snapshot heap không phản ánh metadata. Nhưng classloader leak thường cũng có dấu hiệu Java object retention. Kết hợp ClassLoadingMXBean, Metaspace pool và NMT Class.

### 3.8. Code Cache và JIT

JIT compiler tạo native machine code trong Code Cache. Tải có nhiều generated methods, class churn hoặc compiler activity có thể làm Code Cache tăng.

Theo dõi Code Cache pool, NMT Code category và compilation events. Code Cache growth ban đầu có thể là warm-up hợp lệ; growth liên tục sau steady state cần điều tra.

### 3.9. GC và compiler internal structures

Collector và compiler có thể tạo native structures, worker queues, remembered sets, marking metadata hoặc code compilation structures. Một số tăng theo heap size, thread count hoặc workload.

Nếu NMT GC hoặc Compiler tăng, kiểm tra GC logs/JFR, collector, heap geometry và concurrency. Không tự kết luận đó là leak.

## 4. NMT theo dõi những gì và không theo dõi gì?

### 4.1. NMT là công cụ của HotSpot

Native Memory Tracking theo dõi một số vùng memory được HotSpot quản lý. Nó có thể nhóm allocation theo category và trong chế độ detail có thể cung cấp thông tin call site sâu hơn.

NMT rất hữu ích để so sánh thay đổi native memory trong JVM, nhưng không phải công cụ accounting đầy đủ cho toàn process.

### 4.2. Những category thường gặp

Tên và cách nhóm có thể thay đổi theo JDK. Các category thường gặp gồm:

| Category | Ví dụ phạm vi |
|---|---|
| Java Heap | Heap reservation/commit được NMT báo cáo |
| Class | Class metadata, Metaspace và related structures |
| Thread | Thread stack và native thread-related memory |
| Code | Code Cache và compiled code memory |
| GC | Garbage collector internal memory |
| Compiler | JIT compiler structures |
| Internal | Native structures nội bộ JVM |
| Other | Một số allocation không thuộc nhóm riêng |
| Symbol | Symbol table và related memory |
| Arena Chunk | Memory chunks do arena allocator quản lý |
| Module | Module/runtime metadata tùy phiên bản |

Không hard-code category list cho mọi JDK. Dùng output của chính process và JDK đang chạy.

### 4.3. NMT không bao phủ mọi native allocation

NMT không theo dõi đầy đủ mọi allocation của native code bên thứ ba. JNI library có thể cấp phát memory bằng allocator riêng hoặc API không được HotSpot NMT instrument.

Một số vùng do OS quản lý như file-backed mappings, shared memory hoặc page cache cũng cần OS tools để quan sát. Không xem NMT total là toàn bộ memory của process.

### 4.4. NMT không phải RSS profiler

NMT trả thông tin reservation/commit theo category, không cho biết từng page có resident hay không. Nếu NMT committed tăng 500 MiB, RSS có thể tăng ít hơn, nhiều hơn hoặc không tăng tương ứng tại cùng thời điểm.

Ngược lại, RSS có thể tăng vì file mapping hoặc allocator retention mà NMT không phản ánh.

### 4.5. NMT có overhead

NMT cần lưu bookkeeping để theo dõi allocation. Chế độ detail thường có chi phí cao hơn summary do thu thập thông tin chi tiết hơn.

Bật NMT trong production cần đánh giá overhead, đặc biệt với workload nhạy latency hoặc process có allocation rate cao. Bật ở startup và giữ cùng cấu hình giữa các lần so sánh.

## 5. Bật NMT và lấy baseline

### 5.1. NMT phải được bật khi khởi động

Ví dụ bật summary:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Hoặc detail:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

Tên mode và availability cần kiểm tra trên JDK cụ thể. NMT không được bật đầy đủ bằng cách thêm một flag sau khi process đã chạy; nếu process chưa khởi động với NMT, cần lên kế hoạch restart để bật.

### 5.2. Kiểm tra trạng thái

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Nếu NMT chưa được bật, command sẽ báo trạng thái không hỗ trợ hoặc không được bật. Không coi output rỗng là memory bằng 0.

Có thể xem trợ giúp:

~~~bash
jcmd <pid> help VM.native_memory
~~~

### 5.3. Lấy baseline

Khi ứng dụng đã warm-up và đạt trạng thái đại diện:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Baseline là mốc để tính diff sau đó. Nên ghi timestamp, uptime, workload và process identity cùng baseline.

### 5.4. Lấy summary diff

Sau một khoảng workload:

~~~bash
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff cho thấy thay đổi reservation/commit theo category so với baseline gần nhất. Đọc cả số tuyệt đối và delta.

### 5.5. Lấy detail diff

Nếu summary chỉ ra category tăng nhưng chưa đủ để tìm nguồn:

~~~bash
jcmd <pid> VM.native_memory detail.diff scale=MB
~~~

Detail có thể chứa nhiều thông tin và output lớn. Chỉ dùng khi cần truy nguồn sâu hơn; kiểm tra chi phí và khả năng hỗ trợ trên JDK.

### 5.6. Quy trình baseline nhiều giai đoạn

Có thể tạo các mốc:

1. Sau JVM startup.
2. Sau warm-up.
3. Sau một chu kỳ workload.
4. Sau khi workload dừng và cleanup hoàn tất.
5. Sau thời gian idle/cooldown.

Không ghi đè ý nghĩa baseline bằng cách quên timestamp hoặc workload tương ứng. Một diff chỉ hữu ích khi biết nó so sánh hai trạng thái nào.

## 6. Đọc output NMT

### 6.1. Reserved và committed

Output NMT thường thể hiện reserved và committed theo byte hoặc đơn vị được yêu cầu.

Ví dụ minh họa:

~~~text
Total: reserved=6200MB, committed=2450MB
- Java Heap (reserved=4096MB, committed=2048MB)
- Class (reserved=900MB, committed=180MB)
- Thread (reserved=320MB, committed=48MB)
- Code (reserved=240MB, committed=90MB)
- GC (reserved=180MB, committed=70MB)
- Compiler (reserved=30MB, committed=12MB)
- Internal (reserved=210MB, committed=35MB)
~~~

Đây chỉ là số liệu giả định để minh họa cách đọc. Reserved lớn không đồng nghĩa RSS lớn. Committed cũng không đồng nghĩa toàn bộ pages đã resident.

### 6.2. Đọc diff theo category

Ví dụ:

~~~text
- Thread: committed +96MB
- Class: committed +4MB
- Code: committed +2MB
- GC: committed +1MB
- Internal: committed +3MB
~~~

Nếu Thread tăng mạnh và thread count cũng tăng, kiểm tra thread lifecycle và stack configuration. Nếu Class tăng cùng loaded class count, kiểm tra classloader churn/Metaspace. Nếu không category nào giải thích RSS delta, điều tra native allocations ngoài NMT và OS mappings.

### 6.3. Không chỉ nhìn total

Total có thể che khuất một category tăng và category khác giảm. Đọc từng category và so sánh cả reserved/committed.

Nếu NMT total committed tăng 200 MiB nhưng RSS tăng 1 GiB, khoảng chênh lệch cần được giải thích bằng vùng ngoài phạm vi NMT, resident behavior hoặc khác biệt thời điểm/accounting.

### 6.4. Arena Chunk

Arena allocations có thể giữ memory theo chunk để tái sử dụng. Một số chunk có thể tồn tại sau khi operation hoàn tất. Đây là dấu hiệu cần phân tích theo category/call site, không phải bằng chứng leak tự động.

### 6.5. Detail output và call site

NMT detail có thể giúp xác định nơi allocation được thực hiện trong HotSpot. Tuy nhiên, call site của NMT không phải stack trace đầy đủ cho mọi allocation của ứng dụng/native library.

Nếu allocation thuộc JNI hoặc allocator bên thứ ba, cần công cụ riêng của library/allocator hoặc OS profiler.

## 7. Đo heap đúng cách trước khi đối chiếu

### 7.1. Dùng MemoryMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

System.out.printf(
        "used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax());
~~~

Ghi used, committed và max cùng timestamp. Nếu max bằng -1, giữ trạng thái unknown thay vì đổi thành 0.

### 7.2. Đo sau collection tự nhiên

Nếu cần so sánh live-set trend, dùng GC logs hoặc JFR để xác định các điểm sau collection tự nhiên. Không ép Full GC giữa các lần đo chỉ để làm heap usage giảm; forced GC có thể thay đổi behavior và làm sai phép so sánh.

### 7.3. MemoryPoolMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    var usage = pool.getUsage();
    if (usage != null) {
        System.out.printf(
                "%s used=%d committed=%d max=%d%n",
                pool.getName(),
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    }
}
~~~

Pool names phụ thuộc collector/JDK. Ghi name và type thực tế thay vì giả định mọi JVM có cùng Eden/Survivor/Old Gen names.

### 7.4. Class loading

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean classes =
        ManagementFactory.getClassLoadingMXBean();

System.out.printf(
        "loaded=%d totalLoaded=%d unloaded=%d%n",
        classes.getLoadedClassCount(),
        classes.getTotalLoadedClassCount(),
        classes.getUnloadedClassCount());
~~~

Loaded count hiện tại, total loaded và unloaded là những đại lượng khác nhau. Class churn có thể làm Metaspace allocation tăng; cần xem classloader lifecycle và NMT Class.

### 7.5. BufferPoolMXBean

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d used=%d capacity=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed(),
            pool.getTotalCapacity());
}
~~~

Buffer pool metrics giúp theo dõi một số direct và mapped buffers. Đây không phải inventory của tất cả native allocations.

## 8. Phân rã RSS trên Linux

### 8.1. Đọc process status

~~~bash
grep -E 'VmRSS|VmHWM|VmSize|Threads' /proc/<pid>/status
~~~

Các trường có thể giúp theo dõi RSS hiện tại, peak RSS, virtual size và thread count. Chúng là snapshot và có thể thay đổi ngay sau khi đọc.

### 8.2. Đọc smaps_rollup

~~~bash
cat /proc/<pid>/smaps_rollup
~~~

Kernel hỗ trợ smaps_rollup sẽ cung cấp tổng hợp mapping như RSS, PSS, shared/private clean/dirty và một số trường khác. Quyền truy cập phụ thuộc user, ptrace policy và namespace.

### 8.3. Đọc smaps chi tiết

~~~bash
cat /proc/<pid>/smaps
~~~

smaps cung cấp từng mapping và các trường như Size, Rss, Pss, Private_Clean, Private_Dirty, Shared_Clean, Shared_Dirty, Anonymous và VmFlags tùy kernel.

Tìm mapping tăng theo path, anonymous region, shared library hoặc file. File mapping có thể có RSS lớn khi page được truy cập dù Java heap không đổi.

### 8.4. pmap

~~~bash
pmap -x <pid>
~~~

pmap có thể giúp nhóm mappings và RSS theo vùng. Output và độ chính xác phụ thuộc platform/tool version. Dùng smaps khi cần chi tiết Linux sâu hơn.

### 8.5. Phân biệt anonymous và file-backed

- Anonymous memory thường liên quan heap, stacks và native allocations.
- File-backed memory có thể là shared libraries, JAR, mapped files hoặc file cache pages.
- Shared memory có thể được map bởi nhiều process.
- Private dirty pages có thể phản ánh pages đã bị ghi và không còn chia sẻ nguyên trạng.

Một RSS tăng chủ yếu ở file-backed mappings cần hướng điều tra khác với anonymous RSS tăng.

### 8.6. Không cộng RSS của mappings một cách thiếu kiểm soát

RSS trong smaps theo mapping có thể tính shared pages ở nhiều process. Khi cộng nhiều process, dùng PSS hoặc cgroup accounting thích hợp để tránh đếm trùng.

## 9. Đối chiếu container memory

### 9.1. Process RSS khác cgroup memory

Container memory usage có thể bao gồm nhiều loại memory mà RSS của Java process không đại diện đầy đủ, ví dụ page cache hoặc kernel memory theo cgroup version/configuration.

Nếu dashboard container tăng nhưng process RSS ổn định, kiểm tra memory của các process khác trong cgroup, file cache và kernel categories.

### 9.2. cgroup v2

Trong cgroup v2, các file thường dùng gồm:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

Đường dẫn thực tế có thể khác nếu process nằm trong nested cgroup hoặc container runtime mount cgroup tại vị trí khác.

### 9.3. Đọc memory.stat

Các trường như anon, file, kernel, kernel_stack, pagetables và sock có thể giúp phân loại memory accounting theo kernel version. Tên/trường có thể khác theo kernel.

- anon tăng: xem process anonymous allocations, stacks và native heap.
- file tăng: xem page cache và file-backed mappings.
- kernel_stack tăng: xem số lượng thread/kernel stacks.
- sock tăng: xem network socket memory.
- pagetables tăng: xem mapping footprint và address-space usage.

Không giả định mọi trường luôn tồn tại hoặc có cùng semantics giữa các kernel.

### 9.4. memory.events

Theo dõi high, max, oom và oom_kill nếu được expose. Nếu cgroup tiến gần limit hoặc có OOM events, cần xem tổng memory accounting thay vì chỉ Xmx.

### 9.5. Xmx không phải container memory limit

Process còn cần Metaspace, Code Cache, thread stacks, direct/native buffers, JNI libraries, allocator, mappings và OS accounting. Đặt Xmx gần memory.max có thể khiến container bị OOM dù heap chưa chạm Xmx.

## 10. Ma trận đối chiếu heap, NMT và RSS

| Quan sát | Giả thuyết ban đầu | Bước xác minh |
|---|---|---|
| Heap ổn định, NMT Thread tăng, RSS tăng | Thread/native stack growth | So sánh Java/OS thread count và thread lifecycle |
| Heap ổn định, NMT Class tăng | Metaspace/class metadata growth | ClassLoadingMXBean, Metaspace pool, classloader churn |
| Heap ổn định, NMT Code tăng | Code Cache/JIT growth | Code Cache pool, compilation events |
| Heap ổn định, NMT GC tăng | GC internal structures | GC logs, collector, heap geometry |
| Heap ổn định, NMT gần như phẳng, RSS anonymous tăng | JNI/native allocator hoặc vùng ngoài NMT | Library metrics, allocator profiling, smaps |
| Heap ổn định, RSS file-backed tăng | Mapped files/page cache | smaps mapping paths, file access pattern |
| Heap ổn định, BufferPool direct tăng | Direct buffer usage/retention | BufferPoolMXBean, owner lifecycle |
| Heap ổn định, cgroup file tăng, process RSS phẳng | Page cache hoặc process khác trong cgroup | memory.stat, process list, mount activity |
| NMT committed giảm, RSS giữ cao | Allocator/OS giữ resident pages hoặc timing skew | smaps, allocator stats, repeated samples |
| RSS tăng rồi plateau sau warm-up | Cache/allocator/pool ramp-up | Soak test và post-cleanup trend |
| Heap và RSS cùng tăng | Java retention hoặc overall workload growth | GC logs, heap dump, NMT và OS metrics |

Ma trận chỉ đưa ra hướng điều tra. Mỗi kết luận cần xác minh bằng nhiều snapshot, đúng process và cùng timeline.

## 11. Quy trình điều tra có thể lặp lại

### Bước 1: Xác minh process identity

Ghi:

- PID và process start time.
- Host/container identity.
- JDK vendor/version và VM version.
- JVM command line.
- Heap limits và GC collector.
- Uptime.
- Cgroup path và memory limit.

PID có thể được tái sử dụng. Không so sánh hai lần đo nếu vô tình lấy từ hai process khác nhau.

### Bước 2: Ghi baseline đồng thời

Thu trong cùng cửa sổ thời gian:

- Heap used/committed/max.
- Memory pool usage.
- NMT summary.
- RSS/PSS và smaps_rollup.
- cgroup memory.current/stat.
- Thread count.
- BufferPoolMXBean.
- Class loading và Code Cache.
- CPU, workload throughput và request latency.

Ghi timestamp bắt đầu/kết thúc từng nhóm query. MXBean, NMT và OS files không tạo một snapshot nguyên tử chung.

### Bước 3: Bật NMT đúng mode

Nếu process chưa có NMT, lên kế hoạch restart với summary hoặc detail. Đánh giá overhead trước khi bật trên production.

Giữ mode giống nhau giữa các lần so sánh. Không so sánh summary của lần này với detail của lần khác như thể chúng có cùng độ chi tiết.

### Bước 4: Đặt baseline NMT sau warm-up

Đợi startup, class loading, JIT và pool ramp-up ổn định. Sau đó:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Ghi timestamp, uptime và workload state.

### Bước 5: Lặp lại cùng workload

Chạy workload có cùng request mix, concurrency, payload và duration. Lấy NMT diff và OS snapshots theo chu kỳ định trước.

Không thay đổi Xmx, collector, thread pool hoặc native library giữa các lần đo nếu đang muốn cô lập nguyên nhân.

### Bước 6: Đọc category tăng

Dùng summary diff để chọn category cần điều tra. Nếu Thread tăng, xem thread count. Nếu Class tăng, xem Metaspace và class loading. Nếu NMT không giải thích RSS, tập trung vào external native allocations và OS mappings.

### Bước 7: Đợi workload dừng và cleanup

Drain request, trả connection về pool, dừng executor theo contract và chờ cleanup window. Lấy snapshot sau cooldown.

Nếu RSS giữ plateau nhưng không tăng thêm, có thể là allocator retention hoặc cache. Nếu tiếp tục tăng qua nhiều chu kỳ tương đương, cần truy nguồn sâu hơn.

### Bước 8: Thu detail hoặc profiler khi cần

Chỉ khi summary/OS evidence chưa đủ mới bật NMT detail, native profiler, allocator statistics hoặc library-specific instrumentation. Ghi rõ overhead và thời gian thu thập.

### Bước 9: Viết kết luận theo mức độ chắc chắn

Phân loại:

- Đã xác định category tăng và owner.
- Có bằng chứng phù hợp nhưng chưa xác định allocation site.
- RSS tăng ngoài phạm vi NMT; cần native/OS profiler.
- Memory tăng theo workload rồi plateau hợp lệ.
- Chưa đủ dữ liệu để phân biệt leak với retention.

Không tuyên bố “không leak” chỉ vì NMT không tăng.

## 12. Ví dụ thực tế: RSS tăng, NMT Thread tăng

Giả sử sau warm-up:

| Metric | Baseline | Sau 30 phút |
|---|---:|---:|
| Heap used sau GC | 1,4 GiB | 1,5 GiB |
| Heap committed | 2,0 GiB | 2,0 GiB |
| NMT Thread committed | 120 MiB | 360 MiB |
| Java live threads | 180 | 520 |
| Process RSS | 2,8 GiB | 3,2 GiB |

Giả thuyết hợp lý là số native threads/stack structures tăng. Tiếp theo:

1. Kiểm tra thread dump để tìm nhóm thread và tên executor.
2. Kiểm tra OS thread count có tương ứng không.
3. Xem NMT Thread detail nếu cần.
4. Kiểm tra executor được tạo theo request hoặc tenant và có shutdown không.
5. So sánh stack size, thread pool maximum và task lifecycle.
6. Xác nhận thread count có trở về baseline sau workload không.

RSS chỉ tăng 400 MiB trong ví dụ, dù NMT Thread committed tăng 240 MiB. Không đòi hỏi hai delta bằng nhau; resident behavior và accounting khác nhau.

## 13. Ví dụ: RSS tăng nhưng NMT gần như không đổi

Giả sử:

| Metric | Baseline | Sau 30 phút |
|---|---:|---:|
| Heap used sau GC | 2,2 GiB | 2,2 GiB |
| NMT committed | 1,1 GiB | 1,12 GiB |
| RSS | 3,5 GiB | 5,0 GiB |
| smaps anonymous RSS | 2,8 GiB | 4,2 GiB |
| smaps file-backed RSS | 0,7 GiB | 0,8 GiB |

NMT chỉ tăng nhẹ nhưng anonymous RSS tăng 1,4 GiB. Các khả năng:

- JNI hoặc native library allocations ngoài NMT.
- Allocator arena/fragmentation.
- Direct/native buffer không được NMT phân loại như kỳ vọng.
- Native worker hoặc runtime ngoài phạm vi NMT.

Bước tiếp theo:

1. Kiểm tra BufferPoolMXBean.
2. Kiểm tra native library metrics và ownership.
3. Nếu dùng allocator có statistics, đọc allocated/active/resident/retained bytes.
4. Dùng native allocation profiler hoặc OS tools trên staging/canary.
5. Lặp lại workload rồi quan sát sau cleanup.
6. Xem RSS có tăng không giới hạn hay đạt plateau.

Không kết luận “NMT không thấy nên không có leak”. Kết luận đúng là phần tăng chưa được giải thích bởi các category NMT đang quan sát.

## 14. Ví dụ: RSS tăng do file-backed mappings

Một ứng dụng dùng memory-mapped files để đọc dữ liệu. Heap used ổn định, NMT ổn định, RSS tăng theo số file/page được truy cập.

Kiểm tra:

- smaps mapping path.
- File-backed RSS và shared/private pages.
- Mapped buffer count/capacity nếu JVM expose.
- Cache/mapping lifecycle.
- Cgroup memory.stat file.
- Page cache behavior.

Nếu file-backed RSS tăng rồi giảm hoặc plateau theo working set, đây có thể là cache behavior. Nếu mapping được tạo liên tục và không được unmap/close theo contract, cần kiểm tra mapped region lifecycle.

Không dùng tổng RSS để kết luận Java heap leak trong tình huống này.

## 15. Phân biệt leak với allocator retention

### 15.1. Ba lớp byte

Một cách phân biệt hữu ích:

1. **Live allocation:** memory mà ứng dụng/library vẫn sở hữu và có thể truy cập.
2. **Allocator-retained memory:** memory đã được free ở cấp ứng dụng nhưng allocator giữ trong arena/cache.
3. **Resident memory:** page hiện đang resident và được OS tính vào RSS.

Ba lượng này có thể khác nhau đáng kể.

### 15.2. Pattern thường gặp

- Live allocation tăng cùng RSS: nghi leak hoặc workload growth.
- Live allocation giảm nhưng allocator active/resident giữ cao: retention/fragmentation.
- Allocator trả page cho OS, RSS giảm: release đã phản ánh xuống OS.
- RSS tăng nhưng live allocation ổn định: xem mappings, page cache và accounting.

### 15.3. Dùng allocator statistics nếu có

Một số allocator expose các số như allocated, active, resident, mapped hoặc retained. Semantics khác nhau theo allocator/version.

Không so sánh tên metric giữa hai allocator mà không đọc tài liệu. Nếu allocator không expose stats, có thể cần native profiler hoặc thử nghiệm controlled allocation/free trên staging.

### 15.4. Không ép process trả memory bằng cách tùy tiện

Không gọi API allocator-specific hoặc thay allocator trên production chỉ để làm RSS giảm trước khi hiểu nguyên nhân. Một số allocator giữ memory để tăng hiệu năng tái sử dụng. Thay đổi có thể làm fragmentation hoặc latency xấu hơn.

## 16. Rủi ro và giới hạn của phép đo

### 16.1. Temporal skew

Heap, NMT, RSS và cgroup files được đọc tuần tự. Trong lúc thu thập, process vẫn cấp phát và free memory. Ghi timestamp và duration cho mỗi nhóm.

### 16.2. NMT overhead

NMT thay đổi chi phí runtime. Nếu so sánh process bật NMT với process tắt NMT, phải ghi rõ đây là hai cấu hình khác nhau. Dùng cùng mode trong benchmark.

### 16.3. Attach và permissions

jcmd attach có thể thất bại do user khác, container namespace, disabled attach mechanism, PID namespace hoặc runtime configuration. Chạy dưới đúng user/process namespace và kiểm tra command support.

### 16.4. Snapshot không nguyên tử

Không có một thao tác chuẩn lấy đồng thời heap, NMT, RSS, PSS và cgroup memory. Dùng cửa sổ thu thập ngắn, timestamp và repeated samples để giảm sai lệch.

### 16.5. Counter và gauges

Heap usage/RSS là gauges; NMT diff là chênh lệch giữa baseline và hiện tại; GC count hoặc class total loaded là counters. Không diễn giải chúng cùng một cách.

### 16.6. Process restart

Khi process restart, PID có thể được tái sử dụng, NMT baseline mất và counters reset. Gắn process start time/uptime vào từng sample.

### 16.7. Kernel và cgroup version

smaps, smaps_rollup và cgroup fields phụ thuộc kernel/version. Container runtime có thể mount cgroup ở đường dẫn khác. Kiểm tra schema thực tế trước khi viết automation.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Heap ổn định nghĩa process memory ổn định | Native, mapped và thread memory vẫn có thể tăng |
| NMT committed bằng RSS | Hai metric có semantics khác nhau |
| NMT reserved là memory đã dùng | Reserved chủ yếu là address space |
| NMT bao phủ mọi JNI allocation | Native code ngoài HotSpot có thể không được theo dõi |
| RSS tăng là chắc chắn có leak | Có thể do page cache, mappings hoặc allocator retention |
| RSS không giảm sau free nghĩa leak | Allocator có thể giữ page để tái sử dụng |
| Xmx là giới hạn memory process | Process có nhiều vùng native ngoài heap |
| Heap dump giải thích mọi RSS growth | Heap dump không bao phủ mọi native/OS allocation |
| Thread stack reserved đều resident | Stack pages chỉ resident theo mức truy cập |
| NMT total diff đủ kết luận | Cần category diff và đối chiếu OS |
| cgroup memory.current bằng process RSS | Cgroup có thể tính thêm file/kernel memory và process khác |
| BufferPoolMXBean đo mọi direct/native memory | Nó chỉ expose các buffer pool được runtime theo dõi |
| Một snapshot đủ xác định nguyên nhân | Cần baseline, diff và nhiều mẫu theo timeline |
| NMT không tăng nghĩa không có native leak | Leak có thể nằm ngoài phạm vi NMT |

## 18. Checklist điều tra RSS tăng nhưng heap ổn định

- Đã xác minh đúng PID, process start time và container chưa?
- Heap used được so sánh ở cùng phase, đặc biệt sau collection tự nhiên chưa?
- Heap committed và max có được ghi riêng không?
- NMT đã được bật từ startup với mode phù hợp chưa?
- Đã tạo baseline NMT sau warm-up chưa?
- Đã lấy summary diff theo category chưa?
- Có category Thread, Class, Code, GC hoặc Internal tăng không?
- Đã kiểm tra BufferPoolMXBean chưa?
- Đã kiểm tra thread count và thread lifecycle chưa?
- Đã kiểm tra class loading, Metaspace và Code Cache chưa?
- Đã đọc RSS/PSS và smaps_rollup chưa?
- Anonymous RSS và file-backed RSS đã được phân biệt chưa?
- Đã kiểm tra cgroup memory.current/stat/events chưa?
- Có native library/JNI/allocator ngoài phạm vi NMT không?
- Có mapped files, page cache hoặc shared memory không?
- Workload, concurrency và warm-up giữa các lần đo có tương đương không?
- Có snapshot sau drain/cooldown để phân biệt growth với retention không?
- Kết luận có nêu phần memory chưa quan sát được không?

## Ghi nhớ

Khi RSS tăng mà heap ổn định, hãy đối chiếu ba lớp dữ liệu: heap metrics, NMT và OS/container metrics. Heap used chỉ mô tả object memory trong heap; NMT reserved/committed mô tả các vùng HotSpot theo dõi; RSS/PSS mô tả resident pages theo accounting của hệ điều hành. Chúng không thể thay thế hoặc cộng trực tiếp cho nhau. Bật NMT từ startup, lấy baseline sau warm-up, đọc summary/detail diff theo category và so sánh với thread count, Metaspace, Code Cache cùng BufferPoolMXBean. Nếu NMT không giải thích RSS, phân rã smaps thành anonymous và file-backed mappings, kiểm tra cgroup memory.stat, JNI/native libraries và allocator statistics. Lặp lại cùng workload, ghi timestamp và quan sát sau cleanup để phân biệt leak với cache, allocator retention hoặc plateau hợp lệ. NMT không theo dõi đầy đủ mọi native allocation; vì vậy, NMT không tăng không chứng minh process không có native leak. Kết luận tốt phải chỉ ra category đã tăng, bằng chứng OS tương ứng và giới hạn của những vùng chưa đo được.

