# Kiểm tra khả năng giải thích, kiểm thử và tái hiện kết quả

## 1. Vì sao cần review ba khả năng này?

Lập trình khai báo mô tả kết quả, quan hệ hoặc trạng thái mong muốn; engine quyết định cách thực thi. Điều đó giúp tách ý định khỏi từng bước xử lý, nhưng cũng tạo ra một yêu cầu thiết kế: người review phải hiểu vì sao hệ thống tạo ra kết quả, kiểm tra được kết quả có đúng semantics và tái tạo được kết quả khi cần điều tra hoặc thay đổi engine.

Ba khả năng có quan hệ với nhau:

- **Khả năng giải thích (explainability):** Có thể lần từ ý định và dữ liệu tới kết quả, chỉ ra quy tắc hoặc phép biến đổi có ảnh hưởng.
- **Khả năng kiểm thử (testability):** Có thể tạo input có kiểm soát, kiểm tra semantics bằng oracle và phát hiện sai lệch.
- **Khả năng tái hiện (reproducibility):** Có thể chạy lại cùng đặc tả trên cùng bối cảnh dữ liệu và cấu hình để thu được kết quả tương đương.

Một hệ thống có nhiều log nhưng không giữ version và snapshot vẫn khó tái hiện. Một hệ thống có test pass nhưng không giải thích được một quyết định quan trọng vẫn khó được review. Một query có execution plan đẹp nhưng không có expected result độc lập thì chưa chứng minh tính đúng đắn.

## 2. Phạm vi của một design review

Review cần xem cả đặc tả, dữ liệu, engine và kết quả:

| Thành phần | Câu hỏi review |
| --- | --- |
| Intent/specification | Ý định nghiệp vụ được mô tả rõ và không mơ hồ chưa? |
| Data contract | Schema, null, unit, key và semantics có được xác định không? |
| Engine | Semantics thực thi và optimizer có được hiểu không? |
| Extension/connector | Hàm và nguồn ngoài có version, quyền và side effect rõ không? |
| Output | Kết quả có identity, ordering và meaning rõ không? |
| Evidence | Có trace, witness, plan hoặc provenance phù hợp không? |
| Tests | Có oracle độc lập và fixture đại diện không? |
| Replay | Có thể khôi phục đúng snapshot và execution context không? |

Không nên review chỉ bằng source text. Một đặc tả ngắn có thể tạo plan phức tạp, gọi nhiều connector hoặc phụ thuộc vào dữ liệu có semantics chưa rõ.

## 3. Phân biệt giải thích, kiểm thử và tái hiện

Ba khái niệm giải quyết ba loại câu hỏi:

| Khả năng | Câu hỏi chính | Bằng chứng điển hình |
| --- | --- | --- |
| Giải thích | Vì sao kết quả này xuất hiện? | Rule trace, query plan, provenance, model witness |
| Kiểm thử | Kết quả có đúng theo hợp đồng không? | Expected output, invariant, property, contract test |
| Tái hiện | Có thể chạy lại cùng điều kiện không? | Snapshot, specification version, engine/config manifest |

Một trace không phải expected result. Một expected result không phải execution manifest. Một manifest cũng không tự chứng minh kết quả đúng. Thiết kế tốt cần liên kết ba loại bằng chứng qua execution ID và version ổn định.

## 4. Đặt câu hỏi review theo đường đi từ intent tới output

Có thể xem execution như một chuỗi:

~~~text
Business intent
      |
      v
Declarative specification
      |
      v
Resolved model / logical plan
      |
      v
Optimized / physical execution
      |
      v
Result or state transition
      |
      v
Evidence, tests and replay manifest
~~~

Ở mỗi ranh giới, reviewer cần hỏi:

- Ý nghĩa nào được giữ lại?
- Thông tin nào bị chuẩn hóa hoặc loại bỏ?
- Có thể truy ngược về source location hoặc input identity không?
- Có thể kiểm tra độc lập bước chuyển đổi không?
- Phiên bản và cấu hình nào ảnh hưởng tới kết quả?

Nếu một bước biến đổi không thể quan sát hoặc kiểm tra, đó là khoảng trống trong thiết kế.

## 5. Giải thích ở nhiều tầng

Explainability không chỉ là một câu mô tả cuối cùng. Nên xem xét ít nhất bốn tầng:

1. **Intent:** Hệ thống đang cố đáp ứng yêu cầu nào?
2. **Semantics:** Điều kiện, kiểu dữ liệu, quy tắc và ràng buộc nào có hiệu lực?
3. **Execution:** Engine đã chọn plan hoặc rule path nào?
4. **Outcome:** Input nào đóng góp vào output, và kết quả thỏa invariant nào?

