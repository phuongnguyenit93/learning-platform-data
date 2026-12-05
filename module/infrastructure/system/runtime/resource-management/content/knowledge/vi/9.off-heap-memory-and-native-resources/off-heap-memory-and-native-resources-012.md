# Đo footprint native trước khi mở rộng concurrency

## Vì sao phải đo native footprint trước khi tăng số tác vụ đồng thời?

Tăng concurrency thường làm tăng throughput cho đến khi một tài nguyên trở thành nút thắt. Với ứng dụng Java, nút thắt có thể là CPU, connection pool hoặc heap, nhưng cũng có thể là native memory: direct buffer, thread stack, metaspace, code cache, JNI allocation, memory mapping và bộ nhớ do thư viện bên thứ ba cấp phát.

Heap có thể còn nhiều dung lượng trong khi RSS của tiến trình hoặc memory usage của container đã gần giới hạn. Nếu chỉ nhìn `-Xmx` hoặc heap used rồi tăng worker, ứng dụng có thể bị OOMKilled, không tạo được native thread hoặc gặp lỗi cấp phát direct buffer. Một số allocation native còn không xuất hiện đầy đủ trong công cụ theo dõi nội bộ JVM.

Trước khi mở rộng concurrency, cần đo **mức nền sau warm-up, phần bộ nhớ tăng thêm theo số tác vụ đồng thời, peak trong burst và headroom còn lại ở container**. Kết quả phải được đối chiếu từ nhiều lớp: JVM/JMX, Native Memory Tracking, process RSS/PSS và cgroup. Không có một metric riêng lẻ đại diện cho toàn bộ native footprint.

## 1. Native footprint là gì?

Trong bài này, *native footprint* là cách gọi thực hành cho phần bộ nhớ của tiến trình không được phản ánh đầy đủ bởi Java heap. Nó có thể gồm các vùng do JVM quản lý và các vùng do thư viện native hoặc hệ điều hành hỗ trợ.

| Thành phần | Ví dụ | Cách quan sát phù hợp |
|---|---|---|
| Direct buffer | `ByteBuffer.allocateDirect()`, direct buffer pool | `BufferPoolMXBean`, JMX, RSS/cgroup |
| Thread stack | Stack của platform thread và cấu trúc thread native | Thread count, NMT Thread, RSS/PSS, cgroup PID |
| Metaspace | Class metadata, classloader data | `MemoryPoolMXBean`, class loading/unloading, NMT Class |
| Code cache | Mã máy JIT đã biên dịch | Memory pool/code cache diagnostics, NMT Code |
| JVM runtime/GC | GC structures, compiler, symbol, internal allocations | NMT summary/diff |
| JNI và thư viện native | `malloc`, native buffer, codec, TLS, database driver | Metric riêng của thư viện, native allocation profiler, RSS/cgroup |
| Memory mapping | File mapping, shared memory | `/proc/<pid>/smaps_rollup`, `smaps`, cgroup `memory.stat` |
| Bộ nhớ kernel/cgroup | Một số kernel memory, socket buffer và file cache được charge | Cgroup `memory.current`, `memory.stat` |

Không phải mọi thành phần đều hoàn toàn tách biệt trong cách hệ điều hành ghi nhận. Một trang nhớ có thể được chia sẻ; RSS có thể tính trang shared cho từng process; cgroup có quy tắc charge riêng. Vì vậy, không cộng tất cả các dòng trong bảng để tạo ra tổng bộ nhớ. Hãy dùng metric thành phần để giải thích xu hướng và dùng cgroup memory để kiểm tra tổng ngân sách container.

### 1.1. Phân biệt reserved, committed, used và resident

Các công cụ JVM và hệ điều hành có thể dùng những khái niệm khác nhau:

- **Reserved**: không gian địa chỉ ảo được dành trước. Nó không có nghĩa toàn bộ vùng đó đã chiếm RAM vật lý.
- **Committed**: vùng nhớ JVM đã cam kết có thể sử dụng theo quản lý của JVM/OS. Committed không nhất thiết bằng lượng trang đang resident.
- **Used**: lượng dữ liệu hoặc vùng được báo đang sử dụng trong một pool cụ thể. Ý nghĩa phụ thuộc API và loại pool.
- **RSS**: trang nhớ của process hiện resident trong RAM; có thể bao gồm heap, native, stack và shared mapping.
- **PSS**: trang shared được phân bổ theo tỷ lệ giữa các process cùng ánh xạ, giúp tránh một phần việc đếm trùng khi so sánh process.
- **Cgroup memory current**: lượng memory đang được charge cho cgroup theo accounting của kernel; phạm vi có thể bao gồm anonymous memory, file cache và các thành phần khác.

