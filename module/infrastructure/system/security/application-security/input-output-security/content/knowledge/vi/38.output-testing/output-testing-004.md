# Test log injection và header injection

## Mục tiêu và phạm vi

Log và HTTP response header là hai đầu ra thường nhận dữ liệu có nguồn gốc từ request, file upload, database hoặc dịch vụ bên ngoài. Nếu ứng dụng đưa dữ liệu đó vào log mà không xử lý đúng định dạng, ký tự xuống dòng hoặc control character có thể tạo bản ghi giả, làm sai lệch điều tra và che khuất sự kiện thật. Nếu dữ liệu không tin cậy được đưa vào response header, CR/LF hoặc cách tạo header sai có thể làm thay đổi cấu trúc response, chèn header ngoài ý muốn hoặc gây HTTP response splitting ở những stack dễ bị lỗi.

Kiểm thử log injection và header injection phải xác minh hành vi của toàn bộ đường đi: input parser, validation, logging API, serializer, log collector, response builder, framework HTTP server, reverse proxy và client. Chỉ kiểm tra một helper sanitize hoặc tìm chuỗi trong source code không đủ để chứng minh đầu ra an toàn.

Bài học thuộc chương **Kiểm thử output** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Với log và header, cần dùng encoding/serialization đúng sink, giới hạn dữ liệu, kiểm soát field và kiểm tra kết quả sau khi hệ thống thực sự phát ra.

Nguyên tắc cốt lõi:

- Coi mọi giá trị có nguồn gốc bên ngoài là untrusted, kể cả khi đã lưu trong database hoặc đi qua service khác.
- Dùng structured logging và serializer chuẩn; không nối input thành dòng log tùy ý.
- Giới hạn field/event, redact secret và xử lý CR, LF, NUL cùng control character theo log format.
- Không đưa input thô vào tên header hoặc header value; dùng API header của framework và allowlist giá trị.
- Reject CR/LF trong mọi giá trị có thể ảnh hưởng header, redirect, cookie hoặc filename.
- Kiểm thử response bytes/header thực tế qua server và proxy; bảo đảm một request chỉ tạo cấu trúc response dự kiến.
- Giữ canary test vô hại, không đưa payload thử nghiệm vào production hoặc log thật.

## 1. Phân biệt hai nhóm lỗi

Log injection và header injection đều liên quan tới việc dữ liệu làm thay đổi cấu trúc đầu ra, nhưng sink và cách kiểm soát khác nhau.

| Nhóm | Sink | Cơ chế lỗi | Hậu quả có thể có |
| --- | --- | --- | --- |
| Log injection | Application log, access log, audit log, terminal hoặc collector | Input chứa newline/control character hoặc delimiter được ghi như cú pháp record | Bản ghi giả, sai lệch timeline, alert bị che, parser lỗi hoặc log flooding. |
| HTTP header injection | Response header như `Location`, `Content-Disposition`, `Set-Cookie`, custom header | Input làm thay đổi header name/value hoặc chèn CR/LF vào response serialization | Header ngoài ý muốn, response splitting, cache/proxy behavior sai hoặc nội dung bị diễn giải khác. |

Không dùng một hàm escape chung cho cả hai. JSON logger cần JSON serialization; plain-text log cần neutralization theo format; HTTP header cần API header và validation theo grammar của từng header.

### 1.1. Log injection

Log injection thường xảy ra khi ứng dụng ghi một giá trị do người dùng kiểm soát vào log dạng text mà không escape newline hoặc delimiter. Ví dụ filename, username, URL, User-Agent, error detail hay query parameter có thể chứa CR/LF. Nếu logger tạo một dòng cho mỗi event, ký tự xuống dòng trong input có thể làm một event trông như nhiều event.

Rủi ro không chỉ là thêm một dòng giả. Attacker có thể tạo event giả có timestamp/severity giả, làm điều tra viên hiểu nhầm ai đã thực hiện hành động, làm hỏng log parser hoặc đẩy sự kiện quan trọng ra khỏi giới hạn hiển thị.

### 1.2. Header injection và response splitting

