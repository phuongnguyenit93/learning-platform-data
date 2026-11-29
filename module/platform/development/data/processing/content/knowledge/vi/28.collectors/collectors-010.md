# Kết hợp hai phép tổng hợp bằng teeing

Khi thiết kế pipeline **DATA_PROCESSING** bằng Java Collections và Stream API, một danh sách giao dịch thường cần được tổng hợp thành **nhiều kết quả liên quan**: vừa đếm số giao dịch, vừa cộng doanh thu; vừa tìm đơn hàng nhỏ nhất, vừa tìm lớn nhất; hoặc vừa tính tổng của các bản ghi hợp lệ, vừa đếm những bản bị loại. Có thể tạo hai stream và gọi `collect` hai lần, nhưng điều đó thường lặp quá trình duyệt, xử lý nguồn đắt hoặc không khả thi với **nguồn chỉ được tiêu thụ một lần**.

Từ Java 12, **`Collectors.teeing`** cho phép đưa **mỗi phần tử của một stream** vào **hai downstream collectors**, sau đó ghép **hai kết quả đã hoàn tất** bằng một hàm `merger`. Trong Java 17, đây là một công cụ rõ ràng để tạo một **kết quả tổng hợp dạng value object** mà không cần tự viết `Collector` nhiều accumulator cho trường hợp có đúng hai nhánh.

Chương **Collector** này trình bày cú pháp, cách hoạt động, xử lý tập rỗng, grouping/window, tính chính xác số học, tính tương thích với parallel streams, dữ liệu đến trễ và kiểm chứng đầu ra. Ví dụ liên hệ pipeline chuẩn hóa, lọc, biến đổi, join và tổng hợp của module DATA_PROCESSING, đồng thời phân biệt **kết quả tính toán trong Java heap** với **trạng thái đã checkpoint hoặc ghi bền** trong batch, streaming và hệ phân tán.

> **Nguyên tắc:** `teeing` kết hợp **hai phép tổng hợp của cùng đầu vào logic** rồi gọi `merger` để tạo kết quả cuối. Hãy thiết kế hai downstream độc lập, nêu rõ đơn vị của từng kết quả, xử lý dữ liệu rỗng và số học an toàn. `teeing` **không tự** dedup event, khử fan-out join, biến toàn bộ thao tác thành một giao dịch, hay bảo đảm exactly-once khi đọc và ghi lại.

## 1. Bài toán: cần hai thống kê từ một tập giao dịch

Giả sử một batch có bốn thanh toán hợp lệ, đã chuẩn hóa về **cent**:

| Event ID | Tenant | Nhóm | Số tiền (cent) |
|---|---|---|---:|
| `e1` | T1 | BOOK | 1.000 |
| `e2` | T1 | BOOK | 2.000 |
| `e3` | T1 | OFFICE | 500 |
| `e4` | T2 | BOOK | 1.500 |

Ta muốn trả về:

```text
count = 4
totalCents = 5000
averageCents = 1250
```

Hai lượt `collect` trên một `List` có thể thực hiện:

```java
import java.util.List;
import java.util.stream.Collectors;

record Payment(String eventId, String tenantId,
               String category, long amountCents) {}

List<Payment> payments = List.of(
    new Payment("e1", "T1", "BOOK", 1000),
    new Payment("e2", "T1", "BOOK", 2000),
    new Payment("e3", "T1", "OFFICE", 500),
    new Payment("e4", "T2", "BOOK", 1500)
);

long count = payments.stream().collect(Collectors.counting());
long total = payments.stream().collect(
    Collectors.summingLong(Payment::amountCents)
);
```

Cách này **không sai** với một `List` ổn định nhỏ, nhưng đã tạo và tiêu thụ **hai stream khác nhau**, mỗi lượt tự duyệt tập. Nếu nguồn là stream đọc file, broker adapter hoặc generator chỉ một lần, ta **không thể** chỉ tái sử dụng cùng biến stream sau terminal operation.

### Dùng một lần `collect` với `teeing`

```java
import static java.util.stream.Collectors.*;

record CountAndTotal(long count, long totalCents) {}

CountAndTotal summary = payments.stream().collect(
    teeing(
        counting(),
        summingLong(Payment::amountCents),
        CountAndTotal::new
    )
);

if (!summary.equals(new CountAndTotal(4L, 5000L))) {
    throw new AssertionError("Wrong count/total");
}
```

Một lần terminal `collect` tạo đồng thời `count` và `totalCents`. Mỗi downstream vẫn phải thực hiện **phần công việc của riêng mình** với từng phần tử; điều này không có nghĩa độ phức tạp giảm một nửa hoặc kết quả được cache miễn phí.

## 2. Cú pháp và các kiểu generic của `Collectors.teeing`

Hình thức API Java 17:

```java
static <T, R1, R2, R> Collector<T, ?, R> teeing(
    Collector<? super T, ?, R1> downstream1,
    Collector<? super T, ?, R2> downstream2,
    BiFunction<? super R1, ? super R2, R> merger
)
```

Đây là **chữ ký minh họa** của API; trong chương trình dùng `Collectors.teeing(...)` hoặc `import static java.util.stream.Collectors.teeing`.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| `T` | Kiểu phần tử đầu vào của stream | `Payment` |
| `downstream1` | Collector nhận mọi phần tử logic | `counting()` → `Long` |
| `downstream2` | Collector nhận cùng đầu vào logic | `summingLong(Payment::amountCents)` → `Long` |
| `R1` | Kết quả nhánh 1 | `Long` |
| `R2` | Kết quả nhánh 2 | `Long` |
| `merger` | Gộp hai kết quả đã thu thập | `(count,total) -> new CountAndTotal(...)` |
| `R` | Kết quả cuối của `collect` | `CountAndTotal` |

Sơ đồ:

```text
Stream<Payment> (cùng input đã validate)
                 |
                 v
       Collectors.teeing(...)
          /             \
         v               v
      counting()      summingLong(amountCents)
         |               |
     count: Long       total: Long
          \             /
           v           v
        merger(count,total)
                 |
                 v
       CountAndTotal(count,total)
```

`teeing` **không** chia stream thành “nửa phần tử sang collector A, nửa phần tử sang B”. Nó chuyển **mỗi phần tử** tới **cả hai collector con**; muốn hai nhánh nhận **hai tập con khác nhau**, phải dùng `filtering` trong từng downstream hoặc một thuật toán partition phù hợp.

### Merger được gọi khi nào?

`merger` nhận **hai kết quả cuối đã được finisher của downstream xử lý**. Nó không được gọi cho từng `Payment`. Đừng đặt tại merger logic cần chạy mỗi event như dedup, validate hay cập nhật external database. Nếu muốn kiểm một phần tử trước cả hai nhánh, nên chuẩn hóa/validate trong upstream `map/filter` hoặc ở stage trước.

### Đầu vào có thể là một stream chỉ tiêu thụ một lần

```java
import java.util.stream.Stream;
import static java.util.stream.Collectors.*;

Stream<Payment> oneShot = Stream.of(
    new Payment("a", "T1", "BOOK", 100),
    new Payment("b", "T1", "BOOK", 200)
);

CountAndTotal value = oneShot.collect(
    teeing(counting(), summingLong(Payment::amountCents),
           CountAndTotal::new)
);

// Không gọi tiếp oneShot.count(); stream đã bị tiêu thụ.
```

Nếu input là `Files.lines` hoặc một stream từ I/O, việc chỉ có một terminal operation càng có ý nghĩa, nhưng **vẫn phải đóng tài nguyên** bằng `try-with-resources` và xử lý lỗi I/O theo đúng hợp đồng.

## 3. Tạo kết quả có nghĩa bằng record bất biến

Một `record` phù hợp hơn `Map<String,Object>` khi hai thống kê có nghĩa vụ khác nhau:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Optional;

record CountAndTotal(long count, long totalCents) {
    CountAndTotal {
        if (count < 0 || totalCents < 0) {
            throw new IllegalArgumentException("Negative summary");
        }
    }

    Optional<BigDecimal> averageCents() {
        if (count == 0) {
            return Optional.empty();
        }
        return Optional.of(
            BigDecimal.valueOf(totalCents)
                .divide(
                    BigDecimal.valueOf(count),
                    4, RoundingMode.HALF_EVEN
                )
        );
    }
}
```

Đoạn này giả định **chỉ cộng các amount không âm**, nên tổng không được âm. Với luồng có hoàn tiền/điều chỉnh âm, cần một value object và policy khác; không dùng điều kiện `totalCents >= 0` để bác bỏ dữ liệu nghiệp vụ hợp lệ.

### Không dữ liệu khác dữ liệu có giá trị 0

```java
import java.util.stream.Stream;
import static java.util.stream.Collectors.*;

CountAndTotal empty = Stream.<Payment>empty()
    .collect(teeing(
        counting(),
        summingLong(Payment::amountCents),
        CountAndTotal::new
    ));

if (empty.count() != 0L
        || empty.totalCents() != 0L
        || empty.averageCents().isPresent()) {
    throw new AssertionError("Wrong empty semantics");
}
```

Một batch **không có thanh toán** trả `count=0,total=0` nhưng `average=missing`. Không nên mặc định “average = 0” vì giá trị 0 là một trung bình hợp lệ khi có nhiều giao dịch zero hoặc dữ liệu đo zero; schema báo cáo nên phân biệt **NO_DATA** và **VALUE_ZERO**.

### Thiết kế snapshot để truy vết

Trong pipeline thật, record kết quả có thể mang thêm:

```text
SummaryEnvelope {
  tenantId
  groupKey
  windowStart/windowEnd
  sourceSnapshotId
  referenceSnapshotId
  transformVersion
  resultVersion
  CountAndTotal summary
}
```

`teeing` chỉ tạo `summary`; metadata của snapshot, identity/tenant và phiên bản kết quả cần được giữ **ngoài** hoặc trong record chuyên biệt. Nếu không, cùng số `count,total` có thể xuất phát từ **hai nguồn hoặc hai cửa sổ khác nhau** nhưng bị hiểu nhầm là cùng output.

## 4. `teeing` khác `summarizingLong` ở điểm nào?

`Collectors.summarizingLong` đã thu thập `count,sum,min,max,average` trong một collector:

```java
import java.util.LongSummaryStatistics;
import java.util.stream.Collectors;

LongSummaryStatistics stats = payments.stream()
    .collect(Collectors.summarizingLong(Payment::amountCents));

if (stats.getCount() != 4L || stats.getSum() != 5000L
        || stats.getMin() != 500L || stats.getMax() != 2000L) {
    throw new AssertionError("Wrong statistics");
}
```

**Không cần `teeing` chỉ để lấy `count` và `sum`** nếu một `summarizingLong` đã đáp ứng hoàn toàn ngữ nghĩa. `teeing` nổi bật khi hai nhánh cần **các dạng kết quả khác nhau**, ví dụ:

- **Tổng doanh thu + danh tính đơn hàng lớn nhất** (`Long` + `Optional<Payment>`).
- **Số bản ghi lỗi + tổng tiền bản hợp lệ** (hai điều kiện/filter khác nhau).
- **Tập event ID khác nhau + khoảng event-time** (`Set` + min/max).
- **Tổng doanh thu chính xác kiểu `BigInteger` + count** (một nhánh reduce object, một nhánh counting).
- **Một metric giá trị + một bằng chứng/provenance** (khi có giá trị cần giữ để đối soát).

| Câu hỏi | Công cụ thường đơn giản hơn |
|---|---|
| Chỉ cần một tổng | `mapToLong(...).sum()` hoặc checked reducer |
| Count, sum, min, max, average của **một cột `long`** | `summarizingLong` |
| Count tất cả và sum một cột | `teeing(counting(),summingLong(...),merger)` |
| Min/max **của object gốc** | `teeing(minBy(...),maxBy(...),merger)` |
| Nhiều nhóm có hai metric | `groupingBy(key,teeing(...))` |
| Muốn hai nhóm dữ liệu chia tách thực sự | `partitioningBy` hoặc downstream `filtering` |
| Hàng chục metric kết hợp | Custom collector hoặc nhiều collector lồng nhau, cân nhắc độ dễ bảo trì |

`summarizingLong` vẫn có thể bị **overflow `long`** như `summingLong`. Collector “chuyên thống kê” không tự xử lý numeric precision hay sự kiện replay.

## 5. Dùng `teeing` để tìm min và max của object gốc

Khi cần **đơn hàng đầy đủ**, không chỉ giá trị nhỏ nhất/lớn nhất, hai downstream có thể là `minBy` và `maxBy`:

```java
import java.util.Comparator;
import java.util.Optional;
import java.util.stream.Collectors;

