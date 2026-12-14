# Phân biệt phát hiện lỗi với khả năng tự động sinh bản sửa

Một công cụ phân tích tĩnh Java có thể nhận ra rằng một biểu thức có nguy cơ gây lỗi, nhưng điều đó **không có nghĩa công cụ biết chính xác nên sửa chương trình như thế nào**. Phát hiện lỗi và sinh bản sửa là hai bài toán liên quan nhưng khác nhau.

Ví dụ, analyzer thấy một giá trị có thể là `null` trước khi gọi `length()`. Nó có thể chứng minh rằng một đường điều khiển dẫn tới dereference khi giá trị chưa được bảo đảm non-null. Nhưng ý định của chương trình có thể là từ chối request, dùng chuỗi mặc định, bỏ qua bản ghi, trả kết quả rỗng hoặc để exception truyền lên tầng gọi. Mỗi lựa chọn tạo ra hành vi khác nhau. Không có một phép thay thế cú pháp chung nào tự động đúng trong mọi ứng dụng.

Bài học thuộc chương **Thiết kế và kiểm thử luật** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là phân biệt diagnostic với repair, hiểu vì sao một rule có thể phát hiện tốt nhưng không có autofix an toàn, thiết kế các mức đề xuất sửa, xây dựng preconditions và kiểm thử bản sửa Java, rồi tích hợp quy trình vào IDE, build và CI.

**Nguyên tắc cốt lõi:** Một finding trả lời **“điều gì có thể sai và bằng chứng ở đâu?”**. Một fix trả lời **“cần thay đổi code thế nào để sửa đúng ý định mà không làm hỏng hành vi khác?”**. Không nên đánh đồng hai câu hỏi.

## 1. Detection và repair là hai đầu ra khác nhau

Một rule phân tích tĩnh thường có thể tạo ra diagnostic với:

- Rule ID và mô tả vấn đề.
- File, dòng, cột hoặc logical location.
- Biểu thức, symbol, method hoặc field liên quan.
- Trace/đường dữ liệu hay điều kiện dẫn đến cảnh báo.
- Severity và đôi khi confidence.
- Thông tin bổ sung giúp người phát triển xác minh.

Một hệ thống sinh bản sửa cần thêm:

- Một hoặc nhiều **candidate edits**.
- Preconditions xác định code hiện tại có phù hợp để áp dụng không.
- Lý do lựa chọn cách sửa và những giả định về ý định.
- Kiểm tra xung đột với edits khác.
- Cách preview, áp dụng và hoàn tác.
- Kiểm tra sau sửa: parse, compile, tests và phân tích lại.

| Khía cạnh | Phát hiện lỗi (detection) | Sinh bản sửa (repair) |
| --- | --- | --- |
| Câu hỏi | Có mẫu lỗi hoặc đường nguy hiểm không? | Thay đổi nào giải quyết đúng vấn đề? |
| Bằng chứng | AST, type, CFG, data flow, contract, trace | Bằng chứng lỗi cộng thêm ý định, preconditions và phạm vi edit |
| Đầu ra | Diagnostic/finding | Patch, code action hoặc repair candidate |
| Rủi ro | False positive/false negative | Sửa sai semantics, làm hỏng code hoặc che lỗi |
| Kiểm chứng | Finding có căn cứ không? | Patch có đúng, an toàn và phù hợp không? |

Một analyzer có thể **phát hiện chính xác nhưng không thể tự chọn fix**. Đây không phải thiếu sót tự động; đó có thể là quyết định thiết kế đúng khi thông tin về ý định chưa đủ.

## 2. Luồng xử lý từ rule đến bản sửa

Có thể mô hình hóa quy trình thành các bước:

~~~mermaid
flowchart TD
    A["Java source / bytecode"] --> B["Rule detector"]
    B --> C{"Có bằng chứng vi phạm?"}
    C -->|Không| D["Không tạo finding"]
    C -->|Có| E["Diagnostic + evidence"]
    E --> F{"Có repair strategy phù hợp?"}
    F -->|Không| G["Giải thích và hướng dẫn sửa thủ công"]
    F -->|Có| H["Kiểm tra preconditions"]
    H --> I{"Patch áp dụng được?"}
    I -->|Không| G
    I -->|Có| J["Tạo candidate edit"]
    J --> K["Preview / review"]
    K --> L["Apply patch"]
    L --> M["Parse, compile, test, analyze again"]
~~~

Đây là **mô hình khái niệm**. Một số IDE hiển thị code action ngay cạnh diagnostic; một số analyzer chỉ xuất báo cáo, còn công cụ khác chịu trách nhiệm tạo patch. Một hệ thống automated program repair có thể thử nhiều candidate và đánh giá chúng bằng test suite.

### Các tầng không nên gộp

1. **Detection:** rule xác định vấn đề.
2. **Explanation:** rule cung cấp bằng chứng và ngữ cảnh.
3. **Fix proposal:** tạo một hoặc nhiều cách sửa khả dĩ.
4. **Applicability check:** xác minh patch có áp dụng đúng vị trí và điều kiện.
5. **Validation:** kiểm tra code sau sửa.
6. **Acceptance:** người phát triển hoặc policy quyết định chấp nhận.

Một finding có thể hợp lệ ở bước 1 nhưng không vượt qua bước 3 hoặc 4. Một patch có thể áp dụng được ở bước 4 nhưng vẫn thất bại ở bước 5.

## 3. Các mức hỗ trợ sửa tự động

Không phải mọi công cụ đều dùng cùng tên, nhưng có thể phân biệt các mức sau:

| Mức | Hình thức | Mức tự động |
| --- | --- | --- |
| **Không có fix** | Diagnostic và giải thích | Người phát triển tự quyết định |
| **Hướng dẫn sửa** | Gợi ý API hoặc cách xử lý | Người phát triển viết code |
| **Candidate fix** | Một hoặc nhiều lựa chọn sửa | Người phát triển chọn |
| **Quick fix / code action** | IDE tạo patch tại vị trí cảnh báo | Người phát triển preview/apply |
| **Safe automatic fix** | Tool áp dụng patch khi preconditions rõ | Có thể tự động trong phạm vi cho phép |
| **Automated program repair** | Tạo và thử nhiều candidate | Cần validation mạnh và policy chấp thuận |

**Quick fix không tự động đồng nghĩa với safe fix.** Nó có thể chỉ là thao tác tiện lợi mà người dùng vẫn phải review. Tương tự, một bản sửa tự động được áp dụng thành công về mặt văn bản chưa chắc sửa đúng bug.

### Khi nào nên không cung cấp autofix?

- Có nhiều cách sửa với semantics khác nhau.
- Cần biết yêu cầu nghiệp vụ hoặc chính sách bảo mật.
- Chưa xác định ownership của object/resource.
- Phải thay đổi API hoặc schema ở nhiều module.
- Chỉ có thể sửa an toàn bằng cách thay đổi kiến trúc.
- Patch có thể thay đổi exception behavior hoặc transaction boundary.
- Tool thiếu thông tin về version Java hoặc framework contract.

**Không có autofix** đôi khi là kết quả có trách nhiệm hơn một patch đoán ý định.

## 4. Detection confidence khác fix confidence

