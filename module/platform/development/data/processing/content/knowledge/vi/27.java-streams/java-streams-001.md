# Nguồn, phép toán trung gian và phép kết thúc

> **Chương:** Java Stream  
> **Module:** DATA_PROCESSING  
> **Ngôn ngữ:** Java 17  
> **Trọng tâm:** Nắm vững cấu trúc một pipeline Stream từ nguồn dữ liệu, qua các phép toán trung gian, tới phép kết thúc; hiểu khi nào dữ liệu thật sự được duyệt, kết quả nào được tạo ra và các điều kiện để xử lý dữ liệu chính xác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện ba thành phần bắt buộc về mặt khái niệm của một pipeline Java Stream: **source**, **intermediate operations** và **terminal operation**.
2. Tạo Stream từ `Collection`, `Arrays`, `Stream.of`, `Stream.empty`, `Stream.ofNullable`, `IntStream.range`, `Stream.iterate`, `Stream.generate` và nguồn I/O; xác định khi nào nguồn cần **đóng tài nguyên**.
3. Phân biệt **lazy** và **eager**, biết rằng gọi `filter`/`map` thường chỉ xây dựng pipeline còn terminal operation mới kích hoạt quá trình duyệt khi cần.
4. Sử dụng đúng `filter`, `map`, `mapToLong`, `flatMap`, `distinct`, `sorted`, `skip`, `limit`, `takeWhile`, `dropWhile` và nhận diện những phép toán cần lưu trạng thái hoặc phụ thuộc encounter order.
5. Chọn phép kết thúc phù hợp: `toList`, `collect`, `reduce`, `count`, `min`, `max`, `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch`, `forEach`.
6. Dùng Java Collections và Stream API để tính báo cáo theo nhóm; đối soát **số bản ghi nhận, accepted, rejected, invalid, tổng tiền, phân vùng và nhãn phân loại**.
7. Tránh các lỗi thường gặp: **tái sử dụng Stream sau terminal**, sửa nguồn trong khi duyệt, side effect trong lambda, phụ thuộc `peek`, `findAny` hoặc thứ tự ngầm định.
8. Giải thích vì sao **Java Stream API không đồng nghĩa streaming engine**; lựa chọn cách áp dụng trong batch, trong từng micro-batch và trong pipeline có state/checkpoint/backpressure.

## 1. Stream giúp mô tả xử lý dữ liệu như thế nào?

Giả sử một ứng dụng nhận danh sách giao dịch và cần:

- Loại bản ghi không hợp lệ.
- Chỉ giữ giao dịch được chấp nhận.
- Chuẩn hóa dữ liệu sang mô hình báo cáo.
- Gom theo vùng và cộng tổng bằng `long`.
- Lấy ba giao dịch có giá trị lớn nhất.

Với vòng `for`, bạn có thể viết những bước này bằng nhiều danh sách trung gian và biến đếm. Java Stream cung cấp cách diễn đạt **một luồng các phép biến đổi** trên các phần tử:

~~~java
record Order(String sku, long amountVnd, String status) {}
List<Order> orders = List.of(
    new Order("PEN", 120L, "ACCEPT"),
    new Order("BOOK", -5L, "REJECT"));

List<Order> accepted = orders.stream()
    .filter(order -> order.amountVnd() > 0L)
    .filter(order -> "ACCEPT".equals(order.status()))
    .toList();
~~~

Trong đoạn trên:

| Thành phần | Vai trò |
| --- | --- |
| `orders.stream()` | **Nguồn**: tạo Stream duyệt phần tử của `orders` |
| `.filter(...)` thứ nhất | **Trung gian**: chọn những đơn có số tiền dương |
| `.filter(...)` thứ hai | **Trung gian**: chỉ lấy đơn đã chấp nhận |
| `.toList()` | **Kết thúc**: thu các phần tử được chọn thành danh sách |

Chính `.toList()` yêu cầu các phần tử cần thiết được tạo và đi qua các phép toán đã ghép. Nếu bỏ `.toList()` và không có terminal khác, hai lần `filter` **chưa biến đổi danh sách nguồn**.

**Điểm quan trọng:** `java.util.stream.Stream` không phải một container chứa sẵn toàn bộ phần tử. Nó là một **mô tả cách duyệt và xử lý các phần tử** từ một nguồn theo pipeline, với các ràng buộc về thời điểm thực thi và tính dùng một lần.

### 1.1. Vị trí của Stream API trong DATA_PROCESSING

Trong module **DATA_PROCESSING**, Java Collections và Stream API hỗ trợ:

~~~mermaid
flowchart LR
    S["Nguồn: List / Set / file / range"] --> F["Trung gian: filter"]
    F --> M["Trung gian: map / flatMap"]
    M --> G["Trung gian: distinct / sorted / limit"]
    G --> T["Kết thúc: collect / reduce / count"]
    T --> O["Kết quả: báo cáo / metric / state"]
~~~

Stream API thuận tiện để viết **các bước biến đổi, lọc, join đơn giản, gom nhóm và tổng hợp**. Tuy nhiên, một hệ thống vận hành thực vẫn cần xác định **batch boundaries, event time, dedup, checkpoint, lỗi, tài nguyên, source/sink commit**, không thể thay toàn bộ những hợp đồng đó bằng một chuỗi `.stream().filter(...).collect(...)`.

## 2. Cấu trúc tổng quát: nguồn → trung gian → kết thúc

Một pipeline thường có dạng:

~~~java
Result result = source.stream()
    .filter(predicate)
    .map(transformer)
    .collect(collector);
~~~

Các thuật ngữ:

- **Source (nguồn):** nơi các phần tử được lấy để duyệt; ví dụ `List`, `Set`, mảng, dãy số nguyên, file text.
- **Intermediate operation (trung gian):** trả về một Stream mới đại diện cho phép xử lý tiếp theo, như `filter`, `map`, `sorted`.
- **Terminal operation (kết thúc):** yêu cầu kết quả hoặc tác động từ pipeline, như `toList`, `count`, `collect`, `forEach`; thường kích hoạt quá trình duyệt.

Một Stream pipeline có **một nguồn, không hoặc nhiều phép trung gian, và một phép kết thúc**. Nguồn không nhất thiết là danh sách đã có sẵn; nó có thể tạo phần tử theo nhu cầu.

### 2.1. Đặt đúng loại thao tác

| Lời gọi | Nhóm | Giá trị trả về | Ý nghĩa |
| --- | --- | --- | --- |
| `orders.stream()` | Nguồn | `Stream<Order>` | Bắt đầu pipeline |
| `Stream.of("a","b")` | Nguồn | `Stream<String>` | Stream từ các phần tử cho trước |
| `.filter(p)` | Trung gian | `Stream<T>` | Giữ phần tử thỏa điều kiện |
| `.map(f)` | Trung gian | `Stream<R>` | Biến đổi mỗi phần tử |
| `.flatMap(f)` | Trung gian | `Stream<R>` | Một phần tử tạo 0..n phần tử |
| `.distinct()` | Trung gian | `Stream<T>` | Loại phần tử trùng theo `equals` |
| `.sorted(...)` | Trung gian | `Stream<T>` | Sắp theo comparator |
| `.limit(n)` | Trung gian | `Stream<T>` | Giữ tối đa n phần tử đầu |
| `.mapToLong(f)` | Trung gian | `LongStream` | Ánh xạ sang số nguyên primitive |
| `.toList()` | Kết thúc | `List<T>` | Thu tập kết quả thành danh sách |
| `.count()` | Kết thúc | `long` | Đếm phần tử |
| `.reduce(...)` | Kết thúc | Giá trị tổng hợp | Fold dữ liệu theo phép kết hợp |
| `.collect(...)` | Kết thúc | Tùy collector | Gom nhóm, tạo map/set/list, thống kê |
| `.findFirst()` | Kết thúc | `Optional<T>` | Lấy phần tử đầu theo encounter order nếu có |
| `.anyMatch(p)` | Kết thúc | `boolean` | Có phần tử thỏa điều kiện không |
| `.forEach(action)` | Kết thúc | `void` | Thực thi hành động cho các phần tử |

### 2.2. Có thể không có phép toán trung gian

~~~java
long count = List.of("A", "B", "C")
    .stream()
    .count(); // 3
~~~

Ở đây source đi thẳng tới terminal. Điều này hợp lệ. Nhưng `Stream` không được dùng lại **sau khi đã có terminal**:

~~~java
Stream<String> source = List.of("A", "B").stream();
long count = source.count(); // 2
// source.toList(); // Sai: Stream đã được sử dụng.
~~~

Nếu cần hai phép tính, hãy tạo **hai Stream mới từ `List`**, hoặc gom hai thống kê trong một collector phù hợp. Không nên nghĩ Stream giống `List` có thể duyệt lặp vô hạn lần.

### 2.3. Trung gian là mô tả, không phải bản copy dữ liệu

~~~java
Stream<String> filtered = List.of("A", "BB", "CCC")
    .stream()
    .filter(s -> s.length() > 1);
~~~

Dòng trên tạo pipeline chưa có terminal. `filtered` không tự chứa một `List` đã lọc. Khi gọi:

~~~java
List<String> result = filtered.toList();
// ["BB", "CCC"]
~~~

pipeline mới được tiêu thụ để thu kết quả cần thiết.

## 3. Các nguồn dữ liệu phổ biến

### 3.1. `Collection.stream()` và `parallelStream()`

~~~java
List<String> names = List.of("An", "Bình", "Chi");
Stream<String> sequential = names.stream();

Set<Integer> ids = Set.of(10, 20, 30);
Stream<Integer> idStream = ids.stream();
~~~

`List` thường có **encounter order** theo thứ tự phần tử; `HashSet` không cam kết encounter order có ý nghĩa như thứ tự chèn. `Set.of(...)` cũng không cung cấp thứ tự lặp cố định có thể dựa vào để tính bản ghi “đầu tiên”.

`parallelStream()` tạo pipeline có chế độ chạy song song; nó **không tự làm phép toán chính xác hơn**, không bảo đảm hiệu năng tốt hơn và không thay đổi yêu cầu về stateless/non-interfering lambdas.

### 3.2. Mảng và `Arrays.stream`

~~~java
String[] regions = {"NORTH", "SOUTH", "EAST"};
List<String> selected = Arrays.stream(regions)
    .filter(s -> s.length() > 4)
    .toList(); // [NORTH, SOUTH]

int[] quantities = {3, 5, 2};
int sum = Arrays.stream(quantities).sum(); // 10
~~~

Chú ý: `Arrays.stream(int[])` tạo `IntStream`, **khác** `Stream<int[]>` chỉ có **một phần tử là cả mảng** khi dùng `Stream.of(intArray)`. Nên kiểm tra kiểu dữ liệu thực tế trước khi áp dụng `map`, `count` hoặc `sum`.

### 3.3. `Stream.of`, `empty` và `ofNullable`

~~~java
List<String> words = Stream.of("decode", "filter", "join")
    .toList();

long emptyCount = Stream.<String>empty().count(); // 0

String optionalTag = null;
long tagCount = Stream.ofNullable(optionalTag).count(); // 0
~~~

`Stream.ofNullable(x)` tạo 0 phần tử nếu `x == null`, hoặc 1 phần tử nếu khác null. Nó hữu ích khi một trường tùy chọn có thể **không có**, nhưng không có nghĩa mọi dữ liệu null trong pipeline tự biến mất.

### 3.4. `IntStream`, `LongStream` và dãy số

~~~java
List<Integer> indexes = IntStream.range(0, 5)
    .boxed()
    .toList(); // [0, 1, 2, 3, 4]

long sum = LongStream.rangeClosed(1, 4)
    .sum(); // 10
~~~

Phân biệt:

- `range(0,5)`: có 0,1,2,3,4, **không gồm 5**.
- `rangeClosed(0,5)`: có 0,1,2,3,4,5.
- `.boxed()`: biến primitive stream thành `Stream<Integer>` hoặc `Stream<Long>` để dùng API object/collector phù hợp.

Primitive streams giúp hạn chế boxing trong đường tổng hợp số. Nhưng `sum()` mặc định trên `IntStream`/`LongStream` không báo overflow theo nghĩa `Math.addExact`; với số tiền hoặc bộ đếm không được phép tràn, cần dùng phép cộng có kiểm tra và chính sách dữ liệu rõ.

### 3.5. Nguồn được sinh theo nhu cầu

~~~java
List<Integer> powersOfTwo = Stream.iterate(
        1, n -> n * 2)
    .limit(5)
    .toList(); // [1, 2, 4, 8, 16]

List<String> markers = Stream.generate(() -> "PENDING")
    .limit(3)
    .toList(); // [PENDING, PENDING, PENDING]
~~~

`Stream.iterate` và `Stream.generate` có thể tạo dòng **không giới hạn**. Nếu dùng một terminal đòi xử lý tất cả phần tử, chẳng hạn `toList()` hoặc `count()`, trên dòng vô hạn mà không có giới hạn/dừng thích hợp, pipeline có thể **không hoàn tất** hoặc cạn bộ nhớ.

`Stream.iterate(seed,hasNext,next)` (Java 9+) cho phép đặt điều kiện dừng ngay ở nguồn. Còn `Stream.generate` phù hợp phát giá trị theo supplier nhưng cần cẩn trọng với random, mutable counters và việc thực thi song song.

### 3.6. Nguồn I/O: `Files.lines`

~~~java
Path path = Path.of("data/orders.csv");
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long nonEmpty = lines
        .filter(line -> !line.isBlank())
        .count();
    System.out.println(nonEmpty);
}
~~~

Đoạn code cần import `java.nio.file.*`, `java.nio.charset.StandardCharsets` và `java.util.stream.Stream`; `Files.lines` có thể ném `IOException`.

