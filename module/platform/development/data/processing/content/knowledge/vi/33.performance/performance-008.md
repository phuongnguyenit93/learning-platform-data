# Theo dõi cấp phát đối tượng và hoạt động thu gom rác

> **Chương: Hiệu năng — module `DATA_PROCESSING`.** Một pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp có thể tạo ra hàng triệu đối tượng tạm khi chạy qua Java Collections và Stream API. Theo dõi **cấp phát đối tượng (allocation)** và **thu gom rác (garbage collection, GC)** giúp phân biệt chi phí xử lý thực tế với chi phí quản lý bộ nhớ. Bài học áp dụng cho xử lý batch, streaming và phân tán; đồng thời liên hệ với state, cửa sổ thời gian, backpressure, lỗi và tính đúng đắn của kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tốc độ cấp phát**, lượng đối tượng **còn sống**, mức sử dụng heap, áp lực GC và bộ nhớ ngoài heap.
2. Đọc các tín hiệu chính từ **GC log**, Java Flight Recorder (**JFR**), `jcmd`, `jstat` và số liệu giám sát JVM.
3. Xác định nơi tạo nhiều đối tượng trong pipeline `map`/`filter`/`group`/`join` mà không kết luận chỉ từ một chỉ số.
4. Thiết kế phép đo có baseline, tải đại diện, warm-up, tiêu chí so sánh và kiểm tra lại tính đúng đắn.
5. Chọn tối ưu hóa có ý nghĩa, đánh giá tác động đến throughput, latency, state và rủi ro giữ đối tượng quá lâu.

## 2. Cấp phát không đồng nghĩa với rò rỉ bộ nhớ

Khi chương trình tạo đối tượng, JVM thường cấp phát trên **Java heap**. Trên nhiều cấu hình HotSpot, đối tượng nhỏ có thể được cấp phát rất nhanh thông qua vùng dành cho từng luồng (*thread-local allocation buffer*, TLAB). Nếu đối tượng không còn được tham chiếu, GC có thể thu hồi vùng nhớ của nó. Vì vậy, việc thấy nhiều lần `new` **chưa đủ** để kết luận hiệu năng kém.

```mermaid
flowchart LR
    IN[Event / bản ghi đầu vào] --> T[Transform trong JVM]
    T --> TMP[Đối tượng tạm: DTO, String, List]
    T --> ST[State còn được giữ: Map, window, join]
    TMP -->|Hết tham chiếu| GC[GC thu hồi heap]
    ST -->|Hết hạn / xóa state| GC
    T --> OUT[Sink / batch kết quả]
```

Phân biệt các khái niệm:

| Khái niệm | Ý nghĩa | Lưu ý khi đọc số liệu |
| --- | --- | --- |
| **Allocation rate** | Số byte cấp phát trong một đơn vị thời gian, ví dụ MB/s | Tăng cùng số event/s có thể bình thường; nên chuẩn hóa thêm thành byte/event |
| **Allocation per operation** | Số byte cấp phát cho một thao tác/batch có định nghĩa rõ | Thích hợp để so sánh cùng bài toán trên cùng cấu hình |
| **Heap used** | Dung lượng heap đang sử dụng tại thời điểm đo | Dao động theo chu kỳ GC; một mẫu đơn lẻ dễ gây hiểu nhầm |
| **Live set** | Tập đối tượng còn được tham chiếu sau lần thu gom phù hợp | Cần nhìn xu hướng dưới tải tương tự; không đồng nhất với mọi đối tượng đang nằm trong heap |
| **GC pause** | Khoảng thời gian ứng dụng bị tạm dừng vì một pha GC/safepoint | Ảnh hưởng đến tail latency; loại collector và pha GC quyết định mức dừng |
| **GC activity/overhead** | Tần suất, thời gian và tài nguyên CPU dành cho GC | Collector đồng thời có thể tiêu tốn CPU mà pause vẫn ngắn |
| **RSS/native memory** | Bộ nhớ tiến trình ngoài Java heap cũng được hệ điều hành tính | Bao gồm direct buffer, thread stack, metaspace, native/JIT và phần khác |

Ví dụ, một pipeline xử lý nhiều bản ghi ngắn hạn có thể có **allocation rate cao nhưng live set ổn định**: GC thu hồi các đối tượng tạm thường xuyên. Ngược lại, một cache hoặc state theo `customerId` tăng mãi có thể khiến **allocation rate không quá cao nhưng heap còn sống tăng liên tục**. Hai tình huống cần các cách khắc phục khác nhau.

### 2.1. Những nguồn tạo đối tượng trong DATA_PROCESSING

