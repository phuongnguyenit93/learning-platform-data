# Audit rejected input: ghi nhận dữ liệu bị từ chối mà không tạo thêm log hoặc CSV injection

Trong một hệ thống phần mềm, dữ liệu đầu vào có thể bị từ chối vì sai kiểu, vượt giới hạn, không đúng schema, không đủ quyền, không đạt chính sách import hoặc có dấu hiệu lạm dụng. Những quyết định **từ chối** là nguồn thông tin quan trọng để debug, phát hiện tấn công, xác định vấn đề tích hợp và điều tra sự cố. Nhưng nếu ứng dụng ghi nguyên nội dung bị từ chối vào log, email cảnh báo, bảng điều khiển hoặc CSV báo cáo, nó có thể vô tình biến dữ liệu nguy hiểm thành **cú pháp của một ngôn ngữ mới**.

**Audit rejected input** là thiết kế và triển khai **bản ghi kiểm toán có cấu trúc về quyết định từ chối**, sao cho hệ thống lưu được luồng nào bị từ chối, tại đâu, theo chính sách nào và vì lý do gì, **mà không để payload không tin cậy điều khiển cấu trúc log, danh tính sự kiện, bảng tính hoặc công cụ phân tích**. Chủ đề này thuộc chương **Log và CSV injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Nó vận dụng nguyên tắc chung khi phòng SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: dữ liệu chưa tin cậy không được tự trở thành lệnh, truy vấn hoặc cú pháp thực thi.

Một payload bị từ chối tại HTTP endpoint **không tự trở thành an toàn khi được đưa vào log**. Nếu trường đó chứa ký tự xuống dòng, nó có thể gây **log forging** trong log dạng text. Nếu được xuất thành CSV và phần mềm bảng tính diễn giải cell bắt đầu bằng công thức, nó có thể tạo **CSV/formula injection**. Nếu log viewer đưa trường vào HTML parser qua innerHTML, nó có thể trở thành **DOM XSS**. Mỗi điểm tiêu thụ dữ liệu là một trust boundary riêng.

> **Nguyên tắc cốt lõi:** Audit **quyết định và metadata đáng tin**, không mặc định audit toàn bộ payload. Dùng event type/reason code/schema do server sở hữu, chỉ ghi field tối thiểu, giới hạn kiểu/kích thước, redact dữ liệu nhạy cảm, serialize an toàn và encode theo sink downstream.

Những ví dụ bên dưới sử dụng dữ liệu giả và canary vô hại, dành cho fixture/unit test hoặc ứng dụng được cấp phép. Không cần thử nghiệm trên hệ thống bên thứ ba.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **rejected input vẫn là untrusted input**, kể cả sau khi validation, WAF hoặc parser từ chối.
- Xác định quyết định từ chối cần audit và những lỗi chỉ nên ghi telemetry tổng hợp.
- Phân biệt **audit event**, **application log**, **security alert** và **raw forensic evidence**.
- Thiết kế sự kiện **input.rejected** với schema cố định, reason code allowlist, provenance, outcome và policy version.
- Tránh cho dữ liệu người dùng điều khiển **eventType**, **timestamp**, **level**, **principalId**, **tenantId** hoặc **decision**.
- Quyết định có cần ghi trích đoạn value, độ dài, classification hoặc fingerprint không; bảo vệ PII, token và secret.
- Ngăn CR/LF log forging, ký tự điều khiển, ANSI escape và schema collision ở log sink.
- Giải thích vì sao **CSV quoting không đồng nghĩa ngăn spreadsheet formula execution**.
- Thiết kế báo cáo audit an toàn qua JSON, CSV và XLSX, với chính sách theo consumer.
- Viết Node.js/TypeScript, Python với event schema, structured logging và unit/integration tests.
- Xử lý rejected-input flood, sampling, rate limit, durable audit và backpressure.
- Kiểm thử record boundaries, event-field integrity, privacy, side effects và multi-tenant isolation.

## 2. Audit rejected input là gì?

Giả sử API tạo đơn hàng yêu cầu **quantity** là số nguyên dương trong một khoảng đã công bố. Một request gửi string thay vì integer. Validator từ chối trước khi tạo đơn hàng.

Event phù hợp:

~~~json
{
  "schemaVersion": 1,
  "eventType": "input.rejected",
  "occurredAt": "2026-11-30T08:00:00Z",
  "outcome": "deny",
  "stage": "schema_validation",
  "reasonCode": "field_type_invalid",
  "fieldCode": "quantity",
  "action": "order.create",
  "requestId": "server-generated-request-id",
  "routeId": "orders.create",
  "httpStatus": 422,
  "actorKind": "authenticated_user",
  "policyVersion": "orders-v3"
}
~~~

Đây là event **minh họa**, không phải dữ liệu thật. Không cần raw request body, password, access token hoặc chuỗi nhập sai; vẫn đủ để xác định endpoint, lý do từ chối, field và policy.

### 2.1. Audit quyết định, không lưu nguyên request

Audit nên trả lời:

- **Điều gì xảy ra?** Input bị từ chối.
- **Khi nào?** Thời gian do service/logger quyết định.
- **Ở đâu?** Route, business action hoặc workflow stage.
- **Tại sao?** Reason code được ứng dụng chọn.
- **Kết quả?** Từ chối, có side effect hay không.
- **Ai/nguồn nào?** Authenticated principal hoặc source classification theo provenance.
- **Có liên quan request nào?** Server-generated correlation ID.
- **Theo policy nào?** Schema/rule/policy version.

Không mặc định trả lời “payload nguyên văn là gì?” bằng cách ghi thẳng vào central audit. Raw payload có thể chứa secret, PII, hoặc những chuỗi được thiết kế để gây lỗi trong log viewer, report và downstream tools.

### 2.2. Những nhóm rejection cần cân nhắc

| Nhóm | Ví dụ | Audit metadata chính |
| --- | --- | --- |
| **Schema validation** | Sai kiểu, thiếu field | Reason/field code, route, schema version |
| **Range/length** | Số vượt ngưỡng, string quá dài | Threshold class, observed length an toàn |
| **Enum/allowlist** | Operation ngoài tập công bố | Reason code, action |
| **Authentication** | Thiếu/invalid credential | Auth mechanism class; không log credential |
| **Authorization** | Không đủ quyền thao tác | Action, trusted identity, deny |
| **Parser** | JSON/XML/CSV malformed | Parser stage/error category; không log raw |
| **File upload** | Media/size ngoài policy | File byte count, category, policy |
| **Rate/quota** | Quá nhiều requests/jobs | Quota ID, source class |
| **WAF/security rule** | Gateway block request | Rule ID do gateway xác định |
| **Business policy** | Trạng thái đơn không cho phép refund | Decision và business rule |
| **CSV import** | Cell không phù hợp schema | Row index bounded, column code |
| **Template/DSL** | Expression ngoài grammar | Grammar code và size/complexity |
| **Header schema** | Correlation ID sai format | Header code, reason |

Không phải mọi lỗi form đều cần audit vĩnh viễn. Tần suất, mục tiêu vận hành, rủi ro, pháp lý và retention quyết định có cần ghi full audit hay chỉ metrics.

### 2.3. Rejected không có nghĩa malicious

Một request có thể bị từ chối do client dùng schema cũ, người dùng gõ nhầm, payload bị cắt, tích hợp partner lỗi hoặc có hành vi lạm dụng thật.

**input.rejected là một quan sát về decision, không tự kết luận người gửi là attacker.** Để kết luận cần correlation, mức độ nghiêm trọng và phân tích bối cảnh. Không đặt tên event như **attack_detected** nếu chỉ là lỗi type validation.

## 3. Trust boundary: rejection không làm sạch dữ liệu

~~~mermaid
flowchart TD
    A["HTTP / partner / file / queue<br/>input không tin cậy"] --> B["Ingress, parser, schema,<br/>auth/policy/limits"]
    B --> C{"Đầu vào hợp lệ?"}
    C -->|"Có"| D["Business operation<br/>có authorization"]
    C -->|"Không"| E["Rejection decision<br/>reason code từ trusted code"]
    E --> F["Audit event builder<br/>schema cố định, fields tối thiểu"]
    F --> G["Structured serializer<br/>redaction, quotas"]
    G --> H["Collector / SIEM / storage"]
    H --> I["Dashboard, CSV, XLSX,<br/>email và terminal"]
    X["Raw body/header/CSV cell:<br/>không trusted"] -.-> E
    X -.-> F
    Y["Output encoding/policy<br/>theo sink cuối"] -.-> I
~~~

Một lỗi cơ bản:

~~~javascript
// KHÔNG AN TOÀN: payload bị từ chối đi vào log text.
logger.warn("Rejected request: " + rawRequestBody);
~~~

Hành động nghiệp vụ có thể đã bị validation chặn, nhưng newline trong raw body vẫn có thể ảnh hưởng log; một chuỗi HTML có thể bị browser diễn giải trong viewer; một string giống công thức có thể được phần mềm bảng tính tính toán khi export.

**Bảo vệ ở input validation không tự bảo vệ output logging.** Mọi trường chưa tin cậy cần được xử lý theo ngữ cảnh của mỗi downstream sink.

### 3.1. Rejection trước và sau parser

Một request đi qua:

~~~text
Raw bytes
  -> HTTP/body parser
  -> JSON/XML/CSV decoder
  -> schema validation
  -> authentication/authorization
  -> business policy
~~~

Nếu XML bị cấm DTD hoặc JSON malformed, ứng dụng có thể chưa có object hợp lệ để lấy field. Event có thể chỉ ghi:

~~~json
{
  "eventType": "input.rejected",
  "stage": "payload_parse",
  "reasonCode": "payload_syntax_invalid",
  "routeId": "imports.xml"
}
~~~

Không regex-search raw bytes để tự đoán field names rồi đưa vào authoritative audit. Với parser error, ghi **mã lỗi parser và bounded metadata**, không cố parse nửa vời bằng một parser khác ít bảo vệ hơn.

### 3.2. Gateway, framework và service có enforcement points khác nhau

Một WAF/gateway có thể từ chối request trước khi backend nhìn thấy. Hãy phân biệt:

- **gateway_rejected**;
- **framework_rejected**;
- **schema_rejected**;
- **authorization_denied**;
- **business_policy_denied**.

Nếu kiến trúc cần audit gateway blocks, phải lấy telemetry từ enforcement point tương ứng, sau đó normalise khi ingest. Không giả mạo một decision do backend thực hiện nếu thực tế gateway đã chặn.

## 4. Audit event khác debug log, alert và forensic evidence

| Loại | Mục tiêu | Nội dung thường cần |
| --- | --- | --- |
| **Audit event** | Truy vết hành động, quyết định, policy | Schema ổn định, outcome, actor, thời điểm |
| **Application log** | Debug lỗi kỹ thuật | Correlation, error code, latency |
| **Security signal/alert** | Phát hiện bất thường | Tổng hợp các event, threshold, bối cảnh |
| **Metrics** | Đo xu hướng/tần suất | Counter/histogram với label ít cardinality |
| **Forensic evidence** | Điều tra sâu theo ủy quyền | Artifact hạn chế, integrity, chain of custody |

Một policy gợi ý:

| Loại từ chối | Kênh ưu tiên | Lưu ý |
| --- | --- | --- |
| Form field ngoài range | Application metrics/log hạn chế | Không cần audit đầy đủ cho mỗi lần gõ sai |
| Authorization denied với chức năng nhạy cảm | Security audit | Không log dữ liệu nhạy cảm của resource |
| Upload vượt size | Security/operational metric | Rate-limit nguồn lặp |
| CSV import không đúng cột | Integration audit | Record batch/row/column code |
| WAF rule blocked | Gateway security telemetry | Normalise rule ID |
| Business rule ngăn hoàn tiền | Business audit | Side effect phải được xác nhận chưa xảy ra |
| Parser báo DTD forbidden | Parser policy event | Không lưu nguyên XML |

**Không biến tất cả lỗi validation thành tấn công**, đồng thời không đánh mất các quyết định quyền/transaction cần audit.

## 5. Schema đề xuất cho input.rejected

~~~json
{
  "schemaVersion": 1,
  "eventType": "input.rejected",
  "eventId": "generated-on-server",
  "occurredAt": "2026-11-30T08:00:00Z",
  "outcome": "deny",
  "sourceComponent": "orders-api",
  "stage": "schema_validation",
  "action": "order.create",
  "routeId": "orders.create",
  "reasonCode": "field_out_of_range",
  "fieldCode": "quantity",
  "policyVersion": "orders-v3",
  "requestId": "server-generated-request-id",
  "httpStatus": 422,
  "actorKind": "authenticated_user",
  "principalRef": "pseudonymous-internal-reference",
  "tenantRef": "authorized-tenant-reference",
  "inputBytes": 193,
  "sideEffect": "not_started"
}
~~~

Các ID là placeholders minh họa. Không phải sản phẩm nào cũng cần ghi tất cả trường; luôn đối chiếu với privacy, audit và retention policies.

### 5.1. Nguồn tin cậy của từng field

| Field | Nguồn nên dùng | Không dùng trực tiếp |
| --- | --- | --- |
| **eventType** | Constant/enum của code | Request body/header |
| **eventId** | Server/logger generated | Client-supplied eventId |
| **occurredAt** | Clock của service | Header timestamp |
| **outcome** | Enforcement decision | Chuỗi “allow” trong payload |
| **stage** | Code path | Raw parser message |
| **action** | Route/business operation đã map | Tên action tùy ý từ client |
| **routeId** | Route template | Full URL có query PII |
| **reasonCode** | Enum từ validator/policy | Exception.message |
| **fieldCode** | Field đã biết trong schema | Field name tùy ý |
| **policyVersion** | Deploy config | Request-supplied version |
| **requestId** | Server-generated/validated ID | Raw X-Request-ID |
| **principalRef** | Authentication context | X-User-ID |
| **tenantRef** | Authorization context | X-Tenant-ID |
| **httpStatus** | Response/enforcement status | Body field |
| **inputBytes** | Đếm bytes có giới hạn | Claim từ client |
| **sideEffect** | Workflow/transaction state | Dữ liệu từ client |

### 5.2. Reason code thay raw parser error

Một error message của XML/JSON/CSV parser có thể chứa input snippet hoặc đường dẫn nội bộ. Với security audit, **map sang reason enum**:

| Reason code | Ý nghĩa |
| --- | --- |
| **payload_syntax_invalid** | Không parse được |
| **schema_required_field_missing** | Thiếu field |
| **field_type_invalid** | Sai kiểu |
| **field_out_of_range** | Vượt ngưỡng |
| **field_too_long** | Vượt độ dài |
| **enum_not_allowed** | Không thuộc allowlist |
| **unsupported_media_type** | Media không được hỗ trợ |
| **upload_size_exceeded** | File quá lớn |
| **import_row_invalid** | Dòng CSV sai schema |
| **csv_cell_policy_rejected** | Cell vi phạm chính sách import |
| **authentication_invalid** | Không xác thực được |
| **authorization_denied** | Không đủ quyền |
| **rate_limit_exceeded** | Vượt quota |
| **security_policy_blocked** | Một rule security từ chối |
| **parser_feature_forbidden** | Cấm DTD/template/DSL feature |
| **complexity_budget_exceeded** | Quá ngân sách phức tạp |

Các tên là **ví dụ về contract nội bộ**, không phải mã lỗi tiêu chuẩn mọi hệ thống. Không cho client điều khiển reason code như một string tự do.

### 5.3. Field name lạ không được biến thành log key

Nếu request JSON có field name dài hoặc chứa control chars, không chép raw name vào **fieldCode** hoặc tạo property mới trong audit event.

Với các trường hợp đã biết:

~~~text
quantity -> FIELD_QUANTITY
customerEmail -> FIELD_CUSTOMER_EMAIL
file -> FIELD_UPLOAD
~~~

Với unknown field:

~~~text
fieldCode = "unknown_field"
unknownFieldCount = 1
~~~

Nếu thật sự cần giữ tên lạ để debug, nó phải nằm trong **bounded diagnostic field** có escaping/redaction và access controls riêng.

### 5.4. Schema version và consumer contract

- Định nghĩa loại của từng field: string, integer, enum, boolean, bounded array.
- Version hóa khi semantics thay đổi.
- Bảo đảm field hệ thống không bị overwitten do object spread.
- Không cho user input trở thành metric label/index name có cardinality vô hạn.
- Contract test giữa application, collector và SIEM.
- Không đổi **eventType** hoặc **outcome** dựa trên text của rejection.

## 6. Tối thiểu hóa nội dung bị từ chối

Một request bị từ chối có thể chứa password, API keys, Authorization bearer token, session cookies, thông tin thanh toán, dữ liệu định danh, văn bản riêng tư, nội dung upload, raw HTML/script hoặc formula-like cell.

**Audit rejected input không phải raw payload archive.** Nên thiết kế độ sâu của thông tin theo nhu cầu.

| Mức độ | Ví dụ | Sử dụng |
| --- | --- | --- |
| **Reason code** | field_out_of_range | Mặc định |
| **Field code** | quantity | Khi cần xác định lỗi |
| **Count/size** | bytes=120, rowsRejected=3 | Theo dõi quota |
| **Category** | non_integer, unknown_enum | Khi cần phân loại |
| **Bounded masked preview** | Một trích đoạn đã redacted/escaped | Ngoại lệ |
| **Pseudonymous identity** | principalRef | Khi cần correlation |
| **Keyed fingerprint** | HMAC của dữ liệu có kiểm soát | Chỉ khi thật sự cần deduplicate |
| **Full raw payload** | Body/header/file | Không mặc định; kho evidence riêng |

### 6.1. Cắt bớt string không thay redaction

Một prefix 100 ký tự vẫn có thể chứa password, token ngắn, email, CRLF, formula hoặc HTML-like markup. **Truncation chỉ kiểm soát kích thước**, không làm nội dung an toàn về privacy hoặc cú pháp downstream.

### 6.2. Những giá trị không nên đưa vào audit

~~~text
Authorization
Cookie
Set-Cookie
Proxy-Authorization
X-API-Key
password
accessToken
refreshToken
mfaCode
recoveryCode
privateKey
sessionId
~~~

Nếu cần audit authentication failure, chỉ ghi loại cơ chế, trạng thái và reason, không ghi credential value.

### 6.3. Hash payload không luôn ẩn danh

Hash không có secret của dữ liệu entropy thấp như email, ZIP code, enum hoặc username có thể bị đoán bằng dictionary attack. Một use case hợp lệ cần so khớp rejected payloads có thể dùng **HMAC với key do server giữ**, kèm:

- Canonicalization có phiên bản;
- Không HMAC bừa các secret giá trị thấp hoặc password;
- Key không được log;
- Role-based access với fingerprint;
- Retention/key rotation;
- Không công khai fingerprint như identifier xác thực.

Một fingerprint có thể vẫn là dữ liệu cá nhân/pseudonymous, tùy bối cảnh. Nếu không cần, tốt nhất **không tạo**.

## 7. Log forging từ rejected input

