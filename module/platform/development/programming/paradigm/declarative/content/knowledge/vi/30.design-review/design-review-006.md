# Đánh giá quyền tối ưu hóa và phần kiểm soát đã giao cho bộ thực thi

Trong lập trình khai báo, người viết mô tả kết quả, quy tắc hoặc trạng thái mong muốn; engine quyết định nhiều bước thực hiện ở phía sau. Query optimizer có thể đổi join order, Java runtime có thể chia pipeline thành nhiều task, constraint solver có thể chọn heuristic tìm kiếm, DSL engine có thể rewrite biểu thức, còn desired-state controller có thể retry và reconcile tài nguyên.

Sự ủy quyền đó tạo ra tính linh hoạt và hiệu năng, nhưng cũng đặt ra câu hỏi thiết kế: engine được tự quyết đến đâu, và những giới hạn nào phải do đặc tả hoặc hệ thống bên ngoài giữ lại? Nếu giao quá ít quyền, engine khó tối ưu. Nếu giao quá nhiều quyền, một rewrite hoặc retry có thể làm thay đổi semantics, vượt quyền truy cập, tiêu thụ tài nguyên không giới hạn hoặc tạo side effect ngoài dự kiến.

Đánh giá thiết kế cần tách ba lớp. Đặc tả sở hữu ý nghĩa và bất biến nghiệp vụ. Optimizer được tự do chọn cách thực hiện tương đương miễn là bảo toàn ý nghĩa đó. Executor thực hiện kế hoạch trong các giới hạn vận hành, bảo mật và tài nguyên đã được cấp. Ranh giới này áp dụng cho SQL, Java Stream, logic/constraint, DSL và cấu hình desired state.

## 1. Vì sao cần xem xét quyền của optimizer và executor?

Một câu khai báo ngắn có thể tạo ra chuỗi hoạt động phức tạp:

- SQL query có thể được rewrite, reorder, pushdown, parallelize và materialize.
- Java Stream có thể thực thi lazy, chia task hoặc đổi cách kết hợp kết quả.
- Constraint solver có thể đổi thứ tự biến, heuristic và chiến lược tìm kiếm.
- DSL compiler có thể inline function, fold constant hoặc loại biểu thức không cần thiết.
- Desired-state controller có thể retry, tạo resource, cập nhật field hoặc xóa tài nguyên dư.

Những quyết định này không cùng loại. Chọn hash join thay nested-loop join thường là lựa chọn vật lý. Bỏ qua row-level security predicate là thay đổi quyền truy cập. Chia một phép tính thuần thành nhiều task có thể an toàn; chạy một function có side effect nhiều lần có thể không an toàn.

Một design review tốt phải nhận diện quyết định nào:

1. Thuộc về tác giả đặc tả hoặc owner nghiệp vụ.
2. Được optimizer tự quyết trong phạm vi tương đương.
3. Được executor quyết định khi runtime nhưng phải tuân theo budget.
4. Cần policy hoặc approval bên ngoài.
5. Không được tự động thay đổi vì có thể gây side effect hoặc mất dữ liệu.

## 2. Phân biệt đặc tả, optimizer và executor

Ba thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Đặc tả | Nêu kết quả, điều kiện, bất biến và giới hạn nghiệp vụ | Chỉ đọc đơn PAID của tenant hiện tại |
| Optimizer/planner | Chọn cách thực hiện tương đương với đặc tả | Đổi join order, chọn index scan |
| Executor/runtime | Thực thi plan và kiểm soát tài nguyên, lỗi, quyền | Cấp memory, chạy task, cancel khi timeout |

### Đặc tả giữ quyền quyết định semantics

Đặc tả phải xác định rõ:

- Dữ liệu nào thuộc phạm vi xử lý.
- Điều kiện lọc và quan hệ join.
- Cách hiểu null, duplicate, thứ tự và aggregate.
- Quy tắc làm tròn, overflow và precision khi có liên quan.
- Invariant và constraint nghiệp vụ.
- Những side effect được phép.
- Điều kiện thành công và trạng thái lỗi cần phân biệt.

Nếu các yếu tố này không rõ, optimizer không thể biết phép rewrite nào là tương đương.

### Optimizer có quyền lựa chọn phương tiện

Optimizer có thể chọn:

- Logical rewrite tương đương.
- Physical operator.
- Join order và join algorithm.
- Index, partition hoặc data access path.
- Vectorization, fusion và parallelism.
- Materialization hoặc streaming.
- Thứ tự đánh giá biểu thức thuần khi semantics cho phép.
- Heuristic và search strategy trong solver.

Quyền này luôn có điều kiện: lựa chọn phải nằm trong tập kế hoạch được phép và không phá vỡ contract.

### Executor có quyền điều phối thực thi

Executor có thể:

- Cấp phát và thu hồi tài nguyên.
- Lập lịch task và điều chỉnh concurrency trong budget.
- Retry thao tác được xác định là an toàn.
- Hủy công việc khi deadline hoặc quota bị vượt.
- Chọn batch size hoặc mức parallelism runtime.
- Báo lỗi và phát telemetry.

Executor không được tự ý nới quyền truy cập, bỏ validation hoặc biến một thao tác không idempotent thành retry vô điều kiện.

## 3. Semantic contract là ranh giới của mọi tối ưu hóa

Optimizer chỉ có thể được đánh giá khi biết contract mà nó phải bảo toàn. Contract có thể gồm:

- Tập kết quả và multiplicity của record.
- Quy tắc null và unknown.
- Thứ tự có cam kết hay không.
- Precision và rounding.
- Exception và error behavior.
- Tính thuần hoặc side effect của function.
- Transaction/isolation boundary.
- Security predicate và tenant scope.
- Invariant của desired state.

Ví dụ SQL:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Optimizer có thể đổi thứ tự scan, filter và aggregate nếu kết quả vẫn đúng theo SQL semantics. Nó không thể tự thêm DISTINCT nếu duplicates là các giao dịch riêng, cũng không thể bỏ điều kiện status vì cho rằng kết quả gần tương tự.

### Tương đương không chỉ là cùng một vài kết quả mẫu

Hai plan cần tương đương trên toàn bộ miền input mà contract cho phép. Test một dataset nhỏ chỉ cung cấp bằng chứng, không phải chứng minh tổng quát.

Với các hệ thống có semantics phức tạp, cần kết hợp:

- Quy tắc rewrite đã được chứng minh hoặc kiểm tra.
- Differential testing trên nhiều input.
- Property/metamorphic tests.
- Kiểm thử edge cases.
- Contract test với backend thật.

## 4. Phân loại quyền optimizer

Có thể phân chia quyền tối ưu hóa thành các lớp:

| Lớp | Ví dụ | Rủi ro nếu sai |
|---|---|---|
| Biến đổi biểu thức | Constant folding, simplify predicate | Sai giá trị hoặc exception |
| Tái cấu trúc logic | Predicate pushdown, join reorder | Thay đổi null/duplicate semantics |
| Chọn physical operator | Hash join, sort-merge join | Hiệu năng, memory, spill |
| Điều phối | Parallelism, task placement | Race, ordering, resource contention |
| Thích nghi runtime | Adaptive plan, dynamic batch | Khó tái lập, plan instability |
| Side-effect execution | Retry, write batching, reconcile | Duplicate write hoặc mất dữ liệu |

Mỗi lớp cần contract và guardrail riêng. Không nên dùng một cấu hình chung để quyết định tất cả.

## 5. Biến đổi logic và biến đổi vật lý

Logical plan mô tả quan hệ và phép toán cần thực hiện. Physical plan mô tả operator cụ thể và cách truy cập dữ liệu.

Ví dụ logical plan:

~~~text
Scan orders
  -> Filter status = PAID
  -> Group by customer_id
  -> Sum total
~~~

Một physical plan có thể dùng index scan, hash aggregate và parallel workers; plan khác có thể dùng sequential scan và sort aggregate. Nếu cùng giữ kết quả, optimizer được quyền chọn giữa chúng theo cost model.

### Logical rewrite

Các rewrite thường gặp:

- Constant folding.
- Predicate simplification.
- Projection pruning.
- Predicate pushdown.
- Join reordering.
- Subquery decorrelation.
- Common subexpression elimination.
- Aggregate pushdown.

Rewrite logic phải bảo toàn semantics, bao gồm null, duplicate, overflow và exception behavior.

### Physical choice

Các lựa chọn vật lý:

- Index scan hay table scan.
- Nested-loop, hash hay merge join.
- Sort aggregate hay hash aggregate.
- Row execution hay vectorized execution.
- Streaming hay materialization.
- Single worker hay parallel workers.

Lựa chọn vật lý thường không thay contract kết quả, nhưng có thể thay latency, memory, I/O, network và thứ tự quan sát được nếu contract không quy định rõ.

## 6. Quyền của SQL query optimizer

SQL là ví dụ điển hình của khai báo: người viết nêu quan hệ kết quả, còn database chọn plan.

### Quyền thường được giao

- Reorder inner joins khi phép biến đổi hợp lệ.
- Push filter gần source.
- Chỉ đọc các cột cần thiết.
- Chọn index hoặc partition pruning.
- Dùng hash, merge hoặc nested-loop join.
- Chọn parallel scan/aggregate.
- Dùng materialized view khi tính tương đương được bảo đảm.
- Tái sử dụng plan hoặc điều chỉnh plan theo thống kê.

### Quyền không được giao

- Bỏ predicate nghiệp vụ.
- Bỏ row-level security hoặc tenant scope.
- Tự thay đổi transaction isolation.
- Loại duplicate nếu query không yêu cầu.
- Thay đổi precision/rounding ngoài contract.
- Ghi dữ liệu vào sink không được chỉ định.
- Gọi function có side effect ngoài quyền.

