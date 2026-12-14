# Đường đi từ tham số HTTP đến truy vấn hoặc thao tác hệ thống

## 1. Bài toán: dữ liệu đi qua nhiều lớp trước khi trở thành hành động

Giả sử một dịch vụ Java nhận tham số `name` từ HTTP, chuyển qua controller, service và repository, rồi dùng để truy vấn cơ sở dữ liệu:

```text
HTTP request: ?name=...
         |
         v
Controller: đọc tham số name
         |
         v
Service: chuẩn hóa/lọc nghiệp vụ
         |
         v
Repository: tạo câu truy vấn
         |
         v
SQL driver / database
```

Người đọc mã có thể chỉ thấy hai dòng trong controller và nghĩ đầu vào đã được xử lý. Nhưng **an toàn phụ thuộc vào toàn bộ đường dữ liệu** và cách dữ liệu được dùng ở điểm cuối. Nếu `name` trở thành một phần cú pháp SQL bằng ghép chuỗi, đó là nguy cơ SQL injection. Nếu chuỗi được chuyển thành một phần dòng lệnh shell, đó là nguy cơ command injection. Nếu đầu vào được dùng làm đường dẫn file hay URL kết nối, các vấn đề khác có thể xuất hiện.

Trong phân tích tĩnh, ta thường gọi:

- **Source:** nơi dữ liệu không tin cậy đi vào chương trình (ví dụ query parameter, request body, header hoặc cookie).
- **Propagation:** các phép gán, kết hợp chuỗi, gọi hàm, lưu vào trường/collection và trả về làm dữ liệu tiếp tục di chuyển.
- **Sink:** thao tác nhạy cảm mà cách dùng dữ liệu có thể gây nguy hiểm (ví dụ `Statement.executeQuery`, chạy lệnh hệ thống, đọc file, kết nối URL).
- **Sanitizer, validator, guard:** các thao tác xử lý hoặc ràng buộc đầu vào. Giá trị của chúng **phụ thuộc loại sink, ngữ nghĩa API và điều kiện đường đi**.

Đề bài **“Đường đi từ tham số HTTP đến truy vấn hoặc thao tác hệ thống”** thuộc chương **Dữ liệu không tin cậy** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần giúp hiểu phân tích tĩnh mã nguồn và bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và rủi ro bảo mật, đọc cảnh báo và false positive, cũng như tích hợp công cụ trong build, IDE và CI. Bài này kết nối những nguyên lý đó bằng một chuỗi xử lý HTTP thực tế.

**Sau bài học, bạn có thể:**

1. Xác định **source → propagation → sink** xuyên qua nhiều phương thức Java.
2. Phân biệt nguồn HTTP không tin cậy với điểm sử dụng nguy hiểm, tránh đánh đồng “input có thể chứa ký tự lạ” với “đã có lỗ hổng”.
3. Đọc một **taint trace** cùng điều kiện nhánh, alias và summary thư viện.
4. Giải thích tại sao câu truy vấn tham số hóa, tránh shell, allowlist và kiểm soát đường dẫn giải quyết **những vấn đề khác nhau**.
5. Không coi một phép `trim()`, regex hoặc tên hàm `sanitize` là bằng chứng làm sạch mọi loại sink.
6. Nhận diện false positive, false negative và những giả định về servlet, Spring, JDBC, hệ điều hành, file và mạng.
7. Đưa ra cách triage, sửa lỗi và kiểm chứng bằng test, analyzer và CI.

## 2. Trust boundary: ranh giới nào tạo ra đầu vào không tin cậy?

Một **trust boundary** là ranh giới mà dữ liệu từ miền do bên ngoài hoặc ít được tin cậy hơn kiểm soát đi vào thành phần có quyền thực hiện hành động quan trọng. HTTP là ví dụ rõ ràng: client có thể tự tạo request, không bắt buộc chỉ dùng giao diện web do ứng dụng phát hành.

| Nguồn dữ liệu | Ví dụ Java/framework | Lưu ý |
| --- | --- | --- |
| Query parameter | `request.getParameter("name")` | Người gửi request có thể thay đổi giá trị |
| Form data | `getParameter` hoặc binding vào DTO | Validation DTO phải thực sự được kích hoạt |
| JSON request body | Deserialization qua Jackson/framework | Kiểu Java không tự chứng minh nội dung an toàn cho mọi sink |
| URL path segment | Path variable ở controller | Có thể được dùng làm ID, file path hoặc route |
| HTTP header | `request.getHeader("X-...")` | Không mặc định header tùy ý là trusted |
| Cookie | `request.getCookies()` | Client có thể chỉnh sửa cookie không được xác thực |
| Multipart upload | Tên file, nội dung, MIME khai báo | Metadata từ client không phải bằng chứng loại file |
| Dữ liệu lưu ở DB/cache | Kết quả của một request trước đó | Dữ liệu đã được lưu không tự nhiên trở thành trusted |
| Cấu hình từ bên ngoài | Property, message queue, environment | Phụ thuộc ai được quyền sửa và cách nạp |

**Không phải mọi dữ liệu đến từ HTTP đều nguy hiểm trong mọi phép sử dụng.** Ví dụ in một chuỗi ra console không nhất thiết là command injection. Ngược lại, một tham số có tên `id` và kiểu `String` có thể rất nguy hiểm nếu được nối thẳng vào shell command. Rủi ro hình thành khi **dữ liệu không tin cậy đạt tới sink trong một ngữ cảnh cho phép nó điều khiển cấu trúc/hành vi ngoài ý định**.

### “Đã xác thực người dùng” không đồng nghĩa “dữ liệu tin cậy”

Người dùng đăng nhập vẫn có thể gửi chuỗi tùy ý hoặc thực hiện thao tác ngoài ý định. Xác thực (*authentication*) trả lời **ai đang yêu cầu**; phân quyền (*authorization*) trả lời **người đó có được phép làm hành động này không**; xử lý input/sink trả lời **dữ liệu được dùng một cách an toàn không**. Ba cơ chế bổ sung nhau, không thay thế nhau.

## 3. Ví dụ HTTP → SQL: lỗi xuất hiện ở điểm ghép chuỗi

Ví dụ sử dụng Servlet API/Jakarta Servlet; để biên dịch cần dependency servlet, JDBC và môi trường ứng dụng phù hợp. Đây là **đoạn minh họa**, không phải một file Java độc lập.

```java
// MINH HỌA MÃ KHÔNG AN TOÀN: Không dùng trong ứng dụng thật.
String name = request.getParameter("name");
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
try (java.sql.Statement statement = connection.createStatement();
     java.sql.ResultSet result = statement.executeQuery(sql)) {
    while (result.next()) {
        System.out.println(result.getInt("id"));
    }
}
```

