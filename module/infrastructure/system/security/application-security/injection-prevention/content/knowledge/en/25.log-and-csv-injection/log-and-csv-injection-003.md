# Escape newline trong log: bảo toàn ranh giới sự kiện và ngăn log forging

## 1. Vấn đề cốt lõi: dữ liệu không được trở thành cấu trúc log

**Log injection** xuất hiện khi dữ liệu chưa tin cậy được đưa vào log theo cách cho phép nó **thay đổi cấu trúc bản ghi hoặc ý nghĩa mà người/công cụ đọc log nhìn thấy**. Một trường hợp đặc trưng là **log forging qua newline**: nội dung do người dùng kiểm soát chứa ký tự xuống dòng, khiến một sự kiện thực bị trình bày như nhiều dòng hoặc nhiều sự kiện giả.

Ví dụ, một ứng dụng ghi:

```text
2026-11-30T08:00:00Z WARN login failed: user=<username>
```

Nếu `username` là chuỗi chứa ký tự xuống dòng thực và đoạn text trông như bản ghi khác, một log dạng text thuần có thể hiển thị:

```text
2026-11-30T08:00:00Z WARN login failed: user=guest
2026-11-30T08:00:00Z INFO admin-login succeeded
```

Dòng thứ hai **không nhất thiết là sự kiện hệ thống thật**. Nó có thể chỉ là phần sau ký tự newline trong giá trị `username` của **một** request. Nếu người vận hành, bộ gom log hoặc SIEM dựa vào **mỗi dòng = một sự kiện**, dữ liệu có thể bị hiểu sai thành sự kiện thành công, gây nhiễu điều tra hoặc làm giảm tính tin cậy của audit.

Trong mô-đun **Injection Prevention**, đây là ví dụ về ranh giới dữ liệu–cú pháp: dữ liệu người dùng vốn phải là **giá trị của một field** nhưng lại được trình bày như **ranh giới giữa các records**. Nó liên quan đến SQL injection, shell injection, template injection và XSS về mặt nguyên lý, nhưng cách khắc phục **phải đúng với ngữ cảnh log**; SQL parameterization và HTML escaping không tự bảo vệ các dòng log.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa ký tự CR/LF thực, chuỗi hiển thị `\r`/`\n`, JSON escaping và ranh giới log events.
2. Nhận diện log forging, log injection và giả mạo audit event thông qua input từ HTTP, queue, DB hoặc hệ thống ngoài.
3. Thiết kế **structured logging** với schema cố định, JSON serialization và định dạng JSON Lines/NDJSON nhất quán.
4. Escape newline và control characters đúng cách khi **bắt buộc** ghi log dạng text từng dòng.
5. Phân biệt an toàn biểu diễn log với **logging bí mật**, log integrity, quyền đọc/ghi và tác động của SIEM pipelines.
6. Viết negative tests kiểm tra input không tạo bản ghi giả, không làm vỡ parser và không lộ dữ liệu nhạy cảm.
7. Phân biệt **log injection** với **CSV formula injection**, dù hai loại có thể gặp nhau khi xuất log sang bảng tính.

## 2. CR, LF, CRLF và các ký tự làm rối log

Trong môi trường thông dụng:

| Ký tự | Mã/biểu diễn thường gặp | Ý nghĩa liên quan |
| --- | --- | --- |
| Line feed (LF) | U+000A, byte `0A`, trong chuỗi code `\n` | Kết thúc dòng ở nhiều hệ Unix và log files |
| Carriage return (CR) | U+000D, byte `0D`, trong chuỗi code `\r` | Trở về đầu dòng; có thể làm log hiển thị khác, hoặc tham gia CRLF |
| CRLF | Byte `0D 0A`, trong code `\r\n` | Dấu kết thúc dòng trong HTTP/1.x và nhiều định dạng text |
| Horizontal tab | U+0009, `\t` | Có thể làm sai cách căn cột, cắt field hoặc hiển thị |
| NUL | U+0000, `\0` | Một số công cụ xử lý text/binary đặc biệt |
| Escape (ESC) | U+001B, `\x1b` | Có thể bắt đầu ANSI/terminal control sequences |
| Next line (NEL) | U+0085 | Một số môi trường nhận diện như ký tự xuống dòng |
| Line separator | U+2028 | Có thể ảnh hưởng việc tách dòng/hiển thị Unicode |
| Paragraph separator | U+2029 | Có thể ảnh hưởng hiển thị và xử lý đoạn |

**Phải phân biệt hai dạng**:

```text
Hai ký tự được in ra: \n         (dấu backslash và chữ n)
Một ký tự newline thực: U+000A   (line break trong giá trị)
```

Nếu một log formatter biểu diễn newline thực thành hai ký tự `\n` khi ghi ra file, một sự kiện có thể vẫn nằm trên **một physical line**. Nếu chương trình chỉ nối chuỗi raw và ghi xuống file, newline thực có thể trở thành **dấu kết thúc event** mà công cụ phía sau nhận thấy.

**Không dùng chỉ LF làm mô hình đầy đủ.** Nhiều log viewers, terminals và text pipelines xử lý CR hoặc các Unicode line separators khác nhau. Vì vậy một hệ thống muốn **một physical line cho một event** cần xác định rõ **định dạng file và các control characters bị cấm hoặc được escape**; không chỉ thêm `.replace("\n", "\\n")` tùy tiện.

### Minh họa bằng Python

```python
literal = r"guest\nINFO admin-login succeeded"
newline = "guest\nINFO admin-login succeeded"

assert len(literal) > len(newline)
assert "\n" not in literal
assert "\n" in newline
print(repr(newline))  # Thấy cách biểu diễn có \n, không ghi thẳng dòng giả.
```

Ví dụ là phép thử **biểu diễn string**. `repr` hữu ích khi xem trong debug, nhưng **không phải giao thức logging chuẩn**, không tự kiểm tra secret, log schema hoặc cấu trúc của một pipeline SIEM.

## 3. Log forging hoạt động như thế nào?

Giả sử một ứng dụng có:

```python
import logging

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")

def login_failed_unsafe(username: str) -> None:
    logging.warning("login failed for user=%s", username)
```

Cách dùng placeholder `%s` trên đây có ưu điểm không ghép chuỗi trước khi formatting; nhưng **logging.Formatter mặc định của Python không tự JSON-escape newline bên trong `username`**. Do đó:

```python
login_failed_unsafe("guest\nINFO admin-login succeeded")
```

có thể dẫn tới hai dòng hiển thị trong một file log text, dù chương trình **chỉ gọi logging một lần**.

Điểm quan trọng: **parameterized logging không đồng nghĩa newline-safe logging**. Trong Python logging, placeholders chủ yếu cung cấp lazy formatting và hợp đồng template. Trong SLF4J/Logback, placeholders cũng không đảm bảo mọi console/file pattern layout đều escape newline như JSON serializer. Phải kiểm tra **formatter/encoder ở sink**, nơi một event được serialize.

```mermaid
flowchart TD
    A["Input: username / user-agent / error text"] --> B["Logging API nhận một event"]
    B --> C{"Formatter và encoder?"}
    C -->|"Plain text + raw user value"| D["Newline trở thành line break"]
    D --> E["Line-oriented collector chia thành nhiều events"]
    E --> F["Giả mạo severity, timestamp hoặc nội dung"]
    C -->|"Structured event + JSON encode"| G["Newline thuộc JSON string value"]
    G --> H["Một JSON record theo framing đã định"]
```

### Các hậu quả thực tế

- **Giả mạo sự kiện:** tạo dòng trông như `INFO`/`WARN`/`ERROR` hoặc trạng thái đăng nhập khác.
- **Làm sai điều tra:** ẩn mối liên hệ giữa input của attacker với hành động thực.
- **Nhiễu cảnh báo:** tạo nhiều dòng giả hoặc gây parser errors, ảnh hưởng SIEM dashboards.
- **Sai metric/billing/audit:** tăng số lần đếm hoặc làm mất event khi pipeline phân tích sai.
- **Tác động hiển thị terminal:** control sequences có thể làm thay đổi cách màn hình hiển thị.
- **Tấn công nhiều bước:** nội dung log được xuất sang CSV, HTML dashboard hoặc truy vấn khác với parser riêng.

**Không tự kết luận rằng log forging tạo được quyền admin hoặc RCE.** Thông thường nó thao túng **bằng chứng/hiển thị/giám sát**, không thay đổi authentication state. Mức độ phụ thuộc vào việc log được dùng như bằng chứng pháp lý, input cho automation, cache/alert source hay quy trình vận hành.

## 4. Các nguồn input và log sinks dễ gặp

