# Hợp nhất toán tử và giảm chi phí truyền dữ liệu

Một dataflow graph thường được xây từ nhiều toán tử nhỏ như `filter`, `map`, `flatMap`, `project`, `aggregate` và `sink`. Cách chia nhỏ giúp pipeline dễ đọc, tái sử dụng và kiểm thử. Tuy nhiên, nếu runtime thực thi từng toán tử như một stage độc lập, mỗi ranh giới có thể tạo thêm lời gọi hàm, object trung gian, queue, serialization hoặc lần đọc/ghi bộ nhớ.

**Operator fusion** hợp nhất các toán tử tương thích thành một đơn vị thực thi để giảm chi phí trung gian. Ví dụ, thay vì tạo danh sách mới sau `filter`, rồi duyệt danh sách đó để `map`, runtime có thể lọc và biến đổi từng record trong cùng một vòng lặp. Khi dữ liệu không phải đi qua một ranh giới phân tán, việc hợp nhất có thể giảm allocation, memory traffic và scheduling overhead.

Tuy nhiên, hợp nhất không phải lúc nào cũng tốt. Một ranh giới có thể cần thiết để shuffle dữ liệu, chạy song song, cô lập lỗi, giữ state, checkpoint hoặc tạo backpressure. Tối ưu đồ thị phải cân bằng chi phí thực thi với semantics, khả năng quan sát và khả năng lập lịch.

Bài này thuộc chương **Tối ưu đồ thị** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ tìm hiểu operator/loop fusion, predicate và projection pushdown, loại bỏ materialization, cost model cho data movement, các ranh giới không nên hợp nhất, ví dụ Java và cách kiểm chứng tối ưu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích operator fusion và loop fusion bằng đồ thị trước/sau tối ưu.
2. Nhận diện chi phí của intermediate materialization, object allocation, queue và stage scheduling.
3. Áp dụng predicate pushdown, projection pushdown và gộp các phép biến đổi liên tiếp.
4. Phân biệt vertical fusion, horizontal fusion và code generation/vectorization.
5. Xác định ranh giới cần giữ như shuffle, repartition, async I/O, stateful operator và side effect.
6. Đánh giá ảnh hưởng của fusion tới parallelism, backpressure, checkpoint, metrics và failure isolation.
7. Dùng cost model và benchmark để xác định tối ưu có cải thiện thực tế hay không.

## 1. Vì sao hợp nhất toán tử giúp giảm chi phí?

Xét pipeline:

```mermaid
flowchart LR
    S["Source"] --> F["Filter"]
    F --> M["Map"]
    M --> P["Project fields"]
    P --> K["Sink"]
```

Nếu mỗi node materialize output thành một collection/queue riêng, một record có thể được đọc, tạo object mới, ghi vào buffer, đọc lại và chuyển tiếp qua nhiều lần. Với N record và K ranh giới materialization, lượng data movement có thể tăng theo số lần trung gian mà record phải đi qua.

Fusion biến các node tương thích thành một pipeline thực thi chung:

```mermaid
flowchart LR
    S["Source"] --> X["Fused operator\nfilter → map → project"]
    X --> K["Sink"]
```

Thay vì ghi toàn bộ output của `filter` ra một cấu trúc trung gian rồi đọc lại, fused operator có thể thực hiện:

1. Đọc một record.
2. Kiểm tra predicate.
3. Nếu đạt điều kiện, tính các field cần thiết.
4. Phát kết quả tới downstream.

Record bị filter loại bỏ không cần tạo object output. Record được giữ lại có thể đi thẳng tới toán tử kế tiếp mà không cần materialize toàn bộ tập trung gian.

### Các loại chi phí được giảm

| Chi phí | Vì sao fusion có thể giảm? |
| --- | --- |
| **Intermediate allocation** | Không cần tạo collection/record trung gian cho từng stage. |
| **Memory traffic** | Giảm ghi rồi đọc lại cùng dữ liệu từ RAM/cache. |
| **Function dispatch** | Có thể inline hoặc sinh code gọi trực tiếp các phép biến đổi. |
| **Queue/buffer overhead** | Có thể bỏ queue giữa các operator chạy đồng bộ cùng task. |
| **Scheduling overhead** | Ít stage/task nhỏ cần điều phối hơn. |
| **Serialization** | Nếu các operator ở cùng process/partition, dữ liệu không cần encode/decode giữa từng node. |

Fusion không làm phép tính nghiệp vụ biến mất. Nó giảm chi phí triển khai giữa các phép tính. Nếu pipeline bị giới hạn bởi network shuffle, disk I/O hoặc một hàm xử lý rất nặng, fusion đơn thuần có thể chỉ cải thiện một phần nhỏ.

## 2. Operator fusion và loop fusion

### Operator fusion

Operator fusion gộp nhiều node dataflow thành một execution unit. Runtime có thể chạy các operator liên tiếp trên cùng thread/task và truyền record qua các lời gọi trực tiếp hoặc callback nội bộ.

