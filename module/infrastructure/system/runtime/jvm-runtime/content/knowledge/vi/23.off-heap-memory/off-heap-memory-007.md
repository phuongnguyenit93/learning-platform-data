# Giới hạn của NMT đối với thư viện native và các vùng không được theo dõi

Native Memory Tracking (NMT) là công cụ chẩn đoán của HotSpot dùng để theo dõi một phần bộ nhớ native mà chính JVM quản lý. NMT rất hữu ích khi cần biết các nhóm như thread, class metadata, code cache, GC hoặc internal runtime đang reserve và commit bao nhiêu bộ nhớ. Tuy nhiên, NMT không phải bộ đếm toàn diện cho mọi allocation trong tiến trình. Thư viện JNI, thư viện C/C++ bên thứ ba, một số phần của JDK class libraries, allocator riêng và các vùng do hệ điều hành quản lý có thể không xuất hiện đầy đủ trong báo cáo NMT.

Vì vậy, số liệu NMT không thể thay thế RSS/PSS, cgroup memory, số liệu direct buffer hoặc profiler native. Một tiến trình có thể có NMT gần như ổn định nhưng RSS vẫn tăng vì thư viện native cấp phát bằng malloc và không giải phóng. Ngược lại, NMT có thể báo một vùng nhớ đã commit lớn trong khi phần lớn vùng đó chưa resident trong RAM. Muốn giải thích memory footprint, cần hiểu NMT đo gì, bỏ sót gì và ghép nó với các góc nhìn khác.

Bài học thuộc chương Bộ nhớ ngoài heap của module RUNTIME_JVM_RUNTIME. Nội dung trình bày phạm vi và giới hạn của NMT, cách đọc reserved/committed, cách bật summary/detail, dùng baseline và diff, đối chiếu với OS/container metrics, theo dõi direct buffer và lựa chọn native allocation profiler khi cần.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích NMT theo dõi phần native memory nào của HotSpot.
- Nhận diện các allocation của JNI/native library và JDK class library có thể nằm ngoài phạm vi NMT.
- Phân biệt reserved, committed và resident memory.
- Bật NMT đúng thời điểm và chọn summary hoặc detail phù hợp.
- Dùng baseline, summary.diff và detail.diff để tìm nhóm memory tăng.
- Đối chiếu NMT với RSS, PSS, cgroup memory và memory mapping.
- Đo direct/mapped buffer bằng BufferPoolMXBean.
- Chọn profiler phù hợp để điều tra malloc/new và allocator riêng.
- Nhận diện các trường hợp NMT không tăng nhưng memory tiến trình vẫn tăng.
- Viết báo cáo có giới hạn kết luận rõ ràng.

## 1. NMT giải quyết câu hỏi nào?

Một tiến trình Java sử dụng nhiều vùng nhớ ngoài Java object heap. HotSpot có thể cấp phát native memory cho thread stacks, class metadata, code cache, cấu trúc GC, compiler, runtime và các thành phần nội bộ khác. Khi các nhóm này tăng bất thường, NMT giúp trả lời:

- Nhóm bộ nhớ native nào của HotSpot đang tăng?
- JVM đã reserve bao nhiêu không gian địa chỉ?
- Trong phần đã reserve, bao nhiêu đã được commit?
- Sau một giai đoạn tải, nhóm nào tăng so với baseline?
- Các call site HotSpot nào chịu trách nhiệm cho một phần allocation, nếu chạy detail mode?

NMT được thiết kế để quan sát các allocation mà HotSpot instrument và theo dõi. Nó không phải công cụ quan sát mọi byte mà kernel tính cho process.

### 1.1. NMT không phải tổng bộ nhớ của tiến trình

Memory footprint của một JVM process có thể gồm:

- Java heap.
- Metaspace và class metadata.
- JIT code cache.
- Thread stacks và cấu trúc native thread.
- Cấu trúc nội bộ của GC và JVM.
- Direct byte buffers.
- JNI/native library allocations.
- Native allocator metadata và fragmentation.
- Memory-mapped files và shared mappings.
- Shared libraries và các trang memory dùng chung.
- Page cache hoặc memory khác được cgroup tính theo chính sách kernel.

NMT cung cấp một phần bản đồ các allocation nội bộ của HotSpot. Những vùng khác cần được quan sát bằng API JVM, profiler native và công cụ hệ điều hành.

### 1.2. Vì sao phải biết giới hạn trước khi kết luận?

Giả sử NMT báo committed memory gần như không đổi, nhưng RSS tăng đều theo mỗi batch request. Nếu kết luận “JVM không leak native memory” chỉ dựa trên NMT, ta có thể bỏ sót một thư viện JNI đang malloc buffer và không free. NMT không báo tăng vì allocation đó không đi qua cơ chế tracking của HotSpot.

