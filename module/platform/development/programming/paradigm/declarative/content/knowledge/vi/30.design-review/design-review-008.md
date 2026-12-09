# So sánh lời giải khai báo với lời giải mệnh lệnh theo chi phí thực tế

Hai lời giải có thể tạo ra cùng một kết quả nhưng có chi phí rất khác nhau. Một câu SQL có thể đẩy lọc và tổng hợp xuống database; một Java Stream có thể mô tả pipeline rõ ràng trên dữ liệu đã nằm trong JVM; một vòng lặp có thể giảm allocation hoặc phù hợp hơn với thuật toán stateful. Không thể kết luận cách nào nhanh hơn chỉ bằng cách đếm dòng code hoặc nhìn cú pháp.

Đánh giá thiết kế cần bắt đầu từ **workload và vị trí dữ liệu**, sau đó đo chi phí CPU, I/O, network, memory, latency, throughput, độ phức tạp vận hành và rủi ro correctness. Mục tiêu là chọn cách biểu đạt đáp ứng yêu cầu với tổng chi phí hợp lý trong bối cảnh thực tế.

## 1. Cùng một yêu cầu, nhiều cách thực hiện

Giả sử hệ thống cần trả về 100 đơn hàng PAID có tổng tiền lớn nhất từ bảng orders. Kết quả cần có mã đơn, khách hàng và tổng tiền; nếu hai đơn bằng tiền thì sắp xếp theo order_id tăng dần.

Để ví dụ có thứ tự xác định, giả định total và order_id không NULL, order_id là duy nhất. Nếu schema cho phép NULL hoặc order_id trùng, phải định nghĩa NULL ordering và thêm khóa duy nhất làm tie-breaker trong cả SQL lẫn Java.

Yêu cầu có thể mô tả như sau:

- Điều kiện: status = PAID.
- Thứ tự: total giảm dần, order_id tăng dần.
- Giới hạn: 100 dòng.
- Projection: chỉ lấy order_id, customer, total.

Đây là cùng một semantics, nhưng nơi dữ liệu nằm và engine thực thi sẽ quyết định phần lớn chi phí.

## 2. SQL: đặc tả gần nơi dữ liệu được lưu

Nếu dữ liệu đang ở relational database, SQL có thể thực hiện toàn bộ công việc tại nơi lưu trữ:

~~~sql
SELECT order_id, customer, total
FROM orders
WHERE status = ?
ORDER BY total DESC, order_id ASC
FETCH FIRST 100 ROWS ONLY;
~~~

Giá trị PAID được bind bằng parameter. Database optimizer có thể chọn:

- Index scan nếu index phù hợp.
- Index-only scan nếu index chứa đủ cột và visibility condition cho phép.
- Sequential scan nếu phần lớn bảng cần đọc.
- Top-N sort thay vì sort toàn bộ kết quả.
- Parallel scan hoặc parallel plan nếu workload và cấu hình phù hợp.

SQL mô tả kết quả cần có. Optimizer chọn physical plan dựa trên statistics, cost model, constraints, index và trạng thái hệ thống. Câu SQL ngắn không bảo đảm plan rẻ; câu SQL dài cũng không nhất thiết chậm.

Một index minh họa có thể là:

~~~sql
CREATE INDEX idx_orders_status_total_order
ON orders (status, total DESC, order_id ASC)
INCLUDE (customer);
~~~

Index này có thể hỗ trợ predicate, ordering và projection trong một số DBMS. INCLUDE là cú pháp của một số hệ quản trị, không phải cú pháp portable cho mọi database. Khả năng dùng index-only scan, thứ tự index và INCLUDE phụ thuộc DBMS, storage layout, visibility map, selectivity và workload ghi. Index cũng làm tăng dung lượng, chi phí INSERT/UPDATE/DELETE và thời gian bảo trì.

## 3. Java Stream: pipeline trên dữ liệu trong JVM

Nếu ứng dụng đã có danh sách Order trong bộ nhớ:

~~~java
record OrderSummary(
    String orderId,
    String customer,
    BigDecimal total
) {}

List<OrderSummary> result = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .sorted(
        Comparator.comparing(Order::total)
            .reversed()
            .thenComparing(Order::orderId)
    )
    .limit(100)
    .map(order -> new OrderSummary(
        order.orderId(),
        order.customer(),
        order.total()
    ))
    .toList();
~~~