Cần tách ít nhất ba khái niệm:

- **Severity:** hậu quả có thể có nếu vấn đề tồn tại.
- **Detection confidence:** mức độ tin cậy rằng diagnostic phản ánh đúng một vấn đề theo model của rule.
- **Fix confidence:** mức độ tin cậy rằng candidate patch đúng với ý định và không gây thay đổi không mong muốn.

Ví dụ:

| Tình huống | Detection confidence | Fix confidence |
| --- | --- | --- |
| Tạo exception nhưng không throw trong một guard clause rõ ràng | Cao | Có thể cao nếu sửa đúng statement thành throw |
| Giá trị có thể null trước dereference | Cao theo data-flow model | Thấp nếu chưa biết nên reject, default hay skip |
| SQL input đi tới sink | Cao nếu source/sink model chính xác | Trung bình/thấp nếu chưa biết query structure và dynamic identifiers |
| Collection generic mismatch | Cao về mismatch kiểu | Thấp nếu chưa biết collection hay argument mới là kiểu đúng |
| Resource mở nhưng không đóng trên một nhánh | Cao nếu ownership rõ | Có thể cao khi chuyển sang try-with-resources, nhưng cần kiểm tra scope/exception |

Một rule có thể phát hiện với confidence cao nhưng **không có repair strategy an toàn**. Không nên hạ severity chỉ vì không có autofix; hai thuộc tính này trả lời hai câu hỏi khác nhau.

## 5. Vì sao phát hiện dễ hơn chọn bản sửa?

Analyzer thường chỉ cần chứng minh một điều kiện vi phạm hoặc một đường có thể xảy ra. Chẳng hạn:

~~~java
static int length(String value) {
    return value.length();
}
~~~

Nếu contract cho phép `value == null`, analyzer có thể cảnh báo dereference. Nhưng muốn sửa, nó phải biết hành vi mong muốn:

~~~java
static int length(String value) {
    if (value == null) {
        throw new IllegalArgumentException("value is required");
    }
    return value.length();
}
~~~

Hay:

~~~java
static int length(String value) {
    return value == null ? 0 : value.length();
}
~~~

Hoặc:

~~~java
static java.util.Optional<Integer> length(String value) {
    return java.util.Optional.ofNullable(value).map(String::length);
}
~~~

Ba cách trên đều có thể loại đường NPE, nhưng **semantics khác nhau**:

- Từ chối input.
- Chấp nhận null như một trường hợp có độ dài 0.
- Biểu diễn kết quả có thể vắng mặt qua Optional.

Không thể chọn một cách chỉ dựa vào việc thấy `value.length()`.

### Detection thường có thể dùng một abstraction hẹp

Rule chỉ cần biết `value` có trạng thái `MAYBE_NULL`. Repair phải biết thêm **contract của API, người gọi, dữ liệu và yêu cầu nghiệp vụ**. Vì vậy, repair thường cần nhiều thông tin hơn detection.

## 6. Ví dụ dễ sửa: tạo exception nhưng quên throw

~~~java
static void requireValid(boolean valid) {
    if (!valid) {
        new IllegalArgumentException("invalid account");
    }
    performOperation();
}
~~~

Câu `new IllegalArgumentException(...)` tạo object rồi bỏ đi. Nếu ý định là dừng khi `valid == false`, chương trình đang tiếp tục thực thi.

Một checker có thể phát hiện mẫu **exception object created but not thrown**. Khi AST xác nhận đây là một expression statement độc lập trong nhánh kiểm tra, một candidate fix hợp lý là:

~~~java
static void requireValid(boolean valid) {
    if (!valid) {
        throw new IllegalArgumentException("invalid account");
    }
    performOperation();
}
~~~

### Vì sao trường hợp này có thể có fix confidence cao?

- Expression là phép tạo exception.
- Giá trị trả về không được sử dụng.
- Nó nằm trong nhánh điều kiện có vẻ nhằm từ chối input.
- Thêm `throw` là thay đổi cục bộ.
- Có thể kiểm tra compilation và test cho cả hai nhánh.

Tuy vậy, rule vẫn cần kiểm tra ngữ cảnh. Nếu code cố ý tạo exception để truyền cho một API logging hoặc một factory có side effect khác, không thể áp dụng patch một cách mù quáng. Trong ví dụ này, biểu thức bị bỏ đi nên không có API nhận object.

**Bài học:** Fix an toàn hơn khi rule hiểu được cấu trúc và ý định tại call site, không chỉ tìm một chuỗi `new Exception`.

## 7. Ví dụ không có một fix chung: null dereference

~~~java
static int userNameLength(User user) {
    return user.getName().length();
}
~~~

Một analyzer có thể thấy `user` hoặc `getName()` có thể null. Nhưng những cách sửa có ý nghĩa khác nhau:

**Cách A — yêu cầu tham số không null:**

~~~java
static int userNameLength(User user) {
    java.util.Objects.requireNonNull(user, "user");
    return user.getName().length();
}
~~~

Cách này chỉ bảo vệ `user`. Nếu `getName()` vẫn có thể trả null thì dereference sau vẫn có nguy cơ.

**Cách B — kiểm tra tên:**

~~~java
static int userNameLength(User user) {
    if (user == null || user.getName() == null) {
        return 0;
    }
    return user.getName().length();
}
~~~

Cách này coi trường hợp thiếu dữ liệu là độ dài 0, có thể sai nghiệp vụ.

**Cách C — từ chối input không hợp lệ:**

~~~java
static int userNameLength(User user) {
    if (user == null) {
        throw new IllegalArgumentException("user is required");
    }
    String name = user.getName();
    if (name == null) {
        throw new IllegalStateException("user name is missing");
    }
    return name.length();
}
~~~

**Cách D — đổi contract trả kết quả có thể vắng mặt:**

~~~java
static java.util.OptionalInt userNameLength(User user) {
    if (user == null || user.getName() == null) {
        return java.util.OptionalInt.empty();
    }
    return java.util.OptionalInt.of(user.getName().length());
}
~~~

Cách D có thể yêu cầu sửa caller và public API. Nó không phải một quick fix cục bộ.

### Kết luận cho rule nullness

Rule nên cung cấp:

- Biểu thức dereference và trace trạng thái null.
- Nguồn của trạng thái nullable.
- Contract/annotation liên quan.
- Vị trí có thể đặt guard.

Nó chỉ nên tạo autofix nếu **policy về null** đã được xác định rõ và preconditions đủ mạnh. Nếu chưa, hãy đưa hướng dẫn và để người phát triển chọn semantics.

## 8. Ví dụ có điều kiện: so sánh String bằng ==

~~~java
static boolean isAdmin(String role) {
    return role == "ADMIN";
}
~~~

Nếu mục đích là so sánh **nội dung**, dùng `==` là sai vì object equality theo `==` kiểm tra identity tham chiếu. Với literal ở bên trái, một candidate fix có thể là:

~~~java
static boolean isAdmin(String role) {
    return "ADMIN".equals(role);
}
~~~

Cách này còn tránh NPE khi `role` là null.

Nhưng không phải mọi phép `a == b` trên object đều phải chuyển thành `a.equals(b)`:

~~~java
if (left == right) {
    // Có thể đang kiểm tra hai reference có trỏ cùng object không.
}
~~~

Thay thành `left.equals(right)` sẽ đổi semantics và có thể NPE nếu `left == null`. Một fixer cần xác định **rule cụ thể đã nhận diện ý định value equality**, không chỉ thay token `==`.

### Precondition cho fix String equality

Một chiến lược an toàn hơn có thể chỉ đề xuất tự động khi:

- Một toán hạng là string literal hoặc constant đã xác minh.
- Kiểu của toán hạng còn lại là String hoặc tương thích theo rule.
- Checker đã xác định đây là phép so nội dung.
- Fix dùng constant ở bên trái để tránh NPE.
- Không có semantics identity đặc biệt trong contract.

Nếu điều kiện không đủ, chỉ đưa candidate cho review hoặc không sinh fix.

## 9. Ví dụ resource leak: try-with-resources không phải phép thay thế mù

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static int readFirstByte(Path path) throws IOException {
    InputStream input = Files.newInputStream(path);
    return input.read();
}
~~~

Nếu method sở hữu `input`, không đóng resource có thể gây leak. Một bản sửa thường hợp lý:

~~~java
static int readFirstByte(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        return input.read();
    }
}
~~~

Nhưng để tự động chuyển code phức tạp sang try-with-resources, fixer cần kiểm tra:

- Object có thực sự được method này **own** hay được caller truyền vào?
- Resource có được trả về hoặc lưu vào field không?
- Có nhiều đường đóng resource hoặc close ở nơi khác không?
- Có nhiều resource với thứ tự close quan trọng không?
- Có catch/finally đang thực hiện logic khác ngoài close không?
- Java source level có hỗ trợ try-with-resources không?
- Exception khi close được xử lý ra sao?

Try-with-resources có semantics về **suppressed exceptions** khác với một số cách viết `finally` thủ công. Vì thế chuyển đổi có thể thay đổi exception behavior.

**Fix an toàn:** áp dụng tự động cho mẫu cấu trúc đơn giản mà tool chứng minh được ownership và mọi đường thoát. Với control flow phức tạp, chỉ gợi ý chuyển sang try-with-resources và cung cấp vị trí resource.

## 10. Ví dụ bảo mật: phát hiện SQL injection không tự sinh được query an toàn

~~~java
import java.sql.SQLException;
import java.sql.Statement;

static void find(Statement statement, String fromRequest)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + fromRequest + "'";
    statement.executeQuery(sql);
}
~~~

Một taint analyzer có thể xác định `fromRequest` là dữ liệu không tin cậy, theo propagation tới câu SQL và sink `executeQuery`. Finding có thể rất có giá trị vì trace chỉ ra **source, propagation và sink**.

Nhưng một fixer phải hiểu:

- Query có bao nhiêu tham số và thứ tự chúng?
- Biểu thức nối chuỗi có chứa hằng, identifier động hay SQL fragment?
- `fromRequest` là giá trị hay tên cột/bảng?
- Có nhiều overload hoặc wrapper quanh JDBC không?
- Caller có thể chuyển từ `Statement` sang `Connection` không?
- Exception và transaction handling có thay đổi không?

Một bản sửa minh họa khi dữ liệu chỉ là **giá trị tên người dùng**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void find(Connection connection, String fromRequest)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement =
            connection.prepareStatement(sql)) {
        statement.setString(1, fromRequest);
        statement.executeQuery();
    }
}
~~~

Không thể áp dụng máy móc cho mọi dynamic SQL. **Tên bảng/cột không thể được bind như giá trị bằng placeholder thông thường**; cần allowlist và cách dựng identifier được kiểm soát. Nếu query ghép nhiều mảnh SQL, sửa an toàn có thể cần thay đổi API và thiết kế.

### Hành vi của fixer trong rule bảo mật

- Detection có thể báo finding với trace.
- Explanation có thể khuyên parameterized query.
- Fix proposal chỉ tự động nếu cấu trúc query đủ đơn giản, có thể ánh xạ placeholders và tham số.
- Nếu có identifier động hoặc semantics không rõ, không tạo patch tự động.
- Sau sửa phải kiểm tra query behavior, parameter binding và security regression tests.

## 11. Ví dụ generic mismatch: biết có vấn đề nhưng không biết kiểu đúng

~~~java
import java.util.List;

static boolean hasId(List<String> ids, int id) {
    return ids.contains(id);
}
~~~

Một checker có thể nhận ra `List<String>` không tương thích với đối số `Integer` theo ý nghĩa thường gặp của `contains`. Nhưng fix có nhiều hướng:

~~~java
// Có thể đúng nếu ID được lưu dưới dạng chuỗi.
return ids.contains(Integer.toString(id));
~~~

Hoặc thay toàn bộ mô hình dữ liệu:

~~~java
List<Integer> ids;
~~~

Hoặc sửa caller để truyền mã đã chuẩn hóa. Không có bằng chứng nào trong một finding đơn lẻ đủ quyết định hướng nào là đúng.

Một fixer chỉ có thể tự động chuyển `int` sang `String` nếu **contract đã xác định** rằng danh sách chứa ID dạng chuỗi và conversion chuẩn hóa là đúng. Nếu không, rule nên báo mismatch nhưng **không tạo autofix**.

## 12. Fix là một phép biến đổi semantics, không chỉ là sửa văn bản

Một patch cần được đánh giá theo hành vi chương trình:

- Giá trị trả về có đổi không?
- Exception nào có thể được ném trước/sau?
- Thứ tự đánh giá biểu thức có đổi không?
- Side effects có chạy thêm/bớt không?
- Thread visibility hoặc synchronization có đổi không?
- Resource ownership/lifetime có đổi không?
- Security boundary có được giữ không?
- Public API, binary compatibility và serialization có đổi không?
- Logging, metrics và transaction behavior có đổi không?

Ví dụ thay:

~~~java
return value != null && value.length() > 0;
~~~

thành:

~~~java
return value != null;
~~~

có thể làm code ngắn hơn, nhưng hai biểu thức **không tương đương** nếu `value` có thể là chuỗi rỗng.

### Compile thành công chưa chứng minh fix đúng

Compiler chỉ chứng minh code đáp ứng các ràng buộc biên dịch. Một patch có thể compile nhưng:

- Trả kết quả khác.
- Bỏ mất một exception.
- Chỉ đóng resource trên đường bình thường.
- Dùng sai thứ tự tham số SQL.
- Làm authorization check không còn chạy.
- Đổi identity comparison thành value comparison.
- Tạo dead code hoặc làm test mất khả năng kiểm tra bug.

Vì thế **validation phải mạnh hơn parse/compile** khi semantics quan trọng.

## 13. Thiết kế rule và fixer như hai thành phần độc lập

Một thiết kế dễ kiểm thử:

~~~text
Rule:
    analyze(program, context)
        -> zero or more Diagnostic

FixProvider:
    propose(diagnostic, currentProgram, context)
        -> zero or more FixCandidate

FixCandidate:
    edits
    preconditions
    applicability
    rationale
    expectedBehavior
    validationRequirements
~~~

Không nên buộc mỗi rule phải có một fixer. Quan hệ có thể là:

- Một rule có **không có fix**.
- Một rule có một fix duy nhất cho trường hợp rõ.
- Một rule có nhiều fix candidates cho các ý định khác nhau.
- Một fixer có thể dùng chung cho nhiều rule nếu semantics tương đương.
- Một finding có thể cần **sửa ở caller hoặc API owner**, không phải tại location được báo.

### Ví dụ pseudocode

~~~text
diagnostics = detector.run(compilationUnit)

for each diagnostic in diagnostics:
    candidates = fixProvider.propose(diagnostic)

    if candidates is empty:
        showExplanation(diagnostic)
        continue

    for each candidate in candidates:
        if candidate.preconditions hold:
            showPreview(candidate)
        else:
            markNotApplicable(candidate)
~~~

Đây là pseudocode mô tả kiến trúc, không phải API cụ thể của Error Prone, SpotBugs hay IDE.

### Metadata nên có cho fix candidate

| Trường | Mục đích |
| --- | --- |
| `fixId` | Định danh chiến lược sửa |
| `applicability` | Automatic, conditional hoặc manual |
| `edits` | Những vùng source sẽ thay đổi |
| `preconditions` | Điều kiện để edit có nghĩa |
| `rationale` | Vì sao cách sửa phù hợp |
| `behaviorNotes` | Semantics có thể thay đổi |
| `validation` | Compile/test/static checks cần chạy |
| `confidence` | Mức tin cậy của repair, tách khỏi detection |
| `toolVersion` | Theo dõi thay đổi hành vi fixer |

Không phải định dạng report chung nào cũng có trường fix; một nền tảng có thể lưu metadata này riêng.

## 14. Preconditions: điều kiện để không sửa nhầm

Precondition là những giả định phải đúng **tại thời điểm áp dụng patch**.

Ví dụ fixer thay `==` bằng `equals` có thể yêu cầu:

- AST node hiện tại vẫn là phép so sánh đã chẩn đoán.
- Hai operands vẫn có kiểu tương thích.
- Một operand là constant non-null.
- Rule đã xác định ý định value equality.
- File không thay đổi từ lúc tạo candidate.
- Không có edit khác đã thay thế cùng expression.

Ví dụ fixer cho resource leak có thể yêu cầu:

- Biến resource được khởi tạo trong vùng được bao.
- Method sở hữu resource.
- Không escape reference ra ngoài.
- Không có close thứ hai hoặc lifecycle đặc biệt.
- Không có finally logic cần giữ lại.
- Language level hỗ trợ cấu trúc đề xuất.

### Patch trên source đã cũ phải bị từ chối

Giả sử IDE tạo candidate lúc `String role == "ADMIN"` ở dòng 20. Người dùng chỉnh file trước khi bấm Apply. Nếu fixer dùng offset cũ mà không xác nhận AST/version, nó có thể thay nhầm đoạn code.

Một ứng dụng patch an toàn nên kiểm tra:

1. File identity và version/hash.
2. Range hoặc AST node vẫn khớp.
3. Preconditions vẫn đúng.
4. Edits không xung đột.
5. Nếu không đúng, yêu cầu tạo candidate mới.

**Không cố “đoán lại vị trí” và áp patch cũ lên source đã thay đổi.**

## 15. Tạo patch bằng AST tốt hơn thay chuỗi khi rule ngữ nghĩa

Một sửa đổi văn bản đơn giản:

~~~text
replace "==" with ".equals(...)"
~~~

có thể sai vì không biết:

- `==` đang so primitive hay reference.
- Operand nào nullable.
- Có phải String hay kiểu khác.
- Precedence của expression.
- Comment/formatting/import.
- Code nằm trong lambda, annotation hoặc expression lồng nhau.

Một fixer dùng **AST và symbol resolution** có thể xác định node cụ thể và tạo edit có cấu trúc. Với những refactoring lớn, có thể dùng rewrite engine để xử lý import, type references và formatting.

Tuy nhiên, AST edit **không tự bảo đảm semantics đúng**. Nó chỉ giúp chọn vị trí và dựng cấu trúc source đáng tin hơn so với tìm-thay văn bản.

### Ví dụ sửa String equality

Nếu fixer biết literal ở bên trái và checker xác định value equality, nó có thể thay node:

~~~java
role == "ADMIN"
~~~

bằng:

~~~java
"ADMIN".equals(role)
~~~

Đó là một transformation cụ thể với precondition rõ. Không nên tổng quát hóa thành thay mọi `a == b` bằng `a.equals(b)`.

## 16. Overlapping edits và nhiều findings cùng một vùng code

Một method có thể có nhiều findings:

~~~java
static int size(String value) {
    if (value == null) {
        return value.length();
    }
    return value.length();
}
~~~

Một rule có thể báo dereference trong nhánh `value == null`; một rule khác có thể báo nhánh không thể đạt hoặc điều kiện mâu thuẫn. Hai fixes có thể cùng sửa vùng `if`.

Nếu áp dụng độc lập, patch thứ hai có thể:

- Không còn đúng precondition.
- Ghi đè patch đầu.
- Tạo code không compile.
- Làm finding đầu biến mất nhưng finding khác vẫn còn.
- Thay đổi semantics mà candidate ban đầu không tính đến.

### Chiến lược quản lý

- Phân loại edits theo file/range/AST node.
- Phát hiện overlap trước khi apply.
- Có thứ tự ưu tiên hoặc yêu cầu người dùng chọn.
- Tái phân tích sau mỗi batch sửa có ảnh hưởng.
- Không áp nhiều patch được sinh trên cùng một snapshot nếu chúng xung đột.
- Giữ nguyên raw findings để đánh giá những finding nào đã được giải quyết bởi một patch chung.

Một patch có thể giải quyết nhiều findings, ví dụ một guard chung bảo vệ hai dereferences. Khi đó hệ thống nên ghi **một patch liên quan nhiều diagnostics**, thay vì nhân bản cùng edit hai lần.

## 17. Phân biệt quick fix, refactoring và automated repair

| Hình thức | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Quick fix** | Thay đổi cục bộ gắn với finding | Thêm `throw` vào exception statement |
| **Refactoring** | Thay cấu trúc nhưng giữ hành vi dự định | Extract method, đổi API và cập nhật call sites |
| **Recipe/rewrite** | Biến đổi theo quy tắc trên nhiều source files | Thay API cũ bằng API mới |
| **Automated program repair** | Tạo và đánh giá nhiều patch candidates | Thử guard, null handling hoặc expression alternatives dựa trên tests |

Một quick fix có thể dễ kiểm chứng nhưng phạm vi hẹp. Refactoring cần phân tích callers và binary compatibility. Automated repair có thể tạo nhiều candidate, nhưng **test pass không chứng minh tuyệt đối candidate đúng** vì test suite có thể thiếu assertion hoặc không bao phủ behavior.

Công cụ như Error Prone có thể phát diagnostics và một số checkers hỗ trợ suggested fixes; các IDE cung cấp code actions; những rewrite frameworks có thể áp dụng recipes trên nhiều file. **Không phải mọi checker hay mọi finding đều có autofix**, và khả năng cụ thể tùy tool/version.

## 18. Kiểm thử detection: rule có báo đúng không?

