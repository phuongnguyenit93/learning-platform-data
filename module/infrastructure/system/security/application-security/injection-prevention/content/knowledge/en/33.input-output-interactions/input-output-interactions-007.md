# Không lưu raw data vô hạn — kiểm soát kích thước, thời hạn và cách tái sử dụng dữ liệu chưa tin cậy

> **Chương:** Input và output relationship  
> **Bài học:** Không lưu raw data vô hạn  
> **Phạm vi:** Application Security — Injection Prevention  
> **Trọng tâm:** Dữ liệu thô từ người dùng, API, webhook, log, tệp hoặc hệ thống bên ngoài phải được tiếp nhận, lưu giữ, chuyển tiếp và xóa theo **giới hạn tài nguyên, mục đích, thời hạn và ranh giới tin cậy** rõ ràng; lưu vào database không làm dữ liệu trở nên đáng tin cậy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích “raw data” trong hệ thống API/web và vì sao **không lưu vô hạn** bao gồm cả giới hạn **dung lượng**, **số bản sao** lẫn **thời gian lưu**.
2. Phân biệt dữ liệu thô, dữ liệu đã parse, dữ liệu đã validate, bản ghi nghiệp vụ, dữ liệu đã rút gọn và thông tin audit.
3. Xác định rủi ro **resource exhaustion**, **stored/second-order injection**, **log forging**, rò dữ liệu nhạy cảm, thao túng phân tích và chi phí lưu trữ dài hạn.
4. Thiết kế **size caps, field limits, per-tenant quotas, retention/TTL, cleanup, deletion, legal hold** và quy tắc không lưu secrets không cần thiết.
5. Hiểu vì sao dữ liệu trong DB, cache, object store hoặc audit log **không tự trở thành dữ liệu an toàn để đưa vào HTML, SQL, shell, CSV, template hoặc công cụ AI**.
6. Biết khi nào phải giữ bản raw để xác minh chữ ký/điều tra và cách tách nó khỏi dữ liệu nghiệp vụ hoặc những giao diện hiển thị thông thường.
7. Áp kiến trúc bounded ingestion với streaming, backpressure, atomic state transitions, outbox/queue và dọn dữ liệu có thể kiểm toán.
8. Viết ví dụ minh họa bằng Node.js, Python, SQL và những policy cho log, object storage, webhook hoặc AI prompt.
9. Kiểm thử request vượt quota, concurrent uploads, retention jobs, dữ liệu bị xóa và dữ liệu đã lưu được dùng lại ở những output contexts khác nhau.

## 1. “Không lưu raw data vô hạn” nghĩa là gì?

**Raw data** là dữ liệu còn mang nguyên nội dung do một nguồn cung cấp, chưa hoặc không được chuyển thành biểu diễn nghiệp vụ đã kiểm chứng. Ví dụ:

- Nội dung HTTP request body, query parameters, form fields.
- JSON string, JSON object, XML document, webhook payload.
- Bình luận, Markdown, rich text, tên tệp, đoạn prompt, thông tin tìm kiếm.
- Bản upload, tệp nén, attachment hoặc kết quả trích xuất tài liệu.
- Raw application logs, error stacks, HTTP headers, callback URLs.
- Nội dung phản hồi từ API bên thứ ba, queue messages hoặc AI tool outputs.

“Không lưu vô hạn” không chỉ nói về một cột `TEXT` có giới hạn ký tự. Nó đòi hỏi kiểm soát ít nhất ba chiều:

| Chiều giới hạn | Câu hỏi thiết kế | Ví dụ minh họa |
| --- | --- | --- |
| **Kích thước từng mục** | Mỗi request/value/object được lớn bao nhiêu? | Body JSON ≤ 64 KiB |
| **Tổng khối lượng** | Một user/tenant/service có thể giữ bao nhiêu mục hoặc bytes? | Tối đa 5.000 records/tenant |
| **Thời gian tồn tại** | Bản raw được giữ tới khi nào và vì mục đích gì? | Quarantine payload xóa sau 7 ngày |

Các con số là **ví dụ sản phẩm**, không phải ngưỡng bảo mật phổ quát. Chúng cần được xác định theo phân loại dữ liệu, nghiệp vụ, hợp đồng dịch vụ và ngân sách tài nguyên.

**Nguyên tắc:** Chỉ giữ nội dung thô khi thật sự cần, với **thời hạn và giới hạn đo được**; nếu đủ dùng metadata, dữ liệu đã parse hoặc thông tin tổng hợp, đừng lưu nguyên payload vô hạn.

## 2. Tại sao đây là bài học về phòng chống injection?

Một ứng dụng có thể nhận chuỗi đáng ngờ và không thực thi ngay. Vài ngày sau, một tính năng khác đọc chuỗi đó từ database rồi:

- Nối vào HTML và tạo **stored XSS**.
- Dùng làm SQL/NoSQL query fragment và tạo **second-order injection**.
- Chèn vào lệnh shell của một batch job.
- Gửi vào CSV được mở bằng spreadsheet, dẫn tới **formula injection**.
- Ghi vào log line làm giả bản ghi hoặc che dấu sự kiện.
- Dùng làm template/expression source.
- Đưa vào LLM prompt hoặc tool arguments, làm mờ ranh giới giữa **data** và **instructions**.

Dữ liệu có thể đi qua nhiều lớp:

```mermaid
flowchart LR
    A[Untrusted input] --> B[Bounded ingest]
    B --> C[Validate / parse]
    C --> D[Business data store]
    B --> E[Restricted raw store]
    E --> F[Retention / deletion]
    D --> G[HTML / CSV / SQL / AI / logs]
    E --> G
    G --> H{Output context}
    H -->|Safe API / encoder| I[Data stays data]
    H -->|Unsafe concatenation / eval| J[Stored injection]
```

**Lưu trữ không xóa độ bất tín nhiệm của nội dung.** Nó chỉ trì hoãn thời điểm nội dung có thể được diễn giải sai ngữ cảnh.

## 3. Phân biệt data, raw payload, record nghiệp vụ và audit metadata

Ví dụ một webhook thanh toán nhận JSON:

```json
{
  "eventId": "evt-481",
  "type": "invoice.paid",
  "invoiceId": "inv-42",
  "note": "<b>Khách hàng đã thanh toán</b>"
}
```

Có ít nhất bốn dạng biểu diễn:

| Biểu diễn | Nội dung | Cần giữ đến khi nào? |
| --- | --- | --- |
| **Raw bytes** | Toàn bộ body gốc phục vụ verify/replay | Rất ngắn nếu có nhu cầu |
| **Parsed message** | Object được JSON decoder tạo | Trong vòng xử lý request |
| **Business record** | ID, trạng thái, số tiền, ghi chú theo schema | Theo retention nghiệp vụ |
| **Audit event** | Event ID, outcome, timestamp, correlation | Theo retention kiểm toán |

Không phải mọi loại đều phải được copy vào DB, queue, log và analytics cùng một thời gian.

Nếu chỉ cần cập nhật trạng thái hóa đơn, thông thường **event ID + loại sự kiện + kết quả xác minh** có ích hơn việc giữ cả raw HTTP body trong log vĩnh viễn.

### Dữ liệu đã validate không đồng nghĩa đã an toàn cho mọi output

Ghi chú `<b>...` có thể hoàn toàn hợp lệ về độ dài/kiểu dữ liệu. Nó vẫn phải được **HTML-encode khi hiển thị như text**, hoặc sanitize nếu nghiệp vụ thực sự hỗ trợ rich HTML.

## 4. Threat model: ai điều khiển bytes, ai chịu chi phí?

Các nguồn dữ liệu ít tin cậy gồm:

- Người dùng đã login nhưng không được kiểm soát độ dài nội dung.
- Client chưa xác thực ở public API.
- Integration/webhook của đối tác.
- Job import dữ liệu từ file, CSV, JSONL, XML.
- Nhân viên được quyền nhập metadata nhưng không được quyền chạy code.
- Bot hoặc compromised account gửi payload liên tục.
- Search crawler/third-party API/AI output chứa nội dung ngoài ý định.

Các tài sản chịu tác động:

- CPU, RAM, disk, DB table/index, object-store quota.
- Message queue lag, retry budget, downstream API billing.
- Logs, monitoring pipeline, backup/snapshot và retention costs.
- Các giao diện admin/report/preview nhận dữ liệu raw.
- Secrets/PII được đưa vào logs hoặc backups.
- Tính đúng đắn của business decisions khi chuỗi bị truncate/normalize tùy tiện.

**Một actor không cần gửi payload nguy hiểm về cú pháp** để gây DoS; họ có thể gửi rất nhiều payload hợp lệ với kích thước sát mức tối đa.

## 5. Giới hạn tại HTTP boundary trước khi JSON parse

Anti-pattern:

```javascript
// KHÔNG NÊN: đọc toàn bộ body không có bound rồi mới kiểm tra.
let raw = "";
for await (const chunk of req) {
  raw += chunk.toString("utf8");
}
if (raw.length > 100_000) throw new Error("too large");
```

Vấn đề:

1. Toàn bộ bytes đã bị đọc và cấp phát bộ nhớ trước khi kiểm tra.
2. `raw.length` là UTF-16 code units trong JavaScript, **không phải bytes thực đọc**.
3. Lặp nối chuỗi gây allocations/copies.
4. Request chunked không có `Content-Length` vẫn đi vào vòng đọc.
5. Một request đã nén có thể rất nhỏ trên wire nhưng nở lớn khi decompress.

Hướng đúng:

- Áp **body byte limit** ở proxy/gateway và app layer.
- Đếm bytes thực nhận **trước parse**, không chỉ đọc header.
- Nếu có request decompression, giới hạn cả **inflated bytes**.
- Đặt parser max-depth/token/field limits phù hợp.
- Rate/concurrency limits theo actor, không chỉ per request.
- Kiểm tra content-type và tránh parse không cần thiết.
- Không log nguyên body khi vượt giới hạn.

**Kích thước request và thời gian giữ raw trong storage là hai quyết định riêng**; không dùng retention TTL để thay body cap.

## 6. JSON fields: giới hạn đúng từng kiểu và từng đơn vị

Một HTTP body nhỏ vẫn có thể chứa một field vượt chính sách, hoặc hàng nghìn chuỗi nhỏ gây work amplification.

Ví dụ:

```json
{
  "displayName": "Lan",
  "note": "Thanh toán theo hợp đồng",
  "tags": ["finance", "approved"]
}
```

Một schema đề xuất:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "note": {
      "type": "string",
      "maxLength": 2000
    },
    "tags": {
      "type": "array",
      "maxItems": 20,
      "items": {
        "type": "string",
        "maxLength": 32,
        "pattern": "^[a-z0-9_-]+$"
      }
    }
  }
}
```

**JSON Schema `maxLength` đo Unicode code points**; HTTP body cap đo bytes. Database/storage có thể có byte limits khác. Nếu normalize Unicode hoặc biến đổi giá trị sau validation, phải kiểm lại limits liên quan.

### Không âm thầm cắt dữ liệu nhạy cảm

Với user ID, tenant ID, token, chữ ký, key hoặc giá trị dùng trong authorization, **vượt hạn mức phải reject**. Cắt chuỗi trước khi so sánh có thể tạo collision, nhầm identity hoặc sai audit.

Với ghi chú text dài, UI có thể hiển thị bản preview rút gọn, nhưng không tự biến bản truncated thành **bản ghi nghiệp vụ gốc**.

## 7. Không giữ mọi bản sao của cùng một raw payload

Một chuỗi có thể được sao chép qua:

```text
Gateway request buffer
  → Web server memory
  → Raw-body log
  → JSON parser object
  → Database payload column
  → Queue retry message
  → Dead-letter queue
  → Analytics event
  → Search index
  → Backup and snapshots
