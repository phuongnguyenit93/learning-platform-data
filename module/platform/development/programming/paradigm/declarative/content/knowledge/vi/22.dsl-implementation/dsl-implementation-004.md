# Kiểm tra kiểu, ràng buộc và lỗi ngữ nghĩa trước thực thi

Một DSL có thể parse thành công nhưng vẫn mô tả một phép tính không hợp lệ. Ví dụ, biểu thức total + "abc" có thể đúng cú pháp nếu grammar cho phép cộng hai expression, nhưng sai kiểu nếu total là số tiền. Tương tự, field customer.age có thể tồn tại nhưng không được dùng trong phép cộng với một ngày; hàm between có thể nhận sai số lượng argument; một biến có thể được tham chiếu ngoài phạm vi; hoặc một query có thể yêu cầu aggregate trong vị trí không hợp lệ.

Vì vậy, DSL cần một giai đoạn kiểm tra trước thực thi. Sau khi parser tạo AST, compiler hoặc engine phải phân giải tên, xác định kiểu, kiểm tra chữ ký toán tử/hàm, áp dụng ràng buộc miền và xác nhận cấu trúc có ý nghĩa trong ngữ cảnh. Chỉ khi các kiểm tra bắt buộc thành công, engine mới tạo execution plan hoặc cho phép thực thi.

Đây là cách biến một chuỗi DSL thành một specification đáng tin cậy. Parser trả lời “cấu trúc này có đúng grammar không?”; type checker trả lời “các thành phần có tương thích về kiểu không?”; semantic validator trả lời “biểu thức này có hợp lệ theo quy tắc của DSL và miền nghiệp vụ không?”. Ba câu hỏi liên quan nhưng không thay thế nhau.

## 1. Từ cú pháp hợp lệ đến biểu thức có ý nghĩa

Giả sử DSL lọc đơn hàng có các field:

| Field | Kiểu |
|---|---|
| status | OrderStatus |
| total | Money<VND> |
| createdAt | Instant |
| customerName | String |
| lineCount | Integer |

Một biểu thức hợp lệ:

~~~text
status = PAID AND total > 500000 VND
~~~

Một biểu thức sai kiểu:

~~~text
createdAt > "yesterday"
~~~

Một biểu thức đúng cú pháp nhưng tham chiếu field không tồn tại:

~~~text
customer.fullNmae = "Lan"
~~~

Một biểu thức có thể đúng kiểu từng phần nhưng sai ngữ nghĩa:

~~~text
SUM(total) > 500000
~~~

Nếu DSL chỉ cho phép aggregate trong HAVING hoặc trong một projection sau GROUP BY, dùng SUM trong WHERE là không hợp lệ dù SUM và total đều có kiểu số.

Một pipeline kiểm tra đầy đủ thường gồm:

~~~text
Source text
    |
    v
Lexer / Parser
    |
    v
AST (cây cú pháp)
    |
    v
Name resolution
    |
    v
Type checking / inference
    |
    v
Constraint and semantic validation
    |
    v
Planning / optimization
    |
    v
Execution
~~~

Các bước có thể được tổ chức khác nhau giữa các implementation, nhưng cần giữ ranh giới trách nhiệm rõ để lỗi được phát hiện ở giai đoạn phù hợp.

## 2. Phân biệt syntax error và semantic error

**Syntax error** xảy ra khi chuỗi token không khớp grammar:

~~~text
status = AND total > 100
~~~

Sau dấu bằng, parser mong đợi một expression nhưng gặp AND. Parser không thể xây AST hoàn chỉnh cho biểu thức này.

**Semantic error** xảy ra khi cấu trúc parse được nhưng ý nghĩa không hợp lệ:

~~~text
total CONTAINS "abc"
~~~

Parser có thể nhận diện CONTAINS như một operator hợp lệ. Nhưng nếu total có kiểu Money và CONTAINS chỉ hỗ trợ String hoặc Collection, type checker phải từ chối.

Một số lỗi semantic phổ biến:

- Tên field, biến hoặc function không tồn tại.
- Field tồn tại nhưng không được phép truy cập trong context hiện tại.
- Operand không tương thích kiểu.
- Sai số lượng argument.
- Không tìm được overload duy nhất.
- Dùng aggregate trong clause không cho phép.
- Dùng biến ngoài lexical scope.
- Vi phạm constraint như range đảo ngược hoặc limit âm.
- Dùng function không được hỗ trợ trên backend mục tiêu.

