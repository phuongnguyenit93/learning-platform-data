# API fluent, builder và điều kiện để mô hình thực sự mang tính khai báo

Một API có thể được viết bằng chuỗi lời gọi rất dễ đọc nhưng vẫn thực hiện từng thao tác ngay khi được gọi. Ngược lại, một API có thể trông giống mã Java thông thường nhưng tạo ra một đặc tả dữ liệu để engine kiểm tra, tối ưu và thực thi sau đó. Vì vậy, cú pháp fluent hoặc mẫu Builder tự nó chưa làm một API trở thành khai báo.

Trong thiết kế DSL, câu hỏi quan trọng là: **API đang mô tả điều người dùng muốn, hay đang buộc người dùng chỉ đạo từng bước thực hiện?** Một API mang tính khai báo thường biểu diễn ý định thành dữ liệu hoặc biểu thức có cấu trúc; tách việc xây dựng đặc tả khỏi việc đánh giá và tạo tác dụng phụ; đồng thời cho phép kiểm tra tính hợp lệ, kết hợp điều kiện và giải thích kết quả trước khi thực thi.

Bài học này tập trung vào fluent API, Builder và điều kiện trong Java. Đây là những công cụ phổ biến để tạo DSL nội bộ, nhưng chúng chỉ phát huy giá trị khi có vocabulary, grammar và semantics nhất quán.

Các ví dụ dùng records và sealed interface cần Java 17 trở lên. Imports và một số factory/helper của DSL được lược bớt để tập trung vào cấu trúc; chúng được hiểu là API hỗ trợ đã được định nghĩa trong thư viện mẫu.

## 1. Fluent API, Builder và DSL là ba khái niệm khác nhau

**Fluent API** là phong cách thiết kế API cho phép nối nhiều lời gọi để diễn đạt một thao tác hoặc một đặc tả:

~~~java
query.select("id", "total")
     .where(statusIs("PAID"))
     .orderBy("createdAt");
~~~

Mục tiêu là làm lời gọi dễ đọc như một câu mô tả. Các method thường trả về đối tượng hiện tại hoặc một đối tượng đại diện cho bước tiếp theo.

**Builder pattern** là mẫu thiết kế để tạo một đối tượng có nhiều thuộc tính hoặc nhiều bước cấu hình. Builder thường cho phép thiết lập từng phần rồi gọi build() để nhận đối tượng hoàn chỉnh:

~~~java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/orders"))
    .timeout(Duration.ofSeconds(3))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

**DSL (Domain-Specific Language)** là một ngôn ngữ chuyên biệt cho một miền. DSL định nghĩa vocabulary, cấu trúc câu lệnh và ý nghĩa của từng cấu trúc. Fluent API và Builder có thể được dùng để triển khai DSL nội bộ trong Java.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Fluent API | Người dùng nối các lời gọi như thế nào? | where(...).and(...).orderBy(...) |
| Builder | Đối tượng phức tạp được tạo ra sao? | builder().timeout(...).build() |
| DSL | Tập câu lệnh và semantics của miền là gì? | Mô tả truy vấn, policy hoặc pipeline |

Một Builder có thể không fluent; một fluent API có thể thực hiện side effect ngay; một DSL có thể được viết bằng annotation, cấu hình YAML, biểu thức hoặc API Java. Đừng đồng nhất hình thức chaining với tính khai báo.

## 2. Fluent syntax không tự động tạo ra semantics khai báo

So sánh hai API:

~~~java
// API điều khiển trực tiếp từng bước
client.connect();
client.authenticate(token);
client.loadOrders();
client.filterPaidOrders();
client.sortByDate();
client.print();
~~~

~~~java
// API mô tả một truy vấn
QuerySpec spec = query("orders")
    .where(eq("status", "PAID"))
    .orderBy(desc("createdAt"))
    .limit(20)
    .build();

List<Order> result = queryEngine.execute(spec);
~~~

API thứ nhất chỉ đạo thứ tự thao tác. Mỗi lời gọi có thể làm thay đổi trạng thái hoặc tạo tác dụng phụ ngay lập tức. API thứ hai xây dựng một QuerySpec biểu diễn ý định; engine nhận đặc tả đó và quyết định cách thực hiện.

Fluent API vẫn có thể mang tính mệnh lệnh:

~~~java
account.debit(100)
       .sendReceipt()
       .writeAuditLog();
~~~

Chuỗi lời gọi này dễ đọc nhưng có thể thực hiện ba side effect liên tiếp. Nó không mô tả một kế hoạch có thể kiểm tra trước.