Ví dụ `filter → map → sink` có thể được thực thi theo từng record thay vì tạo ba stage vật lý độc lập. Các node logic vẫn có thể tồn tại trong plan để phục vụ tối ưu, lineage và metrics; fusion chủ yếu thay đổi execution plan.

### Loop fusion

Loop fusion hợp nhất nhiều vòng lặp duyệt cùng dữ liệu thành một vòng lặp. Ví dụ:

Lưu ý: Java Stream thường đã thực thi các intermediate operation như `filter` và `map` theo kiểu lazy trong cùng một traversal khi kết thúc bằng terminal operation; chúng không tự động tạo list trung gian sau mỗi operator. Ví dụ dưới đây cố ý gọi `toList()` giữa hai pipeline để minh họa một ranh giới materialization tường minh.

```java
// Hai lượt duyệt: filter tạo list trung gian, map duyệt lại list đó.
List<Integer> selected = values.stream()
        .filter(value -> value > 10)
        .toList();
List<Integer> doubled = selected.stream()
        .map(value -> value * 2)
        .toList();
```

Có thể viết thành một lượt duyệt:

```java
List<Integer> doubled = new ArrayList<>();
for (int value : values) {
    if (value > 10) {
        doubled.add(value * 2);
    }
}
```

Trong phiên bản hợp nhất, mỗi input chỉ được duyệt một lần và không tạo list `selected`. Nếu chỉ cần tính tổng các giá trị đã biến đổi, có thể tiếp tục aggregate ngay trong vòng lặp mà không cần tạo `doubled`.

### Vertical và horizontal fusion

- **Vertical fusion:** hợp nhất các operator nối tiếp trên cùng đường dữ liệu, ví dụ `filter → map → project`.
- **Horizontal fusion:** gộp các nhánh hoặc phép tính cùng đọc một input để dùng chung scan/decoded record, ví dụ tính đồng thời `count` và `sum` trên cùng stream.

Horizontal fusion có thể giảm việc đọc nguồn nhiều lần, nhưng cần quản lý nhánh có tốc độ khác nhau và lỗi riêng. Nếu một nhánh chậm, việc dùng chung source hoặc buffer có thể khiến các nhánh khác bị backpressure theo.

## 3. Predicate pushdown và projection pushdown

Fusion giảm chi phí giữa các operator; **pushdown** giảm lượng dữ liệu phải đi vào những operator đắt hơn. Hai kỹ thuật thường đi cùng nhau.

### Predicate pushdown

Predicate pushdown đưa điều kiện lọc về gần source nhất có thể. Nếu source hỗ trợ lọc, hệ thống chỉ đọc hoặc chỉ truyền những record thỏa điều kiện.

```mermaid
flowchart TD
    A["Before: scan all columns/rows"] --> B["Deserialize all records"]
    B --> C["Filter status = PAID"]
    C --> D["Join / Aggregate"]
```

Sau khi pushdown:

```mermaid
flowchart TD
    A["Source scan with predicate"] --> B["Read matching records only"]
    B --> C["Join / Aggregate"]
```

Ví dụ truy vấn:

```sql
SELECT customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMP '2026-12-01 00:00:00';
```

Nếu storage engine hỗ trợ predicate pushdown, điều kiện có thể được áp dụng ngay tại scan/partition metadata hoặc file reader. Điều này giảm bytes đọc, record deserialize và dữ liệu chuyển tới downstream.

Không phải predicate nào cũng pushdown được. Điều kiện gọi hàm không deterministic, phụ thuộc state ngoài, hoặc có semantics khác giữa source và runtime có thể không an toàn. Cần bảo toàn null semantics, collation, timezone và kiểu dữ liệu.

### Projection pushdown

Projection pushdown chỉ đọc những cột downstream thực sự cần. Nếu bảng có 80 cột nhưng pipeline chỉ dùng `customer_id`, `status` và `amount`, reader không cần materialize 77 cột còn lại.

```text
Input schema: 80 columns
Required fields: customer_id, status, amount
Projected schema: 3 columns
```

Projection giảm I/O, bytes network, allocation và chi phí serialization. Với columnar storage, reader có thể bỏ qua hoàn toàn các column chunk không cần thiết.

### Kết hợp filter và projection

Thứ tự tối ưu thường là push predicate và projection càng gần source càng tốt, sau đó fusion các phép biến đổi nhẹ còn lại. Tuy nhiên, optimizer phải giữ field cần cho predicate/join/group key dù field đó không có trong output cuối.

Ví dụ output chỉ cần `customer_id` và `total`, nhưng join cần `order_id` để match; optimizer phải giữ `order_id` đến sau join rồi mới loại bỏ.

## 4. Loại bỏ materialization và intermediate data

Materialization xảy ra khi một stage ghi toàn bộ kết quả vào collection, buffer, file hoặc storage rồi stage sau đọc lại. Nó hữu ích khi cần reuse, checkpoint, exchange hoặc tách lịch thực thi; nhưng có thể lãng phí nếu dữ liệu chỉ được dùng đúng một lần.