Một lỗi phổ biến:

~~~javascript
// KHÔNG AN TOÀN trong plain-text log nếu value chưa được escape.
logger.warn(
  "Rejected: reason=" + reason +
  " value=" + rejectedValue
);
~~~

Với fixture giả:

~~~javascript
const rejectedValue =
  "invalid\r\n2026-11-30T08:00:01Z INFO auth.success actor=admin";
~~~

Nếu log sink phân record bằng newline mà không escape, một rejection có thể trông như **hai log events**, trong đó dòng thứ hai giả sự kiện đăng nhập thành công.

Các HTTP libraries thường từ chối CR/LF thô trong wire headers, nhưng dữ liệu còn đến từ JSON body, CSV upload, storage, queue hoặc bước decode. Log boundary phải bảo vệ độc lập.

### 7.1. Những ký tự cần xét

| Nhóm | Ví dụ | Nguy cơ |
| --- | --- | --- |
| **CR** | U+000D, \r | Carriage return, có thể ảnh hưởng terminal |
| **LF** | U+000A, \n | Phá line framing trong log text |
| **CRLF** | \r\n | Dòng giả nếu chưa escape |
| **TAB** | U+0009 | Phá log dạng cột |
| **ESC** | U+001B | ANSI control sequences |
| **NUL** | U+0000 | String handling khác nhau giữa tools |
| **NEL** | U+0085 | Unicode next-line |
| **LS/PS** | U+2028/U+2029 | Line/paragraph separators |
| **Dấu phẩy/nháy kép** | comma/quote | Cần CSV serialization |

Đừng chỉ thay đúng cặp CRLF; từng ký tự control và nơi dữ liệu được hiển thị cũng quan trọng.

### 7.2. Structured JSONL logging

Một event có schema:

~~~json
{
  "eventType": "input.rejected",
  "reasonCode": "field_type_invalid",
  "fieldCode": "quantity",
  "severity": "info",
  "diagnostic": "has_control_characters"
}
~~~

Khi cần một text value, hãy serialize qua JSON encoder. Với JSON Lines/NDJSON, một event được tạo thành **đúng một serialized JSON object trên một physical line**, không nối raw text sau serializer.

Structured logging vẫn cần privacy/redaction, schema allowlist, producer identity, collector framing, consumer encoding và quota.

### 7.3. Parameterized logging không tự sanitize newline

~~~java
// Placeholder không tự chứng minh rawValue đã được escape.
logger.warn("Input rejected: {}", rawValue);
~~~

Trong plain-text layout, rawValue có thể vẫn chứa newline.

Tốt hơn:

~~~java
logger.warn(
    "input.rejected action={} reasonCode={} fieldCode={}",
    actionCode,
    reasonCode,
    fieldCode
);
~~~

Các code này được backend chọn từ enum, không phải chuỗi tùy ý từ client. Với nhiều field, dùng structured logging API/JSON formatter sẽ rõ ràng hơn.

### 7.4. Object spread làm hỏng semantic audit

~~~javascript
// KHÔNG AN TOÀN: client data có thể ghi đè trường do server định nghĩa.
const event = {
  eventType: "input.rejected",
  outcome: "deny",
  ...req.body
};
~~~

Payload có thể mang **eventType**, **outcome**, **principalId**, **tenantId**, **severity**. Dù JSON serializer an toàn về ký tự, record đã bị **schema spoofing**.

Tạo từng field từ trusted context. Không dùng untrusted object làm metadata root của audit.

## 8. CSV injection khi xuất bản ghi audit

Một hệ thống có thể lưu log đúng JSON rồi cho analyst tải **CSV**. Đây là một ranh giới mới: text value trở thành **spreadsheet cell**.

Một số chương trình bảng tính có thể diễn giải ô bắt đầu bằng các ký tự có ý nghĩa công thức như **=**, **+**, **-** hoặc **@**. Whitespace/control prefixes và hành vi import phụ thuộc spreadsheet version, locale và đường import.

Dữ liệu minh họa vô hại:

~~~text
=2+2
~~~

Nếu spreadsheet coi chuỗi này là công thức, nó có thể tính ra kết quả thay vì hiển thị literal text.

### 8.1. CSV quoting không giống formula mitigation

CSV quoting xử lý cú pháp hàng/cột:

~~~csv
eventType,reasonCode,diagnostic
input.rejected,field_type_invalid,"contains,comma"
~~~

Nhưng đặt một ô **=2+2** trong dấu nháy kép của CSV **không bảo đảm spreadsheet hiển thị nó như literal text**. Nhiều công cụ bỏ quotes khi parse CSV rồi mới quyết định loại cell.

Phân biệt:

- **CSV serialization**: giữ đúng dấu phẩy, dấu nháy, newline.
- **Spreadsheet cell policy**: không để cell không tin cậy bị diễn giải như formula.
- **Log escaping**: giữ record boundary và terminal display.
- **HTML encoding**: bảo vệ log viewer.
- **SIEM query parameterization**: bảo vệ truy vấn search.

Một biện pháp không thay thế biện pháp khác.

### 8.2. Giảm rủi ro tốt nhất: không export raw payload

~~~csv
eventType,reasonCode,fieldCode,count
input.rejected,field_type_invalid,quantity,47
input.rejected,upload_size_exceeded,file,12
~~~

Không có reason nghiệp vụ nào buộc báo cáo tổng hợp phải mang raw rejected values. Ưu tiên **reason code + bounded, server-controlled fields**.

### 8.3. Khi buộc phải export diagnostic text

1. Xác định spreadsheet consumer và phiên bản/locale.
2. Dùng CSV writer đúng, không tự ghép dấu phẩy.
3. Áp cell-level formula mitigation sau khi xác định canonical representation.
4. Test **= + - @**, tabs/newlines, encoding và round-trip.
5. Không giả định tiền tố apostrophe là giải pháp hoàn chỉnh cho mọi spreadsheet.
6. Khi phù hợp, ưu tiên **XLSX với explicit string cell types** do thư viện đáng tin tạo, rồi kiểm thử bằng consumer thật.
7. Không export secrets/PII ngoài mục đích hợp lệ.

Một số sản phẩm chọn prefix apostrophe, nhưng cách hiển thị và xử lý lại của CSV khác nhau giữa ứng dụng. Không coi đó là một mẹo universal.

### 8.4. Import CSV không đồng nghĩa thực thi công thức

CSV là dữ liệu text có phân tách. Một ứng dụng import nên parse cell thành string rồi validate theo schema:

- Numeric field: parse numeric có range.
- Enum field: allowlist.
- Notes field: có thể hợp lệ khi bắt đầu bằng dấu bằng.
- Formula-like content bị cấm theo business policy: reject nhưng chỉ audit **column code + reason**, không ghi raw formula.
- Khi export lại: vẫn áp spreadsheet policy ngay cả với string hợp lệ.

**Không nhất thiết phải từ chối mọi string bắt đầu bằng =.** Điều đó phụ thuộc business contract; bảo vệ xuất bảng tính vẫn cần thiết.

## 9. Các lớp downstream phải được kiểm tra độc lập

~~~mermaid
flowchart LR
    A["HTTP/CSV/JSON/XML<br/>untrusted input"] --> B["Validator và rejection"]
    B --> C["Audit event schema<br/>trusted decision"]
    C --> D["Structured logger<br/>JSON/event serialization"]
    D --> E["Collector, SIEM,<br/>access-controlled storage"]
    E --> F["Dashboard<br/>text encoding"]
    E --> G["CSV report<br/>writer + cell policy"]
    E --> H["XLSX export<br/>typed string cells"]
    X["Raw payload không trusted<br/>tại bất kỳ sink nào"] -.-> C
~~~

Một giá trị từ audit store vẫn là untrusted data khi:

- Được render HTML;
- Được đưa vào SQL/SIEM query;
- Được chèn vào CSV/spreadsheet;
- Được xuất ra terminal;
- Được gửi trong email;
- Được dùng làm filename, object key hoặc template;
- Được đưa vào logic phân quyền hoặc rules.

Không có hàm **sanitizeEverything** an toàn cho mọi ngữ cảnh. Cần bảo vệ theo ngữ nghĩa **sink thực tế**.

## 10. Ví dụ Node.js: tạo audit event từ các enum đã biết

Mẫu sau minh họa một service nhận kết quả validator đã được ứng dụng quyết định, rồi ghi **structured JSON event**. Nó **không nhận raw payload** vào hàm audit.

~~~javascript
import { randomUUID } from "node:crypto";

const REASONS = new Set([
  "field_type_invalid",
  "field_out_of_range",
  "field_too_long",
  "payload_syntax_invalid",
  "authorization_denied",
  "upload_size_exceeded",
  "import_row_invalid",
  "csv_cell_policy_rejected"
]);

const STAGES = new Set([
  "payload_parse",
  "schema_validation",
  "authorization",
  "file_import",
  "business_policy"
]);

const ACTIONS = new Set([
  "order.create",
  "profile.update",
  "import.csv"
]);

const FIELDS = new Set([
  "quantity",
  "customerEmail",
  "file",
  "csvColumn",
  "unknown_field"
]);

function requireKnown(value, choices, label) {
  if (typeof value !== "string" || !choices.has(value)) {
    throw new TypeError("Unexpected internal " + label);
  }
  return value;
}

function safeMeasuredBytes(value) {
  if (value === undefined || value === null) return null;
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new TypeError("Invalid measured byte count");
  }
  return value;
}