Ngược lại, một API khai báo có thể không cần chaining:

~~~java
QuerySpec spec = new QuerySpec(
    "orders",
    List.of("id", "total"),
    new EqualTo("status", "PAID"),
    List.of(new Sort("createdAt", Direction.DESC)),
    20
);
~~~

Điểm cốt lõi là cấu trúc dữ liệu và semantics của nó, không phải số dấu chấm trong câu lệnh.

## 3. Mô hình kiến trúc cho một API khai báo

Một DSL có thể được tổ chức thành các giai đoạn:

~~~text
Fluent API / Builder
        |
        v
Specification / AST
        |
        v
Static validation
        |
        v
Normalization / Optimization
        |
        v
Execution plan
        |
        v
Engine / Interpreter
        |
        v
Side effects tại ranh giới thực thi
        |
        v
Result / Diagnostic
~~~

- Fluent API và Builder giúp người dùng tạo đặc tả.
- Specification hoặc AST lưu ý định thành cấu trúc có thể đọc.
- Validation kiểm tra kiểu, field, toán tử, điều kiện bắt buộc và quyền.
- Normalization có thể chuẩn hóa cấu trúc tương đương.
- Engine chọn cách thực thi phù hợp với backend.
- Side effect chỉ xảy ra tại bước thực thi đã xác định.

Tách các giai đoạn giúp hệ thống có thể in đặc tả, giải thích kế hoạch, kiểm thử mà không truy cập hệ thống thật và thay backend mà không đổi DSL công khai.

## 4. Builder tạo đặc tả bất biến

Builder thường là đối tượng mutable trong giai đoạn cấu hình. Đối tượng kết quả nên được bất biến hoặc ít nhất không bị Builder tiếp tục sửa sau khi build().

Ví dụ một specification:

~~~java
public record QuerySpec(
    String source,
    List<String> fields,
    Optional<Condition> condition,
    List<Sort> ordering,
    int limit
) {
    public QuerySpec {
        Objects.requireNonNull(source);
        Objects.requireNonNull(condition);
        fields = List.copyOf(fields);
        ordering = List.copyOf(ordering);
        if (fields.isEmpty()) {
            throw new IllegalArgumentException("Select at least one field");
        }
        if (limit < 1 || limit > 1000) {
            throw new IllegalArgumentException("Invalid limit");
        }
    }
}
~~~

Builder:

~~~java
public final class QueryBuilder {
    private final String source;
    private final List<String> fields = new ArrayList<>();
    private final List<Sort> ordering = new ArrayList<>();
    private Condition condition;
    private int limit = 100;

    private QueryBuilder(String source) {
        this.source = Objects.requireNonNull(source);
    }

    public static QueryBuilder from(String source) {
        return new QueryBuilder(source);
    }

    public QueryBuilder select(String... names) {
        fields.addAll(List.of(names));
        return this;
    }

    public QueryBuilder where(Condition next) {
        Objects.requireNonNull(next);
        condition = condition == null
            ? next
            : condition.and(next);
        return this;
    }

    public QueryBuilder orderBy(Sort sort) {
        ordering.add(Objects.requireNonNull(sort));
        return this;
    }

    public QueryBuilder limit(int value) {
        limit = value;
        return this;
    }

    public QuerySpec build() {
        return new QuerySpec(
            source, fields, Optional.ofNullable(condition), ordering, limit
        );
    }
}
~~~

Sử dụng:

~~~java
QuerySpec spec = QueryBuilder.from("orders")
    .select("id", "total")
    .where(eq("status", "PAID"))
    .where(gt("total", 1000))
    .orderBy(new Sort("createdAt", Direction.DESC))
    .limit(20)
    .build();
~~~

Trong ví dụ, hai điều kiện where được kết hợp bằng AND. Builder chỉ thu thập thông tin; build() tạo QuerySpec. Nó không kết nối database, không chạy truy vấn và không ghi log nghiệp vụ.

QuerySpec dùng Optional để biểu diễn rõ trường hợp không có điều kiện lọc. Engine cần định nghĩa trường hợp này có nghĩa là đọc toàn bộ nguồn hay bị cấm theo policy; với dữ liệu lớn hoặc nhạy cảm, có thể yêu cầu predicate bắt buộc hoặc một quyền riêng cho full scan.

Ví dụ rút gọn giả định các kiểu Condition, Sort, Direction và các hàm eq/gt đã được định nghĩa. Trong thư viện thật, cần validate tên field và kiểu giá trị dựa trên metadata của nguồn dữ liệu.

## 5. Builder mutable và specification immutable có vai trò khác nhau