**Quan trọng:** Stream từ file sở hữu tài nguyên I/O cần được **đóng bằng try-with-resources**. Gọi terminal không mặc nhiên đóng file stream. Và dữ liệu file có thể lỗi format hoặc bị thay đổi khi đọc; muốn bảo đảm kết quả batch phải có hợp đồng input snapshot/manifest và error policy.

### 3.7. Không biến nguồn thành Stream rồi tưởng đã chốt snapshot

Một `List` mutable có thể thay đổi giữa lúc bạn tạo Stream và lúc terminal duyệt. Stream API không tự chụp một snapshot nhất quán của nguồn.

Trong pipeline cần kết quả lặp lại, có thể:

- Dùng `List.copyOf(input)` sau khi bảo đảm dữ liệu đủ điều kiện và bản thân phần tử không còn bị sửa.
- Dùng các `record` bất biến hoặc DTO không cho thay đổi trạng thái lúc duyệt.
- Với dữ liệu rất lớn, dùng source snapshot/version và chiến lược đọc phù hợp thay vì copy tất cả vào RAM.

**Không sửa `ArrayList` đang được stream duyệt** rồi mong kết quả xác định. Một số collection có thể báo `ConcurrentModificationException`, nhưng việc không báo exception **không có nghĩa kết quả là đúng**.

## 4. Tính lazy: pipeline được kích hoạt khi nào?

Xét:

~~~java
List<String> source = List.of("a", "bb", "ccc");

Stream<Integer> sizes = source.stream()
    .filter(s -> s.length() >= 2)
    .map(String::length);

// Đến đây chưa có terminal: không có List<Integer> đầu ra.
List<Integer> result = sizes.toList(); // [2, 3]
~~~

Hai bước trung gian mô tả công việc, còn `.toList()` yêu cầu dữ liệu được tạo ra.

### 4.1. Một phần tử thường đi xuyên qua nhiều bước

Với pipeline sequential:

~~~text
Nguồn:  ["a", "bb", "ccc"]
        │
filter length >= 2
        ├─ "a"   → bỏ
        ├─ "bb"  → map(length)=2
        └─ "ccc" → map(length)=3
        │
toList → [2,3]
~~~

Đây không nhất thiết là “lọc hết danh sách rồi mới map hết danh sách”. Nhiều pipeline được thực thi theo kiểu mỗi phần tử **đi qua các thao tác** khi terminal yêu cầu, giúp hạn chế cấu trúc trung gian. Nhưng stateful operations như `sorted` có thể cần **đệm phần tử** và làm thay đổi chiến lược duyệt.

### 4.2. Short-circuit: terminal có thể dừng sớm

~~~java
Optional<String> firstLong = Stream.of(
        "a", "bb", "ccc", "dddd")
    .filter(s -> s.length() >= 3)
    .findFirst();

System.out.println(firstLong.orElse("NONE")); // ccc
~~~

Với nguồn **ordered sequential**, sau khi thấy `"ccc"`, `findFirst` không cần duyệt các phần tử sau nữa để đáp ứng kết quả. Tương tự `anyMatch` có thể dừng khi thấy một phần tử thỏa, `allMatch` dừng khi thấy phản ví dụ.

### 4.3. `count()` có thể được tối ưu không chạy `map`/`peek`

Đừng dùng side effect trong intermediate operation để suy luận nó chắc chắn chạy:

~~~java
long count = List.of(1, 2, 3).stream()
    .peek(n -> System.out.println("saw " + n))
    .count(); // 3
~~~

Với một nguồn có kích thước đã biết và các phép toán không làm đổi số phần tử, Java có thể tính `count()` mà **không duyệt từng phần tử**, nên dòng `"saw ..."` **không được bảo đảm xuất hiện**.

`peek` hữu ích để hỗ trợ debug có kiểm soát; không được đặt logic nghiệp vụ bắt buộc hoặc hệ đo số lượng cần chính xác vào `peek`, vì lazy execution, short-circuit và tối ưu của implementation có thể bỏ qua những lời gọi đó.

### 4.4. Có terminal không đồng nghĩa duyệt toàn bộ nguồn

| Terminal | Có thể dừng sớm? | Ghi chú |
| --- | --- | --- |
| `findFirst()` | Có | Khi tìm được phần tử đầu theo encounter order |
| `findAny()` | Có | Có thể chọn phần tử bất kỳ, nhất là parallel |
| `anyMatch()` | Có | Khi có phần tử đúng |
| `allMatch()` | Có | Khi có phần tử sai |
| `noneMatch()` | Có | Khi có phần tử đúng |
| `limit(n).toList()` | Có ở nhiều nguồn/trường hợp | Chỉ cần tối đa n phần tử sau các bước trước đó |
| `count()` | Có thể tối ưu | Không luôn gọi từng lambda |
| `sorted().toList()` | Thường cần nhìn toàn bộ dữ liệu hữu hạn | Stateful global ordering |
| `collect(groupingBy(...))` | Thường duyệt toàn bộ input | Tạo nhóm cần đủ dữ liệu |

Chính vì short-circuit mà các phép toán **có side effect** trong lambda không được coi là đường ghi dữ liệu chắc chắn.

## 5. Intermediate stateless: `filter`, `map` và `mapToLong`

### 5.1. `filter` chọn phần tử, không biến đổi phần tử

~~~java
List<Integer> positive = Stream.of(-3, 0, 5, 8)
    .filter(n -> n > 0)
    .toList(); // [5, 8]
~~~

`filter(Predicate<T>)` nhận một điều kiện trả `boolean`, giữ phần tử thỏa. Một bản ghi không thỏa sẽ **không tới** các intermediate/terminal phía sau, nhưng việc bỏ bản ghi đó khỏi kết quả không tự tương đương **ghi lý do loại vào quarantine**.

### 5.2. `map` biến đổi một phần tử thành một phần tử

~~~java
List<String> uppercase = Stream.of("north", "south")
    .map(String::toUpperCase)
    .toList(); // [NORTH, SOUTH]
~~~

`map(Function<T,R>)` thay đổi kiểu phần tử được duyệt từ `T` sang `R`. Với dữ liệu nghiệp vụ, thường `map` từ **RawEvent** đã validate sang **NormalizedEvent** hoặc từ sự kiện sang khóa nhóm.

~~~java
record Line(String sku, long amountVnd) {}

List<Line> normalized = Stream.of(
        new Line(" PEN ", 100L),
        new Line("BOOK", 200L))
    .map(line -> new Line(
        line.sku().trim(), line.amountVnd()))
    .toList();
~~~

Ví dụ tạo **record mới**, không chỉnh sửa object nguồn. Cách biến đổi thuần hàm giúp pipeline dễ lặp lại, kiểm thử và song song hóa.

### 5.3. Chọn primitive stream cho số liệu

~~~java
long total = Stream.of(10L, 20L, 30L)
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact); // 60
~~~

Các primitive streams (`IntStream`, `LongStream`, `DoubleStream`) hỗ trợ `sum`, `average`, `min`, `max`, `summaryStatistics` và `reduce` mà không cần boxing mỗi phần tử tại các bước số học.

Với số tiền nguyên, bài này dùng `long` và `Math.addExact` để **phát hiện overflow**. Đây là một lựa chọn minh họa cho đơn vị tiền không có phần thập phân. Với nhiều loại tiền và độ chính xác thập phân, dùng `BigDecimal`, scale và rounding policy phù hợp; không dùng `double` chỉ vì `DoubleStream` trông tiện.

### 5.4. Pipeline có thể lồng nhiều intermediate

~~~java
List<Long> amounts = Stream.of(-10L, 0L, 25L, 40L)
    .filter(n -> n > 0L)
    .map(n -> n * 2L)
    .toList(); // [50, 80]
~~~

Khi transform có thể gây overflow (nhân đôi số tiền), sử dụng `Math.multiplyExact(n, 2L)` thay vì `n * 2L` nếu nghiệp vụ không chấp nhận wraparound.

### 5.5. `map` không phải `peek`

Nếu muốn tạo DTO mới, hãy dùng:

~~~java
Stream<String> codes = orders.stream()
    .map(Order::sku);
~~~

Không nên dùng:

~~~java
orders.stream()
    .peek(order -> order.setSku(order.getSku().trim()))
    .toList();
~~~

`peek` không có nhiệm vụ thực hiện biến đổi business state, và các DTO mutable có thể bị chia sẻ giữa các worker. Hãy ưu tiên immutable records hoặc bước normalize rõ ràng.

## 6. `map` so với `flatMap`: một phần tử hay nhiều phần tử?

Giả sử mỗi đơn hàng chứa nhiều dòng:

~~~java
record OrderLines(String orderId, List<String> skus) {}

List<OrderLines> orders = List.of(
    new OrderLines("O1", List.of("PEN", "BOOK")),
    new OrderLines("O2", List.of("BOOK"))
);
~~~

Nếu dùng `map(OrderLines::skus)`:

~~~java
List<List<String>> nested = orders.stream()
    .map(OrderLines::skus)
    .toList();
// [[PEN, BOOK], [BOOK]]
~~~

Mỗi đơn tạo **một danh sách**, nên kết quả vẫn lồng nhau.

Nếu muốn duyệt từng SKU:

~~~java
List<String> allSkus = orders.stream()
    .flatMap(order -> order.skus().stream())
    .toList();
// [PEN, BOOK, BOOK]
~~~

`flatMap` biến mỗi phần tử đầu vào thành **một Stream 0..n phần tử**, rồi trải phẳng các Stream con thành một dòng kết quả.

### 6.1. Khi nào dùng `flatMap` trong DATA_PROCESSING?

- Một order chứa nhiều dòng sản phẩm.
- Một bản ghi JSON chứa mảng con cần tạo nhiều normalized records.
- Một nhóm batch chứa nhiều chunks.
- Một kết quả join có thể sinh nhiều cặp hợp lệ.
- Một bản ghi được chuyển thành **0, 1 hoặc nhiều** loại output theo hợp đồng.

**Lưu ý:** `flatMap` không tự đảm bảo join theo khóa hoặc chống nhân bản dữ liệu. Nếu quan hệ là many-to-many, số output có thể tăng mạnh; cần kiểm tra business cardinality và tài nguyên.

### 6.2. Kết hợp `flatMap`, `distinct`, `sorted`

~~~java
List<String> uniqueSkus = orders.stream()
    .flatMap(order -> order.skus().stream())
    .distinct()
    .sorted()
    .toList(); // [BOOK, PEN]
~~~

Ba bước có ba vai trò khác nhau:

1. `flatMap`: tạo các phần tử SKU riêng.
2. `distinct`: loại SKU trùng.
3. `sorted`: quyết định thứ tự đầu ra.

Không dùng `distinct` cho bản ghi nghiệp vụ chỉ vì “hai record nhìn giống nhau”; phải xác định **business identity**, ví dụ `eventId` hoặc `(source,eventId)`. `distinct` dùng `equals`, không hiểu khóa dedup do nghiệp vụ định nghĩa.

### 6.3. `mapMulti` là lựa chọn khác trong Java 17

`mapMulti` (Java 16+) cũng cho phép một phần tử tạo nhiều phần tử mà không cần tạo Stream con cho từng input:

~~~java
List<String> flattened = orders.stream()
    .<String>mapMulti((order, out) -> {
        for (String sku : order.skus()) {
            out.accept(sku);
        }
    })
    .toList(); // [PEN, BOOK, BOOK]
~~~

`mapMulti` hữu ích khi một phần tử sinh 0..n phần tử nhỏ, nhưng **không cần thay `flatMap` ở mọi nơi**. Đầu tiên hãy chọn cách rõ nghĩa và đúng contract; tối ưu allocation chỉ khi profile cho thấy có ích.

## 7. Stateful intermediate: `distinct`, `sorted`, `limit`, `skip`

Không phải phép toán trung gian nào cũng có cùng chi phí. Một số phép có thể quyết định đầu ra khi nhìn từng phần tử; phép khác cần nhớ các phần tử trước đó hoặc toàn bộ đầu vào.

| Phép toán | Vai trò | Cần lưu trạng thái? | Lưu ý |
| --- | --- | --- | --- |
| `filter` | Chọn theo predicate | Thường không | Predicate không được phụ thuộc counter mutable |
| `map` | Biến đổi T → R | Thường không | Hàm biến đổi nên thuần/không can thiệp nguồn |
| `flatMap` | 1 → 0..n | Theo Stream con | Có thể tăng cardinality |
| `distinct` | Bỏ trùng theo `equals` | Có, theo giá trị đã thấy | Có thể tốn RAM lớn |
| `sorted` | Sắp thứ tự | Thường cần bộ đệm toàn dữ liệu | Dòng vô hạn có thể không hoàn tất |
| `limit(n)` | Chỉ lấy tối đa n đầu | Short-circuit khi có thể | Encounter order ảnh hưởng phần tử được chọn |
| `skip(n)` | Bỏ n phần tử đầu | Theo vị trí | Với parallel ordered có thể tốn kém |
| `takeWhile(p)` | Lấy prefix liên tiếp thỏa điều kiện | Phụ thuộc order/prefix | Không giống `filter` |
| `dropWhile(p)` | Bỏ prefix liên tiếp thỏa điều kiện | Phụ thuộc order/prefix | Không bỏ mọi phần tử thỏa ở giữa |

### 7.1. `distinct()` dùng `equals/hashCode`

~~~java
record Tag(String value) {}

List<Tag> tags = Stream.of(
        new Tag("core"),
        new Tag("mobile"),
        new Tag("core"))
    .distinct()
    .toList();
// [Tag[value=core], Tag[value=mobile]]
~~~

