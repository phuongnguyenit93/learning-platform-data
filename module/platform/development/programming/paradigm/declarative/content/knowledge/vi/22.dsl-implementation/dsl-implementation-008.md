# Mô hình hóa toán tử bằng record và sealed interface trong Java

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vai trò của toán tử trong AST của một DSL.
- Phân biệt operator, expression và AST node.
- Dùng sealed interface để giới hạn tập node và nhóm toán tử.
- Dùng record để biểu diễn literal, field reference, unary expression và binary expression.
- Mô hình hóa arity, kiểu toán hạng và kiểu kết quả.
- Xây dựng AST có cấu trúc rõ ràng và bảo vệ invariant.
- Viết semantic type checker để từ chối biểu thức sai trước execution.
- Tách parser, AST, type checker và evaluator.
- Hiểu cách mở rộng operator, diagnostics và kiểm thử.

## 1. Vì sao cần mô hình hóa toán tử?

Một DSL thường cho phép kết hợp giá trị, field, điều kiện và phép tính để mô tả quy tắc của miền.

Ví dụ:

~~~text
total >= 1000 AND status == "PAID"
~~~

Biểu thức này có hai field, hai literal, hai phép so sánh và một phép logic. Nếu parser chỉ giữ toàn bộ biểu thức dưới dạng chuỗi, các thành phần phía sau phải tự phân tích lại để hiểu người dùng muốn làm gì.

Thay vào đó, parser có thể chuyển biểu thức thành cấu trúc:

~~~text
BinaryExpr(AND)
├── BinaryExpr(GREATER_THAN_OR_EQUAL)
│   ├── FieldExpr("total")
│   └── LiteralExpr(Number(1000))
└── BinaryExpr(EQUALS)
    ├── FieldExpr("status")
    └── LiteralExpr(Text("PAID"))
~~~

Đây là Abstract Syntax Tree (AST). Mỗi node thể hiện một khái niệm cú pháp với cấu trúc xác định. Semantic checker có thể kiểm tra kiểu, còn evaluator có thể thực thi mà không cần phân tích lại chuỗi.

## 2. Operator, expression và AST node

- **Operator** mô tả phép toán, ví dụ AND, ADD, EQUALS hoặc NEGATE.
- **Expression** là biểu thức có thể được đánh giá thành một giá trị.
- **AST node** là cấu trúc biểu diễn một phần của biểu thức hoặc chương trình.

Với biểu thức:

~~~text
price + tax
~~~

ADD là operator. price và tax là field expression. Toàn bộ phép cộng là một binary expression node.

Một AST có thể có các dạng:

~~~text
Expression
   |
   +--> Literal
   |
   +--> Field reference
   |
   +--> Unary expression
   |       |
   |       +--> Operator + operand
   |
   +--> Binary expression
           |
           +--> Operator + left + right
~~~

Arity là số toán hạng của operator:

| Loại | Ví dụ | Arity |
|---|---|---:|
| Unary | NOT active | 1 |
| Unary | -amount | 1 |
| Binary | price + tax | 2 |
| Binary | total >= limit | 2 |
| N-ary | COALESCE(a, b, c) | 3 hoặc nhiều hơn |

Nếu DSL chỉ hỗ trợ unary và binary operator, có thể mô hình hóa hai loại node riêng. Function hoặc phép toán nhiều đối số nên có node riêng thay vì ép vào binary node.

## 3. Record và sealed interface

Record phù hợp với node dữ liệu có thành phần xác định. Sealed interface giới hạn các kiểu được phép triển khai interface.

Các snippet giả định đã import `java.util.Objects`, `java.util.List`, `java.util.Map` và `java.math.BigDecimal`.

~~~java
sealed interface Expr
    permits LiteralExpr, FieldExpr, UnaryExpr, BinaryExpr, FunctionCallExpr {
}

record LiteralExpr(LiteralValue value) implements Expr {
    LiteralExpr {
        Objects.requireNonNull(value, "value");
    }
}

record FieldExpr(String name) implements Expr {
    FieldExpr {
        Objects.requireNonNull(name, "name");
        if (name.isBlank()) {
            throw new IllegalArgumentException("Field name is required");
        }
    }
}

record UnaryExpr(UnaryOperator operator, Expr operand) implements Expr {
    UnaryExpr {
        Objects.requireNonNull(operator, "operator");
        Objects.requireNonNull(operand, "operand");
    }
}