Thông báo lỗi nên phân biệt hai nhóm. Nếu parser báo “unexpected token”, người dùng cần sửa cú pháp; nếu type checker báo “expected Money<VND>, found String”, người dùng cần sửa kiểu hoặc phép toán.

## 3. AST là đầu vào cho phân tích ngữ nghĩa

Parser thường tạo AST thay vì thực thi trực tiếp. Ví dụ:

~~~text
total > 500000 AND status = PAID
~~~

AST khái niệm:

~~~text
And
├── GreaterThan
│   ├── Property("total")
│   └── NumberLiteral(500000)
└── Equal
    ├── Property("status")
    └── EnumLiteral("PAID")
~~~

Ở thời điểm này, Property("total") có thể mới chỉ là tên được viết trong source. AST chưa nhất thiết biết nó là field nào, có kiểu gì hoặc được truy cập trong context hiện tại hay không.

Các bước tiếp theo sẽ gắn thêm thông tin:

- Symbol resolution liên kết tên với định nghĩa field/biến/function.
- Type checking xác định kiểu của từng node.
- Semantic validation kiểm tra các quy tắc không thể diễn đạt chỉ bằng kiểu.
- Source span giúp mọi lỗi trỏ về đúng vị trí trong DSL gốc.

Một số implementation giữ AST bất biến và tạo typed AST riêng; implementation khác bổ sung metadata vào node hoặc tạo symbol/type table song song. Điều quan trọng là không làm mất cấu trúc và source location khi chuyển giai đoạn.

## 4. Name resolution và symbol table

Name resolution biến tên trong DSL thành tham chiếu tới symbol cụ thể. Symbol có thể là:

- Field của entity hoặc record.
- Biến cục bộ được khai báo bằng let.
- Biến vòng lặp trong exists hoặc map.
- Function hoặc operator.
- Hằng số enum.
- Parameter do caller truyền vào.
- Tên alias được khai báo trong query.

Symbol table lưu các định nghĩa có thể nhìn thấy trong một scope. Ví dụ:

~~~text
Global scope
  Order.status       : OrderStatus
  Order.total        : Money<VND>
  Order.createdAt    : Instant
  PAID               : OrderStatus

Local scope of EXISTS line
  line.quantity      : Integer
  line.productCode   : String
~~~

Với biểu thức:

~~~text
EXISTS line IN order.lines WHERE line.quantity > 0
~~~

Trong phần WHERE, tên line được bind tới biến cục bộ có kiểu phần tử của order.lines. Sau khi rời biểu thức EXISTS, line không còn hợp lệ.

Nếu cùng tên xuất hiện ở nhiều scope, DSL cần quy tắc shadowing rõ. Có thể cấm shadowing để giảm nhầm lẫn, hoặc cho phép biến cục bộ che khuất biến bên ngoài nhưng phải xác định cách phân giải nhất quán.

## 5. Phân biệt tên không tồn tại với tên không được phép truy cập

Hai trường hợp này khác nhau:

- Unknown field: schema không có field đó.
- Forbidden field: field tồn tại nhưng policy hiện tại không cho phép DSL truy cập.

Ví dụ, entity có internalRiskScore nhưng DSL công khai cho người dùng chỉ expose status, total và createdAt. Nếu người dùng viết internalRiskScore > 80, engine nên báo field không khả dụng trong DSL context hoặc lỗi quyền truy cập theo chính sách.

Không nên lấy toàn bộ Java reflection để tự động expose mọi field của object. Cách đó có thể làm lộ field nội bộ, lazy relation, secret hoặc method có side effect. Hãy dùng schema/metamodel allowlist làm nguồn symbol cho DSL.

## 6. Type checking kiểm tra kiểu của từng expression

Type checker xác định kiểu kết quả của mỗi AST node và xác minh các operand tương thích với operator.

Ví dụ chữ ký toán tử:

| Operator | Operand trái | Operand phải | Kết quả |
|---|---|---|---|
| AND | Boolean | Boolean | Boolean |
| OR | Boolean | Boolean | Boolean |
| NOT | Boolean | — | Boolean |
| = | T | T tương thích | Boolean |
| > | Comparable<T> | T tương thích | Boolean |
| + | Numeric | Numeric tương thích | Numeric |
| CONTAINS | String | String | Boolean |
| IN | T | Collection<T> | Boolean |

Bảng chỉ minh họa một tập kiểu cơ bản. DSL thực tế cần quy định conversion, generic, nullability, unit và overload cụ thể.

