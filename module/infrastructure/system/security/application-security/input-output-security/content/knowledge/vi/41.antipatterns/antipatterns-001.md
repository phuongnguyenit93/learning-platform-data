# Dùng một filter regex chung để chống mọi injection

## Mục tiêu và phạm vi

Một filter regex chung thường được viết với mục tiêu loại bỏ những chuỗi bị xem là nguy hiểm, chẳng hạn dấu nháy, dấu ngoặc nhọn, dấu chấm phẩy, từ khóa script hoặc một số ký tự đặc biệt. Sau đó ứng dụng áp dụng filter này cho mọi input trước khi lưu hoặc xử lý. Cách làm có vẻ đơn giản nhưng không tạo được ranh giới bảo mật đáng tin cậy: injection phụ thuộc vào ngôn ngữ, parser và vị trí mà dữ liệu sẽ đi vào. Một chuỗi an toàn khi hiển thị như text có thể nguy hiểm khi ghép vào SQL, HTML, JavaScript, URL, shell command hoặc log record.

Regex có vai trò hữu ích trong kiểm tra grammar của một field có định dạng hẹp, ví dụ mã bưu chính, slug hoặc identifier. Nhưng một biểu thức chính quy tổng quát không thể thay thế parameterized query, contextual output encoding, HTML sanitization, URL parsing, shell argument separation hay structured logging. Cùng một ký tự có thể hợp lệ trong dữ liệu này nhưng nguy hiểm trong một context khác; loại bỏ nó có thể làm hỏng dữ liệu mà vẫn bỏ sót đường injection.

Bài học thuộc chương **Anti-pattern** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Bài học tập trung nhận diện anti-pattern dùng một filter regex chung, hiểu vì sao nó thất bại và thay bằng kiểm soát đúng tại từng ranh giới.

Nguyên tắc cốt lõi:

- Xác định parser/sink và grammar trước khi chọn biện pháp bảo vệ.
- Validate input theo schema và quy tắc nghiệp vụ; không cố làm mọi input trở thành một chuỗi "sạch".
- Giữ dữ liệu tách khỏi code: bind SQL parameters, truyền shell arguments riêng, serialize JSON bằng thư viện.
- Encode output theo đúng context và đúng thời điểm tạo output.
- Chỉ sanitize khi sản phẩm thực sự cho phép một ngôn ngữ con như rich HTML; dùng parser và allowlist chuyên dụng.
- Canonicalize theo quy tắc của field trước khi so sánh/validate, tránh decode hoặc normalize nhiều lần không nhất quán.
- Dùng regex cho grammar đơn giản, có giới hạn độ dài và tránh biểu thức dễ bị ReDoS; không dùng regex làm parser cho HTML/SQL/shell.

## 1. Anti-pattern: một bộ lọc cho mọi loại dữ liệu

Một triển khai thường gặp là tạo hàm như `sanitizeInput()` rồi gọi ở mọi controller:

```java
String safe = input
        .replaceAll("[<>\\\"'`;]", "")
        .replaceAll("(?i)script", "")
        .replaceAll("(?i)union|select|drop", "");