### Join reorder và điều kiện tương đương

Với inner join trên điều kiện phù hợp, đổi thứ tự join thường có thể giữ kết quả. Nhưng outer join, lateral join, volatile function hoặc predicate có thể ném exception khiến rewrite phức tạp hơn.

Ví dụ:

~~~sql
SELECT a.id, b.value
FROM a
LEFT JOIN b ON b.a_id = a.id
WHERE b.active = TRUE;
~~~

Điều kiện WHERE trên bảng b loại các row có b không match, nên query có thể có semantics gần inner join. Nhưng nếu chuyển predicate vào ON, kết quả có thể khác. Optimizer chỉ được rewrite khi chứng minh tương đương theo SQL semantics và dialect.

### Predicate pushdown

Đẩy filter xuống gần source có thể giảm dữ liệu đọc và shuffle. Nhưng cần xem:

- Predicate có thể pushdown chính xác tới connector không?
- Source có dùng collation/timezone khác không?
- Cast hoặc function có làm thay đổi semantics?
- Row-level policy có được giữ?
- Pushdown có làm lộ literal nhạy cảm trong remote log?

Nếu connector không hỗ trợ semantics tương đương, engine cần giữ phần filter ở nơi có thể thực hiện đúng.

## 7. Quyền của Java Stream và runtime

Java Stream mô tả pipeline, còn runtime quyết định khi nào và trên thread nào các stage được thực hiện.

~~~java
long total = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .mapToLong(Order::total)
    .sum();
~~~

Runtime có thể thực hiện lazy evaluation và kết hợp các stage. Khi chuyển sang parallel stream, runtime có thể chia nguồn thành nhiều phần và combine kết quả.

### Quyền tối ưu hóa hợp lệ

- Không tạo intermediate collection nếu không cần.
- Kết hợp map/filter thành pipeline.
- Chia source thành spliterator partitions.
- Chọn cách combine theo collector contract.
- Bỏ qua một số stage trong trường hợp terminal operation không cần đánh giá chúng, theo Stream specification.

### Giới hạn do semantics

- Encounter order có ý nghĩa khi dùng findFirst hoặc collector có thứ tự.
- Stateful operation như sorted và distinct cần giữ contract.
- reduce song song cần identity/associativity đúng.
- Lambda có side effect khiến thứ tự và số lần gọi trở nên quan trọng.
- Function có thể ném exception.
- Shared mutable state có thể gây race.

Không dựa vào số lần lambda được gọi hoặc thứ tự chạy để tạo business side effect. Nếu cần thực hiện một hành động cho mỗi record, hãy dùng API có semantics rõ cho side effect và kiểm soát concurrency/retry.

### Parallelism là quyền có giới hạn

Parallel stream không đồng nghĩa luôn nhanh hơn. Runtime cần cân nhắc kích thước source, cost per element, splitting quality, common ForkJoinPool và contention. Ứng dụng có thể cần giới hạn executor hoặc dùng một execution model khác khi workload phải có resource isolation.

## 8. Quyền của logic engine và constraint solver

Trong logic programming và constraint solving, engine có thể quyết định thứ tự suy luận và tìm kiếm.

### Solver có thể tự chọn

- Variable ordering.
- Value ordering.
- Branching heuristic.
- Constraint propagation strategy.
- Restart policy.
- Search parallelism.
- Cache/memoization.
- Cutoff và search budget trong phạm vi được giao.

### Contract cần giữ

- SAT phải đi kèm assignment thỏa mọi constraint.
- UNSAT phải biểu thị không tồn tại nghiệm trong model đã xác định.
- UNKNOWN/timeout phải được phân biệt với UNSAT.
- Model và domain không được âm thầm thay đổi.
- Solver không được bỏ constraint chỉ để tìm nghiệm nhanh hơn.

### Heuristic không phải semantics

Thay heuristic có thể làm solver tìm được nghiệm khác hoặc tìm nhanh/chậm hơn. Nếu contract chỉ yêu cầu một nghiệm hợp lệ, nghiệm khác vẫn có thể đúng. Nếu ứng dụng yêu cầu nghiệm tối ưu theo objective, solver cần bảo đảm objective và optimality status.

### Quyền dừng tìm kiếm

Timeout, memory limit và cancellation là control của executor. Khi dừng vì budget, kết quả thường phải là UNKNOWN hoặc status tương đương, kèm thông tin budget exhausted. Không báo UNSAT nếu solver chưa chứng minh được.

## 9. Quyền tối ưu hóa trong DSL compiler

DSL thường có parser, type checker, semantic analyzer, optimizer và runtime.

Optimizer có thể:

- Constant fold.
- Inline pure function.
- Loại dead expression.
- Simplify predicate.
- Fuse operator.
- Reorder independent expression.
- Push computation xuống query engine.