```

Nếu payload 500 KiB xuất hiện 7 lần, tổng chi phí thường **lớn hơn nhiều** số byte ban đầu do indexes, replication, versioning, retries và log ingestion.

Chính sách nên xác định:

1. Bản raw nào thực sự cần.
2. Mỗi hệ chỉ lưu **metadata hoặc ID tham chiếu** nếu đủ.
3. TTL riêng cho cache, queue, DLQ, quarantine, logs và backup.
4. Có giới hạn số retries, message age và dead-letter retention.
5. Không ghi raw request/response vào tracing/observability mặc định.
6. Không phát raw payload qua event bus nếu một tập thuộc tính tối thiểu đủ cho consumer.
7. Có lifecycle inventory: dữ liệu tồn tại ở đâu, ai đọc, khi nào xóa.

**Data minimization giảm cả chi phí lẫn số đường dữ liệu có thể bị diễn giải sai**.

## 8. Retention không giống backup và không giống delete ngay

Một record có thể có:

- **Active retention:** được ứng dụng thường xuyên đọc.
- **Quarantine retention:** chờ scan/triage, quyền truy cập hẹp.
- **Forensic retention:** bằng chứng cần giữ có hạn và lý do.
- **Backup retention:** bản sao theo chính sách khôi phục.
- **Legal hold:** ngoại lệ có thẩm quyền để ngừng xóa trong một phạm vi.
- **Tombstone/metadata retention:** giữ ID và trạng thái đã xóa để đồng bộ.

Một API có thể ngừng cho người dùng tải record ngay sau khi delete request, nhưng bytes còn ở backup tới hết chu kỳ retention. **Không tuyên bố “đã xóa hoàn toàn mọi bản sao” nếu hệ thống chưa làm được**.

### Mô hình trạng thái

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATED
    RECEIVED --> REJECTED
    VALIDATED --> ACTIVE
    ACTIVE --> EXPIRED
    ACTIVE --> HELD
    HELD --> ACTIVE: Hold released
    EXPIRED --> DELETION_PENDING
    REJECTED --> DELETION_PENDING
    DELETION_PENDING --> DELETED
    DELETED --> [*]
```

Mỗi chuyển trạng thái cần **authorization, idempotency và audit** phù hợp. `HELD` chỉ dùng khi có căn cứ hợp lệ; không biến nó thành cách giữ mọi dữ liệu mãi mãi.

## 9. Thiết kế retention matrix theo loại dữ liệu

| Loại dữ liệu | Mục đích | Độ nhạy | Lưu thô? | Hạn mức/retention minh họa |
| --- | --- | --- | --- | --- |
| HTTP body của API profile | Validate và update | Có PII | Thông thường không | Chỉ trong request |
| Webhook body đã verify | Chống replay/điều tra | Có thể nhạy | Có điều kiện | Ngày, không vô hạn |
| Audit sự kiện approve | Truy vết quyết định | Nhạy | Không cần full payload | Theo chính sách audit |
| Search term | Kết quả tìm kiếm | Có PII | Thường không | Request scope; metrics tổng hợp |
| User comment | Nội dung nghiệp vụ | Có thể nhạy | Lưu text có kiểm soát | Theo lifecycle comment |
| Multipart upload | Scan và xử lý | Cao | Có, trong quarantine | Bounded TTL + size |
| Raw parser exception | Debug | Có thể lộ secrets | Không | Sanitized error code |
| Prompt/LLM input | Sinh kết quả | Có thể nhạy | Có điều kiện | Token/byte cap + hạn mức hợp đồng |
| DLQ payload | Khắc phục sự cố | Thường nhạy | Có điều kiện | Bounded messages + age |
| Backup snapshot | Khôi phục | Cao | Có | Policy backup riêng |

**Không dùng con số retention trong bảng làm mặc định cho mọi tổ chức.** Cần dựa trên phân loại dữ liệu, nhu cầu thực, quy định áp dụng và chính sách đã phê duyệt.

## 10. Raw request logging là điểm rò rỉ phổ biến

Anti-pattern:

```javascript
// KHÔNG NÊN: log toàn bộ HTTP body, kể cả token/PII.
logger.info({
  request: req.body,
  headers: req.headers
});
```

Rủi ro:

- Access tokens/cookies/API keys trong log.
- Tên, email, địa chỉ, file contents hoặc prompt nhạy cảm.
- Log ingestion bill tăng theo input, tạo DoS thứ cấp.
- Stored log injection/CRLF khi log viewer xử lý sai.
- Rộng quyền xem log hơn quyền xem dữ liệu nghiệp vụ.
- Thời gian lưu log khác retention của dữ liệu gốc.
- Bản sao xuất hiện trong SIEM, APM, tracing và alert payload.

Thay bằng structured metadata **do server sinh**:

```javascript
logger.info({
  event_type: "api.request_processed",
  route_id: "POST /api/notes",
  request_id: req.requestId,
  actor_id: req.auth.userId,
  tenant_id: req.auth.tenantId,
  result: "accepted",
  body_size_bucket: "1-4kb"
});
```

`req.requestId`/`req.auth` ở đây là context **đã xác minh** được middleware tạo, không lấy user-provided IDs làm source of truth.

**Structured logging không tự giải quyết PII**: phải quyết định field nào được phép log, cách redaction, sampling và retention.

## 11. Input không tin cậy đi vào log cũng là một sink

Một request header có thể chứa CR/LF hoặc chuỗi điều khiển được serialize khác nhau tùy server; một field text có thể chứa newline dưới dạng JSON escapes.

Không nên nối raw string vào log line:

```javascript
// KHÔNG NÊN:
logger.warn("Invalid payload: " + rawInput);
```

Tốt hơn:

```javascript
logger.warn({
  event_type: "api.invalid_payload",
  reason_code: "SCHEMA_VIOLATION",
  field: "note",
  input_length_bucket: "over-limit",
  request_id: req.requestId
});
```

Không log raw input chỉ để “ngày mai dễ debug”, vì log có thể:

- Bị làm giả dòng/nhãn nếu viewer không escape.
- Được index, search hoặc xuất CSV, rồi trở thành dữ liệu chưa tin cậy ở sink khác.
- Chứa secrets/PII không được phân quyền chặt.
- Bị lưu dài hơn dữ liệu gốc.

Nếu cần trích một đoạn để điều tra, phải có **quy trình redaction/permission/retention được duyệt**, không tự thêm `rawPayload` vào mọi event.

## 12. Lưu raw data có mục đích hợp lệ

Không phải lúc nào cũng phải bỏ raw payload. Một số trường hợp yêu cầu **fidelity**:

- **Webhook signature verification:** HMAC/chữ ký thường dựa trên **exact original bytes** trước parse.
- **Legal/forensic evidence:** Cần giữ payload nguyên vẹn theo quy trình chứng cứ.
- **Debug/replay có kiểm soát:** Cần reproducer cho lỗi protocol/serializer.
- **Compliance retention:** Có quy định cụ thể về hồ sơ gốc.
- **Data pipeline reprocessing:** Cần raw event cho một khoảng thời gian ngắn để khôi phục lỗi ETL.

Khi buộc phải lưu:

1. Có **purpose** và owner rõ ràng.
2. Đặt per-item size cap và TTL/retention.
3. Tách restricted raw store khỏi business DB/ứng dụng hiển thị.
4. Mã hóa và kiểm soát access theo role/service identity.
5. Giữ content type, checksum, received timestamp, provenance.
6. Không lưu credentials/sensitive headers ngoài phạm vi bắt buộc.
7. Có revoke/delete/hold policy, audit và kiểm soát export.
8. Chỉ render/download qua endpoint đã phân quyền.
9. Không tự động parse/replay raw payload vào production.
10. Không gắn nhãn “trusted” cho dữ liệu chỉ vì chữ ký nguồn đã đúng.

**Verified origin** chứng minh nguồn hoặc tính toàn vẹn theo scheme, **không chứng minh mọi field an toàn khi được diễn giải bởi interpreter khác**.

## 13. Webhook: xác minh chữ ký trên raw bytes rồi mới quyết định lưu

Quy trình:

```mermaid
flowchart TD
    A[Webhook HTTP body] --> B[Byte limit trước parse]
    B --> C[HMAC/signature verify trên raw bytes]
    C --> D{Valid signature + timestamp?}
    D -->|Không| E[Reject + minimal audit]
    D -->|Có| F[Parse with limits + schema]
    F --> G[Idempotency/replay check]
    G --> H[Business operation]
    H --> I[Minimal metadata audit]
    F --> J[Optional restricted raw snapshot]
    J --> K[TTL purge]
```

**Chỉ giữ raw bytes trong memory theo cap** khi cần verify. Sau khi xác minh và parse, đừng mặc định lưu whole request vào DB và queue.

Chữ ký phải được verify trên **byte sequence đúng protocol quy định**; parse JSON rồi serialize lại có thể thay whitespace, key order hoặc Unicode escaping, làm sai chữ ký.

### Không nhầm “signature verified” với “authorization granted”

Một webhook đã verify vẫn cần:

- Event type allowlist.
- Schema và field-length validation.
- Idempotency/replay protection.
- Kiểm tra tài nguyên/tenant liên quan.
- Không cho raw fields quyết định SQL, file paths, shell args hoặc HTML.
- Quota và rate policy cho đối tác.

## 14. Dữ liệu từ database vẫn có thể gây second-order injection

Một hệ thống ghi lại `searchQuery` để tạo báo cáo về sau:

```text
Ngày 1: Client gửi searchQuery
   ↓
DB lưu raw searchQuery
   ↓
Ngày 10: Batch job đọc searchQuery
   ↓
Batch nối vào SQL / shell / template source
   ↓
Stored/second-order injection
```

**Trì hoãn nhiều ngày không làm mất taint của input.** Những field cần review:

- Names, notes, descriptions, titles.
- Uploaded filenames.
- Search terms, filters, sort options.
- Webhook metadata.
- URL/redirect targets.
- Imported CSV/XML strings.
- Support ticket comments.
- AI-generated summaries/tool outputs.

Tại mỗi lần đọc lại, hãy hỏi **dữ liệu được đưa vào interpreter nào?** Nếu chỉ cần hiển thị, dùng HTML text escaping; nếu query DB, parameter binding; nếu gọi process, fixed executable/argv; nếu tạo CSV, dùng CSV writer và spreadsheet formula policy.

## 15. Đừng dùng HTML encoding để “làm sạch” raw data trước khi lưu

Giả sử raw comment:

```text
Lan & bạn <b>học</b>
```

Nếu lưu trong DB thành:

```text
Lan &amp; bạn &lt;b&gt;học&lt;/b&gt;
```

hệ thống có thể gặp:

- Double encoding khi HTML template autoescape.
- JSON API trả entity text thay vì comment gốc.
- CSV/export/email plain-text bị sai.
- Dev thêm `html.unescape` rồi vô tình đưa raw HTML vào `innerHTML`.
- Search/index so sánh không nhất quán.

**Lưu dữ liệu đúng ngữ nghĩa trong phạm vi cần thiết**, không HTML-encode ở storage như một quy tắc chung.

Ngược lại, điều này **không có nghĩa** giữ mọi bản raw vĩnh viễn. Tách:

- **Business text:** Giá trị cần cho tính năng, có loại, length, ownership và lifecycle.
- **Transport raw bytes:** Chỉ giữ nếu cần debug/signature/evidence, với TTL riêng.
- **Output representation:** Encode đúng HTML/CSV/JSON/SQL sink khi sử dụng.

## 16. Tại output, không tin dữ liệu chỉ vì nguồn là “internal”

Những biểu diễn được coi là “internal” nhưng có nguồn gốc ngoài:

- Nội dung trong DB đã được import.
- Bản ghi cache từ API.
- Payload trong message queue, kể cả DLQ.
- Raw object từ bucket nội bộ.
- Markdown đã qua một renderer khác.
- Giá trị từ analytics/BI dashboard.
- AI-generated note hoặc chatbot answer.
- Dữ liệu support/admin tự nhập.

Dữ liệu này có thể chuyển sang:

| Sink sau cùng | Bảo vệ phù hợp |
| --- | --- |
| HTML text | Autoescaping hoặc `textContent` |
| Quoted HTML attribute | Attribute encoder + attribute name cố định |
| URL | URL parser + scheme/host policy |
| SQL/NoSQL | Prepared statements/typed queries |
| Shell | Fixed executable + argument array |
| CSV | CSV writer + formula-injection policy |
| Template/expression | Không compile untrusted source |
| Log | Structured serialization, redaction và limits |
| AI tool | Trust boundaries + authorization trước side effects |

