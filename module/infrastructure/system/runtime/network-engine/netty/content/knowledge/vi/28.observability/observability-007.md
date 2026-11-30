# Chỉ số pooled allocator và bộ nhớ trực tiếp

## 1. Vì sao server Netty cần theo dõi bộ nhớ ngoài heap?

Một dịch vụ Netty phục vụ nhiều kết nối TCP/WebSocket thường đọc và ghi dữ liệu bằng `ByteBuf`. Nhiều `ByteBuf` được cấp phát trong **direct memory** (bộ nhớ native ngoài Java heap) để tối ưu đường đi I/O. Netty có thể tái sử dụng vùng nhớ qua **pooled allocator** nhằm giảm chi phí cấp phát/giải phóng liên tục.

Giả sử một gateway nhận hàng chục nghìn frame mỗi giây. Biểu đồ Java heap ổn định ở 40%, GC bình thường, nhưng tiến trình ngày càng dùng nhiều RAM và cuối cùng không cấp phát thêm được direct buffer. Nếu chỉ quan sát `jvm_memory_used_bytes` của heap, người vận hành có thể kết luận nhầm rằng server không có vấn đề bộ nhớ.

Trong chương **Quan sát hệ thống** của module **RUNTIME_NETWORK_ENGINE_NETTY**, ta sẽ học cách quan sát `PooledByteBufAllocator`, chỉ số của arena/pool, direct memory, cache, vòng đời `ByteBuf` và các metric ngữ cảnh (Channel, EventLoop, backpressure). Mục tiêu là hiểu **cái gì đang được giữ**, **cái gì đang tái sử dụng**, **cái gì có thể bị leak**, từ đó thiết kế dashboard và cảnh báo có ý nghĩa.

> Một phép đo direct memory đơn lẻ hiếm khi đủ để kết luận có leak. Cần đối chiếu tốc độ cấp phát/giải phóng, số buffer đang hoạt động, số kết nối, lưu lượng, buffer ghi đang chờ và tổng bộ nhớ tiến trình.

## 2. Heap, direct memory và RSS không phải cùng một đại lượng

| Khái niệm | Nơi sử dụng | Điều metric cho biết |
|---|---|---|
| **Java heap** | Java objects, DTO, một số heap `ByteBuf`, metadata | Bộ nhớ heap do JVM quản lý và GC |
| **Direct/native buffer memory** | Vùng nhớ ngoài heap cho direct `ByteBuf` và các cấu trúc I/O | Có thể tạo áp lực native memory dù heap còn dư |
| **Pooled allocator memory** | Các chunk/page/arena do một `PooledByteBufAllocator` quản lý | Có thể chứa cả bộ nhớ đang phục vụ request lẫn bộ nhớ còn giữ để tái sử dụng |
| **JDK direct buffer pool** | Direct `ByteBuffer` được JDK thống kê qua `BufferPoolMXBean` | Chỉ nhìn thấy những cấp phát thuộc cơ chế mà JDK bean theo dõi |
| **Process RSS** | Các trang RAM cư trú của toàn tiến trình | Bao gồm nhiều nguồn: heap, native buffers, thread stacks, code, thư viện… |
| **Container memory usage/limit** | Memory accounting của container/cgroup | Giới hạn vận hành thực tế có thể khiến process bị OOM kill |

Một số đường cấp phát direct của Netty có thể sử dụng cơ chế quản lý native memory khác với direct `ByteBuffer` được `BufferPoolMXBean` ghi nhận. Vì vậy, số liệu từ bean JVM có thể **không đại diện cho toàn bộ direct memory của Netty**. Đồng thời, `PooledByteBufAllocatorMetric.usedDirectMemory()` chỉ mô tả phạm vi allocator mà ta đo, **không phải toàn bộ RSS** và không bao gồm mọi thư viện native.

Không cộng các số từ dashboard một cách máy móc: RSS và các bộ đếm bộ nhớ thành phần có phần chồng lấn. Heap usage, direct-buffer usage, allocator usage và RSS là **những góc nhìn bổ sung**, không phải các khoản độc lập luôn cộng ra đúng tổng.

### Một sự cố thường gặp

~~~text
Heap sau GC:             khoảng 1,2 GiB, khá ổn định
Netty pooled direct:     tăng từ 0,5 GiB lên 2,6 GiB
JDK direct pool:         báo thấp hơn rất nhiều
Process/container RSS:   tiến sát memory limit
Kết quả:                có nguy cơ native-memory exhaustion/OOM
~~~

Các con số trên chỉ là tình huống giả định. Muốn tìm nguyên nhân phải biết allocator nào thực sự được các Channel sử dụng và đọc các metric tương ứng.

## 3. PooledByteBufAllocator quản lý bộ nhớ như thế nào?

