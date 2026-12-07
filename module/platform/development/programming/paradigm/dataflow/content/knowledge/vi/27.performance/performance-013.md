# Kiểm chứng tối ưu vẫn giữ đúng ngữ nghĩa

## Mục tiêu bài học

Tối ưu một dataflow graph có thể giảm CPU, memory, serialization, network transfer hoặc queue wait. Nhưng một pipeline nhanh hơn chưa chắc còn đúng. Đẩy filter lên trước transform có thể bỏ qua lỗi hoặc side effect; chạy aggregation song song có thể đổi kết quả số thực; batching có thể đổi thứ tự và failure boundary; thay đổi partition có thể làm sai state theo key; cache có thể trả dữ liệu cũ.

Vì vậy, mọi tối ưu cần được kiểm chứng bằng một contract ngữ nghĩa rõ ràng. Ta cần biết pipeline bảo đảm điều gì về record đầu ra, thứ tự, thời gian, state, lỗi, retry và side effect. Sau đó so sánh implementation gốc với implementation tối ưu trên cùng input và cùng điều kiện.

Sau bài học, người học có thể:

- Xác định observable semantics của một pipeline trước khi tối ưu.
- Phân biệt tối ưu chỉ đổi cách thực thi với tối ưu làm đổi kết quả.
- Đánh giá điều kiện an toàn của filter pushdown, projection, fusion và common subexpression elimination.
- Kiểm chứng aggregation, parallelism, partitioning và ordering.
- Đánh giá tác động của batching, buffering, window và checkpoint.
- Bảo đảm cache/reuse không làm sai freshness hoặc side effect.
- Thiết kế differential, property-based, metamorphic và stateful tests.
- Kiểm thử retry, duplicate, cancellation và failure boundary.
- Chỉ benchmark sau khi correctness gate đã đạt.
- Dùng rollout, canary và invariant metrics để phát hiện regression.

## 1. Xác định ngữ nghĩa cần giữ

Một graph logic mô tả các phép biến đổi và dependency. Khi tối ưu physical execution plan, runtime có thể fusion operator, thay đổi parallelism, gom batch, đổi partition hoặc thực hiện lại phép tính. Điều quan trọng là kết quả vẫn đáp ứng contract mà downstream và người dùng dựa vào.

~~~mermaid
flowchart LR
    S["Input events"] --> G["Logical graph"]
    G --> O["Original physical plan"]
    G --> P["Optimized physical plan"]
    O --> R1["Observable result"]
    P --> R2["Observable result"]
    R1 --> C["Semantic comparison"]
    R2 --> C
    C --> D["Correctness gate"]
~~~

### Observable semantics

Trước khi tối ưu, ghi lại những gì có thể quan sát được:

| Khía cạnh | Câu hỏi cần trả lời |
|---|---|
| Output values | Record nào được phát ra và giá trị từng field là gì? |
| Multiplicity | Mỗi event xuất hiện đúng một lần, có thể nhiều lần hay có thể bị bỏ? |
| Ordering | Global order, per-key order hay không bảo đảm thứ tự? |
| Time | Dùng event time hay processing time? Window/trigger phát kết quả lúc nào? |
| State | State key, transition và cleanup có ý nghĩa gì? |
| Errors | Input lỗi bị reject, retry, route DLQ hay làm dừng graph? |
| Side effects | Database/API/message được tạo hoặc cập nhật bao nhiêu lần? |
| Delivery | At-most-once, at-least-once hay transaction/exactly-once effect? |
| Cancellation | Hủy operation có dừng downstream và giải phóng resource không? |
| Freshness | Kết quả có giới hạn độ cũ hoặc version nào? |

Không phải pipeline nào cũng cần giữ mọi chi tiết thực thi. Ví dụ, nếu contract chỉ bảo đảm thứ tự theo customer key, việc thay đổi thứ tự giữa hai customer khác nhau có thể hợp lệ. Nhưng nếu downstream phụ thuộc global ordering, reorder là một thay đổi ngữ nghĩa.

### Kết quả tương đương theo contract

Hai implementation có thể được xem là tương đương khi mọi input hợp lệ và mọi tình huống nằm trong phạm vi contract đều tạo ra các observable outcome được phép như nhau.

Một cách so sánh thực tế:

- So sánh sequence nếu contract yêu cầu thứ tự.
- So sánh multiset nếu chỉ yêu cầu cùng giá trị và multiplicity.
- So sánh state snapshot nếu operator state là observable.
- So sánh side-effect ledger nếu có external effect.
- So sánh error category và routing nếu lỗi là một phần contract.
- So sánh event-time output, watermark và late-data behavior nếu pipeline xử lý stream theo thời gian.

