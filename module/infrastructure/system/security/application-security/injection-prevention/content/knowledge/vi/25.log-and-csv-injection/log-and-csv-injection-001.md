# Log injection: bảo vệ tính toàn vẹn bản ghi và đường xử lý nhật ký

## 1. Log injection là gì?

**Log injection** xảy ra khi dữ liệu không tin cậy đi vào hệ thống ghi nhật ký và được diễn giải như **cú pháp hoặc thông tin điều khiển của log**, thay vì chỉ là giá trị thuộc một sự kiện đã được ứng dụng xác định. Dạng phổ biến nhất là **log forging**: người gửi đưa ký tự xuống dòng vào một trường mà ứng dụng đang ghép trực tiếp vào log dạng văn bản, tạo cảm giác có thêm một hoặc nhiều sự kiện độc lập.

Ví dụ, một dịch vụ dự định ghi một dòng:

```text
2026-11-30T08:00:00Z WARN login_failed user=alice
```

Nếu `user` lấy từ request và được nối không kiểm soát vào log, một giá trị chứa carriage return và line feed (`CR`/`LF`) có thể khiến hệ thống giám sát, người trực vận hành hoặc chương trình phân tích hiểu sai số dòng và nguồn gốc sự kiện. Đây là rủi ro đối với **tính toàn vẹn của audit trail**, ngay cả khi ứng dụng không thực thi mã do người gửi cung cấp.

Trong chương **Log và CSV injection** của mô-đun **Injection Prevention**, log injection là ví dụ điển hình về ranh giới dữ liệu/cú pháp. Tương tự SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, lỗi xuất hiện khi dữ liệu không tin cậy có quyền ảnh hưởng đến một ngôn ngữ hoặc giao thức **ngoài vai trò dữ liệu dự kiến**. Tuy nhiên, cách phòng vệ của log khác SQL parameterization hoặc HTML escaping: cần bảo vệ **định dạng bản ghi, schema sự kiện, đường truyền và các công cụ sử dụng log về sau**.

Khái niệm thường được liên hệ với **CWE-117 – Improper Output Neutralization for Logs**. Không nên đồng nhất nó với mọi lỗ hổng của thư viện logging; việc một logger ghi nội dung có kiểm soát kém và việc một thư viện cũ thực thi lookup/code không an toàn là hai nhóm vấn đề khác nhau.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Nhận diện nguồn input không tin cậy trong HTTP, message queue, database và hệ thống tích hợp.
2. Giải thích cách `CR`, `LF`, ký tự điều khiển hoặc terminal escape ảnh hưởng đến log text.
3. Phân biệt **log message**, **log event**, **log record boundary** và **log viewer**.
4. Áp dụng structured logging với event name cố định và trường dữ liệu được serialize đúng định dạng.
5. Sử dụng logger có placeholder mà không nhầm nó với biện pháp bảo vệ tuyệt đối chống log forging.
6. Thiết kế xử lý log text cũ theo hướng bảo toàn dữ liệu, encode các ký tự có khả năng đổi cấu trúc.
7. Bảo vệ log collector, dashboard, search, export và các đường xử lý thứ cấp.
8. Viết unit/integration test xác nhận một input không thể tạo bản ghi giả hoặc qua mặt correlation/authorization.

## 2. Mô hình đe dọa: từ input đến audit trail

Log thường được ghi bởi server nhưng **một phần nội dung bên trong** lại bắt nguồn từ user, thiết bị, service khác hoặc nội dung mà server vừa xử lý.

Các nguồn ít tin cậy bao gồm:

- Username, email, tên file, tên tài nguyên, tham số tìm kiếm, mô tả lỗi từ request.
- HTTP method, URL path/query, header `User-Agent`, `Referer`, `X-Forwarded-For` hoặc ID do client tự khai.
- Giá trị trong cookie, JSON body, XML payload, CSV import, queue message hoặc webhook.
- Error text từ API đối tác, database hoặc thư viện; một thông báo lỗi có thể chứa dữ liệu gốc từ request.
- Trường trong database vốn được nhập bởi user trước đó (**second-order log injection**).
- Output của worker, command, build log hoặc response LLM; không mặc định tin nội dung chỉ vì đến từ một service nội bộ.

### Ranh giới dữ liệu và cấu trúc log

```mermaid
flowchart TD
    A["HTTP / DB / queue / API ngoài"] --> B["Validation + authorization"]
    B --> C["Tạo event có schema và tên cố định"]
    C --> D["Structured logger / serializer"]
    D --> E["Một bản ghi JSON/structured event"]
    E --> F["Collector và parser"]
    F --> G["Storage + access control"]
    G --> H["Dashboard / search / alert / CSV export"]
    A -.->|"Tránh nối trực tiếp vào prefix/format/record boundary"| E
    H --> I["Escape hoặc validate theo sink cuối"]
```

Điều ứng dụng thường muốn ghi là:

```json
{
  "event": "login_failed",
  "result": "DENIED",
  "username": "alice",
  "request_id": "req-42"
}
```

Trong trường hợp này, `event` và `result` do **logic server** quyết định. `username` có thể do người dùng cung cấp, nhưng chỉ được xem là **field value**. Người dùng không được tạo ra bản ghi có event type `login_succeeded` hoặc thay `result` thành `ALLOWED` chỉ bằng cách đưa cú pháp log vào `username`.

**Nguyên tắc:** log phản ánh những điều server thực sự quan sát hoặc quyết định; không nhận tuyên bố “đã xác thực thành công” từ dữ liệu user rồi ghi như một kết quả xác thực có thẩm quyền.

## 3. Cơ chế log forging qua CR/LF

### 3.1. Cách một trường biến thành hai dòng

Mẫu Java sau **không an toàn** nếu log backend xuất ra dạng text nhiều dòng và không neutralize control characters:

```java
// KHÔNG AN TOÀN: rawUserName có thể chứa ký tự xuống dòng.
logger.warn(
    "login_failed username=" + rawUserName +
    " source=web"
);
```

Giả sử `rawUserName` là chuỗi gồm một tên và một dòng giả:

```text
rawUserName (hiển thị các ký tự điều khiển để dễ thấy):
alice\r\n2026-11-30T08:00:01Z INFO login_succeeded username=admin
```

Nếu logger và collector xử lý line break như ranh giới bản ghi, kết quả trong text log có thể trông như:

```text
2026-11-30T08:00:00Z WARN login_failed username=alice
2026-11-30T08:00:01Z INFO login_succeeded username=admin source=web
```

Bản ghi thứ hai **không phải một sự kiện đăng nhập thành công**. Nó chỉ là dữ liệu được user gửi, nhưng có thể được người đọc hoặc công cụ downstream hiểu thành một event hợp lệ.