Không phải mọi người dùng đều cần cả bốn tầng. Người dùng nghiệp vụ cần lý do dễ hiểu; kỹ sư cần plan và diagnostics; auditor cần identity, version và evidence có thể kiểm tra.

## 6. Giải thích phải gắn với câu hỏi của người nhận

Một lời giải thích hữu ích trả lời câu hỏi cụ thể:

- Vì sao row này bị loại?
- Vì sao tổng này có giá trị như vậy?
- Vì sao solver chọn assignment này?
- Vì sao desired state chưa đạt?
- Vì sao query chậm sau khi thay đổi schema?
- Vì sao kết quả thay đổi giữa hai lần chạy?

Không trả về toàn bộ internal plan cho mọi người dùng. Hãy cung cấp mức chi tiết phù hợp với vai trò, đồng thời giữ execution ID để mở rộng điều tra khi có quyền.

## 7. Phân biệt logical plan và physical plan

Logical plan thể hiện phép biến đổi theo semantics của query. Physical plan thể hiện cách engine dự định thực hiện các phép biến đổi đó.

Ví dụ:

~~~text
Logical:
  Scan Orders
  Filter status = PAID
  Group by customer_id
  Sum total

Physical:
  Partitioned Scan
  Predicate Pushdown
  Partial Aggregate
  Exchange
  Final Aggregate
~~~

Review cần xác nhận physical plan giữ semantics của logical plan. Tối ưu hóa có thể đổi thứ tự hoặc cách thực hiện operator, nhưng không được làm thay đổi tập kết quả theo contract.

## 8. SQL: giải thích bằng query plan và semantics

Với SQL, reviewer nên xem:

- Projection và predicate thực tế.
- Join keys và join type.
- Grouping và aggregate.
- NULL semantics.
- Type coercion.
- Ordering và pagination.
- Estimated/actual cardinality.
- Index, partition pruning và connector pushdown.

Ví dụ:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

EXPLAIN cho biết engine dự kiến chạy query thế nào. EXPLAIN ANALYZE có thể cho số liệu thực tế nhưng thường thực thi query; cần kiểm tra tác dụng phụ và tải trước khi dùng trên môi trường production.

## 9. SQL: không giả định thứ tự nếu không yêu cầu

Một query không có ORDER BY không bảo đảm thứ tự output. Thứ tự vật lý, index hoặc plan có thể thay đổi giữa các lần chạy.

Nếu kết quả được phân trang hoặc so sánh snapshot, cần một thứ tự ổn định:

~~~sql
SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 100;
~~~

Tie-break bằng khóa ổn định giúp hai row cùng timestamp không đổi vị trí tùy ý. Review cũng cần xác định cách NULL được sắp xếp và liệu collation có ảnh hưởng hay không.

## 10. SQL: NULL và ba giá trị logic

SQL predicate có TRUE, FALSE và UNKNOWN. WHERE chỉ giữ row khi điều kiện là TRUE.

Ví dụ:

~~~sql
WHERE payment_status <> 'FAILED'
~~~

Nếu payment_status là NULL, biểu thức trả UNKNOWN nên row bị loại. Người review cần xác định đó có phải ý định nghiệp vụ hay không.

Test nên có riêng các trường hợp NULL, missing ở tầng ingestion, giá trị rỗng và giá trị không hợp lệ. Không gộp chúng thành một trạng thái “không có dữ liệu”.

## 11. SQL: review join và aggregate

Một tổng sai có thể đến từ join làm nhân bản row, không phải từ SUM.

Reviewer cần kiểm tra:

- Cardinality dự kiến của từng quan hệ.
- Key có unique không?
- Join có phải one-to-one hay one-to-many?
- COUNT(*) khác COUNT(column) ra sao khi NULL?
- DISTINCT có che giấu duplicate không?
- Group key có normalization hoặc collation không?

Tạo fixture nhỏ có một order với nhiều payment để xác nhận semantics. Nếu ý định chỉ là kiểm tra có payment thành công, EXISTS thường biểu đạt ý định rõ hơn join rồi loại duplicate bằng DISTINCT.

## 12. Java Stream: review pipeline và tính thuần

Java Stream mô tả pipeline các phép biến đổi. Reviewer cần nhận biết:

- Intermediate operation thường lazy.
- Terminal operation kích hoạt pipeline.
- Predicate/mapper có pure hay side effect?
- Collector có đúng semantics không?
- Encounter order có được bảo toàn không?
- Parallel execution có thay đổi hành vi không?

Ví dụ:

~~~java
List<OrderSummary> summaries = orders.stream()
    .filter(Order::isPaid)
    .map(this::toSummary)
    .toList();
~~~

Các predicate và mapper thuần giúp test độc lập, reasoning dễ hơn và giảm phụ thuộc vào thứ tự thực thi.

## 13. Java Stream: parallelism và ordering

