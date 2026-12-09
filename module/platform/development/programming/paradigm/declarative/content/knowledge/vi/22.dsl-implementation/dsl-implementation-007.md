# Biên dịch đặc tả thành kế hoạch hoặc ngôn ngữ đích

## 1. Từ ý định khai báo đến chương trình có thể thực thi

Một đặc tả khai báo mô tả điều kiện, quan hệ, ràng buộc hoặc trạng thái mong muốn. Nó không nhất thiết chỉ rõ từng câu lệnh mà runtime phải chạy. Để thực hiện đặc tả, hệ thống cần chuyển mô tả đó thành một dạng mà engine cụ thể có thể xử lý.

Ví dụ, yêu cầu:

~~~text
Tìm các đơn hàng đã thanh toán, có tổng tiền từ 100 USD,
và được tạo trong 30 ngày gần nhất.
~~~

có thể được chuyển thành:

- Một câu truy vấn SQL để database lọc dữ liệu.
- Một predicate Java để lọc collection trong bộ nhớ.
- Một biểu thức logic để đưa vào rule engine hoặc constraint solver.
- Một execution plan gồm các bước đọc dữ liệu, lọc, join và projection.

Tương tự, mô tả trạng thái mong muốn như số replica bằng 3 có thể được chuyển thành kế hoạch đối chiếu trạng thái hiện tại với trạng thái đích.

Quá trình chuyển đổi này thường được gọi là compilation, translation hoặc lowering. Tên gọi phụ thuộc hệ thống, nhưng mục tiêu chung là giữ nguyên ý nghĩa của đặc tả trong môi trường đích.

Một compiler tốt phải trả lời được:

- Đặc tả có hợp lệ về cú pháp và kiểu không?
- Mỗi tên được liên kết với dữ liệu hoặc symbol nào?
- Backend có hỗ trợ mọi phép toán không?
- Cần tạo kế hoạch logic hay mã đích?
- Những tối ưu hóa nào bảo toàn semantics?
- Giá trị runtime được truyền vào bằng cách nào?
- Làm sao giải thích kết quả và truy ngược về vị trí trong source?
- Làm sao phát hiện target không thể biểu diễn chính xác yêu cầu?

## 2. Phân biệt source, plan và execution

Ba khái niệm thường bị nhập làm một:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Source specification | Ý định được người dùng mô tả | Điều kiện lọc đơn hàng |
| Logical plan | Cấu trúc thao tác ở mức ý nghĩa | Scan, Filter, Join, Project |
| Physical plan hoặc target program | Cách backend cụ thể thực hiện | SQL, index scan, hash join, Java predicate |

Source trả lời cần đạt điều gì. Logical plan mô tả phép biến đổi dữ liệu cần có. Physical plan hoặc target program mô tả cách một engine thực hiện các phép biến đổi đó.

SQL text chưa chắc là physical execution plan. Database thường nhận SQL, phân tích và tối ưu thêm để chọn index, join algorithm, thứ tự truy cập và cách thực hiện. Tương tự, Java Predicate chỉ là biểu thức điều kiện; Stream runtime quyết định cách duyệt collection khi terminal operation được gọi.

Với desired state, compiled plan có thể chỉ liệt kê các thay đổi cần thiết. Một controller hoặc reconciler riêng mới thực hiện các thay đổi đó.

## 3. Compilation không đồng nghĩa với thực thi

Một hệ thống nên phân biệt ít nhất ba giai đoạn:

1. **Compile:** kiểm tra source và tạo plan hoặc target artifact.
2. **Bind:** cung cấp tham số và context runtime cho plan.
3. **Execute:** gửi plan đến engine hoặc chạy target program.

Ví dụ một truy vấn có thể compile một lần:

~~~sql
SELECT id, total
FROM orders
WHERE status = ?
  AND total >= ?
~~~

Sau đó bind status và minimumTotal ở mỗi lần chạy. Cùng một compiled query có thể được dùng cho nhiều giá trị đầu vào nếu schema, semantics và backend tương thích.

Tách compile khỏi execute giúp kiểm tra đặc tả trước khi production sử dụng, tái sử dụng plan và kiểm soát quyền thực thi.

## 4. Pipeline tổng quát của compiler

Một pipeline điển hình:

~~~text
Declarative source
       |
       v
Lexing and parsing
       |
       v
Syntax tree / AST
       |
       v
Name resolution
       |
       v
Type and semantic checking
       |
       v
Typed AST
       |
       v
Lowering to intermediate representation
       |
       v
Normalization and optimization
       |
       v
Backend selection and capability checking
       |
       v
Target code or execution plan
       |
       v
Target validation and packaging
       |
       v
Bind runtime inputs
       |
       v
Execute in target engine
~~~

Không phải compiler nào cũng cần tất cả các tầng riêng biệt. DSL nhỏ có thể gộp một số bước. Tuy nhiên, trách nhiệm của từng bước vẫn cần được xác định để lỗi được phát hiện đúng chỗ.

## 5. Đầu vào của compiler không chỉ là source text

Ý nghĩa của source có thể phụ thuộc vào nhiều metadata:

- Schema của object, table hoặc resource.
- Kiểu dữ liệu và domain type.
- Namespace và symbol catalog.
- Danh mục function được phép gọi.
- Đơn vị đo và quy tắc chuyển đổi.
- Null semantics và collation.
- Timezone, clock và calendar.
- Backend dialect và khả năng hỗ trợ.
- Phiên bản grammar và semantic contract.
- Quyền của tenant hoặc principal đang compile.

