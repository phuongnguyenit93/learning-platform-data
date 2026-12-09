# Biểu diễn đặc tả như dữ liệu thay vì thực thi ngay khi dựng

Một DSL (*Domain-Specific Language*) có thể cho phép người dùng mô tả truy vấn, quy tắc, workflow hoặc trạng thái mong muốn bằng các lời gọi hàm quen thuộc. Khi thiết kế DSL, cần quyết định lời gọi đó sẽ thực hiện công việc ngay lập tức hay tạo ra một mô tả có thể kiểm tra và thực thi sau.

Nếu DSL thực thi ngay trong lúc dựng, mỗi lời gọi thường tạo tác dụng phụ hoặc tính toán kết quả ngay. Cách này đơn giản cho thao tác nhỏ, nhưng khó phân tích toàn bộ ý định, tối ưu, kiểm tra trước khi chạy, lưu lại, gửi sang executor khác hoặc giải thích vì sao kết quả được tạo.

Nếu DSL biểu diễn đặc tả thành dữ liệu, các lời gọi builder tạo ra một cấu trúc như AST (*Abstract Syntax Tree*) hoặc query plan. Cấu trúc đó mô tả **cần làm gì**, còn một giai đoạn riêng quyết định **thực hiện như thế nào và khi nào**. Hệ thống có thể kiểm tra kiểu, xác thực capability, tối ưu, chuyển sang dialect khác, ghi log, lưu hoặc thực thi đặc tả sau khi người dùng hoàn tất việc dựng.

Đây là một kỹ thuật quan trọng trong lập trình khai báo: tách việc mô tả ý định khỏi việc thực hiện ý định.

## 1. Hai cách hiểu một lời gọi DSL

Xét một API có cú pháp:

```java
query.from("orders")
    .where("status = 'PAID'")
    .select("order_id", "total");
```

Nhìn vào bề mặt, ta chưa biết lời gọi này đang làm gì. Có hai thiết kế rất khác nhau.

**Thực thi ngay (eager execution):** `from` mở kết nối hoặc tải dữ liệu, `where` lọc kết quả, `select` chiếu các cột và có thể trả dữ liệu ngay. Mỗi bước phụ thuộc vào kết quả bước trước.

**Dựng đặc tả (deferred/staged execution):** các lời gọi tạo node mô tả nguồn `orders`, predicate `status = PAID` và projection gồm `order_id`, `total`. Chưa có truy vấn nào được gửi tới database. Một lệnh riêng như `execute()` hoặc `compile()` mới chuyển đặc tả sang giai đoạn tiếp theo.

```mermaid
flowchart LR
    A[DSL builder calls] --> B[Specification / AST]
    B --> C[Validate]
    C --> D[Normalize and optimize]
    D --> E[Plan or compile]
    E --> F[Executor]
    F --> G[Result]
```

Điểm khác biệt nằm ở ranh giới thực thi. Khi builder chỉ tạo dữ liệu, người gọi có thể xem, kiểm tra, biến đổi hoặc lưu đặc tả trước khi bất kỳ truy vấn hay tác dụng phụ nào xảy ra.

## 2. Đặc tả là dữ liệu có cấu trúc

Một đặc tả không nên chỉ là chuỗi chứa câu lệnh. Nó có thể được biểu diễn thành các node có kiểu:

- `TableScan("orders")`: đọc nguồn dữ liệu.
- `Filter(predicate)`: giữ các hàng thỏa điều kiện.
- `Project(fields)`: chọn các trường đầu ra.
- `Join(left, right, condition)`: kết hợp hai nguồn.
- `Sort(input, keys)`: sắp xếp kết quả.
- `Limit(input, count)`: giới hạn số hàng.

Ví dụ cấu trúc:

```text
Project(
  input = Filter(
    input = TableScan("orders"),
    predicate = Equal(Column("status"), Literal("PAID"))
  ),
  fields = [Column("order_id"), Column("total")]
)
```

Đây là một cây dữ liệu mô tả phép biến đổi. Nó chưa đọc bảng, chưa mở connection và chưa trả hàng dữ liệu nào.

### 2.1. AST khác với chuỗi lệnh

Với chuỗi SQL, muốn tìm mọi điều kiện lọc hoặc đổi thứ tự phép toán, hệ thống phải parse lại văn bản. Với AST, predicate và projection đã là các node riêng, có kiểu và quan hệ cha-con rõ ràng.

AST giúp:

- Duyệt cấu trúc mà không phải phân tích chuỗi tùy ý.
- Kiểm tra tên cột, kiểu dữ liệu và toán tử.
- Phát hiện điều kiện trùng hoặc mâu thuẫn.
- Chuẩn hóa biểu thức và tối ưu an toàn.
- Tạo diagnostic gắn với node cụ thể.
- Sinh SQL, biểu thức logic hoặc execution plan khác nhau.

Chuỗi vẫn hữu ích ở biên nhập/xuất, nhưng cấu trúc nội bộ nên đủ giàu để biểu diễn semantics mà DSL cam kết.

### 2.2. Đặc tả có thể được duyệt như dữ liệu

Khi đặc tả là object, một công cụ có thể in cây, đếm số phép join, tìm những predicate truy cập trường nhạy cảm, ước lượng độ phức tạp hoặc kiểm tra xem query có giới hạn kết quả chưa. Các phân tích này không cần chạy query thật.

## 3. Phân biệt xây dựng, biên dịch và thực thi

Một DSL có thể có nhiều giai đoạn với trách nhiệm riêng:

| Giai đoạn | Nhiệm vụ | Có tác dụng phụ nghiệp vụ không? |
|---|---|---|
| Build/construct | Tạo object đặc tả từ lời gọi DSL | Thường không |
| Parse | Chuyển văn bản DSL thành AST | Không, nếu parser thuần |
| Validate | Kiểm tra cấu trúc, kiểu, quyền và capability tĩnh | Thường không |
| Normalize | Đưa các cách viết tương đương về dạng chuẩn | Không |
| Optimize | Biến đổi kế hoạch nhưng giữ semantics | Không nên |
| Plan/compile | Chọn operator và sinh biểu diễn cho executor | Thường chưa chạy nghiệp vụ |
| Execute | Thực hiện truy vấn, rule hoặc action | Có thể có |
| Commit/publish | Xác nhận thay đổi hoặc phát kết quả ra ngoài | Có |

Ranh giới này giúp người dùng biết chính xác lúc nào dữ liệu được đọc, tài nguyên được cấp phát hoặc trạng thái bên ngoài bị thay đổi.

### 3.1. Không phải mọi giai đoạn đều cần tách thành API công khai

Một thư viện nhỏ có thể chỉ cung cấp `build()` và `execute()`, nhưng nội bộ vẫn nên giữ ranh giới giữa validation, planning và execution. Khi hệ thống lớn lên, các giai đoạn này có thể được mở ra thành API riêng.

### 3.2. Tên phương thức phải thể hiện thời điểm thực thi

Tên như `where`, `select`, `join` thường biểu thị việc bổ sung một phép toán vào đặc tả. Tên như `execute`, `collect`, `subscribe`, `commit` hoặc `publish` báo hiệu một ranh giới thực thi hoặc tác dụng phụ.

Không nên để một method có tên như `filter()` âm thầm truy vấn mạng hoặc ghi database. Nếu method có thể chạy I/O, tên và tài liệu cần làm rõ điều đó.

## 4. Một AST có kiểu trong Java

Có thể dùng sealed interface và record để mô hình hóa một tập node hữu hạn. Ví dụ sau dùng Java 17 trở lên:

```java
sealed interface Expr
    permits Column, Literal, Equal, GreaterThan, And {}

record Column(String name) implements Expr {}

record Literal(Object value) implements Expr {}

record Equal(Expr left, Expr right) implements Expr {}

record GreaterThan(Expr left, Expr right) implements Expr {}

record And(Expr left, Expr right) implements Expr {}
```

Một predicate có thể được dựng như dữ liệu:

```java
Expr paidOrder = new And(
    new Equal(new Column("status"), new Literal("PAID")),
    new GreaterThan(new Column("total"), new Literal(0))
);
```

Biểu thức trên chưa kiểm tra database. Nó chỉ tạo object mô tả điều kiện. Một validator có thể xác minh cột `status` tồn tại và kiểu của `total` có thể so sánh với literal số.

### 4.1. Builder API che chi tiết AST

Người dùng không nhất thiết phải tự tạo node:

```java
PredicateSpec predicate = allOf(
    eq(column("status"), value("PAID")),
    gt(column("total"), value(0))
);
```

Các hàm `allOf`, `eq`, `column`, `value` tạo object bất biến bên dưới. Builder giúp DSL dễ đọc; AST giữ cấu trúc có thể phân tích.

### 4.2. Dùng kiểu cụ thể thay cho Object khi có thể

