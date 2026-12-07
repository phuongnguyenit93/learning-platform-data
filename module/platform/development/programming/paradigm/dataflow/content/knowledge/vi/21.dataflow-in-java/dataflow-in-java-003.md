# Pipeline Java Stream như một cách biểu diễn chuỗi biến đổi

## 1. Từ chuỗi phép biến đổi đến pipeline

Trong lập trình dataflow, ta mô tả dữ liệu đi qua một chuỗi phép biến đổi: đọc dữ liệu, lọc record, chuyển đổi cấu trúc, ghép luồng, tổng hợp và phát kết quả. Thay vì viết một vòng lặp lớn chứa mọi điều kiện, ta biểu diễn từng bước thành operation nối tiếp nhau.

Java Stream cung cấp một cách biểu diễn như vậy trong thư viện chuẩn. Một pipeline thường có ba phần:

1. **Source:** nơi lấy phần tử, chẳng hạn Collection, array, file hoặc generator.
2. **Intermediate operations:** các phép biến đổi như filter, map, flatMap, distinct và sorted.
3. **Terminal operation:** thao tác kích hoạt việc duyệt và tạo kết quả như collect, reduce, count hoặc forEach.

Ví dụ:

```java
List<String> names = List.of("An", "Binh", "Chi", "Dung");

List<String> result = names.stream()
    .filter(name -> name.length() >= 3)
    .map(String::toUpperCase)
    .sorted()
    .toList();
```

Pipeline đọc tên từ source, loại tên quá ngắn, chuyển phần còn lại thành chữ hoa, sắp xếp rồi tạo List. Mỗi operation thể hiện một bước có ý nghĩa riêng nên dễ đọc, thay đổi và kiểm thử.

Bài này thuộc chương **Dataflow trong Java** của module **DATAFLOW_PROGRAMMING**. Ta sẽ xem Java Stream biểu diễn chuỗi biến đổi ra sao, cách pipeline được thực thi, cách kết hợp và tổng hợp dữ liệu, ảnh hưởng của thứ tự và parallelism, cũng như giới hạn của Stream khi so sánh với hệ thống dataflow hoặc streaming phân tán.

Sau bài học, bạn có thể:

1. Nhận diện source, intermediate operation và terminal operation.
2. Giải thích lazy evaluation và thời điểm pipeline thực sự chạy.
3. Phân biệt stateless operation với stateful operation.
4. Chọn map, flatMap, filter, reduce và Collector phù hợp.
5. Giải thích encounter order, short-circuit và cách pipeline dừng sớm.
6. Hiểu cách Spliterator hỗ trợ duyệt và chia nguồn dữ liệu.
7. Dùng parallel stream an toàn khi phép tính phù hợp.
8. Tránh side effect, mutable reduction sai và tái sử dụng Stream.
9. Nhận biết giới hạn của Java Stream so với Reactive Streams và dataflow phân tán.

## 2. Cấu trúc của một Stream pipeline

Một Stream không phải collection chứa dữ liệu. Nó là abstraction mô tả cách lấy và xử lý phần tử từ source.

```mermaid
flowchart LR
    A["Source<br/>Collection / Array / File"] --> B["Intermediate operations<br/>filter → map → flatMap"]
    B --> C["Terminal operation<br/>collect / reduce / count"]
    C --> D["Result or side effect"]
```

### 2.1. Source

Source cung cấp phần tử cho pipeline. Các nguồn thường gặp:

| Source | Cách tạo Stream | Đặc điểm |
|---|---|---|
| Collection | `collection.stream()` | Có encounter order nếu collection có thứ tự |
| Array | `Arrays.stream(array)` | Phù hợp với dữ liệu có sẵn trong bộ nhớ |
| Giá trị rời | `Stream.of(a, b, c)` | Tạo stream từ một số phần tử |
| Generator | `Stream.generate(supplier)` | Có thể tạo stream vô hạn |
| Sequence | `Stream.iterate(seed, next)` | Sinh phần tử theo quy tắc |
| File lines | `Files.lines(path)` | Đọc lười, cần đóng resource |
| Primitive array | `IntStream.of(...)` hoặc `Arrays.stream(ints)` | Tránh boxing cho primitive |

Source có thể hữu hạn hoặc vô hạn. Pipeline trên nguồn vô hạn cần operation giới hạn hoặc terminal operation có thể dừng sớm.

### 2.2. Intermediate operations

Intermediate operation nhận một Stream và trả về một Stream mới. Nó mô tả bước tiếp theo trong pipeline, thường chưa duyệt source ngay.

Ví dụ:
- `filter`: giữ phần tử thỏa predicate.
- `map`: chuyển mỗi phần tử thành một giá trị khác.
- `flatMap`: chuyển mỗi phần tử thành một stream rồi làm phẳng.
- `distinct`: loại phần tử trùng theo equals.
- `sorted`: sắp xếp theo natural order hoặc comparator.
- `limit` và `skip`: giới hạn hoặc bỏ qua một số phần tử.
- `peek`: quan sát phần tử đi qua pipeline, chủ yếu phục vụ debug.
- `takeWhile` và `dropWhile`: lấy hoặc bỏ phần đầu theo predicate.
- `mapMulti`: phát không hoặc nhiều phần tử từ một input mà không cần tạo Stream con cho từng input.

