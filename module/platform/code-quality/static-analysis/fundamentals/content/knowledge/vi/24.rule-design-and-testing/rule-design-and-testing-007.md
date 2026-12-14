# Kiểm thử property, suppression và phiên bản ngôn ngữ

Một rule phân tích tĩnh Java có thể chạy thành công trên một file mẫu nhưng vẫn sai khi gặp overload khác, nhánh điều kiện phức tạp, mã được sinh tự động hoặc một phiên bản Java mới. Một rule SQL injection có thể bắt đúng phép nối chuỗi nguy hiểm nhưng cũng báo nhầm giá trị được bind bằng PreparedStatement. Một rule nullability có thể báo sai khi mất tương quan giữa hai nhánh; một suppression được thêm để loại một false positive có thể vô tình che cả những lỗi thật khác. Khi dự án nâng source level từ Java 11 lên Java 17 hoặc Java 21, parser và ngữ nghĩa AST/bytecode cũng thay đổi.

Vì vậy, **kiểm thử rule** không chỉ là viết một ví dụ có cảnh báo rồi xác nhận analyzer trả về một finding. Cần kiểm tra cả những chương trình **phải được phát hiện**, những chương trình **không được báo**, các biến đổi không làm thay đổi ngữ nghĩa, cách suppression giới hạn phạm vi, và hành vi khi analyzer đọc nhiều phiên bản ngôn ngữ.

Bài học **“Kiểm thử property, suppression và phiên bản ngôn ngữ”** thuộc chương **Thiết kế và kiểm thử luật** của module CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS. Nội dung kết nối thiết kế rule với AST, CFG, luồng dữ liệu, diễn giải trừu tượng, bytecode và các mẫu bug/security; đồng thời chỉ ra cách bảo vệ chất lượng rule trong IDE, build và CI.

> **Nguyên tắc cốt lõi:** Kiểm thử một rule bằng cả **điều phải phát hiện**, **điều không được phát hiện**, **những biến đổi phải giữ kết quả**, và **các phiên bản đầu vào mà rule tuyên bố hỗ trợ**. Suppression phải được kiểm thử như một phần của ngữ nghĩa chính sách, không phải nút tắt cảnh báo.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt kiểm thử **positive/negative**, kiểm thử property-based, metamorphic, differential, regression và mutation testing cho analyzer.
2. Thiết kế oracle độc lập để biết một finding là đúng hay sai, thay vì chỉ xác nhận output có giống lần chạy trước.
3. Tạo fixture Java cho AST patterns, nullability, resource lifecycle, SQL taint, overload và luồng liên phương thức.
4. Viết property tests cho các bất biến như **alpha-renaming**, thêm comment, đổi whitespace, thứ tự file và chạy incremental/full.
5. Giải thích vì sao property-based testing cho static analyzer cần sinh **chương trình hoặc AST hợp lệ**, không chỉ sinh giá trị đầu vào runtime.
6. Kiểm tra suppression theo **rule, vị trí, phạm vi, lý do, thời hạn và phiên bản**, tránh che các findings không liên quan.
7. Phân biệt **Java source level**, JDK compiler version, target bytecode, runtime version và preview features.
8. Xây compatibility matrix cho Java 8, 11, 17, 21 hoặc các phiên bản mà dự án thực sự hỗ trợ.
9. Thiết kế regression suite và CI gate để phát hiện thay đổi về false positive, false negative, parser support và suppression behavior.
10. Đánh giá mức tin cậy của rule trước khi bật chế độ chặn trong IDE/build/CI.

## 2. Một rule cần kiểm thử những phần nào?

Một rule thực tế thường có các tầng:

| Tầng | Trách nhiệm | Lỗi có thể gặp |
| --- | --- | --- |
| **Input/parser** | Đọc source, bytecode và cấu hình ngôn ngữ | Không parse được cú pháp hợp lệ, parse nhầm preview syntax |
| **Semantic resolution** | Giải kiểu, overload, symbol, inheritance và API | Nhầm overload, thiếu classpath, resolve sai method |
| **Matcher/analysis** | AST pattern, CFG, dataflow, taint, abstract state | Bỏ sót nhánh, sai alias, nhầm sanitizer |
| **Finding construction** | Chọn rule ID, message, location và evidence | Gắn sai dòng, sai rule, thiếu source/sink trace |
| **Suppression handling** | Xét annotation, comment, config và ngoại lệ | Suppress quá rộng, suppression hết hạn vẫn có hiệu lực |
| **Reporting/integration** | Xuất SARIF/JSON, IDE markers, build status | Sai path, duplicate, stale result, sai exit code |

Một bộ test chỉ kiểm tra hàm matcher có thể bỏ qua parser, type resolution hoặc suppression engine. Ngược lại, một integration test chạy toàn repository có thể khó xác định tầng nào gây lỗi. Nên có **nhiều cấp test**, mỗi cấp có mục tiêu rõ.

### 2.1. Quy trình từ yêu cầu đến test oracle

Trước khi viết test, diễn đạt rule bằng câu có thể kiểm chứng:

```text
Rule: SQL_CONCAT_UNTRUSTED

Property:
    If data derived from a configured untrusted source is concatenated
    into SQL syntax and reaches a configured SQL execution sink
    without a context-appropriate safe construction,
    report a finding.

Non-property:
    Binding an untrusted value to a parameter placeholder in a fixed
    prepared statement is not SQL syntax concatenation.
```

Từ đây mới tạo positive/negative fixtures. Nếu câu mô tả chỉ là “phát hiện SQL nguy hiểm”, không thể biết một test có thực sự chứng minh điều gì.

### 2.2. Oracle phải độc lập với implementation

Nếu test chỉ kiểm tra:

```text
expected = output captured from current analyzer
actual = run analyzer again
assert expected == actual
```

thì test chỉ chứng minh **tính lặp lại**, không chứng minh rule đúng. Một rule luôn báo ở mọi dòng vẫn có thể pass nếu snapshot được tạo từ chính lỗi đó.

Oracle nên dựa trên:

- Đặc tả thuộc tính và threat model;
- Ví dụ tối giản đã được review;
- Ngữ nghĩa Java/compiler/API;
- Kết quả kiểm chứng độc lập hoặc test thủ công có căn cứ;
- Cặp chương trình chỉ khác đúng điều kiện làm thay đổi kết luận.

## 3. Positive tests và negative tests

### 3.1. Positive test: chương trình phải được phát hiện

Ví dụ NPE:

```java
final class NullCase {
    static int length(String value) {
        return value.length();
    }
}
```

Nếu hợp đồng caller cho phép value null, dereference này có thể gây NPE. Test cần xác nhận finding:

- Có đúng **rule ID**;
- Nằm tại biểu thức value.length();
- Có message/impact phù hợp;
- Có thể giải thích trạng thái nullability trên đường tới điểm dùng.

### 3.2. Negative test: chương trình không được báo

```java
final class GuardedNullCase {
    static int length(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

Nếu analyzer có đủ thông tin về điều kiện nhánh, nó không nên báo NPE ở value.length(). Negative tests rất quan trọng vì một rule chỉ được đánh giá bằng số positive cases có thể **quá nhạy và tạo nhiều false positives**.

### 3.3. Positive và negative phải đi thành cặp

| Mục tiêu | Positive fixture | Negative fixture |
| --- | --- | --- |
| Null dereference | Receiver có thể null tại điểm dùng | Guard trả về trước khi dereference |
| SQL injection | Input không tin cậy được nối vào SQL text | Input được bind vào placeholder cố định |
| Resource leak | Stream không đóng trên đường bình thường/ngoại lệ | try-with-resources quản lý vòng đời |
| Command injection | Input không tin cậy tạo command string tới sink | API an toàn theo contract/model đã cấu hình |
| Unsafe path | Input kiểm soát đường dẫn mà không có kiểm soát phù hợp | Path được giới hạn trong root theo cơ chế đã chứng minh |
| API misuse | Dùng overload/API sai contract | Dùng overload đúng với mục tiêu |
| Taint propagation | Nguồn đi qua helper/mapper tới sink | Dữ liệu bị loại khỏi đường nguy hiểm theo sanitizer đúng ngữ cảnh |

Không nên chỉ tạo negative bằng cách xóa toàn bộ code. Negative case cần **giữ phần lớn cấu trúc giống positive** và thay đổi đúng điều kiện khiến rule không còn áp dụng.

### 3.4. Test biên và test đường ngoại lệ

Với resource rule, test:

```java
import java.io.InputStream;

