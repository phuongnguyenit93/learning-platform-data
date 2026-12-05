# Đọc triệu chứng OutOfMemoryError theo vùng tài nguyên

## 1. Không phải mọi OutOfMemoryError đều là heap leak

`OutOfMemoryError` (OOME) là lỗi nghiêm trọng cho biết JVM hoặc một thành phần runtime không thể đáp ứng một yêu cầu cấp phát tài nguyên. Thông điệp của lỗi thường gợi ý vùng tài nguyên đang cạn, nhưng không tự chứng minh nguyên nhân gốc là memory leak.

Một ứng dụng có thể gặp OOME vì nhiều tình huống khác nhau:

- Java heap không còn đủ chỗ cho object mới.
- Một mảng được yêu cầu có kích thước vượt giới hạn mà JVM hỗ trợ.
- GC phải làm việc gần như liên tục nhưng thu hồi được rất ít bộ nhớ.
- Metaspace hoặc compressed class space đã chạm giới hạn.
- Direct buffer hoặc native memory không thể được cấp phát.
- Hệ điều hành không cho phép tạo thêm native thread.
- Tiến trình không thể ánh xạ thêm vùng nhớ.
- Container bị kernel kết thúc vì vượt memory limit, trước khi JVM kịp phát ra OOME.

Thông điệp OOME là điểm bắt đầu để khoanh vùng. Cần kết hợp stack trace, JVM flags, GC log, heap/native memory metrics, thread count và số liệu container để xác định tài nguyên nào thực sự cạn.

## 2. Bảng tra cứu nhanh theo thông điệp

| Triệu chứng hoặc thông điệp | Vùng tài nguyên cần kiểm tra trước | Bằng chứng tiếp theo |
|---|---|---|
| `Java heap space` | Java heap | Heap occupancy sau GC, heap dump, histogram, dominator tree |
| `GC overhead limit exceeded` | Java heap và chi phí GC | GC log, allocation rate, live set, CPU GC |
| `Requested array size exceeds VM limit` | Kích thước array và giới hạn JVM | Stack cấp phát, input length, phép tính kích thước và kiểm tra overflow |
| `Metaspace` | Class metadata ngoài heap | Class count, ClassLoader, metaspace usage, class unloading |
| `Compressed class space` | Vùng lưu compressed class pointers | Class loading, ClassLoader retention, giới hạn class space |
| `Direct buffer memory` | Direct/native buffer | `BufferPoolMXBean`, `MaxDirectMemorySize`, buffer lifecycle và pool |
| `unable to create native thread` | Native thread và giới hạn hệ điều hành | Thread count, stack size, process/pid limit, native memory |
| `Native memory allocation (malloc) failed` | Native memory hoặc address space | NMT, RSS/cgroup, OS limits, thư viện native |
| `Map failed` | Memory mapping hoặc address space | Số mapping, address space, native memory và chi tiết OS |
| Container `OOMKilled` | Memory cgroup/container | `memory.events`, memory peak, kernel event, container status |

Thông điệp có thể thay đổi theo JDK, collector, hệ điều hành và đường cấp phát. Hãy đọc toàn bộ exception, phần `Caused by`, stack trace và log ngay trước thời điểm lỗi; đừng chỉ tìm một chuỗi ngắn trong log.

## 3. `Java heap space`: heap không đáp ứng được allocation

### 3.1. Ý nghĩa

`java.lang.OutOfMemoryError: Java heap space` cho biết JVM không thể cấp phát object trên Java heap theo yêu cầu. GC có thể đã cố thu hồi object nhưng vẫn không tìm được đủ vùng trống phù hợp.

Các nguyên nhân thường gặp:

- Live set thực sự lớn hơn heap max.
- Object graph bị giữ lại quá lâu do cache, static collection, listener, `ThreadLocal`, session hoặc queue.
- Một request tạo object hoặc array rất lớn.
- Allocation burst hoặc concurrency tăng làm working set vượt ngân sách.
- Queue không giới hạn giữ payload và task đang chờ.
- Heap max được cấu hình quá thấp so với workload hợp lệ.

Thông điệp này không khẳng định có leak. Nếu ứng dụng đang xử lý một batch lớn hợp lệ hoặc nhận payload lớn hơn dự kiến, heap có thể cạn mà không có object nào bị giữ sai vòng đời.