### 2.3. Terminal operations

Terminal operation kết thúc pipeline và kích hoạt traversal:

| Operation | Kết quả |
|---|---|
| `toList()` | List không sửa được chứa kết quả |
| `collect(collector)` | Kết quả theo Collector |
| `reduce(...)` | Gộp phần tử thành một giá trị |
| `count()` | Số phần tử |
| `forEach(...)` | Thực hiện action với từng phần tử |
| `forEachOrdered(...)` | Thực hiện action theo encounter order nếu có |
| `findFirst()` | Phần tử đầu tiên theo encounter order |
| `findAny()` | Một phần tử bất kỳ |
| `anyMatch`, `allMatch`, `noneMatch` | Kiểm tra predicate |
| `min`, `max` | Phần tử nhỏ nhất/lớn nhất |

Một pipeline chỉ có intermediate operations mà không có terminal operation thường chưa làm công việc xử lý dữ liệu.

## 3. Lazy evaluation: mô tả trước, thực thi khi cần

Java Stream dùng lazy evaluation cho intermediate operations. Khi gọi filter hoặc map, pipeline được cấu hình; việc duyệt source thường chỉ bắt đầu khi gọi terminal operation.

```java
List<Integer> values = List.of(1, 2, 3, 4);

Stream<Integer> pipeline = values.stream()
    .filter(value -> {
        System.out.println("filter " + value);
        return value % 2 == 0;
    })
    .map(value -> {
        System.out.println("map " + value);
        return value * 10;
    });

// Chưa có phần tử nào được xử lý tại đây.
List<Integer> result = pipeline.toList();
```

Khi `toList()` được gọi, source mới được duyệt. Với cách thực thi theo từng phần tử, một phần tử có thể đi qua filter rồi map trước khi phần tử tiếp theo được xử lý. Runtime không bắt buộc phải tạo một List trung gian sau mỗi operation.

### 3.1. Vì sao lazy evaluation hữu ích?

- Không thực hiện phép biến đổi nếu kết quả không được yêu cầu.
- Có thể dừng sớm khi terminal operation tìm đủ kết quả.
- Giảm nhu cầu tạo collection trung gian.
- Cho phép mô tả pipeline trước khi quyết định cách duyệt.
- Tạo cơ hội cho runtime kết hợp nhiều bước trong một lần traversal.

### 3.2. Intermediate operation không phải lúc nào cũng chạy

```java
Stream<String> pipeline = Stream.of("a", "bb", "ccc")
    .filter(value -> {
        System.out.println("filter: " + value);
        return value.length() > 1;
    });

// Không có terminal operation nên filter chưa được thực thi.
```

Nếu không có terminal operation, không có kết quả nào được yêu cầu từ pipeline. Đừng đặt logic nghiệp vụ bắt buộc hoặc side effect quan trọng trong intermediate operation với giả định nó chắc chắn sẽ chạy.

### 3.3. Pipeline thường xử lý theo từng phần tử

Với pipeline filter, map và forEach, runtime thường có thể đưa một phần tử qua filter và map rồi chuyển sang terminal action, thay vì tạo toàn bộ output của filter trước rồi mới chạy map trên toàn bộ output.

Điều này giúp giảm allocation và latency. Tuy nhiên, operation stateful như sorted có thể cần thu thập hoặc lưu giữ nhiều phần tử trước khi phát kết quả. Không nên giả định mọi pipeline đều là một lượt xử lý đơn giản.

## 4. Stateless và stateful intermediate operations

Một cách quan trọng để đọc pipeline là xem operation có cần nhớ trạng thái giữa các phần tử hay không.

### 4.1. Stateless operations

Stateless operation xử lý một phần tử mà kết quả không phụ thuộc vào các phần tử trước đó trong cùng stage.

Ví dụ:
- map
- filter
- flatMap
- mapMulti
- peek

Chúng thường có thể xử lý từng phần tử ngay khi source cung cấp.

### 4.2. Stateful operations

Stateful operation cần giữ thông tin qua nhiều phần tử hoặc cần quan sát một phần lớn nguồn trước khi phát kết quả.

Ví dụ:
- distinct cần nhớ những giá trị đã gặp.
- sorted cần sắp xếp tập phần tử.
- limit và skip cần đếm vị trí trong encounter order.
- takeWhile và dropWhile cần biết trạng thái predicate ở đầu dãy.

distinct trên nguồn lớn có thể giữ một tập giá trị đáng kể trong bộ nhớ. sorted thường cần buffer dữ liệu trước khi phát output. Đây là các bước có thể làm tăng memory, latency và độ phức tạp khi chạy parallel.

### 4.3. Minh họa pipeline

```mermaid
flowchart LR
    S[Source] --> F["filter<br/>stateless"]
    F --> M["map<br/>stateless"]
    M --> D["distinct<br/>stateful"]
    D --> O["sorted<br/>stateful"]
    O --> T["toList<br/>terminal"]
```

