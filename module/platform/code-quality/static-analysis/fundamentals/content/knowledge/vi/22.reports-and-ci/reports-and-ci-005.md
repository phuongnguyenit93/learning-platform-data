# Xử lý riêng lỗi công cụ, phân tích không đầy đủ và vi phạm luật

> **Bối cảnh:** Bài học thuộc chương **Báo cáo và CI** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun cung cấp kiến thức về phân tích tĩnh Java từ mã nguồn và bytecode, CFG, luồng dữ liệu, diễn giải trừu tượng đến quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời hướng dẫn đọc cảnh báo, nhận diện false positive và đưa công cụ vào IDE, build, CI. Bài này tập trung vào cách **đọc và xử lý đúng ba nhóm kết quả khác bản chất**: lỗi khi chạy công cụ, phân tích chưa đầy đủ và phát hiện vi phạm quy tắc.

**Thông điệp chính:** Một pipeline có thể **chạy công cụ thành công nhưng phát hiện lỗi mã nguồn**; có thể **chạy được nhưng chỉ phân tích một phần**; và có thể **thất bại trước khi tạo ra bất kỳ bằng chứng nào về mã**. Ba tình huống đòi hỏi các hành động khác nhau. Đừng đánh đồng “không có finding” với “đã phân tích đầy đủ và an toàn”.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tool execution error**, **incomplete/unknown analysis**, **rule violation** và **quyết định quality gate**.
2. Nhận diện những kiểu lỗi vận hành của scanner: thiếu executable, cấu hình sai, JDK không tương thích, thiếu quyền, report lỗi định dạng, plugin không chạy, dịch vụ ngoài không sẵn sàng.
3. Xác định phạm vi đã và chưa được quét khi thiếu dependency/classpath, gặp classfile mới, timeout, bộ nhớ không đủ hoặc giới hạn call graph.
4. Tách **kết quả kỹ thuật** khỏi **chính sách tổ chức**: rule severity, baseline, suppression, accepted risk và gate pass/fail.
5. Triage ví dụ Java về null dereference, SQL injection qua nhiều lớp và resource lifecycle mà không nhầm FP với thiếu phân tích.
6. Thiết kế báo cáo CI lưu trạng thái chạy, completeness, findings, provenance, exclusions và thông tin phục hồi.
7. Xây quy trình xử lý **retry đúng chỗ**, **không fail-open vô ý** và **waiver có trách nhiệm**.
8. Viết ma trận quyết định, checklist và kiểm thử tích hợp để bảo đảm CI không biến lỗi scanner thành “0 issue”.

## 2. Ba loại thông tin phải phân biệt trước tiên

### 2.1. Lỗi công cụ (*tool execution failure*)

Một lỗi công cụ xảy ra khi một thành phần cần thiết của quá trình quét không thể hoạt động đúng theo hợp đồng vận hành.

Ví dụ:

- Không tìm được executable hoặc plugin scanner;
- Cấu hình rule sai cú pháp;
- JDK chạy analyzer không tương thích;
- Plugin ném exception nội bộ;
- Không đọc được input vì quyền file;
- Không liên hệ được dịch vụ phân tích bắt buộc;
- Không ghi được báo cáo theo định dạng yêu cầu.

Điều **không được kết luận**: “Không có lỗi mã nguồn”. Scanner có thể **chưa hề đánh giá** thuộc tính nào.

### 2.2. Phân tích không đầy đủ (*incomplete/unknown*)

Scanner có thể bắt đầu và thậm chí tạo findings, nhưng **một phần phạm vi hoặc một đường suy luận cần thiết chưa được phân tích đủ**.

Ví dụ:

- Một module bị skip vì classfile version chưa được hỗ trợ;
- Thiếu bytecode của dependency, khiến một lời gọi quan trọng chưa giải được;
- Phân tích liên phương thức dừng khi vượt call-depth;
- Symbolic execution vượt giới hạn thời gian/path budget;
- Một số file được exclude không chủ ý;
- Một detector trả `unknown` cho đoạn cần library summary.

Điều **không được kết luận**: “Những vùng chưa quét đều an toàn”. Cũng không được tự kết luận mọi finding trong vùng đã quét đều vô giá trị: **partial scan vẫn có thể phát hiện lỗi thật**.

### 2.3. Vi phạm luật (*rule finding*)

Một rule sau khi được áp dụng vào vùng mã đã phân tích có thể phát hiện:

- Dereference của giá trị có thể `null`;
- Resource không được đóng trên một đường thoát;
- Dữ liệu chưa tin cậy đến SQL sink;
- Rule style hoặc cấu trúc bị vi phạm.

Finding có thể là:

- **True positive:** trường hợp vi phạm thực sự theo property/policy;
- **False positive:** detector báo dù đường vi phạm không khả thi hoặc rule hiểu sai ngữ cảnh;
- **Potential/inconclusive:** cần thêm thông tin để xác minh.

Điều **không được kết luận**: “Có finding tức công cụ bị lỗi”. Công cụ có thể vận hành đúng khi tìm ra bug và trả quality gate **FAIL**.

### 2.4. Sơ đồ tách nhóm

```mermaid
flowchart TD
    A["Chạy scanner trên artifact được chỉ định"] --> B{"Scanner có thực thi được?"}
    B -->|"Không"| C["Tool failure: chẩn đoán môi trường, cấu hình, plugin"]
    B -->|"Có"| D{"Phạm vi dự kiến có được phân tích đủ?"}
    D -->|"Không"| E["Incomplete/unknown: xác định vùng và nguyên nhân"]
    D -->|"Có"| F["Complete under declared model"]
    E --> G["Giữ findings đã có + khai báo khoảng trống"]
    F --> H["Đọc findings theo rule"]
    G --> H
    H --> I{"Findings vi phạm chính sách gate?"}
    I -->|"Có"| J["Policy decision: block hoặc phê duyệt ngoại lệ"]
    I -->|"Không"| K["Policy decision: pass trong phạm vi đã xác minh"]
```

Sơ đồ mô tả ý tưởng. Một sự cố công cụ cũng có thể xảy ra **sau khi một số module đã được phân tích**. Khi đó cần bảo toàn cả **findings đã thu được** lẫn thông tin “run thất bại/không hoàn tất”; không buộc một run vào đúng một nhãn duy nhất.

## 3. Tách sự thật kỹ thuật và quyết định của CI

Một thiết kế báo cáo tốt có ít nhất bốn chiều:

| Chiều | Nội dung | Ví dụ |
| --- | --- | --- |
| **Execution** | Thành phần scanner/collector có chạy thành công không? | `success`, `failed`, `not_started` |
| **Completeness** | Những module, rule và đường phân tích bắt buộc có được xử lý đầy đủ trong mô hình không? | `complete`, `partial`, `unknown` |
| **Findings** | Những rule nào tạo finding? Đã được triage chưa? | 2 High, 4 Medium, 1 FP đã xác minh |
| **Policy decision** | Tổ chức cho phép merge/release hay yêu cầu xử lý? | `pass`, `block`, `manual_review` |

Không thể chỉ dùng một biến `status = PASSED` thay cho cả bốn chiều.

### 3.1. Cùng một tập finding, nhiều trạng thái CI

| Execution | Completeness | Finding | Quyết định có thể hợp lý |
| --- | --- | --- | --- |
| Thành công | Đầy đủ theo phạm vi | Không finding làm fail gate | Pass có điều kiện theo rule/scope |
| Thành công | Đầy đủ | Có High thuộc policy block | Block để sửa/triage |
| Thành công | Một phần | Không có finding | Hold/manual review; không coi là sạch |
| Thành công | Một phần | Có High | Giữ High và báo phạm vi thiếu; thường block |
| Thất bại | Không có kết quả hợp lệ | Không có report | Sửa tool/CI, rerun; không pass do đếm 0 |
| Thất bại ở cuối | Một phần đã có report | Có findings | Giữ bằng chứng và xử lý run thất bại riêng |

Quyết định cuối cùng phụ thuộc **criticality, release policy, scope bắt buộc và waiver**, không có một ngưỡng chung cho mọi dự án.

### 3.2. “Complete” cũng luôn có điều kiện

