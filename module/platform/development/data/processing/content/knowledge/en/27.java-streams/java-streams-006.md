# Sắp xếp, loại trùng và giới hạn kết quả

> **Chương:** Java Stream  
> **Module:** DATA_PROCESSING  
> **Ngôn ngữ:** Java 17  
> **Trọng tâm:** Hiểu chính xác `sorted`, `distinct`, `limit` và `skip` trong Java Stream; xác định khi nào chúng bảo toàn kết quả nghiệp vụ, khi nào thứ tự làm thay đổi kết quả, cách xử lý bản ghi trùng theo khóa/version và cách kiểm chứng top-K, phân trang, giới hạn tài nguyên.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **encounter order**, thứ tự do `Comparator` xác lập và thứ tự thực thi của worker trong sequential/parallel Stream.
2. Sắp xếp với `sorted()` hoặc `sorted(comparator)`, dùng `Comparator.comparing`, `comparingLong`, `reversed`, `thenComparing` và tránh lỗi comparator do overflow.
3. Hiểu `distinct()` dùng `equals` (và cơ chế hashing tương ứng), biết vì sao **hai delivery cùng sự kiện nghiệp vụ** không nhất thiết là hai object bằng nhau.
4. Phân biệt **trùng y hệt**, **bản cập nhật version mới**, **bản version cũ bị thay thế**, **xung đột cùng ID/version** và đưa ra chính sách loại/gộp có thể kiểm chứng.
5. Dùng `limit`, `skip`, `takeWhile`, `dropWhile` và `findFirst` với hiểu biết rõ về ordered/unordered Stream và khả năng short-circuit.
6. So sánh **`sorted().limit(k)`**, **`limit(k).sorted()`**, **`distinct().limit(k)`** và **`limit(k).distinct()`** qua phản ví dụ cụ thể.
7. Viết code **Java 17 + Collections/Stream API** để xử lý batch hai partition: validate, loại delivery trùng, chọn version mới nhất có kiểm tra conflict, xếp hạng xác định, lấy top-K/trang và đối soát tổng theo SKU.
8. Phân tích độ phức tạp, giới hạn RAM, parallel ordered operations, bộ đệm `sorted`/`distinct`, và lựa chọn thuật toán top-K bằng heap khi dữ liệu lớn.
9. Biết ranh giới giữa Stream API trong JVM và **batch, streaming liên tục, xử lý phân tán**, đặc biệt với dedup state, cửa sổ thời gian, backpressure, checkpoint và sink idempotency.

## 1. Vì sao ba thao tác tưởng đơn giản lại dễ làm sai?

Giả sử ứng dụng nhận các sự kiện bán hàng từ hai partition và cần công bố **ba giao dịch có giá trị cao nhất**. Trong tập dữ liệu có:

- Hai bản giao giống nhau của một event nhưng nằm ở các vị trí log khác nhau.
- Một order cũ có phiên bản mới sửa số tiền.
- Hai bản cùng `orderId/version` nhưng **nội dung khác nhau**.
- Một bản ghi không hợp lệ.
- Hai order hợp lệ cùng số tiền, cần thứ tự ổn định.

Nếu viết:

~~~java
List<Order> top3 = orders.stream()
    .distinct()
    .limit(3)
    .sorted(Comparator.comparingLong(Order::amount).reversed())
    .toList();
~~~

pipeline có thể sai cả **ba** yêu cầu:

1. `distinct()` có thể chỉ loại object bằng nhau, không nhận ra hai delivery khác offset hoặc hai version của cùng order.
2. `limit(3)` lấy **ba phần tử đầu theo encounter order** trước khi biết ba giao dịch lớn nhất.
3. Comparator chỉ nhìn số tiền, nên các giao dịch bằng tiền chưa có quy tắc tie-breaker nghiệp vụ rõ ràng.

Cách nghĩ đúng là **xác định đầu ra trước khi ghép toán tử**:

~~~text
Source cố định và có manifest
  → kiểm tra hợp lệ
  → đối soát exact duplicates / version / conflict
  → tạo tập canonical events
  → sắp xếp theo amount giảm dần, ID tăng dần
  → lấy top-K hoặc trang
  → đối soát số bản ghi và kết quả trước khi publish
~~~

Trong **DATA_PROCESSING**, các bước chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp phải có **thứ tự và định danh** rõ. Stream API cung cấp các toán tử mạnh, nhưng không tự biết đâu là bản ghi nghiệp vụ cần giữ khi có cập nhật hoặc xung đột.

## 2. Tổng quan ba phép toán trung gian

`sorted`, `distinct` và `limit` là **intermediate operations**: chúng trả về Stream mới, chưa phải kết quả cuối.

~~~java
List<Integer> input = List.of(5, 2, 5, 3, 1);

List<Integer> result = input.stream()
    .distinct()
    .sorted()
    .limit(3)
    .toList();
// [1, 2, 3]
~~~

| Bước | Kiểu | Dữ liệu trong ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| `input.stream()` | Nguồn | `[5,2,5,3,1]` | Bắt đầu traversal có encounter order |
| `.distinct()` | Trung gian stateful | `[5,2,3,1]` | Bỏ giá trị trùng theo equality |
| `.sorted()` | Trung gian stateful | `[1,2,3,5]` | Sắp theo natural order |
| `.limit(3)` | Trung gian short-circuit | `[1,2,3]` | Giữ nhiều nhất ba phần tử đầu |
| `.toList()` | Kết thúc | Danh sách kết quả | Kích hoạt traversal, tạo list không sửa cấu trúc |

Một pipeline có thể **không duyệt hoặc không gọi tất cả lambda** theo cách tưởng tượng vì lazy evaluation, tối ưu và short-circuit. `sorted` và `distinct` có thể cần giữ state của nhiều phần tử; `limit` có thể dừng sớm nhưng **không phải lúc nào cũng tránh được công việc của các bước phía trước**.

### 2.1. Sơ đồ quan hệ

~~~mermaid
flowchart LR
    S["Nguồn có order"] --> V["Validate & chọn quần thể"]
    V --> D["Dedup theo hợp đồng"]
    D --> O["Sort theo comparator tổng"]
    O --> K["Limit/Skip theo nhu cầu"]
    K --> T["Terminal: toList/collect/count"]
    T --> R["Đối soát & xuất kết quả"]
~~~

**Không có thứ tự cố định cho mọi pipeline.** Ví dụ `filter` trước `sorted` thường có ích vì giảm dữ liệu phải sắp, nhưng chỉ đúng khi phép lọc có thể thực hiện với cùng ngữ nghĩa trước sorting. `limit` trước `sorted` thay đổi top-K toàn tập thành top-K của một prefix.

### 2.2. Stream không phải một List mới

~~~java
Stream<Integer> pipeline = input.stream()
    .distinct()
    .sorted()
    .limit(3);

// Chưa có List kết quả.
List<Integer> values = pipeline.toList();
// Stream trên đã bị tiêu thụ: không gọi terminal thứ hai.
~~~

Khi cần tính cả `count` và `top3`, hãy tạo hai Stream **mới từ nguồn có thể duyệt lại**, hoặc dùng collector tổng hợp thích hợp. Với nguồn I/O chỉ đọc một lần, cần chiến lược buffering/collector/chunking chứ không tự dùng lại Stream cũ.

## 3. Encounter order: thứ tự nào thực sự được bảo đảm?

**Encounter order** là thứ tự phần tử của nguồn/pipeline nếu Stream được đánh dấu ordered. Nó khác với:

- Thứ tự **sort key** mà `Comparator` xác lập.
- Thứ tự các lambda được gọi trên những thread khác nhau.
- Thứ tự event-time hoặc commit-time của một nguồn phân tán.

| Nguồn | Encounter order đáng tin cậy? | Ghi chú |
| --- | --- | --- |
| `List` / `ArrayList` | Có, theo vị trí | Nếu nguồn không bị mutate trong lúc duyệt |
| `LinkedHashSet` | Có, theo thứ tự chèn theo contract | Không có nghĩa timestamp nghiệp vụ |
| `TreeSet` | Có, theo thứ tự comparator của set | Các phần tử compare bằng 0 có thể bị coi trùng trong set |
| `HashSet` | Không có order làm contract | Đừng dùng `limit` để lấy “3 đầu tiên” nghiệp vụ |
| `IntStream.range(0,n)` | Có, theo chỉ số | Hữu ích tạo index rõ |
| `Files.lines(...)` sequential | Có, theo trình tự dòng | Đóng stream bằng try-with-resources |
| `Stream.generate(...)` | Không dùng làm thứ tự nghiệp vụ | Supplier có thể không hữu hạn |

### 3.1. Ordered không có nghĩa sorted

~~~java
List<Integer> input = List.of(9, 2, 7);
List<Integer> order = input.stream().toList();
// [9, 2, 7] — ordered, nhưng KHÔNG sorted.

List<Integer> sorted = input.stream()
    .sorted().toList();
// [2, 7, 9] — sorted theo natural order.
~~~

### 3.2. `unordered()` gỡ ràng buộc order, không tráo ngẫu nhiên

~~~java
Set<Integer> ids = Set.of(10, 20, 30, 40);

List<Integer> anyTwo = ids.stream()
    .unordered()
    .limit(2)
    .toList();
// Không cam kết luôn cùng hai ID theo thứ tự cụ thể.
~~~

`unordered()` không phải `shuffle()`. Nó cho phép các thao tác sau bớt bị ràng buộc encounter order. Chỉ dùng khi **bất kỳ n phần tử nào** đều hợp lệ theo hợp đồng.

### 3.3. Thứ tự theo event time khác thứ tự theo source offset

~~~text
P0 offset 10: eventTime=10:04
P0 offset 11: eventTime=10:01
P1 offset  7: eventTime=10:03
~~~

Một batch có thể `sorted` theo `eventTime` để làm báo cáo trình bày. Nhưng một keyed state machine phải áp dụng **entityVersion** theo hợp đồng; tự sort theo event time có thể làm đảo sequence nghiệp vụ. Offset P0 và P1 cũng **không so toàn cục** để suy ra sự kiện nào xảy ra trước.

**Chọn tiêu chí order từ business contract**, không chọn tùy tiện vì Stream hỗ trợ `.sorted()`.

## 4. `sorted()`: natural order và Comparator

### 4.1. Natural order

~~~java
List<Integer> numbers = Stream.of(8, 2, 8, 1)
    .sorted()
    .toList();
// [1, 2, 8, 8]

List<String> codes = Stream.of("PEN", "BOOK", "ERASER")
    .sorted()
    .toList();
// [BOOK, ERASER, PEN]
~~~

`sorted()` không có comparator dùng natural ordering. Nếu element **không triển khai `Comparable`**, pipeline có thể ném `ClassCastException` khi terminal cần so sánh.

Không mặc định natural lexicographic ordering giải quyết đúng các nhu cầu như: `"version10"` vs `"version2"`, ngày viết dưới nhiều định dạng, chuỗi có dấu hoặc giá tiền dạng text. Hãy **parse/normalize sang kiểu đúng** và cung cấp comparator.

### 4.2. Comparator theo thuộc tính

~~~java
record Item(String id, long amountVnd) {}

List<Item> items = List.of(
    new Item("B", 120L),
    new Item("C", 200L),
    new Item("A", 120L)
);

Comparator<Item> byAmountDescThenId =
    Comparator.comparingLong(Item::amountVnd)
        .reversed()
        .thenComparing(Item::id);

List<String> rank = items.stream()
    .sorted(byAmountDescThenId)
    .map(item -> item.id() + ":" + item.amountVnd())
    .toList();
// [C:200, A:120, B:120]
~~~

**Tie-breaker** `thenComparing(Item::id)` giúp thứ tự xác định khi số tiền bằng nhau. Đặt `reversed()` **trước** `thenComparing` nếu muốn amount giảm dần nhưng ID tăng dần.

### 4.3. Bẫy `reversed()` trên toàn comparator

~~~java
Comparator<Item> descendingBoth =
    Comparator.comparingLong(Item::amountVnd)
        .thenComparing(Item::id)
        .reversed();
~~~

Comparator này đảo **cả amount và ID**; với hai phần tử cùng amount, ID lớn đứng trước. Nó **khác**:

~~~java
Comparator<Item> descendingAmountAscendingId =
    Comparator.comparingLong(Item::amountVnd)
        .reversed()
        .thenComparing(Item::id);
~~~

Phải có test **hai phần tử cùng khóa chính**. Với một tập không có tie, lỗi comparator thường không bộc lộ.

### 4.4. Không lấy hiệu số làm comparator

Sai:

~~~java
Comparator<Integer> unsafe = (a, b) -> a - b;
~~~

Nếu `a=Integer.MIN_VALUE` và `b=1`, phép trừ có thể tràn `int`, phá quan hệ so sánh. Nên dùng:

~~~java
Comparator<Integer> safe = Integer::compare;

Comparator<Item> byAmount =
    Comparator.comparingLong(Item::amountVnd);
~~~

Với số thập phân/tiền tệ, hãy dùng kiểu số và comparator phù hợp (`BigDecimal::compareTo` khi hợp đồng cho phép), không cast `long` xuống `int` để sắp nhanh.

### 4.5. Comparator phải có thứ tự nhất quán

Một comparator đúng phải đáp ứng các quan hệ như:

- **Phản đối xứng về dấu:** dấu `compare(a,b)` ngược dấu `compare(b,a)`.
- **Bắc cầu:** nếu `a < b` và `b < c` thì `a < c`.
- **Nhất quán trên dữ liệu cố định:** cùng cặp phần tử cho cùng kết quả trong một lượt sort.

Comparator đọc một biến toàn cục đang thay đổi hoặc dùng `Random` để phá tie có thể cho kết quả bất định, thậm chí làm thuật toán sắp xếp thất bại.

### 4.6. Stable sort không thay thế tie-breaker

Với **ordered Stream**, `sorted()` được bảo đảm **ổn định**: hai phần tử mà comparator coi ngang nhau giữ thứ tự encounter ban đầu. Với **unordered Stream**, không có bảo đảm ổn định tương tự.

Nếu encounter order từ một nguồn phân tán không ổn định, stable sort chỉ giữ **một thứ tự đầu vào vốn không được đảm bảo**. Muốn báo cáo top-K lặp lại được, hãy có tie-breaker đủ phân biệt các phần tử (ID/sequence theo hợp đồng).

### 4.7. Null và comparator

Nếu nguồn có phần tử null:

~~~java
List<String> words = new ArrayList<>(
    Arrays.asList("B", null, "A"));

List<String> ordered = words.stream()
    .sorted(Comparator.nullsLast(
        Comparator.naturalOrder()))
    .toList();
// [A, B, null]
~~~

`List.of("A", null)` không hợp lệ; ở đây dùng `Arrays.asList` để chủ động tạo nguồn có null. Trên pipeline nghiệp vụ, cần quyết định **null là dữ liệu thiếu, invalid hay có thứ tự sắp**, thay vì luôn âm thầm cho null xuống cuối.

## 5. `distinct()`: loại trùng cái gì?

