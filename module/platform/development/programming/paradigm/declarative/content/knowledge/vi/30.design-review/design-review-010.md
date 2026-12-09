# Tự đánh giá bằng đặc tả rõ ràng, kết quả đúng và số liệu thực thi

## Mục tiêu

Bài học này cung cấp một khung tự đánh giá thiết kế cho hệ thống khai báo. Bạn sẽ xem xét một đặc tả từ lúc mô tả yêu cầu đến khi engine thực thi và tạo ra kết quả có thể kiểm chứng.

Sau bài này, bạn có thể:

- Đánh giá đặc tả có mô tả rõ mục tiêu, dữ liệu, quy tắc và giới hạn hay không.
- Phân biệt tính đúng của semantics với việc một ví dụ chạy thành công.
- Xác định các giả định về null, duplicate, thứ tự, precision, thời gian và lỗi.
- Đối chiếu đặc tả với kết quả bằng example, invariant, property và reference model.
- Đọc execution plan và giải thích các quyết định của engine.
- Đánh giá hiệu năng bằng số liệu có baseline và workload đại diện.
- Nhận diện trade-off giữa độ rõ ràng, khả năng tối ưu, độ trễ, tài nguyên và tính nhất quán.
- Kiểm tra side effect, transaction, retry, idempotency và quyền truy cập.
- Tạo review packet và scorecard có bằng chứng để người khác kiểm tra lại.

## 1. Tự đánh giá thiết kế khai báo là gì?

Trong lập trình khai báo, người viết mô tả kết quả, quy tắc hoặc trạng thái mong muốn; engine quyết định cách thực thi. Vì vậy, review không thể chỉ dừng ở câu hỏi "đoạn code có chạy không?". Cần đánh giá cả đặc tả, semantics, cách engine thực thi và bằng chứng cho thấy kết quả đáp ứng yêu cầu.

Một thiết kế có thể có cú pháp đẹp nhưng thiếu định nghĩa về null hoặc duplicate. Query có thể trả đúng một ví dụ nhưng sai khi có dữ liệu trùng. Optimizer có thể giảm latency nhưng làm thay đổi semantics của outer join. Một reconciler có thể đạt desired state trong lần chạy đầu nhưng tạo thay đổi lặp lại ở lần tiếp theo.

Tự đánh giá tốt phải trả lời ba câu hỏi:

1. **Đặc tả có rõ ràng không?** Người khác có hiểu cùng một mục tiêu, dữ liệu đầu vào, quy tắc và giới hạn không?
2. **Kết quả có đúng không?** Có bằng chứng cho thấy engine giữ đúng semantics trên dữ liệu bình thường, dữ liệu biên và tình huống lỗi không?
3. **Thực thi có phù hợp không?** Số liệu có chứng minh hệ thống đáp ứng yêu cầu về latency, throughput, tài nguyên, độ ổn định và side effect không?

~~~text
Requirement
    |
    v
Clear declarative specification
    |
    v
Semantic contract
    |
    v
Engine plan and execution
    |
    v
Observable result
    |
    v
Evidence-based review
~~~

Không nên đánh đồng ba câu hỏi. Một query có thể đúng nhưng quá chậm. Một query có thể rất nhanh nhưng trả sai kết quả. Một đặc tả có thể rõ ràng nhưng thiếu kiểm soát side effect.

## 2. Chuẩn bị review packet

Trước khi tự đánh giá, hãy thu thập một bộ thông tin đủ để người khác hiểu và kiểm chứng thiết kế.

| Thành phần | Nội dung cần có | Vì sao cần |
|---|---|---|
| Problem statement | Vấn đề và người dùng bị ảnh hưởng | Xác định mục tiêu |
| Specification | SQL, DSL, rule, pipeline hoặc desired state | Biết chính xác điều gì được yêu cầu |
| Semantic contract | Null, duplicate, ordering, time, precision, error | Tránh nhiều cách diễn giải |
| Data contract | Schema, key, version, nguồn dữ liệu | Biết ý nghĩa và chất lượng input |
| Test evidence | Example, boundary, property, regression | Chứng minh correctness |
| Execution evidence | Plan, operator metrics, solver status, reconciliation diff | Hiểu engine đã làm gì |
| Performance evidence | Baseline, latency, throughput, CPU, memory, I/O | Đánh giá chi phí |
| Operational evidence | Log, metric, trace, alert, cancellation | Đánh giá khả năng vận hành |
| Risk and trade-offs | Side effect, consistency, security, giới hạn | Hiểu rủi ro còn lại |

Review packet nên định danh phiên bản đặc tả, schema, application build và dữ liệu dùng trong phép đo. Nếu các lần benchmark dùng snapshot khác nhau, việc so sánh có thể không còn công bằng.

### 2.1. Ghi rõ phạm vi đánh giá

Một review cần nói rõ nó áp dụng cho:

- Một query hay cả pipeline.
- Một tenant hay nhiều tenant.
- Một loại database hoặc nhiều backend.
- Dữ liệu nhỏ, trung bình hay production scale.
- Chế độ sequential hay parallel.
- Một lần reconcile hay chu kỳ vận hành liên tục.
- Một phiên bản schema hay nhiều version tương thích.

Không kết luận hệ thống "đủ nhanh" hoặc "đúng" nếu chưa xác định phạm vi và điều kiện đánh giá.

## 3. Đánh giá đặc tả có rõ ràng không?

Đặc tả rõ ràng phải nói được dữ liệu nào được xử lý, kết quả nào được tạo và điều kiện nào làm một bản ghi được chấp nhận.

Hãy kiểm tra các phần sau:

- **Mục tiêu:** câu hỏi nghiệp vụ hoặc trạng thái mong muốn.
- **Input:** nguồn, schema, kiểu dữ liệu, version và quyền truy cập.
- **Predicate/rule:** điều kiện lọc hoặc ràng buộc.
- **Output:** field, kiểu, cardinality và cách diễn giải.
- **Boundary:** khoảng thời gian, min/max và quy tắc tại ranh giới.
- **Null/missing:** giá trị thiếu được hiểu như thế nào.
- **Duplicate:** dữ liệu lặp được giữ, loại bỏ hay gộp.
- **Ordering:** thứ tự có phải một phần contract không.
- **Failure:** lỗi cú pháp, dữ liệu sai, timeout hoặc dependency lỗi được xử lý ra sao.
- **Side effect:** có ghi dữ liệu, gửi message hoặc thay đổi resource không.
- **Resource bound:** giới hạn dữ liệu, thời gian, bộ nhớ và concurrency.

### 3.1. Tránh các từ mô tả mơ hồ

Các cụm như "gần đây", "mới nhất", "đủ điều kiện", "sớm", "hợp lệ" hoặc "trạng thái mong muốn" cần được định nghĩa bằng quy tắc có thể kiểm tra.

Ví dụ, "các khoản thanh toán gần đây" chưa đủ rõ. Cần nêu mốc thời gian, timezone, khoảng nửa mở hay đóng và field timestamp nào đại diện cho thời điểm thanh toán.

### 3.2. Phân biệt mô tả mục tiêu với cách thực thi

Một đặc tả khai báo không cần mô tả từng bước vật lý, nhưng vẫn phải xác định semantics. Ví dụ query có thể để optimizer chọn join algorithm, nhưng cần nói rõ join type, predicate và kết quả có giữ duplicate hay không.

Không yêu cầu người viết query chỉ định hash join hay nested-loop join nếu đó là quyết định của optimizer. Tuy nhiên, cần lưu plan và metrics để đánh giá engine đã chọn cách nào.

## 4. Xác định semantics trước khi review kết quả

Cùng một câu lệnh có thể cho kết quả khác nhau nếu contract về dữ liệu không rõ.

### 4.1. Null và missing

Trong SQL, NULL tham gia three-valued logic: biểu thức có thể là TRUE, FALSE hoặc UNKNOWN. Trong JSON, field bị thiếu và field có giá trị null có thể mang nghĩa khác nhau. Trong Java, Optional, null và default value cũng có semantics khác nhau.

Review cần hỏi:

- Predicate với NULL trả kết quả gì?
- Missing field có được gán default không?
- Null có được xem là bằng null không?
- Aggregate có bỏ qua null không?
- Một field nullable có được dùng làm join key không?

### 4.2. Duplicate và multiplicity

SQL thường dùng bag semantics. Hai row giống nhau vẫn có thể xuất hiện hai lần nếu không có DISTINCT. Java collection có thể là List, Set hoặc một cấu trúc khác với semantics khác nhau.

Không nên dùng Set để so kết quả nếu contract yêu cầu giữ multiplicity. Cũng không nên thêm DISTINCT chỉ để làm test pass.

### 4.3. Ordering

Nếu query không có ORDER BY, thứ tự row không được bảo đảm. Nếu Java Stream chạy trên nguồn unordered hoặc parallel, encounter order có thể không được giữ như mong đợi.

Nếu thứ tự quan trọng, hãy đưa nó vào đặc tả bằng sort key và tie-breaker. Nếu thứ tự không quan trọng, test cần so sánh theo set hoặc multiset phù hợp.

### 4.4. Precision và rounding

Tiền, tỷ lệ và phép tính số học cần quy định:

- Kiểu dữ liệu.
- Scale/precision.
- Rounding mode.
- Thời điểm làm tròn.
- Cách xử lý overflow.
- Đơn vị và currency.

Không chỉ so sánh output mẫu. Cần có boundary test cho giá trị sát ngưỡng và các trường hợp scale khác nhau.

### 4.5. Time và timezone