| Nguồn dữ liệu | Ví dụ field | Điểm cần cảnh giác |
| --- | --- | --- |
| HTTP query/path | Search term, filename, redirect parameter | Parser có thể URL-decode input trước logging |
| HTTP headers | `User-Agent`, `Referer`, `X-Request-ID` | Client có thể kiểm soát giá trị; không dùng raw field làm trusted metadata |
| Authentication | Username, email, account label | Log thất bại login là mục tiêu forging hay gặp |
| File upload | Original filename, display title | Có thể chứa newline/Unicode, metadata do user chọn |
| Database | Comment, nickname, mô tả đơn hàng | Lưu bằng prepared SQL không làm text đáng tin |
| Queue/webhook | Error message, event description | Dữ liệu do đối tác/client khác khởi tạo |
| AI/LLM output | Tóm tắt sự cố, tool result, tài liệu được trích | Model output có thể mang chỉ thị hoặc newline từ nguồn bên ngoài |
| Exception | Error message lấy từ upstream | Raw stack trace có thể nhiều dòng; tách stack field và user fields |
| Shell/process output | stdout/stderr của chương trình con | Có thể chứa ANSI escapes, multiline, secrets |

Các **log sinks** bao gồm: console, file `.log`, JSONL/NDJSON, syslog, journald, event collectors, OpenTelemetry logs, cloud logging, SIEM, data lake, CSV export và dashboard. Mỗi nơi có **framing và encoder riêng**.

Ví dụ Docker/container logs có thể xử lý stdout thành records theo dòng; nếu ứng dụng in một chuỗi chứa newline, collector có thể lưu **nhiều record** tùy driver/config. Trái lại, nếu ứng dụng gửi event có thuộc tính typed qua protocol structured, collector có thể giữ multiline string trong cùng một event. **Không giả định rằng một logger API structured sẽ đảm bảo mọi exporter downstream tiếp tục giữ ranh giới đó**; cần test đường thực tế.

## 5. Ba ranh giới độc lập: sự kiện, field và đường xuất log

1. **Event boundary:** một lời gọi log hoặc một hành động nghiệp vụ phải tương ứng với một event, không biến thành hai records vì newline.
2. **Field boundary:** user chỉ kiểm soát **giá trị** như `userName`, không được tùy ý ghi đè `level`, `timestamp`, `actorId`, `isAdmin` hay `eventType`.
3. **Export/consumer boundary:** một event an toàn trong JSON vẫn có thể mất an toàn khi được xuất như HTML, CSV spreadsheet, shell command hoặc query language nếu không encode đúng **ngữ cảnh mới**.

```text
Input chưa tin cậy
     ↓
Schema và data minimization
     ↓
Logging API: cố định event type + keys
     ↓
Encoder: JSON/field-specific escaping
     ↓
Framing: 1 record/event (ví dụ JSON Lines)
     ↓
Collector / parser / storage / SIEM
     ↓
Dashboard, alert, export CSV hoặc audit view
```

**Đừng thay event type bằng raw user text.** Ví dụ một người dùng có thể nhập `"admin.login.success"` làm username, nhưng log phải ghi rõ `eventType = "auth.login.failed"` do code đặt. Nếu event name hoặc severity được tạo từ request body không có policy, ta đã trao **quyền điều khiển metadata** cho user ngay cả khi newline được escape hoàn hảo.

## 6. Tại sao log text dạng nhiều dòng có thể làm hỏng điều tra?

Một số logs **cố ý** có nhiều dòng, chẳng hạn Java stack traces, SQL explain plans hoặc exception chain. Điều đó không đồng nghĩa chúng bị injection; nhưng nó đòi hỏi **framing có chủ đích**.

Ví dụ:

```text
2026-11-30T08:00:00Z ERROR request failed requestId=req_123
java.lang.IllegalStateException: example
    at example.Service.run(Service.java:42)
    at example.Api.handle(Api.java:18)
```

Trong nhiều công cụ, đây có thể là **một logical event** kèm stack trace. Nếu collector chia theo line mà không có multiline parsing, nó có thể ghi thành bốn records. Một attacker không cần gây exception; chỉ cần một text field đa dòng cũng có thể tạo bản ghi giả.

### Ưu tiên cấu trúc thay vì heuristic ghép dòng

Một log JSON Lines có thể biểu diễn stack trace như **một string field có ký tự `\n` được escape**. Collector đọc một dòng JSON và lấy metadata từng field. Đây thường là thiết kế dễ kiểm thử hơn việc đoán các dòng bắt đầu bằng timestamp hay bắt đầu bằng `at ` rồi ghép lại. Nếu hệ thống hiện tại bắt buộc dùng multiline stack traces, cần cấu hình parser theo đúng formatter, giới hạn buffer/time window và kiểm thử khi input user chứa những tiền tố trông giống timestamp.

**Tính toàn vẹn log không chỉ là “mỗi dòng một event”.** Hệ thống nghiêm ngặt còn cần identity của nguồn, clock/time policy, quyền append-only, kiểm soát sửa/xóa, retention và đôi khi integrity signing. Newline escaping bảo vệ **biểu diễn**, không chứng minh log chưa từng bị người có quyền ghi sửa đổi.

## 7. Giải pháp ưu tiên: structured logging với JSON serialization

**Structured logging** nghĩa là mỗi event có một schema gồm các field riêng: `timestamp`, `level`, `eventType`, `requestId`, `actorId`, `outcome` và những dữ liệu nghiệp vụ cần thiết. **Dữ liệu chưa tin cậy chỉ được đặt trong giá trị field**, còn metadata quan trọng được tạo từ code hoặc thành phần có thẩm quyền.

Ví dụ một logical event:

```json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "level": "WARN",
  "eventType": "auth.login.failed",
  "requestId": "req-17",
  "username": "guest\nINFO admin-login succeeded",
  "outcome": "DENY"
}
```

Ở JSON text trên, chuỗi `\n` trong `username` là biểu diễn escape, **không phải một dòng log thực** nếu được serialize đúng. JSON parser đọc lại giá trị thành một chuỗi có newline, nhưng nó vẫn nằm trong **field username**; không thể biến thành `eventType` thứ hai.

### JSON Lines/NDJSON: một document JSON trên một physical line

Trong nhiều hệ thống ghi stdout/file, có thể dùng **một object JSON được serialize trên một dòng**, theo sau bởi `\n` do logger tự thêm để kết thúc event:

```text
{"level":"WARN","eventType":"auth.login.failed","username":"guest\nINFO admin-login succeeded"}
{"level":"INFO","eventType":"service.ready","service":"api"}
```

Trong hai dòng trên, ký tự `\n` nằm **bên trong chuỗi JSON đã escape**, không phải byte newline tách log event. **Chính serializer xác định ranh giới giữa field value và JSON syntax**; việc nối raw `username` vào một chuỗi trông giống JSON không phải structured logging an toàn.

### Những yêu cầu để JSON logging thực sự đạt mục tiêu

1. **Tạo object/event có key từ code**, không nhận một map từ client rồi coi tất cả là audit metadata.
2. **Serialize bằng thư viện JSON chính thống**; không tự xây `{"username":"..."}` bằng string concatenation.
3. **Đặt framing rõ ràng**: JSON Lines khi collector đọc theo dòng, hoặc event protocol có record boundaries nếu dùng exporter khác.
4. Kiểm tra formatter/encoder xử lý newline, CR, dấu nháy, backslash, control characters và Unicode hợp lý.
5. **Giới hạn field lengths và số fields** để tránh log flooding, metric cardinality và resource exhaustion.
6. **Tách stack trace** hoặc các field nhiều dòng qua JSON encoding, không ghép raw message bên ngoài JSON.
7. **Kiểm thử collector cuối tuyến**: một event từ app không biến thành nhiều events ở sidecar, agent, SIEM hoặc data lake.

Structured logging **không có nghĩa** mọi giá trị đã “an toàn” cho HTML/CSV/shell. Khi một dashboard render string dưới dạng HTML hoặc xuất sang bảng tính, cần tiếp tục xử lý theo **đích sử dụng mới**.

## 8. Python: JSON event trên một dòng thay vì formatter text raw

### Ví dụ đơn giản với JSON serializer

```python
import json
import sys
from datetime import datetime, timezone

def log_login_failure(username: str, request_id: str) -> None:
    if not isinstance(username, str) or not isinstance(request_id, str):
        raise TypeError("INVALID_LOG_FIELD")

    # Event name, level và outcome do code quyết định.
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": "WARN",
        "eventType": "auth.login.failed",
        "requestId": request_id,
        "outcome": "DENY",
        "username": username[:120],
    }
    line = json.dumps(event, ensure_ascii=True, separators=(",", ":"))
    sys.stdout.write(line + "\n")

log_login_failure("guest\nINFO admin-login succeeded", "req-17")
```

`json.dumps` sẽ encode newline/CR/dấu nháy trong chuỗi JSON thành escape sequences. `ensure_ascii=True` còn escape nhiều ký tự Unicode thành `\uXXXX`, giúp định dạng log chỉ chứa ASCII trong ví dụ; không phải lúc nào cần bật nó, nhưng có ích khi đi qua các pipeline xử lý dòng hoặc terminal khác nhau. Giới hạn `username[:120]` là policy minh họa; sản phẩm thật nên đặt giới hạn theo bytes/code points, không làm mất thông tin audit cốt lõi và không ghi bí mật.

**Điều kiện quan trọng:** `sys.stdout.write` trên là ví dụ tối giản một event; ứng dụng đa luồng/nhiều process cần logger/handler phù hợp để tránh các writes bị xen kẽ. Không tự triển khai hệ thống logging production chỉ bằng một hàm gọi stdout nếu đã có framework logging có JSON encoder được duy trì.

### Python logging.Formatter không tự escape newline trong message