`PooledByteBufAllocator` là một implementation của `ByteBufAllocator` trong Netty. Nó duy trì các nhóm vùng nhớ để tái sử dụng thay vì xin/trả bộ nhớ native cho mọi message:

~~~mermaid
flowchart TD
    A[Channel / Handler yêu cầu ByteBuf] --> B[PooledByteBufAllocator]
    B --> C[Heap arenas]
    B --> D[Direct arenas]
    D --> E[Chunks]
    E --> F[Pages / subpages]
    D --> G[Thread-local caches]
    F --> H[ByteBuf đang được sử dụng]
    G --> H
    H --> I[release]
    I --> G
    I --> F
~~~

Sơ đồ mô tả ý tưởng, không phải mọi đường cấp phát nội bộ của mọi phiên bản Netty. Cấu trúc chi tiết, các lớp kích thước và cơ chế cache có thể thay đổi giữa các phiên bản.

Các khái niệm cần phân biệt:

- **Arena:** đơn vị quản lý pool heap/direct. Nhiều arena giúp phân tán tranh chấp giữa các luồng; số arena không đồng nghĩa số Channel hoặc số buffer.
- **Chunk:** vùng backing memory tương đối lớn mà allocator chia nhỏ. Khi chỉ vài buffer sử dụng một phần chunk, cả chunk có thể vẫn được giữ trong pool.
- **Page/subpage:** cách chunk được chia để cấp phát vùng nhỏ hơn. Kích thước và cơ chế cụ thể phụ thuộc cấu hình/phiên bản.
- **Thread-local cache:** các entry được giữ gần luồng cấp phát để phục vụ yêu cầu tiếp theo nhanh hơn. Giữ cache có thể giảm allocation churn nhưng cũng khiến bộ nhớ chưa trở về hệ điều hành ngay khi application gọi `release()`.
- **Pooled vs unpooled:** `PooledByteBufAllocator` tái sử dụng chunk; `UnpooledByteBufAllocator` có hành vi khác. Chỉ số allocator pooled không tự thể hiện mọi `ByteBuf` unpooled khác trong ứng dụng.

Điều này giải thích vì sao **buffer đã release không nhất thiết khiến biểu đồ direct memory giảm tức thì**. Pool có thể giữ chunk để sử dụng lại; đó là hành vi dự kiến. Một “đường cong nằm ngang ở mức cao” không tự động là leak.

## 4. Những chỉ số API quan trọng của Netty

Netty cung cấp `PooledByteBufAllocatorMetric` thông qua `allocator.metric()`. Một số API tiêu biểu trong dòng Netty 4.x:

| API | Ý nghĩa khi đọc |
|---|---|
| `usedDirectMemory()` | Ước lượng bộ nhớ direct do **allocator này** quản lý/sử dụng ở mức pool |
| `usedHeapMemory()` | Ước lượng bộ nhớ heap do allocator này quản lý |
| `numDirectArenas()` | Số arena direct của allocator |
| `numHeapArenas()` | Số arena heap của allocator |
| `numThreadLocalCaches()` | Số thread-local caches đang được ghi nhận; **không phải** số bytes cache |
| `chunkSize()` | Kích thước chunk theo cấu hình allocator |
| `directArenas()`, `heapArenas()` | Danh sách `PoolArenaMetric` để xem kỹ hoạt động mỗi arena |
| `dumpStats()` | Thống kê chi tiết dạng text để chẩn đoán, có thể tốn chi phí; dùng khi cần, không log mỗi request |

`PoolArenaMetric` cung cấp nhiều thông tin hữu ích:

| API của arena | Cách diễn giải |
|---|---|
| `numAllocations()` | Số lần cấp phát tích lũy mà arena thống kê |
| `numDeallocations()` | Số lần trả/giải phóng tích lũy mà arena thống kê |
| `numActiveAllocations()` | Số cấp phát vẫn được xem là active tại thời điểm đo |
| `numActiveBytes()` | Số bytes active theo cách hạch toán của arena; có thể phản ánh backing chunks, không bằng tổng payload hữu dụng |
| `numSmallAllocations()`, `numNormalAllocations()`, `numHugeAllocations()` | Phân bố loại cấp phát, nếu API/phiên bản cung cấp |
| Các danh sách chunk và metric chunk | Phân tích mức độ sử dụng các chunk khi cần điều tra sâu |

Các API/nhóm kích thước cụ thể có thể khác nhau theo phiên bản Netty. Khi đưa vào dự án, kiểm tra chữ ký của phiên bản đang dùng, đừng sao chép giả định từ phiên bản khác.

**Ba lưu ý diễn giải:**

