# Kiểm tra đầu vào, làm sạch và mã hóa đầu ra theo ngữ cảnh

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học cách phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến quy tắc phát hiện lỗi và rủi ro bảo mật, đồng thời học cách đọc cảnh báo trong IDE, build và CI. Với những chương trình nhận dữ liệu bên ngoài, một câu hỏi xuyên suốt là: **dữ liệu đến từ nguồn không tin cậy có thể đi tới một thao tác nhạy cảm mà không được xử lý đúng cách hay không?**

Bài học thuộc chương **Dữ liệu không tin cậy** tập trung vào ba loại xử lý thường bị gọi chung, nhưng **không tương đương**:

1. **Kiểm tra đầu vào (input validation):** xác định dữ liệu có phù hợp kiểu, định dạng, kích thước và quy tắc nghiệp vụ không; từ chối hoặc xử lý rõ ràng khi không đạt.
2. **Làm sạch nội dung (sanitization):** chuyển đổi hoặc loại bỏ những cấu trúc bị cấm theo một **chính sách và ngữ cảnh cụ thể**, ví dụ chỉ cho phép một số thẻ HTML khi hiển thị rich text.
3. **Mã hóa đầu ra theo ngữ cảnh (context-specific output encoding):** biến dữ liệu thành dạng mà bộ phân tích cú pháp tại **đích sử dụng (sink)** hiểu như dữ liệu thay vì mã lệnh, ví dụ HTML text hoặc HTML attribute.

Nguyên tắc quan trọng: **không có một hàm “sanitize chung” khiến chuỗi an toàn cho mọi nơi**. Chuỗi an toàn để hiển thị trong đoạn văn HTML chưa chắc an toàn khi dùng làm URL, mã JavaScript, lệnh hệ điều hành hay truy vấn SQL.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **trust boundary**, **source**, **data-flow path**, **transform**, **sink** và ảnh hưởng của **taint analysis**.
2. Phân biệt validation, sanitization và output encoding theo mục đích, thời điểm và giới hạn bảo vệ.
3. Viết quy tắc validation Java theo allowlist cho một dữ liệu có hợp đồng rõ ràng, bao gồm độ dài, kiểu và điều kiện nghiệp vụ.
4. Chọn cách xử lý phù hợp cho **HTML text, HTML attribute, URL, SQL, JavaScript/DOM** và một số sink khác.
5. Nhận biết vì sao **PreparedStatement** phù hợp hơn việc ghép chuỗi và escaping thủ công trong SQL.
6. Hiểu tình huống rich HTML cần sanitizer chuyên dụng, nhưng plain text thường nên được **encode khi xuất** thay vì loại bỏ ký tự tùy tiện.
7. Đọc cảnh báo bảo mật từ công cụ phân tích Java: biết điều gì được chứng minh, đâu là khả năng false positive/false negative và khi nào thiếu mô hình thư viện.
8. Thiết kế ca test tốt và quy trình build/CI không dựa trên giả định “0 warning = an toàn”.

## 2. Dữ liệu không tin cậy và ranh giới tin cậy

Một giá trị **không tin cậy (untrusted)** là giá trị có nguồn gốc hoặc thuộc tính chưa được xác minh đầy đủ cho thao tác dự định. Nguồn này không chỉ là form người dùng:

| Nguồn (source) | Ví dụ Java | Nguy cơ khi sử dụng sai |
| --- | --- | --- |
| HTTP request | Query parameter, JSON body, header, cookie | SQL injection, XSS, SSRF, thao tác trái phép |
| Tệp tải lên | Tên tệp, MIME, nội dung, metadata | Path traversal, file overwrite, parser exploit |
| Database hoặc cache | Trường do người dùng đã lưu trước đó | **Stored XSS**, dữ liệu tồn tại lâu nhưng vẫn không tin cậy |
| Queue/event | Payload từ hệ thống khác | Injection, dữ liệu sai schema hoặc giả mạo |
| Environment/config | Biến môi trường, config do quy trình khác cung cấp | Lệnh hoặc URL đích bị thay đổi |
| SDK hoặc thư viện ngoài | Kết quả API, callback | Không biết chắc hợp đồng hoặc nguồn dữ liệu |
| Log/CLI arguments | Chuỗi do process khác gửi vào | Log forging, command injection |

**Không tin cậy không đồng nghĩa dữ liệu luôn độc hại.** Nó có nghĩa ta không thể mặc nhiên sử dụng dữ liệu ở một ngữ cảnh nhạy cảm mà chưa có bảo đảm cần thiết.

**Trust boundary** là nơi dữ liệu chuyển giữa hai miền có giả định tin cậy khác nhau, chẳng hạn từ HTTP request vào service hoặc từ service vào SQL query. Một trường đã lưu trong database **không trở thành đáng tin chỉ vì được đọc từ database** nếu nguồn ban đầu là người dùng.

### 2.1. Source → transform → sink

~~~mermaid
flowchart LR
    A["HTTP input / uploaded file<br/>Nguồn không tin cậy"] --> B["Parse và kiểm tra hợp đồng"]
    B --> C["Luồng dữ liệu qua Java service"]
    C --> D{"Sink cần dùng"}
    D --> E["HTML text / attribute:<br/>mã hóa theo ngữ cảnh"]
    D --> F["SQL value:<br/>tham số hóa PreparedStatement"]
    D --> G["Rich HTML:<br/>sanitize theo allowlist"]
    D --> H["File / URL / shell:<br/>kiểm tra và dùng API an toàn"]
~~~

*Sơ đồ là tư duy luồng dữ liệu tổng quát. Tùy sink, một ứng dụng có thể không cần bước sanitizer; và validation không thay cho kỹ thuật xử lý ở sink.*

Trong **taint analysis**, một số dữ liệu có nhãn `TAINTED` khi đi từ source; các phép gán và lời gọi có thể truyền nhãn tới sink. Khi một công cụ không thấy phép biến đổi bảo vệ thích hợp trên đường đi, nó có thể báo finding kiểu `source-to-sink`.