Đừng dùng một phép so sánh duy nhất cho mọi graph.

## 2. Phân loại phép tối ưu

| Phép tối ưu | Mục tiêu | Rủi ro ngữ nghĩa chính |
|---|---|---|
| Filter pushdown | Loại record sớm | Predicate không tương đương, bỏ qua lỗi/side effect |
| Projection pushdown | Chỉ đọc field cần thiết | Bỏ field dùng cho filter, key, audit hoặc downstream |
| Operator fusion | Giảm scheduling/queue overhead | Đổi exception boundary, resource lifecycle hoặc concurrency |
| Common subexpression elimination | Tái sử dụng phép tính giống nhau | Tính toán có side effect, phụ thuộc thời gian hoặc mutable state |
| Partial aggregation | Giảm dữ liệu shuffle | Hàm aggregate không associative/commutative |
| Parallel execution | Tăng throughput | Đổi ordering, race và state ownership |
| Repartition | Cân bằng tải hoặc locality | Đổi per-key ordering/partition mapping |
| Batching | Giảm overhead I/O | Đổi latency, atomicity, partial failure và retry scope |
| Cache/materialization | Tránh tính lại | Stale result, cache key thiếu field, invalidation sai |
| Checkpoint/recovery optimization | Giảm thời gian snapshot | Bỏ sót in-flight data hoặc thay đổi replay boundary |

Mỗi phép tối ưu cần có giả định, invariant, test và metric riêng. Không nên gom tất cả vào một benchmark end-to-end rồi chỉ nhìn throughput.

## 3. Điều kiện an toàn: pure, deterministic và total

Một phép biến đổi dễ chứng minh tương đương khi nó:

- **Pure:** không thay đổi state bên ngoài và không tạo side effect.
- **Deterministic:** cùng input và cùng context cho cùng output.
- **Total trong miền input hợp lệ:** không phát sinh lỗi mới hoặc bỏ qua lỗi mà contract yêu cầu quan sát.
- **Không phụ thuộc thứ tự ngoài contract:** không đọc clock, random, mutable global state hoặc thứ tự iteration không được bảo đảm.

### Pure transformation

~~~java
static int normalizeAmount(int amount) {
    return Math.max(amount, 0);
}
~~~

Hàm trên chỉ phụ thuộc input và không thay đổi trạng thái bên ngoài. Runtime có thể tính lại hoặc tái sử dụng kết quả mà không làm đổi side effect.

### Impure transformation

~~~java
static Order enrich(Order order) {
    auditLog.write(order.id());
    return order.withCheckedAt(Instant.now());
}
~~~

Hàm này ghi audit và đọc clock. Gọi một lần, gọi hai lần hoặc bỏ qua lời gọi có thể tạo outcome khác nhau. Không được tự do cache, fuse, reorder hoặc loại bỏ lời gọi nếu chưa xác định semantics của audit/time.

### Determinism cần xét context

Một phép tính có thể deterministic nếu tính cả context như schema version, exchange rate snapshot, configuration version, event timestamp, reference data snapshot và random seed được cố định.

Nếu context thay đổi giữa hai lần chạy, output khác không nhất thiết là regression. Hãy cố định hoặc ghi lại context trong test fixture.

## 4. Kiểm chứng filter pushdown

Filter pushdown đưa điều kiện lọc về gần source để tránh parse, deserialize hoặc transform những record không cần thiết.

### Điều kiện bảo toàn output

Giả sử graph gốc:

~~~text
input -> normalize -> filter(eligible) -> sink
~~~

Graph tối ưu:

~~~text
input -> filter(mayBeEligible) -> normalize -> filter(eligible) -> sink
~~~

Để an toàn:

1. mayBeEligible phải là superset: không được loại record mà graph gốc sẽ phát ra.
2. Predicate và normalize phải pure/deterministic.
3. Normalize phải không tạo side effect cần giữ cho record bị loại.
4. Error behavior phải tương đương theo contract.
5. Nếu normalize có thể throw, cần quyết định việc bỏ qua record trước normalize có được phép không.

### Ví dụ không tương đương

~~~java
List<Integer> values = List.of(-5, 0, 5);

List<Integer> original = values.stream()
    .map(Math::abs)
    .filter(value -> value > 0)
    .toList();

List<Integer> changed = values.stream()
    .filter(value -> value > 0)
    .map(Math::abs)
    .toList();
~~~

Với input -5, implementation đầu phát 5, implementation sau loại record. Chuyển filter qua map đã đổi semantics.

### Predicate pushdown có điều kiện

