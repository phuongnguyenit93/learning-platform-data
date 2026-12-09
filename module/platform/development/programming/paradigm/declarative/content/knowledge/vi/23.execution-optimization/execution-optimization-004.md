# Gộp bước biến đổi và giảm cấu trúc trung gian

Một chương trình khai báo thường mô tả dữ liệu đi qua nhiều phép biến đổi: lọc, ánh xạ, chiếu cột, kết hợp, nhóm, sắp xếp hoặc tổng hợp. Cách viết này làm rõ ý định, nhưng nếu engine tạo một cấu trúc dữ liệu mới sau mỗi bước thì chi phí cấp phát, sao chép và đọc ghi bộ nhớ có thể lớn hơn chi phí tính toán thật.

Gộp bước biến đổi (fusion) là kỹ thuật kết hợp nhiều phép xử lý liền kề thành một đơn vị thực thi để giảm việc tạo và duyệt dữ liệu trung gian. Một pipeline gồm filter, map và aggregate có thể được thực hiện trong một lần duyệt; một query plan có thể gộp scan, filter và projection thành một operator; compiler có thể gộp hai vòng lặp trên cùng mảng khi không làm thay đổi semantics.

Fusion không chỉ là xóa một biến tạm. Engine phải chứng minh rằng việc kết hợp các bước vẫn giữ đúng thứ tự quan sát được, cách xử lý lỗi, NULL, side effect và kết quả số học. Gộp quá nhiều cũng có thể làm tăng register pressure, giảm khả năng song song, khiến code khó tối ưu hoặc loại bỏ một ranh giới cần thiết như sort, checkpoint hay network exchange.

Bài học này trình bày cách nhận diện cấu trúc trung gian, các dạng fusion thường gặp, điều kiện áp dụng, trade-off hiệu năng và cách kiểm thử để engine tối ưu mà không thay đổi kết quả.

## 1. Cấu trúc trung gian xuất hiện ở đâu?

Một bước biến đổi có thể tạo ra một cấu trúc mới để bước kế tiếp sử dụng. Ví dụ:

~~~java
List<String> names = new ArrayList<>();
for (Customer customer : customers) {
    if (customer.isActive()) {
        names.add(customer.getName().trim());
    }
}
~~~

Nếu chương trình tách thành nhiều collection:

~~~java
List<Customer> active = customers.stream()
    .filter(Customer::isActive)
    .toList();

List<String> rawNames = active.stream()
    .map(Customer::getName)
    .toList();

List<String> normalized = rawNames.stream()
    .map(String::trim)
    .toList();
~~~

Mỗi toList tạo một collection và các bước tiếp theo duyệt lại dữ liệu. Cách viết tách bước có thể dễ đọc, dễ debug và tái sử dụng, nhưng tạo thêm allocation và memory traffic.

### Các dạng cấu trúc trung gian

- Collection tạm: List, Set hoặc Map được tạo giữa các bước.
- Array hoặc buffer: dữ liệu được copy sang vùng nhớ khác.
- Tuple/record tạm: object được tạo chỉ để chuyển một vài giá trị.
- Iterator hoặc wrapper: nhiều lớp adapter bao quanh cùng nguồn dữ liệu.
- Materialized relation: kết quả của một operator được lưu thành bảng tạm.
- Message hoặc event trung gian: dữ liệu được serialize rồi deserialize giữa các bước.
- AST/IR node: cấu trúc compiler tạo để biểu diễn biểu thức trước khi hạ xuống dạng thực thi.

Không phải mọi cấu trúc trung gian đều lãng phí. Một buffer có thể cần để sort, một snapshot có thể cần để bảo đảm consistency, và một materialized result có thể được dùng lại nhiều lần. Cần xác định cấu trúc nào chỉ tồn tại vì cách cài đặt và cấu trúc nào mang ý nghĩa hoặc tạo ranh giới cần thiết.

## 2. Fusion là gì?

