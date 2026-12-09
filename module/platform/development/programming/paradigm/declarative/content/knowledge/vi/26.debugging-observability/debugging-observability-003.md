# Xem kế hoạch thực thi và nhận diện thao tác phát sinh ngoài dự kiến

Lập trình khai báo cho phép mô tả kết quả, điều kiện hoặc trạng thái mong muốn. Engine sẽ quyết định cách thực hiện đặc tả đó. Vì vậy, khi một truy vấn chậm, một Stream chạy nhiều lần hơn dự kiến, một solver tìm kiếm quá lâu hoặc một controller liên tục cập nhật resource, chỉ đọc source thường không đủ để giải thích hành vi.

Cần quan sát cả ba lớp:

1. **Đặc tả:** người viết yêu cầu điều gì, với semantics nào?
2. **Kế hoạch:** engine dự định dùng operator, thuật toán, thứ tự và tài nguyên nào?
3. **Thực thi:** runtime thực sự đọc, tính, retry, ghi hoặc gọi những gì?

Một execution plan là bằng chứng về cách engine dự định hoặc đã tổ chức công việc. Runtime metrics, logs và traces cho biết công việc thực tế đã diễn ra ra sao. Khi so sánh hai lớp này, ta có thể nhận diện thao tác ngoài dự kiến như full scan, join bùng nổ cardinality, sort spill ra disk, function bị gọi lặp, Stream pipeline bị traverse nhiều lần, solver backtracking quá lớn hoặc controller liên tục reconcile cùng một resource.

Bài học này trình bày cách đọc kế hoạch thực thi, kết hợp plan với telemetry, và điều tra sai khác giữa đặc tả và hành vi. Các ví dụ trải rộng qua SQL, Java Stream, constraint solving, DSL và desired-state configuration.

## 1. Ba lớp cần quan sát

Một lỗi thường khó tìm khi trộn lẫn yêu cầu khai báo, kế hoạch engine và hành vi runtime.

~~~text
          DECLARATION
     What result is requested?
               |
               v
       LOGICAL / ABSTRACT PLAN
    Which operations express the intent?
               |
               v
        PHYSICAL EXECUTION PLAN
    Which algorithms and access paths?
               |
               v
          RUNTIME BEHAVIOR
   What was read, computed, retried, written?
               |
               v
       OBSERVABLE OUTCOME
       Result, latency, effects, errors
~~~

### 1.1. Đặc tả

Đặc tả có thể là:

- SQL query.
- Java Stream pipeline.
- Rule hoặc constraint model.
- DSL expression.
- YAML manifest mô tả desired state.

Ở lớp này, cần xác nhận đặc tả có đúng nghiệp vụ hay không: filter có thiếu điều kiện, join có nhân bản hàng, null có được xử lý đúng, thứ tự có được yêu cầu, hay policy có vô tình tạo vòng phụ thuộc?

### 1.2. Kế hoạch logic

Kế hoạch logic thể hiện các phép toán độc lập tương đối với thuật toán cụ thể:

- Scan relation.
- Filter.
- Project.
- Join.
- Aggregate.
- Sort.
- Limit.
- Map hoặc reduce.
- Constraint propagation.
- Reconciliation.

Kế hoạch logic giúp kiểm tra engine có hiểu đúng ý định không. Nếu một predicate bị mất trong quá trình dịch DSL sang plan, cần điều tra parser, resolver hoặc optimizer rewrite.

### 1.3. Kế hoạch vật lý

Kế hoạch vật lý xác định cách thực hiện:

- Sequential scan hoặc index scan.
- Nested-loop, hash hoặc merge join.
- Sort hoặc top-N.
- Hash aggregate hoặc stream aggregate.
- Parallel worker.
- Buffering hoặc materialization.
- Solver branching heuristic.
- Controller API calls và retry strategy.

Kế hoạch vật lý giúp nhận diện lựa chọn có thể gây tốn thời gian, I/O hoặc bộ nhớ.

### 1.4. Hành vi runtime

Runtime cho biết điều gì thực sự xảy ra:

- Bao nhiêu hàng hoặc event được đọc.
- Bao nhiêu hàng bị loại.
- Function được gọi bao nhiêu lần.
- Có retry hoặc duplicate không.
- Bao nhiêu byte được ghi.
- Có cache hit, spill, timeout hoặc backpressure không.
- Resource có bị update lặp không.

Plan và runtime cần được đọc cùng nhau. Một plan có vẻ hợp lý vẫn có thể chậm do dữ liệu skew, lock contention, network hoặc dependency ngoài.

## 2. Bắt đầu từ câu hỏi quan sát được

Đừng bắt đầu bằng việc thay đổi query hoặc thêm logging khắp nơi. Hãy xác định triệu chứng cụ thể.

Ví dụ:

- Endpoint trả kết quả đúng nhưng p95 latency tăng.
- Một query đọc hàng triệu row dù chỉ cần vài chục.
- Một Stream gọi API nhiều lần dù source chỉ có một phần tử.
- Solver trả kết quả đúng nhưng thời gian tìm nghiệm tăng theo cấp số nhân.
- Một controller liên tục ghi cùng một cấu hình.
- Một event làm phát sinh hai notification.
- Một policy expression đôi khi trả UNKNOWN hoặc lỗi null.
- Một bản triển khai tạo thêm resource ngoài manifest.

Mỗi triệu chứng nên được mô tả bằng một tín hiệu có thể đo:

| Triệu chứng | Tín hiệu nên thu thập |
|---|---|
| Query chậm | Plan, actual rows, buffers, wait events, latency |
| Stream chạy nhiều lần | Số lần traversal, callback count, source characteristics |
| Solver tìm kiếm lâu | Branches, conflicts, propagations, search depth |
| DSL function bị gọi lặp | Function invocation count, expression trace |
| Controller ghi lặp | Reconcile count, diff, API write count |
| Event bị xử lý trùng | Event ID, attempt, offset, inbox result |
| Kết quả sai | Input snapshot, plan version, decision trace |

