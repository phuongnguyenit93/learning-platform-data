# Sử dụng Native Memory Tracking và giới hạn phạm vi theo dõi

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Khi bộ nhớ tiến trình hoặc container tăng nhưng heap Java không giải thích được, **Native Memory Tracking (NMT)** là một nguồn dữ liệu quan trọng để quan sát một số nhóm bộ nhớ native do HotSpot JVM quản lý.

NMT giúp trả lời bộ nhớ native của JVM đang được phân bổ vào những nhóm nào, nhóm nào tăng theo thời gian và call site nào có thay đổi đáng chú ý khi dùng chế độ chi tiết. Tuy nhiên, NMT không phải bộ đo toàn bộ RSS, không thay thế heap dump và không nhìn thấy mọi allocation do thư viện native bên thứ ba thực hiện. Muốn kết luận có leak, cần xác định đúng phạm vi theo dõi và đối chiếu NMT với heap metrics, direct buffer, process memory, cgroup và hành vi tải.

## 1. Native Memory Tracking là gì?

**Native Memory Tracking (NMT)** là cơ chế của HotSpot JVM dùng để theo dõi một số allocation và vùng nhớ native mà chính JVM quản lý. NMT phân loại dữ liệu theo các nhóm như Java Heap, Class, Thread, Code, GC, Compiler, Internal, Symbol, Native Memory Tracking và một số nhóm khác tùy phiên bản JDK.

NMT hữu ích khi cần điều tra:

- Thread stack hoặc số lượng thread tăng bất thường.
- Metaspace/class metadata tăng theo thời gian.
- Code cache, compiler hoặc cấu trúc GC tăng trong giai đoạn warm-up/tải cao.
- Bộ nhớ native do HotSpot quản lý tăng dù heap used ổn định.
- Một nhóm allocation của JVM tăng giữa hai mốc baseline.

NMT ghi nhận thông tin theo nhóm và có thể cung cấp chi tiết call site trong chế độ `detail`. Đây là dữ liệu phục vụ chẩn đoán, không phải danh sách đầy đủ mọi block native memory cùng chủ sở hữu nghiệp vụ.

### NMT theo dõi phạm vi nào?

NMT tập trung vào bộ nhớ được HotSpot JVM quản lý và instrument. Nó không đảm bảo bao phủ:

- Allocation trực tiếp bằng `malloc`, `mmap` hoặc allocator riêng trong JNI/native library của ứng dụng.
- Bộ nhớ do thư viện C/C++ bên thứ ba tự quản lý mà không đi qua cơ chế được NMT theo dõi.
- Toàn bộ page cache, kernel memory, socket buffer hoặc memory accounting của container.
- Từng object Java và đường tham chiếu giữ object trên heap.
- Mọi vùng nhớ direct/mapped trong mọi phiên bản JDK và mọi đường cấp phát.

Với direct buffer, nên đối chiếu thêm `BufferPoolMXBean`; với native code riêng, cần metric/allocator instrumentation của thư viện hoặc công cụ native. Với Java object leak, dùng heap histogram, heap dump, JFR và phân tích GC root.

## 2. Phân biệt các phạm vi bộ nhớ

Một lỗi chẩn đoán phổ biến là xem NMT, heap used, RSS và container memory như các con số có thể thay thế cho nhau. Chúng đo những phạm vi khác nhau.

| Nguồn đo | Phạm vi | Trả lời câu hỏi |
|---|---|---|
| JVM heap metrics | Object heap do JVM quản lý | Object heap đang dùng/đã commit/tối đa bao nhiêu? |
| NMT | Một số nhóm bộ nhớ native do HotSpot theo dõi | JVM đã reserve/commit bộ nhớ native ở nhóm nào? |
| BufferPoolMXBean | Một số pool direct/mapped buffer JVM công bố | Direct/mapped buffer đang có bao nhiêu count, capacity và memory used? |
| Process RSS/PSS | Trang nhớ resident được ánh xạ vào process theo cách kernel báo cáo | Process đang có bao nhiêu trang resident và phần chia sẻ là bao nhiêu? |
| Cgroup memory | Memory được kernel tính cho một cgroup | Container/Pod đang dùng bao nhiêu memory theo accounting của cgroup? |
| Host memory | Bộ nhớ toàn máy | Máy chủ còn bao nhiêu memory và có áp lực toàn host không? |