Định nghĩa thực tế: `distinct()` trả về những phần tử **phân biệt theo `equals`**. Nó không biết `eventId`, `orderId`, `transactionId`, source offset hay chính sách giữ phiên bản mới nhất nếu các trường đó không được biểu diễn đúng trong giá trị phần tử.

### 5.1. Với kiểu cơ bản

~~~java
List<String> tags = Stream.of(
        "core", "mobile", "core", "retail", "mobile")
    .distinct()
    .toList();
// [core, mobile, retail] vì nguồn là ordered.
~~~

Đầu vào là `String`; `String.equals` so sánh nội dung. `distinct` của ordered Stream giữ phần tử xuất hiện **đầu tiên** trong mỗi nhóm bằng nhau.

### 5.2. Với `record`

~~~java
record Event(String id, String sku, long amount, int version) {}

List<Event> events = Stream.of(
        new Event("E-01", "PEN", 100L, 1),
        new Event("E-01", "PEN", 100L, 1),
        new Event("E-01", "PEN", 120L, 2))
    .distinct()
    .toList();

// Hai phần tử còn:
// Event(E-01,PEN,100,version1)
// Event(E-01,PEN,120,version2)
~~~

Hai `record Event` giống nhau cả bốn trường được coi bằng nhau. Nhưng version 2 khác version 1 nên vẫn tồn tại. Đó là **đúng theo Java equality** nhưng chưa phải chính sách “chỉ giữ bản cập nhật mới nhất”.

### 5.3. Cùng event, khác source position

~~~java
record Delivery(
    String partition, long offset, Event event
) {}

Delivery first = new Delivery(
    "P0", 0L, new Event("E-01", "PEN", 100L, 1));

Delivery replay = new Delivery(
    "P1", 7L, new Event("E-01", "PEN", 100L, 1));

long deliveryCount = Stream.of(first, replay)
    .distinct()
    .count(); // 2

long eventPayloadCount = Stream.of(first, replay)
    .map(Delivery::event)
    .distinct()
    .count(); // 1
~~~

`Delivery` khác nhau ở `partition/offset`, nên hai delivery vẫn phân biệt. Sau khi **map sang payload Event**, chúng mới bằng nhau.

Không nên sửa `Delivery.equals` để bỏ qua vị trí nguồn chỉ nhằm làm `.distinct()` trả một bản; source position vẫn cần phục vụ **coverage, replay, audit**. Thay đổi **cấp dữ liệu trước khi dedup** là cách rõ nghĩa hơn.

### 5.4. `distinct()` không phải dedup by key

~~~java
record Product(String sku, int version, long price) {}

List<Product> rows = List.of(
    new Product("PEN", 1, 100L),
    new Product("PEN", 2, 120L),
    new Product("BOOK", 1, 300L));
~~~

`rows.stream().distinct()` trả **cả ba**, vì hai PEN có `version/price` khác nhau. Nếu nghiệp vụ yêu cầu **phiên bản cao nhất của từng SKU**, cần thêm logic **group + select max version + conflict validation**, không chỉ `distinct()`.

### 5.5. Không dùng `TreeSet` với comparator thiếu tie-breaker để dedup

~~~java
record Sale(String id, long amount) {}
Comparator<Sale> onlyAmount =
    Comparator.comparingLong(Sale::amount);

Set<Sale> set = Stream.of(
        new Sale("A", 100),
        new Sale("B", 100))
    .collect(Collectors.toCollection(
        () -> new TreeSet<>(onlyAmount)));

// Có thể chỉ còn một phần tử:
// comparator coi A và B là cùng vị trí (compare==0).
~~~

`TreeSet` xác định tính khác nhau theo **comparator**, còn `Stream.distinct()` xác định theo **equals**. Khi comparator chỉ so amount, hai sale có ID khác nhau nhưng cùng amount có thể bị TreeSet gộp mất.

Muốn giữ cả hai giao dịch:

~~~java
Comparator<Sale> amountThenId =
    Comparator.comparingLong(Sale::amount)
        .thenComparing(Sale::id);
~~~

Nhưng cũng **không tự lấy `TreeSet` làm kho dedup nghiệp vụ** khi có version/conflict chưa xử lý. Cần tách identity, comparison và chính sách cập nhật.

### 5.6. Equality và hash phải ổn định

Với class mutable có `equals/hashCode` dựa trên những trường đang thay đổi, kết quả hashing/dedup có thể sai. `record` chứa `List` mutable cũng chỉ **shallow immutable**; người viết nên phòng vệ bằng `List.copyOf` hoặc kiểu immutable nếu phần tử cần nhất quán.

Trong pipeline:

- Không mutate trường tham gia `equals/hashCode` trong lúc `distinct`.
- Không mutate source collection trong lúc duyệt.
- Không dùng biến đếm ngoài lambda để giả lập `distinctByKey`.
- Không lấy `System.identityHashCode` làm business ID.

### 5.7. Dedup với `Map`/collector và duplicate policy

Với dữ liệu chỉ có các event cùng ID và nội dung đúng y hệt, có thể:

~~~java
Map<String, Event> byId = events.stream()
    .collect(Collectors.toMap(
        Event::id,
        e -> e,
        (a, b) -> {
            if (!a.equals(b)) {
                throw new IllegalStateException(
                    "DUPLICATE_ID_CONFLICT");
            }
            return a;
        },
        TreeMap::new));
~~~

`events` ở đây có kiểu `List<Event>` của ví dụ trước. Nếu danh sách chứa **version 1 và version 2** cho cùng ID, collector trên sẽ **ném conflict**, do hợp đồng của nó yêu cầu mọi payload cùng ID hoàn toàn giống nhau.

Muốn chọn version mới nhất, phải dùng **một merge policy khác**, kiểm tra **cùng version khác payload** và xác định cách xử lý stale versions. Đừng thay merge function bằng `(oldValue,newValue)->newValue` nếu thứ tự đến không phải thứ tự version.

## 6. Trùng y hệt, phiên bản mới và xung đột khác nhau thế nào?

Một hệ DATA_PROCESSING thường có nhiều cấp định danh:

| Trường | Phạm vi và vai trò | Ví dụ |
| --- | --- | --- |
| `sourcePartition+offset` | Vị trí **delivery** trong log để replay/checkpoint | P0/12 |
| `eventId` | Định danh sự kiện logic ở namespace nguồn | O-03 |
| `entityVersion` | Lần cập nhật của một entity | O-03/v2 |
| `payload`/`digest` | Nội dung của bản cập nhật | SKU=BOOK, amount=160 |
| `businessKey` | Khóa gom/truy vấn của nghiệp vụ | BOOK |
| `reportVersion` | Phiên bản công bố cuối | sales-run/v4 |

**Không dùng offset để kết luận hai event logic khác nhau**: cùng một event có thể được giao ở hai partition. Ngược lại, **không dùng mỗi event ID để xóa mọi version** nếu nguồn phát các cập nhật hợp lệ.

### 6.1. Bốn trường hợp cần phân biệt

~~~text
O-03 / v1 / BOOK / 150
O-03 / v1 / BOOK / 150  → exact duplicate
O-03 / v2 / BOOK / 160  → hợp lệ nếu version tăng
O-03 / v2 / BOOK / 170  → CONFLICT với v2=160
~~~

Một hợp đồng batch có thể chọn:

1. Normalize/validate payload và version.
2. Nhóm theo `eventId`.
3. Loại exact duplicate trong mỗi nhóm **theo toàn payload có version**.
4. Nếu cùng ID/version có hai payload khác nhau, **quarantine hoặc fail** toàn ID.
5. Nếu không conflict, chọn version cao nhất làm **canonical**.
6. Coi các version cũ hơn là **superseded**, không cộng chúng đồng thời với phiên bản mới.

Đây là chính sách **snapshot kết quả mới nhất theo entity**, không phải quy tắc mặc định của mọi log. Nếu các event là **giao dịch cộng dồn độc lập** chứ không phải updates, phải giữ tất cả event ID duy nhất và không thay chúng bằng “version cao nhất”.

### 6.2. Vì sao `sorted(version).distinct()` không đủ?

`distinct()` vẫn so theo equality của object. Ngay cả khi:

~~~java
events.stream()
    .sorted(Comparator.comparingInt(Event::version).reversed())
    .distinct()
    .toList();
~~~

vẫn còn cả v1 và v2 vì khác nhau về trường `version`. **Sorting không thay đổi nghĩa của equality**.

### 6.3. Vì sao `firstWins` bằng mutable Set trong `filter` rủi ro?

Cách thường thấy:

~~~java
Set<String> seen = new HashSet<>();
List<Event> onePerId = events.stream()
    .filter(e -> seen.add(e.id()))
    .toList();
~~~

Đây là predicate **có trạng thái ngoài Stream**. Với sequential Stream trong một batch đơn giản, nó có thể cho kết quả trông hợp lý, nhưng:

- **Phụ thuộc encounter order**: bản v1 đến trước có thể chặn v2.
- Không an toàn nếu `HashSet` bị truy cập cùng lúc bởi parallel stream.
- Khi chuyển sang `.parallel()`, thứ tự chọn không được bảo đảm, ngay cả khi dùng một concurrent set.
- Không phân biệt exact duplicate với conflict.
- Không có đường checkpoint/replay cho dedup state nếu nguồn stream bị lỗi giữa chừng.

Nếu cần first-wins theo nghiệp vụ, hãy **định nghĩa sort key và stable tie-breaker** trước, rồi dùng keyed state/collector với luật rõ ràng; đừng dựa vào side effect tình cờ của `filter`.

### 6.4. Xử lý same-version conflict

~~~text
O-06/v1/PEN/200
O-06/v1/PEN/210
~~~

Không có đủ căn cứ chọn bản nào đúng. Một chính sách fail-closed có thể **cách ly cả nhóm O-06**, ghi conflict vào audit và không đưa **200 hoặc 210** vào tổng kết quả.

Chính sách khác có thể dùng source priority, signed version, transaction commit position hoặc authoritative store để phân giải, nhưng phải được **quy định trước**. Không chọn bản đến muộn, bản có amount cao hơn hoặc bản có offset lớn hơn vì tiện cho code.

### 6.5. Snapshot và cập nhật tăng dần

Trong **batch**, có thể tập hợp các version và chọn snapshot cuối. Trong **streaming stateful**, khi O-03 đổi từ 150 lên 160:

\[
AggregateNew=AggregateOld-150+160
\]

nếu phép tổng đã bao gồm bản cũ. Chỉ `.distinct()` hoặc `.sorted()` một chunk mới không thực hiện **retraction/update state** trước đó. Streaming cần lưu keyed state và idempotency/ordering theo version; checkpoint phải đi cùng source progress và state.

## 7. `limit(n)`: giới hạn số phần tử sau các bước phía trước

`limit(n)` là intermediate **short-circuiting stateful operation**: kết quả chứa **không quá n phần tử** đầu tiên của phần Stream trước nó (trong trường hợp có encounter order). `n` phải **không âm**.

~~~java
List<Integer> firstTwo = Stream.of(7, 3, 9, 1)
    .limit(2)
    .toList();
// [7, 3]

List<Integer> none = Stream.of(7, 3, 9)
    .limit(0)
    .toList();
// []
~~~

`limit(-1)` ném `IllegalArgumentException`.

### 7.1. `limit` sau `filter`

~~~java
List<Integer> evens = Stream.of(1, 2, 3, 4, 5, 6)
    .filter(n -> n % 2 == 0)
    .limit(2)
    .toList();
// [2, 4]
~~~

Nghĩa là **hai phần tử hợp lệ đầu tiên**, không phải “duyệt hai phần tử đầu rồi giữ phần chẵn”. Đổi thứ tự:

~~~java
List<Integer> early = Stream.of(1, 2, 3, 4, 5, 6)
    .limit(2)
    .filter(n -> n % 2 == 0)
    .toList();
// [2]
~~~

### 7.2. `limit` sau `sorted`

~~~java
List<Integer> top3 = Stream.of(10, 50, 20, 40, 30)
    .sorted(Comparator.reverseOrder())
    .limit(3)
    .toList();
// [50, 40, 30]
~~~

Đây là **top 3 toàn tập** theo comparator. Để xác định ba giá trị lớn nhất, thao tác `sorted` thường vẫn phải biết các phần tử khác của tập dữ liệu hữu hạn; `limit` sau sort **không bảo đảm** thuật toán chỉ giữ ba phần tử trong RAM.

### 7.3. `limit` trước `sorted` không phải global top-K

~~~java
List<Integer> first3Sorted = Stream.of(
        10, 50, 20, 40, 30)
    .limit(3)
    .sorted(Comparator.reverseOrder())
    .toList();
// [50, 20, 10], thiếu 40 và 30.
~~~

Đổi thứ tự toán tử làm đổi **quần thể được xếp hạng**, không phải chỉ là tối ưu hiệu năng.

### 7.4. Giới hạn đầu ra khác giới hạn đọc nguồn

Một pipeline:

~~~java
input.stream()
    .filter(complexPredicate)
    .limit(10)
    .toList();
~~~

trả tối đa 10 phần tử, nhưng có thể phải **đọc rất nhiều bản ghi nguồn** mới tìm đủ 10 bản ghi phù hợp. Nếu nguồn là file/DB/network, chi phí I/O không bằng số phần tử đầu ra.

Nếu nguồn **không có bản ghi hợp lệ**, terminal có thể duyệt tới cuối để trả list rỗng.

### 7.5. Limit không phải policy xử lý lỗi

Một lỗi thiết kế:

~~~java
input.stream()
    .filter(this::valid)
    .limit(100)
    .toList();
~~~

và gắn trạng thái “đã xử lý batch hoàn tất”. Pipeline chỉ tạo 100 bản ghi được chọn; **các phần tử còn lại có thể chưa được duyệt hoặc phân loại**. Nếu một batch có nghĩa vụ đối soát tất cả input, phải giữ tiến độ/manifest và phân loại toàn bộ nguồn **độc lập với giới hạn hiển thị**.

Trong DATA_PROCESSING, **top-K/report limit không phải source progress/checkpoint boundary**.

## 8. `skip(n)` và phân trang ổn định

`skip(n)` bỏ **n phần tử đầu tiên** của Stream trước nó; với ordered stream, đó là prefix. `n` phải không âm.

~~~java
List<Integer> page = IntStream.rangeClosed(1, 10)
    .boxed()
    .skip(3)
    .limit(4)
    .toList();
// [4, 5, 6, 7]
~~~

### 8.1. Pagination phải có sort key xác định

Đối với trang 2, kích thước 3:

~~~java
List<Order> page2 = orders.stream()
    .sorted(byAmountDescThenId)
    .skip(3)
    .limit(3)
    .toList();
~~~

Trong đó `orders` là tập đã validate/dedup/canonical, còn `byAmountDescThenId` có tie-breaker đủ rõ. Nếu `orders` là một `HashSet` và comparator không giải quyết tie, các trang có thể **đổi phần tử giữa những lần gọi**.

### 8.2. Sắp xếp, lấy trang và thay đổi nguồn