Parallel stream có thể thực thi các phần tử theo thứ tự khác nhau. Với ordered stream, một số terminal operation như forEachOrdered có thể giữ encounter order, nhưng điều đó có thể ảnh hưởng hiệu năng.

Review cần xác định:

- Kết quả có phụ thuộc thứ tự không?
- Collector có associative và phù hợp parallel không?
- Có shared mutable state không?
- Có race condition hoặc side effect không?
- Comparator có tie-break ổn định không?

Không dùng logging order làm bằng chứng về thứ tự nghiệp vụ. Nếu thứ tự có ý nghĩa, mô hình hóa nó rõ trong dữ liệu và operation.

## 14. Logic programming: giải thích bằng proof hoặc derivation

Trong logic programming, một kết luận được suy ra từ facts và rules. Một hệ thống có khả năng giải thích nên cho biết:

- Fact nào được dùng.
- Rule ID/version nào kích hoạt.
- Binding của biến.
- Nhánh suy luận tạo ra kết luận.
- Fact nào bị phủ định hoặc không tồn tại theo semantics engine.

Ví dụ:

~~~text
eligible(alice)
  <- employee(alice)
  <- trained(alice)
  <- available(alice, MON)
~~~

Proof trace giải thích vì sao engine suy ra eligible(alice). Nó không chứng minh fact nguồn là chính xác; nguồn và thời điểm hiệu lực của fact vẫn cần được xác minh.

## 15. Logic: kiểm tra closed-world và negation

Một rule như:

~~~text
eligible(Person) if employee(Person)
  and not blocked(Person)
~~~

có thể dựa trên negation-as-failure: không tìm thấy blocked(Person) được xem là đủ để áp dụng rule theo semantics engine.

Review phải hỏi nguồn blocked đã đầy đủ và đồng bộ chưa. Nếu nguồn lỗi hoặc chưa tải, việc “không thấy fact” không nên tự động bị hiểu là “fact sai” khi hệ thống cần open-world semantics.

Test cần phân biệt fact vắng mặt, nguồn chưa sẵn sàng và lỗi truy cập nguồn.

## 16. Constraint solver: giải thích status và witness

Với constraint solver, output quan trọng không chỉ là assignment. Cần ghi rõ:

- SAT: SAT solver tìm được model thỏa công thức; FEASIBLE thường là trạng thái của solver tối ưu hóa đã tìm được phương án hợp lệ.
- UNSAT/INFEASIBLE: không có nghiệm theo model đã gửi.
- OPTIMAL: solver đã chứng minh phương án đạt objective tối ưu theo model.
- UNKNOWN/TIMEOUT: chưa có kết luận theo ngân sách đã cấp.

Một model witness cho thấy assignment cụ thể. Reviewer cần kiểm tra witness bằng evaluator độc lập để xác nhận các invariant nghiệp vụ quan trọng.

## 17. Constraint solver: giải thích tối ưu và vô nghiệm

Nếu có objective, cần phân biệt incumbent tốt nhất hiện tại với nghiệm đã được chứng minh tối ưu. Ghi objective value, bound và solver status nếu engine cung cấp.

Nếu UNSAT, unsat core có thể khoanh vùng nhóm constraint mâu thuẫn. Core không nhất thiết là tập nhỏ nhất và không tự quyết định yêu cầu nào cần sửa.

Mỗi constraint nên có ID ổn định, mô tả nghiệp vụ và source location để reviewer lần về đặc tả gốc.

## 18. DSL: giữ liên kết từ source tới execution

DSL thường được parse và compile qua nhiều biểu diễn:

~~~text
DSL source
    |
    v
AST
    |
    v
Typed IR
    |
    v
Logical plan
    |
    v
Physical plan
~~~

Review cần source map hoặc metadata để từ operator trong plan lần về biểu thức, file và dòng trong DSL. Khi compiler normalize hoặc rewrite, mapping cần giữ được nhiều source location nếu một operator xuất phát từ nhiều biểu thức.

Một DSL dễ review nên có grammar rõ, type checking sớm và diagnostics chỉ đúng vị trí.

## 19. Desired state: giải thích diff và reconciliation

Desired-state system cần cho biết:

- Desired generation/version nào đang được áp dụng?
- Observed state được đọc lúc nào?
- Difference nào được phát hiện?
- Action nào được lên kế hoạch?
- Action có thành công không?
- Lần reconcile nào xác nhận trạng thái đạt yêu cầu?

Ví dụ:

~~~text
Desired replicas: 4
Observed replicas: 2
Difference: +2 replicas
Action: request scale-up
Result: accepted
Next observation: replicas = 4
Condition: Ready
~~~

Một status Ready cần phản ánh observed state đã được xác nhận theo semantics contract, không chỉ là request thay đổi đã được gửi.

## 20. Testability bắt đầu từ ranh giới rõ ràng

