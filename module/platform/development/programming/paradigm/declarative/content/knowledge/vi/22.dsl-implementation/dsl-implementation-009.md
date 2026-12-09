# Duyệt biểu thức bằng pattern matching hoặc Visitor

Một DSL khai báo thường biểu diễn ý định thành cây biểu thức (Abstract Syntax Tree - AST). Ví dụ, điều kiện lọc đơn hàng có thể được mô tả bằng các node so sánh và kết hợp logic:

~~~text
AND
├── EqualTo(status, "PAID")
└── GreaterThan(total, 1000)
~~~

Sau khi có AST, hệ thống cần thực hiện nhiều công việc: kiểm tra field và kiểu dữ liệu, in biểu thức để debug, đánh giá điều kiện, tối ưu cây, biên dịch sang SQL hoặc tạo execution plan. Những công việc này đều cần duyệt qua các node. Hai kỹ thuật phổ biến trong Java là **pattern matching** và **Visitor pattern**.

Pattern matching cho phép phân nhánh theo kiểu và cấu trúc node ngay tại nơi xử lý. Visitor dùng double dispatch: node nhận visitor và gọi đúng phương thức tương ứng với kiểu node. Cả hai giúp tổ chức phép duyệt, nhưng lựa chọn phù hợp phụ thuộc vào mức độ ổn định của tập node, số phép xử lý và yêu cầu mở rộng DSL.

## 1. AST là cấu trúc dữ liệu của DSL

AST biểu diễn ý nghĩa của biểu thức, không chỉ lưu chuỗi ký tự mà người dùng đã nhập. Một cây điều kiện có thể chứa:

- Literal: giá trị như chuỗi, số hoặc boolean.
- Field reference: tham chiếu đến một trường dữ liệu.
- Comparison: phép so sánh hai biểu thức.
- Logical operator: AND, OR và NOT.
- Null check: kiểm tra giá trị null.
- Function hoặc operation: phép tính được DSL cho phép.

Ví dụ:

~~~java
Expr condition = new And(List.of(
    new EqualTo(
        new FieldRef("status"),
        new Literal("PAID")
    ),
    new GreaterThan(
        new FieldRef("total"),
        new Literal(1000)
    )
));
~~~

Đây là một đặc tả dữ liệu. Nó chưa chạy truy vấn, chưa đọc database và chưa tạo side effect. Engine có thể dùng cùng một AST để validate, pretty-print, compile hoặc đánh giá.

Một AST nên có cấu trúc rõ, node bất biến và constructor kiểm tra các bất biến cục bộ. Metadata như kiểu của field, quyền truy cập và mapping sang cột vật lý thường được kiểm tra ở bước semantic validation trước khi compile.

## 2. Khai báo node bằng sealed interface và record

Trong Java 17 trở lên, sealed interface cho phép giới hạn các kiểu node được phép triển khai. Record phù hợp với node dữ liệu bất biến:

~~~java
public sealed interface Expr
    permits Literal, FieldRef, EqualTo, GreaterThan,
            And, Or, Not, IsNull {
}

public record Literal(Object value) implements Expr {
    public Literal {
        Objects.requireNonNull(value);
    }
}

public record FieldRef(String name) implements Expr {
    public FieldRef {
        Objects.requireNonNull(name);
        if (name.isBlank()) {
            throw new IllegalArgumentException("Blank field name");
        }
    }
}

public record EqualTo(Expr left, Expr right) implements Expr {
    public EqualTo {
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
    }
}

public record GreaterThan(Expr left, Expr right) implements Expr {
    public GreaterThan {
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
    }
}

public record And(List<Expr> terms) implements Expr {
    public And {
        Objects.requireNonNull(terms);
        if (terms.isEmpty()) {
            throw new IllegalArgumentException("Empty AND");
        }
        terms = List.copyOf(terms);
    }
}

public record Or(List<Expr> terms) implements Expr {
    public Or {
        Objects.requireNonNull(terms);
        if (terms.isEmpty()) {
            throw new IllegalArgumentException("Empty OR");
        }
        terms = List.copyOf(terms);
    }
}

public record Not(Expr expression) implements Expr {
    public Not {
        Objects.requireNonNull(expression);
    }
}

public record IsNull(Expr expression) implements Expr {
    public IsNull {
        Objects.requireNonNull(expression);
    }
}
~~~

Ví dụ dùng Java 17+ vì sealed types và records đã là tính năng chính thức từ Java 17. Các ví dụ sau dùng import và helper đã được lược bớt để tập trung vào cách duyệt.