final class ResourceCases {
    static int read(InputStream in) throws Exception {
        return in.read();
    }
}
```

Ở đây ownership của in chưa rõ: caller có thể sở hữu stream và đóng sau; không thể tự kết luận method này luôn phải đóng. Rule cần contract ownership. Một positive test khác có thể mở resource trong method rồi không đóng:

```java
import java.io.FileInputStream;

final class LeakingResource {
    static int firstByte(String path) throws Exception {
        FileInputStream in = new FileInputStream(path);
        return in.read();
    }
}
```

Test nên bao gồm cả đường ném exception. Một rule chỉ phát hiện thiếu close trên đường bình thường nhưng bỏ qua exception path có thể bỏ sót leak; một rule coi mọi parameter stream đều phải đóng có thể báo dư.

## 4. Kiểm thử từng tầng: unit, fixture và integration

| Loại test | Phạm vi | Dùng để xác minh |
| --- | --- | --- |
| **Unit test helper** | Hàm matcher, abstract domain, fingerprint | Các thao tác cục bộ và bất biến nhỏ |
| **Rule fixture test** | Một hoặc vài file Java/bytecode | Positive/negative, message, location |
| **Semantic integration test** | Nhiều class, dependency và generated code | Overload, inheritance, call graph, source–sink |
| **Build integration test** | Maven/Gradle/compiler plugin | Source level, classpath, task ordering, exit code |
| **IDE/report integration test** | Marker, SARIF, source mapping | Định vị, suppression, revision và rendering |
| **End-to-end CI test** | Repository/commit mẫu | Scan completeness, baseline, gate và artifact provenance |

### 4.1. Unit test không thay thế fixture test

Một hàm abstract domain có thể được kiểm tra:

```text
join(NON_NULL, NULL) == MAYBE_NULL
join(NON_NULL, NON_NULL) == NON_NULL
join(MAYBE_NULL, x) == MAYBE_NULL
```

Nhưng unit test của join không chứng minh analyzer cập nhật đúng trạng thái trên CFG, duy trì tương quan nhánh hoặc xử lý alias trong heap. Cần fixture Java để kiểm tra **đường đi thực tế qua toàn bộ engine**.

### 4.2. Kiểm tra cả vị trí và nội dung finding

Một test rule không nên chỉ assert findings.size() == 1. Cũng cần kiểm tra:

1. Finding thuộc đúng rule;
2. Primary location là biểu thức cần cảnh báo;
3. Related locations/source–sink trace phù hợp nếu rule hỗ trợ;
4. Không có duplicate findings ngoài dự kiến;
5. Message không chứa path tuyệt đối hoặc dữ liệu nhạy cảm;
6. Suppression/metadata được áp dụng đúng.

### 4.3. Fixture phải nhỏ nhưng có ngữ cảnh đủ dùng

Fixture tối giản giúp hiểu rule, nhưng thiếu classpath hoặc API stubs có thể khiến test không kiểm tra được overload/contract. Với rule liên phương thức, hãy thêm các class tối thiểu để tái hiện đường gọi, thay vì tạo một file khổng lồ khó xác định nguyên nhân.

## 5. Ví dụ test fixture cho SQL injection và parameter binding

### 5.1. Positive: nối chuỗi không tin cậy

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

final class UnsafeSql {
    static void find(Connection connection, String userInput)
            throws SQLException {
        String sql =
                "SELECT id FROM users WHERE name = '" + userInput + "'";
        try (Statement statement = connection.createStatement()) {
            statement.executeQuery(sql);
        }
    }
}
```

Giả sử test harness cấu hình tham số userInput là nguồn không tin cậy và Statement.executeQuery(String) là sink SQL. Rule cần báo đường nối chuỗi tới sink.

### 5.2. Negative: bind giá trị đúng cách

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class BoundSql {
    static void find(Connection connection, String userInput)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setString(1, userInput);
            statement.executeQuery();
        }
    }
}
```

Giá trị vẫn không tin cậy, nhưng được bind tại vị trí tham số. Với model JDBC đúng, rule SQL injection **không nên coi việc bind value là nối vào SQL syntax**.

### 5.3. Không tạo negative quá đơn giản

Nếu negative test chỉ dùng literal "alice" thay cho input, nó không kiểm tra sanitizer/sink model. Rule có thể pass negative test dù vẫn báo nhầm mọi lần PreparedStatement.setString. Hãy giữ nguồn không tin cậy và thay đổi **cách đưa dữ liệu vào câu lệnh**.

### 5.4. Overload và sink semantics

Những API cùng tên có thể mang semantics khác nhau. Ví dụ:

```java
statement.executeQuery(sqlText);
preparedStatement.setString(1, userInput);
preparedStatement.executeQuery();
```

executeQuery(String) nhận SQL text; PreparedStatement.executeQuery() thực thi statement đã chuẩn bị. Rule cần resolve **declaring type và overload descriptor**, không chỉ match tên executeQuery.

## 6. Kiểm thử nullability và tương quan luồng điều khiển

### 6.1. Positive: gán null trước điểm dùng

```java
static int unsafeLength(String value, boolean clear) {
    if (clear) {
        value = null;
    }
    return value.length();
}
```

### 6.2. Negative: guard loại đường null

```java
static int guardedLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

### 6.3. Property nhạy với tương quan nhánh

```java
static int correlated(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ready";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

Khi đến value.length(), điều kiện enabled chắc chắn true; nhánh trước đã gán một literal khác null. Analyzer mất tương quan giữa hai lần kiểm tra enabled có thể báo false positive. Đây là fixture quan trọng cho **path sensitivity**.

### 6.4. Kiểm thử overload và hợp đồng nullness

```java
static int defaulted(String input) {
    String value =
            java.util.Objects.requireNonNullElse(input, "guest");
    return value.length();
}
```

Nếu analyzer không có model đúng cho Objects.requireNonNullElse, nó có thể báo dư. Test cần xác minh:

- API được resolve đúng theo Java/JDK đang test;
- Return value được hiểu là non-null theo hợp đồng;
- Fallback argument cũng được xem xét đúng;
- Một overload hoặc API tương tự có contract khác không bị áp nhầm model.

### 6.5. Negative tests không được che một lỗi khác

Một method có guard cho value nhưng dereference other chưa được kiểm tra vẫn phải phát finding tương ứng. Test không nên assert “file không có bất kỳ finding nào” khi chỉ muốn kiểm tra một rule/điểm dùng cụ thể; hãy assert theo **rule ID và location**.

## 7. Property-based testing: sinh nhiều chương trình, kiểm tra bất biến

### 7.1. Property-based khác test một danh sách ví dụ

Fixture thông thường chọn một số input/chương trình đại diện. Property-based testing tạo nhiều biến thể từ generator và kiểm tra một **bất biến tổng quát**.

Với static analyzer, đối tượng sinh thường là:

- AST hoặc chương trình Java nhỏ;
- Tên biến, tên method và cấu trúc lớp;
- Cây biểu thức, điều kiện nhánh, overload;
- Đồ thị lời gọi và chuỗi propagation;
- Cấu trúc resource lifecycle;
- Cấu hình suppression hoặc language level.

Chỉ sinh các giá trị runtime rồi gọi một method Java thông thường không đủ để kiểm tra parser hay rule phân tích source, trừ khi property của rule thực sự phụ thuộc runtime data.

### 7.2. Property phải nói rõ giả định

Ví dụ:

```text
Property:
    Renaming a local variable consistently must not change
    whether a null-dereference rule reports the same operation.

Preconditions:
    The rename does not collide with another symbol.
    It does not change a public API, reflection string, or serialization name.
    The program is valid at the selected Java language level.

Oracle:
    Compare normalized findings by semantic operation,
    not raw line number or generated variable name.
```

Nếu không nêu preconditions, một generator có thể đổi tên field được dùng qua reflection hoặc framework binding, làm thay đổi semantics và khiến test kết luận sai.

### 7.3. Ví dụ property: alpha-renaming

Một harness khái niệm:

```java
record AnalysisFinding(
        String ruleId,
        String enclosingMethod,
        String operationKind) {}

interface RuleTestHarness {
    java.util.Set<AnalysisFinding> analyze(String javaSource);
}