Ví dụ:

~~~text
total > 500000
~~~

Nếu total có kiểu Money<VND>, literal 500000 có thể được suy luận thành Money<VND> theo ngữ cảnh chỉ khi DSL định nghĩa quy tắc unit/default currency đó. Nếu không, cần viết rõ:

~~~text
total > money(500000, "VND")
~~~

Không nên để engine tự đoán đơn vị tiền tệ từ locale hoặc môi trường vì cùng một biểu thức có thể cho kết quả khác nhau.

## 7. Kiểu tĩnh, kiểu động và suy luận kiểu

DSL có thể dùng một trong ba hướng:

**Kiểu tĩnh:** kiểu được xác định trước khi thực thi. Sai kiểu bị từ chối trong compile/validation phase. Ví dụ total + "abc" không được phép.

**Kiểu động:** kiểu của giá trị được kiểm tra khi expression được đánh giá. Cách này linh hoạt hơn nhưng một số lỗi chỉ xuất hiện khi chạy và có thể phụ thuộc dữ liệu cụ thể.

**Type inference:** người viết không cần khai báo kiểu tường minh ở mọi nơi; compiler suy ra từ literal, field schema, function signature và ngữ cảnh.

Ví dụ DSL:

~~~text
let amount = order.total * 2
in amount > money(100000, "VND")
~~~

Type checker có thể suy luận amount có kiểu Money<VND> nếu phép nhân Money × Integer được định nghĩa trả về Money cùng currency.

Inference không có nghĩa là “đoán bất kỳ kiểu nào”. Khi không thể xác định duy nhất, engine nên yêu cầu annotation hoặc báo ambiguity.

## 8. Numeric promotion và conversion cần có quy tắc

Các kiểu số thường có nhiều phép chuyển đổi:

- Integer sang Decimal có thể là widening an toàn.
- Decimal sang Integer có thể mất phần thập phân.
- Long sang Integer có thể overflow.
- Money<VND> không nên tự so sánh với Money<USD>.
- Duration không nên cộng trực tiếp với String.

Một DSL nên có conversion matrix:

| Kiểu nguồn | Kiểu đích | Chính sách |
|---|---|---|
| Integer | Decimal | Cho phép widening |
| Integer | Long | Cho phép widening |
| Decimal | Integer | Cấm ngầm; yêu cầu cast tường minh nếu cần |
| Money<VND> | Money<VND> | Cho phép phép toán phù hợp |
| Money<VND> | Money<USD> | Cấm nếu không có tỷ giá và thời điểm quy đổi rõ |
| String | Date | Chỉ parse qua hàm tường minh |

Ép kiểu ngầm quá rộng làm lỗi dữ liệu khó nhận biết. Nếu conversion có thể mất thông tin hoặc phụ thuộc locale, timezone, rounding mode hay exchange rate, nên yêu cầu biểu thức tường minh và kiểm tra thêm.

## 9. Function signature và overload resolution

Function cần chữ ký có kiểu:

~~~text
contains : String × String -> Boolean
contains : Collection<T> × T -> Boolean
dateAdd  : LocalDate × Period -> LocalDate
round    : Decimal × Integer -> Decimal
~~~

Khi gặp:

~~~text
contains(tags, "urgent")
~~~

Type checker xác định tags có phải Collection<String> hay không, rồi chọn overload phù hợp.

Nếu có hai overload cùng phù hợp sau conversion, kết quả là ambiguity. Không nên chọn implementation đầu tiên trong registry vì thứ tự load plugin không phải một quy tắc ngôn ngữ đáng tin cậy.

Ngoài kiểu tham số và kết quả, metadata function có thể bao gồm:

- Arity tối thiểu/tối đa.
- Pure hay có side effect.
- Deterministic hay phụ thuộc context.
- Có thể cache hay không.
- Backend nào hỗ trợ.
- Null policy.
- Chi phí hoặc giới hạn đầu vào.

Những thông tin này ảnh hưởng tới tối ưu và kế hoạch thực thi, không chỉ tới type checking.

## 10. Generic type và collection element type

Một collection cần giữ kiểu phần tử:

~~~text
order.lines : List<OrderLine>
line.quantity : Integer
line.productCode : String
~~~

Nếu type checker chỉ biết order.lines là Collection mà không biết element type, nó không thể xác minh line.quantity.

Với generic function:

~~~text
first : List<T> -> Optional<T>
~~~