record BinaryExpr(
    BinaryOperator operator,
    Expr left,
    Expr right
) implements Expr {
    BinaryExpr {
        Objects.requireNonNull(operator, "operator");
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
    }
}
~~~

Các khai báo trên là package-private để có thể minh họa cùng một file. Trong dự án thực tế, có thể tách public type thành các file riêng.

### 3.1. Record biểu diễn dữ liệu cấu trúc

Record thể hiện rõ các thành phần bắt buộc của node. Compiler tạo accessor, equals, hashCode và toString dựa trên record component.

Ví dụ BinaryExpr luôn có operator, left và right. Người đọc không phải đoán ý nghĩa phần tử trong một list hoặc số lượng operand được lưu.

Equality theo giá trị hữu ích cho AST tests, so sánh kết quả parser, cache và chuẩn hóa biểu thức.

### 3.2. Sealed interface giới hạn tập biến thể

Chỉ các kiểu được liệt kê mới có thể triển khai trực tiếp Expr, theo quy tắc package/module của Java. Khi thêm node mới, phải cập nhật permits và các thành phần xử lý AST liên quan.

Sealed không tự kiểm tra nội dung node. FieldExpr vẫn có thể chứa tên rỗng nếu constructor không bảo vệ invariant.

### 3.3. Phiên bản Java

- Record là tính năng chính thức từ Java 16.
- Sealed classes và sealed interfaces là tính năng chính thức từ Java 17.
- Pattern matching for switch được hoàn tất ở Java 21.

Các ví dụ dưới đây dùng record, sealed interface, enum và instanceof pattern matching, không yêu cầu preview feature.

## 4. Mô hình hóa operator theo arity

Có thể chia operator thành hai nhóm:

~~~java
sealed interface Operator
    permits UnaryOperator, BinaryOperator {
}

enum UnaryOperator implements Operator {
    NOT,
    NEGATE
}

enum BinaryOperator implements Operator {
    AND,
    OR,
    EQUALS,
    NOT_EQUALS,
    GREATER_THAN,
    GREATER_THAN_OR_EQUAL,
    LESS_THAN,
    LESS_THAN_OR_EQUAL,
    ADD,
    SUBTRACT,
    MULTIPLY,
    DIVIDE
}
~~~

UnaryOperator chỉ được dùng trong node có một operand. BinaryOperator chỉ được dùng trong node có left và right.

~~~java
record UnaryExpr(
    UnaryOperator operator,
    Expr operand
) implements Expr {
}

record BinaryExpr(
    BinaryOperator operator,
    Expr left,
    Expr right
) implements Expr {
}
~~~

Cấu trúc này loại bỏ một số trạng thái sai ngay ở tầng kiểu: không thể truyền AND vào UnaryExpr hoặc NOT vào BinaryExpr nếu không cố tình lách abstraction.

### 4.1. So sánh với enum chung

Một enum chung có thể ngắn hơn:

~~~java
enum Operator {
    NOT, NEGATE, AND, OR, EQUALS, ADD
}
~~~

Nhưng BinaryExpr vẫn có thể nhận NOT nếu không kiểm tra arity. Khi đó lỗi chỉ xuất hiện lúc chạy.

Enum chung có thể phù hợp với DSL rất nhỏ hoặc hệ thống đăng ký operator động. Nếu muốn compiler hỗ trợ phân biệt arity, tách UnaryOperator và BinaryOperator rõ hơn.

### 4.2. Toán tử nhiều đối số

Không phải mọi phép gọi đều là unary hoặc binary. Một function như COALESCE có thể nhận nhiều đối số. Có thể mô hình hóa riêng:

~~~java
record FunctionCallExpr(
    String name,
    List<Expr> arguments
) implements Expr {
    FunctionCallExpr {
        Objects.requireNonNull(name, "name");
        if (name.isBlank()) {
            throw new IllegalArgumentException("Function name is required");
        }
        arguments = List.copyOf(arguments);
    }
}
~~~

FunctionCallExpr đã được liệt kê trong permits của Expr ở phần khai báo ban đầu. List.copyOf ngăn caller sửa danh sách argument thông qua reference được giữ trong record.

## 5. Literal có kiểu

Không nên lưu mọi literal dưới dạng Object nếu DSL chỉ hỗ trợ một tập kiểu đã biết.