Một rule cần ít nhất hai nhóm fixture:

- **Positive cases:** code phải tạo finding.
- **Negative cases:** code không nên tạo finding.

Ví dụ cho rule về String equality:

**Positive:**

~~~java
final class PositiveStringEquality {
    boolean check(String role) {
        return role == "ADMIN";
    }
}
~~~

**Negative — identity có chủ đích:**

~~~java
final class NegativeIdentityComparison {
    boolean same(Object left, Object right) {
        return left == right;
    }
}
~~~

Nếu checker chỉ nhằm bắt String content equality, không nên báo trường hợp `Object` identity này.

### Kiểm tra diagnostic

Test detection cần xác minh:

- Rule ID.
- Vị trí primary location.
- Message hoặc thuộc tính ổn định của message.
- Severity nếu là một phần contract.
- Diagnostic count khi có nhiều node.
- Những ngữ cảnh không nên báo.
- Version Java và kiểu biểu thức liên quan.

Không nên chỉ assert “có một warning nào đó”. Một compiler error khác có thể khiến test thất bại và tạo kết quả giả rằng rule đã phát hiện đúng.

## 19. Kiểm thử fixer: output sau sửa phải đúng kỳ vọng

Detection test không đủ để kiểm thử autofix. Cần test riêng:

~~~text
Input fixture:
    code có finding

Expected diagnostic:
    rule id + vị trí

Expected fix:
    source sau khi áp dụng candidate

Assertions:
    patch áp dụng được
    output đúng nội dung
    không sửa vùng ngoài dự kiến
    output parse/compile
    rule không còn báo finding đã sửa
~~~

Ví dụ test minh họa:

~~~java
// Input
static boolean isAdmin(String role) {
    return role == "ADMIN";
}

// Expected output
static boolean isAdmin(String role) {
    return "ADMIN".equals(role);
}
~~~

Đây là fixture giảng dạy. Một test thực tế còn cần khai báo dependency/test harness và cấu hình đúng rule/fixer.

### Test khi không có fix

Một trường hợp quan trọng là **finding phải được báo nhưng không nên có autofix**.

Ví dụ:

~~~java
static int length(String value) {
    return value.length();
}
~~~

Nếu value có thể null nhưng contract không nói nên reject hay dùng default, fixer không nên tự chọn. Test nên khẳng định:

- Diagnostic xuất hiện.
- Không có automatic fix.
- Explanation nêu rõ cần chọn null-handling policy.

Test âm tính cho fixer giúp tránh một lỗi thiết kế: **có fix chỉ vì tool có thể tạo ra một edit**, chứ không phải vì edit đó an toàn.

## 20. Bộ kiểm thử ba lớp cho một rule

| Lớp | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Detector tests** | Tìm đúng pattern và tránh false positives | String equality vs identity comparison |
| **Fixer tests** | Patch chính xác và chỉ áp dụng khi đủ điều kiện | Literal-left String comparison được chuyển sang `equals` |
| **Behavior tests** | Xác minh hành vi sau sửa | `null` input, equality case, exception contract |

Có thể thêm **integration tests** để kiểm tra plugin hoạt động trong javac/Gradle/Maven, và **regression tests** cho những bug từng khiến fixer tạo patch sai.

Không nên gộp tất cả vào một test lớn khó chẩn đoán. Khi test thất bại, cần biết lỗi ở **matcher, precondition, edit generation, build integration hay behavior**.

## 21. Kiểm thử các trường hợp biên của fixer

Một fixer đáng tin phải được thử với:

- Generic type, wildcard và raw type.
- Null operands.
- Overload và static import.
- Lambda, method reference và nested expression.
- Comment nằm giữa expression.
- Multi-line formatting.
- Unicode identifiers và line endings.
- Source level/JDK khác nhau.
- Code đã được formatter thay đổi.
- Method nằm trong generated source.
- Nhiều findings trên cùng một node.
- File đã thay đổi sau lúc tạo code action.
- Import trùng hoặc tên class bị shadow.
- Checked exception và exception propagation.
- Các API có side effects hoặc identity semantics.

Không phải mọi fixer cần hỗ trợ mọi trường hợp. Nhưng **unsupported case phải bị từ chối hoặc chuyển thành manual suggestion**, không được áp một patch có thể sai.

## 22. Tính idempotent và không sửa ngoài phạm vi

Một fix thường nên có tính **idempotent**:

~~~text
applyFix(applyFix(source)) == applyFix(source)
~~~

Nghĩa là chạy fixer lần hai không tiếp tục thay đổi code đã được sửa. Đây là thuộc tính hữu ích cho pipeline tự động.

Cũng cần kiểm tra:

- **Minimality:** chỉ sửa vùng cần thiết.
- **Stability:** formatting/imports không dao động mỗi lần chạy.
- **No unrelated edits:** không reformat cả file khi chỉ sửa một expression, trừ khi tool có policy rõ.
- **No regression:** không tạo finding mới cùng hoặc khác rule.
- **Determinism:** cùng input và version tạo cùng candidate, nếu tool cam kết điều đó.

Một formatter có thể thay toàn bộ file vì quy tắc style. Điều đó không nhất thiết sai, nhưng cần tách **formatting change** khỏi **semantic fix** để reviewer hiểu diff.

## 23. Validation sau sửa: từ parse tới behavior

Một candidate patch có thể đi qua các tầng validation:

1. **Patch validity:** edit range và preconditions còn đúng.
2. **Syntax/parse:** Java source hợp lệ.
3. **Compile/type checking:** javac chấp nhận và symbols resolve.
4. **Rule re-run:** finding mục tiêu biến mất vì nguyên nhân đã sửa.
5. **Regression tests:** behavior quan trọng được giữ.
6. **Focused tests:** nhánh gây lỗi trước đó không còn tái hiện.
7. **Broader test suite:** không phát sinh hồi quy.
8. **Additional static/security analysis:** không tạo finding mới.
9. **Review:** người có trách nhiệm chấp thuận semantics và phạm vi.

Không phải patch nhỏ nào cũng cần chạy toàn bộ hệ thống test trong IDE trước khi preview. Nhưng patch được CI hoặc automated repair tự áp dụng cần policy validation tương xứng với **mức rủi ro và phạm vi thay đổi**.

### Finding biến mất chưa đủ chứng minh fix đúng

Một fixer có thể thêm:

~~~java
@SuppressWarnings("SomeRule")
~~~

làm diagnostic biến mất nhưng lỗi runtime vẫn còn. Đây là **ẩn finding**, không phải repair.

Validation nên kiểm tra **code behavior và trace**, không chỉ số warning giảm. Nếu một finding biến mất vì file bị exclude hoặc rule bị tắt, đó cũng không phải bằng chứng fix thành công.

## 24. Kiểm tra behavior bằng test phù hợp

Với ví dụ null dereference, test cần làm rõ policy.

Nếu contract là **reject null**:

~~~java
@Test
void rejectsMissingUser() {
    assertThrows(IllegalArgumentException.class,
        () -> service.userNameLength(null));
}
~~~

Nếu contract là **trả kết quả vắng mặt**, test cần xác nhận Optional empty thay vì exception.

Với SQL injection, test bảo mật nên xác minh:

- Giá trị người dùng được bind như data.
- Dấu nháy hoặc ký tự đặc biệt không thay đổi cấu trúc query.
- Dynamic identifiers (nếu có) được allowlist.
- Transaction và authorization behavior vẫn được giữ.

Với resource management, test có thể dùng một resource giả để xác nhận `close()` được gọi khi:
- Đường bình thường.
- Return sớm.
- Exception từ thao tác đọc.
- Exception từ xử lý bên trong.

Test cần phản ánh contract của API và không chỉ xác nhận code compile.

## 25. Suggested fixes trong Error Prone và các công cụ Java

Một số hệ sinh thái có khả năng phát **suggested fix** gắn với diagnostic:

- **Error Prone:** một checker có thể cung cấp đề xuất thay đổi source qua cơ chế fix của checker. Không phải mọi checker đều có fix, và suggested fix cần được xem xét theo semantics.
- **IDE inspections:** có thể cung cấp quick fix dựa trên AST/type model của IDE; có thể có nhiều lựa chọn.
- **PMD và các linter/source analyzers:** khả năng quick fix phụ thuộc rule, plugin và phiên bản.
- **SpotBugs:** thường tập trung phân tích bytecode; việc sửa source có thể cần ánh xạ từ class/method về source và thường không có một fix chung cho mọi detector.
- **Rewrite frameworks:** có thể chạy recipes để biến đổi source theo quy tắc, kể cả nhiều file; recipe không tự chứng minh mọi thay đổi đúng với yêu cầu nghiệp vụ.

Đây là mô tả định hướng. Cần kiểm tra **tài liệu và phiên bản cụ thể** trước khi kỳ vọng một rule có autofix hoặc một plugin có thể apply patch trong build.

### Detection tool và rewrite engine có thể tách rời

Một SAST tool có thể phát trace SQL injection; một rewrite recipe riêng có thể chuyển một số mẫu JDBC sang parameterized query. Sự kết hợp chỉ an toàn khi recipe có **preconditions** và test tương ứng. Không nên mặc định tool tìm thấy finding là rewrite engine có thể sửa đúng mọi trường hợp.

## 26. Phân loại repair strategy theo rủi ro

| Loại fix | Điều kiện | Cách vận hành gợi ý |
| --- | --- | --- |
| **Mechanical / syntax-level** | Chuyển đổi ngữ nghĩa rõ và cục bộ | Có thể cung cấp quick fix sau test kỹ |
| **Contract-preserving** | Giữ API/hành vi theo contract đã biết | Preview và compile/test |
| **Policy-dependent** | Cần chọn reject/default/skip/propagate | Đề xuất nhiều lựa chọn, không tự apply |
| **Cross-file/API change** | Sửa caller, interface hoặc schema | Refactoring có review |
| **Security-sensitive** | Query, authorization, cryptography, trust boundary | Yêu cầu validation và review chặt |
| **Architecture-level** | Thay đổi ownership, concurrency hoặc transaction | Hướng dẫn thủ công/plan, không quick fix đơn giản |

Không nên đánh giá một fix là an toàn chỉ vì số dòng thay đổi ít. Một dòng đổi `==` thành `equals` có thể làm thay semantics identity. Ngược lại, một refactoring nhiều file có thể là cách sửa đúng nếu giữ contract và được test.

## 27. Fix nhiều lựa chọn: cho người phát triển biết trade-off

Khi không có một repair duy nhất, UI có thể hiển thị các phương án:

~~~text
Finding: value may be null at value.length()

Option A: Reject null
  - Thêm guard và ném exception
  - Giữ fail-fast behavior, nhưng xác định exception contract

Option B: Provide default
  - Dùng default value
  - Thay đổi behavior cho input null

Option C: Propagate absence
  - Trả Optional hoặc kiểu biểu diễn missing
  - Có thể yêu cầu sửa callers/API

Option D: Fix upstream contract
  - Bảo đảm producer không trả null
  - Sửa tại nguồn nếu contract yêu cầu non-null
~~~

Các phương án không tương đương. Hệ thống nên nêu **hệ quả và phạm vi** thay vì chỉ đặt tên “Fix safely”.

Nếu một option được chọn, cần cập nhật preconditions và validation cho đúng semantics của nó. Một candidate bị từ chối không nên tự động được áp lại ở lần sau mà không có quyết định mới.

## 28. Conflict giữa fix và code đang thay đổi

Một tình huống thường gặp trong IDE:

1. Analyzer tạo finding trên snapshot S.
2. Fix provider tạo edit tại range R.
3. Người phát triển sửa file, tạo snapshot S2.
4. Người dùng bấm Apply candidate cũ.

Nếu tool không kiểm tra, range R có thể không còn trỏ tới biểu thức ban đầu.

Một fix engine an toàn nên:

- Gắn candidate với document version hoặc content hash.
- Re-resolve AST node khi áp dụng.
- Kiểm tra preconditions lần cuối.
- Từ chối patch nếu target đã biến mất hoặc đổi nghĩa.
- Tạo lại diagnostic/fix candidate trên snapshot mới.

Với CI, source thường cố định trong workspace build; nhưng automated repair tool vẫn cần bảo đảm patch áp lên đúng revision và không bị job khác ghi đè.

## 29. Tương tác giữa nhiều fixes

Hai fixes có thể độc lập hoặc phụ thuộc:

- Hai file khác nhau, không có dependency.
- Hai edits trong một file nhưng ranges không overlap.
- Hai fixes cùng sửa một expression.
- Fix A thay API, khiến precondition của Fix B không còn.
- Fix A thay import, Fix B dựa trên import cũ.
- Một patch lớn giải quyết nhiều diagnostics.

Một batch repair cần lập **edit set**, phát hiện overlap và xác định thứ tự. Sau khi apply một nhóm thay đổi, nên phân tích lại để xác nhận findings còn lại.

Không nên chạy hàng loạt patch được sinh từ **một snapshot cũ** nếu patches có khả năng chồng lấn. Tạo candidate mới sau mỗi batch hoặc dùng cơ chế merge edit có kiểm soát.

## 30. Thiết kế API cho custom rule có repair

Một rule framework có thể tách detector và fixer:

~~~java
interface Detector<C> {
    java.util.List<Diagnostic> analyze(C context);
}

interface FixProvider<C> {
    java.util.List<FixCandidate> propose(
        Diagnostic diagnostic, C context);
}
~~~

Mô hình dữ liệu giả lập:

~~~java
record FixCandidate(
    String id,
    String description,
    String applicability,
    java.util.List<TextEdit> edits,
    java.util.List<String> preconditions,
    java.util.List<String> validationSteps
) {}

record TextEdit(
    String file,
    int startOffset,
    int endOffset,
    String replacement
) {}
~~~

Đây là **API minh họa**, không phải interface có sẵn trong Error Prone hay JDK. Một implementation thực tế thường dùng AST nodes, source positions và compiler context thay vì chỉ offset thô.

### Trách nhiệm của detector

- Phát hiện đúng rule condition.
- Cung cấp primary location và evidence.
- Không tạo diagnostic ngoài scope.
- Có test positive/negative.
- Không phụ thuộc fixer để xác định finding.