Stream diễn đạt chuỗi biến đổi. Intermediate operations thường lazy; terminal operation kích hoạt pipeline. Tuy nhiên, sorted cần đủ dữ liệu để xác định thứ tự toàn cục trong trường hợp tổng quát. Vì vậy, limit sau sorted không có nghĩa chỉ xử lý 100 phần tử đầu.

Với N đơn hàng phù hợp, cách sort tổng quát thường có chi phí cỡ O(N log N) và cần bộ nhớ phụ cho sort. Tùy implementation và nguồn dữ liệu, allocation và buffering có thể đáng kể.

## 4. Vòng lặp imperative: điều khiển thuật toán trực tiếp

Nếu dữ liệu đã ở JVM và chỉ cần top 100, có thể dùng min-heap kích thước tối đa 100 thay vì sort toàn bộ:

~~~java
Comparator<Order> bestFirst =
    Comparator.comparing(Order::total)
        .reversed()
        .thenComparing(Order::orderId);

Comparator<Order> worstFirst = bestFirst.reversed();

PriorityQueue<Order> top = new PriorityQueue<>(worstFirst);

for (Order order : orders) {
    if (order.status() != Status.PAID) {
        continue;
    }

    if (top.size() < 100) {
        top.add(order);
    } else if (bestFirst.compare(order, top.peek()) < 0) {
        top.poll();
        top.add(order);
    }
}

List<OrderSummary> result = top.stream()
    .sorted(bestFirst)
    .map(order -> new OrderSummary(
        order.orderId(),
        order.customer(),
        order.total()
    ))
    .toList();
~~~

Thuật toán này có chi phí xấp xỉ O(N log K) với K = 100, và giữ heap cỡ O(K), sau đó sort K phần tử cuối. Nó giảm công việc và memory khi K nhỏ so với N. Đổi lại, code có nhiều trạng thái và dễ sai hơn; comparator phải được kiểm tra kỹ để tránh đảo thứ tự hoặc thay nhầm phần tử.

Vì PriorityQueue lấy phần tử nhỏ nhất theo comparator ở đầu hàng đợi, dùng comparator đảo của bestFirst để top.peek() luôn là phần tử tệ nhất trong K phần tử đang giữ. Khi gặp candidate tốt hơn, thay phần tử đầu. Đây là invariant quan trọng cần test bằng các case bằng total, khác order_id và K nhỏ.

Đây là ví dụ vì sao không nên so sánh “Stream với loop” chỉ dựa trên syntax. Stream ở trên sort toàn bộ; loop dùng một thuật toán top-K khác. Nếu muốn so sánh abstraction công bằng, trước hết phải so cùng thuật toán, rồi mới so overhead của API.

Để so sánh Stream và loop cùng thuật toán full sort, loop có thể viết:

~~~java
List<Order> selected = new ArrayList<>();
for (Order order : orders) {
    if (order.status() == Status.PAID) {
        selected.add(order);
    }
}

selected.sort(
    Comparator.comparing(Order::total)
        .reversed()
        .thenComparing(Order::orderId)
);

List<OrderSummary> result = selected.stream()
    .limit(100)
    .map(order -> new OrderSummary(
        order.orderId(),
        order.customer(),
        order.total()
    ))
    .toList();
~~~

Loop này và Stream full-sort cùng có độ phức tạp O(N log N) sau filter, cùng cần giữ tập phù hợp để sort. Chênh lệch runtime nếu có cần benchmark; khác biệt thuật toán top-K chỉ nên so ở một phép so sánh riêng.

Các ví dụ dùng record và Stream.toList(), nên giả định Java 16 trở lên. Với Java cũ hơn, thay record bằng class và dùng Collectors.toList().

## 5. Định nghĩa semantics trước khi đo

Trước benchmark, phải thống nhất kết quả của ba cách:

- Chỉ đơn PAID.
- Top 100 theo total giảm dần.
- Tie-breaker order_id tăng dần.
- Projection cùng ba field.
- Quy tắc NULL của total và order_id.
- Có cho phép trùng order_id hay không.
- Kết quả có cần ổn định giữa các lần chạy không.

Nếu SQL loại dòng có total NULL trong ORDER BY theo một quy tắc còn Java comparator xử lý null khác, hai chương trình chưa tương đương. Nếu một cách lấy 100 dòng bất kỳ khi bằng điểm còn cách khác thêm tie-breaker, kết quả cũng chưa tương đương.

Correctness là điều kiện đầu tiên. Một chương trình nhanh hơn nhưng trả kết quả khác không phải là một tối ưu hợp lệ.

