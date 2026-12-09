# Phân biệt dữ liệu đầu vào với mã hoặc cấu trúc đặc tả được phép thực thi

Lập trình khai báo cho phép người dùng mô tả kết quả, điều kiện hoặc trạng thái mong muốn. SQL mô tả tập dòng cần truy vấn; Java Stream mô tả các phép biến đổi trên dữ liệu; logic/constraint mô tả quy tắc; DSL biểu diễn ngôn ngữ chuyên biệt; desired-state configuration mô tả trạng thái hệ thống cần đạt.

Khả năng mô tả này tạo ra một ranh giới bảo mật quan trọng: **đầu vào không đáng tin cậy phải được hiểu là dữ liệu, trừ khi ứng dụng chủ động cho phép nó trở thành một cấu trúc đặc tả có grammar, type, quyền và phạm vi thực thi đã được kiểm soát.**

Một chuỗi ký tự có thể chỉ là giá trị tên khách hàng, nhưng nếu ghép nó vào SQL, shell command hoặc biểu thức script thì cùng chuỗi đó có thể bị diễn giải thành cú pháp. Một file YAML có vẻ chỉ là cấu hình, nhưng nếu trường cấu hình cho phép chọn class, plugin, đường dẫn hoặc hook tùy ý thì nó có thể điều khiển hành động có đặc quyền.

An toàn không đến từ việc gọi đầu vào là “declarative”, “configuration” hay “query”. An toàn đến từ cách ứng dụng phân tích, xác thực, cấp quyền và thực thi cấu trúc đó.

## 1. Ba loại đầu vào cần phân biệt

Trong một hệ thống khai báo, nên phân biệt ít nhất ba loại:

| Loại | Ví dụ | Mức tin cậy và cách xử lý |
|---|---|---|
| Data value | Tên khách hàng, số tiền, ngày tạo, chuỗi tìm kiếm | Xem là dữ liệu; validate type/domain và bind/encode theo context |
| Specification structure | Field, operator, grouping, sort direction trong DSL | Chỉ chấp nhận grammar và vocabulary được allow-list |
| Executable capability | Function, plugin, script, action, class hoặc backend operation | Chỉ cho phép capability đã đăng ký và được authorization |

Một request có thể chứa cả ba loại. Ví dụ bộ lọc đơn hàng có:

- Value: status cần lọc là PAID.
- Structure: field status, operator equality và phép AND.
- Capability: function được phép gọi hoặc action được phép thực hiện.

Không được mặc định mọi thứ gửi lên trong cùng một JSON object đều là data value. Một trường tên operation, function hoặc target có thể làm thay đổi hành vi của hệ thống và cần được kiểm soát như cấu trúc hoặc capability.

## 2. Ranh giới tin cậy trong pipeline khai báo

Một pipeline an toàn thường có các giai đoạn:

~~~text
Untrusted input
      |
      v
Parse / Decode
      |
      v
Typed AST / Config object
      |
      v
Structural validation
      |
      v
Semantic validation
      |
      v
Authorization + tenant scope
      |
      v
Validated specification
      |
      v
Plan / Compile
      |
      v
Execution boundary
      |
      v
External systems / Side effects
~~~

Mỗi giai đoạn phải có trách nhiệm riêng:

- Parse/decode xác định đầu vào có đúng định dạng và grammar hay không.
- Structural validation giới hạn node, field và cấu trúc được phép.
- Semantic validation kiểm tra kiểu, tham chiếu và ý nghĩa.
- Authorization xác định principal hiện tại được làm gì trên tài nguyên nào.
- Planning/compilation chuyển đặc tả đã xác thực thành kế hoạch backend.
- Executor thực hiện I/O hoặc side effect tại một ranh giới rõ ràng.

Không nên để parser tự gọi database, validator tự gửi message hoặc pretty printer tự thực thi function. Tách giai đoạn giúp kiểm thử và audit, đồng thời giảm nguy cơ đầu vào tạo hành động trước khi được xác thực.

## 3. Vì sao “đầu vào là dữ liệu” lại quan trọng?

Máy tính không tự biết một chuỗi là tên khách hàng hay một phần của câu lệnh. Ý nghĩa phụ thuộc vào vị trí chuỗi được đưa vào:

~~~text
Giá trị dữ liệu:
  customer_name = "An"

Chuỗi cấu trúc:
  WHERE customer_name = ?
~~~

Nếu ứng dụng bind giá trị, database xem nó là một literal. Nếu ứng dụng nối chuỗi vào câu SQL, ký tự trong giá trị có thể thay đổi cấu trúc câu lệnh.

Nguyên tắc tổng quát:

1. Giữ code/cú pháp cố định trong chương trình hoặc trong grammar đã kiểm soát.
2. Truyền giá trị người dùng qua cơ chế parameter binding hoặc API dữ liệu có kiểu.
3. Nếu người dùng cần chọn cấu trúc, ánh xạ lựa chọn vào enum, AST node hoặc allow-list.
4. Không biến chuỗi tùy ý thành source code bằng eval, script engine hoặc reflection.
5. Xác thực quyền trên tài nguyên và hành động sau khi cấu trúc đã được phân tích.

## 4. SQL injection: dữ liệu bị diễn giải thành cú pháp

Ví dụ không an toàn:

~~~java
String sql =
    "SELECT id, total FROM orders WHERE customer_name = '"
    + customerName
    + "'";

Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

Ở đây customerName được nối trực tiếp vào cú pháp SQL. Nếu đầu vào chứa dấu nháy hoặc toán tử SQL, nó có thể làm thay đổi ý nghĩa truy vấn.

Ví dụ an toàn hơn:

~~~java
String sql =
    "SELECT id, total FROM orders WHERE customer_name = ?";

try (PreparedStatement statement =
         connection.prepareStatement(sql)) {
    statement.setString(1, customerName);
    try (ResultSet result = statement.executeQuery()) {
        // Đọc kết quả
    }
}
~~~

Placeholder tách giá trị khỏi câu lệnh. Database nhận SQL structure và parameter values riêng. Một giá trị chứa ký tự đặc biệt vẫn được xử lý như dữ liệu.

Prepared statement là biện pháp quan trọng, nhưng không tự giải quyết mọi vấn đề:

- Identifier như tên bảng/cột thường không thể bind bằng placeholder value.
- Sort direction hoặc toán tử không thể lấy tùy ý từ input.
- Query vẫn cần authorization, tenant scoping và giới hạn tài nguyên.
- Dynamic SQL bên trong stored procedure vẫn có thể mắc injection nếu nối chuỗi không an toàn.

## 5. Identifier và cấu trúc động cần allow-list

Giả sử giao diện cho phép người dùng sắp xếp đơn hàng theo một trường:

~~~java
String orderBy = request.orderBy();
String sql = "SELECT id, total FROM orders ORDER BY " + orderBy;
~~~

Không thể thay tên cột bằng placeholder như một giá trị thông thường. Cách đúng là ánh xạ lựa chọn của người dùng sang tập identifier ứng dụng cho phép:

~~~java
enum OrderSort {
    CREATED_AT("created_at"),
    TOTAL("total"),
    CUSTOMER_NAME("customer_name");

    final String sqlColumn;

    OrderSort(String sqlColumn) {
        this.sqlColumn = sqlColumn;
    }
}
~~~

Sau đó parse lựa chọn thành enum và chỉ ghép identifier lấy từ enum:

~~~java
OrderSort sort = parseAllowedSort(request.orderBy());
String direction = request.descending() ? "DESC" : "ASC";

String sql = """
    SELECT id, total
    FROM orders
    ORDER BY %s %s
    """.formatted(sort.sqlColumn, direction);
~~~

Ở đây cả sort và direction đều bị giới hạn trong các lựa chọn hợp lệ. Giá trị lọc vẫn phải bind bằng PreparedStatement.

Allow-list cần được áp dụng cho:

- Tên bảng, cột và schema.
- Sort direction và operator.
- Function có thể gọi.
- Join target hoặc relation.
- Backend hoặc execution mode.
- Action và resource type.

Không dùng deny-list kiểu “loại bỏ dấu chấm phẩy” làm hàng rào chính. Grammar SQL/DSL có nhiều cách biểu diễn cấu trúc; allow-list theo mô hình dữ liệu được kiểm soát dễ đánh giá hơn.

## 6. Parameter binding không giống escaping thủ công

Escaping cố gắng biến một chuỗi thành literal an toàn trong một context cụ thể. Parameter binding giữ value riêng khỏi query syntax nên thường là lựa chọn tốt hơn.

Escaping dễ sai vì mỗi context có quy tắc riêng:

- SQL string literal.
- LIKE pattern.
- JSON string.
- HTML text hoặc attribute.
- Shell argument.
- Regular expression.
- URL component.

Một chuỗi được escape cho SQL string không tự động an toàn khi đặt vào shell hoặc HTML. Hãy dùng API có kiểu và encoder phù hợp với đúng context; đừng tự xây một hàm sanitize dùng chung cho mọi loại đầu vào.

Với SQL LIKE, parameter binding ngăn value thoát ra thành cú pháp SQL, nhưng % và _ vẫn có semantics wildcard của LIKE. Nếu yêu cầu tìm chuỗi literal, cần escape wildcard theo quy tắc của DBMS và chỉ định ESCAPE character phù hợp.

## 7. DSL: cho phép người dùng mô tả cấu trúc trong một grammar giới hạn