### Pure và impure function

Pure function luôn trả cùng kết quả với cùng input và không tạo side effect. Optimizer có thể dễ dàng inline, memoize hoặc loại lời gọi dư.

Impure function có thể đọc clock, random, environment, database hoặc gửi request. Không được giả định có thể reorder, duplicate hoặc eliminate lời gọi đó.

DSL nên phân loại function theo effect/capability, thay vì chỉ dựa vào tên hoặc lời hứa của tác giả.

### Static type và effect checking

Type system có thể kiểm tra kiểu dữ liệu; effect system có thể biểu diễn một biểu thức có khả năng đọc, ghi, network hoặc quản trị. Effect annotation giúp optimizer và reviewer biết quyền nào cần thiết.

Ví dụ minh họa:

~~~text
pure normalize(value: String) -> String
read orders(scope: Tenant) -> Stream<Order>
write save(result: Report) -> Effect<Write>
admin createIndex(target: Table) -> Effect<Admin>
~~~

Đây là notation minh họa, không phải cú pháp của một DSL cụ thể.

## 10. Desired-state controller: quyền reconcile và giới hạn hành động

Desired-state controller được giao quyền quan sát trạng thái hiện tại và tạo hành động để hội tụ tới trạng thái mong muốn.

Controller có thể:

- Retry thao tác tạm thời thất bại.
- Bỏ qua update nếu resource đã đúng.
- Chọn batch và concurrency.
- Tính diff và patch các field được sở hữu.
- Sắp xếp dependency theo thứ tự an toàn.
- Backoff khi API throttling.

Controller không được tự ý:

- Xóa resource ngoài ownership scope.
- Thay đổi field do controller khác sở hữu.
- Mở rộng namespace hoặc tenant scope.
- Bỏ security policy để reconcile thành công.
- Lặp lại thao tác không idempotent mà không có deduplication.
- Diễn giải desired field missing như explicit delete nếu contract không quy định.

### Reconcile là vòng lặp có quyền hạn

~~~mermaid
flowchart TD
    A[Desired specification] --> B[Resolve identity and scope]
    B --> C[Read observed state]
    C --> D[Compute diff and plan]
    D --> E[Authorize each action]
    E -->|Allowed| F[Apply bounded changes]
    E -->|Denied| X[Report blocked state]
    F --> G[Observe result]
    G --> H{Converged?}
    H -->|Yes| I[Ready]
    H -->|No| J[Retry with policy and budget]
    J --> C
~~~

Mỗi vòng reconcile cần có giới hạn retry, deadline và quyền action cụ thể. Vòng lặp vô hạn có thể gây API storm hoặc làm trạng thái dao động.

## 11. Quyền tối ưu hóa không phải quyền thay đổi ý nghĩa

Một lỗi thiết kế thường gặp là trao quyền tối ưu hóa bằng một cơ chế quá rộng. Ví dụ, cho rằng engine được tự quyết cách thực hiện đồng nghĩa với việc engine được tự bỏ bước nào thấy không cần.

Hãy tách:

- Tối ưu cách thực hiện.
- Thay đổi semantics.
- Thay đổi phạm vi dữ liệu.
- Thay đổi quyền.
- Thay đổi side effect.

Chỉ nhóm đầu thuộc quyền tự do thông thường của optimizer. Các nhóm còn lại cần thay đổi đặc tả, policy hoặc approval.

### Ví dụ về giới hạn

| Yêu cầu | Optimizer được tự quyết? | Lý do |
|---|---|---|
| Chọn hash join thay nested-loop | Có | Physical plan nếu tương đương |
| Bỏ cột không được output dùng | Có | Projection pruning an toàn |
| Bỏ tenant predicate | Không | Thay đổi security scope |
| Đổi SUM thành approximate sum | Không mặc định | Thay đổi accuracy contract |
| Retry read-only query | Có điều kiện | Cần idempotent và deadline phù hợp |
| Retry payment write | Không mặc định | Có thể tạo side effect lặp |
| Đổi solver heuristic | Có | Nếu giữ model/objective và status semantics |
| Bỏ constraint khó | Không | Thay đổi model |
| Xóa resource dư ngoài ownership | Không | Vượt phạm vi quản lý |

## 12. Kiểm soát tài nguyên thuộc executor

Ngay cả plan tương đương về semantics cũng có thể tiêu thụ tài nguyên không phù hợp.

Executor cần nhận budget rõ:

- Deadline và timeout.
- CPU quota.
- Memory limit.
- Maximum concurrency.
- I/O và network budget.
- Maximum rows/bytes scanned.
- Maximum output size.
- Solver search budget.
- Retry count và backoff.
- Reconcile rate và API request budget.

### Budget phải có owner

Budget có thể đến từ:

- Platform policy.
- Tenant quota.
- Job specification.
- Service-level objective.
- Operator override có approval.