| Công đoạn | Nguồn allocation thường gặp | Điều cần xem thêm |
| --- | --- | --- |
| Đọc, giải mã | `String`, DTO, parser nodes, mảng byte, wrapper | Parse theo record hay theo batch; có giữ lại buffer không |
| Chuẩn hóa | Chuỗi mới sau `strip()`, `toUpperCase()`, split, regex, `BigDecimal` | Có chuẩn hóa lại cùng khóa nhiều lần không |
| `map` / `filter` | DTO trung gian, `Optional`, boxing/unboxing, lambda capture | JIT có thể loại bớt một số allocation; phải đo |
| `groupingBy` / `collect` | `HashMap`, entry, accumulator, boxing số nguyên | Cardinality khóa, số nhóm, kích thước state |
| Join | Bảng lookup, record ghép, buffer chờ phía còn lại | Join nhiều-nhiều, skew theo khóa và retention |
| Window | Bucket/window state, timer, index, sự kiện đến muộn | TTL, watermark, số window đang mở |
| Xử lý song song | Task, queue node, `CompletableFuture`, kết quả trung gian | Backpressure và giới hạn concurrency |
| Sink | Batch, serializer, bản sao buffer, payload request | Kích thước batch và thời gian giữ trong hàng đợi |

**Lưu ý:** `Stream API` không tự động làm chậm hoặc luôn tạo đối tượng ở mỗi bước. HotSpot có thể inline và thực hiện *escape analysis/scalar replacement*; hiệu quả phụ thuộc JDK, kiểu dữ liệu, vị trí nóng và tải. Chỉ thay `stream()` bằng vòng lặp vì cảm giác “ít allocation hơn” chưa đủ cơ sở.

## 3. Các chỉ số cần đặt cạnh nhau

### 3.1. Đo ở cả JVM và cấp pipeline

Theo dõi tối thiểu:

| Nhóm | Chỉ số | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Tải nghiệp vụ** | records/s, bytes/s đầu vào, batch size, số khóa/window | Lượng công việc có tương đương giữa hai lần đo? |
| **Cấp phát** | allocated bytes/s, B/record hoặc B/batch; top allocation sites | Mỗi bản ghi tạo bao nhiêu dữ liệu tạm, ở vị trí code nào? |
| **Heap** | heap used trước/sau GC, young/old occupancy, live set trend | Bộ nhớ có trở về mức ổn định sau các chu kỳ không? |
| **GC** | GC count, pause duration (p50/p95/p99/max), GC CPU/time | Tail latency và CPU có liên quan đến GC không? |
| **Ứng dụng** | throughput, latency p95/p99, CPU, lỗi/timeouts | Đổi bộ nhớ có thực sự cải thiện SLO không? |
| **Streaming** | event lag, queue depth, checkpoint duration, backpressure | GC có làm mất khả năng theo kịp nguồn không? |
| **Tài nguyên máy** | RSS, container memory, CPU quota, swap, OOM kill | Heap có chỉ là một phần của tổng bộ nhớ? |

Tỷ lệ cấp phát theo bản ghi có thể ước tính:

\[
\text{B/record}=\frac{\text{byte cấp phát trong khoảng đo}}{\text{số record xử lý thành công trong khoảng đo}}
\]

Nếu workload có bản ghi bị từ chối hoặc replay, phải nói rõ mẫu số là **record đã đọc**, **record hợp lệ** hay **record đầu ra**. So sánh B/record qua hai đợt có tỷ lệ lỗi khác nhau sẽ dễ sai. Cần đánh giá cả **B/s** vì tối ưu mỗi record nhưng xử lý gấp đôi số record có thể vẫn làm tổng allocation rate tăng.

### 3.2. Nhìn dạng sóng bộ nhớ, đừng chỉ nhìn giá trị tức thời

Trong GC theo thế hệ, lượng heap sử dụng thường tăng khi cấp phát, giảm sau các lần thu gom trẻ và có thể giảm sâu hơn khi các đối tượng cũ không còn được giữ. Nhưng tên thế hệ, pha thu gom và hình dạng biểu đồ khác nhau giữa G1, Parallel GC, ZGC và Shenandoah, cũng như giữa phiên bản JDK. Không áp dụng một ngưỡng hay mẫu biểu đồ của G1 cho mọi collector.

Các tín hiệu chẩn đoán sơ bộ:

- **Allocated bytes/s cao, heap sau GC ổn định:** nhiều đối tượng tạm; tối ưu có thể giảm GC CPU, nhưng cần chứng minh lợi ích ứng dụng.
- **Heap sau GC tăng qua nhiều chu kỳ cùng tải:** có thể là state/cache tăng hợp lệ hoặc giữ tham chiếu không mong muốn; kiểm tra theo thời gian và nguồn dữ liệu.
- **Old occupancy cao và có pause kéo dài:** xem collector, heap sizing, tốc độ promote, kích thước live set, và khả năng giữ state; đừng chỉ tăng heap theo phản xạ.
- **Heap ổn định nhưng RSS tăng:** điều tra direct/off-heap buffers, thread stacks, metaspace, native allocations; GC log không giải thích hết.
- **p99 latency tăng cùng mốc GC pause:** có tương quan thời gian, cần kiểm tra request traces/safepoint để xác nhận nguyên nhân.
- **GC pauses nhỏ nhưng CPU cao và throughput giảm:** với collector đồng thời, GC có thể cạnh tranh CPU với luồng xử lý.

## 4. Chuẩn bị phép đo có thể tái hiện

Thứ tự làm việc nên là:

1. **Chốt mục tiêu:** ví dụ giảm B/record và pause p99 ở tốc độ đầu vào xác định mà không làm sai tổng hợp, join hay thứ tự.
2. **Chốt điều kiện:** JDK/vendor/version, GC collector, `-Xms`/`-Xmx`, số CPU, giới hạn container, concurrency, batch size, cấu hình state và sink.
3. **Chọn dataset đại diện:** kích thước record, tỷ lệ valid/invalid, cardinality khóa, skew, chuỗi dài/ngắn, late events, tỷ lệ join match, tỷ lệ update/delete.
4. **Warm-up:** để JIT biên dịch những đường code nóng và hệ thống đạt trạng thái ổn định; tách số đo warm-up khỏi số đo chính.
5. **Thu số liệu đồng thời:** GC log, JFR/metrics, event throughput và latency, mức backpressure và state size; đồng bộ timestamp.
6. **Lặp lại nhiều lần:** đo tính biến động; tránh kết luận từ một lượt đo hoặc chỉ một giá trị cực trị.
7. **Chỉ thay một nhóm yếu tố:** ví dụ bỏ DTO trung gian; giữ cùng workload/config, đo lại và kiểm chứng output.

Trong môi trường batch, chốt input bằng manifest/checksum và theo dõi peak heap cùng thời gian xử lý từ đầu đến cuối. Trong streaming, cần tải đủ lâu để thấy window/state phát triển và thu hồi, không chỉ vài giây đầu sau restart. Với phân tán, lấy số liệu **theo worker/partition** vì một worker xử lý khóa lệch (*hot key*) có thể là điểm nghẽn dù giá trị trung bình của toàn cụm đẹp.

## 5. Bật và đọc GC log trên Java 17+

**Unified Logging** từ JDK 9 cho phép ghi thông tin GC có dấu thời gian và mức độ chi tiết. Ví dụ lệnh chạy một ứng dụng minh họa (tên JAR và heap cần thay theo môi trường thực):

```bash
java -Xms512m -Xmx512m \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar data-processing.jar
```

Lệnh trên bật tag GC ở các mức mặc định theo cấu hình logging và thông tin safepoint, xuất log ra file xoay vòng. `gc.log` phải nằm ở vị trí ứng dụng có quyền ghi. Trên Windows, có thể đặt toàn bộ tham số `java` trên **một dòng** thay vì ký tự nối dòng `\` của shell Unix. Cấu hình GC logging cần được kiểm tra trên đúng JDK dùng trong ứng dụng; tăng mức `debug/trace` có thể tạo log lớn và chi phí đáng kể.

Những thông tin nên trích từ log:

| Thành phần | Cách diễn giải |
| --- | --- |
| `uptime`/timestamp và GC ID | Gắn sự kiện GC với độ trễ request, backlog hoặc timeout |
| Nguyên nhân và loại GC | Allocation failure, young, mixed, full hoặc nhãn tương ứng collector |
| Heap trước → sau / dung lượng tối đa | Có bao nhiêu byte được thu hồi; có còn nhiều đối tượng sống không |
| Thời lượng pause | Xác định tail pause và thời điểm ứng dụng bị dừng |
| Các pha GC / concurrent cycle | Đánh giá collector đang làm gì và tiêu tốn tài nguyên bao nhiêu |
| Safepoint time | Giúp phân biệt thời gian dừng ứng dụng với một số pha GC cụ thể |

Ví dụ **số liệu giả định** trong một khoảng tải giống nhau:

| Lượt chạy | Allocation/record | GC pause p99 | Throughput | Nhận xét ban đầu |
| --- | ---: | ---: | ---: | --- |
| A — trước thay đổi | 900 B | 25 ms | 20.000 record/s | Cần xem top allocation site |
| B — sau thay đổi | 520 B | 14 ms | 21.000 record/s | Dấu hiệu tốt; vẫn cần xác minh output và tải kéo dài |

Đây là **ví dụ cách trình bày**, không phải benchmark thực nghiệm hay mục tiêu cố định. Không đánh giá chỉ bằng số lần GC: nhiều lần thu gom trẻ ngắn có thể ít ảnh hưởng hơn một lần pause dài. Số lần/loại GC cũng không có ý nghĩa tương đương khi so các collector khác nhau.

## 6. Dùng Java Flight Recorder để tìm vị trí cấp phát

**Java Flight Recorder (JFR)** ghi sự kiện hiệu năng từ JVM và giúp truy tới stack trace hoặc loại đối tượng gây allocation. Trên JDK hỗ trợ JFR, có thể khởi động một bản ghi có thời hạn từ tiến trình đang chạy:

```bash
# Liệt kê JVM và lấy PID phù hợp.
jcmd -l

# Xem trạng thái trước khi ghi (các lệnh có thể cần cùng quyền với JVM).
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info

# Ghi trong 120 giây ở cấu hình profile.
jcmd <pid> JFR.start name=dp_alloc settings=profile duration=120s filename=dp_alloc.jfr

# Xem thông tin các bản ghi đang hoạt động.
jcmd <pid> JFR.check