1. `usedDirectMemory()` là **ước lượng thuộc một allocator**, không phải một bộ đếm “đang leak” và không nhất thiết bằng số bytes payload của các `ByteBuf` còn được application tham chiếu.
2. `numActiveAllocations()` cho biết số allocation active theo hạch toán arena. Số này tăng khi số request/kết nối đang hoạt động tăng là bình thường; phải chuẩn hóa theo tải.
3. Tổng `allocations` và `deallocations` là bộ đếm tích lũy. Giá trị lớn không tự chứng minh có vấn đề; tốc độ thay đổi và sự chênh lệch sau khi tải giảm mới giúp đặt giả thuyết.

### Đơn vị và thời gian lấy mẫu

- Bộ nhớ: **bytes**, tránh trộn bytes với MiB/MB trên cùng panel.
- Số arena/cache/active allocation: **count/gauge**.
- Cấp phát và giải phóng tích lũy: **counter**; tính rate qua cửa sổ thời gian thay vì vẽ giá trị thô để so throughput.
- Mẫu liên tiếp là **xấp xỉ tại thời điểm lấy mẫu**. Việc nhiều luồng cấp phát/giải phóng đồng thời làm các phép đọc không nhất thiết tạo thành một snapshot nhất quán tuyệt đối.

## 5. Phải đo đúng allocator mà Channel đang dùng

Một lỗi quan sát rất dễ gặp là lấy metric của `PooledByteBufAllocator.DEFAULT` trong khi pipeline, client hoặc một thư viện đã cài một allocator riêng. Dashboard lúc đó vẫn có số, nhưng không phản ánh nguồn memory pressure chính.

Ví dụ chỉ định một allocator dùng chung:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.ChannelOption;

// Tạo/chọn allocator ở cấp ứng dụng và đăng ký metric cho đúng instance.
PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;

// TCP client:
Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.ALLOCATOR, allocator);

// TCP server: childOption áp dụng cho các Channel được accept.
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.ALLOCATOR, allocator);
~~~

`clientGroup`, `bossGroup` và `workerGroup` là các EventLoopGroup đã được tạo bởi ứng dụng; ví dụ rút gọn chỉ làm rõ cấu hình allocator.

Nếu server còn dùng một allocator khác cho codec hoặc thư viện riêng, cần đo cả allocator đó. Nếu các thành phần không dùng pooled allocator, metric pooled có thể ổn định dù native memory vẫn tăng. Nên có **danh mục các nguồn cấp phát**: Netty Channel allocator, direct buffer riêng của ứng dụng, JNI/native libraries và JDK direct buffers.

Không tự tạo một `PooledByteBufAllocator` cho mỗi Channel chỉ để dễ lấy metric. Cách đó làm mất lợi ích pool dùng chung, tăng chi phí giữ chunk và khiến số lượng metric khó quản lý.

## 6. Ví dụ xuất metric bằng Micrometer

Đoạn code dưới là ví dụ tích hợp nếu ứng dụng có **Micrometer**. Nó đăng ký metric theo một allocator cụ thể. Registry có thể được xuất qua Prometheus, OTLP hoặc hệ thống giám sát tùy kiến trúc.

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.netty.buffer.PoolArenaMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

final class NettyAllocatorMetrics {
    private NettyAllocatorMetrics() {}

    static void bind(MeterRegistry registry,
                     PooledByteBufAllocator allocator,
                     String poolName) {
        final PooledByteBufAllocatorMetric m = allocator.metric();
        final Tags tags = Tags.of("pool", poolName);

        Gauge.builder("netty.allocator.direct.used", m,
                PooledByteBufAllocatorMetric::usedDirectMemory)
            .description("Estimated pooled direct memory")
            .baseUnit("bytes")
            .tags(tags)
            .register(registry);

        Gauge.builder("netty.allocator.heap.used", m,
                PooledByteBufAllocatorMetric::usedHeapMemory)
            .baseUnit("bytes")
            .tags(tags)
            .register(registry);

        Gauge.builder("netty.allocator.direct.arenas", m,
                x -> x.numDirectArenas())
            .tags(tags)
            .register(registry);

        Gauge.builder("netty.allocator.thread.caches", m,
                x -> x.numThreadLocalCaches())
            .tags(tags)
            .register(registry);

        Gauge.builder("netty.allocator.direct.active.allocations", m,
                x -> x.directArenas().stream()
                      .mapToLong(PoolArenaMetric::numActiveAllocations)
                      .sum())
            .tags(tags)
            .register(registry);

        FunctionCounter.builder("netty.allocator.direct.allocations", m,
                x -> x.directArenas().stream()
                      .mapToLong(PoolArenaMetric::numAllocations)
                      .sum())
            .tags(tags)
            .register(registry);

        FunctionCounter.builder("netty.allocator.direct.deallocations", m,
                x -> x.directArenas().stream()
                      .mapToLong(PoolArenaMetric::numDeallocations)
                      .sum())
            .tags(tags)
            .register(registry);
    }
}
~~~

Trong phương thức khởi tạo của ứng dụng:

~~~java
PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
NettyAllocatorMetrics.bind(registry, allocator, "tcp-server");
~~~

