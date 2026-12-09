# Trình thông dịch duyệt AST và trả về kết quả

Một DSL có thể mô tả điều kiện, phép tính hoặc quy tắc mà không cần người dùng viết từng bước xử lý. Để thực hiện đặc tả đó, hệ thống cần một thành phần hiểu cấu trúc biểu thức và xác định giá trị của nó. Một cách triển khai đơn giản là **trình thông dịch duyệt cây cú pháp trừu tượng (AST interpreter)**.

Trình thông dịch nhận AST đã được phân tích từ source, đi qua từng node, tính giá trị của các node con rồi áp dụng semantics của node hiện tại. Ví dụ, với biểu thức:

~~~text
order.total > 100000 and order.status == "PAID"
~~~

interpreter đánh giá các phép so sánh, kết hợp kết quả bằng AND và trả về một giá trị Boolean. AST giữ cấu trúc của biểu thức nên interpreter biết đâu là phép so sánh, đâu là truy cập trường, literal và toán tử. Nó không cần đoán ý nghĩa từ một chuỗi văn bản đã bị cắt thành nhiều đoạn.

Một interpreter tốt cần xác định rõ:

- Node AST nào được hỗ trợ.
- Biến và trường được tìm trong environment nào.
- Kiểu giá trị và phép toán có semantics gì.
- Thứ tự đánh giá và short-circuit hoạt động ra sao.
- Hàm nào được phép gọi.
- Lỗi được báo ở node nào.
- Giới hạn thời gian, độ sâu và số phép tính.
- Những tác dụng phụ nào được phép xuất hiện.

Bài học này đi từ AST đến evaluator, sau đó xây dựng một interpreter nhỏ cho expression DSL, giải thích cách xử lý lỗi, dữ liệu, function, giới hạn tài nguyên và kiểm thử.

## 1. Interpreter trong kiến trúc DSL

Một interpreter là thành phần thực thi một biểu diễn chương trình hoặc biểu thức trực tiếp theo semantics của ngôn ngữ. Với DSL dựa trên AST, luồng xử lý thường như sau:

~~~text
DSL source
    |
    v
Lexer / Parser
    |
    v
AST
    |
    v
Name resolution / Type checking
    |
    v
Interpreter / Evaluator
    |
    v
Value hoặc Evaluation Error
~~~

Các giai đoạn có trách nhiệm khác nhau:

| Giai đoạn | Trách nhiệm |
|---|---|
| Lexer | Chuyển ký tự thành token |
| Parser | Kiểm tra grammar và tạo AST |
| Resolver | Tìm biến, trường, function và scope |
| Type checker | Kiểm tra tương thích kiểu nếu DSL có hệ kiểu |
| Interpreter | Duyệt AST và tính giá trị |
| Host application | Sử dụng kết quả và thực hiện hành động bên ngoài |

Không phải DSL nào cũng cần resolver hoặc static type checker riêng. Một interpreter động có thể tra cứu tên và kiểm tra kiểu khi chạy. Nhưng nếu có thể kiểm tra trước, việc tách các giai đoạn giúp lỗi được phát hiện sớm và evaluator đơn giản hơn.

### 1.1. Interpreter không nhất thiết thực thi source trực tiếp

Không nên lấy source rồi gọi eval của ngôn ngữ host. Cách đó có thể vô tình cấp cho DSL toàn bộ khả năng của runtime: reflection, file system, network, process hoặc object nội bộ.

Thay vào đó, parser chỉ chấp nhận grammar của DSL và tạo AST riêng. Interpreter chỉ hiểu những node và function đã được định nghĩa. Như vậy, DSL có semantics độc lập với ngôn ngữ triển khai interpreter.

### 1.2. AST là hợp đồng giữa parser và interpreter

Parser chịu trách nhiệm tạo AST hợp lệ về cấu trúc. Interpreter giả định mỗi node thuộc một loại đã biết và thực hiện đúng quy tắc của loại node đó.

Ví dụ, parser không nên tạo một node BinaryExpression với toán tử bất kỳ nếu grammar chỉ cho phép AND, OR, cộng, trừ và so sánh. Nếu AST có thể được tạo từ nhiều nguồn, interpreter vẫn cần kiểm tra node và giới hạn hợp lệ ở ranh giới tin cậy.

## 2. Một expression DSL nhỏ để làm ví dụ

Giả sử DSL hỗ trợ:

- Literal: số, chuỗi, Boolean.
- Truy cập biến và trường.
- Phép toán một ngôi: NOT, dấu âm.
- Phép toán hai ngôi: AND, OR, so sánh và số học.
- Gọi function trong registry đã đăng ký.
- Conditional expression với if/then/else.
- Dấu ngoặc để nhóm biểu thức.

Một grammar rút gọn:

~~~ebnf
expression   = conditionalExpr ;
conditionalExpr = "if", orExpr, "then", expression, "else", expression
               | orExpr ;
orExpr       = andExpr, { "or", andExpr } ;
andExpr      = equalityExpr, { "and", equalityExpr } ;
equalityExpr = compareExpr, { ("==" | "!="), compareExpr } ;
compareExpr  = additiveExpr, [ comparator, additiveExpr ] ;
additiveExpr = multiplyExpr, { ("+" | "-"), multiplyExpr } ;
multiplyExpr = unaryExpr, { ("*" | "/"), unaryExpr } ;
unaryExpr    = ("not" | "-"), unaryExpr | primary ;
primary      = literal
             | identifier, { ".", identifier }
             | identifier, "(", [ arguments ], ")"
             | "(", expression, ")" ;