Điều đáng chú ý **không phải** `name` có kiểu `String`, mà là phép ghép `name` vào **cú pháp câu lệnh SQL**. Khi chuỗi điều khiển được dùng làm một phần câu truy vấn, các ký tự do client cung cấp có thể làm thay đổi ý nghĩa cú pháp thay vì chỉ biểu thị một giá trị dữ liệu.

Đường taint:

```text
SOURCE: request.getParameter("name") [TAINTED]
              |
              v
LOCAL: name [TAINTED]
              |
              v
CONCAT: "SELECT ... '" + name + "'" [TAINTED SQL text]
              |
              v
SINK: Statement.executeQuery(sql)
              |
              v
Potential SQL injection if input reaches this path
```

Một cảnh báo phân tích tĩnh điển hình là “untrusted input flows into SQL query construction”. Đó là **nghi vấn có đường dữ liệu từ source tới sink**, không tự chứng minh tác động khai thác trên một database cụ thể. Cần kiểm tra các điều kiện gọi, validation, API, driver và khả năng reachability.

### Cách xử lý đúng: bind *giá trị* qua PreparedStatement

```java
static void findUsers(
        java.sql.Connection connection, String name)
        throws java.sql.SQLException {

    String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (java.sql.ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getInt("id"));
            }
        }
    }
}
```

Ở đây **cấu trúc SQL được định nghĩa riêng**, còn `name` được truyền như một tham số dữ liệu qua API JDBC. Với driver/JDBC implementation phù hợp, giá trị tham số không được diễn giải như cú pháp SQL của câu lệnh ban đầu. Đây là cơ chế phòng vệ nền tảng đối với **giá trị** SQL.

**Không mở rộng điều đó quá mức:**

- Không phải mọi vị trí trong SQL đều chấp nhận placeholder (ví dụ tên bảng/tên cột do mã động lựa chọn); các thành phần cấu trúc cần **allowlist** và thiết kế câu truy vấn riêng.
- PreparedStatement không tự xác thực quyền truy cập dữ liệu. Vẫn phải có **authorization** và giới hạn truy vấn phù hợp.
- Không tự suy ra driver, schema, credential hay database đều hoạt động đúng chỉ từ đoạn mã.
- Giá trị `null` có ngữ nghĩa SQL riêng; nếu muốn tìm trường null, cần viết điều kiện truy vấn thích hợp, không coi mọi `setString(..., null)` như `IS NULL`.

## 4. Không phải bước biến đổi nào cũng xóa taint

Xét một service:

```java
static String normalized(String raw) {
    return raw == null ? "" : raw.trim().toLowerCase(
        java.util.Locale.ROOT);
}
```

Phương thức này có thể cung cấp **hợp đồng nullness** tốt hơn: kết quả khác null với các đầu vào hợp lệ về mặt runtime. Nó cũng chuẩn hóa khoảng trắng và chữ hoa/thường. Nhưng `trim()` và `toLowerCase()` **không phải cơ chế phòng SQL injection hoặc shell injection**.

Với mục đích phân tích taint:

```text
input: TAINTED
  |
  v
trim(): TAINTED
  |
  v
toLowerCase(): TAINTED
  |
  v
return: TAINTED
```

Một analyzer có thể truyền taint qua các phép biến đổi chuỗi; chỉ xóa dấu taint khi có **cơ sở đúng cho loại thuộc tính và sink đang kiểm tra**.

| Thao tác | Có ích cho | Không tự bảo đảm |
| --- | --- | --- |
| `trim()` | Chuẩn hóa khoảng trắng đầu/cuối | SQL/command/path/HTML safe |
| `toLowerCase(Locale.ROOT)` | Chuẩn hóa chữ theo locale ổn định | Loại bỏ ký tự điều khiển hoặc injection |
| Regex chỉ chữ và số, độ dài giới hạn | Ràng buộc dạng dữ liệu cho một trường cụ thể | Phân quyền, an toàn khi dùng trong mọi sink |
| HTML encoding | Tùy ngữ cảnh output HTML cụ thể | An toàn cho SQL, shell hoặc JavaScript context bất kỳ |
| URL encoding | Biểu diễn component của URL trong ngữ cảnh xác định | Chống SSRF hoặc bảo đảm host đích |
| PreparedStatement bind | Tách giá trị dữ liệu khỏi cú pháp SQL | Ngăn mọi lỗ hổng logic/authorization |
| Tránh shell, truyền argv cố định | Tránh nhiều dạng shell interpretation | Không tự loại bỏ **argument injection** của chương trình con |
| Allowlist lệnh/chức năng | Giới hạn operation có thể thực thi | Kiểm soát side effects của mọi tham số |

**Kiểm tra định dạng (validation)** và **cơ chế sử dụng an toàn tại sink** nên phối hợp: validation đáp ứng quy tắc nghiệp vụ; parameterization/typed API/tránh shell giúp bảo đảm đầu vào không biến thành cú pháp điều khiển.

## 5. Đường đi nhiều tầng: controller → service → repository

Đây là cấu trúc gần với dịch vụ Java sử dụng Spring. Ví dụ dưới đây minh họa annotation và luồng dữ liệu, **cần Spring và JDBC dependencies** nếu muốn biên dịch:

```java
@org.springframework.web.bind.annotation.RestController
final class UserController {
    private final UserService service;

    UserController(UserService service) {
        this.service = service;
    }

    @org.springframework.web.bind.annotation.GetMapping("/users/search")
    java.util.List<Long> search(
        @org.springframework.web.bind.annotation.RequestParam String name)
        throws java.sql.SQLException {
        return service.searchByName(name);
    }
}

final class UserService {
    private final UserRepository repository;

    UserService(UserRepository repository) {
        this.repository = repository;
    }

    java.util.List<Long> searchByName(String name)
        throws java.sql.SQLException {
        String normalized = name.trim();
        return repository.findByName(normalized);
    }
}

final class UserRepository {
    private final javax.sql.DataSource dataSource;

    UserRepository(javax.sql.DataSource dataSource) {
        this.dataSource = dataSource;
    }

    java.util.List<Long> findByName(String name)
        throws java.sql.SQLException {
        java.util.List<Long> ids = new java.util.ArrayList<>();
        try (java.sql.Connection c = dataSource.getConnection();
             java.sql.PreparedStatement ps = c.prepareStatement(
                 "SELECT id FROM users WHERE name = ?")) {
            ps.setString(1, name);
            try (java.sql.ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    ids.add(rs.getLong("id"));
                }
            }
        }
        return ids;
    }
}
```

Điểm quan trọng:

1. `@RequestParam` biểu thị dữ liệu tới từ request khi endpoint được framework gọi; đây có thể là **source** trong taint model.
2. `name.trim()` truyền dữ liệu sang chuỗi mới nhưng không “xóa taint”.
3. `findByName` nhận giá trị không tin cậy tại tham số, nhưng **thao tác ở sink sử dụng bind parameter**, không ghép giá trị vào SQL.
4. Một analyzer cần biết cách Spring đưa dữ liệu vào tham số controller và summary của JDBC để tạo kết luận phù hợp.
5. Cảnh báo nullness là câu chuyện khác: nếu framework/controller có thể cung cấp `null` hoặc giá trị không tồn tại, `trim()` có thể gây NPE, tùy hợp đồng và cấu hình request binding. Không tự giả định annotation mapping bảo đảm non-null trong mọi ngữ cảnh gọi.