Nếu dữ liệu đầu vào rất lớn, hãy cân nhắc việc có thật sự cần distinct hoặc sorted trên toàn bộ dữ liệu hay có thể lọc, phân vùng hoặc tổng hợp sớm hơn.

## 5. Chọn map, flatMap và mapMulti

Ba operation này đều có thể biến đổi dữ liệu nhưng mô tả quan hệ input/output khác nhau.

### 5.1. map: một input thành một output

```java
List<String> upper = List.of("an", "binh")
    .stream()
    .map(String::toUpperCase)
    .toList();
```

map phù hợp khi mỗi phần tử đầu vào tạo ra đúng một giá trị đầu ra.

### 5.2. flatMap: một input thành một stream con

Giả sử mỗi đơn hàng có nhiều dòng sản phẩm. Ta muốn tạo một stream gồm tất cả dòng hàng:

```java
List<Order> orders = loadOrders();

List<Line> allLines = orders.stream()
    .flatMap(order -> order.lines().stream())
    .toList();
```

Nếu dùng map, kết quả sẽ là Stream lồng nhau. flatMap làm phẳng các stream con thành một stream duy nhất.

### 5.3. mapMulti: phát nhiều output trực tiếp

Java 16 trở lên có mapMulti, hữu ích khi một input tạo ra không hoặc nhiều output và ta muốn tránh tạo Stream con cho từng input.

```java
List<Integer> positiveFactors = Stream.of(12, 15, 20)
    .<Integer>mapMulti((number, downstream) -> {
        for (int candidate = 1; candidate <= number; candidate++) {
            if (number % candidate == 0) {
                downstream.accept(candidate);
            }
        }
    })
    .filter(value -> value > 1)
    .toList();
```

mapMulti phù hợp với phép phát nhiều phần tử có logic đơn giản. Nếu cần compose các stream phức tạp hoặc xử lý nguồn lồng nhau, flatMap thường dễ đọc hơn.

### 5.4. Khi nào dùng operation nào?

| Nhu cầu | Operation |
|---|---|
| Một record thành một record đã biến đổi | map |
| Một record thành một collection/Stream con | flatMap |
| Một record phát không hoặc nhiều output bằng consumer | mapMulti |
| Giữ hoặc loại record | filter |
| Chuyển đổi rồi loại null | Có thể dùng mapMulti hoặc Optional.stream() kết hợp flatMap |

Tránh dùng map để tạo cấu trúc lồng nhau rồi viết nhiều bước thủ công để làm phẳng nếu flatMap diễn đạt đúng ý định.

## 6. Ghép pipeline bằng filter và transformation

Một pipeline thường có nhiều phép biến đổi nối tiếp. Thứ tự operation ảnh hưởng số phần tử được xử lý và semantics.

Giả sử có danh sách giao dịch:
- Loại giao dịch bị hủy.
- Chỉ giữ giao dịch trên một ngưỡng.
- Chuẩn hóa currency hoặc trạng thái.
- Chuyển thành record phục vụ báo cáo.

```java
List<TransactionView> views = transactions.stream()
    .filter(tx -> tx.status() == Status.SETTLED)
    .filter(tx -> tx.amount().signum() > 0)
    .map(tx -> new TransactionView(
        tx.id(),
        tx.accountId(),
        tx.amount().setScale(2, RoundingMode.HALF_UP)
    ))
    .toList();
```

Đưa filter có tính chọn lọc cao lên trước có thể giảm số phần tử mà operation sau phải xử lý. Nhưng chỉ được đổi thứ tự nếu semantics tương đương. Nếu predicate phụ thuộc side effect, thời gian hiện tại, random hoặc trạng thái thay đổi, việc đổi thứ tự có thể làm kết quả khác.

### 6.1. Transformation nên có tính xác định

Một phép map lý tưởng trả cùng output cho cùng input và cùng cấu hình. Nếu transformation gọi API, đọc đồng hồ hoặc thay đổi global state, việc chạy lại hoặc parallel có thể tạo kết quả khác.

Với dữ liệu cần replay, hãy đưa dữ liệu phụ thuộc vào input hoặc gắn version/snapshot rõ ràng. Đừng để pipeline dựa vào một giá trị bên ngoài thay đổi giữa hai lần chạy mà không ghi nhận.

### 6.2. Null và Optional

Java Stream cho phép phần tử null trong một số source, nhưng nhiều operation hoặc method reference có thể ném NullPointerException. Nên xác định null semantics ở source, dùng validation rõ ràng và cân nhắc Optional.stream() khi một phép biến đổi trả về Optional.

Đừng dùng filter Objects::nonNull như cách che mọi lỗi dữ liệu mà không có policy về record bị loại.

## 7. Terminal operations và cách kết thúc pipeline

Terminal operation quyết định cách pipeline tạo kết quả hoặc thực hiện action.

### 7.1. collect và toList

toList() phù hợp khi cần lấy toàn bộ kết quả thành List. collect() phù hợp khi cần cấu trúc kết quả như Map, Set, grouping hoặc custom Collector.

```java
Map<String, List<Order>> ordersByAccount = orders.stream()
    .collect(Collectors.groupingBy(Order::accountId));
```

