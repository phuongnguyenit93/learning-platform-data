# DSL nội bộ, DSL bên ngoài và các đánh đổi

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích DSL (Domain-Specific Language) và phân biệt nó với ngôn ngữ lập trình đa dụng.
- Phân biệt DSL nội bộ được nhúng trong một ngôn ngữ host với DSL bên ngoài có cú pháp và parser riêng.
- Biểu diễn cùng một quy tắc miền bằng API fluent, cấu hình và ngôn ngữ có grammar riêng.
- Phân tích các lớp syntax, parsing, AST, semantic validation và execution.
- So sánh interpreter, compiler và cách dịch DSL sang một biểu diễn khác.
- Đánh giá trade-off về type safety, tooling, khả năng đọc, khả năng mở rộng, bảo trì và hiệu năng.
- Thiết kế thông báo lỗi, versioning, security boundary và test cho DSL.
- Chọn cách tiếp cận phù hợp với người viết DSL, độ phức tạp của miền và vòng đời hệ thống.
- Nhận diện khi một API hoặc configuration schema đã đủ, không cần xây ngôn ngữ riêng.

## 1. DSL là gì?

DSL (Domain-Specific Language) là ngôn ngữ được thiết kế để diễn đạt một nhóm vấn đề trong một miền cụ thể. Nó cung cấp từ vựng, cấu trúc và quy tắc phù hợp với công việc mà người dùng cần mô tả.

Ví dụ:

- SQL mô tả dữ liệu cần truy vấn và các điều kiện lọc.
- Regular expression mô tả mẫu chuỗi cần nhận diện.
- CSS mô tả cách trình bày phần tử giao diện.
- Terraform configuration mô tả hạ tầng mong muốn.
- Build script mô tả task và quan hệ trong quá trình build.
- Rule language mô tả điều kiện và hành động nghiệp vụ.

DSL tập trung vào một miền, trong khi ngôn ngữ đa dụng như Java, Kotlin, Python hoặc C# được thiết kế để giải quyết nhiều loại bài toán.

### 1.1. DSL diễn đạt ý định của miền

Giả sử nghiệp vụ cần tìm các đơn hàng đã thanh toán có tổng tiền lớn hơn 1.000 và sắp xếp theo thời gian tạo.

Một cách viết thủ tục có thể mô tả từng bước:

~~~java
List<Order> result = new ArrayList<>();

for (Order order : orders) {
    if (order.status() == Status.PAID
            && order.total().compareTo(limit) > 0) {
        result.add(order);
    }
}

result.sort(
    Comparator.comparing(Order::createdAt).reversed()
);
~~~

Một DSL có thể diễn đạt gần với ý định:

~~~text
orders
  where status is PAID
  and total > 1000
  order by createdAt descending
~~~

Mô tả thứ hai cho biết tập dữ liệu mong muốn và điều kiện chọn. Engine có thể quyết định dùng index, scan, query plan hoặc một chiến lược thực thi khác.

DSL có giá trị khi nó giúp người dùng nói bằng khái niệm của miền, thay vì buộc họ mô tả mọi chi tiết triển khai.

### 1.2. DSL không tự động làm hệ thống khai báo

Một DSL có thể chứa câu lệnh thủ tục:

~~~text
open file
read line
increment counter
write output
~~~

Nó vẫn là DSL vì được thiết kế cho một miền, nhưng không nhất thiết là declarative.

Tính khai báo phụ thuộc vào semantics của ngôn ngữ: người dùng mô tả kết quả, điều kiện hoặc quy tắc; engine quyết định cách thực hiện. DSL là phạm vi ngôn ngữ chuyên biệt, còn declarative là một đặc điểm về cách diễn đạt và điều khiển.

## 2. DSL nội bộ và DSL bên ngoài

Hai cách tổ chức phổ biến:

- **DSL nội bộ (internal DSL hoặc embedded DSL)**: sử dụng cú pháp và khả năng của một ngôn ngữ host để tạo API có vẻ như một ngôn ngữ chuyên biệt.
- **DSL bên ngoài (external DSL)**: có cú pháp, grammar và parser riêng, độc lập với cú pháp của ngôn ngữ host.

~~~text
DSL nội bộ
Domain expression
       |
       v
Host language parser/compiler
       |
       v
Typed API / object model
       |
       v
Library or engine

DSL bên ngoài
Domain text
       |
       v
Lexer / Parser
       |
       v
AST
       |
       v
Semantic validation
       |
       v
Interpreter / Compiler
       |
       v
Execution
~~~

Cả hai có thể tạo cùng một AST hoặc gọi cùng một engine. Khác biệt chính nằm ở cách người dùng viết mô tả và chi phí xây dựng tooling.

## 3. DSL nội bộ: dùng ngôn ngữ host làm cú pháp

