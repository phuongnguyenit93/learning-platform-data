# Thay bộ thực thi hoặc nâng phiên bản công cụ và kiểm tra tương thích

Một đặc tả khai báo thường sống lâu hơn bộ thực thi tạo ra nó. SQL query có thể chạy trên database engine mới; Java Stream có thể chạy trên JDK khác; rule set có thể chuyển sang rule engine khác; constraint model có thể được đưa sang solver khác; manifest desired-state có thể được một controller hoặc API version mới xử lý. Việc thay engine hoặc nâng phiên bản có thể cải thiện hiệu năng, bảo mật và khả năng vận hành, nhưng cũng có thể làm thay đổi cách phân tích, tối ưu, thực thi hoặc diễn giải dữ liệu.

Tương thích không chỉ là “chương trình compile được” hay “query không báo lỗi”. Cần xác định hợp đồng nào phải được giữ: cú pháp, kiểu dữ liệu, kết quả, ordering, exception, side effect, persistence format, checkpoint, security boundary, performance objective và khả năng rollback. Một engine mới có thể trả cùng kết quả nhưng tạo plan khác; một solver có thể trả nghiệm khác nhưng vẫn thỏa constraint; một controller mới có thể chuẩn hóa default khác và làm thay đổi resource state.

Quy trình an toàn bắt đầu từ việc mô tả contract và baseline hiện tại, kiểm tra khác biệt giữa các phiên bản, chạy bộ conformance test, so sánh output và side effect trên dữ liệu đại diện, rồi triển khai theo từng giai đoạn có khả năng quan sát và rollback. Không nên suy ra tính tương thích chỉ từ số version hoặc một lần smoke test.

## 1. Vì sao cần thay engine hoặc nâng phiên bản?

Các động lực phổ biến gồm:

- Hỗ trợ tính năng mới của SQL, DSL, stream hoặc solver.
- Sửa lỗi semantics, lỗi bảo mật hoặc lỗi dữ liệu.
- Cải thiện planner, optimizer, parallelism và resource management.
- Nâng JDK, database, framework hoặc runtime đã hết hỗ trợ.
- Thay engine thương mại bằng engine khác hoặc chuyển từ on-premise sang cloud.
- Tăng khả năng scale, observability, fault tolerance và recovery.
- Giảm chi phí vận hành hoặc đơn giản hóa dependency.

Mỗi động lực có rủi ro riêng. Một bản nâng cấp chỉ để vá bảo mật có thể thay đổi TLS default; thay database engine có thể thay collation hoặc isolation behavior; thay solver có thể trả nghiệm tối ưu khác khi nhiều nghiệm cùng objective; nâng framework reactive có thể thay scheduler hoặc cancellation behavior.

Trước khi thay đổi, hãy ghi rõ mục tiêu đo được: lỗ hổng cần khắc phục, feature cần dùng, latency/throughput cần đạt, phiên bản cần hỗ trợ hoặc chi phí cần giảm. Mục tiêu rõ giúp xác định test và tiêu chí chấp nhận.

## 2. Phân biệt đặc tả, contract và implementation

Trong kiến trúc khai báo, ba lớp này nên được tách biệt:

| Lớp | Nội dung | Ví dụ |
|---|---|---|
| Specification | Điều người dùng yêu cầu | Query, rule set, constraint model, desired-state manifest |
| Contract/semantics | Ý nghĩa và hành vi phải được giữ | Kiểu, null, ordering, effect, consistency, error model |
| Implementation | Cách engine thực hiện contract | Query planner, stream runtime, solver algorithm, reconciler |

Thay implementation chỉ an toàn nếu implementation mới đáp ứng contract mà ứng dụng phụ thuộc. Nếu ứng dụng đang dựa vào hành vi không được bảo đảm, ví dụ thứ tự hàng SQL không có `ORDER BY`, thay engine có thể làm lộ một giả định vốn đã sai.

### 2.1. Ghi contract trước khi nâng cấp

Một contract tối thiểu cần xác định:

- Input schema, type, nullability và default.
- Output schema, cardinality và ordering guarantee.
- Error code, retryability và failure semantics.
- Side effect và transaction boundary.
- Determinism, idempotence và consistency level.
- Security/authorization và secret handling.
- Serialization, checkpoint và state compatibility.
- Performance SLO và resource limit.

Không phải mọi hệ thống đều cần tất cả thuộc tính. Chỉ cần ghi rõ thuộc tính nào là bắt buộc, thuộc tính nào không được bảo đảm và thuộc tính nào được phép thay đổi.

## 3. Các chiều tương thích cần kiểm tra

