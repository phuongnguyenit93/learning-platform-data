# Vì sao có đường truyền đáng ngờ chưa đủ để kết luận khả năng khai thác

## Mục tiêu học tập

Một công cụ phân tích taint báo rằng dữ liệu từ request có thể đi tới câu SQL, lệnh hệ điều hành, đường dẫn file hoặc đầu ra HTML. Đó là một tín hiệu quan trọng, nhưng **một đường truyền dữ liệu đáng ngờ chưa tự chứng minh kẻ tấn công có thể khai thác lỗi**. Cần xác định dữ liệu có thực sự do tác nhân không tin cậy kiểm soát hay không, đường đi có khả thi trong điều kiện chạy thật không, điểm nhận dữ liệu diễn giải nó theo ngữ cảnh nào, và có biện pháp bảo vệ phù hợp nằm giữa nguồn với điểm nguy hiểm hay không.

Bài thuộc chương **Dữ liệu không tin cậy** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Nội dung nối nguyên lý luồng dữ liệu, call graph, điều kiện đường đi, mô hình source/sink/sanitizer và việc đọc cảnh báo bảo mật trong Java. Trọng tâm là đánh giá **khả năng khai thác** (*exploitability*) một cách có căn cứ, thay vì coi mọi cảnh báo taint là lỗ hổng đã được xác nhận.

Sau bài học, bạn có thể:

- Phân biệt **nguồn dữ liệu** (*source*), **điểm nhận dữ liệu** (*sink*), **đường truyền taint** và **điều kiện khai thác**.
- Đánh giá dữ liệu có thể được attacker kiểm soát đến mức nào, có tới được sink trong cấu hình triển khai hay không và sink diễn giải dữ liệu theo ngữ cảnh nào.
- Phân biệt **validation**, **encoding**, **sanitization** và **parameterization**; hiểu vì sao không có một hàm “sanitize mọi thứ”.
- Nhận diện các giới hạn do path feasibility, alias, call graph, reflection, thư viện, cấu hình, quyền truy cập và môi trường triển khai.
- Đọc đúng cảnh báo SQL injection, XSS, command injection, path traversal và SSRF trong mã Java.
- Phân loại cảnh báo thành lỗi đã xác nhận, nguy cơ có điều kiện, false positive có bằng chứng hoặc chưa đủ dữ liệu để kết luận.
- Xây dựng quy trình xác minh an toàn bằng review, test trong môi trường kiểm soát và cấu hình IDE/build/CI.

## 1. Đường truyền taint nói điều gì?

**Taint analysis** theo dõi dữ liệu bắt nguồn từ những nơi được đánh dấu là không tin cậy, qua phép gán, lời gọi, biến đổi và cấu trúc dữ liệu, cho tới những nơi có thể gây tác động bảo mật.

Ba khái niệm cơ bản:

- **Source:** điểm dữ liệu đi vào phạm vi phân tích và được gắn nhãn không tin cậy, ví dụ tham số HTTP, header, cookie, message queue, file upload hoặc dữ liệu từ một hệ thống ngoài.
- **Sink:** thao tác mà dữ liệu có thể ảnh hưởng tới cú pháp, quyền hoặc tác động nhạy cảm, ví dụ thực thi SQL, gọi tiến trình, dựng HTML, truy cập file hoặc gửi HTTP request.
- **Propagation:** cách nhãn taint được truyền qua biến, trường, tham số, giá trị trả về, collection, object và lời gọi phương thức.

Ví dụ:

```java
static void search(HttpServletRequest request,
                   Connection connection) throws SQLException {
    String name = request.getParameter("name"); // source
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    Statement statement = connection.createStatement();
    statement.executeQuery(sql);                // sink
}
```

Một analyzer có thể dựng đường:

```text
request.getParameter("name")
    → name
    → nối chuỗi SQL
    → statement.executeQuery(sql)
```

Đường này cho thấy **dữ liệu được đánh dấu từ source có thể ảnh hưởng tới đối số của sink**. Đây là bằng chứng cần điều tra. Nó chưa trả lời đầy đủ:

- Endpoint có được expose cho attacker không?
- Attacker có quyền gửi request và kiểm soát trường name không?
- Có validation, encoding, parameterization hoặc ràng buộc nào mà analyzer không mô hình hóa không?
- Đường gọi có khả thi trong cấu hình triển khai đang xét không?
- Sink thực sự diễn giải chuỗi theo ngữ nghĩa SQL nào?
- Tài khoản database có quyền gì và tác động có thể xảy ra là gì?

### 1.1. Taint là nhãn phân tích, không phải tính chất “xấu” của chuỗi

Một chuỗi có taint không nhất thiết chứa payload nguy hiểm. Ví dụ tên hiển thị do người dùng nhập vẫn là dữ liệu không tin cậy, nhưng có thể được xử lý an toàn nếu nó được truyền như **giá trị tham số SQL** hoặc được encode đúng ngữ cảnh HTML.

Ngược lại, một chuỗi không bị analyzer đánh dấu taint vẫn có thể nguy hiểm nếu:

- Source chưa được khai báo.
- Dữ liệu đến qua reflection, native code, thư viện hoặc một kênh chưa được mô hình hóa.
- Taint bị mất nhãn do một sanitizer giả hoặc cấu hình sai.
- Dữ liệu nhạy cảm/đặc quyền được đưa vào sink theo cách không an toàn nhưng không thuộc loại taint mà rule đang kiểm tra.

Do đó, **“tainted” không đồng nghĩa “malicious”**, và **“untainted” trong báo cáo không đồng nghĩa “đã được chứng minh an toàn”**.

## 2. Từ đường truyền tới khả năng khai thác

Một đường source-to-sink thường chỉ trở thành vấn đề khai thác được khi nhiều điều kiện phù hợp cùng tồn tại. Có thể đánh giá theo sáu câu hỏi:

1. **Attacker control:** tác nhân không tin cậy có thể ảnh hưởng tới dữ liệu ở source hay không, và kiểm soát được phần nào?
2. **Reachability:** entrypoint và nhánh dẫn tới sink có thể xảy ra trong cấu hình thực tế không?
3. **Data semantics:** dữ liệu đi tới sink có còn được diễn giải như cú pháp/lệnh/đường dẫn/đích mạng hay đã được tách thành giá trị an toàn?
4. **Effective defenses:** validation, encoding, parameterization, allowlist hoặc kiểm soát khác có thực sự áp dụng trên mọi đường liên quan không?
5. **Environment and privileges:** sink chạy với quyền gì, kết nối tới đâu, cấu hình và giới hạn mạng/file/process ra sao?
6. **Impact:** nếu điều kiện xảy ra, tác động có thể là gì và có rào cản giảm thiểu nào?