Không để user có thể tự nâng quota qua cùng một đặc tả mà họ đang gửi để execute.

### Hành vi khi vượt budget

Executor cần có kết quả rõ:

- Cancel và trả timeout.
- Trả partial result nếu contract cho phép.
- Dừng ở checkpoint có thể resume.
- Giảm concurrency.
- Chuyển sang queue hoặc defer.

Không âm thầm trả kết quả thiếu nếu contract yêu cầu đầy đủ.

## 13. Adaptive optimization và quyền thay đổi trong runtime

Một số engine điều chỉnh plan khi đã có số liệu thực thi:

- Adaptive query execution.
- Dynamic partition pruning.
- Runtime filter.
- Re-optimization theo cardinality thực tế.
- Batch size adaptation.
- Autoscaling worker.

Các kỹ thuật này có thể cải thiện hiệu năng khi estimate ban đầu sai, nhưng tạo thêm biến động.

### Điều kiện để adaptive plan an toàn

- Mọi plan được chọn đều bảo toàn semantics.
- Policy và security predicate được áp dụng trong mọi nhánh.
- Resource budget không bị vượt do adaptive expansion.
- Thay đổi plan được ghi lại.
- Có thể dừng hoặc giới hạn adaptation.
- Không thay đổi transaction boundary hoặc side-effect order ngoài contract.

### Runtime adaptation và reproducibility

Hai lần chạy cùng query có thể dùng physical plan khác vì statistics, cache, parameter hoặc cluster load khác nhau. Nếu cần tái lập, lưu plan fingerprint, engine version, statistics snapshot, parameter class và adaptive decision.

Plan pinning có thể hữu ích trong một số workload ổn định, nhưng làm giảm khả năng thích ứng với dữ liệu và hạ tầng thay đổi. Chỉ pin khi đã có bằng chứng và cơ chế review lại.

## 14. Hints và quyền can thiệp của người viết

Optimizer hint cho phép tác giả gợi ý hoặc ép một số lựa chọn:

- Join order.
- Index.
- Parallelism.
- Materialization.
- Distribution strategy.

Hint có thể là:

- Advisory: optimizer có thể bỏ qua.
- Directive: buộc engine tuân theo nếu hợp lệ.
- Guardrail: giới hạn một số plan không được chọn.

Design review cần xác định loại hint, phạm vi, độ ưu tiên và behavior khi hint không áp dụng được.

### Hint không nên thay business rule

Không dùng optimizer hint để sửa một query sai semantics. Cũng không dùng hint làm security boundary; quyền truy cập phải được enforce bằng policy và credential.

### Theo dõi hint cũ

Hint có thể trở nên bất lợi khi data distribution hoặc engine version thay đổi. Gắn owner, lý do, ngày review và metric chứng minh. Nếu không còn cần, bỏ hint và benchmark lại.

## 15. Determinism, ordering và reproducibility

Optimizer freedom có thể làm thứ tự thực thi thay đổi. Điều này không phải lỗi nếu contract không cam kết thứ tự và operation là associative/commutative theo yêu cầu.

Những điểm cần review:

- SQL không bảo đảm row order nếu thiếu ORDER BY.
- Parallel aggregate có thể combine theo thứ tự khác.
- Floating-point addition không associative hoàn toàn do rounding.
- Solver có thể trả nghiệm khác giữa các lần chạy.
- Rule engine có thể kích hoạt rule theo lịch khác nếu agenda strategy thay đổi.
- Reconcile có thể quan sát resource theo thứ tự khác.

### Khi cần deterministic behavior

- Định nghĩa total ordering khi thứ tự là contract.
- Dùng numeric type và rounding policy rõ.
- Pin seed và heuristic khi test cần tái lập.
- Giới hạn side effect trong function.
- Ghi engine/configuration version.
- Tách kết quả semantic khỏi trace thứ tự thực thi.

Deterministic mode có thể tốn chi phí. Chỉ bật khi contract hoặc điều tra lỗi cần, và ghi rõ giới hạn của nó.

## 16. Side effect và retry authority

Retry là quyền quan trọng của executor nhưng không an toàn cho mọi operation.

### Phân loại operation

| Loại | Retry thường an toàn? | Điều kiện |
|---|---|---|
| Pure computation | Có | Không phụ thuộc state ngoài |
| Read query | Thường có | Snapshot/consistency và deadline phù hợp |
| Idempotent PUT/update | Có điều kiện | Cùng key và cùng intended state |
| Insert/create | Không mặc định | Idempotency key hoặc unique identity |
| Payment/send email | Không mặc định | Deduplication hoặc compensation |
| Delete | Có điều kiện | Resource identity và delete semantics ổn định |
| Desired-state reconcile | Thường có | Reconcile action idempotent và ownership rõ |

### Retry budget

Giới hạn attempts, backoff, jitter và tổng deadline. Retry storm có thể làm hệ thống quá tải hơn khi sự cố đang diễn ra.