```

Hoặc dùng một regex denylist lớn để tìm từ khóa, ký tự đặc biệt hay chuỗi trông giống payload. Sau đó ứng dụng coi kết quả là an toàn ở mọi nơi.

Cách làm này sai ở nhiều điểm:

1. **Không có context**: regex không biết giá trị sẽ được đưa vào HTML text, HTML attribute, JavaScript string, URL component, SQL value, shell argument hay log field.
2. **Denylist không đầy đủ**: ngôn ngữ đích có nhiều cách biểu diễn, escape, cú pháp và parser behavior; danh sách ký tự cấm không thể bao phủ mọi cách diễn giải.
3. **False positive**: ký tự hợp lệ của tên, địa chỉ, ngôn ngữ tự nhiên, mã sản phẩm hoặc nội dung rich text có thể bị xóa.
4. **Thay đổi dữ liệu**: chuỗi sau filter không còn là giá trị người dùng gửi; dữ liệu có thể bị biến dạng, trùng định danh hoặc sai chữ ký.
5. **Bảo đảm giả**: developer có thể bỏ encoding/parameterization ở sink vì tin input đã được làm sạch.
6. **Không xử lý parser khác nhau**: proxy, framework, browser, database và thư viện có thể canonicalize/parse khác nhau.
7. **Khó kiểm thử và bảo trì**: thay đổi regex để sửa một lỗi có thể mở lỗ hổng ở context khác hoặc phá tính năng không liên quan.

### 1.1. Ví dụ filter làm hỏng dữ liệu

Giả sử filter xóa dấu nháy đơn và dấu nháy kép khỏi mọi input. Nó có thể làm hỏng:

- Tên người, địa danh hoặc văn bản đa ngôn ngữ có dấu nháy hợp lệ.
- Nội dung trích dẫn hoặc bài viết do người dùng tạo.
- Giá trị CSV/JSON cần giữ nguyên để import/export.
- Mật khẩu hoặc passphrase mà ký tự dấu nháy là một phần hợp lệ.
- Filename hợp lệ cần được hiển thị, dù filename không được dùng làm path.

Trong khi đó, việc xóa dấu nháy không ngăn SQL injection ở mọi vị trí, không ngăn XSS qua URL/event handler, không bảo vệ shell argument và không bảo vệ header. Filter vừa gây lỗi dữ liệu vừa tạo cảm giác an toàn sai.

### 1.2. Ví dụ bypass về mặt thiết kế

Giả sử regex chỉ xóa từ khóa `script`. Điều đó không chứng minh HTML an toàn vì XSS không chỉ có một element hoặc một cách thực thi. HTML parser hiểu element, attribute, URL, namespace, entity và cấu trúc malformed theo quy tắc riêng. Tương tự, SQL injection không chỉ phụ thuộc từ khóa `SELECT`; shell injection không chỉ phụ thuộc dấu chấm phẩy; log injection không chỉ phụ thuộc newline literal.

Không cần tìm một regex phức tạp hơn. Vấn đề nằm ở giả định rằng một chuỗi ký tự có thể mô tả toàn bộ grammar và mọi cách diễn giải của nhiều ngôn ngữ khác nhau.

## 2. Injection phụ thuộc context

Injection xảy ra khi dữ liệu được diễn giải như cú pháp hoặc code bởi parser đích. Để chọn kiểm soát, phải trả lời:

- Dữ liệu sẽ đi vào parser nào?
- Nó được đặt ở vị trí nào trong grammar?
- Parser có hỗ trợ escaping, parameter binding hoặc API typed riêng không?
- Có bước decode, normalize, template expansion hoặc redirect nào trước khi parser xử lý không?
- Output có được render hoặc ghi tiếp ở một sink khác không?

| Sink/context | Rủi ro điển hình | Kiểm soát chính |
| --- | --- | --- |
| SQL value | Input thay đổi predicate hoặc câu lệnh | Prepared statement/parameter binding. |
| SQL identifier/structure | Input chọn bảng, cột, operator hoặc fragment | Allowlist ánh xạ sang cấu trúc cố định; không bind identifier. |
| HTML text/attribute | Input được parse thành markup/attribute | Template auto-escaping hoặc encoder đúng HTML context. |
| Rich HTML | Người dùng được phép tạo một tập markup | HTML sanitizer dựa trên parser và allowlist. |
| JavaScript | Input trở thành source code hoặc string trong script | Tránh sinh code; dùng data channel/JSON serialization an toàn cho script context. |
| URL | Input thay đổi scheme, host, path hoặc query component | URL parser, allowlist scheme/origin và encode từng component. |
| Shell/process | Input thay đổi command hoặc option/argument | API truyền executable và arguments riêng; allowlist option/argument. |
| Log | Input tạo record/dòng/field giả hoặc làm phình event | Structured logging, serializer, field limits và control-character handling. |
| HTTP header | Input thay đổi header value hoặc cấu trúc response | Header API, grammar validation và reject CR/LF. |
| XML | Input ảnh hưởng cấu trúc, entity hoặc external resource | XML parser an toàn, disable DTD/external entities khi không cần, schema validation. |

Không có một phép replace/escape chung phù hợp với tất cả hàng trong bảng. Một chuỗi được encode cho HTML không thể đem dùng như SQL parameter; một SQL parameter không thể dùng làm URL; một URL component đã encode không phải HTML-safe.

## 3. Phân biệt validation, canonicalization, sanitization và output encoding

Bốn khái niệm thường bị gộp thành "sanitize input", dẫn tới code khó review và kiểm soát sai vị trí.

| Biện pháp | Câu hỏi trả lời | Ví dụ | Không thay thế được |
| --- | --- | --- | --- |
| Input validation | Giá trị có đúng kiểu, grammar, range và quy tắc nghiệp vụ không? | `pageSize` là integer từ 1 đến 100. | Output encoding hoặc SQL binding. |
| Canonicalization | Có nhiều biểu diễn cho cùng một giá trị không, và dạng chuẩn là gì? | Parse URL, chuẩn hóa identifier theo contract trước khi so sánh. | Validation hoặc sanitizer. |
| Sanitization | Sản phẩm có cho phép một tập con ngôn ngữ/markup không? | Giữ `p`, `strong`, `a` theo HTML allowlist và loại attribute nguy hiểm. | Encoding theo output context. |
| Output encoding | Làm sao để parser đích coi dữ liệu là data chứ không phải syntax? | HTML text encoder hoặc URL component encoder. | Authorization, validation hoặc parameter binding. |

### 3.1. Input validation

Validation nên mô tả field hợp lệ, không phải cố loại bỏ mọi thứ có vẻ nguy hiểm. Ví dụ `quantity` cần là số nguyên dương trong range; `countryCode` cần thuộc tập mã được hỗ trợ; `displayName` cần độ dài hợp lý và không chứa control character bị cấm theo sản phẩm.

Ví dụ:

```java
int parsePageSize(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]{0,2}")) {
        throw new ValidationException("invalid_page_size");
    }

    int value = Integer.parseInt(raw);
    if (value > 100) {
        throw new ValidationException("page_size_out_of_range");
    }
    return value;
}
```

Regex ở đây kiểm tra grammar hẹp của một field query dạng decimal integer. Nó không phải filter injection tổng quát. Cần giới hạn độ dài trước khi chạy regex, kiểm tra range sau parse và xử lý overflow.

### 3.2. Canonicalization

Canonicalization chuyển một input sang biểu diễn chuẩn theo semantics của field. Ví dụ URL cần parse thành scheme/host/path/query; email có thể có quy tắc normalization riêng; Unicode identifier có thể có normalization form được sản phẩm quy định.

Chỉ canonicalize khi có contract rõ. Không tự decode URL nhiều lần, không trim password, không lower-case mọi identifier và không normalize token opaque nếu tính toàn vẹn phụ thuộc byte chính xác.

Thứ tự thường dùng:

1. Parse bằng parser phù hợp với định dạng.
2. Canonicalize theo quy tắc đã định nghĩa.
3. Validate grammar/range/policy trên dạng canonical.
4. Dùng chính giá trị đã kiểm tra ở các bước sau.

### 3.3. Sanitization

Sanitization phù hợp khi sản phẩm cố ý nhận một ngôn ngữ con. Ví dụ editor cho phép rich HTML nhưng chỉ giữ một tập element/attribute/protocol an toàn. Cần dùng HTML parser và sanitizer được duy trì, có allowlist theo tính năng.

Không dùng regex để xóa tag hoặc attribute. HTML có entity, comment, nesting, malformed markup, SVG/MathML và parser recovery; regex không mô hình hóa được cách browser tạo DOM. Sanitized HTML cũng chỉ được coi là phù hợp với HTML sink/policy cụ thể, không phải dữ liệu an toàn cho JavaScript, CSS, SQL hoặc shell.

### 3.4. Output encoding

Output encoding được áp dụng tại nơi dữ liệu được đưa vào sink, dựa trên context thực tế. Nếu cùng một tên hiển thị được dùng trong HTML, JSON, URL và log, mỗi output cần cách serialize/encode riêng. Không lưu một bản đã HTML-escape rồi tái sử dụng ở mọi nơi.

Ví dụ:

```js
// HTML text: dữ liệu được tạo thành text node.
element.textContent = displayName;

