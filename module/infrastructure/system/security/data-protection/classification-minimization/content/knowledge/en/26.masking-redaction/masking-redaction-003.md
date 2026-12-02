# Log redaction

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **log redaction** là gì, tại sao dữ liệu trong log phải được coi là một tài sản dữ liệu cần phân loại, phân quyền, retention và kiểm soát chia sẻ.
- Phân biệt **redaction, masking, suppression, hashing, pseudonymization, tokenization, encryption** và **không thu thập/không ghi log**, đặc biệt khi dữ liệu là mật khẩu, access token, giấy tờ định danh hoặc thông tin cá nhân.
- Xây dựng **logging contract theo activity và purpose** bằng trường được phép ghi (*allowlist*), thay vì serialize cả request, response, entity hoặc exception.
- Kiểm soát dữ liệu nhạy cảm trong **HTTP headers, URL/query parameters, cookies, request body, SQL/bind values, ORM, stack traces, MDC, OpenTelemetry, metrics, audit, message broker, OCR và AI/RAG**.
- Thiết kế **redaction trước khi phát sinh log**, phòng vệ bổ sung ở formatter/appender/collector và kiểm soát bên nhận qua egress, không phụ thuộc vào một biểu thức chính quy duy nhất.
- Dùng ví dụ **Spring Boot/SLF4J, Python, JSON Schema, cấu hình giả lập và kiểm thử** để giảm dữ liệu trong log mà vẫn giữ đủ thông tin chẩn đoán.
- Thiết kế **kiểm thử canary tổng hợp, schema tests, negative tests, integration với sink thực**, phát hiện hồi quy khi thư viện hoặc schema thay đổi.
- Xử lý **log đã lộ dữ liệu**: khoanh vùng, ngừng nguồn phát tán, kiểm tra quyền và bản sao, loại bỏ theo quy trình phù hợp, thu hồi secret khi cần và ghi bằng chứng trung thực.
- Phối hợp log redaction với **data classification, need-to-know, purpose limitation, retention, xóa và bảo vệ log/backup/processor/test data** trong toàn bộ vòng đời.

Bài thuộc chương **Masking và redaction** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng tới kiểm kê và phân loại dữ liệu, gắn nhãn nhạy cảm, giới hạn việc thu thập, xử lý, chia sẻ và lưu trữ; thực hành masking, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu thử nghiệm. **Log redaction** giải quyết một điểm rủi ro quan trọng: dữ liệu có thể được bảo vệ tốt trong database nhưng lại bị sao chép vào log, trace, crash report hoặc nền tảng observability với người nhận và thời gian lưu khác hẳn.

## 1. Log redaction là gì?

**Log redaction** là loại bỏ hoặc thay thế nội dung không được phép xuất hiện trong bản ghi sự kiện kỹ thuật hoặc nghiệp vụ, nhằm bảo đảm các trường nhạy cảm không lọt qua ranh giới logging và không làm lộ thông tin khi quan sát, truy vấn, xuất hoặc chia sẻ log.

Một lỗi có thể phát sinh như sau:

```text
HTTP request -> API -> business service -> database
                   |
                   +-> application log -> collector -> SIEM/APM
                                     -> search/index -> export
                                     -> backup/archive -> vendor support
```

Ngay cả khi API trả về một DTO đã masking, một dòng debug kiểu `log.info("request={}", request)` có thể ghi nguyên dữ liệu vào đường phụ đó. Tài khoản người vận hành, dịch vụ log collector và nhà cung cấp monitoring có thể không có need-to-know với dữ liệu gốc.

### Minh họa

**Log không phù hợp — chỉ dùng dữ liệu giả:**

```text
2026-11-30 INFO  auth.login email=learner@example.test
  password=NOT_A_REAL_PASSWORD accessToken=FAKE_TOKEN_DO_NOT_USE
  sessionCookie=FAKE_SESSION_VALUE

2026-11-30 ERROR verify case=CASE-EXAMPLE-104
  rawOcrText="FAKE_DOCUMENT_CONTENT_FOR_TEST"
  requestBody="<full original document would appear here>"
```

**Log đã giảm dữ liệu phù hợp hơn:**

```json
{
  "event": "authentication_attempt",
  "outcome": "DENIED",
  "reasonCode": "INVALID_CREDENTIALS",
  "correlationId": "CORR-EXAMPLE-104",
  "service": "identity-api",
  "durationMs": 38
}
```

```json
{
  "event": "verification_job_failed",
  "outcome": "RETRY_REQUIRED",
  "reasonCode": "OCR_PROVIDER_TIMEOUT",
  "caseRef": "CASE-EXAMPLE-104",
  "correlationId": "CORR-EXAMPLE-105",
  "processorRef": "APPROVED-OCR-PROCESSOR"
}
```

Không còn mật khẩu, token hoặc raw OCR text; các trường giữ lại phải được **phân loại, cho phép và giữ đúng thời hạn**. `caseRef` và `correlationId` vẫn có thể liên kết tới cá nhân nếu bên nhận có dữ liệu bổ trợ; chúng **không tự là dữ liệu ẩn danh**.

### Định nghĩa đúng cho phạm vi bài

- **Không ghi dữ liệu gốc nếu không cần** là thiết kế ưu tiên.
- **Redaction** là biện pháp bảo vệ khi thông tin có nguy cơ đi qua kênh log.
- **Kiểm soát sink và vòng đời** vẫn cần thiết, vì redaction không tự hủy bản log đã phát tán trước đó.
- **Kiểm thử nội dung thực tế** quan trọng hơn tin vào một quy tắc regex hoặc một checkbox trong hệ thống logging.

## 2. Vì sao log là bản sao dữ liệu riêng?

Một log thường bị xem là “metadata kỹ thuật”, nhưng nội dung thực tế có thể gồm:

- **Trực tiếp:** email, số điện thoại, họ tên, tài khoản, địa chỉ, số định danh, ảnh, văn bản OCR.
- **Thông tin xác thực:** password, API key, bearer token, session ID, cookie, refresh token, secret trong connection string.
- **Thông tin liên kết:** user ID, tenant ID, device ID, IP, URL, case ID, order ref, correlation ID.
- **Dữ liệu nội bộ:** cấu trúc bảng, query, đường dẫn file, địa chỉ dịch vụ, rule phân quyền, incident details.
- **Tệp và nội dung tự do:** request/response body, attachment, prompt, AI tool response, stack trace chứa dữ liệu đầu vào.
- **Bản dẫn xuất:** fingerprint/hash có thể liên kết, số đếm nhóm nhỏ, location bucket, search query.

Log có thể được:

1. Ghi ở filesystem hoặc stdout container.
2. Đọc bởi sidecar/agent tập trung.
3. Chuyển sang message bus và log collector.
4. Index vào hệ tìm kiếm hoặc SIEM.
5. Tạo dashboard, alert, screenshot và ticket.
6. Xuất CSV, gửi email hoặc chia sẻ với vendor hỗ trợ.
7. Lưu trong archive, snapshot và backup.

Vì vậy, **retention của dữ liệu nguồn và retention của log không mặc nhiên giống nhau**. Không thể nói “đã xóa hồ sơ trong database” nếu raw giá trị vẫn tồn tại trong log với một chính sách khác.

## 3. Log redaction khác masking, hashing và encryption như thế nào?

| Cơ chế | Đầu ra | Giới hạn trọng yếu |
| --- | --- | --- |
| **Do not log / suppression** | Không tạo field hoặc event không cần | Ưu tiên cho password, token, raw giấy tờ, prompt nhạy cảm |
| **Field redaction** | `authorization: [REDACTED]` | Cần xử lý mọi nơi field có thể xuất hiện, kể cả nested |
| **Masking** | `contact: ***-***-1234` | Phần còn lại vẫn có thể liên kết; một số use case không cần cả last4 |
| **Truncation/generalization** | IP bucket, tháng thay timestamp chính xác | Có thể vẫn là dữ liệu liên quan người hoặc có nguy cơ suy luận |
| **Hash** | Digest xác định | Hash email hoặc token không tự ẩn danh, dễ liên kết/đoán |
| **HMAC/tokenization** | Mã có thể đối chiếu theo key/mapping | Thường là pseudonymization; khóa và mapping cần bảo vệ |
| **Encryption** | Nội dung mã hóa | Bên có khóa hoặc collector giải mã vẫn truy cập raw |
| **Log retention** | Bản log bị xử lý theo hạn | Không ngăn lộ trong thời gian còn tồn tại |
| **Access control** | Chỉ người được phân quyền đọc log | Không giảm nội dung log; admin có thể vẫn đọc secret |
| **Redaction tại viewer** | UI che field khi xem | Raw vẫn có thể ở collector, index, export và backup |

### Vì sao không nên log SHA-256 của email?

Một digest không có salt/key có thể bị đoán bằng danh sách email, đồng thời là định danh ổn định qua nhiều hệ thống. Ngay cả HMAC có key riêng vẫn tạo khả năng liên kết trong phạm vi người có quyền sử dụng và cần quản lý như một định danh giả.

Nếu tác vụ chỉ cần biết “login thành công hay thất bại” thì **không log email hoặc hash email** là phương án giảm dữ liệu tốt hơn. Nếu cần đối soát hành vi theo chủ thể vì mục đích đã duyệt, dùng **opaque reference** được cấp trong phạm vi đó, quyền truy vấn, TTL và retention tương ứng; không gọi nó là anonymous.

### Redaction không phải giả danh hóa toàn bộ nội dung

