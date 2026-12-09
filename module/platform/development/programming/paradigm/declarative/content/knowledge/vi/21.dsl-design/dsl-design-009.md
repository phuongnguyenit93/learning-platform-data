# Chọn giới hạn biểu đạt để hỗ trợ kiểm tra và tối ưu hóa

Một DSL (Domain-Specific Language) thường được tạo ra để người dùng mô tả một nhóm vấn đề cụ thể: truy vấn dữ liệu, định nghĩa chính sách, kiểm tra điều kiện, xây dựng pipeline hoặc khai báo trạng thái mong muốn. Khi thiết kế DSL, câu hỏi quan trọng không chỉ là “người dùng có thể viết được điều gì?” mà còn là “engine có thể hiểu, kiểm tra, giới hạn và tối ưu điều gì một cách đáng tin cậy?”.

Một ngôn ngữ càng biểu đạt rộng thì càng có thể mô tả nhiều thuật toán và trường hợp đặc biệt. Nhưng nếu DSL cho phép gọi mã tùy ý, đọc file, truy cập mạng, sửa trạng thái toàn cục hoặc dùng vòng lặp không giới hạn, engine khó dự đoán thời gian chạy, khó chứng minh phép biến đổi là an toàn và khó cách ly tác dụng phụ.

Ngược lại, DSL có cú pháp và semantics được giới hạn rõ có thể cho phép engine:

- Phân tích cú pháp và kiểu trước khi chạy.
- Phát hiện tên trường, hàm hoặc tài nguyên không tồn tại.
- Phát hiện một số mâu thuẫn và phụ thuộc vòng.
- Ước lượng hoặc giới hạn chi phí thực thi.
- Chuẩn hóa biểu thức và xây dựng execution plan.
- Đẩy điều kiện xuống database hoặc chia công việc song song.
- Tạo diagnostic gắn với vị trí trong source.
- Thực thi trong một tập capability được kiểm soát.

Giới hạn biểu đạt không phải mục tiêu làm DSL yếu đi một cách tùy tiện. Đó là cách xác định rõ hợp đồng mà engine có thể bảo đảm. Một DSL tốt cho phép người dùng diễn đạt đủ nhu cầu của miền, đồng thời giữ phần còn lại có thể kiểm tra và thực thi an toàn.

## 1. Expressiveness là gì?

Expressiveness (khả năng biểu đạt) mô tả những ý tưởng, phép tính và hành vi mà một ngôn ngữ cho phép người viết mô tả.

Một ngôn ngữ tổng quát như Java hoặc Python có thể biểu diễn:

- Thuật toán với vòng lặp và đệ quy.
- Cấu trúc dữ liệu tùy ý.
- Tác dụng phụ và thay đổi trạng thái.
- Gọi thư viện hoặc dịch vụ.
- Điều khiển luồng linh hoạt.
- Các thao tác phụ thuộc môi trường.

Một DSL truy vấn có thể chỉ cho phép:

~~~text
select fields
from source
where predicate
order by key
limit count
~~~

DSL này không cần hỗ trợ mọi thuật toán. Nó tập trung vào truy vấn và cho engine biết cấu trúc thao tác để có thể phân tích và tối ưu.

### 1.1. Expressiveness không chỉ là số lượng từ khóa

Một DSL có nhiều keyword chưa chắc biểu đạt tốt. Điều quan trọng là người dùng có thể mô tả đúng khái niệm của miền bằng cấu trúc rõ ràng hay không.

Ví dụ, trong DSL định giá, biểu thức:

~~~text
price = unitPrice * quantity - discount
~~~

có thể phù hợp hơn việc yêu cầu người dùng viết một đoạn mã tổng quát dài với biến tạm, vòng lặp và thao tác cập nhật.

Ngược lại, nếu chính sách giá có quy tắc phức tạp về bậc thuế, tiền tệ, làm tròn và thời điểm hiệu lực, DSL quá đơn giản có thể không diễn tả được semantics cần thiết. Khi đó cần mở rộng có kiểm soát hoặc chuyển một phần logic vào hàm nghiệp vụ đã đăng ký.

### 1.2. Ba câu hỏi khi chọn mức biểu đạt

1. **Người dùng cần mô tả điều gì?** Truy vấn, điều kiện, workflow, chính sách hay hành động tổng quát?
2. **Engine cần bảo đảm điều gì?** Kiểu hợp lệ, không có tác dụng phụ, giới hạn thời gian, khả năng tối ưu hay khả năng tái lập?
3. **Phần nào phải nằm ngoài DSL?** Giao tiếp mạng, truy cập file, transaction, xác thực, quản lý secret hoặc thuật toán đặc thù?

Trả lời ba câu hỏi này trước khi thiết kế grammar sẽ giảm nguy cơ tạo một ngôn ngữ tổng quát nhưng thiếu hợp đồng thực thi rõ ràng.

## 2. Một phổ thiết kế từ cấu hình đến ngôn ngữ tổng quát

Có thể hình dung các DSL theo mức biểu đạt tăng dần:

~~~text
Fixed schema configuration
          |
          v
Expressions and predicates
          |
          v
Rules and constraints
          |
          v
Pipelines and workflows
          |
          v
General-purpose embedded code
~~~

Mỗi mức tăng khả năng mô tả, nhưng cũng tăng số câu hỏi mà engine phải giải quyết.

