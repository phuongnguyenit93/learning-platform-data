# Chuyển sự kiện lỗi sang luồng cách ly có đủ bằng chứng

**Chương:** Kiểm soát luồng  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt

Một luồng Kafka nhận các sự kiện `PAYMENT_CAPTURED`. Trong một phút, pipeline gặp ba tình huống:

- Sự kiện `E-1001` có `currency="??"`, vi phạm contract thanh toán đã được xác nhận.
- Sự kiện `E-1002` có `customer_id` chưa tìm thấy trong snapshot tham chiếu, nhưng hệ thống biết dữ liệu khách hàng có thể đến muộn.
- Sự kiện `E-1003` có cấu trúc hợp lệ nhưng dịch vụ đối soát sổ cái trả timeout; pipeline **không biết** amount đúng hay sai.

Nếu gửi cả ba xuống một topic `errors` rồi đánh dấu `invalid_data=true`, hệ thống đã đánh đồng ba bản chất khác nhau. Nếu chỉ ghi “lỗi parse” vào log rồi commit offset, nhân viên vận hành không còn đủ dữ kiện để tìm message gốc. Nếu phát sự kiện lỗi chứa toàn bộ số tài khoản vào một topic ai cũng đọc được, hoạt động giám sát trở thành rủi ro rò rỉ dữ liệu. Và nếu consumer gửi message vào luồng cách ly thành công nhưng crash trước commit offset, lần chạy lại có thể **tạo thêm bản ghi cách ly hoặc tác động nghiệp vụ**.

**Luồng cách ly (*quarantine stream*)** là một tuyến xử lý có kiểm soát dành cho những sự kiện **không được phép đi tiếp vào đầu ra chính** tại thời điểm ra quyết định. Mỗi lần cách ly phải có **bằng chứng đủ để xác định, giải thích, điều tra và kiểm tra lại**, cùng cơ chế idempotency, phân quyền, thời hạn xử lý và thông tin nguồn.

Trong `DATA_QUALITY`, “đủ bằng chứng” không chỉ là thông báo ngoại lệ. Nó phải liên kết sự kiện, nguồn, ngữ cảnh thời gian, phiên bản kiểm tra và quyết định xử lý với sáu chiều chất lượng: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Bài này hướng dẫn kiến trúc, contract, SQL/PostgreSQL, Java 17+, xử lý Kafka-style stream, metrics và thực hành xử lý từ lúc phát hiện lỗi đến lúc quyết định có được **release** hay không.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `ACCEPT`, `WARN`, `REJECT`, `QUARANTINE` với `PENDING`, `CHECK_ERROR` và `UNKNOWN` trong xử lý streaming.
2. Thiết kế **quarantine envelope** gồm identity, provenance, rule evidence, processing context, security scope và lifecycle metadata.
3. Phân biệt **business-invalid events**, **suspected violations**, **late reference data**, **malformed payloads** và **technical checker failures**.
4. Xác định lúc nào có thể **ACK/commit offset**, lúc nào phải retry có giới hạn hoặc dừng partition, và khi nào cần lưu durable quarantine receipt trước.
5. Giữ tính lũy đẳng khi broker redeliver, retry producer, replay/backfill hoặc người kiểm duyệt reprocess cùng sự kiện.
6. Không để quarantine topic trở thành **điểm rò PII**, “thùng rác vô thời hạn” hoặc nơi bypass data-quality rules.
7. Viết SQL lưu receipt, case, kết quả rule, bằng chứng, phiên bản quyết định và trạng thái giải quyết; đo backlog/error rates theo mẫu số đúng.
8. Xây dựng Java policy engine có thứ tự ưu tiên xác định và kiểm tra đủ mandatory rules.
9. Thiết kế đường **revalidation/release** với quyền phê duyệt, snapshots, idempotent publication và các hard gates.
10. Kiểm thử các failure modes như poison message, lỗi serializer, mất manifest nguồn, duplicate partition offsets, timeout sau ghi và side effect không rõ trạng thái.

## 1. “Cách ly” là một quyết định điều khiển luồng, không phải nhãn lỗi chung

### 1.1. Bốn hành động và ba trạng thái chưa hoàn tất

| Trạng thái/hành động | Có được chuyển sang dữ liệu phục vụ không? | Ý nghĩa | Hướng tiếp theo |
| --- | --- | --- | --- |
| **ACCEPT** | Có nếu batch/product gate cũng đạt. | Tập rule bắt buộc đầy đủ và record đạt contract. | Curated/output. |
| **WARN** | Có điều kiện theo usage. | Có cảnh báo được phép đi tiếp. | Curated kèm warning ledger, remediation. |
| **REJECT** | Không. | Vi phạm đã xác nhận và policy quy định từ chối. | Producer feedback, reject audit; retention đúng quy định. |
| **QUARANTINE** | Không. | Cần giữ có kiểm soát để xác minh/sửa. | Case/owner/SLA, correction hoặc recheck. |
| **PENDING** | Không ở bản chốt. | Thiếu điều kiện tạm thời: parent đến muộn, window chưa đóng. | Chờ watermark/deadline hoặc stateful join. |
| **CHECK_ERROR** | Không ở usage cần rule đó. | Validator/dependency không chạy xong; chưa kết luận đúng/sai dữ liệu. | Technical hold và retry có giới hạn. |
| **UNKNOWN / UNVERIFIABLE** | Không nếu mandatory check yêu cầu xác minh. | Thiếu bằng chứng về kết quả rule. | Bổ sung evidence hoặc escalation. |

**QUARANTINE là một hành động/routing decision**; còn `PENDING` và `CHECK_ERROR` là **nguyên nhân/trạng thái đo**. Một case có thể được lưu ở quarantine store với `handling_action=QUARANTINE` và `evaluation_state=CHECK_ERROR` mà không nói sự kiện “bị xác nhận sai”.

### 1.2. DLQ và quarantine không phải lúc nào là cùng một thứ

| Cơ chế | Mục tiêu chính | Ví dụ | Điều kiện phục hồi |
| --- | --- | --- | --- |
| **Dead-letter queue (DLQ) kỹ thuật** | Tách message consumer không xử lý được sau lỗi/retry. | Deserialize thất bại, format encoder không tương thích, poison payload. | Sửa connector/schema/parser rồi replay. |
| **Business quarantine stream** | Giữ event có rủi ro chất lượng/ngữ nghĩa. | Amount không khớp ledger, event duplicate nghi ngờ. | Nguồn đối soát/correction/revalidation. |
| **Technical hold/retry topic** | Chờ dependency hoặc pipeline khôi phục, không xác nhận dữ liệu sai. | Registry lookup timeout, database unavailable. | Retry cùng input/context hoặc checker mới. |
| **Reject/audit stream** | Phản hồi lỗi đã xác nhận và không cho sử dụng. | Contract currency sai chắc chắn, key không hợp lệ. | Producer sửa và gửi revision đúng hợp đồng. |
| **Security suppression flow** | Thi hành quyền xóa/hạn chế xử lý, tránh replay phục hồi dữ liệu cấm. | Consent revoked, erasure approved. | Theo governance, không “thả” như lỗi data quality thường. |

Hệ thống có thể triển khai DLQ và business quarantine cùng một hạ tầng, nhưng **contract, quyền truy cập, SLA, vòng đời và nguyên nhân không được gộp mù quáng**.

### 1.3. Không dùng exception class làm quyết định cuối

`NumberFormatException` có thể phát sinh do:

- Payload thực sự chứa ký tự không hợp lệ so với source contract.
- Mã parser sai khi xử lý dấu thập phân hợp lệ của source mới.
- Schema migration chưa triển khai kịp.
- Một phần message bị cắt do lỗi transport.

Việc bắt exception và gắn ngay `REJECT_BAD_DATA` mà không có raw reference và schema/version context có thể tạo false reject. Tương tự, một rule `country_code` trả timeout không chứng minh `country_code` sai.

## 2. Định danh trước khi quyết định đường đi

### 2.1. Phân biệt nhiều grain

| Khóa/ngữ cảnh | Ví dụ | Vai trò |
| --- | --- | --- |
| **Broker coordinates** | `cluster/topic/partition/offset`. | Tìm một **physical log record** trong một cụm cụ thể. |
| **Transport receipt ID** | `rcpt-5839`. | Audit từng lần hệ thống nhận lại. |
| **Source event key** | `(tenant,source,event_id,revision)`. | Nhận diện một logical event version qua retry. |
| **Business entity key** | `customer-123`, `order-456`. | Tra cứu thực thể và phiên bản hiện hành. |
| **Business operation key** | `capture-payment-789`. | Ngăn side effect tài chính lặp. |
| **Rule evaluation key** | `(event version,policy version,source snapshot,run)`. | Tái lập các kết quả kiểm tra. |
| **Quarantine case key** | `(tenant,source,event key/revision,policy)`. | Không sinh vô hạn case khi redelivery. |
| **Quarantine attempt/receipt key** | `consumer/cluster/topic/partition/offset` hoặc receipt ID ổn định. | Phân biệt các lần nhận vật lý. |

**Offset không phải business event ID.** Event có thể xuất hiện ở offset khác sau replay qua topic mới, cross-region transfer hoặc producer retry. Một business operation có thể có nhiều events (`AUTHORIZED`, `CAPTURED`, `REFUNDED`). Không dùng offset hay `order_id` làm khóa thay thế vô điều kiện.

### 2.2. Khóa broker chỉ có nghĩa trong namespace và epoch phù hợp

Để nhận diện physical record, tối thiểu cần:

~~~text
cluster_id
topic_namespace / topic_name
partition_id
offset
source_log_generation_or_snapshot (nếu có)
~~~

Một offset `1001` ở hai topics khác nhau **không phải cùng message**. Nếu dữ liệu được re-created/re-partitioned, offset có thể đổi trong khi logical event vẫn giữ nguyên. Đối với retention/compaction, offset cũ còn là **bằng chứng vị trí lịch sử**, không phải bảo đảm message còn đọc được; cần raw archive có quyền và retention thích hợp.

### 2.3. Một trường key rỗng không được gán chung “UNKNOWN”

Nếu payload lỗi parse chưa thể lấy `source_event_id`, không thể gộp toàn bộ message ấy vào một logical key `UNKNOWN`. Dùng một **stable physical receipt reference** và xử lý `INVALID_IDENTITY/UNPARSEABLE` riêng; có thể giữ raw bytes an toàn với checksum, nguồn, offset để điều tra.

Nếu event ID bị thiếu do producer contract lỗi, policy có thể REJECT ngay; nếu chưa thể parse vì schema registry outage, **không xác nhận đó là lỗi nghiệp vụ**, cần technical hold.

## 3. Phân loại lỗi theo bằng chứng và mức tác động

### 3.1. Bảng quyết định điển hình

| Quan sát | Evidence state | Action ban đầu | Lý do |
| --- | --- | --- | --- |
| `currency="??"` với enum contract v4 và schema registry hoạt động. | `CONFIRMED_FAIL`. | REJECT hoặc QUARANTINE theo policy. | Vi phạm domain được xác minh. |
| `customer_id` chưa thấy parent; parent stream chưa qua watermark. | `PENDING_DEPENDENCY`. | PENDING/holding state. | Referential integrity chưa thể kết luận cuối. |
| Parent vẫn không đến sau deadline và nguồn đã complete. | `CONFIRMED_ORPHAN` nếu semantics/source đầy đủ. | QUARANTINE/REJECT theo severity. | Có đủ căn cứ thiếu parent. |
| Ledger lookup timeout, amount chưa đối chiếu được. | `CHECK_ERROR`. | Technical hold/quarantine. | Không có kết luận accuracy. |
| Broker message không deserializable, raw bytes còn. | `UNPARSEABLE`. | Technical DLQ/quarantine tùy contract. | Cần sửa parser/schema; chưa có logical ID đáng tin. |
| Same event ID/revision, fingerprint khác. | `CONFIRMED_KEY_CONFLICT`. | QUARANTINE_CONFLICT. | Không lặng lẽ “first wins”. |
| Exact retry cùng fingerprint. | `CONFIRMED_REDELIVERY`. | Trả outcome cũ, không tạo case mới. | Đây là lặp vận chuyển. |
| Một double-charge đã xác minh. | `CONFIRMED_CRITICAL`. | Chặn side effect + incident, quarantine/evidence. | Rủi ro cao dù chỉ một case. |
| Sự kiện đến sau event-time window nhưng trong grace period. | `LATE_BUT_ALLOWED`. | Xử lý theo window policy. | Chưa chắc invalid. |
| Sự kiện tới sau final watermark, làm thay báo cáo đã chốt. | `LATE_CORRECTION`. | Reconciliation/restatement route. | Không sửa SLA cũ trong im lặng. |
| Erasure/suppression được phê duyệt. | `USAGE_FORBIDDEN`. | SUPPRESSED. | Không phát hành/khôi phục từ quarantine. |

Không áp cùng một action cho mọi event: nghiệp vụ báo cáo thử nghiệm có thể cho WARN với mã vùng chưa cập nhật, trong khi payment capture bắt buộc đúng tiền tệ và nguồn đối soát trước side effect.

### 3.2. Sáu chiều chất lượng trong sự kiện streaming

| Chiều `DATA_QUALITY` | Ví dụ streaming | Dạng bằng chứng |
| --- | --- | --- |
| **Đầy đủ** | Event thiếu `payment_id`; partition nguồn không có heartbeat/manifest. | Rule result và expected-source watermark/manifest. |
| **Hợp lệ** | Currency ngoài enum, timestamp parse không được. | Schema/contract version, field path, masked value context. |
| **Chính xác** | Amount không khớp ledger. | As-of snapshot, reference ID, tolerance, evidence reference. |
| **Nhất quán** | Payment trỏ customer không tồn tại tại valid time. | Parent source version, join key, watermark/deadline. |
| **Duy nhất** | Cùng operation được xử lý hai lần, key-payload conflict. | Business operation ledger, event ID/revision, fingerprints. |
| **Kịp thời** | Event đến quá SLA hoặc sau window close. | Event time, ingest time, deadline, watermark, policy. |

**Quarantine không thay thế profiling.** Một luồng chỉ chứa lỗi đã phát hiện **không cho biết tỷ lệ thiếu nguồn** nếu một source biến mất hoàn toàn; phải có monitoring expected-source grid, checkpoint progress và manifest/heartbeat riêng.

### 3.3. Severity, confidence, recoverability không phải một trục

Ba thuộc tính độc lập:

1. **Severity/impact:** mức hậu quả nếu dữ liệu sai được dùng.
2. **Evidence confidence:** vi phạm đã xác nhận hay chỉ có tín hiệu/nghi ngờ; hệ thống kiểm tra có hoạt động không.
3. **Recoverability:** có thể tra nguồn, chờ parent, nhận correction, sửa parser, hay phải từ chối vĩnh viễn.

Một error `CRITICAL` nhưng `UNKNOWN` do checker outage **không được đếm là confirmed fraud**, nhưng cũng **không được publish** nếu rule mandatory. Một `LOW` lỗi đã xác nhận có thể cho WARN mà không cần cách ly, nếu contract cho phép.

## 4. Luồng cách ly phải giữ bản gốc nhưng không làm lộ payload

### 4.1. Kiến trúc tuyến xử lý

~~~mermaid
flowchart TD
    A[Producer / Source] --> B[Kafka input topic hoặc event bus]
    B --> C[Raw receipt + provenance có kiểm soát]
    C --> D[Parse và xác thực context/schema]
    D --> E[Mandatory + advisory DQ rules]
    E --> F{Evaluation đủ và policy action?}
    F -->|ACCEPT| G[Curated staging]
    F -->|WARN| H[Curated staging + warning ledger]
    F -->|REJECT| I[Reject audit + producer feedback]
    F -->|QUARANTINE| J[Durable quarantine event + evidence refs]
    F -->|PENDING/CHECK_ERROR| K[Hold/retry có hạn + lý do rõ]
    D -->|Malformed/unknown schema| L[Technical DLQ hoặc hold có raw ref]
    J --> M[Quarantine case store + owner/SLA]
    K --> M
    L --> M
    M --> N[Review, correction hoặc checker recovery]
    N --> O[Revalidate trên snapshot và policy mới]
    O --> P{Đủ rule, quyền và product gate?}
    P -->|Không| M
    P -->|Có| Q[Release idempotent + decision audit]
    G --> R[Product/batch/stream gate]
    H --> R
    R --> S{Publish permission?}
    S -->|Có| T[Downstream consumers]
    S -->|Không| U[Hold output version, incident/reconciliation]
    Q --> R
~~~

Một event được **ACK ở transport** chưa chắc đã `ACCEPT` về mặt dữ liệu; có thể nó đã được **ghi an toàn vào quarantine** và nguồn tiếp tục chạy. Nhưng nếu chưa ghi durable evidence/quarantine thành công, commit offset vội sẽ làm event **mất khỏi khả năng xử lý lại**.

### 4.2. Phạm vi “đã lưu bền vững”

Theo kiến trúc, cần biết thời điểm nào một event đã được bảo đảm có đường khôi phục:

- **Kafka read-process-write cùng transactional domain Kafka:** output quarantine record và consumer offset có thể được commit trong **cùng Kafka transaction** khi cấu hình/ứng dụng dùng giao thức giao dịch đúng; consumer cần cấu hình đọc `read_committed` cho kết quả transactional.
- **Database + Kafka là hai hệ thống:** không tự có atomic commit xuyên hệ thống. Dùng durable intake/inbox, transactional outbox hoặc mô hình retry/idempotency có kiểm toán.
- **Object store + broker:** cần durable raw refs, manifest/object version và điều kiện publish; không giả định ghi file và commit Kafka offset là nguyên tử.
- **External payment/email:** cần business operation idempotency và reconciliation riêng, không thể suy bảo đảm từ Kafka/DLQ.

**Không khẳng định “exactly once end-to-end”** chỉ vì có unique constraint hoặc producer Kafka transactional. Nói chính xác bảo đảm nằm ở **ranh giới nào**, và dữ liệu nào có thể redeliver.

## 5. Quarantine envelope: bằng chứng tối thiểu và đủ để giải thích

### 5.1. Những trường bắt buộc về nguồn và identity

Một envelope có cấu trúc nên có:

| Nhóm | Trường | Mục đích |
| --- | --- | --- |
| **Quarantine identity** | `quarantine_event_id`, `case_id`, `attempt_id`. | Phân biệt event quyết định, case và lần nhận. |
| **Tenant/source** | `tenant_id`, `source_system`, `source_contract_version`. | Phân quyền và scope business key. |
| **Broker provenance** | `cluster_id`, `topic_name`, `partition`, `offset`, `record_timestamp`. | Truy raw/message nếu còn retention. |
| **Logical identity** | `source_event_id`, `source_revision`, `entity_type`, `entity_ref`, `operation_ref`. | Dedupe/replay đúng grain. |
| **Original input** | `raw_object_ref`, `raw_sha256`, `raw_byte_length`. | Kiểm copy integrity, giữ payload trong kho phân quyền. |
| **Canonical payload** | `canonicalization_version`, `canonical_fingerprint`. | So same-key conflict theo business semantics. |
| **Execution context** | `ingest_run_id`, `evaluation_run_id`, `input_snapshot_id`, `event_time`, `ingested_at`. | Tái lập as-of, ordering/timeliness. |
| **Decision** | `handling_action`, `evaluation_state`, `decision_version`, `policy_version`. | Chỉ rõ event bị cách ly do đâu. |
| **Validation evidence** | `rule_id`, `rule_version`, `rule_outcome`, `severity`, `evidence_state`, `reason_code`, `field_path`. | Giải thích rule cụ thể, không chỉ exception text. |
| **Dependency evidence** | `reference_snapshot_id`, `dependency_state`, `watermark`, `deadline`. | Phân biệt late parent với orphan confirmed. |
| **Governance** | `classification`, `retention_policy_id`, `access_scope`, `owner_team`, `review_due_at`. | Quyền truy cập/retention/SLA. |
| **Lifecycle** | `case_state`, `retry_count`, `last_attempt_at`, `resolution_ref`, `release_ref`. | Theo dõi điều tra và sửa. |

