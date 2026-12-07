# Tính trì hoãn, toán tử trung gian và thao tác kết thúc

> **Ý chính:** Java Stream mô tả một pipeline xử lý dữ liệu theo kiểu khai báo. Source cung cấp phần tử, intermediate operations mô tả các bước biến đổi và terminal operation khởi động việc duyệt dữ liệu để tạo kết quả hoặc side effect. Tính trì hoãn cho phép runtime kết hợp nhiều bước, tránh tạo collection trung gian và dừng sớm khi đã đủ kết quả. Muốn dùng đúng, cần hiểu khi nào pipeline được thực thi, operator nào cần giữ state, terminal nào có thể short-circuit và những hành vi nào không được bảo đảm.

Bài học thuộc chương **Dataflow trong Java** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối Stream API với mô hình dataflow: source, operator, dependency, traversal, scheduling, ghép luồng và xử lý song song. Trọng tâm là hiểu lazy evaluation, phân loại intermediate operations, lựa chọn terminal operation, quản lý vòng đời stream và tránh các lỗi do tái sử dụng stream hoặc lạm dụng side effect.

## 1. Java Stream biểu diễn một pipeline dữ liệu

Một pipeline Stream thường có ba phần:

1. **Source:** nơi cung cấp dữ liệu, ví dụ collection, array, file, generator hoặc một stream khác.
2. **Intermediate operations:** các bước biến đổi như **filter**, **map**, **flatMap**, **sorted** và **distinct**.
3. **Terminal operation:** thao tác tiêu thụ pipeline như **toList**, **collect**, **reduce**, **count**, **forEach** hoặc **findFirst**.

~~~mermaid
flowchart LR
    S["Source<br/>List<Order>"] --> F["filter(PAID)"]
    F --> M["map(toSummary)"]
    M --> T["toList()"]
    T --> R["List<Summary>"]
~~~

Stream không phải collection mới chứa toàn bộ dữ liệu đã biến đổi. Nó mô tả cách các phần tử sẽ được xử lý khi pipeline được tiêu thụ.

Ví dụ:

~~~java
List<String> names = orders.stream()
    .filter(order -> order.totalCents() > 100_000)
    .map(Order::customerName)
    .map(String::trim)
    .toList();
~~~

Pipeline có thể đọc như một chuỗi cạnh trong dataflow:

- Source phát từng Order.
- Filter chỉ cho đơn hàng vượt ngưỡng đi tiếp.
- Map chuyển Order thành tên khách hàng.
- Map tiếp theo chuẩn hóa chuỗi.
- toList tiêu thụ các kết quả và tạo danh sách cuối.

Các bước intermediate không tự chạy ngay khi được khai báo. Terminal operation mới kích hoạt traversal.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt source, intermediate operation và terminal operation.
2. Giải thích lazy evaluation và thời điểm pipeline thực sự chạy.
3. Phân loại stateless và stateful intermediate operations.
4. Dùng short-circuit operations với stream hữu hạn hoặc vô hạn.
5. Chọn terminal operation phù hợp cho collect, reduce, match và search.
6. Tránh side effect không an toàn, tái sử dụng stream và rò rỉ resource.
7. Hiểu sự khác nhau giữa sequential và parallel stream.

## 2. Tính trì hoãn (lazy evaluation)

Khi gọi một intermediate operation, Stream tạo pipeline stage tiếp theo nhưng thường chưa duyệt source.

~~~java
Stream<String> pipeline = names.stream()
    .filter(name -> {
        System.out.println("filter: " + name);
        return name.startsWith("A");
    })
    .map(name -> {
        System.out.println("map: " + name);
        return name.toUpperCase();
    });

System.out.println("Pipeline created");
~~~

Đoạn code trên chỉ tạo pipeline. Các thông báo trong lambda chưa xuất hiện vì chưa có terminal operation.

Khi gọi:

~~~java
List<String> result = pipeline.toList();
~~~

Stream mới bắt đầu lấy phần tử từ source, chạy filter và map, rồi chuyển kết quả tới terminal operation.

### 2.1. Vì sao lazy evaluation hữu ích?