Một source có topic orders chứa tất cả order event, nhưng cũng có thể chứa record không hợp lệ hoặc không phải order. Có thể dùng topic làm prefilter bảo thủ, rồi giữ filter nghiệp vụ gốc sau normalize. Contract cần bảo đảm không có order hợp lệ nằm ở topic khác.

### Test invariant

- Mọi output của graph gốc đều có mặt trong tập input được prefilter.
- Output sequence/multiset của hai graph giống nhau theo contract.
- Invalid input và exception được xử lý theo cùng policy.
- Record bị loại không tạo side effect mà contract yêu cầu.
- Số record phải normalize giảm như kỳ vọng.

## 5. Projection pushdown và schema pruning

Projection pushdown chỉ đọc hoặc truyền những field cần thiết, giảm payload và serialization.

Trước khi bỏ field, kiểm tra field đó có được dùng cho filter hoặc validation, partition key/grouping key, deduplication/idempotency key, event time/watermark/window assignment, audit/lineage/schema evolution, error handling/DLQ metadata hoặc downstream consumer/replay.

### Field có vẻ dư nhưng thực ra quan trọng

Một pipeline có thể không dùng customerId để tính tổng tiền, nhưng vẫn cần field này để partition theo customer hoặc bảo đảm per-customer ordering. Bỏ field trước bước partition có thể làm state sai hoặc tạo hot partition.

### Schema evolution

Projection cần tương thích với schema version cũ/mới. Kiểm thử field optional vắng mặt, default value, unknown field, null và empty, version thay đổi type/meaning, consumer cũ đọc event mới.

Đừng chỉ so sánh payload đã parse trong một schema version duy nhất.

## 6. Operator fusion và common subexpression elimination

### Operator fusion

Fusion gộp nhiều operator vào một execution task để giảm queue handoff, scheduling và serialization overhead.

~~~mermaid
flowchart LR
    subgraph Before["Trước fusion"]
      A1["Map"] --> Q1[("Queue")] --> B1["Filter"] --> Q2[("Queue")] --> C1["Enrich"]
    end
    subgraph After["Sau fusion"]
      A2["Map + Filter + Enrich"]
    end
~~~

Nếu các operator là pure và dữ liệu được truyền không thay đổi, fusion thường giữ output. Nhưng cần kiểm tra exception boundary, operator nào trước đây được retry độc lập, metrics/log per-stage có bị mất hoặc gộp, resource có còn được close đúng lifecycle, blocking operation có chiếm worker của stage khác và backpressure có còn được áp dụng tại boundary cần thiết.

Fusion có thể cải thiện throughput nhưng làm giảm isolation. Không fusion một blocking call vào event loop chỉ để giảm queue overhead.

### Common subexpression elimination

Nếu hai nhánh cùng tính normalize(customer), runtime có thể chia sẻ kết quả:

~~~mermaid
flowchart TD
    I["Customer input"] --> N["Normalize once"]
    N --> A["Risk branch"]
    N --> B["Offer branch"]
~~~

Chỉ an toàn khi phép tính pure, cùng input và cùng context/version. Nếu normalize đọc database đang thay đổi, phụ thuộc clock hoặc trả object mutable, hai lần tính riêng có thể khác nhau.

### Mutable result

Nếu hai nhánh chia sẻ cùng một mutable object, một nhánh có thể thay đổi dữ liệu mà nhánh kia đọc. Dùng immutable value, defensive copy hoặc ownership rõ ràng; kiểm thử mutation và concurrency.

## 7. Kiểm chứng partial aggregation

Partial aggregation tính kết quả cục bộ trước khi shuffle, rồi merge kết quả giữa partition.

~~~mermaid
flowchart TD
    S["Input records"] --> P1["Partition 1: local aggregate"]
    S --> P2["Partition 2: local aggregate"]
    S --> P3["Partition 3: local aggregate"]
    P1 --> M["Merge partial results"]
    P2 --> M
    P3 --> M
    M --> R["Final result"]
~~~

### Điều kiện toán học

Phép gộp thường cần associative:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Nếu đổi thứ tự merge, cần commutative:

\[
a \oplus b = b \oplus a
\]

Ngoài ra cần identity element nếu runtime tạo partition rỗng hoặc accumulator ban đầu:

\[
a \oplus e = e \oplus a = a
\]

### Ví dụ phù hợp

- Sum trên số nguyên không overflow hoặc dùng kiểu số nguyên chính xác không giới hạn.
- Min/max với miền giá trị và identity được định nghĩa đúng.
- Count nếu không overflow.
- Combine sum và count để tính average.

### Ví dụ dễ sai

