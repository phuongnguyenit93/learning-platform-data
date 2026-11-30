# Chỉ số allocator và chẩn đoán bộ nhớ ngoài heap

Một server Netty có thể có Java heap còn nhiều nhưng vẫn gặp lỗi thiếu direct memory, hoặc process RSS tăng dù số request đang xử lý đã giảm. Những hiện tượng này thường bị gom chung thành “memory leak”, trong khi nguyên nhân có thể khác nhau: allocator đã mở rộng pool để phục vụ peak load, buffer chưa được release, outbound write đang giữ message, callback bất đồng bộ giữ retained view, TLS/native component sử dụng bộ nhớ ngoài heap, hoặc container đang chạm memory limit.

Để chẩn đoán đúng, cần quan sát **nhiều lớp số liệu**. Chỉ số của `ByteBufAllocator` mô tả bộ nhớ mà allocator Netty quản lý; `BufferPoolMXBean` phản ánh các pool NIO mà JVM công bố; heap metrics mô tả Java heap; còn RSS/cgroup cho biết process hoặc container đang chiếm bao nhiêu memory ở góc nhìn hệ điều hành. Các số liệu này **không cùng một phạm vi và không thể cộng/trừ trực tiếp**.

Bài thuộc chương **Cấp phát bộ nhớ** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục tiêu là đọc được `ByteBufAllocatorMetric` và `PooledByteBufAllocatorMetric`, hiểu các chỉ số arena, phân biệt direct memory allocator đang giữ với payload đang sống, xây dựng dashboard và quy trình chẩn đoán, sử dụng leak detector đúng lúc, đồng thời liên hệ tới reference counting, EventLoop, backpressure và kiểm thử `EmbeddedChannel`.

## 1. Vì sao phải đo nhiều lớp bộ nhớ?

Trong ứng dụng Netty, byte có thể nằm trong nhiều vùng khác nhau:

- Java heap: object ứng dụng, message DTO, một số heap-backed `ByteBuf` và metadata.
- Direct memory do Netty allocator quản lý: pooled hoặc unpooled direct `ByteBuf`.
- Direct/mapped NIO buffers do JVM công bố qua các buffer pools.
- Native memory của TLS, compression, transport hoặc thư viện native khác.
- Thread stacks, metaspace, code cache và các vùng native khác của JVM.
- Bộ nhớ file/page cache hoặc các thành phần khác mà hệ điều hành tính vào RSS/cgroup theo cách riêng.

~~~text
                    JVM / Process / Container
+----------------------------------------------------------------+
| Java heap                                                      |
|  - object, DTO, heap ByteBuf, queue                            |
|                                                                |
| Direct / off-heap                                              |
|  - Netty PooledByteBufAllocator                                |
|  - unpooled direct buffers                                     |
|  - NIO direct/mapped pools                                     |
|  - TLS/native libraries and other native allocations           |
|                                                                |
| Other process memory                                           |
|  - thread stacks, metaspace, code cache, runtime structures     |
+----------------------------------------------------------------+
                   |                         |
            JVM management APIs        OS / container metrics
            allocator metrics           RSS / cgroup usage
~~~

Không phải mọi vùng trong sơ đồ đều được một API duy nhất nhìn thấy. Ví dụ, `PooledByteBufAllocatorMetric.usedDirectMemory()` là số liệu ở **phạm vi allocator**, còn RSS là số memory process đang resident theo hệ điều hành. Hai giá trị khác nhau không nhất thiết báo lỗi.

### Bốn câu hỏi khi đọc dashboard

1. **Heap có tăng không?** Nếu có, cần xem object retention, GC và queue ứng dụng.
2. **Allocator direct memory có tăng không?** Nếu có, kiểm tra pool mở rộng, số buffer đang sống, retained views và direct allocation.
3. **JVM direct buffer pool có tăng không?** Nếu có, xác định đường NIO/direct buffer nào đang tạo và giữ dữ liệu.
4. **RSS/cgroup có tăng không?** Nếu có, đối chiếu tất cả vùng memory; RSS không phải phép đo riêng của Netty.

**Một con số đơn lẻ không đủ để kết luận memory leak.** Cần quan sát xu hướng theo thời gian và liên hệ với request rate, số connection, payload size, in-flight tasks, pending writes và vòng đời Channel.

## 2. ByteBufAllocatorMetric và PooledByteBufAllocatorMetric

`ByteBufAllocator` là API cấp phát buffer. Nó cung cấp `metric()` để lấy số liệu allocator tổng quát.

- `ByteBufAllocatorMetric` là interface metric cơ bản, có các giá trị như `usedHeapMemory()` và `usedDirectMemory()`.
- `PooledByteBufAllocatorMetric` là metric cụ thể cho pooled allocator, cung cấp thêm số arena, cấu hình cache và danh sách arena metrics.
- `PoolArenaMetric` cung cấp các số liệu allocation/deallocation và trạng thái arena.
- Các metric này **không phải** thống kê nghiệp vụ như “số request chưa xử lý” hay “tổng payload mà client chưa nhận”.

Ví dụ lấy metric từ allocator dùng chung:

~~~java
import io.netty.buffer.ByteBufAllocatorMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class AllocatorMetricExample {
    private AllocatorMetricExample() {}

    public static void printMetrics() {
        PooledByteBufAllocator allocator =
                PooledByteBufAllocator.DEFAULT;

        PooledByteBufAllocatorMetric pooled = allocator.metric();
        ByteBufAllocatorMetric basic = allocator.metric();

        System.out.println("allocator.heap.bytes="
                + basic.usedHeapMemory());
        System.out.println("allocator.direct.bytes="
                + basic.usedDirectMemory());

        System.out.println("heap.arenas="
                + pooled.numHeapArenas());
        System.out.println("direct.arenas="
                + pooled.numDirectArenas());
        System.out.println("chunk.bytes="
                + pooled.chunkSize());
    }
}
~~~