Một thiết kế dễ kiểm thử thường tách phần diễn giải và quyết định thuần khỏi adapter thực hiện I/O:

~~~text
Input data + specification
          |
          v
Pure evaluation / planning
          |
          v
Decision or execution plan
          |
          v
Adapters: database, API, filesystem, broker
~~~

Pure core có thể kiểm thử bằng fixture mà không cần database hoặc network. Adapter được kiểm thử riêng với contract và failure behavior.

Không nên mock mọi thứ đến mức test chỉ xác nhận implementation gọi đúng mock. Cần integration test chứng minh adapter thực sự tương tác đúng với hệ thống ngoài.

## 21. Test seams và dependency injection

Test seam là ranh giới cho phép thay một dependency bằng fixture hoặc implementation kiểm thử.

Các dependency nên được kiểm soát rõ:

- Clock.
- Random generator.
- Data source.
- Connector.
- Function registry.
- Solver backend.
- External API.
- Desired-state store.

Dependency injection giúp thay dependency trong test mà không thay semantics. Không truyền một service object lớn có nhiều quyền nếu evaluator chỉ cần một interface đọc dữ liệu nhỏ.

## 22. Xây dựng test oracle độc lập

Oracle xác định output đúng cho input đã cho. Một oracle yếu có thể lặp lại cùng bug với implementation.

Nguồn oracle có thể là:

- Expected result được domain owner xác nhận.
- Reference evaluator đơn giản.
- Invariant nghiệp vụ.
- Tính toán thủ công trên fixture nhỏ.
- Kết quả đã được đối soát từ hệ thống tin cậy.

Không chỉ gọi cùng implementation hai lần rồi so sánh kết quả. Với một query optimizer, hãy so optimized plan với evaluator tham chiếu độc lập hoặc một plan không dùng rewrite đang được kiểm tra.

## 23. Golden test và snapshot test

Golden test lưu input và expected output đã được review. Chúng hữu ích khi output có cấu trúc phức tạp hoặc compiler sinh IR.

Cần kiểm soát:

- Version fixture.
- Chuẩn hóa ordering nếu thứ tự không có ý nghĩa.
- Loại bỏ timestamp hoặc identifier ngẫu nhiên khỏi snapshot.
- Review diff khi expected output thay đổi.
- Không tự động chấp nhận snapshot mới chỉ để làm test pass.

Snapshot test cho thấy output đã thay đổi; nó không tự xác định thay đổi đó đúng hay sai.

## 24. Property-based testing

Property-based testing sinh nhiều input để kiểm tra invariant tổng quát.

Ví dụ với phép lọc:
- Mọi phần tử output đều đến từ input; với bag semantics, multiplicity của một phần tử không tăng qua filter.
- Mọi phần tử output đều thỏa predicate.
- Không có phần tử nào bị nhân bản nếu semantics là set.
- Thứ tự encounter được giữ nếu API cam kết ordered behavior.

Với desired state:
- Khi observed state bằng desired state, planner không tạo action thay đổi.
- Một plan áp dụng thành công rồi reconcile lại không tiếp tục tạo cùng action.

Property cần phát biểu bằng semantics, không sao chép trực tiếp thuật toán nội bộ.

## 25. Metamorphic testing

Metamorphic testing kiểm tra quan hệ giữa nhiều lần chạy khi không dễ biết expected output đầy đủ.

Ví dụ:
- Hoán vị input không làm thay đổi kết quả của phép tổng hợp có semantics không phụ thuộc thứ tự và có phép toán associative phù hợp; với floating-point, so sánh theo tolerance đã định.
- Thêm một row không thỏa predicate không làm thay đổi output của filter.
- Chuyển đổi đơn vị sang đơn vị khác rồi chuẩn hóa về cùng đơn vị phải giữ giá trị trong sai số cho phép.
- Chạy reconciliation lần hai sau khi đã đạt desired state không tạo thêm mutation.

Phải xác định điều kiện áp dụng. Hoán vị input không được kỳ vọng giữ nguyên output nếu query có LIMIT mà không có ordering ổn định.

## 26. Differential testing

Differential testing so sánh hai implementation hoặc hai execution path trên cùng input:

- Interpreter và compiled DSL.
- SQL backend và reference evaluator.
- Sequential Stream và parallel Stream.
- Solver encoding mới và encoding tham chiếu.
- Optimizer bật và tắt.
- Controller version cũ và mới.

So sánh theo output key, semantics NULL, duplicate và ordering. Nếu chỉ so row count, hai output khác nhau nhưng có cùng cardinality vẫn có thể lọt qua.

## 27. Mutation testing

Mutation testing cố ý tạo thay đổi nhỏ trong đặc tả hoặc implementation để kiểm tra test có phát hiện sai lệch không.