Ngay cả khi scanner ghi **complete**, cần đọc đúng phạm vi:

```text
Complete for:
  selected modules
  enabled rules
  resolved dependencies
  configured source/bytecode inputs
  analysis assumptions and budgets
```

“Complete trong scope” **không có nghĩa** chứng minh toàn bộ Java application không có mọi lỗ hổng. Scanner có thể không có rule cho một yêu cầu nghiệp vụ, hoặc không mô hình hóa runtime-generated code ngoài phạm vi đã công bố.

## 4. Lỗi công cụ: phân nhóm nguyên nhân thay vì đếm finding

### 4.1. Lỗi cấu hình

Ví dụ giả định:

```text
ERROR: Rule configuration could not be parsed
Key: ruleSet.path
Reason: missing required file
```

Đây là **tool/configuration error**, không phải violation của source Java. Không được tạo báo cáo giả `0 issues` rồi cho gate pass.

Cách xử lý:

1. Xác nhận đường dẫn config và version schema;
2. Kiểm tra file có nằm trong workspace/runner đúng không;
3. Kiểm tra plugin/rule pack có tương thích;
4. Sửa config, lưu version thay đổi;
5. Chạy lại scanner trên **cùng artifact** nếu mục tiêu là so sánh.

### 4.2. Lỗi chạy trên JDK không phù hợp

Ví dụ:

```text
Analyzer cannot start on the configured Java runtime
```

Đây là **runtime compatibility** của scanner. Nó khác lỗi “scanner chạy được nhưng không phân tích được classfile target của ứng dụng” ở phần sau.

Cần tách:

- JVM chạy CLI/plugin;
- Java toolchain compile project;
- Source language level;
- Classfile major version;
- JVM production.

**Không suy rằng `java -version` trong terminal phản ánh mọi lớp phiên bản**, vì Maven/Gradle có thể chọn toolchain khác và CI dùng nhiều bước.

### 4.3. Lỗi quyền/truy cập tài nguyên

Scanner không đọc được JAR hoặc không ghi được output report:

```text
ERROR: Access denied when reading application.jar
ERROR: Cannot write analysis report
```

Đây là sự cố hạ tầng hoặc cấu hình quyền. Đừng suppress một rule để làm run “thành công”; sửa quyền và bảo đảm nguồn artifact đúng.

### 4.4. Lỗi nội bộ hoặc dịch vụ ngoài

Một exception nội bộ, API server unavailable hoặc network timeout có thể làm scanner dừng. Một số hệ thống tự chạy local, một số cần server; phải xác định **mức độ phụ thuộc dịch vụ** và chế độ offline nếu có.

### 4.5. Lỗi xuất/đọc báo cáo

Ngay cả khi engine đã tìm được findings, bước tạo hoặc import report bị lỗi có thể khiến dashboard không hiển thị chúng.

Cần phân biệt:

```text
Analysis engine completed?  YES
Report file generated?      NO / corrupted
CI consumer imported data?  NO
Policy gate evaluated?      NO
```

Đây là **pipeline/reporting failure**, không phải “không có violations”. Nên bảo toàn log engine và artifact tạm (theo chính sách bảo mật), rồi sửa bước export/import.

## 5. Phân tích không đầy đủ: phạm vi nào đã bị mất?

### 5.1. Thiếu classpath và dependency

Java scanner cần biết những implementation và hợp đồng method liên quan. Nếu thiếu `library.jar`:

- Call graph có thể không resolve đích gọi;
- Return/exception/side effect trở thành unknown;
- Một đường taint liên phương thức có thể đứt;
- Một số checker đưa kết quả bảo thủ, gây false positive;
- Một số checker quá lạc quan, bỏ sót lỗi thật.

Không có một hậu quả cố định cho mọi engine. Phải đọc cách công cụ mô hình hóa **unresolved calls**.

### 5.2. Bytecode không được hỗ trợ

Một scanner đọc được Java source nhưng không hỗ trợ classfile major version mới ở dependency hoặc output. Nó có thể:

- Báo lỗi và dừng toàn run;
- Bỏ qua class không đọc được và tiếp tục;
- Hỗ trợ một phần nhưng đánh dấu giới hạn;
- Cho kết quả không hợp lệ nếu phần lỗi bị che giấu.

Nếu class bị skip có chứa source/sink bảo mật hoặc logic domain, không thể xem những đường đó được phân tích đầy đủ.

### 5.3. Giới hạn phân tích

Các engine có thể đặt giới hạn:

- Thời gian tối đa;
- Bộ nhớ;
- Số nhánh/path cần xét;
- Độ sâu lời gọi;
- Số ngữ cảnh phân tích;
- Số vòng lặp/số lần solver;
- Số object/field/points-to relations.

Khi hết ngân sách, **trạng thái chưa biết** nên được giữ rõ. Nếu analyzer có chiến lược xấp xỉ bảo thủ, nó có thể vẫn phát hiện một số vấn đề nhưng tăng cảnh báo dư; nếu bỏ hẳn đường cần xét, có thể tạo false negative.

### 5.4. Exclusion có chủ ý và ngoài ý muốn

Không phải mọi file bị exclude đều là lỗi. Ví dụ một style rule có thể không áp dụng cho generated code. Nhưng nếu loại một module xử lý SQL sink hoặc authorization, quality gate cần ghi rõ **đã mất loại kiểm tra nào**.

Một exclusion được cho phép bởi policy vẫn là **giới hạn phạm vi**. Không nên ẩn nó khỏi báo cáo khi kết luận về release.

### 5.5. Partial scan có thể đồng thời phát hiện bug thật

Giả sử:

```text
web-api: complete, 1 SQL injection finding
domain-core: complete, 0 finding
data-access: partial, 12 unresolved calls
batch-import: skipped, unsupported classfile
```

Không nên chọn một trong hai câu cực đoan:

- “Tất cả kết quả đều vô giá trị vì scan partial”;
- “Có 1 finding nên phần còn lại an toàn”.

Kết luận đúng: **Một finding cần xử lý đã được phát hiện trong vùng được phân tích; đồng thời các vùng partial/skipped vẫn chưa có bảo đảm**.

## 6. Vi phạm rule: đừng nhầm với lỗi scanner

Một **rule finding** là sản phẩm của analyzer trong quá trình đọc code. Nếu tool hoàn tất và báo bug thật, đó có thể là kết quả hoạt động **đúng như mong muốn**.

### 6.1. Ví dụ Java: null dereference thật

```java
import java.util.Map;

final class DisplayNameService {
    static int length(Map<String, String> fields) {
        String displayName = fields.get("displayName");
        return displayName.length();
    }
}
```

Giả định `fields != null`. Với `fields = Map.of()`, `Map.get("displayName")` trả `null` và `length()` ném `NullPointerException`.

Một rule nullability có thể báo:

```text
Finding: POSSIBLE_NULL_DEREFERENCE
Source: Map.get("displayName")
Sink: displayName.length()
Condition: key may be absent
```

Đây là **một ví dụ finding có cơ sở kỹ thuật**. Nếu yêu cầu nghiệp vụ cho phép thiếu displayName, code cần fallback hoặc result type phù hợp. Nếu trường bắt buộc, cần validation và phản hồi lỗi rõ ràng tại API boundary.

### 6.2. Sửa theo hợp đồng, không chỉ làm scanner im lặng

Nếu contract nói “thiếu tên thì hiển thị `Khách`”:

```java
import java.util.Map;
import java.util.Objects;

final class SafeDisplayNameService {
    static String displayName(Map<String, String> fields) {
        Objects.requireNonNull(fields, "fields");
        String value = fields.get("displayName");
        if (value == null || value.isBlank()) {
            return "Khách";
        }
        return value;
    }
}
```

`String.isBlank()` yêu cầu Java 11 trở lên. Nếu hợp đồng nói thiếu tên là lỗi đầu vào, hành vi trả `"Khách"` lại có thể **sai nghiệp vụ**; cần ném hoặc trả lỗi miền thích hợp.

### 6.3. Cảnh báo vẫn có thể là false positive

