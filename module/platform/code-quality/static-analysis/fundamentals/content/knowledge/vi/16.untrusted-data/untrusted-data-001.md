# Theo dõi dữ liệu bị ảnh hưởng từ nguồn không tin cậy (taint analysis)

> **Bối cảnh:** Bài thuộc chương **Dữ liệu không tin cậy** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giải thích nền tảng phân tích tĩnh mã nguồn và bytecode Java, từ CFG, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật; rèn kỹ năng đọc cảnh báo, nhận diện false positive và đưa công cụ vào IDE, build, CI. Bài này tập trung vào **taint analysis**: theo dõi xem một giá trị hoặc trạng thái có thể chịu ảnh hưởng của **nguồn dữ liệu chưa được tin cậy** hay không, và ảnh hưởng ấy có tới được một **điểm sử dụng nhạy cảm (sink)** dưới chính sách bảo mật đang xét không.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **source**, **propagation**, **sink**, **trust boundary**, **validation**, **sanitization** và **safe API**.
2. Theo dõi nhãn taint qua phép gán, nối chuỗi, phương thức, giá trị trả về, field, mảng, collection và static state.
3. Hiểu tại sao **tainted không đồng nghĩa với đã có lỗ hổng**, cũng như tại sao một giá trị **không có nhãn** chưa chắc đã an toàn.
4. Đọc trace Java từ HTTP request qua service/helper tới JDBC, HTML output, truy cập file hoặc logging.
5. Phân biệt bảo vệ **đúng ngữ cảnh**: PreparedStatement cho SQL value, allowlist cho identifier, HTML output encoding, kiểm soát đường dẫn.
6. Nhận diện false positive/false negative do mất tương quan đường đi, heap aliasing, library summary, source/sink hoặc sanitizer model.
7. Triage cảnh báo SAST/taint trong IDE, build và CI dựa trên bằng chứng thay vì chỉ nhìn severity.

## 1. Taint analysis trả lời câu hỏi nào?

Một giá trị do client gửi tới Java API có thể đi qua nhiều lớp:

```text
HTTP request
  -> Controller đọc tham số
  -> Service chuẩn hóa dữ liệu
  -> Helper nối chuỗi
  -> Field hoặc collection
  -> Repository nhận giá trị
  -> API truy cập SQL / file / HTML / process
```

Nếu chỉ tìm `request.getParameter(...)` gần `executeQuery(...)`, ta bỏ sót trường hợp dữ liệu đi qua nhiều phương thức. **Taint analysis** gắn nhãn nguồn và theo dõi nhãn đó qua các phép biến đổi.

Trực giác:

> “Giá trị ở vị trí này có thể bị ảnh hưởng từ nguồn nào, và loại ảnh hưởng ấy có được dùng tại nơi đòi hỏi điều kiện an toàn riêng không?”

Ví dụ một chuỗi `"An"` nhập từ HTTP vẫn được đánh dấu **untrusted** theo policy vì nguồn gốc, dù nội dung hoàn toàn bình thường. Taint không tự khẳng định người dùng đang tấn công.

### 1.1. Trust boundary là ranh giới tin cậy

**Trust boundary** đánh dấu điểm dữ liệu đi từ nơi có ít bảo đảm sang hệ thống muốn áp dụng một hợp đồng mạnh hơn.

Các source thường được cấu hình trong SAST:

| Nguồn | Vì sao có thể là untrusted |
| --- | --- |
| HTTP query, header, body, cookie | Client có thể tự quyết định dữ liệu gửi |
| JSON/CSV/XML từ đối tác, webhook, queue | Dữ liệu đi qua ranh giới tổ chức hoặc hệ thống |
| File do người dùng upload | Nội dung và metadata không được bảo đảm |
| Database field do người dùng ghi trước đó | Đã lưu không có nghĩa đã được xác minh |
| Biến môi trường hoặc cấu hình ngoài | Có thể bị thay đổi bởi bên ngoài module |
| Kết quả API, framework hoặc plugin chưa được mô hình | Không rõ ràng buộc của return |

**Source là quyết định của threat model.** Không phải mọi giá trị từ database hoặc cấu hình đều tainted trong mọi rule. Ngược lại, một giá trị nhận qua một nguồn “nội bộ” vẫn có thể chịu ảnh hưởng từ người dùng nếu chưa được bảo vệ.

### 1.2. Bốn thành phần của một policy

1. **Source:** API hoặc vị trí cấp dữ liệu có nguồn gốc cần theo dõi.
2. **Propagation:** Quy tắc lan truyền ảnh hưởng qua gán, biểu thức, lời gọi, heap và control flow.
3. **Sink:** API hoặc hành động nhạy cảm mà dữ liệu từ nguồn đó không được phép đi vào theo cách nhất định.
4. **Sanitizer/validator/safe boundary:** Điều kiện hoặc API làm luồng dữ liệu phù hợp với sink và ngữ cảnh cụ thể.

```mermaid
flowchart LR
    A["Source: HTTP name"] --> B["readName()"]
    B --> C["buildQuery()"]
    C --> D["Sink: Statement.executeQuery(sql)"]
    B --> E["PreparedStatement.setString()"]
    E --> F["Query tham số hóa"]
```

Ở hai nhánh này, dữ liệu đầu vào không thay đổi nguồn gốc; **cách dùng tại sink** khác nhau.

### 1.3. Một source và một sink trong cùng tệp chưa đủ

```java
String userInput = request.getParameter("q");
String query = "SELECT id FROM users";
statement.executeQuery(query);
```

Giả sử `request.getParameter` là source và `executeQuery` là sink SQL. Đoạn này chưa chứng minh đường taint từ `userInput` tới `query`. Dữ liệu người dùng **không tham gia xây SQL**. Một checker đúng phải xét **data flow thực sự**.

## 2. Ví dụ trung tâm: dữ liệu đi qua hai phương thức tới SQL

Xét ví dụ Java/JDBC; `params` đại diện các tham số request chưa tin cậy:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;

final class UserLookup {
    static String readName(Map<String, String> params) {
        return params.get("name");
    }

    static String buildSql(String name) {
        return "SELECT id FROM users WHERE name = '" + name + "'";
    }

