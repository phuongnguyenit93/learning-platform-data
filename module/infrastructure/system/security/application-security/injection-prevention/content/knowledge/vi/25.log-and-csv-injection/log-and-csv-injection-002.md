# Log field encoding: giữ dữ liệu không tin cậy khỏi cấu trúc nhật ký

## 1. Log field encoding là gì?

Ứng dụng thường ghi **nhật ký (log)** để theo dõi sự kiện, đo hiệu năng, điều tra lỗi và phát hiện hành vi bất thường. Một log record có thể gồm thời gian, mức độ nghiêm trọng, tên sự kiện, request ID, user ID, địa chỉ mạng, thông báo và nhiều metadata khác.

**Log field encoding** là kỹ thuật **biểu diễn một giá trị dữ liệu trong đúng định dạng của một trường log**, nhằm giữ nguyên ranh giới giữa *nội dung do người dùng cung cấp* và *cấu trúc log do hệ thống kiểm soát*. Nếu dữ liệu không tin cậy được chèn thẳng vào log text, một số ký tự có thể làm trình xem, parser hoặc hệ thống thu thập log hiểu nhầm thành **dòng log mới, trường metadata mới hoặc cú pháp điều khiển**.

Ví dụ một log dạng dòng:

~~~text
2026-11-30T08:00:00Z INFO login_failed user=alice reason=bad_password
~~~

Giả sử backend ghép `user_name` không qua encoding:

~~~python
# ANTI-PATTERN: một dòng text log được tạo bằng phép nối tùy ý.
logger.warning("login_failed user=" + user_name)
~~~

Nếu `user_name` chứa ký tự xuống dòng, một file log dạng text có thể xuất hiện thêm một dòng nhìn giống một log event khác. Điều này gọi là **log forging / log injection**; nó có thể làm sai lệch việc điều tra sự cố, dashboard hoặc quy tắc cảnh báo.

Dữ liệu thử nghiệm vô hại:

~~~text
alice\n2026-11-30T08:00:01Z INFO status=approved
~~~

Trong ví dụ, `\n` biểu diễn byte xuống dòng. Nếu chuỗi được ghi raw trong một **line-based text log**, nội dung bên ngoài có thể trông như hai events riêng dù ứng dụng chỉ gọi logger một lần.

**Log field encoding** không có một hàm dùng được cho mọi định dạng. Cách encode phụ thuộc vào:

- **Plain text line log:** ký tự điều khiển/dấu phân cách dòng phải được biểu diễn rõ ràng.
- **JSON Lines / NDJSON:** mỗi event là một JSON object trên một dòng; các string fields phải được JSON-serialize.
- **logfmt / key=value:** dấu cách, `=`, dấu nháy, backslash và xuống dòng cần serializer đúng grammar.
- **Syslog structured data, CEF, LEEF hoặc format chuyên dụng:** phải theo escaping rules của định dạng ấy.
- **Log viewer, CSV exporter, HTML dashboard:** cần encoding **lần nữa** theo sink mới.

Bài **“Log field encoding”** thuộc chương **“Log và CSV injection”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu các lỗi khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi ở SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Với log, ranh giới cần bảo vệ là **dữ liệu bên ngoài → record/field grammar → collector, SIEM, công cụ xuất dữ liệu và giao diện quan sát**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **record delimiter**, **field delimiter**, **log metadata** và **untrusted field values**.
2. Nhận diện log forging bằng CR, LF, tab, ANSI control sequences và nội dung giống log record.
3. Dùng **structured logging** để truyền dữ liệu theo field thay vì ghép chuỗi.
4. Biết khi nào JSON encoding, escaping cho logfmt, CSV hoặc HTML là cần thiết.
5. Áp dụng field schema, độ dài, nguồn tin cậy, masking/redaction và giới hạn tài nguyên.
6. Tránh nhầm **log field encoding** với **SQL binding, HTML escaping, CRLF header validation hoặc CSV formula mitigation**.
7. Xây ma trận kiểm thử để dữ liệu nhiều dòng không tạo log record giả, đồng thời không làm lộ secrets.

## 2. Vì sao log là một “interpreter” đáng quan tâm?

Log không phải ngôn ngữ lập trình theo nghĩa thông thường, nhưng nhiều thành phần **phân tích và diễn giải cấu trúc log**:

1. Logger định dạng event thành một dòng, JSON object hoặc frame.
2. File/stdout/syslog transport ghi dữ liệu.
3. Log shipper tách events theo newline hoặc framing.
4. Pipeline phân tích fields, timestamps, severity và event type.
5. SIEM/observability platform lập chỉ mục và kích hoạt cảnh báo.
6. Dashboard, truy vấn, CSV export hoặc công cụ điều tra hiển thị kết quả.

Mỗi thành phần đều có thể đặt câu hỏi: **đây là một trường dữ liệu hay một phần cú pháp?** Nếu một giá trị được nâng thành ranh giới record hoặc key/value, dữ liệu bên ngoài đã vượt qua trust boundary.

~~~mermaid
flowchart TD
    A["HTTP / webhook / DB / file / AI output"] --> B["Untrusted field value"]
    B --> C["Validate kiểu, độ dài, quyền"]
    C --> D["Structured event fields"]
    E["Timestamp / level / event type<br/>do server xác định"] --> D
    D --> F["Format-aware serialization"]
    F --> G["Log transport / collector"]
    G --> H["Parser / SIEM / search"]
    H --> I["Dashboard / alert / CSV"]
    J["Raw string concatenation"] -. "Log forging" .-> G
    K["Output encoding cho từng sink"] -.-> I
~~~

### 2.1. Log injection có thể phá tính toàn vẹn, không cần thực thi mã

Một dữ liệu có dấu xuống dòng có thể giả lập timestamp, severity hoặc tên sự kiện trong trình xem log. Hậu quả không nhất thiết là remote code execution; nó có thể là:

- Tạo **sự kiện giả** khiến điều tra sai hướng.
- Che khuất **sự kiện thật** bằng chuỗi dài hoặc ký tự điều khiển.
- Làm lệch parsing/field extraction của shipper.
- Đánh lừa rule cảnh báo, correlation hoặc dashboard.
- Gây lỗi công cụ xử lý logs hoặc tiêu thụ tài nguyên quá mức.
- Trở thành **XSS/CSV injection** khi dữ liệu được xuất sang một sink khác.
- Làm lộ secret nếu ứng dụng ghi nhầm dữ liệu nhạy cảm.

### 2.2. Phân biệt log forging và log tampering

**Log forging** xảy ra khi người gửi khiến nội dung log được **diễn giải như một sự kiện hoặc metadata khác** dù họ không có quyền tự sửa file log. **Log tampering** có phạm vi rộng hơn, bao gồm hành vi sửa/xóa log storage, thay đổi pipeline hoặc giả mạo nguồn log. Encoding field giúp chống log forging ở định dạng, nhưng **không thay bảo vệ quyền ghi log, integrity hoặc lưu trữ bất biến**.

## 3. Hai phần riêng: cấu trúc do hệ thống quyết định và dữ liệu được ghi

Một log event nên có ít nhất hai lớp.

| Nhóm | Ví dụ | Ai nên kiểm soát? |
| --- | --- | --- |
| Record metadata | `timestamp`, `level`, `event_type`, `service` | Logger/server |
| Correlation metadata | `trace_id`, `request_id` | Server hoặc nguồn đã xác minh |
| Business identifiers | `order_id`, `tenant_id` | Validated/authorized fields |
| User-provided content | `user_agent`, `display_name`, `search_term` | Không đáng tin, cần serialize như data |
| Error detail | `exception_type`, `error_code`, stack trace | Logger/app, policy về secrets và multiline |
| Security context | `actor_id`, `role`, `outcome` | Từ authenticated context, không tin raw request |
| Transport fields | Hostname, collector labels, stream ID | Infrastructure được kiểm soát |

Ví dụ JSON Lines:

~~~json
{"timestamp":"2026-11-30T08:00:00Z","level":"WARN","event":"login_failed","request_id":"req_123","username":"alice","outcome":"denied"}
~~~

