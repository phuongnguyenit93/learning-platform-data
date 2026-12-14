# Tạo mẫu dương tính, âm tính và trường hợp biên

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, người học tìm hiểu phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển (CFG), luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi và nguy cơ bảo mật. Khi đưa công cụ vào IDE, build và CI, một quy tắc chỉ hữu ích nếu ta **kiểm thử được nó phát cảnh báo khi cần và im lặng khi chương trình thực sự không vi phạm**.

Bài thuộc chương **Thiết kế và kiểm thử luật**, với đề mục **“Tạo mẫu dương tính, âm tính và trường hợp biên”**. Ta sẽ học cách thiết kế các *test fixtures* Java nhỏ, kiểm chứng được, có **kết quả kỳ vọng rõ ràng**; cách kiểm tra đường dữ liệu, điều kiện rẽ nhánh, lời gọi liên phương thức và thư viện; cùng phương pháp đọc sai khác giữa kết quả thật và *test oracle*.

Một rule tĩnh có thể đúng trên ví dụ đơn giản nhưng sai khi có một guard, một phép gán đè, một overload, một đường ngoại lệ hoặc một API bên ngoài. Vì vậy, mục tiêu kiểm thử không phải thu thật nhiều đoạn mã, mà là xây **bộ mẫu phân biệt các tình huống dễ gây true positive, false positive và false negative**, với mức độ bao phủ có chủ đích.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mẫu dương tính** (*positive fixture*), **mẫu âm tính** (*negative fixture*) và **mẫu biên** (*boundary fixture*) với kết quả TP, FP, FN, TN.
2. Định nghĩa *test oracle* cho một rule: rule ID, vị trí, số lượng finding, đường dữ liệu và điều kiện áp dụng.
3. Thiết kế các cặp mẫu Java chỉ khác **một đặc điểm quan trọng**, giúp xác định rule có hiểu đúng ngữ nghĩa hay không.
4. Tạo mẫu cho null dereference, phép chia cho 0, SQL injection, resource leak và taint liên phương thức.
5. Kiểm thử **flow sensitivity**, **path sensitivity**, **call context**, **heap alias**, **exceptional exit** và library summary.
6. Chọn trường hợp biên theo miền dữ liệu, CFG, toán tử Java, phiên bản ngôn ngữ và phạm vi phân tích.
7. Phân biệt *không có finding* vì mã an toàn với *không có finding* vì scanner bị tắt, skip, timeout hoặc thiếu classpath.
8. Xây test harness đọc kết quả scanner và so sánh với kỳ vọng bằng quy tắc matching phù hợp.
9. Dùng mutation, metamorphic testing và regression fixtures để phát hiện sai lệch sau khi sửa rule.
10. Đưa rule tests vào build/CI mà không tự làm giảm độ bao phủ hoặc biến ngoại lệ thành cách che lỗi.

## 2. Mẫu dương tính, âm tính và biên là gì?

**Mẫu dương tính** là một đoạn chương trình đã biết **có vi phạm thuộc tính mà rule được thiết kế phát hiện**, trong phạm vi rule được yêu cầu hỗ trợ. *Oracle* của mẫu này đòi rule tạo finding.

**Mẫu âm tính** là một đoạn chương trình đã biết **không vi phạm thuộc tính đó** trong các giả định đã công bố. Oracle đòi rule **không tạo finding của rule đang xét** tại vị trí kiểm thử.

**Mẫu biên** kiểm tra ranh giới giữa hai loại trên: dữ liệu ở giới hạn, guard thay đổi một chút, một phép gán cuối cùng, ngoại lệ, alias hoặc API có hợp đồng đặc biệt. **Mẫu biên không mặc định là dương hay âm**; từng mẫu biên vẫn phải có oracle riêng.

| Loại fixture | Sự thật đã xác minh | Kỳ vọng đối với rule |
| --- | --- | --- |
| **Positive** | Có đường vi phạm thật trong phạm vi | Báo finding tương ứng |
| **Negative** | Không có đường vi phạm thuộc loại đang xét | Không báo finding tương ứng |
| **Boundary-positive** | Điều kiện biên làm lỗi có thể xảy ra | Báo finding |
| **Boundary-negative** | Điều kiện biên đã chặn đường lỗi | Không báo finding |
| **Unresolved/unknown** | Chưa đủ bằng chứng hoặc ngoài năng lực mục tiêu | Không tự ép nhãn dương/âm; xử lý riêng |

### 2.1. Dương tính không đồng nghĩa “test chạy thành công”

Trong testing thông thường, “positive test” đôi khi có nghĩa input hợp lệ và thực thi thành công. Trong **kiểm thử rule phát hiện lỗi**, positive fixture lại thường chứa **một lỗi có chủ đích**.

Ví dụ, fixture dương cho NPE có thể chứa lời gọi dereference `null`. Nếu rule phát hiện đúng, **test của rule đạt**, dù chạy chương trình đó bằng JVM có thể ném exception.

### 2.2. Dương tính khác true positive

- **Positive fixture:** nhãn **được người thiết kế bộ test gán trước** theo ground truth.
- **Positive prediction:** scanner thực sự tạo finding.
- **True positive (TP):** positive prediction khớp một vi phạm thật.
- **False negative (FN):** có vi phạm thật nhưng scanner không tìm được.
- **False positive (FP):** scanner báo trên trường hợp đã xác minh không có vi phạm.
- **True negative (TN):** scanner không báo trên trường hợp đã xác minh không có vi phạm.

Nhãn test phải dựa vào **ngữ nghĩa chương trình và hợp đồng** chứ không được suy ngược từ output của chính scanner đang kiểm tra.

## 3. Viết đặc tả rule trước khi viết fixture

Giả sử đang thiết kế rule tên khái niệm `possible-null-dereference`. Một đặc tả tối thiểu cần trả lời:

| Câu hỏi | Ví dụ câu trả lời |
| --- | --- |
| **Thuộc tính** | Không dereference biểu thức có thể `null` |
| **Đối tượng** | Local variable, parameter, return, field access? |
| **Nguồn thông tin** | Gán `null`, nullable contract, flow từ caller? |
| **Vị trí báo lỗi** | Biểu thức dereference, ví dụ `name.length()` |
| **Phạm vi phiên bản Java** | Những source/bytecode level được tool hỗ trợ |
| **Độ nhạy cần thiết** | Flow-sensitive, có thể cần path-sensitive |
| **Ngữ cảnh liên phương thức** | Có theo dõi argument/return xuyên method không? |
| **Ngoại lệ** | Có tôn trọng guard, `requireNonNull`, summary không? |
| **Mức độ kỳ vọng** | Finding chắc chắn hay “có thể xảy ra”? |
| **Không thuộc phạm vi** | Ví dụ data race đa luồng chưa được hỗ trợ |

Không có đặc tả, khó biết một warning “sai” là **FP của implementation** hay **rule đúng theo một chính sách khác**.

### 3.1. Khác biệt giữa bug rule và rule ngoài phạm vi

Một scanner chỉ thực hiện *intraprocedural* nullness có thể không biết caller nào truyền `null`. Nếu fixture đòi suy luận xuyên ba phương thức trong khi đặc tả không hỗ trợ, việc rule không báo **không nhất thiết là lỗi implementation của phạm vi đã công bố**.

Tuy vậy, nếu mục tiêu của pipeline là tìm NPE liên phương thức thì đó vẫn là một **khoảng trống khả năng phát hiện** cần ghi nhận. Không được đổi ground truth thành “an toàn” chỉ vì rule không hỗ trợ.

### 3.2. Khi nào cần công bố giả định về caller?

Một phương thức Java có thể có tiền điều kiện:

~~~java
static int length(String input) {
    return input.length();
}
~~~

Nếu hợp đồng yêu cầu `input != null` và mọi caller tuân thủ, việc dereference có thể phù hợp với hợp đồng. Nếu không có hợp đồng, một caller `length(null)` tạo NPE.

Do đó, fixture phải ghi rõ đang kiểm tra **implementation theo caller hợp lệ**, **hợp đồng API**, hay **khả năng mọi caller truyền dữ liệu tùy ý**.

## 4. Test oracle: kiểm tra điều gì ngoài “có cảnh báo”?

Một oracle tốt thường ghi được:

~~~text
Fixture ID: NULL-001
Rule ID: possible-null-dereference
Expected: 1 finding
Primary location: expression "name.length()"
Source semantics: name assigned null immediately before use
Required scope: Java source/main or equivalent bytecode
Expected flow: null assignment -> dereference
Configuration: rule enabled, no suppression
~~~