final class AlphaRenameProperty {
    static void check(
            RuleTestHarness harness,
            String source,
            String renamedSource) {
        var before = harness.analyze(source);
        var after = harness.analyze(renamedSource);
        if (!before.equals(after)) {
            throw new AssertionError(
                    "Consistent local rename changed semantic findings");
        }
    }
}
```

Đây là **mô hình test harness**, không phải API của một analyzer cụ thể. renamedSource phải được tạo bằng AST-aware transformation và bảo đảm không đổi symbol binding. Trong thực tế, normalize method/location/fingerprint theo semantics của test thay vì so toàn bộ AnalysisFinding như ví dụ đơn giản.

### 7.4. Các property có giá trị cho analyzer

| Property | Biến đổi | Kết quả kỳ vọng |
| --- | --- | --- |
| **Alpha-renaming** | Đổi tên local nhất quán, không collision | Finding semantics giữ nguyên |
| **Whitespace/comment invariance** | Thêm comment/format lại | Rule ngữ nghĩa giữ finding; vị trí có thể đổi |
| **File-order invariance** | Đổi thứ tự file đầu vào | Tập findings không đổi nếu project model giống nhau |
| **Deterministic rerun** | Chạy lại cùng snapshot/config | Tập kết quả ổn định theo guarantee của tool |
| **Shard invariance** | Thay cách phân hoạch được hỗ trợ | Không mất findings/coverage |
| **Incremental/full equivalence** | So scan incremental với full trên cùng revision | Findings tương đương theo matching policy |
| **Suppression locality** | Thêm suppression cho một occurrence | Chỉ findings trong phạm vi được chỉ định bị ảnh hưởng |
| **Version feature gating** | Chuyển source level | Parser/rule phản ứng theo tính năng được hỗ trợ |

Không phải property nào cũng là bất biến tuyệt đối. Ví dụ incremental/full equivalence chỉ hợp lệ khi cache/incremental engine cam kết tương đương và đã đủ invalidation dependencies. Hãy ghi rõ **phạm vi guarantee**.

## 8. Metamorphic testing: kiểm tra quan hệ giữa hai chương trình

Nhiều static analysis problems khó có oracle hoàn chỉnh cho mọi chương trình. Metamorphic testing giải quyết một phần bằng cách biến đổi chương trình và dự đoán **mối quan hệ giữa kết quả trước/sau**.

### 8.1. Biến đổi không đổi semantics

```java
// Before
static int length(String value) {
    return value.length();
}

// After: only whitespace and a comment were added
static int length ( String value ) {
    // Return the same operation.
    return value.length ( );
}
```

Nếu rule tìm null dereference dựa trên semantics, tập finding phải tương đương, dù line/column thay đổi. Rule style có thể có kết quả khác vì formatting là đối tượng nó kiểm tra; không áp một metamorphic expectation cho mọi rule.

### 8.2. Biến đổi đổi semantics có kiểm soát

```java
// Safe
if (value == null) {
    return 0;
}
return value.length();

