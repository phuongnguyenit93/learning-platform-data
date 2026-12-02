# Lọc bằng filter và biến đổi bằng map

> **Java Stream · DATA_PROCESSING** — Khi xây dựng pipeline xử lý dữ liệu bằng Java Collections và Stream API, hai thao tác cơ bản là `filter` (chọn phần tử giữ lại) và `map` (biến đổi phần tử). Chúng cùng là phép toán trung gian (*intermediate operations*), nhưng có hợp đồng khác nhau về **kiểu dữ liệu, số lượng phần tử, thứ tự, tính lười và lỗi**. Hiểu đúng hai phép toán là nền tảng để chuẩn hóa, lọc, biến đổi, join, gom nhóm, tổng hợp và kiểm chứng kết quả; đồng thời tránh nhầm Java Stream trong một JVM với nền tảng batch/streaming/phân tán có checkpoint, watermark, retry và backpressure.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích đúng chữ ký của `Stream.filter(Predicate)` và `Stream.map(Function)`.
2. Phân biệt **chọn giữ/bỏ** với **biến đổi một–một**, hiểu tác động lên cardinality và kiểu dữ liệu.
3. Sắp xếp `filter` và `map` theo ngữ nghĩa, đặc biệt khi chuẩn hóa dữ liệu trước khi lọc nghiệp vụ.
4. Hiểu **lazy evaluation**, terminal operation, short-circuit và tính dùng một lần của Stream.
5. Dùng `map` cho chuyển kiểu, chuẩn hóa, tạo record bất biến và enrich; tránh đánh mất lineage hoặc trả `null` mơ hồ.
6. Tách dữ liệu sai thành một nhánh có `reason`, không lọc bỏ âm thầm dữ liệu cần đối soát.
7. Dùng `mapToInt`/`mapToLong`, `Optional`, `flatMap` đúng trường hợp.
8. Tránh sửa nguồn trong lambda, shared mutable state và side effects không kiểm soát khi dùng parallel stream.
9. Viết ví dụ Java 17 từ dữ liệu thô tới báo cáo doanh thu theo ngày Việt Nam/khu vực.
10. Liên hệ hai phép toán với batch, micro-batch, event-time window, CDC, state, retry, distributed dedup và công bố đầu ra.

## 2. Nhận diện `filter` và `map` trong một ví dụ nhỏ

```java
List<String> statuses = List.of(
    " PAID ", "CANCELLED", "paid", "FAILED"
);

List<String> normalized = statuses.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
// [PAID, CANCELLED, PAID, FAILED]

List<String> paid = statuses.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .filter("PAID"::equals)
    .toList();
// [PAID, PAID]
```

`map` biến mỗi chuỗi thành một chuỗi chuẩn hóa; số phần tử vẫn là bốn. `filter` chỉ giữ các phần tử thỏa điều kiện, nên sau bước này còn hai phần tử.

Về kiểu (rút gọn generic):

```java
Stream<T> filter(Predicate<? super T> predicate);

<R> Stream<R> map(
    Function<? super T, ? extends R> mapper
);
```

| Thuộc tính | `filter` | `map` |
|---|---|---|
| Lambda nhận | Một `T` | Một `T` |
| Lambda trả | `boolean` | Một `R` |
| Đầu ra | `Stream<T>` | `Stream<R>` |
| Số phần tử | Không tăng; có thể giảm | Một output trên mỗi input đã được xử lý bình thường |
| Mục đích | Lựa chọn theo điều kiện | Chuẩn hóa, tính toán, chuyển kiểu, làm giàu |
| Ví dụ | Giữ bản ghi `PAID` | `RawOrder → NormalizedOrder` |
| Phân biệt với | `distinct` (loại trùng) | `flatMap` (một input → nhiều output) |

**Ghi nhớ:** `map` không tự xóa phần tử. Nếu mapper trả `null`, nó có thể tạo **phần tử null** trong stream; nếu mapper ném exception, traversal có thể dừng. Vì vậy câu “map luôn giữ cardinality” phải hiểu trong giả định hàm hoàn tất bình thường và terminal duyệt hết các phần tử đang xét.

### 2.1. `map` có thể thay kiểu

```java
record Customer(String id, String region) {}

List<Customer> customers = List.of(
    new Customer("C01", "Bắc"),
    new Customer("C02", "Nam")
);

List<String> regions = customers.stream()
    .map(Customer::region)
    .toList();
// [Bắc, Nam]
```

Sau bước map, kiểu đã từ `Customer` thành `String`. Bạn **mất thông tin customerId** nếu chỉ giữ `regions`; với dữ liệu cần audit, nên map sang record mới có đủ lineage thay vì bỏ các trường sẽ cần khi đối soát.

### 2.2. `filter` không phải dedup

```java
List<String> events = List.of("E01", "E01", "E02");
List<String> kept = events.stream()
    .filter(x -> x.startsWith("E"))
    .toList();
// [E01, E01, E02]
```

Bản E01 vẫn lặp. `distinct()` loại bản bằng nhau theo `equals`, nhưng dedup nghiệp vụ có thể cần `(sourceSystem,eventId)` và phát hiện **cùng eventId khác payload**. Không dùng `filter` hoặc `distinct` trên toàn object thay hợp đồng duplicate của nguồn.

## 3. `filter`: điều kiện boolean và những trường hợp dễ sai

`Predicate<T>` là một hàm quyết định phần tử có được giữ không:

```java
Predicate<Integer> positive = n -> n > 0;

List<Integer> values = List.of(-1, 0, 5, 10);
List<Integer> accepted = values.stream()
    .filter(positive)
    .toList();
// [5, 10]
```

Có thể ghép predicate:

```java
Predicate<Order> paid =
    o -> o.status() == Status.PAID;
Predicate<Order> nonZero =
    o -> o.amount().signum() > 0;

List<Order> billable = orders.stream()
    .filter(paid.and(nonZero))
    .toList();
```

Các kiểu `Order`, `Status`, `orders` chỉ minh họa; ở phần thực hành sẽ có chương trình Java 17 độc lập.

### 3.1. Null và thứ tự kiểm tra

```java
List<String> raw = new ArrayList<>();
raw.add("A");
raw.add(null);
raw.add("B");

List<String> nonNull = raw.stream()
    .filter(Objects::nonNull)
    .map(String::strip)
    .toList();
// [A, B]
```

`List.of` không cho phép phần tử null. Với collection có null, `map(String::strip)` **trước** khi lọc null có thể ném `NullPointerException`.

Tuy vậy, trong pipeline sản xuất, loại null không ghi reason có thể làm mất hồ sơ lỗi. Nếu cần kiểm toán, map input sang `Good/Bad` hoặc một outcome khác có mã `NULL_ROW`, rồi tách nhánh valid/error.

### 3.2. `filter` có thể ghép điều kiện, nhưng không nên gộp mọi lỗi thành false

```java
.filter(o ->
    o != null
    && o.status() == Status.PAID
    && o.amount() != null
)
```

Đoạn trên dùng short-circuit để tránh dereference null. Nhưng `amount=null` là lỗi schema, còn `status=CANCELLED` là bản hợp lệ không thuộc KPI. Cả hai cùng bị loại bằng một predicate sẽ làm **mất lý do** và khiến người vận hành không biết dữ liệu kém chất lượng hay doanh thu không thuộc phạm vi.

Nên phân loại:

- `INVALID`: sai format/schema/time/amount, cần reason và quarantine.
- `FILTERED`: hợp lệ nhưng không thuộc KPI, ví dụ CANCELLED.
- `UNMATCHED`: thiếu dữ liệu tham chiếu, cần policy retry/defer/quarantine.
- `DUPLICATE`: cùng event logic đã được xử lý; không tạo contribution mới.
- `CONFLICT`: cùng ID nhưng payload khác; không chọn ngẫu nhiên.

