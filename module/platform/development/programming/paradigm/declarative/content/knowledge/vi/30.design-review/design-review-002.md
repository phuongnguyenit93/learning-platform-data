# Chọn mức biểu đạt đủ cho miền bài toán và người sử dụng

Khi thiết kế một hệ thống khai báo, câu hỏi quan trọng không phải là ngôn ngữ nào có nhiều tính năng nhất. Câu hỏi là mức biểu đạt nào mô tả đúng miền bài toán, vừa sức với người sử dụng và vẫn giữ được khả năng kiểm soát khi hệ thống phát triển. Một truy vấn dữ liệu thường phù hợp với SQL; một phép biến đổi collection trong bộ nhớ có thể phù hợp với Java Stream; một tập quan hệ suy diễn có thể cần logic rules; một bài toán tìm nghiệm cần constraint solver; một miền nghiệp vụ lặp lại nhiều có thể đáng đầu tư DSL; còn quản lý hạ tầng thường phù hợp với desired-state configuration.

Chọn mức biểu đạt quá thấp khiến người viết phải mô tả nhiều bước cơ học, tự quản lý dependency và dễ lặp lại logic. Chọn mức quá cao hoặc quá chuyên biệt có thể tạo thêm grammar, compiler, tooling, runtime và gánh nặng đào tạo mà miền bài toán không cần. Một abstraction tốt làm cho ý định quan trọng trở nên rõ ràng, giới hạn được hành vi không mong muốn và để engine đảm nhận phần thực thi phù hợp.

Bài review này đưa ra cách đánh giá theo domain fit, người đọc, semantics, khả năng tối ưu, kiểm thử, bảo mật, vận hành và chi phí thay đổi. Kết quả review nên là một quyết định có lý do, các giới hạn được công bố và một đường lui khi giả định ban đầu không còn đúng.

## 1. Bắt đầu từ vấn đề, không bắt đầu từ công nghệ

Trước khi chọn SQL, Java Stream, logic/constraint, DSL hoặc desired state, hãy viết lại vấn đề bằng ngôn ngữ nghiệp vụ:

- Đầu vào là dữ liệu nào và ai sở hữu dữ liệu?
- Kết quả cần tạo là tập bản ghi, giá trị tính toán, kết luận logic, nghiệm tối ưu hay trạng thái hệ thống?
- Điều kiện nào phải luôn đúng?
- Ai viết hoặc sửa specification: developer, analyst, operator hay end user?
- Specification chạy một lần, theo request, theo batch hay liên tục khi dữ liệu đổi?
- Có side effect nào được phép xảy ra?
- Điều gì phải giải thích được khi kết quả sai?

Ví dụ, câu “tìm các đơn hàng đủ điều kiện giao nhanh” còn quá mơ hồ. Cần biết điều kiện nằm trong database hay dữ liệu đã ở bộ nhớ; quy tắc có phụ thuộc quan hệ nhiều bước không; có phải tìm lịch giao tối ưu không; và người vận hành có cần chỉnh quy tắc mà không phát hành code không.

Một lựa chọn công nghệ chỉ có ý nghĩa sau khi những câu hỏi đó được trả lời.

## 2. Xác định loại kết quả mà miền bài toán cần

Hình dạng kết quả thường gợi ý abstraction phù hợp:

| Loại kết quả | Câu hỏi trung tâm | Mức biểu đạt thường phù hợp |
|---|---|---|
| Tập hàng hoặc phép tổng hợp | Hàng nào thỏa điều kiện? | SQL/relational query |
| Collection đã có trong bộ nhớ | Biến đổi các phần tử ra sao? | Java Stream |
| Kết luận từ các quan hệ và quy tắc | Điều gì suy ra từ các fact? | Logic/rule engine |
| Một hay nhiều nghiệm thỏa điều kiện | Giá trị nào thỏa tất cả ràng buộc? | Constraint solver |
| Quy tắc trong một ngôn ngữ nghiệp vụ lặp lại | Người dùng cần diễn đạt khái niệm nào? | DSL |
| Trạng thái hệ thống cần đạt | Hệ thống hiện tại khác trạng thái mong muốn ra sao? | Desired-state configuration/controller |

Đây là gợi ý, không phải luật cứng. Một ứng dụng có thể dùng SQL để lấy dữ liệu, Java để điều phối, rule engine để suy luận và controller để hội tụ trạng thái. Điều cần review là ranh giới giữa các phần và hợp đồng dữ liệu khi chuyển qua lại.

## 3. Phân biệt specification với execution mechanism

Một biểu thức khai báo mô tả ý nghĩa; engine quyết định cách thực thi. Cần đánh giá riêng:

1. Specification có diễn đạt đúng ý định không?
2. Executor có thực hiện đúng semantics không?
3. Runtime có đáp ứng latency, throughput, resource và consistency không?
4. Người vận hành có quan sát và chẩn đoán được hành vi không?

