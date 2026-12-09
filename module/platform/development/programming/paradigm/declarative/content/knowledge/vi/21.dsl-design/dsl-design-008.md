# Khả năng mở rộng với toán tử hoặc cấu trúc mới

Một DSL thường bắt đầu với một tập biểu thức nhỏ: literal, tên field, phép so sánh, AND/OR và một vài hàm dựng sẵn. Khi nhu cầu tăng lên, ngôn ngữ có thể cần toán tử mới như overlaps, contains hoặc matches; hoặc cấu trúc mới như exists, let, group, pipeline stage hay một khối điều kiện có phạm vi riêng.

Thêm một ký hiệu vào grammar chưa đủ để mở rộng DSL. Một thành phần mới phải có cú pháp được lexer/parser nhận diện, node biểu diễn trong AST, quy tắc kiểu, semantics khi đánh giá, cách biên dịch sang backend, thông báo lỗi, giới hạn tài nguyên và chiến lược tương thích phiên bản. Nếu chỉ parser hiểu cú pháp mà evaluator hoặc SQL renderer không hiểu, DSL có thể parse thành công nhưng không thực thi được hoặc tạo kết quả sai.

Thiết kế mở rộng tốt cần giữ một hợp đồng xuyên suốt từ văn bản đến thực thi. Người dùng DSL cần biết toán tử mới nhận kiểu nào, ưu tiên ra sao, xử lý null thế nào và có được hỗ trợ trên backend hiện tại hay không. Engine cần đủ metadata để kiểm tra, tối ưu và diễn giải biểu thức một cách nhất quán.

## 1. Mở rộng DSL có nghĩa là mở rộng hợp đồng ngôn ngữ

Giả sử DSL tìm lịch đặt phòng hiện hỗ trợ:

~~~text
bookings where status = CONFIRMED
  and customerId = "C-100"
~~~

Người dùng muốn tìm các lịch đặt có khoảng thời gian giao nhau với một khoảng yêu cầu. Ta có thể thêm toán tử infix overlaps:

~~~text
bookings where slot overlaps [2026-12-10T09:00:00Z, 2026-12-10T10:00:00Z)
~~~

Toán tử này không chỉ là một từ mới. Hợp đồng cần trả lời:

- slot có kiểu gì? Có phải Interval hay không?
- vế phải là một interval literal hay một expression trả về Interval?
- hai khoảng có được phép rỗng hoặc đảo đầu-cuối không?
- hai khoảng chỉ chạm biên có được xem là giao nhau không?
- nếu một đầu mút là null thì kết quả là false, unknown hay lỗi?
- evaluator trong bộ nhớ tính toán bằng quy tắc nào?
- SQL renderer có thể chuyển thành điều kiện database nào?
- backend khác có hỗ trợ toán tử này không?
- lỗi kiểu hoặc khoảng không hợp lệ được báo ở vị trí nào?

Nếu các câu hỏi này không có câu trả lời thống nhất, cùng một DSL có thể cho kết quả khác nhau giữa chạy trên Java collection, SQL database hoặc một backend tìm kiếm khác.

## 2. Phân biệt toán tử mới với cấu trúc mới

**Toán tử** thường kết hợp một hoặc nhiều operand thành một biểu thức. Nó có thể là:

- Infix: đặt giữa hai operand, ví dụ A overlaps B.
- Prefix: đặt trước operand, ví dụ NOT A hoặc -x.
- Postfix: đặt sau operand, ví dụ value IS NULL.
- Function-like: gọi theo dạng hàm, ví dụ overlaps(A, B).

Toán tử thường cần quy tắc arity, kiểu operand, kiểu kết quả, precedence và associativity.

**Cấu trúc mới** thay đổi cách tổ chức biểu thức hoặc phạm vi đánh giá. Ví dụ:

- exists line in order.lines where line.quantity > 0
- let total = price * quantity in total > limit
- group orders by customerId
- pipeline stage như select, expand hoặc aggregate
- khối match/case với nhiều nhánh

Cấu trúc mới thường cần grammar production, AST node, scope hoặc binding rules, visitor/evaluator mới và cách xử lý trong từng backend.

Không phải mọi thao tác mới đều cần cú pháp mới. Nếu một phép tính có thể diễn đạt bằng function call với grammar hiện có, đăng ký hàm mới thường đơn giản và ít rủi ro tương thích hơn việc thêm một keyword hoặc toán tử infix.

## 3. Pipeline mở rộng từ văn bản đến kết quả

Một DSL có parser riêng thường đi qua các giai đoạn:

~~~text
DSL source
    |
    v
Lexer / tokenizer
    |
    v
Parser
    |
    v
AST
    |
    v
Name resolution and type checking
    |
    v
Semantic validation
    |
    v
Planner / optimizer
    |
    +------> In-memory evaluator
    |
    +------> SQL renderer
    |
    +------> Other backend
