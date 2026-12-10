# Bảo vệ dữ liệu nhạy cảm trong mẫu lỗi, báo cáo và nhật ký

**Chương:** Quản trị chất lượng  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt

Một kiểm tra chất lượng phát hiện 37 hồ sơ thanh toán có `account_number` sai định dạng. Người triển khai muốn điều tra nhanh nên thêm lệnh `log.error("invalid row: {}", row)`, đồng thời xuất 20 bản ghi lỗi đầu tiên lên dashboard. Rule phát hiện đúng, nhưng nhật ký và báo cáo có thể trở thành **một sự cố rò rỉ dữ liệu mới**: đối tượng được ghi có thể chứa tài khoản, email, tên, số điện thoại, địa chỉ, token xác thực hoặc những trường nhạy cảm mới xuất hiện sau schema evolution. Thậm chí nếu chỉ hiển thị “5 dòng mẫu” mà không kiểm nhóm nhỏ, tenant, mục đích sử dụng và quyền truy cập, bản ghi có thể bị tái nhận dạng.

Trong `DATA_QUALITY`, hệ thống phải đánh giá dữ liệu theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, thực hành profiling, quy tắc/metrics, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Nhưng độ chính xác của kiểm tra **không cho phép** sao chép mọi giá trị thô vào mọi kênh quan sát. Mục tiêu quản trị là giữ **khả năng xác minh** và **giảm tối đa dữ liệu nhạy cảm tiếp xúc**, đồng thời ngăn mất dấu chứng cứ do ẩn dữ liệu quá mức.

Bài học xây dựng một thiết kế nhất quán cho ba loại đầu ra:

1. **Mẫu lỗi (*invalid-data samples*)** hỗ trợ phân tích nguyên nhân nhưng chỉ lộ các trường cần thiết cho vai trò/mục đích cụ thể.
2. **Báo cáo chất lượng (*quality reports*)** truyền đạt phạm vi, tỷ lệ, bằng chứng, độ bao phủ và mức độ nghiêm trọng; không tự biến thành bản sao của dữ liệu nguồn.
3. **Nhật ký và cảnh báo (*logs/alerts/traces*)** giúp vận hành theo thời gian thực bằng metadata đã cho phép, không chứa raw payload, secret hay thông tin có thể tái nhận dạng không cần thiết.

Mọi tên nguồn, ID, thời gian, bản ghi và chính sách minh họa dưới đây là **dữ liệu giả lập cho mục đích học tập**, không phải dữ liệu khách hàng thật hoặc quy trình pháp lý của một tổ chức cụ thể. Khi áp dụng thực tế, retention, permission, lawful basis, quyền dữ liệu và mức tiết lộ phải tuân theo hợp đồng, quy định áp dụng và chính sách đã được bộ phận có thẩm quyền phê duyệt.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **dữ liệu nhạy cảm trực tiếp, gián tiếp, bí mật xác thực, dữ liệu hạn chế sử dụng và metadata dễ tái nhận dạng**.
2. Xây dựng **data classification & purpose policy** cho source field, nested JSON path, data product, rule, evidence và sink.
3. Thiết kế **threat model** và luồng từ raw/quarantine đến protected evidence, sanitized sample, aggregate report, dashboard, log, trace và notification.
4. Phân biệt **redaction, masking, generalization, pseudonymization, tokenization, HMAC, encryption và anonymization**; biết giới hạn của từng kỹ thuật.
5. Tạo sample lỗi có **allowlist, deterministic error reason, scope, sample budget, ACL và expiry**, tránh `SELECT *` và `row.toString()`.
6. Bảo vệ báo cáo bằng aggregation, ngưỡng nhóm nhỏ, query restriction, kiểm liên kết giữa nhiều lần truy vấn và hạn chế secondary use.
7. Bảo vệ log theo **structured logging, safe metadata schema, no secrets, no exception payload leakage, sink isolation và retention**.
8. Viết SQL PostgreSQL để soạn bảng metadata, phát hiện field classification gaps, tạo báo cáo chỉ số an toàn và quản lý evidence references.
9. Viết Java 17+ để xây **sanitized diagnostic event** theo allowlist, typed error codes và secret-backed keyed pseudonyms không rò raw values.
10. Thiết kế safe DQ measurement cho cả sáu chiều mà không xóa thông tin cần để phát hiện missing source, invalid values, duplicate effects hay checker outage.
11. Thực hiện phân quyền, audit, deletion/erasure, incident response, key rotation và kiểm privacy regressions theo policy.
12. Kiểm soát các **trường hợp biên**: unknown new fields, nested payload, small groups, multi-tenant access, stale cache, exports, support tickets và test fixtures.

## 1. Vì sao hệ thống đo chất lượng cũng là một hệ thống xử lý dữ liệu nhạy cảm?

### 1.1. Những nơi bản ghi lỗi bị sao chép ngoài dự kiến

Một bản ghi đi qua:

~~~text
Producer -> Raw ingestion -> Validator -> Quarantine
                                  |
                  +---------------+------------------+
                  |               |                  |
                  v               v                  v
          Error samples     DQ metrics/report     Logs/traces/alerts
                  |               |                  |
                  v               v                  v
             Analyst UI      BI/exports         Pager/chat/tickets
                  |               |                  |
                  +---------------+------------------+
                                  |
                           Secondary copies
                       (screenshots, cache, backups)
~~~

Một field `customer_email` chỉ được phép trong protected source database có thể bị sao chép vào bảng `dq_errors`, JSON message của Kafka DLQ, trace attribute, APM vendor, Slack incident, email đính kèm, file CSV hoặc môi trường staging. Từ đó **số bản sao và số người truy cập** tăng lên mà chủ sở hữu ban đầu không thấy.

### 1.2. “Có quyền chạy DQ” không đồng nghĩa “có quyền xem raw values”

Một data quality service có thể được ủy quyền **đo** một field nhạy cảm nhưng người xem dashboard chỉ cần:

~~~text
rule: EMAIL_FORMAT_VALID
scope: tenant A, daily partition
evaluated: 20,000 eligible business IDs
invalid: 37 distinct business IDs
coverage: COMPLETE
sample: 5 error cases with safe references
status: FAIL
~~~

Người xem không cần `customer_email` thật. Khi cần xác định lỗi parser trong môi trường bảo vệ, một người điều tra được cấp quyền có thể truy cập **raw evidence qua workflow riêng**, bị audit, có thời hạn, có purpose và field restrictions. Quyền đó không truyền tự động sang người nhận dashboard hoặc on-call.

### 1.3. Bảo vệ không được làm mù kiểm soát chất lượng

Ba hành vi sai:

- **Lộ quá nhiều:** ghi toàn bộ raw row để có thông tin điều tra.
- **Che quá mức:** xóa cả source snapshot, rule, error code, expected/observed counts khiến không còn chứng cứ.
- **Làm sai phép đo:** bỏ toàn bộ sensitive records khỏi denominator mà vẫn báo 100% quality.

Thiết kế đúng tách:

\[
\text{Protected raw evidence}
\;\longrightarrow\;
\text{Authorized measurement}
\;\longrightarrow\;
\text{Purpose-limited safe outputs}.
\]

Điều được bảo vệ là **giá trị nhạy cảm** và quyền sử dụng; điều phải giữ là **ngữ cảnh kỹ thuật an toàn có thể tái lập**.

## 2. Thuật ngữ, mô hình đe dọa và ranh giới tin cậy

### 2.1. Nhóm thông tin có thể cần bảo vệ

| Nhóm | Ví dụ | Nguy cơ |
| --- | --- | --- |
| **Định danh trực tiếp** | Họ tên, email, số điện thoại, địa chỉ chi tiết, ID cá nhân. | Nhận dạng cá nhân; tiếp cận trái phép. |
| **Định danh gián tiếp/quasi-identifiers** | Tuổi chính xác, vị trí, tổ hợp ngày/thiết bị, mã vùng, tổ hợp thuộc tính hiếm. | Tái nhận dạng qua liên kết. |
| **Tài chính/nhạy cảm theo ngữ cảnh** | Số tài khoản, mã giao dịch nội bộ, amount/currency, thông tin đối soát. | Lộ trạng thái và hành vi tài chính. |
| **Đặc biệt nhạy cảm theo policy** | Dữ liệu sức khỏe, sinh trắc, thông tin trẻ em hoặc nội dung yêu cầu giới hạn nghiêm ngặt. | Tác động cao và yêu cầu hạn chế cụ thể. |
| **Secrets/credentials** | Password, access token, refresh token, API key, private key, session cookie. | Có thể dẫn đến chiếm quyền; phải chặn khỏi mọi log. |
| **Metadata nhạy cảm** | Tên tenant, asset lineage, internal URL, source path, lookup key, access pattern. | Tiết lộ cấu trúc nội bộ hoặc hỗ trợ tái nhận dạng. |
| **Kết quả suy luận** | Fraud score, flags sức khỏe, segment rủi ro, các kết hợp rule outcomes. | Tiết lộ thuộc tính được suy ra dù raw fields đã che. |

“Không có tên người” **không đồng nghĩa vô danh**. Một token ổn định liên kết hàng nghìn sự kiện của cùng một đối tượng có thể là dữ liệu **giả danh** cần bảo vệ.

### 2.2. Data classification theo trường *và* theo ngữ cảnh

Một policy có thể phân:

~~~text
PUBLIC                 có thể công bố rộng khi được duyệt
INTERNAL               chỉ trong tổ chức/nhóm được phép
CONFIDENTIAL           giới hạn theo role + purpose
RESTRICTED_PERSONAL    định danh hoặc thuộc tính nhạy cảm
SECRET                 credentials, cryptographic secrets
UNKNOWN                chưa được phân loại -> không tự xuất
~~~

Đây chỉ là ví dụ phân cấp để dạy, không phải một chuẩn pháp lý bắt buộc. Mỗi source field cần:

~~~text
asset_id / field_path / schema_version
classification / business_owner / steward
allowed_purposes / allowed_processing
approved_diagnostic_projection
allowed_sinks / masking_strategy
retention_class / region/tenant constraints
effective_from / effective_to
classification_reviewed_at / policy_version
~~~

Classification phải áp vào **nested payload**, dynamic map keys, arrays, JSON, new CDC columns và **derived fields**. Nếu schema mới thêm `credentials.access_token`, rule lấy `row.toString()` không được biến nó thành log chỉ vì trường chưa có trong danh sách cấm.

### 2.3. Threat actors và trust boundaries

Những đối tượng cần xét:

- Developer/analyst có quyền xem log nhưng không có quyền truy cập raw PII.
- Người nhận pager, chat channel, support ticket hoặc báo cáo email.
- Tài khoản service bị cấp quyền quá rộng.
- Hệ thống observability, analytics hoặc vendor bên ngoài được tích hợp.
- Người dùng có quyền lọc dashboard theo tenant/nhóm nhỏ để suy ra bản ghi.
- Người truy cập backup/export/cache ngoài luồng retention.
- Người vô tình đưa sample vào prompt AI, công cụ debug hoặc tài liệu chia sẻ.

**Ranh giới tin cậy chính:**

~~~text
PROTECTED DATA PLANE:
  raw source, quarantine payloads,
  restricted evidence vault

MEASUREMENT/CONTROL PLANE:
  rule execution, scalar metrics, sanitized case refs,
  policy decisions and audit

CONSUMER/OBSERVABILITY PLANE:
  dashboards, alerts, logs, tracing,
  tickets, email, BI exports
~~~

Một bản ghi vượt sang plane có phạm vi người đọc rộng hơn cần có **transform được phê duyệt**, không chỉ là `SELECT columns` do người viết query tùy chọn.

### 2.4. Năm mục tiêu phòng vệ

1. **Minimize:** thu thập, hiển thị và lưu ít nhất nhưng đủ.
2. **Segregate:** giá trị thô và output quan sát/điều phối ở các kho/quyền khác nhau.
3. **Authorize:** truy cập theo identity, tenant, purpose, role, thời hạn; default deny.
4. **Verify:** thử nghiệm chống leakage, xem log/export thực tế, kiểm quyền và coverage.
5. **Expire:** xóa hoặc giảm quyền theo retention/erasure policy, bao gồm cache/derived artifacts khi áp dụng.

Một giải pháp chỉ **mã hóa at-rest** nhưng xuất raw values cho log recipients không thỏa những mục tiêu trên.

## 3. Những kỹ thuật che và bảo vệ dữ liệu khác nhau thế nào?

### 3.1. Đừng gọi tất cả là “ẩn danh”

| Kỹ thuật | Tác dụng | Có phục hồi gốc? | Hạn chế |
| --- | --- | --- | --- |
| **Redaction** | Loại bỏ toàn bộ giá trị khỏi output. | Không từ output; raw vault vẫn có thể tồn tại. | Mất nội dung để debug nếu không có reference bảo vệ. |
| **Masking** | Hiển thị một phần, ví dụ kiểu dữ liệu/độ dài hoặc một ít ký tự đã duyệt. | Có thể suy ra gốc khi domain nhỏ. | Không phải vô danh; không hiển thị suffix mặc định. |
| **Generalization** | Đổi tuổi chính xác thành khoảng, vị trí thành vùng rộng. | Không chắc từ một output. | Nhóm nhỏ/kết hợp vẫn tái nhận dạng. |
| **Pseudonymization** | Thay ID bằng giả danh có thể liên kết. | Có thể qua mapping/key/suy luận. | Vẫn cần ACL, retention và policy. |
| **Tokenization** | Thay bằng token, mapping trong vault riêng. | Có nếu có vault/quyền detokenize. | Token ổn định vẫn có linkability risk. |
| **Keyed HMAC** | Tạo mã xác thực theo secret key để so/link trong scope được phép. | Không phục hồi trực tiếp. | Không tự ẩn danh; key/nonce/scope và linkability quan trọng. |
| **Encryption** | Bảo vệ confidentiality trong storage/transport. | Có khi giải mã bằng key. | Access hợp lệ vẫn có thể đọc, logs có thể lộ plaintext. |
| **Anonymization** | Biến dữ liệu thành không còn khả năng xác định đối tượng theo tiêu chí rủi ro/pháp lý áp dụng. | Không dễ/không thể theo mô hình đánh giá. | Là kết quả đánh giá theo ngữ cảnh, không phải chỉ chạy SHA-256. |

### 3.2. Vì sao SHA-256 của email/điện thoại không đủ?

Email, số điện thoại và các danh sách ID có **không gian đoán được**. Attacker có thể thử nhiều candidate values và so digest, đặc biệt nếu hash cố định được dùng qua nhiều báo cáo. Hash không salt cũng cho phép join giữa datasets. Salt công khai có thể giảm bảng tra cứu dùng sẵn nhưng **không loại** nguy cơ đoán dictionary trên input entropy thấp.

Nếu yêu cầu liên kết case của một đối tượng mà không hiện giá trị:

- Ưu tiên **opaque random case ID** chỉ dùng trong kho RCA/DQ, mapping do evidence service quản lý.
- Nếu thật sự cần pseudonym ổn định, dùng **HMAC với secret quản lý qua KMS/secret manager**, scope/domain separation, tenant/purpose policy và key version.
- Không dùng cùng pseudonym trên tất cả services/tenants hoặc log sinks.
- Không gửi HMAC keys hoặc raw input qua logs; không lưu các token dễ liên kết công khai vô thời hạn.
- Khi tiêu chí privacy yêu cầu, bỏ linkability bằng token ngẫu nhiên theo incident thay vì ổn định theo con người.

### 3.3. HMAC không thay access control

Một HMAC có thể che raw `account_number` khỏi người nhận log, nhưng kẻ có khả năng xem nhiều incidents vẫn có thể quan sát cùng token xuất hiện, số lần/khung giờ/tần suất. Trong một số bối cảnh đó đủ để suy đoán hoạt động nhạy cảm. Vì vậy **giảm mục đích và thời hạn của token** là quan trọng ngang bảo vệ secret.

### 3.4. Redaction allowlist tốt hơn denylist regex

**Denylist** chỉ che những tên field biết trước; dễ bỏ sót nested fields, alias, case folding, query parameter, serialized exception hoặc key mới.

**Allowlist** tạo message từ các trường đã duyệt:

~~~text
ALLOWED:
  incident_id, rule_id, rule_version, dimension,
  source_class, business_period,
  snapshot_ref, measurement_state,
  error_code, aggregate_count, safe_evidence_ref

DENIED by default:
  raw_row, source_payload, email, account, phone,
  address, auth_token, secret, arbitrary JSON metadata
~~~

Những trường “ALLOWED” vẫn phải kiểm **tenant scope, URI/ref sanitization, max length, type, URL/query-string và value provenance**. Ví dụ `error_code` chỉ được lấy từ enum do chương trình định nghĩa, không được nhận raw exception message làm code.

## 4. Kiến trúc tách dữ liệu lỗi, metric và evidence

