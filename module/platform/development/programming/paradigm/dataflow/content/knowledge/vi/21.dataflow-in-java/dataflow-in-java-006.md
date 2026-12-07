# Reduce, collect và yêu cầu kết hợp kết quả đúng

## 1. Vì sao Dataflow cần reduce và collect?

Trong **Dataflow Programming**, dữ liệu đi qua các operator theo một graph. Nhiều pipeline không dừng ở việc biến đổi từng record mà cần tổng hợp nhiều record thành một kết quả: tính tổng doanh thu, đếm số đơn hàng, tìm giá trị lớn nhất, gom sự kiện theo khách hàng hoặc tạo cấu trúc kết quả để ghi ra sink.

Hai thao tác quan trọng trong Java Stream API là:

- **reduce:** kết hợp nhiều phần tử thành một giá trị tổng hợp bằng một phép toán.
- **collect:** tích lũy nhiều phần tử vào một result container như List, Set, Map hoặc cấu trúc tùy chỉnh.

Khi stream chạy tuần tự, ta thường thấy kết quả đúng ngay cả với một phép kết hợp được viết tùy tiện. Khi stream chạy song song, runtime chia dữ liệu thành các phần, xử lý từng phần rồi ghép kết quả trung gian. Nếu phép toán không đáp ứng các luật kết hợp, kết quả có thể phụ thuộc cách chia partition và thứ tự ghép.

```mermaid
flowchart TB
    I["Input stream"] --> S["Split into partitions"]
    S --> P1["Partial reduction 1"]
    S --> P2["Partial reduction 2"]
    S --> P3["Partial reduction 3"]
    P1 --> C["Combine partial results"]
    P2 --> C
    P3 --> C
    C --> O["Final result"]
```

Vì vậy, khi thiết kế reduction, câu hỏi quan trọng là: **có thể chia dữ liệu thành các nhóm bất kỳ, tổng hợp từng nhóm rồi ghép lại mà vẫn giữ đúng ý nghĩa không?**

## 2. Reduce và collect khác nhau ở đâu?

| Tiêu chí | reduce | collect |
| --- | --- | --- |
| Mục đích | Tạo một giá trị tổng hợp. | Tích lũy phần tử vào container. |
| Kết quả | Một giá trị hoặc Optional. | Container hoặc kết quả sau finisher. |
| Phép xử lý | Identity, accumulator, combiner. | Supplier, accumulator, combiner, finisher. |
| Trường hợp điển hình | Sum, min, max, product, kết hợp giá trị bất biến. | List, Set, Map, grouping, thống kê nhiều trường. |
| Mutable result | Không phù hợp để tự mutate identity trong reduce. | Được thiết kế cho mutable reduction qua container riêng. |
| Parallel | Cần phép kết hợp hợp lệ và associative. | Cần supplier/accumulator/combiner tuân theo Collector contract. |

Quy tắc thực tế:

- Nếu kết quả là một scalar hoặc một giá trị bất biến, cân nhắc reduce hoặc các phép chuyên biệt như sum/min/max.
- Nếu cần xây List, Map, Set hoặc object mutable, dùng collect.
- Nếu cần nhiều thống kê từ cùng một lần duyệt, dùng Collector hoặc collector composition.

## 3. Phép kết hợp và tính kết hợp (associativity)

Một phép toán nhị phân ký hiệu là ⊕ có tính kết hợp nếu:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

Ví dụ phép cộng số nguyên không tràn:

\[
(2+3)+4=2+(3+4)=9
\]

Vì tính kết hợp, runtime có thể chia thành các nhóm:

```text
Sequential:
  ((2 + 3) + 4) + 5 = 14

Parallel:
  left  = 2 + 3 = 5
  right = 4 + 5 = 9
  final = 5 + 9 = 14
```

Phép trừ không có tính kết hợp:

\[
(10-3)-2=5
\]

\[
10-(3-2)=9
\]

Hai cách đặt ngoặc cho kết quả khác nhau. Nếu runtime chia partition rồi ghép partial result bằng phép trừ, kết quả có thể khác lần chạy tuần tự.

### 3.1. Associative không đồng nghĩa với commutative

Phép toán **commutative (giao hoán)** thỏa:

\[
a\oplus b=b\oplus a
\]

Phép cộng số nguyên thường vừa associative vừa commutative. Nối chuỗi có tính associative:

\[
("a"+"b")+"c"="a"+("b"+"c")
\]

nhưng không commutative vì "ab" khác "ba".

Điều này quan trọng:

- **Associativity** cho phép đổi cách đặt nhóm/ngoặc khi chia dữ liệu.
- **Commutativity** cho phép đổi thứ tự các nhóm mà không đổi kết quả.

Một reduction có thể associative nhưng không commutative, miễn runtime giữ đúng encounter order theo contract. Nếu stream bị unordered hoặc hệ thống phân tán ghép kết quả theo thứ tự bất kỳ, cần phép toán chịu được việc đổi thứ tự hoặc phải mang sequence/order metadata.

