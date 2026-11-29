# Kiểm soát boxing, cấp phát và kích thước ban đầu

Một pipeline **DATA_PROCESSING** đọc hàng triệu bản ghi, chuẩn hóa mã danh mục, lọc record lỗi, join bảng tham chiếu, gom nhóm và tính doanh thu. Thuật toán có thể đúng nhưng vẫn chậm hoặc bị `OutOfMemoryError` vì hàng triệu đối tượng nhỏ, mảng mở rộng liên tục, bản sao trung gian hoặc `Map` được cấp sức chứa không phù hợp. Trong Java, điều này thường liên quan đến ba quyết định: **boxing primitive thành wrapper**, **cấp phát những gì và trong bao lâu**, và **chọn kích thước ban đầu cho Collections**.

Ví dụ, `long[]` lưu nhiều số tiền dưới dạng primitive, còn `List<Long>` lưu **reference tới đối tượng `Long`**. `Map<String, Long>.merge(...)` thuận tiện cho `SUM` nhưng có thể tạo giá trị boxed mới khi cập nhật. `new ArrayList<>()` tự lớn lên khi thêm phần tử; `new ArrayList<>(100_000)` giảm khả năng phải mở rộng nếu thực sự sắp thêm khoảng 100.000 phần tử nhưng lại giữ vùng tham chiếu trống nếu chỉ có vài trăm phần tử. Sức chứa quá nhỏ **và** sức chứa quá lớn đều có chi phí.

Bài thuộc chương **Collections trong Java**, tập trung vào Java 17, Java Collections và Stream API trong các pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Mục tiêu không phải “tránh mọi object”, mà là **xác định đúng đối tượng cần sống, đo đúng chi phí và tối ưu mà không làm sai kết quả** trong batch, streaming, xử lý song song hay phân tán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **autoboxing**, **unboxing**, primitive và wrapper trong Java, cùng tác động lên số object, GC và lỗi `NullPointerException`.
2. Nhận ra những cấu trúc có thể gây boxing: `List<Long>`, `Map<Key, Long>`, `Stream<Long>`, comparator dùng generic, `Optional<Long>`.
3. Dùng `IntStream`, `LongStream`, `DoubleStream`, `mapToLong`, `comparingLong` và mảng primitive ở những vị trí phù hợp.
4. Phân tích cấp phát theo **mỗi record**, **mỗi khóa nhóm**, **mỗi batch**, **mỗi cửa sổ** và **mỗi request**; phân biệt object trung gian với state phải giữ lâu.
5. Chọn kích thước ban đầu cho `ArrayList`, `HashMap`, `HashSet`, `ArrayDeque` và cấu trúc liên quan trên cơ sở dữ liệu đo được.
6. Phân biệt `size`, **capacity**, **load factor**, ngưỡng resize và **bộ nhớ thực tế**; không coi ước lượng là cam kết byte chính xác.
7. Cân đối cấp trước và backpressure với ngân sách heap, số khóa, payload biến động và độ trễ.
8. Viết Java 17 minh họa dedup và `SUM/COUNT` sử dụng mutable accumulator nội bộ, xuất immutable result, đối chiếu với Stream API.
9. Dùng JFR, GC logs, heap profiler và benchmark có phương pháp để đánh giá allocation rate, latency và throughput.
10. Tránh tối ưu bộ nhớ làm hỏng tính đúng của dedup, join, tiền tệ, window state, retry hoặc publication.

## 2. Mô hình chi phí: dữ liệu, cấu trúc và vòng đời

Khi thiết kế collection cho pipeline, đừng bắt đầu bằng “cần `HashMap` hay `ArrayList`?”. Hãy hỏi:

- **Đơn vị dữ liệu:** bao nhiêu record, byte và khóa nhóm?
- **Thời gian sống:** object chỉ tồn tại trong một vòng lặp hay phải giữ qua checkpoint/window?
- **Kiểu dữ liệu:** giá trị là `long`, `Long`, mảng primitive, object nhiều trường hay payload byte?
- **Mẫu truy cập:** append, lookup, scan, sort, dedup, update theo key hay FIFO?
- **Độ đồng thời:** một thread sở hữu collection hay nhiều worker cần phối hợp?
- **Ngưỡng tài nguyên:** heap, RSS, số byte in flight, GC, độ trễ và tài nguyên sink?

Một sơ đồ chi phí điển hình:

```mermaid
flowchart LR
    A[Source events] --> B[Parse + normalize]
    B --> C[Filter / dedup]
    C --> D[Join / enrichment]
    D --> E[Group / aggregate]
    E --> F[Batch / publish result]
    B -.-> G[Temporary objects]
    C -.-> H[Dedup Map/Set]
    D -.-> I[Reference Map / join state]
    E -.-> J[Accumulator Map]
    F -.-> K[Output records / buffers]
```

Mỗi vùng có chi phí khác nhau. `String` được tạo trong `normalize` có thể chết rất nhanh nếu không dùng; nhưng cùng `String` nếu được giữ làm key trong `HashMap` có thể sống suốt batch hoặc qua nhiều checkpoint. Một `long[2]` dùng làm accumulator có thể tạo **một object cho mỗi key**, trong khi `new Stats(...)` ở mỗi event có thể tạo **một object cho mỗi lần cập nhật**, trừ khi JVM tối ưu bỏ cấp phát.

### 2.1. Cách lập mô hình bộ nhớ gần đúng

```text
Memory ≈ payload retained
       + object headers and fields
       + references / hash table / list backing arrays
       + intermediate copies and serialization buffers
       + state / checkpoint / concurrency overhead
       + safety headroom
```

Đây là mô hình lập ngân sách, **không** phải công thức đo heap byte chính xác. Object headers, alignment, reference size, compressed oops, garbage collector và JVM flags ảnh hưởng kích thước object; việc JVM tối ưu cấp phát cũng ảnh hưởng số byte thực tế.

## 3. Primitive và wrapper: khác nhau ở điều gì?

Java có các kiểu primitive như `int`, `long`, `double` và lớp wrapper tương ứng `Integer`, `Long`, `Double`. Primitive giữ **giá trị**; biến wrapper giữ **reference đến object** (trừ khi một phép tối ưu JVM có thể loại bỏ object ở runtime).

```java
long amount = 1_200L;              // Primitive.
Long boxedAmount = amount;          // Autoboxing thành Long.
long restored = boxedAmount;        // Unboxing thành long.

List<Long> amounts = new ArrayList<>();
amounts.add(amount);                // add(Long): boxing.
long first = amounts.get(0);        // get -> Long, unboxing.
```

Về cú pháp, `amounts.add(amount)` trông như thêm một `long`. Thực tế, generic collection `List<E>` nhận reference type nên `long` phải được chuyển thành `Long` theo ngữ nghĩa ngôn ngữ.

### 3.1. Vì sao boxing có thể tốn bộ nhớ?

Giả sử muốn giữ một triệu giá trị `long`:

| Cấu trúc | Phần lưu giá trị | Điều cần nhớ |
|---|---|---|
| `long[]` | Mỗi phần tử primitive 8 byte | Có overhead của một mảng |
| `List<Long>` | Mảng các reference + các `Long` được tham chiếu | Thường có object/GC overhead cao hơn |
| `Map<String, Long>` | Hash table, node/entry, key và value reference | Tổng chi phí phụ thuộc cardinality và capacity |
| `LongStream` | Chuyển các `long` qua pipeline primitive | Terminal operation quyết định có materialize gì không |

Một triệu `long` trong mảng primitive có khoảng **8.000.000 byte dữ liệu phần tử**, chưa kể header mảng. `List<Long>` có mảng reference, đối tượng wrapper và overhead khác; không có một số byte cố định áp dụng cho mọi JVM.

**Cẩn thận:** `Long.valueOf` có cache cho một vùng giá trị nhỏ (ít nhất từ -128 đến 127 theo hợp đồng), và JIT có thể loại bỏ một số allocation nhờ escape analysis. Vì vậy không được khẳng định “mỗi phép boxing luôn tạo object mới” hoặc suy chi phí tuyệt đối mà chưa đo. Với giá trị tiền ở phạm vi rộng, vẫn phải **xem boxing là một nguồn cấp phát tiềm năng**.

### 3.2. Unboxing với null

```java
Map<String, Long> totals = new HashMap<>();
Long maybeTotal = totals.get("PHONE");  // Có thể null.

// Sai nếu key chưa tồn tại:
// long total = maybeTotal;  // NullPointerException khi unbox.

long total = maybeTotal == null ? 0L : maybeTotal;
```

Với phép tính quan trọng, phải phân biệt:

- Không có key vì nhóm chưa tồn tại → có thể bắt đầu từ 0 nếu contract cho phép.
- Có key nhưng dữ liệu bị thiếu/không hợp lệ → **không** tự biến thành 0.
- Có key với kết quả bằng 0 → khác với chưa có dữ liệu hoặc chưa hoàn tất.

Một fallback tiện lợi trong code không được làm thay đổi ý nghĩa báo cáo.

### 3.3. So sánh wrapper và danh tính

```java
Long a = 1_000L;
Long b = 1_000L;
boolean sameValue = a.equals(b); // true.

// Không dùng a == b để kiểm tra nội dung wrapper:
// == so sánh reference khi hai toán hạng đều là Long.
```

Phạm vi caching có thể khiến `==` “đúng tình cờ” với một số số nhỏ, rồi sai với số khác. Trong Collections, dùng `equals` đúng hợp đồng hoặc unbox sang primitive để so sánh giá trị.

## 4. Autoboxing ẩn trong các phép toán thường dùng

| Mã | Có thể phát sinh boxing? | Lựa chọn khác |
|---|---|---|
| `List<Long>.add(long)` | Có | `long[]` hoặc cấu trúc primitive phù hợp |
| `Map<Key,Long>.put(key,long)` | Có | Mutable primitive accumulator theo key |
| `map.merge(key,1L,Long::sum)` | Có ở giá trị `Long`/kết quả merge | `computeIfAbsent` và cập nhật field `long` |
| `stream.map(Sale::amountCents)` | Trả `Stream<Long>` khi hàm được suy ra trả wrapper | `stream.mapToLong(Sale::amountCents)` |
| `Comparator.comparing(Sale::amountCents)` | Có thể boxing key cho comparator generic | `Comparator.comparingLong(Sale::amountCents)` |
| `Optional<Long>` | Wrapper value | `OptionalLong` nếu chỉ cần số nguyên |
| `Collectors.toList()` sau `mapToObj` | Materialize object list | Giữ primitive stream / xử lý từng record |
| `Collectors.groupingBy(key, summingLong(...))` | Kết quả per key là `Long`; collector cũng có state riêng | Chấp nhận khi phù hợp; hoặc collector state primitive tự định nghĩa |

**Không biến “tránh boxing” thành luật tuyệt đối.** Nếu `List<Long>` chỉ chứa vài chục giá trị trên đường không nóng, độ rõ ràng của code có thể quan trọng hơn lượng allocation nhỏ. Đo ở **hot path** và trên workload thật trước khi đổi kiến trúc.

### 4.1. `Map.merge` dễ đọc nhưng có chi phí cập nhật

```java
Map<String, Long> sumByCategory = new HashMap<>();
for (Sale sale : sales) {
    sumByCategory.merge(
            sale.category(), sale.amountCents(), Math::addExact);
}
```

Đây là đoạn minh họa; `Sale` và `sales` được định nghĩa trong ví dụ Java đầy đủ ở mục 15. Hàm `merge` nhận và trả `Long`, do đó có **đường boxing/unboxing** dù bạn viết `long amountCents`. Phép `Math.addExact` giúp phát hiện overflow, nhưng wrapper vẫn tồn tại ở ranh giới generic.

Khi số record trên mỗi key rất lớn, có thể thay mỗi lần cập nhật `Long` bằng một accumulator mutable **một lần cấp phát cho mỗi key**:

```java
final class MutableSum {
    long cents;
    void add(long delta) {
        cents = Math.addExact(cents, delta);
    }
}

Map<String, MutableSum> sums = new HashMap<>();
for (Sale sale : sales) {
    sums.computeIfAbsent(sale.category(),
            ignored -> new MutableSum()).add(sale.amountCents());
}
```

Cấu trúc này giảm **cấp phát wrapper theo số lần cập nhật**, nhưng vẫn có `Map` entries, keys và một `MutableSum` trên mỗi group. Mutable accumulator chỉ nên thuộc về **một thread hoặc một phạm vi đồng bộ rõ ràng**; dùng chung `HashMap` và đối tượng mutable trong `parallelStream()` không an toàn.

### 4.2. Wrapper ở lớp API có thể vẫn phù hợp

Java Collections chuẩn không cho viết `List<long>` hay `Map<String,long>` với primitive type argument. Vì thế thường chọn:

- Primitive array/buffer cho **dữ liệu số thuần**.
- `Map<Key, MutableStats>` khi nhóm theo object key nhưng muốn cập nhật field primitive.
- `Map<Key, Long>` cho ít nhóm hoặc read-heavy output immutable, khi code đơn giản hơn.
- Thư viện **primitive collection** chuyên dụng nếu đo thấy boxing là bottleneck và đã cân nhắc phụ thuộc/bảo trì.

JDK tiêu chuẩn không cung cấp một bộ `HashMap<long,long>` generic primitive. Đừng viết type argument primitive vì **không biên dịch** ở Java 17.

## 5. Stream API: tránh boxing ở những đường đi nào?

Stream API có hai nhóm:

- `Stream<T>` cho object/reference.
- `IntStream`, `LongStream`, `DoubleStream` cho primitive tương ứng.

Ví dụ tính tổng cent:

```java
long total = sales.stream()
        .mapToLong(Sale::amountCents)
        .reduce(0L, Math::addExact);
```

Sử dụng `mapToLong` giúp các giá trị số đi qua pipeline dưới dạng primitive. `reduce(0L,Math::addExact)` phát hiện overflow của `long`, khác với `LongStream.sum()` vốn không có kiểm tra overflow theo `Math.addExact`.

### 5.1. Ví dụ pipeline dễ materialize nhiều lần

```java
// Không cần tạo danh sách Long nếu chỉ muốn tổng:
List<Long> amounts = sales.stream()
        .map(Sale::amountCents)
        .toList();
long total = amounts.stream().mapToLong(Long::longValue)
        .reduce(0L, Math::addExact);
```

Cách này tạo **danh sách result** với phần tử wrapper để rồi lại đọc nó. Nếu chỉ cần một tổng, hãy tính từ primitive stream trực tiếp.

Lưu ý: **Stream intermediate operations không mặc định tạo một List ở mỗi stage**. Các phép `map`/`filter` thường được pipeline hóa, còn phép như `sorted`/`distinct` và terminal `toList` hoặc `collect` có thể giữ state/materialize. Tránh quy kết “mọi Stream chậm vì tạo nhiều danh sách” khi chưa xem operator cụ thể.

### 5.2. Comparator primitive

```java
Comparator<Sale> byAmount =
        Comparator.comparingLong(Sale::amountCents);
```

`comparingLong` tránh phải đưa key primitive qua comparator generic nhận `Comparable` wrapper. Nhưng sorting bản thân vẫn cần buffer/các phép hoán đổi và thường là **stateful**; tránh boxing không xóa độ phức tạp `O(n log n)` hoặc ngân sách RAM.

### 5.3. `Collectors.summingLong` và `groupingBy`

```java
Map<String, Long> sums = sales.stream().collect(
        Collectors.groupingBy(
                Sale::category,
                Collectors.summingLong(Sale::amountCents)
        )
);
```

Phép `summingLong` dùng primitive mapper và phù hợp nhiều trường hợp. Tuy nhiên:

- Kết quả `Map<String,Long>` có kiểu value wrapper `Long`.
- Mỗi nhóm còn có state collector nội bộ; chi phí cụ thể là chi tiết triển khai và phụ thuộc JVM.
- `summingLong` dùng phép cộng `long` thông thường theo hợp đồng; nếu cần **phát hiện overflow**, dùng collector/reducer có `Math.addExact` hoặc `BigInteger` theo phạm vi.
- `groupingBy` vẫn tạo hash map và giữ state theo số khóa; nếu cardinality lớn, **bộ nhớ group state** có thể lớn hơn chi phí boxing của phép cộng.

**Tối ưu cấu trúc phải giữ tính đúng.** Với tiền, không đổi từ `long` cent sang `double` chỉ để dùng `DoubleStream`. Với `AVG`, merge `(sum,count)`, không lấy trung bình các average từng batch.

## 6. Cấp phát theo record và theo key khác nhau như thế nào?

Giả sử có `N = 5.000.000` event nhưng chỉ `K = 100` danh mục.

Nếu cứ mỗi event tạo một object aggregate mới:

```text
N record -> có thể tạo O(N) Stats trung gian.
```

Nếu mỗi danh mục giữ một mutable accumulator:

```text
K group -> tạo O(K) MutableStats để tích lũy.
```

Sau đó tạo immutable output:

```text
K group -> tạo O(K) ResultStats khi publish.
```

Đây là lý do map-side combine/aggregate cục bộ có thể tiết kiệm allocation, nhưng **không phải mọi pipeline có thể rút về K nhóm**:

- `dedup` theo event ID có thể cần state theo `N` unique IDs.
- `COUNT(DISTINCT)` cần exact set/sketch với ngữ nghĩa riêng.
- Join giữ pending events theo key/time có thể cần **nhiều bản ghi cho mỗi key**.
- Windowed aggregation có thể cần state theo `K × số cửa sổ mở`.
- Output fact-per-event phải giữ mỗi fact cho đến khi sink xác nhận.

Đừng dùng một accumulator nhỏ thay cho state bắt buộc, làm mất khả năng correction/retraction hoặc replay đúng.

### 6.1. Phân loại cấp phát

| Cấp phát | Ví dụ | Hướng giảm |
|---|---|---|
| Per-event wrapper | `Long.valueOf(amount)` | Primitive hot path/accumulator |
| Per-event immutable copy | `new Stats(count+1,sum+amount)` | Mutable state cục bộ, immutable snapshot lúc publish |
| Per-event normalized key | `trim().toUpperCase(...)` | Canonicalize tại ranh giới; không lưu bản dư |
| Per-group state | `HashMap<GroupKey,Stats>` | Chọn key phù hợp và cardinality budget |
| Per-window state | `Map<WindowKey,State>` | Watermark/TTL/chính sách late data |
| Per-batch arrays | Backing array của `ArrayList` | Dự toán/flush; giới hạn số batch in flight |
| Per-join lookup | Kết quả tra cứu và object mapping | Cache theo phiên bản/giới hạn, tránh copy payload dư |
| Serialization buffers | `byte[]`, `ByteBuffer` | Reuse có kiểm soát, giới hạn byte outstanding |
| Log formatting | Ghép `String` mỗi event | Structured/lazy logging, sampling theo policy |

Không tối ưu bằng cách bỏ những trường nghiệp vụ cần cho audit hoặc idempotency. Giảm allocation và giảm độ chính xác là hai chuyện khác nhau.

## 7. Chuẩn hóa khóa: chọn thời điểm tạo String

Một key `" Phone "` và `"PHONE"` có thể là cùng danh mục theo hợp đồng. Trước khi đưa vào `HashMap`, phải canonicalize nhất quán:

```java
static String normalizeCategory(String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException("Missing category");
    }
    return value.trim().toUpperCase(Locale.ROOT);
}
```

Ở đây cần lưu ý:

- `trim`/`toUpperCase` có thể tạo chuỗi mới khi đầu vào thay đổi; đừng đoán số allocation chính xác mà không profile.
- Nếu normalized key đã được cung cấp hợp lệ bởi input contract, không cần normalize lại ở mọi stage.
- `String.intern()` không phải giải pháp mặc định để giảm RAM: nó thay đổi cách giữ reference và có tradeoff cache/intern table, nhất là khi key cardinality cao hoặc không tin cậy.
- Với domain có ít giá trị được biết trước, `enum` cùng `EnumMap`/`EnumSet` có thể đơn giản và gọn hơn key string dài, nhưng phải xét thay đổi schema/danh mục động.
- Với nhiều schema/version, **cùng normalize rule trên mọi node**; sai normalization làm split group, không chỉ tăng số key trong heap.

### 7.1. Tránh tạo khóa tổng hợp bằng nối chuỗi không cần thiết

```java
String key = currency + "|" + category + "|" + businessDay;
```

Cách này tiện nhưng có thể cấp chuỗi mới mỗi record và gặp vấn đề va chạm định dạng nếu các phần có ký tự `|`. Dùng record làm key giúp rõ cấu trúc:

```java
record GroupKey(String currency, String category, LocalDate day) {}
```

Tuy nhiên, `new GroupKey(...)` vẫn có thể là **một allocation per-event** nếu dựng mỗi lần lookup; Java không có tự động interning record. Có thể cân nhắc canonical key object được tái sử dụng trong một scope, dictionary ID hoặc dùng key số nguyên khi đo được hotspot. Chỉ làm vậy khi không đánh đổi identity/version của nhóm.

## 8. `ArrayList`: size khác capacity

`ArrayList` quản lý một mảng tham chiếu bên trong. `size()` là số phần tử logic; **capacity** là số vị trí backing array có thể chứa trước khi cần mở rộng.

```java
List<Sale> rows = new ArrayList<>(10_000);
// rows.size() == 0 ngay sau khi tạo.
// Capacity được yêu cầu ban đầu là 10.000, không phải 10.000 item.
```

Khi thêm phần tử vượt capacity, implementation cần chuẩn bị backing storage lớn hơn và sao chép/di chuyển reference phù hợp. Java API cam kết tăng capacity tự động khi cần, nhưng **không nên xây thuật toán phụ thuộc chính xác hệ số tăng nội bộ** vì đó là chi tiết triển khai.

### 8.1. Khi biết trước số phần tử

```java
List<Sale> batch = new ArrayList<>(expectedRecords);
for (Sale row : input) {
    batch.add(row);
}
```

Hữu ích khi `expectedRecords` tương đối chính xác và batch thật sự cần giữ đủ record trước khi xử lý. Nhưng nếu input streaming vô hạn hoặc phải chỉ giữ một cửa sổ ngắn, việc ép mọi record vào `ArrayList` vẫn là thiết kế sai dù đã cấp trước tối ưu.

### 8.2. Khi estimate quá lớn

Ví dụ đặt `new ArrayList<>(1_000_000)` cho một batch có 100 record:

- Backing array được yêu cầu sức chứa cho một triệu reference.
- `size()` chỉ là 100.
- Phần trống vẫn tiêu tốn bộ nhớ cho đến khi list/backing storage được giải phóng hoặc được thay thế theo cơ chế phù hợp.

Không có cam kết rằng GC sẽ tự thu nhỏ backing array chỉ vì `size()` giảm. `clear()` xóa phần tử nhưng không phải thao tác bảo đảm giảm capacity. `trimToSize()` có thể giảm vùng trống của `ArrayList`, nhưng tạo rủi ro phải tăng trở lại nếu list tiếp tục được dùng.

### 8.3. Dùng `ensureCapacity` có chủ đích

`ArrayList.ensureCapacity(minCapacity)` có thể hữu ích khi một list được tạo trước rồi sau đó mới biết số phần tử:

```java
ArrayList<Sale> rows = new ArrayList<>();
rows.ensureCapacity(estimatedRecords);
```

Đây là **gợi ý trước về capacity**, không làm tăng `size` và không thêm phần tử thật. Không dùng `rows.set(i,value)` ở vị trí chưa có: cần `add` hoặc cơ chế khởi tạo hợp lệ.

### 8.4. Các factory khác có hợp đồng khác

| API | Điều đáng nhớ |
|---|---|
| `new ArrayList<>(n)` | Mutable, yêu cầu capacity khởi đầu |
| `List.of(a,b,...)` | Unmodifiable, không chấp nhận null |
| `Stream.toList()` | Unmodifiable result list; không cam kết class/capacity |
| `Collectors.toList()` | Không cam kết loại List, tính mutable hoặc thread safety |
| `Collectors.toCollection(ArrayList::new)` | Chỉ rõ implementation là ArrayList |
| `Arrays.asList(array)` | List kích thước cố định, backed by array |

Chọn API theo contract mutability, ordering và nhu cầu cập nhật. **Đừng ép kết quả unmodifiable thành mutable** hoặc dùng `Arrays.asList` như một `ArrayList` có thể `add`.

## 9. `HashMap`: load factor, capacity và ngưỡng resize

`HashMap` có **capacity** liên quan tới số bucket, còn `size()` là số mapping. Khi vượt ngưỡng phù hợp, bảng hash thường phải được resize/rehash, có chi phí cấp phát và di chuyển entry.

Constructor thông dụng:

```java
Map<String, MutableSum> byCategory =
        new HashMap<>(initialCapacity);

Map<String, MutableSum> custom =
        new HashMap<>(initialCapacity, 0.75f);
```

`0.75` là **load factor mặc định** thông dụng của `HashMap`; không có nghĩa “Map chỉ chứa tối đa 75% số phần tử” dưới mọi thời điểm. Nó liên quan đến ngưỡng kích hoạt resize và tradeoff giữa thời gian lookup với dung lượng bucket. Implementation Java 17 thường làm capacity bảng theo **lũy thừa của hai**, song public API không yêu cầu người dùng dựa vào số bucket cụ thể để bảo đảm performance.

### 9.1. Ước lượng initial capacity từ số mapping

Nếu dự kiến `N` unique keys và load factor `f`, một gợi ý đầu vào cho constructor:

```text
requiredInitialCapacity ≈ ceil(N / f)
```

Với `N=100.000` và `f=0,75`:

```text
ceil(100.000 / 0,75) = 133.334
```

