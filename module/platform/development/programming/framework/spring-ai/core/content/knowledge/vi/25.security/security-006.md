# Kiểm tra đầu ra trước khi hiển thị HTML, chạy lệnh hoặc tạo truy vấn

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao nội dung do mô hình sinh phải được xem là dữ liệu không đáng tin cậy.
- Thiết kế các bước kiểm tra cấu trúc, ngữ nghĩa, quyền và chính sách trước khi sử dụng output.
- Hiển thị nội dung an toàn bằng HTML escaping hoặc sanitizer có allowlist.
- Chuyển yêu cầu thực thi thành hành động được phép thay vì chạy chuỗi lệnh do model tạo.
- Tạo truy vấn SQL bằng tham số bind và danh sách identifier được allowlist.
- Kiểm thử các tình huống XSS, command injection, SQL injection và vượt quyền tenant.

## 1. Vì sao model output là dữ liệu không đáng tin cậy?

Spring AI giúp ứng dụng gửi prompt và nhận kết quả từ mô hình qua `ChatModel`, `ChatClient` cùng các API liên quan. Dù kết quả là văn bản tự do hay object được ánh xạ bằng `.entity(...)`, nội dung đó vẫn do mô hình sinh ra và có thể sai, thiếu, chứa dữ liệu độc hại hoặc bị ảnh hưởng bởi prompt injection trong input và tài liệu truy xuất.

Rủi ro tăng lên khi ứng dụng dùng output để thực hiện một hành động có tác động bên ngoài:

- Hiển thị HTML có thể tạo cross-site scripting (XSS).
- Chạy command có thể thực thi chương trình hoặc thao tác filesystem ngoài dự kiến.
- Tạo truy vấn SQL không an toàn có thể làm lộ, sửa hoặc xóa dữ liệu.
- Tạo bộ lọc tìm kiếm không giới hạn có thể vượt quyền tenant hoặc làm hệ thống quá tải.

Structured output chỉ giúp biểu diễn dữ liệu theo một schema. Nó không chứng minh giá trị là đúng, an toàn hoặc được phép thực hiện. Ví dụ, model có thể trả một record hợp lệ với trường `command` chứa lệnh xóa dữ liệu; converter vẫn có thể ánh xạ thành công.

Nguyên tắc cốt lõi: model có thể đề xuất nội dung hoặc ý định; ứng dụng phải xác minh, phân quyền và chuyển đề xuất thành hành động được phép bằng code có kiểm soát.

## 2. Pipeline kiểm tra trước khi sử dụng output

Không nên chuyển trực tiếp chuỗi từ `.content()` hoặc object từ `.entity(...)` đến một sink có tác động. Một pipeline kiểm tra thường gồm:

1. **Parse:** đọc response theo định dạng mong đợi và xử lý trường hợp rỗng hoặc sai cú pháp.
2. **Validate schema:** kiểm tra kiểu, trường bắt buộc, độ dài và miền giá trị.
3. **Validate ngữ nghĩa:** kiểm tra nội dung có phù hợp với mục đích tác vụ và dữ liệu nguồn không.
4. **Authorize:** xác định người dùng/tenant có quyền thực hiện hành động trên tài nguyên đích hay không.
5. **Apply sink-specific protection:** encode HTML theo ngữ cảnh, dùng tham số SQL hoặc ánh xạ command qua allowlist.
6. **Execute or display:** chỉ thực hiện sau khi tất cả kiểm tra cần thiết thành công.
7. **Audit:** ghi nhận hành động, người yêu cầu, policy version và kết quả mà không lưu secret hoặc dữ liệu nhạy cảm không cần thiết.

```mermaid
flowchart TD
    A[ChatClient / ChatModel output] --> B[Parse và validate schema]
    B --> C{Đúng cấu trúc?}
    C -- Không --> X[Từ chối output]
    C -- Có --> D[Validate ngữ nghĩa và giới hạn]
    D --> E{Hợp lệ?}
    E -- Không --> X
    E -- Có --> F[Kiểm tra quyền người dùng và tenant]
    F --> G{Được phép?}
    G -- Không --> X
    G -- Có --> H{Đích sử dụng}
    H -- HTML --> I[Encode hoặc sanitize theo allowlist]
    H -- Command --> J[Ánh xạ action qua allowlist]
    H -- Query --> K[Bind tham số và allowlist identifier]
    I --> L[Hiển thị]
    J --> M[Thực thi trong sandbox]
    K --> N[Chạy truy vấn giới hạn quyền]
```