Fusion kết hợp hai hoặc nhiều phép biến đổi thành một đơn vị thực thi, thường để giảm số lần duyệt dữ liệu, số lần gọi operator hoặc lượng dữ liệu phải materialize.

Ví dụ pipeline:

~~~text
source
  -> filter(active)
  -> map(normalizeName)
  -> map(toSearchKey)
  -> collect
~~~

Có thể được thực hiện như một vòng duyệt:

~~~java
List<String> keys = new ArrayList<>();
for (Customer customer : customers) {
    if (!customer.isActive()) {
        continue;
    }

    String normalized = customer.getName().trim();
    keys.add(normalized.toLowerCase(Locale.ROOT));
}
~~~

Các bước filter, normalize và lowercase vẫn tồn tại về mặt ý nghĩa. Engine chỉ kết hợp chúng để mỗi record đi qua một pipeline thay vì tạo nhiều collection.

### Fusion không đồng nghĩa với bỏ mọi bước

Fusion thường giữ nguyên logic của từng phép biến đổi nhưng thay đổi cách chúng được thực thi. Một số phép biến đổi có thể được kết hợp; một số cần materialize hoặc tạo synchronization boundary.

Ví dụ, sort cần nhìn nhiều phần tử để xác định thứ tự toàn cục. Không thể luôn gộp sort thành một phép tính độc lập trên từng record. Một engine có thể vẫn pipeline phần đọc và parse, nhưng phải có buffer hoặc external sort ở ranh giới sắp xếp.

## 3. Các loại fusion thường gặp

| Loại | Kết hợp điều gì? | Lợi ích thường thấy |
|---|---|---|
| Loop fusion | Nhiều vòng lặp trên cùng miền chỉ số | Giảm số lượt duyệt và đọc/ghi mảng |
| Map/filter fusion | Các phép map và filter trong pipeline | Tránh collection trung gian |
| Operator fusion | Nhiều operator query thành một operator runtime | Giảm dispatch và buffer |
| Pipeline fusion | Nối producer và consumer thành một pipeline | Giảm materialization và tăng streaming |
| Expression fusion | Nhiều biểu thức thành một biểu thức hoặc kernel | Giảm object tạm và overhead gọi hàm |
| Stream fusion | Kết hợp các stage stream thành một traversal | Giảm queue, wrapper hoặc context switch |

Tên gọi và mức độ hỗ trợ khác nhau giữa compiler, query engine và stream framework. Điều quan trọng là hiểu đơn vị được gộp và điều kiện giữ nguyên semantics.

## 4. Loop fusion

Loop fusion kết hợp các vòng lặp có cùng miền lặp hoặc có quan hệ phụ thuộc cho phép.

### Ví dụ hai vòng lặp độc lập

~~~java
for (int i = 0; i < values.length; i++) {
    normalized[i] = values[i] * scale;
}

for (int i = 0; i < values.length; i++) {
    squared[i] = normalized[i] * normalized[i];
}
~~~

Có thể gộp:

~~~java
for (int i = 0; i < values.length; i++) {
    double value = values[i] * scale;
    normalized[i] = value;
    squared[i] = value * value;
}
~~~

Phiên bản gộp đọc values một lần, giữ value trong biến cục bộ và ghi hai output. Nó giảm một lượt duyệt và có thể cải thiện locality.

### Điều kiện an toàn

Trước khi gộp, cần kiểm tra:

- Hai vòng có cùng miền lặp hoặc có thể căn chỉnh miền lặp.
- Không có dependency khiến vòng sau cần toàn bộ kết quả của vòng trước.
- Không có aliasing khiến việc ghi output ảnh hưởng input của iteration khác.
- Thứ tự exception và side effect không thay đổi theo cách quan sát được.
- Không làm thay đổi overflow, floating-point rounding hoặc precision semantics.

Nếu vòng đầu ghi vào mảng mà vòng sau đọc lại, fusion có thể an toàn khi mỗi iteration chỉ phụ thuộc giá trị cùng index. Nếu vòng sau đọc giá trị từ index khác hoặc phụ thuộc kết quả của iteration trước, cần phân tích dependency sâu hơn.