Ví dụ trên dùng `Object` cho literal để giữ ngắn gọn, nhưng một implementation thực tế nên có kiểu literal rõ hơn như `StringLiteral`, `DecimalLiteral`, `BooleanLiteral`, `TimestampLiteral` hoặc một `TypedValue`. Nhờ đó, type checker có thể phát hiện sai kiểu trước runtime.

## 5. Typed DSL: để kiểu dữ liệu bảo vệ cấu trúc đặc tả

DSL có kiểu có thể ngăn một số cấu trúc sai ngay khi compile. Ví dụ, một query builder có thể phân biệt nguồn dữ liệu, biểu thức boolean và biểu thức giá trị:

```java
interface ValueExpr<T> {}

interface PredicateExpr extends ValueExpr<Boolean> {}

record Eq<T>(ValueExpr<T> left, ValueExpr<T> right)
        implements PredicateExpr {}
```

Với chữ ký này, `Eq<T>` yêu cầu hai vế cùng kiểu T. Người dùng khó tạo biểu thức so sánh `String` với `Integer` nếu builder không cung cấp phép chuyển đổi tương ứng.

### 5.1. Type checking ở compile-time và validation runtime

Type system của Java chỉ kiểm tra những gì API có thể biểu diễn. Schema database có thể thay đổi, tên cột có thể đến từ cấu hình hoặc DSL có thể được tải từ file. Vì vậy, vẫn cần runtime validation đối với metadata thực tế.

Một thiết kế tốt kết hợp:

- Generic types để ngăn cấu trúc sai ở compile-time.
- Schema metadata để xác minh cột và kiểu thật.
- Runtime validation để kiểm tra quyền, capability và giới hạn theo môi trường.

### 5.2. Type erasure và kiểu miền

Java generic bị type erasure ở runtime. Nếu executor cần biết kiểu dữ liệu thật để bind hoặc sinh SQL, DSL phải giữ type token, metadata hoặc schema reference rõ ràng; không thể luôn suy ra từ generic parameter lúc chạy.

## 6. Ví dụ query DSL không truy vấn khi dựng

Một query specification có thể chứa source, predicate và projection:

```java
record QuerySpec(
    String source,
    List<String> selectedFields,
    Expr predicate
) {}

QuerySpec spec = new QuerySpec(
    "orders",
    List.of("order_id", "total"),
    new Equal(new Column("status"), new Literal("PAID"))
);
```

Tạo `spec` chỉ cấp phát object. Chưa có SQL được gửi tới database. Executor có thể nhận object này ở bước sau:

```java
QueryPlan plan = planner.plan(spec, schemaRegistry);
List<Row> rows = executor.execute(plan, connection);
```

Tên API `planner` và `executor` là ví dụ. Điểm quan trọng là builder không nắm connection và không thực thi I/O trong lúc cấu trúc đặc tả.

### 6.1. Có thể in hoặc inspect đặc tả

```java
String debugView = specPrinter.print(spec);
```

`debugView` có thể trình bày query ở dạng dễ đọc. Đây là biểu diễn phục vụ quan sát, không nhất thiết là định dạng serialization ổn định. Không nên dùng chuỗi debug làm cache key hoặc giao thức lưu trữ nếu không có hợp đồng versioning.

### 6.2. Một đặc tả có thể có nhiều executor

Cùng một `QuerySpec` có thể được:

- Sinh thành SQL cho PostgreSQL.
- Sinh thành SQL cho một DBMS khác nếu semantics tương thích.
- Chuyển thành pipeline xử lý trong bộ nhớ.
- Chuyển thành remote query gửi tới analytics service.

Điều này chỉ đúng khi các executor hỗ trợ đủ capability và có ngữ nghĩa tương đương cho những operator được dùng.

## 7. Deferred execution và thời điểm dữ liệu được đọc

Deferred execution nghĩa là xây dựng pipeline hoặc đặc tả trước, thực thi sau. Thời điểm thực thi có ảnh hưởng đến trạng thái dữ liệu được quan sát.

Ví dụ:

```java
QuerySpec spec = query()
    .from("orders")
    .where(eq(column("status"), value("PAID")))
    .select("order_id", "total");

// Giữa hai bước, database có thể thay đổi.

List<Row> result = executor.execute(spec);
```

Dữ liệu được đọc tại thời điểm `execute`, không phải thời điểm gọi `where`. Nếu cần snapshot nhất quán, executor phải thực thi trong transaction hoặc snapshot phù hợp. Việc giữ đặc tả lâu không tự giữ snapshot dữ liệu.

### 7.1. Specification immutable

Đặc tả bất biến giúp:

- Dùng lại an toàn giữa nhiều thread.
- Tính hash hoặc cache key ổn định hơn.
- So sánh hai phiên bản đặc tả.
- Tránh thay đổi bất ngờ sau validation.
- Chia sẻ giữa compiler và executor.

Nếu builder mutable để thuận tiện, nên tạo immutable specification khi `build()` hoàn tất. Sau đó, executor không được thay đổi object đầu vào.

### 7.2. Reuse không có nghĩa là reuse kết quả

Có thể thực thi cùng một specification nhiều lần. Nhưng mỗi lần có thể đọc dữ liệu khác nhau, dùng quyền khác nhau hoặc chạy trên transaction khác nhau. Muốn kết quả có thể tái lập, cần đóng băng cả dữ liệu snapshot, tham số, schema và execution context liên quan.

## 8. Java Stream: lazy pipeline nhưng không đồng nghĩa AST độc lập

Java Stream minh họa một phần ý tưởng deferred execution:

```java
Stream<Order> paidOrders = orders.stream()
    .filter(Order::isPaid)
    .map(Order::normalize);

// Intermediate operations chưa duyệt dữ liệu.

List<Order> result = paidOrders.toList();
```

Các intermediate operation như `filter` và `map` thường lazy; terminal operation như `toList`, `count` hoặc `forEach` kích hoạt pipeline.

Tuy nhiên, Java Stream không tự động là một AST có thể inspect hoặc serialize theo cách một DSL query object có thể làm. Lambda như `Order::isPaid` thường là executable code; Stream API không cung cấp hợp đồng chung để phân tích nội dung logic của lambda, dịch nó sang SQL hoặc gửi sang remote executor.

Vì vậy cần phân biệt:

- **Lazy computation:** trì hoãn việc chạy cho đến terminal operation.
- **Specification as data:** biểu diễn logic bằng node dữ liệu có cấu trúc để có thể inspect, validate, transform hoặc serialize.

Một DSL có thể dùng cú pháp builder tương tự Stream nhưng vẫn cần expression object riêng nếu muốn phân tích ý định thay vì chỉ lưu lambda.

## 9. Expression tree so với lambda executable

Giả sử cần mô tả điều kiện `age >= 18`.

Lambda Java:

```java
Predicate<Person> adult = person -> person.age() >= 18;
```

Expression data:

```java
Expr adultExpression = new GreaterThan(
    new Column("age"),
    new Literal(17)
);
```

Lambda có thể được gọi trực tiếp với object `Person`, nhưng không có API chuẩn để lấy lại cấu trúc biểu thức bên trong. Expression tree mô tả rõ cột, toán tử và literal; compiler có thể kiểm tra nó và sinh SQL tương ứng.

### 9.1. Khi nào lambda vẫn là lựa chọn tốt?

Nếu logic chỉ chạy trong cùng JVM, cần gọi trực tiếp method nghiệp vụ và không cần inspect hoặc chuyển sang executor khác, lambda thường đơn giản hơn. Không nên tạo AST chỉ vì mọi thứ có thể biểu diễn thành AST.

### 9.2. Khi nào cần expression data?

Expression data phù hợp khi cần:

- Sinh query cho database.
- Lưu rule và chạy lại sau.
- Kiểm tra hoặc giải thích policy.
- Tối ưu biểu thức.
- Chuyển cùng đặc tả sang nhiều executor.
- Gửi đặc tả qua process hoặc network.
- Áp dụng whitelist và giới hạn an toàn.

## 10. Interpreter: thực thi AST bằng một engine riêng

Khi đặc tả là dữ liệu, một interpreter có thể duyệt node và tính kết quả. Ví dụ với AST số học nhỏ:

```java
sealed interface ArithmeticExpr
    permits NumberLiteral, Add, Multiply {}

record NumberLiteral(long value) implements ArithmeticExpr {}
record Add(ArithmeticExpr left, ArithmeticExpr right)
    implements ArithmeticExpr {}
record Multiply(ArithmeticExpr left, ArithmeticExpr right)
    implements ArithmeticExpr {}

static long evaluate(ArithmeticExpr expr) {
    return switch (expr) {
        case NumberLiteral n -> n.value();
        case Add a -> evaluate(a.left()) + evaluate(a.right());
        case Multiply m -> evaluate(m.left()) * evaluate(m.right());
    };
}
```

Đây là ví dụ Java 21 vì pattern matching for switch đã được chuẩn hóa ở Java 21. Nếu dùng Java 17, có thể triển khai bằng `instanceof` pattern hoặc visitor. `long` có semantics overflow của Java; nếu miền nghiệp vụ cần phát hiện overflow, evaluator phải dùng `Math.addExact`/`multiplyExact` hoặc kiểu số khác.