Trong implementation HashMap thường dùng bảng power-of-two, yêu cầu này có thể dẫn tới capacity thực tại lần cấp bảng là **262.144 bucket**, với ngưỡng resize khác 133.334. Vì vậy:

- **`initialCapacity` truyền cho constructor không nhất thiết là số bucket thực chính xác**.
- Cấp quá cao có thể giữ nhiều bucket trống và tốn thời gian duyệt đối với một số implementation.
- Không có lợi ích nếu số key thật chỉ vài trăm.
- Cần đo phân bố **unique group keys**, không dùng số record để cấp Map theo khóa nhóm.

### 9.2. Một hàm tính gợi ý an toàn hơn cho bài học

```java
static int initialCapacityForKeys(int expectedKeys) {
    if (expectedKeys < 0) {
        throw new IllegalArgumentException("expectedKeys < 0");
    }
    if (expectedKeys == 0) {
        return 0;
    }
    // ceil(4*n/3) tương ứng load factor 0,75;
    // phép tính long tránh overflow trung gian.
    long requested = ((long) expectedKeys * 4L + 2L) / 3L;
    if (requested > (1L << 30)) {
        throw new IllegalArgumentException(
                "Estimate quá lớn; phải giới hạn hoặc partition");
    }
    return (int) requested;
}
```

Đây chỉ là **heuristic cho HashMap mặc định với f=0,75** và workload đủ sức chứa. Hàm cố tình từ chối estimate phi thực tế thay vì cố cấp phát cực lớn rồi gây OOM. Nó không quyết định được RAM thực tế của key, value, node hoặc JVM.

### 9.3. HashMap iteration có thể tốn khi cấp trước quá lớn

Trên những implementation phổ biến, việc duyệt `HashMap` có chi phí phụ thuộc cả **capacity** và **size**; do đó tạo map rất lớn rồi chỉ có vài entry không phải lúc nào cũng nhanh. Để giữ thứ tự insertion, `LinkedHashMap` là lựa chọn riêng có thêm liên kết/overhead; `HashMap` **không bảo đảm thứ tự duyệt**.

Không nên chọn `LinkedHashMap` chỉ vì “Map thông thường ngẫu nhiên”: thứ tự có thể không quan trọng ở aggregate, và thêm cấu trúc có chi phí. Nếu cần output ổn định cho test hoặc publication, có thể sort theo comparator khi **đóng gói output**, thay vì giữ tree/order state trong suốt quá trình ingestion.

## 10. `HashSet` và chi phí dedup

`HashSet<String>` tiện để giữ tập ID đã thấy:

```java
Set<String> seenIds =
        new HashSet<>(initialCapacityForKeys(expectedUniqueIds));
```

Nhưng:

- `expectedUniqueIds` khác `totalReadAttempts` khi nguồn replay nhiều.
- Dedup theo ID cần **identity ổn định**, retention và trạng thái xử lý đã commit; một `HashSet` RAM không tự bảo đảm chống trùng sau crash.
- Giữ hàng chục triệu ID dạng `String` có thể tốn nhiều RAM hơn aggregate theo vài trăm category.
- Một set bit/`BitSet` có thể rất gọn nếu ID là **số nguyên dày đặc, có miền xác định**, nhưng không áp tự động cho UUID/sparse IDs.
- `HashSet` cần `equals/hashCode` ổn định; mutate key object sau insert có thể phá lookup.

### 10.1. Chọn cấu trúc theo phạm vi dedup

| Phạm vi | Phương án tham khảo |
|---|---|
| Một batch nhỏ, không cần restart giữa batch | `HashSet<EventId>` trong RAM, sau đó commit unit nguyên tử |
| Một nguồn replay có thể kéo dài | Durable dedup ledger / keyed state checkpoint |
| ID số nguyên thuộc miền nhỏ | `BitSet` khi mapping ID bảo toàn tính duy nhất |
| Sự kiện nhiều ngày, TTL rõ | State store theo thời gian + đúng retention/replay contract |
| Chỉ cần approximate cardinality | Sketch gần đúng, **không** dùng để bỏ giao dịch |

Bloom filter có false positive nên **không phù hợp làm điều kiện duy nhất để bỏ** record tài chính bắt buộc. Có thể dùng nó làm bộ lọc tiền kiểm rồi xác nhận bằng một store chính xác.

## 11. Những collection khác cũng cần chọn capacity và vòng đời

| Cấu trúc | Hợp với | Nguy cơ/cân nhắc |
|---|---|---|
| `ArrayDeque<E>` | FIFO/LIFO cục bộ, push/pop nhanh | Không thread-safe; không có trần byte payload |
| `ArrayBlockingQueue<E>` | Queue đa thread, bounded theo **số phần tử** | Một phần tử có thể rất lớn; phải giới hạn byte riêng |
| `PriorityQueue<E>` | Top-k, chọn job ưu tiên | Giữ tới `k` phần tử, comparator và ordering phải đúng |
| `EnumMap<K,V>` | Key có tập enum cố định | Không hợp key động chưa được định nghĩa |
| `EnumSet<E>` | Tập cờ enum | Chỉ dùng được với enum |
| `LinkedList<E>` | Dữ liệu node-based với mẫu thao tác phù hợp | Object/node/reference overhead; thường không mặc định nhanh hơn ArrayList |
| `ConcurrentHashMap<K,V>` | Shared map truy cập đồng thời | Nguyên tử ở từng thao tác không làm workflow nhiều bước nguyên tử |
| `TreeMap<K,V>` | Truy vấn có thứ tự/range | Cấu trúc cây và so sánh key có chi phí |

### 11.1. `ArrayDeque` và `ArrayBlockingQueue` khác vai trò

`ArrayDeque` thích hợp cho buffer **một thread**. `ArrayBlockingQueue` hỗ trợ producer/consumer đồng thời với capacity cố định theo **entry count**, nhưng **không** khống chế byte payload thực. Với các record có kích thước biến động, dùng thêm byte budget (ví dụ semaphore/weighted limiter), tính cả payload đã dequeue nhưng còn đang xử lý.

### 11.2. Top-k không nhất thiết phải sort tất cả

Nếu chỉ cần 100 đơn hàng lớn nhất trong 10 triệu đơn:

- `stream.sorted(...).limit(100)` vẫn có thể phải xử lý state/sort quy mô lớn tùy cách engine thực thi.
- Một `PriorityQueue` giới hạn 100 phần tử có thể cho bộ nhớ `O(k)` và thời gian `O(n log k)` khi dữ liệu stream, miễn comparator/tie-break và chính sách loại đúng.

Không làm mất độ chính xác khi có ties hoặc yêu cầu thứ tự toàn cục; và không biến top-k approximate thành exact nếu hợp đồng không cho phép.

### 11.3. Thread safety không đồng nghĩa exactly-once

`ConcurrentHashMap` giải quyết một phần truy cập đồng thời, nhưng không tự:

- Ghi offset nguồn và result trong cùng transaction;
- Cứu state sau crash;
- Chống event replay xuyên máy;
- Bảo đảm join/window ordering;
- Công bố snapshot nguyên tử.

Tránh tối ưu bằng một shared mutable map nếu mô hình chia **partition-local ownership + merge** dễ kiểm chứng hơn.

## 12. Chọn sizing theo phân bố, không chỉ theo trung bình

Một dataset có:

```text
1.000.000 record
100 category bình thường
Một lượng nhỏ record mang category sai sinh ra 200.000 key lạ
```

Nếu estimate `expectedKeys=100` rồi map phát triển tới 200.100 key, bạn có thể thấy resize, GC và memory tăng mạnh. Nếu ngược lại cấp trước 200.100 key cho dataset sạch, bạn trả chi phí bucket trống vô ích.

Nên đo:

- `records_per_batch_p50/p95/max`.
- `unique_keys_per_batch_p50/p95/max`.
- `key_length_bytes` và payload bytes, không chỉ count.
- `key_skew`: hot key có nhiều event, có thể ít unique key nhưng áp lực CPU lớn.
- `resize/rehash cost` theo profiler hoặc benchmark.
- `heap_used/allocated_bytes_per_record` trước và sau thay đổi.

**Không pre-size theo `N` nếu collection giữ một phần nhỏ `K` của dữ liệu.** Với `groupBy(category)`, estimate cần dựa vào số **category**, không phải số sự kiện.

### 12.1. Với số lượng không biết trước

Một chính sách thực dụng:

1. Bắt đầu với capacity nhỏ/hợp lý, không ấn định toàn bộ RAM.
2. Theo dõi số key và byte thực tế.
3. Giới hạn số phần tử/byte nếu đó là queue hoặc state có khả năng tăng vô hạn.
4. Flush/split/partition hoặc spill khi gần memory budget.
5. Benchmark các mốc capacity khác nhau trên phân bố gần production.