`PooledByteBufAllocator.DEFAULT` là allocator dùng chung. Trong ứng dụng thực tế, có thể dùng allocator được cấu hình ở bootstrap hoặc lấy từ `ctx.alloc()`; không tạo một allocator mới mỗi request chỉ để lấy metric.

### Ý nghĩa và giới hạn của các số liệu tổng quát

| Metric | Ý nghĩa | Không nên suy diễn thành |
| --- | --- | --- |
| `usedHeapMemory()` | Bộ nhớ heap mà allocator báo đang quản lý/sử dụng | Tổng Java heap đã dùng của toàn JVM |
| `usedDirectMemory()` | Bộ nhớ direct mà allocator báo đang quản lý/sử dụng | Tổng mọi native memory hoặc chính xác số byte payload còn sống |
| `numHeapArenas()` | Số heap arena của pooled allocator | Số heap buffer đang tồn tại |
| `numDirectArenas()` | Số direct arena | Số direct ByteBuf đang được request sử dụng |
| `chunkSize()` | Kích thước chunk theo cấu hình/implementation allocator | Số byte đang chứa payload hữu ích |
| `smallCacheSize()/normalCacheSize()/tinyCacheSize()` | Thông tin kích thước cache theo allocator | Số byte memory cache thực tế đang chiếm tại mọi thời điểm |

Giá trị `usedDirectMemory()` có thể có giá trị đặc biệt khi allocator không quản lý direct arena hoặc implementation không cung cấp số liệu tương ứng. Hãy xử lý giá trị âm/không khả dụng theo contract của phiên bản đang chạy; **đừng đổi thành 0 rồi báo rằng direct memory đang bằng 0**.

Một pooled allocator có thể giữ chunk đã cấp phát để tái sử dụng. Vì vậy metric allocator có thể cao sau khi các request đã hoàn tất và buffer được release. Đây là lý do phải ghép metric allocator với số liệu live allocation, leak detection, queue và workload.

## 3. Đọc metric của từng arena

`PooledByteBufAllocatorMetric` cho phép truy cập các heap/direct arenas. Mỗi `PoolArenaMetric` cung cấp góc nhìn về allocation và deallocation trong arena đó.

Các chỉ số thường hữu ích:

- `numAllocations()`: số lượt allocation được ghi nhận bởi arena.
- `numDeallocations()`: số lượt deallocation được ghi nhận.
- `numActiveAllocations()`: số allocation còn active theo cách allocator theo dõi.
- `numActiveTinyAllocations()`, `numActiveSmallAllocations()`, `numActiveNormalAllocations()`, `numActiveHugeAllocations()`: phân loại active allocation theo nhóm kích thước.
- `numTinySubpages()`, `numSmallSubpages()` và `numChunkLists()`: cấu trúc quản lý các vùng nhỏ/chunk list.

API chi tiết có thể khác theo phiên bản Netty; chỉ gọi những method được cung cấp bởi artifact đang dùng. Ví dụ sau minh họa việc tổng hợp arena metrics trong Netty 4.x:

~~~java
import io.netty.buffer.PoolArenaMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class ArenaMetrics {
    private ArenaMetrics() {}

    public static void printDirectArenas() {
        PooledByteBufAllocatorMetric metric =
                PooledByteBufAllocator.DEFAULT.metric();

        int index = 0;
        for (PoolArenaMetric arena : metric.directArenas()) {
            System.out.printf(
                    "direct.arena.%d allocations=%d deallocations=%d "
                    + "active=%d tiny=%d small=%d normal=%d huge=%d%n",
                    index++,
                    arena.numAllocations(),
                    arena.numDeallocations(),
                    arena.numActiveAllocations(),
                    arena.numActiveTinyAllocations(),
                    arena.numActiveSmallAllocations(),
                    arena.numActiveNormalAllocations(),
                    arena.numActiveHugeAllocations());
        }
    }
}
~~~

Các bộ đếm allocation/deallocation thường là **counter tích lũy** trong vòng đời arena. Khi dựng dashboard, nên tính delta/rate giữa hai lần lấy mẫu:

\[
allocationRate = \frac{allocations_t - allocations_{t-1}}{\Delta t}
\]

\[
deallocationRate = \frac{deallocations_t - deallocations_{t-1}}{\Delta t}
\]

Không so sánh counter tuyệt đối giữa hai process khác nhau hoặc sau khi allocator được tạo lại mà không xử lý reset. `numActiveAllocations()` là gauge tại thời điểm lấy mẫu; nó hữu ích để theo dõi xu hướng nhưng không nhất thiết bằng số request đang chạy vì một request có thể giữ nhiều buffer, còn một buffer có thể phục vụ nhiều bước pipeline.

### Đọc danh sách arena có cần cộng tất cả không?

Có thể tổng hợp số active allocations để theo dõi xu hướng, nhưng vẫn nên giữ chiều phân tách heap/direct và arena. Nếu chỉ có một tổng số, một arena bất thường có thể bị che bởi các arena còn lại.

Ví dụ tổng hợp:

~~~java
long totalActiveDirect = metric.directArenas().stream()
        .mapToLong(PoolArenaMetric::numActiveAllocations)
        .sum();