## 3. Validation, sanitization và encoding: so sánh trực diện

| Khía cạnh | Validation | Sanitization | Output encoding |
| --- | --- | --- | --- |
| Câu hỏi chính | Dữ liệu **có được chấp nhận** không? | Nội dung được phép giữ **cấu trúc nào**? | Dữ liệu phải được biểu diễn ra sao ở **đích cụ thể**? |
| Ví dụ | `userId` chỉ gồm chữ/số, độ dài 3–32 | Chỉ cho phép `p`, `strong`, `em` khi nhập rich HTML | Encode `<` thành `&lt;` khi đưa vào HTML text |
| Nếu thất bại | Từ chối/ghi lỗi có kiểm soát | Không bảo đảm an toàn ngoài chính sách sanitizer | Bộ phân tích cú pháp có thể hiểu dữ liệu thành markup/mã |
| Thời điểm | Khi nhập và tại ranh giới nghiệp vụ | Khi chấp nhận hoặc chuẩn hóa nội dung đặc biệt | **Gần sink** và đúng ngữ cảnh |
| Có thay cho kỹ thuật sink-safe không? | **Không** | **Không**, trừ trường hợp đã chứng minh hợp đồng rất cụ thể | Không thay cho tham số SQL, phân quyền, xác minh URL... |

Ví dụ, validation cho phép họ tên có dấu nháy đơn `O'Connor` là hợp lý. Việc cấm dấu nháy để “tránh SQL injection” vừa sai mục tiêu nghiệp vụ vừa không phải biện pháp SQL đúng. Cách đúng là **tham số hóa SQL**, không làm hỏng dữ liệu đầu vào.

### 3.1. Không dùng một cờ CLEAN toàn cục

Một giá trị có thể “hợp lệ để làm display name” nhưng chưa an toàn để dùng làm HTML attribute, câu SQL, tên file hoặc đường dẫn URL. Do đó, trong phân tích taint:

~~~text
VALID_USER_ID  ≠  HTML_ENCODED  ≠  SQL_PARAMETERIZED
HTML_SANITIZED ≠  SAFE_JS       ≠  SAFE_URL
~~~

Một rule bảo mật chính xác thường cần lưu loại taint/sanitizer **theo ngữ cảnh**. Nếu gặp hàm tên `sanitize()` mà không biết implementation, analyzer không nên tự coi kết quả là an toàn cho mọi sink.

## 4. Thiết kế kiểm tra đầu vào theo hợp đồng

Một quy trình validation tốt bắt đầu từ **ý nghĩa của trường dữ liệu**, không phải từ danh sách ký tự “nguy hiểm”.

### 4.1. Trường có định dạng rõ: allowlist

Giả sử ứng dụng quy định mã người dùng chỉ gồm chữ ASCII, số và dấu gạch dưới, độ dài 3–32:

~~~java
import java.util.Objects;
import java.util.regex.Pattern;

final class UserIdRules {
    private static final Pattern USER_ID =
            Pattern.compile("[A-Za-z0-9_]{3,32}");

    static String validateUserId(String candidate) {
        Objects.requireNonNull(candidate, "candidate");

        if (!USER_ID.matcher(candidate).matches()) {
            throw new IllegalArgumentException("Invalid user ID");
        }

        return candidate;
    }
}
~~~

Đoạn mã nêu một **hợp đồng cụ thể**, không phải quy tắc đúng cho mọi tên người dùng. `Pattern.matcher(...).matches()` yêu cầu toàn bộ chuỗi khớp mẫu; cách viết theo allowlist dễ review hơn danh sách chặn vài chuỗi tấn công đã biết.

Nếu ứng dụng cho phép tên người dùng quốc tế, ví dụ tên có dấu, biểu thức trên **không đủ về chức năng**. Khi đó cần quy tắc Unicode, độ dài, chuẩn hóa và nghiệp vụ tương ứng, thay vì mở rộng ngẫu nhiên một regex chặn ký tự.

### 4.2. Kiểm tra kiểu và cận số

~~~java
static int parsePageSize(String text) {
    final int value;

    try {
        value = Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException("Invalid page size", ex);
    }

    if (value < 1 || value > 100) {
        throw new IllegalArgumentException("Page size out of range");
    }

    return value;
}
~~~

Ở đây hợp đồng gồm:

- Cú pháp phải parse được thành số nguyên `int`.
- Giá trị phải trong đoạn `[1, 100]`.
- Đầu vào ngoài phạm vi bị **từ chối**, không âm thầm chuyển thành giá trị khác trừ khi nghiệp vụ quy định rõ.

Một số hệ thống cần giới hạn cả **độ dài byte, số code point hoặc kích thước payload**, không chỉ số ký tự, để tránh tiêu tốn tài nguyên. Không được xem validation hình thức là đủ để chống DoS.

### 4.3. Kiểm tra cú pháp không thay thế phân quyền

~~~java
static boolean looksLikeAccountId(String accountId) {
    return accountId != null
            && accountId.matches("[A-Za-z0-9-]{8,40}");
}
~~~

Kể cả khi `accountId` hợp lệ theo regex, người dùng hiện tại **không mặc nhiên có quyền** đọc/sửa tài khoản ấy. Cần kiểm tra **authorization** theo tài khoản, vai trò, tenant và đối tượng thực được truy cập.

### 4.4. Tránh sửa âm thầm dữ liệu mà người dùng không yêu cầu

Các thao tác như `trim()`, đổi chữ hoa/thường, bỏ dấu, đổi ký tự tương đương hoặc chuẩn hóa Unicode có thể làm thay đổi định danh. Chỉ chuẩn hóa theo **quy tắc nghiệp vụ đã xác định**; ghi rõ việc so sánh được làm trước hay sau chuẩn hóa và bảo đảm nhất quán với lưu trữ.

## 5. Canonicalization và thứ tự xử lý