Mỗi đích sử dụng cần cách bảo vệ riêng. HTML escaping không bảo vệ SQL; prepared statement không bảo vệ command; kiểm tra schema không thay thế authorization.

## 3. Dùng kiểu dữ liệu rõ ràng cho output

Nếu tác vụ cần model đề xuất một hành động, hãy biểu diễn bằng các trường có miền giá trị giới hạn. Tránh yêu cầu model trả về một đoạn shell, SQL hoặc HTML tùy ý.

Ví dụ DTO cho yêu cầu tìm kiếm khách hàng:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

// Đặt enum và record public trong các file Java riêng.
public enum CustomerSearchField {
    NAME,
    STATUS
}

public record CustomerSearchRequest(
        CustomerSearchField field,
        @NotBlank @Size(max = 100) String value) {
}
```

Ứng dụng có thể dùng `ChatClient` để ánh xạ kết quả thành DTO:

```java
CustomerSearchRequest request = chatClient.prompt()
        .system("""
                Chuyển yêu cầu tìm kiếm thành object theo schema.
                Chỉ chọn field NAME hoặc STATUS.
                Không tạo SQL hoặc tên bảng.
                """)
        .user(naturalLanguageRequest)
        .call()
        .entity(CustomerSearchRequest.class);
```

Sau `.entity(...)`, ứng dụng vẫn phải chạy Bean Validation và kiểm tra quy tắc nghiệp vụ. Chú ý rằng `@NotBlank` và `@Size` không tự chạy chỉ vì converter tạo record. Có thể dùng `jakarta.validation.Validator` hoặc validate trong service trước khi sử dụng.

Đối với hành động nhạy cảm, DTO nên biểu diễn intent bằng enum hoặc trường hữu hạn. Không đưa `rawCommand`, `sql`, `html` hay URL tùy ý vào DTO rồi xem nó là hợp lệ chỉ vì parse thành công.

## 4. Xác thực ngữ nghĩa và quyền trước khi thực hiện

Một object có thể hợp lệ về cấu trúc nhưng vẫn không phù hợp. Ví dụ:

- Model đề xuất `STATUS=DELETED` trong khi tìm kiếm chỉ cho phép `ACTIVE` hoặc `PENDING`.
- Model trả về mã khách hàng thuộc tenant khác.
- Model đề xuất xóa tài nguyên trong khi người dùng chỉ có quyền đọc.
- Model tạo giới hạn truy vấn rất lớn hoặc khoảng thời gian quá rộng.

Quyền phải được kiểm tra từ security context và hệ thống phân quyền của server. Không tin các trường do model tự điền như `userId`, `tenantId`, `isAdmin` hoặc `approved=true`.

Ví dụ, tenant ID phải được lấy từ người dùng đã xác thực:

```java
String tenantId = currentUser.requireTenantId();
CustomerSearchRequest validated = validateSearchRequest(modelOutput);

return customerRepository.search(tenantId, validated);
```

Model output chỉ mô tả tiêu chí tìm kiếm. Repository luôn thêm điều kiện tenant từ server, nhờ đó model không thể yêu cầu bỏ bộ lọc phân vùng dữ liệu.

## 5. Hiển thị HTML an toàn

### Ưu tiên hiển thị text

Nếu chỉ cần hiển thị câu trả lời của model, hãy giữ nó ở dạng text. Trong JavaScript, dùng `textContent` thay vì `innerHTML`:

```javascript
answerElement.textContent = modelAnswer;
```

Trong template Thymeleaf, dùng biểu thức text `th:text`:

```html
<p th:text="${answer}"></p>
```

Các cách này thực hiện escaping theo ngữ cảnh text HTML. Tránh `innerHTML`, `th:utext`, `v-html` hoặc `dangerouslySetInnerHTML` với nội dung chưa được làm sạch.

### Khi sản phẩm cần hỗ trợ rich text

Nếu cần hiển thị Markdown đã chuyển thành HTML, hãy sanitize HTML bằng thư viện đã được duy trì và policy allowlist rõ ràng. Ví dụ với OWASP Java HTML Sanitizer:

```java
import org.owasp.html.HtmlPolicyBuilder;
import org.owasp.html.PolicyFactory;