Đây là **ví dụ cho Netty 4.x và Micrometer với API tương ứng**; import của bootstrap, Channel và EventLoopGroup cần có ở nơi cấu hình ứng dụng. Khi triển khai, kiểm tra phiên bản Micrometer/Netty hiện tại, tránh đăng ký cùng tên + tag nhiều lần, và giữ tham chiếu tới allocator trong suốt vòng đời metric.

Các số đếm từ `PoolArenaMetric` được tổng hợp mỗi lần hệ thống đọc gauge/counter. Với số arena lớn, cần kiểm tra chi phí scrape. Không quét toàn bộ chunk/subpage ở mỗi request hoặc lặp `dumpStats()` mỗi giây.

**Tên metric sau khi xuất** phụ thuộc convention của registry. Ví dụ, Prometheus có thể chuyển dấu chấm thành gạch dưới và bổ sung hậu tố cho unit/counter. Cần xác nhận tên xuất thực tế trước khi viết truy vấn dashboard.

### Có nên thêm nhãn theo arena/Channel?

Không nên gắn `channelId`, địa chỉ client, `requestId` hoặc một nhãn động cho mỗi buffer vào metric. Hàng chục nghìn kết nối sẽ tạo cardinality quá lớn và làm hỏng hệ thống quan sát.

Các nhãn ổn định thường đủ: `service`, `instance`, `pool` (tên pool được cấu hình hữu hạn), `transport` hoặc `role`. Khi cần phân tích một Channel cụ thể, ưu tiên tracing và log có sampling/giới hạn thay vì metric per-Channel.

## 7. Từ các chỉ số thô đến dashboard dễ chẩn đoán

Một dashboard tối thiểu nên có **bốn nhóm panel**:

| Panel | Chỉ số đi kèm | Điều cần nhìn |
|---|---|---|
| **Bộ nhớ và giới hạn** | pooled direct bytes, pooled heap bytes, process RSS, container memory limit, JVM heap, JDK direct buffer pool | Direct memory tăng có đi cùng RSS không; còn headroom hay không |
| **Vòng đời cấp phát** | active allocations, allocation rate, deallocation rate, số arenas/caches | Số buffer active có quay về baseline sau tải không |
| **Tải và hàng đợi** | Channel đang active, inbound/outbound bytes, messages/s, request in-flight, write buffer/writability | Tăng memory do lưu lượng hay do giữ buffer bất thường |
| **Sức khỏe runtime** | EventLoop lag, GC pauses, worker queue, latency p95/p99, số exception/OOM/rejected task | Có nghẽn CPU hoặc backlog gây giữ memory không |

Hai đồ thị đặt cạnh nhau thường rất có ích:

~~~text
Thời gian --->

Tải (request/s):             /\______/\__________
Active allocations:          / \______/ \________   (trở về baseline)
Pooled direct used bytes:    /---------\________   (giữ chunk rồi có thể ổn định)

Tải (request/s):             /\______/\__________
Active allocations:          /  /  /  /  /  /  /   (tăng dù tải đã giảm)
Pooled direct used bytes:    /  /  /  /  /  /  /
                              ^ cần điều tra giữ ByteBuf/in-flight
~~~

Sơ đồ là ví dụ hình dạng xu hướng, không phải bằng chứng duy nhất. Độ phân giải scrape, cache, chunk size và sự thay đổi số luồng có thể tạo các bậc thang trên biểu đồ.

### Tỷ lệ cấp phát và giải phóng

Nếu có bộ đếm cumulative cho direct arenas, có thể tính:

~~~text
allocation_rate   = rate(direct_allocations_total[5m])
deallocation_rate = rate(direct_deallocations_total[5m])

active_allocation_trend = thay đổi direct_active_allocations theo thời gian
~~~

Tên ở trên là tên **minh họa** sau khi chuẩn hóa trong hệ thống giám sát. `rate()` là phép tính kiểu PromQL; mẫu đo thực tế phải được đối chiếu với cách registry đặt tên metric.

Ở tải cân bằng, allocation rate và deallocation rate thường có cùng cỡ lớn khi quan sát đủ lâu, nhưng không cần trùng nhau tại từng giây. Chênh lệch kéo dài kèm active allocation và RSS cùng tăng đáng để kiểm tra. **Chênh lệch giữa hai counter không đủ để kết luận leak** vì hành vi pool, timing, cấu hình và khoảng đo khác nhau.

## 8. Diễn giải biểu đồ mà không nhầm cache với leak

### Trường hợp A: direct memory tăng rồi ổn định

- Lưu lượng tăng; allocator xin thêm chunk.
- Sau khi tải hạ, nhiều `ByteBuf` đã được release.
- Pool giữ lại một phần vùng nhớ để tái sử dụng nên `usedDirectMemory()` không về bằng lúc process mới khởi động.
- `numActiveAllocations()` giảm về gần baseline, số Channel/in-flight cũng giảm.