## 6. Chi phí thực tế gồm những gì?

Có thể phân tích tổng chi phí theo các nhóm:

| Nhóm chi phí | Câu hỏi cần trả lời |
|---|---|
| CPU | Bao nhiêu phép so sánh, transform, hash, serialization? |
| I/O | Bao nhiêu page/record được đọc hoặc ghi? Có random I/O không? |
| Network | Bao nhiêu byte qua DB connection hoặc service boundary? |
| Memory | Có bao nhiêu object, buffer, intermediate collection? |
| Allocation/GC | Tạo bao nhiêu object và GC pause/CPU ra sao? |
| Latency | P50, P95, P99 từ request đến kết quả? |
| Throughput | Bao nhiêu request hoặc record mỗi giây? |
| Contention | Lock, connection pool, CPU saturation, queueing? |
| Operational cost | Index, cache, deployment, tuning và observability tốn bao nhiêu? |
| Change cost | Code có dễ hiểu, test và sửa khi rule thay đổi? |

Không phải mọi chi phí đều có thể cộng thành một con số duy nhất. Một số là tài nguyên tiêu thụ, một số là giới hạn SLO hoặc chi phí con người. Hãy xác định mục tiêu tối ưu trước: latency thấp, throughput cao, cloud cost thấp, đơn giản vận hành hay dễ thay đổi.

## 7. Data locality thường quan trọng hơn cú pháp

Xét hai tình huống:

**Tình huống A — dữ liệu ở database:** 10 triệu dòng nằm trong PostgreSQL, ứng dụng chỉ cần 100 dòng. SQL filter và top-N ở database thường tránh kéo hàng triệu record qua network.

**Tình huống B — dữ liệu đã ở JVM:** 20.000 object đã được nạp từ một file hoặc cache. Chạy Stream hoặc loop trong bộ nhớ có thể rẻ hơn việc ghi dữ liệu vào database rồi query lại.

Đặt computation gần dữ liệu giúp giảm:

- Network transfer.
- Serialization/deserialization.
- Object materialization.
- Buffer ở application.
- Round-trip latency.

Nhưng computation gần dữ liệu không luôn luôn thắng. Database có thể đang bận, JVM có thể có CPU rảnh, hoặc phép biến đổi Java không thể biểu diễn hiệu quả bằng SQL. Phải đo cả hệ thống thay vì chỉ đo một đoạn code.

## 8. Mô hình chi phí truyền dữ liệu

Một phép ước lượng đơn giản:

\[
T_{transfer} \approx \frac{B}{R} + T_{roundtrip}
\]

Trong đó:

- B là số byte truyền.
- R là throughput hiệu dụng của network/connection.
- T_roundtrip là thời gian chờ thiết lập và phản hồi các lượt trao đổi.

Nếu query trả về 100 dòng × 200 byte ≈ 20 KB, chi phí truyền có thể nhỏ. Nếu tải 10 triệu dòng × 200 byte ≈ 2 GB rồi mới filter trong JVM, network và allocation có thể áp đảo CPU của predicate.

Đây chỉ là mô hình thô. Compression, protocol framing, TLS, fetch size, connection pooling, row decoding và network contention đều ảnh hưởng số đo thật.

## 9. Filter sớm và projection hẹp

Hai nguyên tắc thường giảm chi phí:

- Lọc càng gần nơi dữ liệu nằm càng tốt, nếu semantics và optimizer cho phép.
- Chỉ lấy các cột cần dùng.

Ví dụ không cần thiết:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

Nếu màn hình chỉ cần order_id, customer, total thì truy vấn hẹp hơn:

~~~sql
SELECT order_id, customer, total
FROM orders
WHERE status = 'PAID';
~~~

Projection hẹp giảm byte truyền, memory materialization và có thể cho phép covering/index-only access. Nhưng không nên tạo index rộng cho mọi projection: mỗi index có chi phí ghi, lưu trữ và cache.

Trong Java, map sang OrderSummary sau khi filter để tránh tạo summary cho các phần tử bị loại. Tuy vậy, nếu source đã là List<Order>, object Order gốc đã tồn tại; lợi ích chủ yếu là giảm object mới và dữ liệu downstream.

## 10. Độ phức tạp thuật toán: sort toàn bộ hay top-K?

Với N phần tử và K kết quả cần lấy:

| Cách | Chi phí thường gặp | Bộ nhớ phụ |
|---|---:|---:|
| Sort toàn bộ rồi limit | O(N log N) | O(N) hoặc phụ thuộc sort implementation |
| Min-heap top-K | O(N log K + K log K) | O(K) |
| Index hỗ trợ filter/order | Có thể gần O(log N + K) sau khi tìm range | Phụ thuộc index và DBMS |
| Full scan rồi top-N trong database | Đọc N dòng, giữ top-N state | Phụ thuộc plan/operator |

Đây là các mô hình độ phức tạp, không phải lời hứa về runtime. Nếu predicate rất selective, index có thể chỉ đọc một phần nhỏ. Nếu phần lớn bảng có status PAID, sequential scan có thể nhanh hơn index lookup ngẫu nhiên.

SQL không bảo đảm optimizer luôn chọn top-N plan. Cần kiểm tra execution plan và statistics. Loop top-K có thể tốt trên dữ liệu JVM nhưng phải cân nhắc CPU, heap, comparator và tính đúng của heap invariant.

## 11. Index có lợi ích và chi phí đi kèm

Index phù hợp có thể giảm số page cần đọc và hỗ trợ ordering. Tuy nhiên, index cũng:

- Tăng disk footprint.
- Chiếm buffer/cache.
- Tăng write amplification khi INSERT/UPDATE/DELETE.
- Tốn thời gian build, vacuum/reindex và backup.
- Có thể làm optimizer chọn plan tệ nếu statistics không phù hợp.

Không nên đánh giá index chỉ bằng một query đọc. Hãy đo workload tổng: tỷ lệ read/write, số query dùng index, độ chọn lọc, dữ liệu nóng/lạnh và chi phí vận hành.

Index composite có thứ tự cột quan trọng. Predicate trên cột đầu và sort keys tiếp theo có thể phù hợp; đổi thứ tự có thể làm index kém hữu ích. Cần đọc tài liệu DBMS và plan thực tế.

## 12. Java Stream và loop: overhead nào có thể xuất hiện?

Stream có thể tạo pipeline objects, lambda objects, spliterator và intermediate state. JIT có thể inline hoặc loại bỏ một số overhead, nhưng không nên giả định mọi abstraction đều miễn phí.

Loop có thể:

- Tránh một số abstraction/intermediate object.
- Dùng accumulator primitive hoặc cấu trúc dữ liệu chuyên biệt.
- Dừng sớm bằng break.
- Điều khiển state và exception rõ.

Stream có thể:

- Giúp pipeline dễ đọc.
- Khuyến khích function thuần.
- Dùng collector có sẵn.
- Hỗ trợ parallel execution khi workload phù hợp.

Trong nhiều ứng dụng, chi phí database/network lớn hơn chênh lệch nhỏ giữa Stream và loop. Tối ưu vòng lặp trước khi xử lý data locality, query plan hoặc số byte truyền thường không đem lại lợi ích lớn.

## 13. Allocation và garbage collection

Khi xử lý hàng triệu record, allocation có thể trở thành chi phí đáng kể:

- Tạo DTO cho từng row.
- Boxing primitive thành wrapper.
- Tạo intermediate List/Map.
- Tạo string hoặc object trong comparator.
- Buffer dữ liệu từ JDBC driver.

Stream không bắt buộc tạo một collection sau mỗi operator; pipeline intermediate thường lazy. Nhưng sorted, groupingBy, toList và các collector có thể giữ state hoặc materialize kết quả.

Loop cũng có thể allocation nhiều nếu tạo object không cần thiết. Cần đo allocation rate và GC bằng profiler/JFR, không suy luận từ số dòng hoặc tên API.

Nếu dữ liệu lớn, cân nhắc:

- Projection sang DTO nhỏ.
- Primitive streams khi thực sự có lợi.
- Collector có state giới hạn.
- Streaming/fetch cursor thay vì tải toàn bộ.
- Batch size và backpressure.
- Giảm boxing và object churn.

## 14. Parallel Stream không tự động nhanh hơn

Parallel Stream chia công việc thành nhiều task. Nó có thể cải thiện throughput với phép tính CPU-bound đủ lớn, độc lập và phân bố đều. Nó có thể chậm hơn khi:

- Dataset nhỏ, overhead chia task lớn.
- Công việc chủ yếu là I/O blocking.
- Có shared state hoặc contention.
- Split không đều hoặc skew.
- Common ForkJoinPool đang dùng chung với workload khác.
- CPU đã bão hòa.

Ví dụ không an toàn:

~~~java
List<Order> result = new ArrayList<>();
orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .forEach(result::add);
~~~

Nhiều thread có thể cùng sửa ArrayList. Dùng collector:

~~~java
List<Order> result = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
~~~

Ngay cả khi thread-safe, parallel execution vẫn có overhead và có thể thay đổi encounter order nếu dùng operation không giữ thứ tự. Cần xác định có cần ordering hay không và benchmark dưới concurrency tương tự production.

## 15. SQL parallelism và contention ở database

Database có thể dùng parallel scan, parallel aggregate hoặc parallel sort. Nhưng parallel query tiêu thụ CPU, memory grant, worker slots và I/O. Một query riêng lẻ nhanh hơn có thể làm throughput tổng giảm nếu chiếm quá nhiều tài nguyên.

Đánh giá cần xem:

- Query latency đơn lẻ.
- Concurrent throughput.
- CPU và I/O saturation.
- Lock/wait events.
- Connection pool queueing.
- Memory grant và spill.
- Ảnh hưởng lên workload khác.

Không tăng parallelism chỉ để cải thiện một benchmark isolated nếu production có nhiều query cạnh tranh.

## 16. Latency khác throughput

Latency là thời gian một request hoàn tất. Throughput là số request/record hoàn tất trong một đơn vị thời gian.

Một cách xử lý theo batch có thể tăng throughput nhưng làm request đầu tiên chờ lâu hơn. Parallelism có thể giảm latency cho một workload nhưng làm contention tăng khi nhiều request cùng chạy.

Khi review cần xác định:

- SLO latency P50/P95/P99.
- Throughput mục tiêu.
- Burst và concurrency.
- Queueing time so với service time.
- Deadline và timeout.
- Tỷ lệ lỗi/retry.

Không chỉ báo cáo average latency. Tail latency thường phản ánh queueing, lock, GC pause và I/O variance mà average che giấu.

## 17. Một mô hình cost tổng quát

Có thể dùng mô hình khái niệm:

\[
C_{total} =
C_{compute} + C_{io} + C_{network} + C_{memory}
+ C_{contention} + C_{operations}
\]

Với latency:

\[
T_{request} =
T_{queue} + T_{compute} + T_{io} + T_{network}
+ T_{serialization}
\]

Các thành phần có thể chồng lấp khi pipeline song song; do đó không phải lúc nào cũng cộng thời gian từng thành phần theo cách tuyến tính. Công thức giúp đặt câu hỏi và tổ chức phép đo, không phải cost formula của một runtime cụ thể.

## 18. Workload profile quyết định lựa chọn

| Workload | Điểm cần ưu tiên | Lựa chọn thường đáng xem xét |
|---|---|---|
| Dữ liệu lớn nằm trong database | Data locality, index, pushdown | SQL |
| Danh sách nhỏ đã có trong JVM | Readability, ít round-trip | Stream hoặc loop |
| CPU-bound, transform thuần | Allocation, vectorization, parallelism | Stream/loop benchmark cùng thuật toán |
| Tập N lớn, chỉ cần K nhỏ | Complexity và bounded memory | Heap top-K, database top-N/index |
| Stateful workflow, side effects | Control flow, retry, transaction | Imperative orchestration với declarative rules |
| Người dùng định nghĩa filter | Validation và security boundary | DSL có AST/allow-list |
| Nhiều backend | Semantics và conformance | Specification chung + backend adapter |

Đây là điểm bắt đầu để điều tra, không phải quy tắc tuyệt đối. Hãy chọn theo số đo và giới hạn hệ thống.

## 19. Benchmark công bằng cần kiểm soát điều gì?

So sánh SQL, Stream và loop chỉ có ý nghĩa nếu:

- Cùng dataset và phân bố dữ liệu.
- Cùng semantics, filter, sort, tie-breaker và null handling.
- Cùng projection và output shape.
- Cùng điều kiện cache nóng/lạnh.
- Cùng concurrency hoặc mô tả rõ khác biệt.
- Không tính thời gian tạo dữ liệu vào một bên mà bỏ qua bên kia.
- Không bỏ qua network/serialization ở một bên.
- Kết quả được tiêu thụ để tránh dead-code elimination.
- Có warmup và nhiều iteration.
- Có số đo variance và tail latency.

Không so một SQL query đã chạy trên cache nóng với Java code vừa khởi động JVM rồi kết luận từ một lần chạy.

## 20. Đo Java đúng cách