~~~

Khi thêm toán tử hoặc cấu trúc, cần xác định chính xác giai đoạn nào thay đổi:

| Giai đoạn | Câu hỏi khi mở rộng |
|---|---|
| Lexer | Token mới có xung đột với identifier hoặc token hiện có không? |
| Parser | Grammar mới có gây ambiguity hoặc thay đổi precedence không? |
| AST | Có node phù hợp để giữ cấu trúc và source location không? |
| Type checker | Operand có đúng kiểu và đúng arity không? |
| Semantic validation | Có điều kiện miền giá trị hoặc scope cần kiểm tra không? |
| Optimizer | Có phép biến đổi nào giữ nguyên semantics của node mới không? |
| Evaluator | Cách tính trong bộ nhớ được định nghĩa ra sao? |
| Renderer | Backend có thể dịch node này chính xác không? |
| Diagnostics | Lỗi có chỉ đúng token, operand hoặc source span không? |
| Tooling | Formatter, editor completion, syntax highlighting và tài liệu có nhận biết extension không? |

Một extension chỉ được coi là hoàn chỉnh khi các backend và công cụ được hỗ trợ có thể xử lý nó theo cùng một hợp đồng.

## 4. Trước tiên hãy kiểm tra xem có thật sự cần cú pháp mới không

Có ba cách mở rộng thường gặp:

1. **Thêm function:** dùng grammar call hiện có, ví dụ overlaps(slot, requestedRange).
2. **Thêm operator:** thêm token và quy tắc infix/prefix/postfix, ví dụ slot overlaps requestedRange.
3. **Thêm cấu trúc:** thêm grammar và node mới, ví dụ exists line in lines where predicate.

Function thường dễ mở rộng nhất vì parser chỉ cần nhận diện tên hàm và danh sách argument. Operator giúp DSL ngắn gọn, gần ngôn ngữ miền hơn nhưng phải xử lý precedence và associativity. Cấu trúc mới mạnh nhất nhưng ảnh hưởng nhiều giai đoạn nhất vì có thể thay đổi scope, binding và cách đánh giá.

Một quy tắc thực tế: chỉ thêm cú pháp riêng khi nó làm ý định miền rõ hơn đáng kể hoặc mở ra khả năng mà function thông thường khó biểu đạt. Không nên thêm keyword chỉ để tiết kiệm vài ký tự.

## 5. Xác định hợp đồng của toán tử trước khi sửa parser

Trước khi viết code, mô tả toán tử bằng một bảng:

| Thuộc tính | Ví dụ với overlaps |
|---|---|
| ID ổn định | core.interval.overlaps |
| Token | overlaps |
| Hình thức | Infix, hai operand |
| Kiểu trái | Interval |
| Kiểu phải | Interval |
| Kiểu kết quả | Boolean |
| Precedence | Cùng nhóm với các phép so sánh |
| Associativity | Non-associative |
| Null policy | UNKNOWN hoặc lỗi theo schema |
| Purity | Pure |
| Determinism | Deterministic |
| Backend | In-memory và SQL dialect đã hỗ trợ |
| Version | 1 |

Định nghĩa này là hợp đồng ngôn ngữ. Parser, type checker, evaluator, renderer, formatter và tài liệu đều cần dùng cùng một metadata hoặc một nguồn định nghĩa thống nhất.

Không nên để precedence ở parser là 40 nhưng formatter lại giả định là 30, hoặc evaluator hiểu null là false trong khi SQL renderer trả UNKNOWN. Sai lệch giữa các thành phần thường khó phát hiện hơn lỗi cú pháp đơn lẻ.

## 6. Ví dụ toán tử overlaps cho khoảng thời gian

Ta định nghĩa Interval là khoảng thời gian hữu hạn dạng nửa mở:

~~~text
[start, end)
~~~

Đầu start được tính vào khoảng; đầu end không được tính. Một Interval hợp lệ phải có start nhỏ hơn end. Quy tắc này giúp hai khoảng liền kề không giao nhau:

~~~text
[09:00, 10:00) và [10:00, 11:00)
~~~

Hai khoảng trên chỉ chạm biên 10:00, không có thời điểm chung.

Với hai khoảng hợp lệ A và B, chúng giao nhau khi:

~~~text
A.start < B.end AND B.start < A.end
~~~

Ví dụ:

~~~text
A = [09:00, 10:00)
B = [09:30, 10:30)
overlaps(A, B) = true
~~~

~~~text
A = [09:00, 10:00)
B = [10:00, 11:00)
overlaps(A, B) = false
~~~

Quy tắc đầu mút phải được ghi trong đặc tả. Nếu DSL chỉ nói hai khoảng “giao nhau” mà không định nghĩa biên đóng/mở, các backend có thể chọn semantics khác nhau.