Ví dụ trên dùng dữ liệu giả và thông báo không có side effect. Không cần thử bằng tài khoản production hay log hệ thống thực để xác định lỗi thiết kế.

### 3.2. Các ký tự đặc biệt cần phân biệt

| Ký tự/nhóm | Ví dụ biểu diễn | Ảnh hưởng có thể xảy ra |
| --- | --- | --- |
| Line feed | `\n` / U+000A | Tách bản ghi trong định dạng mỗi dòng một event. |
| Carriage return | `\r` / U+000D | Trở về đầu dòng; tùy terminal/viewer có thể ghi đè phần hiển thị. |
| CRLF | `\r\n` | Delimiter phổ biến của dòng văn bản. |
| Tab | `\t` / U+0009 | Dịch cột trong log dùng tab làm delimiter. |
| Null | `\0` / U+0000 | Gây sai lệch với một số parser/thư viện xử lý chuỗi. |
| Escape | U+001B | Khởi đầu một số chuỗi điều khiển terminal như ANSI CSI. |
| Backspace | U+0008 | Có thể thay đổi cách hiển thị trong terminal. |
| Unicode separators | U+0085, U+2028, U+2029 | Một số renderer/parser xem như ngắt dòng hoặc đoạn. |
| Delimiter riêng | `|`, `,`, `=`, `:` | Có thể tạo sai cột/key-value nếu format text tự chế không escape đúng. |
| Unicode bidi controls | Một số code point điều khiển hướng chữ | Có thể làm người xem hiểu nhầm thứ tự hiển thị, tùy viewer. |

Không phải mọi ký tự đều được mọi log backend xem là delimiter. Chính sách phải dựa trên **định dạng thực sự được collector/viewer sử dụng**. Với structured JSON, `\n` trong một string được serializer escape; với format syslog/text hoặc TSV tự chế, các quy tắc có thể khác.

### 3.3. Vì sao log injection ảnh hưởng nhiều hơn việc “log xấu”?

Một bản ghi bị giả mạo hoặc hiển thị sai có thể:

1. Gây cảnh báo giả hoặc che một sự kiện thật trong điều tra sự cố.
2. Làm hệ thống thống kê số lần đăng nhập thất bại, HTTP 5xx hoặc truy cập bị cấm tính sai.
3. Gây sai lệch correlation giữa user ID, request ID, IP và event.
4. Thay đổi quyết định của hệ thống tự động nếu nó dựa vào text log như nguồn dữ liệu không được kiểm chứng.
5. Gây tác động khi xuất log ra dashboard HTML, terminal, spreadsheet hoặc truy vấn tìm kiếm.
6. Làm khó phân tích pháp chứng nếu giá trị gốc bị xóa hoặc log chỉ lưu một chuỗi text không có schema.

**Giới hạn:** log injection không tự đồng nghĩa attacker có thể xóa log bất biến hay sửa event đã được server ký. Mức độ rủi ro phụ thuộc hệ thống ghi, retention, quyền truy cập, collector và ứng dụng tiêu thụ log.

## 4. Bề mặt tấn công ở từng tầng logging

### 4.1. Appender dạng plain text

Nhiều appender dùng pattern như:

```text
%d{ISO8601} %-5level [%thread] %logger - %msg%n
```

Nếu `%msg` chứa line break, một **logical logging call** có thể chiếm nhiều **physical lines**. Collector cấu hình “mỗi dòng là một bản ghi” có thể tách chúng thành nhiều event.

### 4.2. Log dạng key-value tự chế

```js
// KHÔNG AN TOÀN: rawUserAgent có thể chứa delimiter của format.
const line =
  "event=request_received|user_agent=" + rawUserAgent +
  "|status=200";
```

Nếu parser downstream tách `|` và `=`, người dùng có thể ảnh hưởng tới số field hoặc giá trị được suy diễn. Thay vì tự viết định dạng phân tách chuỗi, dùng schema và serializer có hỗ trợ escape.

### 4.3. JSON Lines và multiline collection

JSON Lines/NDJSON thường dùng **mỗi dòng là một JSON object**. Một JSON serializer đúng chuẩn sẽ escape CR, LF và nhiều ký tự control **bên trong string field**, giúp không làm vỡ ranh giới bản ghi. Tuy nhiên:

- Collector phải parse đúng **JSON object mỗi dòng**, không phải regexp đoán level/timestamp từ message.
- Nếu appender thêm một prefix text trước JSON, cấu hình parser phải biết prefix đó hoặc nên bỏ prefix để xuất JSON Lines thực sự.
- Nếu ứng dụng tự nối JSON string bằng `+` thay vì serializer, dấu quote/backslash/newline vẫn có thể làm sai cấu trúc.
- Stack trace có thể nhiều dòng trong format text; với JSON, nên serialize `stack_trace` như **một field** nếu thật sự cần và đã redaction.
- Một collector bật multiline heuristic có thể gộp nhầm các dòng hoặc để dữ liệu user can thiệp ranh giới; kiểm tra cấu hình thật.
- Trước khi lưu, một proxy/shipper hoặc viewer có thể decode/format lại string; cần test cả pipeline.

### 4.4. Sink hiển thị và xuất dữ liệu

Log có thể được hiển thị trong terminal, trang quản trị, SIEM dashboard, email cảnh báo, báo cáo PDF hoặc file CSV. Tại mỗi điểm, **ngôn ngữ và parser lại thay đổi**.

Dữ liệu an toàn trong một JSON string không mặc nhiên an toàn nếu chương trình sau đó:

- đưa chuỗi trực tiếp vào `innerHTML`;
- ghép vào một URL để điều hướng;
- dùng như truy vấn SQL/DSL tìm kiếm log;
- ghi thành một ô CSV được mở bằng spreadsheet;
- chèn vào command line của công cụ hỗ trợ điều tra.

Đây là **second-order injection**: log lưu dữ liệu rồi một hệ thống thứ hai diễn giải dữ liệu theo cú pháp mới. Phòng vệ ở đầu nguồn và ở **sink cuối** có vai trò riêng.

## 5. Chiến lược ưu tiên: structured logging với schema rõ ràng

### 5.1. Event cố định, dữ liệu nằm ở field

Thay vì dựng câu văn từ dữ liệu gốc:

```text
"User " + username + " failed to login from " + clientIp
```

Hãy tạo một **event có tên do server quyết định**:

```json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "level": "WARN",
  "event": "authentication_failed",
  "actor_id": "usr_42",
  "client_ip": "192.0.2.10",
  "reason_code": "BAD_CREDENTIALS",
  "request_id": "req_123",
  "display_name": "alice"
}
```

Đặc điểm của thiết kế:

- `timestamp` đến từ đồng hồ server hoặc timestamp đáng tin cậy được đánh dấu nguồn.
- `event`, `level`, `reason_code` được chọn từ tập trạng thái **do code quyết định**, không phải trường text user tùy ý.
- `actor_id` lấy từ principal đã xác thực; nếu chưa xác thực, ghi là `anonymous` hoặc nullable theo schema, không lấy khẳng định identity từ client.
- `client_ip` có thể đến từ kết nối hoặc header qua trusted proxy chain; không tin `X-Forwarded-For` trừ khi proxy configuration xác thực được.
- `display_name` chỉ là dữ liệu hiển thị; nếu chứa ký tự điều khiển, nó vẫn là **giá trị của đúng một field**.
- `request_id` và correlation IDs cần được tạo/validate theo định dạng rõ ràng; không để raw header quyết định metadata tin cậy.

### 5.2. Mẫu schema bảo mật cho audit event

| Field | Nguồn tin cậy | Chính sách |
| --- | --- | --- |
| `event_type` | Hằng số/enum từ code | Không lấy từ request. |
| `outcome` | Kết quả server thực sự quyết định | Không copy từ lời khai client. |
| `time_utc` | Đồng hồ server | Có định dạng chuẩn; lưu thêm trace metadata nếu cần. |
| `request_id` | Server phát hoặc validate nghiêm | ID không chứa delimiter/control; giới hạn độ dài. |
| `principal_id` | Identity layer | Không dùng display name làm khóa bảo mật. |
| `tenant_id` | Context đã xác thực | Kiểm tra phân quyền, không nhận từ arbitrary text. |
| `source_ip` | Connection/trusted proxy | Phân biệt client-declared và observed value. |
| `user_input_excerpt` | Dữ liệu không tin cậy | Chỉ ghi khi cần; giới hạn kích thước, serialize, redaction. |
| `error_code` | Enum từ app | Không dùng nguyên raw exception làm event label. |
| `schema_version` | Code phát hành | Hỗ trợ collector và migration. |

**Structured logging không đồng nghĩa “mọi nội dung đều đáng tin”**. Nó giúp tách trường dữ liệu khỏi cấu trúc log, nhưng vẫn cần giới hạn kích thước, phân quyền, bảo vệ dữ liệu nhạy cảm, schema validation và cấu hình appender/collector chính xác.

### 5.3. Bảo toàn nội dung thô và biểu diễn an toàn

Nếu cần điều tra một chuỗi có newline, **đừng âm thầm xóa hết newline rồi làm mất chứng cứ**. Một JSON serializer có thể ghi giá trị logic nguyên vẹn trong string field, nhưng escape nó ở **biểu diễn trên đĩa**, ví dụ:

```json
{"event":"input_rejected","field":"display_name","value":"alice\r\nFAKE EVENT"}
```

Đây là **một dòng JSON hợp lệ** với sequence `\r` và `\n` trong string JSON; khi parse, giá trị logic vẫn chứa CR và LF. Người xem dashboard phải hiển thị nó như dữ liệu, không tự chia thành event mới.

Nếu không được phép lưu raw input vì quyền riêng tư, có thể lưu **một excerpt có giới hạn** và metadata phục vụ chẩn đoán; không coi log là nơi lưu toàn bộ request body.

## 6. Java với SLF4J: parameterized logging và structured fields

### 6.1. Tránh phép nối và format string do user điều khiển

Đoạn Java:

```java
// KHÔNG NÊN: tạo message tự do bằng cách nối raw input.
logger.warn("Login failed, username=" + rawUsername);
```

Nên chuyển sang message template **cố định**:

```java
logger.warn(
    "Authentication failed for username={}",
    rawUsername
);
```

Cách này tách **mẫu message** khỏi **argument** ở API, giảm lỗi định dạng tùy ý và tạo thuận lợi cho xử lý structured fields. Nhưng **chưa đủ để chặn log forging** nếu appender format text vẫn chèn raw newline trong argument vào `%msg`.

**Cần hai quyết định riêng:**

1. **Message template cố định/structured API**: tránh để raw input quyết định cách tạo thông điệp.
2. **Output layout/encoder an toàn**: đảm bảo field value được escape/serialize trước khi tới collector hoặc viewer.

### 6.2. SLF4J 2.x fluent API

Khi dự án sử dụng SLF4J 2.x, API `addKeyValue` có thể dùng để gắn field riêng:

```java
// Giả định dự án đang dùng SLF4J 2.x.
logger.atWarn()
    .addKeyValue("event_type", "authentication_failed")
    .addKeyValue("reason_code", "BAD_CREDENTIALS")
    .addKeyValue("request_id", validatedRequestId)
    .addKeyValue("username", rawUsername)
    .log("Authentication attempt denied");
```

**Điểm cần kiểm tra:** `addKeyValue` không tự bảo đảm output là JSON an toàn. Appender/layout thực tế phải được cấu hình để serialize các field thành **structured event** đúng chuẩn, ví dụ JSON encoder được duy trì theo version của logging stack. Nếu layout in field bằng một format text tự chế, CR/LF từ `rawUsername` vẫn có thể xuất hiện nguyên vẹn.

Cũng phải đảm bảo `validatedRequestId` là ID đã được app kiểm soát; không biến một header client thành correlation ID đáng tin chỉ vì nó đã vào `addKeyValue`.

### 6.3. Demo Java: một JSON object từ event data

Ví dụ với Jackson (thư viện được khai báo riêng trong dự án):

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

public final class AuditEventJson {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static String failedLogin(
            String validatedRequestId,
            String rawUsername
    ) throws JsonProcessingException {
        if (validatedRequestId == null ||
            !validatedRequestId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid request ID");
        }

        // Ứng dụng cần áp giới hạn ký tự/độ dài trước khi ghi.
        String displayValue = rawUsername == null ? "" : rawUsername;

        Map<String, Object> event = new LinkedHashMap<>();
        event.put("time_utc", Instant.now().toString());
        event.put("event_type", "authentication_failed");
        event.put("outcome", "DENIED");
        event.put("request_id", validatedRequestId);
        event.put("username", displayValue);

        return MAPPER.writeValueAsString(event);
    }
}
```

`ObjectMapper.writeValueAsString` serialize dấu quote, backslash và control characters theo JSON, chứ **không nối các field thành chuỗi log tự chế**. Với input có `\r\n`, JSON string output chứa các escape sequences, không có physical line break từ giá trị đó.

**Giới hạn của ví dụ:**

- Hàm này **chỉ trả về chuỗi JSON**, không thay thế cấu hình **JSON appender** trong production. Nếu ghi vào log text có prefix hoặc appender không cấu trúc, phải kiểm thử pipeline thực.
- Đừng tự append thêm raw field sau JSON serialization.
- Nếu người gửi được phép nhập chuỗi rất dài, cần giới hạn trước khi serialize và log; demo chưa có quota cho `rawUsername`.
- Sự kiện đăng nhập thất bại không nên ghi mật khẩu, token hoặc thông tin xác thực nhạy cảm dù serializer có encode đúng.
- `ObjectMapper` phải được quản lý dependency và cấu hình nhất quán; output JSON không tự bảo vệ dashboard HTML hoặc CSV export.

## 7. Java: khi bắt buộc xuất log một dòng văn bản

Không phải hệ thống nào cũng chuyển ngay sang structured logging. Với **legacy text line logs**, tối thiểu cần encode dữ liệu không tin cậy để chúng **không thay đổi ranh giới dòng hoặc terminal presentation**.

### 7.1. Helper mã hóa ký tự điều khiển cho field text

```java
public final class SafeLogText {
    private SafeLogText() {}