Hãy xác định phạm vi: một request, một tenant, một partition, một policy version hay toàn bộ service. Phạm vi rõ giúp tránh kết luận từ dữ liệu không liên quan.

## 3. SQL: đọc execution plan

SQL mô tả kết quả cần lấy. Database optimizer biến câu truy vấn thành logical plan rồi physical plan.

Ví dụ:

~~~sql
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

Ý định:

- Chọn các đơn của customer 42.
- Chỉ lấy trạng thái PAID.
- Trả một số cột.
- Sắp xếp mới nhất trước.
- Giới hạn 20 hàng.

Một physical plan có thể dùng composite index; plan khác có thể scan bảng, filter rồi sort. Chỉ nhìn SQL không thể biết engine đã chọn gì.

### 3.1. EXPLAIN và EXPLAIN ANALYZE

EXPLAIN thường hiển thị kế hoạch dự kiến mà không chạy đầy đủ query. EXPLAIN ANALYZE thực thi query và bổ sung số liệu runtime trong các hệ quản trị hỗ trợ.

Ví dụ theo PostgreSQL:

~~~sql
EXPLAIN
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

Để đo execution và buffer:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

Tên option, format và tác dụng có thể khác giữa database. EXPLAIN ANALYZE thực sự chạy câu lệnh. Với DML, một số engine thực thi thao tác ghi; chỉ đo trong transaction rollback hoặc môi trường an toàn khi đã hiểu semantics.

### 3.2. Estimated rows và actual rows

Một node có thể cho biết:

- Estimated rows: số hàng optimizer dự đoán.
- Actual rows: số hàng thực tế mỗi lần chạy.
- Loops: số lần node được gọi.
- Rows removed by filter: số hàng bị loại.
- Buffers: page/cache đọc hoặc truy cập.
- Execution time: thời gian đo ở node hoặc subtree theo cách engine báo.

Với PostgreSQL, trường actual rows trong EXPLAIN ANALYZE thường là số hàng trung bình mỗi loop; muốn ước lượng tổng số hàng do node phát ra, cần xem cả loops. Format và cách diễn giải có thể khác ở engine khác.

Ví dụ minh họa:

~~~text
Index Scan on orders
  estimated rows: 25
  actual rows: 240000
  loops: 1
~~~

Chênh lệch lớn cho thấy optimizer ước lượng sai. Có thể do statistics cũ, skew, correlation giữa các cột hoặc parameter sensitivity.

Sai estimate ở node sớm có thể lan xuống các node phía trên, làm optimizer chọn join algorithm, join order hoặc memory grant không phù hợp.

### 3.3. Tìm node đầu tiên có sai lệch lớn

Đọc plan từ scan ở dưới lên root. Tìm node đầu tiên mà actual rows khác xa estimate. Node này thường là nơi sai lệch bắt đầu, còn các node trên chỉ khuếch đại nó.

Không chỉ nhìn tổng execution time. Hãy kiểm tra:

- Có node nào đọc quá nhiều row?
- Có filter được áp dụng sau khi dữ liệu đã đi qua join?
- Có sort hoặc hash spill?
- Có nested loop lặp hàng trăm nghìn lần?
- Có scan không dùng được index?
- Có parallel worker nhưng skew khiến một worker làm phần lớn việc?

### 3.4. Plan node và chi phí

Cost trong plan thường là đơn vị nội bộ để optimizer so sánh, không phải milliseconds. Không nên cộng cost rồi coi là thời gian thực tế.

Actual time cũng cần hiểu đúng: một số format báo inclusive time của subtree, một số báo theo worker hoặc loops. Đọc tài liệu của engine và dùng các trường runtime phù hợp.

## 4. Nhận diện thao tác SQL ngoài dự kiến

### 4.1. Sequential scan trên bảng lớn

Sequential scan không luôn sai. Nếu query cần phần lớn hàng, scan tuần tự có thể tốt hơn index lookup. Nhưng nếu query chỉ cần vài hàng trên bảng rất lớn, hãy xem:

- Predicate có dùng được index không?
- Cột có bị bọc bởi function?
- Có implicit cast?
- Collation/operator class có khớp?
- Statistics có đủ mới?
- Query có chọn lọc thấp thật không?

### 4.2. Nested loop với inner side bị gọi quá nhiều

Nested loop có thể hiệu quả khi outer nhỏ và inner lookup có index. Nó trở thành vấn đề nếu outer lớn hoặc inner phải scan lại nhiều lần.

Trong plan, xem loops và actual rows ở inner node. Một inner scan có 100 rows nhưng chạy 500.000 loops có thể gây hàng chục triệu row checks.

### 4.3. Hash join hoặc sort spill

Hash join và sort cần bộ nhớ. Nếu dữ liệu lớn hơn memory grant, engine có thể spill ra disk. Tín hiệu:

- Hash batches lớn hơn một.
- Sort method external merge.
- Temp read/write tăng.
- Execution time tăng mạnh khi cardinality tăng.

Tăng memory tùy tiện có thể làm nhiều query đồng thời cạn RAM. Trước hết cần xác định estimate sai, query tạo intermediate result quá lớn hay memory budget không phù hợp.

### 4.4. Join cardinality bùng nổ

Nếu một key xuất hiện nhiều lần ở cả hai phía, join có thể tạo tích số hàng cho mỗi key. Ví dụ mỗi customer có 20 orders và 10 tags; join hai collection độc lập có thể tạo 200 hàng cho customer đó.

Hãy kiểm tra uniqueness assumptions, join predicate và cardinality thực tế. Đôi khi query cần EXISTS/semi-join thay vì join toàn bộ hàng.

### 4.5. Sort ngoài ý muốn