### 3.2. Identity (phần tử đơn vị)

Phần tử identity e của phép toán ⊕ phải thỏa:

\[
e\oplus a=a\quad\text{và}\quad a\oplus e=a
\]

Ví dụ:

| Phép toán | Identity |
| --- | --- |
| Cộng | 0 |
| Nhân | 1 |
| Nối chuỗi | Chuỗi rỗng |
| Hợp tập hợp | Tập rỗng |
| Lấy min trên miền có giới hạn | Giá trị lớn nhất của miền, nếu được định nghĩa phù hợp |

Identity phải phù hợp với chính phép kết hợp được dùng. Dùng 1 làm identity cho phép cộng hoặc 0 làm identity cho phép nhân sẽ làm sai kết quả.

### 3.3. Reduction cần các luật nào?

Để chia nhỏ dữ liệu và ghép lại an toàn, cần:

1. Phép accumulator/combiner có tính kết hợp.
2. Identity thực sự trung hòa phép kết hợp.
3. Nếu đổi thứ tự có thể xảy ra, phép toán phải giao hoán hoặc phải giữ ordering contract.
4. Phép toán không phụ thuộc trạng thái ngoài thay đổi theo thứ tự gọi.
5. Cùng một phần tử không được gây side effect lặp ngoài ý muốn.

## 4. Các overload của Stream.reduce

Java Stream API cung cấp ba dạng chính:

### 4.1. reduce(identity, accumulator)

```java
int total = List.of(2, 3, 4)
        .stream()
        .reduce(0, Integer::sum);
```

- Identity là 0.
- Accumulator kết hợp giá trị hiện tại với phần tử tiếp theo.
- Kết quả luôn có giá trị identity kể cả khi stream rỗng.

Với parallel stream, accumulator phải associative, stateless và non-interfering; identity phải là identity đúng cho phép toán.

### 4.2. reduce(accumulator)

```java
Optional<Integer> maximum = List.of(7, 2, 9, 4)
        .parallelStream()
        .reduce(Integer::max);
```

Không có identity được truyền vào. Stream rỗng trả về Optional.empty(); stream có phần tử trả Optional chứa kết quả. Accumulator vẫn phải associative, stateless và non-interfering.

### 4.3. reduce(identity, accumulator, combiner)

```java
int totalLength = List.of("data", "flow", "java")
        .parallelStream()
        .reduce(
                0,
                (partial, word) -> partial + word.length(),
                Integer::sum
        );
```

Ba tham số:

- **identity:** giá trị bắt đầu cho mỗi phép reduction và identity của combiner.
- **accumulator:** đưa một phần tử input vào kết quả trung gian.
- **combiner:** ghép hai kết quả trung gian thành một kết quả.

Ngoài tính kết hợp của accumulator và combiner, accumulator và combiner phải tương thích. Với identity u và input t, kết hợp kết quả accumulator của t vào u phải tương đương với việc áp dụng accumulator trực tiếp lên u và t:

\[
combiner(u, accumulator(identity,t))=accumulator(u,t)
\]

Đây là điều kiện giúp kết quả tính theo từng partition tương đương với cách xử lý input liên tục.

### 4.4. Ví dụ ghép chuỗi

Nối chuỗi là associative và chuỗi rỗng là identity:

```java
String joined = List.of("data", "flow", "java")
        .parallelStream()
        .reduce("", String::concat, String::concat);
```

Nếu stream có encounter order và reduction giữ order, kết quả là **dataflowjava**. Tuy nhiên, nối chuỗi bằng reduce thường tạo nhiều object trung gian và có thể tốn chi phí copy. Với mục tiêu ghép chuỗi, nên dùng:

```java
String joined = List.of("data", "flow", "java")
        .stream()
        .collect(java.util.stream.Collectors.joining());
```

Collector chuyên biệt thường biểu đạt đúng ý định và cho runtime cơ hội tối ưu tốt hơn.

## 5. Vì sao phép trừ làm parallel reduce sai?

Xét:

```java
int result = List.of(10, 3, 2)
        .parallelStream()
        .reduce(0, (left, right) -> left - right);
```

Phép trừ vi phạm hai điều kiện:

- 0 không phải identity hai phía của phép trừ: 0 - 10 khác 10.
- Phép trừ không associative.

Vì vậy, kết quả không được bảo đảm tương đương cách chạy tuần tự. Một runtime có thể chia list thành các phần khác nhau, khiến cách ghép khác nhau.

Không sửa lỗi bằng cách tăng parallelism, đổi thread pool hoặc chạy thử nhiều lần rồi chọn kết quả mong muốn. Phải sửa phép toán hoặc đổi thuật toán.

Nếu yêu cầu nghiệp vụ là tính tổng có dấu, hãy dùng phép cộng:

```java
int net = amounts.parallelStream()
        .reduce(0, Integer::sum);
```

