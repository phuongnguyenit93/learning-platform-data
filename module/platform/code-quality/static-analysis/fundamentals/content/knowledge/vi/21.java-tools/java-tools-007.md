# CodeQL, Infer và ví dụ phân tích luồng dữ liệu, liên phương thức

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **truy vấn mã bằng CodeQL** với **phân tích tĩnh tự động bằng Infer**, biết mỗi công cụ giải quyết nhóm câu hỏi nào và không suy đoán rằng hai công cụ mặc định phát hiện cùng tập lỗi.
- Phân biệt **data flow** (luồng giá trị), **taint tracking** (lan truyền dữ liệu không tin cậy), **source**, **sink**, **sanitizer/barrier** và **method summary**.
- Đọc một ví dụ Java có đường đi từ tham số HTTP qua nhiều phương thức đến JDBC; chỉ ra vì sao nối chuỗi SQL khác với **`PreparedStatement` bind tham số**.
- Hiểu cách tạo **CodeQL database**, truy vấn đường luồng liên phương thức, đọc trace và nhận biết các giả định cần thiết ở query source/sink.
- Hiểu nguyên lý **Infer** phân tích các thủ tục Java, suy luận trạng thái trừu tượng qua lời gọi và phát cảnh báo như null dereference hoặc resource leak trong phạm vi checker được bật.
- Phân biệt **call graph**, dynamic dispatch, đường điều khiển, alias trên heap và tác dụng phụ; giải thích tại sao mỗi yếu tố có thể dẫn tới false positive hoặc false negative.
- Thiết lập phép so sánh và kiểm thử hồi quy có **ca lỗi thật, ca an toàn**, trạng thái phân tích hoàn chỉnh và báo cáo có thể tái lập.
- Xác định những gì cần ghi khi tích hợp công cụ vào IDE, build, PR/CI: commit, JDK, classpath, phiên bản rule, cấu hình, source/bytecode và phạm vi quét.

Đây là bài thuộc chương **Công cụ Java** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun khảo sát phân tích tĩnh mã nguồn và bytecode Java từ CFG, luồng dữ liệu và diễn giải trừu tượng đến quy tắc phát hiện lỗi/nguy cơ bảo mật, đọc cảnh báo, nhận diện false positive và tích hợp công cụ trong IDE, build, CI. Bài tập trung vào **cách đọc bản chất kết quả** khi hai công cụ tiếp cận chương trình qua những mô hình khác nhau.

> **Thông điệp chính:** CodeQL và Infer không phải hai cách viết khác nhau của cùng một lệnh “tìm mọi bug”. CodeQL nổi bật ở **cơ sở dữ liệu ngữ nghĩa mã + truy vấn**, gồm các thư viện luồng dữ liệu/taint; Infer nổi bật ở **phân tích chương trình tự động, liên thủ tục và trừu tượng hóa trạng thái** cho các bộ kiểm tra được hỗ trợ. Cả hai phụ thuộc đầu vào và phạm vi phân tích. **Không có cảnh báo không tự chứng minh chương trình an toàn**.

## 1. Hai công cụ trả lời các câu hỏi khác nhau

| Khía cạnh | CodeQL cho Java | Infer cho Java |
|---|---|---|
| Cách sử dụng chủ đạo | Trích xuất mã thành **database**, chạy query/rule để tìm cấu trúc và quan hệ dữ liệu | **Capture** quá trình biên dịch và phân tích các thủ tục theo checker của engine |
| Điểm mạnh điển hình | AST, loại/biểu thức, call graph, luồng dữ liệu, taint source-to-sink, truy vấn bảo mật tùy biến | Tìm một số lỗi correctness/resource/nullness và suy luận liên thủ tục dựa trên trạng thái trừu tượng |
| Mô hình luồng | Có thư viện **local/global data flow**, **taint tracking**, nguồn–đích và các bước bổ sung theo cấu hình | Suy luận qua **procedure summaries**, trạng thái heap/biến và kiểm tra thuộc tính tùy checker |
| Đầu vào cần thiết | Database tương ứng Java source/build, thư viện/query pack và models phù hợp | Lời gọi compiler được capture, mã/bytecode liên quan, cấu hình checker |
| Kết quả thường đọc | Finding với rule ID, vị trí, đường source–sink nếu là path query | Finding với loại lỗi, vị trí và thông tin trace/procedure tùy checker/phiên bản |
| Tùy biến | Viết query bằng ngôn ngữ **QL**, dùng thư viện CodeQL và pack | Chủ yếu cấu hình checker, công cụ và mô hình; mức mở rộng phụ thuộc Infer và cách triển khai |
| Không nên mặc định | Query bất kỳ đều chứng minh exploit thực; built-in model bao phủ mọi thư viện | Infer mặc định phát hiện SQL injection giống mọi query CodeQL; mọi loại bug đều được hỗ trợ |

Khi đối chiếu kết quả, phải so **cùng thuộc tính và cùng giả định**. Ví dụ một query CodeQL kiểm tra “dữ liệu do người dùng điều khiển tham gia cú pháp SQL động” **không tương đương** với một checker Infer kiểm tra “có thể dereference null”.

### Không nên hỏi “công cụ nào đúng hơn” khi thuộc tính khác nhau

- CodeQL có thể phát hiện đường taint dài nhưng một query tự viết có thể thiếu source hoặc sink.
- Infer có thể phát hiện lỗi nullness ở một phương thức nhỏ nhưng không được cấu hình để kiểm tra loại rủi ro taint ấy.
- Hai công cụ cùng cảnh báo một dòng cũng chưa chắc vì **cùng nguyên nhân**: một bên dựa vào đường dữ liệu liên phương thức, một bên dựa vào trạng thái trừu tượng của receiver.

**Bài tập đầu tiên khi nhận một finding:** ghi **rule, thuộc tính cần chứng minh, entry point, mô hình và phạm vi**, rồi mới so công cụ.

## 2. Data flow khác taint tracking ra sao?

**Data flow** mô tả cách một giá trị hoặc thông tin về giá trị được truyền qua phép gán, biểu thức, lời gọi và giá trị trả về. Một bước luồng đơn giản:

```java
String original = input;
String copied = original;
use(copied);
```

Trong trường hợp này, `copied` chứa đúng tham chiếu/giá trị được gán từ `original`; analyzer có thể liên hệ các nút trong đồ thị dữ liệu.

**Taint tracking** mô tả sự phụ thuộc vào dữ liệu không tin cậy. Taint thường còn được **lan truyền qua biến đổi giá trị**:

```java
String userText = request.parameter("q");
String trimmed = userText == null ? "" : userText.trim();
String prefixed = "search:" + trimmed;
use(prefixed);
```

`trim` và phép nối chuỗi không giữ nguyên chuỗi đầu vào, nhưng `prefixed` vẫn **chịu ảnh hưởng** từ `userText`. Chúng **không tự là bước làm an toàn** cho mọi sink.

| Khái niệm | Định nghĩa | Ví dụ |
|---|---|---|
| **Source** | Nơi dữ liệu thuộc lớp không tin cậy đi vào mô hình | `request.parameter("id")` |
| **Propagation step** | Đường truyền thông tin/taint | Gán biến, nối chuỗi, truyền tham số, return |
| **Sink** | Thao tác nhạy cảm khi nhận dữ liệu không được xử lý đúng | `Statement.executeQuery(sql)` |
| **Sanitizer/barrier** | Chặn hoặc loại bỏ nguy cơ **đúng ngữ cảnh thuộc tính** | Parameter binding cho vị trí giá trị SQL |
| **Additional model** | Quy tắc cho API/thư viện mà analyzer không hiểu sẵn | SDK trả dữ liệu người dùng hoặc wrapper JDBC |

### Taint không phải một nhãn “xấu” chung cho mọi ngữ cảnh

`String.trim()` không làm an toàn SQL injection; `HtmlUtils.escapeHtml(...)` (tên hàm minh họa) nếu escape đúng cho HTML cũng **không biến chuỗi thành đường dẫn tệp an toàn**. Trong Java, những thuộc tính như SQL syntax, command execution, HTML output và path traversal có **sink và phép xử lý thích hợp khác nhau**.