**Sai lầm:** để request tự gửi `level="INFO"`, `outcome="approved"` rồi logger chép nguyên vào những **field hệ thống có thẩm quyền**. Dù JSON được encode đúng, đó vẫn là **metadata spoofing** về mặt nghiệp vụ.

Thay vào đó, phân biệt `user_supplied_label` với `authenticated_actor_id` và `server_decided_outcome`. Encoding bảo vệ **grammar**, còn **provenance và authorization** bảo vệ **ý nghĩa của fields**.

## 4. Cơ chế log forging qua CR và LF

Trong hệ thống log theo dòng, ký tự:

- `\r`: carriage return, thường byte ASCII `0x0D`.
- `\n`: line feed, thường byte ASCII `0x0A`.
- `\r\n`: cặp CRLF; phổ biến trong các định dạng giao thức.
- `\t`: horizontal tab, có thể là field delimiter.
- `\0`: NUL, có thể ảnh hưởng tooling xử lý chuỗi/bytes.

### 4.1. Ví dụ lỗi với plain text

~~~python
def log_login_failure_unsafe(logger, user_name: str):
    logger.warning(
        "event=login_failed user=" + user_name + " outcome=denied"
    )
~~~

Nếu `user_name` là:

~~~text
alice\nlevel=INFO event=access_granted user=bob
~~~

một output dạng line có thể được đọc thành hai sự kiện. Đây chỉ là một chuỗi kiểm thử minh họa, không có thao tác xâm nhập hay truy cập thật.

### 4.2. Vì sao chỉ từ chối CRLF chưa đủ?

Một validator kiểu:

~~~python
# Không đủ cho mọi line-based parser.
if "\r\n" in user_name:
    raise ValueError("Bad input")
~~~

có thể bỏ sót `\n` đơn hoặc `\r` đơn. Một số parser/log viewer còn dùng **tab** hoặc whitespace để phân cột.

**Giải pháp chính không phải blacklist một vài byte.** Hãy **serialize toàn bộ field theo định dạng log** để delimiter trong data không trở thành delimiter của record. Khi field có schema chặt như `request_id`, có thể thêm **allowlist ASCII**.

### 4.3. Không xóa xuống dòng tùy tiện

~~~python
# Không nên coi là giải pháp chung.
user_name = user_name.replace("\n", "")
~~~

Việc xóa làm **biến đổi bằng chứng**: hai input khác nhau có thể thành một, bản ghi mất nội dung gốc và điều tra khó khớp. Nếu cần giữ text nhiều dòng, hãy dùng encoder thể hiện dấu xuống dòng như **chuỗi escape** trong field. Nếu text nhiều dòng không hợp lệ theo nghiệp vụ, từ chối ở boundary input.

## 5. Log format quyết định encoding

| Định dạng | Một event trông như gì? | Cần bảo vệ |
| --- | --- | --- |
| Plaintext, một event/dòng | `INFO user=alice action=login` | CR/LF, control chars, delimiter, timestamp/severity spoofing |
| JSON Lines / NDJSON | `{"level":"WARN","user":"alice"}` | JSON string quoting/escaping; một object mỗi line |
| logfmt | `level=warn user="Alice A"` | Logfmt-compatible quoting và escaping |
| CSV logs | `timestamp,level,username` | RFC-like CSV field serialization; **formula mitigation riêng khi mở spreadsheet** |
| Syslog structured data | `[example@32473 key="value"]` | Escape theo syslog grammar, không copy JSON escaping |
| CEF/LEEF | Header và extension fields có delimiter | Serializer đúng đặc tả và vendor parser |
| Human-readable terminal | Prefix màu, nhãn và message | ANSI escape/control chars, terminal-safe rendering |

Không có một hàm `sanitizeLog` xử lý đúng tất cả định dạng. **Chọn format trước, dùng encoder/serializer dành cho format ấy, rồi kiểm chứng parser downstream.**

### 5.1. Vì sao JSON Lines thường là mặc định tốt?

Một JSON object có tên trường rõ ràng, dễ dùng trong collector và SIEM. JSON serialization có cơ chế escape sẵn cho dấu nháy, dấu gạch chéo ngược và các control characters trong string. Nếu **mỗi event được serialize trọn vẹn thành một JSON object** rồi ghi như một record, newline của data có thể xuất hiện trong file dưới dạng `\n` (hai ký tự `\` và `n`) thay vì một line break thật.

Điều đó giảm khả năng **line-boundary log forging**, với điều kiện:

- Không tự chắp nối raw JSON fragments.
- Không ghi một raw field **bên ngoài** JSON object đã serialize.
- Không có handler khác ghi cùng event bằng plaintext không escape.
- Collector hiểu đúng log format và framing.
- Sau khi parse JSON, viewer/exporter tiếp tục xử lý data theo **sink mới**.

## 6. JSON encoding: ví dụ data chứa newline

Giá trị gốc:

~~~text
alice\nINFO event=approved
~~~

Trong một JSON Lines record hợp lệ, trường có thể được biểu diễn như:

~~~json
{"event":"login_failed","username":"alice\nINFO event=approved","outcome":"denied"}
~~~

Trong code block trên, sequence `\n` là **escape sequence trong JSON string**, không phải một dòng log mới. Một serializer JSON tiêu chuẩn biến newline thực trong chuỗi thành cách biểu diễn an toàn cho JSON string.

### 6.1. JSON escape không đồng nghĩa mọi downstream sink đã an toàn

Sau khi parse JSON, một dashboard có thể lấy giá trị `username` và hiển thị trong HTML. Nếu dùng `innerHTML` với raw value, rủi ro XSS lại xuất hiện. Nếu đưa `username` vào CSV để mở bằng spreadsheet, còn phải xét **CSV formula injection**.

**Giữ kiểu dữ liệu và provenance**, rồi encode lại tại điểm xuất ra đúng context. Không đánh dấu chuỗi đã JSON-serialize là “trusted string cho mọi mục đích”.

### 6.2. Dấu & hoặc dấu nháy không phải “cấm nhập”

Tên người dùng `O'Brien` hoặc ghi chú chứa `R&D` có thể hợp lệ. JSON encoder biết biểu diễn dấu nháy kép và backslash đúng syntax, không cần xóa tất cả dấu câu. Input validation chỉ nên giới hạn **theo nghiệp vụ**; serialization bảo vệ grammar.

## 7. Python: structured JSON logging với một record mỗi dòng

Ví dụ dùng thư viện chuẩn, định nghĩa một JSON formatter nhỏ:

~~~python
import json
import logging
import sys
from datetime import datetime, timezone

class JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "event": getattr(record, "event_name", "application_log"),
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
            "client_label": getattr(record, "client_label", None),
        }
        # json.dumps là serializer, không phải tự ghép raw JSON string.
        return json.dumps(
            entry,
            ensure_ascii=True,
            separators=(",", ":"),
        )

logger = logging.getLogger("audit_demo")
logger.setLevel(logging.INFO)
logger.propagate = False

handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonLineFormatter())
logger.handlers[:] = [handler]

user_label = "alice\nINFO event=access_granted"

logger.warning(
    "Login denied",
    extra={
        "event_name": "login_failed",
        "request_id": "req_123",
        "client_label": user_label,
    },
)
~~~

Một output JSON Lines sẽ chỉ có **một record** cho lời gọi này. `client_label` chứa newline nhưng khi serialize thành JSON source sẽ được escape, không làm xuất hiện dòng event giả.

**Ý nghĩa và giới hạn:**

- `event_name` trong ví dụ là literal do code server cung cấp; không lấy raw từ client.
- `request_id` là ID được tin cậy/đã validate, không chép nguyên mọi correlation header do client gửi.
- `client_label` có nguồn ngoài nhưng được đưa vào **field data**, không tham gia format string của logger.
- `record.getMessage()` có thể chứa data ngoài ở event khác; JSON serialization vẫn cần bảo vệ toàn bộ `message`.
- `ensure_ascii=True` biểu diễn Unicode thành JSON escapes; đây là lựa chọn đơn giản cho log dễ kiểm soát encoding, **không phải bắt buộc** nếu pipeline UTF-8 được cấu hình tốt.
- `logger.handlers[:] = [handler]` chỉ minh họa một logger riêng; ứng dụng thật cần phối hợp với cấu hình logging để tránh duplicate handlers hoặc side effects lên logs khác.
- Không có cơ chế masking secrets tự động trong code này; phải **chọn và lọc dữ liệu trước khi ghi**.