Literal từ chối null trong mô hình này. Null check được biểu diễn bằng node IsNull riêng, tránh nhầm phép so sánh thông thường với semantics NULL của SQL. Nếu DSL cần literal null như một giá trị dữ liệu, cần định nghĩa rõ semantics đó và cách compile tương ứng.

Các record top-level trong ví dụ được đặt ở các file Java riêng tương ứng với tên public type. Trong thư viện thật, kiểu Object của Literal nên được giới hạn ở các kiểu scalar bất biến mà DSL hỗ trợ, hoặc thay bằng một sealed value hierarchy; nếu nhận object mutable tùy ý, AST có thể thay đổi gián tiếp sau khi được tạo.

Sealed hierarchy giúp compiler biết tập node trực tiếp có thể xuất hiện. Đây là nền tảng hữu ích cho switch pattern matching có kiểm tra exhaustiveness.

## 3. Pattern matching là gì?

Pattern matching kiểm tra một giá trị có khớp với kiểu hoặc cấu trúc nhất định hay không, đồng thời bind biến có kiểu tương ứng. Trong Java, pattern matching cho instanceof được hoàn thiện trước; pattern matching cho switch được hoàn thiện trong Java 21.

Với AST, switch pattern matching cho phép viết một nhánh xử lý cho từng kiểu node:

~~~java
static String render(Expr expr) {
    return switch (expr) {
        case Literal literal ->
            renderLiteral(literal.value());
        case FieldRef field ->
            field.name();
        case EqualTo equal ->
            "(" + render(equal.left())
                + " = " + render(equal.right()) + ")";
        case GreaterThan greater ->
            "(" + render(greater.left())
                + " > " + render(greater.right()) + ")";
        case And and ->
            and.terms().stream()
                .map(DslRenderer::render)
                .collect(Collectors.joining(" AND ", "(", ")"));
        case Or or ->
            or.terms().stream()
                .map(DslRenderer::render)
                .collect(Collectors.joining(" OR ", "(", ")"));
        case Not not ->
            "(NOT " + render(not.expression()) + ")";
        case IsNull isNull ->
            "(" + render(isNull.expression()) + " IS NULL)";
    };
}
~~~

Đây là switch expression: mỗi nhánh trả về một giá trị String. Với sealed Expr và các nhánh bao phủ mọi subtype được phép, compiler có thể xác nhận switch là exhaustive. Khi thêm node mới vào permits, những switch expression chưa xử lý node đó sẽ cần được cập nhật trước khi biên dịch thành công.

Pattern matching cho switch là tính năng chính thức từ Java 21 (JEP 441). Ở các bản Java trước đó, tính năng từng xuất hiện dưới dạng preview; mã dùng preview cần đúng phiên bản JDK và cờ preview tương ứng. Với dự án hiện đại, hãy ghi rõ Java release mục tiêu thay vì sao chép cờ preview cũ.

## 4. Pattern matching giúp viết các phép xử lý riêng biệt

Một AST có thể được duyệt nhiều lần với mục đích khác nhau. Mỗi phép xử lý là một hàm độc lập:

- render: chuyển AST thành chuỗi dễ đọc.
- validate: kiểm tra cấu trúc và ngữ nghĩa.
- evaluate: tính kết quả trên context.
- compile: chuyển AST thành SQL hoặc biểu thức backend.
- normalize: tạo cây tương đương ở dạng chuẩn.
- collectFields: thu thập field được tham chiếu.

Pattern matching cho phép từng phép xử lý dùng switch riêng:

~~~java
static Set<String> collectFields(Expr expr) {
    return switch (expr) {
        case Literal ignored -> Set.of();
        case FieldRef field -> Set.of(field.name());
        case EqualTo equal -> union(
            collectFields(equal.left()),
            collectFields(equal.right())
        );
        case GreaterThan greater -> union(
            collectFields(greater.left()),
            collectFields(greater.right())
        );
        case And and -> and.terms().stream()
            .map(DslInspector::collectFields)
            .reduce(Set.of(), DslInspector::union);
        case Or or -> or.terms().stream()
            .map(DslInspector::collectFields)
            .reduce(Set.of(), DslInspector::union);
        case Not not -> collectFields(not.expression());
        case IsNull isNull -> collectFields(isNull.expression());
    };
}
~~~

Mỗi switch làm rõ hành vi của một phép xử lý. Điểm mạnh là code nằm ngay cạnh mục tiêu của nó, không cần một interface visitor riêng nếu số operation còn ít.

Tuy nhiên, nếu có nhiều phép xử lý, nhiều switch sẽ lặp lại cấu trúc phân nhánh. Khi thêm node, compiler giúp tìm switch expression thiếu nhánh, nhưng developer vẫn phải rà soát các switch statement, visitor tự viết hoặc các nơi dùng reflection không được compiler kiểm tra.