### 3.3. `filter` không bảo đảm mọi lambda đều chạy

```java
boolean anyLarge = List.of(1, 2, 100, 5)
    .stream()
    .filter(x -> x > 10)
    .anyMatch(x -> x > 50);
// true; có thể dừng sau khi tìm được 100.
```

Không đặt thao tác bắt buộc như ghi audit/ACK vào predicate rồi mong terminal `anyMatch` đã chạy qua tất cả input. Lập luận tương tự đúng với `findFirst`, `limit` và các phép toán short-circuit khác.

## 4. `map`: biến đổi thuần và giữ rõ hợp đồng dữ liệu

Ví dụ chuyển chuỗi thành độ dài:

```java
List<Integer> lengths = List.of("A", "JAVA", "DATA")
    .stream()
    .map(String::length)
    .toList();
// [1, 4, 4]
```

Trong data processing:

```text
RawOrder
  → map(normalize)       → NormalizedOrder
  → map(parse)           → ParseOutcome(Good/Bad)
  → filter(Good)         → ParseOutcome
  → map(extractGood)     → Order
  → filter(isPaid)       → Order
  → map(enrich)          → EnrichedOrder
```

Tách `map(normalize)` và `map(parse)` giúp đo cả hai stage và viết unit test riêng.

### 4.1. Một input không nhất thiết là một thành công

```java
sealed interface ParseOutcome permits Good, Bad {}
record Good(Order value) implements ParseOutcome {}
record Bad(String eventId, String reason)
    implements ParseOutcome {}
```

Mỗi input được map thành **đúng một outcome**. Lỗi không phải biến mất; nó trở thành một giá trị có loại và lý do, có thể lưu trong bảng data-quality.

```java
List<ParseOutcome> outcomes = raw.stream()
    .map(this::parse)
    .toList();

List<Bad> rejected = outcomes.stream()
    .filter(x -> x instanceof Bad)
    .map(x -> (Bad) x)
    .toList();

List<Order> good = outcomes.stream()
    .filter(x -> x instanceof Good)
    .map(x -> ((Good) x).value())
    .toList();
```

### 4.2. Tại sao không nên map lỗi thành null?

```java
// Thiết kế thiếu evidence nếu parseOrNull nuốt lỗi:
List<Order> valid = raw.stream()
    .map(this::parseOrNull)
    .filter(Objects::nonNull)
    .toList();
```

Khi amount `"bad"` bị loại, bạn không biết đã mất bao nhiêu bản ghi, nguồn nào, lý do nào; số doanh thu có thể trông bình thường. Tốt hơn là `Bad(eventId,reason)` và một side output/quarantine bền vững.

### 4.3. `mapToInt`, `mapToLong` và tiền tệ

```java
int total = List.of(2, 3, 5).stream()
    .mapToInt(Integer::intValue)
    .sum();
// 10
```

Các primitive streams giúp dùng `sum`/`average`/`max` mà tránh boxing không cần thiết. Nhưng `int`/`long` có thể overflow; các phép sum thông dụng không tự cảnh báo mọi trường hợp. Với doanh thu, dùng `BigDecimal` hoặc đơn vị tiền nhỏ nhất cùng chính sách overflow/rounding rõ ràng:

```java
BigDecimal total = orders.stream()
    .map(Order::amount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

### 4.4. `map` khác `flatMap`

```java
List<List<String>> pages = List.of(
    List.of("E01", "E02"),
    List.of("E03")
);

List<Integer> sizes = pages.stream()
    .map(List::size)
    .toList();
// [2, 1]

List<String> events = pages.stream()
    .flatMap(List::stream)
    .toList();
// [E01, E02, E03]
```

Một page → một size là `map`; một page → nhiều events là `flatMap`. Với join 1:N, flatMap cần kiểm soát grain và fan-out, đặc biệt nếu bản ghi order chứa số tiền **của cả đơn** mà mỗi item sau join lại mang cùng số đó.

### 4.5. Map không nên làm mất lineage

```java
record Contribution(
    String eventId, String sourcePosition,
    String region, BigDecimal amount
) {}
```

Bản ghi intermediate có ID giúp đối soát, replay và xử lý correction. Chỉ map `Order→BigDecimal` quá sớm có thể làm mất khả năng chứng minh bản nào đã được cộng vào nhóm nào.

## 5. Thứ tự `filter` và `map` có thể thay đổi kết quả

Hai đoạn sau **không tương đương** nếu source chưa chuẩn hóa:

```java
// Đúng khi dữ liệu có chữ thường/khoảng trắng:
statuses.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .filter("PAID"::equals)
    .toList();

// Sai nếu cần nhận " paid ":
statuses.stream()
    .filter("PAID"::equals)
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
```

### 5.1. Nên lọc trước hay biến đổi trước?

| Bối cảnh | Thứ tự phù hợp | Lý do |
|---|---|---|
| Status cần trim/upper | `map(normalize) → filter(isPaid)` | Predicate dùng giá trị chuẩn |
| Nguồn có loại hệ thống chắc chắn ngoài phạm vi | `filter(allowedSource) → map(expensiveEnrich)` | Không enrich bản chắc chắn không cần |
| Parse có thể thất bại | `map(parseOutcome) → tách Good/Bad` | Giữ reason và đếm lỗi |
| Quyết định dựa trên reference | `map(enrich) → filter(isEligible)` | Predicate cần dữ liệu join |
| Một raw tạo nhiều items | `flatMap(items)` | Đây không còn là một-một |
| Cần log mọi input | Ghi nhận ở một stage bền vững riêng | Không dựa vào short-circuit lambda |

Không di chuyển `filter` lên trước `map` chỉ vì nghĩ “lọc sớm luôn nhanh”: có thể **đổi semantics**. Muốn hoán đổi về toán học, phải chứng minh predicate mới `q` trên kết quả biến đổi `f` thỏa `q(f(x))=p(x)` cho mọi input hợp lệ, và không làm khác cách xử lý lỗi/side effect.

### 5.2. Tối ưu hóa có điều kiện

Filter một nguồn ngoài phạm vi trước HTTP enrich có thể tiết kiệm rất nhiều request. Ngược lại, filter raw `"paid"` trước normalize có thể làm mất doanh thu. Điều kiện tối ưu hóa phải được chứng minh bởi **hợp đồng dữ liệu và test**, không chỉ bởi profiler.

## 6. Lazy evaluation, terminal operation và single-use

`filter`/`map` thường chỉ xây mô tả pipeline. Terminal operation kích hoạt traversal:

```java
List<String> data = List.of("a", "bb", "ccc");

Stream<Integer> pipeline = data.stream()
    .filter(s -> s.length() > 1)
    .map(String::length);

// Chưa tiêu thụ data.
List<Integer> lengths = pipeline.toList();
// [2, 3]
```

Một Stream chỉ được vận hành một lần:

```java
Stream<String> once = data.stream();
long count = once.count();

