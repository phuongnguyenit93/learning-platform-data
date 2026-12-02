# Chọn vòng lặp hoặc Stream cho dữ liệu vừa bộ nhớ

Một pipeline **DATA_PROCESSING** có thể đọc một lô vài nghìn đến vài trăm nghìn bản ghi vào Java Collections, rồi thực hiện **chuẩn hóa → lọc → biến đổi → ghép dữ liệu tham chiếu → gom nhóm → tổng hợp**. Khi tất cả dữ liệu của một công đoạn nằm vừa trong RAM, Java cho phép viết phần xử lý bằng vòng lặp `for`/`for-each` hoặc Java **Stream API**. Hai cách có thể cho **cùng một kết quả**, nhưng khác nhau ở cách diễn đạt logic, kiểm soát trạng thái, debug, sử dụng bộ nhớ, xử lý lỗi, đặc tính thực thi và khả năng bảo trì.

Ví dụ, muốn tính tổng tiền theo `(tenant,category)` từ một `List<Order>`, ta có thể dùng `for` với `HashMap.merge`, hoặc `stream().filter(...).map(...).collect(...)`. Câu hỏi quan trọng không phải *“cú pháp nào hiện đại hơn?”* mà là **hợp đồng dữ liệu nào cần được giữ, phiên bản nào dễ kiểm chứng hơn và công cụ nào phù hợp với dữ liệu/đội ngũ đang có**.

Trong chương **Công cụ xử lý**, bài này tập trung vào **dữ liệu vừa bộ nhớ** trong Java 17, dựa trên **Collections và Stream API**, đồng thời đặt các lựa chọn vào bối cảnh batch, incremental, streaming và xử lý phân tán. Những phần về checkpoint, watermark, backpressure, owner epoch và sink được giới thiệu **để giới hạn đúng phạm vi**, không nhầm Java `Stream<T>` với hệ thống streaming qua mạng.

> **Nguyên tắc:** chọn vòng lặp khi cần luồng điều khiển rõ, trạng thái cập nhật từng bước, xử lý lỗi có phân nhánh hoặc tối ưu hóa một hot path đã đo. Chọn Stream khi chuỗi phép biến đổi thuần `filter/map/collect` rõ ràng, đầu vào ổn định và collector diễn đạt đúng nghiệp vụ. **Cả hai cách đều phải giữ identity, thứ tự, độ chính xác số học, giới hạn tài nguyên và hợp đồng kết quả.**

## 1. “Dữ liệu vừa bộ nhớ” nghĩa là gì?

Ở đây, nguồn đầu vào có thể là một `List`/`Map`/mảng đã sẵn sàng trong RAM và **có thể duyệt nhiều lần** nếu cần. Nhưng điều đó **không** đồng nghĩa có đủ RAM cho mọi bản sao, mọi nhóm, mọi đối tượng trung gian hoặc mọi output tương lai.

```text
Source snapshot S1 (List<RawOrder> trong RAM)
                 |
           validate/normalize
                 |
           filter business rule
                 |
       join catalog snapshot R7
                 |
         group by tenant/category
                 |
         aggregate count/sum
                 |
        immutable output snapshot
                 |
       sink + commit/checkpoint
```

Để đánh giá có “vừa” thật hay không, cần tính **working set**:

- Đầu vào và các object được tham chiếu bởi input.
- Index tham chiếu, tập dedup ID hoặc bảng tra cứu dùng cho join.
- Collection trung gian do `toList`, `groupingBy`, `sorted`, `distinct` tạo ra.
- Accumulator cho từng group/window và output cần giữ sau công đoạn.
- Các lô/chunks đang xử lý đồng thời và vùng đệm I/O.
- Overhead object, GC, phần dữ liệu giữ lại bởi cache, logging, debugger hoặc callback.

**Ví dụ:** một danh sách 100.000 record có thể vừa heap, nhưng `groupingBy` theo một khóa gần như duy nhất tạo gần 100.000 entry nữa; hai bước `toList` liên tiếp có thể giữ cả input, normalized list và enriched list cùng lúc. `Stream` không tự giải phóng những dữ liệu mà collector phải materialize.

### Phân biệt ba dạng “stream”

| Từ khóa | Ý nghĩa chính | Có tự xử lý checkpoint/backpressure không? |
|---|---|---|
| Java `Stream<T>` | API xử lý một chuỗi phần tử, lazy intermediate operations | Không |
| Java `IntStream` / `LongStream` / `DoubleStream` | Stream specialized cho kiểu nguyên thủy | Không |
| Event streaming / distributed stream processor | Hệ xử lý dòng sự kiện có source/sink/state | Tùy framework, topology và cấu hình |

`list.stream()` không tự chạy liên tục khi dữ liệu mới đến, không cung cấp watermark và không biến `parallel()` thành cluster. Trong phần còn lại, “Stream” nếu không nói khác là **Java Stream API**.

## 2. Tiêu chí chọn công cụ trước khi viết code

| Câu hỏi | Nghiêng về vòng lặp | Nghiêng về Stream |
|---|---|---|
| Một chuỗi `filter → map → collect` thuần, ngắn? | Có thể dùng | Thường đọc rất rõ |
| Nhiều nhánh `break/continue`, return sớm, error routing? | Rõ ràng, dễ đặt breakpoint | Có thể dùng `anyMatch`/`findFirst`, nhưng phức tạp nếu nhiều đường ra |
| Một mutable accumulator với nhiều cập nhật có quan hệ? | Dễ kiểm soát thứ tự và trạng thái | Collector/custom reduction có thể dài và khó đọc |
| Group N:1/aggregate đơn giản? | `Map.merge` khá gọn | `groupingBy`/`toMap` diễn đạt tốt |
| Validation cần báo nhiều loại lỗi? | Dễ tách accepted/rejected và counters | `partitioningBy`/`teeing` hoặc typed result |
| Cần biết vị trí và thoát khi lỗi đầu tiên? | `for (int i=...)` rất rõ | `IntStream.range`/`findFirst` phù hợp một số trường hợp |
| Cần tối ưu allocations ở đường nóng? | Thường dễ kiểm soát | Primitive streams/collector có thể tốt; phải benchmark |
| Có kế hoạch parallel hóa phép tính thuần? | Cần executor/chunk logic tự viết | `parallelStream` có thể hữu ích khi collector đúng, **không phải mặc định** |
| Làm việc với I/O và commit theo từng record? | Có thể quản lý transaction/retry cụ thể hơn | Không đặt side effect bắt buộc trong `peek` |
| Đội ngũ mới học API? | Một vòng lặp rõ thường dễ bảo trì | Stream ngắn cũng dễ đọc; tránh pipeline lồng quá sâu |

**Không chọn theo số dòng code.** Một biểu thức stream 12 tầng với lambda lồng nhau có thể khó hiểu hơn vòng lặp 30 dòng. Ngược lại, ba vòng lặp tách biệt để `filter/map/group` có thể dài và tăng cơ hội giữ nhầm dữ liệu trung gian so với một pipeline stream rõ nghĩa.

### Một quy tắc khởi đầu thực dụng

1. Viết **hợp đồng đầu vào/đầu ra**: grain, identity, null policy, version, ordering và xử lý lỗi.
2. Chọn cách có **ít trạng thái ẩn** và dễ chứng minh tính đúng nhất.
3. Tạo **test đối soát** trên cùng snapshot.
4. Đo CPU, memory, throughput, GC nếu có nhu cầu tối ưu.
5. Chuyển công cụ khi đã có bằng chứng về readability/performance, không vì phong cách.

## 3. Cùng một phép lọc và biến đổi: `for` so với Stream

Từ một danh sách mã SKU, muốn loại dòng trống, chuẩn hóa theo `Locale.ROOT` và giữ mã bắt đầu bằng `SKU-`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

List<String> input = List.of(" sku-a ", "  ", "SKU-B", "invalid");
List<String> result = new ArrayList<>();

for (String code : input) {
    String normalized = code.strip().toUpperCase(Locale.ROOT);
    if (normalized.isEmpty()) {
        continue;
    }
    if (!normalized.startsWith("SKU-")) {
        continue;
    }
    result.add(normalized);
}

if (!result.equals(List.of("SKU-A", "SKU-B"))) {
    throw new AssertionError("Wrong loop result");
}
```

Phiên bản Stream:

```java
import java.util.List;
import java.util.Locale;

List<String> result = input.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .filter(s -> !s.isEmpty())
    .filter(s -> s.startsWith("SKU-"))
    .toList(); // Java 17: unmodifiable list
```

Hai cách có thể cho cùng giá trị, nhưng **hợp đồng về mutability khác nhau**: `ArrayList` trong ví dụ vòng lặp cho sửa sau đó, còn `Stream.toList()` trả list unmodifiable. Khi xuất qua ranh giới công đoạn, hãy chủ động chọn snapshot bất biến:

```java
List<String> publishedFromLoop = List.copyOf(result);
```

Nếu đầu vào có `null`, cả hai ví dụ trên sẽ lỗi khi gọi `strip`. Đừng tự ý `filter(Objects::nonNull)` nếu mỗi null record cần được **quarantine và đếm**. Validation/rejected policy phải được định nghĩa độc lập với sở thích cú pháp.

### Khi nào `map` trước `filter`?

Trường hợp ví dụ cần **chuẩn hóa trước khi lọc** để `" sku-a "` trở thành `"SKU-A"`. Đổi thứ tự:

```java
// KHÁC NGỮ NGHĨA: chưa strip/uppercase mà đã kiểm prefix.
var filteredTooEarly = input.stream()
    .filter(s -> s.startsWith("SKU-"))
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
```

Chỉ một phần tử đã có prefix nguyên dạng được giữ lại. Trong DATA_PROCESSING, **thứ tự công đoạn** quan trọng hơn việc dùng for hay Stream.

## 4. Lazy evaluation: Stream không giống vòng lặp đã thực thi

Vòng `for` thông thường thực hiện ngay khi chạy qua câu lệnh. Với Stream, `map` và `filter` là **intermediate operations lazy**; phép duyệt thực sự diễn ra khi có **terminal operation** như `toList`, `count`, `reduce`, `collect`, `findFirst`.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger calls = new AtomicInteger();
IntStream lazy = IntStream.range(0, 5)
    .map(x -> {
        calls.incrementAndGet();
        return x * 2;
    });

if (calls.get() != 0) {
    throw new AssertionError("Intermediate map should be lazy");
}

int first = lazy.findFirst().orElseThrow();
if (first != 0) {
    throw new AssertionError("Wrong first element");
}
// findFirst có thể xử lý ít hơn 5 phần tử.
```

**Tuyệt đối không dùng `peek` hoặc side effect trong `map` để ghi DB, phát event hoặc xác nhận source progress**: terminal có thể short-circuit, một số operation có thể được tối ưu không đi qua từng phần tử, và `parallel()` còn thay đổi thời điểm/thứ tự callback.

### Stream là single-use

```java
import java.util.stream.LongStream;

LongStream values = LongStream.of(100L, 200L, 300L);
long total = values.sum();

// SAI: values đã được tiêu thụ.
// long count = values.count();
```

Nếu input là `List` ổn định, có thể tạo **một stream mới từ list** để đo chỉ số khác. Nếu nguồn chỉ mở được một lần, hãy dùng `summaryStatistics` hoặc một collector tính đủ số liệu trong **một terminal**; không đếm hai lần bằng cách tái sử dụng biến stream.