    public static String singleLine(
            String value,
            int maxCodePoints
    ) {
        if (value == null) return "(null)";
        if (maxCodePoints < 1 || maxCodePoints > 1024) {
            throw new IllegalArgumentException("Invalid limit");
        }

        StringBuilder out = new StringBuilder();
        int consumed = 0;

        for (int offset = 0; offset < value.length();) {
            if (consumed == maxCodePoints) {
                out.append("...(truncated)");
                break;
            }

            int cp = value.codePointAt(offset);
            offset += Character.charCount(cp);
            consumed++;

            switch (cp) {
                case '\r' -> out.append("\\r");
                case '\n' -> out.append("\\n");
                case '\t' -> out.append("\\t");
                case 0x1B -> out.append("\\u001B");
                case 0x2028 -> out.append("\\u2028");
                case 0x2029 -> out.append("\\u2029");
                default -> {
                    if (Character.isISOControl(cp)) {
                        out.append(String.format("\\u%04X", cp));
                    } else {
                        out.appendCodePoint(cp);
                    }
                }
            }
        }

        return out.toString();
    }
}
```

Cách dùng với **message template cố định**:

```java
logger.warn(
    "authentication_failed username={} request_id={}",
    SafeLogText.singleLine(rawUsername, 128),
    validatedRequestId
);
```

Helper này:

- Biểu diễn CR, LF, tab, ESC và một số line separators bằng **ký tự in được**.
- Có giới hạn số code points để không ghi cả megabyte dữ liệu vào một event.
- Không tự cấp quyền ghi hay đọc audit logs cho người dùng.
- Phục vụ **single-line text field**, **không phải JSON encoder, HTML sanitizer hay CSV formula neutralizer**.
- Có thể cần xử lý Unicode bidi controls theo **viewer policy**, đồng thời giữ thông tin chẩn đoán thích hợp.

**Lưu ý về tính nguyên vẹn:** helper trên có hành vi **truncation**, nên không dùng kết quả của nó làm **bản sao dữ liệu gốc duy nhất** cho điều tra pháp chứng. Nếu cần, lưu bằng chứng riêng trong kho hạn chế quyền, có retention và audit; log text chỉ chứa excerpt an toàn cùng event ID tham chiếu.

### 7.2. Tại sao không chỉ xóa `\n`?

```java
// Không khuyến nghị làm phòng vệ tổng quát.
String normalized = rawInput.replace("\n", "");
```

Vấn đề:

1. `\r` vẫn có thể tác động đến một số viewer hoặc terminal.
2. Còn các control characters và Unicode separators khác.
3. Việc xóa ký tự làm mất ý nghĩa của dữ liệu gốc và khó phân biệt “không có newline” với “newline đã bị xóa”.
4. Nếu log xuất sang JSON/HTML/CSV, quy tắc neutralization sẽ khác.
5. Một chuỗi nhiều dòng hợp lệ (ví dụ thông báo lỗi) nên được **serialize vào một field**, không nhất thiết bị xóa nội dung.

Cách tốt hơn là **structured event + serializer**. Nếu legacy buộc phải dùng text logs, dùng encoder theo định dạng cuối cùng và kiểm thử trên appender thực.

## 8. Python: JSON formatter và một sự kiện mỗi dòng

Thư viện chuẩn Python `logging` hỗ trợ message formatting bằng placeholder. Nhưng formatter text mặc định có thể đưa newline của `record.getMessage()` ra log nguyên vẹn. Ví dụ dưới dùng **formatter JSON** để serialize một event thành một dòng:

```python
import json
import logging
import sys
from datetime import datetime, timezone

class JsonLineFormatter(logging.Formatter):
    def format(self, record):
        event = {
            "time_utc": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "event": getattr(record, "event_type", "application_log"),
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
        }
        return json.dumps(
            event,
            ensure_ascii=True,
            separators=(",", ":"),
        )

handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonLineFormatter())

logger = logging.getLogger("security.audit")
logger.setLevel(logging.INFO)
logger.handlers.clear()
logger.addHandler(handler)
logger.propagate = False

def log_denied_request(raw_path: str, request_id: str):
    if len(raw_path) > 256:
        raw_path = raw_path[:256] + "...(truncated)"
    logger.warning(
        "Denied path=%s",
        raw_path,
        extra={
            "event_type": "request_denied",
            "request_id": request_id,
        },
    )
```

Ví dụ sử dụng `json.dumps` nên newline trong `raw_path` được escape trong JSON string. `ensure_ascii=True` còn biểu diễn các ký tự Unicode ngoài ASCII bằng escape sequences; điều này dễ kiểm soát cho đường log line thuần nhưng có thể làm giảm khả năng đọc trực tiếp. Khi triển khai, có thể chọn một serializer/encoder tiêu chuẩn được duy trì thay vì tự viết formatter, miễn là vẫn có **schema** và **one-event-per-record**.

**Giới hạn cần bổ sung trong production:**

- Validate `request_id` theo schema, không tin arbitrary header; gắn với request context đáng tin.
- `raw_path` có thể chứa credential/query bí mật; áp chính sách redaction trước log.
- Đoạn demo chỉ cắt theo độ dài Python string, không phải quota chính xác của bytes UTF-8 và không thay giới hạn tổng event.
- Nếu logging thêm exception stack trace hoặc message từ external library, JSON formatter cần xử lý riêng bằng field đã giới hạn; không tùy tiện đưa mọi `record.__dict__` vào output.
- Nếu stdout bị wrap bằng runtime/collector khác, phải kiểm tra JSON Lines sau khi thu thập, không chỉ Python string trước khi gửi.

### Placeholder Python không giải quyết mọi rủi ro

```python
# Tốt hơn việc để raw dữ liệu điều khiển format string:
logger.warning("Login failed username=%s", raw_username)