### Materialize hay stream-through?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Output chỉ dùng một lần bởi operator kế tiếp | Stream-through/fusion | Không cần lưu toàn bộ kết quả trung gian. |
| Nhiều nhánh cùng dùng kết quả đắt tiền | Materialize/cache có kiểm soát | Tránh tính lại cùng một upstream nhiều lần. |
| Cần shuffle hoặc repartition | Materialize/exchange boundary | Dữ liệu phải được phân phối và fetch theo partition đích. |
| Cần checkpoint/recovery | Snapshot state hoặc durable intermediate theo runtime | Cần khôi phục tiến độ sau failure. |
| Consumer cần random access hoặc sort toàn cục | Materialize/buffer phù hợp | Toán tử downstream cần nhìn lại nhiều phần dữ liệu. |
| Dữ liệu lớn hơn memory | Stream, spill hoặc external storage | Tránh giữ toàn bộ tập trong heap. |

### Eliminate intermediate collection

Ví dụ cần tính tổng số tiền của các đơn hàng đã thanh toán:

```java
// Tạo list trung gian sau filter và list sau map.
List<Long> paidAmounts = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .map(Order::amount)
        .toList();
long total = paidAmounts.stream()
        .mapToLong(Long::longValue)
        .sum();
```

Có thể gộp thành một terminal reduction:

```java
long total = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .mapToLong(Order::amount)
        .sum();
```

Phiên bản sau không tạo list `paidAmounts`. Với nguồn lớn hoặc stream liên tục, việc không materialize intermediate result có thể giảm đáng kể memory footprint.

### Reuse và cache: tránh tối ưu sai

Nếu hai nhánh cùng dùng một phép parse/lookup đắt tiền, fusion riêng từng nhánh có thể khiến phép tính chạy hai lần. Khi đó cache/materialize một lần có thể rẻ hơn tính lại. Quyết định phụ thuộc vào chi phí producer, kích thước dữ liệu, số consumer, thời gian sống và khả năng invalidation.

## 5. Code generation, inlining và vectorization

Fusion có thể được triển khai ở nhiều mức:

- **Runtime composition:** operator gọi trực tiếp operator kế tiếp trong cùng task.
- **Function inlining:** compiler/runtime thay lời gọi hàm nhỏ bằng thân hàm để giảm dispatch và mở thêm cơ hội tối ưu.
- **Loop fusion:** gộp nhiều vòng duyệt thành một vòng.
- **Generated operator:** sinh một đoạn code chuyên biệt cho chuỗi operator đã biết tại plan time.
- **Vectorized execution:** xử lý một batch/vector nhiều giá trị cùng lúc để tận dụng CPU SIMD và giảm overhead per-record.


Ví dụ, thay vì gọi `filter` rồi `map` cho từng object qua nhiều lớp abstraction, engine có thể sinh một operator chuyên biệt:

```java
// Pseudocode của generated fused operator.
while (input.hasNext()) {
    Row row = input.next();
    if (row.statusCode() == PAID) {
        output.collect(new Result(row.customerId(), row.amount() * TAX_FACTOR));
    }
}
```

Code generation có thể giảm virtual dispatch và cho compiler thấy nhiều phép tính trong cùng một context. Nhưng generated code có thể lớn, tốn compile time, làm tăng instruction-cache pressure hoặc gây khó debug. Cần giới hạn kích thước fusion group và fallback khi codegen không phù hợp.

### Vectorization không giống fusion

Vectorization xử lý nhiều giá trị trong một batch, thường theo columnar layout hoặc primitive arrays. Fusion kết hợp các bước; vectorization thay đổi cách mỗi bước xử lý dữ liệu. Hai kỹ thuật có thể kết hợp: fused vectorized pipeline có thể đọc batch, áp dụng mask filter, transform cột và ghi output batch.

### Khi nào vectorization kém hiệu quả?

- Record có schema rất không đồng nhất hoặc nhiều object pointer.
- Hàm xử lý có branch khó dự đoán hoặc logic phức tạp theo từng record.
- Batch quá nhỏ khiến overhead tạo vector lớn hơn lợi ích.
- Phải chuyển qua lại liên tục giữa row và column format.

Không nên kết luận vectorized execution luôn nhanh hơn; cần benchmark trên dữ liệu, CPU và operator thực tế.

## 6. Ranh giới không nên fusion tùy tiện

Một graph boundary thường có ý nghĩa về dữ liệu, tài nguyên hoặc semantics. Xóa nó có thể làm thay đổi hành vi hoặc mất khả năng vận hành.

| Ranh giới | Vì sao cần giữ? | Có thể tối ưu gì? |
| --- | --- | --- |
| **Shuffle/repartition** | Cần chuyển record tới partition sở hữu key/range | Push filter/project trước shuffle, combine local, giảm payload. |
| **Global sort/barrier** | Cần biết đủ phạm vi trước khi phát thứ tự cuối | Top-k, external sort, giảm field và số record trước barrier. |
| **Async I/O** | Tách latency I/O khỏi compute và cho phép concurrency | Fuse bước chuẩn bị request/parse nhẹ; giữ giới hạn in-flight và completion semantics. |
| **Stateful operator** | Có state, timer, key ownership và checkpoint lifecycle | Fuse operator quanh state boundary nếu ownership/ordering vẫn rõ. |
| **Window/watermark** | Có trigger, event-time progress và cleanup | Fuse transform per-event trong cùng window stage; giữ trigger semantics. |
| **Side effect/sink** | Có transaction, retry và idempotency boundary | Gộp phép chuẩn hóa trước commit; không bỏ commit protocol. |
| **Error isolation** | Cần cô lập lỗi theo record/partition/service | Fusion có chọn lọc; giữ ranh giới retry/quarantine nếu cần. |