DSL nội bộ thường được xây bằng API fluent, method chaining, lambda, builder hoặc extension function.

Ví dụ Java:

~~~java
Query<Order> query =
    query(Order.class)
        .where(order -> order.status() == Status.PAID)
        .and(order -> order.total().compareTo(limit) > 0)
        .orderBy(Order::createdAt, DESC)
        .select(Order::id);
~~~

Đây là ví dụ minh họa một API giả định. Nó cho thấy người dùng kết hợp các thao tác theo từ vựng của miền, nhưng vẫn viết cú pháp Java.

Một DSL nội bộ có thể được thực thi ngay, hoặc chỉ tạo một object graph mô tả truy vấn để engine xử lý sau.

### 3.1. Fluent API

Fluent API dùng method chaining để tạo biểu thức gần với câu tự nhiên:

~~~java
deployment()
    .name("orders-api")
    .replicas(3)
    .expose(port(8080))
    .withHealthCheck(http("/health"))
    .build();
~~~

Ưu điểm:

- Dễ tích hợp với IDE.
- Có thể dùng compiler để kiểm tra kiểu.
- Không cần viết parser riêng.
- Dễ tái sử dụng type, generic và thư viện host.
- Refactoring và navigation thường được tooling của host hỗ trợ.

Hạn chế:

- Cú pháp bị giới hạn bởi ngôn ngữ host.
- Có thể dài và nhiều dấu ngoặc.
- Tên method và overload có thể làm API khó đọc.
- Người dùng vẫn cần hiểu ít nhất một phần ngôn ngữ host.
- Khó tạo cú pháp gần với ngôn ngữ nghiệp vụ hoàn toàn mới.

### 3.2. Builder pattern

Builder phù hợp khi mô tả một object cấu hình có nhiều trường tùy chọn:

~~~java
HttpClientConfig config = HttpClientConfig.builder()
    .connectTimeout(Duration.ofSeconds(2))
    .readTimeout(Duration.ofSeconds(5))
    .maxConnections(100)
    .followRedirects(false)
    .build();
~~~

Builder có thể cung cấp default, validation và kiểu dữ liệu rõ ràng.

Tuy nhiên, một builder không tự động trở thành DSL tốt. Nếu API chỉ là danh sách setter dài mà không thể hiện khái niệm miền hoặc quan hệ giữa các lựa chọn, người dùng vẫn phải hiểu quá nhiều chi tiết triển khai.

### 3.3. Lambda và higher-order function

Ngôn ngữ host có lambda cho phép DSL nội bộ nhận biểu thức do người dùng cung cấp:

~~~kotlin
pipeline {
    source<Order>()
    filter { status == PAID }
    map { customerId to total }
    groupBy { customerId }
}
~~~

Đây là phong cách có thể thấy trong Kotlin DSL. Lambda receiver và extension function giúp biểu diễn cú pháp gọn, có ngữ cảnh.

Ưu điểm là compiler vẫn kiểm tra một phần kiểu và tên thành viên. Hạn chế là semantics có thể bị ảnh hưởng bởi quy tắc của host language, scope resolution hoặc overload.

### 3.4. Type safety của DSL nội bộ

Nếu API được thiết kế bằng kiểu cụ thể, compiler có thể từ chối một số biểu thức sai:

~~~java
Query<Order> orders = query(Order.class);

orders.where(order -> order.total() > 100);
~~~

Ví dụ này có thể cần kiểu số phù hợp; điểm chính là lambda nhận Order nên IDE có thể gợi ý các thuộc tính hợp lệ.

Tuy nhiên, type safety không bảo vệ mọi điều kiện:

- Giá trị runtime có thể ngoài miền.
- Hai trường có thể không thỏa invariant liên trường.
- Dữ liệu database có thể đã thay đổi.
- Người gọi có thể dùng raw type hoặc reflection.
- API có thể cho phép chuỗi tự do và chỉ kiểm tra lúc chạy.

Type system hỗ trợ DSL nội bộ nhưng không thay thế domain validation và runtime checks.

## 4. DSL bên ngoài: định nghĩa cú pháp riêng

DSL bên ngoài có ngôn ngữ riêng, không bị ràng buộc trực tiếp bởi cú pháp Java, Kotlin hoặc Python.

Ví dụ một rule:

~~~text
rule "discount-for-loyal-customer"
when
    customer.memberYears >= 3
    and order.total >= 500
then
    applyDiscount(order, 10 percent)
end
~~~

Người dùng không cần viết dấu ngoặc, generic hay lambda theo ngôn ngữ host. Cú pháp có thể dùng từ vựng nghiệp vụ quen thuộc.

### 4.1. Cấu trúc cơ bản

Một DSL bên ngoài thường có các thành phần:

1. **Lexical syntax**: token như identifier, number, string, keyword và operator.
2. **Grammar**: quy tắc kết hợp token thành biểu thức và câu lệnh.
3. **Parser**: kiểm tra chuỗi có tuân theo grammar hay không.
4. **AST**: biểu diễn cấu trúc cú pháp dưới dạng cây.
5. **Semantic analysis**: kiểm tra tên, kiểu, quyền và quan hệ có ý nghĩa không.
6. **Execution model**: interpreter, compiler hoặc translator xử lý AST.

~~~text
Source text
    |
    v
Lexer
    |
    v
Tokens
    |
    v
Parser
    |
    v
Abstract Syntax Tree
    |
    v
Semantic analysis
    |
    v
Validated representation
    |
    v
Interpreter / compiler
    |
    v
Result
~~~

### 4.2. Grammar

Grammar mô tả những biểu thức hợp lệ.

Ví dụ grammar rút gọn cho truy vấn:

~~~text
query       ::= "from" identifier
                "where" expression
                "select" fieldList

expression  ::= comparison
                | expression "and" expression
                | expression "or" expression

comparison  ::= field operator literal

operator    ::= "==" | "!=" | ">" | ">=" | "<" | "<="
fieldList   ::= identifier ("," identifier)*
~~~

Grammar này chỉ minh họa một ngôn ngữ nhỏ. Một grammar thực tế cần quy định precedence, associativity, parentheses, literal types, comment, escaping và lỗi cú pháp.

Nếu không quy định precedence, biểu thức có thể có nhiều cách hiểu:

~~~text
a == 1 or b == 2 and c == 3
~~~

Engine phải xác định and có ưu tiên cao hơn or hay yêu cầu người viết dùng ngoặc.

### 4.3. AST

Parser chuyển source text thành Abstract Syntax Tree (AST).

Ví dụ:

~~~text
from orders
where status == PAID and total > 1000
select id, total
~~~

Có thể tạo cây:

~~~text
Query
├── Source: orders
├── Filter
│   └── And
│       ├── Equal
│       │   ├── Field(status)
│       │   └── Enum(PAID)
│       └── GreaterThan
│           ├── Field(total)
│           └── Number(1000)
└── Projection
    ├── Field(id)
    └── Field(total)
~~~

AST bỏ qua chi tiết bề mặt không cần thiết và giữ cấu trúc có ý nghĩa để validator hoặc engine xử lý.

AST cũng giúp hệ thống:

- In lại biểu thức theo format chuẩn.
- Phát hiện biểu thức tương đương.
- Tối ưu điều kiện.
- Dịch sang SQL hoặc query plan.
- Phân tích quyền truy cập.
- Sinh thông báo lỗi gắn với vị trí source.

### 4.4. Concrete syntax tree và AST

Concrete Syntax Tree (CST) có thể giữ nhiều chi tiết cú pháp như dấu ngoặc, dấu phẩy, comment hoặc vị trí token. AST thường giữ cấu trúc ngữ nghĩa cần thiết cho xử lý.

Một formatter hoặc IDE có thể cần CST để bảo toàn cách người dùng viết. Một execution engine thường chỉ cần AST đã chuẩn hóa.

Không phải parser nào cũng tạo cả hai. Lựa chọn phụ thuộc yêu cầu tooling và diagnostics.

## 5. Cùng một miền, hai cách biểu diễn

Giả sử cần mô tả một rule giảm giá cho khách hàng thân thiết.

### 5.1. DSL nội bộ

~~~kotlin
discountRule("loyal-customer") {
    whenCustomer {
        memberYears greaterThanOrEqual 3
    }

    whenOrder {
        total greaterThanOrEqual money(500, USD)
    }

    then {
        applyPercentDiscount(10)
    }
}
~~~

### 5.2. DSL bên ngoài

~~~text
rule "loyal-customer"
when customer.memberYears >= 3
 and order.total >= 500 USD
then discount order by 10 percent
end
~~~

### 5.3. So sánh

| Tiêu chí | DSL nội bộ | DSL bên ngoài |
|---|---|---|
| Cú pháp | Theo host language | Cú pháp riêng |
| Parser | Dùng parser host | Cần lexer/parser hoặc parser generator |
| Type checking | Có thể tận dụng compiler host | Cần semantic/type checker riêng |
| IDE support | Thường có sẵn một phần | Cần xây hoặc tích hợp tooling |
| Người dùng không phải lập trình viên | Vẫn có thể cần biết host language | Có thể thiết kế từ vựng gần miền |
| Khả năng kiểm soát cú pháp | Bị giới hạn bởi host | Chủ động hơn |
| Chi phí ban đầu | Thường thấp hơn | Thường cao hơn |
| Versioning | Gắn với API/library | Cần version grammar và semantics |
| Security | Phụ thuộc API được expose | Cần sandbox và giới hạn capability |
| Debugging | Dựa vào debugger host | Cần source map, diagnostics và trace riêng |