| Mức | Ví dụ khả năng | Dễ kiểm tra | Khả năng mô tả |
|---|---|---|---|
| Cấu hình schema cố định | Chọn replicas, timeout, feature flags | Cao | Hẹp |
| Expression DSL | Tính toán, so sánh, Boolean logic | Cao nếu pure | Trung bình |
| Rule/constraint DSL | Facts, conditions, constraints | Phụ thuộc solver | Rộng trong miền |
| Pipeline DSL | Nối nhiều bước xử lý | Tùy semantics từng stage | Rộng hơn |
| Workflow DSL | Nhánh, retry, wait, compensation | Phức tạp hơn | Rất rộng |
| Embedded general-purpose code | Gọi hàm, loop, I/O tùy ý | Khó giới hạn | Rất rộng |

Không có mức nào tốt cho mọi tình huống. Cấu hình schema cố định phù hợp khi người dùng chỉ chọn giá trị. Expression DSL phù hợp khi cần biểu thức có thể phân tích. Workflow DSL cần biểu diễn thời gian, trạng thái và tác dụng phụ nên cần mô hình runtime rõ hơn.

### 2.1. Dùng DSL hẹp khi bài toán có cấu trúc ổn định

Ví dụ chính sách phân quyền có thể mô tả bằng:

~~~text
allow when
    subject.department == resource.department
    and subject.clearance >= resource.requiredClearance
~~~

Người dùng không cần viết vòng lặp, tạo thread hoặc mở socket. Engine chỉ cần đọc thuộc tính, so sánh và kết hợp Boolean.

### 2.2. Dùng ngôn ngữ tổng quát khi cần thuật toán tùy biến

Nếu người dùng cần thuật toán tối ưu riêng, cấu trúc dữ liệu phức tạp hoặc tích hợp nhiều hệ thống, một DSL hẹp có thể tạo ra nhiều escape hatch khó kiểm soát.

Có thể để thuật toán nằm trong plugin hoặc service được phát triển bằng ngôn ngữ tổng quát, còn DSL chỉ tham chiếu capability đó qua một contract có kiểu và giới hạn rõ.

## 3. Hạn chế biểu đạt có thể tạo ra lợi ích gì?

Một DSL được giới hạn có thể đưa ra những bảo đảm mà ngôn ngữ tổng quát khó cung cấp.

### 3.1. Dễ kiểm tra tĩnh hơn

Nếu DSL chỉ cho phép biểu thức trên schema đã biết, compiler có thể kiểm tra:

- Trường có tồn tại không.
- Kiểu của hai toán hạng có tương thích không.
- Hàm có được phép gọi không.
- Kiểu kết quả có phù hợp với vị trí sử dụng không.
- Biểu thức có tham chiếu biến chưa khai báo không.

Ví dụ:

~~~text
order.total > 0
and order.status == "PAID"
~~~

Nếu schema Order không có trường status hoặc total không phải kiểu số tiền, lỗi có thể được báo trước khi truy vấn chạy.

### 3.2. Dễ xác định semantics

Nếu DSL không có mutation, vòng lặp tùy ý hoặc I/O ẩn, cùng một expression với cùng input có thể cho cùng kết quả.

Điều này giúp engine hiểu biểu thức như một giá trị có thể phân tích, thay vì một đoạn mã có thể làm bất cứ điều gì.

### 3.3. Dễ tối ưu hơn

Engine có thể nhận ra:

~~~text
status == "PAID" and total > 0
~~~

là predicate trên dữ liệu, rồi chuyển nó thành SQL WHERE hoặc một index lookup phù hợp.

Nếu biểu thức có thể gọi bất kỳ method nào, engine không biết method có thuần hay không, có đọc state ngoài không, hoặc có thể bỏ qua việc gọi nó không.

### 3.4. Dễ giới hạn tài nguyên

Một DSL có thể đặt:

- Giới hạn độ sâu AST.
- Giới hạn số node trong expression.
- Giới hạn số lần gọi hàm.
- Giới hạn số hàng hoặc byte đọc.
- Giới hạn thời gian và bộ nhớ.
- Giới hạn kích thước kết quả.

Những giới hạn này khó áp dụng chính xác nếu DSL cho phép vòng lặp, recursion hoặc native code tùy ý.

### 3.5. Dễ cung cấp diagnostic tốt

Một AST có cấu trúc rõ giúp báo lỗi như:

~~~text
Không tìm thấy trường customer.tier.
Đường dẫn: policy.rules[2].condition
Gợi ý: các trường hợp lệ là customer.level, customer.segment.
~~~

Một đoạn mã tổng quát được eval có thể chỉ báo lỗi runtime ở sâu trong call stack mà không liên kết được với khái niệm miền.

## 4. Grammar nhỏ giúp parser và công cụ dễ hiểu

Grammar xác định cấu trúc văn bản nào được chấp nhận. Một expression DSL có thể bắt đầu với grammar nhỏ:

~~~ebnf
expression  = orExpr ;
orExpr      = andExpr, { "or", andExpr } ;
andExpr     = compareExpr, { "and", compareExpr } ;
compareExpr = additiveExpr, [ comparator, additiveExpr ] ;
additiveExpr = primary, { ("+" | "-"), primary } ;
primary     = literal
            | fieldPath
            | "(", expression, ")" ;
comparator  = "==" | "!=" | ">" | ">=" | "<" | "<=" ;
~~~

Grammar này cố ý chưa cho phép:

- Khai báo class hoặc function tùy ý.
- Vòng lặp.
- Đệ quy.
- Gọi method tùy ý.
- Truy cập file hoặc mạng.
- Thay đổi biến toàn cục.