// JSON: dùng serializer.
const body = JSON.stringify({ displayName });
```

Không thay `textContent` bằng `innerHTML` chỉ để giữ ký tự đặc biệt. Nếu thật sự cần rich HTML, sanitize theo policy rồi render ở sink được thiết kế cho HTML.

## 4. SQL injection: dùng parameter binding, không regex

SQL parser hiểu nhiều loại literal, identifier, comment, operator và cú pháp phụ thuộc dialect. Regex xóa các từ như `OR`, `UNION`, dấu nháy hoặc dấu gạch ngang không thể chứng minh query an toàn. Nó cũng có thể chặn từ ngữ hợp lệ như một phần của tên hoặc nội dung.

Không an toàn:

```java
String filtered = input.replaceAll("(?i)union|select|drop|--|'", "");
String sql = "SELECT id FROM users WHERE email = '" + filtered + "'";
```

An toàn hơn:

```java
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, emailFromRequest);
    try (ResultSet result = statement.executeQuery()) {
        // Xử lý kết quả.
    }
}
```

Parameter binding giữ value tách khỏi SQL syntax. Vẫn cần validate email theo contract và kiểm tra authorization/tenant scope.

### 4.1. Identifier động không phải parameter

Placeholder SQL chỉ đại diện cho value, không đại diện tên bảng, cột, operator hoặc `ASC`/`DESC`. Nếu cần sort động, ánh xạ lựa chọn client sang tập literal cố định:

```java
String column = switch (requestedSort) {
    case "created" -> "created_at";
    case "email" -> "email";
    default -> throw new ValidationException("invalid_sort");
};