Compiler phải nhận các thành phần này qua context có phiên bản rõ ràng. Nếu thiếu schema hoặc function catalog, compiler không thể khẳng định một identifier đã resolve đúng.

Không nên để compiler âm thầm đọc trạng thái toàn cục hoặc environment của máy chạy. Điều đó làm cùng source có thể biên dịch ra kết quả khác nhau mà không có dấu vết giải thích.

## 6. Parsing và AST

Parser chuyển chuỗi source thành Abstract Syntax Tree. AST giữ cấu trúc biểu thức, không phụ thuộc cách viết khoảng trắng hoặc xuống dòng.

Ví dụ source:

~~~text
order.status == PAID
and order.total >= minimumTotal
~~~

có thể tạo cây:

~~~text
And
  |
  +-- Equal
  |     +-- Field(order.status)
  |     +-- EnumValue(OrderStatus.PAID)
  |
  +-- GreaterOrEqual
        +-- Field(order.total)
        +-- Parameter(minimumTotal)
~~~

AST nên giữ source span gồm file, dòng, cột và offset. Khi compiler phát hiện lỗi kiểu ở node, diagnostics có thể trỏ về đúng biểu thức trong source.

AST cũng nên phân biệt rõ field reference, parameter, literal, function call, operator và declaration. Không nên giữ mọi thứ dưới dạng string để xử lý ở các bước sau.

## 7. Name resolution và typed AST

Name resolution liên kết tên trong source với symbol cụ thể:

- Field trong schema.
- Parameter đầu vào.
- Enum value.
- Function đã đăng ký.
- Specification hoặc rule khác.
- Type hoặc namespace.

Ví dụ tên PAID phải được resolve thành OrderStatus.PAID nếu context xác định nó là enum member của OrderStatus. Nếu có nhiều candidate và không có quy tắc chọn rõ, compiler phải báo ambiguous name.

Type checker gắn kiểu cho từng node:

~~~text
Equal<Boolean>
  Field<OrderStatus>(order.status)
  EnumValue<OrderStatus>(PAID)

GreaterOrEqual<Boolean>
  Field<Money<USD>>(order.total)
  Parameter<Money<USD>>(minimumTotal)
~~~

Sau bước này, compiler có thể loại bỏ nhiều lỗi trước khi tạo target code. Ví dụ không thể so sánh Mass với Money nếu không có phép chuyển đổi được định nghĩa.

## 8. Vì sao cần Intermediate Representation?

Intermediate Representation (IR) là biểu diễn trung gian giữa source language và backend. IR giúp compiler tách semantics của DSL khỏi chi tiết cú pháp và chi tiết target.

Nếu dịch source trực tiếp thành SQL hoặc Java trong parser:

- Parser phải biết quá nhiều về backend.
- Mỗi backend phải tự xử lý lại name resolution và type checking.
- Khó tối ưu chung giữa nhiều target.
- Khó kiểm thử rằng hai backend giữ cùng semantics.
- Thay đổi cú pháp có thể buộc sửa mọi backend.

Với IR, pipeline có thể dùng chung:

~~~text
DSL A ----\
           \
DSL B ------> Typed IR ---> SQL backend
           /             \-> Java backend
DSL C ----/                -> Solver backend
                          -> Desired-state backend
~~~

IR không nhất thiết phải là một định dạng duy nhất. Hệ thống có thể có scalar IR, relational IR, rule IR và resource/state IR, vì các miền này có cấu trúc và semantics khác nhau.

## 9. Thiết kế IR theo domain

Một relational IR có thể chứa:

| Node | Ý nghĩa |
| --- | --- |
| Scan | Đọc một relation |
| Filter | Giữ các row thỏa predicate |
| Project | Chọn hoặc tính cột đầu ra |
| Join | Kết hợp hai relation |
| Aggregate | Gom nhóm và tính aggregate |
| Sort | Sắp xếp |
| Limit | Giới hạn số row |
| Distinct | Loại bỏ row trùng |

Scalar IR mô tả biểu thức:

- Literal.
- Parameter.
- Field access.
- Comparison.
- Boolean operator.
- Arithmetic operator.
- Cast hoặc unit conversion.
- Function call có chữ ký đã resolve.

Rule IR có thể chứa condition, decision, priority và conflict policy. Resource IR có thể chứa resource identity, desired attributes, dependency và lifecycle constraints.

Không nên ép một workflow có retry, compensation và side effect thành một relational operator chỉ để dùng chung compiler. Chia IR theo domain giúp semantics dễ hiểu và backend dễ kiểm soát.

## 10. Ví dụ logical relational plan

Đặc tả:

~~~text
from orders
where status == PAID
  and total >= minimumTotal
select id, total
~~~

có thể hạ thành logical plan:

~~~text
Project(id, total)
        |
Filter(status = PAID AND total >= :minimumTotal)
        |
Scan(orders)
~~~

Plan này mô tả kết quả quan hệ cần tạo. Nó chưa quyết định database sẽ dùng table scan hay index scan.

Một optimizer có thể thay đổi thứ tự các phép toán khi các quy tắc đại số và semantics cho phép. Ví dụ projection có thể được đẩy xuống gần scan để chỉ đọc các cột cần thiết.

## 11. Lowering: chuyển khái niệm cấp cao thành IR đơn giản hơn