SQL mô tả quan hệ kết quả, nhưng database có thể chọn index scan, hash join hoặc parallel plan. Java Stream mô tả pipeline, nhưng runtime quyết định cách duyệt tuần tự hay song song. Desired state mô tả mục tiêu, còn controller lặp lại reconcile cho tới khi trạng thái hội tụ.

Đừng chọn abstraction chỉ vì cú pháp ngắn. Hãy xem semantics và physical behavior mà nó cho phép engine thực hiện.

## 4. SQL: phù hợp khi dữ liệu có cấu trúc quan hệ

SQL là lựa chọn tự nhiên khi dữ liệu nằm trong relational database và yêu cầu chủ yếu là:

- Lọc hàng theo predicate.
- Join các quan hệ.
- Group và aggregate.
- Sort, paginate và window.
- Cập nhật dữ liệu trong transaction.
- Dùng index, statistics và optimizer của database.

Ví dụ:

~~~sql
SELECT customer_id, SUM(total) AS paid_total
FROM orders
WHERE status = 'PAID'
  AND total > 500000
GROUP BY customer_id
ORDER BY customer_id;
~~~

Ưu điểm là mô tả gần với mô hình dữ liệu, optimizer có thể đẩy phép lọc xuống nơi dữ liệu nằm và transaction cung cấp semantics nhất quán. SQL cũng có hệ sinh thái tooling, explain plan, migration và monitoring trưởng thành.

SQL kém phù hợp hơn khi quy tắc chủ yếu là suy diễn logic phức tạp, tìm nghiệm combinatorial hoặc mô tả desired state qua nhiều hệ thống. Có thể biểu diễn nhiều thứ bằng stored procedure hoặc recursive query, nhưng việc làm được không đồng nghĩa đó là abstraction dễ hiểu nhất.

## 5. Java Stream: phù hợp với phép biến đổi dữ liệu trong bộ nhớ

Java Stream hữu ích khi:

- Nguồn dữ liệu đã được nạp vào application.
- Phép tính là filter/map/sort/group/reduce.
- Người viết là developer quen Java.
- Cần composition với kiểu dữ liệu và API Java.
- Workload hữu hạn hoặc được cung cấp qua một Stream source có lifecycle rõ.

Ví dụ:

~~~java
Map<String, BigDecimal> paidTotals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.mapping(
            Order::total,
            Collectors.reducing(
                BigDecimal.ZERO,
                BigDecimal::add
            )
        )
    ));
~~~

Java Stream tận dụng type system, lambda và thư viện sẵn có. Nó phù hợp cho logic biến đổi ở application layer, đặc biệt khi dữ liệu đã ở bộ nhớ và kích thước có giới hạn.

Không nên tải hàng triệu bản ghi từ database về chỉ để dùng Stream nếu database có thể lọc và aggregate hiệu quả hơn. Stream API cũng không tự cung cấp transaction, distributed execution hoặc backpressure protocol cho event stream vô hạn.

## 6. Logic rules: phù hợp khi cần suy diễn quan hệ

Logic/rule engine phù hợp khi kết quả phụ thuộc vào một mạng lưới quan hệ và quy tắc có thể suy ra thêm fact:

~~~text
eligible_for_express(X) :-
    order(X),
    paid(X),
    in_stock(X),
    address_supported(X).
~~~

Ưu điểm:

- Quan hệ và quy tắc được thể hiện trực tiếp.
- Có thể suy diễn nhiều kết luận từ cùng fact.
- Quy tắc có thể được tổ chức thành các lớp.
- Có thể giải thích kết luận bằng các fact/rule hỗ trợ.

Chi phí cần xem xét:

- Semantics của negation và missing facts.
- Recursion, termination và rule conflict.
- Incremental update/retraction.
- Thứ tự hoặc số lượng kết luận.
- Khả năng debug khi nhiều rule cùng kích hoạt.

Nếu bài toán chỉ là lọc vài field trong bảng, rule engine có thể tạo thêm runtime và mô hình dữ liệu không cần thiết.

## 7. Constraint solver: phù hợp khi cần tìm nghiệm

Constraint programming mô tả miền giá trị và điều kiện mà nghiệm phải thỏa:

~~~text
shift[worker, day] in {0, 1}

Each worker:
  assigned_shifts <= availability

Each day:
  assigned_workers >= required_staff

Each worker:
  total_shifts <= max_shifts
~~~

Solver tìm một hoặc nhiều cách gán giá trị thỏa ràng buộc, hoặc tối ưu một objective function. Đây là lựa chọn phù hợp cho scheduling, allocation, routing và planning có nhiều ràng buộc tương tác.

Solver không phải công cụ thay thế cho mọi validation. Nếu chỉ cần kiểm tra một giá trị nằm trong range, validation thông thường dễ hiểu và rẻ hơn. Với solver, phải quản lý thời gian tìm kiếm, kích thước miền, trạng thái SAT/UNSAT/UNKNOWN và khả năng giải thích nghiệm.