- Không tính toán trước các phần tử có thể không cần.
- Có thể dừng sớm khi tìm thấy kết quả.
- Cho phép runtime kết hợp nhiều phép biến đổi trong một lần duyệt.
- Tránh tạo collection trung gian sau từng operator.
- Giảm bộ nhớ và số lần cấp phát trong nhiều pipeline.

Lazy không có nghĩa mọi operator đều xử lý từng record độc lập ngay khi record đến. Một số operator cần quan sát nhiều phần tử hoặc giữ state trước khi phát kết quả, ví dụ sorted.

### 2.2. Intermediate operation không phải là thao tác kết thúc

Các lời gọi như filter, map, peek, sorted trả về một Stream mới. Chúng không trả về danh sách đã xử lý.

Ngược lại, toList, collect, count và forEach tiêu thụ stream. Sau terminal operation, stream đó không thể tiếp tục sử dụng.

## 3. Thời điểm thực thi và thứ tự gọi lambda

Với pipeline:

~~~java
List<Integer> result = numbers.stream()
    .filter(n -> {
        System.out.println("filter " + n);
        return n % 2 == 0;
    })
    .map(n -> {
        System.out.println("map " + n);
        return n * 10;
    })
    .toList();
~~~

Với sequential stream, mỗi phần tử thường đi qua filter rồi mới qua map nếu được giữ lại. Ví dụ phần tử lẻ bị loại ở filter nên không đi tới map.

Điều này khác với cách nghĩ rằng filter chạy hết collection, tạo một collection mới, rồi map chạy trên collection đó. Stream implementation thường có thể ghép các bước thành một traversal.

Tuy nhiên, không nên dựa vào thứ tự gọi lambda để thực hiện nghiệp vụ phụ. API cho phép một số optimization và không bảo đảm mọi behavioral parameter sẽ được gọi nếu kết quả terminal không cần chúng.

## 4. Intermediate operations: stateless và stateful

Intermediate operations có thể chia thành hai nhóm hữu ích khi phân tích hiệu năng.

| Nhóm | Đặc điểm | Ví dụ |
| --- | --- | --- |
| **Stateless** | Kết quả của một phần tử không cần giữ thông tin về các phần tử trước | filter, map, flatMap, peek |
| **Stateful** | Cần ghi nhớ hoặc phối hợp thông tin từ nhiều phần tử | distinct, sorted, limit, skip |

Phân loại này mô tả nhu cầu xử lý; không có nghĩa stateful operation luôn lưu toàn bộ source trong mọi implementation. Chi phí cụ thể phụ thuộc operator, source và sequential/parallel mode.

### 4.1. Stateless operations

filter kiểm tra từng phần tử độc lập. map biến đổi từng phần tử độc lập. flatMap ánh xạ một phần tử thành một stream con rồi ghép các phần tử con vào luồng chung.

~~~java
List<String> tags = orders.stream()
    .filter(Order::isPaid)
    .map(Order::tags)
    .flatMap(List::stream)
    .distinct()
    .toList();
~~~

Trong ví dụ, filter và map không cần nhớ các record trước. flatMap mở rộng một order thành nhiều tag. distinct cần theo dõi tag đã gặp để loại trùng, nên có state.

### 4.2. Stateful operations

- distinct cần biết giá trị nào đã xuất hiện.
- sorted cần sắp xếp các phần tử theo comparator.
- limit(n) và skip(n) cần theo dõi vị trí hoặc số phần tử đã tiêu thụ.
- takeWhile và dropWhile phụ thuộc vị trí của phần tử trong encounter order khi stream có thứ tự.

Stateful operation có thể cần buffer hoặc coordination, đặc biệt trong parallel stream. Đặt chúng sớm trong pipeline có thể tốn chi phí; đặt muộn có thể giảm số phần tử cần lưu. Quyết định cần xét semantics và số record thực tế.

## 5. Filter và map: biến đổi từng phần tử

filter(predicate) giữ phần tử thỏa điều kiện.

~~~java
List<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
~~~

map(function) biến đổi mỗi phần tử thành một phần tử khác.

~~~java
List<Long> totals = orders.stream()
    .map(Order::totalCents)
    .toList();
~~~

Hai operator có thể ghép nối để chỉ chuyển dữ liệu cần thiết sang bước sau:

~~~java
long paidRevenue = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .mapToLong(Order::totalCents)
    .sum();
~~~