Builder thường mutable vì người dùng cần thêm dần field, điều kiện và thứ tự. Specification nên immutable để có thể:

- Được chia sẻ giữa các thread an toàn hơn.
- Được cache hoặc so sánh.
- Được log hoặc serialize thành diagnostic.
- Được kiểm tra nhiều lần mà không bị thay đổi.
- Được thực thi bởi nhiều backend.

Không nên trả trực tiếp các collection mutable bên trong Builder. Khi build(), hãy sao chép collection và xác thực dữ liệu. Nếu specification chứa object lồng nhau mutable, chỉ dùng List.copyOf chưa đủ để bảo đảm bất biến sâu; các node con cũng cần immutable hoặc được copy.

Builder không nên giữ tham chiếu tới một đối tượng bên ngoài có thể thay đổi âm thầm sau khi đặc tả được tạo. Ví dụ, nếu điều kiện tham chiếu vào một Map do caller quản lý, nội dung truy vấn có thể đổi sau build(). Hãy snapshot dữ liệu hoặc dùng kiểu value object bất biến.

## 6. Method chaining nên biểu diễn quan hệ có ý nghĩa

Một fluent API tốt dùng method name thể hiện ngữ nghĩa:

~~~java
policy
    .when(eq("region", "VN"))
    .requireRole("operator")
    .and()
    .allowAction("read");
~~~

Tuy nhiên, API trên chưa rõ and() nối điều kiện, nối rule hay mở một builder mới. Fluent syntax cần grammar dễ đoán.

Các quy tắc thiết kế:

- Dùng tên method nhất quán cho cùng một ý nghĩa.
- Tránh overload khiến cùng một lời gọi có nhiều semantics khó phân biệt.
- Dùng kiểu trả về thể hiện bước tiếp theo hợp lệ.
- Tránh method làm side effect nếu tên của nó trông như cấu hình.
- Dùng value object cho khái niệm có cấu trúc thay vì chuỗi tự do.
- Giữ các thao tác có thể kết hợp độc lập với thao tác thực thi.

Ví dụ, where() nên thêm predicate vào specification. execute() hoặc submit() mới là điểm thực thi. Nếu where() tự truy cập database, người dùng khó biết khi nào side effect xảy ra.

## 7. Staged Builder và kiểu trả về để bắt buộc thứ tự hợp lệ

Một Builder thông thường cho phép gọi build() trước khi cung cấp các field bắt buộc; lỗi chỉ được phát hiện runtime. Staged Builder dùng nhiều interface để giới hạn những method khả dụng ở từng giai đoạn.

Ví dụ một API tạo endpoint bắt buộc có path và method:

~~~java
interface EndpointStart {
    EndpointMethod path(String path);
}

interface EndpointMethod {
    EndpointReady method(HttpMethod method);
}

interface EndpointReady {
    EndpointReady authenticated(boolean required);
    EndpointSpec build();
}
~~~

Sử dụng:

~~~java
EndpointSpec endpoint = endpoint()
    .path("/orders")
    .method(HttpMethod.POST)
    .authenticated(true)
    .build();
~~~

Người dùng không thể gọi method() trước path(), hoặc build() trước khi cung cấp method, nếu API chỉ trả về interface tương ứng. Compiler giúp ngăn một số trạng thái không hợp lệ.

Staged Builder phù hợp khi:

- Có thứ tự cấu hình bắt buộc.
- Thiếu một giá trị làm đặc tả không thể diễn giải.
- API có một số trạng thái rõ ràng và số nhánh không quá lớn.

Không nên tạo quá nhiều stage cho mọi tùy chọn. Một Builder có hàng chục interface sẽ khó đọc và khó bảo trì. Hãy dùng validation runtime cho ràng buộc phức tạp hoặc phụ thuộc dữ liệu ngoài.

## 8. Điều kiện nên được biểu diễn như dữ liệu

Trong DSL, điều kiện thường mô tả khi nào một rule hoặc một phần cấu hình áp dụng:

~~~java
Condition eligible =
    eq("country", "VN")
        .and(gte("age", 18))
        .and(not(eq("accountStatus", "BLOCKED")));
~~~

Nếu Condition là một cây biểu thức, engine có thể đọc từng node, kiểm tra field, chuyển đổi sang SQL, tối ưu hoặc giải thích tại sao điều kiện đúng/sai.

Một cách khác là dùng Predicate Java:

~~~java
Predicate<User> eligible =
    user -> user.country().equals("VN")
        && user.age() >= 18
        && !user.blocked();
~~~