Đặc tả thời gian cần xác định event time, processing time hay ingestion time; timestamp có timezone hay không; window boundary và daylight saving time được xử lý thế nào.

Review cần kiểm tra Clock/ZoneId được inject khi logic phụ thuộc ngày hiện tại, thay vì đọc thời gian mặc định của máy.

## 5. Ví dụ: review một đặc tả SQL

Giả sử yêu cầu là tính tổng tiền đã thu theo khách hàng và currency trong một khoảng thời gian.

Một đặc tả có semantics rõ:

~~~sql
SELECT
    customer_id,
    currency,
    SUM(amount) AS captured_total
FROM payments
WHERE status = 'CAPTURED'
  AND captured_at >= :from_instant
  AND captured_at < :to_instant
GROUP BY customer_id, currency
ORDER BY customer_id ASC, currency ASC;
~~~

Review cần xác nhận:

- captured_at là thời điểm thu tiền theo contract.
- from_instant và to_instant là Instant hoặc timestamp có timezone rõ.
- Khoảng thời gian là nửa mở [from, to).
- Amount có kiểu decimal phù hợp.
- Currency được nhóm riêng, không cộng lẫn nhiều loại tiền.
- Duplicate payment được xử lý theo event/payment ID ở nguồn hoặc theo contract.
- Status CAPTURED có nghĩa gì khi payment bị refund hoặc chargeback sau đó.
- Output ordering được định nghĩa bằng ORDER BY.
- Index/partition phù hợp với status và captured_at.
- Snapshot/isolation đủ nhất quán cho báo cáo.

### 5.1. Những câu hỏi cần trả lời

**Query có bỏ sót dữ liệu tại boundary không?** Test event tại đúng from_instant và to_instant. Với khoảng nửa mở, from được lấy còn to bị loại.

**Một payment xuất hiện hai lần thì sao?** Nếu nguồn có duplicate, SUM sẽ cộng cả hai. Cần deduplicate theo semantics nguồn hoặc bảo đảm source đã unique.

**Có cộng nhiều currency không?** Query nhóm theo currency nên không trộn đơn vị. Nếu nghiệp vụ muốn quy đổi, cần thêm tỷ giá, nguồn tỷ giá và thời điểm áp dụng.

**Plan có đọc quá nhiều partition không?** Xem EXPLAIN/plan và số rows scanned thực tế trên dataset đại diện.

## 6. Ví dụ: review Java Stream pipeline

Một pipeline Java có thể mô tả lọc và tổng hợp dữ liệu:

~~~java
Map<CustomerCurrency, BigDecimal> totals =
    payments.stream()
        .filter(p -> p.status() == PaymentStatus.CAPTURED)
        .filter(p -> !p.capturedAt().isBefore(from))
        .filter(p -> p.capturedAt().isBefore(to))
        .collect(Collectors.groupingBy(
            p -> new CustomerCurrency(
                p.customerId(),
                p.currency()
            ),
            Collectors.reducing(
                BigDecimal.ZERO,
                Payment::amount,
                BigDecimal::add
            )
        ));
~~~

Review cần kiểm tra:

- Predicate sử dụng đúng timestamp và boundary.
- PaymentStatus.CAPTURED có semantics giống SQL query.
- Null policy của capturedAt, amount, customerId và currency rõ ràng.
- Group key có cả customer và currency.
- BigDecimal được dùng cho tiền.
- Source collection có thể thay đổi trong lúc stream chạy hay không.
- Pipeline có side effect trong lambda hay không.
- Kích thước collection có phù hợp xử lý trong memory không.

### 6.1. Sequential và parallel

Không chuyển sang parallel stream chỉ vì dữ liệu lớn. Cần xác định:

- Source có hỗ trợ chia partition hiệu quả không?
- Collector có đúng khi combine không?
- Hàm xử lý có thuần và thread-safe không?
- Encounter order có ý nghĩa không?
- CPU có đang là bottleneck không?
- Parallelism có tranh chấp common ForkJoinPool với workload khác không?

Với BigDecimal addition, phép cộng có tính kết hợp về giá trị số học, nhưng nếu scale và rounding được áp dụng ở từng bước thì cần kiểm tra semantics. Nếu có mutable accumulator dùng chung sai cách, parallel execution có thể tạo race.

## 7. Ví dụ: review constraint và desired state

Một bài toán phân công có thể mô tả:

~~~text
Variables:
  shiftA, shiftB, shiftC

Domains:
  each shift is assigned to one available worker

Constraints:
  each shift has exactly one worker
  a worker cannot cover overlapping shifts
  every worker stays within weekly hour limit
  required skills must be present
~~~

Review không chỉ hỏi solver có trả assignment không. Cần kiểm tra:

- Domain có đầy đủ và hữu hạn không?
- Mọi constraint nghiệp vụ có được mô hình hóa không?
- Assignment trả về có thỏa tất cả constraints không?
- Solver trả SAT, UNSAT, UNKNOWN hay TIMEOUT?
- Nếu tối ưu, đã chứng minh optimality hay chỉ có incumbent solution?
- Thời gian và bộ nhớ có nằm trong budget không?
- Model có thể tái hiện bằng seed và solver version không?

Với desired-state document:

~~~yaml
service:
  replicas: 3
  image: registry.example/app@sha256:...
  resources:
    cpu: "500m"
    memory: "512Mi"
~~~

Review cần xác định desired state có đủ rõ, resource ownership ra sao, controller có hội tụ không, thay đổi có an toàn không và lần reconcile tiếp theo có idempotent không.

Không xem một lần apply thành công là bằng chứng đủ. Cần quan sát actual state sau reconcile và kiểm tra drift ở chu kỳ tiếp theo.

## 8. Đánh giá tính đúng bằng nhiều lớp bằng chứng

Không một loại test nào chứng minh toàn bộ semantics.

| Bằng chứng | Câu hỏi được trả lời |
|---|---|
| Example-based test | Một tình huống cụ thể có đúng không? |
| Boundary test | Ranh giới có đúng không? |
| Property-based test | Invariant có giữ trên nhiều input không? |
| Metamorphic test | Biến đổi tương đương có giữ kết quả không? |
| Differential test | Backend khác nhau có cùng semantics không? |
| Integration test | Engine và dependency thật tương tác đúng không? |
| Regression test | Lỗi cũ có tái xuất hiện không? |
| Production observation | Hành vi thật có khác giả định test không? |

### 8.1. Reference model

Một reference model là cách triển khai đơn giản, độc lập để tính kết quả kỳ vọng trên dữ liệu nhỏ hoặc vừa.

Ví dụ query engine có thể được so với một vòng lặp Java rõ ràng. Constraint solver có thể được so với brute force trên domain nhỏ. Optimizer có thể được so plan trước và sau tối ưu.

Reference model phải độc lập đủ để không chia sẻ cùng lỗi logic với implementation đang kiểm tra.

### 8.2. Invariant

Invariant là điều kiện phải luôn đúng:

- Mọi row kết quả đều thỏa predicate.
- Tổng count theo các tumbling window bằng số event được chấp nhận, nếu không deduplicate/drop.
- Mọi solution thỏa constraints.
- Desired state đạt được thì reconcile tiếp theo là no-op.
- Validation không tạo side effect.
- Resource ngoài ownership không bị thay đổi.

Invariant cần có giả định rõ ràng. Không viết "mọi replay đều giống nhau" nếu pipeline phụ thuộc processing time hoặc external service thay đổi.

### 8.3. Kiểm tra failure semantics

Review cần xem cả đường lỗi:

- Input sai schema.
- Dependency timeout.
- Cancellation.
- Partial result.
- Solver UNKNOWN.
- Database constraint violation.
- Retry và duplicate.
- Checkpoint restore.
- Authorization failure.

Hệ thống không được biến timeout thành kết quả rỗng hoặc biến kết quả một phần thành kết quả hoàn chỉnh.

## 9. Đọc execution plan và hành vi của engine

Đặc tả khai báo thường không cố định physical execution. Review cần xác minh engine chọn plan nào và plan đó có phù hợp dữ liệu hay không.

### 9.1. Query engine

Đối chiếu:

- Logical plan với semantics query.
- Physical plan: scan, join, sort, aggregate.
- Estimated rows với actual rows.
- Predicate pushdown và partition pruning.
- Memory grant, spill và temporary I/O.
- Index access và rows scanned.
- Parallel workers và skew.

Nếu estimate lệch xa actual, optimizer có thể chọn join order hoặc algorithm không phù hợp. Review cần tìm nguyên nhân trong statistics, cardinality hoặc parameter distribution.

### 9.2. Java Stream

Đối chiếu:

- Intermediate operation có lazy không.
- Terminal operation nào kích hoạt pipeline.
- Có materialize collection trung gian không.
- Stateful operation như sorted/distinct có giữ state lớn không.
- Parallel collector có đúng semantics không.
- Lambda có side effect không.
- Source có chia partition hiệu quả không.

Không dùng benchmark chỉ đo một lần chạy ngắn trên dữ liệu nhỏ để kết luận pipeline tối ưu.

### 9.3. Constraint solver

Đối chiếu:

- Số biến, domain và constraint.
- Propagation và branching.
- Số conflict hoặc node đã khám phá nếu solver cung cấp.
- Termination reason.
- Incumbent và optimality gap nếu là optimization.
- Peak memory và wall-clock.
- Seed, strategy và solver version.

Một model trả nghiệm nhanh trên dữ liệu nhỏ có thể timeout khi domain tăng. Cần benchmark theo scale và cấu trúc đại diện.