~~~java
sealed interface LiteralValue
    permits NumberLiteral, TextLiteral, BooleanLiteral {
}

record NumberLiteral(BigDecimal value) implements LiteralValue {
    NumberLiteral {
        Objects.requireNonNull(value, "value");
    }
}

record TextLiteral(String value) implements LiteralValue {
    TextLiteral {
        Objects.requireNonNull(value, "value");
    }
}

record BooleanLiteral(boolean value) implements LiteralValue {
}
~~~

Các kiểu cụ thể thể hiện rõ dữ liệu: NumberLiteral chứa BigDecimal, TextLiteral chứa String và BooleanLiteral chứa boolean.

Record chỉ bất biến nông. Component là final nhưng object được tham chiếu vẫn có thể mutable. Với collection hoặc map, nên defensive copy như ví dụ FunctionCallExpr.

Với BigDecimal, compareTo thường phù hợp để so sánh giá trị số vì equals còn xét scale. Semantics của số cần được định nghĩa riêng thay vì dựa hoàn toàn vào equals của record.

## 6. Tạo AST cho một biểu thức

Giả sử DSL cần diễn đạt:

~~~text
total >= 1000 AND status == "PAID"
~~~

Có thể tạo AST:

~~~java
Expr expression = new BinaryExpr(
    BinaryOperator.AND,
    new BinaryExpr(
        BinaryOperator.GREATER_THAN_OR_EQUAL,
        new FieldExpr("total"),
        new LiteralExpr(
            new NumberLiteral(new BigDecimal("1000"))
        )
    ),
    new BinaryExpr(
        BinaryOperator.EQUALS,
        new FieldExpr("status"),
        new LiteralExpr(new TextLiteral("PAID"))
    )
);
~~~

AND là root node, hai nhánh là hai phép so sánh. Cấu trúc này thể hiện precedence và grouping mà không cần giữ dấu ngoặc trong AST.

AST chỉ mô tả biểu thức. Nó chưa chứng minh field tồn tại, kiểu tương thích, người dùng có quyền đọc field hoặc dữ liệu runtime có đầy đủ.

## 7. Gắn kiểu cho field và expression

Một DSL truy vấn cần biết kiểu của field:

~~~text
id       : TEXT
total    : NUMBER
status   : TEXT
paid     : BOOLEAN
~~~

Có thể định nghĩa:

~~~java
enum ValueType {
    NUMBER,
    TEXT,
    BOOLEAN
}

Map<String, ValueType> orderFields = Map.of(
    "id", ValueType.TEXT,
    "total", ValueType.NUMBER,
    "status", ValueType.TEXT,
    "paid", ValueType.BOOLEAN
);
~~~

Đây là symbol table. Type checker tra cứu FieldExpr để xác định field có tồn tại và có kiểu nào.

Không nên suy kiểu từ tên field hoặc từ bản ghi đầu tiên trong dữ liệu. Kiểu phải đến từ schema hoặc symbol table có thẩm quyền, nếu không cùng biểu thức có thể được hiểu khác nhau giữa các bản ghi.

### 7.1. Chữ ký kiểu của operator

| Operator | Kiểu toán hạng | Kiểu kết quả |
|---|---|---|
| NOT | BOOLEAN | BOOLEAN |
| NEGATE | NUMBER | NUMBER |
| AND, OR | BOOLEAN, BOOLEAN | BOOLEAN |
| EQUALS, NOT_EQUALS | Hai kiểu tương thích | BOOLEAN |
| GREATER_THAN và biến thể | NUMBER, NUMBER | BOOLEAN |
| ADD, SUBTRACT | NUMBER, NUMBER | NUMBER |
| MULTIPLY, DIVIDE | NUMBER, NUMBER | NUMBER |

Đây là semantics của DSL ví dụ. DSL khác có thể hỗ trợ so sánh chuỗi, ngày tháng, Money hoặc operator theo miền.

Parser chỉ nhận diện cú pháp và tạo AST. Type checker xác minh toán hạng có phù hợp với operator không.

Ví dụ status + 10 có thể hợp lệ về grammar nhưng phải bị type checker từ chối nếu status là TEXT và 10 là NUMBER.

## 8. Type checker cho AST

Type checker đi qua cây và suy ra kiểu kết quả của từng expression. Ví dụ rút gọn:

~~~java
final class TypeChecker {
    private final Map<String, ValueType> fields;