### At-least-once và exactly-once claims

Một runtime có thể giao event ít nhất một lần và yêu cầu consumer idempotent. Không nên tuyên bố exactly-once chỉ dựa vào retry wrapper; cần xem transaction, offset, sink commit và failure window.

## 17. Security boundary trong quá trình tối ưu

Optimizer và executor hoạt động trên dữ liệu có thể nhạy cảm. Mọi rewrite phải giữ security semantics:

- Row-level security.
- Column masking.
- Tenant isolation.
- Data classification.
- Function capability.
- Source/sink authorization.

### Security predicate phải sống qua rewrite

Nếu tenant predicate được thêm bởi policy engine, nó cần được giữ trong mọi logical/physical plan. Không để query rewrite, view expansion hoặc connector pushdown bỏ predicate.

### Connector pushdown

Khi filter được push xuống remote source:

- Connector phải dùng credential riêng.
- Predicate và parameter không được làm lộ secret.
- Source semantics phải tương thích.
- Audit phải ghi resource thực tế được đọc.

### Plan cache

Plan cache không được tái sử dụng authorization decision của principal khác nếu security context khác nhau. Có thể cache plan structure nhưng phải authorize từng execution hoặc đưa policy context vào cache key phù hợp.

## 18. Explainability và observability

Nếu engine được giao quyền tự tối ưu, người vận hành cần biết nó đã quyết định gì.

Một execution record hữu ích nên có:

- Specification revision/hash.
- Logical plan fingerprint.
- Physical plan hoặc plan summary.
- Engine/optimizer version.
- Connector và dependency version.
- Statistics hoặc parameter class quan trọng.
- Optimization rules đã áp dụng.
- Adaptive decisions.
- Resource budget và mức sử dụng.
- Warnings, fallback và skipped optimization.
- Security scope đã enforce.
- Runtime metrics và outcome.

### Explain không chỉ dành cho SQL

Các engine khác cũng cần giải thích:

- Java pipeline: stage, parallelism, thread pool và allocation profile.
- Solver: heuristic, variable order, propagation, search nodes, timeout.
- DSL: compiler rewrites, inlining và effect checks.
- Desired-state: diff, action plan, retry reason, field ownership và convergence status.

### Không log toàn bộ dữ liệu

Explainability không có nghĩa ghi raw row, secret hoặc payload nhạy cảm. Ghi metadata đủ để hiểu quyết định, có redaction và retention policy.

## 19. Kiểm thử quyền optimizer và executor

Test cần kiểm tra cả correctness lẫn việc engine tuân thủ giới hạn được giao.

### Equivalence tests

Chạy cùng specification trên nhiều plan hoặc engine configuration và so sánh kết quả theo semantics:

- Bag equality nếu duplicates có ý nghĩa.
- Ordered equality nếu thứ tự được cam kết.
- Numeric tolerance nếu contract cho phép.
- Null/error semantics.
- Constraint validity và objective status.

### Plan tests

Không nên khóa toàn bộ physical plan nếu engine được phép thích ứng. Có thể kiểm tra các bất biến:

- Không scan source ngoài allowlist.
- Có security predicate.
- Không có sink write ngoài scope.
- Estimated resource dưới budget.
- Không dùng operator không hỗ trợ semantics cần.

Chỉ assert operator cụ thể khi đó là requirement đã được đo và có owner.

### Runtime guardrail tests

- Memory budget bị vượt.
- Deadline và cancellation.
- Concurrency cap.
- Retry exhaustion.
- Connector timeout.
- Partial failure.
- Adaptive plan switch.
- Permission revoke giữa các bước.

### Side-effect tests

Kiểm tra function có side effect không bị gọi thừa, retry không tạo duplicate, reconcile lặp không tạo thêm resource và transaction rollback đúng khi lỗi.

## 20. Design review theo từng công nghệ

| Công nghệ | Quyền optimizer/engine | Giới hạn cần giữ |
|---|---|---|
| SQL | Rewrite, join order, access path, parallelism | SQL semantics, RLS, transaction, data scope |
| Java Stream | Lazy evaluation, fusion, partitioning, combine | Encounter order, collector contract, side effects |
| Logic/rule | Agenda, matching strategy, evaluation order | Rule semantics, fact scope, action authorization |
| Constraint solver | Heuristic, propagation, branching, restart | Model, objective, SAT/UNSAT/UNKNOWN status |
| DSL | Folding, inlining, rewrite, pushdown | Type/effect contract, function capability |
| Desired state | Diff, batching, retry, reconciliation | Ownership, scope, idempotency, deletion policy |

### Câu hỏi review cho mọi công nghệ

1. Đặc tả cam kết điều gì?
2. Engine được tự quyết điều gì?
3. Những rewrite/plan nào bị cấm?
4. Side effect nào có thể xảy ra?
5. Ai cấp quyền và budget?
6. Điều gì xảy ra khi engine không chắc?
7. Có thể quan sát quyết định runtime bằng cách nào?
8. Làm sao chứng minh semantics không đổi?