Một DSL truy vấn có thể cho phép:

~~~text
status == "PAID" AND total > 1000
~~~

Người dùng được chọn:

- Field nằm trong schema công khai.
- Operator trong tập operator cho phép.
- Literal value phù hợp kiểu.
- Grouping AND/OR/NOT trong grammar.

Người dùng không được tự ý đưa:

- Java class hoặc method tùy ý.
- SQL fragment nguyên văn.
- Shell command.
- Reflection target.
- File path hoặc network endpoint tùy ý.
- Action vượt quyền của principal.

Parser nên tạo AST có kiểu:

~~~text
And
├── EqualTo
│   ├── FieldRef("status")
│   └── StringLiteral("PAID")
└── GreaterThan
    ├── FieldRef("total")
    └── NumberLiteral(1000)
~~~

Engine xử lý từng node đã định nghĩa. Không cần và không nên dùng eval để chạy nguyên chuỗi DSL như mã Java hoặc JavaScript.

## 8. Parser phải tiêu thụ toàn bộ input

Parser an toàn cần từ chối phần input còn dư sau biểu thức hợp lệ. Nếu parser chỉ xử lý prefix và bỏ qua token còn lại, caller có thể tin rằng toàn bộ request đã được kiểm tra trong khi phần đuôi chưa được hiểu.

Một parser top-level nên:

1. Parse expression theo grammar.
2. Xác nhận token tiếp theo là EOF.
3. Từ chối token thừa với source location.
4. Giới hạn source length, token count và nesting depth.

Ví dụ:

~~~text
status == "PAID" unexpectedToken
~~~

Phải bị từ chối thay vì âm thầm trả AST cho phần status equality.

Parser cần xử lý chính xác escape, Unicode, dấu ngoặc và precedence. Parser lỗi có thể tạo AST khác với ý định của người viết, từ đó dẫn đến quyết định bảo mật sai.

## 9. Typed AST: không để chuỗi tự do điều khiển engine

Một AST tốt biểu diễn field và operator bằng node/type cụ thể:

~~~java
sealed interface Expr
    permits EqualTo, GreaterThan, And, Or, FieldRef, Literal {
}

record FieldRef(FieldDescriptor<?> field) implements Expr {}
record Literal<T>(T value, ValueType<T> type) implements Expr {}
record EqualTo(Expr left, Expr right) implements Expr {}
record GreaterThan(Expr left, Expr right) implements Expr {}
record And(List<Expr> terms) implements Expr {}
record Or(List<Expr> terms) implements Expr {}
~~~

FieldDescriptor được lấy từ schema registry của ứng dụng. Nó có thể chứa tên backend, kiểu dữ liệu, quyền đọc và metadata; caller không tự đặt tên class hoặc SQL column.

Typed AST giúp:

- Phát hiện type mismatch trước execution.
- Chặn operator không hỗ trợ trên kiểu đó.
- Tách literal khỏi cấu trúc.
- Kiểm tra field có nằm trong schema được phép.
- Compile sang backend bằng parameter binding.
- Giới hạn các node có thể xuất hiện.

Sealed type hoặc record không tự bảo đảm an toàn. Nếu AST được tạo từ JSON hoặc một nguồn không tin cậy, vẫn phải kiểm tra node type, giá trị, độ sâu và quyền.

## 10. Semantic validation trước khi thực thi

Một biểu thức hợp lệ về grammar vẫn có thể không hợp lệ về semantics:

~~~text
total > "very high"
unknownField == "X"
internalRiskScore > 90
~~~

Validator cần kiểm tra:

- Field tồn tại trong schema được cấp cho request.
- Field được phép dùng trong context và tenant hiện tại.
- Kiểu hai vế tương thích.
- Operator được hỗ trợ trên kiểu đó.
- Function đã đăng ký và đúng chữ ký.
- Root expression có kiểu kết quả phù hợp, ví dụ BOOLEAN.
- Null/missing semantics được định nghĩa.
- Số node, depth và chi phí dự kiến nằm trong giới hạn.

Validator nên trả diagnostic có code/path/source span. Nó không nên thực thi query hoặc gọi function có side effect.

## 11. Function registry thay cho gọi method tùy ý

Không nên cho DSL gọi method Java bằng tên do người dùng nhập:

~~~java
Class<?> type = Class.forName(userInput);
Method method = type.getMethod(methodName, arguments);
method.invoke(target, arguments);
~~~

Đây là một capability quá rộng: input có thể chọn class và method mà ứng dụng không định cho phép.

Thay vào đó, dùng function registry:

~~~java
FunctionRegistry registry = FunctionRegistry.builder()
    .register("lower", LowerFunction.INSTANCE)
    .register("contains", ContainsFunction.INSTANCE)
    .register("dateAdd", DateAddFunction.INSTANCE)
    .build();
