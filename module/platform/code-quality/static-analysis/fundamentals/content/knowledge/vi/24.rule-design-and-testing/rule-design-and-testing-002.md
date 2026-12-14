# Xác định điều kiện vi phạm và các trường hợp hợp lệ gần giống

> **Bối cảnh:** Bài thuộc chương **Thiết kế và kiểm thử luật** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giúp hiểu phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật; đồng thời rèn kỹ năng đọc cảnh báo, nhận diện false positive và tích hợp analyzer vào IDE, build, CI. Bài này tập trung vào bước nền tảng khi xây một rule: **định nghĩa chính xác trạng thái nào là vi phạm, rồi kiểm chứng rule phân biệt được nó với những đoạn code trông gần giống nhưng hợp lệ**.

**Nguyên tắc:** Một rule tốt không chỉ tìm thấy một ví dụ xấu. Nó phải diễn đạt được **điều kiện vi phạm**, hiểu các điều kiện khiến hành vi trở nên an toàn, và có bộ kiểm thử chứng minh ranh giới đó. Nếu chỉ viết pattern “có vẻ nguy hiểm”, rule dễ báo quá nhiều. Nếu bỏ qua một điều kiện cần thiết, rule có thể bỏ sót lỗi thật.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển yêu cầu bảo mật/chất lượng thành **property** có thể kiểm tra trên Java source hoặc bytecode.
2. Viết điều kiện vi phạm theo cấu trúc **source, propagation, sink, guard, context và hậu điều kiện** khi phù hợp.
3. Phân biệt code pattern nguy hiểm với một đường thực thi thật sự vi phạm property.
4. Thiết kế các cặp **positive/negative** gần giống để kiểm tra ranh giới của rule.
5. Xác định các chiều ngữ nghĩa cần xét: CFG, path condition, data flow, alias/heap, exception, interprocedural call và API contract.
6. Xây bộ test cho null dereference, SQL injection, resource ownership và array bounds.
7. Phân biệt **true positive**, **false positive**, **false negative**, **unknown/incomplete** và **policy mismatch**.
8. Dùng boundary tests, mutation tests, metamorphic tests và regression fixtures để phát hiện rule quá rộng hoặc quá hẹp.
9. Đánh giá chất lượng rule bằng độ chính xác của finding, độ bao phủ trường hợp cần phát hiện và chi phí triage.
10. Viết rule specification đủ rõ để người khác review, triển khai, kiểm thử và bảo trì.

## 2. Bắt đầu từ property, không bắt đầu từ regex

Một rule thường được yêu cầu bằng câu ngắn:

- “Không dereference giá trị null.”
- “Không nối input không tin cậy vào SQL.”
- “Đóng resource sau khi sử dụng.”
- “Không truy cập mảng ngoài phạm vi.”

Những câu này mô tả mục tiêu nhưng **chưa phải điều kiện máy có thể kiểm tra**. Chúng còn thiếu ngữ cảnh và ngoại lệ hợp lệ.

Ví dụ “không dereference giá trị null” cần phân biệt:

- Tham chiếu chắc chắn null;
- Tham chiếu có thể null;
- Tham chiếu nullable nhưng đã được guard;
- Tham chiếu được kiểm tra ở một nhánh nhưng bị gán lại ở nhánh khác;
- Return từ method có contract non-null;
- Return từ external call chưa có model;
- Field có thể bị thread khác thay đổi.

Một rule chỉ tìm cú pháp `x.length()` hoặc `x.field` không thể trả lời các câu hỏi đó.

### 2.1. Chuyển yêu cầu thành một property cụ thể

Một property nên nói rõ:

1. **Đối tượng:** loại biểu thức, lời gọi, resource hay dữ liệu nào?
2. **Điều kiện kích hoạt:** khi nào rule bắt đầu quan tâm?
3. **Điều kiện vi phạm:** trạng thái hoặc đường thực thi nào làm hành vi sai?
4. **Điều kiện loại trừ:** trường hợp hợp lệ nào phải bỏ qua?
5. **Phạm vi:** một expression, method, class, module hay liên phương thức?
6. **Giả định:** nullness contract, source/sink model, ownership, framework hoặc classpath nào?
7. **Bằng chứng:** rule có thể đưa ra location, trace hoặc witness nào?
8. **Giới hạn:** khi thiếu thông tin, rule báo unknown, bỏ qua hay cảnh báo bảo thủ?

### 2.2. Ví dụ đặc tả bằng ngôn ngữ tự nhiên

**Property:** Không thực thi SQL động có cú pháp được tạo từ dữ liệu không tin cậy.

**Điều kiện vi phạm:**
- Có nguồn dữ liệu không tin cậy được xác định;
- Dữ liệu truyền tới biểu thức SQL;
- Dữ liệu có thể ảnh hưởng cú pháp câu lệnh;
- Câu lệnh đi tới sink thực thi;
- Không có cơ chế parameterization/allowlist phù hợp với vị trí dữ liệu.

**Trường hợp gần giống nhưng hợp lệ:**
- Input được bind vào placeholder của PreparedStatement như một value;
- Input được ánh xạ sang một identifier trong allowlist hằng;
- Chuỗi dữ liệu chỉ được log, không được thực thi như SQL;
- Chuỗi đến từ constant tin cậy, không từ request;
- Đường từ source tới sink không khả thi theo path condition.

Đặc tả này cho phép viết test rõ hơn một regex tìm dấu cộng trong chuỗi SQL.

## 3. Mô hình rule: predicate trên chương trình

Có thể xem một rule là phép đánh giá:

\[
Violation(P, p, C, A)
\]

Trong đó:

- `P`: chương trình hoặc artifact được phân tích;
- `p`: vị trí/operation đang xét;
- `C`: context gồm path, caller, object state và contracts;
- `A`: giả định/model về API, source, sink, ownership và runtime.

Rule trả kết quả khái niệm:

- **Vi phạm có bằng chứng:** điều kiện sai được chứng minh hoặc có witness;
- **Có thể vi phạm:** phân tích bảo thủ không loại trừ được lỗi;
- **Không vi phạm trong mô hình:** các điều kiện an toàn đã được chứng minh;
- **Unknown:** thiếu thông tin hoặc vượt giới hạn để kết luận.

Không phải sản phẩm nào cũng có bốn trạng thái này. Tuy nhiên người thiết kế rule nên phân biệt chúng trong tư duy và test harness.