record Extremes(Optional<Payment> min, Optional<Payment> max) {}

Comparator<Payment> byAmountThenId =
    Comparator.comparingLong(Payment::amountCents)
        .thenComparing(Payment::eventId);

Extremes extremes = payments.stream()
    .collect(Collectors.teeing(
        Collectors.minBy(byAmountThenId),
        Collectors.maxBy(byAmountThenId),
        Extremes::new
    ));

if (extremes.min().isEmpty()
        || extremes.max().isEmpty()
        || !extremes.min().orElseThrow().eventId().equals("e3")
        || !extremes.max().orElseThrow().eventId().equals("e2")) {
    throw new AssertionError("Incorrect extremes");
}
```

Với tie-break theo `eventId`, `minBy` chọn amount nhỏ nhất rồi ID nhỏ nhất, còn `maxBy` chọn amount lớn nhất rồi ID lớn nhất. Cần xác định **policy tie-break** phù hợp nghiệp vụ; không dựa vào “phần tử nào đến cuối” vì khi xử lý song song/thứ tự khác nhau, kết quả có thể thay đổi.

### Empty min/max là `Optional.empty`

```java
Extremes none = java.util.stream.Stream.<Payment>empty()
    .collect(Collectors.teeing(
        Collectors.minBy(byAmountThenId),
        Collectors.maxBy(byAmountThenId),
        Extremes::new
    ));

if (none.min().isPresent() || none.max().isPresent()) {
    throw new AssertionError("Empty group should have no extremes");
}
```

Không gọi `Optional.get` khi thiếu giá trị. Với báo cáo, nên cho đầu ra kiểu **optional/missing** hoặc biểu diễn rõ **NO_DATA**, không tạo một `Payment` giả có amount=0 rồi đưa vào tính toán sau này.

## 6. Hai nhánh có thể có hai quy tắc lọc khác nhau

Ví dụ muốn vừa **đếm bản bị từ chối**, vừa **cộng tiền của bản hợp lệ**. `teeing` **không tự lọc đầu vào cho từng collector**, nhưng có thể kết hợp `Collectors.filtering` (Java 9+) làm downstream:

```java
import java.util.List;
import java.util.stream.Collectors;

record Incoming(String eventId, boolean valid, long amountCents) {}
record Audit(long rejectedCount, long acceptedTotalCents) {}

List<Incoming> input = List.of(
    new Incoming("e1", true, 1000),
    new Incoming("e2", false, 9999),
    new Incoming("e3", true, 2000)
);

Audit audit = input.stream().collect(
    Collectors.teeing(
        Collectors.filtering(
            row -> !row.valid(),
            Collectors.counting()
        ),
        Collectors.filtering(
            Incoming::valid,
            Collectors.summingLong(Incoming::amountCents)
        ),
        Audit::new
    )
);

if (!audit.equals(new Audit(1L, 3000L))) {
    throw new AssertionError("Wrong accepted/rejected summary");
}
```

Ở đây **cùng ba `Incoming`** đi vào cấu trúc teeing; nhánh trái chỉ đếm invalid, nhánh phải chỉ tổng hợp valid. Không phải hai stream hay hai source offsets được đọc riêng.

**Điều kiện:** `valid` phải là quyết định validation đã được định nghĩa và có bằng chứng. Trong production, không được chỉ tăng `rejectedCount` rồi bỏ dữ liệu sai mà vẫn checkpoint nếu hợp đồng yêu cầu lưu **DLQ/quarantine**. `teeing` là tính toán trong bộ nhớ, **không** thay thao tác lưu lỗi bền.

### `filter` trước teeing khác `filtering` ở downstream

```java
// Chỉ bản hợp lệ đi vào CẢ HAI downstream:
var acceptedOnly = input.stream()
    .filter(Incoming::valid)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Incoming::amountCents),
        Audit::new
    ));
// acceptedOnly = Audit(2, 3000); trường đầu ở đây là acceptedCount,
// KHÔNG còn là rejectedCount như tên record Audit ngầm gợi ý.
```

Đây là bài học về **đặt tên và grain**: dữ liệu trong mỗi downstream khác nhau, nên kiểu record/field names phải phù hợp. Không dùng cùng `Audit(rejectedCount,...)` cho một thiết kế đã đổi nghĩa thành `acceptedCount`.

## 7. `groupingBy(key, teeing(...))`: hai metric cho từng nhóm

Không chỉ tổng hợp toàn bộ đầu vào, `teeing` còn có thể là **downstream của `groupingBy`**. Khi đó, mỗi nhóm nhận các phần tử tương ứng, rồi tạo summary của **nhóm đó**, không phải của toàn stream.

```java
import java.util.Map;
import java.util.stream.Collectors;

record GroupTotal(long eventCount, long totalCents) {}

Map<String, GroupTotal> byTenant = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::tenantId,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Payment::amountCents),
            GroupTotal::new
        )
    ));

if (!byTenant.get("T1").equals(new GroupTotal(3L, 3500L))
        || !byTenant.get("T2").equals(new GroupTotal(1L, 1500L))) {
    throw new AssertionError("Wrong tenant groups");
}
```

`groupingBy` quyết định **khóa và phạm vi nhóm**; `teeing` quyết định **kết quả của từng nhóm**. Nếu cần group theo tenant **và category**, hãy dùng một key bất biến chứa cả hai:

```java
record GroupKey(String tenantId, String category) {}

Map<GroupKey, GroupTotal> byTenantCategory =
    payments.stream().collect(Collectors.groupingBy(
        p -> new GroupKey(p.tenantId(), p.category()),
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Payment::amountCents),
            GroupTotal::new
        )
    ));

if (!byTenantCategory.get(new GroupKey("T1", "BOOK"))
        .equals(new GroupTotal(2L, 3000L))) {
    throw new AssertionError("Lost group grain");
}
```

**Đừng chỉ group theo `category`** nếu dữ liệu đa tenant yêu cầu tách biệt. Một kết quả `BOOK=4500` gộp T1 và T2 có thể sai do ghi đè vùng dữ liệu hoặc gây rò dữ liệu giữa tenant.

### Snapshot kết quả sau grouping

`Collectors.groupingBy` mặc định không cam kết map trả về là immutable. Nếu downstream trả `GroupTotal` record với trường nguyên thủy, có thể tạo snapshot:

```java
Map<GroupKey, GroupTotal> immutableResult =
    Map.copyOf(byTenantCategory);
```

`Map.copyOf` đóng băng cấu trúc map, và `GroupTotal` là immutable record. Nếu `merger` trả `ArrayList` hoặc `HashMap` mutable, `Map.copyOf` **không freeze sâu** các value ấy; cần defensive copy trong record constructor hoặc trong merger.

### Có cần tạo nhóm rỗng không?

`groupingBy` chỉ tạo key cho những nhóm thực sự xuất hiện; **không tự tạo các tenant/category/window rỗng**. Nếu dashboard cần hiển thị cả nhóm không có dữ liệu, hãy có danh mục expected keys, rồi điền `GroupTotal(0,0)` theo chính sách hoặc một kiểu có trạng thái `NO_DATA`. Không suy từ việc key vắng mặt rằng “doanh thu chính xác bằng 0”.

## 8. `groupingBy` nhiều cấp và khóa cửa sổ thời gian

Một pipeline thời gian thực có thể group theo `(tenant,category,windowStart,windowEnd)`. Không được tạo key chỉ có category nếu output cần phân biệt **cửa sổ và tenant**.

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Map;
import java.util.stream.Collectors;

record TimedSale(String eventId, String tenantId,
                 String category, long cents, Instant eventTime) {}
record WindowKey(String tenantId, String category, Instant start) {}
record WindowStats(long count, long totalCents) {}

var at = Instant.parse("2026-11-28T10:01:00Z");
var events = java.util.List.of(
    new TimedSale("e1", "T1", "BOOK", 1000, at),
    new TimedSale("e2", "T1", "BOOK", 2000, at.plusSeconds(60)),
    new TimedSale("e3", "T1", "BOOK", 300, at.plusSeconds(3600))
);

Map<WindowKey, WindowStats> byHour = events.stream()
    .collect(Collectors.groupingBy(
        e -> new WindowKey(
            e.tenantId(), e.category(),
            e.eventTime().truncatedTo(ChronoUnit.HOURS)
        ),
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(TimedSale::cents),
            WindowStats::new
        )
    ));

if (byHour.size() != 2) {
    throw new AssertionError("Windows were merged");
}
```

Trong ví dụ này, các nhóm giờ là **UTC fixed-hour windows** vì `Instant.truncatedTo(HOURS)`. Nếu yêu cầu theo múi giờ nghiệp vụ có daylight saving, dùng quy tắc chia cửa sổ phù hợp với `ZoneId` và chính sách thời gian, không mặc định UTC giờ cố định thay thế cho ngày/giờ địa phương.

### Grouping theo event-time khác streaming window engine

`events.stream().collect(groupingBy(...))` làm việc trên **tập input hữu hạn đã có**, không tự có watermark, allowed lateness, timer, state eviction hay cập nhật kết quả đã xuất bản. Khi nhận event đến muộn ở micro-batch sau, hệ cần **hợp nhất state** và phát một **output version mới** cho window, không coi hai `WindowStats` được tạo bởi hai lần chạy là hai doanh thu độc lập.

### Một ví dụ nhiều cấp

```java
Map<String, Map<String, GroupTotal>> nested =
    payments.stream().collect(Collectors.groupingBy(
        Payment::tenantId,
        Collectors.groupingBy(
            Payment::category,
            Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(Payment::amountCents),
                GroupTotal::new
            )
        )
    ));
```

Cấu trúc này tiện khi API cần `Map<tenant,Map<category,summary>>`. Tuy nhiên, nếu xuất dữ liệu qua JSON, key và thứ tự iteration của `HashMap` **không mặc định ổn định**; muốn canonical serialization/checksum, cần sort/serialize theo thứ tự đã định. Khi freeze nested map, copy **từng map con**, rồi mới `Map.copyOf` map ngoài.

## 9. `teeing` so với `partitioningBy` và `filtering`

Hai thao tác có mục đích khác nhau:

- `teeing(A,B,merge)`: **mọi phần tử** đi tới **cả hai cấu trúc downstream**, trừ khi một downstream tự lọc.
- `partitioningBy(predicate, downstream)`: chia thành **hai tập con** theo predicate, rồi áp dụng cùng một dạng downstream lên từng tập. Kết quả là `Map<Boolean,D>`.

### Partition thành valid/invalid

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, Long> counts = input.stream()
    .collect(Collectors.partitioningBy(
        Incoming::valid, Collectors.counting()
    ));