**Canonicalization/normalization** là đưa dữ liệu về dạng biểu diễn chuẩn được ứng dụng quy định. Nó không tự động là sanitization hay output encoding.

Ví dụ, một hệ thống cho phép ký tự Unicode có thể chọn chuẩn hóa NFC:

~~~java
import java.text.Normalizer;

static String normalizeDisplayName(String input) {
    if (input == null) {
        throw new IllegalArgumentException("Name required");
    }

    String normalized = Normalizer.normalize(input, Normalizer.Form.NFC);
    if (normalized.isEmpty() || normalized.codePointCount(0, normalized.length()) > 80) {
        throw new IllegalArgumentException("Invalid display name length");
    }
    return normalized;
}
~~~

Điều này **không khiến tên an toàn để chèn raw vào HTML hoặc SQL**. NFC chỉ giải quyết một lớp tương đương biểu diễn; chưa kiểm tra mọi ký tự điều khiển, chính sách tên hoặc đích xuất.

### 5.1. Không decode/encode nhiều lần vô ý

Một chuỗi từ HTTP có thể đã được framework decode một lần. Nếu tầng nghiệp vụ tự decode thêm, các ký tự đã được encode có thể hiện ra sau validation, tạo **lỗi không nhất quán giữa các tầng**.

Nguyên tắc:

1. Xác định rõ **ai chịu trách nhiệm parse/decode** tại ranh giới đầu vào.
2. Đưa dữ liệu về dạng canonical theo **quy tắc được định nghĩa**, có giới hạn kích thước.
3. Validation trên **dạng sẽ được dùng cho quyết định nghiệp vụ**.
4. Khi xuất, áp dụng **API an toàn hoặc output encoding phù hợp sink**.
5. Tránh các bước encode/decode chồng chéo làm bộ phân tích cú pháp ở cuối hiểu khác với tầng validation.

Không có thứ tự normalize/decode duy nhất đúng cho mọi giao thức; phải xét đúng cách framework và sink xử lý dữ liệu.

## 6. Output encoding theo ngữ cảnh HTML

**Cross-site scripting (XSS)** xảy ra khi dữ liệu không đáng tin được đưa vào trang dưới dạng trình duyệt có thể diễn giải thành mã hay cấu trúc có tác dụng không mong muốn.

Đặc biệt, **HTML không phải một ngữ cảnh đồng nhất**. Text node, attribute, URL trong attribute, JavaScript, CSS và template có quy tắc parsing khác nhau.

| Vị trí đầu ra | Ví dụ | Hướng an toàn ưu tiên |
| --- | --- | --- |
| HTML text | `<p>USER</p>` | Encode HTML text hoặc DOM `textContent` |
| HTML attribute được trích dẫn | `<input value="USER">` | Encode HTML attribute; tên attribute cố định |
| URL component trong `href` | `/search?q=USER` | Encode query component, kiểm soát scheme/host, rồi encode attribute |
| JavaScript dữ liệu trong trang | `<script>... USER ...</script>` | Tránh nhúng; truyền qua JSON được serialize an toàn hoặc data attribute |
| JavaScript DOM text | `element.textContent = USER` | Dùng API text node; tránh `innerHTML` |
| CSS/style | `style="...USER..."` | Tránh CSS tùy ý; dùng value allowlist và API tương ứng |
| Nội dung rich HTML | Comment có định dạng | Sanitizer HTML theo allowlist rõ ràng trước khi render tại vị trí cho phép |

**HTML text encoding không có nghĩa an toàn trong JavaScript string hay URL.** Kỹ thuật mã hóa cần khớp **ngữ cảnh parser cuối cùng**.

### 6.1. Ví dụ Java với OWASP Java Encoder

Đoạn dưới minh họa API của thư viện **OWASP Java Encoder**, với điều kiện dependency được khai báo phù hợp trong dự án:

~~~java
import org.owasp.encoder.Encode;

static String renderText(String userText) {
    return "<p>" + Encode.forHtml(userText) + "</p>";
}

static String renderAttribute(String userValue) {
    return "<input value=\"" +
            Encode.forHtmlAttribute(userValue) +
            "\">";
}
~~~

- `Encode.forHtml` phù hợp khi đưa **plain text** vào **HTML text context**.
- `Encode.forHtmlAttribute` phù hợp khi đưa dữ liệu vào **giá trị attribute HTML** ở vị trí thích hợp, với **tên attribute cố định** và dấu nháy rõ ràng.
- Hai hàm **không** là sanitizer chung cho toàn bộ HTML/JS/CSS.
- Không được xây tag name, attribute name hoặc handler `onerror`/`onclick` tùy ý từ đầu vào dù đã encode giá trị.

Ví dụ minh họa không kèm phần ghi response servlet để tập trung vào ngữ nghĩa encoder. Trong sản phẩm, dùng template engine có **auto-escaping đúng ngữ cảnh** thường dễ quản lý hơn việc nối chuỗi HTML thủ công.

### 6.2. Tại sao output encoding đặt gần sink?

Một tên hiển thị cần được lưu dưới dạng dữ liệu có ý nghĩa, không nên mặc định lưu `&lt;` thay cho ký tự `<` ở mọi nơi:

~~~text
Dữ liệu gốc:       <Mai & An>
Lưu trữ:          <Mai & An>          (nếu hợp đồng cho phép)
Xuất HTML text:   &lt;Mai &amp; An&gt;
Xuất JSON:        serialize theo quy tắc JSON
Xuất SQL value:   đặt vào tham số PreparedStatement
~~~

Nếu lưu text đã HTML-encode rồi hiển thị ở nhiều nơi, dễ gặp **double encoding** hoặc dùng sai ngữ cảnh. Việc encode gần sink giúp code biết chính xác parser nào sẽ đọc dữ liệu tiếp theo.

## 7. HTML text, DOM API và ngữ cảnh script

Ở frontend, một ví dụ khác biệt rõ:

~~~javascript
const userInput = new URLSearchParams(window.location.search).get("name") ?? "";
const target = document.getElementById("greeting");