### 3.1. Một rule có thể chia thành các predicate nhỏ

```text
isSource(value)
flowsTo(value, sqlExpression)
affectsSqlSyntax(value, sqlExpression)
reachesExecutionSink(sqlExpression)
isProperlyParameterized(value, context)
isAllowedIdentifier(value, context)

Violation =
    isSource
    AND flowsTo
    AND affectsSqlSyntax
    AND reachesExecutionSink
    AND NOT safeForThisContext
```

Cấu trúc này giúp review từng phần. Nếu rule báo sai, có thể truy nguyên lỗi do source model quá rộng, propagation sai, sink model sai, thiếu sanitizer/parameterization semantics, path feasibility không được giữ hoặc context bị mất ở helper.

### 3.2. Điều kiện cần và điều kiện đủ

Đừng nhầm một dấu hiệu với điều kiện đủ.

Ví dụ:
- Có dấu cộng trong chuỗi không đủ kết luận SQL injection;
- Có PreparedStatement không đủ kết luận mọi SQL dynamic đều an toàn;
- Có lệnh đóng tài nguyên không đủ kết luận resource được giải phóng trên mọi đường;
- Có if (x != null) không đủ kết luận x non-null tại mọi dereference sau đó;
- Có length < array.length không đủ kết luận chỉ số không âm.

Một rule cần xác định **tập điều kiện tối thiểu** để đưa finding, và các trường hợp nào phải giữ trạng thái unknown.

## 4. Viết specification cho một rule trước khi triển khai

Một rule specification nên có cấu trúc ổn định:

```text
Rule ID:
Title:
Property:
Scope:
Relevant Java operations/APIs:
Trigger:
Violation predicate:
Safe/allowed conditions:
Required source/sink/contract models:
Path/alias/exception assumptions:
Expected finding location:
Evidence/trace:
Severity rationale:
Known limitations:
Positive fixtures:
Negative fixtures:
Boundary fixtures:
Regression fixtures:
```

### 4.1. Ví dụ specification: nullable dereference

```text
Rule ID: JAVA-POSSIBLE-NULL-DEREFERENCE

Property:
  A dereferenced reference must be non-null on every feasible path
  reaching the dereference.

Trigger:
  Field access, method invocation, array access, unboxing,
  monitor operation or other null-sensitive operation.

Violation:
  At least one feasible path reaches the operation with receiver
  or operand in a state that may be null.

Allowed:
  A dominating guard or contract proves non-null on all reaching paths.
  The reference is assigned a known non-null value on each such path.

Unknown:
  Required callee summary or external contract is unavailable.

Evidence:
  Dereference location, value origin, path condition and relevant assignments.
```

Specification này cụ thể hơn “không dùng null”. Nó cũng cho biết test nào cần viết.

## 5. Điều kiện vi phạm phải bám Java semantics

Một rule Java phải hiểu hành vi ngôn ngữ/API liên quan, không chỉ hình dạng source.

Các yếu tố thường quan trọng:

- Evaluation order của biểu thức;
- Short-circuit evaluation của && và ||;
- Boxing/unboxing;
- Overload resolution và static type;
- Exception flow;
- Mutation và alias;
- Dynamic dispatch;
- Side effects của method;
- Lambda/callback;
- Concurrency nếu property phụ thuộc thread;
- API contract và runtime version.

### 5.1. Short-circuit: guard có ý nghĩa theo thứ tự

```java
if (value != null && value.length() > 0) {
    use(value);
}
```

Vế phải chỉ được đánh giá khi vế trái đúng. Vì vậy, tại value.length(), điều kiện value != null đã được xác lập trên đường thực thi đó.

So sánh:

```java
if (value == null || value.length() == 0) {
    return;
}
use(value);
```

Đường đi tới use(value) chỉ có thể xảy ra khi điều kiện tổng thể sai. Với semantics của ||, điều đó loại trường hợp value == null. Một rule chỉ tìm từ khóa value.length() mà không phân tích short-circuit có thể báo dư.

### 5.2. Unboxing cũng là null-sensitive operation

```java
static int score(Integer value) {
    return value;
}
```

Java unbox Integer sang int; nếu value == null, phép unboxing ném NullPointerException. Rule chỉ tìm .method() hoặc .field sẽ bỏ sót trường hợp này.

### 5.3. Kiểm tra null có thể bị vô hiệu bởi assignment

```java
if (name == null) {
    return 0;
}
name = maybeNull();
return name.length();
```

Guard đầu tiên không bảo vệ giá trị mới được gán. Rule cần theo dõi definition-use và data flow, không chỉ tìm guard gần nhất trong source.

## 6. Các trường hợp hợp lệ gần giống: negative tests là bắt buộc

Một rule không được đánh giá chỉ bằng số positive fixtures. **Negative fixture** kiểm tra liệu rule có hiểu được điều kiện khiến pattern trở nên an toàn.

| Positive case | Negative case gần giống | Điểm ngữ nghĩa |
| --- | --- | --- |
| Dereference trực tiếp giá trị nullable | Guard return trước dereference | Dominating condition |
| Guard rồi gán lại null | Guard, không có assignment sau đó | Reaching definitions |
| Unbox Integer có thể null | Default value trước unbox | Value state |
| Field có thể null | Constructor bảo đảm field non-null và không bị thay | Object invariant |
| Callee có thể trả null | Contract normal return non-null đã xác minh | Interprocedural summary |
| Hai nhánh độc lập gán giá trị | Hai điều kiện tương quan cùng biến boolean | Path sensitivity |

### 6.1. Negative test không có nghĩa “không thấy warning là đúng”

Nếu analyzer không chạy rule, parser không hiểu source hoặc class bị skip, negative test không chứng minh rule chính xác.

Một test harness tốt cần kiểm tra:
- Rule thực sự được nạp;
- Input được parse/analyze;
- Không có lỗi hoặc skip liên quan;
- Finding count/location đúng kỳ vọng;
- Run status complete cho fixture.

## 7. Ví dụ đầy đủ: thiết kế rule null dereference

### 7.1. Positive: dereference không có guard

```java
final class NullExamples {
    static int unsafe(String name) {
        return name.length();
    }
}
```

Nếu caller có thể truyền null theo contract hiện hành, rule nên phát hiện possible NPE.

### 7.2. Negative: guard return