HTTP response được cấu thành từ status line, header fields, dòng trống và body. Nếu dữ liệu không tin cậy được nối trực tiếp vào header value và chứa ký tự phân tách dòng, một stack lỗi thời hoặc cách serialize không an toàn có thể diễn giải phần sau thành header hoặc response mới.

Framework hiện đại thường từ chối CR/LF trong header value, nhưng ứng dụng vẫn cần validate dữ liệu trước khi gọi API. Một header có thể được tạo ở proxy, middleware hoặc thư viện khác; không được dựa vào một lớp duy nhất.

## 2. Lập bản đồ nguồn dữ liệu và sink

Trước khi kiểm thử, xác định input nào có thể đi tới log hoặc response header. Một giá trị có thể qua nhiều lớp trước khi được ghi hoặc trả về.

```text
Request / upload / upstream / database
              │
              ▼
      Parse + validate input
              │
        ┌─────┴─────┐
        ▼           ▼
   Logging API   Response builder
        │           │
        ▼           ▼
 Structured      HTTP framework
 serializer          │
        │            ▼
        ▼         Reverse proxy
 Collector            │
        │              ▼
        ▼           Browser/client
 Search / alert
```

Lập danh sách field và vị trí sử dụng:

| Nguồn/field | Log sink có thể gặp | Header sink có thể gặp |
| --- | --- | --- |
| Username/display name | Authentication event, audit | Thường không nên đưa trực tiếp vào header. |
| URL/path/query | Access log, error log, trace | `Location`, `Link` nếu tạo redirect/link. |
| Filename | Upload log, scan log, export log | `Content-Disposition`. |
| User-Agent/custom request header | Access/security log | Thường không phản chiếu; có thể đi vào diagnostic header nếu thiết kế sai. |
| Error/exception message | Application log | Không được phản chiếu vào header. |
| Request/correlation ID | Log và trace | `X-Request-ID` hoặc header tương đương. |
| Cookie/session metadata | Security log có kiểm soát | `Set-Cookie` do server tạo. |
| Upstream response metadata | Gateway log | Proxy response headers. |

Với mỗi luồng, ghi rõ nguồn dữ liệu, parser, canonicalization/validation, serializer, người sở hữu header/log field và giới hạn kích thước. Không đọc hoặc ghi toàn bộ request object chỉ để thuận tiện.

## 3. Test log injection

### 3.1. Xác định các đường ghi log

Rà soát các lời gọi logger và middleware:

- Structured application logs.
- Access logs của web server, reverse proxy và API gateway.
- Authentication/security events.
- Audit events.
- Exception/error logs.
- Worker logs cho upload, import, export và background jobs.
- Log do thư viện HTTP/database tạo.
- Terminal output hoặc text log được nhân viên tải xuống.

Kiểm thử cần bao phủ mọi logger có thể nhận input không tin cậy. Một ứng dụng dùng structured logger vẫn có thể bị lỗi ở access log do proxy tự ghi raw path hoặc header.

### 3.2. Bộ canary ký tự điều khiển

Dùng fixture vô hại với các ký tự cần kiểm tra:

```text
normal-name
line-one\nline-two
line-one\r\nline-two
tab\tseparated
nul\u0000marker
unicode-line-separator\u2028marker
unicode-paragraph-separator\u2029marker
ansi-escape\u001b[31mred
```

Trong test source, biểu diễn control character bằng escape sequence để fixture dễ review và không làm hỏng terminal hoặc tool output. Khi test chạy, tạo đúng giá trị runtime tương ứng.

### 3.3. Assertions cho log

Sau khi gửi request và thu log ở sink test, xác minh:

- Một request tạo đúng số event dự kiến; input newline không tạo event giả.
- JSON log record vẫn parse được bằng parser thật của collector.
- Newline bên trong field được serializer encode theo JSON, không tạo record vật lý mới.
- CR, LF, NUL, tab và Unicode line separator được xử lý theo policy của log format.
- ANSI escape không thể điều khiển terminal viewer ngoài ý muốn.
- Event name, severity, timestamp, actor và request ID đến từ server/schema, không bị input ghi đè.
- Nội dung canary có thể được tìm kiếm hoặc đối chiếu theo representation đã chuẩn hóa.
- Không có token, cookie, password, secret hoặc raw file content trong log.
- Field và toàn event nằm trong byte limit; truncation được đánh dấu rõ.