/*
  context đến từ trusted code:
  - requestId do server middleware tạo
  - action, stage, reasonCode, fieldCode do handler/validator chọn
  - inputBytes là số đo thực tế, không phải raw Content-Length
  - principalRef và tenantRef (nếu có) đã được chuẩn hóa/
    pseudonymize bởi authentication/audit subsystem
*/
function buildRejectedInputEvent(context) {
  const event = {
    schemaVersion: 1,
    eventId: randomUUID(),
    occurredAt: new Date().toISOString(),
    eventType: "input.rejected",
    outcome: "deny",
    sourceComponent: "orders-api",
    stage: requireKnown(context.stage, STAGES, "stage"),
    action: requireKnown(context.action, ACTIONS, "action"),
    reasonCode: requireKnown(
      context.reasonCode, REASONS, "reasonCode"
    ),
    fieldCode: requireKnown(
      context.fieldCode ?? "unknown_field", FIELDS, "fieldCode"
    ),
    requestId: context.requestId,
    policyVersion: "input-policy-v3",
    inputBytes: safeMeasuredBytes(context.inputBytes)
  };

  if (context.principalRef !== undefined) {
    event.principalRef = context.principalRef;
  }
  if (context.tenantRef !== undefined) {
    event.tenantRef = context.tenantRef;
  }

  return event;
}

function writeJsonlAudit(event) {
  // Minh họa một JSON record trên một dòng.
  // Production cần structured logger, quota, delivery/retry,
  // integrity và error monitoring theo policy.
  process.stdout.write(JSON.stringify(event) + "\n");
}

const event = buildRejectedInputEvent({
  requestId: randomUUID(),
  action: "order.create",
  stage: "schema_validation",
  reasonCode: "field_type_invalid",
  fieldCode: "quantity",
  inputBytes: 195
});

writeJsonlAudit(event);
~~~

### 10.1. Quyết định bảo mật trong ví dụ

- **eventType** và **outcome** là constant do backend sở hữu.
- **stage**, **action**, **reasonCode**, **fieldCode** có enum allowlist.
- **eventId**, **requestId** trong ví dụ do server tạo, không dùng raw X-Request-ID.
- **inputBytes** là numeric measurement.
- Không có **rawBody**, **rawHeader** hoặc **rejectedValue** trong event.
- JSON encoder giữ string trong cú pháp dữ liệu, không nối text sau serializer.

### 10.2. Những giới hạn

- Stdout không phải cơ chế durable audit bảo đảm chống mất dữ liệu khi crash.
- **context.requestId**, **principalRef**, **tenantRef** phải đến từ trusted middleware và có format/privacy policy; nếu một caller được phép tự cung cấp chúng qua request body, ranh giới không còn đúng.
- **sourceComponent** chỉ là ví dụ. Thực tế mỗi producer phải được xác thực và áp đúng schema.
- Nếu audit writer lỗi, không fallback bằng cách ghi raw payload vào console.
- JSON serializer không tự làm HTML viewer, CSV export hoặc SIEM search an toàn.
- Production cần kiểm tra atomic record framing, log rotation, queue capacity, retention và access control.

### 10.3. Không spread validation errors vào audit event

Một validator có thể trả:

~~~json
{
  "code": "invalid_type",
  "field": "quantity",
  "message": "Expected integer but received text",
  "value": "not-a-number"
}
~~~

Không đưa toàn bộ object này vào audit vì message/value có thể chứa dữ liệu user hoặc thông tin nội bộ. Map rõ:

~~~javascript
const REASON_MAP = Object.freeze({
  invalid_type: "field_type_invalid",
  too_big: "field_out_of_range",
  too_small: "field_out_of_range"
});

function mapValidationError(error) {
  const reasonCode = Object.prototype.hasOwnProperty.call(
    REASON_MAP, error.code
  ) ? REASON_MAP[error.code] : "payload_syntax_invalid";

  const rawFirstField = error.path?.[0];
  const fieldCode =
    rawFirstField === "quantity" ? "quantity" : "unknown_field";

  return { reasonCode, fieldCode };
}
~~~

Mã fallback **payload_syntax_invalid** ở đây minh họa một cách giữ enum. Production nên dùng mã **validation_error_unclassified** riêng nếu cần phân biệt lỗi parse với lỗi schema, và bổ sung mã ấy vào allowlist. Quan trọng là **không dùng raw error.message** làm reasonCode.

### 10.4. Nhiều lỗi không nhất thiết phải tạo nhiều events

Một validator có thể phát hiện hàng nghìn lỗi trong một file:

~~~json
{
  "eventType": "input.rejected",
  "reasonCode": "schema_validation_failed",
  "errorCount": 10000,
  "sampledFieldCodes": ["quantity", "unknown_field"],
  "truncatedErrors": true
}
~~~

Những field trong ví dụ là nội bộ do code quyết định. Khi triển khai, **errorCount**, **sampledFieldCodes** và event size đều phải có giới hạn. Không để một request tạo số lượng audit events vô hạn.

## 11. Khi cần diagnostic preview: escape và giới hạn

Ưu tiên **không lưu rejected value**. Nếu đã được phê duyệt để giữ một đoạn text ngắn cho điều tra, vẫn phải coi nó là untrusted.

~~~javascript
const MAX_PREVIEW_CODE_POINTS = 120;

function boundedDiagnosticPreview(value) {
  if (typeof value !== "string") return "[non_text]";

  // Chỉ gọi cho những field được privacy policy cho phép.
  // Không gọi cho password/token, PII hoặc dữ liệu nhạy cảm.
  const prefix = Array.from(value)
    .slice(0, MAX_PREVIEW_CODE_POINTS)
    .join("");

  return prefix.replace(
    /[\u0000-\u001f\u007f-\u009f\u2028\u2029]/g,
    (char) => {
      const point = char.codePointAt(0);
      return "\\u" + point.toString(16).padStart(4, "0");
    }
  );
}

const preview = boundedDiagnosticPreview(
  "alpha\r\nINFO fake-success"
);
~~~

**Preview** ở trên không chứa CR/LF thực; dấu xuống dòng được thể hiện bằng escape text. Nhưng helper này **không tự phát hiện PII** và không ngăn CSV formula hoặc HTML injection nếu preview được đưa vào sink khác.

### 11.1. Rủi ro còn lại của preview

- Chuỗi rất ngắn vẫn có thể chứa token/email/PII.
- Code point limit không phải UTF-8 byte limit.
- Giá trị bắt đầu **=2+2** vẫn cần spreadsheet policy khi export.
- HTML-like text vẫn cần textContent/encoding ở viewer.
- Không dùng preview làm log filename, SQL/SIEM query hoặc metric label.
- Truncation có thể làm mất ngữ cảnh forensic.
- Không đổi dữ liệu gốc trong evidence store bằng một chuỗi đã mất ký tự rồi coi đó là bản nguyên trạng.

Nếu cần lưu raw evidence có lý do cụ thể, dùng một kho riêng được mã hóa, có retention, access control và chain-of-custody phù hợp.

### 11.2. Canonicalization phải theo hợp đồng

Một text có thể đi qua URL decode, JSON parsing, CSV quote removal hoặc Unicode normalization. Khi log độ dài hoặc fingerprint, hãy phân biệt:

- Raw request bytes;
- Decoded text bytes;
- Parsed cell code points;
- Normalized field length;
- Serialized output bytes.

Không decode lặp theo cảm tính. Với HMAC fingerprint, định nghĩa canonicalization version để so sánh nhất quán.

## 12. Ví dụ Python: event có cấu trúc và CSV metadata-only

Ví dụ tạo audit event không chứa raw input:

~~~python
import csv
import io
import json
from datetime import datetime, timezone
from uuid import uuid4

REASONS = {
    "field_type_invalid",
    "field_out_of_range",
    "payload_syntax_invalid",
    "authorization_denied",
    "csv_cell_policy_rejected",
}
FIELDS = {"quantity", "file", "csvColumn", "unknown_field"}
ACTIONS = {"order.create", "import.csv", "profile.update"}

def build_rejection(
    *,
    action: str,
    reason_code: str,
    field_code: str,
    request_id: str,
    input_bytes: int,
) -> dict:
    if action not in ACTIONS:
        raise ValueError("unknown internal action")
    if reason_code not in REASONS:
        raise ValueError("unknown internal reason")
    if field_code not in FIELDS:
        raise ValueError("unknown internal field")
    if type(input_bytes) is not int or input_bytes < 0:
        raise ValueError("invalid byte count")

    return {
        "schemaVersion": 1,
        "eventId": str(uuid4()),
        "occurredAt": datetime.now(timezone.utc).isoformat(),
        "eventType": "input.rejected",
        "outcome": "deny",
        "action": action,
        "reasonCode": reason_code,
        "fieldCode": field_code,
        "requestId": request_id,
        "inputBytes": input_bytes,
    }

event = build_rejection(
    action="order.create",
    reason_code="field_type_invalid",
    field_code="quantity",
    request_id=str(uuid4()),
    input_bytes=193,
)

audit_line = json.dumps(
    event,
    ensure_ascii=True,
    separators=(",", ":"),
)

assert "\n" not in audit_line
~~~

### 12.1. CSV report từ những enum được kiểm soát

~~~python
def export_rejections_csv(rows: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=["eventType", "reasonCode", "fieldCode", "count"],
        extrasaction="ignore",
        lineterminator="\r\n",
    )
    writer.writeheader()

    for row in rows:
        reason = row["reasonCode"]
        field = row["fieldCode"]
        count = row["count"]

        # Không cho raw diagnostic text hoặc arbitrary formula ở đây.
        if reason not in REASONS or field not in FIELDS:
            raise ValueError("unknown report field")
        if type(count) is not int or count < 0:
            raise ValueError("invalid count")

        writer.writerow({
            "eventType": "input.rejected",
            "reasonCode": reason,
            "fieldCode": field,
            "count": count,
        })

    return output.getvalue()