### 3.2. Bằng chứng cần thu thập

- Heap used, committed và max ngay trước lỗi.
- Heap occupancy sau các chu kỳ GC tương đương.
- Allocation rate và số request/task đang hoạt động.
- GC log, loại collection, pause và lượng heap thu hồi được.
- Heap dump hoặc class histogram nếu có thể thu thập an toàn.
- Queue depth, cache size, session count và payload size.

Nếu heap sau GC tăng dần dưới tải ổn định, hãy điều tra object retention. Nếu heap tăng theo concurrency rồi giảm khi tải hạ, có thể đó là working set. Nếu allocation rate rất cao nhưng live set ổn định, vấn đề có thể là object churn và GC overhead.

### 3.3. Hướng xử lý

1. Xác định lớp/object graph chiếm retained heap lớn bằng histogram và dominator tree.
2. Kiểm tra path to GC roots để tìm tham chiếu giữ object.
3. Đặt giới hạn cache theo size/weight, giới hạn queue và payload.
4. Giảm allocation không cần thiết hoặc xử lý dữ liệu theo streaming/chunk thay vì giữ toàn bộ trong heap.
5. Đặt concurrency phù hợp với dung lượng mỗi request.
6. Chỉ tăng `-Xmx` khi live set hợp lệ, memory limit còn đủ headroom và phép đo chứng minh heap hiện tại quá nhỏ.

Tăng heap không sửa được một static map hoặc listener đang giữ object vô hạn. Nếu container không đủ bộ nhớ, tăng `-Xmx` có thể khiến tiến trình bị kernel OOM kill sớm hơn.

## 4. `GC overhead limit exceeded`: GC thu hồi quá ít so với chi phí

### 4.1. Ý nghĩa

Thông điệp `GC overhead limit exceeded` thường xuất hiện khi JVM dành phần lớn thời gian cho GC nhưng thu hồi được rất ít heap, nên tiến trình gần như không còn thời gian hữu ích cho ứng dụng. Trên HotSpot, heuristic mặc định thường được mô tả bằng ngưỡng khoảng 98% thời gian ở GC và dưới 2% heap được thu hồi trong các lần GC liên tiếp; chi tiết có thể thay đổi theo JVM và cấu hình.

Đây thường là dấu hiệu heap đang quá sát live set, allocation rate quá cao hoặc ứng dụng giữ quá nhiều object. Nó không nhất thiết chỉ ra lỗi trong collector.

### 4.2. Cách phân biệt nguyên nhân

- **Live set gần heap max:** nhiều object còn reachable, có thể do leak, cache quá lớn hoặc dữ liệu hợp lệ vượt ngân sách.
- **Allocation rate cao:** ứng dụng tạo quá nhiều object tạm khiến GC liên tục phải thu gom.
- **Backlog tăng:** task/message chờ giữ payload và object graph trong heap.
- **Heap sizing không phù hợp:** heap quá nhỏ cho working set và mức đồng thời.
- **CPU quota thấp:** concurrent GC và application thread tranh chấp CPU; thời gian xử lý kéo dài và queue có thể tăng thêm.

Đọc GC log để biết các chu kỳ collection có liên tục, lượng heap trước/sau thay đổi ra sao và có pha concurrent nào không theo kịp allocation. Ghép timestamp với request rate, CPU throttling, queue depth và latency.

### 4.3. Hướng xử lý

Ưu tiên tìm lý do live set lớn hoặc allocation quá cao. Kiểm tra heap dump nếu retained heap tăng; dùng profiler/JFR để tìm allocation hotspot nếu object churn cao. Giới hạn backlog và concurrency để tránh tiếp tục giữ thêm object. Chỉ cân nhắc thay đổi heap size hoặc collector sau khi có baseline và xác nhận memory headroom.

Không tắt `UseGCOverheadLimit` chỉ để bỏ thông điệp. Tắt heuristic có thể khiến JVM tiếp tục GC gần như vô ích trong thời gian dài, làm request treo và cuối cùng vẫn hết heap.

## 5. `Requested array size exceeds VM limit`: kích thước array vượt giới hạn

Thông điệp này cho biết yêu cầu tạo array vượt giới hạn kích thước mà JVM hỗ trợ. Đây có thể xảy ra ngay cả khi heap còn bộ nhớ trống; vấn đề nằm ở giới hạn chiều dài array hoặc cách tính kích thước, không nhất thiết là tổng heap đã cạn.