## 8. DSL: phù hợp khi miền có ngôn ngữ lặp lại và người dùng cần tự diễn đạt

Một DSL đáng cân nhắc khi:

- Cùng một loại specification được viết thường xuyên.
- Khái niệm nghiệp vụ có vocabulary ổn định.
- Người dùng mục tiêu cần đọc/sửa quy tắc trực tiếp.
- Cần validate trước khi chạy.
- Cần hỗ trợ nhiều backend hoặc lưu specification như artifact.
- Chi phí xây parser, type checker, tooling và versioning được biện minh.

Ví dụ:

~~~text
WHEN order.status IS PAID
 AND order.total EXCEEDS money(500000, "VND")
THEN mark order AS high_value
~~~

DSL có thể làm ý định nghiệp vụ rõ hơn SQL hoặc Java nếu vocabulary phản ánh đúng domain. Nhưng DSL cũng tạo một ngôn ngữ mới mà đội ngũ phải học, kiểm thử, bảo trì và bảo mật.

Không nên tạo DSL chỉ để thay vài dòng Java hoặc che một API khó dùng. Nếu người dùng vẫn cần developer giải thích mọi expression, DSL có thể chưa mang lại giá trị đủ lớn.

## 9. Desired state: phù hợp khi mục tiêu là trạng thái cuối

Desired-state configuration mô tả trạng thái mà hệ thống cần đạt:

~~~yaml
service:
  replicas: 3
  image: app:v2
  resources:
    cpu: 500m
    memory: 512Mi
~~~

Controller so sánh desired state với observed state, tính diff và thực hiện hành động để hội tụ. Người dùng không cần viết từng bước “tạo pod, chờ pod, sửa load balancer”.

Mô hình này phù hợp cho infrastructure, deployment, configuration và resource orchestration. Nó cần reconciliation loop idempotent, ownership rõ, drift detection, status condition và policy cho trạng thái không thể hội tụ.

Không dùng desired state để diễn tả một phép tính dữ liệu tức thời nếu không có stateful controller hoặc lifecycle phù hợp.

## 10. Decision matrix: so sánh theo bản chất

| Tiêu chí | SQL | Java Stream | Logic/rules | Constraint solver | DSL | Desired state |
|---|---|---|---|---|---|---|
| Đầu ra chính | Quan hệ/kết quả query | Collection/value | Fact/kết luận | Nghiệm | Domain-specific result/action | Trạng thái mục tiêu |
| Dữ liệu chính | Quan hệ lưu trữ | Object trong bộ nhớ | Fact/quan hệ | Biến và miền giá trị | Theo domain | Resource/config |
| Engine | Database | Java runtime | Rule engine | Solver | Compiler/runtime tùy thiết kế | Controller/reconciler |
| Tối ưu | Query optimizer | Stream/runtime | Inference strategy | Search/propagation | Phụ thuộc backend | Diff/reconcile |
| Thay đổi đầu vào | Query lại hoặc view maintenance | Chạy pipeline lại | Re-evaluate/incremental inference | Solve lại/incremental solver | Theo executor | Reconcile lại |
| Người viết chính | Developer/data engineer | Java developer | Rule/domain engineer | Planner/operations specialist | Domain user + developer | Operator/platform engineer |
| Điểm mạnh | Dữ liệu quan hệ và transaction | Biến đổi type-safe trong app | Suy diễn quan hệ | Tìm nghiệm/ràng buộc | Ngôn ngữ theo domain | Hội tụ trạng thái |
| Rủi ro chính | Dialect, null, plan, lock | Tải dữ liệu, memory, side effect | Negation, recursion, conflict | Search explosion, timeout | Chi phí ngôn ngữ/tooling | Drift, reconcile loop, partial failure |

Matrix giúp định hướng review, không phải bảng xếp hạng. Một backend có thể rất tốt ở một chiều nhưng không phù hợp với mục tiêu tổng thể.

## 11. Đánh giá domain fit

Hãy kiểm tra abstraction có khớp cấu trúc tự nhiên của miền không:

- Dữ liệu quan hệ và phép tổng hợp: ưu tiên xem xét SQL.
- Collection đã ở trong bộ nhớ: ưu tiên xem xét Java Stream.
- Kết luận phụ thuộc nhiều quan hệ và rule: xem xét logic engine.
- Nhiều biến cần tìm giá trị thỏa constraint: xem xét solver.
- Vocabulary nghiệp vụ lặp lại và cần cho người không chuyên code: xem xét DSL.
- Trạng thái cần duy trì qua thời gian: xem xét desired state.

Nếu phải tạo nhiều adapter hoặc chuyển dữ liệu qua lại chỉ để ép abstraction phù hợp, đó là tín hiệu domain fit kém. Đừng bỏ qua chi phí chuyển đổi, duplicate semantics và consistency boundary.

## 12. Đánh giá người sử dụng và audience

Một abstraction chỉ tốt khi người cần đọc, viết và sửa nó có thể sử dụng an toàn.