// once.toList(); // IllegalStateException: đã tiêu thụ stream.
```

Các terminal thường dùng:

| Terminal | Kết quả | Khi dùng |
|---|---|---|
| `toList()` | `List<T>` không sửa được trong Java 17 | Tạo đầu ra của stage |
| `count()` | `long` | Đếm kết quả cuối pipeline |
| `anyMatch`/`allMatch` | `boolean` | Kiểm tra điều kiện; có thể short-circuit |
| `findFirst()` | `Optional<T>` | Tìm một bản theo encounter order |
| `collect(...)` | tùy Collector | Gom nhóm, toMap, joining |
| `reduce(...)` | phần tử tổng hợp | Gộp bằng phép toán có hợp đồng |
| `forEach(...)` | `void` | Tiêu thụ; không dùng shared mutable output thiếu đồng bộ |

**Chú ý:** không đặt logic quan trọng trong `peek` rồi coi đó là stage bền vững; với một số nguồn và terminal, tối ưu hóa có thể làm trung gian không chạy theo cách bạn tưởng. Tương tự, `map` không hứa mọi input sẽ được truy cập khi terminal short-circuit.

### 6.1. `Stream.toList()` trong Java 17

`Stream.toList()` trả danh sách **không hỗ trợ add/remove/set**. Nếu cần sửa cấu trúc để xử lý tiếp:

```java
List<String> output = data.stream()
    .filter(s -> !s.isBlank())
    .toList();

List<String> mutable = new ArrayList<>(output);
mutable.add("new");
```

`Collectors.toList()` không bảo đảm cụ thể kiểu list hay khả năng sửa. Khi cần `ArrayList`, dùng `collect(Collectors.toCollection(ArrayList::new))`.

## 7. Non-interference và hiệu ứng phụ

Một mapper an toàn là hàm có kết quả ổn định, không sửa source:

```java
record Raw(String id, String status) {}
record Normalized(String id, String status) {}

static Normalized normalize(Raw raw) {
    return new Normalized(
        raw.id().strip().toUpperCase(Locale.ROOT),
        raw.status().strip().toUpperCase(Locale.ROOT)
    );
}
```

Mã sai:

```java
List<String> ids = new ArrayList<>(
    List.of("E01", "E02", "E03")
);

ids.stream()
    .filter(id -> {
        ids.remove(id); // can thiệp collection đang duyệt.
        return true;
    })
    .toList();
```

Với nguồn không được thiết kế cho thay đổi đồng thời, hành vi vi phạm non-interference, có thể ném `ConcurrentModificationException` hoặc cho kết quả không ổn định; **không được lấy sự vắng mặt của exception làm bằng chứng đúng**.

Đặc biệt sai khi chuyển sang parallel stream:

```java
List<String> shared = new ArrayList<>();

source.parallelStream()
    .map(this::normalize)
    .forEach(shared::add); // ArrayList không thread-safe.
```

Hướng đúng là để terminal operation/collector điều phối kết quả, và lambda phải stateless/non-interfering:

```java
List<NormalizedOrder> normalized = source.parallelStream()
    .map(this::normalize)
    .toList();
```

Chữ ký phương thức trong ví dụ là minh họa. `parallelStream` không tạo checkpoint, broker offset hay distributed state; nó chỉ là song song trong một JVM. Khi lambda gọi REST/DB, cần kiểm soát concurrency, timeout, retry budget, idempotency và side effects ở hệ thống ngoài.

### 7.1. Encounter order và reproducibility

`List.stream()` có thứ tự gặp phần tử, còn duyệt `HashMap.entrySet()` thường không có thứ tự được đảm bảo. Khi tạo fingerprint/report cần sort theo `resultKey` chứ không dựa vào thứ tự của `HashMap`. `forEach` trên parallel stream cũng không đảm bảo thứ tự callback; `forEachOrdered` chỉ giải quyết thứ tự encounter khi có, không giải quyết shared state/transaction.

## 8. Parse bằng `map` rồi tách hai nhánh `filter`

Một pipeline tài chính hoặc báo cáo không nên biến mọi lỗi parse thành `null` rồi bỏ qua:

```java
// Dễ làm mất thông tin lỗi:
List<Order> valid = raw.stream()
    .map(this::parseOrNull)
    .filter(Objects::nonNull)
    .toList();
```

Đoạn này chỉ còn các bản thành công; `INVALID_AMOUNT`, `INVALID_TIME` hay thiếu ID biến mất nếu không có audit riêng. Dùng **outcome có kiểu**:

```java
sealed interface ParseOutcome permits Good, Bad {}
record Good(Order value) implements ParseOutcome {}
record Bad(String eventId, String reason)
    implements ParseOutcome {}

List<ParseOutcome> outcomes = raw.stream()
    .map(this::parseOutcome)
    .toList();

List<Bad> invalid = outcomes.stream()
    .filter(x -> x instanceof Bad)
    .map(x -> (Bad) x)
    .toList();

List<Order> valid = outcomes.stream()
    .filter(x -> x instanceof Good)
    .map(x -> ((Good) x).value())
    .toList();
```

Một record đầu vào cho ra **một outcome**, nên có thể đối soát:

\[
raw=good+bad.
\]

Nếu một record bị lỗi nhiều trường, hợp đồng phải xác định **một reason ưu tiên** hoặc tập reason cho cùng source record; không nên đếm một record thành nhiều raw records chỉ vì có nhiều validation errors.

### 8.1. Các nhánh sau parse

Sau khi lọc `Good`, ta còn cần:

- **Dedup** theo `(sourceSystem,eventId)` hoặc khóa nghiệp vụ đã thỏa thuận.
- **Business filter**: ví dụ chỉ lấy trạng thái `PAID` cho KPI doanh thu thanh toán.
- **Reference lookup**: khách chưa có khu vực là `UNMATCHED`, không mặc định `Nam` hoặc `Bắc`.
- **Group** theo cửa sổ/ngày phù hợp `eventTime`.
- **Aggregate** bằng `count`, `BigDecimal` và kiểm chứng group totals.

Không nhầm `filter` với tầng dedup; nếu hai worker đều nhận cùng eventId, một `filter(x -> x.status==PAID)` trên cả hai không làm event chỉ được tính một lần.

### 8.2. `Optional` cho lookup không thấy, nhưng không thay thế mọi mã lỗi

Giả sử bảng tham chiếu:

```java
Map<String, String> regions = Map.of(
    "C01", "Bắc", "C02", "Nam"
);

record Enriched(Order order, String region) {}

List<Optional<Enriched>> lookedUp = paid.stream()
    .map(order -> Optional.ofNullable(
        regions.get(order.customerId())
    ).map(region -> new Enriched(order, region)))
    .toList();

long unmatched = lookedUp.stream()
    .filter(Optional::isEmpty)
    .count();

List<Enriched> included = lookedUp.stream()
    .filter(Optional::isPresent)
    .map(Optional::orElseThrow)
    .toList();