Parser có thể tạo AST với các node như And, Or, Compare, Add, Literal và FieldAccess.

### 4.1. AST thay vì thực thi văn bản trực tiếp

Ví dụ:

~~~text
order.total > 0 and order.status == "PAID"
~~~

có thể thành cây:

~~~text
             AND
            /   \
          GT     EQ
         / \    /  \
      FIELD  0 FIELD "PAID"
      total       status
~~~

AST giúp compiler:

- Kiểm tra từng node.
- Gắn kiểu cho expression.
- Chuẩn hóa biểu thức.
- Phân tích phụ thuộc trường.
- Tạo execution plan.
- Sinh diagnostic theo source location.

Tránh dùng hàm eval trực tiếp trên chuỗi DSL như thể đó là mã của ngôn ngữ host. Parser và evaluator riêng giúp giới hạn cú pháp và capability.

### 4.2. Source location cần được giữ lại

Mỗi node AST nên có vị trí nguồn hoặc span: file, dòng, cột hoặc offset. Khi type checker hoặc optimizer phát hiện lỗi, nó có thể chỉ ra chính xác biểu thức gây lỗi.

Nếu compiler biến đổi AST nhiều lần, cần giữ mapping về node gốc để diagnostic không trỏ vào một biểu thức nội bộ khó hiểu.

## 5. Thiết kế hệ kiểu phù hợp với miền

Một DSL nên có tập kiểu đủ để diễn tả khái niệm miền và hạn chế các phép toán vô nghĩa.

| Kiểu DSL | Ý nghĩa | Phép toán thường cho phép |
|---|---|---|
| Boolean | Đúng/sai | and, or, not |
| Integer | Số nguyên | +, -, *, so sánh |
| Decimal | Số thập phân chính xác theo policy | +, -, *, / có quy tắc |
| String | Văn bản | so sánh, contains, prefix |
| Date/Time | Thời điểm hoặc ngày | so sánh, khoảng |
| Money | Số tiền kèm currency | cộng/trừ cùng currency, so sánh |
| Identifier | Định danh miền | equality, membership |
| Enum | Tập giá trị hữu hạn | equality, membership |
| List<T> | Danh sách phần tử T | contains, count nếu được hỗ trợ |
| Optional<T> | Giá trị có thể thiếu | exists, coalesce theo semantics |

Không nên coi mọi giá trị đều là String hoặc Number. Một Money nên giữ currency; một Duration khác DateTime; một CustomerId khác OrderId dù cùng biểu diễn bằng chuỗi.

### 5.1. Kiểu miền giúp ngăn lỗi có ý nghĩa

Ví dụ:

~~~text
invoice.amount + invoice.tax
~~~

Nếu amount và tax đều là Money cùng currency, phép cộng có thể hợp lệ. Nếu tax là Rate hoặc currency khác, type checker nên yêu cầu chuyển đổi rõ.

Một DSL dùng Number tổng quát có thể cho phép phép cộng nhưng không phát hiện sai đơn vị.

### 5.2. Null và missing cần semantics tường minh

DSL cần quyết định:

- Field không tồn tại là lỗi compile hay giá trị missing?
- Null có khác missing không?
- So sánh với null trả false, unknown hay error?
- AND/OR có dùng logic hai giá trị hay ba giá trị?
- Coalesce hoặc default được viết thế nào?

Nếu semantics không rõ, người dùng dễ hiểu nhầm điều kiện và optimizer khó chứng minh các phép biến đổi.

### 5.3. Type inference nên có giới hạn

Inference giúp giảm cú pháp nhưng không nên khiến kiểu kết quả khó dự đoán. Với DSL cho người dùng nghiệp vụ, có thể suy luận literal và field access, nhưng yêu cầu kiểu tường minh ở ranh giới phức tạp.

Diagnostic cần giải thích expected type, actual type và vị trí lỗi.

## 6. Giới hạn function và capability

Một nguồn rủi ro lớn là cho phép DSL gọi mọi function của runtime.

Thay vào đó, engine có thể cung cấp một registry function được allowlist:

~~~text
functions:
  - lower(string) -> string
  - startsWith(string, string) -> boolean
  - abs(decimal) -> decimal
  - daysBetween(date, date) -> integer
~~~

Mỗi function có contract:

- Tên và phiên bản.
- Kiểu tham số và kiểu kết quả.
- Có thuần hay không.
- Có xác định hay không.
- Chi phí tương đối.
- Có thể ném lỗi gì.
- Có truy cập tài nguyên ngoài không.
- Có được phép dùng trong predicate, projection hoặc policy không.

### 6.1. Pure function dễ phân tích hơn

Pure function có hai đặc điểm quan trọng:

1. Cùng input cho cùng output trong cùng semantics.
2. Không tạo side effect quan sát được.

Ví dụ:

~~~text
lower(customer.email)
abs(invoice.balance)
daysBetween(order.createdAt, evaluationDate)
~~~

Hai ví dụ đầu có thể thuần nếu không phụ thuộc locale hoặc cấu hình ẩn. Ví dụ thứ ba dùng evaluationDate được truyền vào như input rõ ràng thay vì để hàm tự đọc clock.

### 6.2. Function có tác dụng phụ cần tách khỏi expression DSL

Các function như:

~~~text
sendEmail(customer.email)
chargeCard(order.total)
deleteFile(path)
httpGet(url)
~~~

không nên xuất hiện tùy ý trong biểu thức mà engine có thể reorder, evaluate nhiều lần hoặc bỏ qua.