# Không nên dùng raw string như format template:
logger.warning(raw_username, other_value)
```

Trong lời gọi thứ hai, nội dung message template bị người gửi kiểm soát; tùy logger/args, việc định dạng có thể gây lỗi hoặc kết quả khó đoán. Kể cả với lời gọi thứ nhất, **log text output vẫn có thể chứa newline** nếu formatter không encode.

## 9. Node.js: tạo JSON Lines bằng serializer, không nối chuỗi JSON

Với Node.js, một hàm ghi event tối giản có thể dùng `JSON.stringify` thay vì tự tạo JSON từ input:

```js
function writeAuditEvent({ eventType, requestId, userInput }) {
  const ALLOWED_EVENTS = new Set([
    "request_denied",
    "authentication_failed",
  ]);

  if (!ALLOWED_EVENTS.has(eventType)) {
    throw new Error("UNKNOWN_EVENT_TYPE");
  }
  if (typeof requestId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(requestId)) {
    throw new Error("INVALID_REQUEST_ID");
  }
  if (typeof userInput !== "string") {
    throw new Error("INVALID_USER_INPUT");
  }

  // Không ghi raw input không giới hạn vào log.
  const excerpt = Array.from(userInput).slice(0, 160).join("");

  const event = {
    time_utc: new Date().toISOString(),
    event_type: eventType,
    request_id: requestId,
    input_excerpt: excerpt,
  };

  // JSON.stringify xử lý CR/LF/control trong field value.
  // Escape thêm các Unicode separators có thể làm lệch hiển thị
  // ở một số pipeline text.
  const line = JSON.stringify(event)
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029")
    .replace(/\u0085/g, "\\u0085");

  process.stdout.write(line + "\n");
}
```

Trong ví dụ này, `eventType` vẫn được nhận dưới dạng argument để tiện thử, nhưng **caller phải lấy nó từ logic server**. Một API public không được phép nhận nguyên `eventType` từ request rồi tuyên bố đã có sự kiện bảo mật tương ứng.

**Lưu ý:** `process.stdout.write` có thể chịu backpressure; hệ thống high-throughput nên dùng logger/transport chuẩn có quản lý queue, drop policy và metrics, không lấy hàm demo trên làm logging framework production. Sự kiện cũng cần giới hạn tổng byte, chống rò rỉ PII và chính sách retention phù hợp.

### JSON string không phải một command hoặc template

Không đưa output event vừa serialize vào `eval`, template compiler, shell command hoặc dynamic query. Nó chỉ là **dữ liệu log**. Nếu cần tìm kiếm event, dùng API truy vấn được tham số hóa và có scope theo tenant/role.

## 10. MDC, correlation ID và metadata giả mạo

**Mapped Diagnostic Context (MDC)** và các cơ chế request context giúp đính kèm request ID, tenant ID, trace ID và principal với nhiều log trong cùng request. Rủi ro phát sinh khi ứng dụng lấy **raw header** hoặc dữ liệu chưa xác thực rồi gắn nhãn như metadata có thẩm quyền.

Ví dụ không an toàn về tính đáng tin của metadata:

```java
// Không nên tin raw X-User-Id do client gửi.
MDC.put("principal_id", request.getHeader("X-User-Id"));
```

Một giá trị ở `principal_id` có thể bị user tự khai, và downstream analytics lại xem nó như identity xác thực.

Thiết kế tốt hơn:

```java
String principalId = authenticatedPrincipal.getId();
String requestId = validatedOrGeneratedRequestId;