`record` cung cấp value-based `equals`/`hashCode` dựa trên các thành phần. Với kiểu mutable tự viết, nếu `equals/hashCode` không ổn định hoặc tham chiếu tới trường bị sửa trong lúc duyệt, `distinct` có thể hoạt động khó đoán.

Trong stream **ordered**, `distinct` giữ phần tử đại diện xuất hiện đầu tiên theo encounter order. Với **unordered/parallel**, đừng mặc định ai sẽ là đại diện nếu có object khác nhau nhưng `equals` coi là trùng.

### 7.2. `sorted()` với comparator rõ ràng

~~~java
record Scored(String id, long amountVnd) {}

List<String> orderedIds = Stream.of(
        new Scored("B", 50),
        new Scored("C", 100),
        new Scored("A", 100))
    .sorted(
        Comparator.comparingLong(Scored::amountVnd)
            .reversed()
            .thenComparing(Scored::id))
    .map(Scored::id)
    .toList();
// [A, C, B]
~~~

Khi các bản ghi cùng số tiền, `thenComparing(id)` tạo **tie-breaker xác định**, tránh phụ thuộc thứ tự nguồn ngẫu nhiên.

**Lưu ý comparator:** comparator phải nhất quán, có thứ tự hợp lý và không đọc mutable external state thay đổi khi so sánh. Sắp xếp nhiều dữ liệu trong RAM có chi phí **O(n log n)** so sánh và thường cần bộ nhớ đệm; không tự coi `sorted()` là thao tác streaming O(1) bộ nhớ.

### 7.3. `limit` và `skip` theo encounter order

~~~java
List<Integer> page = IntStream.range(0, 10)
    .boxed()
    .skip(3)
    .limit(4)
    .toList(); // [3, 4, 5, 6]
~~~

Đây là **pagination ở trên một dãy có thứ tự**. Nếu nguồn là `HashSet` không ổn định hoặc pipeline đã `unordered()`, việc `skip(3)`/`limit(4)` không đảm bảo chọn cùng một tập kết quả giữa các lần chạy.

Với dữ liệu lớn phải phân trang ổn định, thường cần **sort key độc nhất, cursor/keyset pagination hoặc hợp đồng source snapshot**. `skip` trên một Stream không phải thay thế hoàn toàn cho pagination của database/broker.

### 7.4. `takeWhile` và `dropWhile` không phải `filter`

~~~java
List<Integer> input = List.of(2, 4, 7, 6, 8);

List<Integer> a = input.stream()
    .takeWhile(n -> n % 2 == 0)
    .toList(); // [2, 4]

List<Integer> b = input.stream()
    .filter(n -> n % 2 == 0)
    .toList(); // [2, 4, 6, 8]

List<Integer> c = input.stream()
    .dropWhile(n -> n % 2 == 0)
    .toList(); // [7, 6, 8]
~~~

Với **ordered stream**, `takeWhile` lấy prefix dài nhất thỏa điều kiện; `dropWhile` bỏ prefix đó. Với **unordered stream**, tập phần tử bị lấy/bỏ có thể không tương đương prefix theo một thứ tự bạn tưởng tượng.

## 8. Phép kết thúc: khi nào cần một giá trị, danh sách hay hành động?

Phép kết thúc **tiêu thụ Stream** và tạo kết quả. Chọn terminal theo câu hỏi nghiệp vụ thay vì mặc định mọi pipeline đều `.collect(toList())`.

### 8.1. Nhóm lấy dữ liệu

~~~java
List<String> values = Stream.of("A", "B", "C")
    .toList();

Optional<String> first = Stream.of("A", "B")
    .findFirst();

long length = Stream.of("A", "B").count();
~~~

Kết quả:

- `values = [A,B,C]`;
- `first = Optional[A]`;
- `length = 2`.

`findFirst()` trả `Optional<T>` vì Stream có thể rỗng. Không gọi `.get()` không kiểm tra; hãy dùng `orElse`, `orElseThrow`, `ifPresent`, hoặc xử lý trường hợp thiếu.

### 8.2. Nhóm điều kiện

~~~java
boolean anyOver100 = Stream.of(20, 50, 150)
    .anyMatch(n -> n > 100); // true

boolean allPositive = Stream.of(20, 50, 150)
    .allMatch(n -> n > 0); // true

boolean noneNegative = Stream.of(20, 50, 150)
    .noneMatch(n -> n < 0); // true
~~~

Với Stream **rỗng**:

- `anyMatch(...)` trả `false`;
- `allMatch(...)` trả `true`;
- `noneMatch(...)` trả `true`.

Đây là hệ quả của logic lượng từ; nếu nghiệp vụ yêu cầu “phải có ít nhất một bản ghi, và tất cả đều hợp lệ”, cần **kiểm tra non-empty riêng**, không chỉ dựa vào `allMatch`.

### 8.3. `min` và `max`

~~~java
Optional<Integer> max = Stream.of(7, 3, 9, 5)
    .max(Integer::compareTo); // Optional[9]

long maxAmount = LongStream.of(10L, 40L, 20L)
    .max()
    .orElseThrow(); // 40
~~~

`max()` và `min()` có thể trả rỗng; terminal không đảm bảo rằng input có dữ liệu. Với báo cáo bắt buộc có input, `orElseThrow()` có thể phù hợp; với báo cáo chấp nhận rỗng, phải công bố quy tắc `null`/`0`/`NO_DATA` rõ.

### 8.4. `forEach` là terminal, nhưng có giới hạn

~~~java
Stream.of("A", "B", "C")
    .forEach(System.out::println);
~~~

`forEach` phù hợp khi cần hiệu ứng quan sát hoặc ghi output một cách có kiểm soát, nhưng **không bảo đảm thứ tự** trên parallel stream. Nếu encounter order cần được giữ khi phát ra, có `forEachOrdered`, đổi lại có thể tốn chi phí đồng bộ.

**Không khuyến khích `forEach` mutate `HashMap` được chia sẻ** để tự làm grouping/reduce; các collectors/primitive reductions có ngữ nghĩa rõ và thường an toàn hơn.

### 8.5. `Stream.toList()` và `Collectors.toList()` không giống hệt

Từ Java 16, `Stream.toList()` trả về **danh sách không cho sửa cấu trúc**:

~~~java
List<Integer> list = Stream.of(1, 2, 3).toList();
// list.add(4); // UnsupportedOperationException
~~~

Trong khi đó `Collectors.toList()` **không cam kết** kiểu implementation, tính mutable, serializability hay thread safety của list được tạo:

~~~java
List<Integer> result = Stream.of(1, 2, 3)
    .collect(Collectors.toList());
~~~

Nếu thực sự cần `ArrayList` mutable, hãy yêu cầu rõ:

~~~java
ArrayList<Integer> mutable = Stream.of(1, 2, 3)
    .collect(Collectors.toCollection(ArrayList::new));
mutable.add(4);
~~~

Không suy đặc tính có thể sửa của list từ tên method; chọn collector theo hợp đồng dữ liệu đầu ra.

## 9. `reduce`: fold dữ liệu và điều kiện kết hợp

Một terminal quan trọng của Stream API là `reduce`, dùng tổng hợp nhiều phần tử bằng một phép kết hợp.

### 9.1. Reduce với identity

~~~java
long sum = LongStream.of(10L, 20L, 30L)
    .reduce(0L, Math::addExact); // 60
~~~

Trong ví dụ:

- **Identity `0L`** là phần tử trung tính đối với phép cộng.
- **Accumulator `Math::addExact`** cộng phần tử và kiểm tra overflow.
- Terminal tạo ra **một giá trị**.

Một phép toán đủ điều kiện reduce song song cần có identity phù hợp và phép kết hợp **associative**. Phép cộng số nguyên toán học là associative; `Math.addExact` ném lỗi khi vượt giới hạn `long`, nên việc nhận diện overflow là điều chủ động của hợp đồng.

### 9.2. Ví dụ reduce sai vì phép trừ không associative

~~~java
int sequential = Stream.of(10, 3, 2)
    .reduce(0, (a, b) -> a - b); // -15
~~~

Phép trừ không associative: `(10 - 3) - 2` khác `10 - (3 - 2)`. Do đó `reduce` dùng phép trừ trong parallel stream có thể sinh kết quả khác theo cách chia nhóm; không dùng nó cho một total cần lặp lại ổn định.

### 9.3. Identity sai cũng cho kết quả sai

~~~java
long wrong = LongStream.of(10L, 20L)
    .reduce(1L, Long::sum); // 31, không phải 30
~~~

`1L` không phải identity của phép cộng. Khi giảm song song, identity còn có thể được áp dụng ở **nhiều nhánh**, khiến lỗi lớn hơn. Hãy kiểm bằng:

\[
op(identity,x)=x,\qquad op(x,identity)=x
\]

và tính associative của phép kết hợp.

### 9.4. Tránh biến mutable accumulator trong `reduce`

Sai về mặt thiết kế:

~~~java
List<String> result = words.parallelStream()
    .reduce(
        new ArrayList<String>(),
        (list, word) -> {
            list.add(word);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        });
~~~

`reduce` không dành cho việc đưa **mutable identity chung** vào nhiều nhánh. Dùng `collect` với supplier tạo container riêng và combiner đúng, hoặc dùng `toList` nếu đầu ra chỉ là danh sách.

### 9.5. `BigDecimal` cho giá trị thập phân

Nếu nghiệp vụ dùng số tiền có phần thập phân:

~~~java
BigDecimal total = Stream.of(
        new BigDecimal("10.25"),
        new BigDecimal("20.10"))
    .reduce(BigDecimal.ZERO, BigDecimal::add);
// 30.35
~~~

Khi nhân/chia, phải chọn precision/scale và rounding policy. Không thay toàn bộ phép tính tiền tệ bằng `double` rồi tin rằng mọi tổng số được so bằng `==`.

## 10. `collect`: biến Stream thành cấu trúc tổng hợp

`collect` là terminal rất hữu ích để tạo **`Map`, `List`, `Set`, nhóm và bảng thống kê**.

### 10.1. Tạo set và giữ thứ tự khi cần

~~~java
Set<String> uniqueTags = Stream.of(
        "core", "mobile", "core")
    .collect(Collectors.toSet());
~~~

`Collectors.toSet()` không cam kết set concrete type hoặc iteration order. Nếu cần kết quả hiển thị ổn định:

~~~java
Set<String> sortedTags = Stream.of(
        "core", "mobile", "core")
    .collect(Collectors.toCollection(TreeSet::new));
// [core, mobile] khi in theo TreeSet
~~~

### 10.2. `groupingBy`: nhóm theo khóa

~~~java
record Sale(String region, long amount) {}

List<Sale> sales = List.of(
    new Sale("NORTH", 30L),
    new Sale("SOUTH", 20L),
    new Sale("NORTH", 10L)
);

Map<String, Long> byRegion = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::region,
        TreeMap::new,
        Collectors.reducing(
            0L, Sale::amount, Math::addExact)));
// {NORTH=40, SOUTH=20}
~~~

Ở đây:

1. `Sale::region` là **classifier**.
2. `TreeMap::new` là **map factory** tạo kết quả có thứ tự khóa ổn định.
3. `reducing(0L,Sale::amount,Math::addExact)` là **downstream collector** tính tổng theo từng nhóm.

Nếu không cần kiểm tra overflow theo hợp đồng, `Collectors.summingLong(Sale::amount)` đơn giản hơn; nhưng có rủi ro overflow `long` như các phép cộng thường.

### 10.3. `groupingBy` để đếm

~~~java
Map<String, Long> countByRegion = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::region,
        TreeMap::new,
        Collectors.counting()));
// {NORTH=2, SOUTH=1}
~~~

**Đếm** và **tổng số tiền** là hai câu hỏi khác nhau. Không lấy tổng tiền rồi coi đó là số record, và không lấy số record làm throughput nếu một record có thể chứa nhiều giao dịch con.

### 10.4. `partitioningBy`: chia thành hai nhóm boolean

~~~java
Map<Boolean, List<Integer>> byValidity =
    Stream.of(-2, 0, 3, 5)
        .collect(Collectors.partitioningBy(n -> n > 0));

// false -> [-2, 0]
// true  -> [3, 5]
~~~

Khi business classification có nhiều hơn hai trạng thái (`ACCEPTED`, `REJECTED`, `INVALID`, `DUPLICATE`), `partitioningBy` một predicate chưa đủ; cần **classification enum**, `groupingBy`, hoặc pipeline riêng với đối soát tổng số nhánh.

### 10.5. `toMap`: xử lý khóa trùng có chủ đích

~~~java
record Item(String sku, long amount) {}

Map<String, Long> amounts = Stream.of(
        new Item("PEN", 20L),
        new Item("BOOK", 30L),
        new Item("PEN", 10L))
    .collect(Collectors.toMap(
        Item::sku,
        Item::amount,
        Math::addExact,
        TreeMap::new));
// {BOOK=30, PEN=30}
~~~

Nếu gọi bản `toMap(keyMapper,valueMapper)` **không có merge function** mà gặp khóa trùng, Java sẽ ném `IllegalStateException`. Đó có thể là điều **tốt** khi các khóa bắt buộc duy nhất; không nên mặc định gộp/ghi đè vì muốn code chạy tiếp.

Khi merge phù hợp, phép merge cần diễn tả đúng nghiệp vụ: cộng số tiền, chọn bản mới nhất theo version, hoặc fail closed khi conflict. Không dùng `(oldValue,newValue) -> newValue` nếu chưa có cơ sở “last write wins”.

### 10.6. `joining` và thống kê

~~~java
String labels = Stream.of("normalize", "filter", "join")
    .collect(Collectors.joining(" > "));
// normalize > filter > join