Một thay đổi có thể tương thích ở một chiều nhưng không tương thích ở chiều khác.

| Chiều | Câu hỏi |
|---|---|
| Source compatibility | Source code/DSL cũ còn parse hoặc compile không? |
| API compatibility | API public, method signature và behavior còn tương thích không? |
| Binary compatibility | Artifact đã compile có chạy với runtime/library mới không? |
| Semantic compatibility | Cùng input có giữ kết quả và hành vi quan sát được không? |
| Data compatibility | Schema, encoding, stored record và checkpoint đọc được không? |
| Plan compatibility | Query/plan cũ có được hỗ trợ hoặc cần compile lại không? |
| Operational compatibility | Deployment, config, metrics, timeout và resource policy còn phù hợp không? |
| Security compatibility | TLS, auth, permission, secret resolution và audit có thay đổi không? |
| Performance compatibility | Latency, throughput, memory, I/O và cost có trong ngưỡng không? |

### 3.1. Source-compatible không đồng nghĩa behavior-compatible

Một method vẫn tồn tại và compile thành công nhưng có thể đổi default, exception hoặc scheduling behavior. Ngược lại, API có thể đổi signature nhưng migration tool giúp chuyển source trong khi semantics vẫn được giữ.

### 3.2. Binary-compatible không đồng nghĩa data-compatible

Ứng dụng có thể load được library mới nhưng checkpoint hoặc serialized object từ phiên bản cũ không còn đọc được. Kiểm tra runtime linkage và persisted data là hai nhóm test riêng.

## 4. Backward, forward và rolling compatibility

Các thuật ngữ này thường dùng cho API, schema và protocol:

- **Backward compatibility:** phiên bản mới có thể đọc hoặc xử lý dữ liệu/đặc tả được tạo bởi phiên bản cũ trong phạm vi đã cam kết.
- **Forward compatibility:** phiên bản cũ có thể xử lý dữ liệu/đặc tả được tạo bởi phiên bản mới ở mức được thiết kế, thường bằng cách bỏ qua field chưa biết hoặc dùng extension point.
- **Rolling compatibility:** nhiều phiên bản cùng tồn tại trong giai đoạn nâng cấp mà vẫn trao đổi dữ liệu và phối hợp an toàn.

Ví dụ, khi nâng controller theo rolling deployment, controller cũ và mới có thể cùng đọc resource API. Nếu phiên bản mới ghi field mà controller cũ hiểu sai hoặc xóa đi, rolling upgrade có thể gây drift. Cần xác định writer/reader compatibility và thứ tự nâng cấp.

### 4.1. Expand-and-contract migration

Một cách triển khai schema/API thường dùng:

1. **Expand:** thêm field/API mới theo cách phiên bản cũ vẫn hoạt động.
2. Deploy reader có thể hiểu cả định dạng cũ và mới.
3. Chuyển writer sang định dạng mới.
4. Backfill hoặc migrate dữ liệu cũ.
5. Xác minh không còn consumer phụ thuộc định dạng cũ.
6. **Contract:** bỏ field/API cũ ở một release sau.

Không nên đổi writer và xóa reader cũ trong cùng một bước khi các instance vẫn đang chạy nhiều version.

## 5. Version pinning và provenance của execution

Để tái hiện một kết quả hoặc điều tra regression, cần biết đặc tả đã chạy trên engine nào và với cấu hình nào.

Ghi nhận tối thiểu:

- Engine/runtime name và exact version/build.
- JDK, database driver, framework và extension version.
- Specification revision hoặc content hash.
- Schema/API version và migration level.
- Planner settings, capability profile và relevant feature flags.
- Parameter class hoặc input snapshot reference theo policy.
- Execution plan fingerprint nếu có.
- Checkpoint/state format version.

Không chỉ ghi `latest` hoặc một major version nếu cần tái lập. Pin version giúp build/deploy xác định; provenance giúp biết execution thực tế đã dùng version nào.

### 5.1. Lockfile và dependency graph

Với build tool, lock dependency hoặc lưu resolved dependency graph giúp tránh một lần build khác tự lấy transitive dependency mới. Kiểm tra cả plugin, driver, native library và extension, không chỉ dependency trực tiếp.

### 5.2. Reproducible build không bảo đảm reproducible execution

Build artifact giống nhau vẫn có thể chạy khác do dữ liệu, clock, random seed, runtime flags, external service hoặc physical environment khác. Lưu provenance của build và execution riêng biệt.

## 6. Capability negotiation thay vì chỉ so sánh version