Ngược lại, nếu NMT báo reserved tăng, điều đó chưa chứng minh process đã chiếm lượng RAM vật lý tương ứng. Reserved address space và resident pages là hai khái niệm khác nhau.

## 2. NMT theo dõi gì?

NMT theo dõi một số nhóm bộ nhớ do HotSpot quản lý. Báo cáo có thể hiển thị các category như:

| Category thường gặp | Nội dung khái quát |
|---|---|
| Java Heap | Vùng địa chỉ heap mà JVM quản lý; mức sử dụng object cần xem thêm bằng heap metrics |
| Class | Class metadata và một số cấu trúc liên quan class |
| Thread | Native thread stacks và một số cấu trúc phục vụ thread |
| Code | Code cache và vùng liên quan mã máy đã biên dịch |
| GC | Cấu trúc native phục vụ garbage collector |
| Compiler | Bộ nhớ phục vụ compiler/JIT |
| Internal | Cấu trúc nội bộ của HotSpot |
| Symbol | Symbol table và dữ liệu symbol |
| NMT | Bộ nhớ phục vụ chính NMT |
| Arena Chunk | Các arena/chunk được HotSpot quản lý |
| Module, Safepoint, Synchronization, Serviceability | Các cấu trúc runtime thuộc nhóm tương ứng |

Tên category và mức chi tiết có thể khác theo JDK vendor/version. Hãy xem output của đúng JVM đang chạy thay vì giả định mọi phiên bản đều có danh sách giống hệt.

### 2.1. Category là nhóm của HotSpot, không phải tên mọi thư viện

Nếu một thư viện native tự gọi malloc, category đó không tự động xuất hiện trong NMT chỉ vì thư viện được nạp vào JVM. NMT không tự động instrument mọi lệnh malloc/new trong process.

Một số allocation do thư viện JDK thực hiện cũng có thể nằm ngoài phạm vi NMT. Việc một thành phần thuộc JDK không đồng nghĩa mọi allocation của thành phần đó đều được NMT ghi nhận.

### 2.2. NMT không phải heap profiler

NMT không cho biết object Java nào đang giữ heap sống, object nào tạo allocation rate cao hoặc đường tham chiếu nào gây retention. Các câu hỏi đó cần GC logs, heap histogram, heap dump, JFR hoặc profiler Java.

### 2.3. NMT không phải allocator profiler

NMT không cung cấp đầy đủ stack allocation cho mọi malloc/new trong thư viện C/C++ bên thứ ba. Khi nghi ngờ native leak ngoài HotSpot, cần dùng công cụ instrument allocator, native heap profiler hoặc OS memory mapping analysis.

## 3. Những vùng và allocation có thể không được NMT theo dõi

Phần này là giới hạn quan trọng nhất khi đọc báo cáo.

### 3.1. Allocation của thư viện JNI và thư viện bên thứ ba

Một thư viện C/C++ có thể cấp phát:

~~~c
void *buffer = malloc(size);
if (buffer == NULL) {
    return ERROR_NO_MEMORY;
}

/* Dùng buffer trong native operation. */

/* Nếu bỏ quên free(buffer), allocation bị giữ lại. */
~~~

Nếu allocation này được quản lý trực tiếp bởi allocator của thư viện và không đi qua cơ chế tracking của HotSpot, NMT không báo chính xác lượng memory đó. Cùng giới hạn áp dụng với new/delete, allocator tùy chỉnh, arena riêng hoặc thư viện nhúng allocator riêng.

Các nguồn thường gặp:

- JNI wrapper tự viết.
- Thư viện nén, mã hóa, xử lý ảnh/âm thanh.
- Driver hoặc SDK của thiết bị.
- Database client native.
- Network library native.
- Thư viện dùng jemalloc, tcmalloc hoặc allocator riêng.

### 3.2. Allocation của JDK class libraries

NMT tập trung vào HotSpot VM internal memory. Một số allocation do Java/JDK class libraries thực hiện, kể cả khi chúng dùng native memory bên dưới, có thể không được NMT theo dõi đầy đủ.

Ví dụ cần kiểm tra riêng là direct buffer và mapped buffer. Các đối tượng ByteBuffer ở Java heap có thể chỉ là wrapper; vùng dữ liệu backing có thể nằm ngoài heap. BufferPoolMXBean cung cấp số liệu cho các pool buffer mà JVM công bố.

### 3.3. Direct ByteBuffer

ByteBuffer.allocateDirect có thể cấp phát vùng dữ liệu ngoài heap. Không nên giả định NMT phản ánh đầy đủ mọi byte direct buffer của ứng dụng. Dùng BufferPoolMXBean để quan sát count, totalCapacity và memoryUsed của các buffer pool như direct và mapped nếu JVM cung cấp.

### 3.4. Memory-mapped files