ORDER BY, DISTINCT, GROUP BY hoặc merge join có thể yêu cầu sort. Tìm sort node, số hàng đầu vào, memory và spill. Nếu index có thể cung cấp thứ tự phù hợp, optimizer có thể tránh sort, nhưng cần đo cả chi phí duy trì index.

### 4.6. LIMIT không bảo đảm đọc ít hàng

LIMIT 20 chỉ giới hạn kết quả trả ra. Nếu engine phải scan và sort hàng triệu row trước khi xác định 20 hàng đầu, công việc vẫn lớn.

Xem plan có top-N, index order hoặc early termination hay không. Nếu filter không được đẩy xuống trước sort, có thể cần kiểm tra rewrite và index.

### 4.7. Function hoặc subquery bị evaluate nhiều lần

Một expression có thể được tính theo từng hàng. Correlated subquery hoặc scalar function đắt có thể bị gọi lặp. Hãy xem plan node, loops và function statistics nếu engine cung cấp.

Không giả định optimizer luôn materialize hoặc cache kết quả expression. Nếu function có side effect, việc optimizer đánh giá lại hoặc loại bỏ nó còn làm thay đổi semantics; tránh side effect trong predicate.

## 5. So sánh plan giữa hai phiên bản

Plan regression xảy ra khi cùng query hoặc workload có kế hoạch khác và hiệu năng xấu đi.

Nguyên nhân có thể là:

- Dữ liệu tăng hoặc phân bố thay đổi.
- Statistics cập nhật.
- Index được thêm, bỏ hoặc thay đổi.
- Database upgrade.
- Optimizer settings thay đổi.
- Parameter khác.
- Schema hoặc collation thay đổi.
- Concurrency và cache khác.

### 5.1. Lưu baseline

Với query quan trọng, lưu:

- Query fingerprint hoặc normalized SQL.
- Schema/index version.
- Engine version.
- Parameter class hoặc representative values.
- Plan hash hoặc normalized plan.
- Estimated/actual rows.
- Buffers, spill, loops.
- Latency percentiles.
- Timestamp và workload context.

Không nên lưu literal nhạy cảm hoặc dữ liệu cá nhân trong plan artifact.

### 5.2. So sánh có ngữ cảnh

Hai plan khác nhau không nhất thiết là regression. Plan mới có thể tốt hơn cho dữ liệu mới. So sánh cần cùng loại tham số, kích thước dữ liệu, cache state và concurrency gần tương đương.

### 5.3. Plan diff hữu ích khi tập trung vào operator

Một plan diff nên nêu thay đổi có ý nghĩa:

| Trước | Sau | Câu hỏi điều tra |
|---|---|---|
| Index scan | Sequential scan | Selectivity hoặc statistics đổi? |
| Nested loop | Hash join | Cardinality ước lượng thay đổi? |
| No sort | External sort | Index ordering mất hoặc memory giảm? |
| 1 loop | 100k loops | Correlated execution xuất hiện? |
| 200 rows | 2M rows | Join/filter semantics thay đổi? |

Không nên chỉ so sánh plan text nguyên văn vì cost, alias hoặc formatting có thể thay đổi mà không ảnh hưởng hiệu năng.

## 6. Java Stream: quan sát pipeline lazy

Java Stream là pipeline khai báo gồm source, intermediate operations và terminal operation. Intermediate operations như filter, map, sorted thường lazy; chúng chưa chạy cho đến khi có terminal operation.

~~~java
long count = orders.stream()
    .filter(order -> order.total().signum() > 0)
    .map(Order::customerId)
    .distinct()
    .count();
~~~

Muốn biết pipeline thực hiện bao nhiêu phép kiểm tra, có thể đo ở ranh giới phù hợp, nhưng cần cẩn thận với side effect.

### 6.1. peek không phải audit contract

peek thường được dùng để quan sát phần tử đi qua pipeline:

~~~java
orders.stream()
    .peek(order -> log.debug("order={}", order.id()))
    .filter(this::eligible)
    .toList();
~~~

Nhưng không nên dùng peek làm cơ chế nghiệp vụ hoặc audit bắt buộc. Một số pipeline có thể được tối ưu theo terminal operation; không nên giả định mọi callback trung gian luôn được gọi cho từng phần tử trong mọi trường hợp.

Nếu cần audit chắc chắn, ghi tại ranh giới nghiệp vụ có semantics rõ, không dựa vào một intermediate callback.

### 6.2. Đếm callback trong môi trường kiểm thử

Có thể dùng counter trong test để quan sát số lần predicate được gọi:

~~~java
AtomicInteger calls = new AtomicInteger();

long count = values.stream()
    .filter(value -> {
        calls.incrementAndGet();
        return value > 10;
    })
    .count();
~~~

Đây là kỹ thuật kiểm thử hoặc chẩn đoán có kiểm soát. Counter là mutable state và không nên biến thành side effect nghiệp vụ trong parallel stream.

### 6.3. Terminal operation có thể làm pipeline chạy

Các terminal operations như count, collect, reduce, forEach, findFirst và anyMatch kích hoạt pipeline. Hai terminal operations trên cùng một Stream object không được dùng như hai lần đọc độc lập; Stream thường là one-shot.

Nếu cần hai kết quả, tạo Stream mới từ source có thể traverse lại hoặc materialize dữ liệu theo chủ đích.

### 6.4. Short-circuit và số phần tử được xử lý

anyMatch, allMatch, noneMatch, findFirst và limit có thể dừng sớm. Predicate có thể không được gọi cho mọi phần tử.

Không nên viết test giả định số callback bằng kích thước source nếu terminal operation cho phép short-circuit.

### 6.5. Parallel Stream làm thứ tự quan sát khác đi

Parallel stream có thể thực hiện callback đồng thời. Log có thể xuất hiện không theo encounter order; mutable shared state có thể race; forEach không bảo đảm thứ tự như forEachOrdered.