Không lấy `reserved` hoặc `committed` làm số RAM vật lý. Cũng không lấy `RSS - heap used` làm phép đo native chính xác: heap used không đồng nhất với resident heap pages, và RSS còn chịu ảnh hưởng của shared mapping, page residency cùng các vùng khác.

### 1.2. Footprint nền và footprint tăng thêm

Một JVM có footprint ngay cả khi chưa xử lý request: runtime, GC, compiler, class metadata, thread nền, cache và các thư viện đã nạp. Gọi đây là **baseline**. Khi tăng concurrency, ta quan tâm phần tăng thêm so với baseline.

Với một mức concurrency (n), có thể định nghĩa:

\[
\Delta M(n)=M(n)-M(0)
\]

Trong đó `M(0)` là mức đo khi ứng dụng đã warm-up nhưng chưa có workload mục tiêu đang chạy; `M(n)` là mức đo khi có `n` tác vụ mục tiêu đồng thời ở trạng thái ổn định. Chỉ số `M` phải được ghi rõ là cgroup memory, RSS/PSS hay một nhóm native cụ thể. Không trộn các loại metric trong cùng phép trừ.

## 2. Những nguồn native memory tăng theo concurrency

### 2.1. Direct buffer

Nhiều worker có thể đồng thời giữ buffer để đọc/ghi network, file hoặc xử lý dữ liệu. Nếu mỗi tác vụ giữ nhiều buffer hoặc buffer lớn, tổng direct memory tăng gần theo số tác vụ đang hoạt động.

Footprint direct buffer phụ thuộc:

- Kích thước mỗi buffer và số buffer mỗi tác vụ.
- Số tác vụ cùng giữ buffer tại một thời điểm.
- Buffer được cấp phát mới hay mượn từ pool.
- Thời gian giữ buffer, bao gồm thời gian chờ I/O bất đồng bộ.
- Buffer có được trả về pool sau khi completion hay không.

Một pool có capacity cố định có thể làm footprint tăng trong giai đoạn khởi động pool rồi ổn định. Nếu pool không có giới hạn hoặc lease không được trả, footprint có thể tiếp tục tăng theo tải.

Trên HotSpot, có thể đặt giới hạn cho direct buffer memory bằng tùy chọn như:

```bash
-XX:MaxDirectMemorySize=256m
```

Giới hạn này áp dụng cho direct buffer allocation do JVM quản lý theo implementation; nó không giới hạn mọi native allocation từ JNI, allocator của thư viện bên thứ ba, thread stack hoặc metaspace. Giá trị mặc định và cách tính cần được xác minh trên đúng JDK/vendor đang chạy. Khi đo, ghi lại flag thực tế thay vì chỉ ghi cấu hình mong muốn.

### 2.2. Thread stack và tài nguyên thread

Tăng số platform thread thường làm tăng native stack reservation/commit và các cấu trúc quản lý thread. Không nên tính chính xác bằng `thread count × -Xss`, vì stack có thể được reserve và commit theo cách phụ thuộc JVM/OS, chỉ một phần trang được chạm và còn có guard page cùng metadata.

Virtual thread không có native stack cố định giống platform thread. Tuy nhiên, virtual thread vẫn có thể giữ object graph, buffer, request context, connection lease và continuation state. Khi đánh giá concurrency, phải theo dõi cả số platform thread/carrier thread lẫn số tác vụ và lượng tài nguyên mà tác vụ giữ.

### 2.3. Metaspace và code cache

Giai đoạn warm-up có thể làm class loading, proxy generation và JIT compilation tăng. Nếu đo ngay sau khi ứng dụng khởi động, ta có thể nhầm mức tăng bình thường này với native footprint do concurrency.

Metaspace tăng theo class được nạp và vòng đời classloader; code cache tăng khi JIT biên dịch method nóng. Nếu concurrency làm tăng số class động, tạo nhiều proxy hoặc thay đổi code path nóng, các vùng này cũng có thể thay đổi. Cần đo baseline sau warm-up và theo dõi class loading/code cache theo thời gian.

### 2.4. JNI và thư viện native

Thư viện compression, TLS, image/video codec, database driver hoặc SDK native có thể cấp phát bộ nhớ qua allocator riêng hoặc `malloc`. Những allocation này không nhất thiết xuất hiện đầy đủ trong NMT hay `BufferPoolMXBean`.

Nếu mỗi tác vụ mở một native context, decoder, SSL session hoặc handle riêng, concurrency có thể làm số context tăng tuyến tính. Nếu thư viện có cache/arena riêng, footprint có thể tăng theo đợt và không giảm ngay sau khi tác vụ kết thúc vì allocator giữ memory để tái sử dụng.

### 2.5. Memory mapping và page cache