### 9.4. Desired-state engine

Đối chiếu:

- Desired revision và actual generation.
- Diff/action plan.
- Resource ownership.
- Dependency readiness.
- Retry count.
- Reconciliation duration.
- Drift sau khi apply.
- Hành vi ở lần reconcile kế tiếp.

Review không chỉ kiểm tra controller đã gửi API request mà cần xác minh trạng thái cuối cùng đã hội tụ.

## 10. Đánh giá bằng số liệu thực thi

Một kết luận hiệu năng phải dựa trên phép đo có thể tái lập.

Các số liệu thường dùng:

| Nhóm | Metrics |
|---|---|
| Latency | p50, p95, p99, max |
| Throughput | Requests/second, rows/second, events/second |
| CPU | CPU time, utilization |
| Memory | Heap, peak RSS, allocation rate |
| I/O | Bytes read/written, disk spill, network |
| Database | Rows scanned, rows returned, connections, lock wait |
| Solver | Variables, branches, conflicts, time to first solution |
| Stream | Lag, watermark delay, state size, backpressure |
| Reconciler | Reconcile duration, drift count, retry count |
| Reliability | Error rate, timeout rate, cancellation completion |

### 10.1. Baseline và target

Trước khi đo, xác định baseline và mục tiêu:

- Baseline là phiên bản hiện tại hoặc implementation tham chiếu.
- Target là yêu cầu latency/throughput/resource đã được thống nhất.
- Dataset có version hoặc snapshot.
- Environment và runtime được ghi nhận.
- Warm-up và số lần lặp được xác định.
- Outlier được giữ lại hoặc xử lý theo phương pháp công bố.

Không so sánh một lần chạy warm với một lần chạy cold rồi kết luận mức cải thiện.

### 10.2. Dùng percentile, không chỉ average

Average có thể che một nhóm request rất chậm. Với API tương tác, p95 và p99 thường quan trọng hơn trung bình.

Ví dụ:

| Phiên bản | p50 | p95 | p99 | Throughput |
|---|---:|---:|---:|---:|
| Baseline | 80 ms | 240 ms | 700 ms | 900 req/s |
| Candidate | 75 ms | 180 ms | 620 ms | 980 req/s |

Các con số trên chỉ minh họa. Khi review thật, cần ghi workload, phần cứng, concurrency, số lần chạy và dataset.

### 10.3. Đo cùng workload

So sánh công bằng cần cố định:

- Cùng specification hoặc query parameters.
- Cùng data snapshot.
- Cùng schema.
- Cùng runtime/resource allocation.
- Cùng concurrency và request mix.
- Cùng cache state hoặc công bố rõ warm/cold.
- Cùng timeout và retry policy.

Nếu thay đổi nhiều yếu tố cùng lúc, không thể biết cải thiện đến từ đâu.

### 10.4. Đánh giá chi phí theo quy mô

Chạy ít nhất các mức dữ liệu đại diện:

- Small: kiểm tra overhead cố định.
- Medium: workload thông thường.
- Large: gần quy mô dự kiến.
- Skewed: key hoặc partition phân bố lệch.
- Boundary: dữ liệu sát giới hạn.

Một giải pháp nhanh trên dataset nhỏ nhưng tăng memory theo cấp số nhân không phải thiết kế có thể mở rộng.

## 11. Đánh giá trade-off

Không có một thiết kế tối ưu trên mọi chiều. Review cần nói rõ điều gì được ưu tiên và chi phí nào được chấp nhận.

| Lựa chọn | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| SQL pushdown | Giảm dữ liệu truyền về application | Phụ thuộc database plan và dialect |
| Java in-memory pipeline | Dễ kết hợp logic ứng dụng | Tốn heap và network nếu dữ liệu lớn |
| Materialization | Tái sử dụng kết quả, giảm tính lại | Storage, refresh và invalidation |
| Parallel execution | Tăng throughput khi workload phù hợp | Coordination, contention, ordering |
| Early result | Giảm latency cảm nhận | Kết quả có thể chưa final |
| Strict validation | Bảo vệ data quality | Từ chối nhiều input hơn |
| Cache | Giảm tải backend | Staleness và cache invalidation |
| Desired-state reconciliation | Tự sửa drift | Cần idempotency và kiểm soát ownership |

### 11.1. Nêu trade-off bằng số liệu

Tránh kết luận "parallel nhanh hơn" nếu không có benchmark. Nêu rõ:

- Tăng throughput bao nhiêu.
- p99 thay đổi thế nào.
- Peak memory tăng hay giảm.
- CPU utilization thay đổi ra sao.
- Có làm chậm workload khác không.
- Có thay đổi ordering hoặc failure semantics không.

### 11.2. Tách correctness khỏi optimization