Đây thường là dấu hiệu pool đang hoạt động như dự kiến. Tiếp tục theo dõi headroom và mức ổn định sau nhiều chu kỳ tải, chưa vội gọi đó là leak.

### Trường hợp B: active allocations tăng liên tục sau khi tải giảm

- Số Channel và request in-flight đã về mức cũ.
- `numActiveAllocations()` hoặc các metric active theo arena vẫn tăng.
- Pooled direct memory và RSS có xu hướng tăng sau các đợt request giống nhau.

Đây là một **tín hiệu cần điều tra**, có thể do thiếu `release()`, task vẫn giữ `ByteBuf`, hàng đợi không có giới hạn hoặc stream chưa được dọn. Kiểm tra đường xử lý timeout, exception, close Channel và callback bất đồng bộ trước khi kết luận nguyên nhân.

### Trường hợp C: tốc độ allocation rất cao nhưng active ổn định

- `allocation_rate` và `deallocation_rate` đều cao.
- Active allocations và direct bytes tương đối ổn định.
- CPU tăng theo lưu lượng hoặc thời gian xử lý codec dài hơn.

Có thể hệ thống đang **allocation churn**: nhiều buffer nhỏ được tạo/giải phóng nhanh, pool vẫn tái sử dụng hiệu quả hoặc chưa hiệu quả theo cấu hình. Tối ưu nên dựa trên profile thật; việc tái sử dụng buffer tùy tiện có thể gây lỗi ownership nguy hiểm hơn lợi ích đạt được.

### Trường hợp D: RSS tăng nhưng pooled direct metric không tăng

Một nguồn bộ nhớ khác đang tăng: heap committed, JDK buffers, thread stacks, JNI, native library, unpooled direct buffer hoặc allocator khác. Không nên chỉ tăng giới hạn pooled allocator. Kiểm tra các nguồn cấp phát và thống kê process/container tương ứng.

### Trường hợp E: nhiều Channel chậm và outbound backlog tăng

Một client đọc chậm có thể khiến server giữ nhiều response trong hàng đợi ghi. Direct memory tăng có thể phản ánh **backpressure chưa được thực hiện đúng**, kể cả khi code luôn release inbound buffer. Khi đó cần theo dõi `Channel.isWritable()`, watermark, số response chờ gửi, giới hạn in-flight và chính sách hủy/đóng slow consumer.

## 9. Đặt cảnh báo và ngân sách bộ nhớ

Đừng lấy một ngưỡng cố định như “direct memory trên 500 MiB là lỗi” cho mọi deployment. Ngưỡng cần gắn với:

- Memory limit của process/container và ngân sách cho Java heap, thread stacks, JVM internals, native libraries, TLS/compression và buffers.
- Số Channel dự kiến, kích thước frame, lưu lượng đỉnh, lượng request in-flight và write backlog.
- Chi phí giữ chunk/cache bình thường khi tải tăng; `chunkSize()` và số arena ảnh hưởng mức sử dụng nền.
- Thời gian phản ứng mong muốn và mức chấp nhận false positive.

Ví dụ **chỉ để minh họa cách lập ngân sách**:

~~~text
Container memory limit:                 4096 MiB
Dự phòng cho heap + JVM + stacks:        2048 MiB
Dự phòng native khác và khoảng an toàn:  768 MiB
Ngân sách mục tiêu cho pooled direct:    1280 MiB

Điều kiện đáng chú ý:
- pooled direct tiến sát ngân sách trong nhiều cửa sổ đo;
- hoặc RSS tiến sát giới hạn container;
- hoặc active allocations tiếp tục tăng khi tải không tăng.
~~~

Đây không phải công thức đo chính xác: các vùng memory có thể chồng lấn trong quan sát, heap committed khác heap used và hệ thống cần thêm margin. Luôn dựa vào số đo của workload thực tế. Nếu có nhiều allocator pooled, cần tổng hợp đúng tập allocator đang dùng mà không đếm trùng; đồng thời giám sát RSS/container usage độc lập.

Một cơ chế cảnh báo tốt có **hai lớp**:

1. **Áp lực tuyệt đối:** direct bytes/RSS gần ngân sách, cấp phát thất bại, OOM, container memory pressure.
2. **Bất thường theo xu hướng:** sau khi điều chỉnh theo số Channel/in-flight và throughput, active allocation hoặc memory baseline tiếp tục dốc lên trong thời gian đủ dài.

Cảnh báo nên đi kèm runbook cho người trực: kiểm tra dashboard, xác định allocator/instance, so sánh với workload, bật công cụ chẩn đoán phù hợp và thực hiện giảm tải có kiểm soát.

## 10. ByteBuf reference counting: nguồn rủi ro phổ biến