mapToLong chuyển sang primitive stream LongStream, tránh boxing từng giá trị thành Long trong nhiều trường hợp.

### 5.1. Primitive streams

Java cung cấp IntStream, LongStream và DoubleStream với operator phù hợp cho số nguyên và số thực.

Ví dụ:

~~~java
long totalBytes = files.stream()
    .mapToLong(FileInfo::sizeBytes)
    .sum();
~~~

Primitive stream hữu ích khi pipeline xử lý nhiều giá trị số. Chuyển qua lại giữa object stream và primitive stream cần dùng mapToInt, mapToLong, mapToDouble, boxed hoặc mapToObj.

## 6. FlatMap: một input tạo ra nhiều output

map thường ánh xạ một phần tử thành một giá trị. flatMap ánh xạ một phần tử thành một stream con rồi làm phẳng các stream con đó.

Ví dụ mỗi đơn hàng chứa nhiều dòng hàng:

~~~java
List<OrderLine> lines = orders.stream()
    .flatMap(order -> order.lines().stream())
    .toList();
~~~

Đồ thị logic:

~~~mermaid
flowchart TD
    O["Order A"] --> A["Lines A1, A2"]
    P["Order B"] --> B["Lines B1, B2, B3"]
    A --> F["flatMap"]
    B --> F
    F --> R["A1, A2, B1, B2, B3"]
~~~

flatMap thay đổi grain từ order sang order-line. Điều này quan trọng khi tính count hoặc sum: đếm sau flatMap là đếm dòng hàng, không còn là đếm đơn hàng.

Với mỗi input cần tạo không hoặc nhiều output, flatMap phù hợp hơn việc tạo danh sách lồng nhau rồi xử lý thủ công.

## 7. Short-circuit intermediate operations

Một số intermediate operations có thể giới hạn lượng dữ liệu cần tiêu thụ:

- limit(n) chỉ cho tối đa n phần tử đi tiếp.
- takeWhile(predicate) giữ phần đầu encounter order cho tới phần tử đầu tiên không thỏa.
- dropWhile(predicate) bỏ phần đầu encounter order còn thỏa rồi chuyển phần còn lại.

Ví dụ:

~~~java
List<Integer> firstFiveEven = numbers.stream()
    .filter(n -> n % 2 == 0)
    .limit(5)
    .toList();
~~~

Nếu source có encounter order và chỉ cần 5 số chẵn đầu tiên, pipeline có thể dừng đọc source khi đã tìm đủ 5 kết quả.

limit và takeWhile có thể làm thay đổi chi phí đáng kể vì không cần xử lý toàn bộ source. Với parallel ordered stream, việc xác định đúng phần tử đầu theo encounter order có thể cần coordination và kém hiệu quả hơn sequential stream.

### 7.1. takeWhile khác filter

filter(p) giữ mọi phần tử thỏa p, kể cả khi có phần tử không thỏa xuất hiện trước đó.

takeWhile(p) chỉ giữ prefix liên tiếp thỏa p. Khi gặp phần tử đầu tiên không thỏa, phần còn lại không được phát tiếp trong encounter order.

~~~java
List<Integer> filtered = numbers.stream()
    .filter(n -> n < 5)
    .toList();

List<Integer> prefix = numbers.stream()
    .takeWhile(n -> n < 5)
    .toList();
~~~

Nếu input là [1, 2, 7, 3, 4], filter trả [1, 2, 3, 4], còn takeWhile trả [1, 2].

## 8. Short-circuit terminal operations

Một số terminal operations có thể dừng khi đã xác định được câu trả lời:

| Operation | Khi có thể dừng |
| --- | --- |
| anyMatch(p) | Khi tìm thấy một phần tử thỏa |
| allMatch(p) | Khi tìm thấy một phần tử không thỏa |
| noneMatch(p) | Khi tìm thấy một phần tử thỏa |
| findFirst() | Khi xác định được phần tử đầu theo encounter order |
| findAny() | Khi tìm được một phần tử bất kỳ |
| min / max | Thường cần duyệt hết để xác định cực trị |
| count() | Thường cần biết số lượng, nhưng implementation có thể tối ưu nếu source size đã biết |

Ví dụ:

~~~java
boolean hasOverdue = invoices.stream()
    .anyMatch(Invoice::isOverdue);
~~~