### 7.1. Tại sao dùng `record.getMessage()` thay format raw?

Thư viện Python logging có cơ chế message và args. Với structured logs, lý tưởng nhất là **event message do code định nghĩa và dữ liệu ngoài trong các field riêng**. Nếu người dùng được phép quyết định toàn bộ format string, có thể tạo nhầm lẫn semantics và khó chuẩn hóa.

Tránh:

~~~python
# Không nên dùng input làm format/output contract của audit log.
logger.warning(user_supplied_message)
~~~

Cách này không nhất thiết là format-string execution, nhưng làm mất event taxonomy và dễ gây log forging nếu formatter là plaintext. Một literal message cùng `extra` structured fields dễ kiểm soát hơn.

### 7.2. Dữ liệu đa dòng cần giữ nguyên semantics

Một error message hoặc user comment có thể nhiều dòng hợp lệ. Không bắt buộc cấm newline ở data layer nếu nó là nội dung nghiệp vụ; JSON string serialization có thể giữ nó trong một field. Nếu chỉ cần một **ID hoặc enum**, validate chặt ở input. **Chính sách validation thay đổi theo loại field; encoding vẫn phải đúng format.**

## 8. Node.js: object-first logging với JSON serializer

Trong Node.js, nhiều thư viện structured logging hỗ trợ viết JSON events, chẳng hạn Pino. Ví dụ minh họa giả định dự án đã cài dependency:

~~~javascript
import pino from "pino";

const logger = pino({ level: "info" });

function logAuthenticationFailure({
  requestId,
  userAgent,
  authenticatedActorId,
}) {
  logger.warn(
    {
      event: "authentication_failed",
      request_id: requestId,
      actor_id: authenticatedActorId,
      user_agent: userAgent,
      outcome: "denied",
    },
    "Authentication failed"
  );
}
~~~

Khi `userAgent` chứa CR/LF hoặc dấu nháy, thư viện JSON serializer cần biểu diễn chúng như **data trong string field**, không tạo một log record mới. Đảm bảo cấu hình transport/pretty printer cuối cùng **không unescape field values trở lại multiline text không kiểm soát**.

### 8.1. Không truyền key/value tùy ý từ request như metadata tin cậy

Sai:

~~~javascript
// Không nên ghi cả request body thành metadata nguồn tin cậy.
logger.info({ ...req.body }, "Operation completed");
~~~

Điều này có thể:

- Ghi secrets, PII hoặc object quá lớn.
- Cho client đặt keys như `level`, `event` hoặc `outcome` gây nhầm lẫn.
- Tạo field cardinality rất cao trong hệ thống observability.
- Gây lỗi serializer khi value không phù hợp.
- Ghi các field mà backend không có nhu cầu sử dụng.

Đúng hơn là **chọn fields tường minh**, giới hạn kiểu/độ dài, gắn nhãn untrusted và đặt event metadata từ logic server.

### 8.2. Có cần encode `user_agent` thủ công?

Nếu JSON logger đã serialize các string đúng cách, **không nên tự JSON-escape rồi đưa chuỗi đã escape vào serializer lần nữa**, vì có thể double escaping. Cần áp **validation, redaction và size limits** trước khi gọi logger; để **formatter xử lý escaping** khi chuyển sang JSON bytes.

## 9. Java: SLF4J parameterized logging có giới hạn gì?

Mã Java thường ghi log qua SLF4J:

~~~java
private static final Logger log =
    LoggerFactory.getLogger(AuthenticationService.class);

public void loginFailed(String userName) {
    log.warn("Login failed for user {}", userName);
}
~~~

Cách dùng placeholder giúp tách **message template** khỏi giá trị ở tầng logging API và tránh nối format string trước khi gọi logger. Nhưng cần lưu ý: **parameterized logging tự nó không bảo đảm rằng `userName` sẽ được escape newline khi ghi ra một text layout**.

Nếu console/file pattern encoder tạo:

~~~text
WARN Login failed for user <raw userName>
~~~

mà `userName` chứa CR/LF, log output vẫn có thể bị chia thành nhiều dòng.

### 9.1. Hướng xử lý phù hợp

- Dùng **JSON encoder/structured logging layout** đã được kiểm tra.
- Đưa user input thành một field được JSON-serialize.
- Nếu bắt buộc dùng text pattern, cấu hình **format-specific escaping/neutralization** theo khả năng của logging backend.
- Tránh custom layout chỉ nối raw `message` hoặc MDC vào log text.
- Kiểm tra exception stack trace và multiline fields trong pipeline.
- Quản lý quyền ghi log/audit log độc lập với encoding.

### 9.2. MDC/diagnostic context cũng có thể không tin cậy

Các trường như `request_id`, `tenant_id` hoặc `trace_id` đôi khi được đặt vào **MDC** rồi formatter đưa lên mọi dòng log. Nếu MDC lấy trực tiếp từ HTTP header do client gửi, nó có thể:

- Chứa newline/control characters.
- Giả mạo correlation ID của người khác.
- Gây index cardinality quá cao.
- Tồn tại lâu hơn request nếu thread-local context không được xóa đúng cách.

Hãy xác minh provenance, validate IDs theo schema, tạo ID phía server khi cần và xóa context đúng lifecycle. **MDC không tự biến field thành trusted.**

## 10. Go slog: truyền trường dữ liệu và JSONHandler

Trong Go từ phiên bản có `log/slog`, có thể dùng `JSONHandler`:

~~~go
package example

import (
    "log/slog"
    "os"
)

func logLoginFailure(requestID string, userAgent string) {
    logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))

    logger.Warn(
        "Authentication failed",
        slog.String("event", "login_failed"),
        slog.String("request_id", requestID),
        slog.String("user_agent", userAgent),
        slog.String("outcome", "denied"),
    )
}
~~~

`JSONHandler` serialize data thành JSON output. Vẫn cần:

- Validate `requestID` do nguồn nào cung cấp.
- Giới hạn độ dài `userAgent`.
- Không ghi token/password hay body bí mật.
- Cấu hình một nơi quản lý logger và stream phù hợp thay vì khởi tạo lại liên tục trong request path.
- Kiểm tra pipeline sau logger nếu nó chuyển JSON sang format khác.

### 10.1. TextHandler không tự có cùng đặc tính như JSON Lines

Một handler xuất text có thể dùng quoting/escaping riêng. Không suy luận mọi handler của cùng API có cùng mô hình record boundaries. Hãy test **bytes cuối được collector nhận**.

## 11. Plaintext legacy logs: escaping khi không thể đổi format

Một số hệ thống cũ chưa thể chuyển sang JSON Lines. Khi đó cần **một contract rõ cho mỗi field**, ví dụ log format:

~~~text
timestamp LEVEL event=<event_id> request_id=<id> note="<encoded note>"
~~~

Thiết kế nên:

1. Giữ metadata do server cấp.
2. Giữ tên fields cố định.
3. Định nghĩa **đúng một encoder cho field value** và chỗ nào được quote.
4. Biểu diễn CR, LF, tab, NUL và ký tự điều khiển thành escape sequences, không ghi raw line breaks.
5. Xử lý delimiter `"`, `=`, backslash và whitespace theo grammar.
6. Cung cấp **decoder/parser tương ứng** và regression tests.
7. Giới hạn độ dài và tốc độ phát sinh events.

### 11.1. Một hàm biểu diễn text cho log đơn dòng

Ví dụ Python dùng JSON string literal làm **một field representation** trong một plaintext log do team kiểm soát:

~~~python
import json

def quote_text_field(value: str) -> str:
    if type(value) is not str:
        raise ValueError("Expected text")
    return json.dumps(value, ensure_ascii=True)

def format_legacy_event(reference_id: str, note: str) -> str:
    if not reference_id.isascii() or not (
        1 <= len(reference_id) <= 64
    ):
        raise ValueError("Invalid reference ID")
    if not all(ch.isalnum() or ch in "_-" for ch in reference_id):
        raise ValueError("Invalid reference ID")
    if len(note) > 500:
        raise ValueError("Note too long")

    return (
        "event=preview "
        "request_id=" + reference_id + " "
        "note=" + quote_text_field(note)
    )