Tác vụ file có thể mở nhiều mapping hoặc chạm nhiều trang file. RSS/PSS và cgroup `memory.stat` có thể thay đổi dù Java heap gần như không đổi. Phân biệt file-backed pages, anonymous memory và shared mapping giúp xác định mức tăng thuộc buffer ứng dụng, mapping hay cache của kernel.

## 3. Công cụ đo ở từng lớp

Không có một công cụ duy nhất trả lời đầy đủ câu hỏi “native footprint là bao nhiêu?”. Nên thu thập các góc nhìn bổ sung nhau.

| Công cụ/metric | Quan sát tốt | Giới hạn cần nhớ |
|---|---|---|
| `BufferPoolMXBean` | Count/capacity/used của direct và mapped buffer pool mà JVM công bố | Không thấy mọi native allocation từ thư viện ngoài |
| `MemoryPoolMXBean` | Heap, metaspace, code cache và các pool JVM công bố | Không phải tổng native memory |
| Native Memory Tracking (NMT) | Nhiều nhóm native allocation do HotSpot quản lý | Không theo dõi đầy đủ mọi allocation của thư viện native bên thứ ba |
| JFR | Allocation, GC, thread, class loading và hoạt động runtime | Không phải native allocator profiler tổng quát |
| `/proc/<pid>/smaps_rollup` | RSS/PSS và phân loại mapping của process trên Linux | Snapshot theo process; cần hiểu shared mapping |
| Cgroup `memory.current`/`memory.stat` | Memory được charge cho container/cgroup | Bao gồm các loại memory khác nhau theo kernel accounting |
| Native allocation profiler | Allocation stack của native code nếu công cụ/allocator hỗ trợ | Có overhead, cần quyền và cấu hình phù hợp |

## 4. Thu thập số liệu từ JVM

### 4.1. Bật Native Memory Tracking từ lúc khởi động

HotSpot cung cấp Native Memory Tracking để theo dõi nhiều nhóm native allocation của JVM. NMT phải được bật khi khởi động tiến trình:

```bash
-XX:NativeMemoryTracking=summary
```

Có thể dùng `detail` để xem chi tiết hơn, nhưng chi phí theo dõi cao hơn. Nên chọn mức phù hợp với mục tiêu đo và ghi lại cấu hình trong kết quả thử nghiệm.

Các lệnh thường dùng:

```bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
```

Quy trình cơ bản:

1. Sau warm-up và khi workload mục tiêu chưa chạy, lấy `baseline`.
2. Chạy workload ở một mức concurrency xác định.
3. Chờ trạng thái ổn định, rồi lấy `summary.diff`.
4. So sánh các nhóm như Thread, Class, Code, GC, Compiler, Internal và các nhóm JVM công bố khác.
5. Lặp lại ở nhiều mức concurrency với cùng điều kiện thử nghiệm.

NMT phân biệt reserved và committed trong báo cáo. Reserved không phải RSS; committed cũng không nhất thiết resident hoàn toàn. NMT hữu ích để biết vùng nào của JVM tăng, nhưng phải đối chiếu với RSS/cgroup để biết ảnh hưởng lên ngân sách RAM thực tế.

### 4.2. Đọc direct buffer pool bằng JMX

`BufferPoolMXBean` cung cấp số lượng buffer, tổng capacity và memory used của các buffer pool JVM công bố. Ví dụ:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

void printBufferPools() {
    for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
            BufferPoolMXBean.class)) {
        System.out.printf(
                "%s count=%d capacity=%d MiB used=%d MiB%n",
                pool.getName(),
                pool.getCount(),
                pool.getTotalCapacity() / 1024 / 1024,
                pool.getMemoryUsed() / 1024 / 1024);
    }
}
```

Tên pool thường có `direct` và `mapped`, nhưng không nên hard-code giả định rằng mọi JVM chỉ có đúng hai pool hoặc tên luôn giống nhau. Lấy danh sách thực tế và gắn timestamp cho mỗi lần sample.

Nếu count/capacity/used tăng cùng số tác vụ và giảm sau khi tác vụ kết thúc hoặc pool được thu hồi, direct buffer có thể là thành phần tăng theo concurrency. Nếu metric không giảm ngay, cần phân biệt buffer còn reachable, cleanup chưa diễn ra và buffer được giữ trong pool để tái sử dụng.

### 4.3. Thu thập memory pool và thread count

`MemoryPoolMXBean` giúp theo dõi metaspace và code cache theo cách JVM công bố; `ThreadMXBean` giúp theo dõi số thread JVM đang sống và peak thread count.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.ThreadMXBean;

void printJvmMemoryAndThreads() {
    for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
        MemoryUsage usage = pool.getUsage();
        if (usage != null) {
            System.out.printf(
                    "%s used=%d MiB committed=%d MiB max=%d MiB%n",
                    pool.getName(),
                    usage.getUsed() / 1024 / 1024,
                    usage.getCommitted() / 1024 / 1024,
                    usage.getMax() < 0 ? -1 : usage.getMax() / 1024 / 1024);
        }
    }

    ThreadMXBean threads = ManagementFactory.getThreadMXBean();
    System.out.printf("liveThreads=%d peakThreads=%d%n",
            threads.getThreadCount(), threads.getPeakThreadCount());
}
```

