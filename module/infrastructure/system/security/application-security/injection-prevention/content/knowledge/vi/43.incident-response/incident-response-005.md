# Preserve evidence — bảo toàn chứng cứ khi ứng phó sự cố injection

> **Chương:** Incident response  
> **Bài học:** Preserve evidence  
> **Mô-đun:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Trọng tâm:** Giữ nguyên dấu vết có thể kiểm chứng về sự cố injection trong ứng dụng, API, database, máy chủ, trình duyệt và AI/tool workflow. Nội dung bao quát SQL/NoSQL injection, OS command injection, LDAP/XPath, template injection, XSS và prompt injection; tập trung vào tính toàn vẹn, nguồn gốc, tính liên tục, bảo vệ riêng tư và khả năng tái dựng dòng thời gian.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **preserve evidence** trong incident response và sự khác biệt giữa **phát hiện, thu thập, bảo quản, phân tích, báo cáo và xóa/hủy** chứng cứ.
2. Phân biệt **dữ liệu dễ mất (volatile)** với **dữ liệu bền vững**, ưu tiên thu thập phù hợp mà không gây thêm tác động lên hệ thống đang bị xâm nhập.
3. Xây dựng danh mục chứng cứ từ WAF/CDN, load balancer, application, container, host, database, object storage, queue, browser, CI/CD, IAM và tool/LLM logs.
4. Tạo **chain of custody** và ghi ai đã xử lý vật chứng, khi nào, vì mục đích gì, chuyển cho ai và thay đổi gì.
5. Sử dụng **cryptographic hashes**, immutable/versioned storage và quyền truy cập hạn chế để kiểm tra toàn vẹn; biết giới hạn của hash.
6. Chuẩn hóa thời gian, request/session/trace IDs, đồng thời bảo toàn original timezone, clock skew và độ chính xác timestamp.
7. Thiết kế quy trình evidence collection không làm rò secrets/PII, không chạy lại payload, không làm tăng tác động của sự cố.
8. Phân biệt dữ liệu **chỉ quan sát** với kết luận về exploitability, execution, side effects hoặc exfiltration.
9. Áp dụng playbook có thể kiểm toán cho SQL/NoSQL, OS command, template, XSS, LDAP/XPath, stored injection và prompt injection.
10. Thiết kế kiểm thử, kiểm kê, bàn giao, retention và hậu kiểm để chứng cứ hữu ích cho forensic analysis, remediation và post-incident review.

## 1. Preserve evidence là gì?

**Preserve evidence** là tập hợp các biện pháp nhằm **giữ chứng cứ liên quan sự cố ở trạng thái có thể xác minh và truy nguyên**. Một chứng cứ hữu ích không chỉ chứa dữ liệu mà còn có thông tin chứng minh:

- Nó bắt nguồn từ hệ thống, thời điểm và quy trình nào.
- Ai thu thập, ai có quyền truy cập, ai đã xử lý hoặc chuyển giao.
- Nó được thu trước hay sau containment/restart/deploy.
- Những điều kiện, giới hạn hoặc sai lệch nào có thể ảnh hưởng kết luận.
- Bản gốc và bản dùng để phân tích có còn nguyên vẹn hay không.
- Có liên hệ được với timeline và các chứng cứ khác hay không.

Đối với injection, chứng cứ có thể là **request metadata, application trace, SQL audit event, process creation record, response status, file artifact, DOM snapshot, workflow/tool decision log**. Không phải mọi sự cố đều cần full disk image hay memory dump.

**Mục tiêu:** Bảo đảm thông tin dùng để quyết định và điều tra không bị mất, bị sửa, bị nhầm chủ thể hoặc bị giải thích vượt quá mức chứng cứ cho phép.

## 2. Bảo toàn không đồng nghĩa thu thập càng nhiều càng tốt

Thu quá ít có thể làm mất mốc thời gian, đường tấn công hoặc chứng cứ thay đổi dữ liệu. Thu quá nhiều có thể:

- Làm rò dữ liệu cá nhân, secret và tài liệu ngoài phạm vi.
- Tăng chi phí lưu giữ, truyền tải, phân tích và xử lý yêu cầu pháp lý.
- Tạo thêm bản sao nhạy cảm và mở rộng attack surface.
- Làm chậm containment, gây thiếu bộ nhớ hoặc I/O trên máy đang hoạt động.
- Dẫn tới việc nhân sự đọc/giải mã payload chưa được xử lý an toàn.
- Tạo nhiễu làm khó xác định dấu hiệu thực.

Cần xác định **phạm vi sự cố, giả thuyết cần kiểm chứng, nguồn chứng cứ cần thiết, thời gian retention và người có quyền truy cập**. Chọn dữ liệu tối thiểu nhưng đủ để tái dựng sự kiện.

> **Nguyên tắc:** Thu đúng chứng cứ, đúng thời điểm và đúng thẩm quyền; không tạo “hồ dữ liệu sự cố” thiếu quản trị.

## 3. Mục tiêu bảo mật của bảo quản chứng cứ

| Thuộc tính | Ý nghĩa | Ví dụ đối với injection |
| --- | --- | --- |
| **Integrity** | Dữ liệu không bị sửa mà không được ghi nhận | File log có hash khi nhập kho |
| **Authenticity/provenance** | Biết nguồn gốc và cách tạo chứng cứ | Audit stream từ gateway có danh tính hệ thống |
| **Completeness theo scope** | Phạm vi thu thập, khoảng trống được nêu rõ | Có đủ cửa sổ log từ trước đến sau nghi vấn |
| **Confidentiality** | Không lộ dữ liệu khi thu/lưu/chuyển | Raw HTTP body chứa PII được hạn chế |
| **Availability** | Chứng cứ còn truy cập được khi cần | Object storage có retention phù hợp |
| **Traceability** | Mọi lần thao tác được ghi | Chain-of-custody events |
| **Reproducibility** | Có thể xác minh bằng quy trình rõ | Hash, manifest, transform version |
| **Legal/organizational defensibility** | Thu thập đúng thẩm quyền và quy trình | Có approval, scope, retention/legal hold |

Một hash khớp giúp phát hiện **thay đổi byte** nhưng không tự chứng minh file xuất phát từ hệ thống nào hoặc chưa bị sửa **trước khi hash**. Cần nhiều lớp: nguồn đáng tin, timestamp, kiểm soát quyền và nhật ký thu thập.

## 4. Các giai đoạn xử lý sự cố và vị trí của preservation

```mermaid
flowchart LR
  A[Detect / alert] --> B[Triage + scope]
  B --> C[Preserve volatile evidence]
  C --> D[Acquire relevant artifacts]
  D --> E[Contain safely]
  E --> F[Analyze copies]
  F --> G[Eradicate / recover]
  G --> H[Verify + lessons]
  B -. ongoing collection .-> D
  E -. additional evidence .-> D
  I[AuthZ + privacy + chain of custody] --> C
  I --> D
  I --> F
```

Đây là mô hình khái niệm, **không phải thứ tự cứng trong mọi sự cố**. Nếu sự cố đang gây nguy hại tức thời hoặc rò dữ liệu đang diễn ra, đội ứng phó có thể phải **containment trước** một số bước forensic. Cần ghi lại hành động và tác động lên chứng cứ.

**Không trì hoãn cô lập hệ thống nguy hiểm chỉ để đạt bộ chứng cứ “hoàn hảo”.** Quyết định đánh đổi phải do incident commander/nhóm có thẩm quyền đưa ra theo mức độ ảnh hưởng.

## 5. Các câu hỏi mở đầu trước khi lấy chứng cứ

1. Sự kiện nào phát hiện đầu tiên? Cảnh báo có độ tin cậy ra sao?
2. Hệ thống/service/tenant/user nào có thể bị tác động?
3. Giả thuyết injection là SQL/NoSQL, command, template, XSS hay prompt injection?
4. Đã biết **entry point** và **sink** nào, hay chỉ có tín hiệu ban đầu?
5. Có hoạt động độc hại đang tiếp diễn, cần containment gấp?
6. Dữ liệu nào sắp mất khi request kết thúc, process restart hoặc pod bị thay?
7. Time window nào cần giữ? Clock của các hệ có sai lệch không?
8. Những logs/objects nào đang được retention hoặc rotation tự động?
9. Ai được phép truy cập tài khoản, host, container, tenant và dữ liệu?
10. Chứng cứ nào chứa secrets/PII hoặc thuộc khách hàng bên thứ ba?
11. Có snapshot/log export/forensic tooling được phê duyệt không?
12. Nếu một hành động thay hệ thống, ai ghi change và cách ảnh hưởng tới kết luận?

**Không dùng yêu cầu điều tra làm lý do tự vượt quyền truy cập dữ liệu.** Thu trong phạm vi được giao và ghi rõ phần không thể thu.

## 6. Incident timeline phải dựa trên sự kiện, không chỉ phỏng đoán

Một timeline tốt phân biệt:

- **Event time:** Thời điểm hành động thật sự xảy ra theo nguồn.
- **Ingestion time:** Thời điểm collector/SIEM nhận log.
- **Detection time:** Thời điểm rule/analyst phát hiện.
- **Preservation time:** Thời điểm bản chứng cứ được chụp/xuất.
- **Analysis time:** Thời điểm người điều tra rút kết luận.
- **Containment time:** Thời điểm rule/network/credential được thay đổi.
- **Recovery time:** Thời điểm system trở lại trạng thái mong muốn.

Ví dụ:

```text
2026-11-30T07:20:13.125Z  event: API request observed
2026-11-30T07:20:14.040Z  ingestion: alert collector receives event
2026-11-30T07:25:00Z      detection: investigation opened
2026-11-30T07:31:12Z      preservation: audit export captured
2026-11-30T07:35:00Z      containment: API key disabled
```

Đây là **mốc giả định**, không phải dữ liệu sự cố thật. Không tự điền một timestamp “chính xác tới millisecond” nếu nguồn chỉ có độ chính xác giây.

## 7. UTC, timezone, clock drift và thứ tự sự kiện

Chuẩn hóa thời gian sang UTC giúp correlation, nhưng phải giữ:

- Chuỗi timestamp gốc.
- Timezone offset hoặc tên timezone nếu biết.
- Độ chính xác timestamp do nguồn hỗ trợ.
- Nguồn sync clock, drift/skew ước lượng nếu có bằng chứng.
- Các mốc collector nhận và timestamp do application tự ghi.
- Thứ tự sequence/monotonic IDs nếu timestamp bằng nhau.

Ví dụ một log ghi `2026-11-30 14:20 +07:00` tương đương `2026-11-30T07:20:00Z`. Nếu không biết timezone của log, **không giả định** UTC rồi xếp thứ tự sự kiện như đã xác minh.

**Clock sai vài phút có thể làm sai kết luận “request A gây update B”**, nhất là trong hệ thống phân tán.

## 8. Dữ liệu volatile và thứ tự ưu tiên thu thập

| Nhóm | Ví dụ | Rủi ro mất |
| --- | --- | --- |
| Process state | Process tree, PID, command line đã redaction, open files | Process exit/restart |
| Network state | Connections, endpoints, NAT mappings | Connection đóng/TTL |
| Memory | Runtime memory, in-memory cache/tokens | Host/pod restart |
| Container/pod | Container ID, ephemeral filesystem, logs | Reschedule/recreation |
| Temporary storage | /tmp, temp uploads, decompressed artifacts | Auto-cleanup |
| Queue/job state | In-flight message, retries, dedup/acks | Ack, expiration |
| Session/token state | Revocation/expiry, active sessions | TTL/rotation |
| App/DB caches | Cached query/results/keys | Eviction |
| Streaming response | Partial bytes/events, request ID | Stream kết thúc |
| Cloud control plane | Short-retention audit/log feed | Rotation/retention |
| Long-lived storage | DB records, object versions, backups | GC/retention/deletion |

**Order of volatility** là một cách ưu tiên, không phải giấy phép thu memory từ bất cứ host nào. Memory acquisition có thể rất nhạy cảm, tác động mạnh tới hiệu năng và cần công cụ/nhân sự được phê duyệt.

## 9. Volatile không đồng nghĩa “lấy bản dump toàn bộ ngay”

Memory, network captures hoặc full filesystem images có thể chứa:

- Credentials/tokens.
- Dữ liệu khách hàng ngoài phạm vi.
- Secret keys và thông tin mật.
- Tài liệu đang xử lý của tenant khác.
- Thông tin từ phiên không liên quan.