Lowering là quá trình thay một construct cấp cao bằng các construct cơ bản hơn mà vẫn giữ semantics.

Ví dụ một DSL có:

~~~text
between(order.total, 100 USD, 500 USD)
~~~

có thể được lower thành:

~~~text
order.total >= 100 USD
and order.total <= 500 USD
~~~

Chỉ hợp lệ nếu between được định nghĩa là bao gồm cả hai biên. Nếu semantics của between là nửa mở hoặc có xử lý null đặc biệt, lowering phải giữ đúng điều đó.

Một phép lower tốt phải có quy tắc chính thức, test và source mapping. Không được giả định hai biểu thức trông tương tự nhau thì tương đương.

## 12. Desugaring và normalization

Desugaring chuyển cú pháp tiện dụng thành cấu trúc cốt lõi. Normalization đưa biểu thức về dạng chuẩn thuận tiện cho tối ưu hoặc so sánh.

Ví dụ:

~~~text
not (A or B)
~~~

có thể được chuẩn hóa thành:

~~~text
not A and not B
~~~

theo De Morgan nếu logic hai giá trị và semantics của các node hỗ trợ phép biến đổi này.

Trong logic ba giá trị, có side effect hoặc exception quan sát được, phải kiểm tra riêng tính tương đương. Một luật đại số đúng trong Boolean thuần không mặc nhiên đúng với mọi DSL.

## 13. Target backend và capability model

Mỗi backend nên công bố capability của nó:

| Capability | SQL backend | Java backend | Solver backend |
| --- | --- | --- | --- |
| Scalar comparison | Có | Có | Có |
| Relational join | Có | Có thể qua collection | Tùy mô hình |
| Decimal arithmetic | Theo dialect/type | Theo Java type | Theo theory hỗ trợ |
| Null logic | SQL three-valued | Phải mô hình hóa | Phải mã hóa |
| Regex | Theo dialect/extension | Theo thư viện cho phép | Hạn chế |
| Recursive rules | Theo CTE/engine | Có thể cần runtime riêng | Tùy solver |
| Side effects | Qua procedure/extension | Có thể gọi code | Thường không phù hợp |

Capability model nên là dữ liệu có thể kiểm tra, không phải danh sách rải rác trong code generator.

Trước khi compile, compiler so sánh các node IR với capability của target. Nếu backend không hỗ trợ một construct, có thể:

- Lower về construct khác tương đương.
- Chọn backend khác.
- Chia plan thành nhiều stage.
- Báo lỗi unsupported operation.

Không nên sinh SQL gần đúng hoặc bỏ qua một predicate để cố hoàn tất compilation.

## 14. Backend selection và partitioning

Một specification có thể được thực hiện bởi nhiều engine:

- Database xử lý scan, join và aggregation.
- Java xử lý một function domain chưa thể đẩy xuống database.
- Constraint solver giải một phần ràng buộc.
- Service adapter đọc resource metadata.

Compiler có thể chia plan thành các stage:

~~~text
Database stage
  Scan -> Filter -> Project
       |
       v
Application stage
  Domain calculation -> Decision
       |
       v
Solver stage
  Constraint check
~~~

Partitioning cần xem xét:

- Dữ liệu phải di chuyển bao nhiêu?
- Có lộ dữ liệu nhạy cảm khi chuyển backend không?
- Semantics giữa các stage có tương đương không?
- Có thể giữ một snapshot nhất quán không?
- Chi phí serialize/deserialize là bao nhiêu?
- Stage nào là bottleneck?

Đẩy toàn bộ logic xuống database không phải lúc nào cũng tốt. Giữ toàn bộ dữ liệu trong JVM cũng có thể gây tốn bộ nhớ. Chọn điểm phân chia theo capability, semantics và cost.

## 15. Biên dịch sang SQL

Với logical plan:

~~~text
Project(id, total)
  Filter(status = PAID AND total >= :minimumTotal)
    Scan(orders)
~~~

SQL backend có thể tạo:

~~~sql
SELECT o.id, o.total
FROM orders AS o
WHERE o.status = ?
  AND o.total >= ?
~~~

Các giá trị PAID và minimumTotal phải được truyền qua bind parameters hoặc cơ chế parameter tương đương. Không ghép input người dùng trực tiếp vào chuỗi SQL.

Backend phải ánh xạ type IR sang SQL type phù hợp. Ví dụ Money có thể được biểu diễn bằng DECIMAL cùng currency column, hoặc bằng cấu trúc domain đã được chuẩn hóa. Việc chọn representation ảnh hưởng phép so sánh và index.

## 16. Parameter binding và phân biệt identifier với value

Parameter binding dành cho value:

~~~sql
WHERE status = ?
  AND total >= ?
~~~

Tên table, column, schema hoặc sort direction thường không thể thay bằng bind parameter. Nếu DSL cho phép chọn field:

~~~text
sort by requestedField
~~~

compiler phải resolve requestedField từ schema catalog và chỉ cho phép identifier đã được allowlist. Không nối trực tiếp tên field tùy ý vào SQL.

Parameter binding giúp:

- Tránh SQL injection qua value.
- Tách plan khỏi dữ liệu cụ thể.
- Tăng khả năng tái sử dụng prepared statement.
- Giữ type thông tin khi bind.

Nhưng bind parameter không tự bảo vệ identifier động hoặc logic ghép query sai. Những phần đó vẫn cần được xây từ AST đã validate.