```

- `map` đầu vẫn là **một-một**: mỗi paid order tạo một `Optional`.
- `filter(Optional::isEmpty)` xác định số lookup thiếu, có thể ghi reason/source ID.
- `filter(Optional::isPresent)` chọn những lookup thành công.
- `map(Optional::orElseThrow)` mở kết quả sang kiểu `Enriched`.

**Giới hạn:** `Optional.empty` không phân biệt lỗi mạng khi gọi bảng khách với khách thật sự không tồn tại. Nếu lookup là RPC/DB và có timeout, hãy dùng result phân biệt `FOUND/NOT_FOUND/TRANSIENT_FAILURE/CONFLICT`; không âm thầm coi timeout là unmatched.

### 8.3. Giữ version của reference

Trong batch, nên chốt reference snapshot cho cả run. Nếu khách C01 đổi vùng trong khi worker đang map enrich, các phần của cùng report có thể dùng phiên bản khác nhau.

Trong streaming có CDC và temporal join, phải xét thời gian hiệu lực bản tham chiếu: `validFrom <= eventTime < validTo` nếu hợp đồng yêu cầu, và xử lý tình huống nhiều bản hiệu lực chồng lấn. `Map.get` đơn giản không tự bảo đảm temporal correctness.

## 9. Ví dụ Java 17: `map` chuẩn hóa, `filter` phân loại, `map` làm giàu

Bài thực hành này có dữ liệu thật trong `List`, không yêu cầu framework ngoài Java 17. Nó mô phỏng việc giữ nguyên nguồn và tạo các stage có thể đối soát.

### 9.1. Hợp đồng và dữ liệu

- **14 bản ghi thô**; mỗi bản có eventId, customerId, status, số tiền VND và timestamp.
- **2 bản không hợp lệ**: E04 có amount `"bad"`, E13 có thời điểm thiếu UTC offset.
- **1 duplicate sau chuẩn hóa**: E02 được gửi lại với chữ thường và khoảng trắng, cùng toàn bộ payload nghiệp vụ.
- **2 bản FILTERED**: E03 và E12 trạng thái CANCELLED, hợp lệ nhưng không thuộc KPI PAID.
- **1 bản UNMATCHED**: E07 với customer C99 không có trong reference snapshot.
- Còn **8 INCLUDED**, thuộc bốn nhóm `(businessDate,region)`; tổng **500.000 VND**.
- Thời điểm nguồn dùng UTC/offset; ngày kinh doanh theo `Asia/Ho_Chi_Minh`, **không dùng thời điểm xử lý hiện tại**.
- Mỗi PAID event là một giao dịch độc lập trong ví dụ. Khi input là bản cập nhật version của cùng một đơn, cần business version và retraction, không đơn thuần distinct eventId.

| # | Event | Khách | Trạng thái | VND | Event time UTC | Kết quả |
|---:|---|---|---|---:|---|---|
| 1 | E01 | C01 | PAID | 100000 | 01/11 09:00 | 01/11 Bắc |
| 2 | E02 | C02 | PAID | 80000 | 01/11 09:01 | 01/11 Nam |
| 3 | E03 | C01 | CANCELLED | 40000 | 01/11 09:03 | FILTERED |
| 4 | E04 | C02 | PAID | `"bad"` | 01/11 09:04 | INVALID_AMOUNT |
| 5 | E05 | C01 | PAID | 50000 | 01/11 18:00 | 02/11 Bắc |
| 6 | E06 | C02 | PAID | 70000 | 01/11 18:15 | 02/11 Nam |
| 7 | `" e02 "` | C02 | `" paid "` | 80000 | 01/11 09:01 | DUPLICATE E02 |
| 8 | E07 | C99 | PAID | 20000 | 01/11 09:02 | UNMATCHED |
| 9 | E08 | C01 | PAID | 30000 | 02/11 04:00 | 02/11 Bắc |
| 10 | E09 | C02 | PAID | 60000 | 01/11 20:00 | 02/11 Nam |
| 11 | E10 | C01 | PAID | 20000 | 01/11 10:00 | 01/11 Bắc |
| 12 | E11 | C02 | PAID | 90000 | 02/11 05:00 | 02/11 Nam |
| 13 | E12 | C02 | CANCELLED | 10000 | 01/11 09:10 | FILTERED |
| 14 | E13 | C01 | PAID | 12000 | `2026-11-01T10:30:00` | INVALID_TIMESTAMP |

### 9.2. Pipeline và sự thay đổi số lượng

```text
source:                   14 RawEvent
  |
  +-- map(normalize)       14 NormalizedEvent
  |
  +-- map(parseOutcome)    14 ParseOutcome
        |-- filter(Rejected) → 2 invalid
        '-- filter(Accepted) → map(Event) → 12 valid
                |
                +-- dedup EventId → 1 duplicate
                '-- unique       → 11 events
                      |
                      +-- filter(PAID) → 9 paid
                      '-- 2 filtered CANCELLED
                            |
                            +-- map(reference lookup)
                            |     → 9 Optional<Enriched>
                            +-- filter(empty) → 1 unmatched
                            '-- filter(present)
                                   + map(unpack)
                                   → 8 included
                                         |
                                         '-- aggregate
                                             groups=4
                                             count=8
                                             revenue=500000