Một optimization chỉ được chấp nhận khi giữ semantics đã định nghĩa. Nếu phải đổi semantics, đó là thay đổi contract và cần review như một thay đổi chức năng.

Ví dụ cache có thể trả dữ liệu cũ hơn. Nếu stale data được cho phép trong 30 giây, đó phải là một policy rõ ràng, có test và metric freshness.

## 12. Review side effect, transaction và idempotency

Một đặc tả khai báo có thể tạo hành động thông qua database write, event sink, workflow hoặc controller.

Review cần xác định:

- Side effect xảy ra ở bước nào.
- Validation có hoàn tất trước khi effect không.
- Transaction boundary ở đâu.
- Retry có thể lặp effect không.
- Idempotency key được tạo và lưu thế nào.
- Cancellation trước/sau commit có nghĩa gì.
- Compensation có cần thiết không.
- Dry-run có thật sự tránh effect không.
- Resource nào thuộc ownership của controller.

### 12.1. Kiểm tra retry

Nếu một message được xử lý lại sau timeout, sink có thể ghi duplicate. Test cần mô phỏng crash sau khi effect thành công nhưng trước khi checkpoint được commit.

### 12.2. Kiểm tra reconcile lặp lại

Khi actual state đã bằng desired state, lần reconcile tiếp theo không nên tạo update không cần thiết. Nếu controller luôn ghi resource dù không có diff, có thể gây rollout, audit noise hoặc API load.

### 12.3. Kiểm tra transaction

Một phép cập nhật nhiều bảng cần đảm bảo invariant nếu một bước thất bại. Review phải xem transaction, isolation và constraint ở database, không chỉ logic application.

## 13. Review security và resource governance

Đặc tả khai báo có thể được người dùng hoặc tenant tạo. Review cần xác định giới hạn quyền và chi phí.

Kiểm tra:

- Authorization trên entity, field, row và operation.
- Parameterized query thay vì ghép input thành SQL.
- Allowlist function trong DSL.
- Không cho gọi tùy ý filesystem/network nếu không cần.
- Query cost estimate và statement timeout.
- Solver time/memory/domain budget.
- Regex engine và input length limit.
- Per-tenant concurrency và rate quota.
- Result size limit.
- Cancellation và cleanup.
- Log/trace không làm lộ dữ liệu nhạy cảm.

Một query trả đúng dữ liệu nhưng vượt quyền tenant vẫn là lỗi correctness và security.

## 14. Observability và khả năng giải thích

Một thiết kế khó quan sát sẽ khó tự đánh giá sau khi triển khai.

Cần có:

- Structured log với execution ID.
- Trace nối các bước parse, plan, execute và sink.
- Metrics cho latency, throughput và resource.
- Query fingerprint hoặc spec revision.
- Data snapshot/offset reference.
- Engine/runtime version.
- Termination reason.
- Alert theo error rate và saturation.

Không dùng raw user ID hoặc query text có cardinality cao làm metric label tùy tiện. Dùng log/trace attribute có sampling và retention phù hợp.

### 14.1. Từ metric đến câu hỏi review

Ví dụ:

- p99 tăng: operator nào chậm?
- Rows scanned tăng: plan hoặc data distribution thay đổi?
- Spill tăng: memory grant hay row width thay đổi?
- Watermark lag tăng: source partition nào chậm?
- Solver timeout tăng: domain hoặc constraint structure nào thay đổi?
- Reconcile retry tăng: dependency hoặc resource conflict nào xuất hiện?

Metric cần gắn với execution context để dẫn tới hành động điều tra.

## 15. Scorecard tự đánh giá

Chấm mỗi chiều từ 0 đến 3. Mỗi điểm cần kèm bằng chứng, không chỉ nhận xét.

| Điểm | Ý nghĩa |
|---:|---|
| 0 | Chưa có hoặc không xác định |
| 1 | Có mô tả nhưng thiếu test/bằng chứng |
| 2 | Có contract và test, còn giới hạn đã biết |
| 3 | Có contract, test, số liệu và cơ chế vận hành |

Scorecard:

| Chiều đánh giá | Câu hỏi | Bằng chứng gợi ý |
|---|---|---|
| Clarity | Đặc tả có rõ input/output/rule không? | Specification, schema |
| Semantics | Null, duplicate, order, time có rõ không? | Contract, boundary tests |
| Correctness | Kết quả có được chứng minh không? | Reference/property/integration tests |
| Engine | Plan và operator có phù hợp không? | Explain plan, solver stats |
| Performance | Có đáp ứng SLO và resource budget không? | Benchmark, p95/p99, CPU/memory |
| Scalability | Có kiểm tra scale và skew không? | Load test, dataset matrix |
| Reliability | Retry, timeout, cancellation có an toàn không? | Failure injection, recovery test |
| Security | Quyền và resource quota có đủ không? | Threat model, authorization tests |
| Side effects | Transaction và idempotency có rõ không? | Effect log, retry tests |
| Observability | Có thể điều tra execution không? | Logs, metrics, traces |