Nguyên nhân thường gặp:

- Đọc một trường length từ input không đáng tin cậy rồi cấp phát array trực tiếp.
- Nhân số phần tử với kích thước phần tử bị overflow khi tính byte count.
- Ghép nhiều buffer hoặc record vào một array duy nhất quá lớn.
- Tải toàn bộ file, response hoặc dataset vào một `byte[]`/`char[]`.
- Tính capacity mới cho collection mà không kiểm tra giới hạn.

Kiểm tra stack trace để tìm vị trí gọi `new byte[length]`, `new char[length]`, `Arrays.copyOf()` hoặc API tạo array. Xác minh nguồn length, đơn vị byte/phần tử và phép tính số học.

Ví dụ kiểm tra kích thước an toàn:

```java
static int checkedByteLength(int itemCount, int bytesPerItem, int maxBytes) {
    if (itemCount < 0 || bytesPerItem <= 0) {
        throw new IllegalArgumentException("Invalid size");
    }

    long required = (long) itemCount * bytesPerItem;
    if (required > maxBytes) {
        throw new IllegalArgumentException("Payload exceeds configured limit");
    }
    return Math.toIntExact(required);
}
```

Ép kiểu sang `long` trước phép nhân để tránh overflow trong `int`. Giới hạn `maxBytes` phải đến từ chính sách ứng dụng và ngân sách bộ nhớ. Với dữ liệu lớn, ưu tiên stream/chunk, pagination hoặc xử lý từng phần thay vì một array duy nhất.

## 6. `Metaspace`: class metadata ngoài heap

### 6.1. Ý nghĩa

Metaspace lưu metadata của class và cấu trúc liên quan trong native memory. Thông điệp thường gặp là:

```text
java.lang.OutOfMemoryError: Metaspace
```

Đây không phải Java heap exhaustion. Heap có thể còn nhiều khoảng trống nhưng metaspace đã chạm giới hạn, đặc biệt khi đặt `-XX:MaxMetaspaceSize`.

Nguyên nhân có thể gồm:

- Ứng dụng hoặc framework tạo class động liên tục.
- Hot redeploy làm ClassLoader cũ không được thu hồi.
- Proxy, bytecode generation hoặc scripting tạo quá nhiều class.
- ClassLoader, thread, ThreadLocal, static field hoặc registry giữ class metadata sống.
- `MaxMetaspaceSize` thấp hơn nhu cầu hợp lệ của ứng dụng.

### 6.2. Bằng chứng cần thu thập

- Metaspace used/committed và giới hạn.
- Số class loaded, unloaded và xu hướng theo thời gian.
- Số ClassLoader và loại ClassLoader đang sống.
- Heap dump để xem đường tham chiếu giữ ClassLoader.
- GC log để kiểm tra class unloading có diễn ra không.
- JFR hoặc công cụ runtime để xác định class loading liên tục.

### 6.3. Hướng xử lý

Tìm ClassLoader không được thu hồi, thread/context class loader còn giữ ứng dụng cũ, listener/driver chưa unregister hoặc class generation không có giới hạn. Đóng executor, unregister tài nguyên và giải phóng registry theo lifecycle của module. Chỉ tăng `MaxMetaspaceSize` khi class count và mức sử dụng là hợp lệ, đồng thời container còn native memory headroom.

Không coi tăng `-Xmx` là biện pháp sửa `Metaspace` OOME; hai vùng bộ nhớ có ngân sách khác nhau.

## 7. `Compressed class space`: vùng class pointer đã cạn

Một thông điệp như:

```text
java.lang.OutOfMemoryError: Compressed class space
```

cho biết vùng dành cho compressed class pointers đã cạn hoặc không thể đáp ứng allocation. Đây là vùng riêng liên quan đến class metadata, không phải heap object space thông thường.

Điều tra tương tự metaspace: số class loaded, số ClassLoader, class unloading, class generation và các giới hạn như `CompressedClassSpaceSize` nếu có cấu hình. Kiểm tra tương thích giữa các tùy chọn compressed class pointers và giới hạn address space của JVM.