long totalDirectAllocations = metric.directArenas().stream()
        .mapToLong(PoolArenaMetric::numAllocations)
        .sum();
~~~

Đây là thống kê của allocator, không phải số message hoặc connection. Không dùng nó làm quota request trực tiếp nếu chưa có mô hình chuyển đổi và giới hạn riêng của ứng dụng.

## 4. Đừng nhầm allocator memory với live payload bytes

Một `ByteBuf` có `capacity()` 64 KiB không nhất thiết có 64 KiB payload có thể đọc. Payload hợp lệ là `readableBytes()`. Ngược lại, một retained view chỉ chứa 32 byte vẫn có thể giữ storage lớn hơn của parent.

~~~text
Allocator direct memory (ví dụ 256 MiB)
+-------------------------------------------------------+
| Chunk / pages đã được allocator giữ                  |
|                                                       |
|  [active allocations] [free slots] [cache/reusable]   |
|                                                       |
+-------------------------------------------------------+

Application payload readable (ví dụ 18 MiB)
+-------------------------------------+
| Chỉ phần dữ liệu hiện còn đọc được  |
+-------------------------------------+

Hai vùng đo lường có phạm vi khác nhau.
~~~

| Khái niệm | Đo điều gì? | Cách quan sát |
| --- | --- | --- |
| Payload readable | Byte đang có thể đọc trong từng buffer | `readableBytes()` ở điểm xử lý |
| ByteBuf capacity | Dung lượng logic của buffer | `capacity()` |
| Active allocation count | Số allocation allocator còn theo dõi là active | `PoolArenaMetric` |
| Allocator used memory | Bộ nhớ allocator đang quản lý/giữ | `ByteBufAllocatorMetric` |
| Pending outbound | Dữ liệu đã xếp để ghi nhưng chưa được xử lý hết | Channel writability, write buffer và metric ứng dụng |
| Process RSS | Trang memory resident của process | OS/container metrics |

Không có một API public duy nhất cộng mọi `readableBytes()` của toàn server mà không tự duyệt các buffer/queue do ứng dụng sở hữu. Nếu muốn đo payload đang chờ, hãy đếm tại ranh giới ứng dụng: khi enqueue tăng byte count, khi hoàn tất/loại bỏ giảm byte count. Không cố duyệt nội bộ allocator để suy ra nội dung request.

## 5. Quan sát direct memory qua JVM BufferPoolMXBean

JVM cung cấp `BufferPoolMXBean` để quan sát các buffer pools như `direct` và `mapped` mà JVM công bố. Những giá trị hữu ích:

- `getCount()`: số buffer trong pool.
- `getTotalCapacity()`: tổng capacity của các buffer.
- `getMemoryUsed()`: memory used theo góc nhìn của buffer pool.

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class JvmBufferPoolMetrics {
    private JvmBufferPoolMetrics() {}

    public static void printBufferPools() {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {

            System.out.printf(
                    "jvm.bufferPool.%s count=%d capacity=%d memoryUsed=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getTotalCapacity(),
                    pool.getMemoryUsed());
        }
    }
}
~~~

Thông thường tên pool gồm `direct` và `mapped`, nhưng hãy đọc tên do JVM cung cấp thay vì hard-code chỉ số. `getMemoryUsed()` có thể không xác định trong một số implementation; kiểm tra giá trị trả về theo contract trước khi xuất metric.

**Không mặc định `BufferPoolMXBean` bao phủ toàn bộ Netty native memory.** Netty có thể dùng những đường allocation khác nhau tùy version, platform và cơ chế cleaner/no-cleaner; thư viện TLS/native cũng có vùng nhớ riêng. Các số JVM buffer pool là một góc nhìn bổ sung, không thay thế allocator metrics hoặc OS metrics.

### Đối chiếu allocator với JVM buffer pools

Nếu `allocator.usedDirectMemory` tăng cùng `jvm.bufferPool.direct.memoryUsed`, đó là tín hiệu đáng điều tra nhưng không phải bằng chứng hai số đo cùng một tập allocation. Nếu allocator metric ổn định nhưng JVM direct pool tăng, tìm thêm các thành phần khác đang tạo `ByteBuffer.allocateDirect`. Nếu JVM pool ổn định nhưng RSS tăng, có thể memory đến từ native library, thread stacks hoặc vùng ngoài phạm vi hai metric này.

Không cộng hai số liệu thành “tổng direct memory” nếu chưa chứng minh chúng không trùng lặp.

## 6. Heap, RSS và cgroup: ba góc nhìn bổ sung

### Java heap