Memory mapping ánh xạ file vào không gian địa chỉ process. Vùng mapping có thể có reserved address range lớn nhưng chỉ một phần trang được resident. OS có thể tính resident pages, shared pages và file-backed pages theo cách khác với NMT.

Dùng /proc maps, smaps, pmap hoặc công cụ tương đương để xem mapping. Với mapped buffer, kiểm tra thêm BufferPoolMXBean.

### 3.5. Native allocator metadata và fragmentation

Allocator của libc hoặc allocator riêng có thể giữ arena, metadata và free chunks để tái sử dụng thay vì trả ngay các trang về OS. Vì vậy:

- Ứng dụng có thể free object native nhưng RSS không giảm ngay.
- Allocator fragmentation có thể khiến RSS cao hơn tổng payload đang dùng.
- NMT không nhất thiết giải thích được phần overhead của allocator bên ngoài HotSpot.

Không kết luận memory leak chỉ vì RSS không giảm ngay sau một đợt tải. Cần quan sát xu hướng, live allocation và hành vi allocator.

### 3.6. Shared libraries và shared pages

Các trang của thư viện native đã nạp có thể được chia sẻ giữa nhiều process. RSS của từng process có thể tính cả trang dùng chung, trong khi PSS phân bổ chi phí theo tỷ lệ. NMT không phải công cụ phân tích shared-page accounting.

## 4. Reserved, committed và resident là ba khái niệm khác nhau

Một lỗi diễn giải phổ biến là coi NMT committed bằng RSS. Chúng đo những khía cạnh khác nhau.

### 4.1. Reserved

Reserved là không gian địa chỉ ảo JVM đã đặt trước cho một mục đích. Việc reserve không có nghĩa toàn bộ vùng đó đang chiếm RAM vật lý.

Một heap có thể reserve một vùng địa chỉ lớn để JVM có không gian mở rộng, trong khi chỉ một phần được commit hoặc resident.

### 4.2. Committed

Committed là phần vùng nhớ mà JVM đã commit theo cơ chế quản lý memory của runtime. Committed thường là một chỉ báo quan trọng hơn reserved khi xem mức cấp phát của JVM, nhưng vẫn không đồng nhất với resident set của OS.

Trang committed có thể chưa được truy cập hoặc chưa resident. Việc commit, page fault, page residency và cách kernel accounting phụ thuộc OS và implementation.

### 4.3. Resident memory

Resident Set Size (RSS) là số trang của process hiện đang resident trong RAM theo cách OS báo cáo. RSS có thể bao gồm:

- Trang heap Java đang resident.
- Trang native memory.
- Thread stacks đã được chạm tới.
- Shared library pages.
- File-backed mappings đang resident.
- Các vùng khác của process.

Proportional Set Size (PSS), nếu OS cung cấp, phân bổ chi phí shared pages giữa các process. RSS và PSS là góc nhìn của OS, không phải category của NMT.

### 4.4. Bảng phân biệt

| Số liệu | Trả lời câu hỏi | Không thể suy ra trực tiếp |
|---|---|---|
| NMT reserved | JVM đã reserve bao nhiêu virtual address space cho category? | Bao nhiêu RAM vật lý đang dùng |
| NMT committed | JVM đã commit bao nhiêu cho category? | RSS chính xác của category |
| RSS | Bao nhiêu trang của process đang resident? | Object nào giữ memory hoặc allocation stack nào tạo ra nó |
| PSS | Chi phí resident, có phân bổ shared pages | Phân loại theo category JVM |
| cgroup memory.current | Cgroup đang bị tính bao nhiêu memory theo kernel | Chỉ riêng memory của Java heap |
| Heap used | Java object heap đang dùng bao nhiêu | Native allocations và toàn bộ RSS |

Không cộng NMT committed với RSS hoặc cgroup memory. Đây là các góc nhìn có phần chồng lấn, không phải các khoản độc lập.

## 5. Bật NMT đúng cách

NMT mặc định thường ở trạng thái off. Cần bật khi JVM khởi chạy bằng JVM option.

### 5.1. Summary mode

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
~~~

Summary mode theo dõi theo category và cung cấp thống kê tổng hợp. Đây thường là lựa chọn ban đầu khi cần quan sát memory footprint của HotSpot với chi phí thấp hơn detail mode.

### 5.2. Detail mode

~~~bash
java -XX:NativeMemoryTracking=detail -jar application.jar
~~~

Detail mode ghi nhận thêm thông tin call site/địa chỉ ảo cho các allocation mà NMT theo dõi. Nó hữu ích khi cần lần sâu category tăng đến vị trí cấp phát của HotSpot.

Detail mode có overhead về CPU và memory lớn hơn summary mode. Chỉ bật khi cần điều tra chi tiết và đánh giá tác động trên môi trường phù hợp.

### 5.3. Không thể bật NMT đầy đủ sau khi process đã chạy