```java
static int safeLength(boolean enabled) {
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

Ở đây điều kiện `enabled` không thay đổi. Trên mọi đường tới `length()`, `value == "ready"`. Một analyzer path-insensitive có thể gộp hai nhánh rồi báo NPE giả.

**Cách phân loại:** Đây có thể là **technical false positive** nếu xác nhận đúng source/bytecode và các giả định hiện hành. Không phải tool execution failure hoặc incomplete scan chỉ vì một rule báo dư.

### 6.4. Cảnh báo style khác lỗi runtime

Rule nói thiếu Javadoc ở method private có thể là **vi phạm style rule thực sự** nhưng không là crash hay lỗ hổng. Nếu policy nhóm không yêu cầu điều đó, có thể là **policy mismatch**. Không coi style issue là lỗi hạ tầng; cũng không coi nó là bug runtime.

## 7. Phân biệt true positive, false positive, unknown và accepted risk

| Nhóm | Cơ sở phân loại | Hướng xử lý |
| --- | --- | --- |
| **True positive** | Có đường khả thi vi phạm property/policy | Sửa và kiểm thử; ưu tiên theo tác động |
| **False positive** | Có chứng cứ đường cảnh báo không khả thi hoặc model áp dụng sai | Cải thiện model, suppress hẹp có lý do |
| **Potential issue** | Đường đáng nghi nhưng chưa có bằng chứng đủ mạnh | Triage thêm, kiểm tra caller/guard/heap |
| **Unknown/incomplete** | Thiếu model, input, budget hoặc kết quả phân tích | Bổ sung dữ liệu/chạy lại hoặc chấp nhận giới hạn có phê duyệt |
| **Policy mismatch** | Detector đúng rule nhưng rule không phù hợp chính sách | Điều chỉnh rule profile/gate |
| **Accepted risk** | Vấn đề thật nhưng tổ chức chấp nhận có điều kiện | Owner, lý do, thời hạn, biện pháp bù trừ |
| **Tool failure** | Quá trình scan không vận hành thành công | Sửa scanner, environment, output hoặc import report |

**Không được dùng `false positive` để ghi cho một vùng chưa được quét**. FP là kết luận về một finding cụ thể theo một property; vùng unknown chưa đủ bằng chứng để kết luận an toàn.

## 8. Ví dụ Java liên phương thức: taint khi thiếu một module

Một hệ thống đơn giản:

```text
HTTP request
  -> Controller
  -> QueryHelper.build
  -> Repository.execute
  -> JDBC Statement.executeQuery
```

Ví dụ code giả định có các thành phần tương ứng:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class QueryHelper {
    static String build(String userName) {
        return "SELECT id FROM users WHERE name = '" + userName + "'";
    }
}

final class Repository {
    static void execute(Connection connection, String sql)
            throws SQLException {
        try (Statement statement = connection.createStatement();
             ResultSet results = statement.executeQuery(sql)) {
            while (results.next()) {
                System.out.println(results.getInt(1));
            }
        }
    }
}
```

Tầng web (cần dependency Servlet tương ứng):

```java
static void handle(
        jakarta.servlet.http.HttpServletRequest request,
        java.sql.Connection connection)
        throws java.sql.SQLException {
    String userName = request.getParameter("name");
    String sql = QueryHelper.build(userName);
    Repository.execute(connection, sql);
}
```

**Theo policy SQL injection**, đường trên đưa dữ liệu do client điều khiển vào cú pháp SQL bằng phép nối chuỗi. Nếu analyzer có đủ source/sink models và classpath, nó có thể cảnh báo.

### 8.1. Khi một module bị thiếu

Giả sử scanner chỉ quét tầng web và service nhưng **không có implementation của `QueryHelper` hoặc `Repository`**.

Những trường hợp có thể xảy ra:

1. Engine báo unresolved call, không thể xác nhận sink;
2. Engine dùng summary biết return phụ thuộc đối số và downstream sink;
3. Engine giữ unknown một cách bảo thủ;
4. Engine bỏ qua đường và không báo (nguy cơ false negative).

**Đọc trạng thái của engine trước khi đánh giá**. Kết quả “không có SQL injection finding” trong trường hợp thiếu module không chứng minh SQL an toàn.

### 8.2. Một negative case dùng API an toàn

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeRepository {
    static void search(Connection connection, String userName)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, userName);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getInt(1));
                }
            }
        }
    }
}
```

`userName` vẫn không đáng tin về nguồn gốc, nhưng được bind thành **value**, không ghép vào syntax SQL. Nếu checker báo SQL injection ở case này, cần xem library model, vị trí sink hoặc tác dụng của các wrapper khác. Không nên lập tức tắt rule toàn dự án.

### 8.3. Hai loại thiếu thông tin không giống nhau

- **Thiếu source model**: không biết `request.getParameter` là source thuộc policy.
- **Thiếu propagation/callee model**: biết source nhưng không theo được dữ liệu tới sink.

Cả hai đều có thể gây false negative, nhưng hướng sửa khác nhau: cấu hình source/sink hoặc cung cấp bytecode/summary cho callee.

## 9. Lưu ý mức độ hỗ trợ và giới hạn Java

Scanner có thể vận hành tốt trên một tập Java class nhưng thiếu mô hình cho:

- Reflection, proxy hoặc runtime class loading;
- Lambdas/callbacks và dynamic dispatch;
- Native methods/JNI;
- Java modules và classpath/module path;
- Bytecode sinh từ các ngôn ngữ JVM khác;
- Multi-release JAR chọn class khác nhau theo runtime;
- Code sinh bởi annotation processors hoặc biến đổi sau compile;
- Concurrent access và Java Memory Model;
- External services và thư viện chưa có summary.

Một **tool run success** không ngụ ý những điểm trên đã được phân tích đầy đủ. Thư mục chứa class không bị scanner lỗi parser cũng không đảm bảo tất cả các lời gọi và side effects đã được mô hình chính xác.

### 9.1. Ví dụ virtual call

```java
interface NameProvider {
    String read();
}

static int length(NameProvider provider) {
    String name = provider.read();
    return name.length();
}
```

Nếu implementation của `NameProvider` có thể trả `null`, NPE có thể xảy ra. Nếu analyzer chỉ biết interface mà không resolve được implementation, đường return có thể cần coi `MaybeNull/Unknown` tùy contract. Coi return chắc chắn non-null không có căn cứ có thể bỏ sót bug.

### 9.2. Ví dụ concurrency

```java
final class SharedState {
    static String message = "ready";

    static int length() {
        return message.length();
    }

    static void clear() {
        message = null;
    }
}
```

Hai thread truy cập/ghi field static không đồng bộ có thể làm `length()` dereference null, tùy thứ tự thực thi được cho phép. Một nullness checker chỉ phân tích single-threaded không tự chứng minh tính an toàn dưới concurrency. Cần đọc công bố về thread modeling trước khi lấy “không finding” làm bằng chứng.

## 10. Một lần quét có thể tạo **cả findings và incomplete status**

Đây là trường hợp quan trọng dễ bị pipeline xử lý sai nhất:

```text
Run ID: scan-42
Execution: success at analyzer process level
Analysis completeness: partial

Modules:
  api:        complete
  core:       complete
  repository: partial (missing dependency model)
  batch:      skipped (unsupported bytecode)

Findings:
  - High: possible SQL injection in api->repository flow
  - Medium: possible NPE in core

Unknown:
  - 3 unresolved external calls in repository
  - batch module not analyzed
```

**Kết luận đúng:**

- Có **hai finding** cần triage theo property/rule;
- Một phần repository và toàn bộ batch **chưa được đánh giá đủ**;
- Nếu gate yêu cầu quét đầy đủ mọi module critical, chưa đủ điều kiện pass;
- Nếu không có thêm findings sau những module đã kiểm tra, không được viết “0 risks remaining”.

### 10.1. Dữ liệu có thể bị mất nếu chỉ nhìn exit code

Một wrapper tự viết:

```text
if command exits with code 0:
    report "PASS"
else:
    report "FAIL"