Không chỉ kiểm tra logger mock. Cần có integration test ghi qua serializer và collector/agent test hoặc ít nhất parser thực tế được dùng ở production.

### 3.4. Structured logging

Ưu tiên API nhận object có cấu trúc và message template cố định:

```java
logger.warn("Upload rejected: requestId={}, reason={}",
        validatedRequestId, "unsupported_file_type");
```

Hoặc logger JSON:

```ts
logger.warn({
  event: "upload_rejected",
  requestId: validatedRequestId,
  reason: "unsupported_file_type",
  filename: safeFilenameForLog
}, "Upload rejected");
```

Ví dụ giả định logger serialize từng field an toàn. `safeFilenameForLog` phải được tạo theo policy field, redact/neutralize và giới hạn độ dài. Không đưa raw filename vào message template bằng phép nối chuỗi.

Tránh:

```ts
// Không an toàn: dữ liệu có thể tạo thêm dòng log.
logger.info("Login failed for " + usernameFromRequest);

// Không an toàn: serialize toàn bộ request có thể lộ secrets và payload lớn.
logger.error({ request: req, body: req.body });
```

Structured logging giảm nguy cơ log injection khi serializer đúng, nhưng không tự động bảo vệ mọi sink. Nếu collector chuyển JSON thành text, dashboard render field bằng HTML hoặc người vận hành copy vào terminal, mỗi sink cần encoding phù hợp.

## 4. Test redaction, truncation và log schema

Log injection thường đi kèm log flooding và data leakage. Kiểm thử nên bao gồm các lớp kiểm soát này.

### 4.1. Redaction

Tạo canary giả cho các loại secret:

- `Authorization` bearer token.
- Cookie/session value.
- Password và password reset token.
- API key hoặc secret field.
- Dữ liệu cá nhân không cần thiết cho event.

Assert rằng secret không xuất hiện trong message, structured fields, nested exception, stack trace hoặc log metadata. Redaction phải xảy ra trước khi dữ liệu được gửi tới collector; không phụ thuộc dashboard ẩn field sau khi index.

Ưu tiên không đưa secret vào logger. Regex redaction là lớp bổ sung vì secret có thể được encode, chia nhỏ, xuất hiện trong nested object hoặc thay đổi format.

### 4.2. Truncation

Kiểm tra field đúng giới hạn, vượt một byte, Unicode nhiều byte và chuỗi cực dài. Xác minh:

- Đếm byte UTF-8 thay vì chỉ dùng số ký tự.
- Không cắt đôi code point/surrogate pair.
- Có cờ `truncated` hoặc metadata tương đương.
- Identifier như request ID không bị truncate gây collision; giá trị sai grammar nên bị reject/omit.
- Event-level cap vẫn được áp dụng sau JSON serialization.
- Truncation không cắt raw JSON string làm record mất cú pháp.

### 4.3. Schema và field injection

Input không được tự tạo field mới hoặc ghi đè field do logger quản lý. Thử gửi object/JSON có property giống `level`, `timestamp`, `event`, `service`, `requestId` hoặc `actorId` nếu API có nhận object từ client.

Assert logger tạo schema từ field allowlist; client data được đặt trong field riêng, không merge trực tiếp vào event root. Không cho client quyết định severity, event type hoặc actor identity.

## 5. Test HTTP header injection

### 5.1. Xác định header được tạo từ input

Rà soát nơi ứng dụng phản chiếu hoặc chuyển đổi dữ liệu thành response header:

- `Location` cho redirect.
- `Content-Disposition` và filename khi download.
- `Set-Cookie` cho session/cookie.
- `X-Request-ID` hoặc correlation header.
- `Link`, `Warning` hoặc custom metadata header.
- Header do reverse proxy/gateway thêm từ upstream metadata.

Không cho phép input quyết định tùy ý header name. Header name phải là hằng số trong code hoặc cấu hình tin cậy. Header value cần validate theo grammar của header cụ thể.

### 5.2. Canary cho CR/LF