Hai engine cùng version number hoặc hai vendor khác nhau có thể hỗ trợ feature set khác nhau. Thay vì chỉ kiểm tra `version >= X`, có thể thương lượng capability:

```text
Capabilities:
  supportsRecursiveQuery: true
  supportsJsonPath: true
  supportsWindowFunctions: true
  supportsTransactionalCheckpoint: false
  supportsAsyncCleanup: true
  maxIdentifierLength: 128
```

Capability profile giúp compiler/planner chọn syntax hoặc strategy phù hợp. Cần kiểm tra capability thực tế của engine đang kết nối, không chỉ capability được quảng cáo bởi một thư viện client.

### 6.1. Feature detection và fallback

Nếu engine không hỗ trợ một operator, compiler có thể chọn fallback tương đương hoặc từ chối compile với diagnostic rõ. Fallback chỉ an toàn khi semantics được bảo toàn; không âm thầm thay exact operation bằng approximate operation.

### 6.2. Capability có thể phụ thuộc configuration

Một feature có thể được hỗ trợ nhưng bị tắt bởi setting, edition hoặc permission. Capability response nên phản ánh trạng thái có thể sử dụng trong execution context hiện tại.

## 7. SQL engine và database driver upgrade

Khi nâng database hoặc driver, kiểm tra cả query semantics lẫn protocol/runtime behavior.

Các vùng dễ thay đổi:

- SQL dialect, reserved keyword và parser behavior.
- Type mapping giữa database và driver.
- `NULL`, collation, case sensitivity và string comparison.
- Decimal precision/scale, overflow và rounding.
- Date/time, timezone và daylight-saving behavior.
- Transaction isolation, lock và deadlock handling.
- JSON, array, binary và large object mapping.
- Prepared statement, parameter type inference và plan cache.
- Error code, retryability và connection failover.
- Authentication, TLS default và certificate validation.

### 7.1. So sánh kết quả bằng semantics đúng

SQL thường trả bag/multiset; không có thứ tự nếu query không quy định `ORDER BY`. So sánh output giữa hai engine bằng ordered equality chỉ khi ordering là một phần contract. Nếu không, so sánh multiset, bao gồm duplicate.

### 7.2. NULL và outer join

Test `NULL`, empty input, unmatched outer join và three-valued logic. Hai dialect có thể chấp nhận cùng query nhưng khác một số extension hoặc coercion. Không dựa vào implicit cast nếu portability quan trọng.

### 7.3. Plan thay đổi không nhất thiết là lỗi semantics

Engine mới có thể chọn index scan thay sequential scan, đổi join order hoặc bật parallelism. Hãy kiểm tra result correctness trước, sau đó đo actual metrics. Plan khác nhưng đúng có thể là cải thiện; plan đúng nhưng chậm hơn là performance regression.

### 7.4. Driver/server compatibility matrix

Kiểm tra driver version với server version, authentication mode, protocol và connection pool. Driver mới có thể dùng protocol hoặc default khác; server mới có thể deprecate authentication cũ.

## 8. Java, JDK và Java Stream compatibility

Nâng JDK có thể ảnh hưởng compiler, runtime, garbage collector, JIT, TLS provider, reflection access và dependency. Với Java Stream, cần kiểm tra semantics được API bảo đảm và không dựa vào implementation detail.

Các điểm cần test:

- Source/target bytecode level và module access.
- API mới/bị deprecated hoặc removed.
- Generic inference và compiler diagnostics.
- Parallel stream behavior, thread safety và common pool contention.
- Ordering và encounter-order guarantees.
- Reduction identity, associativity và combiner correctness.
- Exception propagation và cancellation/short-circuit behavior.
- Resource-backed stream close behavior.
- Performance/GC trên workload đại diện.

### 8.1. Không dựa vào side effect trong intermediate operation

Stream implementation có thể bỏ qua một số behavioral parameter nếu terminal result vẫn xác định được. Nếu code dùng `peek` hoặc `map` để ghi audit/side effect bắt buộc, tối ưu hoặc nâng JDK có thể làm lộ giả định sai. Business effect nên đặt trong operation có contract thực hiện rõ ràng.

### 8.2. Parallel reduction phải thỏa contract

Accumulator và combiner cần có semantics phù hợp với parallel reduction. Một phép tính chỉ đúng khi xử lý tuần tự có thể sai khi chia partition hoặc merge theo thứ tự khác. Kiểm thử cả sequential và parallel với input rỗng, duplicate và giá trị biên.

### 8.3. Runtime performance không được suy ra từ microbenchmark đơn lẻ

JIT warmup, allocation, GC, common pool và workload contention có thể làm kết quả khác. Dùng benchmark có warmup, nhiều lần đo, dữ liệu đại diện và kiểm tra end-to-end latency.