Nếu miền cần workflow có tác dụng phụ, hãy mô tả action thành bước riêng với contract về retry, timeout, idempotency và lỗi. Expression DSL có thể quyết định có đủ điều kiện kích hoạt action hay không; runtime workflow chịu trách nhiệm thực hiện action.

### 6.3. Không expose toàn bộ object runtime

Tránh cho DSL truy cập:

- ApplicationContext.
- ClassLoader.
- Reflection API.
- Process environment tùy ý.
- File system tùy ý.
- Thread hoặc executor.
- Native runtime object.
- Database connection hoặc transaction manager.

Thay vào đó, expose dữ liệu đã chọn qua immutable context và function registry có quyền hạn giới hạn.

## 7. Vòng lặp, đệ quy và tính kết thúc

Vòng lặp và recursion làm tăng sức biểu đạt, nhưng cũng làm tăng độ khó của phân tích.

Một expression DSL không có loop thường có thể đánh giá trong một lượng công việc gắn với kích thước AST và input. Nếu cho phép loop với điều kiện tùy ý hoặc recursion không giới hạn, engine khó bảo đảm biểu thức sẽ kết thúc.

### 7.1. Turing completeness và giới hạn kiểm chứng

Một ngôn ngữ đủ mạnh để mô phỏng máy Turing tổng quát không thể có một thuật toán luôn đúng để quyết định chương trình bất kỳ có kết thúc hay không. Đây là giới hạn nền tảng, không phải thiếu sót riêng của một compiler.

Vì vậy, nếu DSL cần bảo đảm termination hoặc chi phí dễ kiểm soát, có thể giới hạn:

- Không cho phép recursion.
- Không cho phép loop tùy ý.
- Cho phép fold/map/filter trên collection có kích thước bị giới hạn.
- Giới hạn số phần tử đầu vào.
- Giới hạn độ sâu expression.
- Dùng iteration bound tường minh.
- Giới hạn số lần gọi function.
- Dùng timeout và cancellation như lớp bảo vệ runtime.

### 7.2. Bounded iteration

Thay vì:

~~~text
while condition:
    perform action
~~~

có thể cho phép:

~~~text
for each item in input.items:
    evaluate item.price > 0
~~~

với input.items là collection có giới hạn kích thước và body không thể thay đổi collection hoặc tạo vòng mới.

Hoặc DSL có thể cung cấp:

~~~text
take(100, input.items)
~~~

để giới hạn số phần tử được xử lý. Giới hạn cần được engine thực thi chứ không chỉ là lời hứa trong tài liệu.

### 7.3. Recursion có thể được thay bằng cấu trúc miền

Nếu bài toán cần duyệt cây, DSL có thể cung cấp toán tử chuyên biệt như descendants hoặc depth-limited traversal thay vì cho phép function tự gọi chính nó.

Engine hiểu cấu trúc traversal và có thể đặt giới hạn depth, visited-node count hoặc cycle detection.

### 7.4. Static bound không thay thế runtime budget

Ngay cả AST hữu hạn cũng có thể thực hiện truy vấn dữ liệu khổng lồ hoặc gọi function có chi phí cao. Cần cả phân tích tĩnh và resource budget runtime.

## 8. Giới hạn biểu đạt giúp tối ưu hóa như thế nào?

Optimizer cần biết semantics của expression để biến đổi mà không làm đổi kết quả quan sát được.

Một DSL biểu thức thuần có thể cho phép:

- Constant folding.
- Dead branch elimination.
- Predicate normalization.
- Common subexpression elimination.
- Predicate pushdown.
- Index selection.
- Query plan reordering.
- Bounded parallel evaluation.

Các phép tối ưu này chỉ an toàn khi contract cho phép.

### 8.1. Constant folding

Biểu thức:

~~~text
2 * 60 + 5
~~~

có thể được tính thành 125 trước runtime nếu kiểu số và semantics overflow/rounding đã được xác định.

Nếu biểu thức phụ thuộc clock hoặc random, không thể thay nó bằng một hằng số khi compile.

### 8.2. Dead branch elimination

Biểu thức:

~~~text
false and expensiveCheck(order)
~~~

có thể được rút gọn thành false nếu DSL dùng short-circuit semantics và expensiveCheck không có side effect cần thực hiện.

Nếu function có tác dụng phụ, bỏ nhánh sẽ thay đổi hành vi. DSL thuần giúp optimizer biết việc loại bỏ là hợp lệ.

### 8.3. Common subexpression elimination

Biểu thức:

~~~text
customer.riskScore > 80
and customer.riskScore > 50
~~~

có thể dùng chung kết quả đọc riskScore nếu giá trị ổn định trong evaluation context.

Nếu riskScore đọc từ service ngoài và có thể đổi giữa hai lần gọi, việc chỉ gọi một lần có thể thay đổi semantics. Giải pháp là snapshot input vào context hoặc khai báo function có semantics ổn định trong một evaluation.

### 8.4. Predicate pushdown

Một query DSL có thể mô tả:

~~~text
from orders
where status == "PAID"
and total > 0
select orderId, total
~~~

Nếu các field và predicate ánh xạ được xuống database, engine có thể tạo SQL chỉ đọc các hàng và cột cần thiết.

Nếu DSL cho phép arbitrary host function trong predicate, engine có thể không chuyển function đó xuống database. Nó phải đánh giá ở application sau khi đọc dữ liệu, có thể tốn nhiều I/O và bộ nhớ.

### 8.5. Parallel evaluation