Predicate tiện và type-safe ở mức Java, nhưng engine không thể dễ dàng biết lambda chứa phép toán gì. Lambda có thể gọi HTTP, đọc đồng hồ, thay đổi biến hoặc truy cập database. Nó khó serialize, tối ưu, chuyển thành SQL hoặc giải thích chi tiết.

Nếu DSL cần introspection, persistence, query translation hoặc tối ưu, hãy biểu diễn điều kiện bằng AST hoặc specification có cấu trúc thay vì chỉ lưu lambda tùy ý.

## 9. AST cho điều kiện có thể hợp thành

Một mô hình điều kiện đơn giản:

~~~java
public sealed interface Condition
    permits EqualTo, GreaterThan, IsNull, AllOf, AnyOf, Negated {

    default Condition and(Condition other) {
        return new AllOf(List.of(this, Objects.requireNonNull(other)));
    }

    default Condition or(Condition other) {
        return new AnyOf(List.of(this, Objects.requireNonNull(other)));
    }

    default Condition not() {
        return new Negated(this);
    }
}

public record EqualTo(String field, Object value)
    implements Condition {
    public EqualTo {
        Objects.requireNonNull(field);
        Objects.requireNonNull(value);
        if (field.isBlank()) {
            throw new IllegalArgumentException("Field is blank");
        }
    }
}

public record GreaterThan(String field, Number value)
    implements Condition {
    public GreaterThan {
        Objects.requireNonNull(field);
        Objects.requireNonNull(value);
        if (field.isBlank()) {
            throw new IllegalArgumentException("Field is blank");
        }
    }
}

public record IsNull(String field) implements Condition {
    public IsNull {
        Objects.requireNonNull(field);
        if (field.isBlank()) {
            throw new IllegalArgumentException("Field is blank");
        }
    }
}

public record AllOf(List<Condition> terms)
    implements Condition {
    public AllOf {
        Objects.requireNonNull(terms);
        if (terms.isEmpty()) {
            throw new IllegalArgumentException("Empty AND");
        }
        terms = List.copyOf(terms);
    }
}

public record AnyOf(List<Condition> terms)
    implements Condition {
    public AnyOf {
        Objects.requireNonNull(terms);
        if (terms.isEmpty()) {
            throw new IllegalArgumentException("Empty OR");
        }
        terms = List.copyOf(terms);
    }
}

public record Negated(Condition condition)
    implements Condition {
    public Negated {
        Objects.requireNonNull(condition);
    }
}
~~~

Các hàm factory có thể tạo node:

~~~java
static Condition eq(String field, Object value) {
    return new EqualTo(field, value);
}

static Condition gt(String field, Number value) {
    return new GreaterThan(field, value);
}

static Condition isNull(String field) {
    return new IsNull(field);
}
~~~

Khi gọi:

~~~java
Condition condition =
    eq("status", "PAID")
        .and(gt("total", 1000))
        .or(eq("priority", "URGENT"));
~~~

Kết quả là cây biểu thức. Nó có thể được in ra, kiểm tra, chuẩn hóa hoặc chuyển thành một ngôn ngữ truy vấn khác. Cần định nghĩa precedence của AND/OR; với API method chain như trên, biểu thức được nhóm theo thứ tự lời gọi. Nếu muốn thể hiện rõ ý định, có thể dùng allOf()/anyOf() hoặc ngoặc nhóm bằng biến trung gian.

EqualTo từ chối value null trong mô hình này. Muốn kiểm tra giá trị null, hãy tạo IsNull thay vì tạo EqualTo(field, null); khi compile sang SQL, IsNull được chuyển thành IS NULL. Đây là cách tránh sinh phép so sánh bằng NULL có semantics sai trong SQL. Trong thư viện thực tế, các node còn cần kiểm tra tên field không rỗng và kiểu value phù hợp với metadata.

## 10. Điều kiện Boolean, precedence và grouping

Các điều kiện thường kết hợp bằng AND, OR và NOT. Precedence phải rõ ràng:

\[
A \land B \lor C
\]

Có thể được hiểu là:

\[
(A \land B) \lor C
\]

hoặc:

\[
A \land (B \lor C)
\]

Hai cách nhóm không tương đương. DSL nên cung cấp grouping tường minh:

~~~java
Condition condition =
    allOf(
        eq("tenant", tenantId),
        anyOf(
            eq("role", "ADMIN"),
            eq("role", "AUDITOR")
        ),
        not(eq("status", "DISABLED"))
    );
~~~