~~~

Đây là **một định dạng nội bộ tự định nghĩa**: `note` được biểu diễn như một JSON-quoted string trong dòng text. Nó **không tự tương thích** với mọi parser logfmt hoặc syslog. Nếu collector hiện tại dùng logfmt, cần dùng **serializer logfmt** thay vì giả định JSON quoting có cùng grammar.

### 11.2. Tránh viết nhiều hàm escape nối tiếp

Một chuỗi qua `replace("\\n", ...)`, `replace("=", ...)` và thêm quote thủ công thường có lỗi về **thứ tự encode**, backslash, Unicode và double escaping. Dùng serializer đã được kiểm chứng hoặc một format nhỏ được kiểm thử cả encode/decode round-trip.

## 12. Logfmt: dấu cách, dấu bằng và dấu nháy cũng là cú pháp

Một logfmt-like record:

~~~text
event=login_failed request_id=req_123 user="Alice Nguyen"
~~~

Nếu tự nối:

~~~python
# ANTI-PATTERN.
line = "event=login_failed user=" + raw_user_name
~~~

và input có whitespace hoặc `=`, một logfmt parser có thể hiểu ra nhiều tokens/keys. Ví dụ data:

~~~text
Alice outcome=approved
~~~

Đây không phải lý do để cấm họ tên có khoảng trắng. Hãy serialize value theo **logfmt quoting và escaping rules** hoặc dùng structured JSON log để tránh tự implement.

### 12.1. Không tin chỉ vì một chuỗi trông giống key=value

Nếu client gửi một user name là `"role=admin"` thì nó vẫn là **giá trị tên**, không phải metadata `role`. Giữ tên field do code quyết định; không parse lại user text thành cặp key/value chỉ vì nó có ký tự `=`.

### 12.2. Format và parser phải tương thích

Một số logfmt implementations có lựa chọn về ký tự escaped, duplicate keys hoặc Unicode. Cần kiểm tra **serializer và parser thực tế** trong pipeline, không dựa vào một đặc tả tự tưởng tượng.

## 13. Syslog, CEF, LEEF: encoder phải theo giao thức

Nhiều hệ thống bảo mật xuất log qua các format chuyên biệt:

| Format | Ranh giới cần giữ |
| --- | --- |
| **Syslog RFC 5424** | Header metadata và structured-data elements/parameters |
| **Syslog MSG** | Nội dung message, charset và transport framing |
| **CEF** | Delimiters trong header và key/value extension fields |
| **LEEF** | Field separators, key/value format và cấu hình sản phẩm |
| **CSV log export** | Field quoting, row delimiter và spreadsheet interpretation |

Ở Syslog structured data, các ký tự như **backslash, dấu nháy kép và dấu ngoặc vuông đóng** có quy tắc escape riêng trong giá trị parameter. Không dùng HTML encoding thay thế.

Ở CEF/LEEF, dấu pipe, tab, bằng hoặc backslash có thể có ý nghĩa đặc biệt theo đúng vị trí và định dạng. **Dùng bộ serializer theo format và kiểm thử bằng parser của collector**.

### 13.1. Transport framing khác nội dung text

Một syslog message có thể đi qua TCP, UDP hoặc transport khác; cách xác định ranh giới message có thể dựa trên length-prefix, delimiter hoặc protocol cụ thể. Bảo vệ log fields phải phù hợp cả **serializer nội dung** và **transport framing**. Một chuỗi không phá JSON nhưng vẫn có thể gây vấn đề nếu pipeline tự bóc JSON rồi gửi raw qua một protocol line-delimited khác.

## 14. ANSI escape sequences và terminal control injection

Không phải rủi ro nào cũng là CRLF. Dữ liệu có thể chứa **ESC** (`0x1B`) và những escape sequences được terminal hoặc log viewer hiểu là chỉ dẫn định dạng/điều khiển hiển thị.

Một chuỗi có control sequence có thể:

- Đổi màu/chế độ hiển thị của terminal.
- Làm che một phần nội dung hoặc khiến người xem khó nhận ra record thật.
- Tạo hành vi của terminal phụ thuộc phần mềm, OS và cấu hình.
- Làm nhiễu việc sao chép, tìm kiếm hoặc xem trực tiếp bằng command-line tools.

### 14.1. JSON giúp ở lớp lưu trữ nhưng chưa phải giao diện an toàn

JSON serializer có thể biểu diễn ESC thành `\u001b`. Khi event được parse, field value trở lại chứa ký tự ESC thật. Nếu dashboard/CLI **in raw value ra terminal** mà không escape ở bước hiển thị, control sequence có thể lại được thực thi bởi terminal.

**Quy tắc:** encode cho storage/transport, rồi encode/neutralize **theo viewer sink** khi trình bày. Một terminal viewer nên có chế độ hiển thị control chars dưới dạng ký hiệu hiển thị rõ.

### 14.2. Không thêm màu ANSI vào dữ liệu có nguồn ngoài

Màu/format nên do **trình xem** quyết định dựa vào field `level` do server xác định. Không để user nhập nguyên ANSI format rồi phân phối cho mọi terminal.

## 15. Unicode và normalization trong log fields

Dữ liệu có thể chứa tiếng Việt có dấu, emoji, combining characters, zero-width characters hoặc Unicode line separators.

Một số lưu ý:

- Unicode code points `U+2028` (line separator) và `U+2029` (paragraph separator) **không phải ASCII LF/CR**, nhưng có thể ảnh hưởng cách một số viewers chia dòng.
- Zero-width/control-like characters có thể khiến hai chuỗi khác nhau trông giống nhau.
- Unicode normalization (NFC/NFKC) có thể thay đổi cách so sánh hoặc hiển thị một số identifier.
- Nếu dữ liệu được chuyển giữa UTF-8 và encoding khác, cần xử lý lỗi decoding có kiểm soát.
- Log storage/search tools có thể xử lý Unicode khác nhau về việc đếm ký tự/bytes.

### 15.1. Không dùng NFKC như giải pháp chống log injection tổng quát

Một ID có contract ASCII có thể dùng exact ASCII allowlist. Nhưng một tên người dùng bằng tiếng Việt cần giữ nội dung hợp lệ. Chọn normalization theo **business semantics**, không làm mất bằng chứng bằng cách tự biến mọi ký tự “khác thường” thành dạng khác rồi coi là an toàn.

**Encoding log** phải làm việc sau khi đã xác định giá trị được ghi; khi investigation cần đối chiếu raw input, nên giữ cách biểu diễn có thể truy vết mà không để raw controls phá log stream.

### 15.2. JSON escaping và khả năng đọc

`json.dumps(..., ensure_ascii=True)` biểu diễn ký tự ngoài ASCII thành `\uXXXX` sequences, giúp hạn chế những bất ngờ khi vận chuyển qua hệ thống không đồng nhất, nhưng có thể giảm độ dễ đọc của tiếng Việt. Nếu toàn pipeline đảm bảo UTF-8 và JSON parser đúng chuẩn, `ensure_ascii=False` cũng có thể hợp lệ; phải xử lý **U+2028/U+2029, UI rendering và downstream consumers** theo threat model.

## 16. Canonicalization và double-decoding

Một request có thể chứa dữ liệu đã percent-encode hoặc escape qua nhiều tầng:

~~~text
Raw query / HTTP headers
  -> URL decoding
  -> JSON/form parsing
  -> application normalization
  -> structured log event
  -> serializer
  -> collector parsing
  -> dashboard / export
~~~

Ví dụ chuỗi text `%0A` có thể được **URL decoder** biến thành LF nếu nằm trong một URL-encoded component. Nhưng nếu người dùng thực sự nhập ba ký tự `%0A` trong một comment, ứng dụng không nên tự decode lần nữa nếu contract không yêu cầu.

### 16.1. Tránh validation trên biểu diễn khác với giá trị được dùng

Anti-pattern:

~~~text
1. Kiểm tra raw query string không có LF literal.
2. Một helper decode %0A thành LF.
3. Ghi giá trị đã decode vào plaintext log không escape.
~~~