## 5. Visitor pattern và double dispatch

Visitor tách cấu trúc node khỏi các phép xử lý. Node cung cấp phương thức accept; visitor khai báo một phương thức cho mỗi loại node.

~~~java
public interface ExprVisitor<R> {
    R visitLiteral(Literal node);
    R visitFieldRef(FieldRef node);
    R visitEqualTo(EqualTo node);
    R visitGreaterThan(GreaterThan node);
    R visitAnd(And node);
    R visitOr(Or node);
    R visitNot(Not node);
    R visitIsNull(IsNull node);
}
~~~

Expr khai báo accept:

~~~java
public sealed interface Expr
    permits Literal, FieldRef, EqualTo, GreaterThan,
            And, Or, Not, IsNull {
    <R> R accept(ExprVisitor<R> visitor);
}
~~~

Mỗi node gọi phương thức tương ứng:

~~~java
public record Literal(Object value) implements Expr {
    public Literal {
        Objects.requireNonNull(value);
    }

    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitLiteral(this);
    }
}

public record FieldRef(String name) implements Expr {
    public FieldRef {
        Objects.requireNonNull(name);
    }

    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitFieldRef(this);
    }
}
~~~

Các node còn lại triển khai accept tương tự, gọi visitEqualTo, visitGreaterThan, visitAnd, visitOr, visitNot hoặc visitIsNull. Có thể đặt các phương thức này trong record hoặc dùng class riêng cho node.

Khi gọi:

~~~java
String text = expr.accept(new ExprRenderer());
~~~

ExprRenderer là implementation đầy đủ ở mục tiếp theo. Mọi implementation của ExprVisitor phải cung cấp đủ phương thức tương ứng với các node; ví dụ rút gọn chỉ nên dùng khi đang minh họa một phần interface.

Runtime dispatch xảy ra hai lần:

1. Java dispatch đến implementation accept() của kiểu node thực tế.
2. accept() gọi phương thức visit tương ứng trên visitor.

Đó là double dispatch. Visitor nhận được đúng kiểu node mà không cần tự kiểm tra chuỗi tên class hoặc ép kiểu thủ công.

## 6. Một Visitor đệ quy để render AST

Visitor chịu trách nhiệm duyệt các node con. Ví dụ renderer:

~~~java
public final class ExprRenderer implements ExprVisitor<String> {
    @Override
    public String visitLiteral(Literal node) {
        return renderLiteral(node.value());
    }

    @Override
    public String visitFieldRef(FieldRef node) {
        return node.name();
    }

    @Override
    public String visitEqualTo(EqualTo node) {
        return "(" + node.left().accept(this)
            + " = " + node.right().accept(this) + ")";
    }

    @Override
    public String visitGreaterThan(GreaterThan node) {
        return "(" + node.left().accept(this)
            + " > " + node.right().accept(this) + ")";
    }

    @Override
    public String visitAnd(And node) {
        return node.terms().stream()
            .map(term -> term.accept(this))
            .collect(Collectors.joining(" AND ", "(", ")"));
    }

    @Override
    public String visitOr(Or node) {
        return node.terms().stream()
            .map(term -> term.accept(this))
            .collect(Collectors.joining(" OR ", "(", ")"));
    }

    @Override
    public String visitNot(Not node) {
        return "(NOT " + node.expression().accept(this) + ")";
    }

    @Override
    public String visitIsNull(IsNull node) {
        return "(" + node.expression().accept(this) + " IS NULL)";
    }
}
~~~

renderLiteral là helper của DSL để escape chuỗi và định dạng scalar theo grammar hiển thị. Không nên dùng trực tiếp chuỗi đã render này làm SQL literal; SQL compiler phải bind giá trị qua parameter.

Sử dụng:

~~~java
String rendered = expr.accept(new ExprRenderer());
~~~

Visitor có thể giữ state như danh sách diagnostic, bộ đếm node hoặc danh sách parameter. Tuy nhiên, state cần có phạm vi rõ: một instance visitor có được tái sử dụng giữa nhiều AST hay không, có thread-safe không, và mỗi lần duyệt có reset state không.

## 7. Pattern matching và Visitor: khác nhau ở trục mở rộng

Hai cách tiếp cận giải quyết cùng bài toán nhưng có trade-off khác:

| Tiêu chí | Pattern matching | Visitor |
|---|---|---|
| Cách dispatch | switch theo kiểu node | accept() gọi visitX() |
| Vị trí phép xử lý | Trong switch/hàm xử lý | Trong class visitor |
| Thêm operation mới | Thêm hàm hoặc switch mới | Thêm visitor implementation |
| Thêm node mới | Cập nhật switch exhaustive | Cập nhật visitor interface và accept |
| Exhaustiveness | Compiler kiểm tra switch expression trên sealed hierarchy | Interface visitor buộc implementation cung cấp method nếu không có default |
| Boilerplate | Ít hơn với AST nhỏ | Nhiều accept/visit method |
| State của phép duyệt | Biến cục bộ hoặc object xử lý | Visitor có thể giữ state |
| Phù hợp | AST nhỏ, operation vừa phải, Java 21+ | Node ổn định, nhiều operation, Java 17+ |

Có thể nhớ theo hai hướng:

- Nếu tập node thay đổi thường xuyên nhưng operation ít, pattern matching trên sealed hierarchy có thể dễ cập nhật.
- Nếu tập node tương đối ổn định nhưng liên tục thêm operation như renderer, compiler, validator và analyzer, Visitor giúp gom từng operation thành một class riêng.

Đây không phải quy tắc tuyệt đối. Kích thước AST, yêu cầu tương thích thư viện và mức độ quen thuộc của đội ngũ cũng ảnh hưởng lựa chọn.

## 8. Exhaustiveness và điều gì xảy ra khi thêm node?

Giả sử AST ban đầu có Literal, FieldRef và EqualTo. Một switch expression xử lý đủ ba loại:

~~~java
static String describe(Expr expr) {
    return switch (expr) {
        case Literal literal -> "literal";
        case FieldRef field -> "field";
        case EqualTo equal -> "comparison";
    };
}
~~~

Sau đó thêm node IsNull vào permits. Compiler sẽ báo switch expression chưa bao phủ đầy đủ hierarchy. Developer phải quyết định IsNull được mô tả thế nào.

Với Visitor, thêm visitIsNull vào interface làm các visitor implementation hiện có không còn hoàn chỉnh cho tới khi bổ sung phương thức đó. Đây cũng là một hình thức ép cập nhật ở compile time, miễn là interface không cung cấp default implementation có thể che lấp thiếu sót.

Tránh thêm default -> "unknown" cho mọi switch chỉ để compiler ngừng báo lỗi. Cách đó khiến node mới có thể đi qua hệ thống mà không được xử lý đúng, tạo lỗi âm thầm ở validation hoặc compiler.

Nếu hierarchy có nhánh non-sealed hoặc node mở rộng từ module ngoài, exhaustive checking không thể bảo đảm toàn bộ subtype runtime. Khi đó cần chiến lược fallback có chủ đích và báo lỗi rõ ràng cho loại node không hỗ trợ.

## 9. Visitor không tự động duyệt cây con

Visitor pattern cơ bản chỉ dispatch đến visitX(). Chính từng phương thức visitor quyết định có đi xuống các node con hay không.

Ví dụ:

~~~java
@Override
public String visitNot(Not node) {
    return "NOT " + node.expression().accept(this);
}
~~~

Phương thức trên tự gọi accept() trên child. Nếu quên bước này, visitor chỉ xử lý node cha và bỏ qua phần còn lại của cây.

Có thể tách visitor cơ sở có traversal mặc định:

~~~java
public abstract class ExprWalker<R> implements ExprVisitor<R> {
    protected void walk(Expr expr) {
        expr.accept(this);
    }

    protected void walkAll(List<Expr> expressions) {
        expressions.forEach(this::walk);
    }
}
~~~

Đây chỉ là khung hỗ trợ. Với visitor trả về kết quả, cần quy định cách tổng hợp kết quả từ các child. Với visitor kiểm tra, có thể thu thập diagnostic. Với visitor transform, phải tạo lại node cha từ các node con đã biến đổi.

Không nên giả định mọi Visitor đều đi theo preorder hoặc postorder. Traversal order là một phần semantics của từng phép xử lý và cần được tài liệu hóa.

## 10. Duyệt preorder, postorder và short-circuit

Các phép duyệt phổ biến:

- **Preorder:** xử lý node cha trước, sau đó đến các node con.
- **Postorder:** xử lý các node con trước, rồi mới tổng hợp tại node cha.
- **Inorder:** thường dùng cho cây nhị phân khi thứ tự trái-node-phải có ý nghĩa.

Với AST biểu thức, compiler hoặc evaluator thường cần xử lý child trước để có fragment hoặc giá trị rồi mới kết hợp ở parent. Pretty printer có thể xử lý parent để mở ngoặc, sau đó render child.

Evaluator có thể short-circuit:

~~~java
boolean evaluateAnd(List<Expr> terms, Context context) {
    for (Expr term : terms) {
        if (!evaluateBoolean(term, context)) {
            return false;
        }
    }
    return true;
}
~~~

Đoạn code là ví dụ cho Boolean hai trạng thái. Nếu DSL mô phỏng SQL three-valued logic, evaluator cần dùng TruthValue và bảng chân trị tương ứng; không thể thay UNKNOWN bằng false một cách tùy tiện.

Với AND, khi đã gặp FALSE thì kết quả Boolean hai trạng thái không cần đánh giá các nhánh còn lại. Điều đó chỉ an toàn nếu việc bỏ qua nhánh không làm mất side effect hoặc lỗi mà hợp đồng yêu cầu quan sát. DSL khai báo nên ưu tiên predicate thuần để engine có thể tối ưu thứ tự đánh giá.

## 11. Visitor cho semantic validation

Validator có thể kiểm tra field có tồn tại và toán tử có tương thích kiểu không:

~~~java
public final class ExprValidator implements ExprVisitor<Void> {
    private final Map<String, ValueType> fields;
    private final List<String> errors = new ArrayList<>();

    public ExprValidator(Map<String, ValueType> fields) {
        this.fields = Map.copyOf(fields);
    }

    @Override
    public Void visitLiteral(Literal node) {
        return null;
    }

    @Override
    public Void visitFieldRef(FieldRef node) {
        if (!fields.containsKey(node.name())) {
            errors.add("Unknown field: " + node.name());
        }
        return null;
    }

    @Override
    public Void visitEqualTo(EqualTo node) {
        node.left().accept(this);
        node.right().accept(this);
        validateComparable(node.left(), node.right());
        return null;
    }

    @Override
    public Void visitGreaterThan(GreaterThan node) {
        node.left().accept(this);
        node.right().accept(this);
        validateNumeric(node.left(), node.right());
        return null;
    }

    @Override
    public Void visitAnd(And node) {
        node.terms().forEach(term -> term.accept(this));
        return null;
    }

    @Override
    public Void visitOr(Or node) {
        node.terms().forEach(term -> term.accept(this));
        return null;
    }

    @Override
    public Void visitNot(Not node) {
        node.expression().accept(this);
        return null;
    }

    @Override
    public Void visitIsNull(IsNull node) {
        node.expression().accept(this);
        return null;
    }

    public List<String> errors() {
        return List.copyOf(errors);
    }
}
~~~

Các helper validateComparable và validateNumeric được lược bớt; implementation thật cần suy luận kiểu của từng node thay vì chỉ so sánh tên field. Ví dụ cho thấy validator có thể đi qua toàn bộ cây và thu thập nhiều lỗi trong một lượt.

Validation nên diễn ra trước khi biên dịch hoặc thực thi. Nếu field không tồn tại, compiler không nên tự đưa tên field đó vào SQL.

## 12. Visitor cho SQL compiler và parameter binding

Một compiler có thể chuyển AST thành SQL fragment kèm danh sách parameter:

~~~java
public record SqlFragment(
    String sql,
    List<Object> parameters
) {
    public SqlFragment {
        parameters = List.copyOf(parameters);
    }
}
~~~

Visitor trả về SqlFragment:

~~~java
public final class SqlCompiler implements ExprVisitor<SqlFragment> {
    private final Set<String> allowedFields;

    public SqlCompiler(Set<String> allowedFields) {
        this.allowedFields = Set.copyOf(allowedFields);
    }

    @Override
    public SqlFragment visitLiteral(Literal node) {
        return new SqlFragment("?", List.of(node.value()));
    }

    @Override
    public SqlFragment visitFieldRef(FieldRef node) {
        if (!allowedFields.contains(node.name())) {
            throw new IllegalArgumentException("Field not allowed");
        }
        return new SqlFragment(quoteIdentifier(node.name()), List.of());
    }

    @Override
    public SqlFragment visitEqualTo(EqualTo node) {
        return binary(node.left(), "=", node.right());
    }

    @Override
    public SqlFragment visitGreaterThan(GreaterThan node) {
        return binary(node.left(), ">", node.right());
    }

    private SqlFragment binary(Expr left, String operator, Expr right) {
        SqlFragment a = left.accept(this);
        SqlFragment b = right.accept(this);
        List<Object> parameters = new ArrayList<>(a.parameters());
        parameters.addAll(b.parameters());
        return new SqlFragment(
            "(" + a.sql() + " " + operator + " " + b.sql() + ")",
            parameters
        );
    }

    // Các visitAnd/visitOr/visitNot/visitIsNull và quoteIdentifier
    // được triển khai theo metadata và dialect của database.
}
~~~