~~~mermaid
flowchart TD
    P[Producer + manifest] --> R[Protected raw snapshots]
    R --> V[Authorized DQ validators]
    V --> O[Typed measurement result]
    V --> Q[Restricted quarantine / evidence vault]
    O --> S[Sanitization + policy gate]
    Q --> S
    C[Classification + purpose + tenant policy] --> S
    S --> G{Approved for sink + audience?}
    G -->|Yes| A[Safe aggregate report]
    G -->|Yes| L[Structured safe logs / alerts]
    G -->|Yes| E[Opaque case references]
    G -->|Unknown/No| H[Hold / redact / deny]
    E --> I[Audited investigation request]
    I --> J{Authorized access by purpose?}
    J -->|Yes| K[Time-bound protected evidence view]
    J -->|No| H
    A --> D[Dashboard]
    L --> N[Pager / ticket / monitoring]
~~~

**Các điểm then chốt:**

- Validator có thể xem raw field trong một **trusted processing boundary** được phê duyệt, nhưng phần xuất chỉ giữ **typed result + safe evidence ref**.
- Quarantine không mặc định là “vùng ai debug cũng xem được”. Nó là dữ liệu bảo vệ, có phân quyền và lifecycle riêng.
- Sanitization phải xảy ra **trước serialization/transport/log sink**, không chỉ dùng UI CSS che rồi để API trả raw.
- Evidence URL/ref phải là opaque identifier, **không chứa raw key trong path/query** và không tự cấp quyền qua việc biết link.
- Policy fail-closed khi `classification=UNKNOWN`, thiếu owner, thiếu purpose hoặc sink chưa được duyệt.
- Quyền mở evidence cần xác thực ở thời điểm truy cập, không dựa vào vai trò của người đã tạo incident.

## 5. Ca học tập: email không hợp lệ trong thanh toán

Một hệ thống giả lập `payment_events` có:

~~~text
required tenant = A
source = CHECKOUT
business_date = 2026-12-09
manifest state = COMPLETE
expected current logical events = 20,000
observed current logical events = 20,000
invalid email-format rule findings = 37
sample request = 5 cases
sink = shared DQ dashboard + on-call alert
~~~

Những con số này chỉ đúng nếu đủ authoritative source manifest, đúng **grain**, rule đã chạy `COMPLETE` và có chính sách applicability cho email field. Nếu email là optional hoặc suppressed, denominator phải theo policy, không mặc định mọi event đều eligible.

### 5.1. Phản ví dụ cần tránh

~~~java
// KHÔNG LÀM: raw event có thể chứa PII/secret field mới.
logger.error("Invalid payment row: {}", paymentRow);

// KHÔNG LÀM: thông tin lỗi có thể chứa input đã deserialize.
logger.error("Failed parsing payload", exception);

// KHÔNG LÀM: đưa nguyên email và account vào report.
exportCsv("SELECT * FROM invalid_payments");
~~~

Điều nguy hiểm không chỉ là `email`: `toString()`/exception stack có thể include API tokens, headers, full URL, SQL literal parameters, JSON body hoặc database driver message.

### 5.2. Mẫu đúng về mặt thiết kế

~~~text
measurement:
  rule_id=EMAIL_FORMAT_VALID
  rule_version=3
  dimension=VALIDITY
  scope_ref=scope-20261209-A-checkout
  expected_eligible=20000
  completed_evaluations=20000
  invalid_distinct_keys=37
  measurement_state=COMPLETE
  outcome=FAIL

safe_sample:
  case_ref=dqcase_f8e3... (opaque, random)
  error_code=INVALID_EMAIL_FORMAT
  field_class=RESTRICTED_PERSONAL
  observed_value=[REDACTED]
  length_bucket=MEDIUM (only if policy approved)
  source_snapshot_ref=protected-snap-ref

safe_log:
  incident_ref=inc_...
  rule_id=EMAIL_FORMAT_VALID
  error_code=INVALID_EMAIL_FORMAT
  affected_count=37
  evidence_ref=evidence_...
~~~

Ngay cả `length_bucket` cũng không tự an toàn: với tenant có một khách hàng hoặc hiếm lỗi, đây có thể là thông tin có thể suy ra. **Default** là bỏ giá trị và thuộc tính dẫn xuất nếu không có nhu cầu/approval rõ.

### 5.3. Mối quan hệ với sáu chiều DQ

| Dimension | Metric/report hợp lý | Raw sample rủi ro |
| --- | --- | --- |
| **Completeness** | Missing expected IDs, coverage, field-null counts. | Không dump toàn bộ rows của một nguồn vắng; keys có thể định danh. |
| **Validity** | Error code theo type/field, invalid-rate. | Không đưa observed email/phone/account vào report. |
| **Accuracy** | Số keys sai amount theo authoritative ledger, threshold. | Không hiện số dư/số tài khoản/ledger payload công khai. |
| **Consistency** | Orphan count, mismatch source/reference scope. | Parent/child IDs hoặc join keys có thể tiết lộ quan hệ khách hàng. |
| **Uniqueness** | Distinct duplicate business operations, retry count. | Duplicate identifiers có thể cho thấy hành vi tài chính. |
| **Timeliness** | Delay bucket, source readiness, business deadline. | Timestamps/location tổ hợp có thể tái nhận dạng. |

Quy tắc DQ vẫn phải dùng **đủ source records theo contract** khi đo; chỉ **output cho người xem không có quyền** mới cần giảm/ẩn trường. Không được đạt privacy bằng cách bỏ sensitive records khỏi chất lượng, khiến completeness/accuracy có vẻ tốt giả.

## 6. Data classification và chính sách theo mục đích

### 6.1. Phân loại không chỉ dựa tên cột

Tên `id`, `value`, `key`, `metadata` hoặc `payload` có thể ẩn:

~~~text
customer_id                  định danh cá nhân gián tiếp
transaction_ref              có thể truy đến giao dịch
device.fingerprint           định danh thiết bị dài hạn
extra_fields["contact"]      dữ liệu cá nhân ở map động
request.headers.authorization  credential, SECRET
fraud_model.explanation      suy luận nhạy cảm
source_path                  có thể chứa account/email
exception.message           có thể chứa literal input
~~~

**Classification phải là một hợp đồng có version**, lấy từ schema registry/data catalog và được reviewer xác minh. Nếu một field chưa có policy, downstream serializer không nên mặc định nó là non-sensitive.

### 6.2. Purpose binding

Một field có thể dùng để **kiểm hợp lệ** nhưng không được dùng để **phân tích sản phẩm khác** hoặc gửi cho bên ngoài. Lưu quyền theo mục đích:

| Purpose | Dữ liệu cần | Kho/đầu ra |
| --- | --- | --- |
| `DQ_MEASURE` | Raw values trong boundary đã phê duyệt để chạy rule. | Chỉ validator; output là metric và verdict. |
| `DQ_TRIAGE` | Error code, field path class, scope, sample reference. | UI nội bộ đã sanitize. |
| `DQ_DEEP_INVESTIGATION` | Một số raw records đúng vụ việc. | Evidence vault có approval + audit + expiry. |
| `BUSINESS_REPORTING` | Aggregate theo phân khúc/period được duyệt. | Dashboard/BI với suppression rules. |
| `ONCALL_NOTIFICATION` | Severity, run ID, rule, impact, safe refs. | Pager/chat không chứa raw samples. |
| `MODEL_TRAINING` | Các features có consent/governance cho training. | Không suy quyền từ `DQ_MEASURE`. |

Không đưa một field vào log chỉ vì validator có thể đọc nó. **Khả năng kỹ thuật** của service account không thay thế **permission theo mục đích**.

### 6.3. Decision matrix cho field × sink

Ví dụ:

| Field/nhóm | Protected evidence | Internal DQ sample | Aggregate report | Pager / trace |
| --- | --- | --- | --- | --- |
| `rule_id` kiểu enum | Có | Có | Có | Có |
| `dimension` | Có | Có | Có | Có |
| `business_date` | Có | Có nếu scope được duyệt | Có thể tổng hợp | Dùng scope alias nếu nhạy cảm |
| `customer_email` | Chỉ authorized raw | **Không** | Không | Không |
| `account_number` | Chỉ authorized raw | **Không** | Không | Không |
| `auth_token` | Không sao chép; secret hygiene | Không | Không | Không |
| `case_ref` ngẫu nhiên | Có | Có | Không nhất thiết | Chỉ approved opaque ref |
| `invalid_count` | Có | Có | Có khi ngưỡng đủ | Có khi quy mô đủ/đã duyệt |
| `error_code` allowlist | Có | Có | Có | Có |
| `raw_error_message` | Chỉ vùng protected nếu thật sự cần và được kiểm | Không | Không | Không |
| `pseudonym` ổn định | Chỉ khi purpose/ACL cho phép | Không mặc định | Không | Không |

Đặc biệt, **access token / password** không nên được giữ trong cả protected evidence nếu không cần. Có thể chỉ giữ `credential_present=true` và kiểm khả năng rò theo phạm vi có quyền, rồi xoay/thu hồi credential bị lộ.

### 6.4. Khi field nhạy cảm có giá trị rỗng

Một rule `phone_required` có thể chỉ cần kiểm `NULL/blank` và đếm. Không cần log chuỗi số điện thoại khi nó không rỗng. Một rule email format cần kiểm cấu trúc, nhưng output vẫn có thể chỉ là `INVALID_EMAIL_FORMAT` hoặc subcode kiểu `MISSING_AT_SIGN` do chương trình định nghĩa, **không xuất nội dung email**.

Một rule số tài khoản hợp lệ không nên lộ `last4` mặc định: bốn ký tự cuối có thể là quasi-identifier khi kết hợp thời điểm, địa điểm và merchant.

### 6.5. Rule/version/field coverage

Một chính sách hợp lệ phải xác minh rằng tất cả:

~~~text
source schema fields
derived fields / nested JSON paths
error samples
report dimensions
log attributes / exception handlers
data exports / caches
~~~

đều có **classification/sink policy** phù hợp. Trường mới xuất hiện qua schema evolution và chưa phân loại phải được xử lý như **UNKNOWN**. Không để log có dynamic key kiểu `tags[fieldName]=rawValue` mở đường bypass allowlist.

## 7. Thiết kế mẫu lỗi an toàn (*safe error sampling*)

### 7.1. Mẫu lỗi trả lời câu hỏi nào?

Một analyst điều tra `INVALID_EMAIL_FORMAT` cần biết:

- Rule/version áp dụng và **đối tượng eligible**.
- Loại lỗi (missing separator, forbidden encoding, wrong type), nếu taxonomy an toàn.
- Phạm vi tenant/source/business period và source snapshot.
- Số lượng affected **distinct business IDs**, missing/extra/unknown metrics.
- Tình trạng parser/validator, output stage, quarantine decision.
- **Opaque case reference** để yêu cầu deeper evidence khi có quyền.

Họ **không nhất thiết cần** email thật. Khi có case phức tạp yêu cầu xem raw value, truy cập theo **JIT approval** tại protected evidence vault, không copy vào global BI export.

### 7.2. Các kiểu lấy mẫu

| Phương pháp | Khi nào phù hợp | Lưu ý bảo mật/đúng số |
| --- | --- | --- |
| First N errors | Triage nhanh trong một batch. | Order phụ thuộc partition; không đại diện, không dùng raw columns. |
| Reservoir sample | N lỗi đi qua stream, giới hạn bộ nhớ. | Cần snapshot/window và RNG; sample không là denominator. |
| Stratified sample | Kiểm mỗi `error_code/source/field`. | Nhóm nhỏ có nguy cơ tái nhận dạng; cần min-group policy. |
| Deterministic sample theo HMAC | So sánh consistency giữa runs trong scope được duyệt. | Stable token/linkability, key và purpose governance. |
| Synthetic/minimized reproduction | Debug parser/transform mà không dùng dữ liệu thật. | Phải giữ đặc tính lỗi cần thiết, không dùng secrets giả trông như thật. |
| Targeted evidence lookup | Điều tra một case critical có approval. | Chỉ qua vault, audit và time-bound authorization. |

**Sample N=5** không đồng nghĩa **invalid count=5**. Cần giữ `total_invalid_distinct_keys=37`, `sampling_method`, `sample_size=5`, `population/eligible count` và `snapshot` để người đọc không hiểu nhầm.

### 7.3. Thiết kế hai lớp sample

~~~text
Protected case:
  opaque_case_id
  source_snapshot_id
  source_business_key (restricted)
  raw_payload_ref (restricted vault)
  policy_version / created_at / expires_at

Shareable sample:
  opaque_case_id (approved alias)
  rule_id / error_code / dimension
  field_class
  source_scope_alias / period bucket
  observed_value = REDACTED
  measurement_evidence_ref
  no raw identifiers or secrets
~~~

Protected case ID có thể được map vào alias ngắn hạn khác cho dashboard để hạn chế liên kết lâu dài. **Opaque reference không là bearer token**: chỉ biết ID không cấp quyền đọc raw.

### 7.4. Chọn giá trị thay thế một cách hữu ích

Giả sử rule phát hiện:

~~~text
error_code = INVALID_DATE
expected_type = ISO_DATE
observed_type = STRING
parse_failure_category = OUT_OF_RANGE
raw_value = [REDACTED]
~~~

Thông tin `OUT_OF_RANGE` thường đủ để sửa parser hoặc contract mà không cần ngày sinh thật. Nhưng nếu ngay cả việc có `INVALID_DATE` trong một nhóm hiếm cũng tiết lộ tình trạng của một người, báo cáo nên dùng **aggregate hoặc suppression**.

### 7.5. Tránh leak qua sample ordering và stable offsets

`ORDER BY email`, `ORDER BY account_number` hoặc sample first N theo logical ID mang tính định danh có thể tạo **kênh rò qua vị trí/thứ tự** dù giá trị đã mask. Tránh xuất `row_number`, `file_path` hoặc Kafka offset khi bên nhận có thể suy ra cá nhân từ source công khai. Nếu cần replay/debug, giữ physical receipt identity trong protected evidence service.

### 7.6. Source hoàn toàn không gửi dữ liệu

Với expected source có 0 observed rows:

~~~text
expected source scope: required
manifest state: MISSING
observed records: 0
sample rows: 0
measurement: PENDING/UNKNOWN or CHECK_ERROR/UNKNOWN
report: "SOURCE_NOT_READY"
~~~

**Mẫu lỗi rỗng không được hiểu là dữ liệu tốt.** Phải có source registry riêng để cảnh báo cả khi không có sample row nào. Nếu manifest authoritative `COMPLETE` expected=0 và actual=0, đó là `COMPLETE_ZERO` đúng ngữ cảnh; tỷ lệ 0/0 là N/A.

## 8. Báo cáo DQ an toàn: aggregate, suppression và chống suy diễn

### 8.1. Một báo cáo an toàn vẫn phải nói sự thật

Ví dụ:

~~~text
Asset: payment_events
Rule: EMAIL_FORMAT_VALID
Tenant scope: A (authorized viewer)
Business period: 2026-12-09
Expected current logical events: 20,000
Evaluated eligible events: 20,000
Invalid distinct business IDs: 37
Measurement state: COMPLETE
Outcome: FAIL
Coverage: 100%
Sample access: restricted evidence workflow
~~~

Không in danh sách 37 email. Nếu người xem không được phép biết **tenant A có 37 sự kiện lỗi** (vì quy mô nhỏ/nhạy cảm), cần suppress/generalize giá trị theo audience policy, nhưng **không được đổi metric gốc thành 0**; lưu giá trị thực trong protected measurement store.

### 8.2. Ngưỡng nhóm nhỏ không giải quyết mọi rủi ro

Nguyên tắc suppression dưới ngưỡng \(k\) có thể giảm nguy cơ lộ người trong nhóm nhỏ, nhưng chưa đủ khi:

- Nhiều báo cáo trùng nhau khác duy nhất một điều kiện (*differencing attack*).
- Người xem biết tổng population và một nhóm phụ.
- Một nhóm ≥k nhưng cùng mang thuộc tính nhạy cảm (*homogeneity*).
- Từng người truy cập có external auxiliary data.
- Dashboard cho filter/tải xuống liên tục, tạo các phép trừ chính xác.

Ngưỡng `k=5` trong lab chỉ minh họa **policy hiển thị nhóm nhỏ**, **không phải bảo đảm ẩn danh**, không tự áp cho production. Khi rủi ro cao, phải dùng broader cohorts, query budgets, kiểm differencing, disclosure review hoặc kỹ thuật thống kê riêng đã được phê duyệt.

### 8.3. Suppression đúng và sai

**Sai:**

~~~text
actual_invalid_count=2
dashboard_invalid_count=0  (false)
~~~

**Đúng trong output bị giới hạn:**

~~~text
display_count = SUPPRESSED_SMALL_GROUP
underlying_measurement_ref = protected_ref
policy_id = AGGREGATE_DISCLOSURE_V2
audience = INTERNAL_ANALYST
not_a_zero = true
~~~

Hệ thống alert critical vẫn cần quyết định theo **measurement thật**, không theo display đã suppress.

### 8.4. Lựa chọn dimensions cho dashboard

Một dashboard cho data platform có thể group theo:

~~~text
dimension
rule_id
source_category
business_period
severity
measurement_state
~~~

Thận trọng với:

~~~text
customer_id / hashed_email
exact GPS cell
precise birth date
exact transaction timestamp
merchant name of single customer
free-text error reason
~~~

Không đồng ý đưa raw IDs vào metric labels để “đến Grafana/Prometheus rồi xử lý sau”. Nhãn giá trị có cardinality cao tạo chi phí và lưu bí mật ở nhiều bản sao hơn.