Netty dùng `ByteBuf` có reference counting. Khi một buffer không còn được sở hữu, phía chịu trách nhiệm phải release đúng số lần. Những mẫu code cần hiểu:

### 10.1. Handler tự release inbound

~~~java
final class SafeInboundHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        int length = msg.readableBytes();
        if (length > 1024) {
            ctx.close();
            return;
        }

        // Xử lý đồng bộ ngắn, không lưu giữ msg sau callback.
        // SimpleChannelInboundHandler tự release msg theo mặc định.
        processHeader(msg);
    }
}
~~~

Với `SimpleChannelInboundHandler<ByteBuf>`, hành vi mặc định là auto-release inbound message sau khi `channelRead0()` kết thúc. Không tự `release()` thêm trong callback nếu không thay đổi ownership.

### 10.2. Chuyển buffer sang worker

Đoạn sau **sai**:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> parseLargePayload(msg));
    // Khi channelRead0 kết thúc, handler có thể auto-release msg.
    // Worker dùng lại msg -> nguy cơ IllegalReferenceCountException.
}
~~~

Hướng an toàn cho payload nhỏ và đã giới hạn:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    if (msg.readableBytes() > 4096) {
        ctx.close();
        return;
    }
    byte[] ownedCopy = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), ownedCopy);

    // ownedCopy có vòng đời độc lập với ByteBuf gốc.
    // Queue executor phải có giới hạn và xử lý trường hợp reject.
    submitBoundedWork(ownedCopy);
}
~~~

Với payload lớn bắt buộc giữ `ByteBuf`, cần quy định rõ người gọi `retain()`, người gọi `release()`, lúc task bị từ chối, timeout, cancel và Channel đóng. `retain()` **không biến ByteBuf thành thread-safe**. Tránh đọc/sửa cùng một buffer từ nhiều luồng nếu không có thiết kế quyền sở hữu và đồng bộ phù hợp.

### 10.3. Đường lỗi dễ bị bỏ quên

- Decoder tạo `ByteBuf` rồi exception trước khi chuyển message cho handler tiếp theo.
- Task worker bị reject sau khi giữ buffer.
- Request bị timeout nhưng Future/callback vẫn nắm reference.
- Channel inactive trong khi queue outbound còn nhiều buffer.
- Handler gọi `retain()` rồi trả về mà không có đường release tương ứng.
- Người viết code gọi `writeAndFlush(buf)` và sau đó tự `release()` lại, dù đã bàn giao ownership cho pipeline.

Một số lỗi có thể gây leak, một số khác gây double release/use-after-release. Cả hai đều cần kiểm thử, dù biểu đồ memory cho thấy triệu chứng khác nhau.

## 11. Công cụ chẩn đoán bổ sung cho metric

### ResourceLeakDetector

Netty có **ResourceLeakDetector** để hỗ trợ phát hiện buffer không được giải phóng. Có thể cấu hình mức theo giai đoạn điều tra, ví dụ qua JVM property:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Các mức có thể bao gồm `disabled`, `simple`, `advanced` và `paranoid` (tùy phiên bản). Mức theo dõi sâu hơn có chi phí CPU/bộ nhớ cao hơn; nên bật có chọn lọc trong test/staging hoặc theo quy trình xử lý sự cố. Cơ chế phát hiện có thể dựa trên sampling và hành vi GC, nên **không có log leak không có nghĩa chắc chắn không có leak**. Ngược lại, chỉ số pooled direct không giảm cũng chưa chắc là leak.

Kết hợp leak detection với kiểm thử đóng Channel, lỗi, timeout, hủy worker và các đường exception. Quan sát stack trace của nơi cấp phát/giữ buffer để xác định ownership.

### Các nguồn thông tin khác

- **`PooledByteBufAllocatorMetric.dumpStats()`:** snapshot chi tiết về arena/chunk để điều tra thủ công, cần giới hạn tần suất và kích thước log.
- **Java Flight Recorder (JFR), CPU profiler và thread dump:** phát hiện EventLoop bị blocking, chi phí encode/decode, contention và GC liên quan.
- **`BufferPoolMXBean`:** xem các JDK direct buffers mà bean theo dõi; đối chiếu với Netty metrics.
- **RSS/container metrics, Native Memory Tracking của JVM (nếu bật):** hỗ trợ phân rã áp lực native memory; phạm vi thống kê của mỗi công cụ khác nhau và không phải luôn bao phủ allocation bên ngoài JVM.
- **Application traces/log:** liên hệ thay đổi memory với loại request, codec, kích thước frame hoặc một bản deploy cụ thể; không log nguyên payload nhạy cảm.

Đừng chỉ dựa vào heap dump: một heap dump có thể thấy đối tượng Java tham chiếu đến direct buffer hoặc queue đang giữ chúng, nhưng payload native không nằm trọn trong Java heap.

## 12. Kiểm thử bằng EmbeddedChannel và bài thử tải có kiểm soát