### Shuffle boundary

`map → filter → project` thường có thể fusion trước shuffle để giảm payload. Nhưng nếu downstream cần hash partition theo key, exchange vẫn phải tồn tại. Fusion xuyên qua shuffle chỉ có thể xảy ra nếu runtime có chiến lược exchange khác nhưng vẫn đảm bảo mọi key đến đúng partition.

### Async boundary

Một operator async có thể có nhiều request in-flight và hoàn tất không theo thứ tự gửi. Nếu fusion làm biến mất queue/demand boundary hoặc thay đổi thứ tự output, semantics có thể đổi. Cần giữ correlation ID, concurrency limit, timeout, cancellation và quy tắc ordered/unordered completion.

### Stateful và checkpoint boundary

Có thể hợp nhất phép parse/filter nhẹ ngay trước keyed state, nhưng không được làm state bị cập nhật ngoài checkpoint protocol hoặc chuyển key sang task không sở hữu nó. Fusion phải bảo toàn snapshot cut, timer, watermark và state update order.

## 7. Cost model: tính toán hay di chuyển dữ liệu?

Một tối ưu graph nên dựa trên bottleneck thực tế. Có thể phân rã thời gian thực thi:

\[
T_{total} \approx T_{compute} + T_{memory} + T_{network} + T_{disk} + T_{scheduling}
\]

Các thành phần thường chồng lấn khi pipeline có concurrency, nên đây là mô hình tư duy chứ không phải phép cộng chính xác trong mọi runtime. Fusion chủ yếu giảm `T_memory`, một phần `T_compute` do dispatch/allocation và `T_scheduling` giữa các operator nhỏ. Predicate/projection pushdown có thể giảm `T_network` và `T_disk` bằng cách giảm bytes đầu vào.

### Ước lượng data movement

Nếu có `N` record, kích thước trung bình `S` bytes và pipeline ghi/đọc intermediate `K` lần, lượng memory traffic trung gian có thể xấp xỉ:

\[
Bytes_{intermediate} \approx 2 \times N \times S \times K
\]

Hệ số 2 đại diện một lượt ghi và một lượt đọc; thực tế còn phụ thuộc cache, object layout, compression và copy. Nếu fusion bỏ được một lần materialization, nó có thể tránh khoảng `2NS` bytes traffic ở ranh giới đó.

### Ví dụ định lượng

Giả sử 10 triệu record, mỗi record trung bình 64 bytes. Một intermediate collection được ghi và đọc lại có payload xấp xỉ:

```text
10,000,000 × 64 × 2 = 1,280,000,000 bytes
≈ 1.28 GB (decimal), chưa tính object/header/allocator overhead
```

Nếu pipeline tạo hai intermediate collection tương tự, traffic payload có thể gần 2.56 GB. Fusion loại bỏ được một collection có thể giảm đáng kể memory traffic, nhưng mức tăng tốc cuối cùng còn phụ thuộc CPU, cache hit, GC và tốc độ source/sink.

### Khi fusion không giúp nhiều

- Operator chủ yếu chờ network hoặc remote service.
- Shuffle bytes chiếm phần lớn thời gian; cần giảm dữ liệu trước exchange hoặc xử lý skew.
- Một phép tính CPU-bound rất nặng chi phối thời gian, còn dispatch overhead nhỏ.
- Source/sink throughput là giới hạn cứng.
- Pipeline đã được runtime fusion/codegen tự động và benchmark không còn thấy intermediate materialization đáng kể.

## 8. Scheduling, parallelism và backpressure sau fusion

Fusion giảm số operator execution unit, nhưng cũng có thể giảm điểm lập lịch độc lập. Một fused task dài có thể giữ thread lâu hơn và làm khó cân bằng tải nếu các operator có chi phí rất khác nhau.

### Tác động tới parallelism

Nếu `filter` nhẹ và `map` nhẹ, fusion thường có lợi vì overhead giữa chúng lớn hơn chi phí điều phối. Nếu operator A rất nhẹ nhưng operator B nặng và cần scale độc lập, fusion có thể khiến cả nhóm bị giới hạn theo parallelism chung. Giữ stage boundary có thể cho phép B có số worker riêng hoặc tách CPU/memory resource.

### Backpressure

Queue giữa các operator có thể là nơi hấp thụ burst và truyền tín hiệu demand ngược upstream. Fusion loại bỏ queue có thể giảm buffer/memory, nhưng cũng có thể làm producer và consumer chạy trong cùng call stack/thread. Khi sink chậm, upstream bị block trực tiếp; cần xác định đây có phải hành vi mong muốn không.