if (counts.get(true) != 2L || counts.get(false) != 1L) {
    throw new AssertionError("Wrong partition counts");
}
```

Nếu chỉ muốn **hai count giống nhau** cho hai nhánh, `partitioningBy` ngắn và đúng nghĩa hơn. Nếu muốn **`rejectedCount` và `acceptedTotalCents`** với kiểu kết quả khác nhau, `teeing(filtering(...),filtering(...),merge)` thường dễ thể hiện hơn.

### Kết hợp cả hai khi cần

```java
record ResultBucket(long count, long totalCents) {}

Map<Boolean, ResultBucket> bucketSummary = input.stream()
    .collect(Collectors.partitioningBy(
        Incoming::valid,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Incoming::amountCents),
            ResultBucket::new
        )
    ));
```

Điều này tạo **count+total cho cả hai nhóm**. Nhưng tổng `amountCents` của nhánh invalid **không mặc nhiên có nghĩa vụ nghiệp vụ**; nếu input invalid chưa xác thực đơn vị/giá trị, không nên cộng bừa để đưa lên dashboard. Có thể thay nhánh invalid bằng `counting`/audit hoặc custom rejection collector.

## 10. Hai downstream khác kiểu dữ liệu: `mapping` và tập danh tính

Một bài toán kiểm chứng: vừa tính **tổng tiền** vừa lấy **tập event ID duy nhất** trong nhóm.

```java
import java.util.Set;
import java.util.stream.Collectors;

record MoneyAndIds(long totalCents, Set<String> eventIds) {
    MoneyAndIds {
        eventIds = Set.copyOf(eventIds);
    }
}

MoneyAndIds evidence = payments.stream().collect(
    Collectors.teeing(
        Collectors.summingLong(Payment::amountCents),
        Collectors.mapping(
            Payment::eventId,
            Collectors.toSet()
        ),
        MoneyAndIds::new
    )
);

if (evidence.totalCents() != 5000L
        || evidence.eventIds().size() != 4) {
    throw new AssertionError("Wrong evidence");
}
```

**Cảnh báo lớn:** nếu input chứa `e1` hai lần, nhánh `toSet` sẽ có một `e1`, còn `summingLong` vẫn cộng **cả hai giao dịch**. `teeing` không tự phối hợp set với tổng để loại replay. Nếu muốn “mỗi event ID một lần”, phải **validate/dedup input trước cả hai nhánh** hoặc dùng một collector chuyên biệt bảo vệ phép cộng bằng same-key rule.

### Identity, payload conflict và nghiệp vụ

Một `eventId` trùng với payload giống nhau có thể là replay. Nhưng cùng `eventId` với `amountCents` khác nhau có thể là **conflict**, không được lấy first/last tùy ý. Hai event khác ID nhưng cùng amount là **hai giao dịch hợp lệ**. Vì vậy:

```text
Dedup key  = (sourceNamespace, tenantId, businessEventId)
Payload    = (currency, amountCents, entityRevision, eventTime, ...)

same key + same canonical payload -> replay
same key + different payload     -> conflict
different key                    -> event độc lập
```

`MoneyAndIds` cung cấp một bằng chứng kiểm đếm, nhưng không có cơ chế so payload conflict và retention. Đối với pipeline at-least-once, cần giữ **idempotency marker/revision state** bền hoặc replay từ một snapshot đã khử trùng hợp lệ.

## 11. Join fan-out: `teeing` không chữa sai grain

Giả sử một giao dịch `p1=1000 cent` ghép với hai dòng catalog vì dimension được phép N:M. Sau join, dữ liệu có:

```text
(p1, tag=A, 1000)
(p1, tag=B, 1000)
```

Nếu gọi `teeing(counting(),summingLong(...),...)` trên **hai output rows**, kết quả là `count=2,total=2000`. Đây là **đúng theo grain của kết quả join**, nhưng **sai** nếu KPI muốn đếm **giao dịch trước join** một lần.

### Hai ngữ nghĩa tổng hợp hợp lệ khác nhau

| KPI | Grain | Đầu vào để teeing |
|---|---|---|
| Tổng tiền giao dịch duy nhất | Một hàng/payment event | Fact đã dedup theo event ID, trước fan-out |
| Số dòng match của join | Một hàng/(payment,dimension row) | Output join N:M |
| Tổng tiền được phân bổ theo tag | Một hàng/tag contribution có trọng số | Output join đã có allocation rule |
| Số giao dịch theo mỗi tag | Một hàng/(payment,tag) | Join output, nhưng không được cộng lại giữa tags để coi là global unique |

Với Catalog kỳ vọng N:1, hai dòng cùng `(tenant,sku)` là **lỗi uniqueness**, không nên dùng `distinct` hoặc teeing để “bù” sau join. Với N:M hợp lệ, cần phân biệt **row count** và **distinct business event count**. Một collector chỉ nhận giá trị tiền không thể tự hiểu identity của event.

### Đặt `teeing` ở đúng bước

```text
raw inputs
  -> validate event identity
  -> normalize amount/currency
  -> dedup valid deliveries
  -> choose pre/post join grain
  -> teeing(counting, sum/other metric, merger)
  -> versioned output/checkpoint
```

Hãy tính **baseline total** trước join để đối soát với aggregate sau join khi nghiệp vụ mong một giao dịch chỉ đóng góp một lần. Khi fan-out hợp lệ, có thể phải có **allocation weights** hoặc nhiều metrics khác nhau, không ép hai tổng bằng nhau.

## 12. `summingLong` có thể tràn: chọn collector theo yêu cầu chính xác

`Collectors.summingLong` không hứa phát hiện tràn `long`. Nếu cộng một giá trị rất lớn với một giá trị dương khác, kết quả có thể wrap-around:

```java
import java.util.List;
import java.util.stream.Collectors;

List<Long> tooLarge = List.of(Long.MAX_VALUE, 1L);
long wrapped = tooLarge.stream().collect(
    Collectors.summingLong(Long::longValue)
);

if (wrapped != Long.MIN_VALUE) {
    throw new AssertionError("Unexpected long overflow behavior");
}
```

**Đừng** coi `wrapped < 0` như doanh thu âm hợp lệ mà không kiểm nguồn và phép tính. Với luồng có refund/delta âm, dấu âm có thể hợp lệ; cần phát hiện overflow bằng **phương pháp số học**, không chỉ dựa dấu.

### Dùng `BigInteger` cho tổng không tràn và `teeing` với count

```java
import java.math.BigInteger;
import java.util.List;
import java.util.stream.Collectors;

record ExactSummary(long count, BigInteger totalCents) {}

List<Long> amounts = List.of(Long.MAX_VALUE, 1L);
ExactSummary exact = amounts.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.reducing(
            BigInteger.ZERO,
            BigInteger::valueOf,
            BigInteger::add
        ),
        ExactSummary::new
    )
);

if (exact.count() != 2L
        || !exact.totalCents().equals(
            BigInteger.valueOf(Long.MAX_VALUE).add(BigInteger.ONE)
        )) {
    throw new AssertionError("Exact total was lost");
}
```

Mọi `long` amount được chuyển sang `BigInteger` **trước khi cộng**, vì vậy không tạo một partial sum `long` đã tràn rồi mới chuyển đổi. Điều này tốn object allocations và CPU so với primitive sum, nhưng hợp lý khi dữ liệu phải chính xác vượt phạm vi `long`. Nếu tổng count về lý thuyết có thể vượt `Long.MAX_VALUE`, `Collectors.counting` cũng cần xem lại miền dữ liệu/big count; trong nhiều job thực tế giới hạn nguồn nhỏ hơn rất nhiều.

### Checked addition trong custom collector

Khi biết chắc mọi partial sum đều nằm trong `long`, có thể tạo collector có `Math.addExact` để **fail thay vì ghi giá trị wrap**:

```java
import java.util.stream.Collector;

final class CheckedAccumulator {
    long count;
    long sumCents;
    void add(Payment p) {
        count = Math.addExact(count, 1L);
        sumCents = Math.addExact(sumCents, p.amountCents());
    }
    void merge(CheckedAccumulator other) {
        count = Math.addExact(count, other.count);
        sumCents = Math.addExact(sumCents, other.sumCents);
    }
}

Collector<Payment, CheckedAccumulator, CountAndTotal> checked =
    Collector.of(
        CheckedAccumulator::new,
        CheckedAccumulator::add,
        (a,b) -> { a.merge(b); return a; },
        a -> new CountAndTotal(a.count, a.sumCents)
    );
```

Đây là mẫu **custom collector thay thế `teeing`**, không phải công thức bắt buộc. Nó gộp count và sum trong cùng accumulator, có checked arithmetic cho từng lần cộng. Tuy nhiên, trong parallel combine, số âm/dương cực lớn có thể làm **partial sum bị tràn theo một thứ tự nhất định dù tổng cuối có thể nằm trong `long`**. Nếu cần đúng độc lập với grouping/order, hãy dùng `BigInteger` cho accumulator hoặc chứng minh mọi partial sum đều nằm trong phạm vi.

### Vì sao không đơn giản chuyển `long` thành `double`?

`double` không biểu diễn chính xác mọi số nguyên lớn và có thể làm mất cent khi giá trị vượt độ chính xác biểu diễn. Nó cũng có `NaN`/Infinity và phép cộng không kết hợp bit-for-bit. Với tiền, dùng **`long` có guard**, `BigInteger` hoặc `BigDecimal` theo đơn vị/scale yêu cầu; không dùng `averagingDouble` chỉ vì mọi phép tính cần “có dấu thập phân”.

## 13. `teeing` với số thực: average, `NaN` và dữ liệu rỗng

Giả sử cảm biến cung cấp các phép đo `double`; nghiệp vụ muốn **đếm mẫu không hữu hạn** và **trung bình mẫu hợp lệ**:

```java
import java.util.List;
import java.util.OptionalDouble;
import java.util.stream.Collectors;

record Sensor(double value) {}
record SensorSummary(long invalidCount, OptionalDouble validAverage) {}

List<Sensor> sensors = List.of(
    new Sensor(20.0),
    new Sensor(Double.NaN),
    new Sensor(21.5),
    new Sensor(Double.POSITIVE_INFINITY),
    new Sensor(19.5)
);

SensorSummary summary = sensors.stream().collect(
    Collectors.teeing(
        Collectors.filtering(
            s -> !Double.isFinite(s.value()),
            Collectors.counting()
        ),
        Collectors.filtering(
            s -> Double.isFinite(s.value()),
            Collectors.averagingDouble(Sensor::value)
        ),
        // averagingDouble trả double 0.0 khi nhánh rỗng.
        // Chưa đủ để biểu diễn NO_DATA.
        (bad, avg) -> new SensorSummary(
            bad, OptionalDouble.of(avg)
        )
    )
);
```

**Chú ý lỗi ngữ nghĩa trong ví dụ cố ý đơn giản hóa:** `Collectors.averagingDouble` trả `0.0` nếu không có phần tử được chấp nhận, nên `OptionalDouble.of(avg)` sẽ tạo **present(0)** kể cả với nhánh valid rỗng. Đây **không phải** triển khai đúng nếu cần phân biệt NO_DATA. Muốn làm đúng, hãy cho nhánh thứ hai trả **count và average** bằng một collector thích hợp, hoặc thu `DoubleSummaryStatistics`, rồi chuyển `count==0` thành Optional empty.

### Triển khai đúng với `summarizingDouble` ở nhánh thứ hai

```java
import java.util.DoubleSummaryStatistics;

SensorSummary robust = sensors.stream().collect(
    Collectors.teeing(
        Collectors.filtering(
            s -> !Double.isFinite(s.value()),
            Collectors.counting()
        ),
        Collectors.filtering(
            s -> Double.isFinite(s.value()),
            Collectors.summarizingDouble(Sensor::value)
        ),
        (bad, stats) -> new SensorSummary(
            bad,
            stats.getCount() == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(stats.getAverage())
        )
    )
);