allOf và anyOf cho biết cấu trúc mà không cần dựa vào precedence ngầm. Khi in hoặc serialize AST, nên giữ grouping để round-trip không đổi semantics.

## 11. Predicate thuần và short-circuit

Điều kiện nên là phép kiểm tra thuần: cùng dữ liệu đầu vào và cùng context thì trả về cùng kết quả, không thay đổi trạng thái bên ngoài.

Ví dụ predicate thuần:

~~~java
user -> user.age() >= 18
~~~

Ví dụ predicate không thuần:

~~~java
user -> {
    auditLog.write("checked user");
    return remoteRiskService.isAllowed(user.id());
}
~~~

Điều kiện thứ hai có side effect và phụ thuộc hệ thống ngoài. Nếu engine reorder, đánh giá lặp hoặc bỏ qua nhánh do short-circuit, số lần ghi log hoặc gọi service có thể thay đổi.

Với biểu thức Boolean:

- AND có thể short-circuit khi vế trái false.
- OR có thể short-circuit khi vế trái true.
- Optimizer có thể sắp xếp lại predicate nếu semantics cho phép.

Những phép biến đổi này chỉ an toàn khi predicate không có side effect quan sát được và không phụ thuộc thứ tự đánh giá. Nếu điều kiện cần gọi service ngoài, hãy mô hình hóa nó thành một bước đánh giá riêng có timeout, cache và error policy, thay vì giấu trong predicate.

## 12. Điều kiện ba trạng thái và giá trị null

Không phải mọi điều kiện chỉ có TRUE hoặc FALSE. Khi dữ liệu có null hoặc thiếu, một predicate có thể cho kết quả UNKNOWN.

SQL là ví dụ: biểu thức column = NULL không cho TRUE; phép so sánh với NULL thường tạo UNKNOWN. Cần dùng IS NULL hoặc IS NOT NULL.

Điều này cũng cần được phản ánh ở DSL: không nên để một node EqualTo với value null được biên dịch thành dấu bằng và bind null. Hãy dùng node riêng như IsNull/IsNotNull hoặc định nghĩa một semantics null-safe rõ ràng.

Một DSL có thể chọn:

- Boolean hai trạng thái và định nghĩa rõ missing/null.
- Ba trạng thái TRUE/FALSE/UNKNOWN tương tự logic SQL.
- Kết quả có lỗi riêng khi dữ liệu không đủ để đánh giá.

Ví dụ enum:

~~~java
enum TruthValue {
    TRUE, FALSE, UNKNOWN
}
~~~

Nếu chọn ba trạng thái, cần định nghĩa bảng chân trị cho AND, OR, NOT và cách UNKNOWN ảnh hưởng đến rule. Không nên tự động coi UNKNOWN là FALSE ở mọi nơi; với policy bảo mật, default deny có thể là quyết định an toàn nhưng phải được mô tả như policy evaluation, không phải phép toán logic tổng quát.

## 13. when/then: điều kiện cho rule

Một DSL rule có thể biểu diễn điều kiện áp dụng và hành động được mô tả:

~~~java
RuleSpec rule = rule()
    .when(
        eq("region", "VN")
            .and(gte("orderTotal", 1_000_000))
    )
    .then(requireApproval("manager"))
    .build();
~~~

Ở đây when() nhận Condition data và then() nhận một ActionSpec cũng là dữ liệu. Nếu then() nhận một Consumer tùy ý và chạy ngay, API lại có thể trở thành imperative.

Có thể tách:

~~~java
RuleSpec spec = rule()
    .when(condition)
    .then(actionSpec)
    .build();

RuleResult result = ruleEngine.evaluate(spec, context);
~~~

Engine đánh giá điều kiện, sau đó trả về action cần thực hiện hoặc một decision. Một executor riêng mới thực hiện side effect.

Tách evaluation và execution giúp:

- Kiểm thử quyết định mà không gọi hệ thống ngoài.
- Giải thích rule nào đã match.
- Ghi audit cho quyết định.
- Chạy dry-run.
- Kiểm tra quyền và giới hạn trước khi thực thi.
- Thay executor mà không thay DSL.

## 14. Tách mô tả hành động khỏi thực thi hành động

Một DSL pipeline có thể mô tả:

~~~java
PipelineSpec pipeline = pipeline()
    .readFrom("orders")
    .filter(eq("status", "PAID"))
    .map(select("id", "total"))
    .writeTo("paid-order-report")
    .build();
~~~

PipelineSpec mô tả các bước và quan hệ dữ liệu. Engine có thể kiểm tra source/target, kiểu dữ liệu, quyền và khả năng tối ưu trước khi chạy.