// Mutated: guard was removed
return value.length();
```

Với cùng hợp đồng input cho phép null, xóa guard phải làm **tăng khả năng có finding NPE**. Test này kiểm tra rule phản ứng với thay đổi ngữ nghĩa mong đợi.

### 8.3. Metamorphic relation cần theo từng loại rule

| Biến đổi | Nullability rule | Style rule | SQL taint rule |
| --- | --- | --- | --- |
| Thêm comment | Thường không đổi finding | Có thể thay đổi nếu comment style là mục tiêu | Thường không đổi |
| Đổi tên local nhất quán | Thường không đổi | Có thể đổi nếu naming convention áp dụng | Thường không đổi |
| Thêm guard null hợp lệ | Có thể loại finding | Không nhất thiết đổi | Không nhất thiết đổi |
| Chuyển nối chuỗi SQL sang bind placeholder | Không liên quan trực tiếp | Không liên quan trực tiếp | Phải thay đổi kết quả theo model đúng |
| Đổi overload API | Có thể thay contract | Có thể không đổi | Có thể đổi sink semantics |

### 8.4. Kiểm thử vị trí riêng với kiểm thử ngữ nghĩa

Thêm comment trước method có thể làm finding dịch dòng. Metamorphic test nên so **rule + method/symbol + operation + path evidence**, đồng thời kiểm tra location mới thực sự trỏ đúng biểu thức trong transformed source.

Nếu chỉ bỏ line number khỏi phép so sánh, test có thể bỏ qua một lỗi định vị thực sự. Do đó cần hai assertion:

1. **Semantic equivalence:** cùng issue theo property;
2. **Location validity:** finding mới trỏ đúng node/region trong source mới.

## 9. Property-based generators cho Java programs

### 9.1. Sinh AST thường an toàn hơn sinh chuỗi tùy ý

Sinh ngẫu nhiên một chuỗi như:

```text
if (a { return .b(;
```

thường chỉ tạo syntax errors, không kiểm tra rule. Một generator tốt tạo AST theo grammar:

```text
Method
  -> Parameter declarations
  -> Local assignments
  -> Conditional branches
  -> Calls / returns
```

Sau đó pretty-print thành source, parse/compile ở language level mục tiêu, rồi chạy analyzer. Nếu chỉ test parser, syntax-invalid cases vẫn có giá trị nhưng phải tách thành **parser robustness tests**, không tính như test rule semantic.

### 9.2. Generator có giới hạn

Với nullness, có thể sinh:

- Một số parameter/local variables;
- Các giá trị abstract: null, non-null literal, unknown;
- Guard == null, != null, Objects.requireNonNull;
- Gán lại trước/sau nhánh;
- return, throw, break và loop có giới hạn;
- Dereference trên receiver được chọn.

Oracle có thể được xây bằng **mô hình tham chiếu đơn giản** cho chương trình nhỏ, hoặc gán nhãn các dạng sinh có thể chứng minh. Không được giả định một model đơn giản là oracle hoàn hảo cho toàn bộ Java.

### 9.3. Generator cho taint

Sinh đồ thị source → transformations → sink:

```text
Source: request parameter
Propagation: local assignment / helper return / field copy
Transformation: trim / strip / concatenation / encoder
Sink: SQL text / shell command / HTML output
```

Mỗi transformation phải có **ngữ nghĩa theo ngữ cảnh**. strip() không phải SQL sanitizer; HTML escaping cho một context không tự an toàn cho JavaScript hoặc URL context. Generator phải phân biệt:

- Data vẫn tainted;
- Data đã được encode đúng context;
- Data được bind như SQL parameter;
- Validation chỉ kiểm tra định dạng nhưng không làm mất taint;
- API không rõ model, kết quả cần là unknown/review.

### 9.4. Shrinking: rút gọn test thất bại

Khi property fail trên một chương trình có 200 statements, shrinking có thể tìm một ví dụ nhỏ hơn:

```text
200 statements
    -> 35 statements
    -> 8 statements
    -> 3 statements
```

Mục tiêu là giữ **điều kiện gây lỗi** nhưng loại phần không liên quan. Một minimized reproducer giúp xác định rule sai do alias, overload, branch correlation, suppression hay parser.

Không phải shrinker nào cũng giữ chương trình hợp lệ hoặc semantics. Sau mỗi bước thu gọn, cần compile/validate và xác nhận property còn fail.

## 10. Ví dụ JUnit-style cho rule fixture

API test kit khác nhau theo analyzer; đoạn sau dùng **adapter khái niệm** để minh họa cách viết test rõ ràng. analyzeFixture, findingAt và ruleId là helper của test harness giả định, không phải API chuẩn của PMD/SpotBugs/CodeQL.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

final class NullRuleFixtureTest {
    private final RuleTestHarness harness = createHarness();

    @Test
    void reportsDereferenceWithoutGuard() {
        String source = """
                final class Example {
                    int length(String value) {
                        return value.length();
                    }
                }
                """;

        var result = harness.analyzeFixture(source, 17);

        assertEquals(1, result.findings().size());
        assertEquals(
                "EXAMPLE.NULL_DEREFERENCE",
                result.findings().get(0).ruleId());
        assertTrue(result.findings().get(0).message()
                .contains("may be null"));
    }

    @Test
    void doesNotReportAfterNullGuard() {
        String source = """
                final class Example {
                    int length(String value) {
                        if (value == null) {
                            return 0;
                        }
                        return value.length();
                    }
                }
                """;

        var result = harness.analyzeFixture(source, 17);

        assertTrue(result.findings().stream()
                .noneMatch(f -> f.ruleId().equals(
                        "EXAMPLE.NULL_DEREFERENCE")));
    }

    // Test harness contract is intentionally abstract.
    private static RuleTestHarness createHarness() {
        throw new UnsupportedOperationException(
                "Bind this to the analyzer under test");
    }

    interface RuleTestHarness {
        AnalysisResult analyzeFixture(String source, int sourceLevel);
    }

    record Finding(String ruleId, String message) {}
    record AnalysisResult(List<Finding> findings) {}
}
```

### 10.1. Điều chỉnh ví dụ cho production test kit

Trong test kit thực, cần xác định:

- Analyzer có compile fixture hay chỉ parse source?
- Có cần dependency stubs, annotation processor hoặc classpath không?
- sourceLevel=17 được chuyển thành compiler/parser configuration nào?
- Harness có trả diagnostics khi compilation thất bại không?
- Finding location được kiểm tra theo line/column nào?
- Test có phân biệt rule finding với parser/build error không?

Nếu fixture không compile do cấu hình sai mà test vẫn chỉ nhìn danh sách findings rỗng, negative test có thể **pass giả**.

## 11. Kiểm thử suppression: một phần của contract rule

Suppression cho phép bỏ qua một finding cụ thể theo cơ chế của analyzer hoặc tổ chức. Nó có thể được khai báo bằng annotation, comment, configuration file, baseline hoặc workflow review. **Cú pháp và phạm vi hỗ trợ khác nhau giữa các công cụ**; không có một annotation/comment chung mà mọi Java analyzer đều hiểu.

### 11.1. Các câu hỏi suppression cần trả lời

1. **Ai** có quyền tạo suppression?
2. Suppression áp dụng cho **rule ID nào**?
3. Phạm vi là expression, dòng, method, class, package, file hay toàn project?
4. Có ẩn findings từ rule khác tại cùng vị trí không?
5. Có bắt buộc **reason** và ticket/reference không?
6. Có **owner**, ngày review hoặc expiry không?
7. Suppression có còn hợp lệ khi source/rule/model version thay đổi?
8. Có phát cảnh báo **unused/invalid suppression** không?
9. Suppression có được lưu trong report gốc và audit log không?

### 11.2. Suppression không đồng nghĩa sửa lỗi

Ví dụ:

```java
static int unsafe(String value) {
    // A hypothetical analyzer-specific suppression could be placed here.
    return value.length();
}
```

Nếu analyzer bỏ finding vì suppression, code vẫn có thể gây NPE. Trạng thái cần phân biệt:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Fixed** | Code/contract đã thay đổi để loại nguyên nhân |
| **Suppressed** | Finding bị ẩn/loại theo cơ chế được cấu hình |
| **False positive confirmed** | Có bằng chứng finding không áp dụng |
| **Accepted risk** | Rủi ro thật vẫn tồn tại nhưng được phê duyệt tạm |
| **Not analyzed** | Rule/scope không chạy hoặc scan chưa hoàn tất |

Không được dùng một nhãn resolved chung làm mất những khác biệt ấy.

### 11.3. Suppression chỉ nên có phạm vi nhỏ nhất

Giả sử một finding FP ở một method do framework đảm bảo tham số non-null. Nếu suppression được đặt ở **package** hoặc toàn rule, các method khác có thể chứa NPE thật nhưng bị ẩn.

Ưu tiên theo thứ tự:

1. Sửa model/hợp đồng để analyzer hiểu đúng;
2. Sửa code để làm invariant rõ ràng nếu phù hợp;
3. Suppress đúng finding/method với lý do khi có căn cứ;
4. Chỉ dùng file/package/project-wide exclusion khi có lý do phạm vi rộng đã review.

Không nên mở rộng suppression chỉ để làm dashboard xanh.

## 12. Kiểm thử suppression theo phạm vi và rule

### 12.1. Một suppression không được tắt nhầm rule khác

Giả sử cùng method có:

- Rule A: possible null dereference;
- Rule B: hard-coded secret;
- Rule C: SQL injection.

Suppression cho Rule A không được làm biến mất B và C, trừ khi cấu hình của tool ghi rõ phạm vi rộng hơn và chính sách chấp nhận điều đó.

### 12.2. Test matrix suppression

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| No suppression | Finding hợp lệ | Finding xuất hiện |
| Correct rule suppression | Suppress đúng rule/vị trí | Finding tương ứng bị suppress |
| Different rule at same line | Rule khác cùng vị trí | Finding rule khác vẫn xuất hiện |
| Outside scope | Suppression ở method A, finding ở method B | B không bị ảnh hưởng |
| Expired suppression | Hết ngày review/expiry theo policy | Báo hết hạn hoặc gate yêu cầu review |
| Missing reason | Thiếu rationale bắt buộc | Báo policy violation |
| Unused suppression | Rule không còn phát finding | Cảnh báo suppression không còn cần thiết |
| Stale fingerprint | Code path thay đổi đáng kể | Không tự suppress một finding mới khác |
| Invalid syntax/key | Suppression không được tool nhận | Diagnostic rõ, không âm thầm bỏ qua |
| Nested scope | Class + method suppression cùng tồn tại | Kết quả đúng precedence đã định nghĩa |

### 12.3. Ví dụ suppression registry trung lập

Đây là **mô hình dữ liệu**, không phải file cấu hình native của analyzer:

```yaml
suppression:
  id: "SUP-2026-021"
  tool: "ExampleAnalyzer"
  ruleId: "EXAMPLE.NULL_DEREFERENCE"
  repository: "orders-service"
  module: "orders-api"
  method: "OrderService.loadLabel(String)"
  findingFingerprint: "<fingerprint>"
  kind: "false-positive"
  reason: "Framework contract guarantees a non-null argument here."
  owner: "orders-team"
  reviewBy: "2027-03-31"
  reference: "QUALITY-482"
```

Các giá trị trên chỉ minh họa. Nếu đây là rủi ro thật cần chấp nhận, kind phải phản ánh **accepted-risk/waiver**, không ghi false positive. Một tổ chức có thể yêu cầu approver độc lập và biện pháp giảm thiểu cho rủi ro bảo mật.

### 12.4. Suppression hết hạn và thay đổi source

Nếu finding đã được suppress tại một fingerprint nhưng code refactor sang method khác, không tự động mang suppression cũ sang mọi occurrence mới. Cần matching có kiểm soát và test:

- Finding còn cùng nguyên nhân?
- Method/owner vẫn đúng?
- Rule semantics có thay đổi?
- Expiry đã tới chưa?
- Source path/symbol có chuyển?
- Có finding mới khác nhưng cùng rule ở vị trí gần đó?

**Suppression phải có thể tự hết hiệu lực hoặc yêu cầu review lại**, không trở thành một ngoại lệ vô thời hạn do quên dọn.

## 13. Phiên bản ngôn ngữ Java: nhiều chiều, không phải một con số

Khi nói “tool hỗ trợ Java 17”, cần hỏi rõ đang nói về **runtime của analyzer, source syntax, compiler semantics, bytecode hay thư viện runtime**.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Analyzer runtime JDK** | JDK chạy chính công cụ | Analyzer chạy bằng JDK 21 |
| **Source language level** | Cú pháp/ngữ nghĩa source được chấp nhận | `--release 11` |
| **Compiler version** | `javac` nào biên dịch | JDK 21 compiler |
| **Target bytecode level** | Class file được tạo cho runtime mục tiêu | `--release 17` tạo output phù hợp API/platform release 17 |
| **Runtime JDK của ứng dụng** | Môi trường thực thi artifact | Application chạy JDK 17 |
| **Preview features** | Tính năng preview phụ thuộc release và cờ bật | `--enable-preview` tương ứng release |
| **Library/API version** | API thật sự có trên classpath | `String.strip()` có từ Java 11 |

`--release` của `javac` phối hợp source language rules, target class version và API platform được phép cho release đó. `-source`/`-target` riêng có ngữ nghĩa khác và không tự bảo đảm API tương thích. Cần chọn đúng cấu hình theo compiler/build thực tế.

### 13.1. Ví dụ cú pháp khác nhau theo source level

Java 8:

```java
List<String> names = new ArrayList<>();
```

Java 10 trở lên có local variable type inference:

```java
var names = new ArrayList<String>();
```

Records trở thành tính năng chuẩn từ Java 16:

```java
record CustomerId(long value) {}
```

Sealed classes trở thành tính năng chuẩn từ Java 17:

```java
sealed interface Result permits Success, Failure {}
final class Success implements Result {}
final class Failure implements Result {}
```

Pattern matching for switch trở thành tính năng chuẩn trong Java 21:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> text;
        case Integer number -> "number=" + number;
        default -> "other";
    };
}
```

Các ví dụ chỉ dùng để minh họa mốc tính năng; **một analyzer cụ thể có thể hỗ trợ hoặc chưa hỗ trợ từng cú pháp**. Test phải chạy với đúng source level và preview flags được khai báo, không đoán parser support từ version JDK trên máy developer.

### 13.2. Runtime JDK của analyzer không bằng source level

Một analyzer chạy bằng JDK 21 vẫn có thể được cấu hình phân tích source Java 8. Ngược lại, analyzer chạy bằng JDK 17 có thể không hỗ trợ một số class file hoặc cú pháp mới hơn, tùy tool.

Hãy ghi riêng:

```text
analyzerRuntimeJdk = 21
compilerJdk = 21
sourceRelease = 17
targetRuntime = 17
previewEnabled = false
```

Ví dụ này có thể là cấu hình hợp lý nếu tool hỗ trợ; không có nghĩa mọi tool mặc định suy ra sourceRelease từ analyzerRuntimeJdk.

## 14. Kiểm thử tương thích parser, compiler và bytecode

### 14.1. Source parser tests

Với mỗi source level được hỗ trợ:

- Chương trình hợp lệ theo level phải parse;
- Cú pháp chưa được level đó hỗ trợ phải báo diagnostic đúng, không tạo AST sai mà vẫn chạy rule;
- Preview feature chỉ được nhận khi release/cờ preview phù hợp;
- Comment, text blocks, Unicode identifiers và generic syntax phải được xử lý theo contract;
- Parser error phải được phân biệt với finding của rule.

### 14.2. Semantic resolution tests

Parser hiểu cú pháp chưa đủ. Cần test:

- Overload resolution;
- Generic type substitution;
- Inheritance và method override;
- Interface/default methods;
- Annotations và nullness contracts;
- API có từ release mới;
- Module system và classpath/module path khi liên quan;
- Generated classes và annotation processors.

### 14.3. Bytecode tests

Analyzer bytecode nên có fixtures được biên dịch từ các source releases khác nhau, kiểm tra:

- Class file versions được hỗ trợ;
- Bridge/synthetic methods;
- Lambda/invokedynamic;
- Exception tables và control-flow edges;
- Debug line tables khi có/không có;
- Annotation retention;
- Compiler-generated patterns có ảnh hưởng rule không.

Không tự gắn một bytecode offset thành source line khi `LineNumberTable` thiếu hoặc không đủ. Test nên xác nhận analyzer báo **location unavailable** hoặc method/offset phù hợp thay vì tạo vị trí bịa.

### 14.4. Compiler version khác nhau có thể sinh bytecode khác

Cùng source có thể được biên dịch bằng compiler khác nhau hoặc flags khác nhau, tạo bytecode shape/metadata khác. Một rule bytecode cần test trên những compiler/target versions mà dự án cam kết hỗ trợ; nếu không, false positives có thể xuất hiện do synthetic structure.

## 15. Compatibility matrix cho rule

Một ma trận mẫu:

| Test dimension | Java 8 | Java 11 | Java 17 | Java 21 |
| --- | --- | --- | --- | --- |
| Parser source cơ bản | Required nếu hỗ trợ | Required | Required | Required |
| `var` local | Không hợp lệ | Hợp lệ | Hợp lệ | Hợp lệ |
| `String.strip()` | API không có trong Java 8 | Có | Có | Có |
| Text blocks | Không chuẩn | Không chuẩn | Chuẩn | Chuẩn |
| Records | Không hỗ trợ | Không hỗ trợ | Chuẩn | Chuẩn |
| Sealed classes | Không hỗ trợ | Không hỗ trợ | Chuẩn | Chuẩn |
| Pattern switch | Không hỗ trợ | Không hỗ trợ | Preview ở một số release/cấu hình trước đó | Chuẩn |
| Bytecode parsing | Theo class version của tool | Theo class version của tool | Theo class version của tool | Theo class version của tool |

Đây là **ma trận ngôn ngữ minh họa**, không phải cam kết hỗ trợ của một analyzer. Tổ chức cần xác định những release thực sự cần hỗ trợ và kiểm tra compiler/parser/tool versions tương ứng.

### 15.1. Không nhầm “không hỗ trợ” với “không có finding”

Nếu analyzer không parse được Java 21 pattern switch nhưng CI vẫn trả report rỗng, đó không phải chứng minh code sạch. Kết quả phải chứa diagnostic/coverage status; policy có thể:

- Chặn khi source level thuộc phạm vi bắt buộc nhưng analyzer không hỗ trợ;
- Chuyển sang analyzer/version hỗ trợ;
- Chỉ cho phép report-only trong pilot có giới hạn;
- Ghi rõ module/cú pháp chưa được phân tích.

Không nên im lặng bỏ file chứa syntax mới rồi báo `0 findings`.

### 15.2. Feature-gated rule behavior

Một rule nhận diện API có từ Java 11 cần kiểm tra:

1. Source level 8: code gọi API đó không thể biên dịch với platform Java 8 nếu không có thư viện thay thế; test phải phân biệt compile error và rule finding.
2. Source level 11+: method có thể tồn tại theo JDK platform; semantic resolution cần xác định đúng declaring type/descriptor.
3. Dependency tự định nghĩa method trùng tên: không được nhầm thành API JDK nếu owner/type khác.
4. Bytecode target: analyzer đọc descriptor/class references đúng ngay cả khi source không còn.

Rule không nên bật/tắt chỉ theo **tên method** mà bỏ qua type owner và version.

## 16. Property tests cho language-version invariants

### 16.1. Cùng ngữ nghĩa, nhiều cách viết

Một null check có thể viết:

```java
if (value == null) {
    return 0;
}
return value.length();
```

hoặc:

```java
return value == null ? 0 : value.length();
```

Trong những source levels hỗ trợ cả hai và cùng contract, nullability rule nên đưa ra kết quả tương đương về **khả năng dereference null**. Location và syntax tree khác nhau nên không nhất thiết giống hệt.

### 16.2. Cú pháp mới phải giữ property khi analyzer hỗ trợ

Một rule về nullness nên hiểu cùng semantics khi biểu diễn code qua các cấu trúc Java mới được hỗ trợ. Ví dụ pattern matching có thể tạo nhánh mà một biến được gán/kiểm tra theo flow scope. Test cần xác minh:

- Parser nhận syntax theo đúng source level;
- Flow scoping của pattern variable được hiểu;
- Rule chỉ phân tích vùng biến có hiệu lực;
- Không dùng AST shape cũ để giả định biến đã tồn tại ngoài scope.

### 16.3. Không ép kết quả giữa các source levels khi semantics khác

Một method dùng API chỉ có ở Java 11 không thể đem so trực tiếp với bản Java 8 nếu không có implementation/backport tương đương. Property test cần **định nghĩa mapping ngữ nghĩa** hoặc chỉ so các fixture tương đương thực sự.

### 16.4. Preview features là một chiều test riêng

Preview feature có thể cần compiler option và runtime flag tương ứng. Test matrix nên có:

```text
release N, preview disabled  -> syntax rejected as expected
release N, preview enabled  -> syntax accepted if tool supports it
release N+1                 -> feature may have changed/finalized
```

Không gộp preview mode vào kết quả của language level chuẩn. Khi feature được final, parser/AST shape có thể thay đổi; rule cần regression riêng.

## 17. Kiểm thử suppression qua các phiên bản Java

Suppression có thể dùng annotation Java, comment hoặc cấu hình ngoài. Khi source language level thay đổi:

- Annotation có thể được resolve khác nếu package/classpath thay đổi;
- Compiler có thể phát warning khác;
- Generated code có thể copy/mất annotation;
- Bytecode retention có thể không giữ annotation ở nơi analyzer cần;
- Tool có thể đổi parser hoặc cách gắn suppression vào AST;
- Rule ID thay đổi có thể khiến suppression cũ không còn match.

### 17.1. Ma trận suppression

| Chiều | Test |
| --- | --- |
| **Rule ID** | Đúng rule bị suppress, rule khác vẫn hiện |
| **Location** | Chỉ expression/line/method được chỉ định |
| **Nesting** | Method suppression và class suppression có precedence rõ |
| **Java source level** | Annotation/comment được parse đúng trên mọi level hỗ trợ |
| **Bytecode retention** | Suppression dựa annotation còn được nhìn thấy theo retention/engine contract |
| **Rule migration** | Rule đổi ID có xử lý suppression cũ theo migration policy |
| **Expiry** | Suppression quá hạn không được âm thầm coi là hợp lệ |
| **Unused suppression** | Cảnh báo khi nguyên nhân đã biến mất |
| **Generated source** | Suppression trong generated file không tạo ngoại lệ ngoài dự kiến |

### 17.2. @SuppressWarnings không phải giao thức chung

Java có annotation @SuppressWarnings, nhưng **tool nào hiểu key nào, áp dụng ở phạm vi nào và suppress rule gì là phụ thuộc công cụ**. Một annotation hợp lệ với compiler có thể không suppress PMD, SpotBugs hoặc một analyzer khác. Ngược lại, analyzer có thể có annotation/comment directive riêng.

Do đó:

1. Dùng suppression key chính thức của tool/version đang chạy;
2. Viết test xác nhận tool thật sự nhận directive;
3. Kiểm tra rule khác tại cùng vị trí không bị ẩn;
4. Không cho annotation chung chung thay thế risk waiver;
5. Lưu lý do và review date theo policy tổ chức.

### 17.3. Suppression và source/bytecode mapping

Nếu suppression được đặt trên source nhưng analyzer hoạt động trên bytecode, phải biết cơ chế mapping: annotation có được giữ? Source location có ánh xạ đúng method? Generated bridge/synthetic method có kế thừa suppression không? Những trường hợp này cần test riêng; không giả định một suppression source luôn điều khiển mọi finding bytecode.

## 18. Differential testing và so sánh các phiên bản analyzer

Khi nâng analyzer từ v1 lên v2, chạy cùng một tập fixture/repository để tìm:

- Findings mới xuất hiện;
- Findings biến mất;
- Rule ID đổi hoặc semantics thay đổi;
- Location dịch chuyển;
- Parser/compiler diagnostics mới;
- Suppression bắt đầu/kết thúc có hiệu lực;
- Thời gian/RAM và coverage thay đổi.

### 18.1. Differential testing không tự nói phiên bản nào đúng

Nếu v1 và v2 khác kết quả, không thể kết luận v2 tốt hơn vì “phát hiện nhiều hơn”, cũng không thể kết luận v1 tốt hơn vì “ít false positives hơn”. Cần oracle độc lập và phân loại từng thay đổi.

### 18.2. Quy trình nâng version

1. Chọn commit cố định và compatibility matrix đại diện;
2. Chạy v1/v2 cùng inputs, rules và scope tương đương;
3. Normalize findings bằng mapping rule đã review;
4. So TP/FP regression fixtures;
5. Kiểm tra parser support, diagnostics, suppression và source mapping;
6. So runtime, peak memory, timeouts và scan completeness;
7. Phê duyệt migration baseline/suppressions trước khi bật gate.

### 18.3. Semantic versioning của rule pack

Nếu nhóm tự phát triển rules, có thể quản lý version theo policy:

| Loại thay đổi | Tác động | Gợi ý quản lý |
| --- | --- | --- |
| **Patch** | Sửa bug nội bộ, không đổi intended behavior | Regression suite đầy đủ |
| **Minor** | Thêm rule mới hoặc thêm coverage tương thích | Release notes, baseline review |
| **Major** | Đổi semantics, severity mapping, suppression behavior hoặc bỏ rule | Migration guide, re-baseline có kiểm soát |

Đây là **quy ước gợi ý**, không phải chuẩn bắt buộc cho mọi tool. Điều quan trọng là ghi rõ **rule ID, version và thay đổi semantics**, không để cùng version number che giấu hành vi đã đổi.

## 19. Mutation testing: kiểm tra test suite có bắt được rule sai không

Mutation testing tạo các thay đổi có chủ đích vào rule implementation hoặc chương trình fixture để xem test có phát hiện không.

### 19.1. Mutations cho một nullness rule

Ví dụ các mutation:

- Xóa điều kiện `value == null`;
- Đảo `==` thành `!=`;
- Bỏ transfer function cho assignment `value = null`;
- Coi mọi method call là không thay đổi heap;
- Không enqueue successor khi abstract state thay đổi;
- Suppress tất cả findings của rule.

Một test suite tốt cần thất bại với những mutation làm rule sai. Nếu bỏ transfer function mà mọi tests vẫn pass, fixture chưa bao phủ assignment/flow behavior.

### 19.2. Mutations cho SQL taint rule

- Bỏ propagation qua return value;
- Xóa model cho `Statement.executeQuery(String)`;
- Coi `String.strip()` là sanitizer SQL;
- Coi `PreparedStatement.setString` là SQL syntax sink;
- Không theo alias khi string được gán qua biến trung gian;
- Chỉ phân tích controller hoặc repository, bỏ caller/callee.

Nếu test suite không phát hiện những mutation này, cần bổ sung positive/negative và interprocedural fixtures.

### 19.3. Mutation score cần diễn giải thận trọng

\[
\operatorname{MutationScore}
=
\frac{\text{killed non-equivalent mutants}}
{\text{total non-equivalent mutants}}.
\]

Mutant tương đương về ngữ nghĩa có thể không làm thay đổi kết quả đúng, nên không nên tính như một lỗi test suite. Mutation score cao không chứng minh rule hoàn toàn đúng; nó chỉ cho biết test suite phát hiện được những mutation đã tạo.

## 20. Kiểm thử performance và tính ổn định của rule

Một rule có thể đúng nhưng làm CI tăng từ 3 phút lên 40 phút do path explosion hoặc cache miss. Cần test:

- **Runtime** trên codebase nhỏ, trung bình và lớn;
- **Memory peak** theo method/module;
- **Path/solver counts**, loop iterations hoặc summary size nếu engine cung cấp;
- **Timeout behavior** và kết quả unknown;
- **Parallel vs sequential** finding equivalence theo guarantee;
- **Incremental vs full scan** trên cùng revision;
- **Determinism** của IDs, sorting, locations và suppression.

### 20.1. Không được coi timeout là negative test

Nếu một property test tạo chương trình lớn và analyzer timeout, test không thể kết luận “không có finding”. Kết quả phải là **incomplete/timeout**. Một CI gate bắt buộc rule đó cần phản ứng theo policy, không chuyển timeout thành pass.

### 20.2. Regression cho performance

Có thể đặt budget theo nhóm fixture:

```text
small AST fixture:          < 1 second
interprocedural fixture:    < 5 seconds
large synthetic project:    < 30 seconds
memory ceiling:             measured per runner class
```

Các ngưỡng trên chỉ là **ví dụ minh họa**; cần đo trên CI thật và đặt theo SLA. Không nên áp một con số tuyệt đối cho mọi runner, JDK và cache state.

## 21. Tổ chức regression corpus

Một corpus tốt lưu:

```text
fixtures/
  nullness/
    positive/
    negative/
    path-correlation/
    overloads/
  taint/
    sql-concatenation/
    prepared-statement/
    helper-propagation/
    generated-mapper/
  resources/
    normal-close/
    exceptional-close/
    ownership-contract/
  suppression/
    local/
    class-scope/
    expired/
  language/
    java-8/
    java-11/
    java-17/
    java-21/
    preview/
```

### 21.1. Mỗi fixture cần metadata tối thiểu

- Tên và mục tiêu của test;
- Rule IDs kỳ vọng;
- Positive/negative classification;
- Source language level và preview flags;
- Compiler/JDK hoặc bytecode target;
- Dependencies/stubs cần thiết;
- Expected locations hoặc semantic operation;
- Lý do nếu có suppression;
- Trạng thái known limitation nếu test cố ý vượt khả năng hỗ trợ.

### 21.2. Fixture phải có owner và lý do tồn tại

Một corpus tăng mãi có thể tạo nhiều test trùng lặp hoặc lỗi thời. Với mỗi fixture, nên biết nó bảo vệ regression nào, khi nào có thể gộp hoặc bỏ, và ai hiểu được semantics. Không xóa fixture chỉ vì một lần chạy mới không còn finding; có thể rule bị disable hoặc model thay đổi.

### 21.3. Không dùng snapshot report làm oracle duy nhất

Snapshot hữu ích để kiểm tra format/report schema, nhưng semantic correctness nên assert **rule/location/evidence** theo kỳ vọng độc lập. Khi line number thay đổi hợp lệ, snapshot lớn có thể tạo noise; khi rule bị sai nhưng snapshot được cập nhật theo output mới, test có thể chấp nhận lỗi.

## 22. Đưa kiểm thử rule vào CI

Một pipeline phát triển rule có thể gồm:

```mermaid
flowchart TD
    A["Rule source + specification"] --> B["Unit tests for helper/domain"]
    B --> C["Positive and negative Java fixtures"]
    C --> D["Property / metamorphic tests"]
    D --> E["Suppression and language matrix"]
    E --> F["Performance + mutation regression"]
    F --> G["Build integration and report validation"]
    G --> H{"All required checks pass?"}
    H -->|"No"| I["Reject rule-pack change"]
    H -->|"Yes"| J["Version and publish rule pack"]
```

### 22.1. Pull request của rule pack

Khi developer sửa rule:

1. Yêu cầu ít nhất một **positive fixture** thể hiện bug/security cần phát hiện;
2. Yêu cầu negative fixture tương ứng để chống false positive;
3. Nếu thay đổi flow/path/suppression, thêm property/metamorphic tests;
4. Chạy compatibility matrix cho các source levels được hỗ trợ;
5. Kiểm tra report schema, rule IDs, location và suppression;
6. Chạy performance/regression suite;
7. Review security semantics nếu thay source/sink/sanitizer model.

### 22.2. Chạy test nhanh và test sâu

```text
Fast PR:
    unit + focused fixtures + core negative tests

Full rule validation:
    property-based + metamorphic + language matrix
    mutation + large corpus + performance

Release:
    complete compatibility suite + report/gate integration
```

Không được đẩy **một regression bảo mật bắt buộc** ra nightly rồi phát hành rule pack trước khi nightly hoàn tất. Có thể phân tầng test theo chi phí nhưng release policy phải nêu rõ điều kiện.

### 22.3. Kết quả CI phải phân biệt test failure và unsupported case

Ví dụ:

| Trạng thái | Diễn giải |
| --- | --- |
| Assertion fail | Rule không thỏa expected behavior |
| Parser/compiler fail ngoài dự kiến | Compatibility regression hoặc fixture/build lỗi |
| Unsupported language level theo thiết kế | Kết quả có chủ đích nhưng phải được ghi nhận |
| Timeout | Chưa hoàn tất, không phải test pass |
| Flaky property seed | Cần lưu seed/reproducer và điều tra |
| Suppression policy fail | Cơ chế exception không đúng yêu cầu |

Nếu generator property-based tìm được một seed làm fail, lưu **seed và minimized reproducer** để lần sau có thể tái hiện.

## 23. Bài tập thực hành có đáp án

### Bài 1. Positive nhưng thiếu negative

Một SQL injection rule có 30 positive tests dùng phép nối chuỗi và không có negative tests.

**Câu hỏi:** Rủi ro lớn nhất là gì? Bổ sung test nào trước?

**Đáp án:** Rule có thể báo nhầm mọi input không tin cậy, kể cả giá trị được bind an toàn. Bổ sung negative dùng PreparedStatement với placeholder cố định, giữ nguyên nguồn không tin cậy, đồng thời kiểm tra overload executeQuery() không tham số.

### Bài 2. Test chỉ kiểm tra số lượng

Một test assert findings.size() == 1, nhưng finding nằm ở dòng import thay vì dereference.

**Câu hỏi:** Test đã đủ chưa?

**Đáp án:** Chưa. Cần kiểm tra rule ID, primary location, symbol/operation và evidence. Một finding sai vị trí vẫn có thể làm số lượng đúng.

### Bài 3. Property alpha-renaming

Một local variable value được đổi tên thành candidate đồng nhất; rule nullness bắt đầu không còn báo.

**Câu hỏi:** Có thể kết luận rule sai không?

**Đáp án:** Nếu transformation giữ symbol binding và semantics, finding đáng lẽ giữ nguyên. Cần kiểm tra parser, name-based heuristic, suppression key hoặc fingerprint. Nếu tên bị framework/reflection/serialization sử dụng, transformation không còn tương đương và property phải loại trường hợp đó.

### Bài 4. Thêm comment làm line dịch

Sau khi thêm comment, nullness finding chuyển từ dòng 20 sang 24.

**Câu hỏi:** Metamorphic test nên so gì?

**Đáp án:** So semantic finding theo rule, method/operation và trace; đồng thời xác nhận location mới trỏ đúng node ở dòng 24. Không bắt buộc line number giữ nguyên.

### Bài 5. Negative fixture bị compile lỗi

Một test kỳ vọng không có SQL finding, nhưng fixture thiếu dependency nên compiler không resolve PreparedStatement.

**Câu hỏi:** Kết quả rỗng có thể pass không?

**Đáp án:** Không. Test phải phân biệt compilation/resolution failure với analyzer hoàn tất không phát finding. Fixture chưa cung cấp đầu vào hợp lệ cho property cần kiểm tra.

### Bài 6. Guard null và tương quan nhánh

Một rule báo possible NPE trong if (enabled) { value = "x"; } if (enabled) { value.length(); }.

**Câu hỏi:** Loại test nào giúp xác định lỗi?

**Đáp án:** Path-correlation fixture và property test giữ nguyên hai điều kiện tương đương. Kiểm tra CFG, abstract-state join và path sensitivity; thêm positive mutation bỏ assignment/đổi điều kiện để chứng minh rule vẫn phát hiện đường null thật.

### Bài 7. Suppression quá rộng

Một method có false positive NPE và hard-coded secret cùng dòng. Developer thêm suppression ở cấp class.

**Câu hỏi:** Cần test gì?

**Đáp án:** Suppression locality: rule NPE cụ thể bị suppress; secret rule vẫn hiện; findings ở method khác vẫn hiện. Kiểm tra phạm vi class có rộng hơn policy cho phép không.

### Bài 8. @SuppressWarnings không có hiệu lực

Developer thêm annotation hợp lệ theo Java compiler nhưng finding của analyzer vẫn xuất hiện.

**Câu hỏi:** Có phải analyzer bị lỗi?

**Đáp án:** Không nhất thiết. Analyzer có thể không hỗ trợ key đó hoặc dùng cơ chế suppression riêng. Kiểm tra tài liệu tool/version và viết fixture cho directive thực sự được hỗ trợ; không giả định mọi @SuppressWarnings đều áp dụng cho mọi analyzer.

### Bài 9. Suppression hết hạn

Một suppression được review đến ngày 31/03 nhưng CI vẫn bỏ finding vào tháng 5.

**Câu hỏi:** Lỗi thuộc rule hay policy?

**Đáp án:** Có thể là lỗi suppression/policy integration. Cần test expiry enforcement, timezone/date source, trạng thái expired và behavior của gate. Không để suppression cũ tự có hiệu lực vô hạn.

### Bài 10. Java 21 syntax trên parser Java 17

Fixture dùng pattern switch chuẩn Java 21 nhưng test harness cấu hình source level 17.

**Câu hỏi:** Analyzer không parse được có chứng minh rule bị lỗi?

**Đáp án:** Chưa. Đầu vào không hợp lệ với source level đã chọn. Cần chạy compatibility test Java 21 với tool/parser hỗ trợ, đồng thời test rằng Java 17 mode báo syntax unsupported đúng cách, không trả kết quả sạch giả.

### Bài 11. Analyzer runtime và source level

Analyzer chạy trên JDK 21, dự án compile với `--release 11`.

**Câu hỏi:** Có thể để analyzer tự giả định source level 21 không?

**Đáp án:** Không. Runtime JDK của analyzer và source release của dự án là hai cấu hình khác nhau. Cần truyền đúng source level/classpath/API platform để parser và semantic resolution khớp build.

### Bài 12. API String.strip()

Rule nhận diện String.strip() như một phép biến đổi an toàn cho SQL vì nó loại khoảng trắng.

**Câu hỏi:** Test nào phơi bày lỗi model?

**Đáp án:** Positive taint test: input không tin cậy qua strip() rồi nối vào SQL text vẫn phải bị báo. strip() không encode SQL syntax và không phải sanitizer SQL. Có thể thêm test Java 8 để phân biệt API không có trong platform release đó với test trên Java 11+.

### Bài 13. Rule đổi ID

Rule v1 NULL-01 được đổi thành NULL-RECEIVER-02 trong v2; suppression cũ không còn tác dụng.

**Câu hỏi:** Cần quản lý thế nào?

**Đáp án:** Có rule migration mapping được review, test suppression tương thích hoặc yêu cầu review lại. Không tự đoán ID mới từ title; ghi rõ nếu semantics thay đổi hoặc rule bị split/merge.

### Bài 14. Property generator tạo syntax rác

Một generator tạo 10.000 chuỗi Java tùy ý; 9.900 chuỗi không parse được.

**Câu hỏi:** Điều này kiểm thử rule semantic tốt không?

**Đáp án:** Không. Nó chủ yếu kiểm thử parser robustness. Với rule semantic, sinh AST/chương trình hợp lệ theo grammar, compile ở language level mục tiêu, và tách syntax-fuzz tests khỏi property tests của rule.

### Bài 15. Mutation xóa propagation

Khi xóa propagation qua return value, toàn bộ test suite vẫn pass.

**Câu hỏi:** Corpus còn thiếu điều gì?

**Đáp án:** Thiếu interprocedural taint fixture có source ở caller, return qua helper và sink ở caller/callee khác. Bổ sung positive/negative cases và mutation regression để kiểm tra summary/return propagation.

### Bài 16. Differential analyzer versions

Analyzer v2 phát hiện nhiều findings hơn v1 trên cùng commit.

**Câu hỏi:** Có thể kết luận v2 tốt hơn không?

**Đáp án:** Không chỉ dựa số lượng. Cần phân loại new/removed/moved, kiểm tra rule/model/scope changes, xác minh TP/FP trên corpus và performance/coverage. Findings tăng có thể là coverage tốt hơn hoặc FP tăng.

### Bài 17. Incremental và full scan khác nhau

Full scan phát hiện SQL taint, incremental scan không phát hiện trên cùng revision.

**Câu hỏi:** Nên xử lý thế nào?

**Đáp án:** Kiểm tra dependency invalidation, changed files, call graph/summary cache và source/sink context. Nếu engine cam kết equivalence thì đây là regression; nếu incremental mode có giới hạn, phải ghi rõ và không dùng nó làm gate duy nhất cho property ấy.

### Bài 18. Preview feature

Một fixture preview syntax pass ở release N với preview enabled, nhưng fail ở release N+1 khi feature đã thay đổi/finalize.

**Câu hỏi:** Có nên giữ expected output cũ không?

**Đáp án:** Không tự giữ. Cần cập nhật fixture theo grammar/semantics chính thức của release mới, kiểm tra parser AST và rule behavior. Preview và finalized feature là hai chế độ có thể khác nhau.

### Bài 19. Suppression trên generated source

Annotation processor sinh class có annotation suppression, nhưng bytecode analyzer không nhìn thấy annotation do retention/placement.

**Câu hỏi:** Cần kiểm tra gì?

**Đáp án:** Xác minh retention policy, generated source, compiled bytecode và cơ chế suppression của analyzer. Nếu tool không hỗ trợ, dùng policy mechanism khác có audit; không giả định source annotation luôn truyền tới bytecode finding.

### Bài 20. Performance regression

Một rule mới vẫn pass mọi fixtures nhưng thời gian CI tăng gấp 8 lần và timeout trên module lớn.

**Câu hỏi:** Có nên phát hành rule ngay?

**Đáp án:** Chưa. Cần profile nguyên nhân, test complexity, memory/solver budgets, timeout semantics và khả năng giảm work. Nếu timeout làm thiếu coverage, report phải incomplete; không được phát hành với gate pass giả chỉ vì positive/negative fixtures nhỏ đều pass.

## 24. Checklist review một thay đổi rule

1. **Specification:** Rule phát biểu một property rõ, có phạm vi và giả định?
2. **Positive cases:** Có fixture cho từng đường lỗi chính, overload và API quan trọng?
3. **Negative cases:** Có cặp an toàn gần giống positive để chống false positive?
4. **Boundary paths:** Có nhánh, loop, exception, alias, return/field propagation khi phù hợp?
5. **Semantic resolution:** Có test classpath, inheritance, overload và library contracts?
6. **Property tests:** Có bất biến thích hợp như alpha-renaming, whitespace hoặc file-order invariance?
7. **Metamorphic tests:** Biến đổi giữ semantics và biến đổi đổi semantics có expected relation rõ?
8. **Generators:** Sinh chương trình hợp lệ, bounded, reproducible; seed và minimized reproducer được lưu?
9. **Oracle:** Expected behavior được review độc lập, không chỉ snapshot output cũ?
10. **Suppression:** Key, scope, locality, expiry, reason và interaction với rule khác đã được test?
11. **Language matrix:** Source level, preview, JDK/compiler, target bytecode và runtime API đã phân biệt?
12. **Bytecode:** Synthetic methods, line mapping, class version và metadata được kiểm tra?
13. **Regression:** Corpus giữ lại những FP/FN và production bugs đã từng gặp?
14. **Mutation:** Test suite có phát hiện các mutation quan trọng của rule?
15. **Differential:** Upgrade rule/tool có mapping ID, semantic review và baseline migration?
16. **Performance:** Runtime/RSS/path budgets và timeout behavior đạt ngưỡng?
17. **Output:** Rule ID, message, location, fingerprint và SARIF/report schema đúng?
18. **CI:** Test nhanh/sâu và release validation được phân tầng rõ, không bỏ test bắt buộc?
19. **Compatibility:** Unsupported syntax hoặc incomplete scan không được báo như clean result?
20. **Documentation:** Rule help, limitation, suppression instructions và version support có cập nhật?

## 25. Tổng kết

1. **Kiểm thử rule cần cả positive và negative cases**; chỉ kiểm tra finding xuất hiện sẽ không kiểm soát được false positives.
2. **Test oracle phải độc lập với implementation** và kiểm tra rule ID, location, evidence chứ không chỉ số lượng findings.
3. **Property-based testing** cho static analyzer nên sinh AST/chương trình Java hợp lệ và kiểm tra các bất biến có preconditions rõ.
4. **Metamorphic testing** kiểm tra quan hệ trước/sau các biến đổi như alpha-renaming, comment/format, guard hoặc parameter binding; semantics và source location cần được kiểm tra riêng.
5. **Suppression là một phần contract của rule**: phải đúng rule, đúng scope, có lý do/owner/review và không che findings không liên quan.
6. **False positive suppression khác accepted-risk waiver**; suppression không sửa lỗi, và trạng thái hết hạn/unused phải được kiểm tra.
7. **Java version có nhiều chiều**: analyzer runtime JDK, source level, compiler, target bytecode, runtime và preview flags; không thể gộp thành một con số.
8. **Compatibility matrix** cần kiểm tra parser, semantic resolution, bytecode, generated code và API models theo những release dự án hỗ trợ.
9. **Differential và mutation testing** giúp phát hiện regression khi đổi rule/model/tool, nhưng mọi thay đổi vẫn cần oracle và review ngữ nghĩa.
10. **CI đáng tin** giữ regression corpus, seed/reproducer, performance budgets và phân biệt fail, unsupported, timeout với kết quả sạch.

**Kết luận:** Một rule phân tích tĩnh chỉ đáng tin khi test suite chứng minh được **nó bắt đúng mẫu lỗi, không báo nhầm những trường hợp an toàn, giữ kết quả qua các biến đổi tương đương, tôn trọng suppression trong phạm vi được phép và hiểu đúng phiên bản Java mà dự án sử dụng**. Kiểm thử property, suppression và language compatibility giúp nhóm nâng cấp analyzer/rule có kiểm soát, bảo vệ chất lượng findings và đưa các luật vào IDE, build, CI mà không biến cảnh báo nhiễu hoặc lỗ hổng bị che thành trạng thái xanh giả.