Nếu thứ tự hoặc side effect quan trọng, hãy dùng collector/operation phù hợp hoặc xử lý tuần tự. Parallelism không tự giảm lượng dữ liệu phải duyệt.

Behavioral parameters của Stream nên stateless và non-interfering: không sửa source trong lúc pipeline đang duyệt và không phụ thuộc mutable shared state. Vi phạm các điều kiện này có thể khiến kết quả hoặc thứ tự phụ thuộc cách runtime chia việc.

### 6.6. Stream pipeline bị traverse nhiều lần

Nếu source là collection và code gọi lại stream(), mỗi pipeline có thể duyệt collection một lần. Nếu source là I/O stream hoặc iterator một lần, việc mở lại có thể không hợp lệ hoặc tạo side effect khác.

Đếm số lần tạo source, số terminal operation và số lần gọi supplier để tìm traversal ngoài dự kiến.

## 7. Constraint solver: xem search, propagation và lý do thất bại

Constraint model mô tả biến, domain và điều kiện. Solver có thể dùng propagation, branching, backtracking, learning hoặc optimization search để tìm nghiệm.

Một mô hình ngắn vẫn có thể tạo search tree rất lớn. Để debug, cần xem solver trace hoặc statistics thay vì chỉ đọc danh sách constraint.

Các tín hiệu thường hữu ích:

- Số biến và kích thước domain.
- Số constraint theo loại.
- Số lần propagation.
- Số branch/decision.
- Số conflict hoặc backtrack.
- Độ sâu search.
- Số nghiệm tìm thấy.
- Bound và incumbent trong optimization.
- Thời gian ở từng phase.
- Constraint hoặc variable có tác động mạnh.

### 7.1. Branching bùng nổ

Nếu solver thử quá nhiều tổ hợp, kiểm tra:

- Có biến domain rộng không cần thiết?
- Constraint quan trọng có được nối vào model?
- Có biến đối xứng tạo nhiều nghiệm tương đương?
- Variable ordering heuristic phù hợp?
- Constraint propagation có đủ mạnh?
- Có thể chia bài toán thành subproblem độc lập?

### 7.2. Constraint không được áp dụng

Một bug phổ biến là constraint được tạo nhưng không được thêm vào model hoặc bị gắn sai scope. Khi kết quả vi phạm quy tắc, kiểm tra model đã compile và constraint count, không chỉ source builder.

### 7.3. Unsat core và conflict explanation

Một số solver có thể cung cấp unsat core hoặc tập constraint liên quan đến mâu thuẫn. Đây là bằng chứng hữu ích nhưng không phải lúc nào cũng là tập mâu thuẫn nhỏ nhất.

Gắn mỗi constraint với ID và nguồn khai báo để giải thích được policy, file hoặc dòng nào tạo ra nó.

### 7.4. Solver trace có thể rất lớn

Không bật full trace ở production nếu không có sampling hoặc giới hạn. Thu thập counters tổng hợp trước, rồi bật trace chi tiết cho một model hoặc request cụ thể.

### 7.5. Nghiệm đầu tiên và nghiệm tối ưu

Một solver có thể tìm được nghiệm khả thi nhanh nhưng tiếp tục tối ưu rất lâu. Phân biệt:

- Time to first feasible solution.
- Time to prove optimality.
- Best objective so far.
- Lower/upper bound.
- Gap còn lại.
- Stop reason: optimal, feasible, timeout, cancelled hoặc infeasible.

Không nên diễn giải timeout như infeasible.

## 8. DSL: truy dấu từ source đến AST và execution plan

DSL có thể được biên dịch qua nhiều tầng:

~~~text
DSL source
    |
Lexer / Parser
    |
AST
    |
Name resolution / Type checking
    |
Logical plan
    |
Optimizer rewrites
    |
Physical plan
    |
Evaluator / Runtime
~~~

Khi kết quả sai hoặc thao tác bất ngờ xuất hiện, cần xác định lỗi nằm ở tầng nào.

### 8.1. Parse tree và AST

Nếu source:

~~~text
order.total > 100 and order.status == "PAID"
~~~

bị parse thành một cây khác với precedence mong muốn, lỗi nằm trước execution. Dùng AST pretty-printer để hiển thị cấu trúc đã parse.

### 8.2. Resolved symbols và types

Một tên có thể được resolve nhầm sang field cùng tên ở scope khác. In ra symbol ID, source span và inferred type để xác nhận compiler tham chiếu đúng binding.

### 8.3. Logical plan trước và sau rewrite

Lưu hoặc hiển thị logical plan trước optimizer và sau mỗi nhóm rewrite. Nếu filter bị mất hoặc join predicate thay đổi, có thể tìm rewrite gây ra vấn đề.

### 8.4. Physical plan và operator metrics

Với mỗi operator, thu thập:

- Input rows.
- Output rows.
- Invocation count.
- Processing time.
- Queue/wait time.
- Memory usage.
- Spill bytes.
- Retry count.
- Error count.
- Cancellation status.

Metric cần có cardinality label thấp; không dùng user ID, order ID hoặc raw expression làm label metric.

### 8.5. Source mapping

Mỗi AST node và plan operator nên giữ source span hoặc mapping về source declaration. Khi runtime báo operator tốn thời gian, người dùng có thể truy ngược đến biểu thức DSL tạo operator đó.

### 8.6. Function call trace

Function registry có thể ghi function ID, version, invocation count, duration và error class. Không ghi raw arguments nếu chúng có thể chứa PII hoặc secret.

Nếu function được đánh dấu pure, engine có thể cache hoặc reorder theo contract. Trace cần phân biệt cache hit, actual invocation và retry.

## 9. Desired state: quan sát reconciliation và drift

Trong desired-state system, người dùng khai báo trạng thái đích. Controller liên tục quan sát actual state và thực hiện hành động để đưa hệ thống về gần desired state.

~~~text
Desired state
      |
      v
Compare with actual state
      |
      v