Ngưỡng memory hard limit **không thể được đảm bảo** chỉ bằng `new HashMap<>(n)` hoặc `new ArrayList<>(n)`: capacity là số slot, không phải số byte thực của object graph.

## 13. Cân đối RAM và độ trễ của pipeline

Giả sử một worker có ngân sách heap phục vụ các object được đo là `1.024 MiB`:

| Hạng mục | Ngân sách minh họa |
|---|---:|
| Runtime/baseline và reference mapping | 250 MiB |
| Dedup/join/window state | 300 MiB |
| In-flight batches/serialization | 120 MiB |
| Headroom và biến động GC | 150 MiB |
| **Còn có thể cân nhắc cho collections/buffers khác** | **204 MiB** |

`1024 - 250 - 300 - 120 - 150 = 204 MiB`. Đây chỉ là phép **phân bổ trên cùng một ranh giới heap**. Tiến trình/container còn native memory, thread stack, JIT và I/O buffers nằm ngoài heap nên cũng cần ngân sách **RSS/container** riêng.

### 13.1. Bộ nhớ không được dùng hết chỉ để giảm resize

Nếu `ArrayList` được cấp trước một triệu phần tử nhưng thực tế chỉ chứa 10.000, khoảng trống backing array cạnh tranh với dedup/window state. Hệ thống có thể giảm một lần resize nhưng khiến GC và peak heap xấu hơn.

### 13.2. Queue capacity khác batch size và request concurrency

| Khái niệm | Điều nó giới hạn |
|---|---|
| `ArrayList(initialCapacity)` | Sức chứa backing array ban đầu; **không giới hạn size tối đa** |
| `ArrayBlockingQueue(capacity)` | Số phần tử tối đa trong queue |
| `maxBatchRecords` | Bao nhiêu record trong một lần flush |
| `maxBatchBytes` | Byte của một batch |
| `inFlightRequests` | Số request sink/API chưa hoàn tất |
| `outstandingPayloadBytes` | Byte từ khi nhận đến khi payload được giải phóng/commit |

Không nhầm preallocation với backpressure. `ArrayList<>(100)` vẫn có thể lớn tới hàng triệu phần tử nếu producer cứ `add` mãi. Để điều tiết tải, cần **giới hạn thực, tín hiệu block/reject/pause và cơ chế giữ dữ liệu bền vững**.

## 14. Chi phí trong batch, streaming và phân tán

### 14.1. Batch hữu hạn

Batch có thể biết kích thước từ số dòng file, manifest hoặc partition metadata. Có thể cấp một `ArrayList` hoặc `HashMap` phù hợp trước mỗi chunk:

```text
Chunk 0 -> parse/normalize -> partial aggregate -> commit
Chunk 1 -> parse/normalize -> partial aggregate -> commit
...
```

Nhưng phải chú ý:

- Không đọc cả file vài chục GiB thành một `List<Sale>` chỉ để biết kích thước.
- Chia chunk theo record **và byte** nếu payload kích thước khác nhau.
- Nếu partial aggregate có thể merge, giữ state theo **K key** thay vì N record.
- Dữ liệu cần dedup xuyên chunk cần state/ledger xuyên chunk; không reset set rồi cho trùng đi qua.
- Gắn run/partition/version để retry không cộng partial hai lần.

### 14.2. Streaming liên tục

Streaming không có “số record cuối cùng” để cấp trước toàn bộ:

- Bounded queue/in-flight budget là thiết kế quan trọng hơn pre-size cực lớn.
- Keyed state cho dedup/join/window phải được dọn theo watermark, TTL và retention hợp lệ.
- Một watermark chậm có thể giữ nhiều cửa sổ, tăng `HashMap/Set` memory dù queue còn ít phần tử.
- HashMap resize trong lúc burst gây pause/CPU spike; có thể pre-size **từng partition/từng window** theo thống kê đã đo.
- Cấp trước toàn bộ số key của cả ngày cho mỗi window vài phút có thể gây lãng phí rất lớn.

Đặc biệt, **không dọn state sớm chỉ để giảm allocation** nếu event đến muộn còn được phép cập nhật/retraction. Kết quả sai không phải đánh đổi hợp lệ lấy throughput.

### 14.3. Xử lý phân tán

Khi có `W` worker, mỗi worker cấp `M_map`:

```text
TotalMapBudget ≈ W × M_map
```

Nếu autoscale từ 8 lên 32 worker, tổng preallocated heap có thể tăng gấp bốn nếu mỗi worker vẫn cấp cùng kích thước, dù dữ liệu chia đều và thực ra **mỗi worker nhận ít record hơn**.

Cần tính cả:

- Network/shuffle buffers, serializer và data locality.
- Reference/broadcast join copy trên mỗi worker.
- Mapper-local combine state và reducer state.
- Skew: một hot key có thể chiếm phần lớn state ở một reducer.
- Retry/speculative tasks: nhiều attempt có thể giữ object graph trùng nhau.
- Checkpoint/snapshot copies trong quá trình ghi state.

**Nhiều worker hơn không luôn ít RAM hơn**. Thực tế còn phụ thuộc số bản sao reference, số partition trống, checkpoint, GC và overhead JVM của từng worker.

## 15. Ví dụ Java 17 hoàn chỉnh: giảm boxing ở đường tổng hợp nóng

Ví dụ dùng sáu business event hợp lệ (có một correction âm) và thêm hai lần giao lại:

```text
E1 USD PHONE  +1200
E2 USD BOOK    +700
E3 USD PHONE   -100
E4 USD LAPTOP +2500
E5 USD BOOK    +300
E6 USD PHONE   +500
Replay E1 và E3 (cùng ID/nội dung)
```

Hợp đồng:

- `eventId` định danh một event bất biến; retry cùng ID/cùng payload **không cộng lần hai**.
- Cùng ID nhưng payload khác là **conflict**, không được tự bỏ qua.
- `amountCents` là `long`, cùng `currency=USD`, được kiểm tra overflow bằng `Math.addExact`.
- `category` được chuẩn hóa về chữ hoa trong JVM; kết quả cuối theo category.
- HashMap dùng estimate dựa vào **số ID khác nhau** và **số nhóm khác nhau**. Estimate sai chỉ ảnh hưởng efficiency, **không được làm mất record**.
- Mutable accumulator chỉ ở trong một phương thức, **một thread**. Kết quả công bố là immutable record/map.