Collectors.groupingBy gom các order theo account ID. Kết quả là Map mà mỗi key chứa danh sách order tương ứng.

### 7.2. reduce

reduce kết hợp các phần tử thành một kết quả:

```java
int totalLength = Stream.of("data", "flow", "java")
    .mapToInt(String::length)
    .sum();

BigDecimal total = amounts.stream()
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

Phép kết hợp dùng cho reduction phải có tính kết hợp (associative) để kết quả không phụ thuộc cách chia nhóm, đặc biệt khi chạy parallel. Phép trừ hoặc phép nối chuỗi có dấu phân cách theo cách không tương thích có thể cho kết quả khác khi grouping thay đổi.

### 7.3. Short-circuit terminal operations

Một số terminal operation có thể dừng khi đã đủ thông tin:
- findFirst hoặc findAny khi tìm được phần tử phù hợp.
- anyMatch khi gặp phần tử thỏa predicate.
- allMatch khi gặp phần tử không thỏa predicate.
- noneMatch khi gặp phần tử thỏa predicate.

Short-circuit đặc biệt hữu ích với stream lớn hoặc vô hạn, nhưng không phải mọi pipeline parallel đều dừng ngay tức thì trên mọi worker. Runtime cần phối hợp để ngừng các nhánh còn lại.

## 8. Collector và mutable reduction

Collector mô tả cách gom phần tử thành một container kết quả. Nó có các thành phần chính:
- Supplier tạo container ban đầu.
- Accumulator thêm một phần tử vào container.
- Combiner gộp hai container khi cần.
- Finisher chuyển container sang kết quả cuối nếu cần.
- Characteristics mô tả tính chất như concurrent hoặc unordered.

### 8.1. Grouping và aggregation

```java
Map<String, Long> countByStatus = orders.stream()
    .collect(Collectors.groupingBy(
        Order::status,
        Collectors.counting()
    ));

Map<String, BigDecimal> amountByAccount = orders.stream()
    .collect(Collectors.groupingBy(
        Order::accountId,
        Collectors.reducing(
            BigDecimal.ZERO,
            order -> order.lines().stream()
                .map(line -> line.unitPrice().multiply(
                    BigDecimal.valueOf(line.quantity())
                ))
                .reduce(BigDecimal.ZERO, BigDecimal::add),
            BigDecimal::add
        )
    ));
```

Pipeline thứ nhất đếm số order theo trạng thái. Pipeline thứ hai tính tổng amount theo account.

### 8.2. Vì sao collect khác reduce?

reduce phù hợp để gộp các giá trị thành một kết quả theo phép toán kết hợp. collect phù hợp để tích lũy vào container có thể thay đổi như List, Set, Map hoặc cấu trúc tự định nghĩa.

Không nên viết reduce bằng cách sửa một ArrayList dùng chung trong accumulator. Khi parallel, các nhánh có thể cùng sửa một container và gây race condition hoặc kết quả sai. Hãy dùng Collector chuẩn hoặc tạo Collector đúng supplier/accumulator/combiner.

### 8.3. groupingBy và groupingByConcurrent

groupingBy thường tạo các map riêng cho các nhánh parallel rồi kết hợp chúng. groupingByConcurrent có thể dùng concurrent map và phù hợp với một số pipeline parallel không yêu cầu encounter order.

Concurrent collector không tự động nhanh hơn. Contention trên key nóng có thể làm hiệu năng kém; cần đo theo phân bố key thật.

## 9. Encounter order và semantics của thứ tự

Encounter order là thứ tự phần tử mà source xác định hoặc pipeline duy trì. List thường có thứ tự; HashSet không hứa một thứ tự ổn định theo cách ứng dụng có thể dựa vào.

Các operation có thể phụ thuộc encounter order:
- findFirst
- forEachOrdered
- limit và skip trên ordered stream
- takeWhile và dropWhile
- sorted

### 9.1. forEach và forEachOrdered

Trong parallel stream, forEach không đảm bảo action chạy theo encounter order. forEachOrdered giữ thứ tự kết quả quan sát được, nhưng có thể giảm cơ hội thực thi song song hoặc tăng coordination.

### 9.2. findFirst và findAny

findFirst cần trả phần tử đầu tiên theo encounter order nếu source có thứ tự. findAny cho phép runtime trả bất kỳ phần tử phù hợp nào, có thể thuận lợi hơn trong parallel.

Nếu nghiệp vụ không cần thứ tự, đừng áp đặt order không cần thiết. Nếu cần order, hãy giữ semantics rõ ràng thay vì dựa vào thứ tự tình cờ của worker.

### 9.3. unordered()

unordered() cho runtime biết pipeline không cần giữ encounter order từ điểm đó trở đi. Nó có thể giúp một số operation parallel như distinct hoặc limit, nhưng chỉ dùng khi thứ tự thật sự không thuộc kết quả nghiệp vụ.

## 10. Spliterator: nguồn dữ liệu và khả năng chia việc

Stream thường lấy dữ liệu qua Spliterator. Spliterator hỗ trợ:
- tryAdvance: đưa một phần tử tiếp theo cho consumer.
- forEachRemaining: duyệt phần còn lại.
- trySplit: chia một phần dữ liệu để xử lý song song.
- estimateSize: ước lượng số phần tử còn lại.
- characteristics: mô tả tính chất nguồn.

Một số characteristic quan trọng:

| Characteristic | Ý nghĩa |
|---|---|
| ORDERED | Có encounter order |
| DISTINCT | Các phần tử không trùng theo semantics của source |
| SORTED | Source có thứ tự sắp xếp |
| SIZED | Biết chính xác kích thước còn lại |
| SUBSIZED | Các phần được split cũng có size xác định |
| NONNULL | Source không chứa null |
| IMMUTABLE | Source không thay đổi trong quá trình duyệt |
| CONCURRENT | Source hỗ trợ thay đổi đồng thời theo contract |

### 10.1. Vì sao khả năng split quan trọng?

Parallel stream cần chia source thành các phần để nhiều task xử lý. ArrayList hoặc array thường chia khá hiệu quả vì có thể xác định vùng index. Một iterator hoặc source I/O tuần tự có thể khó chia cân bằng, khiến parallel stream không tăng tốc hoặc còn chậm hơn.

### 10.2. Custom Spliterator

Có thể viết custom Spliterator cho nguồn dữ liệu riêng, nhưng phải giữ đúng contract về estimate size, characteristics, splitting và traversal. Khai báo sai SIZED, SORTED hoặc CONCURRENT có thể khiến runtime tối ưu dựa trên giả định sai và làm kết quả không đúng.

Chỉ tạo custom Spliterator khi source có semantics rõ và đã đo thấy cách duyệt mặc định không phù hợp.

## 11. Parallel Stream: khi nào có lợi?

Gọi parallelStream() hoặc parallel() cho phép runtime chia công việc thành các task. Với nguồn có thể split tốt và phép tính đủ nặng, nhiều core có thể xử lý các phần tử đồng thời.

```java
long total = values.parallelStream()
    .filter(value -> value > 0)
    .mapToLong(value -> expensiveCalculation(value))
    .sum();