Ngay cả comparator tốt, offset pagination vẫn không ổn định nếu nguồn thay đổi giữa các lần đọc:

~~~text
Lần đọc trang 1: [A(100), B(90), C(80)]
Sau đó có X(110) được thêm vào.
Lần đọc trang 2 dùng skip(3) trên nguồn mới:
                [C(80), D(70), E(60)]
~~~

Trang 2 chứa lại C đã thấy ở trang 1. Muốn phân trang ổn định trên dữ liệu thay đổi, cân nhắc:

- **Snapshot/version** cố định cho tất cả các trang.
- Cursor/keyset pagination theo **sort key đầy đủ và ID**.
- Hợp đồng cập nhật/backfill cho dữ liệu mới.

`skip` trên Stream trong JVM không thay thế một giao thức pagination bền vững ở DB/broker.

### 8.3. Offset lớn gây chi phí

~~~java
List<Order> farPage = orders.stream()
    .sorted(byAmountDescThenId)
    .skip(1_000_000)
    .limit(50)
    .toList();
~~~

Không nên suy pipeline chỉ xử lý 50 bản ghi. Nó có thể phải **sort** tập lớn và bỏ qua một triệu bản ghi. Với dữ liệu nhiều triệu dòng, có thể cần index/keyset pagination hoặc nguồn đã có thứ tự ở database.

### 8.4. `skip` không làm biến mất nhiệm vụ phân loại source

Nếu phải kiểm toán 10.000 sự kiện, việc `.skip(100).limit(100)` để hiển thị trang thứ hai không chứng minh 9.800 sự kiện còn lại đã validate, dedup hoặc ghi side output. **Phân trang kết quả** và **xử lý đầy đủ dữ liệu đầu vào** là hai luồng trách nhiệm khác nhau.

## 9. Đổi thứ tự toán tử: cùng tên nhưng không cùng kết quả

### 9.1. `distinct → limit` so với `limit → distinct`

~~~java
List<String> input = List.of("A", "A", "B", "C", "D");

List<String> correct = input.stream()
    .distinct()
    .limit(3)
    .toList();
// [A, B, C]

List<String> different = input.stream()
    .limit(3)
    .distinct()
    .toList();
// [A, B]
~~~

Muốn **ba giá trị duy nhất đầu tiên**, phải loại duplicate **trước** khi áp limit. Nếu limit trước, ba delivery đầu chỉ chứa hai giá trị distinct.

### 9.2. `sorted → distinct` so với `distinct → sorted`

Với pure operations, equality ổn định và comparator hợp lệ, việc sort và distinct thường đưa tới **cùng tập giá trị bằng nhau**; nhưng thứ tự đại diện giữ lại có thể phụ thuộc encounter order và comparator khi các object `equals` như nhau.

Về tài nguyên, nếu có rất nhiều exact duplicate, `distinct → sorted` có thể giảm số phần tử cần sort. Nhưng nó phải giữ một tập các giá trị đã thấy; không được đổi thứ tự một cách máy móc khi các phép trước/sau có side effects hoặc gặp conflict business identity.

~~~java
List<Integer> values = List.of(9, 3, 9, 1, 3);

List<Integer> a = values.stream()
    .distinct().sorted().toList(); // [1,3,9]

List<Integer> b = values.stream()
    .sorted().distinct().toList(); // [1,3,9]
~~~

Kết quả mẫu giống nhau vì các phần tử là Integer, comparator tương thích equality và không có business state phức tạp. Đừng suy mọi tổ hợp đổi thứ tự luôn tương đương.

### 9.3. `filter → limit` và `limit → filter`

~~~java
List<Integer> input = List.of(1, 2, 3, 4, 5, 6);

List<Integer> firstTwoEven = input.stream()
    .filter(n -> n % 2 == 0)
    .limit(2)
    .toList(); // [2,4]

List<Integer> evenOfFirstTwo = input.stream()
    .limit(2)
    .filter(n -> n % 2 == 0)
    .toList(); // [2]
~~~

Một bên hỏi “hai record hợp lệ đầu tiên”; bên kia hỏi “trong hai record đầu, có bao nhiêu record hợp lệ?”. **Không phải tối ưu tương đương**.

### 9.4. `sorted → limit` và `limit → sorted`

~~~java
List<Integer> input = List.of(10, 80, 20, 90, 30);

List<Integer> globalTop2 = input.stream()
    .sorted(Comparator.reverseOrder())
    .limit(2)
    .toList(); // [90,80]

List<Integer> prefixTop2 = input.stream()
    .limit(2)
    .sorted(Comparator.reverseOrder())
    .toList(); // [80,10]
~~~

Đây là phản ví dụ đủ để thấy **global top-K** và **top-K của prefix** khác nhau. Muốn top-K chuẩn trên một batch, đầu tiên phải xác định **tập canonical và sort key**, rồi mới limit.

### 9.5. `takeWhile` và `dropWhile` không thay `filter`/`skip`

~~~java
List<Integer> input = List.of(2, 4, 7, 6, 8);

List<Integer> prefixEven = input.stream()
    .takeWhile(n -> n % 2 == 0)
    .toList(); // [2,4]

List<Integer> allEven = input.stream()
    .filter(n -> n % 2 == 0)
    .toList(); // [2,4,6,8]

List<Integer> afterPrefix = input.stream()
    .dropWhile(n -> n % 2 == 0)
    .toList(); // [7,6,8]
~~~

`takeWhile`/`dropWhile` trên ordered Stream làm việc với **prefix liên tiếp**. Chúng không thay cho `filter` bỏ mọi phần tử thỏa predicate. Trên unordered Stream, không được suy ý nghĩa prefix theo một order mà nguồn không cam kết.

### 9.6. Bảng quyết định nhanh

| Mục tiêu | Pipeline đúng về ý nghĩa |
| --- | --- |
| Ba số lớn nhất của cả batch | `sorted(desc).limit(3)` |
| Ba phần tử đầu rồi hiển thị giảm dần | `limit(3).sorted(desc)` |
| Ba giá trị **duy nhất** đầu theo encounter order | `distinct().limit(3)` |
| Giá trị duy nhất trong ba phần tử đầu | `limit(3).distinct()` |
| Hai event ACCEPT đầu | `filter(ACCEPT).limit(2)` |
| ACCEPT trong hai event đầu | `limit(2).filter(ACCEPT)` |
| Phân trang xếp hạng ổn định | `sorted(totalOrder).skip(n).limit(pageSize)` trên snapshot chốt |
| Chọn version mới nhất của ID | Group/validate theo ID+version rồi `max(version)`; **không chỉ `distinct()`** |
| Top 2 **mỗi SKU** | Group theo SKU, rồi sort+limit trong **từng nhóm** |

## 10. Bộ dữ liệu thực hành: 15 deliveries, nhiều tình huống

Ta xây một batch hữu hạn có **hai partition** và một mô hình cập nhật theo version:

~~~text
Delivery(
    partition, offset,
    Event(orderId, sku, amountVnd, version)
)
~~~

`Event` được coi là **ảnh chụp trạng thái của một order ở một version**, không phải một lệnh `ADD amount` độc lập. Với cùng order ID, bản version cao hơn **thay thế** bản cũ.

### 10.1. Hợp đồng xử lý

1. Mỗi partition có offset **0..N-1 liên tiếp** trong dataset demo; cursor là `nextOffset` theo từng partition. Broker có log compaction/gaps cần connector contract khác.
2. `orderId` không rỗng; `sku` chỉ thuộc `{BOOK,PEN}`; `amountVnd > 0`; `version >= 1`.
3. **Exact duplicate:** cùng `Event` cả bốn trường, kể cả version, dù khác source position → chỉ tính một unique payload.
4. **Superseded:** cùng `orderId` nhưng version thấp hơn bản mới nhất, và không có conflict → không đưa cả bản cũ vào snapshot cuối.
5. **Conflict:** cùng `orderId` và **cùng version**, nhưng payload khác → **cách ly toàn bộ order ID**, không chọn một bản tùy tiện.
6. **Invalid:** bản ghi không hợp lệ được đếm và cách ly trong batch, không đưa vào snapshot.
7. Sau khi canonical hóa: xếp theo `amountVnd DESC`, tie-breaker `orderId ASC`.
8. `top3` chọn ba order đầu của toàn bộ tập canonical. Trang minh họa `skip(2).limit(3)` lấy **ba order bắt đầu từ chỉ số 2** của bảng xếp hạng.
9. Đối soát cả **15 lần nhận**, các nhánh phân loại, số canonical orders, tổng theo SKU và danh sách top.
10. Bài chỉ minh họa batch snapshot in-memory. **Không ACK broker hoặc công bố sink thật** khi chưa có checkpoint/idempotency/quality contract.

### 10.2. Nguồn theo từng partition

| Partition | Offset | Order ID | SKU | Amount VND | Version | Diễn giải |
| --- | ---: | --- | --- | ---: | ---: | --- |
| P0 | 0 | O-01 | BOOK | 100 | 1 | Unique |
| P0 | 1 | O-03 | BOOK | 150 | 1 | Sẽ bị thay bởi v2 |
| P0 | 2 | O-04 | PEN | 120 | 1 | Unique |
| P0 | 3 | O-02 | PEN | 90 | 2 | Phiên bản mới |
| P0 | 4 | O-07 | BOOK | 40 | 1 | Unique |
| P0 | 5 | O-04 | PEN | 120 | 1 | Exact duplicate |
| P0 | 6 | O-03 | BOOK | 160 | 2 | Thay thế v1 |
| P0 | 7 | O-10 | PEN | 70 | 1 | Unique |
| P1 | 0 | O-02 | PEN | 80 | 1 | Sẽ bị thay bởi v2 |
| P1 | 1 | O-01 | BOOK | 100 | 1 | Exact duplicate xuyên partition |
| P1 | 2 | O-05 | BOOK | 120 | 1 | Unique |
| P1 | 3 | O-06 | PEN | 200 | 1 | Cùng ID/version khác payload |
| P1 | 4 | O-08 | PEN | 0 | 1 | Invalid |
| P1 | 5 | O-09 | BOOK | 90 | 1 | Unique |
| P1 | 6 | O-06 | PEN | 210 | 1 | Conflict với O-06/v1=200 |

Thứ tự **trong mỗi partition** được giữ để kiểm `nextOffset`; thứ tự đọc xen kẽ P0/P1 không được dùng làm business priority.

### 10.3. Tách nhánh theo ngữ nghĩa

**15 deliveries = 1 invalid + 2 exact duplicate + 2 superseded + 2 thuộc nhóm conflict + 8 canonical**

Lưu ý: Hai delivery của O-06 **đều** bị tính vào nhánh conflict, nên số **conflicted deliveries = 2** còn số **conflicted order IDs = 1**. Đừng đếm conflict chỉ một lần rồi dùng con số đó để đối soát số deliveries.

Các canonical orders:

| Order | SKU | Amount | Version | Lý do giữ |
| --- | --- | ---: | ---: | --- |
| O-01 | BOOK | 100 | 1 | Hai delivery giống nhau, chọn 1 payload |
| O-02 | PEN | 90 | 2 | Thay O-02/v1=80 |
| O-03 | BOOK | 160 | 2 | Thay O-03/v1=150 |
| O-04 | PEN | 120 | 1 | Hai delivery giống nhau, chọn 1 payload |
| O-05 | BOOK | 120 | 1 | Unique |
| O-07 | BOOK | 40 | 1 | Unique |
| O-09 | BOOK | 90 | 1 | Unique |
| O-10 | PEN | 70 | 1 | Unique |

O-06 **không được đưa vào tổng** vì same-version conflict; O-08 không hợp lệ.

### 10.4. Đáp án tính tay

\[
N_{\mathrm{received}}=
15=
1_{\mathrm{invalid}}+
2_{\mathrm{exactDup}}+
2_{\mathrm{superseded}}+
2_{\mathrm{conflictedDelivery}}+
8_{\mathrm{canonical}}
\]

\[
BOOK=100+160+120+40+90=510\ \mathrm{VND}
\]

\[
PEN=90+120+70=280\ \mathrm{VND}
\]

\[
GrandTotal=510+280=790\ \mathrm{VND}
\]

**Bảng xếp hạng toàn bộ 8 canonical orders:**

| Rank | Order ID | Amount VND | SKU |
| ---: | --- | ---: | --- |
| 1 | O-03 | 160 | BOOK |
| 2 | O-04 | 120 | PEN |
| 3 | O-05 | 120 | BOOK |
| 4 | O-01 | 100 | BOOK |
| 5 | O-02 | 90 | PEN |
| 6 | O-09 | 90 | BOOK |
| 7 | O-10 | 70 | PEN |
| 8 | O-07 | 40 | BOOK |

Tie ở 120 và 90 được xử lý bằng **ID tăng dần**. Kết quả:

- `top3 = [O-03:160, O-04:120, O-05:120]`.
- `pageSkip2Limit3 = [O-05:120, O-01:100, O-02:90]`.
- `top2BySku.BOOK = [O-03:160, O-05:120]`.
- `top2BySku.PEN = [O-04:120, O-02:90]`.

Các kết quả là oracle để so với chương trình Java 17; không được chỉ kiểm **grandTotal=790** mà bỏ qua thứ tự, phiên bản và conflict.

## 11. Java 17: pipeline canonical hóa, sắp xếp, loại trùng, giới hạn

Ví dụ tự chứa sau thực hiện:

1. Kiểm tra manifest **theo từng partition** để không nhầm xử lý source delivery với limit đầu ra.
2. Chia `VALID/INVALID` bằng predicate thuần.
3. `groupingBy(orderId)` rồi `map(Delivery::event).distinct()` để loại **exact payload duplicates**.
4. Kiểm tra **same-ID/same-version payload conflict**.
5. Với ID không conflict, dùng `max(version)` chọn bản mới nhất; bản cũ được đếm **superseded**, không cộng vào snapshot.
6. Dùng `sorted` với comparator số tiền giảm dần và ID tăng dần; `limit(3)` chọn top toàn tập.
7. `skip(2).limit(3)` trên **cùng tập canonical đã xếp hạng** để lấy một trang.
8. `groupingBy` rồi sort/limit **trong từng SKU** cho top 2 theo SKU.
9. `reduce(Math::addExact)` cho tổng và đối soát **từng nhánh + từng SKU**.
10. Đánh dấu **không được công bố final** khi có conflict chưa xử lý; kết quả xếp hạng chỉ phục vụ minh họa/đối soát tập canonical chưa xung đột.

### 11.1. Mã nguồn hoàn chỉnh

Lưu thành **`SortedDistinctLimitDemo.java`** và dùng JDK 17 hoặc cao hơn:

~~~java
import java.util.*;
import java.util.stream.*;

public class SortedDistinctLimitDemo {
    record Event(
        String orderId,
        String sku,
        long amountVnd,
        int version
    ) {}

    record Delivery(
        String partition,
        int offset,
        Event event
    ) {}

    static final Comparator<Event> RANKING =
        Comparator.comparingLong(Event::amountVnd)
            .reversed()
            .thenComparing(Event::orderId);