    TypeChecker(Map<String, ValueType> fields) {
        this.fields = Map.copyOf(fields);
    }

    ValueType check(Expr expression) {
        if (expression instanceof LiteralExpr literal) {
            return typeOf(literal.value());
        }

        if (expression instanceof FieldExpr field) {
            ValueType type = fields.get(field.name());
            if (type == null) {
                throw new IllegalArgumentException(
                    "Unknown field: " + field.name()
                );
            }
            return type;
        }

        if (expression instanceof UnaryExpr unary) {
            ValueType operandType = check(unary.operand());

            return switch (unary.operator()) {
                case NOT -> {
                    require(operandType, ValueType.BOOLEAN, "NOT");
                    yield ValueType.BOOLEAN;
                }
                case NEGATE -> {
                    require(operandType, ValueType.NUMBER, "NEGATE");
                    yield ValueType.NUMBER;
                }
            };
        }

        if (expression instanceof BinaryExpr binary) {
            ValueType left = check(binary.left());
            ValueType right = check(binary.right());

            return checkBinary(binary.operator(), left, right);
        }

        throw new IllegalStateException(
            "Unsupported expression: " + expression.getClass()
        );
    }

    private static ValueType typeOf(LiteralValue value) {
        if (value instanceof NumberLiteral) return ValueType.NUMBER;
        if (value instanceof TextLiteral) return ValueType.TEXT;
        if (value instanceof BooleanLiteral) return ValueType.BOOLEAN;
        throw new IllegalStateException("Unsupported literal");
    }

    private static ValueType checkBinary(
            BinaryOperator operator,
            ValueType left,
            ValueType right) {

        return switch (operator) {
            case AND, OR -> {
                require(left, ValueType.BOOLEAN, operator.name());
                require(right, ValueType.BOOLEAN, operator.name());
                yield ValueType.BOOLEAN;
            }
            case ADD, SUBTRACT, MULTIPLY, DIVIDE -> {
                require(left, ValueType.NUMBER, operator.name());
                require(right, ValueType.NUMBER, operator.name());
                yield ValueType.NUMBER;
            }
            case GREATER_THAN, GREATER_THAN_OR_EQUAL,
                 LESS_THAN, LESS_THAN_OR_EQUAL -> {
                require(left, ValueType.NUMBER, operator.name());
                require(right, ValueType.NUMBER, operator.name());
                yield ValueType.BOOLEAN;
            }
            case EQUALS, NOT_EQUALS -> {
                if (left != right) {
                    throw new IllegalArgumentException(
                        "Incompatible equality operands: " + left + " and " + right
                    );
                }
                yield ValueType.BOOLEAN;
            }
        };
    }

    private static void require(
            ValueType actual,
            ValueType expected,
            String operator) {
        if (actual != expected) {
            throw new IllegalArgumentException(
                operator + " requires " + expected + " but received " + actual
            );
        }
    }
}
~~~

Đây là checker tối giản cho tập kiểu và operator của ví dụ. Trong hệ thống thực tế, nên trả về diagnostic có mã lỗi và source location thay vì chỉ ném IllegalArgumentException.

### 8.1. Kiểm tra từ dưới lên

Type checker xử lý node con trước, sau đó xác định kiểu node cha:

~~~text
BinaryExpr(AND)
    |
    +--> check left  -> BOOLEAN
    |
    +--> check right -> BOOLEAN
    |
    v
AND accepts BOOLEAN + BOOLEAN
    |
    v
Result type = BOOLEAN
~~~

Nếu một nhánh trả về NUMBER, checker từ chối toàn bộ biểu thức trước execution.

### 8.2. Typed AST

Một thiết kế khác là chuyển AST chưa kiểm tra thành typed AST:

~~~text
Parsed AST
    |
    v
Type checker
    |
    v
Typed AST
    |
    v
Evaluator
~~~

Typed AST có thể lưu kiểu kết quả trên mỗi node hoặc dùng kiểu node riêng để thể hiện biểu thức đã được kiểm tra. Evaluator chỉ nhận biểu thức đã qua semantic validation.

## 9. Parser tạo unary và binary node

Parser nhận biết operator theo vị trí:

- Prefix operator đứng trước operand, ví dụ NOT active hoặc -amount.
- Infix operator nằm giữa hai operand, ví dụ total >= limit.