```mermaid
flowchart TD
    S["Source: dữ liệu đầu vào"] --> C{"Attacker kiểm soát được?"}
    C -->|"Không hoặc bị giới hạn"| R["Đánh giá mức kiểm soát và nguồn"]
    C -->|"Có thể"| P{"Đường tới sink có khả thi?"}
    P -->|"Không trong scope đã chứng minh"| F["Có thể là cảnh báo không khai thác được trong scope"]
    P -->|"Có thể"| D{"Bảo vệ đúng ngữ cảnh và mọi đường?"}
    D -->|"Có, có bằng chứng"| M["Đánh giá lại sink và hiệu lực bảo vệ"]
    D -->|"Không hoặc chưa rõ"| K["Kiểm tra sink, môi trường và quyền"]
    K --> I["Đánh giá tác động và xác minh có kiểm soát"]
```

Sơ đồ này là **khung triage**, không phải công thức toán học khẳng định mọi lỗ hổng phải có đúng sáu bước theo một thứ tự duy nhất. Có thể phát hiện một điều kiện không thể xảy ra từ sớm; cũng có thể một source không trực tiếp do attacker tạo nhưng attacker vẫn điều khiển được gián tiếp qua dữ liệu lưu trữ hoặc cấu hình.

### 2.1. Mức độ kiểm soát của attacker có nhiều dạng

| Tình huống | Attacker kiểm soát gì? | Điều cần xác minh |
| --- | --- | --- |
| Request parameter | Có thể gửi giá trị trong phạm vi giao thức và giới hạn server | Authentication, authorization, validation, giới hạn kích thước |
| HTTP header/cookie | Có thể đặt hoặc thay đổi một số header/cookie | Proxy có ghi đè không, header được tin cậy từ đâu |
| Dữ liệu database | Có thể ảnh hưởng gián tiếp qua chức năng ghi dữ liệu | Ai được ghi, dữ liệu có được import từ bên ngoài không |
| File trong thư mục chia sẻ | Có thể thay nội dung hoặc tên file | Quyền ghi, symlink, job xử lý file, thời điểm đọc |
| Message queue | Có thể gửi message trực tiếp hoặc qua service khác | Producer được phép, schema, chữ ký, tenant isolation |
| Cấu hình triển khai | Có thể ảnh hưởng biến môi trường hoặc secret trong một số môi trường | Ai quản lý cấu hình, quyền deploy, nguồn artifact |
| Giá trị nội bộ | Có thể bị tính toán từ nhiều dữ liệu đầu vào | Công thức, invariant, trạng thái và call path |

**Không nên đánh giá source chỉ bằng tên API.** getParameter() thường là source không tin cậy trong web application, nhưng một method nhận chuỗi từ database có thể cũng cần coi là source nếu database chứa nội dung do người dùng nhập trước đó. Ngược lại, một cấu hình nội bộ được kiểm soát chặt có thể có threat model khác với request công khai.

### 2.2. Attacker không nhất thiết kiểm soát toàn bộ chuỗi

Ví dụ:

```java
String tenant = authenticatedUser.getTenantId();
String reportId = request.getParameter("reportId");
String fileName = tenant + "/" + reportId + ".csv";
```

Attacker có thể kiểm soát reportId, nhưng không nhất thiết kiểm soát tenant. Dù vậy, nếu reportId có thể chứa dấu phân cách hoặc thành phần đường dẫn, nó vẫn có thể ảnh hưởng đường dẫn cuối. Phân tích cần theo dõi **thành phần nào do ai kiểm soát**, chứ không chỉ gắn nhãn cả chuỗi là “user input”.

Một analyzer có thể gộp toàn bộ chuỗi thành một nhãn taint duy nhất; khi đó nó không giữ được khác biệt giữa thành phần tin cậy và không tin cậy. Điều này thường làm cảnh báo thận trọng hơn.

## 3. Reachability: đường trong call graph có thể không phải đường chạy thực tế

Static analyzer có thể dựng call graph bảo thủ, thêm nhiều cạnh để bao phủ các đích gọi có thể xảy ra. Đường source-to-sink được tìm thấy trên call graph đó là **đường có thể theo mô hình**, chưa chắc tồn tại trong cấu hình triển khai cụ thể.

Ví dụ:

```java
interface QueryExecutor {
    void execute(String query);
}

final class LoggingExecutor implements QueryExecutor {
    public void execute(String query) {
        System.out.println(query);
    }
}

final class JdbcExecutor implements QueryExecutor {
    public void execute(String query) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute(query);
        }
    }
}
```

QueryExecutor.execute có hai implementation. Một call site có thể gọi qua interface:

```java
static void run(QueryExecutor executor, String input) {
    executor.execute(input);
}
```

Nếu analyzer không biết cấu hình dependency injection, nó có thể xem cả hai implementation là đích có thể. Đường tới SQL sink trong JdbcExecutor có thể được báo dù môi trường đang xét chỉ đăng ký LoggingExecutor.

Tuy nhiên, không thể chỉ dựa trên một test hoặc một cấu hình local để loại bỏ JdbcExecutor khỏi scope production. Cần bằng chứng từ cấu hình runtime, module wiring, container, profile và cách deploy thực tế.

### 3.1. Điều kiện nhánh có thể làm đường không khả thi

```java
static void maybeExecute(boolean enabled, String input) {
    if (enabled && input == null) {
        return;
    }

    if (enabled && input != null) {
        executeSafely(input);
    }
}
```

Một path-sensitive analyzer có thể giữ điều kiện enabled và input != null qua nhánh. Một phân tích chỉ gộp trạng thái có thể mất tương quan và tạo thêm tổ hợp không xảy ra.

Với nhiều nhánh, điều kiện đường đi có thể trở nên phức tạp. Symbolic execution hoặc SMT có thể kiểm tra tính khả thi của path condition, nhưng vẫn phụ thuộc mô hình kiểu dữ liệu, heap, lời gọi và giới hạn giải.

### 3.2. Giới hạn do vòng lặp và đệ quy

Nếu executor chỉ unroll vòng lặp tới một giới hạn, các đường sâu hơn có thể chưa được tạo. Tương tự, giới hạn độ sâu call stack có thể bỏ sót đường qua nhiều helper hoặc recursion.

Một báo cáo ghi “không tìm thấy source-to-sink path” chỉ có ý nghĩa trong **phạm vi đã duyệt và rule đã chạy**. Nếu tool dừng do timeout hoặc resource limit, phải giữ trạng thái chưa kết luận.

### 3.3. Reflection, callback và mã động

Java có thể gọi phương thức qua reflection, proxy, service loader, callback, event listener hoặc dynamic class loading. Nếu call graph thiếu những đích này, một đường thực có thể bị bỏ sót. Nếu call graph thêm quá nhiều đích, đường giả có thể xuất hiện.

Hãy kiểm tra:

- Framework có đăng ký handler/controller qua annotation hoặc configuration không?
- Reflection có tên lớp/phương thức đến từ dữ liệu ngoài không?
- Callback được gọi đồng bộ hay bất đồng bộ?
- Thư viện có native method hoặc plugin extension không?
- Cấu hình production có khác test/local không?

## 4. Sink quyết định ngữ cảnh diễn giải dữ liệu