Khi gọi first(order.lines), type variable T được suy ra là OrderLine; kết quả là Optional<OrderLine>.

DSL cần quy định variance nếu hỗ trợ subtype. Nếu không có variance model rõ, việc truyền Collection<SubType> vào function nhận Collection<BaseType> có thể gây lỗi hoặc ép kiểu không an toàn.

## 11. Nullability là một phần của type system

Một field có thể nullable hoặc non-null:

~~~text
customer.email : String?
order.total     : Money<VND>
~~~

Ký hiệu ? ở đây minh họa kiểu nullable. Nếu email có thể null, expression:

~~~text
customer.email CONTAINS "@example.com"
~~~

cần có semantics rõ:

- Từ chối compile vì cần kiểm tra null trước.
- Trả UNKNOWN theo logic ba giá trị.
- Dùng safe operator hoặc coalesce.

Ví dụ:

~~~text
customer.email IS NOT NULL
AND customer.email CONTAINS "@example.com"
~~~

Với AND short-circuit trong một evaluator cụ thể, nhánh sau có thể chỉ được đánh giá khi nhánh đầu true. Nhưng SQL optimizer không bảo đảm thứ tự đánh giá theo cách Java short-circuit; vì vậy SQL renderer cần sinh biểu thức an toàn với null semantics thay vì dựa vào thứ tự.

Optional/missing trong schema cũng không đồng nghĩa với nullable. Field có thể không được gửi nhưng nếu có thì phải là String; hoặc field có thể bắt buộc xuất hiện nhưng được phép null. Type system và schema cần thể hiện hai trục này riêng biệt.

## 12. Unit type ngăn phép toán có vẻ hợp lệ nhưng sai miền

Một số kiểu cùng biểu diễn số nhưng không thể thay thế nhau:

- Money<VND> và Money<USD>.
- Duration và Distance.
- Celsius và Kelvin.
- Percentage và Decimal ratio.
- Quantity và UnitPrice.

Ví dụ:

~~~text
shippingDistance + deliveryDuration
~~~

Hai toán hạng có thể cùng được lưu dưới dạng number, nhưng phép cộng không có ý nghĩa. Nếu DSL chỉ dùng kiểu Decimal cho tất cả, lỗi này có thể lọt qua.

Có thể dùng branded type, generic parameter hoặc domain type để giữ đơn vị. Một số DSL cũng hỗ trợ unit annotation trên schema. Khi chuyển sang backend SQL, renderer cần biết kiểu vật lý và metadata unit để sinh phép toán phù hợp.

## 13. Constraint checking bổ sung cho type checking

Type checking trả lời biểu thức có dùng đúng loại dữ liệu hay không. Constraint checking kiểm tra thêm giới hạn và quan hệ:

- pageSize phải từ 1 đến 100.
- startDate phải trước endDate.
- discount không vượt quá subtotal.
- collection không chứa phần tử trùng.
- interval phải có start nhỏ hơn end.
- function timeout không vượt ngân sách cho phép.
- query phải có tenant scope.

Một giá trị có kiểu Integer vẫn có thể là -5 trong khi pageSize yêu cầu dương. Một Interval có hai Instant vẫn có thể bị đảo đầu-cuối. Đây là các lỗi miền giá trị, không phải lỗi kiểu.

Constraint có thể được kiểm tra tĩnh nếu giá trị là literal hoặc suy ra được; nếu phụ thuộc dữ liệu runtime, phải kiểm tra trước hành động tương ứng.

## 14. Kiểm tra literal và constant folding

Compiler có thể đánh giá các biểu thức thuần chỉ gồm hằng số trước khi thực thi:

~~~text
pageSize = 20 * 5
~~~

Nếu phép nhân là pure và không có overflow theo semantics của DSL, compiler có thể rút gọn thành 100.

Nếu giới hạn pageSize tối đa là 100, expression hợp lệ. Nếu là:

~~~text
pageSize = 20 * 10
~~~

compiler có thể phát hiện giá trị 200 vượt constraint trước khi chạy query.

Không được constant-fold expression có side effect, phụ thuộc clock, random, locale hoặc context mutable. Cũng phải giữ đúng overflow/precision semantics; không được tính bằng kiểu số khác rồi tạo kết quả khác với runtime.

## 15. Constraint liên trường và ràng buộc cấu trúc

Một số quy tắc không thể kiểm tra từng field riêng:

~~~text
startDate < endDate
minPrice <= maxPrice
currency == settlementCurrency
discount <= subtotal
~~~