Grammar rút gọn:

~~~text
expression  ::= orExpression
orExpression ::= andExpression ("OR" andExpression)*
andExpression ::= comparison ("AND" comparison)*
comparison ::= additive (compareOperator additive)?
additive ::= multiplicative (("+" | "-") multiplicative)*
multiplicative ::= unary (("*" | "/") unary)*
unary ::= ("NOT" | "-") unary | primary
primary ::= identifier | number | string | boolean | "(" expression ")"
~~~

Grammar xác định precedence theo tầng: unary, nhân/chia, cộng/trừ, so sánh, AND rồi OR.

Parser có thể dùng recursive descent hoặc Pratt parser để xây AST.

### 9.1. Token và node

Token stream cho biểu thức ví dụ:

~~~text
IDENT(total)
GREATER_THAN_OR_EQUAL
NUMBER(1000)
AND
IDENT(status)
EQUALS
STRING("PAID")
EOF
~~~

Parser tạo FieldExpr cho identifier, LiteralExpr cho literal và BinaryExpr để kết hợp theo precedence, associativity.

### 9.2. Parentheses thay đổi AST

~~~text
a OR b AND c
(a OR b) AND c
~~~

Nếu AND có precedence cao hơn OR, biểu thức thứ nhất có root OR và nhánh phải AND. Biểu thức thứ hai có root AND và nhánh trái OR.

Không nên đánh giá biểu thức bằng cách duyệt token từ trái sang phải mà bỏ qua precedence. AST phải phản ánh đúng grammar.

## 10. Interpreter đánh giá AST

Sau khi AST được parse và type-check, interpreter duyệt cây để tính kết quả.

Với Boolean operator, cần quy định short-circuit:

- AND: nếu vế trái false thì không cần đánh giá vế phải.
- OR: nếu vế trái true thì không cần đánh giá vế phải.

~~~java
boolean evaluateAnd(
        Expr left,
        Expr right,
        Map<String, LiteralValue> row) {

    boolean leftValue = asBoolean(evaluate(left, row));

    if (!leftValue) {
        return false;
    }

    return asBoolean(evaluate(right, row));
}
~~~

Short-circuit có thể tránh truy cập dữ liệu không cần thiết. Nhưng nếu expression có side effect, việc bỏ qua vế phải ảnh hưởng hành vi. Query và policy DSL thường nên dùng expression thuần.

### 10.1. Operator semantics phải nhất quán

ADD có thể có nghĩa khác nhau:

- NUMBER + NUMBER.
- TEXT + TEXT.
- DATE + DURATION.
- MONEY + MONEY cùng currency.

Type checker và evaluator phải dùng cùng một bảng semantics. Không nên để runtime tự đoán kiểu phép cộng.

### 10.2. Lỗi runtime

Type checker có thể xác minh hai toán hạng đều là NUMBER, nhưng chưa chắc biết giá trị cụ thể. DIVIDE vẫn cần xử lý chia cho 0. Kiểu số nguyên có thể overflow; BigDecimal cần MathContext và rounding mode rõ ràng.

Static validation không thay thế runtime check cho các điều kiện phụ thuộc giá trị.

## 11. Visitor pattern để xử lý AST

Một AST thường cần nhiều phép xử lý:

- Type checking.
- Evaluation.
- Pretty printing.
- SQL translation.
- Constant folding.
- Authorization analysis.
- Thu thập field reference.

Có thể dùng Visitor pattern:

~~~java
interface ExprVisitor<R> {
    R visitLiteral(LiteralExpr expression);
    R visitField(FieldExpr expression);
    R visitUnary(UnaryExpr expression);
    R visitBinary(BinaryExpr expression);
}
~~~

Mỗi node triển khai accept và gọi method tương ứng.

Ưu điểm:

- Tách cấu trúc AST khỏi từng thuật toán.
- Có thể thêm visitor mới mà không sửa mọi node.
- Mỗi loại node có điểm xử lý rõ.

Trade-off là khi thêm node mới, visitor phải được cập nhật. Với AST nhỏ, instanceof chain hoặc pattern switch có thể đơn giản hơn.

### 11.1. Exhaustive handling

Sealed hierarchy giúp xác định tập node cần xử lý. Khi thêm FunctionCallExpr, các visitor và checker cần được cập nhật.