### Hai con đường có cùng helper

```text
HTTP user-controlled name ──> searchByName(name) ──> findByName(name)
                                                        |
Trusted constant --------───> searchByName("system") ───┘
```

Một phân tích không nhạy theo ngữ cảnh gọi có thể gộp input **trusted** và **tainted** vào cùng trạng thái helper, tạo cảnh báo thừa cho nơi gọi trusted. Một analyzer dùng method summary **quan hệ** (“taint của output/đối số tương ứng”) hoặc context sensitivity có thể giữ chính xác hơn. Kết quả phụ thuộc rule, alias, call graph và mô hình API, không phải chỉ nhãn “context-sensitive”.

## 6. Command injection: nguy hiểm khi đầu vào biến thành cú pháp lệnh

Mã **minh họa không an toàn**:

```java
// KHÔNG dùng trực tiếp trong hệ thống.
String userValue = request.getParameter("name");
new ProcessBuilder(
    "sh", "-c", "printf '%s' " + userValue
).start();
```

Trong tình huống này, chuỗi do request kiểm soát được nối vào **văn bản script cho shell** (`sh -c`). Shell có cú pháp đặc biệt; khi chuỗi người dùng được đưa vào vị trí có thể thay đổi cú pháp, nó không còn chỉ là dữ liệu. Tùy hệ điều hành, shell và command, tác động có thể nguy hiểm.

**Không giải quyết bằng một câu “escape tất cả ký tự lạ” chung chung.** Quoting/escaping đúng phụ thuộc shell, platform, cách lồng chuỗi và ứng dụng nhận tham số. Cách phòng thủ ưu tiên:

1. **Tránh thực thi process nếu có API Java thay thế.** Ví dụ đọc file với `Files`, truy vấn dữ liệu qua JDBC, xử lý văn bản bằng thư viện Java.
2. **Không đi qua shell** nếu không thực sự cần: dùng `ProcessBuilder` với executable và các phần tử argv tách biệt.
3. **Cho phép danh sách thao tác cố định** do server quyết định; không để HTTP chọn path executable, script hoặc arbitrary option.
4. **Xác thực từng đối số** theo ý nghĩa nghiệp vụ và giao diện CLI; tránh argument injection dù không dùng shell.
5. Chạy bằng **tài khoản quyền tối thiểu**, hạn chế môi trường, thư mục làm việc, tài nguyên và thời gian.

### Truyền argv tách biệt là cần thiết nhưng chưa luôn đủ

```java
// Ví dụ hình thức: application-controlled executable và fixed options.
ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/tool", "--mode", "fixed", userValue
);
```

Đây là cú pháp ProcessBuilder hợp lệ về khái niệm trên hệ có executable tương ứng; **không phải một chương trình chạy được độc lập** và **không phải kết luận an toàn**. Dù không có shell, `userValue` có thể được **chính chương trình `tool` diễn giải là option hoặc chỉ thị**, tùy hợp đồng CLI. Một số CLI hỗ trợ dấu kết thúc option `--`, một số không. Muốn an toàn phải hiểu hợp đồng từng chương trình, ràng buộc đối số (chẳng hạn ID chỉ chứa chữ số, hoặc allowlist tên tác vụ), và không cho phép người dùng chọn operation có hại.

### Thiết kế tốt hơn: không đưa command từ HTTP tới OS

Thay vì nhận `command` từ request:

```java
enum ReportKind { SUMMARY, DAILY }

static ReportKind parseKind(String input) {
    if ("summary".equals(input)) return ReportKind.SUMMARY;
    if ("daily".equals(input)) return ReportKind.DAILY;
    throw new IllegalArgumentException("Unsupported report kind");
}

static String createReport(ReportKind kind) {
    return switch (kind) {
        case SUMMARY -> "Summary report";
        case DAILY -> "Daily report";
    };
}
```

Ví dụ `switch` expression yêu cầu phiên bản Java hỗ trợ thích hợp (Java 14+ ở dạng chuẩn). Mã này thể hiện **server sở hữu tập hành động được phép** và sử dụng Java API nội bộ, thay vì để input tạo thành dòng lệnh shell. Nếu công việc thật sự cần process ngoài, phần lựa chọn lệnh và đối số vẫn phải là logic backend có kiểm soát.

## 7. Đường dẫn file: chặn traversal nhưng không quên symbolic links

Một request có thể có tham số `fileName`:

```java
// MINH HỌA NGUY HIỂM: không coi userValue là path tin cậy.
String fileName = request.getParameter("file");
java.nio.file.Path file =
    java.nio.file.Path.of("/srv/reports").resolve(fileName);
byte[] data = java.nio.file.Files.readAllBytes(file);
```

Nếu đầu vào có các thành phần điều hướng đường dẫn, thao tác `resolve` có thể tạo đường dẫn vượt vùng dự kiến. **Path traversal** là vấn đề của ý nghĩa đường dẫn, khác với SQL injection hay shell injection.

### Chặn cú pháp bằng tên file đơn giản

Với nghiệp vụ chỉ cho tên báo cáo gồm chữ, số, `_` và `-`, giới hạn độ dài và **không cho dấu phân cách đường dẫn**:

```java
static String validateReportName(String input) {
    if (input == null
            || !input.matches("[A-Za-z0-9_-]{1,40}")) {
        throw new IllegalArgumentException("Invalid report name");
    }
    return input;
}
```

Sau validation, một tên như `daily_2026` là **một thành phần tên**, không phải đường dẫn tương đối tùy ý. Nếu thiết kế nghiệp vụ không cần người dùng đưa path, cách tốt hơn nữa là **server ánh xạ ID được phép sang file**.

### Nếu thật sự phải nhận đường dẫn tương đối

Có thể thêm kiểm tra cú pháp:

```java
static java.nio.file.Path resolveLexically(
        java.nio.file.Path base, String relative) {
    java.nio.file.Path root = base.toAbsolutePath().normalize();
    java.nio.file.Path result = root.resolve(relative).normalize();
    if (!result.startsWith(root)) {
        throw new IllegalArgumentException("Outside allowed directory");
    }
    return result;
}
```

Nhưng `normalize()`/`startsWith()` là kiểm tra **đường dẫn dạng từ vựng (lexical)**. Nó **không tự bảo đảm** file đích thật sự nằm dưới root sau khi hệ thống tệp giải quyết **symbolic link**, mount hay các thay đổi đồng thời. `startsWith` trên `Path` là so sánh thành phần path theo provider, không phải lời hứa phân quyền truy cập file.