Đây là cross-field constraints. Semantic validator cần truy cập các symbol đã resolve và type đã kiểm tra để xác nhận quan hệ.

Một số ràng buộc còn phụ thuộc cấu trúc:

- Aggregate chỉ được xuất hiện trong HAVING hoặc projection hợp lệ.
- ORDER BY chỉ tham chiếu field được select trong một số dialect/context.
- Một query phân trang cần order ổn định.
- EXISTS predicate phải trả Boolean.
- Let binding không được tham chiếu chính nó nếu DSL không hỗ trợ recursion.
- Một variable không được dùng ngoài scope.

Các quy tắc này thường được kiểm tra tốt hơn trên AST đã typed thay vì phân tích chuỗi gốc.

## 16. Kiểm tra ngữ nghĩa theo context

Cùng một expression có thể hợp lệ trong context này nhưng không hợp lệ trong context khác.

Ví dụ:

| Context | Expression | Kết quả |
|---|---|---|
| WHERE | total > 100 | Hợp lệ |
| WHERE | SUM(total) > 100 | Không hợp lệ nếu aggregate bị cấm ở WHERE |
| HAVING | SUM(total) > 100 | Hợp lệ sau GROUP BY |
| ORDER BY | createdAt DESC | Hợp lệ nếu field có trong query scope |
| Scalar expression | customer.orders | Có thể không hợp lệ nếu relation không được expose |

Semantic validator cần biết clause hiện tại, query scope, aggregate context và capability của backend.

Không nên chỉ kiểm tra từng node độc lập. Một expression đúng kiểu vẫn có thể bị đặt sai vị trí trong cấu trúc tổng thể.

## 17. Static validation và runtime validation

Không phải mọi constraint đều có thể kiểm tra trước khi thực thi. Có thể chia:

| Loại kiểm tra | Thời điểm | Ví dụ |
|---|---|---|
| Lexical/syntax | Parse time | Token, dấu ngoặc, grammar |
| Name resolution | Compile time | Field/function/variable có tồn tại |
| Type checking | Compile time | Money không cộng với Date |
| Static constraints | Compile time | Literal limit âm, interval constant đảo đầu-cuối |
| Context validation | Compile/planning time | Aggregate sai clause, backend thiếu capability |
| Dynamic input validation | Trước execute | Parameter runtime sai range |
| Data-dependent validation | Khi đọc dữ liệu hoặc trong transaction | Tồn kho, hạn mức, trạng thái hiện tại |
| Execution checks | Trong runtime | Timeout, cancellation, resource budget |

Mục tiêu là đẩy lỗi về thời điểm sớm nhất có thể mà vẫn có đủ dữ liệu để kiểm tra chính xác.

Không nên giả vờ kiểm tra được dữ liệu database ở compile time nếu trạng thái đó có thể thay đổi. Ví dụ “sản phẩm còn hàng” là điều kiện runtime và cần concurrency control/transaction phù hợp.

## 18. Phân biệt compile-time constraint với invariant nghiệp vụ

DSL có thể xác nhận:

- amount có kiểu Money<VND>.
- quantity là số dương theo schema.
- operator được hỗ trợ.
- userFilter không truy cập field bị cấm.

Nhưng DSL không thể chỉ dựa vào type checking để đảm bảo:

- khách hàng còn hạn mức tại thời điểm thanh toán.
- tồn kho chưa bị giao dịch khác lấy mất.
- user vẫn có quyền truy cập tài nguyên tại thời điểm execute.
- trạng thái workflow vẫn cho phép chuyển bước.

Những điều kiện này cần được xác nhận trong application/domain layer và thường cần transaction, lock, optimistic version hoặc cơ chế concurrency phù hợp.

Một specification hợp lệ không bảo đảm mọi dữ liệu runtime sẽ thỏa điều kiện nghiệp vụ khi thực thi.

## 19. Typed AST giúp giảm lỗi ở giai đoạn execution

Sau type checking, engine có thể tạo typed AST:

~~~text
GreaterThan<Boolean>
├── Property<Money<VND>>("total")
└── Literal<Money<VND>>(500000 VND)
~~~

Trong thực tế, node so sánh trả Boolean; hai operand cùng có kiểu Money<VND>. Typed AST giúp evaluator và renderer không cần đoán lại kiểu từ tên field hoặc chuỗi literal.

Một execution plan có thể giữ:

- Node đã resolve.
- Kiểu operand và result.
- Parameter đã bind hoặc vị trí parameter.
- Capability cần thiết.
- Policy/tenant scope.
- Resource budget.
- Source span để truy vết lỗi.

Typed AST không loại bỏ lỗi runtime, nhưng thu hẹp số lỗi do cấu trúc/kiểu có thể phát hiện trước.

## 20. Ví dụ type checker dạng đơn giản

Đoạn pseudocode Java sau minh họa cách kiểm tra toán tử AND:

~~~java
Type checkBinary(BinaryExpr expr, TypeEnvironment env) {
    Type left = infer(expr.left(), env);
    Type right = infer(expr.right(), env);

    if (expr.operator() == AND) {
        if (left != BOOLEAN || right != BOOLEAN) {
            throw typeError(
                expr.sourceSpan(),
                "AND requires Boolean operands",
                left,
                right
            );
        }
        return BOOLEAN;
    }

    // Các operator khác có quy tắc riêng.
    return checkOtherOperator(expr, left, right);
}
~~~

Đây là pseudocode minh họa, không phải implementation hoàn chỉnh. TypeEnvironment cung cấp symbol đã resolve; infer trả kiểu của node con; typeError tạo diagnostic có source span. Một compiler thực tế nên trả kết quả có cấu trúc thay vì ném exception cho mọi lỗi người dùng.

## 21. Kiểm tra function call

Với function call:

~~~text
dateAdd(createdAt, 3)
~~~

Nếu chữ ký là:

~~~text
dateAdd : Instant × Duration -> Instant
~~~

thì argument thứ hai có kiểu Integer và không hợp lệ. Có thể yêu cầu:

~~~text
dateAdd(createdAt, duration("3 days"))
~~~

Hoặc định nghĩa overload:

~~~text
dateAdd : Instant × IntegerDays -> Instant
~~~

Type checker phải xác định function có tồn tại, arity đúng, từng argument tương thích và kiểu trả về phù hợp với context. Nếu function chỉ hỗ trợ trên một backend, planning phase cần xác nhận backend mục tiêu trước khi execute.

## 22. Error accumulation và fail-fast

Có hai chiến lược báo lỗi:

**Fail-fast:** dừng ngay khi gặp lỗi đầu tiên. Phù hợp khi không thể tiếp tục phân tích an toàn hoặc lỗi làm AST mất cấu trúc.

**Error accumulation:** tiếp tục kiểm tra các phần độc lập để báo nhiều lỗi trong một lần. Phù hợp với form, config và DSL người dùng cần sửa nhiều field.

Ví dụ DSL:

~~~text
total CONTAINS "x"
AND unknownField = 1
AND createdAt > "tomorrow"
~~~

Engine có thể báo ba lỗi độc lập:

1. CONTAINS không hỗ trợ Money.
2. unknownField không tồn tại.
3. createdAt là Instant nhưng literal là String.

Để accumulation an toàn, checker cần error type hoặc unknown/error type nội bộ để tránh tạo hàng loạt lỗi dây chuyền. Khi một node không xác định được kiểu, có thể đánh dấu kiểu Error và tiếp tục kiểm tra nhánh khác.

Không nên báo lỗi phụ thuộc giả như “AND cần Boolean” nếu operand đã có lỗi trước đó; diagnostics cần ưu tiên lỗi gốc.

## 23. Diagnostic cần đủ ngữ cảnh để sửa lỗi

Một diagnostic tốt nên có:

- Error code ổn định.
- Severity: error, warning hoặc info.
- Source span: dòng, cột, offset bắt đầu/kết thúc.
- Message ngắn, nói rõ vấn đề.
- Expected type và actual type nếu liên quan.
- Symbol/function/operator liên quan.
- Gợi ý sửa nếu có thể xác định an toàn.

Ví dụ:

~~~text
E-TYPE-014: Operator CONTAINS is not defined for Money<VND>.
  at query.dsl:4:12
  expression: total CONTAINS "500"
  expected: String or Collection<T>
  actual: Money<VND>
  hint: Use a numeric comparison or convert a display value explicitly.
~~~

Message có thể được dịch theo locale, nhưng error code và structured fields nên ổn định để IDE, API client và test có thể xử lý.

Không nên chỉ trả “invalid expression”. Cũng không nên đưa stack trace nội bộ hoặc chi tiết schema nhạy cảm ra cho người dùng không có quyền.

## 24. Warning khác error

Không phải mọi vấn đề đều cần chặn thực thi:

| Mức | Ví dụ | Hành động |
|---|---|---|
| Error | Sai kiểu, field không tồn tại, operator không hỗ trợ | Không cho execute |
| Warning | Query có thể quét nhiều hàng, conversion mất precision | Có thể cho execute theo policy |
| Info | Một điều kiện bị rút gọn hoặc function đã deprecated | Thông báo |

Một hệ thống có thể cấu hình một số warning thành error ở môi trường production hoặc policy nghiêm ngặt. Nhưng mức severity phải nhất quán và có thể kiểm tra trong CI.

Không nên dùng warning để bỏ qua lỗi bảo mật hoặc sai kiểu cốt lõi. Nếu tenant scope thiếu hoặc function không được phép, phải từ chối.

## 25. Backend capability là một phần của semantic validation

Một DSL có thể hỗ trợ function overlaps trong in-memory evaluator nhưng database dialect hiện tại không có cách dịch trực tiếp.

Khi compile cho backend SQL, engine cần xác minh:

- Operator có renderer không?
- Kiểu dữ liệu có mapping sang database type không?
- Null semantics có tương đương không?
- Function có thể được đẩy xuống database không?
- Có cần fallback in-memory không?
- Fallback có bị giới hạn số dòng và tài nguyên không?

Không nên parse/type-check thành công rồi tới lúc chạy mới bỏ qua điều kiện không hỗ trợ. Planning phase nên báo UnsupportedFeature trước khi gửi query nếu không có rewrite/fallback đã được xác nhận.

## 26. Kiểm tra security và capability trước execute

Một DSL filter không nên được phép truy cập mọi field hoặc gọi mọi function trong JVM. Semantic validation cần kiểm tra:

- Field có nằm trong allowlist của context không?
- Caller có quyền dùng field nhạy cảm không?
- Function có được cấp capability hiện tại không?
- Query có tenant predicate bắt buộc không?
- Có thể gọi reflection, file, network hoặc SQL thô không?
- AST có vượt giới hạn độ sâu/số node không?
- Có function nào có chi phí hoặc side effect bị cấm không?

Authorization có thể phụ thuộc principal và dữ liệu runtime, nên cần phân biệt kiểm tra policy tĩnh với kiểm tra quyền theo resource tại thời điểm thực thi. Việc DSL compile thành công không thay thế authorization.

## 27. Resource constraints và query budget

Một biểu thức đúng cú pháp và đúng kiểu vẫn có thể quá tốn kém:

- Regex có thể gây catastrophic backtracking.
- Collection literal có thể quá lớn.
- Nested EXISTS hoặc function recursion có thể quá sâu.
- Query thiếu selective predicate có thể quét toàn bảng.
- Một hàm có thể gọi dịch vụ ngoài hoặc tiêu thụ quá nhiều CPU.

Engine nên áp dụng budget:

- Giới hạn kích thước source và AST node count.
- Giới hạn nesting depth.
- Giới hạn số argument và collection item.
- Timeout cho compile và execute.
- Query timeout hoặc row limit.
- Allowlist function và complexity estimate.
- Không cho user DSL tự chọn arbitrary class/method.

Static complexity check có thể ước lượng chi phí, nhưng runtime vẫn cần timeout/cancellation và giới hạn ở backend.

## 28. Execution gate: không chạy khi compile errors còn tồn tại

Một API compiler có thể trả:

~~~java
CompilationResult result = compiler.compile(source, schema, context);

if (!result.hasErrors()) {
    ExecutionPlan plan = planner.create(result.typedAst(), backend);
    return executor.execute(plan, parameters);
}

return validationResponse(result.diagnostics());
~~~

Đây là mô hình minh họa. Nguyên tắc là compile/validation phải tạo kết quả tường minh; execution chỉ nhận typed AST hoặc plan đã được xác nhận. Không nên để executor tự parse lại source và bỏ qua diagnostics trước đó.

Nếu parameters chỉ có ở runtime, cần bind và validate chúng trước khi query được gửi. Nếu điều kiện phụ thuộc dữ liệu database, phải kiểm tra trong transaction hoặc cơ chế đồng bộ phù hợp.

## 29. Revalidation khi context hoặc schema thay đổi

Một DSL expression có thể được compile hôm nay và execute sau đó. Trong khoảng thời gian này:

- Schema field có thể đổi kiểu.
- Function registry có thể đổi version.
- Backend capability có thể thay đổi.
- Quyền của caller có thể bị thu hồi.
- Language version có thể được nâng.