Java 21 hỗ trợ pattern matching for switch để duyệt sealed hierarchy gọn hơn. Với Java 17, có thể dùng instanceof chain hoặc Visitor.

Tránh default branch rộng chỉ để bỏ qua node mới, vì nó có thể làm biểu thức không được xử lý mà không có lỗi rõ ràng.

## 12. Operator metadata

Khi số operator tăng, parser, pretty printer và evaluator cần dùng cùng metadata:

- Arity.
- Precedence.
- Associativity.
- Operand types.
- Result type.
- Short-circuit.
- Khả năng constant-fold.
- Khả năng dịch sang SQL.

Có thể bổ sung precedence và associativity vào enum BinaryOperator đã khai báo ở phần trước. Đoạn dưới đây là phiên bản thay thế có metadata; trong mã thật, hãy mở rộng enum hiện có thay vì khai báo thêm một enum cùng tên:

~~~java
enum BinaryOperator {
    OR(1, Associativity.LEFT),
    AND(2, Associativity.LEFT),
    EQUALS(3, Associativity.LEFT),
    GREATER_THAN(3, Associativity.LEFT),
    ADD(4, Associativity.LEFT),
    MULTIPLY(5, Associativity.LEFT);

    private final int precedence;
    private final Associativity associativity;

    BinaryOperator(
            int precedence,
            Associativity associativity) {
        this.precedence = precedence;
        this.associativity = associativity;
    }

    int precedence() {
        return precedence;
    }

    Associativity associativity() {
        return associativity;
    }
}

enum Associativity {
    LEFT,
    RIGHT
}
~~~

Đây là phần minh họa metadata; trong code đầy đủ, enum có thể kết hợp thêm chữ ký kiểu hoặc tham chiếu OperatorSpec.

Không nên nhồi toàn bộ evaluator vào enum nếu logic phức tạp. Enum phù hợp với metadata ổn định; chiến lược thực thi có thể nằm trong visitor hoặc engine riêng.

### 12.1. Precedence và associativity

Precedence quyết định operator nào kết hợp trước. Associativity quyết định cách nhóm operator cùng precedence.

Phép trừ thường kết hợp trái:

~~~text
a - b - c
~~~

được hiểu là:

~~~text
(a - b) - c
~~~

Không phải:

~~~text
a - (b - c)
~~~

DSL phải công bố rõ các quy tắc này.

## 13. Tối ưu AST

Sau semantic validation, engine có thể áp dụng tối ưu an toàn.

### 13.1. Constant folding

~~~text
(10 + 5) * 2
~~~

có thể được rút gọn thành:

~~~text
30
~~~

### 13.2. Boolean simplification

~~~text
true AND x  -> x
false AND x -> false
true OR x   -> true
false OR x  -> x
~~~

Các luật phải tôn trọng semantics. Nếu expression có side effect hoặc lỗi có thể quan sát, bỏ qua một nhánh có thể làm thay đổi hành vi.

### 13.3. Tối ưu có điều kiện

Biểu thức x == x không phải lúc nào cũng true nếu kiểu số có NaN hoặc việc đọc x có thể thay đổi. Null, error và precision cũng ảnh hưởng phép biến đổi.

Chỉ áp dụng optimization khi semantics được định nghĩa rõ và phép biến đổi bảo toàn kết quả cùng hành vi quan sát được.

## 14. Dịch AST sang SQL

Một query DSL có thể dịch AST sang SQL:

~~~sql
SELECT id, total, status
FROM orders
WHERE total >= ?
  AND status = ?;
~~~

Giá trị literal phải được bind parameter, không nối chuỗi trực tiếp. Tên bảng và cột phải được resolve qua schema allowlist vì parameter binding không áp dụng trực tiếp cho identifier.

Translator cần xử lý:

- Mapping field sang column.
- Mapping type và operator.
- Null semantics.
- Identifier quoting theo database.
- Parameter ordering.
- Function được hỗ trợ.
- Operator không có tương đương backend.

Nếu backend không hỗ trợ một operator, translator phải báo lỗi hoặc chọn backend khác. Không nên âm thầm dịch sang biểu thức có semantics khác.

## 15. Diagnostics gắn với AST

Thông báo lỗi nên trỏ tới vị trí trong source:

~~~text
policy.dsl:8:17
TYPE_MISMATCH: operator AND requires BOOLEAN operands
left operand has type NUMBER
~~~