`MemoryMXBean` cung cấp used/committed/max heap. Heap used thường thay đổi theo chu kỳ GC; heap committed có thể lớn hơn used và được JVM giữ để cấp phát object sau đó.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class HeapMetrics {
    private HeapMetrics() {}

    public static void printHeap() {
        MemoryUsage usage = ManagementFactory
                .getMemoryMXBean()
                .getHeapMemoryUsage();

        System.out.printf(
                "jvm.heap.used=%d committed=%d max=%d%n",
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    }
}
~~~

Heap committed không phải heap used. Tương tự, direct memory allocator giữ lại không nằm trong heap used. Một biểu đồ heap phẳng không chứng minh process không tăng memory.

### RSS và container memory

RSS (Resident Set Size) là số trang memory của process hiện đang resident theo hệ điều hành. Trong container, memory usage/cgroup có thể tính thêm một số loại memory theo cấu hình kernel/runtime. Đây là góc nhìn cần thiết khi JVM chạy trong Kubernetes hoặc container có memory limit.

~~~text
Process / container memory budget
+---------------------------------------------------------+
| Java heap                                                |
| Direct / Netty allocator / NIO                           |
| Metaspace / code cache / thread stacks                   |
| TLS / native libraries / other native                    |
| Kernel-accounted memory (tùy cgroup version/config)      |
+---------------------------------------------------------+
                      |
                  cgroup limit
                      |
           vượt limit -> OOM kill có thể xảy ra
~~~

RSS không phải phép đo “Netty đang giữ bao nhiêu ByteBuf”. Khi RSS tăng, đối chiếu allocator, heap, JVM buffer pools, native memory và container working set. Một ứng dụng có thể bị container OOM kill dù Java heap chưa chạm `-Xmx` vì direct/native memory và các vùng khác cũng tiêu thụ budget.

### Giới hạn direct memory của JVM

`-XX:MaxDirectMemorySize` có thể đặt giới hạn cho direct buffer allocations do JVM quản lý theo đường NIO tương ứng. Tuy nhiên, không coi nó là giới hạn duy nhất cho **toàn bộ native memory của process**. Netty có thể có các đường cấp phát phụ thuộc platform/version, còn TLS/native library và thread stack có budget riêng.

Khi gặp lỗi dạng `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory`, hãy kiểm tra:

- Kích thước và số direct allocations đang active.
- Buffer có được release đúng mọi nhánh không.
- Retained views có bị giữ trong queue/callback không.
- Outbound writes và peer đọc chậm có làm buffer sống lâu không.
- `MaxDirectMemorySize` và memory budget của container.
- Các direct buffer pools và native library khác.

Tăng giới hạn có thể chỉ dời thời điểm lỗi nếu nguyên nhân là leak hoặc backlog không giới hạn. Không dùng OutOfMemoryError làm cơ chế backpressure bình thường.

## 7. ResourceLeakDetector: phát hiện buffer không được release đúng

Netty có `ResourceLeakDetector` để phát hiện một số trường hợp resource reference-counted bị mất quyền sở hữu mà không release đúng cách. Detector sử dụng cơ chế theo dõi/leak records và có thể tác động tới hiệu năng tùy mức cấu hình.

Các mức thường gặp:

| Level | Ý nghĩa khái quát | Sử dụng |
| --- | --- | --- |
| `DISABLED` | Tắt leak detection | Chỉ cân nhắc khi đã hiểu trade-off và có lý do đo lường |
| `SIMPLE` | Lấy mẫu một phần resource | Mức overhead thấp hơn, phù hợp quan sát thường xuyên tùy cấu hình/version |
| `ADVANCED` | Thu thập thêm thông tin về access/hint | Điều tra trong môi trường test/staging |
| `PARANOID` | Theo dõi mọi resource phù hợp detector | Test tập trung hoặc tái hiện leak; overhead cao |

Mức mặc định và chi tiết lấy mẫu có thể thay đổi theo phiên bản Netty. Không giả định detector bắt được mọi lỗi ownership hoặc mọi native allocation. Nó đặc biệt hữu ích với leak `ByteBuf`, không phải profiler toàn diện cho mọi vùng native memory.

Có thể cấu hình bằng system property khi khởi chạy:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Hoặc cấu hình sớm trong code:

~~~java
import io.netty.util.ResourceLeakDetector;

public final class LeakDetectionSetup {
    private LeakDetectionSetup() {}

    public static void configureForDiagnostics() {
        ResourceLeakDetector.setLevel(
                ResourceLeakDetector.Level.ADVANCED);
    }
}
~~~

Đặt cấu hình trước khi tạo workload cần kiểm tra; đây là cấu hình cấp process, không nên đổi qua lại tùy tiện theo từng Channel. Dùng `PARANOID` trong test/staging để tái hiện có kiểm soát, sau đó đo overhead và chọn mức phù hợp cho production.

### Dùng touch() để thêm ngữ cảnh

Khi một buffer được chuyển qua nhiều tầng, `touch(hint)` có thể giúp leak detector ghi thêm thông tin gợi ý về nơi buffer được sử dụng:

~~~java
ByteBuf payload = ctx.alloc().buffer(128);
payload.writeBytes(data);

// Thêm hint ngắn, không chứa payload/secret.
payload.touch("before-command-encoder");

ctx.writeAndFlush(payload);
~~~

`touch` không retain, không copy và không thay đổi ownership. Hint nên là tên bước hoặc mã kỹ thuật an toàn; **không** đưa token, thông tin cá nhân hoặc nội dung payload nhạy cảm vào leak record.

### Leak detector không thay thế ownership review

Không thấy cảnh báo leak không chứng minh mọi buffer đã được release đúng. Sampling có thể bỏ qua một số trường hợp; một buffer còn được giữ trong collection/future vẫn có owner mạnh và không bị xem là leak dù memory tăng. Cần xem cả queue, retained references, timeout và lifecycle.

## 8. Thu thập snapshot allocator định kỳ

Không nên in hàng nghìn dòng log cho mỗi allocation. Thay vào đó, lấy snapshot theo chu kỳ ở một nơi điều phối metrics, ví dụ mỗi 15–60 giây tùy yêu cầu vận hành. Tần suất quá dày có thể tạo overhead và làm dashboard nhiễu.

Ví dụ tạo một snapshot tổng hợp:

~~~java
import io.netty.buffer.PoolArenaMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public record AllocatorSnapshot(
        long heapBytes,
        long directBytes,
        long heapActiveAllocations,
        long directActiveAllocations,
        long heapAllocations,
        long directAllocations,
        long heapDeallocations,
        long directDeallocations) {}

public final class AllocatorSnapshotReader {
    private AllocatorSnapshotReader() {}

    public static AllocatorSnapshot read(
            PooledByteBufAllocator allocator) {

        PooledByteBufAllocatorMetric metric = allocator.metric();

        return new AllocatorSnapshot(
                metric.usedHeapMemory(),
                metric.usedDirectMemory(),
                active(metric.heapArenas()),
                active(metric.directArenas()),
                allocations(metric.heapArenas()),
                allocations(metric.directArenas()),
                deallocations(metric.heapArenas()),
                deallocations(metric.directArenas()));
    }

    private static long active(
            Iterable<PoolArenaMetric> arenas) {
        long total = 0;
        for (PoolArenaMetric arena : arenas) {
            total += arena.numActiveAllocations();
        }
        return total;
    }

    private static long allocations(
            Iterable<PoolArenaMetric> arenas) {
        long total = 0;
        for (PoolArenaMetric arena : arenas) {
            total += arena.numAllocations();
        }
        return total;
    }

    private static long deallocations(
            Iterable<PoolArenaMetric> arenas) {
        long total = 0;
        for (PoolArenaMetric arena : arenas) {
            total += arena.numDeallocations();
        }
        return total;
    }
}
~~~

Đoạn code dùng các method arena metrics có trong API Netty 4.x tương ứng. Nếu phiên bản cụ thể không cung cấp một method, hãy đối chiếu artifact thực tế thay vì tự tạo reflection để đọc private field allocator.

### Xuất metric thành gauge/counter

| Snapshot field | Loại metric nên dùng | Lưu ý |
| --- | --- | --- |
| `heapBytes`, `directBytes` | Gauge bytes | Có thể tăng/giảm theo pool; không phải live payload |
| `heapActiveAllocations`, `directActiveAllocations` | Gauge | Số active theo allocator |
| `heapAllocations`, `directAllocations` | Counter hoặc delta | Counter có thể reset khi process restart |
| `heapDeallocations`, `directDeallocations` | Counter hoặc delta | So sánh tốc độ với allocation |
| JVM heap used/committed | Gauge bytes | Đọc từ MemoryMXBean |
| JVM direct/mapped pools | Gauge count/bytes | Đọc từng BufferPoolMXBean |
| Process RSS/cgroup | Gauge bytes | Thu từ OS/container metrics |
| Channel writable count | Gauge/count | Metric ứng dụng tự duy trì |
| In-flight requests/bytes | Gauge | Đếm ở ranh giới ứng dụng |

Giữ nhãn metric có cardinality thấp. Không dùng Channel ID, user ID, request ID hoặc payload tùy ý làm label cho hàng triệu time series. Nếu cần điều tra từng connection, dùng log/tracing có sampling và quyền truy cập phù hợp.

## 9. Một quy trình chẩn đoán direct memory tăng

Khi thấy direct memory hoặc RSS tăng, đi theo trình tự để tránh thay allocator trước khi biết nguyên nhân.

~~~text
Alert: direct memory / RSS tăng
              |
              v
  Đối chiếu heap, allocator, JVM pools, RSS
              |
              v
  Có tăng active allocations không?
       /                  \
     Có                    Không / ổn định
     |                         |
     v                         v
Kiểm tra retain,          Pool giữ vùng rảnh?
pending writes,                 |
async queues,                   v
missing release          Đối chiếu chu kỳ tải,
     |                   allocator metric, RSS
     v                         |
Có leak detector               v
hoặc ownership bug?      Có plateau và tái sử dụng?
     |                         |
     v                         v
Fix lifecycle/limit       Kiểm tra native memory khác
     |
     v
Chạy lại workload có kiểm soát
~~~

### Bước 1: Xác định phạm vi số liệu tăng

- Heap used tăng?
- Allocator `usedDirectMemory` tăng?
- JVM `direct`/`mapped` buffer pool tăng?
- RSS/cgroup tăng?
- Chỉ một chỉ số hay nhiều chỉ số cùng tăng?

Đừng gộp tất cả thành “direct memory”. Ghi timestamp, version Netty/JDK, allocator config, process/container limit và tải tại thời điểm quan sát.

### Bước 2: Đối chiếu active allocation và allocation/deallocation rate

Nếu `numActiveAllocations()` tăng bền vững, tìm nơi giữ buffer lâu hơn dự kiến. Nếu allocation/deallocation rate đều cao nhưng active count ổn định, có thể đó là workload cấp phát nhanh và tái sử dụng bình thường. Nếu allocator bytes tăng nhưng active allocations giảm sau burst, pool có thể đang giữ vùng nhớ.

Counter allocation/deallocation là số liệu tích lũy và phụ thuộc cách allocator tính theo arena/cache. Không yêu cầu hai counter phải bằng nhau tại mọi thời điểm hoặc dùng hiệu của chúng làm số byte live.

### Bước 3: Tìm các owner giữ buffer

Rà soát các đường thường gặp:

- `SimpleChannelInboundHandler` nhận `ByteBuf` nhưng task async giữ buffer mà không copy/retain đúng.
- `retainedSlice()`/`retainedDuplicate()` tạo thêm reference nhưng nhánh cancellation/rejection quên release.
- Handler tự cấp phát buffer rồi exception xảy ra trước khi chuyển ownership.
- Outbound write pending vì peer đọc chậm; write future chưa hoàn tất.
- `ChannelGroup` broadcast tới nhiều channel, làm nhiều write giữ dữ liệu cùng lúc.
- Queue nghiệp vụ giữ payload/ByteBuf không có giới hạn hoặc deadline.
- Channel đóng nhưng registry/session/task không cleanup.

### Bước 4: Kiểm tra EventLoop và backpressure

Một handler blocking có thể làm write không tiến triển, khiến buffer sống lâu hơn. Peer đọc chậm cũng có thể khiến Channel không writable. Kiểm tra:

- `Channel.isWritable()` và `channelWritabilityChanged`.
- `WriteBufferWaterMark` cấu hình thấp/cao.
- Pending outbound bytes và thời gian write future hoàn tất.
- In-flight request count, executor queue size, rejection/timeout.
- EventLoop task latency/lag và thời gian handler thực thi.

Watermark chỉ là tín hiệu. Producer phải thực sự giảm tốc, dừng đọc hoặc áp dụng drop/reject/close policy; không tiếp tục đưa dữ liệu vào một queue vô hạn.

### Bước 5: Bật leak detection có kiểm soát

Trong test/staging, bật `ADVANCED` hoặc `PARANOID` để tìm stack trace/hint hữu ích. Tạo lại tải có cùng pattern, đọc warning và lần theo đường ownership. Sau khi sửa, chạy lại các test thành công, lỗi, cancel, close và timeout.

### Bước 6: Đối chiếu native/process memory

Nếu allocator active count ổn định nhưng RSS vẫn tăng, kiểm tra NIO pools, TLS/native libraries, thread count/stacks, metaspace/code cache và container memory. Native Memory Tracking (NMT) có thể hỗ trợ chẩn đoán một số loại memory JVM; nó không nhất thiết ghi nhận mọi allocation của thư viện bên thứ ba. Dùng công cụ OS/container thích hợp và không xem NMT là phép đo đầy đủ cho mọi native memory.

## 10. Đọc một số mẫu biểu đồ thường gặp

| Mẫu quan sát | Khả năng | Hành động tiếp theo |
| --- | --- | --- |
| Allocator bytes tăng trong warm-up rồi plateau; active allocations ổn định | Pool mở rộng rồi tái sử dụng | Kiểm tra qua nhiều chu kỳ tải; xác nhận memory budget chấp nhận được |
| Allocator bytes tăng; active allocations cũng tăng liên tục | Buffer live tăng, workload tăng hoặc leak/retention | Kiểm tra owners, queues, retained views, pending writes |
| Allocator bytes cao nhưng active allocations thấp sau peak | Pool giữ memory rảnh để reuse | Theo dõi plateau, phiên bản allocator và memory limit; không ép shrink nếu không có nhu cầu |
| Active allocations ổn định; RSS tăng | Memory ngoài allocator hoặc các vùng không đo được | Xem JVM pools, NMT, thread count, TLS/native libraries, OS |
| Heap tăng; direct allocator ổn định | Object graph, DTO, queue hoặc cache heap | Heap dump/GC analysis, request/session retention |
| Direct allocator tăng; heap phẳng | Direct buffer allocation/retention hoặc pool mở rộng | Arena metrics, leak detector, direct limit |
| Write pending tăng cùng non-writable channels | Peer chậm/backpressure chưa được xử lý | Giảm producer, bounded queue, timeout/close policy |
| Active allocation giảm nhưng allocator bytes chưa giảm | Vùng memory rảnh vẫn được giữ | Có thể là pooling bình thường; theo dõi chu kỳ tiếp theo |
| Cả active allocations, pending bytes và RSS cùng tăng | Pressure do workload/queue hoặc leak | Ưu tiên giảm tải, kiểm tra ownership và giới hạn in-flight |

Các biểu đồ là **mẫu chẩn đoán**, không phải quy tắc kết luận tự động. Ví dụ allocator bytes tăng và active allocations ổn định vẫn có thể là phân bổ chunk mới do fragmentation hoặc thay đổi kích thước workload. Cần so sánh cùng loại tải và thời gian.

## 11. Ví dụ cấu hình server và lấy metric mà không chặn EventLoop

Một server Netty 4.x có thể dùng cùng allocator cho parent/child channel. Lấy metric nên thực hiện ở một nơi quan sát độc lập, không in log hoặc truy vấn metric nặng trong `channelRead0`.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class MemoryAwareBootstrap {
    private MemoryAwareBootstrap() {}

    public static Channel bind(
            String host,
            int port,
            EventLoopGroup boss,
            EventLoopGroup workers,
            PooledByteBufAllocator allocator,
            ChannelHandler childHandler)
            throws InterruptedException {

        return new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.ALLOCATOR, allocator)
                .childOption(ChannelOption.ALLOCATOR, allocator)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                        new WriteBufferWaterMark(
                                32 * 1024, 64 * 1024))
                .childHandler(childHandler)
                .bind(host, port)
                .sync()
                .channel();
    }
}
~~~