AST có thể được thực thi bằng nhiều cách:

- Interpreter duyệt node trực tiếp.
- Compiler chuyển AST thành bytecode hoặc mã máy.
- Translator chuyển AST sang SQL hoặc một DSL khác.
- Planner tạo operator graph cho engine phân tán.

Việc chọn cách nào là trách nhiệm của executor; đặc tả không cần chứa thuật toán thực thi.

## 11. Validate trước khi execute

Tách đặc tả khỏi thực thi cho phép kiểm tra trước khi chạm tài nguyên.

Các bước validation có thể gồm:

1. Cấu trúc AST hợp lệ và không có node thiếu trường.
2. Tên bảng, cột, rule hoặc resource tồn tại.
3. Kiểu của các toán hạng tương thích.
4. Toán tử và hàm có trong capability profile.
5. Người gọi có quyền dùng nguồn dữ liệu và effect yêu cầu.
6. Độ sâu cây, số node, số join và giới hạn truy vấn nằm trong quota.
7. Đặc tả không chứa effect bị cấm trong execution mode hiện tại.

Ví dụ, một query chỉ đọc có thể bị từ chối nếu AST chứa `Delete`, `Update` hoặc function có side effect. Từ chối ở giai đoạn validation giúp tránh trường hợp đã chạy một phần rồi mới phát hiện không được phép.

### 11.1. Validation không thay thế runtime enforcement

Quyền truy cập, quota hoặc trạng thái tài nguyên có thể thay đổi giữa validation và execution. Executor vẫn cần kiểm tra lại các điều kiện động tại thời điểm thực thi. Validation tĩnh không phải giấy phép vĩnh viễn.

### 11.2. Diagnostic nên trỏ về node nguồn

Nếu AST được tạo từ DSL text, mỗi node nên giữ source range hoặc origin metadata. Khi validator phát hiện `unknown column`, nó có thể báo chính xác vị trí biểu thức đã tạo node đó.

## 12. Normalize và optimize đặc tả trước khi thực thi

Khi logic đã là cấu trúc, optimizer có thể biến đổi cây mà không phải sửa chuỗi bằng thao tác text.

Ví dụ:

```text
Filter(
  Filter(TableScan("orders"), status = "PAID"),
  total > 0
)
```

có thể chuẩn hóa thành:

```text
Filter(
  TableScan("orders"),
  AND(status = "PAID", total > 0)
)
```

Một số phép biến đổi có thể gồm:

- Gộp nhiều filter.
- Loại bỏ phép chiếu không được dùng.
- Constant folding.
- Loại bỏ node identity.
- Đẩy predicate gần nguồn dữ liệu hơn khi semantics cho phép.
- Chọn thứ tự join hoặc operator implementation.

### 12.1. Tối ưu phải bảo toàn semantics

Không phải phép biến đổi nhìn có vẻ tương đương về mặt cú pháp đều an toàn. SQL có three-valued logic; floating-point có sai số; biểu thức có thể có side effect hoặc lỗi quan sát được. Optimizer chỉ được áp dụng luật đã được xác định cho loại node và execution model tương ứng.

### 12.2. Giữ bản gốc và bản tối ưu

Đối với chẩn đoán, debug hoặc audit, có thể giữ specification gốc và tạo optimized plan riêng. Không nên ghi đè đặc tả authoring bằng AST đã tối ưu vì người dùng cần xem ý định ban đầu và nguồn của mỗi node.

## 13. Query plan là một giai đoạn sau specification

Specification mô tả ý định ở mức miền: lọc đơn hàng đã thanh toán, nhóm theo khách hàng, tính tổng doanh thu. Query plan mô tả cách executor dự định thực hiện: index scan, hash join, sort, aggregate hoặc remote exchange.

```mermaid
flowchart TD
    A[Domain specification] --> B[Type and semantic validation]
    B --> C[Logical plan]
    C --> D[Logical optimization]
    D --> E[Physical planning]
    E --> F[Physical operators]
    F --> G[Execution]
```

Tách hai lớp giúp cùng một specification có thể được lập kế hoạch khác nhau theo database statistics, index, partition, worker availability hoặc executor capability.

### 13.1. Specification không nên chứa chi tiết vật lý quá sớm

Nếu người viết DSL phải chọn `HashJoin` hay `NestedLoopJoin` trong mọi query, họ đang mô tả cách thực hiện thay vì ý định. Có thể cho phép hint khi cần, nhưng hint nên tách khỏi semantics bắt buộc và executor có thể từ chối hoặc bỏ qua theo hợp đồng.