Số thread của `ThreadMXBean` là góc nhìn JVM. Khi cần đối chiếu với native thread của process, xem thêm `Threads` trong `/proc/<pid>/status` hoặc `nlwp` trong `ps`. Virtual thread count có thể lớn hơn số platform/native thread; tùy JDK, cần metric riêng cho virtual thread nếu workload sử dụng chúng.

## 5. Đo process footprint trên Linux

### 5.1. RSS, PSS và smaps

Các lệnh sau cho góc nhìn nhanh:

```bash
ps -o pid,rss,vsz,nlwp,pcpu,comm -p <pid>
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
```

Trong đó:

- `VmRSS`/RSS cho biết trang resident của process.
- `VmSize`/VSZ phản ánh không gian địa chỉ ảo, có thể gồm vùng reserve chưa resident.
- `Threads`/`nlwp` cho biết số thread native/process theo góc nhìn OS.
- `Pss` phân bổ trang shared theo tỷ lệ giữa các process ánh xạ.
- Các trường anonymous, private/shared và file-backed trong `smaps_rollup` giúp phân biệt loại mapping.

RSS là chỉ số hữu ích để theo dõi process nhưng có thể đếm trang shared trong RSS của nhiều process. Nếu cộng RSS của JVM và sidecar, có thể đếm trùng. PSS hữu ích khi phân tích footprint theo process; cgroup memory vẫn là số cần xem khi quyết định container có chạm limit hay không.

### 5.2. Không suy ra native memory bằng phép trừ đơn giản

Một cách tính thường bị dùng sai là:

```text
native = process RSS - Java heap used
```

Phép trừ này không cho native footprint chính xác vì:

- Heap used là object đang dùng, không phải resident heap pages.
- Heap committed/reserved có thể lớn hơn used và có thể chỉ một phần đã được chạm.
- RSS gồm shared library/mapping và trang shared theo quy tắc của OS.
- RSS có thể chứa page cache/mapped pages, allocator arena và vùng không được NMT phân loại.
- Một số trang heap có thể chưa resident, trong khi một số vùng native đã resident.

Hãy dùng NMT/JMX để phân tích các thành phần JVM, smaps để phân tích process mapping và cgroup để kiểm tra tổng ngân sách. Phần chênh lệch chưa giải thích được là tín hiệu cần điều tra, không phải phép đo native chính xác.

## 6. Đo container footprint bằng cgroup

Trên Linux cgroup v2, các file thường dùng nằm trong mount cgroup tương ứng:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

- `memory.current`: lượng memory hiện đang được charge cho cgroup.
- `memory.max`: giới hạn memory; giá trị `max` biểu thị không đặt giới hạn tại file đó.
- `memory.stat`: các thành phần accounting như anonymous/file và một số loại kernel memory tùy kernel.
- `memory.events`: các bộ đếm sự kiện áp lực/giới hạn/OOM tùy kernel.
- `pids.current` và `pids.max`: số PID hiện tại và giới hạn PID của cgroup.

Path có thể là cgroup con thay vì `/sys/fs/cgroup` gốc; phải xác định cgroup của process/container trước khi đọc. Cgroup v1 có tên file và cách tổ chức khác. Trên Kubernetes, metric container memory và sự kiện `OOMKilled` có thể được đối chiếu qua nền tảng giám sát hoặc `kubectl describe pod` nếu có quyền.

`memory.current` phù hợp để xem container còn bao nhiêu ngân sách trước memory limit, nhưng nó không nói riêng native memory. `memory.stat` giúp hiểu phần tăng thuộc anonymous, file cache hay các nhóm khác; đối chiếu cùng NMT/JMX mới xác định được thành phần ứng dụng.

## 7. Quy trình đo có kiểm soát trước khi tăng concurrency

Đo native footprint phải là một thử nghiệm có điều kiện lặp lại được. Nếu thay đổi JDK, GC, heap size, request mix và concurrency cùng lúc, không thể biết yếu tố nào tạo ra khác biệt.

### 7.1. Ghi lại môi trường

Trước mỗi lượt đo, ghi:

- JDK vendor/version và JVM flags thực tế.
- GC đang dùng, `-Xms`, `-Xmx`, `-XX:MaxDirectMemorySize`, `-XX:MaxMetaspaceSize`, `-XX:ReservedCodeCacheSize`, `-Xss` và NMT level.
- CPU request/limit, memory limit, cgroup version và PID limit.
- Số worker, queue capacity, pool size và timeout.
- Phiên bản thư viện native, driver, TLS/codec và cấu hình allocator nếu biết.
- Loại workload, kích thước payload, tỷ lệ request và thời gian chạy.

Có thể lấy một phần thông tin bằng:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
```

Không đưa credential, payload hoặc thông tin nhạy cảm vào log thử nghiệm.

### 7.2. Warm-up trước khi lấy baseline

Khởi động ứng dụng và chạy workload warm-up đủ để:

- JIT biên dịch các method nóng.
- Class loading và proxy generation chính ổn định.
- Connection pool, HTTP client và buffer pool đạt trạng thái dự kiến.
- Cache nghiệp vụ có mức dữ liệu nền đại diện.
- Số thread nền và worker pool đã được tạo.

Nếu lấy baseline ngay sau khi process khởi động, mức tăng do JIT/class loading/khởi tạo pool có thể bị nhầm là footprint của concurrency. Cũng không nên warm-up bằng workload quá nhỏ nếu production có đường code hoặc kích thước dữ liệu khác.

### 7.3. Lấy baseline ở trạng thái ổn định

Khi workload mục tiêu đã dừng và ứng dụng ở trạng thái nền ổn định:

1. Ghi `memory.current`, `memory.max`, `memory.stat` và process RSS/PSS.
2. Ghi heap used/committed, memory pools, direct/mapped buffer pools và thread count.
3. Lấy NMT summary và tạo NMT baseline.
4. Ghi timestamp, thời gian từ lúc start và trạng thái cache/pool.
5. Lặp sample trong một khoảng đủ dài để xác định dao động nền.

Baseline không có nghĩa heap phải bằng zero. Nó phản ánh ứng dụng đã warm-up và đang giữ các object/cache/runtime cần thiết khi chưa có workload mục tiêu.

### 7.4. Tăng concurrency theo từng bậc

Chạy cùng một workload ở các mức concurrency, ví dụ 1, 2, 4, 8, 12 và 16. Mỗi mức cần đủ thời gian để đạt plateau, không chỉ lấy một snapshot ngay sau khi tăng worker.

Ở mỗi mức, ghi:

- Số tác vụ active và số platform/virtual thread liên quan.
- Buffer pool count/capacity/used.
- NMT summary/diff theo nhóm.
- RSS/PSS của process và `memory.current` của cgroup.
- Heap after GC, allocation rate, GC pause và class loading.
- Throughput, p95/p99 latency, CPU usage/throttling, queue depth và lỗi.

Giữ nguyên kích thước input và request mix khi muốn đo quan hệ với concurrency. Sau đó chạy thêm workload hỗn hợp hoặc payload lớn để kiểm tra biên an toàn.

### 7.5. Đo peak và steady state

Native memory không nhất thiết giảm ngay sau khi tác vụ hoàn tất. Buffer pool có thể giữ buffer để tái sử dụng; native allocator có thể giữ arena; thread pool giữ worker; RSS có thể không giảm dù vùng nhớ đã sẵn sàng tái sử dụng.

Vì vậy, ghi cả:

- **Peak**: mức cao nhất trong burst hoặc khi tất cả tác vụ cùng đạt giai đoạn giữ nhiều tài nguyên.
- **Steady state**: mức dao động sau khi workload chạy ổn định.
- **Post-load**: mức sau khi giảm tải và chờ cleanup/GC/idle eviction theo chính sách.

Nếu post-load không giảm, cần xác định bộ nhớ còn reachable, đang nằm trong pool/allocator để tái sử dụng hay thực sự bị leak. Không kết luận leak chỉ vì RSS không trở về baseline ngay.

## 8. Ước lượng native memory tăng thêm trên mỗi tác vụ

### 8.1. Dùng chênh lệch và độ dốc

Giả sử `N(n)` là một metric native thành phần (ví dụ direct buffer used hoặc NMT Thread committed) ở concurrency `n`. Mức tăng so với baseline là:

\[
\Delta N(n)=N(n)-N(0)
\]

Trong vùng concurrency mà mức tăng gần tuyến tính, có thể ước lượng phần tăng thêm trên mỗi tác vụ bằng độ dốc:

\[
m_N\approx\frac{N(n_2)-N(n_1)}{n_2-n_1}
\]

Không nên chỉ dùng một cặp điểm nếu số liệu nhiễu. Tốt hơn là lấy nhiều mức concurrency và ước lượng slope bằng hồi quy tuyến tính trên vùng ổn định. Dùng percentile cao hoặc confidence margin để tránh lập kế hoạch theo mức trung bình quá lạc quan.

### 8.2. Không giả định footprint luôn tuyến tính

Footprint có thể tăng theo bậc hoặc phi tuyến:

- Thread pool tạo worker đến một ngưỡng rồi ổn định.
- Buffer pool tăng capacity theo block rồi tái sử dụng.
- Allocator mở thêm arena khi concurrency tăng.
- Cache tăng theo working set và sau đó chạm giới hạn.
- Một ngưỡng tải khiến thư viện tạo thêm context hoặc chuyển sang đường xử lý khác.
- GC hoặc memory pressure làm thay đổi thời gian object sống và số tác vụ cùng giữ dữ liệu.

Nếu đồ thị có bước nhảy, hãy tìm cơ chế tạo bước nhảy thay vì dùng slope trung bình trên toàn dải. Có thể cần nhiều budget riêng: một phần cố định cho pool/thread, một phần theo tác vụ và một phần dự phòng cho burst.

### 8.3. Phân biệt native increment và total container increment

NMT/JMX giúp phân tích native thành phần; cgroup `memory.current` phản ánh tổng memory được charge. Khi tính khả năng mở rộng, không cộng NMT, direct buffer và RSS vào nhau vì chúng có thể mô tả các phần đã nằm trong cùng footprint.

Để tính giới hạn memory của container, dùng chênh lệch cgroup memory theo concurrency. Để giải thích phần tăng, dùng NMT, BufferPoolMXBean, thread count, smaps và metric native library. Hai phép đo phục vụ hai câu hỏi khác nhau.

## 9. Tính concurrency an toàn từ số đo

Giả sử:

- `L`: memory limit của container.
- `B0`: cgroup memory baseline sau warm-up.
- `S`: safety margin dành cho burst, biến động, kernel accounting và sai số đo.
- `m_task`: mức tăng memory cgroup biên trên mỗi tác vụ đồng thời trong vùng đã đo.

Một ước lượng sơ bộ cho giới hạn theo memory là:

\[
N_{memory}=\left\lfloor\frac{L-B_0-S}{m_{task}}\right\rfloor
\]

Đây là ước lượng khi workload và footprint tăng gần tuyến tính trong vùng đo. Nếu có thành phần fixed-size hoặc bậc thang, cần mô hình hóa riêng thay vì áp công thức đơn giản.

Giới hạn vận hành cuối cùng còn phải xét CPU, connection pool, thread/PID, downstream capacity và latency:

\[
N_{safe}=\min(N_{memory},N_{CPU},N_{connections},N_{threads},N_{service})
\]

Các giới hạn phải được quy đổi về mức concurrency tương ứng trước khi so sánh. Không dùng phép tính này để thay thế load test; đây là điểm khởi đầu để chọn mức thử nghiệm và đặt guardrail.

### 9.1. Ví dụ tính toán

Một container có memory limit 2.048 MiB. Sau warm-up, cgroup memory baseline là 930 MiB. Nhóm vận hành giữ lại 250 MiB làm headroom cho burst, dao động và các process khác. Khi thử concurrency tăng dần, cgroup memory tăng khoảng 52 MiB cho mỗi tác vụ trong vùng 2–8 tác vụ; dùng mức bảo thủ `m_task = 55 MiB`.

\[
N_{memory}=\left\lfloor\frac{2048-930-250}{55}\right\rfloor=15
\]

Nếu CPU budget chỉ cho phép 8 tác vụ, connection pool cho phép 12 lease đồng thời và giới hạn worker là 10, thì:

\[
N_{safe}=\min(15,8,12,10)=8
\]

Con số 8 là giới hạn ban đầu để kiểm thử. Trước khi triển khai, cần chạy tải hỗn hợp và burst để xác nhận p99, throttling, queue wait, direct buffer, NMT và cgroup memory vẫn nằm trong ngân sách.

### 9.2. Headroom không phải phần bộ nhớ “có thể dùng hết”

Không đặt concurrency đến mức dự báo vừa chạm memory limit. Cần chừa margin cho input lớn bất thường, GC/allocator behavior, sidecar, page cache, spike tạm thời và sai số lấy mẫu. Safety margin phải dựa trên độ biến động quan sát được và yêu cầu phục hồi, không chọn một tỷ lệ tùy ý rồi coi là an toàn.

## 10. Ví dụ thu thập số liệu theo một lượt thử nghiệm

Một bảng dữ liệu nên có dạng:

| Concurrency | Direct buffer used | NMT Thread committed | NMT Class/Code | Process RSS | Cgroup memory | p99 latency |
|---:|---:|---:|---:|---:|---:|---:|
| 0 (baseline) | 48 MiB | 36 MiB | 92 MiB | 780 MiB | 930 MiB | — |
| 1 | 54 MiB | 38 MiB | 92 MiB | 825 MiB | 980 MiB | 120 ms |
| 2 | 60 MiB | 40 MiB | 92 MiB | 870 MiB | 1.030 MiB | 125 ms |
| 4 | 72 MiB | 44 MiB | 93 MiB | 960 MiB | 1.130 MiB | 140 ms |
| 8 | 96 MiB | 52 MiB | 94 MiB | 1.150 MiB | 1.340 MiB | 190 ms |

Số liệu trên chỉ minh họa cách tổ chức bảng, không phải benchmark thực tế. Direct buffer và NMT Thread là thành phần giải thích; cgroup memory là metric tổng để đối chiếu giới hạn. Không cộng các cột thành phần vào cgroup memory vì chúng có thể đã nằm trong số tổng.

Nếu từ concurrency 4 lên 8, cgroup tăng 210 MiB cho 4 tác vụ, mức tăng biên trung bình là 52,5 MiB/tác vụ. Đồng thời direct buffer tăng 24 MiB và NMT Thread tăng 8 MiB. Phần còn lại có thể đến từ heap live set, native/runtime khác, page cache hoặc accounting của cgroup. Cần đối chiếu heap after GC và `memory.stat` để giải thích phần chênh lệch.

Nếu p99 tăng mạnh ở concurrency 8, dù memory còn dưới limit, có thể connection pool, CPU hoặc downstream đã trở thành nút thắt. Không mở rộng chỉ vì còn headroom memory.

## 11. Native allocation profiler và giới hạn của NMT

NMT rất hữu ích cho allocation do HotSpot quản lý, nhưng không phải công cụ theo dõi mọi lệnh `malloc` trong process. Nếu RSS/cgroup tăng đáng kể mà NMT/JMX không giải thích được, hãy kiểm tra:

- Thư viện JNI hoặc native SDK có API metric riêng không.
- Thư viện dùng allocator riêng như jemalloc/tcmalloc hay arena nội bộ không.
- Có thể bật profiling allocator hoặc dùng công cụ như heaptrack trên môi trường thử nghiệm không.
- Có thể dùng eBPF/native allocation tracing phù hợp với kernel và quyền hệ thống không.
- Có mapping tăng trong `/proc/<pid>/smaps` mà NMT không phân loại không.

Native profiler thường có overhead và có thể thay đổi timing/allocation behavior. Chỉ dùng trong môi trường thử nghiệm hoặc cửa sổ quan sát đã được đánh giá; ghi rõ công cụ, sampling rate và overhead khi so sánh kết quả.

Nếu thư viện không cung cấp metric, có thể tạo một phép đo có kiểm soát: chạy workload chỉ gọi đường native đó, đo baseline và delta RSS/cgroup theo số tác vụ, sau đó so sánh với workload không gọi thư viện. Đây là cách cô lập đóng góp tương đối, không chứng minh chính xác từng allocation stack.

## 12. Những yếu tố làm sai lệch kết quả đo

| Yếu tố | Vì sao gây sai lệch | Cách kiểm soát |
|---|---|---|
| Đo trước warm-up | JIT, class loading và pool initialization còn tăng | Warm-up theo workload đại diện |
| Thay nhiều cấu hình cùng lúc | Không xác định được nguyên nhân chênh lệch | Mỗi lần chỉ thay một biến |
| Dùng heap used làm native proxy | Không tương đương resident heap | Đo riêng JMX/NMT/RSS/cgroup |
| Dùng NMT reserved như RAM | Reserved là virtual address space | Phân biệt reserved/committed và đối chiếu RSS |
| Cộng RSS của nhiều process | Shared pages có thể bị đếm nhiều lần | Xem PSS và cgroup accounting |
| Chỉ lấy một snapshot | Bỏ lỡ peak và dao động | Lấy time series, peak và steady state |
| Không cố định payload/request mix | Mỗi concurrency có workload khác nhau | Dùng input và arrival profile giống nhau |
| Pool giữ buffer sau khi task xong | RSS/direct capacity không giảm ngay | Theo dõi active/idle buffer và lease |
| Native allocator giữ arena | RSS không giảm dù block có thể tái sử dụng | Xem allocator metrics và post-load behavior |
| Cgroup path sai | Đọc nhầm parent hoặc host cgroup | Xác định cgroup của đúng container/process |
| NMT chưa bật từ startup | Không có dữ liệu native tracking đầy đủ | Bật trước khi khởi động lượt đo |

## 13. Quy trình quyết định có nên tăng concurrency

1. **Xác nhận baseline**: heap, NMT, direct buffer, RSS/PSS và cgroup ổn định sau warm-up.
2. **Đo workload mục tiêu**: cố định payload, thời gian, request mix và mức concurrency.
3. **Tìm thành phần tăng**: đối chiếu NMT, BufferPoolMXBean, thread count, class/code pool và smaps.
4. **Đo tổng ngân sách**: dùng cgroup memory current/limit và event, ghi peak cùng steady state.
5. **Ước lượng slope**: tính marginal memory/task trong vùng ổn định và kiểm tra có bước nhảy/phi tuyến không.
6. **Kiểm tra các pool**: direct buffer, connection, thread và native context có giới hạn/metric không.
7. **Tính guardrail**: chọn concurrency thấp hơn mức dự báo chạm limit và đáp ứng CPU/downstream/latency.
8. **Load test burst**: kiểm tra input lớn, queue backlog, cancel, timeout và post-load cleanup.
9. **Triển khai tăng dần**: nâng concurrency theo từng bậc, theo dõi cgroup memory, OOM event và p99.
10. **Rollback khi vượt ngưỡng**: giảm admission/concurrency hoặc tắt đường xử lý mới trước khi container chạm memory limit.

## 14. Những nhầm lẫn thường gặp

- **“Heap còn trống thì có thể tăng worker.”** Sai: native footprint và cgroup headroom có thể đã cạn.
- **“NMT là tổng native memory của process.”** Sai: NMT không theo dõi đầy đủ mọi allocation từ thư viện bên thứ ba.
- **“RSS trừ heap used bằng native.”** Sai: hai số đo có phạm vi khác nhau.
- **“Committed bằng RAM đã dùng.”** Không nhất thiết; cần phân biệt committed với resident.
- **“Direct buffer giảm ngay khi task kết thúc.”** Không nhất thiết; buffer có thể còn reachable, cleanup chưa diễn ra hoặc được pool giữ để tái sử dụng.
- **“RSS không giảm là memory leak.”** Chưa đủ bằng chứng; allocator có thể giữ arena và pool có thể giữ capacity.
- **“Cộng NMT, direct buffer và RSS để ra tổng.”** Sai: các số đo có thể chồng lấp.
- **“Một concurrency slope dùng được cho mọi workload.”** Sai: kích thước input, cache, pool và thư viện native có thể làm footprint phi tuyến.
- **“Còn memory thì tăng concurrency sẽ tăng throughput.”** Sai: CPU, connection pool, lock, I/O hoặc downstream có thể đã bão hòa.

## 15. Checklist trước khi mở rộng concurrency

Trước khi tăng worker hoặc số request đồng thời, hãy xác nhận:

1. Đã warm-up và ghi baseline ổn định chưa?
2. NMT đã bật từ startup và có baseline/diff chưa?
3. Direct buffer count/capacity/used có được thu thập không?
4. Metaspace, code cache và thread count có được theo dõi không?
5. Có số liệu RSS/PSS và cgroup `memory.current`/limit không?
6. Native library/JNI có metric hoặc profiler phù hợp không?
7. Đã đo peak và steady state ở nhiều mức concurrency chưa?
8. Đã tính marginal memory/task và kiểm tra vùng phi tuyến chưa?
9. Safety margin có dựa trên burst và biến động thực tế không?
10. Direct buffer pool, native context, thread pool và queue có giới hạn không?
11. p95/p99, CPU throttling, connection wait và throughput có còn đạt mục tiêu không?
12. Có ngưỡng cảnh báo và phương án giảm admission/rollback trước OOM không?

## Kết luận

Đo native footprint trước khi mở rộng concurrency cần kết hợp nhiều lớp quan sát. NMT giải thích nhiều nhóm native memory do HotSpot quản lý; `BufferPoolMXBean` đo direct/mapped buffer pool; JMX theo dõi memory pool và thread; RSS/PSS cho biết process residency; cgroup memory cho biết mức sử dụng trong phạm vi container. Không một số đo nào thay thế hoàn toàn các số còn lại.

Hãy warm-up trước khi lấy baseline, tăng concurrency theo từng bậc, ghi cả peak và steady state, rồi tính mức tăng thêm trên mỗi tác vụ trong vùng ổn định. Dùng cgroup memory để tính headroom tổng, dùng NMT/JMX/native profiler để giải thích thành phần tăng, và đặt concurrency theo giới hạn nhỏ nhất giữa memory, CPU, thread, connection pool và downstream. Chỉ mở rộng khi số liệu cho thấy còn headroom, latency đạt mục tiêu và hệ thống phục hồi ổn định sau burst.