Một chuỗi chỉ nguy hiểm theo một **ngữ cảnh sử dụng**. Chuỗi không tin cậy được đưa vào SQL, HTML, shell, đường dẫn file hoặc URL có các yêu cầu bảo vệ khác nhau.

| Sink | Dữ liệu có thể ảnh hưởng | Cơ chế phòng vệ phù hợp thường gặp |
| --- | --- | --- |
| SQL query | Cú pháp SQL hoặc giá trị truy vấn | Prepared statement/parameterized query; allowlist cho identifier |
| HTML text | Nội dung được trình duyệt diễn giải | HTML context encoding hoặc template auto-escaping |
| HTML attribute | Giá trị thuộc tính HTML | Attribute encoding và ràng buộc thuộc tính |
| JavaScript context | Mã hoặc literal JavaScript | Tránh inline script động; encoding theo đúng JS context |
| Shell/command | Tên chương trình và đối số/lệnh | Process API với argument list, allowlist, tránh shell |
| File path | Đường dẫn/đối tượng file được truy cập | Server-side path policy, canonical/real path checks, quyền filesystem |
| HTTP destination | Host, scheme, port và redirect | Destination allowlist, DNS/IP validation, egress controls |
| LDAP/XML/Expression | Cú pháp của ngôn ngữ tương ứng | API parameterized hoặc encoder/parser đúng ngữ cảnh |

Một hàm encoding dành cho HTML không tự an toàn cho JavaScript, SQL hoặc shell. **Không có một sanitizer dùng chung cho mọi sink.**

## 5. Phân biệt validation, encoding, sanitization và parameterization

Các từ này thường bị dùng lẫn nhau nhưng có mục tiêu khác nhau.

### 5.1. Validation — dữ liệu có đáp ứng quy tắc đầu vào không?

Validation kiểm tra dữ liệu có nằm trong miền được chấp nhận hay không.

Ví dụ mã đơn hàng có định dạng cố định:

```java
private static final Pattern ORDER_ID =
        Pattern.compile("[A-Z0-9]{8}");

static String requireOrderId(String raw) {
    if (raw == null || !ORDER_ID.matcher(raw).matches()) {
        throw new IllegalArgumentException("Invalid order id");
    }
    return raw;
}
```

Allowlist này phù hợp nếu hợp đồng thật sự quy định mã đơn chỉ gồm 8 ký tự chữ hoa và số. Nếu mã hợp lệ có dấu gạch nối hoặc độ dài khác, validation sẽ từ chối dữ liệu hợp lệ. Vì vậy, quy tắc phải xuất phát từ **đặc tả nghiệp vụ**, không phải một regex được chọn tùy tiện.

Validation tốt thường có:

- Miền giá trị cho phép được định nghĩa rõ.
- Từ chối mặc định đối với dạng không nhận diện được khi phù hợp với hợp đồng.
- Kiểm tra ở ranh giới nhận dữ liệu.
- Kiểm tra lại tại nơi cần bảo vệ nếu dữ liệu có thể thay đổi hoặc đi qua kênh khác.
- Phân biệt định dạng hợp lệ với quyền thực hiện hành động.

### 5.2. Encoding — biểu diễn dữ liệu an toàn trong một ngữ cảnh

Encoding chuyển dữ liệu thành cách biểu diễn mà ngữ cảnh đích diễn giải như **dữ liệu**, thay vì cú pháp có hiệu lực. Encoding phải khớp đúng vị trí sử dụng.

Ví dụ HTML text với OWASP Java Encoder:

```java
import org.owasp.encoder.Encode;

static String renderName(String name) {
    return "<p>" + Encode.forHtmlContent(name) + "</p>";
}
```

Encoder này dành cho **nội dung HTML**. Không được suy ra nó phù hợp nếu dữ liệu được đặt vào:

- Thuộc tính HTML.
- JavaScript inline.
- CSS.
- URL.
- Một đoạn HTML được cố tình cho phép markup.

Mỗi ngữ cảnh có quy tắc encoding riêng. Tốt nhất là dùng template engine auto-escaping đúng chế độ và tránh chèn dữ liệu động vào script/style context.

### 5.3. Sanitization — biến đổi để loại bỏ hoặc vô hiệu hóa một loại nguy cơ cụ thể

Sanitization là thao tác biến đổi có chủ đích. Nó chỉ đáng tin khi biết:

- Loại sink và ngữ cảnh đích.
- Những cú pháp hoặc cấu trúc cần vô hiệu hóa.
- Thư viện sanitizer và cấu hình có phù hợp không.
- Dữ liệu sau sanitize có bị nối thêm hoặc diễn giải trong ngữ cảnh khác không.

Ví dụ trim() chỉ loại bỏ khoảng trắng đầu/cuối theo semantics của phương thức; nó **không phải** sanitizer SQL, HTML hay shell.

Một bộ lọc HTML cho phép một tập thẻ có thể phù hợp với rich text, nhưng không thể tự động dùng để bảo vệ JavaScript hoặc URL. Sanitizer cũng có thể bị dùng sai cấu hình hoặc version lỗi thời.

### 5.4. Parameterization — tách dữ liệu khỏi cấu trúc lệnh/truy vấn

Với SQL, cách ưu tiên là truyền giá trị qua parameter thay vì nối trực tiếp vào câu truy vấn:

```java
static List<String> findUsers(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT username FROM users WHERE username = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);

        try (ResultSet rows = statement.executeQuery()) {
            List<String> result = new ArrayList<>();
            while (rows.next()) {
                result.add(rows.getString("username"));
            }
            return result;
        }
    }
}
```

Ở đây name được truyền như **giá trị tham số**, không được ghép vào cú pháp SQL. Tuy vậy, parameterization không tự bảo vệ tên bảng, tên cột hoặc từ khóa SQL nếu ứng dụng dựng chúng bằng chuỗi động. Những thành phần cú pháp như sort direction hoặc column name thường phải chọn từ **allowlist cố định**.

```java
private static final Map<String, String> SORT_COLUMNS = Map.of(
        "created", "created_at",
        "name", "username"
);

static String sortColumn(String requested) {
    String column = SORT_COLUMNS.get(requested);
    if (column == null) {
        throw new IllegalArgumentException("Unsupported sort field");
    }
    return column;
}
```

Không đưa giá trị request trực tiếp vào ORDER BY; dùng khóa allowlist để chọn identifier đã định nghĩa trong code.

## 6. SQL injection: đường truyền đáng ngờ và bằng chứng khai thác

### 6.1. Pattern rủi ro

```java
static ResultSet search(Connection connection, String query)
        throws SQLException {
    String sql = "SELECT id FROM products WHERE name LIKE '%"
            + query + "%'";
    Statement statement = connection.createStatement();
    return statement.executeQuery(sql);
}
```

Nếu query đến từ request và có thể chứa nội dung do attacker kiểm soát, nó ảnh hưởng trực tiếp tới cấu trúc SQL. Đường source-to-sink là đáng ngờ và cần xử lý như một nguy cơ bảo mật nghiêm túc.

### 6.2. Bản sửa bằng tham số