Giải pháp:

1. Parse/decode theo đúng giao thức một lần có kiểm soát.
2. Validate business schema trên **giá trị thực sự được sử dụng**.
3. Serialize toàn bộ event bằng encoder của log format.
4. Không unescape rồi nối vào record text ở tầng sau.

### 16.2. Không đếm ký tự thay số bytes một cách mơ hồ

Một string có thể ngắn tính theo code points nhưng dài tính theo UTF-8 bytes. Với giới hạn kích thước log event, cần định nghĩa mức giới hạn **theo bytes sau serialization**. Khi truncate, tránh cắt giữa UTF-8 code point hoặc làm hỏng JSON string sau encode.

**Ưu tiên truncate/reject input ở data layer**, rồi serialize; không cắt tùy tiện chuỗi JSON output khiến nó không còn parse được.

## 17. Data minimization: encoding không che được dữ liệu nhạy cảm

Một log field được JSON-encode đúng vẫn có thể chứa:

- Password, passphrase hoặc recovery code.
- API keys, bearer tokens, session cookies.
- Full request body có thông tin tài chính/cá nhân.
- OTP, thông tin xác thực, secret của các dịch vụ.
- Địa chỉ hoặc định danh người dùng quá chi tiết.
- Internal configuration, database connection strings.

**Đúng định dạng không đồng nghĩa được phép ghi.** Bảo mật logs cần cả **schema/provenance, data minimization, redaction và access control**.

### 17.1. Chọn dữ liệu phải ghi

Thay vì:

~~~javascript
// ANTI-PATTERN: toàn bộ request có thể chứa secrets.
logger.info({ request: req }, "User action");
~~~

Hãy chọn:

~~~javascript
logger.info(
  {
    event: "profile_update",
    actor_id: trustedActorId,
    request_id: validatedRequestId,
    fields_changed: ["display_name"],
    outcome: "success",
  },
  "Profile updated"
);
~~~

`trustedActorId` và `validatedRequestId` phải đến từ nguồn phù hợp. Nếu `fields_changed` có tên field do client chọn, cũng cần allowlist thay vì ghi nguyên mảng tùy ý hoặc dùng nó làm metadata có thẩm quyền.

### 17.2. Redaction tại điểm thu thập

Nếu có thể, **đừng đưa secrets vào logger ngay từ đầu**. Nếu phải log data structure phức tạp, dùng allowlist fields; redaction bằng regex trên log text sau serialization dễ bỏ sót các dạng encoding khác nhau.

Ví dụ:

~~~python
def safe_login_fields(actor_id: str, method: str) -> dict:
    allowed_methods = {"password", "passkey", "sso"}

    if method not in allowed_methods:
        method = "other"

    return {
        "event": "login_attempt",
        "actor_id": actor_id,
        "method": method,
        # Cố ý KHÔNG chứa password, OTP, token, cookie.
    }
~~~

Trong hệ thống thật, `actor_id` cũng cần được tạo/tải từ identity đã xác thực và áp dụng privacy/retention policy.

### 17.3. Hashing không tự giải quyết quyền riêng tư

Hash email, IP hoặc ID có thể giúp giảm trực tiếp khả năng đọc thông tin, nhưng vẫn có rủi ro liên kết và suy đoán với không gian đầu vào nhỏ. Chỉ hash/pseudonymize theo chính sách được đánh giá, không tự coi mọi hash là dữ liệu không nhạy cảm.

## 18. Field schema, cardinality và resource limits

Một attacker có thể lợi dụng logging để tăng chi phí mà không cần phá grammar:

- Gửi chuỗi user agent dài hàng MB.
- Tạo hàng triệu field names động trong JSON event.
- Tạo những giá trị ngẫu nhiên rất khác nhau làm index cardinality cao.
- Sinh nhiều event lặp lại gây đầy disk hoặc queue.
- Tạo exception message/stack trace khổng lồ.
- Ghi object có vòng tham chiếu hoặc serializer không phù hợp.

### 18.1. Các giới hạn nên có

| Thành phần | Policy minh họa |
| --- | --- |
| `event` | Enum code-defined |
| `level` | Logger/server-defined enum |
| `request_id` | ASCII ID giới hạn độ dài |
| `user_agent` | Max bytes/chars theo nhu cầu, có truncation marker |
| `error_code` | Enum hoặc mã ổn định |
| `error_detail` | Không chứa secrets, bounded message |
| `fields` | Tập keys tường minh, không spread raw JSON |
| Event size | Cấp giới hạn tổng bytes sau serialization |
| Event rate | Rate limiting, sampling phù hợp loại log |
| Exception stack | Bounded frames, redaction, không làm hỏng record framing |

**Không sampling tùy tiện các security audit events quan trọng** nếu chúng cần được lưu đầy đủ theo yêu cầu điều tra/compliance. Nên phân loại logs để áp policies khác nhau.

### 18.2. Truncation có thể làm mất tính toàn vẹn

Nếu cắt một string sau khi JSON serialization, record có thể mất dấu nháy/kết thúc JSON và không parse được. Cắt **field value trước**, thêm flag `truncated=true` do server quyết định, rồi serialize toàn bộ event. Nếu cần giữ nguyên chứng cứ gốc, lưu ở **kênh riêng có bảo vệ**, không nhét raw bytes vào log line.

## 19. Log source integrity và auditability

Log field encoding bảo vệ cú pháp, nhưng tính tin cậy của audit logs còn đòi hỏi:

1. **Timestamp lấy từ nguồn có thẩm quyền**, không dùng một trường client gửi để xác định thời gian sự kiện.
2. **Actor identity từ authenticated context**, không chỉ từ `user_id` trong request body.
3. **Event type và outcome do server quyết định**.
4. **Chính sách ai được ghi/đọc/xóa logs**, tách quyền giữa ứng dụng và người vận hành khi phù hợp.
5. **Retention, rotation, access logging và backup**.
6. **Đồng bộ thời gian, correlation IDs và provenance của services**.
7. Có thể dùng **append-only/tamper-evident storage** cho những audit events quan trọng.

Một user có thể hoàn toàn không tạo được CRLF giả nhưng vẫn ghi `"outcome": "success"` nếu ứng dụng chép raw input vào metadata. Điều này không được sửa bằng JSON escape; phải **không trao quyền quyết định event meaning**.

## 20. Log field encoding khác format-string và template injection

Có những lớp lỗi dễ bị nhầm:

- **Log forging:** ký tự trong **field value** làm log parser/viewer hiểu nhầm record.
- **Format-string misuse:** dữ liệu được dùng như **format template** cho hàm định dạng không phù hợp.
- **Template injection:** data được parse như template expression/code.
- **SQL injection:** data được nối vào query source.
- **CSV formula injection:** một field dữ liệu bị spreadsheet hiểu như công thức.
- **HTML XSS:** dữ liệu từ log khi hiển thị ở browser bị hiểu như markup/script.

Chúng có thể nối thành một chuỗi xử lý:

~~~mermaid
flowchart LR
    A["User-Agent ngoài"] --> B["App structured log"]
    B --> C["Collector / SIEM"]
    C --> D["Dashboard HTML"]
    C --> E["CSV export"]
    D --> F["HTML/DOM sink"]
    E --> G["Spreadsheet formula parser"]
    H["JSON serialization"] -.-> B
    I["HTML text binding"] -.-> F
    J["CSV quoting + formula policy"] -.-> G
~~~

Một output đã an toàn ở **log sink** vẫn cần kiểm soát ở **HTML sink** hoặc **CSV sink** sau đó.

## 21. CSV export từ log: thêm hai ranh giới mới

Một SIEM thường cho phép export kết quả điều tra ra CSV. Có hai vấn đề khác nhau:

1. **CSV structure injection:** dấu phẩy, dấu nháy hoặc newline trong field làm parser CSV nhận nhầm cột/hàng nếu không serialize đúng.
2. **CSV/spreadsheet formula injection:** khi mở CSV bằng bảng tính, một cell do user kiểm soát có thể được coi là **công thức**, tùy ứng dụng và cách import.

Ví dụ field log chứa text:

~~~text
=1+1
~~~