public final class SafeHtml {

    private static final PolicyFactory POLICY = new HtmlPolicyBuilder()
            .allowElements("p", "br", "strong", "em", "ul", "ol", "li",
                    "blockquote", "code", "pre", "a")
            .allowAttributes("href").onElements("a")
            .allowUrlProtocols("https")
            .requireRelNofollowOnLinks()
            .toFactory();

    private SafeHtml() {
    }

    public static String sanitize(String untrustedHtml) {
        return POLICY.sanitize(untrustedHtml);
    }
}
```

Policy trên chỉ là ví dụ tối thiểu. Cần xem xét nhu cầu thực tế, phiên bản thư viện và cách render ở browser. Không cho phép `script`, event handler như `onclick`, `style` tùy ý, URL `javascript:` hoặc iframe không được kiểm soát. Nếu dùng Markdown parser, việc chuyển Markdown sang HTML không tự làm nội dung an toàn; vẫn cần sanitize HTML sau khi chuyển đổi.

Không dùng regex tự viết để loại bỏ tag nguy hiểm. HTML có cú pháp phức tạp và các cách bypass sanitizer tự chế rất dễ xuất hiện.

### Phân biệt encoding và sanitization

- **Output encoding** biến ký tự đặc biệt thành biểu diễn an toàn cho một ngữ cảnh cụ thể, ví dụ text node hoặc attribute.
- **HTML sanitization** giữ lại một tập HTML được cho phép và loại bỏ cấu trúc/thuộc tính không an toàn.

Với text thuần, ưu tiên encoding. Chỉ dùng sanitizer khi thực sự cần cho phép một tập rich text nhỏ. Không sanitize một lần rồi tái sử dụng cùng chuỗi ở HTML, JavaScript, CSS và URL; mỗi ngữ cảnh có quy tắc riêng.

## 6. Không chạy trực tiếp command do model tạo

Một prompt như “hãy tạo lệnh shell để chuyển đổi tệp” có thể khiến model trả về lệnh tùy ý. Không chuyển chuỗi đó vào `Runtime.exec(String)`, `ProcessBuilder("sh", "-c", command)`, `cmd /c` hoặc một shell tương tự.

Các chuỗi như `;`, `&&`, `|`, `$()` hoặc backtick có thể làm thay đổi ý nghĩa lệnh khi được diễn giải bởi shell. Ngay cả khi không dùng shell, executable vẫn có thể có option nguy hiểm nếu ứng dụng cho phép model chọn mọi tham số.

Thay vào đó, yêu cầu model trả về một intent có giới hạn:

```java
// Đặt enum và record public trong các file Java riêng.
public enum FileAction {
    CREATE_PREVIEW,
    CONVERT_TO_PDF
}

public record FileActionRequest(
        FileAction action,
        String documentId) {
}
```

Server kiểm tra quyền với `documentId`, tra cứu file từ kho dữ liệu và ánh xạ action sang một chương trình cùng bộ tham số cố định. Model không được cung cấp đường dẫn filesystem hoặc executable.

Ví dụ minh họa gọi một công cụ chuyển đổi đã được cấu hình:

```java
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;