NMT phải được bật từ startup. Nếu JVM đang chạy với NMT off, không thể yêu cầu jcmd bắt đầu tracking hồi tố cho các allocation đã xảy ra.

Nếu cần điều tra một service hiện chưa bật NMT:

1. Thu thập RSS/PSS, cgroup, BufferPoolMXBean và các bằng chứng sẵn có.
2. Lên kế hoạch restart có kiểm soát với NMT summary hoặc detail.
3. So sánh cùng workload trước và sau khi bật để hiểu overhead.
4. Không coi lần chạy mới là bằng chứng hoàn hảo về allocation lịch sử.

### 5.4. Xác nhận trạng thái

Có thể xem VM flags:

~~~bash
jcmd <pid> VM.flags -all
~~~

Hoặc kiểm tra trực tiếp:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Nếu NMT chưa được bật, lệnh có thể thông báo tracking không khả dụng. Hãy giữ nguyên thông báo đó trong báo cáo; đừng diễn giải thành số liệu bằng 0.

## 6. Đọc báo cáo NMT

Lệnh cơ bản:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Có thể chọn đơn vị:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

Output thường có tổng reserved/committed và bảng category. Cấu trúc chính xác tùy JDK.

### 6.1. Đọc total trước, category sau

Khi đọc:

1. Xem tổng reserved và committed.
2. Tìm category có committed lớn.
3. So sánh category với mục đích workload.
4. Xem số lượng thread, class, code cache và GC behavior để giải thích thay đổi.
5. Chuyển sang detail nếu summary không đủ để tìm call site.

Không mặc định category lớn là leak. Ví dụ Thread có committed cao có thể là hệ quả của số platform thread lớn; Code có thể tăng sau warmup khi JIT compile nhiều method.

### 6.2. Reserved không phải allocation đang hoạt động

Một category có reserved lớn nhưng committed nhỏ có thể chỉ đang giữ không gian địa chỉ để dùng về sau. Hãy kiểm tra committed, RSS và xu hướng theo thời gian trước khi kết luận.

### 6.3. Category không giải thích nguyên nhân nghiệp vụ

NMT có thể cho thấy Thread tăng, nhưng không tự nói thread nào được tạo bởi request hoặc component nào. Cần ghép với thread dump, thread names, application metrics và code tạo thread.

## 7. Baseline và diff để tìm xu hướng

Một snapshot đơn lẻ cho biết trạng thái hiện tại. Để tìm nhóm tăng theo thời gian, dùng baseline và diff.

### 7.1. Quy trình cơ bản

Sau khi ứng dụng khởi động và warmup ổn định, tạo baseline:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Sau một khoảng workload:

~~~bash
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Nếu chạy detail mode:

~~~bash
jcmd <pid> VM.native_memory detail.diff scale=MB
~~~

Diff thể hiện thay đổi so với baseline gần nhất. Cần ghi timestamp, workload và trạng thái ứng dụng tại mỗi lần lấy.

### 7.2. Chọn baseline có ý nghĩa

Không nhất thiết tạo baseline ngay khi process vừa start. Startup có thể còn:

- Class loading và JIT warmup.
- Tạo thread pool.
- Khởi tạo connection pool.
- Nạp thư viện native.
- Khởi tạo cache.

Nếu muốn tìm memory tăng trong steady state, hãy chờ warmup hoàn tất rồi mới tạo baseline.

### 7.3. Lặp lại workload

Để phân biệt tăng trưởng bình thường với leak:

1. Ghi baseline sau warmup.
2. Chạy một batch workload có kích thước xác định.
3. Chụp NMT diff và OS metrics.
4. Đưa hệ thống về trạng thái idle.
5. Lặp lại batch tương tự.
6. So sánh delta qua nhiều chu kỳ.

Nếu cùng một category tăng thêm gần như tuyến tính sau mỗi batch và không ổn định khi idle, đó là dấu hiệu cần điều tra. Tuy nhiên, NMT chỉ phát hiện phần allocation thuộc phạm vi tracking.

### 7.4. Diff không phải phép đo chính xác lượng leak

Diff phụ thuộc baseline và các allocation/free trong khoảng đo. Một category tăng có thể do cache hoặc runtime warmup hợp lệ. Một category không tăng không loại trừ leak ngoài NMT.

Ghi rõ:

- Baseline được lấy khi nào?
- Process có cùng PID không?
- Workload có tương đương không?
- Có thay đổi heap, thread count hoặc class loading không?
- NMT mode là summary hay detail?

## 8. Dùng detail mode để tìm call site HotSpot

Nếu summary cho thấy category tăng bất thường và detail mode đã bật từ startup, lấy:

~~~bash
jcmd <pid> VM.native_memory detail
~~~

Detail output có thể chứa call site, vùng địa chỉ và thông tin allocation cho những phần NMT theo dõi. Dùng detail.diff để so sánh với baseline.

### 8.1. Khi nào detail hữu ích?