```

**Điểm học thuật:** các bước `map` giữ một outcome cho mỗi phần tử đầu vào (nếu hoàn tất bình thường); các bước `filter` giữ/bỏ theo predicate; bước **dedup** không được trộn lẫn với hai khái niệm đó.

### 9.3. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class FilterMapDataPipelineDemo {
    record RawEvent(
        String eventId, String customerId,
        String statusText, String amountText,
        String occurredAtText
    ) {}

    record NormalizedEvent(
        String eventId, String customerId,
        String statusText, String amountText,
        String occurredAtText
    ) {}

    enum Status { PAID, CANCELLED }

    record Event(
        String eventId, String customerId,
        Status status, BigDecimal amountVnd,
        Instant occurredAt
    ) {}

    sealed interface ParseOutcome
        permits Accepted, Rejected {}

    record Accepted(Event event)
        implements ParseOutcome {}

    record Rejected(String eventId, String reason)
        implements ParseOutcome {}

    record Enriched(Event event, String region) {}
    record GroupKey(LocalDate businessDate, String region) {}

    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue())
            );
        }
    }

    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static final Map<String, String> REGIONS =
        Map.of("C01", "Bắc", "C02", "Nam");

    static final Comparator<GroupKey> GROUP_ORDER =
        Comparator.comparing(GroupKey::businessDate)
            .thenComparing(GroupKey::region);

    static String upper(String s) {
        return s == null
            ? "" : s.strip().toUpperCase(Locale.ROOT);
    }

    static String trimmed(String s) {
        return s == null ? "" : s.strip();
    }

    static NormalizedEvent normalize(RawEvent raw) {
        // 1 RawEvent → 1 NormalizedEvent;
        // source không bị sửa tại chỗ.
        return new NormalizedEvent(
            upper(raw.eventId()),
            upper(raw.customerId()),
            upper(raw.statusText()),
            trimmed(raw.amountText()),
            trimmed(raw.occurredAtText())
        );
    }

    static ParseOutcome parse(NormalizedEvent value) {
        String id = value.eventId();

        if (id.isBlank()) {
            return new Rejected("?", "MISSING_EVENT_ID");
        }
        if (value.customerId().isBlank()) {
            return new Rejected(id, "MISSING_CUSTOMER");
        }
        if (!value.statusText().equals("PAID")
            && !value.statusText().equals("CANCELLED")) {
            return new Rejected(id, "INVALID_STATUS");
        }
        if (!value.amountText().matches("[0-9]+")) {
            return new Rejected(id, "INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(
            value.amountText()
        );
        if (amount.signum() <= 0) {
            return new Rejected(id, "INVALID_AMOUNT");
        }
        if (value.occurredAtText().isBlank()) {
            return new Rejected(id, "MISSING_TIMESTAMP");
        }

        try {
            // OffsetDateTime yêu cầu offset/tz trong chuỗi.
            Instant eventTime = OffsetDateTime.parse(
                value.occurredAtText()
            ).toInstant();

            return new Accepted(new Event(
                id, value.customerId(),
                Status.valueOf(value.statusText()),
                amount, eventTime
            ));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_TIMESTAMP");
        }
    }

    static RawEvent row(
        String id, String customer, String status,
        String amount, String occurredAt
    ) {
        return new RawEvent(
            id, customer, status, amount, occurredAt
        );
    }

    public static void main(String[] args) {
        List<RawEvent> source = List.of(
            row("E01", "C01", "PAID", "100000",
                "2026-11-01T09:00:00Z"),
            row("E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:00Z"),
            row("E03", "C01", "CANCELLED", "40000",
                "2026-11-01T09:03:00Z"),
            row("E04", "C02", "PAID", "bad",
                "2026-11-01T09:04:00Z"),
            row("E05", "C01", "PAID", "50000",
                "2026-11-01T18:00:00Z"),
            row("E06", "C02", "PAID", "70000",
                "2026-11-01T18:15:00Z"),
            row(" e02 ", "C02", " paid ", "80000",
                "2026-11-01T09:01:00Z"),
            row("E07", "C99", "PAID", "20000",
                "2026-11-01T09:02:00Z"),
            row("E08", "C01", "PAID", "30000",
                "2026-11-02T04:00:00Z"),
            row("E09", "C02", "PAID", "60000",
                "2026-11-01T20:00:00Z"),
            row("E10", "C01", "PAID", "20000",
                "2026-11-01T10:00:00Z"),
            row("E11", "C02", "PAID", "90000",
                "2026-11-02T05:00:00Z"),
            row("E12", "C02", "CANCELLED", "10000",
                "2026-11-01T09:10:00Z"),
            row("E13", "C01", "PAID", "12000",
                "2026-11-01T10:30:00")
        );

        // MAP 1→1: chuẩn hóa nhưng KHÔNG bỏ bản lỗi.
        List<NormalizedEvent> normalized = source.stream()
            .map(FilterMapDataPipelineDemo::normalize)
            .toList();

        // MAP 1→1: đổi sang outcome có kiểu.
        List<ParseOutcome> outcomes = normalized.stream()
            .map(FilterMapDataPipelineDemo::parse)
            .toList();

        List<Rejected> invalid = outcomes.stream()
            .filter(p -> p instanceof Rejected)
            .map(p -> (Rejected) p)
            .toList();

        List<Event> valid = outcomes.stream()
            .filter(p -> p instanceof Accepted)
            .map(p -> ((Accepted) p).event())
            .toList();

        // Dedup xuyên source; thay đổi một MAP RIÊNG
        // trong khi duyệt valid, không sửa chính valid.
        Map<String, Event> uniqueByEventId =
            new LinkedHashMap<>();
        int duplicates = 0;

        for (Event event : valid) {
            Event previous = uniqueByEventId.putIfAbsent(
                event.eventId(), event
            );
            if (previous == null) {
                continue;
            }
            if (!previous.equals(event)) {
                throw new IllegalStateException(
                    "EVENT_ID_CONFLICT " + event.eventId()
                );
            }
            duplicates++;
        }

        List<Event> unique =
            List.copyOf(uniqueByEventId.values());

        // FILTER theo điều kiện nghiệp vụ đã parse.
        List<Event> paid = unique.stream()
            .filter(e -> e.status() == Status.PAID)
            .toList();
        int filtered = unique.size() - paid.size();

        // MAP lookup: mỗi Order → một Optional.
        List<Optional<Enriched>> lookedUp = paid.stream()
            .map(e -> Optional.ofNullable(
                REGIONS.get(e.customerId())
            ).map(region -> new Enriched(e, region)))
            .toList();

        long unmatched = lookedUp.stream()
            .filter(Optional::isEmpty)
            .count();

        List<Enriched> included = lookedUp.stream()
            .filter(Optional::isPresent)
            .map(Optional::orElseThrow)
            .toList();

        // Collector theo (ngày VN, vùng), sau filter/map.
        Map<GroupKey, Totals> report =
            included.stream().collect(Collectors.toMap(
                e -> new GroupKey(
                    e.event().occurredAt()
                        .atZone(BUSINESS_ZONE)
                        .toLocalDate(),
                    e.region()
                ),
                e -> new Totals(
                    1L, e.event().amountVnd()
                ),
                Totals::merge,
                () -> new TreeMap<>(GROUP_ORDER)
            ));

        long reportCount = report.values().stream()
            .mapToLong(Totals::count)
            .sum();

        BigDecimal revenue = report.values().stream()
            .map(Totals::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        boolean oneToOneMaps =
            source.size() == normalized.size()
            && normalized.size() == outcomes.size();

        System.out.printf(
            "source=%d normalized=%d outcomes=%d "
            + "valid=%d invalid=%d duplicate=%d "
            + "unique=%d filtered=%d paid=%d "
            + "unmatched=%d included=%d groups=%d%n",
            source.size(), normalized.size(), outcomes.size(),
            valid.size(), invalid.size(), duplicates,
            unique.size(), filtered, paid.size(),
            unmatched, included.size(), report.size()
        );

        System.out.println(
            "oneToOneMaps=" + oneToOneMaps
        );

        report.forEach((key, total) ->
            System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                key.businessDate(), key.region(),
                total.count(),
                total.revenue().toPlainString()
            )
        );

        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            reportCount, revenue.toPlainString()
        );

        invalid.forEach(err ->
            System.out.println(
                "REJECT " + err.eventId()
                    + " " + err.reason()
            )
        );

        paid.stream()
            .filter(e -> !REGIONS.containsKey(e.customerId()))
            .forEach(e -> System.out.println(
                "UNMATCHED " + e.eventId()
            ));

        // Kiểm chứng tuyến tính theo từng nhánh phân loại.
        if (!oneToOneMaps
                || source.size()
                    != valid.size() + invalid.size()
                || valid.size()
                    != duplicates + unique.size()
                || unique.size()
                    != filtered + paid.size()
                || paid.size()
                    != unmatched + included.size()
                || reportCount != included.size()
                || report.size() != 4
                || revenue.compareTo(
                    new BigDecimal("500000")
                ) != 0) {
            throw new AssertionError(
                "RECONCILIATION_FAILED"
            );
        }
    }
}
```

### 9.4. Kết quả dự kiến

```text
source=14 normalized=14 outcomes=14 valid=12 invalid=2 duplicate=1 unique=11 filtered=2 paid=9 unmatched=1 included=8 groups=4
oneToOneMaps=true
2026-11-01 | Bắc | count=2 | revenue=120000
2026-11-01 | Nam | count=1 | revenue=80000
2026-11-02 | Bắc | count=2 | revenue=80000
2026-11-02 | Nam | count=3 | revenue=220000
reportCount=8 reportRevenue=500000
REJECT E04 INVALID_AMOUNT
REJECT E13 INVALID_TIMESTAMP
UNMATCHED E07
```

### 9.5. Đối soát từng stage

```text
map(normalize) và map(parse):
  14 raw = 14 normalized = 14 outcomes

Parse:
  raw = valid + invalid
  14  = 12 + 2

Dedup:
  valid = duplicate + unique
  12    = 1 + 11

Business filter:
  unique = filtered + paid
  11     = 2 + 9

Reference lookup:
  paid = unmatched + included
  9    = 1 + 8

Report:
  SUM(group.count) = included = 8
  SUM(group.revenue) = 500000 VND
```

Ngày **01/11 theo `Asia/Ho_Chi_Minh`**:

- Bắc: E01 100.000 + E10 20.000 = **120.000** (2 bản).
- Nam: E02 80.000 = **80.000** (1 bản).

Ngày **02/11**:

- Bắc: E05 50.000 + E08 30.000 = **80.000** (2 bản).
- Nam: E06 70.000 + E09 60.000 + E11 90.000 = **220.000** (3 bản).

E05 có UTC `2026-11-01T18:00:00Z`, tương ứng 01:00 ngày 02/11 ở Việt Nam, nên không thuộc nhóm ngày 01/11.

### 9.6. Giới hạn của mã minh họa