- Average của các average partition nếu partition có số record khác nhau.
- String concatenation khi thứ tự có ý nghĩa.
- Append vào list nếu kết quả cần giữ input order.
- Aggregate có rounding ở mỗi bước.
- Hàm cập nhật external counter hoặc gửi message.

Average đúng theo partition cần merge tổng và số lượng:

\[
average = \frac{\sum partitionSum}{\sum partitionCount}
\]

Không lấy trung bình cộng của các partition average trừ khi mỗi partition có cùng số phần tử.

### Floating-point

Số thực dấu phẩy động không associative do rounding:

\[
(10^{16} + (-10^{16})) + 1 \neq
10^{16} + ((-10^{16}) + 1)
\]

Parallel aggregation có thể cho kết quả khác vài ULP hoặc hơn tùy dữ liệu. Contract phải chọn bitwise deterministic result, sai số tuyệt đối/tương đối cho phép, cách cộng ổn định hơn như pairwise/Kahan hoặc thứ tự merge cố định nếu cần reproducibility.

### Overflow và rounding

long có thể overflow; thay đổi grouping có thể làm intermediate overflow khác nhau. BigInteger cho phép cộng số nguyên chính xác, nhưng tốn CPU/memory hơn. BigDecimal với rounding ở mỗi phép tính cũng có thể phụ thuộc thứ tự. Test phải dùng miền giá trị thực tế và boundary values.

## 8. Parallelism và ordering

Parallelism cho phép nhiều partition xử lý đồng thời. Kết quả có thể hoàn tất theo thứ tự khác input.

### Khi output order không được bảo đảm

Nếu contract chỉ yêu cầu cùng multiset, so sánh output như tập có multiplicity. Không sort output trong production chỉ để làm test pass; việc sort có thể thêm latency và memory.

### Khi cần giữ thứ tự

- Gắn sequence number ở source.
- Partition theo key nếu chỉ cần per-key ordering.
- Dùng ordered merge hoặc reorder buffer.
- Xác định timeout/gap policy khi một sequence bị thiếu.
- Đo head-of-line blocking và memory của reorder buffer.

### Parallel side effects

Hai nhánh song song có thể cập nhật cùng resource. Nếu thứ tự cập nhật quan trọng, cần serialization theo key, transaction hoặc compare-and-set. Chỉ tăng parallelism không bảo đảm state transition hợp lệ.

### Test concurrency

- Chạy cùng input với nhiều parallelism level.
- Lặp test nhiều lần với scheduler khác nhau.
- Tạo delay ngẫu nhiên có seed cố định.
- Kiểm tra output, state và side effect ledger.
- Kiểm tra race trên key nóng và cancellation.

## 9. Partitioning và key semantics

Repartition có thể thay đổi task mapping nhưng phải giữ grouping contract.

Trước khi đổi partitioner, xác minh key extraction, null key handling, hash stability qua process/version, key serialization/canonicalization, per-key ordering, state restore theo partition và hot-key splitting.

### Hash partitioning

Nếu hash function thay đổi, cùng key có thể chuyển sang partition khác. Với stateful stream, cần migration/repartition state chứ không chỉ đổi routing config.

### Salting hot key

Salting có thể chia một key nóng thành nhiều subkey để partial aggregate. Sau đó phải merge lại theo key gốc. Test cần chứng minh mọi record được gán đúng một salt, không mất/nhân đôi record, merge loại salt khôi phục đúng grouping key, window/timestamp và late-data semantics vẫn giữ, side effect chỉ xảy ra sau final aggregation nếu contract yêu cầu.

### State ownership

State keyed theo customer/device/order cần giữ cùng logical owner hoặc được chuyển giao đúng khi rescale. Kiểm thử snapshot/restore trước và sau thay đổi parallelism.

## 10. Batching và buffer có thể đổi nghĩa

Batching giảm số lần gọi I/O hoặc serialization, nhưng làm thay đổi boundary của operation.

| Vấn đề | Câu hỏi kiểm chứng |
|---|---|
| Ordering | Record trong batch và giữa batch có giữ thứ tự không? |
| Latency | Thời gian chờ gom batch có nằm trong SLA không? |
| Atomicity | Batch commit toàn bộ hay có partial success? |
| Retry | Retry cả batch có lặp record đã thành công không? |
| Failure | Một record lỗi làm hỏng cả batch hay được tách riêng? |
| Backpressure | Buffer có giới hạn records và bytes không? |
| Cancellation | Hủy batch có làm mất record chưa commit không? |

### Partial batch failure