Nếu cần tính một biểu thức có thứ tự như phép trừ tuần tự, có thể dùng stream tuần tự hoặc thiết kế thuật toán có biểu diễn trạng thái/sequence phù hợp. Không giả định mọi phép toán có thể được phân phối tùy ý.

## 6. Overflow và số học thực tế

Phép cộng số nguyên Java có overflow theo modulo 2^32 với int hoặc 2^64 với long. Về mặt bit pattern, phép cộng wrap-around vẫn associative. Tuy nhiên, kết quả có thể không còn mang ý nghĩa số học nghiệp vụ nếu tổng vượt miền biểu diễn.

Ví dụ:

```java
long total = amounts.stream()
        .mapToLong(Long::longValue)
        .sum();
```

Nếu tổng có thể vượt giới hạn long, hãy dùng BigInteger hoặc kiểm tra miền dữ liệu. Lưu ý rằng Math.addExact có thể ném ArithmeticException ở một thứ tự nhóm trung gian nhưng không ném ở thứ tự khác, dù tổng toán học cuối cùng nằm trong miền long. Nếu dùng parallel reduction, hành vi exception cũng cần được thiết kế và kiểm thử rõ.

### 6.1. Floating-point không có tính kết hợp chính xác

Số thực dấu phẩy động có độ chính xác hữu hạn. Vì vậy:

\[
(a+b)+c
\]

có thể khác:

\[
a+(b+c)
\]

do rounding ở từng bước. Parallel sum có thể khác vài bit so với sequential sum dù cùng dữ liệu.

Với telemetry hoặc machine learning, sai khác nhỏ có thể chấp nhận được nếu có tolerance. Với tiền tệ, nên dùng số nguyên đơn vị nhỏ nhất (ví dụ cents) hoặc BigDecimal với scale/rounding policy được xác định rõ. Không dùng double để biểu diễn số tiền cần chính xác thập phân.

## 7. Mutable reduction: vì sao không dùng reduce để tạo List?

Một lỗi phổ biến là dùng reduce với một ArrayList mutable:

```java
List<String> names = words.parallelStream().reduce(
        new ArrayList<>(),
        (list, word) -> {
            list.add(word);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
);
```

Đoạn code này vi phạm ý nghĩa của identity trong reduce. Giá trị identity được truyền vào là một object cụ thể, không phải supplier tạo container mới cho từng partition. Khi accumulator mutate object đó, các nhánh reduction có thể cùng tham chiếu hoặc làm thay đổi cùng một container. Kết quả có thể sai, phụ thuộc implementation hoặc gặp race condition.

Ngay cả khi chạy tuần tự thấy hoạt động, đó không phải một mutable reduction hợp lệ cho parallel stream.

### 7.1. Dùng collect để tích lũy container

```java
List<String> names = words.parallelStream().collect(
        ArrayList::new,
        ArrayList::add,
        ArrayList::addAll
);
```

Ở đây:

- Supplier tạo container mới cho mỗi vùng reduction cần thiết.
- Accumulator thêm một phần tử vào container tương ứng.
- Combiner ghép các container partial.

Runtime quản lý các container trung gian và việc ghép chúng theo Collector contract. Đây là cách phù hợp cho mutable reduction.

### 7.2. collect không có nghĩa là mọi accumulator đều được gọi đồng thời trên một container

Với collector thông thường không có đặc tính CONCURRENT, runtime có thể tạo nhiều container độc lập rồi ghép. Accumulator không cần thread-safe nếu mỗi container chỉ được một luồng sử dụng tại một thời điểm theo contract.

Chỉ khai báo CONCURRENT khi accumulator thực sự an toàn khi nhiều thread cùng cập nhật một result container. Khai báo sai có thể tạo race condition.

## 8. Collector contract

Một Collector gồm bốn hàm và một tập characteristics:

| Thành phần | Vai trò |
| --- | --- |
| Supplier | Tạo result container mới. |
| Accumulator | Thêm một input element vào container. |
| Combiner | Ghép hai container partial. |
| Finisher | Chuyển container trung gian thành kết quả cuối. |
| Characteristics | Khai báo tính chất như CONCURRENT, UNORDERED, IDENTITY_FINISH. |

Collector phải thỏa các luật:

### 8.1. Identity constraint

Ghép một container partial với một container rỗng mới tạo từ supplier phải tương đương với chính container partial đó.

Nói cách khác, supplier cung cấp trạng thái ban đầu trung hòa đối với combiner. Không được để combiner làm mất dữ liệu khi ghép với container rỗng.

### 8.2. Associativity constraint

Chia input thành các nhóm khác nhau, accumulate từng nhóm rồi combine phải tạo kết quả tương đương với việc accumulate toàn bộ input theo encounter order khi collector yêu cầu giữ order.

Ví dụ List collector phải giữ thứ tự phần tử của ordered stream. Combiner cần nối container bên phải vào sau container bên trái, không đảo ngược.