## 17. SQL dialect và feature negotiation

Các database có khác biệt:

- Cú pháp LIMIT/OFFSET hoặc FETCH.
- Boolean type.
- JSON operators.
- Array semantics.
- Regex function.
- Date/time function.
- Recursive CTE.
- Null ordering.
- Collation.
- Generated column và index feature.

SQL backend cần có dialect profile với version cụ thể. Compiler có thể dùng capability để chọn cách lower tương thích.

Nếu một feature không có cách biểu diễn tương đương trên dialect đang dùng, phải từ chối hoặc chọn fallback đã được chứng minh đúng. Không nên bỏ feature hoặc đổi nghĩa âm thầm.

## 18. SQL NULL và ba giá trị logic

SQL dùng TRUE, FALSE và UNKNOWN khi biểu thức liên quan đến NULL. Ví dụ:

~~~sql
NULL = 10
~~~

không cho kết quả TRUE hoặc FALSE mà là UNKNOWN.

Nếu DSL dùng Boolean hai giá trị, compiler không thể luôn dịch predicate trực tiếp sang SQL mà không xét nullability. Có thể cần:

- Schema bảo đảm field NOT NULL.
- Thêm điều kiện IS NOT NULL.
- Lower Option check thành IS NOT NULL.
- Mô hình hóa UNKNOWN ở IR.
- Từ chối translation nếu semantics không thể bảo toàn.

Ví dụ DSL:

~~~text
isPresent(customer.middleName)
and customer.middleName == "An"
~~~

cần được lower theo đúng semantics của Option. Không được để một backend trả UNKNOWN trong khi backend khác trả FALSE nếu ứng dụng phân biệt hai kết quả đó.

## 19. Biên dịch sang Java Predicate hoặc Stream

Một predicate đã type-check có thể được sinh thành Java:

~~~java
Predicate<Order> eligible =
    order -> order.status() == OrderStatus.PAID
        && order.total().compareTo(minimumTotal) >= 0;
~~~

Sau đó:

~~~java
List<Order> result = orders.stream()
    .filter(eligible)
    .toList();
~~~

Compiler có thể tạo lambda source, bytecode hoặc một evaluator chạy trên typed IR. Không cần sinh Java source nếu interpreter đã đủ nhanh và dễ kiểm soát.

Nếu tạo code, chỉ generate từ AST/IR đã validate. Không dùng eval hoặc compiler invocation để thực thi chuỗi tùy ý từ người dùng.

## 20. Khác biệt giữa Java Predicate và SQL predicate

Java Predicate trả Boolean hai giá trị nếu không ném exception. SQL predicate có thể trả UNKNOWN.

Java String comparison, BigDecimal arithmetic, timezone, null và collection semantics cũng có thể khác database.

Ví dụ Java:

~~~java
order.total().compareTo(minimumTotal) >= 0
~~~

không tương đương SQL:

~~~sql
total >= ?
~~~

nếu total có thể NULL hoặc minimumTotal có kiểu/scale khác.

Backend Java cần:

- Xác định chính sách null.
- Dùng domain type phù hợp.
- Xác định rounding và overflow.
- Giữ evaluation order nếu observable.
- Tránh function có side effect khi optimizer có thể reorder.

## 21. Stream laziness và thời điểm thực thi

Java Stream thường lazy. Các intermediate operations như filter và map chỉ mô tả pipeline; terminal operation mới kích hoạt duyệt dữ liệu.

~~~java
Stream<Order> selected = orders.stream()
    .filter(eligible);

List<Order> result = selected.toList();
~~~

Compiler sinh Stream pipeline cần hiểu lifetime của stream, khả năng tiêu thụ một lần và semantics của terminal operation.

Không nên compile một specification thành pipeline có side effect trong predicate nếu pipeline có thể short-circuit, chạy song song hoặc đánh giá lại. Predicate nên thuần và ổn định trên cùng input.

## 22. Biên dịch sang logic hoặc constraint solver

Một constraint:

~~~text
age >= 18
and balance >= 0
and country in allowedCountries
~~~

có thể được chuyển thành các biểu thức của logic engine hoặc solver.

Compiler cần xác định:

- Domain của từng biến là finite hay infinite.
- Kiểu số là integer, real hay bit-vector.
- String, set và sequence có được hỗ trợ không.
- Quantifier và negation có semantics nào.
- Constraint có thể được giải trong thời gian hữu hạn không.
- Kết quả solver là SAT, UNSAT hay UNKNOWN.

Không phải mọi predicate đều có thể được chuyển thành constraint solver. Một function tùy ý hoặc phép tính không nằm trong theory được hỗ trợ có thể khiến translation không hợp lệ.

## 23. Giữ kết quả solver có ý nghĩa

Kết quả solver thường không chỉ là true/false:

| Kết quả | Ý nghĩa |
| --- | --- |
| SAT | Tồn tại ít nhất một assignment thỏa constraints |
| UNSAT | Không có assignment thỏa tất cả constraints |
| UNKNOWN | Solver không kết luận được trong giới hạn hiện tại |
| TIMEOUT | Hết ngân sách thời gian |
| ERROR | Input hoặc theory không hợp lệ |

Nếu ứng dụng cần một nghiệm cụ thể, backend có thể trả model. Nếu cần giải thích vì sao không có nghiệm, có thể cần unsat core hoặc diagnostics về tập constraint mâu thuẫn.