### Loop fission cũng có thể hữu ích

Loop fission tách một vòng lặp thành nhiều vòng. Đây không phải điều ngược lại luôn luôn xấu. Tách vòng có thể:

- Cho phép vectorize từng phép tính.
- Tăng khả năng chạy song song.
- Giảm register pressure.
- Tạo memory access pattern tốt hơn cho cache.
- Cho phép bỏ qua một giai đoạn nếu kết quả không được dùng.

Compiler cần cân nhắc cả fusion và fission theo target architecture, dữ liệu và dependency. Không nên áp dụng fusion như một quy tắc bắt buộc.

## 5. Map/filter fusion trong Java Stream

Java Stream cho phép mô tả pipeline:

~~~java
List<String> result = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::getName)
    .map(name -> name.trim().toLowerCase(Locale.ROOT))
    .filter(name -> !name.isEmpty())
    .toList();
~~~

Các intermediate operations như filter và map là lazy. Khi terminal operation như toList được gọi, pipeline được thực thi trên dữ liệu. Với pipeline thông thường, Stream không cần tạo một List mới sau mỗi filter/map; các stage được phối hợp trong quá trình duyệt.

Điều này gần với fusion: dữ liệu được chuyển qua các stage mà không materialize collection ở từng bước.

### Stateful operation tạo ranh giới khác

Các operation như sorted hoặc distinct có thể cần giữ state hoặc buffer nhiều phần tử. Limit, skip và một số operation khác có semantics phụ thuộc thứ tự hoặc trạng thái traversal.

Ví dụ:

~~~java
List<String> topNames = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::getName)
    .sorted()
    .limit(20)
    .toList();
~~~

Filter và map có thể xử lý theo từng phần tử, nhưng sorted thường cần thu thập và sắp xếp tập ứng viên trước khi biết 20 phần tử đầu theo thứ tự. Không nên giả định mọi stage đều có thể chạy như một phép biến đổi stateless.

### Parallel Stream

Parallel Stream chia dữ liệu thành các phần để xử lý song song rồi kết hợp kết quả. Fusion không được làm mất đặc tính associativity của reduction, encounter order hoặc các constraint của collector. Một phép reduce không associative có thể cho kết quả khác khi kết hợp theo nhóm khác nhau.

Không nên dùng shared mutable state trong lambda để thay thế reduction. Việc đó có thể gây race condition và làm kết quả phụ thuộc lịch chạy.

## 6. Operator fusion trong query engine

Một query plan có thể gồm các operator riêng:

~~~text
Project(name, total)
  Filter(status = "PAID")
    Scan(orders)
~~~

Nếu physical engine hỗ trợ, scan operator có thể đọc cột cần thiết, kiểm tra predicate và chỉ phát ra field cần cho output. Khi đó một số bước filter và project không cần tồn tại như operator riêng.

### Vì sao gộp operator có ích?

- Giảm số lần dispatch giữa operator.
- Tránh ghi rồi đọc lại buffer trung gian.
- Giảm allocation của row/tuple tạm.
- Có thể tận dụng vectorized execution.
- Có thể đẩy điều kiện về gần nguồn dữ liệu.

### Logical plan và physical operator

Logical plan nên giữ các phép biến đổi riêng để semantics rõ và optimizer dễ phân tích. Physical planner mới quyết định gộp chúng thành một operator hoặc pipeline cụ thể.

Ví dụ logical plan vẫn có Scan, Filter và Project. Physical plan có thể tạo một fused scan operator thực hiện cả ba. Nhờ đó explain logic vẫn có thể cho biết ý định, còn explain physical cho biết cách thực thi.

### Không gộp qua mọi operator

Sort, aggregate, join, window, exchange và sink có thể tạo ranh giới cần thiết. Một số operator có thể streaming; một số blocking; một số cần state lớn. Physical planner cần biết operator nào có thể pipeline và operator nào phải materialize.