`"[REDACTED]"` trong một field không bảo đảm các field khác không suy ra người đó. Ví dụ một error log có vị trí rất cụ thể, timestamp và mã sự kiện hiếm vẫn có thể tiết lộ cá nhân dù số định danh đã bị che.

## 4. Nguyên tắc ưu tiên: không log raw rồi mới che

Xét hai thiết kế:

**Thiết kế A — dễ rò dữ liệu:**

```text
Request chứa raw PII/secret
  -> serialize toàn bộ request thành chuỗi
  -> chuyển chuỗi qua logger/queue/appender
  -> regex redaction trong collector
  -> lưu và hiển thị
```

**Thiết kế B — ưu tiên minimization:**

```text
Request chứa raw PII/secret
  -> ứng dụng chọn event theo purpose và field allowlist
  -> chỉ tạo safe values / reason code / references phù hợp
  -> serialize một structured log event tối thiểu
  -> appender/collector kiểm tra lần nữa
  -> lưu và hiển thị theo quyền/retention
```

Ở thiết kế A, bản raw có thể đã xuất hiện trong **memory, thư viện instrumentation, stdout, buffering hoặc transport** trước khi collector che; một sink thứ hai có thể bỏ qua filter. Ở thiết kế B, lớp logger chỉ thấy dữ liệu đã được hạn chế ngay tại source.

### Thứ tự phòng vệ

1. **Không thu thập/ghi** field không cần trong event.
2. **Allowlist** theo event type và use case.
3. **Phân quyền/logging contract** theo classification và purpose.
4. **Redact/sanitize bổ sung** trước formatter hoặc tại điểm xuất.
5. **Output schema validation** và kiểm tra serialization.
6. **Sink isolation, encryption, access control, retention** ở collector/storage.
7. **Kiểm thử toàn pipeline, monitoring drift** và incident process khi lỗi xảy ra.

Không thể dựa duy nhất vào bước 4 để bù cho việc ứng dụng liên tục log raw dữ liệu.

## 5. Quy tắc logging theo processing purpose

Log cũng là một hoạt động xử lý dữ liệu. Mỗi event cần mục đích:

| Event | Nhu cầu hợp lệ có thể có | Trường phù hợp hơn | Không mặc định ghi |
| --- | --- | --- | --- |
| Login attempt | Phát hiện lỗi đăng nhập/lạm dụng | Event code, outcome, reason code, correlation ref | Password, full token, cookie, raw form |
| API error | Chẩn đoán lỗi dịch vụ | Endpoint template, error class/code, duration, trace ID | Query string raw, body, Authorization |
| Payment failure | Đối soát lỗi kỹ thuật | Transaction ref được duyệt, error category | Số thẻ, CVV, payment secret |
| OCR timeout | Retry/sửa tích hợp | Job ref, provider ref, timeout reason | Ảnh giấy tờ, raw OCR text |
| Access denied | Bằng chứng quyết định IAM | Subject ref, resource ref, policy/version, action | Dữ liệu bị từ chối truy cập |
| Data export | Audit egress | Recipient ref, contract, field set version, count bucket | Toàn bộ CSV/PDF contents |
| Cache miss | Đo hiệu năng | Cache namespace, outcome, duration | Raw cache key là email/token |
| RAG retrieval | Observability AI | Chunk/source refs đã duyệt, retrieval outcome | Full text chunk, embeddings, prompt |
| Secret rotation | Xác nhận quy trình | Key reference, rotation outcome | Old/new secret values |
| Retention cleanup | Xác minh dọn dữ liệu | Asset ref, policy/version, outcome | Giá trị vừa được xóa |

**“Có thể phù hợp” không phải phê duyệt tự động**. Một mã tham chiếu cũng có thể là dữ liệu liên kết; cần xác minh thật sự cần lưu, ai đọc được và trong bao lâu.

### Tách operational log và audit log

- **Operational log:** chẩn đoán lỗi, hiệu năng, vận hành. Thường ưu tiên event code/trace context và hạn chế giá trị cá nhân.
- **Security audit:** ghi quyết định/truy cập/hành động, cần toàn vẹn, giới hạn quyền, retention và bằng chứng riêng.
- **Data processing audit:** ghi hoạt động xử lý, purpose, data asset, policy và outcome.

Không sử dụng operational log làm bản sao đầy đủ của mọi request “để audit”; cũng không ghi raw hồ sơ trong audit nhằm chứng minh một quyết định nếu chỉ cần metadata và reference.

## 6. Field classification và logging contract

Một field không được quyết định “log được” chỉ vì nó có kiểu `String` hay không nằm trong một danh sách regex.

### Phân loại theo nội dung

| Nhóm | Ví dụ | Hướng chính sách |
| --- | --- | --- |
| **Secret/credential** | Password, refresh token, API key, private key | Không ghi giá trị; không masking “last4” tùy tiện |
| **Restricted identity** | Ảnh giấy tờ, OCR text, số định danh | Không log raw, chỉ tham chiếu nếu thực sự cần |
| **Personal/contact** | Email, phone, address, IP, device identifier | Chỉ field cần, xem masking/aggregation, scope/TTL |
| **Confidential business** | Nội dung hợp đồng, dữ liệu giá riêng, proprietary prompt | Hạn chế log, tránh raw field |
| **Linkable identifiers** | User ID, caseRef, traceId | Được quản lý theo purpose/need-to-know |
| **Operational metadata** | Error code, service, build, duration | Có thể ghi với schema/label hợp lệ |
| **Free text** | Search text, support message, SQL string, exception message | Rủi ro cao vì chứa dữ liệu bất kỳ |

### Không suy từ tên field ra mức nhạy cảm

Một field `message` có thể chỉ là `"timeout"` hoặc chứa cả `Authorization: Bearer ...`. Một field `metadata` có thể chứa JSON nested có ảnh giấy tờ. Một `fileName` có thể chứa tên/số định danh. Hợp đồng log nên coi **giá trị đầu vào không tin cậy** là trường không được serialize tự do.

## 7. Một pipeline log redaction nhiều lớp

```mermaid
flowchart TD
  REQ["Request / job / event"] --> CODE["Application business logic"]
  CODE --> CONTRACT["Event allowlist theo purpose, label, owner"]
  CONTRACT --> SAFE["Tạo structured safe event, không serialize raw"]
  SAFE --> FILTER["Process-side guard/filter bổ sung"]
  FILTER --> SINK["stdout/file/agent/OTel exporter"]
  SINK --> COLLECT["Collector validation, sink-specific sanitation"]
  COLLECT --> STORE["Central logs/SIEM/APM có ACL và retention"]
  STORE --> SHARE["Dashboard/alert/export theo need-to-know"]
  STORE --> LIFECYCLE["TTL, deletion/backup reconciliation"]
  CLASS["Inventory + classification + policy registry"] --> CONTRACT
  CLASS --> FILTER
  CLASS --> COLLECT
  BAD["Unknown fields / raw canary"] -. "Chặn hoặc review" .-> FILTER
  BAD -. "Detect" .-> COLLECT
```

**Đây là kiến trúc minh họa**, không phải cam kết rằng mọi collector có khả năng xóa/sửa raw bytes sau khi nhận. Nếu process-side logger đã ghi raw vào stdout, một filter chỉ ở SIEM có thể không bảo vệ container logs, host logs hoặc những sink khác.

### Defense in depth không biến filter thành nguồn chân lý

- **Ứng dụng** hiểu purpose và nên quyết định field cho phép.
- **Formatter/appender** có thể phát hiện và che pattern ngoài dự kiến, nhưng không hiểu mọi cấu trúc dữ liệu.
- **Collector** là lớp kiểm tra/loại trường theo schema cuối, hữu ích khi nhiều producer.
- **Viewer** có thể phân quyền/che tiếp, song không thay thế bảo vệ tại ingestion.
- **Access và retention** là bắt buộc ngay cả khi log chỉ còn metadata liên kết.

## 8. Structured logging thay vì ghép chuỗi tùy ý

Một log event có cấu trúc giúp kiểm tra những trường nào tồn tại và áp allowlist.

**Anti-pattern:**

```java
// KHÔNG dùng trong production khi request/entity có dữ liệu nhạy cảm.
log.info("Verification request: {}", request);
log.debug("Customer entity = {}", customer);
log.error("Provider failure: " + exception.getMessage());
```

`request.toString()`, serialization của entity và `exception.getMessage()` có thể lộ dữ liệu ngoài dự kiến, kể cả khi đã loại một vài field khỏi API response.

**Hướng tốt hơn:**

```json
{
  "schemaVersion": 2,
  "event": "verification_provider_call",
  "service": "verification-api",
  "outcome": "TIMEOUT",
  "reasonCode": "PROVIDER_NOT_RESPONDING",
  "jobRef": "JOB-EXAMPLE-104",
  "providerRef": "APPROVED-OCR-PROVIDER",
  "durationMs": 1200
}
```

### Không phải JSON là tự an toàn

```json
{
  "event": "debug_customer",
  "payload": {
    "customerEmail": "learner@example.test",
    "identityDocument": "FAKE_DOCUMENT_FOR_TEST",
    "sessionToken": "FAKE_SESSION_VALUE"
  }
}
```

Đây vẫn là raw data, chỉ có thêm dấu ngoặc JSON. Mục tiêu là **schema có allowlist theo event**, không phải thay text logs bằng JSON logs rồi cho serializer nhận toàn object.

### Nguyên tắc thiết kế field