## 9. Logic engine và rule engine replacement

Hai rule engine có thể dùng chiến lược khác nhau: forward chaining, backward chaining, agenda ordering, conflict resolution hoặc incremental evaluation. Cùng rule set không đảm bảo cùng thứ tự rule firing.

Trước khi thay engine, xác định:

- Fact schema, type coercion và null/missing semantics.
- Rule salience/priority và conflict resolution.
- Agenda strategy và thứ tự firing có được bảo đảm không.
- Recursion, negation và stratification.
- Duplicate fact handling và truth maintenance.
- Incremental update/retraction semantics.
- Side effect khi rule firing và retry behavior.
- Termination, cycle detection và execution limits.

### 9.1. So sánh closure của fact set

Nếu contract chỉ yêu cầu tập fact cuối cùng, so sánh normalized fact set thay vì thứ tự firing. Nếu thứ tự firing tạo effect nghiệp vụ, phải kiểm tra effect sequence riêng hoặc thiết kế rule thuần để thứ tự không ảnh hưởng.

### 9.2. Engine mới có thể tìm ra fact khác do semantics khác

Kiểm tra default về duplicate, negation-as-failure, null và variable binding. Đừng chỉ port syntax rồi kết luận tương đương.

## 10. Constraint solver replacement

Một solver mới có thể dùng thuật toán search, propagation và branching heuristic khác. Cùng model có thể cho nghiệm khác nếu có nhiều nghiệm thỏa hoặc nhiều nghiệm cùng objective.

Hợp đồng cần xác định:

- Solver phải trả nghiệm bất kỳ hay nghiệm tối ưu?
- Objective là exact hay approximate?
- Tolerance và rounding được định nghĩa thế nào?
- `UNSAT`, `SAT`, `OPTIMAL`, `FEASIBLE` và `UNKNOWN` khác nhau ra sao?
- Timeout có thể trả incumbent solution hay không?
- Determinism có được yêu cầu khi có nhiều nghiệm?
- Variable ordering hoặc random seed có ảnh hưởng kết quả không?
- Constraint/model serialization có version không?

### 10.1. Nghiệm khác không đồng nghĩa sai

Nếu hai nghiệm đều thỏa mọi constraint và đạt cùng objective trong tolerance, khác biệt có thể hợp lệ. Test nên kiểm tra invariant và objective, không chỉ so sánh một nghiệm vàng duy nhất trừ khi contract yêu cầu deterministic tie-break.

### 10.2. Timeout không được biến thành UNSAT

Solver không tìm được nghiệm trước deadline có thể trả `UNKNOWN` hoặc trạng thái tương ứng. Adapter không được ánh xạ timeout thành `UNSAT`; đó là thay đổi semantics nghiêm trọng.

## 11. DSL parser, compiler và AST evolution

Khi nâng parser/compiler hoặc thay DSL implementation, kiểm tra:

- Grammar và precedence.
- Identifier normalization, Unicode và case sensitivity.
- Name resolution, scope và overload resolution.
- Type inference và coercion.
- Error location/source mapping.
- AST node schema và serialization.
- Macro/template expansion và hygiene.
- Deprecation, warning và unknown field handling.
- Deterministic normalization/canonicalization.

### 11.1. Golden AST tests

Với bộ source DSL đại diện, lưu AST canonical hoặc semantic representation. Sau nâng cấp, so sánh cấu trúc có ý nghĩa, bỏ metadata không ổn định như memory address. Golden test phát hiện parser drift nhưng không thay thế runtime semantic test.

### 11.2. Unknown syntax và forward compatibility

Nếu parser cũ gặp node mới, policy cần rõ: từ chối với error, giữ extension node hay bỏ qua field không quan trọng. Bỏ qua unknown semantic field có thể nguy hiểm vì engine cũ tưởng đã xử lý một policy mà thực tế nó bỏ qua.

### 11.3. Source compatibility và migration tool

Khi đổi grammar, cung cấp deprecation warning, formatter hoặc migration tool có thể biến source cũ sang syntax mới. Chạy migration trên bản sao, kiểm tra diff và test semantic equivalence trước khi ghi source đã chuyển.

## 12. Desired-state controller và API schema evolution

Controller mới có thể thay đổi defaulting, field ownership, validation, reconciliation order hoặc API version.

Các vùng cần kiểm tra:

- API version và conversion webhook.
- Default value và nullable/omitted field semantics.
- Unknown field pruning/preservation.
- Immutable field và update strategy.
- Ownership/conflict giữa nhiều controller.
- Status condition và readiness semantics.
- Retry/backoff và finalizer behavior.
- Resource deletion, orphan handling và garbage collection.
- Server-side apply/merge semantics nếu được dùng.

### 12.1. Omitted, null và default không giống nhau

Một field không xuất hiện có thể nhận default; field được đặt `null` có thể xóa hoặc giữ giá trị tùy schema/patch semantics. Nâng API version có thể thay đổi default hoặc conversion. Test cả omitted, explicit null và explicit value.

### 12.2. Reconcile phải giữ idempotence và convergence

Sau nâng controller, chạy nhiều vòng reconcile và xác minh đạt fixed point. Một controller mới không nên liên tục thay đổi timestamp/generation hoặc ghi đè field do controller khác quản lý.

### 12.3. Rollback API version

Nếu controller mới ghi field mà controller cũ không hiểu, rollback binary chưa chắc khôi phục được behavior. Cần biết dữ liệu mới có đọc được bởi version cũ không và có cần migration ngược hay không.

## 13. Serialization, checkpoint và persisted plan

Các artifact tồn tại qua lần deploy có thể bị phụ thuộc version:

- Serialized AST/DSL.
- Query plan cache.
- Stream checkpoint và operator state.
- Rule repository hoặc compiled rule package.
- Constraint model và solver state.
- Desired-state resource manifest.
- Workflow execution state và retry payload.

Mỗi artifact cần version schema, compatibility rule và migration strategy. Không nên deserialize bằng class/runtime mới rồi giả định dữ liệu cũ luôn hợp lệ.

### 13.1. Reader/writer compatibility

Kiểm tra version mới đọc được artifact cũ; nếu cần rolling upgrade, version cũ có thể đọc artifact mới hay không. Nếu không, có thể phải dừng writer cũ, migrate artifact, rồi mới bật reader mới.

### 13.2. Checkpoint của stateful stream

Checkpoint có thể chứa operator state, key partitioning, offset và schema. Thay engine hoặc đổi parallelism có thể yêu cầu state migration hoặc savepoint theo cơ chế được hỗ trợ. Không xóa checkpoint cũ trước khi xác minh restore thành công và có bản backup.

### 13.3. Cache invalidation

Plan cache hoặc compiled DSL cache cần gắn engine version, schema revision, capability và relevant configuration. Nếu cache cũ được dùng với runtime mới mà không hợp lệ, có thể gây lỗi hoặc semantics cũ ngoài ý muốn.

## 14. Semantic drift: những khác biệt nhỏ nhưng ảnh hưởng lớn

Một nâng cấp có thể thay đổi chi tiết mà test happy-path không phát hiện:

- `NULL`, missing và default value.
- Integer overflow, decimal rounding và floating-point reduction.
- String collation, Unicode normalization và case sensitivity.
- Date/time, timezone và daylight saving.
- Ordering, tie-breaker và parallel execution.
- Exception type, error code và retry classification.
- Timeout, cancellation và in-flight work.
- Transaction isolation, snapshot visibility và lock timing.
- Duplicate handling và idempotency.
- Authorization, secret resolution và redaction.

Hãy tạo bộ dữ liệu biên cho các semantics này. Một test chỉ dùng input hợp lệ phổ biến thường không đủ để phát hiện drift.

## 15. Plan regression và performance compatibility

Engine mới có thể tạo physical plan khác dù logical semantics không đổi. Vì vậy cần tách hai câu hỏi:

1. Kết quả và effect có còn đúng không?
2. Plan mới có đáp ứng latency, throughput, memory, I/O và cost objective không?

Thu thập:

- Estimated/actual cardinality.
- Scan type, join order và join algorithm.
- Partition pruning, pushdown và materialization.
- CPU, wall-clock latency và memory peak.
- Network bytes, spill và remote calls.
- Retry, timeout và cancellation rate.
- Cost theo workload và concurrency.

Không khóa cứng toàn bộ plan fingerprint nếu engine được phép tối ưu lại. Có thể đặt guard cho thuộc tính quan trọng như không full-scan bảng lớn, phải prune partition hoặc latency nằm trong budget.

### 15.1. Benchmark cùng snapshot

So sánh hai version trên cùng dataset snapshot, parameter set và workload mix. Nếu dữ liệu khác nhau, cardinality và plan có thể khác vì input chứ không phải engine.

### 15.2. Warmup và cache state

Phân biệt cold start với steady state. JIT, connection pool, buffer cache và plan cache có thể làm lần chạy đầu chậm hơn. Báo cáo cần ghi warmup policy và số lần lặp.