Nếu số class tăng liên tục, tìm ClassLoader retention hoặc class generation không kiểm soát. Nếu class count ổn định nhưng cấu hình class space quá thấp, đánh giá lại giới hạn cùng native memory budget. Không tăng giới hạn một cách độc lập nếu container không còn headroom.

## 8. `Direct buffer memory`: direct memory không đủ

Thông điệp thường gặp:

```text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
```

Lỗi này thường liên quan direct buffer do NIO quản lý, chẳng hạn buffer tạo bằng `ByteBuffer.allocateDirect()`. Nó có thể xảy ra dù Java heap còn trống vì direct memory có ngân sách riêng và nằm ngoài heap.

Nguyên nhân phổ biến:

- Tạo direct buffer mới cho mỗi request/task thay vì tái sử dụng.
- Buffer không còn cần thiết nhưng vẫn reachable qua queue, cache, callback hoặc view.
- Pool direct buffer không có giới hạn hoặc trả buffer không đúng vòng đời.
- Một thao tác bất đồng bộ vẫn đang sử dụng buffer sau khi caller timeout.
- `-XX:MaxDirectMemorySize` thấp hơn nhu cầu hợp lệ.
- Cleanup phụ thuộc GC nên vùng native chưa được thu hồi kịp tốc độ cấp phát.

### 8.1. Bằng chứng cần thu thập