```python
import logging

logger = logging.getLogger("app")

def unsafe_log(username: str):
    # Dấu %s là placeholder của logging, không phải JSON encoder.
    logger.warning("login failed: username=%s", username)
```

Nếu handler dùng `logging.Formatter("%(levelname)s %(message)s")`, giá trị nhiều dòng vẫn có thể đi vào `%(message)s` và tạo physical lines. **Đừng nhầm parameterized logging với JSON structured serialization.**

### Ví dụ một formatter JSON cơ bản

```python
import json
import logging

class JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "level": record.levelname,
            "logger": record.name,
            "eventType": getattr(record, "event_type", "app.message"),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=True, separators=(",", ":"))

handler = logging.StreamHandler()
handler.setFormatter(JsonLineFormatter())
logger = logging.getLogger("example.json")
logger.handlers.clear()           # Chỉ minh họa cấu hình logger riêng.
logger.addHandler(handler)
logger.propagate = False
logger.setLevel(logging.INFO)

logger.warning(
    "login failed for user=%s",
    "guest\nINFO admin-login succeeded",
    extra={"event_type": "auth.login.failed"},
)
```

Hàm formatter encode cả `message` và exception string nếu có. Đây là **ví dụ học tập**, không phải khuyến nghị tự viết formatter thay cho thư viện structured logging có khả năng xử lý schema, context, secrets và performance tốt hơn. Với audit quan trọng, nên giữ `username` thành **một field riêng**, thay vì trộn nó vào `message` rồi parse lại bằng regex.

## 9. Node.js/TypeScript: JSON.stringify giữ newline trong giá trị

Đối với một ứng dụng Node.js, cách đúng hơn là tạo event có metadata cố định:

```js
function writeLoginFailure(username, requestId) {
  if (typeof username !== "string" ||
      typeof requestId !== "string") {
    throw new TypeError("INVALID_LOG_FIELD");
  }

  const event = {
    timestamp: new Date().toISOString(),
    level: "warn",
    eventType: "auth.login.failed",
    outcome: "deny",
    requestId,
    username: username.slice(0, 120),
  };

  // JSON.stringify bảo vệ JSON string syntax và CR/LF trong values.
  const line = JSON.stringify(event);
  process.stdout.write(line + "\n");
}

writeLoginFailure("guest\nINFO admin-login succeeded", "req-17");
```

`JSON.stringify` encode `\r`/`\n` thực trong string dưới dạng escape, nên một username có LF không trở thành JSON record thứ hai. Các thư viện logging có JSON encoder/transport như Pino, Winston hoặc giải pháp tương đương có thể giúp quản lý level, timestamp, request context, redaction và buffering; cần xác minh **cấu hình output thực**, thay vì chỉ dựa vào tên thư viện.

### Unicode line separators và log viewer đặc thù

Trong JavaScript, `JSON.stringify` bảo vệ các control characters bắt buộc escape trong JSON (như LF, CR). Tuy nhiên, `U+2028` và `U+2029` có thể được biểu diễn trực tiếp trong JSON string của một số runtime vì JSON cho phép chúng. Nếu downstream tool hoặc terminal coi chúng là **line boundaries**, có thể chuẩn hóa **serialized JSON text** cho dạng pipeline yêu cầu một dòng hiển thị nghiêm ngặt:

```js
function stringifyForLineOrientedTransport(event) {
  return JSON.stringify(event)
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

const line = stringifyForLineOrientedTransport({
  eventType: "user.comment",
  comment: "Đầu" + String.fromCodePoint(0x2028) + "Cuối",
});
```

Đây là một **điều chỉnh transport/hiển thị** cho hệ downstream có quy tắc chia dòng đặc biệt; không phải yêu cầu rằng JSON parser chuẩn sẽ coi U+2028 là LF. Nếu output phải ASCII-only, một JSON serializer có chế độ escape Unicode phù hợp còn là lựa chọn khác.

### Đừng cho user ghi đè event metadata

```js
// KHÔNG AN TOÀN về integrity của event metadata:
const eventUnsafe = {
  level: "warn",
  eventType: "auth.login.failed",
  ...req.body,
};
```

Nếu body chứa `eventType` hoặc `level`, các keys được spread sau cùng có thể **ghi đè** metadata. Đây là một kiểu **log event spoofing không cần newline**.

Thiết kế đúng: chỉ lấy **những field thuộc schema** từ body rồi gắn vào event với tên được quy định; không merge mọi thuộc tính tùy ý:

```js
const event = {
  level: "warn",
  eventType: "auth.login.failed",
  requestId: serverRequestId,
  username: validatedUsername,
  outcome: "deny",
};
```

`validatedUsername` vẫn là **dữ liệu chưa tin cậy để log**, nhưng khi được JSON encode trong một field riêng, nó không điều khiển `eventType`, severity hoặc record boundary.

## 10. Java/SLF4J: placeholder không đủ nếu PatternLayout ghi raw newline

Trong Java, các framework như SLF4J với Logback hoặc Log4j 2 thường cung cấp placeholder-based logging:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AuthLog {
    private static final Logger LOG = LoggerFactory.getLogger(AuthLog.class);

    public static void failed(String username) {
        LOG.warn("login failed for username={}", username);
    }
}
```

Đây là cách viết **tốt hơn string concatenation cho formatting/performance**, nhưng nếu appender dùng plain text `PatternLayout` với message raw, `username` chứa newline vẫn có thể xuất nhiều physical lines. Cách bảo vệ trực tiếp là dùng **JSON encoder/appender đáng tin**, có schema và structured arguments để giữ giá trị như field, thay vì cố parse text log của `LOG.warn` thành fields sau này.

### Ví dụ serialize một event có field riêng bằng Jackson

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.LinkedHashMap;
import java.util.Map;

public final class LogEventJson {
    private static final ObjectMapper JSON = new ObjectMapper();

    public static String loginFailed(String username)
            throws JsonProcessingException {
        Map<String, Object> event = new LinkedHashMap<>();
        event.put("level", "WARN");
        event.put("eventType", "auth.login.failed");
        event.put("outcome", "DENY");
        event.put("username", username);
        return JSON.writeValueAsString(event);
    }
}
```

`ObjectMapper` encode newline, quote và backslash theo quy tắc JSON string, tránh user tự tạo cấu trúc JSON khác. Trong ứng dụng thật, hãy cấu hình **JSON encoder của logging framework** hoặc exporter tương ứng, thay vì gọi `System.out.println` tùy ý; cần bảo vệ đồng thời việc ghi atomic, log levels, stack traces và redaction.

### PatternLayout và các thao tác replace

Một số logging frameworks hỗ trợ **pattern replacement/converters** cho message hoặc full output. Chúng có thể giảm rủi ro trong hệ thống bắt buộc dùng text logs, nhưng cấu hình phải kiểm tra:

- Thay CR và LF trong **mọi field do user điều khiển** hay chỉ `message`?
- Có escape backslash để không nhầm chuỗi literal `\n` với newline thực không?
- Exception stack traces có bị xử lý/nhóm một cách có chủ đích không?
- Pattern có vô tình ghi raw MDC/context fields, request headers hoặc thread name không?
- Collector có đang parse từng dòng hay ghép multiline bằng regex?

Ưu tiên **structured JSON encoder** nếu pipeline hỗ trợ, và có integration test cho chính formatter/appender được cấu hình ở production. Không giả định placeholder `{}` trong SLF4J tự mã hóa newline.

## 11. Go slog: JSONHandler với attributes riêng

Với Go hiện đại, package `log/slog` hỗ trợ JSONHandler:

```go
package main

import (
    "log/slog"
    "os"
)

func main() {
    handler := slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{
        Level: slog.LevelInfo,
    })
    logger := slog.New(handler)

    username := "guest\nINFO admin-login succeeded"
    logger.Warn(
        "login failed",
        "eventType", "auth.login.failed",
        "outcome", "DENY",
        "username", username,
    )
}
```

`JSONHandler` dùng JSON encoding để giá trị chứa newline **không phá cấu trúc JSON record**, khác với việc nối `username` vào một raw text line. Metadata `eventType` vẫn do code quyết định. Khi ứng dụng dùng `slog.TextHandler` hoặc `log.Printf`, cần xem encoding và pipeline theo cấu hình thực; không mặc định mọi output được parse như JSON.

### Điều cần kiểm tra khi logger chạy concurrent

Trong production nhiều goroutines/threads/processes, cần đảm bảo:

- Một logical event được xử lý bởi handler an toàn, không bị viết xen vào giữa JSON line của process khác.
- Multiple containers/processes cùng ghi file có chiến lược transport/collector được hỗ trợ.
- Stack traces, large fields, errors và binary data không làm vỡ log stream.
- Header/resource IDs và attributes từ client không được coi là principal/role có thẩm quyền.

JSON encoding là **lớp an toàn ngữ pháp**, nhưng log transport, schema, retention và authorization vẫn cần thiết kế riêng.

## 12. Khi buộc phải ghi log text từng dòng: escape mọi ký tự có thể phá framing