`bind()` và `sync()` trong ví dụ được gọi từ thread điều phối startup, **không** phải EventLoop callback. Trong ứng dụng thực tế, hãy quản lý lifecycle của boss/worker group và server channel ở lớp bootstrap.

Một thành phần metrics có thể lấy snapshot định kỳ từ scheduler/executor chuyên dụng:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public final class MemoryMetricsReporter implements AutoCloseable {
    private final ScheduledExecutorService scheduler =
            Executors.newSingleThreadScheduledExecutor();
    private final PooledByteBufAllocator allocator;

    public MemoryMetricsReporter(
            PooledByteBufAllocator allocator) {
        this.allocator = allocator;
    }

    public void start() {
        scheduler.scheduleAtFixedRate(() -> {
            AllocatorSnapshot snapshot =
                    AllocatorSnapshotReader.read(allocator);

            // Thay bằng Metrics backend của ứng dụng.
            publish(snapshot);
        }, 0, 30, TimeUnit.SECONDS);
    }

    private void publish(AllocatorSnapshot snapshot) {
        // Export gauge/counter; không log mỗi request.
    }

    @Override
    public void close() {
        scheduler.shutdown();
    }
}
~~~

Đoạn code minh họa việc tách metrics khỏi EventLoop; production cần xử lý exception của reporter để một lần publish lỗi không làm task định kỳ dừng, và chờ shutdown có deadline ở lifecycle coordinator. Không dùng scheduler này để giữ buffer hoặc thực hiện thao tác chặn.