    static boolean valid(Event e) {
        return e != null
            && e.orderId() != null
            && !e.orderId().isBlank()
            && e.sku() != null
            && Set.of("BOOK", "PEN").contains(e.sku())
            && e.amountVnd() > 0L
            && e.version() >= 1;
    }

    static Delivery d(
        String partition,
        int offset,
        String orderId,
        String sku,
        long amount,
        int version
    ) {
        return new Delivery(
            partition, offset,
            new Event(orderId, sku, amount, version));
    }

    static String label(Event e) {
        return e.orderId() + ":" + e.amountVnd();
    }

    static void require(boolean ok, String message) {
        if (!ok) {
            throw new IllegalStateException(message);
        }
    }

    public static void main(String[] args) {
        // Source batch: P0 co 8 deliveries, P1 co 7.
        // Trong moi partition, offsets la 0..N-1.
        List<Delivery> input = List.of(
            d("P0", 0, "O-01", "BOOK", 100L, 1),
            d("P1", 0, "O-02", "PEN",  80L, 1),
            d("P0", 1, "O-03", "BOOK", 150L, 1),
            d("P1", 1, "O-01", "BOOK", 100L, 1),
            d("P0", 2, "O-04", "PEN", 120L, 1),
            d("P1", 2, "O-05", "BOOK", 120L, 1),
            d("P0", 3, "O-02", "PEN",  90L, 2),
            d("P1", 3, "O-06", "PEN", 200L, 1),
            d("P0", 4, "O-07", "BOOK",  40L, 1),
            d("P1", 4, "O-08", "PEN",   0L, 1),
            d("P0", 5, "O-04", "PEN", 120L, 1),
            d("P1", 5, "O-09", "BOOK",  90L, 1),
            d("P0", 6, "O-03", "BOOK", 160L, 2),
            d("P1", 6, "O-06", "PEN", 210L, 1),
            d("P0", 7, "O-10", "PEN",  70L, 1)
        );

        Map<String, Integer> observedNextOffsets =
            new TreeMap<>(Map.of("P0", 0, "P1", 0));

        // Source coverage: chi dung cho mock source
        // co offsets lien tiep, khong tu ACK broker.
        for (Delivery delivery : input) {
            Integer expected =
                observedNextOffsets.get(delivery.partition());
            require(expected != null
                    && delivery.offset() == expected,
                "SOURCE_POSITION_GAP");
            observedNextOffsets.put(
                delivery.partition(),
                Math.addExact(expected, 1));
        }
        require(observedNextOffsets.equals(
                Map.of("P0", 8, "P1", 7)),
            "SOURCE_MANIFEST_MISMATCH");

        long received = input.size();

        // distinct(Delivery) KHONG gop nhung
        // delivery khac partition/offset.
        long distinctDeliveries = input.stream()
            .distinct()
            .count();

        // map sang Event truoc distinct: 2
        // exact duplicate payloads bi gop.
        long distinctPayloads = input.stream()
            .map(Delivery::event)
            .distinct()
            .count();

        // Validate truoc khi nhom theo orderId.
        List<Delivery> validInput = input.stream()
            .filter(x -> valid(x.event()))
            .toList();
        long invalid = received - validInput.size();

        Map<String, List<Delivery>> byOrderId =
            validInput.stream()
                .collect(Collectors.groupingBy(
                    x -> x.event().orderId(),
                    TreeMap::new,
                    Collectors.toList()));

        List<Event> canonical = new ArrayList<>();
        List<String> conflictedIds = new ArrayList<>();
        long exactDuplicateRows = 0L;
        long superseded = 0L;
        long conflictedUniquePayloads = 0L;

        // Xu ly nhom ID theo thu tu TreeMap cho
        // viec doi soat/reproducibility.
        for (Map.Entry<String, List<Delivery>> group
                : byOrderId.entrySet()) {
            List<Delivery> deliveries = group.getValue();

            // Dedup theo equality cua PAYLOAD Event,
            // khong theo offset cua Delivery.
            List<Event> uniquePayloads = deliveries.stream()
                .map(Delivery::event)
                .distinct()
                .toList();

            exactDuplicateRows = Math.addExact(
                exactDuplicateRows,
                (long) deliveries.size()
                    - uniquePayloads.size());

            // Neu cung version co nhieu payload khac
            // nhau: can phai QUARANTINE ca orderId.
            Map<Integer, List<Event>> byVersion =
                uniquePayloads.stream()
                    .collect(Collectors.groupingBy(
                        Event::version));

            boolean hasConflict = byVersion.values().stream()
                .anyMatch(v -> v.size() > 1);

            if (hasConflict) {
                conflictedIds.add(group.getKey());
                // Dem unique payloads cua ca nhom
                // vao nhanh conflict, khong dem dup
                // da duoc tinh o tren lan thu hai.
                conflictedUniquePayloads = Math.addExact(
                    conflictedUniquePayloads,
                    uniquePayloads.size());
                continue;
            }

            Event newest = uniquePayloads.stream()
                .max(Comparator.comparingInt(
                    Event::version))
                .orElseThrow();

            superseded = Math.addExact(
                superseded, uniquePayloads.size() - 1L);
            canonical.add(newest);
        }

        // Total order: amount DESC, ID ASC.
        List<Event> ranking = canonical.stream()
            .sorted(RANKING)
            .toList();

        List<String> top3 = ranking.stream()
            .limit(3)
            .map(SortedDistinctLimitDemo::label)
            .toList();

        List<String> pageSkip2Limit3 = ranking.stream()
            .skip(2)
            .limit(3)
            .map(SortedDistinctLimitDemo::label)
            .toList();

        List<String> allRanking = ranking.stream()
            .map(SortedDistinctLimitDemo::label)
            .toList();

        // Top 2 trong TUNG SKU, khong phai top 2
        // cua toan bo tap canonical.
        Map<String, List<String>> top2BySku =
            canonical.stream()
                .collect(Collectors.groupingBy(
                    Event::sku,
                    TreeMap::new,
                    Collectors.collectingAndThen(
                        Collectors.toList(),
                        group -> group.stream()
                            .sorted(RANKING)
                            .limit(2)
                            .map(SortedDistinctLimitDemo::label)
                            .toList())));

        Map<String, Long> amountBySku =
            canonical.stream()
                .collect(Collectors.groupingBy(
                    Event::sku,
                    TreeMap::new,
                    Collectors.reducing(
                        0L,
                        Event::amountVnd,
                        Math::addExact)));

        long grandTotal = canonical.stream()
            .mapToLong(Event::amountVnd)
            .reduce(0L, Math::addExact);

        long sumBySku = amountBySku.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);

        // COUNT INVARIANT: moi delivery thuoc dung
        // mot nhanh phan loai theo contract demo.
        long classified = Math.addExact(
            Math.addExact(invalid, exactDuplicateRows),
            Math.addExact(
                Math.addExact(
                    superseded, conflictedUniquePayloads),
                canonical.size()));

        require(received == 15L
                && validInput.size() == 14
                && invalid == 1L
                && distinctDeliveries == 15L
                && distinctPayloads == 13L
                && exactDuplicateRows == 2L
                && superseded == 2L
                && conflictedUniquePayloads == 2L
                && conflictedIds.equals(List.of("O-06"))
                && canonical.size() == 8
                && classified == received,
            "CLASSIFICATION_RECONCILIATION_FAILED");

        require(
            amountBySku.equals(
                Map.of("BOOK", 510L, "PEN", 280L))
                && sumBySku == grandTotal
                && grandTotal == 790L,
            "AMOUNT_RECONCILIATION_FAILED");

        require(top3.equals(List.of(
                "O-03:160", "O-04:120", "O-05:120"))
                && pageSkip2Limit3.equals(List.of(
                    "O-05:120", "O-01:100", "O-02:90"))
                && top2BySku.equals(Map.of(
                    "BOOK", List.of(
                        "O-03:160", "O-05:120"),
                    "PEN", List.of(
                        "O-04:120", "O-02:90")))
                && allRanking.equals(List.of(
                    "O-03:160", "O-04:120",
                    "O-05:120", "O-01:100",
                    "O-02:90", "O-09:90",
                    "O-10:70", "O-07:40")),
            "RANKING_RECONCILIATION_FAILED");

        // Nguon du va aggregates chuan KHONG
        // dong nghia da duoc publish final:
        // O-06 chua phan giai conflict.
        require(!conflictedIds.isEmpty(),
            "EXPECTED_CONFLICT_MISSING");

        System.out.println("nextOffsets="
            + observedNextOffsets);
        System.out.printf(Locale.ROOT,
            "received=%d valid=%d invalid=%d"
                + " exactDuplicates=%d superseded=%d"
                + " conflictedPayloads=%d"
                + " conflictedOrders=%d canonical=%d%n",
            received, validInput.size(), invalid,
            exactDuplicateRows, superseded,
            conflictedUniquePayloads,
            conflictedIds.size(), canonical.size());
        System.out.printf(Locale.ROOT,
            "distinctDeliveries=%d"
                + " distinctPayloads=%d%n",
            distinctDeliveries, distinctPayloads);
        System.out.println("conflictedOrderIds="
            + conflictedIds);
        System.out.println("amountBySku=" + amountBySku);
        System.out.println("grandTotal=" + grandTotal);
        System.out.println("ranking=" + allRanking);
        System.out.println("top3=" + top3);
        System.out.println("pageSkip2Limit3="
            + pageSkip2Limit3);
        System.out.println("top2BySku=" + top2BySku);
        System.out.println(
            "qualityStatus=BLOCKED_PENDING_CONFLICT_RESOLUTION");
        System.out.println("reconciliation=PASS");
    }
}
~~~

### 11.2. Biên dịch và chạy

~~~bash
javac SortedDistinctLimitDemo.java
java SortedDistinctLimitDemo
~~~

### 11.3. Đầu ra kỳ vọng

~~~text
nextOffsets={P0=8, P1=7}
received=15 valid=14 invalid=1 exactDuplicates=2 superseded=2 conflictedPayloads=2 conflictedOrders=1 canonical=8
distinctDeliveries=15 distinctPayloads=13
conflictedOrderIds=[O-06]
amountBySku={BOOK=510, PEN=280}
grandTotal=790
ranking=[O-03:160, O-04:120, O-05:120, O-01:100, O-02:90, O-09:90, O-10:70, O-07:40]
top3=[O-03:160, O-04:120, O-05:120]
pageSkip2Limit3=[O-05:120, O-01:100, O-02:90]
top2BySku={BOOK=[O-03:160, O-05:120], PEN=[O-04:120, O-02:90]}
qualityStatus=BLOCKED_PENDING_CONFLICT_RESOLUTION
reconciliation=PASS
~~~

### 11.4. Vì sao báo `reconciliation=PASS` nhưng vẫn `BLOCKED`?

Hai điều cần phân biệt:

- `reconciliation=PASS` trong ví dụ nghĩa **toàn bộ 15 deliveries được phân loại**, tám canonical orders và giá trị xếp hạng của quần thể **không xung đột** khớp oracle; manifest demo P0/P1 cũng đầy đủ.
- `qualityStatus=BLOCKED_PENDING_CONFLICT_RESOLUTION` nghĩa **O-06 có cùng ID/version nhưng hai amount khác nhau**. Nếu báo cáo cuối phải phản ánh mọi order có thể hợp lệ, chưa biết nên ghi 200 hay 210 nên **không được publish final**.

Do đó `grandTotal=790` là **tổng tạm có chứng minh cho tập canonical không xung đột**, không phải doanh thu hoàn chỉnh được phê duyệt của toàn bộ batch.

Nếu policy cho phép **quarantine loại trừ** có audit/approval rõ, hệ thống có thể tạo phiên bản report phù hợp, nhưng phải gắn **quality metadata, excluded IDs, reason và sự chấp nhận nghiệp vụ**; không tự coi bỏ O-06 là chân lý của nguồn.

### 11.5. Vì sao không dùng `orders.distinct().limit(3)`?

Trong chương trình:

~~~java
long distinctDeliveries = input.stream()
    .distinct().count(); // 15

long distinctPayloads = input.stream()
    .map(Delivery::event)
    .distinct().count(); // 13
~~~

Hai con số khác nhau vì `Delivery` còn chứa source position. Và ngay cả **13 payload khác nhau** vẫn chưa phải tám canonical orders: trong 13 có invalid O-08, hai versions cũ O-02/O-03 và hai payload conflict O-06. Phải làm **validation + equality dedup + version/conflict policy** trước ranking/limit.

### 11.6. Grouping + collector không tự cung cấp exactly-once

Trong bộ dữ liệu in-memory, `groupingBy` và `distinct` tạo kết quả theo code. Khi chuyển sang stream từ broker:

- ID duplicate có thể xuất hiện **ở một batch tương lai**, không trong cùng List.
- Version cũ đến muộn sau version mới.
- Một worker crash sau khi ghi sink nhưng trước checkpoint, gây replay.
- Kho dedup phải có phạm vi, TTL và durability tương thích khả năng nguồn replay.
- Aggregates cần **retraction/update** khi version mới thay thế version cũ.
- Sink công bố snapshot/delta có version và idempotency riêng.

Java Stream API giải quyết **local transformation**, không phải toàn bộ giao thức khôi phục phân tán.

## 12. Global top-K khác top-K của từng nhóm

Một câu yêu cầu “top 3” có thể mang nhiều nghĩa:

- **Global top 3** của tất cả canonical orders.
- **Top 3 theo SKU**, tức mỗi SKU một danh sách ba phần tử.
- **Top 3 theo region trong ngày**, cần khóa `(region,day)`.
- **Top 3 trong mỗi cửa sổ event time**, cần window lifecycle và late-event policy.

Các bài toán này **không tương đương**.

### 12.1. Global top 3

~~~java
List<Event> globalTop3 = canonical.stream()
    .sorted(RANKING)
    .limit(3)
    .toList();
~~~

Theo dataset:

~~~text
O-03/BOOK/160
O-04/PEN/120
O-05/BOOK/120
~~~

Chỉ có **một danh sách** gồm ba order từ toàn quần thể canonical.

### 12.2. Top 2 trong từng SKU

~~~java
Map<String, List<Event>> bySku = canonical.stream()
    .collect(Collectors.groupingBy(
        Event::sku,
        TreeMap::new,
        Collectors.toList()));

Map<String, List<Event>> top2EachSku =
    bySku.entrySet().stream()
        .collect(Collectors.toMap(
            Map.Entry::getKey,
            entry -> entry.getValue().stream()
                .sorted(RANKING)
                .limit(2)
                .toList(),
            (a, b) -> {
                throw new IllegalStateException(
                    "DUPLICATE_SKU_ENTRY");
            },
            TreeMap::new));
~~~

Trong snippet này, `Event`, `canonical` và `RANKING` lấy từ class demo mục 11; đây là ví dụ trình bày một biến thể code. Kết quả:

~~~text
BOOK -> [O-03:160, O-05:120]
PEN  -> [O-04:120, O-02:90]
~~~