Đây là **mẫu dữ liệu khái niệm**, không phải syntax bắt buộc của một scanner.

### 4.1. Các mức độ khớp kết quả

| Mức assertion | Kiểm tra | Rủi ro nếu chỉ dùng mức này |
| --- | --- | --- |
| **Có ít nhất một finding** | Rule có tạo warning không | Có thể report nhầm vị trí/rule |
| **Đúng rule ID** | Thuộc tính đang test | Vẫn có thể báo sai dòng |
| **Đúng primary location** | Biểu thức thực sự vi phạm | Line drift khi thêm code |
| **Đúng số lượng finding** | Không tạo warning trùng/dư | Tool có thể gộp hoặc tách theo contract |
| **Đúng source/sink trace** | Đường data-flow cần thiết | Format trace thay đổi theo engine |
| **Đúng severity/confidence** | Metadata chính sách | Dễ giòn khi đổi profile/version |
| **Không có finding khác của rule** | Kiểm tra precision trong fixture | Cần biết rule scope rõ |

**Không phải lúc nào cũng nên khóa toàn bộ message text.** Nếu tool đổi cách diễn đạt nhưng rule/location/đường logic vẫn đúng, một test khớp nguyên chuỗi có thể hỏng dù phân tích không đổi. Chọn độ chính xác assertion theo mục tiêu kiểm thử.

### 4.2. Không dùng line number làm định danh duy nhất

Thêm import hoặc formatter có thể dịch dòng; một oracle chỉ dựa vào `file:line` rất dễ vỡ. Có thể dùng **marker vị trí**, method signature, rule ID hoặc fingerprint và sau đó ánh xạ marker về line khi chạy test.

Chỉ sử dụng marker nếu phương thức tổ chức fixture và scanner **thực sự bảo toàn** nó; đừng giả định mọi công cụ tự hiểu comment kỳ vọng.

### 4.3. Positive test phải phát hiện đúng lỗi

Một fixture chứa NPE và thiếu ngoặc nhọn có thể khiến một scanner tổng hợp báo Checkstyle warning, làm test “ít nhất một warning” đạt dù **nullness rule không hoạt động**.

Vì vậy, oracle phải kiểm tra đúng **rule/category**, và nên giới hạn những vi phạm ngoài mục tiêu của mẫu.

## 5. Ba nguyên tắc xây fixture đáng tin

### 5.1. Biên dịch được theo Java version đã chọn

Nếu mục tiêu là nullness hoặc taint, một fixture không biên dịch vì thiếu import hoặc sai cú pháp không phải bài test hữu ích cho data-flow engine, trừ khi **đang cố ý kiểm tra lỗi parser**.

Ví dụ không nên dùng:

~~~java
// Không hợp lệ nếu chưa có khai báo UnknownType.
static void test(UnknownType value) {
    value.method();
}
~~~

Vì `UnknownType` chưa được cung cấp, scanner có thể dừng ở resolve error. Nếu muốn test hành vi với thư viện opaque, hãy cung cấp **stub/hợp đồng phù hợp** trong fixture hoặc metadata theo cách tool hỗ trợ.

### 5.2. Một thay đổi chính trên mỗi cặp

Giữa positive và negative nên chỉ khác một điểm quan trọng, ví dụ thêm guard, đổi `Statement` thành `PreparedStatement` hoặc thêm `try-with-resources`.

Nếu đồng thời đổi tên method, thay framework, xóa module và thêm annotation, không biết vì sao finding biến mất.

### 5.3. Xác minh sự thật độc lập với scanner

Có thể dùng:

- Lập luận CFG/path condition.
- Hợp đồng API đã được xác minh theo version.
- Unit test tái hiện exception trong môi trường cô lập.
- Compiler/type checker cho ràng buộc cú pháp.
- Code review và data-flow walkthrough có bằng chứng.

**Test chạy không xảy ra lỗi không chứng minh không tồn tại lỗi** trên mọi input; negative fixture nên có lập luận về mọi đường trong phạm vi được xét, không chỉ một lần chạy.

## 6. Mẫu dương tính cơ bản: null dereference trực tiếp

Một positive fixture Java tối giản:

~~~java
final class NullPositiveDirect {
    static int run() {
        String name = null;
        return name.length(); // EXPECT: possible-null-dereference
    }
}
~~~

Ở câu lệnh cuối, `name` có giá trị `null` một cách chắc chắn. JVM sẽ ném `NullPointerException` nếu lệnh được thực thi.

Oracle:

~~~text
Rule: possible-null-dereference
Positive site: NullPositiveDirect.run, name.length()
Expected finding count for this site: 1
Ground truth: name == null at dereference
~~~

Một rule được tuyên bố hỗ trợ local nullness mà bỏ qua mẫu này có thể có lỗi implementation, cấu hình sai, hoặc rule chưa được chạy. Cần điều tra trước khi gọi kết quả là FN của engine.

### 6.1. Trường hợp null chỉ xuất hiện từ caller

~~~java
final class NullPositiveCall {
    static int lengthOf(String value) {
        return value.length();
    }

    static int trigger() {
        return lengthOf(null);
    }
}
~~~

Đường lỗi thật là:

~~~text
trigger()
  -> lengthOf(null)
  -> value == null
  -> value.length()
  -> NullPointerException
~~~

Đây là fixture phù hợp cho **interprocedural argument propagation**. Một checker local không theo dõi caller có thể không báo. Vì vậy, đánh dấu điều kiện **requires interprocedural analysis** trong metadata của mẫu.

### 6.2. Đừng ghép nhiều lần dereference không cần thiết

Nếu mục tiêu là **một** NPE tại `name.length()`, chỉ giữ một vị trí nguy hiểm. Nếu thêm `name.trim()` trước đó, lệnh `trim()` đã ném exception và `length()` trở thành unreachable, khiến oracle tại vị trí thứ hai sai.

## 7. Mẫu âm tính: guard loại bỏ đường null

Đặt cạnh mẫu dương tính một negative fixture:

~~~java
final class NullNegativeGuard {
    static int run(String name) {
        if (name == null) {
            return 0;
        }

        return name.length(); // EXPECT: no null-dereference finding
    }
}
~~~

Chứng minh:

1. Nếu `name == null`, chương trình trả 0 trước dereference.
2. Nếu đi tới `name.length()`, nhánh `name == null` đã được loại.
3. Trong phạm vi một local parameter không bị gán lại ở ví dụ, `name != null` tại dereference.

Một rule flow/path-sensitive phù hợp không nên báo NPE ở đó.

### 7.1. Guard sau dereference không có tác dụng

~~~java
final class NullBoundaryLateGuard {
    static int run(String name) {
        int n = name.length(); // EXPECT: possible NPE
        if (name == null) {
            return 0;
        }
        return n;
    }
}
~~~

Chuyển guard **xuống sau** lệnh dùng làm thay đổi ground truth. Đây là mẫu **boundary-positive** rất hữu ích: rule không được đọc sự xuất hiện của `if (name == null)` ở bất kỳ vị trí nào rồi kết luận an toàn.

### 7.2. Guard bằng toán tử logic

~~~java
final class NullBoundaryShortCircuit {
    static boolean safe(String name) {
        return name != null && name.length() > 0;
    }

    static boolean safeViaOr(String name) {
        return name == null || name.length() > 0;
    }
}
~~~

Cả hai biểu thức trên đều an toàn đối với dereference `name.length()` nhờ **short-circuit evaluation**:

- Với `&&`: nếu `name == null` thì vế trái false, không đánh giá vế phải.
- Với `||`: nếu `name == null` thì vế trái true, không đánh giá vế phải.

Một mẫu dương về thứ tự toán tử:

~~~java
static boolean unsafeOrder(String name) {
    return name.length() > 0 && name != null; // EXPECT: possible NPE
}
~~~

**Không tự gắn nhãn dương cho `name == null || name.length() > 0`**: đó là lỗi phân loại phổ biến khi chỉ tìm chuỗi `name.length()` mà bỏ qua điều kiện điều khiển.

## 8. Mẫu biên nullness: phép gán đè và độ nhạy luồng

Một analyzer **flow-sensitive** phải xem **giá trị tại đúng program point**, không chỉ nhìn biến từng có thể null trong method.

### 8.1. Positive: ghi đè bằng null ngay trước khi dùng

~~~java
final class NullFlowPositive {
    static int run(String name) {
        name = "safe";
        name = null;
        return name.length(); // EXPECT: NPE finding
    }
}
~~~