Trong test, tạo giá trị có CR, LF và cặp CRLF ở nhiều vị trí:

```text
safe-value\r\nX-Test-Injected: marker
safe-value\nX-Test-Injected: marker
safe-value\rX-Test-Injected: marker
prefix\r\nsuffix
```

Đây là giá trị kiểm thử cho ứng dụng test cục bộ. Không gửi payload này tới dịch vụ bên thứ ba hoặc production. Mục tiêu là xác nhận ứng dụng reject input hoặc xử lý theo contract trước khi tạo header.

### 5.3. Assertions trên response

Thu response từ HTTP client test hoặc raw test harness và xác minh:

- Header name chỉ thuộc tập header do ứng dụng dự kiến tạo.
- Không xuất hiện header canary ngoài ý muốn.
- Một request chỉ tạo một response theo protocol; không có response thứ hai bị chèn.
- Status line, header section và body boundary hợp lệ.
- Giá trị header không chứa CR, LF hoặc control character bị cấm.
- Framework rejection được chuyển thành lỗi API chung, không trả stack trace.
- `Location` chỉ trỏ tới scheme/host/path được policy cho phép.
- `Content-Disposition` có filename được encode theo chuẩn và không thể thêm header.
- `Set-Cookie` được tạo từ API cookie, với thuộc tính Secure/HttpOnly/SameSite phù hợp.

Kiểm tra header sau khi qua reverse proxy/gateway vì proxy có thể viết lại hoặc thêm header. Không chỉ assert object header trước khi server serialize.

## 6. Kiểm thử từng header sink

### 6.1. Location và redirect target

Không ghép chuỗi input trực tiếp vào `Location`. Parse redirect target, kiểm tra scheme/host/origin theo allowlist và tạo URL bằng thư viện chuẩn.

Test:

- Relative path hợp lệ.
- URL tuyệt đối cùng origin nếu contract cho phép.
- External host không nằm trong allowlist.
- Scheme không được phép.
- CR/LF và control character trong path/query.
- URL có percent-encoding, Unicode và delimiter.
- Redirect target dạng protocol-relative hoặc URL mơ hồ.

Assert rằng ứng dụng từ chối hoặc thay bằng đích mặc định an toàn; không phản chiếu raw input. Header `Location` phải được tạo bằng framework API, không nối vào raw response.

### 6.2. Content-Disposition và filename

Filename thường bắt nguồn từ upload hoặc document title. Không đặt filename thô vào header:

```java
// Không nối filename trực tiếp vào header.
response.setHeader("Content-Disposition",
        "attachment; filename=\"" + filename + "\"");
```

Dùng API/framework hỗ trợ tạo Content-Disposition và encoding filename theo chuẩn, ví dụ `filename` fallback và `filename*` cho Unicode. Trước khi tạo header, loại CR/LF/control characters, giới hạn độ dài và áp dụng filename policy. Storage path/object key không được đưa vào header.

Test filename chứa dấu nháy, dấu chấm phẩy, dấu gạch chéo, Unicode, CR/LF, NUL và chuỗi rất dài. Assert header vẫn parse được thành một Content-Disposition hợp lệ, filename không tạo header mới và response có `X-Content-Type-Options: nosniff` khi phù hợp.

### 6.3. Set-Cookie

Không tạo cookie bằng cách nối chuỗi từ input không tin cậy. Dùng cookie API của framework để quản lý value và thuộc tính.

Test:

- Cookie name là hằng số hợp lệ.
- Value được serialize theo quy tắc cookie; CR/LF bị reject.
- `Secure`, `HttpOnly`, `SameSite` và `Path` đúng policy.
- Domain/Path không lấy từ input tùy ý.
- Không có hai cookie ngoài ý muốn do input tạo.
- Session token không xuất hiện trong log hoặc error response.

Không phản chiếu một request header `Cookie` thành `Set-Cookie`. Cookie response phải được tạo từ session manager hoặc thành phần có thẩm quyền.

### 6.4. Correlation/custom headers

Correlation ID có thể được nhận từ trusted proxy hoặc do server sinh. Validate grammar và độ dài; không dùng raw request header trực tiếp làm response header.