arguments    = expression, { ",", expression } ;
~~~

Ví dụ source:

~~~text
order.total >= money("100000", "VND")
and order.status == "PAID"
and customer.active == true
~~~

Đây là expression trả về Boolean. Nó không tự lưu đơn hàng, gửi email hoặc thực hiện thanh toán. Application có thể dùng kết quả để quyết định bước tiếp theo.

### 2.1. Precedence phải thống nhất giữa parser và interpreter

Grammar quy định AND có precedence thấp hơn phép so sánh; nhân/chia cao hơn cộng/trừ; unary được áp dụng trước phép nhân. Interpreter nhận AST đã phản ánh precedence đó.

Không nên để evaluator tự phân tích precedence lại. Nếu parser hiểu biểu thức theo một cách còn evaluator diễn giải theo cách khác, cùng source có thể có hai ý nghĩa.

### 2.2. Associativity của toán tử

Grammar cũng cần quy định toán tử kết hợp trái hay phải. Ví dụ phép trừ thường kết hợp trái:

~~~text
10 - 3 - 2
~~~

được hiểu là:

~~~text
(10 - 3) - 2
~~~

chứ không phải:

~~~text
10 - (3 - 2)
~~~

Parser mã hóa cách nhóm này vào AST. Interpreter chỉ thực hiện node theo cấu trúc đã được tạo.

## 3. AST biểu diễn cấu trúc biểu thức

AST là cây node đại diện cho cấu trúc có ý nghĩa của source. Nó thường bỏ qua chi tiết cú pháp không cần thiết cho semantics như dấu cách và dấu ngoặc dư, nhưng giữ lại thông tin vị trí nguồn để báo lỗi.

Với biểu thức:

~~~text
order.total > 0 and order.status == "PAID"
~~~

AST có thể được mô tả:

~~~text
                 AND
                /   \
              GT     EQ
             /  \   /   \
          FIELD  0 FIELD  "PAID"
            |          |
       order.total  order.status
~~~

Các node cơ bản:

| Node | Dữ liệu cần giữ | Kết quả khi evaluate |
|---|---|---|
| Literal | Giá trị literal | Value tương ứng |
| Variable | Tên biến | Value từ environment |
| PropertyAccess | Object expression và tên field | Value của field |
| Unary | Operator và operand | Value sau phép toán |
| Binary | Operator, left, right | Value sau phép toán |
| Call | Tên function và arguments | Value trả về từ function |
| Conditional | Condition, then, else | Value của nhánh được chọn |

### 3.1. Literal node

Literal mang giá trị đã parse:

~~~text
NumberLiteral(125)
StringLiteral("PAID")
BooleanLiteral(true)
NullLiteral
~~~

Interpreter không cần parse lại chuỗi literal. Parser hoặc semantic analyzer đã chuyển nó thành dạng value phù hợp.

### 3.2. Variable node

Variable node chỉ chứa tên hoặc symbol đã được resolver gắn định danh:

~~~text
Variable("order")
~~~

Trong AST sau resolution, có thể thay tên văn bản bằng SymbolId để tránh tra cứu tên lặp lại và tránh nhầm lẫn giữa các scope có biến trùng tên.

### 3.3. Property access node

Truy cập:

~~~text
order.customer.address.city
~~~

có thể là chuỗi PropertyAccess lồng nhau. Một cách khác là lưu một path gồm các segment. Dù biểu diễn kiểu nào, evaluator cần biết schema và quy tắc xử lý missing/null ở mỗi bước.

### 3.4. Binary node

Biểu thức:

~~~text
a + b
~~~

thành BinaryExpression với operator ADD, left là Variable(a), right là Variable(b).

Không nên lưu operator dưới dạng chuỗi tùy ý rồi gọi reflection. Dùng enum hoặc kiểu node đóng giúp compiler và interpreter xử lý exhaustively.

### 3.5. Source span

Mỗi node nên giữ source span: offset bắt đầu/kết thúc, dòng/cột hoặc thông tin tương đương. Khi phép chia cho 0 hoặc truy cập trường không tồn tại, interpreter có thể gắn lỗi với biểu thức cụ thể.

Nếu AST được biến đổi, cần giữ mapping từ node mới về source span gốc.

## 4. Mô hình AST trong Java

Có thể biểu diễn AST bằng sealed interface và record. Ví dụ dưới đây dùng Java hiện đại với sealed types và pattern matching cho instanceof.

~~~java
sealed interface Expr
    permits LiteralExpr, VariableExpr, PropertyExpr,
            UnaryExpr, BinaryExpr, CallExpr, ConditionalExpr {
    SourceSpan span();
    <R> R accept(ExprVisitor<R> visitor);
}

record LiteralExpr(Value value, SourceSpan span) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitLiteral(this);
    }
}

record VariableExpr(String name, SourceSpan span) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitVariable(this);
    }
}

record PropertyExpr(
    Expr target,
    String property,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitProperty(this);
    }
}

record UnaryExpr(
    UnaryOperator operator,
    Expr operand,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitUnary(this);
    }
}

record BinaryExpr(
    BinaryOperator operator,
    Expr left,
    Expr right,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitBinary(this);
    }
}

record CallExpr(
    String functionName,
    List<Expr> arguments,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitCall(this);
    }
}

record ConditionalExpr(
    Expr condition,
    Expr thenBranch,
    Expr elseBranch,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitConditional(this);
    }
}
~~~