## 5. Thoát sớm: `break`/`return` và `findFirst`/`anyMatch`

Vòng lặp dễ thể hiện **tìm bản đầu tiên không hợp lệ**:

```java
import java.util.List;
import java.util.Optional;

record Row(String eventId, long amountCents) {}
List<Row> rows = List.of(
    new Row("e1", 1000L),
    new Row("e2", -3L),
    new Row("e3", 500L)
);

Optional<Row> firstInvalid = Optional.empty();
for (Row row : rows) {
    if (row.amountCents() < 0) {
        firstInvalid = Optional.of(row);
        break;
    }
}
```

Phiên bản Stream:

```java
Optional<Row> firstInvalidByStream = rows.stream()
    .filter(row -> row.amountCents() < 0)
    .findFirst();

if (!firstInvalid.equals(firstInvalidByStream)) {
    throw new AssertionError("Different first invalid row");
}
```

`findFirst` giữ **first theo encounter order** của ordered stream. Với `HashSet` hoặc `unordered()`, khái niệm “đầu tiên” không được xác định theo thứ tự nghiệp vụ. `findAny` có thể phù hợp nếu **bất kỳ** phần tử nào cũng được, đặc biệt khi song song.

### Tìm có tồn tại, không cần materialize list

```java
boolean hasInvalid = rows.stream()
    .anyMatch(row -> row.amountCents() < 0);
```

Nếu mục tiêu là **cần mọi lỗi để trả report**, `findFirst` sẽ bỏ những lỗi phía sau — đây là thay đổi hợp đồng. Dùng một vòng lặp tích lũy danh sách errors hoặc một collector trả **accepted/rejected** có kiểm soát, không thay chỉ để code ngắn.

### `continue` nhiều nhánh so với `filter`

Một vòng lặp có nhiều `continue` thường dễ quan sát lý do reject:

```java
for (Row row : rows) {
    if (row.eventId() == null) {
        // route MISSING_ID
        continue;
    }
    if (row.amountCents() < 0) {
        // route NEGATIVE_AMOUNT
        continue;
    }
    // process valid row
}
```

Stream `filter` cũng lọc được, nhưng để **lưu từng lý do reject**, hãy cho validation trả một **typed decision/result** rồi tách nhánh, thay vì gán tác động bên ngoài vào predicate hoặc xóa bản ghi sai âm thầm.

## 6. Tổng hợp bằng `Map.merge` hoặc `Collectors.toMap`

Khi tính `count` và `sum` theo nhóm, một vòng lặp dùng `HashMap` cục bộ là lựa chọn đơn giản. Stream có thể dùng `groupingBy` hoặc `toMap` kèm merge function. Cả hai đều **cần một khóa nhóm đúng nghiệp vụ**, một kiểu accumulator có phép kết hợp đúng và cơ chế chống tràn.

Giả sử dữ liệu đã chuẩn hóa và đã xác nhận mỗi event hợp lệ chỉ xuất hiện một lần:

```java
import java.util.List;
import java.util.Map;
import java.util.HashMap;

record Sale(String tenantId, String category, long amountCents) {}
record GroupKey(String tenantId, String category) {}
record Totals(long count, long cents) {
    Totals plus(Totals other) {
        return new Totals(
            Math.addExact(count, other.count),
            Math.addExact(cents, other.cents)
        );
    }
}

List<Sale> sales = List.of(
    new Sale("T1", "BOOK", 1000),
    new Sale("T1", "BOOK", 2000),
    new Sale("T1", "OFFICE", 500),
    new Sale("T2", "BOOK", 1500)
);

Map<GroupKey, Totals> loopResult = new HashMap<>();
for (Sale sale : sales) {
    GroupKey key = new GroupKey(
        sale.tenantId(), sale.category()
    );
    loopResult.merge(
        key, new Totals(1L, sale.amountCents()),
        Totals::plus
    );
}
Map<GroupKey, Totals> loopSnapshot =
    Map.copyOf(loopResult);
```

Phiên bản Stream:

```java
import java.util.stream.Collectors;

Map<GroupKey, Totals> streamSnapshot = Map.copyOf(
    sales.stream().collect(Collectors.toMap(
        sale -> new GroupKey(
            sale.tenantId(), sale.category()
        ),
        sale -> new Totals(1L, sale.amountCents()),
        Totals::plus
    ))
);

if (!loopSnapshot.equals(streamSnapshot)
        || !streamSnapshot.get(new GroupKey("T1", "BOOK"))
            .equals(new Totals(2L, 3000L))) {
    throw new AssertionError("Grouped results differ");
}
```

**Lưu ý:** các snippet tiếp theo trong bài đôi khi tái sử dụng kiểu record đã khai báo ở đoạn trước; mỗi khối mã được đặt trong ngữ cảnh ví dụ của phần tương ứng, còn mục 13 có một chương trình Java 17 hoàn chỉnh để chạy độc lập.

### Khi nào `groupingBy` dễ đọc hơn?

`Collectors.groupingBy(key, downstream)` diễn đạt trực tiếp cấu trúc nhóm. Ví dụ:

```java
import static java.util.stream.Collectors.*;

Map<GroupKey, Long> totals = sales.stream().collect(
    groupingBy(
        sale -> new GroupKey(
            sale.tenantId(), sale.category()
        ),
        summingLong(Sale::amountCents)
    )
);
```

Ở đây kết quả chỉ chứa **sum**, chưa có count. Nếu cần count, sum, min, max của một cột, xem xét `summarizingLong`; nếu muốn hai kết quả khác dạng, có thể dùng `teeing(counting(),summingLong(...),...)`. Đừng dùng collector phức tạp hơn khi một vòng lặp `Map.merge` đã dễ hiểu và có kiểm overflow rõ.

### Sự khác biệt giữa bất biến và accumulator

`loopResult` là `HashMap` mutable **riêng của công đoạn**; bên nhận chỉ nên nhận `Map.copyOf` với `Totals` immutable. Stream `Collectors.toMap` mặc định không bảo đảm map đã unmodifiable, vì vậy khi chuyển qua ranh giới công đoạn cũng cần chủ động snapshot.

**Không** copy một `HashMap` đang bị thread khác sửa đồng thời mà mặc định đã có consistent snapshot. Đóng băng trong cùng owner hoặc dùng synchronization/state backend snapshot phù hợp.

## 7. Join N:1: vòng lặp hay `map` đều cần hợp đồng tham chiếu

Ví dụ mỗi payment có `tenantId` và `sku`; Catalog ánh xạ `(tenantId,sku) → category`. Trong cả hai cách, **khóa join phải gồm tenant** để tránh nối chéo dữ liệu.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record ProductKey(String tenantId, String sku) {}
record Payment(String eventId, ProductKey product,
               long amountCents) {}
record Enriched(Payment payment, String category) {}

Map<ProductKey, String> catalog = Map.of(
    new ProductKey("T1", "SKU-A"), "BOOK",
    new ProductKey("T2", "SKU-A"), "DEVICE"
);
List<Payment> payments = List.of(
    new Payment("e1", new ProductKey("T1", "SKU-A"), 1000),
    new Payment("e2", new ProductKey("T2", "SKU-A"), 500)
);

List<Enriched> enrichedLoop = new ArrayList<>();
for (Payment payment : payments) {
    String category = catalog.get(payment.product());
    if (category == null) {
        throw new IllegalStateException(
            "MISSING_REFERENCE: " + payment.product()
        );
    }
    enrichedLoop.add(new Enriched(payment, category));
}
```

Phiên bản Stream:

```java
List<Enriched> enrichedStream = payments.stream()
    .map(payment -> {
        String category = catalog.get(payment.product());
        if (category == null) {
            throw new IllegalStateException(
                "MISSING_REFERENCE: " + payment.product()
            );
        }
        return new Enriched(payment, category);
    })
    .toList();

if (!enrichedLoop.equals(enrichedStream)) {
    throw new AssertionError("Join results differ");
}
```

### Chọn cú pháp không sửa được dimension bị trùng

Nếu Catalog đáng lẽ N:1 nhưng có hai dòng cùng `ProductKey`, kết quả join có thể bị nhân hoặc mất dòng tùy cách tạo index. Khi xây `Map` tham chiếu, cần **kiểm duplicate key** và quyết định:

- Lỗi dữ liệu → fail/quarantine catalog;
- Nhiều revision hợp lệ → chọn version theo `effectiveTime`/tie-break được quy định;
- N:M thật sự → dùng `Map<ProductKey,List<Reference>>` và công bố fan-out đúng.

Một vòng lặp `put` có thể **âm thầm overwrite** value trước; `Collectors.toMap` không có merge function sẽ ném lỗi khi key trùng. Trong một hợp đồng N:1 nghiêm ngặt, fail khi duplicate thường an toàn hơn “last writer wins” không xác định.

### Một điểm dễ mất dữ liệu

Nếu chỉ gọi `payments.stream().mapToLong(Payment::amountCents).sum()` trước join, ta đánh mất category/tenant khi cần tổng theo nhóm. Dùng số nguyên thủy khi đúng lúc tính số học; giữ **identity và join key** cho tới khi chúng không còn cần thiết.

## 8. Khử trùng và replay không phụ thuộc cú pháp vòng lặp

Hai event có **cùng số tiền** chưa chắc là duplicate. Dedup phải theo một khóa nghiệp vụ được quy định, ví dụ `(tenantId,eventId)`, và kiểm trường hợp cùng key nhưng payload khác.

### Vòng lặp với `LinkedHashMap`

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

record EventKey(String tenantId, String eventId) {}
record Event(String tenantId, String eventId, long cents) {}

List<Event> received = List.of(
    new Event("T1", "e1", 1000),
    new Event("T1", "e2", 1000),
    new Event("T1", "e1", 1000)
);

Map<EventKey, Event> unique = new LinkedHashMap<>();
for (Event event : received) {
    EventKey key = new EventKey(
        event.tenantId(), event.eventId()
    );
    Event old = unique.putIfAbsent(key, event);
    if (old != null && !old.equals(event)) {
        throw new IllegalStateException(
            "SAME_ID_DIFFERENT_PAYLOAD: " + key
        );
    }
}
List<Event> uniqueLoop = List.copyOf(unique.values());
```

Phiên bản collector Stream có thể dùng `toMap` kèm merge:

```java
import java.util.function.Function;
import java.util.stream.Collectors;

Map<EventKey, Event> uniqueByStream = received.stream()
    .collect(Collectors.toMap(
        event -> new EventKey(
            event.tenantId(), event.eventId()
        ),
        Function.identity(),
        (oldValue, newValue) -> {
            if (!oldValue.equals(newValue)) {
                throw new IllegalStateException(
                    "SAME_ID_DIFFERENT_PAYLOAD"
                );
            }
            return oldValue;
        },
        LinkedHashMap::new
    ));
List<Event> uniqueStream =
    List.copyOf(uniqueByStream.values());

if (!uniqueLoop.equals(uniqueStream)
        || uniqueStream.size() != 2) {
    throw new AssertionError("Dedup results differ");
}
```