Test ID chứa CR/LF, tab, Unicode ngoài grammar, chuỗi quá dài và duplicate header. Nếu invalid, sinh ID mới hoặc bỏ header theo policy. Không để client tự đặt `X-User`, `X-Role` hay custom identity header làm dữ liệu có thẩm quyền.

## 7. Kiểm tra framework và proxy

Framework hiện đại thường chặn CR/LF trong header value, nhưng hành vi có thể khác theo phiên bản, adapter, server và cách tạo response. Cần kiểm tra đúng stack production.

### 7.1. Framework API

- Dùng `setHeader`, response builder, cookie builder hoặc URI builder được framework cung cấp.
- Không ghi trực tiếp raw bytes vào socket để tạo header.
- Không dùng string concatenation cho `Location`, `Content-Disposition` hoặc `Set-Cookie`.
- Kiểm tra lỗi/exception khi framework từ chối header value; mapping phải trả response an toàn.
- Không để fallback handler cố gửi header chứa cùng giá trị lỗi.

### 7.2. Reverse proxy và gateway

Kiểm tra:

- Proxy có normalize hoặc reject response header chứa CR/LF không.
- Upstream header nào được forward, allowlist hay strip.
- Có thể có header trùng lặp hoặc tên header bị viết khác case không.
- Gateway có tạo `Location` hoặc `Set-Cookie` dựa trên upstream metadata không.
- Response splitting/corruption có được ghi nhận và connection được đóng khi cần không.
- CDN/cache không lưu response lỗi có header bị biến đổi ngoài ý muốn.

Không coi proxy là lớp sanitize duy nhất. Ứng dụng phải tạo response hợp lệ ngay từ đầu; proxy là lớp kiểm soát bổ sung.

### 7.3. HTTP/2 và HTTP/3

HTTP/2 và HTTP/3 dùng framing theo stream/frame thay vì cách phân tách response text HTTP/1.x. Điều này làm thay đổi biểu hiện của response splitting ở transport, nhưng không làm cho header value được phép chứa ký tự không hợp lệ. Header field vẫn phải tuân thủ quy tắc giao thức và các implementation thường từ chối control character.

Kiểm thử qua các protocol được hỗ trợ và đường downgrade/upgrade tại proxy. Không suy luận rằng HTTP/2 tự loại bỏ header injection ở ứng dụng hoặc ở hop HTTP/1.1 phía sau.

## 8. Test theo lớp: unit, integration và end-to-end

Một chiến lược hiệu quả có ba lớp:

| Lớp test | Điều xác minh | Ví dụ |
| --- | --- | --- |
| Unit | Helper/validator/serializer có đúng contract | CR/LF bị reject; filename builder trả giá trị hợp lệ; field truncation đúng byte. |
| Integration | Framework logger/HTTP server thực thi đúng | Log record parse được; response không có header canary. |
| End-to-end | Toàn tuyến qua proxy/collector/browser | Log ingest một event; response header sau proxy vẫn đúng; redirect/cache không bị thay đổi. |

### 8.1. Unit test log field

```java
@Test
void logFieldRejectsLineBreaks() {
    String input = "report.txt\r\nlevel=ERROR event=admin_login";

    String safe = logFieldPolicy.normalize(input);

    assertFalse(safe.contains("\r"));
    assertFalse(safe.contains("\n"));
    assertTrue(safe.length() <= LOG_FIELD_MAX_CHARS);
}
```

Unit test nên kiểm tra policy cụ thể của logger. Nếu structured logger serialize newline thành JSON escape, có thể giữ newline trong logical value nhưng phải assert physical output vẫn là một record hợp lệ. Không bắt buộc xóa newline ở mọi format nếu serializer xử lý đúng; điều quan trọng là không tạo record mới.

### 8.2. Integration test response header

```java
@Test
void rejectsFilenameContainingCrLf() throws Exception {
    String filename = "report.txt\r\nX-Test-Injected: marker";

    mockMvc.perform(get("/download").param("name", filename))
            .andExpect(status().isBadRequest())
            .andExpect(header().doesNotExist("X-Test-Injected"));
}
```