### 8.3. Finisher constraint

Finisher chuyển accumulation type A thành result type R. Kết quả sau finisher phải tương đương dù dữ liệu được tích lũy tuần tự hay qua nhiều container partial được combine.

Nếu có characteristic IDENTITY_FINISH, accumulation type và result type tương thích để finisher có thể được bỏ qua.

## 9. Các Collector characteristics

Java định nghĩa ba characteristic quan trọng:

| Characteristic | Ý nghĩa |
| --- | --- |
| IDENTITY_FINISH | Finisher là phép identity và có thể bỏ qua. |
| UNORDERED | Collector không cam kết giữ encounter order. |
| CONCURRENT | Accumulator có thể được gọi đồng thời trên cùng result container. |

### 9.1. IDENTITY_FINISH

Collector tích lũy trực tiếp vào List và trả lại chính List đó thường có identity finisher. Nếu finisher phải chuyển mutable builder thành immutable result, không thể khai báo IDENTITY_FINISH.

### 9.2. UNORDERED

Set collector thường không cam kết encounter order. Với stream ordered, collector vẫn có thể trả Set mà thứ tự iteration không được bảo đảm. Nếu nghiệp vụ cần thứ tự, dùng List hoặc cấu trúc có order contract.

### 9.3. CONCURRENT

CONCURRENT cho phép nhiều thread gọi accumulator trên cùng result container. Với parallel stream, concurrent reduction được dùng khi collector có CONCURRENT và stream không ordered hoặc collector cũng UNORDERED.

Một ConcurrentHashMap hoặc LongAdder có thể hỗ trợ concurrent accumulation, nhưng cần thiết kế key/value semantics đúng. Không gắn CONCURRENT cho ArrayList hoặc HashMap thông thường rồi kỳ vọng runtime tự khóa.

## 10. Dùng Collectors có sẵn

Java cung cấp nhiều collector để tránh tự viết phép tích lũy:

```java
long count = events.stream()
        .collect(java.util.stream.Collectors.counting());

Map<String, Long> countByType = events.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Event::type,
                java.util.stream.Collectors.counting()
        ));

Map<String, Long> revenueByCustomer = events.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Event::customerId,
                java.util.stream.Collectors.summingLong(
                        Event::amountCents
                )
        ));
```

Các collector composition như groupingBy + counting/summingLong giúp mô tả rõ cấu trúc kết quả. Runtime có thể quản lý partial map rồi combine.

### 10.1. groupingBy và groupingByConcurrent

- **groupingBy:** tạo Map nhóm theo classifier; khi chạy parallel, các map partial thường cần được merge.
- **groupingByConcurrent:** tạo concurrent map và có thể tận dụng concurrent reduction khi stream/collector phù hợp.

groupingByConcurrent thường không giữ encounter order. Nó có thể nhanh hơn khi key phân bố đủ đều và cập nhật concurrent hiệu quả. Nếu một key chiếm phần lớn input, nhiều thread có thể tranh chấp cùng bucket/value và làm giảm lợi ích.

### 10.2. toMap và merge function

```java
Map<String, Long> latestVersion = events.stream()
        .collect(java.util.stream.Collectors.toMap(
                Event::customerId,
                Event::version,
                Math::max
        ));
```

Merge function xử lý trường hợp nhiều record cùng key. Nếu stream parallel, merge function phải có semantics phù hợp với việc kết hợp partial map. Math.max associative và commutative, nên phù hợp để giữ version lớn nhất.

Không nên dùng merge function kiểu cộng dồn side effect ngoài map hoặc phụ thuộc thứ tự gọi.

## 11. Viết Collector tùy chỉnh

Ví dụ tạo collector tính count, sum và maximum trong một lần duyệt:

```java
import java.util.stream.Collector;

record Metrics(long count, long sum, long max) {}

final class MetricsAccumulator {
    long count;
    long sum;
    long max = Long.MIN_VALUE;

    void add(long value) {
        count++;
        sum += value;
        max = Math.max(max, value);
    }

    MetricsAccumulator combine(MetricsAccumulator other) {
        count += other.count;
        sum += other.sum;
        max = Math.max(max, other.max);
        return this;
    }

    Metrics finish() {
        return new Metrics(count, sum, count == 0 ? 0 : max);
    }
}

Collector<Long, MetricsAccumulator, Metrics> metricsCollector =
        Collector.of(
                MetricsAccumulator::new,
                MetricsAccumulator::add,
                MetricsAccumulator::combine,
                MetricsAccumulator::finish
        );
```

Collector này dùng một mutable accumulator riêng cho mỗi partial reduction. Combiner ghép count, sum và max theo các phép toán tương ứng. Finisher tạo kết quả Metrics cuối.

### 11.1. Xử lý stream rỗng