Ở **sequential ordered stream**, `LinkedHashMap` giữ thứ tự chèn của những event đầu tiên trong ví dụ. Nếu stream trở thành `parallel`/`unordered`, đừng dựa vào tình cờ của iteration order để xác định bản nào “đầu tiên” theo thời gian nghiệp vụ. Nếu cần canonical order, **sort theo stable source position/event key** trước khi công bố.

### Không đặt một `HashSet` bên ngoài vào `filter`

```java
// Nguy hiểm khi chạy parallel hoặc tái sử dụng shared state:
// Set<EventKey> seen = new HashSet<>();
// received.parallelStream().filter(e ->
//     seen.add(new EventKey(e.tenantId(), e.eventId()))
// ).toList();
```

Predicate có side effect trên `seen` không phù hợp với đặc tính stateless/non-interfering của Stream; với parallel còn có race. Dùng collector đúng hợp đồng, một stage dedup có owner hoặc store ID bền để xử lý replay.

**Hạn chế của cả hai phiên bản:** chỉ dedup **trong collection hiện tại**. Khi nguồn gửi lại một event ở batch khác sau restart, cần dedup/unique marker, entity revision hoặc idempotent sink **trong thời hạn replay**, không phải chỉ thêm một vòng lặp hoặc chuyển sang Stream.

## 9. Thứ tự: `List`, `Map`, `sorted` và tie-break

Một `List` có **encounter order**; `stream()` trên list giữ thứ tự đó trong nhiều terminal có yêu cầu ordering, như `toList()`. Nhưng:

- `HashMap` và `Map.copyOf` không cam kết iteration order để làm thứ tự báo cáo.
- `Collectors.groupingBy`/`toMap` không mặc nhiên trả `LinkedHashMap`.
- `Set.copyOf` không phải công cụ giữ thứ tự xuất bản.
- `forEach` trên parallel stream không bảo đảm thứ tự action; `forEachOrdered` có thể giữ encounter order nhưng không biến side effect thành transaction.

### Sắp xếp nhiều tiêu chí với tie-break rõ

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

record Candidate(String tenantId, String eventId,
                 long amountCents) {}

List<Candidate> candidates = List.of(
    new Candidate("T1", "e3", 2000),
    new Candidate("T1", "e1", 2000),
    new Candidate("T1", "e2", 500)
);
Comparator<Candidate> priority = Comparator
    .comparingLong(Candidate::amountCents).reversed()
    .thenComparing(Candidate::eventId);

List<Candidate> sortedLoop = new ArrayList<>(candidates);
sortedLoop.sort(priority);
List<Candidate> sortedStream = candidates.stream()
    .sorted(priority).toList();

if (!sortedLoop.equals(sortedStream)
        || !sortedStream.get(0).eventId().equals("e1")) {
    throw new AssertionError("Unexpected sort order");
}
```

Hai kết quả cùng thứ tự vì comparator xác định **amount giảm dần**, rồi **eventId tăng dần** khi hòa. Nếu `eventId` chỉ unique trong tenant, comparator phải tính thêm tenant/source key khi kết quả gom nhiều tenant. Với dữ liệu phân tán, không dựa vào arrival order làm tie-break.

### Chỉ cần Top-K thì sao?

`stream().sorted(comparator).limit(k)` sắp xếp toàn bộ tập trước khi lấy k (thường O(n log n) so sánh và có buffer). Nếu n lớn nhưng k rất nhỏ, một vòng lặp với **`PriorityQueue` bounded** có thể giảm công việc xuống xấp xỉ O(n log k) và bộ nhớ O(k), với comparator/tie-break đúng. Nếu n nhỏ và code cần dễ đọc, `sorted().limit(k)` có thể đủ. Hãy chọn sau khi đo.

### Canonical serialization

Nếu đầu ra được hash/so sánh giữa hai run, phải **sort keys và records theo thứ tự được định nghĩa** rồi mới serialize, đồng thời chuẩn hóa null, timestamp, currency, numeric precision và schema. `Map.copyOf` tạo map unmodifiable, **không** tạo thứ tự canonical.

## 10. Số học: `sum` không bảo đảm không tràn

Với số tiền đơn vị **cent**, việc dùng `long` tránh sai số dấu phẩy động nhưng vẫn có miền giới hạn:

```java
import java.util.List;

List<Long> cents = List.of(1000L, 2000L, 3000L);

long loopSum = 0L;
for (long amount : cents) {
    loopSum = Math.addExact(loopSum, amount);
}

long streamSum = cents.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);

if (loopSum != 6000L || streamSum != loopSum) {
    throw new AssertionError("Incorrect sum");
}
```

`LongStream.sum()` và `Collectors.summingLong` **không tự báo overflow**. `Math.addExact` ném `ArithmeticException` khi một phép cộng `long` vượt phạm vi. Lưu ý với các giá trị âm/dương cực lớn, việc nhóm cộng theo thứ tự khác nhau trong parallel stream có thể gây **overflow ở partial sum** dù tổng toán học cuối nằm trong `long`. Khi cần kết quả chính xác độc lập thứ tự, dùng `BigInteger` hoặc chứng minh bounds của mọi partial sum.

### Đơn giá và số lượng

```java
long units = 3_000_000L;
long unitPriceCents = 10_000L;
long amountCents =
    Math.multiplyExact(units, unitPriceCents);
```

Không nhân `int * int` rồi **mới gán vào `long`**, vì phép nhân có thể tràn trước khi widen. Cả vòng lặp và Stream cần cùng chính sách bounds, đơn vị tiền và rejected branch khi dữ liệu sai.

### Không thay `long` bằng `double` cho tiền

`double` có sai số biểu diễn và có thể mất độ chính xác đối với số nguyên lớn. Khi cần decimal precision hoặc vượt `long`, dùng `BigDecimal` với scale/rounding policy, hoặc `BigInteger` cho các đơn vị tiền nguyên. Trong Stream, `map(BigDecimal::new).reduce(...)` có thể hợp lý hơn `mapToDouble(...).sum()`, dù tốn allocations hơn.

### Trung bình của nhóm

Nếu một nhóm có 1 event và nhóm khác có 9 event, lấy trung bình của **hai trung bình nhóm** là sai với trung bình trên 10 event. Khi gom partial results, giữ **`(count,sum)`**, hợp nhất theo trọng số rồi chia cuối; dù dùng `for` hay `Collectors.averagingLong`, không bỏ `count` khi báo cáo cần đối soát.

## 11. Null, dữ liệu không hợp lệ và chính sách lỗi

Một stream ngắn như:

```java
// KHÔNG mặc định là hành vi hợp lệ của bài toán:
// input.stream().filter(java.util.Objects::nonNull).toList();
```

có thể âm thầm bỏ record null trong khi nguồn yêu cầu **đếm, lưu nhánh lỗi và xử lý theo nguồn gốc**. Tương tự, vòng lặp `if (row == null) continue;` cũng có cùng nguy cơ — khác cú pháp không giải quyết nghĩa vụ.

### Tạo typed validation result trước khi xử lý

```java
record Validated<T>(T value, String errorCode) {
    boolean isValid() {
        return errorCode == null;
    }
}

Validated<String> validateSku(String raw) {
    if (raw == null || raw.isBlank()) {
        return new Validated<>(null, "MISSING_SKU");
    }
    return new Validated<>(raw.strip(), null);
}
```

Đây là **minh họa chữ ký method**, đặt trong một class hoặc viết thành `static` method khi dùng trong class demo; không phải mã standalone để copy trực tiếp vào top-level file. Một implementation production có thể dùng sealed result types `Accepted/Rejected` để tránh null nội bộ.

Khi đã có `Validated<T>`:

- Vòng lặp có thể `switch` hoặc `if` để chuyển accepted/rejected sang **hai collections**.
- Stream có thể `partitioningBy(Validated::isValid)` hoặc `teeing(filtering(valid,...),filtering(invalid,...),merger)`.
- Nếu rejected records phải lưu bền, **`List.copyOf(rejected)` chỉ là snapshot trong RAM**; phải lưu/ack theo contract.
- Nếu nguồn sai vĩnh viễn thì retry vô hạn không sửa được; nếu reference tạm thiếu thì có thể giữ pending/đợi, không gộp mọi exception thành reject.

### Ngoại lệ trong pipeline

Với vòng lặp, dễ thêm context:

```java
for (int i = 0; i < rows.size(); i++) {
    try {
        // validate and transform row i
    } catch (IllegalArgumentException badInput) {
        // record source position i và error code theo policy
    }
}
```

Stream cũng có thể `map` trả result type; nhưng nhét `try/catch` sâu trong nhiều lambda rồi bỏ context có thể khó debug hơn. Nếu chính sách là **fail-fast toàn chunk**, một exception trong `map` có thể hợp lý; nếu cần **thu thập toàn bộ lỗi**, hãy thiết kế output validation riêng trước phép tổng hợp.

## 12. Snapshot dữ liệu và quyền sở hữu mutable state

Đầu vào “nằm trong RAM” không chắc **ổn định suốt thời gian xử lý**. Nếu một thread khác tiếp tục thêm/xóa phần tử của `ArrayList` trong lúc loop hoặc stream đang duyệt, kết quả có thể không nhất quán hoặc gây exception. Không dựa vào `ConcurrentModificationException` để làm cơ chế điều phối hay bảo vệ dữ liệu.

```java
import java.util.ArrayList;
import java.util.List;

List<String> working = new ArrayList<>(List.of("e1", "e2"));
List<String> snapshot = List.copyOf(working);

working.add("e3");
if (!snapshot.equals(List.of("e1", "e2"))) {
    throw new AssertionError("Structure should be frozen");
}
```

`List.copyOf` **chụp cấu trúc**, không deep copy object bên trong. Nếu list chứa `MutableOrder`, sửa `amountCents` của cùng object sau khi copy vẫn làm cả vòng lặp và Stream nhìn thấy giá trị đổi. Trước khi chuyển stage, nên chuyển bản ghi thành **immutable record** và chụp collection.

### Những điều vòng lặp có thể làm tốt

Một vòng lặp dùng `HashMap` nội bộ:

```text
owner thread
  ├─ mutable Map<Key,Totals> working
  ├─ for mỗi event: validate, lookup, merge
  └─ sau khi xong: Map.copyOf(working) -> immutable output