Các nhánh thuần, độc lập và có chi phí được kiểm soát có thể chạy song song. Nhưng nếu expression đọc mutable state, ghi log có thứ tự, gọi API có rate limit hoặc phụ thuộc vào encounter order, parallelization có thể đổi semantics.

## 9. Phân biệt ngữ nghĩa kết quả với ngữ nghĩa thực thi

DSL cần xác định điều gì được xem là kết quả quan sát được.

Ví dụ, hai expression trả cùng Boolean nhưng một expression gọi dịch vụ ngoài hai lần, expression kia gọi một lần. Chúng có cùng kết quả logic nhưng không tương đương về tác dụng phụ, chi phí hoặc audit.

Có thể mô tả semantics theo nhiều mức:

| Mức | Điều được bảo toàn |
|---|---|
| Value semantics | Giá trị cuối giống nhau |
| Error semantics | Cùng loại lỗi và điều kiện phát sinh |
| Ordering semantics | Cùng thứ tự kết quả hoặc hành động |
| Effect semantics | Cùng side effects quan sát được |
| Resource semantics | Chi phí nằm trong giới hạn contract |
| Temporal semantics | Quan hệ thời gian và deadline được giữ |

Một query DSL có thể bảo đảm thứ tự chỉ khi có ORDER BY. Một rule DSL có thể không bảo đảm thứ tự rule nếu semantics chỉ là tập điều kiện. Một workflow DSL phải định nghĩa rõ thứ tự action.

### 9.1. Short-circuit phải là một phần của contract

Nếu DSL hỗ trợ and và or, cần quy định:

- Có short-circuit không?
- Đánh giá trái sang phải hay không?
- Có cho phép function có side effect không?
- UNKNOWN/null ảnh hưởng kết quả thế nào?
- Engine có được reorder predicate không?

Không thể vừa cho phép side effect tùy ý vừa hứa optimizer được tự do đổi thứ tự.

### 9.2. Exception và error handling

DSL nên phân biệt:

- Parse error.
- Type error.
- Validation error.
- Evaluation error.
- Resource limit exceeded.
- External capability unavailable.
- Cancellation hoặc timeout.

Không nên biến mọi lỗi thành false, vì policy có thể vô tình fail-open. Với quyết định an ninh hoặc quyền truy cập, lỗi đánh giá thường cần fail-closed theo contract.

## 10. Ví dụ: thiết kế một DSL chính sách đơn hàng

Giả sử hệ thống cần cho phép người dùng nghiệp vụ khai báo điều kiện được giảm giá.

DSL:

~~~text
policy "gold-customer-discount"
when
    customer.tier == GOLD
    and order.total >= money("100.00", "VND")
then
    discount = percent("5")
~~~

### 10.1. Schema và kiểu

Context chỉ chứa:

- customer.tier: Enum<CustomerTier>.
- order.total: Money.
- discount: Percent.

Function registry chỉ có:

- money(decimalText, currencyCode) -> Money.
- percent(decimalText) -> Percent.

Không cho truy cập database, filesystem hoặc network trực tiếp.

### 10.2. Static validation

Compiler kiểm tra:

- policy có tên hợp lệ.
- customer.tier tồn tại trong context schema.
- GOLD là member của enum.
- order.total có kiểu Money.
- phép so sánh Money yêu cầu cùng currency.
- percent trả Percent.
- discount có kiểu kết quả được policy hỗ trợ.

Ví dụ sai:

~~~text
order.total >= "100"
~~~

Type checker báo không thể so sánh Money với String.

### 10.3. Evaluation

Application tải customer và order từ nguồn có thẩm quyền, tạo immutable evaluation context, rồi đưa vào engine.

Engine đánh giá biểu thức thuần và trả kết quả discount. Application quyết định cách áp dụng kết quả vào đơn hàng và ghi dữ liệu.

### 10.4. Optimization

Engine có thể:

- Chuẩn hóa biểu thức.
- Tính trước literal money.
- Kiểm tra enum và type một lần khi compile policy.
- Dùng snapshot context để tránh đọc cùng dữ liệu nhiều lần.
- Cache compiled policy theo version.

Engine không được tự gọi thanh toán hoặc gửi email trong lúc đánh giá predicate.

## 11. Ví dụ: DSL truy vấn dữ liệu

Một query DSL có thể cho phép:

~~~text
from customers
where country == "VN"
and status == ACTIVE
select id, displayName
order by displayName
limit 100
~~~

Grammar có cấu trúc rõ giúp compiler xác định:

- Source customers.
- Field country/status.
- Kiểu literal và enum.
- Projection id/displayName.
- Sort key displayName.
- Giới hạn số hàng.

### 11.1. Các giới hạn nên cân nhắc

- Chỉ cho phép source nằm trong catalog được cấp quyền.
- Chỉ expose field được phép đọc.
- Giới hạn join depth hoặc số join.
- Giới hạn số hàng và execution time.
- Không cho raw SQL tùy ý.
- Parameterize literal thay vì nối chuỗi SQL.
- Áp dụng tenant predicate bắt buộc ở tầng có thẩm quyền.
- Có query plan hoặc cost estimate trước khi thực thi.

### 11.2. Optimizer cần schema và statistics

Để chọn index hoặc join order, engine cần metadata về kiểu, cardinality và thống kê. Nếu schema không rõ hoặc function không có semantics, optimizer phải thận trọng và có thể không đẩy predicate xuống database.

### 11.3. Giới hạn biểu đạt có thể tăng tính bảo mật