```java
static List<Long> search(Connection connection, String query)
        throws SQLException {
    String sql = "SELECT id FROM products WHERE name LIKE ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, "%" + query + "%");

        try (ResultSet rows = statement.executeQuery()) {
            List<Long> ids = new ArrayList<>();
            while (rows.next()) {
                ids.add(rows.getLong("id"));
            }
            return ids;
        }
    }
}
```

Tham số LIKE vẫn có semantics wildcard % và _. Nếu yêu cầu nghiệp vụ muốn tìm kiếm literal, cần escape các ký tự wildcard theo quy tắc SQL/driver phù hợp và chỉ định ESCAPE clause tương ứng. **Parameterization bảo vệ ranh giới cú pháp**, nhưng không tự quyết định semantics tìm kiếm.

### 6.3. Những gì cần kiểm tra trước khi kết luận exploitability

- query có đến từ endpoint hoặc nguồn mà attacker kiểm soát không?
- Endpoint có thể truy cập trong production không?
- Có authorization hoặc validation nào làm đường không khả thi không?
- Chuỗi được truyền vào PreparedStatement hay ghép vào Statement?
- Tên bảng/cột hoặc phần cú pháp khác có lấy từ request không?
- Database account có quyền đọc/ghi/xóa gì?
- Analyzer có mô hình hóa đúng JDBC wrapper, helper và query builder không?

Nếu đã xác nhận dữ liệu do attacker kiểm soát có thể ảnh hưởng cú pháp SQL ở sink thực thi, đây là lỗ hổng có cơ sở cao. Không cần phải chứng minh mọi payload hoặc khai thác thành công trên production mới có thể ưu tiên sửa lỗi.

## 7. XSS: cùng dữ liệu nhưng nhiều ngữ cảnh đầu ra

Cross-site scripting xảy ra khi dữ liệu được đưa vào nội dung mà trình duyệt diễn giải theo cách không an toàn, cho phép nội dung không mong muốn trở thành markup hoặc script.

```java
static String page(String displayName) {
    return "<h1>Welcome " + displayName + "</h1>";
}
```

Nếu displayName do người dùng kiểm soát, nối thẳng vào HTML là pattern rủi ro.

### 7.1. Encode theo HTML text context

```java
import org.owasp.encoder.Encode;

static String page(String displayName) {
    return "<h1>Welcome " + Encode.forHtmlContent(displayName) + "</h1>";
}
```

Encoder này dành cho **nội dung HTML**. Không được suy ra nó phù hợp nếu dữ liệu được đặt vào:

- Thuộc tính HTML.
- JavaScript inline.
- CSS.
- URL.
- Một đoạn HTML được cố tình cho phép markup.

Mỗi ngữ cảnh có quy tắc encoding riêng. Tốt nhất là dùng template engine auto-escaping đúng chế độ và tránh chèn dữ liệu động vào script/style context.

### 7.2. Encoding không phải kiểm soát quyền

Một tên hiển thị được encode đúng vẫn có thể chứa thông tin nhạy cảm mà người dùng không được phép xem. XSS prevention và authorization là hai thuộc tính khác nhau.

Một analyzer tìm taint tới HTML output không tự chứng minh dữ liệu có nhạy cảm hay người xem có quyền truy cập. Ngược lại, kiểm tra quyền thành công cũng không ngăn XSS nếu nội dung được render không an toàn.

### 7.3. Khi cảnh báo có thể là false positive?

Ví dụ template engine đã escape mặc định, nhưng analyzer không hiểu template boundary hoặc không nhận ra helper encode. Nó có thể báo đường taint tới response dù dữ liệu đã được encode đúng **trước đúng sink context**.

Để kết luận false positive, phải xác minh:

- Encoder cụ thể có phù hợp context.
- Dữ liệu không được decode hoặc nối thêm sau encoding.
- Template không đánh dấu nội dung là raw/unescaped.
- Sink cuối cùng thật sự là HTML text hay một context khác.
- Cấu hình template production giống cấu hình đã review.

## 8. Command injection: phân biệt argument với shell syntax

Một ứng dụng có thể gọi chương trình ngoài:

```java
static Process runReport(String fileName) throws IOException {
    String command = "report-tool --input " + fileName;
    return Runtime.getRuntime().exec(command);
}
```

Đường dữ liệu từ fileName tới chuỗi command là đáng ngờ. Cần xem cách API token hóa và cách executable diễn giải đối số. Nếu ứng dụng dùng shell hoặc một wrapper shell, dữ liệu có thể ảnh hưởng cú pháp lệnh.

### 8.1. Dùng argument list thay vì ghép command string

```java
static Process runReport(Path inputFile) throws IOException {
    ProcessBuilder builder = new ProcessBuilder(
            "report-tool",
            "--input",
            inputFile.toString()
    );
    return builder.start();
}
```

ProcessBuilder nhận executable và từng argument riêng; nó không tự đưa toàn bộ danh sách qua shell như một command string. Điều này loại bỏ một lớp diễn giải shell trong cách gọi thông thường.

Tuy nhiên, **argument separation không thay thế validation**:

- report-tool có thể coi một argument bắt đầu bằng - là option.
- Chương trình được gọi có thể có ngôn ngữ hoặc cú pháp riêng.
- Người dùng có thể chọn một file không được phép truy cập.
- Đường dẫn tới executable cũng phải đáng tin cậy.
- Nếu executable thực tế là sh, cmd.exe hoặc một shell, argument có thể vẫn được diễn giải như script theo cách gọi đó.

### 8.2. Allowlist và quyền thực thi

Nếu chỉ có một vài loại báo cáo hợp lệ, ánh xạ giá trị request sang option cố định trong code. Không cho người dùng chọn tùy ý executable hoặc option nhạy cảm. Dùng đường dẫn tuyệt đối đã cấu hình cho chương trình đáng tin cậy khi phù hợp, giới hạn quyền của tiến trình con và tránh chạy dưới tài khoản có quyền vượt nhu cầu.

Một cảnh báo taint tới ProcessBuilder cần phân biệt **argument data** với **shell command syntax**; sink model quá thô có thể báo mọi argument như thể đều là command injection, nhưng dữ liệu vẫn có thể tạo option injection hoặc truy cập file ngoài ý muốn.

## 9. Path traversal: chuỗi đường dẫn chưa đủ để đánh giá file access

```java
static byte[] readDocument(Path root, String name) throws IOException {
    Path file = root.resolve(name);
    return Files.readAllBytes(file);
}
```

Nếu name do request kiểm soát, attacker có thể tìm cách làm cho đường dẫn được giải quyết ra ngoài thư mục dự kiến. Đây là một đường dữ liệu đáng ngờ từ source tới filesystem sink.

### 9.1. Ràng buộc đường dẫn dưới thư mục gốc

Một cách phòng vệ cơ bản là chuẩn hóa và kiểm tra quan hệ path:

```java
static Path resolveUnderRoot(Path root, String suppliedName)
        throws IOException {
    Path realRoot = root.toRealPath();
    Path candidate = realRoot.resolve(suppliedName).normalize();

    if (!candidate.startsWith(realRoot)) {
        throw new SecurityException("Path escapes root");
    }

    return candidate;
}
```

Path.startsWith so sánh theo thành phần path, không nên thay bằng kiểm tra chuỗi kiểu candidate.toString().startsWith(root.toString()). Ví dụ tên thư mục có tiền tố giống nhau có thể đánh lừa kiểm tra chuỗi đơn giản.

Đây vẫn chỉ là một lớp kiểm soát. Nếu attacker có thể tạo symlink trong cây thư mục, hoặc file thay đổi giữa lúc kiểm tra trước khi mở, việc normalize() và so sánh lexical path chưa đủ để bảo đảm đối tượng filesystem thực nằm dưới root.

### 9.2. Symlink và TOCTOU

Để đánh giá chắc hơn, cần xét:

- Thư mục gốc và các thư mục con có cho attacker tạo symlink không?
- File có thể bị thay thế sau khi kiểm tra trước khi mở không?
- Có cần toRealPath() cho target tồn tại và kiểm tra real path không?
- Có thể dùng API thao tác tương đối với directory handle/SecureDirectoryStream trên filesystem hỗ trợ không?
- Quyền OS của process có giới hạn truy cập ra ngoài root không?

Nếu ứng dụng tạo file mới, tên file do server sinh và thư mục lưu trữ không cho attacker thay đổi thường giảm bề mặt rủi ro. Không nên dùng một đoạn normalize() ngắn như chứng minh tổng quát chống mọi path traversal.

### 9.3. File upload: tên gốc không nên trở thành tên lưu trữ tin cậy

Tên file do trình duyệt gửi có thể chứa đường dẫn, ký tự đặc biệt hoặc giá trị gây nhầm lẫn. Một thiết kế tốt thường tạo tên lưu trữ ngẫu nhiên hoặc ID do server kiểm soát, lưu tên hiển thị riêng, kiểm tra loại nội dung và kích thước, rồi lưu ngoài web root hoặc trong vùng cách ly phù hợp.

Validation tên file không thay thế quyền filesystem và kiểm soát truy cập khi tải xuống.

## 10. SSRF: dữ liệu URL ảnh hưởng tới đích kết nối

Server-side request forgery xảy ra khi server gửi request tới đích mà attacker có thể ảnh hưởng, dẫn tới truy cập mạng nội bộ, dịch vụ quản trị hoặc tài nguyên không được dự kiến.

Ví dụ đáng ngờ:

```java
static HttpResponse<String> fetch(String address)
        throws IOException, InterruptedException {
    HttpClient client = HttpClient.newHttpClient();
    HttpRequest request = HttpRequest.newBuilder(URI.create(address))
            .GET()
            .build();
    return client.send(request, HttpResponse.BodyHandlers.ofString());
}
```

Nếu address đến từ request và server thực hiện kết nối, attacker có thể ảnh hưởng đích mạng. Nhưng cần xem thêm chính sách destination, DNS, redirect, proxy, egress và cấu hình môi trường.

### 10.1. Vì sao chỉ kiểm tra chuỗi URL là chưa đủ?

Một URL có thể chứa:

- Scheme không mong muốn.
- Host ở dạng biểu diễn khác nhau.
- Port không được phép.
- Hostname phân giải sang địa chỉ mạng nội bộ.
- Redirect dẫn sang đích khác.
- DNS thay đổi giữa thời điểm validation và thời điểm kết nối.
- Thông tin userinfo hoặc cú pháp authority gây nhầm lẫn khi parse.

Không nên dùng một regex đơn giản để quyết định URL có an toàn hay không.

### 10.2. Các lớp phòng vệ

- Chỉ cho phép scheme cần thiết, thường là HTTPS nếu nghiệp vụ yêu cầu.
- Dùng allowlist hostname/đích theo cấu hình đáng tin cậy thay vì nhận mọi host từ người dùng.
- Phân tích URL bằng URI/API chuẩn và kiểm tra host, port, userinfo, path theo chính sách.
- Resolve và kiểm tra địa chỉ IP theo chính sách mạng; chú ý DNS rebinding và thời điểm kết nối.
- Tắt redirect tự động hoặc kiểm tra lại từng đích redirect.
- Dùng egress firewall/proxy policy để chặn vùng mạng không được phép.
- Giới hạn timeout, kích thước response và loại nội dung; không để request ngoài giữ tài nguyên vô hạn.

Kiểm tra hostname ở tầng ứng dụng không thay thế kiểm soát egress ở hạ tầng. Đặc biệt, nếu DNS có thể thay đổi sau kiểm tra, cần một thiết kế đảm bảo địa chỉ thực được kết nối vẫn thuộc chính sách cho phép.

## 11. Đường truyền taint không thay thế kiểm tra authorization

Xét endpoint:

```java
static Order getOrder(String orderId) {
    return orderRepository.findById(orderId);
}
```

Dữ liệu orderId từ request có thể được truyền an toàn tới truy vấn parameterized, không có SQL injection. Nhưng nếu endpoint không kiểm tra người dùng có quyền xem đơn hàng đó hay không, vẫn có thể có lỗi **broken access control / IDOR**.

Đây là thuộc tính khác với taint:

- Taint hỏi dữ liệu có ảnh hưởng cú pháp/tác động sink theo cách không an toàn không?
- Authorization hỏi **chủ thể hiện tại có quyền thực hiện hành động trên đối tượng cụ thể không?**
- Tenant isolation hỏi dữ liệu có bị truy cập chéo tenant không?
- Authentication hỏi danh tính có được xác lập đáng tin không?

Ví dụ kiểm tra quyền ở service:

```java
static Order getOrderForUser(String orderId, UserPrincipal user) {
    Order order = orderRepository.findById(orderId);

    if (!order.getTenantId().equals(user.tenantId())) {
        throw new AccessDeniedException("Not allowed");
    }

    if (!order.getOwnerId().equals(user.userId())
            && !user.hasRole("ORDER_ADMIN")) {
        throw new AccessDeniedException("Not allowed");
    }

    return order;
}
```

Ví dụ này chỉ minh họa một chính sách. Ứng dụng thực cần xử lý trường hợp order không tồn tại, kiểm tra null, quyền admin theo tenant, và tránh tiết lộ thông tin qua khác biệt phản hồi nếu đó là yêu cầu bảo mật.

Một analyzer taint có thể không báo gì vì orderId không đi tới sink nguy hiểm, trong khi lỗi authorization vẫn tồn tại. Cần rule và test riêng cho quyền truy cập.

## 12. Sanitizer phải phù hợp với sink và vị trí sử dụng

Một hàm được đánh dấu sanitizer trong cấu hình analyzer có thể làm taint bị loại khỏi dữ liệu sau lời gọi. Nếu đánh dấu quá rộng hoặc sai semantics, công cụ có thể **bỏ cảnh báo thật**.

Ví dụ:

```java
static String clean(String value) {
    return value.trim();
}
```

Nếu cấu hình tool coi clean() là sanitizer SQL, đường taint có thể bị cắt dù trim() không loại bỏ cú pháp SQL nguy hiểm. Đây là một lỗi cấu hình nghiêm trọng.

### 12.1. Sanitization theo context

| Context | Ví dụ bảo vệ | Không được suy ra |
| --- | --- | --- |
| SQL value | Prepared statement parameter | Identifier SQL động tự động an toàn |
| HTML text | HTML content encoding hoặc template auto-escape | JavaScript/URL/attribute context cũng an toàn |
| HTML attribute | Attribute encoding và kiểm soát tên attribute | Giá trị có thể đặt vào event handler tùy ý |
| URL component | URI component encoding và allowlist scheme/host khi cần | URL đích là đáng tin |
| Shell | Argument list, allowlist executable/arguments | Chương trình con không có option injection |
| Filesystem | Path policy, canonical/real path và quyền truy cập | Symlink/TOCTOU đã được loại bỏ |
| LDAP/XML | API tham số hóa hoặc encoder/parser đúng grammar | SQL/HTML sanitizer có thể dùng thay |

**Encoding và validation có vai trò khác nhau.** Encoding giúp dữ liệu không trở thành cú pháp trong một context; validation giới hạn miền giá trị; parameterization tách cú pháp khỏi dữ liệu; authorization kiểm soát quyền. Không dùng một cơ chế thay thế cho tất cả.

### 12.2. Taint có thể quay lại sau sanitizer

Ví dụ:

```java
String encoded = Encode.forHtmlContent(userInput);
String output = encoded + "<script>" + anotherInput + "</script>";
```

Dữ liệu đầu tiên có thể được encode đúng cho HTML text, nhưng anotherInput vẫn không an toàn trong JavaScript context. Ngoài ra, nếu chuỗi đã encode được decode hoặc chuyển sang context khác, nhãn “safe” cũ có thể không còn đúng.

Một mô hình taint tốt cần theo dõi **context đã được bảo vệ**, không chỉ một boolean sanitized=true cho toàn chuỗi.

## 13. Path feasibility và SMT: khi nào đường taint chỉ là đường giả?

Giả sử analyzer báo dữ liệu input đi tới một sink trong nhánh:

```java
static void process(String input, boolean trustedMode) {
    if (trustedMode) {
        return;
    }

    if (!trustedMode && input != null) {
        execute(input);
    }
}
```

Một phân tích có điều kiện đường đi có thể biểu diễn:

```text
PC = (trustedMode == false) AND (input != null)
```

Nếu có thêm ràng buộc từ caller rằng trustedMode luôn true, đường này không khả thi **trong scope của caller đó**. Một call graph tổng quát có thể không biết ràng buộc này và vẫn báo.

### 13.1. Kết quả solver cần đọc theo truy vấn

Nếu symbolic executor tạo truy vấn PC AND badCondition:

- **SAT:** có nghiệm trong mô hình; tạo ứng viên đầu vào và đường đi cần xác minh.
- **UNSAT:** không có nghiệm vi phạm cho công thức đã mã hóa.
- **UNKNOWN:** solver chưa kết luận được.

UNSAT chỉ loại trừ vi phạm khi **đường, ngữ nghĩa và giả định đã mô hình hóa đầy đủ**. Nếu executor chưa duyệt hết các nhánh, hoặc bỏ qua reflection/callback, một truy vấn UNSAT không chứng minh toàn ứng dụng an toàn.

### 13.2. Khi nào nên gọi là false positive?

Chỉ nên phân loại false positive khi có **bằng chứng cụ thể**, chẳng hạn:

- Đường đi có điều kiện mâu thuẫn và được chứng minh không khả thi.
- Dữ liệu đã được parameterize/encode đúng context, và không có bước làm mất bảo vệ trước sink.
- Call target bị báo không thể được chọn trong cấu hình production đã được xác nhận.
- Source thực tế không do attacker kiểm soát trong threat model và có bằng chứng về quyền/nguồn dữ liệu.
- Rule không hiểu wrapper/framework nhưng hợp đồng và hành vi của wrapper đã được xác minh.

“Trong test của tôi không thấy xảy ra” hoặc “tôi nghĩ người dùng không gửi được chuỗi đó” chưa đủ để kết luận false positive.

### 13.3. Khi nào cần giữ trạng thái chưa xác định?

- Analyzer dừng do timeout hoặc giới hạn bộ nhớ.
- Chưa biết cấu hình production thực tế.
- Thiếu source/sink/library model.
- Reflection hoặc dynamic dispatch chưa được giải quyết.
- Sanitizer chưa rõ semantics.
- Không thể tái hiện do thiếu môi trường nhưng vẫn chưa chứng minh đường không khả thi.

Trong những trường hợp này, ghi **inconclusive / needs investigation**, không tự đổi thành “đã an toàn”.

## 14. Kiểm tra bằng test có kiểm soát

Test có thể giúp xác nhận một đường lỗi, nhưng test pass không chứng minh mọi đường đều an toàn. Nên thiết kế test quanh **thuộc tính và điều kiện khai thác**, không chỉ quanh một chuỗi đầu vào tùy ý.

### 14.1. Test parameterized SQL

```java
@Test
void searchTreatsInputAsValue() throws Exception {
    // Dùng database test cô lập hoặc mock phù hợp.
    // Xác minh query giữ placeholder và input được bind riêng.
}
```

Test nên kiểm tra cách repository gọi JDBC hoặc dùng integration test trên database test. Không nên chỉ kiểm tra chuỗi SQL cuối cùng bằng một assert lỏng lẻo nếu không chứng minh giá trị được bind riêng.

### 14.2. Test path policy

```java
@Test
void rejectsPathOutsideStorageRoot() throws Exception {
    Path root = tempDirectory.resolve("uploads");
    Files.createDirectories(root);

    assertThrows(SecurityException.class,
            () -> resolveUnderRoot(root, "../outside.txt"));
}
```

Test này xác nhận một trường hợp traversal cơ bản theo hàm policy. Nó chưa bao phủ symlink, race condition hoặc quyền filesystem thực. Những trường hợp đó cần test và cấu hình môi trường phù hợp.

### 14.3. Test authorization riêng với taint

```java
@Test
void userCannotReadAnotherUsersOrder() {
    // Tạo hai user/tenant và một order thuộc user khác.
    // Gọi service bằng principal không có quyền.
    // Xác nhận request bị từ chối.
}
```

Test authorization cần tạo chủ thể, đối tượng và quan hệ quyền cụ thể. Một test SQL injection pass không xác nhận IDOR đã được loại bỏ.

### 14.4. Xác minh trong môi trường an toàn

Khi cần tái hiện cảnh báo, dùng môi trường test cô lập, dữ liệu giả, tài khoản quyền tối thiểu và sink giả lập khi phù hợp. Không thử payload hoặc request lên hệ thống production nếu chưa có ủy quyền và kế hoạch kiểm thử. Mục tiêu là xác minh **đường dữ liệu và điều kiện**, không tạo tác động ngoài dự kiến.