    static void lookupUnsafe(Connection connection,
                             Map<String, String> params)
            throws SQLException {
        String name = readName(params);
        String sql = buildSql(name);

        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

Giả định của ví dụ: `params.get("name")` có thể chứa văn bản do client điều khiển và chuỗi SQL được gửi trực tiếp cho database.

### 2.1. Từ source vào biến

```text
Source: params["name"]
T(params["name"]) = {HTTP_NAME}
```

`HTTP_NAME` là nhãn nguồn minh họa; sản phẩm thực tế có thể dùng loại taint, ID hoặc biểu diễn khác.

### 2.2. Qua return của `readName`

```text
params["name"]
  -> Map.get("name")
  -> return from readName
  -> local variable name in lookupUnsafe

T(name) = {HTTP_NAME}
```

Để tìm dòng nguồn ở callee và điểm dùng ở caller, analyzer cần **interprocedural data flow**.

### 2.3. Qua phép nối chuỗi trong `buildSql`

```text
SQL prefix (constant): T = {}
name: T = {HTTP_NAME}
SQL suffix (constant): T = {}

sql = prefix + name + suffix
T(sql) = {HTTP_NAME}
```

Nối với hằng **không xóa** ảnh hưởng từ nguồn. Một chuỗi đã được biến đổi có thể vẫn do người dùng điều khiển một phần.

### 2.4. Đến sink

```text
statement.executeQuery(sql)
                        ^
                        |
       sql contains data influenced by HTTP_NAME

Policy: dynamic SQL execution from untrusted input
Finding: potential SQL injection
```

Một checker có thể tạo trace:

```text
params["name"] (source)
  -> readName return
  -> lookupUnsafe.name
  -> buildSql argument
  -> string concatenation
  -> buildSql return
  -> lookupUnsafe.sql
  -> Statement.executeQuery(sql) (sink)
```

**Kết luận đúng:** Code ghép dữ liệu chưa tin cậy vào cú pháp SQL được thực thi; đây là cấu trúc có nguy cơ. **Không được tự suy:** “đã có khai thác thực tế” nếu chưa xem điều kiện đường đi, quyền database, các kiểm soát và mô hình ứng dụng.

## 3. Sửa đường SQL bằng API an toàn đúng ngữ cảnh

Đối với **giá trị** trong điều kiện SQL, chọn `PreparedStatement` với placeholder và bind parameter:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Map;

final class SafeUserLookup {
    static void lookup(Connection connection,
                       Map<String, String> params)
            throws SQLException {
        String name = params.get("name"); // Vẫn là input chưa tin cậy
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, name);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getInt("id"));
                }
            }
        }
    }
}
```

Trong trường hợp này, **SQL structure** nằm trong hằng tin cậy; giá trị `name` được bind làm dữ liệu, không nối nguyên văn vào cú pháp câu lệnh.

`name` vẫn **tainted** vì nguồn chưa đổi. Cách dùng tại sink SQL đã khác. Giá trị đó vẫn có thể cần validation về độ dài, chính sách tên người dùng, authorization hoặc HTML encoding khi hiển thị.

### 3.1. Bind parameter không thay tên bảng hoặc tên cột

Placeholder `?` dùng cho **value**, không thay trực tiếp tên bảng, cột hay toàn bộ câu SQL. Nếu client được chọn tên cột sắp xếp, nên ánh xạ sang **hằng nằm trong danh sách cho phép**:

```java
static String selectSortColumn(String requested) {
    if ("name".equals(requested)) {
        return "name";
    }
    if ("created".equals(requested)) {
        return "created_at";
    }
    throw new IllegalArgumentException("unsupported sort column");
}
```

Sau đó có thể dùng một cột được chọn từ hai hằng:

```java
String column = selectSortColumn(requestedSort);
String sql = "SELECT id FROM users ORDER BY " + column;
```

Đầu vào không đi nguyên văn vào `ORDER BY`. Kết luận này phụ thuộc **toàn bộ đường return của `selectSortColumn`** chỉ chứa hằng được duyệt.

### 3.2. Vì sao escape bằng tay không phải đáp án chung?

Một thao tác tự viết như thay dấu nháy trong chuỗi:

```java
static String homemadeEscape(String value) {
    return value.replace("'", "''");
}
```

không nên được quảng bá là sanitizer SQL tổng quát. Tính đúng phụ thuộc SQL dialect, chế độ escape, kiểu dữ liệu và vị trí chèn. **PreparedStatement cho giá trị** giảm phụ thuộc vào việc tự dựng cú pháp bằng chuỗi.

## 4. Biểu diễn trạng thái taint trong phân tích tĩnh

Để mô phỏng, đặt:

\[
T(v) = \text{tập nhãn nguồn có thể ảnh hưởng đến giá trị } v
\]

Ví dụ:

```text
T("constant")    = {}
T(httpName)       = {HTTP_NAME}
T(filePayload)    = {FILE_CONTENT}
T(httpName + "!") = {HTTP_NAME}
T(httpName + filePayload) = {HTTP_NAME, FILE_CONTENT}
```

Đây là một **miền trừu tượng dạng tập nhãn**. Nó có thể cho biết nhiều nguồn ảnh hưởng tới cùng một giá trị.

### 4.1. Những quy tắc propagation đơn giản

| Câu lệnh/biểu thức | Propagation trong mô hình minh họa |
| --- | --- |
| `x = y` | `T(x) := T(y)` |
| `z = x + y` (nối chuỗi) | `T(z) := T(x) ∪ T(y)` |
| `z = x.trim()` | Thường giữ `T(x)` |
| `z = x.toLowerCase(...)` | Thường giữ `T(x)` |
| `z = helper(x)` | Theo summary/thân phương thức |
| `object.field = x` | Taint truyền vào vị trí field trên heap |
| `array[i] = x` | Taint truyền vào phần tử mảng có thể bị ghi |
| Join hai nhánh | Hợp nguồn có thể tới từ mỗi nhánh |

Với phép join:

```text
Nhánh A: T(result) = {HTTP}
Nhánh B: T(result) = {}