## 7. Grammar cần mở rộng có kiểm soát

Một grammar đơn giản có thể viết theo EBNF:

~~~text
expression   ::= orExpr
orExpr       ::= andExpr ("OR" andExpr)*
andExpr      ::= comparison ("AND" comparison)*
comparison   ::= additive (comparisonOp additive)?
comparisonOp ::= "=" | "!=" | ">" | ">=" | "<" | "<=" | "OVERLAPS"
additive     ::= multiplicative (("+" | "-") multiplicative)*
multiplicative ::= primary (("*" | "/") primary)*
primary      ::= literal
               | identifier
               | functionCall
               | "(" expression ")"
               | intervalLiteral

functionCall ::= identifier "(" argumentList? ")"
argumentList ::= expression ("," expression)*
~~~

Ở đây OVERLAPS được thêm vào nhóm comparison. Grammar thực tế có thể phức tạp hơn, nhưng việc phân tầng expression giúp precedence dễ hiểu và parser dễ mở rộng.

Nếu thêm cấu trúc exists, grammar có thể cần:

~~~text
primary ::= ... | existsExpr
existsExpr ::= "EXISTS" identifier "IN" expression "WHERE" expression
~~~

Cấu trúc này cần định nghĩa thêm biến identifier được bind vào phần tử của collection và chỉ có hiệu lực trong biểu thức WHERE của nó.

## 8. Lexer: token mới có thể xung đột với tên hiện có

Giả sử DSL cho phép field tên overlap. Nếu lexer biến mọi chuỗi bắt đầu bằng overlap thành keyword, một identifier như overlapCount có thể bị tách sai.

Các chiến lược:

- Dùng keyword có ranh giới token rõ, chỉ nhận diện khi toàn bộ identifier bằng overlaps.
- Dùng contextual keyword: chỉ xem token là keyword trong một ngữ cảnh grammar nhất định.
- Dùng ký hiệu toán tử riêng nếu không gây xung đột, nhưng phải cân nhắc khả năng đọc.
- Dùng function call để tránh mở rộng tập keyword.

Lexer cũng phải xác định longest-match cho token nhiều ký tự. Nếu DSL có > và >=, lexer cần nhận >= như một token trước khi nhận >. Với toán tử dạng từ, cần phân biệt chữ hoa/chữ thường và quy tắc Unicode identifier.

Khi thêm token mới, hãy kiểm tra các chương trình cũ có identifier trùng tên hay không. Một từ trước đây hợp lệ làm tên field có thể trở thành keyword và khiến source cũ không parse được.

## 9. Precedence và associativity phải ổn định

Precedence quyết định toán tử nào được nhóm trước; associativity quyết định cách nhóm các toán tử cùng mức.

Ví dụ:

~~~text
a + b * c
~~~

Nếu * có precedence cao hơn +, AST tương ứng là:

~~~text
Add
├── a
└── Multiply
    ├── b
    └── c
~~~

Với toán tử mới, phải chọn rõ nó nằm ở mức nào. Nếu overlaps là phép so sánh, thường đặt cùng nhóm với =, <, >. Không nên để một toán tử so sánh tự nhiên có precedence cao hơn AND hoặc OR.

Associativity cũng cần rõ:

- Left-associative: a - b - c được nhóm thành (a - b) - c.
- Right-associative: a ^ b ^ c có thể được nhóm thành a ^ (b ^ c).
- Non-associative: a < b < c bị từ chối hoặc yêu cầu viết rõ hai phép so sánh và AND.

Đối với overlaps, thường chọn non-associative. Biểu thức A overlaps B overlaps C không có ý nghĩa rõ nếu không định nghĩa kết quả Boolean có được dùng như operand của phép overlaps tiếp theo hay không.

Thay đổi precedence của toán tử đã tồn tại có thể đổi AST của chương trình cũ mà không tạo lỗi parse. Vì vậy, đây là thay đổi tương thích nghiêm trọng, không nên thực hiện như một chỉnh sửa nội bộ nhỏ.

## 10. Parser nên tạo AST, không thực thi ngay khi đọc token

Parser nên biến văn bản thành cấu trúc biểu diễn ý nghĩa:

~~~text
BinaryExpression
  operator: OVERLAPS
  left:
    PropertyReference("slot")
  right:
    IntervalLiteral
      start: InstantLiteral(...)
      end: InstantLiteral(...)
~~~

AST giữ được:

- Loại node và operator ID.
- Các operand theo đúng vị trí.
- Kiểu literal hoặc reference.
- Source span để báo lỗi.
- Phiên bản hoặc namespace extension khi cần.

Không nên để parser vừa đọc token vừa gọi database hoặc thực thi callback. Parse nên là bước xác định cấu trúc; name resolution, type checking, planning và evaluation diễn ra sau. Tách các bước giúp lỗi dễ định vị và cho phép cùng AST được chạy trên nhiều backend.