Sealed hierarchy giúp tập node được kiểm soát. Khi thêm node mới, compiler có thể giúp tìm các nơi cần cập nhật. Với AST có extension plugin, cần một contract khác để mở rộng có chủ đích.

### 4.1. Value model riêng cho DSL

Không nên dùng trực tiếp mọi object Java làm giá trị DSL. Có thể định nghĩa một tập value:

~~~java
sealed interface Value
    permits NumberValue, StringValue, BooleanValue,
            MoneyValue, ListValue, NullValue, UnknownValue {}

record NumberValue(BigDecimal value) implements Value {}

record StringValue(String value) implements Value {}

record BooleanValue(boolean value) implements Value {}

record MoneyValue(
    BigDecimal amount,
    String currency
) implements Value {}

record ListValue(List<Value> values) implements Value {}

enum NullValue implements Value {
    INSTANCE
}

enum UnknownValue implements Value {
    INSTANCE
}
~~~

Value model riêng giúp xác định phép toán, equality, serialization và giới hạn dữ liệu. Ví dụ Money chỉ cộng được với Money cùng currency; không thể cộng tùy tiện với String hoặc Number.

### 4.2. Không để Value giữ object runtime tùy ý

Nếu Value có một biến raw kiểu Object, người dùng có thể vô tình đưa ApplicationContext, database connection hoặc object nhạy cảm vào DSL. Chỉ nên chuyển những kiểu được cho phép sang Value model.

Đối với object nghiệp vụ phức tạp, cung cấp projection bất biến chỉ chứa field DSL được phép đọc.

## 5. Environment và evaluation context

Interpreter cần biết biến nào đang tồn tại và giá trị của chúng. Nơi lưu các binding đó thường được gọi là environment hoặc evaluation context.

Ví dụ context:

~~~text
order:
  id: "O-104"
  status: "PAID"
  total: Money(125000, "VND")

customer:
  active: true
  tier: "GOLD"
~~~

Biểu thức:

~~~text
order.total >= money("100000", "VND")
~~~

tra cứu biến order, sau đó đọc field total.

### 5.1. Environment là bảng binding

Một environment có thể được mô hình hóa:

~~~java
interface Environment {
    Optional<Value> find(String name);
}
~~~

Helper lookupRequired có thể được xây trên find: nếu không có binding, nó tạo lỗi UNDEFINED_VARIABLE kèm source span. Giá trị NullValue vẫn là một binding tồn tại nhưng mang giá trị null.

Trong thực tế, nên phân biệt:

- Tên không được khai báo.
- Tên được khai báo nhưng giá trị null.
- Tên có giá trị nhưng sai kiểu.
- Tên bị cấm trong scope hiện tại.

Không nên trả về null Java cho mọi trường hợp vì sẽ làm mất thông tin chẩn đoán.

### 5.2. Scope lồng nhau

Một DSL có thể hỗ trợ biến cục bộ trong biểu thức như:

~~~text
let subtotal = order.lines.sum(line.total)
in subtotal > 100000
~~~

Environment có thể là chuỗi scope:

~~~text
Local scope
    |
    v
Parent scope
    |
    v
Global / built-in scope
~~~

Khi tra cứu tên, interpreter tìm ở scope gần nhất trước. Khi tạo binding mới, nó nên tạo environment con thay vì sửa scope cha dùng chung.

### 5.3. Snapshot input để có kết quả ổn định

Nếu context chứa dữ liệu thay đổi trong khi expression đang chạy, cùng một field có thể cho kết quả khác ở hai lần đọc.

Để giữ determinism, host application có thể tạo immutable snapshot trước evaluation. Ví dụ, đọc order và customer từ transaction/snapshot phù hợp rồi truyền vào interpreter.

Snapshot cũng giúp cache kết quả hoặc giải thích quyết định sau này.

### 5.4. Environment không phải service locator

Không nên để variable lookup tự tìm Spring bean, gọi database hoặc đọc environment variable. Context nên chứa dữ liệu đã được host application cấp quyền. Capability bên ngoài cần được expose qua function registry có contract.

## 6. Evaluator duyệt AST theo đệ quy

Tree-walk interpreter thường dùng một hàm evaluate nhận node và environment, sau đó xử lý theo loại node.

Pseudo-code:

~~~text
evaluate(expr, environment):
    if expr is Literal:
        return literal.value

    if expr is Variable:
        return environment.lookup(expr.name)

    if expr is PropertyAccess:
        target = evaluate(expr.target, environment)
        return readProperty(target, expr.property)

    if expr is Unary:
        operand = evaluate(expr.operand, environment)
        return applyUnary(expr.operator, operand)

    if expr is Binary:
        return evaluateBinary(expr, environment)

    if expr is Call:
        return evaluateCall(expr, environment)

    if expr is Conditional:
        condition = evaluate(expr.condition, environment)
        if condition is true:
            return evaluate(expr.thenBranch, environment)
        return evaluate(expr.elseBranch, environment)
~~~

Mỗi node trả về Value hoặc một lỗi đánh giá có cấu trúc.

### 6.1. Đệ quy đi theo cấu trúc cây

Với BinaryExpression, evaluator có thể gọi evaluate cho left và right. Các node con lại gọi evaluate cho node con của chúng.

Độ sâu lời gọi thường tỷ lệ với độ sâu AST. Một expression lồng quá sâu có thể gây stack overflow nếu không có giới hạn hoặc evaluator dùng stack tường minh.

### 6.2. Thứ tự đánh giá là một phần semantics