Các số liệu có thể chồng lấp. Ví dụ, Java heap là một phần trong memory của process; NMT có thể báo Java Heap reserved/committed; RSS thể hiện các trang thực sự resident; cgroup có thể tính thêm file cache và một số loại kernel memory. Không cộng tất cả các cột từ các nguồn này thành một tổng duy nhất.

## 3. Bật NMT khi JVM khởi động

NMT phải được bật lúc khởi động JVM bằng tùy chọn `-XX:NativeMemoryTracking`. Mặc định NMT tắt.

Có hai chế độ thường dùng:

- `summary`: theo dõi số liệu tổng hợp theo nhóm, phù hợp với quan sát định kỳ và so sánh xu hướng.
- `detail`: theo dõi chi tiết hơn, bao gồm thông tin call site/allocation site cho các vùng được NMT instrument; hữu ích khi cần khoanh vùng nhóm tăng bất thường.

Ví dụ bật summary:

```bash
java -XX:NativeMemoryTracking=summary -jar service.jar
```

Ví dụ bật detail:

```bash
java -XX:NativeMemoryTracking=detail -jar service.jar
```

Không thể bật NMT từ một lệnh `jcmd` sau khi JVM đã chạy với NMT tắt. Nếu cần NMT mà tiến trình chưa được bật, phải lên kế hoạch khởi động lại với tùy chọn tương ứng.

### Chọn summary hay detail?

| Chế độ | Khi dùng | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Tắt | Khi không cần dữ liệu NMT hoặc overhead không phù hợp | Không chịu chi phí theo dõi NMT | Không thể truy vấn NMT cho tiến trình đó |
| `summary` | Theo dõi baseline và xu hướng nhóm memory | Dữ liệu gọn, dễ so sánh | Ít thông tin call site để truy nguyên |
| `detail` | Điều tra một nhóm tăng chưa rõ nguồn | Có thêm phân loại/call site chi tiết | Tốn thêm bộ nhớ/CPU và output lớn hơn; cần đánh giá overhead |

NMT có overhead về hiệu năng và bộ nhớ. Mức ảnh hưởng phụ thuộc JDK, workload, chế độ và mức độ allocation; cần benchmark trong môi trường tương đương production. Dùng `detail` trong thời gian điều tra có mục tiêu và đánh giá chi phí trước khi duy trì lâu dài.

## 4. Các lệnh jcmd cơ bản

`jcmd` là công cụ chẩn đoán đi kèm JDK. Tiến trình đích cần cho phép attach; thông thường lệnh phải chạy trên cùng host/container namespace phù hợp và dưới user có quyền truy cập tiến trình.

Xem báo cáo summary:

```bash
jcmd <PID> VM.native_memory summary scale=MB
```

Xem báo cáo detail nếu JVM được khởi động với chế độ detail:

```bash
jcmd <PID> VM.native_memory detail scale=MB
```

Có thể chọn `KB`, `MB` hoặc `GB` cho cách hiển thị. Đổi đơn vị chỉ thay cách trình bày, không thay đổi allocation thực tế.

Một quy trình lấy mẫu ngắn:

```bash
# 1. Xem báo cáo tổng hợp hiện tại
jcmd <PID> VM.native_memory summary scale=MB

# 2. Đặt baseline tại thời điểm đã chọn
jcmd <PID> VM.native_memory baseline

# 3. Sau một khoảng tải đại diện, xem chênh lệch
jcmd <PID> VM.native_memory summary.diff scale=MB
```

Các lệnh cần dùng đúng PID của JVM. Nếu container có PID namespace riêng, PID nhìn thấy từ host có thể khác PID trong container. Kiểm tra đúng tiến trình trước khi chạy lệnh và tránh attach nhầm JVM khác.