### 8.2. Negative: ghi đè giá trị nguy hiểm bằng nonnull

~~~java
final class NullFlowNegative {
    static int run(String name) {
        name = null;
        name = "safe";
        return name.length(); // EXPECT: no NPE finding
    }
}
~~~

Điểm khác biệt là **last reaching definition**. Một rule flow-insensitive có thể hợp tất cả phép gán và báo FP ở negative fixture; một rule chỉ nhìn khai báo có thể bỏ positive fixture.

### 8.3. Trường hợp biên của exception-based guard

~~~java
import java.util.Objects;

final class NullRequireNonNull {
    static int run(String name) {
        Objects.requireNonNull(name, "name");
        return name.length(); // EXPECT: no NPE at this line
    }
}
~~~

Nếu `name` null, `requireNonNull` ném exception **có chủ đích trước dereference**. Một checker có model đúng cho `Objects.requireNonNull` có thể kết luận không có null dereference tại `length()`, nhưng method vẫn có thể ném NPE **ở vị trí kiểm tra tiền điều kiện**. Oracle phải phân biệt **vị trí vi phạm** và **chính sách chấp nhận exception có chủ đích**.

### 8.4. Trường hợp biên về giá trị rỗng

~~~java
static int length(String value) {
    return value.length();
}
~~~

`""` là một `String` không null; gọi `length()` trả 0. Không được coi empty string là null. Nếu muốn xét NPE, oracle phải xét **tham chiếu** chứ không xét nội dung chuỗi.

## 9. Mẫu SQL injection: source, propagation và sink

Trong phân tích taint, một rule thường mô tả:

~~~text
Untrusted source
  -> propagation (assign, return, field, call)
  -> optional sanitizer/validator
  -> dangerous sink
~~~

Một fixture phải làm rõ **ai điều khiển dữ liệu đầu vào**. Chỉ có tham số tên `input` không đảm bảo scanner biết đó là untrusted source; có thể cần source annotation, framework model hoặc entry point được định nghĩa trong test harness.

### 9.1. Positive: dữ liệu không tin cậy nối vào SQL

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlPositive {
    static void find(Statement statement, String requestName)
            throws SQLException {

        String sql =
                "SELECT id FROM users WHERE name = '" + requestName + "'";

        statement.executeQuery(sql); // EXPECT: SQL-injection finding
    }
}
~~~

**Giả định rõ:** `requestName` đến từ HTTP request hoặc nguồn không tin cậy đã được harness/model đánh dấu. Chương trình có đường dữ liệu từ source tới text SQL thực thi.

Nếu scanner không có taint-source model cho method này, nó có thể không báo dù **điều kiện nguy cơ theo giả định vẫn thật**. Lúc đó hãy kiểm tra fixture metadata và capabilities, không sửa oracle theo output.

### 9.2. Negative: tham số hóa giá trị bằng PreparedStatement

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SqlNegative {
    static void find(Connection connection, String requestName)
            throws SQLException {

        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, requestName);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    // Đọc dữ liệu.
                }
            }
        }
    }
}
~~~

Với kiểu truy vấn dùng **parameter binding cho giá trị**, `requestName` không bị ghép vào cú pháp SQL tại sink. Một taint rule về **SQL string concatenation** không nên báo đường injection của giá trị này.

**Giới hạn:** `PreparedStatement` không tự giải quyết phân quyền, logic truy vấn hoặc những trường hợp tự tạo câu lệnh động từ identifier. Oracle chỉ khẳng định an toàn cho **thuộc tính injection qua giá trị được bind** trong ví dụ.

### 9.3. Boundary-positive: trim không phải sanitizer SQL

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlTrimPositive {
    static void find(Statement statement, String requestName)
            throws SQLException {

        String normalized = requestName.trim();
        String sql =
                "SELECT id FROM users WHERE name = '" + normalized + "'";

        statement.executeQuery(sql); // EXPECT: injection finding
    }
}
~~~

`trim()` chỉ xử lý whitespace; nó không biến dữ liệu thành tham số tách biệt khỏi cú pháp SQL. Một model đánh nhãn `trim()` là sanitizer an toàn vô điều kiện có thể tạo **false negative**.

### 9.4. Boundary-negative: taint bị gán đè

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlOverwriteNegative {
    static void find(Statement statement, String requestName)
            throws SQLException {

        String sql = requestName;
        sql = "SELECT id FROM public_items";

        statement.executeQuery(sql); // EXPECT: no source-to-sink injection
    }
}
~~~

Tại sink, `sql` mang một hằng SQL được gán lại. Rule flow-insensitive có thể báo sai vì chỉ thấy `requestName` từng gán cho `sql`, bất kể lệnh gán sau đã tiêu diệt luồng taint.

## 10. Boundary: chặn giá trị không đồng nghĩa chặn identifier

Có những phần của SQL **không thể thay bằng placeholder giá trị** theo cách dùng `PreparedStatement` thông thường, ví dụ tên bảng hoặc tên cột động.

### 10.1. Positive: raw identifier injection

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlIdentifierPositive {
    static void order(Statement statement, String orderByColumn)
            throws SQLException {

        String sql = "SELECT id, name FROM users ORDER BY " + orderByColumn;
        statement.executeQuery(sql); // EXPECT: risky dynamic SQL identifier
    }
}
~~~

Nếu `orderByColumn` do người dùng kiểm soát, nối trực tiếp vào câu SQL là nguy cơ. Đừng đề xuất truyền tên cột như một value parameter rồi tin nó đổi được cú pháp `ORDER BY`.

### 10.2. Negative: allowlist hữu hạn, đầu vào không chọn cú pháp tùy ý

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlIdentifierNegative {
    static void order(Statement statement, String userChoice)
            throws SQLException {

        final String column;
        if ("name".equals(userChoice)) {
            column = "name";
        } else if ("id".equals(userChoice)) {
            column = "id";
        } else {
            throw new IllegalArgumentException("Unsupported sort column");
        }

        String sql = "SELECT id, name FROM users ORDER BY " + column;
        statement.executeQuery(sql); // EXPECT: no identifier injection
    }
}
~~~

Lập luận an toàn: `column` chỉ có thể là **hằng mã nguồn** `"name"` hoặc `"id"` trên đường tới sink; input khác bị từ chối. Một rule không giữ được quan hệ giữa guard và assignment có thể báo FP.

**Chú ý:** Oracle là “không có **SQL identifier injection**” trong ví dụ, không phải “mọi SQL query đều an toàn với mọi loại bug”.

## 11. Kiểm thử flow qua phương thức, caller và return

Một rule taint liên phương thức phải theo dõi cách dữ liệu truyền qua argument, return và method summary.

### 11.1. Positive: helper chỉ đổi cách biểu diễn, không loại taint

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlInterproceduralPositive {
    static String normalize(String value) {
        return value.trim();
    }

    static String queryFor(String requestName) {
        return "SELECT id FROM users WHERE name = '" +
                normalize(requestName) + "'";
    }

    static void run(Statement statement, String requestName)
            throws SQLException {

        statement.executeQuery(queryFor(requestName));
        // EXPECT: source-to-sink injection through helper calls
    }
}
~~~

Giả định `requestName` là source đã cấu hình. Nếu rule hứa hỗ trợ interprocedural propagation, fixture dương này kiểm tra đường:

~~~text
requestName
  -> normalize(parameter)
  -> normalize(return)
  -> queryFor(return)
  -> Statement.executeQuery
~~~

### 11.2. Negative: helper trả một giá trị cố định

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlInterproceduralNegative {
    static String queryFor(String requestName) {
        return "SELECT id FROM public_items";
    }

    static void run(Statement statement, String requestName)
            throws SQLException {

        statement.executeQuery(queryFor(requestName));
        // EXPECT: no injection flow from requestName
    }
}
~~~

Dù có cùng signature, return value không phụ thuộc `requestName`. Một summary đơn giản kiểu “mọi argument có thể taint mọi return” có thể tạo FP ở đây.

### 11.3. Context sensitivity: cùng helper, hai lời gọi

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlContextCases {
    static String identity(String value) {
        return value;
    }

    static void run(Statement statement, String requestName)
            throws SQLException {

        String fixed =
                identity("SELECT id FROM public_items");

        String risky =
                identity("SELECT id FROM users WHERE name = '" +
                        requestName + "'");

        statement.executeQuery(fixed); // EXPECT: no taint finding here
        statement.executeQuery(risky); // EXPECT: taint finding here
    }
}
~~~