Không nên dùng compiled plan cũ vô thời hạn nếu các dependency này có thể thay đổi. Có thể gắn schema version, language version, extension registry fingerprint và backend version vào artifact compile. Khi mismatch, engine cần compile lại hoặc từ chối với lỗi rõ.

Authorization nhạy cảm nên được xác minh theo principal và resource ở thời điểm execute, không chỉ cache kết quả quyền từ lúc compile.

## 30. Testing type checker và semantic validator

Một bộ test nên bao gồm:

| Nhóm | Ca kiểm thử |
|---|---|
| Name resolution | Field tồn tại, field typo, alias, scope, shadowing |
| Operator typing | Đúng kiểu, sai kiểu, nullable operand |
| Function typing | Arity, overload, ambiguity, return type |
| Numeric/unit | Widening, overflow, precision, currency mismatch |
| Constraints | Min/max, range, cross-field, cardinality |
| Context | Aggregate trong WHERE/HAVING, sort scope, EXISTS |
| Nullability | Missing, null, optional, UNKNOWN |
| Backend | Capability thiếu, dialect mismatch, fallback |
| Security | Field/function ngoài allowlist, tenant scope |
| Diagnostics | Error code, source span, expected/actual |
| Recovery | Nhiều lỗi độc lập, không tạo cascade noise |
| Execution gate | Compile error không tạo side effect hoặc gửi query |

Unit test kiểm tra từng rule; integration test xác nhận compiler và backend phối hợp đúng; property-based test có thể sinh nhiều tổ hợp kiểu và biểu thức để tìm trường hợp biên.

## 31. Những lỗi thiết kế thường gặp

- Coi parse thành công là biểu thức đã hợp lệ.
- Chỉ kiểm tra kiểu ở runtime dù có thể phát hiện trước.
- Dùng reflection để expose mọi field.
- Không phân biệt unknown field với forbidden field.
- Cho phép conversion ngầm mất precision hoặc đổi unit.
- Bỏ qua nullability và missing semantics.
- Chỉ kiểm tra từng node mà bỏ qua context của clause.
- Để aggregate xuất hiện ở vị trí không hợp lệ.
- Dùng exception nội bộ thay structured diagnostic cho lỗi người dùng.
- Dừng ở lỗi đầu tiên dù các lỗi độc lập có thể tích lũy.
- Tạo lỗi dây chuyền từ một node đã có kiểu Error.
- Cho execute dù backend thiếu implementation của operator.
- Không kiểm tra resource budget và capability.
- Cache typed plan mà không xét schema/registry version.
- Để execution bắt đầu trước khi compile errors được xử lý.

## 32. Checklist trước khi thực thi một DSL expression

Trước khi tạo execution plan hoặc gọi backend, hãy xác nhận:

1. Source đã parse thành AST hợp lệ chưa?
2. Tất cả tên field, variable, alias và function đã được resolve chưa?
3. Scope và shadowing có hợp lệ không?
4. Operator/function có đúng arity và kiểu operand không?
5. Conversion có an toàn và được công bố không?
6. Nullability, missing và unit semantics có rõ không?
7. Constraint literal, range và cross-field đã được kiểm tra chưa?
8. Expression có nằm đúng context như WHERE, HAVING, projection hoặc ORDER BY không?
9. Backend có hỗ trợ chính xác mọi node không?
10. Field/function có nằm trong capability và authorization policy không?
11. AST có nằm trong resource budget không?
12. Diagnostic có source span và error code ổn định không?
13. Compile artifact có khớp schema/language/extension version hiện tại không?
14. Runtime parameters đã được bind và validate chưa?
15. Các điều kiện phụ thuộc dữ liệu có được kiểm tra trong transaction phù hợp không?

Kiểm tra kiểu, ràng buộc và lỗi ngữ nghĩa trước thực thi giúp DSL chuyển từ một chuỗi cú pháp thành một specification có thể tin cậy. Parser xác nhận cấu trúc; name resolution xác định symbol; type checker xác nhận operand và kết quả; semantic validator kiểm tra context, domain constraints, capability và policy; planner chuẩn bị cách thực thi. Khi các giai đoạn này tách biệt và có diagnostic rõ, engine có thể từ chối biểu thức sai trước khi tạo side effect, đồng thời giữ lại những kiểm tra runtime cần thiết cho dữ liệu và trạng thái chỉ biết khi chạy.