Số phần tử tối đa là **2 cho mỗi SKU**, không phải 2 cho toàn dataset. Nếu có 100.000 SKU, giữ mỗi nhóm hai phần tử vẫn có thể cần bộ nhớ lớn theo **số lượng key**.

### 12.3. Limit ở đâu thì giới hạn ở đó

Sai mục tiêu top-2 per SKU:

~~~java
canonical.stream()
    .sorted(RANKING)
    .limit(2)
    .collect(Collectors.groupingBy(Event::sku));
~~~

Đoạn này lấy **hai order lớn nhất toàn hệ** rồi mới chia nhóm. Nó không tạo được hai order lớn nhất **cho mọi SKU**.

Đúng:

~~~text
source canonical
   → groupingBy(SKU)
      → sort theo comparator trong từng group
      → limit(2) cho từng group
~~~

### 12.4. Cần xử lý groups rỗng

`groupingBy` chỉ tạo khóa cho SKU xuất hiện trong input. Nếu một SKU hợp lệ không có giao dịch, map kết quả có thể **không chứa khóa đó**.

Với báo cáo yêu cầu đủ danh mục SKU, hãy quyết định nên:

- Điền group rỗng `[]` từ danh mục chuẩn.
- Trả `NO_DATA`.
- Không xuất group đó.

Đừng coi thiếu key trong map là tổng 0 nếu hợp đồng không cho phép.

## 13. Top-K mà không sort cả tập: heap có giới hạn

`sorted(RANKING).limit(k)` là giải pháp **ngắn, dễ kiểm tra** cho tập đủ nhỏ. Nhưng global sorting của \(n\) phần tử thường có thời gian \(O(n\log n)\) và cần bộ nhớ đệm tỷ lệ theo \(n\).

Nếu **chỉ cần K phần tử lớn nhất**, một **min-heap/bounded priority queue** có thể giảm bộ nhớ ranking xuống \(O(k)\), chi phí thời gian \(O(n\log k)\) sau khi dữ liệu đã được canonical hóa.

### 13.1. Ý tưởng: phần tử kém nhất nằm ở đầu heap

Comparator `RANKING` sắp phần tử **tốt hơn trước**:

~~~text
Best: amount cao; tie thì orderId nhỏ
Worst: amount thấp; tie thì orderId lớn
~~~

Để giữ top-K, heap nên đặt **phần tử kém nhất đang giữ** tại `peek()` để khi có phần tử tốt hơn thì thay được nhanh.

Trong Java `PriorityQueue` dùng comparator của nó để đặt phần tử **nhỏ nhất theo comparator** tại đầu. Vì vậy nếu `RANKING.compare(best,worst)<0`, dùng `RANKING.reversed()` cho heap sẽ đặt **worst** ở đầu.

### 13.2. Java 17: top-K bounded heap

Đây là **phương án thay thế phần ranking** trong chương trình mục 11, không thay thế bước validate/dedup/conflict:

~~~java
static List<Event> topKHeap(
    Collection<Event> canonical,
    int k
) {
    if (k < 0) {
        throw new IllegalArgumentException(
            "K_MUST_BE_NON_NEGATIVE");
    }
    if (k == 0) {
        return List.of();
    }

    // Heap dat event kem nhat o dau.
    PriorityQueue<Event> worstFirst =
        new PriorityQueue<>(RANKING.reversed());

    for (Event event : canonical) {
        if (worstFirst.size() < k) {
            worstFirst.add(event);
        } else {
            Event worst = worstFirst.peek();
            if (RANKING.compare(event, worst) < 0) {
                worstFirst.remove();
                worstFirst.add(event);
            }
        }
    }

    // Chi sort K phan tu con lai de xuat theo rank.
    return worstFirst.stream()
        .sorted(RANKING)
        .toList();
}
~~~

Đặt method trong cùng class `SortedDistinctLimitDemo`, nơi có `Event` và `RANKING`. Kết quả kỳ vọng:

~~~java
List<String> heapTop3 = topKHeap(canonical, 3)
    .stream()
    .map(SortedDistinctLimitDemo::label)
    .toList();

// [O-03:160, O-04:120, O-05:120]
~~~

**Kiểm tra:** `heapTop3` phải bằng kết quả `canonical.stream().sorted(RANKING).limit(3)`. Nếu khác, phải kiểm comparator, điều kiện thay phần tử và tie-breaker.

### 13.3. Điều heap không giải quyết

Heap chỉ giảm bộ nhớ của **bài toán ranking top-K**. Nếu trước đó cần:

- Nhớ mọi `eventId/version` để dedup một batch.
- Phát hiện conflict ở bất kỳ version.
- Group mọi entity để chọn newest.
- Giữ pending joins hoặc window state.

thì bộ nhớ của bước canonicalization vẫn có thể tỷ lệ với số **unique keys/versions**. Không tuyên bố pipeline end-to-end dùng **O(k) RAM** chỉ vì phần top-K dùng heap.

### 13.4. Nếu cùng tie mà không có ID

Nếu comparator chỉ so amount, hai events 120 có thể được heap chọn không ổn định khi đầu vào đổi thứ tự. Với k=3, việc **ai được giữ tại biên** có thể thay đổi.

Để kết quả xác định:

- Dùng khóa tie-breaker có thể so sánh được và đủ phân biệt.
- Hoặc định nghĩa rõ hợp đồng “bao gồm mọi trường hợp đồng hạng”, lúc đó kết quả có thể **nhiều hơn k phần tử**.
- Không dùng thứ tự phần tử từ `HashMap` hay thời điểm thread tới như một tie-breaker ngầm định.

### 13.5. Top-K phân tán

Nếu mỗi partition có tập canonical độc lập **và** không có cùng business ID ở partition khác, có thể tính local top-K rồi merge top-K toàn cục theo comparator. Với comparator tổng có tie-breaker xác định, các phần tử ngoài local top-K không thể vượt qua tập global top-K trong cách chia phù hợp.

**Nhưng nếu exact duplicates, version updates hoặc conflicts có thể nằm trên nhiều partition**, phải **giải quyết identity xuyên partition** trước khi coi local ranking có nghĩa toàn cục. Nếu P0 giữ O-03/v1 còn P1 giữ O-03/v2, dùng hai local top-K rồi cộng/sắp có thể xếp cả hai versions như hai orders khác nhau.

Trong hệ phân tán, bước keyed shuffle/dedup/state theo `orderId` hoặc nguồn canonical đã hợp nhất thường phải xảy ra **trước ranking cuối**.

## 14. Chi phí của `sorted`, `distinct`, `skip`, `limit`

| Phép toán | Độ phức tạp điển hình | Trạng thái/chi phí chính | Cảnh báo |
| --- | --- | --- | --- |
| `filter` | O(n) khi duyệt tất cả | Thường O(1) theo phần tử | Không thay quality/quarantine policy |
| `map` | O(n) khi duyệt tất cả | Theo phép biến đổi | Side effects/overflow |
| `distinct` | Thường O(n) kỳ vọng với hashing thuận lợi | Có thể O(u) với u giá trị phân biệt | Cardinality lớn và equality |
| `sorted` | Thường O(n log n) | Thường O(n) bộ đệm | Vô hạn/heap lớn |
| `limit(k)` trên ordered, stateless upstream | Có thể dừng sớm | Rất ít nếu upstream không cần global state | Không nói lên source coverage |
| `skip(k)` | Phải bỏ qua k phần tử đầu (theo semantics) | Có thể tốn duyệt/buffer | Offset sâu, ordered parallel |
| `sorted → limit(k)` | Có thể phải xét/sort toàn n | Không tự biến thành O(k) RAM | Global top-K |
| Heap top-K | O(n log k) | O(k) **chỉ phần ranking** | Đòi comparator tổng, canonical trước |
| `groupingBy(key)` | Thường O(n) kỳ vọng | Theo số nhóm và downstream | Hot keys/cardinality |

Các con số là **phân tích thuật toán khái quát**, không phải benchmark hay cam kết của mọi JDK/source. Thực tế còn phụ thuộc boxing, comparator, GC, nguồn có kích thước biết trước, mode parallel và các tối ưu của Stream implementation.

### 14.1. Vì sao `sorted` dễ gây OOM trên nguồn lớn?

Một source có 10 triệu events và muốn top-10:

~~~java
source.stream()
    .sorted(RANKING)
    .limit(10)
    .toList();
~~~

trông chỉ tạo 10 kết quả, nhưng **để biết top 10 toàn tập**, `sorted` có thể cần giữ/cân nhắc rất nhiều events. Khi dữ liệu lớn, dùng heap, external sort, nguồn DB đã có index và `ORDER BY`, hoặc engine hỗ trợ spill/state backend phù hợp.

### 14.2. Vì sao `distinct` không có bộ nhớ cố định?

Nếu toàn bộ n events đều khác nhau, `distinct()` có thể phải nhớ **n giá trị** để kiểm phần tử tương lai có trùng không. Trong dữ liệu liên tục vô hạn, giữ tất cả ID mãi có thể không khả thi.

TTL và Bloom filter có thể giảm chi phí theo các bảo đảm khác nhau, nhưng cần biết:

- Bloom filter có **false positives**, có thể loại nhầm event mới.
- TTL ngắn hơn khả năng replay làm duplicate cũ bị coi là mới.
- Dedup theo window/entity version có thể cho phép cleanup đúng sau FINAL/retention, nhưng điều đó phải thuộc hợp đồng.

Không đưa Bloom filter vào pipeline tiền/tồn kho yêu cầu chính xác tuyệt đối mà không xử lý false-positive policy.

### 14.3. Offset pagination so với keyset pagination

`skip(1_000_000).limit(50)` có thể cần duyệt/bỏ qua rất nhiều phần tử đã sorted. Nếu đọc từ database có index và sort key ổn định, keyset cursor:

~~~text
WHERE (amountVnd, orderId) sau lastSeenSortKey
ORDER BY amount DESC, orderId ASC
LIMIT 50
~~~

thường tránh chi phí duyệt sâu kiểu offset, nhưng cần viết **điều kiện bất đẳng thức đúng với thứ tự pha trộn DESC/ASC** và giữ snapshot. Dòng SQL trên là **pseudocode ý tưởng**, không phải cú pháp portable cho mọi DB.

### 14.4. `limit` không giới hạn thời gian nếu có upstream tốn kém

~~~java
source.stream()
    .sorted(RANKING)
    .limit(1)
    .findFirst();
~~~

Chỉ cần một kết quả cuối, nhưng trước đó `sorted` vẫn đòi biết phần tử lớn nhất trong toàn quần thể. Khi chỉ cần **max**, terminal `max(RANKING.reversed())` hoặc `min(RANKING)` tương ứng với hướng comparator có thể tránh sort toàn bộ; luôn kiểm quan hệ comparator để chọn đúng best.

Với `RANKING` định nghĩa **best trước** (compare tốt hơn < 0), `min(RANKING)` trả best:

~~~java
Event best = canonical.stream()
    .min(RANKING)
    .orElseThrow();
// O-03 / BOOK / 160 / v2
~~~

Đó là ví dụ chọn **top 1** mà không cần sort cả tập. Nếu dữ liệu quá lớn để materialize, còn phải thiết kế trước cách đọc/gộp canonical state.

## 15. Ordered, unordered và parallel Stream

Chuyển từ `.stream()` sang `.parallelStream()` có thể thay đổi cách chia công việc, thứ tự thực thi lambda và chi phí đồng bộ. Java vẫn có những bảo đảm về **encounter order** của các thao tác được định nghĩa cho ordered streams, nhưng **không thể suy tất cả side effect xảy ra theo thứ tự**.

### 15.1. `sorted` với parallel

~~~java
List<Integer> values = List.of(9, 2, 7, 1, 5);

List<Integer> ordered = values.parallelStream()
    .sorted()
    .toList(); // [1,2,5,7,9]
~~~

Với ordered Stream và comparator hợp lệ, kết quả `sorted().toList()` vẫn có thứ tự được mô tả, dù các phần tử được xử lý trên những thread khác nhau.

Nhưng nếu lambda trong pipeline ghi log, cập nhật global counter hoặc gửi HTTP:

~~~java
values.parallelStream()
    .map(n -> {
        // Không được giả định log này xuất theo n tăng dần.
        System.out.println("processing " + n);
        return n;
    })
    .sorted()
    .toList();
~~~

Không có nghĩa các dòng `processing ...` sẽ theo thứ tự kết quả đã sort. Output ordering và **thứ tự thời điểm side effect** là hai khía cạnh khác nhau.

### 15.2. `distinct` trên ordered parallel có thể đắt

Với ordered Stream, `distinct()` phải bảo vệ đại diện **gặp đầu tiên** của mỗi nhóm bằng nhau. Ràng buộc này có thể gây buffering/synchronization khi chạy song song.

Nếu mọi phần tử được xem như tập hợp **không có thứ tự nghiệp vụ**, đôi khi:

~~~java
List<Integer> unique = values.parallelStream()
    .unordered()
    .distinct()
    .toList();
~~~

có thể giảm chi phí trong vài trường hợp. Nhưng **đừng dựa vào thứ tự kết quả** trong cách viết này; nếu cần xuất ổn định, sort với comparator cuối cùng.

### 15.3. Parallel limit trên ordered Stream

~~~java
List<Integer> firstTen = IntStream.range(0, 1_000_000)
    .parallel()
    .limit(10)
    .boxed()
    .toList();
// [0,1,2,3,4,5,6,7,8,9]
~~~

Do `IntStream.range` ordered, `limit(10)` phải giữ **10 phần tử đầu trong encounter order**. Đảm bảo này có thể có chi phí cao hơn khi nhiều task parallel xử lý các slice khác nhau.

Không tự thêm `.unordered()` để tối ưu nếu mười phần tử đầu **có ý nghĩa nghiệp vụ**.

### 15.4. Side effects và stateful predicates

Tránh:

~~~java
Set<String> seenIds = new HashSet<>();

// Không an toàn trên parallel, còn sai semantics
// khi version cao hơn xuất hiện sau.
// input.parallelStream()
//     .filter(d -> seenIds.add(d.event().orderId()))
//     .limit(10)
//     .toList();
~~~

Kể cả đổi `HashSet` thành concurrent set, việc lấy **bản đầu tiên do thread nào đến trước** vẫn không đáp ứng chính sách chọn **highest version rồi kiểm conflict** của bài.

### 15.5. Có nên parallel toàn bộ pipeline demo?

Pipeline demo gồm:

~~~text
validation → groupingBy(ID) → distinct payloads
→ same-version conflict check → max version
→ sorted ranking → limit/topK → report
~~~

Một số stage có thể phân chia song song **nếu có associativity và khóa grouping đúng**; nhưng không nên thay mọi `.stream()` thành `.parallelStream()` chỉ vì source có 15 bản ghi. Overhead có thể vượt lợi ích, đồng thời thay đổi encounter order có thể bộc lộ các điểm phụ thuộc trạng thái không mong muốn.

Muốn thử parallel:

1. Giữ một **oracle tuần tự** trên cùng source snapshot.
2. Không dùng mutable shared maps ngoài collector.
3. Đảm bảo grouped conflict detection không bỏ khác biệt cùng version.
4. Gộp partial counts/totals bằng toán tử có identity, associative và kiểm overflow.
5. Dùng **comparator tổng xác định** cho ranking.
6. So bằng nội dung canonical, top-K, per-SKU totals, counts và source coverage.
7. Benchmark CPU, allocations, GC và end-to-end latency trước khi quyết định.

## 16. Sắp xếp và loại trùng trong batch, micro-batch, streaming

| Bối cảnh | Sắp xếp và giới hạn | Trùng lặp | Ranh giới cần quản lý |
| --- | --- | --- | --- |
| **Batch hữu hạn** | Global sort/top-K trên manifest đã chốt | Có thể group tất cả theo ID/version | Input snapshot, memory, quality, output commit |
| **Micro-batch** | Top-K trong từng epoch hoặc snapshot tích lũy | Duplicate có thể nằm ở epoch khác | Epoch source offsets, keyed state, replay |
| **Streaming liên tục** | Top-K materialized state theo key/window/revision | Cần dedup state lâu dài và TTL | Event time, watermark, late policy, checkpoint |
| **Phân tán** | Local sort/top-K rồi merge có điều kiện | ID/version có thể nằm trên nhiều worker | Shuffle/key ownership, fencing, stable comparator |

### 16.1. Batch: sort có nghĩa khi tập đã chốt

Nếu nguồn đã được chuẩn hóa và manifest ghi rõ đủ các partition, có thể:

~~~text
Read all expected partitions
 → Validate & classify
 → Resolve duplicates/versions/conflicts
 → Freeze canonical snapshot
 → sorted(RANKING).limit(3)
 → Verify & versioned publish
~~~

Nếu thiếu partition nhưng job vẫn gọi `sorted().limit(3)`, kết quả có thể **trông hợp lý** dù top thật sự chứa order từ partition chưa đọc.

Một tổng số theo SKU đúng với **tập đang có** không thay chứng minh **tập nguồn đã đủ**.

### 16.2. Micro-batch: top-K của epoch không phải top-K toàn thời gian

Ví dụ:

~~~text
Epoch 41 top-2: [O-A:200, O-B:180]
Epoch 42 top-2: [O-C:250, O-D:220]
~~~

Top 2 tích lũy theo snapshot có thể là **O-C:250, O-D:220**, nhưng nếu có version updates/retractions, không được đơn giản cộng hai danh sách rồi giữ K mà không biết các ID đã bị thay thế.

Một báo cáo cần **top-K toàn bộ trạng thái hiện thời** phải giữ trạng thái của các order đang hợp lệ, loại những bản cũ và áp dụng updates. `sorted().limit(K)` trên **chỉ epoch mới** trả **top-K của epoch**, không phải của toàn bộ lịch sử.

### 16.3. Streaming: top-K theo event time window

Giả sử một cửa sổ `[10:00,10:05)` cho phép late events 2 phút:

~~~text
W=10:05 → phát rank revision 1 (ON_TIME)
W=10:06 → late event mới hoặc correction hợp lệ
          có thể đổi rank; phát revision 2
W=10:07 → FINAL theo chính sách minh họa
~~~

Ở đây:

- `eventTime` quyết định bản ghi thuộc window nào.
- `watermark`/allowed lateness quyết định khi nào có thể chốt/tái xuất.
- `eventId/version` quyết định duplicate/update/conflict.
- `revision` của bảng xếp hạng quyết định sink upsert/retraction.

Nếu trước đó rank là `[A,B,C]` nhưng late event X có số tiền lớn hơn A, output mới phải cập nhật thành `[X,A,B]` theo **revision**, không append danh sách mới như một bảng xếp hạng độc lập rồi cộng hai kết quả.

**Stream API không có built-in watermark/checkpoint/revision semantics** chỉ vì có `.sorted()` và `.limit(3)`; chúng cần framework/state/protocol tương ứng.

### 16.4. Phân tán: identity trước ranking

P0 có O-03/v1=150, P1 có O-03/v2=160. Nếu hai worker độc lập tạo local top-3 và fan-in chỉ sort, output có thể chứa **cả hai phiên bản của cùng order**.

Các hướng triển khai:

- Partition/shuffle theo `orderId` để một owner canonical hóa entity.
- Dùng state store có version/conflict checks nhất quán.
- Chỉ gửi **một canonical record** mỗi ID tới bước ranking.
- Nếu local top-K đã tính trước dedup, phải chứng minh không bỏ mất candidate cần thiết; thường cần thay thứ tự hoặc giữ thêm state.

**Không thể suy global correctness chỉ từ các local top-K list** khi khóa nghiệp vụ còn phân tán và có updates/cross-partition duplicates.

### 16.5. Tái phân hoạch/rebalance

Nếu keyed state chuyển từ worker cũ sang worker mới, cần chuyển:

- Version mới nhất của từng order.
- Conflict/pending/invalid handling và dedup history còn hiệu lực.
- Window/rank state và output revisions.
- Source progress/checkpoint và ownership epoch.
- Fencing để output cũ không ghi đè snapshot mới.

Một `HashSet` local trong lambda của worker cũ không phải trạng thái có thể khôi phục trong một hệ phân tán.

## 17. Stream API, nguồn dữ liệu và bảo đảm kết quả

### 17.1. Đừng dùng `limit` làm biên checkpoint

~~~java
List<Event> top10 = source.stream()
    .sorted(RANKING)
    .limit(10)
    .toList();
~~~

10 là **số kết quả xếp hạng**, không phải offset an toàn của source. Nếu có hàng triệu input, một nguồn phải được đọc/đối soát đầy đủ trước khi báo top-10 là kết quả cuối của batch.

Ở streaming, có thể duy trì top-K state theo incremental updates, nhưng checkpoint vẫn phải gắn **source positions, keyed state, dedup, windows và output revisions** theo một mốc nhất quán.

### 17.2. Duplicate input khác duplicate output

- **Duplicate input:** O-01/v1 được giao hai lần ở P0/P1, cần giữ đúng một payload canonical trong tính toán.
- **Duplicate output:** Sink nhận cùng report V1 hai lần do mất ACK; cần idempotency theo `(runId,reportVersion,destination)`.

`Stream.distinct()` trong JVM chỉ giải quyết equality trên **một lượt traversal**, không tự chống **gửi trùng report** sang database, object storage hay API.

### 17.3. Replay sau crash

Giả sử worker tính xong top-3, gửi sink rồi crash trước source ACK:

~~~text
Input có thể replay từ checkpoint cũ
Report top-3 V1 có thể đã được ghi vào sink
Crash → phát lại nguồn → tính lại V1
~~~

Nếu báo cáo đã được publish bằng **upsert/idempotency key ổn định**, retry cùng V1 và cùng nội dung phải không tạo tác động mới. Nếu sink dùng append không có key, báo cáo có thể bị ghi trùng.

Nếu rules/schema thay đổi giữa hai lượt tính lại, cùng report V1 có thể cho payload khác nhau; cần **version/rules compatibility** và conflict check, không ghi đè âm thầm.

### 17.4. Checkpoint và dedup retention

Một số hệ chỉ giữ ID đã thấy trong một khoảng thời gian. Nếu source có thể replay event cũ hơn retention, sự kiện ấy có thể được tính như mới.

Chính sách phải mô tả:

- Scope của event ID và version.
- Replay/late horizon ảnh hưởng output.
- Khi nào có thể cleanup dedup state.
- Sink idempotency horizon.
- Kế hoạch đối soát và backfill nếu nguồn cần sửa lịch sử.

Với tiền/tồn kho, không chấp nhận silently dropping/duplicating events chỉ để giảm bộ nhớ.

### 17.5. Lỗi dữ liệu và công bố final

Trong dataset, O-06 có same-version conflict. Chương trình đã phân loại toàn bộ 15 deliveries, nhưng **chưa có bằng chứng** rằng 200 hay 210 là amount đúng.

Hệ thống phải:

1. Giữ cả hai payload conflict trong quarantine/audit nếu policy yêu cầu.
2. Xác minh nguồn có thẩm quyền hoặc quyết định nghiệp vụ.
3. Có thể phát diagnostic preview **không được gọi final**.
4. Sau khi conflict được giải quyết, tạo canonical snapshot và **output version** mới/được phê duyệt.
5. Công bố idempotent, kiểm source coverage và sink commit.

**Không âm thầm lấy `.max(Comparator.comparingLong(amount))` cho nhóm conflict**: đó là một chính sách lựa chọn dữ liệu không có cơ sở.

## 18. Kiểm thử sắp xếp, khử trùng lặp và giới hạn kết quả

Một pipeline chạy hết và in ra ba dòng **chưa chứng minh** rằng nó đã chọn đúng top-3 của toàn dữ liệu. Bộ kiểm thử cần bao trùm **comparator, equality, phiên bản, conflict, thứ tự toán tử, source coverage và giới hạn bộ nhớ**.

### 18.1. Bảng test chức năng tối thiểu

| Test | Input | Kết quả cần có |
| --- | --- | --- |
| Empty source | `[]` | Ranking rỗng, top-K rỗng, không tự báo có dữ liệu |
| Một phần tử | `[A:10]` | `limit(3)` vẫn chỉ một phần tử |
| K=0 | `[A:10,B:20]` | List rỗng |
| K âm | `limit(-1)` | `IllegalArgumentException` |
| Amount bằng nhau | `A:100,B:100` | ID A trước B theo comparator |
| Amount cực lớn | Gần `Long.MAX_VALUE` | Comparator không lấy hiệu số gây tràn |
| Exact duplicate | Hai Event giống cả ID,version,payload | Chỉ một unique payload |
| Cross-partition duplicate | Cùng Event, offset khác | Không dùng `Delivery.distinct()` làm business dedup |
| New version | `O-03/v1=150`, `v2=160` | Chọn v2, v1 superseded |
| Same-version conflict | `O-06/v1=200` và `=210` | Quarantine/blocked, không chọn tùy tiện |
| Invalid | Amount không dương | Tách invalid, không vào ranking |
| Input xáo trộn xuyên partition | Giữ prefix mỗi partition hợp lệ | Canonical/rank giống nhau |
| Missing partition | P1 không đọc đủ | Manifest/coverage fail |
| `distinct().limit(3)` | `[A,A,B,C]` | `[A,B,C]` |
| `limit(3).distinct()` | `[A,A,B,C]` | `[A,B]` |
| `sorted().limit(2)` | `[10,80,20,90]` | `[90,80]` |
| `limit(2).sorted()` | `[10,80,20,90]` | `[80,10]` |
| Page offset | Bảng rank 8 phần tử, skip2/limit3 | O-05,O-01,O-02 |
| Global vs per-SKU | BOOK/PEN trong dataset | Top-3 global khác top-2 mỗi SKU |
| Heap vs sorted | Mọi K từ 0 đến N+2 | Cùng thứ tự và nội dung top-K |
| Parallel mode | Cùng source snapshot | Result business bằng oracle tuần tự khi hợp đồng cho phép |
| Source mutation | `ArrayList` thay đổi trong lúc duyệt | Thiết kế chặn/không dựa vào kết quả bất định |
| Stream reused | Dùng object Stream sau terminal | Không thiết kế dựa vào reuse |
| Sink retry | Publish V1 hai lần | Idempotency, không thêm business effect |

### 18.2. Test comparator bằng quan hệ thứ tự

Với ba phần tử A, B, C, có thể kiểm:

~~~java
Comparator<Event> rank = RANKING;

Event a = new Event("A", "BOOK", 120, 1);
Event b = new Event("B", "PEN", 120, 1);
Event c = new Event("C", "PEN", 90, 1);

require(rank.compare(a, b) < 0, "TIE_BREAK_FAILED");
require(rank.compare(b, c) < 0, "AMOUNT_ORDER_FAILED");
require(rank.compare(a, c) < 0, "TRANSITIVITY_FAILED");
~~~

Đoạn code dùng `Event`, `RANKING`, `require` của class demo. Đây là **ba kiểm tra ví dụ**, không thay thế property-based test trên nhiều bộ input.

Nếu amount có cả âm/overflow, test riêng logic validate và không dùng comparator `a.amount - b.amount` (phép trừ `long` có thể tràn).

### 18.3. Metamorphic tests

Từ một snapshot canonical không có conflict:

1. **Hoán vị thứ tự các delivery giữa P0/P1** nhưng giữ sequence trong từng partition và cùng payload/version: tập canonical và rank phải như nhau.
2. **Thêm exact duplicate delivery** với source position mới hợp lệ: số `received` và `exactDuplicates` tăng, **grandTotal và ranking không đổi**.
3. **Thêm version mới hơn của một order**: phiên bản cũ superseded, tổng theo SKU điều chỉnh đúng.
4. **Thêm cùng-version payload khác**: nhóm chuyển sang conflict, quality gate fail-closed; không tự chọn giá trị cao hơn.
5. **Đổi K:** kết quả `topK` là prefix của full ranking, không đổi tương quan các phần tử đã chọn.
6. **Đổi implementation List** với encounter order tương đương: comparator và ranking deterministic không đổi.
7. **Đổi số worker** khi pipeline được triển khai an toàn: kết quả canonical/rank không đổi.

**Không hoán vị thứ tự phiên bản rồi dùng logic first-wins** và kết luận test thành công; đó là một hợp đồng khác, phụ thuộc encounter order.

### 18.4. Bất biến số đếm

Với dataset mô phỏng:

\[
15=
1_{\mathrm{invalid}}+
2_{\mathrm{duplicates}}+
2_{\mathrm{superseded}}+
2_{\mathrm{conflictPayloads}}+
8_{\mathrm{canonical}}
\]

và:

\[
790=510_{\mathrm{BOOK}}+280_{\mathrm{PEN}}
\]

Ngoài ra:

\[
|top3|\le3,\qquad
|pageSkip2Limit3|\le3
\]

**Nhưng** bản báo cáo có thể vẫn sai nếu source thiếu một partition hoặc event trong partition chưa đến: các phương trình trên chỉ chứng minh **kết quả nội bộ nhất quán với tập đã đọc**, chưa chứng minh tập nguồn hoàn chỉnh.

### 18.5. Oracle độc lập cho top-K

Một bài kiểm thử có thể đối chiếu với phép sắp toàn tập trên một danh sách canonical nhỏ:

~~~java
List<Event> oracle = new ArrayList<>(canonical);
oracle.sort(RANKING);

List<Event> expectedTop3 = oracle.stream()
    .limit(3).toList();

List<Event> heapTop3 = topKHeap(canonical, 3);

require(heapTop3.equals(expectedTop3),
    "HEAP_TOP_K_DIFFERENT_FROM_SORT");
~~~

Đây là mẫu test sau khi chèn method `topKHeap` của mục 13 vào cùng class. Bộ test cần chạy trên **nhiều dữ liệu ngẫu nhiên nhưng có seed cố định**, bao gồm nhiều tie và K lớn hơn n, chứ không chỉ dataset demo.

### 18.6. Kiểm thử nguồn rỗng và null

`List.of()` tạo danh sách rỗng hợp lệ:

~~~java
List<Integer> empty = List.of();
List<Integer> sorted = empty.stream()
    .sorted().limit(10).toList();
// []
~~~

Trong khi `List.of(null)` ném lỗi khi tạo nguồn, và `Stream.of((String)null)` có thể chứa một phần tử null cần policy. Nếu chọn `.sorted()` với natural order mà có null, có thể xảy ra `NullPointerException`; cần validation hoặc comparator `nullsFirst/nullsLast` **theo hợp đồng**.

### 18.7. Kiểm thử khi source vô hạn

~~~java
List<Integer> firstFive = Stream.iterate(0, n -> n + 1)
    .limit(5)
    .toList(); // [0,1,2,3,4]
~~~

Trên nguồn vô hạn, gọi `.sorted().limit(5).toList()` **không thể xác định global smallest five theo cách này** nếu không có giả định/bound về dữ liệu và thuật toán; phép `sorted` cần một toàn tập hữu hạn để hoàn tất.

Không dùng global `.distinct()` trên source vô hạn rồi mặc định memory bounded. Đây là lúc cần window, TTL, state backend, pagination/batch boundaries hoặc thuật toán được thiết kế cho stream.

## 19. Quan sát tài nguyên và kết quả trên hệ đang chạy

| Chỉ số/thuộc tính | Cần theo dõi vì sao |
| --- | --- |
| `input_delivery_count` | Số delivery thực sự nhận trong manifest |
| `invalid_count` | Số lỗi format/business validation |
| `exact_duplicate_count` | Bao nhiêu delivery payload trùng |
| `superseded_version_count` | Số version cũ bị thay |
| `conflicted_entity_count` | Số ID có same-version conflict |
| `conflicted_payload_count` | Bao nhiêu unique payload đang bị cách ly |
| `canonical_entity_count` | Số ID được chọn sau hợp nhất |
| `ranked_result_count` | Bao nhiêu phần tử trong tập canonical được xếp |
| `top_k_requested` / `top_k_returned` | Phát hiện thiếu phần tử do tập nhỏ hoặc filter bất thường |
| `group_key_cardinality` | Số SKU/region/entity groups |
| `dedup_state_bytes` | Dung lượng giữ fingerprint/ID |
| `sort_buffer_bytes` | Áp lực bộ nhớ của sort |
| `spill_bytes` (nếu engine hỗ trợ) | Dung lượng spill ra đĩa |
| `ranking_duration_seconds` | Chi phí sort/heap/top-K |
| `source_partition_lag` | Có nguồn nào chưa được xử lý hết? |
| `checkpoint_age_seconds` | State/dedup có điểm phục hồi gần không? |
| `output_revision_skew` | Các sink đang hiển thị cùng version chưa? |
| `reconciliation_mismatch_total` | Kết quả lệch oracle/manifest |

### 19.1. Không trộn metric count của hai cấp

`received` là **delivery count**, còn `canonical` là **distinct business ID count sau version/conflict policy**. Chúng khác nhau có chủ ý.

Trong ví dụ:

~~~text
received=15
unique valid payloads=12
canonical entities=8
top-K returned=3
~~~

Đừng lấy `top-K returned / received` làm tỷ lệ hợp lệ, vì top-K là **giới hạn hiển thị** chứ không phải kết quả chất lượng nguồn. Muốn tỷ lệ invalid, dùng `invalid/received` sau khi rõ scope.

### 19.2. Đo memory thay vì suy đoán từ code ngắn

Hai pipeline một dòng:

~~~java
source.stream().distinct().sorted().toList();
source.stream().sorted().limit(10).toList();
~~~

đều có thể tốn nhiều RAM, tùy cardinality/source size và implementation. Nên đo heap used, allocation, GC, thời gian sorting, số unique IDs và kích thước buffers. Không kết luận `limit(10)` nghĩa heap luôn có tối đa 10 phần tử.

### 19.3. Giới hạn nhãn metrics

Không dùng hàng triệu `eventId`, `orderId`, email, payload hoặc partition offset cụ thể làm nhãn metric. Thay bằng `stage`, `resultType`, `sku`, `partition` khi cardinality có thể kiểm soát, và lưu chi tiết conflict ở audit/quarantine có phân quyền.

### 19.4. Cảnh báo vận hành

- Tăng đột biến same-version conflicts.
- Exact duplicates tăng bất thường theo source version.
- Canonical size giảm mạnh sau nâng cấp quy tắc valid.
- Source checkpoint không tiến nhưng ranking job vẫn trả output.
- Ranking memory vượt budget hoặc sort duration tăng bất thường.
- Sink ghi một report version cũ sau version mới.
- Window late correction làm top-K thay đổi nhưng downstream không nhận revision mới.

Một cảnh báo nên nói rõ **stage, quần thể dữ liệu, source snapshot, rules version và loại sai lệch**, không chỉ “Java Stream slow”.

## 20. Runbook: top-K sai, trùng ID hoặc ranking chậm

### 20.1. Khi top-K khác kết quả kỳ vọng

1. Xác định source snapshot và **quần thể thật sự được rank**: raw deliveries, valid records hay canonical entities?
2. Kiểm `filter`, `distinct`, version policy, conflict quarantine và source coverage.
3. Xem `limit` nằm **trước hay sau** `sorted`, `filter`, `distinct`.
4. Kiểm comparator theo `amount DESC, ID ASC`, nhất là trường hợp amount bằng nhau.
5. Nếu dữ liệu từ `HashSet`/unordered stream, kiểm có đang ngầm phụ thuộc encounter order không.
6. So full ranking trên một dataset nhỏ với đáp án tính tay, rồi so top-K là **prefix** của ranking.
7. Nếu dùng heap, so với full-sort oracle trên cùng canonical input.
8. Chỉ sau khi chứng minh ranking logic đúng mới tối ưu thuật toán.

### 20.2. Khi số record giảm bất thường sau `distinct`

1. Xem `distinct` đang chạy trên **kiểu nào**: `Delivery`, `Event`, `String tag` hay một DTO mutable.
2. Kiểm `equals/hashCode` của kiểu phần tử.
3. Tách `exactDuplicate` và `sameID/differentVersion` thành hai chỉ số riêng.
4. Phát hiện same-ID/same-version conflict, **không** tự chọn latest arrival.
5. Nếu đang dùng `TreeSet`, kiểm comparator có `compare(a,b)==0` cho hai business IDs khác nhau không.
6. So counts: `received`, `invalid`, `exactDuplicates`, `superseded`, `conflictedPayloads`, `canonical`.
7. Nếu source stream dài hơn một batch, kiểm dedup TTL/checkpoint và replay horizon.

### 20.3. Khi `.sorted().limit(k)` gây áp lực RAM

1. Đo n, số unique keys, sort duration, heap, allocation và GC.
2. Kiểm có vô tình `.toList()` materialize toàn bộ nguồn trước khi sort không.
3. Nếu chỉ cần top-K, cân nhắc bounded heap và đo O(k) ranking memory.
4. Nếu cần full sorted list, chọn external sort hoặc backend có khả năng spill/index.
5. Với partitioned input, cân nhắc local top-K **sau khi đã bảo đảm canonical identity**.
6. Đừng bỏ dedup/conflict validation để chạy nhanh hơn.
7. Kiểm limit có làm mất nhiệm vụ phân loại nguồn/quarantine hoặc completion barrier không.

### 20.4. Khi phân trang lặp/mất phần tử

1. Xác nhận comparator có **total ordering key** đủ phân biệt.
2. Kiểm các trang dùng **cùng source snapshot/version**.
3. Kiểm `skip`/`limit` có được áp sau cùng một pipeline validate/dedup/sort không.
4. Nếu dữ liệu thay đổi liên tục, cân nhắc cursor/keyset pagination.
5. Không dùng `HashSet` iteration order hoặc wall-clock arrival làm thứ tự ổn định.
6. Kiểm khi một bản order đổi version/amount giữa lần xem trang 1 và 2.

### 20.5. Khi có version conflict

1. Đánh dấu ID/conflict group và lưu hai payload có provenance.
2. Không công bố final nếu nghiệp vụ yêu cầu phân giải tất cả conflict.
3. Kiểm nguồn authoritative, version semantics và lịch sử CDC/replay.
4. Nếu quyết định correction, tạo **state/output revision** theo hợp đồng.
5. Kiểm sink upsert/transaction/idempotency, tránh ghi đè bản mới bằng retry cũ.
6. Đối soát lại aggregate, ranking, top-K, per-key counts và quality status.

### 20.6. Khi đổi sang parallel Stream

1. Giữ một baseline tuần tự và snapshot input cố định.
2. Không dùng stateful `filter` để dedup.
3. Kiểm ordered requirements và `findAny/limit/skip/distinct`.
4. Xác minh collector/combiner và tính associative của phép gộp.
5. Kiểm nguồn/sink không bị truy cập không thread-safe.
6. Benchmark đầy đủ throughput, memory, GC, latency và error rate.

**Dừng và giữ bằng chứng** tốt hơn việc tạo một top-K có vẻ hợp lý nhưng sai trạng thái nguồn/canonicalization.

## 21. Những ngộ nhận dễ gặp

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “`sorted()` luôn sắp số tiền đúng.” | String/number/comparator khác nhau | Parse đúng kiểu, dùng comparator theo business key |
| “`sorted()` tự loại trùng.” | Sorting chỉ đổi thứ tự | Muốn dedup phải có equality/identity policy |
| “`distinct()` hiểu `orderId`.” | Nó so `equals` của phần tử | Map sang cấp payload hoặc group theo business ID |
| “Hai delivery khác offset chắc là hai giao dịch.” | Một event có thể replay/cross-partition | Offset là vị trí nhận, ID là danh tính logic |
| “Same ID luôn giữ bản đầu.” | Có thể có version mới | Chọn theo version/authority và xử lý conflict |
| “Same-version payload khác thì lấy bản tiền cao.” | Không có căn cứ dữ liệu đúng | Fail-closed/quarantine hoặc source priority đã định nghĩa |
| “`distinct` sau sort tự giữ version cao nhất.” | Different versions không `equals` | Group và `max(version)` sau kiểm conflict |
| “`TreeSet` và Stream.distinct là một.” | TreeSet dùng comparator, distinct dùng equality | Tách rõ comparator/order và identity |
| “Comparator `(a,b)->a.amount-b.amount` an toàn.” | Tràn số làm sai compare | `comparingLong`/`Long.compare` |
| “`reversed().thenComparing(id)` và `thenComparing(id).reversed()` giống nhau.” | Cái sau đảo cả tie-breaker | Kiểm thứ tự khóa chính/phụ |
| “Stable sort làm kết quả luôn deterministic.” | Encounter order nguồn có thể thay đổi | Comparator đủ tie-breaker hoặc snapshot order chốt |
| “`limit(3).sorted()` là global top 3.” | Chỉ sort ba phần tử đầu | `sorted().limit(3)` trên canonical toàn tập |
| “`distinct().limit(3)` bằng `limit(3).distinct()`.” | Giới hạn ở các quần thể khác nhau | Xác định cần ba unique hay unique của ba delivery |
| “`takeWhile` giống `filter`.” | Prefix khác lọc toàn tập | Dùng đúng mục tiêu theo ordered input |
| “`skip` có thể dùng cho pagination bất chấp nguồn đổi.” | Thêm bản mới làm dịch vị trí | Snapshot + total order hoặc keyset |
| “`limit(10)` bảo đảm chỉ đọc 10 record.” | Filter/sort upstream có thể duyệt toàn nguồn | Phân biệt output size và source work |
| “`sorted().limit(10)` dùng O(10) RAM.” | Sort có thể buffer phần lớn n | Heap top-K hoặc external sort nếu cần |
| “Heap top-K làm toàn pipeline dùng O(K).” | Dedup/version state vẫn có cardinality lớn | Đánh giá chi phí từng stage |
| “`distinct` trên stream vô hạn an toàn bộ nhớ.” | State đã thấy có thể tăng mãi | Dedup state/window/TTL theo horizon |
| “`parallelStream` luôn nhanh hơn và kết quả vẫn vậy.” | State/order/overhead và side effects | Benchmark, oracle và ràng buộc collector |
| “Top-K local từ từng worker luôn gộp được.” | Cross-partition version/conflict còn tồn tại | Canonical hóa identity toàn cục trước |
| “Top-K đúng là batch đã xử lý đủ nguồn.” | Có thể thiếu partition/manifest | Đối soát coverage riêng |
| “Đã sort rồi có thể ACK broker.” | Sorting không gắn source safe progress | Checkpoint + source/sink protocol |
| “`reconciliation=PASS` nghĩa publish final.” | Có thể còn conflict phải giải quyết | Phân biệt internal invariant và quality gate |
| “Java Stream chính là streaming engine.” | Không có watermark/checkpoint sẵn | Xử lý liên tục cần state/recovery/window semantics |

## 22. Tình huống tự thực hành

### 22.1. Hai bản bằng điểm nhưng khác ID

~~~text
Event A: score=95
Event B: score=95
Event C: score=90
~~~

**Yêu cầu:** Lấy top 2 theo score giảm dần, ID tăng dần. Nếu encounter order B,A,C thì top 2 phải là gì?

**Gợi ý:** `[A:95, B:95]`. Comparator phải có `thenComparing(ID)`, không chọn thứ tự theo arrival.

### 22.2. Giới hạn trước và sau distinct

~~~text
input=[A,A,B,C,D]
~~~

**Yêu cầu:** So `distinct().limit(3)` với `limit(3).distinct()`.

**Gợi ý:** `[A,B,C]` so với `[A,B]`.

### 22.3. Chọn bản mới nhất

~~~text
O1/v1 amount=100
O1/v2 amount=130
O2/v1 amount=120
~~~

**Yêu cầu:** Tạo snapshot doanh thu hiện tại, có được cộng 100+130+120 không?

**Gợi ý:** Không, với mô hình **snapshot cập nhật theo entity** phải chọn O1/v2=130 và O2/v1=120, tổng 250. Với event **delta** thì semantics khác và không áp dụng quy tắc này.

### 22.4. Xung đột cùng version

~~~text
O1/v2 amount=130
O1/v2 amount=135
~~~

**Yêu cầu:** Làm sao quyết định bản đúng?

**Gợi ý:** Không thể từ amount/arrival đơn thuần; cần authority/version contract hoặc quarantine/conflict. `sorted(amount).findFirst()` không tự xác minh nguồn.

### 22.5. Top-K theo SKU

~~~text
BOOK: 100,90,80
PEN : 200,70,50
~~~

**Yêu cầu:** Top 2 toàn tập và top 2 của mỗi SKU?

**Gợi ý:** Global `[PEN:200,BOOK:100]` theo score; per SKU `BOOK=[100,90]`, `PEN=[200,70]`. Nếu có ID trùng/tie phải cung cấp tie-breaker.

### 22.6. Trang bị lặp sau cập nhật

~~~text
Trang 1 (size 2): [A:100,B:90]
Sau đó X:110 xuất hiện.
Trang 2 (skip 2) trên snapshot mới có gì?
~~~