```java
static int guarded(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

Trên đường tới dereference, name != null. Không nên báo.

### 7.3. Positive: guard bị vô hiệu bởi reassignment

```java
static int reassigned(String name, boolean reset) {
    if (name == null) {
        return 0;
    }
    if (reset) {
        name = null;
    }
    return name.length();
}
```

Với name = "ok" và reset = true, method ném NPE. Rule phải theo dõi assignment mới.

### 7.4. Negative: Optional xử lý missing

```java
import java.util.Optional;

static int optionalLength(String name) {
    return Optional.ofNullable(name)
            .map(String::length)
            .orElse(0);
}
```

Missing được chuyển thành giá trị fallback. Một rule null dereference không nên báo chỉ vì có ofNullable hoặc Optional.empty trong method.

### 7.5. Positive/negative quanh method contract

```java
static String required(String input) {
    if (input == null) {
        throw new IllegalArgumentException("input required");
    }
    return input;
}

static int safeCaller(String input) {
    return required(input).length();
}
```

Nếu analyzer có summary đúng rằng **mọi normal return** từ required đều non-null, caller an toàn. Nhưng nếu method bên ngoài không có model hoặc annotation sai, trạng thái cần là unknown/possible, không tự tin rằng return non-null.

### 7.6. Bài học từ ví dụ

Rule không chỉ hỏi “biến có khai báo kiểu String không?”. Nó cần xác định **giá trị tại đúng điểm dereference**, theo mọi đường thực thi có thể tới đó, với assignment, exception và contract liên quan.

## 8. Ví dụ đầy đủ: thiết kế rule SQL injection

### 8.1. Property

Dữ liệu không tin cậy không được kiểm soát cú pháp của câu SQL được thực thi. Đối với giá trị dữ liệu, parameter binding thường là cách bảo vệ phù hợp. Đối với tên bảng/cột hoặc từ khóa, cần allowlist/ánh xạ sang identifier tin cậy vì placeholder không thay thế trực tiếp SQL identifier.

### 8.2. Positive: nối dữ liệu vào SQL

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

static void unsafe(Connection connection, String userInput)
        throws SQLException {
    String sql =
            "SELECT id FROM users WHERE name = '" + userInput + "'";
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

Để đây là positive test của taint rule, harness phải đánh dấu userInput là nguồn không tin cậy (hoặc gọi method qua HTTP source model), và executeQuery là sink. Chỉ tên biến userInput không đủ tạo trust label trong mọi engine.

### 8.3. Negative: bind parameter

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void safe(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        statement.executeQuery();
    }
}
```

userInput vẫn untrusted nhưng được truyền thành value parameter. Rule SQL injection theo property value-in-SQL-syntax không nên báo đường này.

### 8.4. Negative: allowlist identifier

SQL placeholder không phải cách bind tên cột. Nếu người dùng chọn trường sắp xếp, có thể ánh xạ key sang một tập identifier hằng:

```java
static String sortColumn(String requested) {
    if ("created".equals(requested)) {
        return "created_at";
    }
    if ("total".equals(requested)) {
        return "total_amount";
    }
    throw new IllegalArgumentException("unsupported sort key");
}

static String orderQuery(String requested) {
    return "SELECT id FROM orders ORDER BY " + sortColumn(requested);
}
```

Một rule hiểu allowlist có thể loại đường này nếu chứng minh mọi normal return đều thuộc tập identifier an toàn. Một rule không có model cho helper có thể báo potential finding hoặc unknown; không nên giả định nó tự hiểu.

### 8.5. Near-miss: chuỗi có input nhưng không tới sink

```java
static String preview(String userInput) {
    return "Search term: " + userInput;
}
```

Đây là chuỗi hiển thị/log, không phải SQL execution sink. Không nên báo SQL injection chỉ vì input được nối vào một string.

### 8.6. Near-miss: input là constant tin cậy

```java
static String query() {
    String sort = "created_at";
    return "SELECT id FROM orders ORDER BY " + sort;
}
```

Chuỗi được tạo động về mặt cú pháp nhưng dữ liệu là constant. Nếu rule chỉ tìm phép nối chuỗi, nó sẽ báo dư.

### 8.7. Các câu hỏi cần trả lời trước khi kết luận

- Source được định nghĩa ở đâu?
- Có theo được qua method, field, collection và wrapper?
- Sink nào thực sự thực thi SQL?
- Sanitizer/allowlist có đúng ngữ cảnh?
- Parameter binding được model thế nào?
- Dynamic identifier có được kiểm tra theo tập cho phép?
- Unresolved external calls là unknown hay được giả định safe?

## 9. Ví dụ đầy đủ: resource ownership và vòng đời