Parser có thể lưu source span cho mỗi node:

~~~java
record SourceSpan(
    int startOffset,
    int endOffset,
    int line,
    int column
) {
    SourceSpan {
        if (startOffset < 0 || endOffset < startOffset) {
            throw new IllegalArgumentException("Invalid source span");
        }
    }
}
~~~

Node có thể chứa SourceSpan hoặc được bọc trong structure mang vị trí nguồn. Type checker phát hiện lỗi ở node nào thì diagnostic tham chiếu source span của node đó.

| Giai đoạn | Ví dụ lỗi |
|---|---|
| Lexing | Ký tự không hợp lệ |
| Parsing | Thiếu operand hoặc dấu ngoặc |
| Name resolution | Field không tồn tại |
| Type checking | AND nhận NUMBER |
| Domain validation | Money khác currency |
| Authorization | Field không được phép đọc |
| Runtime | Chia cho 0 hoặc dữ liệu thiếu |

## 16. Mở rộng operator và sealed hierarchy

### 16.1. Thêm operator cùng nhóm

Khi thêm MODULO vào BinaryOperator, cần cập nhật:

- Parser mapping token %.
- Precedence và associativity.
- Type checker.
- Interpreter.
- SQL translator.
- Pretty printer.
- Tests.

Nếu switch expression không xử lý enum constant mới, compiler có thể báo thiếu case khi switch exhaustive.

### 16.2. Thêm loại expression mới

Một conditional expression có ba thành phần:

~~~java
record ConditionalExpr(
    Expr condition,
    Expr whenTrue,
    Expr whenFalse
) implements Expr {
}
~~~

Đây là một loại expression riêng, không nhất thiết phải ép thành BinaryOperator. Khi thêm node, cập nhật permits của Expr, parser, type checker, evaluator và visitor.

### 16.3. Sealed hierarchy và plugin

Sealed interface giới hạn subtype trực tiếp. Nếu plugin bên ngoài cần thêm expression type lúc runtime, sealed hierarchy có thể không phù hợp tại extension point.

Có thể giữ AST core sealed và cho plugin đăng ký function/operator trong registry. Một lựa chọn khác là dùng extension node có identifier và payload rõ ràng, sau đó validate trước execution.

## 17. An toàn khi đánh giá biểu thức

AST có kiểu không tự động làm expression an toàn. Cần kiểm soát:

- Field được phép truy cập.
- Function được phép gọi.
- Số node và độ sâu tối đa.
- Thời gian đánh giá.
- Kích thước collection và kết quả.
- Quyền truy cập dữ liệu theo tenant hoặc user.
- Side effect được phép.

Với policy/query DSL, nên ưu tiên expression thuần và allowlist field/function. Không chuyển source DSL thành Java code hoặc shell command tùy ý rồi thực thi.

### 17.1. Null semantics

Cần định nghĩa:

- EQUALS với null trả Boolean hay Unknown?
- AND/OR có dùng logic ba giá trị không?
- Field không tồn tại khác field có giá trị null thế nào?
- Null trong SQL có semantics giống evaluator không?

Nếu DSL dịch sang SQL, cần bảo đảm semantics của AST tương thích với SQL hoặc công bố khác biệt.

### 17.2. Numeric semantics

Cần quy định:

- Dùng integer, BigDecimal hay floating point?
- Có implicit conversion không?
- Overflow xử lý thế nào?
- Chia không hết có rounding ra sao?
- Decimal khác scale so sánh thế nào?
- Money khác currency có được cộng không?

Nếu không định nghĩa, cùng biểu thức có thể cho kết quả khác giữa interpreter và SQL backend.

## 18. Kiểm thử mô hình operator

### 18.1. AST construction tests

Kiểm tra operator và operands, null component, field name rỗng, defensive copy của collection và equality theo cấu trúc.

### 18.2. Parser tests

Kiểm tra token mapping, unary/binary position, precedence, associativity, parentheses, string escaping và số thập phân.

### 18.3. Type checker tests

Hợp lệ:

- NUMBER + NUMBER.
- BOOLEAN AND BOOLEAN.
- TEXT == TEXT.
- NUMBER >= NUMBER.

Không hợp lệ:

- NUMBER AND BOOLEAN.
- TEXT - NUMBER.
- Field không tồn tại.
- EQUALS giữa kiểu không tương thích.
- Operator không được phép trong context.