**Gợi ý:** Ranking mới `[X:110,A:100,B:90,...]`, `skip(2)` có thể trả B một lần nữa. Cần snapshot consistent hoặc keyset cursor.

### 22.7. Local top-K không đủ

~~~text
P0: O3/v1 amount=150
P1: O3/v2 amount=160
~~~

**Yêu cầu:** Vì sao local sort/limit rồi merge có thể sai?

**Gợi ý:** Vì hai bản là **một entity ở hai version**, không phải hai order. Cần canonical state theo O3 trước global ranking.

### 22.8. Báo cáo 790 VND nhưng còn O-06 conflict

**Yêu cầu:** Có nên ghi report vào bảng final và đánh dấu SUCCEEDED?

**Gợi ý:** Theo policy demo, **không**. 790 VND là tổng của **tập không xung đột**; O-06 chưa xác định 200 hay 210. Cần giải quyết conflict hoặc có quyết định loại trừ được kiểm toán rồi mới xác nhận final.

## 23. Tự kiểm tra

### Câu hỏi

1. `sorted`, `distinct`, `limit` và `skip` thuộc nhóm thao tác Stream nào? Điều gì kích hoạt chúng?
2. Encounter order có đồng nghĩa đã sắp xếp theo amount hay event time không?
3. Khi nào dùng `sorted()` không tham số và khi nào phải truyền `Comparator`?
4. Với amount bằng nhau, vì sao cần tie-breaker ID?
5. `Comparator.comparingLong(...).reversed().thenComparing(id)` khác `comparingLong(...).thenComparing(id).reversed()` ở điểm nào?
6. Vì sao comparator dựa trên `(int)(a.amount-b.amount)` nguy hiểm?
7. Stable sort có tự làm kết quả deterministic khi nguồn là unordered `HashSet` không?
8. `distinct()` dùng tiêu chí equality nào? Có tự dedup theo `eventId` không?
9. Vì sao `Delivery(partition,offset,event)` và `Event(id,payload)` cho số lượng distinct khác nhau?
10. Nếu một `record Event` có version 1 và version 2, `.distinct()` có xóa version 1 không?
11. Vì sao `TreeSet` với comparator chỉ so amount có thể làm mất hai order cùng amount?
12. Định nghĩa exact duplicate, superseded và same-version conflict trong bộ dữ liệu minh họa.
13. Nếu same `orderId/version` có amount 200 và 210, vì sao không lấy 210 đơn giản vì lớn hơn?
14. Vì sao dùng `HashSet` mutable ngoài lambda `filter(seen::add)` không phải chính sách version dedup an toàn?
15. `distinct().limit(3)` trên `[A,A,B,C]` trả gì? `limit(3).distinct()` trả gì?
16. `sorted(desc).limit(2)` trên `[10,80,20,90]` trả gì? `limit(2).sorted(desc)` trả gì?
17. `filter(even).limit(2)` trên `[1,2,3,4]` khác `limit(2).filter(even)` như thế nào?
18. `takeWhile` có giống `filter` không? Điều gì xảy ra khi predicate sai ở giữa Stream ordered?
19. `skip(3).limit(4)` trên `IntStream.rangeClosed(1,10)` trả các số nào?
20. Khi các page được đọc trên hai snapshot khác nhau, một order có thể xuất hiện ở cả hai trang không? Vì sao?
21. `limit(10)` có chứng minh đã đọc nhiều nhất 10 input records không?
22. Vì sao `sorted().limit(3)` có thể tốn O(n) RAM cho n rất lớn?
23. Khi nào bounded heap O(K) cho ranking giúp tiết kiệm bộ nhớ? Nó có làm dedup state giảm còn O(K) không?
24. Comparator heap nên làm phần tử **tốt nhất** hay **kém nhất** nằm ở đầu để giữ top-K hiệu quả?
25. Top 2 global và top 2 per SKU khác nhau ra sao?
26. Với 15 deliveries của demo, số `invalid`, `exactDuplicates`, `superseded`, `conflictedUniquePayloads`, `canonical` lần lượt là bao nhiêu?
27. Vì sao số distinct `Delivery` là 15, còn distinct payload `Event` là 13?
28. Vì sao O-03/v1=150 không được cộng cùng O-03/v2=160 trong snapshot mới nhất?
29. O-06 ảnh hưởng thế nào đến qualityStatus và tính hợp lệ của báo cáo final?
30. Tổng canonical theo BOOK/PEN và grandTotal là bao nhiêu?
31. Kể tám order theo thứ tự ranking trong demo.
32. Top3 và `skip(2).limit(3)` trong demo cho những order nào?
33. Top2 theo SKU BOOK và PEN lần lượt gồm những order nào?
34. Vì sao local top-K của từng partition có thể không ghép thành global top-K đúng khi có version cross-partition?
35. Khi chạy parallel, phép `distinct` của ordered Stream có thể tốn kém vì sao?
36. `unordered().limit(3)` có dùng được để lấy ba sự kiện nghiệp vụ đầu tiên không?
37. Java Stream API có cung cấp checkpoint, watermark và replay sink transaction tự động không?
38. Tại sao output top-K đúng của một snapshot chưa chứng minh source manifest đã đầy đủ?
39. Replay từ broker khác gì việc `distinct()` loại bản ghi trùng trong một `List`?
40. Nêu ba test cần có trước khi tối ưu top-K bằng heap hoặc parallel Stream.

### Gợi ý trả lời

1. **Intermediate operations**; terminal operation như `toList`, `collect`, `count` kích hoạt traversal theo nhu cầu.
2. **Không.** Encounter order là thứ tự nguồn, có thể không phải giá trị tăng/giảm hay event time.
3. Không tham số cho kiểu `Comparable` có natural order phù hợp; comparator khi cần khóa/thứ tự nghiệp vụ.
4. Để hai phần tử cùng score được xếp **xác định**, không phụ thuộc ngẫu nhiên vào thứ tự nguồn/worker.
5. Biểu thức đầu đảo amount rồi ID tăng; biểu thức sau đảo cả amount và ID.
6. Hiệu số có thể tràn kiểu số và phá tính bắc cầu/dấu so sánh; dùng `comparingLong`/`Long.compare`.
7. **Không.** Stable sort chỉ giữ thứ tự của phần tử compare bằng 0 nếu có encounter order; nguồn unordered không cung cấp thứ tự đó.
8. Theo `equals` của phần tử (và hashing nội bộ tương ứng), không tự hiểu event ID nghiệp vụ.
9. `Delivery` còn partition/offset; hai lần nhận cùng Event vẫn là hai Delivery khác nhau.
10. **Không**, version là một trường của record nên hai Event khác nhau; phải chọn newest theo policy.
11. `TreeSet` coi comparator trả 0 như cùng phần tử, có thể bỏ mất order khác ID.
12. Exact duplicate: cùng toàn payload/version; superseded: bản version cũ hơn bản hợp lệ mới; conflict: cùng ID/version khác payload.
13. Không có căn cứ một bản đúng hơn; cần authority/contract/quarantine.
14. Phụ thuộc encounter order, không thread-safe với HashSet và không kiểm conflict/version chính xác.
15. `[A,B,C]` so với `[A,B]`.
16. `[90,80]` so với `[80,10]`.
17. `[2,4]` so với `[2]`.
18. **Không**; `takeWhile` lấy prefix liên tiếp thỏa điều kiện, dừng ở phần tử sai đầu tiên.
19. `[4,5,6,7]`.
20. Có. Bản mới chèn trước làm lệch offset; cần snapshot hoặc cursor theo sort key.
21. Không. Upstream filter/sort có thể phải duyệt rất nhiều input để tạo 10 output.
22. Global sort thường cần buffer phần lớn đầu vào dù cuối cùng chỉ lấy K phần tử.
23. Khi chỉ cần top-K của một tập canonical lớn; heap giới hạn **bộ nhớ ranking** O(K), nhưng dedup/version state vẫn có thể O(unique keys).
24. **Kém nhất** ở đầu để có thể thay khi phần tử tốt hơn đến; ví dụ `PriorityQueue<>(RANKING.reversed())` khi `RANKING` xếp best trước.
25. Global lấy K phần tử từ **toàn tập**, per SKU lấy tới K phần tử **trong mỗi nhóm**.
26. `invalid=1`, `exactDuplicates=2`, `superseded=2`, `conflictedUniquePayloads=2`, `canonical=8`.
27. Hai delivery có vị trí khác nhưng payload Event bằng nhau; có hai exact duplicate nên 15−2=13 payload distinct (tính cả invalid).
28. Vì event mô tả **snapshot thay thế**, không phải hai lần cộng tiền độc lập; v2 thay v1.
29. O-06 cùng version có 200 và 210, cả nhóm bị cách ly; `BLOCKED_PENDING_CONFLICT_RESOLUTION`, không publish final khi chưa giải quyết.
30. `BOOK=510`, `PEN=280`, tổng `790 VND` cho canonical không xung đột.
31. `O-03,O-04,O-05,O-01,O-02,O-09,O-10,O-07`.
32. Top3: `O-03,O-04,O-05`; skip2/limit3: `O-05,O-01,O-02`.
33. BOOK: `O-03,O-05`; PEN: `O-04,O-02`.
34. Một entity có bản cũ ở partition này, bản mới ở partition khác; cần canonical hóa identity/version trước ranking.
35. Phải bảo toàn đại diện đầu theo encounter order, có thể cần buffer/synchronization.
36. Không; bỏ ràng buộc order nên chỉ phù hợp khi **bất kỳ ba phần tử** nào cũng đáp ứng hợp đồng.
37. **Không.** Cần framework/protocol cho state, window, source offset, checkpoint và sink.
38. Có thể thiếu partition/event chưa đọc; đối soát source coverage và input snapshot riêng.
39. Broker replay liên quan thời điểm crash/checkpoint/sink; `distinct` chỉ xử lý equality trong một traversal cụ thể, không giữ history bền vững.
40. Ví dụ: so oracle full sort, test ties/comparator, test version/conflict, kiểm heap trên nhiều K, chạy parallel vs sequential, đo memory/throughput.

## 24. Tổng kết và nguyên tắc áp dụng

### 24.1. Một bảng lựa chọn thao tác

| Câu hỏi nghiệp vụ | Cách tiếp cận | Điều phải xác minh |
| --- | --- | --- |
| “Sắp các đơn theo tiền giảm dần?” | `sorted(comparingLong(...).reversed().thenComparing(id))` | Comparator và tie-breaker |
| “Loại tag lặp trong một List?” | `flatMap(tags).distinct()` | Equality và mức phần tử được so |
| “Loại delivery trùng cùng payload?” | `map(Delivery::event).distinct()` | Không nhầm offset với event ID |
| “Giữ bản cập nhật mới nhất?” | Group ID, kiểm conflict, `max(version)` | Version semantics và quarantine |
| “Lấy top 10 toàn batch?” | Canonical → `sorted(rank).limit(10)` | Source đầy đủ, ranking tổng |
| “Lấy trang thứ hai?” | Snapshot → `sorted(totalOrder).skip(n).limit(k)` | Snapshot/cursor ổn định |
| “Top K từng nhóm?” | `groupingBy` + sort/limit trong group | Không nhầm global limit |
| “Top K ít RAM?” | Heap bounded sau canonicalization | K, comparator, oracle, state memory |
| “Top K real-time?” | Keyed/window state + revisions | Late events, updates, watermark |
| “Replay an toàn sau crash?” | Checkpoint + dedup + sink idempotency | Source safe progress và output version |

### 24.2. Checklist trước khi công bố ranking

1. **Nguồn đã đủ và ổn định chưa?** Source snapshot, partitions, offsets/ranges.
2. **Mỗi record có danh tính và version rõ chưa?** Exact duplicate, update và conflict khác nhau.
3. **Invalid đã được phân loại chưa?** Không âm thầm mất record vì `filter`.
4. **Khóa equality có đúng không?** `Delivery.distinct()` khác `Event.distinct()`.
5. **Same-version conflict có bị phát hiện không?** Không chọn bản theo arrival/amount.
6. **Sort key đủ xác định chưa?** Amount giảm, ID tăng; comparator không overflow.
7. **Đặt `limit/skip` đúng vị trí chưa?** Chỉ giới hạn tập canonical đã sort khi muốn global top/page.
8. **Đang lấy global hay per-group top-K?** Giới hạn ở đúng cấp nhóm.
9. **Chi phí bộ nhớ có chấp nhận được không?** Sort buffer, distinct state, grouping cardinality.
10. **Có kiểm thử sequential oracle chưa?** So top-K, per-key totals, counts, exact duplicates, conflicts.
11. **Có thể replay/restore không?** Khi sang streaming, nguồn và keyed state cần checkpoint.
12. **Đầu ra đã đủ điều kiện final chưa?** `reconciliation=PASS` không được che `qualityStatus=BLOCKED`.

### 24.3. Ghi nhớ

- `sorted`, `distinct`, `limit` là **intermediate operations**; Stream được xử lý theo nhu cầu khi một terminal tiêu thụ pipeline.
- **`sorted` quyết định thứ tự**, **`distinct` loại bằng nhau theo `equals`**, **`limit/skip` chọn một prefix/trang** của pipeline trước đó. Chúng **không tự hiểu** business identity hoặc version.
- Comparator phải đúng, có **tie-breaker xác định**; không lấy hiệu số có nguy cơ overflow làm comparator.
- **Đổi thứ tự toán tử có thể đổi kết quả**: `sorted→limit` khác `limit→sorted`; `distinct→limit` khác `limit→distinct`.
- **Exact duplicate khác update version và conflict.** Chọn phiên bản cao nhất chỉ khi đúng semantics snapshot và đã xử lý cùng-version conflict.
- **Top-K global khác top-K theo nhóm**; phân trang cần total order và snapshot nhất quán.
- `sorted().limit(K)` có thể tốn nhiều RAM; bounded heap tiết kiệm bộ nhớ **phần ranking**, không giải quyết dedup state.
- **Parallel Stream không phải streaming phân tán**, và `unordered()` chỉ được dùng khi thứ tự không có ý nghĩa nghiệp vụ.
- **Java Stream không tự checkpoint, watermark, dedup lịch sử hoặc commit sink.** Hệ DATA_PROCESSING cần giao thức bổ sung để bảo đảm batch/streaming/replay.
- **Đối soát có nhiều lớp:** đủ source, phân loại toàn bộ deliveries, canonical đúng, tổng theo SKU, ranking/top-K đúng, rồi mới đánh giá quality gate và publish.

Trong **DATA_PROCESSING**, sắp xếp, loại trùng và giới hạn kết quả là ba thao tác có thể ghép trong vài dòng Java Stream, nhưng để **đúng và có thể kiểm chứng** cần biết tập dữ liệu nào được xử lý, thế nào là cùng một sự kiện, phiên bản nào có hiệu lực, thứ tự nào là thứ tự nghiệp vụ, và khi nào bản kết quả được phép công bố. **Chỉ giới hạn số dòng đầu ra sau khi đã làm rõ nguồn, identity, version và chất lượng dữ liệu**.