## 12. Kiểm thử metric và leak behavior mà không assert RSS

Test allocator cần xác nhận **ownership contract** và khả năng đọc metric, không nên assert rằng RSS hoặc `usedDirectMemory()` trở về 0 sau `release()`. Pool có thể giữ chunk để reuse.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AllocatorMetricTest {

    @Test
    void pooledBufferReleaseTraReference() {
        PooledByteBufAllocator allocator =
                PooledByteBufAllocator.DEFAULT;

        ByteBuf buffer = allocator.directBuffer(256);
        assertTrue(buffer.refCnt() > 0);

        buffer.writeInt(1234);
        assertTrue(buffer.release());
        assertEquals(0, buffer.refCnt());

        PooledByteBufAllocatorMetric metric = allocator.metric();
        assertNotNull(metric);

        // Chỉ xác nhận metric đọc được; không yêu cầu memory bằng 0.
        assertTrue(metric.numDirectArenas() >= 0);
    }
}
~~~

Test trên không khẳng định buffer đã được trả cho OS. Nó cũng không kiểm chứng leak detector bắt được mọi lỗi. Các test ownership khác cần bao phủ:

- Retain rồi release đúng số lần.
- Retained view được giải phóng khi task success/failure/cancel.
- Buffer được release khi executor reject.
- Outbound write failure và Channel close.
- Peer chậm làm pending writes tăng nhưng queue có giới hạn.
- Server shutdown khi còn request in-flight.