## 21. Chọn mức tự chủ phù hợp

Không phải workload nào cũng cần cùng mức tự do cho optimizer.

| Mức | Mô tả | Trường hợp phù hợp |
|---|---|---|
| Fixed | Plan hoặc thứ tự được cố định nhiều | Tác vụ nhỏ, cần tái lập nghiêm ngặt |
| Constrained | Optimizer tự chọn trong allowlist và budget | Production query/workflow quan trọng |
| Adaptive | Runtime đổi plan theo số liệu nhưng có guardrail | Workload biến động, có telemetry tốt |
| Autonomous | Engine tự lập kế hoạch và điều chỉnh rộng | Hệ thống có policy, audit và recovery trưởng thành |

Mức tự chủ cao đòi hỏi observability, policy enforcement và recovery mạnh hơn. Không nên tăng quyền tự chủ chỉ vì engine có hỗ trợ tính năng đó.

### Đánh giá theo tác động

- Read-only, pure computation: có thể trao nhiều quyền optimizer hơn.
- Data transformation có output versioned: cần kiểm tra correctness và lineage.
- Write vào hệ thống nghiệp vụ: cần idempotency, authorization và approval.
- Delete, grant, secret hoặc cluster administration: cần scope hẹp và kiểm soát mạnh.
- Tác vụ không thể đảo ngược: cần plan và recovery được review trước.

## 22. Các dấu hiệu thiết kế có vấn đề

**Optimizer hint được dùng làm policy bảo mật.** Hint có thể bị bỏ qua hoặc thay đổi. Chuyển policy tới authorization layer.

**Plan pinning không có owner.** Plan cũ có thể suy giảm khi dữ liệu thay đổi. Gắn lý do, metric và lịch review.

**Executor tự tăng concurrency vô hạn.** Có thể gây starvation và overload. Đặt quota theo workload/tenant.

**Retry mọi exception.** Lỗi validation hoặc authorization không tự hết; retry side effect có thể nhân đôi. Phân loại lỗi và retryability.

**Function DSL không khai báo effect.** Optimizer có thể reorder hoặc eliminate lời gọi có side effect. Phân loại purity/capability.

**Parallel pipeline dựa vào thứ tự lambda.** Behavior không ổn định và có race. Dùng operation có contract phù hợp.

**Solver timeout bị báo UNSAT.** Kết quả sai và có thể làm hệ thống từ chối phương án hợp lệ. Giữ status UNKNOWN.

**Controller xóa mọi resource không nằm trong manifest.** Có thể xóa tài nguyên ngoài ownership. Dùng explicit ownership và deletion policy.

**Plan cache dùng chung giữa tenant.** Có nguy cơ lộ dữ liệu hoặc bỏ security scope. Re-authorize và cô lập cache context.

**Không có execution trace.** Khó giải thích vì sao engine chọn plan hoặc tạo side effect. Lưu plan fingerprint và decision metadata.

## 23. Quy trình đánh giá thiết kế

Một buổi review có thể đi theo trình tự:

1. Đọc đặc tả và viết lại semantic contract bằng ngôn ngữ rõ ràng.
2. Liệt kê mọi quyết định optimizer được quyền tự chọn.
3. Liệt kê các quyết định runtime/executor và side effect.
4. Phân loại quyết định theo rủi ro và khả năng đảo ngược.
5. Xác định policy, budget, scope và approval cho từng nhóm.
6. Kiểm tra semantics nhạy cảm: null, duplicates, ordering, precision, exceptions và transaction.
7. Kiểm tra security scope qua optimizer rewrite, cache và connector.
8. Xác định behavior khi timeout, unknown, partial failure và retry.
9. Chọn metrics, explain output và audit record.
10. Viết equivalence, guardrail, permission và failure tests.
11. Chọn mức tự chủ phù hợp.
12. Ghi trade-off, owner và điều kiện review lại.

## 24. Ví dụ review: query optimizer có adaptive execution

Giả sử một báo cáo tổng hợp đơn hàng theo tenant và ngày. Engine có quyền chọn join order, push filter và thay đổi số worker dựa trên cardinality thực tế.

### Contract

- Chỉ đọc tenant đã xác thực.
- Chỉ lấy đơn trong khoảng thời gian được yêu cầu.
- Giữ đúng multiplicity của order.
- Tổng doanh thu dùng decimal với precision đã định.
- Không ghi dữ liệu nguồn.
- Query phải kết thúc trong deadline.

### Quyền được giao

- Chọn scan/index path.
- Reorder inner joins hợp lệ.
- Push predicate nếu connector bảo toàn semantics.
- Dùng partial aggregate.
- Điều chỉnh worker trong concurrency budget.
- Re-optimize nếu cardinality estimate sai đáng kể.

### Giới hạn