LongSummaryStatistics stats = LongStream.of(
        10L, 20L, 30L)
    .summaryStatistics();
// count=3, sum=60, min=10, average=20.0, max=30
~~~

`LongSummaryStatistics` tiện cho quan sát batch, nhưng `sum` cũng cần được đánh giá theo giới hạn kiểu `long`. Với dữ liệu nhiều nhóm hoặc nhu cầu phân vị p95/p99, `summaryStatistics` **không tạo histogram/quantile**; cần một cấu trúc/thư viện phù hợp khác.

### 10.7. `collect` không có nghĩa output luôn nhỏ

Nếu một Stream chứa 100 triệu event và bạn gọi `.toList()`, chương trình có thể phải giữ **100 triệu tham chiếu** cùng các object tương ứng trong RAM.

Tương tự:

- `groupingBy(eventId)` có thể tạo một nhóm cho mỗi event — cardinality cực cao.
- `distinct` có thể cần tập đã thấy rất lớn.
- `sorted` thường phải buffer nhiều phần tử.

Trong dữ liệu lớn cần phân hoạch, bounded batch, external sort, state store hoặc cơ chế streaming/distributed theo yêu cầu. **Stream API không tự spill-to-disk hoặc backpressure cho một source vô hạn chỉ vì được viết theo dạng pipeline.**

## 11. Bài toán đầy đủ: sự kiện đơn hàng và hợp đồng đầu ra

Để hiểu thật rõ nguồn, phép trung gian và phép kết thúc, ta sẽ viết một ví dụ tự chạy bằng **Java 17**. Đầu vào gồm tám raw events:

| ID | Region | Amount VND | Status | Tags | Nhánh |
| --- | --- | ---: | --- | --- | --- |
| E01 | NORTH | 120 | ACCEPT | core, retail | ACCEPTED |
| E02 | SOUTH | 80 | ACCEPT | mobile | ACCEPTED |
| E03 | NORTH | 100 | REJECT | review | REJECTED |
| E04 | SOUTH | 50 | ACCEPT | core, mobile | ACCEPTED |
| E05 | NORTH | 30 | ACCEPT | core | ACCEPTED |
| E06 | EAST | 0 | ACCEPT | test | INVALID (amount không dương) |
| E07 | EAST | 200 | ACCEPT | mobile | ACCEPTED |
| E08 | SOUTH | 20 | ACCEPT | retail, core | ACCEPTED |

### 11.1. Quy tắc xử lý

1. Event hợp lệ khi ID và region không rỗng, `status` thuộc `ACCEPT/REJECT`, `amountVnd > 0` và `tags` là danh sách hợp lệ.
2. Event hợp lệ với `status=ACCEPT` đóng góp vào tổng báo cáo; event hợp lệ với `status=REJECT` đi nhánh bị từ chối.
3. Event không thỏa điều kiện hợp lệ vào nhánh `INVALID`. Trong production phải có error/quarantine policy; ví dụ chỉ đếm để minh họa.
4. Source đã được chốt thành **một `List` bất biến**, mỗi ID khác nhau trong bộ dữ liệu này; không giả lập dedup/replay trong ví dụ cốt lõi.
5. Số tiền dùng **VND nguyên trong `long`**; phép tổng dùng `Math.addExact`.
6. Top 3 chọn theo **amount giảm dần, ID tăng dần** để kết quả xác định khi tie.
7. Kết quả báo cáo phải đối soát đầy đủ **input counts, tổng theo region, tổng toàn bộ và tập tags**.

### 11.2. Đáp án tính tay

\[
8_{\mathrm{received}} =
6_{\mathrm{accepted}}+
1_{\mathrm{rejected}}+
1_{\mathrm{invalid}}
\]

\[
NORTH=120+30=150
\]

\[
SOUTH=80+50+20=150
\]

\[
EAST=200
\]

\[
GrandTotal=150+150+200=500\;\mathrm{VND}
\]

Top 3: **E07:200**, **E01:120**, **E02:80**. Các tags trong nhánh ACCEPTED sau `flatMap → distinct → sorted`: **`[core, mobile, retail]`**.

Đây là **oracle của ví dụ**: các bước Java Stream phải tạo cùng kết quả. Nếu thay số worker, thêm `.parallel()` hoặc thay collector mà kết quả nghiệp vụ khác, đó là dấu hiệu cần điều tra trước khi tối ưu hiệu năng.

## 12. Java 17: một chương trình đầy đủ từ nguồn đến terminal

Lưu đoạn sau thành **`StreamPipelineDemo.java`**. Chương trình chỉ dùng thư viện chuẩn Java 17, `Collections` và `Stream API`.

### 12.1. Mã nguồn

~~~java
import java.util.*;
import java.util.stream.*;

public class StreamPipelineDemo {
    enum Outcome {
        ACCEPTED, REJECTED, INVALID
    }

    record RawEvent(
        String id,
        String region,
        long amountVnd,
        String status,
        List<String> tags
    ) {
        RawEvent {
            // Phong ve mutable List duoc truyen vao record.
            tags = List.copyOf(tags);
        }
    }

    static boolean valid(RawEvent e) {
        if (e == null) return false;
        if (e.id() == null || e.id().isBlank()) {
            return false;
        }
        if (e.region() == null
                || e.region().isBlank()) {
            return false;
        }
        if (e.amountVnd() <= 0L) {
            return false;
        }
        return "ACCEPT".equals(e.status())
            || "REJECT".equals(e.status());
    }

    static Outcome classify(RawEvent e) {
        if (!valid(e)) return Outcome.INVALID;
        return "ACCEPT".equals(e.status())
            ? Outcome.ACCEPTED
            : Outcome.REJECTED;
    }

    static void require(
        boolean condition, String message
    ) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    public static void main(String[] args) {
        // SOURCE: collection bat bien co encounter order.
        List<RawEvent> input = List.of(
            new RawEvent(
                "E01", "NORTH", 120L, "ACCEPT",
                List.of("core", "retail")),
            new RawEvent(
                "E02", "SOUTH", 80L, "ACCEPT",
                List.of("mobile")),
            new RawEvent(
                "E03", "NORTH", 100L, "REJECT",
                List.of("review")),
            new RawEvent(
                "E04", "SOUTH", 50L, "ACCEPT",
                List.of("core", "mobile")),
            new RawEvent(
                "E05", "NORTH", 30L, "ACCEPT",
                List.of("core")),
            new RawEvent(
                "E06", "EAST", 0L, "ACCEPT",
                List.of("test")),
            new RawEvent(
                "E07", "EAST", 200L, "ACCEPT",
                List.of("mobile")),
            new RawEvent(
                "E08", "SOUTH", 20L, "ACCEPT",
                List.of("retail", "core"))
        );

        // SOURCE -> INTERMEDIATE map(classify)
        // -> TERMINAL collect(groupingBy + counting).
        Map<Outcome, Long> outcomeCounts = input.stream()
            .collect(Collectors.groupingBy(
                StreamPipelineDemo::classify,
                () -> new EnumMap<>(Outcome.class),
                Collectors.counting()));

        // Tao pipeline MOI cho terminal khac:
        // khong tai su dung Stream da duoc consume.
        List<RawEvent> accepted = input.stream()
            .filter(StreamPipelineDemo::valid)
            .filter(e -> "ACCEPT".equals(e.status()))
            .toList();

        // TERMINAL reduce voi kiem tra overflow.
        long grandTotal = accepted.stream()
            .mapToLong(RawEvent::amountVnd)
            .reduce(0L, Math::addExact);

        // TERMINAL groupingBy + downstream reducing.
        Map<String, Long> amountByRegion =
            accepted.stream()
                .collect(Collectors.groupingBy(
                    RawEvent::region,
                    TreeMap::new,
                    Collectors.reducing(
                        0L, RawEvent::amountVnd,
                        Math::addExact)));

        // Dem so accepted records trong moi region.
        Map<String, Long> countByRegion =
            accepted.stream()
                .collect(Collectors.groupingBy(
                    RawEvent::region,
                    TreeMap::new,
                    Collectors.counting()));

        // flatMap: mot event co nhieu tags;
        // distinct va sorted can chuan hoa tap tag.
        List<String> uniqueTags = accepted.stream()
            .flatMap(e -> e.tags().stream())
            .distinct()
            .sorted()
            .toList();

        // Xep hạng theo amount DESC, tie break ID ASC.
        List<String> top3 = accepted.stream()
            .sorted(
                Comparator.comparingLong(
                        RawEvent::amountVnd)
                    .reversed()
                    .thenComparing(RawEvent::id))
            .limit(3)
            .map(e -> e.id() + ":" + e.amountVnd())
            .toList();

        // findFirst va anyMatch: terminal co the
        // short-circuit tren nguon ordered.
        String firstAcceptedId = input.stream()
            .filter(StreamPipelineDemo::valid)
            .filter(e -> "ACCEPT".equals(e.status()))
            .map(RawEvent::id)
            .findFirst()
            .orElse("NONE");

        boolean hasLargeAccepted = accepted.stream()
            .anyMatch(e -> e.amountVnd() >= 150L);

        long received = input.size();
        long acceptedCount = outcomeCounts.getOrDefault(
            Outcome.ACCEPTED, 0L);
        long rejectedCount = outcomeCounts.getOrDefault(
            Outcome.REJECTED, 0L);
        long invalidCount = outcomeCounts.getOrDefault(
            Outcome.INVALID, 0L);

        long classified = outcomeCounts.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);
        long sumByRegions = amountByRegion.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);

        // DOI SOAT: khong chi test mot grandTotal.
        require(received == 8L
            && classified == received
            && acceptedCount == 6L
            && rejectedCount == 1L
            && invalidCount == 1L
            && acceptedCount == accepted.size(),
            "CLASSIFICATION_RECONCILIATION_FAILED");

        require(amountByRegion.equals(
            Map.of("NORTH", 150L, "SOUTH", 150L,
                   "EAST", 200L))
            && countByRegion.equals(
                Map.of("NORTH", 2L, "SOUTH", 3L,
                       "EAST", 1L))
            && sumByRegions == grandTotal
            && grandTotal == 500L,
            "AMOUNT_RECONCILIATION_FAILED");

        require(top3.equals(
            List.of("E07:200", "E01:120", "E02:80"))
            && uniqueTags.equals(
                List.of("core", "mobile", "retail"))
            && "E01".equals(firstAcceptedId)
            && hasLargeAccepted,
            "SELECTION_RECONCILIATION_FAILED");

        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d"
                + " rejected=%d invalid=%d%n",
            received, acceptedCount,
            rejectedCount, invalidCount);
        System.out.println(
            "amountByRegion=" + amountByRegion);
        System.out.println(
            "countByRegion=" + countByRegion);
        System.out.println("grandTotal=" + grandTotal);
        System.out.println("uniqueTags=" + uniqueTags);
        System.out.println("top3=" + top3);
        System.out.println(
            "firstAcceptedId=" + firstAcceptedId);
        System.out.println(
            "hasLargeAccepted=" + hasLargeAccepted);
        System.out.println("reconciliation=PASS");
    }
}
~~~

### 12.2. Biên dịch và chạy

~~~bash
javac StreamPipelineDemo.java
java StreamPipelineDemo
~~~

Đầu ra kỳ vọng:

~~~text
received=8 accepted=6 rejected=1 invalid=1
amountByRegion={EAST=200, NORTH=150, SOUTH=150}
countByRegion={EAST=1, NORTH=2, SOUTH=3}
grandTotal=500
uniqueTags=[core, mobile, retail]
top3=[E07:200, E01:120, E02:80]
firstAcceptedId=E01
hasLargeAccepted=true
reconciliation=PASS
~~~

### 12.3. Vì sao ví dụ tạo nhiều Stream mới?

`input` và `accepted` là **List**: gọi `.stream()` nhiều lần hợp lệ nếu nguồn ổn định. Ngược lại, **một object `Stream` không dùng lại**:

~~~java
// Đúng: hai pipeline mới từ một List.
long positives = input.stream()
    .filter(StreamPipelineDemo::valid)
    .count();

long totalRows = input.stream().count();
~~~

Ví dụ `input` trong đoạn này là danh sách của chương trình phía trên. Phép `.filter(...).count()` cần đúng điều kiện hợp lệ; tổng `totalRows` cần đếm mọi lần nhận, kể cả invalid.

Ở đây `positives=7` (mọi bản ghi hợp lệ gồm 6 ACCEPT và 1 REJECT), còn `totalRows=8`. Nhầm hai quần thể sẽ khiến tỷ lệ chất lượng hoặc throughput báo sai.

### 12.4. Vì sao có `Math.addExact`?

Các phép cộng mặc định của `long` có thể tràn nếu tổng vượt giới hạn kiểu số. Với bài báo cáo tiền, **phát hiện và dừng khi overflow** an toàn hơn âm thầm trả một số âm hoặc sai.

~~~java
long dangerous = Long.MAX_VALUE;
// long wrong = dangerous + 1L; // Wraparound.
// long safe = Math.addExact(dangerous, 1L);
// Math.addExact sẽ ném ArithmeticException.
~~~

`Math.addExact` không bảo đảm mọi nghiệp vụ tiền tệ đã được giải quyết: nguồn, đơn vị VND, refund/negative amount, tỷ giá, rounding và rule version vẫn cần hợp đồng. Trong demo, giá trị không dương bị xếp INVALID để bài học tập trung vào cấu trúc Stream; sản phẩm thật có thể có refund hợp lệ và cần **một nhánh nghiệp vụ riêng**.

### 12.5. Vì sao `EnumMap` và `TreeMap`?