Đừng đánh dấu một method là “sanitizer cho mọi thứ” chỉ vì tên chứa `clean`, `escape` hoặc `validate`.

## 3. Local flow và interprocedural flow

Hai khái niệm quan trọng:

**Local data flow**: theo dõi luồng trong một thân hàm/phạm vi thủ tục. Ví dụ:

```java
static String localCopy(String input) {
    String a = input;
    String b = a;
    return b;
}
```

**Global/interprocedural data flow**: theo dõi luồng **qua ranh giới phương thức**:

```java
static String stepOne(String input) {
    return stepTwo(input);
}

static String stepTwo(String value) {
    return value.trim();
}
```

Để suy dữ liệu từ tham số `stepOne` ảnh hưởng đến kết quả trả về, bộ phân tích cần mô hình:

1. Đối số `input` được truyền vào tham số `value` của `stepTwo`.
2. Lời gọi `value.trim()` tạo kết quả phụ thuộc `value`.
3. Giá trị `stepTwo` trả về được chuyển thành kết quả của `stepOne`.

Một đồ thị đơn giản:

```text
stepOne(input)
      |
      v
stepTwo(value)
      |
      v
 value.trim()
      |
      v
return in stepTwo
      |
      v
return in stepOne
```

**Call graph** cho biết phương thức nào có thể gọi phương thức nào. **Data-flow graph** cho biết giá trị/thông tin có thể truyền giữa những vị trí nào. Có cạnh gọi hàm **không đủ** để kết luận mọi dữ liệu của caller đều đi tới mọi tham số hoặc return của callee.

## 4. Ví dụ xuyên nhiều lớp Java: dữ liệu HTTP đi tới JDBC

Ta xây dựng một ví dụ **thuần Java**, không cần Spring để hiểu luồng. Giả định dữ liệu trong `RequestInput` được tạo từ yêu cầu ngoài không tin cậy.

*File minh họa: `src/main/java/demo/FlowDemo.java`; mã Java dưới đây trình bày các class cùng package `demo`.*

```java
package demo;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;

final class RequestInput {
    private final Map<String, String> values;

    RequestInput(Map<String, String> values) {
        this.values = values;
    }

    String parameter(String name) {
        return values.get(name);
    }
}

final class TextTransform {
    static String normalize(String raw) {
        return raw == null ? "" : raw.trim();
    }
}

final class UserRepository {
    private final Connection connection;

    UserRepository(Connection connection) {
        this.connection = connection;
    }

    void unsafeLookup(String id) throws SQLException {
        String sql =
            "SELECT name FROM users WHERE id = '" + id + "'";
        try (Statement stmt = connection.createStatement();
             ResultSet rows = stmt.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }

    void parameterizedLookup(String id) throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, id);
            try (ResultSet rows = stmt.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getString(1));
                }
            }
        }
    }
}

final class UserService {
    private final UserRepository repository;

    UserService(UserRepository repository) {
        this.repository = repository;
    }

    void findUnsafe(String requestedId) throws SQLException {
        String normalized = TextTransform.normalize(requestedId);
        repository.unsafeLookup(normalized);
    }

    void findParameterized(String requestedId) throws SQLException {
        String normalized = TextTransform.normalize(requestedId);
        repository.parameterizedLookup(normalized);
    }
}

public final class FlowDemo {
    private FlowDemo() {}

    public static void handleUnsafe(
            RequestInput request, Connection connection)
            throws SQLException {
        String id = request.parameter("id");
        UserService service =
            new UserService(new UserRepository(connection));
        service.findUnsafe(id);
    }

    public static void handleParameterized(
            RequestInput request, Connection connection)
            throws SQLException {
        String id = request.parameter("id");
        UserService service =
            new UserService(new UserRepository(connection));
        service.findParameterized(id);
    }
}
```

Đây là fixture đào tạo, **không phải một HTTP server tự khởi chạy**: `handleUnsafe` và `handleParameterized` đại diện entry point của tầng controller. Không có kết nối DB được tạo hoặc truy vấn được thực thi trong bài.

### Hai đường liên phương thức

```text
RequestInput.parameter("id")        [source]
             |
             v
     FlowDemo.handleUnsafe
             |
             v
   UserService.findUnsafe
             |
             v
   TextTransform.normalize
             |
             v
  UserRepository.unsafeLookup
             |
             v
     String concatenation
             |
             v
 Statement.executeQuery(sql)         [sink]

Thay nhánh unsafeLookup bằng parameterizedLookup:
    PreparedStatement + setString(1, id)
             |
             v
   giá trị được bind riêng khỏi cú pháp SQL
```

Sự khác biệt nằm ở **cách dữ liệu ảnh hưởng cú pháp truy vấn**. Dữ liệu đầu vào có thể vẫn là tainted nhưng **bind tham số hợp lệ** là phương pháp kiểm soát phù hợp cho vị trí giá trị SQL trong ví dụ.

**Giới hạn:** `PreparedStatement` không tự bảo đảm authorization hoặc quyền truy cập đúng customer/tenant. Một finding kiểm tra SQL injection và một finding kiểm tra object-level authorization có thuộc tính khác nhau.

## 5. Vì sao cần phân tích liên phương thức mới tìm được đường?

Ở `FlowDemo.handleUnsafe`, ta chỉ thấy:

```java
String id = request.parameter("id");
service.findUnsafe(id);
```

Không có `Statement.executeQuery` ở đây. Ở `UserRepository.unsafeLookup`, ta thấy sink nhưng không biết `id` đến từ đâu nếu chỉ phân tích thân hàm:

```java
String sql = "SELECT name FROM users WHERE id = '" + id + "'";
stmt.executeQuery(sql);
```

Đường liên phương thức cần nối nhiều quan hệ:

\[
Source
\rightarrow ActualArgument
\rightarrow FormalParameter
\rightarrow ReturnValue
\rightarrow Field/Argument
\rightarrow Sink.
\]

Đối với ví dụ:

1. Kết quả `RequestInput.parameter` được coi là **taint source**.
2. Giá trị được gán vào `id` và truyền tới `UserService.findUnsafe`.
3. `TextTransform.normalize` nhận `requestedId` và trả chuỗi phụ thuộc đầu vào.
4. `repository.unsafeLookup` nhận kết quả qua tham số `id`.
5. Phép `+` tạo chuỗi SQL chứa dữ liệu ấy.
6. `Statement.executeQuery(String)` nhận chuỗi SQL động.

**Taint tracking** cần giữ được phụ thuộc qua `trim()` và nối chuỗi. Một engine **value-preserving data flow thuần** có thể không coi kết quả một phép biến đổi là cùng giá trị; đó là lý do CodeQL phân biệt lựa chọn data flow với taint tracking.

### Khi nào một cạnh nối là sai?

Nếu `findUnsafe` không nhận `requestedId` mà luôn gọi `unsafeLookup("fixed")`, nguồn request **không còn ảnh hưởng đến sink theo đường đang xét**. Call graph vẫn có đường gọi, nhưng taint path ấy phải biến mất.

Từ “hàm A gọi hàm B” không thể suy “mọi tham số A taint toàn bộ trạng thái B”.

## 6. CodeQL phân tích Java theo mô hình nào?

Một quy trình điển hình:

```text
Source/build invocation + dependencies
                  |
                  v
          CodeQL extractor
                  |
                  v
         CodeQL database
  (các thực thể cú pháp/ngữ nghĩa)
                  |
                  v
          QL query / query suite
                  |
                  v
   Các thư viện DataFlow/TaintTracking
                  |
                  v
     Findings và path information
```

CodeQL cung cấp ngôn ngữ **QL** để hỏi các câu về biểu thức, phương thức, kiểu, lời gọi và quan hệ luồng. Các query có thể:

- Tìm **mẫu cú pháp**, ví dụ lời gọi `executeQuery` nhận đối số.
- Tìm quan hệ **local flow** giữa hai vị trí trong một phương thức.
- Tìm **global data flow/taint** đi qua nhiều phương thức.
- Kiểm tra source–sink với loại dữ liệu và mô hình API cụ thể.