## 5. Baseline và diff: tìm nhóm memory tăng

NMT hỗ trợ đặt một mốc baseline và xem chênh lệch so với mốc đó. Đây là cách hữu ích để tách memory đã có từ lúc khởi động khỏi phần tăng trong một khoảng workload.

### Quy trình baseline có ý nghĩa

1. Khởi động JVM với NMT `summary` hoặc `detail`.
2. Chờ ứng dụng hoàn tất startup, JIT warm-up và khởi tạo pool/cache cơ bản.
3. Ghi nhận tải, số request, số thread, số connection và cấu hình liên quan.
4. Chạy `jcmd <PID> VM.native_memory baseline` để đặt mốc.
5. Chạy workload đại diện trong khoảng thời gian xác định.
6. Gọi `summary.diff` hoặc `detail.diff` để xem nhóm nào tăng/giảm.
7. Đưa tải về trạng thái idle, chờ các tác vụ kết thúc và lấy thêm mẫu.
8. Lặp lại với cùng workload để kiểm tra xu hướng có tái hiện hay không.

Ví dụ xem summary diff:

```bash
jcmd <PID> VM.native_memory summary.diff scale=MB
```

Ví dụ xem detail diff:

```bash
jcmd <PID> VM.native_memory detail.diff scale=MB
```

Diff có thể có giá trị dương hoặc âm. Giá trị dương cho biết vùng được theo dõi tăng so với baseline; giá trị âm cho biết một phần vùng đã được giải phóng hoặc giảm. Một lần tăng không đủ chứng minh leak: JVM có thể đang warm-up, nạp class, tăng pool, mở thêm thread hoặc mở rộng cache theo tải.

### Chọn baseline đúng thời điểm

Nếu đặt baseline ngay khi JVM vừa khởi động, phần tăng sau đó có thể chỉ là startup, class loading, JIT compilation, khởi tạo TLS, connection pool hoặc cache bình thường. Nếu đặt baseline sau một đợt tải đỉnh, diff có thể cho thấy memory giảm khi pool co lại hoặc workload kết thúc.

Để điều tra leak, nên so sánh nhiều chu kỳ có cùng đặc tính:

- Cùng phiên bản ứng dụng và JDK.
- Cùng cấu hình heap, collector, NMT và container.
- Cùng request rate, loại payload, concurrency và thời gian tải.
- Cùng số replica hoặc so sánh trên từng process tương đương.
- Có giai đoạn idle hoặc cleanup để xem memory có ổn định/giảm hay không.

Nên ghi thời điểm baseline và thông tin workload bên cạnh kết quả diff; nếu không, chênh lệch có thể bị diễn giải sai.

## 6. Hiểu reserved và committed

NMT thường báo hai đại lượng quan trọng:

- **Reserved:** vùng địa chỉ ảo mà JVM đã đặt trước cho một mục đích. Reserve địa chỉ không đồng nghĩa toàn bộ vùng đó đã chiếm RAM vật lý.
- **Committed:** vùng mà JVM đã commit để có thể sử dụng theo cơ chế quản lý bộ nhớ của runtime/hệ điều hành. Committed không đồng nghĩa toàn bộ trang đã resident trong RAM tại thời điểm đo.

Ví dụ, một vùng có thể reserve 2 GiB nhưng mới commit 512 MiB. Điều này không có nghĩa process đang dùng 2 GiB RAM resident. Muốn hiểu tác động lên bộ nhớ vật lý, phải đối chiếu RSS/PSS và memory cgroup.

### Không đồng nhất các đại lượng

| Đại lượng | Không nên hiểu là |
|---|---|
| NMT reserved | RAM vật lý đã chiếm |
| NMT committed | RSS chính xác của process |
| Heap committed | Heap used hoặc live object size |
| Process RSS | Tổng toàn bộ memory đã reserve trong không gian địa chỉ |
| Cgroup memory.current | Java heap used |