Không có lựa chọn tốt nhất tuyệt đối. DSL nội bộ phù hợp khi người dùng là lập trình viên và host language đã cung cấp cú pháp đủ biểu đạt. DSL bên ngoài phù hợp khi cần cú pháp độc lập, người dùng không nên phụ thuộc host language hoặc cần kiểm soát chặt biểu thức được phép.

## 6. Semantics quan trọng hơn cú pháp đẹp

Syntax trả lời "viết như thế nào?". Semantics trả lời "biểu thức có nghĩa gì?".

Hai DSL có thể có cú pháp khác nhau nhưng cùng semantics. Ngược lại, hai biểu thức giống nhau về mặt cú pháp có thể mang ý nghĩa khác nếu quy tắc được định nghĩa mơ hồ.

Ví dụ:

~~~text
price > 100 and status == ACTIVE
~~~

Cần xác định:

- price có thể null không?
- 100 là số nguyên, decimal hay Money?
- So sánh tiền tệ khác nhau xử lý ra sao?
- ACTIVE là enum, string hay symbol?
- and có short-circuit không?
- Biểu thức được đánh giá trên một snapshot hay dữ liệu thay đổi?
- Lỗi khi thiếu field được báo lúc parse, validate hay runtime?

Nếu semantics không rõ, DSL trở thành cú pháp đẹp che giấu hành vi khó dự đoán.

### 6.1. Kiểu và coercion

Một DSL nên xác định rõ quy tắc kiểu:

- Có tự chuyển string sang number không?
- Có so sánh integer với decimal không?
- Null được xử lý thế nào?
- Có implicit timezone conversion không?
- Enum có phân biệt chữ hoa/thường không?
- Phép cộng Money khác currency có bị từ chối không?

Implicit coercion tiện cho người viết nhưng có thể làm lỗi khó phát hiện. Với DSL dùng trong nghiệp vụ hoặc cấu hình nhạy cảm, quy tắc chuyển kiểu tường minh thường dễ kiểm soát hơn.

### 6.2. Pure expression và effectful command

Một biểu thức thuần chỉ tính kết quả từ input:

~~~text
order.total > 1000
~~~

Một command có thể tạo side effect:

~~~text
sendEmail(customer.email, "Order approved")
~~~

Trộn hai loại mà không có ranh giới sẽ làm việc tối ưu, cache và kiểm thử khó hơn.

Một thiết kế có thể phân biệt:

- Expression: đọc dữ liệu và trả giá trị.
- Rule: đánh giá điều kiện.
- Command: yêu cầu một hành động.
- Effect handler: thực hiện hành động bên ngoài.

Nếu DSL chỉ dành cho truy vấn hoặc policy, nên hạn chế capability ghi dữ liệu và gọi mạng. Nếu DSL là workflow language, cần mô hình hóa retry, timeout, compensation và idempotency rõ ràng.

## 7. Interpreter, compiler và translator

Sau khi có AST và semantic model, DSL cần một cách thực thi.

### 7.1. Interpreter

Interpreter duyệt AST và đánh giá trực tiếp.

~~~text
AST
 |
 v
Evaluate node
 |
 +--> Read field
 |
 +--> Evaluate operator
 |
 +--> Combine result
 |
 v
Return value
~~~

Ưu điểm:

- Dễ xây dựng cho ngôn ngữ nhỏ.
- Có thể cung cấp diagnostics rõ.
- Không cần sinh mã nguồn.
- Có thể giới hạn operation được phép.

Hạn chế:

- Có overhead khi duyệt AST nhiều lần.
- Tối ưu có thể cần thêm lớp phân tích.
- Cần quản lý runtime context và type conversion.

### 7.2. Compiler

Compiler dịch DSL sang một biểu diễn khác trước khi chạy:

- Bytecode.
- Java source.
- SQL.
- Query plan.
- Workflow graph.
- Một IR (Intermediate Representation) nội bộ.

Ví dụ:

~~~text
DSL source
    |
    v
AST
    |
    v
Semantic validation
    |
    v
Intermediate representation
    |
    v
SQL query plan
    |
    v
Database execution
~~~

Compiler có thể tối ưu trước khi chạy, nhưng việc sinh mã cần chú ý escaping, type mapping, source mapping và security.

### 7.3. Translator sang SQL

Một query DSL có thể dịch biểu thức thành SQL parameterized:

~~~text
from orders
where status == PAID and total > 1000
select id, total
~~~

Tương ứng về ý tưởng:

~~~sql
SELECT id, total
FROM orders
WHERE status = ?
  AND total > ?;
~~~

Giá trị phải được bind parameter, không nối chuỗi trực tiếp để tạo SQL. Identifier và tên cột cần được kiểm tra theo metadata cho phép vì parameter binding không thay thế việc kiểm tra identifier.

### 7.4. Interpreter hay compiler?