`EnumMap<Outcome, Long>` thích hợp khi khóa là tập enum hữu hạn. `TreeMap<String,Long>` giúp in `amountByRegion` theo thứ tự tên vùng, làm expected output **lặp lại ổn định**.

Nếu dùng `HashMap`, không dựa vào thứ tự hiển thị `toString()` hoặc `entrySet()`; kiểm nội dung map bằng `equals` và chỉ sort khi thứ tự thật sự là yêu cầu.

## 13. Lần theo từng phần tử của pipeline mẫu

Xét đường tạo `accepted`:

~~~mermaid
flowchart LR
    A["List 8 raw events"] --> B["stream()"]
    B --> C["filter(valid): 7"]
    C --> D["filter(ACCEPT): 6"]
    D --> E["toList(): 6 accepted events"]
~~~

### 13.1. Bảng từng bước

| Event | Sau `filter(valid)` | Sau `filter(ACCEPT)` | Có trong `accepted.toList()`? |
| --- | --- | --- | --- |
| E01 | Có | Có | Có |
| E02 | Có | Có | Có |
| E03 | Có | **Không**, status REJECT | Không |
| E04 | Có | Có | Có |
| E05 | Có | Có | Có |
| E06 | **Không**, amount=0 | Không tới bước tiếp | Không |
| E07 | Có | Có | Có |
| E08 | Có | Có | Có |

Điểm cần phân biệt: **mỗi event không còn trong `accepted` không nhất thiết có cùng lý do**. E03 bị từ chối có chủ đích, E06 invalid. Vì vậy code báo cáo còn dùng `classify` và `groupingBy(counting())` để bảo toàn việc đếm từng nhánh.

### 13.2. Không dùng một `filter` để thay toàn bộ error policy

~~~java
List<RawEvent> accepted = input.stream()
    .filter(StreamPipelineDemo::valid)
    .filter(e -> "ACCEPT".equals(e.status()))
    .toList();
~~~

Đoạn code trên **không tự tạo quarantine report hoặc audit entry** cho những item bị loại. Nếu pipeline yêu cầu phân loại và lưu lỗi, phải thiết kế nơi lưu và điều kiện hoàn tất, chẳng hạn:

- Tạo `Outcome` trong một bước classify rõ ràng.
- Gửi invalid tới output stream/quarantine thích hợp.
- Tổng hợp `accepted/rejected/invalid/duplicate/pending` theo hợp đồng.
- Đối soát đầy đủ trước checkpoint/sink commit.

**Stream API là công cụ xử lý phần tử, không phải giao thức kết thúc công việc hay bảo đảm giao dữ liệu tới sink.**

### 13.3. `map` và `flatMap` ở đúng vị trí

Trong mã:

~~~java
List<String> tags = accepted.stream()
    .flatMap(event -> event.tags().stream())
    .distinct()
    .sorted()
    .toList();
~~~

Nếu thay `flatMap` bằng `map`, kết quả thành **Stream của List<String>**; `distinct` khi đó so từng danh sách tags, **không loại trùng tag riêng lẻ**. Đó là lỗi thay đổi cấp độ dữ liệu, không phải lỗi cú pháp.

### 13.4. `sorted` rồi `limit` khác `limit` rồi `sorted`

Nếu muốn top 3 lớn nhất:

~~~java
Comparator<RawEvent> byAmountDescendingThenId =
    Comparator.comparingLong(RawEvent::amountVnd)
        .reversed()
        .thenComparing(RawEvent::id);

accepted.stream()
    .sorted(byAmountDescendingThenId)
    .limit(3)
    .toList();
~~~

Ý nghĩa: sắp toàn bộ tập hợp theo rank rồi lấy ba đầu. Ngược lại:

~~~java
accepted.stream()
    .limit(3)
    .sorted(byAmountDescendingThenId)
    .toList();
~~~

Ý nghĩa: lấy **ba event đầu của encounter order** rồi chỉ xếp hạng trong ba event ấy. E07 có 200 VND đến muộn hơn nên có thể bị loại, kết quả không phải top 3 toàn tập.

`byAmountDescendingThenId` ở hai snippet này là comparator đã khai báo ngay phía trên; phần đầu vào `accepted` và kiểu `RawEvent` dùng từ ví dụ ở mục 12.

### 13.5. Trình tự các phép toán ảnh hưởng semantics

`filter` thường nên được đặt trước `map` tốn kém **khi điều đó không thay đổi ý nghĩa của điều kiện**. Nhưng không tùy tiện đổi thứ tự nếu:

- Predicate dựa trên một trường đã được normalize.
- `map` có thể tạo nhiều bản ghi từ một event.
- `limit`/`skip` phụ thuộc encounter order.
- `sorted` cần đánh giá trên tập sau/before filter theo hợp đồng.
- Một phép biến đổi có thể ném exception và error policy yêu cầu phân loại.

**Tối ưu pipeline phải giữ semantics**, không chỉ làm chương trình chạy nhanh hơn trong một mẫu nhỏ.

## 14. Dòng rỗng và giá trị thiếu

Với pipeline rỗng:

~~~java
List<Long> empty = List.of();

long count = empty.stream().count(); // 0
long sum = empty.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact); // 0
Optional<Long> first = empty.stream().findFirst();
// Optional.empty
~~~

Phép `reduce(identity,operator)` trả identity khi rỗng, còn `min/max/findFirst` thường trả Optional rỗng.

### 14.1. Rỗng là dữ liệu hợp lệ hay lỗi nguồn?

Hai trường hợp khác nhau:

- **Input snapshot được xác nhận rỗng:** báo cáo tổng 0 và trạng thái `NO_DATA` có thể hợp lệ.
- **Nguồn kỳ vọng có dữ liệu nhưng đọc nhầm partition/range:** tổng 0 là dấu hiệu **lỗi completeness**, không được tự công bố thành công.

Stream API không biết manifest hoặc tiêu chí đủ nguồn. Người triển khai phải kiểm tra:

\[
ReceivedCount = ExpectedManifestCount
\]

khi hợp đồng nguồn cho phép đối chiếu kiểu này, đồng thời so theo partition, source version, lỗi và nhánh xử lý.

### 14.2. Xử lý null có chủ đích

~~~java
List<String> nonNull = Stream.<String>of(
        "A", null, "B")
    .filter(Objects::nonNull)
    .toList(); // [A, B]
~~~

Không dùng `List.of("A",null)` vì `List.of` không chấp nhận phần tử null; ví dụ trên dùng `Stream.of` để minh họa bước lọc null.

Nếu `null` mang ý nghĩa nghiệp vụ (“không được cung cấp”, “dữ liệu lỗi”, “không áp dụng”), cần phân loại theo hợp đồng thay vì luôn loại bỏ. Và `Collectors.toMap` có những ràng buộc với null key/value cần xác minh khi dùng dữ liệu có thể thiếu.

## 15. Một Stream chỉ được tiêu thụ một lần

Stream không phải một collection mới. Một object Stream biểu diễn một pipeline có vòng đời tiêu thụ:

~~~text
Stream được tạo → ghép intermediate → terminal → đã tiêu thụ
                                            │
                                            └─ Không dùng lại
~~~

### 15.1. Sai: terminal thứ hai trên cùng Stream

~~~java
Stream<Integer> numbers = Stream.of(2, 4, 6);
long count = numbers.count();

// IllegalStateException thường được ném ở đây:
// long sum = numbers.mapToInt(Integer::intValue).sum();
~~~

Không được thiết kế dựa vào việc một Stream có thể dùng lại sau terminal; một số implementation phát hiện sớm, nhưng contract không cho phép reuse.

### 15.2. Đúng: tạo Stream mới từ nguồn có thể duyệt lại

~~~java
List<Integer> numbers = List.of(2, 4, 6);

long count = numbers.stream().count(); // 3
int sum = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum(); // 12
~~~

Ở đây `numbers` là List bất biến, có thể tạo nhiều pipeline. Nếu nguồn là `Files.lines` hoặc một cursor/network stream **chỉ đọc một lần**, không thể tùy ý tạo lại từ chính object nguồn sau khi đã đi qua; cần **reopen nguồn, buffer có giới hạn, hoặc thu nhiều metric trong một lượt duyệt**.

### 15.3. Supplier để xây pipeline mới

Nếu cần cùng biểu thức filter nhiều lần trên một **nguồn tái duyệt được**:

~~~java
List<Integer> input = List.of(-2, 1, 3, 5);
Supplier<Stream<Integer>> positives = () ->
    input.stream().filter(n -> n > 0);

long count = positives.get().count(); // 3
int sum = positives.get()
    .mapToInt(Integer::intValue)
    .sum(); // 9
~~~

Snippet cần import `java.util.*`, `java.util.function.Supplier`, `java.util.stream.Stream`. `Supplier` ở đây tạo **Stream mới** mỗi lần; không được trả về **cùng object Stream đã tiêu thụ**.

Nếu `input` mutable và bị sửa giữa các lần gọi, hai kết quả có thể không còn mô tả cùng một snapshot. Để lập báo cáo theo cùng batch, hãy giữ input version/snapshot ổn định.

### 15.4. `close()` là thao tác khác terminal

`Stream` có `close()` vì một số nguồn như `Files.lines` cần giải phóng tài nguyên. Việc gọi `.count()` hay `.toList()` **không tự đóng** nguồn I/O. Tương tự, gọi `close()` không phải phép kết thúc thực thi toàn bộ xử lý bị trì hoãn; nó đóng pipeline/tài nguyên theo cơ chế của Stream.

## 16. Non-interference và statelessness: hai yêu cầu quan trọng

Java Stream được thiết kế để các hàm được truyền vào pipeline **không can thiệp vào nguồn** và thường **không giữ state thay đổi theo từng phần tử**.

### 16.1. Non-interfering: không sửa nguồn trong lúc duyệt

Ví dụ cần tránh:

~~~java
List<String> input = new ArrayList<>(
    List.of("A", "B", "C"));

// Sai: mutate ngay collection dang duyet.
// input.stream().forEach(input::remove);
~~~

Hành vi có thể ném `ConcurrentModificationException`, tạo kết quả sai hoặc phụ thuộc implementation. Nếu muốn tạo dữ liệu đã lọc, hãy **thu sang List mới**:

~~~java
List<String> withoutB = input.stream()
    .filter(s -> !s.equals("B"))
    .toList();
// [A, C]
~~~

Nếu cần xóa in-place khỏi một collection mutable, có API `removeIf` với hợp đồng riêng; không trộn mục tiêu biến đổi nguồn in-place vào một Stream đang duyệt chính nguồn đó.

### 16.2. Stateless: không dùng biến đếm mutable ngoài lambda

~~~java
int[] counter = {0};

// Không nên dùng counter ngoài để chọn "mỗi phần tử thứ hai".
// List<Integer> broken = input.stream()
//     .filter(x -> counter[0]++ % 2 == 0)
//     .toList();
~~~

Lambda kiểu này phụ thuộc **thứ tự gọi và số lần gọi**, khó dự đoán với parallel stream hoặc tối ưu. Một nguồn ordered có index ổn định nên được diễn đạt bằng nguồn index rõ ràng:

~~~java
List<String> input = List.of("A", "B", "C", "D");
List<String> evenPositions = IntStream.range(
        0, input.size())
    .filter(i -> i % 2 == 0)
    .mapToObj(input::get)
    .toList(); // [A, C]
~~~

Với `ArrayList`/`List.of`, `get(i)` hiệu quả theo chỉ số. Với `LinkedList`, truy cập `get(i)` nhiều lần có thể khiến chương trình thành **O(n²)**; chọn collection/iterator theo workload.

### 16.3. Side effect trong `map` có thể gây lỗi phân tán

Không nên:

~~~java
Map<String, Long> totals = new HashMap<>();

// Sai khi dùng parallelStream; và khó kiểm tra ngay cả sequential.
// events.parallelStream()
//     .map(e -> totals.merge(
//         e.region(), e.amountVnd(), Long::sum))
//     .toList();
~~~

`HashMap` không an toàn khi nhiều thread cập nhật đồng thời; side effects trong lambda còn có thể bị bỏ qua khi terminal short-circuit/optimize. Dùng **collector**, chia accumulator độc lập hoặc keyed state owner có ranh giới đồng bộ.

### 16.4. `peek` không phải cơ chế commit/audit

~~~java
Stream<String> stream = Stream.of("A", "B")
    .peek(System.out::println);
~~~

Chưa có terminal nên không được kỳ vọng một dòng nào đã được in. Hơn nữa, ngay khi có terminal, không nên dùng `peek` để:

- Ghi source offset đã xử lý.
- Gửi email, ghi database, cập nhật inventory.
- Xác nhận message với broker.
- Đếm số event bắt buộc đã xử lý.

Những việc đó cần **explicit processing stage/terminal/sink protocol** với cơ chế quản lý lỗi và commit, không phải một callback debug trong intermediate.

## 17. Encounter order: thứ tự được bảo đảm ở mức nào?

**Encounter order** là thứ tự phần tử được nguồn hoặc pipeline xác định. Nó không đồng nghĩa thứ tự thực thi của từng thread.

### 17.1. Nguồn nào có thứ tự?

| Nguồn | Encounter order |
| --- | --- |
| `List` hoặc `ArrayList` | Thứ tự phần tử |
| `LinkedHashSet` | Thường là thứ tự chèn theo hợp đồng collection |
| `TreeSet` | Thứ tự comparator |
| `HashSet` | Không bảo đảm thứ tự có thể dùng làm contract |
| `IntStream.range(...)` | Có thứ tự số tăng |
| `Stream.generate(...)` | Không có encounter order hữu ích để lập vị trí nghiệp vụ |
| File lines sequential | Thứ tự dòng của nguồn |