Với microbenchmark JVM, dùng JMH thay vì viết vòng lặp đo bằng System.nanoTime đơn giản.

Một benchmark cần:

- Warmup đủ để JIT biên dịch code nóng.
- Measurement iterations độc lập.
- Fork JVM để giảm nhiễu trạng thái trước đó.
- Dữ liệu được chuẩn bị ngoài vùng đo nếu mục tiêu là đo transform.
- Consume kết quả qua return value hoặc Blackhole.
- Tránh benchmark chỉ đo allocation của fixture.
- Kiểm tra GC/allocation khi cần.

Nếu mục tiêu là end-to-end request, benchmark cần bao gồm đúng phần cần tối ưu như deserialization, database call và serialization; đừng chỉ đo lambda nếu production còn nhiều chi phí khác.

## 21. Đo SQL đúng cách

Với database:

- Dùng EXPLAIN để đọc estimated plan.
- Dùng EXPLAIN ANALYZE khi cần actual rows và timing, hiểu rằng ANALYZE thực sự chạy query.
- Kiểm tra buffers/page reads, loops, rows và sort method.
- So sánh estimated rows với actual rows.
- Kiểm tra index usage và predicate pushdown.
- Theo dõi wait events, lock và connection pool.
- Chạy với dữ liệu có quy mô/phân bố gần production.

EXPLAIN ANALYZE có thể gây side effect nếu câu lệnh là INSERT/UPDATE/DELETE hoặc function có side effect. Dùng transaction rollback hoặc môi trường thử nghiệm phù hợp; rollback không đảo được mọi side effect ngoài database.

## 22. Cold cache và warm cache

Cold-cache test phản ánh trường hợp dữ liệu chưa có trong cache; warm-cache test phản ánh workload lặp lại với page/object đã nóng.

Hai trạng thái có thể đảo ngược kết luận:

- Index nhỏ và nóng có thể rất nhanh.
- Sequential scan có thể tốt khi phải đọc phần lớn bảng.
- Java Stream trên List đã nằm trong heap không tính chi phí tải List.
- Lần chạy đầu có thể chịu JIT, class loading và connection setup.

Ghi rõ trạng thái cache trong benchmark. Không xóa cache production để thử nghiệm nếu chưa có kế hoạch và quyền phù hợp.

## 23. Đọc số đo theo nhiều cấp

Một báo cáo benchmark nên có:

| Cấp | Số liệu |
|---|---|
| Request | P50/P95/P99 latency, error rate |
| Throughput | Requests/s, rows/s |
| CPU | Process CPU, DB CPU, utilization |
| Memory | Heap, RSS, peak memory |
| GC | Allocation rate, pause time |
| Database | Buffers, rows read, rows returned, spills, waits |
| Network | Bytes sent/received, round trips |
| Queue | Queue depth, wait time, pool saturation |
| Cost | Compute hours, storage, DB tier, operational effort |

Số đo phải gắn với workload, dataset size, hardware/runtime/DB version, config và commit. Nếu không, kết quả khó tái lập và dễ gây hiểu lầm.

## 24. Chi phí maintainability và change

Chi phí thực tế còn gồm thời gian hiểu, sửa và vận hành:

- Declarative query có thể ngắn nhưng execution plan cần kiến thức DB để debug.
- Stream có thể dễ đọc cho map/filter/reduce nhưng khó theo dõi khi lambda lồng sâu hoặc side effect.
- Loop có nhiều dòng nhưng state transition có thể rõ hơn.
- DSL giúp business user tự mô tả rule nhưng tạo thêm parser, validator, versioning, editor, diagnostics và security surface.

Đánh giá maintainability qua:

- Số khái niệm cần hiểu.
- Độ rõ của invariant.
- Khả năng test từng tầng.
- Khả năng quan sát khi lỗi.
- Số nơi phải sửa khi schema thay đổi.
- Backward compatibility.
- Chi phí đào tạo và vận hành.

Không dùng số dòng code làm thước đo duy nhất.

## 25. Chi phí correctness và side effects

Imperative code cho phép điều khiển thứ tự và side effect trực tiếp. Điều đó hữu ích trong workflow nhưng cũng làm tăng trách nhiệm quản lý state, retry và partial failure.

Declarative code có thể giúp optimizer thay đổi thứ tự thực hiện. Vì vậy:

- Predicate nên thuần và deterministic nếu có thể.
- Không ẩn gửi email hoặc ghi database trong filter/map.
- Transaction boundary cần được mô tả ở orchestration layer.
- Retry phải idempotent hoặc có deduplication.
- Cancellation phải giải phóng resource.
- Optimizer không được thay đổi semantics quan sát được.