| Tiêu chí | Interpreter | Compiler / Translator |
|---|---|---|
| Cách chạy | Đánh giá AST trực tiếp | Dịch sang biểu diễn khác |
| Độ phức tạp ban đầu | Thường thấp với DSL nhỏ | Cao hơn |
| Tối ưu | Có thể tối ưu AST/runtime | Có thể tối ưu trước execution |
| Portability | Phụ thuộc interpreter | Phụ thuộc target backend |
| Debugging | Dễ gắn node với source | Cần source mapping qua nhiều lớp |
| Hiệu năng | Có overhead diễn giải | Có thể tận dụng target runtime |
| Bảo mật | Giới hạn evaluator/capability | Kiểm soát code generation và target |

Một hệ thống có thể kết hợp cả hai: interpreter cho preview hoặc validation, compiler cho execution quy mô lớn.

## 8. Từ DSL text tới thực thi an toàn

Một external DSL không nên chuyển source text trực tiếp thành lệnh tùy ý. Cần pipeline có kiểm soát.

~~~text
Input text
    |
    v
Lexing and parsing
    |
    v
AST
    |
    v
Name and type resolution
    |
    v
Domain validation
    |
    v
Authorization / capability check
    |
    v
Plan generation
    |
    v
Execution with limits
~~~

Mỗi bước có một trách nhiệm:

- Parser xác minh cú pháp.
- Name resolution xác minh field, function và symbol có tồn tại.
- Type checker kiểm tra kiểu toán hạng.
- Domain validator kiểm tra điều kiện miền.
- Authorization xác minh người viết DSL được phép dùng capability nào.
- Planner chọn cách thực thi.
- Runtime áp dụng timeout, quota và cancellation.

### 8.1. Không dùng eval tùy tiện

Không nên thực thi DSL bằng cách đưa chuỗi do người dùng cung cấp vào eval hoặc shell command.

Điều này có thể biến DSL thành quyền thực thi code của host environment.

Hãy parse thành AST có grammar giới hạn và chỉ cho phép các node, operator, function đã được định nghĩa. Nếu cần gọi service, expose một tập capability nhỏ qua interface rõ ràng.

### 8.2. Resource limits

Một DSL có thể gây quá tải ngay cả khi không có lệnh nguy hiểm:

- Biểu thức đệ quy sâu.
- Regex có catastrophic backtracking.
- Join hoặc graph traversal quá lớn.
- Query không giới hạn số hàng.
- Workflow lặp vô hạn.
- Function tốn CPU hoặc chờ mạng quá lâu.

Cần giới hạn độ sâu AST, thời gian thực thi, số node được đánh giá, số hàng trả về, concurrency và quyền gọi dịch vụ.

### 8.3. Sandboxing

Sandbox giới hạn môi trường mà DSL có thể truy cập.

Một policy DSL có thể chỉ được đọc các field đã công bố và gọi các hàm thuần. Nó không cần quyền đọc filesystem, environment variable hoặc mở network connection.

Least privilege giúp giảm thiệt hại khi người dùng viết biểu thức sai hoặc cố tình lạm dụng ngôn ngữ.

## 9. Error reporting và trải nghiệm người viết DSL

Thông báo lỗi tốt cần trỏ tới vị trí trong source và giải thích cách sửa.

Ví dụ lỗi kém:

~~~text
Invalid expression
~~~

Ví dụ tốt hơn:

~~~text
policy.rules:12:18
Unknown field: customer.membershipYears
Did you mean: customer.memberYears?
~~~

Một DSL nên phân loại lỗi:

- Lexical error: ký tự hoặc token không hợp lệ.
- Syntax error: token không phù hợp grammar.
- Name resolution error: field hoặc function không tồn tại.
- Type error: toán hạng không tương thích.
- Domain error: biểu thức vi phạm quy tắc miền.
- Permission error: người viết không có quyền dùng capability.
- Runtime error: dữ liệu hoặc dependency thực tế không đáp ứng.

### 9.1. Source location

Parser nên giữ source span hoặc vị trí dòng/cột trên AST. Khi semantic checker phát hiện lỗi ở node, nó có thể trỏ về vị trí trong file gốc.

Nếu DSL được dịch sang SQL hoặc Java, source mapping giúp nối lỗi backend trở lại biểu thức mà người dùng viết.

### 9.2. Diagnostic có thể hành động

Diagnostic nên chứa:

- File hoặc tên policy.
- Dòng và cột.
- Error code ổn định.
- Thông báo dễ hiểu.
- Gợi ý nếu có.
- Phân loại lỗi để IDE hoặc CI xử lý.

Không nên đưa stack trace nội bộ hoặc secret vào thông báo cho người dùng.

## 10. Versioning và schema evolution của DSL

DSL cũng là một public contract. Khi người dùng đã viết hàng trăm policy hoặc build script, thay đổi grammar có thể phá tài liệu hiện có.