Đọc các pool qua `BufferPoolMXBean`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf("%s count=%d used=%d capacity=%d%n",
            pool.getName(), pool.getCount(),
            pool.getMemoryUsed(), pool.getTotalCapacity());
}
```

Theo dõi `direct` và `mapped` theo thời gian. Đối chiếu count, memory used, total capacity với request concurrency, pool usage, RSS và cgroup memory. Kiểm tra JVM flags để biết `MaxDirectMemorySize` thực tế.

### 8.2. Hướng xử lý

- Tái sử dụng buffer lớn thay vì cấp phát liên tục.
- Dùng pool có giới hạn tổng dung lượng, số buffer và thời gian chờ mượn.
- Trả buffer về pool sau khi mọi operation và view đã ngừng sử dụng.
- Xử lý cancellation để native I/O không tiếp tục dùng buffer đã trả.
- Đo trực tiếp memory footprint và đặt headroom cho heap, metaspace, stack và native library.
- Chỉ tăng direct memory limit khi workload cần dung lượng đó và container đủ bộ nhớ.

Không dùng API nội bộ hoặc reflection để ép giải phóng direct buffer khi chưa kiểm soát ownership; có thể gây use-after-free hoặc double free.

## 9. `unable to create native thread`: không tạo được thread hệ điều hành

Thông điệp thường gặp:

```text
java.lang.OutOfMemoryError: unable to create native thread
```

JVM không thể tạo thêm native thread. Thread Java platform thường cần native thread và stack memory. Lỗi có thể xảy ra dù heap còn trống.

Các nguyên nhân thường gặp:

- Ứng dụng tạo thread không giới hạn hoặc tạo thread mới cho mỗi request.
- Thread bị block lâu khiến số thread tích lũy.
- `-Xss` đặt stack size lớn và số thread cao.
- Process/thread limit của người dùng hoặc hệ điều hành đã đạt.
- Cgroup pids limit hoặc giới hạn container đã đạt.
- Native memory hoặc address space không còn đủ cho stack và cấu trúc thread.
- Số lượng thread tăng do executor, scheduler hoặc thư viện tạo worker lặp lại.

### 9.1. Bằng chứng cần thu thập

- Thread count theo thời gian và thread dump.
- Số thread theo tên/pool, trạng thái `RUNNABLE`, `BLOCKED`, `WAITING`.
- Stack trace để tìm thread bị block và nguồn tạo thread.
- `-Xss`, JVM flags và cấu hình executor.
- Giới hạn process/thread của OS, `pids.current` và `pids.max` trong cgroup nếu có.
- RSS, native memory và container memory.

Trên Linux, có thể kiểm tra số thread của process qua `/proc/<pid>/status` (trường `Threads`), giới hạn process qua `/proc/<pid>/limits` và giới hạn PID của cgroup qua `pids.current`/`pids.max` nếu môi trường dùng cgroup v2.

### 9.2. Hướng xử lý

- Dùng thread pool có kích thước hữu hạn và queue có giới hạn.
- Tránh tạo thread theo từng request hoặc từng message.
- Đặt timeout cho I/O và công việc có thể block.
- Tìm thread leak, executor không shutdown hoặc task bị treo.
- Chỉ giảm `-Xss` sau khi đánh giá độ sâu stack và kiểm thử để tránh `StackOverflowError`.
- Điều chỉnh process/pids limit chỉ khi ứng dụng có nhu cầu hợp lệ và host/container đủ CPU cùng memory.

Không chỉ tăng giới hạn thread để che giấu việc tạo thread không kiểm soát. Thêm thread có thể làm tăng stack memory, scheduler overhead và contention.

## 10. `Native memory allocation (malloc) failed` và `Map failed`

### 10.1. Native allocation failed

Thông điệp có thể chứa chi tiết như kích thước allocation, loại vùng nhớ và lý do thất bại:

```text
# Native memory allocation (malloc) failed to allocate ... bytes
```

JVM hoặc thư viện native không thể cấp phát vùng nhớ ngoài heap. Nguyên nhân có thể là:

- Container memory limit hoặc host memory đã gần cạn.
- Native library/JNI cấp phát nhưng không giải phóng.
- Direct buffer, thread stack, metaspace hoặc code cache tăng.
- Address space bị giới hạn hoặc phân mảnh.
- Giới hạn hệ điều hành, overcommit policy hoặc giới hạn tiến trình.

Đọc file fatal error log (`hs_err_pid...log`) nếu JVM tạo ra, đặc biệt phần native memory, thread, VM arguments và failed allocation. Dùng Native Memory Tracking (NMT) nếu đã bật từ lúc JVM khởi động.

### 10.2. Native Memory Tracking

NMT cần được bật khi khởi động JVM, ví dụ:

```bash
-XX:NativeMemoryTracking=summary
```

Sau đó có thể truy vấn:

```bash
jcmd 24680 VM.native_memory summary
```

Để so sánh mức thay đổi theo thời gian:

```bash
jcmd 24680 VM.native_memory baseline
jcmd 24680 VM.native_memory summary.diff
```

NMT giúp phân loại một số nhóm native memory do JVM quản lý, như Java Heap, Class, Thread, Code, GC và Internal. Nó có overhead và không theo dõi đầy đủ mọi allocation do thư viện native bên thứ ba thực hiện. Nếu RSS tăng nhưng NMT không giải thích được, cần xem thêm profiler native, metrics của thư viện và số liệu OS.

### 10.3. `Map failed`

Lỗi `Map failed` thường liên quan thao tác memory mapping hoặc cấp phát vùng địa chỉ ảo. Có thể gặp khi ánh xạ file lớn, address space bị giới hạn, số mapping quá cao hoặc hệ điều hành không đáp ứng yêu cầu.

Kiểm tra kích thước file/mapping, số mapping đang mở, giới hạn address space, native memory, filesystem và thông tin lỗi từ OS. Đừng mặc định đây là Java heap leak. Nếu ứng dụng dùng `MappedByteBuffer`, cần quản lý vòng đời mapping, số lượng file và dung lượng mapped region theo giới hạn.

## 11. Container `OOMKilled` không giống Java OOME

Trong môi trường container, kernel có thể kết thúc tiến trình khi cgroup vượt memory limit. Khi đó JVM có thể không còn cơ hội tạo và ghi log `OutOfMemoryError`.

Triệu chứng thường thấy:

- Container hoặc pod có trạng thái `OOMKilled`.
- Process kết thúc bằng SIGKILL; exit code 137 thường gặp trong môi trường container.
- Log Java không có OOME tương ứng vì process bị kết thúc từ bên ngoài.
- Cgroup memory đạt hoặc vượt giới hạn trong thời điểm xảy ra sự cố.

Exit code 137 chỉ cho biết process thường bị kết thúc bởi signal 9 trong các môi trường Linux/container; bản thân mã này không chứng minh nguyên nhân chắc chắn là OOM. Hãy xác nhận bằng container status, cgroup event và kernel log.

Với cgroup v2, các file sau có thể cung cấp bằng chứng:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.peak
```

Tên file và quyền truy cập phụ thuộc cách container được mount. `memory.events` có thể cho biết số lần `oom` và `oom_kill`; `memory.peak` cho biết peak memory nếu kernel hỗ trợ. Trong Kubernetes, xem trạng thái container và sự kiện của pod để xác nhận `OOMKilled`.