### 15.3. Load test có concurrency

Một query nhanh khi chạy đơn lẻ có thể làm contention tăng khi nhiều request đồng thời. Test với workload tổng hợp gần thực tế, không chỉ microbenchmark một operation.

## 16. Side effect và transaction compatibility

Thay engine có thể làm đổi số lần hoặc thứ tự đánh giá function, rule firing, retry và cleanup. Điều này đặc biệt nguy hiểm nếu computation có side effect.

Trước khi nâng cấp, xác định:

- Function/operator nào thuần và function nào có effect.
- Transaction boundary và commit point.
- Retry có thể lặp effect nào.
- Exactly-once guarantee nằm trong boundary nào.
- Cancellation có dừng remote work hay chỉ dừng caller chờ?
- Cleanup chạy khi complete/error/cancel/shutdown ra sao?
- Outbox/inbox hoặc idempotency key có cần giữ không?

### 16.1. Không dùng dual-run cho sink có side effect trực tiếp

Chạy cùng workflow trên engine cũ và mới có thể gửi hai email, tạo hai payment hoặc ghi hai message. Shadow execution nên dùng read-only input và sink giả lập/isolated. Nếu phải kiểm tra write, dùng sandbox hoặc idempotency boundary được thiết kế riêng.

### 16.2. So sánh effect ledger

Ngoài output, ghi lại các effect đã xảy ra: database write, message publish, external call, resource mutation. So sánh ledger theo loại, số lần và thứ tự được cam kết.

## 17. Conformance suite và contract tests

Conformance suite xác minh engine đáp ứng language contract. Bộ test nên độc lập với implementation cụ thể và chạy được trên cả engine cũ lẫn engine mới.

Một suite có thể gồm:

- Parser/AST conformance.
- Type/name-resolution conformance.
- Null, ordering, numeric và temporal semantics.
- Error code/source location và retryability.
- Transaction/effect/cancellation contract.
- Serialization/checkpoint compatibility.
- Security/authorization/redaction.
- Performance smoke và resource limits.

### 17.1. Golden tests

Lưu output/AST/diagnostic chuẩn cho case xác định. Golden data cần version và review khi thay đổi có chủ đích. Không cập nhật golden hàng loạt chỉ để làm test pass; giải thích semantic difference trước.

### 17.2. Differential testing

Chạy cùng specification và input trên engine cũ và mới rồi so sánh. Chọn comparator theo contract: ordered sequence, multiset, exact decimal, tolerance, set of valid solutions hoặc final desired state.

### 17.3. Property-based và metamorphic tests

Sinh input biên, duplicate, null, skew, partition và concurrency. Metamorphic relation kiểm tra phép rewrite tương đương hoặc cách chia dữ liệu khác nhau phải giữ invariant. Cần giới hạn generator để test có thể tái lập bằng seed.

### 17.4. Test migration hai chiều

Nếu hỗ trợ rollback, kiểm tra artifact được version mới ghi có thể được version cũ đọc hoặc có migration ngược. Nếu không thể, quy trình rollout phải có barrier trước khi ghi format mới.

### 17.5. Ví dụ contract harness độc lập với engine

Một harness có thể chạy cùng fixture qua từng implementation và dùng comparator theo semantics của case:

```java
interface DeclarativeExecutor {
    EngineCapabilities capabilities();
    ExecutionResult execute(Specification spec, ExecutionContext context);
}

record ConformanceCase(
    String name,
    Specification specification,
    ExecutionContext context,
    ResultComparator comparator
) {}

void verify(DeclarativeExecutor candidate, List<ConformanceCase> cases) {
    for (ConformanceCase testCase : cases) {
        ExecutionResult actual = candidate.execute(
            testCase.specification(), testCase.context()
        );
        testCase.comparator().assertEquivalent(actual);
    }
}
```

Đây là skeleton minh họa, không phải API chuẩn của một thư viện. `ResultComparator` có thể so ordered sequence, multiset, numeric tolerance, tập nghiệm hợp lệ hoặc desired state cuối. Mỗi case cũng nên xác minh error/effect ledger và resource cleanup nếu chúng thuộc contract.

## 18. Shadow, canary và progressive rollout

Không nên chuyển toàn bộ workload cùng lúc nếu thay đổi có rủi ro lớn.

Một rollout có thể gồm:

1. **Offline validation:** chạy conformance suite và benchmark trên snapshot.
2. **Shadow:** gửi bản sao input tới engine mới, không cho phép ghi production.
3. **Canary:** chuyển một phần nhỏ traffic hoặc tenant có kiểm soát.
4. **Compare:** theo dõi output diff, error, latency, resource và side effect.
5. **Ramp up:** tăng tỷ lệ khi các ngưỡng đều đạt.
6. **Full rollout:** chuyển toàn bộ workload.
7. **Retire old engine:** chỉ sau thời gian quan sát và xác nhận rollback window kết thúc.

### 18.1. Chọn canary đại diện

Canary nên gồm workload phổ biến và các trường hợp rủi ro: query lớn, parameter skew, tenant có dữ liệu đặc biệt, stream dài, rule recursion hoặc stateful checkpoint. Chỉ chọn request nhẹ dễ làm kết quả đánh giá sai lệch.

### 18.2. Shadow không được tạo effect ngoài ý muốn

Engine mới cần sink read-only hoặc sandbox. Nếu chỉ chặn database write nhưng vẫn gửi HTTP, message hoặc email, shadow vẫn có side effect. Xác định tất cả effect boundary.

### 18.3. So sánh có sampling và privacy

Không cần lưu toàn bộ payload để so sánh. Có thể so hash đã chuẩn hóa, aggregate diff hoặc field được allowlist. Với dữ liệu nhạy cảm, dùng tokenization/redaction và giới hạn quyền truy cập kết quả diff.

## 19. Rollback và recovery strategy

Rollback cần được thiết kế trước khi deploy. Hãy xác định:

- Có thể quay binary về version cũ không?
- Schema/config/checkpoint mới có tương thích với version cũ không?
- Có migration ngược hoặc restore backup không?
- Traffic routing chuyển về engine cũ trong bao lâu?
- Engine cũ còn credential, capacity và dependency hoạt động không?
- Side effect đã phát sinh có cần compensation không?
- Data written bởi engine mới có thể được engine cũ đọc không?

### 19.1. Binary rollback khác data rollback

Quay image/container về version cũ không tự đảo ngược schema migration hoặc external resource mutation. Nếu version mới ghi format không tương thích, rollback binary có thể làm hệ thống không đọc được dữ liệu hiện tại.

### 19.2. Roll-forward đôi khi an toàn hơn

Nếu migration đã ghi dữ liệu mới không thể đọc ngược, sửa lỗi bằng bản vá tương thích tiếp theo có thể an toàn hơn cố rollback. Quyết định cần dựa trên data compatibility và recovery plan.

### 19.3. Giữ old engine đủ lâu

Trong thời gian rollback window, giữ khả năng vận hành engine cũ: image, dependency, credential, config và capacity. Đừng xóa artifact cũ ngay sau khi canary pass.

## 20. Deprecation và migration của DSL/API

Khi thay đổi syntax hoặc API, nên có lộ trình:

1. Đánh dấu deprecated và giải thích replacement.
2. Cung cấp warning có source location.
3. Có tool tìm usage và migration tự động khi an toàn.
4. Cho phép chạy cả syntax cũ và mới trong giai đoạn chuyển tiếp.
5. Đo adoption và thông báo thời điểm loại bỏ.
6. Bỏ API cũ ở major version hoặc release đã công bố.

Không tự động rewrite khi semantics không tương đương. Migration tool nên xuất diff và yêu cầu review cho trường hợp mơ hồ.

### 20.1. Semantic versioning chỉ là tín hiệu

SemVer mô tả kỳ vọng về compatibility theo policy của project, không phải bằng chứng. Dependency có thể vi phạm contract dù chỉ tăng patch version; major version mới có thể giữ phần lớn behavior cũ nhưng đổi một số default quan trọng. Hãy kiểm tra changelog, migration guide và test thực tế.

### 20.2. Feature flag có thời hạn

Feature flag hỗ trợ bật/tắt behavior mới trong rollout. Mỗi flag cần owner, default, metric và ngày loại bỏ; quá nhiều flag tạo tổ hợp cấu hình khó kiểm thử.

## 21. Security và operational compatibility

Upgrade có thể thay đổi default bảo mật hoặc cách quan sát:

- TLS protocol/cipher và certificate validation.
- Authentication plugin hoặc token audience.
- Secret provider integration và credential refresh.
- Default permission hoặc service account.
- Redaction trong log/trace/error.
- Audit event schema và retention.
- Timeout, retry, connection pool và rate limit.
- Resource quota, sandbox và extension loading.

Không coi việc connection thành công là bằng chứng security tương thích. Test cả access được phép, access bị từ chối, secret rotation và redaction ở mọi output path.

## 22. Quy trình nâng cấp mẫu

Một quy trình có thể tái sử dụng:

```mermaid
flowchart TD
    A[Define contract and upgrade goal] --> B[Inventory versions and dependencies]
    B --> C[Review compatibility and migration notes]
    C --> D[Build conformance and regression suite]
    D --> E[Offline tests and benchmark]
    E --> F{All gates pass?}
    F -->|No| G[Fix, adapt or stop upgrade]
    G --> C
    F -->|Yes| H[Shadow execution with isolated sinks]
    H --> I[Canary rollout]
    I --> J{Semantic, security and SLO gates pass?}
    J -->|No| K[Rollback or roll forward safely]
    J -->|Yes| L[Progressive rollout]
    L --> M[Observe and retire old version after window]
```

### 22.1. Gate trước canary

Không triển khai nếu contract test fail, migration chưa có backup, rollback chưa được diễn tập hoặc shadow có thể tạo side effect ngoài ý muốn.

### 22.2. Gate trong canary

Theo dõi semantic diff, error rate, retry, latency percentile, memory, CPU, connection, checkpoint restore và security events. Đặt ngưỡng tự động dừng trước khi rollout.

### 22.3. Gate kết thúc

Chỉ retire engine cũ khi đã qua rollback window, artifact mới được xác minh, không còn consumer cũ và recovery procedure đã cập nhật.

## 23. Những sai lầm thường gặp khi nâng engine

- Chỉ kiểm tra compile hoặc startup.
- Dựa vào version number mà không kiểm tra capability.
- So sánh SQL output theo thứ tự dù không có ordering contract.
- Coi mọi nghiệm solver phải giống hệt.
- Không test null, overflow, timezone, duplicate và boundary.
- Bỏ qua checkpoint, plan cache và serialized artifact.
- Chạy dual-run với production sink có side effect.
- Chỉ benchmark một query hoặc một tenant.
- Cập nhật golden file hàng loạt mà không review semantic diff.
- Rollback binary nhưng không có kế hoạch data/schema rollback.
- Bật feature flag nhưng không có owner hoặc ngày loại bỏ.
- Không kiểm tra auth, secret rotation và redaction sau upgrade.
- Tắt engine cũ trước khi hết rollback window.

## 24. Checklist kiểm tra tương thích

1. Mục tiêu nâng cấp và success metric đã được xác định chưa?
2. Contract hiện tại gồm input, output, error, effect, ordering và consistency đã được ghi lại chưa?
3. Engine, runtime, driver, plugin và dependency version đã được inventory chưa?
4. Source/API/binary/semantic/data/operational/security/performance compatibility đã được đánh giá riêng chưa?
5. Capability thực tế đã được detect thay vì suy ra từ version chưa?
6. SQL có test NULL, duplicate, collation, decimal, timezone, transaction và plan regression chưa?
7. Java Stream có test sequential/parallel, ordering, reduction, close và side effect chưa?
8. Logic/rule engine có test fact closure, duplicate, agenda, recursion và firing effects chưa?
9. Constraint solver có test SAT/UNSAT/UNKNOWN, objective, tolerance, timeout và nhiều nghiệm chưa?
10. DSL compiler có golden AST, type/name resolution, diagnostics và migration test chưa?
11. Desired-state controller có test default/null, field ownership, idempotence và convergence chưa?
12. Serialized AST, plan cache, checkpoint, workflow state và schema có version/migration strategy chưa?
13. Shadow/canary có cô lập toàn bộ side effect và dữ liệu nhạy cảm không?
14. Differential comparator có đúng semantics: ordered, multiset, tolerance, solution set hay final state không?
15. Benchmark có cùng snapshot, parameter class, warmup và concurrency không?
16. Security test có bao gồm TLS, auth, least privilege, secret resolution và redaction không?
17. Rollback/roll-forward, backup và recovery đã được diễn tập chưa?
18. Feature flag, deprecation và migration tool có owner, metric và thời hạn không?
19. Có provenance để liên kết execution với engine version, config và specification revision không?
20. Tiêu chí dừng rollout và thời điểm retire engine cũ đã rõ chưa?

Thay bộ thực thi hoặc nâng phiên bản công cụ là thay đổi đối với implementation, nhưng có thể ảnh hưởng semantics, dữ liệu, side effect và vận hành. Cần xác định contract trước, đánh giá nhiều chiều tương thích, kiểm tra artifact tồn tại qua lần deploy và chạy conformance/differential test trên input đại diện. Shadow, canary, observability và rollback giúp giới hạn tác động khi khác biệt xuất hiện. Chỉ kết luận nâng cấp an toàn khi kết quả và effect đáp ứng contract, security không suy giảm, persisted state có thể phục hồi và performance nằm trong ngưỡng đã đặt.