Không được đổi UNKNOWN hoặc TIMEOUT thành SAT chỉ để tạo một kết quả mặc định.

## 24. Biên dịch thành desired-state plan

Đặc tả desired-state mô tả trạng thái cần đạt:

~~~yaml
service:
  name: checkout
  replicas: 3
  image: registry.example/checkout:v4
~~~

Compiler hoặc planner có thể tạo một desired-state model có kiểu:

~~~text
Resource(Service, "checkout")
  replicas = 3
  image = "registry.example/checkout:v4"
~~~

Sau đó reconciler so sánh model này với trạng thái quan sát được để tạo change plan:

~~~text
Current replicas: 2
Desired replicas: 3
Plan: increase replica count by 1
~~~

Compile desired state không nhất thiết thay đổi hệ thống. Nó tạo model hoặc kế hoạch có thể review. Việc áp dụng plan thuộc execution/controller layer và cần quyền riêng.

## 25. Idempotence và reconciliation

Một desired-state controller thường lặp lại:

1. Đọc desired state.
2. Quan sát current state.
3. Tính diff.
4. Tạo hoặc thực hiện action.
5. Quan sát lại cho đến khi đạt trạng thái mong muốn.

Reconciliation cần idempotent: chạy lại với cùng current state và desired state không tạo thêm thay đổi không cần thiết.

Plan nên mô tả trạng thái cuối cần đạt thay vì chỉ chứa một chuỗi thao tác phụ thuộc lần chạy trước. Ví dụ đặt replicas thành 3 thường dễ retry hơn lệnh tăng replicas thêm 1 mà không có kiểm tra current state.

## 26. Chọn backend theo semantics và chi phí

Backend selection có thể xem xét:

- Operation có được backend hỗ trợ không?
- Semantics của type/null/time có khớp không?
- Dữ liệu hiện ở đâu?
- Kích thước dữ liệu là bao nhiêu?
- Network transfer tốn bao nhiêu?
- Backend có index hoặc solver theory phù hợp không?
- Có yêu cầu transaction hoặc snapshot không?
- Kết quả có cần deterministic không?

Một query có thể được đẩy xuống database nếu predicate được dịch chính xác. Một function chỉ có trong domain service có thể phải chạy ở application layer. Một constraint phức tạp có thể cần solver.

Không nên chọn backend chỉ theo benchmark đơn lẻ nếu backend đó không bảo toàn semantics.

## 27. Optimization: chỉ biến đổi khi có chứng minh

Compiler có thể tối ưu:

- Constant folding.
- Predicate simplification.
- Common subexpression elimination.
- Projection pruning.
- Predicate pushdown.
- Join reordering.
- Dead branch elimination.
- Partial evaluation.
- Parameter specialization.

Mỗi phép tối ưu cần điều kiện áp dụng. Ví dụ có thể rút gọn:

~~~text
status == PAID and true
~~~

thành:

~~~text
status == PAID
~~~

nếu true là Boolean literal và biểu thức không có semantics phụ.

Không nên reorder function call có side effect, phụ thuộc thời gian hoặc có exception quan sát được như thể chúng là predicate thuần.

## 28. Constant folding và partial evaluation

Constant folding tính trước biểu thức chỉ phụ thuộc hằng số:

~~~text
maxItems = 10 * 2
~~~

có thể được thay bằng:

~~~text
maxItems = 20
~~~

Partial evaluation cố định các tham số đã biết ở compile time nhưng giữ lại phần phụ thuộc runtime.

Ví dụ schema version và function catalog đã biết lúc compile; order.total chỉ biết lúc chạy. Compiler có thể resolve function và field trước, sau đó tạo plan nhận giá trị order ở runtime.

Không đưa runtime secret hoặc dữ liệu cá nhân vào compiled artifact nếu không cần. Đặc biệt, constant folding không được làm lộ giá trị bí mật qua generated code, logs hoặc cache.

## 29. Predicate pushdown

Predicate pushdown chuyển filter gần nguồn dữ liệu hơn:

~~~text
Project
  |
Filter(status = PAID)
  |
Scan(orders)
~~~

thường có thể được thực hiện ngay tại database thay vì tải toàn bộ orders về ứng dụng.

Nhưng pushdown chỉ hợp lệ nếu database và IR có cùng semantics cho predicate đó. Những khác biệt cần xem xét:

- Null semantics.
- Collation.
- Decimal precision.
- Timezone.
- Function behavior.
- Security/tenant filters.

Nếu predicate không thể dịch chính xác, compiler có thể giữ filter ở application stage và chỉ push phần con có thể chứng minh tương đương.

## 30. Projection pruning và join reordering

Projection pruning loại bỏ cột không cần cho kết quả:

~~~text
Project(id, total)
  Filter(status = PAID)
    Scan(orders)
~~~

Nếu filter cần status nhưng output không cần status, database chỉ cần đọc id, total và status; không cần tải toàn bộ row.

Join reordering thay đổi thứ tự join để giảm intermediate result. Với inner join thuần, nhiều thứ tự có thể tương đương về kết quả. Với outer join, lateral join, limit, volatile function hoặc null-sensitive condition, phép đổi thứ tự có thể làm thay đổi kết quả.

Optimizer phải hiểu loại join và semantics, không áp dụng luật chỉ dựa trên hình dạng cây.

## 31. Cost-based optimization

Cost-based optimizer ước lượng chi phí các plan:

- Số row dự kiến.
- Selectivity của predicate.
- Số cột cần đọc.
- Kích thước dữ liệu.
- Index availability.
- CPU, memory và I/O.
- Network transfer.
- Chi phí function hoặc solver.

Ví dụ:

~~~text
Plan A: scan 10 million rows, filter in application
Plan B: index scan 50 thousand rows, filter in database
~~~

Plan B có thể rẻ hơn nếu index phù hợp, nhưng optimizer cần statistics đáng tin cậy.

Không nên nhầm estimated cost với thời gian thực tế. Plan cần được quan sát bằng execution metrics và điều chỉnh khi data distribution thay đổi.

## 32. Explain plan và khả năng giải thích

Một compiler nên có cách trình bày plan trước khi execute:

~~~text
Logical plan
  Project(id, total)
    Filter(status = :status AND total >= :minimum)
      Scan(orders)

SQL backend
  SELECT id, total
  FROM orders
  WHERE status = ?
    AND total >= ?

Parameters
  status: OrderStatus
  minimum: Money<USD>
~~~

Explain output nên cho biết:

- Node source nào tạo ra plan node.
- Backend nào được chọn.
- Operation nào được pushdown.
- Operation nào còn chạy ở application.
- Parameter và kiểu của chúng.
- Optimization nào đã áp dụng.
- Capability nào bị giới hạn.

Không đưa giá trị nhạy cảm của parameter vào explain log mặc định.

## 33. Source mapping qua nhiều lần lowering

Sau nhiều pass, một node IR có thể được tạo từ nhiều biểu thức source. Ngược lại, một source expression có thể sinh ra nhiều target nodes.

Compiler cần giữ provenance:

~~~text
SQL predicate:
  total >= ?

Source:
  pricing.dsl:12:7
  order.total >= minimumTotal
~~~

Source map hỗ trợ:

- Chỉ lỗi type hoặc unsupported operation.
- Giải thích vì sao rule được chọn.
- Liên kết SQL plan với DSL source.
- Đối chiếu generated code với đặc tả.
- Ghi audit khi policy version thay đổi.

Không nên chỉ giữ line number sau parsing. Cần mapping qua các node được clone, fold, inline hoặc split.

## 34. Determinism và reproducible compilation

Cùng source, cùng compiler version và cùng compile context nên tạo plan tương đương.

Để đạt điều đó:

- Pin grammar và semantic version.
- Pin schema và function catalog version.
- Không phụ thuộc thứ tự iteration của map.
- Không đọc clock hoặc environment ngầm định.
- Chuẩn hóa identifier và literal.
- Xác định rõ backend dialect/version.
- Dùng quy tắc tie-break ổn định cho optimizer.

Hai plan không nhất thiết có cùng thứ tự node nếu compiler dùng optimization khác, nhưng chúng phải tương đương theo semantics và có thể được giải thích.

## 35. Plan cache và cache key

Plan cache giúp tránh compile lặp lại. Cache key cần bao gồm mọi yếu tố ảnh hưởng đến semantics:

- Normalized source hoặc source hash.
- Grammar/semantic version.
- Schema version.
- Function catalog version.
- Backend và dialect version.
- Type/unit catalog version.
- Compilation options.
- Tenant hoặc security context nếu ảnh hưởng tới visibility.

Không nên cache chỉ theo raw source text. Cùng source có thể được resolve khác khi schema hoặc function catalog thay đổi.

Parameter value thường không cần nằm trong cache key nếu plan được parameterize. Nhưng nếu compiler specialize theo literal value hoặc selectivity, cần lưu rõ specialization context.

## 36. Invalidation và lifecycle của compiled artifact

Compiled plan có thể trở nên lỗi thời khi:

- Schema thay đổi.
- Function bị gỡ hoặc đổi semantics.
- Database dialect nâng version.
- Unit catalog thay đổi.
- Policy version mới được publish.
- Permission của tenant thay đổi.

Artifact cần metadata dependency để biết khi nào phải compile lại. Không nên chỉ xóa cache theo thời gian nếu hệ thống có thể xác định dependency invalidation chính xác hơn.

Với plan đã publish, cần quyết định có tiếp tục chạy version cũ hay tự động recompile. Với policy ảnh hưởng quyết định nghiệp vụ, giữ immutable version và publish version mới thường giúp audit dễ hơn.

## 37. Transaction và snapshot consistency

Compilation thường không đọc dữ liệu nghiệp vụ, nhưng execution plan có thể cần một snapshot nhất quán.

Ví dụ query tính eligibility dựa trên customer tier, order status và account balance. Nếu các dữ liệu được đọc ở những thời điểm khác nhau, decision có thể dựa trên trạng thái không đồng nhất.

Execution contract cần xác định:

- Transaction boundary.
- Isolation level.
- Snapshot timestamp hoặc version.
- Các nguồn dữ liệu có cùng consistency model không.
- Retry có chạy lại toàn plan hay chỉ một stage?
- Decision có được ghi cùng transaction với hành động tiếp theo không?

IR có thể mô tả yêu cầu snapshot hoặc consistency, nhưng backend phải chứng minh có thể đáp ứng.

## 38. Security khi biên dịch và thực thi

Compiler và backend cần kiểm soát:

- Identifier chỉ resolve trong namespace được cấp quyền.
- Field access theo tenant và principal.
- Function allowlist.
- Query parameter binding.
- Kích thước AST và số lượng node.
- Recursion và depth limit.
- Solver timeout và memory budget.
- SQL statement timeout.
- Generated code không truy cập runtime tùy ý.
- Plan artifact được xác thực nguồn và version.