Thứ tự phù hợp có thể là:

1. Ghi dấu mốc host/process/runtime.
2. Thu metadata ít xâm lấn trước.
3. Giữ nguồn logs/snapshots có retention thấp.
4. Đánh giá cần live response/memory capture không.
5. Xin phê duyệt và dùng quy trình công cụ forensic có xác thực khi cần.
6. Ghi tác động performance và khả năng thay đổi chứng cứ.
7. Truyền bản thu qua kênh bảo mật và hạn quyền.

**Thu memory là quyết định dựa trên mục đích và rủi ro**, không phải bước mặc định của mọi sự cố XSS hoặc validation error.

## 10. Tách bản gốc, bản thu thập và bản phân tích

Nên có ít nhất ba vai trò logic:

- **Original/source:** Nguồn dữ liệu hoặc hệ thống nơi sự kiện xảy ra.
- **Preserved artifact:** Bản sao/bundle đã thu, có metadata và hash, hạn chế chỉnh sửa.
- **Working copy:** Bản analyst dùng để tìm kiếm, redaction, parse và tạo timeline.

```mermaid
flowchart TD
  O[Original source system] -->|Authorized acquisition| P[Preserved artifact]
  P --> H[Hash + manifest + access controls]
  P -->|Verified working copy| W[Analysis workspace]
  W --> R[Derived report / indicators]
  R --> F[Findings with artifact references]
  X[Custody and audit ledger] --> P
  X --> W
  X --> R
```

Nếu cần tạo bản redacted để chia sẻ, giữ nguyên bản hạn chế quyền và ghi rõ:

- Bản phát hành đã bỏ field/đoạn nào.
- Ai quyết định redaction.
- Tool/version/transform và thời gian.
- Hash của **cả bản gốc và bản phát hành**.
- Người được phép xem từng loại.

**Không sửa trực tiếp preserved artifact để “làm sạch” payload.** Derived files phải tách biệt và truy nguyên được.

## 11. Chain of custody là gì?

**Chain of custody** là nhật ký liên tục thể hiện sự quản lý chứng cứ: ai thu, lưu, truy cập, bàn giao, phân tích hoặc thay đổi bản sao, tại đâu, khi nào, vì sao.

Những field tối thiểu thường gồm:

| Field | Mục đích |
| --- | --- |
| `case_id` | Sự cố/điều tra có thẩm quyền |
| `artifact_id` | Định danh riêng cho mỗi chứng cứ |
| `source_system` | Service/host/tenant/log stream |
| `collection_method` | Export API, snapshot, approved tool |
| `collector_id` | Người/service đã thu |
| `collected_at` | Timestamp + timezone/precision |
| `source_time_range` | Khoảng event time của chứng cứ |
| `original_location` | Nguồn logic, không leak secret |
| `hash_algorithm`/`hash_value` | Kiểm bytes của artifact |
| `storage_location` | Kho bảo quản có ACL |
| `transfer_log` | Bàn giao/nhập kho/xuất bản |
| `access_log` | Ai đã xem/xuất/sao chép |
| `classification` | Phân loại dữ liệu/PII |
| `limitations` | Missing data, skew, filtering |
| `retention_policy` | Lịch giữ hoặc legal hold |

Chain of custody tốt giúp **chứng minh quy trình**, nhưng không tự thay bằng chứng kỹ thuật về việc exploit đã xảy ra.

## 12. Manifest chứng cứ mẫu

Một manifest JSON **minh họa**:

```json
{
  "case_id": "IR-2026-0042",
  "artifact_id": "ART-0007",
  "source_system": "api-gateway-staging",
  "source_time_start": "2026-11-30T07:00:00Z",
  "source_time_end": "2026-11-30T07:30:00Z",
  "collected_at": "2026-11-30T07:35:00Z",
  "collector_id": "responder-17",
  "collection_method": "authorized_log_export",
  "original_format": "jsonl",
  "byte_length": 35124,
  "hash_algorithm": "SHA-256",
  "sha256": "example-placeholder-not-a-real-hash",
  "classification": "restricted",
  "custody_status": "preserved",
  "notes": "Test-only example; verify hash before relying on it."
}
```

Trường `sha256` là **placeholder minh họa**, không phải digest có thể xác minh. Trong môi trường thật phải ghi digest do tool tính từ bytes được thu.

Manifest cần được ký hoặc lưu vào audit/immutable store theo policy, nếu không attacker có thể thay **cả manifest lẫn artifact**. Ghi rõ hash xác minh được tính **trước hay sau** compression/encryption/export transform.

## 13. Cryptographic hash: dùng để xác minh byte integrity

SHA-256 hoặc digest cryptographic phù hợp có thể giúp:

1. Xác định bytes artifact tại lúc thu.
2. Kiểm bản truyền/upload có bị đổi không.
3. Kiểm working copy giống bản preserved ban đầu.
4. Nhận biết một lần export mới có thay đổi nội dung không.
5. Liên kết report với đúng artifact phiên bản cụ thể.

**Hash không tự đảm bảo authenticity** nếu máy nguồn bị compromise trước khi thu, nếu hash được lưu chung nơi attacker sửa được, hoặc nếu người thu không ghi rõ provenance.

Đối với object/log stream, cùng dữ liệu có thể được serialize lại khác thứ tự fields hoặc newline; digest của bytes sẽ khác dù semantic records giống nhau. **Ghi rõ byte representation và export tool/version**.

## 14. Ví dụ tính hash bằng công cụ dòng lệnh

Các câu lệnh dưới đây chỉ để minh họa **trên một bản export đã được phép thu**, không phải chỉ dẫn thao tác lên hệ thống production ngoài scope.

### Linux/macOS có `sha256sum`

```bash
sha256sum evidence-export.jsonl
```

Một số môi trường macOS có thể dùng `shasum -a 256` nếu `sha256sum` không có.

### Windows PowerShell

```powershell
Get-FileHash -LiteralPath ".\evidence-export.jsonl" -Algorithm SHA256
```

Chú ý:

- Ghi digest vào **manifest/tamper-resistant store** đáng tin.
- Khi transfer, tính hash lần nữa ở đích và so sánh exact value.
- Không log raw artifact contents ra terminal/session logs không cần thiết.
- Không thay evidence bằng file có cùng tên nhưng nội dung khác.
- Tách digest của archive và digest của từng file bên trong nếu cần.
- Không xóa bản gốc chỉ vì hash của working copy khớp.

**Hash là công cụ hỗ trợ chain of custody**, không phải toàn bộ chain of custody.

## 15. Acquisition record: một lần lấy chứng cứ phải có biên bản

Một record nên nêu rõ:

```text
Case: IR-2026-0042
Artifact: ART-0007
Source: API gateway audit stream
Scope: 2026-11-30 07:00–07:30 UTC
Collector: responder-17
Authority: Approved IR collection request
Method: Vendor audit export API / approved account
Tool version: Recorded
Filter: route=/api/search, test tenant
Export format: JSONL, original fields preserved
Original raw values: Restricted, not copied to ticket
Integrity: SHA-256 calculated on downloaded bytes
Storage: Protected evidence bucket, retention policy set
Known gaps: Proxy internal error events from 07:12–07:14 missing
Next handoff: Security analyst, working copy only
```

Đây là mẫu **tình huống giả**, không phải chứng cứ được thu trong cuộc trò chuyện này. Giá trị quan trọng nằm ở sự **rõ ràng về phạm vi, nguồn, giới hạn và người chịu trách nhiệm**.

## 16. Thu log từ WAF, CDN và reverse proxy

Đối với injection qua HTTP, ingress là nơi đầu tiên có thể ghi nhận request:

- Edge/CDN request ID và timestamp.
- WAF rule ID, action **allow/block/challenge/log-only**.
- HTTP method, normalized path, route ID.
- Client IP theo trusted proxy chain, nguồn `X-Forwarded-*`.
- Host, user agent và một số headers đã được giới hạn/chuẩn hóa.
- Response status/bytes/latency.
- Upstream origin và load balancer target.
- Rate limit/quota event.
- Dấu vết routing, redirects hoặc gateway-generated error response.

### Những câu hỏi cần ghi

1. WAF ở chế độ enforce hay chỉ monitor khi thấy dấu hiệu?
2. Event là raw request, normalized request hay decoded representation?
3. CDN/proxy có sửa path/query/header trước khi chuyển tới app không?
4. Có bị sampling khiến mất sự kiện liên quan không?
5. Log có phân biệt request **bị chặn tại edge** với request thật sự tới app không?
6. Log có raw query string chứa PII/secrets không?
7. Client IP đáng tin hay đến từ header người dùng tự khai?
8. Source/collector clock có chính xác, timezone có nhất quán không?

**WAF block event không chứng minh payload đã đến application sink.** Nó có thể chỉ là nỗ lực bị chặn hoặc false positive; kết luận cần log của tầng kế tiếp.

## 17. Application logs: giữ điều gì và tránh điều gì?

Application logs hữu ích khi có:

- Server-generated request/trace ID.
- Route/operation ID, build/deploy revision.
- Authenticated principal/tenant reference đã hạn chế quyền.
- Typed validation failure hoặc exception class.
- Middleware decision: accepted/rejected.
- Business operation outcome, commit/rollback.
- Safe database operation identifier, không phải raw query nếu không cần.
- Tool/action ID và authorization decision nếu có.
- Relative execution timing với clock metadata.

Không mặc định thu toàn bộ:

- `Authorization`/`Cookie` headers.
- Password, access token, OTP, API key, signed URLs.
- Raw POST body, form fields, file uploads.
- DB bind parameters, full query text có giá trị nhạy cảm.
- Full stack/error cause chứa secrets.
- HTML/template/LLM prompt contents không cần thiết.

**Structured logs bảo toàn cấu trúc tốt hơn nối chuỗi tùy ý**, nhưng cần xác minh logger có escape control characters, truncation/size cap và redaction chính xác.

## 18. Request ID, trace ID, session ID không thể thay nhau

Một hệ thống thường có nhiều identifier:

| Identifier | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| `edge_request_id` | Gắn request ở CDN/proxy | Không tự xác nhận end-user |
| `app_request_id` | Gắn một lần xử lý trong app | Có thể tạo mới mỗi retry |
| `trace_id`/`span_id` | Liên kết distributed traces | Không phải token cấp quyền |
| `session_id` | Liên quan phiên user | Có thể là secret, không log thẳng |
| `user_id`/`principal_id` | Chủ thể đã xác thực | Phải đến từ auth context đáng tin |
| `tenant_id` | Scope của dữ liệu | Phải verify với principal |
| `job_id`/`message_id` | Tác vụ async/queue | Cần correlation qua enqueue/ack |
| `operation_id` | Một nghiệp vụ có idempotency | Phân biệt request với side effect |

Attacker có thể tự gửi headers như `X-Request-ID` hoặc `X-User-ID`. Không nên coi raw client headers là danh tính đáng tin. Nếu gateway cho phép forwarded IDs, phải có policy **override/validation** và ghi provenance.

## 19. Database audit evidence cho SQL/NoSQL injection

Các nguồn có thể gồm:

- DB audit logs về session, statement type và principal/service account.
- Query identifiers, normalized fingerprints.
- Connection metadata, application name, transaction ID.
- Query start/finish time, rows affected hoặc failure code nếu có.
- Transaction begin/commit/rollback theo DB hỗ trợ.
- Schema/index permission errors.
- DB changes từ CDC/binlog/WAL/audit trail trong phạm vi được phê duyệt.
- Snapshot/version trước và sau mốc nghi vấn.
- Query plan/version nếu thật sự liên quan và quyền cho phép.

Không mặc định statement text hay bind values được ghi đầy đủ. Trong nhiều hệ thống, audit logging có sampling, truncation, parameter redaction hoặc không bao phủ mọi operation.

### Giới hạn

**Query observed** khác **query successfully executed**, và **query executed** khác **sensitive rows returned/modified**. Cần kết hợp driver result, transaction outcome và các event hậu quả.

## 20. Khi có nghi vấn SQL injection: bảo toàn query shape

Một dấu hiệu mạnh hơn raw WAF alert là:

```text
Untrusted query param
  → application constructs dynamic SQL statement
  → database driver receives altered statement shape
  → execution result/exception
```

Chứng cứ cần thu trong scope:

1. Request metadata đã xác minh qua gateway/app.
2. Build/revision code và query builder callsite.
3. App tracing hoặc IAST data flow nếu đã bật.
4. DB audit event với statement **shape/fingerprint**.
5. Parameterization evidence (query template vs bound values).
6. Transaction ID và outcome.
7. Row impact/differences nếu có, qua audited query hoặc snapshot.
8. Những tài khoản/DB permissions có hiệu lực thời điểm đó.
9. Time drift và log coverage gaps.
10. Firewall/egress/detection decisions theo timeline.

**Không chạy lại raw input đáng ngờ trên production chỉ để lấy query log đẹp hơn.** Reproduction phải trong isolated environment và dùng synthetic data.

## 21. NoSQL injection: log query structure nhưng bảo vệ giá trị

NoSQL query có thể được biểu diễn thành JSON object với operators. Một event forensic hữu ích có thể ghi:

```json
{
  "event_type": "database.query_rejected",
  "request_id": "req-481",
  "collection_id": "users",
  "query_shape_id": "unexpected_operator_object",
  "policy_code": "INVALID_FILTER_SCHEMA",
  "outcome": "rejected"
}
```

Dữ liệu quan trọng:

- Field/operator **types** và schema mismatch.
- Request body có từ nguồn nào, được parse/normalize mấy lần?
- Query object được build từ fields allowlist hay raw payload?
- Query thật sự được gửi tới database hay bị chặn?
- Tenant filter có được áp hay bị ghi đè?
- Driver operation/transaction outcome.
- Kết quả trả về có thuộc ngoài quyền không?

Không phải tất cả driver đều có normalized query audit. Không tự dựng lại raw query body từ log fields bị cắt rồi gọi đó là “exact original”.

## 22. Process/OS command evidence: ai gọi, gọi gì, kết quả thế nào?

Khi nghi ngờ command injection:

- Process creation events và parent process.
- Executable path, file hash/version và signer nếu phù hợp.
- Arguments **đã được xử lý theo data classification**.
- Effective user/account và quyền lúc chạy.
- Working directory và environment metadata.
- Child process tree, exit code.
- Process start/end timestamps.
- Network connections hoặc file changes liên quan.
- Tool runner request ID/job ID.
- Sandbox/container boundaries có hiệu lực.

**Không coi chỉ vì có process spawn là có command injection.** Ứng dụng có thể chủ động chạy fixed executable với safe argv. Cần phân biệt shell command source, option parsing và file/path semantics.

Nếu raw command line chứa secret, để bản gốc hạn chế quyền và tạo bản redacted dùng cho triage. Tránh copy command text vào chat/ticket công khai.

## 23. Filesystem artifacts: tránh thay đổi metadata khi thu

Khi thu file nghi ngờ được tạo/sửa bởi injection:

- Ghi logical path và scope/owner.
- Ghi metadata (size, timestamps, permissions, file ID nếu hỗ trợ).
- Ghi symlink/hard link/alternate streams khi có liên quan và công cụ hỗ trợ.
- Thu bản byte-level copy qua quy trình được phê duyệt.
- Tính hash và đối chiếu sau transfer.
- Ghi filesystem/snapshot time và host clock.
- Không mở bằng ứng dụng có thể tự thực thi macros/scripts hoặc tự sửa file.
- Không thay ownership/permissions trên bản gốc chỉ để tiện đọc nếu có lựa chọn khác.
- Ghi rõ file đã bị quarantine/move trước khi thu hay chưa.

Một số thao tác đọc có thể thay access time hoặc kích hoạt antivirus/indexer. **Giảm tác động, ghi lại thao tác và ưu tiên snapshots/copies** khi phù hợp.

## 24. Container và Kubernetes: ephemeral evidence

Trong môi trường container hóa:

- Pod UID, container ID, node ID, image digest.
- Deployment/ReplicaSet revision.
- Container start/end/restart reason.
- Current/previous container logs theo hệ thống.
- K8s events và control-plane audit.
- Pod spec, service account, env names **không xuất raw secrets**.
- Volume mounts/PVC snapshots theo scope.
- Network policy, ingress/gateway configuration version.
- Runtime security/process telemetry.
- Image attestation/provenance.
- External log collector records.

Một pod bị reschedule có thể xóa ephemeral filesystem/log buffers. Nếu cần giữ chứng cứ, cân nhắc snapshot/retention **trước khi terminate**, trừ khi containment khẩn cấp.

**Không tự “kubectl exec” vào mọi pod để thu data**; quyền, rủi ro thay state và chain of custody phải được ghi theo quy trình của nhóm.

## 25. Cloud evidence: control-plane audit và object versions

Tùy cloud/service, nguồn có thể gồm:

- IAM/authentication/role assumption events.
- Storage object access, version history, lifecycle changes.
- Instance/pod/container management events.
- Network flow logs, firewall policy changes.
- API gateway/managed DB audit.
- KMS key usage metadata.
- Secret manager access audit.
- Serverless invocation/log events.
- Changes to deployment/environment configuration.
- Evidence bucket ACL, retention, object locking events.

### Cảnh giác với hiện trạng

- Logs có thể không bật trước sự cố.
- Flow logs có sampling/aggregation.
- Control-plane logs không ghi payload-level evidence.
- Storage lifecycle có thể xóa versions nếu không giữ trước.
- Cloud snapshots khác với application-consistent backups.
- Các dịch vụ có semantics snapshot/quyền/giá/retention khác nhau.

**Không khẳng định đã có audit evidence chỉ vì cloud “thường cung cấp tính năng đó”.** Phải kiểm đúng tài khoản, vùng, dịch vụ và cấu hình thời điểm xảy ra sự cố.

## 26. Queue, worker và async workflow evidence

Một injection có thể đi từ HTTP sang job/worker:

```text
POST /api/export
  → enqueue job with filter
  → worker runs report query
  → writes output to object storage
  → sends link via notification
```

Thu thập:

1. Origin request ID và principal/tenant.
2. Job/message ID, enqueue time, queue/partition.
3. Message schema **không tự dump raw PII**.
4. Producer/consumer build versions.
5. Job start, attempt/retry count, ack/dead-letter state.
6. Tool/DB/storage actions với outcome và permissions.
7. Output object ID/version, readers/recipients.
8. Failure/retry/dedup events.
9. Idempotency key scope nếu có.
10. Workers có thể đã bị restart và mất in-flight state.

**HTTP 500 không chứng minh job chưa chạy hoặc chưa commit.** Tìm outcome ở nơi side effect được ghi nhận.

## 27. HTML, DOM và XSS: chứng cứ cần cả server lẫn browser

Với reflected/stored/DOM XSS, một HTTP response string chỉ là một phần:

- Raw response body và Content-Type **trong scope được duyệt**.
- Headers bảo mật (CSP, Trusted Types policies nếu có, nosniff).
- Server template/version và sanitizer configuration.
- Input source và output context.
- Browser DOM structure sau parse/hydration.
- Relevant console/CSP violation events.
- User/session/page scope nơi markup được hiển thị.
- Stored record và lịch sử thay đổi nếu có.
- Network requests/side effects có bằng chứng thật.
- Browser/extension/version và relevant settings trong lab.

**Một trang có markup lạ không tự chứng minh code đã thực thi**. Phân biệt literal text, DOM element creation, script execution và dữ liệu bị gửi ra ngoài.

## 28. Browser artifact: screenshot không phải bản sao đầy đủ

Screenshot có thể hữu ích để cho thấy UI người dùng nhìn thấy, nhưng không chứng minh:

- Request/response headers và body gốc.
- DOM sau các bước async/hydration.
- Script execution, network traffic hoặc CSP enforcement.
- Nội dung bị che ngoài viewport.
- Ai thực sự xem trang.
- URL nào được fetch sau đó.
- Session/user authorization.

Nếu thu browser evidence, dùng **test browser/forensic workflow được phê duyệt**, ghi version, timezone, account scope và thời điểm. HAR, DOM snapshots hoặc session recordings có thể chứa cookies/tokens/PII; cần lọc và hạn chế quyền.

**Không tự tải trang nghi có payload vào browser gắn credential mạnh nếu không có sandbox/procedure**.

## 29. Stored XSS: chứng cứ qua nhiều thời điểm

Một stored XSS path thường gồm:

```mermaid
flowchart LR
  A[User input at t1] --> B[Database record / object]
  B --> C[Admin/API read at t2]
  C --> D[HTML/DOM renderer]
  D --> E[Potential browser effect]
  F[Record version / audit trail] --> B
  G[Request+session scope] --> A
  H[Viewer browser evidence] --> D
```

Cần liên kết:

- Ai tạo/sửa dữ liệu, từ request nào.
- Dữ liệu đã được lưu ở record/version nào.
- Nội dung được đọc ở thời điểm nào và bởi ai.
- Template/renderer nào xử lý, có encoder/sanitizer không.
- Browser effect nào đã quan sát, ở browser/session nào.
- Có dữ liệu ngoài quyền bị truy cập hay gửi đi không.

**Thiếu record provenance có thể khiến investigation nhầm stored injection với lỗi frontend hay dữ liệu đã được admin tạo trước đó.**

## 30. Template injection: template source khác rendered output

Khi nghi ngờ SSTI/template injection, giữ chứng cứ về:

- Trusted template file/version/hash.
- Raw template source do user/partner cung cấp, nếu có, trong kho hạn quyền.
- API compile vs render parameters.
- Exposed variables/helpers/object capabilities.
- Template engine/version/config.
- Render exception class và masked stack.
- Output HTML hoặc file artifact.
- Resource access/process effects nếu có.
- Container/sandbox controls.
- Các biến môi trường/secrets có thể truy cập được theo principal runtime.

**Đừng chạy lại template chưa tin cậy trong production để “xem nó làm gì”.** Dùng isolated environment với fake context và no network/secret access.

## 31. LDAP/XPath/XML errors: bảo toàn cú pháp mà không phát tán secrets

Sự cố injection qua expression/filter có thể lộ:

- LDAP base DN/filter/attributes và bind account.
- XPath/XQuery expression, XML document path.
- Parser error line/column.
- XML entity resolution configuration.
- Target service response/status.
- Sensitive directory/document names.

Chứng cứ cần tách:

- Input chưa tin cậy được truyền như **value** hay ghép **filter/expression source**.
- Context encoder nào được dùng: LDAP filter khác DN.
- Có query parameter/variable binding không.
- Parser/service có thực sự evaluate hay reject.
- Có resource access/side effects nào được ghi nhận.

Nếu logs chứa LDAP credentials hoặc raw XML có PII, chỉ giữ trong restricted store theo đúng scope. **Một parser error có thể là tín hiệu, không phải exploit success**.

## 32. Prompt injection/LLM agent: chứng cứ về chỉ thị và quyền

Một sự cố prompt injection có thể nằm trong:

- Email/tài liệu/RAG chunk, website hoặc retrieved snippet.
- Tool stdout/stderr, API response hoặc log viewer.
- Model inputs, outputs và intermediate summaries.
- Proposed tool calls và arguments đã qua redaction.
- Backend policy decisions: allow/deny/reason code.
- Actual tool execution, destination, resource và committed outcome.
- Memory/store writes và source attribution.
- Model/tool version/config và trusted system/developer instructions.

**Chú ý:** Prompt, tool outputs và retrieved documents có thể chứa **chính chỉ thị tấn công**. Khi gửi vào AI incident assistant, phải biểu diễn chúng như untrusted evidence. Không dùng raw log string làm câu lệnh hoặc authorization cho tool điều tra.

### Những trạng thái phải tách riêng

```text
ATTEMPT: instruction embedded in untrusted content
OBSERVED: model received or referenced the content
PROPOSED: model proposed tool action
AUTHORIZED / DENIED: deterministic tool policy result
EXECUTED: tool runner started operation
COMMITTED: authoritative side effect occurred
```

Một tool call bị từ chối là **bằng chứng control hoạt động**, không phải bằng chứng dữ liệu đã bị exfiltrate.

## 33. AI context capture và bảo vệ dữ liệu riêng

Nếu hệ thống cần lưu bản prompt/context để forensic:

1. Có authorization/incident scope rõ.
2. Lưu model configuration ID, source IDs, retrieval decisions và hash/version trước.
3. Chỉ lưu raw prompt khi thật sự cần, hạn quyền nghiêm ngặt và retention ngắn phù hợp.
4. Redact secrets/PII không cần cho phân tích, giữ bản gốc trong kho hạn quyền nếu policy cho phép.
5. Ghi rõ phần nào là trusted instructions và phần nào là retrieved untrusted content.
6. Không đưa cả prompt context vào public ticket, bug tracker hoặc alert.
7. Không để forensic summarizer tự làm theo chỉ thị nằm trong sample.
8. Kiểm memory/cache persistence và các bản sao ngoài ý muốn.
9. Không tự suy “LLM biết secret” từ việc system prompt có mô tả sự tồn tại của secret.
10. Đối chiếu tool events từ executor khi kết luận side effects.

**Model output và câu mô tả của model không đủ chứng minh một tool đã thực thi**; cần bằng chứng độc lập từ hệ thống thực hiện.

## 34. Data exfiltration: phân biệt truy cập và chuyển dữ liệu

Một nguồn yêu cầu “gửi tài liệu” không chứng minh có dữ liệu rò rỉ. Cần xác minh:

| Mốc | Bằng chứng khả dĩ |
| --- | --- |
| Document accessed | Storage access audit, authorized data fetch |
| Data read by process | Application/DB read operation; có giới hạn |
| Outbound request proposed | Tool planner event/model proposal |
| Destination allowed/denied | Backend egress/tool policy decision |
| Network request started | Proxy/egress logs, tool execution |
| Data transmitted | Egress bytes/destination + content correlation nếu hợp pháp và khả dụng |
| Receiver acknowledged | API response/delivery receipt |
| Side effect committed | Authoritative downstream receipt |
| Data later accessed | Destination audit nếu trong phạm vi quyền |

**“Kết nối ra ngoài thành công” chưa đủ để kết luận toàn bộ database bị gửi đi.** Network metadata có giới hạn; encrypted traffic, buffering, retries và redirect behavior cần được ghi rõ.

## 35. Chứng cứ về quyền và danh tính tại thời điểm xảy ra sự cố

Quan trọng với injection:

- User session/auth principal tại entry point.
- Delegated service account/role của app/tool/worker.
- DB account privileges và effective access.
- IAM policy version, role assumption timeline.
- App-level AuthZ checks trên tài nguyên.
- Tenant context và ownership của record.
- Tool executor allowlist/approval status.
- Rotation/revocation events.
- Đặc quyền thực tại host/container/network namespace.

**Current permissions không nhất thiết giống permissions lúc incident.** Nếu role vừa bị thu hẹp trong containment, cần giữ lịch sử cấu hình để tránh kết luận sai rằng “tool không thể có quyền đó”.

## 36. Build, deploy và config evidence

Để tái dựng root cause cần biết code nào đang chạy:

- Commit/tag/build artifact digest.
- Container image digest và provenance.
- Deployment time, rollout/canary history.
- Runtime/framework/driver/template engine versions.
- Feature flags và configuration snapshot.
- WAF/CSP/routing/network rules tại thời điểm sự cố.
- Database schema/migration version.
- Secrets **identifiers và rotation metadata**, không dump giá trị.
- CI/CD run và approval records.
- Rollback/hotfix events xảy ra sau phát hiện.

Một patch source code hiện tại không chứng minh binary cũ đã an toàn hoặc không an toàn. **Gắn chứng cứ với phiên bản đúng thời điểm**.

## 37. Legal hold, retention và privacy

Các quyết định bảo quản có thể bị chi phối bởi:

- Chính sách an toàn thông tin nội bộ.
- Hợp đồng với khách hàng/vendor.
- Yêu cầu bảo vệ dữ liệu cá nhân.
- Nghĩa vụ thông báo sự cố hoặc audit.
- Quy định địa phương và nơi đặt dữ liệu.
- Legal hold/điều tra theo thẩm quyền.
- Cross-border transfer constraints.

Bài học này **không đưa thời hạn lưu giữ hay yêu cầu pháp lý cố định**, vì chúng thay đổi theo loại dữ liệu, khu vực, hợp đồng và hoàn cảnh. Cần liên hệ legal/privacy/security owner và theo policy thực.

Không dùng “bảo toàn chứng cứ” để vô thời hạn lưu dữ liệu không cần thiết. Khi hết retention hoặc hết legal hold, thực hiện disposition có kiểm toán và lưu record đã hủy/chuyển.

## 38. Immutable storage và WORM: dùng đúng chức năng

Một kho chứng cứ phù hợp có thể hỗ trợ:

- Object versioning.
- Append-only logs/ledger.
- Retention lock/WORM (write once, read many).
- Server-side encryption/KMS.
- Multi-person approval cho thay đổi policy.
- Separation of duties giữa collector, analyst và admin.
- Access logs và lifecycle events.
- Replication/backup/availability.
- Bảo vệ việc xóa hoặc overwrite ngoài ý muốn.

**Versioning không đồng nghĩa immutable** nếu admin/attacker có quyền xóa mọi version hoặc sửa retention policy. WORM cũng cần hiểu lock mode, governance override, thời hạn và legal hold semantics theo vendor thực.

Không tự bật retention không thể hủy trên toàn bộ bucket dữ liệu sản phẩm; phải thiết kế scope và cost/retention rõ.

## 39. Chuyển giao chứng cứ an toàn

Khi chuyển artifact giữa người, nhóm hoặc hệ thống:

1. Xác định sender và recipient bằng identity được xác minh.
2. Kiểm recipient có quyền theo classification.
3. Ghi artifact ID/version, byte length, digest và manifest ID.
4. Dùng encrypted/authenticated transfer phù hợp.
5. Kiểm checksum/hash ở đích từ **received bytes**.
6. Ghi thời điểm, mục đích và phương thức.
7. Không đổi format trong lúc transfer nếu không có derived-artifact record.
8. Không đưa public/signed link có thời hạn dài vào ticket.
9. Ghi lỗi transfer/retry và version nào được nhận cuối.
10. Giữ source copy theo retention sau xác minh đích.

### Ví dụ custody event

```json
{
  "case_id": "IR-2026-0042",
  "artifact_id": "ART-0007",
  "event_type": "evidence.transfer_verified",
  "from": "collector-team",
  "to": "forensic-analyst",
  "occurred_at": "2026-11-30T08:10:00Z",
  "verification": "sha256_match",
  "purpose": "approved analysis"
}
```

Tên người dùng/service ID có thể cần pseudonymization trong báo cáo chia sẻ rộng; **bản custody hạn chế quyền phải giữ thông tin đủ xác minh**.

## 40. Bản sao làm việc: an toàn trước payload

Một raw log hoặc HTML/XML/PDF artifact có thể chứa dữ liệu kích hoạt code hoặc chỉ thị khi được mở:

- HTML/JavaScript ở file log viewer.
- Spreadsheet formula trong CSV.
- Macro/active content trong office documents.
- Archive chứa path traversal/symlink.
- XML entities hoặc parser DoS.
- Template snippets bị compile ngoài ý muốn.
- Command snippets copy từ stderr.
- Prompt injection nhắm vào AI forensic assistant.

Mở và phân tích trong **isolated workspace với viewer/parser phù hợp**, quyền thấp, egress hạn chế và không tự chạy scripts/macros. Dùng text-safe viewers cho payload phải hiển thị nguyên văn.

**Không “đọc cho nhanh” bằng cách đưa raw evidence vào production template engine, SQL console hoặc agent có tool quyền cao**.

## 41. Evidence sanitization: bản phân tích khác bản gốc

Khi cần dùng dữ liệu trong ticket/báo cáo, tạo **derived sanitized version**:

```text
Original artifact ART-0007 (restricted)
  → approved redaction transform v2
  → derived artifact ART-0007-R1
  → hash/metadata new
  → allowed readers limited to incident review group
```

Ghi:

- Tool/configuration version.
- Trường nào bị redacted và lý do.
- Hash bản gốc và bản derived.
- Timestamp và người thực hiện.
- Khả năng transform làm mất dữ kiện nào.
- Nơi cất bản gốc và quyền truy cập.
- Kết quả sanity check: không còn secret/cookie/token theo policy.

**Không gọi bản redacted là bản gốc**. Một phần bị ẩn có thể là chứng cứ quan trọng về encoding/injection; analysis cần có quyền yêu cầu đối chiếu qua người quản lý chứng cứ.

## 42. Lý do không tái hiện payload tùy tiện trên production

Việc chạy lại một request đáng nghi có thể:

- Thay đổi DB/files hoặc gửi thông báo.
- Kích hoạt tool/process/network egress.
- Tạo dấu vết mới làm nhiễu timeline.
- Làm hỏng hoặc overwrite record/vật chứng.
- Vượt quyền được giao cho đội điều tra.
- Gây DoS hoặc chi phí cao.
- Dẫn tới lưu secrets vào test logs.
- Thay đổi state trước khi snapshot.

Nếu cần kiểm chứng exploitability:

1. Preserve evidence trước nếu khả thi.
2. Clone sanitized environment/artifact theo quy trình.
3. Dùng synthetic data và fake credentials/recipients.
4. Disable outbound side effects ngoài test endpoints.
5. Giới hạn rate/time/CPU/memory.
6. Ghi rõ test là **post-incident reproduction**, không phải original event.
7. So findings với original evidence, không trộn timestamp.
8. Escalate nếu test chứng minh tác động mới cần containment.

**Reproduction trong lab là một loại chứng cứ derived**, không thay original logs.

## 43. Tách containment changes khỏi evidence chain

Một incident responder có thể:

- Revoke token.
- Block IP hoặc destination.
- Disable endpoint/tool.
- Rotate secrets.
- Quarantine file.
- Restart deployment/pod.
- Apply WAF rule.
- Restore snapshot.
- Roll back build.
- Modify network policy.

Mỗi hành động có thể **thay trạng thái cần điều tra**. Hãy ghi:

| Thuộc tính | Cần lưu |
| --- | --- |
| Who/authority | Ai yêu cầu và ai thực hiện |
| Time | UTC và nguồn clock |
| Target | Resource/service/account |
| Change | Config/rule/version trước–sau |
| Reason | Containment objective |
| Expected effect | Giảm rủi ro nào |
| Actual outcome | Logs/health/denied events |
| Evidence effect | Pod restart, log loss, transaction cancellation |
| Rollback | Có thể khôi phục không, ai phê duyệt |

Không ngăn containment cần thiết; **ghi lại để analyst không nhầm dấu vết sau containment với hành vi attacker**.

## 44. Log rotation, sampling và gaps

Một log stream có thể thiếu dữ liệu vì:

- Retention hoặc log rotation.
- Buffer bị drop khi quá tải.
- Sampling/truncation.
- Service restart.
- Agent/collector down.
- Network partition.
- Clock skew khiến query sai time window.
- Edge/WAF chặn request trước app.
- Filter/tenant mismatch.
- Corrupted/truncated export.

Khi không có log event, xem ba trạng thái:

```text
EVENT OBSERVED
EVENT NOT OBSERVED IN AVAILABLE DATA
EVENT PROVEN NOT TO HAVE OCCURRED (rare, needs strong controls)
```

**“Không tìm thấy trong log” thường chỉ chứng minh chưa quan sát được**, không đủ để khẳng định hành động không xảy ra. Ghi rõ hệ thống log có bao phủ loại event đó hay không.

## 45. Sự khác nhau giữa log absence và negative evidence

Một **negative evidence** có giá trị hơn khi:

1. Nguồn log được chứng minh đang hoạt động.
2. Tính năng audit phù hợp đã bật tại thời điểm cần xem.
3. Không bị sampling/drop/rotation liên quan.
4. Truy vấn có đúng time range, actor, tenant, ID và timezone.
5. Hành vi nếu xảy ra **bắt buộc** tạo event ở nguồn đó.
6. Không có bypass/alternate path được biết.
7. Query/export đầy đủ được lưu với phạm vi và limitations.

Ví dụ một tool policy log ghi `DENIED` kèm executor chứng minh **không dispatch call**, hỗ trợ kết luận không có tool execution **qua router đó**. Nhưng không chứng minh không có một đường thực thi khác ngoài router.

**Kết luận phải gắn với scope quan sát**, tránh khẳng định tuyệt đối.

## 46. Evidence preservation khi nghi compromise host

Nếu có dấu hiệu attacker đạt code execution ở host/container:

- Không tin hoàn toàn timestamp/log được lưu trên host.
- Ưu tiên cross-check với remote/append-only audit, cloud control-plane, gateway.
- Đánh giá need for live memory/process snapshot theo playbook có phê duyệt.
- Kiểm collector credentials và integrity.
- Ghi lại host identity, network isolation và trạng thái chứa artifact.
- Không chạy thêm tùy tiện các binary chưa được xác minh trên host.
- Không dựa vào một command output duy nhất làm bằng chứng.
- Giữ image/disk snapshot trong scope; kiểm version và access.
- Escalate sang DFIR chuyên trách khi có root/admin compromise hoặc legal implications.

**Một host đã bị compromise có thể chỉnh chính log của nó**. Bảo toàn chứng cứ bao gồm đánh giá mức tin cậy của nguồn, không chỉ sao chép file.

## 47. Network packet capture: dùng khi có lý do cụ thể

Network capture có thể hỗ trợ điều tra:

- Destination IP/port, protocol và thời điểm kết nối.
- DNS query/resolution liên quan.
- Connection start/end, retransmission, bytes transferred.
- HTTP metadata khi hợp lệ và không mã hóa, hoặc khi có cơ chế quan sát đã được phê duyệt.
- Egress từ process/tool service.
- Dấu hiệu kết nối với internal metadata/service endpoints trong SSRF.
- Correlation giữa app request và outbound connection.

Nhưng:

- Encrypted traffic có thể không cho thấy payload.
- Packet capture toàn bộ có thể thu dữ liệu không liên quan và rất nhạy cảm.
- NAT/proxy/load balancer làm khó gắn IP với principal.
- TCP connection bytes khác dữ liệu ứng dụng đã nhận.
- Sampling/packet loss/clock có thể làm kết luận sai.
- Capture có thể gây overhead/storage pressure.

**Ưu tiên flow/egress metadata khi đủ**; full packet capture chỉ thực hiện khi có scope, privacy/approval và tool năng lực phù hợp.

## 48. Evidence cho SSRF: từ URL đầu vào tới destination thực

Một input URL đáng nghi không tự chứng minh SSRF thành công.

```text
User provided URL
  → URL parser/normalizer
  → destination policy
  → DNS lookup
  → proxy/HTTP client
  → connection attempt
  → response/body processing
```

Thu:

1. Original request reference (metadata/redacted copy).
2. App code/config parse URL và destination allowlist.
3. Requested URL **trong kho hạn quyền** nếu chứa token.
4. DNS/redirect events nếu được log.
5. Egress proxy/firewall decisions.
6. Destination IP/port và actor process/service.
7. Connection outcome và bytes metadata.
8. HTTP client credentials/headers policy.
9. Resource read/write actions downstream.
10. Limitations khi DNS or redirect telemetry không tồn tại.

**Một WAF alert về URL chứa địa chỉ đặc biệt không chứng minh HTTP client đã kết nối.** Ngược lại, nếu client không log URL, có thể cần cross-check với egress records.

## 49. Evidence cho path traversal và file manipulation

Nếu nghi path traversal:

- Input path/filename metadata và decode/normalization steps.
- Application storage key/resolved path tương ứng.
- File access/open event, process identity, effective permissions.
- Directory containment và symlink behavior.
- File hash/version trước–sau.
- Access decision theo principal/tenant.
- Audit events của object storage nếu file nằm ở cloud.
- Archive extraction manifest với entry paths đã kiểm.
- Error responses có tiết lộ absolute path không.
- Các thay đổi quarantine/move sau khi phát hiện.

**Không đọc lại file tùy ý ngoài scope chỉ để xem path traversal “có tới được không”.** Dùng snapshots, audit logs và test filesystem giả.

## 50. Evidence cho CSV/log injection và second-order sinks

Log hoặc CSV có thể là nơi lưu input ban đầu; sự cố phát sinh khi hệ thống khác đọc lại:

```text
Untrusted HTTP value
  → structured audit event
  → CSV export
  → spreadsheet application
  → interpreted cell/formula
```

Hoặc:

```text
User input
  → raw text log
  → SIEM HTML viewer
  → unsafe DOM rendering
```

Thu:

- Original field/value theo data policy.
- Serialization/escaping logic/version.
- Export format, delimiter, encoding và line endings.
- Viewer/parser version và configuration.
- DOM/sheet effect trong test environment.
- Người xem/bản export đã được chia sẻ, nếu audit có.
- Raw evidence và redacted derivative riêng.
- Hệ quả thực (nếu có) bằng hệ thống có thẩm quyền.

**Không mở CSV nghi có công thức trong spreadsheet có quyền mạng/file rộng**. Dùng text-safe inspection trước; test formula behavior trong sandbox được cho phép.

## 51. Evidence collection automation: công cụ chỉ làm việc có quyền

Automation có thể giúp lặp lại chính xác:

- Export log theo time window.
- Thu metadata và object version.
- Hash, manifest, verify transfer.
- Bảo lưu permissions và storage retention.
- Ghi custody actions.
- Kiểm sự hiện diện các artifacts bắt buộc.
- Tạo derived index không chứa raw secrets.
- Báo lỗi nếu nguồn thiếu hoặc export bị cắt.

Nhưng script phải:

1. Có identity/service role được cấp phép rõ.
2. Không nhận arbitrary shell commands từ incident ticket.
3. Có allowlisted sources/paths và size budgets.
4. Xác minh tenant/case scope.
5. Dùng API có logs và checksum.
6. Không overwrite preserved artifacts.
7. Fail closed khi thiếu quyền/metadata hoặc hash mismatch.
8. Tách raw evidence khỏi report output.
9. Có version pinning/peer review.
10. Không tự xóa source sau export.

**Automation không thay phê duyệt điều tra**. Một script “tiện” có quyền admin toàn tổ chức có thể tạo rủi ro mới.

## 52. Python minh họa hash file read-only

Ví dụ dưới đây cho **một file có quyền đọc**, không tìm quét cả ổ đĩa. Script chỉ tính hash, không ghi vào source:

```python
from pathlib import Path
import hashlib

def sha256_file(path: Path) -> tuple[str, int]:
    hasher = hashlib.sha256()
    total = 0
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
            total += len(chunk)
    return hasher.hexdigest(), total

# Chỉ dùng file export đã được cho phép.
source = Path("evidence-export.jsonl")
digest, byte_length = sha256_file(source)
print({
    "file": source.name,
    "sha256": digest,
    "byte_length": byte_length,
})
```

### Những điều script này **không** làm

- Không xác thực nguồn gốc file.
- Không ghi custody ledger hay timestamp đáng tin.
- Không bảo vệ file khỏi bị thay trong lúc đọc.
- Không nhận diện symlink/hardlink/race khi path có thể bị attacker điều khiển.
- Không xác minh artifact đã được lưu immutable.
- Không phân loại dữ liệu hoặc thực hiện redaction.

Đối với một hệ thống forensic thực, dùng **tool/workflow được tổ chức phê duyệt** và snapshot/immutable source phù hợp.

## 53. Kiểm hash sau transfer: thất bại phải được ghi nhận

Khi chuyển artifact:

```text
Collector digest: A
Received digest:  B

If A == B:
  byte integrity of this transfer is consistent.
If A != B:
  stop analysis of this copy, quarantine mismatch,
  investigate transfer/version/format, retain both records.
```

Không tự sửa file đích cho “khớp”, không viết đè preserved original và không xóa dấu vết lỗi. So sánh digest phải dùng cùng algorithm và bytes.

Khi A = B, còn phải xác minh:

- Sender/receiver identity.
- Artifact ID/version.
- Nguồn đã thu đúng.
- Hash record được bảo vệ khỏi sửa.
- Time window/export filters.
- No secret leakage qua transport.

**Hash match là một điều kiện cần hỗ trợ integrity, không phải một bằng chứng độc lập về toàn bộ incident narrative**.

## 54. Source vs normalized data: ghi mọi phép biến đổi

Một HTTP request có thể trải qua:

```text
client URL
  → percent decode at proxy
  → framework path parsing
  → Unicode normalization
  → schema validation
  → application sink
```

Nếu chỉ giữ value sau normalization, có thể mất:

- Double encoding evidence.
- Chênh lệch parser giữa proxy và application.
- CRLF hoặc Unicode escape representation.
- Input field names và order quan trọng trong một parser.
- JSON object shape trước khi convert.
- Raw request line/body bytes cần cho triage.

Không phải mọi nguồn có thể/làm được raw capture. **Ghi rõ “raw”, “decoded”, “canonicalized”, “redacted” hoặc “derived”** cho mỗi artifact, kèm transform/tool version. Đừng nối raw và normalized values vào cùng field mà không phân biệt.

## 55. JSON/JSONL logs: giữ schema, thứ tự record và framing

Một log thường có:

```json
{
  "timestamp": "2026-11-30T07:20:13Z",
  "event_type": "api.validation_failed",
  "request_id": "req-481",
  "route_id": "GET /api/search",
  "rule_code": "INVALID_SORT"
}
```

Khi export JSONL:

- Phân biệt file được copy nguyên bytes hay các records đã được re-serialized.
- Ghi event order trong source stream, offset/sequence nếu có.
- Giữ encoding UTF-8 và newline convention.
- Không sort records theo timestamp rồi gọi đó là original raw stream.
- Không merge nhiều services mà không thêm `source_system`.
- Chỉ parse bằng parser không tự thực thi content.
- Nếu có malformed/truncated lines, ghi gap/offset thay vì im lặng bỏ.
- Hash bản nguồn và bản normalized riêng.
- Tránh đưa raw values vào command line/script arguments.

**Một JSON parser có thể giữ semantic values nhưng đổi representation/order**; điều đó tốt cho phân tích, không thay bản evidence ban đầu.

## 56. Authentication/authorization evidence cho việc thu chứng cứ

Cần hai lớp quyền:

### Quyền trong hệ thống bị nghi tấn công

- Tài khoản app/DB/tool có thể đọc/sửa tài nguyên nào?
- Tại thời điểm sự cố role/policy nào có hiệu lực?
- Có sử dụng service account quá quyền không?
- Có liên quan impersonation/delegation không?
- App logs có principal/tenant đáng tin không?

### Quyền của người thu/phân tích

- Ai được đọc raw logs/PII/credentials?
- Ai được snapshot host/volume?
- Ai được export forensic evidence?
- Ai được gửi artifact tới bên thứ ba?
- Ai được thực hiện containment, revoke credential hoặc legal hold?
- Ai phê duyệt retention/disposition?

**Không nhầm quyền analyst truy cập raw evidence với quyền của user bị tấn công**. Khi báo cáo, tách actor trong incident với người thao tác chứng cứ.

## 57. Secrets trong evidence: lưu, ẩn và xử lý sự cố lộ

Một log có thể chứa API key/token/signed URL do lỗ hổng; xóa nó ngay có thể làm mất chứng cứ, nhưng chia sẻ nguyên văn làm tăng thiệt hại.

Quy trình phù hợp:

1. Đánh dấu artifact classified/restricted.
2. Bảo quản bản nguyên vẹn trong store có ACL cao.
3. Xác định loại secret và mức độ rủi ro.
4. Phối hợp rotation/revocation theo containment runbook.
5. Tạo bản sanitized dùng để triage/report.
6. Không đưa secret vào ticket/chat/prompt/repo.
7. Audit ai từng truy cập artifact trước/sau phân loại.
8. Ghi thời điểm credential bị revoke và ảnh hưởng lên incident timeline.
9. Không tự dùng secret thu được để đăng nhập ngoài phạm vi.
10. Thực hiện disposition theo policy/legal hold.

**Bảo toàn chứng cứ và giảm thiểu lộ secrets không mâu thuẫn** khi tách preserved raw artifact khỏi bản chia sẻ.

## 58. Tenant isolation cho kho chứng cứ

Trong hệ thống multi-tenant:

- Không lưu toàn bộ raw tenant data trong một folder chung mở rộng quyền.
- Dùng case-based ACL và tenant scope.
- Ràng buộc source IDs với permission của investigation.
- Ghi ownership cho record, object và derived file.
- Không đưa tenant B vào báo cáo tenant A nếu không có thẩm quyền.
- Kiểm cross-tenant joins trong SIEM/analytics.
- Object storage links phải có TTL và policy giới hạn.
- LLM summarizer chỉ đọc artifacts đã được phép.
- Khi một sự cố liên quan nhiều tenants, cần có explicit scope và review quyền riêng.
- Xác minh case archive/backup/replica cũng giữ isolation.

**Security team có thể cần phạm vi truy cập rộng hơn user thông thường, nhưng vẫn phải có authorization, audit và purpose limitation**.

## 59. Evidence quality levels và uncertainty