Nếu invoice đầu tiên đã overdue, không cần kiểm tra tất cả invoice còn lại.

findFirst giữ ý nghĩa phần tử đầu theo encounter order. findAny cho phép chọn phần tử bất kỳ và hữu ích hơn cho một số parallel stream khi không cần thứ tự cụ thể.

### 8.1. Stream vô hạn

Stream.iterate và Stream.generate có thể tạo stream vô hạn. Chúng cần một thao tác giới hạn hoặc terminal short-circuit để có thể kết thúc.

~~~java
List<Long> firstTenSquares = Stream.iterate(1L, n -> n + 1)
    .map(n -> n * n)
    .limit(10)
    .toList();
~~~

Nếu gọi toList trực tiếp trên stream vô hạn mà không có giới hạn, pipeline không thể hoàn tất.

Một số terminal như anyMatch có thể kết thúc trên stream vô hạn nếu predicate tìm thấy kết quả. Nếu không bao giờ tìm thấy, thao tác có thể chạy mãi.

## 9. Terminal operations: tiêu thụ pipeline

Terminal operation kích hoạt traversal và xác định cách kết quả được sử dụng.

| Nhóm | Operations | Kết quả |
| --- | --- | --- |
| Materialize | toList, toArray | Collection hoặc array |
| Aggregate | count, min, max, sum, average, summaryStatistics | Giá trị tổng hợp |
| Reduce | reduce | Gộp nhiều phần tử thành một kết quả |
| Collect | collect | Tạo container hoặc cấu trúc kết quả |
| Search/match | findFirst, findAny, anyMatch, allMatch, noneMatch | Kết quả tìm kiếm/boolean |
| Side-effect terminal | forEach, forEachOrdered | Thực hiện hành động cho phần tử |

Sau khi terminal operation hoàn tất, stream đã được tiêu thụ. Không thể gọi terminal thứ hai trên cùng stream object.

## 10. collect: gom kết quả vào container

collect thường được dùng để tạo list, set, map hoặc cấu trúc tổng hợp.

~~~java
Map<Status, List<Order>> byStatus = orders.stream()
    .collect(Collectors.groupingBy(Order::status));
~~~

Một số collector phổ biến:

~~~java
List<String> names = orders.stream()
    .map(Order::customerName)
    .toList();

Set<String> regions = orders.stream()
    .map(Order::region)
    .collect(Collectors.toSet());

Map<String, Long> revenueByStore = orders.stream()
    .collect(Collectors.groupingBy(
        Order::storeId,
        Collectors.summingLong(Order::totalCents)
    ));
~~~

Collector cho phép mô tả cách tạo container, thêm phần tử và kết hợp các container partial. Điều này đặc biệt quan trọng với parallel stream.

### 10.1. toList và Collectors.toList

Stream.toList() trả về list không thể sửa đổi cấu trúc qua các phương thức mutating của List. Collectors.toList() không cam kết loại List cụ thể hoặc khả năng sửa đổi.

Nếu cần list có thể thay đổi, hãy yêu cầu rõ:

~~~java
List<Order> mutable = orders.stream()
    .filter(Order::isPaid)
    .collect(Collectors.toCollection(ArrayList::new));
~~~

## 11. reduce: gộp các phần tử thành một giá trị

reduce phù hợp với phép gộp có quy tắc kết hợp rõ ràng.

~~~java
long revenue = orders.stream()
    .mapToLong(Order::totalCents)
    .sum();
~~~

Với object stream, có thể dùng:

~~~java
Optional<Long> total = amounts.stream()
    .reduce(Long::sum);
~~~

Hoặc cung cấp identity:

~~~java
long total = amounts.stream()
    .reduce(0L, Long::sum);
~~~

### 11.1. Associativity và parallel reduction

Để reduce hoạt động đúng khi chia dữ liệu thành nhiều phần, phép kết hợp cần có tính kết hợp theo semantics của kiểu dữ liệu:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Phép cộng số nguyên trong miền không overflow là ví dụ đơn giản. Trừ số không có tính kết hợp:

\[
(10 - 3) - 2 \ne 10 - (3 - 2)
\]

Không nên dùng phép reduce không associative khi stream có thể chạy song song.