- Dùng **`event_code` và `reason_code`** có tập giá trị kiểm soát thay cho thông điệp tự do.
- `endpoint_template` như `/cases/{caseId}` thay full URL có query string.
- Dùng **ID công việc/nguồn** khi cần chẩn đoán, quản lý quyền truy ngược.
- Khi chỉ cần số liệu hiệu năng, dùng `duration_ms`, `status_class`, `service_name`.
- Không thêm `requestBody`/`headers`/`rawSql`/`prompt`/`allFields` làm escape hatch.
- Phân loại cả trường mới khi schema thay đổi, tránh tự phát hành theo serializer mặc định.

## 9. Mẫu logging contract có thể kiểm tra

Một contract dùng chung cho producer, collector và test cần quy định:

- Event type và schema version.
- Processing activity/purpose, data owner và log owner.
- Allowed fields, types và ràng buộc trên từng field.
- Forbidden fields hoặc categories, kể cả nested object.
- Sensitivity của ID còn lại và sink nào được phép nhận.
- Maximum event size, length, label cardinality và retention.
- Correlation và quyền link ngược tới nguồn.
- Phản ứng khi nhận unknown field: **reject/drop/log metadata-only**, không tự chuyển nguyên payload vào error sink.
- Version, reviewer, evidence và change management.

### YAML minh họa

```yaml
logging_contract:
  id: VERIFY-PROVIDER-LOG-V1
  status: DRAFT_FOR_REVIEW
  owner_role: verification-platform-owner
  processing_activity_ref: ACT-VERIFY-CASE
  purpose_ref: diagnose_provider_call
  classification_ref: SECURITY-LOG-METADATA

  event:
    name: verification_provider_call
    schema_version: 1
    allowed_fields:
      event: {type: enum}
      outcome: {type: enum}
      reasonCode: {type: enum}
      jobRef: {type: opaque_reference}
      providerRef: {type: approved_provider_reference}
      durationMs: {type: nonnegative_integer}
      correlationId: {type: restricted_reference}
    unknown_fields: reject_without_raw_logging

  forbidden_categories:
    - authentication_secrets
    - raw_identity_documents
    - raw_ocr_text
    - request_response_bodies
    - full_sql_bind_parameters
    - ai_prompt_or_tool_payload
    - arbitrary_exception_message

  sinks:
    allowed:
      - approved_application_log_collector
    raw_payload_logging: forbidden
    export_requires_separate_authorization: true

  lifecycle:
    retention_policy_ref: VERIFY-LOG-RETENTION
    audit_policy_ref: LOGGING-POLICY-CHANGE-AUDIT
    backup_copy_review_required: true

  governance:
    policy_version: 1
    reviewer_role: data-governance
    approval_ref: null
    contract_test_ref: null
```

Đây là **mẫu giả lập chưa có hiệu lực**: `DRAFT_FOR_REVIEW` và `approval_ref: null` nghĩa là cần owner/reviewer và thực thi kỹ thuật trước production. Không có engine log nào tự hiểu YAML này nếu không được tích hợp.

## 10. JSON Schema cho event không có field ngoài dự kiến

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "VerificationProviderLog",
  "type": "object",
  "additionalProperties": false,
  "required": ["event", "outcome", "reasonCode", "durationMs"],
  "properties": {
    "event": {
      "const": "verification_provider_call"
    },
    "outcome": {
      "enum": ["SUCCESS", "TIMEOUT", "ERROR"]
    },
    "reasonCode": {
      "enum": ["OK", "PROVIDER_NOT_RESPONDING", "PROVIDER_ERROR"]
    },
    "jobRef": {
      "type": "string",
      "maxLength": 64
    },
    "providerRef": {
      "enum": ["APPROVED-OCR-PROVIDER", "APPROVED-FALLBACK"]
    },
    "durationMs": {
      "type": "integer",
      "minimum": 0
    },
    "correlationId": {
      "type": "string",
      "maxLength": 64
    }
  }
}
```

**Giới hạn:** `additionalProperties: false` chỉ có tác dụng nếu validation thực sự chạy tại nơi thích hợp; schema không tự xác minh `jobRef` hoặc `correlationId` không chứa PII. Cần phát sinh ID an toàn từ server, giới hạn ký tự, length, logging escape và retention. Trong thực tế, các field được phép có thể cần ràng buộc chặt hơn theo contract của hệ thống.

### Một lỗi nguy hiểm khi validator thất bại

Không ghi:

```text
Validation failed. Rejected log payload was:
<all rejected fields and raw values>
```

Điều đó đưa chính dữ liệu bị từ chối sang log lỗi. Chỉ ghi **event type, schema version, field names đã được duyệt hoặc mã lỗi**, không ghi nguyên giá trị. Với field name do user kiểm soát, cũng phải sanitize và limit.

## 11. Spring Boot/SLF4J: ví dụ log thông qua safe event

Trong Java/Spring Boot, điểm quan trọng là **không truyền request/entity chứa PII vào logger**, kể cả khi appender có một regex để redaction.

### Ví dụ record metadata

```java
package example.logging;

public record SafeProviderLogEvent(
    String eventCode,
    String outcomeCode,
    String reasonCode,
    String jobRef,
    long durationMs
) {}
```

Ví dụ service:

```java
package example.logging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class VerificationLog {
    private static final Logger log =
        LoggerFactory.getLogger(VerificationLog.class);

    // Chỉ chấp nhận những mã đã được kiểm soát, không lấy từ user input.
    public static void providerTimeout(String safeJobRef, long durationMs) {
        log.warn(
            "event={} outcome={} reasonCode={} jobRef={} durationMs={}",
            "verification_provider_call",
            "TIMEOUT",
            "PROVIDER_NOT_RESPONDING",
            safeJobRef,
            durationMs
        );
    }

    private VerificationLog() {}
}
```

**Điều kiện:** `safeJobRef` phải do service phát sinh/theo contract, không được chuyển thẳng từ request parameter, filename hoặc email. Một tên tham số `safeJobRef` tự nó **không bảo đảm an toàn**. Code đang dùng SLF4J parameterized logging nên giảm thao tác nối chuỗi, nhưng **không tự redact** mọi giá trị; nếu đưa secret vào tham số `{}` thì logger vẫn có thể ghi secret.

### Anti-pattern: log object trực tiếp

```java
// Anti-pattern: Java record/entity toString() có thể chứa mọi field.
log.info("case={}", caseEntity);

// Anti-pattern: JSON dump của request.
log.debug("request={}", objectMapper.writeValueAsString(request));

// Anti-pattern: response gốc từ OCR hoặc provider.
log.error("Provider response={}", providerResponse);

// Anti-pattern: throwable message có thể nhúng request URL/token.
log.error("Operation failed", throwableFromUntrustedLibrary);
```

Không mặc định logger che những field nhạy cảm chỉ vì chúng có annotation ẩn trong serializer khác. Một annotation như `@JsonIgnore` nếu có cũng không đảm bảo `toString()`, exception hoặc một thư viện logging thứ ba sử dụng cùng logic.

### Với exception, dùng mã lỗi thay message raw

Ví dụ:

```java
try {
    invokeProvider();
} catch (ProviderTimeoutException ex) {
    log.warn(
        "event={} outcome={} reasonCode={}",
        "verification_provider_call",
        "RETRY_REQUIRED",
        "PROVIDER_NOT_RESPONDING"
    );
    // Exception thực được xử lý ở luồng lỗi đáng tin;
    // không in raw message/cause nếu chúng có thể chứa body/token.
}
```

Không nên cấm ghi mọi stack trace một cách máy móc: thông tin chẩn đoán đôi khi cần thiết. Thay vào đó, hãy xây dựng **error classification và safe exception handling**; xem xét tên lớp, stack frames, message/cause, suppressed exceptions và library behavior. Chỉ log stack trace sau khi chứng minh **nội dung không chứa dữ liệu nhạy cảm** hoặc qua luồng được hạn chế và kiểm soát.

## 12. Logback/appender regex là lớp phòng vệ phụ, không phải giải pháp chính

Một số ứng dụng dùng pattern formatter hoặc appender filter để replace những chuỗi có hình dạng secret/PII. Cách này hữu ích để bắt các trường hợp vô tình lọt nhưng có giới hạn lớn:

- Thường chỉ xử lý **formatted message**, không chắc xử lý MDC, structured arguments, throwable, marker, JSON nested hoặc binary attachment.
- Có thể bỏ sót encoded/escaped/multiline value.
- Regex áp theo mẫu dễ có **false negative** (secret không khớp) và **false positive**.
- Một appender khác hoặc exporter trực tiếp có thể không dùng filter.
- Dữ liệu có thể đã đi vào process buffer/agent trước khi filter.
- Chi phí redaction có thể làm tăng latency/CPU hoặc gây lỗi khi pattern phức tạp.
- Cấu hình debug/diagnostic tạm có thể bỏ qua đường chính.

### Mẫu pseudoconfiguration

```yaml
log_redaction_defense_in_depth:
  application_policy:
    structured_events_only: true
    raw_request_response_logging: false
    secret_values_never_logged: true
  formatter:
    supplemental_patterns:
      - "authorization_header"
      - "known_api_key_prefix"
      - "approved_personal_data_patterns"
    cover_message_and_context: required_by_test
  collector:
    unknown_fields: drop_or_quarantine_without_raw_dump
    allowlist_schema_validation: true
    on_violation: block_and_emit_metadata_alert
  audit:
    log_raw_redaction_input: false