~~~

Mỗi function khai báo:

- Tên công khai.
- Kiểu và số lượng argument.
- Kiểu kết quả.
- Quyền hoặc scope cần thiết.
- Tính thuần/deterministic.
- Chi phí hoặc resource budget nếu cần.
- Có được compile sang backend nào.

Không đăng ký function chỉ vì nó tồn tại trên classpath. Chỉ expose capability tối thiểu cần thiết cho DSL.

## 12. Dữ liệu cấu hình không đồng nghĩa với cấu hình vô hại

YAML, JSON, TOML và XML thường được xem là dữ liệu. Nhưng một file cấu hình có thể điều khiển:

- Class hoặc plugin được nạp.
- Command được chạy.
- File được đọc/ghi.
- Endpoint được gọi.
- Quyền hoặc role được cấp.
- Số worker, concurrency và memory limit.
- Secret hoặc credential được truyền cho component.
- Controller tạo, sửa hoặc xóa resource.

Vì vậy, cần đánh giá tác động của từng field, không chỉ định dạng file. Một cấu hình có thể là data ở tầng serialization nhưng trở thành capability request khi được controller diễn giải.

Ví dụ cấu hình an toàn hơn:

~~~yaml
report:
  source: orders
  fields:
    - order_id
    - total
  filter:
    field: status
    operator: equals
    value: PAID
~~~

Ứng dụng phải kiểm tra source, field và operator theo registry; value được parse theo type của field. Không cho phép thêm một trường tùy ý như className, script, shell hoặc constructor rồi thực thi nó.

## 13. Schema validation và strict configuration

Khi đọc cấu hình, nên có schema rõ:

- Field bắt buộc và optional.
- Type và domain/range.
- Enum values được phép.
- Default value.
- Unknown-field policy.
- Maximum length/size.
- Version của schema.
- Quan hệ giữa các field.

Với cấu hình bảo mật, cân nhắc từ chối unknown fields thay vì âm thầm bỏ qua. Một typo trong requireApproval có thể khiến hệ thống dùng default yếu hơn mà người vận hành không nhận ra.

Schema validation không thay thế authorization. Một cấu hình đúng schema vẫn có thể yêu cầu một resource hoặc action mà người gửi không được phép.

## 14. Deserialization và polymorphic type

Không deserialize dữ liệu không tin cậy thành object graph tùy ý. Các cơ chế polymorphic deserialization có thể cho caller chọn type runtime hoặc kích hoạt constructor/callback ngoài dự kiến.

Nguyên tắc:

- Dùng DTO hoặc record dữ liệu đơn giản.
- Giới hạn type được phép deserialize bằng allow-list.
- Không bật default typing rộng cho dữ liệu không tin cậy.
- Không nhận tên class tùy ý từ trường $type, @class hoặc tương đương.
- Kiểm tra kích thước, depth và số phần tử trước khi tạo object graph lớn.
- Tách DTO đầu vào khỏi domain object có method hoặc capability.

Sau khi deserialize, vẫn phải validate semantics và authorization. Object tạo được không có nghĩa request hợp lệ.

## 15. Java Stream: dữ liệu có thể đi qua code đáng tin cậy

Java Stream mô tả pipeline xử lý:

~~~java
List<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> order.total().compareTo(limit) > 0)
    .toList();
~~~

Ở đây lambda là mã thực thi do ứng dụng viết. Dữ liệu order và limit là value. Người dùng có thể cung cấp limit qua request, nhưng không nên gửi lambda hoặc biểu thức Java tùy ý để server chạy.

Một Predicate Java là executable code, dù nó có vẻ giống điều kiện khai báo. Nếu cần người dùng định nghĩa điều kiện, hãy parse một DSL thành AST rồi evaluator chỉ thực hiện các node đã cho phép.

Không dùng peek, reflection hoặc script engine như một ranh giới bảo mật. Stream API không phải sandbox; lambda có thể đọc file, gọi network hoặc sửa state nếu code có quyền làm việc đó.

## 16. Logic rules và constraint: rule cũng có thể chứa capability

Một rule khai báo:

~~~text
IF order.total > 1000000
THEN require_approval("manager")
~~~

Phần điều kiện có thể là biểu thức dữ liệu. Phần action là capability có tác động nghiệp vụ.

Engine nên tách:

1. Parse rule.
2. Validate field, type và rule dependency.
3. Kiểm tra principal được phép đăng ký hoặc kích hoạt rule.
4. Evaluate điều kiện thuần.
5. Tạo decision/action request.
6. Executor kiểm tra quyền lần cuối và thực hiện action.

Không để rule tự gọi method bất kỳ. Action phải thuộc registry, có schema tham số, authorization và audit.