Một vùng committed có thể chưa có tất cả trang resident; một trang resident có thể được chia sẻ hoặc được accounting ở phạm vi khác. Vì vậy, chênh lệch giữa NMT committed và RSS không tự chứng minh leak hay sai số.

## 7. Đọc các nhóm NMT thường gặp

Tên và cách nhóm category có thể thay đổi theo phiên bản JDK. Hãy dùng report của chính JVM đang chạy thay vì giả định mọi phiên bản đều có cùng danh sách hoặc cấu trúc subcategory.

| Nhóm thường gặp | Nội dung có thể liên quan | Hướng điều tra khi tăng |
|---|---|---|
| Java Heap | Vùng heap JVM reserve/commit | Đối chiếu heap used, committed, max và GC; NMT không cho biết object nào đang sống |
| Class / Metaspace | Class metadata, class space và cấu trúc liên quan | Class loading, classloader, dynamic proxy/generation, hot deploy |
| Thread | Thread stack và cấu trúc quản lý thread | Thread count, thread pool, thread leak, `-Xss` và native thread |
| Code | Code cache và vùng liên quan JIT | JIT warm-up, code cache usage, compiled method và cấu hình JVM |
| GC | Cấu trúc phục vụ garbage collector | Collector, heap size, region/remembered-set hoặc metadata tùy collector |
| Compiler | Bộ nhớ liên quan compiler/JIT | Warm-up, compiler thread và workload biên dịch |
| Internal / Other | Một số allocation nội bộ hoặc nhóm không phân loại chi tiết hơn | Dùng detail diff và đối chiếu JDK/library; không kết luận chỉ từ tên nhóm |
| Symbol | Symbol/string metadata nội bộ JVM | Class loading, tên class/method và hoạt động runtime |
| Native Memory Tracking | Bộ nhớ dùng cho chính cơ chế theo dõi NMT | Nhớ tính overhead của công cụ khi so sánh |

Các category như `Arena Chunk`, `Logging`, `Module`, `Safepoint`, `Synchronization`, `Serviceability`, `Metaspace` hoặc `Object Monitors` có thể xuất hiện tùy phiên bản/cấu hình. Không nên coi bảng này là danh sách đầy đủ hoặc bất biến.

### Nhóm Thread tăng

Nếu NMT cho thấy Thread reserved/committed tăng, kiểm tra số platform thread, thread pool và cấu hình stack. Một thread mới có thể làm tăng vùng stack reserve; mức committed/resident phụ thuộc hoạt động và hệ điều hành. Đối chiếu `jcmd <PID> Thread.print`, metric thread count và số worker thực tế.

Nếu số thread tăng sau mỗi batch hoặc request burst và không giảm về baseline, có thể có thread được tạo mà không kết thúc, executor bị tạo lặp hoặc scheduler không được shutdown. Tuy nhiên, JVM có thể giữ một số thread runtime lâu dài; cần so sánh với baseline ổn định và cấu hình dự kiến.

### Nhóm Class/Metaspace tăng

Class metadata có thể tăng do ứng dụng nạp thêm class trong warm-up hoặc framework tạo proxy. Nếu tăng liên tục qua nhiều lần redeploy/plugin reload, điều tra classloader cũ còn reachable qua thread, ThreadLocal, static registry hoặc driver.

Đối chiếu NMT với class loading/unloading metrics và:

```bash
jcmd <PID> VM.classloader_stats
```

Lệnh và chi tiết output phụ thuộc JDK. NMT cho thấy memory theo nhóm; classloader statistics giúp xem số class/loader. Để xác định retention path, cần heap dump và phân tích GC roots.

### Nhóm Code/Compiler tăng

Code cache hoặc compiler memory có thể tăng trong giai đoạn JIT warm-up rồi ổn định. Nếu chỉ chụp một diff ngay sau khi tăng traffic, không nên kết luận leak. Kiểm tra code cache usage, compilation activity và thời gian chạy kể từ startup.

### Nhóm GC tăng

Collector có thể mở rộng cấu trúc nội bộ theo heap size, số region, số thread hoặc workload. Mức tăng có thể là hành vi bình thường. Đối chiếu collector, GC log, heap configuration và thời gian chạy trước khi kết luận bất thường.