Với floating-point, thay đổi thứ tự cộng có thể tạo sai khác rounding. Nếu cần kết quả tài chính chính xác, hãy chọn kiểu dữ liệu và quy tắc rounding phù hợp thay vì dựa vào double.

### 11.2. Reduce ba tham số

Dạng reduce(identity, accumulator, combiner) cho phép định nghĩa cách tích lũy phần tử và cách kết hợp kết quả partial.

Accumulator và combiner phải tương thích; identity phải thực sự là phần tử trung hòa. Nếu hợp đồng này sai, kết quả parallel có thể sai dù sequential có vẻ đúng.

## 12. Vì sao không nên dùng mutable container với reduce?

Một lỗi thường gặp là dùng reduce để mutate cùng một ArrayList:

~~~java
List<String> names = stream.reduce(
    new ArrayList<>(),
    (list, value) -> {
        list.add(value);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
~~~

Cách này vi phạm kỳ vọng của reduce về phép gộp không làm hỏng identity/partial result; trong parallel mode có thể gây hành vi sai.

Dùng collect cho mutable reduction:

~~~java
List<String> names = stream.collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll
);
~~~

Collector được thiết kế để quản lý các container tích lũy riêng và kết hợp chúng theo contract.

## 13. forEach, forEachOrdered và side effect

forEach thực hiện hành động với từng phần tử. Với parallel stream, thứ tự gọi action không được bảo đảm.

~~~java
orders.parallelStream()
    .forEach(order -> System.out.println(order.id()));
~~~

Nếu cần giữ encounter order trong output side effect, có thể dùng forEachOrdered:

~~~java
orders.parallelStream()
    .forEachOrdered(order -> writeLine(order.id()));
~~~

forEachOrdered có thể giảm khả năng song song vì phải giữ thứ tự quan sát được.

Không nên dùng mutable shared collection hoặc counter không đồng bộ bên trong lambda của parallel stream. Thay vào đó, dùng collect, reduce hoặc cấu trúc concurrent có contract phù hợp.

### 13.1. Vì sao peek không phải hook nghiệp vụ?

peek thường hữu ích để quan sát pipeline khi debug:

~~~java
List<String> result = names.stream()
    .peek(name -> logger.debug("input={}", name))
    .filter(this::isAllowed)
    .toList();
~~~

Không nên dùng peek để gửi message, ghi database hoặc tăng số liệu nghiệp vụ. Pipeline có thể được tối ưu và một số behavioral parameter không nhất thiết được thực thi nếu không ảnh hưởng kết quả terminal. Ví dụ count có thể lấy size trực tiếp từ source có kích thước đã biết mà không cần chạy map/peek.

Side effect quan trọng nên là một bước rõ ràng với failure handling, idempotency và transaction phù hợp.

## 14. Stream chỉ dùng một lần

Một Stream object không thể được tiêu thụ nhiều lần.

~~~java
Stream<String> stream = names.stream();

long count = stream.count();
// Calling stream.toList() now throws IllegalStateException.
~~~

Nếu cần chạy nhiều phép tính độc lập, tạo stream mới từ source hoặc dùng Supplier:

~~~java
Supplier<Stream<String>> streamFactory = names::stream;

long count = streamFactory.get().count();
List<String> sorted = streamFactory.get().sorted().toList();
~~~

Không nên lưu Stream vào field để tái sử dụng lâu dài. Stream mô tả một lần xử lý, không phải container dữ liệu.

## 15. Stream và resource lifecycle

Một số source quản lý resource bên ngoài như file hoặc channel.

Ví dụ Files.lines mở file và trả về Stream. Cần đóng stream để giải phóng file handle:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    long errorCount = lines
        .filter(line -> line.contains("ERROR"))
        .count();
}
~~~

Terminal operation không thay thế trách nhiệm đóng resource. Với stream quản lý resource, hãy dùng try-with-resources.

onClose có thể đăng ký callback khi stream được đóng, nhưng không nên coi nó là terminal operation hoặc cơ chế tự đóng mọi stream.

## 16. Encounter order và unordered stream

Một số source có encounter order, ví dụ List. Một số source không bảo đảm thứ tự, ví dụ HashSet.

sorted, findFirst, limit, takeWhile và forEachOrdered có thể phụ thuộc encounter order.