Nếu mỗi method ngay lập tức mở connection, đọc dữ liệu, ghi file hoặc gửi message, API không còn là mô tả pipeline mà là một chuỗi thao tác.

Có thể cung cấp hai API tách biệt:

~~~java
PipelineSpec spec = pipelineBuilder.build();
ValidationReport report = validator.validate(spec);
ExecutionPlan plan = planner.plan(spec);
ExecutionResult result = executor.run(plan);
~~~

Không nhất thiết mọi ứng dụng phải có bốn class riêng. Nhưng ranh giới trách nhiệm cần rõ: tạo đặc tả, kiểm tra, lập kế hoạch và thực thi.

## 15. Type-safe DSL và kiểm tra lỗi sớm

DSL có thể kiểm tra một số điều kiện ở compile time bằng kiểu Java:

~~~java
Condition condition = eq("age", 18)
    .and(gt("total", 100));
~~~

Nhưng nếu field được truyền bằng String, compiler không biết age là field của User hay total có kiểu số. Một API type-safe hơn có thể dùng field descriptor:

~~~java
record Field<T>(String name, Class<T> type) {}

final class UserFields {
    static final Field<String> STATUS =
        new Field<>("status", String.class);

    static final Field<Integer> AGE =
        new Field<>("age", Integer.class);
}
~~~

Factory generic:

~~~java
static <T> Condition eq(Field<T> field, T value) {
    return new EqualTo(field.name(), value);
}
~~~

Sử dụng:

~~~java
Condition condition = eq(UserFields.STATUS, "ACTIVE")
    .and(eq(UserFields.AGE, 18));
~~~

Kiểu giúp giảm lỗi nhầm field và value. Với field động hoặc schema chỉ có lúc runtime, vẫn cần validation runtime dựa trên metadata.

## 16. Static validation và semantic validation

Không phải mọi lỗi đều có thể phát hiện khi compile. Nên chia validation thành nhiều lớp:

| Lớp kiểm tra | Ví dụ | Thời điểm |
|---|---|---|
| Syntax/type | Method tồn tại, tham số đúng kiểu. | Compile time hoặc DSL parse time. |
| Structural | Không thiếu source, không có node rỗng. | Khi build specification. |
| Semantic | Field có tồn tại, operator tương thích kiểu. | Validation trước execution. |
| Authorization | Caller có quyền truy cập source/field/action không? | Trước khi thực thi. |
| Runtime | Resource tồn tại, backend còn khả dụng. | Trong execution. |

Ví dụ gt("status", 10) có thể hợp lệ về cú pháp Java nếu API nhận Object, nhưng sai ngữ nghĩa nếu status là string. Validator cần metadata để phát hiện lỗi trước khi sinh SQL.

Lỗi validation nên chỉ rõ:

- Node hoặc đường dẫn trong specification.
- Field và operator liên quan.
- Kiểu mong đợi và kiểu nhận được.
- Nguồn metadata dùng để kiểm tra.
- Cách sửa có thể thực hiện.

Không nên đợi tới lúc database trả lỗi khó hiểu nếu DSL có đủ thông tin để phát hiện sớm.

## 17. Không để DSL trở thành SQL hoặc script injection

Một DSL truy vấn không nên ghép chuỗi input vào câu SQL:

~~~java
String sql =
    "SELECT * FROM users WHERE name = '" + userInput + "'";
~~~

Đây là cách dễ tạo SQL injection. Thay vào đó, AST nên giữ giá trị như parameter:

~~~text
Condition:
  EqualTo(field = "name", value = userInput)

Compiled SQL:
  SELECT id, name FROM users WHERE name = ?

Parameters:
  [userInput]
~~~

Tên bảng, tên cột và toán tử không thể bind như giá trị thông thường. Chúng phải được chọn từ metadata hoặc allow-list, không được lấy trực tiếp từ input tùy ý.

Một engine an toàn cần:

- Parameterize mọi literal value.
- Allow-list source, field và operator.
- Kiểm tra quyền theo tenant và principal.
- Giới hạn số node, độ sâu AST, số join và số điều kiện.
- Áp dụng timeout và giới hạn tài nguyên.
- Không cho callback tùy ý truy cập database trong lúc validation.
- Không tiết lộ secret trong diagnostic hoặc rendered query.

DSL không tự bảo đảm an toàn chỉ vì nó có API fluent. Bảo mật đến từ grammar, type checking, authorization và cách compiler tạo lệnh backend.

## 18. Chuẩn hóa và tối ưu đặc tả

