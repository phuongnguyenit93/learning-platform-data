# Ngăn dùng chung trạng thái có thể thay đổi giữa các lần xử lý

> **Chương:** Trạng thái xử lý  
> **Module:** DATA_PROCESSING — Thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, đồng thời xử lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một chương trình tính doanh thu theo khu vực chạy lần thứ nhất với 100 giao dịch và trả kết quả đúng. Khi chạy lại với 10 giao dịch mới, nó trả về doanh thu của **cả 110 giao dịch**. Vấn đề có thể không nằm ở công thức tính tiền hay `groupingBy` mà ở một biến `static Map` đã được dùng lại giữa hai lần xử lý. Lỗi này còn nguy hiểm hơn khi hai job chạy đồng thời: mỗi job có thể thấy những cập nhật của job còn lại, thậm chí gây lỗi cạnh tranh dữ liệu.

Trong DATA_PROCESSING, **trạng thái có thể thay đổi** (*mutable state*) không phải lúc nào cũng sai. Bộ đếm, bảng hash tạm, accumulator, trạng thái theo khóa và cửa sổ là những công cụ quan trọng. Rủi ro xuất hiện khi trạng thái đó **được chia sẻ ngoài phạm vi sở hữu của một lần xử lý**, bị cập nhật bởi nhiều luồng không có hợp đồng đồng bộ, hoặc tồn tại lâu hơn thời gian nghiệp vụ cho phép.

**Nguyên tắc cốt lõi:** mỗi lần xử lý phải có ranh giới sở hữu trạng thái rõ ràng. Cho phép thay đổi trạng thái **ở bên trong ranh giới được kiểm soát**, nhưng không làm rò rỉ object khả biến ra bên ngoài và không dùng một accumulator chung cho nhiều lần chạy nếu mục tiêu là các kết quả độc lập.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt trạng thái tạm của một phần tử, một lần chạy, một khóa, một cửa sổ và trạng thái tồn tại lâu dài của ứng dụng.
2. Nhận diện lỗi chia sẻ trạng thái từ `static` field, singleton, cache, accumulator dùng chung, `ThreadLocal` và các closure có biến thay đổi.
3. Thiết kế stage Java nhận đầu vào rõ ràng, sở hữu accumulator cục bộ và trả snapshot bất biến.
4. Sử dụng `Stream.map`, `filter`, `collect`, `groupingBy` và custom `Collector` không lạm dụng side effect hay một mutable identity chung.
5. Phân biệt **an toàn luồng** (*thread safety*) với **cách ly giữa các lần chạy** (*run isolation*) và **tính xác định khi replay** (*determinism*).
6. Áp dụng nguyên tắc sở hữu khi thiết kế batch, keyed state, cửa sổ event time, TTL, checkpoint, retry và phân tán.
7. Kiểm chứng rằng chạy độc lập, chạy đồng thời, replay hoặc xử lý nhiều partition không làm lẫn số đếm và tổng tiền giữa các job.

## 2. “Trạng thái” có nhiều vòng đời khác nhau

Trạng thái là bất kỳ thông tin nào được giữ để ảnh hưởng tới thao tác tiếp theo: tổng tiền đang cộng, ID sự kiện đã thấy, bảng tham chiếu, bảng gom nhóm, watermark, kết quả cache hoặc con trỏ đến phiên bản gần nhất.

| Phạm vi sở hữu | Ví dụ | Thời gian sống mong muốn | Nguy cơ nếu dùng sai |
| --- | --- | --- | --- |
| **Một phần tử** | Biến trung gian khi parse amount, normalize region | Trong một lần biến đổi bản ghi | Dùng lại object mutable khiến trường của bản ghi sau ghi đè bản trước |
| **Một lần chạy / batch** | `Map<Region, SummaryAcc>` cho một job | Từ khi run bắt đầu tới khi trả kết quả | Job sau kế thừa số liệu cũ; concurrent run làm nhiễm nhau |
| **Một khóa** (*keyed state*) | `seenEventIds` cho một customer/order | Theo quy tắc retention và checkpoint của key | Các khóa khác nhau dùng chung state; dedup nhầm thực thể |
| **Một cửa sổ thời gian** | Accumulator doanh thu của `(region, windowStart)` | Đến khi cửa sổ đóng và hết thời gian nhận muộn | Cửa sổ này lấy số liệu cửa sổ khác; double count khi late event |
| **Một phiên xử lý có trạng thái** | Session/cart của một người dùng | Theo định danh session và TTL nghiệp vụ | Trộn thông tin của hai session hoặc tenant |
| **Toàn ứng dụng** | Bảng quy tắc bất biến, cấu hình đã version hóa | Theo vòng đời cấu hình/snapshot | Thay đổi giữa các luồng khiến cùng input cho kết quả khác |
| **Lưu bền vững** | Changelog, checkpoint, DB trạng thái, watermark tiến độ | Qua restart theo hợp đồng hệ thống | Recovery không nhất quán với dữ liệu đã công bố |

**Không phải trạng thái toàn ứng dụng nào cũng cần cấm.** Một `static final Map` được tạo bằng `Map.of`, chứa giá trị bất biến và không thay đổi trong phiên bản cấu hình có thể dùng chung an toàn. Điều phải tránh là **để một phép xử lý sửa trạng thái có thể ảnh hưởng đến phép xử lý khác mà hợp đồng không cho phép**.

Ví dụ, cùng một đối tượng `BigDecimal` có thể được tham chiếu từ nhiều bản ghi vì `BigDecimal` là bất biến; còn cùng một `ArrayList` hoặc `HashMap` có thể bị sửa từ nhiều nơi nên phải kiểm soát sở hữu hoặc sao chép.

## 3. Nhận diện các kiểu lỗi phổ biến

### 3.1. Biến `static` chứa bộ cộng dồn

```java
// Mẫu sai: mọi lần gọi đều dùng cùng một bảng mutable.
static final Map<String, BigDecimal> TOTAL_BY_REGION =
    new HashMap<>();

static void processSale(Sale sale) {
    TOTAL_BY_REGION.merge(
        sale.region(), sale.amount(), BigDecimal::add
    );
}
```

Từ khóa `final` chỉ ngăn gán lại biến `TOTAL_BY_REGION` sang một map khác; nó **không ngăn sửa nội dung map**. Sau run 1, dữ liệu vẫn nằm trong map. Run 2 thêm tiếp lên dữ liệu cũ. Với nhiều luồng, `HashMap` còn không cung cấp an toàn cạnh tranh cho việc cập nhật đồng thời.

Một cách “sửa nhanh” là `TOTAL_BY_REGION.clear()` trước mỗi run. Cách đó chỉ che lỗi trong môi trường chạy tuần tự. Nếu run B gọi `clear()` trong lúc run A đang cộng tiền, dữ liệu của A vẫn bị xóa. **Ranh giới sở hữu bị sai** nên thêm `clear` không thể tạo tính độc lập.

### 3.2. Singleton service giữ trạng thái của request cũ