Nếu sink ghi 100 record nhưng chỉ 97 record thành công, retry toàn batch có thể ghi lặp 97 record đã thành công. Cần per-record idempotency, response mapping rõ ràng hoặc transaction batch atomic.

### Buffering

Buffer lớn có thể tăng throughput nhưng kéo dài queue residence time và tăng memory. Nếu overflow policy là drop, đây là thay đổi correctness trừ khi loss được cho phép trong contract.

### Test batch equivalence

Chạy cùng input với batch size 1, 10, 100 và so sánh output values/multiplicity, output order theo contract, durable side-effect count, error/DLQ routing, source ACK/offset, latency và memory budget.

## 11. State, window và event-time semantics

Tối ưu stateful stream cần giữ đúng thời gian và lifecycle state.

### Window

Thay đổi window size, slide, allowed lateness hoặc trigger không phải tối ưu thuần túy nếu output window khác.

Kiểm chứng event-time timestamp, watermark progression, late event policy, early/on-time/late trigger, window merge cho session window, state cleanup và TTL, retract/update output nếu runtime hỗ trợ.

### Reordering trước window

Đưa operator reorder hoặc parallel stage trước window có thể làm thay đổi processing-time behavior. Event-time window có thể chịu được out-of-order trong giới hạn watermark/allowed lateness, nhưng phải test boundary event đến ngay trước/sau watermark.

### State TTL

TTL ngắn hơn có thể xóa deduplication key hoặc join state trước khi replay/late event đến. TTL dài hơn có thể giữ state và thay đổi kết quả của event cũ. Xác định TTL là correctness rule hay chỉ cleanup policy.

### Checkpoint và recovery

Tối ưu checkpoint interval, asynchronous snapshot hoặc state backend cần bảo toàn consistent cut giữa source position, operator state và sink commit.

Test:

1. Chạy input có sequence xác định.
2. Tạo checkpoint.
3. Cho thêm record và side effect.
4. Dừng worker tại các failure boundary.
5. Restore checkpoint.
6. So sánh output/state/sink với reference execution.
7. Kiểm tra replay không làm mất hoặc nhân đôi side effect ngoài delivery contract.

## 12. Cache, reuse và materialization

Cache tránh tính lại nhưng thay đổi freshness và lifecycle.

### Cache key

Cache key phải chứa mọi yếu tố làm thay đổi output: input identity/content version, tenant/security scope, schema/model/configuration version, reference data version, locale/time zone nếu có ảnh hưởng và operation parameters.

Thiếu tenant hoặc version có thể trả kết quả của context khác.

### Invalidation và TTL

Kiểm chứng:

- Khi source data thay đổi, cache được invalidate thế nào?
- TTL bắt đầu lúc nào?
- Stale-while-revalidate có được contract cho phép?
- Cache miss đồng thời có single-flight không?
- Error result có bị cache không?
- Cache eviction có ảnh hưởng correctness không?

### Pure computation vs side effect

Chỉ reuse kết quả của phép tính pure hoặc có idempotency contract rõ. Không cache kết quả của thao tác charge payment, gửi email hoặc ghi audit như thể chúng là phép tính thuần.

### Differential cache test

So sánh cache disabled, cold cache, warm cache, expired cache và invalidated cache. Output phải đúng theo freshness contract trong mọi trạng thái.

## 13. Side effects, retries và delivery semantics

Tối ưu có thể đổi số lần một operation được thực hiện: fusion có thể đổi retry boundary; batching có thể retry cả nhóm; parallel execution có thể chạy hai operation đồng thời; cache/reuse có thể bỏ qua lời gọi; checkpoint/replay có thể giao lại record.

### Side-effect ledger

Trong test, dùng fake sink ghi event ID, operation name, idempotency key, attempt, commit result và timestamp/sequence. So sánh ledger giữa implementation gốc và implementation tối ưu.

### Exactly-once effect

Exactly-once effect cần phối hợp source offset, operator state, transaction hoặc idempotent sink. Chỉ thêm checkpoint không tự bảo đảm external API chỉ thực hiện một lần.

### Retry semantics

Test lỗi trước commit, sau commit nhưng mất response, và trước source ACK. Retry cùng idempotency key phải giữ outcome theo contract. Không dùng số lần gọi HTTP làm đại diện cho số side effect đã commit.

## 14. Error semantics và cancellation

Tối ưu cần giữ policy với invalid record, parse/validation error, transient dependency failure, permanent failure, timeout với outcome không xác định, cancellation từ caller và executor rejection.

### Exception boundary

Fusion hoặc filter pushdown có thể làm một exception không còn xảy ra vì record bị bỏ qua sớm. Nếu contract yêu cầu mọi input phải được validate/audit, tối ưu đó không tương đương.