### 18.4. Interpreter tests

Kiểm tra kết quả từng operator, short-circuit, chia cho 0, null semantics, numeric precision, field thiếu và diagnostic.

### 18.5. Differential tests

Nếu có interpreter và SQL translator, chạy cùng biểu thức trên cùng dữ liệu và so sánh kết quả. Đặc biệt chú ý null, decimal, string collation và timezone.

### 18.6. Property-based và fuzz tests

Sinh AST hoặc source text ngẫu nhiên để kiểm tra parser không crash, type checker từ chối node sai, evaluator tuân thủ resource limit, pretty printer rồi parse lại tạo AST tương đương và optimization bảo toàn kết quả.

## 19. Những hiểu lầm thường gặp

**"Record tự làm mọi component bất biến."** Không đúng. Record giữ tham chiếu component ở dạng final, nhưng object được tham chiếu có thể mutable. Cần defensive copy cho collection.

**"Sealed interface tự kiểm tra semantics."** Không đúng. Sealed giới hạn tập subtype; type checker vẫn phải kiểm tra kiểu toán hạng và quy tắc miền.

**"Operator là toàn bộ expression node."** Không đúng. Operator là phép toán; expression node còn chứa toán hạng và cấu trúc.

**"Một enum chung luôn đủ."** Không phải lúc nào cũng vậy. Nếu operator có arity khác nhau, kiểu node riêng giúp tránh cấu trúc sai.

**"AST đã parse là có thể thực thi."** Không đúng. Cần name resolution, type checking, domain validation và authorization phù hợp.

**"Compiler kiểm tra kiểu là đủ cho dữ liệu runtime."** Không đúng. Field value, null, chia cho 0 và trạng thái database vẫn cần kiểm tra lúc chạy.

**"Thêm enum constant chỉ cần sửa enum."** Không đúng. Parser, checker, evaluator, translator, formatter và tests có thể đều cần cập nhật.

**"Sealed hierarchy phù hợp với mọi plugin."** Không đúng. Sealed giới hạn subtype; extension động có thể cần registry hoặc abstraction khác.

**"Tối ưu AST luôn giữ nguyên kết quả."** Không đúng nếu null, side effect, lỗi hoặc numeric semantics chưa được định nghĩa rõ.

**"Dịch AST sang SQL bằng cách nối chuỗi là đủ."** Không an toàn. Phải bind literal parameter và kiểm tra identifier qua schema allowlist.

## 20. Quy trình triển khai operator

Khi thêm operator mới, hãy thực hiện:

1. Xác định ý nghĩa miền.
2. Xác định arity.
3. Định nghĩa chữ ký kiểu và kiểu kết quả.
4. Định nghĩa null, overflow, short-circuit và lỗi runtime.
5. Cập nhật AST node và invariant.
6. Cập nhật sealed permits hoặc enum.
7. Cập nhật parser, token, precedence và associativity.
8. Cập nhật semantic checker.
9. Cập nhật evaluator hoặc translator.
10. Cập nhật diagnostics và source span.
11. Cập nhật security policy và resource limit.
12. Viết test AST, parser, checker, execution và backend.
13. Kiểm tra biểu thức cũ có giữ nguyên semantics không.
14. Tài liệu hóa ví dụ và giới hạn.

## Kết luận

Record và sealed interface cung cấp nền tảng phù hợp để mô hình hóa AST của DSL trong Java. Record thể hiện dữ liệu của từng node; sealed interface giới hạn các loại expression và operator được phép. Khi tách UnaryOperator và BinaryOperator, arity được thể hiện trong kiểu node thay vì chỉ kiểm tra số lượng phần tử lúc chạy.

Cấu trúc kiểu mới chỉ bảo vệ hình dạng AST. Parser vẫn cần tạo đúng cây theo grammar; semantic checker phải xác minh field, kiểu toán hạng và invariant; evaluator hoặc translator phải thực hiện đúng semantics. Null, numeric precision, side effect, quyền truy cập và resource limit cần được định nghĩa rõ trước khi cho biểu thức chạy.

Khi thêm operator, hãy cập nhật toàn bộ đường đi từ token đến AST, type checking, execution và tests. Một mô hình operator tốt làm cho DSL dễ mở rộng nhưng vẫn giữ cấu trúc hợp lệ, lỗi có thể chẩn đoán và hành vi có thể dự đoán.