Nếu báo cáo cần “top 10 mới nhất”, không được lấy `.limit(10)` trên `HashSet` rồi mặc định đó là top 10. Phải có timestamp/order key đáng tin và so ties.

### 17.2. `findFirst` và `findAny`

~~~java
List<String> data = List.of("A", "B", "C");

String first = data.stream()
    .findFirst()
    .orElseThrow(); // A
~~~

Với Stream ordered, `findFirst` tuân theo encounter order. `findAny` cho phép chọn **bất kỳ** phần tử, hữu ích khi không cần thứ tự, đặc biệt khi parallel:

~~~java
String any = data.parallelStream()
    .findAny()
    .orElseThrow();
// Không cam kết luôn A.
~~~

Không dùng `findAny()` để chọn “bản ghi cuối cùng”, “version cao nhất” hoặc “lệnh đầu tiên của entity” khi nghiệp vụ cần một thứ tự rõ ràng.

### 17.3. `forEach` và `forEachOrdered`

~~~java
List<Integer> input = List.of(1, 2, 3, 4);

input.parallelStream().forEach(System.out::println);
// Thứ tự dòng in có thể thay đổi.

input.parallelStream().forEachOrdered(System.out::println);
// Giữ encounter order khi nguồn ordered.
~~~

`forEachOrdered` **không làm ba API remote trở thành giao dịch**; nó chỉ cung cấp ràng buộc thứ tự của terminal action theo encounter order. Nếu một action thất bại giữa chừng, các action đã chạy không tự rollback.

### 17.4. `unordered()` chỉ được dùng khi semantics cho phép

`unordered()` là intermediate cho phép bỏ yêu cầu encounter order, có thể mở đường cho một số tối ưu. Nó **không** sắp xếp ngẫu nhiên dữ liệu; nó gỡ ràng buộc thứ tự khi phù hợp.

Không áp dụng `unordered()` khi:

- Source cần xử lý event theo sequence.
- `takeWhile`/`dropWhile` phải tương ứng prefix logic.
- `limit` được dùng để lấy những bản ghi đầu tiên có ý nghĩa.
- Output contract yêu cầu bản ghi “mới nhất”/“đầu tiên” theo nguồn.

### 17.5. Sắp xếp theo khóa và tie-breaker

Nếu một báo cáo đòi top N deterministic, comparator nên có tie-breaker ổn định:

~~~java
Comparator<RawEvent> ranking =
    Comparator.comparingLong(RawEvent::amountVnd)
        .reversed()
        .thenComparing(RawEvent::id);

List<RawEvent> top = accepted.stream()
    .sorted(ranking)
    .limit(3)
    .toList();
~~~

`RawEvent` và `accepted` ở đây được khai báo trong ví dụ mục 12. Nếu có hai bản ghi cùng amount và cùng ID nhưng khác payload, comparator không thể tự phát hiện xung đột business ID; cần kiểm tra identity/uniqueness riêng.

## 18. Parallel Stream: không được đánh đổi tính đúng lấy tốc độ

Java hỗ trợ:

~~~java
long total = amounts.parallelStream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);
~~~

Mã trên minh họa phép cộng trên nguồn `amounts` gồm các giá trị không âm đủ nhỏ để không tràn `long`; nó **không** là khuyến nghị bật parallel cho mọi báo cáo.

### 18.1. Khi nào đáng thử parallel?

Song song hóa có thể hữu ích khi:

1. Dữ liệu đủ lớn để bù chi phí chia việc và gộp kết quả.
2. Biến đổi mỗi phần tử tương đối độc lập, **stateless**.
3. Có CPU thực sự sẵn sàng; không ép nhiều luồng cạnh tranh vào một tài nguyên đã đầy.
4. Reduction/collector đúng về **associativity/identity/combiner**.
5. Không có ràng buộc per-key ordering hoặc side effect không idempotent.
6. Benchmark với workload thực, kiểm tra output như sequential oracle.

### 18.2. Vì sao một phép giảm có thể sai khi parallel?

~~~java
int result = Stream.of(10, 3, 2)
    .parallel()
    .reduce(0, (a, b) -> a - b);
~~~

Phép trừ không associative nên cách chia nhóm và kết hợp có thể làm kết quả khác với sequential. Tương tự, `StringBuilder` mutable dùng làm identity hoặc một `ArrayList` dùng chung trong `reduce` có thể gây lỗi dữ liệu.

Đối với toán tử tổng hợp, hãy xác minh:

\[
\operatorname{combine}(
\operatorname{fold}(A),\operatorname{fold}(B))
=\operatorname{fold}(A\cup B)
\]

với `A,B` là các phần dữ liệu được chia phù hợp và phép gộp có ngữ nghĩa đúng. Công thức trên **không tự đúng** với các nghiệp vụ phụ thuộc thứ tự, như `SET`, `DELETE`, first-wins hoặc sequence gaps.

### 18.3. `groupingBy` và `groupingByConcurrent`

`Collectors.groupingBy` có thể dùng được trong parallel stream với cơ chế supplier/accumulator/combiner của collector, không bắt người học tự sửa một `HashMap` chung. `groupingByConcurrent` có thể cung cấp collector concurrent phù hợp khi key grouping và semantics cho phép bỏ ràng buộc thứ tự.

Tuy vậy:

- Không dùng concurrent collector để **bỏ qua per-key ordering** của stateful business updates.
- Không cho mutable accumulator không thread-safe bị chia sẻ giữa các thread nếu collector contract không bảo vệ.
- Map hoặc danh sách output nhận được không mặc nhiên có iteration order ổn định.
- `groupingByConcurrent` không có nghĩa mọi downstream collector và value objects có thể được mutate ngoài collector một cách an toàn.

### 18.4. `parallelStream` không bảo đảm xử lý phân tán

`parallelStream()` dùng khả năng thực thi song song **trong JVM**, thường dựa trên cơ chế fork/join. Nó không cung cấp:

- Chia source offsets an toàn giữa các máy.
- Durable checkpoint/recovery và leader election.
- Watermark, allowed lateness hay event-time windows.
- Backpressure end-to-end qua broker/network/sink.
- Exactly-once side effects ở database hoặc API khác.

Trong ứng dụng DATA_PROCESSING, dùng Stream API bên trong một worker là điều hợp lý; còn phân tán việc đọc, xử lý state và xuất kết quả cần **giao thức hệ thống** bổ sung.

### 18.5. Khi nào có thể bị chậm hơn?

Parallel thường không hiệu quả khi:

- Tập dữ liệu quá nhỏ, overhead lớn hơn công việc.
- Pipeline nhiều bước stateful ordered (`sorted`, ordered `distinct`, `limit`, `skip`).
- Nguồn khó chia đều hoặc có hot key.
- Phép biến đổi chủ yếu I/O blocking và pool/chia việc không được quản lý.
- Sink/database là bottleneck, thêm worker chỉ tạo thêm retry/timeout.
- Memory bandwidth hoặc GC đang là giới hạn.

**Bật `.parallel()` không phải công cụ sửa lỗi queue depth hay throughput mà chưa đo nguyên nhân.**

## 19. Độ phức tạp, bộ nhớ và chi phí thao tác

Một pipeline trông ngắn gọn không có nghĩa chi phí chạy nhỏ:

| Pipeline | Độ phức tạp điển hình | Rủi ro tài nguyên |
| --- | --- | --- |
| `filter → map → count` | O(n) hoặc được tối ưu tùy nguồn/pipeline | Chi phí predicate/map |
| `mapToLong → reduce(sum)` | O(n) | Overflow nếu tổng vượt miền số |
| `flatMap` | Theo tổng số phần tử sinh | Cardinality có thể phình rất lớn |
| `distinct → toList` | O(n) kỳ vọng khi hashing thuận lợi | Set chứa nhiều giá trị đã thấy |
| `sorted → toList` | O(n log n) so sánh | Thường cần buffer phần lớn input |
| `groupingBy(key)` | O(n) kỳ vọng với hash map | Số khóa và lists/accumulators lớn |
| `sorted → limit(k)` | Có thể vẫn cần sort toàn tập | Không bảo đảm O(k) bộ nhớ |
| `limit(k)` trên ordered source | Có thể xử lý ít hơn n | Ordered parallel có overhead |
| `Files.lines → filter → count` | Theo số dòng đọc | File handle phải đóng, I/O errors |

### 19.1. Tối ưu không thay đổi semantics

Hai câu hỏi cần được trả lời riêng:

- **Kết quả đúng không?** Counts, source coverage, ordering, category, aggregate, dedup và total đúng.
- **Tài nguyên có phù hợp không?** Heap, CPU, allocation, GC, I/O, throughput, latency, cardinality và concurrency phù hợp.

Chỉ khi câu thứ nhất đạt mới tối ưu câu thứ hai. Ví dụ đổi `sorted().limit(3)` thành `limit(3).sorted()` có thể nhanh hơn nhưng **không giữ top 3**, nên là lỗi logic.

### 19.2. Không phải lúc nào cần `toList()`

Sai lầm phổ biến:

~~~java
long total = events.stream()
    .filter(StreamPipelineDemo::valid)
    .toList() // Materialize cả tập chỉ để cộng tổng.
    .stream()
    .mapToLong(RawEvent::amountVnd)
    .sum();
~~~

Nếu mục tiêu chỉ là tổng, có thể:

~~~java
long total = events.stream()
    .filter(StreamPipelineDemo::valid)
    .mapToLong(RawEvent::amountVnd)
    .reduce(0L, Math::addExact);
~~~

Đoạn trên giả định `events` là nguồn `List<RawEvent>` và `valid` đáp ứng nghiệp vụ cần tổng **mọi event hợp lệ**, không riêng `ACCEPT`. Nếu nghiệp vụ chỉ cộng ACCEPT, phải thêm filter status tương ứng; **loại bỏ `.toList()` không có nghĩa được đổi tập phần tử cần tính**.

### 19.3. Với tập lớn: chọn ranh giới batch

Khi source quá lớn để giữ toàn bộ trong RAM:

- Đọc dữ liệu theo batch/chunk có kích thước được kiểm soát.
- Dùng primitive stream và collector/aggregation được thiết kế theo số key có thể chịu được.
- Nếu nhiều worker, mỗi phần tính **partial aggregate** và gộp theo phép toán hợp lệ.
- Với sort lớn, cần external sort hoặc engine hỗ trợ spill; `.sorted()` của Stream API không cung cấp external spill tự động.
- Đo queue depth, memory bytes và thời gian xử lý; thiết kế backpressure giữa producer/consumer.
- Khi kết quả cần khôi phục, checkpoint trạng thái cùng vị trí nguồn theo contract.

**Tối ưu bộ nhớ không được làm mất dữ liệu bị loại hoặc làm mất khả năng đối soát**, nhất là khi batch có invalid/dedup/conflict cần lưu và xử lý riêng.

## 20. Ngoại lệ, I/O và quản lý vòng đời tài nguyên

Trong một pipeline thực, lỗi có thể xảy ra ở:

1. **Source:** file không tồn tại, dữ liệu chưa đủ, mạng đứt.
2. **Intermediate:** parse thất bại, `null`, schema sai, overflow, lookup không trả kết quả.
3. **Terminal:** collector lỗi vì duplicate key, sink từ chối, memory limit, I/O commit timeout.

### 20.1. Java Stream không tự phân loại exception nghiệp vụ

~~~java
long total = Stream.of("10", "20", "bad")
    .mapToLong(Long::parseLong)
    .sum();
// NumberFormatException tại phần tử "bad".
~~~

Với dữ liệu không tin cậy, nên có một bước **validate/parse result** rõ ràng, báo số bản ghi lỗi và chính sách quarantine:

~~~java
record ParseResult(String raw, OptionalLong parsed) {}

List<ParseResult> classified = Stream.of(
        "10", "20", "bad")
    .map(raw -> {
        try {
            return new ParseResult(
                raw,
                OptionalLong.of(Long.parseLong(raw)));
        } catch (NumberFormatException ex) {
            return new ParseResult(raw, OptionalLong.empty());
        }
    })
    .toList();

long invalid = classified.stream()
    .filter(r -> r.parsed().isEmpty())
    .count(); // 1

long totalValid = classified.stream()
    .filter(r -> r.parsed().isPresent())
    .mapToLong(r -> r.parsed().getAsLong())
    .reduce(0L, Math::addExact); // 30
~~~

Đây là ví dụ **classify-then-aggregate** một batch nhỏ. Khi dữ liệu lớn, materialize `List<ParseResult>` có thể tốn RAM; có thể dùng một collector chứa counters, tổng, sample lỗi có giới hạn hoặc source chunking. **Không bỏ `invalid` chỉ vì nó làm pipeline `.mapToLong` ném exception.**

### 20.2. Đóng `Files.lines` sau terminal

~~~java
static long nonBlankLines(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(
            file, StandardCharsets.UTF_8)) {
        return lines
            .filter(line -> !line.isBlank())
            .count();
    }
}
~~~

Snippet cần imports `java.nio.file.*`, `java.nio.charset.StandardCharsets`, `java.io.IOException` và `java.util.stream.Stream`.

Ngoại lệ mở file có thể là checked `IOException`, còn lỗi I/O trong quá trình Stream đọc có thể xuất hiện khi terminal thực thi, ví dụ dưới dạng `UncheckedIOException` tùy API/implementation. Đừng mặc định “`Files.lines` đã gọi thành công” nghĩa toàn bộ file đọc thành công.

### 20.3. Catch exception bên trong `map` hay bên ngoài terminal?

Hai lựa chọn có semantics khác nhau:

- **Fail-fast:** một dòng sai khiến batch dừng; hợp lệ với dữ liệu đòi tính toàn vẹn tuyệt đối.
- **Classify/quarantine:** lỗi từng bản ghi được thu thành kết quả có reason; batch có thể tiếp tục nếu policy cho phép.