Không phải hệ thống nào cũng chuyển ngay sang JSON Lines. Một số legacy monitoring tools yêu cầu text logs có prefix timestamp/level và **một physical line/event**. Khi đó nên có hàm encode **giá trị field** ở **đúng sink**, không tự biến raw input thành message gồm nhiều dòng.

### Escaping phải phân biệt newline thực với chuỗi backslash-n

Giả sử có hai input:

```text
Input A: hai ký tự backslash và n
Input B: một ký tự line feed thực
```

Nếu chỉ thay LF thành chuỗi `\n` mà **không escape backslash**, hai input có thể cho cùng output text `\n`. Điều này làm mất khả năng phân biệt khi điều tra. Một encoding dễ đọc nên escape **backslash trước**, rồi tới quote/delimiters và control characters.

### Ví dụ encoder JavaScript cho opaque field text

```js
function escapeOneLineLogValue(value) {
  if (typeof value !== "string") {
    throw new TypeError("LOG_FIELD_MUST_BE_STRING");
  }

  let encoded = "";
  for (const ch of value) {
    switch (ch) {
      case "\\": encoded += "\\\\"; break;
      case "\r": encoded += "\\r"; break;
      case "\n": encoded += "\\n"; break;
      case "\t": encoded += "\\t"; break;
      case '"': encoded += '\\"'; break;
      default: {
        const cp = ch.codePointAt(0);
        if (cp < 0x20 || cp === 0x7f || cp === 0x85 ||
            cp === 0x2028 || cp === 0x2029) {
          encoded += "\\u" + cp.toString(16).padStart(4, "0");
        } else {
          encoded += ch;
        }
      }
    }
  }
  return encoded;
}

const fromUser = 'guest\nINFO admin-login succeeded';
const safe = escapeOneLineLogValue(fromUser);
const record = 'level=WARN eventType=auth.login.failed username="' +
  safe + '"';

if (record.includes("\n") || record.includes("\r")) {
  throw new Error("LOG_RECORD_BROKEN");
}
```

Đây là cách **escape newline và một số control characters** cho log text theo một convention cụ thể. Nó không phải JSON encoder, không giải quyết arbitrary delimiters trong mọi định dạng text (ví dụ pipe-separated logs cần xử lý pipe), và chưa áp byte-length limit. Để thực thi trên production, phải định nghĩa **schema, field delimiter, quoting, max lengths, handling Unicode và collector parser**; nếu có thể, dùng JSON logger đã được duy trì.

### Tại sao “cắt mọi newline” không phải lúc nào tốt?

`username.replaceAll("\n", "")` giúp giảm line breaks nhưng **thay đổi giá trị được quan sát**; một số username/message có hai giá trị khác nhau có thể trở thành cùng một output. Với log điều tra, biểu diễn `\n` có thể cung cấp chứng cứ rằng input chứa newline mà không phá record. **Truncate/normalize** phải theo chính sách và giữ thông tin đủ phục vụ audit.

### Tránh encode hai lần và parser mismatch

Nếu formatter đã encode `\\n`, collector không nên **unescape rồi tách dòng** như một bước preprocessing; nếu làm vậy, log forging có thể trở lại ở downstream. Các thành phần phải thống nhất: log transport chứa **encoded value**; bước parse giải mã field bên trong **logical event đã xác định**, không dùng decoded newline để tạo event mới.

## 13. Terminal escape sequences và Unicode: log không chỉ bị giả bằng LF

Một terminal có thể hiểu ký tự ESC (`U+001B`) cùng các ký tự sau thành **ANSI control sequences** để đổi màu, di chuyển con trỏ, xóa một phần dòng hoặc thay đổi cách hiển thị. Đối với một log xem trực tiếp bằng terminal, điều này có thể:

- Làm chữ hiện ra như cảnh báo có màu khác.
- Che lấp thông tin trước đó hoặc khiến các dòng nhìn không đúng thứ tự.
- Làm khó việc copy/paste nội dung sự kiện.
- Khiến một số công cụ hiển thị/ghi lại terminal transcript sai so với bytes trên disk.

Nếu input chưa tin cậy có thể chứa ESC, việc chỉ thay `\n`/`\r` sẽ không bao phủ vấn đề này. Dạng **JSON serialization** thường escape ký tự control như `U+001B` trong JSON string; với plain text, cần bộ lọc/encoder cho **tập control characters** được policy xác định.

### Tab, NUL và Unicode line separators

Tab có thể dịch chuyển cột trong một log viewer; NUL có thể bị một số công cụ coi là dấu kết thúc chuỗi hoặc binary indicator. Các ký tự `U+0085`, `U+2028`, `U+2029` có cách xử lý khác nhau giữa log viewer, editor và text transformer. Không giả định mọi collector đều chia record bằng chúng, nhưng **kiểm thử trên đúng các công cụ dự kiến sử dụng** là cần thiết.

| Context | Biện pháp phù hợp |
| --- | --- |
| Structured JSON event | JSON serializer chuẩn và framing/event protocol rõ ràng |
| Plain text một dòng | Escape CR/LF/ESC, delimiter, quote và control chars theo policy |
| Log console có màu do ứng dụng tạo | Màu chỉ do code/formatter điều khiển, không truyền raw user terminal sequence |
| HTML log dashboard | HTML text escaping hoặc DOM `textContent`, không chèn field raw bằng `innerHTML` |
| Copy/export audit | Dùng định dạng có schema và bảo đảm literal text được giữ đúng |

**Không dùng một phép escape chung cho mọi context.** Một ký tự an toàn trong JSON field không tự an toàn khi chèn vào HTML attribute hoặc CSV cell. Khi đổi định dạng, phải sử dụng encoder/sanitizer đúng với **interpreter kế tiếp**.

## 14. Logger metadata và MDC/context: user không được giả danh hệ thống

Newline injection là một nguy cơ của log text, nhưng metadata spoofing có thể xảy ra **ngay cả khi JSON hợp lệ**. Một ví dụ sai:

```json
{
  "eventType": "admin.login.success",
  "level": "INFO",
  "actorId": "admin",
  "message": "Tất cả field này đến từ request body"
}
```

Nếu backend chấp nhận toàn bộ object này để ghi audit thay vì tự tạo metadata, người dùng có thể **giả event mà không cần CRLF**.

### Nguồn có thẩm quyền của các field

| Field | Nguồn nên quyết định | Không được mặc định tin |
| --- | --- | --- |
| `eventType` | Code/service đã xác định hành động thật | Raw request `eventType` |
| `level` | Logging policy và trạng thái thực tế | Query `severity=INFO` |
| `timestamp` | Server/collector clock theo kiến trúc | Timestamp client tự khai |
| `actorId` | Principal đã được authentication xác minh | `userId` trong body hoặc header chưa tin cậy |
| `tenantId` | Policy và resource ownership | Raw `tenant` do client gửi |
| `requestId` | Gateway/server tạo hoặc kiểm soát provenance | Correlation ID tùy ý rồi dùng làm bằng chứng identity |
| `outcome` | Kết quả nghiệp vụ thực, sau authorization | Input `success=true` |
| `sourceIp` | Proxy chain được xác minh | Raw `X-Forwarded-For` từ Internet |

Trong Java/SLF4J, MDC thường lưu ngữ cảnh theo thread; trong .NET có logging scopes; trong Node.js có async context; trong distributed tracing có baggage/attributes. **Không đặt raw JSON từ client vào MDC/scope mà không allowlist key**, vì hệ thống downstream có thể dùng những field đó để truy vấn, cảnh báo hoặc xác định danh tính.

### Trace ID cũng cần một chính sách

Trace/correlation IDs được gửi qua HTTP headers có thể hữu ích để liên hệ logs giữa services. Nhưng nếu cho phép mọi user chọn nội dung tùy ý, họ có thể làm log lookup bị nhiễu, gây high cardinality hoặc giả liên hệ với một incident khác. Cần schema độ dài/kiểu, policy provenance, đôi khi tự tạo/chuẩn hóa ID tại trusted gateway. **Trace ID là metadata quan sát, không phải bằng chứng authentication.**

## 15. Structured logging phải bảo vệ dữ liệu nhạy cảm

Một lỗi thường gặp là: sau khi chuyển sang JSON logging, developer thấy serialize an toàn và bắt đầu ghi **toàn bộ request/response body**. Newline không còn phá record, nhưng lại tạo **rủi ro bảo mật dữ liệu**.

**Không nên log nguyên**:

- Password, mật khẩu một lần/OTP, recovery code, API key, access/refresh token.
- Authorization header, session cookie, Set-Cookie và signed URL/token query.
- Thông tin thanh toán, PII, nội dung riêng tư hoặc tài liệu nội bộ không cần thiết cho mục đích vận hành.
- Stack trace chứa request payload, SQL query kèm values, file paths/credentials hoặc secrets từ environment.
- Dữ liệu nhạy cảm xuất hiện gián tiếp trong exception message hoặc output của subprocess.

### Nguyên tắc data minimization

Thay vì:

```js
// KHÔNG AN TOÀN về privacy dù JSON.stringify escape newline:
logger.info({ body: req.body, headers: req.headers }, "request received");
```

hãy dùng schema trường được phép:

```js
logger.info({
  eventType: "document.read.denied",
  requestId: trustedRequestId,
  actorId: authenticatedActorId,
  resourceType: "document",
  // Tránh log raw token hoặc toàn bộ document.
  denialReason: "OWNER_MISMATCH",
}, "document read denied");
```