### 15.1. Đọc điểm tổng hợp cẩn thận

Có thể cộng điểm để theo dõi tiến bộ, nhưng không nên dùng tổng điểm để che một lỗi nghiêm trọng. Ví dụ security = 0 hoặc correctness = 0 là blocker dù các chiều khác đạt 3.

Một cách dùng scorecard:

- Bất kỳ chiều nào bằng 0: chưa sẵn sàng review tiếp.
- Correctness, security hoặc side effects dưới 2: cần xử lý trước release.
- Performance dưới 2: cần bổ sung benchmark hoặc chấp nhận rủi ro có chủ đích.
- Các chiều đạt 2 hoặc 3: lưu bằng chứng và giới hạn còn lại.

Điểm số là công cụ hỗ trợ thảo luận, không thay thế quyết định kỹ thuật và risk acceptance.

## 16. Ví dụ review hoàn chỉnh: tổng hợp doanh thu thanh toán

### 16.1. Yêu cầu

Tạo báo cáo tổng tiền đã thu theo customer và currency trong một khoảng thời gian. Báo cáo phải:

- Dùng thời điểm captured.
- Không trộn currency.
- Không lấy event ngoài khoảng.
- Giữ kết quả nhất quán trong một lần chạy.
- Trả kết quả có thứ tự xác định.
- Hoàn tất trong SLO đã thống nhất.

### 16.2. Đặc tả

Dùng SQL ở phần 5 với parameter from/to. Data contract xác định payment ID duy nhất, amount decimal, currency theo allowlist và captured_at là instant.

### 16.3. Correctness evidence

Tạo fixture gồm:

- Payment đúng tại from.
- Payment đúng tại to.
- Hai payment cùng customer/currency.
- Hai currency khác nhau.
- Payment có status không phải CAPTURED.
- Duplicate event cùng payment ID.
- Payment bị refund sau capture theo semantics đã định nghĩa.

Test xác minh:

- from được tính, to bị loại.
- Currency được nhóm riêng.
- Status khác CAPTURED bị loại.
- Duplicate được xử lý theo source contract.
- Kết quả đúng theo reference model.
- Ordering đúng theo customer_id và currency.

### 16.4. Execution evidence

Lưu:

- Database version và schema revision.
- Snapshot ID.
- Query parameters.
- Explain plan.
- Rows scanned/returned.
- Index/partition usage.
- Spill bytes và memory.
- Execution duration.

Nếu query dùng partition theo captured_at, kiểm tra partition pruning. Nếu estimate lệch xa actual, xem statistics và skew.

### 16.5. Performance evidence

Đo trên snapshot cố định ở ba quy mô dữ liệu và ít nhất hai mức concurrency. Ghi p50/p95/p99, throughput, CPU, memory, I/O và connection usage.

Đánh giá riêng cold cache và warm cache. Không so candidate trên warm cache với baseline trên cold cache.

### 16.6. Kết luận review mẫu

Một kết luận có thể chấp nhận cần nêu:

- Semantics đã được định nghĩa và test.
- Plan hiện tại dùng partition pruning và index phù hợp.
- p95/p99 đạt SLO trên workload đại diện.
- Peak memory và spill nằm trong budget.
- Snapshot/isolation đáp ứng consistency.
- Quyền truy cập giới hạn theo tenant.
- Query thuần, không tạo side effect.
- Giới hạn còn lại: báo cáo lớn chạy ở batch workload, không phục vụ synchronous API.

Đây là mẫu cấu trúc kết luận. Không được điền các tuyên bố đạt SLO nếu chưa có số đo thực tế.

## 17. Bài tập tự đánh giá

Chọn một đặc tả trong SQL, Java Stream, DSL, constraint hoặc desired state mà bạn đang học.

1. Viết problem statement trong 2–4 câu.
2. Liệt kê input, output và schema/version.
3. Viết semantic contract cho null, duplicate, ordering, time và precision.
4. Xác định side effect và resource boundary.
5. Viết ít nhất ba example tests và ba boundary tests.
6. Viết ít nhất hai invariant hoặc property.
7. Thu thập execution plan hoặc engine statistics.
8. Benchmark với dataset nhỏ, trung bình và lớn.
9. Ghi p50, p95, p99, throughput, CPU và peak memory.
10. Viết scorecard cho 10 chiều ở phần 15.
11. Liệt kê ba trade-off và một rủi ro còn lại.
12. Viết kết luận có dẫn chứng, nêu rõ điều kiện và giới hạn.

### 17.1. Mẫu review note

~~~text
Design:
Specification revision:
Schema/data version:
Engine/runtime:
Workload and dataset:
Semantic assumptions:

Correctness evidence:
- Example tests:
- Boundary tests:
- Property/invariants:
- Integration/regression:

Execution evidence:
- Plan:
- Rows/assignments/operators:
- Resource usage:
- Termination/cancellation:

Performance:
- Baseline:
- Candidate:
- p50/p95/p99:
- Throughput:
- CPU/memory/I/O:

Risks:
- Security:
- Side effects:
- Consistency:
- Scalability:

Decision:
- Accept / Accept with conditions / Revise
- Required follow-up:
- Evidence references:
~~~

### 17.2. Cách viết kết luận có trách nhiệm

Một kết luận tốt phân biệt điều đã đo, điều đã chứng minh và điều còn giả định.

Ví dụ:

- "Correctness được kiểm tra trên fixture revision 4 và property test với seed lưu trong CI."
- "p95 đạt mục tiêu trên dataset 10 triệu payment với concurrency 20; chưa đo ở concurrency cao hơn."
- "Query plan dùng partition pruning; statistics cần được cập nhật định kỳ."
- "Chưa xác minh hành vi khi nguồn CDC bị mất offset; cần thêm integration test."

Cách viết này giúp người đọc biết chính xác phạm vi tin cậy của quyết định.

## 18. Những hiểu lầm thường gặp

**"Đặc tả ngắn thì chắc chắn rõ."** Không đúng. Một query ngắn vẫn có thể thiếu semantics về null, time, duplicate và authorization.

**"Một ví dụ đúng chứng minh thiết kế đúng."** Không đúng. Cần boundary, property, integration và regression evidence.

**"Kết quả đúng nghĩa là hiệu năng tốt."** Không đúng. Correctness và performance là hai chiều riêng.

**"Explain plan đẹp là đủ."** Không đủ. Cần actual metrics trên workload đại diện.

**"Average latency đạt mục tiêu là đủ."** Không đủ nếu p95/p99 hoặc tail latency vượt SLO.

**"Optimizer đổi plan là lỗi."** Không nhất thiết. Plan khác vẫn có thể tương đương về semantics.

**"Parallel luôn nhanh hơn."** Không đúng. Overhead, contention và ordering có thể làm chậm hoặc đổi kết quả.

**"Cache chỉ là tối ưu."** Không hẳn. Cache ảnh hưởng freshness và consistency nên là một phần contract.

**"Reconcile thành công một lần là đủ."** Không đủ. Cần kiểm tra convergence, drift và idempotency ở lần tiếp theo.

**"Tổng điểm scorecard cao thì có thể release."** Không nếu correctness, security hoặc side-effect risk còn blocker.

**"Thiếu số liệu có thể thay bằng nhận định kinh nghiệm."** Không. Cần ghi rõ chưa đo và bổ sung bằng chứng trước khi đưa ra kết luận hiệu năng.

## 19. Checklist trước khi kết thúc design review

- [ ] Problem statement và phạm vi đã rõ.
- [ ] Đặc tả và dependency có version/hash.
- [ ] Input/output schema và data contract được xác định.
- [ ] Null, duplicate, ordering, precision và time semantics được viết rõ.
- [ ] Authorization và tenant boundary được kiểm tra.
- [ ] Correctness có example, boundary và invariant tests.
- [ ] Failure, timeout, cancellation và partial result có contract.
- [ ] Execution plan hoặc solver/reconciler evidence được lưu.
- [ ] Benchmark có baseline và workload đại diện.
- [ ] p50/p95/p99, throughput và resource metrics được ghi.
- [ ] Side effect, transaction, retry và idempotency được review.
- [ ] Observability đủ để điều tra execution.
- [ ] Trade-off và rủi ro còn lại được ghi.
- [ ] Scorecard có bằng chứng cho từng điểm.
- [ ] Kết luận nêu rõ điều đã xác minh và điều chưa xác minh.

## Kết luận

Tự đánh giá thiết kế khai báo cần nối liền đặc tả, semantics, execution và số liệu thực tế. Đặc tả rõ giúp mọi người hiểu cùng một mục tiêu; kiểm thử nhiều lớp chứng minh kết quả giữ đúng quy tắc; execution plan và metrics cho biết engine thực thi có hiệu quả trong điều kiện đã nêu hay không.

Hãy review riêng correctness và performance, đồng thời kiểm tra dữ liệu, thời gian, null, duplicate, ordering, security và side effect. Dùng baseline, workload đại diện, percentile latency, throughput và resource usage để đưa ra kết luận có thể kiểm chứng. Scorecard chỉ có giá trị khi mỗi điểm gắn với bằng chứng và giới hạn còn lại được công khai.

Một design review tốt không kết luận chung chung rằng thiết kế "ổn". Nó nêu rõ đặc tả nào đã được kiểm tra, kết quả nào đã được chứng minh, số liệu nào đã đo, điều kiện nào đã dùng và rủi ro nào vẫn cần xử lý.