## 15. Triage cảnh báo theo bằng chứng

| Phân loại | Dấu hiệu | Kết luận nên ghi |
| --- | --- | --- |
| **Confirmed vulnerability** | Source attacker-controlled, path khả thi, sink diễn giải nguy hiểm, bảo vệ thiếu/sai, tác động phù hợp | Lỗ hổng đã xác nhận; cần sửa theo mức độ |
| **Likely exploitable / high confidence** | Phần lớn điều kiện được chứng minh, còn một vài giả định môi trường cần xác nhận | Nguy cơ cao; ưu tiên xử lý và xác nhận môi trường |
| **Potential issue** | Taint path tồn tại nhưng chưa rõ reachability, control hoặc sink semantics | Cảnh báo tiềm năng, cần điều tra |
| **False positive with evidence** | Có chứng minh path không khả thi hoặc defense đúng context bao phủ mọi đường | Đóng cảnh báo kèm bằng chứng cụ thể |
| **Inconclusive** | Thiếu mô hình, timeout, chưa biết deployment hoặc quyền | Chưa đủ dữ liệu để kết luận |
| **Not exploitable under stated scope** | Có bằng chứng loại trừ trong scope và giả định đã nêu | Chỉ kết luận không khai thác được trong scope đó |

Không nên dùng riêng mức severity do tool sinh ra để kết luận exploitability. Severity có thể được tính từ loại sink và độ nhạy mặc định, trong khi môi trường triển khai, quyền và dữ liệu thực tế có thể thay đổi mức rủi ro.

### 15.1. Một bản ghi triage có thể kiểm tra lại

```text
FINDING_ID:
RULE_ID_AND_TOOL_VERSION:
SOURCE:
SINK:
CALL_PATH:
ATTACKER_CONTROL:
PATH_FEASIBILITY:
CONTEXT_AND_INTERPRETATION:
VALIDATION_OR_DEFENSE:
DEPLOYMENT_PRECONDITIONS:
PRIVILEGES_AND_IMPACT:
EVIDENCE:
CLASSIFICATION:
REMAINING_UNCERTAINTY:
REMEDIATION:
REGRESSION_TEST:
```

Mẫu này buộc người điều tra nêu rõ vì sao một đường truyền là nguy hiểm hoặc không khai thác được. Nếu không biết một trường, hãy ghi unknown thay vì đoán.

## 16. IDE, build và CI: giữ kết quả đúng phạm vi

### 16.1. IDE

Khi IDE hiển thị đường source-to-sink:

1. Mở đường đi và xác định **source, sink, các helper trung gian**.
2. Kiểm tra từng phép biến đổi có thực sự làm dữ liệu an toàn trong đúng context không.
3. Xem call site, override, wrapper, alias và nhánh điều kiện.
4. Kiểm tra rule đang chạy có hiểu framework/template/JDBC/process API không.
5. Ghi bằng chứng nếu cảnh báo không khả thi; không suppress chỉ vì code “trông có vẻ đã validate”.

### 16.2. Build Java

Ví dụ:

```bash
mvn -B clean verify
```

Lệnh này chỉ chạy plugin/goal đã cấu hình trong lifecycle. Nó **không tự bật** mọi rule taint, SQL injection, XSS, path traversal hay SSRF. Với analyzer bytecode, cần class file được biên dịch; với analyzer source, cần classpath, JDK và cấu hình phù hợp.

Nếu dự án dùng PMD, SpotBugs, SonarJava hoặc checker chuyên biệt, hãy xác nhận:

- Rule và version nào đang bật.
- Module/source set nào được quét.
- Source/sink model và sanitizer model có được cấu hình không.
- Thư viện và framework nào được hỗ trợ.
- Timeout, call depth, loop unroll và giới hạn tài nguyên.
- Build fail theo rule nào, cảnh báo nào chỉ được ghi log.
- Baseline/suppression có che mất finding mới không.

### 16.3. CI không nên biến “không có finding” thành “đã chứng minh an toàn”

Một pipeline có thể xanh vì:

- Rule không được bật.
- Module hoặc source set bị exclude.
- Scanner không tải được dependency/model.
- Quá trình phân tích timeout nhưng pipeline vẫn tiếp tục.
- Finding bị suppress hoặc baseline.
- Sink mới chưa có trong rule set.

Do đó, báo cáo nên phân biệt **analysis completed**, **analysis incomplete**, **finding reported** và **no finding in configured scope**. Chính sách chặn merge là quyết định quản trị rủi ro; nó không tự nâng mức bảo đảm học thuật của analyzer.

## 17. Những câu hỏi cần trả lời trước khi đóng một finding

- Dữ liệu xuất phát từ đâu, và ai có thể thay đổi nó?
- Attacker kiểm soát toàn bộ hay chỉ một phần dữ liệu?
- Entry point có thể được gọi trong cấu hình production không?
- Có đường gọi thực tế tới sink không, hay chỉ có cạnh bảo thủ?
- Các điều kiện nhánh có đồng thời khả thi không?
- Sink diễn giải dữ liệu theo grammar/context nào?
- Có validation, encoding, parameterization hoặc allowlist không?
- Bảo vệ có đúng context và áp dụng trên mọi đường không?
- Có thể mất nhãn an toàn do decode, nối chuỗi hoặc chuyển context không?
- Quyền của process, database, filesystem và network giới hạn tác động ra sao?
- Analyzer có mô hình hóa alias, reflection, callback, thư viện và framework không?
- Có timeout hoặc giới hạn bao phủ chưa hoàn tất không?
- Bằng chứng nào xác nhận false positive hoặc exploitability?
- Có regression test và biện pháp sửa ở đúng ranh giới không?

## 18. Bài tập tự kiểm tra

### Bài 1 — Source-to-sink có đồng nghĩa exploit không?

Một analyzer báo request parameter đi qua ba helper và tới Statement.executeQuery.

**Yêu cầu:** nêu ít nhất năm điều cần xác minh trước khi kết luận exploitability.

**Đáp án gợi ý:** xác định endpoint có expose không; attacker kiểm soát parameter tới đâu; dữ liệu có được parameterize hay không; có ghép identifier SQL động không; call path có khả thi không; quyền database và môi trường; source/sink model có chính xác không. Chỉ biết đường truyền chưa đủ.

### Bài 2 — trim() có phải sanitizer SQL không?

```java
String input = request.getParameter("q");
String cleaned = input.trim();
String sql = "SELECT id FROM products WHERE name = '" + cleaned + "'";
```

**Yêu cầu:** đánh giá vai trò của trim() và đề xuất sửa.

**Đáp án gợi ý:** trim() chỉ loại khoảng trắng đầu/cuối, không vô hiệu hóa cú pháp SQL. Dùng PreparedStatement với placeholder; nếu có identifier động, dùng allowlist riêng.

### Bài 3 — HTML text và JavaScript context