Compute diff
      |
      v
Plan actions
      |
      v
Apply changes
      |
      v
Observe actual state again
      |
      +----> Reconcile until converged
~~~

Một controller có thể tạo hành động ngoài dự kiến nếu diff logic sai, defaulting khác nhau hoặc actual state thay đổi liên tục.

### 9.1. Desired state và actual state

Khi thấy resource được update lặp, hãy so sánh:

- Desired spec sau defaulting/admission.
- Actual object được đọc từ API.
- Status do controller ghi.
- Fields do controller khác quản lý.
- Resource version hoặc generation.
- Owner references và managed fields nếu có.

Nếu controller so sánh cả field volatile như timestamp hoặc field do hệ thống khác cập nhật, diff có thể luôn khác và gây reconcile loop.

### 9.2. Reconciliation loop

Reconcile nhiều lần không nhất thiết là lỗi; controller thường được thiết kế để retry và hội tụ. Vấn đề là khi cùng một diff không biến mất hoặc action tạo thêm thay đổi khiến controller tự kích hoạt mãi.

Theo dõi:

- Reconcile count per resource.
- Last successful reconcile.
- Retry/backoff.
- Error class.
- Diff size.
- API write count.
- Generation observed vs current.
- Condition transitions.
- Queue depth.

### 9.3. Phân biệt retry hợp lệ với vòng lặp

Retry do API tạm thời unavailable có thể hợp lệ. Reconcile lặp vì controller tự ghi một field không ổn định rồi so sánh field đó có thể là bug.

Dùng diff explain để cho biết chính xác field nào khiến resource được xem là khác desired state.

### 9.4. Tránh ghi field không thuộc quyền sở hữu

Nếu nhiều controller hoặc operator cùng quản lý một object, cần xác định field ownership. Controller không nên overwrite field do người dùng hoặc controller khác sở hữu nếu contract không cho phép.

### 9.5. Idempotent reconciliation

Action reconcile nên an toàn khi chạy lại. Thay vì tạo resource mới mỗi lần, controller nên xác định resource theo stable identity, so sánh và patch phần khác biệt. External effects như gửi notification vẫn cần deduplication riêng.

## 10. Observability: logs, metrics và traces

Ba loại telemetry bổ sung cho nhau:

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Logs | Điều gì đã xảy ra? | Query timeout, retry, type error |
| Metrics | Xảy ra bao nhiêu và thay đổi ra sao? | p95 latency, rows scanned, retry count |
| Traces | Một request đi qua những thành phần nào? | API → query → broker → consumer → DB |

### 10.1. Structured logs

Log có cấu trúc giúp lọc và tổng hợp:

~~~json
{
  "timestamp": "2026-12-09T10:15:30Z",
  "level": "WARN",
  "service": "order-query",
  "operation": "loadRecentOrders",
  "trace_id": "trace-abc",
  "plan_hash": "plan-42",
  "duration_ms": 840,
  "rows_read": 250000,
  "rows_returned": 20,
  "reason": "high_scan_volume"
}
~~~

Ví dụ này minh họa schema, không phải định dạng bắt buộc. Không log raw SQL parameters, access tokens hoặc dữ liệu khách hàng nếu không cần thiết.

### 10.2. Metrics

Metric hữu ích:

- Request rate.
- Error rate.
- Latency p50/p95/p99.
- Rows read/returned.
- Cache hit/miss.
- Buffer reads.
- Sort/hash spill.
- Stream records in/out.
- Consumer lag.
- Retry count.
- Checkpoint duration/failure.
- Solver branches/conflicts.
- Reconcile count.
- External API call count.

Chọn metric theo câu hỏi điều tra. Tránh tạo metric cho mọi ID duy nhất vì high cardinality có thể làm hệ thống monitoring tốn tài nguyên.

### 10.3. Distributed tracing

Một trace có thể nối các span:

~~~text
HTTP request
  |
  +-- Build query
  |
  +-- Database execution
  |
  +-- Publish event
        |
        +-- Consume event
              |
              +-- Update projection
              |
              +-- Call external API
~~~

Trace giúp phát hiện thời gian nằm ở database, queue wait, consumer processing hay external service.

Không phải mọi message trace đều được nối tự động. Cần propagate trace context qua headers hoặc metadata và giữ correlation ID khi retry.

### 10.4. Sampling

Trace đầy đủ mọi request có thể tốn chi phí. Có thể dùng head sampling, tail sampling hoặc tăng sampling có điều kiện cho lỗi/latency cao.

Cần bảo đảm các trace quan trọng không bị mất vì sampling quá sớm. Với một số hệ thống, tail sampling có thể giữ trace chậm hoặc lỗi sau khi đã quan sát đủ span.

### 10.5. Correlation ID và identity

Một request có thể sinh nhiều event và nhiều retry. Nên phân biệt:

- Trace ID: một execution/request trace.
- Correlation ID: nhóm các hoạt động thuộc một nghiệp vụ.
- Event ID: định danh logical event.
- Attempt ID: một lần thử.
- Aggregate ID/version: entity và thứ tự thay đổi.
- Plan/policy version: phiên bản đặc tả được thực thi.

Không dùng một ID cho mọi mục đích. Trace ID có thể đổi qua retry, còn event ID cần giữ ổn định để deduplicate.

## 11. Kết hợp plan và telemetry để nhận diện hành vi bất ngờ

Một quy trình thực tế:

1. Xác định request hoặc workload có vấn đề.
2. Thu thập source/policy version và input context an toàn.
3. Lấy logical plan và physical plan.
4. Thu thập actual metrics và trace.
5. So sánh estimate với actual.
6. Tìm operator đầu tiên có sai lệch.
7. Xác định side effect hoặc I/O phát sinh.
8. Kiểm tra retry, concurrency và state.
9. Tạo reproduction nhỏ.
10. Thay đổi một giả định hoặc cấu hình có kiểm soát.
11. Đo lại và xác nhận semantics không đổi.