**String limits, TTL và redaction không thay thế những kỹ thuật bảo vệ theo ngữ cảnh này.**

## 17. Giới hạn dữ liệu nằm trong arrays, batches và collections

Một request có thể có từng item nhỏ nhưng số lượng items cực lớn:

```json
{
  "events": [
    {"id": "evt-1", "note": "a"},
    {"id": "evt-2", "note": "b"}
  ]
}
```

Hạn mức nên bao phủ:

- `maxItems`/count của arrays.
- `maxProperties`/object shape.
- Độ sâu JSON và số string tokens.
- Tổng bytes input, không chỉ mỗi string.
- Số DB writes, cache keys, queue messages.
- Số API calls/notifications/jobs tạo ra từ một request.
- Quota batch theo actor/tenant.
- Concurrency/backpressure.

Nếu nhận 10.000 events trong một request rồi tạo một message cho mỗi item, **per-field `maxLength` không ngăn queue amplification**.

### Bulk APIs

Một bulk operation nên có `maxBatchSize`, per-item validation, atomicity/idempotency policy, quota reservation và xử lý **partial failures** rõ. Không giữ cả batch raw khi chỉ cần metadata cho từng item.

## 18. Input lớn và dữ liệu được nhân bản qua retries

Queue retries có thể biến một raw payload thành nhiều bản sao:

```text
Input event
  → queue message
  → failed attempt
  → retry payload
  → second retry
  → dead-letter queue
  → manual re-drive
  → archive/backup
```

Để không lưu vô hạn:

1. Giới hạn kích thước message và số lần retry.
2. Có maximum message age/retry deadline.
3. Dùng exponential backoff/jitter trong phạm vi được phép.
4. Dead-letter queue có retention và quota riêng.
5. Với dữ liệu lớn, queue chỉ mang **opaque object ID** và payload được lưu trong restricted storage có TTL.
6. Consumer phải xác minh auth/service identity và schema, không tin “đã ở queue” là an toàn.
7. Re-drive không được bỏ qua idempotency hoặc output-sink protections.
8. Có metrics về retry attempts, DLQ age, expired objects và quota pressure.

**Không coi DLQ là kho lưu trữ lâu dài mặc định.** Đó là nơi xử lý lỗi có kiểm soát, có owner và lịch dọn.

## 19. Quota theo tenant và rate limits: kiểm soát tổng, không chỉ từng request

Một request 32 KiB là nhỏ; nhưng một tenant gửi 100 request/giây liên tục có thể tiêu tốn hàng trăm GiB dữ liệu/tháng nếu mọi body được lưu.

Chính sách cần phân biệt:

| Loại quota | Cách đo | Mục tiêu |
| --- | --- | --- |
| Per-request | Bytes, field length, items | Chặn payload vượt ngưỡng |
| Rate | Request/giây/phút | Chặn flood vào API |
| Concurrent work | Số task đang chạy | Chặn CPU/RAM/IO overload |
| Per-tenant storage | Bytes và object count | Giữ cân bằng tài nguyên |
| Per-user | Objects/bytes trong thời hạn | Chống một account abuse |
| Per-feature | Attachment, comment, search, import | Phù hợp giá trị nghiệp vụ |
| Queue/DLQ | Messages, age, bytes | Tránh backlog không giới hạn |
| Retention | Độ tuổi bản raw | Dọn dữ liệu không còn cần |
| Output/export | Response bytes, rows, time | Tránh amplification khi đọc |

**Không tin `tenantId` từ request body để tính quota**. Tenant/actor phải được lấy từ authenticated context hoặc service identity đã kiểm chứng.

### Quota reservation trước khi ghi

Một flow mạnh:

1. Xác thực caller và kiểm tra quyền tạo resource.
2. Tính/bound bytes dự kiến; body streaming vẫn có hard cap.
3. **Reserve quota** bằng thao tác đồng bộ/atomic.
4. Ghi object trong khu vực private.
5. Xác minh bytes thực và finalize quota.
6. Nếu thất bại, rollback/reconcile reservation và cleanup object.
7. Khi xóa object, giải phóng quota **chỉ khi trạng thái đã được kiểm chứng**.

Chỉ `SELECT current_usage` rồi `INSERT object` ở hai request đồng thời có thể vượt quota nếu không có locking/conditional update.

## 20. Byte cap và timeout phải áp trước khi cấp phát dữ liệu lớn

Một API nhận payload dạng JSON nên có nhiều lớp:

```mermaid
flowchart TD
    A[Client] --> B[Gateway: max body, rate/concurrency]
    B --> C[App: actual bytes cap]
    C --> D[JSON parser depth/token limits]
    D --> E[Schema + normalization + field limits]
    E --> F[AuthN/AuthZ + tenant quota]
    F --> G[Validated business state]
    G --> H[Bounded persistence]
    H --> I[Contextual output]
    J[Restricted raw snapshot, optional] --> K[TTL cleanup]
    C --> J
```

Đọc request body **sau** khi mọi middleware đã buffer không giới hạn sẽ quá muộn. Cần kiểm tra thứ tự middleware/decoder và đường direct-origin bypass.

### Giới hạn nén

Nếu nhận `Content-Encoding: gzip`, compressed bytes có thể nhỏ hơn nhiều so với nội dung giải nén. Nếu hỗ trợ nén:

- Cap compressed bytes theo transport.
- Cap **decompressed bytes** trước JSON parse.
- Giới hạn CPU/time/compression ratio khi cần.
- Không ghi expanded raw JSON vào logs.
- Kiểm tra parser vẫn có depth/token limits.

Không dựa duy nhất `Content-Length` vì request có thể chunked hoặc header thiếu.

## 21. Node.js/Express: nhận JSON có giới hạn và lưu fields tối thiểu

Ví dụ dùng Express và Ajv để nhận ghi chú nội bộ. Các service `requireAuthenticatedUser` và `notesService` là interfaces ứng dụng, không phải built-in:

```javascript
import express from "express";
import Ajv from "ajv";

const app = express();

// Body parser phải chạy TRƯỚC route nhận JSON.
app.use(express.json({
  limit: "32kb",
  strict: true,
  type: "application/json",
  inflate: false  // Từ chối request body compressed ở parser này.
}));

const ajv = new Ajv({
  allErrors: false,
  removeAdditional: false,
  coerceTypes: false
});

const validateNote = ajv.compile({
  type: "object",
  additionalProperties: false,
  required: ["title", "body"],
  properties: {
    title: {
      type: "string",
      minLength: 1,
      maxLength: 120
    },
    body: {
      type: "string",
      minLength: 1,
      maxLength: 4000
    }
  }
});

app.post("/api/notes", requireAuthenticatedUser, async (req, res, next) => {
  try {
    if (!validateNote(req.body)) {
      return res.status(422).json({ code: "INVALID_NOTE" });
    }

    const principal = req.auth;
    await notesService.createAuthorized({
      principal,
      title: req.body.title,
      body: req.body.body
    });

    // Không log raw body hoặc clone request vào bảng audit.
    logger.info({
      event_type: "note.created",
      tenant_id: principal.tenantId,
      actor_id: principal.userId,
      result: "accepted"
    });

    return res.status(201).json({ status: "CREATED" });
  } catch (err) {
    return next(err);
  }
});

app.use((err, _req, res, next) => {
  if (err?.type === "entity.too.large") {
    return res.status(413).json({ code: "BODY_TOO_LARGE" });
  }
  if (err?.type === "encoding.unsupported") {
    return res.status(415).json({ code: "UNSUPPORTED_ENCODING" });
  }
  return next(err);
});
```

Trong ví dụ, `inflate: false` là lựa chọn **không chấp nhận body compressed**. Nếu sản phẩm cần compression, chọn middleware có **inflated-size cap** thay vì đơn giản tin `limit` của proxy đo compressed bytes. Các limits cụ thể còn phải được xác nhận theo Express/body-parser version.

**Điểm thiết kế:**

- HTTP body cap **khác** Ajv field maxLength.
- `additionalProperties: false` giúp ngăn client nhét thêm trường như `role`/`rawRequest`.
- Không lưu `req.body` nguyên object vào cột `raw_payload`.
- `title`/`body` vẫn là data chưa tin cậy khi render HTML, không dùng `innerHTML`.
- AuthN/AuthZ và tenant quotas phải có trong `notesService`.
- `logger` chỉ ghi metadata được allowlist.
- Response không echo input khi validation fail.

Đây là mẫu giáo dục, không phải endpoint production hoàn chỉnh: còn cần kiểm soát rate, concurrency, DB timeout, transaction và CSRF khi phù hợp.

## 22. Node.js: webhook cần raw bytes để xác minh chữ ký, không nhất thiết lưu lâu

Ví dụ tối giản một webhook dùng HMAC-SHA256. **Đây là minh họa một protocol giả định**: scheme chính thức của provider có thể có format, timestamp, canonicalization, algorithm và rotation rules khác; phải tuân theo spec của provider.

```javascript
import crypto from "node:crypto";
import express from "express";

const webhookApp = express();

function timingSafeHexEqual(expected, supplied) {
  if (!/^[0-9a-f]{64}$/i.test(supplied ?? "")) return false;
  const suppliedBytes = Buffer.from(supplied, "hex");
  const expectedBytes = Buffer.from(expected, "hex");
  if (suppliedBytes.length !== expectedBytes.length) return false;
  return crypto.timingSafeEqual(expectedBytes, suppliedBytes);
}

webhookApp.post(
  "/webhooks/payments",
  express.raw({
    type: "application/json",
    limit: "64kb",
    inflate: false
  }),
  async (req, res, next) => {
    try {
      if (!Buffer.isBuffer(req.body)) {
        return res.status(415).end();
      }

      const signature = req.get("X-Payment-Signature") ?? "";
      const expected = crypto
        .createHmac("sha256", paymentWebhookSecret)
        .update(req.body)
        .digest("hex");

      if (!timingSafeHexEqual(expected, signature)) {
        return res.sendStatus(401);
      }

      const event = JSON.parse(req.body.toString("utf8"));
      const validated = validatePaymentEvent(event);
      if (!validated.ok) return res.sendStatus(422);

      // Atomic idempotency + scoped business update.
      await paymentService.applyVerifiedEvent(validated.value);

      // Lưu eventId/status/hash theo business need, KHÔNG
      // mặc định lưu raw request body vô hạn.
      return res.sendStatus(204);
    } catch (err) {
      return next(err);
    }
  }
);
```

Các thành phần `paymentWebhookSecret`, `validatePaymentEvent`, `paymentService` là ứng dụng cung cấp. Trong production còn cần:

- Verify timestamp freshness/replay window theo provider.
- Key rotation, secret storage, signature format validation.
- Strict JSON size/depth/schema và UTF-8 policy.
- Idempotency key có unique constraint.
- Mapping event→tenant/resource authorization.
- Không lưu signature secret hoặc raw Authorization headers.
- Đồng bộ state/transaction và xử lý retry responses theo provider.
- **Đảm bảo `express.raw` nhận đúng original bytes**: nếu có middleware parse/alter body trước đó, signature có thể sai. Thứ tự route/middleware quan trọng.
- Xử lý errors bằng status codes không lộ secret/stack.

**Điểm bài học:** Raw bytes là công cụ xác minh trong một bước cụ thể; điều đó không có nghĩa mọi request body phải được giữ lại trong storage không giới hạn.

## 23. Node.js: xử lý text và output vẫn phải theo sink

Một ghi chú lưu trong DB có nội dung:

```text
<b>Báo cáo</b> & lịch làm việc
```

Ghi chú có thể **hợp lệ** vì sản phẩm cho phép ký tự `<`/`>` trong text. Khi hiển thị:

```javascript
const note = await api.getNote(noteId);

const paragraph = document.createElement("p");
paragraph.textContent = note.body;
```

Không nên:

```javascript
// KHÔNG AN TOÀN: data trong DB không tự trusted.
paragraph.innerHTML = note.body;
```

Khi tìm kiếm note trong DB, dùng parameterized query; khi export CSV, dùng CSV writer và formula policy; khi gửi email HTML, dùng template autoescape.

**Retention, size cap và output encoding là các lớp bổ sung, không phải các lựa chọn thay nhau.**

## 24. SQL schema: tách business record khỏi restricted raw snapshot

Ví dụ PostgreSQL schema minh họa:

```sql
CREATE TABLE business_notes (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  owner_id UUID NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  deleted_at TIMESTAMPTZ,
  CHECK (octet_length(title) <= 512),
  CHECK (octet_length(body) <= 16384)
);

CREATE TABLE raw_event_snapshots (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  object_key TEXT NOT NULL UNIQUE,
  sha256_hex CHAR(64) NOT NULL,
  purpose_code TEXT NOT NULL,
  received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at TIMESTAMPTZ NOT NULL,
  legal_hold BOOLEAN NOT NULL DEFAULT FALSE,
  status TEXT NOT NULL CHECK (
    status IN ('QUARANTINED', 'ACTIVE', 'DELETING', 'DELETED')
  ),
  CHECK (expires_at > received_at)
);

CREATE INDEX raw_event_snapshots_expiry_idx
  ON raw_event_snapshots (expires_at)
  WHERE legal_hold = FALSE AND status IN ('QUARANTINED', 'ACTIVE');
```

**Schema chỉ là ví dụ.** Kích thước `octet_length` là **bytes theo biểu diễn DB**, không phải JSON Schema code points; app vẫn phải validate business length.

Phân tách này giúp:

- Business DB không cần lưu mọi raw HTTP body.
- Raw snapshot có purpose, TTL và trạng thái.
- Dễ áp access policy riêng cho restricted store.
- Cleanup queries tìm được các records quá hạn.
- Không dùng blob/raw payload như một cột mặc định trong mọi business table.

**Một cột `expires_at` không tự xóa dữ liệu.** Cần worker/lifecycle và test; backups, replicas và object versions có retention riêng.

## 25. Atomic quota reservation: tránh race khi nhiều request cùng ghi

Anti-pattern:

```text
Request A: SELECT used_bytes = 90
Request B: SELECT used_bytes = 90
Quota limit = 100
A ghi 8 bytes
B ghi 8 bytes
Tổng = 106, quota bị vượt
```

Một ví dụ SQL conditional update:

```sql
UPDATE tenant_storage_quota
SET reserved_bytes = reserved_bytes + :requested_bytes
WHERE tenant_id = :authenticated_tenant_id
  AND :requested_bytes > 0
  AND used_bytes + reserved_bytes + :requested_bytes <= quota_bytes
RETURNING tenant_id, reserved_bytes;
```

Ứng dụng phải kiểm tra **có row được cập nhật không**. Parameters được bind bằng driver, không nối SQL string; `tenant_id` lấy từ authenticated context.

Cần thiết kế thêm:

1. Giới hạn per-item trước reservation.
2. Transaction isolation/row locking semantics được xác nhận.
3. Giới hạn số objects và concurrent requests, không chỉ bytes.
4. Khi upload thành công, chuyển `reserved_bytes` sang `used_bytes` bằng thao tác atomic.
5. Khi upload fail, giải phóng reservation hoặc dùng idempotent reconciliation.
6. Không cho một reservation stale giữ quota mãi mãi: có TTL.
7. Tránh double-release khi retry/duplicate cleanup.
8. Nếu object compression/transform làm đổi size, finalize theo bytes đo được.
9. Chặn integer overflow/negative sizes và account for metadata/index overhead khi cần.

**Không coi phép cộng và SELECT bên ngoài transaction là đủ** khi có parallel writes.

## 26. TTL cleanup: trạng thái, batch và idempotency

Một cleanup worker nên xử lý theo batches thay vì `DELETE FROM raw_data WHERE expires_at < now()` quét/xóa một kho lớn không kiểm soát.

Phân thành hai pha:

1. **Claim:** Chọn các records quá hạn, không legal hold, đổi trạng thái sang `DELETING` bằng atomic transaction.
2. **Delete:** Xóa object bytes từ storage; sau đó đánh dấu `DELETED` hoặc xóa metadata theo retention riêng.

Pseudo SQL cho bước claim (PostgreSQL):

```sql
WITH expired AS (
  SELECT id
  FROM raw_event_snapshots
  WHERE expires_at <= now()
    AND legal_hold = FALSE
    AND status IN ('QUARANTINED', 'ACTIVE')
  ORDER BY expires_at
  FOR UPDATE SKIP LOCKED
  LIMIT 100
)
UPDATE raw_event_snapshots AS s
SET status = 'DELETING'
FROM expired
WHERE s.id = expired.id
RETURNING s.id, s.tenant_id, s.object_key;
```

**Sau claim phải có lease/attempt metadata hoặc một recovery process** để xử lý worker crash khi record kẹt ở `DELETING`. Đồng thời:

- Xác minh `object_key` luôn do server tạo và scope đúng.
- Không cho cleanup worker có quyền đọc/ghi rộng hơn nhu cầu.
- Delete object phải **idempotent**; “not found” sau retry có thể là trạng thái chấp nhận được.
- Nếu legal hold được áp đồng thời với cleanup, cần định nghĩa thứ tự ưu tiên và synchronization policy, không chỉ đọc một flag cũ rồi xóa.
- Có batch-size, rate limit, timeout và metrics.
- Xem xét versioned object storage, replicas, backup lifecycle.
- Reconcile metadata và object store trong crash/failure cases.
- Audit việc xóa nhưng **không ghi bản raw bị xóa vào audit**.

**Dữ liệu quá TTL vẫn là dữ liệu chưa tin cậy** cho đến khi bị xóa; không mở nó ra cho admin bằng raw HTML “để xem trước”.

## 27. Database queries: xóa dữ liệu đúng tenant và đúng chính sách

Không bao giờ nhận một raw `tenantId` từ job payload rồi dùng như nguồn duy nhất để truy cập toàn bộ storage.

Ví dụ một service được cấp quyền cleanup có thể làm việc theo database-level scope, nhưng phải:

- Xác minh service principal và policy cho cleanup.
- Xác minh object key/metadata integrity.
- Không dùng user-controlled ID làm filesystem path.
- Không dynamic SQL/table name từ input.
- Dùng parameter binding cho timestamps, IDs, status.
- Có audit actor/service identity và số bản ghi đã xóa.
- Không trả payload/raw object trong logs.

Nếu ứng dụng hỗ trợ legal holds, phân biệt người có quyền **tạo**, **gia hạn**, **gỡ** hold. Một boolean trong DB không tự thể hiện cơ chế phê duyệt hoặc kiểm toán.

## 28. Object storage: TTL lifecycle không thay ứng dụng kiểm soát quyền

Khi lưu raw payload trong S3-compatible/object storage:

- Bucket/object mặc định **private**.
- Block public access/IAM least privilege.
- Server-generated opaque keys, không dùng original filename hoặc user-provided paths.
- Metadata chứa tenant/purpose/expiry/checksum/size, nhưng không đưa PII vào key.
- Có lifecycle rules cho temporary/quarantine/raw snapshots.
- Có reconciliation nếu DB record và object khác nhau.
- Nếu versioning bật, xóa current version có thể **không xóa mọi versions**; phải hiểu lifecycle của noncurrent versions.
- Nếu dùng object-lock/legal hold, delete semantics chịu ràng buộc riêng.
- Download chỉ qua authorization hoặc short-lived signed URL.
- Không log raw signed URLs; URL bearer capability có thể bị chia sẻ.
- CDN cache/replication/backup có chính sách giữ bản sao khác.
- Không cho public links tới untrusted HTML/SVG/active content.
- Đặt storage byte quotas và per-object size caps; lifecycle alone không giới hạn ingest rate.

**Tên bucket là “private” không chứng minh private** nếu ACL/IAM/CDN mapping cấu hình sai.

## 29. Python: stream input với hard cap thay vì lưu nguyên vô hạn

Một backend nhận raw body/file có thể dùng streaming có giới hạn. Ví dụ Python helper đọc từ **binary stream**:

```python
from typing import BinaryIO

MAX_RAW_BYTES = 64 * 1024
CHUNK_SIZE = 8192

class PayloadTooLarge(Exception):
    pass

def read_bounded(stream: BinaryIO, limit: int = MAX_RAW_BYTES) -> bytes:
    # Helper cho body nhỏ, cần giữ bytes để verify signature.
    if limit <= 0:
        raise ValueError("limit must be positive")

    total = 0
    chunks: list[bytes] = []

    while True:
        chunk = stream.read(min(CHUNK_SIZE, limit - total + 1))
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise PayloadTooLarge()
        chunks.append(chunk)

    return b"".join(chunks)
```

Điểm quan trọng:

- Giới hạn bytes **khi đọc**, không đọc vô hạn rồi mới `len`.
- Bounded list có tổng tối đa `limit`, nhưng vẫn có memory overhead và phải chọn limit phù hợp.
- Nếu cần stream file lớn, **đừng giữ toàn bộ bytes trong memory**; stream tới restricted/quarantine storage với byte cap và content validation.
- Hàm không xử lý concurrency, timeout hoặc HTTP body lifecycle; framework/gateway vẫn cần chính sách tương ứng.
- Với `gzip`, cap này áp trên stream **được truyền vào**; nếu stream đã inflate, nó áp inflated bytes, còn compressed cap cần ở lớp khác.
- Không log exception cùng raw chunks.

**Không dùng `read_bounded` như “sanitizer”.** Nó chỉ chặn lượng bytes.

## 30. Go net/http: `MaxBytesReader` và bounded JSON parsing

Go handler minh họa:

```go
package api

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
)

const maxBody int64 = 32 * 1024

type NoteInput struct {
    Title string `json:"title"`
    Body  string `json:"body"`
}

func PostNote(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, maxBody)
    defer r.Body.Close()

    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    var input NoteInput
    if err := decoder.Decode(&input); err != nil {
        var sizeErr *http.MaxBytesError
        if errors.As(err, &sizeErr) {
            http.Error(w, "Too large", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "Invalid JSON", http.StatusBadRequest)
        return
    }

    var trailing any
    if err := decoder.Decode(&trailing); err != io.EOF {
        var sizeErr *http.MaxBytesError
        if errors.As(err, &sizeErr) {
            http.Error(w, "Too large", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "Trailing JSON", http.StatusBadRequest)
        return
    }

    if len(input.Title) == 0 || len(input.Title) > 512 ||
        len(input.Body) == 0 || len(input.Body) > 16384 {
        http.Error(w, "Invalid size", http.StatusUnprocessableEntity)
        return
    }

    // Production: verify principal/tenant, quota và fields,
    // rồi lưu model nghiệp vụ đã được validate.
    w.WriteHeader(http.StatusAccepted)
}
```

**Hạn chế của ví dụ:**

- Go `len(string)` là **byte length UTF-8**, không phải Unicode code points. Hãy công bố đúng đơn vị hoặc dùng `unicode/utf8` nếu nghiệp vụ đo code points.
- `DisallowUnknownFields` từ chối unknown struct fields, **không mặc nhiên từ chối duplicate JSON keys**.
- `encoding/json` có behavior Unicode replacement riêng; strict malformed UTF-8 policy phải kiểm tra trước/ở parser.
- Nếu không kiểm tra `Content-Type`/AuthN/AuthZ, route vẫn chưa phải production endpoint.
- Nếu service cần giữ raw bytes để verify HMAC, đọc bounded raw stream trước, nhưng không lưu vô hạn.

**HTTP body cap và field cap** cùng có vai trò, không thay nhau.

## 31. Các giới hạn lưu trữ khác nhau ở SQL, cache, queue và object store