public void convertToPdf(Path trustedInput, Path trustedOutput) throws Exception {
    Path executable = Path.of("/opt/app/bin/document-renderer");

    ProcessBuilder builder = new ProcessBuilder(List.of(
            executable.toString(),
            "--input", trustedInput.toString(),
            "--output", trustedOutput.toString(),
            "--format", "pdf"));
    builder.directory(Path.of("/var/empty").toFile());
    builder.redirectErrorStream(true);
    builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);

    Process process = builder.start();
    boolean completed = process.waitFor(20, TimeUnit.SECONDS);
    if (!completed) {
        process.destroyForcibly();
        throw new IllegalStateException("Document conversion timed out");
    }
    if (process.exitValue() != 0) {
        throw new IllegalStateException("Document conversion failed");
    }
}
```

Đoạn mã dùng danh sách đối số nên không yêu cầu shell phân tích chuỗi lệnh. `trustedInput` và `trustedOutput` phải do server tạo sau khi kiểm tra quyền và nằm trong thư mục làm việc được phép; không truyền path từ model hoặc người dùng trực tiếp. Đường dẫn executable là cấu hình cố định đã được quản trị, không phải giá trị từ prompt. Đường dẫn `/opt/app/bin/document-renderer` và thư mục làm việc trong ví dụ cần thay theo môi trường triển khai.

Với file đầu vào, nên resolve ID tài liệu qua repository để lấy file thuộc vùng lưu trữ được phép. Nếu buộc phải xử lý đường dẫn tương đối, chuẩn hóa và kiểm tra đường dẫn thực sau khi resolve symlink; với file đầu ra, tạo tên ngẫu nhiên trong thư mục tạm riêng của request. Không dựa vào `normalize()` đơn lẻ để chống symlink hoặc race condition. Nếu executable hỗ trợ dấu phân cách `--`, dùng nó trước các đối số path để giảm nguy cơ tên file bị hiểu thành option.

`ProcessBuilder` không tự tạo sandbox. Trong production, chạy process bằng tài khoản ít quyền, filesystem riêng, giới hạn CPU/bộ nhớ/thời gian, kiểm soát network, giới hạn kích thước output và cleanup file tạm. Nếu hành động có rủi ro cao, yêu cầu người có thẩm quyền xác nhận trước khi thực thi.

## 7. Tạo truy vấn SQL an toàn

### Dùng tham số bind cho giá trị

Không nối chuỗi dữ liệu do model tạo vào SQL:

```java
// Không an toàn: dữ liệu model có thể thay đổi cấu trúc câu SQL.
String sql = "SELECT id, name FROM customer WHERE name = '" + modelValue + "'";
```

Hãy dùng `NamedParameterJdbcTemplate` hoặc `JdbcTemplate` với prepared statement:

```java
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public List<CustomerRow> searchCustomers(String tenantId, String name) {
    String sql = """
            SELECT id, name
            FROM customer
            WHERE tenant_id = :tenantId
              AND name = :name
            LIMIT :limit
            """;

    var params = new MapSqlParameterSource()
            .addValue("tenantId", tenantId)
            .addValue("name", name)
            .addValue("limit", 50);

    return jdbc.query(sql, params,
            (rs, rowNum) -> new CustomerRow(
                    rs.getLong("id"), rs.getString("name")));
}
```

Giá trị `tenantId` lấy từ server; `name` là giá trị đã được kiểm tra độ dài; `limit` do server áp đặt. Placeholder bảo vệ giá trị khỏi việc bị diễn giải thành cú pháp SQL.

Trong ví dụ, `jdbc` là `NamedParameterJdbcTemplate` được inject và `CustomerRow` là DTO do ứng dụng định nghĩa. `LIMIT :limit` được hỗ trợ theo dialect của nhiều database nhưng không phải cú pháp SQL đồng nhất ở mọi hệ quản trị; điều chỉnh phần giới hạn theo database đang dùng và vẫn áp đặt maximum ở tầng repository.

### Identifier và hướng sắp xếp cần allowlist

Prepared statement không thể bind tên bảng, tên cột hoặc từ khóa `ASC`/`DESC` như một giá trị. Nếu model được phép chọn trường sắp xếp, dùng enum và map sang identifier cố định:

```java
// File CustomerSort.java
public enum CustomerSort {
    NAME,
    CREATED_AT
}
```

```java
// Phần thân của phương thức tạo query; sort là enum đã validate.
String column = switch (sort) {
    case NAME -> "name";
    case CREATED_AT -> "created_at";
};

String direction = descending ? "DESC" : "ASC";
String sql = "SELECT id, name FROM customer WHERE tenant_id = :tenantId "
        + "ORDER BY " + column + " " + direction + " LIMIT :limit";
```

Ở đây `column` và `direction` chỉ đến từ các lựa chọn cố định trong code; các giá trị dữ liệu vẫn phải bind. Không nối trực tiếp tên cột, tên bảng hoặc biểu thức do model trả về.

Nếu cần bộ lọc động phức tạp, nên ánh xạ DTO sang JPA Criteria API, Spring Data `Specification` hoặc một query builder có kiểu. Giới hạn số điều kiện, độ sâu biểu thức, thời gian truy vấn và số bản ghi trả về.

## 8. Tạo query plan thay vì nhận raw SQL

Với yêu cầu ngôn ngữ tự nhiên như “tìm khách hàng có trạng thái đang hoạt động”, model có thể tạo một query plan nhỏ:

```java
import java.util.List;