| Audience | Nhu cầu | Câu hỏi review |
|---|---|---|
| End user | Cấu hình đơn giản | Có thể dùng form/schema thay vì ngôn ngữ tổng quát không? |
| Business analyst | Đọc/sửa rule | Vocabulary có khớp nghiệp vụ không? |
| Developer | Composition và debug | IDE, type checking và test support ra sao? |
| Data engineer | Query và plan | Có explain, lineage và dialect support không? |
| Operator | Desired state và policy | Có diff, status, rollback và audit không? |
| Platform team | Mở rộng backend | Capability và version contract có rõ không? |

Không đánh giá DSL chỉ theo khả năng biểu đạt của tác giả compiler. Hãy thử đưa một specification thực tế cho người dùng mục tiêu đọc và sửa mà không cần người viết ngôn ngữ giải thích từng ký hiệu.

## 13. Đo cognitive load, không chỉ số dòng code

Code ngắn hơn không nhất thiết dễ hiểu hơn. Một biểu thức DSL có thể dài 5 dòng nhưng phụ thuộc vào implicit default, custom operator và runtime context mà người đọc không thấy.

Khi review, xem:

- Có cần nhớ nhiều quy tắc ngầm không?
- Tên field/operator có gần với domain không?
- Có thể hiểu kết quả chỉ bằng cách đọc specification không?
- Error message có trỏ về đúng phần gây lỗi không?
- Người mới có thể dự đoán side effect không?
- Có phải tra cứu nhiều file hoặc registry để hiểu một biểu thức không?

Một abstraction tốt giảm số khái niệm phải giữ trong đầu. Nó không chỉ giảm số ký tự.

## 14. Đánh giá semantic clarity

Mỗi lựa chọn cần trả lời rõ:

- Null và missing khác nhau thế nào?
- Duplicate được giữ hay loại?
- Ordering có được bảo đảm không?
- Numeric precision và rounding ra sao?
- Timezone và clock lấy từ đâu?
- Function có thuần và deterministic không?
- Error là reject, unknown hay partial result?
- Side effect được thực hiện ở đâu?
- Khi input thay đổi, kết quả được tính lại hay cập nhật tăng dần?

Nếu cùng một specification có thể được thực thi bởi nhiều backend, semantic contract phải độc lập với chi tiết của từng backend. Không để mỗi executor tự diễn giải null, ordering hoặc conversion theo mặc định riêng.

## 15. Đánh giá khả năng tối ưu và kiểm soát chi phí

Abstraction nên cho engine đủ thông tin để tối ưu mà không làm thay đổi semantics:

- SQL có thể push predicate xuống database và chọn index.
- Java Stream có thể dùng lazy intermediate operations nhưng vẫn bị giới hạn bởi dữ liệu trong bộ nhớ.
- Logic engine có thể dùng indexing, agenda hoặc incremental inference.
- Constraint solver có thể dùng propagation, branching và heuristic.
- DSL có thể compile thành plan cho backend phù hợp.
- Desired-state controller có thể chỉ áp dụng diff thay vì tạo lại mọi resource.

Hãy hỏi có thể đặt budget cho CPU, memory, query count, recursion depth, solver time và output size không. Một abstraction không thể quan sát hoặc giới hạn chi phí sẽ khó vận hành an toàn.

## 16. Đánh giá testability và explainability

Một lựa chọn tốt cần cho phép:

- Unit test semantics độc lập với backend.
- Conformance test cho từng executor.
- Differential test giữa các backend.
- Golden test cho các boundary case.
- Property/metamorphic test cho quy luật tổng quát.
- Explain plan hoặc execution trace.
- Diagnostic có source location.
- Replay cùng input snapshot và version.

Nếu chỉ có thể kiểm tra bằng cách deploy toàn hệ thống rồi quan sát bằng tay, chi phí thay đổi sẽ rất cao.

## 17. Đánh giá bảo mật và quyền hạn

Ngôn ngữ biểu đạt càng mạnh thì cần xem kỹ quyền mà nó cho phép:

- Field nào được expose?
- Function nào được gọi?
- Có dynamic class loading hoặc arbitrary SQL không?
- Có thể đọc file/network/environment không?
- Tenant có thể thay policy toàn hệ thống không?
- Plugin có capability nào?
- Resource budget có được cưỡng chế?
- Specification có được version, audit và review?

SQL parameter binding, schema allowlist, DSL capability registry và desired-state admission policy đều là một phần của design. Không cấp quyền chỉ vì một expression parse hoặc type-check thành công.

## 18. Đánh giá vận hành và vòng đời

Production system cần:

- Version hóa specification, schema và extension.
- Quản lý migration khi semantics đổi.
- Rollout/canary và rollback.
- Trace, metric, log và audit.
- Timeout, cancellation và retry policy.
- Snapshot/consistency boundary.
- Tooling để inspect plan và diff.
- Runbook khi engine không hội tụ hoặc solver timeout.