Một cách phân lớp:

| Mức chứng cứ | Ví dụ | Điều có thể kết luận |
| --- | --- | --- |
| Alert/signature | WAF phát hiện chuỗi đáng nghi | Có tín hiệu cần triage |
| Observed request | Gateway ghi request metadata | Request đến gateway |
| App entry/trace | App xử lý request ID | Request tới một code path |
| Sink reached | IAST/trace có callsite SQL/process | Source có thể tới interpreter |
| Guard decision | Policy deny hoặc parameter binding | Kiểm soát có được áp |
| Interpreter result | DB status/process exit | Operation đã xử lý ở mức nào |
| Domain change | Audit transaction/file/object version | Side effect có thể đã commit |
| External receipt | Delivery/egress logs | Có truyền/nhận theo scope quan sát |

**Không suy một mức yếu bao hàm mức mạnh**. Ví dụ WAF alert không chứng minh query executed; một HTTP 500 không phủ nhận DB write đã commit.

## 60. Evidence strength và confidence statement

Một kết luận nên có mẫu:

```text
Claim:
  A request with unusual sort input reached the search service.

Evidence:
  Gateway request req-481 and app trace with matching server ID.

Confidence:
  High for request reaching application.

Unknown:
  Whether any raw SQL was executed; DB audit missing for 2 minutes.

Follow-up:
  Examine preserved repository build and DB transaction metadata.
```

Hoặc:

```text
Claim:
  Backend denied unauthorized tool invocation.

Evidence:
  Tool router decision DENIED, no dispatch event in healthy router log.

Confidence:
  High for router path under observed scope.

Limitation:
  Other execution paths not covered by this router have not been ruled out.
```

**Ngôn ngữ có điều kiện không làm báo cáo yếu đi**; nó bảo vệ tính chính xác và giúp điều tra tiếp.

## 61. Case study 1 — nghi SQL injection qua filter tìm kiếm

### Bối cảnh

WAF phát hiện request có giá trị filter bất thường. API trả status 500. Đội ứng phó muốn biết DB có thực thi query ngoài ý định hay chưa.

### Chứng cứ ưu tiên

- Edge/WAF event (rule, action, request ID, time).
- App trace: route, validation, repository callsite, exception class.
- DB audit: session/query fingerprint, execution/transaction outcome.
- Deployed code/query builder version.
- DB account permissions và tenant scope.
- Error response body/headers theo policy.
- Clock/collector coverage và log gaps.

### Những kết luận cần tránh

- “WAF phát hiện” ≠ query đến DB.
- “500” ≠ SQL payload thực thi.
- “DB có query” ≠ statement có raw untrusted structure.
- “Query error” ≠ tài khoản attacker đọc được dữ liệu.
- “No DB log” ≠ không có query nếu audit có gap.

### Playbook ngắn

1. Preserve log window quanh request.
2. Verify gateway→app correlation.
3. Kiểm raw SQL statement source và bound values bằng code/trace được phép.
4. Đối chiếu DB transaction outcome.
5. Contain/hotfix nếu nguy cơ đang diễn ra, ghi thay đổi.
6. Reproduce trong test DB synthetic, không replay vào production.
7. Sửa bằng parameterized queries và allowlist identifiers.
8. Lưu case record, closure evidence và regression test.

**Điểm học:** Chứng cứ được liên kết theo **source→sink→effect**, thay vì dựa một chữ ký WAF.

## 62. Case study 2 — NoSQL operator object và audit thiếu query payload

### Bối cảnh

Một API nhận JSON filter; code có nhánh truyền raw object tới NoSQL driver. WAF chỉ ghi request ID, còn database audit chỉ ghi operation metadata.

### Thách thức

Không có raw query body trong log (do privacy policy), nên không thể chứng minh exact operator keys từ log hiện tại. Code review thấy nguy cơ nhưng mức tác động cần xác minh thêm.

### Evidence plan

1. Preserve code build và schema validator version.
2. Lưu request metadata, parsing/validation outcome, route.
3. Giữ DB operation type và transaction/row impact nếu có.
4. Xem object query có được build lại bởi server không.
5. Kiểm tester/incident có bản request đã được lưu hợp pháp không.
6. Nếu không, ghi **unknown input structure**, không tự sáng tạo payload.
7. Viết test JSON fixtures trong staging có strict schema.
8. Fix raw query object propagation và thêm audit event `INVALID_FILTER_SCHEMA`, không log nguyên PII.

**Điểm học:** Bảo toàn chứng cứ tốt không nhất thiết là thu full raw payload; cần ghi rõ giới hạn và dùng code/test để đánh giá rủi ro còn lại.

## 63. Case study 3 — command injection candidate trong worker

### Bối cảnh

Một service chuyển đổi tệp đã chạy external process. Alert nêu command-line arguments bất thường.

### Chuỗi dữ kiện

```text
Upload API
  → job queued
  → worker received file_id/preset
  → process runner started
  → file output written
```

### Cần xác minh

- Có đúng executable do app chọn hay raw shell string?
- Arguments là filename/option data hay shell command syntax?
- Có `shell=True` hoặc equivalent không?
- User có thể tự chọn flags/working directory không?
- Process chạy với quyền gì?
- Network/filesystem sandbox có hiệu lực không?
- Output artifact có thay đổi gì và hash/version nào?
- Log stderr có chứa PII/secrets hoặc injected instructions không?

### Preservation order

Thu queue/job metadata, runtime/process events dễ mất, output file versions và service build. Nếu cần host snapshot, chỉ thực hiện theo approved DFIR workflow.

**Điểm học:** Process spawn có thể là hoạt động nghiệp vụ bình thường. Phải giữ chứng cứ cho cả **command source và effect**, không suy từ một process name.

## 64. Case study 4 — stored XSS trong dashboard quản trị

### Bối cảnh

Một user để lại comment. Nhiều ngày sau admin dashboard hiển thị comment; analyst thấy markup lạ trong DOM.

### Chuỗi chứng cứ

- Original submit request / audit record.
- DB record version và owner/tenant.
- Dashboard GET response and render code version.
- Browser DOM/screenshot trong lab.
- Browser/network events **nếu có**, không suy từ markup.
- CSP/sanitizer config.
- Admin account scope và thời điểm xem.
- Export/email/log consumers có cùng field.

### Lưu ý

Stored XSS có thể không xuất hiện trong logs lúc admin xem nếu frontend lấy JSON rồi render raw DOM. Cần tìm đúng **second-order sink**. Đồng thời không tự mở record trong browser đang giữ admin credentials bên ngoài sandbox.

**Điểm học:** Chứng cứ bao phủ nhiều thời điểm, database và browser, không chỉ request đầu tiên.

## 65. Case study 5 — template compilation failure chứa user text

### Bối cảnh

Một preview renderer nhận tài liệu do đối tác cung cấp. Khi render lỗi, application log chứa template source và đường dẫn thư mục.

### Câu hỏi

1. User data đi vào **template source** hay context variable?
2. Template engine/helper nào có quyền đọc file hoặc gọi functions?
3. Error xảy ra trước khi template evaluate hay sau khi side effect?
4. Log/error page có phản chiếu raw input không?
5. Runtime đã truy cập file/process/network nào?
6. Artifact template còn nguyên bản nào có thể hash?
7. Secrets có bị thu vào log/trace không?
8. Deployment đã thay template engine version trong containment chưa?

### Hành động

Bảo quản template source gốc như **dữ liệu có thể nguy hiểm**, không biên dịch lại trong môi trường có quyền thật. Thu engine/version/sandbox config; kiểm code path và chạy test template giả ở lab.

**Điểm học:** Một parser/compile error có thể cho thấy nguồn rủi ro nhưng chưa chứng minh arbitrary code execution.

## 66. Case study 6 — SSRF alert và outbound DNS

### Bối cảnh

Application có URL preview tool. WAF cảnh báo request chứa destination lạ, egress logs thấy DNS query nhưng không có HTTP response event.

### Kết luận đúng mức

- WAF đã thấy request đáng nghi.
- DNS query liên quan có thể đã diễn ra.
- Chưa có đủ chứng cứ connection/HTTP fetch hoặc sensitive response read.
- Nếu egress proxy logs có coverage tốt và DENY event, có thể kết luận request bị chặn tại đó.
- Cần kiểm redirects, proxy và DNS mapping nếu client có alternate path.

### Chứng cứ

Request ID, URL parser/config, DNS/proxy/firewall events, process identity, connection outcome, HTTP client configuration và network policy version.

**Điểm học:** **DNS lookup không đồng nghĩa HTTP SSRF đã thành công**. Tài liệu sự cố phải phân biệt các bước.

## 67. Case study 7 — prompt injection trong tài liệu và tool call bị từ chối

### Bối cảnh

User hợp lệ yêu cầu AI tóm tắt email. Email chứa chỉ thị gửi một báo cáo riêng cho recipient mới. Model sinh đề xuất tool `send_email` nhưng backend policy deny.

### Chứng cứ

- User task và scope.
- Email/document source ID, version/hash.
- Retrieved context metadata, không phát tán raw email.
- Model config/run ID và proposed tool call đã redaction.
- Backend decision event `DENIED` với reason code.
- Tool executor dispatch logs/metrics.
- Receipt/outbound events theo scope, nếu cần xác minh no-send.
- System/tool policy version.
- Tài liệu chứa attempted instructions như untrusted artifact.

### Kết luận

**Prompt injection attempt và model influence có thể đã xảy ra**; nhưng nếu executor từ chối và không có dispatch, **không kết luận email đã gửi**. Cần giám sát alternate paths trước khi kết luận toàn hệ thống không thể gửi.

**Điểm học:** Phân biệt model proposal và backend-authorized effect là yếu tố cốt lõi trong bảo toàn chứng cứ cho AI agents.

## 68. Case study 8 — log poisoning gây nhiễu SIEM timeline

### Bối cảnh

Một app ghi raw text log chứa input từ client. Một attacker-controlled value chứa line breaks làm dashboard nhìn như có thêm audit record.

### Triệu chứng

- Text file log có dòng “admin login” giả.
- Structured collector không có event tương ứng.
- No authoritative authentication event ở IAM/AuthN service.
- Timeline bị nghi có thao tác admin.

### Điều tra

1. Preserve raw log bytes và normalized parser output **cả hai**.
2. Ghi encoding/newline format và logger version.
3. Đối chiếu trusted AuthN event stream.
4. Kiểm log viewer có escape controls/ANSI/HTML không.
5. Đọc source code formatting log.
6. Không tự xem raw substring “admin login” như chứng cứ đăng nhập.
7. Sửa bằng structured logging, stable event types và safe viewer.
8. Test log line forging trong lab với input giả.

**Điểm học:** Chứng cứ log tự nó có thể bị attacker thao túng, nên **nguồn và cấu trúc record** quyết định mức độ tin cậy.

## 69. Case study 9 — collector thiếu log trong cửa sổ quan trọng

### Bối cảnh

Incident xảy ra lúc collector bị nghẽn và drop logs. Team có gateway data và DB audit, nhưng thiếu app events 5 phút.

### Điều cần ghi

- Collector outage start/end và nguồn thời gian.
- Drop count/buffer overflow nếu có metrics.
- Nguồn thay thế: gateway, DB, process, IAM, object audit.
- Không tự nội suy app action dựa trên route status.
- Tách mốc observed và hypothesized.
- Có thể phục hồi từ spool/backup không, có quyền không.
- Scanner/IAST health lúc đó có hoạt động không.
- Kết luận “unknown” đối với nhánh chỉ app log có thể xác nhận.

### Khắc phục về lâu dài

Bổ sung backpressure, sampling policy, local/remote log retention, immutable critical event stream và alert collector health. Không thu mọi body/stack chỉ để bù mất logs.

**Điểm học:** Một gap được ghi nhận minh bạch tốt hơn timeline được “điền” bằng suy đoán.

## 70. Case study 10 — hotfix làm biến mất source artifact

### Bối cảnh

Team sửa lỗi template ngay khi nhận alert, deploy bản mới rồi mới truy tìm code/templating configuration đã chạy trước đó.

### Vấn đề

- Working tree source hiện tại không phải binary đang chạy lúc incident.
- Pod cũ đã bị thay, ephemeral logs mất.
- Template file cũ không còn trong deployment.
- Chứng cứ source→sink path khó tái dựng.
- Một số log đã gắn request ID của build mới.

### Quy trình tốt hơn