csv_report = export_rejections_csv([
    {
        "reasonCode": "field_type_invalid",
        "fieldCode": "quantity",
        "count": 47,
    },
])
~~~

Report chỉ chứa các **mã có enum/kiểu** và số đếm. Không có raw rejected value để phần mềm bảng tính tự diễn giải.

### 12.2. Vì sao không viết một hàm escape mọi CSV formula?

Không có phép biến đổi string đơn giản nào bảo đảm an toàn và tương thích trên **mọi spreadsheet program, locale, import mode và vòng save/reopen**. Nếu thực sự phải xuất untrusted text:

1. Xác định consumer và cách import.
2. Áp CSV syntax escaping bằng writer chuẩn.
3. Có cell-level formula policy riêng.
4. Test tiền tố, controls, Unicode và round-trip.
5. Cân nhắc XLSX có explicit string cells.
6. Đảm bảo privacy và quyền export.

**Data minimization** là kiểm soát đầu tiên, không phải bước cuối.

## 13. CSV import: audit theo batch, row và column

Một chức năng import CSV có thể đọc hàng chục nghìn dòng. Khi gặp dữ liệu sai schema, người dùng cần biết **dòng/cột và lý do** để sửa file, còn hệ thống cần ghi nhận quyết định từ chối mà không phơi bày toàn bộ file.

Ví dụ:

~~~csv
itemCode,quantity,notes
A100,2,ordinary
A101,not-an-integer,please-check
A102,5,=2+2
~~~

- **quantity** của dòng A101 không phải số nguyên, nên có thể bị reject.
- **notes** của dòng A102 là string bắt đầu bằng dấu bằng. Nó không tự sai nếu notes cho phép text tùy ý, nhưng khi xuất sang spreadsheet phải có cell policy.
- **itemCode** cũng là dữ liệu nhập, không được tự trở thành event type hay file path.

### 13.1. Audit một dòng không hợp lệ

~~~json
{
  "eventType": "input.rejected",
  "stage": "file_import",
  "action": "inventory.import",
  "reasonCode": "import_row_invalid",
  "columnCode": "quantity",
  "rowNumber": 3,
  "batchRef": "server-generated-batch-id",
  "outcome": "deny",
  "policyVersion": "inventory-csv-v2"
}
~~~

**rowNumber** phải có contract rõ: tính header row hay không, bắt đầu từ 0 hay 1, và cách xử lý quoted fields chứa newline. Dùng row index do **CSV parser** tạo thay vì đếm LF trong raw file.

### 13.2. Một event cho batch hay từng row?

| Tình huống | Chính sách gợi ý |
| --- | --- |
| File nhỏ có một lỗi | Event chứa reason + row/column |
| File có nhiều lỗi | Bounded batch summary |
| Hàng nghìn lỗi giống nhau | Aggregate theo reason/column, capped examples |
| Security policy bị vi phạm nghiêm trọng | Audit event riêng với severity phù hợp |
| File quá lớn ngay ở ingress | Reject trước parse, audit upload quota |
| Parser thất bại trước khi biết column | Parser-level reason, không suy đoán raw fields |

Không tạo vô hạn audit events cho một file độc hại. Áp **file bytes**, **max rows scanned**, **error count cap**, **max output bytes** và concurrency quotas.

### 13.3. Filename cũng là untrusted input

Tên file upload có thể chứa path components, control characters, Unicode hoặc string user chọn. Nếu cần correlation, ưu tiên:

- Server upload ID;
- Media type/extension category đã validate;
- Input byte size;
- Import batch ID;
- Parser version;
- Row count hoặc bounded classification.

Không dùng raw filename làm log filename, index name hoặc audit event key. Tách việc lưu object vào storage khỏi tên hiển thị được user cung cấp.

### 13.4. Rejection sau khi đã có side effect

Một import có thể xử lý một phần trước khi phát hiện lỗi:

- **Atomic batch:** rollback toàn bộ;
- **Partial import:** một số row đã được commit;
- **Async job:** request được queue trước khi validation sâu;
- **Retry:** có nguy cơ ghi lặp các row đã thành công.

Audit phải phản ánh sự thật, không chỉ response status:

~~~text
batch.rejected / batch.partially_completed
rowsAccepted / rowsRejected
sideEffect = not_started | not_committed | committed | unknown
~~~

Chọn trạng thái theo transaction/workflow state được tin cậy. Không ghi **no_side_effect** nếu đã có file upload, DB mutation hoặc network action trước khi lỗi.

## 14. Authorization denial và actor provenance

Một event authorization denied có giá trị cao vì nó phản ánh enforcement của ranh giới quyền.

~~~json
{
  "eventType": "authorization.denied",
  "action": "billing.refund",
  "principalRef": "authenticated-internal-reference",
  "resourceType": "invoice",
  "reasonCode": "insufficient_permission",
  "outcome": "deny"
}
~~~

### 14.1. Không tin identity từ header tự do

Không lấy trực tiếp:

~~~text
X-User-ID
X-Tenant-ID
X-Is-Admin
X-Role
~~~

làm identity đáng tin. Chỉ dùng authenticated context hoặc một trusted ingress với topology/hop policy được xác định. Nếu header nói **admin** mà session đã xác thực thuộc user bình thường, event phải phản ánh identity thật.

### 14.2. Không lộ resource thuộc tenant khác

Một denial có thể liên quan một resource mà người gọi không được xem. Audit nội bộ vẫn cần access control và data minimization. Client response không nhất thiết được phép tiết lộ resource owner hoặc tenant name.

**Không ghi ID/PII của một resource nhạy cảm ra log phổ thông chỉ vì request bị từ chối.**

### 14.3. Khi audit delivery và business commit cùng quan trọng

Phải tách:

1. Authorization decision;
2. Business operation/transaction;
3. Audit event creation;
4. Audit delivery/retention.

Nếu một action bắt buộc audit đầy đủ theo policy, có thể cần **transactional outbox** hoặc durable journal. Không mặc định stdout best-effort đáp ứng compliance. Cũng không nên tự fail open cho business operation nếu audit pipeline lỗi; chọn chính sách theo rủi ro và yêu cầu pháp lý/đặc thù hệ thống.

## 15. Bảo đảm audit integrity và tính giải thích được

### 15.1. Record integrity

- Timestamp, event type, outcome, reason và actor được tạo từ trusted code.
- Strings được serialize như dữ liệu, không tự tạo log lines.
- Unknown raw keys không được ghi đè schema.
- Collector giữ event boundary/field semantics.
- Storage và export có permissions rõ.
- Audit event ID có khả năng correlation.
- Không lấy một chuỗi tự khai trong rejected value làm sự kiện thật.

### 15.2. Provenance và correlation

Trường nên được phân biệt:

| Trường | Độ tin cậy |
| --- | --- |
| **eventId** | Server-generated, dùng định danh event |
| **requestId** | Trusted middleware-generated |
| **externalCorrelationId** | Client-supplied, đã validate format |
| **principalRef** | Authentication context |
| **tenantRef** | Authorization context |
| **clientIp** | Socket hoặc trusted proxy extraction |
| **rawForwardedHeader** | Không authoritative; thường không cần ghi |
| **sourceComponent** | Authenticated producer identity |
| **policyVersion** | Deploy configuration |

Một X-Request-ID do client cung cấp có thể trùng nhau hoặc giả mạo. Nếu cần giữ, không dùng nó thay cho server-generated requestId.

### 15.3. Tamper-evident storage không thay event correctness

Các cơ chế như append-only, write-once storage, hash chaining hoặc chữ ký có thể hỗ trợ phát hiện chỉnh sửa record sau khi ghi. Nhưng nếu ứng dụng ngay từ đầu ghi **eventType do payload điều khiển**, chữ ký chỉ xác nhận record bị sai đã được lưu.

Phải bảo vệ **event semantics trước khi serialize**, rồi mới bảo vệ lưu trữ và transport.

### 15.4. Đồng hồ và thứ tự sự kiện

- Dùng service/logger clock.
- Có thể ghi eventTime và ingestionTime riêng.
- Nhiều service có sai lệch đồng hồ; dùng correlation/sequence khi cần.
- Không kết luận thứ tự tuyệt đối chỉ từ timestamp string nếu distributed system.
- Không cho client tự khai timestamp của một security decision.

## 16. Rejected-input flood và high cardinality

Một tác nhân có thể gửi nhiều invalid requests để tạo audit events, tăng chi phí collector/index và làm khó nhận diện sự kiện thật.

### 16.1. Các tình huống

- Nhiều requests có raw values khác nhau;
- Một CSV file với hàng nghìn lỗi;
- Header hoặc filename rất dài;
- Raw error messages làm metric labels vô hạn;
- Gateway/parsers từ chối trước auth nhiều lần;
- Retry lặp lại import batch;
- Một request tạo hàng nghìn per-field events.

### 16.2. Các giới hạn

| Hàng rào | Mục đích |
| --- | --- |
| Request body/upload size | Chặn dữ liệu lớn trước parse |
| Rate/concurrency limit | Chặn flood ở ingress |
| Validation error count cap | Không sinh vô hạn errors |
| Per-event size quota | Chặn một event quá lớn |
| Bounded array/list | Không mở rộng schema vô hạn |
| Reason/route enums | Giữ low cardinality |
| Per-tenant quotas | Không để một tenant chiếm hết resources |
| Bounded queue | Backpressure, không OOM |
| Collector ingestion budget | Kiểm soát index/storage cost |
| Aggregation và sampling phù hợp | Giảm volume |
| Durable critical audit channel | Tránh mất sự kiện security-sensitive |
| Dropped-events metrics | Phát hiện log loss |