```

là **không đủ** vì mỗi sản phẩm định nghĩa exit code khác nhau: code khác 0 có thể biểu thị tool error, số violations vượt ngưỡng, lỗi cấu hình hoặc lỗi policy. Code 0 có thể chỉ biểu thị CLI hoàn tất, không bảo đảm mọi rule đã chạy hoặc không issue.

Không được tự áp đặt sơ đồ `0=clean; 1=bug; 2=tool error` lên tất cả công cụ. Phải đọc hợp đồng exit code của **phiên bản scanner/CLI/plugin đang dùng**.

### 10.2. Khi engine chết giữa chừng

Nếu scanner đã tạo report tạm với một số findings rồi bị lỗi:

- Giữ findings như **dữ liệu chẩn đoán**, nhưng ghi run incomplete/failed;
- Không coi report tạm là danh sách đầy đủ;
- Kiểm tra report có cấu trúc hợp lệ và có thể truy về artifact/version không;
- Sửa lỗi rồi rerun, không chỉ gộp findings và bỏ cờ thất bại.

## 11. Một mô hình dữ liệu báo cáo tốt

Báo cáo nội bộ (định dạng **minh họa**, không phải schema chuẩn của công cụ) có thể tách:

```json
{
  "runId": "example-run",
  "artifact": {
    "sourceRevision": "example-commit",
    "binaryDigest": "sha256:example-placeholder"
  },
  "scanner": {
    "engineVersion": "example-version",
    "rulesetVersion": "example-ruleset",
    "configDigest": "example-config-hash"
  },
  "execution": {
    "status": "success",
    "toolErrors": []
  },
  "analysis": {
    "status": "partial",
    "requiredModules": 4,
    "analyzedModules": 3,
    "skippedModules": ["batch"],
    "unknownCalls": 3
  },
  "findings": [
    {
      "ruleId": "POSSIBLE_SQL_INJECTION",
      "severity": "high",
      "reviewStatus": "needs-review"
    }
  ],
  "gate": {
    "decision": "manual-review",
    "reason": "required module was skipped"
  }
}
```

Giá trị `sha256:example-placeholder` **không phải digest hợp lệ để dùng trong thực tế**. Khi chạy pipeline thật phải ghi hash bytes thực, version, rule profile và scope.

### 11.1. Các trường cần giữ ngoài UI dashboard

- **Identity:** commit, build job, artifact path/digest;
- **Tool:** engine, plugin, JDK, ruleset/config, model versions;
- **Execution:** start/end, exit code thô, mapping theo vendor, logs lỗi;
- **Completeness:** required/processed/skipped modules, files/classes, unknowns, timeout;
- **Findings:** rule, location, trace/evidence, severity/confidence, fingerprint;
- **Triage:** TP/FP/unknown/policy mismatch, owner, expiry nếu waiver;
- **Gate:** điều kiện được áp dụng, kết quả và lý do.

**Đừng chỉ ghi tổng findings** rồi xóa thông tin về skipped components. Nó làm mất khả năng giải thích vì sao sau nâng cấp tool số cảnh báo thay đổi.

## 12. Thông báo trên dashboard và report máy đọc

Một hệ thống có thể tạo:

- Console logs;
- JSON/XML/HTML report riêng của tool;
- SARIF hoặc định dạng được CI platform hỗ trợ;
- Dashboard issue list và quality gate;
- Các cảnh báo trong IDE hoặc pull request annotations.

**Không phải mọi định dạng đều có trường tương đương nhau**, và một phép import có thể bỏ bớt thông tin tool failure/completeness. Ví dụ, nếu một định dạng mô tả findings nhưng một biến trạng thái bên ngoài ghi partial scan, pipeline phải **giữ cả hai**, không cho status biến mất khi chuyển định dạng.

### 12.1. Khi dùng SARIF hoặc định dạng chuẩn khác

Hãy kiểm tra tài liệu **schema/version và cách tool phát hành**:

- Findings nằm ở trường nào?
- Tool notifications và execution metadata có được ghi không?
- Có mô tả failed/partial runs được không?
- CI importer có giữ thông tin ấy hay chỉ hiện findings?
- Source locations có trùng đúng artifact/source revision không?
- Có phân biệt issue trong baseline và issue mới bằng fingerprint đúng không?

Không được suy từ việc report parse thành công rằng **toàn bộ vùng cần quét đã hoàn tất**.

## 13. Policy cho ba nhóm sự kiện trong CI

Một gợi ý cấu hình chính sách, không phải quy định bắt buộc:

| Nhóm | Hành động mặc định hợp lý | Ngoại lệ có thể xem xét |
| --- | --- | --- |
| **Scanner không chạy** | Block hoặc hold bước dùng scanner như điều kiện phát hành; sửa hạ tầng rồi rerun | Bypass được phê duyệt khi có kiểm soát bù trừ và giới hạn rủi ro |
| **Scanner chạy nhưng partial** | Giữ findings, đánh giá critical scope bị thiếu; hold nếu bắt buộc đầy đủ | Waiver theo module/rule, có thời hạn và bổ sung review |
| **Rule finding High/critical** | Triage, sửa hoặc block theo policy và exploitability | Accepted risk có chủ sở hữu, justification và expiry |
| **Rule finding style không thuộc gate** | Report/backlog mà không nhất thiết block release | Điều chỉnh rule profile nếu policy không áp dụng |
| **False positive đã chứng minh** | Suppress hẹp/cải thiện model | Không disable một rule rộng chỉ vì một FP |
| **Report import hỏng** | Xử lý như pipeline error, giữ artifact gốc | Import lại; không khai báo “0 issues” |
| **Không có finding, full scan hợp lệ** | Pass trong phạm vi rule/scope | Vẫn cần test/review đối với property không được kiểm tra |

### 13.1. Fail-closed và fail-open

- **Fail-closed:** khi kiểm soát bắt buộc không chứng minh được điều kiện, chặn thao tác hoặc giữ để đánh giá.
- **Fail-open:** cho phép tiếp tục khi scanner lỗi/unknown.

Trong các luồng release bảo mật quan trọng, fail-closed có thể là lựa chọn mặc định dễ quản lý hơn. Nhưng một tổ chức có thể có cơ chế **emergency release** hoặc waiver nếu đã đánh giá và chấp nhận rủi ro. Quan trọng là **có quyết định rõ, không phải do script vô tình nuốt exit code**.

### 13.2. Không dùng “suppress” để chữa tool error

Một suppression của rule **không thể sửa** plugin khởi động lỗi hoặc classfile parser không hỗ trợ. Nó chỉ có thể ẩn kết quả thuộc rule — thường làm tình hình khó quan sát hơn.

Khi analyzer lỗi hạ tầng, phải sửa **vận hành**; khi thiếu model, phải sửa **phân tích/phạm vi**; khi có violation, phải xử lý **code hoặc policy**.

## 14. Retry: chỉ đúng với một số lỗi

### 14.1. Lỗi tạm thời

Ví dụ service phân tích bắt buộc tạm thời không phản hồi hoặc artifact download bị gián đoạn. Một lần retry có giới hạn có thể phù hợp nếu:

- Operation idempotent hoặc an toàn để chạy lại;
- Input và configuration không thay đổi giữa lần chạy;
- Run mới có ID riêng và log đầy đủ;
- Có backoff và giới hạn số lần để tránh loop vô hạn.

### 14.2. Lỗi có tính quyết định

Các trường hợp sau **không tự hết** nhờ retry mù:

- Rule config sai cú pháp;
- Unsupported Java classfile version;
- Path trỏ tới tệp không tồn tại trong workspace;
- Thiếu license/edition hỗ trợ rule bắt buộc;
- Parse model không tương thích.

Cần sửa nguyên nhân rồi chạy lại.

### 14.3. Finding không phải lỗi cần retry

Một finding SQL injection hoặc NPE **không biến mất đúng cách** chỉ nhờ chạy scanner nhiều lần. Nếu cùng binary, rule và config mà finding lúc có lúc không, đó còn có thể là vấn đề **nondeterminism/scan completeness** cần điều tra, không phải lý do tự động coi một lần “pass” là đủ.

## 15. Phân biệt scanner CLI status với CI stage status

Trong pipeline có thể có ít nhất ba mã trạng thái:

1. **Process exit code** của scanner CLI;
2. **Build/task result** của Maven/Gradle hoặc wrapper;
3. **CI job/quality gate status** do chính sách tổ chức tính.

Chúng có thể không tương đương.

Ví dụ:

```text
Scanner engine:
  ran successfully; found 2 issues