// Phù hợp nếu mục tiêu chỉ hiển thị plain text:
target.textContent = userInput;

// Nguy hiểm nếu dữ liệu không tin cậy được hiểu là markup:
// target.innerHTML = userInput;
~~~

`textContent` tạo nội dung văn bản, không yêu cầu tự escape HTML rồi lại gán một lần nữa. `innerHTML` khiến chuỗi được diễn giải thành HTML; mã độc có thể tận dụng các cấu trúc HTML/event handler nếu thiếu sanitizer thích hợp.

### 7.1. Đừng nhúng đầu vào trực tiếp vào JavaScript code

Ví dụ ý tưởng sau là nguy hiểm:

~~~html
<script>
    const message = "USER_INPUT_INSERTED_RAW_HERE";
</script>
~~~

Nếu dữ liệu có dấu nháy, ký tự điều khiển hoặc chuỗi đóng thẻ script, việc encode đơn giản theo HTML text **không bảo đảm** an toàn trong toàn bộ ngữ cảnh.

Giải pháp thường an toàn và dễ review hơn:

- Đặt dữ liệu vào phần DOM dưới dạng text hoặc attribute đã encode đúng.
- Đọc bằng `textContent` hoặc `dataset` rồi sử dụng như dữ liệu.
- Truyền dữ liệu bằng JSON response với `Content-Type` thích hợp và parse như JSON, không dùng `eval`.
- Nếu bắt buộc serialize dữ liệu vào HTML script, dùng cơ chế serialize/escape được xác nhận **an toàn cho ngữ cảnh nhúng script của template/framework**, gồm xử lý chuỗi đóng thẻ, không tự ghép chuỗi.

**Content Security Policy (CSP)** là lớp phòng vệ bổ sung, **không thay thế** việc tạo HTML/JS an toàn.

## 8. URL: encode component không giống xác minh destination

Giả sử cần tạo URL tìm kiếm với giá trị người dùng:

~~~java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

static String searchUrl(String query) {
    return "/search?q=" +
            URLEncoder.encode(query, StandardCharsets.UTF_8);
}
~~~

`URLEncoder` phù hợp cho dạng **form/query parameter encoding** trong ví dụ này; nó **không** được dùng để kiểm chứng URL đầy đủ hay thay thế cơ chế xử lý từng thành phần đường dẫn. Với URL được nhúng trong HTML attribute `href`, còn phải xuất HTML attribute đúng cách, ví dụ `Encode.forHtmlAttribute(safeUrl)` trong template phù hợp.

### 8.1. Chặn `javascript:` và các scheme không mong muốn

Nếu đầu vào được dùng làm **địa chỉ liên kết đầy đủ**, không đủ chỉ HTML-encode:

~~~html
<a href="UNTRUSTED_URL">Open</a>
~~~

Một URL có scheme không được phép có thể nguy hiểm dù các ký tự đã được HTML-encode. Cần chính sách riêng:

- Chỉ chấp nhận scheme cần thiết, ví dụ `https` và có thể `http` theo nghiệp vụ.
- Kiểm tra host/port/destination theo allowlist nếu chức năng yêu cầu.
- Tránh cho phép người dùng tự quyết định URL redirect hoặc tài nguyên nội bộ tùy ý.
- Khi render HTML, encode giá trị attribute **sau khi** đã kiểm tra URL.

### 8.2. SSRF không giải quyết bằng HTML encoding

Nếu backend dùng URL do người dùng cung cấp để gọi HTTP, nguy cơ là **server-side request forgery (SSRF)**. Cần giới hạn đích truy cập, xử lý DNS/IP nội bộ và redirect, kiểm soát giao thức/port, chính sách network egress và bảo vệ trước các tình huống đổi đích giữa kiểm tra và kết nối.

Một regex “URL bắt đầu bằng https://” **không đủ chứng minh đích an toàn**. HTML/URL encoding là quy tắc parsing, không phải phân quyền cho việc máy chủ kết nối tới địa chỉ đó.

## 9. SQL: dùng tham số hóa thay vì escaping thủ công

Đầu vào được dùng như **giá trị** trong SQL nên đi qua giao diện có khả năng tách tham số khỏi cú pháp truy vấn.

### 9.1. Ví dụ không an toàn

~~~java
static void findUser(
        java.sql.Statement statement,
        String name) throws java.sql.SQLException {

    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    try (java.sql.ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            // ...
        }
    }
}
~~~

Ở đây `name` có thể làm thay đổi **cú pháp SQL** vì được ghép trực tiếp vào câu lệnh. Validation tối thiểu và hàm `replace("'", "''")` không phải phương án tổng quát đáng tin cho mọi database, chế độ escaping và loại truy vấn.

### 9.2. Ví dụ an toàn cho tham số giá trị

~~~java
static void findUserSafely(
        java.sql.Connection connection,
        String name) throws java.sql.SQLException {

    final String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, name);

        try (java.sql.ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                // ...
            }
        }
    }
}
~~~

Với giá trị `name`, `PreparedStatement` tách dữ liệu khỏi cú pháp SQL theo cơ chế driver/database. Điều đó **không** tự thay thế validation độ dài, điều kiện nghiệp vụ hay authorization.

**Quan trọng:** Tham số `?` được dùng cho **giá trị**, không phải trực tiếp cho tên bảng, tên cột hoặc thứ tự `ORDER BY` được ghép động. Với identifier/keyword động, hãy dùng **allowlist ánh xạ từ lựa chọn hợp lệ sang hằng SQL đã định nghĩa trong code**.

~~~java
static String orderByColumn(String requested) {
    return switch (requested) {
        case "name" -> "name";
        case "created" -> "created_at";
        default -> throw new IllegalArgumentException("Invalid sort field");
    };
}
~~~

Đoạn minh họa dùng switch expression có trên các phiên bản Java hỗ trợ cú pháp đó. Khi build với JDK cũ, chuyển thành `switch` statement tương ứng. Giá trị trả về là **hằng SQL được chọn theo allowlist**, không phải chuỗi đầu vào được nối trực tiếp.