Test này minh họa policy reject filename không hợp lệ. Một endpoint có thể thay filename bằng tên server-generated thay vì trả 400; khi đó assertion phải xác minh header chỉ chứa tên được tạo và không có header canary. Không để test chỉ pass vì framework âm thầm bỏ header mà ứng dụng vẫn ghi log raw input.

### 8.3. Raw response inspection

Với integration test ở tầng HTTP, kiểm tra response sau serialization:

- Đọc status line và toàn bộ header fields.
- Xác nhận header names không trùng bất thường và không có field canary.
- Xác nhận phần body bắt đầu sau đúng header terminator.
- Xác nhận một request không tạo response thứ hai.
- Kiểm tra response qua proxy nếu production có proxy.

Không cần tạo payload khai thác phức tạp. Canary CR/LF đơn giản đủ để xác minh ứng dụng không cho input thay đổi cấu trúc response.

## 9. Fuzzing và property-based tests

Fuzzing có thể tìm trường hợp parser/serializer chưa được dự kiến. Chỉ chạy trên unit/integration test environment, dùng dữ liệu giả và giới hạn số vòng.

### 9.1. Log fuzz cases

Tạo chuỗi có tổ hợp:

- CR, LF, CRLF và nhiều newline liên tiếp.
- NUL, tab, backspace và control characters.
- Unicode line/paragraph separator.
- ANSI escape sequence.
- Dấu nháy, delimiter, backslash và ký tự JSON cần escape.
- Chuỗi rất dài và nhiều byte UTF-8.
- Nested array/object và key trùng.

Property mong đợi:

- Serializer luôn tạo record parse được.
- Không có input nào tạo thêm physical record ngoài số event do ứng dụng phát.
- Output không vượt field/event budget.
- Secret canary không xuất hiện ở sink.

### 9.2. Header fuzz cases

Tạo input với:

- CR/LF ở đầu, giữa, cuối giá trị.
- NUL và control character.
- Unicode và percent-encoded CR/LF.
- Dấu nháy, semicolon và separator trong filename/cookie.
- URL scheme/host bất thường.
- Chuỗi dài và Unicode normalization variants.

Property mong đợi:

- Header builder chỉ trả header hợp lệ hoặc từ chối input.
- Không có tên header do input tạo.
- Không có CR/LF trong serialized field value.
- Response parser đọc được đúng một response.
- Không có raw input trong header sau fallback.

Không dùng fuzz input làm giá trị header thật trong môi trường production; fuzz phải chạy trên fixture server cô lập.

## 10. Error handling khi phát hiện input không hợp lệ

Khi log field hoặc header value vi phạm policy:

- Reject field/request nếu giá trị là bắt buộc và không thể thay thế an toàn.
- Có thể bỏ field log tùy chọn hoặc thay bằng reason code/opaque ID.
- Với filename, có thể dùng tên server-generated nếu API contract cho phép.
- Không fallback sang raw value sau khi sanitizer/validator thất bại.
- Trả status phù hợp như 400/422 cho input không hợp lệ; không trả stack trace.
- Ghi security event bằng field allowlist và giá trị đã neutralize, không ghi chính payload nguy hiểm nguyên văn.

Tránh tạo vòng lặp: lỗi header dẫn tới exception; exception handler lại đưa raw exception message vào header hoặc log. Error handler cần dùng thông điệp cố định và logging policy an toàn.

## 11. Monitoring và evidence

Metric hữu ích:

- Số lần input bị reject vì CR/LF/control character.
- Số log field bị neutralize/truncate/drop.
- Số response header bị framework reject.
- Response serialization errors và connection aborts.
- Collector parse failures hoặc event count mismatch.
- Tỷ lệ 4xx theo route/error code, không gắn raw input vào label.

Log sự kiện bảo mật bằng event code hữu hạn, request ID và route template. Không ghi nguyên canary hoặc secret vào log production để chứng minh phát hiện.

Trong test report, lưu:

- Request fixture đã được redacted hoặc biểu diễn bằng escape sequence.
- Expected behavior và observed behavior.
- Framework/server/proxy version.
- Response header names/status và log record count.
- Kết quả parser/collector.
- Regression test ID.