```

Đây là **cấu hình minh họa mang tính kiến trúc**, không phải cú pháp Logback hay OTel Collector có thể chép vào chạy. Cần đánh giá cụ thể phiên bản framework và pipeline đang triển khai.

### Không kiểm thử regex trên secret production

Dùng **canary tổng hợp** có chuỗi giả đặc trưng để kiểm chứng tuyến sản phẩm. Không đưa access token còn hiệu lực, password người dùng hoặc giấy tờ thật vào unit test, log hay ticket để chứng minh tính năng hoạt động.

## 13. Python: tạo event theo allowlist thay vì redaction bằng regex toàn chuỗi

Một cách giảm rủi ro là chỉ xây dựng event từ những **giá trị đã được chuẩn hóa theo contract**.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Any

class Outcome(str, Enum):
    SUCCESS = "SUCCESS"
    TIMEOUT = "TIMEOUT"
    ERROR = "ERROR"

ALLOWED_REASONS = {
    "OK",
    "PROVIDER_NOT_RESPONDING",
    "PROVIDER_ERROR",
}

@dataclass(frozen=True)
class ProviderLogContext:
    outcome: Outcome
    reason_code: str
    duration_ms: int

def build_safe_provider_event(ctx: ProviderLogContext) -> dict[str, Any]:
    if ctx.reason_code not in ALLOWED_REASONS:
        raise ValueError("Unsupported reason code")
    if ctx.duration_ms < 0:
        raise ValueError("Invalid duration")

    # Không nhận request/response raw, email, token hoặc OCR text.
    return {
        "event": "verification_provider_call",
        "outcome": ctx.outcome.value,
        "reasonCode": ctx.reason_code,
        "durationMs": ctx.duration_ms,
    }

safe_event = build_safe_provider_event(
    ProviderLogContext(
        outcome=Outcome.TIMEOUT,
        reason_code="PROVIDER_NOT_RESPONDING",
        duration_ms=1200,
    )
)

assert set(safe_event) == {
    "event", "outcome", "reasonCode", "durationMs"
}
```

Mã trên minh họa **hợp đồng cho một loại event**; không phải bộ lọc redaction toàn hệ thống. Nếu bổ sung `actorRef`, `resourceRef` hoặc `correlationId` cần nguồn đáng tin, validation, classification và retention riêng.

### Không thêm “fallback log raw” trong except

```python
# Anti-pattern: lỗi validation lại dump chính nội dung đáng chặn.
try:
    event = validate(raw_event)
except Exception:
    logger.error("Invalid event=%r", raw_event)

# Hướng phù hợp: chỉ log mã lỗi đã được kiểm soát.
try:
    event = validate(raw_event)
except Exception:
    logger.error(
        "event=logging_contract_rejected reasonCode=SCHEMA_INVALID"
    )
```

Tham số `raw_event` trong ví dụ là mô tả anti-pattern; không cần tạo hay lưu nó trong môi trường production.

## 14. Log redaction cho HTTP: headers, path, query, body

HTTP có nhiều vị trí dữ liệu nhạy cảm ngoài body:

| Vị trí | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Authorization** | Bearer token, Basic credential | Không log raw; có thể ghi mã cơ chế auth nếu cần |
| **Cookie/Set-Cookie** | Session ID, refresh token | Không log raw |
| **API key header** | `X-Api-Key` và biến thể | Không log raw; kiểm soát mọi tên header có secret |
| **URL query** | `?email=...&token=...` | Log route template và approved query metadata, không query string |
| **Path segment** | `/users/learner@example.test` | Log route template `/users/{userRef}` |
| **Request body** | Profile, payment, identity, prompt | Không serialize raw; field allowlist nếu thật cần |
| **Response body** | PII, token, restricted results | Không dump raw response chỉ vì request lỗi |
| **Multipart upload** | Ảnh, PDF, tên file | Log content type/size đã duyệt, không file bytes/filename nhạy cảm |
| **Proxy forwarding headers** | IP, chain, host | Chỉ dùng/ghi sau khi xác minh trusted proxy và purpose |
| **Trace headers** | Trace context/baggage | Không gắn user email/token vào baggage |
| **Error response** | Input echo, validation messages | Không trả/log lại raw rejected value |
| **Content-Disposition** | Filename | Không in tên file nếu chứa định danh |

### Anti-pattern

```text
GET /search?email=learner@example.test&access_token=FAKE_NOT_REAL
Authorization: Bearer FAKE_NOT_REAL
Cookie: session=FAKE_SESSION_VALUE
```

### Phiên bản tối thiểu hơn

```json
{
  "event": "http_request_finished",
  "method": "GET",
  "route": "/search",
  "statusClass": "4xx",
  "durationMs": 43,
  "correlationId": "CORR-EXAMPLE-107"
}
```

Nếu cần log IP phục vụ security abuse detection, phải xác định chính xác purpose, policy, quyền, thời hạn, độ chi tiết và rủi ro liên kết. Không tự log mọi IP ở mọi endpoint chỉ vì tiện phân tích.

### HTTP access log của reverse proxy và CDN

Ứng dụng đã redact nhưng web server/proxy/CDN có thể ghi **raw path, URL query, headers, response status, client IP**. Cần kiểm tra ở **mọi tầng nhận request**, kể cả gateway, ingress, service mesh, WAF và collector. Chỉ sửa một Spring Boot filter không đảm bảo nginx/proxy hoặc SaaS CDN đã ngừng lưu query string.

## 15. SQL, ORM và bind parameter logging

Trong SQL, câu query có placeholder thường ít lộ giá trị hơn câu có literal, nhưng **bind parameter logging** có thể ghi toàn bộ thông tin gốc.

Ví dụ nguy cơ:

```sql
-- Mẫu SQL dùng bind parameter; tốt cho chống injection.
SELECT case_id, status
FROM support_cases
WHERE tenant_id = :tenant_id
  AND customer_email = :email;
```

Nếu ORM tracing ghi:

```text
bind parameter [email] = learner@example.test
```

thì email vẫn bị lưu trong log. Bên cạnh đó, comment/query tag chứa customer ID, error message từ DB, stack trace và query plan cũng có thể tiết lộ thông tin.

### Biện pháp

- Không bật SQL parameter binding trace rộng trong production có dữ liệu nhạy cảm.
- Dùng query parameterization cho an toàn SQL, nhưng **đừng coi bind parameter là redaction**.
- Log query fingerprint/operation name, query duration, row-count bucket khi cần.
- Không log raw result rows hoặc JPA entity snapshots.
- Không dùng các field nhạy cảm như email, số định danh làm query tag/span name.
- Kiểm thử thay đổi logging level và driver/ORM version; behavior có thể khác.
- Hạn chế quyền tới debug logs và đặt thời hạn ngắn có căn cứ.
- Với sự cố cần dữ liệu nguyên văn, dùng workflow bảo mật riêng, không mở raw logging cho toàn tenant.

### Database audit khác application SQL debug

Database audit có thể có yêu cầu riêng để điều tra hành vi truy cập. Nếu cần lưu statement metadata, actor, asset/action, decision, timestamp hoặc object refs, cần cân bằng giữa chứng cứ và privacy. Không tự bật full parameter capture vì cần audit.

## 16. Exceptions, stack traces và framework-generated logs

Một đường rò phổ biến là thư viện tạo exception kèm **request URL, filename, SQL parameters, HTTP response body hoặc raw field**. Developer không trực tiếp log bí mật nhưng gọi `logger.error("failed", ex)` và runtime ghi toàn bộ message/cause.

### Những nguồn cần xem xét

1. `Exception.getMessage()` và nested cause.
2. `toString()` của request, entity hoặc DTO.
3. Validation error chứa `rejectedValue`.
4. HTTP client error kèm response body.
5. Database constraint violation chứa giá trị key.
6. Parser error kèm đoạn input bị lỗi.
7. File path hoặc object key có tên người dùng.
8. Stack frames, suppressed exceptions, async context.
9. Logging plugin/instrumentation tự gắn thêm attributes.
10. Error response trả ngược tới client rồi được access log lưu lại.

### Safe error taxonomy

```yaml
error_event_contract:
  event: api_operation_failed
  allowed:
    - service
    - operation_code
    - error_category
    - reason_code
    - status_class
    - trace_ref
  reason_code_examples:
    - VALIDATION_FAILED
    - ACCESS_DENIED
    - DEPENDENCY_TIMEOUT
    - STORAGE_UNAVAILABLE
  forbidden:
    - exception_message_untrusted
    - raw_request_body
    - rejected_value
    - raw_sql_parameters
    - authorization_header
```

Một số stack trace không chứa raw dữ liệu và có ích cho chẩn đoán; cần **đánh giá theo nguồn exception và đường xuất**. Không hứa một filter formatter sẽ xử lý mọi cause và structured attribute. Có thể phân vùng log lỗi kỹ thuật an toàn theo contract, còn chứng cứ có raw dữ liệu (nếu thật sự cần) ở vùng hạn chế có approval và retention riêng.

## 17. MDC, trace context và OpenTelemetry

**MDC (Mapped Diagnostic Context)** hoặc các context tương tự thường tự đưa field vào mỗi dòng log. Nếu chứa `userEmail`, `rawJwt` hoặc `customerName`, hàng nghìn log từ một request có thể sao chép giá trị đó dù từng câu logger chỉ ghi “done”.

### Nguyên tắc context