Không phải field nào cũng có cho mọi record. Với raw message không parse được, `source_event_id` hoặc `event_time` có thể **không biết**. Envelope cần phân biệt `MISSING`, `UNPARSEABLE` và `NOT_APPLICABLE`; **không tự điền ID giả** khiến nhiều records bị nhận nhầm cùng một event.

### 5.2. Ví dụ envelope an toàn cho sự kiện vi phạm currency

~~~json
{
  "schemaVersion": "dq-quarantine-v1",
  "quarantineEventId": "qe-A-ORDER-E1001-r1-POL3",
  "caseId": "case-A-ORDER-E1001-r1",
  "attemptId": "receipt-A-input-p2-o501",
  "tenantId": "A",
  "sourceSystem": "PAYMENT_GATEWAY_A",
  "sourceContractVersion": "payment-v4",
  "sourceEventId": "E-1001",
  "sourceRevision": 1,
  "broker": {
    "clusterId": "cluster-primary",
    "topic": "payments.input.v1",
    "partition": 2,
    "offset": 501
  },
  "payload": {
    "rawObjectRef": "secure-ref:raw/payment/receipt-501",
    "rawSha256": "sha256:illustrative-digest",
    "canonicalizationVersion": "payment-canon-v3",
    "canonicalFingerprint": "sha256:illustrative-canonical"
  },
  "context": {
    "ingestRunId": "ingest-20261210-a",
    "evaluationRunId": "evaluation-20261210-a",
    "sourceSnapshotId": "source-snap-20261210",
    "rulePolicyVersion": "DQ-PAY-v3",
    "eventTime": "2026-12-10T01:00:00Z",
    "observedAt": "2026-12-10T01:00:03Z"
  },
  "evaluation": {
    "handlingAction": "QUARANTINE",
    "evaluationState": "COMPLETE",
    "decisionReason": "REQUIRED_DOMAIN_VIOLATION",
    "findings": [
      {
        "ruleId": "PAYMENT_CURRENCY_DOMAIN",
        "ruleVersion": "4",
        "outcome": "FAIL",
        "evidenceState": "CONFIRMED",
        "severity": "HIGH",
        "reasonCode": "CURRENCY_NOT_ALLOWED",
        "fieldPath": "/currency",
        "evidenceRef": "secure-ref:evidence/pay-501-currency"
      }
    ]
  },
  "case": {
    "state": "OPEN",
    "ownerTeam": "payment-data-stewards",
    "retentionPolicyId": "PAYMENT-QUARANTINE-R1",
    "classification": "CONFIDENTIAL",
    "accessScope": "steward-payment-dq"
  }
}
~~~

**Đây là dữ liệu mẫu**, không phải hash thực tế, schema tổ chức hay quyền truy cập đã triển khai. Chỉ chứa **opaque references** tới payload/evidence; không đưa card number, IBAN, email, raw event content hay access tokens vào JSON này. Các trường thời gian ở UTC chỉ là ví dụ. Owner và retention phải theo policy thực tế, không lấy chuỗi minh họa làm SLA.

### 5.3. Reason codes phải ổn định, field values phải được kiểm soát

Nên phát hành:

~~~text
reason_code = CURRENCY_NOT_ALLOWED
field_path  = /currency
rule_id     = PAYMENT_CURRENCY_DOMAIN
rule_ver    = 4
evidence_ref = secure-ref:evidence/pay-501-currency
~~~

Không phát hành:

~~~text
error = "Card 4111... của khách user@example.com sai currency, raw API key ... "
~~~

Thông điệp exception thô thường chứa PII/secrets và thay đổi theo thư viện; không phù hợp làm **API/metric key**. Chỉ dùng để debug có kiểm soát với scrubbing và retention, không làm bằng chứng business độc lập.

### 5.4. Giữ nhiều findings, không chỉ lỗi đầu tiên

Một event có thể đồng thời:

~~~text
R1: currency FAIL CONFIRMED HIGH
R2: amount ledger CHECK_ERROR UNKNOWN CRITICAL (validator timeout)
R3: optional note FAIL CONFIRMED LOW
~~~

Quarantine case phải lưu **cả ba kết quả**, bao gồm rule chưa đo được. Nếu chỉ giữ `R1`, khi sửa currency hệ thống có thể release dù `R2` chưa từng được xác minh. Decision cuối cần thứ tự ưu tiên, nhưng **evidence không được bị cắt chỉ vì đã có một lỗi chặn**.

## 6. Thiết kế bằng chứng có thể kiểm toán và tái lập

### 6.1. Bốn lớp bằng chứng

| Lớp | Ví dụ | Dùng để chứng minh | Không đủ để chứng minh |
| --- | --- | --- | --- |
| **Provenance gốc** | Topic, partition, offset, producer, raw object version, source manifest. | Hệ thống đã nhìn thấy **physical message nào**. | Nội dung message là đúng nghiệp vụ. |
| **Integrity của payload** | Byte length, raw SHA-256, immutable object version. | Bản copy đang xem giống byte content đã lưu. | Logical event là duy nhất hoặc currency hợp lệ. |
| **Rule evidence** | Rule definition/version, field path, outcome, source snapshot, reason code. | **Vì sao** validator cho PASS/FAIL/UNKNOWN trên input đó. | Validator không có bug hoặc nguồn tham chiếu luôn đúng. |
| **Decision/audit** | Policy version, reason codes, approver, lifecycle transition. | **Ai/luật nào** cho quarantine/release ở thời điểm nào. | Downstream đã áp dụng side effect đúng một lần. |

Quy trình điều tra cần đọc các lớp cùng nhau, không chỉ một dòng `error_message`.

### 6.2. Raw hash khác canonical fingerprint

Hai messages JSON có nội dung nghiệp vụ giống nhau nhưng thứ tự thuộc tính khác:

~~~json
{"amount_minor":500000,"currency":"VND"}
~~~

~~~json
{"currency":"VND","amount_minor":500000}
~~~

Có thể có **raw SHA-256 khác**, nhưng **canonical business fingerprint giống** nếu canonicalization version quy định so semantic fields giống nhau. Ngược lại, amount 500.000 VND và 500.000 USD không được coi giống nhau chỉ vì số bằng.

Lưu **cả hai** khi có thể:

~~~text
raw_sha256             = digest trên byte gốc trong raw archive
raw_byte_length        = độ dài byte
raw_archive_object_ver = immutable object version / ETag có contract
canonical_fingerprint  = digest theo business schema version
canonicalization_ver   = phiên bản quy tắc chuẩn hóa
~~~

Không dùng canonical hash làm **identity của business operation**: hai giao dịch độc lập có thể có payload giống nhau. Không dùng raw hash để so **business equivalence** khi encoding/schema khác nhau.

### 6.3. Khi không có raw payload đọc được

Consumer có thể lỗi ngay ở bước deserialization. Một quarantine receipt tối thiểu nên giữ:

~~~text
quarantine_event_id (deterministic physical identity)
cluster / topic / partition / offset
raw bytes reference (encrypted object store)
raw byte length / raw SHA-256
serialization format / schema ID (nếu lấy được an toàn)
deserializer version / error code
ingested_at / processor version
parse_status = UNPARSEABLE
logical_event_id = UNKNOWN_NOT_EXTRACTED
retention/access policy
~~~

`logical_event_id=UNKNOWN_NOT_EXTRACTED` là **trạng thái báo cáo**, không phải actual business key được dùng cho unique constraint. Không lấy chuỗi này để gộp mọi poison messages thành một case.

Nếu raw object store cũng đang outage, pipeline không được commit offset theo quy trình “đã chuyển vào quarantine” vì chưa có nơi giữ bằng chứng bền vững. Có thể dừng/retry trong giới hạn hoặc chặn partition; việc chuyển sang DLQ không có raw bytes cũng phải được policy cho phép, ghi rõ mất khả năng phục hồi và escalate.

### 6.4. Mã lỗi, field path và mô tả thân thiện

Một finding có thể là:

~~~text
rule_id        = PAYMENT_ALLOWED_CURRENCY
rule_version   = 4
outcome        = FAIL
evidence_state = CONFIRMED
severity       = HIGH
field_path     = /payment/currency
reason_code    = CURRENCY_OUTSIDE_ALLOWED_SET
detector       = currency-domain-validator/2.3
reference_id   = payment-domain-snapshot-20261210
~~~

Mô tả UI nên giải thích **tác động và bước xử lý**: “Mã tiền tệ chưa nằm trong tập hợp hợp lệ của contract payment-v4; cần producer sửa và gửi revision mới.” Không đưa raw value nhạy cảm trong message dùng chung; reviewer có quyền có thể mở evidence qua reference.

### 6.5. Các nguồn tham chiếu phải được phiên bản hóa

Một event có `customer_id=C-7` không tìm thấy parent ở 01:00 nhưng tìm thấy ở 01:05. Nếu reviewer chạy lại query current registry tại 01:06, người đó có thể không tái hiện được lỗi ban đầu. Phải giữ:

- `parent_snapshot_id` hoặc **as-of/valid-time** được dùng.
- `dependency_watermark`/readiness và grace policy.
- Lookup result state `NOT_FOUND`, `CHECK_ERROR`, `NOT_READY`.
- Rule và canonical mapping versions.
- Timezone/currency normalization semantics khi có liên quan.

**Revalidation** sau khi parent xuất hiện là **quyết định mới trên bằng chứng mới**, không phủ nhận rằng checker tại 01:00 chưa đủ thông tin.

### 6.6. Chain of custody và giới hạn retention

Trong dữ liệu nhạy cảm:

1. Ghi immutable raw/evidence objects ở kho được mã hóa, có access policy; tránh ghi payload vào topic error broadcast.
2. Ghi source references, digest, thời gian và service identity khi tiếp nhận.
3. Các thao tác review/correction/release tạo **audit event mới**, không sửa âm thầm historical finding.
4. Giới hạn retention theo luật và business policy; đừng giữ PII vô hạn để “giữ bằng chứng”.
5. Khi erasure/suppression có hiệu lực, áp vào raw, quarantine, snapshot/backups và downstream theo chính sách tương ứng; có thể cần giữ tombstone tối thiểu nhưng không tự khôi phục từ replay.

Một hash PII có entropy thấp (email, phone) **không tự vô danh**; có thể bị dò dictionary. Không đưa digest nhạy cảm vào logs mở rộng hoặc lấy hash làm lý do bỏ qua phân quyền.

## 7. Policy routing có thứ tự ưu tiên và reason codes đầy đủ

### 7.1. Rule result, evidence confidence và action khác nhau

Một result có các thuộc tính tối thiểu:

~~~text
rule_id / version / mandatory / applicable
evaluation_state: COMPLETE | PENDING | CHECK_ERROR
outcome: PASS | FAIL | NOT_APPLICABLE | UNKNOWN
evidence_state: CONFIRMED | SUSPECTED | UNVERIFIABLE
severity: INFO | LOW | MEDIUM | HIGH | CRITICAL
on_confirmed_fail: WARN | REJECT | QUARANTINE
hard_gate: true | false
reason_code / evidence_ref / observed_at / reference_snapshot
~~~

Rule `mandatory` nghĩa là phải **có kết quả kiểm tra đáng tin** trước release, không nhất thiết mọi FAIL đều được REJECT; tùy policy có thể WARN khi vi phạm nhẹ và intended usage cho phép. `NOT_APPLICABLE` chỉ được phép khi applicability rule có định nghĩa/được chứng minh.

### 7.2. Một thứ tự quyết định minh họa

1. **SUPPRESSION/SECURITY** có bằng chứng đã duyệt → không phát hành/quarantine thông thường nếu trái quyền; ưu tiên cao nhất.
2. **Confirmed critical violation** (đặc biệt side effect trùng, unauthorized disclosure) → chặn và incident. Nếu còn mandatory checker lỗi, ghi `BLOCKED_WITH_GAPS`, không làm mất confirmed finding.
3. **Mandatory CHECK_ERROR hoặc missing required result** → technical hold/quarantine, không kết luận data FAIL.
4. **Mandatory PENDING** → holding state với deadline/watermark; chưa kết luận cuối cùng.
5. **High-severity suspected fail hoặc confirmed fail cần điều tra** → QUARANTINE.
6. **Confirmed fail không cho sử dụng, không có đường sửa tại điểm ingest** → REJECT.
7. **Only soft violations được cho phép** → WARN và tiếp tục với metadata.
8. **Không có finding chặn và mọi mandatory rule hoàn tất** → ACCEPT, còn subject to product gate.

**Một action không che findings còn lại.** Nếu một record vừa có confirmed currency FAIL vừa có ledger CHECK_ERROR, case phải giữ cả hai. Không tự thả vì đã sửa currency.

### 7.3. Khi nào thực sự tạo quarantine event?

| Decision/evaluation state | Topic/stream xử lý ví dụ | Điều cần giữ |
| --- | --- | --- |
| `QUARANTINE + COMPLETE` | `dq.quarantine.business.v1`. | Findings xác nhận/nghi ngờ, raw refs, review owner. |
| `QUARANTINE + CHECK_ERROR` | `dq.quarantine.technical.v1` hoặc retry-hold. | Dependency outage, retry budget, không tăng confirmed invalid count. |
| `PENDING` | `dq.hold.pending.v1` hoặc state store có deadline. | Join key, watermark, expected dependency. |
| `REJECT` | `dq.reject.audit.v1`, phản hồi producer. | Lỗi đã xác nhận, contract, reason codes. |
| `UNPARSEABLE` | `dq.dlq.parse.v1` có durable raw reference. | Broker coordinates, raw digest/length, parser version. |
| `WARN` | Output chính + warning side ledger. | Usage restriction, rule refs, remediation owner. |
| `SUPPRESSED` | Privacy workflow riêng. | Quyền/retention, không lan payload. |

Tên topics chỉ là **minh họa kiến trúc**, không phải tài nguyên đã tạo. Chọn namespace, partition count, retention và ACL theo nhu cầu thực tế.

### 7.4. Không dùng “failure count” để quyết định tất cả

Một sự kiện có:

~~~text
3 LOW advisory failures (missing optional description)
1 CRITICAL side effect duplicate confirmed
aggregate pass ratio = 99.9%
~~~

Vẫn phải **BLOCK business effect**. Hard gate độc lập với số rule PASS hoặc điểm chất lượng. Ngược lại 100 events `CHECK_ERROR` do registry outage không chứng minh 100 events đã vi phạm dữ liệu; báo riêng **measurement reliability**.

## 8. Thời gian sự kiện, watermark và sự kiện đến muộn

### 8.1. Các đồng hồ khác nhau

| Timestamp | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `event_occurred_at` | Thời gian nghiệp vụ theo source. | Có thể parse sai zone hoặc clock skew. |
| `source_committed_at` | Thời gian source commit nếu được cung cấp. | Không mặc định đồng nhất event time. |
| `broker_record_timestamp` | Timestamp của record theo cấu hình broker/source. | Không phải lúc business event xảy ra. |
| `ingested_at` | Lần pipeline nhận/ghi raw. | Replay ngày mai không biến event thành mới. |
| `validated_at` | Kết quả rule được tạo. | Không tự là ready time nếu mandatory checks chưa xong. |
| `watermark_as_of` | Tiến độ event-time mà stream xử lý cho biết. | Watermark là **ước lượng/contract tiến độ**, không chứng minh nguồn đã đủ tuyệt đối. |
| `decision_at` | Lúc policy engine ra action. | Giữ để audit/reprocess. |
| `ready_at` | Lúc event đủ điều kiện sử dụng. | Timeliness của data product. |

### 8.2. Parent đến muộn: không đẩy vào quarantine vĩnh viễn ngay

Ví dụ:

~~~text
01:00:05  Payment E-1002 đến, customer C-7 chưa thấy.
01:00:07  Customer stream watermark chưa qua business event time.
01:00:08  Rule referential integrity = PENDING_DEPENDENCY.
01:01:12  Customer C-7 đến trong allowed grace period.
01:01:15  Recheck FK = PASS; payment có thể đi tiếp sau các rule khác.
~~~

Nếu ngay 01:00:08 tạo `CONFIRMED_ORPHAN`, pipeline sẽ gây false reject. Nên dùng **bounded pending state**/stateful join với watermark + grace period, ghi context và retry budget. Chỉ khi rule về completeness nguồn/time đủ chắc chắn, kết luận orphan theo contract; nếu nguồn chưa xác nhận complete thì có thể vẫn **UNKNOWN/PENDING_SLA_BREACH**, không giả định dữ liệu sai vĩnh viễn.

### 8.3. Watermark không phải bảo đảm mọi event đã đến

Một watermark `T=01:00` có thể hỗ trợ đóng window theo semantics engine, nhưng không tự cung cấp **expected logical IDs**. Nguồn im lặng hoàn toàn có thể không đẩy watermark hoặc broker vẫn còn lag. Với critical data product, kiểm thêm **expected source manifest/heartbeat, offset coverage và count controls** trước khi công bố “đủ”.

### 8.4. Late events sau deadline

Khi sự kiện đến sau final window close:

- Có thể nhận vào **late-event reconciliation stream** và tạo snapshot/restatement mới.
- Không âm thầm **cộng vào kết quả đã phát hành** nếu không có versioned correction protocol.
- Giữ event time và ingest time riêng.
- Không sửa lịch sử `ON_TIME` nếu record thực tế chỉ ready sau deadline.
- Không để late event bị parser cho `REJECT` chỉ vì trễ, trừ khi source contract thật sự quy định trễ là vi phạm bị từ chối.

Một event **đúng về validity và accuracy** nhưng đến muộn là lỗi/tín hiệu ở chiều **kịp thời**, không nhất thiết sai giá trị.

## 9. Commit offset, redelivery và tính lũy đẳng

### 9.1. Quy tắc an toàn trước commit offset

Với một consumer lấy event từ stream:

~~~text
read physical message
  -> identify and store sufficient provenance/raw safely
  -> evaluate policy or durable technical hold
  -> persist ACCEPT/WARN/REJECT/QUARANTINE decision/outbox
  -> only after corresponding durable processing boundary:
       mark consumed/commit offset under chosen reliability protocol
~~~

Nếu commit offset trước khi event lỗi được gửi bền vững tới luồng cách ly, process crash có thể làm **mất event**. Nếu đã gửi quarantine xong nhưng chưa commit offset, broker có thể redeliver; cần **idempotent quarantine event ID/case key**.

### 9.2. Chọn stable key cho case và attempt

~~~text
logical_case_key =
  tenant_id + source_system + source_event_id
  + source_revision + quarantine_policy_scope

physical_attempt_key =
  cluster_id + topic + partition + offset
  + receipt_generation_if_needed

decision_key =
  logical_event_identity + source_snapshot_id
  + rule_policy_version + evaluation_generation
~~~

Nếu chưa có logical ID vì parse fail, dùng **stable physical record identity** cho technical DLQ, không gộp các poison messages lại. Nếu cùng logical event được replay ở topic mới, dùng **business identity** để liên kết case cũ nếu contract bảo đảm stable keys; không tạo một case mới chỉ vì broker offset đổi.

### 9.3. Một consumer có thể redeliver sau khi đã gửi quarantine

~~~text
T0: read Kafka p2/offset501
T1: publish quarantine event QE-1001 successful
T2: consumer crashes before committing offset 502
T3: consumer restarts and re-reads p2/offset501
T4: attempts to publish QE-1001 again
~~~

Kết quả có thể:

- Broker/topic có **hai physical deliveries** của cùng quarantine event nếu protocol không có Kafka transaction.
- Case store vẫn chỉ có **một logical case** khi dùng unique key.
- Attempt ledger có thể ghi redelivery riêng theo physical processing attempt, nhưng **không cộng thêm business invalid records**.
- Reviewer nhận một case cùng event version, không hai yêu cầu giải quyết giống nhau.

### 9.4. Đừng nhầm idempotent producer với idempotent business

Kafka idempotent producer giúp hạn chế duplicate records trong **một phạm vi producer/broker session/sequence nhất định**. Nó không tự chặn việc ứng dụng **tạo một record mới với ID mới** cho cùng business event ở lần retry khác; không bảo đảm khi dùng external database/payment service.

Một Kafka transaction read-process-write có thể atomically commit **Kafka output records và input offsets** trong phạm vi giao dịch Kafka nếu dùng đúng transactional protocol, nhưng vẫn cần business keys, conflict detection và external side-effect idempotency.

### 9.5. Poison message không được retry vô hạn

Một payload bị lỗi schema chắc chắn không thành hợp lệ sau 1.000 lần thử. Nếu cứ `NACK`, broker có thể liên tục giao lại khiến partition bị tắc. Thiết kế:

1. Phân loại **permanent parse/contract failure** khác **transient checker outage**.
2. Dùng bounded retry/backoff cho lỗi tạm thời.
3. Sau giới hạn retry, chuyển durable technical DLQ/quarantine **có đủ raw reference** hoặc phát incident theo policy; không đẩy payload bí mật sang logs.
4. ACK/commit nguồn chỉ **sau khi** state bền vững đáp ứng reliability contract.
5. Gắn owner/retry budget/next attempt; không tự reset số lần retry mỗi khi worker khởi động lại.

### 9.6. Có thể cần dừng một partition, không phải cả stream

Một message không có event ID trên partition 4 có thể cần cách ly riêng trong khi partition 5 vẫn xử lý. Nhưng nếu **required key mapping/authorization checker** bị outage ở toàn bộ tenant, tiếp tục một số messages có thể vi phạm contract; policy có thể **pause source/tenant**. Việc dừng ở scope nào phải dựa trên ảnh hưởng nghiệp vụ và khả năng cô lập, không có một default cho mọi stream.

## 10. PostgreSQL: lưu raw receipt, quarantine case và evidence

Ví dụ dưới đây dùng PostgreSQL 14+ và dữ liệu minh họa. Các bảng được viết cho mục đích **hiểu mô hình kiểm soát**; trong production phải bổ sung phân vùng, giới hạn retention, foreign keys sâu hơn, mã hóa, ACL, schema migration và verification source snapshots. Không dùng SQL demo để gửi payment thật.

### 10.1. Sổ ghi physical receipts

~~~sql
CREATE TABLE dq_stream_receipts (
    cluster_id TEXT NOT NULL,
    topic_generation TEXT NOT NULL,
    topic_name TEXT NOT NULL,
    partition_id INTEGER NOT NULL CHECK (partition_id >= 0),
    record_offset BIGINT NOT NULL CHECK (record_offset >= 0),
    tenant_id TEXT,
    source_system TEXT,
    source_event_id TEXT,
    source_revision BIGINT CHECK (
        source_revision IS NULL OR source_revision >= 1
    ),
    identity_state TEXT NOT NULL CHECK (
        identity_state IN (
            'PARSED', 'INVALID', 'UNPARSEABLE',
            'UNVERIFIED'
        )
    ),
    raw_object_ref TEXT NOT NULL,
    raw_sha256 TEXT NOT NULL,
    raw_byte_length BIGINT NOT NULL CHECK (
        raw_byte_length >= 0
    ),
    canonicalization_version TEXT,
    canonical_fingerprint TEXT,
    first_received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    ),
    CHECK (
        identity_state <> 'PARSED'
        OR (
            tenant_id IS NOT NULL
            AND source_system IS NOT NULL
            AND source_event_id IS NOT NULL
            AND source_revision IS NOT NULL
        )
    )
);
~~~

**Ý nghĩa:**

- Khóa chính là một **physical broker record** trong một topic generation xác định, **không phải logical event**. Một redelivery của cùng offset chỉ có một row ở sổ vật lý nhưng có thể có nhiều **processing attempts**.
- `topic_generation` được đưa vào để phân biệt lịch sử khi topic bị xóa/tạo lại hoặc dữ liệu được restore theo generation mới. Ứng dụng phải xác định generation từ hạ tầng tin cậy, không tự lấy timestamp tùy ý.
- `identity_state='UNPARSEABLE'` cho phép thiếu source event ID mà vẫn ghi evidence. Không tự điền một literal `UNKNOWN` làm event ID.
- `raw_object_ref` phải là opaque reference tới kho phân quyền; `raw_sha256` và `raw_byte_length` kiểm integrity, không chứng minh semantic validity.
- Với `identity_state='UNVERIFIED'`, tenant/source lấy từ headers chưa tin cậy cần được đánh dấu provenance rõ; không tự dùng chúng để phân quyền cross-tenant.

### 10.2. Quarantine case với hai loại uniqueness khác nhau

~~~sql
CREATE TABLE dq_quarantine_cases (
    case_id TEXT PRIMARY KEY,
    tenant_id TEXT,
    source_system TEXT,
    source_event_id TEXT,
    source_revision BIGINT,
    physical_origin_ref TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    handling_action TEXT NOT NULL CHECK (
        handling_action IN ('QUARANTINE', 'HOLD')
    ),
    evaluation_state TEXT NOT NULL CHECK (
        evaluation_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR'
        )
    ),
    case_state TEXT NOT NULL CHECK (
        case_state IN (
            'OPEN', 'WAITING_FOR_SOURCE',
            'RETRY_PENDING', 'UNDER_REVIEW',
            'CORRECTION_PROPOSED', 'REVALIDATING',
            'RELEASED', 'REJECTED_AFTER_REVIEW',
            'ERASED_BY_POLICY'
        )
    ),
    highest_severity TEXT NOT NULL CHECK (
        highest_severity IN (
            'INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
        )
    ),
    decision_reason_code TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    access_scope TEXT NOT NULL,
    retention_policy_id TEXT NOT NULL,
    first_detected_at TIMESTAMPTZ NOT NULL,
    last_updated_at TIMESTAMPTZ NOT NULL,
    review_due_at TIMESTAMPTZ,
    resolution_ref TEXT,
    released_by TEXT,
    released_at TIMESTAMPTZ,
    CHECK (
        (source_event_id IS NULL AND source_revision IS NULL)
        OR (
            source_event_id IS NOT NULL
            AND source_revision IS NOT NULL
            AND source_revision >= 1
            AND tenant_id IS NOT NULL
            AND source_system IS NOT NULL
        )
    )
);

-- Có logical identity đáng tin: một case cho cùng
-- tenant/source/event/revision/policy.
CREATE UNIQUE INDEX uq_quarantine_logical_case
ON dq_quarantine_cases (
    tenant_id, source_system,
    source_event_id, source_revision, policy_version
)
WHERE source_event_id IS NOT NULL;

-- Nếu không parse được logical ID, physical_origin_ref
-- phải là stable physical origin identity do tầng ingest tạo.
CREATE UNIQUE INDEX uq_quarantine_physical_case
ON dq_quarantine_cases (
    physical_origin_ref, policy_version
)
WHERE source_event_id IS NULL;
~~~

**Tách hai trường hợp**:

- Event parsed có `(tenant,source,event_id,revision)` tin cậy → giữ cùng case qua broker retries/cross-topic replay.
- Event unparseable → dùng **physical origin identity** ổn định; không ép hai payload chưa parse cùng một logical ID.

Một policy version mới có thể tạo **decision/case version mới**, nhưng phải liên kết lịch sử case cũ qua event/lineage, tránh để reviewer tưởng là sự kiện nghiệp vụ hoàn toàn mới. `case_state='RELEASED'` không cho phép bypass mandatory revalidation.

### 10.3. Lưu lần xử lý và liên kết receipt-case

~~~sql
CREATE TABLE dq_stream_processing_attempts (
    attempt_id TEXT PRIMARY KEY,
    cluster_id TEXT NOT NULL,
    topic_generation TEXT NOT NULL,
    topic_name TEXT NOT NULL,
    partition_id INTEGER NOT NULL,
    record_offset BIGINT NOT NULL,
    processor_instance TEXT NOT NULL,
    attempt_reason TEXT NOT NULL,
    attempt_started_at TIMESTAMPTZ NOT NULL,
    attempt_finished_at TIMESTAMPTZ,
    attempt_result TEXT,
    FOREIGN KEY (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    )
    REFERENCES dq_stream_receipts (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    )
);

CREATE TABLE dq_quarantine_case_receipts (
    case_id TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    cluster_id TEXT NOT NULL,
    topic_generation TEXT NOT NULL,
    topic_name TEXT NOT NULL,
    partition_id INTEGER NOT NULL,
    record_offset BIGINT NOT NULL,
    linked_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        case_id, cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    ),
    FOREIGN KEY (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    )
    REFERENCES dq_stream_receipts (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    )
);
~~~

Ví dụ một event được xử lý ba lần do consumer crash:

~~~text
physical broker record: input/p2/offset501 -> 1 receipt row
processing attempts:       a1, a2, a3   -> 3 attempt rows
quarantine case:           E-1001/rev1   -> 1 case row
case-to-receipt link:      offset501     -> 1 link
~~~

Nếu producer thực sự gửi lại event ở offset502 với cùng logical ID/revision, có **hai physical receipts** nhưng **vẫn một logical case**. Phân tách các bảng giúp dashboard không gọi “ba dữ liệu lỗi” khi đó chỉ là ba lần xử lý cùng một event.

### 10.4. Evidence/validator findings theo lần đánh giá

~~~sql
CREATE TABLE dq_quarantine_evaluations (
    evaluation_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    policy_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    validator_build TEXT NOT NULL,
    evaluation_state TEXT NOT NULL CHECK (
        evaluation_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR'
        )
    ),
    evaluated_at TIMESTAMPTZ NOT NULL,
    evidence_manifest_ref TEXT NOT NULL
);

CREATE TABLE dq_quarantine_rule_findings (
    evaluation_id TEXT NOT NULL
        REFERENCES dq_quarantine_evaluations(evaluation_id),
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    mandatory BOOLEAN NOT NULL,
    check_state TEXT NOT NULL CHECK (
        check_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR'
        )
    ),
    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'PASS', 'FAIL', 'UNKNOWN', 'NOT_APPLICABLE'
        )
    ),
    evidence_state TEXT NOT NULL CHECK (
        evidence_state IN (
            'CONFIRMED', 'SUSPECTED', 'UNVERIFIABLE'
        )
    ),
    severity TEXT NOT NULL CHECK (
        severity IN (
            'INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
        )
    ),
    reason_code TEXT,
    field_path TEXT,
    evidence_ref TEXT,
    PRIMARY KEY (evaluation_id, rule_id),
    CHECK (
        (
            check_state = 'COMPLETE'
            AND outcome IN (
                'PASS', 'FAIL', 'NOT_APPLICABLE'
            )
        )
        OR (
            check_state <> 'COMPLETE'
            AND outcome = 'UNKNOWN'
        )
    )
);
~~~

**Bảo toàn tất cả mandatory checks:** chỉ lưu danh sách FAIL **không đủ** để biết rule đã chạy chưa. Một evaluation hoàn chỉnh cần kiểm đối chiếu với **rule registry kỳ vọng** cho asset/policy, gồm cả các rule PASS hoặc NOT_APPLICABLE hợp lệ. Nếu rule quan trọng **không có dòng kết quả**, phải coi là `MISSING_RESULT/CHECK_ERROR` chứ không suy ACCEPT.

**Không ghi đè một evaluation cũ** bằng kết quả rerun. Tạo `evaluation_id`/snapshot/version mới, giữ decision lịch sử để biết chính xác vì sao event đã được cách ly và khi nào nó được release.

### 10.5. Outbox dành riêng cho routing events

~~~sql
CREATE TABLE dq_quarantine_event_outbox (
    outbox_event_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    evaluation_id TEXT NOT NULL
        REFERENCES dq_quarantine_evaluations(evaluation_id),
    destination_topic TEXT NOT NULL,
    routing_event_type TEXT NOT NULL CHECK (
        routing_event_type IN (
            'CASE_OPENED', 'CASE_EVIDENCE_ADDED',
            'CASE_REVALIDATION_REQUESTED',
            'CASE_RELEASED', 'CASE_REJECTED',
            'CASE_ESCALATED'
        )
    ),
    envelope_object_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (
        case_id, evaluation_id, routing_event_type
    )
);
~~~

Một `outbox_event_id` phải **ổn định với logical routing event**. Đối với một evaluation/case, retry DB transaction không tạo ID khác. Khi publisher gửi thành công nhưng chưa đánh dấu `published_at`, nó có thể gửi lại Kafka record; **consumer downstream cần idempotent inbox/case key**. Outbox không tự bảo đảm exactly-once đối với một external API.

### 10.6. Audit vòng đời case, không sửa lịch sử bằng UPDATE đơn độc