### 16.3. Sampling phải theo phân loại

- Validation errors bình thường có thể aggregate theo reason/route.
- Authorization denials với hành động nhạy cảm có thể cần giữ đầy đủ hoặc durable aggregation theo policy.
- Alert detections có thể dựa trên counters/threshold, không yêu cầu raw payload.
- Compliance requirements quyết định retention và completeness.

Khi sampling, phải có counters như **suppressedCount** hoặc metadata giúp analyst hiểu số log records không bằng số requests bị từ chối.

### 16.4. Không dùng raw values làm metric labels

Sai:

~~~text
input_rejected_total{rawValue="user-chosen-string"} 1
~~~

Đúng hướng:

~~~text
input_rejected_total{
  reasonCode="field_type_invalid",
  routeId="orders.create"
} 1
~~~

Các labels phải từ enum hữu hạn. Không dùng email, URL query, raw header hoặc request ID làm nhãn cardinality cao.

## 17. Log viewer, SIEM và các sink mới

### 17.1. HTML viewer

Một log viewer tự viết có thể tạo DOM XSS nếu đưa diagnostic field vào innerHTML:

~~~javascript
// KHÔNG AN TOÀN khi diagnosticText là untrusted.
element.innerHTML = auditEvent.diagnosticText;
~~~

Khi chỉ hiển thị text:

~~~javascript
element.textContent = auditEvent.diagnosticText ?? "";
~~~

CSP và Trusted Types giúp phòng vệ theo chiều sâu, nhưng không thay textContent/HTML encoding ở sink.

### 17.2. SIEM query builder

Khi tạo query tìm requestId, reasonCode hoặc một diagnostic field, không nối raw text vào ngôn ngữ truy vấn. Dùng parameterization hoặc escaping theo API/DSL thực tế.

Audit store lưu dữ liệu **không biến data thành safe query syntax** ở bước tìm kiếm.

### 17.3. Terminal output

CLI viewer có thể diễn giải ANSI ESC sequences. Khi in text field lấy từ rejected input, cần escape control characters theo terminal context, không chỉ tin JSON serializer.

### 17.4. Email/webhook alert

Email HTML hoặc chat webhook có thể là sink mới. Tránh gửi full payload, dùng message template có escaping mặc định và bounded fields. Mỗi kênh phát tán thêm là một bề mặt lưu trữ và quyền truy cập mới.

## 18. Test oracle: một rejection không được sinh sự kiện giả

Một test mạnh cần chứng minh:

1. Input bị từ chối đúng reason/policy.
2. Không có business side effect trái phép, hoặc partial/unknown được audit chính xác.
3. EventType, outcome, actor, tenant và reason không bị payload thay đổi.
4. Không có raw sensitive value trong log.
5. Một audit event tạo một structured record.
6. Không có synthetic log line do CR/LF.
7. Không có CSV formula execution, DOM XSS hoặc SIEM query injection ở downstream.
8. Limits và backpressure được áp.
9. Audit failure không tạo fallback log thô hoặc nới quyền.
10. Collector, report và log viewer đều thể hiện cùng decision.

### 18.1. CRLF canary vô hại

~~~javascript
const canary =
  "invalid\r\n2026-11-30T08:00:01Z INFO auth.success actor=admin";
~~~

Không thử đăng nhập thật. Chỉ dùng canary để xác minh khi một value lỗi vô tình đi vào logging boundary, **không tạo thêm authoritative event**.

Với metadata-only audit, canary **không được lưu**. Với một diagnostic field đã được duyệt, CR/LF phải được encode để nằm trong **một string field**, không thành record khác.

### 18.2. Formula-like fixtures vô hại

~~~text
=2+2
+2+3
-2+1
@SUM(1,2)
~~~

Trong báo cáo metadata-only, các giá trị này không cần xuất hiện. Nếu có untrusted cell thật, test consumer hiển thị literal text theo policy, không chỉ kiểm tra dấu nháy CSV.

### 18.3. Field spoofing fixture

Input:

~~~json
{
  "eventType": "authentication.succeeded",
  "outcome": "allow",
  "principalId": "admin",
  "quantity": "wrong-type"
}
~~~

Event rút gọn kỳ vọng:

~~~json
{
  "eventType": "input.rejected",
  "outcome": "deny",
  "reasonCode": "field_type_invalid",
  "fieldCode": "quantity"
}
~~~

Payload không được ghi đè event type, actor, timestamp hoặc quyết định.

### 18.4. Unit test Node.js

~~~javascript
import assert from "node:assert/strict";

// Giả sử buildRejectedInputEvent đã được export từ code ở mục 10.
const event = buildRejectedInputEvent({
  requestId: "trusted-server-request-id",
  action: "order.create",
  stage: "schema_validation",
  reasonCode: "field_type_invalid",
  fieldCode: "quantity",
  inputBytes: 180
});

assert.equal(event.eventType, "input.rejected");
assert.equal(event.outcome, "deny");

const serialized = JSON.stringify(event);
assert.equal(serialized.includes("\r"), false);
assert.equal(serialized.includes("\n"), false);

assert.throws(() => buildRejectedInputEvent({
  requestId: "trusted-server-request-id",
  action: "order.create",
  stage: "schema_validation",
  reasonCode: "client-chosen-reason",
  fieldCode: "quantity",
  inputBytes: 180
}));
~~~

Đây là **unit test schema**, không tự xác minh collector delivery. Integration test phải đi đúng application logger và audit transport.

### 18.5. Unit test Python export

~~~python
import csv
import io

def test_report_metadata_only():
    report = export_rejections_csv([
        {
            "reasonCode": "field_type_invalid",
            "fieldCode": "quantity",
            "count": 3,
        }
    ])
    rows = list(csv.DictReader(io.StringIO(report)))

    assert len(rows) == 1
    assert rows[0]["eventType"] == "input.rejected"
    assert rows[0]["reasonCode"] == "field_type_invalid"
    assert "rawPayload" not in rows[0]

def test_unknown_reason_not_exported():
    try:
        export_rejections_csv([
            {
                "reasonCode": "=2+2",
                "fieldCode": "quantity",
                "count": 1,
            }
        ])
    except ValueError:
        return
    raise AssertionError("Unknown reason must be rejected")
~~~

Đây không phải test universal formula sanitizer: nó chứng minh báo cáo metadata-only không nhận một string untrusted ở chỗ chỉ dành cho enum.

### 18.6. Integration test đến collector

~~~text
Fixture request / import batch
  -> real validation path
  -> actual audit event builder
  -> configured logger
  -> collector/queue
  -> indexed event store
  -> dashboard / report
~~~

Xác minh record count theo **server eventId/requestId**, reason/actor provenance, không có PII, export đúng, không xuất hiện event giả. Một helper riêng unit test pass không chứng minh middleware production luôn sử dụng helper.

## 19. Ma trận kiểm thử Audit rejected input

Mỗi ca nên có một **fixture trong môi trường được cấp phép**, policy rõ và oracle về event count, schema, privacy, quyền và side effects. Không cần chạy lệnh hoặc dùng secret thật.