Một giải pháp cần đồng thời xem:

- Có chấp nhận path tùy ý thật không, hay chỉ chấp nhận server-side ID?
- Có dùng `toRealPath` cho file/root đang tồn tại và kiểm tra quan hệ với root canonical không?
- Có symlink/junction hoặc thay đổi file giữa lúc kiểm tra và lúc mở (**TOCTOU**) không?
- Có dùng cơ chế mở file an toàn và quyền filesystem hạn chế không?
- Đường dẫn nhạy cảm có được giới hạn bởi authorization người dùng không?

Ngay cả `toRealPath` trước `Files.readAllBytes` cũng có thể gặp **race** nếu namespace bị bên khác thay đổi giữa hai thao tác. Không được khẳng định một phép normalize đơn giản giải quyết mọi biến thể path traversal.

## 8. URL và SSRF: dữ liệu HTTP thành địa chỉ kết nối ra ngoài

Một endpoint nhận `url` và gọi:

```java
// Mã minh họa cấu trúc có nguy cơ SSRF.
java.net.URI target = java.net.URI.create(userProvidedUrl);
java.net.http.HttpClient client = java.net.http.HttpClient.newHttpClient();
java.net.http.HttpRequest requestToRemote =
    java.net.http.HttpRequest.newBuilder(target).GET().build();
java.net.http.HttpResponse<String> response = client.send(
    requestToRemote,
    java.net.http.HttpResponse.BodyHandlers.ofString()
);
```

Ở đây nguồn dữ liệu được dùng để chọn **máy chủ/đích mạng** mà server sẽ kết nối. Nếu không kiểm soát, đây có thể là trường hợp **server-side request forgery (SSRF)**. Nó không liên quan đến việc chuỗi có dấu nháy SQL hay không.

Biện pháp thiết kế:

1. Ưu tiên **danh sách service endpoint cố định ở backend**, client chỉ chọn ID từ allowlist.
2. Nếu bắt buộc cho URL động, kiểm soát scheme, host, port và đường đích theo chính sách được thiết kế rõ.
3. Xem xét DNS resolution, địa chỉ IP thực, proxy, redirect và các thay đổi tên miền theo thời gian.
4. Dùng chính sách mạng egress/firewall để ngăn kết nối tới những vùng không cần thiết, đặc biệt các dịch vụ nội bộ nhạy cảm.
5. Không tự tin chỉ vì regex URL trông hợp lệ: cú pháp hợp lệ **không chứng minh đích kết nối được phép**.

Nếu `HttpClient.Redirect` được cấu hình để theo redirect, chính sách kiểm soát URL cần xét các đích mới. Nếu tool/static analyzer không mô hình redirects, DNS hay proxy, kết luận của nó vẫn có phạm vi giới hạn.

## 9. Taint analysis biểu diễn đường dữ liệu ra sao?

Một taint analyzer có thể biểu diễn mỗi giá trị bằng hai thành phần:

```text
AbstractValue = (ordinaryValueInfo, taintInfo)

taintInfo ∈ {CLEAN, TAINTED, MAYBE_TAINTED}
```

Đây chỉ là miền minh họa. Công cụ thực tế có thể theo dõi nhiều **loại taint**, nhiều nhãn source/sink, thông tin sanitizer hoặc một lattice khác.

### Hàm chuyển cơ bản

| Lệnh/biểu thức | Lan truyền dữ liệu | Khả năng xử lý taint |
| --- | --- | --- |
| `x = source()` | Gán giá trị từ source | `x` nhận nhãn nguồn tương ứng |
| `y = x` | Sao chép giá trị | `y` kế thừa taint của `x` |
| `z = "a" + x` | Tạo chuỗi từ `x` | `z` thường giữ taint nếu `x` tainted |
| `z = x.trim()` | Biến đổi chuỗi | Thường giữ taint |
| `obj.field = x` | Ghi dữ liệu vào heap | Cần field/alias tracking |
| `y = obj.field` | Đọc dữ liệu trong heap | Taint phụ thuộc trạng thái trường |
| `y = helper(x)` | Truyền qua lời gọi | Phụ thuộc summary/analysis callee |
| `sink(y)` | Dữ liệu được sử dụng | Kiểm tra nhãn/điều kiện đúng rule |

**Lưu ý:** trong một công cụ rất thô, `TAINTED ⊔ CLEAN` có thể thành `MAYBE_TAINTED`. Một công cụ dùng tập nguồn hoặc tracking theo đường đi có thể lưu nhiều thông tin hơn. Khi một guard loại bỏ trường hợp nguy hiểm, analyzer phải có đủ khả năng lọc **những trạng thái đường đi không khả thi**.

### Truy vết trên CFG và method boundaries

```text
[B1] name = getParameter("name")  --> TAINTED
             |
             v
[B2] if (name == null) return 400
             |
             v
[B3] clean = name.trim()          --> TAINTED
             |
             v
[B4] repository.search(clean)
             |
             v
[R1] sql = PREFIX + clean         --> TAINTED
             |
             v
[R2] Statement.executeQuery(sql) --> SINK
```

Ở `B2`, việc chứng minh `name != null` chỉ giúp loại bỏ một số lỗi **null dereference**. Nó **không loại bỏ nguy cơ injection** khi chuỗi được ghép vào SQL ở `R1`. Hai thuộc tính phân tích độc lập, dù cùng dùng CFG và dữ liệu đầu vào.

## 10. Alias, mutable objects và dữ liệu gián tiếp

Một đường taint có thể đi qua object mutable:

```java
static void addUserText(StringBuilder output, String userText) {
    output.append(userText);
}

static String assemble(String raw) {
    StringBuilder builder = new StringBuilder("prefix:");
    StringBuilder same = builder;
    addUserText(same, raw);
    return builder.toString();
}
```

Nếu `raw` có taint thì nội dung `builder` cũng có thể mang taint vì `same` và `builder` tham chiếu **cùng đối tượng StringBuilder**. Một analyzer chỉ theo dõi `return value` của `addUserText` sẽ bỏ qua tác dụng phụ trên heap.

Với collection:

```java
java.util.List<String> names = new java.util.ArrayList<>();
names.add(raw);
String chosen = names.get(0);
```

Đường taint đi qua **phần tử danh sách**, không nhất thiết qua một biến local đơn giản. Phân tích heap/array/collection modeling, alias và method summary quyết định khả năng truy vết.

### Interprocedural summary

Một summary tốt cho `addUserText` có thể nói:

```text
Nếu arg1 = TAINTED
và arg0 trỏ tới builder @B,
thì nội dung heap(@B) sau lời gọi có thể TAINTED.
```

Đây là quan hệ *input → heap effect*. Chỉ ghi “void method returns nothing” không đủ. Khi đọc cảnh báo, nếu đường trace nhảy qua một method thư viện, cần biết analyzer dùng **summary nào** cho side effects và return values.