~~~sql
CREATE TABLE dq_quarantine_case_audit (
    audit_event_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    previous_state TEXT,
    next_state TEXT NOT NULL,
    event_reason_code TEXT NOT NULL,
    actor_type TEXT NOT NULL,
    actor_ref TEXT NOT NULL,
    evidence_ref TEXT,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

`dq_quarantine_cases.case_state` lưu trạng thái hiện hành; `dq_quarantine_case_audit` lưu **các chuyển trạng thái** theo `audit_event_id` để truy lịch sử. Trong sản xuất cần transaction atomic giữa state và audit/outbox, kèm valid transition constraints/ownership. Không cho một consumer tự `UPDATE ... SET case_state='RELEASED'` khi chưa revalidate, phê duyệt hoặc kiểm quyền.

## 11. PostgreSQL: nạp receipt và mở case không nhân bản

### 11.1. Raw receipt insert idempotent theo tọa độ broker

~~~sql
BEGIN;

INSERT INTO dq_stream_receipts (
    cluster_id, topic_generation, topic_name,
    partition_id, record_offset,
    tenant_id, source_system,
    source_event_id, source_revision, identity_state,
    raw_object_ref, raw_sha256, raw_byte_length,
    canonicalization_version, canonical_fingerprint,
    first_received_at
)
VALUES (
    'cluster-primary', 'generation-1', 'payments.input.v1',
    2, 501,
    'A', 'PAYMENT_GATEWAY_A', 'E-1001', 1, 'PARSED',
    'secure-ref:raw/payment/receipt-501',
    'sha256:illustrative-raw-digest', 512,
    'payment-canon-v3',
    'sha256:illustrative-canonical-digest',
    CURRENT_TIMESTAMP
)
ON CONFLICT (
    cluster_id, topic_generation,
    topic_name, partition_id, record_offset
) DO NOTHING;

-- Khi INSERT là 0 row: vẫn phải đọc lại bên dưới
-- và so raw_sha256/identity/snapshot với input hiện tại.
SELECT
    tenant_id, source_system, source_event_id,
    source_revision, identity_state,
    raw_sha256, raw_byte_length,
    canonicalization_version, canonical_fingerprint
FROM dq_stream_receipts
WHERE cluster_id = 'cluster-primary'
  AND topic_generation = 'generation-1'
  AND topic_name = 'payments.input.v1'
  AND partition_id = 2 AND record_offset = 501
FOR UPDATE;

COMMIT;
~~~

**Không coi `ON CONFLICT DO NOTHING` là bằng chứng dữ liệu giống nhau.** Nếu cùng tọa độ broker mà raw hash khác, có thể topic generation sai, archive bị thay, corruption hoặc bug identity. Phải **CONFLICT/INCIDENT**, không tiếp tục publish.

Các chuỗi `sha256:illustrative-*` là **placeholder**, không phải digest đã được tính. Trong ứng dụng, fingerprint phải được tính thật từ raw bytes/canonical fields theo version.

### 11.2. Tạo case có khóa ổn định

Ở tầng ứng dụng, tạo `case_id` từ **stable namespace và event/revision/policy**, ví dụ dùng canonical length-prefix encoding + digest có domain separation; không nối chuỗi tự do có thể va chạm khi field chứa separator. Với event unparseable, dùng stable physical origin identity.

~~~sql
BEGIN;

INSERT INTO dq_quarantine_cases (
    case_id, tenant_id, source_system,
    source_event_id, source_revision,
    physical_origin_ref, policy_version,
    handling_action, evaluation_state, case_state,
    highest_severity, decision_reason_code,
    owner_team, access_scope, retention_policy_id,
    first_detected_at, last_updated_at, review_due_at
)
VALUES (
    'case-A-E1001-r1-POL3',
    'A', 'PAYMENT_GATEWAY_A',
    'E-1001', 1,
    'broker:cluster-primary/g1/payments.input.v1/p2/o501',
    'DQ-PAY-v3',
    'QUARANTINE', 'COMPLETE', 'OPEN',
    'HIGH', 'REQUIRED_DOMAIN_VIOLATION',
    'payment-data-stewards', 'payment-dq-reviewers',
    'PAYMENT-QUARANTINE-R1',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP + INTERVAL '1 day'
)
ON CONFLICT DO NOTHING;

SELECT
    case_id, tenant_id, source_system,
    source_event_id, source_revision,
    policy_version, handling_action,
    evaluation_state, case_state
FROM dq_quarantine_cases
WHERE case_id = 'case-A-E1001-r1-POL3'
FOR UPDATE;

-- BẮT BUỘC so case key/policy/identity theo input.
-- Nếu key khác context -> rollback/escalate, không ghi
-- evidence vào một case sai tenant/source.

INSERT INTO dq_quarantine_case_receipts (
    case_id, cluster_id, topic_generation,
    topic_name, partition_id, record_offset, linked_at
)
VALUES (
    'case-A-E1001-r1-POL3',
    'cluster-primary', 'generation-1',
    'payments.input.v1', 2, 501, CURRENT_TIMESTAMP
)
ON CONFLICT DO NOTHING;

COMMIT;
~~~

**Điều kiện bắt buộc ngoài câu SQL:**

1. Case và raw receipt chỉ được nối khi **tenant/source/identity thực sự khớp**. DDL minh họa không tự kiểm cross-table consistency; tầng transaction phải kiểm, hoặc bổ sung các foreign keys/ràng buộc.
2. Nếu unique logical index đã có cùng event/policy nhưng `case_id` khác, `ON CONFLICT DO NOTHING` không được dùng để “âm thầm bỏ” case; phải đọc bằng logical key, đối chiếu và báo lỗi deterministic-ID nếu có.
3. `review_due_at + 1 day` là SLA minh họa, không mặc định cho mọi severity. Quarantine quá hạn phải escalate, **không tự release**.
4. Không ghi `case_state='OPEN'` lần nữa khi retry để làm mất `UNDER_REVIEW` hoặc `REVALIDATING` đang có; giữ state hiện hành.
5. Khi cùng logical identity ở broker offset502 nhưng khác fingerprint, vẫn **một case** với **case receipt thứ hai**, nhưng phải sinh finding `KEY_PAYLOAD_CONFLICT`, không chọn payload “mới nhất” tự động.

### 11.3. Lưu nhiều rule findings trong một evaluation

~~~sql
INSERT INTO dq_quarantine_evaluations (
    evaluation_id, case_id, policy_version,
    source_snapshot_id, validator_build,
    evaluation_state, evaluated_at,
    evidence_manifest_ref
)
VALUES (
    'eval-E1001-DQPAYv3-SNAP01',
    'case-A-E1001-r1-POL3',
    'DQ-PAY-v3', 'source-snap-20261210',
    'dq-validator/2.3', 'COMPLETE',
    CURRENT_TIMESTAMP,
    'secure-ref:evaluation-manifest/E1001-01'
)
ON CONFLICT (evaluation_id) DO NOTHING;

INSERT INTO dq_quarantine_rule_findings (
    evaluation_id, rule_id, rule_version, mandatory,
    check_state, outcome, evidence_state,
    severity, reason_code, field_path, evidence_ref
)
VALUES
(
    'eval-E1001-DQPAYv3-SNAP01',
    'PAYMENT_CURRENCY_DOMAIN', '4', TRUE,
    'COMPLETE', 'FAIL', 'CONFIRMED',
    'HIGH', 'CURRENCY_NOT_ALLOWED', '/currency',
    'secure-ref:evidence/pay-501-currency'
),
(
    'eval-E1001-DQPAYv3-SNAP01',
    'PAYMENT_OPERATION_ID_UNIQUE', '6', TRUE,
    'COMPLETE', 'PASS', 'CONFIRMED',
    'CRITICAL', NULL, NULL, NULL
)
ON CONFLICT (evaluation_id, rule_id) DO NOTHING;
~~~

**Khi conflict ở `evaluation_id` hay `(evaluation_id,rule_id)`, phải so full semantic fields/fingerprint**, không đơn giản bỏ qua. Nếu validator rerun trên input khác mà giữ evaluation ID cũ, đó là **INVALID_CONTEXT**; cần evaluation ID/snapshot version mới, không overwrite evidence cũ.

### 11.4. Outbox và commit offset: hai mô hình phải chọn minh bạch

**Mô hình A — Kafka transactional path:** ứng dụng dùng Kafka transaction để ghi quarantine topic và commit source offsets **trong cùng transaction Kafka**. Đây là giải pháp khi các tác động cần atomically commit **đều nằm trong Kafka domain**, nhưng Postgres audit/raw archive ở ngoài vẫn cần consistency/replay strategy.

**Mô hình B — Postgres durable intake + outbox:** lưu receipt, case, findings, routing outbox **trong cùng Postgres transaction**; chỉ commit source offset sau khi intake bền vững theo contract. Publisher gửi outbox sau, có thể redeliver; downstream dùng idempotency. Phải có reconciliation nếu Kafka offset đã commit mà transaction chưa durable (không nên xảy ra khi thiết kế đúng), hoặc transaction durable rồi offset chưa commit (redelivery được xử lý idempotently).

Ví dụ outbox insertion sau khi case/evaluation đã tồn tại và được kiểm:

~~~sql
INSERT INTO dq_quarantine_event_outbox (
    outbox_event_id, case_id, evaluation_id,
    destination_topic, routing_event_type,
    envelope_object_ref, created_at
)
VALUES (
    'qe-A-E1001-r1-DQPAYv3-eval01',
    'case-A-E1001-r1-POL3',
    'eval-E1001-DQPAYv3-SNAP01',
    'dq.quarantine.business.v1',
    'CASE_OPENED',
    'secure-ref:envelopes/qe-E1001-01',
    CURRENT_TIMESTAMP
)
ON CONFLICT (outbox_event_id) DO NOTHING;
~~~

**Không chạy câu INSERT outbox rời rạc như một cách bypass gate.** Production phải ghi cùng transaction với quyết định/case đã xác minh hoặc có idempotent reconciliation rõ ràng; không gửi tới topic sai ACL hoặc dùng envelope chứa raw PII.

## 12. PostgreSQL: không suy ACCEPT khi thiếu kết quả kiểm tra

### 12.1. Manifest các rule bắt buộc theo source/policy

~~~sql
CREATE TABLE dq_stream_rule_policy (
    policy_version TEXT NOT NULL,
    source_system TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    mandatory BOOLEAN NOT NULL,
    allow_not_applicable BOOLEAN NOT NULL DEFAULT FALSE,
    failure_action TEXT NOT NULL CHECK (
        failure_action IN (
            'WARN', 'REJECT', 'QUARANTINE'
        )
    ),
    hard_gate BOOLEAN NOT NULL DEFAULT FALSE,
    policy_owner TEXT NOT NULL,
    PRIMARY KEY (
        policy_version, source_system, rule_id
    )
);
~~~

Tập rule kỳ vọng phải được **phê duyệt và version hóa trước**. Một truy vấn chỉ bắt đầu từ bảng `dq_quarantine_rule_findings` sẽ bỏ sót rule chưa chạy, bởi không có row nghĩa là nó không xuất hiện trong báo cáo.

### 12.2. Tìm mandatory rules không có kết quả đáng tin

~~~sql
SELECT
    c.case_id,
    e.evaluation_id,
    p.rule_id,
    p.mandatory,
    p.allow_not_applicable,
    COALESCE(f.check_state, 'MISSING_RESULT')
        AS check_state,
    COALESCE(f.outcome, 'UNKNOWN') AS outcome,
    CASE
        WHEN f.rule_id IS NULL THEN 'MISSING_RESULT'
        WHEN f.check_state = 'CHECK_ERROR'
            THEN 'CHECK_ERROR'
        WHEN f.check_state = 'PENDING'
            THEN 'PENDING'
        WHEN f.outcome = 'NOT_APPLICABLE'
         AND NOT p.allow_not_applicable
            THEN 'INVALID_APPLICABILITY'
        ELSE 'COMPLETE'
    END AS validation_state
FROM dq_quarantine_cases AS c
JOIN dq_quarantine_evaluations AS e
  ON e.case_id = c.case_id
JOIN dq_stream_rule_policy AS p
  ON p.policy_version = e.policy_version
 AND p.source_system = c.source_system
 AND p.mandatory = TRUE
LEFT JOIN dq_quarantine_rule_findings AS f
  ON f.evaluation_id = e.evaluation_id
 AND f.rule_id = p.rule_id
WHERE e.evaluation_id = 'eval-E1001-DQPAYv3-SNAP01'
  AND (
      f.rule_id IS NULL
      OR f.check_state <> 'COMPLETE'
      OR (
          f.outcome = 'NOT_APPLICABLE'
          AND NOT p.allow_not_applicable
      )
  )
ORDER BY c.case_id, p.rule_id;
~~~

**Ý nghĩa:**

1. `MISSING_RESULT` khác `FAIL`: rule chưa chạy/chưa được lưu kết quả; không gọi dữ liệu sai đã xác nhận.
2. `CHECK_ERROR` khác `PENDING`: checker outage khác một phép kiểm đang chờ đủ dữ liệu.
3. `NOT_APPLICABLE` chỉ hợp lệ khi applicability rule có căn cứ; không để producer tùy ý đánh dấu N/A để né rule.
4. Query giả định policy registry đầy đủ. Nếu registry bỏ sót rule quan trọng, query không thể tự phát hiện: cần **policy approval/config validation** độc lập.
5. Nếu parse fail đến mức chưa xác định được `source_system` đáng tin, **không gắn policy tùy đoán**; giữ technical DLQ/hold và đối chiếu source metadata trước.

### 12.3. Đếm confirmed FAIL khác CHECK_ERROR

~~~sql
SELECT
    e.policy_version,
    f.rule_id,
    f.severity,
    f.check_state,
    f.outcome,
    f.evidence_state,
    COUNT(*) AS evaluation_rule_pairs
FROM dq_quarantine_evaluations AS e
JOIN dq_quarantine_rule_findings AS f
  ON f.evaluation_id = e.evaluation_id
WHERE e.evaluated_at >=
    TIMESTAMPTZ '2026-12-10 00:00:00+07'
  AND e.evaluated_at <
    TIMESTAMPTZ '2026-12-11 00:00:00+07'
GROUP BY e.policy_version, f.rule_id,
         f.severity, f.check_state,
         f.outcome, f.evidence_state
ORDER BY f.rule_id, f.check_state, f.outcome;
~~~

Đây là **rule evaluation pairs**, không phải số business events lỗi. Một event có ba FAIL sẽ xuất hiện ba lần theo rule; một case được revalidated hai lần có thể xuất hiện trong **hai evaluations**, nhưng không nhất thiết là hai business records khác nhau. Để đếm logical affected cases, lấy `COUNT(DISTINCT e.case_id)` ở **scope phù hợp** hoặc từ quyết định cuối đã chốt.

**Không nhập `CHECK_ERROR/UNKNOWN` vào `confirmed_invalid_count`.** Dashboard phải có `check_error_count` và `measurement_coverage` riêng để không kết luận “dữ liệu tốt lên” khi checker hỏng.

### 12.4. Phát hiện key–payload conflict sau replay

~~~sql
SELECT
    tenant_id,
    source_system,
    source_event_id,
    source_revision,
    canonicalization_version,
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT canonical_fingerprint)
        AS distinct_business_fingerprints,
    COUNT(*) FILTER (
        WHERE canonical_fingerprint IS NULL
    ) AS fingerprint_unavailable
FROM dq_stream_receipts
WHERE identity_state = 'PARSED'
  AND tenant_id IS NOT NULL
  AND source_system IS NOT NULL
  AND source_event_id IS NOT NULL
  AND source_revision IS NOT NULL
GROUP BY
    tenant_id, source_system,
    source_event_id, source_revision,
    canonicalization_version
HAVING COUNT(DISTINCT canonical_fingerprint) > 1
    OR COUNT(*) FILTER (
        WHERE canonical_fingerprint IS NULL
    ) > 0
ORDER BY physical_receipts DESC;
~~~

**Không tự REJECT** chỉ vì hash khác nếu hai fingerprints được tính bằng **canonicalization versions khác nhau**. Truy vấn nhóm theo version để so cùng định nghĩa. Nếu mỗi version chỉ có một fingerprint nhưng chúng khác nhau, đó có thể là migration hợp lệ hoặc contract drift cần kiểm riêng.

`COUNT(DISTINCT ...)` bỏ qua NULL; cột `fingerprint_unavailable` bảo đảm thiếu fingerprint **không biến mất khỏi dashboard**. Các receipts có `identity_state='UNPARSEABLE'` phải được báo trong **technical error count** riêng, không nhóm tất cả thành một event ID NULL.

## 13. PostgreSQL: giám sát backlog và không đếm trùng sự cố

### 13.1. Quarantine backlog theo owner, severity và tuổi

~~~sql
SELECT
    owner_team,
    highest_severity,
    case_state,
    COUNT(*) AS open_cases,
    COUNT(*) FILTER (
        WHERE review_due_at IS NOT NULL
          AND review_due_at < CURRENT_TIMESTAMP
    ) AS overdue_cases,
    ROUND(
        PERCENTILE_CONT(0.95) WITHIN GROUP (
            ORDER BY EXTRACT(
                EPOCH FROM (
                    CURRENT_TIMESTAMP - first_detected_at
                )
            )
        )::NUMERIC / 3600, 2
    ) AS backlog_age_p95_hours
FROM dq_quarantine_cases
WHERE case_state IN (
    'OPEN', 'WAITING_FOR_SOURCE',
    'RETRY_PENDING', 'UNDER_REVIEW',
    'CORRECTION_PROPOSED', 'REVALIDATING'
)
GROUP BY owner_team, highest_severity, case_state
ORDER BY highest_severity, owner_team, case_state;
~~~

Một case đã quá `review_due_at` phải **escalate**, không auto-release. `backlog_age_p95_hours` ở đây tính từ **first_detected_at** đến hiện tại, nên có thể khác **processing latency** hoặc **time since last retry**; phải ghi rõ metric definition.

### 13.2. Physical receipts so với processing attempts và cases

~~~sql
WITH counts AS (
    SELECT
        COUNT(*) AS physical_receipts
    FROM dq_stream_receipts
    WHERE first_received_at >=
        TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND first_received_at <
        TIMESTAMPTZ '2026-12-11 00:00:00+07'
),
attempts AS (
    SELECT
        COUNT(*) AS processing_attempts
    FROM dq_stream_processing_attempts
    WHERE attempt_started_at >=
        TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND attempt_started_at <
        TIMESTAMPTZ '2026-12-11 00:00:00+07'
),
cases AS (
    SELECT
        COUNT(*) AS cases_opened
    FROM dq_quarantine_cases
    WHERE first_detected_at >=
        TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND first_detected_at <
        TIMESTAMPTZ '2026-12-11 00:00:00+07'
)
SELECT *
FROM counts CROSS JOIN attempts CROSS JOIN cases;
~~~

Ba số liệu có **grain khác nhau**, không lấy `cases_opened/processing_attempts` để gọi là tỷ lệ event lỗi nếu mục tiêu là **logical event invalid rate**. Ví dụ:

~~~text
100 physical receipts
120 processing attempts (20 lần xử lý lại do crash)
5 logical quarantine cases
=> 5 business cases, không phải 20 hoặc 120 invalid records
~~~

Muốn `quarantine_rate`, cần **mẫu số toàn bộ logical event versions được đánh giá** trong cùng tenant/source/window, gồm ACCEPT/WARN/REJECT/QUARANTINE; nếu không có bảng final decisions cho mọi event, **không thể suy tỷ lệ đó chỉ từ bảng quarantine**.

### 13.3. Báo cá nhân hóa audit có quyền truy cập, không log payload

~~~sql
WITH receipt_counts AS (
    SELECT
        case_id,
        COUNT(*) AS distinct_broker_records_in_case
    FROM dq_quarantine_case_receipts
    GROUP BY case_id
)
SELECT
    c.case_id, c.tenant_id, c.source_system,
    c.source_event_id, c.source_revision,
    c.case_state, c.highest_severity,
    c.decision_reason_code, c.owner_team,
    c.first_detected_at, c.review_due_at,
    COALESCE(r.distinct_broker_records_in_case, 0)
        AS distinct_broker_records_in_case
FROM dq_quarantine_cases AS c
LEFT JOIN receipt_counts AS r
  ON r.case_id = c.case_id
WHERE c.case_state <> 'ERASED_BY_POLICY';
~~~

Đếm các **rows của bảng liên kết có composite primary key đầy đủ** để có số physical broker records khác nhau. Tuyệt đối không dùng `COUNT(DISTINCT record_offset)`: cùng offset có thể tồn tại trên hai partitions/topics khác nhau. Số physical broker records vẫn khác **processing attempts** và **logical quarantine cases**.

### 13.4. Nếu không có event nào từ nguồn bắt buộc

Quarantine topic chỉ nhận **một số events đã được đọc**. Nếu `BANK_SETTLEMENT` không gửi gì, số quarantine cases = 0, nhưng nguồn vẫn có thể **MISSING_MANIFEST**.

Một expected stream source grid minh họa:

~~~sql
WITH expected_sources(
    tenant_id, source_system, business_date
) AS (
    VALUES
        ('A', 'PAYMENT_GATEWAY_A', DATE '2026-12-10'),
        ('A', 'BANK_SETTLEMENT', DATE '2026-12-10')
),
observed_by_receipt_date AS (
    SELECT
        tenant_id,
        source_system,
        (first_received_at AT TIME ZONE
            'Asia/Ho_Chi_Minh')::DATE AS receipt_date,
        COUNT(*) AS receipts
    FROM dq_stream_receipts
    WHERE tenant_id IS NOT NULL
      AND source_system IS NOT NULL
    GROUP BY tenant_id, source_system, receipt_date
)
SELECT
    e.tenant_id, e.source_system, e.business_date,
    o.receipts,
    CASE
        WHEN o.receipts IS NULL THEN 'NO_RECEIPTS_OBSERVED'
        ELSE 'RECEIPTS_SEEN_NOT_PROOF_OF_COMPLETE'
    END AS preliminary_state
FROM expected_sources AS e
LEFT JOIN observed_by_receipt_date AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.receipt_date = e.business_date;
~~~

**Quan trọng:** truy vấn này chỉ kiểm **receipt date** để phát hiện nguồn im lặng, **không xác minh business-date completeness**. Event time có thể thuộc ngày hôm trước, backfill có thể đến hôm sau. Production phải dùng **source calendar/manifest, source event-time windows, heartbeats và watermark** để phân loại `COMPLETE_ZERO`, `PENDING`, `MISSING_MANIFEST`, `NOT_EXPECTED` chính xác.

### 13.5. Metric vận hành cần đúng mẫu số

| Metric | Mẫu số/đơn vị đúng | Bẫy thường gặp |
| --- | --- | --- |
| `technical_dlq_count` | Số physical records định tuyến DLQ, có idempotency key. | Một record bị redeliver 10 lần. |
| `business_quarantined_events` | Số logical event versions/cases duy nhất. | Đếm nhiều rule failures thành nhiều events. |
| `quarantine_rate` | Unique quarantined logical events / all evaluated eligible logical events. | Chỉ có bảng quarantine không biết mẫu số. |
| `check_error_rate` | Mandatory rule executions không hoàn tất / expected mandatory executions. | Gộp lỗi checker vào confirmed invalid rate. |
| `pending_age_p95` | Tuổi pending states theo event-time/case-time có định nghĩa. | Nhầm với thời gian nằm trong topic. |
| `raw_receipt_retry_rate` | Exact retry physical receipts / classified physical receipts. | Dedupe rồi đo trên curated làm mất retry. |
| `case_open_backlog` | Cases chưa được giải quyết theo owner/severity. | Không kể cases WAITING_FOR_SOURCE. |
| `unauthorized_release_count` | Incidents được xác nhận, theo scope. | Gọi việc đã chuyển offset là release. |
| `critical_duplicate_effect_count` | Business operations có side effect trùng đã xác minh. | Dùng source event ID hoặc broker offset thay operation key. |
| `required_source_coverage` | Sources COMPLETE / sources kỳ vọng có nghĩa. | Mất source làm denominator giảm. |
| `quarantine_evidence_coverage` | Cases có đủ mandatory evidence fields / cases kỳ vọng. | Giữ raw PII trong logs để “đủ bằng chứng”. |
| `reprocess_success_rate` | Authorized revalidations ra decision hợp lệ / revalidations đã hoàn tất. | Đếm retry checker chưa xong vào success. |

## 14. Lifecycle, review, correction và release

### 14.1. Không phát hành trực tiếp từ OPEN

Một vòng đời minh họa:

~~~text
OPEN
  +--> WAITING_FOR_SOURCE (parent/ref/event window)
  +--> RETRY_PENDING (transient checker issue)
  +--> UNDER_REVIEW (business evidence conflict)
  +--> CORRECTION_PROPOSED (source revision mới)
  +--> REVALIDATING (chạy lại mandatory rules)
  +--> REJECTED_AFTER_REVIEW (confirmed non-recoverable)
  +--> ERASED_BY_POLICY (erasure/suppression)

REVALIDATING
  +--> RELEASED (chỉ khi có new valid decision + approval)
  +--> OPEN / UNDER_REVIEW (vẫn thiếu bằng chứng)
~~~

Một case **không được chuyển `OPEN → RELEASED` chỉ vì đã quá 24 giờ**. Nó phải có:

1. Source correction/revision hoặc dependency evidence mới.
2. Revalidation **toàn bộ mandatory rules và các rule phụ thuộc giá trị đã đổi** trên snapshot có version.
3. Quyết định `ACCEPT` hoặc `WARN` **được phép dùng** cho intended usage.
4. Không có `CHECK_ERROR`/`PENDING` ở mandatory checks.
5. Không có critical/financial/privacy/security gate chặn.
6. Reviewer/approver có quyền, audit và reason codes đầy đủ.
7. Publication theo stable event ID/outbox, không nhân business side effects.
8. Downstream compensation/restatement nếu record cũ đã tác động.

### 14.2. Các bước phục hồi theo failure mode