Ví dụ:

~~~java
List<String> data = List.of("12", "bad", "30");

// Fail-fast: NumberFormatException khi terminal chay.
// long sum = data.stream()
//     .mapToLong(Long::parseLong)
//     .sum();
~~~

Nếu policy là “một bản ghi lỗi → ghi quarantine, vẫn xử lý phần còn lại”, nên coi quarantine **là một output cần có guarantee**, không chỉ in lỗi ra console trong `catch`.

### 20.4. `try-with-resources` không thay sink transaction

Try-with-resources bảo đảm gọi `close()` theo cơ chế Java, không chứng minh:

- Input đã được checkpoint cùng offset.
- Các file xuất báo cáo đã được `fsync`/atomic publish.
- Database đã commit đúng.
- Broker đã xác nhận source position.

File handle đóng xong là một điều kiện quản lý tài nguyên; tính đúng end-to-end vẫn cần source/sink contracts.

## 21. Java Stream so với xử lý streaming liên tục

Tên `Stream` dễ gây hiểu nhầm: **Java Stream API là abstraction xử lý chuỗi phần tử trong JVM**, không phải tự động là engine xử lý sự kiện thời gian thực.

### 21.1. Ba phạm vi sử dụng

| Bối cảnh | Stream API giúp gì? | Vẫn phải tự thiết kế |
| --- | --- | --- |
| Batch hữu hạn | Lọc, map, flatten, nhóm, aggregate dữ liệu trong một batch | Manifest, retry, checkpoint, memory quota, publish kết quả |
| Micro-batch | Xử lý list/chunk thuộc một epoch, thu partials | Epoch offset, idempotent output, recovery |
| Streaming liên tục | Xử lý từng nhóm event được pull vào JVM | Backpressure, state, watermark, lateness, source/sink ACK |
| Phân tán | Code xử lý record/partition cục bộ trên mỗi worker | Partition ownership, network shuffle, checkpoint, fencing, merge |

### 21.2. Một `Stream.generate` vô hạn chưa phải event-stream system

~~~java
// Sinh mot dong gia tri khong gioi han.
Stream<Long> endless = Stream.iterate(
    0L, n -> n + 1L);
~~~

Mặc dù có thể sinh phần tử mãi, `endless` **không có**:

- Event timestamp hoặc watermark.
- Window assignment và allowed lateness.
- Partitioned source offset/checkpoint.
- Dedup hoặc idempotent sink.
- Cơ chế backpressure toàn pipeline.

Không chạy `endless.toList()` vì không có điểm dừng và có thể tiêu tốn bộ nhớ không giới hạn. Để minh họa finite batch, thêm `.limit(n)` hoặc nguồn có điều kiện dừng.

### 21.3. Event time khác thứ tự encounter

Một `List<Event>` có encounter order theo thứ tự append, nhưng `eventTime` có thể không tăng:

~~~text
event E1: receive order 1, eventTime=10:04
event E2: receive order 2, eventTime=10:01
event E3: receive order 3, eventTime=10:03
~~~

Gọi `.sorted(Comparator.comparing(Event::eventTime))` có thể thay đổi thứ tự **trong batch hữu hạn**, nhưng không tự giải quyết late events, event-time windows hoặc watermark ở một dòng vô hạn.

Nếu state có ordering theo **entity version** hoặc broker offset, sắp theo event time còn có thể **đảo thứ tự nghiệp vụ**. Cần biết chính xác tiêu chí thứ tự nào được contract yêu cầu.

### 21.4. Window aggregation không phải chỉ `groupingBy(date)`

Với một batch đã chốt:

~~~java
Map<LocalDate, Long> dailyCounts = events.stream()
    .collect(Collectors.groupingBy(
        event -> event.eventTime()
            .atZone(ZoneOffset.UTC)
            .toLocalDate(),
        TreeMap::new,
        Collectors.counting()));
~~~

Đoạn trên giả định `Event` có `eventTime()` kiểu `Instant`, và chủ động quy ngày theo UTC. Nó tạo **buckets theo ngày của dữ liệu hiện có trong một batch**.

Đối với event stream:

- Ngày nào được tính theo timezone nào?
- Khi nào phát bản **ON_TIME**?
- Late event còn được cập nhật trong bao lâu?
- Khi nào được gắn **FINAL** và dọn state?
- Khi khôi phục checkpoint, các phiên bản output đã phát có bị nhân đôi không?

`groupingBy` không trả lời các câu hỏi trên; chúng thuộc **windowing/stream processing contract**.

### 21.5. Không lạm dụng Stream khi vòng `for` dễ hiểu hơn

Stream API rất hợp với phép biến đổi thuần, lọc, tổng hợp rõ. Nhưng một số bài toán có thể dễ đọc hơn bằng vòng lặp:

- State machine có nhiều nhánh và transition.
- Cần ghi nguyên nhân lỗi theo từng event cùng transaction.
- Xử lý source offset theo prefix có gap/replay.
- Cần thao tác chính xác với một `Iterator` hoặc resource đặc thù.
- Tối ưu hot path đã được profile, vòng lặp đơn giản và kiểm thử đầy đủ.

**Mục tiêu là tính đúng và khả năng bảo trì**, không phải biến mọi đoạn `for` thành `stream()` bằng mọi giá.

## 22. Kiểm thử pipeline Stream theo từng lớp

Một bài demo có expected output là điểm khởi đầu. Với code sản xuất, cần kiểm cả **cách định nghĩa tập input**, **kết quả trung gian**, **tính độc lập với thứ tự khi hợp đồng cho phép** và **các trường hợp biên**.

### 22.1. Ma trận kiểm thử tối thiểu

| Test | Input/điều kiện | Điều cần xác nhận |
| --- | --- | --- |
| Nguồn rỗng | `List.of()` | `count=0`, reduce identity, Optional empty |
| Một bản ghi hợp lệ | ACCEPT amount dương | Có trong accepted, total đúng |
| Một bản ghi REJECT | Status REJECT hợp lệ | Không cộng tổng, rejected tăng |
| Một bản ghi INVALID | amount=0/ID rỗng | Không cộng tổng, invalid tăng |
| Tags lặp | Một event nhiều tags giống nhau | `flatMap` rồi `distinct` loại đúng ở mức tag |
| Nhiều regions | NORTH/SOUTH/EAST | `groupingBy` phân nhóm đúng |
| Tổng ranh giới `long` | Số lớn gần `Long.MAX_VALUE` | `Math.addExact` báo overflow |
| Top N có tie | Amount bằng nhau | Tie-breaker ID tạo thứ tự xác định |
| Source không ordered | `HashSet` | Không giả định `findFirst` là business-first |
| `limit` trước/ sau `sorted` | Tập chứa giá trị lớn ở cuối | Phát hiện thay đổi semantics |
| Reuse Stream | Gọi hai terminal | Không thiết kế dựa vào reuse |
| Side effect trong `peek` | Terminal `count()` được tối ưu | Không dựa vào lần gọi `peek` |
| Parallel reduction | Nhiều worker/chunk | Output bằng oracle tuần tự khi toán tử hợp lệ |
| Collector duplicate key | `toMap` với hai khóa giống | Merge theo business rule hoặc báo lỗi |
| I/O source | File lỗi/đọc dở | Có `try-with-resources` và error policy |
| Input mutation | Mutable source thay đổi trong traversal | Hợp đồng chặn hoặc dùng snapshot |

### 22.2. Oracle tuần tự và đối soát nghiệp vụ

Để phát hiện lỗi, nên có một cách tính độc lập dựa vào vòng lặp đơn giản:

~~~java
long oracleTotal = 0L;
for (RawEvent e : input) {
    if (StreamPipelineDemo.valid(e)
            && "ACCEPT".equals(e.status())) {
        oracleTotal = Math.addExact(
            oracleTotal, e.amountVnd());
    }
}
~~~

Sau đó so với:

~~~java
long streamTotal = input.stream()
    .filter(StreamPipelineDemo::valid)
    .filter(e -> "ACCEPT".equals(e.status()))
    .mapToLong(RawEvent::amountVnd)
    .reduce(0L, Math::addExact);
~~~

Nếu cả hai dùng **cùng predicate sai**, chúng có thể cùng trả kết quả sai. Vì thế cần thêm **bộ dữ liệu có đáp án tính tay** như mục 11 và test riêng ràng buộc `valid`.

### 22.3. Metamorphic tests

Những phép biến đổi đầu vào không nên đổi kết quả khi hợp đồng phù hợp:

1. **Đổi thứ tự input** không đổi `amountByRegion` và `grandTotal` nếu phép cộng, phân loại độc lập với thứ tự và không có state ordering.
2. **Chia input thành hai phần** rồi gộp partial sums theo region phải ra cùng kết quả nếu các phép tổng/merge hợp lệ.
3. **Thêm một bản ghi REJECT hợp lệ** làm `rejected` tăng 1, không đổi accepted totals.
4. **Thêm một bản ghi INVALID** làm `invalid` tăng 1, không đổi accepted totals.
5. **Nhân đôi một tag trên cùng event** không đổi tập `uniqueTags` sau `distinct`.
6. **Đổi `List` implementation** nhưng giữ encounter order không đổi top N có tie-breaker.
7. **Thay số worker** không được làm khác totals khi pipeline thỏa điều kiện parallel reduction.

**Không áp dụng mù quáng phép hoán vị input** với pipeline có `findFirst`, `limit` không kèm sort, keyed updates theo sequence hoặc `takeWhile`: các phép đó có semantics phụ thuộc order.

### 22.4. Kiểm tra invariant

Với ví dụ tám event:

\[
Received=Accepted+Rejected+Invalid
\]

và:

\[
GrandTotal=\sum_{region} AmountByRegion[region]
\]

Ngoài ra:

\[
Accepted=\sum_{region} CountByRegion[region]
\]

Các công thức này giúp bắt lỗi bỏ mất hoặc cộng trùng một nhánh. Tuy nhiên, **đối soát tổng chưa chứng minh source manifest đầy đủ**: nếu thiếu cả một partition mà tất cả số đếm vẫn khớp nhau, kết quả vẫn sai so với nguồn kỳ vọng.

### 22.5. Test lỗi exception và resource

Đừng chỉ kiểm data đẹp:

- Chuỗi không parse được → lỗi/invalid được phân loại.
- `Collectors.toMap` gặp key trùng → merge được định nghĩa hoặc exception dự kiến.
- File nguồn bị cắt ngang → I/O exception không bị nuốt.
- Nhân/cộng overflow → job dừng hoặc chuyển nhánh đúng policy.
- Output collector có số khóa khổng lồ → hạn mức tài nguyên và cách fallback.
- Terminal `findFirst` rỗng → không gọi `.get()` tùy tiện.

Trong hệ batch/streaming, cần kiểm thêm việc **không ACK source hoặc commit sink** khi kết quả chưa được xác minh đầy đủ.

## 23. Những ngộ nhận và lỗi thường gặp

| Ngộ nhận / lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| “`Stream` là một `List` mới.” | Tưởng dữ liệu đã được copy | Stream mô tả traversal; dùng terminal để tạo kết quả |
| “Gọi `filter` là đã duyệt xong nguồn.” | Đọc nhầm lazy evaluation | Terminal quyết định thực thi cần thiết |
| “Mọi terminal đều duyệt toàn bộ dữ liệu.” | Đếm side effect sai | `findFirst`, `anyMatch`, `limit` có thể dừng sớm |
| “`count()` chắc chắn gọi `peek` cho từng item.” | Mất metric/audit | Không đặt logic bắt buộc ở `peek` |
| “Stream có thể dùng lại như List.” | `IllegalStateException`/vi phạm contract | Tạo Stream mới từ nguồn ổn định |
| “`map` và `flatMap` đều trả một phần tử.” | Lồng danh sách sai cấp | `map` 1→1; `flatMap` 1→0..n |
| “`distinct` hiểu eventId tự động.” | Không dedup đúng nghiệp vụ | Xác định identity, dùng state/store theo contract |
| “`HashSet` có thứ tự ổn định.” | `limit/findFirst` sai kỳ vọng | Sắp theo khóa xác định hoặc dùng nguồn ordered |
| “`takeWhile` giống `filter`.” | Mất phần tử sau prefix | Phân biệt prefix với predicate toàn tập |
| “`limit(3).sorted()` là top 3.” | Bỏ phần tử lớn ở sau | `sorted(comparator).limit(3)` |
| “`toList()` luôn cho List mutable.” | `UnsupportedOperationException` | Dùng `toCollection(ArrayList::new)` khi cần mutable |
| “`Collectors.toList()` bảo đảm ArrayList.” | Phụ thuộc implementation | Chọn collector có contract phù hợp |
| “`toMap` tự giữ bản mới khi key trùng.” | Exception hoặc merge sai | Định nghĩa duplicate policy/merge rõ |
| “`reduce` với phép trừ chạy song song vẫn vậy.” | Sai do non-associativity | Dùng phép kết hợp hợp lệ |
| “`reduce` mutable ArrayList là cách collect tốt.” | Data race/đột biến identity | Dùng collector/toList |
| “`parallelStream` luôn nhanh hơn.” | Overhead, contention, GC | Benchmark và so oracle |
| “`forEach` trên parallel có thứ tự List.” | Thứ tự side effect khác | `forEachOrdered` khi contract đòi |
| “`parallelStream` là distributed stream engine.” | Thiếu checkpoint/backpressure | Thiết kế source, state, sink và recovery riêng |
| “`Files.lines(...).count()` tự đóng file.” | Rò tài nguyên | Try-with-resources |
| “`groupingBy` luôn O(1) RAM.” | OOM khi nhiều khóa | Kiểm cardinality, bounded chunks/state store |
| “`Stream.generate` vô hạn rồi `toList` vẫn ổn.” | Không hoàn tất/oom | Giới hạn và cancellation |
| “Lọc invalid là đã xử lý lỗi.” | Mất nhánh audit/quarantine | Phân loại và đối soát |
| “Một grand total đúng là đủ.” | Sai per-region bù trừ | Đối soát theo key/region và source coverage |
| “`Map.of` nhận được null.” | `NullPointerException` khi tạo map | Kiểm input và mô hình giá trị thiếu |
| “Kết quả Java Stream đúng nghĩa sink đã commit.” | Mất/nhân đôi output khi retry | Publication/idempotency/checkpoint contract |