String direction = descending ? "DESC" : "ASC";
String sql = "SELECT id, email FROM users ORDER BY " + column + " " + direction;
```

Giá trị được nối vào query đều đến từ allowlist do server định nghĩa. Không dùng raw identifier sau khi chỉ xóa dấu câu hoặc kiểm tra bằng một regex tổng quát.

## 5. XSS/HTML injection: encode đúng HTML context

HTML có nhiều context: text node, quoted attribute, URL-valued attribute, script element, style element và các namespace khác. Một phép replace ký tự `<` hoặc xóa từ khóa `script` không thể bảo vệ mọi context.

### 5.1. HTML text và attribute

Với text node, dùng template engine có auto-escaping hoặc DOM `textContent`. Với attribute, dùng template engine đúng context và đặt giá trị trong attribute được quote. Không nối input vào HTML source.

```html
<p>{{ displayName }}</p>
<input value="{{ displayName }}">
```

Đoạn template chỉ an toàn nếu engine thực sự HTML-escape theo context và không dùng raw/unescaped interpolation. Với JavaScript DOM, ưu tiên:

```js
const node = document.createElement("p");
node.textContent = displayName;
container.append(node);
```

### 5.2. Rich HTML

Nếu tính năng yêu cầu người dùng định dạng nội dung, validation text đơn thuần sẽ làm mất tính năng. Dùng sanitizer chuyên dụng với allowlist element, attribute và URL scheme. Ví dụ policy có thể cho phép paragraph, heading, emphasis, list và link; không cho script, event handler, embedded object hoặc URL scheme không phù hợp.

Sanitizer phải chạy ở server trước khi nội dung được publish; preview và export cũng cần dùng policy phù hợp. Không coi client-side sanitizer là ranh giới bảo mật.

### 5.3. Không nhúng dữ liệu vào script bằng replace

Không xây JavaScript source bằng cách thay dấu nháy hoặc xóa `<`:

```html
<script>
  const name = 'USER_VALUE';