Đối với phép toán thông thường, DSL cần quy định đánh giá trái trước hay phải trước. Với AND/OR có short-circuit, không phải lúc nào cũng evaluate cả hai operand.

Nếu function có side effect, thứ tự đánh giá còn ảnh hưởng hành vi bên ngoài. Cách đơn giản để giữ semantics dễ hiểu là expression DSL chỉ cho phép function thuần và quy định evaluation order rõ.

### 6.3. Visitor pattern

Một cách triển khai phổ biến là Visitor: mỗi node gọi phương thức tương ứng trên visitor.

~~~java
interface ExprVisitor<R> {
    R visitLiteral(LiteralExpr expr);
    R visitVariable(VariableExpr expr);
    R visitProperty(PropertyExpr expr);
    R visitUnary(UnaryExpr expr);
    R visitBinary(BinaryExpr expr);
    R visitCall(CallExpr expr);
    R visitConditional(ConditionalExpr expr);
}
~~~

Evaluator implements visitor và trả Value. Ưu điểm là node AST không cần biết cách đánh giá; có thể có visitor khác để pretty-print, validate hoặc sinh plan.

Với AST đóng, pattern matching hoặc switch cũng có thể đủ. Chọn cách triển khai sao cho việc thêm node mới làm lộ rõ các visitor cần cập nhật.

## 7. Đánh giá literal, biến và truy cập trường

### 7.1. Literal

Literal trả về value đã được parse:

~~~java
Value visitLiteral(LiteralExpr expr) {
    return expr.value();
}
~~~

Không có phép tính bổ sung. Tuy nhiên, parser vẫn phải giới hạn kích thước chuỗi, số và collection literal nếu DSL cho phép chúng.

### 7.2. Variable lookup

~~~java
Value visitVariable(VariableExpr expr) {
    return environment.lookupRequired(
        expr.name(),
        expr.span()
    );
}
~~~

Nếu tên không tồn tại, trả EvaluationError có code như UNDEFINED_VARIABLE và source span. Không nên âm thầm trả NullValue vì typo có thể bị hiểu thành điều kiện false.

### 7.3. Property access

~~~java
Value visitProperty(PropertyExpr expr) {
    Value target = evaluate(expr.target());

    return propertyReader.read(
        target,
        expr.property(),
        expr.span()
    );
}
~~~

propertyReader nên dựa trên schema hoặc accessor registry. Tránh reflection tự do trên object Java.

Nếu target là NullValue, DSL cần quy định rõ: báo lỗi NULL_DEREFERENCE, trả Unknown hoặc hỗ trợ safe navigation. Cần cùng semantics ở static checker và interpreter.

### 7.4. Field không tồn tại khác field có giá trị null

Hai tình huống:

- Schema không có field status.
- Schema có field optional status nhưng bản ghi hiện tại không có giá trị.

Trường hợp đầu là lỗi tên/schema. Trường hợp sau là missing/null theo semantics của dữ liệu. Phân biệt chúng giúp diagnostic chính xác và tránh che giấu lỗi cấu hình.

## 8. Đánh giá unary và binary operators

### 8.1. Unary operator

Ví dụ NOT:

~~~text
not customer.active
~~~

Evaluator:

1. Evaluate operand.
2. Kiểm tra operand là Boolean hoặc kiểu logic được hỗ trợ.
3. Áp dụng NOT theo semantics.
4. Trả BooleanValue hoặc UnknownValue nếu DSL có logic ba giá trị.

Nếu operand là Money hoặc String, cần báo TYPE_MISMATCH.

### 8.2. Arithmetic operators

Với số Decimal, có thể dùng BigDecimal và MathContext được cấu hình:

- Precision.
- Rounding mode.
- Chia cho 0.
- Scale.
- Giới hạn số chữ số.

Không nên để phép chia tự dùng rounding mặc định không được tài liệu hóa. Với Money, cần thêm currency và rounding policy.

### 8.3. Comparison operators

So sánh cần có quy tắc cho từng kiểu:

- Number với Number.
- String với String, có/không phân biệt hoa thường.
- Date với Date.
- Money cùng currency.
- Enum cùng domain.
- Null hoặc Missing.

Không nên so sánh mọi Value bằng toString. Hai giá trị có biểu diễn chuỗi giống nhau chưa chắc cùng kiểu hoặc cùng ý nghĩa.

### 8.4. Equality

Equality có thể là structural equality, identity hoặc equality theo domain. Với Money, equality thường cần cả amount và currency. Với list, cần quyết định có xét thứ tự và duplicates không.

Interpreter và optimizer phải dùng cùng equality semantics.

## 9. Short-circuit cho AND và OR

AND và OR thường có thể đánh giá kết quả mà không cần tính cả hai operand.

Với Boolean hai giá trị:

- false AND x luôn false.
- true OR x luôn true.

Evaluator có thể bỏ qua operand thứ hai khi kết quả đã xác định.

~~~java
Value evaluateAnd(BinaryExpr expr, EvaluationContext context) {
    Value left = evaluate(expr.left(), context);

    if (!asBoolean(left, expr.left().span())) {
        return new BooleanValue(false);
    }

    Value right = evaluate(expr.right(), context);
    return new BooleanValue(asBoolean(right, expr.right().span()));
}
~~~

Tương tự với OR:

~~~java
Value evaluateOr(BinaryExpr expr, EvaluationContext context) {
    Value left = evaluate(expr.left(), context);

    if (asBoolean(left, expr.left().span())) {
        return new BooleanValue(true);
    }

    Value right = evaluate(expr.right(), context);
    return new BooleanValue(asBoolean(right, expr.right().span()));
}
~~~