### 11.1. Ví dụ: query trả 20 hàng nhưng đọc 250.000 hàng

Plan có thể cho thấy index scan theo customer_id nhưng status filter được áp dụng sau khi đọc nhiều row. Kiểm tra composite index, selectivity, statistics và projection.

Đừng chỉ nhìn 20 hàng kết quả. Rows returned thấp không có nghĩa rows examined thấp.

### 11.2. Ví dụ: Stream callback chạy nhiều lần

Kiểm tra:

- Có bao nhiêu terminal operations?
- Source có được tạo lại không?
- Có collect rồi stream lần nữa không?
- Có parallel stream không?
- Có retry ở tầng gọi pipeline?
- Callback nằm trong operation short-circuit?

Đặt counter trong test để xác nhận số lần gọi. Đừng dựa vào log side effect trong production làm bằng chứng tuyệt đối.

### 11.3. Ví dụ: controller update resource liên tục

Lấy desired/actual diff ở mỗi reconcile. Nếu chỉ khác một timestamp hoặc field do admission webhook thay đổi, sửa ownership/normalization hoặc so sánh semantic fields. Không thêm sleep để che vòng lặp.

### 11.4. Ví dụ: solver chậm nhưng vẫn tìm nghiệm

Xem time to first solution và time to optimality. Nếu solver tìm nghiệm khả thi nhanh rồi dành phần lớn thời gian chứng minh tối ưu, cần điều chỉnh stopping criteria hoặc objective/bounds nếu nghiệp vụ cho phép.

## 12. Phân tích side effect phát sinh ngoài dự kiến

Một đặc tả khai báo thường khiến người đọc tập trung vào kết quả cuối. Nhưng engine hoặc function có thể tạo tác dụng phụ quan sát được.

Các side effects thường gặp:

- Đọc database hoặc file.
- Gọi network/API.
- Ghi log/audit.
- Gửi notification.
- Cập nhật cache.
- Ghi resource.
- Commit offset.
- Tạo transaction.
- Retry request.
- Trigger controller khác.

### 12.1. Phân biệt evaluation với execution action

Một expression như:

~~~text
customer.isEligible and order.total > threshold
~~~

nên trả một giá trị. Nó không nên âm thầm charge card hoặc gửi email.

Action nên nằm ở bước workflow/command có contract riêng về retry, timeout, idempotency và authorization.

### 12.2. Function purity

Function thuần cùng input cho cùng output và không tạo side effect. Nếu function đọc clock, random, environment hoặc remote state thì kết quả phụ thuộc context ngoài.

Khai báo purity sai có thể khiến optimizer cache, bỏ hoặc reorder function và làm hành vi sai.

### 12.3. Đếm effect ở ranh giới phù hợp

Để xác định số lần gọi API hoặc ghi database, instrument tại adapter/client boundary. Đừng chỉ đếm số lần evaluator gặp CallExpr, vì cache, retry hoặc wrapper có thể làm số external calls khác số logical evaluations.

### 12.4. Retry phải có attempt identity

Log logical operation ID cùng attempt number. Khi điều tra duplicate, cần biết:

- Cùng event được giao lại?
- Client retry sau timeout?
- Broker redelivery?
- Runtime replay từ checkpoint?
- Controller retry reconcile?
- Người dùng gửi request hai lần?

Mỗi nguyên nhân cần cách xử lý khác nhau.

## 13. Reproducibility và snapshot khi debug

Kết quả khai báo có thể phụ thuộc vào input data, schema, reference data, clock, locale, optimizer version hoặc runtime settings.

Để tái hiện một lỗi, cần lưu đủ ngữ cảnh:

- Source hoặc policy version.
- Schema/type version.
- Engine/compiler version.
- Input snapshot hoặc dataset fixture.
- Function registry version.
- Timezone và evaluation time.
- Runtime configuration.
- Plan hash.
- Relevant feature flags.
- Seed nếu có randomized heuristic.

Không nhất thiết lưu toàn bộ dữ liệu production. Có thể tạo fixture đã redaction nhưng vẫn giữ phân bố, nullability, cardinality và quan hệ cần thiết để tái hiện.

### 13.1. Deterministic replay

Replay chỉ tái lập kết quả khi các dependency ảnh hưởng semantics được cố định. Nếu function đọc bảng giá hiện tại hoặc current time, cùng event có thể cho kết quả khác.

Hãy đưa thời gian và reference data vào context có version, hoặc lưu snapshot cần thiết.

### 13.2. Plan reproducibility

Optimizer có thể chọn plan khác khi statistics, parameter hoặc version thay đổi. Để so sánh, ghi lại plan cùng environment. Không ép cố định plan lâu dài chỉ vì một benchmark ngắn nếu dữ liệu và workload đã thay đổi.

### 13.3. Redaction và quyền riêng tư

Input snapshot và trace có thể chứa PII, token hoặc business secrets. Cần:

- Mask field nhạy cảm.
- Giới hạn quyền truy cập.
- Đặt retention.
- Audit việc đọc diagnostic artifacts.
- Không log credential hoặc full payload tùy tiện.
- Dùng synthetic fixture khi có thể.

## 14. Debugging DSL và compiler pipeline

Khi DSL cho kết quả sai, hãy chia lỗi theo giai đoạn.

| Giai đoạn | Câu hỏi | Artifact cần xem |
|---|---|---|
| Parse | Source được hiểu thành cấu trúc nào? | Tokens, AST |
| Resolve | Tên được gắn vào symbol nào? | Symbol table |
| Type check | Kiểu nào được suy luận? | Typed AST, diagnostics |
| Lowering | DSL được chuyển thành logical operator nào? | Logical plan |
| Optimization | Rewrite nào đã xảy ra? | Plan before/after |
| Physical planning | Chọn algorithm nào? | Physical plan |
| Runtime | Operator thực hiện bao nhiêu công việc? | Metrics, trace |
| Sink/effect | Đã ghi/gọi bao nhiêu lần? | Adapter logs, idempotency store |