Trong ví dụ trên, max được quy ước là 0 nếu không có phần tử. Quy ước này chỉ đúng nếu miền nghiệp vụ chấp nhận 0 làm giá trị mặc định. Nếu cần phân biệt "không có dữ liệu" với "maximum bằng 0", hãy trả OptionalLong hoặc lưu cờ hasValue.

### 11.2. Overflow của sum

Accumulator trên dùng long và phép cộng wrap-around. Nếu miền nghiệp vụ có thể vượt Long.MAX_VALUE, thay sum bằng BigInteger hoặc kiểm tra overflow theo contract. Nếu cần kiểm tra chính xác, hãy định nghĩa rõ exception behavior trong parallel execution.

### 11.3. Không khai báo CONCURRENT tùy tiện

Collector trên không khai báo CONCURRENT. Mỗi accumulator mutable được dùng riêng rồi combine. Đây là thiết kế đơn giản, thường dễ chứng minh đúng hơn so với dùng một object dùng chung cho nhiều thread.

## 12. Ordered stream và unordered stream

Stream có thể có encounter order, ví dụ List stream. Một số nguồn như HashSet không có thứ tự encounter được bảo đảm. Các thao tác như unordered() có thể bỏ yêu cầu giữ order để runtime có thêm tự do tối ưu.

| Yêu cầu | Hệ quả |
| --- | --- |
| Giữ encounter order | Combiner/collector phải ghép theo thứ tự đúng. |
| Không yêu cầu order | Có thể cho phép reorder nếu semantics collector hỗ trợ. |
| Kết quả cần deterministic | Tránh phụ thuộc scheduling hoặc tie không xác định. |
| Chỉ cần aggregate commutative | Có thể combine partial theo nhiều thứ tự. |

Nối chuỗi là associative nhưng không commutative. List collection cần giữ order. Sum số nguyên trong miền không overflow là commutative và associative. Min/max có thể associative; nếu nhiều phần tử bằng nhau theo comparator nhưng khác identity, muốn chọn object cụ thể ổn định cần tie-breaker.

## 13. Partitioned reduction trong dataflow phân tán

Ý tưởng reduction không chỉ áp dụng trong một JVM. Một engine phân tán thường:

1. Chia input thành nhiều partition.
2. Tính partial aggregate tại worker.
3. Gửi partial result tới reducer hoặc partition đích.
4. Combine các partial result.
5. Ghi final result.

```mermaid
flowchart TB
    S["Distributed input"] --> P["Partition"]
    P --> W1["Worker 1<br/>partial sum"]
    P --> W2["Worker 2<br/>partial sum"]
    P --> W3["Worker 3<br/>partial sum"]
    W1 --> R["Final reducer"]
    W2 --> R
    W3 --> R
    R --> O["Sink"]
```

Nếu phép combine associative và identity đúng, số worker và cách chia partition không làm thay đổi kết quả logic (trong phạm vi số học được chọn). Nếu không, kết quả có thể thay đổi theo topology hoặc lịch chạy.

### 13.1. Map-side combine

Worker có thể aggregate cục bộ trước khi shuffle. Ví dụ 1 triệu event nhưng chỉ 100 customer trên một partition: thay vì gửi 1 triệu record qua network, worker có thể gửi khoảng 100 partial sums.

Điều này giảm network và số record ở downstream. Nó chỉ an toàn khi partial aggregate có thể combine đúng và không làm mất thông tin cần thiết cho bước sau.

### 13.2. Hot key trong reduction

Nếu một key chiếm phần lớn dữ liệu, reducer của key đó có thể trở thành bottleneck. Với sum/count, có thể dùng local partial aggregate hoặc salting rồi merge. Với state cần tuần tự như balance ledger, không được chia tùy tiện nếu không có cơ chế bảo toàn invariant.

### 13.3. Exactly-once và reduction state

Associativity bảo đảm cách ghép toán học; nó không tự bảo đảm event không bị xử lý hai lần. Distributed reduction vẫn cần checkpoint, offset coordination, idempotent sink hoặc transaction để xử lý replay/duplicate.

## 14. Reduction với nhiều trường và phép kết hợp có cấu trúc

Khi cần nhiều thống kê, không nên tạo nhiều pipeline duyệt cùng stream nếu có thể gom vào một accumulator:

```java
record Order(long amountCents, long itemCount) {}
record OrderSummary(long revenueCents, long items, long orders) {}

final class OrderAccumulator {
    long revenue;
    long items;
    long orders;

    void add(Order order) {
        revenue += order.amountCents();
        items += order.itemCount();
        orders++;
    }

    OrderAccumulator combine(OrderAccumulator other) {
        revenue += other.revenue;
        items += other.items;
        orders += other.orders;
        return this;
    }

    OrderSummary finish() {
        return new OrderSummary(revenue, items, orders);
    }
}
```

Mỗi trường có phép kết hợp riêng:

- Revenue: cộng.
- Items: cộng.
- Orders: cộng.