## 11. Mở rộng AST: closed hierarchy hay extension node?

Một AST Java có thể dùng sealed interface:

~~~java
sealed interface Expr
    permits LiteralExpr, PropertyExpr, BinaryExpr, FunctionCallExpr {}
~~~

Ưu điểm của hierarchy đóng là compiler có thể hỗ trợ exhaustive switch khi xử lý mọi loại node. Nhưng khi thêm node mới, phải cập nhật danh sách permits và các visitor/renderer liên quan. Đây là lựa chọn tốt khi DSL có tập node do nhóm lõi quản lý.

Nếu cần plugin bên ngoài cung cấp node, có thể dùng interface mở hoặc một extension node tổng quát:

~~~java
interface Expr {
    SourceSpan sourceSpan();
}

record ExtensionExpr(
    String extensionId,
    List<Expr> operands,
    SourceSpan sourceSpan
) implements Expr {}
~~~

Engine tra extensionId trong registry để tìm handler tương ứng. Cách này mở rộng được mà không phải thay sealed hierarchy cho từng plugin, nhưng mất một phần exhaustive checking ở compile time. Runtime phải xác minh extension tồn tại, arity đúng và node được backend hỗ trợ.

Không có mô hình nào tốt cho mọi DSL. AST đóng ưu tiên kiểm soát và exhaustiveness; AST mở ưu tiên khả năng plugin. Có thể dùng AST lõi đóng kết hợp một node extension được kiểm soát để cân bằng hai nhu cầu.

## 12. Type checking cần kiểm tra cả operand lẫn kết quả

Toán tử overlaps chỉ hợp lệ nếu cả hai operand là Interval và kết quả là Boolean. Không thể cho phép:

~~~text
customerName overlaps 10
~~~

Type checker cần biết kiểu của từng expression và chữ ký toán tử:

~~~text
overlaps : Interval × Interval -> Boolean
~~~

Một toán tử khác có thể có overload:

~~~text
contains : String × String -> Boolean
contains : Collection<T> × T -> Boolean
~~~

Nếu cho phép overload, resolver cần chọn implementation duy nhất dựa trên kiểu operand, conversion và độ ưu tiên. Nếu có nhiều overload cùng phù hợp, cần báo ambiguity thay vì chọn tùy ý.

Type checker cũng cần xử lý generic, nullable type, numeric widening, unit conversion và kiểu thời gian nếu DSL hỗ trợ. Không nên tự động ép kiểu rộng đến mức biểu thức sai vẫn được chấp nhận.

## 13. Hợp đồng implementation cho toán tử

Một extension có thể triển khai một interface tương tự:

~~~java
import java.util.List;

interface OperatorExtension {
    OperatorDescriptor descriptor();

    TypeCheckResult check(
        List<ExpressionType> operandTypes,
        TypeEnvironment environment);

    Value evaluate(
        List<Value> operands,
        EvaluationContext context);

    SqlFragment render(
        List<SqlExpression> operands,
        SqlRenderContext context);
}
~~~

Đây là API minh họa. Một implementation production cần quy định thêm:

- Arity và kiểu operand.
- Kiểu kết quả.
- Precedence và associativity nếu parser dùng metadata động.
- Null/missing semantics.
- Tính thuần, deterministic và khả năng cache.
- Backend/capability được hỗ trợ.
- Giới hạn chi phí hoặc kích thước đầu vào.
- Error code và source span.
- Version của extension contract.

Không phải extension nào cũng cần evaluator và renderer cho mọi backend. Nhưng engine phải biết backend nào hỗ trợ. Nếu SQL renderer không hỗ trợ overlaps, cần trả lỗi compile/planning rõ ràng hoặc dùng fallback đã được cho phép, không âm thầm tạo SQL sai.

## 14. Semantics phải thống nhất giữa các backend

Với khoảng thời gian nửa mở, evaluator trong bộ nhớ có thể tính:

~~~java
boolean overlaps(Interval a, Interval b) {
    return a.start().isBefore(b.end())
        && b.start().isBefore(a.end());
}
~~~

SQL renderer có thể tạo:

~~~sql
booking_start < ?
AND ? < booking_end
~~~

Với requested interval [requestStart, requestEnd), parameters lần lượt là requestEnd và requestStart. Hai backend phải cùng xử lý biên đầu/cuối và khoảng rỗng.

Nếu một khoảng có đầu mút null, phải chọn policy:

- Từ chối ở validation vì Interval yêu cầu hai đầu mút.
- Xem null là vô hạn ở một đầu và định nghĩa công thức tương ứng.
- Dùng logic UNKNOWN và giữ semantics ba giá trị như SQL.