if (robust.invalidCount() != 2L
        || robust.validAverage().isEmpty()
        || Math.abs(
            robust.validAverage().orElseThrow() - 61.0 / 3.0
        ) > 1.0e-12) {
    throw new AssertionError("Wrong sensor summary");
}
```

Đếm invalid không có nghĩa **được phép vứt dữ liệu invalid**. Nếu đây là hệ thống đo an toàn, dữ liệu `NaN`/Infinity cần được phân loại, audit và có thể chuyển rejected/quarantine bền trước khi checkpoint.

### Double và parallel merge

`Collectors.summarizingDouble` hoặc `averagingDouble` có thể bị ảnh hưởng bởi **thứ tự cộng**, đặc biệt trong parallel stream. Java có các kỹ thuật cải thiện sai số nhất định nhưng không có bảo đảm đồng nhất từng bit cho mọi thứ tự xử lý. Với số liệu cần precision tuyệt đối, chọn `BigDecimal`/quy tắc làm tròn và cùng kế hoạch merge, hoặc công bố sai số/tolerance rõ.

## 14. Lồng `teeing` khi cần hơn hai chỉ số

`teeing` có đúng **hai** downstream trực tiếp, nhưng một downstream có thể **lại là một teeing**:

```java
import java.util.Optional;
import java.util.Comparator;
import java.util.stream.Collectors;

record CountTotal(long count, long totalCents) {}
record TripleResult(CountTotal summary, Optional<Payment> largest) {}

TripleResult triple = payments.stream().collect(
    Collectors.teeing(
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Payment::amountCents),
            CountTotal::new
        ),
        Collectors.maxBy(
            Comparator.comparingLong(Payment::amountCents)
                .thenComparing(Payment::eventId)
        ),
        TripleResult::new
    )
);

if (triple.summary().count() != 4L
        || triple.summary().totalCents() != 5000L
        || !triple.largest().orElseThrow().eventId().equals("e2")) {
    throw new AssertionError("Wrong triple summary");
}
```

Điều này tránh duyệt nguồn hai hoặc ba lần và tạo value object rõ nghĩa. Tuy nhiên, khi lồng nhiều tầng, kiểu generic và error handling sẽ khó đọc. Với **count/sum/min/max của cùng cột**, `summarizingLong` có thể đơn giản hơn. Với hàng chục metric, custom `Collector` có accumulator và combiner rõ ràng thường dễ kiểm soát memory/overflow/replay hơn một cây `teeing` quá sâu.

## 15. Java 17 hoàn chỉnh: phân loại → làm giàu → tổng hợp bằng `teeing`

Ví dụ sau có thể lưu thành **`TeeCollectorsPipelineDemo.java`** và chạy bằng JDK 17. Dữ liệu gốc có **sáu** dòng, trong đó **năm** giao dịch hợp lệ và một dòng có `units=-1` cần loại theo validation policy. Năm giao dịch hợp lệ được normalize amount về cent, làm giàu với Catalog N:1 theo khóa `(tenantId,sku)` rồi nhóm theo tenant/category/giờ UTC.

Ta dùng `teeing` ở **ba ranh giới** khác nhau:

1. **Phân loại đầu vào:** nhánh 1 tạo danh sách normalized records hợp lệ; nhánh 2 đếm số dòng không hợp lệ. Cả hai nhận cùng một stream thô.
2. **Group/window:** nhánh 1 đếm event; nhánh 2 tính tổng `BigInteger` chính xác; merger tạo `GroupSummary`.
3. **Toàn batch:** dùng hai nhánh để tạo tổng kiểm chứng độc lập theo group và qua toàn bộ các sự kiện hợp lệ.

Ví dụ giữ `sourceSnapshotId` và `catalogSnapshotId` trong record kết quả, cố ý dùng những value objects bất biến. Nó **không** tự triển khai việc lưu rejected records, checkpoint hoặc transaction sink: đây là tầng tính toán, không phải một streaming engine.

### 15.1. Mã độc lập

```java
import java.math.BigInteger;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class TeeCollectorsPipelineDemo {
    private TeeCollectorsPipelineDemo() {}

    record RawSale(
        String eventId, String tenantId, String sku,
        long units, long unitPriceCents, Instant eventTime
    ) {}

    record SourceBatch(
        String sourceSnapshotId, List<RawSale> rows
    ) {
        SourceBatch {
            Objects.requireNonNull(sourceSnapshotId);
            if (sourceSnapshotId.isBlank()) {
                throw new IllegalArgumentException("Blank source snapshot");
            }
            rows = List.copyOf(rows);
        }
    }

    record ProductKey(String tenantId, String sku) {
        ProductKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Invalid product key");
            }
        }
    }

    record Catalog(
        String referenceSnapshotId,
        Map<ProductKey, String> categoryByProduct
    ) {
        Catalog {
            Objects.requireNonNull(referenceSnapshotId);
            categoryByProduct = Map.copyOf(categoryByProduct);
        }
    }

    record CanonicalSale(
        String eventId, ProductKey key,
        long amountCents, Instant eventTime
    ) {}

    record EnrichedSale(
        CanonicalSale sale, String category
    ) {}

    record WindowKey(
        String tenantId, String category, Instant hourStart
    ) {}

    record GroupSummary(long eventCount, BigInteger totalCents) {
        GroupSummary {
            Objects.requireNonNull(totalCents);
            if (eventCount < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }
    }

    record Classified(
        List<CanonicalSale> accepted,
        long rejectedCount
    ) {
        Classified {
            accepted = List.copyOf(accepted);
            if (rejectedCount < 0) {
                throw new IllegalArgumentException("Negative rejects");
            }
        }
    }

    record EventKey(String tenantId, String eventId) {}

    record BatchReport(
        String sourceSnapshotId,
        String catalogSnapshotId,
        long inputCount,
        long acceptedCount,
        long rejectedCount,
        GroupSummary total,
        Map<WindowKey, GroupSummary> groups
    ) {
        BatchReport {
            groups = Map.copyOf(groups);
        }
    }

    static boolean isValid(RawSale raw) {
        return raw != null
            && raw.eventId() != null && !raw.eventId().isBlank()
            && raw.tenantId() != null && !raw.tenantId().isBlank()
            && raw.sku() != null && !raw.sku().isBlank()
            && raw.eventTime() != null
            && raw.units() > 0
            && raw.unitPriceCents() >= 0;
    }

    static CanonicalSale normalize(RawSale raw) {
        if (!isValid(raw)) {
            throw new IllegalArgumentException("Invalid sale");
        }
        ProductKey key = new ProductKey(
            raw.tenantId().strip(),
            raw.sku().strip().toUpperCase(Locale.ROOT)
        );
        long cents = Math.multiplyExact(
            raw.units(), raw.unitPriceCents()
        );
        return new CanonicalSale(
            raw.eventId(), key, cents, raw.eventTime()
        );
    }

    static Classified classify(SourceBatch input) {
        // CẢ HAI downstream nhận cùng mỗi RawSale.
        return input.rows().stream().collect(Collectors.teeing(
            Collectors.filtering(
                TeeCollectorsPipelineDemo::isValid,
                Collectors.mapping(
                    TeeCollectorsPipelineDemo::normalize,
                    Collectors.toList()
                )
            ),
            Collectors.filtering(
                raw -> !isValid(raw),
                Collectors.counting()
            ),
            Classified::new
        ));
    }

    static void checkBusinessIds(List<CanonicalSale> accepted) {
        Set<EventKey> seen = new HashSet<>();
        for (CanonicalSale sale : accepted) {
            EventKey key = new EventKey(
                sale.key().tenantId(), sale.eventId()
            );
            if (!seen.add(key)) {
                throw new IllegalStateException(
                    "DUPLICATE_EVENT_ID: " + key
                );
            }
        }
    }

    static List<EnrichedSale> enrich(
            List<CanonicalSale> accepted, Catalog catalog) {
        return accepted.stream().map(sale -> {
            String category =
                catalog.categoryByProduct().get(sale.key());
            if (category == null) {
                throw new IllegalStateException(
                    "MISSING_REFERENCE: " + sale.key()
                );
            }
            return new EnrichedSale(sale, category);
        }).toList();
    }

    static GroupSummary aggregateWhole(
            List<EnrichedSale> enriched) {
        // Một traversal: count + tổng số cent chính xác.
        return enriched.stream().collect(Collectors.teeing(
            Collectors.counting(),
            Collectors.reducing(
                BigInteger.ZERO,
                e -> BigInteger.valueOf(
                    e.sale().amountCents()
                ),
                BigInteger::add
            ),
            GroupSummary::new
        ));
    }

    static Map<WindowKey, GroupSummary> aggregateWindows(
            List<EnrichedSale> enriched) {
        Map<WindowKey, GroupSummary> result = enriched.stream()
            .collect(Collectors.groupingBy(
                e -> new WindowKey(
                    e.sale().key().tenantId(),
                    e.category(),
                    e.sale().eventTime()
                        .truncatedTo(ChronoUnit.HOURS)
                ),
                Collectors.teeing(
                    Collectors.counting(),
                    Collectors.reducing(
                        BigInteger.ZERO,
                        e -> BigInteger.valueOf(
                            e.sale().amountCents()
                        ),
                        BigInteger::add
                    ),
                    GroupSummary::new
                )
            ));
        return Map.copyOf(result);
    }

    static BatchReport run(SourceBatch input, Catalog catalog) {
        Classified classified = classify(input);
        checkBusinessIds(classified.accepted());

        List<EnrichedSale> enriched =
            enrich(classified.accepted(), catalog);
        GroupSummary total = aggregateWhole(enriched);
        Map<WindowKey, GroupSummary> groups =
            aggregateWindows(enriched);

        long groupedCount = 0L;
        BigInteger groupedCents = BigInteger.ZERO;
        for (GroupSummary group : groups.values()) {
            groupedCount = Math.addExact(
                groupedCount, group.eventCount()
            );
            groupedCents = groupedCents.add(
                group.totalCents()
            );
        }

        if (groupedCount != total.eventCount()
                || !groupedCents.equals(total.totalCents())
                || Math.addExact(
                    (long) classified.accepted().size(),
                    classified.rejectedCount()
                ) != input.rows().size()) {
            throw new IllegalStateException(
                "INPUT_GROUP_RECONCILIATION_FAILED"
            );
        }

        return new BatchReport(
            input.sourceSnapshotId(),
            catalog.referenceSnapshotId(),
            input.rows().size(),
            classified.accepted().size(),
            classified.rejectedCount(),
            total, groups
        );
    }

    public static void main(String[] args) {
        Instant ten = Instant.parse("2026-11-28T10:10:00Z");
        Instant eleven = Instant.parse("2026-11-28T11:10:00Z");

        SourceBatch input = new SourceBatch(
            "source-S1",
            List.of(
                new RawSale("e1", "T1", " sku-a ", 2, 500, ten),
                new RawSale("e2", "T1", "SKU-B", 1, 2500,
                            ten.plusSeconds(600)),
                new RawSale("e3", "T2", "SKU-A", 3, 300,
                            ten.plusSeconds(1200)),
                new RawSale("e4", "T1", "SKU-A", 1, 500, eleven),
                new RawSale("e5", "T1", "SKU-B", 4, 100,
                            ten.plusSeconds(2400)),
                new RawSale("bad", "T1", "SKU-Z", -1, 100, ten)
            )
        );

        Catalog catalog = new Catalog(
            "catalog-v7",
            Map.of(
                new ProductKey("T1", "SKU-A"), "BOOK",
                new ProductKey("T1", "SKU-B"), "OFFICE",
                new ProductKey("T2", "SKU-A"), "DEVICE"
            )
        );

        BatchReport report = run(input, catalog);
        Instant tenStart = ten.truncatedTo(ChronoUnit.HOURS);
        Instant elevenStart =
            eleven.truncatedTo(ChronoUnit.HOURS);

        if (report.inputCount() != 6L
                || report.acceptedCount() != 5L
                || report.rejectedCount() != 1L
                || !report.total().equals(
                    new GroupSummary(
                        5L, BigInteger.valueOf(5300L)
                    )
                )
                || report.groups().size() != 4
                || !new GroupSummary(
                    2L, BigInteger.valueOf(2900L)
                ).equals(report.groups().get(
                    new WindowKey("T1", "OFFICE", tenStart)
                ))
                || !new GroupSummary(
                    1L, BigInteger.valueOf(1000L)
                ).equals(report.groups().get(
                    new WindowKey("T1", "BOOK", tenStart)
                ))
                || !new GroupSummary(
                    1L, BigInteger.valueOf(500L)
                ).equals(report.groups().get(
                    new WindowKey("T1", "BOOK", elevenStart)
                ))
                || !new GroupSummary(
                    1L, BigInteger.valueOf(900L)
                ).equals(report.groups().get(
                    new WindowKey("T2", "DEVICE", tenStart)
                ))) {
            throw new AssertionError("Incorrect teeing pipeline");
        }

        // Khi nguồn/transform/reference giống nhau, kết quả phải
        // có cùng value theo hợp đồng deterministic của bài toán.
        if (!report.equals(run(input, catalog))) {
            throw new AssertionError("Replay changed computation");
        }
        System.out.println(
            "6 input, 5 accepted, 1 rejected, 5300 cents, 4 groups"
        );
    }
}
```

### 15.2. Mỗi chỗ dùng `teeing` giải quyết một nhu cầu khác

| Vị trí | Downstream 1 | Downstream 2 | Merger |
|---|---|---|---|
| `classify` | `filtering(valid,mapping(normalize,toList))` | `filtering(invalid,counting)` | `Classified` |
| `aggregateWhole` | `counting()` | `reducing(BigInteger.ZERO,amount,add)` | `GroupSummary` |
| `aggregateWindows` | `counting()` mỗi nhóm | `reducing(...BigInteger...)` mỗi nhóm | `GroupSummary` theo `WindowKey` |

**Không nhầm:** cùng một `classify` chỉ duyệt input raw **một lượt logic qua terminal `collect`**, nhưng toàn chương trình còn các lượt xử lý normalize/enrich/aggregate/đối soát riêng. `teeing` không gộp tất cả pipeline thành một lượt duy nhất xuyên qua mọi stage.

### 15.3. Vì sao dùng `BigInteger` cho tổng tiền?

`CanonicalSale.amountCents` là `long` vì một giao dịch trong mô hình này có giới hạn hợp lệ sau `Math.multiplyExact`. Tuy nhiên **tổng của nhiều giao dịch** có thể vượt `long`. `BigInteger` tránh overflow trong phép cộng tổng; `Math.addExact` vẫn được dùng cho count merge/đối soát khi phù hợp.

Nếu domain quy định tổng luôn nằm trong `long` và cần tối ưu allocation, có thể dùng custom collector checked sum; chọn chiến lược sau khi xác định bounds. **Không đổi tiền sang `double`** chỉ để có phép tổng “không âm” trên dữ liệu lớn.

### 15.4. Còn thiếu gì trong production?

- `SourceBatch` và `Catalog` là snapshot **trong Java heap**, không phải checkpoint/file đã commit. Một restart không tự khôi phục state này.
- Chưa có cơ chế lưu reject/quarantine; `rejectedCount=1` không đủ để giải quyết nghĩa vụ xử lý dữ liệu lỗi.
- `checkBusinessIds` chỉ kiểm trùng trong **batch hiện tại**. Replay cùng event ở batch khác cần marker/dedup/CDC revision bền hoặc source snapshot đã chuẩn hóa.
- `Math.multiplyExact` ném lỗi khi một event valid về schema nhưng overflow: theo policy cần fail chunk hoặc phân loại số liệu sai; demo chọn fail-fast.
- `Catalog` chưa có effective-time/as-of join, revision/tombstone; ví dụ chỉ có một snapshot N:1 có sẵn.
- Grouping theo giờ ở đây là **UTC** trên input đã có, không có streaming watermark, allowed lateness hay late UPDATE.
- Chưa có idempotent sink/output version. `report.equals(...)` chứng minh **tính lặp lại của tính toán trên cùng snapshot**, không chứng minh exactly-once khi ghi DB/warehouse.
- `BigInteger` đảm bảo tổng chính xác nhưng không giải quyết việc một event hợp lệ bị **nhân hai lần vì join N:M** hoặc source duplicate.

## 16. `teeing` và tài nguyên bộ nhớ của hai downstream

Một misconception thường gặp: vì upstream chỉ được duyệt một lần nên `teeing` chắc chắn tiết kiệm **cả** bộ nhớ. Thực tế, bộ nhớ được giữ bởi **cả hai accumulator downstream**, cùng tồn tại cho tới khi kết thúc:

| Hai downstream | Thông thường giữ gì? | Rủi ro |
|---|---|---|
| `counting + summingLong` | Hai số/trạng thái nhỏ | Tổng có thể overflow |
| `counting + minBy` | Một count và một object min | Object min mutable thì alias có thể đổi |
| `toList + counting` | **Toàn bộ danh sách** + count | O(n) memory, dễ OOM |
| `toSet(eventId) + summingLong` | Set nhiều ID + tổng | High cardinality/memory; total vẫn đếm duplicates |
| `groupingBy(key,teeing(count,sum))` | Một trạng thái cho **mỗi key** | Key cardinality/hot key |
| `teeing(groupingBy(...),groupingBy(...))` | **Hai map** theo các chiều | Nhiều phiên bản state, overhead lớn |
| `filtering(valid,toList) + filtering(invalid,toList)` | Cả hai nhóm rows | Materialize gần như toàn nguồn |
| `reducing(BigInteger) + counting` | BigInteger accumulator + count | Allocation và phép cộng big integer |

**Một traversal không đồng nghĩa “không materialize”.** Nếu một downstream là `toList`, nó vẫn có thể giữ mọi row. Với nguồn lớn, chọn aggregate có bộ nhớ bounded, chia chunk, spill/snapshot khi cần hoặc đặt quota theo số bytes/key.

### Tại sao `teeing(toList(), toSet(), ...)` thường không phải lựa chọn tốt?

Nó có thể cần gần **hai bản cấu trúc lưu trữ** cho cùng hàng triệu phần tử. Nếu cả list và set là nghĩa vụ thật, có thể chấp nhận hoặc thiết kế data structure chia sẻ an toàn; nếu chỉ cần count+distinctCount, có thể dùng `counting + mapping(eventId,toSet)` và không tạo list. Tuy nhiên set vẫn tăng theo cardinality và phải có retention/approximation policy nếu dữ liệu vô hạn.

### Khi nào chọn hai lượt duyệt thay vì `teeing`?

Nếu nguồn là collection nhỏ, không đắt và có thể đọc lại ổn định, hai phép `collect` riêng có thể **dễ hiểu hơn**. Nếu hai phép thống kê có nhu cầu scheduling/resource khác nhau hoặc một phép cần sort/materialize, việc gộp cứng có thể gây memory pressure và coupling không cần thiết. Tối ưu **chỉ một lượt đọc nguồn** có giá trị nhất khi dữ liệu one-shot/đọc I/O đắt và hai downstream được thiết kế gọn.

## 17. Collector hoạt động thế nào khi stream chạy song song?

Một `Collector` thường có bốn thành phần:

1. **Supplier** tạo accumulator mới.
2. **Accumulator** nhận từng phần tử và cập nhật state nội bộ.
3. **Combiner** hợp nhất hai accumulator khi thực thi song song.
4. **Finisher** chuyển state thành kết quả cuối.

`teeing` tổ chức **hai bộ state con**. Ở mỗi leaf task, phần tử logic đi qua accumulator của cả hai downstream; khi kết hợp các task, collector kết hợp state của **nhánh thứ nhất với nhánh thứ nhất**, **nhánh thứ hai với nhánh thứ hai**, rồi mới áp dụng `finisher/merger` để tạo kết quả cuối.

```text
Partition A                    Partition B
    |                              |
    v                              v
  teeing                         teeing
  /   \                          /   \