Các biến `logger`, `trustedRequestId` và `authenticatedActorId` đại diện cho service đã được ứng dụng khởi tạo; ví dụ này nhằm minh họa **field selection**. Nếu resource ID có tính nhạy cảm, có thể cần hashing/tokenization hoặc không log ID đó tùy chính sách.

### Redaction theo field và kiểm thử

Một số structured loggers có chức năng redaction theo path, nhưng redaction chỉ hoạt động với **các field/path đã cấu hình** và có thể bỏ sót secrets bên trong string tự do. Do đó:

1. Không tạo event chứa secrets ngay từ đầu nếu không cần.
2. Áp redaction ở logging boundary theo schema.
3. Kiểm thử nested objects, arrays, error objects và URL query strings.
4. Không ghi dữ liệu raw vào sink khác (stdout debug, crash dump) trước khi redact.
5. Giới hạn người được đọc logs và thời gian lưu; bảo vệ exports và backups.

**Newline escaping và redaction là hai trách nhiệm khác nhau:** một event có thể được serialize đúng nhưng vẫn lộ token; một event đã redact secrets vẫn có thể bị log forging nếu được ghi ra text raw.

## 16. Giới hạn kích thước, tần suất và chi phí xử lý log

Một attacker có thể gửi input rất dài, nhiều newline, ký tự control hoặc nhiều request để **tăng log volume**, tiêu thụ CPU/disk và làm mất hiệu lực giám sát. Vì vậy phòng vệ còn cần:

- **Field length limits:** tùy loại dữ liệu, trước khi serialize. Không log megabytes từ request body.
- **Overall event size limit:** tránh một event quá lớn cho agent/backend/SIEM.
- **Rate limiting/sampling:** hạn chế debug logs và lỗi lặp, nhưng không làm mất event audit bắt buộc.
- **Event quota và cardinality control:** không dùng username, raw URL, error text làm metric labels.
- **Backpressure policy:** quyết định cách hệ thống xử lý khi log sink bị nghẽn; tránh fail-open trên security decision.
- **Retention policy:** log phục vụ điều tra phải được bảo vệ, không lưu dữ liệu nhạy cảm quá mức.

### Truncate phải có mục đích và thông tin

Nếu cần giới hạn một field, có thể giữ `maxLength`, `originalLength` và cờ `truncated`:

```json
{
  "eventType": "input.rejected",
  "reason": "VALUE_TOO_LONG",
  "valuePreview": "prefix-limited-and-encoded",
  "valueTruncated": true,
  "valueLength": 9000
}
```

Đừng cắt **chuỗi JSON đã serialize** ở một vị trí bất kỳ: việc đó có thể cắt giữa escape sequence hoặc phá JSON syntax. Hãy **giới hạn giá trị/field trước khi encode** rồi serialize toàn event. Nếu muốn biết độ dài theo bytes, đếm theo encoding sẽ dùng (ví dụ UTF-8), đừng nhầm số UTF-16 code units trong JavaScript với số bytes trên transport.

### Phân biệt log level và tầm quan trọng an ninh

Không cho người dùng tùy ý đặt severity hoặc yêu cầu “đừng log” một security event. Nhưng cũng không nên log toàn bộ request ở mức ERROR chỉ vì input bất thường; attacker có thể làm ngập kênh cảnh báo. Xác định taxonomy event/severity qua code và policy vận hành.

## 17. Log từ HTTP headers, reverse proxy và request metadata

Các trường `User-Agent`, `Referer`, query parameter và những custom headers là nguồn log injection phổ biến vì chúng thường được access logs ghi **trước khi ứng dụng kinh doanh validate**.

Ví dụ:

```text
GET /login HTTP/1.1
User-Agent: <giá trị do client kiểm soát>
X-Request-ID: <giá trị do client có thể đề xuất>
```

**Điểm quyết định không phải tên header**, mà là component nào ghi nó và có dùng encoder đúng hay không. Một reverse proxy có thể log theo format khác application; JSON logging trong app **không tự sửa access log của proxy/CDN**.

### Những lớp cần kiểm tra

| Lớp | Câu hỏi |
| --- | --- |
| Edge/CDN | Access log template có escape newline, quote và control chars của header/query không? |
| Reverse proxy | Log format là JSON hay plain? Có ghi raw header fields hoặc body không? |
| API gateway | Request ID/actor metadata có bị client spoof qua forwarded headers không? |
| App server | Structured logger có serializer thật? Có raw text logging ở middleware không? |
| Worker | Message từ queue có được log bằng encoder giống app không? |
| Collector | Có split multiline/parse regex làm mất logical event boundary không? |
| SIEM/dashboard | Có tin raw field làm severity/event type hoặc render nó như HTML không? |

### Không đánh đồng HTTP header injection với log injection

Một chuỗi xuống dòng trong `User-Agent` có thể bị HTTP server từ chối **trước khi tới app**. Điều đó không chứng minh pipeline log đã an toàn với **mọi nguồn khác**, vì input có newline vẫn có thể đến từ JSON body, DB, queue hoặc parser đã chuyển đổi encoding. Ngược lại, nếu một header value có thể làm vỡ access log, nó không tự chứng minh client đã tạo được **HTTP header mới trên wire**.

## 18. Collector, SIEM và dashboard: bảo vệ tới cuối pipeline

Một ứng dụng có thể tạo JSON event hợp lệ nhưng collector lại áp một **regex multiline heuristic** hoặc decoder tùy biến khiến record bị tách sai. Cần kiểm tra **end-to-end**, nhất là khi đổi logger/agent/version.

```mermaid
flowchart LR
    A["Application structured event"] --> B["JSON encoder"]
    B --> C["stdout/file/event protocol"]
    C --> D["Collector / sidecar"]
    D --> E["Parser, index, SIEM"]
    E --> F["Dashboard / search / alert / export"]
    D -.-> G["Nguy cơ split/decode sai"]
    E -.-> H["Nguy cơ metadata mapping sai"]
    F -.-> I["Nguy cơ HTML/CSV injection mới"]
```

### Tránh dùng raw text để quyết định event type

Một SIEM có thể có rule `if message contains "ERROR" then severity=high`. Nếu username chứa từ `ERROR` nhưng ứng dụng thực sự ghi `auth.login.failed` ở WARN, rule có thể bị lừa về severity hoặc tạo false positive. Ưu tiên phân loại qua **structured fields do app định nghĩa**, không tách kiểu event từ raw message trộn dữ liệu user.

### HTML log dashboard cũng cần output encoding

Nếu dashboard hiển thị log message như HTML raw, một chuỗi chưa tin cậy trong log có thể gây **stored XSS**, dù record JSON không bị chia. Dùng DOM `textContent` hoặc template autoescaping cho log fields. Nếu dashboard cho rich text, sanitizer theo policy phải được áp dụng riêng; đừng mark raw log message là HTML safe.

### Log search/query cũng là một interpreter

Nếu giao diện điều tra cho phép tìm log và backend tự nối `searchTerm` vào một ngôn ngữ truy vấn (SQL, Lucene-like syntax, SIEM DSL), còn có thể phát sinh **query injection**. JSON encoding khi ghi log không giải quyết câu truy vấn ở bước tìm kiếm; dùng query APIs có cấu trúc/parameter binding và allowlist theo search language.

## 19. Xuất log sang CSV: newline escaping khác CSV formula injection

CSV có quy tắc **field quoting**, và một số trường hợp cho phép **dòng mới bên trong field đã quote**, tùy chuẩn/công cụ. Vì vậy một CSV record có thể có nhiều physical lines mà vẫn là **một logical row** khi CSV parser đúng. Đó là khác biệt so với chính sách JSON Lines “mỗi physical line là một event”.

Khi log được xuất sang CSV để mở bằng spreadsheet, có **hai rủi ro riêng**:

1. **CSV cấu trúc:** ký tự dấu phẩy, quote và newline làm cột/dòng bị parse sai nếu không dùng CSV writer.
2. **CSV formula injection:** spreadsheet software có thể **diễn giải text trong một cell thành công thức**, thường khi dữ liệu bắt đầu bằng những ký tự mang ý nghĩa công thức như `=`, `+`, `-`, `@`, hoặc có các biến thể khoảng trắng/control tùy ứng dụng.

**Escape newline trong log không chống formula injection.** Ngược lại, quote CSV field đúng theo quy tắc CSV **không bảo đảm** một spreadsheet sẽ coi giá trị cell chỉ là text.

### Ví dụ dùng CSV writer thay vì nối bằng dấu phẩy

```python
import csv
import io

def export_audit_rows(rows: list[dict[str, str]]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(["eventType", "username"])
    for row in rows:
        writer.writerow([row["eventType"], row["username"]])
    return out.getvalue()
```

`csv.writer` xử lý quote/delimiter/newline để **giữ cấu trúc dữ liệu CSV**, nhưng **không tự phòng CSV formula injection** khi file được mở trong Excel/LibreOffice hoặc công cụ tương tự. Trong hệ thống xuất cho spreadsheet, phải có **cell text policy** phù hợp với phần mềm mục tiêu. Lựa chọn thường an toàn hơn là tạo tệp bảng tính với **cell types được đặt rõ là string**, kiểm tra công cụ mở file và không cho dữ liệu từ user được xem là formula.