Khi specification được biểu diễn thành AST, engine có thể áp dụng phép biến đổi có kiểm soát:

- Flatten các node AND lồng nhau.
- Loại bỏ node điều kiện trùng nếu semantics cho phép.
- Chuẩn hóa tên field hoặc kiểu literal.
- Đẩy predicate gần nguồn dữ liệu hơn.
- Chuyển biểu thức thành dạng backend có thể thực thi.
- Kiểm tra điều kiện luôn false hoặc luôn true.

Ví dụ:

~~~text
AND(
  EqualTo(status, "PAID"),
  AND(
    GreaterThan(total, 100),
    EqualTo(status, "PAID")
  )
)
~~~

Có thể chuẩn hóa thành:

~~~text
AND(
  EqualTo(status, "PAID"),
  GreaterThan(total, 100)
)
~~~

Việc loại bỏ predicate trùng chỉ an toàn nếu predicate thuần, cùng context và không có side effect. Nếu AST chứa callback hoặc function không được kiểm soát, optimizer không thể tùy tiện reorder hay loại bỏ.

Mọi phép tối ưu cần giữ nguyên semantics, bao gồm null handling, short-circuit, error behavior và thứ tự có ý nghĩa.

## 19. Error model và trạng thái của Builder

Builder nên phân biệt:

- Lỗi do gọi API sai thứ tự hoặc thiếu field bắt buộc.
- Lỗi cấu trúc của specification.
- Lỗi ngữ nghĩa do metadata không tương thích.
- Lỗi quyền truy cập.
- Lỗi runtime trong lúc engine thực thi.

Không nên biến mọi lỗi thành IllegalStateException chung chung. Có thể dùng exception hoặc ValidationIssue có code ổn định để caller xử lý.

Một Builder cũng cần quy định sau build() có được tiếp tục sử dụng hay không:

- Có thể build nhiều lần, mỗi lần tạo snapshot mới.
- Có thể chuyển sang trạng thái frozen và từ chối sửa tiếp.
- Có thể dùng builder factory để tạo builder mới từ specification cũ.

Hãy chọn một semantics và kiểm thử. Nếu build() trả object chia sẻ list mutable của Builder, lần sửa tiếp theo có thể làm thay đổi specification đã tạo.

## 20. Điều kiện có thể compose nhưng không phải mọi rule đều cộng dồn

Các predicate thường có thể kết hợp bằng AND/OR. Nhưng các rule nghiệp vụ có thể có xung đột:

~~~text
Rule A: nếu region = VN thì allow export
Rule B: nếu account = SUSPENDED thì deny export
~~~

Nếu cả hai cùng match, kết quả không thể được xác định chỉ bằng AND hoặc OR. DSL cần policy combining semantics:

- Deny overrides.
- Permit overrides.
- First applicable.
- Priority order.
- Conflict error.

Không nên mặc định rule được thêm sau sẽ thắng nếu thứ tự đó không phải một phần hợp đồng. Nếu thứ tự có ý nghĩa, hãy biểu diễn priority rõ ràng và cung cấp explain result.

## 21. Khi nào nên dùng lambda, khi nào nên dùng AST?

| Nhu cầu | Lambda/Predicate | AST/Specification |
|---|---|---|
| Logic cục bộ, thực thi trong Java | Phù hợp | Có thể quá nặng |
| Dễ viết với domain object | Rất tốt | Cần field descriptor |
| Inspect hoặc in lại đặc tả | Hạn chế | Tốt |
| Serialize/persist đặc tả | Khó nếu lambda không serializable | Có thể nếu node là dữ liệu |
| Translate sang SQL hoặc backend khác | Khó | Phù hợp |
| Optimize/reorder | Không an toàn nếu không biết lambda thuần | Có thể với semantics rõ |
| Kiểm tra quyền/field trước execution | Khó | Thuận lợi |
| Cho phép người dùng cấu hình ngoài ứng dụng | Hạn chế | Phù hợp hơn |

Có thể hỗ trợ cả hai nhưng phải phân biệt rõ. Lambda chỉ nên được chấp nhận ở những extension point mà engine không cần introspection hoặc tối ưu; nếu cho phép, cần quy định purity, timeout và quyền truy cập.

## 22. Kiểm thử fluent API và semantics

Một API DSL cần được kiểm thử ở cả cú pháp lẫn kết quả:

### API ergonomics

- Method name có dễ đoán không?
- Chaining có thể đọc như một đặc tả không?
- Kiểu trả về có dẫn người dùng tới bước hợp lệ tiếp theo không?
- Có overload gây mơ hồ không?
- Có thể tạo trạng thái không hợp lệ một cách dễ dàng không?