Nếu thứ tự không có ý nghĩa, có thể gọi unordered để cho runtime thêm tự do tối ưu trong một số pipeline:

~~~java
long count = events.parallelStream()
    .unordered()
    .filter(Event::isValid)
    .distinct()
    .count();
~~~

Chỉ bỏ ordering khi downstream không cần thứ tự. unordered không xáo trộn dữ liệu theo một thứ tự cụ thể; nó bỏ ràng buộc encounter order khỏi pipeline.

## 17. Parallel stream: chia source để xử lý đồng thời

parallelStream hoặc parallel cho phép pipeline xử lý song song khi source và operator hỗ trợ.

~~~java
long total = orders.parallelStream()
    .filter(Order::isPaid)
    .mapToLong(Order::totalCents)
    .sum();
~~~

Runtime có thể chia source thành các phần nhỏ qua Spliterator, xử lý các phần trên nhiều worker rồi kết hợp kết quả.

### 17.1. Khi nào parallel có lợi?

- Source đủ lớn để bù scheduling overhead.
- Công việc trên mỗi phần tử đủ tốn CPU.
- Source có thể chia nhỏ tương đối cân bằng.
- Operator và collector hỗ trợ parallel semantics.
- Không có bottleneck I/O dùng chung hoặc lock contention lớn.

### 17.2. Khi nào parallel có thể chậm hơn?

- Dataset nhỏ.
- Lambda rất nhẹ.
- Source khó chia đều.
- Stateful operation cần coordination.
- Pipeline yêu cầu strict ordering.
- Có shared mutable state hoặc synchronized block.
- Công việc chủ yếu chờ I/O và không có giới hạn concurrency phù hợp.

Parallel stream không phải distributed execution. Nó chạy trong JVM và thường dùng ForkJoinPool chung. Nó không tự phân phối task lên máy khác, không tự cung cấp checkpoint hoặc exactly-once delivery.

## 18. Thiết kế pipeline không phụ thuộc side effect

Một pipeline tốt thường biến đổi dữ liệu bằng các hàm thuần và chỉ thực hiện side effect ở boundary rõ ràng.

~~~java
List<Receipt> receipts = orders.stream()
    .filter(Order::isPaid)
    .map(this::toReceipt)
    .toList();

receiptRepository.saveAll(receipts);
~~~

Cách này dễ kiểm thử hơn việc gọi repository bên trong map hoặc filter. Nó cũng giúp tách:
- Quy tắc chọn và biến đổi dữ liệu.
- Tác vụ I/O.
- Retry và idempotency.
- Transaction boundary.
- Quan sát và logging.

Nếu dữ liệu lớn không thể materialize toàn bộ list, có thể xử lý theo batch hoặc dùng API streaming chuyên biệt. Không nên giả định toList phù hợp với mọi kích thước source.

## 19. Ví dụ tổng hợp: pipeline doanh thu theo cửa hàng

Giả sử có các payment record. Mục tiêu là tổng hợp số giao dịch và doanh thu theo cửa hàng.

~~~java
record Payment(
    String paymentId,
    String storeId,
    boolean captured,
    long amountCents
) {}

record StoreRevenue(long paymentCount, long amountCents) {}

Map<String, StoreRevenue> revenueByStore =
    payments.stream()
        .filter(Payment::captured)
        .collect(Collectors.groupingBy(
            Payment::storeId,
            Collector.of(
                () -> new long[2],
                (state, payment) -> {
                    state[0]++;
                    state[1] = Math.addExact(
                        state[1],
                        payment.amountCents()
                    );
                },
                (left, right) -> {
                    left[0] = Math.addExact(left[0], right[0]);
                    left[1] = Math.addExact(left[1], right[1]);
                    return left;
                },
                state -> new StoreRevenue(state[0], state[1])
            )
        ));
~~~

Pipeline:
1. Filter loại payment chưa capture.
2. Group theo storeId.
3. Collector tích lũy count và amount.
4. Combiner gộp partial state nếu stream chạy parallel.
5. Finisher chuyển state nội bộ thành StoreRevenue.

Ví dụ minh họa collector contract. Mảng long[] là mutable accumulator riêng do supplier tạo; không chia sẻ một mảng global giữa các task. Với production, nên dùng accumulator type riêng thay vì mảng để tên field và invariant rõ ràng.