## 8. Chế độ detail và call site

Khi JVM khởi động với `-XX:NativeMemoryTracking=detail`, NMT có thể cung cấp thông tin chi tiết hơn về allocation site/call site trong các nhóm được instrument.

```bash
jcmd <PID> VM.native_memory detail scale=MB
```

Và xem thay đổi từ baseline:

```bash
jcmd <PID> VM.native_memory detail.diff scale=MB
```

Detail giúp khoanh vùng call site nào liên quan đến lượng reserved/committed tăng. Tuy nhiên, call site không nhất thiết là method nghiệp vụ trực tiếp gây leak; nó có thể là allocator/runtime path mà nhiều thành phần cùng sử dụng. Cần nối với stack trace, workload và code path.

Output detail có thể lớn và khó đọc. Nên bắt đầu bằng summary để chọn category, sau đó dùng detail để điều tra nhóm đó. Không xuất toàn bộ report detail liên tục ở tần suất cao nếu chưa đánh giá overhead và chi phí lưu trữ.

## 9. NMT không thay thế các công cụ memory khác

Mỗi công cụ có phạm vi riêng. Dùng kết hợp giúp tránh kết luận sai.

| Công cụ | Phạm vi tốt nhất | Không thay thế |
|---|---|---|
| NMT | Một số nhóm native memory do HotSpot quản lý; baseline/diff và call site | Heap dump, native allocator profiler hoặc RSS/cgroup |
| Heap histogram/dump | Java object, instance count, retained heap, path to GC roots | Native memory của thư viện bên ngoài |
| JFR | Allocation sample, GC, thread, lock, runtime events | Đo đầy đủ mọi native allocation hoặc xác định mọi dangling pointer |
| BufferPoolMXBean | Một số direct/mapped buffer pool JVM công bố | Toàn bộ JNI/native allocation |
| Native allocator instrumentation | Allocation/free của allocator hoặc thư viện được instrument | Bộ nhớ của các allocator khác không được instrument |
| ASan/Valgrind | Một số lỗi lifetime và allocation trong native code đã instrument/được chạy dưới công cụ | Toàn bộ memory accounting production |
| `/proc`, `smaps`, RSS/PSS | Bộ nhớ resident và mapping ở cấp process | Phân loại chính xác theo JVM category |
| cgroup memory metrics | Bộ nhớ theo accounting của container/Pod | Phân biệt object Java hoặc call site native cụ thể |

Nếu heap used tăng và heap dump cho thấy retained object tăng, NMT không phải công cụ chính để tìm object giữ reference. Nếu RSS tăng nhưng NMT gần như ổn định, điều tra các allocation ngoài phạm vi NMT, mapped file, direct buffer, JNI/library native và kernel/cgroup accounting.

## 10. Đối chiếu NMT với process RSS/PSS

Trên Linux, có thể xem RSS và PSS của tiến trình qua procfs:

```bash
# RSS tổng hợp và một số thông tin process
grep -E 'VmRSS|VmSize|VmData|VmStk' /proc/<PID>/status

# Tổng hợp RSS/PSS theo mapping nếu kernel hỗ trợ
cat /proc/<PID>/smaps_rollup

# Xem mapping chi tiết
cat /proc/<PID>/smaps
```

- **RSS (Resident Set Size):** tổng trang resident đang được ánh xạ vào process; trang shared có thể được tính vào RSS của nhiều process.
- **PSS (Proportional Set Size):** chia sẻ trang shared theo tỷ lệ giữa các process đang map trang đó, giúp ước lượng phần resident quy thuộc cho process.
- **VmSize:** không gian địa chỉ ảo của process; không phải RAM thực tế đang dùng.

NMT committed có thể khác RSS vì committed và resident là hai khái niệm khác nhau. RSS còn có thể bao gồm thư viện native, file mapping, page cache được map, stack và các vùng mà NMT không theo dõi.

### Cách diễn giải kết hợp