Không được để Java evaluator coi null là false trong khi SQL renderer tạo UNKNOWN mà không có tài liệu hoặc test xác nhận. Khi DSL cần portability, hãy chọn semantics chung và chỉ dùng backend có thể thực hiện chính xác semantics đó.

## 15. SQL renderer phải giữ parameter và kiểu dữ liệu

Renderer không nên trả về một chuỗi SQL độc lập với giá trị. Một kết quả render tốt thường chứa:

~~~text
SQL fragment:
  booking_start < ?
  AND ? < booking_end

Parameters:
  1. requestEnd   : TIMESTAMP
  2. requestStart : TIMESTAMP
~~~

Parameter value và type được giữ cùng fragment để engine ghép an toàn. Identifier như table/column phải đến từ metamodel hoặc allowlist, không lấy trực tiếp từ DSL input.

Một số database có native range type và toán tử overlap riêng; database khác cần biểu diễn bằng hai phép so sánh. Renderer theo dialect có thể chọn cách tối ưu, nhưng phải bảo toàn semantics đã công bố.

Nếu backend không hỗ trợ chính xác một operator, engine có thể:

1. Từ chối compile với lỗi UnsupportedFeature.
2. Dùng một rewrite tương đương đã được kiểm chứng.
3. Chuyển một phần xử lý về in-memory nếu giới hạn dữ liệu và hiệu năng cho phép.

Không nên âm thầm bỏ điều kiện hoặc thay bằng một phép gần giống.

## 16. Thêm function thường dễ hơn thêm infix operator

Nếu chỉ cần mở rộng phép toán, có thể đăng ký function:

~~~text
overlaps(slot, requestedRange)
~~~

Parser đã hỗ trợ function call nên không cần sửa precedence hoặc tokenizer. Function registry lưu:

- Tên và namespace.
- Arity.
- Kiểu tham số và kiểu trả về.
- Null policy.
- Evaluator.
- Renderer hoặc backend capability.
- Version và quyền sử dụng.

Function call đặc biệt hữu ích cho plugin. Tuy nhiên, tên hàm cũng cần namespace để tránh collision, ví dụ core.overlaps hoặc booking.overlaps. Không nên cho plugin tùy ý ghi đè function lõi.

Nếu DSL dùng infix syntax cho khả năng đọc, có thể xem operator là sugar được chuyển về cùng node/function semantics trong AST. Ví dụ slot overlaps range có thể tạo cùng một CallExpr hoặc OperatorExpr với ID core.interval.overlaps.

## 17. Mở rộng cấu trúc exists cần xử lý scope

Một cấu trúc exists có thể viết:

~~~text
orders where exists line in lines
    where line.quantity > 0
~~~

Biến line chỉ có nghĩa trong biểu thức con sau where. Parser cần tạo node có collection expression và predicate expression; type checker cần thêm line vào scope cục bộ với kiểu phần tử của collection.

AST khái niệm:

~~~text
ExistsExpression
  variable: line
  source:
    PropertyReference("lines")
  predicate:
    GreaterThan
      PropertyReference("line.quantity")
      NumberLiteral(0)
~~~

Sau khi rời khỏi biểu thức exists, line không còn nằm trong scope. Một reference tới line ở ngoài khối phải bị từ chối.

Đây là điểm khác với toán tử hai operand đơn giản. Cấu trúc exists cần lexical scope, name resolution, variable binding và semantics lượng từ. Khi render SQL, nó thường thành EXISTS subquery; khi evaluate in-memory, nó duyệt collection và dừng khi tìm được phần tử phù hợp.

## 18. Thêm cấu trúc mới đòi hỏi cập nhật visitor và mọi backend

Nếu thêm ExistsExpression, cần rà soát:

- Parser tạo node và giữ source span.
- Type checker xác định kiểu source là collection và predicate là Boolean.
- Scope resolver bind biến cục bộ.
- In-memory evaluator thực hiện existential quantification.
- SQL renderer tạo correlated EXISTS subquery.
- Optimizer chỉ biến đổi khi giữ đúng scope và semantics.
- Formatter in lại cú pháp hợp lệ.
- Debugger/AST inspector hiển thị biến và source.
- Serializer/deserializer AST hỗ trợ version nếu AST được lưu hoặc truyền đi.

Một visitor không có nhánh xử lý node mới có thể ném lỗi runtime hoặc bỏ qua node. Với AST đóng, compiler có thể giúp phát hiện các switch chưa exhaustive. Với AST mở, registry phải kiểm tra handler ở thời điểm load hoặc compile.

Không nên thêm node chỉ ở parser rồi để các thành phần khác xử lý theo default. Default “không làm gì” có thể nguy hiểm nếu khiến một điều kiện bị bỏ qua mà không báo lỗi.

## 19. Hợp đồng cho cấu trúc mới cần định nghĩa scope và evaluation strategy

Với cấu trúc như let:

~~~text
let total = price * quantity in total > 500000
~~~

phải xác định:

- total có chỉ tồn tại trong phần in hay không?
- biểu thức price * quantity được đánh giá một lần hay mỗi lần dùng total?
- binding có lazy hay eager?
- tên total có che khuất field cùng tên không?
- biểu thức có thể tham chiếu binding bên ngoài không?
- có cho phép binding đệ quy không?

Với exists:

- collection được đánh giá một lần hay nhiều lần?
- predicate có short-circuit khi tìm thấy phần tử đầu tiên không?
- null collection là empty, unknown hay lỗi?
- biến cục bộ có shadow tên bên ngoài không?

Những quy tắc này là semantics, không thể suy ra chỉ từ cú pháp. Phải ghi vào đặc tả DSL và có test tương ứng.

## 20. Extension registry và namespace

Nếu DSL cho phép nhiều module cung cấp extension, cần registry có quy tắc rõ:

~~~text
core.equals
core.contains
booking.overlaps
analytics.percentile
~~~

Registry nên:

- Dùng ID ổn định và có namespace.
- Từ chối ID trùng thay vì ghi đè ngầm.
- Ghi nhận version và backend capability.
- Được validate trước khi compile query.
- Được đóng băng hoặc snapshot cho một phiên thực thi.
- Không thay đổi semantics giữa lúc parse và execute.

Nếu extension registry thay đổi sau khi AST được tạo, một AST có thể được diễn giải khác với lúc compile. Có thể gắn extension version hoặc registry fingerprint vào compiled specification để phát hiện mismatch.

Không nên nạp plugin tùy ý từ request. Plugin là code có quyền chạy trong process và cần quy trình tin cậy, kiểm tra chữ ký, dependency, version và quyền truy cập.

## 21. Extension phải khai báo purity, determinism và side effects

Optimizer có thể reorder, combine, cache hoặc bỏ các expression nếu metadata cho phép. Vì vậy, extension cần công bố đặc tính thực thi:

| Thuộc tính | Ý nghĩa |
|---|---|
| Pure | Không thay đổi trạng thái bên ngoài |
| Deterministic | Cùng input/context cho cùng kết quả |
| Side-effecting | Có tác động quan sát được ngoài kết quả |
| Context-dependent | Kết quả phụ thuộc clock, locale, principal hoặc environment |
| Cacheable | Kết quả có thể được cache với key và context xác định |
| Parallel-safe | Có thể được đánh giá đồng thời |

Một function đọc currentTime không deterministic theo thời gian. Một function gửi email là side-effecting. Một function đọc tenant context phụ thuộc context và có thể ảnh hưởng security.

Không được đánh dấu extension là pure chỉ để optimizer dễ tối ưu. Nếu metadata sai, engine có thể đánh giá lại hoặc bỏ expression làm thay đổi hành vi. Side effect nên nằm ngoài predicate và expression dùng để mô tả điều kiện.

## 22. Security và giới hạn quyền của extension

Một DSL có thể cho người dùng cuối hoặc tenant tự tạo biểu thức. Extension không nên được cấp quyền rộng hơn nhu cầu của ngôn ngữ:

- Chỉ expose field và function trong allowlist.
- Không cho truy cập reflection, class loading hoặc filesystem tùy ý.
- Không cho thực thi SQL fragment thô từ input.
- Giới hạn độ sâu AST, số node, kích thước literal và số lần gọi function.
- Có timeout hoặc budget cho expression tốn kém.
- Giới hạn function có thể đọc dữ liệu nhạy cảm.
- Kiểm tra authorization ở server, không dựa vào predicate do client gửi.

Nếu plugin là mã không tin cậy, chạy trong cùng JVM không tạo sandbox an toàn. Cần isolation bằng process/container hoặc môi trường thực thi có capability được giới hạn, cùng giao thức trao đổi dữ liệu rõ ràng.

## 23. Diagnostics cần chỉ đúng phần cú pháp hoặc semantics bị lỗi

Một extension tốt cần báo lỗi dễ hành động:

| Lỗi | Diagnostic nên chỉ ra |
|---|---|
| Token không nhận diện | Vị trí token và các operator hợp lệ trong ngữ cảnh |
| Operand sai kiểu | Kiểu thực tế và chữ ký mong đợi |
| Arity sai | Số argument nhận được và số lượng yêu cầu |
| Precedence mơ hồ | Gợi ý thêm ngoặc hoặc viết rõ cấu trúc |
| Extension chưa đăng ký | ID và version bị thiếu |
| Backend không hỗ trợ | Backend, node và cách thay thế khả dụng |
| Scope lỗi | Biến chưa khai báo hoặc đã ra khỏi phạm vi |
| Giá trị miền không hợp lệ | Field, giới hạn và source span |