</script>
```

Thay bằng endpoint JSON hoặc serializer được thiết kế cho script context. Tốt nhất giữ dữ liệu và code ở hai tài nguyên riêng. JSON serialization đơn thuần không tự bảo vệ nếu JSON được nhúng vào HTML script context mà không tuân theo quy tắc an toàn của context đó.

## 6. URL: parse và encode từng component

URL có scheme, authority/host, port, path, query và fragment. Regex tìm `javascript:` hoặc xóa dấu hai chấm không đủ để xác định một URL có được phép hay không. Browser, proxy và thư viện URL có thể parse các dạng mơ hồ khác nhau.

Thiết kế:

- Parse bằng URL parser chuẩn.
- Allowlist scheme, thường là `https`/`http` hoặc relative URL theo nhu cầu.
- Kiểm tra host/origin nếu redirect hoặc fetch chỉ được phép tới tập đích xác định.
- Encode từng path/query component bằng API phù hợp, không encode cả URL như một chuỗi duy nhất.
- Không decode lặp nhiều lần hoặc kiểm tra trước decode rồi dùng sau decode.
- Không đặt token/secret trong URL nếu có thể tránh.

Ví dụ:

```js
const target = new URL(userProvidedUrl, "https://app.example/");
if (target.protocol !== "https:" || target.origin !== "https://app.example") {
  throw new Error("redirect_target_not_allowed");
}

response.setHeader("Location", target.pathname + target.search);
```

Ví dụ minh họa policy chỉ cho phép origin ứng dụng. Trong thực tế, quyết định có cho relative URL, port cụ thể, fragment hoặc query nào phải được quy định rõ. Dùng API header thay vì nối raw input vào `Location`.

## 7. Command injection: truyền arguments riêng

Shell có grammar riêng về quoting, expansion, substitution, redirection và control operator. Regex xóa `;`, `&`, `|`, `$` hoặc backtick không thể bao phủ mọi shell và mọi platform. Một số ký tự là dữ liệu hợp lệ cho filename hoặc search term; cách escape phụ thuộc shell.

Ưu tiên API chạy executable trực tiếp và truyền từng argument riêng, không gọi shell để phân tích một command string:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/grep",
        "--fixed-strings",
        "--",
        validatedSearchTerm,
        validatedFilePath
);
Process process = builder.start();
```

`ProcessBuilder` truyền executable và argument vector riêng; `--` giúp một số chương trình kết thúc option parsing trước operand, nhưng không phải mọi executable đều hỗ trợ giống nhau. Vẫn phải validate path, quyền truy cập file, giới hạn output/time và không cho user chọn executable tùy ý.

Nếu thực sự cần shell syntax, không ghép chuỗi từ input. Dùng command cố định, argument API hoặc một parser/DSL rất hạn chế; đánh giá riêng cho OS/shell và chạy với quyền tối thiểu.

## 8. Log và HTTP header: serializer theo sink

### 8.1. Log

Không xóa newline bằng regex rồi nối input vào log line. Ưu tiên structured logging:

```ts
logger.warn({
  event: "login_failed",
  requestId: validatedRequestId,
  accountRef: opaqueAccountReference,
  reason: "invalid_credentials"
}, "Login attempt rejected");
```

Logger phải serialize field đúng format, giới hạn byte/field count, redact secret và xử lý control character theo policy. Không serialize nguyên request hoặc exception object.

### 8.2. HTTP response header

Không đưa input vào header name hoặc nối raw string vào `Location`, `Content-Disposition` hay `Set-Cookie`. Dùng API header/cookie của framework, kiểm tra grammar và reject CR/LF/control character bị cấm. Filename cần được tạo theo quy tắc `Content-Disposition`; redirect target phải parse và allowlist riêng.

Framework có thể từ chối CR/LF, nhưng kiểm thử response sau serialization và qua proxy. Không dựa vào một regex lọc newline ở controller.

## 9. Canonicalization không nhất quán tạo bypass

Một lỗi phổ biến là filter một biểu diễn nhưng sử dụng biểu diễn khác:

```text
Raw input
   │
   ├── Filter kiểm tra dạng A
   │
   ▼
Decode/normalize ở middleware
   │
   ▼
Parser hoặc sink sử dụng dạng B
```