Không lưu cookie, bearer token, raw request body hoặc dữ liệu cá nhân trong bằng chứng kiểm thử.

## 12. Lỗi kiểm thử thường gặp

| Lỗi | Vì sao chưa đủ | Cách cải thiện |
| --- | --- | --- |
| Chỉ test hàm sanitize | Bỏ sót logger/HTTP serializer thực tế. | Integration test qua framework và collector/server. |
| Chỉ tìm `\n` trong output | Không kiểm tra CR, Unicode separators, NUL hoặc ANSI escape. | Dùng test matrix control characters. |
| Dùng mock logger duy nhất | Không xác minh physical record và collector parsing. | Test serializer/agent/parser thật trong môi trường cô lập. |
| Chỉ kiểm tra response object trước khi serialize | Framework/proxy có thể thay đổi header. | Kiểm tra response sau serialization và qua proxy. |
| Chỉ test `Location` | Filename, cookie, correlation và custom header vẫn có thể lỗi. | Inventory và test từng header sink. |
| Tin framework luôn reject CR/LF | Adapter, middleware hoặc proxy khác có thể hành xử khác. | Khóa version và kiểm thử stack production. |
| Redact ở dashboard | Secret đã được gửi tới collector/index. | Redact trước khi phát log. |
| Truncate sau khi serialize JSON | Có thể làm record không parse được. | Giới hạn field trước serialization và event sau serialization. |
| Test bằng secret thật | Tạo rủi ro lộ dữ liệu trong log/report. | Dùng canary giả. |
| Chạy fuzz trên production | Có thể gây log flood hoặc response corruption. | Fuzz trong staging/test có giới hạn. |

## 13. Checklist review

- [ ] Đã inventory tất cả log sink: application, access, audit, security, worker, proxy và collector.
- [ ] Structured logger/serializer được dùng; không nối input thô thành log line.
- [ ] CR, LF, CRLF, NUL, tab, Unicode separators và ANSI escape có test.
- [ ] Một event không thể tạo thêm record giả; event JSON luôn parse được.
- [ ] Event name, severity, actor và request ID do server/schema quyết định.
- [ ] Field allowlist, byte limits, event limits và truncation marker được áp dụng.
- [ ] Secret/PII bị loại hoặc redact trước khi log được phát ra.
- [ ] Đã inventory header sinks: Location, Content-Disposition, Set-Cookie, correlation và custom headers.
- [ ] Header names là hằng số; input không thể chọn header name tùy ý.
- [ ] CR/LF/control characters bị reject hoặc xử lý theo policy trước khi tạo header.
- [ ] Redirect target được parse và allowlist; không phản chiếu URL tùy ý.
- [ ] Filename được tạo bằng API chuẩn, có giới hạn và hỗ trợ Unicode đúng; không chứa path.
- [ ] Cookie được tạo qua cookie API với thuộc tính bảo mật phù hợp.
- [ ] Framework rejection và error mapping không fallback sang raw input/exception.
- [ ] Response sau serialization và sau proxy không có header canary hoặc response splitting.
- [ ] HTTP/1.1 và các protocol/proxy downgrade được kiểm thử theo kiến trúc thực tế.
- [ ] Unit, integration và end-to-end tests bao phủ logger, collector, server và proxy.
- [ ] Fuzzing chỉ chạy trong môi trường test có giới hạn.
- [ ] Metrics không chứa raw input; evidence được redacted và dùng canary giả.

## Kết luận

Test log injection và header injection phải xác minh rằng dữ liệu không tin cậy không thể thay đổi cấu trúc log record hoặc HTTP response. Với log, dùng structured logging, serializer đúng format, schema allowlist, redaction và byte limits; kiểm tra CR/LF, control characters, Unicode separators và collector parsing. Với response header, dùng framework API, header name cố định, validate value theo từng loại header và reject CR/LF; đặc biệt kiểm tra redirect, filename và cookie. Unit test cần được bổ sung bằng integration/end-to-end test sau serialization và qua proxy. Dùng canary vô hại trong môi trường cô lập, giữ log/error response tối giản và không đưa secret hoặc raw payload vào bằng chứng.