Nếu DSL không có raw SQL, identifier tùy ý hoặc arbitrary function call, bề mặt injection nhỏ hơn. Tuy nhiên, engine vẫn cần parameter binding, authorization và allowlist. Một DSL parser sai hoặc translator ghép SQL không an toàn vẫn có thể tạo lỗ hổng.

## 12. Ví dụ: DSL desired-state cho cấu hình triển khai

Một DSL triển khai có thể chỉ mô tả trạng thái:

~~~yaml
service:
  name: catalog-api
  replicas: 3
  image: registry.example/catalog-api:2.4.1
  resources:
    cpu: "500m"
    memory: "512Mi"
~~~

Schema có thể kiểm tra:

- replicas là số nguyên trong range.
- image có định dạng được chấp nhận.
- cpu và memory dùng đơn vị hợp lệ.
- name là identifier hợp lệ.

Policy có thể kiểm tra:

- Image phải đến từ registry tin cậy.
- Production yêu cầu resource limits.
- Replicas không vượt quota.
- Service phải có owner.

Controller chịu trách nhiệm reconciliation. DSL không cần cho phép người dùng viết script tùy ý để tạo deployment, gọi shell hoặc truy cập cluster credentials.

### 12.1. Schema validation khác policy validation

Schema kiểm tra hình dạng và kiểu. Policy kiểm tra quy tắc tổ chức hoặc an ninh. Runtime admission kiểm tra quyền và trạng thái cluster. Reconciliation quan sát việc đạt trạng thái.

Các bước nên có diagnostic riêng để người dùng biết manifest sai cấu trúc, vi phạm policy hay chưa thể triển khai vì môi trường.

## 13. Khi nào cần cho phép escape hatch?

Một DSL hẹp có thể không bao phủ mọi trường hợp. Escape hatch là cơ chế cho phép gọi capability bên ngoài DSL.

Ví dụ:

~~~text
where customer.isEligibleForCampaign()
~~~

Nếu isEligibleForCampaign là function được đăng ký, có schema và contract rõ, escape hatch vẫn có thể kiểm soát.

Ngược lại:

~~~text
where eval(userProvidedCode)
~~~

cho phép thực thi mã tùy ý và làm mất phần lớn bảo đảm của DSL.

### 13.1. Thiết kế escape hatch có contract

Một capability được expose nên khai báo:

- Tên ổn định.
- Signature kiểu.
- Version.
- Quyền cần có.
- Side effect.
- Determinism.
- Timeout.
- Retry semantics.
- Giới hạn số lần gọi.
- Cách báo lỗi.

Nếu function có side effect, nên gọi nó qua workflow action hoặc command boundary, không cho optimizer xem nó như pure expression.

### 13.2. Tách policy decision khỏi policy enforcement

DSL có thể trả lời “được phép hay không” dựa trên snapshot dữ liệu. Việc thực hiện hành động cần được application kiểm tra lại ở thời điểm phù hợp nếu state có thể đổi.

Ví dụ policy quyết định khách đủ điều kiện giảm giá; transaction khi thanh toán vẫn phải xác nhận giá, currency và trạng thái đơn hàng.

### 13.3. Plugin không nên có quyền vượt contract

Plugin có thể được triển khai bằng Java hoặc ngôn ngữ tổng quát nhưng DSL chỉ nên nhìn thấy một interface hẹp. Không truyền toàn bộ runtime context hoặc credential nếu plugin chỉ cần một capability nhỏ.

## 14. An toàn thực thi: sandbox và resource budget

DSL thường nhận input từ người dùng hoặc cấu hình có thể thay đổi độc lập với application release. Vì vậy, engine cần coi đặc tả là dữ liệu không đáng tin cậy cho đến khi parse, validate và authorize xong.

### 14.1. Tránh eval và dynamic code loading tùy ý

Không thực thi source DSL bằng cách chuyển trực tiếp sang eval, shell command hoặc reflection. Việc này có thể mở đường cho:

- Đọc file ngoài phạm vi.
- Lộ environment variables hoặc secrets.
- Gọi mạng nội bộ.
- Khởi tạo process.
- Vòng lặp tiêu tốn CPU.
- Đọc hoặc sửa mutable state.
- Bypass authorization.

### 14.2. Allowlist capability

Engine chỉ nên expose những hàm và nguồn dữ liệu đã được cho phép. Authorization cần kiểm tra cả người dùng và resource mà DSL tham chiếu.

Một policy không nên tự cấp quyền chỉ bằng cách ghi tên capability trong source.

### 14.3. Resource limits

Các giới hạn có thể gồm:

- Maximum source size.
- Maximum AST node count.
- Maximum nesting depth.
- Maximum collection size.
- Maximum query rows/bytes.
- Maximum function invocations.
- CPU time budget.
- Wall-clock timeout.
- Memory budget.
- Cancellation token.

Giới hạn cần được enforce ở runtime. Static estimate chỉ là dự báo, không thay thế giới hạn cứng.

### 14.4. Bảo vệ chống denial of service

Một expression nhỏ có thể kích hoạt truy vấn đắt hoặc regex có backtracking nghiêm trọng. Cần kiểm soát:

- Độ phức tạp của pattern.
- Query cost.
- Join cardinality.
- Độ sâu recursion/traversal.
- Kích thước input.
- Số lần gọi capability.
- Concurrent evaluations.

Với regex, cân nhắc engine có thời gian tuyến tính hoặc giới hạn input/time thay vì cho phép pattern không giới hạn trong môi trường nhiều người dùng.

## 15. Versioning và khả năng tương thích của DSL