### Cancellation

Khi fan-out, một nhánh fail có thể làm cancel các nhánh còn lại. Kiểm chứng nhánh đã commit side effect có được bù trừ/reconcile, future bị cancel có giải phóng permit/resource, record chưa xử lý có được replay, parent operation kết thúc với status nào và partial result có được phát ra hay không.

## 15. Determinism và numerical semantics

Một graph có thể trả kết quả logic tương đương nhưng khác bit do thứ tự cộng số thực, timestamp lấy từ wall clock, random number generator, iteration order của hash map, concurrent update, locale/time zone, rounding và overflow.

### Chọn oracle phù hợp

| Kiểu dữ liệu/kết quả | Oracle nên dùng |
|---|---|
| Integer không overflow | Exact equality |
| BigInteger | Exact equality |
| Decimal tiền tệ | Exact decimal với scale/rounding contract |
| Floating point | Absolute/relative tolerance hoặc deterministic reduction |
| Unordered output | Multiset equality |
| Ordered stream | Sequence equality |
| Event-time aggregate | Compare window, timestamp, trigger và late output |
| External effect | Compare committed effect ledger |

Không dùng tolerance quá rộng để che bug. Tolerance phải xuất phát từ yêu cầu nghiệp vụ và numerical error analysis.

## 16. Bộ chiến lược kiểm thử tương đương

### Differential testing

Chạy cùng fixture qua implementation gốc và tối ưu:

~~~mermaid
flowchart TD
    I["Same input + same context"] --> A["Reference implementation"]
    I --> B["Optimized implementation"]
    A --> X["Canonicalize by contract"]
    B --> Y["Canonicalize by contract"]
    X --> C["Compare output/state/effects"]
    Y --> C
~~~

Reference cần đơn giản, dễ hiểu và ít tối ưu. Không nên dùng cùng code path cho cả hai implementation vì cùng một bug có thể xuất hiện ở cả hai.

### Property-based testing

Sinh nhiều input ngẫu nhiên nhưng hợp lệ, gồm empty input, duplicate event, null/optional field theo schema, boundary amount/time, key skew, record lớn/nhỏ, event đến muộn, partition rỗng và batch cuối không đầy.

Kiểm tra invariant cho mọi generated case. Dùng seed để tái hiện failure.

### Metamorphic testing

Khi không dễ biết output đúng tuyệt đối, biến đổi input theo quan hệ đã biết:

- Chia input thành partition rồi merge phải giữ tổng nếu aggregate associative.
- Thêm record bị filter chắc chắn loại không làm đổi output.
- Chạy cùng graph với batch size khác không đổi output theo contract.
- Thay đổi parallelism không đổi multiset output nếu ordering không cam kết.
- Replaying cùng event không tăng side effect nếu sink idempotent.

### Stateful/model-based testing

Với stateful operator, mô hình reference nhỏ có thể xử lý tuần tự. So sánh state transition và output sau từng event, không chỉ kết quả cuối cùng.

### Fault injection

Chèn failure trước khi record vào queue, sau khi operator update state, trước/sau checkpoint, sau remote commit nhưng trước response, sau sink commit nhưng trước source ACK, trong rebalance/rescale và trong cancellation/shutdown.

## 17. Java 17: differential test cho filter pushdown

Ví dụ dưới đây có contract: mọi order hợp lệ đều nằm trên topic orders; topic này có thể chứa record không hợp lệ. Prefilter theo topic là một superset, còn filter nghiệp vụ cuối vẫn được giữ. Parser là pure và trả Optional.empty() cho payload sai định dạng.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

record Event(String topic, String payload) {
    Event {
        java.util.Objects.requireNonNull(topic);
        java.util.Objects.requireNonNull(payload);
    }
}
record Order(String id, long amount) {}

final class OrderPipeline {
    static Optional<Order> normalize(Event event) {
        String[] fields = event.payload().split("\\|", -1);
        if (fields.length != 2 || fields[0].isBlank()) {
            return Optional.empty();
        }
        try {
            return Optional.of(new Order(
                fields[0],
                Long.parseLong(fields[1])
            ));
        } catch (NumberFormatException invalidAmount) {
            return Optional.empty();
        }
    }

    static boolean eligible(Order order) {
        return order.amount() > 0;
    }

    static boolean mayBeOrder(Event event) {
        // Contract: mọi order hợp lệ đều được publish vào topic orders.
        return event.topic().equals("orders");
    }

    static List<Order> reference(List<Event> events) {
        return events.stream()
            .map(OrderPipeline::normalize)
            .flatMap(Optional::stream)
            .filter(OrderPipeline::eligible)
            .toList();
    }