```

Cách này tránh copy map mỗi lần xử lý event và cho phép xác định chính xác **khi nào công đoạn hoàn tất**. Với Stream, collector cũng có accumulator mutable nội bộ, nhưng không nên để lambda cập nhật một map **bên ngoài** được thread khác quan sát trước khi terminal hoàn tất.

### Thứ tự chuẩn hóa và xác định phiên bản

Nếu bước enrich dùng Catalog `R7`, một batch retry phải đọc lại đúng **reference snapshot** hoặc coi sự khác biệt là run/correction mới. Chỉ chọn vòng lặp hay Stream không tự pin Catalog. Bản báo cáo nên ghi `sourceSnapshotId`, `referenceSnapshotId`, `transformVersion`, units và output grain để có thể đối soát.

## 13. Java 17 hoàn chỉnh: hai cách viết cho cùng một pipeline

Ví dụ có thể lưu nguyên khối thành file **`LoopVsStreamPipelineDemo.java`** rồi biên dịch/chạy với Java 17. Bộ dữ liệu cố định có tám raw rows:

| Loại | Bản ghi | Cách xử lý |
|---|---|---|
| Hợp lệ | `e1..e5` | Năm giao dịch được đưa vào báo cáo |
| Replay | `e1` lặp lại cùng payload | Bỏ đúng một delivery lặp |
| Không hợp lệ | `bad` với `units=-1` | Ghi vào kết quả rejected trong RAM |
| Bị hủy | `e6` hợp lệ nhưng `cancelled=true` | Không đưa vào doanh thu |

Mục tiêu: tạo **4 nhóm** theo `(tenant,category,giờ UTC)`, **5 giao dịch đóng góp** và tổng doanh thu **5.300 cent**. Hai phương án thực thi cùng các bước xử lý sau khi một stage chung đã chuẩn hóa, kiểm business event identity và phân loại lỗi nguồn.

**Vì sao dùng stage chuẩn bị chung?** Để phép so sánh công bằng, hai cách nhận **chính xác cùng tập facts bất biến và cùng Catalog**. Việc lựa chọn vòng lặp hay Stream ở bước aggregation không nên bị lẫn với khác biệt policy của validator/dedup. Bài cũng nêu rõ mọi hàm trong demo mới chạy trong RAM, **không có commit/checkpoint bền**.

### 13.1. Mã độc lập

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class LoopVsStreamPipelineDemo {
    private LoopVsStreamPipelineDemo() {}

    record RawSale(
        String eventId, String tenantId, String sku,
        long units, long unitPriceCents,
        Instant eventTime, boolean cancelled
    ) {}

    record SourceBatch(
        String sourceSnapshotId, List<RawSale> rows
    ) {
        SourceBatch {
            Objects.requireNonNull(sourceSnapshotId);
            if (sourceSnapshotId.isBlank()) {
                throw new IllegalArgumentException("Blank snapshot");
            }
            rows = List.copyOf(rows);
        }
    }

    record ProductKey(String tenantId, String sku) {
        ProductKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Bad product key");
            }
        }
    }

    record EventKey(String tenantId, String eventId) {}

    record CanonicalSale(
        String eventId, ProductKey product,
        long amountCents, Instant eventTime,
        boolean cancelled
    ) {}

    record Catalog(
        String referenceSnapshotId,
        Map<ProductKey, String> categories
    ) {
        Catalog {
            Objects.requireNonNull(referenceSnapshotId);
            categories = Map.copyOf(categories);
        }
    }

    record Rejected(String eventId, String reason) {}

    record Prepared(
        String sourceSnapshotId,
        List<CanonicalSale> uniqueSales,
        List<Rejected> rejected,
        long replayCount
    ) {
        Prepared {
            uniqueSales = List.copyOf(uniqueSales);
            rejected = List.copyOf(rejected);
        }
    }

    record GroupKey(
        String tenantId, String category, Instant hourStart
    ) {}

    record Totals(long eventCount, long totalCents) {
        Totals plus(Totals other) {
            return new Totals(
                Math.addExact(eventCount, other.eventCount),
                Math.addExact(totalCents, other.totalCents)
            );
        }
    }

    record Enriched(CanonicalSale sale, String category) {
        GroupKey groupKey() {
            return new GroupKey(
                sale.product().tenantId(), category,
                sale.eventTime().truncatedTo(ChronoUnit.HOURS)
            );
        }
    }

    record Report(
        String sourceSnapshotId,
        String referenceSnapshotId,
        long inputCount,
        long uniqueValidCount,
        long replayCount,
        long rejectedCount,
        long includedCount,
        Map<GroupKey, Totals> groups
    ) {
        Report {
            groups = Map.copyOf(groups);
        }
    }

    static boolean valid(RawSale raw) {
        return raw != null
            && raw.eventId() != null
            && !raw.eventId().isBlank()
            && raw.tenantId() != null
            && !raw.tenantId().isBlank()
            && raw.sku() != null
            && !raw.sku().isBlank()
            && raw.eventTime() != null
            && raw.units() > 0
            && raw.unitPriceCents() >= 0;
    }

    static CanonicalSale normalize(RawSale raw) {
        if (!valid(raw)) {
            throw new IllegalArgumentException("Invalid sale");
        }
        ProductKey product = new ProductKey(
            raw.tenantId().strip(),
            raw.sku().strip().toUpperCase(Locale.ROOT)
        );
        return new CanonicalSale(
            raw.eventId(), product,
            Math.multiplyExact(
                raw.units(), raw.unitPriceCents()
            ),
            raw.eventTime(), raw.cancelled()
        );
    }

    static Prepared prepare(SourceBatch input) {
        Map<EventKey, CanonicalSale> unique =
            new LinkedHashMap<>();
        List<Rejected> rejected = new ArrayList<>();
        long replays = 0L;

        for (RawSale raw : input.rows()) {
            if (!valid(raw)) {
                rejected.add(new Rejected(
                    raw == null ? null : raw.eventId(),
                    "INVALID_RAW_SALE"
                ));
                continue;
            }
            // Có thể ném ArithmeticException nếu amount vượt long.
            CanonicalSale sale = normalize(raw);
            EventKey key = new EventKey(
                sale.product().tenantId(), sale.eventId()
            );
            CanonicalSale old = unique.putIfAbsent(key, sale);
            if (old != null) {
                if (!old.equals(sale)) {
                    throw new IllegalStateException(
                        "SAME_ID_DIFFERENT_PAYLOAD: " + key
                    );
                }
                replays = Math.addExact(replays, 1L);
            }
        }
        return new Prepared(
            input.sourceSnapshotId(),
            new ArrayList<>(unique.values()),
            rejected, replays
        );
    }

    static Enriched enrich(
            CanonicalSale sale, Catalog catalog) {
        String category =
            catalog.categories().get(sale.product());
        if (category == null) {
            throw new IllegalStateException(
                "MISSING_REFERENCE: " + sale.product()
            );
        }
        return new Enriched(sale, category);
    }

    // CÁCH A: Vòng lặp quản lý accumulator trực tiếp.
    static Report byLoop(Prepared prepared, Catalog catalog,
                         long inputCount) {
        Map<GroupKey, Totals> working = new HashMap<>();
        long included = 0L;

        for (CanonicalSale sale : prepared.uniqueSales()) {
            if (sale.cancelled()) {
                continue;
            }
            Enriched enriched = enrich(sale, catalog);
            working.merge(
                enriched.groupKey(),
                new Totals(1L, sale.amountCents()),
                Totals::plus
            );
            included = Math.addExact(included, 1L);
        }
        return new Report(
            prepared.sourceSnapshotId(),
            catalog.referenceSnapshotId(),
            inputCount,
            prepared.uniqueSales().size(),
            prepared.replayCount(),
            prepared.rejected().size(),
            included,
            working
        );
    }

    // CÁCH B: filter/map/toList rồi collector group.
    static Report byStream(Prepared prepared, Catalog catalog,
                           long inputCount) {
        List<Enriched> included = prepared.uniqueSales()
            .stream()
            .filter(sale -> !sale.cancelled())
            .map(sale -> enrich(sale, catalog))
            .toList();

        Map<GroupKey, Totals> grouped = included.stream()
            .collect(Collectors.toMap(
                Enriched::groupKey,
                e -> new Totals(1L, e.sale().amountCents()),
                Totals::plus
            ));

        return new Report(
            prepared.sourceSnapshotId(),
            catalog.referenceSnapshotId(),
            inputCount,
            prepared.uniqueSales().size(),
            prepared.replayCount(),
            prepared.rejected().size(),
            included.size(),
            grouped
        );
    }

    public static void main(String[] args) {
        Instant ten = Instant.parse(
            "2026-11-28T10:10:00Z"
        );
        Instant eleven = Instant.parse(
            "2026-11-28T11:10:00Z"
        );
        RawSale first = new RawSale(
            "e1", "T1", " sku-a ", 2L, 500L, ten, false
        );
        SourceBatch input = new SourceBatch(
            "snapshot-S1",
            List.of(
                first,
                new RawSale("e2", "T1", "SKU-B",
                            1L, 2500L,
                            ten.plusSeconds(600), false),
                new RawSale("e3", "T2", "SKU-A",
                            3L, 300L,
                            ten.plusSeconds(1200), false),
                new RawSale("e4", "T1", "SKU-A",
                            1L, 500L, eleven, false),
                new RawSale("e5", "T1", "SKU-B",
                            4L, 100L,
                            ten.plusSeconds(2400), false),
                first, // Retry cùng eventId và payload.
                new RawSale("bad", "T1", "SKU-Z",
                            -1L, 100L, ten, false),
                new RawSale("e6", "T1", "SKU-A",
                            1L, 999L, ten, true)
            )
        );

        Catalog catalog = new Catalog(
            "catalog-R7",
            Map.of(
                new ProductKey("T1", "SKU-A"), "BOOK",
                new ProductKey("T1", "SKU-B"), "OFFICE",
                new ProductKey("T2", "SKU-A"), "DEVICE"
            )
        );

        Prepared prepared = prepare(input);
        Report loop = byLoop(
            prepared, catalog, input.rows().size()
        );
        Report stream = byStream(
            prepared, catalog, input.rows().size()
        );

        Instant hour10 =
            ten.truncatedTo(ChronoUnit.HOURS);
        Instant hour11 =
            eleven.truncatedTo(ChronoUnit.HOURS);

        if (!loop.equals(stream)
                || stream.inputCount() != 8L
                || stream.uniqueValidCount() != 6L
                || stream.replayCount() != 1L
                || stream.rejectedCount() != 1L
                || stream.includedCount() != 5L
                || stream.groups().size() != 4
                || !new Totals(1, 1000).equals(
                    stream.groups().get(
                        new GroupKey("T1", "BOOK", hour10)
                    ))
                || !new Totals(1, 500).equals(
                    stream.groups().get(
                        new GroupKey("T1", "BOOK", hour11)
                    ))
                || !new Totals(2, 2900).equals(
                    stream.groups().get(
                        new GroupKey("T1", "OFFICE", hour10)
                    ))
                || !new Totals(1, 900).equals(
                    stream.groups().get(
                        new GroupKey("T2", "DEVICE", hour10)
                    ))) {
            throw new AssertionError(
                "Loop and Stream disagree on data contract"
            );
        }

        long sum = 0L;
        long count = 0L;
        for (Totals group : stream.groups().values()) {
            sum = Math.addExact(sum, group.totalCents());
            count = Math.addExact(count, group.eventCount());
        }
        if (sum != 5300L || count != 5L) {
            throw new AssertionError(
                "Final group reconciliation failed"
            );
        }

        // Cùng snapshot/ref/version -> cùng computed values.
        if (!stream.equals(
                byStream(prepared, catalog, input.rows().size())
            )) {
            throw new AssertionError("Replay changed computation");
        }
        System.out.println(
            "PASS: loop == stream; 8 input, 5 included, 5300 cents"
        );
    }
}
```

### 13.2. Đối chiếu kết quả theo hợp đồng