Cần có chiến lược:

- Version grammar hoặc language feature.
- Quy tắc deprecation.
- Migration tool hoặc formatter.
- Compatibility test cho file cũ.
- Error rõ khi gặp syntax không hỗ trợ.
- Tách version cú pháp khỏi version runtime khi cần.

### 10.1. Thay đổi additive và breaking change

Thường ít rủi ro hơn:

- Thêm function mới không làm thay đổi nghĩa function cũ.
- Thêm optional property có default ổn định.
- Thêm keyword không trùng identifier hợp lệ hiện tại.

Có thể là breaking change:

- Đổi precedence operator.
- Đổi null semantics.
- Đổi kiểu trả về.
- Đổi nghĩa function hiện có.
- Đổi default behavior.
- Xóa keyword hoặc field.
- Thay đổi cách xử lý lỗi.

Thay đổi semantics có thể nguy hiểm hơn thay đổi syntax vì cùng một file DSL có thể chạy ra kết quả khác mà không báo lỗi.

### 10.2. Migration và compatibility

Có thể hỗ trợ hai phiên bản trong một giai đoạn:

~~~text
Old DSL file
    |
    v
Version-aware parser
    |
    v
Normalized AST
    |
    v
Current execution engine
~~~

Một lựa chọn khác là chuyển file cũ sang format mới bằng migration tool và yêu cầu review trước khi áp dụng.

Với DSL có tác động đến tiền, quyền truy cập hoặc hạ tầng, nên yêu cầu validation và preview trước khi triển khai version mới.

## 11. Testing DSL

Kiểm thử DSL cần bao phủ grammar, semantics và execution.

### 11.1. Parser tests

Kiểm tra:

- Source hợp lệ tạo AST mong đợi.
- Syntax sai trả diagnostic đúng dòng/cột.
- Operator precedence đúng.
- Parentheses được xử lý đúng.
- String escaping và Unicode.
- Comment và whitespace.
- Input rỗng hoặc quá lớn.

### 11.2. Semantic tests

Kiểm tra:

- Field tồn tại.
- Function được phép gọi.
- Kiểu hai toán hạng tương thích.
- Enum value hợp lệ.
- Quy tắc miền được áp dụng.
- Capability bị cấm bị từ chối.
- Null và missing field có semantics rõ.

### 11.3. Golden tests

Golden test lưu source DSL và kết quả AST, normalized form hoặc output được mong đợi.

Khi grammar hoặc formatter thay đổi, test cho thấy khác biệt để reviewer đánh giá.

### 11.4. Property-based và fuzz testing

Sinh biểu thức ngẫu nhiên hoặc biến đổi source để kiểm tra:

- Parser không crash.
- AST luôn thỏa invariant nội bộ.
- Input sai được báo lỗi thay vì gây lỗi không kiểm soát.
- Interpreter và compiler cho kết quả tương đương.
- Resource limits được tuân thủ.

### 11.5. Differential testing

Nếu DSL có cả interpreter và compiler, chạy cùng tập input qua hai backend và so sánh kết quả.

Đây là cách phát hiện khác biệt semantics giữa hai đường thực thi.

### 11.6. End-to-end tests

Kiểm tra toàn bộ chuỗi:

1. Đọc file DSL.
2. Parse.
3. Validate.
4. Kiểm tra quyền.
5. Tạo execution plan.
6. Chạy trên fixture hoặc sandbox.
7. Xác minh output và side effect.

Với DSL có khả năng thay đổi hệ thống, nên có dry-run hoặc preview để người dùng xem kế hoạch trước khi apply.

## 12. Khi nào nên chọn DSL nội bộ?

DSL nội bộ thường phù hợp khi:

- Người dùng chủ yếu là lập trình viên.
- Host language đã được sử dụng rộng rãi trong dự án.
- Cú pháp hiện có đủ diễn đạt domain.
- Type safety và IDE support quan trọng.
- Cần triển khai nhanh và giảm chi phí parser.
- Logic DSL gắn chặt với API hoặc object model của ứng dụng.

Ví dụ:

- Query builder trong Java/Kotlin.
- Build logic trong Gradle Kotlin DSL.
- Test fixture builder.
- API cấu hình pipeline trong thư viện.
- Rule composition nội bộ cho service.

Không nên chọn internal DSL chỉ vì nó ngắn. Nếu method chaining tạo ra nhiều overload khó hiểu, lambda lồng sâu và lỗi compile khó đọc, API có thể tệ hơn một cấu hình đơn giản.

## 13. Khi nào nên chọn DSL bên ngoài?

External DSL phù hợp khi:

- Người dùng không nên phải biết host language.
- Cần cú pháp gần ngôn ngữ nghiệp vụ.
- Cần giới hạn tập biểu thức được phép.
- File DSL cần được lưu, review và version độc lập.
- Nhiều ứng dụng hoặc runtime khác nhau cần đọc cùng một format.
- Cần tooling riêng như editor, formatter, linter hoặc language server.