```

### 11.1. Điều kiện để parallel có lợi

- Source chia được thành các phần tương đối cân bằng.
- Mỗi phần tử có đủ compute để bù scheduling/combining overhead.
- Operation không phụ thuộc thứ tự hoặc có thể kết hợp đúng.
- Không có blocking I/O kéo dài chiếm worker.
- Không có shared mutable state không an toàn.
- Downstream có thể nhận output song song hoặc được combine hiệu quả.

### 11.2. Vì sao parallel có thể chậm hơn?

- Dataset nhỏ, overhead tạo và phối hợp task lớn hơn lợi ích.
- Source split kém hoặc partition skew.
- Operation quá nhẹ.
- sorted, ordered limit hoặc ordered terminal cần coordination.
- Shared resource bị contention.
- Blocking call chiếm worker trong common ForkJoinPool.
- Collector có combiner đắt.
- Garbage collection tăng do allocation hoặc boxing.

### 11.3. Common ForkJoinPool và blocking work

Parallel stream thường dùng ForkJoinPool chung của JVM. Không nên giả định mỗi pipeline có thread pool riêng. Nếu lambda thực hiện network call hoặc chờ database, worker có thể bị block và ảnh hưởng công việc khác dùng chung pool.

Với I/O bất đồng bộ, giới hạn concurrency hoặc executor chuyên dụng, API async hay reactive pipeline thường phù hợp hơn việc biến Stream thành parallel stream.

### 11.4. Parallel không đồng nghĩa distributed

Parallel stream chạy trong một JVM và dùng tài nguyên process/máy theo runtime. Nó không tự phân phối computation sang nhiều host, không cung cấp network shuffle, durable checkpoint, worker recovery hay distributed state.

## 12. Side effect và tính an toàn khi chạy song song

Một pipeline dễ reasoning khi operation chủ yếu biến đổi input thành output và không sửa state bên ngoài.

### 12.1. Tránh shared mutable state

Ví dụ nguy hiểm:

```java
List<Integer> results = new ArrayList<>();

values.parallelStream()
    .map(value -> value * 2)
    .forEach(results::add); // Không an toàn với ArrayList dùng chung.
```

Nhiều worker có thể gọi add đồng thời. Hãy dùng terminal operation có khả năng collect đúng:

```java
List<Integer> results = values.parallelStream()
    .map(value -> value * 2)
    .toList();
```

### 12.2. peek không phải nơi đặt business side effect

peek hữu ích để debug hoặc quan sát trong lúc phát triển. Không dùng nó để gửi email, ghi thanh toán, cập nhật database hoặc thực hiện side effect mà ứng dụng bắt buộc phải hoàn thành.

Pipeline có thể short-circuit, operation có thể bị tối ưu bỏ qua trong một số trường hợp, hoặc pipeline có thể không được terminal operation kích hoạt.

### 12.3. Không dựa vào thứ tự side effect

Trong parallel stream, action có thể chạy đồng thời và theo thứ tự khác encounter order. Nếu side effect cần thứ tự, transaction hoặc retry semantics, hãy mô hình hóa rõ bằng cơ chế phù hợp thay vì dựa vào forEach.

## 13. Stream chỉ dùng một lần

Một Stream pipeline được tiêu thụ bởi terminal operation. Sau khi đã gọi terminal operation, không được dùng lại Stream đó.

```java
Stream<String> stream = names.stream();