`EmbeddedChannel` hỗ trợ kiểm thử handler mà không mở socket thật. Với các đoạn code đọc/ghi `ByteBuf`, cần kiểm tra **đường thành công và đường lỗi**:

1. Nhận message hợp lệ rồi xác nhận inbound buffer được release đúng ownership.
2. Nhận frame vượt giới hạn, malformed hoặc bị cắt dở; xác minh decoder/handler không giữ buffer mãi.
3. Handler dùng `retain()` để chuyển qua worker; kiểm tra khi worker thành công, bị reject, timeout và cancel, reference được trả đủ.
4. Đóng Channel khi outbound queue còn message; kiểm tra buffer được dọn.
5. Kết thúc test, dùng `finishAndReleaseAll()` khi phù hợp để dọn tất cả message còn giữ trong `EmbeddedChannel`.
6. Đo `numActiveAllocations()` trước/sau nhiều vòng test với tải cố định; chú ý pool dùng chung với test khác có thể khiến so sánh tuyệt đối không ổn định.

Ví dụ một vòng kiểm tra ownership đơn giản:

~~~java
PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
ByteBuf buf = allocator.directBuffer(128);
try {
    buf.writeInt(42);
    // Giả lập một xử lý đồng bộ với buffer trong thời gian sở hữu.
    assertEquals(42, buf.getInt(0));
} finally {
    buf.release(); // Một lần release cho reference mà đoạn này sở hữu.
}
assertEquals(0, buf.refCnt());
~~~

Trong test nhiều luồng, tránh dựa vào một snapshot `usedDirectMemory()` ngay sau `release()` để khẳng định buffer đã về hệ điều hành; pooled chunk thường được giữ để tái sử dụng. Kiểm tra reference count/ownership, leak logs và xu hướng metrics qua nhiều vòng tải.

### Bài kiểm thử tải

Lập hai giai đoạn giống nhau:

~~~text
Giai đoạn 1: warm-up -> 5 phút tải chuẩn -> 5 phút tải đỉnh -> 5 phút idle
Giai đoạn 2: lặp lại đúng kịch bản tương tự
Thu thập mỗi 10–30 giây:
  pooled direct/heap, active allocations, allocation/deallocation rate,
  Channel count, in-flight, EventLoop lag, outbound backpressure, RSS,
  lỗi cấp phát và GC.
~~~

Đo tỷ lệ buffer active còn lại sau giai đoạn idle và baseline bộ nhớ sau warm-up. Nếu baseline tiếp tục tăng ở các vòng tải giống nhau, cần điều tra; nếu chỉ tăng đến mức ổn định rồi tái sử dụng, đó có thể là pool vận hành bình thường. Đừng dùng kết quả của một vòng ngắn để kết luận tuyệt đối.

## 13. Runbook khi direct memory tăng bất thường

Khi hệ thống báo direct memory pressure, làm theo thứ tự:

1. **Xác định phạm vi:** một instance hay toàn cụm? Netty pooled direct tăng hay chỉ RSS tăng? Có thay đổi lưu lượng, số kết nối hoặc bản triển khai không?
2. **Xác định nguồn cấp phát:** instance `PooledByteBufAllocator` nào đang dùng; có allocator riêng, JDK direct buffers, JNI hoặc thư viện khác không?
3. **Đối chiếu active allocations và tốc độ alloc/dealloc:** tăng đồng biến với request/Channel hay tiếp tục tăng sau khi tải giảm?
4. **Kiểm tra hàng đợi và slow consumers:** Channel writability, write backlog, in-flight, worker queue, frame size p99 và các task bị timeout.
5. **Khoanh vùng đường ownership:** `ByteBuf` được retain/release ở decoder, handler, retry, callback và đường exception như thế nào?
6. **Thu thập bằng chứng bổ sung:** snapshot stats khi cần, leak detector có chọn lọc, JFR/thread dump, heap references và native memory observations.
7. **Giảm rủi ro vận hành:** giới hạn in-flight, reject quá tải, giảm tốc độ nhận, đóng kết nối gây áp lực hoặc chuyển tải theo quy trình; tránh khiến toàn bộ cụm reconnect đồng thời.
8. **Sửa nguyên nhân và đo lại:** thêm release đúng chỗ/giới hạn queue/điều chỉnh cache nếu đã có bằng chứng; chạy lặp test tải và so baseline qua các chu kỳ.

### Ví dụ chẩn đoán

Một server gửi dữ liệu live stream cho client chậm. Incoming traffic chỉ 5 MiB/s nhưng mỗi client giữ hàng nghìn response chờ ghi. `usedDirectMemory()` tăng gần tuyến tính với số client chậm, `isWritable()` của các Channel thường false và active allocations tăng.