### 19.1. Chọn collector đơn giản khi có sẵn

Có thể viết rõ hơn bằng downstream collectors:

~~~java
Map<String, LongSummaryStatistics> stats =
    payments.stream()
        .filter(Payment::captured)
        .collect(Collectors.groupingBy(
            Payment::storeId,
            Collectors.summarizingLong(Payment::amountCents)
        ));
~~~

LongSummaryStatistics cung cấp count, sum, min, max và average. Chọn collector có sẵn thường dễ đọc và ít lỗi hơn custom mutable reduction.

## 20. Các lỗi thường gặp khi dùng Stream

### 20.1. Mong intermediate operation tự chạy

Gọi filter hoặc map mà không có terminal operation sẽ không duyệt source. Hãy kiểm tra pipeline có terminal operation hay chưa.

### 20.2. Tái sử dụng stream

Sau terminal operation, stream đã tiêu thụ. Tạo stream mới từ source hoặc Supplier nếu cần nhiều traversal.

### 20.3. Dùng peek để thực hiện nghiệp vụ

peek phục vụ quan sát/debug. Side effect quan trọng cần nằm trong bước có semantics và failure handling rõ.

### 20.4. Dùng reduce để mutate collection

Dùng collect cho mutable reduction. reduce cần phép gộp tuân thủ identity và associativity.

### 20.5. Giả định parallel giữ thứ tự

forEach không bảo đảm encounter order trong parallel stream. Dùng forEachOrdered nếu thứ tự thực sự cần thiết.

### 20.6. Dùng stream vô hạn mà không giới hạn

Thêm limit hoặc terminal short-circuit có khả năng kết thúc. Nếu không, pipeline có thể chạy vô hạn.

### 20.7. Quên đóng stream đọc resource

Dùng try-with-resources cho Files.lines và các stream quản lý resource.

### 20.8. Dùng parallel để thay thế backpressure

Parallel stream không cung cấp demand protocol như Reactive Streams. Nó không tự điều tiết producer theo tốc độ consumer ở một pipeline bất đồng bộ liên tục.

## 21. Quy trình thiết kế và kiểm tra một Stream pipeline

1. **Chọn source:** collection, array, file, generator hoặc nguồn khác.
2. **Xác định grain:** một phần tử đại diện cho event, entity hay aggregate?
3. **Viết phép biến đổi thuần:** filter, map, flatMap và projection.
4. **Xác định operator stateful:** sorted, distinct, limit hoặc skip.
5. **Chọn terminal:** collect, reduce, match, search hay side effect.
6. **Kiểm tra short-circuit:** có thể tránh duyệt hết source không?
7. **Kiểm tra ordering:** source và downstream có cần encounter order không?
8. **Kiểm tra lifecycle:** stream có thể tái sử dụng không, có resource cần close không?
9. **Đánh giá parallel:** source split được không, phép gộp có associative không?
10. **Đo hiệu năng:** allocation, throughput, latency và memory trên dữ liệu đại diện.

Một pipeline tốt cần vừa thể hiện rõ ý định xử lý vừa có semantics dễ kiểm tra. Đừng tối ưu parallel hoặc fusion trước khi xác định đúng grain, ordering và terminal result.

## 22. Bài thực hành: đọc log và tổng hợp giao dịch

Một file log có hàng triệu dòng. Mỗi dòng có thể là:
- INFO: thông tin bình thường.
- WARN: cảnh báo.
- ERROR: lỗi.
- Một số dòng không theo schema.

Yêu cầu:
1. Đọc file theo stream để không nạp toàn bộ file vào memory.
2. Đếm số dòng ERROR.
3. Tìm dòng ERROR đầu tiên theo thứ tự file.
4. Lấy tối đa 20 dòng WARN đầu tiên.
5. Tính số lượng record hợp lệ theo service.
6. Bảo đảm file được đóng kể cả khi terminal operation ném exception.

Hãy trả lời:
- Source và terminal operation nào phù hợp cho từng yêu cầu?
- Khi nào pipeline có thể short-circuit?
- Có thể dùng parallel stream không nếu cần dòng đầu tiên theo file?
- Làm thế nào tránh parse lại file nhiều lần nếu cần nhiều báo cáo?
- Nếu cần nhiều traversal, nên tạo stream mới hay materialize dữ liệu?
- Vì sao peek không nên dùng để ghi metric nghiệp vụ?