### 14.1. AST diff

Nếu cùng source tạo AST khác giữa hai compiler version, kiểm tra grammar, precedence, reserved words và parser settings.

### 14.2. Typed AST

Nếu field cùng tên được resolve sai, kiểm tra scope, namespace, schema version và symbol binding. Diagnostic nên chỉ ra source span và inferred type.

### 14.3. Plan rewrite trace

Mỗi rewrite có thể ghi rule ID, input plan hash và output plan hash. Khi plan sai, có thể tắt từng rule trong môi trường test để xác định phép biến đổi gây lỗi.

Không nên bật verbose optimizer trace trên toàn production nếu nó tạo quá nhiều dữ liệu hoặc lộ query.

### 14.4. Differential execution

Nếu có interpreter tham chiếu và optimized engine, chạy cùng AST/context qua cả hai rồi so sánh value, error và effect trace theo semantics. Đây là cách phát hiện optimizer làm đổi kết quả.

## 15. Observability cho stream runtime

Stream processing cần quan sát cả throughput, lag, state và recovery.

Các metric hữu ích:

- Records in/out per operator.
- Consumer lag.
- Watermark lag.
- Event-time latency.
- Processing-time latency.
- Backpressure duration.
- Checkpoint duration và failure.
- State size.
- RocksDB/local state read-write nếu có.
- Restart/recovery count.
- Retry/DLQ count.
- Duplicate event count.
- Sink commit latency.

### 15.1. Backpressure

Nếu downstream operator hoặc sink chậm, upstream có thể bị backpressure. Throughput tổng thể giảm dù source vẫn có dữ liệu.

Xác định operator nào là bottleneck bằng per-operator metrics và trace. Có thể do sink I/O, serialization, hot key, state access hoặc external API rate limit.

### 15.2. Hot key và partition skew

Một key có volume lớn có thể dồn vào một partition hoặc worker. Tổng CPU cluster có thể thấp nhưng một worker gần 100%.

Theo dõi records per partition, bytes, state size và processing latency. Cần cân nhắc key design, salting hoặc hai-stage aggregation nếu semantics cho phép.

### 15.3. Checkpoint chậm

Checkpoint duration có thể tăng do state lớn, storage chậm, barrier alignment hoặc backpressure. Phân biệt checkpoint timeout với processing error; tăng interval không giải quyết mọi nguyên nhân.

### 15.4. Watermark đứng yên

Một partition không có event mới hoặc event timestamp lệch có thể giữ watermark không tiến. Window không đóng và state tiếp tục tăng.

Theo dõi watermark theo source/partition và kiểm tra idle partition policy, timestamp extraction và clock skew.

## 16. Quan sát tác động của optimizer mà không phá semantics

Khi muốn hiểu optimizer, hãy so sánh plan hoặc chạy query trên fixture có kiểm soát.

Có thể quan sát:

- Filter pushdown.
- Projection pruning.
- Join reorder.
- Constant folding.
- Common subexpression elimination.
- Index selection.
- Parallelism.
- Materialization.
- Cache hit.

Không nên thêm side effect vào expression chỉ để xem optimizer có gọi nó không. Một expression có side effect có thể làm phép biến đổi mất tính tương đương.

Dùng explain output, operator metrics, function invocation counters trong test hoặc trace instrumentation ở boundary.

### 16.1. Tắt optimizer để điều tra

Một số engine cho phép disable một nhóm rewrite hoặc chạy interpreter tham chiếu. Dùng trong môi trường test để khoanh vùng. Không mặc định plan không tối ưu là baseline đúng cho production; mục tiêu là xác minh semantics.

### 16.2. Optimizer trace có thể tiết lộ dữ liệu

Query text, literal, schema và policy có thể nhạy cảm. Bảo vệ plan artifacts như dữ liệu vận hành, không đăng toàn bộ vào issue công khai.

## 17. Một case study: truy vấn dashboard bất ngờ chậm

Giả sử dashboard hiển thị 20 đơn mới nhất của khách hàng. Sau một lần deploy, p95 tăng từ 120 ms lên 2,4 giây.

### 17.1. Quan sát triệu chứng

Metrics cho thấy:

- Request rate gần như không đổi.
- Rows returned vẫn khoảng 20.
- Rows read tăng mạnh.
- Buffer reads tăng.
- Database CPU tăng.
- Không có lỗi application.

### 17.2. So sánh plan

Plan trước deploy:

~~~text
Limit
  Index Scan using customer_status_created_idx
    Index condition: customer_id = ?
    Filter: status = 'PAID'
~~~

Plan sau deploy:

~~~text
Limit
  Sort
    Bitmap Heap Scan
      Bitmap Index Scan
        Index condition: customer_id = ?
      Filter: status = 'PAID'
~~~

Plan mới đọc nhiều hàng rồi sort trước khi trả 20 hàng.

### 17.3. Điều tra nguyên nhân

Kiểm tra cho thấy status distribution thay đổi và statistics không phản ánh tương quan giữa customer_id và status. Optimizer ước lượng nhiều hàng phù hợp hơn thực tế, rồi chọn access path khác.

### 17.4. Xác nhận

- Refresh statistics trong môi trường thử nghiệm.
- Chạy lại EXPLAIN ANALYZE với tham số đại diện.
- So sánh estimated/actual rows.
- Đo p95 và buffer reads.
- Kiểm tra write cost nếu thêm composite index.

### 17.5. Kết luận

Không kết luận chỉ từ việc plan đổi. Cần xác nhận plan mới là nguyên nhân bằng actual metrics và benchmark. Nếu thêm index, phải đánh giá cả storage và write throughput.

## 18. Một case study: DSL phát sinh API call ngoài dự kiến

Policy:

~~~text
allow when
    customer.active
    and riskService.score(customer.id) < 30
~~~

Người viết kỳ vọng riskService chỉ được gọi khi customer.active là true.

### 18.1. Kiểm tra semantics

Nếu AND có short-circuit trái sang phải, vế phải không được evaluate khi customer.active là false. Nhưng nếu optimizer reorder predicate hoặc evaluator dùng eager evaluation, số lần gọi có thể khác.

### 18.2. Quan sát function registry

Đếm:

- Logical expression evaluations.
- Cache hits.
- Actual riskService invocations.
- Retries.
- Timeout.
- Calls per policy version.

Nếu function được đánh dấu pure nhưng thực tế gọi remote API có rate limit hoặc audit effect, contract purity sai.

### 18.3. Sửa thiết kế

Tách remote lookup thành bước lấy snapshot có timeout và caching policy rõ. DSL chỉ đọc riskScore từ context. Nếu buộc phải gọi capability ngoài, đánh dấu effect, cấm optimizer reorder và định nghĩa retry/idempotency.

### 18.4. Kiểm thử

Test các trường hợp active true/false, timeout, cache hit, retry và lỗi. Xác nhận số external calls phù hợp contract, không chỉ kết quả Boolean.

## 19. Một case study: desired-state controller không hội tụ

Manifest yêu cầu replicas = 3, nhưng controller liên tục update deployment.

### 19.1. So sánh diff

Mỗi lần reconcile, desired và actual chỉ khác field annotation lastCheckedAt. Controller ghi timestamp mới, sau đó lần reconcile tiếp theo lại thấy khác.

### 19.2. Xác định field ownership

Nếu timestamp là status/observation metadata, không nên đưa nó vào equality comparison của spec. Nếu field do webhook hoặc controller khác quản lý, cần tôn trọng ownership.

### 19.3. Quan sát vòng lặp

Metrics cho thấy reconcile count cao, API writes cao nhưng generation không đổi. Logs có cùng diff path.

### 19.4. Sửa và xác minh

Chuẩn hóa comparison để bỏ qua field volatile hoặc chuyển metadata sang status phù hợp. Sau sửa, kiểm tra:

- Reconcile count giảm.
- API write count giảm.
- Desired/actual spec hội tụ.
- Controller vẫn phát hiện drift thật.
- Retry khi API lỗi vẫn hoạt động.

## 20. Checklist điều tra thao tác ngoài dự kiến

- [ ] Xác định triệu chứng bằng một metric hoặc output cụ thể.
- [ ] Ghi source, schema, policy và engine version.
- [ ] Lấy logical plan và physical plan.
- [ ] Thu thập actual rows, loops, bytes, duration và errors.
- [ ] Tìm node đầu tiên có sai lệch estimate/actual.
- [ ] Kiểm tra full scan, repeated lookup, join explosion, sort/hash spill.
- [ ] Kiểm tra Stream terminal operations, lazy evaluation và traversal count.
- [ ] Kiểm tra solver branches, conflicts, propagation và stop reason.
- [ ] Kiểm tra DSL AST, symbol binding, rewrite trace và function calls.
- [ ] Kiểm tra desired/actual diff, field ownership và reconcile loop.
- [ ] Correlate logs, metrics và traces bằng ID phù hợp.
- [ ] Phân biệt logical retry với actual external invocation.
- [ ] Kiểm tra side effect, transaction và idempotency.
- [ ] Tạo reproduction với input snapshot đã redaction.
- [ ] Đo lại sau thay đổi trên workload đại diện.
- [ ] Xác nhận kết quả và observable effects vẫn đúng semantics.

## 21. Quy trình debugging có thể lặp lại

1. **Mô tả điều bất ngờ.** Nêu expected behavior và observed behavior.
2. **Giới hạn phạm vi.** Một query, policy, partition, request hoặc resource.
3. **Thu thập phiên bản.** Source, schema, engine, config và plan version.
4. **Kiểm tra đặc tả.** Predicate, null, ordering, cardinality và side effects.
5. **Xem plan logic.** Xác nhận engine hiểu đúng yêu cầu.
6. **Xem plan vật lý.** Tìm access path và thuật toán có thể gây chi phí.
7. **Đối chiếu telemetry.** Rows, calls, retries, latency, memory, I/O.
8. **Truy nguyên nguồn.** Source span, operator ID, trace span hoặc resource diff.
9. **Tạo fixture tái hiện.** Giữ phân bố và quan hệ dữ liệu cần thiết.
10. **Thay đổi một yếu tố.** Một index, rewrite, config hoặc heuristic.
11. **Đo lại.** Cùng workload và tham số đại diện.
12. **Kiểm tra semantics.** Kết quả, error, ordering và side effects.
13. **Ghi nhận baseline.** Lưu plan/metrics phù hợp để phát hiện regression.

## 22. Nguyên tắc ghi nhớ

Đặc tả khai báo nói engine cần đạt kết quả gì. Logical plan cho biết các phép toán được tổ chức ra sao; physical plan cho biết engine chọn thuật toán và đường truy cập nào; runtime telemetry cho biết dữ liệu và tác dụng phụ thực sự đã đi qua hệ thống thế nào.

Để nhận diện thao tác phát sinh ngoài dự kiến, hãy kết hợp execution plan với actual metrics, logs và traces. SQL cần actual rows, loops, buffers và spill; Java Stream cần hiểu lazy/short-circuit và số lần traverse; solver cần search statistics và conflict explanation; DSL cần trace từ source qua AST, rewrite tới operator; desired-state controller cần diff, ownership và reconcile metrics.

**Không suy ra hành vi runtime chỉ từ source hoặc plan dự kiến.** Hãy đo ở boundary thực thi, truy ngược operator về đặc tả gốc, giữ context đủ để tái hiện và xác nhận mọi thay đổi vẫn bảo toàn semantics cùng các side effects được phép.