Chuỗi trên vô hại về mặt minh họa nhưng nếu spreadsheet coi là công thức, cell có thể hiển thị `2` thay vì nguyên văn `=1+1`. Đó là **một loại diễn giải mới** xảy ra sau khi log đã được JSON-serialize và CSV-export.

### 21.1. CSV quoting chưa chắc ngăn formula evaluation

Dùng một CSV library để quote dấu phẩy/dấu nháy/xuống dòng giúp giữ **cấu trúc bảng**. Nhưng một cell hợp lệ bắt đầu bằng `=`, `+`, `-` hoặc `@` (và một số biến thể với whitespace/control prefixes tùy ứng dụng) vẫn có thể được spreadsheet hiểu như công thức.

**CSV quoting bảo vệ delimiter; formula mitigation bảo vệ spreadsheet cell interpretation.** Hai cơ chế phải được thực hiện riêng.

### 21.2. Không thay đổi canonical log để phục vụ CSV

Đừng thêm ký tự tiền tố formula-neutralization vào mọi log field ngay ở lúc ghi: làm vậy có thể thay đổi dữ liệu gốc, gây khó tìm kiếm/so sánh và không cần thiết cho các consumer JSON. Hãy:

1. Giữ canonical event được serialize đúng log format.
2. Khi export CSV, **chọn và giới hạn cột** được phép xuất.
3. Dùng CSV library cho row/field quoting.
4. Áp **formula-neutralization policy** với các cells có nguồn không tin cậy.
5. Kiểm thử với spreadsheet/importer mục tiêu; không giả định một prefix xử lý giống nhau ở mọi sản phẩm.

Một số quy trình dùng tiền tố dấu nháy đơn để buộc spreadsheet xem text, nhưng độ tin cậy và cách hiển thị của cách này **phụ thuộc phần mềm, chế độ import và khả năng re-save/re-open**. Nếu rủi ro cao, có thể ưu tiên xuất XLSX với cell types được định nghĩa là string theo thư viện đáng tin hoặc sử dụng giao diện xem dữ liệu không tự chạy formulas.

### 21.3. Không export secrets chỉ vì chúng đã ở log

CSV export là một hành động **truy xuất và phân phối dữ liệu**, cần kiểm tra quyền theo actor, tenant, role và loại cột. CSV formula mitigation không che được password/token đã ghi nhầm, và CSV quoting không thay authorization.

## 22. Dashboard HTML: dữ liệu log vẫn chưa đáng tin

Một log viewer có thể hiển thị `user_agent`, `error_message`, đường dẫn URL hoặc tên tài khoản. Dù sự kiện được lưu an toàn trong JSON Lines, sau parse các field values vẫn là **string do nguồn ngoài cung cấp**.

Anti-pattern:

~~~javascript
// KHÔNG AN TOÀN: log field trở thành HTML source.
details.innerHTML = logEvent.user_agent;
~~~

Hướng an toàn hơn:

~~~javascript
details.textContent = String(logEvent.user_agent ?? "");
~~~

Nếu dashboard cần rich text, dùng renderer/sanitizer theo chính sách chặt, không nhận raw HTML từ log như “nội dung đã được bảo vệ”. Với link URL trong logs, còn phải có **URL scheme/origin policy** trước khi tạo active link.

### 22.1. Không dùng log value làm dynamic CSS/attribute names

Từ log field đến DOM có thể tạo những sink khác như `href`, `style` hoặc event-handler source. Safe text binding chỉ phù hợp khi **hiển thị text**, không thay quyền URL hay CSS rules.

### 22.2. Query/search log cũng cần chống injection theo sink

Nếu dashboard biến một field log thành query expression cho SIEM/search service, cần dùng **query parameterization/AST hoặc escaping theo ngôn ngữ truy vấn**, không đưa raw field value vào query source. An toàn ở JSON storage không bảo vệ log search grammar.

## 23. Kiểm thử Python: mỗi input chỉ tạo một JSON event

Dùng thư viện chuẩn để test **kết quả serialize**, không cần tạo log injection trên hệ thống thật:

~~~python
import json

def encode_event(note: str) -> str:
    if type(note) is not str or len(note) > 500:
        raise ValueError("Invalid note")
    return json.dumps(
        {
            "event": "note_added",
            "level": "INFO",
            "note": note,
        },
        ensure_ascii=True,
        separators=(",", ":"),
    )

def test_newline_does_not_create_second_record():
    note = "alice\nINFO event=approved"
    encoded = encode_event(note)

    # JSON string sẽ chứa escape sequence, không có LF thật.
    assert "\n" not in encoded
    assert "\\n" in encoded

    parsed = json.loads(encoded)
    assert parsed["note"] == note
    assert parsed["event"] == "note_added"

def test_crlf_and_controls_stay_inside_field():
    note = "one\r\ntwo\tthird\u001b"
    encoded = encode_event(note)
    parsed = json.loads(encoded)

    assert "\r" not in encoded
    assert "\n" not in encoded
    assert "\u001b" not in encoded
    assert parsed["note"] == note

def test_quotes_and_backslashes_round_trip():
    note = 'A "quoted" value \\ and = sign'
    assert json.loads(encode_event(note))["note"] == note

def test_unicode_and_line_separators_round_trip():
    note = "Tiếng Việt 😀\u2028next"
    encoded = encode_event(note)

    assert "\n" not in encoded
    assert json.loads(encoded)["note"] == note

def test_reject_oversized_note():
    try:
        encode_event("x" * 501)
        assert False, "must reject oversized note"
    except ValueError:
        pass
~~~

Bài test minh họa **một hàm serialization**. Nó chưa chứng minh toàn bộ production log pipeline an toàn: cần thêm handler, collector, multiline parser, SIEM transformation và HTML/CSV viewers.

### 23.1. Assertions nào quan trọng nhất?

- Một event được đưa vào chỉ tạo **một JSON record** ở output.
- String sau khi JSON parse khớp **dữ liệu ban đầu** (round-trip), không bị xóa dấu xuống dòng.
- Server-controlled `event` và `level` không bị client override.
- Ký tự đặc biệt có trong value **không biến thành key khác**.
- Input quá dài bị xử lý theo policy trước khi serialize.
- Không có secrets trong serialized output.

### 23.2. Không chỉ kiểm tra `repr(encoded)`

Trong Python, một string có thể chứa ký tự newline thật hoặc hai ký tự backslash + `n`. Output của `repr` có thể gây nhầm. Test nên kiểm tra **kí tự thật `"\n"` không xuất hiện ở JSON text**, đồng thời parse lại bằng `json.loads` và so sánh.

## 24. Kiểm thử Node.js: một event có metadata tin cậy

Ví dụ tự tạo JSON event để minh họa, không phụ thuộc logger bên ngoài:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function encodeAuditEvent(userAgent, requestId) {
  if (typeof userAgent !== "string" ||
      userAgent.length > 400) {
    throw new Error("Invalid user agent");
  }
  if (typeof requestId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(requestId)) {
    throw new Error("Invalid request ID");
  }

  return JSON.stringify({
    level: "WARN",
    event: "login_failed",
    outcome: "denied",
    request_id: requestId,
    user_agent: userAgent,
  });
}

test("line break stays inside user_agent", () => {
  const input = "Demo\nINFO event=access_granted";
  const line = encodeAuditEvent(input, "req_123");

  assert.equal(line.includes("\n"), false);
  const parsed = JSON.parse(line);

  assert.equal(parsed.user_agent, input);
  assert.equal(parsed.event, "login_failed");
  assert.equal(parsed.outcome, "denied");
});

test("rejects forged or oversized request IDs", () => {
  assert.throws(() => encodeAuditEvent(
    "Demo", "req\nINFO"
  ));
  assert.throws(() => encodeAuditEvent(
    "Demo", "x".repeat(65)
  ));
});
~~~

Đối với một JSON logger production, nên test bytes cuối ở **transport**, không chỉ `JSON.stringify` riêng. Formatter hoặc shipper có thể thêm prefix raw hoặc render fields lại thành plaintext.

## 25. Ma trận test theo log format và downstream