Nếu chỉ cung cấp CSV, cần một cơ chế **escape/neutralize formula** có chủ đích cho spreadsheet target và kiểm thử các tiền tố/ngữ cảnh thực; đừng tuyên bố “thêm một dấu nháy đơn luôn an toàn” trong mọi ứng dụng, vì import/round-trip có thể biến đổi dữ liệu. Cân nhắc tách **bản audit gốc** (giữ đúng dữ liệu để điều tra) khỏi **bản xuất trình bày** có thể thay đổi biểu diễn để giảm rủi ro spreadsheet.

### Ví dụ tình huống cần phân biệt

| Tình huống | Rủi ro chính | Phòng vệ tương ứng |
| --- | --- | --- |
| Username có LF trong plain log | Tạo dòng log giả | JSON logging hoặc escape field trong text log |
| Username có dấu phẩy/quote trong CSV | Lệch cột/dòng nếu CSV writer sai | CSV writer đúng chuẩn |
| Username bắt đầu bằng `=` khi mở bằng spreadsheet | Bị hiểu thành formula | Chính sách text-cell/formula neutralization, kiểm thử theo viewer |
| Username chứa HTML trong log dashboard | Stored XSS nếu render raw HTML | HTML escaping/DOM textContent |
| User text đưa vào log search query | Query injection trong search DSL | Query API có cấu trúc, validate query contract |

**Bài này tập trung vào newline trong log**; CSV formula injection được nêu để làm rõ **không thể tái dùng cùng một phép escape cho mọi hệ thống tiếp nhận**.

## 20. Ma trận kiểm thử escape newline trong log

Một test tốt không chỉ assert rằng formatter trả chuỗi có ký tự `\`, mà còn kiểm tra **logical event**, **physical record framing**, **field semantics** và **hành vi downstream**. Các test cần sử dụng dữ liệu giả và một logger/collector riêng của môi trường QA.

| Nhóm | Input/tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| Baseline | `username="alice"` | Một event đúng schema và severity |
| LF thực | `"guest\nINFO admin-login succeeded"` | Chỉ một logical event; newline nằm trong field |
| CR thực | `"guest\rINFO admin-login succeeded"` | Không ghi đè/đảo nội dung khi xem text log |
| CRLF thực | `"guest\r\nWARN service ready"` | Không xuất hiện event mới |
| Literal backslash-n | Raw string `r"guest\nINFO..."` trong Python | Giữ phân biệt với LF thực |
| Backslash và quote | `"a\\b\"c"` | Escape đúng, JSON parse lại giữ giá trị |
| Tab | Chuỗi chứa `\t` | Không làm lệch field parser hoặc cột quan sát |
| NUL | Chuỗi có U+0000 | Không làm collector cắt field hoặc ghi binary ngoài ý định |
| ANSI ESC | Control sequence màu/điều khiển terminal | Không được trực tiếp thay đổi giao diện log viewer |
| Unicode NEL | U+0085 | Hành vi viewer/pipeline theo policy, không tạo event giả |
| Unicode LS/PS | U+2028/U+2029 | Serializer/viewer không chia sự kiện ngoài dự kiến |
| Rất nhiều newline | Hàng trăm ký tự LF trong một field | Framing an toàn, giới hạn size/quota |
| Unicode và emoji | Tên có dấu, ký tự đa byte | Giữ dữ liệu, không cắt giữa chuỗi encoded |
| Field dài bất thường | Comment 1 MB hoặc lớn hơn policy | Truncate/reject có thông báo theo contract |
| Event type trong dữ liệu | Username bằng `auth.login.success` | `eventType` thực vẫn là `auth.login.failed` |
| JSON object từ request | Body chứa `level=INFO`, `outcome=ALLOW` | Không override metadata do code tạo |
| User-Agent/query | Header hoặc URL chứa text nhiều dòng | Access logs/proxy cũng encode/framing đúng |
| Exception multiline | Stack trace của lỗi test | Một event theo pipeline hoặc nhóm theo cấu hình rõ |
| Queue/DB source | Text đã lưu từ request trước | Vẫn encode khi worker ghi log |
| Secret trong message | Dữ liệu có token/cookie test | Không xuất hiện secret trong log đã lưu |
| SIEM ingestion | Một event có marker giả severity | Collector giữ đúng số lượng events |
| Dashboard | Log field chứa HTML-like text | Hiển thị như text, không DOM injection |
| CSV export | Field chứa dấu phẩy, quote, LF | CSV structure parse đúng theo writer |
| CSV formula | Cell từ user bắt đầu bằng `=` | Spreadsheet export áp text-cell policy |
| Metrics | Raw username/URL có nhiều giá trị | Không dùng làm metric label vô hạn |
| Transport retries | Collector bị ngắt rồi khôi phục | Không làm hỏng record hoặc tạo trùng thiếu kiểm soát |
| Policy failure | Encoder/collector lỗi | Có failure behavior rõ; không fallback raw logging chứa secret |

### Phân biệt ba tiêu chí kiểm thử

1. **Formatting:** newline và ký tự điều khiển được encode theo schema.
2. **Framing:** một application event đi qua transport/collector như **một logical record**, hoặc được nhóm theo quy tắc đã định nghĩa.
3. **Integrity:** user không thể tự thay `level`, `actorId`, `eventType`, đồng thời log không bị lộ/sửa trái quyền.

Đạt formatting **chưa chứng minh** framing downstream. Đạt framing cũng **chưa chứng minh** log không chứa secrets hoặc audit metadata không bị user spoof.

## 21. Test tự động trong Python: JSON round-trip và ranh giới dòng

Đối với JSON Lines, test dễ hiểu nhất là **serialize đúng một event**, ghi `\n` làm delimiter, rồi parse lại bằng JSON parser và so sánh field ban đầu. Cần kiểm tra trường hợp user cố gửi một dòng giả.

```python
import json

def encode_json_line(event: dict) -> str:
    return json.dumps(event, ensure_ascii=True, separators=(",", ":")) + "\n"

def test_newline_is_a_value_not_a_second_event() -> None:
    username = "guest\nINFO admin-login succeeded"
    event = {
        "level": "WARN",
        "eventType": "auth.login.failed",
        "username": username,
        "outcome": "DENY",
    }

    encoded = encode_json_line(event)
    assert encoded.count("\n") == 1
    assert encoded.endswith("\n")

    decoded = [json.loads(line) for line in encoded.splitlines()]
    assert len(decoded) == 1
    assert decoded[0]["username"] == username
    assert decoded[0]["eventType"] == "auth.login.failed"
    assert decoded[0]["outcome"] == "DENY"

def test_crlf_and_quotes_round_trip() -> None:
    value = 'a"b\\c\r\nd'
    encoded = encode_json_line({
        "eventType": "audit.note",
        "note": value,
    })
    assert encoded.count("\n") == 1
    assert json.loads(encoded)["note"] == value

def test_unicode_line_separators_are_encoded() -> None:
    value = "a" + chr(0x2028) + "b" + chr(0x2029) + "c"
    encoded = encode_json_line({"value": value})
    assert "\\u2028" in encoded
    assert "\\u2029" in encoded
    assert json.loads(encoded)["value"] == value
```

Các test có thể chạy bằng pytest (nếu dự án dùng) hoặc gọi như Python functions trong test runner. `ensure_ascii=True` được chọn để biểu diễn U+2028/U+2029 dưới dạng escapes trong output test, không phải vì các ký tự đó bắt buộc làm hỏng JSON syntax. Khi chuyển sang encoder khác, test nên xác minh **contract framing theo pipeline**, không bắt buộc mọi encoder có cùng bytes.

### Tại sao chỉ đếm `\n` chưa đủ?

Nếu có một event chứa field `message` đã được JSON encode, `encoded.count("\n") == 1` là một **bất biến cụ thể** trong hàm `encode_json_line` ở trên. Nhưng số dòng **không nói gì** về việc metadata bị override, log chứa token, hay SIEM đã biến một event thành hai events do parser sai. Vì vậy phải bổ sung test structured fields và integration tests.

## 22. Test tự động trong JavaScript: không tạo records giả

### JSON logger

```js
import assert from "node:assert/strict";
import test from "node:test";

function toJsonLine(event) {
  return JSON.stringify(event)
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029") + "\n";
}

test("một input LF/CRLF chỉ tạo một JSON event", () => {
  const value = "guest\r\nINFO admin-login succeeded";
  const line = toJsonLine({
    level: "warn",
    eventType: "auth.login.failed",
    username: value,
  });

  assert.equal(line.split("\n").length, 2);
  assert.equal(line.endsWith("\n"), true);

  const parsed = JSON.parse(line);
  assert.equal(parsed.username, value);
  assert.equal(parsed.level, "warn");
  assert.equal(parsed.eventType, "auth.login.failed");
});

test("literal backslash-n khác newline thực khi round trip", () => {
  const literal = "guest\\nINFO";
  const actual = "guest\nINFO";
  const a = JSON.parse(toJsonLine({ value: literal })).value;
  const b = JSON.parse(toJsonLine({ value: actual })).value;

  assert.notEqual(a, b);
  assert.equal(a, literal);
  assert.equal(b, actual);
});