- Chỉ đưa **trace ID, correlation ref, service, environment, operation code** cần thiết.
- Không đưa token, password, session cookie, raw URL hoặc full user profile.
- Nếu cần `actorRef`/`tenantRef`, kiểm tra purpose, phân quyền và rủi ro liên kết.
- Xóa MDC/context đúng lifecycle để tránh **rò context giữa request/thread** hoặc async task.
- Test framework instrumentation tự thêm gì vào context.

### OpenTelemetry và distributed tracing

Một hệ observability có thể ghi:

- Span name.
- Span attributes, events và status description.
- Links, baggage và resource attributes.
- HTTP request/response metadata và network information.
- SQL statement, DB operation và bind values tùy instrumentation/config.
- Exception events và stack traces.
- Exemplars liên kết metrics tới trace.

**Redaction ở logger của ứng dụng không tự áp dụng cho trace exporter, metrics exporter hoặc APM agent.** Cần chính sách tại **instrumentation, SDK processor, exporter và collector**, phù hợp với pipeline được triển khai.

```mermaid
flowchart LR
  APP["Ứng dụng"] --> L["App structured logs"]
  APP --> T["Tracing spans/events/baggage"]
  APP --> M["Metrics labels/exemplars"]
  L --> LP["Log allowlist / redaction"]
  T --> TP["Trace attribute controls"]
  M --> MP["Metric label controls"]
  LP --> COL["Collector + schema/scope checks"]
  TP --> COL
  MP --> COL
  COL --> APM["APM/SIEM/backend theo quyền, retention"]
```

### Baggage rất dễ phát tán ngoài phạm vi

Trace baggage có thể được truyền qua HTTP headers sang các service khác. Không đưa email, token, tên khách hàng hoặc dữ liệu nhạy cảm vào baggage rồi giả định chỉ dùng nội bộ. Một trường context được chia sẻ qua nhiều boundary có thể trở thành **data transfer** không được duyệt.

## 18. Metrics labels và high-cardinality identifiers

Metrics được xem là dữ liệu tổng hợp, nhưng label/attribute có thể chứa thông tin cá nhân hoặc secret:

```text
BAD: http_requests_total{user_email="learner@example.test"}
BAD: job_errors_total{document_number="FAKE-ID-123"}
BAD: api_latency_ms{access_token="FAKE_TOKEN"}
```

Ngoài privacy, labels có cardinality cao gây tăng bộ nhớ/lưu trữ/chi phí và có thể làm hệ giám sát không ổn định.

Thay bằng những chiều được duyệt:

```text
http_requests_total{route="/cases/{id}",status_class="4xx"}
job_errors_total{operation="ocr_verify",reason="DEPENDENCY_TIMEOUT"}
api_latency_ms{service="support-api",operation="read_status"}
```

Nếu cần điều tra theo actor, dùng **audit/trace metadata** có quyền và retention riêng thay vì đưa định danh vào metrics labels công khai cho toàn nhóm vận hành.

## 19. Log injection, encoding và nested payload

Redaction còn cần xử lý **cách dữ liệu được biểu diễn**, không chỉ nội dung nguyên văn.

### Vấn đề điển hình

- **Multiline:** attacker đưa ký tự xuống dòng vào user agent/field, tạo log giả.
- **Escaping/encoding:** percent-encoded, base64, JSON escapes hoặc HTML entities làm mẫu regex không khớp.
- **Unicode normalization:** ký tự tương đồng hoặc độ dài khác gây bỏ sót.
- **Nested JSON/XML:** field nhạy cảm nằm sâu trong object, array, map.
- **Binary/attachments:** decoder hoặc error handler chuyển bytes thành chuỗi.
- **Truncation:** chuỗi bị cắt nửa khiến rule không nhận dạng được, hoặc vẫn lộ phần đủ nhạy cảm.
- **Field aliases:** `auth`, `authorization`, `tokenValue`, `x-api-key`, `credential` có thể cùng ý nghĩa.
- **Vendor-specific messages:** SDK có format khác nhau, không được tự coi là sanitized.
- **Log forging:** field tự do cố tạo dòng giả có level `INFO` hoặc metadata sai.

### Không giải quyết bằng “decode mọi thứ rồi regex”

Giải mã mọi input vô điều kiện có thể tốn tài nguyên, gây ambiguity, phá dữ liệu hoặc tạo lỗ hổng mới. **Thiết kế allowlist tại nguồn** giảm rủi ro rõ nhất. Redaction ở collector là lớp phụ, phải có giới hạn kích thước, timeouts, type/schema handling và không dump rejected payload.

### Output encoding

Nếu log chứa văn bản tự do được phép ghi, phải **escape/control characters và giới hạn độ dài** theo định dạng sink để không tạo các dòng giả hoặc JSON sai. Nhưng output encoding **không tự loại PII/secret**; đó là hai kiểm soát khác nhau.

## 20. OCR, tài liệu và các file nằm trong log

Trong pipeline nhận file, log có thể chứa dữ liệu mà các rule PII đơn giản không phát hiện:

- Filename như `customer-name-identity.pdf`.
- Full path hoặc object key có ID.
- Document OCR text được ghi khi parser lỗi.
- Thumbnail/base64 trong exception context.
- Metadata của PDF: author, annotation, embedded file, revision.
- EXIF của ảnh, QR code, thông tin vị trí.
- Phần đầu file/byte dump được gửi vào bug report.
- Hash của nội dung tài liệu có thể giúp so sánh bản copy hoặc nhận diện file.
- Trích đoạn “50 ký tự đầu của OCR” vẫn có thể chứa số định danh.

### Hướng thiết kế

```json
{
  "event": "ocr_parse_failed",
  "jobRef": "JOB-EXAMPLE-208",
  "fileType": "application/pdf",
  "pageCountBucket": "1-5",
  "reasonCode": "UNSUPPORTED_DOCUMENT_LAYOUT",
  "providerRef": "APPROVED-OCR-PROVIDER"
}
```

Đừng gửi raw pages, ảnh, filename có PII hoặc OCR text vào log chỉ để debug. Nếu cần kiểm tra tài liệu cụ thể, truy cập **source hoặc restricted evidence** qua workflow đúng quyền và thời hạn, thay vì tự giữ bản ở log collector.

## 21. AI/LLM/RAG: prompt và tool payload cũng là dữ liệu log

Một ứng dụng AI có thể bật trace ghi:

- System/developer/user prompt.
- Các đoạn RAG được retrieval.
- Tool input/output, function arguments.
- Model response, chain/tool execution metadata.
- File/image/audio attachment.
- Token usage/cost/latency.
- Prompt cache hoặc evaluation samples.
- Lỗi provider trả về request body.

**Không coi việc “model dùng xong” là cho phép lưu input/output vào observability.** Prompt có thể chứa tài liệu nhận dạng, thông tin khách hàng, bí mật ứng dụng hoặc nội dung người thứ ba.

### Event an toàn hơn

```json
{
  "event": "ai_tool_invocation",
  "toolCode": "READ_CASE_STATUS",
  "resultCode": "SUCCESS",
  "sourceRef": "CASE-EXAMPLE-104",
  "policyDecision": "ALLOW",
  "modelProviderRef": "APPROVED-PROVIDER",
  "durationMs": 310,
  "inputTokenCount": 45,
  "outputTokenCount": 18
}
```

Ngay cả `sourceRef` và token counts có thể có khả năng suy luận trong một số ngữ cảnh, nên cần phân quyền và retention phù hợp.

### Nguyên tắc cho AI logging

1. Giảm dữ liệu **trước prompt**: retrieval có ACL/tenant/purpose; chỉ chunk/field cần.
2. Không dump prompt, chunk, embedding hoặc full tool result mặc định.
3. Đánh giá **provider logging, retention, training/eval** như mục đích và bên nhận riêng.
4. Chặn raw input xuất hiện trong error handling của SDK/client.
5. Dùng event code, tool code, model/provider reference và thông số vận hành tối thiểu.
6. Bảo vệ trace của agent và tool bằng authz như API; model không tự có quyền vượt user.
7. Rà log copy trong experiment/evaluation dataset, dashboard và vendor support.
8. Khi nguồn bị xóa hoặc nâng nhãn, không chỉ reindex RAG mà còn rà trace/log copy theo lineage và retention.

### Lỗi lặp thường gặp

Để điều tra hallucination, developer bật `log.debug("prompt={}, response={}", prompt, response)` trong production. Điều này có thể **tạo data lake nhạy cảm ngoài chủ ý**. Tốt hơn dùng synthetic replay hoặc truy cập có approval vào nguồn/traces hạn chế đúng purpose.

## 22. Third-party SDK, SaaS và telemetry export

Một số log phát sinh từ thư viện/framework không thuộc câu lệnh logger do ứng dụng viết:

- HTTP client và SDK cloud.
- ORM/driver, connection pool.
- Security/authentication middleware.
- Distributed tracing/APM agent.
- Crash reporter, performance profiler, session replay.
- Proxy/CDN/WAF, ingress, service mesh.
- Queue/CDC connectors và integration frameworks.
- AI provider clients, tool orchestration.
- Database/query audit layer.

### Checklist kiểm soát

1. Component nào tự capture request/body/header/parameters?
2. Cấu hình debug/trace mặc định và theo môi trường?
3. Log được gửi tới sink, vùng hoặc vendor nào?
4. Collector/exporter có metadata về tenant/actor/purpose không?
5. Log có bị sample và lưu raw khi lỗi tần suất thấp không?
6. Thay version/config làm thay đổi các field tự động không?
7. Vendor có subprocessors, hỗ trợ truy cập, retention và quyền xuất không?
8. Có thể tắt capture giá trị gốc và chỉ giữ metadata không?
9. Khi phát hiện raw dữ liệu đã rò, có quy trình xử lý bản sao và báo cáo không?