countA sumA                   countB sumB
   \   /                         \   /
   partial states              partial states
          \                    /
           combine each downstream
                    |
          (countA+countB, sumA+sumB)
                    |
                   merger
                    |
              CountAndTotal
```

**Không** hiểu `merger` của `teeing` là combiner xử lý mọi partial result của parallel stream. `merger` làm việc sau khi các downstream đã hoàn tất thu thập; yêu cầu kết hợp đúng trong parallel phụ thuộc **combiner của từng downstream**.

### Một bài kiểm tra song song

```java
import java.math.BigInteger;
import java.util.List;
import java.util.stream.Collectors;

record Stats(long count, BigInteger sum) {}

List<Long> amounts = List.of(100L, 200L, 300L, 400L);
var collector = Collectors.teeing(
    Collectors.counting(),
    Collectors.reducing(
        BigInteger.ZERO, BigInteger::valueOf, BigInteger::add
    ),
    Stats::new
);

Stats sequential = amounts.stream().collect(collector);
Stats parallel = amounts.parallelStream().collect(collector);

if (!sequential.equals(new Stats(4L, BigInteger.valueOf(1000L)))
        || !parallel.equals(sequential)) {
    throw new AssertionError("Parallel collector changed result");
}
```

Ví dụ an toàn cho tổng vì `BigInteger::add` **kết hợp theo phép cộng chính xác** và có identity `0`. Nếu thay bằng một reducer phụ thuộc thứ tự, ghi vào state bên ngoài, hoặc dùng số thực có rounding, kết quả parallel có thể khác.

### Các đặc tính `Collector.Characteristics`

Trong Java 17, `teeing` có đặc tính được suy ra từ **cả hai downstream**:

- **`CONCURRENT`:** chỉ khi cả hai downstream có đặc tính tương ứng theo contract.
- **`UNORDERED`:** chỉ khi cả hai downstream có thể bỏ thứ tự.
- **`IDENTITY_FINISH`:** **không** có trong collector `teeing` vì còn cần gộp hai downstream result bằng `merger`.

Không dựa vào một downstream `toConcurrentMap` để mặc định toàn `teeing` là concurrent; nhánh còn lại cũng phải phù hợp. Đồng thời, có collector không `CONCURRENT` **không có nghĩa `parallelStream().collect(...)` bị cấm**: framework có thể duy trì các accumulator riêng cho từng task rồi hợp nhất.

### Concurrency của collector khác thread-safety của object đầu vào

Nếu các `Payment` tham chiếu tới object mutable được một thread khác sửa trong lúc collect, dù downstream collectors thread-safe, kết quả vẫn có thể không nhất quán. Tạo immutable snapshot đầu vào hoặc bảo vệ ownership/synchronization **trước** parallel collect. Đặc biệt, một mapper `p -> p.mutableBalance.get()` có thể thấy giá trị khác nhau giữa hai nhánh nếu bên ngoài còn thay đổi state.

## 18. Quy tắc reduction: associative, stateless và non-interfering

Một reduction parallel đáng tin cậy cần:

- **Phần tử đầu vào ổn định** trong lúc xử lý.
- **Accumulator** phù hợp với collector contract; không chia sẻ một `ArrayList`/`HashMap` tự tạo giữa các task.
- **Combiner** ghép state không làm mất count/sum hoặc nhân dữ liệu.
- **Identity** phù hợp với phép toán và trạng thái rỗng.
- **Không phụ thuộc vào lịch thực thi** khi business đòi kết quả deterministic.

Phản ví dụ cố tình sai:

```java
import java.util.ArrayList;
import java.util.List;