Plugin task:
  failed because configured violation threshold reached

CI job:
  FAILED (policy gate)
```

Ở đây scanner **không bị lỗi vận hành**.

Tình huống khác:

```text
Scanner engine:
  crashed before analysis

Plugin task:
  failed to execute

CI job:
  FAILED (tool execution error)
```

Hai trường hợp đều hiện màu đỏ nhưng cần hành động khác nhau.

### 15.1. Khi nào màu xanh gây hiểu lầm?

```text
Scanner:
  failed to run

Shell wrapper:
  ignores child exit code

CI job:
  SUCCESS

Findings:
  no report imported
```

Đây là **báo cáo sai trạng thái**, không phải bằng chứng code sạch. Cần cấu hình wrapper/CI để **không mất lỗi từ scanner**, đồng thời lưu đúng error category.

### 15.2. Không tự giả định mã thoát cụ thể

Một số scanner coi violations làm process exit nonzero; công cụ khác luôn trả zero khi analysis hoàn tất và để quality gate quyết định riêng. Vì vậy:

- Phải đọc tài liệu exit-code của **chính tool/version/command đang dùng**;
- Không chuyển toàn bộ nonzero thành “code violation”;
- Không chuyển toàn bộ zero thành “zero issues”;
- Nếu có định dạng machine-readable cho run status và findings, ưu tiên dùng cùng với exit code.

## 16. Phác thảo bộ điều phối CI an toàn

Đây là **pseudocode vendor-neutral**, không phải script shell/Jenkins/GitHub Actions chạy trực tiếp:

```text
artifact = build(project, pinned_toolchain, resolved_dependencies)

if build.failed:
    record(status="BUILD_FAILURE")
    stop_release()

scan = run_analyzer(
    artifact=artifact,
    rules=pinned_rule_set,
    scope=required_modules,
    report=machine_readable
)

if scan.execution_failed:
    record(status="TOOL_FAILURE", logs=scan.logs)
    stop_or_approve_waiver()

validated = validate_report(scan.report)

if not validated:
    record(status="REPORT_FAILURE")
    stop_or_approve_waiver()

record_findings(validated.findings)

if scan.incomplete_for(required_security_scope):
    record(status="INCOMPLETE", gaps=scan.skipped_or_unknown)
    stop_or_approve_waiver()

decision = evaluate_policy(
    findings=validated.findings,
    baseline=approved_baseline,
    suppressions=reviewed_suppressions,
    thresholds=release_policy
)

if decision.blocks:
    record(status="RULE_VIOLATION_GATE")
    stop_release()

verify_deploy_artifact_digest(artifact)
record(status="PASSED_WITH_DECLARED_SCOPE")
```

**Điểm cần giữ:** Báo cáo findings không bị mất ngay cả khi cuối cùng pipeline blocked vì incomplete. Đồng thời, `stop_or_approve_waiver` là một cổng phê duyệt theo chính sách, **không phải tự động cho qua khi có lỗi**.

### 16.1. Một pipeline thật có thể phân tích theo nhiều bước

Ví dụ:

```text
checkout
  -> build & test
  -> source lint
  -> bytecode analyzer
  -> taint/full scan
  -> report collector
  -> policy evaluation
  -> artifact promotion
```

Mỗi bước có đầu vào, điều kiện hoàn tất và báo cáo riêng. **Source lint complete không thay thế taint scan incomplete**, và test pass không xóa SQL injection finding.

## 17. Maven/Gradle: tránh giả định plugin tự chạy

### 17.1. Maven

Một lệnh tham khảo:

```text
mvn clean verify
```

Lệnh này **không mặc định chạy mọi scanner**. Chỉ plugin execution/goals được cấu hình vào lifecycle hoặc được gọi trực tiếp mới thực thi.

Checklist:

- Goal scanner có thực sự chạy?
- Plugin/engine phiên bản nào?
- Nó cần chạy sau `compile` hay trực tiếp trên source?
- Input nằm trong `target/classes`, JAR hay source?
- Multi-module aggregator có quét các child modules?
- Report path đã tồn tại và không rỗng?
- Failure do build/test, scanner error hay threshold của findings?

### 17.2. Gradle

Ví dụ:

```text
./gradlew check
```

`check` có thể chạy các verification tasks **được gắn vào task graph**, không tự động gọi plugin chưa cấu hình.

Cần kiểm tra:

- Plugin/task đã được apply chưa;
- Task dependency có đảm bảo classfiles đã compile không;
- Source sets và generated code có được include;
- Java toolchain dùng để compile khác JVM chạy Gradle không;
- Cache có đúng keys và không dùng report cũ;
- Task `UP-TO-DATE` hoặc `SKIPPED` có hợp lệ theo metadata không;
- Output/error và report đã được capture.

### 17.3. Khi cần thử trên máy khác

Đừng chỉ chụp screenshot một PR xanh. Hãy lưu **lệnh, tool version, report, dependency snapshot và artifact hash** để đồng đội có thể tái hiện trong CI hoặc local.

## 18. Chạy trên đúng source và bytecode

Một ví dụ dễ nhầm:

```text
Source: GreetingService.java version B (đã thêm null guard)
Bytecode: target/classes/GreetingService.class version A (chưa guard)
Scanner: quét bytecode A, báo NPE
Reviewer: mở source B, không tìm thấy lỗi
```

Kết quả có thể là **version/artifact mismatch**, không phải false positive của rule.

Cần xác minh:

1. Git commit/working tree;
2. Build job và thời gian tạo binary;
3. Scanner thực sự đọc class/JAR nào;
4. `javap` trên đúng classfile khi cần;
5. Source line mapping (`LineNumberTable`) có khớp;
6. Artifact hash giữa scan và deploy;
7. Plugin/classpath/runtime loader có sử dụng class khác không.

### 18.1. Complete analysis của artifact sai vẫn không giúp release

Một run có thể complete và không findings trên JAR B, trong khi deployment chạy JAR A. Về mặt vận hành analyzer, run thành công; về quyết định release, **bằng chứng không áp dụng cho artifact đang chạy**.

Vì vậy quality gate cần ràng buộc **căn cước artifact**, không chỉ màu xanh.


## 19. Triage một run: làm việc theo thứ tự để không suy diễn sai

Có thể dùng một quy trình mười bước trên mọi hệ thống CI:

1. **Nhận dạng lần chạy:** Ghi run ID, commit, artifact digest, scanner version và thời điểm.
2. **Xác nhận scanner có thực thi:** Xem log khởi tạo, plugin/CLI invocation, resource access, process exit.
3. **Kiểm tra build đầu vào:** Source/bytecode đúng, classpath đầy đủ, JDK và plugins tương thích.
4. **Xác minh report:** File tồn tại, schema parse được, được tạo trong run hiện tại, không dùng cache stale.
5. **Đọc tính đầy đủ:** Module/file/class counts, skipped artifacts, unresolved calls, timeouts và các tùy chọn exclude.
6. **Giữ mọi findings hợp lệ:** Ngay cả khi partial, không xóa findings đã phát hiện.
7. **Triage rule findings:** Đọc rule, sink, source, path condition, API contract, runtime semantics và các guard.
8. **Áp dụng release policy:** Baseline, severity, mức độ critical, suppressions đã duyệt, waiver và ngưỡng.
9. **Chỉ ra hành động khôi phục:** Sửa tool, mở rộng scan, sửa code, sửa model hoặc đánh giá nghiệp vụ.
10. **Lưu bằng chứng:** Kết luận/owner, test, ticket, tool/version/config và trạng thái sau rerun.

### 19.1. Không quyết định từ một thông báo cuối cùng

Ví dụ CI chỉ in:

```text
Job failed: static-analysis
```

Chưa thể biết do:

- Không khởi động được JVM của scanner;
- Không resolve được dependencies;
- Có 2 High findings vượt ngưỡng;
- Báo cáo output bị lỗi quyền ghi;
- Một module không được quét nên gate bắt buộc fail;
- Build unit tests thất bại trước khi scan.

Cần đọc **step logs và contracts** của scanner/plugin, không gộp tất cả vào “tool lỗi”.

### 19.2. Khi triage khó tái hiện

Nếu local scan pass nhưng CI fail, so sánh:

```text
- Git revision và uncommitted files
- JDK runtime/toolchain, classfile target
- Scanner/plugin/rule pack versions
- Classpath, dependency versions
- Profiles và exclusions
- Limits: timeout, memory, call-depth
- Artifact scanned, generated code
- Cache, report path, baseline
- Operating system/container và environment
```

Khác biệt finding có thể do **đầu vào hoặc model khác nhau**, không nhất thiết scanner nondeterministic.

## 20. Ba kịch bản CI minh họa

### 20.1. Kịch bản A — Scanner chạy đúng và phát hiện lỗi thật

```text
Build: SUCCESS
Scanner execution: SUCCESS
Analysis: COMPLETE for required modules
Findings: 1 High POSSIBLE_NULL_DEREFERENCE
Gate policy: block on new High
CI decision: BLOCK
```

**Đọc đúng:** Đây là một *gate violation*, không phải tool failure. Kỹ sư cần xác minh NPE ở đúng artifact, sửa code hoặc chứng minh FP; không cần cài lại plugin chỉ vì job đỏ.

### 20.2. Kịch bản B — Scanner lỗi trước khi hoàn tất

```text
Build: SUCCESS
Scanner execution: FAILED
Reason: cannot load rule configuration
Analysis: NOT COMPLETED
Findings: NOT AVAILABLE
Gate: NOT EVALUATED
CI decision: HOLD
```

**Đọc đúng:** Không có cơ sở nói “0 findings”. Cần sửa config, chạy lại. Nếu mục tiêu release yêu cầu scan, không được auto-pass vì chưa có report.

### 20.3. Kịch bản C — Partial và có finding

```text
Build: SUCCESS
Scanner execution: SUCCESS
Analysis: PARTIAL
  core: complete
  web: complete
  payments: skipped