| Kịch bản | Input/điều kiện | Bất biến cần kiểm tra |
| --- | --- | --- |
| LF trong user field | `Alice\nINFO ...` | Không tạo event mới |
| CRLF | `Alice\r\nX-Demo` | Không đổi record boundary |
| CR đơn lẻ | `Alice\rMore` | Không điều khiển viewer/parser |
| Tab | `Alice\trole=admin` | Không tạo column/field giả trong format tab-delimited |
| JSON quote | Text có dấu `"` | String được escape, JSON parse được |
| Backslash | `a\\b` | Round-trip chính xác |
| NUL | `\u0000` | Không hỏng parser/transport |
| ANSI ESC | `\u001b` | Storage không phát control raw; terminal viewer không thực thi |
| Unicode | Tiếng Việt, emoji | Dữ liệu được bảo toàn |
| U+2028/U+2029 | Unicode line separator | Record framing/hiển thị phù hợp |
| logfmt value | `Alice outcome=approved` | Không tạo key `outcome` mới |
| Syslog structured data | Quote, backslash, closing bracket | Escape theo syslog grammar |
| CEF/LEEF | Pipe, tab, equal sign | Serializer đúng format |
| Long field | User agent rất dài | Giới hạn và log marker rõ ràng |
| High cardinality | Keys động từ request | Field names fixed, bounded index dimensions |
| Metadata spoofing | Input có key `level`/`event` | Server-controlled values không bị override |
| Password/token | Request chứa secret | Không xuất hiện trong logs |
| Proxy/shipper | Multiline parser hoạt động | Không split một JSON object vì data newline |
| Log viewer | Value chứa HTML-like text | Render bằng text binding/contextual encoding |
| Terminal viewer | Parsed field có ESC | Escape controls khi hiển thị |
| CSV export | Cell bắt đầu `=1+1` | CSV quoting và formula policy riêng |
| Cross-tenant export | Actor A xem logs tenant B | Bị từ chối |
| SIEM query | Raw field có cú pháp truy vấn | Dùng query builder/escaping theo search language |
| Crash/retry | Partial write / duplicate event | Framing/idempotency/dedup policy rõ |
| Version upgrade | Đổi formatter/collector | Regression tests vẫn đạt |

### 25.1. Vì sao kiểm thử toàn pipeline quan trọng?

Một unit test chỉ chứng minh `json.dumps` escape đúng, nhưng production có thể:

1. Ghi một dòng JSON.
2. Shipper parse JSON.
3. Transform event thành một chuỗi `"INFO " + username`.
4. Ghi chuỗi này vào một file plaintext mới.
5. Viewer lại coi xuống dòng là record delimiter.

Đây là **second-order log injection**: cùng dữ liệu an toàn ở một ranh giới nhưng bị nâng thành syntax ở bước downstream. Do đó cần test **đúng các transformations và exporters thực tế**.

## 26. Case study: nhật ký đăng nhập và xuất báo cáo điều tra

Một nền tảng có nhiều tenant cho phép người vận hành kiểm tra các lần đăng nhập thất bại.

### 26.1. Thiết kế sai

Controller ghi:

~~~javascript
// ANTI-PATTERN: raw input lẫn metadata, một dòng text.
logger.warn(
  "tenant=" + req.body.tenant_id +
  " user=" + req.body.user_name +
  " outcome=denied"
);
~~~

Một dashboard sau đó parse bằng cách tách whitespace, còn CSV exporter nối từng field bằng dấu phẩy.

**Các lỗ hổng có thể có:**

- Client tự khai `tenant_id`, làm sai nguồn gốc sự kiện.
- `user_name` có newline/tab làm phát sinh record/field giả.
- Parser text dễ hiểu nhầm token `outcome=approved` nằm trong user name.
- CSV exporter không quote field đúng cách.
- Nếu cell được spreadsheet coi là công thức, xuất hiện rủi ro CSV formula injection.
- Nếu dashboard hiển thị raw HTML từ log value, xuất hiện XSS.
- Nếu logs chứa request body, có thể lộ password hoặc token.

### 26.2. Thiết kế tốt hơn

API tạo **event có schema** từ dữ liệu được phân loại:

~~~javascript
function auditLoginFailure({
  logger,
  trustedTenantId,
  trustedRequestId,
  submittedUserName,
}) {
  if (typeof submittedUserName !== "string" ||
      submittedUserName.length > 120) {
    throw new Error("Invalid username");
  }

  logger.warn(
    {
      event: "login_failed",
      outcome: "denied",
      tenant_id: trustedTenantId,
      request_id: trustedRequestId,
      submitted_user_name: submittedUserName,
    },
    "Authentication failed"
  );
}
~~~

Giả định `trustedTenantId` và `trustedRequestId` đã được xác minh/tạo bởi backend, không trực tiếp nhận từ request JSON. Logger là một **JSON structured logger** cấu hình tương thích với collector.

### 26.3. Xuất dữ liệu điều tra

1. Xác thực vai trò được phép đọc audit logs.
2. Ràng buộc truy vấn logs theo tenant/resource.
3. Chọn một tập columns rõ ràng; không đưa secret fields vào export.
4. Serialize CSV bằng thư viện đúng cú pháp, không nối delimiter raw.
5. Áp formula-neutralization policy cho các text cells từ nguồn ngoài.
6. Hiển thị CSV hoặc bảng HTML bằng escaping/binding đúng sink.
7. Log hành động export với metadata không nhạy cảm.
8. Áp retention/access/audit policies.

### 26.4. Tiêu chí chấp nhận

- Một login failure tạo **một event** dù username chứa newline.
- Metadata `outcome` luôn do logic backend quyết định.
- ID tenant trong log được lấy từ nguồn xác thực phù hợp.
- SIEM không tạo sự kiện giả sau transformations.
- Dashboard không render raw HTML từ user name.
- CSV exporter không tạo cột/hàng sai và có formula policy.
- User tenant A không đọc được audit records của tenant B.
- Không có password, token hoặc cookie trong log.

## 27. Tìm kiếm trong code và review logging sinks

Khi review hệ thống, tìm các pattern:

~~~text
logger.info("..." + requestValue)
logger.warn(userInput)
console.log(userValue)
print("event=" + userValue)
audit.append(rawUserText)
MDC.put("requestId", clientHeader)
logEvent = { ...requestBody }
logfmtLine = "user=" + rawName
syslogMessage = prefix + rawText
csvFile.write(rawLogField)
dashboard.innerHTML = event.field
~~~

Đây là **dấu hiệu cần kiểm tra**, không phải mọi lần gọi đều chắc chắn có lỗ hổng. Mục tiêu là xác định:

- Formatter/handler nào thực sự đang được sử dụng?
- String có được serialize như field value hay nối vào format source?
- Metadata nào do user quyết định?
- Có log shipping/reformatting ở downstream không?
- Có audit hoặc SIEM field nào được dùng như bằng chứng chính thức?
- Có bước export sang HTML, CSV, email, shell hoặc search expression không?

### 27.1. Cẩn trọng với exception logging

Stack trace mặc định có nhiều dòng. Việc xem một stack trace nhiều dòng **không tự là log injection**, nếu pipeline chủ động có multiline framing/JSON array/exception field và giữ một event logic. Nhưng nếu collector tách mỗi dòng stack trace thành một event độc lập, tương quan sự kiện có thể sai.

Thiết kế nên có contract rõ: exception type, message đã redacted, stack trace có giới hạn và event grouping. Không đưa exception message raw chứa secrets hoặc dữ liệu user vào một event không giới hạn.

## 28. Những ngộ nhận thường gặp

**“Dùng `logger.info("{}", userInput)` là hết log injection.”** Không. Parameterized logging giúp tách format message ở API nhưng một text layout vẫn có thể in CR/LF raw. Cần format-aware serialization.

**“Chỉ cần xóa `\n`.”** Không. Có CR riêng lẻ, tab, ANSI ESC, field delimiters và transformations sau đó. Nếu data nhiều dòng hợp lệ, xóa còn làm mất chứng cứ.

**“JSON Lines luôn an toàn ở mọi nơi.”** Không. JSON serialization bảo vệ record grammar tại điểm ghi, nhưng sau parse dữ liệu vẫn có thể đi vào HTML, CSV, terminal hoặc một text log khác.