Sau join: T(result) = {HTTP}
```

Điều này có nghĩa **có thể chịu ảnh hưởng từ HTTP**, không có nghĩa cả hai đường runtime đều dùng dữ liệu HTTP.

### 4.2. Đáy, không có nhãn và unknown là ba khái niệm khác nhau

- `⊥`: Không có trạng thái có thể tới vị trí đang xét.
- `T(v)=∅`: Trạng thái tới được, nhưng **không có nguồn nào thuộc tập source được theo dõi** ảnh hưởng tới `v` theo mô hình.
- `Unknown/Top`: Analyzer chưa đủ thông tin để giới hạn tập nguồn/tác động.

**Không nên đồng nhất `T(v)=∅` với “giá trị chắc chắn an toàn cho mọi security sink”**: source có thể chưa được cấu hình; sink khác có policy khác.

## 5. Propagation qua biểu thức và phương thức Java

### 5.1. Chuỗi và hàm biến đổi

```java
static String formatDisplayName(String raw) {
    String trimmed = raw.trim();
    return "User: " + trimmed;
}
```

Nếu `raw` khác null và tainted, `trimmed` cùng return vẫn bị ảnh hưởng từ nguồn. Việc xóa khoảng trắng không tự làm chuỗi an toàn cho SQL/HTML/file.

Nếu `raw == null`, `raw.trim()` ném `NullPointerException`. Một analyzer cần xét **đường ngoại lệ**, không tự giả định phương thức đã return.

### 5.2. StringBuilder và tác dụng phụ trên object

```java
static String buildMessage(String input) {
    StringBuilder builder = new StringBuilder("Hello ");
    builder.append(input);
    return builder.toString();
}
```

`append` cập nhật trạng thái builder; `toString` tạo kết quả phụ thuộc nội dung đã append. Công cụ cần summary phù hợp hoặc phân tích state của đối tượng, không chỉ theo phép gán `String` trực tiếp.

### 5.3. Taint qua `Map` và `List`

```java
static String throughList(String userInput) {
    java.util.List<String> values = new java.util.ArrayList<>();
    values.add(userInput);
    return values.get(0);
}
```

Ở đây nhãn đi qua **state collection**. Một checker thiếu mô hình `List.add/get` có thể mất đường propagation hoặc trả unknown, tùy chiến lược. Việc thư viện thuộc JDK không bảo đảm mọi analyzer đều mô hình hóa mọi API.

### 5.4. Qua mảng và chỉ số

```java
static String throughArray(String userInput) {
    String[] values = new String[2];
    values[0] = userInput;
    values[1] = "fixed";
    return values[0];
}
```

Nếu `userInput` tainted:

```text
T(values[0]) = {HTTP}
T(values[1]) = {}
T(return)    = {HTTP}
```

Nếu thay return bằng `values[1]`, code thực trả `"fixed"`. Một analyzer **index-insensitive** gộp các phần tử thành một ô có thể báo dư rằng return vẫn tainted.

### 5.5. Field instance và alias

```java
final class Profile {
    String label;
}

static void save(Profile target, String userInput) {
    target.label = userInput;
}

static String load(Profile profile) {
    return profile.label;
}

static String roundTrip(String userInput) {
    Profile p = new Profile();
    Profile alias = p;
    save(alias, userInput);
    return load(p);
}
```

`p` và `alias` cùng trỏ một đối tượng. Dù `save` trả `void`, dữ liệu chảy qua field:

```text
userInput -> save(target, raw)
          -> Heap[Profile-object, label]
          -> load(profile).label
          -> roundTrip return
```

Một phân tích không theo **heap effect** hoặc không nhận ra alias có thể bỏ sót luồng này.

### 5.6. Static field

```java
final class InputCache {
    static String recent;
}

static void remember(String input) {
    InputCache.recent = input;
}

static String recall() {
    return InputCache.recent;
}
```

Dù hai phương thức không truyền tham số trực tiếp cho nhau, dữ liệu đi qua **static state**. Độ chính xác phụ thuộc thứ tự gọi, các phép ghi đè, thread và class loader.

## 6. Phân tích liên phương thức và method summary

Khi dữ liệu qua helper, checker có thể phân tích thân hàm hoặc dùng **summary**:

```text
readName(params):
  return taint includes taint(params["name"])

buildSql(name):
  return taint includes taint(name)

save(profile, raw):
  heap write profile.label with taint(raw)

Statement.executeQuery(sql):
  SQL_TEXT_EXECUTION_SINK(sql)
```

Một summary tốt phải bảo tồn mối quan hệ giữa đối số, giá trị trả về và hiệu ứng heap **với ngữ nghĩa đúng**.

### 6.1. Summary quá thô và mất tương quan

```java
static String select(boolean useUserInput, String input) {
    if (useUserInput) {
        return input;
    }
    return "fixed";
}