### Builder contract

- Giá trị bắt buộc được kiểm tra.
- Default được áp dụng đúng.
- Collection được copy.
- build() không thực hiện I/O.
- Specification không bị thay đổi khi Builder tiếp tục dùng.
- Repeated build() có semantics xác định.

### Condition semantics

- AND, OR, NOT và grouping đúng.
- Null/UNKNOWN được xử lý đúng.
- Predicate không có side effect.
- Rule conflict theo đúng combining policy.
- Optimizer giữ nguyên semantics.

### Engine integration

- Specification được validate trước execution.
- Compiler dùng parameter binding.
- Field và operator được allow-list.
- Backend nhận đúng query/plan.
- Execution timeout và error mapping đúng.
- Dry-run không tạo side effect.

Snapshot test có thể giúp kiểm tra AST hoặc execution plan được tạo từ một chuỗi fluent call. Tuy nhiên, snapshot không thay thế test kết quả ngữ nghĩa và test bảo mật.

## 23. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Nghĩ method chaining đồng nghĩa khai báo | Side effect có thể xảy ra ngay trong lời gọi. | Tách specification khỏi execution. |
| Builder gọi database trong build() | Khó test và không thể dry-run. | build() chỉ tạo value object. |
| Chỉ lưu Predicate lambda | Không inspect, serialize hoặc tối ưu được. | Dùng AST khi cần engine hiểu điều kiện. |
| Cho phép callback tùy ý trong condition | Side effect và thứ tự đánh giá khó kiểm soát. | Giữ predicate thuần hoặc tách extension point. |
| Dùng string cho mọi field/operator | Lỗi kiểu chỉ xuất hiện runtime, dễ injection. | Field descriptor và allow-list. |
| Không định nghĩa precedence AND/OR | Cùng biểu thức có thể bị hiểu khác nhau. | AST grouping và method allOf/anyOf. |
| Không định nghĩa null semantics | Kết quả lọc/policy không nhất quán. | Chọn Boolean hoặc three-valued logic rõ ràng. |
| Builder giữ collection mutable | Specification có thể đổi sau build(). | Copy sâu hoặc dùng cấu trúc immutable. |
| Tối ưu predicate có side effect | Kết quả thay đổi khi reorder/short-circuit. | Chỉ tối ưu biểu thức thuần. |
| Gộp evaluate và execute | Khó dry-run, audit và kiểm tra quyền trước side effect. | Tách decision/plan khỏi executor. |

## 24. Quy trình thiết kế một fluent DSL

1. **Xác định miền:** người dùng đang mô tả query, policy, pipeline, workflow hay cấu hình?
2. **Chọn vocabulary:** dùng tên field, operator, action và quan hệ quen thuộc trong miền.
3. **Định nghĩa grammar:** quy định lời gọi nào hợp lệ và thứ tự bắt buộc.
4. **Chọn mô hình dữ liệu:** Builder tạo specification immutable hay AST?
5. **Thiết kế condition:** biểu diễn AND/OR/NOT, grouping, null và unknown.
6. **Tách các giai đoạn:** build, validate, normalize, plan và execute.
7. **Kiểm tra kiểu và quyền:** field, operator, source, action và tenant scope.
8. **Định nghĩa side effect boundary:** chỉ executor thực hiện hành động có tác động bên ngoài.
9. **Quy định semantics:** default, precedence, conflict, error và evaluation order.
10. **Kiểm thử:** API ergonomics, AST, validation, optimization, backend và failure cases.
11. **Tài liệu hóa:** cung cấp ví dụ, diagnostic và cách giải thích đặc tả.
12. **Theo dõi khi vận hành:** đo thời gian build/validation/execution và ghi lại plan an toàn.

## Ghi nhớ

Fluent API là phong cách chaining; Builder là mẫu tạo đối tượng; DSL là vocabulary, grammar và semantics của một miền. Ba yếu tố này có thể phối hợp để tạo API khai báo, nhưng chaining đẹp không đủ. API thực sự mang tính khai báo khi nó tạo specification hoặc AST có cấu trúc, cho phép kiểm tra và hợp thành điều kiện, tách build khỏi execution, giữ predicate thuần và xác định rõ precedence, null, conflict cùng side-effect boundary. Builder nên tạo value object bất biến; engine mới đánh giá và thực thi. Nhờ đó đặc tả có thể được kiểm tra, giải thích, tối ưu, kiểm thử và chuyển giữa các backend mà không buộc người dùng chỉ đạo từng bước xử lý.