Combiner ghép từng trường tương ứng. Nếu một trường là average, không nên chỉ combine hai average bằng phép cộng/chia đôi. Hãy giữ sum và count rồi tính average ở finisher:

\[
average=\frac{sum}{count}
\]

Khi combine, cộng sum và count; chỉ tính average cuối cùng sau khi mọi partial result đã được ghép.

## 15. Average, variance và các thống kê cần đủ state

### 15.1. Average

Không thể combine hai average bằng cách lấy trung bình đơn giản nếu số phần tử của hai nhóm khác nhau.

Ví dụ:

- Nhóm A có 2 phần tử, average 10.
- Nhóm B có 8 phần tử, average 20.

Trung bình của hai average là 15, nhưng average của toàn bộ 10 phần tử là:

\[
\frac{2\times10+8\times20}{10}=18
\]

Partial state đúng phải giữ (sum, count), combiner cộng cả hai trường, finisher tính sum/count.

### 15.2. Variance

Variance không nên combine bằng cách lấy trung bình variance partial mà bỏ qua count và mean. Có thể dùng thuật toán online/mergeable như Welford với state (count, mean, M2) và công thức combine tương ứng. Khi cần độ chính xác số học, cần kiểm thử sai số và kiểu số phù hợp.

### 15.3. Median và percentile

Median/percentile chính xác không có một scalar partial đơn giản có thể combine bằng phép cộng. Có thể cần giữ dữ liệu đã sắp xếp, cấu trúc order-statistics hoặc dùng sketch xấp xỉ như t-digest/KLL với error contract rõ ràng.

Không dùng trung bình của median từng partition để suy ra median toàn cục.

## 16. Side effect, statelessness và non-interference

Accumulator/combiner dùng trong parallel reduction phải stateless theo nghĩa không phụ thuộc vào trạng thái ngoài bị thay đổi bởi các lần gọi khác, và không can thiệp vào nguồn dữ liệu đang được stream xử lý.

Tránh:

- Ghi vào static counter không đồng bộ.
- Gọi API bên ngoài từ accumulator.
- Sửa collection nguồn trong lúc stream đang duyệt.
- Dựa vào thứ tự thread chạy.
- Dùng random value hoặc current time nếu kết quả phải deterministic.

Nếu cần side effect, hãy đặt nó ở bước sink/consumer có delivery contract rõ. Reduction nên mô tả phép kết hợp dữ liệu, không làm thêm hành động ngoài luồng.

## 17. Hiệu năng và lựa chọn parallelism

Parallel stream không mặc định nhanh hơn sequential stream. Chi phí chia task, combine, boxing, contention và memory allocation có thể lớn hơn phần công việc tiết kiệm được.

Nên xem xét:

- Số lượng phần tử đủ lớn hay chưa.
- Công việc mỗi phần tử có đủ nặng không.
- Spliterator có chia input cân bằng không.
- Combiner có cost thấp không.
- Key distribution có skew không.
- Collector có contention trên hot key không.
- Có blocking I/O trong pipeline không.
- Common ForkJoinPool có bị workload khác sử dụng chung không.

### 17.1. Primitive streams

Khi xử lý số, dùng IntStream, LongStream hoặc DoubleStream có thể tránh boxing:

```java
long total = events.parallelStream()
        .mapToLong(Event::amountCents)
        .sum();
```

Đây thường rõ ràng và hiệu quả hơn reduce trên Stream<Long> nếu mục tiêu chỉ là tổng số.

### 17.2. Combiner cost

Nếu combiner phải copy toàn bộ container mỗi lần ghép, chi phí có thể tăng mạnh. Ưu tiên combine tại chỗ vào một container partial nếu contract cho phép. Đối với List, left.addAll(right) thường tránh tạo một list thứ ba.

### 17.3. Skew và partition imbalance

Nếu một partition có 90% record, các worker khác hoàn tất sớm rồi chờ partition nặng. Có thể cần repartition, salting hoặc local combine. Tuy nhiên, không phá key/order contract chỉ để cân bằng số lượng.

## 18. Ví dụ Java 17 hoàn chỉnh: reduce và collect đúng cách