Ví dụ mutation:
- Đổi >= thành >.
- Bỏ một predicate.
- Đổi INNER JOIN thành LEFT JOIN.
- Bỏ một constraint.
- Đảo chiều minimize/maximize.
- Thay unit conversion factor.
- Bỏ security predicate tenant.

Nếu suite vẫn pass, test có thể thiếu case biên hoặc oracle không đủ độc lập.

Không phải mutation nào cũng hợp lệ về cú pháp; cần phân biệt mutant tương đương với mutant có thể làm thay đổi semantics.

## 28. Model-based testing cho desired state

Với controller, xây một model đơn giản mô tả state transition mong đợi:

~~~text
Observed != Desired
       |
       v
Plan action
       |
       v
Apply action
       |
       v
Observe again
       |
       v
Desired == Observed?
   |             |
  yes            no
   |             |
  Ready       Reconcile again
~~~

Test các tình huống:
- Action thành công.
- Action thất bại tạm thời.
- Action thành công nhưng quan sát bị trễ.
- External actor thay đổi state.
- Spec đổi giữa hai vòng reconcile.
- Controller restart sau khi gửi action.

Model kiểm thử cần bao gồm eventual consistency và retry, không giả định external system cập nhật tức thời.

## 29. Kiểm thử tính xác định

Một hệ thống deterministic cho cùng input và cùng execution context tạo cùng kết quả theo contract.

Những nguồn nondeterminism thường gặp:
- Current time.
- Randomness.
- Unordered collection.
- Concurrent race.
- Floating-point reduction order.
- External API thay đổi.
- Database snapshot khác nhau.
- Locale, timezone hoặc collation.
- Solver seed hoặc heuristic.

Review cần xác định nguồn nào được phép nondeterministic và nguồn nào phải được cố định hoặc ghi nhận.

## 30. Floating-point và thứ tự phép tính

Phép cộng floating-point không associative trong thực tế do rounding:

~~~text
(a + b) + c
~~~

có thể khác:

~~~text
a + (b + c)
~~~

Parallel aggregation có thể gom nhóm phép cộng theo thứ tự khác sequential execution. Nếu domain yêu cầu số tiền chính xác, dùng decimal/fixed-point với scale và rounding policy rõ ràng.

Nếu floating-point là phù hợp, test nên dùng tolerance được xác định theo domain thay vì so sánh bitwise không cần thiết.

## 31. Clock, timezone và randomness

Không để logic cần tái hiện tự đọc clock toàn cục hoặc tạo random không có seed được kiểm soát.

Thay vào đó, truyền:
- Clock hoặc evaluation timestamp.
- Timezone và calendar policy.
- Random seed hoặc random source.
- Locale/collation khi có ảnh hưởng.

Ví dụ một rule “quá hạn” cần biết thời điểm đánh giá và timezone của deadline. Chỉ lưu ngày chạy test là chưa đủ để tái tạo quyết định ở biên ngày.

## 32. Hermetic test và external dependency

Hermetic test không phụ thuộc vào dịch vụ ngoài không được kiểm soát.

Để tạo test ổn định:
- Dùng fixture hoặc container/service test có version cố định.
- Stub clock và external API khi kiểm tra logic thuần.
- Dùng contract test riêng cho adapter.
- Kiểm soát schema, collation và timezone của database test.
- Không dựa vào dữ liệu production đang thay đổi.
- Không dùng credential production trong test.

Một test cần xác nhận integration thật vẫn phải có integration environment; mục tiêu là cố định các dependency để kết quả có thể hiểu và tái lập.

## 33. Snapshot dữ liệu và transaction boundary

Cùng query trên hai snapshot khác nhau có thể cho kết quả khác dù specification không đổi.

Replay manifest nên chỉ ra:
- Snapshot ID hoặc transaction timestamp.
- Source partition và offset.
- CDC watermark.
- Isolation level.
- Read timestamp nếu database hỗ trợ.
- Các nguồn dữ liệu ngoài và version tương ứng.

Nếu nhiều source không có snapshot chung, ghi rõ consistency boundary và giới hạn của replay. Không tuyên bố tái hiện chính xác khi dữ liệu nguồn chỉ được lấy gần cùng thời điểm.

## 34. Execution manifest cho replay

Một manifest tối thiểu có thể gồm:

~~~yaml
execution_id: exec-20261209-0042
specification:
  id: monthly-revenue
  version: 7
  hash: sha256:...
inputs:
  orders_snapshot: orders-snap-20261208
  payments_offset: partition-set-1842
runtime:
  engine_version: 4.2.1
  connector_versions:
    orders: 2.3.0
    payments: 1.8.4
  function_library: 5.1.0
settings:
  timezone: Asia/Ho_Chi_Minh
  locale: vi-VN
  random_seed: 481516
~~~