- Các source/collection đều nằm trong một JVM, không có broker, checkpoint, transaction sink hay phân tán thực.
- `List.of` lưu source immutable về cấu trúc; các record/giá trị trong demo cũng bất biến, nhưng một list không sửa được không tạo deep immutability cho các kiểu phần tử mutable tùy ý.
- Dedup bằng `LinkedHashMap` hoạt động trên một luồng và một source namespace. Nhiều worker cần partition theo eventId/global state/unique constraint; state phải bền vững qua retry.
- Khi cùng eventId có payload khác, code báo `EVENT_ID_CONFLICT` chứ không tự chọn bản đến sau. Production cần định nghĩa business version khi đây là update hợp lệ.
- Hai bản CANCELLED chỉ bị loại khỏi KPI PAID; không biểu diễn giao dịch refund, bút toán âm hoặc correction của một bản đã được công bố trước.
- Thiếu C99 được đếm unmatched; production cần xác định có nên defer/retry/backfill theo reference snapshot.
- Dùng `BigDecimal` và integer amount VND dương; currency conversion, rounding, overflow policy và trừ đóng góp cũ cần mô hình riêng.
- Kết quả ở phần này là **expected output** của bài học, chưa chạy compile/QA chuyên môn theo STEP 4.

## 10. Hiệu năng, ordered streams và primitive streams

### 10.1. Có nên đẩy `filter` lên đầu?

Nếu chỉ 5% event thuộc đúng một nguồn, filter nhanh trước enrichment HTTP có thể giúp giảm request; nhưng chỉ khi predicate **không cần** giá trị sau normalize/enrich, và số event bị loại vẫn được ghi nhận theo hợp đồng.

Một tối ưu hợp lệ có điều kiện:

```text
source
  → filter(sourceSystem thuộc phạm vi)
  → map(parse/normalize)
  → map(expensiveEnrichment)
```

Một tối ưu sai:

```text
source có " paid "
  → filter(rawStatus=="PAID")  ← loại sai
  → map(normalize)
```

### 10.2. Encounter order

Nguồn `List` có encounter order; `filter` và `map` không tự đảo thứ tự trong ordered stream. Với `HashSet` hoặc `HashMap`, thứ tự đầu vào không được đảm bảo. Nếu cần một report snapshot/fingerprint ổn định, hãy sắp xếp theo key đã chốt:

```java
List<String> keys = map.keySet().stream()
    .sorted()
    .toList();
```

`parallelStream().forEach(...)` không đảm bảo thứ tự callback; `forEachOrdered` giữ encounter order khi tồn tại nhưng có thể tốn phối hợp và không chữa được lỗi data race trong lambda.

### 10.3. Primitive stream khi phù hợp

`mapToInt`/`mapToLong` tiết kiệm boxing và có các phép toán tổng hợp số nguyên:

```java
long totalItems = orders.stream()
    .mapToLong(Order::quantity)
    .sum();
```

Nhưng phải xác định overflow. Với tiền và các phép tính tài chính, `BigDecimal` hoặc integer minor units có xử lý overflow thường an toàn hơn `double`. Với `AVG` phân tán, phải gộp `(sum,count)`, không lấy trung bình các trung bình của các partition khác kích thước.

### 10.4. Stream không tự nhanh hơn vòng `for`

Stream giúp biểu diễn data flow, nhưng với một số thuật toán cần trạng thái chi tiết, vòng `for` hoặc collector riêng có thể rõ và ít allocation hơn. Khi pipeline lớn, đo CPU, heap, GC, throughput, latency và error rate, so cùng nguồn/contract. Không benchmark bằng cách để version này bỏ invalid trong khi version kia phải giữ quarantine.

## 11. Kết nối với batch, micro-batch và hệ thống streaming

### 11.1. Batch hữu hạn: Stream xử lý từng partition

Một batch có manifest gồm nhiều file hoặc partition có thể dùng:

```text
Manifest S42
  P0 → map(parse) → filter(PAID) → map(contribution)
  P1 → map(parse) → filter(PAID) → map(contribution)
  P2 → map(parse) → filter(PAID) → map(contribution)
                   |
                   ↓
    global dedup/join/group + reconcile
                   |
                   ↓
          publish generation G17
```

`filter`/`map` bên trong mỗi worker chỉ nói về **dòng phần tử của JVM đó**. Hệ thống batch còn phải bảo đảm:

- Mỗi logical partition có thể chạy nhiều **attempt** nhưng chỉ một partial được accept.
- Input snapshot/manifest, schema và reference version được chốt.
- Global dedup theo eventId/khóa nghiệp vụ trước khi cộng toàn cục.
- Invalid/filtered/unmatched được đếm, không bị bỏ âm thầm.
- Chỉ công bố generation khi đủ partition và các đẳng thức đối soát PASS.

**Một stream lọc đúng ở P0 không ngăn E02 được tính lần nữa ở P1.**

### 11.2. Micro-batch: một lời gọi filter/map không phải checkpoint

Ví dụ:

```text
Batch N đọc E01.
Stream.map(parse).filter(PAID).map(contribution).
Sink đã cộng E01.
Process crash trước khi source offset được commit.
Batch N replay E01.
```

Lần xử lý lại có thể chạy cùng mapper/predicate hoàn toàn đúng mà sink vẫn cộng E01 hai lần nếu thiếu idempotency. Cần:

- Source position nhất quán với checkpoint state.
- Seen-event ID hoặc ledger mutation được lưu bền vững.
- Sink commit theo transaction/idempotency key có phạm vi rõ.
- Retry budget và chính sách xử lý unknown commit.
- Không ACK đầu vào trước khi kết quả hoặc trách nhiệm xuất bản đã được lưu bền vững.

Stream API Java **không** cung cấp những bảo đảm này mặc định.

### 11.3. Streaming liên tục: event time và watermark

Một event có:

```text
eventTime     = 2026-11-01T09:02:00Z
processingTime= 2026-11-01T09:17:00Z
```

Nếu báo cáo dùng cửa sổ event time `[09:00,09:05)`, event vẫn thuộc cửa sổ đó dù tới muộn. Việc nó có được cập nhật vào cửa sổ đã phát hay không phụ thuộc:

- Watermark theo các partition nguồn.
- Allowed lateness và state TTL.
- Policy `TOO_LATE`/side output.
- Upsert/retraction/result version của cửa sổ.
- Khả năng tái tính từ lịch sử khi đã evict state.

Không viết `filter(event -> event.occurredAt().isAfter(Instant.now().minus(...)))` khi business contract cần event-time windows: cùng bản ghi có thể bị giữ/bỏ khác nhau sau replay.

### 11.4. CDC và dữ liệu update

Với các bản:

```text
Order O101/v1 amount=100000, region=Bắc
Order O101/v2 amount=120000, region=Nam
```

Nếu KPI cần **trạng thái hiện hành**, không được map cả hai thành contribution dương và cộng 220.000. Cần chọn business version hợp lệ hoặc tạo:

```text
retract old:
  (windowOld,Bắc)  -100000

apply new:
  (windowNew,Nam)  +120000
```

Định nghĩa này khác một ledger thanh toán/hoàn tiền mà mỗi event có ý nghĩa bút toán riêng. `filter`/`map` là công cụ thực hiện phép chuyển đổi, **không quyết định business contract thay bạn**.

### 11.5. Phân tán: song song và consistency

Ở hệ thống nhiều worker:

- `parallelStream` chỉ chạy trong một JVM, không tạo distributed checkpoint.
- `HashMap`/`HashSet` local không thấy state của worker khác.
- Một source event có thể được replay sau node failure.
- Reference snapshot có thể khác giữa worker nếu không được chốt.
- Hai worker xử lý cùng logical task có thể đều ghi partial.
- Map/filter đúng nhưng join 1:N sai grain vẫn có thể nhân doanh thu.

Cần phân phối theo key, commit partial có điều kiện, dedup/idempotency toàn cục, fencing writer cũ và đối soát report generation. Phép tổng hợp phải có partial state gộp được; `AVG` cần `sum/count`, còn `COUNT DISTINCT` cần cơ chế hợp nhất phù hợp, không cộng local distinct counts vô điều kiện.