## 7. Pipeline fusion và materialization

Pipeline execution truyền dữ liệu trực tiếp từ producer sang consumer. Nếu operator A tạo batch và operator B xử lý ngay, engine không cần ghi batch ra một collection toàn cục rồi đọc lại.

~~~mermaid
flowchart TD
    subgraph Materialized
      A1[Scan] --> B1[Write temporary buffer]
      B1 --> C1[Read buffer]
      C1 --> D1[Filter]
      D1 --> E1[Write another buffer]
      E1 --> F1[Read buffer]
      F1 --> G1[Project]
    end
    subgraph Pipelined
      A2[Scan] --> B2[Filter]
      B2 --> C2[Project]
      C2 --> D2[Consumer]
    end
~~~

Pipeline giảm memory traffic, nhưng không loại bỏ mọi buffer. Buffer nhỏ có thể cần để điều phối batch, xử lý bất đồng bộ hoặc tạo backpressure.

### Blocking và streaming operator

Streaming operator có thể phát output khi nhận input. Blocking operator cần nhiều hoặc toàn bộ input trước khi tạo output.

| Operator | Đặc tính thường gặp | Lý do có thể cần materialize |
|---|---|---|
| Filter | Streaming | Thường không cần |
| Project | Streaming | Thường không cần |
| Map | Streaming | Thường không cần |
| Sort | Blocking | Cần biết thứ tự toàn tập |
| Hash aggregate | Stateful/blocking theo group | Cần hash table hoặc state theo group |
| Hash join | Build/probe | Cần giữ phía build |
| Window | Có thể cần partition/order buffer | Cần frame và thứ tự |
| Network exchange | Streaming hoặc buffered | Cần queue và partitioning |

Đặc tính thực tế tùy implementation và query. Ví dụ top-k có thể dùng heap để tránh sort toàn bộ; aggregate có thể stream nếu input đã được nhóm theo key.

### Materialization có thể là lựa chọn đúng

Materialize một kết quả có thể có ích khi:

- Kết quả được dùng nhiều lần.
- Cần snapshot nhất quán.
- Cần checkpoint để phục hồi sau lỗi.
- Cần phân tách hai pipeline chạy song song.
- Một bước sau yêu cầu random access hoặc global ordering.
- Ranh giới network hoặc process cần serialization.

Fusion chỉ loại bỏ cấu trúc trung gian không cần thiết. Nó không nên xóa ranh giới mang ý nghĩa về consistency, recovery hoặc reuse.

## 8. Expression fusion và temporary object elimination

Một biểu thức có thể tạo nhiều object trung gian:

~~~java
double result = Math.sqrt(
    Math.pow(x, 2) + Math.pow(y, 2)
);
~~~

Compiler có thể inline hoặc biến đổi thành phép tính trực tiếp nếu giữ nguyên semantics:

~~~java
double result = Math.sqrt(x * x + y * y);
~~~

Ví dụ này chỉ minh họa cấu trúc biểu thức. Với floating-point, Math.pow và phép nhân không phải lúc nào cũng có cùng rounding, overflow, underflow hoặc behavior đặc biệt. Compiler không được thay đổi phép tính chỉ dựa trên đại số thực nếu ngôn ngữ yêu cầu strict floating-point semantics.

### Scalar replacement

Một object nhỏ có thể được tạo rồi chỉ dùng để chứa vài field. Nếu object không thoát khỏi phạm vi và compiler chứng minh được cách sử dụng, nó có thể thay object bằng các scalar value trong register hoặc stack slot.

Kỹ thuật này thường được gọi là scalar replacement và có thể kết hợp với escape analysis. Nó giảm allocation và garbage collection pressure mà không cần thay đổi source.

### Common subexpression elimination

Nếu cùng một biểu thức thuần được tính nhiều lần, compiler hoặc optimizer có thể tính một lần rồi tái sử dụng:

~~~text
price * taxRate + shipping
price * taxRate - discount
~~~