### Kiểm thử pipeline bằng EmbeddedChannel

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class MemoryPipelineTest {

    static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {
            ctx.writeAndFlush(msg.retainedDuplicate())
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }

    @Test
    void retainedOutboundBufferDuocTestRelease() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        1028, 0, 4, 0, 4),
                new LengthFieldPrepender(4),
                new EchoHandler());

        try {
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0, 0, 4, 'P', 'I', 'N', 'G'}));

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(4, response.readInt());
                assertEquals('P', response.getUnsignedByte(
                        response.readerIndex()));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test kiểm tra một đường đi pipeline và release buffer outbound do test nhận ownership. Nó không xác nhận direct memory allocator hoặc OS RSS. Dùng leak detection trong suite kiểm thử bổ sung và chạy integration test với transport thật để phát hiện hành vi chỉ xuất hiện khi nhiều EventLoop/Channel hoạt động đồng thời.

## 13. Native Memory Tracking và công cụ chẩn đoán process

JVM Native Memory Tracking (NMT) có thể được bật khi khởi chạy JVM, ví dụ:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Sau khi process chạy, có thể dùng công cụ JDK phù hợp để xem summary, ví dụ:

~~~text
jcmd <pid> VM.native_memory summary
~~~

NMT có thể giúp xem các nhóm memory JVM quản lý như class, thread, code, GC và một số internal/native categories. Nhưng NMT có overhead và **không nhất thiết theo dõi mọi allocation từ thư viện native bên thứ ba**. Bật NMT thường cần cấu hình lúc khởi động; không giả định có thể bật đầy đủ sau khi process đã chạy.

Một bộ công cụ có thể phối hợp:

| Công cụ | Góc nhìn | Giới hạn |
| --- | --- | --- |
| Netty allocator metrics | Memory và arena của allocator | Không bao quát mọi native memory |
| `BufferPoolMXBean` | Direct/mapped NIO buffer pools JVM công bố | Không nhất thiết bao phủ mọi đường Netty/native |
| `MemoryMXBean` / GC logs | Heap và hành vi GC | Không giải thích trực tiếp direct memory |
| NMT + `jcmd` | Một số nhóm native memory JVM | Không phải profiler đầy đủ cho mọi native allocation |
| OS process RSS | Trang memory resident | Không phân loại chính xác owner |
| Container/cgroup metrics | Memory tính theo giới hạn container | Phạm vi tùy cgroup/kernel/runtime |
| Heap dump | Object retention trong Java heap | Không chụp đầy đủ nội dung direct/native memory |
| Netty ResourceLeakDetector | Một số lỗi không release reference-counted resource | Có sampling/overhead; không phải tổng memory profiler |

Đối chiếu timestamp giữa các công cụ là quan trọng. Một heap dump được chụp vài phút sau alert không nhất thiết giải thích được một peak direct memory ngắn đã biến mất.

## 14. Những lỗi diễn giải metric thường gặp