### 8.5. Export là một sink mới

Một dashboard có row-level permission nhưng chức năng **download CSV** trả đủ rows từ backend là một breach. Cần áp policy ở **API/query service**, không chỉ UI. Export phải có:

~~~text
who / role / purpose
tenant/asset scope
projection and small-group policy
approved destinations
watermark or expiry if applicable
export tracking + revocation/retention workflow
~~~

Các screenshot và bản PDF sau khi chia sẻ cũng là copies có thể tồn tại ngoài quyền của nguồn. Không coi “đã đổi dashboard” là đã thu hồi những bản đã xuất.

## 9. Nhật ký, tracing và alert: chỉ lưu thông tin có kiểm soát

### 9.1. Structured logging theo schema cố định

Một event log phù hợp:

~~~json
{
  "eventType": "DQ_RULE_RESULT",
  "incidentRef": "inc_demo_001",
  "ruleId": "EMAIL_FORMAT_VALID",
  "ruleVersion": "3",
  "dimension": "VALIDITY",
  "scopeAlias": "scope_demo_001",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "invalidDistinctKeys": 37,
  "evidenceRef": "evid_demo_001"
}
~~~

Không có email, account number, raw row, bearer token, SQL literal params hoặc arbitrary user-provided message. **Scope alias** ở đây là ID giả lập; trên production phải kiểm opaque ref và quyền truy cập của người nhận.

### 9.2. Exception handling

Một lỗi parser thường chứa thông tin có ích như:

~~~text
exception class
sanitized error category
component/job id from allowlist
snapshot/evaluation id
retryability classification
observability correlation ID
~~~

Nhưng:

~~~text
exception.getMessage()
exception.getCause().toString()
serialization of input object
HTTP query/body/headers
SQL statement with interpolated data
stacktrace from untrusted third-party library
~~~

có thể chứa sensitive data. Không tự log nguyên exception tại sinks có quyền rộng; dùng **typed code** và restricted debugging nếu cần, sau khi đã đánh giá chính xác dữ liệu trong stack trace. Cũng cần cấu hình APM SDK tự thu thập request bodies/DB binds: **application log sạch không đủ** nếu tracer vẫn ghi raw params.

### 9.3. Ba nguyên tắc cho correlation ID

1. Dùng **random opaque IDs** để liên kết logs thuộc cùng job/incident, không gắn trực tiếp `customer_id` hoặc `transaction_id` thật.
2. Không đưa ID vào URL query nếu URL bị ghi vào reverse proxy/access log; tránh secrets và identifiers trong path.
3. Xác thực quyền tra ra mapping ở một service riêng; log chỉ có token không tự cho quyền detokenize.

### 9.4. Độ đầy đủ của log có thể là risk khác

Ẩn raw values không có nghĩa bỏ:

~~~text
measurement_state
rule_id / version
source readiness state
expected vs completed evaluations
checker error classification
pipeline health
release decision / gate result
~~~

Một dashboard `0 invalid rows` vì checker không chạy phải hiện **MISSING_RESULT** hoặc `CHECK_ERROR`. Nếu chính hệ thống logs mất dữ liệu, cần monitor delivery coverage/retention và đánh dấu **observability gap**.

### 9.5. Cảnh báo gửi ra channel rộng

Thông điệp nên:

~~~text
Severity: HIGH
Data asset: payment_events (approved alias)
Scope: business period 2026-12-09
Finding: EMAIL_FORMAT_VALID failed
Measurement: COMPLETE / FAIL
Affected distinct keys: 37 (if permitted)
Release: HOLD for specified product, or policy action
Owner: data-quality on-call
Evidence: restricted secure case reference
~~~

Không gửi 37 raw emails, các IDs chứa thông tin cá nhân, screenshots nguyên bản hoặc attachment CSV. Nếu người nhận không được phép biết count chính xác, dùng **severity và privacy-approved message**; dashboard riêng cho người đủ quyền giữ count thực.

## 10. PostgreSQL: catalog phân loại dữ liệu và policy cho sink

Các đoạn SQL từ đây dùng **PostgreSQL 14+** trong **database kiểm thử cô lập** với `TEMP TABLE`; chạy cùng một session nếu muốn thực hiện toàn bộ lab. Không chạy fixture có raw/synthetic PII vào schema/log production. Ví dụ SQL là **minh họa cơ chế**; hệ thống thật cần catalog được ký/duyệt, RBAC/ABAC hoặc RLS phù hợp, security-definer API được review, mã hóa, auditing và isolation ở tầng ứng dụng.

### 10.1. Bảng policy theo schema version, field và mục đích

~~~sql
CREATE TEMP TABLE dq_field_policy (
    asset_id TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    field_path TEXT NOT NULL,
    classification TEXT NOT NULL CHECK (
        classification IN (
            'PUBLIC','INTERNAL','CONFIDENTIAL',
            'RESTRICTED_PERSONAL','SECRET','UNKNOWN'
        )
    ),
    allow_shared_sample BOOLEAN NOT NULL DEFAULT FALSE,
    allow_aggregate_report BOOLEAN NOT NULL DEFAULT FALSE,
    allow_shared_log BOOLEAN NOT NULL DEFAULT FALSE,
    privacy_owner TEXT NOT NULL,
    reviewed_at TIMESTAMPTZ NOT NULL,
    policy_version TEXT NOT NULL,
    PRIMARY KEY (asset_id,schema_version,field_path),
    CHECK (
      NOT (
        classification IN (
          'RESTRICTED_PERSONAL','SECRET','UNKNOWN'
        )
        AND (
          allow_shared_sample
          OR allow_aggregate_report
          OR allow_shared_log
        )
      )
    )
);