**Không giả định một cấu hình “disable body logging” kiểm soát mọi library**. Cần integration test **bản log/traces/metrics thực nhận ở sink**, không chỉ đọc source code ứng dụng.

### Processor/observability vendor cũng là bên nhận

Log collector hoặc APM SaaS có thể là processor với quyền vận hành riêng, khu vực xử lý, retention, backup và quyền truy cập support. Chia sẻ log ra vendor cần **recipient review, contract và data minimization** như các luồng dữ liệu khác.

## 23. Log retention, storage và kiểm soát truy cập

Ngay cả log đã không có raw secret vẫn có thể chứa identifier liên kết, IP, source refs, event timing, hành động và dấu vết hoạt động cá nhân.

Một retention schedule nên chia theo purpose:

| Loại log | Nhu cầu có thể có | Quy tắc quan trọng |
| --- | --- | --- |
| Debug ephemeral | Điều tra lỗi kỹ thuật ngắn hạn | Tránh raw, TTL phù hợp, quyền hẹp |
| Application operations | Sức khỏe service, latency, error | Event code và metrics tối thiểu |
| Access logs | Security/access diagnosis | IP/actor/path được xét riêng |
| Security audit | Truy vết quyết định và hoạt động quan trọng | Integrity, need-to-know, retention có căn cứ |
| Data sharing audit | Ai gửi gì cho ai theo contract | Metadata, không bản raw đã chia sẻ |
| Deletion audit | Bằng chứng xóa theo scope | Asset/policy/outcome, không giá trị vừa xóa |
| AI/ML observability | Latency/tokens/tool outcomes | Không default lưu prompt, response, chunks |
| Incident evidence | Điều tra sự cố có căn cứ | Approval, scope, retention và exception review |

Không có số ngày cố định đúng cho mọi loại log. **Retention phải theo mục đích, nghĩa vụ, mức rủi ro và bản sao thực tế**, không chọn lâu nhất vì chi phí lưu trữ thấp.

### Phân vùng quyền

- Role vận hành thông thường không tự được xem raw identity hoặc payload.
- Audit có quyền và chế độ bảo vệ tính toàn vẹn riêng.
- Export log sang CSV/ticket/email cần **action và recipient approval**.
- Search query ở log backend có thể làm lộ thông tin qua filter/count; cần quyền và giám sát.
- Dashboards/alerts phải có field selection; không đính kèm raw event vào notification.
- Backup và restore của log collector phải tôn trọng deletion/ACL/retention hiện hành.

### Redaction tại giao diện không đủ

Nếu viewer che email nhưng backend vẫn lưu raw, một API export hoặc tài khoản admin có thể lấy dữ liệu chưa che. Mục tiêu là **không ingest raw** và áp schema/filter trước storage khi có thể, không chỉ dùng UI role masking.

## 24. Một lỗi log redaction được phát hiện sau khi đã lưu: xử lý thế nào?

Giả sử audit phát hiện access token hoặc raw OCR text đã được ghi vào log collector trong một khoảng thời gian.

### Quy trình tham khảo

1. **Xác định phạm vi:** service, logger, field, thời điểm, sink, search index, alerts, export, collector và backup nào?
2. **Ngăn ghi thêm:** sửa producer/SDK/collector và kiểm chứng trên synthetic canary.
3. **Hạn chế truy cập:** thu hẹp quyền log/search/export và đường vendor access trong phạm vi sự cố.
4. **Phân loại dữ liệu lộ:** secret đang hoạt động, PII, dữ liệu tài liệu, ID liên kết, tài sản của tenant nào?
5. **Với credential:** đánh giá thu hồi/rotate token, API key hoặc session khi phù hợp; redaction sau sự kiện không làm secret cũ an toàn trở lại.
6. **Xử lý bản ghi đã lưu:** áp chức năng purge/reindex/retention của backend theo quy trình có thẩm quyền, không sửa/xóa audit bất hợp lệ.
7. **Rà copy:** alert/email, CSV export, dashboard cache, archive, replica, backup, processor/SaaS.
8. **Xác minh scope:** đâu đã purge, đâu pending hoặc chỉ có thể giữ hạn chế đến hết vòng quay backup?
9. **Phối hợp security/privacy/legal khi cần:** đánh giá nghĩa vụ xử lý và thông báo theo phạm vi thực tế.
10. **Cập nhật kiểm thử và policy:** nguồn rò, schema, SDK config, sample data, controls, review và monitoring.

### Không “sửa im lặng” log chứng cứ

Một số audit/security logs cần bảo vệ tính toàn vẹn vì mục đích đối soát và điều tra. Khi phát hiện raw dữ liệu, có thể cần **quy trình cách ly/hạn chế và quyết định xử lý có căn cứ**, không xóa âm thầm rồi tuyên bố chưa từng có sự cố. Log redaction và audit integrity phải được thiết kế cùng nhau.

### Không hứa xóa mọi bản sao khi mới xóa index

Xóa document khỏi search index có thể không xóa ngay segment vật lý, backup, archive, replica hoặc bản CSV đã tải. Cần phân biệt **delete requested, index inaccessible, primary purge verified, downstream pending, completed with scope**.

## 25. Kiểm thử log redaction trên nhiều đường xuất

Bài kiểm thử cần có **dữ liệu tổng hợp/canary**, test logging config thực tế, cả đường lỗi và đường ẩn.

### Ma trận test

| Kịch bản | Kỳ vọng |
| --- | --- |
| Login success/failure với password canary giả | Không có password/token/cookie trong bất kỳ sink nào |
| Auth middleware tự log `Authorization` | Giá trị bị loại từ nguồn hoặc chặn trước ingest |
| Response có refresh token giả | Không xuất hiện trong response body logs |
| URL query chứa email/token canary | Chỉ route template/approved metadata |
| Filename có tên/số định danh giả | Không log raw filename/path |
| Spring Boot `log.info("{}", request)` ở code path mới | Static review/test phát hiện, không phát hành |
| JPA/ORM bind logging bật ở test | SQL parameters nhạy cảm không xuất trong sink |
| Exception message chứa canary | Safe error taxonomy chặn nội dung raw |
| Nested cause/suppressed exception chứa raw value | Test full stack trace/formatter phát hiện |
| Validation rejectedValue chứa canary | Không ghi rejectedValue vào error log |
| MDC có email canary | Context allowlist loại trường đó |
| MDC không được clear giữa request | Test async/thread reuse phát hiện leakage |
| OTel span attribute có raw URL/query | Attribute processor/instrumentation kiểm soát |
| OTel baggage chứa session canary | Không chuyển secret qua service boundary |
| Metrics labels chứa email | Contract/cardinality test phát hiện |
| HTTP gateway access log ghi query | Gateway config/integration test chặn |
| Collector drop raw field nhưng log lỗi lại dump payload | Không dump rejected data, chỉ metadata |
| Unknown JSON nested field tên mới | Schema reject hoặc strip theo policy |
| Structured log có mảng object nested | Không tự serialize inner raw PII |
| User input chứa newline/ANSI control | Output escaping chống log forging |
| Base64/URL-encoded canary | Kiểm tra đường capture được hỗ trợ; không coi regex toàn chuỗi là đủ |
| PDF/OCR parser lỗi tạo raw snippet | Không ghi snippet/content |
| RAG trace ghi full chunk hoặc prompt | Không gửi tới APM/log collector mặc định |
| AI tool output chứa personal data | Chỉ metadata được duyệt xuất hiện |
| Debug level đổi trong production-like test | Không tạo raw logs qua library |
| Webhook retry/DLQ lưu body raw | Không tạo kho log ngoài contract/TTL |
| Collector có hai exporter | Cả hai sink đều được kiểm và không bỏ lọt |
| Export/dashboard notification đính kèm log raw | Recipient/action review và field limits |
| Source asset bị nâng nhãn | Log contract và quyền/retention được đánh giá lại |
| Dữ liệu quá hạn trong log primary | Lifecycle áp dụng theo policy |
| Backup restore đưa lại bản log chứa raw canary | Reconcile/quarantine trước phục vụ |
| Processor vendor vẫn lưu raw logs | Có trạng thái review/reconciliation, không báo hoàn tất |
| Log message có hash email ổn định | Được xem xét như linkable identifier, không tự anonymous |
| Giá trị có cùng pattern nhưng là synthetic data | Kiểm tra false positive; không mở allowlist quá rộng |

### Test theo 4 boundary

1. **Application boundary:** event object không chứa field ngoài allowlist trước serialization.
2. **Telemetry boundary:** formatter/appender/OTel SDK và stdout/file không có dữ liệu canary.
3. **Collector boundary:** parsing, schemas, retry/dead-letter và mọi exporter.
4. **Storage/view boundary:** index, search, dashboard, alert, export, backup với quyền/retention thực tế.

**Test chỉ kiểm hàm `redact()` chưa đủ** nếu framework, ORM hay SDK ghi raw giá trị qua đường khác. Phải đưa canary qua **luồng end-to-end** trong môi trường an toàn.

## 26. Hướng xây test canary tổng hợp

Dùng chuỗi test **không phải credential thật và không thuộc dữ liệu người thật**, đủ đặc trưng để phát hiện sự hiện diện ở nhiều định dạng.

