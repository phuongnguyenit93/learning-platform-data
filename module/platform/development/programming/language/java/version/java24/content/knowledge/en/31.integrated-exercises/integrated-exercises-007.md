# So sánh cấu hình GC cùng compact object header trên workload kiểm soát

## 1. Bài thực hành tổng hợp giải quyết vấn đề gì?

Một ứng dụng Java giữ hàng triệu đối tượng nhỏ trong heap có thể gặp **áp lực bộ nhớ, tăng tần suất garbage collection (GC), giảm throughput hoặc xuất hiện những đợt latency cao**. Khi nâng JDK, có ít nhất hai hướng điều chỉnh:

1. **Chọn garbage collector (GC)**: ví dụ **G1** để cân bằng throughput và độ trễ, hoặc **Parallel GC** ưu tiên tổng công việc hoàn thành khi ứng dụng chấp nhận những lần dừng *stop-the-world* dài hơn.
2. **Chọn layout của object header**: bật **Compact Object Headers (COH)** để giảm byte metadata trên mỗi Java object, đặc biệt hữu ích khi heap chứa rất nhiều đối tượng nhỏ.

Hai quyết định **tác động qua lại**, nhưng **không đồng nghĩa với nhau**. GC quyết định cách đánh dấu, thu hồi, di chuyển đối tượng và phân phối CPU/pauses; compact header quyết định cách HotSpot **biểu diễn metadata trong phần đầu đối tượng**. Với cùng workload, giảm kích thước đối tượng có thể giảm áp lực GC và tăng cache locality; đồng thời một collector khác có chiến lược pauses, CPU và memory headroom khác.

Bài học **“So sánh cấu hình GC cùng compact object header trên workload kiểm soát”** thuộc chương **Thực hành tổng hợp Java 24** của module **JAVA_VERSION_JAVA24**. Đây là bài lab về **phương pháp thực nghiệm**: dùng một JDK, một chương trình, một bộ dữ liệu và một cấu hình tài nguyên để tách ảnh hưởng của **GC**, **compact headers** và **tương tác giữa hai yếu tố**.

> **Trạng thái hiện hành (29/11/2026):** **Java 24** cung cấp compact headers ở mức **experimental**, theo **JEP 450**, phải bật bằng `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`. **JDK 25–26** có tính năng **product/opt-in** theo **JEP 519**, chỉ cần `-XX:+UseCompactObjectHeaders`. **JDK 27** bật compact headers **theo mặc định** theo **JEP 534**; hiện vẫn có `-XX:-UseCompactObjectHeaders` để tắt khi điều tra hồi quy, nhưng đường tắt này dự kiến bị deprecate/loại bỏ trong tương lai. Những giá trị cờ theo từng JDK **không thể dùng thay thế cho nhau một cách máy móc**. Java 24 là môi trường lịch sử được chọn để học và tái lập; khi triển khai mới, dùng JDK đang được vendor hỗ trợ theo chính sách của tổ chức.

**Kết quả cần đạt:** thiết lập được **ma trận 2×2**, có chương trình Java 24 tự chứa tạo **live set lớn bằng những đối tượng nhỏ** và **allocation churn** có kiểm soát; chạy đủ bốn cấu hình; đọc kết quả GC logs, memory và throughput; phân tích trade-off; hiểu khi nào kết quả **không đủ tin cậy** để đưa vào production.