Để giải thích allocation, chương trình so sánh kết quả từ accumulator primitive với giá trị baseline trên primitive Stream. Đây **không phải benchmark** và không khẳng định số byte bộ nhớ cụ thể.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public class CollectionsSizingDemo {
    record Sale(String eventId, String category, long amountCents) {}

    record Totals(long count, long sumCents) {}

    record Summary(
            Map<String, Totals> byCategory,
            long uniqueEvents,
            long duplicateAttempts
    ) {
        Summary {
            byCategory = Map.copyOf(byCategory);
        }
    }

    // Chỉ một object tích lũy cho mỗi distinct group key.
    static final class MutableTotals {
        private long count;
        private long sumCents;

        void add(long amount) {
            long newCount = Math.addExact(count, 1L);
            long newSum = Math.addExact(sumCents, amount);
            count = newCount;
            sumCents = newSum;
        }

        Totals snapshot() {
            return new Totals(count, sumCents);
        }
    }

    static int initialCapacityForKeys(int expectedKeys) {
        if (expectedKeys < 0) {
            throw new IllegalArgumentException("expectedKeys < 0");
        }
        if (expectedKeys == 0) {
            return 0;
        }
        long requested = ((long) expectedKeys * 4L + 2L) / 3L;
        if (requested > (1L << 30)) {
            throw new IllegalArgumentException(
                    "Estimate qua lon: can chunk/partition");
        }
        return (int) requested;
    }

    static String normalizeCategory(String category) {
        if (category == null || category.isBlank()) {
            throw new IllegalArgumentException("Missing category");
        }
        String normalized =
                category.trim().toUpperCase(Locale.ROOT);
        if (normalized.isBlank()) {
            throw new IllegalArgumentException("Blank category");
        }
        return normalized;
    }

    static Summary summarize(
            Iterable<Sale> input,
            int estimatedDistinctIds,
            int estimatedGroups
    ) {
        Map<String, Sale> acceptedById =
                new HashMap<>(
                        initialCapacityForKeys(estimatedDistinctIds));

        Map<String, MutableTotals> accumulators =
                new HashMap<>(
                        initialCapacityForKeys(estimatedGroups));

        long unique = 0L;
        long duplicate = 0L;

        for (Sale sale : input) {
            if (sale == null || sale.eventId() == null
                    || sale.eventId().isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid event identity");
            }

            Sale previous = acceptedById.putIfAbsent(
                    sale.eventId(), sale);
            if (previous != null) {
                if (!previous.equals(sale)) {
                    throw new IllegalStateException(
                            "Duplicate ID with different payload");
                }
                duplicate = Math.addExact(duplicate, 1L);
                continue;
            }

            String key = normalizeCategory(sale.category());
            MutableTotals totals = accumulators.computeIfAbsent(
                    key, ignored -> new MutableTotals());
            totals.add(sale.amountCents());
            unique = Math.addExact(unique, 1L);
        }

        Map<String, Totals> output = new TreeMap<>();
        accumulators.forEach((key, value) ->
                output.put(key, value.snapshot()));

        // Bản xuất chỉ giữ Totals immutable theo K groups.
        return new Summary(output, unique, duplicate);
    }

    static long checkedTotal(Map<String, Totals> results) {
        return results.values().stream()
                .mapToLong(Totals::sumCents)
                .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<Sale> unique = List.of(
                new Sale("E1", " phone ", 1200L),
                new Sale("E2", "book", 700L),
                new Sale("E3", "phone", -100L),
                new Sale("E4", "LAPTOP", 2500L),
                new Sale("E5", "BOOK", 300L),
                new Sale("E6", "Phone", 500L)
        );

        // Biết chính xác số record trong ví dụ -> pre-size list.
        List<Sale> attempts = new ArrayList<>(unique.size() + 2);
        attempts.addAll(unique);
        attempts.add(unique.get(0)); // Replay E1.
        attempts.add(unique.get(2)); // Replay E3.

        // Estimate cho ID khác estimate cho category!
        Summary summary = summarize(attempts, 6, 3);

        long baseline = unique.stream()
                .mapToLong(Sale::amountCents)
                .reduce(0L, Math::addExact);
        long aggregateTotal = checkedTotal(summary.byCategory());
        if (baseline != aggregateTotal
                || summary.uniqueEvents() != 6L
                || summary.duplicateAttempts() != 2L) {
            throw new AssertionError("Dedup/SUM mismatch");
        }

        System.out.println("unique=" + summary.uniqueEvents());
        System.out.println("duplicateAttempts="
                + summary.duplicateAttempts());
        System.out.println("totalCents=" + aggregateTotal);

        Map<String, Totals> ordered =
                new TreeMap<>(summary.byCategory());
        ordered.forEach((category, totals) ->
                System.out.println(category
                        + " count=" + totals.count()
                        + " sumCents=" + totals.sumCents()));

        // Mảng primitive không cần List<Long> nếu chỉ tính tổng.
        long[] amounts = {1200L, 700L, -100L, 2500L, 300L, 500L};
        long arrayTotal = java.util.Arrays.stream(amounts)
                .reduce(0L, Math::addExact);
        if (arrayTotal != baseline) {
            throw new AssertionError("Primitive array mismatch");
        }
    }
}
```

Kết quả dự kiến:

```text
unique=6
duplicateAttempts=2
totalCents=5100
BOOK count=2 sumCents=1000
LAPTOP count=1 sumCents=2500
PHONE count=3 sumCents=1600
```

`1200 + 700 - 100 + 2500 + 300 + 500 = 5100` cent. Phần `summarize` giữ **một accumulator cho mỗi category**; không tạo `Long` mới cho từng lần cộng. `acceptedById` giữ các `Sale` để phát hiện cùng event ID nhưng payload mâu thuẫn; nó vẫn chiếm RAM theo số **unique IDs**.

### 15.1. Tại sao `computeIfAbsent` hữu ích?

```java
MutableTotals totals = accumulators.computeIfAbsent(
        key, ignored -> new MutableTotals());
totals.add(sale.amountCents());
```

Với `HashMap` một thread, mapping function chỉ cần tạo object khi chưa có key; các event sau cập nhật field primitive của cùng object. Điều này giúp tránh tạo một `Totals`/`Long` mới cho mỗi record **ở đường cập nhật aggregate**, nhưng không loại mọi allocation ở parse/normalize/dedup.

Không đem đoạn code này vào `parallelStream().forEach(...)` với shared `HashMap`. Khi xử lý song song, nên dùng thread-confined partial maps rồi merge đúng hoặc thiết kế đồng bộ có chứng minh tính đúng.

### 15.2. Những điều code này **không** bảo đảm

1. **Không có source/broker, checkpoint, database transaction hay sink ngoài.** Mã chỉ kiểm chứng số học trong một lần chạy Java.
2. `acceptedById` không sống sau restart; production cần dedup state/ledger bền vững phù hợp phạm vi replay.
3. `List<Sale> unique` và `attempts` là dữ liệu có sẵn trong RAM để minh họa. Pipeline thật có thể đọc từ `Iterator`/streaming connector mà không materialize toàn bộ nguồn.
4. `String` category có thể được cấp mới trong `normalizeCategory`; muốn biết chi phí thực cần JFR/heap profiler.
5. Hàm capacity là heuristic cho HashMap mặc định, không bảo đảm số byte hoặc không resize mọi implementation.
6. `MutableTotals` chỉ an toàn khi được sở hữu bởi một thread/phạm vi đồng bộ.
7. Nếu xảy ra exception giữa cập nhật map/aggregate, phương thức không công bố output; nhưng nó không đại diện transaction/rollback của hệ thống thật.
8. `CORRECTION -100` là đóng góp delta hợp lệ theo ví dụ, chưa gắn revision hay trừ fact cũ; nghiệp vụ thật cần identity/revision/retraction.
9. Chỉ xử lý một currency và không join. Với nhiều currency hoặc các reference version khác nhau, key/output phải đầy đủ các thành phần phân nhóm.
10. `Map.copyOf` tạo view map không sửa qua API nhưng **không tự deep-copy** value mutable; ở đây `Totals` là immutable record.
11. Không đo throughput/GC/allocated bytes và không thực hiện JMH; việc code đúng không chứng minh performance tốt nhất.

## 16. So sánh hai hướng nhóm dữ liệu

### 16.1. Nhóm giữ toàn bộ record

```java
Map<String, List<Sale>> grouped =
        sales.stream().collect(Collectors.groupingBy(Sale::category));
```

Phù hợp khi thực sự cần toàn bộ record để join tiếp, kiểm tra thứ tự hoặc áp logic không thể merge. Nhưng nếu chỉ cần `SUM/COUNT`:

- Mỗi group có một list và backing storage.
- Toàn bộ reference tới các record còn tồn tại ít nhất tới khi grouped được giải phóng.
- Số object/bytes giữ có thể tăng theo `N`, không chỉ `K`.

### 16.2. Nhóm chỉ giữ state có thể gộp

```java
Map<String, MutableTotals> grouped = new HashMap<>();
for (Sale row : sales) {
    grouped.computeIfAbsent(
            row.category(), ignored -> new MutableTotals()
    ).add(row.amountCents());
}
```

Ở đây state tăng theo số group `K`, không phải số record `N` (chưa tính nơi giữ `sales` và key normalization). Nhưng nó **không thể tái tạo từng event gốc**. Nếu có correction đổi category cũ, phải giữ fact/revision hoặc một cơ chế retraction khác; không được tối ưu mất state cần thiết.

### 16.3. Chỉ so allocation khi output có cùng semantics

Đừng benchmark `groupingBy` để giữ tất cả record và so với `SUM` để kết luận thuật toán thứ hai “luôn tốt hơn” khi hai phép có **output contract khác nhau**. Cần so các implementation thực sự làm cùng công việc, trên cùng schema, input, cardinality và thứ tự/exception semantics.

## 17. Tối ưu allocation khi xử lý đồng thời

### 17.1. Thread-local accumulator và reduce theo partition

Một cách giảm contention:

```text
Partition 0 -> Map<Category, MutableTotals> riêng
Partition 1 -> Map<Category, MutableTotals> riêng
Partition 2 -> Map<Category, MutableTotals> riêng

Sau khi mỗi partition hoàn thành:
  merge SUM/COUNT theo key
  -> immutable result snapshot