## 10. Khi nào cần sanitization: rich HTML có cấu trúc

Nếu người dùng chỉ nhập **plain text**, tốt nhất giữ dữ liệu dưới dạng text rồi **encode tại HTML sink**. Nhưng nếu ứng dụng cố ý cho người dùng nhập rich text, chẳng hạn:

~~~html
<p>Xin chào <strong>mọi người</strong></p>
~~~

thì encode toàn bộ thành text sẽ làm mất khả năng hiển thị định dạng. Bài toán lúc này là **chọn những cấu trúc HTML nào được phép giữ**, ví dụ `p`, `em`, `strong`, liên kết hợp lệ; đồng thời loại các attribute, event handler, scheme và thẻ không thuộc chính sách.

### 10.1. Ví dụ Java với một HTML sanitizer chuyên dụng

Ví dụ sử dụng thư viện **jsoup**, khi dependency và policy tương ứng đã được chọn:

~~~java
import org.jsoup.Jsoup;
import org.jsoup.safety.Safelist;

static String sanitizeRichHtml(String untrustedHtml) {
    return Jsoup.clean(untrustedHtml, Safelist.basic());
}
~~~

- `Safelist.basic()` là **một chính sách định sẵn**, không phải cam kết bảo đảm cho mọi trường hợp hoặc mọi chính sách sản phẩm.
- Kết quả đã làm sạch dành cho **ngữ cảnh hiển thị HTML body nơi ứng dụng chấp nhận rich HTML**. Không dùng kết quả đó như JavaScript code, SQL, shell hoặc attribute tùy ý.
- Cần cấu hình và kiểm tra chính sách thẻ/attribute/URL scheme cụ thể của ứng dụng; xử lý link, nội dung nhúng và hành vi parser theo phiên bản thư viện.
- Nếu nội dung sau sanitizer được đưa qua một hệ thống khác, phải xem **parser cuối cùng** có cùng giả định không.

### 10.2. Các sai lầm thường gặp

- Dùng regex đơn giản để “xóa `<script>`” rồi coi HTML an toàn.
- Chỉ chặn một số chuỗi như `onerror`, `javascript:` hoặc `<iframe>` mà bỏ qua biến thể cú pháp.
- Cho phép rich HTML rồi nhúng kết quả vào **JavaScript string**.
- Tự đặt nhãn `CLEAN` cho tất cả kết quả của một hàm có tên `sanitize` mà không biết chính sách.
- Dùng sanitizer HTML để “làm sạch” SQL hoặc câu lệnh shell.

Sanitization là **chính sách định dạng**, không thay cho cơ chế bảo mật của những sink khác.

## 11. Đường dẫn tệp: validation, chuẩn hóa và ranh giới filesystem

Một đầu vào như tên file hoặc đường dẫn từ upload có thể dẫn tới **path traversal** nếu được ghép trực tiếp vào đường dẫn ứng dụng:

~~~java
// Không an toàn nếu fileName được lấy từ nguồn không tin cậy:
java.nio.file.Path path = uploadRoot.resolve(fileName);
~~~

Các chuỗi có thành phần `..` có thể hướng việc đọc/ghi ra ngoài thư mục mong muốn. Khi thiết kế, cách giảm rủi ro mạnh là **không chấp nhận đường dẫn tùy ý**, mà dùng **ID do hệ thống cấp** rồi tra cứu trong ánh xạ được kiểm soát.

### 11.1. Ví dụ kiểm tra từ vựng path sau resolve

~~~java
import java.nio.file.Path;

static Path resolveUnderRoot(Path root, String name) {
    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("Missing file name");
    }

    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path candidate = normalizedRoot.resolve(name).normalize();

    if (!candidate.startsWith(normalizedRoot)) {
        throw new SecurityException("Path escapes root");
    }

    return candidate;
}
~~~

Đây là **phòng vệ cấp đường dẫn từ vựng (lexical)**, **chưa đủ bảo đảm an toàn filesystem hoàn chỉnh**:

- Symlink/junction có thể trỏ ra ngoài root dù đường dẫn ký tự nằm trong root.
- Môi trường có thể thay đổi giữa bước kiểm tra và bước mở file (TOCTOU).
- Quy tắc phân tách đường dẫn và đặc tính filesystem khác nhau theo OS.
- Ghi file upload còn cần kiểm tra kích thước, loại nội dung, quyền truy cập, tên đích và chính sách ghi đè.

Để kiểm soát chắc chắn, nên tránh cho phép tên tệp do người dùng quyết định, kết hợp cơ chế mở file an toàn theo thư mục và chính sách symlink của hệ điều hành. `Path.normalize()` **không phải sanitizer phổ quát cho path traversal**.

## 12. Shell, log và những sink khác

### 12.1. Shell command injection

Không được lấy input rồi ghép thành một câu lệnh đi qua shell:

~~~java
// Ví dụ nguy hiểm nếu câu lệnh do shell diễn giải:
String command = "grep " + userPattern + " " + fileName;
~~~

Cách ưu tiên là **không đi qua shell** nếu không cần: dùng Java API trực tiếp hoặc gọi executable bằng danh sách đối số tách biệt qua `ProcessBuilder`:

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "grep", "--", userPattern, trustedFile.toString());
Process process = builder.start();
~~~

Ví dụ chỉ minh họa **tách đối số** và cách dùng `--` ở những executable hỗ trợ ký hiệu kết thúc tùy chọn. Phải xác minh option semantics của chương trình đích; một số công cụ vẫn có thể diễn giải đối số như option hoặc đường dẫn theo cách nguy hiểm. Không dùng executable tùy ý, không cho người dùng chọn đường dẫn chương trình chạy và không coi `ProcessBuilder` tự động an toàn trước mọi dạng **argument injection**.

### 12.2. Log forging