### 9.1. Vì sao short-circuit quan trọng?

- Tránh đánh giá expression không cần thiết.
- Hỗ trợ guard condition.
- Giảm chi phí tính toán.
- Giữ được semantics của Boolean operators.
- Tránh một số lỗi ở nhánh không cần dùng.

Ví dụ:

~~~text
customer != null and customer.active
~~~

Nếu customer là null và DSL dùng short-circuit Boolean hai giá trị, vế phải không được đánh giá. Tuy nhiên, nếu DSL dùng Missing/Unknown, semantics phải được định nghĩa riêng.

### 9.2. Logic ba giá trị

Một DSL có thể hỗ trợ TRUE, FALSE và UNKNOWN để biểu diễn dữ liệu thiếu. Khi đó, bảng chân trị cần được định nghĩa rõ.

Ví dụ với semantics kiểu SQL:

| A | B | A AND B |
|---|---|---|
| FALSE | UNKNOWN | FALSE |
| TRUE | UNKNOWN | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN |

Không nên áp dụng code Boolean hai giá trị nếu DSL có UnknownValue.

### 9.3. Short-circuit và tác dụng phụ

Nếu expression thứ hai gửi message hoặc tăng counter, short-circuit có nghĩa tác dụng phụ đó đôi khi không xảy ra. Điều này là một phần semantics, không phải chi tiết tối ưu vô hình.

Tốt nhất không cho phép function có side effect trong Boolean expression của policy DSL.

## 10. Conditional expression và lazy branch evaluation

Một conditional expression có dạng:

~~~text
if customer.active then "ALLOW" else "DENY"
~~~

Interpreter đánh giá condition trước, sau đó chỉ đánh giá nhánh được chọn:

~~~text
condition = evaluate(expr.condition)

if condition is true:
    return evaluate(expr.thenBranch)
else:
    return evaluate(expr.elseBranch)
~~~

Không nên eager-evaluate cả hai nhánh nếu DSL định nghĩa conditional là lazy. Nhánh không được chọn có thể chứa phép chia cho 0 hoặc truy cập field không có trong context.

### 10.1. Static checking có thể kiểm tra cả hai nhánh

Dù runtime chỉ đánh giá một nhánh, static type checker thường kiểm tra cả hai nhánh để bảo đảm source hợp lệ. Ví dụ, cả then và else cần trả kiểu tương thích với kiểu kết quả của conditional.

Điều này cho phép phát hiện lỗi trước khi biết condition sẽ true hay false.

### 10.2. Lazy không đồng nghĩa với trì hoãn vô hạn

Interpreter vẫn cần budget và cancellation. Một nhánh được chọn có thể chạy lâu hoặc gọi function tốn tài nguyên. Lazy evaluation chỉ xác định nhánh nào được đánh giá, không bảo đảm chi phí thấp.

## 11. Gọi function qua registry

CallExpr chứa tên function và danh sách arguments. Interpreter không nên gọi method tùy ý theo tên. Nó tra function trong registry đã được allowlist.

Ví dụ contract:

~~~java
interface DslFunction {
    String name();
    List<DslType> parameterTypes();
    DslType returnType();
    Value invoke(List<Value> arguments, EvaluationContext context);
}
~~~

Registry:

~~~java
interface FunctionRegistry {
    Optional<DslFunction> find(String name);
}
~~~

Evaluator:

1. Tìm function.
2. Kiểm tra function được phép trong context hiện tại.
3. Kiểm tra arity.
4. Evaluate arguments theo thứ tự được quy định.
5. Kiểm tra kiểu tham số.
6. Trừ resource budget.
7. Invoke function.
8. Kiểm tra kiểu kết quả và chuyển lỗi về diagnostic của DSL.

### 11.1. Function phải khai báo semantics

Mỗi function nên có:

- Signature.
- Version.
- Pure/impure.
- Deterministic/non-deterministic.
- Cost hoặc budget policy.
- Exception contract.
- Capability cần có.
- Có được phép dùng trong predicate hay không.

### 11.2. Function thuần và function có side effect

Các function như lower, abs hoặc chuẩn hóa mã có thể thuần nếu không đọc state ẩn.

Các thao tác như sendEmail, chargeCard hoặc deleteResource có side effect. Nên tách chúng thành action trong workflow/application layer. Interpreter biểu thức chỉ quyết định điều kiện hoặc tính tham số.

### 11.3. Function đọc thời gian hoặc dữ liệu ngoài

Nếu cần ngày hiện tại, truyền evaluationDate vào context thay vì để function tự đọc clock. Nếu cần dữ liệu từ dịch vụ ngoài, host application lấy dữ liệu trước và đưa snapshot vào context hoặc expose capability riêng với timeout và quyền rõ ràng.

Cách này giúp kết quả có thể giải thích và kiểm thử.

## 12. Error model của interpreter

Không nên để mọi lỗi trở thành NullPointerException hoặc IllegalArgumentException không có source location. Interpreter nên có error model dành cho DSL.

Một lỗi có thể chứa:

~~~text
EvaluationError
  code: DIVISION_BY_ZERO
  message: Không thể chia cho 0
  span: policy.dsl, line 8, column 14
  expression: order.total / discount.factor
  cause: optional internal cause
~~~

Các nhóm lỗi thường gặp:

| Nhóm | Ví dụ |
|---|---|
| Resolution | Undefined variable, unknown function |
| Type | Expected Boolean, received Money |
| Value | Division by zero, invalid date |
| Data access | Missing field, null dereference |
| Capability | Function not allowed |
| Resource | Step limit, depth limit, timeout |
| Cancellation | Evaluation cancelled |
| Internal | Bug hoặc invariant bị phá trong interpreter |

### 12.1. Phân biệt lỗi người dùng với lỗi nội bộ

Lỗi syntax, type hoặc invalid value thường có thể được quy về source DSL. Lỗi như AssertionError hoặc bug trong evaluator là lỗi nội bộ.

Không nên bắt mọi RuntimeException rồi biến thành INVALID_EXPRESSION vì điều đó che giấu bug. Chỉ chuyển những lỗi đã được xác định trong contract; log lỗi nội bộ với correlation ID và không lộ dữ liệu nhạy cảm.

### 12.2. Lỗi nên mang source span

Mỗi lần evaluate node, truyền span của node đó vào helper. Khi function lỗi, gắn lỗi với CallExpr; khi property không tồn tại, gắn với PropertyExpr; khi type mismatch, gắn với operator node.

### 12.3. Có thể trả nhiều lỗi hay dừng ở lỗi đầu?

Interpreter runtime thường dừng tại lỗi đầu tiên vì không thể tính kết quả đầy đủ. Nhưng static validation có thể thu thập nhiều lỗi độc lập trong một lần phân tích.

Cần phân biệt diagnostics lúc compile/validate với lỗi trong evaluation.

## 13. Resource limits và bảo vệ evaluator

Một AST hữu hạn vẫn có thể rất sâu hoặc gọi function đắt. Interpreter cần kiểm soát tài nguyên.

Các giới hạn thường dùng:

- Maximum AST depth.
- Maximum node count.
- Maximum evaluation steps.
- Maximum function calls.
- Maximum collection size.
- Maximum string length.
- Maximum numeric precision/scale.
- Wall-clock timeout.
- Memory hoặc result-size budget.
- Cancellation token.

### 13.1. Step budget

Mỗi lần evaluate node có thể trừ một đơn vị budget:

~~~text
evaluate(node):
    budget.consume(1)
    evaluate node semantics
~~~

Khi budget hết, trả RESOURCE_LIMIT_EXCEEDED với source span phù hợp.

Budget cần được chia sẻ trong toàn bộ một evaluation để tránh mỗi node tự tạo budget mới và vượt giới hạn tổng.

### 13.2. Depth limit

Đệ quy theo AST có thể gây stack overflow. Có thể:

- Giới hạn nesting depth khi parse.
- Kiểm tra depth trước khi evaluate.
- Dùng explicit stack thay cho recursion.
- Giới hạn độ sâu collection traversal.

### 13.3. Timeout và cancellation

Timeout nên được kiểm tra tại các điểm hợp lý, nhất là trước/sau function có thể tốn thời gian. Function ngoài cần có timeout riêng; một evaluator không thể dừng an toàn một native call bị block nếu API đó không hỗ trợ cancellation.

### 13.4. Không để user tự chọn budget vô hạn

Budget là policy của host application hoặc administrator. DSL source không nên tự tăng giới hạn tài nguyên để vượt qua kiểm soát của runtime.

## 14. Determinism, purity và snapshot semantics

Một interpreter dễ kiểm thử khi cùng AST và cùng context tạo cùng kết quả.

Điều này đòi hỏi:

- Không đọc clock ẩn.
- Không dùng random không seed.
- Không phụ thuộc thứ tự map không được quy định.
- Không gọi service ngoài tùy ý.
- Không đọc mutable state giữa evaluation.
- Không cho function thay đổi context.
- Quy định rõ numeric precision và locale.

### 14.1. Snapshot evaluation

Host application có thể tạo context bất biến:

~~~java
EvaluationContext context = new EvaluationContext(
    Map.of(
        "order", orderSnapshot,
        "customer", customerSnapshot,
        "evaluationDate", new DateValue(today)
    )
);
~~~

Cùng AST và context sẽ cho cùng kết quả nếu function registry cũng deterministic.

### 14.2. Audit và explain

Có thể ghi lại:

- DSL version.
- Policy ID/version.
- Context snapshot ID hoặc các field được phép lưu.
- Kết quả.
- Diagnostics.
- Function registry version.
- Thời điểm evaluation.

Không nhất thiết lưu toàn bộ dữ liệu nhạy cảm. Có thể ghi decision trace đã được redaction.

### 14.3. Cache kết quả cần key đầy đủ

Nếu cache evaluation result, key cần bao gồm mọi yếu tố ảnh hưởng semantics: AST/policy version, schema, function registry version và input snapshot. Không cache nếu function có side effect hoặc phụ thuộc state ngoài không được mô hình hóa.

## 15. Interpreter có thể được tối ưu ra sao?

Tree-walk interpreter đơn giản và dễ xây dựng, nhưng có thể tối ưu khi đã đo được bottleneck.

### 15.1. Resolve tên thành symbol trước

Thay vì tìm biến bằng String ở mọi node, resolver có thể gắn SymbolId hoặc slot index. Runtime lookup trở nên nhanh và giảm lỗi tên.

### 15.2. Precompute literal và metadata

Các literal đã parse sẵn. Type checker có thể gắn kiểu vào node. Function call có thể được resolve thành FunctionId thay vì tìm tên mỗi lần.

### 15.3. Constant folding

Biểu thức thuần:

~~~text
2 * 60 + 5
~~~