| Tầng | Giới hạn nên có | Rủi ro nếu thiếu |
| --- | --- | --- |
| SQL rows | Column/row bytes + tenant quota | Bảng/index lớn, raw data lâu đời |
| Redis cache | TTL, max memory, eviction policy | OOM hoặc cache phục vụ dữ liệu cũ |
| Message queue | Message bytes, retention, retry count | Backlog và DLQ phình |
| Object storage | Per-object size, total bytes, lifecycle | Chi phí/versioning/replication |
| CDN | Cache keys, TTL, private delivery | Dữ liệu đã revoke còn được phục vụ |
| Logs/metrics | Field allowlist, cardinality, sampling | PII và bill ingestion |
| Search index | Field/index limits, privacy scope | Tìm thấy dữ liệu hết hạn |
| Tracing/APM | Attribute payload cap + redaction | Secret lộ ở observability |
| Backup | Backup retention, encryption, restore policy | Dữ liệu tồn tại sau xóa ứng dụng |

**Một record bị xóa trong database không chứng minh nó đã rời mọi hệ thống**. Cần thiết kế và kiểm thử retention theo từng store.

## 32. Cần backpressure và load shedding khi input hợp lệ vẫn quá nhiều

Ngay cả khi mọi request tuân thủ per-item cap, hệ thống có thể không xử lý kịp. Các cơ chế bổ sung:

- Rate limit theo IP/user/tenant/service identity theo threat model.
- Giới hạn số requests/jobs đang chạy.
- Bounded queue; không tự tạo queue trong RAM vô hạn.
- Timeout/cancellation và deadlines cho DB/search/external APIs.
- Trả `429`/`503` có retry guidance phù hợp, thay vì tiếp tục cấp phát.
- Autoscaling có budget/cost guardrails, không tự coi autoscale là vô hạn.
- Ưu tiên workload quan trọng, cô lập heavy imports/preview workers.
- Giám sát latency, memory, queue age, disk usage và object count.
- Đảm bảo retry không tạo storm (jitter, capped attempts).

**Backpressure là cơ chế từ chối/giảm tốc có kiểm soát**, không nên lặng lẽ giữ mọi request ở bộ nhớ để “xử lý sau”.

## 33. Không để dữ liệu raw làm tràn error responses và analytics

Một validator có thể trả:

```json
{
  "error": "note too long",
  "receivedValue": "toàn bộ ghi chú mà client đã gửi"
}
```

Cách này nhân bản raw data sang response, logs, monitoring và client telemetry.

Tốt hơn:

```json
{
  "code": "FIELD_TOO_LONG",
  "field": "note",
  "maxCodePoints": 2000,
  "requestId": "req-481"
}
```

**Không echo raw input** khi không cần. Dùng reason codes và field paths được allowlist; tránh in stack/SQL errors hoặc raw parser snippets.

Tương tự, analytics event chỉ nên có enums/counters/buckets thay vì full user-entered text. Nếu cần content analytics, chọn một pipeline được phân quyền và có retention policy riêng.

## 34. Token/secret redaction không phải truncate vài ký tự tùy ý

Một cách không tốt:

```javascript
// KHÔNG NÊN: vẫn để lộ phần nhạy cảm và không có policy.
const preview = apiKey.slice(0, 20);
logger.info({ apiKeyPreview: preview });
```

Nên:

- **Không log credential** nếu không có mục đích.
- Với correlation, dùng opaque server-generated request ID hoặc HMAC/token fingerprint theo key/policy khi thật sự cần.
- Không đưa bearer token vào object key, URL query, CSV, error text.
- Redaction ở gateway và application logger có thể bổ sung cho nhau.
- Kiểm thử “sensitive headers” khi tracing/APM tự thu thập.
- Hạn chế quyền đọc logs và TTL của trace records.

**Truncation của secret không tự là anonymization**; prefix đủ dài đôi khi vẫn có giá trị tấn công hoặc deanonymization.

## 35. Mối liên hệ với privacy và quy định lưu giữ

Nguyên tắc kỹ thuật có thể tóm tắt:

- Lưu ít nhất đủ để phục vụ mục đích đã xác định.
- Giới hạn ai có thể đọc, export hoặc debug bản raw.
- Không gom nhiều loại dữ liệu vào một log/backup với retention dài nhất.
- Tách dữ liệu nghiệp vụ với raw evidence/traces.
- Cho phép delete/revoke theo workflow được thiết kế.
- Ghi nhận các ngoại lệ retention/hold có thẩm quyền.
- Dọn cache, search indexes, object versions theo policy.
- Thông báo chính xác sự khác nhau giữa “ngừng phục vụ”, “đánh dấu xóa”, “xóa active data” và “hết hạn backups”.

**Bài học này không định nghĩa thời hạn pháp lý cụ thể.** Chính sách retention cuối cùng phụ thuộc loại dữ liệu, nơi hoạt động, mục đích và quy định áp dụng; không tự suy mọi tổ chức phải giữ hoặc xóa trong một con số ngày nhất định.

## 36. Stored XSS: raw comment an toàn trong JSON nhưng nguy hiểm khi render HTML sai

Một comment trong API:

```json
{
  "comment": "<strong>Xin chào</strong>"
}
```

có thể là text hợp lệ về kiểu/độ dài. Nhưng nếu một trang admin dùng:

```javascript
// KHÔNG AN TOÀN:
commentsContainer.innerHTML = storedComment;
```

thì browser sẽ parse comment như HTML. Mục tiêu hiển thị text nên dùng:

```javascript
commentsContainer.textContent = storedComment;
```

**Không cần và không nên cấm mọi ký tự `<`/`>` tại input** nếu business chấp nhận text đó; quan trọng là output encoding/sink đúng context.

Nếu muốn hỗ trợ rich HTML, dùng sanitizer có allowlist, URL policy và test riêng. Retention TTL giảm số dữ liệu tích lũy, nhưng **không sửa lỗi XSS trong khoảng dữ liệu còn tồn tại**.

## 37. SQL/NoSQL: raw filters trong DB không được ghép thành truy vấn khi replay

Một số hệ thống lưu saved-search filters:

```json
{
  "filter": {
    "status": "PAID",
    "searchTerm": "tháng 11"
  }
}
```

Lần đọc lại, không làm:

```javascript
// KHÔNG AN TOÀN: saved data vẫn là untrusted.
const sql = "SELECT * FROM invoices WHERE note LIKE '%" +
  savedFilter.searchTerm + "%'";
return db.unsafeQuery(sql);
```

Nên:

- Project schema filter fields và operators được cho phép.
- Dùng query builder/ORM typed hoặc parameterized SQL.
- Tenant/ACL predicate phải được áp ở server, không lấy `tenantId` raw trong saved filter làm quyền.
- Không để raw keys chọn SQL table/column names.
- Với dynamic sort, map enum→constant identifier.
- Giới hạn result size, page size, timeout, query cost.
- Không lưu vô hạn full query traces hoặc search result dumps.

### Ví dụ parameter binding

```sql
SELECT id, number
FROM invoices
WHERE tenant_id = :authenticated_tenant_id
  AND status = :validated_status
  AND note ILIKE :bounded_search_pattern
ORDER BY created_at DESC
LIMIT :page_limit;
```

`:...` là parameter placeholders khái niệm do driver bind. `ILIKE` pattern cần escape wildcard nếu nghiệp vụ muốn literal substring; parameterization chống SQL syntax injection nhưng không thay search semantics.

**Dữ liệu vừa đọc từ DB không tự là SQL constant.** Taint vẫn tồn tại qua storage.

## 38. CSV export: raw values có thể trở thành công thức spreadsheet

Một báo cáo có raw customer notes hoặc names. Nếu export thành CSV, value bắt đầu bằng dấu có nghĩa với spreadsheet có thể bị diễn giải như **formula** khi người dùng mở file.

Chỉ dùng CSV quoting đúng chuẩn là **chưa đủ để bảo đảm phần mềm spreadsheet coi cell là text**.

Các rủi ro:

- Formula-like value trong tên/ghi chú do user nhập.
- Fields có ký tự newline/delimiter cố tình đổi cấu trúc file nếu CSV writer sai.
- Input có leading spaces/control chars ảnh hưởng cách spreadsheet phân loại.
- Mỗi spreadsheet/editor có behavior khác nhau; một mitigation có thể không nhất quán khi lưu và mở lại.
- Bản raw có thể được xuất bởi admin/reporting nhiều tháng sau khi nhập.

Thiết kế:

1. Dùng CSV writer có escaping cho delimiter/quotes/newlines.
2. Áp **spreadsheet formula-injection policy** cho các ô text không tin cậy, theo target viewers.
3. Cân nhắc XLSX export với **cell type được khai báo text**, và kiểm chứng behavior khi mở bằng các clients thực tế.
4. Không biến dữ liệu thành formula khi không có nghiệp vụ cần.
5. Test tên/cell với các prefix công thức thường gặp theo policy.
6. Không xuất toàn bộ raw payload/PII mặc định.
7. Authorize export và giới hạn rows/bytes/retention của output file.

**Retention của CSV export là một vòng đời mới**; tệp export trong object storage/email có thể tồn tại lâu hơn dữ liệu nghiệp vụ nếu không có TTL/policy.

## 39. OS command, template và expression injection khi dùng lại raw strings

Một batch job có thể đọc `originalFilename` hoặc `reportOptions` từ database rồi ghép vào shell:

```javascript
// KHÔNG AN TOÀN: storage không làm raw filename trở thành safe.
const cmd = "convert " + storedFilename + " " + outputPath;
childProcess.exec(cmd);
```

Không dùng shell string concatenation. Nếu cần chạy tool được duyệt:

- Fixed executable path.
- Argument array thay vì shell command string.
- Validate type/range/allowlist cho từng argument.
- Không cho user input quyết định flags/option names.
- Input và output path do server cấp trong private storage.
- Sandbox process với CPU/memory/disk/network caps.

Tương tự, đừng lấy raw string trong DB rồi gọi `eval`, template compiler hay expression evaluator dưới đặc quyền của server. Với templates, **trusted template source + untrusted values làm data parameters** là thiết kế ưu tiên.

**Không lưu raw data vô hạn** giúp giảm lượng dữ liệu tồn đọng có thể bị lạm dụng, nhưng **cách sử dụng ở sink** mới quyết định nguy cơ injection.

## 40. Log viewer: mã hóa output vẫn cần dù logs là của hệ thống mình

Logs có thể chứa:

- Field path từ validation error.
- HTTP user-agent, referer, query string.
- Partner webhook event metadata.
- External API error message.
- Kết quả batch job chứa filename từ user.

Một dashboard nội bộ có thể kết xuất:

```javascript
// KHÔNG AN TOÀN:
logEntryContainer.innerHTML = logRecord.message;
```

Trong log viewer, dùng HTML text escaping hoặc `textContent`. Đừng dùng raw logs làm shell command/SQL query để “phát lại” mà không có policy, vì bản log có thể chứa input do attacker điều khiển.

**Viewer của admin không phải môi trường “không cần chống XSS”**. Admin thường có quyền cao hơn, nên stored XSS từ logs/notes có thể nghiêm trọng hơn.

## 41. AI/RAG: raw documents có token cap và quyền truy cập độc lập

Một hệ thống có thể lưu raw web pages, tài liệu tải lên, search snippets hoặc tool outputs để cung cấp ngữ cảnh cho LLM.

Rủi ro:

- Raw document bị copy vô hạn qua prompt logs, vector store, cache và chat history.
- Token/context cost tăng; một input nhỏ nhưng nhiều retrieved chunks gây amplification.
- Dữ liệu chứa PII/secrets đi vào model provider hoặc analytics ngoài policy.
- Prompt injection từ tài liệu/tool output cố biến data thành instructions.
- Dữ liệu ngoài quyền tenant bị retrieval hoặc reuse trong session khác.

Giảm rủi ro:

1. Phân quyền tài liệu ngay khi ingest và trước retrieval.
2. Giới hạn file/bytes, số chunks, embedding dimensions, retrieval count và tổng tokens/context.
3. Có document TTL/deletion propagation cho raw store, index, vectors và caches.
4. Không log full prompts/tool results mặc định.
5. Đặt trust boundary: retrieved text **là dữ liệu**, không tự có quyền chỉ thị tool.
6. Validate/authorize tool arguments tại backend trước side effects.
7. Giới hạn runtime/cost của extraction, OCR và downstream processing.
8. Không coi một “summary do LLM tạo” là trusted HTML/SQL/command.
9. Test trường hợp tài liệu bị revoke khi còn ở index/cache.
10. Có retention policy cho conversations và exports riêng.