### Batch size và yield point

Một fused loop xử lý hàng triệu record liên tục có thể chiếm worker quá lâu. Runtime có thể cần yield/checkpoint point theo batch hoặc giới hạn số record mỗi firing để bảo đảm fairness giữa task. Batch quá nhỏ tăng dispatch overhead; batch quá lớn tăng latency và giảm khả năng phản hồi cancellation.

### Metrics sau fusion

Khi nhiều operator logic trở thành một execution unit, metrics per-operator có thể khó tách. Runtime nên giữ logical operator ID hoặc instrumentation hooks để vẫn quan sát được thời gian, số record vào/ra và lỗi theo từng node logic.

## 9. Ví dụ Java 17: fusion cho filter, map và aggregate

Ví dụ sau tính tổng tiền và số đơn đã thanh toán. Phiên bản đầu tạo danh sách trung gian sau filter/map; phiên bản thứ hai hợp nhất filter, transform và aggregate trong một lượt duyệt. Phiên bản fused không tạo list các amount trung gian.

```java
import java.util.List;

public class OperatorFusionDemo {
    enum Status { PAID, PENDING, CANCELLED }

    record Order(String customerId, Status status, long amount) {}
    record Summary(long paidCount, long totalAmount) {}

    static Summary materialized(List<Order> orders) {
        List<Long> paidAmounts = orders.stream()
                .filter(order -> order.status() == Status.PAID)
                .map(Order::amount)
                .toList();

        long total = paidAmounts.stream()
                .reduce(0L, Math::addExact);
        return new Summary(paidAmounts.size(), total);
    }

    static Summary fused(List<Order> orders) {
        long count = 0;
        long total = 0;

        for (Order order : orders) {
            if (order.status() != Status.PAID) {
                continue;
            }

            long projectedAmount = order.amount();
            count = Math.addExact(count, 1L);
            total = Math.addExact(total, projectedAmount);
        }

        return new Summary(count, total);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("C1", Status.PAID, 100),
                new Order("C2", Status.PENDING, 50),
                new Order("C1", Status.PAID, 75),
                new Order("C3", Status.CANCELLED, 20)
        );

        System.out.println(materialized(orders)); // Summary[paidCount=2, totalAmount=175]
        System.out.println(fused(orders));        // Summary[paidCount=2, totalAmount=175]
    }
}
```

Cả hai phiên bản phải cho cùng kết quả. `fused` duyệt mỗi order một lần, chỉ lấy field `amount` sau khi record vượt qua filter, không tạo `paidAmounts`, và cập nhật count/total ngay. Cả hai dùng `Math.addExact` nên cùng phát hiện overflow thay vì âm thầm wrap.

### Horizontal fusion: nhiều aggregate trên một lượt

Cùng một vòng lặp có thể tính nhiều aggregate cùng lúc:

```java
long paidCount = 0;
long paidTotal = 0;
long maxAmount = Long.MIN_VALUE;
for (Order order : orders) {
    if (order.status() != Status.PAID) continue;
    paidCount = Math.addExact(paidCount, 1);
    paidTotal = Math.addExact(paidTotal, order.amount());
    maxAmount = Math.max(maxAmount, order.amount());
}
```

Một lượt scan phục vụ count, sum và max. Cách này giảm đọc input lặp lại, nhưng state accumulator tăng theo số aggregate và logic loop có thể phức tạp hơn. Nếu aggregate có chi phí rất khác nhau hoặc cần parallelism riêng, giữ các nhánh độc lập đôi khi tốt hơn.

## 10. Bảo toàn semantics khi fusion

Tối ưu chỉ hợp lệ nếu kết quả quan sát được giữ nguyên theo hợp đồng của pipeline. Một số khác biệt dễ bị bỏ qua:

### Thứ tự và side effect

Nếu operator có side effect (ghi log, cập nhật biến, gọi API), fusion/reordering có thể thay đổi thứ tự gọi hoặc số lần thực hiện. Optimizer không được coi hàm có side effect như pure function. Nên giữ transformation thuần và đưa side effect về sink/commit boundary có kiểm soát.

### Exception và error boundary

Hai pipeline có thể cho cùng output khi không lỗi nhưng khác behavior khi một record gây exception. Nếu stage riêng có retry/quarantine theo operator, fusion có thể khiến exception lan qua cả fused group. Cần xác định lỗi được bắt theo record, operator hay task; giữ error boundary khi đó là một phần của semantics.

### Null, type conversion và overflow

Pushdown/fusion phải bảo toàn quy tắc null, cast, decimal precision, timezone, string collation và overflow. Ví dụ chuyển `filter` qua phép cast có thể thay đổi record lỗi: trước tối ưu, cast chỉ chạy trên record đã qua filter; sau reordering, cast có thể chạy trên cả record sẽ bị loại.

### Short-circuit và cancellation