### 11.1. Lập ngân sách toàn tiến trình

Container memory không chỉ là heap. Một ngân sách tổng thể cần tính đến:

- Java heap.
- Metaspace và compressed class space.
- Code cache và cấu trúc GC.
- Platform thread stack.
- Direct/mapped buffer và native library.
- JNI, profiler/agent và memory mapping.
- Bộ nhớ của tiến trình phụ trong cùng cgroup.
- Headroom cho burst và dao động vận hành.

Không đặt `-Xmx` bằng toàn bộ memory limit. Nếu heap còn trống nhưng container bị OOMKilled, hãy tìm phần native/off-heap và các thành phần khác thay vì chỉ nhìn heap dashboard.

## 12. Các lỗi dễ nhầm với OutOfMemoryError

Không phải mọi lỗi liên quan tài nguyên đều là OOME:

| Triệu chứng | Loại lỗi | Cần kiểm tra |
|---|---|---|
| `StackOverflowError` | Stack của thread bị tràn do đệ quy hoặc stack frame quá sâu | Recursion, vòng gọi lặp, `-Xss`; không đồng nhất với heap OOME |
| `Too many open files` / `EMFILE` | File descriptor/process limit | File/socket không đóng, ulimit, số descriptor |
| Connection pool timeout | Không mượn được connection trong thời gian cho phép | Active/idle, pending borrower, connection leak, query latency |
| Thread pool rejection | Executor không nhận thêm task | Queue capacity, active worker, arrival/service rate |
| Container CPU throttling | Hết CPU quota trong khoảng đo | CPU quota, throttling, runnable threads; không phải OOME trực tiếp |

Các lỗi này vẫn có thể dẫn tới backlog, tăng object retention hoặc OOME về sau. Hãy phân biệt triệu chứng ban đầu với hậu quả dây chuyền.

## 13. Quy trình triage khi gặp OOME

### Bước 1: Ghi nhận chính xác lỗi

- Lưu toàn bộ thông điệp OOME, stack trace và `Caused by`.
- Ghi timestamp, PID, process uptime, build ID, JDK và JVM flags.
- Xác định tiến trình có tự phát OOME hay bị kernel/container kill.
- Ghi request/task đang chạy, traffic và deployment event.

### Bước 2: Xác định vùng tài nguyên

Phân loại theo thông điệp: heap, array, metaspace/class space, direct buffer, native thread, native allocation hoặc memory mapping. Nếu không có OOME nhưng container restart, kiểm tra OOMKilled/cgroup trước.

### Bước 3: Thu thập bằng chứng tương ứng

| Vùng | Bằng chứng ưu tiên |
|---|---|
| Heap | GC log, heap info, heap dump, class histogram, dominator tree |
| Metaspace/class space | Class count, ClassLoader, metaspace metrics, class unloading |
| Direct buffer | BufferPoolMXBean, `MaxDirectMemorySize`, direct pool usage |
| Native thread | Thread dump, thread count, `-Xss`, OS/pids limit |
| Native memory | NMT, RSS, cgroup, fatal error log, native profiler |
| Container | memory current/peak/events, OOMKilled status, kernel event |

### Bước 4: Tìm nguyên nhân thay vì chỉ tăng giới hạn

Đối chiếu số liệu với request rate, concurrency, payload size, queue, cache, session và dependency. Xác định tài nguyên tăng do tải hợp lệ, object retention, allocation burst, cấu hình quá thấp hay giới hạn hệ điều hành.

### Bước 5: Khắc phục và xác minh

Sửa lifecycle/retention, giới hạn queue/pool, giảm allocation, điều chỉnh concurrency hoặc thay đổi ngân sách sau khi đã xác định nguyên nhân. Chạy lại workload đại diện, quan sát resource metrics và kiểm tra không còn tăng liên tục.

## 14. Thu thập heap dump và log OOME an toàn