static String report(String userInput) {
    return select(false, userInput);
}
```

Với một caller bất kỳ, return của `select` **có thể** bị ảnh hưởng từ `input`. Nhưng với `report`, tham số boolean luôn `false`: return luôn `"fixed"`, không phụ thuộc input.

Summary thô:

```text
select return may be tainted if input tainted
```

có thể tạo false positive tại sink đọc return của `report`.

Summary nhạy theo điều kiện:

```text
if useUserInput == true:  return derives from input
if useUserInput == false: return constant "fixed"
```

giúp loại đường không khả thi.

### 6.2. Độ nhạy theo ngữ cảnh

Nếu cùng helper được gọi từ nơi có input tin cậy và nơi có input không tin cậy, **context-insensitive analysis** có thể gộp hai caller. **Context-sensitive analysis**, hoặc summary có quan hệ đủ mạnh, giúp tránh lan taint của caller này sang caller kia.

Tuy nhiên context sensitivity không tự động mô hình hóa reflection, aliasing, callback hay sanitizer custom. Những chiều chính xác này là riêng biệt.

## 7. Data dependency và control dependency

Những ví dụ trên chủ yếu là **explicit data flow**: dữ liệu được copy, nối hoặc đưa vào biểu thức trả về.

**Implicit flow** xảy ra khi nguồn điều khiển một nhánh và qua đó ảnh hưởng tới kết quả, dù không copy trực tiếp dữ liệu nguồn:

```java
static int revealChoice(boolean secret) {
    if (secret) {
        return 1;
    }
    return 0;
}
```

Không có lệnh `return secret`, nhưng giá trị trả về hoàn toàn tiết lộ `secret`.

Một checker SQL injection có thể chỉ theo explicit data flows; một phân tích **information-flow confidentiality** có thể cần theo cả **control dependencies**.

Không nên mặc định từ cụm “taint analysis” rằng công cụ hỗ trợ mọi implicit flow, exception-based flow hoặc side channel.

### 7.1. Integrity khác confidentiality

| Chính sách | Source | Sink | Mối lo |
| --- | --- | --- | --- |
| **Integrity/untrusted input** | HTTP request, dữ liệu client | SQL execution, file, process, template context | Dữ liệu ngoài có thể thay đổi thao tác nhạy cảm |
| **Confidentiality/sensitive data** | Token, secret, dữ liệu cá nhân | Log, telemetry hoặc đường gửi không được phép | Bí mật có thể bị tiết lộ |

Một giá trị có thể đáng tin về **tính toàn vẹn** nhưng vẫn là bí mật; hoặc có thể do client điều khiển mà không chứa bí mật. Nguồn và sink cần được khai báo theo đúng policy.

## 8. Validation, sanitization, output encoding và safe API

Những khái niệm này **không thay thế cho nhau**.

### 8.1. Validation kiểm tra miền hợp lệ

```java
static String requireSimpleName(String value) {
    if (value == null || !value.matches("[A-Za-z0-9_]{1,32}")) {
        throw new IllegalArgumentException("invalid name");
    }
    return value;
}
```

Validation giới hạn cấu trúc của giá trị, nhưng không chứng minh người dùng có **quyền** với object được nêu, hoặc giá trị phù hợp **mọi sink**.

Nếu dùng để chọn tên cột SQL, ánh xạ allowlist sang tên cột cố định thường mạnh và dễ kiểm chứng hơn một regex cho phép nhập identifier tùy ý.

### 8.2. Output encoding phải đúng ngữ cảnh

HTML text node, HTML attribute, JavaScript string, CSS và URL có quy tắc riêng.

Ví dụ minh họa dùng **OWASP Java Encoder** (là thư viện bên ngoài JDK):

```java
import org.owasp.encoder.Encode;

static String safeParagraph(String userText) {
    return "<p>" + Encode.forHtmlContent(userText) + "</p>";
}
```

Trong ví dụ này, `userText` nằm giữa thẻ `<p>` dưới dạng **HTML text content**. Phải dùng encoder phù hợp nếu giá trị được đưa vào thuộc tính; không chuyển tự động kết luận an toàn sang `<script>` hoặc CSS/URL.

### 8.3. Sanitization đúng ngữ cảnh

Nếu ứng dụng cho người dùng nhập **HTML giàu định dạng** với một tập thẻ được phép, có thể cần HTML sanitizer được thiết kế với allowlist thẻ/thuộc tính và parser đúng chuẩn. Việc gọi `replace("<", "")` không tương đương bảo đảm an toàn ngữ nghĩa của HTML.

### 8.4. Safe API giúp tách cú pháp và dữ liệu

- SQL: Bind parameter cho giá trị bằng `PreparedStatement`.
- Process: Ưu tiên không gọi qua shell và kiểm soát executable, flag, argument; việc truyền danh sách đối số không tự loại hết **argument injection** vào chương trình đích.
- File: Giới hạn tên và vùng truy cập; chỉ chuẩn hóa cú pháp đường dẫn chưa đủ để loại symlink/race.
- Logging: Theo policy bí mật, cần loại/redact dữ liệu nhạy cảm hoặc giới hạn những field được log.

**Không có sanitizer phổ quát** dành cho tất cả các sink.

## 9. Ví dụ HTML output: lưu ý XSS và context

Xét đoạn servlet minh họa (phụ thuộc `jakarta.servlet`):

```java
static void renderUnsafe(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response)
        throws java.io.IOException {
    String q = request.getParameter("q");
    response.setContentType("text/html;charset=UTF-8");
    response.getWriter().write("<p>" + q + "</p>");
}
```

Nếu `q` do client điều khiển, phép nối đưa nội dung vào phản hồi HTML mà không encoding. Theo ngữ cảnh, có nguy cơ XSS.

Một phiên bản phù hợp cho **HTML text content**:

```java
static void renderSafe(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response)
        throws java.io.IOException {
    String q = request.getParameter("q");
    response.setContentType("text/html;charset=UTF-8");
    response.getWriter().write(
        "<p>" + org.owasp.encoder.Encode.forHtmlContent(q) + "</p>"
    );
}
```

Phần này yêu cầu dependency OWASP Java Encoder. `q` vẫn là dữ liệu chưa tin cậy nhưng đã được mã hóa đúng cho vị trí **nội dung văn bản HTML**. Không dùng cùng một kết quả encoding để mặc định an toàn khi chèn vào JavaScript, CSS, URL hoặc cấu trúc HTML khác.

## 10. Ví dụ file path: `normalize()` không đủ để bảo đảm an toàn

```java
static byte[] unsafeRead(java.nio.file.Path root, String requested)
        throws java.io.IOException {
    java.nio.file.Path file = root.resolve(requested);
    return java.nio.file.Files.readAllBytes(file);
}
```

Nếu `requested` do client cung cấp, source có thể ảnh hưởng **đường dẫn** tại sink `Files.readAllBytes`. Một bước hạn chế sơ bộ:

```java
static byte[] checkedRead(java.nio.file.Path root, String requested)
        throws java.io.IOException {
    java.nio.file.Path base = root.toRealPath();
    java.nio.file.Path candidate = base.resolve(requested).normalize();

    if (!candidate.startsWith(base)) {
        throw new SecurityException("path outside allowed directory");
    }
    return java.nio.file.Files.readAllBytes(candidate);
}
```

Đoạn này kiểm tra đường dẫn **sau chuẩn hóa cú pháp**, nhưng **không phải một biện pháp hoàn chỉnh** khi có symlink hoặc thay đổi filesystem giữa kiểm tra và mở tệp. Giải pháp phù hợp phụ thuộc threat model: hạn chế tên file bằng whitelist, kiểm tra ownership/quyền, ràng buộc truy cập đường dẫn thực và cơ chế mở file an toàn khi attacker có thể tạo/đổi symlink.

Một analyzer chỉ thấy `normalize()` không nên mặc định coi mọi path sink được sanitize.

## 11. Heap aliasing, path sensitivity và weak update

Xét:

```java
final class Record {
    String value;
}