Một abstraction có thể đẹp ở compile time nhưng rất khó vận hành khi runtime có nhiều retry, partial result hoặc side effect. Hãy review cả lifecycle sau deploy.

## 19. Ví dụ cùng một yêu cầu qua nhiều mức biểu đạt

Yêu cầu: tìm các đơn hàng đã thanh toán có tổng tiền trên 500.000 VND.

SQL:

~~~sql
SELECT id, total
FROM orders
WHERE status = 'PAID'
  AND total > 500000;
~~~

Java Stream:

~~~java
orders.stream()
    .filter(o -> o.status() == PAID)
    .filter(o -> o.total() != null
        && o.total().compareTo(threshold) > 0)
    .toList();
~~~

Logic rule:

~~~text
high_value_paid_order(O) :-
    order(O),
    status(O, PAID),
    total(O, Amount),
    Amount > 500000.
~~~

DSL:

~~~text
orders where status is PAID
  and total exceeds money(500000, "VND")
select id, total
~~~

Desired state không phải lựa chọn tự nhiên cho truy vấn này. Nó có thể mô tả một policy hoặc cấu hình của controller, nhưng không thay thế trực tiếp query lấy tập đơn hàng.

Ví dụ này cho thấy nhiều cú pháp có thể diễn đạt predicate gần giống nhau, nhưng chi phí và semantics phụ thuộc nguồn dữ liệu, người viết, runtime và contract.

## 20. Không chọn DSL chỉ vì muốn cấu hình được

Nếu chỉ cần cho tenant chọn một trong vài filter đã định nghĩa, schema-driven configuration hoặc UI form có thể đủ:

~~~yaml
orderFilter:
  status: PAID
  minimumTotal: 500000
  currency: VND
~~~

Một DSL tổng quát có thể cho phép biểu thức phong phú hơn, nhưng cũng cần parser, validator, error reporting, security boundary và versioning. Nếu use case chỉ có một số lựa chọn cố định, cấu hình có schema thường an toàn và dễ hỗ trợ hơn.

Chỉ nâng lên DSL khi người dùng thực sự cần composition hoặc vocabulary mà cấu hình đơn giản không diễn đạt được.

## 21. Không dùng Java Stream để che một query database

Ví dụ không phù hợp:

~~~java
repository.findAll().stream()
    .filter(order -> order.status() == PAID)
    .filter(order -> order.total().compareTo(threshold) > 0)
    .toList();
~~~

Nếu bảng lớn, findAll có thể tải toàn bộ dữ liệu vào heap. Dùng SQL query hoặc repository method để đẩy predicate xuống database thường tốt hơn:

~~~sql
SELECT id, status, total
FROM orders
WHERE status = 'PAID'
  AND total > ?;
~~~

Java Stream vẫn có thể phù hợp sau khi database trả một tập nhỏ, hoặc khi xử lý dữ liệu đã được cache trong bộ nhớ. Review cần xem vị trí dữ liệu và lượng dữ liệu, không chỉ cú pháp.

## 22. Không dùng rule engine cho mọi điều kiện

Rule engine hữu ích khi có nhiều rule tương tác, cần suy diễn, priority hoặc quản trị rule riêng. Nếu chỉ có một điều kiện đơn giản trong service, một predicate có tên rõ ràng hoặc query có thể dễ đọc hơn.

Khi rule engine được chọn, review:

- Rule conflict và salience/priority.
- Recursion và termination.
- Fact lifecycle.
- Rule activation và side effect.
- Version và audit.
- Explainability của kết luận.
- Incremental update và retraction.

Đừng đánh giá chi phí chỉ bằng số dòng rule. Cần tính runtime, operational tooling và năng lực của đội ngũ.

## 23. Không dùng solver nếu bài toán không cần tìm nghiệm

Constraint solver có chi phí mô hình hóa và tìm kiếm. Nếu chỉ cần kiểm tra “ngày giao hàng nằm trong khoảng cho phép”, một validation thông thường đủ.

Solver đáng giá khi cần chọn một tổ hợp đáp ứng nhiều ràng buộc tương tác hoặc tối ưu objective. Review cần xác định:

- Biến và miền giá trị.
- Hard constraints và soft constraints.
- Objective function.
- Budget và timeout.
- SAT/UNSAT/UNKNOWN semantics.
- Nghiệm có cần tối ưu toàn cục hay chỉ cần nghiệm khả thi?
- Người dùng cần giải thích vì sao không có nghiệm không?

Nếu chỉ cần một nghiệm khả thi, không nhất thiết phải dùng solver tối ưu toàn cục.

## 24. Desired state không phải imperative workflow trá hình

Desired state phù hợp khi có thể mô tả trạng thái đích và controller có thể quan sát để hội tụ. Nếu quy trình gồm các bước có thứ tự nghiệp vụ không thể đảo, compensation hoặc approval, có thể cần workflow/state machine thay vì chỉ một object desired state.