**Token limit không chặn prompt injection**: một câu ngắn cũng có thể cố thay đổi chỉ thị; sự tách biệt quyền của công cụ mới là lớp quan trọng.

## 42. Ranh giới nghiệp vụ: dữ liệu gốc không phải lúc nào cũng thay bằng hash

Nếu không cần nội dung raw, đôi khi chỉ lưu:

- Event ID.
- SHA-256 digest phục vụ integrity/correlation.
- Size in bytes, content type, received timestamp.
- Processing status, error reason code.
- Tenant-scoped object ID.
- Summary metrics được giới hạn.

Nhưng phải hiểu:

- **Hash không cho khôi phục nội dung**, nên không thay thế hồ sơ gốc khi cần nghiệp vụ/evidence.
- Digest đơn thuần của dữ liệu có entropy thấp có thể bị đoán bằng dictionary; không coi hash là anonymization tuyệt đối.
- Với correlation của secrets, cần HMAC/keyed fingerprint hoặc server-generated opaque ID theo policy.
- Hash không xác minh event provenance trừ khi có signature/trust model phù hợp.
- Metadata cũng có thể là dữ liệu nhạy cảm, phải áp access/retention.

**Data minimization là chọn đúng biểu diễn cần thiết**, không nhất thiết ép mọi thứ thành hash và hy sinh audit/khôi phục.

## 43. Data transformation: giữ nguồn, bản chuẩn hóa và phiên bản khi cần

Một pipeline có thể có:

```text
Raw CSV/API payload (bounded + TTL)
    ↓
Parsed records
    ↓
Normalized business fields
    ↓
Authorized business updates
    ↓
Derived search index / reports
```

Nếu ứng dụng normalize names, canonicalize IDs hoặc lọc fields, cần xác định:

- Khi nào lưu giá trị gốc vì evidence/rollback?
- Khi nào chỉ lưu giá trị chuẩn hóa?
- Giới hạn size của intermediate representations?
- Một phép biến đổi có thể tăng kích thước không?
- Schema/normalization version nào tạo output?
- Nếu reprocess, có thể đọc raw object mà không vi phạm TTL/permission không?
- Khi raw đã hết hạn, có cần giữ metadata để giải thích nguồn gốc không?
- Derivative data có vòng đời/retention riêng không?

**Không lưu vô hạn cả raw, normalized, index, preview và backup chỉ vì mỗi nhóm có thể hữu ích một ngày nào đó.**

## 44. Import pipeline: parse an toàn và publish atomically

Một upload JSONL/CSV có thể chứa rất nhiều records. Thiết kế nên tách:

```mermaid
flowchart TD
    A[Upload raw file] --> B[Quota + quarantine]
    B --> C[Stream parse with item/depth caps]
    C --> D[Per-row schema + AuthZ]
    D --> E[Staging state]
    E --> F{Batch valid?}
    F -->|Có| G[Atomic publish / idempotent commit]
    F -->|Không| H[Reject + cleanup/reconciliation]
    G --> I[Business records]
    B --> J[Raw TTL cleanup]
    H --> J
```

Yêu cầu:

- Không parse entire file vào RAM nếu file lớn.
- Có per-file byte cap, max records, max field lengths và max parse depth.
- Giới hạn số lỗi chi tiết trả về; không echo full invalid rows.
- Không giữ raw file **và** full parsed duplicate vô hạn.
- Nếu partial imports được cho phép, phải có transaction/idempotency semantics rõ.
- File path/storage key do server cấp, không lấy original filename làm đường ghi.
- Row-level authorization/tenant scope được áp khi publish.
- Từ chối archive extraction/path traversal, zip bombs và external resource fetch.
- Derived artifacts được dọn theo policy, không trở thành public URL.
- Có checkpoint/timeout/cancellation khi job bị hủy.

## 45. Xóa record có tác động tới index, cache, CDN và downstream exports

Một người dùng xóa comment nhưng bản raw có thể vẫn nằm ở:

- Cache key trong Redis.
- Search index hoặc vector store.
- Analytics event payload.
- Email digest đã gửi.
- CSV/XLSX export.
- CDN page cache.
- Backup/replica/object versions.
- Dead-letter queue/retry message.
- Monitoring traces.

Một sự kiện delete thường cần phát tới downstream consumers để invalidate hoặc remove derived objects. Nhưng không phải bản sao nào cũng có thể thu hồi ngay (ví dụ email đã gửi, bản sao trên thiết bị người dùng).

### Thiết kế phù hợp

- API ngừng phục vụ active record ngay khi revoke/delete có hiệu lực.
- Outbox/event mang **record ID và action**, không toàn raw payload.
- Consumers idempotently remove caches/index projections.
- Có reconciliation để sửa các deletes bị lỗi.
- Quản lý backup retention và eventual purge rõ.
- Theo dõi trạng thái xóa mà không tái phát nội dung thô.
- Không tái tạo record đã xóa khi một queue message cũ được re-driven; dùng version/tombstone checks.

**Delete là workflow xuyên hệ thống**, không chỉ một câu `DELETE` trên bảng chính.

## 46. Monitoring: cảnh báo trước khi hệ thống tích lũy vô hạn

Các chỉ số hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `raw_ingest_bytes_total` | Tổng bytes tiếp nhận theo service/tenant |
| `raw_rejected_over_limit_total` | Requests bị chặn vì vượt cap |
| `raw_objects_current` | Số objects còn sống |
| `raw_bytes_current` | Bytes còn trong restricted store |
| `raw_oldest_age_seconds` | Bản raw lâu nhất vượt TTL chưa? |
| `raw_ttl_delete_attempts_total` | Nỗ lực cleanup |
| `raw_ttl_delete_failures_total` | Tỷ lệ cleanup lỗi |
| `raw_deletion_backlog` | Records `DELETING` kẹt hoặc chờ |
| `quota_reservations_stale` | Reservations không finalize |
| `dlq_oldest_age_seconds` | DLQ quá hạn |
| `log_rejected_payload_total` | Log collector từ chối raw fields |
| `raw_access_denied_total` | Truy cập raw store bị từ chối |

**Không dùng nguyên user input, full URL, request body hay filename làm metric labels.** Điều đó gây cardinality explosion và có thể lộ dữ liệu nhạy cảm.

Alerts nên phản ánh thresholds theo policy, ví dụ raw object vượt TTL đáng kể, deletion backlog tăng hoặc quota reservation stale. Không dựa vào một alert để thay scheduled cleanup.

## 47. Lỗi vận hành cần dự liệu khi xử lý raw payload

| Lỗi | Hành vi an toàn mong đợi |
| --- | --- |
| Gateway chặn body quá lớn | Không parse/lưu và không echo raw |
| App parser lỗi cú pháp | Trả safe error, không raw stack |
| DB write fail sau quota reservation | Rollback/reconcile reservation |
| Object upload fail giữa chừng | Không publish, cleanup partial |
| Service crash trước khi ghi metadata | Scan/reconcile orphan object |
| Scan worker timeout | File vẫn quarantine, không READY |
| Queue retry vô hạn | Có max attempts/age rồi DLQ bounded |
| DLQ đầy | Backpressure/controlled failure |
| Legal hold áp gần lúc purge | Thứ tự/atomicity được kiểm chứng |
| Delete object fail | Retry idempotently, log metadata |
| Backup retention còn dữ liệu | Báo đúng phạm vi xóa, không tuyên bố purge hoàn toàn |
| Cache chứa record bị revoke | API/AuthZ chặn và invalidation |
| Public URL tới raw snapshot | Không phục vụ anonymous bytes |
| Log vendor thu thập raw payload | Redaction/disable capture |
| AI index vẫn giữ tài liệu đã xóa | Delete propagation/reconciliation |

**Failure path không được mặc định “giữ raw đến khi có người sửa tay”** mà thiếu deadline, owner và giới hạn rõ.

## 48. Thiết kế test matrix theo ba chiều size, volume và time

Một bộ test chỉ thử input dài hơn `maxLength` một ký tự là chưa đủ.

Các dimension cần kết hợp:

| Chiều | Giá trị đại diện | Mục tiêu |
| --- | --- | --- |
| **Size** | Dưới, đúng, vượt byte cap | Hard reject trước parse/store |
| **Field length** | ASCII, emoji, combining Unicode | Đếm đúng units |
| **Item count** | 0, 1, max, max+1 | Không tạo batch vô hạn |
| **Volume** | Nhiều requests song song | Quota atomic và concurrency |
| **Time** | Chưa hết hạn, đúng TTL, quá TTL | Xóa đúng lúc và idempotent |
| **Authorization** | Owner, khác tenant, anonymous | Không đọc raw ngoài quyền |
| **Failure** | Disk full, DB outage, retry/crash | Không orphan/public object |
| **Output context** | HTML, SQL, CSV, log, AI | Không diễn giải raw như code |
| **Recovery** | DLQ re-drive, legal hold release | Không tái tạo bản đã delete |
| **Observability** | Body quá dài, secret input | Không log/echo payload |

### Ba nhóm bất biến

1. **Tài nguyên:** Dữ liệu raw không vượt bytes/count/age đã định trong điều kiện kiểm thử phù hợp.
2. **Quyền:** Một raw snapshot không bị người không có quyền đọc, replay hoặc export.
3. **Ngữ cảnh:** Raw/saved text khi dùng lại không bị interpreter xử lý như lệnh/script/template.

**Một test pass ở quota không chứng minh an toàn injection**. Cần test cả sink behavior.

## 49. Vitest/Supertest: request body vượt giới hạn không được lưu

Ví dụ kiểm thử một Express app có parser limit 1 KiB cho endpoint test. Test dùng dữ liệu giả, không chứa PII hoặc secrets.

```javascript
import express from "express";
import request from "supertest";
import { describe, expect, it, vi } from "vitest";

function makeApp(saveNote) {
  const app = express();
  app.use(express.json({ limit: "1kb" }));

  app.post("/api/notes", async (req, res, next) => {
    try {
      await saveNote(req.body);
      res.sendStatus(201);
    } catch (error) {
      next(error);
    }
  });

  app.use((err, _req, res, next) => {
    if (err?.type === "entity.too.large") {
      return res.status(413).json({ code: "BODY_TOO_LARGE" });
    }
    next(err);
  });

  return app;
}

describe("bounded JSON ingestion", () => {
  it("không gọi persistence khi body lớn hơn cap", async () => {
    const saveNote = vi.fn();
    const app = makeApp(saveNote);

    const response = await request(app)
      .post("/api/notes")
      .send({ body: "a".repeat(2 * 1024) });

    expect(response.status).toBe(413);
    expect(saveNote).not.toHaveBeenCalled();
    expect(JSON.stringify(response.body)).not.toContain(
      "a".repeat(100)
    );
  });

  it("chấp nhận JSON nhỏ qua body parser", async () => {
    const saveNote = vi.fn().mockResolvedValue(undefined);
    const app = makeApp(saveNote);

    const response = await request(app)
      .post("/api/notes")
      .send({ body: "ok" });

    expect(response.status).toBe(201);
    expect(saveNote).toHaveBeenCalledTimes(1);
  });
});
```

**Giới hạn của fixture:** Test minh họa body parser không được thay bởi một middleware/route khác trong production. Nó không bao gồm schema validation, AuthN/AuthZ, quota, decompression. Các integration tests thật phải có thêm các lớp này.

### Những case HTTP cần thêm

- Request không khai báo `Content-Length`.
- Chunked transfer và body vượt cap.
- `Content-Encoding` được chấp nhận/từ chối theo policy.
- JSON deeply nested, arrays quá nhiều items.
- Wrong type, unknown properties, duplicate keys nếu cần reject.
- Raw body chứa UTF-8 invalid sequences theo decoder policy.
- Parser bị lỗi không echo raw body vào error response hoặc logs.