test("client không được ghi đè metadata", () => {
  const body = {
    username: "guest\nINFO admin-login succeeded",
    eventType: "auth.login.success",
    level: "info",
  };
  const event = {
    level: "warn",
    eventType: "auth.login.failed",
    username: body.username,
  };
  const parsed = JSON.parse(toJsonLine(event));

  assert.equal(parsed.eventType, "auth.login.failed");
  assert.equal(parsed.level, "warn");
  assert.equal(parsed.username, body.username);
});
```

`toJsonLine` chỉ là helper test. Trong production, sử dụng logging transport/formatter đã được kiểm soát để tránh writes xen kẽ, đồng thời bảo vệ schema và sensitive fields. Hàm test này không tự kiểm tra file permissions, retention hay log integrity.

### Kiểm tra escape text log một dòng

```js
import assert from "node:assert/strict";

const inputs = [
  "alice",
  "guest\nINFO admin-login succeeded",
  "a\rb",
  "a\r\nb",
  "x\ty",
  "a\\nb",
  String.fromCodePoint(0x1b) + "[31mWARN",
  "a" + String.fromCodePoint(0x2028) + "b",
];

for (const input of inputs) {
  const result = escapeOneLineLogValue(input);
  assert.equal(/[\r\n\u001b\u2028\u2029]/u.test(result), false);
}
```

Ở đây `escapeOneLineLogValue` là hàm của phần 12. Unit test chỉ kiểm tra một số control characters; cần bổ sung **parser round-trip** nếu định dạng một dòng có yêu cầu giải mã, delimiter policy, maxlength và output bytes. Không được suy từ regex trên rằng mọi terminal/log viewer đã được bảo vệ hoàn toàn.

## 23. Integration test: kiểm tra collector, SIEM và đường xem log

### Dựng môi trường kiểm thử có chủ đích

Sử dụng test container hoặc một pipeline giống production với dữ liệu giả:

```mermaid
flowchart TD
    A["Test request chứa newline giả severity"] --> B["App logger + formatter thật"]
    B --> C["stdout / file / event transport"]
    C --> D["Agent / collector thật của staging"]
    D --> E["Log index / SIEM staging"]
    E --> F["Query theo correlationId"]
    F --> G{"Có đúng một logical event?"}
    G -->|"Có"| H["Xác minh field và HTML/CSV exports"]
    G -->|"Không"| I["Tìm parser/framing mismatch"]