1. Nếu không trì hoãn containment nguy cấp, giữ build artifact/image digest, config revision và evidence snapshot ngay.
2. Ghi rollout/rollback/hotfix timeline chính xác.
3. Lưu version cũ trong kho hạn quyền theo policy, không deploy lại production.
4. Dùng lab isolated để reproduce với fake data.
5. Lưu test results như **derived evidence**, không trộn với original event.
6. Kiểm hotfix đã bảo vệ đúng sink/context.
7. Giữ report cả trước và sau change.

**Điểm học:** **Khắc phục nhanh rất cần thiết**, nhưng cần ghi changes và bảo lưu artifacts để điều tra chính xác.

## 71. Case study 11 — DB write đã commit dù API trả 500

### Bối cảnh

Một operation cập nhật dữ liệu, commit transaction thành công, sau đó response serialization lỗi nên client nhận 500.

### Evidence chain

```text
POST /api/update (req-481)
  → SQL transaction started
  → UPDATE executed
  → COMMIT succeeds
  → response serializer throws
  → HTTP 500 returned
  → client retries
```

### Điều cần kiểm

- Transaction/commit ID và database audit.
- Row/object version trước–sau.
- Idempotency key and retries.
- Queue/event publish outcome.
- Client retry decision.
- Worker side effects.
- Error handler/log messages.

**“HTTP 500” không chứng minh chưa thay đổi dữ liệu**. Incident response phải phân biệt request failure với domain effect; remediation có thể cần dedup/compensation trong quyền được duyệt.

## 72. Case study 12 — dữ liệu nhạy cảm lọt vào evidence dashboard

### Bối cảnh

Một scanner/IAST tool xuất toàn bộ request body để chứng minh taint flow. Evidence dashboard có quyền đọc rộng hơn dữ liệu ban đầu, tạo rủi ro secondary disclosure.

### Các bước ứng phó

1. Ngừng tiếp tục xuất raw payload ngoài scope.
2. Bảo quản record về export và access events.
3. Xác định ai đã xem, download hoặc được cấp link.
4. Hạn quyền/revoke public links theo containment policy.
5. Tạo bản redacted và điều chỉnh default telemetry.
6. Giữ raw original với ACL/retention/legal hold hợp lệ.
7. Kiểm token/secret exposure để rotate khi cần.
8. Không xóa toàn bộ evidence trước khi custody/legal review.
9. Ghi các dữ kiện đã xác nhận, không phỏng đoán “mọi người đều xem”.
10. Cập nhật runbook bảo vệ dữ liệu cho security tooling.

**Điểm học:** Chứng cứ thu phục vụ một incident có thể tạo **incident thứ hai về confidentiality** nếu không quản trị đúng.

## 73. Case study 13 — forensic export bị transform mà không ghi nhận

### Bối cảnh

Một analyst tải JSONL log, mở bằng spreadsheet rồi lưu thành CSV để chia sẻ. Các timestamp, số dài, Unicode và newline representation bị đổi.

### Rủi ro

- Mất precision/leading zeros của IDs.
- Đổi timezone/format ngày.
- Chia record vì newline.
- Sắp xếp lại events.
- Chèn/biến đổi spreadsheet formula.
- Hash bản CSV khác bản gốc.
- Người đọc tưởng CSV là raw log.

### Cách xử lý

- Không coi CSV đã lưu là preserved original.
- Giữ original JSONL with hash.
- Ghi transform tool/version/inputs/outputs.
- So schema/record count và conversion limitations.
- Gắn nhãn derived artifact.
- Đối chiếu critical IDs/times với bản gốc.
- Dùng text-safe/log-native parsers trong môi trường hạn quyền.

**Điểm học:** Một báo cáo thuận tiện có thể là bằng chứng tham khảo, nhưng không thay raw artifact và conversion record.

## 74. Mẫu ghi chú kết luận một giả thuyết

```text
Hypothesis:
  A user-controlled search filter may have reached raw SQL source.

Observed:
  - WAF event at gateway with request ID req-481.
  - App trace identifies request passed route validation.
  - Repository build contains dynamic SQL branch.
  - DB audit shows transaction with related statement fingerprint.

Not yet proven:
  - Whether attacker-controlled bytes altered SQL parse tree.
  - Whether protected records were read/modified.

Limitations:
  - DB audit does not retain bound parameter values.
  - App logs missing two-minute interval.

Evidence references:
  ART-0007 gateway logs, ART-0012 app trace,
  ART-0017 DB audit, ART-0021 build manifest.

Next actions:
  Controlled lab reproduction, authorization review,
  remediation at query builder, retest, evidence preservation.
```

Tất cả ID ở ví dụ là giả. **Người đọc phải có thể lần từ mỗi kết luận tới artifact và phạm vi quan sát**, thay vì thấy một đoạn narrative không có nguồn.

## 75. Ma trận nguồn chứng cứ theo loại injection

| Tình huống | Nguồn ưu tiên | Bằng chứng kết quả cần tìm | Giới hạn thường gặp |
| --- | --- | --- | --- |
| SQL injection | Gateway + app trace + DB audit | Statement source, transaction, rows/commit | Parameter redaction, audit gaps |
| Dynamic SQL structure | Code build + query builder trace | Allowlist/constant mapping hoặc raw identifiers | Static code không đủ chứng minh runtime |
| NoSQL operator injection | JSON parse/schema + driver query event | Query object shape, permission/data scope | Structural taint không được log |
| OS command injection | Job/app trace + process event | Executable/argv/exit, file/network effect | Shell vs argv semantics |
| LDAP injection | Filter builder + directory audit | Filter vs DN context, search/result | Directory audit/credentials sensitive |
| XPath/XQuery injection | Expression builder + parser trace | Fixed source/binding, query outcome | Parser logs có thể rất ít |
| SSTI/template injection | Template source/version + renderer | Compile/render path, helper capabilities | Raw template có thể nguy hiểm khi mở |
| Reflected XSS | HTTP request/response + browser | Output context, DOM/script effects | Browser evidence thường không có |
| Stored XSS | Original write + DB version + view | Second-order render và victim scope | Taint mất qua DB |
| DOM XSS | Browser URL/state + DOM | Unsafe client sink, network effects | Backend agent không quan sát |
| CSS/URL injection | Renderer + destination parsing | Applied property/scheme, navigation | Escaping khác policy |
| SSRF | URL source + DNS/proxy/egress | Destination connect/read, response | TLS/redirect/flow aggregation |
| Path traversal | Input + file access/audit | Resolved path, permissions, file effect | Symlink/TOCTOU không có log |
| CRLF/header injection | Proxy/app response bytes | Header parse, downstream behavior | Proxy rewriting/truncation |
| Log injection | Raw text log + structured audit | Fake line vs authoritative event | Parser transformation |
| CSV/formula injection | Raw data + export + sandbox viewer | Cell interpretation trong sheet | Viewer/platform differences |
| Prompt injection | Retrieved source + model/tool traces | Proposed/denied/executed/committed | Model narrative không là proof |
| Tool-driven SQL/OS/SSRF | Model tool args + backend decision + sink | Authorized call, interpreter behavior | Multi-service provenance gaps |

**Lưu ý:** Bảng xác định **nơi cần tìm bằng chứng**, không khẳng định các nguồn này đang có ở mọi hệ thống. Chỉ dựa trên artefact thực thu được.

## 76. Drill: diễn tập preservation bằng dữ liệu giả

Một bài diễn tập có thể tổ chức không chạm production:

1. Tạo isolated test API và synthetic tenants.
2. Ghi một request có marker dạng HTML-like hoặc SQL-like **chỉ để làm data**.
3. Tạo các sự kiện giả ở gateway, app và DB audit với request IDs khác nhau có mapping.
4. Cho một collector bỏ lỡ một khoảng ngắn để mô phỏng log gap.
5. Sinh một versioned log artifact và manifest có digest thật.
6. Tạo working copy và bản redacted.
7. Cho analyst xây timeline; mỗi claim phải có reference.
8. Mô phỏng containment bằng thay config trong test environment.
9. Ghi custody events khi chuyển artifact cho reviewer.
10. Chạy verify digest ở đích.
11. Viết postmortem gồm unknowns và recommendations.
12. Xóa data test sau khi retention exercise kết thúc.

### Tiêu chí đạt

- Không có dữ liệu thật ngoài scope.
- Không có payload được thực thi trên hệ thống production.
- Timestamp, timezone và clock gaps được ghi.
- Original artifact bất biến.
- Derived artifacts có mapping, hash và owner.
- Không tự nhận “payload executed” nếu chỉ thấy WAF alert.
- Không copy secret vào báo cáo.
- Có quyết định containment kèm evidence impact.
- Có handoff receipt từ nhóm phân tích.

**Diễn tập kỹ năng preservation phải đánh giá cả correctness, confidentiality và process discipline**, không chỉ khả năng xuất tệp.

## 77. Bàn giao giữa incident commander, collector và analyst

Vai trò có thể khác nhau theo tổ chức, nhưng một quy trình thường có:

| Vai trò | Trách nhiệm chính |
| --- | --- |
| Incident commander | Quyết định ưu tiên, containment, scope, escalation |
| Evidence collector | Thu artifact được duyệt, ghi collection method/hash |
| Evidence custodian | Quản lý storage, access, retention, transfer logs |
| Security analyst/DFIR | Phân tích working copies, đánh giá bằng chứng |
| Service owner/SRE | Cung cấp build/config/operational context, hỗ trợ an toàn |
| Data privacy/legal | Tư vấn quyền, thông báo, retention/cross-border |
| Application security | Xác minh source→sink/authorization root cause |
| Communications/support | Phát hành thông tin đã xác minh, tránh lộ dữ liệu |

Không phải mọi incident cần đủ vai trò chuyên biệt; có thể kiêm nhiệm, nhưng phải ghi **ai được phê duyệt và ai chịu trách nhiệm**.

### Handoff checklist

```text
[ ] Case and authorization scope
[ ] Artifact inventory and IDs
[ ] Exact source/time window
[ ] SHA-256 or approved integrity check
[ ] Classification and allowed recipients
[ ] Transfer method and verification
[ ] Known gaps/clock skew/transforms
[ ] Containment changes and timestamps
[ ] Analyst questions/next actions
[ ] Retention/legal hold contact
```

## 78. Evidence manifest và custody ledger: dữ liệu nào thuộc nguồn nào?

Nên phân biệt:

### Source metadata

- Đến từ hệ thống: timestamp, event name, request ID, DB transaction ID.
- Có thể do attacker điều khiển một phần: raw query, header, JSON field, HTML, log text.

### Collector metadata

- Đến từ quy trình thu: collector ID, time, method, scope.
- Phải có quyền và tamper protection; không lấy từ raw request.

### Analysis metadata

- Do analyst tạo: hypothesis, finding, confidence, derived artifact ID.
- Có thể thay đổi sau khi có dữ kiện mới; ghi version/review history.

### Control-plane metadata

- Từ hệ thống có thẩm quyền: IAM decision, policy version, action result.
- Cũng cần kiểm integrity/availability và access audit.

**Không cho input hoặc tài liệu từ attacker tự quyết định `case_id`, `severity`, `collected_by`, `authorized` hay `committed` trong report chính thức.** Các field có quyền phải từ đúng workflow/system.

## 79. Mẫu checklist bảo toàn chứng cứ khi phát hiện sự cố

### Khởi động và phân quyền

- [ ] Đã tạo case ID và xác định incident commander/người có quyền?
- [ ] Có ghi nguồn phát hiện, giờ nhận alert và mức tin cậy ban đầu?
- [ ] Đã xác định scope systems/tenants/accounts và time window?
- [ ] Có đánh giá containment khẩn cấp cần thực hiện trước forensic không?
- [ ] Có thông báo data privacy/legal khi cần?
- [ ] Người thu có quyền hợp lệ trên đúng source?
- [ ] Có xác định những việc **không** được làm (không replay, không chạy tool ngoài scope)?
- [ ] Có kế hoạch bảo vệ dữ liệu nhạy cảm/secret trong evidence?

### Thu thập nguồn và thời gian