Ví dụ:

- Policy language.
- Rule engine.
- Workflow definition.
- Query language chuyên biệt.
- Configuration language cho hạ tầng hoặc sản phẩm.

Chi phí phải tính:

- Grammar và parser.
- AST và semantic checker.
- Error reporting.
- IDE support.
- Versioning và migration.
- Security review.
- Test matrix.
- Tài liệu và đào tạo người dùng.

External DSL có thể đem lại cú pháp tốt hơn nhưng cần một đội chịu trách nhiệm cho ngôn ngữ như một sản phẩm lâu dài.

## 14. Khi nào không nên xây DSL riêng?

Không nên tạo DSL mới nếu một giải pháp đơn giản đã đủ:

- Một cấu hình YAML/JSON có schema.
- Một fluent API nhỏ.
- Một tập enum và option rõ ràng.
- Một SQL query hoặc query builder hiện có.
- Một thư viện biểu thức đã được kiểm chứng.
- Một function thuần có tham số rõ ràng.

Dấu hiệu overengineering:

- Grammar chỉ có vài trường cấu hình.
- Người dùng phải học một ngôn ngữ mới để đổi một giá trị.
- Có nhiều cách viết nhưng không tạo thêm khả năng.
- Error message khó hiểu hơn API thông thường.
- DSL phải expose gần như toàn bộ host language để đủ sức biểu đạt.
- Chi phí versioning và tooling lớn hơn lợi ích.

Một nguyên tắc hữu ích: chỉ tạo ngôn ngữ riêng khi miền có từ vựng, cấu trúc và quy tắc đủ ổn định để biện minh cho một abstraction mới.

## 15. Cấu hình khai báo, API fluent và DSL

Các hình thức này có thể giao nhau, nhưng có trọng tâm khác nhau.

| Hình thức | Mục tiêu | Cách diễn đạt | Consumer |
|---|---|---|---|
| Configuration | Chọn giá trị và tùy chọn | YAML, JSON, properties | Config loader / framework |
| Fluent API | Gọi thao tác theo chuỗi dễ đọc | Method chaining | Host runtime |
| Internal DSL | Mô tả miền qua host syntax | Lambda, builder, extension | Compiler host và library |
| External DSL | Cú pháp riêng cho miền | Grammar riêng | Parser và engine |
| General-purpose language | Giải quyết nhiều loại vấn đề | Cú pháp đa dụng | Compiler/interpreter tổng quát |

Một file YAML có schema có thể là configuration language, nhưng không nhất thiết là DSL giàu biểu thức. Khi bắt đầu thêm điều kiện, toán tử, function và control flow, hệ thống đang tiến gần tới một DSL và cần xử lý semantics, security và versioning tương ứng.

## 16. Ví dụ thiết kế DSL truy vấn đơn giản

Giả sử cần một DSL chỉ cho phép đọc danh sách đơn hàng. Phạm vi ban đầu:

- Chỉ đọc một số entity đã đăng ký.
- Chỉ dùng field được allowlist.
- Chỉ hỗ trợ toán tử so sánh và logic.
- Không có lệnh update/delete.
- Có giới hạn số hàng trả về.

Source:

~~~text
from Order
where status == PAID and total >= 1000
select id, customerId, total
limit 100
~~~

### 16.1. Grammar rút gọn

~~~text
query       ::= "from" entity
                "where" expression
                "select" fields
                ["limit" integer]

expression  ::= term ("and" term)*
term        ::= field operator literal
operator    ::= "==" | "!=" | ">" | ">=" | "<" | "<="
fields      ::= field ("," field)*
~~~

Grammar này cố ý giới hạn and và chưa hỗ trợ or, parentheses hoặc function. Bắt đầu với tập con nhỏ giúp dễ kiểm tra và dự đoán semantics.

### 16.2. Semantic validation

Sau parse, engine kiểm tra:

- Order có nằm trong entity allowlist không?
- status, total, id và customerId có phải field được phép không?
- PAID có phải enum value hợp lệ của status không?
- 1000 có thể so sánh với kiểu total không?
- limit có nằm trong giới hạn cho phép không?
- Người gọi có quyền đọc Order không?

Một source có cú pháp hợp lệ nhưng dùng field không tồn tại vẫn phải bị từ chối.

### 16.3. Execution plan

Sau validation, compiler có thể tạo plan:

~~~text
Scan Order
  |
  v
Filter status = PAID
  AND total >= 1000
  |
  v
Project id, customerId, total
  |
  v
Limit 100
~~~

Plan có thể được dịch sang SQL parameterized hoặc chạy qua query engine nội bộ.

### 16.4. Giới hạn quyền