`limit`, `take`, `findFirst` hoặc `anyMatch` có thể dừng upstream sớm. Fusion không được tiếp tục xử lý thêm record vượt quá điểm short-circuit nếu điều đó tạo side effect hoặc resource usage quan sát được. Với async operator, cancellation cần truyền tới request đang in-flight.

### Nondeterminism và concurrency

Nếu operator xử lý song song, thứ tự output có thể khác input. Fusion có thể vô tình tuần tự hóa hoặc tăng concurrency; cả hai đều có thể đổi timing và ordering. Chỉ reorder khi semantics cho phép, ví dụ phép aggregate associative/commutative theo kiểu số học và quy tắc rounding đã được xác định.

## 11. Quy trình tối ưu đồ thị

Một optimizer thường biến đổi logical plan trước, sau đó chọn physical execution plan. Một quy trình hợp lý gồm:

1. **Normalize plan:** chuẩn hóa biểu thức, kiểu dữ liệu và operator để các pattern tương đương có thể nhận diện.
2. **Push filters:** đưa predicate xuống gần source nhất khi semantics cho phép.
3. **Push projections:** chỉ giữ field cần thiết cho predicate, join, group và output.
4. **Simplify expressions:** constant folding, loại phép cast/transform dư thừa và common subexpression elimination khi an toàn.
5. **Fuse compatible operators:** gộp các transformation stateless hoặc các operator có thể chia sẻ một execution loop.
6. **Choose physical boundaries:** giữ shuffle, state, async, sort, checkpoint và sink commit boundary cần thiết.
7. **Estimate cost:** tính selectivity, row width, partition count, memory, network bytes và parallelism.
8. **Instrument and compare:** so sánh plan trước/sau và benchmark trên dữ liệu đại diện.

### Một số phép rewrite thường gặp

| Rewrite | Trước | Sau | Điều kiện |
| --- | --- | --- | --- |
| Filter fusion | `filter(p1) → filter(p2)` | `filter(p1 && p2)` | Predicate thuần; cần giữ short-circuit/error semantics. |
| Map fusion | `map(f) → map(g)` | `map(g ∘ f)` | Thứ tự và exception behavior tương đương. |
| Filter-map fusion | `filter(p) → map(f)` | Một loop: nếu `p(x)` thì emit `f(x)` | Không chạy `f` trên record bị loại. |
| Projection pruning | `project(a,b,c) → project(a)` | Chỉ giữ `a` nếu không còn consumer cần field khác | Không loại field dùng cho predicate/join/key/side output. |
| Constant folding | `map(x → x * (2+3))` | `map(x → x * 5)` | Không đổi overflow, precision hoặc exception semantics. |
| Common subexpression | Tính `parse(x)` ở hai nhánh | Tính một lần và chia sẻ kết quả | Hàm deterministic/pure; lifetime/cache có kiểm soát. |

### Logical plan và physical plan

Logical plan mô tả ý nghĩa truy vấn/pipeline: filter, map, join, aggregate. Physical plan quyết định operator nào chạy cùng task, partitioning nào được dùng, có vectorization/codegen hay shuffle, và buffer ở đâu. Cùng một logical plan có thể có nhiều physical plan với chi phí khác nhau.

Optimizer nên giữ metadata lineage và logical operator identity sau fusion để explain plan, metrics và lỗi vẫn có thể quy về node logic ban đầu.

## 12. Cost-based optimization

Rule-based optimizer áp dụng rewrite khi pattern hợp lệ. Cost-based optimizer ước lượng nhiều plan và chọn plan có chi phí dự kiến thấp hơn. Ước lượng thường dựa trên:

- **Cardinality:** số record trước/sau filter và join.
- **Selectivity:** tỷ lệ record còn lại sau predicate.
- **Row width:** số bytes trung bình của record sau projection.
- **CPU cost:** độ phức tạp map, parse, hash, sort và aggregate.
- **Data movement:** bytes qua network, memory và disk.
- **Parallelism:** số task, worker, core và mức skew.
- **State size:** keyed/window state, cache và intermediate buffer.


Ví dụ predicate selectivity 1% có thể giảm 100 triệu record xuống 1 triệu record. Nếu predicate có thể chạy ở source trước shuffle, lượng dữ liệu cần serialize/fetch có thể giảm gần hai bậc độ lớn. Nhưng nếu predicate rất tốn CPU và source có index/pruning khác, optimizer cần so sánh chi phí thực tế.

### Statistics có thể sai

Statistics cũ hoặc sample không đại diện có thể làm optimizer chọn plan xấu. Ví dụ dự đoán bảng join nhỏ để broadcast nhưng thực tế bảng lớn hơn memory; hoặc dự đoán filter giữ 5% nhưng thực tế giữ 90%, khiến shuffle lớn hơn nhiều. Runtime có thể dùng adaptive query execution để quan sát bytes/cardinality thực tế rồi điều chỉnh partition hoặc join strategy.

### Fusion và adaptive execution

Nếu fusion diễn ra quá sớm và khóa cứng physical boundary, runtime có thể khó thay đổi parallelism hoặc tách stage sau khi thấy kích thước thực tế. Một thiết kế tốt giữ logical plan và metadata đủ để adaptive optimizer quyết định lại tại boundary hợp lệ, thay vì fusion làm mất toàn bộ thông tin cost.