Một chuỗi đã qua Encode.forHtmlContent rồi được chèn vào một JavaScript string trong thuộc tính event handler.

**Yêu cầu:** có thể kết luận an toàn không?

**Đáp án gợi ý:** không. Encoder cho HTML content không dành cho JavaScript hoặc event-handler context. Tránh inline script động; nếu buộc phải tạo dữ liệu cho JS, dùng thiết kế serialization/encoding phù hợp và đúng context.

### Bài 4 — ProcessBuilder có loại bỏ mọi nguy cơ command không?

```java
new ProcessBuilder("tool", userArgument).start();
```

**Yêu cầu:** nguy cơ shell injection đã giảm thế nào và điều gì còn phải kiểm tra?

**Đáp án gợi ý:** argument list tránh ghép một command string được shell diễn giải theo cách gọi thông thường. Nhưng chương trình con có thể hiểu đối số như option; executable/path có thể bị thay; cần allowlist đối số, quyền tối thiểu và kiểm tra không gọi shell trung gian.

### Bài 5 — Path normalization

Một phương thức gọi root.resolve(name).normalize() rồi đọc file.

**Yêu cầu:** vì sao chưa đủ để loại mọi path traversal?

**Đáp án gợi ý:** cần kiểm tra startsWith(root) theo path component, symlink, real path, TOCTOU và quyền filesystem. Nếu attacker có thể thay symlink/file giữa check và open, kiểm tra lexical path chưa bảo đảm target thực.

### Bài 6 — SSRF và redirect

Server allowlist hostname ban đầu nhưng HttpClient tự theo redirect tới một hostname khác.

**Yêu cầu:** điều gì có thể xảy ra và nên làm gì?

**Đáp án gợi ý:** đích cuối có thể vượt allowlist ban đầu. Tắt redirect tự động hoặc kiểm tra lại từng redirect; kết hợp DNS/IP validation, chống DNS rebinding phù hợp và egress network controls.

### Bài 7 — Taint path không khả thi

Analyzer báo source-to-sink, nhưng caller luôn gọi method với enabled = true, trong khi sink chỉ nằm dưới nhánh enabled == false.

**Yêu cầu:** cần bằng chứng nào để đóng cảnh báo?

**Đáp án gợi ý:** chứng minh ràng buộc caller đúng trên mọi đường vào phạm vi; xác minh không có call site khác, reflection hoặc override khác; path condition mâu thuẫn trong mô hình phù hợp. Không chỉ dựa vào một test.

### Bài 8 — Không có finding có đủ không?

CI báo 0 taint finding nhưng source model không nhận diện message queue consumer.

**Yêu cầu:** có thể nói hệ thống không có luồng dữ liệu không tin cậy tới sink không?

**Đáp án gợi ý:** không. Source model thiếu có thể tạo false negative. Cần bổ sung source/model hoặc ghi rõ phạm vi đã quét không bao gồm consumer đó.

### Bài 9 — Validation có thay thế authorization không?

orderId được kiểm tra theo regex đúng định dạng và được truy vấn bằng PreparedStatement.

**Yêu cầu:** có đủ để chứng minh user hiện tại được xem order không?

**Đáp án gợi ý:** không. Validation chỉ xác nhận định dạng; parameterization bảo vệ cấu trúc SQL. Phải kiểm tra quan hệ owner/tenant/role ở service hoặc policy phù hợp.

### Bài 10 — Phân loại trạng thái

Solver trả UNKNOWN vì timeout cho truy vấn PC AND bad, executor đã unroll loop tới giới hạn 4.

**Yêu cầu:** nên phân loại finding thế nào?

**Đáp án gợi ý:** INCONCLUSIVE. Không thể kết luận có hay không lỗi; cần ghi timeout và giới hạn loop, mở rộng phân tích hoặc dùng bằng chứng bổ sung. Không đổi UNKNOWN thành false positive hoặc pass.

## 19. Checklist đánh giá khả năng khai thác

- [ ] Source đã được xác định đúng và có nguồn gốc rõ ràng.
- [ ] Mức độ attacker kiểm soát dữ liệu đã được mô tả.
- [ ] Entry point và call path có thể xảy ra trong cấu hình mục tiêu.
- [ ] Path condition không mâu thuẫn; các nhánh và vòng lặp đã được xét trong scope.
- [ ] Sink được xác định đúng và hiểu đúng ngữ cảnh diễn giải.
- [ ] Validation, encoding, parameterization hoặc allowlist phù hợp với sink.
- [ ] Defense áp dụng trên mọi đường liên quan và không bị decode/chuyển context làm mất hiệu lực.
- [ ] Library, framework, reflection, callback và alias đã được mô hình ở mức cần thiết.
- [ ] Quyền runtime, network egress, filesystem và database được xem xét.
- [ ] Impact được đánh giá theo dữ liệu và đặc quyền thực tế.
- [ ] Timeout, incomplete analysis, excluded module và suppression được ghi rõ.
- [ ] False positive có bằng chứng cụ thể; chưa đủ bằng chứng thì để trạng thái inconclusive.
- [ ] Có test hồi quy hoặc kiểm chứng trong môi trường kiểm soát sau khi sửa.

## 20. Tổng kết

- **Đường truyền taint là bằng chứng về quan hệ dữ liệu trong mô hình**, chưa tự chứng minh một cuộc khai thác khả thi.
- Khả năng khai thác phụ thuộc vào **attacker control, reachability, sink semantics, defense, deployment conditions, privileges và impact**.
- **Source, sink và sanitizer là mô hình của analyzer**; thiếu hoặc khai báo sai có thể gây false positive, false negative hoặc kết luận quá rộng.
- **Validation, encoding, sanitization, parameterization và authorization** giải quyết các vấn đề khác nhau. Không có một hàm “sanitize mọi thứ”.
- SQL, HTML, shell, path và URL có ngữ cảnh riêng; phải dùng biện pháp phòng vệ phù hợp điểm diễn giải cuối cùng.
- Path feasibility, call graph, reflection, callback, alias và giới hạn solver quyết định đường báo có thể xảy ra tới đâu.
- **SAT** là nghiệm trong mô hình, **UNSAT** chỉ loại trừ công thức đã mã hóa, **UNKNOWN** là chưa kết luận. Phải xem cả độ bao phủ của executor.
- Khi triage, hãy phân biệt lỗi đã xác nhận, nguy cơ có điều kiện, false positive có bằng chứng và inconclusive. Không biến “không có finding” thành “đã chứng minh an toàn”.

Khi nhận một cảnh báo taint, câu hỏi quan trọng không dừng ở **“dữ liệu có đi tới sink không?”**. Hãy tiếp tục hỏi **“ai kiểm soát dữ liệu, đường đi có thể xảy ra không, sink diễn giải nó thế nào, defense nào có hiệu lực và trong môi trường nào?”**. Trả lời được những câu hỏi đó mới giúp đánh giá khả năng khai thác, ưu tiên sửa đúng lỗi và đưa ra kết luận đáng tin cậy trong quy trình phân tích tĩnh Java.