Với HotSpot, có thể cấu hình:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/tmp/java-heap-dumps
```

JVM sẽ cố ghi heap dump khi gặp OOME liên quan heap theo khả năng của runtime. Cần bảo đảm đường dẫn tồn tại, quyền ghi và dung lượng đĩa đủ lớn. Heap dump có thể gần bằng kích thước heap và chứa dữ liệu nhạy cảm; giới hạn quyền truy cập, thời gian lưu và quy trình xóa theo chính sách.

Heap dump hữu ích nhất với heap OOME. Với direct memory, native thread hoặc native allocation failure, heap dump có thể không giải thích phần bộ nhớ đang cạn và bản thân thao tác dump cũng cần tài nguyên. Đừng coi heap dump là bằng chứng duy nhất cho mọi loại OOME.

Một số tùy chọn như `-XX:+ExitOnOutOfMemoryError` hoặc `-XX:+CrashOnOutOfMemoryError` có thể được dùng để quy định hành vi khi OOME xảy ra, tùy JDK. Chọn chính sách restart/crash có chủ đích và kiểm tra khả năng thu thập log/dump trước khi bật. Một JVM đã ném OOME có thể ở trạng thái không đáng tin cậy để tiếp tục phục vụ request; không nên bắt `OutOfMemoryError` chung rồi mặc định tiếp tục xử lý như bình thường.

## 15. Các lỗi xử lý thường gặp

- **Coi mọi OOME là heap leak:** thông điệp có thể chỉ ra direct memory, metaspace hoặc native thread. Phân loại vùng trước khi điều tra.
- **Tăng `-Xmx` ngay:** có thể làm container OOMKilled hoặc che giấu retention. Lập ngân sách toàn tiến trình.
- **Chỉ xem heap dashboard:** native memory và direct buffer có thể tăng trong khi heap ổn định. Đo RSS, NMT và BufferPoolMXBean.
- **Nhầm exit code 137 với bằng chứng duy nhất của OOM:** xác nhận cgroup event và container status.
- **Bỏ qua OS/pids limit:** `unable to create native thread` có thể do giới hạn hệ điều hành dù heap còn trống.
- **Tắt GC overhead limit:** có thể khiến JVM lãng phí thời gian GC mà không phục hồi được năng lực xử lý.
- **Tăng `MaxDirectMemorySize` mà không kiểm tra pool:** có thể trì hoãn direct memory exhaustion và đẩy container tới OOM.
- **Chụp heap dump lặp lại khi tiến trình gần cạn bộ nhớ:** dump có thể cần thêm tài nguyên và làm sự cố nặng hơn.
- **Tiếp tục phục vụ sau OOME mà không đánh giá trạng thái:** cấu trúc runtime hoặc tài nguyên có thể đã không còn đáng tin cậy.

## 16. Checklist điều tra OOME

- Đã lưu toàn bộ thông điệp, stack trace, timestamp và JDK version chưa?
- Process tự ném OOME hay bị kernel/container kill?
- Thông điệp chỉ rõ heap, metaspace, direct buffer, native thread hay native allocation không?
- Heap used/committed/max và occupancy sau GC đang ở mức nào?
- Allocation rate, live set, queue depth và concurrency có tăng không?
- Direct/mapped buffer pool có tăng bất thường không?
- Class count, ClassLoader và metaspace có tăng liên tục không?
- Thread count, stack size và pids limit có gần giới hạn không?
- RSS, cgroup memory, memory events và native allocation có được đối chiếu không?
- Heap dump/NMT/fatal error log có thể thu thập an toàn và đủ dung lượng không?
- Biện pháp sửa có xử lý nguyên nhân và được xác minh dưới workload đại diện không?

## 17. Kết luận

Thông điệp `OutOfMemoryError` thường cho biết vùng tài nguyên mà JVM không thể cấp phát, nhưng không tự xác định nguyên nhân gốc. `Java heap space` và `GC overhead limit exceeded` hướng tới heap/GC; `Metaspace` và `Compressed class space` hướng tới class metadata; `Direct buffer memory` hướng tới direct memory; `unable to create native thread` hướng tới thread stack và giới hạn OS; `Native memory allocation failed` hoặc `Map failed` cần kiểm tra native memory và address space.

Container `OOMKilled` là một trường hợp khác: kernel có thể kết thúc JVM trước khi Java kịp ghi OOME. Hãy ghép thông điệp lỗi với GC log, heap dump, NMT, BufferPoolMXBean, thread dump và cgroup metrics để xác định đúng vùng cạn. Chỉ điều chỉnh heap, direct memory, thread hoặc giới hạn container sau khi đã hiểu nhu cầu hợp lệ, vòng đời tài nguyên và headroom của toàn tiến trình.