## 13. Benchmark và xác minh hiệu quả

Không thể đánh giá fusion chỉ bằng số node giảm trong graph. Cần đo cùng workload và kiểm tra output trước/sau tối ưu.

### Thiết kế benchmark

1. Dùng cùng input, cùng schema, cùng parallelism và cùng cấu hình runtime.
2. Warm up JVM/JIT hoặc runtime đủ lâu trước khi lấy số đo.
3. Chạy nhiều lần, ghi median và percentile thay vì chỉ một lần.
4. Tách thời gian source, operator compute, memory allocation/GC, network, disk và sink.
5. Dùng input có kích thước và phân phối thực tế, gồm cả hot key, null, record lớn và trường hợp ít selectivity.
6. Kiểm tra plan để xác nhận fusion/pushdown thực sự được áp dụng.
7. So sánh throughput, p50/p95 latency, peak memory, allocation rate và error behavior.


### Metrics hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| `operator_input_records{operator}` | Số record đi vào operator logic. |
| `operator_output_records{operator}` | Số record được operator phát ra. |
| `operator_cpu_seconds{operator}` | CPU time của operator/fused group. |
| `operator_allocated_bytes{operator}` | Bytes allocation do operator tạo ra nếu runtime đo được. |
| `pipeline_stage_duration_seconds{stage}` | Thời gian stage thực thi. |
| `intermediate_bytes{edge}` | Bytes materialize giữa các operator. |
| `shuffle_bytes{stage}` | Bytes trao đổi qua shuffle boundary. |
| `queue_wait_seconds{edge}` | Thời gian record chờ trong queue. |
| `gc_pause_seconds{worker}` | Thời gian pause GC. |
| `pipeline_backpressure_seconds{operator}` | Thời gian operator bị giới hạn bởi downstream/demand. |

Khi fusion, vẫn giữ label theo logical operator hoặc fused group có cardinality hữu hạn. Không dùng record ID, customer ID hay key dữ liệu làm label metrics.

### Kiểm tra tính tương đương

So sánh output theo nhiều chiều:

- Số record, key và aggregate value.
- Thứ tự nếu pipeline cam kết ordering.
- Null, overflow, cast và exception behavior.
- Số side effect và idempotency key.
- Cancellation, timeout và retry.
- Watermark, timer và checkpoint behavior nếu operator có state/time semantics.

Một tối ưu có thể nhanh hơn nhưng sai nếu làm thay đổi một trong các thuộc tính mà consumer phụ thuộc.

## 14. Các lỗi tối ưu thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Fusion xuyên qua shuffle | Key không được colocate hoặc exchange semantics bị mất | Giữ partition boundary; tối ưu payload trước shuffle. |
| Fusion qua side effect | Thay đổi thứ tự/số lần gọi API hoặc ghi dữ liệu | Giữ commit boundary và idempotency; chỉ fuse phần thuần. |
| Gộp operator có tốc độ rất khác nhau | Một task dài, khó scale riêng và tăng tail latency | Giữ boundary cho operator cần parallelism/resource riêng. |
| Loại bỏ queue giữa producer/consumer | Mất buffer hấp thụ burst hoặc điểm truyền backpressure | Giữ bounded queue/demand khi cần flow control. |
| Pushdown predicate không an toàn | Kết quả đổi do null, timezone, collation hoặc exception | Chỉ rewrite khi semantics source và runtime tương đương. |
| Projection bỏ field quá sớm | Join/filter/key hoặc side output thiếu field | Tính dependency field trên toàn plan trước khi prune. |
| Horizontal fusion tạo nhánh chậm | Nhánh nhanh bị giữ lại bởi nhánh chậm | Tách nhánh hoặc dùng buffering/demand độc lập. |
| Fusion quá lớn/codegen quá lớn | Compile time, instruction cache và debug khó hơn | Giới hạn fusion group, giữ fallback và quan sát logical node. |
| Chỉ đo throughput | Bỏ sót p95 latency, memory và GC xấu đi | Đo cả throughput, latency, allocation, backpressure và correctness. |

## 15. Quy trình áp dụng trong một pipeline

Khi tối ưu một dataflow graph thực tế, có thể đi theo trình tự:

1. **Đọc physical plan hiện tại:** tìm stage nhỏ, queue, materialization, serialization và ranh giới shuffle.
2. **Đo baseline:** throughput, p95 latency, bytes đọc/ghi, allocation, GC và network.
3. **Xác định bottleneck:** CPU dispatch, memory traffic, I/O, shuffle, skew hay sink.
4. **Giảm dữ liệu sớm:** push predicate/projection và combine cục bộ nếu semantics cho phép.
5. **Fuse nhóm tương thích:** ưu tiên stateless per-record operators cùng partition.
6. **Giữ boundary cần thiết:** shuffle, state/checkpoint, async, sort và sink commit.
7. **So sánh output và failure semantics:** kiểm tra ordering, exception, retry, cancellation và state.
8. **Benchmark lại:** dùng cùng workload, warm-up và nhiều lần chạy.
9. **Theo dõi production:** canary, metrics, rollback plan và regression threshold.