Nếu filter không hiểu rằng middleware sẽ decode percent encoding, normalize Unicode hoặc parse duplicate parameter, kiểm tra và sử dụng có thể không đồng nhất. Điều tương tự xảy ra khi proxy và backend chọn giá trị đầu/cuối khác nhau.

Quy tắc:

- Xác định đúng thứ tự parser và canonicalization của stack.
- Chỉ decode theo số lần và vị trí được giao thức quy định.
- Validate sau canonicalization trên đúng representation mà business logic sử dụng.
- Từ chối biểu diễn mơ hồ nếu các tầng có thể diễn giải khác nhau.
- Không parse lại cùng một dữ liệu bằng parser khác với semantics không tương thích.
- Dùng cùng một giá trị canonical/validated xuyên suốt; không quay lại raw input ở tầng sau.

Canonicalization không có nghĩa là decode mọi thứ nhiều lần. Decode quá mức có thể biến dữ liệu vốn là literal thành cú pháp ở bước sau.

## 10. Regex vẫn hữu ích ở đâu?

Regex phù hợp để kiểm tra grammar nhỏ, rõ và có giới hạn. Ví dụ:

- Mã nội bộ chỉ gồm chữ hoa và chữ số với độ dài cố định.
- Slug chỉ gồm chữ thường, số và dấu gạch ngang.
- Query parameter là số nguyên thập phân không dấu.
- Field enum phải thuộc một tập literal nhỏ.

Ví dụ:

```java
private static final Pattern ORDER_REFERENCE =
        Pattern.compile("^[A-Z0-9]{8,20}$");

boolean validOrderReference(String value) {
    return value != null
            && value.length() <= 20
            && ORDER_REFERENCE.matcher(value).matches();
}
```

Regex này chỉ xác nhận grammar của một mã tham chiếu. Nó không chứng minh mã đó thuộc về người dùng hiện tại; authorization vẫn cần kiểm tra riêng.

### 10.1. Dùng regex an toàn

- Neo toàn chuỗi khi kiểm tra identifier (`^...$` hoặc API full-match phù hợp).
- Giới hạn độ dài input trước khi chạy regex.
- Tránh nested quantifier và pattern backtracking dễ gây Regular Expression Denial of Service (ReDoS).
- Dùng regex engine có timeout hoặc linear-time behavior khi phù hợp.
- Test input hợp lệ, không hợp lệ, biên độ dài và Unicode.
- Tách regex grammar khỏi output encoding/sanitization.

Không dùng regex để parse HTML, SQL, JavaScript, shell command hoặc URL đầy đủ. Dùng parser/AST/API của ngôn ngữ đích.

## 11. Xây dựng pipeline kiểm soát đúng

Một pipeline tổng quát nên đặt kiểm soát tại từng ranh giới, không có một filter đầu vào duy nhất:

```text
Request bytes
    │
    ▼
Protocol parser + request size limits
    │
    ▼
Typed schema validation
    │
    ▼
Field-specific canonicalization
    │
    ▼
Business validation + authorization
    │
    ▼
Domain values
    │
    ├── SQL: parameter binding
    ├── Shell: executable + argument vector
    ├── HTML: contextual encoding / HTML sanitizer
    ├── URL: parse + component encoding + allowlist
    ├── JSON: serializer
    ├── Log: structured serializer + redaction + limits
    └── Header: framework API + field-specific validation
```

### 11.1. Không sửa input tại chỗ rồi dùng cho mọi mục đích

Giữ domain value đã parse/validate riêng với output representation. Một giá trị hiển thị có thể cần HTML encoding; cùng giá trị đó trong JSON cần JSON serialization; khi dùng làm URL query cần component encoding.

Không lưu một giá trị đã HTML-escaped vào database rồi dùng lại cho API hoặc email. Cách này gây double encoding hoặc khiến một sink khác diễn giải sai. Lưu dữ liệu theo semantics domain; encode ở output boundary.

### 11.2. Phân quyền độc lập

Không filter regex nào có thể xác nhận người gọi được phép truy cập record. Một ID hợp lệ về grammar vẫn có thể thuộc user/tenant khác. Authorization phải dựa trên principal đã xác thực và policy server-side, kiểm tra ở từng object/action.