| Metric | Giá trị mong đợi | Ý nghĩa |
|---|---:|---|
| Input deliveries | 8 | Số raw rows trong snapshot |
| Rejected rows | 1 | `units=-1`; hiện mới lưu danh sách trong RAM |
| Replay deliveries | 1 | `e1` cùng key/payload |
| Unique valid events | 6 | Bao gồm một event `cancelled` |
| Included events | 5 | Chỉ các bản không bị hủy |
| Số nhóm | 4 | Tách tenant, category và giờ |
| T1/BOOK 10h | 1 event, 1000 cent | Không nhận e6 đã hủy |
| T1/BOOK 11h | 1 event, 500 cent | Không gộp hai giờ |
| T1/OFFICE 10h | 2 events, 2900 cent | Hai SKU-B khác event ID |
| T2/DEVICE 10h | 1 event, 900 cent | Không join chéo T1 |
| Tổng | 5 events, 5300 cent | Đối soát từ bốn nhóm |

**Điều chương trình chứng minh:** trên cùng tập `CanonicalSale` bất biến, cùng Catalog snapshot, cùng phép lọc và phép cộng số nguyên kiểm overflow, **vòng lặp và Stream tạo cùng value output**. `Report` giữ provenance nguồn/catalog và một `Map.copyOf` của các `Totals` immutable.

**Điều chương trình chưa chứng minh:** không có DB/broker, commit marker, checkpoint, streaming watermark, recovery across process, outbox hay bảo vệ business event ID qua nhiều batch. `replayCount` trong RAM chỉ cho biết duplicate **trong snapshot hiện tại**. Một output được tính giống nhau sau restart vẫn có thể bị ghi **hai lần** nếu sink không idempotent.

### 13.3. So sánh hai cách triển khai trong mã

| Chi tiết | `byLoop` | `byStream` |
|---|---|---|
| Duyệt facts | Một vòng `for` | Một `filter/map/toList` rồi `collect` |
| Collection trung gian | Không tạo enriched list | Có `List<Enriched>` |
| Mutable state | `HashMap` riêng và `included` counter | Collector có map accumulator mutable nội bộ |
| Thoát/lọc | `continue` | `filter` |
| Làm giàu | Gọi `enrich` trực tiếp | `map(sale -> enrich(...))` |
| Nhóm và tổng | `working.merge` | `Collectors.toMap` |
| Output | `Report` đóng băng map | `Report` đóng băng map |
| Test | `Report.equals` với stream | `Report.equals` với loop |

Với tập dữ liệu lớn hơn, phiên bản Stream có thể **không cần enriched list trung gian** bằng cách viết `.filter(...).map(...).collect(Collectors.toMap(...))` trực tiếp. Điều này có thể giảm peak memory. Việc có trung gian trong ví dụ là để dễ quan sát và minh họa **chi phí materialization**, không phải quy tắc mọi Stream đều tạo nhiều list.

## 14. Tránh tạo collection trung gian khi không cần

Một ưu điểm của Stream API là các intermediate operations `filter/map` thường **lazy và được phối hợp** khi terminal operation tiêu thụ, nên chuỗi phép biến đổi không nhất thiết tạo nhiều list:

```java
Map<GroupKey, Totals> direct = prepared.uniqueSales()
    .stream()
    .filter(sale -> !sale.cancelled())
    .map(sale -> enrich(sale, catalog))
    .collect(Collectors.toMap(
        Enriched::groupKey,
        enriched -> new Totals(
            1L, enriched.sale().amountCents()
        ),
        Totals::plus
    ));
```

Trong đoạn này, `map` tạo các object `Enriched` khi xử lý, nhưng không có `List<Enriched>` trung gian. Collector vẫn cần một map có kích thước tỷ lệ với số nhóm.

### Các thao tác có thể phải giữ dữ liệu

| Thao tác | Trạng thái/bộ nhớ thường cần | Điều cần kiểm |
|---|---|---|
| `filter`/`map` thuần | Có thể xử lý từng phần tử, không materialize cả list | Mapper có tạo object lớn không? |
| `limit(n)` | Short-circuit khi đủ n trong điều kiện thích hợp | Có đúng vị trí trước/sau sort không? |
| `sorted` | Cần sắp thứ tự, thường giữ buffer phần tử | Chi phí O(n log n) và heap |
| `distinct` | Cần thông tin các giá trị đã thấy | Cardinality, equality và memory |
| `toList` | Materialize tất cả phần tử đầu ra | Không phù hợp nguồn rất lớn |
| `groupingBy` | State cho từng group/key | Hot key, key cardinality |
| `toMap` | Map cho mỗi key | Collision policy và giá trị mutable |
| `collect(toSet())` | Set các giá trị duy nhất | Có đang mất multiplicity hợp lệ? |
| `parallel` | Thêm task/buffer/combiner | Không mặc định ít bộ nhớ hơn |

**Không kết luận Stream là không tốn bộ nhớ chỉ vì `map/filter` lazy.** Một terminal `toList` hoặc collector `groupingBy` có thể giữ gần toàn bộ dữ liệu đến cuối.

### Khi vòng lặp có lợi

Một vòng `for` duy nhất có thể lọc, join và aggregate vào một `HashMap` cục bộ mà không tạo list enriched. Khi cần kiểm chi tiết từng nhánh lỗi và tối ưu hot path, cấu trúc này có thể rất rõ. Nhưng nếu code bắt đầu chứa nhiều biến mutable có thể thay đổi từ xa hoặc hàng chục nhánh logic xen kẽ, hãy tách thành **các hàm thuần** để giữ readability; không biến “tối ưu một pass” thành một phương thức khổng lồ khó kiểm chứng.

## 15. Primitive Streams, boxing và dữ liệu số

`Stream<Long>` và `LongStream` khác nhau ở wrapper object `Long` so với `long`. Khi tính các phép số học thuần, chuyển sang `mapToLong` có thể giảm overhead boxing:

```java
import java.util.List;

List<Long> amounts = List.of(100L, 200L, 300L);

long total = amounts.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);
```

Với một `List<Payment>`, có thể lấy trường số mà không tạo `List<Long>`:

```java
long totalFromRecords = payments.stream()
    .mapToLong(Payment::amountCents)
    .reduce(0L, Math::addExact);
```

Đoạn trên là ví dụ khi `Payment` có phương thức `amountCents()`. Một vòng lặp cũng tránh boxing khi giữ biến `long total` và cập nhật bằng `Math.addExact`. Không được suy rằng Stream luôn nhanh hơn/nhẹ hơn vòng lặp chỉ vì `mapToLong`.

### Đừng mất ngữ nghĩa khi chuyển sang primitive

Chuyển một `Stream<Payment>` thành `LongStream` làm mất `tenantId, eventId, sourcePosition` trong các phần tử tiếp theo. Nếu cần dedup, join, grouping hoặc output version theo entity, phải thực hiện trước khi chỉ còn dãy số hoặc giữ quan hệ key/value bằng record riêng.

### Array và indexing

Với một `int[]` hoặc `long[]`, vòng `for (int i=0;...)` cho phép kiểm trực tiếp vị trí và dữ liệu. `Arrays.stream(int[])` hoặc `IntStream.range(0,n)` phù hợp khi muốn reduce số hoặc tạo sequence:

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] values = {2, 4, 6, 8};
long loopTotal = 0L;
for (int value : values) {
    loopTotal = Math.addExact(loopTotal, value);
}
long streamTotal = Arrays.stream(values)
    .asLongStream().reduce(0L, Math::addExact);

int[] indexesWithValueAtLeast6 =
    IntStream.range(0, values.length)
        .filter(i -> values[i] >= 6)
        .toArray();

if (loopTotal != 20L || streamTotal != 20L
        || !Arrays.equals(
            indexesWithValueAtLeast6,
            new int[]{2,3}
        )) {
    throw new AssertionError("Wrong primitive results");
}
```

**Lưu ý:** `IntStream.range` duyệt chỉ số, `Arrays.stream` duyệt giá trị. Không dùng `rangeClosed(0,values.length)` vì index cuối vượt mảng. Với offset nguồn `long`, phải dùng kiểu `long`/`LongStream` và giữ một snapshot/range contract rõ.

## 16. Phân tích chi phí và chọn trường hợp cần đo

Từ góc nhìn thuật toán, vòng lặp và Stream thường đều có:

- Duyệt/biến đổi từng record một lần: O(n).
- Lookup bằng `HashMap` trung bình kỳ vọng O(1) mỗi record, nhưng phụ thuộc hash/collision/load.
- Nhóm theo khóa: tổng chi phí kỳ vọng O(n), bộ nhớ O(g) với g là số group.
- Sắp xếp toàn bộ: O(n log n) so sánh và vùng nhớ tùy implementation.
- Dedupe dùng set/map: bộ nhớ O(u) với u là số unique keys.
- Join N:M: output có thể tăng theo số matches; không còn giới hạn O(n) nếu fan-out lớn.

**Cùng độ phức tạp không có nghĩa cùng tốc độ.** Chi phí thực có thể khác do cấp phát lambda/object, khả năng JIT inline, locality/cache, GC, collector/combiner, boxing, memory bandwidth và latency của các phép tra cứu.

### Đừng đo sai bài toán

Một microbenchmark:

```java
long start = System.nanoTime();
long sum = values.stream().mapToLong(x -> x).sum();
long elapsed = System.nanoTime() - start;
```

**chưa đủ để kết luận** Stream hay vòng lặp nhanh hơn. Một phép đo đơn lẻ dễ bị nhiễu bởi JIT warmup, GC, CPU frequency scaling, dead-code elimination và dữ liệu không đại diện. Nếu compiler thấy kết quả không được dùng, một số phép tính có thể bị tối ưu; nếu vòng lặp bị chạy hàng triệu lần trong cùng JVM nóng còn Stream mới chạy một lần, so sánh không công bằng.

### Quy trình benchmark đáng tin hơn

1. Dùng **cùng input snapshot** và **cùng kết quả xác minh được** cho hai implementation.
2. Tách số đo **normalize, join, aggregate** hoặc đo end-to-end theo mục tiêu rõ.
3. Tạo dữ liệu thực tế về số keys, tỷ lệ rejected, fan-out và string lengths.
4. Warmup đủ trước các lần đo chính; tránh gộp việc load data vào một phương án.
5. Với microbenchmark Java, ưu tiên framework như **JMH** và blackhole/consumer đúng cách để giảm lỗi đo lường.
6. Đo nhiều lần: throughput, latency distribution, allocation rate, GC và peak heap.
7. Đo cả **cold/restart** nếu nhiệm vụ có SLA khởi động ngắn, không chỉ steady-state.
8. Khi hệ có I/O, đo **thông lượng output đã commit** chứ không chỉ `sum` trong heap.
9. Giữ JDK version, hardware, heap/GC settings và concurrency tương ứng.
10. Chỉ tối ưu nếu chênh lệch có ý nghĩa và không làm giảm tính đúng/bảo trì.

Không cần tự động chuyển hết code sang vòng lặp chỉ vì một benchmark đơn giản cho thấy nhanh hơn vài phần trăm; cũng không kết luận Stream “miễn phí” vì JIT có thể inline các lambda. Hiệu năng cần được đánh giá trên **workload cụ thể**.

### Một mẫu bảng kết quả benchmark cần ghi

| Trường hợp | Điều kiện | Điều phải kiểm cùng số đo |
|---|---|---|
| 10.000 rows, 50 group keys | Group nhỏ, input vừa | Output count/sum tương đương |
| 500.000 rows, 450.000 keys | High cardinality | Peak heap/GC và group key đúng |
| 200.000 rows, một hot key | Key skew | CPU, memory, long-tail và overflow |
| 100.000 rows, join N:M fan-out 10 | Output lớn hơn input | Allocation và cardinality |
| 50.000 rows, 30% rejected | Validation nhiều nhánh | Rejected count và logging overhead |
| 100.000 rows, sorted Top-20 | Chỉ cần k nhỏ | `sorted().limit` vs bounded heap |

Đây là **các kịch bản thử nghiệm**, không phải số đo hiệu năng được báo trước; không được bịa tốc độ hoặc sử dụng chúng như chứng minh một công cụ thắng.

## 17. `parallelStream`: chỉ dùng sau khi xác minh phép tính song song an toàn

`collection.parallelStream()` hoặc `stream.parallel()` cho phép thực thi một số công đoạn **song song trong một JVM**; nó không cung cấp checkpoint, distributed ownership, broker offsets hoặc bảo đảm exactly-once.

```java
import java.util.List;