Đây là khung minh họa; các phương thức visitor còn lại cần được triển khai để lớp compile được. Giá trị literal được bind bằng placeholder. Tên field phải được xác thực với metadata/allow-list và quote theo dialect, vì identifier không thể bind như một value parameter thông thường.

Không ghép trực tiếp input người dùng vào SQL. Pattern matching hay Visitor không tự chống SQL injection; điều đó phụ thuộc compiler, parameter binding, allow-list và authorization.

## 13. Pattern matching cũng có thể compile AST

Nếu không muốn thêm accept() vào mỗi node, có thể dùng một switch expression trong compiler:

~~~java
static SqlFragment compile(Expr expr, SqlContext context) {
    return switch (expr) {
        case Literal literal ->
            context.bind(literal.value());
        case FieldRef field ->
            context.field(field.name());
        case EqualTo equal ->
            binary(
                compile(equal.left(), context),
                "=",
                compile(equal.right(), context)
            );
        case GreaterThan greater ->
            binary(
                compile(greater.left(), context),
                ">",
                compile(greater.right(), context)
            );
        case And and ->
            combine(and.terms(), "AND", context);
        case Or or ->
            combine(or.terms(), "OR", context);
        case Not not ->
            unary(compile(not.expression(), context), "NOT");
        case IsNull isNull -> {
            SqlFragment value = compile(isNull.expression(), context);
            yield new SqlFragment(
                "(" + value.sql() + " IS NULL)",
                value.parameters()
            );
        }
    };
}
~~~

Ở đây SqlContext chịu trách nhiệm kiểm tra identifier, quote tên cột và thu thập parameters. Code dùng pattern matching có thể gọn hơn Visitor khi compiler chỉ là một operation và hierarchy nhỏ.

Khi compiler có nhiều operation như SQL dialect, JSON expression, in-memory evaluator và explain plan, mỗi operation có thể tách thành class riêng; lúc đó Visitor thường giúp tổ chức code tốt hơn.

## 14. AST transformation: tạo cây mới thay vì sửa cây cũ

Các pass tối ưu thường biến đổi AST. Với node immutable, transformation nên trả về cây mới:

~~~java
static Expr rewrite(Expr expr) {
    return switch (expr) {
        case And and -> new And(
            and.terms().stream()
                .map(DslOptimizer::rewrite)
                .toList()
        );
        case Or or -> new Or(
            or.terms().stream()
                .map(DslOptimizer::rewrite)
                .toList()
        );
        case Not not ->
            new Not(rewrite(not.expression()));
        case EqualTo equal ->
            new EqualTo(
                rewrite(equal.left()),
                rewrite(equal.right())
            );
        case GreaterThan greater ->
            new GreaterThan(
                rewrite(greater.left()),
                rewrite(greater.right())
            );
        case IsNull isNull ->
            new IsNull(rewrite(isNull.expression()));
        case Literal literal -> literal;
        case FieldRef field -> field;
    };
}
~~~

Đây là một phép rebuild đệ quy, chưa áp dụng tối ưu cụ thể. Một optimizer thực sự có thể flatten AND lồng nhau hoặc chuẩn hóa biểu thức, nhưng phải giữ nguyên semantics.

Không sửa list bên trong node hoặc thay child tại chỗ. Tạo node mới giúp:

- Dễ so sánh AST trước và sau.
- Dễ cache kết quả theo cấu trúc.
- Tránh một pass làm thay đổi dữ liệu mà pass khác đang dùng.
- Có thể dùng lại node con không thay đổi (structural sharing).

Visitor có thể thực hiện transformation tương tự bằng cách triển khai ExprVisitor<Expr>; mỗi visit method tạo lại node cha từ kết quả duyệt child.

## 15. Các compiler pass thường gặp

Một DSL có thể có pipeline:

~~~text
Source / Builder
       |
       v
AST construction
       |
       v
Structural validation
       |
       v
Semantic validation
       |
       v
Normalization
       |
       v
Optimization
       |
       v
Backend lowering / compilation
       |
       v
Execution plan
       |
       v
Executor
~~~

Mỗi pass có trách nhiệm riêng:

| Pass | Nhiệm vụ | Kết quả |
|---|---|---|
| Structural validation | Node hợp lệ, không thiếu child, giới hạn kích thước | Diagnostic hoặc AST hợp lệ |
| Semantic validation | Field, kiểu, operator và quyền hợp lệ | Metadata đã xác thực |
| Normalization | Chuẩn hóa dạng biểu thức tương đương | AST canonical |
| Optimization | Áp dụng phép biến đổi an toàn | AST hoặc plan tối ưu |
| Lowering | Chuyển node DSL sang node backend | Backend AST |
| Compilation | Sinh SQL/bytecode/plan | Executable representation |
| Execution | Đọc/ghi hoặc đánh giá trên dữ liệu | Result và runtime diagnostics |