Không để DSL trở thành đường vòng gọi reflection, filesystem, network hoặc process. Nếu cần capability ngoài, expose API hẹp với permission, timeout và audit.

## 39. Phân biệt compile-time error và runtime error

| Giai đoạn | Ví dụ | Xử lý |
| --- | --- | --- |
| Parse | Thiếu dấu đóng ngoặc | Sửa source |
| Name resolution | Unknown field | Kiểm tra schema/name |
| Type checking | Mass so sánh với Money | Sửa biểu thức hoặc model |
| Lowering | Backend không hỗ trợ operation | Chọn backend hoặc biểu diễn khác |
| Code generation | Target artifact không hợp lệ | Báo lỗi compiler |
| Binding | Thiếu parameter bắt buộc | Bổ sung runtime input |
| Execution | Database timeout | Retry hoặc trả lỗi theo policy |
| Decision | Điều kiện hợp lệ dẫn đến reject | Trả kết quả nghiệp vụ |

Decision reject không phải compiler error. Tương tự, solver UNSAT không phải syntax error. Phân loại đúng giúp caller xử lý đúng trách nhiệm.

## 40. Kiểm thử compiler theo từng tầng

Một bộ test compiler nên chia theo pipeline:

1. Parser tests: source tạo AST như mong đợi.
2. Resolution tests: identifier trỏ đúng symbol.
3. Type tests: phép toán đúng/sai được phân loại.
4. Lowering tests: construct cấp cao thành IR đúng.
5. Optimization tests: rewrite giữ semantics.
6. Backend tests: IR tạo target đúng.
7. Binding tests: parameter và type được truyền chính xác.
8. Integration tests: target engine trả kết quả đúng.
9. Security tests: identifier, function và resource limits bị kiểm soát.
10. Compatibility tests: version cũ vẫn có hành vi đã công bố.

Golden tests hữu ích để so sánh IR hoặc generated SQL, nhưng không thay thế kiểm tra kết quả thực thi.

## 41. Differential testing giữa các backend

Nếu một specification có thể chạy trên SQL và Java, hãy tạo cùng bộ input và so sánh kết quả:

~~~text
Specification
   |                  |
   v                  v
SQL backend       Java backend
   |                  |
   v                  v
Database result   Predicate result
   |                  |
   +--------+---------+
            |
            v
      Compare outcomes
~~~

Test cần có trường hợp:

- Null hoặc field thiếu.
- Biên bằng minimum/maximum.
- Decimal scale khác nhau.
- String khác hoa thường.
- Unicode normalization.
- Timestamp qua ranh giới timezone.
- Empty collection.
- Unit conversion.
- Duplicate rows và join cardinality.

Khi khác biệt xuất hiện, xác định semantics nào là chuẩn và sửa backend hoặc giới hạn tập expression được hỗ trợ.

## 42. Property-based và metamorphic testing

Property-based testing tạo nhiều input tự động để kiểm tra invariant.

Ví dụ:

- Compile cùng source và context phải cho plan có semantics tương đương.
- Thêm dấu ngoặc không cần thiết không đổi AST semantics.
- Thay alias đã resolve bằng alias mới duy nhất không đổi kết quả.
- Parameter value khác nhau không làm thay đổi cấu trúc plan đã parameterize.
- Pushdown filter không đổi tập kết quả.
- Chuyển đổi đơn vị tương đương giữ nguyên quyết định trong precision contract.

Metamorphic test kiểm tra mối quan hệ giữa các lần chạy ngay cả khi không biết trước kết quả chính xác cho mọi input.

## 43. Performance test và plan regression

Performance test nên đo:

- Compile latency.
- Plan cache hit/miss.
- Số node IR.
- Thời gian tối ưu.
- Generated query size.
- Database execution time.
- Rows scanned và rows returned.
- Memory và network transfer.
- Solver runtime.
- Application evaluation time.

Plan regression có thể xảy ra khi statistics, schema hoặc compiler version thay đổi. Lưu explain plan và metrics theo version giúp nhận biết optimizer chọn plan kém hơn.

Không nên tối ưu dựa trên một fixture nhỏ rồi suy rộng sang production data. Cần dùng data distribution đại diện và kiểm tra cả worst case.

## 44. Ví dụ end-to-end: compile query DSL sang SQL

### Source specification

~~~text
query EligibleOrders {
  from Order as order
  where order.status == OrderStatus.PAID
    and order.total >= parameter.minimumTotal
    and order.createdAt >= parameter.since
  select order.id, order.total
}
~~~

### Compile context

~~~text
Schema:
  Order.id          : OrderId
  Order.status      : OrderStatus
  Order.total       : Money<USD>
  Order.createdAt   : Instant

Parameters:
  minimumTotal      : Money<USD>
  since             : Instant

Target:
  PostgreSQL dialect profile
~~~

### Logical IR

~~~text
Project
  fields: [Order.id, Order.total]
  |
Filter
  AND(
    Equal(Order.status, OrderStatus.PAID),
    GreaterOrEqual(Order.total, Parameter(minimumTotal)),
    GreaterOrEqual(Order.createdAt, Parameter(since))
  )
  |
Scan(Order)
~~~

### Generated SQL

~~~sql
SELECT o.id, o.total
FROM orders AS o
WHERE o.status = $1
  AND o.total >= $2
  AND o.created_at >= $3