## 11. Path sensitivity: đường dữ liệu có thật sự tới sink?

Xét:

```java
static void route(String input, boolean useTrustedValue,
        java.sql.Connection connection)
        throws java.sql.SQLException {
    String text;
    if (useTrustedValue) {
        text = "constant";
    } else {
        text = input;
    }
    // Dùng text để tạo SQL bằng phép ghép chuỗi sẽ có nguy cơ
    // trên nhánh useTrustedValue == false nếu input không tin cậy.
}
```

Nếu analyzer gộp hai nhánh thành “`text` có thể tainted”, nó không xác định được **nhánh trusted** riêng. Một phân tích path-sensitive có thể gắn điều kiện:

```text
Path 1: useTrustedValue = true
        text = "constant"     -> CLEAN

Path 2: useTrustedValue = false
        text = input          -> TAINTED nếu input tainted
```

Truy vấn tính khả thi của cảnh báo thường có dạng:

```text
PC_error =
  PC_reaches_sink
  ∧ input_is_untrusted
  ∧ dangerous_use_at_sink
  ∧ no_effective_guard_on_path
```

Trong symbolic execution, một bộ giải có thể được hỏi `SAT/UNSAT/UNKNOWN` cho ràng buộc được mô hình. **SAT** nghĩa là có nghiệm trong mô hình, không tự động chứng minh exploit thực tế; **UNSAT** loại trừ đường đang hỏi theo giả định; **UNKNOWN** không đủ căn cứ. Một bộ phân tích không path-sensitive có thể đưa cảnh báo “possible”, không sai về mặt bảo thủ nếu đường thực sự có thể tồn tại.

### Guard có thật và guard chỉ là điều kiện “mang vẻ” làm sạch

```java
if (!user.isAllowedToAccess(reportId)) {
    throw new SecurityException("Access denied");
}
return reportService.load(reportId);
```

Nếu `isAllowedToAccess` thực sự được thực thi cho đối tượng và người dùng liên quan, đây là **authorization guard**, có thể loại trừ một đường truy cập trái phép. Nhưng nó **không thay** việc xử lý an toàn khi `reportId` được dùng làm path hoặc command. Cần phân biệt loại thuộc tính mà từng guard chứng minh.

## 12. Các cơ chế phòng vệ theo sink

| Sink hoặc nguy cơ | Phòng vệ chính | Kiểm tra bổ sung |
| --- | --- | --- |
| SQL giá trị dữ liệu | JDBC `PreparedStatement`/bind parameters | Authorization, schema, giới hạn truy vấn, driver |
| Tên bảng/cột SQL do client chọn | Allowlist ánh xạ tên logic sang cấu trúc SQL server quản lý | Không ghép identifier tùy ý |
| Shell command | Tránh shell, gọi API Java hoặc tập lệnh cố định | Allowlist operation, kiểm soát argv, quyền process |
| Đối số CLI | Validate theo contract CLI, không cho tùy ý truyền option | Chặn argument injection, kiểm tra `--` nếu chương trình hỗ trợ |
| File read/write | Server-side ID mapping, path policy, quyền file | Symlink, canonical path, TOCTOU, authorization |
| Network URL | Endpoint allowlist và egress policy | DNS, IP, redirect, proxy, scheme/port |
| HTML output | Context-aware output encoding/template autoescape | Không thay thế SQL/command safety |
| Logging input | Logging API đúng cách, tránh dữ liệu bí mật, giới hạn log | Dữ liệu điều khiển, multiline logs và bí mật |

Một sanitizer chỉ đúng cho **một sink hoặc ngữ cảnh nhất định**. Ví dụ HTML escaping dành cho HTML text node chưa chắc đúng cho JavaScript string literal, URL attribute hoặc CSS. Tương tự, URL encoding không phải cơ chế chống SSRF.

### Giữ nguyên nguyên tắc quyền tối thiểu

Kể cả khi tránh injection, giới hạn quyền truy cập database, filesystem, network và process vẫn có giá trị: nếu một lỗi khác xuất hiện, tác động có thể được giảm đi. Nhưng **quyền tối thiểu không thay thế việc sửa đường dữ liệu nguy hiểm**; nó là một lớp phòng vệ bổ sung.

## 13. Một ví dụ Java độc lập có thể biên dịch và chạy

Tạo tệp `UntrustedDataLab.java`. Mã minh họa **validation theo nghiệp vụ và lựa chọn thao tác server-side**, không thực hiện truy vấn database, không gọi shell hay mạng:

```java
import java.util.Locale;

public final class UntrustedDataLab {
    private UntrustedDataLab() {}

    enum ReportKind {
        SUMMARY, DAILY
    }

    static ReportKind parseReportKind(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing report kind");
        }
        String value = raw.trim().toLowerCase(Locale.ROOT);
        return switch (value) {
            case "summary" -> ReportKind.SUMMARY;
            case "daily" -> ReportKind.DAILY;
            default -> throw new IllegalArgumentException(
                "Unsupported report kind");
        };
    }

    static long parsePositiveId(String raw) {
        if (raw == null || !raw.matches("[1-9][0-9]{0,17}")) {
            throw new IllegalArgumentException("Invalid numeric ID");
        }
        long result = Long.parseLong(raw);
        if (result <= 0) {
            throw new IllegalArgumentException("Invalid numeric ID");
        }
        return result;
    }

    static String validateFileLabel(String raw) {
        if (raw == null ||
                !raw.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException("Invalid file label");
        }
        return raw;
    }

    static String describe(ReportKind kind, long reportId,
            String fileLabel) {
        return switch (kind) {
            case SUMMARY -> "Summary " + reportId + " / " + fileLabel;
            case DAILY -> "Daily " + reportId + " / " + fileLabel;
        };
    }

    public static void main(String[] args) {
        ReportKind kind = parseReportKind(" SUMMARY ");
        long reportId = parsePositiveId("123");
        String label = validateFileLabel("daily_2026");
        System.out.println(describe(kind, reportId, label));

        try {
            parseReportKind("not-supported");
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected unknown report kind");
        }

        try {
            validateFileLabel("../outside");
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected path-like label");
        }
    }
}
```

Biên dịch/chạy với JDK hỗ trợ switch expression (Java 14+):

```bash
javac UntrustedDataLab.java
java UntrustedDataLab
```

Đầu ra dự kiến:

```text
Summary 123 / daily_2026
Rejected unknown report kind
Rejected path-like label
```

Phần quan trọng: `parseReportKind` trả một **enum server kiểm soát**, không trả chuỗi để đưa vào shell. `parsePositiveId` chuyển đầu vào thành **giá trị số hợp lệ theo chính sách ví dụ**. `validateFileLabel` chỉ chấp nhận **một nhãn**, không phải path. Nhưng các hàm này **không tự bảo đảm** SQL hoặc OS operations an toàn khi có người dùng khác sửa code sử dụng giá trị; tại sink vẫn phải dùng đúng API/authorization.