Manifest cần bổ sung những yếu tố thực sự ảnh hưởng semantics của hệ thống. Không đưa secret hoặc raw credential vào manifest; dùng reference có quyền truy cập được kiểm soát.

## 35. Version hóa cả function, connector và optimizer

Specification version một mình chưa đủ. Kết quả có thể đổi khi:
- Function implementation thay đổi.
- Connector đổi cách parse hoặc pushdown.
- Database collation thay đổi.
- Optimizer rewrite thay đổi.
- Solver version hoặc seed thay đổi.
- Schema registry resolution thay đổi.

Replay cần pin version hoặc ghi nhận chính xác implementation được dùng. Nếu không thể pin một thành phần bên ngoài, phải ghi rõ giới hạn và giữ đủ input/response evidence để điều tra.

## 36. Reproducibility không đồng nghĩa giữ nguyên physical plan

Optimizer có thể chọn physical plan khác mà vẫn giữ semantics. Một replay có thể được xem là tương đương nếu output và các guarantee được công bố vẫn giống nhau, dù operator order hoặc parallelism khác.

Phân biệt:
- **Bitwise reproducibility:** Output bytes giống hệt.
- **Semantic reproducibility:** Output tương đương theo contract.
- **Operational reproducibility:** Có thể tái tạo execution path đủ gần để phân tích performance hoặc failure.

Review cần xác định loại guarantee thực sự cần. Không yêu cầu bitwise equality nếu output chứa timestamp hoặc thứ tự không có ý nghĩa; cũng không chấp nhận semantic drift chỉ vì số row giống nhau.

## 37. Replay phải kiểm soát side effect

Chạy lại một query đọc thường ít rủi ro hơn chạy lại command ghi hoặc function gửi request.

Replay mode cần:
- Tắt hoặc giả lập write side effect.
- Dùng idempotency key khi phải gọi command.
- Gửi output tới sink cô lập.
- Giữ external calls ở chế độ mock/recorded response khi phù hợp.
- Phân biệt dry-run với apply.
- Ghi rõ replay có thể thay đổi trạng thái ngoài hay không.

Không chạy lại một workflow production chỉ để tái hiện lỗi nếu nó có thể gửi thanh toán, thông báo hoặc tạo resource lần nữa.

## 38. Thiết kế test cho side effect và transaction

Với operation có side effect, kiểm tra:
- Quyền thực hiện action.
- Số lần action được gọi.
- Idempotency khi retry.
- Transaction boundary.
- Outbox/inbox behavior.
- Compensation khi một bước thất bại.
- Kết quả khi timeout xảy ra sau khi hệ thống ngoài đã nhận request.

Không giả định timeout đồng nghĩa request chưa được xử lý. Test cần bao gồm trường hợp kết quả bên ngoài chưa rõ và reconciliation xác định trạng thái cuối.

## 39. Failure injection và kiểm thử khả năng phục hồi

Một thiết kế dễ review cần cho phép mô phỏng lỗi tại ranh giới:
- Source timeout.
- Connector trả dữ liệu không hợp lệ.
- UDF vượt thời gian.
- Solver trả UNKNOWN.
- Database transaction rollback.
- Broker gửi duplicate.
- Controller restart.
- Policy thay đổi giữa prepare và execute.

Test xác nhận hệ thống báo trạng thái đúng, giải phóng tài nguyên và có thể tiếp tục hoặc phục hồi theo contract.

## 40. Performance cũng cần giải thích và tái hiện

Khi review performance, lưu:
- Input size và data distribution.
- Query/spec version.
- Physical plan.
- Estimated và actual cardinality.
- CPU, memory, spill và network.
- Concurrency và workload class.
- Cache warm/cold state.
- Engine/connector version.

Một benchmark không ghi input distribution hoặc cache state khó so sánh giữa hai version. Không dùng một con số latency đơn lẻ làm kết luận về scalability.

## 41. Test dữ liệu biên và phân phối thực tế

Fixture nên bao gồm:
- Empty input.
- Một record.
- Duplicate key.
- NULL và missing.
- Giá trị min/max.
- Unicode và collation.
- Timestamp ở biên timezone/daylight policy.
- Enum chưa biết.
- Cardinality lệch.
- Dữ liệu đến muộn.
- Record sai schema.
- Nhiều tenant.

Bộ fixture nhỏ giúp test nhanh; bộ dữ liệu đại diện giúp kiểm tra behavior với skew và cardinality thật. Hai loại có vai trò khác nhau.

## 42. Security và privacy trong explainability

Explainability có thể vô tình tiết lộ dữ liệu:
- Giá trị row bị loại.
- Join key nhạy cảm.
- Predicate chứa secret.
- Constraint mô tả policy nội bộ.
- Solver witness chứa thông tin cá nhân.
- Replay manifest tham chiếu dữ liệu hạn chế.