### 13.2. Logical plan và physical plan

Logical plan giữ ý nghĩa phép toán độc lập với cách triển khai. Physical plan chọn operator, thứ tự và tài nguyên cụ thể. Cả hai đều là dữ liệu có thể inspect; chỉ physical executor mới thực hiện công việc thực tế.

## 14. Serialization và lưu đặc tả để thực thi sau

Nếu specification chỉ là object trong bộ nhớ, nó có thể được lưu hoặc truyền qua process bằng serialization. Điều này hữu ích cho:

- Lưu rule và workflow.
- Chạy lại báo cáo theo lịch.
- Gửi query đến worker khác.
- Audit đặc tả đã được phê duyệt.
- So sánh revision và tái lập execution.

Một biểu diễn JSON minh họa:

```json
{
  "language": "report-query",
  "version": 2,
  "node": {
    "type": "filter",
    "input": {"type": "scan", "source": "orders"},
    "predicate": {
      "type": "eq",
      "left": {"type": "column", "name": "status"},
      "right": {"type": "string", "value": "PAID"}
    }
  }
}
```

### 14.1. Versioning schema

Khi node mới hoặc field mới được thêm, định dạng serialization cần version. Decoder phải biết cách xử lý version cũ: hỗ trợ trực tiếp, migrate hoặc từ chối với diagnostic rõ.

Không nên serialize Java object bằng cơ chế phụ thuộc class nội bộ rồi coi đó là format lâu dài. Một wire format có schema và version rõ thường phù hợp hơn cho lưu trữ và giao tiếp giữa phiên bản khác nhau.

### 14.2. Serialization không có nghĩa đặc tả an toàn

Một JSON AST có thể chứa function ID, resource reference hoặc biểu thức nguy hiểm. Decoder phải xác thực schema, giới hạn kích thước/độ sâu, whitelist node type và kiểm tra authorization trước execution.

Không deserialize object tùy ý từ nguồn không tin cậy bằng cơ chế có thể khởi tạo class hoặc gọi code ngoài dự kiến.

## 15. Builder API: tạo cấu trúc rõ và bất biến

Builder giúp người dùng tạo specification mà không phải thao tác trực tiếp với constructor của từng AST node.

Ví dụ API giả định:

```java
QuerySpec spec = Query.from(Orders.TABLE)
    .where(Orders.STATUS.eq("PAID"))
    .where(Orders.TOTAL.gt(Money.of("0", "VND")))
    .select(Orders.ID, Orders.TOTAL)
    .build();
```

Các lời gọi `where` trả về builder mới hoặc cập nhật builder mutable; `build()` tạo specification bất biến. Cách triển khai nên nhất quán và không thực hiện truy vấn trong lúc build.

### 15.1. Immutable builder

Builder bất biến có thể trả về builder mới sau mỗi lời gọi. Cách này hỗ trợ chia sẻ an toàn và tránh trạng thái bị sửa từ nhiều nơi, nhưng có thể tạo thêm object trung gian. Với DSL lớn, có thể dùng builder mutable nội bộ rồi đóng băng tại `build()`.

### 15.2. Không để builder giữ resource đang mở

Builder không nên mở connection, giữ transaction, subscribe vào stream hoặc chiếm lock chỉ để tạo đặc tả. Resource chỉ được cấp phát ở giai đoạn execute/subscribe/commit và phải có lifecycle rõ.

### 15.3. API fluent không tự động là declarative

Một chuỗi lời gọi fluent có thể vẫn là imperative nếu mỗi lời gọi thực hiện tác dụng phụ ngay. Declarative hay không phụ thuộc semantics của API, không phụ thuộc việc nó dùng dấu chấm và method chaining.

## 16. Tách specification khỏi execution context

Đặc tả mô tả phép tính hoặc ý định. Execution context cung cấp những gì cần để thực thi:

- Connection hoặc session.
- Tenant và security principal.
- Transaction manager.
- Clock hoặc thời điểm tham chiếu.
- Quota, timeout và cancellation token.
- Executor capability profile.
- Metrics, tracing và audit context.

Không nên nhúng credential hoặc connection object vào specification. Cùng một specification có thể được thực thi trong nhiều context khác nhau; quyền và tài nguyên phải được cấp tại thời điểm chạy.

### 16.1. Parameter binding

Giá trị thay đổi giữa các lần chạy nên được biểu diễn bằng parameter node thay vì nối vào chuỗi:

```text
Filter(
  TableScan("orders"),
  Equal(Column("customer_id"), Parameter("customerId", Long))
)
```

Khi execute, context cung cấp `customerId`. Parameter binding giúp tái sử dụng plan và tránh SQL injection. Tên bảng/cột thường là identifier, không thể thay bằng bind parameter như literal; identifier phải được resolve từ schema/allowlist và quote theo dialect.

## 17. Composition: kết hợp đặc tả mà không chạy chúng

Khi đặc tả là dữ liệu, có thể tạo specification con rồi hợp thành specification lớn:

```java
PredicateSpec isPaid = eq(column("status"), value("PAID"));
PredicateSpec isLarge = gt(column("total"), value(1_000_000));

QuerySpec report = query("orders")
    .where(and(isPaid, isLarge))
    .select("order_id", "total")
    .build();
```

`isPaid` và `isLarge` là dữ liệu có thể tái sử dụng. Chúng chưa truy cập nguồn. Một compiler có thể gộp chúng, kiểm tra kiểu hoặc thêm điều kiện tenant trước khi execute.

### 17.1. Composition cần quy tắc rõ

Khi ghép hai specification, cần xác định:

- Ghép bằng AND hay OR?
- Có giữ thứ tự operator không?
- Hai nguồn có cùng schema/type environment không?
- Có trùng projection hoặc alias không?
- Có xung đột limit/order không?
- Origin và source range của node mới được giữ thế nào?

Không nên ghép chuỗi SQL hoặc DSL text bằng nối chuỗi tùy tiện. Hãy ghép AST theo phép toán được định nghĩa.

### 17.2. Thêm policy ở một lớp composition

Một ứng dụng có thể thêm predicate tenant hoặc authorization vào specification trước khi gửi executor. Tuy nhiên, security predicate phải được thêm ở một boundary đáng tin cậy và executor vẫn cần kiểm tra quyền. Không để caller tự bỏ điều kiện bảo vệ bằng cách gửi AST tùy ý.

## 18. An toàn: AST dữ liệu vẫn cần được kiểm soát

Biểu diễn đặc tả thành dữ liệu không tự động làm nó an toàn. Một AST có thể yêu cầu đọc bảng nhạy cảm, gọi function có effect hoặc tạo truy vấn rất tốn tài nguyên.

Các biện pháp nên có:

- Whitelist node type và operator được hỗ trợ.
- Resolve table/column/function qua schema registry có kiểm soát.
- Bind literal values thay vì nối chuỗi.
- Kiểm tra tenant, authorization và effect tại server.
- Giới hạn node count, depth, recursion, join count và query timeout.
- Từ chối function không thuần hoặc side effect không được phép.
- Giữ audit record của specification và execution context.
- Không tin metadata capability do client tự khai báo.

### 18.1. Denial of service qua đặc tả lớn

Một AST hợp lệ vẫn có thể rất sâu, rất rộng hoặc tạo Cartesian product lớn. Parser và validator cần giới hạn kích thước; planner cần quota; executor cần timeout, cancellation và concurrency limit.

### 18.2. Không cho AST tùy ý gọi method Java

Nếu DSL cho phép node `CallMethod(className, methodName)`, người dùng có thể biến DSL thành cơ chế thực thi code tùy ý. Thay vào đó, định nghĩa function registry với ID ổn định, chữ ký kiểu, effect và quyền rõ ràng.

## 19. Error model và source location

Khi specification là AST, diagnostic có thể gắn trực tiếp với node:

- `UNKNOWN_FIELD`: trường không tồn tại.
- `TYPE_MISMATCH`: kiểu toán hạng không tương thích.
- `UNSUPPORTED_OPERATOR`: executor không hỗ trợ operator.
- `CAPABILITY_MISSING`: thiếu feature bắt buộc.
- `RESOURCE_LIMIT`: đặc tả vượt giới hạn.
- `UNAUTHORIZED_SOURCE`: caller không được phép truy cập nguồn.
- `EXECUTION_FAILURE`: lỗi trong lúc thực thi.

Mỗi node nên giữ source range/origin nếu được tạo từ DSL text hoặc file. Khi compiler biến đổi AST, cần propagate origin để diagnostic của node tối ưu hoặc node sinh ra vẫn trỏ về vị trí authoring.

Nếu đặc tả được dựng bằng API Java thay vì văn bản, có thể gắn source metadata như tên builder, module hoặc caller location ở mức phù hợp. Không nên dựa hoàn toàn vào stack trace vì tối ưu hoặc async execution có thể làm mất call stack ban đầu.

## 20. Kiểm thử: build không được thực thi, execute mới tạo kết quả