long count = stream.count();

// Sai: stream đã được tiêu thụ.
List<String> copy = stream.toList();
```

Nếu cần chạy hai phép tính độc lập, tạo hai Stream từ source có thể duyệt lại:

```java
long count = names.stream().count();

List<String> sorted = names.stream()
    .sorted()
    .toList();
```

Không phải source nào cũng có thể mở lại. File, network response hoặc generator có thể là nguồn một lần hoặc cần quản lý resource riêng. Nếu cần nhiều lần xử lý, hãy cân nhắc materialize dữ liệu hoặc thiết kế source có thể tạo Stream mới an toàn.

## 14. Stream hữu hạn, vô hạn và short-circuit

Stream.generate và Stream.iterate có thể tạo stream vô hạn. Pipeline cần giới hạn số phần tử hoặc dùng terminal operation có thể short-circuit.

```java
List<Long> firstSquares = Stream.iterate(1L, n -> n + 1)
    .map(n -> n * n)
    .limit(10)
    .toList();
```

### 14.1. limit và findFirst

limit(n) giới hạn số phần tử được phát ra downstream. Trên parallel ordered stream, việc bảo đảm đúng phần tử đầu tiên có thể cần coordination. Nếu không cần encounter order, có thể cân nhắc unordered() trước một số operation sau khi xác nhận semantics.

### 14.2. anyMatch và noneMatch

Các terminal operation này có thể kết thúc sớm khi kết quả đã được quyết định. Với nguồn vô hạn, short-circuit có thể giúp pipeline kết thúc nếu điều kiện được thỏa hoặc bị bác bỏ sau một số hữu hạn phần tử.

Nếu điều kiện không bao giờ đạt và source vô hạn, pipeline có thể chạy mãi. Cần đặt timeout hoặc giới hạn ở tầng điều phối khi nghiệp vụ yêu cầu.

## 15. Resource management và exception

### 15.1. Đóng Stream gắn với I/O

Một số Stream giữ tài nguyên bên ngoài, ví dụ Files.lines. Hãy dùng try-with-resources:

```java
try (Stream<String> lines = Files.lines(Path.of("orders.csv"))) {
    long paidOrders = lines
        .filter(line -> line.contains(",PAID,"))
        .count();

    System.out.println("Paid orders=" + paidOrders);
}
```

Terminal operation không thay thế việc đóng resource. Với Stream có onClose hoặc resource bên ngoài, phải bảo đảm close() được gọi.

### 15.2. Exception trong lambda

Các functional interface chuẩn của Stream không khai báo checked exception. Nếu operation gọi API có checked exception, cần xử lý hoặc chuyển đổi exception có chủ đích. Đừng bắt exception rồi trả null hoặc bỏ qua lỗi mà không có policy.

Runtime exception thường được truyền ra khỏi terminal operation. Trong parallel pipeline, lỗi ở một nhánh có thể làm terminal operation thất bại; không nên giả định các nhánh khác đã dừng tức thì hoặc side effect đã rollback.

### 15.3. Retry không tự có trong Stream

Nếu một phần tử lỗi, Stream không cung cấp cơ chế retry bền vững, dead-letter, offset commit hay resume từ checkpoint. Có thể viết retry trong lambda, nhưng retry đó chỉ là logic cục bộ và phải tự quản lý timeout, idempotency, số lần thử và lỗi cuối.

## 16. Ví dụ Java 17: pipeline doanh thu theo account

Ví dụ sau mô hình hóa order có nhiều line item. Pipeline lọc order đã thanh toán, làm phẳng các line, tính amount từng line và gom doanh thu theo account.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class OrderRevenuePipeline {
    record Line(String sku, int quantity, BigDecimal unitPrice) {}

    record Order(
        long id,
        String accountId,
        String status,
        List<Line> lines
    ) {}

    record AccountAmount(String accountId, BigDecimal amount) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(1, "A-100", "PAID", List.of(
                new Line("BOOK", 2, new BigDecimal("12.50")),
                new Line("PEN", 3, new BigDecimal("1.20"))
            )),
            new Order(2, "B-200", "CANCELLED", List.of(
                new Line("BAG", 1, new BigDecimal("35.00"))
            )),
            new Order(3, "A-100", "PAID", List.of(
                new Line("MUG", 1, new BigDecimal("8.00"))
            )),
            new Order(4, "B-200", "PAID", List.of(
                new Line("NOTEBOOK", 4, new BigDecimal("3.50"))
            ))
        );

        Map<String, BigDecimal> revenueByAccount = orders.stream()
            .filter(order -> "PAID".equals(order.status()))
            .flatMap(order -> order.lines().stream()
                .map(line -> new AccountAmount(
                    order.accountId(),
                    line.unitPrice().multiply(
                        BigDecimal.valueOf(line.quantity())
                    )
                )))
            .collect(Collectors.groupingBy(
                AccountAmount::accountId,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    AccountAmount::amount,
                    BigDecimal::add
                )
            ));

        revenueByAccount.forEach((account, amount) ->
            System.out.println(account + " -> " + amount)
        );
    }
}
```