Constraint solver cũng cần giới hạn resource: số biến, số constraint, thời gian tìm nghiệm và memory. Một đặc tả hợp lệ có thể tạo bài toán quá tốn kém; đây là rủi ro availability.

## 17. Desired-state configuration và reconciliation

Desired-state system mô tả trạng thái mong muốn, sau đó controller so sánh desired state với observed state và thực hiện hành động để đưa hệ thống về trạng thái đích.

~~~text
User configuration
       |
       v
Schema + policy validation
       |
       v
Desired state
       |
       v
Controller / Reconciler <--- Observed state
       |
       v
Authorized action plan
       |
       v
External resources
~~~

Một cấu hình có thể yêu cầu tạo database, mở network port, cấp role hoặc xóa resource. Do đó:

- Chỉ nhận resource type và field đã đăng ký.
- Kiểm tra namespace/tenant ownership.
- Kiểm tra quyền trên từng action.
- Dùng policy cho create/update/delete.
- Hạn chế quyền của controller theo least privilege.
- Ghi audit cho desired state, observed state và action plan.
- Xử lý drift và retry theo cách idempotent.

Không cho người gửi cấu hình chọn tùy ý service account, credential hoặc execution identity của controller.

## 18. Authorization phải gắn với principal và resource

Authentication trả lời caller là ai; authorization trả lời caller được làm gì trên resource nào.

Một query DSL cần kiểm tra:

- Principal hiện tại.
- Tenant/organization scope.
- Dataset/table được truy cập.
- Field được đọc.
- Operation được phép.
- Row-level policy.
- Giới hạn số dòng và chi phí.

Không tin tenantId, role hoặc userId do client gửi trong AST nếu các giá trị đó xác định quyền. Lấy principal từ security context đã xác thực và áp dụng tenant scope ở server.

Ví dụ, một user có thể được quyền đọc orders trong tenant A nhưng không được chọn tenant B bằng cách sửa JSON. Tenant filter cần được áp dụng từ trusted context, không phụ thuộc vào predicate tùy ý của client.

## 19. Authorization và optimizer

Authorization cần được bảo toàn qua normalization và optimization:

- Predicate tenant isolation không được bị loại bỏ.
- Row-level security phải còn hiệu lực khi rewrite AST.
- Optimizer không được biến một field không được phép đọc thành field có thể quan sát.
- Cache plan phải gắn với principal/role/policy context phù hợp.
- Plan được compile cho tenant hoặc schema này không được tái sử dụng sai cho tenant khác.

Một cách thiết kế là tách policy predicate do server thêm vào khỏi phần filter do user cung cấp, rồi kết hợp bằng node không thể bị caller xóa. Tuy nhiên, backend vẫn cần áp dụng policy thực sự; không chỉ dựa vào UI hoặc client.

Kiểm thử cần xác nhận các rewrite bảo toàn security predicates và plan cache không làm rò dữ liệu giữa tenant.

## 20. Least privilege và capability-based design

Least privilege nghĩa là mỗi component chỉ có quyền tối thiểu cần cho nhiệm vụ.

Capability-based design giới hạn hành động bằng các capability object hoặc interface được cấp rõ ràng. Ví dụ evaluator chỉ nhận:

~~~java
interface ReadOnlyDataView {
    Optional<Object> get(FieldDescriptor<?> field);
}
~~~

Nó không nhận toàn bộ application service, database connection hoặc filesystem handle.

Executor cho phép action cụ thể:

~~~java
interface ApprovalGateway {
    ApprovalResult requestApproval(OrderId orderId, Role role);
}
~~~

Không đưa một service locator tổng quát vào DSL function. Nếu function có capability gửi email, nó chỉ nên nhận interface gửi email với giới hạn recipient/template phù hợp.

## 21. Tách evaluation thuần khỏi side effect

Điều kiện và biểu thức khai báo nên được đánh giá càng thuần càng tốt:

~~~text
Validated AST + trusted context
             |
             v
       Pure evaluation
             |
             v
       Decision / Plan
             |
             v
       Authorization
             |
             v
       Effectful executor
             |
             v
       External system
~~~

Lợi ích:

- Có thể test evaluator mà không cần database hoặc network.
- Có thể dry-run và explain plan.
- Có thể audit quyết định trước khi hành động.
- Có thể áp dụng retry/idempotency ở executor.
- Có thể kiểm soát timeout và resource quota.

Nếu function trong predicate tự gửi message hoặc ghi dữ liệu, optimizer có thể làm thay đổi số lần gọi khi reorder, short-circuit hoặc cache. Vì vậy, function có side effect cần được mô hình hóa như action riêng, không ẩn trong biểu thức Boolean.

## 22. Command injection và process execution

Nguyên tắc data/code cũng áp dụng khi ứng dụng gọi process bên ngoài. Không ghép chuỗi người dùng vào shell command:

~~~java
String command = "report-tool --name " + userName;
new ProcessBuilder("sh", "-c", command).start();
~~~

Ở đây ứng dụng chủ động đưa chuỗi vào shell qua tùy chọn -c. Shell có grammar riêng; dấu cách, quote và metacharacter có thể thay đổi cách phân tích lệnh. Runtime.exec(String) không tự động gọi shell trên mọi nền tảng, nhưng vẫn có thể gây lỗi phân tách argument hoặc option injection; nguy cơ shell injection xuất hiện rõ khi ứng dụng gọi sh -c, cmd /c hoặc shell tương đương.

Nếu cần chạy chương trình, hãy dùng API truyền executable và argument riêng, tránh shell trung gian:

~~~java
// TRUSTED_REPORT_TOOL là executable path do ứng dụng cấu hình và allow-list.
ProcessBuilder builder = new ProcessBuilder(
    TRUSTED_REPORT_TOOL.toString(),
    "--name",
    validatedName
);
Process process = builder.start();
~~~

Executable path nên cố định hoặc lấy từ allow-list. Tách argument ngăn shell diễn giải metacharacter, nhưng chương trình đích vẫn có thể hiểu một giá trị bắt đầu bằng dấu gạch ngang là option mới. Nếu CLI hỗ trợ, dùng dấu phân cách kết thúc option như -- trước positional value; nếu không, validate theo grammar/domain của chương trình. Tách argument không thay thế authorization. Không cho user chọn executable tùy ý, working directory, environment variables hoặc file path vượt phạm vi.

Nếu buộc phải dùng shell để hỗ trợ một tác vụ đặc biệt, cần một thiết kế riêng với grammar/argument validation và quyền tối thiểu; escaping thủ công không phải biện pháp thay thế an toàn.

## 23. Path traversal và resource reference

Một DSL hoặc cấu hình có thể cho phép tham chiếu file:

~~~yaml
source:
  type: file
  path: reports/daily.csv
~~~

Nếu ghép path người dùng vào thư mục gốc mà không kiểm tra, các thành phần path có thể trỏ ra ngoài vùng được phép.

Biện pháp:

- Ưu tiên resource ID do server quản lý thay vì path tùy ý.
- Chuẩn hóa path và kiểm tra nó vẫn nằm trong root được phép.
- Xử lý symbolic link theo policy rõ ràng.
- Tránh mô hình check-then-open nếu attacker có thể thay symbolic link giữa lúc kiểm tra và lúc mở; ưu tiên API mở file an toàn tương đối với directory handle/root đã tin cậy.
- Không cho phép file scheme hoặc URI scheme tùy ý.
- Giới hạn file size và loại file.
- Kiểm tra quyền đọc/ghi tại thời điểm sử dụng.

Không chỉ kiểm tra chuỗi có chứa dấu chấm chấm hay không; path normalization, separator theo nền tảng và symbolic link có thể làm cách kiểm tra đơn giản bị vượt qua.

## 24. Resource exhaustion từ đặc tả hợp lệ

Một biểu thức không chứa injection vẫn có thể gây từ chối dịch vụ:

- AST có hàng triệu node.
- Nesting sâu gây stack overflow.
- Regex có catastrophic backtracking.
- Join hoặc cross product tạo intermediate result khổng lồ.
- Constraint solver tìm kiếm quá lâu.
- Function gọi remote service nhiều lần.
- Query không có giới hạn row/time.
- Reconciliation liên tục tạo và xóa resource.

Giới hạn cần áp dụng theo nhiều tầng:

| Tài nguyên | Giới hạn ví dụ |
|---|---|
| Source text | Maximum bytes/chars |
| Parser | Token count, nesting depth, parse time |
| AST | Node count, fan-out, literal size |
| Semantic validation | Số symbol/function và thời gian |
| Query plan | Cost budget, row limit, join count |
| Execution | Timeout, concurrency, memory, network |
| Rule/solver | Constraint count, search time, memory |
| Reconciliation | Rate limit, retry budget, action count |

Giới hạn phải được tính theo workload và áp dụng ở server. Client-side validation chỉ hỗ trợ trải nghiệm người dùng, không phải hàng rào bảo mật.

## 25. Regular expression và function có độ phức tạp cao

Regex là một ví dụ về cấu trúc dữ liệu có thể điều khiển lượng công việc. Pattern do user cung cấp có thể gây catastrophic backtracking trên input nhất định.

Nếu cho phép regex:

- Chỉ hỗ trợ subset an toàn nếu có thể.
- Giới hạn pattern length và input length.
- Dùng engine có cơ chế timeout hoặc complexity bound phù hợp.
- Không chạy regex không đáng tin cậy trên thread phục vụ request mà không có giới hạn.
- Đặt quota theo user/tenant.