List<Long> shared = new ArrayList<>();

// SAI: side effect vào một ArrayList dùng chung:
// payments.parallelStream()
//     .peek(p -> shared.add(p.amountCents()))
//     .collect(Collectors.teeing(
//         Collectors.counting(),
//         Collectors.summingLong(Payment::amountCents),
//         CountAndTotal::new
//     ));
```

`peek` có thể chạy ở nhiều thread, bị short-circuit/optimization trong các tình huống khác, và shared `ArrayList` không thread-safe. Thay vì dùng side effect để giữ bằng chứng, hãy thiết kế **downstream collector thực sự tạo kết quả** và đóng băng dữ liệu sau khi hoàn tất.

### `forEachOrdered` không giải quyết giao dịch

Với một stream có encounter order, `forEachOrdered` có thể bảo toàn thứ tự action, nhưng **không làm ghi HTTP/DB bên trong trở thành atomic hay idempotent**. Khi job crash sau commit trước checkpoint, cùng event vẫn có thể được gửi lại. `teeing` chỉ giải quyết phép thu thập dữ liệu, không phải ranh giới commit.

### Hai downstream không nên tương tác qua side effects

Đừng viết nhánh A cập nhật `static long count` rồi nhánh B đọc `count` để tính average trong cùng `teeing`. Thứ tự accumulator của hai downstream **không được xem như một kênh phối hợp nghiệp vụ**, nhất là khi chạy parallel. Hãy cho A trả count, B trả sum, rồi tính average trong **merger** khi đã có cả hai kết quả.

## 19. Khi hai downstream có trạng thái khác nhau về thứ tự

Một nhánh có thể phụ thuộc encounter order, nhánh khác không:

```java
import java.util.List;
import java.util.stream.Collectors;

record CountAndIds(long count, List<String> ids) {
    CountAndIds {
        ids = List.copyOf(ids);
    }
}

CountAndIds result = payments.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            Payment::eventId, Collectors.toList()
        ),
        CountAndIds::new
    )
);
```

Với **ordered source**, collector `toList` có hợp đồng giữ encounter order phù hợp, còn `counting` không cần quan tâm thứ tự. Nếu chuyển upstream thành `unordered()`, kết quả list IDs có thể thay đổi thứ tự; không dựa vào nó để lập hash/canonical JSON. Khi cần output deterministic, hãy **sort IDs theo business key** trước khi serialize:

```java
List<String> stableIds = result.ids().stream()
    .sorted()
    .toList();
```

Một tập `Set.copyOf` hoặc `toSet` không mặc định cung cấp encounter order ổn định. Với số liệu phân tán cần checksum giống nhau, cần canonical form cho keys, timestamp, numeric precision, null và encoding; sort list **chỉ giải quyết một phần** bài toán tái lập.

## 20. One-shot stream, I/O và `teeing`

Một stream đã có terminal operation thì không dùng lại:

```java
import java.util.stream.Stream;
import java.util.stream.Collectors;

Stream<String> lines = Stream.of("a", "bb", "ccc");
var output = lines.collect(Collectors.teeing(
    Collectors.counting(),
    Collectors.summingLong(String::length),
    CountAndTotal::new
));

// SAI: lines.count() sau collect là tái sử dụng stream.
```

`summingLong(String::length)` phù hợp với record `CountAndTotal(long,long)`, tránh dùng tổng kiểu `int` khi file lớn. Nếu cần chạy một terminal khác, phải tạo một stream **mới** từ nguồn đã ổn định:

```java
CountAndTotal lineStats = Stream.of("a", "bb", "ccc")
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(String::length),
        CountAndTotal::new
    ));
```

### Khi đầu vào là file

`Files.lines` trả `Stream<String>` gắn với file handle. Đọc một lượt và **đóng tài nguyên**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;
import java.util.stream.Collectors;

static CountAndTotal linesAndUtf16Units(Path path)
        throws IOException {
    try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.collect(Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(String::length),
            CountAndTotal::new
        ));
    }
}
```

`String.length()` là số **UTF-16 code units** trên từng dòng, không phải byte size file hay Unicode code points. Để đo byte size hoặc code points, phải thay metric và xác định có tính newline/encoding hay không.

### Một lượt collect không tự tạo snapshot nguồn

Nếu file đang bị process khác sửa khi đọc, việc chỉ gọi `teeing` một lần **không tự đảm bảo snapshot nhất quán**. Nếu cần kết quả có thể replay, phải chốt file version/cutoff hoặc manifest và lưu provenance. Khi lỗi I/O xảy ra giữa terminal operation, **không** checkpoint phần input chưa được giải quyết; nếu đã gây side effect theo từng dòng, cần idempotency để replay an toàn.

## 21. Batch chunk: kết hợp partial summaries không giống collect lại toàn bộ

Với một batch lớn, dữ liệu được chia thành chunk. Mỗi chunk có thể chạy:

```text
Chunk C0:  count=2, sum=3000
Chunk C1:  count=1, sum=500
Chunk C2:  count=1, sum=1500

Final:     count=4, sum=5000
```

Khi tất cả chunk đã xác nhận hợp lệ, các partial summaries **có thể được hợp nhất** bằng phép:

\[
 (n_1,s_1) \oplus (n_2,s_2) = (n_1+n_2,\ s_1+s_2).
\]

Phép này có identity `(0,0)` và associative theo toán học, nên phù hợp với parallel/distributed reduction khi sử dụng kiểu số đủ chính xác. Tuy nhiên **kết quả đã nhận từ `teeing` của mỗi chunk** không tự mang idempotency marker; nếu C1 phát lại và merger cộng thêm lần hai, tổng sẽ sai.

### Java 17: merge partials theo ID sau khi kiểm uniqueness

```java
import java.math.BigInteger;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

record Partial(String chunkId, long count,
               BigInteger sumCents) {}
record ExactTotal(long count, BigInteger sumCents) {}

List<Partial> confirmed = List.of(
    new Partial("C0", 2L, BigInteger.valueOf(3000L)),
    new Partial("C1", 1L, BigInteger.valueOf(500L)),
    new Partial("C2", 1L, BigInteger.valueOf(1500L))
);

Set<String> seen = new HashSet<>();
for (Partial p : confirmed) {
    if (!seen.add(p.chunkId())) {
        throw new IllegalStateException(
            "Duplicate committed chunk: " + p.chunkId()
        );
    }
}

ExactTotal total = confirmed.stream().collect(
    Collectors.teeing(
        Collectors.summingLong(Partial::count),
        Collectors.reducing(
            BigInteger.ZERO, Partial::sumCents, BigInteger::add
        ),
        ExactTotal::new
    )
);

if (total.count() != 4L
        || !total.sumCents().equals(BigInteger.valueOf(5000L))) {
    throw new AssertionError("Wrong chunk merge");
}
```

Đây là kiểm uniqueness trong một **danh sách confirmed trong RAM**. Production cần biết mỗi partial đã **commit bền** dưới khóa `(runId,sourceSnapshotId,chunkId,transformVersion)` và có payload/commit receipt, rồi bảo vệ replay từ nguồn khác hoặc khi worker crash. Nếu `summingLong(Partial::count)` có thể vượt `long`, dùng checked reduction/`BigInteger` tương ứng; ở ví dụ, số chunk hữu hạn nhỏ.

### Chỉ nâng frontier qua những chunk liên tục đã xác nhận

Nếu C0 và C2 đã commit nhưng C1 vẫn chạy, `maxCompletedChunkId=C2` **không** chứng minh C1 đã xong. Khi checkpoint theo offset liên tục, frontier chỉ tiến qua chuỗi khoảng đã commit từ vị trí cũ. Một snapshot output được publish theo run phải có manifest/chunk coverage đầy đủ, không chỉ có một tổng cộng `teeing`.

## 22. Streaming window: `teeing` tạo snapshot, không duy trì state mãi mãi

`teeing` trên một micro-batch hữu hạn có thể tính `count` và `sum` cho mỗi window. Nhưng operator streaming thực tế có **state qua nhiều micro-batches**, watermark, late events và output revisions.

```text
Window W=(T1,BOOK,[10:00,10:05))
  e1 at 10:01 -> +1000
  e2 at 10:04 -> +2000
  watermark 10:05 -> INITIAL v1 (count=2,total=3000)
  e3 at 10:03 đến trễ, còn hạn -> +500
  watermark 10:06 -> UPDATE v2 (count=3,total=3500)
  watermark 10:07 -> FINAL v3 (count=3,total=3500)
```

Nếu consumer lấy `v1.total`, `v2.total`, `v3.total` rồi gọi `teeing(counting(),summingLong(...))`, nó sẽ đếm **ba snapshot** và cộng `10000`, sai doanh thu thực `3500`. Cần **versioned UPSERT** theo `(tenant,category,windowStart,windowEnd)` hoặc changelog/retraction; không coi mỗi bản UPDATE là một giao dịch độc lập.

### `teeing` không tự biết watermark

`groupingBy(WindowKey,teeing(...))` trong Java Stream:

- Chỉ biết những event đã có trong nguồn đầu vào lúc terminal chạy.
- Không có event-time timers, watermark, allowed lateness hay state backend tự động.
- Không tự xóa window state khi đã hết hạn nghiệp vụ.
- Không phát retraction khi entity chuyển group hoặc event cũ bị correction.
- Không chặn cùng event được phát lại từ broker ở lần xử lý sau.

Hãy dùng primitive/object collectors **bên trong** operator hoặc micro-batch, sau đó để runtime quản lý state, checkpoint, phiên bản output và nhánh late/rejected đúng contract.

### CDC correction phải rút đóng góp cũ

Một order `O9` sửa category BOOK→MEDIA, amount 1000→1500:

```text
old:  BOOK  +1000
new:  MEDIA +1500

Transition logic:
  BOOK  -= 1000
  MEDIA += 1500
  entityState[O9] = revision mới
```

Không thể chỉ tính `teeing` trên danh sách after-images mới rồi cộng vào tổng cũ; phải **trừ before-image**, thêm after-image và cập nhật revision trong một consistency boundary hoặc effect ledger idempotent. Nếu crash giữa hai cập nhật, có thể thiếu hoặc nhân doanh thu. Primitive collectors không cung cấp transaction cho keyed state/sink.

## 23. Phân tán: `teeing` là local reduction, không phải giao thức cluster

Khi pipeline chạy trên nhiều worker, mỗi worker có thể dùng `Collectors.teeing` để tính local metrics cho partition của mình:

```text
Source snapshot S1, catalog-v7
          |
          +------ partition P0 ------ Worker A
          |                             |
          |                     teeing(count, exactSum)
          |                             |
          |                       Partial(P0,v4)
          |
          +------ partition P1 ------ Worker B
          |                             |
          |                     teeing(count, exactSum)
          |                             |
          |                       Partial(P1,v4)
          |
          +------ partition P2 ------ Worker C
                                        |
                                teeing(count, exactSum)
                                        |
                                  Partial(P2,v4)
                                         |
                                         v
                    verify snapshot/version/partition IDs
                                         |
                                         v
                              exactly one accepted
                              partial per partition
                                         |
                                         v
                            merge + publish snapshot
```

**Dùng `parallelStream()` trong Worker A không đồng nghĩa đã phân tán sang B và C.** Stream API tiêu chuẩn không quản lý network shuffle, worker rescale, cluster consensus, broker offsets, lease hoặc checkpoint.