| NMT | RSS/PSS | Giả thuyết cần kiểm tra |
|---|---|---|
| Tăng | Tăng | Nhóm HotSpot được theo dõi có thể góp phần vào memory tăng; xem category/call site |
| Tăng | Ổn định | Có thể tăng reserved/committed nhưng chưa resident tương ứng; kiểm tra loại vùng và thời điểm |
| Ổn định | Tăng | Có thể có allocation ngoài phạm vi NMT, page residency tăng, mapped file, native library hoặc accounting khác |
| Giảm | Tăng | Có thể có vùng cũ được release nhưng vùng khác trở thành resident; kiểm tra mapping và workload |

Đây là các hướng điều tra, không phải kết luận tự động. Cần lấy mẫu cùng thời điểm và cùng process để so sánh.

## 11. Đối chiếu với cgroup/container memory

Container memory thường được giám sát ở cấp cgroup. Với cgroup v2, các file thường gặp gồm:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
```

`memory.current` là mức memory hiện tại theo accounting của cgroup; `memory.max` là hard limit hoặc `max`; `memory.stat` phân rã một số nhóm như anonymous/file/kernel theo kernel; `memory.events` cung cấp bộ đếm sự kiện như high, max, oom hoặc oom_kill tùy kernel.

Trong container namespace, đường dẫn có thể khác hoặc `/sys/fs/cgroup` có thể đại diện cgroup namespace riêng. Cần xác định cgroup thực tế của tiến trình thay vì mặc định đường dẫn trên host và trong container giống nhau.

### Vì sao cgroup memory lớn hơn heap và NMT?

Cgroup có thể tính:

- Anonymous memory của heap và native allocation.
- File-backed memory và page cache theo accounting của kernel.
- Một số loại kernel memory, socket buffer hoặc cấu trúc cgroup tùy kernel/cấu hình.
- Memory của process phụ trợ hoặc nhiều process cùng thuộc cgroup.

Vì vậy, cgroup memory không bằng `heap used + NMT committed`. Các số liệu có thể khác do phạm vi, accounting và residency.

### Ví dụ đối chiếu

Một JVM có heap used 1,8 GiB, NMT committed native/heap categories tổng hợp theo report khoảng 2,6 GiB và process RSS 3,4 GiB; cgroup memory current là 4,1 GiB. Không thể lấy 4,1 trừ 2,6 rồi kết luận 1,5 GiB là leak. Cần xem heap committed/reserved, RSS/PSS mapping, direct buffer, thread stack, thư viện native, page cache, file mapping và các process khác trong cgroup. Các số trên chỉ là ví dụ minh họa cho việc phạm vi đo không giống nhau.

## 12. Theo dõi direct buffer và native library ngoài NMT

### BufferPoolMXBean

JVM có thể công bố thông tin về các buffer pool qua `BufferPoolMXBean`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d memoryUsed=%d totalCapacity=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity()
    );
}
```

`memoryUsed` và `totalCapacity` là hai metric khác nhau; cách accounting cụ thể phụ thuộc implementation. Theo dõi pool `direct` và `mapped` nếu JVM cung cấp. So sánh cùng heap, RSS và cgroup để nhận biết direct/mapped memory tăng.

### JNI và allocator riêng

Nếu thư viện JNI gọi `malloc`/`free` trực tiếp, NMT có thể không ghi nhận các allocation đó. Cần instrument tại allocator hoặc wrapper quản lý native resource, ví dụ ghi số byte outstanding theo component/pool và số allocation/free. Nếu thư viện có allocator statistics hoặc diagnostic API, dùng chúng cùng RSS/PSS.

Với code C/C++, có thể dùng ASan/LSan, Valgrind Massif/Memcheck hoặc profiler native trong môi trường test/staging. Công cụ nào phù hợp phụ thuộc allocator, nền tảng, khả năng instrument và overhead chấp nhận được.

## 13. Quy trình phát hiện native memory leak bằng NMT

Một quy trình có thể lặp lại:

1. **Bật NMT:** khởi động JVM với `summary`; dùng `detail` nếu cần call site và đã chấp nhận overhead.
2. **Ghi baseline ổn định:** chờ startup, warm-up và pool/cache đạt trạng thái bình thường.
3. **Ghi workload:** request rate, concurrency, số thread, số connection, batch size, thời gian chạy và phiên bản ứng dụng.
4. **Đặt baseline:** chạy `jcmd <PID> VM.native_memory baseline`.
5. **Tạo tải đại diện:** chạy cùng workload đủ lâu để quan sát xu hướng, không chỉ một burst ngắn.
6. **Lấy diff:** dùng `summary.diff`; chọn category tăng đáng kể rồi dùng `detail.diff` nếu NMT được bật detail.
7. **Đưa hệ thống về idle:** chờ request, task và pool cleanup; lấy lại NMT, RSS/PSS, cgroup và các metric JVM.
8. **Lặp lại chu kỳ:** kiểm tra phần tăng có tiếp tục qua nhiều vòng cùng điều kiện hay ổn định ở mức mới.
9. **Khoanh vùng owner:** với Thread/Class/Code/GC, đối chiếu metric tương ứng; với Internal/Other, dùng detail và profiler; với phần NMT không giải thích, điều tra native library/direct/mapped memory.
10. **Xác minh bằng thử nghiệm:** giảm tải, tắt component hoặc sửa lifecycle trong môi trường test; kiểm tra outstanding memory có ngừng tăng hoặc trở về baseline không.

Không gọi một category tăng là leak chỉ từ một diff. Tăng trưởng có thể hợp lệ do cache/pool mở rộng, class loading, JIT, số thread hoặc vùng nhớ được reserve/commit theo nhu cầu.

## 14. Ví dụ: RSS tăng nhưng NMT gần như ổn định

Một service Java chạy trong container có memory limit 4 GiB. Trong vài giờ, RSS tăng từ 2,2 GiB lên 3,3 GiB. Heap used sau GC ổn định quanh 1,1 GiB. NMT summary diff cho thấy các category HotSpot chỉ tăng nhẹ.

Không nên kết luận JVM không có vấn đề chỉ vì NMT ổn định. Nhóm điều tra cần kiểm tra:

- Direct/mapped buffer qua `BufferPoolMXBean`.
- Native allocation của JNI hoặc thư viện C/C++ không được NMT theo dõi.
- Memory mapping và file-backed pages trong `/proc/<PID>/smaps_rollup`/`smaps`.
- Thread count và native stack nếu thread tăng ngoài dự kiến.
- `memory.stat` và `memory.current` để xem anonymous, file và kernel accounting.
- Process khác trong cùng cgroup nếu phạm vi metric bao gồm nhiều process.

Giả sử direct buffer memory tăng cùng RSS và không giảm sau khi request hoàn tất. Đây là hướng điều tra về buffer lifecycle/pool retention. Nếu RSS tăng chủ yếu ở file-backed mapping, cần xem cách ứng dụng map/đọc file và chính sách page cache. Nếu anonymous memory tăng nhưng NMT không giải thích được, tập trung vào JNI/native library hoặc allocator ngoài HotSpot.

## 15. Ví dụ: NMT Thread tăng theo từng đợt tải

Một JVM được bật NMT summary. Sau warm-up, nhóm vận hành đặt baseline. Sau mỗi đợt xử lý file, NMT Thread committed tăng và số native thread trong process cũng tăng. Sau khi tải kết thúc, số thread không giảm.

Các giả thuyết gồm:

- Mỗi job tạo executor mới nhưng không shutdown.
- Một thư viện native tạo thread nền mà không có lifecycle cleanup.
- Thread pool có cấu hình tăng theo tải và giữ worker lâu dài theo chính sách idle timeout.
- Một số thread đang block nên không thể kết thúc.

Đối chiếu `jcmd <PID> Thread.print`, metric thread count, thread dump theo thời gian và NMT Thread category. Nếu số thread tăng tương ứng với executor được tạo theo request/job, cần chuyển executor sang scope phù hợp và đóng đúng lifecycle. Nếu thread count ổn định nhưng reserved/committed thay đổi do stack activity, cần phân tích thêm trước khi kết luận.