```

Lợi ích: mỗi map mutable có **một owner**, giảm locking ở hot path. Đổi lại, nếu có `P` partition và `K` key xuất hiện mỗi partition, số accumulator có thể tới `P × K`, tăng overhead so với một map chung. Cần cân nhắc giữa CPU contention và memory.

### 17.2. Parallel Stream có thể thêm bộ nhớ và task

`parallelStream()` phù hợp với một số tập dữ liệu CPU-bound lớn, nhưng:

- Chia/merge partial state có thể phát sinh allocation.
- Giữ ordering hoặc dùng collector không thread-safe có thể tốn đồng bộ.
- Nhiều tác vụ cùng gọi database/API làm quá tải resource đích.
- Với shared mutable state, phải có thiết kế thread safety rõ.
- Thứ tự cộng `double` có thể khác, làm sai khác rounding; `long` có overflow cần chính sách.

Đánh giá dựa trên throughput, GC, p95/p99 latency và tính đúng dưới workload thực, không chỉ số thread.

### 17.3. Đừng submit task vô hạn

`ExecutorService.submit` cho hàng triệu record có thể tạo nhiều `Future`/closure/queue entries. Dù từng task nhỏ, tổng allocation và backlog lớn. Nên giới hạn **in-flight task count và byte budget**, batch hợp lý, backpressure tới nguồn và tránh tạo bản sao payload cho mỗi task.

## 18. Benchmark: chứng minh tối ưu thay vì phỏng đoán

Một benchmark tốt nên phân biệt:

- **Throughput:** record/giây hoặc byte/giây.
- **Latency:** p50/p95/p99 end-to-end và theo stage.
- **Allocation rate:** byte cấp phát/record hoặc MB/s.
- **Peak live heap:** lượng object còn sống ở thời điểm áp lực.
- **GC:** thời gian pause, tần suất, allocation pressure.
- **CPU:** serialization, hashing, normalization, boxing, resize.
- **Correctness:** đối soát output trước/sau tối ưu.

### 18.1. Công cụ thực hành

| Công cụ/kỹ thuật | Phù hợp để |
|---|---|
| **Java Flight Recorder (JFR)** | Quan sát allocation, GC, CPU, exception và một số sự kiện JVM |
| **Java Mission Control (JMC)** | Phân tích recording JFR |
| **GC logs** | Xem pause/heap/collector behavior |
| **Heap dump/profiler** | Xác định object graph và retained memory |
| **JMH** | Microbenchmark với warmup/fork/blackhole phù hợp |
| **End-to-end load test** | Đo queue, sink throughput, p99, backpressure và publication |

Không coi `System.nanoTime()` đo một vòng lặp đơn lẻ là benchmark đủ tin cậy. JIT warmup, dead-code elimination, GC, CPU frequency, cache, dữ liệu nhỏ và việc tạo input bên trong vòng đo có thể làm sai kết luận.

### 18.2. Ví dụ cấu hình quan sát

Một JVM Java 17 có thể bật GC logging để điều tra trong môi trường thử nghiệm:

```text
java -Xms512m -Xmx512m -Xlog:gc* CollectionsSizingDemo
```

Hoặc ghi một phiên JFR với tùy chọn phù hợp của JDK được triển khai:

```text
java -XX:StartFlightRecording=filename=collections-sizing.jfr,duration=60s CollectionsSizingDemo
```

Các lệnh là **minh họa lựa chọn công cụ**, không phải một lần đo thật của bài. Tập demo chỉ vài record nên không có ý nghĩa benchmark performance; cần workload có phân bố gần production và khối lượng đủ lớn. Một số sự kiện JFR có sampling/threshold, vì thế cần diễn giải đúng thay vì coi mọi recording là đo chính xác mọi allocation.

### 18.3. Ma trận thử nghiệm nên giữ cùng ý nghĩa

| Phương án | Input/semantics | Điều cần so |
|---|---|---|
| A — `Map<Key,Long>.merge` | SUM theo key, long có overflow policy | Allocation/record, throughput |
| B — `Map<Key,MutableTotals>` | SUM/COUNT theo key, đúng cùng event set | Object/group, CPU/GC |
| C — `groupingBy + summingLong` | SUM theo key, so trên tập không overflow | Collector state, throughput |
| D — `long[]` cho vector thuần | Chỉ dữ liệu số, cùng phép reduce | Payload/heap và scan speed |
| E — ArrayList không pre-size | Cùng N record, cùng vòng đời | Resize, peak live heap |
| F — ArrayList pre-size gần đúng | Cùng N record | Throughput và memory |
| G — HashMap pre-size từ K | Cùng unique key distribution | Resize, iteration, allocation |

Với `A/B/C`, nếu dữ liệu có overflow hoặc correction, phải bảo đảm **cùng hợp đồng xử lý**; không được đánh giá “nhanh hơn” bằng cách bỏ kiểm tra overflow.

## 19. Quy trình chọn kích thước ban đầu cho một pipeline

### Bước 1 — Xác định đối tượng và phạm vi

`ArrayList` dùng để giữ một batch 1.000 record hay tất cả event trong 24 giờ? `HashMap` có key theo category, theo customer hay theo event ID? Khi tính `N`, phải tính đúng **đơn vị mà collection lưu**.

### Bước 2 — Thu thập phân bố thật

Lấy mẫu đủ đại diện theo giờ cao điểm, loại nguồn, version và partition; đo record/byte, unique key count, key length và hot-key skew. Không chỉ lấy một giá trị trung bình rồi nhân.

### Bước 3 — Chọn ứng viên an toàn

- Với batch có N record đã biết, cân nhắc `new ArrayList<>(N)` nếu sẽ giữ hết.
- Với map dự kiến K key, cân nhắc initial capacity theo K/load factor.
- Với input không biết điểm kết thúc, đặt giới hạn queue/batch/state rõ, không cấp trước theo “tổng event cả năm”.
- Với state lớn, cân nhắc partition, spill, persistent state backend hoặc thay thuật toán.

### Bước 4 — Tính toàn bộ object graph và ngân sách

Bao gồm key/value, backing arrays, batch đang chạy, state join/dedup/window, serialization, output snapshot, checkpoint copies, thread stacks và native buffers ở đúng ranh giới.

### Bước 5 — Benchmark cùng kết quả

So trước/sau bằng JFR/GC logs/JMH và bài test end-to-end. Dùng baseline đếm/SUM theo event IDs, currency, group, window; **tối ưu chỉ được giữ khi kết quả không đổi**.

### Bước 6 — Bảo vệ production

Đặt alert cho allocation rate, live heap, p99 latency, GC pause, queue depth/bytes, map cardinality, checkpoint lag, OOM/restart và sink/backpressure. Khi dữ liệu vượt estimate, hệ thống phải có cơ chế xử lý an toàn, không âm thầm drop record để giữ số heap đẹp.

## 20. Bẫy kỹ thuật và nghiệp vụ thường gặp

1. **Coi `List<Long>` lưu primitive trực tiếp.** Nó giữ reference tới wrapper.
2. **Tuyên bố một phép boxing luôn cấp object mới.** Cache và JIT có thể thay đổi chi phí thực.
3. **Dùng `==` cho hai wrapper để so giá trị.** Có thể so identity sai.
4. **Unbox `Map.get` khi key không có.** Gây `NullPointerException`.
5. **Coi null, 0 và missing business data là giống nhau.** Làm sai báo cáo.
6. **Chọn `map` rồi `toList` để chỉ tính tổng.** Materialize wrapper/result không cần thiết.
7. **Cho rằng mọi Stream tạo list ở mỗi stage.** Chỉ một số operator/terminal materialize hoặc giữ state.
8. **Dùng `DoubleStream` tính tiền để “giảm allocation”.** Floating point có sai số nghiệp vụ.
9. **Dùng `LongStream.sum` mà bỏ chính sách overflow.** Có thể wrap âm thầm.
10. **Dùng `Map.merge` cho hot key và không đo boxing.** Có thể phát sinh allocation cập nhật.
11. **Đổi sang accumulator mutable rồi chia sẻ qua nhiều thread không đồng bộ.** Tạo data race/lost update.
12. **Pre-size HashMap bằng số event thay vì số distinct group keys.** Lãng phí bucket.
13. **Nhầm `size` với capacity của ArrayList.** Cấp `new ArrayList<>(1000)` không thêm 1000 item.
14. **Coi `clear()` luôn giải phóng backing array.** Capacity có thể giữ lại.
15. **Phụ thuộc hệ số tăng hoặc số bucket nội bộ tuyệt đối.** Implementation có thể khác.
16. **Khởi tạo list/map cực lớn để “chắc chắn không resize”.** Có thể OOM hoặc khiến GC tệ hơn.
17. **Giới hạn `ArrayList(initialCapacity)` như queue bounded.** Nó vẫn có thể tăng size.
18. **Dùng HashSet RAM làm dedup bền vững.** Crash/replay có thể làm tính trùng.
19. **Dùng Bloom filter false-positive để loại bỏ giao dịch.** Có nguy cơ mất dữ liệu hợp lệ.
20. **Cắt ngắn watermark/TTL để tiết kiệm RAM.** Late data hợp lệ bị coi là quá muộn.
21. **Coi ConcurrentHashMap là transaction/atomic publication.** Không bảo đảm nhiều side effect.
22. **Dùng `parallelStream()` làm tăng shared HashMap throughput bằng mọi giá.** Có thể race và tăng allocation.
23. **Coi JMH 5 record hoặc `nanoTime` một lần là benchmark production.** Dễ bị JIT/GC chi phối.
24. **Không tách per-event và per-key allocation.** Tối ưu nhầm điểm nóng.
25. **Quên native RSS/serialization buffers khi đặt `-Xmx`.** Container có thể OOM dù heap còn khoảng trống.
26. **Giảm object bằng cách bỏ event ID/version.** Dedup/correction/đối soát không còn đúng.
27. **Chỉ đo throughput mà không đối chiếu SUM/COUNT theo khóa.** Có thể nhanh hơn nhờ mất dữ liệu.

## 21. Bài tập vận dụng

**Bài 1 — Primitive và wrapper.** Giải thích vì sao `long[]` không cần wrapper cho mỗi phần tử, còn `List<Long>` có ranh giới boxing. Nêu hai yếu tố khiến byte RAM thực khác máy khác.

**Bài 2 — Unboxing null.** `Map<String,Long>` không có key PHONE. Điều gì xảy ra nếu gán `long total = map.get("PHONE")`? Thiết kế cách xử lý phân biệt chưa có nhóm với record bị thiếu amount.

**Bài 3 — So sánh `Long`.** Tại sao `a == b` không đáng tin để so hai `Long`? Viết cách kiểm tra giá trị đúng và thử các số nhỏ/lớn.

**Bài 4 — Primitive Stream.** Viết pipeline tính tổng `amountCents` bằng `mapToLong` và `Math.addExact`. Vì sao cách này tốt hơn materialize `List<Long>` chỉ để tính tổng?

**Bài 5 — Overflow.** Tạo một tập có tổng vượt `Long.MAX_VALUE`. So hành vi `sum()` với `reduce(0L,Math::addExact)`. Nêu lựa chọn kiểu số/validation thích hợp với nghiệp vụ.

**Bài 6 — Map merge vs mutable accumulator.** Tính `SUM/COUNT` cho 1 triệu record với 100 key bằng hai cách. Phác thảo phép đo allocation, GC và correctness; không kết luận trước khi benchmark.

**Bài 7 — Group vs record count.** 5 triệu event thuộc 100 category. Nếu dùng `HashMap<Category,Accumulator>`, estimate capacity nên dựa vào 100 hay 5 triệu? Vẫn có state nào theo N event?

**Bài 8 — ArrayList.** Mô tả khác nhau giữa `new ArrayList<>(100000)` và một list thực sự chứa 100.000 phần tử. `size()` trả gì ngay sau constructor?

**Bài 9 — Overpreallocation.** Một batch thường có 200 record nhưng đôi lúc 20.000. Nên luôn khởi tạo capacity=20.000 không? Đề xuất thử nghiệm và giới hạn byte.

**Bài 10 — HashMap load factor.** Với 100.000 distinct key và load factor 0,75, tính `ceil(N/f)`. Giải thích vì sao capacity thực có thể khác con số tính.

**Bài 11 — Unique keys skew.** Một luồng có 100 key bình thường nhưng thêm 200.000 key lỗi do schema drift. Nếu đã pre-size theo 100, hệ thống phải làm gì ngoài resize để không công bố kết quả sai?

**Bài 12 — Canonicalization.** Các category `"Phone"`, `" PHONE "` và `"phone"` nên được nhóm thế nào theo contract? Xác định chi phí tạo String trong hot path và một phương án tối ưu có kiểm chứng.

**Bài 13 — GroupKey record.** So sánh key nối chuỗi `currency+"|"+category` với `record GroupKey(currency,category)` về identity, correctness và allocation. Nêu cách xử lý thành phần có ký tự `|`.

**Bài 14 — Mutable accumulator.** Tại sao `Map<Key,MutableStats>` có thể tạo ít object per-event hơn `Map<Key,Long>.merge`? Đoạn code có thể đưa vào `parallelStream()` và sửa shared map trực tiếp không?

**Bài 15 — Code demo.** Chạy `CollectionsSizingDemo`. Giải thích `unique=6`, `duplicateAttempts=2`, tổng 5.100 cent và các nhóm BOOK/LAPTOP/PHONE.

**Bài 16 — Conflict.** Đổi một record replay trong demo thành cùng ID nhưng amount khác. Kỳ vọng exception nào? Vì sao không được skip tùy tiện?

**Bài 17 — Sai estimate.** Đặt `estimatedDistinctIds=1` và `estimatedGroups=1` trong demo. Kết quả nghiệp vụ có được phép thay đổi không? Thứ gì có thể đổi về hiệu năng?

**Bài 18 — Dedup trong streaming.** Nếu process restart, map `acceptedById` biến mất. Thiết kế nguồn replay/checkpoint hoặc ledger để không cộng E1 lần nữa.

**Bài 19 — Batch vs streaming.** Batch biết có 50.000 record; streaming không có điểm kết thúc. So cách sizing `ArrayList` và buffer/backpressure giữa hai mode.

**Bài 20 — Byte budget.** Một `ArrayBlockingQueue` có capacity 1.000, mỗi record có thể 1 KiB đến 1 MiB. Vì sao không đủ để giới hạn RAM? Đề xuất byte budget bao phủ cả item đã dequeue nhưng chưa commit.

**Bài 21 — Top-k.** Cần lấy 100 đơn hàng lớn nhất từ 10 triệu đơn. So sort toàn bộ với `PriorityQueue` giới hạn 100; chú ý tie-break và tính đúng.

**Bài 22 — Phân tán.** Mỗi worker pre-size Map 32 MiB. Khi scale từ 8 lên 32 worker, tổng budget thay đổi ra sao? Vì sao số key/worker mới có thể nhỏ hơn?

**Bài 23 — JFR.** Thiết kế phép đo trước/sau khi chuyển `Map<Key,Long>` sang accumulator mutable; dùng allocation/record, peak heap, GC pauses và p99 latency. Làm sao tránh kết luận từ input 6 record?

**Bài 24 — JMH.** Nêu lý do cần warmup, fork và đầu vào cùng semantics. Vì sao benchmark chỉ so `groupByKey` giữ toàn bộ event với `SUM` per-key có thể không công bằng?

**Bài 25 — Window state.** Một keyed stream giữ 10.000 key và 12 cửa sổ mở. Giải thích khả năng state tăng theo `K × W`. Khi watermark chậm, vì sao không được dọn sớm để giải phóng RAM?

**Bài 26 — Data correctness.** Dùng `Math.addExact` để phát hiện overflow khi cộng số cent và count. Thiết kế phép đối soát tổng theo currency, category và source snapshot sau khi tối ưu allocation.

### Gợi ý bài 10 và bài 22

**Bài 10:**

```text
N = 100.000
f = 0,75
ceil(N / f) = ceil(133.333,333...) = 133.334
```

Đây là số **gợi ý truyền vào constructor**, không phải cam kết số bucket thực. Trên implementation Java 17 thông dụng, bảng thường được làm tròn lên power-of-two.

**Bài 22:**

```text
8 worker × 32 MiB  = 256 MiB
32 worker × 32 MiB = 1.024 MiB = 1 GiB
```

Nếu workload phân bố đều, mỗi worker sau scale có thể giữ ít event và key hơn. Việc không điều chỉnh preallocation khiến tổng heap dành cho bảng trống tăng mạnh dù dữ liệu tổng không đổi.

## 22. Ghi nhớ

**Boxing, cấp phát và kích thước ban đầu là ba nguồn chi phí có thể đo và kiểm soát, nhưng không được đánh đổi tính đúng để tối ưu.** Dùng primitive ở đường tính toán số nóng, tránh materialize `List<Long>` không cần thiết, cân nhắc accumulator mutable có owner rõ khi một key nhận nhiều cập nhật, và xuất immutable snapshot ở ranh giới công bố. `ArrayList`/`HashMap` được pre-size hợp lý giúp giảm khả năng mở rộng tốn kém; cấp quá nhiều lại tiêu tốn heap và tăng áp lực GC.

Trong **DATA_PROCESSING**, cần định cỡ theo **record, distinct keys, byte và thời gian sống**, không chỉ theo tên collection. Với batch, có thể pre-size từng chunk; với streaming phải giới hạn state/queue theo watermark, TTL và backpressure đúng hợp đồng; với phân tán phải tính ngân sách **mỗi worker và toàn cụm**. Hãy đo JFR, GC và workload thật, đối chiếu `SUM/COUNT` theo event ID, currency, group/window và kiểm tra retry/correction. Tối ưu thành công là pipeline **cấp phát ít hợp lý hơn, giữ đủ state cần thiết, không OOM và vẫn công bố kết quả chính xác, có thể khôi phục và kiểm chứng**.