### 11.6. Backpressure và tải hệ thống

Một pipeline dùng Stream API để đọc một `List` lớn có thể cần phân mảnh/chunk theo dung lượng. Streaming có nguồn đến liên tục cần điều tiết:

- Queue có capacity và giới hạn byte.
- Concurrency/rate limit cho enrich REST/DB.
- Timeout/deadline và retry có backoff + jitter.
- Snapshot/checkpoint đủ bền trước ACK.
- Theo dõi consumer lag, retention, outbox pending và watermark lag.
- Không filter bỏ sự kiện chỉ để giảm backlog khi nghiệp vụ yêu cầu đủ dữ liệu.

Nếu nguồn đến 5.000 event/s và sink xử lý 3.000 event/s trong 10 phút, backlog lý tưởng hóa tăng **1.200.000 event**. Java `filter` nhanh hơn không giúp nếu điểm nghẽn thật là sink; phải điều tiết toàn pipeline, không ACK mất dữ liệu.

## 12. Kiểm thử đúng ngữ nghĩa `filter`/`map`

### 12.1. Bất biến ở cấp bản ghi

Với dữ liệu ví dụ:

```text
raw = normalized = outcomes = 14

raw = valid + invalid
14  = 12 + 2

valid = duplicate + unique
12    = 1 + 11

unique = filtered + paid
11     = 2 + 9

paid = unmatched + included
9    = 1 + 8

SUM(report.count) = included = 8

SUM(report.revenue) = 500000 VND
```

Các nhánh là **loại trừ nhau theo thứ tự xử lý**. Nếu một sự kiện đóng góp vào nhiều sliding windows, hoặc join ra nhiều items, `SUM(group.count)=included` phải thay bằng số **contributions** theo grain đã định nghĩa. Không lấy một phương trình của ví dụ áp vào mọi bài toán dữ liệu.

### 12.2. Bảng tình huống kiểm thử

| Test | Đầu vào/tác động | Kết quả đúng |
|---|---|---|
| `map` chuẩn hóa | `" paid "` | `PAID` |
| Filter sau normalize | `" paid "` | Giữ đúng bản PAID |
| Filter raw trước normalize | `" paid "` | Phát hiện bỏ sót; không coi pipeline tương đương |
| Cardinality của map | 14 raw | 14 normalized và 14 outcomes |
| Parse amount | E04 amount `"bad"` | `INVALID_AMOUNT` riêng |
| Parse time | E13 không có offset | `INVALID_TIMESTAMP` riêng |
| Duplicate event | E02 và `" e02 "` | Đếm 1 duplicate, chỉ cộng một lần |
| Duplicate cùng ID khác amount | Thay payload E02 | CONFLICT, không âm thầm chọn bản cuối |
| Business filter | E03/E12 CANCELLED | FILTERED, không INVALID |
| Reference lookup | E07/C99 | UNMATCHED có policy |
| Ngày UTC→VN | E05 18:00Z 01/11 | Nhóm ngày 02/11 |
| Báo cáo theo nhóm | 4 groups | 8 events, 500.000 VND |
| Input bất biến | Chạy toàn pipeline | Raw records không đổi |
| Map short-circuit | Terminal `anyMatch` | Không mong mọi mapper được gọi |
| Stream single-use | `count` rồi `toList` trên cùng stream | Không cho dùng lại |
| Null input | Collection chứa null | Outcome NULL_ROW hoặc guard trước dereference |
| Parallel lambda | Shared ArrayList trong `forEach` | Thiết kế phải được sửa, không tin kết quả |
| Random input order | Shuffle event order | Tổng theo group vẫn bằng nhau nếu dedup conflict policy ổn định |
| Reference snapshot đổi | C01 chuyển vùng | Bản report mới có contract/lineage |
| Retry event | Source redeliver E01 | Không cộng hai lần ở sink |
| One-to-many join | Một order nhiều items | Giữ grain chính xác |
| Source thiếu partition | Manifest yêu cầu P2 nhưng thiếu | Không công bố FULL report |
| Watermark/late event | Event cũ tới trễ | Theo allowed lateness/correction |
| Sink timeout sau commit | Retry mutation | Idempotency key ngăn trùng |

### 12.3. Kiểm thử thuần và property tests

Với một hàm `normalize` thuần túy, cùng input phải có cùng output. Với một `filter` dựa trên status đã normalize, thứ tự dòng vào khác nhau không được làm đổi tập event được giữ. Với `map` 1→1 không ném lỗi và terminal duyệt hết, số outcome phải bằng số input.

Các property quan trọng:

- **Purity:** mapper không sửa raw/source/reference.
- **Idempotent normalization:** normalize(normalize(x)) giữ cùng giá trị nghiệp vụ khi kiểu/hợp đồng cho phép.
- **Stage counts:** source = good+bad; unique+duplicate = valid.
- **Dedup conflict:** cùng ID khác payload không tùy ý giữ first/last.
- **Group invariant:** sum counts và sum amounts đúng tập included.
- **Reproducibility:** cùng snapshot/algorithm/reference/timezone cho cùng group map, bất kể chia partition hợp lệ.
- **Replay safety:** cùng source event bị phát lại không làm tăng đóng góp đã công bố nếu sink idempotent theo hợp đồng.
- **Boundary time:** event sát ranh ngày/cửa sổ được gán theo ZoneId đã chốt.

Một tập test nhỏ PASS không thay thế kiểm thử tải hoặc fault injection, nhất là khi chuyển từ JVM đơn luồng sang cluster.

### 12.4. Chỉ số giám sát hữu ích

| Metric | Ý nghĩa |
|---|---|
| `raw_records_total` | Số bản nguồn được quan sát |
| `normalized_records_total` | Số outcome sau chuẩn hóa |
| `parsed_valid_total` | Số bản hợp lệ |
| `parsed_invalid_total{reason}` | Số bản lỗi từng loại |
| `duplicate_events_total` | Số bản trùng đã loại |
| `event_id_conflict_total` | Số ID trùng payload khác |
| `filtered_records_total{reason}` | Số bản hợp lệ không thuộc KPI |
| `unmatched_reference_total` | Số bản thiếu tham chiếu |
| `included_records_total` | Số bản đóng góp |
| `report_group_count` | Số nhóm đầu ra |
| `report_revenue_vnd` | Tổng doanh thu theo contract |
| `reference_lookup_latency_ms` | Độ trễ enrich |
| `consumer_lag`/`watermark_lag` | Độ trễ nguồn và event time |
| `outbox_pending_count` | Output cần chuyển nhưng chưa commit |
| `reconciliation_failed_total` | Đếm lần đối soát sai |

Tránh gắn `eventId`/`orderId` làm metric label vô hạn; log/trace dùng để truy vết từng bản với retention và quyền truy cập phù hợp.

## 13. Những sai lầm thường gặp