List<Long> numbers = List.of(100L, 200L, 300L, 400L);
long parallelTotal = numbers.parallelStream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);

if (parallelTotal != 1000L) {
    throw new AssertionError("Wrong parallel result");
}
```

Đây là phép cộng số nguyên chính xác nếu tổng/partial sums nằm trong bounds. Khi dữ liệu có số cực lớn trái dấu, reduction song song `Math.addExact` có thể báo overflow ở một partial sum dù tổng cuối vẫn nằm trong `long`; dùng `BigInteger` khi cần bảo đảm độc lập thứ tự.

### Không dùng shared mutable map trong `parallel().forEach`

```java
// KHÔNG LÀM: HashMap không đồng bộ, race + data loss.
// Map<GroupKey, Totals> shared = new HashMap<>();
// rows.parallelStream().forEach(row -> shared.merge(...));
```

Stream collector `groupingBy` hoặc `toMap` có thể quản lý accumulator/combiner hợp lý cho parallel stream. Nếu muốn đồng bộ theo key, `groupingByConcurrent` có hợp đồng riêng và không mặc nhiên giữ encounter order; cần kiểm collector characteristics, data skew và semantics. Không “chữa” bằng cách bọc một `synchronized` toàn cục quanh mọi event rồi mong parallel sẽ nhanh hơn.

### Tác dụng phụ bên ngoài không được song song hóa tùy tiện

Nếu mỗi lambda gọi HTTP/DB, `parallelStream` không đảm bảo số remote operations tối đa, deadline, idempotency, retry budget, transaction ordering hoặc xử lý outcome không rõ. Đây thường là bài toán **bounded asynchronous I/O** với semaphore/executor/queue và source backpressure, không phải chỉ thay `stream()` bằng `parallelStream()`.

### Thử parallel phải tính tới thứ tự

Với ordered stream, các collector có thể giữ encounter order khi contract yêu cầu; nhưng `forEach` trong parallel không giữ thứ tự thực thi. Nếu cần một **output report có thứ tự canonical**, hãy sort theo khóa/tie-break rõ hoặc chọn collector giữ encounter order phù hợp. Đừng dựa vào lịch chạy thread.

## 18. Khi nào vòng lặp tốt hơn một collector quá phức tạp?

Hãy xét một công đoạn cần **đếm accepted, đếm rejected theo reason, cộng tiền từng tenant, giữ lần lỗi đầu tiên, và tạo danh sách source positions để retry**. Có thể ghép nhiều `teeing(groupingBy(...),partitioningBy(...))` vào một cây collector, nhưng kiểu generic và state/merger sẽ khó đọc.

Một vòng lặp rõ:

```java
Map<String, Long> rejectedByCode = new HashMap<>();
Map<String, Long> acceptedCents = new HashMap<>();
List<Long> retryOffsets = new ArrayList<>();

for (Decision decision : decisions) {
    if (decision.isReject()) {
        rejectedByCode.merge(
            decision.errorCode(), 1L, Math::addExact
        );
        continue;
    }
    if (decision.isRetryable()) {
        retryOffsets.add(decision.sourceOffset());
        continue;
    }
    acceptedCents.merge(
        decision.tenantId(),
        decision.amountCents(),
        Math::addExact
    );
}
```

Đoạn trên là **pseudocode Java trong ngữ cảnh `Decision` đã được định nghĩa** với các accessor tương ứng. Nó làm rõ **ba nhánh loại trừ lẫn nhau**; khi tạo implementation thật, cần lưu rejected/retryable theo giao thức bền nếu bắt buộc, và tránh để `null` trong các map/objects nếu không được phép.

### Khi Stream tốt hơn vòng lặp dài

Nếu xử lý chỉ là:

```text
valid canonical orders
  -> filter cancelled=false
  -> map enrich
  -> collect totals by group
```

thì một Stream pipeline với 3-4 bước thường trực quan hơn vòng lặp có nhiều biến tạm. Nếu predicate/mapper được đặt thành **hàm có tên** và thuần, test có thể kiểm từng bước. Không cần một custom collector nếu `groupingBy` hoặc `toMap` đã diễn đạt đúng nghiệp vụ.

**Ngưỡng lựa chọn không phải số lượng thao tác**, mà là độ phức tạp **của trạng thái và mối quan hệ giữa các nhánh**. Một cây collector khó giải thích là tín hiệu để chuyển về vòng lặp/accumulator riêng, hoặc tách pipeline thành các stage nhỏ có hợp đồng rõ.

## 19. Giới hạn RAM, chunking và thời điểm materialize

Ngay cả khi dữ liệu **vừa bộ nhớ**, pipeline cần có **giới hạn batch size và concurrency**. Một `List` 200.000 phần tử với 1.000 group khác một `List` 200.000 phần tử với 200.000 group; số lượng map entries, strings, lists và references có thể chiếm phần lớn heap.

### Một pipeline dùng vòng lặp

```text
input List<CanonicalSale> (~n records)
    |
    | for sale in input
    v
local Map<GroupKey,Totals> (~g groups)
    |
    v
Map.copyOf + output snapshot
```

Nó vẫn giữ input và map, nhưng không bắt buộc giữ enriched list trung gian. Một Stream có `filter/map/collect` trực tiếp cũng có mô hình tương tự:

```text
input List<CanonicalSale> (~n records)
    |
  lazy filter/map
    |
    v
collector Map<GroupKey,Totals> (~g groups)
    |
    v
Map.copyOf + output snapshot
```

Tuy nhiên, nếu thêm `.toList().stream()` giữa hai bước, một `List` trung gian ~k phần tử có thể được giữ trong lúc aggregate; làm vậy **khi cần một snapshot rõ/kiểm thử stage** thì hợp lý, nhưng không miễn phí.

### Một batch lớn chia thành chunks

```text
Source immutable snapshot S1
  -> chunk [0,10_000) -> loop/Stream -> committed partial P0
  -> chunk [10_000,20_000) -> loop/Stream -> committed partial P1
  -> chunk [20_000,30_000) -> loop/Stream -> committed partial P2
  -> merge P0/P1/P2 each once -> result
```

Chunk giúp giới hạn working set và phạm vi retry. Nhưng khi **merge partial summaries**, phải giữ `(runId,chunkId,sourceSnapshot,transformVersion)` và nhận biết replay. Một partial đã commit có thể được gửi lại nếu worker crash sau commit nhưng trước checkpoint.

### Một con số memory là chưa đủ

Hãy đặt nhiều quota nếu cần:

- `maxBatchRows` và `maxBatchBytes`.
- `maxGroupKeys` hoặc `maxMapBytes`.
- `maxJoinMatchesPerFact` để tránh fan-out vượt ngưỡng.
- `maxConcurrentChunks`/`maxInFlightSinkWrites`.
- `maxQueuedBytes` và `maxRetryAge`.
- Retention của staging/output snapshots và dedup markers.

Nếu vượt quota, dùng **bounded backpressure, spill/chunk/reject an toàn** theo hợp đồng. Không tự `clear` một map pending join/window chỉ để giảm RAM nếu các event ấy còn nghĩa vụ nghiệp vụ.

## 20. Batch processing: công cụ tính toán không phải giao thức commit

Trong batch, cả vòng lặp và Stream thường thao tác trên một nguồn hữu hạn. Điều quan trọng là **input snapshot cố định** và output **được công bố sau khi hoàn tất**.

```text
Read immutable input snapshot S1
    |
    v
Normalize/filter/join/aggregate
    |  (vòng lặp hoặc Stream trong worker)
    v
Staging artifact + checksum/manifest
    |
    v
Sink commit/active pointer
    |
    v
Checkpoint/progress confirmed
```

Nếu code gọi `list.stream().collect(...)` xong, kết quả mới chỉ nằm trong RAM. Nó chưa được ghi bền vào DB hay file. Ngược lại, `for` ghi database từng row trong thân vòng lặp có thể tạo **partial side effects** nếu hỏng giữa chừng; điều này không tốt hơn chỉ vì sử dụng vòng lặp.

### Ba thời điểm khác nhau

| Mốc | Có nghĩa gì? | Có thể checkpoint nguồn chưa? |
|---|---|---|
| Tính xong trong RAM | Đã tạo Map/List kết quả | Chưa, nếu output còn nghĩa vụ ghi bền |
| Artifact/output đã commit | Sink đã ghi và có evidence theo contract | Có thể, theo consistency design |
| Source progress đã commit | Offset/range đã ghi bền | Phải phản ánh phần output hoặc nhánh lỗi đã giải quyết |

Một nguyên tắc phục hồi phổ biến: **sink commit trước checkpoint**, và sink phải xử lý replay lũy đẳng nếu crash giữa hai bước. Nếu output và progress nằm trong cùng DB, có thể commit chúng **trong một transaction** khi thiết kế phù hợp. Không quy thuộc các bảo đảm này cho `for` hay `Stream.collect`.

### Output nhiều file

Nếu batch xuất 20 part, một stream đã xử lý hết input không có nghĩa 20 part đều sẵn sàng. Cần staging + manifest/commit marker và reader chỉ đọc **snapshot hoàn chỉnh**. Nếu hai run cùng xuất một dataset, dùng versioned output và conditional publish để tránh “last finisher overwrites” — không liên quan việc nội bộ run tính bằng vòng lặp hay Stream.

## 21. Incremental/CDC: nguồn có thay đổi và event đến trễ

Incremental processing không chỉ là “mỗi lần chạy một List nhỏ”. Một lô tiếp theo có thể chứa:

- Event mới chưa từng thấy.
- Replay của event đã xử lý trước đó.
- Sửa đổi entity với revision mới.
- Revision cũ đến muộn.
- DELETE/tombstone.
- Một event làm **đổi group** từ BOOK sang MEDIA.

```java
record EntityChange(
    String entityId, long revision,
    String category, long amountCents, boolean deleted
) {}
```

Với bản ghi `entityId=O9` có revision 7 rồi sau đó revision 6, cả hai cách viết đều phải kiểm **version guard** để không ghi lùi state. Nếu có DELETE revision 7, UPSERT revision 6 không được làm entity hồi sinh. Chỉ áp dụng `stream().map(...).toList()` trên lô hiện tại không cung cấp state của các lô trước.

### Sửa group không chỉ cộng after-image

Ví dụ `O9` từ `BOOK,1000` đổi thành `MEDIA,1500`:

```text
before-image: BOOK  +1000
after-image : MEDIA +1500
transition:  BOOK  -1000; MEDIA +1500
             entity revision = new revision