Lưu thành **OrderRevenuePipeline.java**, biên dịch bằng **javac OrderRevenuePipeline.java** và chạy **java OrderRevenuePipeline** với JDK 17 trở lên.

### 16.1. Đọc pipeline theo từng bước

1. orders.stream() tạo source từ List.
2. filter loại order không ở trạng thái PAID.
3. flatMap biến mỗi order thành stream các line item.
4. map tạo AccountAmount cho mỗi line, nhân đơn giá với số lượng.
5. groupingBy gom theo account ID.
6. reducing cộng amount trong từng nhóm.
7. collect kích hoạt pipeline và trả Map.

### 16.2. Kết quả mong đợi

- Account A-100 có doanh thu 36.60.
- Account B-200 có doanh thu 14.00.
- Order CANCELLED không đóng góp vào kết quả.

BigDecimal được dùng cho tiền để tránh sai số nhị phân của double. Trong hệ thống thật, cần xác định currency, scale, rounding mode và cách xử lý refund/discount/tax.

## 17. Khi nào Java Stream phù hợp với dataflow?

Java Stream hữu ích khi dữ liệu có thể được duyệt từ source trong một process và phép tính có dạng biến đổi/tổng hợp rõ ràng.

Phù hợp với:
- Xử lý collection hoặc array trong bộ nhớ.
- ETL nhỏ hoặc batch vừa phải trong một JVM.
- Làm sạch, lọc, ánh xạ và tổng hợp dữ liệu.
- Tính toán song song trên source có thể split tốt.
- Xây dựng biểu thức biến đổi gọn và dễ kiểm thử.

Cần cân nhắc giải pháp khác khi:
- Input là stream vô hạn cần chạy liên tục.
- Cần demand/backpressure xuyên nhiều stage.
- Có nhiều network service và async I/O.
- Cần stateful window, event-time và watermark.
- Cần phân phối qua nhiều host.
- Cần checkpoint, replay, retry bền vững và recovery.
- Cần quản lý offset, exactly-once hoặc durable queue.

## 18. Phân biệt Java Stream, CompletableFuture và Reactive Streams

Ba API có thể xuất hiện trong cùng một ứng dụng nhưng giải quyết các bài toán khác nhau.

| Công cụ | Mô hình chính | Phù hợp với |
|---|---|---|
| Java Stream | Chuỗi biến đổi trên phần tử được duyệt | Collection/batch trong một process |
| CompletableFuture | Kết quả bất đồng bộ và dependency giữa các tác vụ | Gọi API, compose async result |
| Reactive Streams / Flow | Publisher–Subscriber với demand và backpressure | Luồng bất đồng bộ, kiểm soát số phần tử đang phát |
| Dataflow engine phân tán | Graph operator, state, partition và runtime coordination | Pipeline phân tán, stateful, recovery |

### 18.1. Java Stream không phải Reactive Stream

Java Stream thường được terminal operation kéo dữ liệu qua pipeline. Reactive Streams dùng Publisher/Subscriber và demand, nơi Subscriber yêu cầu số phần tử muốn nhận qua subscription.

parallelStream() không tạo ra protocol demand và không cung cấp backpressure giữa các hệ thống. Parallelism là cách chia computation, còn backpressure là cơ chế điều tiết tốc độ phát/nhận.

### 18.2. CompletableFuture không phải pipeline collection

CompletableFuture biểu diễn kết quả sẽ có trong tương lai. Các operation như thenApply, thenCompose và thenCombine tạo dependency giữa tác vụ async. Nó không tự cung cấp một luồng phần tử có demand hoặc window state.

### 18.3. Kết hợp có chủ đích

Một ứng dụng có thể dùng Stream để biến đổi collection nhỏ sau khi nhận kết quả từ CompletableFuture. Hoặc dùng reactive pipeline để xử lý luồng event liên tục rồi chuyển một batch hữu hạn thành Stream để tính toán cục bộ.

Điểm quan trọng là chọn abstraction theo semantics: dữ liệu hữu hạn hay vô hạn, synchronous hay asynchronous, có demand/backpressure hay không, state/recovery nằm ở đâu.

## 19. Các lỗi thường gặp khi viết Stream pipeline

**Quên terminal operation.** Intermediate operations chỉ mô tả pipeline; không có terminal operation thì thường không có traversal.

**Dùng lại Stream.** Stream đã được terminal operation tiêu thụ thì không thể dùng lại.

**Đặt side effect trong peek.** Short-circuit hoặc pipeline chưa chạy có thể khiến action không xảy ra như mong đợi.

**Sửa collection nguồn khi đang duyệt.** Thay đổi source ngoài contract có thể gây lỗi hoặc kết quả không xác định.

**Dùng parallel cho tác vụ nhỏ.** Scheduling và combine overhead có thể lớn hơn lợi ích.

**Dùng shared mutable state trong forEach.** Có thể tạo race condition khi chạy parallel.