Findings: 1 Medium in core
Gate: REQUIRES COMPLETE PAYMENTS MODULE
CI decision: HOLD
```

**Đọc đúng:** Finding Medium cần triage, nhưng quyết định hold hiện tại trước hết do **vùng payments bắt buộc chưa được quét**. Không xóa finding Medium khi sửa lỗi partial; cũng không pass chỉ vì Medium không vượt ngưỡng.

## 21. Bảng các triệu chứng và phản ứng đúng

| Triệu chứng | Nhóm cần ưu tiên kiểm tra | Phản ứng ban đầu |
| --- | --- | --- |
| Không tìm thấy scanner binary | Tool failure | Kiểm tra cài đặt/path/version |
| Plugin không hỗ trợ JDK chạy nó | Tool failure | Dùng runtime phù hợp hoặc nâng plugin |
| Parser skip 10 classfile mới | Incomplete/scope gap | Xác minh classfile support, quét lại |
| Rule config parse thất bại | Tool failure | Sửa cấu hình; không suppress finding |
| Không resolve một dependency quan trọng | Incomplete/model gap | Bổ sung classpath/summary |
| Taint trace tới SQL sink | Rule finding | Xác minh source, propagation, sink, safe API |
| Rule báo NPE trên đường không khả thi | Potential FP | Kiểm tra path condition rồi suppress hẹp |
| 0 finding nhưng 2 module skipped | Incomplete | Không coi sạch; hold nếu critical |
| Report có findings nhưng importer hỏng | Reporting/tool failure | Giữ report gốc, sửa integration |
| Quality gate FAIL vì High mới | Policy violation | Sửa/review finding; scanner có thể chạy đúng |
| Finding tồn tại từ baseline | Existing risk | Theo dõi và triage, không tự xóa |
| Rule bị tắt nên dashboard ít cảnh báo | Scope/policy change | Đánh giá mất TP/FN và change log |
| Scanner timeout sau 80% | Incomplete, có thể tool error kèm theo | Giữ partial evidence, rerun với budget phù hợp |
| File source line không trùng bytecode | Version/mapping problem | Xác minh commit/class/JAR/line table |
| Scanner success, artifact deploy khác digest | Release provenance failure | Quét/triển khai đúng artifact |

### 21.1. Dấu hiệu lỗi có thể cùng tồn tại

Đôi khi một lỗi nền tảng gây hai kết quả phụ:

```text
Missing dependency
  -> unresolved calls (incomplete)
  -> taint rule không nối được source tới sink (possible FN)
  -> 0 related findings trong report
```

Ở đây “0 related findings” là **triệu chứng**, không phải proof of safety. Một báo cáo tốt giữ nguyên cả chuỗi nguyên nhân.

## 22. Baseline, suppression và quality gate phải có lý do riêng

### 22.1. Baseline là quản lý nợ, không xóa lỗi

Ví dụ:

```text
Existing findings: 25
New findings: 0
Policy: block only new High/Critical
Gate: PASS
```

Điều này có thể là **quyết định hợp lệ theo policy**, nhưng 25 findings cũ vẫn cần người quản lý. Không được đổi nghĩa thành “ứng dụng không còn 25 lỗi”.

Một thay đổi caller mới có thể khiến finding cũ trở nên reachable dù fingerprint giữ nguyên; khi code thay đổi đáng kể, cần xem lại baseline matching và critical paths.

### 22.2. Suppression chỉ giải quyết finding đúng phạm vi

Ví dụ lý do suppression có căn cứ:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: ReportService.safeLength
Reason: both guards depend on unchanged boolean flag;
        dereference reachable only when value assigned non-null
Evidence: path analysis and regression tests
Owner: reporting-team
Review trigger: changes to either condition or variable assignments
```

Nếu code đổi, suppression phải được đánh giá lại. Một suppression không sửa artifact, không sửa tool failure và không giúp scanner phân tích module đã bị skip.

### 22.3. Waiver và accepted risk khác FP

Nếu có bug thật nhưng không thể sửa trước release và tổ chức phê duyệt ngoại lệ, trạng thái là **accepted risk**, không phải false positive.

Một waiver tối thiểu cần:

- Finding/rule và artifact phạm vi;
- Rủi ro đã xác minh và giới hạn tác động;
- Người phê duyệt có thẩm quyền;
- Kiểm soát bù trừ;
- Hạn hiệu lực và điều kiện xem lại;
- Kế hoạch xử lý hoặc phục hồi.

Với **tool failure/incomplete** ở critical module, waiver cũng phải mô tả *thiếu kiểm soát gì* chứ không gắn mác “bug không nghiêm trọng” khi chưa phân tích được.

## 23. Thiết kế kiểm thử chính pipeline CI

Ngoài test code Java, cần **test cấu hình và bộ điều phối scan** để bảo đảm pipeline xử lý đúng status.

### 23.1. Các test vận hành nên có

| Trường hợp đưa vào harness | Kỳ vọng của CI |
| --- | --- |
| Scanner không tồn tại | Report tool failure, không pass |
| Rule config sai cú pháp | Tool failure, không tính 0 issues |
| Scanner chạy, 1 High finding | Findings được lưu, gate block nếu policy yêu cầu |
| Scanner chạy, chỉ FP style ngoài gate | Issue vẫn có trong report, không nhất thiết block |
| Một critical module bị skip | Incomplete/hold, ngay cả khi 0 findings |
| Analyzer timeout và có partial report | Giữ partial findings + incomplete flag |
| Scanner success nhưng report bị hỏng | Reporting failure, không tự pass |
| CI importer không đọc được schema | Reporting failure, giữ report gốc |
| Baseline có 5 issues, không có issues mới | Gate theo policy nhưng existing findings không biến mất |
| Source/scan artifact digest khác deployment | Release provenance failure, không promote nhầm |

### 23.2. Tại sao test pipeline là cần thiết?

Một nhóm có thể sửa hàng chục bug Java nhưng vẫn triển khai một workflow nguy hiểm:

```text
scanner fails
-> wrapper ignores failure
-> no report
-> CI assumes 0 issues
-> deploy
```

Đây là **lỗi của quy trình kiểm soát**, không được phát hiện bằng unit test nullability của ứng dụng. Cần test **cơ chế failure propagation** và **quality gate semantics**.

### 23.3. Không cần giả lập mã lỗi cố định của mọi sản phẩm

Trong test harness, nên mô phỏng **outcome đã chuẩn hóa**:

```text
runOutcome.execution = failed | success
runOutcome.completeness = complete | partial | unknown
runOutcome.findings = [...]
runOutcome.reportValid = true | false
runOutcome.policy = ...
```

Bộ adapter đọc kết quả vendor-specific và chuyển sang mô hình nội bộ có test riêng. Cách này tránh hardcode “exit code 1 luôn là High violation” cho mọi phiên bản.

## 24. Bảo đảm nguồn dữ liệu và quyền truy cập trong báo cáo

Scan logs và reports có thể chứa:

- Đường dẫn thư mục nội bộ;
- Tên API và thiết kế nhạy cảm;
- Snippet source và trace bảo mật;
- Thông tin về endpoints, dependencies, token hoặc cấu hình nếu log sai.

Đừng log secrets hoặc giá trị truy cập thật chỉ để debug analyzer. Khi chia sẻ report ra ngoài nhóm, áp dụng chính sách phân quyền và redaction phù hợp.

### 24.1. Lưu evidence nhưng không giữ dữ liệu quá mức

Khuyến nghị:

- Ghi artifact digest, tool/rule/config version, scope và status;
- Lưu đủ trace để reviewer xác minh;
- Ẩn token, cookie, mật khẩu, tài khoản, dữ liệu cá nhân;
- Quy định retention và quyền truy cập report;
- Không trích toàn bộ biến môi trường/CLI secrets vào báo cáo;
- Với lỗi hạ tầng, ghi nguyên nhân có thể tái hiện nhưng tránh tiết lộ credentials.

## 25. Bài tập thực hành

### Bài 1 — Job đỏ vì bug hay vì tool?

CI ghi:

```text
Scanner started
Analysis completed
Rule POSSIBLE_NULL_DEREFERENCE: 1 High finding
Policy: new High findings block
Job: FAILED
```

Đây là tool execution failure hay rule violation? Hành động nào phù hợp?

### Bài 2 — Không có report

```text
Scanner process failed to start: executable not found
Analysis report: absent
Dashboard: 0 findings
```

Có được ghi “0 defects” và pass release không? Giải thích.

### Bài 3 — Thất bại ở import report

Engine tạo report có 3 findings, nhưng CI không đọc được report vì định dạng không phù hợp. Hãy phân biệt **analysis result** và **reporting failure**. Có được xóa 3 findings không?

### Bài 4 — Partial nhưng có finding

Một scan hoàn tất trên 9/10 module; module `billing` không quét được vì unsupported classfile. Trong 9 module đã quét có 1 High SQL injection. Hãy nêu hai luồng xử lý độc lập.

### Bài 5 — Null dereference thật

```java
static int length(java.util.Map<String, String> values) {
    String name = values.get("name");
    return name.length();
}
```

Với map rỗng, điều gì xảy ra? Đây là finding, tool error hay incomplete? Sửa thế nào nếu hợp đồng yêu cầu name bắt buộc?

### Bài 6 — False positive kỹ thuật

```java
static int maybe(boolean enabled) {
    String text = null;
    if (enabled) text = "ok";
    if (enabled) return text.length();
    return 0;
}
```

Analyzer báo NPE tại `length()`. Hãy lập luận liệu có đường thực gây NPE không và xếp loại.

### Bài 7 — SQL trace không đầy đủ

HTTP source đi qua service và repository tới JDBC sink, nhưng scanner thiếu bytecode của repository. Report không có SQL injection finding. Có thể kết luận input an toàn không? Nên bổ sung gì?