| Failure mode | Remediation | Điều phải chứng minh trước release |
| --- | --- | --- |
| Currency outside domain | Producer sửa code, gửi revision hợp lệ hoặc mapping được phê duyệt. | Domain rule PASS, currency/amount semantics đúng. |
| Parent chưa đến | Chờ source snapshot/watermark và chạy lại FK rule. | Parent tồn tại tại valid-time/as-of đúng. |
| Ledger checker outage | Khôi phục checker, retry cùng input hoặc snapshot mới có ghi version. | Accuracy rule COMPLETE, bằng chứng có thẩm quyền. |
| Same-key payload conflict | Điều tra producer/revision, chọn correction protocol hợp lệ. | Không tự overwrite fingerprint cũ, lineage và approval. |
| Duplicate physical message | Không sửa business data; chỉ return stored outcome. | Idempotent case/outbox/side effects. |
| Malformed bytes | Cập nhật parser/schema hoặc producer gửi message hợp lệ mới. | Có source identity/schema đáng tin, mandatory rules chạy xong. |
| Late event sau watermark | Reconciliation/restatement theo business contract. | Tính đủ mới và giữ timeliness deadline cũ. |
| Erasure/suppression | Privacy workflow. | Không release payload bị cấm. |

### 14.3. Reviewer không được “chuyển trạng thái để sửa điểm”

Reviewer có thể đánh giá evidence, đề xuất sửa, yêu cầu source cung cấp dữ liệu, hoặc phê duyệt **ngoại lệ được policy định nghĩa**. Không cho phép:

- Đổi `CHECK_ERROR` thành `PASS` khi checker chưa hoạt động.
- Xóa confirmed FAIL evidence chỉ vì giá trị đã được sửa.
- Đổi `QUARANTINE` thành `ACCEPT` mà không chạy lại rule.
- “Áp dụng exception” vượt lệnh privacy/consent.
- Gửi lại payment bằng operation key mới khi effect cũ đang `UNKNOWN_EFFECT`.
- Tăng số liệu completeness bằng cách bỏ record lỗi khỏi expected set không có phê duyệt.

### 14.4. Cập nhật state bằng điều kiện, không ghi đè mù

~~~sql
-- Chỉ ví dụ transition được ủy quyền.
-- Tầng ứng dụng PHẢI xác minh evaluation mới,
-- approval, privacy gate và audit trong cùng transaction.
UPDATE dq_quarantine_cases
SET
    case_state = 'REVALIDATING',
    last_updated_at = CURRENT_TIMESTAMP
WHERE case_id = 'case-A-E1001-r1-POL3'
  AND case_state IN (
      'OPEN', 'WAITING_FOR_SOURCE',
      'UNDER_REVIEW', 'CORRECTION_PROPOSED',
      'RETRY_PENDING'
  )
RETURNING case_id, case_state;
~~~

Nếu không có row được cập nhật, **không tự coi success**. Một worker khác có thể đã chuyển case sang `RELEASED`/`ERASED_BY_POLICY`; phải đọc và đối soát trạng thái. Với workers cạnh tranh, bổ sung **optimistic state version/lease/fencing**; mốc thời gian hiện tại không đủ để chống lost update.

### 14.5. Release event phải là một decision version mới

Ví dụ:

~~~text
old_case_id         = case-A-E1001-r1-POL3
old_decision        = QUARANTINE / currency FAIL
correction_event    = E-1001 revision 2
new_source_snapshot = PAY-SNAP-20261211
new_policy_version  = DQ-PAY-v3
new_evaluation_id   = eval-E1001-r2-POL3-SNAP11
new_decision        = ACCEPT (sau mandatory rules)
reviewer_approval   = approval-ref:501
release_event_id    = stable-release-A-E1001-r2-POL3
~~~

Quarantine case cũ chuyển `RELEASED` với **tham chiếu tới release version mới** và evidence đủ; record revision 1 không bị âm thầm sửa thành revision 2. Với payment/business operation đã được thực thi trước khi cách ly, phải kiểm **effect ledger** để không capture/notify lần nữa.

## 15. Java 17+: policy engine định tuyến có thứ tự xác định

Ví dụ dưới đây là một **hàm quyết định thuần**. Nó không dùng Kafka hay database; ứng dụng truyền vào policy registry và tất cả rule results của **một event version, một snapshot, một evaluation context**. Điều này giúp kiểm thử chính sách độc lập với broker và bảo đảm cùng input sinh cùng decision.

**Giả định:** tầng tích hợp đã kiểm tenant/source/event identity, source snapshot, integrity/canonicalization và quyền sử dụng. Cờ `approvedSuppression` đại diện **một quyết định quyền đã xác minh độc lập**, không được lấy trực tiếp từ payload producer.

### 15.1. Code mẫu hoàn chỉnh cho logic quyết định

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class StreamQuarantineDecisionEngine {
    private StreamQuarantineDecisionEngine() {}

    public enum CheckState {
        COMPLETE, PENDING, CHECK_ERROR
    }

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    public enum EvidenceState {
        CONFIRMED, SUSPECTED, UNVERIFIABLE
    }

    public enum Severity {
        INFO, LOW, MEDIUM, HIGH, CRITICAL
    }

    public enum FailureAction {
        WARN, REJECT, QUARANTINE
    }

    public enum DecisionState {
        ACCEPT,
        WARN,
        REJECT,
        QUARANTINE,
        QUARANTINE_CRITICAL,
        BLOCKED_WITH_GAPS,
        HOLD_PENDING,
        HOLD_CHECK_ERROR,
        SUPPRESSED
    }

    public record RulePolicy(
            String ruleId,
            boolean mandatory,
            boolean allowNotApplicable,
            Severity severity,
            FailureAction failureAction,
            boolean criticalGate) {}

    public record RuleResult(
            String ruleId,
            CheckState checkState,
            Outcome outcome,
            EvidenceState evidenceState,
            String reasonCode,
            String evidenceRef) {}

    public record RoutingDecision(
            DecisionState state,
            boolean permittedInCuratedStaging,
            boolean quarantineOrHoldRequired,
            String routeClass,
            List<String> reasonCodes) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    public static RoutingDecision decide(
            List<RulePolicy> expectedPolicies,
            List<RuleResult> observedResults,
            boolean approvedSuppression) {

        if (expectedPolicies == null
                || observedResults == null) {
            throw new IllegalArgumentException(
                    "Rule policy and results are required");
        }

        Map<String, RulePolicy> expected = new HashMap<>();
        int mandatoryRules = 0;
        for (RulePolicy policy : expectedPolicies) {
            if (policy == null
                    || !present(policy.ruleId())
                    || policy.severity() == null
                    || policy.failureAction() == null
                    || expected.putIfAbsent(
                            policy.ruleId(), policy) != null) {
                throw new IllegalArgumentException(
                    "Invalid/duplicate rule policy");
            }
            if (policy.criticalGate()
                    && (policy.severity() != Severity.CRITICAL
                        || !policy.mandatory())) {
                throw new IllegalArgumentException(
                    "Critical gate requires CRITICAL mandatory rule");
            }
            if (policy.mandatory()) {
                mandatoryRules++;
            }
        }
        if (expected.isEmpty() || mandatoryRules == 0) {
            throw new IllegalArgumentException(
                    "Missing approved mandatory rule registry");
        }

        Map<String, RuleResult> actual = new HashMap<>();
        for (RuleResult result : observedResults) {
            if (result == null
                    || !present(result.ruleId())
                    || !expected.containsKey(result.ruleId())
                    || result.checkState() == null
                    || result.outcome() == null
                    || result.evidenceState() == null
                    || actual.putIfAbsent(
                            result.ruleId(), result) != null) {
                throw new IllegalArgumentException(
                    "Invalid, unexpected or duplicate result");
            }
            boolean complete =
                    result.checkState() == CheckState.COMPLETE;
            if (complete && result.outcome() == Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                    "COMPLETE result cannot be UNKNOWN");
            }
            if (!complete && result.outcome() != Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                    "Incomplete check must be UNKNOWN");
            }
        }

        // Suppression đã được xác minh từ governance registry.
        if (approvedSuppression) {
            return new RoutingDecision(
                    DecisionState.SUPPRESSED,
                    false, true, "PRIVACY_CONTROL",
                    List.of("APPROVED_SUPPRESSION"));
        }

        boolean requiredCheckError = false;
        boolean requiredPending = false;
        boolean criticalConfirmed = false;
        boolean suspectedFail = false;
        boolean confirmedQuarantine = false;
        boolean confirmedReject = false;
        boolean confirmedWarn = false;

        Set<String> reasons = new HashSet<>();

        for (RulePolicy policy : expectedPolicies) {
            RuleResult result = actual.get(policy.ruleId());
            if (result == null) {
                reasons.add(
                        policy.ruleId() + ":MISSING_RESULT");
                if (policy.mandatory()) {
                    requiredCheckError = true;
                }
                continue;
            }
            if (result.checkState()
                    == CheckState.CHECK_ERROR) {
                reasons.add(policy.ruleId() + ":CHECK_ERROR");
                if (policy.mandatory()) {
                    requiredCheckError = true;
                }
                continue;
            }
            if (result.checkState()
                    == CheckState.PENDING) {
                reasons.add(policy.ruleId() + ":PENDING");
                if (policy.mandatory()) {
                    requiredPending = true;
                }
                continue;
            }
            if (result.outcome() == Outcome.NOT_APPLICABLE) {
                if (!policy.allowNotApplicable()) {
                    reasons.add(
                            policy.ruleId()
                            + ":INVALID_APPLICABILITY");
                    requiredCheckError = true;
                }
                continue;
            }
            if (result.outcome() == Outcome.PASS) {
                continue;
            }

            // Outcome.FAIL; reason codes không chứa raw PII.
            String reason = present(result.reasonCode())
                    ? result.reasonCode()
                    : policy.ruleId() + ":FAIL";
            reasons.add(reason);

            if (result.evidenceState()
                    != EvidenceState.CONFIRMED) {
                suspectedFail = true;
                continue;
            }

            if (policy.criticalGate()) {
                criticalConfirmed = true;
                continue;
            }
            switch (policy.failureAction()) {
                case QUARANTINE -> confirmedQuarantine = true;
                case REJECT -> confirmedReject = true;
                case WARN -> confirmedWarn = true;
            }
        }

        DecisionState decision;
        if (criticalConfirmed
                && (requiredCheckError || requiredPending)) {
            decision = DecisionState.BLOCKED_WITH_GAPS;
        } else if (criticalConfirmed) {
            decision = DecisionState.QUARANTINE_CRITICAL;
        } else if (requiredCheckError) {
            decision = DecisionState.HOLD_CHECK_ERROR;
        } else if (requiredPending) {
            decision = DecisionState.HOLD_PENDING;
        } else if (suspectedFail || confirmedQuarantine) {
            decision = DecisionState.QUARANTINE;
        } else if (confirmedReject) {
            decision = DecisionState.REJECT;
        } else if (confirmedWarn) {
            decision = DecisionState.WARN;
        } else {
            decision = DecisionState.ACCEPT;
        }

        String routeClass = switch (decision) {
            case ACCEPT, WARN -> "CURATED_STAGING";
            case REJECT -> "REJECT_AUDIT";
            case QUARANTINE, QUARANTINE_CRITICAL,
                 BLOCKED_WITH_GAPS -> "BUSINESS_QUARANTINE";
            case HOLD_PENDING -> "PENDING_HOLD";
            case HOLD_CHECK_ERROR -> "TECHNICAL_HOLD";
            case SUPPRESSED -> "PRIVACY_CONTROL";
        };

        boolean curated = decision == DecisionState.ACCEPT
                || decision == DecisionState.WARN;
        List<String> orderedReasons =
                reasons.stream().sorted().toList();
        return new RoutingDecision(
                decision, curated, !curated,
                routeClass, orderedReasons);
    }
}
~~~

### 15.2. Các tính chất của policy engine

1. **Không suy PASS từ danh sách lỗi rỗng**: engine bắt đầu từ tập policies kỳ vọng và tìm từng rule result; mandatory missing → `HOLD_CHECK_ERROR`.
2. **Critical confirmed không bị che**: critical FAIL cùng mandatory checker outage → `BLOCKED_WITH_GAPS`, và route business quarantine.
3. **CHECK_ERROR không là confirmed FAIL**: không cộng lỗi checker vào tỷ lệ data invalid; giữ reason riêng.
4. **SUSPECTED không bị REJECT như confirmed**: FAIL nhưng bằng chứng chưa xác nhận → QUARANTINE.
5. **REJECT vẫn phải có evidence**: output là reject audit, không có quyền xóa raw bất chấp retention/erasure policy.
6. **WARN chỉ vào staging**: product gate còn có thể chặn WARN ở usage cụ thể; `permittedInCuratedStaging=true` không có nghĩa đã publish.
7. **Optional checker outage**: không chặn trong policy demo, nhưng reason vẫn lưu; production có thể thay precedence nếu optional rule tác động dữ liệu nhạy cảm.
8. **Deterministic**: lý do được sắp xếp và action không phụ thuộc thứ tự dữ liệu về; cần pin policy/rule versions ở tầng tích hợp.
9. **Không gọi Kafka/SQL**: engine chỉ quyết định route class; tầng tích hợp chịu trách nhiệm durable evidence, offset commit và idempotency.
10. **Suppression trước release**: cờ chỉ do governance registry cung cấp; engine trả `SUPPRESSED`, không xuất payload sang quarantine thông thường nếu trái quyền.

### 15.3. Chạy thử ba tình huống

~~~java
// Đặt method này bên trong StreamQuarantineDecisionEngine.
static void demoRouting() {
    List<RulePolicy> policies = List.of(
        new RulePolicy(
            "CURRENCY", true, false,
            Severity.HIGH, FailureAction.REJECT, false),
        new RulePolicy(
            "LEDGER", true, false,
            Severity.CRITICAL,
            FailureAction.QUARANTINE, true),
        new RulePolicy(
            "OPTIONAL_NOTE", false, true,
            Severity.LOW, FailureAction.WARN, false)
    );

    List<RuleResult> error = List.of(
        new RuleResult(
            "CURRENCY", CheckState.COMPLETE,
            Outcome.FAIL, EvidenceState.CONFIRMED,
            "CURRENCY_NOT_ALLOWED", "secure-ref:e1"),
        new RuleResult(
            "LEDGER", CheckState.CHECK_ERROR,
            Outcome.UNKNOWN, EvidenceState.UNVERIFIABLE,
            "LEDGER_TIMEOUT", "secure-ref:e2"),
        new RuleResult(
            "OPTIONAL_NOTE", CheckState.COMPLETE,
            Outcome.PASS, EvidenceState.CONFIRMED,
            null, null)
    );
    RoutingDecision held = decide(
            policies, error, false);
    // HOLD_CHECK_ERROR, giữ CURRENCY_NOT_ALLOWED
    // và LEDGER:CHECK_ERROR trong reasonCodes.

    List<RuleResult> critical = List.of(
        error.get(0),
        new RuleResult(
            "LEDGER", CheckState.COMPLETE,
            Outcome.FAIL, EvidenceState.CONFIRMED,
            "LEDGER_DOUBLE_CAPTURE", "secure-ref:e3"),
        error.get(2)
    );
    RoutingDecision blocked = decide(
            policies, critical, false);
    // QUARANTINE_CRITICAL, không xuống curated.

    RoutingDecision privacy = decide(
            policies, critical, true);
    // SUPPRESSED: không phát hành.
}
~~~

Các imports và enum/records đã khai báo trong **lớp ở phần 15.1**. Phương thức `demoRouting()` có thể thêm trực tiếp vào lớp đó hoặc đưa test vào cùng package và gọi các types bằng tên đầy đủ. Kết quả trong chú thích là **kỳ vọng từ logic**, không phải tuyên bố mã đã được chạy trên hạ tầng thật.

### 15.4. Tránh hiểu nhầm ở case đầu tiên

Trong case `error`, currency đã FAIL xác nhận và cần REJECT theo policy, nhưng ledger mandatory bị `CHECK_ERROR`. Engine trả `HOLD_CHECK_ERROR` để tránh **quyết định cuối khi chưa đo đủ**, đồng thời giữ `CURRENCY_NOT_ALLOWED`. Một nghiệp vụ khác có thể quy định ưu tiên **REJECT confirmed** dù các checks còn thiếu, nhưng khi ấy vẫn phải giữ measurement gaps và bảo đảm không nhầm đã chạy đủ checks. **Thứ tự precedence phải version hóa**, không phải thuộc tính cố định của Java.

## 16. Java 17+: tạo opaque quarantine ID và integrity envelope

Một case phải có ID **ổn định qua retry**. Nếu mỗi lần consumer redeliver đều gọi `UUID.randomUUID()` làm `case_id`, cùng một logical event sẽ sinh nhiều cases. Đồng thời không nên lộ trực tiếp `email`, `payment_id` nhạy cảm trong Kafka key hay log.

Giải pháp minh họa: mã hóa các thành phần khóa theo **length-prefix UTF-8**, gắn domain/version và tính digest; **không coi digest là cách tự động ẩn danh**. Identity vẫn phải có nguồn tin cậy và quyền truy cập phù hợp.

### 16.1. Code sinh key ổn định, phân biệt logical và physical

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;

public final class QuarantineEnvelopeFactory {
    private QuarantineEnvelopeFactory() {}

    public record BrokerRef(
            String clusterId,
            String topicGeneration,
            String topicName,
            int partition,
            long offset) {}

    public record LogicalRef(
            String tenantId,
            String sourceSystem,
            String eventId,
            long sourceRevision) {}

    public record EnvelopeMetadata(
            String caseId,
            String quarantineEventId,
            String physicalReceiptRef,
            String rawSha256,
            long rawByteLength,
            String secureRawObjectRef,
            String policyVersion,
            Instant observedAt) {}

    private static boolean filled(String value) {
        return value != null && !value.isBlank();
    }