Dữ liệu đưa vào log có thể chứa dấu xuống dòng hoặc ký tự điều khiển, khiến sự kiện hiển thị thành nhiều dòng giả.

Cần:

- Dùng structured logging phù hợp.
- Giới hạn kích thước, loại bỏ hoặc mã hóa ký tự điều khiển theo định dạng log.
- Giữ dữ liệu nhạy cảm khỏi log, tránh rò rỉ token/password.
- Không tự coi parameterized logging là cơ chế loại mọi log forging; nó chủ yếu giúp cấu trúc lời gọi và định dạng thông điệp.

### 12.3. HTTP header, LDAP, template và serialization

Mỗi sink cần quy tắc riêng. Ví dụ:

- HTTP header cần validation theo API và giao thức; tránh CRLF injection.
- LDAP filter nên dùng API hoặc escaping chuyên biệt cho **filter syntax**, không dùng HTML encoding.
- Template engine cần auto-escaping phù hợp vị trí, không dùng tính năng xuất HTML raw cho dữ liệu chưa được xử lý.
- Deserialization dữ liệu không tin cậy cần parser an toàn, ràng buộc kiểu/giới hạn và hạn chế gadget; một chuỗi đã HTML-encode không giúp parser object an toàn.

## 13. Taint analysis nhìn ba lớp bảo vệ như thế nào?

Một engine phân tích taint có thể mô hình hóa:

~~~text
SOURCE  -> ASSIGN/CALL -> TRANSFORM -> SINK
~~~

Với input HTTP chảy tới `Statement.executeQuery`:

- **Source:** giá trị HTTP.
- **Propagation:** gán, nối chuỗi, truyền qua phương thức, return, heap/field.
- **Sanitizer/barrier:** API được mô hình chính xác cho **ngữ cảnh SQL**, ví dụ tham số hóa giá trị qua PreparedStatement.
- **Sink:** lệnh thực thi một câu truy vấn SQL không tham số hóa.

Với input HTTP chảy tới HTML response:

- **Sink:** HTML text hoặc HTML attribute.
- **Transform thích hợp:** HTML text/attribute encoding tương ứng, hoặc dùng API DOM/template escape đúng.
- **Không thể thay thế:** chỉ kiểm tra `input.length() <= 100` không bảo đảm khỏi XSS.

### 13.1. Phân biệt flow-sensitive và interprocedural taint

~~~java
String html = requestValue;        // Có thể TAINTED
html = "Welcome";                  // Ghi đè bằng hằng
renderHtmlText(html);              // Không còn phụ thuộc requestValue
~~~

Một phân tích **flow-sensitive** có thể nhận ra `requestValue` đã bị ghi đè trước khi sink. Ngược lại:

~~~java
String html = normalizeFromVendor(requestValue);
renderHtmlText(html);
~~~

nếu không có implementation hoặc summary của `normalizeFromVendor`, công cụ nên giữ khả năng dữ liệu vẫn chảy qua return, thay vì mặc nhiên gắn nhãn safe.

### 13.2. Mô hình thư viện và trust boundary

Trong Java, bộ phân tích có thể mất dấu dữ liệu khi chảy qua:

- SDK hoặc JAR chưa được quét bytecode.
- Reflection, proxy và dynamic dispatch.
- Native/JNI hoặc RPC.
- Callback và tác dụng phụ heap.
- Framework xử lý binding, mapping hoặc serialization.

Một rule có thể sinh **false negative** nếu thiếu propagation model; hoặc **false positive** nếu giả định mọi call unknown đều giữ taint dù code thật loại bỏ dữ liệu hoàn toàn. Vì thế, nên tách **bằng chứng thực thi**, **khả năng theo mô hình** và **phần chưa quan sát được**.

### 13.3. Các trạng thái trừu tượng không phải nhãn an toàn chung

~~~text
VALUE_VALIDATED_FOR_ACCOUNT_ID
HTML_TEXT_ENCODED
HTML_ATTRIBUTE_ENCODED
SQL_VALUE_BOUND
RICH_HTML_SANITIZED_FOR_POLICY_X
UNKNOWN
~~~

Các nhãn trên là **ký hiệu minh họa**, không phải tên trạng thái chuẩn của một scanner. Công cụ cần biết trạng thái nào thực sự là **barrier** cho sink nào.

## 14. Phân tích cảnh báo thực tế trong IDE, build và CI

Giả sử báo cáo:

~~~text
Rule: possible-cross-site-scripting
Source: request.getParameter("name")
Flow: controller -> service -> template model
Sink: HTML response
Sanitizer: not recognized
Analysis: completed for web module
~~~

Không nên phản ứng bằng cách đổi tên hàm thành `sanitizeInput` hoặc thêm lệnh `replace("<", "")`. Quy trình review đúng hơn:

1. **Kiểm tra source:** dữ liệu thực đến từ request hay được gán bằng hằng trước sink?
2. **Xác định sink cụ thể:** HTML text, attribute, JavaScript, URL hay rich HTML? Chúng cần xử lý khác nhau.
3. **Truy vết luồng:** có gán lại, branch guard, method call hoặc field/heap khiến dữ liệu thay đổi không?
4. **Kiểm tra encoding:** template engine có auto-escape ở đúng ngữ cảnh không? Hàm encode có bị double-encode hoặc dùng sai vị trí không?
5. **Kiểm tra model:** scanner có nhận diện framework, thư viện encoder và external summary đang dùng không?
6. **Xác minh khả thi:** có thể dựng một đầu vào kiểm thử vô hại làm dữ liệu được parse thành markup tại vị trí sink không?
7. **Sửa đúng gốc:** ưu tiên API an toàn ở sink; bổ sung validation theo hợp đồng nghiệp vụ; chỉ dùng sanitizer cho nội dung cần giữ cấu trúc.
8. **Kiểm tra CI:** đúng commit, đầy đủ classpath, các rule đã bật, nguồn được quét, status hoàn tất, suppression/baseline và model version.

### 14.1. False positive