## 24. Tự kiểm tra

### Câu hỏi

1. Trong `input.stream().filter(p).map(f).toList()`, đâu là nguồn, trung gian và kết thúc?
2. Một Stream pipeline có bắt buộc phải có intermediate operation không? Có thể có bao nhiêu terminal operations trên cùng object Stream?
3. Khi viết `Stream<String> s = list.stream().filter(p);`, tập kết quả đã được materialize chưa?
4. Vì sao `List` có thể tạo nhiều Stream mới nhưng một object Stream đã gọi terminal thì không được dùng lại?
5. `List.of(...)` và `HashSet` khác nhau thế nào về encounter order?
6. Phân biệt `Arrays.stream(int[])` và `Stream.of(intArray)`.
7. `IntStream.range(0,4)` tạo những giá trị nào? `rangeClosed(0,4)` khác ở đâu?
8. `Stream.ofNullable(null)` tạo bao nhiêu phần tử?
9. Vì sao `Stream.generate(...).toList()` không có giới hạn có thể nguy hiểm?
10. `filter` và `map` khác nhau về cardinality và kiểu phần tử ra sao?
11. Một order có `List<String> skus`. Khi nào cần `flatMap` thay vì `map`?
12. Khi chạy `flatMap → distinct → sorted`, vì sao thứ tự ba bước có ý nghĩa?
13. `distinct` dùng tiêu chí gì? Nó có tự hiểu `eventId` nghiệp vụ không?
14. Vì sao `takeWhile(n -> n % 2 == 0)` trên `[2,4,7,6]` cho kết quả khác `filter`?
15. `sorted().limit(3)` khác `limit(3).sorted()` như thế nào?
16. Vì sao nên thêm `thenComparing(id)` khi có các bản ghi bằng amount?
17. `findFirst()` trả kiểu nào nếu Stream rỗng?
18. Với Stream rỗng, `anyMatch`, `allMatch`, `noneMatch` trả gì?
19. `Stream.toList()` từ Java 16 có cho phép gọi `add()` không? Làm sao tạo `ArrayList` mutable khi cần?
20. Tính tổng `[10,20,30]` bằng `reduce`; identity của phép cộng là gì?
21. Phép trừ có phù hợp với reduce song song không? Vì sao?
22. Dùng `Collectors.toMap` với khóa trùng mà không cung cấp merge function thì xảy ra gì?
23. `groupingBy` classifier, map factory và downstream collector đảm nhiệm những việc nào?
24. Vì sao không thể dùng `peek` làm bộ đếm/audit bắt buộc?
25. Với ví dụ tám raw events, tính `received`, `accepted`, `rejected`, `invalid`, số tiền từng region và tổng.
26. Trong ví dụ, top 3 theo amount giảm dần và ID tăng dần là những event nào? Tập unique tags của nhánh ACCEPT là gì?
27. Vì sao E03 và E06 cùng không nằm trong `accepted` nhưng phải báo hai loại lý do khác nhau?
28. Vì sao `parallelStream` không tự bảo đảm performance tốt hơn hoặc exactly-once distributed processing?
29. `forEach` và `forEachOrdered` khác nhau như thế nào với parallel stream?
30. Vì sao gọi terminal trên `Files.lines` không thay thế `try-with-resources`?
31. Khi nào `groupingBy` có thể làm heap tăng không giới hạn theo dữ liệu?
32. `count()` có thể không gọi `peek` dù có terminal không? Giải thích.
33. Source rỗng nhưng manifest yêu cầu 10.000 record. Có được công bố tổng 0 là “đúng” không?
34. Khi lọc các bản ghi bị lỗi bằng `filter`, đã hoàn thành nghĩa vụ quarantine và ACK nguồn chưa?
35. Một batch có per-region totals đúng nhưng input thiếu một partition. Invariant `grandTotal == sum(byRegion)` có đủ chứng minh kết quả đúng không?
36. Muốn chạy cùng pipeline trên hai worker, những điều kiện gì phải được kiểm tra trước?

### Gợi ý trả lời

1. `input.stream()` là source; `filter` và `map` là intermediates; `toList()` là terminal.
2. Không bắt buộc có intermediate. Một object Stream chỉ nên có **một terminal**, sau đó coi như đã tiêu thụ.
3. **Chưa.** Đây là pipeline lazy; chưa có terminal tạo danh sách kết quả.
4. `List` là container có thể duyệt lại; Stream là một traversal pipeline **dùng một lần**.
5. `List` có encounter order theo vị trí; `HashSet` không cam kết một thứ tự dùng làm contract.
6. `Arrays.stream(int[])` tạo **`IntStream` gồm các số**; `Stream.of(intArray)` tạo **Stream có một phần tử là cả mảng**.
7. `range(0,4)` → `[0,1,2,3]`; `rangeClosed` thêm `4`.
8. **0 phần tử**.
9. Nguồn có thể không có điểm dừng, terminal yêu cầu toàn bộ dữ liệu nên **không hoàn tất/cạn RAM**.
10. `filter` chọn 0 hoặc 1 lần xuất hiện của mỗi phần tử, giữ cùng kiểu; `map` biến 1 phần tử thành 1 phần tử có thể khác kiểu.
11. Khi cần từng SKU là một phần tử dòng, thay vì tạo `Stream<List<String>>`.
12. `flatMap` trải phẳng, `distinct` loại giá trị trùng, `sorted` tạo thứ tự; đổi thứ tự có thể làm logic/chi phí khác (nhất là trước/sau `limit`).
13. Theo `equals`/`hashCode`; **không**, phải định nghĩa business identity riêng khi dedup event.
14. `takeWhile` chỉ lấy prefix `[2,4]`; `filter` lấy `[2,4,6]`.
15. `sorted → limit` tìm top 3 trên toàn bộ phần tử; `limit → sorted` chỉ xếp hạng **3 phần tử đầu**.
16. Để kết quả deterministic khi amount bằng nhau, không phụ thuộc thứ tự input ngẫu nhiên.
17. `Optional.empty()` trong `Optional<T>`; cần xử lý trường hợp không có phần tử.
18. `anyMatch=false`, `allMatch=true`, `noneMatch=true`.
19. **Không**, `Stream.toList()` trả danh sách không sửa cấu trúc; dùng `collect(Collectors.toCollection(ArrayList::new))` nếu cần mutable.
20. `LongStream.of(10,20,30).reduce(0L,Math::addExact)` → **60**; identity **0**.
21. Không, phép trừ không associative nên kết quả phụ thuộc cách chia/ghép.
22. Thông thường **`IllegalStateException`** do duplicate key; cung cấp merge function chỉ khi contract cho phép.
23. Classifier chọn khóa nhóm; map factory chọn loại map; downstream collector quyết định cách tính giá trị từng nhóm.
24. Vì intermediate lazy và có thể bị bỏ qua do tối ưu/short-circuit; side effects không bảo đảm thực thi như nghiệp vụ cần.
25. **8 = 6 ACCEPTED + 1 REJECTED + 1 INVALID**; `EAST=200,NORTH=150,SOUTH=150`, tổng **500 VND**.
26. **E07:200, E01:120, E02:80**; tags **`[core,mobile,retail]`**.
27. E03 là **REJECT** hợp lệ, E06 là **INVALID** do amount=0; phải theo dõi hai nhánh riêng.
28. Parallel có overhead và đòi toán tử hợp lệ; còn distributed checkpoint, broker offset, watermark, sink commit không được cung cấp bởi `parallelStream()`.
29. `forEach` không bảo đảm order khi parallel; `forEachOrdered` tôn trọng encounter order của nguồn ordered, có chi phí đồng bộ tương ứng.
30. Terminal không mặc nhiên đóng file handle; phải đóng stream qua `try-with-resources`.
31. Khi số khóa/cardinality lớn, hoặc downstream collector giữ list các phần tử mỗi khóa; Stream không tự spill-to-disk.
32. **Có.** Nếu nguồn SIZED và pipeline cho phép đếm từ kích thước, Java có thể tối ưu bỏ traversal nên `peek` không phải hook ghi bắt buộc.
33. **Không.** Stream output có thể là 0, nhưng source coverage chưa đạt; báo `MISSING_INPUT` hoặc trạng thái tương ứng.
34. **Chưa.** `filter` chỉ loại khỏi pipeline kết quả; quarantine, audit và ACK cần output/commit contracts riêng.
35. **Không.** Invariant nội bộ có thể đúng khi input thiếu; cần kiểm nguồn/manifest từng partition.
36. Kiểm tính độc lập và non-interference của lambdas, associative/identity/combiner, per-key ordering, memory/CPU, kết quả bằng sequential oracle và tác động lên downstream.

## 25. Tổng kết và nguyên tắc áp dụng

### 25.1. Ba lớp cần nhớ

| Thành phần | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Nguồn** | Phần tử đến từ đâu? Có order, snapshot và tài nguyên cần đóng không? | `List.stream()`, `Arrays.stream`, `IntStream.range`, `Files.lines` |
| **Trung gian** | Mỗi phần tử bị lọc, biến đổi, trải phẳng, bỏ trùng hay sắp xếp thế nào? | `filter`, `map`, `flatMap`, `distinct`, `sorted`, `limit` |
| **Kết thúc** | Muốn nhận số đếm, một giá trị, một bảng nhóm hay hành động nào? | `count`, `reduce`, `collect`, `toList`, `findFirst`, `forEach` |

### 25.2. Checklist khi đọc hoặc viết một pipeline

1. **Nguồn có được chốt không?** Mảng, List bất biến, snapshot file/log hay nguồn I/O phải đóng?
2. **Đầu vào có thể rỗng/null/invalid không?** Phân loại và định nghĩa error policy.
3. **Bước nào là intermediate?** Đừng kỳ vọng nó đã chạy nếu chưa có terminal.
4. **Bước nào có trạng thái/order?** `distinct`, `sorted`, `limit`, `takeWhile` có thể thay semantics/chi phí.
5. **Có lambda side effect không?** Tránh mutate nguồn, biến đếm ngoài, ghi sink từ `peek`.
6. **Có nguy cơ overflow không?** Số tiền và counters cần kiểu số, scale và phép cộng đúng.
7. **Dùng đúng terminal chưa?** `count` cho số lượng, `reduce` cho fold, `collect` cho nhóm, `findFirst` cho phần tử tùy chọn.
8. **Có reuse một Stream không?** Nếu cần hai kết quả, tạo pipeline mới từ nguồn tái duyệt được hoặc collector chung.
9. **Có đối soát không?** Counts, totals theo khóa/region và source manifest phải khớp.
10. **Có yêu cầu song song không?** Chỉ thử sau khi chứng minh associative, identity, ordering và output tương đương.
11. **Có nguồn hoặc sink lâu dài không?** Thiết kế checkpoint/backpressure/idempotency ở mức hệ thống; Java Stream API không tự làm phần đó.

### 25.3. Ghi nhớ

- **Nguồn tạo pipeline**; **phép toán trung gian mô tả biến đổi thường lazy**; **phép kết thúc tiêu thụ Stream để tạo kết quả**. Ba lớp phải được nhận diện rõ.
- **Stream không phải List**, không phải bản snapshot được tạo tự động, và **không được reuse sau terminal**.
- **`filter` chọn**, **`map` biến đổi 1→1**, **`flatMap` trải phẳng 1→0..n**, còn **`distinct`/`sorted`** có thể cần giữ trạng thái và tốn bộ nhớ.
- **`limit`/`skip`/`takeWhile` phụ thuộc order**; đổi thứ tự phép toán có thể đổi tập kết quả, không chỉ đổi hiệu năng.
- **Terminal operation cần phù hợp mục tiêu**: `collect` cho bảng nhóm, `reduce` cho phép kết hợp có identity/associativity, `count` cho số lượng, `findFirst` cho kết quả tùy chọn.
- **Không đặt logic bắt buộc vào `peek` hoặc side effects của intermediate**; đừng tự mutate collection nguồn trong lúc stream duyệt.
- **Primitive streams** tiện cho số học, nhưng vẫn phải kiểm overflow, tính chính xác thập phân và quy tắc đơn vị nghiệp vụ.
- **Parallel stream chỉ là song song trong JVM**, không phải một nền tảng streaming phân tán có checkpoint/watermark/recovery.
- **Tính đúng phải được chứng minh qua source coverage, nhánh phân loại, tổng theo khóa và đối soát**, không chỉ qua một `grandTotal` đẹp.

Trong **DATA_PROCESSING**, hiểu chính xác **nguồn, phép toán trung gian và phép kết thúc** giúp người học xây các pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API **rõ ràng và có thể kiểm chứng**. Khi bài toán mở rộng tới batch lớn, streaming liên tục hoặc phân tán, cấu trúc Stream vẫn hữu ích **bên trong mỗi bước xử lý**, nhưng bảo đảm dữ liệu không mất/trùng, trạng thái, thời gian, lỗi, backpressure và công bố kết quả cần những hợp đồng hệ thống riêng.