Ví dụ dưới đây minh họa tổng tiền, grouping, mutable collection và custom collector. Mã dùng Java 17, lưu thành **ReduceCollectDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class ReduceCollectDemo {
    record Payment(String customerId, long amountCents) {}

    record Summary(long count, long totalCents, long maxCents) {}

    static final class SummaryAccumulator {
        private long count;
        private long total;
        private long max = Long.MIN_VALUE;

        void add(Payment payment) {
            count++;
            total += payment.amountCents();
            max = Math.max(max, payment.amountCents());
        }

        SummaryAccumulator combine(SummaryAccumulator other) {
            count += other.count;
            total += other.total;
            max = Math.max(max, other.max);
            return this;
        }

        Summary finish() {
            return new Summary(count, total, count == 0 ? 0 : max);
        }
    }

    public static void main(String[] args) {
        List<Payment> payments = List.of(
                new Payment("c-1", 1_000),
                new Payment("c-2", 2_500),
                new Payment("c-1", 3_000),
                new Payment("c-3", 500)
        );

        long total = payments.parallelStream()
                .mapToLong(Payment::amountCents)
                .sum();

        Map<String, Long> totalsByCustomer = payments.parallelStream()
                .collect(Collectors.groupingBy(
                        Payment::customerId,
                        Collectors.summingLong(Payment::amountCents)
                ));

        List<Payment> copied = payments.parallelStream().collect(
                ArrayList::new,
                ArrayList::add,
                ArrayList::addAll
        );

        Collector<Payment, SummaryAccumulator, Summary> summaryCollector =
                Collector.of(
                        SummaryAccumulator::new,
                        SummaryAccumulator::add,
                        SummaryAccumulator::combine,
                        SummaryAccumulator::finish
                );

        Summary summary = payments.parallelStream()
                .collect(summaryCollector);

        System.out.println("total = " + total);
        System.out.println("totalsByCustomer = " + totalsByCustomer);
        System.out.println("copied size = " + copied.size());
        System.out.println("summary = " + summary);
    }
}
```

Kết quả logic:

```text
total = 7000
totalsByCustomer:
  c-1 = 4000
  c-2 = 2500
  c-3 = 500