static String select(boolean firstChosen, String userInput) {
    Record first = new Record();
    Record second = new Record();

    first.value = "fixed";
    second.value = "fixed";

    Record selected = firstChosen ? first : second;
    selected.value = userInput;

    return first.value;
}
```

Nếu `userInput` tainted, hai đường thực:

| `firstChosen` | Giá trị `first.value` | Return tainted? |
| --- | --- | --- |
| `true` | `userInput` | Có |
| `false` | `"fixed"` | Không |

Một phân tích gộp đường sau `selected` có thể biết:

```text
PointsTo(selected) = {first, second}
T(userInput) = {HTTP}
```

Vì phép ghi có thể tác động tới một trong hai object, **weak update** bảo thủ có thể đánh dấu field `value` của cả hai là **có thể tainted**.

Nếu caller biết `firstChosen=false` nhưng checker đã làm mất điều kiện, một cảnh báo trên return có thể là false positive. **Đường dữ liệu trừu tượng** không phải lúc nào cũng tương ứng một đường runtime thực.

Ngược lại, strong update cả hai object khi chỉ một object được ghi có thể xóa thông tin cũ trên một object thực, làm mất các đường taint thật và tạo false negative.

## 12. Vì sao một source-to-sink trace chưa chắc chứng minh lỗ hổng?

Một trace giúp đưa ra **giả thuyết cần kiểm tra**. Phải hỏi:

- Nguồn có thật sự do tác nhân trong threat model điều khiển?
- Các điều kiện nhánh trên trace có thể cùng đúng?
- Những phương thức đích do dynamic dispatch có thực sự được gọi?
- Heap field/mảng có alias đúng như mô hình gợi ý?
- Sink có xử lý dữ liệu như **cú pháp/chỉ thị** hay chỉ như dữ liệu?
- Có API an toàn, validation, encoding hay sanitizer phù hợp trước sink?
- Quyền DB/process, authorization và các kiểm soát nghiệp vụ làm thay đổi tác động ra sao?

### 12.1. Luồng thật nhưng policy sai

```java
static void showName(String userInput) {
    System.out.println("Name: " + userInput);
}
```

Dữ liệu untrusted đi tới output thật. Nhưng nếu rule tìm **SQL injection**, `System.out.println` không phải SQL execution sink. Một rule khác có thể xét log forging, dữ liệu nhạy cảm hoặc tài nguyên logging. **Sink phải đi cùng policy**.

### 12.2. Đường không khả thi

```java
static String chooseSql(boolean useInput, String userInput) {
    if (useInput) {
        return "SELECT id FROM users WHERE name = '" + userInput + "'";
    }
    return "SELECT id FROM users WHERE active = TRUE";
}

static String reportQuery(String userInput) {
    return chooseSql(false, userInput);
}
```

`chooseSql` có đường trả SQL bị ảnh hưởng từ input ở một số caller, nhưng ở `reportQuery` đối số đầu luôn là `false`. Return tại call site này **không** chịu ảnh hưởng từ `userInput`. Nếu checker gộp nhiều caller và báo flow từ `reportQuery` tới SQL sink, cần kiểm tra điều kiện này trước khi phân loại.

## 13. False positive: các nguyên nhân thường gặp

| Nguyên nhân | Dấu hiệu | Hướng kiểm tra |
| --- | --- | --- |
| Gộp nhánh | Trace đòi hai điều kiện không thể cùng đúng | Dựng path condition |
| Gộp caller | Helper được gọi từ nơi an toàn và không an toàn | Kiểm tra call-site arguments, summary |
| Gộp heap/array | Taint lan từ field/index khác | Phân tích points-to, object identity và chỉ số |
| Không hiểu safe API | Wrapper của PreparedStatement bị đánh dấu như SQL concat | Kiểm tra implementation và model JDBC |
| Source quá rộng | Hằng/giá trị chỉ do code nội bộ tạo bị coi user-controlled | Xác nhận trust boundary |
| Sink quá rộng | API không diễn giải input theo policy nguy hiểm | Đọc hợp đồng API |
| Bỏ qua guard | Có kiểm tra loại trừ trước sink nhưng trace không giữ | Đối chiếu CFG, exception |
| Trạng thái static bị gộp | Lần khởi tạo khác nhau bị trộn | Kiểm tra lifecycle và thứ tự gọi |

**Không tái hiện sau vài test chưa đủ để gắn nhãn false positive.** Cần chứng cứ rằng đường vi phạm policy không khả thi hoặc sink không nguy hiểm theo ngữ cảnh.

## 14. False negative: khi công cụ không nhìn thấy đường dữ liệu thật

Một scanner có thể bỏ sót khi:

1. Source chưa cấu hình, ví dụ dữ liệu queue được cho là nội bộ nhưng thực ra bị tác nhân ngoài ảnh hưởng.
2. Sink là wrapper/custom API chưa được khai báo.
3. Thiếu model cho `Map`, `List`, `StringBuilder` hoặc custom sanitizer.
4. Mất alias hoặc hiệu ứng ghi heap trước khi return/throw.
5. Call graph không resolve reflection, callback hoặc dynamic dispatch.
6. Một sanitizer được mô hình hóa quá lạc quan, ví dụ coi `trim()` là sạch cho mọi HTML context.
7. Analysis timeout, vượt call-depth/path budget hoặc có phần mã bị exclude.
8. Rule chưa bật, issue bị suppression hoặc classpath không đầy đủ.

**Không báo lỗi không đồng nghĩa đã chứng minh không có đường source→sink.** Cần đọc phạm vi rule, hành vi với unknown calls và trạng thái phân tích hoàn tất.

## 15. Đọc một báo cáo taint trong IDE và CI

Báo cáo minh họa:

```text
Rule: POSSIBLE_SQL_INJECTION
Severity: High
Confidence: Medium

Source:
  params["name"] from incoming HTTP request

Propagation:
  readName(params) return
  -> lookupUnsafe.name
  -> buildSql(name)
  -> string concatenation
  -> buildSql return