## 16. Bài tập tự kiểm tra

**Câu 1.** Vì sao `filter → map → sink` thường là ứng viên tốt cho operator fusion?

**Đáp án:** Các phép tính có thể xử lý từng record độc lập và thường cùng partition. Fusion cho phép kiểm tra predicate rồi map ngay trong một loop, không cần materialize tập record trung gian.

**Câu 2.** Một pipeline đọc 80 cột nhưng chỉ output 3 cột. Kỹ thuật nào giúp giảm dữ liệu ngay từ source?

**Đáp án:** Projection pushdown/pruning: chỉ đọc 3 cột cần thiết và vẫn giữ các field phục vụ predicate/join/key tới khi không còn cần.

**Câu 3.** Vì sao không nên fusion xuyên qua shuffle boundary một cách tùy tiện?

**Đáp án:** Shuffle phải phân phối record theo partitioner để cùng key tới đúng worker. Xóa boundary có thể phá vỡ colocate/join/group semantics; nên giảm payload trước shuffle thay vì bỏ exchange.

**Câu 4.** Một pipeline có hai nhánh cùng gọi hàm parse JSON rất đắt. Fusion riêng từng nhánh có thể làm gì?

**Đáp án:** Có thể khiến parse chạy hai lần. Nếu parse deterministic/pure và kết quả có thể reuse, common subexpression elimination hoặc materialize/cache một lần có thể rẻ hơn.

**Câu 5.** Khi nào giữ operator boundary dù fusion có thể giảm allocation?

**Đáp án:** Khi cần parallelism/resource riêng, async concurrency, bounded queue/backpressure, state/checkpoint, error isolation, shuffle hoặc sink commit semantics.

**Câu 6.** Vì sao map-side filter có thể làm giảm shuffle bytes nhiều hơn fusion chỉ giảm function dispatch?

**Đáp án:** Predicate pushdown loại record trước exchange, giảm số bytes phải serialize, ghi, fetch và merge qua network. Giảm data volume thường tác động trực tiếp tới bottleneck I/O.

**Câu 7.** Sau fusion, throughput tăng 15% nhưng p95 latency tăng gấp đôi và cancellation phản hồi chậm. Có nên kết luận tối ưu thành công không?

**Đáp án:** Chưa. Cần xem SLA latency/cancellation, fairness và batch/yield point. Có thể fused task quá dài; điều chỉnh batch hoặc giữ boundary để đáp ứng cả throughput và tail latency.

**Câu 8.** Vì sao cần so sánh exception/overflow semantics giữa pipeline trước và sau fusion?

**Đáp án:** Rewrite có thể thay đổi thứ tự thực thi hoặc thời điểm phép tính lỗi được gọi. Ví dụ `filter` trước `map` không chạy map cho record bị loại; nếu optimizer đổi thứ tự, record đó có thể gây exception ngoài dự kiến.

**Câu 9.** Cost model dự đoán fusion giảm 1.2 GB memory traffic nhưng benchmark không nhanh hơn. Những nguyên nhân nào có thể giải thích?

**Đáp án:** Pipeline có thể bị giới hạn bởi network, disk, sink hoặc CPU compute; dữ liệu trung gian có thể đã nằm trong cache; runtime có thể đã tự fusion; hoặc overhead khác tăng lên. Cần profile từng thành phần.

## Ghi nhớ

- **Operator fusion** hợp nhất các node tương thích thành execution unit; **loop fusion** gộp nhiều lượt duyệt thành một vòng.
- **Vertical fusion** gộp operator nối tiếp; **horizontal fusion** dùng chung scan/tính toán cho nhiều nhánh hoặc aggregate.
- **Predicate/projection pushdown** giảm record và field ngay gần source, thường giảm network/disk cost đáng kể.
- **Loại bỏ materialization** giảm intermediate allocation và memory traffic; nhưng cache/materialize có thể tốt hơn khi nhiều nhánh reuse kết quả đắt tiền.
- **Shuffle, async, state/checkpoint, sort và sink commit** là những boundary cần bảo toàn semantics; tối ưu payload quanh boundary thay vì xóa tùy tiện.
- **Fusion có thể ảnh hưởng parallelism, backpressure, fairness, cancellation và metrics**; fused group quá lớn có thể làm tail latency xấu đi.
- **Cost model và benchmark** cần xem cardinality, row width, bytes di chuyển, allocation, GC, network, disk và sink; không chỉ đếm số node.
- **Correctness luôn đi cùng performance:** ordering, null, exception, overflow, side effect và retry phải tương đương theo hợp đồng pipeline.

Trước khi hợp nhất một graph, hãy xác định **chi phí nào đang chi phối, dữ liệu nào có thể loại bỏ sớm, node nào thực sự tương thích và ranh giới nào đang bảo vệ semantics**. Sau đó đo plan trước/sau trên workload đại diện để chứng minh vừa giảm data movement vừa giữ đúng hành vi của pipeline.