### 9.1. Positive: resource do method tạo và không đóng

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String unsafeRead(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

Nếu method tạo reader và giữ quyền sở hữu, nhưng không đóng hoặc chuyển ownership, đây là trường hợp resource leak có cơ sở. Cần xét cả đường return và exceptional exit.

### 9.2. Negative: try-with-resources

```java
static String safeRead(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Try-with-resources đảm bảo giải phóng resource khi rời block theo semantics Java, kể cả khi body ném exception.

### 9.3. Near-miss: borrowed resource

```java
static String firstLine(BufferedReader borrowed) throws IOException {
    return borrowed.readLine();
}
```

Nếu contract nói caller tạo và sở hữu borrowed, callee không được đóng nó. Rule chỉ nhìn thấy “reader chưa được giải phóng trong method” có thể báo false positive. Cần ownership model hoặc API contract.

### 9.4. Near-miss: resource được chuyển ownership

```java
static BufferedReader open(Path path) throws IOException {
    return Files.newBufferedReader(path);
}
```

Không được bắt buộc giải phóng resource trước khi return. Rule cần hiểu **ownership transfer** và có thể theo dõi caller có giải phóng sau đó hay không, tùy phạm vi phân tích.

## 10. Ví dụ đầy đủ: array bounds và điều kiện biên

### 10.1. Positive: off-by-one

```java
static int lastWrong(int[] values) {
    return values[values.length];
}
```

Mảng có chỉ số hợp lệ từ 0 tới length - 1. Truy cập values.length luôn ngoài phạm vi khi mảng không null.

### 10.2. Negative: vòng lặp đúng

```java
static long sum(int[] values) {
    long total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

Điều kiện i < values.length bảo đảm chỉ số không đạt length trên mỗi iteration, với giả định i không bị thay đổi ngoài vòng lặp.

### 10.3. Positive: thiếu lower bound

```java
static int unsafeAt(int[] values, int index) {
    if (index < values.length) {
        return values[index];
    }
    return 0;
}
```

Điều kiện chỉ kiểm tra upper bound; index vẫn có thể âm. Rule chỉ tìm index < values.length rồi kết luận safe sẽ bỏ sót.

### 10.4. Negative: kiểm tra cả hai biên

```java
static int safeAt(int[] values, int index) {
    if (values == null) {
        return 0;
    }
    if (index < 0 || index >= values.length) {
        return 0;
    }
    return values[index];
}
```

Đây là trường hợp an toàn cho cả null và array bounds trên đường tới phép truy cập. Một rule chuyên biệt chỉ kiểm tra bounds có thể bỏ qua null như một property khác; test nên tách từng rule để biết điều gì được chứng minh.

## 11. Các trường hợp gần giống nên đưa vào test suite

| Property | Positive | Near-miss hợp lệ | Điều kiện cần phân biệt |
| --- | --- | --- | --- |
| Null dereference | Guard rồi reassignment null | Guard dominating dereference | Reaching definitions/path |
| SQL injection | Untrusted value nối vào executed SQL | PreparedStatement bind | SQL syntax vs bound value |
| SQL injection | Dynamic identifier không allowlist | Identifier từ allowlist hằng | Tập giá trị có thể |
| Resource leak | Tạo stream không giải phóng | Try-with-resources | Lifecycle mọi exit |
| Resource ownership | Callee tạo resource rồi bỏ | Borrowed resource | Ai sở hữu/giải phóng |
| Array bounds | Index âm hoặc bằng length | Check cả lower và upper | Inclusive/exclusive boundary |
| Division by zero | Divisor có thể 0 | Guard divisor khác 0 | Path condition |
| Hard-coded secret | Literal credential dùng thực tế | Test placeholder vô hại | Secret classification/context |
| Path traversal | Input nối vào filesystem path | Canonical/allowlist validation phù hợp | Path normalization và boundary |
| Authorization | User ID request tự khai dùng truy vấn | Principal xác thực và ownership check | Trust source và access policy |

Một rule suite tốt cần nhiều hơn một positive và một negative. Nó phải đại diện được **các cách biểu diễn khác nhau của cùng semantics** trong codebase thực.

## 12. CFG và path condition: xác định lỗi có thể xảy ra trên đường nào

Control Flow Graph (CFG) biểu diễn các basic blocks và cạnh điều khiển. Rule path-sensitive dùng điều kiện trên đường đi để xác định trạng thái tại operation.

```java
static int safe(boolean flag) {
    String value = null;
    if (flag) {
        value = "ok";
    }
    if (flag) {
        return value.length();
    }
    return 0;
}
```

Đường tới value.length() có path condition flag == true. Trên đường đó, assignment value = "ok" đã xảy ra.

So sánh:

```java
static int unsafe(boolean flag) {
    String value = null;
    if (flag) {
        value = "ok";
    }
    return value.length();
}
```

Khi flag == false, value vẫn null. Có witness gây lỗi.

### 12.1. Join state có thể tạo cảnh báo dư

Phân tích path-insensitive có thể gộp:

```text
value = null  on one path
value = "ok"  on another path
join -> MaybeNull
```

Nếu không giữ tương quan giữa flag và value, nó có thể báo tại safe dù đường lỗi không khả thi. Đây là lý do negative fixtures phải bao gồm các điều kiện nhánh tương quan.

### 12.2. Đừng nhầm guard với dominance

Một guard chỉ bảo vệ dereference nếu mọi đường tới dereference đều đi qua điều kiện đảm bảo property, và không có mutation làm property mất hiệu lực.

Guard ở một nhánh khác, hoặc sau dereference, không phải bảo vệ. Rule cần hiểu dominance và state transitions, không chỉ khoảng cách dòng.

## 13. Data flow, alias và heap state

Biến Java có thể tham chiếu cùng một object. Nếu rule theo dõi nullness/resource/taint, alias có thể quyết định một assignment hoặc mutation ảnh hưởng tới vị trí khác.

```java
final class Box {
    String value;
}

static int aliasExample(Box first, Box second) {
    second = first;
    first.value = null;
    return second.value.length();
}
```

Sau second = first, cả hai tham chiếu cùng object. Gán first.value = null cũng làm second.value null. Rule chỉ theo dõi local variable names mà không theo heap/alias có thể bỏ sót.

### 13.1. Field sensitivity

Nếu analyzer chỉ theo dõi object như một khối, nó có thể gộp nhiều field thành một abstract state, tạo false positive. Nếu cần phân biệt box.name và box.id, rule/model phải có field-sensitive facts hoặc chấp nhận giới hạn rõ ràng.

### 13.2. Array/collection sensitivity

Dữ liệu có thể được ghi vào array/collection rồi đọc ở vị trí khác. Rule cần biết có thể cần element/index abstraction. Không phải mọi analyzer đều theo dõi từng index; phải test case thật của dự án.

### 13.3. Mutability và external calls

Một lời gọi method có thể mutate object qua alias. Nếu không có body/summary, analyzer có thể phải giữ unknown. Giả định helper không thay đổi đối số khi không có bằng chứng có thể gây false negative.

## 14. Interprocedural analysis và API contracts

Rule thường đi qua nhiều method:

```text
controller
  -> service
    -> helper
      -> repository
        -> sink
```

Một rule intraprocedural chỉ nhìn method hiện tại có thể không theo được source-to-sink hoặc ownership transfer. Interprocedural analysis cần call graph, method summaries và contract.

### 14.1. Caller/callee responsibilities

Ví dụ contract:

- Caller phải truyền non-null;
- Callee kiểm tra precondition và ném exception theo quy định;
- Callee trả về non-null trên mọi normal return;
- Resource trả về thuộc caller;
- Method không giữ reference qua thời gian gọi.

Nếu rule dùng annotation @NonNull nhưng implementation có đường trả null, nó có thể kết luận sai. Test cần đối chiếu annotation/contract với runtime implementation.

### 14.2. Overriding và dynamic dispatch

Interface method có thể có nhiều implementation với nullness/side effects khác nhau. Rule phải xác định:
- Có phân tích tất cả override targets không?
- Dùng contract của interface hay implementation?
- Nếu một implementation không có trong classpath, kết quả là unknown hay giả định an toàn?

### 14.3. Exceptions là đường điều khiển

Resource lifecycle và state mutation có thể khác trên normal return và exceptional exit. Một method giải phóng resource ở cuối nhưng có thể ném trước lệnh đó vẫn có thể leak.

Rule phải xét checked/unchecked exceptions, catch/finally, try-with-resources, return trong try/finally, suppressed exceptions và ownership transfer khi method throw.

## 15. Thiết kế test suite: từ một ví dụ đến ma trận ranh giới

Một rule test suite nên có nhiều nhóm:

- **Positive fixtures:** vi phạm thật trên đường ngắn, qua helper, field/alias, exception/branch và dependency/model.
- **Negative fixtures:** guard đúng, parameterization, allowlist, ownership đúng, contract non-null, không có source-to-sink flow, sink không thực thi, đường lỗi bất khả thi.
- **Boundary fixtures:** null/non-null; empty/blank; index -1, 0, length-1, length; số 0/âm/cực đại/overflow; path rỗng/relative/absolute/traversal; collection rỗng/một/nhiều phần tử.
- **Context fixtures:** static/instance, final/overridable, private/public, lambda/callback, generated code, reflection/proxy, JDK/library versions.
- **Incomplete fixtures:** thiếu dependency/model hoặc giảm budget để xác nhận unknown/partial, không im lặng bỏ qua.

Không dùng incomplete fixture như negative test. “Không có finding vì thiếu class” không phải bằng chứng rule chính xác.

## 16. Expected findings phải kiểm tra location và trace

Một test không nên chỉ assert:

```text
expectedWarnings = 1
```

Một cảnh báo ở sai vị trí cũng có thể làm số lượng đúng. Tốt hơn là kiểm tra rule ID, file, method/symbol, line/operation, số finding và trace.

Ví dụ:

```text
ruleId: JAVA-POSSIBLE-NULL-DEREFERENCE
file: NullExamples.java
method: reassigned
operation: value.length()
expected: exactly one finding
trace:
  parameter -> null guard -> reassignment -> dereference
```

Với taint rule, trace có thể cần source, propagation steps, sanitizer/validator và sink. Với resource rule, trace nên cho biết allocation, ownership và exit không giải phóng.

### 16.1. Stable assertions thay vì khóa line number quá cứng

Refactor thêm comment hoặc import có thể dịch line number nhưng không đổi bug. Test harness có thể ưu tiên rule ID, method/symbol, sink/operation, finding fingerprint hoặc source span phù hợp. Vẫn cần kiểm tra location có thể review được, nhưng tránh làm test mong manh vì dịch một dòng không liên quan.

## 17. Mutation testing: thử xem rule có nhận ra thay đổi làm mất điều kiện an toàn?

Mutation testing tạo biến thể code bằng cách thay đổi nhỏ có chủ đích, rồi xem test suite/rule có phản ứng đúng.

Null guard:

```java
// Safe baseline
if (value == null) {
    return 0;
}
return value.length();
```

Mutation:

```java
// Guard removed
return value.length();
```

Kỳ vọng baseline không finding, mutant xuất hiện finding.

Với SQL:
- Safe baseline: PreparedStatement bind;
- Mutant: nối input vào SQL text;
- Kỳ vọng: finding mới.

Với resource:
- Safe baseline: try-with-resources;
- Mutant: bỏ cơ chế giải phóng và không chuyển ownership;
- Kỳ vọng: resource leak finding.

### 17.1. Mutation score cần đọc cẩn thận

Một mutant không làm test fail có thể do rule không phát hiện, mutant không đổi semantics, fixture không chạy, scanner không phân tích file, rule bị tắt, cache stale hoặc output parser/import lỗi.

Vì vậy phải kiểm tra **scan completeness và rule activation** trước khi gắn nhãn “rule missed bug”.

## 18. Metamorphic testing: thay đổi biểu diễn nhưng giữ property

Metamorphic test kiểm tra các biến đổi mà theo semantics dự kiến **không làm thay đổi kết luận** hoặc **phải làm thay đổi kết luận**.

### 18.1. Biến đổi phải giữ kết quả an toàn

Nếu thêm comment, đổi tên local variable hoặc reformat mà không đổi semantics, kết quả rule nên tương đương:

```java
// Before
if (name == null) return 0;
return name.length();
```

```java
// After: rename and format only
if (displayName == null) {
    return 0;
}
return displayName.length();
```

Không nên sinh thêm warning chỉ vì tên biến khác, trừ rule naming/style có chủ đích.

### 18.2. Biến đổi phải làm xuất hiện finding

Nếu xóa guard hoặc đổi return non-null thành null, rule nullness cần phản ứng. Nếu đổi PreparedStatement sang nối string, taint rule cần phát hiện khi source thực sự untrusted.

### 18.3. Metamorphic relation cần đặc tả trước

Không phải refactor nào cũng semantics-preserving. Ví dụ thay if (x != null) bằng helper isPresent(x) chỉ an toàn nếu helper contract và side effects được xác minh. Không dùng phép biến đổi tùy ý làm oracle.

## 19. False positive và false negative trong thiết kế rule

**False positive:** rule báo vi phạm nhưng code không vi phạm property theo contract.

Nguyên nhân có thể là path-insensitive join, source/sink model quá rộng, thiếu alias/field precision, không hiểu guard/helper, ownership model sai, framework semantics thiếu, binary/source mismatch hoặc policy mismatch.

**False negative:** code vi phạm nhưng rule không báo.

Nguyên nhân có thể là source/sink không được model, dependency/callee bị exclude, call graph không resolve, cache stale, rule bị disable, unsupported syntax/bytecode, path/depth budget cắt đường, sanitizer giả hoặc annotation sai, data flow qua field/collection/reflection không được theo.

**Unknown không phải FP hoặc FN đã xác minh.** Nếu thiếu dependency nên không thể biết return có null không, trạng thái đúng có thể là unknown. Chỉ khi biết có bug thật mà rule không báo mới xác nhận FN; chỉ khi chứng minh đường cảnh báo không khả thi mới xác nhận FP.

\[
Precision = \frac{TP}{TP+FP}
\qquad
Recall = \frac{TP}{TP+FN}
\]

Một rule security có thể chọn cảnh báo bảo thủ để giữ recall, nhưng nếu FP quá cao, người review có thể bỏ qua cả TP. Thiết kế tốt phải ưu tiên đúng source/sink/guard semantics, cung cấp trace dễ xác minh, giảm FP bằng model đúng và theo dõi FN qua benchmark/regression tests.

## 20. Test rule phải kiểm tra cả report và vận hành

Một bộ fixture có thể chạy đúng nhưng CI vẫn xử lý sai nếu report importer hoặc gate bỏ qua findings.

Nên có:
1. Rule fixture positive/negative;
2. Test parser/compiler/extractor;
3. Test report schema/import;
4. Test cache/invalidation nếu kết quả được cache;
5. Test quality gate với TP/FP/baseline;
6. Test incomplete/unsupported/timeout;
7. Test source/bytecode provenance.

Một test case hợp lệ không chỉ assert finding. Nó còn xác nhận scanner đã **thực sự phân tích đúng input**.

## 21. Chọn severity và mô tả finding

Severity không phải điều kiện vi phạm. Một rule trước hết xác định property và finding; sau đó policy có thể gán severity dựa vào hậu quả.

Finding hữu ích nên nêu điều kiện vi phạm, vị trí, giá trị/nguồn liên quan, trace hoặc đường đi, vì sao trường hợp an toàn không áp dụng, cách sửa theo hợp đồng và giới hạn/giả định của rule.

Ví dụ message:

```text
Possible null dereference:
The value returned by Map.get("displayName") may be null
when the key is absent. The next operation calls String.length().
Validate the required key or apply the documented optional-value fallback.
```

Message không nên nói “application definitely crashes” nếu rule chỉ chứng minh khả năng và input path còn phụ thuộc caller.

## 22. Thiết kế rule để reviewer có thể kiểm chứng

Một reviewer nên trả lời được:

1. Rule phát hiện property nào?
2. Trigger ở đâu?
3. Có witness/path nào?
4. Những điều kiện nào khiến code an toàn?
5. Vì sao negative fixtures không bị báo?
6. Có giả định source/sink/model nào?
7. Khi thiếu dữ liệu, trạng thái là gì?
8. Có ảnh hưởng hiệu năng hoặc độ sâu phân tích?
9. Có cách suppress hẹp nếu FP được chứng minh?
10. Test có khóa regression đã biết không?

Nếu không giải thích được **vì sao một trường hợp gần giống không bị báo**, specification còn thiếu.

## 23. Quy trình thiết kế và kiểm thử rule

```mermaid
flowchart TD
    A["Chốt property và contract"] --> B["Viết violation predicate"]
    B --> C["Liệt kê safe/near-miss cases"]
    C --> D["Xác định Java semantics và analysis facts"]
    D --> E["Viết positive/negative/boundary fixtures"]
    E --> F["Triển khai rule"]
    F --> G["Chạy fixture + kiểm tra trace/location"]
    G --> H{"TP/FP/FN/unknown đúng kỳ vọng?"}
    H -->|"Không"| I["Sửa model, predicate hoặc test"]
    I --> F
    H -->|"Có"| J["Mutation/metamorphic/regression tests"]
    J --> K["Review giới hạn và chi phí"]
    K --> L["Version rule, docs và tích hợp CI"]
```

Thứ tự thực tế:
- Đặc tả property;
- Định nghĩa source/sink/operation;
- Liệt kê safe conditions;
- Viết fixture trước hoặc song song với implementation;
- Implement bằng AST/CFG/dataflow phù hợp;
- Kiểm tra finding location và trace;
- Chạy negative và boundary cases;
- Thử mutation/metamorphic;
- Đo hiệu năng, completeness và FP/FN;
- Review, version hóa và tích hợp CI.

Không nên chỉ triển khai pattern đầu tiên rồi dùng đúng pattern đó làm test; cách đó dễ kiểm tra implementation theo chính giả định sai của nó.

## 24. Ví dụ ma trận test hoàn chỉnh cho một rule

Giả sử rule JAVA_SQL_DYNAMIC_QUERY:

| ID | Mô tả | Kết quả kỳ vọng | Lý do |
| --- | --- | --- | --- |
| SQL-01 | HTTP parameter nối vào SQL, thực thi qua Statement | Finding | Source→syntax→sink |
| SQL-02 | HTTP parameter bind qua PreparedStatement | No finding | Bound value |
| SQL-03 | User input dùng làm sort key, qua allowlist hằng | No finding nếu model chứng minh allowlist | Tập identifier giới hạn |
| SQL-04 | User input nối vào string log | No finding | Không có SQL sink |
| SQL-05 | Constant query ghép hằng | No finding | Không có untrusted source |
| SQL-06 | Input đi qua helper rồi tới sink | Finding | Interprocedural propagation |
| SQL-07 | Helper trong dependency thiếu bytecode/model | Unknown hoặc finding bảo thủ | Không đủ thông tin |
| SQL-08 | Input chỉ được kiểm tra length nhưng vẫn nối SQL | Finding | Length không loại cú pháp SQL |
| SQL-09 | Sanitizer model sai | Finding/unknown sau khi sửa model | Không tin giả định sanitize |
| SQL-10 | Source/sink rule bị disable | Harness phải phát hiện rule không chạy | Không được xem là negative |

Một rule suite tốt xác định rõ **expected result của analysis status** bên cạnh expected findings.

## 25. Anti-pattern khi thiết kế rule

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Regex tìm dấu cộng trong SQL | FP với constant/preview; bỏ flow qua helper | Source-to-sink dataflow |
| Chỉ tìm .length() | Bỏ unboxing/array/field null-sensitive | Xác định mọi dereference operation |
| Chỉ tìm lệnh giải phóng ở cuối method | Bỏ exceptional exits và ownership | Resource lifecycle model |
| Coi mọi external call là safe | FN qua thư viện | Unknown hoặc summary được xác minh |
| Coi mọi input là untrusted | FP ở constants/internal data | Trust source model |
| Coi mọi validation là sanitizer | FN do sanitizer sai ngữ cảnh | Context-sensitive model |
| Chỉ có positive fixtures | Không đo FP | Negative/near-miss tests |
| Chỉ assert finding count | Warning sai vị trí vẫn pass | Assert rule, symbol, location, trace |
| Không test boundary | Bỏ sót off-by-one/null/empty | Boundary fixtures |
| Không test cache/invalidation | Kết quả stale | Incremental/full regression |
| Suppress toàn package vì một FP | Che TP | Suppress hẹp, có bằng chứng |
| Gán severity trước khi định nghĩa property | Policy lẫn ngữ nghĩa | Tách rule logic và gate policy |

## 26. Bài tập thực hành

### Bài 1 — Viết predicate cho null dereference

Một rule cần phát hiện dereference nếu có ít nhất một đường khả thi tới operation với receiver null. Hãy nêu điều kiện tối thiểu của predicate và ít nhất bốn điều kiện loại trừ.

### Bài 2 — Guard rồi reassignment

```java
static int length(String name, boolean reset) {
    if (name == null) return 0;
    if (reset) name = null;
    return name.length();
}
```

Cho witness gây lỗi. Vì sao rule chỉ tìm guard đầu method có thể sai?

### Bài 3 — Hai điều kiện tương quan

```java
static int safe(boolean ready) {
    String value = null;
    if (ready) value = "ok";
    if (ready) return value.length();
    return 0;
}
```

Có input nào gây NPE tại dereference không? Một phân tích path-insensitive có thể báo vì sao?

### Bài 4 — SQL value parameter

```java
String sql = "SELECT id FROM users WHERE name = ?";
ps.setString(1, userInput);
ps.executeQuery();
```

Vì sao userInput vẫn untrusted nhưng không phải cú pháp SQL? Rule cần model API nào?

### Bài 5 — SQL identifier

Một request chọn cột sort. Placeholder không bind trực tiếp identifier. Thiết kế allowlist nào có thể tạo trường hợp an toàn? Rule cần chứng minh gì?

### Bài 6 — Chuỗi có input nhưng không có sink

```java
String message = "Searching: " + requestParameter;
logger.info(message);
```

Có nên báo SQL injection? Nếu có rule khác về sensitive data logging, đó là property nào?

### Bài 7 — Resource borrowed

```java
static String readOne(BufferedReader borrowed) throws IOException {
    return borrowed.readLine();
}
```

Nếu caller sở hữu reader, tại sao rule resource leak không nên bắt buộc callee giải phóng nó? Cần ownership model nào?

### Bài 8 — Resource exception path

Một method tạo stream, đọc dữ liệu, rồi giải phóng ở dòng cuối. Nếu read ném IOException trước dòng đó, có thể leak không? Cấu trúc Java nào thể hiện lifecycle tốt?

### Bài 9 — Array upper bound

```java
if (index < values.length) {
    return values[index];
}
```

Điều kiện nào còn thiếu? Nêu các positive/negative boundary values.

### Bài 10 — Rule dựa regex

Một rule SQL injection báo mọi chuỗi có SELECT cộng variable. Nêu ba false positive và ba false negative có thể xảy ra.

### Bài 11 — Source model thiếu

Rule không báo input từ HttpServletRequest.getParameter, nhưng báo khi input được truyền từ annotation @Untrusted. Nguyên nhân nào cần kiểm tra trước khi kết luận engine thiếu taint analysis?

### Bài 12 — Sink model sai

Rule báo SQL injection tại string được gửi vào logger. Vì sao đây là lỗi sink modeling? Cần tách rule nào?

### Bài 13 — Annotation và implementation

Một method gắn @NonNull nhưng có nhánh return null. Caller dereference mà rule không báo. Đây là lỗi ở đâu trong thiết kế rule/test? Nêu test cần thêm.

### Bài 14 — Alias

```java
Box second = first;
first.value = null;
return second.value.length();
```

Tại sao rule chỉ theo local variable không đủ? Phân tích cần alias/heap facts nào?

### Bài 15 — External dependency unknown

Callee nằm trong JAR không có source/model. Rule không biết return nullability. Nên báo safe, possible hay unknown? Điều kiện nào có thể thay đổi lựa chọn?

### Bài 16 — Negative test thất bại

Một negative fixture không có finding, nhưng log cho biết file đã bị exclude. Có thể coi test pass không? Cần kiểm tra thêm điều gì?

### Bài 17 — Mutation test

Với rule nullness, đề xuất mutation làm mất guard an toàn. Với SQL rule, đề xuất mutation biến bind parameter thành concatenation. Kỳ vọng test thay đổi ra sao?

### Bài 18 — Metamorphic test

Đổi tên local variable và thêm comment nhưng không đổi semantics. Rule nullness/SQL taint nên thay đổi findings thế nào? Có ngoại lệ nào với style rule?

### Bài 19 — TP/FP/FN

Một bộ test có 10 lỗi thật, analyzer phát hiện 8 lỗi thật và thêm 4 cảnh báo giả. Tính precision và recall. Nếu không biết 10 lỗi thật mà chỉ review 12 findings, có thể tính recall không?

### Bài 20 — Rule spec hoàn chỉnh

Chọn một property Java (null dereference, SQL injection, resource leak hoặc array bounds). Viết specification gồm ID, property, trigger, violation predicate, safe conditions, required models, unknown behavior, finding evidence, positive/negative/boundary fixtures và limitations.

## 27. Gợi ý đáp án và lập luận

- **Bài 1:** Predicate cần operation null-sensitive, receiver/operand có thể null trên ít nhất một feasible path. Loại trừ khi guard dominating chứng minh non-null, assignment non-null trên mọi reaching path, normal-return contract non-null, path condition loại null hoặc API fallback xử lý missing.
- **Bài 2:** name="x", reset=true làm name null rồi dereference. Guard đầu không bảo vệ assignment sau đó; cần reaching definitions và path state.
- **Bài 3:** Không. Dereference chỉ xảy ra khi ready=true, lúc đó value đã là "ok". Path-insensitive join có thể gộp trạng thái null từ nhánh ready=false với trạng thái non-null, làm mất tương quan.
- **Bài 4:** Input là value được driver bind vào placeholder, không được parser SQL diễn giải thành syntax. Cần model PreparedStatement, setString và execution semantics.
- **Bài 5:** Ánh xạ key cố định như created→created_at, total→total_amount, từ chối key khác. Rule cần chứng minh mọi normal return nằm trong allowlist và sink nhận đúng chuỗi đó.
- **Bài 6:** Không phải SQL injection vì không có SQL execution sink. Sensitive-data logging là property riêng nếu dữ liệu có thể là secret/PII và logger sink thuộc policy.
- **Bài 7:** Callee không sở hữu resource; đóng nó sẽ vi phạm contract caller. Cần borrowed/owned/transfer ownership model.
- **Bài 8:** Có thể leak nếu read throw trước giải phóng. Dùng try-with-resources để đóng trên normal và exceptional exit.
- **Bài 9:** Thiếu index >= 0 hoặc index < 0 phải bị từ chối. -1 là positive gây lỗi; 0 và length-1 là biên hợp lệ nếu mảng không null; length là upper-bound violation.
- **Bài 10:** FP: chuỗi preview/log, constant hoặc bind parameter. FN: flow qua helper/field, source/sink không nằm cùng method, dynamic API/alias hoặc SQL dựng ở module khác.
- **Bài 11:** Kiểm tra source model Servlet có được bật, dependency/classpath có resolve, overload/version có đúng, module có bị exclude và analyzer có hỗ trợ API framework đó không.
- **Bài 12:** Logger không phải SQL execution sink. Tách SQL injection khỏi sensitive-data logging; mỗi rule có source/sink/property riêng.
- **Bài 13:** Annotation/contract không khớp implementation; rule tin annotation sai hoặc thiếu kiểm chứng. Test mọi normal return, caller dereference và implementation override.
- **Bài 14:** first và second cùng trỏ object. Mutation qua first ảnh hưởng second; cần points-to/alias và field-sensitive heap state.
- **Bài 15:** Unknown/possible tùy engine guarantee. Nếu summary/annotation được xác minh hoặc bytecode dependency được phân tích, có thể kết luận chính xác hơn; không giả định non-null.
- **Bài 16:** Không. Fixture chưa được analyzer kiểm tra. Test phải assert file được included, rule enabled, scan complete và không parser/skip error.
- **Bài 17:** Bỏ guard làm positive NPE xuất hiện. SQL mutation thay bind bằng concatenation phải tạo taint finding; baseline safe case không báo.
- **Bài 18:** Rule semantics không đổi nên findings tương đương; style rule có thể chủ ý phát hiện tên/comment/format, vì vậy ngoại lệ phụ thuộc property.
- **Bài 19:** TP=8, FP=4, FN=2. Precision = 8/12 ≈ 66,7%; recall = 8/10 = 80%. Nếu chỉ review findings mà không biết FN/ground truth thì không tính được recall.
- **Bài 20:** Cần specification đầy đủ như mẫu mục 4 và test matrix mục 24; phải ghi cả giới hạn và trạng thái khi thiếu model.

## 28. Checklist review một rule trước khi phát hành

### A. Property và điều kiện

- [ ] Property mô tả rõ hành vi sai?
- [ ] Trigger/operation được xác định?
- [ ] Violation predicate có điều kiện cần và đủ phù hợp?
- [ ] Safe/allowed conditions được liệt kê?
- [ ] API contract và nghiệp vụ không bị nhập nhằng?
- [ ] Unknown/incomplete được xử lý minh bạch?

### B. Java semantics và analysis model

- [ ] CFG, short-circuit và path conditions được xét?
- [ ] Reaching definitions và reassignment được xét?
- [ ] Nullness/unboxing/array bounds đúng semantics?
- [ ] Alias/heap/field effects được xét khi cần?
- [ ] Exception flow và resource ownership được xét?
- [ ] Caller/callee, dynamic dispatch và external summaries được xét?
- [ ] Source/sink/sanitizer models đúng API/version?
- [ ] Generated code, reflection và unsupported cases được ghi?

### C. Test suite

- [ ] Có positive fixtures?
- [ ] Có negative/near-miss fixtures?
- [ ] Có boundary values?
- [ ] Có interprocedural/alias/exception cases?
- [ ] Có incomplete/unsupported fixtures?
- [ ] Assert rule ID, location, trace và analysis status?
- [ ] Có mutation tests cho điều kiện an toàn?
- [ ] Có metamorphic tests cho thay đổi semantics-preserving?
- [ ] Regression cases được lưu theo phiên bản rule?
- [ ] Test chứng minh file thực sự được phân tích, không bị exclude?

### D. Vận hành và review

- [ ] Severity tách khỏi logic phát hiện?
- [ ] Message giải thích vì sao vi phạm và hướng sửa?
- [ ] Giới hạn/giả định được ghi?
- [ ] Hiệu năng và triage cost được đo?
- [ ] Rule version/config được khóa và report có provenance?
- [ ] Suppression nếu có được giới hạn và review?
- [ ] Full/incremental results không khác ngoài dự kiến?

## 29. Tổng kết

- **Một rule phải bắt đầu từ property và contract**, không phải regex hoặc tên API.
- **Điều kiện vi phạm cần xác định source, propagation, sink, path và context** khi property đòi hỏi.
- **Trường hợp hợp lệ gần giống là phần bắt buộc của thiết kế**: guard, parameter binding, allowlist, borrowed resource và path không khả thi giúp kiểm tra rule có hiểu semantics hay không.
- **Java semantics quyết định ranh giới**: short-circuit, unboxing, assignment, exception, alias, dynamic dispatch và ownership có thể thay đổi kết luận.
- **Positive tests đo khả năng tìm lỗi; negative tests đo khả năng không báo sai; boundary/incomplete tests kiểm tra giới hạn.**
- **Finding phải có location và evidence/trace**, không chỉ đúng tổng số cảnh báo.
- **Mutation và metamorphic testing** giúp kiểm tra rule có phản ứng đúng khi điều kiện an toàn bị bỏ hoặc code chỉ đổi hình thức.
- **FP, FN và unknown khác nhau**: thiếu bằng chứng không phải FP đã chứng minh, và không finding không chứng minh không có bug.
- **Rule logic, severity và quality gate nên được tách** để thay đổi policy không làm sai predicate phát hiện.
- **Bộ regression suite phải được duy trì cùng rule version, model và phạm vi hỗ trợ** để tránh tái phát FP/FN khi nâng cấp.

**Thuật ngữ:** rule specification, property, violation predicate, trigger, source, propagation, sink, guard, path condition, control-flow graph, dataflow, reaching definitions, alias analysis, heap abstraction, method summary, ownership, positive fixture, negative fixture, boundary test, mutation testing, metamorphic testing, true positive, false positive, false negative, unknown/incomplete.

**Định hướng tham khảo:** Đối chiếu Java Language Specification và Java API contracts cho semantics của biểu thức, ngoại lệ, resource và collections; tài liệu analyzer đang dùng về AST/CFG/dataflow, source/sink models và rule test harness. Các tên rule và ví dụ trong bài là **ví dụ giảng dạy**, không phải cam kết của một sản phẩm static analysis cụ thể.