Chi phí sửa một lỗi nghiệp vụ hoặc xử lý duplicate có thể lớn hơn mọi chênh lệch CPU giữa hai cách triển khai.

## 26. Ranh giới database và JVM

Một anti-pattern thường gặp:

~~~java
List<Order> allOrders = repository.findAll();

List<Order> paid = allOrders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
~~~

Nếu bảng rất lớn, findAll materialize dữ liệu không cần thiết vào heap. Hãy để database lọc:

~~~java
List<Order> paid = repository.findByStatus(Status.PAID);
~~~

Nếu logic tiếp theo không thể biểu diễn trong SQL, có thể lấy một tập đã giảm hoặc stream cursor/batch sang JVM. Cần cân nhắc transaction lifetime, connection occupancy, fetch size và backpressure.

Không giữ database cursor mở quá lâu nếu xử lý downstream chậm mà không có thiết kế rõ cho connection pool và timeout.

## 27. Pushdown có thể làm đổi semantics nếu không cẩn thận

Đẩy filter/projection xuống database thường giảm dữ liệu truyền, nhưng cần kiểm tra:

- Null semantics SQL so với Java.
- Collation và case sensitivity.
- Time zone/timestamp precision.
- Decimal rounding.
- Function có cùng semantics không.
- Ordering và tie-breaker.
- Integer overflow và cast.

Một phép filter trong Java có thể ném exception với null; SQL có thể loại dòng do UNKNOWN. Không được pushdown nếu kết quả thay đổi ngoài contract.

## 28. Tối ưu theo thứ tự tác động

Một thứ tự review thực dụng:

1. Xác nhận kết quả và semantics.
2. Xác định data location và data volume.
3. Đo end-to-end latency/throughput.
4. Tìm bottleneck lớn nhất: I/O, network, CPU, memory, contention.
5. Kiểm tra query plan hoặc allocation profile.
6. Giảm dữ liệu truyền và intermediate materialization.
7. Chọn thuật toán phù hợp như top-K thay vì full sort nếu cần.
8. Tối ưu API overhead hoặc loop sau khi đã xác định đó là bottleneck.
9. Đo lại dưới concurrency tương tự production.
10. Kiểm tra correctness, operability và rollback path.

Tránh micro-optimize một đoạn code trước khi biết phần nào chiếm thời gian thực.

## 29. Ví dụ review có số liệu giả định

Giả sử workload có 5 triệu đơn trong database, chỉ 2% là PAID và client cần top 100:

| Phương án | Dữ liệu qua network | Bộ nhớ application | Công việc chính |
|---|---:|---:|---|
| SELECT toàn bộ rồi Stream filter/sort | Có thể hàng GB | Rất lớn | Materialize, filter, sort |
| SQL filter + ORDER BY + LIMIT | Gần kích thước 100 dòng | Nhỏ | DB scan/index/top-N |
| Tải PAID rồi loop top-K | Theo số dòng PAID | Trung bình/lớn | Transfer 100.000 dòng, heap O(100) |

Đây là ví dụ định tính, không phải benchmark đã đo. SQL có thể dùng index và đọc ít page; cũng có thể scan phần lớn bảng nếu selectivity hoặc index không phù hợp. Phương án tải PAID rồi top-K có thể tốt nếu ứng dụng đã cần toàn bộ PAID cho nhiều bước khác, nhưng không hợp lý nếu chỉ cần 100 kết quả.

Kết luận review phải dựa trên EXPLAIN/actual metrics và end-to-end benchmark, không dựa trên bảng giả định này.

## 30. Decision matrix

| Tiêu chí | SQL | Java Stream | Imperative loop |
|---|---|---|---|
| Dữ liệu ở DB | Rất phù hợp | Thường cần transfer | Thường cần transfer |
| Dữ liệu đã ở JVM | Cần round-trip nếu đưa vào DB | Phù hợp | Phù hợp |
| Filter/sort/group cơ bản | Optimizer xử lý | Pipeline rõ | Tự quản lý |
| Top-K chuyên biệt | DB có thể chọn top-N/index | sorted thường sort toàn bộ | Có thể dùng heap O(K) |
| Stateful control flow | Hạn chế trong query | Hạn chế nếu side effect | Linh hoạt |
| Parallel execution | DB planner/worker | Parallel Stream | Tự tổ chức |
| Observability | Query plan, DB metrics | Profiler/JFR | Profiler/JFR |
| Side effects | DML/transaction rõ nhưng cần quản lý | Không nên ẩn trong pipeline | Dễ thấy thứ tự, vẫn cần quản lý |
| Maintainability | Cần hiểu SQL/schema/plan | Tốt với pipeline đơn giản | Tốt với stateful logic |