# Sau khi ghi xong, đọc tệp bằng công cụ JFR của JDK.
jfr print --events jdk.GarbageCollection,jdk.ObjectAllocationSample dp_alloc.jfr
```

Tên file đầu ra là ví dụ; lưu ở ổ đĩa có đủ dung lượng và quyền ghi. Tệp có thể chỉ được ghi hoàn chỉnh khi recording kết thúc; để lấy một snapshot trước đó, dùng `jcmd <pid> JFR.dump name=dp_alloc filename=...` khi recording còn hoạt động. Có thể xem `.jfr` trực quan bằng **JDK Mission Control (JMC)** nếu công cụ này có trong môi trường làm việc.

### 6.1. Tìm đúng nguồn allocation

Trong JFR/JMC, tập trung:

1. **Top allocated classes**: những loại đối tượng xuất hiện nhiều trong mẫu, ví dụ `String`, `byte[]`, `HashMap$Node`, DTO hoặc mảng trung gian.
2. **Allocation stack traces**: method nào tạo đối tượng và caller nào dẫn tới đó; ưu tiên đường code nóng theo record.
3. **Thread và thời điểm**: allocation tăng khi parse, join, serialization, checkpoint hay flush sink?
4. **GC events**: mốc pause, heap used và áp lực collector có cùng khoảng tải không?
5. **Hot paths có kết quả nghiệp vụ**: vị trí cấp phát cao có nằm trên luồng xử lý quan trọng hay chỉ ở khởi động/logging?

JFR có các nhóm sự kiện như `jdk.ObjectAllocationSample`, `jdk.ObjectAllocationInNewTLAB` và `jdk.ObjectAllocationOutsideTLAB` tùy JDK/cấu hình recording. **Sự kiện mẫu không phải bộ đếm đầy đủ mọi lần `new`**; không cộng số sample rồi coi đó là tổng chính xác. Bật thu thập stack/chi tiết dày hơn có thể làm tăng chi phí ghi nhận. Dùng JFR để **định vị** điểm nóng, sau đó kiểm chứng tổng B/op qua công cụ đo phù hợp.

### 6.2. Lệnh quan sát nhanh và giới hạn của chúng

```bash
# Xem biến động vùng heap/GC theo mẫu 1 giây, 10 lần.
jstat -gcutil <pid> 1000 10

# Chụp thống kê lớp đang có instance trong heap (có thể tốn tài nguyên).
jcmd <pid> GC.class_histogram
```

`jstat -gcutil` phản ánh phần trăm sử dụng vùng nhớ và một số bộ đếm GC theo JVM/collector; các cột có thể khác theo phiên bản JDK. Nó **không chỉ ra stack trace cấp phát**. `GC.class_histogram` cho biết số instance/byte của các lớp ở thời điểm quan sát, nhưng không tự nói chúng được tạo ở đâu hay còn sống bao lâu. Lệnh histogram và heap dump có thể ảnh hưởng đáng kể đến ứng dụng; dùng trong thời điểm kiểm soát được, đặc biệt với heap lớn.

Nếu muốn phân tích tham chiếu giữ đối tượng, cần **heap dump** và công cụ phân tích đường tham chiếu/dominator tree. Heap dump có thể lớn, chứa dữ liệu nghiệp vụ nhạy cảm và có tác động đến tiến trình. Trong pipeline có state lớn, hãy dùng môi trường phù hợp và xem liệu dữ liệu bị giữ là state cần thiết hay là retention ngoài ý muốn.

## 7. Đọc số liệu JVM qua monitoring API

Khi cần tích hợp số liệu vào dashboard, có thể lấy thông tin bằng `MemoryMXBean`, `MemoryPoolMXBean`, `GarbageCollectorMXBean`, JMX hoặc các metric exporter tương đương. Để đo **byte đã cấp phát bởi một luồng** trên HotSpot hỗ trợ extension, có thể dùng `com.sun.management.ThreadMXBean`:

```java
import java.lang.management.ManagementFactory;

public final class ThreadAllocationProbe {
    private ThreadAllocationProbe() {}

    public static long allocatedBytesOnCurrentThread(Runnable operation) {
        java.lang.management.ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();
        if (!(bean instanceof com.sun.management.ThreadMXBean hotSpotBean)
                || !hotSpotBean.isThreadAllocatedMemorySupported()) {
            throw new UnsupportedOperationException("Thread allocation metric unavailable");
        }
        if (!hotSpotBean.isThreadAllocatedMemoryEnabled()) {
            hotSpotBean.setThreadAllocatedMemoryEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long before = hotSpotBean.getThreadAllocatedBytes(threadId);
        if (before < 0) throw new IllegalStateException("No allocation counter");
        operation.run();
        long after = hotSpotBean.getThreadAllocatedBytes(threadId);
        if (after < before) throw new IllegalStateException("Invalid counter");
        return after - before;
    }
}
```

Ví dụ trên là **công cụ chẩn đoán**, không phải phép đo chuẩn cho benchmark: chính thao tác quan sát có thể phát sinh allocation; việc bật thống kê là tác dụng phụ ở cấp JVM. Chỉ tính byte cấp phát ở **luồng hiện tại**, không gộp các luồng khác hoặc allocations native. Kết quả có thể bị JIT, warm-up, nhánh chạy, GC và cách tổ chức workload ảnh hưởng; nên lặp lại và dùng JMH/JFR khi cần quyết định tối ưu hóa.

Trong môi trường phục vụ, nên giữ metric theo thời gian và so với `records/s` cùng mốc. Một biểu đồ heap used hoặc GC count đơn lẻ không đủ để giải thích suy giảm throughput. Cần kiểm tra metric có được exporter hỗ trợ cho collector/JDK thực tế và nhãn đo có nhất quán giữa các phiên bản hay không.

## 8. Ví dụ: giảm đối tượng trung gian trong pipeline tổng hợp

Cho dữ liệu đơn hàng đã giải mã. Yêu cầu: chuẩn hóa `customerId`, chỉ lấy đơn `paid`, tổng hợp `amountCents` theo khách hàng. Giả định `customerId` không `null`, đầu vào không chứa số tiền gây tràn tổng `long`, và các phép biến đổi không thay đổi trạng thái bên ngoài.

### 8.1. Hai cách triển khai có thể so sánh

```java
package example.processing;

import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;

public final class OrderTotals {
    private OrderTotals() {}