### Partial summary phải có provenance

Một record thực tế có thể gồm:

```text
PartialSummary {
  datasetId
  tenantId
  sourceSnapshotId
  sourcePartition
  offsetRange = [fromInclusive,toExclusive)
  transformVersion
  referenceSnapshotId
  resultGrain
  count
  totalCents
  payloadChecksum
  attemptId
  commitReceipt
}
```

**`attemptId` không phải khóa lũy đẳng nghiệp vụ.** Khi worker A bị restart, nó có thể gửi lại partial của cùng `(run,partition,offsetRange,transformVersion)` với attempt mới. Nếu nơi nhận gộp cả hai, KPI bị nhân. Cần khóa theo đơn vị hiệu lực bền, kiểm **same key/same payload → replay**, **same key/different payload → conflict**, rồi chỉ merge một lần.

### Fencing khi đổi owner

Nếu worker A giữ epoch 7 và B được cấp epoch 8 sau rebalance, A có thể tỉnh lại từ pause rồi gửi partial cũ. Sink/coordinator cần kiểm owner epoch hoặc output version ở ranh giới có hiệu lực; một lock trong RAM của A không đủ. Tuy nhiên **fencing không thay event dedup**: cùng event được đọc lại dưới owner epoch mới vẫn phải được chống nhân theo business event hoặc partial key.

### Không giả định số lượng partial theo max offset

P0 và P2 hoàn tất, P1 chưa hoàn tất: `maxOffset(P2)` không chứng minh toàn snapshot đã xong. Phải biết **tập partition/range bắt buộc** và commit receipts của chúng; khi cần source offset frontier tuần tự, chỉ nâng qua các khoảng liên tục đã xác nhận. Kết quả `teeing` có thể hoàn hảo trên hai partial hiện có nhưng vẫn **thiếu một partition**.

## 24. `teeing` có thay thế idempotent sink hoặc transaction không?

Không. Ví dụ:

```text
Read chunk C0
  -> teeing(count, sum) = (2, 3000)
  -> DB UPSERT/CREDIT
  -> backend COMMIT thành công
  -> client timeout trước ACK
  -> checkpoint vẫn ở đầu C0
  -> restart đọc lại C0
  -> teeing(count,sum) = (2,3000) lần nữa
```

**Hai lần tính ra cùng kết quả không đồng nghĩa chỉ một tác động ở sink.** Nếu sink dùng `UPDATE total=total+3000` không có operation key, replay có thể cộng hai lần. Có thể dùng:

- **Versioned UPSERT** theo `(tenant,group,windowStart,windowEnd)` và `resultVersion`.
- **Transaction + processed operation marker** cho phép tăng delta không lũy đẳng tự nhiên.
- **Transactional outbox/inbox** nếu ghi DB rồi phát broker hay consumer nhận message có thể lặp.
- **Staging immutable + manifest/active pointer** khi công bố một batch nhiều file.
- **Checkpoint phối hợp** và sink receipt/commit protocol khi engine hỗ trợ.

`teeing` nằm **trong bước tính toán**, không quyết định khi nào consumer nên ACK nguồn.

### Commit output trước checkpoint cần replay an toàn

Nếu hai hệ không có transaction chung, thứ tự output commit rồi checkpoint có thể tạo cửa sổ replay sau crash; **idempotent sink** là cách xử lý thường dùng. Nếu checkpoint đi trước output, crash có thể làm mất dữ liệu. Với output và progress cùng một database, có thể cân nhắc commit chúng trong một transaction, kiểm trạng thái/offset bằng CAS.

### Result snapshot và các phiên bản cập nhật

Một lần `teeing` trên window v1 tạo `CountAndTotal(2,3000)`; lần khác sau late event tạo v2 `(3,3500)`. Nếu lưu hai record theo `(windowKey,resultVersion)`, consumer phải hiểu **đó là changelog**. Nếu lưu bảng trạng thái, một versioned UPSERT sẽ thay v1 bằng v2. Không cộng `3000+3500` rồi nói doanh thu cửa sổ là 6500.

## 25. Hiệu năng, kiểm thử thực địa và giới hạn tài nguyên

Với hai phép thống kê độc lập, `teeing` thường **tiết kiệm một lượt duyệt nguồn** so với gọi hai terminal `collect` tách rời trên cùng collection. Nhưng điều này không bảo đảm giảm một nửa thời gian:

- **Mapper/predicate có thể chạy hai lần:** `teeing(filtering(isValid,A),filtering(!isValid,B))` có thể đánh giá `isValid` ở **hai downstream**. Nếu validation tốn chi phí, có thể gắn kết quả validation một lần ở upstream `map`.
- **Hai accumulator tồn tại đồng thời:** `toList`, `toSet` hoặc `groupingBy` có thể làm memory tăng theo số phần tử/key.
- **Merger vẫn phải thực hiện:** nếu merger sort list, ghi file hay làm network I/O, cost không còn nhỏ.
- **Boxing/generic state:** count/`BigInteger`/Optional và record outputs có overhead; cần đo với JDK/workload thật.
- **Parallel overhead:** tách task, combiner và memory pressure có thể làm nhỏ lợi ích.
- **I/O bottleneck:** nếu phần đắt nhất là đọc DB hoặc ghi sink, microbenchmark của `teeing` trong RAM chưa phản ánh throughput production.

### Validate một lần nếu hai nhánh cùng cần kết quả

Trong ví dụ ở mục 6, `isValid` được gọi độc lập bởi hai downstream cho cùng row. Với validation thuần, kết quả vẫn đúng; với validation stateful hoặc không deterministic, hai nhánh có thể phân loại **mâu thuẫn**. Có thể chuẩn bị một record immutable:

```java
record Decision(Incoming input, boolean valid) {}

var decisions = input.stream().map(row ->
    new Decision(row, row.valid())
);

Audit consistent = decisions.collect(Collectors.teeing(
    Collectors.filtering(
        d -> !d.valid(), Collectors.counting()
    ),
    Collectors.filtering(
        Decision::valid,
        Collectors.summingLong(d -> d.input().amountCents())
    ),
    Audit::new
));
```

Trong trường hợp validation thực sự phức tạp, thay `row.valid()` bằng một **hàm kiểm dữ liệu thuần** trả `ValidationResult`; giữ reason/error code cho nhánh rejected. **Không** dùng một biến đếm shared được chỉnh trong predicate để định nghĩa đồng thời hai nhánh, vì khi chạy parallel thứ tự không bảo đảm và có data race.

### Đo thứ gì?

| Chỉ số | Giúp quyết định |
|---|---|
| Read I/O time và số lần duyệt source | `teeing` có lợi khi tránh lần đọc thứ hai không? |
| CPU/allocations/GC | Hai collector có tạo nhiều object hơn custom accumulator không? |
| Peak heap | `toList`/`toSet`/`groupingBy` có giữ quá nhiều dữ liệu không? |
| Key cardinality/hot key | Có nhóm rất lớn gây skew, memory spikes không? |
| Completion latency p95/p99 | Parallelism và merger có làm tail latency xấu không? |
| Sink confirmed throughput | Có thật sự xuất kết quả bền nhanh hơn không? |
| Checkpoint size/recovery duration | Trạng thái lưu/restore có đáp ứng SLA không? |
| Replay/conflict/unknown commit counts | Có nhân tác động khi lỗi hay retry không? |
| Precision/overflow incidents | Numeric policy đã được kiểm soát chưa? |

Đừng tối ưu bằng cách bỏ **event IDs, tenant keys, result versions** khỏi luồng trước khi dedup/join chỉ để giảm allocations. Chi phí khắc phục số liệu sai có thể lớn hơn nhiều so với tiết kiệm một vài wrapper objects.

## 26. Những lỗi thường gặp và cách sửa

| Lỗi/giả định | Hậu quả | Cách sửa |
|---|---|---|
| Nghĩ `teeing` chia input thành hai nửa | Count/sum không theo yêu cầu | Nhớ mỗi downstream nhận **cùng phần tử** |
| Cả hai downstream cùng mutate một shared `ArrayList` | Data race, nondeterminism | Stateful work qua collector riêng, không side effect shared |
| Đặt effect/DB write vào `merger` | Retry/commit không rõ, coupling logic | Ghi qua idempotent sink **sau** collect |
| Gọi `sum()` rồi `count()` trên cùng Stream | Single-use violation | Dùng `teeing`, `summarizing*` hoặc tạo stream mới |
| Nhánh downstream đầu dùng `toList` trên hàng triệu rows | OOM dù chỉ duyệt source một lần | Chọn bounded collector/chunk/spill |
| `summingLong` cho tiền không kiểm bounds | Wrap-around âm thầm | `BigInteger`/checked arithmetic |
| `averagingDouble` cho empty group và tự hiểu 0 là giá trị | NO_DATA bị che | Giữ count + Optional/result status |
| Dùng `teeing` để dedup sau khi đã cộng duplicate | Tổng đã nhân | Dedup/validate event identity trước cả hai nhánh |
| `toSet(eventId)` và `summingLong(amount)` rồi coi sum unique | Set và sum dùng multiplicity khác | Dedup upstream hoặc collector có keyed state |
| Group chỉ theo `category` | Trộn tenant/window | Dùng immutable composite group key |
| Gọi `teeing` trên rows sau join N:M rồi coi đó là fact total | Double count do fan-out | Chọn đúng grain hoặc allocation rule |
| Nhận `minBy/maxBy` mà bỏ Optional empty | Exception hoặc fake row | Thiết kế empty semantics |
| Dựa vào thứ tự iteration của map/set | Checksum không tái lập | Sort canonical trước serialize |
| Dùng `parallel` cho reducer có side effect | Race hoặc khác kết quả | Associative/stateless collector, test parallel |
| Hai downstream dùng validation có side effect | Hai nhánh quyết định khác nhau | Validate một lần thành immutable decision |
| Kết hợp `DoubleSummaryStatistics` từ nhiều partition rồi giả định bit-identical | Sai số rounding khác | Precision/tolerance và thứ tự merge rõ |
| Partial chunk retry tạo partial ID mới | Merge cùng dữ liệu hai lần | Stable operation/chunk key + marker |
| Sau `teeing` gọi checkpoint trước sink commit | Mất output khi crash | Commit theo giao thức, replay idempotent |
| Dùng `teeing` như streaming engine | Không có watermark/state restore | Runtime/state/checkpoint riêng |
| Không giữ reference snapshot version khi join | Replay cho kết quả khác | Pin catalog version/as-of semantics |

### Chẩn đoán theo bản chất lỗi

Một báo cáo sai có thể do nhiều nguyên nhân độc lập:

1. **Numeric:** overflow, rounding, `NaN`/Infinity.
2. **Identity:** duplicate event, same-key payload conflict.
3. **Grain:** group key thiếu tenant/window hoặc join fan-out.
4. **State/time:** late update, CDC revision cũ hoặc session merge.
5. **Commit:** sink đã commit nhưng checkpoint chưa, timeout outcome không rõ.
6. **Resource:** quá nhiều key, list, future hoặc pending I/O.

`teeing` chỉ giải quyết bài toán **kết hợp hai phép thu thập trên cùng stream**, không sửa thay các nhóm lỗi còn lại.

## 27. Ma trận kiểm thử cho `Collectors.teeing`

Một bài kiểm thử chỉ có ba phần tử rồi in hai con số chưa bao phủ được việc collector chạy song song, rỗng input, không đồng nhất sau join hoặc replay chunk. Nên kiểm ở **ba lớp**: kết quả thu thập trong Java, tính đúng đắn dữ liệu sau transform/join/group, và hiệu lực/khôi phục khi output được lưu bền.