có thể được tính trước thành literal 125 nếu semantics số không phụ thuộc runtime và phép tính không gây overflow/rounding khác biệt.

### 15.4. Compile AST thành bytecode

Thay vì recursive tree walk, compiler có thể chuyển AST thành bytecode cho stack machine:

~~~text
LOAD_FIELD order.total
PUSH_DECIMAL 100000
COMPARE_GE
LOAD_FIELD order.status
PUSH_STRING "PAID"
COMPARE_EQ
AND
RETURN
~~~

Virtual machine đọc instruction tuần tự. Cách này có thể giảm chi phí dispatch node, nhưng thêm một tầng compiler/VM cần kiểm thử.

### 15.5. Cache compiled AST

Nếu cùng policy được đánh giá nhiều lần, có thể cache AST đã parse, resolve và type-check theo version. Không nên cache AST nếu bỏ qua schema/function version trong key.

### 15.6. Giữ semantics không đổi khi tối ưu

Mọi tối ưu phải giữ:

- Giá trị kết quả.
- Lỗi có ý nghĩa theo contract.
- Thứ tự observable nếu được bảo đảm.
- Side effects nếu DSL cho phép.
- Giới hạn tài nguyên và cancellation.

Đối với expression DSL thuần, việc chứng minh tương đương đơn giản hơn.

## 16. So sánh tree-walk interpreter và các cách thực thi khác

| Cách thực thi | Cơ chế | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Tree-walk interpreter | Duyệt trực tiếp AST | Dễ triển khai, dễ debug | Dispatch đệ quy có overhead |
| Bytecode VM | AST chuyển thành instruction | Thực thi lặp lại hiệu quả hơn | Cần bytecode format và VM |
| JIT/compiler | Sinh mã thực thi | Có thể đạt hiệu năng cao | Phức tạp, khó sandbox hơn |
| SQL translator | Dịch AST sang SQL | Tận dụng database optimizer | Chỉ hỗ trợ phần semantics ánh xạ được |
| Remote evaluator | Gửi AST/plan tới service | Tách runtime và scale | Network, version và trust boundary |

Tree-walk interpreter phù hợp khi DSL nhỏ, dễ thay đổi và ưu tiên tính rõ ràng. Chỉ chuyển sang bytecode hoặc JIT khi profiling cho thấy cần thiết.

## 17. Ví dụ end-to-end: đánh giá chính sách đơn hàng

Giả sử source:

~~~text
order.total >= money("100000", "VND")
and order.status == "PAID"
and customer.active == true
~~~

### 17.1. Parse

Parser tạo AST gồm AND lồng nhau, các node so sánh, PropertyAccess, Literal và Call.

### 17.2. Resolve và type check

Schema:

~~~text
order.total: Money
order.status: OrderStatus
customer.active: Boolean
~~~

Function registry:

~~~text
money(string, string) -> Money
~~~

Type checker xác nhận:

- total có thể so sánh với Money.
- status có thể so sánh với OrderStatus.
- active là Boolean.
- Toàn biểu thức trả Boolean.

### 17.3. Tạo context

Application tải snapshot:

~~~text
order.total = Money(125000, "VND")
order.status = PAID
customer.active = true
~~~

### 17.4. Evaluate

Interpreter:

1. Đánh giá order.total.
2. Gọi money với literal arguments.
3. So sánh hai Money.
4. Nếu kết quả false, AND có thể short-circuit.
5. Nếu true, đánh giá order.status == PAID.
6. Nếu tiếp tục true, đánh giá customer.active.
7. Trả BooleanValue(true) nếu tất cả điều kiện đúng.

### 17.5. Host application sử dụng kết quả

Application có thể:

- Chấp nhận đơn hàng.
- Từ chối và trả business reason.
- Ghi decision audit.
- Chuyển sang workflow khác.

Interpreter chỉ đánh giá đặc tả và trả kết quả. Quyền lưu database, gửi message hoặc thực hiện thanh toán thuộc host application.

## 18. Kiểm thử interpreter

Một interpreter cần test ở cấp node, semantics, toàn biểu thức và giới hạn vận hành.

### 18.1. Unit test cho từng node

- Literal trả đúng value.
- Variable tìm đúng binding.
- Property access đọc đúng field.
- Unary áp dụng đúng operator.
- Binary kiểm tra kiểu và kết quả.
- Call tra đúng registry và signature.

### 18.2. Test precedence và associativity

Dùng source có nhiều toán tử và xác nhận AST được nhóm đúng. Ví dụ:

~~~text
2 + 3 * 4
~~~

phải được hiểu là 2 + (3 * 4), không phải (2 + 3) * 4.

### 18.3. Test short-circuit

Xác nhận:

- false AND rhs không evaluate rhs.
- true OR rhs không evaluate rhs.
- Conditional chỉ evaluate nhánh được chọn.
- Lỗi trong nhánh không được chọn không xuất hiện lúc runtime.
- Nếu DSL có Unknown, bảng chân trị đúng.

### 18.4. Test type và error

Kiểm tra:

- Unknown variable.
- Unknown property.
- Null dereference.
- Type mismatch.
- Division by zero.
- Unknown function.
- Wrong argument count.
- Function trả sai kiểu.
- Resource budget exceeded.

Xác nhận error code và source span, không chỉ kiểm tra có exception.

### 18.5. Golden tests

Giữ một corpus source DSL cùng AST hoặc expected result. Khi sửa parser/interpreter, chạy lại để phát hiện thay đổi semantics ngoài ý muốn.