    public record Order(String customerId, long amountCents, boolean paid) {}

    static String canonicalId(String raw) {
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    // Cách A: biểu đạt pipeline bằng Stream API và DTO trung gian.
    public static Map<String, Long> streamTotals(List<Order> input) {
        return input.stream()
                .map(order -> new Order(canonicalId(order.customerId()),
                        order.amountCents(), order.paid()))
                .filter(Order::paid)
                .collect(Collectors.toMap(
                        Order::customerId,
                        Order::amountCents,
                        Math::addExact));
    }

    private static final class MutableTotal {
        long cents;
    }

    // Cách B: lọc trước, giữ bộ cộng dồn primitive theo mỗi khóa.
    public static Map<String, Long> loopTotals(List<Order> input) {
        Map<String, MutableTotal> working = new HashMap<>();
        for (Order order : input) {
            if (!order.paid()) continue;
            String key = canonicalId(order.customerId());
            MutableTotal total = working.computeIfAbsent(
                    key, ignored -> new MutableTotal());
            total.cents = Math.addExact(total.cents, order.amountCents());
        }

        Map<String, Long> snapshot = new HashMap<>();
        working.forEach((key, value) -> snapshot.put(key, value.cents));
        return Map.copyOf(snapshot);
    }
}
```

Hai cách trả về cùng dạng dữ liệu (`Map<String,Long>`) theo hợp đồng đầu vào. Cách B tránh tạo `Order` mới cho từng bản ghi `paid` và dùng một accumulator chứa `long` cho mỗi khóa, rồi tạo bản xuất cuối. Nhưng nó vẫn có thể tạo `String`, object theo nhóm và boxing khi xuất map. Cách A có thể được JIT tối ưu một phần nhờ inline/escape analysis. **Không suy luận kết quả tốc độ hoặc allocation chỉ từ mã nguồn:** phải benchmark trên workload đại diện.

Một số khác biệt cần kiểm chứng: thứ tự duyệt map không được coi là nghiệp vụ; hai cách đều dùng `Math.addExact` để phát hiện overflow; việc chuẩn hóa trước hay sau filter chỉ tương đương nếu record không hợp lệ đã được kiểm tra ở upstream và chuẩn hóa không phát sinh side effect. `MutableTotal` không thread-safe: chỉ dùng cục bộ trong một lần gọi tuần tự, không chia sẻ accumulator giữa các thread. Nếu pipeline thật cần join/window/state, phải giữ cùng quy tắc cập nhật trước khi thay phương án xử lý.

### 8.2. Kiểm thử tính đúng đắn trước khi benchmark

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import example.processing.OrderTotals.Order;

class OrderTotalsTest {
    @Test
    void bothMethodsProduceSameTotals() {
        List<Order> input = List.of(
                new Order(" acme ", 100, true),
                new Order("ACME", 250, true),
                new Order("beta", 900, false),
                new Order(" beta ", 500, true));
        Map<String, Long> expected = Map.of("ACME", 350L, "BETA", 500L);

        assertEquals(expected, OrderTotals.streamTotals(input));
        assertEquals(expected, OrderTotals.loopTotals(input));
        assertEquals(OrderTotals.streamTotals(input),
                OrderTotals.loopTotals(input));
        assertEquals(Map.of(), OrderTotals.loopTotals(List.of()));
    }
}
```

Nên mở rộng test sang phân bố khóa lệch, chuỗi Unicode, bản ghi bị lọc, đầu vào rỗng, các khóa trùng và overflow. Với một dataset sinh có seed cố định, so kết quả theo **từng khóa**, tổng tiền và số nhóm. Nếu ứng dụng có dedup, cập nhật tăng dần hoặc thời gian cửa sổ, hãy so cả kết quả sau replay/restart; tối ưu collection không được làm đổi hợp đồng nghiệp vụ.

## 9. Đo hai phương án bằng JMH

Benchmark tự viết với `System.nanoTime()` quanh một lần chạy dễ bị sai do warm-up, JIT, dead-code elimination và GC từ công việc khác. **Java Microbenchmark Harness (JMH)** cung cấp warm-up, fork và profiling để so sánh các thao tác nhỏ trong điều kiện có kiểm soát.

Một benchmark tối giản (JMH là thư viện riêng, cần khai báo dependency/build setup phù hợp):

```java
package example.processing;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class OrderTotalsBenchmark {
    @Param({"1000", "10000"})
    public int size;

    private List<OrderTotals.Order> orders;

    @Setup(Level.Trial)
    public void setup() {
        List<OrderTotals.Order> values = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            values.add(new OrderTotals.Order(" customer-" + (i % 100),
                    100L + (i % 50), i % 4 != 0));
        }
        orders = List.copyOf(values);
    }

    @Benchmark
    public java.util.Map<String, Long> streamTotals() {
        return OrderTotals.streamTotals(orders);
    }

    @Benchmark
    public java.util.Map<String, Long> loopTotals() {
        return OrderTotals.loopTotals(orders);
    }
}
```

Khi dự án đã tạo JMH benchmark JAR, có thể chạy dạng:

```bash
java -jar benchmarks.jar '.*OrderTotalsBenchmark.*' -prof gc
```

Đọc **throughput** cùng các metric profiler, đặc biệt `gc.alloc.rate.norm` (byte/op theo định nghĩa một lần benchmark gọi hàm) và `gc.alloc.rate`. Trong ví dụ, **một operation = tổng hợp cả danh sách**, nên B/op **không** đồng nghĩa B/record; để so theo bản ghi, chia B/op cho `size`. Đối chiếu cùng JDK, heap, fork, CPU và dataset. Test quy mô lớn và tải hệ thống kéo dài vẫn cần thiết: phương án thắng microbenchmark chưa chắc thắng khi DB, network, partition và sink mới là nút cổ chai.

**Không biến “zero allocation” thành mục tiêu tuyệt đối.** Một đối tượng tạm rẻ có thể giúp code đơn giản hơn hoặc tránh cache giữ dữ liệu quá lâu. Thay đổi hợp lý phải làm giảm chi phí có ý nghĩa mà vẫn giữ đúng kết quả, tăng độ ổn định hoặc cải thiện throughput/latency được đo thực tế.

## 10. Tối ưu theo nguyên nhân, không theo triệu chứng

| Quan sát sau profiling | Can thiệp nên thử | Rủi ro/kiểm thử kèm theo |
| --- | --- | --- |
| Chuẩn hóa lại cùng `customerId` nhiều lần | Chuẩn hóa một lần ở ranh giới đầu vào và truyền dạng canonical | Thay đổi quy tắc Unicode/locale có thể đổi khóa group/join |
| Rất nhiều DTO chỉ để chuyển qua bước `map` kế tiếp | Hợp nhất phép biến đổi nóng hoặc chuyển sang dạng dữ liệu gọn | Giữ hợp đồng, thứ tự và error handling |
| Boxing `Long` theo từng record trong tổng hợp | Dùng accumulator primitive theo khóa / collection chuyên dụng khi phù hợp | Thread safety, overflow, copy kết quả, khả năng đọc code |
| Chuỗi tạm từ `split`, regex hoặc format trong vòng lặp | Parse theo vị trí, dùng parser phù hợp hoặc chuẩn hóa một lần | Test dữ liệu biên, invalid encoding và cấu trúc dữ liệu |
| Giữ toàn bộ `List` đầu vào batch rất lớn | Chia batch, xử lý theo chunk hoặc stream có giới hạn bộ nhớ | Kết quả group/join và thứ tự phải bảo toàn |
| State/window không được dọn sau watermark/TTL | Thiết lập retention có chủ đích, metric state size và cleanup | Late event, replay, dedup có thể cần state cũ |
| Sink chậm gây hàng đợi tăng | Bounded queue, backpressure, concurrency và batch size có giới hạn | Timeout, retry, dữ liệu dở và tính nhất quán checkpoint |
| GC pauses cao với live set lớn | Xem kích thước state, heap, collector và chính sách lưu giữ | Đo lại throughput, memory limit, CPU; tránh chỉ tăng heap |

### 10.1. GC tuning là bước sau khi hiểu workload

Thay đổi `-Xmx`, chọn collector hay chỉnh tham số GC có thể giúp, nhưng hiệu quả phụ thuộc **live set**, allocation rate, CPU budget và độ trễ mục tiêu. G1, ZGC, Shenandoah và Parallel GC có các đánh đổi throughput/latency/bộ nhớ khác nhau; một cấu hình phù hợp trên máy nhiều core chưa chắc tốt trong container bị giới hạn CPU. Trước khi tinh chỉnh, xác nhận cờ hỗ trợ trên đúng JDK, và tránh sao chép tham số tuning từ ứng dụng không cùng workload.

Giảm heap quá mức có thể tăng áp lực GC hoặc gây `OutOfMemoryError`; tăng heap có thể giảm tần suất thu gom nhưng cũng tăng RSS và có thể ảnh hưởng pause tùy collector. Khi bộ nhớ container bị giới hạn, cộng cả native/direct/metaspace/thread stack vào ngân sách. Tối ưu hóa allocation trong code và kiểm soát retention của state thường giúp giải quyết nguyên nhân rõ ràng hơn.

## 11. Những bẫy khi theo dõi batch, streaming và phân tán

### 11.1. Batch

Batch có thể tạo đỉnh bộ nhớ khi đọc toàn bộ file, giữ nhiều collection tạm hoặc gom nhóm với số khóa lớn. Thống kê **peak heap/RSS**, B/record, throughput toàn batch và liệu hệ thống có phải spill sang ổ đĩa không. Khi thay `collect(toList())` bằng pipeline từng phần, kiểm tra các phép cần toàn bộ dữ liệu như sort, global top-N, distinct, join hay tổng hợp có phụ thuộc thứ tự.

### 11.2. Streaming và window

Trạng thái cửa sổ tăng khi throughput tăng, watermark đứng yên hoặc sự kiện đến muộn kéo dài thời gian giữ. GC sau restart có thể khác hẳn khi đã tích lũy state nhiều giờ. Đặt GC pause cạnh **source lag**, watermark delay, số window đang mở, checkpoint duration và số event replay. Nếu GC gây trễ checkpoint, backpressure có thể khiến input queue tăng; cần biết đâu là nguyên nhân và đâu là hệ quả.

### 11.3. Phân tán

Quan sát từng worker, không chỉ số trung bình cụm. Một partition hot key gây state lớn, allocation/record cao, GC pressure và tail latency tăng trong khi các partition khác vẫn ổn. Khi rescale, kiểm tra chi phí serialize/deserialize state và thời gian restore. Việc tăng số worker không chữa được cardinality skew nếu khóa nóng vẫn rơi vào một worker.

### 11.4. Heap, direct memory và vòng đời dữ liệu

Java GC chủ yếu quản lý đối tượng trên heap; phần memory native/direct/mapped không được giải thích hoàn toàn bằng heap used. Nếu **RSS tăng nhưng heap ổn định**, thu thập số liệu phù hợp về direct buffer, thread count, metaspace và native memory. Trên HotSpot có thể bật Native Memory Tracking khi khởi động (ví dụ `-XX:NativeMemoryTracking=summary`) rồi dùng `jcmd <pid> VM.native_memory summary`; đây là công cụ chẩn đoán có chi phí và không bao quát mọi cấp phát của thư viện bên ngoài JVM. Phân biệt `OutOfMemoryError: Java heap space`, `Direct buffer memory`, metaspace và tình huống container bị OOM kill.

## 12. Quy trình điều tra sự cố thực tế

Giả sử pipeline streaming bị tăng latency p99 và backlog mỗi khi nguồn gửi dữ liệu lớn:

1. **Đo tải và ảnh hưởng:** số record/s, độ dài input, tỷ lệ invalid, latency, backlog và CPU; xác định đoạn thời gian lỗi.
2. **Ghép timeline:** GC pause và safepoint từ log, allocation rate từ JFR/metrics, checkpoint duration và sink latency.
3. **Kiểm tra live set:** heap sau GC có trở về mức gần ổn định hay cứ tăng? Nếu tăng, xem state/window/cardinality/retention và phân tích heap khi cần.
4. **Tìm allocation site:** JFR cho thấy nhiều `String` trong `normalizeCustomerId`, `Map` trong `groupingBy` hay `byte[]` khi serialize; xác nhận stack và tải tương ứng.
5. **Chọn một thay đổi:** ví dụ chuẩn hóa ID một lần, bỏ DTO trung gian hoặc giới hạn batch/queue; giữ nguyên quy tắc nghiệp vụ.
6. **Kiểm chứng correctness:** dùng dữ liệu cố định kiểm tra tổng theo khóa, join, lỗi parse, update/delete, late event và kết quả sau replay.
7. **Đo lại:** JMH để cô lập hotspot; kiểm thử tải để đo B/record, pause p99, throughput, p99 latency, RSS và backlog dưới cùng điều kiện.
8. **Theo dõi khi đưa vào sử dụng:** ghi baseline, ngưỡng cảnh báo theo SLO và kiểm tra lại trên worker/cardinality lớn nhất.

Ví dụ bảng ghi nhận trước và sau (cột số phải lấy từ phép đo thực tế, không giả định):

| Trường | Baseline | Sau tối ưu | Yêu cầu đánh giá |
| --- | --- | --- | --- |
| JDK/collector/heap | Ghi rõ | Ghi rõ | Phải so được với nhau |
| Throughput (record/s) | Đo | Đo | Không giảm ngoài mức chấp nhận |
| Allocation (B/record) | Đo | Đo | Xem mức giảm có nhất quán không |
| GC pause p99/max | Đo | Đo | Đối chiếu SLO và số mẫu |
| CPU GC / total CPU | Đo | Đo | Xem CPU tiết kiệm có đáng kể không |
| Heap sau GC / RSS | Đo | Đo | Không giữ state vô hạn hoặc vượt limit |
| Backlog / checkpoint | Đo | Đo | Streaming vẫn theo kịp nguồn |
| Kết quả nghiệp vụ | Oracle | So khớp | Không thiếu/trùng/đổi khóa hoặc sai window |

## 13. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| Thấy GC liên tục rồi kết luận rò rỉ | Đối tượng tạm ngắn hạn có thể được thu hồi bình thường | Xem live set sau GC, retention và nguồn giữ tham chiếu |
| Chỉ xem `heap used` tại một thời điểm | Dễ bắt đúng đỉnh ngay trước khi GC | Theo dõi nhiều chu kỳ và các mốc sau GC |
| Chỉ so thời gian một lần chạy `System.nanoTime()` | Nhiễu JIT, OS, GC, disk/network | Warm-up, lặp lại, JMH và test tải có kiểm soát |
| So B/op giữa benchmark có batch size khác nhau | “Một operation” không cùng lượng việc | Chuẩn hóa thành B/record hoặc cùng batch size |
| Coi JFR allocation sample là mọi đối tượng được tạo | Sample/event có chi phí và không đầy đủ | Dùng JFR để tìm stack, dùng counter/JMH để định lượng |
| Giảm `new` nhưng giữ cache không giới hạn | Ít cấp phát nhưng live set và RSS tăng | Đo retention, TTL, độ lớn state và hiệu quả thật |
| Tắt/mở GC hoặc gọi `System.gc()` trong benchmark | Thay đổi workload và có thể tạo pause giả | Để JVM hoạt động theo cấu hình thực tế, đo qua nhiều lần |
| Tối ưu bằng shared mutable map trong `parallelStream` | Race condition, kết quả không xác định | Collector đúng luật hoặc phân vùng state, kiểm thử đồng thời |
| Thay collector rồi kết luận code tối ưu | Nhiều biến đổi cùng lúc | Khóa cấu hình khi so code, kiểm thử tuning riêng |
| GC pause thấp nên loại trừ GC | Collector đồng thời vẫn có thể tiêu tốn CPU | Ghép GC CPU, throughput, allocated bytes/s và latency |
| Chỉ tăng `-Xmx` khi RSS gần vượt limit | Native memory còn chiếm phần đáng kể | Theo dõi heap và ngoài heap, giới hạn container |

## 14. Bài tập vận dụng

**Bài 1 — Phân biệt allocation và retention.** Một pipeline có heap biến thiên từ 150 lên 350 MB rồi về 160 MB sau GC, trong khi pipeline khác có đáy heap sau GC tăng dần từ 160 lên 480 MB. Đề xuất giả thuyết, metric và phương pháp thu thập bằng JFR/GC log trước khi thay code.

**Bài 2 — Tìm hotspot.** Xây một pipeline đọc `List<Order>` có bước `.map(Order::normalized)` rồi `.collect(groupingBy(...))`. Dùng JFR hoặc JMH `-prof gc` xác định B/record và stack cấp phát, thử loại DTO trung gian. Kiểm tra kết quả theo khóa với input có mã chứa khoảng trắng, key trùng, bản ghi bị lọc và nhiều customer.

**Bài 3 — So sánh hai tải.** Lần A xử lý 10.000 record/s với allocation 700 B/record, lần B xử lý 20.000 record/s với allocation 600 B/record. Tính tổng byte cấp phát mỗi giây và giải thích vì sao B/record giảm nhưng GC pressure tổng thể vẫn có thể tăng.

**Bài 4 — Streaming state.** Một cửa sổ giữ dữ liệu 30 phút nhưng watermark bị trễ 2 giờ. Thiết kế dashboard gồm số window đang mở, state bytes, heap sau GC, source lag, checkpoint duration và p99 latency. Nêu kiểm thử tính đúng đắn khi rút ngắn retention.

**Bài 5 — Phân tán.** Có bốn worker, một worker xử lý 70% sự kiện vì khóa nóng. Đề xuất cách thu metric theo partition, kiểm tra memory/GC skew và phương án phân vùng lại mà không phá tính đúng đắn của tổng hợp hoặc join.

## 15. Checklist trước khi kết luận đã tối ưu GC/allocation

- [ ] Có baseline cùng JDK/collector/heap, CPU, giới hạn container, concurrency và dữ liệu đại diện.
- [ ] Đã xác định rõ B/operation, B/record, B/s và mẫu số tương ứng.
- [ ] Có GC log hoặc metric về pause, GC hoạt động và xu hướng heap sau thu gom.
- [ ] Đã dùng JFR/profiler hoặc bằng chứng tương đương để tìm **allocation site** cụ thể.
- [ ] Phân biệt đối tượng tạm được thu hồi, state giữ hợp lệ và retention bất thường.
- [ ] Kiểm tra cả RSS, direct/native memory nếu heap không giải thích mức dùng bộ nhớ.
- [ ] Đã đo ảnh hưởng đến throughput, p95/p99 latency, CPU, backlog và checkpoint.
- [ ] Mọi thay đổi giữ đúng normalize/filter/group/join/window, không làm mất/trùng dữ liệu.
- [ ] Đã chạy benchmark/tải lặp lại, có warm-up và cùng điều kiện so sánh.
- [ ] Đã ghi lại số liệu, quyết định tối ưu và giới hạn áp dụng để kiểm tra khi workload đổi.

**Ghi nhớ:** Cấp phát nhiều đối tượng là một tín hiệu cần đo, không tự nó là lỗi. Hiểu rõ **đối tượng được tạo ở đâu, sống bao lâu, GC tiêu tốn gì và điều đó ảnh hưởng thế nào đến kết quả cùng SLO** mới giúp tối ưu pipeline dữ liệu đúng hướng.