- Category Internal tăng mà chưa rõ nhóm con.
- Thread-related native memory tăng và cần kiểm tra nguồn HotSpot allocation.
- Một số arena/chunk tăng bất thường.
- Cần lần allocation tới call site của runtime.

### 8.2. Khi nào detail không giải quyết được?

Nếu thư viện JNI tự gọi malloc và allocation không được HotSpot instrument, detail mode cũng không thể tạo call stack cho allocation đó. Tăng mức chi tiết NMT không mở rộng phạm vi theo dõi sang mọi thư viện native.

Đây là giới hạn quan trọng: detail mode làm rõ hơn các allocation NMT đã thấy, chứ không biến NMT thành native heap profiler toàn tiến trình.

## 9. Đối chiếu NMT với số liệu hệ điều hành

Khi NMT không giải thích được RSS hoặc container memory, chuyển sang OS accounting.

### 9.1. Linux: status và smaps

Xem trạng thái process:

~~~bash
cat /proc/<pid>/status
~~~

Các trường hữu ích gồm VmSize, VmRSS, VmPeak và Threads. Tên trường và độ chính xác phụ thuộc kernel.

Xem tổng mapping:

~~~bash
cat /proc/<pid>/smaps_rollup
~~~

smaps_rollup có thể cung cấp RSS, PSS, private/shared clean/dirty và các thống kê khác. Để xem từng mapping:

~~~bash
cat /proc/<pid>/smaps
pmap -x <pid>
~~~

### 9.2. Linux: cgroup

Với cgroup v2, các file thường gặp:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

memory.current phản ánh memory được tính cho cgroup theo kernel. memory.stat phân loại một số thành phần như anonymous/file/kernel tùy kernel. Đây không phải số đo riêng cho Java heap.

Container có thể tính cả memory của tiến trình khác trong cùng cgroup, file-backed pages hoặc một số loại kernel memory. Hãy xác định đúng cgroup path và namespace trước khi đối chiếu.

### 9.3. macOS

Có thể dùng vmmap để xem vùng memory mapping của process và các công cụ hệ thống để theo dõi resident memory. Cấu trúc output và semantics khác Linux; không so sánh trực tiếp tên category giữa hai hệ điều hành.

### 9.4. Windows

Process Explorer, Performance Monitor và VMMap có thể giúp quan sát:

- Working Set.
- Private Bytes.
- Commit Size.
- Virtual Size.
- Memory mapped regions.
- DLL/module mappings.

Working Set là góc nhìn trang resident; Private Bytes/Commit Size có semantics khác. Không dùng một metric Windows như thể nó tương đương trực tiếp với NMT committed.

### 9.5. Đối chiếu theo timeline

Đừng so sánh một lần NMT ở thời điểm A với RSS ở thời điểm B. Hãy lấy cùng cửa sổ thời gian:

| Thời điểm | NMT committed | Heap used | RSS/PSS | cgroup memory | Direct buffer |
|---|---:|---:|---:|---:|---:|
| Sau warmup | Mốc A | Mốc A | Mốc A | Mốc A | Mốc A |
| Sau batch 1 | Mốc B | Mốc B | Mốc B | Mốc B | Mốc B |
| Sau idle | Mốc C | Mốc C | Mốc C | Mốc C | Mốc C |
| Sau batch 2 | Mốc D | Mốc D | Mốc D | Mốc D | Mốc D |

Mục tiêu là xác định metric nào tăng, metric nào ổn định và sự khác biệt bắt đầu từ giai đoạn nào.

## 10. Theo dõi direct và mapped buffer

JDK cung cấp BufferPoolMXBean để quan sát các buffer pool được JVM công bố.