| Cách kết luận sai | Vì sao sai | Cách diễn giải phù hợp |
| --- | --- | --- |
| “`release()` xong mà RSS không giảm, chắc chắn leak.” | Pool và JVM có thể giữ memory để tái sử dụng | So active allocations, allocator bytes, workload và RSS qua chu kỳ |
| “`usedDirectMemory` chính là payload đang sống.” | Allocator memory và payload readable khác phạm vi | Dùng active metrics cùng ứng dụng-owned pending bytes |
| “Heap thấp nên không thể OOM.” | Direct/native/container budget cũng hữu hạn | Theo dõi tổng process/container memory |
| “BufferPoolMXBean direct là toàn bộ Netty direct.” | Đường allocation tùy JVM/Netty/platform | Dùng cùng allocator metrics và OS metrics |
| “numAllocations lớn nghĩa leak.” | Counter tích lũy theo thời gian và có thể cao trong workload bình thường | Xem rate, active count và deallocation |
| “Không có leak warning nghĩa mọi release đúng.” | Detector có sampling và phạm vi riêng | Review ownership, test nhánh lỗi/cancel/close |
| “Tăng MaxDirectMemorySize là sửa xong.” | Có thể chỉ dời lỗi hoặc làm container OOM | Xác định owner/backlog và tổng memory budget |
| “Tắt pooling sẽ giảm memory leak.” | Không sửa retain/queue/outbound ownership; còn tăng chi phí allocation | Sửa lifetime/limit trước rồi đo allocator |
| “Watermark thấp nghĩa memory đã được giới hạn.” | Watermark chỉ báo writable state; producer phải phản ứng | Thực thi backpressure và bounded queues |
| “numActiveAllocations bằng số request in-flight.” | Một request có thể dùng nhiều buffer hoặc không dùng buffer | Đếm request ở tầng ứng dụng riêng |

## 15. Tình huống thực tế: direct memory tăng khi traffic giảm

Một gateway Netty chạy trong container có memory limit 2 GiB. Sau một đợt cao điểm, traffic giảm 70%, heap used trở lại gần baseline nhưng process RSS vẫn cao. Dashboard ghi nhận `PooledByteBufAllocator.usedDirectMemory` vẫn ở mức cao; một số connection có write pending và business executor còn task đang chạy.

Quy trình điều tra:

1. Lấy snapshot cùng timestamp của heap used/committed, allocator heap/direct, arena active allocations, JVM direct/mapped pool và RSS/cgroup.
2. Kiểm tra request in-flight, queue executor, retained view và write future còn pending. Xác định connection nào non-writable và thời gian pending.
3. Nếu active allocation giảm nhưng allocator bytes giữ plateau, xác minh pool đang giữ chunk để reuse qua một chu kỳ tải tương đương.
4. Nếu active allocation không giảm, bật leak detection có kiểm soát và lần theo các nhánh async success/failure/cancel, `channelInactive` và executor rejection.
5. Nếu allocator metric ổn định mà RSS tiếp tục tăng, kiểm tra NIO pools, TLS/native libraries, thread stacks, metaspace và container metrics.
6. Điều chỉnh frame limit, in-flight quota, bounded queue, write watermark và producer pause/drop/close policy nếu dữ liệu pending là nguyên nhân.
7. Chạy lại workload có kiểm soát; so sánh cùng cửa sổ thời gian, không chỉ một ảnh chụp memory.

Trong tình huống này, **RSS cao sau peak không tự chứng minh leak**. Nhưng nếu active allocations, pending bytes hoặc task count không trở về mức bình thường, cần tìm ownership hoặc queue chưa được dọn. Pooling hợp lệ và backlog thật có thể cùng tồn tại.

### Câu hỏi tự kiểm tra

1. **`usedDirectMemory()` đo toàn bộ native memory process?** Không. Nó thuộc phạm vi allocator Netty.
2. **`numAllocations()` là gauge hay counter?** Là bộ đếm tích lũy; nên xem delta/rate và lưu ý reset khi process/allocator khởi tạo lại.
3. **`numActiveAllocations()` có bằng request in-flight?** Không. Đây là số allocation theo allocator, còn một request có thể giữ nhiều buffer.
4. **`BufferPoolMXBean` có thể thay thế allocator metrics?** Không; hai nguồn quan sát khác phạm vi.
5. **RSS tăng nhưng allocator direct ổn định gợi ý điều gì?** Có thể memory nằm ở JVM/native library/thread stack hoặc vùng khác; cần đối chiếu thêm.
6. **Vì sao release không bắt buộc làm allocator bytes giảm?** Pool có thể giữ vùng nhớ đã rảnh để tái sử dụng.
7. **Leak detector có chứng minh mọi buffer đều an toàn khi không cảnh báo?** Không; cần ownership review và test nhánh lifecycle.
8. **Có nên bật `PARANOID` liên tục ở production?** Không mặc định; overhead cao, thường dùng có kiểm soát trong điều tra/test.
9. **`touch(hint)` làm gì?** Thêm gợi ý cho leak tracking; không retain/copy và không thay đổi ownership.
10. **WriteBufferWaterMark có tự ngăn direct memory tăng?** Không. Producer phải phản ứng với writable state và giới hạn queue.
11. **`-XX:MaxDirectMemorySize` có giới hạn mọi native memory không?** Không; phạm vi phụ thuộc đường allocation và JVM.
12. **Cần theo dõi metric nào cùng allocator?** Heap, JVM buffer pools, RSS/cgroup, connection, in-flight, pending writes, executor queue và EventLoop lag.

**Ghi nhớ:** Chẩn đoán bộ nhớ ngoài heap của Netty cần kết hợp **allocator metrics, arena allocation/deallocation, JVM buffer pools, heap, native/process RSS và trạng thái workload**. `usedDirectMemory` không phải payload live bytes; `release()` không buộc pool trả memory về OS; leak detector không thay thế ownership review. Hãy quan sát theo thời gian, theo dõi pending writes/in-flight tasks, giới hạn queue và backpressure, rồi mới quyết định đó là pool retention, backlog hợp lệ hay memory leak thực sự.