### 11.3. Fail closed khi không hiểu input

Nếu parser không thể parse, schema không rõ hoặc canonicalization tạo kết quả mơ hồ, từ chối request theo contract. Không fallback sang raw string, không bỏ qua lỗi parser rồi tiếp tục xử lý.

## 12. Kiểm thử anti-pattern và regression

Test cần chứng minh từng sink được bảo vệ bởi biện pháp phù hợp, đồng thời chứng minh filter tổng quát không được dùng làm lớp bảo vệ duy nhất.

### 12.1. Test dữ liệu hợp lệ không bị phá

Chuẩn bị fixture hợp lệ có:

- Dấu nháy, dấu gạch nối, dấu chấm, dấu phẩy và ký tự Unicode.
- Tên người, địa chỉ, văn bản trích dẫn và nội dung đa ngôn ngữ.
- Password/passphrase có ký tự punctuation.
- Filename hợp lệ và tên tài liệu có dấu.
- Nội dung rich text được policy cho phép.

Assert dữ liệu giữ đúng semantics sau parse, lưu, đọc và hiển thị. Một filter bảo mật làm biến dạng dữ liệu hợp lệ là regression cần được phát hiện.

### 12.2. Test theo sink

| Sink | Test | Assertion |
| --- | --- | --- |
| SQL | Giá trị có dấu nháy, comment-like text, Unicode và chuỗi dài | Query structure cố định; value được bind; không đọc/ghi ngoài scope. |
| HTML | Text chứa ký tự markup; rich HTML theo allowlist | DOM chỉ chứa node/attribute được phép; text hiển thị như text. |
| JavaScript | Dữ liệu có dấu nháy, newline và chuỗi giống source | Không nội suy thành code; dùng data channel/serializer. |
| URL | Scheme, host, percent-encoding và Unicode | Parser/allowlist quyết định đích; component encoding round-trip đúng. |
| Shell | Filename/search term có punctuation và option-like prefix | Argument vẫn là một argument; executable cố định; option parsing được kiểm soát. |
| Log | CR/LF, control characters và secret canary | Một input không tạo record giả; secret không được ghi; event parse được. |
| Header | CR/LF trong filename/redirect/correlation value | Input bị reject/thay an toàn; không có header ngoài ý muốn. |

### 12.3. Test canonicalization và parser differential

- Percent-encoded và literal representation có cùng semantics được xử lý theo contract.
- Không decode lặp hoặc validate trước một bước decode khác.
- Duplicate query parameter được từ chối hoặc xử lý theo cardinality đã định nghĩa.
- Proxy và backend không chọn các giá trị khác nhau cho cùng request.
- Unicode normalization được áp dụng nhất quán cho identifier nếu contract yêu cầu.
- Malformed HTML/URL/JSON/XML bị parser xử lý theo policy, không qua regex sửa chuỗi.

### 12.4. Test regex abuse và ReDoS

Với mọi regex validation:

- Kiểm tra độ dài input trước khi match.
- Test input gần khớp nhưng thất bại ở cuối chuỗi.
- Đo thời gian trên biên độ dài tối đa dự kiến.
- Tránh pattern có backtracking bùng nổ.
- Dùng timeout hoặc engine phù hợp nếu regex chạy trên input không tin cậy.

Không cần fuzz một regex tổng quát chống mọi injection vì đó là mục tiêu không khả thi; test phải bám vào grammar của field và parser đích.

### 12.5. Test kiến trúc

Rà soát source và integration tests để xác nhận:

- Không có helper `sanitizeAll()` được dùng như biện pháp duy nhất ở mọi controller.
- SQL query có input đều dùng binding.
- HTML output dùng auto-escaping hoặc sanitizer đúng loại nội dung.
- Shell execution không nhận một command string được nối từ input.
- URL/header/log được tạo qua API chuyên biệt.
- Mọi lỗi validation/parser đều dừng xử lý trước side effect.
- Logging không chứa raw input nhạy cảm.