### Bài 8 — SQL bind parameter

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (java.sql.PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, userInput);
    try (java.sql.ResultSet rows = ps.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getInt(1));
        }
    }
}
```

Vì sao input vẫn untrusted nhưng đường này khác về ngữ nghĩa SQL injection so với ghép string trực tiếp? Điều đó có chứng minh quyền truy cập đúng không?

### Bài 9 — Tool chạy được, parser không hiểu bytecode

Scanner khởi động bình thường nhưng skip mọi class Java target mới; report có 0 finding. Đây là lỗi công cụ, incomplete hay sạch? Hãy giải thích cách ghi đầy đủ.

### Bài 10 — Maven `verify` xanh

Một pipeline chạy `mvn verify` thành công nhưng không có bằng chứng goal scanner được gọi. Có thể nói SAST đã chạy không? Nêu ba thứ cần kiểm tra.

### Bài 11 — Retry hay sửa lỗi?

Phân loại hai tình huống:
- Dịch vụ phân tích ngoài không phản hồi trong một lần request;
- Rule config không hợp lệ vì khóa tùy chọn không tồn tại.

Tình huống nào có thể retry có kiểm soát? Tình huống nào cần sửa trước?

### Bài 12 — Exit code không phổ quát

Một scanner trả nonzero khi có High findings nhưng đã hoàn tất analysis. Scanner khác trả zero khi có findings và cho server đánh gate. Vì sao wrapper chung chỉ dựa `exitCode==0` không đủ?

### Bài 13 — Rule bị tắt

Dashboard giảm từ 50 xuống 20 findings sau khi nhóm disable một security rule, source và binary không đổi. Có thể coi đã sửa 30 bug không? Cần ghi thay đổi trạng thái gì?

### Bài 14 — Baseline không xóa nợ

Một lần scan đầy đủ có 18 findings cũ trong baseline, không có finding mới và gate pass. Hãy viết một câu kết luận **đúng** và một câu **không có căn cứ**.

### Bài 15 — Công cụ dừng ở giữa

Scanner tạo 2 finding trong module A rồi timeout khi quét B. CI chỉ lưu 2 findings và hiển thị “scan completed”. Lỗi ở đâu? Tại sao 2 findings vẫn cần giữ?

### Bài 16 — CI báo “FAIL”

Một developer thấy thông báo `CI FAILED` và nâng phiên bản scanner ngay, không đọc log. Hậu quả có thể là gì? Cần làm những bước chẩn đoán nào trước?

### Bài 17 — False positive hay incompleteness?

Trường hợp A: Có finding NPE nhưng path condition chứng minh không có đường runtime tương ứng.

Trường hợp B: Không có finding NPE nhưng callee bị thiếu bytecode nên return unknown.

Phân loại hai trường hợp và cách khắc phục.

### Bài 18 — Bằng chứng artifact

Source hiện có guard null, scanner quét binary cũ thiếu guard và báo NPE. Developer muốn suppress. Bạn sẽ kiểm tra gì trước khi quyết định?

### Bài 19 — Policy cho module critical

Một critical payment module bị skip, nhưng toàn bộ các module khác quét đầy đủ và không có High findings. Đội vận hành muốn release khẩn cấp. Những thông tin và phê duyệt nào cần có?

### Bài 20 — Thiết kế bản ghi cuối pipeline

Hãy đề xuất tối thiểu mười trường phải lưu để một reviewer độc lập biết scanner có chạy đúng, phạm vi nào thiếu, findings gì và vì sao release được pass/block.

## 26. Gợi ý đáp án và lập luận

- **Bài 1:** Scanner đã chạy và hoàn tất. Job thất bại do **policy block theo rule finding**; cần triage NPE, sửa code nếu TP hoặc chứng minh FP, rồi rerun trên artifact đúng.
- **Bài 2:** Không. Executable không tồn tại nghĩa scanner chưa phân tích. Dashboard 0 là do **không có dữ liệu**, không phải 0 defects. Cần sửa cài đặt/path và chạy lại.
- **Bài 3:** Analysis engine có 3 findings; lỗi nằm ở export/import. Giữ report gốc, sửa schema/integration rồi import lại, không xóa evidence hoặc tuyên bố sạch.
- **Bài 4:** Một mặt xử lý High finding đã phát hiện. Mặt khác đánh dấu `billing` incomplete và bổ sung parser/toolchain phù hợp; chưa pass release nếu policy bắt buộc scan billing.
- **Bài 5:** Map rỗng khiến `get("name")` trả null, dereference ném NPE. Đó là bug/finding tiềm năng, không phải scanner failure. Nếu bắt buộc, validate input và trả lỗi hợp đồng rõ ràng.
- **Bài 6:** Không có đường thực tới `length()` khi `text==null`; điều kiện `enabled` bảo đảm đã gán `"ok"`. Có cơ sở FP kỹ thuật nếu đang xét đúng binary/semantics.
- **Bài 7:** Không. Thiếu callee có thể làm đứt dataflow hoặc tạo unknown. Cần full classpath, bytecode/summary repository, xác minh source/sink models và rerun.
- **Bài 8:** Placeholder và `setString` bind input như **giá trị**, không ghép thành cú pháp SQL. Vẫn cần kiểm tra authorization, tenant isolation và business validation.
- **Bài 9:** Scanner khởi động được nhưng **analysis incomplete** vì classfile không được hỗ trợ; có thể ghi thêm lỗi parser/compatibility như nguyên nhân. Không xem 0 findings là sạch.
- **Bài 10:** Không. `mvn verify` chỉ chạy những goals đã cấu hình. Kiểm tra plugin execution/phase/profile, logs thực, report và scanner version/input.
- **Bài 11:** Lỗi dịch vụ tạm thời có thể retry giới hạn với backoff khi input không đổi. Config sai cần sửa khóa/phiên bản rồi rerun; retry mù không giúp.
- **Bài 12:** Exit-code semantics là vendor/version-specific. Phải tách tool execution, analysis status, findings và quality gate; dùng adapter có cấu hình và test riêng.
- **Bài 13:** Không. 30 issue có thể chỉ bị ẩn; code không đổi. Ghi diff config, rule đã tắt, findings bị mất, khả năng FN tăng và người phê duyệt.
- **Bài 14:** Đúng: “Không có finding mới làm gate thất bại trong phạm vi/rule hiện tại; 18 findings cũ vẫn tồn tại trong baseline.” Sai: “Dự án không còn lỗi bảo mật.”
- **Bài 15:** CI collector đã đánh đồng partial/timeout với complete. Phải lưu incomplete flag và lý do timeout; 2 findings vẫn có giá trị triage trong vùng A.
- **Bài 16:** Có thể thay đổi engine, rule semantics hoặc tạo mismatch mà không giải quyết nguyên nhân thật. Trước hết đọc step logs, process exit, build inputs, completeness, findings, report import và gate policy.
- **Bài 17:** A là FP kỹ thuật nếu đường lỗi bất khả thi. B là incomplete/unknown do thiếu model/input, **không phải FP**. Sửa model hoặc bổ sung callee để phân tích lại.
- **Bài 18:** Kiểm tra source commit, working tree, binary path, build ID, `javap`, line mapping và artifact hash scan/deploy. Báo trên binary cũ có thể đúng với artifact đó.
- **Bài 19:** Cần biết payment module mang property nào, lý do skip, rủi ro chưa kiểm tra, kiểm soát thay thế, người phê duyệt, hạn hiệu lực và rollback. Nếu chính sách yêu cầu completeness, phải hold hoặc cấp waiver đúng thẩm quyền, không tự pass.
- **Bài 20:** Có thể lưu: run ID, commit, artifact digest, JDK/toolchain, scanner/plugin/ruleset version, config fingerprint, execution status/exit code, completeness, module counts, skipped/unknown details, findings IDs/severity, baseline, suppressions, gate decision/reason, owner, waiver và link evidence.

## 27. Checklist áp dụng trong dự án Java

### A. Xác nhận việc chạy công cụ

- [ ] Scanner/CLI/plugin có thật sự chạy ở step này?
- [ ] Process exit, logs và error category được ghi chính xác?
- [ ] JDK chạy scanner và Java target có tương thích?
- [ ] Cấu hình rule/model có parse và được nạp đúng không?
- [ ] Không có quyền truy cập hoặc lỗi report import bị che?
- [ ] Không dùng cache/report từ một run khác ngoài ý muốn?

### B. Xác nhận độ đầy đủ và phạm vi

- [ ] Đầu vào source/class/JAR là đúng artifact?
- [ ] Có đủ classpath, module path và dependency bytecode?
- [ ] Các required modules/classes đã được phân tích?
- [ ] Skipped/unsupported và timeout được ghi rõ?
- [ ] Unknown/unresolved calls được phân biệt với safe?
- [ ] Exclusions và rule disablements được công khai?
- [ ] Generated code và post-compile transformations đã được xem xét?
- [ ] Scanner complete được hiểu theo **đúng rule/scope/model**?

### C. Xác minh findings

- [ ] Findings được lưu ngay cả khi run partial?
- [ ] Có rule ID, source/sink, trace hoặc evidence phù hợp?
- [ ] Phân biệt TP, FP, potential và policy mismatch?
- [ ] Severity/confidence khác với khả năng khai thác và business impact?
- [ ] Có kiểm tra Java semantics, API contracts và path conditions?
- [ ] Không suppress rộng chỉ để xóa gate đỏ?
- [ ] Accepted risk có người chịu trách nhiệm và thời hạn?

### D. Kiểm soát CI và phát hành

- [ ] Exit-code mapping được xác minh cho đúng tool/version?
- [ ] Có kiểm thử tình huống tool failed, report failed và incomplete?
- [ ] Quality gate đánh giá findings và completeness độc lập?
- [ ] CI không pass khi tool không tạo report?
- [ ] Baseline, suppressions và rule config được version hóa?
- [ ] Artifact deploy trùng digest artifact được scan?
- [ ] Release khẩn cấp có waiver, compensating control và phê duyệt?
- [ ] Dữ liệu báo cáo được lưu, phân quyền và redact phù hợp?
- [ ] Có quy trình rerun, triage, rollback và kiểm chứng sau sửa?

## 28. Tổng kết

1. **Tool failure**, **incomplete analysis** và **rule violation** là các trục khác nhau. Một run có thể chứa nhiều finding thật đồng thời vẫn có vùng chưa được quét.
2. **Lỗi công cụ** cần sửa môi trường/config/plugin/reporting; không xử lý bằng suppression của rule.
3. **Phân tích không đầy đủ** cần ghi rõ modules, source/class/JAR, unresolved calls, timeout và giới hạn. “0 findings” trong vùng không được quét không có ý nghĩa chứng minh an toàn.
4. **Rule findings** cần triage theo Java semantics, source/sink, CFG, path conditions, contract và policy. Một High finding có thể block CI trong khi scanner vẫn chạy đúng.
5. **CI status không nên chỉ là pass/fail.** Phân biệt execution, completeness, findings và gate decision giúp xử lý đúng nguyên nhân.
6. **Exit code là hợp đồng riêng của tool/version**, không được giả định mọi nonzero là bug hoặc mọi zero là sạch.
7. **Partial scan không làm finding đã có mất giá trị**, nhưng cũng không cho phép kết luận phần còn lại an toàn.
8. **Baseline, suppression, waiver và severity** là các cơ chế quản trị; không sửa runtime behavior hoặc bổ sung bytecode bị thiếu.
9. **Scanner đúng artifact** là điều kiện cần: source/bytecode/JAR/deploy lệch phiên bản làm kết quả không còn đại diện cho release.
10. **Kiểm thử pipeline** phải bao phủ scanner crashed, class skipped, timeout, report corrupted, violation threshold và artifacts khác digest.
11. **Pass có ý nghĩa giới hạn**: chỉ theo rule, phạm vi, giả định và chính sách gate đã xác định; không phải chứng nhận toàn bộ chương trình không còn nguy cơ.

**Thuật ngữ:** tool execution failure, analysis incomplete, unknown, rule violation, true positive, false positive, quality gate, pipeline failure, analyzer timeout, unresolved calls, classpath, bytecode version, SARIF, findings report, baseline, suppression, risk acceptance, fail-open, fail-closed, artifact provenance, scan completeness, CI policy.

**Định hướng học tiếp:** Đọc tài liệu của chính phiên bản analyzer/plugin về **exit code, report format, skipping/timeout, rule severity và quality gate**. Đối chiếu với hợp đồng Java, luồng dữ liệu và phạm vi bytecode của dự án; thử nghiệm tích hợp bằng những tình huống có chủ ý tạo tool failure, partial analysis và rule findings riêng biệt. Các tên rule, trạng thái và cấu trúc report trong bài là **ví dụ minh họa**, không phải đặc tả đầu ra hoặc cam kết của một sản phẩm cụ thể.