~~~

Placeholder syntax phụ thuộc driver và dialect. Backend phải tạo đúng cú pháp parameter cho target.

### Bind contract

| Parameter | Type | Runtime value |
| --- | --- | --- |
| $1 | OrderStatus | PAID |
| $2 | Money<USD> | 100.00 USD |
| $3 | Instant | Thời điểm cutoff |

### Execute and explain

Database có thể chọn index scan hoặc sequential scan tùy statistics và index. Compiler tạo logical SQL; database optimizer quyết định physical plan. Explain output nên liên kết query node với source span để người vận hành truy vết.

## 45. Ví dụ cùng specification sang Java

Nếu cùng predicate cần áp dụng cho collection trong bộ nhớ:

~~~java
Predicate<Order> eligible = order ->
    order.status() == OrderStatus.PAID
        && order.total().compareTo(minimumTotal) >= 0
        && !order.createdAt().isBefore(since);

List<OrderSummary> result = orders.stream()
    .filter(eligible)
    .map(order -> new OrderSummary(order.id(), order.total()))
    .toList();
~~~

Compiler cần xác định:

- Money comparison dùng cùng currency và decimal semantics.
- createdAt và since cùng timeline/precision.
- Field null được xử lý theo contract.
- Predicate thuần và không tạo side effect.
- Projection tạo đúng output type.

SQL backend và Java backend có thể dùng chung typed IR, nhưng phải có adapter type và semantic rule cho từng target.

## 46. Ví dụ desired-state plan

Source:

~~~yaml
deployment:
  name: checkout
  replicas: 3
  image: checkout:v4
~~~

Current state:

~~~yaml
deployment:
  name: checkout
  replicas: 2
  image: checkout:v3
~~~

Desired-state planner tạo diff:

~~~text
Resource: deployment/checkout

Changes:
  replicas: 2 -> 3
  image: checkout:v3 -> checkout:v4

Dependencies:
  image availability check

Plan status:
  requires approval before apply
~~~

Plan cần thể hiện dependency, precondition, expected effect và cách phát hiện drift. Reconciler phải xử lý retry và trạng thái một phần nếu thao tác thực tế không hoàn tất đồng thời.

## 47. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dịch source trực tiếp thành string target | Khó kiểm tra kiểu và semantics | Dùng typed AST/IR |
| Giả định SQL text là physical plan | Hiểu sai cách database thực thi | Phân biệt logical và physical plan |
| Bỏ qua capability của backend | Sinh target không hỗ trợ | Capability negotiation |
| Bỏ predicate không hỗ trợ | Kết quả sai hoặc rò dữ liệu | Reject hoặc partition có kiểm soát |
| Ghép value vào SQL string | SQL injection | Bind parameters |
| Đổi null semantics âm thầm | Backend trả kết quả khác | Mô hình hóa null trong IR |
| Reorder biểu thức có side effect | Hành vi thay đổi | Chỉ tối ưu pure expressions |
| Cache chỉ theo source text | Plan cũ khi schema đổi | Cache theo dependency/version |
| Không giữ source mapping | Khó debug generated plan | Provenance/source maps |
| Compile đồng nghĩa execute | Khó review và kiểm soát quyền | Tách compile, bind và execute |
| Reconcile bằng thao tác tăng/giảm mù | Retry tạo sai trạng thái | Plan dựa trên desired/current state |

## 48. Checklist triển khai compiler và backend

Trước khi đưa compiler vào sử dụng, xác minh:

- Source grammar và semantic version đã cố định chưa?
- Schema, type và function catalog có version không?
- AST có lưu source span không?
- Name resolution có deterministic không?
- Type checker có xử lý null, unit, money và time không?
- IR có đủ biểu đạt semantics của domain không?
- Lowering có luật và test tương đương không?
- Backend công bố capability rõ chưa?
- Unsupported operation có bị từ chối đúng cách không?
- SQL values có bind parameter không?
- Identifier động có allowlist không?
- Java predicate có giữ laziness và purity contract không?
- Solver có phân biệt SAT, UNSAT, UNKNOWN và TIMEOUT không?
- Desired-state plan có idempotence và precondition không?
- Optimizer có tránh rewrite biểu thức impure không?
- Cache key có chứa schema/backend/function versions không?
- Plan có explain output và source mapping không?
- Transaction/snapshot requirements có được bảo toàn không?
- Có differential, property, security và performance tests không?
- Compile, bind và execute có lifecycle và quyền riêng không?

## Kết luận

Biên dịch đặc tả khai báo là quá trình bảo toàn ý nghĩa khi chuyển từ cách mô tả nghiệp vụ sang một kế hoạch hoặc ngôn ngữ mà engine đích có thể thực hiện. Typed AST giúp kiểm tra tên và kiểu; IR tách source khỏi backend; lowering và optimization biến đổi biểu thức; capability model xác nhận target có thể biểu diễn yêu cầu; backend tạo SQL, Java, solver input hoặc desired-state plan.

Điều quan trọng nhất là không đánh đổi semantics để tạo ra target code. Null, type, unit, time, evaluation order, side effect, transaction và quyền truy cập đều phải được bảo toàn hoặc được xử lý bằng một contract tường minh. Khi compiler giữ source mapping, version, explain plan và test tương đương giữa các backend, đặc tả có thể được tái sử dụng trên nhiều engine mà vẫn có kết quả nhất quán và truy vết được.