Tách dựng đặc tả khỏi thực thi tạo ra các ranh giới kiểm thử rõ:

| Test | Điều cần xác minh |
|---|---|
| Builder test | Lời gọi DSL tạo AST đúng cấu trúc |
| Immutability test | Specification không đổi sau khi build |
| Validation test | Node sai kiểu/không hỗ trợ bị từ chối trước execute |
| Optimizer test | Plan sau tối ưu tương đương semantics ban đầu |
| Serialization round-trip | Encode/decode giữ cấu trúc và version |
| Executor test | Cùng specification cho kết quả theo hợp đồng |
| No-side-effect test | Dựng/inspect/validate không mở connection hoặc ghi dữ liệu |
| Security test | AST không thể vượt whitelist, tenant hoặc quyền |
| Cross-executor test | Các executor tương thích cho kết quả tương đương |

### 20.1. Kiểm tra không thực thi trong giai đoạn build

Có thể dùng fake executor hoặc spy để xác minh builder không gọi I/O:

```java
QuerySpec spec = Query.from("orders")
    .where(eq(column("status"), value("PAID")))
    .build();

assertThat(fakeExecutor.executionCount()).isZero();
```

Sau đó gọi `execute(spec)` và xác minh execution count tăng đúng một lần. Test cần kiểm tra cả connection acquisition hoặc repository call nếu builder có thể truy cập những dependency đó.

### 20.2. Property-based testing cho AST

Có thể sinh ngẫu nhiên AST hợp lệ trong giới hạn và kiểm tra invariant:

- Mọi node có type hợp lệ.
- Serialize rồi deserialize giữ semantics.
- Normalize không thay đổi kết quả evaluator.
- Optimized plan tương đương plan chưa tối ưu trên dữ liệu mẫu.
- AST vượt giới hạn bị từ chối trước khi thực thi.

## 21. Khi nào không cần biểu diễn đặc tả thành dữ liệu?

Không phải mọi API đều cần AST. Nếu mục tiêu là chạy một phép tính nhỏ trong cùng process, lambda hoặc method call thông thường có thể rõ ràng và ít phức tạp hơn.

Biểu diễn thành dữ liệu có chi phí:

- Phải thiết kế schema node và version.
- Phải viết validator, visitor, serializer và executor.
- Cần xử lý source mapping và diagnostic.
- Cần quản lý compatibility giữa các executor.
- Cấu trúc AST có thể lớn hơn một lambda.

Nên dùng specification-as-data khi cần inspect, optimize, serialize, audit, phân quyền hoặc thực thi ở nhiều môi trường. Nếu chỉ cần tính toán một lần và không cần những khả năng đó, abstraction đơn giản thường tốt hơn.

## 22. Checklist thiết kế DSL theo hướng specification-as-data

1. Lời gọi builder có tạo dữ liệu hay thực hiện I/O/tác dụng phụ ngay?
2. Ranh giới `build`, `validate`, `plan` và `execute` có rõ không?
3. AST có node type và semantics đủ cụ thể không?
4. Specification sau `build()` có immutable không?
5. Literal và parameter có kiểu rõ, tránh nối chuỗi không an toàn không?
6. Có thể inspect và in đặc tả mà không thực thi không?
7. Có runtime validation cho schema, capability, quyền và quota không?
8. Optimizer có luật bảo toàn semantics và giữ origin không?
9. Logical specification có tách khỏi physical execution plan không?
10. Serialization có schema version và chính sách tương thích không?
11. Execution context có tách khỏi specification và giữ secret bên ngoài không?
12. Có whitelist node/function và giới hạn độ sâu/kích thước không?
13. Composition có phép toán và quy tắc merge rõ không?
14. Diagnostic có source location hoặc origin metadata không?
15. Test chứng minh builder không thực thi và executor chỉ chạy ở boundary dự kiến không?
16. Có cần AST thật hay lazy lambda là đủ cho use case?

Khi DSL biểu diễn đặc tả thành dữ liệu, builder tạo ra một mô hình có thể inspect thay vì thực hiện ngay. AST giữ ý định và kiểu; validator kiểm tra cấu trúc, schema, quyền và capability; optimizer biến đổi có kiểm soát; planner chọn cách thực hiện; executor mới đọc, ghi hoặc phát sinh tác dụng phụ. Ranh giới rõ ràng này giúp DSL có thể kiểm thử, lưu trữ, chuyển đổi và chạy trên nhiều executor, đồng thời cho người dùng biết chính xác khi nào một mô tả trở thành hành động.