### 18.6. Differential tests

Nếu có cả tree-walk evaluator và bytecode VM, chạy cùng AST/context qua hai engine và so sánh kết quả, lỗi và effect trace theo contract.

### 18.7. Property-based tests

Kiểm tra các luật được DSL hỗ trợ:

- Literal round-trip.
- Constant folding tương đương evaluation.
- Associativity hoặc commutativity chỉ trên operator đã được chứng minh.
- Serialize/deserialize AST giữ semantics.
- Cùng AST/context cho cùng kết quả khi function registry thuần.

### 18.8. Fuzzing

Fuzz parser và evaluator bằng source malformed, AST sâu, collection lớn, literal dài và function input bất thường. Mục tiêu là không crash, không treo và không vượt budget.

## 19. Các lỗi triển khai thường gặp

### 19.1. Dùng eval của host language

Cách này làm DSL có quyền rộng hơn dự kiến, semantics phụ thuộc ngôn ngữ host và khó kiểm soát bảo mật.

### 19.2. Dùng null cho mọi loại lỗi

Không phân biệt undefined variable, missing field, explicit null và evaluation error làm diagnostic kém và có thể biến typo thành kết quả hợp lệ.

### 19.3. Không định nghĩa evaluation order

Short-circuit, function arguments và property access có thể được đánh giá khác nhau giữa các implementation.

### 19.4. Gọi reflection tùy ý

Cho phép truy cập method trên mọi object có thể lộ API nội bộ hoặc tạo đường gọi tới file/network/process.

### 19.5. Bỏ qua resource limits

AST đệ quy sâu, regex đắt hoặc function chậm có thể làm cạn stack, CPU hoặc memory.

### 19.6. Trộn evaluation với side effects

Nếu interpreter vừa quyết định policy vừa cập nhật database, retry hoặc evaluate nhiều lần có thể tạo hành động trùng.

### 19.7. Cache không gắn version

AST hoặc result cache có thể dùng schema hay function implementation cũ và tạo quyết định sai.

### 19.8. Không giữ source span

Khi lỗi chỉ báo node nội bộ, người dùng khó xác định source DSL cần sửa.

## 20. Quy trình triển khai một AST interpreter

1. **Chốt semantics.** Xác định kiểu, null/missing, evaluation order, error và side effect.
2. **Thiết kế grammar.** Chỉ hỗ trợ các expression cần thiết.
3. **Định nghĩa AST.** Mỗi node giữ dữ liệu và source span.
4. **Định nghĩa Value model.** Không để object runtime tùy ý đi vào DSL.
5. **Tạo resolver/environment.** Xác định scope, variable và field access.
6. **Tạo type checker nếu phù hợp.** Phát hiện lỗi trước evaluation.
7. **Triển khai evaluator theo node.** Giữ semantics thống nhất và dễ kiểm tra.
8. **Thêm function registry.** Allowlist function có signature và contract.
9. **Thêm error model.** Gắn code, message và source span.
10. **Thêm resource budget.** Giới hạn depth, steps, collection, time và cancellation.
11. **Kiểm thử semantics.** Unit, golden, property, differential và fuzz tests.
12. **Đo hiệu năng.** Chỉ tối ưu hoặc chuyển bytecode khi có dữ liệu profiling.
13. **Quản lý version.** Gắn cache với DSL, schema và function registry version.
14. **Tích hợp host application.** Chỉ nhận kết quả; hành động bên ngoài do application có thẩm quyền thực hiện.

## 21. Checklist review interpreter

- [ ] Parser tạo AST theo đúng grammar và precedence.
- [ ] AST node giữ source span.
- [ ] Interpreter chỉ chấp nhận node được hỗ trợ.
- [ ] Environment phân biệt tên không tồn tại, missing và null.
- [ ] Property access dựa trên schema/accessor allowlist.
- [ ] Value model giới hạn kiểu dữ liệu DSL.
- [ ] Arithmetic, comparison và equality có semantics rõ.
- [ ] AND/OR và conditional có evaluation order xác định.
- [ ] Function call dùng registry, không gọi reflection tùy ý.
- [ ] Function khai báo type, effect, determinism và cost.
- [ ] Lỗi có code và source span.
- [ ] Resource budget được enforce.
- [ ] Cancellation và timeout có contract.
- [ ] Context bất biến hoặc snapshot semantics được quy định.
- [ ] Cache key chứa version cần thiết.
- [ ] Optimizer giữ value/error/effect semantics.
- [ ] Unit, golden, property, differential và fuzz tests được dùng phù hợp.

## 22. Nguyên tắc ghi nhớ

AST interpreter thực thi DSL bằng cách duyệt cấu trúc biểu thức và tính giá trị theo semantics đã định nghĩa. Parser tạo cây; resolver xác định tên; type checker có thể kiểm tra hợp đồng; environment cung cấp dữ liệu; evaluator xử lý từng node và trả Value hoặc EvaluationError.

Độ tin cậy phụ thuộc vào việc giữ ranh giới rõ: value model thay cho object tùy ý, function registry thay cho reflection, immutable context thay cho state ẩn, error model thay cho exception chung và resource budget thay cho giả định expression luôn nhỏ.

**Interpreter không chỉ là một hàm đệ quy đi qua AST. Nó là nơi semantics của DSL được thực thi một cách nhất quán.** Khi semantics, evaluation order, lỗi, capability và giới hạn tài nguyên được định nghĩa rõ, engine có thể trả kết quả dễ kiểm thử, giải thích và tối ưu.