Khi DSL được lưu trong repository, database hoặc do người dùng quản trị, semantics của nó có thể sống lâu hơn một phiên bản application.

Cần quản lý:

- Grammar version.
- Type/schema version.
- Function registry version.
- Runtime semantics version.
- Deprecation policy.
- Migration tool.
- Compatibility tests.

### 15.1. Thêm syntax có thể phá vỡ cách parse cũ

Một token mới có thể trùng với identifier trước đây. Một precedence mới có thể làm expression cũ được hiểu khác.

Ví dụ, nếu in trước đây là tên field nhưng phiên bản mới dùng làm keyword, parser cũ và mới có thể tạo AST khác nhau.

### 15.2. Thay semantics nguy hiểm hơn thêm syntax

Nếu null == value đổi từ UNKNOWN thành false, policy cũ có thể đổi quyết định dù source không đổi.

Nên version semantics hoặc cung cấp migration/validation report trước khi nâng cấp.

### 15.3. Cache compiled expression theo version

Compiled AST hoặc execution plan cần được gắn với:

- DSL version.
- Schema version.
- Function registry version.
- Compiler/engine version.
- Các compile options có ảnh hưởng semantics.

Nếu cache key bỏ sót một thành phần, engine có thể chạy plan cũ với contract mới.

## 16. Diagnostics và trải nghiệm người viết DSL

Giới hạn biểu đạt chỉ hữu ích nếu người dùng hiểu vì sao một expression bị từ chối.

Diagnostic nên cho biết:

- File hoặc policy nào.
- Dòng/cột hoặc đường dẫn node.
- Expected type và actual type.
- Tên field/function không hợp lệ.
- Capability nào không được phép.
- Giới hạn nào đã vượt.
- Gợi ý sửa cụ thể.
- Nếu có, liên kết tới phiên bản schema hoặc tài liệu tương ứng.

Ví dụ:

~~~text
E-TYPE-014: Không thể so sánh Money với String
Vị trí: pricing.policy:8:21
Biểu thức: order.total >= "100"
Kiểu mong đợi: Money
Kiểu nhận được: String
Gợi ý: dùng money("100.00", "VND") để tạo giá trị có currency.
~~~

Không nên chỉ trả “Invalid expression”. Một DSL hướng tới người dùng nghiệp vụ cần diagnostic dễ hiểu và có thể hành động.

### 16.1. Diagnostic không nên tiết lộ dữ liệu nhạy cảm

Nếu expression tham chiếu dữ liệu mà người viết không có quyền xem, thông báo lỗi không nên in giá trị thực của dữ liệu đó. Có thể hiển thị tên field và kiểu nhưng che giá trị nhạy cảm.

### 16.2. Giữ source map qua compiler transformations

Khi optimizer gộp hoặc biến đổi AST, cần giữ mapping từ node đã biến đổi về source ban đầu. Nếu lỗi runtime phát sinh, engine có thể chỉ ra expression gốc thay vì một node nội bộ.

## 17. Kiểm thử DSL và optimizer

Một DSL cần nhiều lớp kiểm thử vì grammar đúng chưa đủ chứng minh semantics hoặc tối ưu đúng.

### 17.1. Grammar tests

Kiểm tra:

- Expression hợp lệ.
- Token không hợp lệ.
- Precedence và associativity.
- Parentheses.
- Escape string.
- Comment và whitespace.
- Tên reserved.
- Input quá dài hoặc lồng quá sâu.

Nên có negative tests để xác nhận syntax không được hỗ trợ bị từ chối rõ ràng.

### 17.2. Type-checking tests

Tạo fixture cho:

- Field tồn tại/không tồn tại.
- Kiểu đúng/sai.
- Function signature.
- Generic/collection element type.
- Nullability.
- Currency/unit mismatch.
- Unknown enum member.
- Function version không tương thích.

### 17.3. Semantic tests

Với mỗi operator, kiểm tra:

- Giá trị bình thường.
- Giá trị biên.
- Empty/missing/null.
- Exception.
- Short-circuit.
- Determinism.
- Side effects bị cấm.
- Timezone/precision nếu liên quan.

### 17.4. Differential tests cho optimizer

Chạy cùng expression qua:

1. Interpreter tham chiếu không tối ưu.
2. Optimized plan.

So sánh kết quả và error semantics trên nhiều input. Nếu DSL cho phép side effect, cần so sánh cả effect trace hoặc loại bỏ các phép tối ưu không bảo toàn effect.

### 17.5. Property-based tests

Kiểm tra luật của toán tử:

- Associativity.
- Commutativity.
- Identity.
- Idempotence.
- Constant folding tương đương evaluation.
- Predicate pushdown giữ kết quả.
- Serialization rồi parse lại giữ AST semantics.

Chỉ áp dụng luật trên miền và điều kiện đã định nghĩa.

### 17.6. Fuzzing và resource tests

Fuzz parser, type checker và evaluator với input ngẫu nhiên hoặc malformed. Xác nhận engine không crash, không treo vô hạn và không vượt budget.

Test các trường hợp:

- AST rất sâu.
- Collection rất lớn.
- Regex khó.
- Function chậm.
- Query cardinality cao.
- Cancellation giữa evaluation.
- Nhiều request đồng thời.

### 17.7. Compatibility tests

Giữ corpus DSL cũ và chạy qua phiên bản engine mới. Kiểm tra parse tree, type result, evaluation result, diagnostics và policy decisions.

## 18. Chọn mức biểu đạt theo nhu cầu