Ví dụ, replicas = 3 là trạng thái đích. Nhưng quy trình “thu tiền, phát hành hóa đơn, gửi hàng” có các bước và điều kiện chuyển trạng thái; không nên coi nó như một cấu hình cuối đơn giản.

Review cần hỏi resource ownership, drift, idempotency, dependency, partial failure và cách controller báo trạng thái không hội tụ.

## 25. Kết hợp abstraction theo ranh giới rõ

Một kiến trúc thực tế có thể kết hợp nhiều mức:

~~~text
SQL database
   |
   | load/filter relational data
   v
Java application
   |
   | transform/map application objects
   v
Rule engine
   |
   | derive eligibility/decision
   v
Constraint solver
   |
   | choose feasible schedule
   v
Desired-state controller
   |
   | reconcile resources
   v
External systems
~~~

Không cần dùng đủ mọi thành phần cho một use case. Mỗi boundary phải có input/output contract, error model, version và ownership rõ. Nếu cùng một rule được viết lặp lại trong SQL, Java và DSL, cần xác định đâu là nguồn sự thật và cách kiểm thử tương đương.

## 26. Tránh logic trùng lặp giữa nhiều executor

Khi predicate tồn tại ở nhiều nơi, chúng có thể drift:

- SQL lọc status và amount.
- Java lọc lại theo rule khác.
- API thêm một check riêng.
- Report dùng một định nghĩa cũ.

Chọn một trong các cách:

- Một nguồn specification được compile cho các backend.
- Một service sở hữu business decision và cung cấp API.
- Contract tests dùng chung để kiểm tra các implementation.
- Một model/DSL có version và code generation rõ.

Không nên duy trì nhiều bản sao của rule bằng copy/paste rồi hy vọng chúng luôn giống nhau.

## 27. Chọn mức biểu đạt theo tần suất thay đổi

Nếu rule thay đổi thường xuyên bởi analyst, việc hard-code trong Java có thể tạo chu kỳ release nặng. DSL hoặc rule configuration có thể phù hợp hơn nếu có governance, review, versioning và rollback.

Nếu cấu trúc dữ liệu và logic ổn định, một query SQL rõ ràng có thể ít tốn chi phí hơn DSL. Nếu rule thay đổi theo từng tenant, cần kiểm tra scope, cache isolation và test matrix theo tenant.

Tần suất thay đổi không phải tiêu chí duy nhất. Một rule thay đổi hiếm nhưng ảnh hưởng đến thanh toán hoặc quyền truy cập vẫn cần quy trình release và audit chặt.

## 28. Chọn mức biểu đạt theo khả năng giải thích

Khi người dùng hỏi “vì sao đơn này không đủ điều kiện?”, hệ thống cần trả lời được:

- Predicate nào không thỏa?
- Dữ liệu nào được dùng?
- Snapshot và policy version nào?
- Null/missing được diễn giải ra sao?
- Rule nào tạo kết luận?
- Solver có tìm được nghiệm trong budget không?
- Controller đã reconcile tới generation nào?

SQL có execution plan nhưng không tự giải thích ý nghĩa nghiệp vụ. Rule engine có thể lưu proof/activation. Solver có thể cần unsat core hoặc explanation capability. DSL có thể giữ source span và diagnostic. Desired-state controller có status condition và event.

Hãy chọn abstraction có thể hỗ trợ mức explainability mà nghiệp vụ cần.

## 29. Đánh giá khả năng chuyển backend

Nếu muốn cùng specification chạy trên nhiều executor, hãy xác định:

- Portable semantic subset.
- Capability matrix.
- Null và ordering semantics.
- Numeric/time/collation behavior.
- Unsupported feature handling.
- Canonical result model.
- Conformance/differential tests.

Không giả định mọi backend tương đương chỉ vì cùng nhận một expression. Có những feature chỉ hỗ trợ trên một dialect hoặc solver. Từ chối rõ ràng thường tốt hơn fallback âm thầm sang semantics khác.

## 30. Một quy trình ra quyết định thực tế

Có thể dùng quy trình sau trong design review:

1. **Mô tả outcome:** tập dữ liệu, kết luận, nghiệm hay trạng thái đích?
2. **Xác định data locality:** dữ liệu nằm ở database, memory, event log hay resource API?
3. **Xác định audience:** ai viết, đọc, review và vận hành specification?
4. **Chọn ứng viên nhỏ nhất:** dùng abstraction sẵn có đáp ứng domain trước khi tạo DSL mới.
5. **Viết semantics:** null, duplicate, order, number, time, errors, effects và consistency.
6. **Thử vertical slice:** lấy một use case thực tế, triển khai và đo end-to-end.
7. **Đánh giá operational fit:** explain, trace, quota, retry, rollback và security.
8. **So sánh change cost:** thêm một rule, đổi schema, thêm backend hoặc migration tốn bao nhiêu?
9. **Ghi quyết định và giới hạn:** nêu lý do chọn, phương án bị loại và điều kiện xem xét lại.