Phần price * taxRate có thể được dùng chung nếu operands không đổi và expression không volatile. Nếu expression đọc clock, random source, mutable state hoặc gọi function có side effect, việc gộp có thể thay đổi kết quả.

Common subexpression elimination và fusion có liên quan nhưng khác nhau: CSE loại bỏ phép tính lặp; fusion kết hợp các bước để giảm trung gian và overhead thực thi.

## 9. Stream fusion trong reactive và event pipelines

Một pipeline xử lý event có thể gồm:

~~~text
source
  -> decode
  -> filter
  -> map
  -> enrich
  -> sink
~~~

Nếu mỗi stage tạo một queue, wrapper hoặc task riêng, chi phí scheduling và context switching có thể lớn. Một framework có thể hợp nhất một số stage stateless trong cùng một runtime loop.

### Lợi ích

- Ít queue và wrapper hơn.
- Giảm context switching.
- Giảm allocation event envelope.
- Tăng throughput khi các stage nhỏ.
- Giữ backpressure trong một pipeline có kiểm soát.

### Ranh giới không nên gộp

Một async boundary có thể được giữ để:

- Tách workload CPU-bound và I/O-bound.
- Cô lập lỗi.
- Giới hạn concurrency.
- Cân bằng tải.
- Tạo buffering khi tốc độ producer và consumer khác nhau.
- Tạo checkpoint hoặc durability boundary.

Gộp tất cả stage vào một event loop có thể giảm overhead nhưng cũng có thể khiến một stage chậm chặn toàn pipeline. Cần đo throughput, tail latency và backpressure, không chỉ số lượng operator.

## 10. Điều kiện bảo toàn semantics

Fusion chỉ hợp lệ khi kết quả và hành vi quan sát được vẫn nằm trong hợp đồng của chương trình.

### Thứ tự đánh giá

Nếu hai bước có side effect, việc gộp hoặc đổi thứ tự có thể làm thay đổi thứ tự side effect. Không được chuyển lời gọi ghi log, gửi message hoặc cập nhật trạng thái qua một ranh giới nếu semantics yêu cầu thứ tự ban đầu.

### Exception và short-circuit

Một biểu thức ở bước sau có thể chỉ được đánh giá khi bước trước cho phép. Ví dụ filter loại record trước khi map gọi một function có thể ném exception. Gộp phải giữ điều kiện đánh giá và không tính trước function trên record đã bị loại.

### NULL và three-valued logic

Trong SQL, predicate có thể trả TRUE, FALSE hoặc UNKNOWN. Việc gộp filter, thay biểu thức hoặc chuyển predicate xuống connector phải giữ đúng semantics này.

### Volatile function

Function đọc thời gian, random hoặc trạng thái bên ngoài có thể trả kết quả khác giữa hai lần gọi. CSE hoặc fusion không được tùy tiện giảm số lần gọi hay thay đổi thời điểm gọi nếu điều đó quan sát được.

### Floating-point và overflow

Phép cộng số thực không associative trong máy tính. Đổi thứ tự phép cộng hoặc gộp reduction có thể làm kết quả thay đổi do rounding. Integer overflow cũng phụ thuộc ngôn ngữ và kiểu dữ liệu. Optimizer cần tuân theo arithmetic semantics đã định.

### Ordering và stability

Nếu DSL cam kết giữ encounter order, fusion và parallelization phải giữ thứ tự hoặc chỉ thay đổi trong phạm vi cho phép. Một phép sort ổn định có semantics khác sort không ổn định khi key bằng nhau.

## 11. Fusion và vectorization

Fusion thường kết hợp tốt với vectorized execution. Thay vì gọi một operator cho từng record, engine có thể áp dụng nhiều phép biến đổi trên một batch:

~~~text
for each batch:
  load columns
  evaluate predicate vector
  select matching rows
  compute projected values
  pass compacted batch to next operator
~~~

Predicate evaluation và projection có thể được thực hiện trong một loop trên columnar batch. Điều này giảm dispatch và tăng khả năng tận dụng SIMD.