| Ca | Input / lỗi mô phỏng | Kết quả mong đợi |
|---|---|---|
| `counting+summingLong` cơ bản | 1000,2000,500,1500 | count 4, sum 5000 |
| Empty stream | Không có `Payment` | count 0, total 0, average missing |
| Một event hợp lệ | `e1=1000` | count 1, total 1000 |
| Amount bằng 0 | Một dòng amount=0 hợp lệ | Count tăng, total không tăng |
| Refund/delta âm | Payment adjustment -500 theo policy | Total âm/giảm hợp lệ; validator phù hợp |
| `minBy/maxBy` rỗng | Không phần tử | Hai `Optional.empty` |
| Min/max cùng số tiền | Hai IDs cùng amount | Tie-break đúng và ổn định |
| `filtering` hai nhánh | 2 valid, 1 invalid | rejected 1, valid total đúng |
| Predicate stateful | Thay kết quả khi gọi lần hai | Test phải phát hiện/loại thiết kế không deterministic |
| Validation một lần | Upstream tạo `Decision` | Hai nhánh dùng cùng boolean |
| `partitioningBy` | Cả true/false | Hai bucket đúng, không nhầm teeing là partition |
| `groupingBy` tenant | T1 và T2 có category giống nhau | Không gộp tenant |
| `groupingBy` tenant/category | T1/BOOK có hai dòng | group count/sum đúng |
| Group không xuất hiện | T3 không có event | Không tự tạo group `T3` nếu chưa thiết kế |
| UTC window boundary | 10:59:59 và 11:00:00 | Hai window keys |
| Late event | Window đã phát INITIAL, nhận event muộn | Tạo UPDATE version, không cộng hai snapshots |
| N:1 dimension duplicate | Hai rows cùng `(tenant,sku)` | Phát data-contract error |
| N:M join hợp lệ | Một fact có hai matches | Count match rows 2, distinct fact count 1 |
| Event replay | Cùng event ID/payload hai lần | Upstream/sink idempotency, không nhân KPI |
| Same event ID khác payload | Payload conflict | Không chọn first/last âm thầm |
| `toSet` và `sum` | Duplicate event ID có amount lặp | Test chứng minh set không dedup sum |
| `summingLong` overflow | MAX_VALUE + 1 | Không publish wrap như kết quả hợp lệ |
| `BigInteger` exact sum | MAX_VALUE + 1 | Tổng chính xác vượt `long` |
| Đếm vượt miền | Count cực lớn theo hợp đồng | Bounds/kiểu rộng phù hợp |
| Empty sensor stats | Chỉ invalid/không phần tử hữu hạn | `OptionalDouble.empty` theo policy |
| Sensor `NaN` | 20,NaN,21.5 | Invalid count riêng, không thay bằng 0 |
| Sensor Infinity | +Infinity giữa các mẫu | Reject/quarantine theo policy |
| Parallel với integer exact sum | Chạy số worker khác nhau | Count/sum BigInteger giống nhau |
| Parallel với `double` | Khác thứ tự combine | Kiểm tolerance, không đòi bit-exact mặc định |
| Merger có side effect | Viết DB trong merger | Bác bỏ thiết kế; dùng sink giao dịch riêng |
| Downstream `toList` lớn | Nhiều hàng | Memory quota/benchmark, không OOM vô kiểm soát |
| Nested grouping result | `Map<Key,MutableList>` | Cần defensive freeze từng value |
| Map iteration order | HashMap/Map.copyOf | Không dựa thứ tự để tạo checksum |
| One-shot stream | Collect xong rồi collect lại | Không reuse; `teeing` trong một terminal |
| I/O stream | `Files.lines` và lỗi giữa đọc | Close resource; xử lý partial input |
| Chunks out of order | C0,C2 xong; C1 chưa | Không nâng contiguous frontier qua C1 |
| Partial replay | C1 gửi lại sau timeout | Stable chunk ID và marker tránh double merge |
| Reference snapshot lệch | Worker dùng catalog v7/v8 | Không trộn kết quả không tương thích |
| Rescale/stale owner | Worker epoch cũ ghi chậm | Fencing/conditional write từ chối |
| Sink commit rồi mất ACK | Client timeout, checkpoint cũ | Replay cùng key an toàn |
| Backpressure | Queues/keys tăng vượt quota | Điều tiết nguồn, không drop/ACK sớm |

### Kiểm thử Java 17 ngắn cho dữ liệu rỗng và exact sum

Các snippet độc lập:

```java
import java.math.BigInteger;
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

record ExactCountSum(long count, BigInteger cents) {}

Collector<Long, ?, ExactCountSum> exactCollector = Collectors.teeing(
    Collectors.counting(),
    Collectors.reducing(
        BigInteger.ZERO, BigInteger::valueOf, BigInteger::add
    ),
    ExactCountSum::new
);

ExactCountSum empty = List.<Long>of()
    .stream().collect(exactCollector);
ExactCountSum overLong = List.of(Long.MAX_VALUE, 1L)
    .stream().collect(exactCollector);

if (!empty.equals(new ExactCountSum(0L, BigInteger.ZERO))
        || !overLong.cents().equals(
            BigInteger.valueOf(Long.MAX_VALUE).add(BigInteger.ONE)
        )) {
    throw new AssertionError("Incorrect empty/overflow behavior");
}
```

### Kiểm thử dữ liệu có thể replay

Một harness kiểm chứng ngoài Java heap nên:

1. Tạo source snapshot `S1` và reference snapshot `R7`, ghi expected input IDs.
2. Xử lý qua các công đoạn, chạy `teeing` theo đúng grain, tạo kết quả với result key và output version.
3. Ghi sink bền, **cố tình cắt kết nối sau backend commit nhưng trước ACK**.
4. Restart từ checkpoint cũ, đọc lại cùng input/reference và tính cùng kết quả.
5. Retry ghi **cùng operation key/content**; sink phải trả receipt cũ hoặc no-op an toàn, không nhân tổng.
6. So dữ liệu sink với bản tính lại trên **cùng cutoff/version**; kiểm unmatched/rejected count, group cardinality, partial merge và latest window revision.
7. Lặp với 1 worker và nhiều worker, dữ liệu sai thứ tự, partition skew và resource pressure.

**Giới hạn:** mã Java trong bài chỉ minh họa collector, không chạy transaction hoặc fault injection thực. Tuyên bố **exactly-once effect** cần bằng chứng từ giao thức source–state–sink và test backend, không chỉ từ một phép `teeing` trả cùng value khi replay.

## 28. Checklist trước khi dùng `teeing` trong pipeline

1. **Có thật sự cần hai kết quả từ cùng input không?** Nếu chỉ cần một sum hoặc `LongSummaryStatistics`, dùng công cụ đơn giản hơn.
2. **Input type `T` là gì?** Có giữ event ID/tenant/window/reference version cho tới bước cần thiết không?
3. **Hai downstream nhìn cùng input không?** Có hiểu teeing không chia hai nửa stream không?
4. **Điều kiện lọc mỗi nhánh** được viết trong `filtering` hay upstream `filter`, và tên field kết quả đúng nghĩa không?
5. **Validation** có thuần/deterministic không? Nếu đắt hoặc stateful, đã tính một lần thành immutable `Decision` chưa?
6. **Merger** chỉ kết hợp hai kết quả cuối, không được đặt side effect/DB commit bắt buộc trong đó chứ?
7. **Empty semantics** đã rõ: count 0, sum 0, min/max Optional.empty và average missing khác 0?
8. **Số học** có thể overflow `int/long` không? Có dùng `BigInteger`/checked arithmetic hoặc policy decimal phù hợp?
9. **Refund/delta âm** có hợp lệ không? Record validator có vô tình từ chối giá trị âm cần thiết không?
10. **`double` precision/NaN/Infinity** có được kiểm, và tolerance/rounding đã công bố rõ chưa?
11. **`groupingBy` key** có gồm tenant/category/window và không mất đơn vị xử lý hợp lệ không?
12. **Join cardinality** có được xác định N:1 hay N:M? Count trên fact hay join rows?
13. **Duplicate ID/payload conflict** được xử lý trước tổng hợp chưa? Có lạm dụng `toSet` hoặc `distinct(amount)` để xóa giao dịch thật không?
14. **Nested collections** được freeze nếu trả ra ranh giới stage không? Record có giữ mutable references không?
15. **Memory bounded** không? Hai accumulator `toList/toSet/groupingBy` có thể lớn đến đâu?
16. **Parallel safety** đúng không? Accumulator/combiner associative, không chia sẻ mutable state hoặc phụ thuộc execution order?
17. **Collector characteristics** có được hiểu, không mặc định concurrent hay identity-finish chỉ vì một downstream hỗ trợ?
18. **Output order** có cần deterministic không? Nếu có, đã canonical-sort keys/IDs trước serialize chưa?
19. **One-shot resource** được đóng đúng scope, không tái sử dụng stream sau terminal?
20. **Source/reference snapshot** có cố định khi replay hoặc backfill? Có evidence về schema/transform version không?
21. **Batch chunks** có stable IDs/commit receipts, coverage và contiguous confirmed frontier không?
22. **Streaming windows** có watermark, allowed lateness, retractions và result version ở runtime ngoài collector không?
23. **Partial aggregate merge** có bảo đảm mỗi chunk/partition đúng một lần và các partial đều cùng grain không?
24. **Sink** có stable operation/result key, xử lý timeout/unknown commit, checkpoint an toàn và fencing khi rescale không?
25. **Backpressure/quota** có giới hạn số work/keys/bytes đang in-flight và giữ nghĩa vụ nguồn khi overload không?
26. **Observability** có phân biệt input attempts, valid accepted, rejected, emitted groups, committed output và replay hits không?
27. **Tests** đã bao phủ empty, min/max tie, duplicates, overflow, NaN, parallel, join fan-out, late update, crash và resource pressure chưa?
28. **Có thể giải thích kết quả không?** Một người đọc có thể truy về source snapshot, reference version, event count, sum và ranh giới commit không?

## 29. Kết luận

**`Collectors.teeing`** giúp kết hợp **hai phép tổng hợp cùng nhận một luồng đầu vào logic** vào một kết quả được xác định rõ: `counting + summingLong` tạo count/total, `minBy + maxBy` giữ được object gốc, `filtering` tạo hai metric theo hai điều kiện, và `groupingBy(key,teeing(...))` tạo **summary cho từng nhóm hoặc cửa sổ**. `merger` nhận hai kết quả downstream đã hoàn tất, vì vậy nó phù hợp để tạo **record bất biến** với count, sum, Optional và thông tin đối soát.

Trong DATA_PROCESSING, chọn `teeing` sau khi đã xác định **event identity, kết quả join và grain của phép tổng hợp**. Khi cần chính xác vượt phạm vi `long`, dùng `BigInteger` hoặc accumulator kiểm overflow; với dữ liệu đo `double`, kiểm `NaN`/Infinity và trạng thái rỗng. Khi chạy song song, cả hai downstream phải có contract reduction đúng và không dùng side effect chia sẻ. Khi triển khai batch, streaming hoặc phân tán, `teeing` vẫn chỉ là **công đoạn tính toán**: snapshot nguồn, watermark/late correction, checkpoint, idempotent sink, owner fencing và backpressure phải được thiết kế ở các lớp thích hợp.

**Giá trị cốt lõi không phải là viết ít dòng hơn bằng mọi giá**, mà là cho hai phép thu thập **cùng một đầu vào nhất quán**, trả về kết quả có kiểu và ngữ nghĩa rõ ràng, rồi công bố/khôi phục đúng để tránh **mất dữ liệu, nhân đôi tác động hoặc đưa ra chỉ số không thể đối soát**.