Bước xử lý ưu tiên là **backpressure trên outbound**: giới hạn buffer đang chờ theo Channel, giảm sản xuất frame, áp dụng policy cho slow consumers và đóng kết nối khi vượt ngưỡng. Chỉ tăng direct-memory limit có thể kéo dài thời gian đến OOM mà không sửa nguyên nhân.

## 14. Những sai lầm khi đọc chỉ số

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
|---|---|---|
| “Heap còn dư nên không thể OOM” | Direct/native memory và container limit độc lập tương đối với heap used | Quan sát RSS, direct và memory limit |
| “`usedDirectMemory()` cao là leak” | Pool giữ chunk để tái sử dụng | So active allocations, tải, số kết nối và baseline sau idle |
| “`release()` phải làm metric giảm ngay” | Pool/cache có thể giữ backing memory | Kiểm tra reference ownership và xu hướng dài hơn |
| “`numThreadLocalCaches()` là số bytes đang cache” | Đây là count của caches | Đọc đúng đơn vị; không tự đổi count thành bytes |
| “`BufferPoolMXBean` thấy ít thì Netty direct cũng ít” | Các đường cấp phát có thể không nằm trong phạm vi bean | Đo allocator thực tế và RSS |
| “Allocation counter lớn nghĩa là leak” | Counter tích lũy theo tuổi process | Xem rate, active và dealloc trend |
| “Một allocator metric phản ánh toàn ứng dụng” | Có thể có nhiều allocator hoặc unpooled/native source | Kiểm kê nơi cấp phát và đo đúng instance |
| “Bật leak detection sâu vĩnh viễn không tốn gì” | Sampling và stack trace tracking có overhead | Bật theo kế hoạch và đánh giá chi phí |
| “Tăng direct memory limit là đủ” | Queue/backpressure hoặc leak vẫn còn | Sửa ownership và kiểm soát tài nguyên |
| “Gắn channel ID vào mọi metric” | High-cardinality gây hại backend metrics | Chỉ dùng low-cardinality tags, điều tra Channel qua trace/log có lọc |

## 15. Bài tập vận dụng

Một hệ thống Netty xử lý 30.000 kết nối TCP/TLS. Trước triển khai, bộ nhớ pooled direct quanh 700 MiB; sau triển khai tăng lên 2,1 GiB. JVM heap và số request/s gần như không đổi. Số Channel active tăng nhẹ, nhưng `numActiveAllocations()` tăng liên tục; đồng thời xuất hiện nhiều Channel `isWritable() == false`. Một số request nghiệp vụ có queue chờ worker kéo dài.

Hãy trả lời:

1. Chỉ số nào cần xem tiếp để phân biệt **outbound backlog**, **ByteBuf leak** và **worker queue giữ dữ liệu**?
2. Nếu pooled direct tăng nhưng `numActiveAllocations()` quay về baseline sau idle, có được kết luận chắc chắn leak không? Vì sao?
3. Nên đặt giới hạn nào cho số in-flight, write buffer, kích thước frame và tốc độ sinh dữ liệu?
4. Khi callback worker bị hủy, ai chịu trách nhiệm release `ByteBuf` đã được `retain()`?
5. Thiết kế thử nghiệm `EmbeddedChannel` và load test nào để xác nhận đã sửa được nguyên nhân?
6. Vì sao cần so `PooledByteBufAllocatorMetric` với RSS và JDK direct-buffer metric mà không cộng thẳng cả ba?

**Gợi ý:** xác định đường sở hữu buffer; xem active allocations cùng số response còn xếp hàng và writability; dùng leak detector để có bằng chứng về release thiếu; áp dụng bounded queue/backpressure; kiểm thử cả success, error, timeout, cancellation và Channel close. Mỗi metric chỉ đo một phần trạng thái, vì vậy kết luận cần dựa trên nhiều nguồn.

## 16. Những nguyên tắc cần nhớ

**Pooled allocator tối ưu hiệu năng bằng tái sử dụng bộ nhớ, nên số direct bytes giữ trong pool không đồng nghĩa số bytes đang được ứng dụng sử dụng hay đang bị leak.** Khi quan sát Netty, cần biết chính xác allocator, arena và nguồn cấp phát; đọc đúng đơn vị của `usedDirectMemory()`, `numActiveAllocations()`, `numThreadLocalCaches()`, cùng tốc độ allocation/deallocation. Sau đó đối chiếu với throughput, Channel count, backpressure, EventLoop lag, RSS và giới hạn container.

Bảo vệ bộ nhớ bằng thiết kế: dùng `ByteBuf` đúng reference counting, giới hạn frame và queue, không để tác vụ blocking giữ EventLoop, kiểm thử bằng `EmbeddedChannel`, theo dõi metric có cardinality thấp và sử dụng leak detection có chọn lọc. Một dashboard hữu ích không chỉ báo “bộ nhớ đang cao”, mà giúp giải thích **vì sao bộ nhớ tăng và công việc nào đang giữ nó**.