Pattern matching hoặc Visitor có thể được dùng ở từng pass. Không nên gộp mọi việc vào một visitor khổng lồ vừa validate, vừa gọi database, vừa ghi audit, vừa compile; các trách nhiệm đó có vòng đời và yêu cầu kiểm thử khác nhau.

## 16. Duyệt AST không đồng nghĩa với đánh giá hoặc thực thi

Một visitor có thể chỉ in node; một visitor khác có thể đánh giá node trên dữ liệu; một compiler visitor có thể tạo SQL. Tên Visitor không nói lên side effect của operation.

Nên phân biệt:

- **Inspection:** đọc cấu trúc, đếm node, thu thập field.
- **Validation:** kiểm tra cấu trúc, kiểu, quyền và giới hạn.
- **Transformation:** tạo AST mới tương đương.
- **Compilation:** tạo biểu diễn cho backend.
- **Evaluation:** tính giá trị biểu thức trên context.
- **Execution:** tương tác với database, filesystem, network hoặc hệ thống ngoài.

Các pass trước execution nên tránh side effect. Nếu validation gọi service ngoài hoặc optimizer ghi dữ liệu, dry-run và retry sẽ khó dự đoán. Với DSL khai báo, hãy để executor là ranh giới rõ ràng cho các hành động có tác động bên ngoài.

## 17. Traversal order và tính thuần của biểu thức

Engine có thể thay đổi thứ tự đánh giá nếu phép biến đổi bảo toàn semantics. Ví dụ, hai điều kiện thuần kết hợp AND có thể được reorder để điều kiện rẻ hơn chạy trước, giảm công việc.

Điều này không an toàn nếu một predicate:

- Ghi log nghiệp vụ hoặc tăng counter.
- Gọi API bên ngoài.
- Đọc thời gian hiện tại hoặc random.
- Thay đổi state dùng chung.
- Ném lỗi mà thứ tự đánh giá làm thay đổi việc lỗi có xuất hiện hay không.

Một AST chỉ nên cho phép optimizer biến đổi những node có semantics đã biết. Nếu DSL có function extension, cần metadata về purity, determinism, cost và khả năng lỗi; hoặc không tối ưu qua node đó.

Short-circuit cũng cần hợp đồng rõ. Với Boolean AND, có thể dừng ở FALSE; với SQL logic ba trạng thái, phải dùng bảng chân trị. Không được bỏ qua UNKNOWN nếu điều đó làm thay đổi kết quả.

## 18. Giới hạn độ sâu và kích thước AST

AST có thể đến từ cấu hình, query builder hoặc người dùng bên ngoài. Một cây quá sâu có thể gây StackOverflowError khi duyệt đệ quy; một cây có quá nhiều node có thể làm tăng CPU và bộ nhớ.

Nên áp dụng giới hạn:

- Tổng số node.
- Độ sâu tối đa.
- Số phần tử trong AND/OR.
- Độ dài tên field và chuỗi literal.
- Số function call hoặc join.
- Thời gian validation/compilation.
- Thời gian execution.

Với AST có thể rất sâu, cân nhắc traversal iterative dùng stack/queue thay cho đệ quy. Nếu dùng đệ quy, giới hạn depth phải được kiểm tra trước các pass có thể tràn stack.

Không nên tin rằng sealed hierarchy làm dữ liệu đầu vào an toàn. Sealed chỉ giới hạn subtype trong mô hình Java; nó không giới hạn số lượng node hoặc kích thước literal.

## 19. Kiểm thử pattern matching và Visitor

Kiểm thử cần chứng minh cả coverage node lẫn semantics của từng operation:

### Coverage

- Mỗi node được renderer xử lý.
- Mỗi node được validator xử lý.
- Mỗi node được compiler xử lý.
- Khi thêm node, switch expression hoặc visitor implementation thiếu method phải được phát hiện.
- Không có default branch làm mất cảnh báo exhaustiveness ngoài chủ ý.

### Structural tests

- AST được tạo từ Builder có đúng node và grouping.
- Node cha chứa đúng child.
- List child được copy và không thể bị sửa qua reference bên ngoài.
- Rewrite tạo cây mới và không sửa cây gốc.
- Pretty-print rồi parse lại giữ cùng cấu trúc/semantics nếu DSL hỗ trợ round-trip.