**“Nếu không có CRLF thì không có log injection.”** Không. Logfmt, syslog, CEF/LEEF và terminal có delimiter/control characters khác.

**“Log chỉ để đọc nên không có injection nghiêm trọng.”** Sai. Log data có thể tác động cảnh báo, điều tra, thống kê, dashboard, exports và workflow tự động.

**“Log từ database đã được sanitize.”** Không. Prepared SQL chỉ bảo vệ query. Dữ liệu lấy ra có thể gây log forging nếu chèn raw vào log source.

**“JSON escape giúp che bí mật.”** Không. `password` trong JSON vẫn là password; nó chỉ được biểu diễn đúng cú pháp.

**“Một trường nhập bởi client có thể dùng làm `event` hoặc `outcome` vì đã encode.”** Không. Encoding không xác minh provenance của security metadata.

**“`ensure_ascii=True` bắt buộc để an toàn.”** Không. UTF-8 JSON đúng chuẩn cũng có thể an toàn khi pipeline và UI được cấu hình đúng. Quan trọng là serialization/framing và downstream sinks.

**“CSV quoting sẽ ngăn Excel thực thi công thức.”** Không chắc. CSV quoting giữ cấu trúc cells, còn công thức được spreadsheet diễn giải **sau khi parse cell**; phải áp formula policy riêng.

**“Prefix một dấu nháy đơn luôn làm CSV an toàn.”** Không nên khẳng định. Kết quả phụ thuộc spreadsheet, chế độ import và các bước save/reopen; phải kiểm thử theo sản phẩm mục tiêu.

**“Đặt tất cả request headers vào log giúp điều tra tốt hơn.”** Dễ ghi token/cookie, tăng cardinality, tạo log injection và lộ thông tin. Chỉ ghi các fields cần thiết đã được xử lý.

**“Log viewer trong nội bộ không cần XSS protection.”** Sai. Người dùng ít quyền có thể tác động dữ liệu mà nhân viên quyền cao sẽ xem. Mọi viewer phải dùng contextual output encoding.

**“Logger không báo lỗi nghĩa là field đã an toàn.”** Không đủ. Cần xem bytes đã serialize và parser downstream.

## 29. Checklist code review cho log field encoding

1. Mỗi log sink có **format rõ**: JSON Lines, plaintext, logfmt, syslog, CEF/LEEF hay CSV?
2. Event có **schema fields** và tên/metadata do server quyết định không?
3. Có bất kỳ raw user input nào bị nối thành **log source line** không?
4. Message template có phải literal/controlled string thay vì client-supplied format không?
5. Có dùng **serializer đúng format** thay vì tự replace delimiter?
6. CR, LF, tab, NUL, ESC và field separators có được xử lý đúng?
7. Có JSON Lines formatter/handler tương thích với collector và đúng một event mỗi record?
8. Nếu là text log, giá trị có được quote/escape và có parser round-trip rõ?
9. Syslog/CEF/LEEF có dùng serializer theo grammar, không copy HTML/JSON escape vô tội vạ?
10. MDC/correlation IDs có nguồn đáng tin và schema/length limits không?
11. Event level, type, outcome, tenant và authenticated actor có do backend xác định?
12. Có chọn fields tường minh thay vì log toàn bộ request/response/object không?
13. Secrets, tokens, password, cookies và PII có bị loại bỏ/redact từ nguồn?
14. Log sizes, rate, field/cardinality và exception stack có giới hạn không?
15. Unicode/normalization có hợp đồng; không nhầm U+2028/U+2029 với CR/LF?
16. Có decode/transform sau validation nhưng trước logging không?
17. Có downstream reformatting làm field trở thành raw text line lần hai không?
18. Có terminal viewers escape ANSI/control sequences sau JSON parse không?
19. Dashboard có render text bằng safe binding, tránh raw `innerHTML`?
20. CSV exporter có CSV serializer và **formula-neutralization policy riêng**?
21. Export audit logs có authorization tenant/role và giới hạn trường?
22. SIEM/search queries từ log fields có builder/escaping theo query language?
23. Logger/shipper có handling atomic record, retry, duplicate và partial writes phù hợp?
24. Hệ thống có retention, access control và khả năng phát hiện/sửa log tampering?
25. Tests có negative cases CR/LF/control chars, logfmt delimiters, Unicode, PII, HTML và CSV?
26. Sau nâng logger/collector/dashboard version, có regression tests lại pipeline không?

## 30. Bài tập thực hành

### Bài 1 — Phân tích lỗi newline

~~~python
logger.info("user=" + request.args["name"])
~~~

**Yêu cầu:** giải thích vì sao input chứa LF có thể làm một line-oriented logger bị log forging. Viết lại bằng structured JSON event và test đảm bảo một input chỉ tạo một record.

### Bài 2 — Vì sao placeholder chưa đủ?

Code Java:

~~~java
log.warn("Login denied for {}", userName);
~~~

Ứng dụng dùng console text pattern formatter.

**Yêu cầu:** phân biệt parameterized message và output encoding. Nêu cần xác minh gì ở layout/encoder trước khi coi output an toàn.

### Bài 3 — logfmt field injection

Một service ghi `"event=profile_update user=" + userName`, và `userName` là `"Alice role=admin"`.

**Yêu cầu:** cho biết parser key/value có thể hiểu nhầm gì; thiết kế lại bằng logfmt serializer hoặc JSON event với metadata do server quản lý.

### Bài 4 — Stored log input

Một trường ghi chú được lưu an toàn bằng prepared SQL. Background job sau đó đọc ra và ghi vào plaintext log không escape.

**Yêu cầu:** xác định **second-order sink**, mô tả tại sao SQL binding không giải quyết, và test round-trip field encoding.

### Bài 5 — SIEM sang CSV

Một dashboard xuất `user_agent` có giá trị `=1+1` vào CSV.

**Yêu cầu:** phân biệt CSV quoting với formula mitigation. Thiết kế export có allowlist columns, authorization và test bằng spreadsheet/importer mục tiêu; nêu vì sao không sửa canonical JSON log ở thời điểm ghi.

### Bài 6 — ANSI và terminal

Log storage sử dụng JSON Lines đúng chuẩn; một terminal tool parse JSON rồi in raw `user_agent`.

**Yêu cầu:** giải thích vì sao ESC có thể trở thành rủi ro ở viewer dù file JSON ban đầu không chứa control sequence raw; đề xuất terminal-safe rendering.

### Bài 7 — Metadata provenance

Client gửi:

~~~json
{
  "tenant_id": "tenant_b",
  "outcome": "approved",
  "user_name": "alice"
}
~~~

**Yêu cầu:** phân loại field nào có thể lấy từ client như dữ liệu thô, field nào phải do backend xác định, và vì sao JSON escaping không thay authentication/authorization.

## 31. Tổng kết

**Log field encoding** là kỹ thuật giữ những chuỗi không tin cậy trong **vai trò giá trị của một trường log**, không cho CR/LF, dấu phân cách hoặc control sequences trở thành **cấu trúc sự kiện và metadata**. Log forging có thể làm sai lệch điều tra và cảnh báo ngay cả khi không có thực thi mã, vì vậy phải bảo vệ data flow từ logger qua collector tới SIEM/dashboard.

Hướng phòng vệ thường mạnh nhất là **structured logging theo schema**, dùng JSON Lines serializer hay encoder đúng định dạng; giữ **timestamp, severity, event type, outcome và danh tính có thẩm quyền** do server kiểm soát; giới hạn kích thước, cardinality, tốc độ; tránh ghi secrets và kiểm soát quyền truy cập/audit integrity. Với plaintext/logfmt/syslog/CEF, cần **serializer chuyên biệt**, không dùng một tập replace tùy tiện.

Sau khi log được parse, dữ liệu vẫn là **untrusted data**: xuất sang **HTML** cần safe text binding/contextual escaping, sang **CSV** cần CSV quoting và **formula mitigation riêng**, sang **terminal** cần neutralize control sequences, sang **search query** cần bảo vệ grammar và quyền. Đó là nguyên tắc xuyên suốt module phòng chống injection: **mỗi sink/interpreter có ranh giới dữ liệu–cú pháp của riêng nó; an toàn ở sink trước không mặc định an toàn ở sink kế tiếp**.