    static List<Order> optimized(List<Event> events) {
        return events.stream()
            .filter(OrderPipeline::mayBeOrder)
            .map(OrderPipeline::normalize)
            .flatMap(Optional::stream)
            .filter(OrderPipeline::eligible)
            .toList();
    }
}

class FilterPushdownEquivalenceTest {
    @Test
    void optimizedPipelineMatchesReference() {
        List<Event> events = List.of(
            new Event("orders", "o-1|100"),
            new Event("orders", "o-2|-10"),
            new Event("orders", "invalid-payload"),
            new Event("telemetry", "cpu|not-a-number"),
            new Event("orders", "o-3|250")
        );

        assertTrue(events.stream()
            .filter(event -> OrderPipeline.normalize(event)
                .map(OrderPipeline::eligible)
                .orElse(false))
            .allMatch(OrderPipeline::mayBeOrder));

        assertEquals(
            OrderPipeline.reference(events),
            OrderPipeline.optimized(events)
        );
    }
}
~~~

Test này chứng minh output sequence bằng nhau trên fixture và kiểm tra prefilter invariant. Trong dự án thực tế, cần thêm generated cases để xác minh contract topic không bị vi phạm. Nếu một order hợp lệ có thể nằm ở topic khác, prefilter hiện tại không an toàn.

## 18. Kiểm chứng aggregation và parallel reduction

Với aggregate, test nên so sánh sequential fold, partial aggregate theo partition, merge theo nhiều thứ tự khác nhau, empty partition, partition chỉ có một record, boundary value, overflow và rounding.

### Average

Không merge partition average bằng cách cộng các average rồi chia số partition nếu partition size khác nhau. Hãy merge (sum, count) rồi tính sum / count.

### Floating point

Chạy nhiều partition layout và so sánh với tolerance đã định nghĩa. Nếu cần kết quả tái lập bitwise, dùng reduction order cố định hoặc thuật toán numerical phù hợp.

### Distinct và top-N

Partial distinct cần merge set hoặc sketch theo semantics đã chọn. Approximate distinct phải có error bound. Top-N local cần giữ đủ candidates để final merge không bỏ mất global top-N; test với một partition chứa nhiều giá trị lớn nhất.

## 19. Kiểm chứng ordering, time và state

### Ordering

Test sequence theo key và global order riêng. Không canonicalize bằng sort nếu sort che việc implementation đã vi phạm ordering contract.

### Event time

Tạo fixture có event đúng trước watermark, đúng tại boundary window, đến muộn trong allowed lateness, đến sau cleanup/TTL và có timestamp lệch hoặc thiếu.

So sánh output window, timestamp, trigger count và late-data route.

### State

Snapshot state sau từng transition quan trọng. Chạy cùng sequence qua reference và optimized graph rồi so sánh key tồn tại, value/counter, timer, window membership, deduplication marker và TTL/cleanup result.

### Rescale và restore

Nếu optimization đổi partition count hoặc state backend, test savepoint/checkpoint từ plan cũ và restore sang plan mới. Kiểm tra state ownership, key-group mapping và replay boundary.

## 20. Benchmark sau correctness gate

Không benchmark implementation tối ưu trước khi correctness tests đạt.

### Quy trình

1. Chạy reference và optimized trên cùng input snapshot.
2. Xác minh output/state/effects theo contract.
3. Dùng warm-up và nhiều lần đo.
4. Giữ cố định JVM, heap, CPU quota, parallelism và external dependency.
5. Đo throughput, p50/p95/p99, allocation, GC, queue depth và bytes shuffled.
6. Dùng workload đại diện và edge cases.
7. Lặp lại với concurrency/batch/partition khác nhau.
8. Lưu version, config, seed và dataset để tái lập.

### Performance không chỉ là throughput

Một tối ưu có thể tăng throughput nhưng tăng p99 latency do batch wait, tăng memory do nhiều in-flight request, tăng state/checkpoint size, tăng retry hoặc DLQ, tăng chi phí CPU ở sink hoặc giảm freshness.

Đặt acceptance criteria nhiều chiều và giữ safety margin.

### Shadow/canary rollout

Khi chạy production:

- Shadow graph nhận cùng input nhưng không tạo side effect.
- So sánh output hoặc aggregate invariant.
- Canary một tỷ lệ traffic có kiểm soát.
- Theo dõi error, latency, duplicate, state và resource.
- Có rollback khi invariant hoặc SLO bị vi phạm.

Không chạy hai graph song song nếu cả hai đều thực hiện payment, notification hoặc side effect không idempotent.