## 13. Lỗi triển khai thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Xóa các ký tự đặc biệt khỏi mọi input | Làm hỏng dữ liệu nhưng vẫn bỏ sót injection theo context. | Validation theo field và kiểm soát đúng sink. |
| Denylist từ khóa `script`, `select`, `union`, `drop` | Bỏ sót cú pháp/representation khác; chặn văn bản hợp lệ. | HTML sanitizer hoặc SQL parameter binding tương ứng. |
| HTML-escape input rồi lưu làm dữ liệu chuẩn | Double encoding và dùng sai representation ở sink khác. | Lưu domain data; encode khi xuất. |
| Dùng regex xóa tag HTML | Không mô phỏng browser parser; bỏ sót malformed/namespaced markup. | Parser-based sanitizer với allowlist. |
| Dùng regex để escape SQL | Phụ thuộc dialect/charset/SQL mode. | Prepared statements/ORM parameter binding. |
| Escape shell metacharacter rồi nối command | Quoting khác nhau theo shell/OS và vẫn có option injection. | Truyền executable và argument vector riêng. |
| Chỉ lọc chuỗi `javascript:` trong URL | Parser có thể diễn giải scheme/encoding khác; host redirect chưa được kiểm tra. | URL parser, scheme/origin allowlist và component encoding. |
| Validate trước canonicalization nhưng dùng sau decode | Validation và sink nhìn thấy representation khác nhau. | Canonicalize đúng một lần rồi validate và dùng cùng giá trị. |
| Dùng regex có backtracking trên input không giới hạn | ReDoS làm CPU tăng cao. | Input length cap, regex đơn giản/linear-time/timeout. |
| Tin input đã lọc nên bỏ authorization | ID hợp lệ vẫn có thể thuộc người khác. | Authorization server-side theo principal/resource/action. |

## 14. Checklist review

- [ ] Đã xác định parser/sink cho từng field: SQL, HTML, JS, URL, shell, log, header, XML hoặc context khác.
- [ ] Không có một regex/filter chung được coi là biện pháp chống mọi injection.
- [ ] Validation kiểm tra type, grammar, length, range và business rules theo field.
- [ ] Canonicalization có contract rõ, thực hiện nhất quán trước validation/sử dụng.
- [ ] Rich HTML dùng parser-based sanitizer và allowlist; không dùng regex xóa tag.
- [ ] SQL dùng prepared statement/parameter binding; identifier động đến từ allowlist.
- [ ] Shell dùng executable và arguments riêng; không nối command string từ input.
- [ ] HTML/attribute/URL/JavaScript output dùng encoder hoặc serializer đúng context.
- [ ] URL được parse, kiểm tra scheme/host/origin và encode từng component.
- [ ] Log dùng structured serializer, redaction, control-character handling và byte limits.
- [ ] Header được tạo bằng framework API; CR/LF/control character bị reject; redirect/filename/cookie có policy riêng.
- [ ] Domain data không bị lưu dưới dạng đã encode cho một output context.
- [ ] Authorization độc lập với input validation và dựa trên principal/policy phía server.
- [ ] Regex chỉ dùng cho grammar hẹp, input có length cap và pattern được đánh giá ReDoS.
- [ ] Có test dữ liệu hợp lệ, test từng sink, canonicalization/parser differential và regression.
- [ ] Không có fallback dùng raw input khi validation, sanitizer hoặc serializer thất bại.

## Kết luận

Dùng một filter regex chung để chống mọi injection là anti-pattern vì injection được quyết định bởi parser và context đích, không phải một danh sách ký tự nguy hiểm dùng chung. Filter tổng quát vừa làm hỏng dữ liệu hợp lệ vừa bỏ sót cách diễn giải khác của SQL, HTML, JavaScript, URL, shell, log và header. Hãy validate theo schema, canonicalize theo contract, sanitize bằng parser chuyên dụng khi cho phép rich content và encode/serialize ngay tại output sink. Dùng parameter binding cho SQL, argument vector cho process, URL/header API cho HTTP và structured logging cho log. Regex vẫn hữu ích cho grammar hẹp, có giới hạn độ dài và được kiểm tra ReDoS; nó không thay thế parser hoặc API an toàn của từng context.