Ví dụ: template đã escape text bằng cơ chế đúng, nhưng analyzer không có model cho template engine và vẫn báo taint tới sink. Cần ghi rõ bằng chứng framework/phiên bản và ngữ cảnh render; có thể cải thiện summary hoặc suppression có phạm vi, **không tắt rule XSS toàn dự án**.

### 14.2. False negative

Ví dụ: người viết model ghi một hàm định dạng chuỗi là “sanitizer chung”, làm công cụ ngừng theo dõi taint; dữ liệu vẫn bị ghép vào SQL. Scanner báo 0 finding nhưng lỗi thực vẫn tồn tại.

Một nguyên nhân khác là việc quét bỏ sót module, bytecode dependency, callback hoặc đường exception. **0 warning không đủ chứng minh không có injection**.

## 15. Thiết kế kiểm thử cho các lớp xử lý

Kiểm thử nên xác nhận **thuộc tính bảo vệ**, không chỉ tìm một số từ khóa tấn công.

| Khu vực | Ca kiểm thử | Điều mong đợi |
| --- | --- | --- |
| Validation user ID | `abc_1`, khoảng trắng, chuỗi quá dài, Unicode ngoài hợp đồng | Chấp nhận/từ chối đúng đặc tả |
| HTML text | `<b>test</b>`, `&`, dấu nháy | Render thành text, không tạo node HTML mới |
| HTML attribute | Dấu nháy kép/đơn, ký tự đặc biệt | Không phá ranh giới attribute được trích dẫn |
| Rich HTML | Thẻ được phép và thẻ/script/handler bị cấm | Chỉ giữ cấu trúc đúng allowlist |
| SQL | Tên có dấu nháy đơn, payload có toán tử SQL | Được truyền như **giá trị tham số**, không đổi cú pháp truy vấn |
| URL | Query có khoảng trắng, `&`, scheme không được phép | Encode component đúng, từ chối đích không được phép |
| Path | `..`, đường tuyệt đối, symlink, tên tệp dài | Không cho vượt ranh giới lưu trữ và chính sách filename |
| Log | Chuỗi có CR/LF và ký tự điều khiển | Không làm giả sự kiện/log structure |
| Taint model | Dữ liệu đi qua thư viện opaque | Finding được giữ hoặc báo chưa có mô hình |

### 15.1. Tái hiện XSS bằng phép kiểm tra DOM an toàn

Để kiểm tra output encoding, không cần chạy mã tấn công thật. Dùng một payload test như `<b>hello</b>` và xác nhận:

- Ở vị trí chỉ nhận plain text, DOM chứa **text** `<b>hello</b>`, không có phần tử `b` mới.
- Ở vị trí rich text được phép, thẻ `b` chỉ được giữ nếu policy có cho phép.
- Các attribute/script không được phép không xuất hiện trong cây DOM sau sanitizer.

Test nên chạy trong môi trường kiểm thử cô lập và có assertions về **DOM tạo ra**, tránh chỉ so sánh chuỗi thô vì các parser có thể chuẩn hóa khác nhau.

### 15.2. Không chỉ kiểm thử payload nổi tiếng

Test tập trung vào những nhầm lẫn parser:

- Tài liệu HTML và DOM xử lý entity/encoding khác nhau.
- Unicode normalization và chuỗi có ký tự tương đương.
- Dấu nháy và thành phần URL sau decode.
- Thư viện sanitizer/encoder cập nhật phiên bản.
- Dữ liệu đi qua nhiều lớp encode/decode.
- Tham số là `null`, rỗng, quá dài hoặc bất thường theo hợp đồng.

Kết hợp unit tests, property-based tests nếu phù hợp, scanner và review theo **ngữ cảnh sink**, không chỉ danh sách một vài chuỗi độc hại.

## 16. Checklist thiết kế và review Java

1. **Mỗi input** có hợp đồng kiểu, kích thước, định dạng, ràng buộc nghiệp vụ và quyền truy cập rõ ràng chưa?
2. **Trust boundary** nào đưa dữ liệu vào? Dữ liệu lấy từ database/cache có thể chứa nội dung người dùng không?
3. Input có bị **decode/normalize nhiều lần** hoặc so sánh hai dạng khác nhau không?
4. Output đang đi vào **parser nào**: HTML, attribute, URL, SQL, JS, shell, path hay log?
5. Có dùng **API tách dữ liệu khỏi cú pháp** khi có thể, thay vì chuỗi ghép thủ công không?
6. Nếu cần rich HTML, sanitizer có **allowlist và policy rõ ràng** không?
7. Nếu có hàm đặt tên `sanitize` hoặc `escape`, bằng chứng nào cho biết nó an toàn **đúng sink**?
8. Có **nullness, alias, method summary và taint propagation** xuyên các thư viện liên quan không?
9. Kiểm thử có xác nhận hành vi **sau parser cuối**, bao gồm case biên, không chỉ so sánh chuỗi trước encode không?
10. CI có quét đầy đủ module, đúng dependency, đủ model và không bị timeout/skip không?

Một cảnh báo “possible injection” cần được phân tích theo **đường dữ liệu và ngữ cảnh sử dụng**. “Đã validation rồi” chỉ đủ khi chính validation đó **chứng minh điều kiện cần cho sink**; trong đa số trường hợp, vẫn cần API hoặc encoder của sink.

## 17. Bài tập thực hành có đáp án

### Bài A — Phân biệt ba thao tác

Một endpoint nhận `displayName = "An & Bình"` rồi hiển thị trong một thẻ `<p>`.

**Câu hỏi:** Validation và HTML encoding giải quyết hai vấn đề khác nhau như thế nào? Có nên lưu `An &amp; Bình` vào database không?

**Đáp án:** Validation quyết định tên có đáp ứng quy tắc sản phẩm (độ dài, ký tự) hay không. HTML encoding đảm bảo ký tự `&` được diễn giải như **văn bản** khi xuất vào HTML text. Không cần lưu dữ liệu HTML-encoded làm dạng lưu trữ chung; nên giữ dạng chuẩn nghiệp vụ và encode tại sink.