## 21. Những dấu hiệu tối ưu đã làm đổi ngữ nghĩa

| Triệu chứng | Nguyên nhân có thể |
|---|---|
| Record biến mất sau filter pushdown | Prefilter không phải superset |
| Tổng khác sau parallel aggregation | Non-associative operation, overflow hoặc rounding |
| Output order thay đổi | Parallel completion hoặc repartition |
| State theo key sai | Key serialization/hash/partition mapping thay đổi |
| Window thiếu event muộn | Watermark/allowed lateness/TTL đổi |
| Duplicate side effect | Retry/batch/checkpoint boundary thay đổi |
| Audit record giảm | Fusion/reuse bỏ qua side-effecting function |
| Cache trả dữ liệu cũ | Key thiếu version hoặc invalidation sai |
| Error count giảm bất thường | Invalid record bị filter trước validation |
| p99 tăng dù throughput tăng | Batch wait, queue hoặc in-flight tăng |
| Test pass sau khi sort output | Ordering bug bị che |
| Benchmark nhanh hơn nhưng sink count khác | Work bị drop hoặc side effect bị bỏ qua |

## 22. Bài tập vận dụng

### Bài 1 — Filter pushdown

Graph gốc map rồi filter. Hãy nêu điều kiện để đưa filter lên trước map. Tạo một counterexample với hàm map có side effect hoặc có thể throw.

### Bài 2 — Partial average

Hai partition có average lần lượt 10 trên 100 record và 30 trên 10 record. Tính global average đúng và chỉ ra vì sao average của hai average là sai.

Global average đúng là (10 × 100 + 30 × 10) / (100 + 10) = 1300 / 110 ≈ 11,82. Trung bình không trọng số của hai partition average là 20 và sai vì hai partition có số record khác nhau.

### Bài 3 — Floating-point reduction

Giải thích vì sao parallel sum có thể khác sequential sum. Đề xuất oracle và tolerance cho bài toán khoa học hoặc tài chính.

### Bài 4 — Operator fusion

Fusion ba operator làm throughput tăng nhưng error metrics giảm mạnh. Xác định liệu lỗi bị loại bỏ, exception boundary thay đổi hay instrumentation bị mất.

### Bài 5 — Repartition

Đổi hash partitioner và tăng parallelism. Thiết kế test chứng minh per-key ordering và state restore vẫn đúng.

### Bài 6 — Batch partial failure

Sink nhận batch 100 record, commit 97 và timeout. Thiết kế retry/idempotency và test side-effect ledger.

### Bài 7 — Window optimization

Giảm state bằng cách rút ngắn TTL. Tạo test cho event đến ngay trước/sau watermark và sau TTL cleanup.

### Bài 8 — Cache/reuse

Một phép normalize được chia sẻ giữa hai nhánh. Xác định cache key, context version và test để chứng minh không trả kết quả stale hoặc chia sẻ mutable object.

### Checklist trước khi chấp nhận tối ưu

- Contract đã nêu output, multiplicity, ordering, time, state, errors và side effects chưa?
- Reference implementation có đơn giản và độc lập với optimized implementation không?
- Predicate pushdown có superset proof và giữ error semantics không?
- Projection có giữ field cần cho key, time, dedupe, audit và downstream không?
- Fusion có giữ retry/error/resource boundary không?
- Aggregate có associative, commutative và identity phù hợp không?
- Parallelism/repartition có giữ ordering và state ownership không?
- Batch có giữ partial failure, idempotency và ACK semantics không?
- Window/watermark/TTL/checkpoint có giữ recovery contract không?
- Cache key/version/invalidation có bảo đảm freshness không?
- Side effect ledger có chứng minh không mất hoặc lặp operation không?
- Differential/property/metamorphic/stateful tests đã chạy trên edge cases chưa?
- Fault injection đã bao phủ commit, replay, cancel và restore chưa?
- Correctness gate đạt trước khi benchmark chưa?
- Benchmark có đo latency, memory, GC, queue, state và error cùng throughput không?
- Shadow/canary có invariant checks và rollback criteria không?

Một tối ưu dataflow chỉ có giá trị khi cải thiện chi phí thực thi mà vẫn giữ contract của pipeline. Hãy xác định observable semantics trước, nêu điều kiện an toàn cho từng phép biến đổi, so sánh với reference bằng nhiều loại test và chỉ đo hiệu năng sau khi correctness gate đạt. Cách làm này giúp phân biệt tối ưu thật với trường hợp pipeline chạy nhanh hơn vì đã bỏ qua công việc cần thực hiện.