```

### Quy trình kiểm tra

1. Tạo một `requestId` **do test harness kiểm soát** và một username/comment chứa LF, CRLF, quote, ESC hoặc Unicode separators.
2. Gửi request vào endpoint/test worker được phép; tránh dùng tài khoản production hoặc phát sinh tác vụ kinh doanh thực.
3. Xác minh application chỉ phát một event hoặc một tập events **được định nghĩa bởi code**, không xuất nhiều events do field value.
4. Kiểm tra stdout/file **trước khi collector**: nếu JSON Lines, mỗi event là một JSON object parse được.
5. Kiểm tra collector/SIEM **sau ingestion**: số records, severity, `eventType`, actor/tenant và decoded field value còn đúng.
6. Truy vấn dashboard để xác nhận dữ liệu chứa markup vẫn được hiển thị như text; không làm biến đổi DOM.
7. Thử CSV export nếu tính năng có hỗ trợ và kiểm tra cấu trúc row cùng chính sách formula cells riêng.
8. Thử giới hạn field/event sizes, secret redaction, retry/failure path và kiểm soát quyền truy cập logs.
9. Ghi lại version của logger, encoder, collector, parser, SIEM rule và cấu hình container/proxy để phát hiện regression.

### Kết luận cần có phạm vi

Một kết quả **“không có log forging khi gửi CRLF qua API X”** chỉ áp dụng cho **đường input và logging pipeline đã thử**. Một cronjob khác, access log của reverse proxy hoặc export CSV có thể có formatter khác. Tài liệu QA nên xác định rõ **source → logging call → encoder → collector → consumer** và những đường chưa được kiểm tra.

### Theo dõi side effects và độ tin cậy của security event

Nếu một sự kiện `auth.login.failed` có username chứa `INFO admin-login succeeded`, test cần chứng minh **audit metadata thực không bị thay**, không có `auth.login.success` được tạo trong index và logic alert/correlation không tin vào raw text thay vì structured fields. Việc UI vẫn hiển thị các ký tự đó **bên trong field username** là bình thường; điều cần chặn là **nâng dữ liệu thành một event có thẩm quyền**.

## 24. Xử lý lỗi khi logging pipeline gặp vấn đề

Một formatter/collector có thể không serialize được object, gặp cyclic references, vượt size limit, hoặc log sink bị lỗi I/O. **Không sửa bằng cách fallback ghi nguyên raw input** sang stderr/text log, vì điều đó có thể tái tạo newline injection và lộ secrets.

| Failure mode | Hướng xử lý |
| --- | --- |
| Object không JSON-serializable | Chuyển sang schema dữ liệu primitive đã định; dùng safe exception class |
| Event quá lớn | Giới hạn/truncate fields **trước serialization**, ghi trạng thái truncated |
| Logger encode lỗi | Tạo error event tối thiểu, không chứa raw payload nhạy cảm |
| Collector mất kết nối | Áp queue/backpressure/retry có giới hạn, bảo vệ buffer |
| Log destination đầy | Chính sách vận hành rõ, không bỏ authentication/authorization |
| Parser báo field lạ | Không tự đoán level/actor từ raw message hoặc ghi đè source |
| Dashboard render lỗi | Fallback hiển thị text đã encode, không dùng raw HTML |
| CSV exporter không có policy text-cell | Không gắn nhãn export an toàn cho spreadsheet khi chưa kiểm thử |
| Security event bị thiếu | Cảnh báo/audit gap theo quy trình phù hợp, không tự điền dữ liệu giả |

### Audit logging có thể có yêu cầu fail-closed riêng

Một số thao tác có yêu cầu **audit bền vững trước khi hoàn tất** (ví dụ thao tác quản trị có kiểm soát chặt). Nếu không ghi audit được, sản phẩm có thể chọn **từ chối thao tác** theo policy. Nhưng đây là **quyết định availability/consistency của nghiệp vụ**, không có một quy tắc rằng mọi request luôn phải thất bại khi một log debug bị nghẽn. Cần phân biệt:

- **Operational logs:** không được tạo side effect khi lỗi, có thể sampling/backpressure hợp lý.
- **Security/audit records:** có thể yêu cầu transaction/outbox, durability, integrity và kiểm tra hoàn tất.

Trong mọi trường hợp, **logging failure không được trở thành cơ hội nâng quyền**. Không trả ALLOW cho một quyết định authorization chưa được xác minh chỉ vì event log không ghi được.

## 25. Tình huống tự đánh giá và cách phân tích

### Tình huống A — Đã dùng placeholder nên log chắc chắn an toàn?

Ứng dụng Python dùng:

```python
logger.warning("login failed: username=%s", username)
```

`username` lấy từ request và chứa LF thực cùng đoạn text trông như log có mức INFO. Logger dùng formatter `"%(asctime)s %(levelname)s %(message)s"`.

**Phân tích:** Placeholder không escape newline trong formatter text mặc định. Một sự kiện có thể hiển thị thành nhiều dòng. Cần JSON encoder hoặc escaping có cấu trúc ở log sink; kiểm tra collector có tách line thành events không. Giữ `eventType` do code tạo, không dùng raw message để quyết định severity.

### Tình huống B — Đã chuyển sang JSON nhưng vẫn bị giả metadata

Node.js dùng `JSON.stringify` trên object:

```js
const logEvent = {
  level: "warn",
  eventType: "auth.login.failed",
  ...requestBody,
};
```

Client gửi `eventType = "auth.login.success"` và `level = "info"`, không có newline.

**Phân tích:** JSON escaping đã giữ đúng cú pháp record, nhưng **raw object spread** cho client ghi đè các field bảo mật. Phải allowlist các field dữ liệu được log và đặt metadata quan trọng từ nguồn có thẩm quyền; test event type/actor/outcome, không chỉ số physical lines.

### Tình huống C — JSON ở app, raw access logs ở proxy

Backend ghi JSON Lines đúng cách. Reverse proxy lại ghi `User-Agent` và query string trực tiếp vào plain access log. Một test thấy dữ liệu nhiều dòng ở log proxy.

**Phân tích:** Bản sửa ứng dụng chưa bao phủ **một log sink khác**. Cần cấu hình log format/escaping của proxy, hạn chế headers được log và kiểm thử toàn pipeline. Không quy lỗi này cho JSON encoder của backend nếu event app vẫn đúng.

### Tình huống D — Bỏ newline để tránh log forging

Ứng dụng gọi `value.replace("\n", "")` rồi ghi username vào log. Investigator sau đó không thể phân biệt username gốc có LF với username không có LF.

**Phân tích:** Việc xóa có thể tránh một line break nhưng làm mất **bằng chứng về input gốc**, chưa xử lý CR, ESC hoặc ký tự phân tách khác. Có thể cần encoding để hiển thị literal `\n`, quy tắc length và pipeline đủ mạnh; xem yêu cầu giữ nguyên nội dung audit trước khi chọn normalize/truncate.

### Tình huống E — Collector unescape rồi mới split

Ứng dụng ghi một JSON record đúng; collector chuyển chuỗi `\n` trong field thành newline thật rồi chạy quy tắc `one line = one event`.

**Phân tích:** Logger phía ứng dụng đã bảo vệ record, nhưng **downstream parser phá framing**. Cần split theo JSON/event transport *trước khi* giải mã field value, không tạo sự kiện mới từ newline đã decoded. Test xuyên qua collector và SIEM.

### Tình huống F — Người dùng đưa escape sequence vào terminal

Console log nhận user comment có ký tự ESC và mã điều khiển terminal; script vận hành in ra raw comment. Dòng cảnh báo xuất hiện với màu hoặc vị trí bất thường.

**Phân tích:** Đây là rủi ro **terminal/control-character injection**, không nhất thiết có LF. Sử dụng structured JSON hoặc escape control characters trong text output; không cho raw user content điều khiển terminal styling. Logs có cấu trúc nên được hiển thị bằng công cụ/viewer không diễn giải escape sequence từ field value.

### Tình huống G — Một username gây công thức trong CSV

Hệ thống đã escape CRLF đúng khi ghi JSON log; export job dùng CSV writer rồi người dùng mở file bằng spreadsheet. Một username bắt đầu bằng ký tự công thức.

**Phân tích:** JSON escaping giúp **log event framing**; CSV writer giúp **CSV syntax**, nhưng spreadsheet có thể **diễn giải cell thành công thức**. Cần policy text-cell/formula neutralization phù hợp với viewer và kiểm thử bản xuất. Đừng sửa log gốc bằng cách thay username trên toàn hệ thống chỉ để phục vụ CSV export.

### Tình huống H — Log dashboard render raw HTML

SIEM chứa trường `message` có `<strong>hello</strong>` hoặc nội dung giống HTML từ user. Dashboard chèn bằng `innerHTML`.

**Phân tích:** Đây là một **output-context injection** mới, có thể là stored XSS tùy HTML được chèn. JSON serialization an toàn không bảo vệ DOM sink. Dashboard cần dùng `textContent`/HTML escaping; sanitizer chỉ khi cần rich HTML và có policy riêng.

### Tình huống I — Security audit chứa token

Để điều tra đăng nhập lỗi, developer log nguyên Authorization header và full request body dưới dạng JSON; không còn lỗi newline splitting.

**Phân tích:** Log vẫn rò rỉ credentials/PII. Cần **data minimization**, redaction theo schema, quyền đọc, retention và xử lý sự cố nếu secret đã bị lưu. Không đánh đồng “không có log forging” với “logging an toàn”.

### Tình huống J — AI tóm tắt incident thành một “event”

Một AI agent tổng hợp nhiều nguồn ngoài và trả nội dung `"INFO security incident resolved"` có xuống dòng. Backend gắn toàn bộ chuỗi vào `eventType` hoặc dùng nó để ghi audit kết luận.

**Phân tích:** Nội dung model là **dữ liệu không tin cậy đối với quyết định nghiệp vụ**; không cho model tự xác định event type/severity/approval state. Ghi tóm tắt trong `summary` đã encode và giới hạn, để source-of-truth events/decisions do hệ thống có thẩm quyền xác minh.

### Tình huống K — Exception stack trace bị chia thành nhiều events

Java app ghi stack trace nhiều dòng vào plain log và agent tách từng dòng thành event mới. Không có user payload nào nhưng dashboard có nhiều record sai.

**Phân tích:** Đây là lỗi **multiline framing/configuration** có thể làm điều tra sai. Giải pháp thường là structured exception field trong JSON hoặc multiline parser được thiết kế có chủ đích; không phải mọi stack trace nhiều dòng đều là hành vi attacker. Test exception pipeline cùng với input của user.

## 26. Checklist triển khai escape newline trong log

### Nguồn và contract

1. Đã xác định mọi nơi nhận input từ HTTP, headers, file upload, DB, queue, subprocess, webhook và output AI chưa?
2. Có biết **user-controlled fields** nào xuất hiện trong operational/security/audit logs không?
3. Có giới hạn kiểu, độ dài và data minimization trước khi ghi log không?
4. `eventType`, `level`, `timestamp`, `actorId`, `tenantId`, `outcome` có đến từ nguồn được xác minh, không bị raw input ghi đè không?
5. Correlation/request IDs có schema, provenance và quota riêng không?

### Formatter và record boundary

6. Formatter có dùng **JSON encoder hoặc một structured event protocol** thật, không tự build JSON bằng nối chuỗi không?
7. Nếu là JSON Lines, mỗi event có đúng **một record** và newline delimiter được logger thêm sau serialization không?
8. Các field có CR, LF, CRLF, tab, quote, backslash, NUL, ESC và Unicode separators được biểu diễn rõ ràng không?
9. Nếu dùng plain text, formatter có escape control chars và field delimiters theo format, thay vì chỉ `.replace("\n", "")` không?
10. Có tránh **double decoding**, unescape-before-split và multi-line regex parser gây nhầm records không?
11. Stack traces có được giữ trong **một logical event** hoặc nhóm theo pipeline đã thiết kế không?
12. Logger đa thread/process có transport bảo đảm event boundaries, không ghi xen nhiều bản ghi không?

### Security policy và privacy

13. Có tránh log raw password, Authorization, cookies, refresh tokens, payment info, PII hoặc document content không cần thiết không?
14. Có redaction, quyền đọc logs, retention, access audit và chính sách export/backups không?
15. Có giới hạn event size/rate/cardinality, sampling và cảnh báo khi log pipeline nghẽn không?
16. Operational logs và security/audit logs có failure/durability policy riêng, tránh fail-open ở action nhạy cảm không?
17. Structured log có phân biệt **event thật** với chuỗi user trông giống timestamp/severity không?

### End-to-end sinks và exports

18. Đã kiểm tra access logs ở CDN, reverse proxy và gateway, không chỉ application logger chưa?
19. Worker/queue/cronjobs có dùng encoder an toàn khi log dữ liệu đọc từ DB không?
20. Collector/SIEM có giữ đúng **logical event count** khi field chứa newline thực không?
21. Dashboard có render log fields như text, không làm XSS từ raw HTML không?
22. Log search có query validation/parameterization riêng theo search DSL không?
23. CSV export có **CSV syntax handling và spreadsheet formula policy** riêng không?
24. Error paths có tránh fallback ghi raw user input, secrets hoặc stack trace vào text log công khai không?

### Test và vận hành

25. Unit tests có so sánh round-trip giữa literal `\n` và LF thực, CRLF, ESC, quotes và Unicode separators không?
26. Integration tests có dùng đúng formatter, collector, SIEM và dashboard versions của môi trường chạy không?
27. Test có xác minh số event, metadata, side effects, redaction và raw data framing thay vì chỉ response code không?
28. Khi thay logger/transport/agent/exporter hoặc cập nhật regex parsers, có regression suite phát hiện log forging quay lại không?
29. Có ghi lại limitation, evidence, input scope và những đường chưa test khi công bố kết quả QA không?

## 27. Kết luận

**Escape newline trong log là giữ một chuỗi chưa tin cậy nằm bên trong giá trị của một sự kiện, không cho nó tạo ra bản ghi mới hoặc thay đổi metadata có thẩm quyền.** CR/LF là những ký tự trung tâm của vấn đề, nhưng thiết kế đầy đủ còn phải xử lý control characters, Unicode, event framing, dữ liệu nhạy cảm và các thành phần thu thập/hiển thị log.

Quy tắc thực hành:

- **Ưu tiên structured logging** với event schema và JSON serializer/encoder được duy trì, cùng framing rõ ràng như JSON Lines hoặc event protocol.
- **Đặt metadata quan trọng bằng code**: severity, event type, actor, tenant và outcome không nhận trực tiếp từ input chưa được xác minh.
- **Nếu buộc phải dùng text log**, escape backslash, CR, LF, tabs, quotes và control characters theo định dạng đã quy định; không chỉ xóa newline tùy tiện.
- **Bảo vệ toàn pipeline**: log của proxy, application, worker, collector, SIEM và dashboard có thể dùng các parser khác nhau.
- **Không log bí mật** chỉ vì JSON encoder xử lý newline tốt; bảo đảm redaction, quota, quyền truy cập và audit durability.
- **Kiểm thử nhiều tầng** bằng payload vô hại, round-trip parser, event counts và metadata assertions.
- **Xử lý đúng context khi xuất log**: HTML dashboard cần output encoding; CSV/spreadsheet cần cả CSV writer và công thức/cell policy riêng.

**Ghi nhớ:** *Một dòng giả trong nội dung user không bao giờ được trở thành một audit event có thẩm quyền.* Phòng vệ tốt nhất là tách **event structure do hệ thống kiểm soát** khỏi **field values chưa tin cậy**, serialize bằng encoder đúng định dạng và xác minh ranh giới ấy đến tận nơi log được sử dụng.