### Trách nhiệm của fixer

- Chỉ đề xuất khi có đủ thông tin.
- Khai báo preconditions.
- Sinh edit nhỏ nhất có thể.
- Tránh thay semantics ngoài mục tiêu.
- Có expected-output tests.
- Từ chối những trường hợp mơ hồ.

Một detector tốt vẫn hữu ích ngay cả khi **không có fixer**.

## 31. Đo chất lượng của fixer riêng với detector

Một dashboard rule có thể đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Detection precision/recall trên fixture | Rule phát hiện đúng đến đâu |
| Fix availability | Tỷ lệ findings có candidate fix |
| Applicability rate | Tỷ lệ candidate thỏa preconditions |
| Apply success rate | Tỷ lệ patch áp dụng được |
| Compile success | Tỷ lệ code sau fix biên dịch |
| Test pass rate | Tỷ lệ patch qua test tương ứng |
| Acceptance rate | Tỷ lệ developer chấp nhận candidate |
| Regression rate | Tỷ lệ fix tạo lỗi mới |
| Manual override/revert | Tỷ lệ patch bị sửa lại hoặc hoàn tác |

Không nên tối ưu đơn giản theo **tỷ lệ autofix cao nhất**. Một rule bảo mật phức tạp có thể đúng khi chỉ đưa ra hướng dẫn, trong khi cố tạo patch tự động sẽ gây thay đổi semantics nguy hiểm.

Các metric cần ghi rõ mẫu số. Ví dụ, `fix availability` nên tính trên **những findings mà rule có thể sửa theo thiết kế**, không phải toàn bộ findings từ mọi rule.

## 32. Workflow phù hợp cho IDE, build và CI

### Trong IDE

- Hiển thị diagnostic và evidence.
- Phân biệt quick fix với refactoring.
- Nêu rõ candidate có tự động áp dụng được hay cần lựa chọn.
- Preview diff trước khi apply.
- Từ chối candidate cũ khi file đã đổi.
- Cho phép hoàn tác.

### Trong build

- Chạy detector như một phần của compile hoặc analysis task.
- Có thể chạy fixer ở chế độ **dry-run/check** để báo có patch đề xuất.
- Không âm thầm sửa hàng loạt source trong build thông thường nếu policy chưa quy định.
- Giữ output diagnostics và patch candidates tách biệt.
- Xác minh code sau sửa bằng compile và tests.

### Trong CI

- Có thể tạo artifact chứa patch đề xuất hoặc annotation hướng dẫn.
- Không tự commit/push patch nếu workflow chưa được phê duyệt.
- Đặt quality gate dựa trên finding/risk, không dựa vào việc có autofix.
- Nếu cho phép bot tạo patch, phải kiểm tra đúng revision, chạy validation và yêu cầu review phù hợp.
- Lưu trace gốc, patch và kết quả validation để kiểm toán.

Một finding có thể làm CI fail dù không có autofix. Ngược lại, một code style finding có autofix không nhất thiết phải làm CI fail.

## 33. Checklist trước khi bật auto-apply

~~~text
Detection:
  [ ] Rule ID và evidence rõ
  [ ] Positive/negative fixtures đã chạy
  [ ] False-positive cases được kiểm tra

Repair:
  [ ] Semantics mong muốn đã được xác định
  [ ] Preconditions cụ thể và có thể kiểm tra
  [ ] Patch chỉ sửa vùng cần thiết
  [ ] Không có overlapping edits chưa xử lý
  [ ] Không apply lên source snapshot đã cũ

Validation:
  [ ] Parse/compile thành công
  [ ] Finding mục tiêu biến mất do code đã sửa
  [ ] Không chỉ suppress/exclude rule
  [ ] Tests phù hợp đã chạy
  [ ] Static/security analysis không tạo regression

Workflow:
  [ ] Preview hoặc diff có thể xem
  [ ] Có undo/revert
  [ ] Có policy review và owner
  [ ] Có log tool/version/patch/result
~~~

Không phải mọi quick fix trong IDE cần qua toàn bộ checklist auto-apply của CI. Checklist này dành cho quyết định **cho phép hệ thống tự thay đổi source mà không có người viết patch từng dòng**.

## 34. Những ngộ nhận thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Analyzer tìm ra bug thì phải biết sửa.” | Detection có thể thiếu thông tin về ý định và contract. |
| “Không có autofix nghĩa rule yếu.” | Rule có thể phát hiện tốt nhưng repair không an toàn. |
| “Quick fix là luôn an toàn.” | Quick fix vẫn có thể đổi semantics hoặc cần preconditions. |
| “Compile thành công chứng minh patch đúng.” | Compile chỉ xác minh syntax/type và một số ràng buộc build. |
| “Warning biến mất sau fix là đủ.” | Có thể do suppression, rule OFF hoặc scope bị loại. |
| “Mọi null dereference đều nên thêm Objects.requireNonNull.” | Có thể cần default, Optional, reject hoặc sửa producer. |
| “Mọi == trên String đều có thể thay bằng a.equals(b).” | Có thể identity là chủ đích và `a` có thể null. |
| “Mọi resource leak đều chuyển được sang try-with-resources tự động.” | Ownership, control flow và exception semantics cần rõ. |
| “Mọi SQL injection đều sửa được bằng thay Statement thành PreparedStatement.” | Dynamic identifiers và query construction có thể cần thiết kế lại. |
| “Một patch ngắn thì rủi ro thấp.” | Một token có thể thay đổi identity, authorization hoặc exception behavior. |
| “Có thể áp nhiều fixes cùng lúc từ một snapshot.” | Edits có thể overlap hoặc làm preconditions của nhau mất hiệu lực. |
| “Test pass là chứng minh tuyệt đối.” | Test suite có thể thiếu coverage hoặc assertion. |
| “Fixer nên luôn trả về ít nhất một lựa chọn.” | Không fix khi mơ hồ là hành vi đúng. |
| “Tắt rule là một dạng fix.” | Đó là thay đổi detection/reporting, không sửa code gây lỗi. |
| “Một rule phải chứa cả detector và fixer.” | Tách thành phần giúp test và tái sử dụng tốt hơn. |

## 35. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Detection có autofix không?

Một analyzer báo `value.length()` có thể dereference null. Nó không biết API nên reject hay trả kết quả mặc định.

**Hỏi:** Có nên tự động thêm `return 0`?

**Đáp án:** Không. Đây là lựa chọn semantics. Rule nên cung cấp trace và vị trí, còn fix cần contract/policy rõ.

### Bài 2. Exception bị quên throw

~~~java
if (!valid) {
    new IllegalArgumentException("invalid");
}
~~~

**Hỏi:** Vì sao có thể có autofix tương đối an toàn?

**Đáp án:** Nếu AST xác nhận đây là expression tạo exception bị bỏ trong guard clause, patch `throw new ...` có thể phù hợp ý định. Vẫn cần test và preconditions.

### Bài 3. String equality

~~~java
return role == "ADMIN";
~~~

**Hỏi:** Tại sao `"ADMIN".equals(role)` thường là candidate tốt hơn `role.equals("ADMIN")`?

**Đáp án:** Constant không null ở receiver nên tránh NPE khi role null. Tuy nhiên chỉ áp khi rule xác định ý định là so sánh nội dung.