### Các trường hợp biên cần kiểm tra

| Input | Hàm | Kết quả kỳ vọng |
| --- | --- | --- |
| `"summary"` | `parseReportKind` | `SUMMARY` |
| `" DAILY "` | `parseReportKind` | `DAILY` |
| `null` | `parseReportKind` | Từ chối |
| `"abc"` | `parsePositiveId` | Từ chối |
| `"0"` | `parsePositiveId` | Từ chối |
| `"12"` | `parsePositiveId` | 12 |
| `"../outside"` | `validateFileLabel` | Từ chối |
| `"a-b_09"` | `validateFileLabel` | Chấp nhận |

Regex ID `[1-9][0-9]{0,17}` chỉ cho tối đa 18 chữ số dương. Đây là **quy tắc ứng dụng giả định**, không phải khuôn mẫu chung bắt buộc cho mọi ID. Nếu nghiệp vụ dùng UUID, số 0 hợp lệ hoặc path có cấu trúc, cần thiết kế rule riêng.

## 14. Từ source code tới bytecode: analyzer nhìn thấy gì?

Trong Java servlet/Spring, controller có thể có annotation thể hiện route và binding. Một analyzer ở mức **source/AST** thường nhìn thấy parameter name và method call; analyzer ở mức **bytecode** thường thấy lời gọi `invokeinterface`/`invokevirtual`/`invokestatic`, thao tác chuỗi và chuyển tham số qua các phương thức.

Các bước phân tích ý tưởng:

```text
Source or bytecode
       |
       v
Call graph + CFG / interprocedural CFG
       |
       v
Mark HTTP source arguments as TAINTED
       |
       v
Propagate through local assignments / heap / calls / returns
       |
       v
Recognize dangerous sink with context-specific rule
       |
       v
Check guards, sanitizer semantics and feasibility
       |
       v
Report source-to-sink trace + assumptions
```

Với framework, analyzer còn cần biết entry points do runtime tạo: HTTP handler được container gọi dù trong ứng dụng không có `main()` trực tiếp gọi controller. Nếu framework model thiếu, source có thể **không được nhận diện**, dẫn tới false negative. Nếu dependency jar/classpath thiếu, công cụ có thể không theo đường gọi hoặc phải dùng summary quá rộng.

### Không suy đoán từ tên công cụ

- Một checker có thể nhận ra “chuỗi từ request được nối vào SQL” bằng quy tắc cú pháp đơn giản.
- Một checker khác có thể có **taint tracking liên thủ tục** cho cả heap/alias/collection.
- Một checker khác nữa có thể chỉ phát hiện vài sink cụ thể và không mô hình HTTP framework bạn đang dùng.

Những công cụ Java như SpotBugs, PMD, Error Prone hoặc nền tảng phân tích mã nguồn như Sonar có phạm vi/rule khác nhau theo phiên bản và cấu hình. **Không mặc định** tất cả đều theo taint end-to-end hoặc có cùng rule source/sink/sanitizer. Muốn biết một cảnh báo cụ thể đến từ thuật toán nào, đọc tài liệu rule/plugin thực tế.

## 15. Các nguyên nhân thường gặp của false positive

Một cảnh báo có thể chưa phản ánh đường lỗi thực khi:

1. Analyzer gộp dữ liệu từ **hai caller khác nhau**: một input tainted, một giá trị constant, khiến đường trusted bị báo.
2. Không nhận diện đúng API **PreparedStatement.bind** và coi tham số dữ liệu như SQL text.
3. Bỏ qua nhánh validation/allowlist khiến một đường bị báo **không còn khả thi**.
4. Mô hình heap/alias quá thô gán taint của object này sang object khác không thể alias.
5. Framework summary không khớp method overload hoặc phiên bản dependency.
6. Một hàm sanitizer thực sự đúng với sink nhưng công cụ chưa biết ý nghĩa của nó.

**Không được coi cảnh báo là false positive chỉ vì regex “có vẻ chặt”.** Cần chứng minh đường đến sink bị loại trừ hoặc API thật sự phân tách cú pháp và dữ liệu trong mọi nhánh liên quan.

### Ví dụ phân biệt lời gọi “an toàn” và “có nguy cơ”

```java
static void query(java.sql.Connection c, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement ps =
             c.prepareStatement(
                 "SELECT id FROM users WHERE name = ?")) {
        ps.setString(1, name);
        try (java.sql.ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                rs.getLong(1);
            }
        }
    }
}
```

Nếu analyzer phát cảnh báo SQL injection chỉ vì `name` từ HTTP được truyền đến `setString`, cần xem **rule có phân biệt parameter binding với ghép SQL không**. Nếu cùng tên `name` lại được dùng tại một điểm khác để tạo tên bảng động, câu trả lời có thể khác.

## 16. Các nguyên nhân thường gặp của false negative

Một lỗi có thể không bị báo vì:

1. Controller/handler không được đánh dấu là HTTP source do thiếu framework model.
2. Dữ liệu được lưu vào **field, collection, message queue hoặc database**, rồi đọc lại tại sink; analyzer không theo dõi luồng gián tiếp.
3. Call graph bỏ sót callback, reflection, proxy, dynamic dispatch hoặc native code.
4. Analyzer gán một annotation `@Sanitized` đáng tin dù implementation thực tế không làm sạch đúng sink.
5. Rule chỉ kiểm tra `Statement.executeQuery` nhưng dữ liệu nguy hiểm đi qua overload hoặc thư viện truy vấn khác.
6. Phân tích hết ngân sách thời gian/path hoặc file không nằm trong scope.
7. Không đủ dependency/classpath, generated code hoặc build artifact khác với source được review.
8. Lỗi nằm trong các thao tác OS/URL/file không được rule taint cụ thể coi là sink.

Một công cụ không phát cảnh báo cho các ví dụ trên **không có nghĩa chứng minh toàn bộ mã đã an toàn**; có thể nó không hỗ trợ loại rule hay framework cần thiết.

## 17. Cách triage cảnh báo với bằng chứng

Khi thấy vấn đề “tainted data reaches a sensitive sink”, không bắt đầu bằng việc xóa rule. Hãy dựng **chuỗi bằng chứng**:

| Bước | Câu hỏi | Bằng chứng cần thu |
| --- | --- | --- |
| **1. Xác định source** | Tham số HTTP nào đi vào? | Route/controller, tên field, nguồn request |
| **2. Xác định sink** | API nguy hiểm nào dùng dữ liệu? | Tên phương thức/overload, dòng mã, loại thao tác |
| **3. Truy propagation** | Qua biến, helper, field hay collection nào? | Call chain, assignments, heap effects |
| **4. Đường điều khiển** | Có guard/branch loại trừ đường nguy hiểm không? | CFG, path condition, validation đúng cách |
| **5. Mô hình công cụ** | Analyzer hiểu source/sink/sanitizer nào? | Rule ID, tool/version, tài liệu/summary |
| **6. Phòng vệ ở sink** | Dùng parameterization, allowlist hoặc API typed chưa? | Code chính xác tại ranh giới hành động |
| **7. Bằng chứng chạy** | Test an toàn và trường hợp biên có hợp lệ không? | Unit/integration test, reproduction hợp pháp |
| **8. Kết luận** | Đúng, báo thừa, hay chưa đủ chứng cứ? | Trace + assumption + action |