```

Nếu đơn thuần gọi `groupingBy(...,summingLong(...))` trên các after-image rồi cộng vào total cũ, có thể **đếm cả giá trị cũ**. Nếu vòng lặp trừ BOOK rồi crash trước khi cộng MEDIA, có thể tạm thiếu kết quả. Cần atomic state transition hoặc effect ledger idempotent, snapshot và checkpoint theo consistency boundary.

### Khi nào chọn vòng lặp trong CDC?

Với logic chuyển trạng thái nhiều bước, cần kiểm:

1. `oldRevision` và event ID.
2. Trạng thái deleted/tombstone.
3. Before-image hoặc snapshot khi cần retraction.
4. New contribution.
5. Outbox/output intent và checkpoint.

một vòng lặp với hàm `applyChange` có **state owner rõ ràng** thường dễ theo dõi hơn một chuỗi `map/peek/reduce` có side effect ẩn. Tuy vậy, có thể dùng Stream để **chuẩn hóa một micro-batch bất biến** trước bước state transition. Kết hợp hai kiểu ở đúng nơi là hợp lệ.

## 22. Event-time và streaming: Java Stream API không có watermark

Một lô 1.000 event trong RAM có thể được nhóm theo `Instant` bằng cả vòng lặp và Stream. Nhưng một hệ streaming thực tế cần biết **khi nào window được trigger, kết thúc và sửa khi event muộn**.

```text
Window [10:00,10:05)
  e1 at 10:01 -> +1000
  e2 at 10:04 -> +2000
watermark 10:05 -> emit INITIAL v1 (2 events, 3000)
late e3 at 10:03 -> +500 (còn allowed lateness)
watermark 10:06 -> emit UPDATE v2 (3 events, 3500)
watermark 10:07 -> emit FINAL v3 (3 events, 3500)
```

Một lần `collect` trên các event đã có chỉ tính **trạng thái tại thời điểm đọc nguồn**. Nó không tự duy trì state qua các lần gọi, đặt timer, tạo watermark, giữ pending join hoặc phát retraction. Một vòng lặp chạy liên tục cũng **không tự** làm các việc ấy nếu thiếu protocol.

### Snapshot kết quả không được bị mutate

Output `v1=(2,3000)` phải giữ nguyên sau khi keyed state tiến tới `v2=(3,3500)`. Có thể dùng immutable record `WindowResult`:

```java
record WindowResult(
    long resultVersion, long count,
    long cents, boolean finalResult
) {}
```

Trong operator, dùng mutable state có owner để xử lý event, tạo **new immutable result** tại mỗi trigger; sink dùng `(tenant,group,windowStart,windowEnd,resultVersion)` hoặc versioned UPSERT theo hợp đồng. Không cộng `3000+3500+3500` rồi nói doanh thu window là 10.000: đó là ba **phiên bản kết quả** chứ không phải ba sự kiện đóng góp mới.

### Late-event policy

Với allowed lateness, phải giữ state cần thiết đến đúng thời hạn event-time. Event quá hạn có thể được đưa vào late side output, quarantine hoặc backfill/reconciliation. Vòng lặp `if (eventTime < now) continue` hoặc Stream `filter(e -> e.time().isAfter(Instant.now()))` **không phải** định nghĩa watermark/late policy chuẩn và có thể bỏ data tùy lịch chạy.

## 23. Phân tán: local for/Stream chỉ là một phần của hệ thống

Trong distributed processing, các worker thường xử lý **partition hoặc chunk**:

```text
Source snapshot S1
    |
  partition P0 -> Worker A (for/Stream) -> partial A
  partition P1 -> Worker B (for/Stream) -> partial B
  partition P2 -> Worker C (for/Stream) -> partial C
                                         |
                                         v
                               verify commit receipts
                                         |
                                         v
                              merge each partial once
                                         |
                                         v
                                    publish output
```

**Không cần một công cụ duy nhất cho mọi nơi.** Worker A có thể dùng `for`, B dùng Stream; nếu cùng snapshot, cùng transform và merge contract, đầu ra phải đối soát được. Những bảo đảm cấp cluster cần thiết:

- Partition ownership/lease/fencing để worker cũ không ghi sau rebalance.
- Stable source snapshot, offset range và transform/reference version.
- Checkpoint/commit receipts để nhận diện partial đã hoàn tất.
- Exactly-once *effect* hoặc idempotent sink trong phạm vi được cam kết.
- Bounded in-flight jobs, queue bytes và điều tiết khi downstream chậm.
- Recovery khi timeout không rõ commit, không tự coi timeout là rollback.

### Cùng một chunk được tính lại

```text
Worker A: chunk C1 -> partial(sum=500) -> sink COMMIT
                              |
                         mất ACK
                              |
Worker B: chunk C1 -> partial(sum=500) -> retry send
```

Nếu reducer cộng cả hai partial, tổng sai dù **cả A và B đều tính chính xác** bằng bất kỳ cú pháp nào. Phải có `(runId,chunkId,sourceSnapshot,transformVersion)` hoặc stable business effect key và kiểm same-key/same-payload khi merge. Khi same key nhưng payload khác, cần conflict/reconciliation chứ không blind overwrite.

### Thứ tự chunk được xác nhận

Chunk `[0,100)` và `[200,300)` đã commit, còn `[100,200)` chưa: không nâng **contiguous confirmed frontier** qua `100`. Một `LongStream.range` tạo đủ số chunk chỉ có nghĩa **đã sinh định nghĩa chunk**, không chứng minh chúng đã hoàn tất. Tiến độ phải dựa trên evidence từ sink hoặc các nhánh lỗi bắt buộc.

## 24. Ma trận quyết định nhanh theo tình huống

| Tình huống cụ thể | Lựa chọn bắt đầu | Vì sao? | Khi nào đổi hướng? |
|---|---|---|---|
| Chuẩn hóa chuỗi rồi lọc mã hợp lệ | `stream().map().filter().toList()` | Phép biến đổi thuần, rõ ý định | Nếu cần báo nhiều lỗi/nhánh |
| Tìm phần tử lỗi đầu tiên | `for + break` hoặc `findFirst` | Thoát sớm, không duyệt hết | Nếu cần tất cả lỗi thì collect đầy đủ |
| Tính tổng một cột `long` | `mapToLong().reduce(Math::addExact)` | Không cần list wrapper | Khi cần `BigInteger`/decimal |
| Group count/sum theo khóa | `Map.merge` hoặc `toMap` | Một map accumulator nhỏ | Khi cần nhiều metric, `groupingBy/teeing` |
| Join N:1 theo map tra cứu | `for` hoặc `stream().map(enrich)` | Hai cách có lookup giống nhau | Nếu fan-out hoặc error routing phức tạp |
| Khử trùng với payload conflict | `LinkedHashMap`/`toMap` merge | Cần cùng key cùng content | Khi state phải bền qua nhiều batch |
| Chia accepted/rejected theo nhiều mã lỗi | `for` với typed result | Phân nhánh/audit dễ quan sát | `partitioningBy` khi chỉ hai nhánh rõ |
| Sorted report toàn bộ | `List.sort` hoặc `stream().sorted()` | Comparator dùng chung | Chỉ Top-K lớn thì bounded heap |
| Chọn Top-10 trong 1 triệu records | `PriorityQueue` bounded | Giảm việc sort toàn bộ | Nếu n nhỏ, `sorted().limit` dễ đọc hơn |
| Cập nhật keyed state qua CDC | `for`/single-owner state function | Revision, tombstone, before/after | Stream cho preprocessing thuần |
| Mỗi micro-batch 10.000 events | Chia stage rõ; loop/Stream đều được | Batch hữu hạn, dễ test tương đương | Khi bộ nhớ/throughput không đạt |
| Một triệu HTTP requests async | **Không dùng unbounded `parallelStream`** | Cần bounded concurrency/backpressure | Dùng queue/executor/async protocol |
| Aggregation phân tán | Local loop/Stream + durable merge | Cluster semantics nằm ngoài Java Stream | Chọn framework theo state/checkpoint |
| Dòng dữ liệu có window/late events | Runtime event-time + keyed state | Watermark, timer, retraction | Dùng Stream cho phép tính trong stage |

**Không phải bảng “chân lý hiệu năng”.** Đây là các lựa chọn khởi đầu dựa vào độ rõ của code và hợp đồng. Khi dữ liệu có cardinality/size khác, khi đặt yêu cầu latency chặt hoặc khi runtime/JDK thay đổi, cần benchmark và kiểm chứng lại.

### Ba câu hỏi giúp chọn nhanh

1. **“Đang biến đổi dữ liệu hay điều phối trạng thái?”** Biến đổi thuần thường hợp Stream; state machine nhiều bước thường hợp vòng lặp/hàm rõ.
2. **“Có phải giữ nhiều kết quả trung gian không?”** Nếu chỉ cần một map aggregate, hãy tránh `toList` thừa trong cả hai cách.
3. **“Đầu ra có thể phát lại hay bị trộn phiên bản không?”** Nếu có, thiết kế snapshot/version/commit trước; không chọn công cụ chỉ dựa vào code đẹp.

## 25. Ma trận kiểm thử hai implementation

Kiểm thử so sánh `for` và Stream nên chạy **trên cùng snapshot** và đối chiếu **ý nghĩa dữ liệu**, không chỉ kiểm hai collection có kích thước bằng nhau. Đặc biệt, nên thử các trường hợp mà code trông tương đương nhưng khác do thứ tự, collector, null hoặc lỗi overflow.

| Ca kiểm thử | Đầu vào / fault injection | Kết quả mong đợi |
|---|---|---|
| Tập rỗng | `List.of()` | Count=0, Map rỗng, average/no-data đúng |
| Một dòng hợp lệ | Một event với amount=100 | Một group, count=1,sum=100 |
| Hai event cùng amount | e1=100, e2=100 | Hai giao dịch được tính, không dedup theo amount |
| Replay cùng event | e1 lặp lại cùng payload | Dedup đúng một lần theo `EventKey` |
| Same ID khác payload | e1=100 và e1=200 | Conflict, không chọn last-writer |
| Duplicate khác tenant | T1/e1 và T2/e1 | Hai event hợp lệ theo namespace |
| Raw null/thiếu ID | Schema đầu vào sai | Rejected theo policy; không bỏ âm thầm |
| Amount âm do invalid | units=-1 khi chỉ bán hàng | Lưu reject (nếu contract không cho âm) |
| Refund hợp lệ | Adjustment amount âm theo policy khác | Không bị reject vì dùng sai schema |
| Amount overflow | units×unitPrice > `long` | `ArithmeticException`/validated reject, không publish wrap |
| Sum overflow | Nhiều amount cộng vượt `long` | Checked sum hoặc `BigInteger` |
| Missing Catalog row | N:1 reference không tồn tại | Fail/reject/pending theo contract |
| Duplicate Catalog N:1 key | Hai rows cùng product key | Phát conflict thay vì overwrite ngầm |
| Join N:M | Một fact khớp hai references | Fan-out đúng grain, không coi fact revenue gấp đôi |
| Trùng SKU khác tenant | T1/SKU-A, T2/SKU-A | Không join chéo tenant |
| Khác case/space SKU | `" sku-a "` và `"SKU-A"` | Canonical match giống nhau |
| Cancelled event | Giao dịch hủy | Có trong accepted unique, không đóng góp KPI |
| Boundary 10:59/11:00 | Hai event ở hai giờ UTC | Hai `GroupKey` riêng |
| Cùng amount, khác giờ | e1 và e2 có cùng tiền nhưng khác window | Không gộp window |
| Comparator tie | Cùng tiền nhưng khác event ID | Output deterministic |
| Group map iteration | `HashMap`/`Map.copyOf` | Không lấy iteration order làm checksum |
| `Stream.toList` mutability | Thử `add/clear` | Unmodifiable; snapshot rõ ràng |
| Nested mutable record | Record chứa `byte[]`/list mutable | Phải defensive-copy, tránh alias |
| Producer sửa input | Sau khi tạo snapshot | Snapshot không đổi khi source thay |
| Stream single-use | Gọi hai terminal trên cùng biến stream | Không reuse; tạo stream mới từ source |
| Short-circuit | `findFirst` khi có lỗi đầu | Không giả định đã duyệt mọi event |
| `parallelStream` có shared state | `forEach(sharedMap::merge)` | Bác bỏ thiết kế không thread-safe |
| Sequential vs parallel exact sum | Nhiều partition không overflow | Giá trị đúng theo associativity |
| Parallel double aggregate | Nhiều thứ tự combine | Tolerance/precision policy rõ |
| High cardinality | Gần mỗi record một group | Giới hạn heap/GC, không OOM vô kiểm soát |
| Top-K lớn | n lớn, k nhỏ | Bounded heap vs sorted cho cùng Top-K |
| Chunk out-of-order | Chunk 0,2 xong; chunk 1 chưa | Frontier không bỏ lỗ hổng |
| Retry sau sink commit | Crash trước checkpoint | Idempotent replay không nhân output |
| Backfill source mới | Catalog/reference version thay đổi | Không merge kết quả không tương thích |
| Window late update | INITIAL v1 rồi UPDATE v2 | Sink giữ version đang có hiệu lực |
| CDC stale revision | DELETE v7 trước UPSERT v6 | Không phục hồi entity đã xóa |
| Downstream chậm | Queue/in-flight tăng | Backpressure/giới hạn concurrency |

### Test tính tương đương không chỉ dựa vào `Map.equals`

`Map.equals` bỏ qua iteration order, thường phù hợp để so **giá trị nhóm**. Nhưng đối với kết quả công bố:

- Nếu output file yêu cầu **sorted order**, phải kiểm thứ tự serialization riêng.
- Nếu aggregate dùng `double`, cần một sai số được công bố hoặc cách tính deterministic; `equals` có thể không thích hợp.
- Nếu kết quả có list mutable, equality có thể thay đổi theo alias sau khi test.
- Nếu một bản thiếu rejected rows mà cả hai cùng bỏ, `loop.equals(stream)` vẫn đúng nhưng **cùng sai so với nguồn**.
- Nếu cả hai cùng join sai key, so hai cách không phát hiện lỗi; cần **bản chuẩn nghiệp vụ** và fixture có tenant trùng SKU.

Vì vậy kết hợp ba loại bằng chứng: **đối chiếu hai cách viết**, **expected domain values**, và **bất biến theo nguồn/snapshot**.

### Thử thêm cho ví dụ Java 17

Trong `main` của `LoopVsStreamPipelineDemo`, sau khi có `loop` và `stream`, có thể kiểm:

```java
// Report được snapshot; caller không được sửa trực tiếp.
try {
    stream.groups().clear();
    throw new AssertionError("Expected immutable output");
} catch (UnsupportedOperationException expected) {
    // PASS.
}