Nếu chưa có dữ liệu để chọn, hãy làm prototype nhỏ với một workload đại diện thay vì tranh luận dựa trên sở thích cú pháp.

## 31. Decision scorecard có trọng số

Một scorecard giúp làm rõ trade-off. Chấm mỗi ứng viên từ 1 đến 5 theo bằng chứng của prototype hoặc use case; trọng số cần phản ánh ưu tiên thực tế.

| Tiêu chí | Trọng số gợi ý | Bằng chứng cần tìm |
|---|---:|---|
| Domain fit | 5 | Specification gần với khái niệm nghiệp vụ |
| Audience fit | 5 | Người dùng mục tiêu đọc/sửa an toàn |
| Semantic clarity | 5 | Null, order, type, errors rõ |
| Performance/resource | 4 | Benchmark và budget |
| Testability | 4 | Conformance, property, integration |
| Security | 5 | Least privilege, validation, isolation |
| Operability | 4 | Trace, plan, status, rollback |
| Extensibility | 3 | Thêm rule/backend mà không phá contract |
| Ecosystem/tooling | 3 | IDE, debugger, library, support |
| Change cost | 4 | Migration, training, release và maintenance |

Điểm tổng không thay quyết định kỹ thuật. Một điểm security thấp có thể là blocker dù tổng điểm cao; một tiêu chí không quan trọng có thể giảm trọng số. Ghi lại bằng chứng và giả định, không chỉ ghi con số.

## 32. Vertical slice để kiểm chứng lựa chọn

Prototype nên bao gồm một luồng hoàn chỉnh:

- Input đại diện và boundary cases.
- Specification thực tế.
- Executor thật hoặc gần production.
- Error và unsupported feature.
- Side effect nếu use case có mutation.
- Metrics/trace.
- Test và benchmark.
- Một thay đổi schema/rule để kiểm tra change cost.

Đừng chỉ benchmark một micro-operation như filter 1.000 phần tử. Đo cả chi phí tải dữ liệu, serialize, compile, network, database và vận hành.

## 33. Ví dụ review: quy tắc đủ điều kiện giao hàng

Giả sử doanh nghiệp cần xác định đơn có thể giao trong ngày:

- Đơn đã thanh toán.
- Hàng còn tồn.
- Địa chỉ thuộc vùng hỗ trợ.
- Trước giờ cutoff.
- Có năng lực vận chuyển.
- Nếu nhiều đơn cùng cạnh tranh slot, cần chọn lịch phân bổ.

Có thể chia:

1. SQL lấy order, inventory và address data có quan hệ.
2. Java xử lý mapping và kiểm tra context ứng dụng.
3. Logic rules suy ra eligibility từ nhiều fact.
4. Constraint solver phân bổ slot khi có nhiều ràng buộc cạnh tranh.
5. Desired-state controller cập nhật resource vận hành hoặc capacity target.

Nếu chỉ có vài điều kiện và không cần suy luận/tối ưu, SQL hoặc service predicate có thể đủ. Nếu rule được business analyst thay đổi thường xuyên, DSL/rule configuration có thể đáng cân nhắc. Nếu lịch giao có nhiều biến và hard constraints, solver mới có giá trị.

## 34. Ranh giới và ownership của từng phần

Trong ví dụ giao hàng, cần quyết định:

- Database sở hữu dữ liệu order/inventory nào?
- Rule service sở hữu eligibility definition nào?
- Solver sở hữu decision allocation hay chỉ đề xuất?
- Controller sở hữu resource nào?
- Ai có quyền sửa threshold/cutoff?
- Khi inventory đổi giữa lúc solve và lúc commit, revalidation diễn ra ở đâu?
- Nếu solver timeout, hệ thống trả UNKNOWN, dùng phương án dự phòng hay xếp hàng chờ?

Một design review tốt làm rõ ownership để không có hai engine cùng quyết định một invariant nhưng dùng snapshot khác nhau.

## 35. Thiết kế migration khi mức biểu đạt hiện tại không còn phù hợp

Khi chuyển từ imperative code sang SQL/DSL/rule engine hoặc ngược lại:

1. Ghi lại behavior hiện tại bằng characterization tests.
2. Định nghĩa semantic contract độc lập với implementation.
3. Xây reference evaluator hoặc golden fixtures.
4. Chạy implementation mới ở shadow mode nếu phù hợp.
5. So sánh result/error/side effect trên cùng snapshot.
6. Canary theo workload hoặc tenant.
7. Chuyển ownership của rule rõ ràng.
8. Giữ rollback path và version compatibility.
9. Xóa implementation cũ sau khi đã xác nhận không còn caller.

Không chạy hai implementation cùng tạo side effect trong shadow mode. Bản shadow nên chỉ tính quyết định hoặc ghi kết quả đối chiếu, không gửi payment/email hoặc mutation thật.

## 36. Những dấu hiệu chọn sai mức biểu đạt