INSERT INTO dq_field_policy VALUES
 ('payment_events','s3','customer_email',
  'RESTRICTED_PERSONAL',FALSE,FALSE,FALSE,
  'privacy-steward',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3'),
 ('payment_events','s3','account_number',
  'RESTRICTED_PERSONAL',FALSE,FALSE,FALSE,
  'privacy-steward',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3'),
 ('payment_events','s3','credentials.token',
  'SECRET',FALSE,FALSE,FALSE,
  'security-owner',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3'),
 ('payment_events','s3','dq_error_code',
  'INTERNAL',TRUE,TRUE,TRUE,
  'dq-steward',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3'),
 ('payment_events','s3','dq_rule_id',
  'INTERNAL',TRUE,TRUE,TRUE,
  'dq-steward',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3');
~~~

**Giới hạn:** CHECK ở ví dụ chỉ áp vào policy rows **đã đăng ký**; nó không chặn field mới chưa có row. Đó là lý do cần so với inventory độc lập. Việc `allow_aggregate_report=FALSE` cho field raw không cấm xuất **count dẫn xuất** về rule hợp lệ đã được privacy-review: aggregate metric có classification riêng và được kiểm theo audience/cohort.

### 10.2. Đối chiếu expected schema để phát hiện field chưa phân loại

~~~sql
WITH expected_fields(
    asset_id,schema_version,field_path
) AS (
    VALUES
      ('payment_events','s3','customer_email'),
      ('payment_events','s3','account_number'),
      ('payment_events','s3','credentials.token'),
      ('payment_events','s3','dq_error_code'),
      ('payment_events','s3','dq_rule_id'),
      ('payment_events','s3','device.fingerprint')
)
SELECT
    e.asset_id,e.schema_version,e.field_path,
    COALESCE(p.classification,'UNKNOWN')
       AS effective_classification,
    CASE
      WHEN p.field_path IS NULL
        THEN 'MISSING_POLICY_DENY'
      WHEN p.classification='UNKNOWN'
        THEN 'UNCLASSIFIED_DENY'
      ELSE 'REVIEWED_POLICY_PRESENT'
    END AS policy_state
FROM expected_fields AS e
LEFT JOIN dq_field_policy AS p
  ON p.asset_id=e.asset_id
 AND p.schema_version=e.schema_version
 AND p.field_path=e.field_path
ORDER BY e.field_path;
~~~

Kỳ vọng `device.fingerprint` → `MISSING_POLICY_DENY`. **Không** sinh unknown classification rồi tự ghi log field; deployment/export gate phải chặn projection chứa field chưa phê duyệt. Khi schema thay s3→s4, chính sách s3 **không tự áp** cho s4 nếu không có verified compatibility rule.

### 10.3. Kiểm log-sink allowlist

~~~sql
WITH candidate_log_fields(
    asset_id,schema_version,field_path
) AS (
    VALUES
      ('payment_events','s3','dq_rule_id'),
      ('payment_events','s3','dq_error_code'),
      ('payment_events','s3','customer_email'),
      ('payment_events','s3','credentials.token'),
      ('payment_events','s3','device.fingerprint')
)
SELECT
    c.field_path,
    CASE
      WHEN p.field_path IS NULL
        THEN 'DENY_UNKNOWN_FIELD'
      WHEN p.allow_shared_log
        THEN 'ALLOW_WITH_CONTEXT_REVIEW'
      ELSE 'DENY_BY_POLICY'
    END AS log_decision
FROM candidate_log_fields AS c
LEFT JOIN dq_field_policy AS p
  ON p.asset_id=c.asset_id
 AND p.schema_version=c.schema_version
 AND p.field_path=c.field_path;
~~~

Kỳ vọng chỉ `dq_rule_id` và `dq_error_code` có thể được tiếp tục xét. `ALLOW_WITH_CONTEXT_REVIEW` **không đồng nghĩa** có quyền log mọi giá trị: còn phải kiểm tenant, purpose, audience, length, provenance và `error_code` có thực sự là enum nội bộ chứ không là dữ liệu người dùng.

### 10.4. Kiểm policy coverage theo denominator chính xác

~~~sql
WITH expected_fields(
    field_path
) AS (
    VALUES ('customer_email'),
           ('account_number'),
           ('credentials.token'),
           ('dq_rule_id'),
           ('dq_error_code'),
           ('device.fingerprint')
)
SELECT
    COUNT(*) AS expected_fields,
    COUNT(p.field_path) AS classified_fields,
    COUNT(*) - COUNT(p.field_path)
        AS missing_policy_fields,
    ROUND(
      COUNT(p.field_path)::NUMERIC * 100
      / NULLIF(COUNT(*),0),2
    ) AS classification_coverage_pct
FROM expected_fields AS e
LEFT JOIN dq_field_policy AS p
  ON p.asset_id='payment_events'
 AND p.schema_version='s3'
 AND p.field_path=e.field_path;
~~~

Kỳ vọng **5/6 ≈ 83,33%**. Đây là **field registration coverage**, không là “83,33% dữ liệu cá nhân đã an toàn”: một field mới chưa phân loại có thể cực kỳ rủi ro. Đối với quality gate trước xuất sample/log, yêu cầu **100% fields trong projection** được phép theo schema/version/sink; thiếu một field → deny.

## 11. PostgreSQL: tách raw case và sanitized view

### 11.1. Bảng giả lập nằm trong protected boundary

Các chuỗi `DEMO_INVALID_EMAIL` và `DEMO_ACCOUNT_PLACEHOLDER` không phải thông tin thật; cách tổ chức demo phản ánh **quyền tách biệt**, không khuyến khích copy source PII vào temp table.

~~~sql
CREATE TEMP TABLE dq_raw_demo (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    email_value TEXT,
    account_value TEXT,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,logical_event_id,business_date
    )
);

INSERT INTO dq_raw_demo VALUES
 ('A','CHECKOUT','demo-event-001',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-002',
  DATE '2026-12-09',NULL,
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-003',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-004',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-005',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-006',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1');
~~~

**Điểm kiểm soát:** bảng demo chứa raw-like data chỉ dành cho người có quyền. Một hệ thống thật không nên dùng chung một role kết nối để phục vụ cả raw data và public dashboard. Không cho ứng dụng vô tình log parameter values từ câu `INSERT` hoặc database error.

### 11.2. Measurement/finding record không mang observed value

~~~sql
CREATE TEMP TABLE dq_finding_demo (
    finding_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version INTEGER NOT NULL,
    dimension TEXT NOT NULL,
    error_code TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    case_ref TEXT NOT NULL UNIQUE,
    evidence_ref TEXT NOT NULL,
    FOREIGN KEY (
        tenant_id,source_system,logical_event_id,business_date
    )
    REFERENCES dq_raw_demo(
        tenant_id,source_system,logical_event_id,business_date
    )
);

INSERT INTO dq_finding_demo VALUES
 ('finding-001','A','CHECKOUT','demo-event-001',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','INVALID_EMAIL_FORMAT','RAW-S1',
  'case_demo_001','evid_demo_001'),
 ('finding-002','A','CHECKOUT','demo-event-002',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','MISSING_EMAIL','RAW-S1',
  'case_demo_002','evid_demo_002'),
 ('finding-003','A','CHECKOUT','demo-event-003',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','INVALID_EMAIL_FORMAT','RAW-S1',
  'case_demo_003','evid_demo_003'),
 ('finding-004','A','CHECKOUT','demo-event-004',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','INVALID_EMAIL_FORMAT','RAW-S1',
  'case_demo_004','evid_demo_004'),
 ('finding-005','A','CHECKOUT','demo-event-005',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','INVALID_EMAIL_FORMAT','RAW-S1',
  'case_demo_005','evid_demo_005');
~~~

`logical_event_id` trong finding table vẫn là restricted join key, **không** được copy sang view chia sẻ chỉ vì không chứa email trực tiếp. Trong production, `case_ref` phải là random opaque identifier thực, chống dự đoán; các giá trị `case_demo_001` chỉ dùng trong fixture.

### 11.3. Sanitized diagnostic projection

~~~sql
CREATE TEMP VIEW dq_safe_case_projection AS
SELECT
    f.case_ref,
    f.rule_id,
    f.rule_version,
    f.dimension,
    f.error_code,
    'REDACTED'::TEXT AS observed_value,
    f.evidence_ref
FROM dq_finding_demo AS f
WHERE f.rule_id='EMAIL_FORMAT_VALID'
  AND f.error_code IN (
    'INVALID_EMAIL_FORMAT','MISSING_EMAIL'
  );

SELECT * FROM dq_safe_case_projection
ORDER BY case_ref
LIMIT 5;
~~~

Ví dụ view chỉ chiếu **safe fields**, hoàn toàn không truy `dq_raw_demo.email_value`. Nhưng **TEMP VIEW không tự là security boundary** nếu người dùng còn quyền SELECT bảng nguồn. Production cần dùng **database roles riêng**, endpoint/approved views, tránh `SELECT *`, phân quyền/tenant filtering ở tầng được tin cậy và audit người xem.

### 11.4. Restricted raw-case lookup không nằm trong shared API

Một investigator được cấp quyền cụ thể có thể yêu cầu:

~~~text
input:
  case_ref
  authenticated_requester
  approved_purpose=DO_DEEP_INVESTIGATION
  tenant_scope
  approval_expiry

authorized workflow:
  check identity + purpose + case/tenant policy
  resolve protected logical_event_id
  read only approved raw fields
  record access and reviewer decision

output:
  restricted data channel only;
  never use default shared error log
~~~

Không hướng dẫn người dùng dán raw evidence vào chat/ticket. Khi raw evidence không còn được phép giữ, phải tuân deletion/erasure policy và ghi technical status đúng, thay vì âm thầm tái tạo ngoài luồng.

## 12. PostgreSQL: aggregate đúng và tránh rò qua nhóm nhỏ

### 12.1. Báo cáo protected metrics và phiên bản public hạn chế

Query sau minh họa **ngưỡng disclosure k=5** cho lab:

~~~sql
WITH per_rule AS (
    SELECT
        f.rule_id,
        f.business_date,
        COUNT(DISTINCT f.logical_event_id)
            AS invalid_distinct_keys,
        COUNT(*) AS findings_count
    FROM dq_finding_demo AS f
    GROUP BY f.rule_id,f.business_date
)
SELECT
    rule_id,business_date,
    CASE
      WHEN invalid_distinct_keys < 5
        THEN NULL
      ELSE invalid_distinct_keys
    END AS approved_display_count,
    CASE
      WHEN invalid_distinct_keys < 5
        THEN 'SUPPRESSED_SMALL_GROUP'
      ELSE 'DISPLAYABLE_PENDING_AUDIENCE_REVIEW'
    END AS disclosure_status
FROM per_rule;
~~~

Fixture có 5 distinct IDs nên *đạt ngưỡng minh họa*, nhưng **không chứng minh output an toàn**: nhóm có thể chỉ có 5 people, hoặc metadata ngoài bảng cho phép nhận diện. Báo cáo thật cần population/cohort disclosure rules, secondary suppression, query limits và audience authorization. Không đưa `findings_count` trực tiếp ra shared report vì có thể tiết lộ lại số suppressed.

### 12.2. Không lấy số sample làm rate

~~~sql
WITH eligible AS (
    SELECT COUNT(DISTINCT logical_event_id)
        AS eligible_events
    FROM dq_raw_demo
    WHERE tenant_id='A'
      AND source_system='CHECKOUT'
      AND business_date=DATE '2026-12-09'
),
invalid AS (
    SELECT COUNT(DISTINCT logical_event_id)
        AS invalid_events
    FROM dq_finding_demo
    WHERE tenant_id='A'
      AND source_system='CHECKOUT'
      AND business_date=DATE '2026-12-09'
      AND rule_id='EMAIL_FORMAT_VALID'
)
SELECT
    e.eligible_events,
    i.invalid_events,
    ROUND(
      i.invalid_events::NUMERIC
      / NULLIF(e.eligible_events,0) * 100,2
    ) AS invalid_pct
FROM eligible AS e CROSS JOIN invalid AS i;
~~~

Kỳ vọng fixture: eligible=6, invalid distinct IDs=5, invalid=**83,33%**. Đây là **protected measurement query** cho dữ liệu giả; không tự công bố tỷ lệ 83,33% của nhóm 6 ra bên ngoài. Với population 0, rate là NULL/N/A. Nếu full scan chưa hoàn tất, không được gắn `COMPLETE` hay coi rate là tỷ lệ cuối.

### 12.3. Nguy cơ phép trừ giữa các báo cáo

Ví dụ người xem hỏi:

~~~text
Report A: tenant A all sources, invalid count=37
Report B: tenant A excluding source X, invalid count=36
Difference = 1 for source X
~~~

Dù policy ẩn count=1 của source X, hai query vẫn làm lộ số đó. Vì vậy suppression phải áp ở **query/API layer với lịch sử truy vấn hoặc định nghĩa cohorts cố định**, không chỉ `CASE WHEN count < k THEN NULL` ở một dashboard. Cũng có thể phải hạn chế exact totals, kiểm phép chồng lấp cohorts, hoặc dùng phương án privacy-preserving statistics đã được phê duyệt.

### 12.4. Báo cáo theo tháng/tuần vẫn có thể nhạy cảm

Gộp thời gian rộng hơn giúp tăng nhóm, nhưng khi người xem có nhật ký public về một sự kiện hiếm vào một ngày cụ thể, vẫn có reidentification risk. Một `rule_id` mang ý nghĩa nhạy cảm (ví dụ loại bệnh, gian lận) cũng có thể tiết lộ thông tin; cần review không chỉ values mà cả **tên rule/labels** cho audience ngoài.

## 13. Java 17+: tạo diagnostic event an toàn theo allowlist

### 13.1. Không serialize raw input object

Mẫu mã sau dùng enum và records để bảo đảm event xuất ra **chỉ có những trường cho phép**. Nó minh họa chính sách; không phải thư viện logging có thể áp dụng không cần review. Trong production, phải kiểm thêm deserialization, logs của framework, APM SDK, exception handlers, stdout/stderr, async exporters và transport.

~~~java
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public final class SafeDqDiagnostic {
    private SafeDqDiagnostic() {}

    public enum Dimension {
        COMPLETENESS, VALIDITY, ACCURACY,
        CONSISTENCY, UNIQUENESS, TIMELINESS
    }

    public enum ErrorCode {
        INVALID_EMAIL_FORMAT,
        MISSING_EMAIL,
        MISSING_EXPECTED_SOURCE,
        DUPLICATE_LOGICAL_KEY,
        REFERENCE_UNRESOLVED,
        CHECKER_UNAVAILABLE
    }

    public enum MeasurementState {
        COMPLETE, PENDING, CHECK_ERROR,
        PARTIAL_WITH_CONFIRMED_FAIL
    }

    // Vùng xử lý tin cậy; không truyền object này
    // qua logger/serializer dùng chung.
    public static final class SensitiveInput {
        private final String email;
        private final String accountNumber;
        private final String authToken;

        public SensitiveInput(
                String email, String accountNumber,
                String authToken) {
            this.email = email;
            this.accountNumber = accountNumber;
            this.authToken = authToken;
        }

        public boolean emailIsBlank() {
            return email == null || email.isBlank();
        }

        @Override
        public String toString() {
            return "SensitiveInput([REDACTED])";
        }
    }

    public record SafeEvent(
            String caseRef,
            String ruleId,
            Dimension dimension,
            ErrorCode errorCode,
            MeasurementState measurementState,
            String scopeAlias,
            String evidenceRef,
            String observedValue) {
        public SafeEvent {
            Objects.requireNonNull(dimension);
            Objects.requireNonNull(errorCode);
            Objects.requireNonNull(measurementState);
            requireSafeOpaqueId(caseRef);
            requireSafeOpaqueId(scopeAlias);
            requireSafeOpaqueId(evidenceRef);
            if (!"EMAIL_FORMAT_VALID".equals(ruleId)
                    && !"SOURCE_KEYSET_COMPLETE".equals(ruleId)) {
                throw new IllegalArgumentException(
                    "Rule ID not in audited allowlist");
            }
            if (!"[REDACTED]".equals(observedValue)) {
                throw new IllegalArgumentException(
                    "Observed value must always be redacted");
            }
        }
    }

    private static final Pattern SAFE_REF =
        Pattern.compile("[A-Za-z0-9_-]{8,80}");

    private static void requireSafeOpaqueId(String value) {
        if (value == null
                || !SAFE_REF.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "Unsafe or missing opaque reference");
        }
    }

    public static SafeEvent createEmailFinding(
            SensitiveInput secretInput,
            ErrorCode classifiedError,
            MeasurementState state,
            String verifiedScopeAlias,
            String evidenceRef) {
        Objects.requireNonNull(secretInput);
        if (classifiedError != ErrorCode.INVALID_EMAIL_FORMAT
                && classifiedError != ErrorCode.MISSING_EMAIL) {
            throw new IllegalArgumentException(
                "Unexpected error code for email rule");
        }
        return new SafeEvent(
            "dqcase_" + UUID.randomUUID()
                .toString().replace("-", ""),
            "EMAIL_FORMAT_VALID",
            Dimension.VALIDITY,
            classifiedError,
            state,
            verifiedScopeAlias,
            evidenceRef,
            "[REDACTED]"
        );
    }
}
~~~

**Tính chất:**

- `SensitiveInput` không tham gia record output. Không có getter raw values công khai trong ví dụ; override `toString()` để giảm accidental leakage, **không** được dựa hoàn toàn vào override vì serializer/framework có thể dùng reflection.
- `ErrorCode` là enum, không phải `exception.getMessage()`.
- `caseRef` tạo ngẫu nhiên; `scopeAlias` và `evidenceRef` phải được **trusted service cấp**, không ghép từ email/account/URL hay nhận raw từ client.
- `SAFE_REF` chỉ chặn ký tự độc hại; **không chứng minh ref opaque hay được phép truy cập**. Production cần signed/registered references và authorization trên mỗi lần truy cập.
- `observedValue` chỉ cho phép một hằng `[REDACTED]`, không hỗ trợ override.
- `emailIsBlank()` trả boolean phục vụ rule, nhưng output không chứa email.
- `accountNumber` và `authToken` dù có trong sensitive object cũng không xuất ra; trên production nên giảm tiếp thời gian tồn tại raw secrets trong bộ nhớ và tránh lưu credentials nếu không cần.

### 13.2. Demo không ghi raw token

~~~java
public final class SafeDqDiagnosticDemo {
    private SafeDqDiagnosticDemo() {}

    public static void main(String[] args) {
        var raw = new SafeDqDiagnostic.SensitiveInput(
            "DEMO_INVALID_EMAIL",
            "DEMO_ACCOUNT_PLACEHOLDER",
            "DEMO_TOKEN_NOT_REAL");

        var safe = SafeDqDiagnostic.createEmailFinding(
            raw,
            SafeDqDiagnostic.ErrorCode.INVALID_EMAIL_FORMAT,
            SafeDqDiagnostic.MeasurementState.COMPLETE,
            "scope_demo_20261209",
            "evid_demo_0001");

        // Chỉ event đã được allowlist qua chính sách mới
        // có thể được log vào sink đã phê duyệt.
        System.out.println(safe);

        if (safe.toString().contains("DEMO_TOKEN_NOT_REAL")
                || safe.toString().contains(
                    "DEMO_ACCOUNT_PLACEHOLDER")) {
            throw new AssertionError(
                "Sensitive input leaked into diagnostic event");
        }
    }
}
~~~

Demo này không dùng dữ liệu thật. Trong hệ thống production, không nên gọi `System.out.println` tùy tiện: dùng logger có policy, safe message schema, sink ACL, encryption và retention. Một test kiểm chuỗi đơn giản **không đủ chứng minh không leak** qua stack traces, HTTP, raw request body hay tracer.

### 13.3. Fail-closed khi schema thay đổi

Nếu `SensitiveInput` sau này có `deviceFingerprint` hoặc `healthIndicator`, `SafeEvent` không tự chứa chúng vì không serialize raw input. Một implementation sai kiểu `Map<String,Object> attributes` tùy ý sẽ khiến unknown fields đi qua.

Đối với extensibility:

~~~text
field added to schema
  -> classification catalog updated/reviewed
  -> approved diagnostics projection versioned
  -> privacy regression tests
  -> release gate checks every projected field
~~~

Khi thiếu một bước, chỉ trả `UNKNOWN_FIELD_POLICY`/hold hoặc suppress field, không tự xuất literal value.

## 14. Java 17+: khi nào dùng HMAC để liên kết case?

### 14.1. Giả danh có giới hạn phạm vi

Một yêu cầu kỹ thuật có thể là: “Trong quá trình điều tra một incident được phê duyệt, nhóm cần nhận biết những findings nào thuộc cùng một logical entity mà không thấy raw ID.” Nếu random case refs khác nhau không thể liên kết, HMAC có thể được xem xét với approval:

\[
t=\mathrm{HMAC}_{K_{\mathrm{tenant,purpose,version}}}
(\mathrm{domain}\parallel\mathrm{canonical\_identity}).
\]

**Kết quả HMAC vẫn có thể là dữ liệu giả danh nhạy cảm**, không được xem là vô danh hay đưa vào shared logs mặc định. Hạn chế phạm vi và retention; dùng khác key/domain cho tenant và purpose để tránh liên kết chéo.

### 14.2. Java HMAC-SHA256 với secret được cấp ngoài

~~~java
import java.nio.charset.StandardCharsets;
import java.security.InvalidKeyException;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ScopedCasePseudonym {
    private ScopedCasePseudonym() {}

    /**
     * Chỉ dùng trong protected service đã được duyệt.
     * keyBytes phải được cấp từ secret manager/KMS;
     * tuyệt đối không hard-code, không log key/input/output.
     */
    public static String create(
            byte[] keyBytes,
            String approvedDomain,
            String canonicalIdentity)
            throws NoSuchAlgorithmException,
                   InvalidKeyException {
        Objects.requireNonNull(keyBytes);
        if (keyBytes.length < 32
                || approvedDomain == null
                || approvedDomain.isBlank()
                || canonicalIdentity == null
                || canonicalIdentity.isBlank()) {
            throw new IllegalArgumentException(
                "Missing approved pseudonymization context");
        }

        // Domain phải là giá trị kiểm soát bởi service,
        // ví dụ từ allowlist tenant/purpose/key version.
        // Không nhận chuỗi arbitrary từ request public.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
            keyBytes, "HmacSHA256"));

        byte[] payload = (
            "DQ_CASE_LINK_V1" + "\u0000"
            + approvedDomain + "\u0000"
            + canonicalIdentity
        ).getBytes(StandardCharsets.UTF_8);

        byte[] result = mac.doFinal(payload);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(result);
    }
}
~~~

**Quan trọng:**

1. `keyBytes.length≥32` là một kiểm tra hình thức, **không chứng minh** key có entropy tốt. Key phải sinh bằng CSPRNG và quản lý qua KMS/HSM/secret manager, không truyền từ client.
2. `approvedDomain` phải được trusted service xác thực từ tenant/purpose/version, không được ghép tùy tiện từ user-controlled input; key/domain separation giúp giới hạn cross-context correlation nhưng **không thay ACL**.
3. `canonicalIdentity` phải định nghĩa rõ grain và canonicalization version; nếu normalize sai, hai đối tượng có thể bị gộp hoặc một đối tượng có nhiều tokens.
4. Output HMAC là **linkable pseudonym**, phải được bảo vệ; không nên đưa vào dashboard/pager/metrics labels.
5. `Mac` không được tái sử dụng đồng thời giữa nhiều threads. Mỗi invocation trong ví dụ tạo instance riêng.
6. Key rotation làm token thay đổi; nếu cần historical linking, phải có retention/rotation plan được phê duyệt, không cố giữ key cũ vô thời hạn.
7. Bản sao `SecretKeySpec`/payload có thể tồn tại trong heap; với dữ liệu cực nhạy cảm cần thiết kế bộ nhớ/secret lifecycle nghiêm ngặt hơn, không chỉ gọi `Arrays.fill()` là xóa được mọi bản sao.
8. HMAC **không chống việc bên được cấp key dò dictionary**; quyền sử dụng key phải rất hạn chế và audit.

### 14.3. Khi không cần HMAC

Đối với 37 lỗi email của một batch, on-call thường chỉ cần **37 counts + 5 random case refs**, không cần token liên kết mọi records của cùng cá nhân. Không áp pseudonymization chỉ vì “có công nghệ mã hóa”; trước hết hỏi **tại sao cần linkability và ai có quyền biết**.

### 14.4. Test không lộ qua exception

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

public class SafeDqDiagnosticTest {
    @Test
    void unexpectedCodeMustNotIncludeRawInput() {
        var raw = new SafeDqDiagnostic.SensitiveInput(
            "UNIQUE_DEMO_SECRET_EMAIL",
            "UNIQUE_DEMO_ACCOUNT",
            "UNIQUE_DEMO_AUTH_TOKEN");

        var error = assertThrows(
            IllegalArgumentException.class,
            () -> SafeDqDiagnostic.createEmailFinding(
                raw,
                SafeDqDiagnostic.ErrorCode.CHECKER_UNAVAILABLE,
                SafeDqDiagnostic.MeasurementState.CHECK_ERROR,
                "scope_demo_20261209",
                "evid_demo_0001"));

        for (String sensitive : List.of(
                "UNIQUE_DEMO_SECRET_EMAIL",
                "UNIQUE_DEMO_ACCOUNT",
                "UNIQUE_DEMO_AUTH_TOKEN")) {
            assertFalse(
                error.toString().contains(sensitive));
            assertFalse(
                raw.toString().contains(sensitive));
        }
    }
}
~~~

Đây là **test đơn vị tối thiểu**, không phải chứng nhận privacy. Cần integration test bắt event thực sự gửi đến logger, tracing exporter, HTTP, queue, support ticket và report file; kiểm payload bytes/sink retention và đảm bảo số lượng tests thực chạy khác 0. JUnit 5 chỉ chạy khi dự án đã có dependencies/test runner phù hợp.

## 15. Phân quyền và evidence access workflow

### 15.1. Vai trò khác quyền dữ liệu

| Vai trò | Quyền điển hình | Không tự có quyền |
| --- | --- | --- |
| DQ validator service | Đo dữ liệu nguồn đã được cấp phép, ghi verdict. | Gửi raw payload đến log/report. |
| DQ on-call | Xem metrics, error codes, status, safe refs. | Xem email/account thật mặc định. |
| Data steward | Duyệt policy/độ đầy đủ/quality context. | Truy mọi tenant và raw values. |
| Authorized investigator | Xem một tập raw fields và cases đúng vụ việc sau approval. | Mass export/secondary use. |
| Consumer/business owner | Xem quality status, impact và bản dữ liệu được phép. | Đọc dữ liệu cá nhân ngoài mục đích nghiệp vụ. |
| Security/privacy reviewer | Duyệt kiểm soát, access/incident audit. | Dùng dữ liệu cho mục đích khác. |
| Reporting service | Xuất aggregate đã được kiểm disclosure policy. | Query toàn quarantine/raw. |
| Log platform operator | Quản trị pipeline log/retention. | Truy plaintext secrets hoặc bypass controls. |

**RBAC** trả lời “ai thuộc role nào”; **ABAC/purpose-based conditions** trả lời “role đó đang dùng dữ liệu của tenant nào, cho vụ việc gì, trong thời hạn nào và với field nào”. Không nên dựa duy nhất vào IP nội bộ hoặc một `admin=true` flag.

### 15.2. Just-in-time evidence access

Một yêu cầu điều tra raw sample:

~~~text
request_id / case_ref
requester_identity / verified_role
purpose = DQ_DEEP_INVESTIGATION
incident_id / approved business scope
requested fields / requested tenant
reason / risk / approver
valid_from / expires_at
decision (APPROVED/DENIED)
accessed_at / result_field_count / audit_ref
~~~

Quy trình:

1. Người yêu cầu xem **safe case ref**, không biết raw business key.
2. Evidence service xác thực identity, case ownership, tenant, purpose, approval và expiry.
3. Chỉ mở **approved columns/rows**, hạn chế session, download, copy, export nếu policy yêu cầu.
4. Audit **ai xem gì, khi nào, vì sao** mà không lưu chính giá trị nhạy cảm trong audit event.
5. Revoke khi hết hạn hoặc incident không còn yêu cầu; không cho một link đã duyệt biến thành quyền vô thời hạn.

**Không thể bảo đảm ngăn screenshot/copy tuyệt đối bằng UI**; cần training, least privilege, dữ liệu tối thiểu, logging, chính sách và kiểm soát nguồn/copy.

### 15.3. Multi-tenant boundaries

Không chỉ filter `WHERE tenant_id='A'` trong dashboard; phải xác minh tenant trong **authorization context** và case mapping. Nếu một case ref của tenant B được gửi cho người chỉ có scope A, evidence service phải trả **DENIED** dù ref tồn tại.

Một view có thể join source/ref tables chứa tenant khác; **join keys phải chứa tenant/source/business scope**, không dùng `customer_id` toàn cục nếu ID chỉ unique trong tenant. Tránh leak qua error response kiểu “case tồn tại nhưng không có quyền” nếu cách phân biệt tồn tại cũng nhạy cảm.

### 15.4. Permission drift

Quyền có thể thay đổi sau khi log đã gửi. Một người từng có quyền vào tuần trước nhưng đã chuyển bộ phận không được tiếp tục truy raw evidence nhờ link cũ. Kiểm:

~~~text
authorization checked at read time
approval still valid and purpose unchanged
tenant and field scope still permitted
policy version not revoked
export/access incident trace maintained
~~~

Không tin vào claim được lưu trong case ref hoặc dữ liệu client cache mà không revalidate.

## 16. Mã hóa, key management và secret hygiene

### 16.1. Encryption có ích ở đâu?

| Vùng | Kiểm soát |
| --- | --- |
| Raw and evidence store | Encryption at rest theo policy, key separation, access audit. |
| Validator ↔ evidence service | Authenticated encryption in transit, service identity. |
| Log/metrics queues | Không mang raw; còn cần transport encryption và ACL. |
| Object backups/exports | Encryption, separate permissions, retention/expiry, inventory. |
| Investigation session | Time-bound access, least privilege, device/session controls. |

Mã hóa **không** làm một file CSV chứa PII an toàn nếu được gửi tới người không có quyền và họ nhận luôn key/permission. Giảm dữ liệu mới là bước đầu.

### 16.2. Key rotation và giả danh

Một chính sách rotation cần biết:

~~~text
key_id / key_version
allowed tenant/purpose/domain
created_at / activated_at / disabled_at
revocation decision
tokens created under each key version
retention and re-identification permission
audit and key access monitoring
~~~

Không đưa key ID nhạy cảm hoặc secret bytes vào shared metrics nếu policy không cho phép. Nếu rotate/revoke key, các token HMAC cũ có thể không liên kết với token mới; cần kế hoạch phục hồi/điều tra hợp lệ, không cố giữ key cũ mãi.

### 16.3. Secrets không phải “PII có thể mask”

Một `Authorization: Bearer ...`, cookie, mật khẩu, private key hoặc DB credential là **khả năng truy cập**, không nên giữ raw chỉ vì “cần debug”. Log chứa token có thể bị dùng trước khi hết hạn; ứng phó bao gồm **revoke/rotate, tìm phạm vi leak, ngăn tiếp tục phát tán và review access**.

Regex phát hiện secret có thể hữu ích như **phòng tuyến phụ**, nhưng không đủ làm phòng tuyến chính: tokens mới có thể không khớp pattern; base64/URL encoding hoặc JSON nesting làm bỏ sót.

## 17. Vòng đời dữ liệu, retention và erasure

### 17.1. Retention theo loại dữ liệu, không theo một timer chung

| Đối tượng | Mục tiêu giữ | Rủi ro |
| --- | --- | --- |
| Protected raw source snapshot | Tái lập phép đo, data contract theo retention được duyệt. | Raw PII còn tồn tại lâu. |
| Quarantine/evidence payload | Điều tra, sửa lỗi có giới hạn. | DLQ trở thành kho PII lâu dài. |
| Pseudonym-to-raw mapping | Truy hồi case có thẩm quyền. | Liên kết nhiều nguồn/đối tượng. |
| Sanitized case sample | Triage ngắn hạn. | Case refs có thể thành metadata dễ liên kết. |
| Aggregate DQ results | Trend/historical SLO, kiểm toán. | Nhóm nhỏ, differencing, sensitive rule names. |
| Application logs/traces | Debug/operation. | Log bị sao chép qua nhiều providers. |
| Support tickets, emails, exports | Điều phối và audit. | Bản sao ngoài kho chính, khó thu hồi. |

Không có một con số “giữ 30/90/365 ngày” áp cho mọi công ty/địa bàn. Chính sách retention phải xét **mục đích, quyền theo luật/hợp đồng, loại dữ liệu, legal hold, incident evidence và quyền của chủ thể**. Bản ghi hết retention cần được xóa/khử định danh theo thiết kế và khả năng backup restore.

### 17.2. Data deletion không chỉ xóa ở bảng nguồn

Nếu có yêu cầu erasure/suppression hợp lệ, kiểm dependency:

~~~text
raw source and accepted tables
quarantine / DLQ / evidence vault
pseudonym mapping and HMAC linkable indexes
cached dashboards / screenshots / exports
log/search indexes / APM vendor / third-party copies
models/features / derived aggregates when applicable
backup/restore and data reappearance controls
~~~

Không hứa “đã xóa khỏi mọi hệ thống” khi chưa có inventory và confirmation từ các sinks. Trong nhiều hệ thống, backup có retention/phương án suppression khi restore; pháp luật có thể yêu cầu giữ một số evidence và phải xử lý quyền truy cập riêng. **Giữ bằng chứng chỉ khi có căn cứ được phép**, không nhân danh RCA để né erasure.

### 17.3. Erasure và tính tái lập của DQ

Một câu hỏi khó: “Sau erasure, có được chạy lại snapshot cũ để ra cùng kết quả không?” Không tự coi *bitwise replay identical* là mục tiêu cao nhất. Nếu permissions thay đổi, output mới phải tuân **quyền hiện hành**; có thể khác historical snapshot hợp pháp. Giữ:

~~~text
original policy and permission-as-of
current permission/suppression policy
redacted immutable incident facts when permitted
versioned recomputation and audit
~~~

**Khả năng giải thích vì sao kết quả thay đổi** quan trọng hơn cố phục hồi raw dữ liệu không còn được phép giữ.

### 17.4. Xử lý legal hold/forensic preservation

Trường hợp cần bảo toàn chứng cứ do nghĩa vụ hợp pháp hoặc incident critical phải có:

- Căn cứ và người duyệt có thẩm quyền.
- Phạm vi field/snapshot, storage isolated, access logs.
- Quy trình review/gia hạn và hết hiệu lực.
- Không đưa raw evidence vào postmortem công khai.
- Xử lý mâu thuẫn với deletion request bởi privacy/legal owner.

Không tự đặt một legal hold chỉ vì kỹ sư muốn giữ dữ liệu để test.

## 18. Quản trị dữ liệu trong data profiling và sampling

### 18.1. Profiling có thể làm lộ thông tin qua thống kê

Một profiler thu:

~~~text
min/max values
top-N frequent values
distinct values / approximate cardinality
null rate / type distribution
histograms / rare outliers
free-text sample
~~~

Các trường `min_value`, `max_value`, `top_value` có thể **là chính giá trị nhạy cảm**. Ví dụ top-N email, top phone, min/max account number hay một hiếm diagnosis code đều nguy hiểm. Vì vậy classification không chỉ chặn field raw mà còn chặn **profiling statistic có thể tiết lộ giá trị**.

### 18.2. Thống kê có thể giữ mà không lộ giá trị

Với `customer_email`, báo cáo thường chỉ cần:

~~~text
eligible_count
non_null_count
format_invalid_count
missing_count
type_mismatch_count
checker_error_count
measurement_state
~~~

Để phát hiện drift, có thể dùng histogram độ dài hoặc domain-level summaries **chỉ nếu** policy chấp nhận privacy risk, nhóm đủ lớn và không để lộ domain hiếm. Không tự lấy top domain nếu một domain duy nhất là tên công ty nhỏ hoặc domain cá nhân.

### 18.3. Profiling kỳ này so kỳ trước

Hai báo cáo mỗi kỳ có thể chứa aggregate an toàn riêng nhưng **sự khác biệt** tiết lộ một đối tượng. Ví dụ kỳ trước có 5 records, kỳ này 6 records; nếu toàn bộ cohort thuộc một hoạt động nhạy cảm, delta=1 có thể làm lộ sự kiện mới. Disclosure policy phải tính **time-series releases**, không chỉ từng table row.

### 18.4. Bản ghi ngoại lệ trong data drift

Một vector outlier chính xác có thể tương ứng với một cá nhân hiếm. Thay vì xuất vector raw, ưu tiên:

~~~text
feature_name/category (approved)
drift_metric and threshold
affected_population count
privacy-approved histogram bins
model/feature snapshot refs
anomaly_case_ref in protected vault
~~~

Chất lượng drift “không đổi” cũng không bảo đảm privacy: model training data/leakage là vấn đề khác cần governance riêng.

## 19. SQL: evidence access, audit và expiry

### 19.1. Bảng yêu cầu truy cập tách khỏi raw evidence

~~~sql
CREATE TEMP TABLE dq_access_requests (
    request_id TEXT PRIMARY KEY,
    case_ref TEXT NOT NULL,
    requester_id TEXT NOT NULL,
    approved_tenant TEXT NOT NULL,
    approved_purpose TEXT NOT NULL CHECK (
      approved_purpose IN ('DQ_DEEP_INVESTIGATION')
    ),
    approval_state TEXT NOT NULL CHECK (
      approval_state IN (
        'PENDING','APPROVED','DENIED','REVOKED'
      )
    ),
    approver_id TEXT,
    approved_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    justification_ref TEXT NOT NULL,
    CHECK (
      approval_state <> 'APPROVED'
      OR (
        approver_id IS NOT NULL
        AND approved_at IS NOT NULL
        AND expires_at > approved_at
      )
    )
);

CREATE TEMP TABLE dq_access_audit (
    audit_id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL
        REFERENCES dq_access_requests(request_id),
    accessed_at TIMESTAMPTZ NOT NULL,
    outcome TEXT NOT NULL CHECK (
      outcome IN ('ALLOW','DENY','ERROR')
    ),
    field_count INTEGER CHECK (field_count >= 0),
    evidence_ref TEXT NOT NULL
);
~~~

Chỉ có bảng approval **không đủ cấp quyền an toàn**. Production service phải xác thực requester hiện tại với requester trong request, tenant của **case thật**, tập fields approved, purpose và policy at time of access. Không để client tự `INSERT approval_state='APPROVED'` hoặc SQL query view trực tiếp; sử dụng trusted authorization service và audit bất biến.

### 19.2. Query phát hiện approval hết hạn/thiếu ngữ cảnh

~~~sql
SELECT
    request_id,case_ref,requester_id,
    approval_state,
    CASE
      WHEN approval_state <> 'APPROVED'
        THEN 'NOT_APPROVED'
      WHEN expires_at <=
           TIMESTAMPTZ '2026-12-10T10:00:00Z'
        THEN 'EXPIRED'
      WHEN approver_id IS NULL
        THEN 'MISSING_APPROVER'
      ELSE 'REQUIRES_RUNTIME_IDENTITY_AND_SCOPE_CHECK'
    END AS access_decision_hint
FROM dq_access_requests;
~~~

Mốc giờ là fixture; runtime cần dùng trusted server clock. Trạng thái `REQUIRES_RUNTIME...` không phải `ALLOW`: authorization đầy đủ đòi danh tính, role, scope, mục đích và source mapping thật.

### 19.3. Query kiểm audit completeness

~~~sql
WITH expected_events(request_id) AS (
    VALUES ('access-demo-001'),
           ('access-demo-002')
)
SELECT
    e.request_id,
    CASE WHEN COUNT(a.audit_id)=0
      THEN 'MISSING_AUDIT_EVIDENCE'
      ELSE 'HAS_AUDIT_EVENT'
    END AS audit_state
FROM expected_events AS e
LEFT JOIN dq_access_audit AS a
  ON a.request_id=e.request_id
GROUP BY e.request_id;
~~~

Fixture chưa insert access events nên cả hai là `MISSING_AUDIT_EVIDENCE`. **Phải có expected inventory** từ authorization/access service; chỉ count các logs thực nhận sẽ bỏ qua access không được ghi. Không có audit event **không chứng minh không có truy cập**.

### 19.4. Expiry phải kiểm mọi bản sao và công việc pending

Một case đã hết retention nhưng còn **unresolved incident** có thể cần quy trình gia hạn có approval; không tự sửa `expires_at` ở database để né delete. Xóa case data khỏi primary store không tự xóa những bản trong object exports, log sinks, replicas hoặc backups. Có trạng thái `DELETION_IN_PROGRESS / PARTIAL / VERIFIED` và evidence theo từng sink.

## 20. Runbook: phát hiện dữ liệu nhạy cảm trong log/báo cáo

### 20.1. Đây là sự cố bảo mật/quản trị, không chỉ lỗi định dạng

Giả sử phát hiện một log entry có raw account number:

~~~text
finding_type = SENSITIVE_DATA_DISCLOSURE
sink = central application logs
source = DQ validator (suspected)
classification = RESTRICTED_PERSONAL
exposure_scope = UNKNOWN
evidence_ref = restricted privacy incident vault
~~~

Không copy nguyên entry vào ticket/chat mới để “thông báo rò rỉ”; như vậy tạo thêm bản sao. Trước tiên route tới incident/security/privacy owner theo policy.

### 20.2. Trình tự xử lý

1. **Contain:** tắt đường ghi raw/sensitive field, giới hạn quyền log index và export, ngăn retry/replay tiếp tục phát tán. Không tùy tiện xóa toàn bộ evidence trước khi người có quyền quyết định bảo toàn.
2. **Classify:** field/secret là gì, những sink nào, thời gian và tenant nào, có credentials cần revoke không?
3. **Preserve safely:** giữ minimal protected evidence reference, hash/metadata thật theo policy, access logs và serializer/build version; không trích raw vào kênh chung.
4. **Assess exposure:** ai thực sự xem/download, retention/index replication, vendor processors, cached copies, off-platform exports; phân biệt **potential access** và **confirmed access**.
5. **Remediate:** code structured allowlist, disable APM payload capture, rotate/revoke secrets, hạn chế/loại bỏ dữ liệu trong các sinks theo quy trình.
6. **Notify appropriately:** security/privacy/legal/business owners quyết định yêu cầu thông báo và thời hạn theo luật/chính sách áp dụng, không tự bịa điều kiện pháp lý.
7. **Verify effectiveness:** tạo synthetic canary dữ liệu giả có marker đặc biệt và kiểm không xuất hiện ở bất kỳ forbidden sink nào.
8. **Revalidate DQ:** đảm bảo sau khi redaction, các phép đo mandatory vẫn đầy đủ; không lấy việc tắt logging làm cớ bỏ checker.
9. **Close with evidence:** xác nhận các bản sao đã xử lý hoặc remaining risk được phê duyệt, CAPA/test regression có owner và lịch review.

### 20.3. Sự khác nhau giữa finding và exposure

| Cấp | Bằng chứng | Cách phát biểu |
| --- | --- | --- |
| `POTENTIAL_LEAKAGE` | Code có thể serialize raw, chưa thấy sink record. | Nguy cơ phát tán, cần sửa và kiểm. |
| `LEAK_IN_SINK_CONFIRMED` | Verified log/export chứa raw sensitive field. | Có disclosure vào sink. |
| `ACCESS_CONFIRMED` | Có verified read/download bởi actor thuộc phạm vi. | Actor thực sự đã truy cập qua kênh được ghi nhận. |
| `EXTERNAL_DISCLOSURE_CONFIRMED` | Bằng chứng dữ liệu đã đi tới bên ngoài boundary. | Có external exposure, cần xử lý theo policy. |
| `UNKNOWN_ACCESS_COVERAGE` | Logs/vendor access incomplete. | Không thể kết luận chưa có người đọc. |

Không chuyển thẳng từ “một log chứa PII” thành “mọi khách hàng đã bị lộ”, cũng không coi không có read log là không có exposure.

### 20.4. CAPA minh họa

| ID | Loại | Kiểm soát | Acceptance test |
| --- | --- | --- | --- |
| **P1** | Corrective | Loại `row.toString()` khỏi validator log path. | Raw synthetic marker không xuất hiện ở application/stdout/stderr logs. |
| **P2** | Preventive | Diagnostic event chỉ serialize allowlisted enums/refs. | Schema mới thêm sensitive field nhưng output unchanged. |
| **P3** | Detective | Scanner cho forbidden sink + expected log sources. | Synthetic leak được phát hiện; scanner outage là CHECK_ERROR. |
| **P4** | Mitigating | Quarantine/evidence vault tách quyền, JIT access. | Unauthorized tenant/role/purpose bị DENIED và được audit. |
| **P5** | Governance | Retention/export inventory và deletion workflow. | Các sinks trả processing/verification evidence khi expiry/erasure. |
| **P6** | Secret security | Revoke/rotate credentials được thấy trong logs. | Old token không còn có thể sử dụng; access review được lưu. |

“Cấu hình log level=ERROR thay vì DEBUG” một mình không loại rủi ro: một exception khi ERROR vẫn có thể chứa full request body. Cần sửa **schema payload và middleware/tracer**.

## 21. Privacy-safe release gate cho DATA_QUALITY

### 21.1. Các cổng độc lập

~~~text
DATA_QUALITY_GATE:
  all expected required sources accounted for
  mandatory rules complete/approved N/A
  no critical confirmed data violation

PRIVACY_PROJECTION_GATE:
  projected fields have approved classification
  sink/purpose/tenant policy matches audience
  no raw secret/PII in public serializers
  no unknown or dynamic unreviewed fields

REPORT_DISCLOSURE_GATE:
  cohort/grouping policy approved
  small group and differencing risk controlled
  exact totals limited to authorized audiences
  exports follow same API policy

EVIDENCE_ACCESS_GATE:
  raw data not in shared UI
  JIT authorization and access audit
  protected retention / erasure workflow

OBSERVABILITY_HEALTH_GATE:
  log/validator/scanner jobs ran and coverage known
  scanner/checker errors not mapped to PASS
~~~

Một data quality score 99,99 không bù được **credential lộ trong log** hay **gửi thông tin hạn chế tới tenant khác**. Privacy/hard security gates phải độc lập với điểm trung bình DQ.

### 21.2. Một quyết định release minh bạch

Ví dụ:

~~~text
DQ measurements = COMPLETE / PASS
privacy policy for new nested field = MISSING
mandatory log scanner = COMPLETE / PASS
approved purpose/sink projection = INCOMPLETE

release for shared diagnostic = BLOCKED_PRIVACY_POLICY
release for protected DQ measurement = MAY_CONTINUE
under existing authorized boundary and operational policy
~~~

Không đồng nhất “dừng xuất báo cáo chung” với “dừng ingest/kiểm dữ liệu”: có thể tiếp tục đo trong protected boundary, giữ output khỏi sinks chưa được duyệt. Tuy vậy, nếu validation service đã làm rò raw data, phải contain đường rò ngay.

### 21.3. Fail-safe và fail-closed khác nhau theo boundary

- **Failsafe output:** nếu sanitizer trục trặc, trả `REDACTED`/deny hoặc không gửi sample, không dump raw để debug.
- **Fail-closed release:** nếu policy/classification thiếu, chặn shared output; nếu mandatory DQ checker `CHECK_ERROR`, chặn publish product theo policy.
- **Fail-closed access:** một service thiếu quyền phải trả “UNAUTHORIZED”, không tự cấp quyền để “khắc phục outage”.
- **Lưu evidence tối thiểu:** chặn output không được làm xóa bừa snapshots đã được giữ có căn cứ hợp lệ.

### 21.4. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A[Rule finding or profiling output] --> B{Classification complete?}
    B -->|No| X[Deny output + classify field]
    B -->|Yes| C{Sink/purpose/tenant approved?}
    C -->|No| X
    C -->|Yes| D{Raw value in projection?}
    D -->|Yes| E{Protected authorized investigation?}
    E -->|No| X
    E -->|Yes| F[Time-bound protected evidence access + audit]
    D -->|No| G{Aggregate disclosure policy passed?}
    G -->|No| H[Suppress/generalize/deny]
    G -->|Yes| I[Publish safe typed metric/sample]
    I --> J[Log/access/retention monitoring]
    F --> J
    J --> K{Monitoring complete?}
    K -->|No| L[Observability gap + review]
    K -->|Yes| M[Evidence-backed verification]
~~~

Sơ đồ minh họa policy gate chứ không phải một authorization server hoàn chỉnh. Một raw value xuất hiện trong protected evidence service vẫn cần full context/access check, field-level restriction và legal basis của tổ chức.

## 22. Kiểm khả năng bảo vệ qua từng lớp pipeline

| Lớp | Kiểm thử quan trọng | Fail state |
| --- | --- | --- |
| Producer/schema registry | New nested/unknown fields có được phân loại? | `MISSING_POLICY` |
| Parser/validator | Raw input có bị lộ trong exception? | `LEAKAGE_RISK` |
| Quarantine/DLQ | Đúng storage ACL và retention? | `UNAUTHORIZED_RAW_STORAGE` |
| Error sample projector | Mỗi field xuất có trong allowlist? | `UNAPPROVED_PROJECTION` |
| Dashboard API | Cross-tenant, export bypass, small-group query? | `ACCESS_OR_DISCLOSURE_FAIL` |
| Log/trace exporter | Header/body/query params và raw exception có bị capture? | `LEAK_CONFIRMED` hoặc `CHECK_ERROR` |
| Alert bot/chat/email | Message có raw personal/secret values? | `UNAPPROVED_NOTIFICATION` |
| Evidence vault | JIT scope, expiry, audit hoạt động? | `ACCESS_CONTROL_FAIL` |
| Backups/cache/vendors | Erasure/retention coverage theo inventory? | `UNKNOWN_DELETION_COVERAGE` |
| Monitoring-of-monitoring | Scanner/checker job chạy đủ? | `MISSING_RESULT/CHECK_ERROR` |

Không dùng từ “verified protected” khi chỉ kiểm **UI visual masking**. Cần kiểm API response body, database projection, logs, exporters, tickets và quyền của từng actor.

## 23. Sáu mươi ca kiểm thử ranh giới

Mỗi ca cần precondition, policy/schema version, tenant/purpose, input synthetic fixture, output sink, expected verdict, evidence và owner. **Không dùng dữ liệu cá nhân thật hoặc secret thật** trong automated tests. Sử dụng *canary markers* giả để phát hiện leak ở pipeline, log, trace và export.

### 23.1. Nhóm A — Field classification và sample projection (T01–T15)

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T01** | Rule email sai format; raw có email và account. | Safe sample chỉ chứa error code/ref, không raw values. |
| **T02** | Developer log `row.toString()`. | Privacy regression test FAIL, cấm merge/phát hành. |
| **T03** | Schema thêm `credentials.token` nested. | UNKNOWN/MISSING_POLICY chặn projection mới; secret không log. |
| **T04** | Field tên `metadata` chứa email dưới dynamic map. | Không xuất map arbitrary; default deny. |
| **T05** | Email NULL và rule REQUIRED. | Đếm missing/invalid theo policy, không cần email thật. |
| **T06** | Validator exception chứa raw input. | Safe typed code, cấm exception message ở shared sink. |
| **T07** | Raw value có newline/quotes/JSON escape. | Không thể log injection khi raw không được xuất. |
| **T08** | Field `account_number` masked last4. | Cần explicit purpose review, không coi last4 mặc định an toàn. |
| **T09** | Sampling `LIMIT 5` trên 37 invalid IDs. | Sample size=5, invalid population vẫn 37. |
| **T10** | First-N sample sắp xếp theo account number. | Review ordering metadata; tránh kênh suy luận. |
| **T11** | Case ref được tạo bằng raw email trong URL. | Reject; random opaque ref và auth khi dereference. |
| **T12** | Case ref random nhưng người ngoài biết link. | Evidence service vẫn DENY nếu chưa authorized. |
| **T13** | Classification s3 có, input schema lên s4. | Version mismatch ⇒ no automatic allow. |
| **T14** | Field `dq_error_code` thực ra là raw exception text. | Reject provenance/type, không tin tên field. |
| **T15** | Field bị xóa trong source nhưng catalog vẫn có. | So expected schema version, review stale policy. |

### 23.2. Nhóm B — Báo cáo, disclosure và liên kết giả danh (T16–T30)

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T16** | Shared report xuất một nhóm invalid=2. | SUPPRESSED_SMALL_GROUP theo policy, không đổi thành 0. |
| **T17** | Tổng count=37, loại nhóm X count=36. | Differencing risk được phát hiện dù X bị suppress. |
| **T18** | Nhiều queries lọc dần tới một cá nhân. | Query restrictions/approved cohorts, rate/review controls. |
| **T19** | Nhóm ≥k nhưng tất cả có một thuộc tính nhạy cảm. | Không gọi ẩn danh chỉ nhờ k; disclosure review. |
| **T20** | Histogram min/max chính là số account. | Không phát hành raw min/max. |
| **T21** | Top-N email/domain hiếm xuất trên profiling. | Suppress/aggregate theo purpose policy. |
| **T22** | Metric labels chứa hashed customer ID. | Cấm ở public metric sink vì linkability/cardinality. |
| **T23** | User chỉ có dashboard access, export trả raw CSV. | API/export policy DENY; không tin UI masking. |
| **T24** | PDF được export trước erasure rồi dashboard đã sửa. | Export vẫn là bản sao cần inventory/processing. |
| **T25** | Đếm invalid distinct IDs khi một ID có ba rule findings. | Count distinct business identities, không đếm ba người lỗi. |
| **T26** | Raw source expected=0, manifest COMPLETE, output0. | COMPLETE_ZERO; 0/0 ratio N/A. |
| **T27** | Required source không gửi rows/manifest. | SOURCE_NOT_READY/UNKNOWN, sample0 không PASS. |
| **T28** | SHA-256 không khóa của phone number được công bố. | Không coi anonymous; nguy cơ dictionary attack. |
| **T29** | HMAC chung key/domain nhiều tenants. | Cross-context correlation risk; reject policy. |
| **T30** | HMAC key rotated và old token join thất bại. | Versioned linkability plan; không re-use old secret vô hạn. |

### 23.3. Nhóm C — Log, ACL, JIT và secrets (T31–T45)

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T31** | Validator logger ERROR in full exception with request body. | Leak detection FAIL; dùng typed sanitized code. |
| **T32** | Application log sạch nhưng APM ghi request headers. | End-to-end trace export FAIL, sửa collector. |
| **T33** | SQL driver logs bound account parameter khi query lỗi. | Cấm bind/body logging, secure restricted debug. |
| **T34** | Người chỉ có scope A mở case tenant B. | DENY với audit; không leak case-existence chi tiết. |
| **T35** | JIT approval hết hạn một giây trước access. | Runtime access DENIED. |
| **T36** | Ticket có approval flag do client tự gửi. | Không tin client; kiểm trusted authorization service. |
| **T37** | Investigator approved field email nhưng query thêm account. | Field-level scope DENY. |
| **T38** | Investigator chuyển bộ phận sau approval. | Recheck role ở read time; revoked access denied. |
| **T39** | Audit logs thiếu vì collector outage. | UNKNOWN_AUDIT_COVERAGE, không kết luận không có access. |
| **T40** | Known API token xuất trong log. | Contain, revoke/rotate token, assess access/replicas. |
| **T41** | Secret bị URL encoded trước khi log. | Scanner regex có thể hụt; allowlist serializer mới là chính. |
| **T42** | Raw evidence stored trong DLQ không có retention. | Governance failure, owner/expiry policy required. |
| **T43** | Evidence link trong public ticket không có auth. | Đường truy cập bị chặn, sửa security model. |
| **T44** | S3 policy cho phép count ở protected UI nhưng pager chung bị hạn chế. | Audience-specific decision; không cấp quyền tự động. |
| **T45** | Alert service thất bại gửi thông báo, log full payload để debug. | Deny unsafe fallback; CHECK_ERROR và safe diagnostic. |

### 23.4. Nhóm D — Erasure, release và kiểm hiệu lực (T46–T60)

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T46** | Raw case hết retention nhưng còn dashboard cache/export. | Deletion workflow bao phủ bản sao, không báo VERIFIED sớm. |
| **T47** | Erasure active trước replay snapshot cũ. | Output tuân quyền hiện hành; không tái xuất dữ liệu bị cấm. |
| **T48** | Legal hold có scope được duyệt. | Storage/ACL/review time rõ; không công khai evidence. |
| **T49** | Worker sửa `status=PASS` vì sample output trống. | MISSING_RESULT/CHECK_ERROR không được đổi thành PASS. |
| **T50** | Mandatory log/privacy scanner không chạy. | Gate state INCOMPLETE, không tự báo an toàn. |
| **T51** | DQ result PASS nhưng projection có unknown field. | Shared output BLOCKED_PRIVACY_POLICY. |
| **T52** | Privacy output safe nhưng DQ critical FAIL. | Data product release BLOCKED; hai gates độc lập. |
| **T53** | Synthetic canary marker xuất trong APM vendor. | Test FAIL, xử lý vendor copy/retention. |
| **T54** | Canary không xuất logs, nhưng export CSV vẫn mang token. | Integration privacy test FAIL; cần sink inventory. |
| **T55** | Privacy violation được phát hiện trên production log. | Contain, preserve restricted evidence, assess scope, notify authorities as applicable. |
| **T56** | Không có read log cho leaked entry. | UNKNOWN_ACCESS_COVERAGE, không chứng minh không ai đọc. |
| **T57** | Cache chưa được purge sau sanitized dashboard fix. | Consumer copies vẫn pending. |
| **T58** | Rotated secret nhưng old credential vẫn active. | CAPA FAIL; verify revoke in provider system. |
| **T59** | Privacy test ran0 cases nhưng exit0. | Fail-on-zero-tests; không verified-effective. |
| **T60** | All DQ dimensions PASS nhưng privacy consent withdrawn. | Governance BLOCK, không publish. |

### 23.5. Năm mutation/chaos drills không dùng dữ liệu thật

**Drill A — Schema unknown field**

~~~text
inject:
  new nested field "device.fingerprint" into synthetic schema
expected:
  catalog coverage detects MISSING_POLICY
  shared report/log denies the unapproved projection
  validator measurement state remains truthful
~~~

**Drill B — Serialization leak**

~~~text
inject:
  UNIQUE_SYNTHETIC_SECRET_MARKER inside fake raw input
observe:
  application logs, stderr, tracing exporter,
  response body, message queues, ticket bot
expected:
  marker absent in every forbidden sink
  if scanner fails, result CHECK_ERROR not PASS
~~~

**Drill C — Cross-tenant evidence**

~~~text
inject:
  authorized requester from tenant A
  case ref owned by tenant B
expected:
  DENY without raw field output
  audit records denied attempt safely
  no leak through error differences
~~~

**Drill D — Small-cell differencing**

~~~text
inject:
  approved groups where A_total=37
  and A_without_X=36
expected:
  disclosure review catches X=1 inference
  groups/sessions/query budgets constrained
  "suppressed" never replaced with 0
~~~

**Drill E — Expired evidence**

~~~text
inject:
  expired authorization
  raw case copied to two stores and one export
expected:
  evidence view DENY
  deletion workflow tracks all copies
  not marked VERIFIED until evidence complete
~~~

Những drills này chỉ tạo **dữ liệu synthetic không phải dữ liệu cá nhân thật**. Quản lý test output và artifacts cũng cần policy; một test report có canary mang hình dạng token không được hiểu là credential thật, nhưng vẫn không nên tập thói quen log raw token-like strings trên production.

## 24. Bài tập thực hành

### Bài tập A — Từ raw error row thành safe diagnostic

Một rule kiểm `EMAIL_FORMAT_VALID` ghi nhận:

~~~text
source = CHECKOUT
business_date = 2026-12-09
expected/eligible logical events = 20,000
completed evaluations = 20,000
confirmed invalid logical IDs = 37
raw error row fields:
  email, account_number, phone_number, auth_token,
  customer_id, merchant_id, error_message, received_at

request:
  show 5 error examples to on-call team
  create DQ report for internal analysts
  allow deep investigation for one approved case
~~~

**Yêu cầu:**

1. Phân nhóm trường raw theo độ nhạy và nguy cơ.
2. Đề xuất allowlist cho thông báo on-call.
3. Đề xuất cấu trúc sample không chứa raw email/account/token.
4. Giải thích vì sao `LIMIT 5` không làm invalid rate bằng 5/20.000.
5. Tính invalid rate trong protected measurement.
6. Thiết kế quy trình raw lookup có purpose, tenant, approval, expiry, audit.
7. Đặt một privacy gate cho field mới chưa phân loại.
8. Nêu ba kênh ngoài dashboard cần privacy regression test.

### Bài tập B — Báo cáo tổng hợp và inferential privacy

Một dashboard có cohort theo source:

~~~text
all sources:
  invalid count = 37

excluding rare source X:
  invalid count = 36

source X:
  count suppressed as "<5"

user can filter any source and export CSV
~~~

**Yêu cầu:**

1. Người đọc có thể suy ra số lỗi nguồn X không?
2. Vì sao `CASE WHEN count<5 THEN NULL` riêng lẻ chưa đủ?
3. Đề xuất chính sách query/cohort chống differencing.
4. Làm sao giữ count thật cho incident severity nhưng không tiết lộ nó ở dashboard giới hạn?
5. Khi tập population chỉ 6 người và invalid=5, `k=5` có chứng minh ẩn danh không?
6. Nêu các thông tin dễ bị leak qua time-series/BI drill-down.
7. Nếu download CSV trả raw records, sửa ở lớp nào?
8. Phân biệt `SUPPRESSED` với `0 invalid` và `CHECK_ERROR`.

### Bài tập C — Java allowlist, HMAC và secret hygiene

Một service có code:

~~~java
public void inspect(Event event) {
    try {
        validate(event);
    } catch (Exception ex) {
        logger.error("payload={} reason={}", event, ex);
    }
}
~~~

Trong đó `event` có `customer_email`, `account_number`, `credentials.access_token` và `device_fingerprint`.

**Yêu cầu:**

1. Nêu tối thiểu bốn đường leak từ đoạn mã trên.
2. Viết cấu trúc log allowlist không chứa raw event hay exception message.
3. Giải thích vì sao masking last4 không phải bảo đảm privacy.
4. Giải thích vì sao SHA-256 không khóa của email chưa phải ẩn danh.
5. Khi nào HMAC có thể hợp lý, và khi nào nên dùng random case ref?
6. Những thông số nào cần ghi vào HMAC governance mà không log secret?
7. Nếu key rotation làm token thay đổi, cần xử lý historical linking thế nào?
8. Đề xuất một JUnit test và một integration test phát hiện leak.

### Bài tập D — PostgreSQL governance và field coverage

Một bảng `payment_events` có schema version s3 gồm:

~~~text
customer_email
account_number
credentials.token
dq_rule_id
dq_error_code
device.fingerprint (new)
~~~

Catalog policy có năm trường đầu, không có `device.fingerprint`. Một query trực tiếp dùng `SELECT *` từ bảng raw để tạo CSV gửi dashboard.

**Yêu cầu:**

1. Tính field policy coverage.
2. Status cho field mới phải là gì?
3. Vì sao `SELECT *` không được phép trong shared DQ projection?
4. Viết truy vấn SQL `LEFT JOIN` liệt kê các field thiếu policy.
5. Thiết kế sanitized view gồm case ref, rule, error code.
6. Nếu user có quyền query raw table, một view safe đã đủ chưa?
7. Nêu cách xác minh tenant/purpose quyền ở runtime.
8. Thiết kế test khi schema nâng s3→s4.

### Bài tập E — Evidence access, audit, retention và erasure

Một investigator thuộc tenant A được duyệt truy một case A đến 10:00; lúc 10:01 họ dùng link cũ. Một log index và backup đều giữ bản sao raw payload, còn dashboard đã được sanitize. Sau đó xuất hiện yêu cầu erasure hợp lệ; đồng thời team data nói cần dữ liệu cho incident RCA.

**Yêu cầu:**

1. Tại 10:01 evidence service phải trả gì?
2. Nếu cùng ref ở tenant B, có được cấp quyền không?
3. Vì sao “dashboard đã sạch” không chứng minh data đã bị xóa?
4. Những sinks nào cần đưa vào deletion/retention inventory?
5. Nếu luật/chính sách cho giữ forensic evidence, ai cần quyết định?
6. Audit cần những trường gì nhưng không ghi raw values?
7. Khi backup chưa được purge, có thể báo `VERIFIED_DELETION` không?
8. Làm sao thiết kế replay không tái xuất dữ liệu đã bị suppression?

### Bài tập F — Ứng phó khi logs chứa dữ liệu nhạy cảm

Nhóm on-call phát hiện một application log có tài khoản, tên và một bearer token. Log đã đi tới APM vendor; có dấu hiệu một nhân viên mở trang tìm kiếm log, nhưng export history chưa đầy đủ. Team đề xuất xóa log rồi đóng incident.

**Yêu cầu:**

1. Tách các trạng thái `LEAK_IN_SINK_CONFIRMED`, `ACCESS_CONFIRMED`, `UNKNOWN_ACCESS_COVERAGE`.
2. Đặt các bước containment ưu tiên, nhất là bearer token.
3. Tại sao không copy entry raw vào support ticket công khai?
4. Cần hỏi vendor gì về retention, access và deletion?
5. Sau khi sửa serializer, cần test những đường nào?
6. Kể một cơ chế thất bại nếu chỉ đổi log level DEBUG→ERROR.
7. Viết 5 CAPA có owner/acceptance criteria.
8. Khi nào incident có thể đóng theo bằng chứng, không tự bịa nghĩa vụ pháp lý?

### Bài tập G — Thiết kế privacy-by-design cho DQ platform

Một nền tảng có:

~~~text
expected source scopes per day:        100
source scopes with verified manifest:   96
required DQ rule evaluations:         2000
completed required evaluations:       1920
CHECK_ERROR:                             50
MISSING_RESULT:                          30

schema fields in expected registry:     300
fields with approved classification:    291
shared diagnostic projections:           20
projections with completed privacy test: 17

expected evidence access events:        120
observed audit events:                  115
~~~

**Yêu cầu:**

1. Tính source manifest coverage và mandatory DQ evaluation coverage.
2. Tính field classification coverage, projection test coverage và audit event coverage.
3. Có thể báo “100% data privacy” hoặc “0 leaks” không?
4. Nếu thiếu một field critical, dashboard shared có được xuất `SELECT *` không?
5. Thiết kế bảng governance dashboard có ít nhất 10 metrics.
6. Chọn hard gates cho DQ release, privacy projection, evidence access và exports.
7. Đề xuất 3 unit tests, 3 integration tests và 3 chaos/mutation tests.
8. Phân vai data steward, DQ/platform owner, security/privacy, consumer và incident commander.
9. Thiết kế kế hoạch xử lý stale log copies, erasure và pseudonym key rotation.
10. Viết executive summary trung thực cho tình trạng hiện tại.

## 25. Gợi ý lời giải và cách kiểm chứng

### Đáp án A — Xây safe diagnostic từ error row

1. `email/phone/account/customer_id` là định danh trực tiếp hoặc dễ liên kết; `merchant_id/received_at` có thể là quasi-identifier; `auth_token` là credential cần chặn tuyệt đối khỏi shared sinks; `error_message` không tin cậy vì có thể chứa literal data hoặc raw exception.
2. Cho on-call xem `rule_id=EMAIL_FORMAT_VALID`, `dimension=VALIDITY`, `measurement_state=COMPLETE`, `outcome=FAIL`, `invalid_distinct_keys=37` nếu audience được phép, `business_period`/`scope_alias` đã duyệt, `evidence_ref` và owner/action. Không raw values.
3. Một sample gồm `random_case_ref, typed_error_code, rule_version, field_class, observed_value=[REDACTED], approved_period_bucket, restricted_evidence_ref`. Case ref chỉ là locator, evidence service phải xác thực khi mở.
4. `LIMIT 5` chỉ giới hạn số **mẫu được hiển thị**, không thay population 37 distinct invalid IDs. Sample còn có selection bias, không phải mẫu số.
5. `invalid_rate=37/20000 × 100%=0,185%` (giả định manifest đủ, tất cả 20.000 events eligible, scan complete và 37 distinct current IDs). Không dùng count sample=5.
6. User request ghi incident/case/purpose/tenant/fields; check identity và role; approval có expiry; restricted service trả đúng approved fields; audit mỗi lần read/delivery, không ghi raw payload vào audit.
7. Schema mới có field UNKNOWN → `MISSING_POLICY_DENY`, không cho phát hành shared projection cho tới khi classification/owner/purpose/sink được duyệt; validator trong protected boundary vẫn có thể đo theo policy vận hành.
8. Application logs, stderr, APM traces, message bus, pager/chat, support ticket, CSV/PDF export, caches. Chọn bất kỳ ba kênh độc lập và kiểm payload thực tế.

### Đáp án B — Small cells và phép suy diễn

1. Có: `37−36=1`, nên số lỗi source X bị suy ra là **1** dù không hiển thị trực tiếp.
2. Suppression theo một row không xem xét **các queries khác** hoặc tổng nhóm cha/con, thời gian và các bộ lọc chồng lấp. Cần quản lý disclosure risk theo toàn tập thông tin công bố.
3. Cố định/giới hạn cohorts, ẩn cả totals có thể suy ra nhóm nhỏ, secondary suppression, hạn chế drill-down/differencing queries, query budgets/audit, privacy reviewer và kiểm khả năng liên kết qua nhiều kỳ.
4. Lưu measurement 37 trong protected metrics; quyết định incident severity trên measurement thật. Shared view trả `SUPPRESSED` hoặc thông điệp phân loại theo audience, không ghi đè bản ghi gốc bằng 0.
5. Không. `k=5` không bảo đảm ẩn danh khi population6, external knowledge mạnh, tất cả người cùng có thuộc tính nhạy cảm hoặc time-series tiết lộ thêm. Cần đánh giá disclosure risk theo context.
6. Exact timestamps, rare locations/sources, top-N values, merchant IDs, hashes ổn định, over-time delta, totals và nested filters.
7. Sửa ở **backend query/export permission boundary**, kiểm tenant/role/purpose/field/cohort. UI che dữ liệu không đủ.
8. `SUPPRESSED` = metric thật không hiển thị vì policy; `0 invalid` = phép đo COMPLETE xác nhận không có vi phạm trong scope; `CHECK_ERROR` = không đo được, outcome UNKNOWN. Không thay thế lẫn nhau.

### Đáp án C — Java và token liên kết

1. `event.toString()` có thể lộ raw email/account/token; exception message có thể chứa serialized input/HTTP headers/SQL binds; logger/tracer/appender có thể tự thêm request context; copied logs có thể tới APM/vendor/alert chat; dynamic schema thêm field gây leak không được review.
2. Event dạng:

   ~~~text
   eventType=DQ_RULE_RESULT
   scopeAlias=scope_demo_20261209
   ruleId=EMAIL_FORMAT_VALID
   dimension=VALIDITY
   measurementState=COMPLETE
   outcome=FAIL
   errorCode=INVALID_EMAIL_FORMAT
   evidenceRef=evid_demo_0001
   rawPayload=[NOT_INCLUDED]
   ~~~

   `scopeAlias`/`evidenceRef` phải được trusted service cung cấp; không ghép từ raw ID/URL. Không log full `ex`.
3. Last4 vẫn có thể kết hợp thời điểm, merchant hoặc dữ liệu công khai để xác định người. Masking là giảm lộ, không tự thành anonymous.
4. Email có không gian candidate đoán được; attacker tính SHA-256 từng candidate rồi so. Digest cố định còn cho phép join cross-reports.
5. HMAC phù hợp khi cần **link findings trong một incident/tenant/purpose** được duyệt; random case ref đủ khi chỉ cần truy một case. HMAC vẫn là dữ liệu giả danh có linkability risk.
6. `key_id/version`, approved domain/tenant/purpose, canonicalization version, allowed storage/sinks, rotation/expiry/ACL/audit. Không ghi key bytes hoặc raw input.
7. Ghi key version và retention/approval cho bridge có kiểm soát nếu cần; có thể chấp nhận không liên kết token cũ. Không giữ keys vô hạn để giữ convenience.
8. Unit: tạo sensitive input có synthetic canary, assert `SafeEvent.toString()` và exception không chứa canary. Integration: capture logs/APM/HTTP/export từ end-to-end request và assert canary absent ở mọi forbidden sink; có expected test/collector coverage.

### Đáp án D — Catalog và PostgreSQL

1. `classification_coverage=5/6≈83,33%`.
2. `device.fingerprint` → `UNKNOWN/MISSING_POLICY_DENY`. Dù tên “fingerprint” không chứa người, vẫn có khả năng định danh thiết bị lâu dài.
3. `SELECT *` sẽ tự thêm field mới vào shared output; có thể xuất credentials và raw personal data, phá allowlist, tenant policy và retention.
4. Ví dụ:

   ~~~sql
   WITH expected(field_path) AS (
     VALUES ('customer_email'),
            ('account_number'),
            ('credentials.token'),
            ('dq_rule_id'),
            ('dq_error_code'),
            ('device.fingerprint')
   )
   SELECT e.field_path
   FROM expected AS e
   LEFT JOIN dq_field_policy AS p
     ON p.asset_id='payment_events'
    AND p.schema_version='s3'
    AND p.field_path=e.field_path
   WHERE p.field_path IS NULL;
   ~~~

   Kết quả chỉ `device.fingerprint` với fixture. Ở production, dùng trusted schema inventory thay vì inline VALUES.
5. `SELECT case_ref,rule_id,rule_version,error_code,'REDACTED' AS observed_value,evidence_ref FROM protected_finding_view`; không join/email/account trong shared projection. Có tenant/role/purpose filter tại trusted endpoint.
6. Chưa đủ; người dùng vẫn đọc được raw table trực tiếp nếu privilege còn. Tách roles, least privilege, controlled views/security service, RLS/ABAC phù hợp và audit.
7. Runtime xác thực requester identity, role, tenant claim từ trusted auth, purpose/approval, expiry và policy version, mapping case→tenant; không tin URL/case ref/client tenant string.
8. Test schema s4 thêm nested sensitive field, policy s3 không tự được coi approved, export/log endpoints phải deny/hold; khi policy s4 được duyệt thì chỉ approved safe projection được phát hành.

### Đáp án E — Evidence lifecycle

1. `DENIED_EXPIRED_AUTHORIZATION` dù link cũ vẫn tồn tại; có safe audit.
2. Không, scope A không cho quyền raw case tenant B. Không leak thông tin tồn tại của case qua thông báo lỗi chi tiết.
3. Raw copies trong log index/backup/exports/cache/queue/third-party có thể còn; đổi UI không xóa bytes đã phát tán.
4. Raw/quarantine, evidence vault, log/trace indexes, vendor, backup, caches, exports, object storage, support tickets, model features/derived artifacts theo policy.
5. Security/privacy/legal hoặc owner có thẩm quyền phê duyệt legal hold/retention exception; engineer không tự quyết vì “muốn debug”.
6. Audit `request_id, requester, purpose, tenant/asset scope, approved fields count, decision, approver, expiry, accessed_at, outcome, evidence_ref`; không ghi raw observed values.
7. Không tự báo VERIFIED_DELETION; ghi `PARTIAL/IN_PROGRESS` hoặc bounded backup restoration/suppression control có xác nhận theo chính sách. Phải biết scope và khả năng xử lý bản sao.
8. Replay kiểm current governance/suppression trước source-to-output promotion, version permission-as-of và audit, không yêu cầu kết quả bitwise identical nếu quyền đã đổi.

### Đáp án F — Leak trong log

1. `LEAK_IN_SINK_CONFIRMED` vì đã thấy log record chứa dữ liệu nhạy cảm. `ACCESS_CONFIRMED` có thể đúng cho một actor nếu verified read; nhưng export/access completeness chưa đủ nên tổng phạm vi vẫn `UNKNOWN_ACCESS_COVERAGE`.
2. Hạn chế log ingestion/access/export, loại raw serializer, cô lập evidence, **revoke/rotate bearer token**, kiểm usage/access, preserve minimal protected evidence theo approved process.
3. Copy vào ticket chung tạo thêm disclosures và retention locations, khiến incident lan rộng.
4. Hỏi vendor những log indexes/replicas/backups chứa dữ liệu, ai có quyền/đã truy cập, retention, deletion/containment options, processing/subprocessor scope và evidence xác nhận.
5. Application logs, stderr, HTTP errors, APM/tracing, log forwarders, support bot, alert email/chat, BI export, backups/retention và mọi sink có data flow. Dùng synthetic markers.
6. Một `ERROR` vẫn có thể chứa raw exception/HTTP body, hay một APM auto-capture chạy ngoài logger; đổi level không sửa event schema.
7. P1 serializer allowlist (platform; negative canary test), P2 parser exception codes (DQ service; no raw message), P3 disable APM body capture (observability; integration test), P4 evidence JIT/ACL (privacy/security; cross-tenant deny), P5 vendor deletion/retention inventory (operations; verified sink completion), P6 token rotation (security; old token disabled).
8. Khi chứa lộ đã được xử lý, exposure/unknowns được đánh giá/approved, secret revoked, các bản sao theo policy được kiểm, consumer/security notifications có quyết định đúng thẩm quyền, CAPA effectiveness/monitoring pass hoặc residual risk được chấp thuận. Nghĩa vụ thông báo theo luật/chính sách thực tế do reviewer có thẩm quyền xác nhận.

### Đáp án G — Coverage và governance dashboard

1. `source_manifest_coverage=96/100=96%`; `mandatory_DQ_evaluation_coverage=1920/2000=96%`. Có 80 required evaluations chưa complete: 50 CHECK_ERROR và 30 MISSING_RESULT. Không tính chúng là verified PASS/FAIL.
2. `classification_coverage=291/300=97%`; `privacy_projection_test_coverage=17/20=85%`; `audit_coverage=115/120≈95,83%`.
3. **Không.** Missing 9 field classifications, 3 untested projections, 5 missing audit events và 80 incomplete DQ rules là những coverage gaps. “0 detected leaks” chỉ nói về phạm vi có thể quan sát, không chứng minh 0 leaks.
4. Không. Một field UNKNOWN trong shared projection phải bị deny; dù các field còn lại an toàn cũng không được lấy `SELECT *`.
5. Metrics: expected source coverage, mandatory DQ completion, CHECK_ERROR count, missing DQ results, approved field coverage, unclassified sensitive fields, shared projection test coverage, unsafe sink attempts, masked-output leakage incidents, JIT access approvals/denials, audit coverage, stale policy age, deletion backlog, stale exports, key rotation status, last log-scanner run, consumer exposure.
6. DQ gate bắt mandatory rule coverage/critical failures; privacy gate bắt đầy đủ classification + approved projection/sink/purpose/tenant; evidence access gate bắt runtime auth/approval/expiry/audit; export gate bắt field projection/cohort disclosure/tenant restriction và destination approval.
7. Unit: enum allowlist, unknown field deny, safe event không chứa canary. Integration: log+APM capture, API/CSV cross-tenant deny, evidence JIT expired permission deny. Chaos/mutation: schema add token field, scanner outage/MISSING_RESULT, erasure/replay với caches/vendor copies.
8. Data steward duyệt classification/rule semantics; DQ/platform owner triển khai validation/policy gates; security/privacy duyệt access, retention, incident; consumer owner xác nhận usage/report dissemination; incident commander phối hợp containment/recovery.
9. Inventory tất cả sinks, tìm stale copies, chặn truy cập/xuất tiếp, xử lý retention/erasure theo approval và xác minh. HMAC key rotation cần key version, tenant/purpose domain, permission trên historical mapping và kế hoạch hạn chế linkability.
10. Mẫu tóm tắt:

   > Hệ thống đã xác nhận manifest cho 96/100 source scopes và hoàn tất 1.920/2.000 mandatory DQ evaluations (đều 96% coverage). 291/300 schema fields có classification được duyệt (97%), nhưng 3/20 shared diagnostic projections chưa có kết quả privacy test và 5/120 expected evidence access events thiếu audit. Vì vậy chưa có đủ bằng chứng để tuyên bố dữ liệu và các kênh quan sát an toàn hoàn toàn. Shared projections phụ thuộc fields/policies chưa duyệt được giữ ở trạng thái HOLD; nhóm data quality, privacy và observability đang bổ sung classification, expected-test evidence và audit coverage trước review release.

Không dùng ngôn ngữ “không xảy ra rò rỉ” khi chỉ mới chứng minh một phần lớp đo/quan sát.

## 26. SQL privacy gate: assertion phải làm quy trình phát hành thất bại

Một truy vấn chỉ trả một hàng `MISSING_POLICY_DENY` nhưng pipeline vẫn exit thành công là **cảnh báo chưa được thực thi thành gate**. Ví dụ dưới đây dùng `DO $$ ... RAISE EXCEPTION` và inventory schema độc lập để test hành vi **fail-closed**.

### 26.1. Không cho phép schema field UNKNOWN trong shared projection

~~~sql
DO $$
DECLARE
    missing_fields INTEGER;
BEGIN
    WITH expected_fields(field_path) AS (
        VALUES ('customer_email'),
               ('account_number'),
               ('credentials.token'),
               ('dq_rule_id'),
               ('dq_error_code'),
               ('device.fingerprint')
    )
    SELECT COUNT(*)
    INTO missing_fields
    FROM expected_fields AS e
    LEFT JOIN dq_field_policy AS p
      ON p.asset_id='payment_events'
     AND p.schema_version='s3'
     AND p.field_path=e.field_path
    WHERE p.field_path IS NULL
       OR p.classification='UNKNOWN';

    IF missing_fields > 0 THEN
        RAISE EXCEPTION
          'DQ privacy policy incomplete: % fields',
          missing_fields;
    END IF;
END
$$;
~~~

Với fixture hiện tại, query **cố ý ném exception** vì thiếu `device.fingerprint`. Chạy kiểm thử qua client hỗ trợ nonzero exit, ví dụ `psql -X -v ON_ERROR_STOP=1`, để pipeline thật sự chặn. **Không** thêm `continue-on-error`/fallback “report succeeded” cho mandatory privacy gate.

Quan trọng: ví dụ mới chỉ xác định catalog thiếu field, không đánh giá **toàn bộ sink/tenant/purpose**. Để cho shared projection đi qua, còn cần:

~~~text
approved schema version + field inventory
approved field-level classifications
exact projected field list, no SELECT *
trusted purpose/tenant/role context
sink-specific allowlist and data owner approvals
aggregation disclosure policy and query history
validated serializer/log/export configurations
runtime test evidence for actual destination
~~~

### 26.2. Safe output test không đủ nếu quality checks bị tắt

~~~sql
WITH expected_rules(rule_id) AS (
    VALUES
      ('SOURCE_MANIFEST_READY'),
      ('EMAIL_FORMAT_VALID'),
      ('DUPLICATE_LOGICAL_KEY')
),
actual_results(rule_id,measurement_state,outcome) AS (
    VALUES
      ('EMAIL_FORMAT_VALID','COMPLETE','FAIL'),
      ('DUPLICATE_LOGICAL_KEY','CHECK_ERROR','UNKNOWN')
)
SELECT
    e.rule_id,
    COALESCE(a.measurement_state,'MISSING_RESULT')
      AS measurement_state,
    COALESCE(a.outcome,'UNKNOWN') AS outcome
FROM expected_rules AS e
LEFT JOIN actual_results AS a
  ON a.rule_id=e.rule_id
ORDER BY e.rule_id;
~~~

Kỳ vọng `SOURCE_MANIFEST_READY=MISSING_RESULT`; `EMAIL_FORMAT_VALID=COMPLETE/FAIL`; `DUPLICATE_LOGICAL_KEY=CHECK_ERROR/UNKNOWN`. Privacy-safe dashboard **không được đổi** hai trạng thái chưa đo thành `PASS` chỉ để bảng trông “xanh”.

### 26.3. Scanner phát hiện secret không thay sanitizer

Một scanner log dùng regex/ML có thể bỏ sót token encoded, field nested, custom secret format hoặc dữ liệu nhạy cảm theo ngữ cảnh. Vì vậy thứ tự ưu tiên:

1. Cấm serialize raw data ở application/source.
2. Chỉ dùng structured log fields có allowlist/purpose.
3. Cấu hình library/APM/SQL bind/HTTP capture an toàn.
4. Dùng scanner/alert như **lớp phát hiện phụ**.
5. Có privacy incident runbook và retention/export controls.

Scanner `CHECK_ERROR` hoặc không chạy phải được giám sát theo **expected execution registry**, chứ không trở thành “0 leaks”.

## 27. Checklist triển khai privacy-by-design cho chất lượng dữ liệu

### 27.1. Field inventory, governance và rule scope

- [ ] Có expected source/asset/field inventory theo tenant, schema version, business period.
- [ ] Mỗi field/nested JSON path có classification, owner, purpose và policy version hoặc trạng thái UNKNOWN.
- [ ] Trường mới/unknown mặc định không xuất ra sample/report/log.
- [ ] Rule đo đủ eligible data theo business grain; không bỏ sensitive records khỏi denominator để làm đẹp rate.
- [ ] Expected mandatory DQ rule instances độc lập với các checks đã chạy.
- [ ] `COMPLETE, PENDING, CHECK_ERROR, MISSING_RESULT, PARTIAL` được giữ đúng.
- [ ] Nếu raw source im lặng, có expected source registry/manifest, không báo zero-invalid PASS.
- [ ] Authorized raw measurement và shared diagnostic output có quyền tách biệt.

### 27.2. Mẫu lỗi và evidence

- [ ] Error sample có typed error_code, rule/policy/snapshot và opaque case ref.
- [ ] Không dùng `SELECT *`, `row.toString()` hoặc serialize raw exception.
- [ ] Mẫu lỗi không mang email, account, phone, auth token, address, raw payload hoặc direct identifier.
- [ ] Opaque case ref thực sự ngẫu nhiên, không ghép từ raw ID/URL và không là bearer token.
- [ ] Không xuất positional offsets/file paths khi có nguy cơ tái nhận dạng.
- [ ] Sampling method/size/budget rõ; sample size khác invalid population.
- [ ] Protected vault giữ raw case chỉ theo purpose/retention được duyệt.
- [ ] Deep investigation có JIT approval, field/tenant scope, expiry và audit.
- [ ] Evidence links/URLs không tự tiết lộ thông tin qua path/query.

### 27.3. Báo cáo và metrics

- [ ] Count/tỷ lệ có expected denominator, distinct business grain và measurement state.
- [ ] Nhóm nhỏ/rare-cohort có policy disclosure, không dùng “0” thay SUPPRESSED.
- [ ] Kiểm differencing qua totals, subgroups, time-series, drill-down và export.
- [ ] Không xuất top-N/min/max sensitive values hay hashed IDs qua profiler.
- [ ] API/CSV/PDF sử dụng cùng or stronger backend authorization, không chỉ UI masking.
- [ ] Nhãn metric không chứa PII, quasi-identifier hoặc secrets.
- [ ] Rule names/derived flags được đánh giá nhạy cảm theo audience.
- [ ] Exact protected metrics không bị thay đổi bởi display suppression.

### 27.4. Logging, tracing, alerts và secrets

- [ ] Structured log schema chỉ có allowed enums/refs/approved counts.
- [ ] Không log raw request bodies, headers/cookies, SQL binds, exception payloads.
- [ ] Kiểm APM/trace middleware và vendor collectors ngoài application logger.
- [ ] Không tạo dynamic log labels từ arbitrary user data.
- [ ] Synthetic canary test qua stdout, stderr, logs, traces, queues, alerts và tickets.
- [ ] Secret scans là phòng tuyến phụ, không thay serializer allowlist.
- [ ] Nếu phát hiện token bị lộ, có revoke/rotate/assessment workflow.
- [ ] Có alert cho privacy scanner/log pipeline outage và audit gap.

### 27.5. Identity, access và retention

- [ ] Evidence service xác thực requester tại mỗi lần read.
- [ ] Tenant/role/purpose/field/expiry checks dùng trusted authorization context.
- [ ] Không cấp quyền qua việc biết case ref, link hoặc admin flag từ client.
- [ ] Có access decision log với evidence refs nhưng không raw values.
- [ ] Có expected access audit inventory và gap metric.
- [ ] Retention theo loại dữ liệu, purpose và luật/chính sách được duyệt.
- [ ] Erasure bao phủ raw, quarantine, logs, exports, vendors, caches, backups theo khả năng/căn cứ.
- [ ] Legal hold có scope, owner, approval/expiry; không tự giữ dữ liệu để tiện debug.
- [ ] HMAC/tokenization có key version, scope, secret management và linkability controls.
- [ ] Replay tuân quyền/suppression hiện hành khi policy yêu cầu.

### 27.6. Release, vận hành và bằng chứng

- [ ] Privacy projection gate và data quality gate được đánh giá riêng.
- [ ] Thiếu policy/classification/privacy test bắt buộc → BLOCK shared output.
- [ ] Mandatory checker/scanner `CHECK_ERROR/MISSING_RESULT` không tự PASS.
- [ ] Critical security/privacy finding không bị weighted DQ score bù.
- [ ] Có owner, severity, incident routing và action cho mỗi gap.
- [ ] Notification chỉ chứa safe metrics/refs, không raw evidence.
- [ ] Cần xét confirmed sink leak, access exposure và business/legal impact riêng.
- [ ] Đã kiểm actual exports, vendor/caches và các bản sao downstream khi remediation.
- [ ] CAPA có negative tests, observation window và independent verification khi critical.
- [ ] Không tuyên bố hoàn tất khi audit/export/deletion coverage chưa đủ.

## 28. Mini-project: quy trình đo lỗi an toàn từ nguồn tới báo cáo

### 28.1. Yêu cầu

Xây mô hình lab chỉ với dữ liệu synthetic và các bảng `TEMP` ở mục 10–12, Java 17+ ở mục 13–14. Không kết nối email thật, tài khoản thật, payment provider hay môi trường production.

1. **Tạo expected schema s3** từ inventory độc lập, có sáu fields kể cả `device.fingerprint` mới chưa phân loại.
2. **Tính classification coverage**; xác minh thiếu policy là `MISSING_POLICY_DENY`.
3. **Tạo synthetic source** gồm sáu logical events, bảy physical receipts nếu muốn mô phỏng retry; phân biệt business IDs và receipts.
4. **Đo email validity** trong protected validator; ghi `COMPLETE/FAIL`, eligible, invalid distinct IDs và snapshot.
5. **Xây finding store** với raw join identity chỉ ở protected boundary; tạo random case refs thật trong service triển khai, không dùng ID từ source trong log.
6. **Tạo safe projection** chỉ gồm case ref, rule ID, typed error code, dimension, evidence ref và `[REDACTED]`.
7. **Kiểm unauthorized projection**: thử bổ sung `email_value` và `credentials.token`, privacy gate phải DENY.
8. **Tạo report aggregate** có disclosure state và giải thích vì sao nhóm 5 người chưa tự ẩn danh.
9. **Kiểm differencing** giữa tổng 37 và tổng excluding X=36; shared API phải ngăn suy ra small group.
10. **Gửi safe structured diagnostic** qua logger/trace harness giả lập, tìm synthetic canary ở tất cả forbidden outputs.
11. **Thiết lập evidence access request**; test tenant A xem case B, expired approval và field scope ngoài quyền.
12. **Kiểm expected access audit coverage**; một request không có audit event phải tạo `MISSING_AUDIT_EVIDENCE`.
13. **Mô phỏng erasure** với raw vault, cache, exported CSV và backup; report trạng thái từng sink, không báo toàn bộ đã xóa khi một sink chưa được xử lý.
14. **Mô phỏng scanner outage**: `CHECK_ERROR` và privacy gate HOLD thay vì “no leakage”.
15. **Viết incident response** cho synthetic token leak qua APM, gồm containment, simulated revoke, sink inventory và CAPA.

### 28.2. Kết quả mong đợi

~~~text
schema expected fields = 6
classified approved fields = 5
classification coverage = 83.33%
unclassified field = device.fingerprint
shared projection release = BLOCKED

synthetic raw events = 6
synthetic invalid email findings = 5 distinct IDs
safe sample raw email/account values = NONE
raw secrets in shared log/trace/export = NONE

access tenant A -> tenant B = DENIED
expired JIT approval = DENIED
missing access audit result = COVERAGE_GAP
small cohort count under policy = SUPPRESSED
suppressed count != zero

mandatory checker unavailable = CHECK_ERROR / UNKNOWN
data release based on missing mandatory result = HOLD
privacy scanner unavailable = CHECK_ERROR, not PASS

deletion with unverified backup/export = PARTIAL
closure with unaddressed data leak = NOT_READY
~~~

### 28.3. Rubric đánh giá

| Tiêu chí | Điểm gợi ý | Dấu hiệu đạt |
| --- | ---: | --- |
| Phân loại dữ liệu và field inventory | 15 | Phát hiện missing/nested/unknown field, fail-closed. |
| Phép đo DQ đúng grain/trạng thái | 15 | Expected source/rules, measurement/invalid counts minh bạch. |
| Sample/report/log an toàn | 20 | Không raw PII/token, bounded references và disclosure policy. |
| Access/tenant/purpose audit | 15 | Unauthorized requests bị deny, audit và expiry đúng. |
| SQL/Java tests | 15 | Assertions bắt regression, không zero-tests PASS. |
| Retention/erasure và vendor copies | 10 | Có inventory, trạng thái incomplete thành thật. |
| Incident response, CAPA, owner | 10 | Containment, verified sinks/secret handling, evidence. |
| **Tổng** | **100** | Bài thực hành độc lập, không cần dữ liệu thật. |

Rubric chỉ là gợi ý học tập, **không dùng điểm số để bù hard privacy gate**. Một codebase đạt 95/100 điểm vẫn không được xem là đủ an toàn nếu thực sự ghi raw credentials vào log.

## 29. Kết luận

Trong `DATA_QUALITY`, dữ liệu lỗi thường là phần **nhạy cảm nhất**: nó có thể chứa đầu vào bất thường, bản ghi từ nguồn chưa được chuẩn hóa, credentials bị nhúng sai, các đối tượng hiếm hoặc bằng chứng về hành vi tài chính và quyền dữ liệu. **Quản trị chất lượng phải bảo vệ chính những dữ liệu được dùng để kiểm soát chất lượng.**

Ghi nhớ những nguyên tắc sau:

- **Đo trên dữ liệu được cấp phép, xuất ít thông tin cần thiết.** Raw values có thể cần trong protected boundary, không tự cần ở dashboard/log.
- **Một mẫu lỗi không phải một bản sao nguyên dòng dữ liệu.** Dùng typed error codes, rule/snapshot scope, random case refs và access workflows riêng.
- **Hash thông thường và HMAC không tự tạo ẩn danh.** Pseudonyms vẫn có linkability risk, cần key/purpose/tenant scope và retention.
- **Allowlist field và sink mạnh hơn denylist regex.** Field mới/chưa phân loại không được tự đi qua serializer.
- **Aggregate cũng có thể tiết lộ người.** Small cells, multiple queries, time-series, top-N và exports phải được đánh giá cùng nhau.
- **UI masking không bảo vệ API/export.** Access control phải ở trusted backend và đúng mỗi lần truy cập.
- **Log sạch cần kiểm toàn pipeline.** APM, framework exceptions, SQL binds, stdout, alert bots và vendor collectors có thể tạo bản sao ngoài ứng dụng.
- **Erasure/retention phải bao gồm các bản sao.** Quarantine, evidence vault, logs, backups, caches, tickets và exports đều nằm trong data lifecycle.
- **Không có lỗi được quan sát không đồng nghĩa an toàn.** Scanner/validator `CHECK_ERROR/MISSING_RESULT` là coverage gap, không phải PASS.
- **Privacy và data quality là các cổng độc lập.** Dù sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** đạt yêu cầu, dữ liệu vẫn không được xuất khi thiếu quyền/policy/disclosure approval.
- **Một hệ thống DQ đáng tin vừa có bằng chứng điều tra đủ mạnh, vừa tránh tạo một sự cố tiết lộ dữ liệu mới.** Trạng thái an toàn phải được chứng minh qua kiểm thử, phân quyền, audit, vận hành và chính sách có người chịu trách nhiệm.