<details>
<summary>Gợi ý lời giải</summary>

Dùng Files.lines(path) trong try-with-resources. Đếm ERROR bằng filter(...).count(). Tìm dòng đầu bằng filter(...).findFirst(). Lấy 20 WARN đầu bằng filter(...).limit(20).toList(). Mỗi terminal operation tiêu thụ stream, nên nếu cần nhiều báo cáo độc lập có thể mở file và tạo stream mới cho từng lần đọc, hoặc thiết kế một traversal duy nhất để cập nhật accumulator/báo cáo nếu chi phí đọc lại quá cao.

findFirst cần giữ encounter order. Parallel stream có thể vẫn tìm đúng phần tử đầu nhưng có coordination cost; sequential thường dễ dự đoán hơn cho file tuần tự. Đóng stream bằng try-with-resources. Metric nghiệp vụ nên được cập nhật qua collector/accumulator hoặc bước side effect được kiểm soát, không dựa vào peek.

</details>

### Câu hỏi tự kiểm tra

1. **Khi nào pipeline Stream bắt đầu chạy?** Khi terminal operation kích hoạt traversal.
2. **filter và map thuộc nhóm nào?** Intermediate operations thường stateless.
3. **Vì sao sorted cần state?** Nó phải phối hợp nhiều phần tử để xác định thứ tự.
4. **takeWhile khác filter thế nào?** takeWhile chỉ giữ prefix liên tiếp thỏa predicate.
5. **findFirst và findAny khác nhau gì?** findFirst tôn trọng encounter order; findAny cho phép kết quả bất kỳ.
6. **Khi nào dùng collect thay reduce?** Khi cần mutable container hoặc collector có supplier/accumulator/combiner.
7. **Có thể dùng lại Stream sau terminal không?** Không; mỗi stream chỉ được tiêu thụ một lần.
8. **Parallel stream có phải distributed stream không?** Không; nó chạy song song trong JVM.
9. **Vì sao không dùng peek cho side effect quan trọng?** Vì việc thực thi behavioral parameter không phải lúc nào cũng được bảo đảm nếu không ảnh hưởng kết quả terminal.

## 23. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Stream source** | Nguồn cung cấp phần tử |
| **Pipeline** | Chuỗi source, intermediate operations và terminal operation |
| **Lazy evaluation** | Trì hoãn traversal cho tới khi cần kết quả |
| **Intermediate operation** | Phép biến đổi trả về một Stream mới |
| **Terminal operation** | Phép tiêu thụ stream và tạo kết quả/side effect |
| **Stateless operation** | Operator xử lý từng phần tử mà không cần state giữa các phần tử |
| **Stateful operation** | Operator cần phối hợp hoặc giữ state qua nhiều phần tử |
| **Short-circuit** | Dừng xử lý khi đã đủ thông tin để xác định kết quả |
| **Encounter order** | Thứ tự phần tử được source/pipeline định nghĩa |
| **Reduction** | Gộp nhiều phần tử thành một kết quả |
| **Collector** | Hợp đồng tạo, tích lũy, kết hợp và hoàn tất kết quả |
| **Primitive stream** | Stream chuyên cho int, long hoặc double |
| **Parallel stream** | Stream chia công việc trong cùng JVM |
| **Resource lifecycle** | Vòng đời mở/đóng resource do source quản lý |

## 24. Kết luận

Java Stream tách mô tả pipeline khỏi thời điểm thực thi. Source cung cấp dữ liệu, intermediate operations mô tả cách lọc và biến đổi, còn terminal operation kích hoạt traversal và xác định kết quả. Lazy evaluation cho phép dừng sớm và kết hợp các bước, trong khi stateless/stateful classification giúp dự đoán chi phí buffer và coordination.

Hãy chọn terminal operation đúng với mục tiêu, dùng collect cho mutable reduction, bảo đảm phép reduce có identity/associativity, quản lý stream/resource lifecycle và chỉ bật parallel khi source cùng phép toán phù hợp. Khi hiểu rõ các quy tắc này, Stream API trở thành công cụ biểu diễn dataflow rõ ràng, dễ đọc và có thể tối ưu mà vẫn giữ đúng semantics.