Các function như sort, recursive traversal, graph reachability và solver cũng cần cost model hoặc execution budget. Một AST nhỏ không nhất thiết có chi phí thấp.

## 26. Serialization, cache và plan reuse

AST hoặc execution plan có thể được serialize để cache hoặc truyền giữa service. Cần kiểm soát:

- Schema version và DSL version.
- Node type được phép.
- Type/value validation khi deserialize.
- Principal và tenant context.
- Policy version.
- Function registry version.
- Backend/dialect version.
- Expiration và invalidation.

Không cache một plan chỉ theo source text nếu authorization hoặc schema phụ thuộc user/tenant. Hai caller có thể gửi cùng chuỗi nhưng có quyền khác nhau.

Plan cache key có thể cần chứa schema version, policy context hoặc capability set. Không đưa secret hoặc raw credentials vào serialized AST.

## 27. Error message và logging không được làm lộ dữ liệu

Diagnostic hữu ích nhưng có thể vô tình chứa:

- Giá trị PII hoặc secret.
- SQL đã bind literal nhạy cảm.
- Tên field nội bộ.
- Token/credential trong config.
- Path tuyệt đối hoặc endpoint nội bộ.
- Nội dung payload.

Nên log error code, source span, query/plan ID và metadata đã redact. Không log toàn bộ request mặc định.

Nếu cần lưu source DSL để tái hiện lỗi:

- Xác định mục đích và retention.
- Redact literal nhạy cảm.
- Kiểm soát quyền đọc log.
- Không đưa secret vào metric label.
- Dùng correlation ID không chứa thông tin cá nhân.

Thông báo cho client nên đủ để sửa lỗi nhưng không tiết lộ schema, policy hoặc tài nguyên mà caller không được phép biết.

## 28. Kiểm thử bảo mật cho data/code boundary

Test nên bao phủ cả positive và negative cases:

### Parser và AST

- Token thừa sau expression bị từ chối.
- Node type ngoài allow-list bị từ chối.
- Input quá dài/quá sâu trả diagnostic có kiểm soát.
- Escape và Unicode không làm thay đổi grouping.
- Literal không thể trở thành SQL/operator syntax.

### SQL compiler

- Giá trị luôn được bind bằng parameter.
- Identifier chỉ đến từ schema registry.
- Sort/operator được ánh xạ qua enum.
- LIKE wildcard có semantics đúng.
- Tenant predicate không thể bị client xóa.

### Semantic validation và authorization

- Unknown field bị từ chối.
- Field ngoài scope/tenant bị từ chối.
- Function chưa đăng ký không thể gọi.
- Caller không đủ quyền không thể tạo action.
- Validation fail thì executor không được gọi.

### Execution và availability

- Timeout và concurrency limit hoạt động.
- Solver/query có cost vượt budget bị dừng.
- Retry không tạo duplicate ngoài contract.
- Cancellation giải phóng tài nguyên.
- Queue/action count bị giới hạn.

## 29. Ví dụ test: dữ liệu không thể thay đổi cấu trúc SQL

Một test cho SQL compiler có thể kiểm tra query structure và parameters tách biệt:

~~~java
@Test
void bindsUserValueInsteadOfEmbeddingItInSql() {
    String userValue = "PAID' OR 'x'='x";

    CompiledQuery query = compiler.compile(
        equalTo(field("status"), literal(userValue))
    );

    assertEquals("status = ?", query.sql());
    assertEquals(List.of(userValue), query.parameters());
}
~~~

Giá trị test chứa ký tự có thể có ý nghĩa trong SQL, nhưng compiler vẫn phải giữ nguyên nó trong parameter list. Test không cần thực thi một payload; điều cần chứng minh là input không thay đổi query syntax.

## 30. Ví dụ test: cấu trúc động chỉ đến từ allow-list

~~~java
@Test
void rejectsUnknownSortField() {
    assertThrows(
        InvalidSortException.class,
        () -> sortResolver.resolve("total desc, (select 1)")
    );
}
~~~

Một test positive cũng cần có:

~~~java
@Test
void mapsAllowedSortFieldToKnownIdentifier() {
    SortSpec sort = sortResolver.resolve("TOTAL_DESC");

    assertEquals("total", sort.column());
    assertEquals(Direction.DESC, sort.direction());
}
~~~

Resolver không trả nguyên chuỗi request. Nó trả một cấu trúc đã kiểm soát để compiler dùng.

## 31. Ví dụ test: authorization được kiểm tra trước side effect

~~~java
@Test
void doesNotExecuteActionWhenCallerLacksPermission() {
    Principal viewer = principalWithRole("VIEWER");
    ActionSpec action = requestApproval(orderId, "manager");

    assertThrows(
        AccessDeniedException.class,
        () -> actionService.execute(viewer, action)
    );

    verifyNoInteractions(approvalGateway);
}
~~~