## 16. Những giới hạn cần nhớ khi dùng NMT

- NMT phải được bật lúc JVM khởi động; không thể bật hồi tố cho process đang chạy với NMT tắt.
- NMT theo dõi các vùng HotSpot instrument, không bao phủ mọi native allocation của JNI/thư viện bên thứ ba hoặc mọi kernel memory.
- `reserved` không phải RAM resident; `committed` cũng không đồng nghĩa RSS.
- NMT không chỉ ra Java object nào đang giữ heap; dùng heap dump/GC roots cho việc đó.
- NMT detail có output lớn và overhead cao hơn; cần dùng có mục tiêu.
- Category và subcategory có thể thay đổi giữa các phiên bản JDK; đọc report của runtime thực tế.
- Diff dương không tự chứng minh leak; cần baseline ổn định, workload tương đương và xu hướng qua nhiều chu kỳ.
- NMT là dữ liệu theo process JVM; cgroup/Pod có thể chứa thêm process và memory accounting khác.
- BufferPoolMXBean, allocator metrics, RSS/PSS và cgroup metrics bổ sung các vùng NMT không giải thích.
- Diagnostic command có thể tiêu tốn CPU, bộ nhớ hoặc tạo output lớn; chọn tần suất và thời điểm phù hợp.

## 17. Checklist vận hành

Trước khi bật hoặc dùng NMT trong điều tra, hãy xác nhận:

1. Đúng PID và đúng JVM/container đang gặp sự cố.
2. NMT đã được bật từ startup và chế độ hiện tại là `summary` hay `detail`.
3. JDK version, collector và cấu hình JVM được ghi nhận.
4. Baseline được đặt sau startup/warm-up ở trạng thái có thể so sánh.
5. Workload và thời gian giữa các lần lấy diff được ghi rõ.
6. NMT reserved/committed được phân biệt với RSS/PSS và cgroup memory.
7. Heap metrics và GC log được đối chiếu để tách Java heap khỏi native.
8. Direct buffer, thread, classloader và native library có metric bổ sung phù hợp.
9. Category tăng được xác minh qua nhiều chu kỳ, không kết luận từ một snapshot.
10. Nếu dùng detail hoặc heap/native dump, overhead, dung lượng lưu trữ và dữ liệu nhạy cảm được quản lý.

## 18. Những điểm cần ghi nhớ

- Native Memory Tracking là cơ chế theo dõi một số nhóm native memory do HotSpot JVM quản lý.
- Bật NMT lúc startup bằng `-XX:NativeMemoryTracking=summary` hoặc `detail`; mặc định là tắt.
- Dùng `jcmd <PID> VM.native_memory baseline` và `summary.diff`/`detail.diff` để so sánh thay đổi theo thời gian.
- `reserved` là vùng địa chỉ ảo được đặt trước; `committed` là vùng đã commit; cả hai không đồng nghĩa RSS.
- NMT category giúp khoanh vùng Thread, Class/Metaspace, Code, GC và các nhóm nội bộ; tên nhóm phụ thuộc JDK.
- NMT không thay thế heap dump, BufferPoolMXBean, native allocator metrics, RSS/PSS hoặc cgroup memory.
- Nếu RSS tăng nhưng NMT ổn định, điều tra direct/native allocation ngoài phạm vi NMT, memory mapping, kernel accounting và process khác.
- Nếu category tăng, cần so sánh baseline ổn định qua workload tương đương và xác minh bằng metric/công cụ chuyên biệt trước khi kết luận leak.

Sử dụng NMT đúng phạm vi giúp xác định nhóm bộ nhớ native của HotSpot đang thay đổi và biết khi nào cần chuyển sang công cụ khác. Kết hợp NMT với heap metrics, direct buffer, RSS/PSS và cgroup sẽ tạo ra bức tranh bộ nhớ đủ rõ để phân biệt tăng trưởng hợp lệ, GC/heap pressure và native memory leak.