Thiết kế cần phân quyền theo vai trò, redact dữ liệu, giới hạn retention và audit việc truy cập evidence. Có thể cung cấp lý do ở mức khái quát cho người dùng và giữ row-level provenance cho người có quyền.

## 43. Thiết kế diagnostics có cấu trúc

Diagnostics nên có machine-readable fields:
- Error/warning code.
- Execution ID.
- Specification ID/version.
- Source location.
- Operator/function ID.
- Input/source reference.
- Expected/actual type hoặc state.
- Retryability.
- Suggested next investigation.

Thông điệp “query failed” không đủ. Nhưng cũng không trả raw stack trace hoặc payload nhạy cảm cho caller không có quyền.

## 44. Review test pyramid và coverage theo rủi ro

Một bộ test có thể gồm:

| Tầng | Mục tiêu |
| --- | --- |
| Unit | Predicate, function thuần, transformation |
| Property/model | Invariant và state transition |
| Contract | Schema, API, event và consumer expectation |
| Integration | Database, connector, solver, broker |
| Replay | Cùng snapshot và manifest |
| Acceptance | Kết quả theo yêu cầu nghiệp vụ |
| Performance/resilience | Tải, timeout và phục hồi |

Không đánh giá chất lượng chỉ bằng line coverage. Một test có thể chạy qua mọi dòng nhưng không kiểm tra đúng invariant hoặc không có oracle đáng tin.

## 45. Review tiêu chí chấp nhận trước khi triển khai

Acceptance criteria nên đo được:
- Với fixture X, output phải bằng Y theo semantics Z.
- Mọi output row phải có source lineage hoặc lý do nguồn phù hợp.
- Nghiệm solver phải thỏa các invariant đã công bố.
- Khi desired state đạt, lần reconcile tiếp theo không tạo mutation mới.
- Cùng manifest và snapshot phải cho semantic-equivalent output.
- Khi connector timeout, execution phải trả trạng thái có thể phân biệt với empty result.
- Khi policy từ chối, không có dữ liệu bị trả về hoặc side effect xảy ra.

Tránh tiêu chí như “chạy đúng”, “dễ debug” hoặc “ổn định” nếu không nêu cách xác minh.

## 46. Scorecard cho design review

Có thể chấm từng chiều theo mức:

| Mức | Ý nghĩa |
| --- | --- |
| 0 — Chưa có | Không có cơ chế hoặc bằng chứng |
| 1 — Thủ công | Có thể làm nhưng phụ thuộc người vận hành |
| 2 — Có cấu trúc | Có ID, version, test và tài liệu cơ bản |
| 3 — Tự động | Có CI gate, replay hoặc diagnostics tích hợp |
| 4 — Có kiểm chứng | Có oracle độc lập, failure tests và audit định kỳ |

Đánh giá riêng:
- Explainability.
- Testability.
- Reproducibility.
- Determinism.
- Side-effect control.
- Operational diagnostics.

Điểm số giúp phát hiện khoảng trống, không thay thế quyết định dựa trên mức độ rủi ro. Một hệ thống xử lý tiền hoặc policy nhạy cảm cần mức bằng chứng cao hơn một báo cáo nội bộ ít ảnh hưởng.

## 47. Các dấu hiệu thiết kế khó review

Cần xem xét lại khi:
- Một query phụ thuộc vào clock hoặc randomness ẩn.
- Function trong predicate có side effect.
- Không có stable ID cho operator, rule hoặc constraint.
- Không thể biết source snapshot đã dùng.
- Test chỉ kiểm tra parser hoặc số row.
- Golden snapshot được cập nhật tự động mà không review.
- Solver output không phân biệt feasible và optimal.
- Desired-state controller không ghi generation đã reconcile.
- Optimizer có thể loại security/business predicate mà không có invariant test.
- Replay có thể ghi dữ liệu hoặc gọi external API thật.
- Không có consumer inventory trước khi xóa field.

Đây là dấu hiệu cần điều tra, không phải mọi trường hợp đều là lỗi. Reviewer cần xác định tác động và bằng chứng bù đắp.

## 48. Quy trình review từ đầu đến quyết định

Một buổi review có thể đi theo thứ tự:

1. Đọc intent và acceptance criteria.
2. Kiểm tra data contract và semantics.
3. Lần qua logical model/plan.
4. Xem execution, side effect và external dependency.
5. Xác định explainability evidence.
6. Kiểm tra test seams và oracle.
7. Kiểm tra replay manifest và determinism.
8. Đánh giá failure, security và resource behavior.
9. Ghi rủi ro, owner và điều kiện chấp nhận.
10. Chốt quyết định: approve, approve with conditions hoặc revise.

Mỗi finding cần có severity, evidence, impact, owner và cách xác minh sau khi sửa.

## 49. Ví dụ tổng hợp: review báo cáo doanh thu