**Hai assertion riêng:** một âm ở câu truy vấn hằng, một dương ở câu truy vấn chứa source. Nếu analyzer gộp hai ngữ cảnh gọi `identity`, nó có thể báo FP trên `fixed`, hoặc do summary sai mà bỏ FN trên `risky`.

### 11.4. Tránh nhiều sinks làm oracle mơ hồ

Đừng chỉ ghi “có một warning trong file” nếu file có hai call sites. Hãy gắn expected diagnostic **vào từng sink**; đây là kiểm thử quan trọng cho chất lượng vị trí và data-flow trace.

## 12. Kiểm thử alias và heap-flow

Các đường dữ liệu Java có thể đi qua field và object alias:

~~~java
final class Box {
    String value;
}
~~~

### 12.1. Positive: cùng object được ghi và đọc

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class HeapPositive {
    static void run(Statement statement, String requestSql)
            throws SQLException {

        Box first = new Box();
        Box alias = first;

        alias.value = requestSql;
        statement.executeQuery(first.value);
        // EXPECT: taint finding if requestSql is untrusted SQL text
    }
}
~~~

`first` và `alias` tham chiếu tới **cùng object**, nên ghi qua `alias.value` ảnh hưởng phép đọc qua `first.value`. Một analyzer không theo dõi heap-flow có thể bỏ đường thật.

### 12.2. Negative: hai object độc lập

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class HeapNegative {
    static void run(Statement statement, String requestSql)
            throws SQLException {

        Box first = new Box();
        Box second = new Box();

        second.value = requestSql;
        first.value = "SELECT id FROM public_items";

        statement.executeQuery(first.value);
        // EXPECT: no taint finding from requestSql at this sink
    }
}
~~~

Đường taint chỉ đến `second.value`, trong khi sink đọc `first.value`. Một abstraction hợp hai allocation sites có thể sinh FP ở negative fixture.

Đây là **bài kiểm tra độ chính xác object sensitivity/points-to**, không phải lời bảo đảm mọi analyzer đều hỗ trợ mức phân biệt này.

### 12.3. Boundary: field mutation qua callee

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class HeapCallPositive {
    static void store(Box box, String input) {
        box.value = input;
    }

    static void run(Statement statement, String requestSql)
            throws SQLException {

        Box box = new Box();
        store(box, requestSql);
        statement.executeQuery(box.value);
        // EXPECT: taint through callee heap effect
    }
}
~~~

Một summary chỉ ghi **return value** của `store` (phương thức trả `void`) mà bỏ side effect sẽ làm đứt đường dữ liệu thật. Fixture kiểm tra khả năng mô hình **heap mutation**, không chỉ argument-return.

## 13. Resource leak: sở hữu tài nguyên và đường ngoại lệ

Một rule phát hiện resource leak phải hiểu **tài nguyên được mở ở đâu, ai sở hữu và có được đóng trên mọi đường cần thiết không**.

### 13.1. Positive: mở InputStream nhưng không đóng

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourcePositive {
    static int firstByte(Path path) throws IOException {
        InputStream stream = Files.newInputStream(path);
        return stream.read(); // EXPECT: possible resource leak
    }
}
~~~

Nếu `newInputStream` mở tài nguyên thành công, method có nghĩa vụ đóng mà không thực hiện. Fixture thuộc loại dương với rule theo dõi ownership của stream.

Không khẳng định *mọi* engine đều báo; kết quả tùy rule và model của `Files.newInputStream`, nhưng ground truth về thiếu close là rõ.

### 13.2. Negative: try-with-resources

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceNegative {
    static int firstByte(Path path) throws IOException {
        try (InputStream stream = Files.newInputStream(path)) {
            return stream.read(); // EXPECT: no resource-leak finding
        }
    }
}
~~~

`try-with-resources` đảm bảo gọi `close()` khi rời khối sau khi tài nguyên được tạo thành công, kể cả khi `read()` ném exception.

Một checker không mô hình hóa try-with-resources/exceptional control flow có thể báo FP.

### 13.3. Boundary-positive: close sau một phép toán có thể ném exception

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceExceptionPositive {
    static int firstByte(Path path) throws IOException {
        InputStream stream = Files.newInputStream(path);
        int value = stream.read(); // Có thể ném IOException.
        stream.close();
        return value; // EXPECT: leak on exceptional path
    }
}
~~~

Trên đường bình thường, có `close()`. Nhưng nếu `read()` ném `IOException`, `close()` bị bỏ qua. Fixture này phát hiện những rule chỉ nhìn sự tồn tại của chữ `close` mà không dựng CFG ngoại lệ.