AST nên giữ source span từ lexer/parser để lỗi ở evaluator hoặc renderer vẫn có thể trỏ về vị trí trong DSL gốc. Nếu chỉ giữ node mà bỏ source location, người dùng sẽ nhận lỗi nội bộ khó tìm trong biểu thức dài.

## 24. Tương thích ngược khi thêm operator hoặc structure

Một extension có thể phá vỡ chương trình cũ ngay cả khi không xóa cú pháp cũ:

- Một từ trước đây là identifier nay trở thành keyword.
- Một toán tử mới làm thay đổi cách lexer tách token.
- Precedence mới làm đổi AST của biểu thức cũ.
- Overload mới làm một lời gọi cũ trở nên ambiguous.
- Semantics null hoặc conversion thay đổi.
- Formatter in lại biểu thức theo cú pháp mới mà parser phiên bản cũ không hiểu.

Các chiến lược giảm rủi ro:

1. Dùng contextual keyword thay cho keyword toàn cục khi phù hợp.
2. Dùng function call trước khi thêm infix syntax.
3. Không thay precedence đã công bố nếu không tăng language version.
4. Dùng namespace cho extension ngoài lõi.
5. Giữ semantics cũ cho biểu thức đã parse theo version cũ.
6. Có migration tool nếu cần đổi cú pháp.
7. Kiểm tra corpus biểu thức thực tế trước khi phát hành.

Nếu DSL lưu expression trong database hoặc gửi giữa service, cần lưu language version và extension version cần thiết. Chỉ lưu text mà không biết version có thể khiến biểu thức cũ bị diễn giải khác sau nâng cấp.

## 25. Language version và extension version

Nên phân biệt:

- **Language version:** grammar và semantics lõi của DSL.
- **Extension ID:** tên ổn định của operator/function/structure.
- **Extension version:** version hợp đồng của extension.
- **Backend version/capability:** khả năng renderer hoặc evaluator cụ thể.

Ví dụ metadata:

~~~json
{
  "languageVersion": "2",
  "extensions": {
    "booking.interval": "1.1"
  },
  "expression": "slot overlaps requestedRange"
}
~~~

Khi compile, engine xác minh language version và extension version tương thích. Nếu không có extension cần thiết, phải báo rõ thay vì diễn giải bằng một implementation khác có tên gần giống.

Không nhất thiết mọi patch release phải thay language version. Nhưng thay đổi precedence, null semantics, scope hoặc kết quả quan sát được của operator đã công bố thường cần versioning hoặc một cơ chế migration rõ.

## 26. Có nên cho phép plugin tự định nghĩa precedence?

Dynamic precedence cho phép plugin đăng ký operator và chỉ định mức ưu tiên. Cách này linh hoạt nhưng làm grammar phụ thuộc vào tập plugin đang được cài. Cùng một DSL text có thể parse thành AST khác nhau trên hai môi trường có registry khác nhau.

Các lựa chọn:

- **Fixed precedence table:** operator mới phải dùng một mức đã định nghĩa; dễ dự đoán và tương thích hơn.
- **Namespaced function syntax:** plugin thêm function mà không thay grammar; dễ mở rộng nhất.
- **Versioned operator table:** mỗi language version cố định tập operator và precedence.
- **Runtime plugin precedence:** linh hoạt nhất nhưng cần registry fingerprint, kiểm tra xung đột và tooling đồng bộ.

Với DSL dùng trong API, cấu hình hoặc policy lâu dài, fixed precedence hoặc function syntax thường dễ vận hành hơn. Dynamic precedence chỉ nên dùng khi người dùng thực sự cần khả năng đó và hệ thống có cơ chế quản lý version đầy đủ.

## 27. Kiểm thử extension theo từng lớp

Không nên chỉ kiểm tra parser nhận ra token mới. Cần test toàn bộ hợp đồng:

1. **Lexer tests:** token mới không làm hỏng identifier hoặc token cũ.
2. **Parser tests:** grammar, precedence, associativity và ngoặc tạo AST đúng.
3. **AST tests:** node giữ đúng operand, extension ID và source span.
4. **Type tests:** kiểu hợp lệ được chấp nhận; sai arity/operand bị từ chối.
5. **Semantic tests:** null, empty, boundary và invalid range theo đúng policy.
6. **Evaluator tests:** kết quả đúng với reference implementation.
7. **Renderer tests:** SQL/target code có cấu trúc và parameter đúng.
8. **Cross-backend tests:** cùng expression cho kết quả tương đương trên các backend được hỗ trợ.
9. **Optimizer tests:** rewrite không thay đổi semantics.
10. **Compatibility tests:** corpus expression cũ vẫn parse và cho kết quả cũ.
11. **Security tests:** không thể gọi extension ngoài allowlist hoặc vượt capability.
12. **Resource tests:** biểu thức quá sâu hoặc quá tốn kém bị giới hạn.