Đặc tả:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Reviewer đặt câu hỏi:

- total là trước hay sau thuế?
- Currency có đồng nhất không?
- Có refund hoặc partial payment không?
- status NULL được xử lý thế nào?
- Snapshot orders được chốt tại thời điểm nào?
- customer_id có bao gồm tenant scope không?
- Kết quả có ordering hay chỉ là set?
- Có thể lần từ revenue về member order IDs không?
- Có fixture với duplicate, refund và NULL không?
- Có reference calculation độc lập không?

Một acceptance test có thể dùng fixture nhỏ:

~~~text
Orders:
O1, C1, PAID, 100.00 USD
O2, C1, PAID,  50.00 USD
O3, C1, REFUNDED, 20.00 USD

Expected:
C1 -> 150.00 USD
~~~

Fixture này chỉ hợp lệ nếu business contract quy định refunded order không được cộng vào doanh thu và mọi total đều cùng currency, cùng tax semantics. Nếu nghiệp vụ có partial refund hoặc nhiều currency, cần mở rộng model và expected result thay vì âm thầm áp dụng giả định.

## 50. Ví dụ tổng hợp: review solver phân công ca

Model có biến assigned[day] và constraint availability, coverage, rest time.

Reviewer cần yêu cầu:
- Mỗi constraint có ID và mô tả nghiệp vụ.
- Mỗi assignment trả về có thể được evaluator độc lập kiểm tra.
- UNSAT có diagnostics hoặc unsat core nếu backend hỗ trợ.
- OPTIMAL phân biệt với FEASIBLE.
- Objective và weight có đơn vị, priority rõ.
- Seed, solver version và time budget được ghi.
- Fixture có zero, one và multiple solutions.
- Khi input availability thay đổi, property/invariant nào phải luôn giữ?

Một assignment hợp lệ theo model chưa đủ nếu model thiếu constraint về nghỉ giữa ca. Review phải đối chiếu model với policy nghiệp vụ và có owner xác nhận.

## 51. Ví dụ tổng hợp: review desired-state controller

Desired state yêu cầu replicas=4. Controller quan sát replicas=2 và tạo action scale-up.

Reviewer cần xác minh:
- Spec version và generation nào được đọc?
- Observed state có resource version nào?
- Action có idempotent không?
- Retry sau timeout có tạo scale-up lặp không?
- Khi external actor đổi replicas về 3, controller có reconcile lại không?
- Khi spec đổi thành replicas=5 giữa lúc action đang chạy, stale action có bị áp dụng sai không?
- Sau khi đạt 4, lần reconcile tiếp theo có no-op không?

Test nên mô phỏng API trả timeout sau khi đã nhận request, controller restart và observed state đến trễ. Điều đó kiểm tra được cả explainability lẫn khả năng phục hồi.

## 52. Checklist cuối cùng

Trước khi approve thiết kế, xác minh:

- Intent và semantics có thể diễn đạt không mơ hồ?
- Input/output contract có version và owner?
- Có thể giải thích kết quả ở mức phù hợp với người dùng và operator?
- Query/rule/constraint/desired-state có stable IDs hoặc source mapping?
- Có witness, provenance, plan hoặc reconciliation evidence?
- Có oracle độc lập và acceptance criteria đo được?
- Test bao phủ NULL, missing, duplicate, boundary và unknown values?
- Có property, metamorphic hoặc differential tests ở nơi phù hợp?
- Clock, randomness, timezone, locale và ordering được kiểm soát?
- Snapshot và external dependency có thể tái lập?
- Manifest ghi specification, schema, engine, connector và function versions?
- Replay có ngăn side effect ngoài ý muốn?
- Có test failure, timeout, retry và cancellation?
- Security/privacy của diagnostics và evidence được bảo vệ?
- Performance benchmark ghi workload và input distribution?
- Có owner cho từng finding và điều kiện trước khi release?

## Kết luận

Một thiết kế khai báo có thể review tốt khi người khác hiểu được ý định, lần được đường đi tới kết quả, kiểm tra được semantics bằng oracle độc lập và tái chạy được trong một execution context đã xác định. SQL cần query semantics và plan; Java Stream cần pipeline thuần và ordering rõ; logic cần proof trace; constraint solver cần witness cùng status tối ưu; DSL cần source mapping; desired-state controller cần diff và reconciliation evidence.

Hãy coi explainability, testability và reproducibility là thuộc tính kiến trúc ngay từ đầu. Stable IDs, versioned contracts, pure evaluation boundaries, test fixtures, independent oracles và replay manifests làm cho kết quả dễ kiểm chứng hơn. Khi các bằng chứng này được gắn với acceptance criteria và review ownership, quyết định thiết kế có thể được đánh giá, giải thích và duy trì qua các lần thay đổi engine hoặc dữ liệu.