Sink:
  Statement.executeQuery(sql)

Conclusion:
  Untrusted input may affect executable SQL text
```

Đây không phải định dạng bắt buộc của sản phẩm nào.

### Quy trình triage

1. **Đọc rule:** đang bảo vệ tài sản và sink nào?
2. **Kiểm tra source:** có nằm trong threat model và là input có thể kiểm soát không?
3. **Theo từng bước propagation:** có đúng với Java semantics, aliasing và library model không?
4. **Kiểm tra nhánh/ngoại lệ:** flow có vượt qua những guard hoặc đường throw không khả thi không?
5. **Xác nhận sink:** code có dùng chuỗi như cú pháp, filename, URL, output hay dữ liệu thông thường?
6. **Xác minh các biện pháp đã có:** PreparedStatement, allowlist, encoder đúng ngữ cảnh, kiểm tra quyền.
7. **Đánh giá tác động:** quyền truy cập, dữ liệu, phạm vi người dùng và hậu quả nghiệp vụ.
8. **Phân loại:** true positive, potential, false positive, modeling gap hoặc accepted risk.
9. **Sửa ở đúng chỗ:** ưu tiên safe API và thiết kế, không chỉ xóa cảnh báo.
10. **Chạy lại:** test và static analysis trên cùng phiên bản, lưu ghi chú/bằng chứng review.

### 15.1. Suppression không thay thế runtime fix

Nếu `query` vẫn được tạo bằng nối chuỗi từ request, một annotation suppress không làm SQL an toàn hơn. Chỉ suppress khi có **bằng chứng cụ thể**, phạm vi hẹp và chính sách xem lại.

### 15.2. CI pass không phải chứng nhận bảo mật tuyệt đối

Giả sử:

```text
Static analysis: PASSED
New High findings: 0
Existing baseline findings: 20
External calls not modeled: 9
```

Có thể kết luận **quality gate đã được thỏa** theo phạm vi/cấu hình hiện tại, không thể khẳng định mọi source/sink Java đều được bảo vệ. Baseline, missing models và các đường unknown phải được theo dõi riêng.

## 16. Taint dựa trên những nền tảng phân tích nào?

| Nền tảng | Vai trò trong taint analysis |
| --- | --- |
| CFG | Xác định đường đi nguồn–sink và các nhánh |
| Data-flow | Truyền nhãn qua lệnh và join |
| Abstract interpretation | Biểu diễn tập nguồn ảnh hưởng, tính fixpoint |
| Interprocedural analysis | Theo đối số, return, callback và call graph |
| Heap/aliasing | Theo field, mảng, collection và static |
| Context sensitivity | Phân biệt caller và đối số |
| Path sensitivity | Loại đường không khả thi hoặc đã được bảo vệ |
| Symbolic execution | Giải ràng buộc đường đi, tìm witness |
| Library summaries | Mô hình source/sink/sanitizer/propagation của API |
| Soundness/limits | Phạm vi và độ tin cậy của kết luận |

### 16.1. Vòng lặp và điểm cố định

```java
static String joinNames(java.util.List<String> names) {
    String result = "";
    for (String name : names) {
        result += name;
    }
    return result;
}
```

Nếu list có thể chứa tên chưa tin cậy, nhãn `result` có thể chuyển từ `∅` sang `{USER_NAME}` rồi ổn định. Bộ phân tích không cần chạy với mọi độ dài list runtime; nó có thể lan truyền trạng thái trừu tượng qua cạnh quay lại cho đến khi đạt điểm cố định.

## 17. Những hiểu lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Untrusted nghĩa là độc hại.” | Chỉ nghĩa chưa được bảo đảm về nguồn/hợp đồng. |
| “Tainted nghĩa là chắc chắn khai thác được.” | Phải có sink, đường khả thi và điều kiện nguy hiểm. |
| “Đã trim/lowercase thì sạch.” | Thường vẫn chịu ảnh hưởng từ nguồn. |
| “Đã đi qua sanitizer thì an toàn ở mọi nơi.” | Bảo vệ phụ thuộc ngữ cảnh và policy. |
| “PreparedStatement xóa nguồn taint.” | Input vẫn untrusted nhưng được bind thành value thay vì cú pháp SQL. |
| “HTML escaping cho text đủ cho JavaScript.” | Các context có quy tắc khác nhau. |
| “normalize() chặn mọi file traversal.” | Chưa giải symlink, race, quyền và phạm vi đường dẫn. |
| “Không có cảnh báo là không có lỗ hổng.” | Có thể thiếu source/sink/model hoặc analysis incomplete. |
| “Taint chỉ qua String.” | Taint còn qua object, field, array, collection, static, numeric và control dependence tùy rule. |
| “Annotation làm code runtime an toàn hơn.” | Annotation có thể chỉ thay đổi giả định của analyzer. |


## 18. Bài tập thực hành

### Bài 1 — Gắn nhãn source, propagation, sink

```java
static String fromRequest(java.util.Map<String, String> params) {
    return params.get("query");
}