- SQL query phải chứa quá nhiều procedural branching hoặc external calls.
- Java Stream tải toàn bộ dữ liệu chỉ để lọc ở application.
- Rule engine chỉ chứa vài predicate đơn giản nhưng cần vận hành một server riêng.
- Solver được gọi cho validation tuyến tính.
- DSL có grammar tổng quát nhưng chỉ một developer hiểu.
- Desired state được dùng để điều phối một workflow có nhiều bước nghiệp vụ không thể đảo.
- Cùng một business rule được copy vào nhiều executor.
- Không thể giải thích vì sao kết quả được tạo.
- Không có cách giới hạn resource hoặc quan sát retry.
- Thêm một feature nhỏ buộc phải thay parser, compiler, runtime và tooling.

Những dấu hiệu này không tự động chứng minh lựa chọn sai, nhưng là lý do cần review lại abstraction boundary.

## 37. Anti-pattern trong design review

- Chọn công nghệ vì đang là xu hướng.
- Dùng số dòng code làm thước đo duy nhất.
- Đánh đồng declarative với không có side effect.
- Đánh đồng SQL với mọi bài toán dữ liệu.
- Đánh đồng Java Stream với distributed/reactive stream.
- Dùng DSL để che domain model chưa rõ.
- Dùng rule engine thay cho một hàm đơn giản.
- Dùng solver mà không có resource budget.
- Dùng desired state cho hành động không idempotent.
- Bỏ qua null, duplicate, ordering và time semantics.
- Chỉ benchmark happy path.
- Không xác định ai chịu trách nhiệm version/migration.

## 38. Mẫu Architecture Decision Record

Ghi quyết định dưới dạng ADR ngắn:

~~~text
Title:
  Chọn mức biểu đạt cho [domain/use case]

Context:
  - Outcome cần tạo:
  - Data locality:
  - Audience:
  - Change frequency:
  - Security/consistency constraints:

Decision:
  - Chọn:
  - Phạm vi sử dụng:
  - Portable subset/capabilities:

Alternatives:
  - Phương án A:
  - Phương án B:
  - Lý do không chọn:

Consequences:
  - Performance/operations:
  - Testing/explainability:
  - Training/maintenance:
  - Migration/rollback:

Revisit when:
  - Workload thay đổi:
  - Audience thay đổi:
  - Backend/capability thay đổi:
~~~

ADR không cần dài. Điều quan trọng là giữ được bối cảnh, giả định, trade-off và điều kiện xem xét lại.

## 39. Câu hỏi review cho người thiết kế

Trước khi duyệt, hãy tự trả lời:

1. Outcome của bài toán là dữ liệu, kết luận, nghiệm hay trạng thái?
2. Abstraction có phản ánh cấu trúc tự nhiên của domain không?
3. Ai là người viết và ai là người chịu trách nhiệm khi specification sai?
4. Có thể dùng API/schema có sẵn thay cho DSL mới không?
5. Semantics về null, type, ordering, numeric và time đã rõ chưa?
6. Engine có tối ưu gần nơi dữ liệu nằm không?
7. Resource budget và cancellation được thực thi ở đâu?
8. Side effect có được tách và kiểm soát không?
9. Có thể test độc lập và đối chiếu backend không?
10. Có thể giải thích output và lỗi cho người dùng không?
11. Security capability có tối thiểu không?
12. Schema, rule, plugin và backend version được quản lý thế nào?
13. Có rollout, rollback và migration plan không?
14. Khi nào cần xem xét lại lựa chọn?

## 40. Checklist kết luận design review

Một quyết định chọn mức biểu đạt được xem là đủ rõ khi:

- Domain problem và outcome được mô tả cụ thể.
- Data locality và lifecycle của computation đã rõ.
- Audience có thể đọc/sửa specification an toàn.
- Semantics được định nghĩa, gồm null, ordering, duplicate, type, time và errors.
- Abstraction không mạnh hơn mức cần thiết nếu không có lý do.
- Optimizer/runtime có thể đáp ứng resource và latency budget.
- Security, authorization và extension capability có ranh giới.
- Testing có golden/conformance/integration coverage.
- Observability và explainability đủ cho vận hành.
- Versioning, migration, rollout và rollback có chủ sở hữu.
- Các phương án bị loại và lý do được ghi lại.
- Điều kiện xem xét lại quyết định được công bố.

Chọn mức biểu đạt đủ cho miền bài toán và người sử dụng là một quyết định về semantics, audience và vòng đời vận hành. SQL, Java Stream, logic/constraint, DSL và desired state giải quyết những hình dạng vấn đề khác nhau; không có một lựa chọn thắng trong mọi trường hợp. Hãy bắt đầu từ outcome và nơi dữ liệu sống, chọn abstraction đơn giản nhất vẫn diễn đạt đầy đủ ý định, rồi kiểm chứng bằng vertical slice, contract tests và bằng chứng vận hành. Quyết định tốt không chỉ giúp viết specification dễ hơn mà còn giúp đội ngũ hiểu, kiểm thử, bảo vệ và thay đổi nó trong nhiều năm.