Ví dụ:

```json
{
  "email": "canary-user@example.test",
  "password": "FAKE_PASSWORD_CANARY_7X9",
  "session": "FAKE_SESSION_CANARY_7X9",
  "documentText": "SYNTHETIC_IDENTITY_CANARY_7X9",
  "caseRef": "CASE-TEST-007"
}
```

Sau khi thực hiện request, bộ kiểm tra tìm canary trong các log sink hoặc capture test, **không tìm trong log production có dữ liệu thật**.

### Pseudocode assertions

```text
GIVEN request chứa synthetic password, session, documentText
WHEN API thực hiện cả success và exception flow
THEN application log, gateway log, tracing exporter,
     collector, alerts và export fixtures
     không chứa bất kỳ raw canary nào

GIVEN safe logging contract chỉ cho
      {event, outcome, reasonCode, durationMs}
WHEN producer thêm nested requestPayload
THEN schema validation fails hoặc field bị loại theo policy
 AND rejected payload không bị ghi vào error log

GIVEN data source được phân loại RESTRICTED
WHEN người dùng chỉ có read_status gọi chức năng debug
THEN không phát raw source vào log
 AND không tạo đường bypass qua admin/worker

GIVEN log đã xuất sang vendor trước khi bị phát hiện raw value
WHEN source được sửa và xử lý theo retention
THEN vendor copy vẫn được đánh dấu PENDING nếu chưa xác minh
 AND báo cáo không tuyên bố ALL_COPIES_DELETED
```

### Tránh kết luận “không thấy canary là an toàn tuyệt đối”

Canary test chỉ chứng minh **những đường và định dạng đã kiểm**, không bảo đảm mọi payload chưa từng gặp sẽ bị chặn. Cần thêm schema-first architecture, static checks, dynamic tests, reviews, mẫu lỗi mới, fuzzing phù hợp và theo dõi schema/config drift.

## 27. Performance và độ tin cậy của redaction

Log redaction có thể tác động latency, CPU và bộ nhớ khi khối lượng event cao.

### Rủi ro kỹ thuật

- Regex phức tạp hoặc pattern dễ có worst-case runtime có thể gây **ReDoS** khi gặp input do user kiểm soát.
- Parse lại JSON/XML lớn chỉ để che log có thể tốn hơn việc **không tạo log raw**.
- Async appender có buffering; dữ liệu nhạy cảm có thể nằm trong memory/buffer trước khi filter.
- Chặn toàn bộ logging khi collector lỗi có thể ảnh hưởng vận hành; fail behavior cần design theo threat model.
- Một filter throw exception có thể làm logger fallback và dump event gốc.
- Nếu log bị redact hết, đội vận hành có thể tự bật raw logging để debug, tạo vòng lặp rủi ro.

### Cân bằng đúng

- Log metadata và mã lỗi ngay từ đầu.
- Sử dụng enum/code thay user-controlled message.
- Giới hạn event size và length tại source.
- Kiểm thử throughput, error handling và circuit-breaking mà không log raw.
- Thiết kế đường **restricted evidence** có phê duyệt khi thật sự cần phân tích nội dung.
- Đánh giá false positive/false negative và ảnh hưởng nghiệp vụ.
- Không dùng sampling làm lý do bỏ redaction: sự kiện ít xuất hiện vẫn có thể chứa secret.

**Hiệu năng tốt nhất không phải regex chạy nhanh nhất mà là không serialize dữ liệu không cần ngay từ đầu.**

## 28. Triển khai migration từ raw logs sang contract tối thiểu

Một hệ thống đang chạy có thể có hàng trăm logger, middleware và dashboard. Tránh chuyển tất cả log sang “[REDACTED]” mà không rà tác vụ chẩn đoán hợp lệ.

### Quy trình từng bước

1. **Inventory:** xác định application, proxy, ORM, tracing, SDK, collectors, SIEM, dashboards, exports, processors.
2. **Data map:** tìm asset/field bị ghi log, nhãn và các đích chứa bản sao.
3. **Purpose review:** nhóm nào cần log loại nào, để điều tra gì, retention và quyền ra sao?
4. **Risk prioritize:** secrets, identity, raw body, payment/credential, cross-tenant, AI prompts.
5. **Design event schema:** allowlist theo activity, owner, reason codes và correlation refs.
6. **Change producer:** bỏ object dumps, bỏ headers/body, sửa exceptions và SDK captures.
7. **Add guardrails:** formatter/collector allowlist, DLP phù hợp, sink permission và retention.
8. **Test with synthetic canaries:** success/error paths, debug levels, library configs, log/traces/metrics.
9. **Version rollout:** hỗ trợ dashboard/alert dùng field cũ bằng safe aliases nếu hợp lệ.
10. **Disable legacy raw paths:** từ logback/driver đến ingress, proxies, integrations.
11. **Handle historical copies:** dữ liệu raw cũ ở SIEM, CSV, alerts, backup và vendor theo policy/incident workflow.
12. **Review continuously:** schema, service changes, new provider, exception format, classification và retention.

### Sơ đồ migration

```mermaid
flowchart LR
  INV["Inventory logs/sinks và phân loại"] --> CON["Event contracts theo purpose"]
  CON --> SRC["Thay producer thành safe structured events"]
  SRC --> GUARD["Guard tại app, telemetry và collector"]
  GUARD --> TEST["Canary tests + schema + integration"]
  TEST --> ROLL["Rollout/observability compatibility"]
  ROLL --> OLD["Tắt raw logging paths"]
  OLD --> COPY["Đối soát log lịch sử, backup, vendors"]
  COPY --> MON["Metrics, review và kiểm tra drift"]
```

**Compatibility** phải được quản lý rõ: dashboard cũ có thể phụ thuộc `request.path`, `user_email` hoặc `raw_exception`. Thay bằng `route_template`, `error_code` và reference có kiểm soát khi đủ, không duy trì raw field vô thời hạn chỉ vì biểu đồ đang dùng nó.

## 29. Metrics cho chương trình log redaction

| Metric | Cách hiểu |
| --- | --- |
| `logging_contract_coverage` | Số event types/producer có contract và owner |
| `raw_secret_logging_attempts` | Đường cố ghi giá trị dạng credential |
| `sensitive_field_schema_violations` | Field ngoài allowlist ở logger/collector |
| `untrusted_exception_message_events` | Đường exception chưa được kiểm soát |
| `http_query_raw_capture_findings` | Proxy/gateway ghi query string nhạy cảm |
| `orm_bind_value_capture_findings` | Driver/ORM ghi parameters ngoài policy |
| `mdc_sensitive_context_findings` | Context có PII/secret |
| `trace_baggage_policy_violations` | Baggage/span attributes nhạy cảm |
| `metric_high_cardinality_sensitive_labels` | Labels chứa linkable IDs/PII |
| `ai_prompt_trace_exposure_findings` | Tracing AI còn prompt/chunk ngoài contract |
| `collector_unknown_field_rejections` | Dấu hiệu schema drift |
| `raw_log_copy_reconciliation_pending` | Các bản log cũ/vender chưa được xử lý |
| `log_expiry_backlog` | Log quá hạn retention |
| `safe_diagnostic_success_rate` | Đội vận hành còn xử lý sự cố bằng metadata được duyệt không? |
| `false_positive_redaction_reports` | Filter che sai hoặc ảnh hưởng nghiệp vụ |
| `restore_reintroduced_sensitive_logs` | Restore tái xuất bản raw log |

Không thu thêm raw dữ liệu để đo những metric này. Dùng **counter, event ID, schema version, field category, policy decision và outcome**. Một chỉ số “số lần redaction” có thể phản ánh nguồn log còn tệ, không phải hệ thống đã privacy-safe.

## 30. Những lỗi thiết kế thường gặp