    private static String sha256(byte[] value) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                    .digest(value);
            return HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                    "SHA-256 is required", e);
        }
    }

    private static String stableOpaqueKey(
            String domain,
            List<String> fields) {
        try {
            ByteArrayOutputStream bytes =
                    new ByteArrayOutputStream();
            try (DataOutputStream out =
                    new DataOutputStream(bytes)) {
                writeField(out, domain);
                for (String field : fields) {
                    if (field == null) {
                        throw new IllegalArgumentException(
                                "Stable key field is null");
                    }
                    writeField(out, field);
                }
                out.flush();
            }
            return "sha256:" + sha256(bytes.toByteArray());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static void writeField(
            DataOutputStream out, String value)
            throws IOException {
        byte[] data =
                value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(data.length);
        out.write(data);
    }

    public static EnvelopeMetadata build(
            BrokerRef broker,
            LogicalRef trustedLogicalIdentityOrNull,
            String policyVersion,
            String secureRawObjectRef,
            byte[] exactRawBytes,
            Instant observedAt) {

        if (broker == null
                || !filled(broker.clusterId())
                || !filled(broker.topicGeneration())
                || !filled(broker.topicName())
                || broker.partition() < 0
                || broker.offset() < 0
                || !filled(policyVersion)
                || !filled(secureRawObjectRef)
                || exactRawBytes == null
                || observedAt == null) {
            throw new IllegalArgumentException(
                    "Missing trusted broker/raw metadata");
        }

        String receipt = stableOpaqueKey(
                "dq.physical.receipt.v1",
                List.of(
                    broker.clusterId(),
                    broker.topicGeneration(),
                    broker.topicName(),
                    Integer.toString(broker.partition()),
                    Long.toString(broker.offset())
                )
        );

        String caseId;
        if (trustedLogicalIdentityOrNull == null) {
            // Parse-failure: chỉ physical identity đáng tin.
            caseId = stableOpaqueKey(
                    "dq.case.physical.v1",
                    List.of(receipt, policyVersion));
        } else {
            LogicalRef id = trustedLogicalIdentityOrNull;
            if (!filled(id.tenantId())
                    || !filled(id.sourceSystem())
                    || !filled(id.eventId())
                    || id.sourceRevision() < 1) {
                throw new IllegalArgumentException(
                        "Invalid trusted event identity");
            }
            caseId = stableOpaqueKey(
                    "dq.case.logical.v1",
                    List.of(
                        id.tenantId(), id.sourceSystem(),
                        id.eventId(),
                        Long.toString(id.sourceRevision()),
                        policyVersion));
        }

        // Stable cho một case OPENED dưới policy version này.
        String quarantineEventId = stableOpaqueKey(
                "dq.quarantine.case.opened.v1",
                List.of(caseId, "CASE_OPENED"));

        // Payload bytes chỉ dùng tính hash, không đưa vào
        // EnvelopeMetadata hay Kafka/quarantine log.
        return new EnvelopeMetadata(
                caseId,
                quarantineEventId,
                receipt,
                "sha256:" + sha256(exactRawBytes),
                exactRawBytes.length,
                secureRawObjectRef,
                policyVersion,
                observedAt
        );
    }
}
~~~

### 16.2. Ví dụ một logical event được redeliver

~~~java
// Đặt method này bên trong QuarantineEnvelopeFactory.
static void demoRedelivery() {
    LogicalRef logical = new LogicalRef(
            "A", "PAYMENT_GATEWAY_A", "E-1001", 1);

    EnvelopeMetadata first = build(
            new BrokerRef(
                "cluster-primary", "generation-1",
                "payments.input.v1", 2, 501),
            logical, "DQ-PAY-v3",
            "secure-ref:raw/receipt-501",
            new byte[] {1, 2, 3},
            Instant.parse("2026-12-10T01:00:03Z"));

    EnvelopeMetadata replay = build(
            new BrokerRef(
                "cluster-primary", "generation-1",
                "payments.input.v1", 2, 502),
            logical, "DQ-PAY-v3",
            "secure-ref:raw/receipt-502",
            new byte[] {1, 2, 3},
            Instant.parse("2026-12-10T01:00:05Z"));

    // Hai physical receipts ở offset501 và offset502.
    assert !first.physicalReceiptRef().equals(
            replay.physicalReceiptRef());

    // Cùng logical identity/revision/policy -> 1 case.
    assert first.caseId().equals(replay.caseId());

    // Cùng CASE_OPENED logical event -> 1 outbox event ID.
    assert first.quarantineEventId().equals(
            replay.quarantineEventId());

    // Ví dụ dùng bytes tùy chọn; production phải lấy
    // từ raw archive đã lưu an toàn trước khi ACK.
}
~~~

### 16.3. Những giới hạn quan trọng của factory

1. `quarantineEventId` trong ví dụ là ID cho **CASE_OPENED**. Khi thêm bằng chứng hoặc revalidate, phải tạo **routing event ID khác** có `evaluation_id/event_type` trong khóa; không dùng lại CASE_OPENED ID để che cập nhật.
2. Nếu cùng logical ID/revision nhưng **payload khác**, factory vẫn trả cùng case ID. **Đây là chủ ý**: phải thêm evidence và báo `KEY_PAYLOAD_CONFLICT`, **không overwrite raw hash của receipt cũ**.
3. `secureRawObjectRef` ở ví dụ là opaque string; factory **không tự lưu raw** hoặc kiểm ACL. Tầng tích hợp phải chứng minh raw archive đã ghi bền vững và có quyền trước khi dùng.
4. SHA-256 không làm PII tự vô danh, cũng không thay business operation ID. Nên cân nhắc HMAC/opaque identifiers và retention policy khi ID có thể bị dò ngược.
5. `trustedLogicalIdentityOrNull` chỉ được truyền nếu event identity đã xác thực. Với payload chưa parse hoặc tenant chưa tin cậy, dùng physical-only route.
6. Broker identity ở Kafka topic re-created phải có **topic generation** đáng tin. Cross-cluster/cross-topic replay không nhất thiết giữ physical key, nhưng có thể giữ logical case key nếu source event ID bền.
7. Một `case_id` có thể gắn nhiều raw receipts và evaluations. Factory **không đếm retry**, chỉ sinh khóa; counter phải lấy từ unique receipt/processing attempt ledger.
8. Không dùng `caseId` làm khóa thanh toán; side effect cần `business_operation_id` từ nguồn nghiệp vụ có thẩm quyền.
9. `assert` Java có thể bị tắt nếu không bật assertions; khi viết unit test sản xuất dùng thư viện assert hoặc check chủ động, không dựa vào `assert` để chặn runtime business effects.

## 17. Tích hợp vào streaming engine: mô hình transaction cần rõ

### 17.1. Kafka-native read-process-write

Nếu chỉ đọc input topic và ghi output topics thuộc cùng cluster Kafka, có thể triển khai logic:

~~~text
consumer:
  enable.auto.commit = false
  isolation.level = read_committed  (khi đọc transactional topics)

producer:
  enable.idempotence = true
  acks = all
  transactional.id = stable_partition_or_task_scoped_identity

processor:
  init producer transactions
  poll records (tránh deserializer ném trước khi capture raw)
  begin transaction
  for each record:
      derive stable quarantine event ID
      validate/recover raw reference under reliability contract
      evaluate policy and construct sanitized envelope
      send to correct output topic with stable key
  send consumer offsets to Kafka transaction
  commit Kafka transaction

on abort/fencing/rebalance:
  abort or close/fence safely
  reconsume where required, using same logical keys
~~~

Đây là **pseudocode kiến trúc**, không phải chương trình Kafka Java có đủ error handling/rebalance logic. Các điểm quan trọng:

- Nếu Kafka deserializer ném lỗi **trước khi ứng dụng nhận được record**, không thể tự route raw bytes trong `for each record`. Có thể dùng raw byte deserializer + parser ở tầng ứng dụng, hoặc framework DLQ/error handler bảo toàn raw bytes/provenance.
- Một transactional producer ID phải được quản lý đúng scope và **fencing** khi task rebalance; không dùng một ID ngẫu nhiên mới mỗi lần retry như giải pháp chống business duplicates.
- Kafka transaction chỉ bao phủ **Kafka records và offsets** theo protocol, không tự bao gồm PostgreSQL/object store/external payment.
- Message ordering được bảo đảm theo **partition** trong những điều kiện cụ thể; chuyển qua quarantine topic nhiều partitions có thể đổi thứ tự. Phục hồi phải dùng source revision/event time/sequence theo contract.
- Consumer downstream của transactional topic nên dùng `read_committed` khi cần bỏ qua aborted transactions; nếu không có thể thấy output chưa commit.
- Cần giới hạn batch size, transaction timeout, poll interval, retry/backoff và phân biệt lỗi permanent/transient.

### 17.2. DB inbox/outbox khi cần case store và workflow

Một mô hình thực tế:

~~~text
SOURCE TOPIC
  |
  v
CONSUMER đọc bytes + broker metadata
  |
  v
RAW ARCHIVE có kiểm soát
  |
  v
POSTGRES TRANSACTION:
  receipt UNIQUE
  case UNIQUE / evidence
  decision / case audit
  quarantine routing outbox UNIQUE
  COMMIT
  |
  v
Commit source offset sau durable intake
  |
  v
OUTBOX PUBLISHER -> KAFKA QUARANTINE TOPIC
  |
  v
REVIEW/REVALIDATION CONSUMERS (idempotent)
~~~

Nếu transaction DB thành công nhưng commit offset thất bại, event sẽ redeliver và **inbox/case unique** xử lý no-op hoặc resume. Nếu commit offset thành công mà DB transaction thất bại, đó là **lỗi thiết kế nghiêm trọng** vì message có thể mất khả năng khôi phục; protocol phải đảm bảo không commit theo trạng thái ấy.

**Không có atomicity DB–Kafka bằng một lệnh SQL.** Hệ thống cần kiểm tra operational reconciliation giữa outbox pending, Kafka publish acknowledgments và receipts/cases, theo exactly-once semantics thực sự đã chọn.

### 17.3. Failure-mode matrix của routing

| Failure point | Điều đã có thể xảy ra | Hành động an toàn |
| --- | --- | --- |
| Parser fail trước business identity | Raw bytes có thể vẫn đọc được. | Technical DLQ/hold có broker coordinates, raw ref/digest. |
| Raw archive outage | Chưa bảo đảm evidence bền vững. | Không commit offset theo đường quarantine; retry/pause/escalate. |
| Quarantine DB transaction rollback | Chưa có durable case/outbox. | Không ACK nguồn; retry idempotent. |
| DB commit xong, source offset commit fail | Có case/outbox nhưng broker redeliver. | Unique receipt/case/evaluation và không đổi business effects. |
| Quarantine Kafka send succeed, producer crash | Publish có thể đã xảy ra. | Retry cùng stable event key, downstream dedupe. |
| Source offset commit trước quarantine publication | Có thể mất event nếu không có durable DB intake. | Chỉ làm khi DB/outbox đã bền vững và có reconciliation. |
| Reviewer release khi validation service lỗi | Chưa xác minh mandatory rule. | HOLD/CHECK_ERROR, không release. |
| Correction đến sau window close | Snapshot chốt đã phát. | New version/restatement, giữ SLA cũ. |
| Provider payment timeout sau effect | External state không rõ. | `UNKNOWN_EFFECT`, tra provider, không tạo token mới. |
| Suppression mới đến trước release | Quyền sử dụng thay đổi. | Recheck security gate trước publish. |

### 17.4. Không cho stream “quarantine routing” thực hiện side effect ngoài ý muốn

Một consumer quarantine nên chủ yếu:

- Lưu/đọc **metadata và evidence refs**.
- Bật ticket/workflow theo case key ổn định.
- Request revalidation với evaluation ID bền vững.
- Báo metrics/alerts không chứa PII.

Không để một case bị redeliver tự gọi **CAPTURE_PAYMENT**, **SEND_EMAIL** hoặc tạo **ORDER** mới. Khi release có downstream effect thật, dùng **business operation ledger, idempotency token, transactional outbox và reconciliation**. Dedupe chỉ trên `quarantine_event_id` không đủ nếu hai messages khác ID cùng đại diện một payment operation.

## 18. Bảo mật, privacy, retention và quyền review

### 18.1. Quarantine có thể chứa dữ liệu nguy hiểm hơn luồng chính

Một event lỗi thường bị đưa ra ngoài các kiểm soát đã áp cho dữ liệu hợp lệ. Nếu producer vô tình gửi:

~~~text
Authorization: Bearer <secret>
card_number = <sensitive>
customer_email = <personal_data>
raw_error = "Validation failed for full request payload: ..."
~~~

thì việc publish nguyên message vào một topic `errors` mở cho toàn bộ nhóm phát triển có thể gây **rò thông tin**. Quarantine phải theo **nguyên tắc bảo mật tương đương hoặc nghiêm ngặt hơn** luồng chính.

| Bề mặt | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Kafka record value | Raw PII hoặc secret được broadcast. | Chỉ metadata, reason codes, opaque raw/evidence refs; payload trong kho phân quyền. |
| Kafka record key | Event/customer ID có thể nhận diện cá nhân. | Opaque stable key; không đặt email/phone trực tiếp. |
| Kafka headers | Authorization, session token, device identifiers. | Allowlist headers cần thiết, bỏ bí mật. |
| Application logs | Exception dump nguyên request. | Structured safe logs, redact/scrub; hạn chế exception body. |
| Monitoring labels | High-cardinality PII, customer IDs. | Labels theo rule/source/severity; case ID chỉ trong kho review có quyền. |
| Case dashboard | Reviewer xem quá nhiều dữ liệu. | Least privilege, masking, field-level access, audit. |
| Raw archive | Retention lâu, dump có thể bị đọc. | Encrypt, immutable ref/version, ACL, expiry/erasure policy. |
| Reprocess/release | Bản bị xóa lại xuất hiện. | Kiểm suppression trước replay và publish, idempotent restatement. |

### 18.2. Quarantine envelope nên kiểm tra phân quyền hai lần

1. **Trước định tuyến:** xác định classification/tenant/access scope tin cậy từ source contract hoặc context xác thực.
2. **Trước khi reviewer mở evidence:** kiểm quyền hiện hành ở evidence store, không tin một signed URL cũ còn quyền vô hạn.
3. **Trước release:** kiểm lại privacy/security/consent policy mới nhất cho intended usage.

Một opaque reference có thể vẫn là dữ liệu nhạy cảm nếu nó suy ra identity; không đưa nó vào public metrics nếu không có kiểm soát.

### 18.3. Retention và erase phải có chính sách vòng đời

Không có một thời hạn mặc định cho mọi case. Chính sách cần xác định:

~~~text
asset classification
legal/business retention basis
quarantine metadata retention
raw payload retention
evidence/audit retention
consumer/replay window
erasure/suppression protocol
backup/archive handling
case release/closure deadline
deletion verification and downstream propagation
~~~

**Không giữ raw payload mãi mãi để phòng có lỗi sau này.** Trường hợp luật yêu cầu xóa, cần xử lý raw, quarantine, index, backups và downstream theo quy định; có thể dùng tombstone tối thiểu để ngăn replay phục hồi, nhưng tombstone cũng phải được quản trị.

### 18.4. Phân tách nhiệm vụ

| Vai trò | Quyền nên có | Không mặc định có |
| --- | --- | --- |
| Streaming operator | Xem metadata, retry checker hợp lệ, pause/resume. | Xem tất cả PII hoặc bỏ mandatory rule. |
| Data steward | Review evidence phù hợp, yêu cầu correction, phân loại case. | Release critical payment không cần approval. |
| Policy owner | Phê duyệt rule/action/exception policy version. | Sửa raw gốc hoặc xóa audit history tùy ý. |
| Security/privacy | Phê duyệt quyền xem/erase/suppression. | Bị vượt quyền bởi data-quality release. |
| Release approver | Phê duyệt phát hành trong scope được giao. | Cho phép side effect ngoài nghiệp vụ không qua ledger. |

Mọi action quan trọng nên lưu **actor, reason, evidence ref, approval ID, timestamp và policy version**. Không nhúng raw PII vào audit log để giải thích.

## 19. Quan sát, cảnh báo và xử lý sự cố theo luồng

### 19.1. Dashboard cần đủ các mẫu số

| Metric | Tử số / mẫu số hoặc đơn vị | Quyết định hỗ trợ |
| --- | --- | --- |
| `source_physical_receipts` | Receipts theo source/tenant/window. | Lưu lượng thực tế, gồm redelivery. |
| `logical_evaluated_events` | Event versions duy nhất có rule evaluation phù hợp. | Mẫu số tỷ lệ DQ. |
| `mandatory_evaluation_coverage` | Rule-event pairs mandatory đã COMPLETE / expected mandatory pairs. | Kiểm thiếu results/checker. |
| `business_quarantine_rate` | Logical event versions được quarantine / evaluated logical versions. | Mức rủi ro data quality. |
| `confirmed_invalid_rate` | Logical events có confirmed invalid theo policy / eligible logical versions. | Không trộn checker outage. |
| `technical_hold_count` | Events/cases đang giữ vì `CHECK_ERROR`. | Độ tin cậy validator. |
| `parse_dlq_count` | Distinct physical log records không parse được. | Độ tương thích schema/connector. |
| `pending_dependency_count` | Logical events còn chờ reference/watermark. | Độ trễ joins. |
| `pending_age_p95` | p95 tuổi pending cases, theo clock được định nghĩa. | SLA chờ nguồn. |
| `critical_confirmed_count` | Logical cases có critical gate đã xác minh. | Incident; không bị che bởi tỷ lệ tổng. |
| `duplicate_route_attempts` | Attempts redeliver cùng quarantine routing event. | Kiểm broker/consumer reliability. |
| `unique_open_cases` | Số case keys chưa closure. | Backlog thật; không nhân vì retry. |
| `backlog_age_p95` | p95 tuổi open cases. | SLO remediation. |
| `overdue_review_count` | Cases quá due_at có owner. | Escalation. |
| `unresolved_key_payload_conflicts` | Logical identities có conflict chưa giải quyết. | Dừng replay/release sai. |
| `evidence_completeness_rate` | Cases đủ mandatory evidence / cases cần evidence. | Khả năng điều tra. |
| `outbox_delivery_lag` | Từ outbox created đến published/đang chờ. | Dòng cách ly đã publish hay còn tồn đọng. |
| `source_manifest_coverage` | Sources COMPLETE / expected sources theo registry. | Phát hiện nguồn im lặng. |
| `source_checkpoint_lag` | Khoảng cách source offsets/watermark so với expected boundary. | Khả năng bỏ sót sự kiện. |
| `release_without_revalidation_count` | Incidents xác nhận release không đủ checks. | Governance violation. |
| `duplicate_business_effect_count` | Business operations có side effect lặp đã xác minh. | Critical financial/product safety. |

**Không được báo `0% invalid` khi validator chưa chạy.** Nếu `mandatory_evaluation_coverage` thấp hoặc nguồn chưa có manifest, hiển thị `UNKNOWN/INCOMPLETE` cùng số chưa đo. Metric chỉ dựa trên quarantine topic **không quan sát được các sự kiện ACCEPT hoặc nguồn biến mất**.

### 19.2. Alert nên phân biệt bản chất

| Tình huống | Alert | Hướng điều tra |
| --- | --- | --- |
| Một confirmed double-charge. | Critical incident ngay theo business gate. | Operation ledger/provider reconciliation. |
| Technical hold đột ngột tăng. | Checker/dependency availability. | Registry/DB/timeouts, retry budget, lệnh pause. |
| Quarantine currency tăng sau schema deploy. | Data contract/source drift. | Producer version, rule version, field path. |
| Source im lặng nhưng quarantine = 0. | Missing required source/heartbeat. | Source registry/manifest/offset progression. |
| Pending parent join quá grace. | Watermark/source lag. | Parent topic, as-of lookup, stream window. |
| Open case quá hạn SLA. | Owner/escalation. | Reviewer backlog, evidence gaps, retry loops. |
| Outbox pending tăng nhưng case insert bình thường. | Routing publisher lag. | Kafka/ACL/broker availability, publisher failures. |
| “Invalid rate” đột ngột giảm còn 0. | Kiểm measurement coverage. | Có thể rule chưa chạy hoặc checker outage. |
| Quarantine envelope bị reject do schema. | Internal routing incident. | Schema contract, serializer, raw archive, không ACK mù. |

### 19.3. Quản lý tốc độ và backpressure

Một sự cố checker outage diện rộng có thể tạo hàng triệu hold cases:

- Giới hạn số lượng in-flight/queue depth theo tenant/source; không để một tenant chiếm hết hạ tầng.
- Dùng backoff và circuit breaker cho external validators; **không** gọi dependency hỏng 1 triệu lần mỗi giây.
- Có retry budget và TTL/retention riêng cho hold. Hết retry → escalation/quarantine durable, **không drop event không audit**.
- Theo dõi outbox lag, consumer lag, broker storage, DB connection pool và evidence archive availability.
- Dùng partition key hợp lý cho ordering và cân bằng tải; key quá nóng có thể tạo bottleneck.
- Điều chỉnh retention dựa trên quyền/lượng dữ liệu; không biến backlog ngày càng lớn thành “đã xử lý xong” chỉ bằng commit offsets.

Nếu quarantine infrastructure không sẵn sàng, phải có policy **pause partition/source hoặc durable fallback**. Không được mặc định drop lỗi để dòng chính chạy nhanh hơn khi điều đó làm mất records quan trọng.

### 19.4. Một sự cố nên có SLO riêng

Ví dụ **mang tính minh họa**:

~~~text
data product: settlement-stream-v1
critical integrity side effects: target = 0 confirmed cases
mandatory evaluation coverage: target >= 99.9% in measured window
high-severity quarantine review: target within approved SLA
technical hold retries: bounded, with escalation on exhaustion
source completeness: all required sources accounted for
release condition: all hard gates pass on verified snapshot
~~~

Các chỉ tiêu thực tế phải được **owner phê duyệt**; mức độ critical có thể đòi 100% mandatory checks dù quan sát trung bình 99,9% trong dashboard. Một lỗi confirmed critical không được “bù” bằng 1 triệu events tốt.

## 20. Ví dụ tính tay: quarantine tăng hay dữ liệu thực sự xấu đi?

Một cửa sổ streaming nhận **10.000 physical receipts**. Sau đối soát identity:

~~~text
physical receipts                = 10,000
exact retry physical receipts    =    100
unique logical events observed   =  9,900

ACCEPT                             9,600
WARN                                 100
REJECT                                80
BUSINESS QUARANTINE                   60
TECHNICAL HOLD / CHECK_ERROR          40
PENDING DEPENDENCY                    20
---------------------------------------
all logical event decisions         9,900
~~~

Manifest nguồn có thẩm quyền kỳ vọng **10.000 logical event IDs** trong kỳ, nên còn **100 IDs chưa xuất hiện**.

Các tỷ lệ:

\[
\operatorname{ObservedKeyCoverage}
=9.900/10.000=\mathbf{99\%}
\]

\[
\operatorname{UsableCoverage}
=(9.600+100)/10.000=\mathbf{97\%}
\]

\[
\operatorname{BusinessQuarantineRate}
=60/9.900\approx\mathbf{0{,}606\%}
\]

\[
\operatorname{TechnicalHoldRate}
=40/9.900\approx\mathbf{0{,}404\%}
\]

**Business quarantine** và **technical hold** không được gộp thành một “confirmed invalid count”. Phân tích thêm: trong 60 business quarantine cases có **một confirmed double-charge** → critical gate có thể **BLOCK toàn bộ settlement report**, bất kể usable coverage cao.

### 20.1. Sau backfill và revalidation

Các thay đổi được xác minh:

- Nạp bù đúng **100 logical IDs** còn thiếu, không nhân retry.
- Khôi phục ledger checker: **40 technical holds → ACCEPT**.
- Parent stream đến: **20 pending → ACCEPT**.
- Review/revalidate: **30/60 business quarantine → ACCEPT**.
- **80 REJECT** và **30 QUARANTINE** còn lại chưa giải quyết.

| Decision | Trước | Sau |
| --- | ---: | ---: |
| ACCEPT | 9.600 | 9.790 |
| WARN | 100 | 100 |
| REJECT | 80 | 80 |
| BUSINESS QUARANTINE | 60 | 30 |
| TECHNICAL HOLD | 40 | 0 |
| PENDING | 20 | 0 |
| **Logical events observed** | **9.900** | **10.000** |

Kết quả mới:

\[
\operatorname{KeyCoverage}=10.000/10.000=100\%.
\]

\[
\operatorname{UsableCoverage}
=(9.790+100)/10.000=\mathbf{98{,}9\%}.
\]

Còn **110 logical events** chưa được dùng (80 reject + 30 quarantine). Nếu product yêu cầu **100% usable** hoặc confirmed double-charge chưa được xử lý, verdict vẫn là **RELEASE_BLOCKED**. Nạp bù tạo snapshot mới; **không sửa SLA đúng hạn của kỳ cũ** bằng thời điểm của lần phục hồi.

### 20.2. Cùng một số liệu có thể phản ánh nhiều vấn đề

Giả sử hôm nay số quarantine cases giảm từ 60 còn 30. Có ít nhất ba khả năng:

1. **Phục hồi thật:** 30 cases đã được correction và revalidated.
2. **Lỗi đo:** checker không chạy, case mới không được tạo; technical hold tăng hoặc source biến mất.
3. **Policy drift:** rule bị tắt hoặc threshold bị nới không có phê duyệt.

Do đó dashboard phải giữ **evaluation coverage, source completeness, policy version, before/after case decisions** và raw evidence; không kết luận “chất lượng tốt hơn” chỉ từ backlog giảm.

## 21. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gộp mọi `FAIL`, `PENDING`, `CHECK_ERROR` vào một error topic với nhãn `invalid=true`. | Không biết dữ liệu thực sự sai hay validator đang lỗi. | Tách evaluation state, confirmed/suspected, route class và reasons. |
| Chỉ gửi exception message, không raw provenance. | Không tìm lại được record/snapshot gốc. | Broker coordinates + raw ref/digest + rule/policy evidence. |
| Đưa nguyên payload có PII/secret vào quarantine topic. | Rò rỉ dữ liệu qua Kafka/logs/dashboard. | Opaque refs, ACL, encryption, classification, retention. |
| Dùng Kafka offset làm business event ID. | Replay/cross-topic làm case trùng hoặc gộp sai. | Logical key theo tenant/source/event/revision; offset làm provenance. |
| Dùng `event_id` không có tenant/source namespace. | Cross-tenant false duplicate và mất dữ liệu. | Namespace tin cậy trong key và access checks. |
| Unparseable event được gán business key `UNKNOWN`. | Nhiều poison messages bị gộp một case. | Physical receipt identity/technical DLQ. |
| Dedupe bằng raw JSON string. | Field order/whitespace làm false conflict. | Canonical semantics + versioned fingerprint; raw hash riêng. |
| Dedupe bằng hash payload mà không có operation ID. | Hai thanh toán thật giống giá trị bị gộp. | Stable business operation key/ledger. |
| Same key/revision, hash khác nhưng `ON CONFLICT DO NOTHING`. | Che key–payload conflict. | So fingerprint/identity, quarantine và giữ hai evidence refs. |
| Mỗi consumer retry tạo `UUID.randomUUID()` mới cho case. | Poison message sinh hàng nghìn cases. | Deterministic case key và unique constraint. |
| Commit offset trước khi quarantine state durable. | Crash làm mất sự kiện. | Atomic Kafka transaction hoặc durable intake/outbox trước offset commit. |
| Sau DB commit nhưng offset fail, không có idempotency. | Redelivery sinh record và side effect lặp. | Receipt/case/outbox/consumer dedupe theo đúng grain. |
| Coi Kafka transaction bao phủ PostgreSQL/HTTP. | Không có atomicity xuyên hệ thống. | Chỉ nêu guarantee trong Kafka domain, có outbox/reconciliation ngoài. |
| Quarantine topic được tạo nhưng không ai review. | Backlog vô hạn, không thực sự phục hồi dữ liệu. | Case owner, SLA, state machine, escalation. |
| Auto-release case sau 24 giờ. | Dữ liệu nghi ngờ lọt production. | Hết hạn → escalation, revalidation bắt buộc. |
| Chạy lại một rule đã PASS rồi xóa finding lịch sử. | Không audit được tại sao từng bị giữ. | Immutable evaluation/version và lifecycle audit. |
| Coi một rule PASS là mọi mandatory rule PASS. | Record được thả khi checker khác chưa chạy. | Expected rule manifest, detect MISSING_RESULT. |
| Gộp optional checker outage vào confirmed data invalid. | False rejects, số liệu chất lượng sai. | Technical hold/measurement error riêng. |
| Coi watermark đủ chứng minh source complete. | Nguồn mất hoàn toàn không bị phát hiện. | Expected source manifests/heartbeat/offset controls. |
| Cho late parent thành orphan confirmed ngay. | False quarantine/reject khi dữ liệu đến trong grace. | PENDING_DEPENDENCY, time-window policy và recheck. |
| Hết grace thì luôn coi parent chắc chắn thiếu. | Nếu parent source incomplete, kết luận quá sớm. | Kiểm source completeness và validity as-of. |
| Chỉ đếm rule failures trong quarantine làm event count. | Một event FAIL ba rule bị tính ba lần. | COUNT distinct case/logical event identities. |
| Đếm `offset` độc lập topic/partition. | Nhiều broker records khác nhau bị gộp. | Composite broker coordinate. |
| Dùng incident key mới khi retry outbox. | Duplicate notifications/reviews. | Stable outbox_event_id từ case/evaluation/event type. |
| Xem `published_at` ở outbox là proof downstream effect. | Consumer có thể fail hoặc áp dụng lặp. | Consumer inbox/business effect ledger và reconciliation. |
| Sửa source payload trong raw archive để “sạch”. | Mất provenance, không tái lập lỗi. | Lưu correction revision mới, raw gốc bất biến theo policy. |
| Reprocess lại cùng business operation nhưng token mới. | Double capture/email. | Stable operation idempotency key, provider reconciliation. |
| Không kiểm suppression khi release. | Khôi phục dữ liệu bị yêu cầu xóa. | Recheck privacy/security trước publish/replay. |
| Có 0 quarantine cases thì báo 0% lỗi. | Source hoặc validator có thể biến mất. | Source coverage/mandatory evaluation coverage riêng. |
| Metric theo `ingested_at` dùng làm business-date KPI. | Backfill chuyển sự kiện kỳ cũ sang hôm nay. | Event-time/business period theo contract và as-of. |
| Reviewer được sửa trực tiếp case_state và xóa audit. | Không giải trình được, có thể bypass hard gate. | Authorization, state transition, immutable audit, approval. |
| Dùng cùng ACL cho topic chính và topic lỗi không xét loại dữ liệu. | Topic lỗi có payload nhạy cảm hơn. | Separate ACL, raw store, classification và tối thiểu hóa. |
| Coi SHA-256 của email là anonymous. | Có thể dò từ tập giá trị nhỏ. | Bảo vệ digest/opaque IDs, cân nhắc HMAC và retention. |

## 22. Bộ ca kiểm thử ranh giới

Các ca dưới đây nên được tự động hóa ở ba tầng: **unit policy engine**, **integration database/Kafka**, và **end-to-end business outcomes**. Không chỉ assert “message đã được ACK”.

| Ca | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Event đạt tất cả mandatory checks. | ACCEPT, đi staging; product gate vẫn độc lập. |
| T02 | Thiếu mô tả tùy chọn, policy cho WARN. | WARN, gắn reason/evidence; không auto-ACCEPT. |
| T03 | Currency ngoài enum, FAIL confirmed HIGH. | REJECT hoặc QUARANTINE theo policy có version. |
| T04 | Ledger rule CHECK_ERROR do timeout. | Technical hold, không confirmed invalid. |
| T05 | Mandatory rule không có dòng result. | MISSING_RESULT/CHECK_ERROR, không suy PASS. |
| T06 | Mandatory rule PENDING vì parent chưa đến. | Hold với deadline/watermark; không final REJECT. |
| T07 | Parent đến trong grace period. | Recheck PASS rồi xử lý lại các mandatory rules. |
| T08 | Parent vẫn thiếu sau deadline nhưng source chưa COMPLETE. | Không tự xác nhận orphan nếu evidence chưa đủ. |
| T09 | Confirmed critical double-charge. | Chặn side effect/report, incident dù tỷ lệ nhỏ. |
| T10 | Critical confirmed và mandatory CHECK_ERROR cùng event. | BLOCKED_WITH_GAPS, giữ mọi finding. |
| T11 | Same event/revision exact retry cùng canonical fingerprint. | Một logical case, không thêm business effect. |
| T12 | Same event/revision khác fingerprint. | KEY_PAYLOAD_CONFLICT, giữ cả hai evidence refs. |
| T13 | Source revision 2 hợp lệ sửa revision 1. | New evaluation/decision version; không overwrite raw. |
| T14 | Revision 1 đến sau current revision 3. | Giữ history, không current rollback. |
| T15 | Tenant A/B cùng `event_id=123`. | Hai identities, ACL cách ly. |
| T16 | Event ID trống khi parser đã xác minh contract. | INVALID_IDENTITY, không dùng một key UNKNOWN chung. |
| T17 | Raw payload không deserialize được nhưng bytes còn. | Technical DLQ với source coordinates/raw ref/digest. |
| T18 | Deserializer ném trước app handler. | Có raw-byte/error-handler route; không drop im lặng. |
| T19 | Raw archive outage lúc parse fail. | Không commit offset trước khi có durable fallback đúng policy. |
| T20 | Quarantine DB transaction rollback. | Source chưa ACK/offset chưa commit, retry an toàn. |
| T21 | DB commit thành công nhưng offset commit fail. | Broker redeliver, case/outbox không nhân. |
| T22 | Kafka output transaction abort. | Không đưa aborted quarantine event thành committed output. |
| T23 | Kafka transaction commit Kafka output+offset, external DB write fail. | Không suy DB được atomic; có reconciliation/compensation. |
| T24 | Publisher Kafka gửi xong crash trước mark delivered. | Outbox retry ổn định, downstream dedupe. |
| T25 | Quarantine routing event ID bị đổi mỗi retry. | Test phát hiện duplicate case/notification, policy fail. |
| T26 | Một physical broker record được xử lý ba attempts. | Một receipt, ba attempts, một case logic. |
| T27 | Producer redeliver cùng event ở offset mới. | Hai receipts, cùng logical case nếu key tin cậy. |
| T28 | Event replay qua topic mới, giữ source event ID. | Logical case liên kết được, không dựa offset. |
| T29 | Topic bị xóa/tạo lại và offset 501 tái sử dụng. | Phân biệt topic generation. |
| T30 | Hai partitions đều có offset 501. | Composite coordinates khác, không dedupe nhầm. |
| T31 | Canonical JSON fields đổi thứ tự. | Same canonical fingerprint khi semantics giống. |
| T32 | Currency VND và USD cùng amount. | Fingerprints khác; không gộp business event. |
| T33 | Canonicalization v1/v2 hash khác. | Không kết luận conflict chỉ từ hai version hashes. |
| T34 | Raw hash khác nhưng canonical fingerprint giống. | Có thể cùng semantic payload; vẫn audit raw attempts. |
| T35 | Source clock skew, ingest time khác event time. | Không đổi business key, xem time quality riêng. |
| T36 | Window chưa chốt, event đến trễ trong grace. | Xử lý theo window, không quarantine vĩnh viễn. |
| T37 | Late event sau final publish. | Versioned restatement, giữ deadline SLA cũ. |
| T38 | Source im lặng, quarantine count = 0. | MISSING_MANIFEST/PENDING theo expected source grid. |
| T39 | Source COMPLETE manifest expected=0. | COMPLETE_ZERO, không coi thiếu vì raw empty. |
| T40 | Rule registry thiếu mandatory check. | INVALID_POLICY/config validation, không coi ACCEPT. |
| T41 | Rule outcome NOT_APPLICABLE không được policy cho. | INVALID_APPLICABILITY/CHECK_ERROR/HOLD. |
| T42 | Một event có ba rule FAIL. | Ba findings nhưng một logical case/event. |
| T43 | Một case được revalidated bốn lần. | Bốn evaluations, một case; lịch sử còn nguyên. |
| T44 | Quarantine topic nhận envelope chứa token/email. | Schema/security gate chặn hoặc redact, không publish rộng. |
| T45 | Kafka key chứa email khách. | Security test phát hiện PII leak, dùng opaque key. |
| T46 | Raw SHA-256 hoặc evidence ref bị đổi ở cùng receipt. | Integrity/identity conflict, không DO NOTHING im lặng. |
| T47 | Case past_due sau SLA. | Escalate, không auto-RELEASED. |
| T48 | Reviewer muốn bỏ mandatory rule chưa chạy. | Từ chối hoặc exception policy được duyệt hợp lệ; không bypass. |
| T49 | Correction đến, case còn CHECK_ERROR ở rule khác. | Không release cho đến khi mandatory coverage đủ. |
| T50 | Privacy suppression duyệt sau QUARANTINE. | Recheck và chặn release/replay trái quyền. |
| T51 | Outbox event bị redeliver tới consumer. | Consumer inbox/idempotent processing, không side effect lặp. |
| T52 | Payment provider timeout sau capture. | UNKNOWN_EFFECT, đối soát; không dùng token mới. |
| T53 | Business operation xuất hiện qua hai event IDs khác. | Effect ledger khóa theo operation, chặn duplicate capture. |
| T54 | 100 physical retries tạo 100 quarantine cases. | Test FAIL; phải một case với nhiều attempts. |
| T55 | Metrics chỉ đo quarantine topic, thiếu denominator ACCEPT. | Quarantine rate UNKNOWN, không tự 100%/0%. |
| T56 | CHECK_ERROR tăng khiến confirmed invalid giảm. | Không tuyên bố chất lượng tăng, báo measurement outage. |
| T57 | Backlog case giảm do policy bị tắt. | Policy version audit và backtest phát hiện drift. |
| T58 | Outbox lag tăng, cases vẫn mở thành công. | Alert publisher/broker availability. |
| T59 | Reviewer xem case thuộc tenant khác. | Access denied, audit attempt. |
| T60 | Erasure request và backfill từ raw cũ. | Không tái xuất dữ liệu bị suppression. |

### 22.1. Bốn kịch bản concurrency/crash cần diễn tập

**Kịch bản A — cùng logical event ở hai broker offsets**

~~~text
Producer gửi E-1001/rev1 ở offset501.
Consumer ghi quarantine case, ACK nhưng producer gửi lại
E-1001/rev1 ở offset502.

EXPECTED:
  raw receipts = 2
  logical case keys = 1
  case-to-receipt links = 2
  CASE_OPENED routing event logical IDs = 1
  business side effects = 0
~~~

**Kịch bản B — DB đã commit nhưng Kafka offset chưa commit**

~~~text
Consumer đọc p2/offset501.
DB transaction (receipt+case+outbox) COMMIT.
Process crash trước Kafka source offset commit.
Restart đọc lại p2/offset501.

EXPECTED:
  không nhân case/evaluation/outbox cùng version
  receipt checksum/identity được so lại
  retry attempt có thể tăng
  nguồn tiếp tục xử lý sau durable acknowledgment
~~~

**Kịch bản C — một event cùng key nhưng payload thay đổi**

~~~text
First receipt: E-1001/rev1, fingerprint F1.
Second receipt: E-1001/rev1, fingerprint F2.
F1 != F2, cùng canonicalization version.

EXPECTED:
  KEY_PAYLOAD_CONFLICT evidence
  không overwrite F1 trong audit
  case OPEN/UNDER_REVIEW
  không release từ F2 chỉ vì arrived_at mới hơn
~~~

**Kịch bản D — external effect không rõ trạng thái**

~~~text
Business operation PAY-1001 được gửi tới provider.
Provider có thể đã capture; HTTP response timeout.
Quarantine/retry processor nhận lại cùng event.

EXPECTED:
  operation ledger = UNKNOWN_EFFECT
  không CAPTURE bằng token mới
  reconcile bằng provider reference/operation ID
  có incident nếu vượt SLA
~~~

### 22.2. Các bất biến cần assert

\[
\#\text{quarantine logical cases}
\le \#\text{distinct logical event identities evaluated}
\]

trong cùng **case scope/policy**, trừ khi policy cố tình cho nhiều loại case độc lập theo một event (khi đó phải định nghĩa lại grain).

\[
\#\text{physical routing attempts}
\ge \#\text{logical routing events}
\]

trong cửa sổ đã quan sát đủ và nếu mọi logical event từng có ít nhất một attempt. Các bất biến là **điều kiện cần theo grain được xác định**, không thay proof về completeness nguồn.

Một test suite production nên assert: tenant isolation; stable keys; no payload leaks; complete mandatory rule manifest; no side effect duplication; durable case/outbox trước ACK; old/new snapshots có version; rollback/reprocess và privacy gates.

## 23. Bài tập thực hành

### Tình huống A — Thiết kế routing policy cho ba sự kiện

Stream `payments.input.v1` của tenant A có ba sự kiện:

~~~text
E-1001:
  currency = "??"
  rule CURRENCY_DOMAIN = COMPLETE/FAIL/CONFIRMED/HIGH
  rule LEDGER_AMOUNT = COMPLETE/PASS

E-1002:
  customer_id = C-7
  FK lookup NOT_FOUND
  parent watermark chưa qua required event time
  rule FK = PENDING/UNKNOWN

E-1003:
  amount = 500000 VND
  ledger lookup service timeout
  rule LEDGER_AMOUNT = CHECK_ERROR/UNKNOWN/UNVERIFIABLE
~~~

Policy: `CURRENCY_DOMAIN` và `LEDGER_AMOUNT` là mandatory; `FK` là mandatory với dữ liệu có customer ID. Tất cả dữ liệu dùng để quyết định thanh toán phải qua đủ mandatory rules; policy cho phép giữ event để điều tra.

**Yêu cầu:**

1. Đề xuất `evaluation_state`, `handling_action`, `route class` cho từng event.
2. E-1003 có được coi là “amount không chính xác” không? Giải thích.
3. E-1002 có nên bị gắn `CONFIRMED_ORPHAN` ngay không? Cần watermark/evidence gì?
4. Thiết kế tối thiểu 12 trường trong quarantine envelope cho E-1001 mà **không đưa PII thô vào topic**.
5. Nếu E-1001 và E-1003 cùng xuất hiện sau source replay, có được tạo case mới chỉ vì Kafka offsets mới không?
6. Nếu E-1001 currency được sửa thành VND nhưng ledger checker tại lần revalidation đang CHECK_ERROR, có được release không?
7. Một downstream dashboard có thể chấp nhận WARN cho optional note nhưng settlement không cho. Quyền dùng được quyết định ở đâu?

### Tình huống B — Broker offset, raw archive và transaction

Consumer nhận `cluster-primary / payments.input.v1 / partition 2 / offset 501`. Nó ghi thành công một quarantine event vào Kafka output topic, nhưng process crash trước khi commit input offset. Sau restart, nó nhận lại message. Đồng thời một worker khác đang xử lý offset 502 chứa **cùng logical event ID/revision** nhưng payload fingerprint khác.

**Yêu cầu:**

1. Có bao nhiêu physical records và bao nhiêu logical case keys nếu hai offsets có cùng event identity?
2. Vì sao Kafka output đã gửi mà offset chưa commit có thể tạo duplicate quarantine deliveries?
3. Cần khóa nào để không nhân case? Khóa nào để audit từng physical receipt?
4. Tại sao `ON CONFLICT DO NOTHING` không đủ khi fingerprint khác?
5. Giải thích mô hình **Kafka transaction** và mô hình **DB inbox/outbox**; giới hạn atomicity ở đâu?
6. Nếu raw archive mất kết nối ngay trước khi có durable raw ref, có được ACK nguồn theo quarantine protocol không?
7. Nêu sáu assertion cho integration test chạy nhiều consumer/publisher đồng thời.

### Tình huống C — Bằng chứng và privacy

Một exception đến từ parser ghi:

~~~text
Could not decode customer email, card number, and token in payload...
~~~

Một nhóm phát triển muốn sao chép nguyên message vào topic `company.shared.errors` để debug. Topic có retention 90 ngày và quyền đọc rộng. Một reviewer muốn thả record vì đã “sửa regex”.

**Yêu cầu:**

1. Chỉ ra ít nhất năm rủi ro về bảo mật, provenance hoặc tính đúng đắn.
2. Thiết kế envelope an toàn cho sự kiện chưa parse được logical ID.
3. Đề xuất nơi lưu raw bytes và cách kiểm integrity.
4. Có nên tạo logical event key `UNKNOWN` cho mọi parser failure không?
5. “Đã sửa regex” có đủ điều kiện release không? Những checks nào phải chạy lại?
6. Nếu có yêu cầu xóa dữ liệu hợp lệ trước replay, phải xử lý raw, quarantine, logs/backups và downstream ra sao theo policy?
7. Phân biệt `raw SHA-256` và `canonical fingerprint` trong việc điều tra.

### Tình huống D — Đo tỷ lệ quarantine đúng mẫu số

Một cửa sổ nhận 10.000 physical receipts và phân loại được 100 exact retries. Có 9.900 logical events đã thấy, với các quyết định:

| Decision/state | Count |
| --- | ---: |
| ACCEPT | 9.600 |
| WARN (usage cho phép) | 100 |
| REJECT | 80 |
| BUSINESS QUARANTINE | 60 |
| TECHNICAL HOLD/CHECK_ERROR | 40 |
| PENDING | 20 |

Manifest kỳ vọng 10.000 logical IDs. Một case trong 60 business quarantine có confirmed double-charge.

**Yêu cầu:**

1. Tính observed keyset coverage và usable coverage trên expected logical IDs.
2. Tính business quarantine rate và technical hold rate trên logical events đã thấy.
3. Vì sao không gộp CHECK_ERROR vào confirmed invalid rate?
4. Nếu 40 technical holds được xác minh PASS, 20 pending PASS, 30 business quarantine sửa xong, 100 missing IDs backfill vào ACCEPT, tính counts sau phục hồi.
5. Có được công bố final settlement report nếu còn 80 REJECT, 30 QUARANTINE và một critical double-charge chưa giải quyết?
6. Nếu source mất hoàn toàn mà quarantine count = 0, dashboard phải dựa vào đâu để nhận biết?
7. Nếu consumer bị crash và retry 50 lần cùng một event, metric nào tăng và metric nào không được tăng theo 50?

### Tình huống E — Xây dựng giải pháp streaming thực tế

Một nền tảng có nhiều tenants, hơn 10 source streams, vài topic được compact, một số external validators có outage, và consumer có thể trigger email hoặc thanh toán. Dữ liệu có PII; đội vận hành phải xử lý cases theo SLA và hỗ trợ backfill.

**Yêu cầu:**

1. Chọn identity keys cho **physical receipt, logical event, business operation, quarantine case, evaluation, routing outbox**.
2. Chọn các topics/streams phù hợp cho `BUSINESS_QUARANTINE`, `TECHNICAL_HOLD`, `PARSE_DLQ`, `PENDING_DEPENDENCY` và `REJECT_AUDIT`.
3. Thiết kế **transaction/offset commit boundary** khi cần PostgreSQL case store và Kafka quarantine topic.
4. Liệt kê mandatory envelope/evidence fields để revalidate được mà không expose raw secrets.
5. Thiết kế state machine, reviewer/approver rights và quy trình release có version.
6. Định nghĩa mười metrics cùng mẫu số hoặc đơn vị, chỉ rõ khác biệt **physical attempts** và **logical cases**.
7. Mô tả xử lý late parent trước và sau grace/watermark, cùng source manifest.
8. Đề xuất ít nhất tám failure/crash/security test cases.
9. Giải thích cách ngăn double-charge nếu hai Kafka events khác ID cùng một business operation.
10. Lập phương án đáp ứng privacy erasure và retention cho raw archive, quarantine, backups và downstream.

## 24. Gợi ý đáp án và cách đối chiếu

### Đáp án A — Routing theo bằng chứng

1. E-1001 có **confirmed currency FAIL**; theo policy có thể `QUARANTINE/COMPLETE` (business quarantine) hoặc `REJECT/COMPLETE`, không phát hành. E-1002 là `PENDING/UNKNOWN`, route pending hold với parent key, watermark/deadline. E-1003 là `CHECK_ERROR/UNKNOWN`, technical hold/quarantine, không đếm confirmed invalid amount.
2. **Không.** Timeout ledger checker là mất khả năng đo, chưa chứng minh giá trị đúng hoặc sai. Cần retry/khôi phục nguồn tham chiếu có căn cứ.
3. **Không ngay.** Phải biết parent source readiness/watermark, allowed grace, valid time và completeness; khi quá hạn vẫn cần xác minh source đã đủ để kết luận.
4. Ví dụ `quarantine_event_id`, `case_id`, `tenant/source`, `source_event_id/revision`, `broker cluster/topic/partition/offset`, `raw_object_ref`, `raw_sha256`, `canonical_fingerprint/version`, `event_time`, `policy/rule_version`, `outcome/evidence_state`, `reason_code/field_path`, `owner/SLA` và `access_scope`.
5. Không tạo case nghiệp vụ mới nếu logical key/revision/policy giữ nguyên; raw receipt/attempt có thể khác. Nếu fingerprint mâu thuẫn, thêm **conflict evidence** vào case chứ không overwrite.
6. **Không.** Ledger mandatory CHECK_ERROR nghĩa là chưa hoàn tất; cần revalidate và kiểm permission/gates trước release.
7. **Data contract/policy theo intended usage** và product gate, không phải warning flag chung. WARN có thể được phép ở analytics nhưng bị chặn trong settlement.

### Đáp án B — Crash và idempotency

1. Có **hai physical broker records** (offset501/502) và **một logical case identity** theo `(tenant,source,event ID,revision,policy)` nếu khóa tin cậy. Xung đột fingerprint phải tạo finding riêng.
2. Send đã thành công nhưng input offset chưa commit, broker giao lại message; ứng dụng có thể publish thêm cùng event nếu không dùng transaction hoặc stable routing ID.
3. Case key theo business identity/revision/policy; physical receipt key theo cluster/topic generation/topic/partition/offset; processing attempt ID riêng cho mỗi lần chạy.
4. Vì cùng key nhưng body khác là `KEY_PAYLOAD_CONFLICT`, không phải exact retry. Phải đọc row cũ dưới transaction/lock và so fingerprint/identity.
5. Kafka transaction có thể atomically commit Kafka outputs và offsets **trong Kafka domain**; không tự bao phủ DB/external API. DB inbox/outbox ghi receipt/case/decision/outbox cùng Postgres transaction rồi commit input offset sau durable intake; Kafka publisher có thể redeliver nhưng consumer phải idempotent.
6. **Không**, nếu reliability contract yêu cầu raw/evidence durable trước offset commit và không có fallback bền vững. Retry/pause/escalate.
7. Ví dụ: một case logical; hai physical receipt links; case fingerprint conflict không bị xóa; outbox event ID ổn định; không có unauthorized release; no duplicate external operation; source offset không advance trước durable state; logs không lộ PII.

### Đáp án C — Bằng chứng an toàn

1. Rủi ro: rò email/card/token; topic ACL quá rộng; retention không đúng; exception text không ổn định; thiếu rule/schema version; thiếu raw coordinates; người sửa regex bỏ mandatory checks; log/backup sao chép dữ liệu.
2. Khi chưa parse được event ID: dùng physical broker identity + stable technical case ID, `parse_state=UNPARSEABLE`, raw ref/digest/byte length, parser/schema version, error code, observed time, access scope, retention, owner và evaluation state. **Không tự gán business ID giả**.
3. Raw bytes lưu encrypted access-controlled archive có object version/opaque ref, so SHA-256 và byte length, audit truy cập; chỉ giữ theo retention hợp lệ.
4. **Không.** Một literal `UNKNOWN` có thể gộp mọi poison message thành một case và gây mất bằng chứng.
5. **Không.** Cần parse đúng schema/contract, xác định logical identity, chạy mandatory rules, revalidate source/reference/permissions và product gate; ghi decision version mới.
6. Áp governance erasure/suppression theo phạm vi có hiệu lực, xử lý raw archive, quarantine, logs, backups/downstream phù hợp; không để replay đưa dữ liệu cấm trở lại.
7. Raw SHA-256 so **bytes**; canonical fingerprint so **business semantics** theo canonicalization version. Hai JSON có bytes khác có thể cùng semantics và ngược lại.

### Đáp án D — Đúng mẫu số

1. Observed keyset coverage `9.900/10.000 = 99%`. Usable coverage `(9.600+100)/10.000 = 97%`.
2. Business quarantine rate `60/9.900 ≈ 0,606%`. Technical hold rate `40/9.900 ≈ 0,404%`.
3. `CHECK_ERROR` nói về **khả năng xác minh**, không phải bằng chứng data value FAIL. Phải báo riêng mandatory evaluation coverage/outage.
4. Sau phục hồi: `ACCEPT=9.790`, `WARN=100`, `REJECT=80`, `QUARANTINE=30`, technical hold/pending = 0, tổng observed = **10.000**.
5. **Không**, nếu product cần toàn bộ expected payments usable hoặc critical double-charge chưa được xử lý; hard gate độc lập tổng rates.
6. Dựa vào expected source registry, manifest/heartbeat, watermark, offset progress và deadline; không chỉ đếm quarantine topic.
7. **Processing attempt count** và có thể retry-lag tăng; **logical event count/case count/confirmed invalid record count** không được nhân theo 50. Nếu broker đã tạo nhiều physical offsets, physical receipt count có thể tăng nhưng vẫn cùng logical event.

### Đáp án E — Kiến trúc tổng thể

1. Physical key `(cluster,topic generation,topic,partition,offset)`; logical key `(tenant,source,event_id,source_revision)`; operation key `(tenant,operation_type,business_operation_id)`; case key thêm `policy_version` hoặc physical fallback khi unparseable; evaluation key theo `event/snapshot/policy/evaluation version`; outbox ID theo `case/evaluation/event type`.
2. Các route class tách business quarantine, technical hold, parse DLQ, pending dependency và reject audit theo ACL/retention/policy. Tên topic cụ thể là cấu hình, không nên hardcode không qua governance.
3. Transaction Postgres lưu receipt, case, findings, audit và outbox cùng nhau; commit Kafka offset sau durable intake. Publisher có thể gửi lại; downstream inbox và operation ledger idempotent. Hoặc Kafka transaction cho Kafka-native route, không suy bao phủ DB/external API.
4. Identity, broker coordinates, raw archive ref/digest, canonicalization version/fingerprint, source snapshot, rule/policy version, outcomes/evidence confidence, timestamps, reason codes/evidence refs, classification, access scope, retention, owner/SLA và lifecycle.
5. OPEN → HOLD/REVIEW/CORRECTION → REVALIDATING → RELEASED hoặc REJECTED/ERASED, không auto-release; phê duyệt theo severity/usage, audit và new decision version.
6. Ví dụ source receipts, logical evaluated count, mandatory coverage, business quarantine rate, confirmed invalid rate, checker error rate, pending age, open cases, review overdue, outbox lag, missing required sources, critical duplicate effects. Phân biệt **attempts ≠ physical records ≠ logical cases ≠ business operations**.
7. Parent chưa qua watermark/grace → PENDING; đến trong grace → revalidate; quá grace cần kiểm nguồn COMPLETE trước confirmed orphan; sau final publish tạo restatement/version mới, giữ SLA cũ.
8. Ví dụ parse fail, archive outage, DB commit/offset fail, Kafka transaction abort, payload conflict, duplicate source events, missing source manifest, checker timeout, late event, erasure, outbox redelivery, provider timeout, ACL/PII leak.
9. Dùng operation ledger unique key và idempotency token ổn định ở provider, không chỉ event ID/outbox ID. Provider timeout → `UNKNOWN_EFFECT`/reconciliation.
10. Encryption, ACL, data classification, opaque refs, audit, retention by asset, privacy suppression/erasure propagation, backup/downstream handling và không tự giữ hash PII vô hạn.

## 25. Checklist triển khai luồng cách ly

### Contract và evidence

- [ ] Có expected stream/source registry và rule manifest theo asset, tenant và policy version.
- [ ] Phân biệt `FAIL` đã xác nhận, `PENDING`, `CHECK_ERROR`, suspected failure và `NOT_APPLICABLE`.
- [ ] Bảo toàn source broker coordinates **đủ namespace** và stable logical event/revision nếu parse được.
- [ ] Lưu raw payload bằng **opaque reference** có integrity digest và retention hợp lệ.
- [ ] Có canonical fingerprint với version để phân biệt exact retry và key-payload conflict.
- [ ] Envelope chứa rule ID/version, outcome, evidence state, severity, reason codes, source snapshot/as-of.
- [ ] Có owner, review SLA, access scope, classification và lifecycle state.
- [ ] Không chứa PII/token/secret trong Kafka keys/headers/record value hoặc metric labels không được phép.

### Routing và reliability

- [ ] Phân luồng business quarantine, technical hold, parse DLQ, pending và reject audit theo contract.
- [ ] Không commit source offset trước khi event được xử lý hoặc giữ bền vững theo reliability protocol.
- [ ] Đã chọn rõ Kafka transaction **hoặc** DB inbox/outbox/reconciliation, không mặc định atomicity liên hệ thống.
- [ ] Case ID, evaluation ID và outbox ID ổn định qua retry theo đúng grain.
- [ ] Raw receipt/processing attempts được lưu tách biệt khỏi logical cases.
- [ ] Có unique constraints/transaction/compare fingerprint, không chỉ `ON CONFLICT DO NOTHING`.
- [ ] Có bounded retry, backoff, poison message strategy và backpressure per source/tenant.
- [ ] External business effects có operation idempotency và `UNKNOWN_EFFECT` reconciliation.
- [ ] Đã kiểm source im lặng, missing manifest/heartbeat/watermark, không chỉ events đã xuất hiện.

### Review, revalidate và phát hành

- [ ] Mỗi case có reviewer/owner và đường sửa hoặc rejection rõ ràng.
- [ ] Không auto-release vì hết SLA; quá hạn → escalation.
- [ ] Correction có nguồn/lineage/revision; raw và evaluation cũ được giữ theo policy.
- [ ] Revalidation chạy đủ mandatory rules trên snapshot/policy version có thể tái lập.
- [ ] `CHECK_ERROR/PENDING` chưa được xem là PASS trong release.
- [ ] Privacy/security/consent/critical gates được kiểm lại trước publish.
- [ ] Release có approval, audit, stable outbox event ID và downstream idempotency.
- [ ] Late event/replay có version mới và không sửa historical timeliness một cách âm thầm.

### Monitoring và kiểm thử

- [ ] Metrics có numerator/denominator/grain rõ: physical receipts, processing attempts, logical events, cases, business operations.
- [ ] Dashboard có mandatory evaluation coverage và expected source completeness.
- [ ] Alert critical incidents, checksum/payload conflicts, outbox lag, checker outage, pending age và SLA overdue.
- [ ] Đã chạy crash/rebalance/transaction rollback/offset redelivery tests.
- [ ] Đã thử multi-tenant isolation, parsing failure, raw archive outage và topic generation reuse.
- [ ] Đã kiểm PII không rò qua DLQ/logs/tracing và erasure không bị replay vô hiệu.
- [ ] Có runbook cho rollback, incident response, correction, reconciliation và evidence export an toàn.

## Ghi nhớ

- **Quarantine stream không phải topic “ném lỗi cho xong”.** Nó là một **quyết định không cho dữ liệu đi tiếp** kèm evidence, owner, SLA, vòng đời và khả năng kiểm tra lại.
- **Bằng chứng đủ** cần nhiều lớp: broker provenance, raw integrity, logical identity, rule/source snapshot, policy decision, audit và quyền sử dụng. Exception text một mình không đủ.
- **CHECK_ERROR/PENDING không phải confirmed data FAIL**, nhưng cũng không được coi PASS để release. Một confirmed critical violation có thể chặn độc lập tỷ lệ đạt cao.
- **Tách physical receipt, processing attempt, logical event, quarantine case và business operation** để không nhân lỗi do retry hoặc bỏ sót side effect thật.
- **Commit offset sau durable handling theo protocol rõ ràng.** Kafka transaction có phạm vi Kafka; PostgreSQL/outbox và external API cần idempotency và reconciliation riêng.
- **Envelope an toàn không broadcast PII/raw secrets**. Giữ opaque raw/evidence refs với ACL, retention, integrity và privacy suppression.
- **Parent đến muộn, watermark và source outage có semantics khác nhau**. Không xác nhận orphan khi chưa đủ source evidence; giữ timeliness lịch sử khi correction đến muộn.
- **Release phải là quyết định mới sau mandatory revalidation**, có approval/permission và audit. Không sửa `case_state` cho đẹp hoặc auto-thả khi quá hạn.
- Trong `DATA_QUALITY`, luồng cách ly giúp kiểm soát đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, để pipeline tiếp tục an toàn mà không làm mất dữ liệu lỗi hoặc nhân bản tác động nghiệp vụ.