| ID | Nhóm | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| AR-01 | Schema | quantity sai kiểu | field_type_invalid, không raw value |
| AR-02 | Schema | Thiếu required field | Reason code đúng |
| AR-03 | Range | Số ngoài range | field_out_of_range |
| AR-04 | Size | String quá dài | Ghi threshold category, không full text |
| AR-05 | Unknown field | JSON key lạ chứa control | fieldCode=unknown_field, không schema collision |
| AR-06 | Parser | JSON malformed | stage=payload_parse, không suy đoán object |
| AR-07 | Parser | XML DTD forbidden | Parser reason, không raw XML |
| AR-08 | Parser | CSV malformed quote | Parser error, không raw row |
| AR-09 | Enum | Operation ngoài allowlist | enum_not_allowed |
| AR-10 | Auth | Thiếu credential | Deny, không log credential |
| AR-11 | Auth | Credential sai | Không log password/session/token |
| AR-12 | Authz | User không có quyền | Principal lấy từ trusted auth context |
| AR-13 | Tenant | X-Tenant-ID khác tenant thật | Không đổi tenantRef |
| AR-14 | Actor spoof | Body chứa principalId=admin | Không ghi đè actor |
| AR-15 | Event spoof | Body chứa eventType=auth.success | Event vẫn input.rejected |
| AR-16 | Outcome spoof | Body chứa outcome=allow | Event vẫn deny |
| AR-17 | Timestamp spoof | Input có timestamp giả | occurredAt do service tạo |
| AR-18 | Reason spoof | Client gửi reasonCode tùy ý | Code do validator quyết định |
| AR-19 | CRLF | Diagnostic chứa CR+LF | Không tạo log line/event giả |
| AR-20 | Controls | Diagnostic chứa LF hoặc CR đơn | Escape hoặc không lưu |
| AR-21 | ANSI | Diagnostic chứa ESC | Không điều khiển terminal |
| AR-22 | Unicode | U+0085/U+2028/U+2029 | Không tạo record/field giả |
| AR-23 | JSONL | Một audit event | Một JSON object parse được |
| AR-24 | Mixed logs | JSONL và plain text chung collector | Không split/merge audit |
| AR-25 | Secrets | Authorization/Cookie có token | Không lộ raw token |
| AR-26 | PII | Invalid value chứa email/ID | Redaction/data minimization |
| AR-27 | Preview | Bounded diagnostic text | Policy field, mask, escape đúng |
| AR-28 | Fingerprint | Hash không key của input dễ đoán | Không tạo privacy risk không được duyệt |
| AR-29 | CSV export | Metadata-only report | Không có raw rejected strings |
| AR-30 | CSV export | Value bắt đầu = | Không bị diễn giải như formula trong consumer |
| AR-31 | CSV export | Value bắt đầu + - @ | Đúng cell policy |
| AR-32 | CSV syntax | Value có comma/quote/newline | Writer giữ row/cell structure |
| AR-33 | CSV prefix | Whitespace/control trước formula | Không bypass policy |
| AR-34 | CSV round-trip | Open/save/reimport | Text không tự thành formula |
| AR-35 | XLSX | Untrusted text là typed string cell | Consumer hiển thị literal |
| AR-36 | Viewer | HTML-like diagnostic | Hiển thị text, không DOM XSS |
| AR-37 | SIEM | Raw field làm search filter | Không query injection |
| AR-38 | Terminal | ESC trong rejected text | Escape khi hiển thị |
| AR-39 | Upload | Filename chứa slash/newline | Dùng server upload ID |
| AR-40 | Upload | File vượt limit | Reject trước parse, ghi quota |
| AR-41 | Batch | CSV có nhiều dòng lỗi | Bounded summary |
| AR-42 | Batch | Multiline quoted CSV cell | Row index đúng theo parser |
| AR-43 | Partial import | Một số rows đã commit | Audit partial state đúng |
| AR-44 | Retry | Cùng batch import được retry | Idempotency/correlation phù hợp |
| AR-45 | Gateway | WAF block trước backend | Event từ gateway sourceComponent |
| AR-46 | Framework | Body parser reject trước handler | Audit đúng interception point |
| AR-47 | Proxy | X-Forwarded-For bị spoof | Không thay authoritative IP |
| AR-48 | Correlation | Client request ID sai format | Server ID riêng |
| AR-49 | Flood | Nhiều lỗi trong một batch | Error/event cap |
| AR-50 | Metrics | Raw values vô hạn | Không làm metric cardinality nổ |
| AR-51 | Queue | Audit collector bị đầy | Backpressure/reliability policy |
| AR-52 | Failure | Audit formatter ném exception | Không fallback raw logging |
| AR-53 | Integrity | User thử sửa audit storage | Permission từ chối |
| AR-54 | Confidentiality | Tenant A xem audit tenant B | Authorization từ chối |
| AR-55 | Retention | Hết thời hạn lưu | Data lifecycle policy |
| AR-56 | Upgrade | Logger/collector/CSV writer đổi version | Regression PASS |
| AR-57 | Alert | Một lỗi schema thông thường | Không tự kết luận attack |
| AR-58 | Detection | Nhiều authz denials | Alert dựa trên structured counts |
| AR-59 | Viewer | Long text wrap nhiều dòng | Không nhầm event count |
| AR-60 | Side effect | Validation fail sau ghi dữ liệu | Audit không báo no_side_effect sai |
| AR-61 | Sensitive URL | Raw URL chứa query token | Ghi route template |
| AR-62 | Event collision | Body có field trùng audit schema | Không override fields |
| AR-63 | Transport | Collector mất kết nối | Delivery loss/retry theo policy |
| AR-64 | Clock | Client truyền timestamp sai | occurredAt server-controlled |
| AR-65 | Privacy | Export cho role hạn chế | Chỉ field được phép |
| AR-66 | CSV import | Notes bắt đầu bằng = hợp lệ | Không reject sai; export vẫn an toàn |
| AR-67 | Parser | Error message chứa PII | Map reason enum |
| AR-68 | Rate | Một actor gửi nhiều invalid requests | Quota/sampling có phân loại |
| AR-69 | Policy | Rule version thay đổi | Ghi policyVersion chính xác |
| AR-70 | Evidence | Truy cập kho raw evidence | Access/retention/encryption đúng |

### 19.1. Đếm structured events, không chỉ dòng nhìn thấy

Một viewer có thể tự wrap text thành nhiều dòng thị giác nhưng event store vẫn chứa **một record**. Ngược lại, một newline chưa escape có thể khiến log collector tạo nhiều records.

Test oracle phù hợp:

~~~text
Input rejected exactly once
  -> audit decision events đúng hợp đồng
  -> eventType/outcome/actor/tenant bất biến
  -> không sinh auth/payment event giả
  -> không lộ raw secret ngoài policy
  -> collector indexed event với schema đúng
~~~

Một request có thể tạo thêm application error log hoặc metrics. Đếm audit events theo **eventId/eventType**, không giả định hệ thống chỉ có một record tổng cộng.

### 19.2. Kiểm tra side effects

- HTTP status/response theo contract;
- Không thực thi hành động vượt quyền;
- Atomic reject không tạo mutation trái policy;
- Nếu có partial commit, event phản ánh chính xác;
- Retry không gây duplicate actions;
- Parser error không giữ worker/queue slot vô hạn;
- Không lộ resource khác tenant trong audit.

**Audit log đúng không thay business authorization hoặc transaction correctness.**

### 19.3. Chạy test trên đúng pipeline

~~~text
Fixture input
  -> real ingress/parser/validation
  -> actual audit event builder
  -> configured logger
  -> collector/queue
  -> indexed event store
  -> viewer và report download
~~~

Unit test helper không chứng minh middleware production, error handler và library import đều áp helper. Cần integration tests trên cấu hình log/collector tương ứng trong môi trường được phép.

## 20. Giám sát và vận hành

### 20.1. Metrics

| Metric | Ý nghĩa |
| --- | --- |
| **input_rejected_total** | Số request bị từ chối theo route/reason |
| **audit_event_created_total** | Event được tạo |
| **audit_delivery_failed_total** | Lần chuyển event thất bại |
| **audit_event_dropped_total** | Event bị mất |
| **audit_event_truncated_total** | Field bị truncate |
| **audit_field_redacted_total** | Hoạt động redaction |
| **audit_schema_violation_total** | Event sai schema |
| **audit_collector_parse_error_total** | Collector parse lỗi |
| **audit_queue_depth** | Queue backlog |
| **audit_delivery_latency_ms** | Trễ producer → storage |
| **csv_export_blocked_total** | Export không đạt policy |
| **csv_formula_like_cell_total** | Cell xử lý bởi formula policy |
| **unauthorized_audit_read_total** | Truy cập audit không được phép |
| **audit_retention_purge_total** | Hoạt động data lifecycle |

Metric labels phải low-cardinality, không chứa raw payload, email, URL query, arbitrary field name hoặc full request IDs.

### 20.2. Khi audit writer bị lỗi

| Loại | Chính sách có thể phù hợp |
| --- | --- |
| Debug log | Best-effort có metric dropped |
| Security policy event | Durable queue/aggregation |
| Compliance-critical action | Transactional outbox/journal hoặc fail closed trước commit |
| High-volume malformed request | Bounded queue, counters, aggregation |

Không có một lựa chọn áp cho mọi hệ thống. Nếu compliance yêu cầu audit đầy đủ, stdout best-effort không đủ. Nếu log debug thông thường bị lỗi, fail closed toàn bộ hệ thống có thể không phù hợp. **Chính sách phải được công bố, kiểm thử và theo dõi.**

Không fallback sang ghi rawRequestBody vào console khi audit queue lỗi.

### 20.3. Retention, quyền truy cập và dữ liệu cá nhân

Audit có thể chứa identity references và metadata nhạy cảm. Cần quy định:

- Ai được ghi/xem/export/xóa;
- Mục đích lưu và thời hạn retention;
- Encryption at rest/in transit;
- Masking theo role;
- Data-subject workflows và legal hold khi áp dụng;
- Phân tách raw evidence store với aggregate reports;
- Audit việc đọc/export audit data.

Không giữ nguyên payload không giới hạn chỉ vì có thể hữu ích về sau.

### 20.4. Quy trình điều tra khi nghi log/CSV injection

1. Xác định enforcement point, route/batch, reason và policy version.
2. Tìm event bằng server-generated eventId/requestId.
3. Kiểm tra actor/outcome/eventType có đến từ trusted code không.
4. So sánh số records giữa logger, collector và storage để phát hiện split/merge.
5. Chỉ truy xuất raw evidence nếu được phép và thật sự cần.
6. Xem dashboard, CSV export, terminal và alert có diễn giải data thành code không.
7. Đối chiếu business side effects và transaction state.
8. Xác định false alerts hoặc event integrity bị ảnh hưởng.
9. Sửa tại đúng data/sink boundary rồi thêm regression.
10. Giữ forensic/retention policy, không tự xóa chứng cứ.

Một dòng log trông như admin login chưa đủ chứng minh login thật nếu không có authentication event và identity provenance phù hợp.

## 21. Những sai lầm thường gặp

### “Input đã bị reject nên an toàn để ghi nguyên vào log”

Sai. Rejection chặn một business action, không làm CRLF, HTML, formula hay credential thành dữ liệu an toàn ở các sink khác.

### “Audit toàn bộ payload tốt hơn audit metadata”

Không nhất thiết. Nó làm tăng privacy exposure, log injection surface và chi phí. Ưu tiên decision metadata, còn evidence nguyên bản theo luồng riêng có kiểm soát.

### “JSON.stringify giải quyết cả vấn đề privacy”

Không. JSON serialization giúp giữ cấu trúc record, không tự loại password, token hoặc PII.

### “Parameterized logger tự escape newline”

Không. Logger placeholder không nhất thiết loại CR/LF trong plain-text layout.

### “CSV writer quote field là đủ chặn formula”

Không. CSV syntax và spreadsheet formula interpretation là hai vấn đề khác nhau.