### Bài 4. Identity comparison

~~~java
return left == right;
~~~

**Hỏi:** Có thể thay tự động bằng `left.equals(right)` không?

**Đáp án:** Không. Đây có thể là identity check và `left` có thể null. Chỉ sửa khi có bằng chứng code cần value equality.

### Bài 5. Resource ownership

Một method nhận `InputStream` từ caller và không đóng nó.

**Hỏi:** Có nên tự động bọc stream bằng try-with-resources?

**Đáp án:** Không nếu method không sở hữu resource. Đóng stream có thể phá contract của caller. Cần xác định ownership trước.

### Bài 6. SQL injection

Một query có parameter value và table name được chọn từ request.

**Hỏi:** Chỉ chuyển mọi chuỗi nối thành dấu `?` là đủ?

**Đáp án:** Không. Value có thể bind, nhưng table/column identifiers không được bind như parameter value thông thường. Cần allowlist và thiết kế identifier an toàn.

### Bài 7. Collection generic mismatch

`List<String>.contains(id)` nhận `Integer`.

**Hỏi:** Fix có phải luôn gọi `String.valueOf(id)`?

**Đáp án:** Không. Có thể collection type mới là sai; phải xem domain model và contract.

### Bài 8. Finding và severity

Một finding có severity HIGH nhưng không có fix candidate.

**Hỏi:** Có nên hạ severity?

**Đáp án:** Không chỉ vì thiếu fixer. Severity nói về hậu quả; fix availability nói về khả năng tự động sửa.

### Bài 9. Fix confidence

Detector chắc chắn `value` có thể null, nhưng API contract không rõ.

**Đáp án:** Detection confidence có thể cao; fix confidence thấp. Nên đưa lựa chọn hoặc hướng dẫn, không auto-apply.

### Bài 10. Patch trên file đã thay đổi

IDE tạo fix, sau đó người dùng chỉnh expression trước khi apply.

**Đáp án:** Kiểm tra document version/hash, AST target và preconditions. Nếu không còn khớp, từ chối candidate cũ và tạo lại.

### Bài 11. Overlapping edits

Hai fixes cùng sửa một expression.

**Đáp án:** Phát hiện overlap, không áp cả hai từ snapshot cũ. Cần chọn thứ tự, hợp nhất có kiểm soát hoặc yêu cầu review.

### Bài 12. Compile pass

Patch thay `return value.length()` bằng `return 0`; compile và tests hiện có đều pass.

**Hỏi:** Đã chứng minh patch đúng chưa?

**Đáp án:** Chưa. Test có thể không bao phủ input null và contract có thể không cho phép 0. Cần kiểm tra semantics và bổ sung tests.

### Bài 13. Finding biến mất do suppression

Sau khi thêm `@SuppressWarnings`, diagnostic không còn.

**Đáp án:** Đây là suppression, không phải repair. Cần xác minh code behavior vẫn an toàn.

### Bài 14. Test fixer

Một rule có positive detector test nhưng không có expected-output test.

**Hỏi:** Có đủ kiểm chứng autofix không?

**Đáp án:** Không. Cần test patch được tạo, output đúng, preconditions và validation sau sửa.

### Bài 15. Idempotence

Chạy formatter/fixer hai lần liên tiếp làm code thay đổi khác nhau mỗi lần.

**Đáp án:** Có thể fixer không ổn định hoặc formatting không idempotent. Cần điều tra và đảm bảo lần hai không tạo thêm thay đổi ngoài ý muốn.

### Bài 16. Auto-fix nhiều file

Một recipe đổi API ở interface nhưng không cập nhật mọi callers.

**Đáp án:** Đây là refactoring cross-file chưa hoàn chỉnh. Cần xác định toàn bộ call sites, compile toàn module và kiểm tra binary/source compatibility.

### Bài 17. Tỷ lệ auto-fix

Một nhóm tăng tỷ lệ findings có autofix bằng cách tạo patch `return null` cho mọi nullable warning.

**Đáp án:** Metric có thể tăng nhưng chất lượng giảm vì semantics không đồng nhất. Đo acceptance, test success và regression; không tối ưu số lượng fix bằng mọi giá.

### Bài 18. Không có fix là hợp lý

Rule phát hiện một SQL query động có table name từ input nhưng không có đủ schema để sinh allowlist.

**Đáp án:** Nên giữ finding, chỉ ra source/sink và hướng dẫn thiết kế allowlist. Không tạo autofix đoán identifier.

### Bài 19. Fix giải quyết nhiều findings

Một guard mới bảo vệ hai dereferences trong cùng method.

**Đáp án:** Một patch có thể liên kết với nhiều diagnostics. Giữ quan hệ patch-to-findings và phân tích lại sau khi apply.

### Bài 20. Tool-specific support

Một checker Error Prone có suggested fix, checker khác chỉ báo diagnostic.

**Đáp án:** Bình thường. Fix support là năng lực theo từng checker/tool/version, không phải thuộc tính mặc định của toàn bộ analyzer.

## 36. Quy trình nhớ nhanh

~~~text
1. Xác minh diagnostic và evidence của rule.
2. Xác định semantics/contract mong muốn.
3. Phân biệt detection confidence và fix confidence.
4. Chọn mức hỗ trợ: no fix, guidance, candidate, quick fix, auto-apply.
5. Viết preconditions cho candidate.
6. Tạo edit bằng AST/source mapping phù hợp.
7. Kiểm tra stale source và overlapping edits.
8. Preview patch và nêu behavior changes.
9. Parse/compile, rerun rule, chạy tests và security checks.
10. Xác nhận finding biến mất do code sửa, không phải suppression/filter.
11. Ghi version, patch, validation và quyết định acceptance.
12. Bổ sung positive/negative/fix/regression fixtures.
~~~

## 37. Ghi nhớ

**Phát hiện lỗi và tự động sinh bản sửa là hai năng lực khác nhau.** Một analyzer có thể nhận diện chính xác null dereference, SQL injection, resource leak hoặc misuse API mà vẫn không đủ thông tin để chọn một thay đổi đúng với ý định của chương trình. Bản sửa phải xét contract, ownership, exception behavior, data semantics, API compatibility và các tác động ngoài vị trí cảnh báo.

Một rule được thiết kế tốt cần tách **detector** khỏi **fix provider**, cung cấp evidence rõ ràng, chỉ đề xuất patch khi preconditions được đáp ứng và kiểm thử riêng cả finding lẫn output sau sửa. Compile thành công hoặc warning biến mất chưa đủ chứng minh repair đúng; cần kiểm tra behavior, tests, phân tích lại và xác nhận không chỉ che finding.

Khi đọc một cảnh báo trong IDE, build hoặc CI, hãy hỏi hai câu riêng: **“Rule có đủ bằng chứng để nói đây là vấn đề không?”** và **“Có đủ thông tin để tự động thay đổi code mà vẫn giữ đúng semantics không?”**. Trả lời thận trọng hai câu này giúp xây công cụ Java hữu ích, giảm thao tác thủ công ở những trường hợp rõ ràng và tránh để một autofix thiếu căn cứ tạo ra lỗi mới.