Với overlaps, cần test hai khoảng chồng lấn, hai khoảng rời nhau, chỉ chạm biên, khoảng rỗng, start sau end và null endpoint. Nếu có SQL renderer, chạy integration test trên database thực tế để xác nhận semantics không khác evaluator trong bộ nhớ.

## 28. Property-based và differential testing

Property-based testing có thể sinh nhiều interval hợp lệ và kiểm tra luật:

- overlaps(A, B) bằng overlaps(B, A).
- overlaps(A, A) đúng với interval không rỗng.
- Hai khoảng liền kề theo quy tắc nửa mở không overlap.
- Kết quả không thay đổi khi chỉ đổi cách viết ngoặc tương đương.

Differential testing so sánh nhiều backend trên cùng dữ liệu:

~~~text
Expression
   |
   +--> In-memory evaluator --> Result A
   |
   +--> SQL renderer --------> Database --> Result B

Assert Result A == Result B
~~~

Nếu khác nhau, kiểm tra null semantics, collation, time zone, precision, type coercion và dialect. Không nên mặc định SQL và Java có cùng semantics chỉ vì expression ban đầu giống nhau.

## 29. Rollout extension an toàn

Một cách triển khai có kiểm soát:

1. Viết đặc tả cú pháp và semantics.
2. Thêm extension trong chế độ thử nghiệm hoặc feature flag.
3. Chạy compatibility corpus và test trên backend.
4. Sinh diagnostic rõ nếu môi trường chưa hỗ trợ extension.
5. Bật cho một nhóm người dùng hoặc một language version cụ thể.
6. Theo dõi parse failure, unsupported feature và execution error.
7. Chỉ công bố rộng khi các backend được yêu cầu đã hỗ trợ đầy đủ.
8. Giữ migration hoặc rollback plan nếu extension ảnh hưởng biểu thức đã lưu.

Nếu expression được lưu lâu dài, không nên bật extension mới trên production rồi để cùng một chuỗi được diễn giải khác giữa các instance trong rolling deployment. Cần đồng bộ language/extension registry hoặc gắn version vào từng specification.

## 30. Những lỗi thiết kế thường gặp

- Thêm token vào lexer nhưng không thêm semantics cho evaluator.
- Thêm AST node nhưng quên SQL renderer hoặc optimizer.
- Không định nghĩa precedence và associativity.
- Thêm keyword làm identifier cũ không parse được.
- Để plugin ghi đè operator lõi.
- Cho phép overload mơ hồ mà không có quy tắc resolution.
- Không quy định null, missing, empty và boundary semantics.
- Đánh dấu function có side effect là pure hoặc deterministic.
- Để extension truy cập reflection, SQL hoặc filesystem tùy ý.
- Không giữ source span nên diagnostics khó hiểu.
- Thay semantics cũ mà không tăng language version.
- Chỉ test parse thành công mà không test kết quả ở từng backend.
- Dùng fallback gần đúng khi backend không hỗ trợ operator.
- Không giới hạn độ sâu AST và chi phí thực thi.

## 31. Checklist thiết kế một extension

Trước khi phát hành toán tử hoặc cấu trúc mới, hãy xác nhận:

1. Extension giải quyết nhu cầu miền nào và có thể dùng function hiện có không?
2. Cú pháp, token, grammar và source span đã được định nghĩa chưa?
3. Precedence, associativity và overload resolution có rõ không?
4. AST node có giữ đủ operand, scope và metadata không?
5. Type checker xác nhận arity và kiểu như thế nào?
6. Null, missing, empty, conversion và boundary có semantics nhất quán không?
7. Evaluator và mọi backend cần thiết đã triển khai chưa?
8. Purity, determinism, side effect và parallel safety được khai báo ra sao?
9. Optimizer có thể rewrite node này mà vẫn bảo toàn kết quả không?
10. Registry có namespace, version và collision policy không?
11. Security capability và resource limits đã được áp dụng chưa?
12. Diagnostics có chỉ đúng vị trí và nguyên nhân không?
13. Formatter, editor tooling, docs và code generator có được cập nhật không?
14. Expression cũ có tiếp tục parse và cho cùng kết quả không?
15. Có test cross-backend và kế hoạch rollout/rollback không?

Khả năng mở rộng DSL không chỉ là thêm một từ khóa hoặc ký hiệu. Toán tử mới cần một chữ ký kiểu và semantics; cấu trúc mới cần grammar, AST, scope và cách đánh giá; cả hai đều cần được hỗ trợ xuyên suốt parser, validator, optimizer và backend. Khi extension có hợp đồng rõ, version ổn định, giới hạn quyền và bộ test tương đương, DSL có thể phát triển theo nhu cầu miền mà vẫn giữ được tính dự đoán, khả năng tối ưu và tương thích của các biểu thức đã tồn tại.