// Replay trong cùng snapshot chỉ bị tính một lần.
if (stream.replayCount() != 1L
        || stream.includedCount() != 5L) {
    throw new AssertionError("Duplicate was counted");
}

// Đối chiếu với cùng snapshot và cùng Catalog version.
if (!byLoop(prepared, catalog, input.rows().size())
        .equals(byStream(
            prepared, catalog, input.rows().size()
        ))) {
    throw new AssertionError("Different deterministic results");
}
```

**Phân biệt:** những test này chạy **trong RAM**; để xác minh durable recovery cần integration tests với DB/object store/broker, inject mất ACK và restart process, so kết quả sau replay trên cùng source/reference/transform versions. Không tuyên bố exactly-once chỉ từ một `assertEquals` trong JVM.

## 26. Bài tập suy luận trước khi tối ưu

### Tình huống A — kiểm tra nhanh

Bạn có `List<Payment>` 10.000 phần tử. Cần biết **có** khoản thanh toán âm hay không, chưa cần chi tiết tất cả lỗi. Một vòng `for` với `break` hoặc `stream().anyMatch(...)` đều hợp lý. Nếu muốn lấy **eventId của lỗi đầu tiên theo source order**, dùng `findFirst` trên ordered source hoặc `for` trả vị trí. Nếu cần **mọi** lỗi, không dùng phép short-circuit.

### Tình huống B — báo cáo theo group

Bạn có 100.000 `CanonicalSale` và 100 nhóm `(tenant,category)`; không cần giữ enriched rows sau khi tính. Một vòng lặp `Map.merge` hoặc `stream().filter().map().collect(toMap)` **không có `toList` trung gian** đều hợp lý. Chọn phương án dễ bảo trì hơn, rồi benchmark allocations nếu cần.

### Tình huống C — cửa sổ với late correction

Bạn có một micro-batch 500 event đến trễ cho một window đã xuất v1. Có thể dùng Stream để chuẩn hóa/nhóm **chỉ micro-batch này**, nhưng phải đưa delta qua keyed state/revision/allowed lateness. Không được tạo một `GroupTotal` mới và append như một cửa sổ thứ hai. Công cụ Java không quyết định update semantics.

### Tình huống D — Top-20 trong vài triệu kết quả

Nếu data vẫn nằm vừa RAM nhưng chỉ cần 20 bản ghi cao nhất, `stream().sorted(...).limit(20)` dễ đọc nhưng có thể tốn sort toàn bộ; bounded `PriorityQueue` trong vòng lặp có thể tiết kiệm. Cả hai phải có **comparator tie-break deterministic** để danh sách Top-20 ổn định sau replay.

### Tình huống E — ghi API cho mỗi event

Một `for` tuần tự rất dễ điều tiết nhưng có thể chậm; `parallelStream().forEach(api::send)` có vẻ nhanh nhưng khó kiểm soát in-flight, retry và timeout. Hãy dùng **bounded asynchronous workflow** có idempotency key, progress/ACK đúng, error classification và backpressure. Vòng lặp/Stream chỉ là một phần kiến trúc đó.

## 27. Checklist chọn vòng lặp hoặc Stream

1. **Đầu vào đã chốt chưa?** Có `sourceSnapshotId`, List immutable hoặc owner được xác định trước khi duyệt không?
2. **Có thực sự vừa bộ nhớ?** Input + index + groups + intermediate list + concurrent batches có trong quota không?
3. **Đơn vị xử lý là gì?** Event, row, group, chunk hay window; có bị đổi grain giữa chừng không?
4. **Identity đã rõ chưa?** Event ID/tenant/source position khác nhau với content equality và amount equality ra sao?
5. **Null/rejected policy** có lưu reason và nhánh lỗi bắt buộc trước khi checkpoint không?
6. **Các hàm transform** có thuần, deterministic và không sửa shared state không?
7. **Có nhiều nhánh break/continue/retry?** Vòng lặp có dễ hiểu hơn một cây collector lồng nhau không?
8. **Chuỗi filter/map/collect** có thể diễn đạt thành vài hàm có tên thay vì lambda dài không?
9. **Đã loại `toList` trung gian không cần thiết?** Nếu giữ nó, có lý do về API/test/serialization không?
10. **Collector/map merge** có kết hợp associative theo representation và kiểm overflow không?
11. **Tập rỗng** có ý nghĩa gì: count 0, average missing hay group không tồn tại?
12. **Thứ tự output** có được quy định? Map iteration/parallel order có làm lệch checksum không?
13. **Join key** có đủ tenant/version và uniqueness/fan-out policy chưa?
14. **Dedup** có kiểm same-key/same-payload; không dùng `distinct(amount)` để xóa giao dịch hợp lệ?
15. **Số học** dùng đơn vị/currency và `Math.addExact/multiplyExact` hoặc kiểu lớn hơn đúng chưa?
16. **Source mutable elements** có được defensive copy khi bàn giao qua thread/stage không?
17. **Parallelism** có thật sự cần và đã benchmark? Có shared mutable accumulator hoặc I/O không giới hạn không?
18. **Resource-backed Stream** có được đóng bằng `try-with-resources` và không tái sử dụng sau terminal không?
19. **Batch chunk** có stable ID, confirmed range/frontier và output receipt trước checkpoint không?
20. **CDC/streaming** có revision guard, late-event policy, watermark và immutable output version không?
21. **Distributed worker** có ownership/fencing, source/reference snapshot và retry idempotency không?
22. **Memory/backpressure** có quota group keys, queue bytes, in-flight requests và retry budget không?
23. **Tests** đã so vòng lặp/Stream trên same fixture và kiểm **expected values**, không chỉ `equals` chưa?
24. **Benchmark** có warmup, đo allocation/GC/throughput thực và workload đại diện chưa?
25. **Bảo trì**: một người khác có thể chỉ ra thứ tự xử lý, nhánh lỗi và điều kiện hoàn tất bằng cách đọc code không?

## 28. Kết luận

**Chọn vòng lặp hoặc Stream cho dữ liệu vừa bộ nhớ** là quyết định về **độ rõ của thuật toán, hợp đồng dữ liệu và chi phí thực thi**, không phải cuộc thi phong cách Java. Vòng `for` phù hợp khi cần kiểm soát các bước, cập nhật một accumulator cục bộ, xử lý lỗi nhiều nhánh hoặc tối ưu hot path đã đo. `Stream` thường rất rõ cho các phép biến đổi thuần `filter/map` và tổng hợp bằng `collect/groupingBy/toMap`; nhờ lazy intermediate operations, nó không bắt buộc tạo collection ở từng bước, nhưng các terminal `sorted/toList/groupingBy` vẫn có chi phí CPU/bộ nhớ.

Đối với module **DATA_PROCESSING**, trước khi chọn cú pháp hãy xác định **source snapshot, event identity, null/reject policy, join key/cardinality, group grain, numeric precision, ordering và kết quả cần công bố**. Viết hai implementation cho cùng một fixture, so expected values cùng source/reference versions và đo khi thật sự cần tối ưu. Vòng lặp lẫn Stream chỉ xử lý **dữ liệu và accumulator trong một công đoạn**; batch, incremental, streaming và phân tán còn cần **checkpoint, watermark, bounded concurrency, idempotent sink, owner fencing và đối soát** ở các ranh giới thích hợp.

**Kết quả tốt nhất là pipeline mà cả người viết và người kiểm chứng đều giải thích được dữ liệu đi qua những bước nào, vì sao kết quả đúng và cách phục hồi khi lỗi xảy ra** — cho dù đoạn code trung tâm được viết bằng `for` hay Java Stream API.