| Nhu cầu | Mức DSL phù hợp | Bảo đảm có thể hướng tới |
|---|---|---|
| Chỉ cấu hình giá trị | Schema cố định | Kiểu/range, default rõ |
| Viết điều kiện lọc | Expression/predicate DSL | Parse/type check, purity, query optimization |
| Khai báo business policy | Rule/constraint DSL | Static validation, conflict analysis, explainability |
| Ghép dữ liệu | Query/transform DSL | Schema-aware planning, bounded operators |
| Mô tả triển khai | Desired-state DSL | Schema/policy validation, reconciliation |
| Workflow nhiều bước | Workflow DSL | Explicit state, retries, timeout, compensation |
| Thuật toán tùy biến cao | Plugin hoặc general-purpose code | Contract, sandbox/capability và test riêng |

Không cần chọn ngôn ngữ mạnh nhất. Hãy chọn ngôn ngữ nhỏ nhất vẫn diễn đạt được nhu cầu thực tế mà không buộc người dùng phải chèn mã tùy ý ở mọi nơi.

## 19. Quy trình thiết kế giới hạn biểu đạt

1. **Xác định miền.** Liệt kê khái niệm, người dùng và quyết định mà DSL phải mô tả.
2. **Liệt kê use case thật.** Thu thập ví dụ hợp lệ, sai, biên và trường hợp khó.
3. **Chọn semantics trước syntax.** Xác định kiểu, null, ordering, error, side effect và thời điểm đánh giá.
4. **Chọn mức expressiveness.** Cấu hình, expression, rule, pipeline hay workflow.
5. **Định nghĩa grammar nhỏ.** Chỉ thêm cú pháp cần cho use case đã xác định.
6. **Xây AST và source locations.** Giữ cấu trúc để type check, optimize và báo lỗi.
7. **Thiết kế type system.** Dùng domain types, units, enum và nullability rõ ràng.
8. **Allowlist function/capability.** Mỗi function có signature, effect, determinism và cost contract.
9. **Giới hạn control flow và tài nguyên.** Tránh loop/recursion tùy ý; đặt bound, timeout và cancellation.
10. **Xác định phép tối ưu hợp lệ.** Chỉ reorder, fold, pushdown hoặc parallelize khi bảo toàn semantics.
11. **Thiết kế security boundary.** Không expose runtime object, secret hoặc I/O tùy ý.
12. **Quản lý version.** Grammar, schema, function registry và semantics cần tương thích có chủ đích.
13. **Kiểm thử nhiều tầng.** Parser, type checker, semantics, optimizer, fuzz, resource và compatibility.
14. **Theo dõi thực tế.** Thu thập lỗi, chi phí, query plan và nhu cầu mới để mở rộng có kiểm soát.

## 20. Những sai lầm thường gặp

### 20.1. Cho phép mã tổng quát quá sớm

Bắt đầu với eval, shell hoặc arbitrary method invocation làm DSL mất khả năng phân tích. Hãy bắt đầu bằng AST và function registry.

### 20.2. Hạn chế syntax nhưng không định nghĩa semantics

Một grammar nhỏ vẫn có thể mơ hồ về null, overflow, ordering hoặc exception. Syntax ngắn không đồng nghĩa semantics đơn giản.

### 20.3. Cho function có side effect vào predicate

Optimizer có thể bỏ qua, gọi lại hoặc reorder predicate. Tách decision expression khỏi action execution.

### 20.4. Tưởng static validation bảo đảm runtime safety

Type checker không biết quota hiện tại, quyền runtime hoặc trạng thái database. Vẫn cần authorization, consistency check và resource budget.

### 20.5. Tối ưu khi chưa có contract purity

Constant folding hoặc common-subexpression elimination có thể thay đổi số lần đọc clock, gọi API hoặc ghi log. Chỉ đánh dấu function pure khi contract thực sự đúng.

### 20.6. Không giới hạn chi phí

AST hữu hạn vẫn có thể tạo truy vấn khổng lồ hoặc regex rất đắt. Cần budget ở cả compile và runtime.

### 20.7. Không quản lý version semantics

Một thay đổi nhỏ trong precedence, null behavior hoặc function implementation có thể đổi kết quả policy đã lưu. Cần version và compatibility tests.

### 20.8. Diagnostic chỉ dành cho người viết compiler

Nếu lỗi chỉ hiện stack trace hoặc node nội bộ, người dùng không biết sửa DSL thế nào. Diagnostic phải gắn với khái niệm miền và source location.

## 21. Nguyên tắc ghi nhớ

Giới hạn biểu đạt giúp DSL có một hợp đồng rõ về cú pháp, kiểu, function, tác dụng phụ và tài nguyên. Hợp đồng đó cho phép engine phân tích tĩnh, phát hiện lỗi sớm, lập kế hoạch và tối ưu trong phạm vi an toàn.

DSL quá tổng quát thường khó chứng minh termination, khó kiểm soát side effect và khó tối ưu. DSL quá hẹp lại buộc người dùng tạo workaround hoặc chèn mã ngoài. Thiết kế tốt cần tìm mức biểu đạt vừa đủ cho miền, rồi cung cấp escape hatch có contract rõ khi thực sự cần.

**Chọn giới hạn biểu đạt theo những gì engine cần kiểm tra và bảo đảm.** Giữ expression thuần khi cần tối ưu; tách action có side effect; định nghĩa kiểu và semantics rõ; giới hạn tài nguyên; giữ source mapping và version; kiểm thử cả chương trình gốc lẫn optimized plan.