```java
class ReportService {
    private final Map<String, Long> counts = new HashMap<>();

    Map<String, Long> process(List<Sale> sales) {
        for (Sale sale : sales) {
            counts.merge(sale.region(), 1L, Long::sum);
        }
        return counts;
    }
}
```

Nếu `ReportService` được dùng lại trong server hoặc dependency injection container, các request gọi `process` sẽ dùng chung `counts`. Trả trực tiếp `counts` còn cho caller sửa state của service, tạo lỗi sở hữu hai chiều.

**Giải pháp:** chuyển accumulator vào biến cục bộ trong `process` và trả bản sao bất biến. Nếu service thực sự phải giữ state liên request, xem đó là thiết kế stateful có khóa, giao dịch, đồng bộ và retention rõ ràng — không phải một accumulator của request vô tình được đặt vào field.

### 3.3. Closure bắt một collection mutable

```java
// Sai: shared mutation qua lambda, đặc biệt khi dùng parallelStream.
List<String> ids = new ArrayList<>();

events.parallelStream()
    .forEach(event -> ids.add(event.eventId()));
```

`ArrayList` không an toàn khi nhiều luồng thêm đồng thời; hơn nữa, ngay cả khi thay bằng `Collections.synchronizedList`, luồng xử lý vẫn đang gây side effect ngoài pipeline và có thể sinh thứ tự không như mong muốn. Nếu `ids` được đặt ở ngoài phương thức hoặc giữ lại qua các lượt gọi, nó còn gây rò rỉ giữa các lần chạy.

Cách thường phù hợp hơn:

```java
List<String> ids = events.parallelStream()
    .map(Event::eventId)
    .toList();
```

Ở đây Stream quản lý việc thu thập kết quả, không cần biến được nhiều callback cùng sửa. Kết quả `toList()` trong Java 16+ không hỗ trợ thay đổi cấu trúc list.

### 3.4. Cache được ngụy trang thành trạng thái xử lý

Cache bảng tham chiếu có thể được dùng chung giữa các job nếu chỉ đọc và có version rõ. Tuy nhiên, nếu một job làm giàu dữ liệu vừa đọc cache vừa cập nhật cache dựa trên từng sự kiện, job khác có thể thấy phiên bản chưa hoàn chỉnh.

Cần tách **cấu hình/reference đã công bố** khỏi **accumulator theo job**. Bản snapshot tham chiếu được chuẩn bị nguyên vẹn, validate rồi thay bằng một tham chiếu mới theo ranh giới phiên bản; không thay đổi trực tiếp map đang được nhiều worker đọc.

## 4. Thread-safe không đồng nghĩa với cách ly giữa các run

Một `ConcurrentHashMap` hoặc `AtomicLong` có thể bảo vệ khỏi một số race ở mức thao tác đơn lẻ, nhưng không ngăn dữ liệu của hai job hòa vào cùng một biến.

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thread safety** | Khi hai luồng thao tác đồng thời, cấu trúc có còn hợp lệ và phép cập nhật có tuân thủ hợp đồng đồng bộ không? | `ConcurrentHashMap.merge` cập nhật một khóa một cách an toàn |
| **Run isolation** | Hai lần gọi `process(A)` và `process(B)` có độc lập về dữ liệu đầu vào và accumulator không? | Mỗi lần gọi tạo map/collector mới |
| **Determinism** | Cùng input, cùng rule/reference version, bất kể thứ tự task hoàn thành, có ra cùng kết quả không? | Phép cộng `BigDecimal`, key chuẩn, comparator xác định |
| **Idempotency** | Retry cùng tác động có làm tăng kết quả không? | Sự kiện có `eventId` được dedup, sink upsert có khóa |
| **Durability** | Crash/restart có phục hồi state đã cam kết không? | Checkpoint và transaction hoặc cơ chế nhất quán tương ứng |

**Một chương trình có thể thread-safe nhưng sai về nghiệp vụ.** `AtomicLong total` dùng chung trong 10 request vẫn tính tổng của cả 10 request, dù phép tăng được thực hiện đúng và không mất cập nhật.

Tương tự, bọc toàn bộ `process` trong `synchronized` ngăn hai luồng chạy đồng thời trên một object nhưng **không tự xóa số liệu run trước**. Đồng bộ giải quyết tranh chấp truy cập, còn việc chọn ai sở hữu state và khi nào kết thúc vòng đời state là vấn đề thiết kế.

## 5. Mô hình sở hữu: dữ liệu vào bất biến, accumulator cục bộ, kết quả snapshot

Một thiết kế dễ kiểm tra có ba vùng:

```mermaid
flowchart TD
    A["Input immutable / snapshot của run A"] --> B["Run A: parse → normalize → filter"]
    B --> C["Accumulator A: private mutable state"]
    C --> D["Result A: immutable snapshot"]
    E["Input immutable / snapshot của run B"] --> F["Run B: parse → normalize → filter"]
    F --> G["Accumulator B: private mutable state"]
    G --> H["Result B: immutable snapshot"]
    R["Reference snapshot chỉ đọc + version"] --> B
    R --> F
    D --> I["Consumers / sink"]
    H --> I
```

Từ sơ đồ:

1. Input `List` phải có một ranh giới sở hữu hợp lệ. Nếu caller có thể thay đổi list trong khi run đang chạy, `List.copyOf(input)` tạo snapshot cấu trúc nhưng **không sao chép sâu** các phần tử.
2. Mỗi lần gọi `run(...)` phải nhận một **accumulator mới**. Không mượn accumulator của lần chạy trước và không giữ một collection mutable có thể bị caller truy cập.
3. Mọi thay đổi chỉ xảy ra trong phạm vi accumulator được sở hữu. Sau khi hoàn tất, chuyển thành kiểu dữ liệu bất biến rồi mới trả về.
4. Kết quả nên gồm `ruleVersion`, `referenceVersion`, window và các số đếm/metric cần thiết để replay, nhưng không expose map nội bộ cho caller sửa.
5. Dùng chung **snapshot reference bất biến** là hợp lệ; dùng chung **map trạng thái đang cộng tiền** giữa các run độc lập là sai.

### Pure function và mutable state cục bộ

Một stage như `canonicalizeRegion(String)` lý tưởng là hàm thuần: cùng giá trị đầu vào và cùng phiên bản quy tắc luôn trả một giá trị đầu ra, không sửa biến bên ngoài.

Ngược lại, bước `aggregate` có thể cần `HashMap` và bộ cộng dồn mutable để đạt hiệu năng. Điều đó chấp nhận được nếu state được tạo **trong lời gọi**, không bị chia sẻ giữa các lời gọi, và không lộ ra sau khi hoàn tất. **Không nhất thiết bất biến mọi object trong mọi nano giây**; ranh giới sở hữu và xuất snapshot là điều quyết định.

## 6. Java 17: mỗi lần chạy sở hữu accumulator riêng

Ví dụ sau xử lý sự kiện bán hàng theo khu vực và cửa sổ 5 phút. Hai batch có thể chạy liên tiếp hoặc đồng thời mà không trộn số lượng/doanh thu.

Giả định:

- `Event` đã được parse/normalize và kiểm tra đầu vào; timestamp là `Instant`, amount dùng `BigDecimal` không âm và cùng đơn vị tiền.
- `eventId` là duy nhất trong phạm vi một batch đã được chuẩn hóa; nếu có retry/revision phải dedup ở stage phù hợp trước khi cộng.
- Mỗi lần `run` tạo `SummaryAcc` của chính nó và trả `Report` chứa các `Summary` bất biến.
- Cửa sổ 5 phút là khoảng nửa kín theo **event time UTC**; không tự lấy thời gian xử lý để thay event time.
- Ví dụ dùng `Math.addExact` để phát hiện tràn số đếm `long` thay vì âm thầm quấn số.
- Mục tiêu code là làm rõ **cách ly state**, không đại diện engine streaming hay cơ chế checkpoint/sink exactly-once.

Lưu đoạn dưới đây thành `IsolatedProcessingStateDemo.java` và chạy bằng Java 17+:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class IsolatedProcessingStateDemo {
    record Event(
        String eventId,
        String region,
        Instant eventTime,
        BigDecimal amount
    ) {
        Event {
            eventId = Objects.requireNonNull(
                eventId, "eventId").strip();
            region = Objects.requireNonNull(
                region, "region").strip().toUpperCase(Locale.ROOT);
            Objects.requireNonNull(eventTime, "eventTime");
            Objects.requireNonNull(amount, "amount");

            if (eventId.isBlank()
                    || !Set.of("HCM", "HN").contains(region)
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record WindowKey(String region, Instant start) {
        WindowKey {
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(start, "start");
        }
    }

    // Object kết quả chỉ chứa giá trị bất biến.
    record Summary(long count, BigDecimal amountTotal) {
        Summary {
            Objects.requireNonNull(amountTotal, "amountTotal");
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }
    }

    record Report(
        Map<WindowKey, Summary> byWindow,
        int acceptedEventCount
    ) {
        Report {
            // Copy map để không expose mutable map của collector.
            byWindow = Map.copyOf(
                Objects.requireNonNull(byWindow, "byWindow"));
            if (acceptedEventCount < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }
    }

    // Chỉ được sử dụng bên trong Collectors; không giữ ở static field.
    static final class SummaryAcc {
        private long count;
        private BigDecimal amountTotal = BigDecimal.ZERO;

        void add(Event event) {
            count = Math.addExact(count, 1L);
            amountTotal = amountTotal.add(event.amount());
        }

        SummaryAcc merge(SummaryAcc other) {
            // Hai accumulator tách biệt do collector cung cấp.
            count = Math.addExact(count, other.count);
            amountTotal = amountTotal.add(other.amountTotal);
            return this;
        }

        Summary snapshot() {
            return new Summary(count, amountTotal);
        }
    }

    static WindowKey keyOf(Event event) {
        long seconds = event.eventTime().getEpochSecond();
        long windowStart =
            Math.floorDiv(seconds, 300L) * 300L;

        return new WindowKey(
            event.region(), Instant.ofEpochSecond(windowStart));
    }

    static Report run(List<Event> input, boolean parallel) {
        // Snapshot cấu trúc đầu vào. Event là record chứa
        // String, Instant, BigDecimal đều bất biến.
        List<Event> events = List.copyOf(
            Objects.requireNonNull(input, "input"));

        Stream<Event> source = parallel
            ? events.parallelStream()
            : events.stream();

        Map<WindowKey, Summary> grouped = source.collect(
            Collectors.groupingBy(
                IsolatedProcessingStateDemo::keyOf,
                Collector.of(
                    SummaryAcc::new,
                    SummaryAcc::add,
                    SummaryAcc::merge,
                    SummaryAcc::snapshot
                )
            )
        );

        return new Report(grouped, events.size());
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void checkSummary(
        Report report, WindowKey key,
        long expectedCount, String expectedAmount
    ) {
        Summary summary = report.byWindow().get(key);
        check(summary != null, "Missing window: " + key);
        check(summary.count() == expectedCount,
            "Wrong count for " + key);
        check(summary.amountTotal().compareTo(
                new BigDecimal(expectedAmount)) == 0,
            "Wrong total for " + key);
    }

    public static void main(String[] args) throws Exception {
        List<Event> firstBatch = List.of(
            new Event("e1", " hcm ",
                Instant.parse("2026-11-29T01:01:00Z"),
                new BigDecimal("100.00")),
            new Event("e2", "HCM",
                Instant.parse("2026-11-29T01:02:00Z"),
                new BigDecimal("50.00")),
            new Event("e3", "HN",
                Instant.parse("2026-11-29T01:03:00Z"),
                new BigDecimal("20.00"))
        );

        List<Event> secondBatch = List.of(
            new Event("e4", "HCM",
                Instant.parse("2026-11-29T01:06:00Z"),
                new BigDecimal("7.00")),
            new Event("e5", "HCM",
                Instant.parse("2026-11-29T01:07:00Z"),
                new BigDecimal("3.00"))
        );

        WindowKey firstHcm = new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:00:00Z"));
        WindowKey firstHn = new WindowKey(
            "HN", Instant.parse("2026-11-29T01:00:00Z"));
        WindowKey secondHcm = new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:05:00Z"));

        // Chạy tuần tự nhiều lần.
        Report a1 = run(firstBatch, false);
        Report b1 = run(secondBatch, false);
        Report a2 = run(firstBatch, false);

        check(a1.equals(a2), "First run leaked mutable state");
        check(a1.acceptedEventCount() == 3, "Wrong run A count");
        check(b1.acceptedEventCount() == 2, "Wrong run B count");
        checkSummary(a1, firstHcm, 2L, "150.00");
        checkSummary(a1, firstHn, 1L, "20.00");
        checkSummary(b1, secondHcm, 2L, "10.00");
        check(!b1.byWindow().containsKey(firstHcm),
            "Run B contains state from run A");

        // Stream có thể gom song song vì supplier tạo
        // SummaryAcc mới; combiner có quy tắc merge đúng.
        Report aParallel = run(firstBatch, true);
        check(a1.equals(aParallel),
            "Sequential/parallel results differ");

        // Hai lần chạy đồng thời vẫn sở hữu collector riêng.
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            List<Callable<Report>> tasks = List.of(
                () -> run(firstBatch, true),
                () -> run(secondBatch, true)
            );
            List<Future<Report>> results = pool.invokeAll(tasks);
            check(results.get(0).get().equals(a1),
                "Concurrent run A was contaminated");
            check(results.get(1).get().equals(b1),
                "Concurrent run B was contaminated");
        } finally {
            pool.shutdown();
        }

        // Snapshot result không thể bị caller sửa.
        try {
            a1.byWindow().clear();
            throw new AssertionError("Report map must be immutable");
        } catch (UnsupportedOperationException expected) {
            // Chính sách snapshot hoạt động.
        }

        System.out.println(
            "Run A HCM: " + a1.byWindow().get(firstHcm));
        System.out.println(
            "Run B HCM: " + b1.byWindow().get(secondHcm));
        System.out.println("Isolation: PASS");
    }
}
```

Kết quả theo ngữ nghĩa:

```text
Run A HCM: Summary[count=2, amountTotal=150.00]
Run B HCM: Summary[count=2, amountTotal=10.00]
Isolation: PASS
```

### Vì sao ví dụ cách ly được các lần chạy?

1. Mỗi lần `run` tạo một `Stream` mới từ input. Không có biến `static` mutable hay field singleton để giữ số liệu sau khi hàm trả về.
2. `Collector.of(SummaryAcc::new, ...)` gọi supplier để cấp **accumulator mới** trong quy trình thu thập. `SummaryAcc` có thể thay đổi nhưng không được trao cho caller hay các run khác.
3. `groupingBy` tạo các nhóm theo `WindowKey` riêng cho mỗi lần collect. `merge` dùng cộng số lượng và tiền; hai phép có tính kết hợp phù hợp với các giả định của ví dụ.
4. `SummaryAcc.snapshot()` chuyển sang `Summary` bất biến. `Report` sao chép map qua `Map.copyOf`; kết quả sau khi xuất không còn tham chiếu đến accumulator có thể sửa.
5. `Event` là record chứa các trường bất biến. Việc `List.copyOf` chỉ sao chép cấu trúc list **là đủ trong ví dụ này**, không phải quy tắc đúng cho mọi kiểu phần tử.
6. Việc dùng `events.parallelStream()` không đòi hỏi shared mutable map. Lưu ý đây là phép gộp **có cấu trúc đúng cho parallel collector**, không có nghĩa mọi phép tính đều sẽ cho cùng thứ tự hiển thị hoặc có cùng hiệu năng khi chạy song song.
7. Hai batch dùng cùng tên vùng HCM nhưng **khác cửa sổ và khác phạm vi run**. Kết quả batch B không được kế thừa bất kỳ accumulator nào của batch A.

**Giới hạn:** không có stage dedup/revision, không đọc nguồn ngoài, không lưu checkpoint và không xử lý crash. Ví dụ kiểm tra tính cách ly ở cấp hàm, không thay thế kiểm chứng exactly-once end-to-end.

## 7. Stream API: những cách tích lũy trạng thái cần tránh

### 7.1. Không mượn một accumulator duy nhất làm identity cho nhiều phép reduce

```java
// Không đúng hợp đồng reduce với mutable identity.
// Parallel stream đặc biệt dễ lộ lỗi vì nhiều nhánh
// có thể cùng dùng chung object identity.
List<String> sharedIdentity = new ArrayList<>();

List<String> result = events.parallelStream()
    .reduce(
        sharedIdentity,
        (acc, event) -> {
            acc.add(event.eventId());
            return acc;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

`reduce(identity, accumulator, combiner)` yêu cầu cách kết hợp thỏa hợp đồng và **identity không được dùng như vùng mutable chung**. Trên parallel stream, cùng identity có thể được các task tham chiếu và sửa; phép gộp có thể nhân số lượng hoặc gây race.

Với mục tiêu tạo list, dùng `map(...).toList()`, hoặc dùng `collect` với supplier tạo collection riêng:

```java
List<String> ids = events.parallelStream()
    .map(Event::id)
    .collect(Collectors.toList());
```

`Collectors.toList()` không bảo đảm kiểu cụ thể hoặc tính bất biến của list kết quả; nếu chỉ cần kết quả không sửa được trong Java 17, dùng `toList()` là lựa chọn đơn giản.

### 7.2. Supplier của collector phải tạo **mới**, không trả một object mượn chung

```java
SummaryAcc oneSharedAcc = new SummaryAcc();

// Sai: mọi lần khởi tạo accumulator đều nhận cùng object.
Collector<Event, SummaryAcc, Summary> badCollector =
    Collector.of(
        () -> oneSharedAcc,
        SummaryAcc::add,
        SummaryAcc::merge,
        SummaryAcc::snapshot
    );

// Đúng: mỗi supplier invocation tạo object mới.
Collector<Event, SummaryAcc, Summary> goodCollector =
    Collector.of(
        SummaryAcc::new,
        SummaryAcc::add,
        SummaryAcc::merge,
        SummaryAcc::snapshot
    );
```

**Collector có thể được tái sử dụng như một định nghĩa thuần** nếu supplier tạo mới và các hàm không đọc/cập nhật mutable external state. Chính *accumulator instance* mới phải có phạm vi riêng. Đừng coi việc khai báo collector bằng `static final` mặc nhiên sai; hãy xem nó có capture object khả biến không.

### 7.3. `forEach` và `peek` không phải cơ chế lưu state đáng tin

`peek` chủ yếu hữu ích khi quan sát/debug. Với pipeline tối ưu hóa, không nên phụ thuộc các side effect từ `peek` để cập nhật dữ liệu cốt lõi; một số intermediate operation có thể không được gọi khi terminal operation không cần tiêu thụ các phần tử theo cách bạn hình dung.

`forEach` trên parallel stream có thể gọi callback theo thứ tự không xác định. `forEachOrdered` phục vụ ràng buộc encounter order cho một ordered stream, nhưng **không tự tạo transaction với cơ sở dữ liệu** và không làm accumulator chung giữa các run trở nên độc lập.

### 7.4. Đừng nhầm `groupingByConcurrent` với “mọi thứ đều an toàn”

`groupingByConcurrent` có thể dùng concurrent map và tối ưu tích lũy khi không cần bảo toàn encounter order. Nhưng không có nghĩa các function bạn cung cấp được phép đọc/ghi vào cùng một biến global không bảo vệ. Đồng thời, nếu downstream cần list đúng thứ tự đầu vào hoặc thao tác không kết hợp được, phải cân nhắc collector khác và quy tắc sắp xếp đầu ra.

## 8. Snapshot bất biến không đồng nghĩa “đóng băng sâu”

Một lỗi khác xảy ra khi trả kết quả có cấu trúc `Map<String, List<MutableRow>>`:

```java
Map<String, List<MutableRow>> groups = ...;
Map<String, List<MutableRow>> readOnly = Map.copyOf(groups);
```

`Map.copyOf` chỉ bảo vệ **cấu trúc map lớp ngoài**. Các list và `MutableRow` bên trong vẫn có thể bị sửa; consumer nhìn thấy kết quả thay đổi sau khi job đã hoàn tất.

Nếu cần snapshot có ý nghĩa, nên:

- Dùng `record`/DTO có field bất biến cho các phần tử kết quả.
- Sao chép từng list bằng `List.copyOf` hoặc cấu trúc bất biến thích hợp, rồi mới copy map ngoài.
- Nếu bản thân phần tử chứa `byte[]`, `Date`, `StringBuilder`, `List` mutable hoặc array, sao chép phòng vệ trong constructor/getter theo hợp đồng.
- Không công bố chính tham chiếu của accumulator cho consumer, kể cả khi field ngoài được khai báo `final`.

Ví dụ với bản ghi bất biến:

```java
record ItemView(String id, BigDecimal amount) {}

Map<String, List<ItemView>> snapshot =
    sourceGroups.entrySet().stream()
        .collect(Collectors.toUnmodifiableMap(
            Map.Entry::getKey,
            entry -> List.copyOf(entry.getValue())
        ));
```

Đoạn này giả định `sourceGroups` chứa các `ItemView` bất biến và không có `null`. `toUnmodifiableMap` từ chối khóa/giá trị null; `List.copyOf` cũng từ chối phần tử null. Đây có thể là chính sách hợp lệ khi dữ liệu đã được validate, nhưng cần nhánh lỗi rõ khi dữ liệu bẩn.

### Hợp đồng ownership giữa các stage

| Ranh giới | Nên truyền | Nên tránh |
| --- | --- | --- |
| Read → Normalize | Raw DTO/snapshot rõ quyền sở hữu | Cho downstream sửa buffer nguồn vẫn đang được producer tái dùng |
| Normalize → Filter | Canonical DTO bất biến | `setRegion` lên object gốc được nhiều stage tham chiếu |
| Filter → Group | Bản ghi bất biến có khóa ổn định | Khóa HashMap có thể bị sửa sau khi đưa vào map |
| Group → Aggregate | Collector/accumulator riêng cho scope | Một `static SummaryAcc` dùng cho mọi nhóm |
| Aggregate → Sink | Snapshot bất biến, version và nguồn gốc | Trả map accumulator nội bộ để sink sửa |
| Retry/Replay → Aggregate | Sự kiện có ID/version, dedup theo hợp đồng | Cộng lại vào state cũ khi không có cơ chế idempotency |

Các stage của Stream thường được thực thi *lazy* và đan xen theo phần tử; ranh giới ownership phải đúng kể cả khi hai stage không xử lý toàn batch theo thứ tự mà sơ đồ gợi ý.

## 9. Trạng thái nào **được phép** tồn tại qua nhiều lần xử lý?

Có những nghiệp vụ **cố ý** dùng state lâu dài, ví dụ:

- Tổng doanh thu realtime theo khu vực từ đầu ngày đến hiện tại.
- Danh sách ID đã xử lý để chống duplicate trong một khoảng retention.
- Trạng thái phiên đăng nhập hoặc giỏ hàng được nhận diện bằng session ID.
- Aggregation theo cửa sổ thời gian chưa đóng.
- Bảng reference đang được dùng chung theo version.

Vấn đề không nằm ở việc state được giữ lâu, mà ở việc **phạm vi nghiệp vụ có được định nghĩa và kiểm soát hay không**.

| Trạng thái có chủ ý | Phạm vi khóa | Khi nào được cập nhật | Khi nào được xóa hoặc kết thúc |
| --- | --- | --- | --- |
| Doanh thu theo cửa sổ | `(region, windowStart)` | Event hợp lệ thuộc cửa sổ, correction có căn cứ | Sau khi công bố, hết allowed lateness/retention |
| Dedup | `(tenantId, eventId)` hoặc `(eventId, revision)` | Sự kiện đến, retry, correction | Theo TTL/quy định lưu giữ; cần nêu giới hạn |
| Hồ sơ khách hàng tại event time | `(customerId, validFrom)` | Reference update có thời gian hiệu lực | Theo lịch sử và yêu cầu truy vết |
| Session | `sessionId` | Sự kiện cùng session | Khi session đóng/hết TTL |
| Job batch | `runId` hoặc biến nội bộ của run | Chỉ sự kiện trong batch đó | Kết thúc run và giải phóng accumulator |
| Cấu hình/reference snapshot | `referenceVersion` | Build và công bố nguyên snapshot | Khi không còn consumer dùng version đó |

**Đừng dùng một biến global rồi chỉ dựa vào convention** “sẽ clear trước mỗi request” để biểu diễn các phạm vi trên. Hãy thể hiện phạm vi qua kiểu dữ liệu, key, phiên bản, context và lifecycle do code/framework quản lý.

## 10. Batch: chống rò rỉ giữa các lần chạy và retry

Đối với batch hữu hạn, phương án thường đơn giản:

```text
runId + immutable input + ruleVersion + referenceVersion
            ↓
validate → normalize → filter → group/aggregate
            ↓
       private accumulator
            ↓
 immutable report + metrics + runId
            ↓
     release temporary state
```

Một thiết kế job độc lập cần:

1. **Tạo accumulator trong run**, không giữ ở static/singleton giữa các lần chạy.
2. **Chốt snapshot input** hoặc ranh giới input; nếu nguồn thay đổi trong lúc run, xác định isolation/transaction của nguồn.
3. **Ghim rule/reference version** cho toàn run hoặc ghi version từng bản ghi nếu có chủ ý đổi version giữa chừng.
4. **Không sửa input object được dùng chung.** Một object raw mutable được tái sử dụng để decode nhiều dòng có thể làm list kết quả chỉ chứa cùng tham chiếu với nội dung của dòng cuối.
5. **Trả snapshot kết quả** và giải phóng buffer/accumulator khi run kết thúc, kể cả nhánh lỗi. Trong Java, try-with-resources hữu ích cho resource có vòng đời xác định.
6. **Retry từ điểm nhất quán.** Nếu run lỗi sau khi ghi nửa báo cáo rồi chạy lại, không được cộng kết quả mới lên báo cáo cũ trừ khi sink có policy upsert/idempotency.
7. **Phân biệt lần chạy với phiên bản dữ liệu.** Hai `runId` khác nhau có thể xử lý cùng dataset; muốn so sánh đầu ra cần đủ metadata phiên bản và kiểm soát side effect.

Nếu người dùng bấm “chạy lại báo cáo”, trạng thái tổng hợp của run mới phải bắt đầu từ identity của phép tổng hợp, không phải số liệu vừa hiển thị từ lần trước.

### Lỗi từ các object được tái sử dụng khi đọc file

Một số thư viện đọc dữ liệu tái sử dụng buffer để giảm cấp phát. Nếu thêm cùng object mutable vào list nhiều lần mà không sao chép, kết quả có thể chứa nhiều phần tử tham chiếu một object. Khi dữ liệu được parse thành `record` bất biến mới ở ranh giới đọc, mỗi dòng có bản ghi riêng và vấn đề biến mất.

Điều này liên quan đến **aliasing**: hai biến khác tên nhưng trỏ vào cùng object mutable. Trong xử lý dữ liệu, aliasing có thể khiến thay đổi ở giai đoạn normalize làm lệch cả dữ liệu raw dùng để audit.

## 11. Streaming: keyed state, cửa sổ, checkpoint và TTL

Khác batch, streaming thường **cần** state kéo dài qua nhiều sự kiện. Không thể tạo map trống cho mọi event nếu nhiệm vụ là đếm tích lũy. Nhưng state phải được **phân vùng đúng khóa, cửa sổ và thời gian hiệu lực**, thay vì một `static Map` chung toàn JVM.

```mermaid
flowchart LR
    A["Event + eventId + eventTime"] --> B["Validate / normalize"]
    B --> C["Partition/keyBy(region)"]
    C --> D["Window theo event time"]
    D --> E["Keyed state (region, window)"]
    E --> F["Update accumulator"]
    F --> G["Checkpoint / emit snapshot"]
    G --> H["Sink upsert/retraction"]
    I["Watermark / allowed lateness"] --> E
    I --> G
    J["TTL / cleanup"] --> E
```

### 11.1. Keyed state chỉ được chia sẻ theo đúng key

Với hai khu vực HCM và HN, các sự kiện phải cập nhật hai accumulator độc lập. Nếu một bản ghi có region HCM nhưng cập nhật state HN do dùng chung biến `currentAccumulator`, kết quả sẽ bị nhiễm dữ liệu ngay cả khi mọi thao tác diễn ra tuần tự.

Trong framework streaming, state có thể được quản lý theo key và checkpoint bởi engine; đối tượng Java của một operator có thể được reuse qua hàng triệu sự kiện. Vì vậy **không được suy ra một instance operator = một khóa nghiệp vụ**. Hãy dùng API keyed state đúng của framework, hoặc quản lý map theo key với isolation và concurrency được thiết kế.

### 11.2. Window state và event time

Một vùng có nhiều cửa sổ; state tối thiểu cần phân biệt `(region, windowStart)` nếu yêu cầu là tổng theo cửa sổ 5 phút.

Ví dụ:

```text
HCM / [01:00, 01:05):   amountTotal = 150
HCM / [01:05, 01:10):   amountTotal = 10
HN  / [01:00, 01:05):   amountTotal = 20
```

Không được dùng một accumulator `HCM` duy nhất rồi gọi nó là tổng của *cửa sổ hiện tại* nếu sự kiện có thể đến muộn. Một event có event time 01:04 đến sau event 01:07 vẫn phải được xử lý theo cửa sổ 01:00 nếu chính sách lateness cho phép.

### 11.3. TTL và dọn state

Giữ tất cả state vĩnh viễn có thể khiến bộ nhớ tăng vô hạn. Cần retention/TTL dựa trên:

- Thời gian tối đa chấp nhận late event.
- Chính sách retry và dedup ID.
- Watermark/điều kiện đóng cửa sổ.
- Yêu cầu backfill, sửa lịch sử và quyền được đối soát.
- Giới hạn tài nguyên, key skew và khối lượng cửa sổ đang mở.

**TTL không phải bằng chứng một sự kiện không thể quay lại.** Khi state dedup hết hạn, sự kiện phát lại có thể được xem là mới. Nếu kết quả yêu cầu chống trùng vĩnh viễn, phải có chiến lược lưu bền, unique key ở sink hoặc quy định phạm vi chấp nhận được.

### 11.4. State với checkpoint phải khớp tiến độ nguồn và sink

Trường hợp nguy hiểm:

1. Operator cập nhật `seenEventIds` rồi crash trước khi lưu kết quả ra sink.
2. Hoặc sink đã nhận tiền/tổng mới, nhưng checkpoint state chưa thành công.
3. Sau restart, cùng message được đọc lại và xử lý khác mong đợi.

Không thể giải quyết đầy đủ chỉ bằng một `ConcurrentHashMap` hoặc thêm `synchronized`. Cần cơ chế checkpoint/transaction phù hợp với source offset, operator state và sink. Ngữ nghĩa **exactly-once end-to-end** chỉ đúng nếu toàn bộ đường đi đáp ứng hợp đồng, không phải vì một stage có collector cục bộ.

### 11.5. Correction và phép trừ đóng góp cũ

Nếu `eventId=E1` trước đó đóng góp 100 vào cửa sổ HCM 01:00, phiên bản mới sửa thành 120 ở cửa sổ HN 01:05, một engine stateful đúng cần:

```text
HCM / 01:00: trừ 100
HN  / 01:05: cộng 120
```

Không cộng 120 vào state mới mà bỏ nguyên 100 ở state cũ. Cần giữ thông tin đóng góp trước đó theo event ID/version hoặc dùng changelog/retraction để tính delta chính xác. State có thể sống dài, **nhưng chỉ chia sẻ giữa các sự kiện thuộc cùng nghiệp vụ cần theo dõi**, không hòa trộn mọi run.

### 11.6. Backpressure và số lượng state đang mở

Khi tốc độ nhận vượt tốc độ xử lý, **backpressure** có thể làm hàng đợi kéo dài, watermark tiến chậm và nhiều cửa sổ phải giữ state lâu hơn dự tính. Một bộ đếm đặt trong mutable global map không giải quyết được tải; nó còn khiến việc dọn state và xác định job sở hữu từng entry khó hơn. Cần theo dõi `processing lag`, `event-time lag`, số key đang hoạt động, số cửa sổ chưa đóng, dung lượng checkpoint và tốc độ cleanup. Có thể gộp cục bộ theo key, tăng năng lực xử lý hoặc giới hạn nguồn vào, nhưng phải giữ nguyên tính duy nhất của event, khóa cửa sổ và hợp đồng late-data.

## 12. Phân tán: isolation theo partition chưa đủ nếu rule và merge sai

Trong xử lý phân tán, mỗi worker có thể có accumulator cục bộ. Sau đó engine merge kết quả cho cùng key.

Ví dụ, tổng theo HCM ở ba partition:

```text
Partition 0: (count=2, amount=100)
Partition 1: (count=1, amount=50)
Partition 2: (count=0, amount=0)

Merge:       (count=3, amount=150)
```

Thiết kế cần thỏa các điều kiện:

1. **Không có cùng mutable accumulator được chia sẻ giữa nhiều process**; mỗi worker sở hữu state hoặc dùng kho trạng thái giao dịch có cơ chế nhất quán.
2. **Phép merge kết hợp đúng** (*associative*): `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)` theo ngữ nghĩa dữ liệu. Tổng `BigDecimal` phù hợp nếu cùng đơn vị và không làm tròn khác nhau ở các nhóm trung gian.
3. **Phần tử đơn vị đúng**: summary rỗng với count 0, amount 0.
4. **Khóa nhóm chuẩn hóa và thống nhất** giữa partition. Một node dùng `" hcm "` và node khác dùng `"HCM"` có thể tạo hai nhóm nếu không canonicalize giống nhau.
5. **Không phụ thuộc thứ tự hoàn thành task** khi chọn winner, top-K hoặc “giá trị cuối”; cần sequence/tie-break xác định.
6. **Chống double count retry** tại ranh giới nguồn-state-sink. Một event đến hai worker do rebalancing không được tạo hai đóng góp nếu hợp đồng yêu cầu duy nhất.
7. **Rule/reference version nhất quán**: hai worker xử lý cùng loại sự kiện bằng hai phiên bản quy tắc có thể cho kết quả khác ngay cả khi state riêng hoàn hảo.

Một số phép tổng hợp không gộp được chỉ bằng số hiển thị cuối. **Trung bình** cần lưu `(sum, count)`; **độ lệch chuẩn** cần accumulator thống kê phù hợp; **top-K** cần giữ ứng viên và comparator tổng thể; **distinct count** cần lưu cấu trúc dedup hoặc chấp nhận xấp xỉ đã định nghĩa. Không dùng một `double average` cho mỗi partition rồi lấy trung bình đều nếu số lượng phần tử mỗi partition khác nhau.

### Key skew và hotspot

Nếu 90% sự kiện thuộc một region, một partition chứa state nóng có thể thành điểm nghẽn. Có thể pre-aggregate cục bộ rồi merge khi phép tổng hợp an toàn, hoặc tách key kỹ thuật và kết hợp theo một quy tắc rõ. Việc chia tải không được biến một sự kiện thành nhiều đóng góp hoặc để các bản correction của cùng ID đi đến hai accumulator không phối hợp.

## 13. Những thứ trông như state “cục bộ” nhưng vẫn có thể rò rỉ

### `ThreadLocal` không phải `RunLocal`

`ThreadLocal` lưu giá trị theo **thread**. Khi dùng thread pool, một thread có thể phục vụ run A rồi run B; state trong `ThreadLocal` có thể được giữ lại nếu không `remove()` hoặc thay rõ ràng.

```java
static final ThreadLocal<List<String>> IDS =
    ThreadLocal.withInitial(ArrayList::new);

void process(String id) {
    IDS.get().add(id);
}
```

Code này không bảo đảm mỗi run có list mới. Trong server có thread reuse, `ThreadLocal` còn có nguy cơ giữ các object lớn lâu hơn cần thiết. Nếu bắt buộc dùng cho context như trace ID, thiết lập và `remove()` trong `try/finally`; còn với accumulator kết quả nên truyền context theo run hoặc dùng collector cục bộ thay vì lạm dụng thread-local state.

### Object pool và buffer tái sử dụng

Một `StringBuilder` hoặc `byte[]` được mượn từ pool có thể được tái sử dụng để parse nhiều dòng. Nếu đưa buffer ấy vào DTO kết quả thay vì sao chép giá trị, consumer sẽ thấy dữ liệu thay đổi sau khi buffer được trả pool. Xác định ownership: khi nào buffer được mượn, ai được phép sửa, lúc nào phải chụp snapshot, và không giữ reference sau khi trả pool.

### Biến cấu hình mutable trong closure

Một lambda có thể capture reference tới một map cấu hình:

```java
Map<String, String> aliases = mutableAliases;

Function<String, String> normalize =
    value -> aliases.getOrDefault(value, value);
```

Biến `aliases` được capture có thể không được gán lại, nhưng **map nội dung vẫn có thể bị đổi**. Hai lần chạy cùng input có thể ra hai kết quả nếu thay alias giữa chừng. Nếu nhiệm vụ yêu cầu reproducibility, tạo snapshot bất biến có version và đưa nó làm input vào run.

### Trạng thái dùng chung giữa tenant

Không chỉ batch hoặc request: một global map chỉ keyed theo `eventId` có thể trộn event có cùng ID ở hai tenant. Khi state có ý nghĩa lâu dài, khóa phải chứa đúng phạm vi định danh như `(tenantId, eventId)`, cùng retention và quyền truy cập tương ứng. Mất namespace là lỗi cách ly dữ liệu, không chỉ lỗi đếm.

## 14. Tối ưu hóa và đánh đổi

| Cách tiếp cận | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Pure `map` + immutable DTO | Dễ hiểu, test và song song | Có thể cấp phát nhiều object |
| Collector với mutable accumulator **cục bộ** | Hiệu quả, dễ group/aggregate | Cần combiner đúng, không expose accumulator |
| Shared immutable reference snapshot | Không cần sao chép bảng tham chiếu cho mọi event | Phải quản lý version, cập nhật nguyên tử |
| `ConcurrentHashMap` cho state có chủ ý | Cho phép cập nhật đồng thời theo key | Không tạo isolation giữa run; compound operation có thể cần giao dịch |
| Actor/keyed operator state | Phân vùng theo khóa và kiểm soát cập nhật | Cần checkpoint, state TTL, cách xử lý rebalancing |
| Copy-on-write snapshot | Consumer đọc nhất quán khi producer thay version | Tốn bộ nhớ/chí phí tạo snapshot |
| Mỗi run có một map lớn | Isolation đơn giản | Tốn bộ nhớ nếu nhiều run đồng thời |
| Persisted state/changelog | Khôi phục sau crash, audit được | Phức tạp về consistency, replay và retention |

Mục tiêu không phải tuyệt đối cấm mutation. Một accumulator `SummaryAcc` private có thể ít cấp phát hơn việc tạo `Summary` mới cho mỗi event. Mục tiêu là **giới hạn mutation vào nơi có ownership rõ**, chọn cấu trúc đủ an toàn, và chuyển thành dữ liệu bất biến trước khi chia sẻ.

Về hiệu năng, cần đo thêm: số run đang hoạt động, số key/window, dung lượng state, allocation, GC, throughput, độ trễ xử lý, checkpoint duration, backlog và tỷ lệ sự kiện đến muộn. Một thiết kế dùng một lock toàn cục có thể thread-safe nhưng biến tất cả job thành xử lý tuần tự; một thiết kế dùng collector riêng cho từng run thường loại bỏ nhu cầu lock của accumulator batch.

## 15. Xử lý lỗi và cleanup state

Một run có thể thất bại ở parse, normalize, lookup hoặc aggregate. Nếu accumulator được lưu ở field toàn cục, thất bại giữa chừng có thể để lại dữ liệu một phần và làm ô nhiễm run tiếp theo. Với state được sở hữu trong phương thức, khi exception thoát ra, dữ liệu cục bộ không còn được consumer sử dụng trừ khi bạn đã công bố reference của nó.

Các quyết định cần nêu rõ:

- **Fail-fast hay quarantine:** lỗi một record có dừng cả batch hay ghi vào side output và tiếp tục?
- **Partial result:** nếu đã phát một phần kết quả ra sink, retry áp dụng upsert, overwrite, version hay rollback?
- **Cancellation:** khi hủy job, state tạm phải được giải phóng; external resource phải đóng trong `try/finally` hoặc `try-with-resources`.
- **Timeout:** một request hết hạn có thể để task background vẫn cập nhật shared state; bảo đảm hủy/đóng góp theo lifecycle và không ghi sau khi kết quả đã coi là kết thúc.
- **Checkpoint:** trạng thái đã lưu có tương ứng với source offset và kết quả sink đã cam kết hay không?
- **Metrics:** số bản ghi nhận, xử lý thành công, lỗi, duplicate, correction phải có mẫu số/rìa stage xác định.

Một lỗi parse dữ liệu không nên bị “sửa” bằng cách tạo giá trị `0` giả rồi cộng vào tổng; điều đó khiến kết quả có vẻ sạch nhưng mất nguồn gốc sự cố. Trạng thái lỗi và nguồn gốc dữ liệu cũng cần được version hóa/ghi lại phù hợp.

## 16. Kiểm chứng không rò rỉ state

Tính đúng đắn của một lần chạy đơn lẻ chưa chứng minh được isolation. Cần kiểm thử **theo chuỗi và đồng thời** với các input khác nhau.

| Ca kiểm thử | Thiết lập | Kết quả kỳ vọng |
| --- | --- | --- |
| Chạy A hai lần | `run(A) → run(A)` | Hai kết quả bằng nhau, không cộng dồn gấp đôi |
| Chạy xen kẽ | `run(A) → run(B) → run(A)` | Run A thứ hai bằng run A đầu |
| Chạy song song | A và B chạy trên nhiều thread | Mỗi kết quả chỉ chứa sự kiện của chính input đó |
| Shared-key khác run | A và B đều có vùng HCM | Tổng của A không lẫn B |
| Cùng input, chế độ tuần tự/song song | `stream()` và `parallelStream()` | Tổng và count bằng nhau theo từng key |
| Kết quả không sửa được | Caller thử `clear()/put()` trên result map | Không thay đổi được snapshot |
| Input thay đổi sau snapshot | Caller sửa list gốc (khi API cho phép) | Run đã chụp snapshot không bị đổi cấu trúc input |
| Mutable element | Input là object có list/array | Phải phòng vệ hoặc không tuyên bố deep immutability |
| Collector supplier | Nhiều lời gọi supplier | Trả các accumulator độc lập |
| Kết thúc bằng exception | Run lỗi giữa chừng, rồi chạy run khác | Run sau không nhận số liệu dở dang |
| Thread pool reuse | Hai job dùng lại cùng thread | Không giữ state cũ qua `ThreadLocal` |
| Các cửa sổ cùng key | HCM tại 01:00 và 01:05 | Hai accumulator khác nhau |
| Late event | Event 01:04 đến sau 01:07 | Cập nhật đúng cửa sổ 01:00 theo policy |
| Duplicate/retry | Phát lại cùng eventId | Không cộng hai lần nếu hợp đồng chống trùng |
| Correction | Sửa amount/region/window | Delta/retraction đúng một lần |
| Checkpoint recovery | Crash trước/sau ghi sink | Khôi phục theo ngữ nghĩa giao hàng đã công bố |
| Partition shuffle | Đảo thứ tự chia/gộp đầu vào | Cùng tổng theo khóa khi merge hợp lệ |
| Rule version đổi | Cùng input, snapshot khác | Kết quả được gắn version; không lẫn hai chính sách |

### Bất biến cho batch aggregation

Với các input hợp lệ, không trùng lặp và mỗi event thuộc đúng một cửa sổ:

\[
\sum_{\text{key}} \operatorname{count}(\text{key}) = N_{\text{events}}.
\]

Với cùng đơn vị tiền và phép cộng chính xác:

\[
\sum_{\text{key}} \operatorname{amountTotal}(\text{key})
= \sum_{\text{event}} \operatorname{amount}(\text{event}).
\]

Hai bất biến này giúp phát hiện thất thoát hoặc lặp đóng góp. Nhưng nếu có `filter`, `flatMap`, join một-nhiều, duplicate hoặc correction, phải tính tại **đúng ranh giới** và thống nhất rõ `N` là số bản ghi nào.

### Property-based và stress test

Có thể sinh nhiều batch A/B với key giao nhau rồi:

1. Tính baseline theo thuật toán tuần tự dùng state cục bộ.
2. Hoán vị input, chạy parallel và chạy nhiều run đồng thời.
3. So sánh tập `(key, count, amountTotal)`, không so thứ tự duyệt `HashMap`.
4. Tiêm lỗi/cancellation ở các điểm parse, collect và sink.
5. Kiểm tra không có accumulator bị giữ sau khi run hoàn tất và không có output thay đổi khi caller cố sửa.
6. Chạy replay với cùng source, reference version và rule version.

Stress test có thể phát hiện race, nhưng **không chứng minh hết mọi lịch thực thi**. Thiết kế không có shared mutation giữa các run vẫn là tuyến bảo vệ chính; test là lớp kiểm chứng bổ sung.

## 17. Bài tập vận dụng

Một hệ thống đọc đơn hàng từ nhiều tenant, tính doanh thu ròng theo khu vực và cửa sổ event time 5 phút. Một dịch vụ Java hiện giữ các field sau trong singleton:

```java
class AggregationService {
    private final Map<String, BigDecimal> totals = new HashMap<>();
    private final Set<String> seenEventIds = new HashSet<>();
    private final List<String> errors = new ArrayList<>();
}
```

Hệ thống phục vụ nhiều request batch, song song với job streaming. Dữ liệu đến muộn, retry cùng event ID và correction có thể sửa số tiền hoặc khu vực. Sau một lần job thất bại, request khác có lúc thấy doanh thu tăng bất thường.

Hãy thiết kế lại:

1. Chỉ ra ít nhất **năm nguy cơ** khi ba collection mutable thuộc singleton: rò rỉ giữa run, khác tenant, race, kết quả partial và cách caller sửa output.
2. Phân loại những state nào phải **per-run**, **per-tenant/key**, **per-window** và **lưu bền vững**. Ghi rõ lifecycle và TTL.
3. Viết Java `record` đầu vào bất biến, `SummaryAcc` mutable cục bộ, `Summary` bất biến và một collector có supplier/accumulator/combiner/finisher đúng hợp đồng.
4. Tạo sơ đồ thực hiện `read → validate → normalize → dedup/resolve → groupBy(windowKey) → aggregate → snapshot → sink`. Ở mỗi cạnh ghi ownership của dữ liệu.
5. Giải thích tại sao thay `HashMap` bằng `ConcurrentHashMap` hoặc thêm `synchronized` **chưa giải quyết** việc kế thừa state từ run trước.
6. Đề xuất chiến lược checkpoint, retry và sink upsert/retraction khi một event sửa khu vực từ HCM sang HN.
7. Thiết kế cách dùng bảng tham chiếu versioned immutable chung giữa các run mà không để một run cập nhật map của run khác.
8. Viết tối thiểu tám test: A/B interleaving, chạy cùng input hai lần, parallel, snapshot deep/shallow, late event, dedup, exception cleanup, checkpoint recovery.

**Tiêu chí hoàn thành:** một reviewer xác định được **ai sở hữu từng accumulator, nó sống tới khi nào, liệu có thể được sửa đồng thời hay không, kết quả nào được công bố và vì sao replay không làm nhân đóng góp**.

## Ghi nhớ

**Mutable state chỉ an toàn khi có phạm vi sở hữu và vòng đời rõ ràng.** Với Java Collections và Stream API, hãy để các phép biến đổi càng thuần càng tốt, tạo accumulator riêng cho mỗi run/nhóm/cửa sổ, tránh mutable global và closure có side effect, rồi xuất snapshot bất biến trước khi chia sẻ. `final`, `ConcurrentHashMap`, `synchronized` hay `ThreadLocal` không tự bảo đảm cách ly giữa các lần chạy.

Trong DATA_PROCESSING, state lâu dài vẫn cần thiết cho dedup, streaming, cửa sổ và checkpoint; nhưng phải phân vùng theo đúng khóa, gắn event time/TTL/version, quản lý retry và hiệu chỉnh tại sink. **Không dùng chung state mutable một cách tình cờ** là điều kiện nền tảng để lọc, nhóm, join, tổng hợp và xử lý phân tán cho kết quả đáng tin, kiểm chứng và tái lập được.