**Dùng reduce với phép gộp không associative.** Kết quả có thể thay đổi khi runtime chia nhóm phần tử.

**Dùng sorted hoặc distinct trên dữ liệu rất lớn mà không tính memory.** Stateful stage có thể cần giữ nhiều phần tử.

**Giả định thứ tự trong parallel forEach.** Dùng forEachOrdered khi thứ tự là yêu cầu, hoặc loại bỏ order khi semantics cho phép.

**Gọi blocking I/O trong common ForkJoinPool.** Worker có thể bị giữ và ảnh hưởng pipeline khác.

**Không đóng Files.lines.** Resource như file descriptor có thể bị giữ lâu hơn cần thiết.

**Dùng Stream cho job cần checkpoint/retry bền vững.** Stream API không tự lưu offset, state hay tiến độ.

## 20. Quy trình thiết kế và tối ưu một Stream pipeline

### Bước 1 — Xác định source và kích thước

Nguồn là Collection, array, file, generator hay I/O? Dữ liệu hữu hạn hay vô hạn? Có thể duyệt lại không? Source có encounter order và Spliterator tốt không?

### Bước 2 — Viết rõ semantics

Xác định filter, mapping, grouping, ordering, duplicate, null, exception và side effect. Mỗi operation cần có lý do nghiệp vụ.

### Bước 3 — Đặt filter và projection hợp lý

Loại record sớm nếu phép lọc an toàn và có tính chọn lọc. Chỉ tạo object/field thật sự cần thiết. Không đổi thứ tự các phép biến đổi nếu semantics không tương đương.

### Bước 4 — Nhận diện stateful stage

Đánh dấu distinct, sorted, limit, skip và các operation cần state. Ước lượng memory và latency nếu nguồn lớn.

### Bước 5 — Chọn collect hay reduce

Dùng reduce cho phép gộp associative. Dùng Collector cho List, Map, grouping, partitioning hoặc mutable container.

### Bước 6 — Xác định yêu cầu thứ tự

Chỉ giữ encounter order khi nghiệp vụ cần. unordered() có thể giúp parallel operation nhưng phải chứng minh thứ tự không ảnh hưởng output.

### Bước 7 — Đo sequential trước

Đo throughput, allocation, GC và latency với dữ liệu đại diện. Không mặc định parallel nhanh hơn.

### Bước 8 — Thử parallel có kiểm soát

So sánh stream() và parallelStream() cùng input, warm-up và môi trường. Đo CPU, wall-clock, contention, tail latency và memory.

### Bước 9 — Kiểm tra correctness và failure

So sánh output, duplicate, exception, side effect và resource closure. Nếu job cần resume/replay, thiết kế checkpoint hoặc durable source ở tầng khác.

### Bước 10 — Ghi lại giới hạn

Ghi rõ kích thước input, JDK version, source type, parallelism, memory và số đo. Một kết quả benchmark trên ArrayList trong RAM không đại diện cho File, network source hay distributed stream.

## 21. Checklist trước khi đưa Stream pipeline vào production

1. **Source:** dữ liệu đến từ đâu, hữu hạn hay vô hạn, có thể duyệt lại không?
2. **Lifecycle:** ai sở hữu và đóng Stream/resource?
3. **Laziness:** terminal operation nào kích hoạt pipeline?
4. **Transformations:** map/filter/flatMap có giữ đúng semantics?
5. **Stateful stages:** distinct/sorted/limit có cần memory lớn?
6. **Ordering:** encounter order có phải yêu cầu nghiệp vụ?
7. **Reduction:** combiner có associative và identity có đúng?
8. **Collector:** có dùng container an toàn cho parallel?
9. **Side effects:** lambda có sửa state chung hoặc gọi dịch vụ bên ngoài?
10. **Parallelism:** source split có tốt và workload đủ nặng?
11. **Blocking:** có I/O chặn worker trong common pool?
12. **Exceptions:** lỗi được truyền, phân loại và xử lý thế nào?
13. **Resource:** file/network resource có được close?
14. **Scale:** memory, allocation và GC có phù hợp kích thước input?
15. **Recovery:** có cần offset, checkpoint, retry hoặc durable replay?
16. **Backpressure:** upstream có thể bị điều tiết theo demand không?
17. **Measurement:** đã benchmark sequential/parallel bằng workload đại diện?

Java Stream giúp biểu diễn chuỗi biến đổi dữ liệu thành một pipeline rõ ràng: source cung cấp phần tử, intermediate operations mô tả các bước xử lý và terminal operation kích hoạt traversal. Lazy evaluation giúp tránh collection trung gian và hỗ trợ short-circuit; Spliterator cung cấp cơ chế duyệt/chia nguồn; Collector và reduction tạo kết quả. Parallel stream có thể tăng tốc phép tính độc lập trên source chia tốt, nhưng vẫn chạy trong một JVM và cần chú ý thứ tự, side effect, stateful operation và blocking. Khi bài toán cần luồng vô hạn, demand/backpressure, async coordination, checkpoint hoặc recovery phân tán, hãy chuyển sang abstraction/runtime có những semantics đó thay vì kỳ vọng Java Stream tự cung cấp chúng.