1. **“`filter` giống `map` vì đều dùng lambda.”** Filter quyết định giữ/bỏ, map tạo một giá trị mới.
2. **“`map` tự bỏ null.”** Null có thể tiếp tục qua stream.
3. **“`filter` tự loại trùng.”** Duplicate hợp điều kiện vẫn xuất hiện.
4. **“Cứ filter càng sớm càng tốt.”** Filter trước normalize có thể bỏ sai.
5. **“Parse lỗi chỉ cần trả null.”** Mất reason và source lineage.
6. **“INVALID và CANCELLED đều là filtered.”** Hai nhánh có ý nghĩa khác.
7. **“Thiếu reference nghĩa là khách không hợp lệ.”** Có thể do CDC/reference chưa cập nhật.
8. **“`Optional.empty` cũng là DB timeout.”** Cần outcome phân biệt lỗi hạ tầng.
9. **“`map` luôn chạy ngay.”** Intermediate operations lazy.
10. **“Cùng Stream dùng nhiều terminal operations được.”** Stream tiêu thụ một lần.
11. **“Terminal `anyMatch` đã duyệt mọi event.”** Có thể short-circuit.
12. **“`peek` phù hợp để ACK/ghi audit bắt buộc.”** Không nên.
13. **“Mapper sửa source không ảnh hưởng stream.”** Vi phạm non-interference.
14. **“`parallelStream` cho phép shared `HashMap`, `ArrayList` tùy ý.”** Race và sai dữ liệu.
15. **“`Stream.toList()` luôn mutable.”** Java 17 trả list không sửa được.
16. **“`Collectors.toList()` luôn trả `ArrayList`.”** API không hứa loại cụ thể.
17. **“`map` có thể flatten nested collection.”** Muốn nhiều output phải dùng `flatMap`.
18. **“`Map.get` một lần là join lịch sử đúng.”** Temporal join cần reference version/time semantics.
19. **“`map(Order::amount)` giữ mọi thông tin đối soát.”** Có thể mất ID, source position và group lineage.
20. **“`double` luôn chính xác khi cộng tiền.”** Có rounding/thứ tự cộng.
21. **“Một event có đúng một đóng góp trong mọi KPI.”** Sliding windows hoặc join nhiều dòng có thể khác.
22. **“`distinct` local trên từng partition bằng dedup toàn job.”** Event có thể xuyên partition.
23. **“Map/filter đúng là checkpoint/ACK đúng.”** Stream API không có source/sink transaction.
24. **“Lọc CANCELLED đủ xử lý correction.”** Có thể cần retraction và business version.
25. **“Event nhận muộn thì nhóm theo processing time.”** Phải theo hợp đồng event time.
26. **“Kết quả tổng tiền đúng thì từng vùng/ngày đúng.”** Có thể sai phân nhóm.
27. **“Đổi timezone chỉ đổi nhãn.”** Có thể thay cả group boundaries.
28. **“Có lỗi sink thì retry với mutationId mới.”** Dễ nhân side effect.
29. **“Không thấy CME nghĩa là parallel stream an toàn.”** Concurrency correctness cần bảo vệ khác.
30. **“Khi tải cao cứ filter bỏ event để giảm lag.”** Có thể làm mất dữ liệu nghiệp vụ.

## 14. Bài tập vận dụng

1. Nêu chữ ký của `filter` và `map`; kiểu lambda khác nhau thế nào?
2. Với `[" paid ", "PAID", "CANCELLED"]`, viết pipeline normalize rồi filter.
3. Hoán đổi thứ tự ở câu 2; chỉ ra input nào bị mất.
4. Với input 100 phần tử, `map` thuần 1→1 hoàn tất bình thường tạo bao nhiêu phần tử?
5. Có thể dùng `filter` để biến một input thành ba output không? Phép nào phù hợp?
6. Tại sao `map(x -> null)` không có nghĩa x bị loại?
7. `filter(Objects::nonNull)` giúp tránh lỗi nào và có thể làm mất thông tin gì?
8. Viết `Predicate<Integer>` giữ số dương chẵn bằng `and`.
9. Dùng `map(String::length)` để đổi `Stream<String>` thành `Stream<Integer>`.
10. Dùng `mapToInt(String::length).sum()` để tính tổng độ dài các chuỗi.
11. Một stream chỉ có intermediate operations đã thực thi hàm normalize chưa?
12. Vì sao không thể gọi `count` rồi `toList` trên cùng `Stream`?
13. `findFirst` hoặc `anyMatch` ảnh hưởng thế nào đến side effects trong mapper?
14. Thiết kế `Good/Bad` cho parse amount/time mà không trả null.
15. Viết hai nhánh `filter` để tách các `ParseOutcome` thành good và rejected.
16. Nếu E02 xuất hiện hai lần với cùng payload, filter status PAID có loại trùng không?
17. Nếu E02 xuất hiện với amount khác, nên xử lý conflict thế nào?
18. Thiết kế `map` enrichment trả `Optional<Enriched>` và đếm unmatched.
19. `Optional.empty` có đủ phân biệt reference không tồn tại với DB timeout không?
20. Với 14 raw của bảng, tính `valid,invalid,duplicate,unique,filtered,paid,unmatched,included`.
21. Tính bốn nhóm doanh thu theo ngày Việt Nam từ tám event included.
22. Giải thích E05 UTC 18:00 ngày 01/11 thuộc ngày nghiệp vụ nào.
23. Nếu bỏ global dedup E02, tổng tiền sẽ tăng bao nhiêu?
24. Nếu dùng `Stream.toList()` rồi `add` vào kết quả, điều gì xảy ra?
25. Khi cần `ArrayList` mutable, dùng collector nào để yêu cầu rõ loại dữ liệu?
26. Vì sao map sang `BigDecimal` quá sớm gây mất lineage?
27. Nếu batch có nhiều partition và một partition retry, cơ chế nào ngăn cộng partial hai lần?
28. Tại sao local `distinct` không đủ khi E02 có trong hai worker?
29. Nếu reference C01 đổi vùng giữa batch, cách chốt phiên bản nào giúp giữ tính nhất quán?
30. Một event `eventTime=09:02` được nhận `processingTime=09:17`; có nên dùng `Instant.now` để lọc không?
31. Với một correction từ amount 100.000 thành 120.000, mô tả retraction trước khi apply.
32. Thiết kế test chứng minh mapper không sửa source `List`.
33. Thiết kế test xác nhận các nhánh parse/dedup/filter/join không làm mất bản ghi bất ngờ.
34. Nếu muốn `parallelStream` cho enrichment, cần giới hạn và tính chất thread-safe nào?
35. Trình bày ma trận quan sát các counter và kết quả group để quyết định GO/NO-GO trước publish.

## 15. Tổng kết

**`filter` trả lời “giữ phần tử nào?”, `map` trả lời “mỗi phần tử được chuyển thành gì?”.** Filter giữ kiểu phần tử và có thể giảm số lượng; map có thể đổi kiểu và tạo một kết quả cho mỗi input đã được xử lý bình thường. Cả hai là **lazy intermediate operations**, nên không đặt thao tác bắt buộc như ACK, audit, database write hay bộ đếm correctness thiếu kiểm soát vào side effects của lambda.

Một pipeline có thể được mô tả:

```text
raw
  → map(normalize)
  → map(parse to Good/Bad)
  → filter(Good) / giữ Bad ở quarantine
  → map(extract Event)
  → dedup/conflict handling
  → filter(business policy)
  → map(enrich with versioned reference)
  → filter(eligible and matched)
  → map(to contribution with lineage)
  → group/aggregate
  → reconcile
  → publish
```

Đối với **DATA_PROCESSING**, dùng filter/map đúng nghĩa chưa phải toàn bộ bảo đảm kết quả. Pipeline còn phải xử lý **source snapshot/offset, event-time windows, state, retry, backpressure, idempotency và output version**, đặc biệt khi xử lý batch, streaming và phân tán. Hãy giữ nhánh lỗi và lineage, kiểm tra đẳng thức nguồn→kết quả, so từng nhóm trước khi công bố.

**Ghi nhớ:** Chuẩn hóa trước khi lọc nếu predicate cần giá trị chuẩn; `map` không thay `filter`, `filter` không thay dedup, và Java Stream không thay transaction/checkpoint của engine. Chỉ coi kết quả đáng tin khi **dữ liệu được phân loại rõ ràng, mỗi contribution được tính đúng một lần theo hợp đồng, và báo cáo được đối soát nhất quán từ nguồn tới đầu ra**.