- Tenant predicate luôn được enforce.
- Không bỏ hoặc làm yếu filter thời gian.
- Không dùng approximate aggregate.
- Không scan bảng ngoài allowlist.
- Không vượt memory/worker quota.
- Không ghi sink.
- Plan switch phải được ghi telemetry.

### Kiểm thử

- So kết quả giữa adaptive on/off trên nhiều profile dữ liệu.
- Test hot tenant và skew.
- Test tenant predicate sau pushdown.
- Test query timeout và cancellation.
- Test parameter selectivity thấp/cao.
- Kiểm tra p95/p99 và spill.

Nếu kết quả tương đương và budget được giữ, adaptive execution là quyền tối ưu hóa hợp lý. Nếu engine cần bỏ tenant filter hoặc thay decimal sum bằng approximate sum để đáp ứng deadline, nó đã vượt ranh giới đặc tả.

## 25. Ví dụ review: executor của desired-state controller

Một controller được giao duy trì ba service trong namespace team-a. Nó có thể tự tính diff, batch update và retry khi API tạm thời lỗi.

### Contract

- Chỉ quản lý resource có owner reference của controller.
- Chỉ hoạt động trong namespace team-a.
- Không đọc secret ngoài allowlist.
- Không xóa persistent volume.
- Reconcile lặp lại phải idempotent.

### Quyền được giao

- Read/list/watch các resource cần thiết trong namespace.
- Create/update các kind đã allowlist.
- Patch field thuộc quyền sở hữu.
- Retry lỗi transient với exponential backoff.
- Giảm concurrency khi API throttling.

### Giới hạn

- Delete chỉ khi policy cho phép và resource thuộc ownership.
- Không sửa field do admission/security controller quản lý.
- Retry không được nhân đôi external action.
- Có maximum attempts, deadline và API budget.
- Nếu ownership không rõ, chuyển sang blocked/manual review.

### Kiểm thử

- Reconcile hai lần với state đã khớp phải no-op.
- Resource ngoài namespace không bị thay đổi.
- Field không thuộc ownership được giữ nguyên.
- API timeout không tạo resource trùng.
- Delete policy được kiểm tra riêng.
- Permission revoke được phản ánh trong status.

Controller được tự chủ trong cách hội tụ, nhưng không được tự mở rộng phạm vi tài nguyên nó quản lý.

## 26. Checklist cuối cho reviewer

- Semantic contract được mô tả rõ và có test.
- Ranh giới giữa đặc tả, optimizer và executor được phân định.
- Rewrite được phép bảo toàn null, duplicates, ordering, precision và exception semantics.
- Function có side effect được nhận diện.
- Optimizer không được thay business rule hoặc security scope.
- Physical plan nằm trong resource budget.
- Adaptive behavior có telemetry và khả năng giới hạn.
- Hint/plan pinning có lý do và owner.
- Retry chỉ áp dụng cho operation an toàn hoặc có idempotency.
- Timeout/cancellation dừng công việc thật ở connector/runtime.
- Solver phân biệt SAT, UNSAT và UNKNOWN.
- Desired-state controller giữ ownership và deletion policy.
- Cache và connector giữ tenant/security context.
- Explain output đủ để điều tra nhưng không lộ dữ liệu nhạy cảm.
- Equivalence, guardrail, permission và failure tests đã được thiết kế.
- Mức tự chủ phù hợp với tác động và khả năng phục hồi.

## 27. Tự kiểm tra mức độ hiểu

1. Phân biệt quyền quyết định semantics, quyền chọn physical plan và quyền điều phối runtime.
2. Vì sao optimizer không được xem là chủ sở hữu business rule?
3. Predicate pushdown có thể gặp giới hạn gì ở connector?
4. Java Stream parallel execution làm thay đổi giả định nào về thứ tự và side effect?
5. Vì sao solver timeout phải khác UNSAT?
6. Pure function giúp optimizer có thêm quyền gì?
7. Retry một thao tác write cần điều kiện nào?
8. Adaptive execution cần giữ những guardrail nào?
9. Khi nào plan pinning hữu ích và khi nào gây rủi ro?
10. Vì sao plan cache cần xét security context?
11. Desired-state controller cần ownership boundary nào trước khi được quyền delete?
12. Nên chọn fixed, constrained, adaptive hay autonomous execution theo tiêu chí nào?

Đánh giá quyền tối ưu hóa là đánh giá ranh giới giữa tính linh hoạt và trách nhiệm. Đặc tả phải giữ quyền quyết định ý nghĩa, quyền truy cập và bất biến nghiệp vụ; optimizer được tự chọn cách thực hiện tương đương; executor được điều phối trong budget, scope và retry policy đã cấp. Khi ranh giới này được viết rõ, đo được và kiểm thử, engine có thể tối ưu mạnh mà hệ thống vẫn giữ được tính đúng đắn, khả năng giải thích và khả năng phục hồi.