Nguồn gốc kỹ thuật: [JEP 450](https://openjdk.org/jeps/450), [JEP 519](https://openjdk.org/jeps/519), [JEP 534](https://openjdk.org/jeps/534), [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html).

## 2. Kiến thức nền: GC và compact header khác nhau ở đâu?

### 2.1. Một object trên HotSpot chiếm bao nhiêu byte?

Trên nhiều cấu hình **HotSpot 64-bit** với compressed class pointers và object alignment 8 byte, một **object header truyền thống** dài **12 byte**. **Compact Object Headers** gộp metadata theo JEP 450, giảm phần header xuống **8 byte**. Con số này là **mô hình điển hình**, không có nghĩa mọi object trong mọi VM/platform tự động tiết kiệm đúng 4 byte đã *cấp phát*.

Một ví dụ:

```java
final class Tiny {
    final int id;     // 4 bytes
    final int score;  // 4 bytes

    Tiny(int id, int score) {
        this.id = id;
        this.score = score;
    }
}
```

Nếu object alignment 8 byte và không có field/layout bất thường:

| Thành phần | Header truyền thống | Compact header |
| --- | ---: | ---: |
| Header | 12 B | 8 B |
| Hai trường `int` | 8 B | 8 B |
| Kích thước trước padding | 20 B | 16 B |
| Kích thước sau alignment 8 B (**minh họa**) | **24 B** | **16 B** |
| Chênh lệch trong ví dụ này | | **8 B/object** |

**Vì sao giảm 8 B, không phải 4 B?** Bởi alignment có thể tạo thêm padding ở layout cũ. Với một kiểu khác, 4 byte header tiết kiệm được có thể chỉ giảm 0, 4 hoặc 8 byte cấp phát tùy kích thước fields, alignment, loại object/array và cấu hình JVM. **Không dùng bảng minh họa này làm bằng chứng cho object size thực tế** trên một build chưa được xác minh.

**Ví dụ toán học, không phải kết quả benchmark:** giữ sống 2 triệu `Tiny` như ví dụ sẽ tạo chênh lệch xấp xỉ **16 MB** riêng phần các đối tượng `Tiny` nếu mỗi cái thực sự giảm từ 24 xuống 16 B. Phần array giữ references, các object khác, GC bookkeeping, alignment vùng nhớ và native memory **không** được tính vào đó. Ở workload dominated by primitive arrays hoặc direct buffers, lợi ích có thể thấp hơn nhiều.

### 2.2. GC và layout có thể ảnh hưởng nhau

```mermaid
flowchart TD
    A[Workload: retained small objects + short-lived allocations] --> B[Object count & object sizes]
    B --> C[Heap occupancy / allocation pressure]
    C --> D[GC frequency and amount of live data]
    D --> E[Pauses, concurrent CPU, throughput]
    B --> F[CPU cache locality / object traversal cost]
    F --> E
    G[Compact headers OFF / ON] --> B
    H[GC strategy: G1 / Parallel] --> D
    I[Same JDK / heap / CPU / work] --> A
```

Một collector có thể hưởng lợi từ lượng live data nhỏ hơn, **nhưng điều đó không bảo đảm p99 tốt hơn hoặc throughput cao hơn**. Layout, marking/evacuation, card barriers, JIT, khóa đồng bộ và CPU caches đều có thể tạo hiệu ứng khác nhau. Phép đo phải bao gồm **chi phí thực tế của ứng dụng** và **footprint**, không chỉ số lượng GC.

### 2.3. Hai GC thích hợp để làm ma trận cơ bản

| Đặc tính | **G1**: `-XX:+UseG1GC` | **Parallel**: `-XX:+UseParallelGC` |
| --- | --- | --- |
| Định hướng | Cân bằng throughput và mục tiêu pause | Tối ưu công việc tổng thể, dùng nhiều GC worker threads |
| Hoạt động | Generational, incremental, một số công việc concurrent; có các stop-the-world pauses | Generational, các pha collection chủ yếu stop-the-world và parallel |
| Kỳ vọng thường gặp | Pauses tương đối dễ kiểm soát hơn trong một số workload | Có thể đạt throughput cao hơn nếu chấp nhận pauses dài hơn |
| Điểm đánh đổi | CPU concurrent và metadata/region management | Các đợt dừng tập trung có thể ảnh hưởng tail latency |
| Có phù hợp mọi dịch vụ? | **Không**; cần đo | **Không**; cần đo |

Trong **JDK 24**, **G1 là default ở phần lớn môi trường** và có thể chọn tường minh bằng `-XX:+UseG1GC`; Parallel phải chọn bằng `-XX:+UseParallelGC`. Trên **JDK 27**, **JEP 523** làm G1 thành **default ở mọi môi trường**. Trong bài lab, luôn **ghi rõ GC flag** để kết quả không phụ thuộc defaults của VM/hardware.

**ZGC/Shenandoah cũng là những GC có giá trị**, nhưng không nằm trong ma trận cốt lõi để giữ phép so sánh gọn. ZGC từ JDK 24 **chỉ còn chế độ generational** (JEP 490) và có mục tiêu low latency khác G1/Parallel. Shenandoah có mức hỗ trợ tùy vendor/build và generational mode của JDK 24 là **experimental**. Nếu mở rộng thêm collectors, tạo các thí nghiệm riêng, preflight flags và không trộn các trạng thái **default/experimental** khác nhau vào một kết luận đơn giản.

Nguồn: [Oracle JDK 24 — Available Collectors](https://docs.oracle.com/en/java/javase/24/gctuning/available-collectors.html), [G1 GC](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-g1-garbage-collector1.html), [Parallel Collector](https://docs.oracle.com/en/java/javase/24/gctuning/parallel-collector1.html), [ZGC](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html), [JEP 523](https://openjdk.org/jeps/523).

## 3. Thiết kế thực nghiệm **2 × 2** và cách diễn giải

Chúng ta giữ **cùng JDK 24 build và workload**, thay đổi hai trục độc lập:

| Cell | GC | Compact Object Headers | Cờ đặc trưng trên **JDK 24** |
| --- | --- | --- | --- |
| **G1-OFF** | G1 | OFF | `-XX:+UseG1GC -XX:-UseCompactObjectHeaders` |
| **G1-ON** | G1 | ON | `-XX:+UseG1GC -XX:+UseCompactObjectHeaders` |
| **PAR-OFF** | Parallel | OFF | `-XX:+UseParallelGC -XX:-UseCompactObjectHeaders` |
| **PAR-ON** | Parallel | ON | `-XX:+UseParallelGC -XX:+UseCompactObjectHeaders` |

**Chú ý:** Trên JDK 24, cần **`-XX:+UnlockExperimentalVMOptions` đặt trước flag `UseCompactObjectHeaders`** trong **cả bốn cells**, kể cả khi chỉ định `-XX:-UseCompactObjectHeaders`. Điều này giữ startup options đồng nhất và không bị từ chối do chưa unlock experimental option.

Ma trận trả lời **ba nhóm câu hỏi**, không phải một câu:

1. **Hiệu ứng của compact headers dưới cùng GC**: G1-ON so G1-OFF; PAR-ON so PAR-OFF.
2. **Hiệu ứng của collector dưới cùng layout**: G1-OFF so PAR-OFF; G1-ON so PAR-ON.
3. **Interaction (tương tác)**: lợi ích của compact headers có khác nhau giữa hai collectors không?

Ví dụ về throughput:

\[
\Delta_\mathrm{COH,G1}=T_{\mathrm{G1,ON}}-T_{\mathrm{G1,OFF}}
\]

\[
\Delta_\mathrm{COH,Parallel}=T_{\mathrm{PAR,ON}}-T_{\mathrm{PAR,OFF}}
\]

\[
\mathrm{Interaction}=\Delta_\mathrm{COH,G1}-\Delta_\mathrm{COH,Parallel}
\]

Nếu interaction khác 0, **không** có một phần trăm “compact headers luôn tăng throughput” độc lập với GC. Đây chỉ là **khác biệt quan sát**; muốn diễn giải nhân quả chắc chắn cần lặp run, kiểm soát nhiễu, dữ liệu đủ lớn và phân tích độ bất định.

### 3.1. Thế nào là **workload kiểm soát**?

Trong bài:

- **Live set cố định**: 2.000.000 đối tượng `Tiny` được giữ qua toàn bộ vòng đo.
- **Churn cố định**: mỗi round tạo một array và 100.000 `Tiny` tồn tại ngắn hạn; phần lớn sẽ chết khi vòng mới thay thế nó.
- **Warmup tách khỏi measurement**: 20 rounds không tính vào time window.
- **Measured window**: 100 rounds tương tự, không thay đổi logic giữa bốn cells.
- **Checksum**: đọc các fields để ngăn workload trở thành phép thử tạo object rỗng bị tối ưu bỏ qua toàn bộ.
- **Heap giống nhau**: `-Xms512m -Xmx512m`, không tùy tiện thay heap ở một cell để “tránh GC”.
- **CDS đồng nhất**: `-Xshare:off` ở **cả bốn cells** để giảm nhiễu do tình trạng archives ở JDK 24 (phần 4 giải thích).

Những giá trị trên là **mẫu bài lab có quy mô vừa phải**. Khi đưa sang service thật, chọn số lượng và dữ liệu phản ánh production. Nếu máy chỉ có RAM rất nhỏ, **giảm tất cả tham số cho mọi cell giống nhau** và ghi lý do, không chỉ giảm ở cấu hình chậm hơn.

## 4. Kiểm tra JDK 24, flags và **CDS archive** trước khi chạy

### 4.1. Đúng JDK mới có thể so đúng

```bash
java --version
javac --version
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version
```

Trong `PrintFlagsFinal`, tìm các tên **`UseCompactObjectHeaders`, `UseG1GC`, `UseParallelGC`, `ObjectAlignmentInBytes`, `UseCompressedOops`** và ghi giá trị. Output nhiều; bạn có thể lọc theo công cụ của shell, nhưng không biến một dòng grep thành toàn bộ manifest benchmark.

**Không** suy theo tên flag rằng một JVM có hỗ trợ tính năng. JEP 450 nhằm HotSpot trên **64-bit architectures**; các **JDK vendors/builds/ports** có thể hỗ trợ khác nhau. Nếu một trong bốn cấu hình khởi động thất bại, ghi **“unsupported configuration”** với stderr chính xác và **không** đưa ra số liệu giả cho cell đó.

### 4.2. Vì sao lab dùng `-Xshare:off`?

Oracle JDK 24 release notes, mục **JDK-8341553**, cho biết những **CDS archives dành cho compact headers** chưa được bao gồm sẵn trong bản Oracle JDK 24. Khi bật compact headers, nếu VM không có archive tương thích, startup/class sharing có thể khác đáng kể với bản headers truyền thống.

Để tập trung vào **GC + object layout**, các lệnh **đều dùng `-Xshare:off`**:

- Không phải cờ bắt buộc để dùng compact headers.
- Không khuyến nghị tắt CDS/AOT mãi mãi trong production.
- Giúp giảm một **biến gây nhiễu** trong bài lab, đặc biệt khi ai đó đo cả startup hoặc chưa chuẩn bị archive tương thích.

Nếu muốn phân tích **startup thực tế**, thực hiện một loạt thí nghiệm **riêng có CDS/AOT hợp lệ**, theo đúng tài liệu JDK và không trộn với số đo GC throughput. Trên JDK 25/27 có cơ chế CDS archives cho compact-header layout khác JDK 24; **đừng dùng lại câu lệnh tạo archive của một JDK trên một release khác mà không kiểm tra manual**.

Nguồn: [Oracle JDK 24 Release Notes — JDK-8341553](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle JDK 27 Release Notes — Compact Object Headers](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

### 4.3. Cố định heap, CPU và workload trước

Checklist preflight:

| Tham số | Giá trị minh họa | Tại sao phải giữ cố định? |
| --- | --- | --- |
| JDK | Cùng `java 24.x` vendor/build | JIT, header layout và GC implementation thay đổi theo release |
| CPU | Cùng số core/quota và cùng node class | GC parallelism, allocation throughput và JIT warmup |
| RAM | Cùng container memory limit | OOM/RSS có thể khác dù `-Xmx` giống |
| Java heap | `-Xms512m -Xmx512m` | Fixed capacity giúp tránh thay đổi resizing trong test |
| CDS | `-Xshare:off` cả bốn cells | Cố định trạng thái class-data sharing |
| TLAB/GC tuning | Giữ defaults khác nhau do GC, không tự đặt target tùy ý | Tránh biến một thí nghiệm hai trục thành mười trục |
| Objects | `live=2_000_000, batch=100_000` | Cùng live set và allocation pressure |
| Rounds | `warmup=20, measured=100` | Cùng thời gian tương đối cho JIT/GC và phép đo |
| Observability | Cùng `-Xlog`, cùng JFR mode | Instrumentation có overhead |

**Lưu ý:** `-XX:MaxGCPauseMillis` là **mục tiêu mềm, không phải cam kết tuyệt đối**; nó đặc biệt có ý nghĩa với G1. Đừng ép cùng một target pause lên Parallel rồi tuyên bố đây là phép so sánh công bằng, vì cơ chế chọn collection khác nhau. Giữ default GC-specific tuning cho vòng đầu; nếu tuning, làm một round riêng có mục tiêu và giới hạn rõ.

## 5. Chương trình Java 24 **tự chứa** tạo live set và churn

Ví dụ này không dùng JOL, JMH hoặc thư viện ngoài. Nó cố ý dùng đối tượng **hai trường `int`** để header chiếm tỷ lệ lớn trong layout. Đây là **macro-lab tối giản**, không phải benchmark đủ độ tin cậy để đưa ra phần trăm hiệu năng sản phẩm.

Tạo file **`GcHeaderMatrix24.java`**:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.Arrays;

public final class GcHeaderMatrix24 {

    // Hai int: object đủ nhỏ để phần header có thể ảnh hưởng đáng kể.
    static final class Tiny {
        final int id;
        final int score;

        Tiny(int id, int score) {
            this.id = id;
            this.score = score;
        }
    }

    // Giữ strong references để JIT không được tự coi toàn bộ đối tượng
    // là dữ liệu cục bộ không quan sát được ở ngoài phương thức.
    static volatile Tiny[] retained;
    static volatile Tiny[] lastBatch;
    static volatile long checksumSink;

    private static int parse(String text, String name, int min, int max) {
        int value = Integer.parseInt(text);
        if (value < min || value > max) {
            throw new IllegalArgumentException(
                    name + " must be in [" + min + ", " + max + "]");
        }
        return value;
    }

    // Các đối tượng trong batch thoát ra qua volatile lastBatch.
    // Đọc các fields rồi tạo checksum để kiểm tra workload đã chạy.
    private static long allocateBatch(int round, int count) {
        Tiny[] batch = new Tiny[count];
        for (int i = 0; i < count; i++) {
            batch[i] = new Tiny(i + round, i ^ round);
        }

        long sum = 0;
        for (int i = 0; i < count; i += 257) {
            sum += batch[i].id;
            sum ^= batch[i].score;
        }
        lastBatch = batch;
        return sum;
    }

    private static double percentileMs(long[] durations, double p) {
        long[] sorted = durations.clone();
        Arrays.sort(sorted);
        int index = Math.max(0,
                Math.min(sorted.length - 1,
                        (int) Math.ceil(sorted.length * p) - 1));
        return sorted[index] / 1_000_000.0;
    }

    private static double usedHeapMiB() {
        MemoryUsage usage =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
        return usage.getUsed() / 1_048_576.0;
    }

    public static void main(String[] args) {
        // Dùng cùng bốn tham số cho MỌI cell.
        // Ví dụ: 2000000 100000 20 100
        if (args.length != 4) {
            System.err.println(
                "Usage: java GcHeaderMatrix24 <live> <batch> <warmup> <measured>");
            System.exit(2);
        }

        int live = parse(args[0], "live", 1, 5_000_000);
        int batchCount = parse(args[1], "batch", 1, 500_000);
        int warmup = parse(args[2], "warmup", 0, 1_000);
        int measured = parse(args[3], "measured", 1, 1_000);

        long prepareStart = System.nanoTime();
        Tiny[] roots = new Tiny[live];
        for (int i = 0; i < live; i++) {
            roots[i] = new Tiny(i, i ^ 0x5a5a5a5a);
        }
        retained = roots; // Live set luôn được giữ tới khi process kết thúc.

        long checksum = roots[0].id + roots[live - 1].score;
        for (int r = 0; r < warmup; r++) {
            checksum ^= allocateBatch(r, batchCount);
        }
        lastBatch = null;
        double heapAfterWarmup = usedHeapMiB();
        long prepareNanos = System.nanoTime() - prepareStart;

        long[] roundNanos = new long[measured];
        // JVM uptime giúp lọc GC log (được gắn decorator uptime)
        // về đúng cửa sổ đo, không lấy cả warmup vào số liệu chính.
        long windowStartUptimeMs =
                ManagementFactory.getRuntimeMXBean().getUptime();
        long begin = System.nanoTime();
        for (int r = 0; r < measured; r++) {
            long before = System.nanoTime();
            checksum ^= allocateBatch(warmup + r, batchCount);
            roundNanos[r] = System.nanoTime() - before;
        }
        long measurementNanos = System.nanoTime() - begin;
        long windowEndUptimeMs =
                ManagementFactory.getRuntimeMXBean().getUptime();

        double heapAfterMeasure = usedHeapMiB();
        lastBatch = null; // Đối tượng batch cuối có thể được GC sau đây.
        checksumSink = checksum;

        long objects = (long) batchCount * measured;
        double measuredSeconds = measurementNanos / 1_000_000_000.0;
        double requestedObjectsPerSec = objects / measuredSeconds;

        System.out.printf(
                "live=%d batch=%d warmup=%d measured=%d%n",
                live, batchCount, warmup, measured);
        System.out.printf(
                "prep_ms=%.1f measurement_ms=%.1f%n",
                prepareNanos / 1_000_000.0,
                measurementNanos / 1_000_000.0);
        System.out.printf(
                "gc_log_window_uptime_ms_start=%d end=%d%n",
                windowStartUptimeMs, windowEndUptimeMs);
        System.out.printf(
                "requested_object_allocations=%d objects_per_sec=%.0f%n",
                objects, requestedObjectsPerSec);
        System.out.printf(
                "round_ms_p50=%.3f p95=%.3f p99=%.3f%n",
                percentileMs(roundNanos, 0.50),
                percentileMs(roundNanos, 0.95),
                percentileMs(roundNanos, 0.99));
        System.out.printf(
                "heap_used_mib_after_warmup=%.1f after_measure=%.1f%n",
                heapAfterWarmup, heapAfterMeasure);
        System.out.println("checksum=" + checksumSink);
    }
}
```

### 5.1. Điều gì làm ví dụ này có ích?

1. `retained` giữ một array chứa **`live` references tới nhiều đối tượng `Tiny`**, tạo live set cố định để so layout.
2. `allocateBatch` tạo mảng các đối tượng ngắn hạn và gán vào `volatile lastBatch`, giúp các batch được **quan sát từ ngoài phương thức**; không chỉ tạo đối tượng rồi bỏ mà JIT có thể dễ dàng loại bỏ.
3. `checksum` phụ thuộc dữ liệu trong mảng, ngăn toàn bộ công việc đọc fields bị xem là không quan sát được; **in ra checksum** để kiểm tra workload không thay đổi giữa cells.
4. Warmup tách khỏi measurement. **100 round latencies** là **thời gian xử lý batch**, **không phải HTTP request p99** hay SLA.
5. **Không gọi `System.gc()`** và không ép full GC ở thời điểm đo. Gọi GC rõ ràng sẽ làm méo kết quả throughput/timing; việc đo footprint “live after-GC” nên được triển khai trong lượt phân tích riêng.

**Giới hạn:** `objects_per_sec` tính từ số lần code yêu cầu tạo object, không phải một bộ đếm phần cứng hay chuẩn `bytes allocated/sec`. HotSpot JIT có thể tối ưu một số thao tác, GC/JIT có nhiều giai đoạn warmup và **độ dài measured window trên mỗi cell có thể khác nhau**. Dùng JFR/GC logs để đối chiếu; trong nghiên cứu vi mô, sử dụng **JMH** và kiểm tra chất lượng benchmark thay vì coi một lần chạy trên laptop là kết quả khoa học.

**Mức bộ nhớ:** Với 2 triệu `Tiny` và `-Xmx512m`, một HotSpot 64-bit thông thường có chỗ để chạy. Nếu một build/GC thực tế gặp `OutOfMemoryError`, ghi chính xác cell và stderr, kiểm tra JVM/container limit; **không tự tăng riêng `-Xmx` ở cell đó** rồi so tỷ lệ throughput.

### 5.2. Biên dịch không cần preview

```bash
javac --release 24 GcHeaderMatrix24.java
```

**Java source hoàn toàn dùng API chuẩn**. Cờ compact headers nằm ở **JVM startup** và **không có liên quan tới `--enable-preview` của ngôn ngữ Java**. Không cần thư viện ngoài để chạy ví dụ.

## 6. Chạy đủ bốn cấu hình trên **JDK 24**

Tạo directory log trong một folder bài lab đã chọn:

```bash
mkdir -p logs
```

Các lệnh sau là **Bash/Linux/macOS**; trên PowerShell, đặt toàn bộ tham số `java` trên **một dòng**, hoặc dùng ký tự continuation thích hợp của PowerShell. Mỗi lệnh sẽ khởi động **một JVM mới**. Đảm bảo không có bài benchmark khác đang chạy cùng CPU hoặc file log.

### 6.1. G1-OFF — G1 + header truyền thống

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseG1GC -XX:-UseCompactObjectHeaders \
  -Xlog:gc*,safepoint=info:file=logs/g1-off.gc.log:uptime,level,tags \
  GcHeaderMatrix24 2000000 100000 20 100
```

### 6.2. G1-ON — G1 + compact header

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseG1GC -XX:+UseCompactObjectHeaders \
  -Xlog:gc*,safepoint=info:file=logs/g1-on.gc.log:uptime,level,tags \
  GcHeaderMatrix24 2000000 100000 20 100
```

### 6.3. PAR-OFF — Parallel + header truyền thống

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseParallelGC -XX:-UseCompactObjectHeaders \
  -Xlog:gc*,safepoint=info:file=logs/par-off.gc.log:uptime,level,tags \
  GcHeaderMatrix24 2000000 100000 20 100
```

### 6.4. PAR-ON — Parallel + compact header

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseParallelGC -XX:+UseCompactObjectHeaders \
  -Xlog:gc*,safepoint=info:file=logs/par-on.gc.log:uptime,level,tags \
  GcHeaderMatrix24 2000000 100000 20 100
```

**Kỳ vọng về chương trình:** cả bốn cell **hoàn tất thành công**, in ra cùng `live`/`batch`/`rounds` và **cùng checksum**, nhưng `measurement_ms`/`objects_per_sec`/heap snapshot và GC log **có thể khác nhau**. Bài không đưa “kết quả đo thực tế” khi chưa chạy trên máy của người học.

**Không lấy kết quả từ một cell thất bại** do VM không hỗ trợ option, `OutOfMemoryError`, thiếu CPU hoặc build không bao gồm collector. Trước khi đánh giá số liệu, xác minh startup thực sự dùng **G1/Parallel** và compact flag ON/OFF dự kiến.

## 7. Kiểm tra flags thực tế, không tin tên file log

Một file được đặt tên `g1-on.gc.log` **không chứng minh** JVM đã thực sự bật compact headers. Runtime có thể đang dùng JDK khác, bị JVM startup config/`JDK_JAVA_OPTIONS` chèn flags, hoặc từ chối option và exit trước khi chạy code.

### 7.1. Lệnh kiểm tra trạng thái JVM

Ví dụ **G1-ON**, chỉ in các flags:

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseG1GC -XX:+UseCompactObjectHeaders \
  -XX:+PrintFlagsFinal -version
```

Tìm các dòng ghi **`UseG1GC = true`**, **`UseParallelGC = false`**, **`UseCompactObjectHeaders = true`**; với G1-OFF thay `true` cuối bằng `false`. Với Parallel đảo `UseG1GC/UseParallelGC`. Bản in có thêm cột nguồn option như `{command line}`; xác minh đầy đủ cấu hình nếu có sự không chắc chắn. Không cần copy-paste cả output `PrintFlagsFinal` vào tài liệu chia sẻ công khai nếu chứa thông tin môi trường nhạy cảm.

Đối với JVM đang chạy và có process ID thật:

```bash
jcmd PID VM.flags -all
jcmd PID VM.command_line
jcmd PID GC.heap_info
```

`PID` là placeholder. `GC.heap_info` có **impact** tùy JVM/workload: gọi nó trong **lượt chẩn đoán riêng** hoặc ngoài cửa sổ throughput nếu không muốn ảnh hưởng p99. `VM.command_line` có thể ghi JVM arguments chứa thông tin nhạy cảm; cần redact trước khi chia sẻ. Khi chương trình lab kết thúc nhanh, hãy dùng `PrintFlagsFinal` lúc startup thay vì cố attach `jcmd`.

### 7.2. Logs xác nhận collector

Đầu log thường có các thông tin tương tự:

```text
[info][gc] Using G1
...
[info][gc] GC(0) Pause Young ...
```

Hoặc:

```text
[info][gc] Using Parallel
...
[info][gc] GC(0) Pause Young ...
```

**Các dòng trên là dạng minh họa**, không phải byte-for-byte output bắt buộc. Oracle/HotSpot có thể đổi cấu trúc tags, messages và hoạt động trong mỗi collector. Dùng **đúng file log, đúng run ID** và đọc các tags `gc`/`safepoint` để xác định collector, phases và pause durations. Đừng lập script đếm mỗi chuỗi `Pause Young` rồi suy ra toàn bộ CPU time dành cho GC.

## 8. Thu thập **heap, GC pauses, throughput và memory footprint**

### 8.1. Scorecard cần tách ba loại số

| Nhóm | Số cần báo | Nguồn | Lỗi suy diễn thường gặp |
| --- | --- | --- | --- |
| **Workload** | `measurement_ms`, `objects_per_sec`, checksum | Stdout của `GcHeaderMatrix24` | Gọi batch p99 là HTTP request p99 |
| **Heap** | Used/committed sau GC, heap occupancy theo thời gian | `-Xlog:gc*`, JFR, `jcmd GC.heap_info` | Dùng một mẫu `heap_used` bất kỳ làm live-set chuẩn |
| **GC pauses** | Tổng pauses, histogram/p95/p99 pauses, max pause | GC logs/JFR | So “số GC ít hơn” mà quên tổng pause time |
| **GC CPU** | Concurrent vs stop-the-world CPU, CPU load/throttling | JFR, process/container CPU, OS profiler | Lấy collection count làm CPU time |
| **Process RSS** | Peak RSS, steady RSS | OS/process metrics | Coi `-Xmx` là tổng RAM |
| **Container memory** | Peak working set/`memory.current`, OOM events | Container/cgroup metrics | Cộng NMT reserved để “tính RSS” |
| **Reliability** | OOM, exit code, checksum mismatch, compiler/runtime errors | JVM stderr, OS logs | Chỉ giữ kết quả của những run nhanh nhất |

### 8.2. Đọc GC log đúng ý nghĩa

G1 và Parallel có **các phases/heuristics khác nhau**. Có thể quan sát:

- **Frequency**: số collections trong measured window (cần khớp thời gian log).
- **Pause distributions**: p50/p95/p99/max **của GC pauses**, không phải latency ứng dụng.
- **Allocation/evacuation**: young/old regions, survivor/promoted bytes hoặc tương đương theo GC.
- **Heap used after collection**: ước tính live set hơn một mẫu heap-used bất kỳ, nhưng **không hoàn hảo** nếu bộ nhớ còn thế hệ/regions chưa được thu hồi.
- **Full GC/OutOfMemoryError**: sự kiện cần được ghi riêng và thường là **điều kiện thất bại**.

**Lưu ý về thời điểm:** Code lab làm nóng JVM trước khi ghi `measurement_ms`; **GC log bao gồm cả warmup và retained set setup**. Chương trình in `gc_log_window_uptime_ms_start/end` để có thể lọc GC log theo decorator `uptime` **trong cửa sổ measured** (đổi milliseconds sang seconds khi đối chiếu). Đây là mốc xấp xỉ với độ phân giải millisecond, không phải synchronization clock chính xác tới từng nanosecond. **Không** lấy tổng toàn file GC log làm `GC time during measurement` rồi so với thời gian chỉ đo measured rounds.

### 8.3. Heap-used snapshot không phải retained live size

`heap_used_mib_after_warmup` và `heap_used_mib_after_measure` trong code chỉ là **snapshot của heap đang chứa cả live và dead objects chưa GC**. Chênh lệch giữa bốn snapshot có thể phản ánh **khi nào GC vừa chạy**, không phải chỉ **độ lớn của object header**.

Để so footprint vững hơn:

1. Xem **heap after GC** qua các collections tương ứng với thời điểm ổn định.
2. Lấy **JFR allocation events/GCHeapSummary** trong một diagnostic run nếu cần.
3. Với hệ thống cần biết chính xác số lượng object/size, có thể dùng heap histogram hoặc heap dump **ở ngoài timing window**, đánh giá overhead và tác động tới GC.
4. Nếu có thể, so **retained live bytes** qua memory profiler được kiểm chứng, với cùng số lượng/loại objects.

**Không ép `System.gc()`** trong measured loop để “đồng bộ hóa” heap. `System.gc()` là một thay đổi workload/GC behavior và có thể gây pause hoặc không thực thi theo cùng cách giữa collectors.

### 8.4. JFR trong lượt chẩn đoán riêng

Với một service chạy lâu, có thể bật JFR cùng một profile trong **cả hai cấu hình**. Với chương trình lab ngắn, JVM startup option là cách đơn giản:

```bash
# Cần tạo logs trước. Ví dụ chỉ chẩn đoán G1-ON.
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseG1GC -XX:+UseCompactObjectHeaders \
  -XX:StartFlightRecording=filename=logs/g1-on.jfr,settings=profile,dumponexit=true \
  GcHeaderMatrix24 2000000 100000 20 100

jfr summary logs/g1-on.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.CPULoad \
  logs/g1-on.jfr
```

JFR thêm overhead dù thường nhỏ. **Không so run G1-ON bật JFR `profile` với G1-OFF không bật JFR** rồi gọi đó là hiệu ứng compact headers. Dùng JFR đồng nhất ở cả bốn cells, hoặc thực hiện **4 diagnostic runs** riêng sau khi hoàn thành 4 throughput runs.

### 8.5. RSS/container memory và NMT

Compact headers giảm memory của **Java heap objects**, không trực tiếp làm giảm mọi thứ trong process. RSS còn có:

- Metaspace, code cache, compiler threads, GC metadata.
- JVM/native allocations, thread stacks, direct buffers, JNI/FFM.
- Shared libraries, mapped files, container memory accounting và các pages chưa resident.

**Native Memory Tracking (NMT)**, nếu bật ở startup bằng `-XX:NativeMemoryTracking=summary`, cho biết memory do HotSpot theo dõi. Nhưng NMT **không đo toàn bộ native allocations của thư viện bên thứ ba**, và **`reserved` không phải RSS**. Bật NMT ở một lượt phân tích tách biệt; không vì một cấu hình có NMT mà kết luận nó dùng nhiều memory hơn.

Nguồn: [Oracle JDK 24 `jcmd` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html), [`jfr` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html), [Oracle JDK 24 Diagnostic Tools](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html).

## 9. Thứ tự chạy và số lần lặp để tránh kết quả may rủi

### 9.1. Không chỉ chạy 4 lần, mỗi cell một lượt

Một lần đo duy nhất chịu nhiễu từ:

- JIT warmup khác nhau, class loading, GC phase ngay lúc kết thúc.
- CPU turbo/thermal throttling và lịch scheduling.
- OS page cache, filesystem, container startup, node background jobs.
- AOT/CDS state, JVM flags ngầm và các monitoring agents.

Lựa chọn thực hành: chạy **ít nhất 5 lần/cell** để bắt đầu thấy mức dao động; tăng số lượt khi sự khác biệt nhỏ hoặc tail latency có nhiễu cao. Sắp **xen kẽ** các cells, ví dụ:

```text
Run 01: G1-OFF -> G1-ON -> PAR-OFF -> PAR-ON
Run 02: PAR-ON -> PAR-OFF -> G1-ON -> G1-OFF
Run 03: G1-ON -> PAR-OFF -> PAR-ON -> G1-OFF
Run 04: PAR-OFF -> G1-OFF -> PAR-ON -> G1-ON
Run 05: G1-OFF -> PAR-ON -> G1-ON -> PAR-OFF
```

**Đừng chạy đồng thời** nhiều cells trên cùng máy nếu mục tiêu là so GC throughput/cpu: chúng sẽ tranh CPU, RAM và caches. Chạy **tuần tự**, ghi node, timestamp và lý do cho run lỗi. Dừng run nếu có OOM, lỗi logic hoặc container quota không khớp, thay vì im lặng loại số xấu.

### 9.2. Định nghĩa các cửa sổ đo

| Cửa sổ | Nội dung | Có đưa vào throughput chính không? |
| --- | --- | --- |
| **Setup/retention** | Tạo `live` objects | **Không** — theo code lab |
| **Warmup** | 20 rounds churn | **Không** — theo code lab |
| **Measured** | 100 rounds churn | **Có** |
| **Post-measurement analysis** | Inspect logs/JFR/heap | **Không** |

Đây là **quy tắc cụ thể** cho bài lab. Một service có thể cần thêm **startup, steady-state, burst, recovery**. Đừng tùy ý cắt bỏ một đoạn measured window bị GC pause dài; pause đó **là một phần kết quả**.

### 9.3. Ghi manifest để mọi số đều có nguồn gốc

Mẫu:

```yaml
run_id: "g1-on-03"
workload: "GcHeaderMatrix24"
source_commit: "<your code revision>"
source_sha256: "<source digest>"
jdk_vendor_and_build: "<full java --version>"
gc: "G1"
compact_headers: true
xms: "512m"
xmx: "512m"
cds_mode: "off"
cpu_quota: "<recorded>"
memory_limit: "<recorded>"
live_objects: 2000000
batch_objects: 100000
warmup_rounds: 20
measured_rounds: 100
jfr: "off for main throughput run"
gc_log: "logs/g1-on-03.gc.log"
stdout: "logs/g1-on-03.txt"
status: "success"
```

Mẫu là **định dạng tài liệu minh họa**, không phải file worker tạo hoặc thay đổi. Trong bài lab thật, **không tái sử dụng tên log của run 01 ở run 02**. Nếu automation ghi đè, bạn sẽ mất khả năng đối chiếu. Không đưa password, tokens hay private data từ JVM args/JFR vào scorecard công khai.

## 10. Phân tích scorecard với dữ liệu **giả định**

Bảng dưới là **số minh họa để học cách tính**, không phải kết quả chạy OpenJDK trên một máy cụ thể.

| Cell | Requested objects/s (triệu) | Batch p95 (ms) | Peak heap used (MiB) | Total GC pauses trong measured window (ms) |
| --- | ---: | ---: | ---: | ---: |
| **G1-OFF** | 4,80 | 30 | 270 | 310 |
| **G1-ON** | 5,25 | 27 | 235 | 260 |
| **PAR-OFF** | 5,55 | 48 | 286 | 410 |
| **PAR-ON** | 5,40 | 46 | 251 | 375 |

**Ví dụ cách kết luận**, nếu tất cả đã đo lặp và có độ bất định chấp nhận được:

- Trong **G1**, throughput tăng từ 4,80 lên 5,25 triệu objects/s khi bật compact headers: mức thay đổi tương đối **(5,25 − 4,80) / 4,80 ≈ +9,4%**.
- Trong **Parallel**, throughput giảm từ 5,55 xuống 5,40 triệu objects/s: **(5,40 − 5,55) / 5,55 ≈ −2,7%**. Đó là **interaction**: compact headers không giúp đều trên mọi GC.
- Với cùng header OFF, Parallel đạt throughput cao hơn G1 nhưng **batch p95 dài hơn**; nếu công việc thật có deadline/tail SLO, không được chỉ chọn số objects/s lớn nhất.
- **Peak heap used** có thể giảm cùng compact headers, nhưng **đó chưa phải “retained live bytes”**. Phải xem GC logs, heap after-GC và RSS/container metrics trước khi phát biểu tiết kiệm 35 MiB một cách chắc chắn.

**Không lấy số giả định trên làm baseline production**. Không có một kết luận phổ quát rằng G1 luôn đạt pause tốt nhất, Parallel luôn throughput cao nhất hoặc compact headers luôn giảm RSS một tỷ lệ cố định. Bài chỉ cung cấp **cách thu và cách phân tích**.

### 10.1. Thông số nào “tốt hơn” tùy SLO?

| Mục tiêu vận hành | Metric ưu tiên | Điều kiện cần kiểm tra thêm |
| --- | --- | --- |
| Giảm chi phí heap ở cluster object-dense | **Retained live-set size**, peak heap, RSS/headroom | CPU, p99, OOM, deployment density |
| Tăng throughput batch jobs | **Jobs/s hoặc records/s đúng kết quả** | Không timeout, không sai output, GC pauses chấp nhận được |
| Cải thiện API latency | **Request p95/p99**, error rate | Batch p95 trong lab **không phải** request p99 |
| Dịch vụ dùng virtual threads | Request concurrency, p99, blocking | Header layout không tự loại bỏ bottleneck synchronization/IO |
| Giảm peak container memory | **Peak working set/OOM headroom** | `-Xmx`, native memory, JIT/GC CPU và cgroup limits |

**Một hệ thống có nhiều đối tượng nhỏ chưa chắc cần đổi GC**. Bật compact headers riêng và giữ GC hiện tại có thể đủ, hoặc ngược lại. Ma trận 2×2 giúp phân biệt lợi ích/chi phí của **từng trục**, nhưng quyết định sau cùng phải dựa vào **SLO của ứng dụng thật**.

## 11. Những khác biệt theo phiên bản JDK **không được làm lẫn**

| Phiên bản | Compact headers | Cờ ON để thử | Default | Ghi chú |
| --- | --- | --- | --- | --- |
| **JDK 24** | **Experimental — JEP 450** | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` | **OFF** | Dùng `-Xshare:off` trong lab để kiểm soát CDS; kiểm tra build/platform |
| **JDK 25** | **Product — JEP 519** | `-XX:+UseCompactObjectHeaders` | **OFF** | Không cần unlock experimental; có CDS archives tương ứng |
| **JDK 26** | **Product** | `-XX:+UseCompactObjectHeaders` | **OFF** | Cần xác nhận flags trên vendor build đích |
| **JDK 27** | **Default — JEP 534** | **Không cần cờ** | **ON** | Có thể tạm disable bằng `-XX:-UseCompactObjectHeaders` khi điều tra hồi quy; flag opt-out dự kiến bị loại bỏ |

**Vì sao bài thực hành không viết `-XX:+UseCompactObjectHeaders` làm một câu lệnh chuẩn cho mọi JDK?** Vì **JDK 24 cần unlock**, còn **JDK 27 đã bật mặc định**. Chép nguyên flags của Java 24 sang Java 27 vừa thừa, vừa có thể che hành vi default thay đổi. Khi nâng từ JDK 24/25 lên 27, compact headers là **một biến tự động đổi trạng thái nếu bạn dựa vào defaults**; cần đo riêng với `-XX:-UseCompactObjectHeaders` trong giai đoạn điều tra nếu runtime cho phép.

**Một biến khác từ JDK 27:** G1 trở thành collector mặc định trong **mọi môi trường** theo JEP 523. Do đó, khi so sánh hai JDK khác nhau, **luôn đặt GC flags tường minh**; đừng xem `java -jar app.jar` trên hai release là cùng một collector/chính sách mặc định.

**Không dùng `-XX:-UseCompressedClassPointers` như một “cách tạo object header kiểu cũ” trên JDK 27.** Release notes JDK 27 cho biết `UseCompressedClassPointers` đã trở thành **obsolete**. Để điều tra hiện trạng COH trên 27, dùng **`-XX:-UseCompactObjectHeaders`** khi cờ này còn được hỗ trợ; không lẫn flag compressed klass pointers với compact-header mode.

Nguồn: [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [Oracle JDK 25 GC Tuning — Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html), [Oracle JDK 27 GC Tuning — Compact Object Headers](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html).

### 11.1. Giới hạn hệ thống và compatibility

Compact headers được thiết kế cho HotSpot 64-bit, với giới hạn về **số lượng classes được load**; Oracle JDK 25/27 GC Tuning Guide nêu ngưỡng **4 triệu class khác nhau** khi tính năng bật. Hầu hết ứng dụng không đến gần con số này, nhưng các hệ thống dynamic class generation/proxies có thể cần inventory.

Tính năng thay đổi **internal object layout**, không phải Java object serialization protocol hay `equals/hashCode` contract. Nhưng code native, agent, JVMTI, serviceability tool hoặc thư viện dùng private HotSpot internals để **đoán địa chỉ/offset của object header** cần được kiểm thử riêng. Không dùng các “mẹo tính object size từ `sun.misc.Unsafe`” như bằng chứng thay thế cho khả năng tương thích và hiệu năng thực tế.

## 12. Mở rộng bài tập theo **đặc điểm workload**, không chỉ đổi cờ

### 12.1. Object-dense vs array-dense

Với nhiều đối tượng `Tiny`, 8-byte alignment có thể làm compact headers tiết kiệm rõ. Nhưng một workload gồm vài **`byte[]` kích thước lớn** hoặc off-heap buffers có phần **header rất nhỏ so với dữ liệu**.

Hãy tạo hai profile **riêng**:

| Profile | Retained state | Giả thuyết |
| --- | --- | --- |
| **Object-dense** | Nhiều `Tiny`, `Map.Entry`, AST nodes, domain model objects | COH có thể giảm live set/GC pressure đáng kể |
| **Array-dense** | Ít `byte[]`/`int[]` lớn, payload bulk | Giảm header có thể nhỏ so với tổng heap; throughput chịu ảnh hưởng memory bandwidth |

**Không thay object profile ở chỉ một cell của 2×2**. Nếu muốn so workload khác, phải chạy **một ma trận 2×2 thứ hai**, dùng nguyên profile đó cho cả bốn cells.

### 12.2. Giữ cùng live set hay cùng heap occupancy?

Hai kiểu thí nghiệm phục vụ câu hỏi khác:

- **Same-object-count, same-heap-capacity:** giữ số đối tượng giống nhau; bật COH có thể giảm heap occupancy. **Đây là thiết kế lab cốt lõi**, dùng để xem tiết kiệm footprint và ảnh hưởng GC.
- **Same-heap-occupancy (điều chỉnh số đối tượng):** buộc hai modes dùng lượng heap gần bằng nhau, đồng nghĩa **workload xử lý khác số objects**, nên không còn là phép so trực tiếp “cùng công việc”. Nó có thể hữu ích cho **capacity planning** nhưng phải ghi là một nghiên cứu khác.

Không gọi một throughput gain do giảm số đối tượng cần xử lý là cải thiện của compact headers. **Cùng số objects, cùng nghiệp vụ, cùng input** mới là phép so công bằng cho trục này.

### 12.3. Dùng service thật ở bước sau

Chương trình `GcHeaderMatrix24` chủ yếu kiểm soát **Java allocations**. Production còn có:

- JSON serialization, SQL queries, socket buffers và TLS.
- Allocation burst khi có request spikes, cache evictions và retained graphs.
- Giao dịch có deadline, p99 latency, error/timeout budget.
- Memory leaks, thread stacks, direct memory và container resource limits.

Vì vậy, sau lab hãy đo A/B trên **một service có workload/traffic representative**, với cùng request mix, dataset, CPU quota, heap, và trạng thái cache. Lấy **request p50/p95/p99**, successful throughput, errors và RSS. Không dùng p95 thời gian tạo batch của lab làm “p95 ứng dụng” trong báo cáo SRE.

## 13. Benchmark và tác động đo: cách tránh **tự đánh lừa mình**

### 13.1. JIT, escape analysis và allocation elimination

HotSpot có thể **scalar-replace** hoặc **eliminate** những object không escape khỏi phạm vi. Một microbenchmark như:

```java
// KHÔNG phải benchmark đáng tin cậy:
for (int i = 0; i < 10_000_000; i++) {
    new Tiny(i, i + 1); // Nếu kết quả không dùng, JIT có thể loại bỏ.
}
```

có thể đo chủ yếu vòng lặp và **không** còn đo allocations như tưởng tượng. Bài lab giữ một mảng strong refs trong `volatile` và đọc fields để giảm rủi ro này. Tuy nhiên, để đưa ra tuyên bố vi mô, hãy dùng **JMH**, xem assembly/GC allocation telemetry khi cần và thiết kế benchmark chống dead-code elimination phù hợp.

### 13.2. Heap size và GC ergonomics

Nếu `-Xms == -Xmx`, JVM có ít chỗ tự thay đổi kích thước heap; điều này đơn giản hóa phép so nhưng **không nhất thiết phản ánh deployment thật**. Sau bài lab có thể thử lại với heap production, `MaxRAMPercentage` hoặc container limits, **nhưng đó là một thí nghiệm riêng**.

Compact headers có thể giảm live set, giúp GC khác đi ngay cả khi maximum heap giữ nguyên. Đó là **kết quả mong muốn**, không phải biến cần “sửa cho hai heaps used giống nhau”. Ngược lại, **không** đặt hai heap sizes khác nhau rồi so trực tiếp throughput mà không báo rõ mục tiêu capacity planning.

### 13.3. GC pause khác request latency

Một GC pause 40 ms có thể chồng lên nhiều requests, cộng thêm queue, locks, network hoặc DB. G1 GC và Parallel GC có số lượng/loại pauses khác; so sánh **phân phối pauses** và **request latency** chứ không chỉ so tổng số collections.

Trên concurrent collectors, số dừng ứng dụng và CPU concurrent còn khác nhau. Nếu mở rộng ma trận sang ZGC/Shenandoah, phải phân tích riêng pause metrics, concurrent GC CPU và heap headroom theo semantics của collector đó.

### 13.4. NMT, JFR và heap dumps

Đo lường cũng tiêu tốn tài nguyên:

- `-Xlog:gc*` thường phù hợp cho baseline nếu dùng giống nhau ở mọi cell, nhưng vẫn tạo IO/log overhead.
- JFR `profile` và NMT `summary/detail` có chi phí khác nhau. Bật cùng một mức instrumentation ở cả A/B hoặc dùng diagnostic runs riêng.
- `jcmd GC.class_histogram`/`GC.heap_dump` có thể làm JVM dừng hoặc thu thập dữ liệu tốn IO; **không dùng trong cửa sổ throughput chính**.
- Logs/JFR/heap dump có thể chứa thông tin nhạy cảm; bảo vệ và dùng retention policy phù hợp.

## 14. Chẩn đoán khi kết quả trái kỳ vọng

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| JVM 24 báo `Unrecognized VM option UseCompactObjectHeaders` | JDK cũ/sai vendor build hoặc thiếu support | `java --version`, kiểm tra JEP 450 và binary HotSpot thực tế |
| JDK 24 báo cần `UnlockExperimentalVMOptions` | Chưa unlock hoặc đặt flag **sau** experimental option | Đặt `-XX:+UnlockExperimentalVMOptions` **trước** `-XX:+UseCompactObjectHeaders` |
| G1-OFF chạy nhưng G1-ON fail | COH unsupported với configuration cụ thể, flags xung đột hoặc VM lỗi | Ghi stderr/exit; đừng thay config âm thầm |
| Parallel chạy nhanh hơn nhưng batch p99 xấu | GC throughput vs pause trade-off | So GC pause distribution, batch latencies và request p99 thật |
| Bật COH nhưng `heap_used` không giảm trong một snapshot | GC timing khác nhau hoặc padding/layout khác kỳ vọng | Xem heap after-GC, retained object count, JFR/allocation data |
| RSS không giảm tương ứng với heap-used | Native memory, committed heap, GC metadata, mapped pages | Đo RSS/container footprint + NMT có giới hạn |
| Startup COH trên JDK 24 chậm bất thường | COH-specific CDS archive không có trong distribution | So cùng `-Xshare:off` cho GC lab, CDS production ở bài đo riêng |
| `-Xmx` bằng nhau nhưng cell OOM | Live set + GC headroom/fragmentation/allocation khác | Giữ failure, xem GC logs/OOM và điều kiện quota; không loại số |
| Chỉ một lượt nhanh hơn 30% | JIT warmup, CPU throttling, noisy neighbor, cache | Lặp xen kẽ, xem median/variability và CPU metrics |
| Throughput tăng nhưng checksum đổi | Workload hoặc tính đúng đắn bị thay đổi | Dừng so sánh, sửa test; cùng output là điều kiện bắt buộc |
| Không thấy GC trong measured window | Heap/workload chưa đủ tạo collection hoặc tối ưu allocations | Tăng batches **đồng loạt** ở mọi cell, xác minh JFR/GC logs |
| `jcmd` không attach vào process | Process kết thúc, permission/PID namespace khác | Dùng `PrintFlagsFinal` ở startup, tăng duration ở diagnostic run |
| JDK 25 yêu cầu experimental unlock | Đang chạy nhầm JDK hoặc script ép cờ cũ | JDK 25+ product flag không cần unlock theo JEP 519 |
| JDK 27 không thay đổi khi thêm `+UseCompactObjectHeaders` | Compact headers **đã mặc định bật** | Kiểm tra hiệu lực ON/OFF bằng `-XX:-UseCompactObjectHeaders` khi còn hỗ trợ |
| Cố đặt `UseCompressedClassPointers` trên JDK 27 | Option obsolete, không còn dùng như trước | Không lấy compressed class pointers làm trục đo COH; xem JDK 27 release notes |

## 15. Bài tập thực hành có kiểm chứng

### Nhiệm vụ A — Thiết lập và xác minh

1. Trên **JDK 24 HotSpot 64-bit**, biên dịch `GcHeaderMatrix24.java`.
2. Chuẩn bị một working directory riêng với `logs/`.
3. Chạy **G1-OFF** và **G1-ON** cùng `live/batch/warmup/measured`, ghi stdout/stderr và logs.
4. Kiểm tra exit code, checksum và **`PrintFlagsFinal`** cho từng cell.
5. Lặp tương tự với **PAR-OFF**, **PAR-ON**. Nếu build không hỗ trợ một cell, ghi **N/A + nguyên nhân**, không tự bịa số liệu.

**Điều kiện PASS:** bốn cell đủ khả năng chạy đều **đạt checksum giống nhau**, cấu hình JVM trùng metadata và có kết quả throughput/GC logs gắn run ID.

### Nhiệm vụ B — Tổng hợp bảng đo

Hãy điền bằng số đo thật:

| Chỉ số | G1-OFF | G1-ON | PAR-OFF | PAR-ON |
| --- | ---: | ---: | ---: | ---: |
| Checksum | | | | |
| Measurement seconds | | | | |
| Requested objects/s | | | | |
| Batch latency p50 (ms) | | | | |
| Batch latency p95 (ms) | | | | |
| Batch latency p99 (ms) | | | | |
| GC pause time trong measured window (ms) | | | | |
| Max GC pause (ms) | | | | |
| Heap used after-GC (MiB) | | | | |
| Peak process RSS/container working set (MiB) | | | | |
| JVM vendor/build và flags | | | | |

**Lưu ý:** `heap_used_mib_after_measure` trong stdout **không phải** heap used **after-GC**; hai cột này không được tráo nhãn. Nếu không có công cụ đo heap after-GC, để `N/A` rồi giải thích lý do.

### Nhiệm vụ C — Trả lời các câu hỏi suy luận

1. Với **G1 cố định**, compact headers thay đổi **throughput, heap after-GC và pauses** như thế nào?
2. Với **Parallel cố định**, thay đổi tương tự có cùng dấu/mức độ không?
3. Khi **header OFF**, G1 và Parallel đánh đổi throughput và pauses ra sao?
4. Tại sao hai cấu hình có **cùng `-Xmx`** vẫn khác `heap used` hoặc RSS?
5. Có hiện tượng tương tác giữa GC và compact headers không? Dùng **difference-of-differences** và các lần lặp để minh họa.
6. Nếu object-dense workload được thay bằng array-dense workload, bạn **dự đoán** lợi ích compact headers thay đổi ra sao? Thiết kế ma trận thứ hai để kiểm tra, không khẳng định trước.
7. Nếu chuyển **từ JDK 24 sang JDK 27**, tại sao không thể so defaults một cách công bằng khi **cả GC và COH defaults** đã thay đổi?
8. Một service API có p99 SLO 80 ms có nên bật compact headers chỉ vì bài lab batch throughput tăng 10%? Còn cần đo gì?

### Nhiệm vụ D — Đề xuất phát hành có điều kiện

Chọn **một cấu hình candidate** dựa trên số liệu đã đo, nêu:

- SLO ưu tiên: latency/throughput/memory/headroom và giới hạn.
- Thay đổi chính xác: `GC flag`, compact headers ON/OFF, JDK build.
- Bằng chứng: median/dispersion của các repeated runs, GC logs, correctness checks và RSS.
- Kế hoạch canary ở workload thật, mức tăng error/p99/OOM nào khiến rollback.
- Cách đưa CDS/AOT về cấu hình thực tế sau GC lab mà **không vô ý đổi nhiều trục cùng lúc**.

## 16. Từ bài lab tới rollout production và JDK mới

### 16.1. Quy trình migration/rollout gợi ý

```text
W1. Inventory JDK & collector flags, object-dense profile, SLO
W2. 2x2 lab on one JDK24 build + verified workload/checksum
W3. Repeat runs + GC pause, heap, CPU/RSS analysis
W4. Select candidate(s); check service-level p99/error/capacity
W5. Trial on supported target JDK (25/27 as appropriate), verify defaults
W6. Canary with matched traffic & container limits, monitor rollback gates
W7. Document which improvements came from GC, COH, AOT/CDS, or other changes
```

**Bài lab không làm thay bước canary.** COH có thể đổi retained heap size, class metadata handling và độ tương thích với công cụ native/serviceability; GC thay pause distribution. Hệ thống production cần đo cả **request correctness, time-to-ready, throughput, p50/p95/p99 latency, peak RSS/container memory và OOM events**, không chỉ objects/s của ví dụ.

### 16.2. Tại sao không ghim Java 24 chỉ để dùng COH?

Tính năng **không biến mất sau Java 24**; ngược lại đã đi từ **experimental → product → mặc định bật ở JDK 27**. Việc học cờ experimental Java 24 nhằm hiểu **lịch sử/điều kiện thử nghiệm**, không khuyến nghị chạy lâu dài trên một bản JDK đã qua chu kỳ cập nhật ngắn nếu có bản đang được vendor bảo trì phù hợp hơn.

Ở **JDK 27**, nếu có hồi quy liên quan compact headers, có thể dùng `-XX:-UseCompactObjectHeaders` **như cơ chế chẩn đoán/tạm thời** khi còn được hỗ trợ; đừng xây kiến trúc dựa vào khả năng tắt feature mãi mãi. Phải kiểm chứng release notes mới, vendor support và các JVM flags thực tế.

## 17. Checklist cuối cùng

1. **Đúng bài toán:** so hai yếu tố GC và COH, không coi chúng là cùng một tuning option.
2. **Đúng JDK 24:** experimental `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`, không cần Java language preview.
3. **Bốn cell xác nhận được:** G1-OFF, G1-ON, PAR-OFF, PAR-ON; cùng exact JVM build/CPU/heap.
4. **Cố định source và input:** cùng `Tiny` implementation, live/batch/rounds/checksum.
5. **Cố định môi trường:** `-Xms/-Xmx`, CPU quota, memory limit, CDS mode, GC-log options.
6. **Preflight flags:** đọc `PrintFlagsFinal`, không chỉ xem tên file log.
7. **Warmup tách riêng:** không gộp setup và JIT warmup vào measured throughput.
8. **Lặp xen kẽ:** tối thiểu vài lượt/cell, báo median và mức phân tán, không cherry-pick.
9. **Đo nhiều metric:** requested objects/s, batch p95/p99, GC pauses, heap after-GC, CPU, RSS/OOM.
10. **Không tráo metrics:** heap-used snapshot ≠ retained live-set; `-Xmx` ≠ container memory; batch p99 ≠ request p99.
11. **Không che lỗi:** checksum mismatch/OOM/unsupported flags là failure, phải báo.
12. **Tách CDS/AOT:** Java 24 COH-specific CDS archive khác; GC lab dùng `-Xshare:off` nhất quán.
13. **Tách các bước tuning:** collector choice, compact headers, AOT/CDS, heap sizing và JVM major version là những trục khác nhau.
14. **Nhớ JDK hiện hành:** JDK 25–26 opt-in product, JDK 27 compact headers và G1 đều default; không suy Java 24 flags là mãi mãi.
15. **Rà soát native agents/JVMTI và class-loading edge cases:** internal layout khác, tài liệu Oracle nêu giới hạn 4 triệu classes.
16. **Canary và rollback theo SLO thật:** khi triển khai service, số liệu ứng dụng và tính đúng đắn quyết định, không phải chỉ kết quả synthetic bench.

## 18. Tài liệu chính thức, vẫn còn áp dụng

1. [OpenJDK — JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): thiết kế compact headers **JDK 24**, metadata từ 96/128 bit xuống 64 bit trên 64-bit HotSpot.
2. [Oracle JDK 24 Release Notes — JDK-8305895](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): cờ `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`.
3. [Oracle JDK 24 Release Notes — JDK-8341553](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): **CDS archives riêng cho COH chưa được đóng gói sẵn** trong Oracle JDK 24.
4. [OpenJDK — JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) và [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): feature **product/opt-in** Java 25.
5. [OpenJDK — JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) và [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): feature **mặc định bật từ JDK 27**, opt-out flag tạm thời.
6. [OpenJDK — JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523): G1 default trong mọi môi trường từ JDK 27.
7. [Oracle JDK 24 — Available Collectors](https://docs.oracle.com/en/java/javase/24/gctuning/available-collectors.html), [G1 GC](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-g1-garbage-collector1.html), [Parallel Collector](https://docs.oracle.com/en/java/javase/24/gctuning/parallel-collector1.html): các collector và định hướng throughput/pause.
8. [Oracle JDK 24 — G1 Tuning](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-garbage-collector-tuning.html): hiểu GC ergonomics, heap headroom và soft pause targets; tránh over-tuning.
9. [Oracle JDK 24 — `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `-Xms`/`-Xmx`, `-Xshare`, `-Xlog`, `-XX:+PrintFlagsFinal`, `-XX:+UnlockExperimentalVMOptions`.
10. [Oracle JDK 24 — `jcmd` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html), [`jfr` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html): inspect flags/heap, đo GC/JFR và hiểu impact của diagnostic commands.
11. [Oracle Java 25 — GC Tuning: Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html), [Oracle Java 27 — GC Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html): object-layout benefit và giới hạn số class được load.
12. [Oracle JDK 24 — ZGC](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) và [JEP 490](https://openjdk.org/jeps/490): ZGC từ Java 24 chỉ còn generational; là collector mở rộng có mô hình đo khác ma trận G1/Parallel.

**Kết luận:** Cách so sánh có giá trị không phải “bật `-XX:+UseCompactObjectHeaders` thấy RAM giảm nên đổi luôn GC”, mà là chạy **bốn cell 2×2 với cùng workload và JDK**, chứng minh kết quả đầu ra **đúng và giống nhau**, đo **throughput + GC pauses + retained heap + RSS** qua nhiều lượt, rồi kiểm thử **SLO của hệ thống thật**. Chính phép đo có kiểm soát mới tách được giá trị của **compact object headers**, chiến lược **GC** và tương tác giữa chúng.