Test chứng minh caller không đủ quyền không thể khiến gateway thực hiện hành động. Trong hệ thống thật, authorization cần kiểm tra cả resource ownership và tenant scope, không chỉ role name.

## 32. Kiểm thử desired-state configuration

Với controller/reconciler, kiểm thử:

- Unknown resource type bị từ chối.
- Field nhạy cảm không thể bị caller ghi.
- Service account được chọn từ policy, không từ input tùy ý.
- Delete action cần quyền phù hợp.
- Action plan nằm trong quota.
- Reconcile idempotent khi chạy lại.
- Drift không khiến controller lặp hành động vô hạn.
- Dry-run không tạo side effect.
- Controller chỉ dùng capability được cấp.

Test desired-state cần phân biệt desired state đã validate với observed state lấy từ external system. Observed state cũng cần được xem là input có thể lỗi hoặc stale; không được tin dữ liệu ngoài một cách tuyệt đối.

## 33. Các anti-pattern phổ biến

| Anti-pattern | Rủi ro | Cách thay thế |
|---|---|---|
| Nối input vào SQL | SQL injection | Prepared statement/parameter binding |
| Cho client gửi tên cột tùy ý | Identifier injection và lộ field | Schema registry/allow-list |
| Dùng eval cho DSL | Chạy mã ngoài ý muốn | Parser + typed AST + interpreter giới hạn |
| Gọi reflection theo class/method input | Gọi capability tùy ý | Function/action registry |
| Deserialize polymorphic type rộng | Tạo object/callback ngoài dự kiến | DTO và type allow-list |
| Coi YAML/JSON là vô hại | Config kích hoạt privileged action | Schema, policy, authorization |
| Chỉ kiểm tra role ở UI | Bypass authorization | Server-side authorization |
| Cache plan không gắn policy | Cross-tenant/data leak | Cache key theo security context |
| Function trong predicate có side effect | Optimizer/retry làm đổi hành vi | Tách pure evaluation và action |
| Không giới hạn AST/query/solver | Resource exhaustion | Depth, node, cost và timeout budget |
| Log raw request | Lộ PII/secret | Redaction và access control |

## 34. Quy trình thiết kế an toàn

Khi thêm một khả năng mới vào DSL hoặc configuration API:

1. Xác định đầu vào nào là data value, structure và executable capability.
2. Viết grammar/schema giới hạn.
3. Parse thành typed AST hoặc DTO, không thực thi ngay.
4. Từ chối token thừa, unknown field và node type không được hỗ trợ.
5. Validate type, domain, function signature và resource limits.
6. Lấy principal/tenant từ trusted security context.
7. Authorization trên resource, field và action.
8. Compile bằng parameter binding và allow-list identifier.
9. Tách evaluation thuần khỏi executor có side effect.
10. Áp dụng timeout, quota, concurrency và cancellation.
11. Redact log và bảo vệ plan/config cache.
12. Test injection, authorization bypass, tenant isolation và resource exhaustion.

## 35. Checklist review

Trước khi phát hành:

- Input value không được nối vào vị trí cú pháp.
- Identifier/operator/function/action đều có allow-list.
- Parser tiêu thụ toàn bộ input và có resource limit.
- AST dùng type/node rõ ràng, không nhận class tùy ý.
- Semantic validation kiểm tra schema, type, scope và null semantics.
- Authorization được thực hiện ở server theo principal và resource.
- Tenant predicate không phụ thuộc client.
- Plan/cache gắn với schema và security context thích hợp.
- Config/deserialization không cho chọn type hoặc capability tùy ý.
- Evaluator không có quyền I/O ngoài ý muốn.
- Executor là ranh giới side effect và có audit.
- Query, solver, regex và reconciliation có timeout/quota.
- Error/log không làm lộ secret hoặc dữ liệu nhạy cảm.
- Security tests chứng minh invalid input không tạo side effect.

## Ghi nhớ

Trong hệ thống khai báo, dữ liệu đầu vào, cấu trúc đặc tả và capability thực thi là ba loại khác nhau. SQL value phải được bind; identifier và operator phải đến từ allow-list. DSL cần parser tiêu thụ toàn bộ input, typed AST, semantic validation và function registry giới hạn. Java Stream lambda là executable code chứ không phải dữ liệu; YAML/JSON cũng có thể yêu cầu hành động đặc quyền nên phải qua schema và authorization. Lấy principal/tenant từ trusted context, giữ evaluator thuần, đặt side effect ở executor và giới hạn tài nguyên. Một đặc tả chỉ được thực thi khi cấu trúc, semantics, quyền và ngân sách của nó đều hợp lệ.