Decision matrix giúp đặt câu hỏi, không tự đưa ra quyết định. Một hệ thống có thể dùng cả ba: SQL giảm tập dữ liệu, Stream biến đổi trong JVM, loop thực hiện một thuật toán stateful chuyên biệt.

## 31. Review checklist

Trước khi chọn hoặc thay đổi implementation:

- Các phương án có cùng semantics và output contract không?
- Dữ liệu nằm ở đâu và có bao nhiêu dòng/byte?
- Có thể pushdown filter/projection/grouping không?
- Có index phù hợp và chi phí ghi của index là bao nhiêu?
- Thuật toán có cần sort toàn bộ hay chỉ top-K?
- Memory, allocation và GC có được đo không?
- P50/P95/P99 và throughput có đáp ứng SLO không?
- Benchmark có warmup, repeat, concurrency và cache condition rõ không?
- SQL plan có actual rows, buffers, loops và spill được kiểm tra không?
- Có side effect, transaction, retry hoặc cancellation không?
- Có khác biệt NULL, collation, timezone hoặc decimal giữa backend không?
- Chi phí vận hành, debug và thay đổi rule có được tính không?
- Có thể rollback hoặc so sánh shadow result không?

## 32. Quy trình design review

Một buổi review có thể theo trình tự:

1. Viết workload profile: data size, distribution, concurrency, burst và SLO.
2. Chốt semantics và test cases chung.
3. Liệt kê các phương án khả thi: SQL, Stream, loop hoặc kết hợp.
4. Xác định data movement và physical operations của từng phương án.
5. Nêu giả định về index, cache, memory và parallelism.
6. Thiết kế benchmark công bằng và phép đo production.
7. So sánh correctness, latency, throughput, resource use và change cost.
8. Chọn phương án, ghi lại trade-off và ngưỡng cần xem xét lại.
9. Triển khai theo rollout có quan sát và khả năng rollback.

Decision record nên ghi lý do chọn, phương án đã cân nhắc, số đo, môi trường benchmark và giới hạn của kết luận. Khi workload thay đổi, review lại thay vì xem quyết định cũ là đúng vĩnh viễn.

## 33. Bài tập review

Một service có hai triệu bản ghi trong database. Mỗi request cần lọc theo tenant, status, khoảng ngày; nhóm theo customer; trả về 20 customer có tổng doanh thu cao nhất.

Hãy chuẩn bị review:

1. Viết SQL dùng WHERE, GROUP BY, HAVING/ORDER BY và top-N.
2. Mô tả phương án tải dữ liệu về JVM rồi dùng Stream.
3. Mô tả loop với top-K heap sau khi dữ liệu đã ở JVM.
4. Liệt kê dữ liệu cần truyền và intermediate state của từng phương án.
5. Xác định index candidate và write cost.
6. Nêu khác biệt null, decimal, timezone và tenant authorization.
7. Thiết kế benchmark và metrics cần thu.
8. Đưa ra lựa chọn cho trường hợp dữ liệu chủ yếu ở database, rồi nêu điều kiện có thể khiến lựa chọn thay đổi.

Một câu trả lời tốt không chỉ nói SQL nhanh hơn. Nó giải thích tại sao data locality, grouping pushdown, index, cardinality và network transfer làm phương án đó phù hợp với workload cụ thể; đồng thời nêu số đo cần có để xác nhận.

## Ghi nhớ

So sánh lời giải khai báo và mệnh lệnh phải bắt đầu từ semantics, workload và vị trí dữ liệu. SQL có lợi thế khi lọc/tổng hợp gần database; Stream phù hợp với pipeline trên dữ liệu trong JVM; loop hữu ích khi cần thuật toán chuyên biệt hoặc stateful control flow. Chi phí thật gồm CPU, I/O, network, memory, allocation/GC, latency, throughput, contention và vận hành. Dùng query plan, profiler và benchmark công bằng để tìm bottleneck; không suy luận tốc độ từ độ ngắn của cú pháp. Chọn theo số đo và SLO, ghi lại trade-off, rồi review lại khi workload thay đổi.