1. **Log toàn bộ request rồi mới regex ở SIEM**; raw đã nằm ở stdout và agent buffer.
2. **Chỉ giấu field ở viewer**, backend/search/export vẫn lưu raw.
3. **Dùng regex duy nhất cho mọi loại dữ liệu**, bỏ sót nested, encoded, JSON, stack traces.
4. **Log password dạng last4**, để lộ một phần không cần và tạo tiền lệ không an toàn.
5. **Hash email rồi gọi anonymous**, vẫn có dictionary/linkability.
6. **Log raw access token khi auth lỗi**, tạo secret leak trong luồng dễ bị tấn công.
7. **Log mọi request/response body để debug**, kể cả file và AI prompts.
8. **Log URL có query parameter token/email**, quên access logs ở proxy/CDN.
9. **MDC chứa user email hoặc raw JWT**, khiến mọi log cùng request bị nhiễm.
10. **Bật ORM bind parameter tracing trong production** có dữ liệu thật.
11. **Ghi `exception.getMessage()` không kiểm soát**, library echo raw input.
12. **Validator reject và log nguyên rejected payload**, vô hiệu hóa redaction.
13. **Tin `@JsonIgnore` luôn áp cho `toString()`/logger**, không kiểm thử.
14. **Một appender có filter, appender khác thì không**, tạo đường rò.
15. **Quên OpenTelemetry span/baggage**, dù application log đã sạch.
16. **Đưa email/user ID vào metrics labels**, vừa lộ dữ liệu vừa tăng cardinality.
17. **Tin JSON structured log tự an toàn**, nhưng có field `payload` mang toàn object.
18. **Ghi raw SQL result/exception/query plan**, mở lộ dữ liệu nhạy cảm.
19. **Ghi OCR text hoặc filename có PII khi parser lỗi**, biến log thành bản sao tài liệu.
20. **Lưu prompt/chunk/model output không hạn**, không có purpose/provider review.
21. **Không xét SDK/agent logging**, mặc dù code ứng dụng không log raw.
22. **Chỉ kiểm success path**, bỏ qua timeout, retry, exception, DLQ và crash.
23. **Bật debug mode tạm mà không có thời hạn**, rồi quên tắt.
24. **Dùng production secret trong test regex**, tạo bản sao mới trong CI logs.
25. **Xóa nguồn database nhưng không xử lý raw log cũ**, hiểu sai data deletion.
26. **Coi encryption at rest là redaction**, bên có khóa vẫn thấy nguyên văn.
27. **Không phân biệt audit với operational logs**, khiến audit chứa raw payload.
28. **Cho phép export log tự do**, phá need-to-know của người dùng dữ liệu.
29. **Mã hóa secret rồi ghi vào logger**, ciphertext có thể được giải mã hoặc liên kết và giữ sai purpose.
30. **Không version logging contract**, schema đổi tự thêm trường ngoài kiểm soát.
31. **Không xử lý dữ liệu phi cấu trúc**, free-text vẫn mang tên/định danh.
32. **Không có kế hoạch historical purge/copy review**, báo thành công chỉ vì code mới đã sạch.
33. **Regex có thể ReDoS**, attacker tạo log message dài gây nghẽn ứng dụng.
34. **Lỗi filter làm fallback log raw**, không fail-safe khi sanitizer gặp lỗi.
35. **Một quyền admin đọc mọi log** mà không xét classification/tenant/purpose.
36. **Ghi correlation ID có PII rõ ràng**, một label “metadata” không tự an toàn.
37. **Không áp retention riêng cho log**, giữ mãi dù operational purpose đã kết thúc.
38. **Thông báo/cảnh báo đính kèm log raw**, tạo thêm điểm nhận email/chat.
39. **Không xem vendor observability là processor**, bỏ qua region/backup/subprocessor.
40. **Hứa xóa mọi bản sao sau khi xóa một index**, không đối soát backup và exporter.

## 31. Bài thực hành tổng hợp: Log redaction cho nền tảng hỗ trợ và xác minh

Một nền tảng hỗ trợ người dùng, đơn hàng và xác minh tài khoản có những tài sản:

- **A — `customer_profile`:** email, số điện thoại, địa chỉ và user ID.
- **B — `support_cases`:** nội dung ticket, tenant, trạng thái và người được phân công.
- **C — `identity_document`:** ảnh/scan giấy tờ trong một workflow xác minh đặc biệt.
- **D — `identity_ocr_text`:** văn bản trích xuất từ C, có thể chứa thông tin định danh.
- **E — `verification_status`:** trạng thái nghiệp vụ đã được duyệt.
- **F — `auth_credentials`:** session, password hash, refresh token, API key.
- **G — `rag_chunks`:** đoạn từ B/D, có source ACL và classification.
- **H — `support_export`:** CSV/PDF được gửi cho đối tác theo hợp đồng.
- **I — `observability`:** application logs, proxy logs, SQL traces, metrics, APM và crash reports.
- **J — `backups_processors`:** snapshot, log archive và vendor OCR/APM.

Hiện trạng:

1. Controller gọi `log.info("request={}", request)`.
2. Security filter ghi full HTTP headers khi login thất bại.
3. Hibernate/ORM debug ghi bind parameters chứa email.
4. Exception handler ghi `exception.getMessage()` của OCR SDK, đôi khi có raw response.
5. MDC chứa `userEmail` và `sessionToken` để “dễ tìm”.
6. OpenTelemetry đưa `http.target` có query string và full user prompt vào span attributes.
7. Metrics có label `user_id`.
8. APM vendor tự lưu request bodies khi có lỗi.
9. CI tests dùng một số tài khoản production đã sao chép.
10. Audit tìm thấy raw OCR text trong một log index cũ và backup.

### Nhiệm vụ

1. Lập **logging inventory** cho I và J: nguồn, purpose, owner, nhãn, trường hiện ghi, log sink, người nhận, retention và copy lineage.
2. Thiết kế **logging contract** riêng cho login attempt, OCR failure, read case status, export và AI tool call.
3. Xác định những dữ liệu phải **không log**, những field cần masked/ref và những metadata có thể dùng để chẩn đoán.
4. Viết Java/SLF4J logging code an toàn cho OCR timeout mà không serialize request/entity/exception message.
5. Viết chính sách JSON Schema/YAML cho một event và giải thích `additionalProperties: false` khi nào có tác dụng.
6. Thiết kế kiểm soát **HTTP/proxy, SQL/ORM, MDC, OTel span/baggage, metric labels và APM SDK**.
7. Xây dựng một bộ canary data tổng hợp, kiểm tra đồng thời stdout, collector, traces, metrics, alert và exported logs.
8. Đưa ra ít nhất ba test dương, sáu test âm, hai test về data retention/backup và một test về processor/vendor.
9. Lập incident workflow cho log cũ chứa D và F: ngừng phát tán, quyền, rotate/revoke secret khi phù hợp, đối soát bản copy, xử lý lưu trữ có chứng cứ.
10. Đề xuất migration an toàn cho dashboards cần field `userEmail` nhưng không thể giữ raw PII vô thời hạn.

### Gợi ý hướng giải

| Bề mặt | Cải tiến | Chú ý |
| --- | --- | --- |
| **Controller** | Chỉ emit safe event/field allowlist | Không log request object hoặc entity |
| **Security filter** | Chỉ event code, outcome, reason | Password/token/cookie không được ghi |
| **SQL/ORM** | Tắt raw bind capture, dùng operation + latency | Parameterization không phải redaction |
| **Exception handler** | Safe reason code, có restricted diagnostic path nếu được duyệt | Message/cause có thể chứa dữ liệu |
| **MDC** | Correlation/trace/operation codes có kiểm soát | Không đưa email/token vào context |
| **OpenTelemetry** | Sanitized span/attrs/baggage; collector policy | App logger sạch không có nghĩa traces sạch |
| **Metrics** | Route/status class/reason code | Không gắn user ID/email vào label |
| **APM/vendor** | Tắt body/prompt capture và test sink thực | Retention, subprocessor và recipient review |
| **CI/test** | Synthetic fixture, fake credentials | Không dùng production identities/keys |
| **Log lịch sử** | Scope/restrict/purge/reconcile theo policy | Không tuyên bố xóa backup chỉ từ index delete |

**Ba test dương:** login failure sinh event code không lộ password; OCR timeout có job ref và reason code; export audit có recipient/contract ref mà không mang CSV contents.

**Sáu test âm:** request serialization đưa D/F vào app log; HTTP header chứa bearer secret; ORM bind log lộ email; nested exception echo OCR text; MDC/OTel baggage có raw session token; metrics label chứa email; APM auto-capture prompt; collector reject lại dump raw payload vào error log.

**Test vòng đời:** source xóa nhưng log index cũ còn raw D; backup restore đưa log cũ vào view mới mà chưa reconcile policy. **Test vendor:** APM processor có raw request trong log riêng, dù application logger đã được sửa, phải ghi trạng thái downstream pending và xử lý theo contract.

### Câu hỏi tự kiểm tra

- Một log chỉ hiển thị `[REDACTED]` trên dashboard có chứng minh raw không tồn tại ở backend không?
- Ghi hash email có tự làm giá trị anonymous không?
- Tắt `log.info("{}", request)` có đủ nếu proxy/ORM/APM vẫn tự ghi raw không?
- Dùng SQL bind parameters có đảm bảo database query values không bị ghi log không?
- MDC chứa token có thể làm nhiều dòng log bị lộ cùng lúc không?
- Một stack trace có chắc không chứa dữ liệu người dùng không?
- Metrics có thể lộ PII qua labels dù không có request body không?
- Redaction thành công hôm nay có tự xử lý bản raw đã nằm trong backup hôm qua không?
- Khi một token thực sự lộ qua log, chỉ thay bằng `[REDACTED]` về sau có đủ không?

**Đáp án:** Các câu 1, 2, 3, 4, 6, 8 và 9 là **không**; câu 5 và 7 là **có**. Cần kiểm tra **nơi dữ liệu được tạo, mọi đường ghi/xuất, quyền và người nhận, retention và bản sao**, không chỉ những gì hiển thị trong một dashboard.

## Ghi nhớ

**Log redaction không chỉ là regex che chuỗi ở giao diện.** Đó là thiết kế kiểm soát thông tin từ lúc tạo event: **không ghi dữ liệu không cần, dùng logging contract với field allowlist và safe error codes, chọn lọc context/attributes, kiểm soát formatter–appender–collector–sink, phân quyền và giới hạn thời hạn lưu**. Các đường dễ bị bỏ sót gồm **HTTP headers và URLs, SQL bind parameters, exceptions, MDC, OpenTelemetry, metrics labels, OCR/AI prompts, webhook retry, crash reporter và SaaS observability**. Dữ liệu trong log vẫn có thể liên kết tới cá nhân dù đã masked/hash; raw dữ liệu đã phát tán cần xử lý riêng qua incident, retention, backup và processor reconciliation. Mục tiêu cuối cùng là **giữ đủ tín hiệu để vận hành và giải trình, nhưng không biến log thành bản sao của các dữ liệu nhạy cảm mà hệ thống đang cố bảo vệ**.