copied size = 4
summary = Summary(count=4, totalCents=7000, maxCents=3000)
```

Map có thể được in theo thứ tự khác nhau vì groupingBy không cam kết thứ tự iteration của map. Giá trị theo từng key vẫn như nhau.

## 19. Kiểm thử tính đúng của reduction

Đừng chỉ kiểm tra một input nhỏ chạy tuần tự. Hãy kiểm tra các tính chất của phép kết hợp.

### 19.1. Kiểm tra identity

Với nhiều giá trị a:

\[
combine(identity,a)=a
\]

và:

\[
combine(a,identity)=a
\]

### 19.2. Kiểm tra associativity

Sinh ba giá trị a, b, c và so sánh:

\[
combine(combine(a,b),c)
\]

với:

\[
combine(a,combine(b,c))
\]

Nếu kết quả là object mutable, so sánh logical value thay vì identity/reference.

### 19.3. Kiểm tra partition invariance

Chia cùng input thành nhiều cách khác nhau:

- Một partition.
- Hai partition.
- Nhiều partition có kích thước lệch.
- Partition rỗng.
- Thứ tự combine khác nhau nếu contract cho phép.

Kết quả cuối phải tương đương theo semantics đã công bố.

### 19.4. Kiểm tra empty input và duplicate

Kiểm tra stream rỗng, một phần tử, nhiều phần tử trùng, null nếu schema cho phép và giá trị biên. Với collector, xác minh supplier tạo container độc lập và combiner không làm mất dữ liệu.

### 19.5. Kiểm tra floating-point bằng tolerance

Nếu phép tính dùng double, không so sánh bằng == khi kết quả có thể khác do rounding. Dùng tolerance tuyệt đối/tương đối phù hợp domain, hoặc đổi representation nếu yêu cầu chính xác cao.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng phép trừ trong parallel reduce | Kết quả phụ thuộc cách chia nhóm. | Dùng phép toán associative hoặc giữ xử lý tuần tự. |
| Chọn identity sai | Kết quả bị lệch ngay cả với input nhỏ. | Kiểm tra identity hai phía. |
| Dùng mutable identity với reduce | Các partial reduction có thể dùng chung object bị mutate. | Dùng collect với supplier tạo container riêng. |
| Combiner không tương thích accumulator | Sequential và parallel cho kết quả khác nhau. | Kiểm tra compatibility law của reduce ba tham số. |
| Coi associative là commutative | Reorder có thể đổi kết quả. | Xác định ordering contract hoặc yêu cầu commutativity. |
| Cộng double rồi đòi bitwise equality | Kết quả có sai khác do rounding. | Tolerance, fixed-point hoặc BigDecimal phù hợp. |
| Tính average từ average partial | Nhóm có size khác nhau bị trọng số sai. | Giữ sum và count rồi chia ở finisher. |
| Khai báo CONCURRENT cho container không thread-safe | Race condition và mất dữ liệu. | Chỉ khai báo khi accumulator an toàn đồng thời. |
| Dùng merge function có side effect | Kết quả phụ thuộc lịch chạy. | Dùng phép merge thuần và associative. |
| Giả định groupingByConcurrent luôn nhanh hơn | Hot key gây contention. | Đo key distribution và so sánh thực tế. |
| Không kiểm tra stream rỗng | Giá trị mặc định có thể gây hiểu nhầm. | Dùng Optional hoặc quy ước empty rõ ràng. |
| Dùng sum long khi có thể overflow | Kết quả wrap-around sai nghiệp vụ. | BigInteger hoặc kiểm tra miền giá trị. |

## 21. Quy trình thiết kế reduce/collect

### Bước 1 — Xác định kết quả cần tạo

Là scalar, Optional, List, Set, Map hay object thống kê? Nếu cần container mutable, ưu tiên collect.

### Bước 2 — Định nghĩa partial state

Xác định thông tin tối thiểu cần giữ để có thể ghép partial result. Average cần sum và count; variance cần state thống kê đủ để merge; median chính xác cần dữ liệu/cấu trúc phù hợp.

### Bước 3 — Chọn identity và combine

Viết rõ identity, accumulator và combiner. Kiểm tra identity hai phía và associativity. Nếu thứ tự có thể đổi, xác định commutativity hoặc giữ order.

### Bước 4 — Chọn API phù hợp

Dùng sum/min/max chuyên biệt nếu phù hợp; reduce cho giá trị bất biến; collect cho mutable container; custom Collector cho accumulator có cấu trúc.

### Bước 5 — Xác định concurrency characteristics

Chỉ dùng CONCURRENT khi container và accumulator an toàn đồng thời. Dùng UNORDERED khi kết quả không phụ thuộc encounter order. Dùng IDENTITY_FINISH khi finisher thực sự là identity.

### Bước 6 — Xem xét số học và domain

Kiểm tra overflow, floating-point rounding, scale/rounding của tiền tệ, null và empty input.

### Bước 7 — Đánh giá partition/skew

Ước lượng số partition, số key, heavy hitters và chi phí combine. Với aggregate theo key, kiểm tra hot key trước khi tăng parallelism.

### Bước 8 — Kiểm thử luật và execution mode

Test identity, associativity, compatibility, empty input và nhiều cách partition. So sánh sequential/parallel theo semantics, không dựa vào một lần chạy.

### Bước 9 — Đo hiệu năng

Đo throughput, latency, allocation, contention và combine cost. Chỉ bật parallel stream khi lợi ích lớn hơn overhead.

## 22. Bài tập tự đánh giá

**Bài A — Identity.** Identity của phép nhân là gì? Vì sao 0 không phù hợp?

**Gợi ý:** Identity là 1 vì 1 × a = a × 1 = a. Nhân với 0 luôn cho 0.

**Bài B — Associativity.** Phép trừ có thể dùng làm combiner trong parallel reduce không? Giải thích.

**Gợi ý:** Không. (a-b)-c khác a-(b-c), và phép trừ không có identity hai phía phù hợp.

**Bài C — Commutativity.** Nối chuỗi có associative nhưng có commutative không? Điều này ảnh hưởng gì?

**Gợi ý:** Associative nhưng không commutative. Có thể đổi cách nhóm nhưng không được tùy tiện đổi thứ tự phần tử nếu cần giữ encounter order.

**Bài D — Mutable reduction.** Vì sao dùng reduce(new ArrayList<>(), accumulator, combiner) để gom List là sai về contract?

**Gợi ý:** Identity là một object mutable cụ thể, không phải supplier tạo container mới cho từng partial reduction. Dùng collect.

**Bài E — Average.** Hai partition có average 10 với count 2 và average 20 với count 8. Average toàn bộ là bao nhiêu?

**Gợi ý:** (10 × 2 + 20 × 8) / 10 = 18; cần combine sum/count.

**Bài F — Collector characteristic.** Khi nào có thể khai báo CONCURRENT?

**Gợi ý:** Khi accumulator an toàn nếu nhiều thread đồng thời cập nhật cùng result container và các điều kiện concurrent reduction của stream/collector được đáp ứng.

**Bài G — Floating-point.** Vì sao parallel sum của double có thể khác sequential sum?

**Gợi ý:** Floating-point rounding khiến phép cộng không associative chính xác; cách nhóm khác nhau có thể làm tròn khác nhau.

**Bài H — Distributed aggregate.** Một key chiếm 90% record. Vì sao reducer theo key có thể thành bottleneck và kỹ thuật nào có thể giúp với sum?

**Gợi ý:** Hầu hết record dồn vào một partition. Local pre-aggregation hoặc salting rồi merge partial sum có thể giảm tải, nếu semantics cho phép.

## 23. Ghi nhớ

**Reduce** kết hợp nhiều phần tử thành một giá trị; **collect** tích lũy phần tử vào container. Parallel reduction chỉ đúng khi identity, accumulator, combiner và compatibility thỏa contract. Associativity cho phép thay đổi cách nhóm; commutativity mới cho phép đổi thứ tự.

Không dùng reduce để mutate List/Map. Hãy dùng collect với supplier tạo container riêng, accumulator cập nhật container và combiner ghép partial result. Khi viết custom Collector, chỉ khai báo CONCURRENT/UNORDERED/IDENTITY_FINISH nếu thực sự đáp ứng các đặc tính đó. Với average, variance, floating-point, overflow và hot key, hãy giữ đủ partial state và kiểm tra đúng semantics trước khi bật parallel execution.