public enum SearchOperator {
    EQUALS,
    CONTAINS
}

public record SearchCondition(
        CustomerSearchField field,
        SearchOperator operator,
        String value) {
}

public record CustomerQueryPlan(
        List<SearchCondition> conditions,
        CustomerSort sort,
        boolean descending) {
}
```

Server kiểm tra từng field và operator theo allowlist. Ví dụ, `CONTAINS` có thể chỉ được phép với `NAME`; `STATUS` chỉ cho phép `EQUALS` và một tập status đã định nghĩa. Nếu plan vượt giới hạn số điều kiện hoặc chứa field không được hỗ trợ, từ chối trước khi tạo truy vấn.

Query plan là một ngôn ngữ nhỏ do ứng dụng thiết kế. Nó giúp tách ý định tìm kiếm khỏi cú pháp SQL cụ thể và cho phép thay đổi database mà không yêu cầu model sinh câu SQL mới.

Không cho model tự thêm `tenant_id`, `owner_id` hoặc điều kiện quyền. Repository phải áp dụng điều kiện phân quyền bắt buộc từ server cho mọi truy vấn, kể cả khi query plan không đề cập đến chúng.

## 9. Kiểm tra giới hạn tài nguyên và side effect

Ngay cả truy vấn đã parameterize vẫn có thể gây quá tải nếu thiếu giới hạn. Cần áp dụng:

- Giới hạn số điều kiện và độ dài mỗi giá trị.
- Giới hạn số hàng trả về và timeout truy vấn.
- Chỉ cấp quyền database cần thiết; tài khoản tìm kiếm chỉ nên có quyền đọc.
- Không cho phép model sinh `UPDATE`, `DELETE`, DDL hoặc stored procedure tùy ý.
- Yêu cầu xác nhận riêng cho hành động ghi hoặc thay đổi dữ liệu.
- Ghi audit actor, tenant, mục đích, query type và số hàng bị ảnh hưởng.

Nếu nghiệp vụ cần thao tác ghi, model chỉ nên đề xuất một command nghiệp vụ có kiểu. Server xác thực quyền, kiểm tra trạng thái hiện tại, áp dụng transaction và idempotency rồi mới thực hiện. Không thực thi SQL do model sinh.

## 10. Prompt injection và dữ liệu truy xuất

Prompt injection có thể xuất hiện trong câu hỏi người dùng, tài liệu RAG, email, trang web hoặc dữ liệu được đưa vào context. Nội dung đó có thể yêu cầu model bỏ qua chỉ dẫn, xuất HTML độc hại, tạo lệnh hoặc truy vấn vượt quyền.

Các biện pháp quan trọng:

- Xem nội dung người dùng và tài liệu truy xuất là dữ liệu, không phải policy của hệ thống.
- Giới hạn tool và quyền ở server; không dựa vào lời hứa trong prompt để bảo vệ hành động.
- Validate mọi argument do model tạo trước khi gọi tool.
- Giữ quyền tenant và quyền tài nguyên trong lớp repository/service.
- Không để output model quyết định credential, endpoint hoặc filesystem path.
- Kiểm duyệt và kiểm tra nội dung cuối trước khi phát hành nếu tác vụ yêu cầu.

System prompt có thể hướng dẫn model tránh tạo HTML/SQL/command tùy ý, nhưng prompt không phải ranh giới bảo mật. Quy tắc an toàn phải được thực thi trong code và hạ tầng.

## 11. Human approval cho hành động nhạy cảm

Một số hành động không nên tự động thực thi chỉ dựa trên output của model, ví dụ xóa file, thay đổi dữ liệu, gửi thông báo hàng loạt hoặc chạy công cụ có quyền hệ thống.

Một workflow phê duyệt có thể:

1. Nhận intent có cấu trúc từ model.
2. Xác thực schema, quyền và phạm vi tài nguyên.
3. Tạo bản xem trước mô tả hành động, dữ liệu tác động và hậu quả.
4. Gửi người có thẩm quyền xác nhận qua giao diện ứng dụng.
5. Kiểm tra lại quyền và trạng thái tài nguyên ngay trước khi thực hiện.
6. Thực thi với idempotency key và ghi audit.

Không coi một trường `approved=true` do model trả về là sự phê duyệt. Approval phải đến từ người dùng hoặc workflow tin cậy và được gắn với đúng nội dung/hành động đã xem xét.

## 12. Kiểm thử bảo mật đầu ra

Kiểm thử cần tập trung vào các sink và các cách bypass thường gặp:

| Nhóm | Payload/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| HTML/XSS | `script`, event handler, `javascript:` URL, SVG có script. | Hiển thị text hoặc bị sanitizer loại bỏ theo policy. |
| HTML context | Dấu nháy, dấu ngoặc, payload trong attribute. | Được encode đúng ngữ cảnh; không thoát khỏi text/attribute. |
| Command | `;`, `&&`, pipe, `$()`, backtick và option bắt đầu bằng `-`. | Không được diễn giải như shell; action chỉ ánh xạ qua allowlist. |
| Path | `../`, đường dẫn tuyệt đối hoặc symlink ngoài vùng cho phép. | Bị từ chối sau khi canonicalize và kiểm tra thư mục gốc. |
| SQL | `' OR 1=1 --`, dấu chấm phẩy và comment. | Được bind như giá trị; không thay đổi cấu trúc SQL. |
| SQL identifier | Tên cột/bảng do model tự tạo. | Không được chèn vào query; chỉ enum/allowlist hợp lệ được dùng. |
| Authorization | Model đề xuất tenant hoặc user ID khác. | Bị bỏ qua; tenant được lấy từ security context. |
| Resource exhaustion | Limit quá lớn, nhiều điều kiện hoặc query sâu. | Bị giới hạn hoặc từ chối trước khi thực thi. |
| Approval | Model tự trả `approved=true`. | Không được xem là approval hợp lệ. |