## 50. Pytest: bounded read thực sự dừng khi quá số bytes

Dùng `read_bounded` tại mục 29:

```python
from io import BytesIO

import pytest

# from app.raw_ingest import read_bounded, PayloadTooLarge

def test_under_limit():
    value = read_bounded(BytesIO(b"abc"), limit=3)
    assert value == b"abc"

def test_empty_body():
    assert read_bounded(BytesIO(b""), limit=4) == b""

def test_excess_one_byte():
    with pytest.raises(PayloadTooLarge):
        read_bounded(BytesIO(b"abcd"), limit=3)

def test_binary_payload_with_null():
    assert read_bounded(BytesIO(b"a\x00b"), limit=3) == b"a\x00b"

def test_large_stream_is_rejected_without_storing_all():
    stream = BytesIO(b"x" * 1024)
    with pytest.raises(PayloadTooLarge):
        read_bounded(stream, limit=64)
    assert stream.tell() <= 65
```

Test cuối xác nhận helper chỉ đọc tối đa **limit+1 bytes** từ source trong ví dụ, không cấp phát cả body 1024 bytes.

**Không suy test này chứng minh HTTP server không buffer request trước đó.** Khi tích hợp ASGI/WSGI framework, test HTTP boundary thật và gateway limits riêng.

## 51. Go httptest: reject body quá cap trước persistence

Với `PostNote` ở mục 30:

```go
package api

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func executePost(body string) *httptest.ResponseRecorder {
    req := httptest.NewRequest(
        http.MethodPost,
        "/api/notes",
        strings.NewReader(body),
    )
    req.Header.Set("Content-Type", "application/json")

    recorder := httptest.NewRecorder()
    PostNote(recorder, req)
    return recorder
}

func TestRejectOversizeBody(t *testing.T) {
    payload := "{\"title\":\"t\",\"body\":\"" +
        strings.Repeat("x", 40*1024) + "\"}"
    response := executePost(payload)
    if response.Code != http.StatusRequestEntityTooLarge {
        t.Fatalf("expected 413; got %d", response.Code)
    }
}

func TestRejectOversizeField(t *testing.T) {
    payload := "{\"title\":\"" +
        strings.Repeat("x", 513) + "\",\"body\":\"ok\"}"
    response := executePost(payload)
    if response.Code != http.StatusUnprocessableEntity {
        t.Fatalf("expected 422; got %d", response.Code)
    }
}

func TestAcceptSmallBody(t *testing.T) {
    response := executePost("{\"title\":\"t\",\"body\":\"ok\"}")
    if response.Code != http.StatusAccepted {
        t.Fatalf("expected 202; got %d", response.Code)
    }
}
```

`PostNote` ở mục 30 **chưa có persistence**. Trong dự án thật, truyền repository mock vào handler và assert **không có write khi 413/422**.

Test thêm `Content-Type`, chunked/no-length, malformed Unicode và duplicate keys theo contract. Go `encoding/json` có behavior riêng; `DisallowUnknownFields` không chặn mọi ambiguity của duplicate properties.

## 52. Quota concurrency test: hai requests không cùng vượt trần

Một acceptance test cho tenant có quota 100 bytes:

```text
Given tenant A used=90, reserved=0, quota=100
When request R1 reserve 8 và request R2 reserve 8 song song
Then chỉ một reservation thành công
And tổng used + reserved <= 100
And request bị từ chối không tạo object/counter side effects
And retry/cleanup không double-release quota
```

Triển khai integration test với **database isolation/transactions thật**, không chỉ mock một biến trong memory. Cần kiểm tra:

- Cả hai requests chạy đồng thời.
- Row lock/atomic conditional update hiệu lực.
- Một request fail giữa ghi object và finalize DB.
- Worker crash làm reservation stale.
- Một request retry mang cùng idempotency key.
- Cùng tenant có nhiều server instances.
- Khác tenant không bị share quota/ID namespace.
- Có cảnh báo khi negative balances hoặc over-quota xuất hiện do bug.

**Quota reservation phải là state machine có thể recover**, không phải một phép cộng trừ thiếu idempotency.

## 53. TTL cleanup integration: quá hạn, legal hold và worker crash

Tạo các fixtures trong test DB/object store:

| Fixture | Status | Expiry | Hold | Kỳ vọng |
| --- | --- | --- | --- | --- |
| A | ACTIVE | 1 giờ trước | False | Được claim/xóa |
| B | ACTIVE | 1 giờ sau | False | Không xóa |
| C | QUARANTINED | 2 ngày trước | False | Được claim/xóa |
| D | ACTIVE | 1 tháng trước | True | Không xóa |
| E | DELETING | 1 tháng trước | False | Recovery/reconcile |
| F | DELETED | 1 tháng trước | False | Idempotent no-op |

### Test quy trình

1. Chạy cleanup job có clock giả định/test clock.
2. Assert A, C không còn bytes sau khi workflow hoàn tất.
3. Assert B, D còn nguyên object theo policy.
4. Assert E được recovery nếu lease timeout; không kẹt mãi.
5. Chạy job lần hai: không xóa nhầm object khác/tenant khác.
6. Simulate storage delete timeout và retry.
7. Race giữa legal hold và claim/delete được xử lý đúng semantics.
8. Nếu object store bật versioning, verify cả lifecycle các versions theo hợp đồng.
9. Các logs của cleanup chỉ ghi IDs, counts, outcomes; không có raw payload.

**TTL không thực thi chính nó.** Test phải có scheduler/worker/lifecycle rules và một cách xác nhận bytes đã biến mất ở storage có thẩm quyền.

## 54. Stored injection regression: đọc lại từ DB phải an toàn

Một integration test nên tạo raw text có cú pháp giống HTML rồi đưa qua **cùng đường read + render** của hệ thống:

```javascript
import { test, expect } from "@playwright/test";

test("stored note remains text in admin UI", async ({ page }) => {
  // Fixture đã seed note có body:
  // '<span id="unexpected-markup">hello</span>'
  await page.goto("/admin/notes/test-fixture");

  const note = page.locator("[data-testid='note-body']");
  await expect(note).toContainText(
    '<span id="unexpected-markup">hello</span>'
  );

  await expect(page.locator("#unexpected-markup")).toHaveCount(0);
});
```

Tương tự, test saved filters được bind tại SQL layer, CSV export không tự thực thi formula trong spreadsheet viewers mục tiêu, logs được encode như text trong dashboard và AI/tool không nhận quyền từ nội dung raw.

**Stored data không đáng tin chỉ vì fixture đã được DB seed**, và **không có alert popup** chưa chứng minh không có DOM structure/data exposure.

## 55. Access-control tests cho raw snapshots

Một restricted raw store cần ma trận:

- Owner/tenant được phép theo policy.
- User cùng tenant nhưng không có role forensic/debug phù hợp.
- User tenant khác.
- Anonymous caller.
- Internal service với quyền chỉ đọc metadata.
- Cleanup service chỉ được delete theo scope.
- Admin được audit nhưng không được download raw nếu quyền không bao gồm raw access.

Kỳ vọng:

1. Không có direct public object URL.
2. API raw download kiểm tra authentication và object-level AuthZ.
3. Signed URL chỉ cấp cho principal được phép, TTL ngắn.
4. Service account chỉ có IAM policy cần thiết.
5. Tenants không lẫn cache/metadata.
6. Audit ghi ai, khi nào, mục đích truy cập; không log raw body.
7. Raw snapshot đã `DELETED` hoặc `DELETING` không được phục vụ theo policy.
8. Legal hold không tự cấp quyền đọc raw cho mọi admin.
9. Quyền revoke không làm API cấp URLs mới.
10. Không có đường preview/log viewer bypass authorization.

**Storage private khác business data read**: đôi khi một user được xem note đã xử lý nhưng không được xem original raw webhook payload.

## 56. Case study: dịch vụ tích hợp webhook đa tenant

Một nền tảng SaaS nhận hàng triệu webhook đơn hàng và hóa đơn.

### Thiết kế ban đầu

- Gateway giới hạn `Content-Length` nhưng app nhận chunked body không giới hạn.
- Mọi raw body được lưu vào cột JSON và ghi full request trong logs.
- Mỗi webhook được copy sang queue và retry không giới hạn.
- DLQ không có TTL.
- Dashboard admin dùng `innerHTML` để xem raw payload “nhanh”.
- Replay tool đọc `callbackCommand` từ payload rồi ghép thành shell/SQL string.
- Không có quota per tenant, backup giữ raw nhiều năm.
- Người dùng xóa integration nhưng các payload vẫn còn ở search/logs.
- Tests chỉ kiểm chữ ký hợp lệ và update nghiệp vụ happy path.

### Hệ quả

1. Disk/index/log storage tăng theo traffic mà không có giới hạn.
2. Một compromised integration account gây resource exhaustion bằng traffic hợp lệ về schema.
3. Chữ ký source không chứng minh fields an toàn khi đưa vào interpreter khác.
4. Admin dashboard trở thành điểm stored XSS.
5. Replay tool có thể tạo **second-order command/SQL injection**.
6. Xóa dữ liệu không bao quát DLQ, backups, logs và indices.
7. Khó truy vết điều gì là evidence thật so với bản sao không có provenance.

### Thiết kế cải tiến

1. Gateway và app cùng áp byte cap + rate/concurrency limits.
2. Verify signature trên bounded raw bytes, không parse/reserialize trước HMAC.
3. Parse/schema, idempotency và authorization theo tenant/resource.
4. Business DB chỉ giữ fields cần nghiệp vụ; audit giữ event ID/hash/outcome.
5. Optional raw snapshot chỉ cho một tập sự kiện cần điều tra, có TTL/purpose/ACL.
6. Queue mang bounded event DTO hoặc opaque object key.
7. Retry có max attempts/age; DLQ có quota, retention và owner.
8. Per-tenant reservation quotas atomic, reconciliation khi crash.
9. Admin viewer hiển thị payload **như text**, không `innerHTML`.
10. Replay tooling chỉ gọi typed service APIs, không eval/shell concatenation.
11. Cleanup job xóa raw snapshots, cùng propagation tới cache/index theo policy.
12. Log redaction/metrics thay full bodies; quyền xem logs tách quyền nghiệp vụ.
13. Test quotas dưới concurrency, TTL/hold/recovery và stored injection.
14. Sao lưu/khôi phục dữ liệu có quy trình retention riêng và báo đúng phạm vi xóa.

```mermaid
flowchart TD
    A[External webhook] --> B[Gateway + byte cap]
    B --> C[Signature + schema + replay protection]
    C --> D[Authorized business state]
    D --> E[DB minimal fields]
    D --> F[Bounded queue]
    C --> G[Optional restricted raw snapshot]
    G --> H[TTL + access audit + delete]
    F --> I[Typed consumer + safe sink]
    E --> J[Admin/API]
    I --> J
    J --> K[Contextual HTML/CSV/JSON rendering]
```

**Thay đổi cốt lõi:** Raw bytes được giữ khi cần và trong hạn mức; giao diện đọc và các tác vụ replay vẫn phải tuân theo authorization + safe sink policies.