Ví dụ Java:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public class BufferPoolReport {
    public static void printPools() {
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

Các giá trị:

- count: số buffer trong pool.
- totalCapacity: tổng capacity được báo cáo.
- memoryUsed: lượng memory mà pool báo đang dùng.

Pool phổ biến có tên direct và mapped, nhưng danh sách phụ thuộc JVM.

### 10.1. BufferPoolMXBean không thay thế NMT

BufferPoolMXBean cung cấp góc nhìn theo buffer pool. NMT cung cấp góc nhìn theo HotSpot native memory category. OS metrics cung cấp resident/commit accounting. Các nguồn này có thể bổ sung cho nhau nhưng không nên cộng số liệu nếu chúng phản ánh cùng một vùng memory.

### 10.2. Direct buffer retention

Direct buffer có Java wrapper object và backing memory ngoài heap. Nếu ứng dụng giữ wrapper sống, backing memory có thể tiếp tục được giữ. Nếu số direct buffer tăng nhưng heap object count không dễ nhận ra, hãy xem BufferPoolMXBean cùng heap dump và code quản lý buffer.

### 10.3. Mapped buffer

MappedByteBuffer liên kết với vùng file mapping. Memory usage có thể phụ thuộc số trang được chạm tới, file size và OS behavior. BufferPoolMXBean, OS mapping và file metrics cần được đọc cùng nhau.

## 11. Công cụ điều tra allocation ngoài NMT

Khi RSS tăng nhưng NMT không giải thích được, cần một công cụ nhìn allocation native ngoài HotSpot.

### 11.1. Native heap profiler

Một số lựa chọn tùy nền tảng và allocator:

| Công cụ | Mục đích | Lưu ý |
|---|---|---|
| heaptrack | Theo dõi native heap allocation/free trên Linux | Cần chạy hoặc attach theo cách công cụ hỗ trợ; có overhead |
| Valgrind Massif | Phân tích heap usage theo thời gian | Chậm đáng kể, phù hợp lab hoặc tái hiện |
| jemalloc profiling | Profile allocation nếu ứng dụng dùng jemalloc | Cần bật và cấu hình profiling trong allocator |
| gperftools heap profiler | Theo dõi heap allocation trong ứng dụng tương thích | Cần tích hợp đúng allocator/runtime |
| tcmalloc tools | Phân tích allocation nếu process dùng tcmalloc | Không áp dụng cho allocator khác |
| AddressSanitizer | Phát hiện một số lỗi memory safety | Chủ yếu tìm lỗi như use-after-free/overflow; không phải công cụ đo mọi leak production |

Chọn profiler phù hợp với allocator mà thư viện thực sự dùng. Nếu thư viện gọi malloc của libc nhưng process được preload allocator khác, phải xác nhận mọi allocation đi qua allocator được profile.

### 11.2. Kiểm tra allocation/free trong source

Với JNI library do đội phát triển sở hữu, tìm các cặp:

- malloc/free.
- calloc/free.
- realloc/free.
- new/delete.
- new[]/delete[].
- API create/destroy của thư viện.
- Handle acquisition/release.

Mỗi đường lỗi, timeout và cancellation phải giải phóng tài nguyên đã cấp phát. Dùng RAII trong C++ để giảm nguy cơ quên cleanup.

### 11.3. Native library không có source

Nếu không có source:

- Kiểm tra tài liệu ownership và API release.
- Ghi lại số handle/buffer được tạo và hủy nếu API cho phép.
- Profile allocator trong môi trường tái hiện.
- So sánh RSS/PSS qua nhiều chu kỳ workload.
- Kiểm tra phiên bản thư viện và known issue từ vendor.
- Cô lập thư viện trong process riêng nếu cần giới hạn tác động.

## 12. JFR, GC log và heap dump hỗ trợ ra sao?

NMT không làm mọi công việc chẩn đoán memory. Các công cụ JVM khác trả lời những câu hỏi khác nhau.

| Công cụ | Câu hỏi chính | Giới hạn |
|---|---|---|
| NMT | Nhóm native memory HotSpot nào tăng? | Không bao phủ mọi native allocation |
| GC log | Heap/GC thay đổi ra sao theo thời gian? | Không phân loại toàn bộ native memory |
| Heap dump | Object nào đang sống và được giữ bởi root nào? | Không chứa đầy đủ native malloc của thư viện |
| JFR | Allocation, GC, thread và một số event runtime diễn ra khi nào? | Không phải native allocator profiler tổng quát |
| BufferPoolMXBean | Direct/mapped buffer pool đang dùng bao nhiêu? | Chỉ các pool được JVM công bố |
| OS metrics | Process/cgroup đang resident hoặc commit bao nhiêu? | Không cho biết Java object graph |
| Native profiler | Native allocation/free nào tạo ra footprint? | Cần cấu hình, symbol và có overhead |

### 12.1. GC log

GC log giúp biết heap used, heap committed, pause và xu hướng live set. Nếu heap ổn định nhưng RSS tăng, hãy mở rộng điều tra sang native memory.

### 12.2. Heap dump

Heap dump giúp tìm object Java giữ direct buffer wrapper, callback, class loader hoặc native handle wrapper. Nó không tự cho biết toàn bộ backing allocation do native library quản lý.

### 12.3. JFR

JFR có thể giúp đặt allocation/GC/thread event lên timeline. Nó bổ sung bối cảnh runtime nhưng không thể thay thế profiler native khi cần xác định một malloc cụ thể trong thư viện bên thứ ba.

## 13. Tình huống 1: NMT ổn định nhưng RSS tăng

Một service xử lý ảnh gọi thư viện C++ qua JNI. Sau mỗi batch, RSS tăng khoảng vài chục MiB. Heap used sau GC gần như ổn định và NMT committed cũng không thay đổi đáng kể.

### 13.1. Giả thuyết

Thư viện ảnh có thể cấp phát buffer native bằng allocator riêng và không giải phóng ở một nhánh lỗi. Allocation nằm ngoài phạm vi NMT.

### 13.2. Bằng chứng cần lấy

1. NMT summary và diff sau warmup.
2. Heap used và GC log.
3. BufferPoolMXBean.
4. RSS/PSS và smaps.
5. Native allocation profile trong môi trường tái hiện.
6. Số lượng native image handle/buffer được tạo và hủy.

### 13.3. Cách kết luận

Nếu NMT, heap và direct buffer ổn định nhưng RSS tăng theo số lần xử lý, native allocator profile cho thấy allocation không có free tương ứng, giả thuyết leak native được củng cố.

Nếu profiler cho thấy allocation đã được free nhưng RSS không giảm, hãy kiểm tra allocator arena retention và fragmentation trước khi kết luận leak.

## 14. Tình huống 2: NMT category Thread tăng

Một service tăng số platform thread theo thời gian. NMT cho thấy category Thread committed tăng cùng với số thread.

### 14.1. Giả thuyết

Thread được tạo liên tục nhưng không kết thúc, hoặc pool được cấu hình không giới hạn. Native stack và cấu trúc thread làm tăng footprint.

### 14.2. Bằng chứng

- NMT summary/detail diff.
- jcmd Thread.print.
- Thread count từ JVM metrics.
- /proc/<pid>/status hoặc OS thread list.
- Code tạo thread và lifecycle executor.

### 14.3. Kết luận

Nếu thread count tăng tương ứng với NMT Thread và không giảm sau khi workload kết thúc, cần điều tra thread lifecycle. Nếu thread count ổn định nhưng RSS tăng, có thể có một nguồn memory khác.

## 15. Tình huống 3: Reserved lớn nhưng RSS thấp

Một category báo reserved lớn. Người vận hành cho rằng process sắp dùng hết RAM.

Điều cần kiểm tra:

- Committed có tăng tương ứng không?
- RSS/PSS có tăng không?
- Virtual address space có đủ trên kiến trúc đang chạy không?
- Vùng đó có được reserve để JVM mở rộng heap hoặc mapping không?

Reserved lớn không đồng nghĩa RAM đã được sử dụng. Đánh giá memory pressure bằng committed, resident, cgroup limits và xu hướng theo thời gian.

## 16. Quy trình điều tra NMT có hệ thống

### Bước 1: Xác định phạm vi

Ghi JDK vendor/version, OS, kiến trúc, container limit, JVM flags, process ID và native libraries đã nạp.

### Bước 2: Xác định metric đang tăng

Phân biệt:

- Heap used.
- NMT committed.
- RSS/PSS.
- cgroup memory.
- Direct/mapped buffer memory.
- Thread count.

Không gọi tất cả các metric này là “native memory” rồi gộp lại.

### Bước 3: Kiểm tra NMT mode

Xác nhận NMT đã bật từ startup và đang ở summary hay detail. Nếu off, ghi nhận giới hạn và lên kế hoạch cho lần chạy kế tiếp.

### Bước 4: Tạo baseline sau warmup

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Ghi timestamp, workload state và metrics OS cùng thời điểm.

### Bước 5: Chạy workload có thể lặp lại

Chọn batch có số request, payload, concurrency và thời lượng cố định. Sau mỗi batch, chụp NMT diff, heap, buffer pool và OS memory.

### Bước 6: Đọc category tăng

Nếu category NMT tăng, dùng detail mode trong lần chạy phù hợp để tìm call site HotSpot. Nếu NMT ổn định nhưng RSS tăng, mở rộng sang native allocator, direct buffers và mappings.

### Bước 7: Profile ngoài HotSpot

Chọn heaptrack, Massif, allocator profiling hoặc công cụ OS phù hợp. Kiểm tra đúng allocator và symbol; ghi nhận overhead của công cụ.

### Bước 8: Kiểm chứng giả thuyết

Sửa hoặc tắt thành phần nghi ngờ trong môi trường lab, chạy lại cùng workload và so sánh xu hướng. Một lần RSS giảm không đủ chứng minh nguyên nhân nếu workload hoặc cache state thay đổi.

### Bước 9: Báo cáo

Ghi metric nào tăng, nguồn nào giải thích được, phần nào vẫn chưa quan sát được và giới hạn kết luận.

## 17. Mẫu bảng đối chiếu memory

Có thể dùng bảng sau trong mỗi lần thử:

| Snapshot | NMT reserved | NMT committed | Heap used | Direct memory | RSS | PSS | cgroup current |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sau warmup | | | | | | | |
| Sau batch 1 | | | | | | | |
| Sau idle 1 | | | | | | | |
| Sau batch 2 | | | | | | | |
| Sau idle 2 | | | | | | | |

Ghi đơn vị rõ ràng, ví dụ MiB hoặc MB, và dùng cùng đơn vị trong toàn bộ báo cáo. Nếu một metric không có sẵn, ghi N/A thay vì tự suy ra.

### 17.1. Ví dụ cách diễn giải

Giả sử sau mỗi batch:

- NMT committed gần như ổn định.
- Heap used sau GC ổn định.
- Direct buffer memory ổn định.
- RSS tăng đều.

Kết luận hợp lý là các nguồn đã đo chưa giải thích được RSS growth. Bước tiếp theo là profile native allocations và xem memory mappings. Chưa đủ bằng chứng để kết luận chính xác thư viện nào leak.

Nếu NMT category Thread tăng đồng thời với thread count, có cơ sở điều tra thread lifecycle. Nếu NMT category Code tăng trong warmup rồi ổn định, đó có thể là JIT/code cache growth bình thường.

## 18. Những sai lầm thường gặp

1. **“NMT đo toàn bộ native memory.”** Không đúng. NMT tập trung vào allocation nội bộ HotSpot mà nó theo dõi.
2. **“NMT không tăng nghĩa là không có native leak.”** Không đúng. JNI library hoặc allocator riêng có thể nằm ngoài tracking.
3. **“Detail mode sẽ thấy mọi malloc.”** Không đúng. Detail mode chỉ thêm chi tiết cho allocation thuộc phạm vi NMT.
4. **“Committed bằng RSS.”** Không đúng. Committed là trạng thái memory của JVM; RSS là resident pages do OS báo.
5. **“Reserved là RAM đã dùng.”** Không đúng. Reserved chủ yếu là không gian địa chỉ ảo đã đặt trước.
6. **“Direct ByteBuffer luôn hiện đầy đủ trong NMT.”** Không nên giả định như vậy. Dùng BufferPoolMXBean và OS metrics.
7. **“Heap dump cho biết native malloc.”** Không đúng. Heap dump mô tả Java object heap và root path.
8. **“NMT có thể bật hồi tố bằng jcmd.”** Không đúng. Phải bật từ JVM startup.
9. **“RSS không giảm sau free nghĩa là chắc chắn leak.”** Không đúng. Allocator có thể giữ arena hoặc phân mảnh.
10. **“Cộng NMT committed với RSS để ra tổng memory.”** Không đúng. Hai góc nhìn có phần chồng lấn.
11. **“NMT category lớn chắc chắn là bất thường.”** Không đúng. Cần so với baseline, workload và thiết kế runtime.
12. **“Một snapshot đủ xác định memory leak.”** Không đủ. Cần xu hướng qua nhiều chu kỳ tải và idle.
13. **“JFR thay thế native allocator profiler.”** Không đúng. JFR hữu ích cho runtime timeline nhưng không theo dõi mọi malloc.
14. **“OS memory metrics chỉ tính Java process heap.”** Không đúng. RSS/cgroup có thể bao gồm mappings, native memory, shared/file pages và các thành phần khác theo accounting của OS.

## 19. Checklist điều tra NMT và vùng không được theo dõi

- Đã xác nhận JDK vendor/version và NMT startup mode.
- Đã phân biệt NMT reserved với committed.
- Đã đối chiếu NMT với RSS/PSS và cgroup memory.
- Đã ghi heap used/committed và GC behavior.
- Đã đo direct/mapped buffer bằng BufferPoolMXBean nếu phù hợp.
- Đã tạo baseline sau warmup.
- Đã chạy workload lặp lại và lấy diff theo cùng timestamp.
- Đã xem detail mode khi category HotSpot cần phân tích sâu.
- Đã kiểm tra JNI/native library và allocator riêng.
- Đã xem memory mappings và file-backed regions.
- Đã chọn native profiler tương ứng allocator thực tế khi NMT không giải thích được RSS.
- Đã tính đến allocator retention và fragmentation.
- Đã tránh cộng các metric có phần memory chồng lấn.
- Đã ghi rõ phần không quan sát được và mức độ chắc chắn của kết luận.

## Kết luận

NMT là công cụ quan trọng để hiểu các nhóm native memory do HotSpot quản lý, nhưng phạm vi của nó có giới hạn. NMT không phải bản kê đầy đủ mọi allocation của JNI library, thư viện native bên thứ ba, JDK class libraries hoặc allocator riêng. Detail mode cung cấp thêm call-site information cho các allocation được theo dõi; nó không mở rộng tracking thành toàn bộ process.

Khi đọc NMT, cần phân biệt reserved, committed và resident. Sau đó đối chiếu với heap metrics, BufferPoolMXBean, RSS/PSS, memory mappings và cgroup counters theo cùng timeline. Nếu RSS tăng mà NMT ổn định, hãy điều tra native allocator và thư viện JNI bằng profiler phù hợp. Chỉ kết luận leak khi xu hướng lặp lại và bằng chứng allocation/free hoặc ownership hỗ trợ giả thuyết. Cách tiếp cận này tránh bỏ sót memory ngoài phạm vi NMT và tránh nhầm virtual address space với RAM thực tế.