### 13.4. Boundary: chuyển giao quyền sở hữu

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceOwnershipTransfer {
    static InputStream openForCaller(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
~~~

Method trả stream cho caller. Một checker có hợp đồng **caller owns returned resource** có thể **không coi đây là leak tại method hiện tại**. Nhưng nếu caller sau đó không đóng, lỗi vẫn tồn tại ở phạm vi rộng hơn.

**Không tự đánh nhãn âm cho mọi method trả resource**: phải xác minh chính sách ownership, cách contract được công cụ biểu diễn và caller thực sự dùng ra sao. Đây là *boundary fixture* cần metadata rõ.

## 14. Mẫu số học: chia cho 0 và điều kiện bảo vệ

### 14.1. Positive chắc chắn

~~~java
final class DivisionPositive {
    static int run() {
        int denominator = 0;
        return 100 / denominator; // EXPECT: division-by-zero
    }
}
~~~

### 14.2. Negative có guard đúng vị trí

~~~java
final class DivisionNegative {
    static int run(int denominator) {
        if (denominator == 0) {
            throw new IllegalArgumentException("zero denominator");
        }

        return 100 / denominator; // EXPECT: no division-by-zero
    }
}
~~~

Nếu tới phép chia, `denominator != 0`. Exception được ném **có chủ đích** để xử lý tiền điều kiện, không phải lỗi chia cho 0 tại phép chia.

### 14.3. Boundary-positive: kiểm tra sai giá trị

~~~java
static int wrongGuard(int denominator) {
    if (denominator < 0) {
        throw new IllegalArgumentException("negative");
    }

    return 100 / denominator; // EXPECT: possible division by zero
}
~~~

Guard loại số âm nhưng **không loại số 0**. Mẫu biên này có giá trị hơn một positive lặp lại hằng 0 vì nó buộc rule hiểu đúng điều kiện nhánh.

### 14.4. Boundary-negative: chỉ chia khi mẫu số dương

~~~java
static int guardedPositive(int denominator) {
    if (denominator <= 0) {
        return 0;
    }

    return 100 / denominator; // EXPECT: no division-by-zero
}
~~~

Nếu tới phép chia, `denominator > 0`. Đây là negative cho thuộc tính chia cho 0, **không** tự chứng minh kết quả nghiệp vụ đúng cho mọi input.

### 14.5. Boundary với Java integer overflow

~~~java
static boolean overflowCase(int value) {
    return value > 0 && value + 1 < 0;
}
~~~

Với `value = Integer.MAX_VALUE`, `value + 1` tràn thành `Integer.MIN_VALUE`. Một analyzer dùng số nguyên toán học vô hạn và bỏ qua overflow có thể kết luận nhánh `value + 1 < 0` không khả thi, từ đó gây lỗi ở những rule phụ thuộc đường này.

Fixture arithmetic nên nêu rõ **bit width và Java semantics**. Không dùng kết luận toán học trên số nguyên vô hạn thay cho ngữ nghĩa `int` Java.

## 15. Path sensitivity: tính tương quan giữa hai biến

Một số false positive đến từ việc **hợp nhánh** làm mất quan hệ giữa các giá trị.

### 15.1. Negative: mỗi nhánh tạo tổng khác 0

~~~java
final class CorrelationNegative {
    static int run(boolean chooseLeft) {
        int x;
        int y;

        if (chooseLeft) {
            x = 1;
            y = 0;
        } else {
            x = 0;
            y = 1;
        }

        return 100 / (x + y); // EXPECT: no division-by-zero
    }
}
~~~

Các cặp thực: `(1,0)` và `(0,1)`; tổng luôn bằng 1.

Một phân tích non-relational có thể suy riêng `x∈{0,1}` và `y∈{0,1}`, sau đó tưởng có cặp `(0,0)`. Khi ấy finding chia cho 0 là **FP** theo ngữ nghĩa chương trình.

### 15.2. Positive: thay đổi đúng một nhánh

~~~java
final class CorrelationPositive {
    static int run(boolean chooseLeft) {
        int x;
        int y;

        if (chooseLeft) {
            x = 1;
            y = 0;
        } else {
            x = 0;
            y = 0; // Đổi từ y=1 thành y=0.
        }

        return 100 / (x + y); // EXPECT: possible division-by-zero
    }
}
~~~

Khi `chooseLeft == false`, mẫu số bằng 0. Hai fixture cùng cấu trúc, chỉ thay một giá trị; đó là **cặp kiểm thử có tính phân biệt cao**.

### 15.3. Tối thiểu hóa điều kiện đường đi

Nếu một test rất dài có 20 nhánh, khi lỗi xảy ra hãy cố gắng rút gọn thành hai nhánh vẫn tái hiện. Điều này giúp xác định vấn đề nằm ở **join, guard refinement hay transfer function**, không bị nhiễu bởi logic khác.

## 16. Library model và annotation: fixture phụ thuộc hợp đồng

Một warning có thể xuất hiện hoặc biến mất do model của dependency, không phải chỉ do source đang kiểm tra.

### 16.1. Khi return có thể null

~~~java
interface ExternalDirectory {
    String lookup(long id);
}

final class LibraryNullPositive {
    static int run(ExternalDirectory directory, long id) {
        String result = directory.lookup(id);
        return result.length(); // EXPECT: possible NPE if nullable contract
    }
}
~~~

Chỉ từ interface trên, Java type `String` **không tự bảo đảm nonnull ở runtime**. Nhưng để biến ví dụ thành positive fixture **có ground truth**, cần thêm một implementation/caller trả `null` hoặc một **contract đã xác minh** rằng `lookup` có thể trả null.

Nếu thiếu những bằng chứng đó, đây chỉ là **ứng viên kiểm tra khả năng model unknown**, chưa phải một lỗi chắc chắn trong hệ thống thật.

### 16.2. Một positive với implementation có nhân chứng

~~~java
final class DirectoryReturningNull implements ExternalDirectory {
    @Override
    public String lookup(long id) {
        return null;
    }
}

final class LibraryNullWitness {
    static int run() {
        ExternalDirectory directory = new DirectoryReturningNull();
        return directory.lookup(42).length(); // EXPECT: NPE finding
    }
}
~~~

Nếu caller thực thi, dereference null xảy ra. Fixture kiểm tra cả possible target của **interface dispatch**.

### 16.3. Negative từ hợp đồng nonnull được kiểm chứng

Nếu phiên bản một thư viện có hợp đồng đảm bảo `lookup` trả nonnull hoặc ném exception trước khi trả, có thể tạo negative fixture **kèm contract/model đó**. Không nên tự gắn một annotation bất kỳ chỉ để scanner im lặng, rồi xem đó là ground truth.

**Annotation là metadata về contract; bản thân nó không biến implementation sai thành an toàn.** Một test suite tốt nên có cả ca **contract đúng** và ca **implementation vi phạm contract** để xác minh những giả định mà analyzer tin tưởng.

### 16.4. Boundary: overload và version

Một library model có thể khớp sai overload:

~~~java
interface Resolver {
    String find(String key);
    String find(String key, String fallback);
}
~~~

Hai overload có thể có nullness contract khác nhau. Model phải khớp **class, method, parameter types, return, version**; test nên bao gồm cả overload gần giống để tránh áp hợp đồng sai.

Một upgrade dependency có thể thay API contract. Regression test phải chạy lại với classpath đúng thay vì dùng model cũ từ cache.

## 17. Ma trận trường hợp biên theo các chiều phân tích

Không nên chỉ dùng “input null” và “input nonnull”. Mẫu biên còn nằm ở **điều khiển, thời điểm, thư viện, heap và ranh giới phạm vi**.

| Chiều | Boundary-positive | Boundary-negative |
| --- | --- | --- |
| **Nullness** | Guard sau dereference | Guard trước dereference |
| **Flow sensitivity** | Gán `null` cuối cùng | Gán nonnull cuối cùng |
| **Boolean short-circuit** | Dereference trước kiểm tra | `x != null && x.length() > 0` |
| **SQL propagation** | `trim()` rồi nối SQL | Bind giá trị bằng `PreparedStatement` |
| **Identifier injection** | Ghép tên cột từ input | Allowlist chọn hằng code |
| **Interprocedural** | Return phụ thuộc input nguy hiểm | Return hằng không phụ thuộc input |
| **Context** | Caller đưa dữ liệu không tin cậy | Caller đưa hằng SQL đã biết |
| **Heap alias** | Hai biến trỏ cùng object | Hai allocation sites tách biệt |
| **Resource** | `close` sau phép đọc có thể throw | `try-with-resources` |
| **Arithmetic** | Guard `denominator < 0` bỏ sót 0 | Guard `denominator == 0` |
| **Path correlation** | Một nhánh tạo `x+y=0` | Mỗi nhánh đều tạo `x+y=1` |
| **Loop** | Lỗi chỉ xuất hiện sau nhiều vòng | Invariant loại lỗi trên mọi vòng |
| **Call graph** | Interface implementation có thể trả null | Đích được gọi đảm bảo nonnull |
| **Scope** | File cần quét nhưng không được đưa vào | File được quét và rule thực thi |
| **Java version** | Construct mới mà parser phải hỗ trợ | Construct cũ tương đương về ý nghĩa |

Mỗi hàng là một **chiến lược sinh cặp**, không phải kết quả luôn được tất cả scanner phát hiện. Hãy gắn yêu cầu capabilities cho từng test.

### 17.1. Chọn biên của một miền đầu vào

Ví dụ với array index và mảng độ dài `n`:

~~~text
index = -1           -> out of bounds
index = 0            -> valid if n > 0
index = n - 1        -> valid if n > 0
index = n            -> out of bounds
index = n + 1        -> out of bounds
n = 0                -> no valid array index
~~~

Cặp `n-1` và `n` là một boundary rất tốt vì chỉ chênh một đơn vị nhưng đổi từ hợp lệ sang không hợp lệ. Trong Java phải tính thêm overflow khi biến `n` hoặc `index` được tính từ biểu thức phức tạp.

### 17.2. Phạm vi và cấu hình là đầu vào của test

Một fixture không nằm trong target hoặc rule bị disable không được xem là negative thành công. Harness phải kiểm tra **các file mẫu thật sự được parser/engine xử lý** và rule được bật trước khi so kết quả.

## 18. Test từ biến đổi: mutation và metamorphic testing

Không phải mọi chương trình đều có oracle tự động dễ viết. Hai cách hữu ích là **mutation** và **metamorphic testing**, miễn biến đổi có ngữ nghĩa được hiểu rõ.

### 18.1. Mutation đổi đúng một tính chất liên quan

Bắt đầu từ negative:

~~~java
static int divide(int denominator) {
    if (denominator == 0) {
        return 0;
    }
    return 100 / denominator;
}
~~~

Mutation làm mất guard:

~~~java
static int divide(int denominator) {
    return 100 / denominator;
}
~~~

Fixture sau là positive cho đường `denominator == 0`. Nếu tool giữ nguyên output sau mutation này, cần điều tra khả năng rule không chạy, scan thiếu, hoặc transfer/CFG không hiểu guard.

### 18.2. Metamorphic testing: biến đổi bảo toàn thuộc tính

Ví dụ đổi tên local variable mà không thay data-flow:

~~~java
static int run() {
    String name = null;
    return name.length();
}
~~~

thành:

~~~java
static int run() {
    String displayName = null;
    return displayName.length();
}
~~~

Với rule NPE, expected finding vẫn là positive tại dereference. Tên biến thay đổi **không được biến một lỗi null thành an toàn**.

Những biến đổi khác có thể thử:

- Thêm comment hoặc thay whitespace.
- Tách một biểu thức thành local assignment tương đương.
- Di chuyển code vào helper có summary đúng.
- Đổi tên method/class nhưng giữ call sites và cấu trúc tương ứng.
- Đổi thứ tự hai câu lệnh **chỉ khi đã chứng minh chúng độc lập**.

### 18.3. Không gọi biến đổi là tương đương khi chưa chứng minh

Reorder phép gán heap, xử lý exception hoặc cập nhật mutable state có thể thay đổi hành vi. Một metamorphic test sai giả định có thể gắn nhãn negative cho chương trình thật có bug.

Tương tự, đổi một `if` thành conditional expression có thể làm khác thời điểm đánh giá nếu có side effects. Hãy giới hạn biến đổi theo **hợp đồng ngữ nghĩa đã chứng minh**.

## 19. Cấu trúc một bộ fixtures có thể bảo trì

Một bộ test có thể tách rõ **nguồn Java**, **metadata kỳ vọng** và **runner**. Ví dụ cấu trúc khái niệm:

~~~text
rule-fixtures/
  nullness/
    direct-positive/
      NullPositiveDirect.java
      expected.yml
    guard-negative/
      NullNegativeGuard.java
      expected.yml
    short-circuit-boundary/
      NullBoundaryShortCircuit.java
      expected.yml
  taint-sql/
    concatenate-positive/
    prepared-statement-negative/
    trim-boundary/
  resources/
    leak-positive/
    try-with-resources-negative/
    exception-boundary/
  regression/
    issue-1234/
~~~

**Đây là minh họa bố cục**, không phải cấu trúc bắt buộc hoặc thư mục sẽ được tạo trong dự án hiện tại.

### 19.1. Metadata oracle khái niệm

~~~yaml
# Dữ liệu mẫu, không phải schema tiêu chuẩn của scanner.
fixture_id: NULL-DIRECT-001
language: Java
java_source_level: 17
category: nullness
rule_id: possible-null-dereference
expected:
  kind: positive
  findings:
    - symbol: NullPositiveDirect.run
      expression: name.length()
      count: 1
requirements:
  analysis_scope: local
  compile: true
  rule_enabled: true
notes: "name is assigned null before dereference"
~~~

Đối với negative, `expected.findings` có thể là một danh sách rỗng **cho rule đang kiểm tra**. Không suy ra “không có lỗi nào khác của các rule khác” chỉ từ một test negative chuyên biệt.

### 19.2. Fixture ID phải ổn định

Đặt ID mô tả rule và tình huống, ví dụ:

~~~text
NULL-DIRECT-001
NULL-GUARD-002
NULL-OVERWRITE-003
SQL-PREPARED-001
SQL-TRIM-002
RES-EXCEPTION-001
DIV-CORRELATION-001
~~~

ID giúp truy vết regression khi đổi dòng, rename file hoặc cập nhật output format.

### 19.3. Một file hay nhiều file?

- **Một file độc lập:** phù hợp check cú pháp hoặc local data-flow.
- **Nhiều class:** cần cho inheritance, interface dispatch, package visibility và call graph.
- **Nhiều module:** cần cho cross-module analysis hoặc Gradle/Maven source-set coverage.
- **Stub/thư viện:** cần cho API contract bên ngoài.

Không dùng nhiều module khi một method nhỏ đủ tái hiện: độ phức tạp fixture nên **tối thiểu đủ để kiểm tra thuộc tính**.

## 20. Pipeline test harness dành cho static analysis rule

~~~mermaid
flowchart TD
    A["Load fixture + expected oracle"] --> B["Validate source level and dependencies"]
    B --> C{"Compile/parse requirement satisfied?"}
    C -->|Không| X["INVALID FIXTURE / SETUP ERROR"]
    C -->|Có| D["Run scanner with pinned config and rule"]
    D --> E{"Scanner completed and fixture in scope?"}
    E -->|Không| Y["INCOMPLETE / RUNNER ERROR"]
    E -->|Có| F["Normalize rule IDs, locations, flows"]
    F --> G["Match results with expected diagnostics"]
    G --> H{"All assertions satisfied?"}
    H -->|Có| P["TEST PASS"]
    H -->|Không| Q["TEST FAIL: unexpected or missing findings"]
    Q --> R["Minimize, investigate and add regression"]
~~~

**Compile/parse requirement** phụ thuộc test: mẫu chủ đích kiểm tra parser error sẽ có oracle khác mẫu NPE/taint. Nhưng với các fixture về ngữ nghĩa Java trong bài, **biên dịch hợp lệ** là điều kiện quan trọng để tránh dương/âm giả do setup.

### 20.1. Phải phân biệt ba tình trạng

| Kết quả runner | Ý nghĩa |
| --- | --- |
| **TEST PASS** | Scanner chạy đủ và diagnostics khớp oracle |
| **TEST FAIL** | Scanner chạy đủ nhưng báo thiếu, thừa hoặc sai rule/vị trí |
| **TEST INCOMPLETE** | Scanner không chạy đúng phạm vi, parse failure, timeout, missing dependency... |

Không được biến `scanner crashed` thành “0 findings” rồi chấm một negative fixture là đạt.

### 20.2. Pseudocode kiểm tra theo rule/location

~~~text
for each fixture:
    confirm expected Java toolchain and dependencies
    parse/compile if required
    run scanner with pinned rule profile
    assert scanner completed and file included

    actual = normalize(scanner findings)
    expected = load fixture oracle

    compare:
        rule ID
        expected source expression/symbol/location
        expected positive or negative finding count
        source-to-sink flow when part of contract

    record PASS / FAIL / INCOMPLETE with evidence
~~~

Đây là **quy trình mô tả**, không phải script chạy trực tiếp. Một runner thực cần định nghĩa schema, matcher, process exit codes và cách lưu report cụ thể theo tool.

## 21. Matching diagnostics: tránh test vừa yếu vừa giòn

Một test chỉ tìm chuỗi `"warning"` trong console quá yếu; một test khóa từng dấu cách của thông điệp lại quá giòn.

### 21.1. Khớp theo cấp độ có chủ đích

| Thành phần | Nên assert khi nào? | Rủi ro |
| --- | --- | --- |
| **Rule ID** | Hầu như mọi rule test | Rule ID đổi version cần migration |
| **Primary location** | Khi rule hứa vị trí cụ thể | Dịch dòng do formatter |
| **Symbol/method** | Test semantic/location | Overload cần chữ ký đủ rõ |
| **Finding count** | Khi muốn phát hiện duplicate/spurious finding | Engine có thể gộp issue theo policy |
| **Source/sink nodes** | Taint/data-flow test | Paths có thể có nhiều dạng hợp lệ |
| **Severity** | Test policy mapping/gate | Có thể đổi độc lập với detection |
| **Message text** | Test rendering/message quality | Phụ thuộc phiên bản và locale |
| **Fingerprint** | Regression/baseline matching | Không phải định danh bất biến tuyệt đối |

### 21.2. Một warning đúng rule nhưng sai sink không tự được tính đạt

Giả sử fixture có hai sinks:

~~~java
statement.executeQuery(fixed);
statement.executeQuery(risky);
~~~

Nếu rule chỉ cần “một warning trong method”, một FP tại `fixed` có thể che FN tại `risky` và test vẫn pass. Cần đối chiếu **từng site**, nhất là khi cùng rule có cả negative và positive assertions trong một phương thức.

### 21.3. Đánh giá data-flow trace không nhất thiết khóa mọi node

Một analyzer có thể nêu trace:

~~~text
HTTP input -> service argument -> repository sink
~~~

Tool khác có thể hiển thị thêm bước return/field hoặc lược bớt helper. Nếu hợp đồng chỉ yêu cầu chứng minh **nguồn A có thể đến sink B**, oracle có thể kiểm tra source/sink cùng những bất biến quan trọng, không nhất thiết khóa chính xác mọi bước trung gian. Chỉ kiểm tra từng node khi đó là **đối tượng kiểm thử riêng**.

## 22. Đọc TP, FP, FN, TN trong bộ test có ground truth

Giả sử tập thử nghiệm gắn nhãn **mỗi rule-site** là có vi phạm hoặc không vi phạm, và runner có quy tắc matching rõ.

| Ground truth tại site | Scanner báo | Scanner không báo |
| --- | --- | --- |
| Có vi phạm | **TP** | **FN** |
| Không vi phạm | **FP** | **TN** |

Một positive fixture không được report là **FN trong phạm vi benchmark**. Một negative fixture bị report là **FP**.

Nhưng phải cẩn thận:

- Nếu fixture **không được scanner đọc**, đó trước hết là **setup/coverage failure** của phép test, không phải TN.
- Nếu rule bị disable, positive không báo có thể là lỗi cấu hình/không chạy rule.
- Nếu fixture chưa có ground truth, không ép nhãn TP/FP.
- Nếu một root cause xuất hiện ở ba sinks, cần định nghĩa **đơn vị đánh giá** để không đếm lẫn finding-level và issue-level.

### 22.1. Precision và recall chỉ dùng khi có tập đánh giá đúng

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

Một số fixture dương/âm nhân tạo có thể giúp **regression testing**, nhưng không tự ước lượng khả năng phát hiện ngoài đời thực. Nếu bộ test gồm những ví dụ quá đơn giản, recall trên bộ này có thể cao trong khi rule bỏ nhiều lỗi phức tạp ở codebase thật.

Muốn đánh giá chất lượng thực tế, cần bổ sung benchmark đại diện, mã thật được kiểm toán, variation, realistic framework models và nguồn lỗi độc lập.

### 22.2. Đừng tối ưu để pass đúng bộ test một cách máy móc

Một rule có thể được hard-code để báo với `name.length()` nhưng không hiểu các dereference khác, hoặc loại một cảnh báo bằng cách special-case fixture ID.

Đó là **overfitting bộ kiểm thử**, không phải cải thiện rule. Hãy thêm metamorphic variants, holdout fixtures và test từ báo cáo mới để giảm nguy cơ này.

## 23. Differential testing và nguồn ground truth độc lập

Chạy cùng chương trình qua hai analyzer có thể giúp phát hiện khác biệt:

~~~text
Scanner A: reports possible NPE at site X
Scanner B: no report at site X
~~~

Nhưng **khác biệt chưa chứng minh A sai hay B sai**. Các tool có thể dùng phạm vi, rule, library model và mức soundness khác nhau.

Quy trình đúng:

1. Xác minh cả hai chạy **cùng source/bytecode và JDK**.
2. So thuộc tính/rule thực sự tương đương.
3. Kiểm tra classpath, entry point, annotation và suppression.
4. Dùng logic chương trình hoặc nhân chứng độc lập để phân loại.
5. Tạo một fixture tối giản từ khác biệt đã được xác minh.

**Hai công cụ cùng không báo** cũng không chứng minh mã an toàn: chúng có thể cùng bỏ sót một loại đường đi.

## 24. Regression tests sau khi sửa rule

Mỗi lần sửa một false positive/false negative đã xác nhận nên để lại một fixture bảo vệ.

### 24.1. Khi sửa false positive

Ví dụ rule báo NPE tại:

~~~java
static int guarded(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

Sau khi sửa guard refinement, thêm:

- **Negative regression:** trường hợp có guard hợp lệ không bị báo.
- **Positive control:** biến thể bỏ guard vẫn bị báo.
- **Boundary control:** guard đặt sau dereference vẫn bị báo.

Nếu chỉ kiểm tra negative, developer có thể vô tình sửa rule thành “không báo NPE nữa” và test vẫn pass.

### 24.2. Khi sửa false negative

Ví dụ model cũ coi `trim()` là SQL sanitizer. Sau khi sửa, thêm:

- **Positive:** taint đi qua `trim()` rồi nối SQL phải báo.
- **Negative:** bind giá trị bằng `PreparedStatement` không báo injection.
- **Boundary:** allowlist cho dynamic identifier không báo nếu hợp đồng đủ rõ.
- **Scope check:** source và sink models được nạp đúng.

Nếu chỉ kiểm tra positive, một rule “báo mọi JDBC call” cũng có thể vượt test mà sinh hàng loạt FP.

### 24.3. Quản lý expected output khi thay phiên bản tool

Khi nâng parser/scanner:

- Đọc các thay đổi về rule ID và severity.
- Xác minh actual code semantics không đổi.
- Phân biệt cải thiện detection với thay message hoặc primary location.
- Cập nhật oracle **có review**; không tự chấp nhận mọi output mới.
- Ghi tool version và nguyên nhân thay kỳ vọng.

## 25. Kiểm thử với Java source, bytecode, IDE và CI

Trong hệ sinh thái Java, cùng fixture có thể được phân tích ở các tầng khác nhau.

| Tầng | Cần xác minh | Ví dụ ảnh hưởng |
| --- | --- | --- |
| **Source parser** | Java source level, imports, syntax | Parser cũ không hỗ trợ record/switch mới |
| **Bytecode analysis** | `.class` đúng revision, JDK target | Compiler sinh control flow đặc thù |
| **Classpath** | Library JAR, annotations, overloads | Missing method targets |
| **Interprocedural model** | Entry points, callbacks, framework source/sinks | HTTP/queue source không được nhận diện |
| **IDE integration** | Rule profile và project scope | IDE báo khác CI |
| **Build integration** | Task/goal được gọi và nguồn được chọn | Main được quét, test không được quét |
| **CI gate** | Completeness, result comparison, exit status | Scanner skipped nhưng job xanh |

### 25.1. Không giả định một task Gradle/Maven quét mọi thứ

Một dự án có thể gọi `checkstyleMain` để kiểm tra style, nhưng điều đó không thực thi nullness/taint rule nếu không có scanner chuyên dụng.

Tương tự, `mvn verify` chỉ chạy những goal thực sự được cấu hình/binding vào lifecycle; không được suy từ việc build thành công rằng toàn bộ fixtures đã được kiểm thử với rule cần thiết.

### 25.2. Test harness nên chạy dưới một môi trường cố định

Ghi:

~~~text
Scanner + version:
Rule profile and custom rules:
JDK / Java source level:
Build tool version:
Fixture classpath:
Included files/source sets:
Library models and annotation dialect:
Suppression/baseline configuration:
Timeout/memory budget:
Expected diagnostic schema version:
~~~

Nếu scanner timeout hoặc thiếu target, runner trả **INCOMPLETE** chứ không so với expected rỗng để cho negative pass.

### 25.3. Build failure và rule failure phải có thông điệp khác

Một fixture Java không compile vì signature sai là **lỗi chuẩn bị fixture**; nó không cung cấp bằng chứng rằng nullness rule yếu.

Một fixture compile và rule chạy đủ nhưng không phát finding dương là **lỗi detection/regression theo oracle**, cần phân tích lại.

Một fixture compile nhưng parser scanner không hiểu cú pháp Java mới là **parser compatibility failure**, cần sửa môi trường hoặc công bố phạm vi.

## 26. Các lỗi thiết kế fixture thường gặp

| Sai lầm | Tác hại | Cách sửa |
| --- | --- | --- |
| Gắn nhãn positive vì scanner đang báo | Oracle tự tham chiếu, không có ground truth | Chứng minh thuộc tính độc lập |
| Gắn nhãn negative vì chạy một input không lỗi | Không phủ mọi đường | Xem CFG, hợp đồng, boundary |
| Fixture có nhiều lỗi lẫn nhau | Rule sai vẫn có warning khác làm test pass | Một thuộc tính/nhóm assertion rõ |
| Chỉ assert warning count > 0 | Sai rule hoặc sai sink vẫn pass | Assert rule ID và location |
| Cấm mọi warning trong một negative quá rộng | Bị nhiễu rule không liên quan | Lọc theo rule đang test |
| Dùng code không compile cho data-flow test | Scanner thất bại ở setup | Compile trước, trừ parser-error test |
| Không cấu hình untrusted source | Taint positive không có source | Dùng framework model/entry point đúng |
| Coi `trim()` là SQL sanitizer | Có thể tạo FN | Dùng parameter binding cho giá trị |
| Chỉ test đường bình thường | Bỏ leak trên exceptional exit | Thêm try/catch/finally fixtures |
| Không kiểm tra interface dispatch | Bỏ possible callees | Thêm implementation và witness |
| Không xét alias/heap effects | Bỏ propagation qua field | Thêm paired alias/nonalias fixtures |
| Khóa nguyên message text | Test giòn khi đổi phiên bản | Match semantic identifiers |
| Test chỉ cho false positive vừa sửa | Rule có thể bị vô hiệu hóa toàn bộ | Giữ positive control |
| Bỏ qua scanner status | `0 findings` giả khi task skipped | Kiểm tra completeness trước oracle |
| Chép output của tool làm expected tự động | Hợp thức hóa bug/regression | Review thay đổi oracle |
| Chỉ chạy trên test file, không test module thật | Thiếu interprocedural/classpath | Thêm realistic integration fixtures |

## 27. Bài tập thực hành có đáp án

### Bài A — Positive hay negative?

~~~java
static int run() {
    String text = null;
    return text.length();
}
~~~

**Hỏi:** Đây là loại fixture nào cho rule null dereference?

**Đáp án:** **Positive**. Giá trị null tại dereference được xác lập trực tiếp; kỳ vọng rule phát hiện tại `text.length()`.

### Bài B — Guard và thứ tự

~~~java
static int run(String text) {
    if (text == null) {
        return -1;
    }
    return text.length();
}
~~~

**Hỏi:** Kỳ vọng gì cho dereference?

**Đáp án:** **Negative** cho NPE tại `length()`; đường null đã return. Một warning ở đó sẽ là FP nếu đúng source, scope và rule.

### Bài C — Guard sau sử dụng

~~~java
static int run(String text) {
    int count = text.length();
    return text == null ? -1 : count;
}
~~~

**Đáp án:** **Positive**. Nếu text null, lệnh đầu tiên đã ném exception; kiểm tra sau không bảo vệ được dereference.

### Bài D — Short circuit

~~~java
static boolean run(String text) {
    return text == null || text.length() > 0;
}
~~~

**Hỏi:** Có NPE ở `length()` do null không?

**Đáp án:** **Không**, vì với null thì `||` ngừng sau vế trái true. Đây là negative cho thuộc tính ấy.

### Bài E — Taint và trim

~~~java
String sql = "SELECT id FROM users WHERE name = '" +
        requestName.trim() + "'";
statement.executeQuery(sql);
~~~

**Đáp án:** Với `requestName` là untrusted source, đây là **positive** SQL injection; `trim()` không tách dữ liệu khỏi cú pháp SQL.

### Bài F — PreparedStatement

~~~java
PreparedStatement ps =
        connection.prepareStatement(
                "SELECT id FROM users WHERE name = ?");
ps.setString(1, requestName);
ps.executeQuery();
~~~

**Đáp án:** **Negative** cho SQL injection qua giá trị `requestName` trong placeholder, theo giả định API JDBC và contract thông thường. Một test hoàn chỉnh nên đóng resource và biên dịch với đúng imports/caller.

### Bài G — Last assignment

~~~java
String sql = requestSql;
sql = "SELECT id FROM public_items";
statement.executeQuery(sql);
~~~

**Đáp án:** **Negative** cho source-to-sink taint từ `requestSql` tại call này. Nếu scanner báo, kiểm tra flow sensitivity.

### Bài H — Exception path

~~~java
InputStream in = Files.newInputStream(path);
int value = in.read();
in.close();
return value;
~~~

**Đáp án:** **Boundary-positive** cho resource leak nếu `read()` ném trước `close()`. Có lời gọi close trên đường bình thường không có nghĩa mọi đường đều đóng.

### Bài I — Hai object

~~~java
Box first = new Box();
Box second = new Box();
second.value = input;
first.value = "SELECT id FROM public_items";
statement.executeQuery(first.value);
~~~

**Đáp án:** **Negative** cho taint từ input tới sink này. Hai allocation sites độc lập; nếu scanner hợp heap quá rộng có thể sinh FP.

### Bài J — Số học biên

~~~java
static int run(int divisor) {
    if (divisor < 0) {
        return 0;
    }
    return 10 / divisor;
}
~~~

**Đáp án:** **Positive** cho possible division by zero vì `divisor == 0` không bị guard loại.

### Bài K — Scanner bị skip

Một negative fixture không có finding, nhưng scanner log ghi `SKIPPED` và `analyzed_files=0`.

**Đáp án:** **INCOMPLETE**, không phải TN/test pass. Rule chưa thực sự được kiểm thử.

### Bài L — Chỉ assert warning count

Fixture có hai sink: một truy vấn hằng và một truy vấn chứa input không tin cậy. Tool tạo **một** finding tại truy vấn hằng, không báo ở truy vấn nguy hiểm. Test chỉ assert `warnings == 1`.

**Đáp án:** Test **không đạt về mặt ngữ nghĩa** dù count đúng: có một FP và một FN theo site. Phải assert từng vị trí và đường dữ liệu.

### Bài M — Annotation thiếu contract

Fixture gọi `directory.lookup(id).length()` với interface trả `String`, không implementation và không nullness contract.

**Đáp án:** **Chưa đủ ground truth** để chấm positive/negative về lỗi runtime. Cần cung cấp contract nullable đã xác minh hoặc implementation có đường trả null, hoặc đổi mục tiêu thành test handling of unknown calls.

### Bài N — Mutation kiểm tra guard

Một rule từng phát NPE khi guard có `if (value == null) return;`. Sau khi sửa rule, warning biến mất.

**Hỏi:** Cần thêm fixture gì?

**Đáp án:** Giữ negative có guard, **positive bỏ guard**, và boundary-positive guard đặt sau dereference để chắc rule không bị tắt hoặc mất khả năng phát hiện thật.

### Bài O — Precision và recall

Một tập đánh giá theo rule-site có `TP=18`, `FP=6`, `FN=3`.

**Đáp án:** Precision = `18/(18+6)=75%`. Recall = `18/(18+3)≈85,7%`. Các chỉ số chỉ phản ánh **tập có ground truth** và cách matching tương ứng; không suy chúng đại diện cho mọi dự án.

### Bài P — Cặp fixture tự thiết kế

**Yêu cầu:** Viết một cặp positive/negative cho SQL identifier injection qua `ORDER BY`, chỉ đổi cách chọn tên cột.

**Gợi ý đáp án:** Positive ghép trực tiếp `requestSort` vào `ORDER BY`; negative chọn một hằng `"name"` hoặc `"id"` bằng allowlist rõ, từ chối các giá trị khác. Cả hai dùng cùng SQL sink, rule, source model và source set. Kỳ vọng positive có finding, negative không có finding của rule identifier injection.

## 28. Checklist trước khi chấp nhận một rule test

1. **Thuộc tính cần kiểm tra là gì?** Không chỉ tên rule mà có điều kiện vi phạm và hợp đồng.
2. **Fixture có biên dịch hợp lệ với Java version và dependencies đã định không?**
3. **Ground truth được xác minh độc lập** với output của scanner không?
4. **Positive và negative có khác đúng một yếu tố chính** khi dùng để so sánh không?
5. **Có một primary site rõ ràng?** Nếu nhiều site thì từng site có assertion riêng?
6. **Source/sink/entry point** có được tool nhận diện theo cấu hình không?
7. **Có guard, overwrite, alias, exception hoặc call context** nào có thể làm đổi kết luận không?
8. **Boundary cases** đã xét null/empty, giá trị cận, branch order, loop và overflow chưa?
9. **Runner có kiểm tra scan completeness** và rule enabled trước khi so finding không?
10. **Oracle match rule ID/location/flow đủ mạnh** nhưng không giòn vì message/line drift quá mức?
11. **Có positive control khi sửa FP và negative control khi sửa FN?**
12. **Có quản lý fixture ID, scanner version, rule profile và Java toolchain** để tái hiện không?
13. **Regressions có được thêm sau mỗi bug rule có nhân chứng** không?
14. **Khi baseline/oracle đổi, có review lý do** thay vì tự chấp nhận output mới không?
15. **CI báo riêng PASS, FAIL và INCOMPLETE**, không gọi scanner error là negative pass?

## 29. Ghi nhớ

- **Positive fixture** chứa một vi phạm đã xác minh và kỳ vọng rule báo; **negative fixture** không có vi phạm thuộc loại đó và kỳ vọng rule im lặng; **boundary fixture** kiểm tra ranh giới nhưng vẫn cần oracle dương hoặc âm.
- **Positive/negative là thiết kế bài test; TP/FP/FN/TN là kết quả so scanner với ground truth.** Không dùng output của scanner để tự xác định oracle.
- **Mỗi cặp mẫu nên khác một yếu tố chính:** guard trước/sau dereference, taint bị gán đè, `trim()` so với `PreparedStatement`, alias cùng/khác object, `close` trên đường bình thường/exception.
- **Những thuộc tính liên phương thức và library model** cần source/sink contracts, possible callees, classpath và version rõ ràng; thiếu chúng có thể là lỗi setup hoặc khoảng trống capability.
- **Rule tests cần kiểm tra đúng rule, vị trí và đường dữ liệu**, không chỉ số warning. Một FP ở sink A không thể bù cho FN ở sink B.
- **Đọc lại scanner status và phạm vi:** skipped, timeout, missing file hoặc parse failure phải là **INCOMPLETE**, không phải negative pass.
- **Mutation và metamorphic tests** giúp chống overfit; mỗi lần sửa FP phải giữ positive control, và mỗi lần sửa FN phải giữ negative control.
- Trong **IDE, build và CI**, một bộ kiểm thử rule có giá trị khi nó **tái hiện được, có ground truth, có mẫu biên và được chạy đầy đủ trên đúng source/bytecode**, chứ không chỉ tạo một báo cáo ít cảnh báo.