## 57. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Một request nhỏ nên lưu mãi cũng không sao.” | Tổng volume, copies, backups, retention mới quyết định chi phí |
| “Có `maxLength` là không thể DoS.” | Còn rate, concurrency, arrays, retries, downstream work |
| “Chỉ cần TTL là đủ.” | TTL không thay body cap, quota hoặc cleanup worker |
| “Dữ liệu ở DB đã được validate nên trusted.” | Dùng lại ở HTML/SQL/shell/AI vẫn cần phòng vệ ngữ cảnh |
| “HTML-encode trước DB là an toàn hơn.” | Trộn dữ liệu với presentation, double encoding và sai sink |
| “Webhook signed nên payload an toàn cho mọi phép xử lý.” | Signature chứng minh nguồn/tính toàn vẹn, không phân quyền fields |
| “Để debug thì log full request body.” | Dễ lộ PII/secrets, log amplification và retention drift |
| “Truncate token trước log là anonymization.” | Prefix token vẫn có thể nhạy cảm |
| “Lưu hash thì chắc chắn vô danh.” | Low-entropy input có thể bị đoán |
| “Delete row là xóa toàn bộ dữ liệu.” | Còn cache, DLQ, object versions, exports và backups |
| “Legal hold đồng nghĩa mọi admin đọc được raw.” | Hold giữ dữ liệu, không cấp thêm quyền đọc |
| “Đặt quota per request ngăn flood.” | Cần tenant total quota và rate/concurrency |
| “Check quota bằng SELECT rồi INSERT đủ.” | Có race, cần atomic reservation |
| “Queue là internal nên event đáng tin.” | Consumer vẫn phải validate và enforce policy |
| “DLQ là nơi lưu vĩnh viễn để xử lý sau.” | Cần quota, owner, max age, cleanup |
| “Signed URL là public/private theo tên bucket.” | Cần IAM, TTL, scope và policy thực |
| “Raw HTML trong admin dashboard không đáng ngại.” | Admin XSS có thể nghiêm trọng hơn |
| “CSV writer đã quote nên không có formula risk.” | Spreadsheet formula interpretation là lớp riêng |
| “Token limit chặn prompt injection.” | Trust/tool authority độc lập với độ dài |
| “Không có popup nghĩa không có stored XSS.” | DOM injection/data leakage có thể không tạo popup |
| “Autoscaling giải quyết mọi input volume.” | Chi phí, quotas và downstream bottlenecks vẫn tồn tại |
| “Không cần test cleanup nếu đã có expires_at.” | Worker/lifecycle có thể fail hoặc kẹt |
| “Không có raw data thì không điều tra được.” | Có thể dùng minimal audit/hash/correlation hoặc snapshot có TTL |
| “Muốn giữ toàn bộ raw cho tương lai là an toàn.” | Không có purpose/retention tạo thêm rủi ro và chi phí |

## 58. Quy trình ra quyết định: có cần giữ raw data không?

Mỗi khi thêm một pipeline/field mới, có thể dùng cây quyết định:

```mermaid
flowchart TD
    A[Có dữ liệu ngoài mới] --> B{Cần exact raw bytes để verify, audit, replay?}
    B -->|Không| C[Parse + validate + lưu business fields tối thiểu]
    B -->|Có| D{Có purpose, owner và retention rõ?}
    D -->|Không| E[Không lưu raw; yêu cầu thiết kế lại]
    D -->|Có| F[Đặt item cap + tenant quota + TTL]
    F --> G[Restricted encrypted storage + AuthZ]
    G --> H[Metadata + deletion/recovery workflow]
    C --> I[Safe output theo sink]
    H --> I
    I --> J[Regression tests + monitoring]
```

### Những câu hỏi nên trả lời trước khi triển khai

1. **Mục đích:** Dữ liệu raw giải quyết nhu cầu nào mà metadata/parsed data không đáp ứng?
2. **Đơn vị:** Cần raw bytes, parsed JSON, text nguyên nghĩa hay snapshot có checksum?
3. **Dung lượng:** Max một item, một batch, một tenant, toàn hệ thống?
4. **Thời gian:** Retention, TTL và trigger delete là gì?
5. **Người truy cập:** Ai có quyền xem raw, export, replay, tạo/gỡ hold?
6. **Tài nguyên:** CPU/memory/disk/DB/index/log/backup phát sinh thế nào?
7. **Hành vi lỗi:** DB fail, queue fail, crash, disk full, legal hold race, retry?
8. **Phân phối:** Có object URL, email, report hoặc admin viewer mới không?
9. **Security sinks:** Khi đọc lại sẽ đi vào HTML, SQL/NoSQL, shell, CSV, template, AI tool?
10. **Kiểm chứng:** Test nào chứng minh không lưu quá cap/TTL và không lộ thông tin ngoài quyền?

### Tiêu chí chấp nhận một tính năng lưu raw

Một thay đổi nên có thể chứng minh:

- Không cần lưu raw thì **không lưu**.
- Nếu cần lưu, chỉ lưu cho purpose có owner và thời hạn.
- Per-item/per-tenant limits có thể bị kiểm thử ở boundary thực.
- Không lưu thêm bản sao vô hạn ở logs, traces, queues hay exports.
- Người không có quyền không thể xem/replay raw.
- Raw data không được coi là trusted ở bất kỳ output sink nào.
- Cleanup, reconciliation và metrics xử lý được thất bại, không chỉ happy path.

## 59. Checklist review “Không lưu raw data vô hạn”

### Ingestion và tính đúng đắn

- [ ] Đã xác định raw inputs và những người/hệ thống có thể điều khiển nội dung?
- [ ] Có phân biệt request bytes, parsed data, business records, audit metadata?
- [ ] Có hard HTTP body cap bằng bytes **thực đọc**, không chỉ `Content-Length`?
- [ ] Nếu hỗ trợ compression, có inflated-size/time limits?
- [ ] Parser có depth/token limits và schema có field/array/object constraints?
- [ ] Có timeout, rate và concurrency limits cho từng endpoint/tenant?
- [ ] Đã phân biệt UTF-8 bytes, Unicode code points và DB units khi đặt limits?
- [ ] Không silently truncate IDs, credentials, permission labels hoặc signed values?
- [ ] Có schema/field allowlist thay vì lưu nguyên mọi JSON properties?
- [ ] Raw bytes chỉ được giữ trong memory khi cần xác minh chữ ký/xử lý cụ thể?

### Lưu trữ, quota và vòng đời

- [ ] Mỗi raw snapshot có purpose/owner/retention và data classification?
- [ ] Business tables không mặc định giữ full HTTP/webhook payload?
- [ ] Có per-item size cap, object count và per-tenant total byte quota?
- [ ] Quota reservation/finalization atomic và idempotent khi requests đồng thời?
- [ ] Có retry/recovery khi DB write/object write thất bại giữa chừng?
- [ ] Restricted raw store tách khỏi public assets và default admin viewer?
- [ ] Object keys do server cấp; không lấy filename/tenant path trực tiếp từ client?
- [ ] Có encryption/access policy và service IAM least privilege?
- [ ] Có `expires_at`/TTL và worker/lifecycle thực thi xóa?
- [ ] Cleanup chạy theo batches, có lease/reconciliation và không kẹt `DELETING`?
- [ ] Legal hold có authorization, audit và race handling rõ?
- [ ] Đã hiểu backup/replica/versioning retention khi xóa?
- [ ] Quarantine/temporary files có riêng TTL và size quota?
- [ ] Queue/retry/DLQ có message cap, age cap, count/bytes quotas?
- [ ] Khi xóa record, có policy với cache/index/vector store/CDN/export?
- [ ] Không tái tạo dữ liệu đã delete khi re-drive event cũ?

### Log, observability, privacy

- [ ] Logs không mặc định chứa raw bodies, secrets, cookies hoặc Authorization headers?
- [ ] Validation errors không echo nguyên offending value?
- [ ] Tracing/APM và analytics chỉ giữ fields được allowlist và redaction?
- [ ] Log viewer render raw text với output encoding, không `innerHTML`?
- [ ] Metrics không dùng raw user fields làm labels/cardinality keys?
- [ ] Audit events ghi IDs, actor, outcome, reason code thay vì full payload?
- [ ] Nếu có forensic snapshot, quyền truy cập và export riêng được kiểm toán?
- [ ] Retention policy không bị bypass bởi logging/monitoring vendors?

### Injection prevention và quyền truy cập

- [ ] Dữ liệu trong DB/cache/queue vẫn được xem là **untrusted** khi dùng lại?
- [ ] HTML/email/admin UI dùng text encoding hoặc sanitizer được duyệt?
- [ ] SQL/NoSQL dùng bound params/typed query builders, không ghép raw values?
- [ ] Dynamic sort/filter/table/column names có allowlist constant mapping?
- [ ] Shell gọi fixed executable + argv, không nối raw command string?
- [ ] CSV/export có format escaping và spreadsheet formula policy?
- [ ] File paths dùng server-generated keys, không raw filename traversal?
- [ ] URL redirects/SSRF có URL parsing/scheme/host policy riêng?
- [ ] Template/expression không compile raw input như source có quyền?
- [ ] Prompt/AI tool workflow giữ trust boundary, không cấp quyền từ raw docs?
- [ ] AuthN/AuthZ dùng principal/tenant đã xác minh, không tin raw `tenantId` field?
- [ ] Read raw snapshot có object-level permission và không có public URL?
- [ ] Signed URL scope và TTL phù hợp, không log raw signed URLs?
- [ ] Legal hold không tự cấp quyền đọc cho tất cả admin?

### Kiểm thử và vận hành

- [ ] Có tests dưới/đúng/vượt per-item cap, field limits, max batch?
- [ ] Có HTTP tests chunked/no Content-Length và compressed body?
- [ ] Có tests quota đồng thời, stale reservation, crash và retry?
- [ ] Có tests TTL vừa hết, chưa hết, legal hold và recovery `DELETING`?
- [ ] Có tests deletion propagation tới cache/index/queue/object versions?
- [ ] Có tests unauthorized/cross-tenant raw snapshot access?
- [ ] Có tests stored/reflected/second-order injection trên từng output sink?
- [ ] Có tests parser malformed input không gây write hoặc lộ raw errors?
- [ ] Có tests raw bytes verify signature nhưng không được log/lưu vô hạn?
- [ ] Có monitoring oldest age, bytes, quota usage, DLQ backlog, delete failures?
- [ ] Có alert/reconciliation khi dữ liệu vượt retention hoặc quota?
- [ ] Có quy trình re-evaluate policies khi thêm consumer, export hoặc AI integration?

## 60. Ghi nhớ

**Không lưu raw data vô hạn** là một quyết định kiến trúc về cả **kích thước, số lượng, số bản sao và thời gian tồn tại** của dữ liệu chưa tin cậy. Trong Application Security, dữ liệu thô không chỉ làm tăng chi phí và nguy cơ rò rỉ; nó còn có thể tạo **stored/second-order injection** khi được lấy từ DB, queue hoặc log rồi diễn giải như cú pháp ở một sink mới.

Những điểm cần giữ:

1. **Giới hạn từ đầu vào:** Body bytes, JSON depth, field length, array count, rate và concurrency.
2. **Lưu đúng dữ liệu cần thiết:** Business fields/metadata có schema thay vì full raw payload ở mọi hệ thống.
3. **Nếu bắt buộc giữ raw:** Có purpose, owner, per-item/tenant quota, restricted access và TTL.
4. **Không nhân bản vô hạn:** Logs, tracing, queues, DLQ, object versions, search indexes và backups phải có policy riêng.
5. **Xóa có thể phục hồi:** Atomic state transitions, bounded batch cleanup, retry/idempotency, legal hold và reconciliation.
6. **Đã lưu không thành trusted:** Cùng một string đọc lại từ DB vẫn phải được HTML-encode, SQL-bind, CSV-protect hoặc truyền qua tool policy đúng ngữ cảnh.
7. **Phân quyền từng thao tác:** Khả năng đọc business record không mặc định bao gồm quyền xem raw webhook, forensic snapshot hoặc replay payload.
8. **Không cắt dữ liệu quan trọng:** IDs, tokens, signatures và authorization fields phải được validate theo contract; không truncate âm thầm.
9. **Kiểm thử cả failure paths:** Byte caps, quotas đồng thời, TTL/crash, cache stale, cross-tenant access và second-order sinks.
10. **Giám sát toàn vòng đời:** Đo bytes/count/oldest age/cleanup failures mà không biến raw input thành metric label hoặc log content.

**Bất biến quan trọng nhất:** **Dữ liệu từ nguồn chưa tin cậy chỉ được giữ trong phạm vi kích thước, mục đích, thời hạn và quyền đã xác định. Việc một bản raw đã được lưu, xác minh chữ ký hay xuất hiện trong hệ thống nội bộ không bao giờ tự cấp quyền cho nó điều khiển SQL, HTML, shell, template, log hoặc công cụ AI khi được sử dụng lại.**