### Mẫu ghi chép

```text
Finding / rule ID:
Tool / version:
Commit / JDK / classpath:
HTTP entry point:
Untrusted parameter:
Call chain:
Propagation steps:
Sink API and dangerous argument:
Guards / sanitizers and their exact semantics:
Authorization requirements:
Framework/library/environment assumptions:
Test evidence:
Conclusion: true positive / false positive / needs investigation
Fix or risk acceptance record:
```

**Phân loại rõ:** “chưa thể tái hiện” không đồng nghĩa false positive. Với HTTP, lỗi có thể cần request form đặc biệt, điều kiện dữ liệu DB, phiên bản dependency, loại OS hoặc quyền người dùng khác; test an toàn cần được thực hiện trong môi trường được phép và kiểm soát tác động.

## 18. Quy trình khắc phục theo từng loại sink

### SQL

Thay `Statement` ghép chuỗi bằng `PreparedStatement` với placeholders cho **giá trị**. Nếu query structure phụ thuộc yêu cầu người dùng, ánh xạ lựa chọn được phép sang **đoạn SQL do server định nghĩa**; không cho client cung cấp SQL fragment tùy ý.

### Command/process

Ưu tiên API Java hoặc tác vụ server-defined. Nếu process thực sự cần thiết, không tạo shell script từ request; validate loại tác vụ và từng argv theo contract của chương trình con, cố định executable, giảm quyền và giới hạn tài nguyên. Không xem việc dùng `ProcessBuilder` riêng lẻ là bảo đảm chống argument injection.

### File

Không nhận raw path nếu có thể dùng ID. Giới hạn kiểu file/chức năng, path policy, authorization và quyền filesystem. Với path thực sự động, xem canonicalization, symlink và race; **lexical normalize là bước kiểm tra chứ không là giải pháp tổng quát**.

### Network

Chỉ cho các endpoint hợp lệ; kiểm soát scheme/host/port, DNS, redirect và egress. Không để HTTP client của server kết nối tùy ý tới mạng nội bộ hay tài nguyên nhạy cảm.

### Sau khi sửa

Chạy lại test, build và analyzer trên **cùng commit/rule set**, ghi thay đổi đường taint, trường hợp biên và regression test. Một cảnh báo biến mất vì sửa sink đúng cách là tốt; một cảnh báo biến mất vì suppression, timeout hoặc thu hẹp scope **không chứng minh** đã khắc phục rủi ro.

## 19. IDE, build và CI: giữ phân tích tái lập

| Môi trường | Việc nên làm | Hạn chế cần nhớ |
| --- | --- | --- |
| **IDE** | Theo trace source→sink, điều hướng call hierarchy, xem rule | IDE có thể chưa có toàn bộ classpath/generated code |
| **Build** | Quét đúng module, dependency và bytecode/source của phiên bản định phát hành | Có thể bỏ phần code không thuộc target compile |
| **CI** | Giữ rule set, quality gate và baseline; lưu report cùng commit | Cache và exclusion có thể che khác biệt giữa lần quét |
| **Integration test** | Kiểm tra routing, binding, JDBC/sandbox OS và authorization | Chỉ chứng minh trên những đầu vào/môi trường đã chạy |
| **Production logging** | Quan sát lỗi thực, audit access theo chính sách bảo mật | Tránh log bí mật/đầu vào nhạy cảm; logging không thay proof |

Các thông tin nên lưu khi một finding khác nhau giữa IDE và CI:

1. JDK, source/target release, compiler và annotation processors.
2. Tool, phiên bản plugin, rule ID và cấu hình taint sources/sinks.
3. Classpath, dependency versions, generated sources và framework model.
4. Commit, branch, artifact được phân tích và phạm vi exclusion.
5. Thời gian chạy, timeout, path budget, cache và trạng thái scan completed/incomplete.
6. Cơ chế triển khai: controller/route thực sự có được gọi, DB driver/OS/network policy ra sao?

Không giả định hai tool báo khác nhau vì một tool “thông minh hơn” nếu thực ra chúng đang dùng scope và classpath khác nhau.

## 20. Bài tập thực hành

### Bài A — Vẽ taint trace của HTTP → SQL

Cho:

```java
String keyword = request.getParameter("q");
String cleaned = keyword == null ? "" : keyword.trim();
String sql = "SELECT id FROM products WHERE title = '" + cleaned + "'";
statement.executeQuery(sql);
```

1. Xác định source, các propagation step và sink.
2. Việc xử lý `null` và `trim()` đã loại trừ SQL injection chưa? Giải thích.
3. Viết lại sink bằng prepared statement và một `?` cho giá trị `title`.
4. Cần kiểm tra quyền xem danh mục hay giới hạn truy vấn riêng không?

### Bài B — Không nhầm loại vấn đề

Xem bốn input:

```text
?name=...
?file=...
?targetUrl=...
?task=...
```

Với mỗi input, nêu **một sink tương ứng** (SQL, file, network, process) và **phòng vệ thích hợp**. Tại sao cùng một regex alphanumeric không thể là giải pháp chung cho mọi thao tác?

### Bài C — Alias trong taint analysis

Với `assemble(raw)` ở mục 10, vẽ:

```text
rho(builder) = @B
rho(same)    = @B
heap(@B).content taint = ?
```

Giải thích tại sao sau `addUserText(same, raw)`, `builder.toString()` có thể tainted mặc dù không có câu lệnh `builder = raw`.

### Bài D — Guard chỉ chứng minh đúng thuộc tính

Với:

```java
if (userId == null) {
    throw new IllegalArgumentException("Missing id");
}
String sql = "SELECT * FROM users WHERE id='" + userId + "'";
statement.executeQuery(sql);
```

Guard loại trừ được loại lỗi nào? Tại sao không thể tự coi `userId` đã an toàn cho SQL? Nếu nghiệp vụ dùng ID số, nên thiết kế kiểu và API thế nào?

### Bài E — Đường dẫn và symlink

Giải thích sự khác nhau giữa `Path.normalize()`, `Path.startsWith(root)`, `toRealPath()` và quyền filesystem. Vì sao một phép check rồi read sau đó vẫn có khả năng bị **TOCTOU** nếu bên khác có thể sửa đường dẫn/symlink?

### Bài F — Shell so với đối số CLI

Đối chiếu hai chiến lược:

```java
// KHÔNG AN TOÀN: input được đưa vào shell script.
new ProcessBuilder("sh", "-c", "tool " + userInput).start();

// Không dùng shell, nhưng vẫn phải validate argv cho tool.
new ProcessBuilder("/usr/bin/tool", userInput).start();
```

Tại sao trường hợp thứ hai loại bỏ một lớp cú pháp shell nhưng chưa tự động giải quyết vấn đề **argument injection**? Đề xuất API Java hoặc enum tác vụ do server xác định.

### Bài G — Phân biệt false positive và false negative

Một analyzer báo truy vấn dùng `PreparedStatement#setString` “có dữ liệu không tin cậy”. Bạn sẽ xem điều gì trước khi gọi đó là false positive? Ngược lại, nếu một route Spring sử dụng repository qua callback không được mô hình hóa và không có cảnh báo, tại sao đó chưa phải bằng chứng an toàn?

### Bài H — Kiểm chứng một finding trong dự án

Chọn **một cảnh báo thật sự có** từ công cụ Java hoặc tự dựng ví dụ mô phỏng nếu dự án chưa có cảnh báo. Ghi:

| Trường | Nội dung |
| --- | --- |
| HTTP source | Entry point và tên input |
| Propagation | Các biến/hàm/field/callback đã truyền dữ liệu |
| Sink | API, đối số và ngữ cảnh cần bảo vệ |
| Guard | Điều kiện đường đi và loại thuộc tính được kiểm tra |
| Fix | Cơ chế phù hợp tại sink |
| Evidence | Test, code review và cấu hình analyzer |
| Verdict | True positive / false positive / needs investigation |

Không tự bịa rule ID, claim về thuật toán nội bộ của công cụ hoặc kết luận “scan không thấy nghĩa là không có lỗi”.

## 21. Những ngộ nhận phổ biến

1. **“HTTP parameter đã qua login thì trusted.”** Đăng nhập không làm chuỗi do client nhập tự an toàn cho SQL, file hay shell.
2. **“Tất cả dữ liệu từ HTTP đều tạo lỗ hổng.”** Cần có sink nguy hiểm và đường khả thi.
3. **“`trim()` hoặc `toLowerCase()` là sanitizer cho mọi sink.”** Đây là biến đổi dữ liệu, không phải cơ chế phòng mọi loại injection.
4. **“Đã có regex thì không cần prepared statement.”** SQL giá trị nên được bind qua API đúng.
5. **“`PreparedStatement` tự giải quyết authorization.”** Không: truy vấn vẫn cần chính sách quyền truy cập.
6. **“`ProcessBuilder` luôn chống mọi command injection.”** Nó có thể tránh shell interpretation khi dùng argv trực tiếp nhưng vẫn có argument injection và thao tác nguy hiểm.
7. **“`Path.normalize()` bảo đảm file thật nằm trong root.”** Symlink và race cần được xét.
8. **“URL hợp lệ theo regex nghĩa là có thể kết nối an toàn.”** SSRF liên quan đích mạng thực và chính sách egress.
9. **“Taint không truyền qua mutable object.”** Heap, alias và collection có thể truyền dữ liệu gián tiếp.
10. **“Một cảnh báo taint chắc chắn là exploit thành công.”** Finding là thông tin về đường dữ liệu theo mô hình, cần kiểm chứng.
11. **“Không có finding là đã kiểm tra mọi route, framework và thư viện.”** Scope/call graph có thể thiếu.
12. **“Một sanitizer cho HTML có thể dùng chung cho SQL.”** Sink-specific encoding và parameterization khác nhau.
13. **“Chỉ cần kiểm tra controller, không phải repository.”** Vấn đề thường xuất hiện ở cách dữ liệu được dùng tại sink.
14. **“Nếu báo cáo biến mất sau suppression thì mã được sửa.”** Suppression chỉ đổi việc báo cáo.
15. **“Công cụ nào cũng truy vết được HTTP qua mọi callback.”** Phạm vi phụ thuộc rule, phiên bản và framework model.

## 22. Câu hỏi tự kiểm tra cuối bài

1. Thế nào là source, propagation, sink trong một luồng HTTP → SQL?
2. Vì sao dữ liệu không tin cậy có thể nằm trong database, không chỉ trong request hiện tại?
3. `String.trim()` giải quyết được thuộc tính nào và không giải quyết thuộc tính nào?
4. Tại sao PreparedStatement với bind parameter khác việc ghép `name` vào query string?
5. Vì sao phải dùng allowlist cho tên bảng/cột SQL khi nghiệp vụ cho phép lựa chọn động?
6. Một lời gọi `sh -c` khác gì gọi ProcessBuilder với argv tách biệt?
7. Argument injection có thể tồn tại khi không dùng shell không? Cần làm gì để phòng?
8. Khi nhận tên file từ HTTP, tại sao chỉ `normalize()` vẫn chưa đủ?
9. Tại sao URL do client cung cấp có nguy cơ SSRF dù hoàn toàn hợp lệ về cú pháp?
10. Alias và heap effects khiến luồng taint qua `StringBuilder` khó phân tích hơn gán local thế nào?
11. Tại sao kiểm tra `input != null` không phải bằng chứng chống SQL injection?
12. Context sensitivity và method summary có thể giảm false positive ra sao?
13. Nếu Spring handler hoặc một JDBC overload không được mô hình hóa, điều gì có thể xảy ra?
14. Khi một finding có path condition `UNSAT`, bạn có thể kết luận gì và giới hạn mô hình nằm ở đâu?
15. Vì sao không thể suy ra an toàn chỉ từ việc tool không phát hiện cảnh báo?
16. Để tái lập một cảnh báo giữa IDE và CI, cần ghi các thông tin nào?
17. Nếu chính sách yêu cầu chỉ trả dữ liệu của người dùng hiện tại, biện pháp chống injection có tự chứng minh chính sách đó không?
18. Sau khi sửa một sink, test regression và báo cáo static analysis cần chứng minh điều gì?

**Ghi nhớ:** Khi phân tích **đường đi từ tham số HTTP đến truy vấn hoặc thao tác hệ thống**, hãy luôn xác định **nguồn không tin cậy, từng bước truyền dữ liệu, điều kiện đường đi và sink cụ thể**. Taint không tự biến mất qua phép gán, chuẩn hóa chuỗi hay object mutable. Cách phòng thủ phải phù hợp **ngữ nghĩa của sink**: bind giá trị SQL, tránh shell và kiểm soát CLI, dùng ID/allowlist và chính sách filesystem cho file, allowlist/egress control cho network URL. Static analyzer cung cấp bằng chứng hữu ích nhưng phụ thuộc model framework, thư viện, CFG, heap, scope và ngân sách; vì thế cần đối chiếu với test, review và cấu hình triển khai trước khi phân loại cảnh báo hoặc tuyên bố đã an toàn.