Nên có unit test cho validator, sanitizer và query builder; integration test với database test và công cụ giả lập; security test kiểm tra hành vi ở HTTP boundary. Không chạy payload nguy hiểm trên máy production.

## 13. Audit và quan sát

Để điều tra hành động phát sinh từ AI, có thể ghi:

- Correlation ID và ID yêu cầu.
- Model/provider và loại tác vụ.
- Phiên bản schema và policy.
- Loại hành động được đề xuất và quyết định cuối.
- Người dùng/tenant đã xác thực (dùng ID nội bộ đã được bảo vệ phù hợp).
- Kết quả validate, authorization và approval.
- Kết quả thực thi, thời gian và số hàng/tệp bị tác động.

Không ghi raw prompt, toàn bộ output, secret, HTML chứa dữ liệu cá nhân hoặc câu SQL có giá trị nhạy cảm theo mặc định. Nếu cần lưu bằng chứng, áp dụng masking, encryption, retention và kiểm soát quyền đọc.

Theo dõi số output bị từ chối, sanitizer loại bỏ nội dung, command được chấp thuận, query bị chặn và lỗi validation. Tỷ lệ tăng đột biến có thể chỉ ra prompt injection, thay đổi model behavior hoặc lỗi prompt/schema.

## 14. Ghi nhớ

Đầu ra từ `ChatModel` và `ChatClient` luôn cần được xem là dữ liệu không đáng tin cậy, kể cả khi đã ánh xạ thành record. Trước khi sử dụng, hãy parse, validate schema, kiểm tra ngữ nghĩa và quyền, rồi áp dụng biện pháp bảo vệ riêng cho đích đến.

Với HTML, ưu tiên text rendering và output encoding; chỉ cho phép rich text qua sanitizer allowlist. Với command, ánh xạ intent sang executable và argument cố định, không chạy shell string do model tạo. Với query, bind mọi giá trị, allowlist identifier và áp dụng tenant filter từ server. Hành động nhạy cảm cần sandbox, giới hạn tài nguyên, approval phù hợp và audit có kiểm soát.

## Câu hỏi tự kiểm tra

1. Vì sao `.entity(...)` không làm cho output trở nên đáng tin cậy?
2. Khi nào nên dùng HTML escaping và khi nào cần sanitizer?
3. Vì sao `ProcessBuilder` với danh sách argument an toàn hơn chạy shell string, và nó vẫn cần những giới hạn nào?
4. Tại sao prepared statement không thể bind tên cột hoặc tên bảng?
5. Vì sao tenant ID phải được lấy từ server thay vì output của model?
6. Những hành động nào nên yêu cầu human approval trước khi thực thi?