**Query được viết như thế nào quyết định loại cảnh báo.** Một query tìm mọi lời gọi `executeQuery(String)` không tự phân biệt câu SQL cố định với câu SQL tạo từ dữ liệu không tin cậy.

### Một truy vấn cú pháp chỉ là bước đầu

Ví dụ QL minh họa:

```ql
import java

from MethodAccess call
where call.getMethod().getName() = "executeQuery"
select call, "Review this SQL query call."
```

Query này tìm lời gọi tên `executeQuery`. Nó **không** xác định:

- Đối số có phải do request điều khiển hay không.
- Query đã dùng bind tham số hay chưa.
- Statement/PreparedStatement nào là receiver thực.
- Đường gọi có khả đạt trong ứng dụng hay không.

Ngoài ra, cách biểu diễn node trong CodeQL libraries và độ chính xác việc resolve method phụ thuộc database/rule pack; nên xem kết quả là **mẫu minh họa cú pháp**, không phải một detector SQL injection hoàn chỉnh.

## 7. Chuẩn bị CodeQL database Java

Một dạng lệnh minh họa trên hệ thống có **CodeQL CLI**, **JDK** và **Gradle Wrapper** được cấu hình phù hợp:

```bash
# Tại thư mục gốc một dự án Java dùng Gradle.
# Với CodeQL CLI hỗ trợ Java manual build mode:
codeql database create codeql-db \
  --language=java \
  --build-mode=manual \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes"
```

Các tùy chọn phụ thuộc **phiên bản CLI và chế độ extraction**. Một số phiên bản/quy trình dùng auto-build hoặc chế độ không cần build; **không giả định một câu lệnh phù hợp mọi dự án**. Trên Windows, cách tiếp tục dòng và wrapper có thể khác. Lệnh này **chỉ là tài liệu thao tác**, không được chạy trong bài.

Khi database đã có, một dạng lệnh phân tích bằng query pack:

```bash
# Cần có CodeQL query pack tương ứng và được resolve.
codeql database analyze codeql-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Tên pack, version, cách tải và nội dung suite thay đổi tùy **CodeQL release, môi trường và cấu hình**. Hãy dùng pack đã được pin theo phiên bản tương thích với database và lưu bản danh sách query thực chạy.

### Những dữ kiện cần lưu cùng database

- Git commit/dirty state của source.
- JDK, toolchain và invocation build.
- Source roots, generated code và artifact/classpath thực được capture.
- Version của CodeQL CLI, extractor và query packs.
- Các thư viện/thành phần bên ngoài dùng để mô hình phương thức.
- Tập query, config và nguồn/sink model thực sự áp dụng.
- Trạng thái extraction thành công, module bị bỏ qua và log.

**Database không hợp lệ/thiếu lớp không được diễn giải là “đã chứng minh không có lỗi”.**

## 8. CodeQL query liên phương thức cho ví dụ JDBC

Đoạn QL sau trình bày **cấu trúc một path query** sử dụng API luồng dữ liệu mô-đun của CodeQL: định nghĩa source là kết quả `demo.RequestInput.parameter` và sink là đối số đầu tiên của `java.sql.Statement.executeQuery(String)`.

```ql
/**
 * @name Example: request data reaching dynamic SQL
 * @description Teaching query for request-to-JDBC taint flow
 * @kind path-problem
 * @id java/example/request-to-dynamic-sql
 * @problem.severity warning
 * @precision medium
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module SqlFlowConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodAccess call |
      source.asExpr() = call and
      call.getMethod().getName() = "parameter" and
      call.getMethod().getDeclaringType()
        .hasQualifiedName("demo", "RequestInput")
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodAccess call |
      call.getMethod().getName() = "executeQuery" and
      call.getMethod().getDeclaringType()
        .hasQualifiedName("java.sql", "Statement") and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module SqlTaintFlow = TaintTracking::Global<SqlFlowConfig>;
import SqlTaintFlow::PathGraph

from SqlTaintFlow::PathNode source,
     SqlTaintFlow::PathNode sink
where SqlTaintFlow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Untrusted request data flows into dynamic SQL."
```

**Giới hạn phải nêu rõ:** Đây là query **đào tạo có ràng buộc theo tên API và package trong fixture**, dùng để minh họa cách viết `DataFlow::ConfigSig` và `TaintTracking::Global`. Nó không phải query bảo mật production đã được kiểm thử, và **chưa được chạy/biên dịch trong bài này**. Khi thực hành, phải đối chiếu API CodeQL Java library và metadata query với **bản CodeQL đang dùng**, vì một số API, thư viện và query pack có thể thay đổi theo phiên bản.

### Đọc từng phần cấu hình

**Source:**

```ql
source.asExpr() = call
```

cho biết node source là giá trị kết quả của một `MethodAccess` tương ứng `RequestInput.parameter(...)`.

**Sink:**

```ql
sink.asExpr() = call.getArgument(0)
```

cho biết ta kiểm tra biểu thức đối số `0` của lời gọi `executeQuery(String)`. Lời gọi `PreparedStatement.executeQuery()` **không có đối số SQL** nên không khớp sink này. Query không coi mọi cách gọi JDBC đều nguy hiểm.

**Global taint flow:**

```ql
module SqlTaintFlow = TaintTracking::Global<SqlFlowConfig>;
```

yêu cầu kiểm tra quan hệ phụ thuộc dữ liệu từ source đến sink **qua nhiều hàm**, không chỉ trong một thân phương thức.

**Path query:**

```ql
SqlTaintFlow::flowPath(source, sink)
```

cho phép xuất đường giải thích với những nút nguồn/đích thích hợp thay vì chỉ kết quả có/không.

### Vì sao cần tinh chỉnh query production?

Một rule thực tế thường cần:

- Nhận diện source của framework HTTP, RPC, file, queue hoặc parameter cấu hình theo trust boundary.
- Nhận diện nhiều SQL sink và những wrapper JDBC/ORM liên quan.
- Xử lý transformations, các API builder và phương thức thư viện.
- Xử lý các vị trí giá trị được **bind tham số** đúng cách.
- Giới hạn false positive bằng điều kiện source/sink và đặc tả thuộc tính.
- Kiểm tra tương thích với query pack và database extraction.

Nếu chỉ match tên method `parameter`, những method cùng tên trong class khác có thể bị nhầm source; việc ràng buộc **qualified type** giúp giảm nhiễu. Nhưng ngay cả ràng buộc kiểu chính xác cũng chưa kiểm chứng **thực tế** dữ liệu mà object nhận có do client kiểm soát hay không; đó là giả định của fixture.

## 9. CodeQL local versus global: chọn đúng mức phân tích

Một bài toán đơn giản:

```java
static String withinOneMethod(String raw) {
    String a = raw;
    String b = a;
    return b;
}
```

Nhiều quan hệ có thể giải quyết bằng **local data flow**, thường có ít phạm vi hơn và chi phí thấp.

Nhưng với đường:

```text
RequestInput.parameter
 -> FlowDemo.handleUnsafe
 -> UserService.findUnsafe
 -> TextTransform.normalize
 -> UserRepository.unsafeLookup
 -> Statement.executeQuery
```

chỉ quan sát một method sẽ không nối được đủ source tới sink. Cần **global/interprocedural flow** cùng mô hình cho lời gọi/callee.

| Câu hỏi | Mức phù hợp |
|---|---|
| Giá trị `raw` có được gán trực tiếp sang `tmp` trong method này không? | Local data flow |
| `tmp` có thể tới tham số `executeQuery` trong cùng method không? | Local hoặc taint local tùy transformation |
| HTTP parameter ở controller có tới JDBC ở repository không? | Global taint |
| Một nhánh phụ thuộc loại runtime của interface nào? | Call graph và points-to/context modeling |
| Hai biến có thể cùng object heap không? | Alias/heap abstraction |
| Một lời gọi có đóng resource ở đường ngoại lệ không? | Control flow, effects và interprocedural summaries |

**Global** không đồng nghĩa toàn năng: nếu model thư viện thiếu hoặc chương trình nạp class qua reflection, tool vẫn có thể không thấy đường thật.

## 10. Luồng dữ liệu qua method summary

Để mở rộng quy mô, nhiều bộ phân tích xây dựng hoặc sử dụng **method summaries** thay vì duyệt mọi thân phương thức lại từ đầu ở mọi lời gọi.

Ví dụ:

```java
static String keepDependency(String input) {
    return "prefix:" + input.trim();
}
```

Một summary taint có thể diễn đạt:

```text
input param #0 tainted
       |
       v
return value tainted
```

Nhưng **“return phụ thuộc input”** không có nghĩa **“return bằng input”**. Đây là quan hệ taint, không phải đồng nhất giá trị.

### Summary có thể ảnh hưởng hai chiều sai lệch

- Nếu công cụ **không mô hình** một thư viện vẫn truyền taint từ input sang output, nó có thể **bỏ sót** đường source→sink.
- Nếu công cụ coi **mọi** output đều phụ thuộc mọi input dù thực tế hàm trả hằng, nó có thể tạo **false positive**.
- Nếu summary giả định kết quả luôn non-null mà runtime có thể trả null, kiểm tra NPE có thể phát sinh **false negative**.

Khi kết quả giữa hai bản tool khác nhau, hãy xem **version method summary, JDK và thư viện runtime** trước khi kết luận code đã đổi hành vi.

## 11. Infer khác CodeQL ở điểm nào của phân tích liên thủ tục?

Infer là một hệ phân tích tĩnh có nguồn gốc nghiên cứu **automatic program analysis**. Đối với Java, công cụ thu thập thông tin chương trình qua một bước **capture** gắn với quá trình compile, sau đó phân tích các thủ tục bằng những checker được hỗ trợ.

Ở mức trực giác:

```text
Java compilation
      |
      v
Infer capture / intermediate representation
      |
      v
Analyze procedures and build summaries
      |
      v
Propagate states/effects across calls
      |
      v
Checker findings and trace/report
```

Một số họ phân tích của Infer liên quan đến **abstract interpretation**, suy luận về **heap/ownership/alias**, **separation logic/bi-abduction** hoặc engine như **Pulse** tùy phiên bản và checker. Không nên gán **một thuật toán cụ thể** cho **mọi** checker và mọi bản Infer.

### Interprocedural trong Infer không đồng nghĩa global taint query CodeQL

CodeQL query trước định nghĩa **source/sink và hỏi có luồng taint không**. Infer có thể theo dõi trạng thái trừu tượng của caller/callee để phát hiện:

- một tham chiếu **có thể null** khi bị dereference;
- một tài nguyên bị mở nhưng **có đường thoát không đóng**;
- một thao tác nguy hiểm đối với trạng thái đối tượng;
- những loại vấn đề khác khi checker/phiên bản hỗ trợ.

Sự tương tự là cả hai **phải suy luận xuyên qua lời gọi**. Khác biệt là **thuộc tính, IR, thuật toán và cấu hình checker**.

**Không dùng việc Infer không báo SQL taint trong fixture để kết luận Infer có false negative**, trừ khi đúng checker/rule SQL taint đã được bật và được tuyên bố hỗ trợ.

## 12. Ví dụ Java liên phương thức dành cho Infer: null dereference

Một fixture độc lập cho nullness:

*File minh họa: `InferNullDemo.java`. Đoạn code không cần thư viện ngoài JDK.*

```java
public final class InferNullDemo {
    private InferNullDemo() {}

    static String fetchName(boolean missing) {
        return missing ? null : "Ada";
    }

    static int unsafeLength(boolean missing) {
        String name = fetchName(missing);
        return name.length(); // NPE khi missing == true.
    }

    static int safeLength(boolean missing) {
        String name = fetchName(missing);
        return name == null ? 0 : name.length();
    }

    static int safeConstant() {
        return fetchName(false).length(); // 3.
    }
}
```

**Đường lỗi thực:**

```text
unsafeLength(true)
       |
       v
fetchName(true)
       |
       v
return null
       |
       v
name.length()
       |
       v
NullPointerException
```

Phân tích chỉ dựa vào dòng `name.length()` mà không suy được return của `fetchName` có thể thiếu bằng chứng. Một suy luận liên thủ tục có thể tóm tắt:

\[
fetchName(missing=true) \Rightarrow result=null.
\]

Do đó:

\[
unsafeLength(true)\Rightarrow NPE.
\]

Với `safeLength`, guard kiểm tra null trước khi dereference. Với `safeConstant`, caller truyền hằng `false` nên phương thức trả chuỗi cụ thể non-null.

### Infer có chắc chắn báo đúng cả ba trường hợp?

**Không nên khẳng định điều đó khi chưa chạy bản công cụ cụ thể.** Kết quả tùy checker, cấu hình, khả năng suy luận nhánh/hợp đồng, summary/context và mức độ hỗ trợ đường phân tích. Ví dụ cung cấp **ground truth ngữ nghĩa Java** để đối chiếu kết quả quan sát được, không phải bản ghi kết quả Infer đã thực thi.

Nếu `safeConstant` bị báo, có thể công cụ mất độ chính xác về **giá trị tham số giữa caller và callee**. Nếu `unsafeLength` không được báo, cần kiểm tra nullness checker đang bật, code đã được capture, entry point và summary trước khi kết luận engine có bug.

## 13. Minh họa chạy Infer khi biên dịch Java

Trong môi trường được hỗ trợ, một cách sử dụng điển hình của Infer là **chạy lệnh build dưới sự capture của Infer**.

Ví dụ với `InferNullDemo.java` ở thư mục làm việc:

```bash
# Lệnh minh họa ở môi trường có javac và Infer.
infer run -- javac -d . InferNullDemo.java
```

Với dự án build lớn, có thể cần tích hợp cách gọi compiler qua Maven, Gradle hoặc script:

```bash
# Ví dụ cấu trúc invocation, chỉ dùng nếu build thực
# và bản Infer đang dùng hỗ trợ capture lệnh này.
infer run -- ./gradlew --no-daemon clean classes
```

**Lưu ý thực hành quan trọng:**

- Infer cần **capture được hoạt động compile phù hợp**, không chỉ có file nguồn tồn tại trên đĩa.
- Incremental build có thể không gọi compiler đối với class đã up-to-date; khi đó thiếu thủ tục để phân tích.
- Việc tích hợp vào build, hệ điều hành/JDK và các bước capture thay đổi theo bản Infer.
- Nếu một lệnh hoặc checker không được hỗ trợ trong môi trường, không tự coi report rỗng là “không có lỗi”.
- **Những lệnh trên không được chạy trong bài học này**; chúng chỉ là ví dụ cho dự án tự thực hành.

Một sơ đồ cần kiểm:

```text
Build có thực sự biên dịch lại Java?
          |
          +-- no --> capture có thể thiếu procedure
          |
          +-- yes
                 |
                 v
        Infer nhận thông tin compile?
                 |
                 v
        Checker cần thiết đã bật?
                 |
                 v
        Report/trace hoàn chỉnh?
```

“Build thành công” chưa tự chứng minh **Infer đã phân tích toàn bộ chương trình**.

## 14. Đọc finding Infer mà không nhầm khả năng với chắc chắn

Một cảnh báo minh họa:

```text
Kind: NULL_DEREFERENCE
Method: InferNullDemo.unsafeLength
Location: return name.length()
Reason: name may be null after fetchName(...)
```

**Đây là mẫu báo cáo do bài học tạo ra**, không phải dữ liệu xuất từ một lần chạy Infer thực. Các tên issue và trường báo cáo có thể khác theo phiên bản/checker.

Phân tích:

1. **Receiver** là tham chiếu `name` của `name.length()`.
2. **Nguồn null** là nhánh `missing=true` trong `fetchName`.
3. **Đường gọi** là `unsafeLength(true) → fetchName(true)`.
4. **Ngoại lệ Java** là `NullPointerException` ở dereference.
5. **Witness** đơn giản là gọi `unsafeLength(true)`.

Nếu báo cáo chỉ nói “may be null”, đó thường là **khả năng theo mô hình**, không nhất thiết là một khẳng định rằng **mọi lần gọi unsafeLength đều crash**. `unsafeLength(false)` trả 3.

### Cách kiểm chứng

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class InferNullDemoTest {
    @Test
    void concreteCounterexampleExists() {
        assertThrows(
            NullPointerException.class,
            () -> InferNullDemo.unsafeLength(true)
        );
    }

    @Test
    void safeVariantsRespectTheirContracts() {
        assertEquals(0, InferNullDemo.safeLength(true));
        assertEquals(3, InferNullDemo.safeLength(false));
        assertEquals(3, InferNullDemo.safeConstant());
    }
}
```

JUnit là **runtime evidence** cho ví dụ; nó **không tự kiểm thử Infer**. Muốn kiểm thử chính Infer, pipeline phải chạy tool và kiểm tra có/không finding của checker tại các fixture tương ứng.

## 15. Resource leak: vấn đề khác cũng cần luồng liên phương thức

Giả sử một phương thức sở hữu tài nguyên có hợp đồng **phải đóng nó trên mọi đường thoát**:

```java
import java.io.IOException;
import java.io.InputStream;

final class ResourceExample {
    static int unsafeRead(InputStream input) throws IOException {
        int first = input.read();
        if (first < 0) {
            return -1; // Bỏ qua close nếu đây là owner.
        }
        input.close();
        return first;
    }

    static int safeRead(InputStream input) throws IOException {
        try (InputStream owned = input) {
            return owned.read();
        }
    }
}
```

**Điều kiện quan trọng:** Ví dụ chỉ là lỗi ownership nếu `ResourceExample` **chịu trách nhiệm đóng `input`**. Nếu caller giữ ownership và callee chỉ đọc tạm, không thể gán nhãn resource leak chỉ vì callee không gọi `close()`.

Trong `unsafeRead`, không chỉ đường `first<0` bỏ `close`. Bản thân `read()` cũng có thể ném `IOException` trước lời gọi đóng. Với `safeRead`, `try-with-resources` theo cơ chế ngôn ngữ Java sẽ thực hiện đóng resource khi rời khối, kể cả đường exception.

Đây là ví dụ vì sao static analyzer cần:

- CFG gồm **normal và exceptional edges**;
- summary của `read()` và `close()`;
- thông tin alias/ownership khi truyền stream qua callee;
- mô hình `try-with-resources` trong source hoặc bytecode.

Infer có thể có checker cho một số loại resource, nhưng **loại tài nguyên nào được mô hình** còn phụ thuộc checker, thư viện và phiên bản. Không nên viết rằng Infer luôn phát hiện mọi trường hợp leak của mọi `AutoCloseable`.

## 16. CodeQL và Infer cần hiểu call graph, nhưng không có nghĩa hiểu giống nhau

Java có **dynamic dispatch**: target của một lời gọi instance có thể thay đổi theo đối tượng runtime.

```java
interface LabelSource {
    String get();
}

final class SafeLabelSource implements LabelSource {
    @Override
    public String get() {
        return "ready";
    }
}

final class NullableLabelSource implements LabelSource {
    @Override
    public String get() {
        return null;
    }
}

final class LabelConsumer {
    static int length(LabelSource source) {
        return source.get().length();
    }
}
```

Nếu caller truyền `new NullableLabelSource()`, có NPE thật. Nếu caller chắc chắn truyền `new SafeLabelSource()`, lời gọi cụ thể an toàn về nullness. Một phân tích theo **kiểu tĩnh `LabelSource`** có thể cân nhắc cả hai implementation; một phân tích đủ context có thể phân biệt.

**Về FP:** đưa một implementation không thể được tạo/gọi trong phạm vi **closed-world** đã xác minh có thể tạo đường giả.

**Về FN:** bỏ sót implementation được nạp qua dependency, plugin, reflection hoặc dependency injection có thể loại đường lỗi thật.

### Cần ghi loại bài toán đang hỏi

- “Phương thức `LabelConsumer.length` có **bất kỳ đầu vào hợp lệ** nào gây NPE?” Có, khi nhận implementation trả null.
- “Lời gọi với `new SafeLabelSource()` có gây NPE ở receiver ấy không?” Không, theo thân method đã nêu.
- “Trong hệ thống đang chạy, framework cung cấp implementation nào?” Cần thông tin injection/runtime.

Cùng code nhưng **tập đầu vào và entry point khác** sẽ dẫn tới kết luận khác nhau, không nhất thiết công cụ mâu thuẫn.

## 17. Heap, alias và cập nhật trường: luồng không chỉ qua biến cục bộ

```java
final class Holder {
    String text;

    Holder(String text) {
        this.text = text;
    }
}

final class HeapExample {
    static int aliasBug() {
        Holder first = new Holder("ok");
        Holder second = first;
        second.text = null;
        return first.text.length(); // NPE thực.
    }

    static int distinctObjects() {
        Holder first = new Holder("ok");
        Holder second = new Holder("other");
        second.text = null;
        return first.text.length(); // 2.
    }
}
```

Hai trường hợp chỉ khác cách tạo `second`:

- `second=first`: **must-alias**, cập nhật qua `second.text` ảnh hưởng `first.text`.
- `second=new Holder(...)`: hai `new` riêng, không có alias giữa đối tượng mới tạo ở ví dụ.

Một abstract heap node có thể đại diện nhiều object thật. Nếu công cụ gộp chúng quá rộng, có thể cảnh báo dư; nếu bỏ mất alias thật, có thể bỏ sót lỗi. Cả CodeQL lẫn Infer phải dùng một **mô hình heap/đối tượng phù hợp với thuộc tính** để theo dõi loại đường này, nhưng khả năng chính xác tùy rule/engine.

### Không suy từ tên biến hoặc class

Hai biến cùng kiểu `Holder` **không chứng minh cùng object**. Hai tham chiếu khác tên **không chứng minh hai object khác nhau**. Phải dựa vào **points-to/may-alias/must-alias** và điều kiện nhánh.

## 18. Vì sao CodeQL có thể báo đúng còn Infer không báo, hoặc ngược lại?

| Quan sát | Giải thích khả dĩ | Cách kiểm chứng |
|---|---|---|
| CodeQL thấy SQL taint, Infer không có finding | Hai công cụ không chạy cùng loại rule; Infer checker không hỗ trợ/bật loại taint này | Kiểm danh sách checker/rule đã chạy |
| Infer báo NPE, CodeQL query SQL không báo | Query CodeQL chỉ tìm SQL flow, không tìm NPE | Chạy rule/query cùng thuộc tính |
| CodeQL không thấy đường taint qua SDK | Thiếu summary/propgation step của SDK, source/sink thiếu | Bổ sung model/fixture cho wrapper và pin dependency |
| Infer không báo ở file mới | Compiler invocation không capture file do incremental build | Clean build, xác minh capture và scope |
| Cả hai báo tại cùng dòng nhưng trace khác | Một bên dựa đường caller, bên kia dựa trạng thái cục bộ hoặc contract | Đọc method summary và đường chứng cứ |
| Số finding khác nhau trên cùng commit | Rule profile, severity, baseline, tool version và phạm vi khác | Lưu manifest và so raw findings |
| Một tool báo ở case an toàn | Over-approximation mất guard/alias/context; có thể là FP | Dựng PC và witness kiểm chứng |
| Một tool bỏ sót case lỗi thật | Mô hình/thư viện hoặc entry point không đủ; có thể là FN **nếu thuộc tính được hỗ trợ** | Đối chiếu phiên bản, scope, positive fixture |

### Khi nào được ghi false negative?

Chỉ gọi là **false negative của rule `R`** nếu:

1. Ca thực sự vi phạm `R` theo phạm vi đã định.
2. Rule/checker `R` được tuyên bố **có hiệu lực và hỗ trợ** trường hợp ấy.
3. Source/file/callee đã được capture và phân tích đầy đủ.
4. Báo cáo không có finding cần thiết sau khi kiểm tra suppression/baseline.

Nếu công cụ **không có rule SQL injection**, việc nó không báo SQL injection **không tự động là FN** của công cụ. Nếu capture thất bại, trạng thái đúng là **incomplete**, không phải TN.

## 19. False positive: có đường trong mô hình chưa chắc có đường Java

Ví dụ mất tương quan:

```java
final class CorrelationExample {
    static int safe(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 1 : 0;
        return 10 / (x + y);
    }
}
```

Với mọi giá trị `flag`, `x+y=1`. Nhưng sau phép join, miền interval không quan hệ có thể ghi `x∈[0,1], y∈[0,1]` rồi xem `x=y=0` là khả dĩ. Nó có thể báo chia cho 0 **dù input `flag` không thể tạo cặp ấy**.

\[
\begin{aligned}
flag=true &\Rightarrow (x,y)=(0,1),\\
flag=false &\Rightarrow (x,y)=(1,0),\\
&\Rightarrow x+y=1.
\end{aligned}
\]

Phân biệt:

- **Đường CFG:** đi qua các nhánh có cú pháp hợp lệ.
- **Đường abstract:** chứa cặp trạng thái đã bị gộp.
- **Concrete witness:** đầu vào và lần chạy Java gây đúng lỗi.

Một finding “possible division by zero” ở đây là **ứng viên false positive** cần chứng minh bằng quan hệ nhánh. Một kết quả SAT trong mô hình interval có thể chỉ là **SAT của abstraction**, không phải witness runtime.

Vì vậy khi đọc trace CodeQL hoặc Infer, đừng giả định mọi nút trong đường giải thích đều thuộc **một lần thực thi duy nhất đã được chứng minh khả thi** nếu tool chưa cam kết điều đó.

## 20. False negative: ngữ nghĩa Java và thiếu callee

Một lỗi thật có thể bị bỏ qua nếu tool mô hình `int` như số nguyên vô hạn:

```java
final class OverflowExample {
    static int overflowMakesBranchReachable(int x) {
        if (x + 1 < x) {
            int divisor = 0;
            return 10 / divisor;
        }
        return 1;
    }
}
```

Trong số học Java `int`, với `x=Integer.MAX_VALUE`, `x+1` tràn thành `Integer.MIN_VALUE`. Nhánh đúng và phép chia cho 0 **có thể thực thi**. Trong số nguyên toán học không tràn, `x+1<x` là vô nghiệm.

**Mô hình solver không giống ngữ nghĩa JVM** có thể loại sai đường thực.

Một loại FN khác xuất hiện khi thiếu body/summary của thư viện:

```java
static int caller(String text) {
    String value = ExternalApi.process(text);
    return value.length();
}
```

`ExternalApi` là API giả định. Nếu runtime method `process` có thể trả null nhưng summary nói luôn non-null, analyzer có thể bỏ sót NPE. Nếu summary quá rộng nói có thể null trong khi dependency cụ thể luôn trả non-null cho phạm vi đã chứng minh, có thể báo dư.

**Không có cảnh báo** chỉ phản ánh phạm vi, rule, model và điều kiện hoàn thành, không thay thế kiểm chứng mọi đường JVM thực.

## 21. Cấu hình và phiên bản ảnh hưởng kết quả thế nào?

Một phép phân tích đáng so sánh có thể mô hình:

\[
F=Analyze(P,A,D,R,C,S,E,B),
\]

trong đó:

- `P`: snapshot source/commit và generated source;
- `A`: artifact/bytecode thực sự được phân tích;
- `D`: resolved dependencies, classpath và method summaries;
- `R`: version engine, checker hoặc query/rule pack;
- `C`: effective config, source/sink models, exclusions, suppressions;
- `S`: module, entry point, full/incremental, scope báo cáo;
- `E`: JDK, OS, môi trường build/runtime cần thiết;
- `B`: budget/timeout, cache và mức hoàn thành.

Đừng chỉ ghi “CodeQL vX” hoặc “Infer vY”: có thể tool binary giống nhưng **query pack/rule config khác**, hoặc build dùng bytecode khác.

### Manifest tham khảo cho hai công cụ

```yaml
# MẪU metadata tự định nghĩa; không phải output của công cụ.
run:
  id: "EXAMPLE_CI_JOB"
  commit: "EXAMPLE_FULL_GIT_SHA"
  working_tree_clean: true

java:
  compile_jdk: "EXAMPLE_VENDOR_AND_VERSION"
  artifact_digest: "EXAMPLE_SHA256"
  resolved_classpath_digest: "EXAMPLE_SHA256"

codeql:
  database_id: "EXAMPLE_DB"
  cli_version: "EXAMPLE_CODEQL_VERSION"
  query_pack_revision: "EXAMPLE_QUERY_PACK"
  source_sink_config_digest: "EXAMPLE_SHA256"

infer:
  engine_version: "EXAMPLE_INFER_VERSION"
  capture_command: "EXAMPLE_BUILD_COMMAND"
  checker_profile_revision: "EXAMPLE_PROFILE"
  captured_procedure_count: "EXAMPLE_COUNT"

analysis:
  scope: "full-fixture-suite"
  completion: "COMPLETE"
  baseline_digest: "EXAMPLE_SHA256"
  report_digest: "EXAMPLE_SHA256"
```

Mọi `EXAMPLE_*` chỉ là giá trị mẫu. Không đưa secret, token hoặc dữ liệu khách hàng vào manifest. **Hash không thay thế khả năng truy hồi artifact gốc**; để tái chạy cần giữ hoặc truy hồi được source, JAR, config và query pack phù hợp.

## 22. Đọc báo cáo: phân biệt finding, đường giải thích và độ chắc chắn

Khi nhận finding từ một công cụ, hỏi:

1. **Rule đang kiểm gì?** NPE, resource leak, SQL taint hay một mẫu cú pháp?
2. **Vị trí báo nằm ở source hay sink?** Với taint path, cần cả hai đầu.
3. **Có method nào nối qua call graph?** Caller → callee → return/heap side effect.
4. **Có mô hình của thư viện không?** JDK, JDBC, SDK, framework, JNI/native.
5. **Những điều kiện nhánh nào cần đồng thời đúng?** Có path condition mâu thuẫn không?
6. **Có đối tượng nào may-alias hoặc must-alias?** Các cập nhật heap có tác động nơi đọc không?
7. **Có exception edge hoặc short-circuit bị bỏ qua không?**
8. **Trạng thái scan là COMPLETE hay INCOMPLETE/UNKNOWN?**
9. **Cảnh báo có được suppress hoặc baseline không?**
10. **Đã có witness Java cụ thể chưa?** Input, JVM, DB/file và môi trường phù hợp.

### Ví dụ báo cáo triage cho luồng SQL

```text
Rule: EXAMPLE_DYNAMIC_SQL_TAINT
Source: demo.RequestInput.parameter("id")
Path:
  FlowDemo.handleUnsafe
  -> UserService.findUnsafe
  -> TextTransform.normalize
  -> UserRepository.unsafeLookup
  -> Statement.executeQuery(String)
Evidence in code: input is concatenated into SQL syntax
Deployment impact: not assessed
Classification: source-to-sink path candidate, review semantics
Action: use parameter binding; verify query & test fixture
```

Đây là **báo cáo minh họa do bài học xây dựng**, không phải kết quả scan từ CodeQL/Infer. Phần “deployment impact” cần kiểm tra quyền DB, đường vào ứng dụng và cấu hình riêng; nó không được tự suy từ đoạn code.

### Ví dụ báo cáo triage cho Infer nullness

```text
Rule: EXAMPLE_NULL_DEREFERENCE
Location: InferNullDemo.unsafeLength
Path: unsafeLength(true) -> fetchName(true) -> null -> length()
Concrete witness: missing=true
Java outcome: NullPointerException
Classification: confirmed bug for that input
Action: add guard or redefine contract; write regression
```

Một lần nữa, đây là **kết luận về code ví dụ dựa trên ngữ nghĩa Java**, chưa phải bằng chứng rằng Infer cụ thể đã tạo ra finding tương ứng trong một lần chạy.

## 23. Kiểm thử hồi quy cho query và checker

Một bộ fixture nên có **cả ca expected-present và expected-absent**:

| Thuộc tính | Ca lỗi thật, kỳ vọng finding | Ca an toàn, kỳ vọng không finding |
|---|---|---|
| SQL taint ở JDBC | `FlowDemo.handleUnsafe` | `FlowDemo.handleParameterized` |
| Null dereference | `InferNullDemo.unsafeLength(true)` | `InferNullDemo.safeLength(...)` |
| Caller hằng rõ ràng | Một caller có thể truyền null | `InferNullDemo.safeConstant()` |
| Alias/heap | `HeapExample.aliasBug()` | `HeapExample.distinctObjects()` |
| Chia cho 0/tràn `int` | `OverflowExample.overflowMakesBranchReachable(MAX_VALUE)` | `CorrelationExample.safe(...)` |
| Resource ownership | `ResourceExample.unsafeRead` với ownership contract | `ResourceExample.safeRead` |

**Lưu ý về oracle của tool:** một fixture “có bug Java” không nhất thiết tạo finding nếu **checker tương ứng không hỗ trợ, không bật hoặc chưa được mô hình đúng**. Khi dùng fixture để đánh giá một rule cụ thể, hãy ghi **điều kiện checker được bật** và mục tiêu hỗ trợ trước khi tính FN.

### Hệ thống kiểm thử cần xác minh ba tầng

```text
1. Ground truth:
   Java input và hợp đồng chứng minh có/không bug.

2. Analyzer output:
   Rule R có/không finding đúng method, anchor, path.

3. Pipeline validity:
   Tool đã chạy, file được capture, report hoàn chỉnh.
```

Nếu chỉ có các ca “expected absent”, việc **tắt rule** có thể làm mọi test PASS giả. Cần positive control để đảm bảo công cụ **vẫn phát hiện lỗi thật**.

### JUnit không tự kiểm tra CodeQL/Infer

Ví dụ `assertThrows(NullPointerException.class, ...)` xác nhận JVM ném NPE. Nó không kiểm tra rằng Infer đã phát finding. Tương tự, test SQL query bằng database test không tự xác nhận CodeQL query có đúng source/sink model.

CI nên tách:

- **Runtime tests**: xác minh hành vi Java/JDBC thực tế trong môi trường test.
- **Analyzer regression tests**: chạy CodeQL/Infer rồi so report với oracle.
- **Integration checks**: xác minh capture, scope, rule pack và trạng thái phân tích hoàn chỉnh.

## 24. Tích hợp vào build và CI: quy trình thực tế

Một quy trình có thể tổ chức:

```text
       Checkout exact commit
               |
               v
     Resolve JDK & dependencies
               |
               v
       Clean/controlled build
               |
       +-------+--------+
       |                |
       v                v
 CodeQL database     Infer capture
       |                |
       v                v
 CodeQL queries      Infer checkers
       |                |
       +-------+--------+
               |
               v
       Check completeness
               |
               v
    Parse reports + rule IDs
               |
               v
  Compare positive/negative fixtures
               |
               v
  Gate + store manifest & reports
```

### Các quy tắc vận hành

1. **Pin tool và query/rule pack** theo các phiên bản tương thích.
2. **Pin JDK/build tool/dependencies** và ghi hash artifact khi cần.
3. **Capture compiler invocation** thật cho các tool cần build.
4. Giữ rõ **detection scope** và **reporting/changed-code gate**.
5. Lưu **raw findings** trước suppression/baseline khi chính sách cho phép.
6. Không coi **exit code 0** là bằng chứng mọi module đã được phân tích.
7. Không gộp **timeout/skip/UNKNOWN** thành “0 bug”.
8. Quản lý suppression có owner, reason, phạm vi và thời hạn nếu cần.
9. Kiểm cả **regression FP lẫn FN** khi nâng engine/rule model.
10. Không lưu credentials/secret trong log, query file hoặc report công khai.

### Phân biệt IDE và CI

IDE có thể hiển thị gợi ý nhanh hoặc chạy một tập rule cục bộ. CI có thể có đủ build/bytecode và quét liên phương thức rộng hơn. Việc IDE không hiển thị một cảnh báo CI **không tự làm cảnh báo CI sai**, và ngược lại. Hãy so source snapshot, scope, tool config và đường chứng cứ.

## 25. Quy trình điều tra khi hai công cụ cho kết quả khác nhau

### Bước 1: Chốt một thuộc tính cụ thể

Ví dụ **SQL input đến `Statement.executeQuery(String)`**. Không đem tổng SQL findings của CodeQL so với tổng nullness findings của Infer.

### Bước 2: Xác định ground truth Java

Với `unsafeLookup`: source đến câu SQL động. Với `parameterizedLookup`: giá trị bind riêng. Với `unsafeLength(true)`: NPE thật.

### Bước 3: Xem engine và rule hỗ trợ thuộc tính chưa

Nếu checker không được bật hoặc query không tồn tại, trạng thái là **không kiểm**, không phải “tool chứng minh an toàn”.

### Bước 4: Kiểm tra extraction/capture

CodeQL database có nhận đúng Java source và build? Infer có capture đúng lời gọi compiler và các file cần thiết?

### Bước 5: Kiểm tra models và path

Source/sink của CodeQL có match đúng API không? Infer có summary của callee, alias và exception edges không?

### Bước 6: Đối chiếu điều kiện khả thi

Có đường CFG mâu thuẫn, gộp nhánh mất tương quan, tràn số Java hoặc dynamic dispatch chưa chính xác không?

### Bước 7: Tạo witness/fixture tối thiểu

Tách case lỗi và case an toàn chỉ khác một điều kiện quan trọng để định vị mô hình đang sai.

### Bước 8: Tái chạy cùng manifest

Giữ commit, JDK, query pack/checker, classpath, config, scope và mode phân tích. So finding ở đúng rule/location, không chỉ số lượng.

### Bước 9: Ghi nhận kết luận

**Confirmed bug**, **possible finding**, **verified false positive**, **known unsupported/incomplete**, hoặc **needs investigation**. Mỗi nhãn cần bằng chứng.

### Bước 10: Giữ hồi quy

Nếu phát hiện bug code: sửa và test hành vi. Nếu phát hiện nhược điểm analyzer: bổ sung fixture hai chiều và cải thiện query/model trong đúng công cụ.

## 26. Bài tập tự kiểm tra

Trong mỗi bài, hãy xác định **thuộc tính đang kiểm**, **công cụ/phương pháp phù hợp** và **bằng chứng cần có**. Nếu câu hỏi hỏi “CodeQL/Infer có báo không?”, hãy phân biệt kỳ vọng của rule với thực tế chưa chạy tool.

### Bài A — Cú pháp không phải đường taint

CodeQL query tìm mọi `MethodAccess` có tên `executeQuery`. Có đủ chứng minh dữ liệu HTTP tới SQL sink không? Vì sao?

### Bài B — Qua nhiều phương thức

Đường `parameter → service → normalize → repository → executeQuery` nằm qua bốn class. Vì sao tìm kiếm chuỗi `request.parameter` trong `UserRepository` không đủ?

### Bài C — Data flow hay taint?

`String b = "X:" + requestValue.trim();`. `b` khác chuỗi gốc nhưng có thể bị ảnh hưởng từ request. Nên nghĩ theo luồng nào khi tìm injection?

### Bài D — PreparedStatement

`Statement.executeQuery("...'" + input + "'")` và `PreparedStatement` với `?` + `setString` khác nhau ở điều gì? Trường hợp nào là positive fixture cho rule SQL syntax injection?

### Bài E — Thiếu source model

Một CodeQL query được cấu hình chỉ coi `RequestInput.parameter` là source; ứng dụng thật dùng `HttpServletRequest.getParameter` nhưng không có model nào khác. Nó có thể bỏ sót đường gì?

### Bài F — Sink không đúng overload

Query chỉ coi đối số thứ nhất của `Statement.executeQuery(String)` là sink. Có nên báo một lời gọi `PreparedStatement.executeQuery()` không có đối số bằng đúng quy tắc ấy không?

### Bài G — Infer liên phương thức

`fetchName(true)` trả null, `unsafeLength(true)` gọi `name.length()`. Đường lỗi ở trong một method hay cần xem nhiều method để hiểu?

### Bài H — Không chạy checker

Một bản Infer không bật checker nullness; report không có finding ở `unsafeLength`. Có được gọi là false negative của checker đang chạy không?

### Bài I — Build incremental

Infer được gọi quanh `gradlew classes` nhưng Gradle báo mọi class up-to-date, không chạy `javac`. Nguy cơ nào cho bước capture?

### Bài J — Alias

`b=a; b.text=null; a.text.length()` gây lỗi gì? Nếu công cụ coi `a` và `b` là hai object độc lập, sai lệch kết quả loại nào?

### Bài K — Hai object khác nhau

`a=new Holder("ok"); b=new Holder("other"); b.text=null; a.text.length()`. Một analyzer báo NPE vì gộp object có thể là loại sai lệch nào?

### Bài L — Ngữ nghĩa tràn số

`if (x+1<x) return 10/0;`. Với `int` Java, có input nào làm nhánh đúng không? Vì sao mô hình số nguyên vô hạn có nguy cơ sai?

### Bài M — Dynamic dispatch

Caller chỉ biết kiểu interface `LabelSource`. Vì sao một call graph không phân biệt implementation runtime có thể báo dư hoặc bỏ sót?

### Bài N — Resource leak và ownership

Một helper nhận `InputStream` nhưng không đóng nó. Chỉ từ thân helper, có thể khẳng định resource leak không? Cần đặc tả gì?

### Bài O — Positive/negative fixtures

Suite chỉ có `safeLength` và `parameterizedLookup`, đều kỳ vọng không finding. Nếu rule bị tắt, chuyện gì xảy ra?

### Bài P — Công cụ báo khác số lượng

CodeQL cho 5 cảnh báo SQL taint; Infer cho 2 cảnh báo NPE. So hai số này để kết luận CodeQL “nhạy hơn” có hợp lý không?

### Bài Q — SAT và witness

Một đường cảnh báo do abstraction gộp trạng thái có nghiệm trong mô hình, nhưng không có đầu vào Java thực nào thỏa. Có thể gọi là confirmed bug không?

### Bài R — CI không hoàn chỉnh

Một job CodeQL thiếu dependency, một job Infer không capture lớp mới. Cả hai report rỗng. Quality gate nên xử lý thế nào?

### Bài S — Version query pack

Source và JDK không đổi nhưng CodeQL query pack thêm model source mới; số taint findings tăng. Có bắt buộc kết luận code vừa xuất hiện bug mới không?

### Bài T — Tái lập cảnh báo

Một lập trình viên muốn điều tra finding. Hãy nêu ít nhất sáu loại thông tin cần lưu để người khác chạy lại và so kết quả.

### Đáp án có giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Không.** Tên API chỉ cho biết một lời gọi; phải xác minh source, propagation qua phương thức và sink đúng ngữ nghĩa. |
| **B** | Taint có thể đi qua tham số, return và các lời gọi liên phương thức. Không có source trong cùng file sink vẫn có đường dữ liệu từ controller. |
| **C** | **Taint tracking**: biến đổi `trim` và nối chuỗi giữ phụ thuộc đầu vào dù giá trị không còn giống hệt source. |
| **D** | Nối chuỗi `input` vào cú pháp SQL là **positive**; bind tham số đúng với `PreparedStatement` là **negative** cho quy tắc SQL syntax này. |
| **E** | Có thể bỏ sót source HTTP thực khi source model chỉ match class demo; phải thêm/kiểm model framework phù hợp. |
| **F** | **Không**, không match đối số SQL của overload đó. Điều này không chứng minh toàn bộ chương trình an toàn, chỉ đúng ranh giới rule. |
| **G** | Cần suy luận liên phương thức từ return của `fetchName` đến receiver ở `unsafeLength`; `missing=true` là witness. |
| **H** | **Không**: checker không chạy thì chưa có kết quả để gọi FN của checker đang thực thi. Trạng thái là unsupported/not evaluated. |
| **I** | Không có invocation compile mới có thể khiến capture thiếu thủ tục; cần xác minh capture, clean rebuild và scope trước khi kết luận. |
| **J** | Có `NullPointerException` thật; bỏ alias có thể tạo **false negative** của nullness rule được bật. |
| **K** | Hai đối tượng riêng; báo NPE do gộp heap là **false positive** về khả đạt lỗi trên đường đó. |
| **L** | `Integer.MAX_VALUE` làm `x+1` tràn thành `Integer.MIN_VALUE`. Mô hình không tràn có thể loại sai nhánh, gây FN. |
| **M** | Gộp implementation không khả thi có thể FP; bỏ implementation runtime thật có thể FN. Cần scope/open-world và points-to. |
| **N** | **Không.** Phải biết callee hay caller sở hữu trách nhiệm `close()`, kể cả đường ngoại lệ và alias. |
| **O** | Các test âm tính có thể **PASS giả** khi mọi rule bị tắt. Cần positive fixtures expected-present và scan-completeness check. |
| **P** | **Không.** Thuộc tính khác nhau nên số finding không so trực tiếp độ nhạy. Chỉ so cùng rule/ground truth/scope. |
| **Q** | **Không.** Đó có thể là **spurious abstract path**; cần kiểm tra feasibility theo đúng Java semantics và entry point. |
| **R** | **INCOMPLETE/FAIL/ESCALATE**, không coi 0 finding là không có lỗi; sửa dependency/capture rồi quét lại. |
| **S** | **Không.** Query/model mở rộng làm phát hiện mới trên code cũ. Lưu rule pack revision và so raw paths. |
| **T** | Commit/dirty state; JDK; build invocation; source/bytecode/artifact; classpath/dependencies; CodeQL/Infer version; query/checker profile; source/sink model; scope; log/completion; report. |

## 27. Checklist cuối bài

Trước khi sử dụng CodeQL và Infer để đánh giá một hệ Java:

1. **Xác định loại lỗi**: NPE, resource leak, SQL taint, dead code, race hay mẫu cú pháp?
2. **Biết công cụ hỗ trợ gì**: CodeQL query pack và Infer checker nào thực sự được chạy?
3. **Xác định source/sink đúng** đối với taint, không match chỉ bằng một tên hàm chung.
4. **Xem đường dữ liệu xuyên hàm**: actual/formal parameter, return, heap field và library summary.
5. **Tách dữ liệu khỏi cú pháp SQL** bằng bind tham số đúng nơi cần thiết; vẫn kiểm quyền truy cập riêng.
6. **Đọc đúng Java runtime semantics**: `int` overflow, null, exception, short-circuit và dynamic dispatch.
7. **Kiểm alias/heap**: cùng abstract node chưa chứng minh cùng runtime object.
8. **Đọc đúng path**: trace được xuất có phải một concrete witness hay chỉ possible/abstract path?
9. **Xác minh CodeQL database** đã extract đúng source/build/JDK/dependency.
10. **Xác minh Infer capture** đã thu đúng thủ tục compiler chạy, không bị incremental skip.
11. **Phân biệt absence với incomplete**: tool không chạy hoặc thiếu file không phải chứng minh an toàn.
12. **Giữ cặp fixture**: unsafe expected-present và safe expected-absent theo đúng rule.
13. **Dùng JUnit xác minh hành vi Java** và analyzer harness xác minh chính warning; chúng không thay thế nhau.
14. **Lưu manifest tái lập**: commit, tool, pack/checker, scope, config, dependency, report và log.
15. **Review thay đổi rule/baseline** trước khi dùng kết quả làm quality gate.

**Ghi nhớ:** CodeQL giúp **đặt câu hỏi có cấu trúc về mã Java và theo dõi source-to-sink qua nhiều phương thức**, trong khi Infer giúp **suy luận trạng thái chương trình liên thủ tục để tìm những lỗi thuộc checker được hỗ trợ**. Cả hai có thể sử dụng xấp xỉ và method summaries; muốn đọc đúng kết quả phải xác minh **thuộc tính, nguồn và đích, đường gọi, heap, ngữ nghĩa Java, dependency và điều kiện thực thi**. Trong IDE, build và CI, đừng chỉ đếm warning: hãy giữ **bằng chứng đúng cho lỗi thật, đối chứng cho đường an toàn và hồ sơ phiên bản có thể tái lập**.