static String makeSql(java.util.Map<String, String> params) {
    return "SELECT id FROM users WHERE name = '"
            + fromRequest(params) + "'";
}
```

Giả sử `params` là dữ liệu HTTP và return của `makeSql` được truyền vào `Statement.executeQuery`. Hãy đánh dấu các bước source → return → concatenation → sink.

### Bài 2 — Chuỗi đã biến đổi có còn tainted không?

```java
static String format(String raw) {
    String trimmed = raw.trim();
    String lower = trimmed.toLowerCase(java.util.Locale.ROOT);
    return "name=" + lower;
}
```

Giả sử `raw` khác null và được gắn nhãn `{HTTP}`. Viết tập nhãn cho `trimmed`, `lower` và return. Vì sao không nên gọi `toLowerCase` là sanitizer chung?

### Bài 3 — PreparedStatement vẫn nhận untrusted input

```java
static void query(java.sql.Connection connection, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(
                     "SELECT id FROM users WHERE name = ?")) {
        statement.setString(1, name);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

Nếu `name` đến từ HTTP request, nhãn nguồn có biến mất không? Vì sao cách dùng này khác `Statement.executeQuery` với câu SQL nối trực tiếp từ `name`?

### Bài 4 — Field và alias

```java
final class DataBox {
    String content;
}

static String pass(String userInput) {
    DataBox first = new DataBox();
    DataBox alias = first;

    alias.content = userInput;
    return first.content;
}
```

Nhãn taint nằm ở đâu trên heap sau phép gán? Nếu phân tích không biết `first` và `alias` trỏ cùng object, có thể xảy ra sai lệch nào?

### Bài 5 — Mảng phân biệt theo chỉ số

```java
static String readFixed(String userInput) {
    String[] values = new String[2];
    values[0] = userInput;
    values[1] = "fixed";
    return values[1];
}
```

Theo ngữ nghĩa Java, return có chịu ảnh hưởng của `userInput` không? Một mô hình gộp tất cả phần tử thành một abstract location có thể kết luận sai thế nào?

### Bài 6 — Mất path condition

```java
static String select(boolean takeInput, String input) {
    if (takeInput) {
        return input;
    }
    return "fixed";
}

static String report(String userInput) {
    return select(false, userInput);
}
```

Một cảnh báo nói return của `report` có thể tainted. Hãy giải thích đường nào bị gộp sai và chứng cứ có thể dùng để loại cảnh báo.

### Bài 7 — HTML text và ngữ cảnh JavaScript

Một giá trị đã được xử lý bằng encoder dành cho nội dung văn bản `<p>`. Sau đó, lập trình viên đặt cùng chuỗi đã encode trực tiếp vào phần nội dung `<script>`. Có thể mặc định chuỗi đã an toàn không? Giải thích loại thông tin về sink còn thiếu.

### Bài 8 — SQL identifier và allowlist

Client được phép chọn `"name"` hoặc `"created"` để sắp xếp. Hãy giải thích vì sao ánh xạ hai lựa chọn thành các hằng `"name"` và `"created_at"` khác với nối nguyên input vào `ORDER BY`. Vì sao `?` trong PreparedStatement không đóng vai trò thay tên cột?

### Bài 9 — Kiểm tra đường dẫn chưa hoàn chỉnh

```java
static byte[] load(java.nio.file.Path base, String requested)
        throws java.io.IOException {
    java.nio.file.Path path = base.resolve(requested).normalize();
    return java.nio.file.Files.readAllBytes(path);
}
```

Xác định source và sink. Nêu ít nhất hai điều mà `normalize()` không tự bảo đảm.

### Bài 10 — Luồng dữ liệu ngầm

```java
static int reveal(boolean secret) {
    return secret ? 1 : 0;
}
```

Có phép copy trực tiếp giá trị `secret` vào return không? Kết quả có tiết lộ thông tin về `secret` không? Một taint rule chỉ theo explicit flows có thể bỏ sót trường hợp này như thế nào?

### Bài 11 — Thiếu mô hình thư viện

Một hàm custom `protectHtml` được khai báo sanitizer trong cấu hình analyzer, nhưng implementation chỉ dùng `String.trim()`. Sau đó return được nối trực tiếp vào HTML response. Vì sao kết quả “không có issue” có thể là false negative? Cần sửa gì?

### Bài 12 — False positive hay chưa xác minh?

Một scanner báo taint tới SQL sink. Nhóm chạy 30 test đều pass và không thấy truy vấn lỗi. Có đủ để kết luận false positive không? Nêu một chứng cứ mạnh hơn cần tìm.

### Bài 13 — Taint qua trạng thái static

```java
final class PendingRequest {
    static String value;
}

static void write(String requestValue) {
    PendingRequest.value = requestValue;
}

static String read() {
    return PendingRequest.value;
}
```

Vẽ đường truyền từ input `requestValue` tới return của `read`. Nếu chương trình xử lý nhiều request đồng thời, cần bổ sung những điều gì khi đánh giá đường thực?

### Bài 14 — Một report ghi unknown

Một trace được xây từ HTTP body qua service, `List.add`, `List.get`, helper `buildSql` rồi tới `executeQuery`. Analyzer không có summary đầy đủ cho `List.get` và ghi trạng thái `UNKNOWN`. Được phép kết luận an toàn không? Nêu ba bước tiếp theo.

### Bài 15 — Bảo vệ bí mật khác bảo vệ integrity

Một ứng dụng đọc API token từ secret manager, sau đó ghi thẳng token ra log. Checker chỉ bật source HTTP request và SQL injection sink. Nó có bắt buộc phát hiện sự cố không? Policy nào phù hợp hơn?

### Bài 16 — True positive, potential issue và accepted risk

Một trace đi từ input client qua helper vào một API thực thi SQL động. Phân tích cho thấy đường đi khả thi, database có quyền đọc dữ liệu nhạy cảm và không có PreparedStatement hoặc validation phù hợp. Hãy phân biệt ba tình huống: đã xác nhận đường lỗi; chưa có đủ chứng cứ; tổ chức biết rủi ro nhưng chấp nhận có điều kiện.

## 19. Gợi ý đáp án và cách lập luận

- **Bài 1:** `params.get("query")` là source, return của `fromRequest` mang taint, `makeSql` ghép dữ liệu vào câu SQL, rồi `Statement.executeQuery` là SQL sink. Cần kiểm tra call-site thực sự sử dụng return.
- **Bài 2:** `T(trimmed)=T(lower)=T(return)={HTTP}` trong mô hình propagation thông thường. Cắt khoảng trắng và đổi chữ thường không bảo đảm an toàn cú pháp cho mọi sink.
- **Bài 3:** `name` vẫn đến từ nguồn chưa tin cậy. `PreparedStatement` bind nó làm **dữ liệu** thay vì ghép nguyên văn vào **cú pháp SQL**. Vẫn phải xét authorization và validation nghiệp vụ.
- **Bài 4:** `Heap[DataBox-object, content]` mang nhãn nguồn của `userInput`. `first` và `alias` là must-alias; thiếu alias có thể làm đứt propagation và gây false negative.
- **Bài 5:** Không. Return luôn là `"fixed"`. Mô hình array-insensitive có thể lan nhãn của `values[0]` sang `values[1]` và báo dư.
- **Bài 6:** `takeInput=false` tại call site của `report` nên nhánh return `input` không thể chạy. Nếu cảnh báo chỉ dựa trên đường đó, đó là false positive theo mã đang xét.
- **Bài 7:** Không. Encoding cho HTML text node không mặc định an toàn cho JavaScript; phải xét ngữ cảnh JS, cơ chế tuần tự hóa giá trị và API tạo nội dung script. Ưu tiên tránh biến input thành mã thực thi.
- **Bài 8:** Hàm allowlist chỉ tạo một trong hai hằng đã định nghĩa; input không được phép chọn cú pháp SQL tùy ý. Placeholder `?` dùng cho value, không phải identifier.
- **Bài 9:** `requested` là source; `Files.readAllBytes` là sink. `normalize()` không tự kiểm tra quyền/ràng buộc trong base, không loại symlink và race condition.
- **Bài 10:** Không có copy trực tiếp, nhưng return tiết lộ `secret` qua control dependence. Rule chỉ theo explicit flow có thể không đánh dấu kết quả là sensitive.
- **Bài 11:** Khai báo sanitizer làm checker tin rằng input đã được xử lý an toàn, trong khi `trim` không mã hóa HTML. Phải sửa implementation bằng bảo vệ đúng ngữ cảnh và điều chỉnh library model/annotation theo hành vi thực.
- **Bài 12:** Chưa đủ. Test hữu hạn không chứng minh mọi đường không khả thi. Cần đối chiếu trace với guard, source, sink và thử chứng minh không có đường vi phạm policy hoặc có safe API đúng ngữ nghĩa.
- **Bài 13:** `requestValue → write parameter → PendingRequest.value → read return`. Phải xét thứ tự gọi, ghi đè, concurrency, data race, thread lifecycle và runtime class identity.
- **Bài 14:** Không. `UNKNOWN` nghĩa chưa có kết luận. Cần kiểm tra summary của collection, thử tái hiện/kiểm tra flow bằng test, bổ sung mô hình hoặc mở rộng phạm vi phân tích rồi chạy lại.
- **Bài 15:** Không bắt buộc. Cần policy **confidentiality** với secret source và logging sink, thay vì chỉ policy integrity HTTP-to-SQL.
- **Bài 16:** Nếu có witness và hành vi vi phạm policy, có cơ sở phân loại true positive; nếu đường chưa đủ chứng cứ, ghi potential/inconclusive; accepted risk là quyết định quản trị sau khi đã hiểu rủi ro, không phải cách gán một bug thành false positive.

## 20. Checklist áp dụng vào dự án Java

Khi chọn hoặc cấu hình một taint analyzer, hãy xác minh:

- [ ] Các source có khớp trust boundary thật của ứng dụng?
- [ ] Sink có đủ các API nhạy cảm và wrapper tự viết?
- [ ] Các loại input (HTTP, webhook, queue, file, database) được xử lý đúng nguồn gốc?
- [ ] Library summary có phản ánh String, collections, JDBC, servlet, template engine và framework đang dùng?
- [ ] Phân tích có theo được argument, return, field, static, mảng và alias?
- [ ] Sanitizer được khai báo **đúng ngữ cảnh** và implementation thực sự đáp ứng hợp đồng?
- [ ] Cảnh báo có đường source-to-sink rõ ràng, có điều kiện nhánh/caller cần kiểm tra?
- [ ] Có xử lý unknown, timeout, unresolved call và excluded code trong báo cáo?
- [ ] Đã phân biệt issue mới, issue baseline, suppressed và accepted risk?
- [ ] Lỗi được sửa bằng safe API/thiết kế phù hợp, có regression test?
- [ ] Trạng thái CI là kết quả scanner thực, không chỉ quality gate màu xanh?
- [ ] Reviewer biết phân biệt “nguồn chưa tin cậy”, “flow tới sink”, “có thể vi phạm” và “đã chứng minh vi phạm”?

## 21. Tổng kết kiến thức

- **Taint analysis** theo dõi ảnh hưởng của dữ liệu từ **source**, qua các phép biến đổi/lan truyền, tới **sink** theo một chính sách bảo mật cụ thể.
- **Untrusted không đồng nghĩa malicious; tainted không đồng nghĩa exploitable.** Cần kiểm tra điều kiện đường đi, ngữ nghĩa sink, trust boundary và biện pháp bảo vệ.
- Taint có thể đi qua **chuỗi, collection, field, mảng, static state, alias, đối số và return**; phân tích liên phương thức/heap là quan trọng để không bỏ sót đường dài.
- **Không có sanitizer dùng chung cho mọi sink.** SQL value nên bind parameter; SQL identifier cần allowlist; HTML text, attribute, JavaScript, đường dẫn file và process có yêu cầu riêng.
- **False positive** thường đến từ gộp đường/caller/heap hoặc thiếu model safe API. **False negative** có thể đến từ thiếu source, sink, propagation, call graph hoặc tin sanitizer sai.
- Phân tích dữ liệu không tin cậy phụ thuộc **CFG, data-flow, abstract interpretation, alias analysis, summary và path/context sensitivity**; mức độ chính xác đi kèm giới hạn chi phí.
- Khi đọc cảnh báo SAST trong IDE/build/CI, cần kiểm tra **source → propagation → sink → điều kiện → bảo vệ → bằng chứng**, thay vì quyết định chỉ theo mức severity.
- **CI pass** không chứng minh ứng dụng không còn rủi ro bảo mật: phải xem scope, version, rule, classpath, timeout, baseline và unknown.

**Thuật ngữ:** source, sink, taint propagation, trust boundary, data dependency, implicit flow, sanitization, validation, contextual output encoding, prepared statement, source-to-sink trace, method summary, interprocedural analysis, heap aliasing, field sensitivity, path sensitivity, context sensitivity, false positive, false negative, modeling gap, unknown.

**Định hướng đọc thêm:** Các khái niệm data-flow/abstract interpretation của static analysis; hướng dẫn của OWASP về phòng chống injection/XSS theo ngữ cảnh; hợp đồng API JDBC, Servlet và OWASP Java Encoder đúng phiên bản. Các tên rule, mô hình nhãn, trace và kết quả trong bài là **ví dụ giảng dạy**, không khẳng định một sản phẩm SAST bất kỳ mặc định hỗ trợ hết các luồng hay bảo đảm tuyệt đối không có lỗ hổng.