Tuy nhiên, fusion có thể làm kernel lớn hơn, tăng register pressure hoặc làm code generation phức tạp. Một số trường hợp tách kernel tạo locality và parallelism tốt hơn.

## 12. Fusion trong compiler và query optimizer

Fusion có thể được thực hiện ở nhiều thời điểm:

| Thời điểm | Cách làm | Ví dụ |
|---|---|---|
| Source/API level | Người phát triển viết một traversal thay vì nhiều collection | Gộp filter và map trong loop |
| DSL/IR level | Rewrite logical expression hoặc pipeline | Gộp map/filter stages |
| Physical planning | Chọn fused operator | Scan + filter + project |
| Code generation | Sinh một kernel cho nhiều operator | Vectorized fused loop |
| Runtime adaptation | Hợp nhất stage khi workload phù hợp | Fused stream operator |

Optimizer nên giữ logical plan đủ rõ để phân tích semantics. Physical planner quyết định operator fusion dựa trên backend và runtime capabilities.

Không phải mọi engine đều có các tầng riêng. Một interpreter nhỏ có thể thực hiện fusion khi biên dịch AST thành closure hoặc bytecode. Điều quan trọng là có thể giải thích fusion diễn ra ở đâu và kiểm tra được semantics sau biến đổi.

## 13. Khi nào không nên fusion?

Fusion có thể gây hại nếu:

- Các stage có thể chạy song song độc lập và fusion làm mất concurrency.
- Một stage cần buffer lớn hoặc random access.
- Cần checkpoint/recovery boundary.
- Cần reuse kết quả cho nhiều consumer.
- Một stage chậm gây head-of-line blocking.
- Kernel quá lớn làm tăng register pressure hoặc instruction cache misses.
- Error isolation cần giữ ranh giới giữa stage.
- Một bước có side effect với ordering contract riêng.

Ví dụ, một pipeline có decode ảnh, resize và upload. Gộp decode và resize trong một worker có thể giảm buffer, nhưng upload là I/O chậm và có thể cần queue riêng để không giữ CPU worker chờ network.

### Fusion và fission là hai công cụ

Optimizer tốt có thể vừa gộp vừa tách:

- Gộp các phép tính nhỏ để giảm dispatch.
- Tách stage để chạy song song.
- Gộp filter với scan khi source hỗ trợ.
- Giữ materialization khi cần reuse hoặc checkpoint.
- Tách một kernel quá lớn để giảm register pressure.

Mục tiêu là chọn ranh giới thực thi có chi phí phù hợp, không phải đạt số operator ít nhất.

## 14. Đánh giá chi phí và lợi ích

Một mô hình chi phí đơn giản:

~~~text
totalCost =
  computeCost
  + allocationCost
  + memoryTraffic
  + dispatchCost
  + synchronizationCost
  + networkCost
~~~

Fusion thường giảm allocation, memory traffic và dispatch. Nhưng nó có thể tăng compute cost do lặp lại phép tính, tăng register pressure hoặc giảm parallelism.

Các chỉ số nên đo:

- Throughput: records/second hoặc requests/second.
- Latency: median, p95 và p99.
- Allocation rate và GC pause.
- Peak memory và spill volume.
- CPU cycles, cache misses và branch misses nếu có profiler.
- Bytes đọc/ghi và network transfer.
- Queue depth và backpressure duration.
- Thời gian compile/plan nếu fusion làm tăng code generation.

Không đánh giá chỉ bằng một lần chạy nhỏ. Dùng dữ liệu đại diện, warm-up, nhiều lần lặp và tách benchmark setup khỏi phần đo.

## 15. Ví dụ quyết định gộp pipeline

Giả sử một báo cáo cần:

1. Đọc đơn hàng.
2. Giữ đơn đã thanh toán.
3. Tính net amount.
4. Nhóm theo customer.
5. Tính tổng.

Một cách cài đặt tạo collection sau mỗi bước:

~~~java
List<Order> paid = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();

List<OrderAmount> amounts = paid.stream()
    .map(order -> new OrderAmount(
        order.customerId(),
        order.total() - order.discount()
    ))
    .toList();

Map<String, BigDecimal> totals = amounts.stream()
    .collect(Collectors.groupingBy(
        OrderAmount::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            OrderAmount::netAmount,
            BigDecimal::add
        )
    ));
~~~

Pipeline Stream có thể tránh collection tạm ở các intermediate operations nếu viết thành một pipeline:

~~~java
Map<String, BigDecimal> totals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            order -> order.total().subtract(order.discount()),
            BigDecimal::add
        )
    ));
~~~

Ở đây filter và phép tính net amount được thực hiện trong traversal dẫn tới collector. Collector vẫn giữ state theo customer để tính tổng; đó là state cần thiết cho aggregation, không phải collection trung gian dư thừa.

Nếu dữ liệu rất lớn, query engine có thể dùng hash aggregate hoặc aggregate phân tán. Cần xét số lượng customer, memory budget, khả năng partial aggregation và semantics của phép cộng.

## 16. Kiểm thử tính đúng sau fusion

Một fused implementation cần được so sánh với implementation tham chiếu đơn giản, dễ hiểu.

### Differential testing

Chạy cùng input qua:

- Pipeline chưa fusion.
- Pipeline đã fusion.

So sánh kết quả, lỗi, thứ tự và side effect theo contract. Với floating-point, cần quy định tolerance nếu semantics cho phép sai số; không tự đặt tolerance để che một thay đổi không được phép.

### Property-based testing

Sinh dữ liệu với:

- Collection rỗng.
- Một phần tử.
- Giá trị NULL hoặc missing.
- Giá trị biên.
- Duplicate key.
- Input có thứ tự khác nhau.
- Function có thể ném exception.
- Dữ liệu skew hoặc batch rất lớn.

Kiểm tra kết quả fused tương đương với pipeline tham chiếu và không vượt resource limit.

### Test ranh giới side effect

Đếm số lần function được gọi, thứ tự ghi, message được gửi và transaction được commit. Fusion không được làm thay đổi các quan sát mà DSL cam kết.

### Test cancellation và failure

Hủy giữa pipeline, làm connector thất bại hoặc giả lập memory pressure. Kiểm tra buffer được giải phóng, không có output dở dang bị công bố là thành công và retry không nhân đôi side effect.

## 17. Benchmark và profiling

Benchmark phải trả lời một câu hỏi cụ thể: fusion giảm chi phí nào và có làm tăng chi phí khác không?

Một quy trình:

1. Chọn workload đại diện, gồm dữ liệu nhỏ và lớn.
2. Ghi baseline trước fusion.
3. Warm up runtime/JIT nếu có.
4. Chạy nhiều lần và ghi distribution latency.
5. Đo allocation, GC, memory và throughput.
6. Profile CPU để tìm dispatch, branch hoặc cache bottleneck.
7. Bật fusion và lặp lại cùng điều kiện.
8. Kiểm tra kết quả đúng bằng differential test.
9. So sánh p95/p99, không chỉ average.

Với Java, JMH phù hợp để benchmark microbenchmark có warm-up và fork được kiểm soát. Với query engine, dùng explain/analyze và dữ liệu đủ lớn để phản ánh I/O, memory và network. Không suy luận hiệu năng production từ một vòng lặp toy.

## 18. Những lỗi thiết kế thường gặp

**Gộp mọi stage thành một hàm lớn.** Code khó kiểm thử và khó giải thích. Giữ logical stage riêng, chỉ gộp ở physical execution khi có lợi.

**Xóa mọi collection trung gian.** Một số collection là snapshot hoặc kết quả được dùng lại. Chỉ loại bỏ cấu trúc không cần thiết.

**Giả định map/filter luôn stateless.** Function có thể đọc clock, random hoặc mutable state. Phân loại volatility và giữ số lần gọi.