try {
    MDC.put("principal_id", principalId);
    MDC.put("request_id", requestId);

    logger.info("Request processed");
} finally {
    MDC.remove("principal_id");
    MDC.remove("request_id");
}
```

Với stack request context hiện đại, dùng scope API và propagation được framework hỗ trợ, tránh tự chuyển MDC sang async task mà thiếu cleanup. MDC thường gắn với thread/context; **rò rỉ MDC qua thread pool** có thể khiến log của request sau mang metadata của request trước.

### Các điểm kiểm tra

- `principal_id` chỉ từ authentication layer.
- `tenant_id` chỉ từ context đã xác minh và có kiểm tra quyền.
- Trace/request ID do server sinh, hoặc nhận từ upstream proxy đáng tin rồi validate format/length.
- Không cho user override field `level`, `event_type`, `outcome`, `time_utc` hay audit sequence.
- Nếu log nhận IP từ header proxy, chỉ tin các hop/proxy được định nghĩa trong cấu hình.
- Dọn context sau request/job; test concurrency để phát hiện trộn metadata.

Structured logging bảo vệ schema **chỉ khi ứng dụng không coi field từ client là sự thật có thẩm quyền**.

## 11. Dữ liệu nhạy cảm và log volume: an toàn cú pháp chưa đủ

Một log JSON hoàn toàn đúng cấu trúc vẫn có thể vi phạm bảo mật nếu ghi **mật khẩu, access token, session cookie, private key, thông tin thanh toán hoặc PII không cần thiết**.

### Nguyên tắc minimization

1. **Log sự kiện, không dump toàn bộ request:** ghi `event_type`, mã lỗi, duration, request ID và những field phục vụ điều tra đã duyệt.
2. **Không ghi secret:** luôn redaction các trường credential/token. Không chờ encoder “bảo vệ” vì escaping không bảo mật nội dung.
3. **Giới hạn kích thước:** một user field nên có quota theo code points/bytes; tổng event và tốc độ log cũng cần hạn mức.
4. **Tách dữ liệu bằng chứng:** nếu cần bảo toàn raw payload, lưu ở kho riêng đã phân quyền, mã hóa và có retention phù hợp; log chỉ giữ reference/metadata.
5. **Sử dụng code/enum cho lỗi:** tránh đẩy exception message gốc chứa raw SQL, path hoặc request body vào log công khai.
6. **Không để log tạo DoS:** tránh format string quá lớn, số field không giới hạn hoặc vòng lặp log theo từng byte dữ liệu lỗi.
7. **Giới hạn quyền đọc log:** dashboard/collector/log storage là tài sản nhạy cảm, cần RBAC/tenant isolation, audit và retention.

### Mẫu sự kiện hữu ích cho incident response

```json
{
  "event_type": "input_rejected",
  "reason_code": "INVALID_DISPLAY_NAME",
  "request_id": "req_42",
  "field_name": "display_name",
  "input_length": 432,
  "input_excerpt": "alice\\r\\n...",
  "outcome": "DENIED"
}
```

Đây là một ví dụ minh họa schema. Nếu `input_excerpt` chứa hai ký tự backslash và `r`, `n`, chúng là **biểu diễn đã neutralize**; nếu cần lưu giá trị gốc chứa CR/LF trong JSON, serializer sẽ xử lý escape mà không đổi logical value. Phải xác định rõ **excerpt đã biến đổi** hay **raw logical string** để người điều tra không nhầm.

## 12. Log collector, parser, SIEM và dashboard

Giải pháp không dừng ở `logger.info(...)`. Log đi qua nhiều hệ thống, và **mỗi bước có thể tái diễn giải nội dung**.

### 12.1. Chọn contract định dạng giữa app và collector

Với JSON Lines:

- Mỗi event là một JSON object serialized bằng thư viện chuẩn.
- Một event nằm trên **một physical line** ở transport hỗ trợ line delimiting.
- Collector dùng JSON parser, không dùng regexp “đoán” `timestamp level message` từ nội dung text.
- Có `schema_version`/`event_type` được allowlist để consumer biết cách giải mã.
- Parse error được đo đếm và xử lý; không tự cho log không hợp lệ trở thành event audit có thẩm quyền.
- Nếu hệ thống còn text stack traces nhiều dòng, cấu hình multiline rules tách biệt khỏi dòng JSON audit để tránh gộp nhầm.

### 12.2. HTML dashboard: escape đúng context

Nếu dashboard render `event.message`, không dùng:

```js
// KHÔNG AN TOÀN nếu message là dữ liệu log không tin cậy.
messageCell.innerHTML = event.message;
```

Dùng text binding:

```js
messageCell.textContent = event.message;
```

Nếu cần link tới request details, tạo URL từ request ID đã validate và route cố định. **Không coi JSON parsing hoặc neutralize CR/LF là HTML sanitization**. Dữ liệu log có thể chứa markup không tin cậy; log viewer là một ứng dụng web riêng có khả năng bị DOM XSS.

### 12.3. Terminal và control sequences

Một terminal log viewer có thể hiển thị raw ESC/ANSI sequences như lệnh đổi màu, di chuyển con trỏ hoặc thay cách hiển thị. Trước khi đưa dữ liệu user ra terminal, renderer cần **escape/hiển thị literal** các control sequences theo chính sách riêng.

JSON serializer thường escape các ký tự control C0 trong JSON source, nhưng nếu UI parse JSON rồi in lại field raw, nguy cơ hiển thị khó hiểu quay trở lại. Cần test cả **raw log file** và **sau khi viewer decode**.

### 12.4. Log search và export CSV

- Tìm kiếm log bằng SQL hoặc search DSL phải dùng API query/binding và scope theo quyền, không nối raw search text thành truy vấn.
- Nếu export log ra CSV mở bằng spreadsheet, một ô bắt đầu bằng ký tự như `=`, `+`, `-`, `@` có thể bị ứng dụng spreadsheet diễn giải như công thức tùy định dạng/locale/ứng dụng. Đây là **CSV/formula injection** ở sink khác, không thể ngăn chỉ bằng JSON escaping.
- Nếu tạo CSV, cần dùng writer đúng RFC 4180/định dạng tương ứng để quote delimiter/newline, **và** chính sách chống formula injection riêng theo trình đọc mục tiêu.
- Một giá trị đã được sửa để an toàn cho terminal không được xem là tự động an toàn cho HTML, SQL hoặc CSV.

Log pipeline là chuỗi nhiều trust boundary; **kiểm tra đầu cuối** quyết định hiệu quả thực tế.

## 13. Tính toàn vẹn audit trail ngoài encoding

Neutralize ký tự điều khiển giúp bảo vệ **record boundary**, nhưng không giải quyết trường hợp user có thể xóa log, sửa server timestamp hoặc truy cập storage trái quyền.

Một hệ thống audit cần cân nhắc thêm:

- **Append-only/immutable storage** khi phù hợp yêu cầu, kèm retention và delete policy đã phê duyệt.
- Truy cập ghi/đọc riêng biệt, không để application user thường xóa/ghi đè log lịch sử.
- Đồng bộ thời gian và lưu timezone rõ ràng; khi cần, có sequence/correlation ID từ server.
- Transport tin cậy giữa app và collector; dùng authentication/TLS và kiểm soát quyền theo môi trường.
- Giám sát thiếu log, gap sequence, parser errors, log drops và storage capacity.
- Đảm bảo log của tenant A không xuất hiện trong dashboard tenant B.
- Không dựa vào **log text do client tự nộp** làm bằng chứng server đã thực hiện một hành động.
- Ký/hash-chain nếu threat model cần chống sửa sau ghi, với quản lý khóa/rotation riêng.

**Phân biệt:** chống log injection bảo vệ cách data đi vào record; các biện pháp audit integrity bảo vệ sự kiện sau khi được ghi và trong quá trình lưu/chuyển. Hai nhóm bổ sung nhau.

## 14. Testing: chứng minh một input không tạo hai sự kiện

Một bộ test tốt nên đo cả **dạng vật lý** được ghi ra transport và **dạng logic** sau collector parse.

### 14.1. Ma trận kiểm thử

| Ca kiểm thử | Dữ liệu thử | Kết quả kỳ vọng |
| --- | --- | --- |
| Giá trị bình thường | `alice` | Event đúng schema, đúng username. |
| LF | `alice\nFAKE_EVENT` | Đúng **một** record; newline nằm trong field value dưới dạng escape. |
| CRLF | `alice\r\nINFO success` | Không phát sinh record audit mới. |
| Carriage return | `alice\rADMIN` | Không thay hiển thị prefix của log text viewer. |
| Tab và delimiter | `a\tb|level=ERROR` | Không tạo field `level` mới; vẫn là user data. |
| Null/control | Chuỗi có `\0` hoặc `\u001B` | Serializer/renderer neutralize hoặc từ chối theo policy. |
| ANSI escape | ESC + `[31m` trong field | Terminal viewer không tự đổi màu/di chuyển con trỏ. |
| Unicode separators | U+0085, U+2028, U+2029 | Không phân tách event ở parser/transport. |
| Bidi controls | Ký tự điều khiển hướng văn bản | Viewer hiển thị/đánh dấu theo policy, không che event metadata. |
| Dấu quote/backslash | `"` và `\` | JSON serialization hợp lệ, parse round-trip đúng. |
| JSON-looking text | `{"level":"ERROR"}` | Chỉ là field value, không thay event level. |
| Log-looking text | Chuỗi có timestamp/level giả | Không tạo logical event thứ hai. |
| Event type raw | Caller yêu cầu `event=login_succeeded` | API không cho thay event do server quyết định. |
| Request ID sai format | `req\nx` | Bị validate hoặc thay bằng server ID. |
| Principal giả | Header `X-User-Id: admin` | Không biến thành principal xác thực. |
| Exception message | Text lỗi từ API chứa newline | Nằm trong field riêng có quota/redaction. |
| Giá trị rất dài | Text vượt giới hạn | Truncate/reject theo policy; không gây log flooding. |
| Secret trong input | Token hoặc password giả | Không lộ vào log; redaction áp dụng trước ghi. |
| Concurrent request | Nhiều request với MDC riêng | Không rò tenant/principal/request ID giữa luồng. |
| Collector JSON parse | Một JSON event trên stdout | Collector nhận đúng một event và field value. |
| Multiline heuristic | Stream có stack trace | Không gộp/chép nhầm event security. |
| Dashboard | Value chứa markup giả | Render bằng text, không tạo HTML element. |
| Log search | Query text chứa ký tự đặc biệt | Search engine dùng binding/escape đúng DSL. |
| CSV export | Cell bắt đầu bằng `=1+1` | Chính sách CSV formula injection được áp ở export. |
| Second-order | Giá trị nhập ở DB rồi được log qua worker | Vẫn được serialize/neutralize tại sink. |
| Transport failure | Queue/appender đầy | Drop/retry/alert theo policy, không giả tạo kết quả audit. |
| Clock metadata | Client gửi thời gian giả | Event server time không bị override. |
| Integration audit | Test request login bị từ chối | Chỉ một `authentication_failed` đúng outcome. |

### 14.2. JUnit 5: kiểm tra round-trip của JSON event

Với `AuditEventJson` ở mục 6, ta có thể kiểm tra:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class AuditEventJsonTest {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    @Test
    void newlineInputStaysInsideOneJsonEvent() throws Exception {
        String raw = "alice\r\n2026-11-30T08:00:01Z INFO success";

        String line = AuditEventJson.failedLogin("req_123", raw);

        // JSON line có escape sequences, không chứa line break
        // vật lý do dữ liệu input tạo ra.
        assertFalse(line.contains("\r"));
        assertFalse(line.contains("\n"));

        JsonNode event = MAPPER.readTree(line);
        assertEquals("authentication_failed",
            event.get("event_type").asText());
        assertEquals("DENIED",
            event.get("outcome").asText());
        assertEquals(raw,
            event.get("username").asText());
    }

    @Test
    void requestIdCannotChangeRecordBoundary() {
        assertThrows(
            IllegalArgumentException.class,
            () -> AuditEventJson.failedLogin(
                "req_1\nFAKE", "alice"
            )
        );
    }
}
```

Điểm then chốt: một JSON string chứa `\\r` và `\\n` là **escape sequences trong source**; khi parse, field `username` lại có CR/LF như dữ liệu logic ban đầu. Test không chỉ xác nhận “không có newline” mà còn chứng minh **event_type/outcome không đổi**.

**Giới hạn:** helper sinh JSON đúng không có nghĩa appender của production đã bật JSON Lines. Cần integration test với logging config thực và collector; nếu formatter thêm prefix/raw suffix, các ký tự hoặc pipeline có thể hoạt động khác.

### 14.3. Pytest cho formatter JSON

```python
import json
import logging

def test_json_formatter_keeps_one_record():
    record = logging.LogRecord(
        name="security.audit",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="Denied username=%s",
        args=("alice\r\nFAKE EVENT",),
        exc_info=None,
    )
    record.event_type = "authentication_failed"
    record.request_id = "req_123"

    line = JsonLineFormatter().format(record)

    assert "\r" not in line
    assert "\n" not in line

    event = json.loads(line)
    assert event["event"] == "authentication_failed"
    assert event["request_id"] == "req_123"
    assert "alice\r\nFAKE EVENT" in event["message"]
```

Test này chỉ đánh giá formatter. Một integration test nên ghi qua `StreamHandler`/transport thật và parse output theo cấu hình collector. Nếu formatter bị áp vào sai handler hoặc logger propagation làm ghi bản thứ hai ở format text, test unit trên formatter sẽ không phát hiện.

### 14.4. Test bảo vệ terminal và dashboard

- Render một event field chứa ESC và Unicode separators qua terminal viewer trong môi trường mô phỏng, xác nhận output không đổi presentation ngoài chủ đích.
- Render text chứa `<b>fake</b>` qua log dashboard, xác nhận DOM không có phần tử `b` mới do field.
- Thử link từ log message tới request detail bằng ID bị sửa, xác nhận route được dựng từ validated ID.
- Kiểm tra định dạng export CSV trên spreadsheet client mục tiêu, không suy ra an toàn chỉ từ JSON Lines.

## 15. Review static và những điểm gọi logger dễ bỏ sót

Các dấu hiệu cần tìm trong code review (tùy ngôn ngữ/framework):

| Dấu hiệu | Câu hỏi cần trả lời |
| --- | --- |
| `logger.info("..." + request.getParameter(...))` | Raw input có thể đổi ranh giới line không? |
| `logger.error(rawMessage)` | Message template có bị dữ liệu ngoài điều khiển không? |
| `logger.warn("...", rawException.getMessage())` | Formatter/encoder có neutralize newline và redaction không? |
| `MDC.put("tenant_id", request.getHeader(...))` | Metadata có được xác thực/validate trước khi gắn không? |
| `console.log(rawJsonString)` | Đang ghi JSON object hay string tự chế, có prefix khác không? |
| `appendToAuditFile(csvRow)` | File log text/CSV có delimiter và formula injection không? |
| `String.format(untrustedTemplate, ...)` | Có để user quyết định format string hoặc số placeholder không? |
| `logViewer.innerHTML = message` | Dashboard có DOM XSS từ log nội dung ngoài không? |
| `parseLogLineWithRegex(line)` | Dữ liệu có thể bắt chước timestamp/level/event boundary không? |
| `batchUploadLogs(rawLogLines)` | Client có được giả mạo audit event như server event không? |

**Cần truy vết data flow**, không kết luận chỉ từ tên API. Một `logger.info("{}")` với appender được cấu hình JSON đúng khác một logger text format chèn raw newline. Ngược lại, một thư viện “structured logger” vẫn có thể bị dùng sai nếu developer tự tạo message JSON bằng phép nối chuỗi rồi ghi như raw line.

### Đặc biệt: log framework vulnerability khác log injection

Một số lỗ hổng lịch sử của logging framework (ví dụ tính năng lookup được khai thác trong các phiên bản bị ảnh hưởng) có thể dẫn đến hậu quả nghiêm trọng hơn log forging. **Nâng cấp thư viện lên bản đã vá, tắt tính năng nguy hiểm và rà cấu hình** là yêu cầu riêng; không dùng việc escape CR/LF làm bằng chứng đã vá lỗ hổng thư viện. Cũng không suy ra một phiên bản thư viện bị ảnh hưởng chỉ từ việc ứng dụng có ghi log.

## 16. Quy trình xử lý khi phát hiện log forging trong hệ thống

1. **Tái hiện với dữ liệu giả trên môi trường cô lập.** Dùng `alice\r\nFAKE EVENT` hoặc text chứa một timestamp giả, không thao tác audit log production.
2. **Xác định log sink và parser thật.** Ghi lại logger, appender/layout, collector agent, stream transport, dashboard và export.
3. **Phân biệt logical event và physical line.** Kiểm tra một lệnh logging call bị chia thành mấy dòng và collector tạo mấy record.
4. **Tìm nguồn input.** Header/query/body/DB/error text nào dẫn đến field bị ảnh hưởng? Có dữ liệu lưu trữ rồi job nền đưa vào log không?
5. **Sửa ở contract sự kiện.** Dùng event type/level do server định nghĩa, field được schema hóa và JSON/structured serializer; nếu legacy text log thì dùng encoder single-line theo sink.
6. **Rà metadata/authorization.** Principal, tenant, request ID và outcome có thể bị client tự khai hoặc trộn giữa request không?
7. **Kiểm tra downstream.** Dashboard, search, export và alert có đang parse text thay vì structured fields hoặc render HTML raw không?
8. **Thêm regression test** với CR, LF, Unicode separators, ANSI ESC, multiline stack, nhiều request đồng thời và dữ liệu second-order.
9. **Đánh giá integrity lịch sử.** Nếu log đã có record giả, cần đánh dấu khả năng nhiễm bẩn và đối chiếu nguồn audit độc lập trước khi sử dụng làm chứng cứ.
10. **Theo dõi sau sửa.** Quan sát parser errors, event counts, log volume, alert mismatch và behavior sau deployment.

Không nên “vá” bằng cách blacklist một chuỗi `login_succeeded` hay một timestamp giả cụ thể. Attacker không cần dùng đúng từ khóa đó; lỗi gốc là **record boundary do input điều khiển**.

## 17. Những hiểu lầm thường gặp

- **“Log chỉ là text, không có injection.”** Text log có delimiter; collector/dashboard là các parser với schema và hành vi riêng.
- **“Chỉ khi có JavaScript mới là injection.”** Log forging có thể gây sai lệch điều tra dù không chạy code.
- **“Dùng logger placeholder là đủ chống CRLF.”** Placeholder tách format khỏi args ở API; layout text vẫn có thể in newline raw.
- **“JSON.stringify/json.dumps xong thì toàn bộ pipeline an toàn.”** Collector hoặc viewer có thể decode rồi đưa vào sink khác; secret cũng không được bảo vệ chỉ bằng JSON escaping.
- **“Xóa `\n` là đủ.”** `\r`, ANSI ESC, Unicode separators, delimiter và downstream context còn tồn tại.
- **“Không thấy log giả trong console nghĩa là parser không nhận.”** Có thể console/viewer đã format lại; cần test file/raw transport và collector.
- **“Structured logs tự xác minh danh tính.”** Field `principal_id` vẫn sai nếu lấy từ header không đáng tin.
- **“Ghi toàn bộ request giúp điều tra dễ hơn.”** Có thể làm lộ token/PII hoặc gây DoS; ghi dữ liệu tối thiểu có mục đích.
- **“Đã sanitize khi lưu database thì không cần kiểm tra khi ghi log.”** Sink log và schema có quy tắc riêng; dữ liệu lưu vẫn ít tin cậy.
- **“Log body hợp lệ là đủ để hệ thống cảnh báo tin.”** Cần kiểm tra event source, schema, quyền và tính toàn vẹn.
- **“CSP giúp bảo vệ log injection.”** CSP có thể hỗ trợ log dashboard web trước một số XSS nhưng không bảo vệ record boundaries trong appender.
- **“CSV export là cùng quy tắc với JSON log.”** Spreadsheet formula semantics khác JSON string escaping.
- **“Log4Shell và CRLF log forging là cùng một lỗi.”** Đây là các vấn đề có nguyên nhân/khắc phục khác nhau; phải vá và cấu hình framework riêng.
- **“Một test formatter PASS chứng minh production PASS.”** Appender, propagation, shipper, collector và viewer phải được kiểm tra toàn tuyến.
- **“Chỉ cần log bị từ chối thì không còn forensic evidence.”** Cần thiết kế log đủ thông tin, bảo toàn ý nghĩa và phân quyền dữ liệu gốc khi cần.

## 18. Checklist triển khai và code review

1. Mọi trường log có thể nhận dữ liệu từ user, request header/query/body, database, queue, API đối tác hoặc LLM đã được xác định chưa?
2. Event type, outcome, severity, server timestamp, principal và tenant có được server xác định thay vì copy từ client không?
3. Có đang nối raw data vào log prefix, message format, delimiter hoặc bản ghi key-value text tự chế không?
4. Với audit/security events, có ưu tiên **structured logging/JSON appender** và schema cố định không?
5. Log serializer có escape CR, LF, quote, backslash và control characters phù hợp định dạng không?
6. Collector có parse đúng JSON Lines/event format, không đoán event boundary từ nội dung message không?
7. Nếu bắt buộc dùng text logs, có encoder **single-line field** với chính sách Unicode/control và quota không?
8. Có phân biệt giá trị raw logic trong JSON với excerpt đã neutralize/truncated cho viewer không?
9. Request ID, trace ID và các field MDC có được validate/cấp bởi thành phần đáng tin, đồng thời cleanup đúng scope/async không?
10. Có loại mật khẩu, token, cookie, private key và thông tin nhạy cảm không cần thiết khỏi log trước khi ghi không?
11. Input length, tổng event bytes, concurrency, buffer/backpressure, log rate và retention có policy rõ ràng không?
12. Dashboard có render log message như text hoặc HTML đã sanitize đúng sink; không dùng `innerHTML` trực tiếp không?
13. Search/query log có binding/escaping theo DSL, còn export CSV có kiểm soát formula injection riêng không?
14. Hệ thống audit có RBAC, append-only/retention, transport integrity và cảnh báo log drop/parser error không?
15. Test đã bao phủ CR/LF, Unicode separators, ANSI ESC, delimiter, JSON round-trip, fake timestamp, multiline stack và request/tenant concurrency chưa?
16. Có integration test chạy qua **logger → appender → collector → storage → viewer/export** thật không?
17. Có kiểm tra trường hợp dữ liệu lưu DB rồi được job nền ghi log (second-order) không?
18. Có phân biệt yêu cầu vá lỗ hổng logging framework với yêu cầu neutralize log data không?
19. Nếu phát hiện log bị nhiễm bẩn, quy trình điều tra có đối chiếu audit trail độc lập và ghi rõ mức độ tin cậy của chứng cứ không?

**Nguyên tắc cốt lõi:** **log event là cấu trúc do hệ thống quyết định; dữ liệu user chỉ được tồn tại trong các field có giới hạn**. Hãy sử dụng structured logging và serializer đúng chuẩn, giữ event type/outcome/identity tách khỏi raw input, neutralize control characters khi còn dùng text logs, và kiểm tra toàn bộ pipeline từ appender đến dashboard/CSV export. Điều cần chứng minh là **một input có thể chứa dấu xuống dòng, nhưng không thể tạo ra một sự kiện audit giả được hệ thống tin là thật**.