### Bài B — SQL injection và tên có dấu nháy

~~~java
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
~~~

**Câu hỏi:** Cấm tất cả dấu nháy đơn ở input có phải giải pháp SQL injection phù hợp không? Viết cách làm tốt hơn.

**Đáp án:** Không. Dấu nháy đơn là ký tự hợp lệ trong nhiều tên. Hãy dùng `PreparedStatement` với `WHERE name = ?` và `setString(1, name)`. Vẫn validation hợp đồng tên và authorization riêng khi cần.

### Bài C — HTML text hay HTML attribute?

Dữ liệu `userInput` được dùng ở hai nơi:

~~~html
<p>USER_INPUT</p>
<input value="USER_INPUT">
~~~

**Câu hỏi:** Có nên dùng cùng một encoder cho cả hai vị trí không?

**Đáp án:** Không nên giả định như vậy. Text HTML và giá trị attribute HTML là các ngữ cảnh khác nhau; dùng encoder tương ứng (ví dụ `Encode.forHtml` và `Encode.forHtmlAttribute`), giữ tên attribute cố định và bao giá trị attribute trong dấu nháy.

### Bài D — Cần sanitizer khi nào?

Một trang chỉ hiển thị bình luận như **plain text**. Một trang khác cho phép người dùng dùng `strong` và `em`.

**Đáp án:** Trang plain text nên dùng text node hoặc HTML output encoding. Trang cho phép rich text cần **HTML sanitizer theo allowlist** để giữ một tập cấu trúc HTML cho phép. Sanitizer của rich HTML không tự an toàn để nhúng vào script/SQL.

### Bài E — Validation và SSRF

Một chức năng lấy URL do người dùng nhập và gọi HTTP từ server. Developer kiểm tra URL bắt đầu bằng `https://`.

**Câu hỏi:** Đã đủ an toàn chưa?

**Đáp án:** Chưa. Cần chính sách host/port, xử lý DNS/IP nội bộ, redirect và quyền truy cập mạng. Scheme hợp lệ không đồng nghĩa đích an toàn. Encode URL component không thay cơ chế kiểm soát địa chỉ outbound.

### Bài F — Dữ liệu đã qua formatter

~~~java
String text = vendorFormatter.format(requestValue);
renderHtml(text);
~~~

**Câu hỏi:** Công cụ taint có thể đánh dấu `format()` là sanitizer chung chỉ vì tên của nó không?

**Đáp án:** Không. Phải biết hợp đồng và implementation, parser của `renderHtml` và ngữ cảnh cụ thể. Nếu chưa biết, giữ khả năng taint truyền qua return hoặc đánh dấu thiếu mô hình.

### Bài G — Path traversal

~~~java
Path file = root.resolve(userSuppliedName).normalize();
~~~

**Câu hỏi:** `normalize()` đã ngăn mọi truy cập ngoài root chưa?

**Đáp án:** Chưa. Còn phải kiểm tra quan hệ với root, kiểm soát symlink và race, quyền truy cập và tên file. Giải pháp mạnh thường là **mapping ID → tên tệp do server tạo**, không chấp nhận đường dẫn tùy ý.

### Bài H — Taint theo thứ tự lệnh

~~~java
String sql = requestSql;
sql = "SELECT id FROM public_items";
statement.executeQuery(sql);
~~~

**Câu hỏi:** Có luồng dữ liệu từ `requestSql` tới sink trong đoạn mã này không? Nếu đảo hai phép gán thì sao?

**Đáp án:** Trong đoạn đầu, `sql` bị ghi đè bằng hằng trước khi tới sink; với ngữ nghĩa tuần tự và không có side effect xen giữa, không còn phụ thuộc `requestSql`. Nếu đảo thứ tự, sink có thể nhận chính input không tin cậy. Phân tích **flow-sensitive** giúp phân biệt hai trường hợp.

### Bài I — “0 warning” trong CI

Báo cáo cho thấy 0 finding, nhưng scanner không tải được external taint model cho SDK HTTP và không phân tích được một module.

**Câu hỏi:** Có thể tuyên bố ứng dụng không còn injection không?

**Đáp án:** Không. Kết quả thiếu phạm vi và mô hình truyền dữ liệu, có thể bỏ sót đường lỗi. Cần xử lý cấu hình classpath/model, bảo đảm job hoàn tất và chạy lại; mọi kết luận vẫn chỉ áp dụng cho rule, giả định và phạm vi đã kiểm chứng.

## 18. Ghi nhớ

- **Validation** kiểm tra dữ liệu theo **hợp đồng đầu vào**; nó không tự thay thế encoding hay API bảo vệ tại sink.
- **Sanitization** là biến đổi theo **chính sách và cấu trúc cho phép**, thường phù hợp khi cần giữ một phần rich HTML; không tồn tại sanitizer dùng chung cho SQL/HTML/JS/shell.
- **Output encoding phải đúng ngữ cảnh parser**: HTML text khác HTML attribute, URL, JavaScript và CSS. Đặt thao tác này gần sink.
- Với **SQL value**, ưu tiên **PreparedStatement và tham số hóa** thay vì ghép chuỗi hoặc escaping thủ công. Với **DOM text**, ưu tiên `textContent` thay vì `innerHTML`.
- **URL/SSRF, path traversal, shell, log và authorization** có những ranh giới khác nhau; không giải quyết bằng cách HTML-encode mọi đầu vào.
- Trong **taint analysis**, hãy xét **source → propagation → transform → sink**. Một phép validation không mặc nhiên biến dữ liệu thành “safe” cho mọi sink; model thư viện sai có thể sinh false positive hoặc false negative.
- Khi đọc cảnh báo trong **IDE, build và CI**, kiểm tra đường đi, ngữ cảnh, framework/model, phạm vi quét và tình trạng hoàn tất; **0 warning không chứng minh toàn bộ chương trình an toàn**.