**Gộp qua sort hoặc aggregate mà không xét semantics.** Các operator này có thể cần state toàn cục hoặc ordering. Chỉ pipeline phần có thể streaming.

**Bỏ qua NULL và exception order.** Rewrite đại số có thể sai trong three-valued logic hoặc khi function ném exception.

**Chỉ benchmark input nhỏ.** Allocation và memory traffic có thể chưa lộ rõ. Dùng dữ liệu đại diện và đo peak memory.

**Coi số operator ít hơn là nhanh hơn.** Một fused kernel quá lớn có thể giảm parallelism và tăng register pressure. Đo trên target runtime.

**Fusion làm mất backpressure.** Nếu producer chạy nhanh hơn consumer, queue có thể phình. Giữ bounded buffer và cancellation.

## 19. Quy trình quyết định fusion

Với mỗi cặp hoặc nhóm stage, hãy hỏi:

1. Có cấu trúc trung gian nào được tạo chỉ để chuyển dữ liệu giữa hai bước không?
2. Các stage có thể chạy theo từng record hoặc batch mà không cần toàn bộ input không?
3. Có dependency dữ liệu giữa iteration hoặc stage không?
4. Có side effect, exception, volatile function hoặc ordering contract không?
5. NULL, overflow, precision và collation có được giữ nguyên không?
6. Có cần materialization cho reuse, checkpoint, random access hoặc consistency không?
7. Fusion có làm giảm parallelism hoặc tăng memory/register pressure không?
8. Có thể kiểm thử equivalence với implementation tham chiếu không?
9. Benchmark đo được lợi ích trên workload thực tế không?

Nếu chưa chứng minh được tính hợp lệ, giữ ranh giới cũ. Nếu fusion hợp lệ nhưng lợi ích chưa rõ, đo trước khi bật mặc định.

## 20. Checklist trước khi bật fusion trong production

- Logical plan giữ nguyên ý nghĩa của từng phép biến đổi.
- Fusion chỉ diễn ra với stage có semantics tương thích.
- Side effect và function volatility được nhận diện.
- NULL, exception, ordering và numeric semantics được giữ.
- Materialization boundary cần thiết vẫn còn.
- Buffer có giới hạn và backpressure được kiểm soát.
- Memory spill và cleanup được kiểm tra.
- Parallelism và register pressure được đo.
- Fused và unfused implementation có differential tests.
- Property-based tests bao phủ edge cases.
- Benchmark dùng workload và dữ liệu đại diện.
- Explain/profiling có thể chỉ ra fused operator và lợi ích.
- Có cách tắt fusion để điều tra hoặc rollback.

## 21. Tự kiểm tra mức độ hiểu

1. Cấu trúc trung gian là gì và khi nào nó thực sự cần thiết?
2. Fusion khác common subexpression elimination như thế nào?
3. Loop fusion cần kiểm tra dependency và aliasing nào?
4. Vì sao Java Stream có thể tránh collection tạm giữa các intermediate operations?
5. Operation nào thường tạo materialization boundary?
6. Filter pushdown và operator fusion khác nhau ra sao?
7. Vì sao NULL, exception và volatile function ảnh hưởng tính hợp lệ của fusion?
8. Khi nào loop fission có thể nhanh hơn loop fusion?
9. Vì sao fused pipeline cần backpressure và memory budget?
10. Dùng differential test và benchmark để xác minh điều gì?

Gộp bước biến đổi có thể giảm allocation, memory traffic và overhead điều phối, nhưng chỉ hữu ích khi các bước thực sự có thể kết hợp mà không đổi semantics. Hãy giữ mô hình logic đủ rõ, để optimizer nhận diện cơ hội fusion, để physical engine chọn ranh giới thực thi phù hợp, và để benchmark cùng kiểm thử chứng minh lợi ích. Một engine tốt không loại bỏ mọi cấu trúc trung gian; nó chỉ loại bỏ những cấu trúc không mang giá trị về semantics, consistency, reuse hoặc recovery.