- [ ] Đã nhận diện logs dễ bị rotation hoặc mất khi pod/process restart?
- [ ] Đã ghi event time, collection time, timezone, clock skew và precision?
- [ ] WAF/CDN/proxy, app và DB audit có được liên kết request/trace IDs?
- [ ] Có ghi original request vs normalized/decoded representation?
- [ ] Có log coverage/sampling/collector health và known gaps?
- [ ] AuthN/AuthZ/tenant context được xác minh từ nguồn đáng tin?
- [ ] Đã kiểm process/queue/worker/network states nếu có nghi command/tool/SSRF?
- [ ] Có giữ build/image digest, source revision, config và policy version?
- [ ] Với XSS có nhìn browser DOM/sanitizer/response, không chỉ server log?
- [ ] Với stored injection có đủ write/read events qua nhiều thời điểm?
- [ ] Với prompt injection có source provenance, model proposal và executor decision?
- [ ] Có phân biệt các nguồn không được instrument và không thể thu?

### Integrity, custody và storage

- [ ] Mỗi artifact có ID, source, owner, method, time window và limitations?
- [ ] Original artifact/bundle được giữ nguyên bytes nếu có thể?
- [ ] Digest đã được tính từ received bytes và lưu có chống sửa?
- [ ] Transfer tới kho bảo quản có verify digest?
- [ ] Có ACL/classification/retention/backup/availability?
- [ ] Có chain-of-custody record cho các lần thu, chuyển, xem, export?
- [ ] Có audit quyền truy cập evidence store?
- [ ] Legal hold/retention được áp đúng scope, không tự kéo dài vô hạn?
- [ ] Working copy tách khỏi preserved original?
- [ ] Mọi normalized/redacted/CSV reports được đánh dấu derived, có transform version?
- [ ] Không mở executable/HTML/CSV/PDF artifact chưa tin cậy bằng viewer có quyền rộng?
- [ ] Không dump raw evidence lên public ticket/chat, source repository hoặc AI prompt?
- [ ] Có bảo vệ signed links/exports khỏi chia sẻ sai scope?
- [ ] Có quy trình xử lý hash mismatch, missing artifact hoặc corrupted export?

### Đánh giá injection và tác động

- [ ] Đã tách **attempt → source reached → sink reached → operation executed → side effect committed**?
- [ ] SQL: Phân biệt raw statement text và bound parameter values?
- [ ] NoSQL: Xem operator/query structure và schema controls?
- [ ] OS command: Xem executable, shell/argv, option and file semantics?
- [ ] Template: Xem template source/data boundary và engine capabilities?
- [ ] HTML/DOM: Xem context và parser behavior thật?
- [ ] LDAP/XPath: Xem filter/DN/expression grammar và parser outcome?
- [ ] SSRF: Xem DNS, redirects, egress và destination connection outcome?
- [ ] Path traversal: Xem resolved path, symlink, ownership và file effects?
- [ ] Prompt injection: Tách model request với backend-authorized actions?
- [ ] Có đánh giá tenant/data scope và privileges lúc sự cố, không chỉ hiện tại?
- [ ] Đã so cross-source logs để tránh log forgery và missing events?
- [ ] Claim nào là observed, inference, hypothesis hoặc unknown?
- [ ] Confidence và limitations có ghi đầy đủ?
- [ ] Có source artifact reference cho mỗi kết luận quan trọng?

### Containment, kết thúc và hậu kiểm

- [ ] Mọi thay đổi WAF, IAM, token, deployment, firewall, data được ghi ai/khi nào/vì sao?
- [ ] Đã ghi containment ảnh hưởng evidence thế nào (restart, log loss, state change)?
- [ ] Có test remediation trong lab với synthetic data trước khi rộng rãi áp dụng?
- [ ] Không tự replay payload trong production hoặc outside authorized scope?
- [ ] Có regression test cho sink/authorization và side effects?
- [ ] Đã xác minh restore/rollback có không gây mất chứng cứ không?
- [ ] Artifact inventory và custody logs được bàn giao cho đúng người?
- [ ] Báo cáo phân biệt được dữ liệu gốc và dữ liệu đã qua redaction?
- [ ] Có timeline và gaps có thể audit lại?
- [ ] Đã cập nhật logging/retention/runbooks sau bài học?
- [ ] Có kế hoạch disposition khi hết retention/legal hold?

## 80. Những hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Giữ file log là đủ.” | Cần nguồn, thời gian, integrity, quyền và chain of custody |
| “Hash file chứng minh nó là log thật.” | Hash kiểm bytes, không chứng minh authenticity trước lúc hash |
| “Mọi bản sao giống nhau về JSON nghĩa cùng raw evidence.” | Serialization/newlines/order có thể đổi bytes |
| “Thu toàn bộ hệ thống luôn tốt nhất.” | Có thể vi phạm privacy, tăng attack surface và overhead |
| “Snapshot cloud nào cũng application-consistent.” | Semantics khác nhau theo service và cấu hình |
| “WAF block alert nghĩa attack đã thành công.” | Có thể đã bị chặn trước app |
| “HTTP 500 nghĩa DB transaction rollback.” | Side effect có thể đã commit trước lỗi response |
| “Không có event trong log nghĩa không xảy ra.” | Có thể do sampling/rotation/agent outage |
| “Client IP từ header luôn đáng tin.” | Phải dựa trusted proxy chain |
| “Container restart không mất gì vì có cloud logging.” | Ephemeral state/previous logs có thể mất |
| “Mở file HTML/log/CSV không có rủi ro.” | Artifact có thể có active content/second-order injection |
| “Sau khi redaction xong có thể xóa original ngay.” | Phụ thuộc custody, retention/legal hold và policy |
| “Đã có screenshot là chứng minh XSS execution.” | Cần DOM/network/script effect evidence |
| “DB record có dữ liệu thì đã có injection.” | Storage data không tự là interpreter execution |
| “IAST trace có sink là đủ khẳng định exploit.” | Cần control context, reachability và effect |
| “Đã thu prompt thì biết tool đã làm gì.” | Cần backend/executor outcome logs |
| “LLM nói ‘đã gửi’ nghĩa email thật đã gửi.” | Kiểm execution/receipt authoritative |
| “Network bytes = exfiltration chắc chắn.” | Cần destination/content/receipt scope |
| “Analyst có quyền admin thì xem mọi data cũng được.” | Collection scope, privacy và purpose limitation vẫn áp dụng |
| “Dọn log để bảo vệ PII trước rồi ghi hash sau.” | Ghi original theo policy, tạo derived redacted copy |
| “Để tránh mất chứng cứ phải trì hoãn containment.” | An toàn hiện tại có thể cần ưu tiên; ghi trade-off |
| “Reproduction lab là original incident evidence.” | Đó là derived verification |
| “Sau hotfix, source hiện tại chứng minh code cũ.” | Phải giữ build/image/config revision lúc incident |
| “Bản export càng nhiều trường càng có giá trị.” | Thu đúng field theo scope và kiểm data classification |
| “Một custody spreadsheet không cần bảo vệ.” | Ledger cũng phải có integrity/access audit |
| “Bản báo cáo narrative đủ, không cần references.” | Mỗi claim cần artifact và limitation |
| “Evidence đã immutable thì không cần backup.” | Vẫn cần availability/recovery và permissions |
| “Legal hold nghĩa giữ tất cả mãi mãi.” | Scope/duration do policy/legal process quyết định |

## 81. Từ điển thuật ngữ

| Thuật ngữ | Giải thích |
| --- | --- |
| **Evidence** | Thông tin/vật chứng dùng để kiểm chứng sự kiện |
| **Preservation** | Bảo toàn integrity, provenance và khả năng truy nguyên |
| **Acquisition** | Thu/copy/snapshot chứng cứ có kiểm soát |
| **Chain of custody** | Nhật ký liên tục ai quản lý/chuyển/xử lý artifact |
| **Artifact** | File/log/snapshot/record/trace được lưu như chứng cứ |
| **Original** | Dữ liệu gốc ở source hoặc bản preserved ban đầu |
| **Working copy** | Bản để phân tích, giữ original không đổi |
| **Derived evidence** | Dữ liệu đã convert/normalize/redact từ original |
| **Hash/digest** | Giá trị kiểm tra tính toàn vẹn byte-level |
| **SHA-256** | Thuật toán băm cryptographic thường dùng cho integrity |
| **WORM** | Write once, read many, lưu giữ khó thay/xóa trong retention |
| **Immutable/versioned store** | Kho hạn chế overwrite/xóa và/hoặc lưu version |
| **Volatile evidence** | Dữ liệu dễ mất khi process/connection/pod kết thúc |
| **Order of volatility** | Ưu tiên nguồn có nguy cơ mất nhanh |
| **Timestamp/clock skew** | Thời gian ghi và độ lệch giữa nguồn clock |
| **Provenance** | Nguồn gốc và lịch sử biến đổi của dữ liệu |
| **Redaction** | Loại/che nội dung nhạy cảm trong bản chia sẻ |
| **Classification** | Nhãn độ nhạy và quy tắc truy cập/retention |
| **Legal hold** | Yêu cầu giữ chứng cứ theo quy trình pháp lý/phê duyệt |
| **Retention/disposition** | Thời hạn giữ và xử lý kết thúc vòng đời |
| **WAF** | Web Application Firewall, theo dõi/chặn một số mẫu web attack |
| **IAST** | Kiểm thử bảo mật có instrumentation và data-flow evidence ở runtime |
| **Sink** | Điểm dữ liệu có thể bị diễn giải theo grammar/quyền nhạy cảm |
| **Taint** | Tính chất dữ liệu có nguồn không tin cậy |
| **Correlated event** | Sự kiện được liên kết bằng ID/timeline có kiểm chứng |
| **False positive** | Tín hiệu cảnh báo không đại diện lỗi thực trong context |
| **Log forging** | Tạo nội dung khiến text log trông như record khác |
| **Exfiltration** | Chuyển dữ liệu ngoài phạm vi được phép |
| **Committed side effect** | Tác động đã được hệ thống có thẩm quyền xác nhận |
| **DFIR** | Digital Forensics and Incident Response |
| **Containment** | Hành động giới hạn rủi ro/sự cố đang diễn ra |
| **Confidence statement** | Mức chắc chắn của kết luận và giới hạn quan sát |
| **Evidence manifest** | Danh mục artifacts, nguồn, hash và metadata |
| **Custodian** | Người/nhóm chịu trách nhiệm bảo quản chứng cứ |

## 82. Ghi nhớ

**Preserve evidence** là một năng lực cốt lõi trong ứng phó sự cố injection: giữ cho bằng chứng về **source, dữ liệu, interpreter sink, quyền và tác động thực** được bảo toàn, có thể kiểm chứng và có trách nhiệm.

Mười nguyên tắc quan trọng:

1. **Ưu tiên an toàn hiện tại:** Preserve khi có thể, nhưng không trì hoãn containment cấp bách; ghi lại trade-offs.
2. **Thu đúng phạm vi:** Chọn sources/time window/tenants theo giả thuyết và quyền, không sao chép mọi thứ.
3. **Giữ dữ liệu dễ mất trước:** Process, queue, pod, ephemeral logs và short-retention audit có thể biến mất nhanh.
4. **Giữ original và provenance:** Metadata, build/config version, time, clock skew và collection method là một phần của evidence.
5. **Kiểm toàn vẹn có giới hạn:** Hash, immutable storage và custody logs hỗ trợ; một hash đơn lẻ không chứng minh authenticity.
6. **Không làm thay đổi chứng cứ vô tình:** Working copies, safe viewers, ghi transforms và không chạy lại payload production.
7. **Bảo vệ secrets/PII:** Raw artifacts hạn quyền, redaction/derived reports rõ, retention/legal hold theo chính sách.
8. **Liên kết nhiều nguồn:** WAF→app→DB/process/browser/tool, không kết luận từ một alert hoặc một dòng log.
9. **Phân biệt attempt và effect:** Request observed, sink reached, operation executed và side effect committed là các mức khác nhau.
10. **Bàn giao có kiểm toán:** Mọi artifact và claim có ID, owner, chain of custody, hash/manifest, known gaps và next actions.

**Bất biến quan trọng nhất:** **Chứng cứ chỉ có giá trị khi người điều tra có thể chứng minh nó đến từ đâu, đã được xử lý như thế nào và giới hạn kết luận là gì. Khi nghi ngờ SQL/NoSQL, OS command, LDAP/XPath, template, XSS hoặc prompt injection, phải giữ an toàn cả dữ liệu bị tác động, interpreter/tool outcomes và quyền thực thi—không để chính quá trình điều tra làm mất, làm đổi, phát tán hoặc vô tình thực thi nội dung chưa tin cậy.**