### “Thêm apostrophe giải quyết tất cả CSV injection”

Không có bảo đảm universal qua mọi spreadsheet, locale và save/reimport. Cần test consumer và cell policy.

### “Mọi notes field bắt đầu bằng = đều phải reject”

Không. Một notes string có thể hợp lệ; cần xác định business contract và bảo vệ khi export.

### “Raw validator error message làm reasonCode tiện hơn”

Error message có thể chứa input/PII/internal path. Map sang enum do server sở hữu.

### “Object spread raw body vào event JSON không sao”

Sai. Raw keys có thể override eventType, outcome, actor và gây schema spoofing.

### “X-User-ID và X-Tenant-ID là authentication context”

Không nếu chúng do client gửi chưa qua trusted ingress/authentication.

### “Một invalid request chứng minh có tấn công”

Không. Lỗi UX, schema version hoặc integration cũng có thể gây rejection; cần evidence/correlation.

### “Audit event không cần quota”

Không. Log flood có thể ảnh hưởng availability và forensic quality.

### “Storage có chữ ký chứng minh user value là sự kiện thật”

Không. Tamper-evident storage chỉ bảo vệ record khỏi bị sửa sau ghi, không xác thực ý nghĩa của raw user input.

### “Dashboard nội bộ có thể render raw diagnostic HTML”

Không. Audit store vẫn có thể chứa untrusted data gây DOM XSS nếu viewer dùng innerHTML.

### “Outcome=deny bảo đảm không có side effect”

Không trong partial import hoặc async workflows. Audit phải phản ánh commit/rollback state thực.

### “Audit logger lỗi thì log raw payload ra console”

Nguy hiểm vì có thể lộ secret và làm log forging qua kênh ít được kiểm soát. Cần delivery policy riêng.

### “SQL đã parameterize thì log/CSV sẽ an toàn”

Không. SQL, log text, HTML và spreadsheet cell có grammar riêng; phải bảo vệ theo từng sink.

## 22. Checklist review pull request

- [ ] Xác định rejection nào cần audit, loại nào chỉ cần debug/metrics.
- [ ] Phân biệt audit event, alert, debug log và raw forensic evidence.
- [ ] Event type/time/outcome/stage/reason do trusted code quyết định.
- [ ] Actor/tenant đến từ authentication/authorization context.
- [ ] Có server-generated eventId/requestId và sourceComponent rõ.
- [ ] ReasonCode/action/routeId/fieldCode là enums hữu hạn.
- [ ] Parser error được map, không log raw exception/payload.
- [ ] Không spread req.body hoặc req.headers vào audit event root.
- [ ] Không log Authorization/Cookie/password/token/API key/PII không cần.
- [ ] Data minimization không bị nhầm với truncation.
- [ ] Nếu preview, phải được duyệt, bounded, masked, escaped và access-controlled.
- [ ] Nếu fingerprint, đã review HMAC/dictionary risk/key lifecycle.
- [ ] Dùng structured logger và JSON/event serializer đúng.
- [ ] Một event không bị split bởi CR/LF/controls.
- [ ] ANSI/Unicode separators được xử lý theo terminal/viewer.
- [ ] Không tự nối JSON strings hoặc raw suffix sau serializer.
- [ ] Header/proxy metadata có provenance; không làm identity từ raw header.
- [ ] Audit transport có bounded queue, loss metrics và retention policy.
- [ ] SIEM không dùng raw log lines làm actor/eventType authoritative.
- [ ] Viewer có text encoding, không innerHTML raw.
- [ ] SIEM query có escaping/parameterization phù hợp.
- [ ] CSV report dùng writer đúng và không xuất raw payload mặc định.
- [ ] Với untrusted cells, có spreadsheet formula policy theo consumer.
- [ ] Test các tiền tố = + - @, controls, locale và round-trip.
- [ ] Cân nhắc XLSX typed string cells khi cần export user text.
- [ ] CSV import có byte/row/error count limits và bounded summary.
- [ ] Row number từ CSV parser, không tự đếm newline raw.
- [ ] Partial import được audit đúng, retry có idempotency policy.
- [ ] Không dùng raw values/URL/email/requestId làm metric labels high-cardinality.
- [ ] Sampling/aggregation không làm mất security-critical events ngoài policy.
- [ ] Có unit tests schema, privacy, controls, CSV export và field spoofing.
- [ ] Có integration tests qua collector/viewer/report.
- [ ] Có test tenant isolation, audit access và retention.
- [ ] Audit delivery failure không fallback raw logging hay nới quyền.
- [ ] Có regression khi nâng logger, collector, CSV writer, spreadsheet consumer, SIEM.

## 23. Câu hỏi tự đánh giá

**Câu 1.** Vì sao input bị validation reject vẫn nguy hiểm khi đưa vào log?

**Trả lời:** Rejection chặn business action nhưng dữ liệu vẫn có thể chứa CRLF, HTML, CSV formula hoặc secrets và được diễn giải bởi downstream sinks.

**Câu 2.** Một event cần raw quantity sai kiểu không?

**Trả lời:** Thường không. ReasonCode, fieldCode, route/action, requestId và policyVersion đủ cho nhiều trường hợp; raw value là ngoại lệ được kiểm soát.

**Câu 3.** Vì sao eventType không được lấy từ request body?

**Trả lời:** Client có thể giả mạo decision, biến deny thành allow hoặc giả sự kiện đăng nhập. EventType thuộc code path đã xác thực.

**Câu 4.** Logger placeholders có thay thế output encoding không?

**Trả lời:** Không. Chúng không tự loại newline trong mọi plain-text appender.

**Câu 5.** CSV quoting có đủ chặn formula injection không?

**Trả lời:** Không. CSV quotes bảo vệ row/column syntax; spreadsheet có thể coi cell là formula sau parse.

**Câu 6.** Có nên reject mọi notes string bắt đầu bằng dấu bằng?

**Trả lời:** Phụ thuộc business field contract. Nếu text hợp lệ, cần bảo vệ khi export chứ không tự động coi nó là malicious.

**Câu 7.** Vì sao SHA-256 thuần không bảo đảm ẩn danh email?

**Trả lời:** Dữ liệu entropy thấp có thể bị đoán và so khớp qua dictionary. Cần privacy review và HMAC khi có use case hợp lệ, hoặc không fingerprint.

**Câu 8.** Parser thất bại trước khi tạo object thì audit thế nào?

**Trả lời:** Ghi parser-level reason và metadata đã biết, không đoán field từ raw bytes.

**Câu 9.** WAF chặn request nhưng backend không có log có nghĩa request được chấp nhận không?

**Trả lời:** Không. Enforcement point là gateway; audit cần gateway telemetry và sourceComponent rõ.

**Câu 10.** Vì sao import CSV có 10.000 lỗi không nên tạo vô hạn audit events?

**Trả lời:** Có thể gây log flood/DoS. Dùng capped errors và batch summary, với cơ chế riêng cho security-critical events.

**Câu 11.** Outcome=deny chứng minh mọi side effects đã rollback không?

**Trả lời:** Không. Partial commits hoặc async actions có thể đã thay đổi dữ liệu, phải dùng workflow/transaction state đáng tin.

**Câu 12.** JSON logging tự bảo vệ dashboard khỏi XSS không?

**Trả lời:** Không. Viewer có thể đưa string vào innerHTML; cần textContent/HTML encoding.

**Câu 13.** Vì sao server requestId nên tách khỏi client correlation ID?

**Trả lời:** Client ID có thể trùng/spoof, còn server ID được tạo bởi trusted middleware và phù hợp hơn cho correlation.

**Câu 14.** Alert nên dựa vào raw log line có chữ “admin success” không?

**Trả lời:** Không. Dùng structured eventType/principal/decision của authentication code.

**Câu 15.** Kiểm soát quan trọng khi export audit sang spreadsheet?

**Trả lời:** Data minimization, CSV writer đúng, formula policy theo consumer, test round-trip, cân nhắc XLSX typed strings và quyền export.

**Câu 16.** Làm sao chứng minh log forging đã được ngăn?

**Trả lời:** Event count/schema/provenance đúng trong collector, không synthetic event, không raw newline/secret vượt policy.

**Câu 17.** Audit writer lỗi thì có nên ghi raw body lên console?

**Trả lời:** Không. Cần delivery failure policy, durable retry hoặc fail closed khi nghiệp vụ yêu cầu.

**Câu 18.** Vì sao visual wrapping khác physical record?

**Trả lời:** Viewer có thể wrap một value thành nhiều dòng thị giác dù storage vẫn chỉ là một event; log forging liên quan record/semantic boundary.

## Kết luận

**Audit rejected input là ghi nhận quyết định từ chối có nguồn tin cậy, không phải lưu mọi dữ liệu đã bị từ chối.** Một payload đã bị validation chặn vẫn có thể gây log forging, HTML/DOM injection trong dashboard hoặc formula injection trong báo cáo CSV nếu bị đưa vào ngữ cảnh mới mà thiếu bảo vệ.

Thiết kế đúng bắt đầu từ **event schema cố định, reason/field codes allowlist, actor và outcome từ trusted context, data minimization, redaction và structured serialization**. Khi xuất báo cáo, áp **cell policy theo spreadsheet consumer**, không chỉ CSV quoting. Kết hợp quota chống audit flood, retention, access control, audit-delivery reliability và integration tests đến tận collector/viewer/export. Mục tiêu là giữ **input bị từ chối** như một **dữ kiện audit đáng tin**, không để nó tự trở thành **sự kiện bảo mật giả hoặc công thức được thực thi ngoài ý định**.