DSL này không cho người viết tự gọi method Java tùy ý. Nó chỉ expose entity, field, operator và operation đã được định nghĩa.

Đó là một security boundary. Nếu sau này thêm function như fetchUrl hoặc executeScript, cần đánh giá lại quyền và resource limit trước khi triển khai.

## 17. Thiết kế API của DSL như một sản phẩm

Dù internal hay external, DSL cần một hợp đồng ổn định.

Các câu hỏi thiết kế:

- Ai là người viết DSL?
- Họ có kỹ năng nào?
- Miền nào được phép mô tả?
- Những khái niệm nào cần có tên riêng?
- Những biểu thức nào bị cấm?
- Giá trị mặc định là gì?
- Lỗi được phát hiện ở compile time hay runtime?
- Có cần preview/dry-run không?
- Ai sở hữu version và migration?
- Làm thế nào đo mức sử dụng và lỗi?

### 17.1. Từ vựng phải khớp miền

Tên như customer, order, quota và retry dễ hiểu hơn tên triển khai như table_17 hoặc internalFlag2.

Nhưng không nên tạo từ đồng nghĩa quá nhiều. Một khái niệm nên có tên ổn định, tài liệu và semantics nhất quán.

### 17.2. Defaults phải rõ

Nếu không khai báo timeout, retry hoặc limit, DSL cần quy định default.

Default có thể ảnh hưởng hành vi và an toàn. Nên hiển thị default trong documentation, diagnostic hoặc normalized representation để người dùng biết engine sẽ làm gì.

### 17.3. Không che giấu tác dụng phụ

Nếu một DSL có thể ghi dữ liệu hoặc gọi dịch vụ, người dùng cần biết:

- Hành động nào có thể xảy ra?
- Thứ tự và transaction boundary là gì?
- Có retry không?
- Có idempotency không?
- Có compensation không?
- Dry-run có thực hiện side effect không?

Một ngôn ngữ mô tả nghiệp vụ cần làm rõ tác dụng của biểu thức thay vì khiến người dùng đoán.

## 18. Quy trình quyết định và triển khai DSL

Khi cân nhắc xây DSL, hãy làm theo trình tự:

1. **Xác định miền**: vấn đề nào lặp lại đủ nhiều để cần ngôn ngữ riêng?
2. **Xác định người dùng**: developer, operator, analyst hay người dùng nghiệp vụ?
3. **Xác định ý định**: họ cần mô tả kết quả, quy tắc, truy vấn hay workflow?
4. **Kiểm tra giải pháp hiện có**: configuration schema, fluent API hoặc thư viện có đủ không?
5. **Chọn internal hay external**: dựa trên host language, audience và yêu cầu tooling.
6. **Giới hạn vocabulary**: chỉ expose entity, field, operator và command cần thiết.
7. **Định nghĩa semantics**: kiểu, null, precedence, error, side effect và default.
8. **Xây parser hoặc API**: giữ source location và cấu trúc có thể kiểm tra.
9. **Tạo AST hoặc typed representation**: tách syntax khỏi execution.
10. **Semantic validation**: kiểm tra tên, kiểu, invariant và capability.
11. **Chọn execution model**: interpreter, compiler hoặc translator.
12. **Áp dụng resource/security limits**: timeout, quota, allowlist và sandbox.
13. **Thiết kế diagnostics và tooling**: formatter, linter, preview, editor support.
14. **Version hóa contract**: compatibility, deprecation và migration.
15. **Kiểm thử**: parser, semantics, differential, fuzz và end-to-end.
16. **Đo lợi ích**: readability, defect rate, performance và chi phí bảo trì.

## Kết luận

DSL là ngôn ngữ chuyên biệt giúp diễn đạt khái niệm của một miền bằng từ vựng và cấu trúc phù hợp. DSL nội bộ tận dụng cú pháp, compiler và tooling của ngôn ngữ host; DSL bên ngoài có grammar và parser riêng, cho phép kiểm soát cú pháp và audience tốt hơn nhưng đòi hỏi đầu tư vào AST, semantic analysis, diagnostics, security và versioning.

Cú pháp chỉ là một phần của thiết kế. Semantics phải quy định rõ kiểu, null, precedence, default, quyền và side effect. External DSL cần pipeline parse, validate và execute có giới hạn; internal DSL cần API có type rõ và không để method chaining che giấu hành vi khó hiểu.

Hãy chọn DSL nội bộ khi host language và fluent API đã đủ, chọn DSL bên ngoài khi cần một ngôn ngữ độc lập cho miền và người dùng cụ thể. Nếu configuration hoặc API hiện có giải quyết được vấn đề, không cần tạo parser mới. Một DSL tốt giảm khoảng cách giữa ý định miền và cách thực thi, đồng thời giữ cho hành vi có thể kiểm tra, dự đoán và tiến hóa.