### Semantic tests

- AND/OR/NOT và precedence đúng.
- Null/UNKNOWN theo đúng bảng chân trị.
- Short-circuit không bỏ side effect được hợp đồng cho phép.
- SQL compiler bind value và allow-list identifier.
- Optimizer giữ kết quả tương đương trên bộ dữ liệu kiểm thử.

### Property-based và differential tests

Có thể sinh nhiều AST ngẫu nhiên trong giới hạn depth rồi so sánh evaluator gốc với evaluator sau optimize. Nếu có nhiều backend, so sánh kết quả trên cùng dữ liệu để phát hiện khác biệt semantics.

Snapshot test hữu ích cho SQL hoặc pretty-print, nhưng không thay thế kiểm thử kết quả và bảo mật.

## 20. Chọn pattern matching hay Visitor?

| Tình huống | Gợi ý |
|---|---|
| AST nhỏ, ít operation | Pattern matching thường đơn giản hơn. |
| Java 21+ và sealed hierarchy | Pattern switch cho exhaustiveness tốt. |
| Cần hỗ trợ Java 17 | Visitor cổ điển hoặc instanceof chain; switch pattern matching chưa final ở Java 17. |
| Nhiều operation trên node ổn định | Visitor gom mỗi operation thành một class. |
| Node thường xuyên được thêm | Pattern matching giúp compiler chỉ ra switch expression cần sửa; Visitor cũng buộc cập nhật interface và implementation. |
| Cần traversal framework chung | Visitor hoặc base walker có thể tái sử dụng traversal. |
| Cần nhiều kiểu kết quả | Visitor generic R hoặc hàm pattern matching trả về từng kiểu kết quả. |
| AST đến từ input không tin cậy | Cả hai cần validation và resource limits riêng. |

Không có lựa chọn phổ quát. Hãy chọn dựa trên trục thay đổi chính: tập node hay tập operation.

## 21. Kết hợp pattern matching và Visitor

Hai kỹ thuật có thể cùng tồn tại:

- Pattern matching dùng cho các phép xử lý nhỏ, cục bộ hoặc kiểm tra nhanh.
- Visitor dùng cho compiler, renderer hoặc analyzer lớn có nhiều state và helper.
- Visitor có thể gọi các helper pattern matching cho một số node con.
- Một module có thể dùng sealed AST nhưng cung cấp cả visitor adapter và switch-based utility.

Điều quan trọng là tránh hai nguồn semantics mâu thuẫn. Nếu renderer pattern matching và visitor renderer cho cùng AST, chúng phải cho kết quả tương đương. Có thể dùng một implementation làm chuẩn và test implementation còn lại bằng differential tests.

## 22. Quy trình triển khai một AST traversal

1. **Xác định vocabulary:** liệt kê node và ý nghĩa của từng node.
2. **Chọn hierarchy:** sealed interface/class và record nếu phù hợp.
3. **Định nghĩa invariant:** child không null, list không rỗng, literal có kiểu hợp lệ.
4. **Chọn cơ chế dispatch:** pattern matching hoặc Visitor dựa trên Java version và hướng mở rộng.
5. **Định nghĩa traversal:** preorder/postorder, thứ tự child và short-circuit.
6. **Tách operation:** renderer, validator, evaluator, optimizer và compiler.
7. **Giữ purity:** không giấu side effect trong predicate hoặc pass phân tích.
8. **Bảo vệ backend:** parameter binding, allow-list và authorization.
9. **Giới hạn tài nguyên:** node count, depth, literal size và timeout.
10. **Kiểm thử exhaustiveness:** bảo đảm node mới không bị bỏ qua.
11. **Kiểm thử semantics:** null, grouping, optimization và backend equivalence.
12. **Quan sát:** diagnostic chỉ rõ node/path, pass và nguyên nhân lỗi.

## Ghi nhớ

AST biến biểu thức DSL thành cấu trúc dữ liệu để nhiều pass có thể đọc và xử lý. Pattern matching duyệt bằng switch theo kiểu node; Visitor dùng accept/visit để tách từng operation khỏi cấu trúc node. Pattern matching thường gọn và có exhaustiveness tốt với sealed hierarchy trong Java 21+; Visitor phù hợp khi tập node ổn định nhưng có nhiều operation và cần gom từng phép xử lý thành class riêng. Cả hai đều cần định nghĩa traversal order, null semantics, purity và giới hạn tài nguyên. Duyệt AST không đồng nghĩa thực thi: hãy tách inspection, validation, transformation, compilation, evaluation và side effect tại executor. Khi thêm node, kiểm tra lại mọi pass để không bỏ sót semantics.
