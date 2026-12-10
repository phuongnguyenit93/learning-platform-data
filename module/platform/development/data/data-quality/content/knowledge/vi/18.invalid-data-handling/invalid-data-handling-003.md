# Lưu dữ liệu lỗi cùng nguyên nhân và nguồn phát sinh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bản ghi đầu vào**, **bản ghi lỗi**, **một lần phát hiện lỗi**, **mã nguyên nhân**, **bằng chứng**, **nguồn phát sinh** và **trạng thái xử lý**; hiểu vì sao một record có thể vi phạm nhiều quy tắc đồng thời.
2. Thiết kế mô hình lưu vết có thể trả lời: *Bản ghi nào? Từ nguồn/batch/file/topic/offset nào? Được nhận và kiểm tra lúc nào? Bản gốc ở đâu? Quy tắc/version nào kết luận lỗi? Vì sao? Ai và khi nào đã xử lý?*
3. Giữ **dữ liệu gốc bất biến hoặc có lịch sử không sửa đè**, lưu **con trỏ bằng chứng có kiểm soát quyền** thay vì sao chép dữ liệu nhạy cảm vào bảng lỗi và log.
4. Xây dựng **taxonomy nguyên nhân**, phân biệt **lỗi dữ liệu đã xác minh**, **bất thường cần review**, **thiếu dữ liệu nguồn tham chiếu** và **lỗi thực thi kiểm tra**.
5. Thiết kế **quarantine/dead-letter** an toàn, khóa định danh/idempotency, ghi nhận nhiều lỗi một record, vòng đời triage → remediation → re-evaluation → release hoặc đóng không sửa; kiểm soát retry, reprocessing và không mất lineage.
6. Thực hành **PostgreSQL** để tạo bảng nguồn, bản ghi bị cách ly, phát hiện lỗi, lịch sử trạng thái và các truy vấn truy xuất nguyên nhân, nhóm sự cố, chỉ số, đối soát.
7. Thực hành **Java 17+** để kiểm tra một record có nhiều vấn đề, phát sinh **structured findings** và truyền lineage đầy đủ cho tầng lưu trữ, không tự “sửa” record gốc.
8. Xây dựng **kiểm thử, giám sát, chính sách lưu giữ, phân quyền, khả năng tái hiện và xử lý sự cố** cho pipeline DATA_QUALITY.

**Bối cảnh:** Bài thuộc chương **Xử lý dữ liệu lỗi** của module **DATA_QUALITY**. Module hướng tới đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học dùng data profiling, quy tắc/chỉ số, SQL/Java, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline. Chủ đề trực tiếp ở đây là **lưu dữ liệu lỗi kèm nguyên nhân và nguồn phát sinh**, để một kết luận DQ có thể điều tra và khắc phục, chứ không phải chỉ tăng một bộ đếm “invalid rows”.

> **Nguyên tắc vận hành:** *Giữ dấu vết bản gốc; lưu lý do có cấu trúc; truy ngược được đến nguồn; xử lý bằng phiên bản mới; không coi lỗi kiểm tra hoặc thiếu nguồn tham chiếu là lỗi của người dùng.*

## 1. Tình huống: 10.000 đơn nhập từ đối tác có 120 bản ghi bị loại

Một đối tác cung cấp file CSV bán hàng hàng đêm. Pipeline nhận:

```text
source_system = partner_portal
source_batch_id = ingest-20261209-001
source_object = restricted://raw/partner/2026-12-09/orders.csv
object_checksum_sha256 = <digest do kho lưu trữ tính>
received_at = 2026-12-10T01:05:00+07:00
expected_logical_records = 10.000
```

Một dòng CSV (giả lập) có thể là:

```csv
order_id,customer_id,country,currency,quantity,unit_price_minor,total_minor,event_at
ORD-0009,,VN,VND,3,100000,500000,2026-12-09T22:00:00+07:00
```

Từng số có thể parse thành công, nhưng với hợp đồng **`total_minor = quantity × unit_price_minor`**, dòng này có chênh lệch **200.000** đơn vị nhỏ nhất. Trường `customer_id` đang rỗng và được giả định là bắt buộc, vì vậy cùng một dòng có **hai lỗi độc lập**.

Hệ thống xuất ra:

```text
total_received_records = 10.000
passed_records         = 9.880
quarantined_records    = 120
failed_rule_findings   = 185
```

**Vì sao 185 findings nhiều hơn 120 records?** Một bản ghi có thể vi phạm từ hai rule trở lên, ví dụ `MISSING_CUSTOMER_ID` và `AMOUNT_MISMATCH`. **Đếm record bị ảnh hưởng khác đếm số lần vi phạm quy tắc.**

Nếu chỉ lưu:

```text
invalid_count = 120
error = "bad data"
```

thì không trả lời được: **120 dòng nào**, thuộc file/version nào, vi phạm rule nào, nguyên nhân đến từ **dữ liệu nguồn hay mã chuyển đổi**, đã được sửa chưa, và lúc chạy lại phải lấy **bản gốc nào**. Một lần sửa nhầm có thể khiến 120 dòng bị xóa không dấu vết hoặc nạp trùng.

### 1.1. Một bản ghi, nhiều khái niệm khác nhau

| Đối tượng | Ví dụ | Vai trò |
| --- | --- | --- |
| **Raw record** | Dòng vật lý số 10 (tính cả header) của CSV | Bằng chứng đầu vào trước chuẩn hóa |
| **Logical record key** | `partner_portal/ORD-0009` | Thực thể nghiệp vụ mà pipeline muốn tạo |
| **Source record identity** | `batch_id + object checksum + logical line ordinal` | Định vị chính xác một bản ghi nguồn trong snapshot |
| **Record version** | `ORD-0009@source-batch-001` | Phiên bản nội dung tại lần nhận |
| **Validation run** | `dq-run-20261210-v1` | Lần đánh giá với rule/policy snapshot |
| **Finding** | `DQ.ORDER.AMOUNT_MISMATCH` | Một kết luận về một rule cụ thể |
| **Evidence** | `expected=300000, actual=500000, delta=200000` | Giải thích vì sao rule FAIL |
| **Quarantine case** | `case-q-0009` | Tập hợp vi phạm và cách xử lý record |
| **Remediation decision** | `SOURCE_CORRECTION_REQUIRED` | Quyết định nghiệp vụ có người chịu trách nhiệm |
| **Re-evaluation** | `dq-run-20261211-v2` | Kiểm tra lại record/snapshot mới, có lịch sử |

**Không đồng nhất ID:** `order_id` do đối tác phát có thể trùng, rỗng, thay đổi hoặc bị nhập sai. Vì vậy **không được dùng một mình `order_id` làm khóa duy nhất để lưu lỗi nguồn**. Record phải định vị được bằng **source namespace + batch/partition + vị trí/offset + raw version**, kể cả khi khóa nghiệp vụ đang chính là thứ bị lỗi.

### 1.2. Có thể sai ở nhiều tầng của pipeline

```mermaid
flowchart TD
    A["Source / manifest / raw bytes"] --> B["Capture with source locator"]
    B --> C{"Decode + parse được?"}
    C -->|"Không"| D["RAW_PARSE_FAILURE: raw ref + parser evidence"]
    C -->|"Có"| E["Schema + domain + cross-field checks"]
    E --> F{"Các quy tắc áp dụng đạt?"}
    F -->|"Không"| G["INVALID_RECORD: findings + evidence"]
    F -->|"Có"| H["Reference + reconciliation + distribution checks"]
    H --> I{"Nguồn tham chiếu có sẵn?"}
    I -->|"Không"| J["REFERENCE_NOT_READY: evaluation pending"]
    I -->|"Có"| K["PASS / anomaly candidate / other outcomes"]
    D --> L["Controlled quarantine / review"]
    G --> L
    J --> M["Hold / retry evaluation"]
    K --> N["Publish only under product policy"]
    L --> O["Source correction / reviewed handling"]
    O --> P["New version + re-evaluate"]
    P --> E
```

**Không phải mọi nhánh chờ đều là “invalid data”.** Nếu rule SQL lỗi vì timeout, phải lưu `EVALUATION_ERROR` và retry; nếu source tham chiếu chưa đến cutoff, lưu `REFERENCE_NOT_READY`. Việc ghi chúng chung vào `invalid_count` làm sai KPI chất lượng nguồn.

## 2. Cần lưu những thông tin gì cho một lỗi?

Một bản lỗi có thể cần **bốn lớp thông tin** riêng:

1. **Nguồn gốc (provenance):** file/topic/API, batch/snapshot, partition, offset/line, checksum, tên nguồn và thời điểm.
2. **Nguyên nhân được xác định bởi rule (finding):** `rule_id`, `rule_version`, dimension, observed/expected nếu được phép, comparator, threshold, severity, evidence.
3. **Vòng đời xử lý (case):** trạng thái hiện tại, owner, lịch sử chuyển trạng thái, quyết định reviewer, ticket, SLA.
4. **Đánh giá lại và phát hành (re-evaluation):** phiên bản record đã sửa, run mới, kết quả mới, mapping trước/sau, release scope và downstream impact.

Không nên dồn cả bốn vào một cột văn bản `error_message`:

```text
"Record 9 broken, please fix"
```

Trái lại, tối thiểu nên có cấu trúc:

```json
{
  "record_version_id": "rec-partner-001-line-10-v1",
  "source": {
    "system": "partner_portal",
    "batch_id": "ingest-20261209-001",
    "object_ref": "restricted:raw-file-orders-20261209",
    "line_number": 10,
    "object_checksum_ref": "restricted:sha256-orders-20261209"
  },
  "evaluation": {
    "run_id": "dq-run-20261210-v1",
    "rule_id": "DQ.ORDER.AMOUNT_RECONCILIATION",
    "rule_version": "2.0.0",
    "outcome": "FAIL",
    "reason_code": "AMOUNT_MISMATCH",
    "dimension": "CONSISTENCY"
  },
  "evidence": {
    "currency": "VND",
    "expected_total_minor": "300000",
    "observed_total_minor": "500000",
    "delta_minor": "200000"
  },
  "case": {
    "case_id": "case-q-0009",
    "state": "QUARANTINED",
    "owner": "partner-data-steward"
  }
}
```

**Các giá trị ID/URL ở đây hoàn toàn giả lập.** Tên file, account, email, số điện thoại hoặc dữ liệu cá nhân có thể nhạy cảm trong thực tế. Khi chứa PII, dùng **tham chiếu tới vùng dữ liệu hạn chế quyền** thay vì gửi toàn bộ payload hoặc số tài khoản vào log/error queue công khai.

### 2.1. Các câu hỏi một hệ lưu lỗi phải trả lời được

- Lỗi được phát hiện **trước hay sau** bước chuẩn hóa? Rule chạy trên raw hay canonicalized fields?
- **Lúc nhận**, **lúc sự kiện xảy ra**, **lúc đánh giá** và **cutoff** là những mốc nào?
- File nguồn hoặc message nào có vấn đề? Tái lấy raw có đúng phiên bản byte lúc đó không?
- Một batch có bao nhiêu record lỗi? Bao nhiêu findings? Lỗi nào phổ biến nhất?
- Những record nào đã sửa, những record nào vẫn chờ, và **ai xác nhận**?
- Nếu rule được sửa, có thể **re-run trên cùng raw snapshot** và so hai kết quả không?
- Có đủ dữ liệu để khẳng định lỗi do **producer**, **pipeline transformation**, **reference** hay chỉ là nghi vấn?
- Sau khi sửa, những báo cáo/caches/downstream nào cần thay thế?

## 3. Phân loại nguyên nhân: “lý do kiểm tra thất bại” khác “nguyên nhân gốc”

Hai khái niệm thường bị trộn:

| Loại thông tin | Được biết khi nào? | Ví dụ |
| --- | --- | --- |
| **Rule failure reason** | Khi evaluator có bằng chứng | `AMOUNT_MISMATCH` |
| **Root-cause hypothesis** | Khi bắt đầu điều tra | `POSSIBLE_SOURCE_MAPPING_ERROR` |
| **Verified root cause** | Sau khi điều tra và phê duyệt | `PRODUCER_USED_GROSS_TOTAL_IN_NET_TOTAL_FIELD` |
| **Remediation action** | Sau khi xác định cách xử lý | `REQUEST_SOURCE_CORRECTION` |
| **Final disposition** | Khi đóng case/release | `CORRECTED_AND_REEVALUATED` hoặc `ACCEPTED_AS_VALID` |

**Không được tự coi `AMOUNT_MISMATCH` là bằng chứng đối tác đã nhập sai.** Trong ví dụ, SQL/Java tính tổng có thể thiếu phí vận chuyển, thuế hoặc chính sách giảm giá mới. Khi ấy **rule sai** chứ dữ liệu nguồn không sai. Finding cần lưu bản rule và bằng chứng để điều tra ngược.

### 3.1. Taxonomy nguyên nhân có mã máy đọc được

| Nhóm | Mã nguyên nhân minh họa | Điều kiện/dấu hiệu | Kết luận ban đầu |
| --- | --- | --- | --- |
| Decode | `INVALID_UTF8`, `DECOMPRESSION_FAILED` | Bytes không giải mã theo contract | Raw processing failure; chưa có field chuẩn |
| Parse | `CSV_COLUMN_COUNT_MISMATCH`, `INVALID_TIMESTAMP_LITERAL` | Không parse được row/field | Input malformed |
| Completeness | `REQUIRED_FIELD_MISSING` | Field bắt buộc NULL/blank | Rule FAIL trong scope |
| Validity | `OUT_OF_DOMAIN_CODE`, `INVALID_CURRENCY` | Value ngoài miền hợp lệ hiệu lực | Rule FAIL |
| Consistency | `AMOUNT_MISMATCH`, `STATUS_TIME_CONTRADICTION` | Các field không thỏa quan hệ | Rule FAIL hoặc review theo contract |
| Accuracy | `REFERENCE_VALUE_MISMATCH` | Lệch nguồn chuẩn đã được xác minh | FAIL nếu reference đủ căn cứ |
| Uniqueness | `DUPLICATE_BUSINESS_KEY` | Nhiều record active cùng key/grain | Lỗi cấp nhóm, có thể ảnh hưởng nhiều dòng |
| Timeliness | `LATE_ARRIVAL`, `MISSING_EXPECTED_PERIOD` | Đến sau cutoff hoặc kỳ không có dữ liệu | Lỗi có thể ở batch/partition |
| Referential | `ORPHAN_REFERENCE` | Không tìm thấy key trong reference finalized | FAIL nếu reference thực sự đầy đủ |
| Anomaly | `RARE_COMBINATION_CANDIDATE` | Hiếm theo baseline version | **Chưa kết luận dữ liệu sai** |
| Reference | `REFERENCE_NOT_READY` | Nguồn chuẩn/manifest chưa finalized | Chờ, không tính invalid source |
| Execution | `SQL_TIMEOUT`, `MODEL_NOT_AVAILABLE` | Evaluator thất bại | Retry/incident hạ tầng |
| Unknown | `UNKNOWN_CAUSE` | Chưa đủ chứng cứ | Pending investigation |

**Mã nguyên nhân phải ổn định, có version và owner**. Có thể thêm mã mới khi nhu cầu tăng; không tự đổi nghĩa mã cũ từ “missing value” thành “invalid value” vì dashboard lịch sử và quy trình remediation sẽ bị sai.

### 3.2. Một record vi phạm nhiều rule

Ví dụ `ORD-0009` có:

```text
Finding F1:
  rule = DQ.ORDER.REQUIRED_CUSTOMER_ID@v1
  reason = REQUIRED_FIELD_MISSING
  field_path = $.customer_id

Finding F2:
  rule = DQ.ORDER.AMOUNT_RECONCILIATION@v2
  reason = AMOUNT_MISMATCH
  observed = 500000
  expected = 300000

Quarantine case:
  one record version, one case, two findings
```

**Không tạo hai bản raw khác nhau** chỉ vì có hai lỗi. Raw record version và source locator cần có **một định danh ổn định**; mỗi finding được liên kết vào nó. Nếu cùng rule được đánh giá lại bởi run mới, kết quả thuộc **run mới**, không ghi đè finding cũ.

### 3.3. Severity và disposition không phải một trường

`severity='CRITICAL'` nói mức rủi ro hoặc ưu tiên. `outcome='FAIL'` nói rule không đạt. `case_state='OPEN'` nói tiến độ xử lý. `release_eligibility='BLOCKED'` nói quyền công bố. Những trường này khác nhau:

```text
Rule FAIL, severity=LOW, case=OPEN, release=ALLOWED_WITH_WARNING
Rule FAIL, severity=CRITICAL, case=QUARANTINED, release=BLOCKED
Rule PASS after correction, historical case=RESOLVED, old FAIL kept
Evaluation ERROR, severity=HIGH, case=RETRY_PENDING, not source-invalid
```

**Một rule FAIL nghiêm trọng có thể chặn toàn bộ batch**. Một error record ít ảnh hưởng có thể được quarantine riêng nếu policy cho phép. Không quyết định từ severity hoặc điểm trung bình DQ một cách tự động mà bỏ qua hợp đồng data product.

## 4. Lưu nguồn phát sinh đúng cách: có thể truy ngược tới byte gốc

Tối thiểu source provenance cần lưu cả **đơn vị chứa** và **vị trí record**:

| Loại nguồn | Con trỏ nguồn phù hợp | Cần lưu thêm |
| --- | --- | --- |
| CSV/JSONL trong object store | `bucket/key + object version/ETag + line/byte range` | Checksum, encoding, compression, header/schema, batch |
| Kafka/event stream | `cluster/topic/partition/offset` | Event key, message timestamp, producer metadata, retention/source snapshot |
| Database CDC | `source_db/table + commit LSN/SCN + row/change identity` | Schema version, transaction/change type, snapshot/watermark |
| HTTP/API | `provider + request_id + response/item ordinal` | Request time, response version/idempotency key, raw response ref |
| RDBMS batch snapshot | `snapshot_id + primary key + version/recorded time` | Transaction snapshot/watermark, extraction job |
| SFTP/partner drop | `partner_id + file version + row ordinal` | Checksum, arrival time, expected manifest |
| XML/document | `document version + element path/ordinal` | Parser version, namespace, byte evidence ref |

**Chọn một hợp đồng source locator có tính duy nhất trong phạm vi.** Chỉ `line_number=10` không đủ vì mỗi file đều có dòng 10. Chỉ `order_id=ORD-0009` không đủ vì bản thân order ID có thể sai/trùng. Chỉ đường dẫn object không đủ nếu object có thể bị **ghi đè**; cần object version hoặc bằng chứng checksum/immutable snapshot theo kho lưu trữ.

### 4.1. Ba loại thời gian không thể trộn

```text
event_at       = lúc đơn phát sinh theo nghiệp vụ
source_sent_at = lúc producer gửi file/message
received_at    = lúc ingest nhận được
evaluated_at   = lúc quy tắc kiểm
as_of          = cutoff nguồn và chính sách dùng để kết luận
resolved_at    = lúc case được đóng/xử lý
```

Ví dụ record phát sinh `2026-12-09 23:50 +07` nhưng đến kho `2026-12-10 08:00 +07`. Một rule freshness ở cutoff `2026-12-10 07:00 +07` có thể báo thiếu/kịp thời chưa đạt; không dùng việc record xuất hiện về sau để **viết lại kết luận cutoff cũ**. Tạo `evaluation_run_id` mới nếu tính lại.

Đối với lịch kỳ, sự kiện thiếu hẳn **không có record source locator**. Cần lưu **expected manifest/partition-level incident** với `missing_period_id` và nguồn được kỳ vọng, không bịa một row ID không tồn tại.

### 4.2. Chứng minh “đúng bản gốc”

Một kho raw có thể cung cấp:

```text
raw_object_ref
object_version_id
sha256_digest
source_batch_id
byte_offset_start/end (nếu hỗ trợ)
logical_record_ordinal
parser_schema_version
```

Checksum giúp **kiểm tra tính toàn vẹn byte của object**, không chứng minh nội dung là đúng nghiệp vụ hay người gửi đã được xác thực. SHA-256 chỉ là digest; nếu cần bằng chứng chống giả mạo phải có **xác thực nguồn, quyền và quy trình ký/đối soát** thích hợp. Không dùng checksum làm mã khách hàng công khai.

### 4.3. Không sao chép nguyên payload vào mọi hệ thống

Lưu payload thô ở **vùng hạn chế quyền** và lưu ref tại bảng DQ giúp:

- Hạn chế thông tin nhạy cảm bị lộ qua monitoring, incident ticket, alert, DLQ viewer.
- Tránh lặp dữ liệu cá nhân ở hàng chục bản sao không quản lý retention.
- Bảo đảm bản gốc có một nguồn truy hồi tương đối ổn định.
- Cho phép xử lý version/immutability, quyền và truy cập có audit.

Nhưng **chỉ lưu ref** là chưa đủ nếu kho raw có TTL ngắn hơn thời gian xử lý case. Cần thống nhất **retention, legal hold nếu có căn cứ, khả năng replay và quy trình xóa dữ liệu hợp lệ**. Nếu raw đã bị xóa đúng chính sách, hồ sơ lỗi phải ghi **`EVIDENCE_EXPIRED`/replay limited**, không cam kết khôi phục dữ liệu không còn.

## 5. Lưu record, finding và case theo hai cấp khác nhau

Một thiết kế dễ quản lý là:

```mermaid
erDiagram
    SOURCE_BATCH ||--o{ SOURCE_RECORD : contains
    SOURCE_RECORD ||--o{ DQ_FINDING : has
    EVALUATION_RUN ||--o{ DQ_FINDING : produces
    SOURCE_RECORD ||--o{ QUARANTINE_CASE : governed_by
    QUARANTINE_CASE ||--o{ CASE_STATE_EVENT : history
    QUARANTINE_CASE ||--o{ REMEDIATION_LINK : revised_to
    SOURCE_RECORD ||--o{ REMEDIATION_LINK : corrected_version
```

**Lưu ý:** Một quan hệ có thể phải có cardinality/khóa khác tùy chính sách (một record có thể được điều tra trong nhiều run). Sơ đồ thể hiện **những loại đối tượng phải phân biệt**, không phải DDL hoàn chỉnh.

### 5.1. Record envelope khác finding

**Record envelope** lưu `record_version_id`, batch/ref/offset và metadata bất biến của raw. **Finding** lưu `rule_id`, version, outcome, field path, reason code, metric/evidence và `evaluation_run_id`.

Một record:

```text
source_record_version_id = R001
  -> finding run-1/rule-A = FAIL (MISSING_CUSTOMER_ID)
  -> finding run-1/rule-B = FAIL (AMOUNT_MISMATCH)
  -> finding run-2/rule-A = PASS after corrected source version R002?
```

**Cẩn trọng với version:** Nếu chạy lại **chính raw version R001** sau khi sửa **rule**, finding mới thuộc `run-2` nhưng vẫn chỉ vào `R001`. Nếu đối tác sửa dữ liệu thì đó là **raw/source record version mới R002**, không được giả vờ R001 thay đổi. Hai trường hợp có nguyên nhân và audit khác nhau.

### 5.2. Case là trạng thái xử lý, không là nguồn sự thật mới

Một case có thể chứa:

```text
case_id
opened_from_run_id
source_record_version_id
case_state = QUARANTINED
primary_reason_code (for routing only)
owner_team
opened_at
release_scope
priority
latest_review_event
```

Không dùng một `primary_reason_code` để **làm mất các findings còn lại**. Nó chỉ hỗ trợ routing/ưu tiên. Nếu có 120 records và 185 findings, dashboard phải có chỉ số riêng cho số case, số record và số findings.

### 5.3. Lưu giá trị “expected” thế nào?

| Loại quy tắc | Evidence hợp lý |
| --- | --- |
| Field bắt buộc | `field_path`, `observed_state=NULL/BLANK`, rule version |
| Enum | `observed_code` hoặc mask/ref, `allowed_domain_version` |
| Số tiền | `observed_minor`, `expected_minor`, `delta_minor`, currency, rounding policy |
| Duplicate | Qualified business key ref, duplicate group ID, group size, member refs |
| Referential | Foreign-key ref, reference snapshot ID, state FINALIZED |
| Timeliness | Event/arrival/expected deadline, timezone, cutoff |
| Anomaly | Cohort, baseline version, score, sample size và threshold; label REVIEW |
| Decode/parse | Raw ref, parser version, byte/line range, sanitized exception class |

**Không nên lưu mỗi chuỗi `"value invalid"`.** Với dữ liệu cần bảo mật, `observed_value` có thể là **mask, token/ref hoặc số đếm**, không nhất thiết là plaintext. Nguyên nhân đủ giải thích có thể dùng `field_path` + `reason_code` + `reference_version` mà không lộ chi tiết cá nhân.

## 6. Những trạng thái nên được tách trong pipeline

### 6.1. Phân biệt outcome phép kiểm với trạng thái case

| Tầng | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| Evaluation | `PASS` | Rule đạt theo scope và evidence |
| Evaluation | `FAIL` | Rule vi phạm và đủ bằng chứng |
| Evaluation | `REVIEW_REQUIRED` | Bất thường/nghi vấn chưa xác minh |
| Evaluation | `REFERENCE_NOT_READY` | Nguồn chuẩn chưa thể kết luận |
| Evaluation | `EVALUATION_ERROR` | Engine thực thi thất bại |
| Case | `OPEN` | Lỗi/cảnh báo đã mở, chưa quyết định |
| Case | `QUARANTINED` | Bản ghi nằm ở vùng cách ly theo policy |
| Case | `TRIAGED` | Đã định tuyến owner/đánh giá mức độ |
| Case | `AWAITING_SOURCE_CORRECTION` | Đang yêu cầu producer sửa |
| Case | `READY_FOR_REEVALUATION` | Có dữ liệu/rule version mới để kiểm |
| Case | `RESOLVED_CORRECTED` | Đã kiểm lại thành công và được duyệt |
| Case | `CLOSED_VALID_AS_IS` | Review chứng minh bản gốc hợp lệ, rule/baseline sai |
| Case | `CLOSED_REJECTED` | Record bị từ chối sử dụng theo policy |
| Case | `ESCALATED` | Cần xử lý quyền/chủ sở hữu cấp cao hơn |

**Không có trạng thái nào tự động xóa finding lịch sử.** Ví dụ `CLOSED_VALID_AS_IS` không có nghĩa run ban đầu chưa từng trả `FAIL`; nó có nghĩa reviewer đã xác minh lỗi của rule/interpretation hoặc có ngoại lệ đúng, và quyết định hậu kiểm có audit.

### 6.2. Lifecycle có bằng chứng và khả năng chạy lại

```mermaid
flowchart TD
    A["Raw envelope captured"] --> B["Versioned validation run"]
    B --> C{"Outcome"}
    C -->|"PASS"| D["Eligible for downstream policy"]
    C -->|"FAIL"| E["Open case + findings + quarantine"]
    C -->|"REVIEW"| F["Review queue, no auto-correction"]
    C -->|"EVALUATION_ERROR"| G["Retry evaluator, not source-invalid"]
    C -->|"REFERENCE_NOT_READY"| H["Wait for approved reference snapshot"]
    E --> I["Triage owner + source/evidence"]
    F --> I
    G --> B
    H --> B
    I --> J{"Disposition"}
    J -->|"Source corrected"| K["New source record version"]
    J -->|"Rule bug fixed"| L["New validation rule/run over same raw"]
    J -->|"Confirmed invalid"| M["Reject/hold with reason"]
    J -->|"Valid as is"| N["Close case + documented approval"]
    K --> O["Re-evaluate full applicable rule set"]
    L --> O
    O --> P{"Checks and publish policy pass?"}
    P -->|"No"| I
    P -->|"Yes"| Q["Release new output version"]
    Q --> R["Lineage + downstream reconciliation"]
```

**Không bỏ qua re-evaluation.** Nếu sửa một số tiền, các rule uniqueness, referential, timeliness và đối soát batch có thể đổi kết quả. Không chỉ chuyển trạng thái case thành `RESOLVED` dựa trên thao tác người dùng mà chưa chạy lại bộ kiểm theo scope phù hợp.

### 6.3. Lỗi record và lỗi batch

Một record `amount_minor=NULL` có thể được cách ly riêng. Nhưng các tình huống như:

- File thiếu hẳn 5.000 dòng so với manifest.
- Schema đổi làm mọi dòng parse sai.
- Một batch có tổng debit/credit không cân.
- Reference table chưa finalize.

phải có **incident/batch-level evidence**, không tạo một record giả để chứa một lỗi vốn nằm ở cấp tập. Cũng không nên sinh hàng triệu case riêng khi chỉ có **một root cause producer**; có thể nhóm incident chung và vẫn lưu lineage cấp record khi cần.

## 7. Mô hình lưu trữ: bất biến cho dữ liệu nguồn và kết quả đánh giá

Một thiết kế thực dụng dùng các nhóm bảng/log:

| Đối tượng | Mục đích | Đơn vị và khóa quan trọng |
| --- | --- | --- |
| `source_batches` | Manifest nguồn và phiên bản file/topic snapshot | `source_batch_id`; source system, checksum, cutoff |
| `source_record_versions` | Định vị record thô, kể cả record parse thất bại | `record_version_id` và source locator |
| `evaluation_runs` | Một lần chạy rule set trên snapshot nguồn | `run_id`, rule set version, as-of, state |
| `expected_rule_manifest` | Danh sách rule phải chạy theo context | `run_id + rule_id + version` |
| `record_rule_results` | Outcome kèm reason/evidence cho từng record/rule | `run + record + rule + ordinal` |
| `quarantine_cases` | Trạng thái xử lý nguồn bị cách ly | `case_id`, record version, owner |
| `case_state_events` | Audit lịch sử chuyển trạng thái | `case_id + event_seq` |
| `remediation_links` | Nối bản gốc và bản sửa/run xác minh | `case_id + corrected_record_version` |
| `batch_incidents` | Sự cố ở mức file/partition/source | `incident_id + batch_id` |

**Tách kết quả của rule khỏi case.** Có thể một raw record được kiểm tra lại bằng rule set mới và từng lần cho outcomes khác nhau. Case có thể được giải quyết trong khi **finding FAIL lịch sử vẫn phải giữ** phục vụ kiểm toán. Nếu gộp hai lớp, chuyển case `RESOLVED` dễ vô tình xóa dấu vết FAIL.

### 7.1. Khóa idempotency không phải business key

Một key dùng để xử lý retry có thể dựa trên:

```text
source_system
source_batch_id / immutable source version
source_locator_type + source_locator_value
raw_content_digest
```

Trong stream, `topic + partition + offset` định vị message trong một cluster/retention context; trong file, `object_version + line/byte offset` định vị row. Với API, cần một provider request/message ID **đủ tính duy nhất**. Các trường này giúp phát hiện *cùng một sự kiện được xử lý lại*.

**Không đồng nhất retry và correction:**

- **Retry:** xử lý lại **cùng bytes/cùng nguồn/cùng version**, không tạo một lỗi “mới” trùng hoàn toàn nếu không cần.
- **Correction:** nhận **record/raw version khác**, dù `order_id` giống nhau; giữ version mới, liên kết với bản cũ và đánh giá lại.
- **Replay kiểm chứng:** chạy một `rule_set_version` mới trên **cùng raw version**; tạo evaluation run/results mới, không sửa bản gốc.

### 7.2. Không lấy status hiện hành làm bằng chứng duy nhất

Một bảng case có thể lưu `case_state='RESOLVED_CORRECTED'` để phục vụ truy vấn nhanh. Nhưng trạng thái hiện tại phải suy được từ **chuỗi sự kiện có audit**:

```text
OPEN -> QUARANTINED -> TRIAGED ->
AWAITING_SOURCE_CORRECTION ->
READY_FOR_REEVALUATION -> RESOLVED_CORRECTED
```

Mỗi chuyển trạng thái lưu `actor/role`, `occurred_at`, `reason_code`, `evidence_ref`, `from_state`, `to_state`. Khi thay trạng thái và ghi lịch sử phải dùng **một transaction** hoặc một mô hình event-sourced có bảo đảm nhất quán phù hợp. Không cho cập nhật `case_state` mà bỏ qua audit.

### 7.3. Cấu trúc “một record – nhiều findings” không che missing validation

Nếu một record không có hàng `record_rule_results` cho `RULE_A`, **không có nghĩa RULE_A PASS**. Nó có thể chưa chạy, timeout, bị bỏ qua do rule applicability hoặc join lỗi.

Giữ **expected rule manifest** và:

```text
expected_rule_count
evaluated_rule_count
pass_count
fail_count
review_count
not_evaluated_count
evaluation_error_count
```

Không kết luận một record đủ điều kiện phát hành chỉ vì không có FAIL row: phải xét **mọi rule applicable đã được đánh giá** hoặc policy cho phép N/A có bằng chứng.

## 8. PostgreSQL: các bảng nguồn, lần đánh giá và dữ liệu lỗi

Các đoạn SQL dưới sử dụng **PostgreSQL** trên database thực hành. Chúng minh họa các ràng buộc quan trọng, **không phải schema production hoàn chỉnh**. Hệ thống thật cần phân vùng theo `batch_id/run_id`, index, giới hạn quyền, kiểm tra object store, chính sách retention và event transaction có kiểm chứng.

### 8.1. Batch và record gốc có vị trí nguồn

```sql
CREATE TABLE dq_source_batches (
    source_batch_id    TEXT PRIMARY KEY,
    source_system      TEXT NOT NULL,
    source_kind        TEXT NOT NULL,
    source_object_ref  TEXT NOT NULL,
    source_object_version TEXT NOT NULL,
    object_checksum_sha256 TEXT,
    expected_record_n  BIGINT CHECK (expected_record_n >= 0),
    source_snapshot_id TEXT NOT NULL,
    batch_state        TEXT NOT NULL
        CHECK (batch_state IN (
            'RECEIVING', 'FINALIZED', 'FAILED', 'REVOKED'
        )),
    received_at        TIMESTAMPTZ NOT NULL,
    finalized_at       TIMESTAMPTZ
);

CREATE TABLE dq_source_record_versions (
    record_version_id   TEXT PRIMARY KEY,
    source_batch_id     TEXT NOT NULL
        REFERENCES dq_source_batches(source_batch_id),
    locator_type        TEXT NOT NULL,
    locator_value       TEXT NOT NULL,
    raw_evidence_ref    TEXT NOT NULL,
    raw_record_sha256   TEXT,
    observed_business_key TEXT,
    received_at         TIMESTAMPTZ NOT NULL,
    content_state       TEXT NOT NULL
        CHECK (content_state IN (
            'RAW_CAPTURED', 'PARSED', 'PARSE_FAILED'
        )),
    UNIQUE (source_batch_id, locator_type, locator_value),
    UNIQUE (source_batch_id, record_version_id)
);
```

**Vì sao vừa có `record_version_id` vừa có locator?**

- `record_version_id` là khóa nội bộ ổn định để join DQ.
- `(source_batch_id,locator_type,locator_value)` trỏ về vị trí chính xác trong nguồn của batch bất biến.
- `observed_business_key` **có thể null, sai hoặc trùng**; không bắt buộc để tìm lại raw record.
- `raw_evidence_ref` trỏ tới vùng raw phân quyền. Nếu raw bytes đã phải được xóa hợp lệ, metadata/evidence còn giữ bao nhiêu tùy policy; không hứa replay vô thời hạn.

**Giới hạn locator:** Với CSV đa dòng do dấu xuống dòng trong quoted fields, `line 10` vật lý không nhất thiết là **record ordinal 10**. Cần định nghĩa `locator_type` như `CSV_LOGICAL_RECORD_ORDINAL` hoặc `BYTE_RANGE`, parser version và header, không giả định một dòng vật lý luôn là một record.

### 8.2. Run và manifest rule kỳ vọng

```sql
CREATE TABLE dq_evaluation_runs (
    run_id              TEXT PRIMARY KEY,
    source_batch_id     TEXT NOT NULL
        REFERENCES dq_source_batches(source_batch_id),
    rule_set_version    TEXT NOT NULL,
    reference_snapshot_id TEXT,
    evaluation_as_of    TIMESTAMPTZ NOT NULL,
    started_at          TIMESTAMPTZ NOT NULL,
    finalized_at        TIMESTAMPTZ,
    run_state           TEXT NOT NULL
        CHECK (run_state IN (
            'RUNNING', 'FINALIZED', 'FAILED', 'REVOKED'
        )),
    UNIQUE (run_id, source_batch_id)
);

CREATE TABLE dq_run_expected_rules (
    run_id              TEXT NOT NULL
        REFERENCES dq_evaluation_runs(run_id),
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    required            BOOLEAN NOT NULL DEFAULT TRUE,
    scope_type          TEXT NOT NULL,
    evaluation_grain    TEXT NOT NULL,
    PRIMARY KEY (run_id, rule_id, rule_version)
);
```

**Không suy `expected_rules` từ các kết quả đang có.** Nếu job chưa chạy `AMOUNT_RECONCILIATION` thì rule ấy vẫn phải hiện trong manifest. Cần bổ sung **trạng thái applicability theo record hoặc scope** khi rule chỉ áp dụng cho một nhóm (ví dụ COD-only). Một rule `NOT_APPLICABLE` có căn cứ không phải `NOT_EVALUATED`.

### 8.3. Kết quả từng rule và từng vị trí vi phạm

```sql
CREATE TABLE dq_record_rule_results (
    run_id              TEXT NOT NULL,
    source_batch_id     TEXT NOT NULL,
    record_version_id   TEXT NOT NULL,
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    finding_ordinal     INTEGER NOT NULL DEFAULT 1
        CHECK (finding_ordinal >= 1),
    outcome             TEXT NOT NULL
        CHECK (outcome IN (
            'PASS', 'FAIL', 'REVIEW_REQUIRED',
            'REFERENCE_NOT_READY', 'EVALUATION_ERROR',
            'NOT_APPLICABLE'
        )),
    reason_code         TEXT,
    field_path          TEXT,
    observed_state      TEXT,
    evidence_json       JSONB NOT NULL DEFAULT '{}'::jsonb,
    evidence_ref        TEXT,
    evaluator_build     TEXT NOT NULL,
    evaluated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, record_version_id,
        rule_id, rule_version, finding_ordinal
    ),
    FOREIGN KEY (run_id, source_batch_id)
        REFERENCES dq_evaluation_runs(run_id, source_batch_id),
    FOREIGN KEY (source_batch_id, record_version_id)
        REFERENCES dq_source_record_versions(
            source_batch_id, record_version_id
        ),
    FOREIGN KEY (run_id, rule_id, rule_version)
        REFERENCES dq_run_expected_rules(
            run_id, rule_id, rule_version
        ),
    CHECK (
        outcome <> 'FAIL'
        OR (reason_code IS NOT NULL AND BTRIM(reason_code) <> '')
    )
);
```

**Một rule – nhiều findings:** `finding_ordinal` cho phép một rule phát hiện nhiều vị trí lỗi trong một record. Khi một rule PASS, thường có **một hàng ordinal=1**. Với nhiều lỗi, có thể có `FAIL` ordinal=1,2,... và `field_path` riêng. Production nên chuẩn hóa `finding_key` ổn định theo field/item identity thay vì ordinal dễ thay đổi khi thứ tự lỗi khác nhau; nếu dùng ordinal, phải bảo đảm thứ tự deterministic theo rule contract.

**Vấn đề cần xử lý bằng validation/service logic hoặc trigger:** Một bản ghi không nên đồng thời có kết quả `PASS` và `FAIL` cho **cùng rule/run** trừ khi hợp đồng định nghĩa multi-item results rõ; trước khi publish, gộp theo policy (bất kỳ FAIL ⇒ FAIL, còn missing results ⇒ chưa kết luận), và cảnh báo kết quả mâu thuẫn. Schema minh họa **chưa enforce** tính nhất quán xuyên nhiều dòng ấy.

### 8.4. Case, audit events và liên kết sửa lỗi

```sql
CREATE TABLE dq_quarantine_cases (
    case_id             TEXT PRIMARY KEY,
    opened_run_id       TEXT NOT NULL,
    source_batch_id     TEXT NOT NULL,
    record_version_id   TEXT NOT NULL,
    case_state          TEXT NOT NULL,
    owner_team          TEXT NOT NULL,
    primary_reason_code TEXT NOT NULL,
    opened_at           TIMESTAMPTZ NOT NULL,
    last_state_event_seq INTEGER NOT NULL DEFAULT 0,
    UNIQUE (opened_run_id, record_version_id),
    FOREIGN KEY (opened_run_id, source_batch_id)
        REFERENCES dq_evaluation_runs(run_id, source_batch_id),
    FOREIGN KEY (source_batch_id, record_version_id)
        REFERENCES dq_source_record_versions(
            source_batch_id, record_version_id
        )
);

CREATE TABLE dq_case_state_events (
    case_id             TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    event_seq           INTEGER NOT NULL CHECK (event_seq >= 1),
    from_state          TEXT NOT NULL,
    to_state            TEXT NOT NULL,
    transition_reason   TEXT NOT NULL,
    actor_role          TEXT NOT NULL,
    actor_ref           TEXT NOT NULL,
    evidence_ref        TEXT,
    occurred_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (case_id, event_seq)
);

CREATE TABLE dq_remediation_links (
    case_id             TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    new_record_version_id TEXT NOT NULL
        REFERENCES dq_source_record_versions(record_version_id),
    remediation_kind    TEXT NOT NULL,
    verification_run_id TEXT
        REFERENCES dq_evaluation_runs(run_id),
    decision_ref        TEXT NOT NULL,
    linked_at           TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (case_id, new_record_version_id)
);
```

**Schema này chưa có trigger chống sửa lịch sử:** Quyền `UPDATE/DELETE` trên raw, findings và state events phải được hạn chế. Trong production, dùng **append-only history**, trạng thái hiện tại như projection hoặc cập nhật có kiểm soát trong transaction, audit độc lập, và cơ chế phát hiện thao tác trái phép.

**Chưa có bảng incident cấp batch:** `dq_quarantine_cases` chỉ phù hợp cho record cụ thể. Với một kỳ dữ liệu mất hoàn toàn, thiết kế riêng `dq_batch_incidents` gồm `source_batch_id/expected_partition_id`, `incident_type`, `expected/observed`, owner, cutoff và evidence; không tạo row record giả.

### 8.5. Ranh giới giao dịch và bảo đảm không mất record

Quy tắc vận hành:

```text
1. Capture raw bytes + stable locator; xác nhận raw durable.
2. Persist source envelope/manifest.
3. Evaluate rule set; produce structured results.
4. Persist results và quarantine case cùng transaction khi trong
   cùng database, hoặc outbox/ledger nếu nhiều storage.
5. Mark input offset/file checkpoint processed CHỈ KHI
   raw và evidence/quarantine đã durable theo contract.
```

Trong luồng có thể retry, mục tiêu thực tế thường là **at-least-once processing + idempotent writes**, không cần tuyên bố “exactly once trên mọi hệ thống”. Nếu consume offset trước khi lỗi được lưu thành công, record có thể bị **mất**; nếu ghi hai lần không dedup, một record bị tính thành hai lỗi mới. Cả hai đều làm méo chỉ số DATA_QUALITY.

## 9. PostgreSQL: nạp bộ dữ liệu nhỏ có nhiều lỗi trên một record

Để minh họa, ta dùng **ba raw record versions** trong một batch; một record có hai FAIL, một record đạt, và một record parse lỗi. Bản đầy đủ 10.000 dòng ở tình huống mục 1 chỉ là bối cảnh, **không phải cùng tập mẫu 3 dòng này**.

```sql
INSERT INTO dq_source_batches (
    source_batch_id, source_system, source_kind,
    source_object_ref, source_object_version,
    object_checksum_sha256, expected_record_n,
    source_snapshot_id, batch_state,
    received_at, finalized_at
) VALUES (
    'ingest-example-001', 'partner_portal', 'CSV',
    'restricted:raw/orders-20261209',
    'object-version-v1', NULL, 3,
    'partner-orders-snap-v1', 'FINALIZED',
    TIMESTAMPTZ '2026-12-10 01:05:00+07',
    TIMESTAMPTZ '2026-12-10 01:10:00+07'
);

INSERT INTO dq_source_record_versions (
    record_version_id, source_batch_id,
    locator_type, locator_value,
    raw_evidence_ref, raw_record_sha256,
    observed_business_key, received_at, content_state
) VALUES
('R001','ingest-example-001','CSV_LOGICAL_RECORD_ORDINAL','1',
 'restricted:raw/record-R001',NULL,'ORD-0009',
 TIMESTAMPTZ '2026-12-10 01:05:00+07','PARSED'),
('R002','ingest-example-001','CSV_LOGICAL_RECORD_ORDINAL','2',
 'restricted:raw/record-R002',NULL,'ORD-0010',
 TIMESTAMPTZ '2026-12-10 01:05:00+07','PARSED'),
('R003','ingest-example-001','CSV_LOGICAL_RECORD_ORDINAL','3',
 'restricted:raw/record-R003',NULL,NULL,
 TIMESTAMPTZ '2026-12-10 01:05:00+07','PARSE_FAILED');

INSERT INTO dq_evaluation_runs (
    run_id, source_batch_id, rule_set_version,
    reference_snapshot_id, evaluation_as_of,
    started_at, finalized_at, run_state
) VALUES (
    'dq-example-run-v1', 'ingest-example-001', 'orders-rules-v3',
    NULL, TIMESTAMPTZ '2026-12-10 12:00:00+07',
    TIMESTAMPTZ '2026-12-10 12:01:00+07',
    TIMESTAMPTZ '2026-12-10 12:02:00+07',
    'FINALIZED'
);

INSERT INTO dq_run_expected_rules (
    run_id, rule_id, rule_version, required,
    scope_type, evaluation_grain
) VALUES
('dq-example-run-v1','DQ.RAW.CSV_PARSE','1.0.0',
 TRUE,'RAW_RECORD','CSV_LOGICAL_RECORD'),
('dq-example-run-v1','DQ.ORDER.REQUIRED_CUSTOMER_ID','1.0.0',
 TRUE,'PARSED_RECORD','ORDER'),
('dq-example-run-v1','DQ.ORDER.AMOUNT_RECONCILIATION','2.0.0',
 TRUE,'PARSED_RECORD','ORDER');
```

Khi một record **chưa parse được**, rule ở cấp parsed record **không áp dụng vì không có field hợp lệ để đo**; phải có trạng thái applicability có căn cứ hoặc thứ tự pipeline rõ. Trong ví dụ sau, record R003 chỉ có kết quả `CSV_PARSE=FAIL`; hai rule parsed-record không được coi PASS. Để báo full rule coverage đúng, cần manifest applicability/skip reason cho từng record hoặc cấu hình DAG rule dependencies.

```sql
INSERT INTO dq_record_rule_results (
    run_id, source_batch_id, record_version_id,
    rule_id, rule_version, finding_ordinal,
    outcome, reason_code, field_path, observed_state,
    evidence_json, evidence_ref, evaluator_build, evaluated_at
) VALUES
-- R001: raw parse thành công.
('dq-example-run-v1','ingest-example-001','R001',
 'DQ.RAW.CSV_PARSE','1.0.0',1,'PASS',NULL,NULL,'PARSED',
 '{}'::jsonb,'restricted:parse-R001','parser-v2',
 TIMESTAMPTZ '2026-12-10 12:01:10+07'),
-- R001: khách hàng bắt buộc bị thiếu.
('dq-example-run-v1','ingest-example-001','R001',
 'DQ.ORDER.REQUIRED_CUSTOMER_ID','1.0.0',1,
 'FAIL','REQUIRED_FIELD_MISSING','$.customer_id','NULL',
 '{"is_null":true}'::jsonb,
 'restricted:missing-customer-R001','validator-v3',
 TIMESTAMPTZ '2026-12-10 12:01:11+07'),
-- R001: tổng tiền không khớp phép nhân theo contract.
('dq-example-run-v1','ingest-example-001','R001',
 'DQ.ORDER.AMOUNT_RECONCILIATION','2.0.0',1,
 'FAIL','AMOUNT_MISMATCH','$.total_minor','PRESENT',
 jsonb_build_object(
     'quantity',3,
     'unit_price_minor','100000',
     'expected_minor','300000',
     'actual_minor','500000',
     'delta_minor','200000'
 ),
 'restricted:amount-R001','validator-v3',
 TIMESTAMPTZ '2026-12-10 12:01:12+07'),
-- R002: tất cả ba rule đạt.
('dq-example-run-v1','ingest-example-001','R002',
 'DQ.RAW.CSV_PARSE','1.0.0',1,'PASS',NULL,NULL,'PARSED',
 '{}'::jsonb,'restricted:parse-R002','parser-v2',
 TIMESTAMPTZ '2026-12-10 12:01:13+07'),
('dq-example-run-v1','ingest-example-001','R002',
 'DQ.ORDER.REQUIRED_CUSTOMER_ID','1.0.0',1,
 'PASS',NULL,'$.customer_id','PRESENT',
 '{}'::jsonb,'restricted:customer-R002','validator-v3',
 TIMESTAMPTZ '2026-12-10 12:01:14+07'),
('dq-example-run-v1','ingest-example-001','R002',
 'DQ.ORDER.AMOUNT_RECONCILIATION','2.0.0',1,
 'PASS',NULL,'$.total_minor','PRESENT',
 '{"delta_minor":"0"}'::jsonb,
 'restricted:amount-R002','validator-v3',
 TIMESTAMPTZ '2026-12-10 12:01:15+07'),
-- R003: bytes không thể parse theo contract.
('dq-example-run-v1','ingest-example-001','R003',
 'DQ.RAW.CSV_PARSE','1.0.0',1,
 'FAIL','CSV_COLUMN_COUNT_MISMATCH',NULL,'RAW_ONLY',
 '{"expected_columns":8,"actual_columns":6}'::jsonb,
 'restricted:parse-R003','parser-v2',
 TIMESTAMPTZ '2026-12-10 12:01:16+07');
```

**Kiểm tra tính runnable:** `jsonb_build_object(...)` tạo JSONB trực tiếp trong PostgreSQL, tránh phải ghép các literal rồi cast. Trong ví dụ, trường JSON chỉ chứa **giá trị số và tổng hợp được phép**, không chứa PII. Những bảng mẫu này không chứng minh bộ source bytes thật tồn tại; `raw_evidence_ref` là tham chiếu giả lập.

### 9.1. Mở case cho hai raw records có lỗi

```sql
INSERT INTO dq_quarantine_cases (
    case_id, opened_run_id,
    source_batch_id, record_version_id,
    case_state, owner_team, primary_reason_code,
    opened_at, last_state_event_seq
) VALUES
('Q001','dq-example-run-v1',
 'ingest-example-001','R001',
 'QUARANTINED','partner-data-steward','AMOUNT_MISMATCH',
 TIMESTAMPTZ '2026-12-10 12:03:00+07',1),
('Q003','dq-example-run-v1',
 'ingest-example-001','R003',
 'QUARANTINED','ingestion-operations','CSV_COLUMN_COUNT_MISMATCH',
 TIMESTAMPTZ '2026-12-10 12:03:00+07',1);

INSERT INTO dq_case_state_events (
    case_id, event_seq, from_state, to_state,
    transition_reason, actor_role, actor_ref,
    evidence_ref, occurred_at
) VALUES
('Q001',1,'OPEN','QUARANTINED',
 'MANDATORY_RULE_FAILURE','DQ_WORKER','dq-example-run-v1',
 'restricted:case-open-Q001',
 TIMESTAMPTZ '2026-12-10 12:03:00+07'),
('Q003',1,'OPEN','QUARANTINED',
 'RAW_PARSE_FAILURE','DQ_WORKER','dq-example-run-v1',
 'restricted:case-open-Q003',
 TIMESTAMPTZ '2026-12-10 12:03:00+07');
```

Tại thời điểm này:

| Record | Số FAIL findings | Trạng thái case | Ý nghĩa |
| --- | ---: | --- | --- |
| R001 | 2 | QUARANTINED | Thiếu customer và lệch amount |
| R002 | 0 | Không mở case | Ba rule đã PASS |
| R003 | 1 | QUARANTINED | Parse fail, chưa thể đánh giá parsed fields |
| **Tổng** | **3** | **2 cases** | Không đồng nhất số findings và số record lỗi |

**Không giả định R002 được publish chỉ nhờ ba PASS trong bài thực hành** nếu data product còn các gate cấp batch/manifest, reference hoặc policy khác. Ví dụ chỉ mô phỏng ba quy tắc trong một run nhỏ.

## 10. PostgreSQL: truy ngược nguyên nhân và nguồn gốc

Sau khi một case được mở, câu hỏi đầu tiên thường là: **“Vì sao R001 bị loại và tôi tìm bản gốc ở đâu?”**. Truy vấn sau kết hợp case với source record, batch và mọi finding của run ban đầu.

```sql
SELECT
    c.case_id,
    c.case_state,
    c.owner_team,
    b.source_system,
    b.source_batch_id,
    b.source_object_ref,
    b.source_object_version,
    b.source_snapshot_id,
    r.record_version_id,
    r.locator_type,
    r.locator_value,
    r.raw_evidence_ref,
    f.run_id,
    f.rule_id,
    f.rule_version,
    f.outcome,
    f.reason_code,
    f.field_path,
    f.evidence_json,
    f.evidence_ref AS rule_evidence_ref
FROM dq_quarantine_cases AS c
JOIN dq_source_record_versions AS r
  ON r.source_batch_id = c.source_batch_id
 AND r.record_version_id = c.record_version_id
JOIN dq_source_batches AS b
  ON b.source_batch_id = r.source_batch_id
LEFT JOIN dq_record_rule_results AS f
  ON f.run_id = c.opened_run_id
 AND f.source_batch_id = c.source_batch_id
 AND f.record_version_id = c.record_version_id
WHERE c.case_id = 'Q001'
ORDER BY f.rule_id, f.finding_ordinal;
```

**Kỳ vọng:** R001 xuất hiện **3 hàng kết quả** nếu hiển thị cả PASS parse và hai FAIL. Nếu chỉ muốn xem lỗi, thêm `AND f.outcome='FAIL'` ở **điều kiện JOIN hoặc phần WHERE tùy mục đích**; việc dùng `WHERE f.outcome='FAIL'` biến `LEFT JOIN` thành lọc mất case không có FAIL, điều này có thể phù hợp cho báo cáo lỗi nhưng không phù hợp khi cần tìm **case thiếu findings**.

**Nguyên tắc truy hồi:** Output `raw_evidence_ref` chỉ là **con trỏ**. Việc đọc bytes/PII thực tế phải qua API/role có quyền và có audit, không cho ai có quyền xem dashboard DQ tự đọc toàn bộ raw.

### 10.1. Đếm đúng số bản ghi lỗi và số findings

```sql
WITH scoped AS (
    SELECT *
    FROM dq_record_rule_results
    WHERE run_id = 'dq-example-run-v1'
)
SELECT
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS failed_finding_n,
    COUNT(DISTINCT record_version_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS distinct_invalid_record_n,
    COUNT(DISTINCT rule_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS failed_rule_type_n,
    COUNT(DISTINCT record_version_id) FILTER (
        WHERE outcome = 'REVIEW_REQUIRED'
    ) AS review_candidate_record_n,
    COUNT(*) FILTER (
        WHERE outcome = 'EVALUATION_ERROR'
    ) AS execution_error_result_n
FROM scoped;
```

**Kỳ vọng trên mẫu:** `failed_finding_n=3`, `distinct_invalid_record_n=2`, `failed_rule_type_n=3`. Số record lỗi **không** được tính bằng `SUM(number_of_failed_rules)`.

Để biết số record thuộc batch dù chưa có kết quả:

```sql
SELECT
    b.source_batch_id,
    b.expected_record_n,
    COUNT(r.record_version_id) AS captured_record_n,
    COUNT(r.record_version_id) FILTER (
        WHERE r.content_state = 'PARSE_FAILED'
    ) AS source_parse_failed_n,
    CASE
        WHEN b.batch_state <> 'FINALIZED'
            THEN 'BATCH_NOT_FINALIZED'
        WHEN b.expected_record_n IS NULL
            THEN 'EXPECTED_COUNT_UNKNOWN'
        WHEN COUNT(r.record_version_id) <> b.expected_record_n
            THEN 'SOURCE_COUNT_MISMATCH'
        ELSE 'RECORD_COUNT_MATCH'
    END AS count_check
FROM dq_source_batches AS b
LEFT JOIN dq_source_record_versions AS r
  ON r.source_batch_id = b.source_batch_id
WHERE b.source_batch_id = 'ingest-example-001'
GROUP BY b.source_batch_id, b.expected_record_n, b.batch_state;
```

**Kỳ vọng:** `captured_record_n=3`, `parse_failed_n=1`, `count_check='RECORD_COUNT_MATCH'`. Tuy nhiên **count match không chứng minh nguồn đã đủ/đúng record**, nếu hai lỗi thay thế nhau hoặc nguồn bị duplicate. Nên đối soát theo **source manifest, ID/offset/record checksum, partition/key ranges** khi phù hợp.

### 10.2. Thống kê nguyên nhân lỗi theo rule và nguồn

```sql
SELECT
    b.source_system,
    r.source_batch_id,
    f.rule_id,
    f.rule_version,
    f.reason_code,
    COUNT(*) AS finding_n,
    COUNT(DISTINCT f.record_version_id)
        AS affected_record_n
FROM dq_record_rule_results AS f
JOIN dq_source_record_versions AS r
  ON r.source_batch_id = f.source_batch_id
 AND r.record_version_id = f.record_version_id
JOIN dq_source_batches AS b
  ON b.source_batch_id = r.source_batch_id
WHERE f.run_id = 'dq-example-run-v1'
  AND f.outcome = 'FAIL'
GROUP BY
    b.source_system, r.source_batch_id,
    f.rule_id, f.rule_version, f.reason_code
ORDER BY finding_n DESC, f.rule_id;
```

Đối với 3 record thử, sẽ có một hàng cho từng lý do `REQUIRED_FIELD_MISSING`, `AMOUNT_MISMATCH`, `CSV_COLUMN_COUNT_MISMATCH`. Trong batch lớn, nhóm lỗi theo `source_system,producer_version,schema_version,rule_id,reason_code` có thể giúp nhìn thấy **một thay đổi parser** làm hàng nghìn dòng lỗi giống nhau.

**Khi so qua thời gian:** Nếu rule version thay đổi, `finding_n` có thể tăng vì rule bắt tốt hơn, không phải nguồn đột nhiên xấu. Cần phân tích song song **rule/policy version** và source versions.

### 10.3. Một lỗi nhiều findings nhưng chỉ một case

```sql
SELECT
    c.case_id,
    c.record_version_id,
    c.case_state,
    COUNT(f.rule_id) FILTER (
        WHERE f.outcome = 'FAIL'
    ) AS failed_findings_in_opening_run,
    ARRAY_AGG(DISTINCT f.reason_code) FILTER (
        WHERE f.outcome = 'FAIL'
    ) AS reason_codes
FROM dq_quarantine_cases AS c
LEFT JOIN dq_record_rule_results AS f
  ON f.run_id = c.opened_run_id
 AND f.source_batch_id = c.source_batch_id
 AND f.record_version_id = c.record_version_id
WHERE c.opened_run_id = 'dq-example-run-v1'
GROUP BY c.case_id, c.record_version_id, c.case_state
ORDER BY c.case_id;
```

**Kỳ vọng:** case Q001 có 2 FAIL findings; Q003 có 1. Nếu một case đã được sửa/đóng, query vẫn trả nguyên nhân **tại thời điểm mở case**, nhờ điều kiện `opened_run_id`. Để hiển thị nguyên nhân **của run mới**, cần chọn run/version mới và không làm mất lịch sử cũ.

## 11. PostgreSQL: phát hiện kết quả rule bị thiếu hoặc mâu thuẫn

Đếm finding FAIL **chưa đủ để kết luận run đã kiểm hết rule**. Truy vấn này tạo tập cặp **record × expected rule**:

- Rule `RAW_RECORD` áp dụng cho **mọi** record captured.
- Rule `PARSED_RECORD` áp dụng cho record có `content_state='PARSED'`.
- Record parse-failed R003 không có parsed fields để kiểm; việc bỏ áp dụng được ghi bởi **rule dependency contract** của ví dụ.

```sql
WITH required_pairs AS (
    SELECT
        v.run_id, v.source_batch_id,
        r.record_version_id,
        m.rule_id, m.rule_version, m.scope_type
    FROM dq_evaluation_runs AS v
    JOIN dq_source_record_versions AS r
      ON r.source_batch_id = v.source_batch_id
    JOIN dq_run_expected_rules AS m
      ON m.run_id = v.run_id
     AND m.required
    WHERE v.run_id = 'dq-example-run-v1'
      AND (
          m.scope_type = 'RAW_RECORD'
          OR (
              m.scope_type = 'PARSED_RECORD'
              AND r.content_state = 'PARSED'
          )
      )
),
rolled_results AS (
    SELECT
        run_id, record_version_id,
        rule_id, rule_version,
        COUNT(*) AS result_rows,
        BOOL_OR(outcome = 'PASS') AS has_pass,
        BOOL_OR(outcome = 'FAIL') AS has_fail,
        BOOL_OR(outcome IN (
            'REFERENCE_NOT_READY', 'EVALUATION_ERROR',
            'REVIEW_REQUIRED'
        )) AS has_unresolved,
        BOOL_OR(outcome = 'NOT_APPLICABLE')
            AS has_not_applicable
    FROM dq_record_rule_results
    WHERE run_id = 'dq-example-run-v1'
    GROUP BY run_id, record_version_id,
             rule_id, rule_version
)
SELECT
    e.record_version_id,
    e.rule_id, e.rule_version,
    COALESCE(r.result_rows, 0) AS result_rows,
    CASE
        WHEN r.result_rows IS NULL
            THEN 'NOT_EVALUATED'
        WHEN r.has_pass AND (
            r.has_fail OR r.has_unresolved OR r.has_not_applicable
        ) THEN 'CONFLICTING_RESULTS'
        WHEN r.has_fail THEN 'FAIL'
        WHEN r.has_unresolved THEN 'UNRESOLVED'
        WHEN r.has_not_applicable
            THEN 'N_A_REQUIRES_SCOPE_EVIDENCE'
        WHEN r.has_pass THEN 'PASS'
        ELSE 'INDETERMINATE'
    END AS rule_coverage_outcome
FROM required_pairs AS e
LEFT JOIN rolled_results AS r
  ON r.run_id = e.run_id
 AND r.record_version_id = e.record_version_id
 AND r.rule_id = e.rule_id
 AND r.rule_version = e.rule_version
ORDER BY e.record_version_id, e.rule_id;
```

**Kỳ vọng:** 7 dòng required rule pairs: R001 có 3, R002 có 3, R003 có 1. Không có `NOT_EVALUATED` nếu dữ liệu thử đã nạp đủ. Khi cố tình xóa kết quả `AMOUNT_RECONCILIATION` của R002 ở bản test mới, query phải trả `NOT_EVALUATED` **chứ không tự suy PASS vì không có FAIL**.

**Giới hạn của phép kiểm applicability:** Điều kiện `content_state='PARSED'` chỉ là ví dụ đơn giản. Nếu rule chỉ áp dụng khi `country='VN'` hoặc `payment_method='CARD'`, cần **policy applicability/manifest có version và evidence**. Không dùng sự vắng mặt của bản ghi rule để tự suy `NOT_APPLICABLE`. Một record parse-failed cũng cần được tính vào **coverage của toàn batch**, dù không thể tính tất cả rule field-level.

**Một kết quả FAIL có nhiều findings** không tự là xung đột. `has_fail=true` với hai rows FAIL là hợp lệ. Nhưng nếu có đồng thời PASS+FAIL của một rule/run mà policy không cho phép multi-item aggregation, đó là **CONFLICTING_RESULTS** cần xử lý trước khi release.

### 11.1. Truy vấn phát hiện kết quả thuộc sai phạm vi

```sql
SELECT
    f.run_id, f.record_version_id,
    f.rule_id, m.scope_type,
    r.content_state,
    f.outcome
FROM dq_record_rule_results AS f
JOIN dq_source_record_versions AS r
  ON r.source_batch_id = f.source_batch_id
 AND r.record_version_id = f.record_version_id
JOIN dq_run_expected_rules AS m
  ON m.run_id = f.run_id
 AND m.rule_id = f.rule_id
 AND m.rule_version = f.rule_version
WHERE f.run_id = 'dq-example-run-v1'
  AND m.scope_type = 'PARSED_RECORD'
  AND r.content_state <> 'PARSED';
```

**Kỳ vọng:** không có dòng. Nếu một evaluator lại gắn `AMOUNT_MISMATCH` cho R003 vốn chưa parse được, cần **kiểm tra engine và provenance** — số tiền khi đó có thể đã được đọc nhầm hoặc lấy từ một phiên bản khác.

## 12. PostgreSQL: ghi lịch sử case nhất quán và hạn chế duplicate

### 12.1. Một chuyển trạng thái cần cập nhật case và thêm event

Ví dụ người chịu trách nhiệm phân loại Q001 từ `QUARANTINED` sang `TRIAGED`. Khi chạy trong transaction:

```sql
BEGIN;

WITH changed AS (
    UPDATE dq_quarantine_cases
    SET case_state = 'TRIAGED',
        last_state_event_seq = 2
    WHERE case_id = 'Q001'
      AND case_state = 'QUARANTINED'
      AND last_state_event_seq = 1
    RETURNING case_id
)
INSERT INTO dq_case_state_events (
    case_id, event_seq, from_state, to_state,
    transition_reason, actor_role, actor_ref,
    evidence_ref, occurred_at
)
SELECT
    case_id, 2, 'QUARANTINED', 'TRIAGED',
    'ROOT_CAUSE_REVIEW_STARTED',
    'DATA_STEWARD', 'restricted:user-reviewer-01',
    'restricted:review-ticket-Q001',
    TIMESTAMPTZ '2026-12-10 13:00:00+07'
FROM changed;

-- Ứng dụng phải kiểm tra đúng 1 row được INSERT từ changed.
-- Nếu 0 rows: rollback + báo stale state/concurrent change.
COMMIT;
```

**Quan trọng:** Đoạn SQL này là **một phương án minh họa trong transaction**; nếu `UPDATE` không khớp trạng thái cũ, `INSERT` cũng không ghi event. Ứng dụng phải **kiểm tra affected row count/RETURNING** trước khi COMMIT. Nếu không có row được thay đổi, phải `ROLLBACK` và đọc lại case để xử lý concurrent transition. Không xem transaction COMMIT thành công với 0 rows là đã triage thành công.

**Với nhiều worker:** Khóa `(case_id,last_state_event_seq)` và điều kiện state là một kiểu optimistic concurrency. Có thể dùng `SELECT ... FOR UPDATE` hoặc event-store expected version. Không cho hai người cùng ghi `event_seq=2` với hai `to_state` khác nhau; xử lý conflict có audit.

### 12.2. Cách xử lý retry INSERT cùng finding

Khi dùng at-least-once delivery, một cùng finding có thể được ghi lại bởi attempt mới. Để tránh bản sao:

```text
dedup_key = (
    run_id,
    record_version_id,
    rule_id,
    rule_version,
    deterministic_finding_identity
)
```

`finding_ordinal` trong schema thử đại diện cho `deterministic_finding_identity` nếu engine giữ thứ tự lỗi ổn định. Trong production nên dùng **field/item-qualified finding key** nếu rule có nhiều violations.

Không nên làm:

```sql
INSERT ... ON CONFLICT DO NOTHING;
-- rồi mặc định coi mọi conflict là replay thành công.
```

Vì conflict có thể là **cùng khóa nhưng evidence/giá trị khác** do evaluator nondeterministic, rule đổi mà không tăng version hoặc raw bị ghi đè. Nếu dùng `ON CONFLICT DO NOTHING` phải **kiểm tra row hiện có có cùng content fingerprint**; nếu khác, trả `CONFLICTING_RESULT` và đưa vào incident, không im lặng nuốt.

### 12.3. Chỉ đóng case sau khi xác minh phiên bản mới

Một kết quả `source_correction_received` không đồng nghĩa dữ liệu đã hợp lệ. Quy trình:

```text
new_source_batch/version captured
   -> corrected record_version_id
   -> link old case to new record via dq_remediation_links
   -> run applicable DQ rules over new version
   -> check batch and downstream gates
   -> review/approve disposition
   -> append case_state_event RESOLVED_CORRECTED
```

Nếu chỉ sửa một field, cần re-run các rule có phụ thuộc liên quan theo dependency DAG đã phê duyệt **hoặc toàn bộ rule set** nếu cần đảm bảo phạm vi. Với dữ liệu thanh toán, correction có thể ảnh hưởng **tổng tiền, duplicate key và đối soát ledger**; không kết luận case resolved chỉ vì `AMOUNT_MISMATCH` đã hết.

**Không xóa finding cũ.** Để so phiên bản:

| Run | Raw record version | Rule | Outcome |
| --- | --- | --- | --- |
| R1 | R001 | REQUIRED_CUSTOMER_ID v1 | FAIL |
| R1 | R001 | AMOUNT_RECONCILIATION v2 | FAIL |
| R2 | R004 (bản sửa mới) | REQUIRED_CUSTOMER_ID v1 | PASS |
| R2 | R004 | AMOUNT_RECONCILIATION v2 | PASS |

`R004` chỉ là ví dụ phiên bản mới, chưa có trong bảng dữ liệu thử. Phải có liên kết `R001 → R004` và bằng chứng nguồn mới, không tự dùng `order_id` giống nhau để thay thế bản cũ.

### 12.4. Liên kết nguồn bị mất và dữ liệu đến muộn

Một quy tắc completeness/timeliness có thể phát hiện **kỳ dự kiến vắng hoàn toàn**; tại đó không có `record_version_id` để đưa vào `dq_source_record_versions`. Cần bảng **batch/partition incident** với:

```text
expected_manifest_id
source_system
expected_partition_id
expected_count
observed_count
data_as_of
source_lag_state
reason_code = MISSING_EXPECTED_PARTITION
incident_state = OPEN / RESOLVED
```

Chỉ khi nguồn về sau, các raw record mới có locator. Phải liên kết sự kiện “dữ liệu đến muộn” với incident kỳ thiếu nhưng giữ lịch sử cutoff ban đầu. **Không lấy việc sau cùng có dữ liệu để xóa dấu vết SLA đã vi phạm.**

## 13. Java 17+: tạo finding có cấu trúc và giữ lineage của bản gốc

Ví dụ Java sau minh họa **tầng validation và journal trong bộ nhớ**. Nó không tự ghi CSDL hay object storage; repository production cần chuyển các DTO sang bảng mục 8 trong transaction/idempotent workflow. Mục đích là tránh ba lỗi quen thuộc:

1. Chỉ ném `RuntimeException("bad data")` nên không biết **rule hoặc nguồn** nào liên quan.
2. Ghi **một lỗi duy nhất cho một record** và làm mất các vi phạm khác.
3. Khi job retry, ghi một bộ findings mới dù **source record version + rule version + run ID không đổi**.

Đầu vào của validator là **envelope có vị trí nguồn** và **map field đã được một parser độc lập bóc tách**. Code **không** dùng `String.split(",")` để parse CSV: cách đó sai với quoted commas, multiline và encoding. Khi parser thất bại, ta vẫn giữ **raw source locator**, báo `CSV_PARSE=FAIL` và **không** giả tạo các field đã parse.

```java
import java.math.BigInteger;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class InvalidRecordEvidenceExample {
    enum Outcome { PASS, FAIL }

    record SourceLocator(
        String sourceSystem,
        String sourceBatchId,
        String objectVersion,
        String locatorType,
        String locatorValue,
        String rawEvidenceRef,
        String rawSha256
    ) {}

    record RawRecordVersion(
        String recordVersionId,
        SourceLocator locator,
        boolean parseSucceeded,
        String parserReasonCode,
        Map<String, String> fields
    ) {
        RawRecordVersion {
            Objects.requireNonNull(recordVersionId);
            Objects.requireNonNull(locator);
            Objects.requireNonNull(fields);
            fields = Map.copyOf(fields);
        }
    }

    record RunContext(
        String runId,
        String ruleSetVersion,
        String sourceBatchId,
        Instant asOf,
        Instant evaluatedAt
    ) {}

    record FindingKey(
        String runId,
        String recordVersionId,
        String ruleId,
        String ruleVersion,
        int findingOrdinal
    ) {}

    record Finding(
        FindingKey key,
        SourceLocator source,
        Outcome outcome,
        String reasonCode,
        String fieldPath,
        Map<String, String> evidence,
        String evidenceRef,
        Instant evaluatedAt
    ) {}

    record ValidationResult(
        String recordVersionId,
        SourceLocator locator,
        List<Finding> ruleResults,
        String initialDisposition
    ) {
        long failureCount() {
            return ruleResults.stream()
                .filter(f -> f.outcome() == Outcome.FAIL)
                .count();
        }
    }

    static final String PARSE_RULE =
        "DQ.RAW.CSV_PARSE";
    static final String CUSTOMER_RULE =
        "DQ.ORDER.REQUIRED_CUSTOMER_ID";
    static final String AMOUNT_RULE =
        "DQ.ORDER.AMOUNT_RECONCILIATION";

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    private static Finding finding(
        RunContext run,
        RawRecordVersion raw,
        String ruleId,
        String ruleVersion,
        Outcome outcome,
        String reasonCode,
        String fieldPath,
        Map<String, String> evidence
    ) {
        FindingKey key = new FindingKey(
            run.runId(), raw.recordVersionId(),
            ruleId, ruleVersion, 1
        );
        // Con trỏ minh họa cần phân quyền; không phải URL public.
        String evidenceRef = "restricted:validation/"
            + run.runId() + "/"
            + raw.recordVersionId() + "/"
            + ruleId;

        return new Finding(
            key, raw.locator(), outcome,
            reasonCode, fieldPath,
            Map.copyOf(evidence),
            evidenceRef,
            run.evaluatedAt()
        );
    }

    private static BigInteger exactIntegerOrNull(String text) {
        if (blank(text)) return null;
        try {
            return new BigInteger(text);
        } catch (NumberFormatException invalid) {
            return null;
        }
    }

    private static String safeParserReason(
        String rawParserReason
    ) {
        // Không đưa message/stack trace không kiểm soát
        // trực tiếp vào reason_code hoặc log.
        return "CSV_COLUMN_COUNT_MISMATCH".equals(
            rawParserReason
        ) ? "CSV_COLUMN_COUNT_MISMATCH"
          : "PARSER_REJECTED_INPUT";
    }

    static ValidationResult validate(
        RunContext run, RawRecordVersion raw
    ) {
        Objects.requireNonNull(run);
        Objects.requireNonNull(raw);
        if (!Objects.equals(
                run.sourceBatchId(),
                raw.locator().sourceBatchId()
            )
            || blank(raw.locator().sourceSystem())
            || blank(raw.locator().rawEvidenceRef())
            || blank(raw.locator().locatorType())
            || blank(raw.locator().locatorValue())
            || blank(raw.recordVersionId())) {
            throw new IllegalArgumentException(
                "Untrusted or missing source locator"
            );
        }

        List<Finding> findings = new ArrayList<>();
        if (!raw.parseSucceeded()) {
            findings.add(finding(
                run, raw, PARSE_RULE, "1.0.0",
                Outcome.FAIL,
                safeParserReason(raw.parserReasonCode()),
                null,
                Map.of(
                    "parser_state", "PARSE_FAILED",
                    "record_locator", raw.locator().locatorValue()
                )
            ));
            return new ValidationResult(
                raw.recordVersionId(), raw.locator(),
                List.copyOf(findings),
                "QUARANTINE_CANDIDATE"
            );
        }

        findings.add(finding(
            run, raw, PARSE_RULE, "1.0.0",
            Outcome.PASS, null, null,
            Map.of("parser_state", "PARSED")
        ));

        String customerId = raw.fields().get("customer_id");
        if (blank(customerId)) {
            // Không log plaintext ID của khách hàng.
            findings.add(finding(
                run, raw, CUSTOMER_RULE, "1.0.0",
                Outcome.FAIL, "REQUIRED_FIELD_MISSING",
                "$.customer_id", Map.of(
                    "presence", "MISSING_OR_BLANK"
                )
            ));
        } else {
            findings.add(finding(
                run, raw, CUSTOMER_RULE, "1.0.0",
                Outcome.PASS, null,
                "$.customer_id", Map.of(
                    "presence", "PRESENT"
                )
            ));
        }

        BigInteger quantity = exactIntegerOrNull(
            raw.fields().get("quantity")
        );
        BigInteger unitPrice = exactIntegerOrNull(
            raw.fields().get("unit_price_minor")
        );
        BigInteger actualTotal = exactIntegerOrNull(
            raw.fields().get("total_minor")
        );

        boolean componentsValid =
            quantity != null
            && unitPrice != null
            && actualTotal != null
            && quantity.signum() > 0
            && unitPrice.signum() >= 0
            && actualTotal.signum() >= 0;

        if (!componentsValid) {
            findings.add(finding(
                run, raw, AMOUNT_RULE, "2.0.0",
                Outcome.FAIL, "INVALID_AMOUNT_COMPONENT",
                "$.quantity,unit_price_minor,total_minor",
                Map.of("component_validity", "FAIL")
            ));
        } else {
            BigInteger expectedTotal =
                quantity.multiply(unitPrice);
            BigInteger delta = actualTotal.subtract(
                expectedTotal
            );
            if (delta.signum() != 0) {
                findings.add(finding(
                    run, raw, AMOUNT_RULE, "2.0.0",
                    Outcome.FAIL, "AMOUNT_MISMATCH",
                    "$.total_minor", Map.of(
                        "quantity", quantity.toString(),
                        "unit_price_minor", unitPrice.toString(),
                        "expected_minor", expectedTotal.toString(),
                        "actual_minor", actualTotal.toString(),
                        "delta_minor", delta.toString()
                    )
                ));
            } else {
                findings.add(finding(
                    run, raw, AMOUNT_RULE, "2.0.0",
                    Outcome.PASS, null, "$.total_minor",
                    Map.of("delta_minor", "0")
                ));
            }
        }

        boolean failed = findings.stream()
            .anyMatch(f -> f.outcome() == Outcome.FAIL);

        return new ValidationResult(
            raw.recordVersionId(), raw.locator(),
            List.copyOf(findings),
            failed ? "QUARANTINE_CANDIDATE"
                   : "RULE_SET_PASSED"
        );
    }

    // Repository trong bộ nhớ: không thread-safe, không durable.
    static final class InMemoryJournal {
        private final Map<String, SourceLocator> sources =
            new HashMap<>();
        private final Map<FindingKey, Finding> results =
            new HashMap<>();

        private static boolean sameLogicalFinding(
            Finding left, Finding right
        ) {
            // Với retry cùng run, evaluatedAt có thể khác.
            return Objects.equals(left.key(), right.key())
                && Objects.equals(left.source(), right.source())
                && left.outcome() == right.outcome()
                && Objects.equals(
                    left.reasonCode(), right.reasonCode()
                )
                && Objects.equals(
                    left.fieldPath(), right.fieldPath()
                )
                && Objects.equals(
                    left.evidence(), right.evidence()
                )
                && Objects.equals(
                    left.evidenceRef(), right.evidenceRef()
                );
        }

        void persist(ValidationResult evaluation) {
            Objects.requireNonNull(evaluation);
            SourceLocator existingSource =
                sources.get(evaluation.recordVersionId());
            if (existingSource != null
                    && !existingSource.equals(
                        evaluation.locator()
                    )) {
                throw new IllegalStateException(
                    "Record version changed its source"
                );
            }
            // Kiểm mọi conflict trước khi ghi, tránh partial
            // write trong ví dụ single-thread.
            for (Finding next : evaluation.ruleResults()) {
                if (!Objects.equals(
                        next.key().recordVersionId(),
                        evaluation.recordVersionId()
                    )
                    || !Objects.equals(
                        next.source(), evaluation.locator()
                    )) {
                    throw new IllegalStateException(
                        "Finding has mismatched lineage"
                    );
                }
                Finding previous = results.get(next.key());
                if (previous != null
                        && !sameLogicalFinding(
                            previous, next
                        )) {
                    throw new IllegalStateException(
                        "Conflicting result for same key"
                    );
                }
            }
            sources.putIfAbsent(
                evaluation.recordVersionId(),
                evaluation.locator()
            );
            for (Finding next : evaluation.ruleResults()) {
                results.putIfAbsent(next.key(), next);
            }
        }

        int storedFindingCount() {
            return results.size();
        }

        int distinctFailedRecords() {
            return (int) results.values().stream()
                .filter(f -> f.outcome() == Outcome.FAIL)
                .map(f -> f.key().recordVersionId())
                .distinct().count();
        }

        long failedFindingCount() {
            return results.values().stream()
                .filter(f -> f.outcome() == Outcome.FAIL)
                .count();
        }
    }

    public static void main(String[] args) {
        RunContext run = new RunContext(
            "dq-example-run-v1", "orders-rules-v3",
            "ingest-example-001",
            Instant.parse("2026-12-10T05:00:00Z"),
            Instant.parse("2026-12-10T05:01:00Z")
        );

        RawRecordVersion r001 = new RawRecordVersion(
            "R001",
            new SourceLocator(
                "partner_portal", "ingest-example-001",
                "object-version-v1",
                "CSV_LOGICAL_RECORD_ORDINAL", "1",
                "restricted:raw/record-R001", "digest-R001"
            ),
            true, null,
            Map.of(
                "customer_id", "",
                "quantity", "3",
                "unit_price_minor", "100000",
                "total_minor", "500000"
            )
        );

        RawRecordVersion r002 = new RawRecordVersion(
            "R002",
            new SourceLocator(
                "partner_portal", "ingest-example-001",
                "object-version-v1",
                "CSV_LOGICAL_RECORD_ORDINAL", "2",
                "restricted:raw/record-R002", "digest-R002"
            ),
            true, null,
            Map.of(
                "customer_id", "internal-customer-ref",
                "quantity", "1",
                "unit_price_minor", "100000",
                "total_minor", "100000"
            )
        );

        RawRecordVersion r003 = new RawRecordVersion(
            "R003",
            new SourceLocator(
                "partner_portal", "ingest-example-001",
                "object-version-v1",
                "CSV_LOGICAL_RECORD_ORDINAL", "3",
                "restricted:raw/record-R003", "digest-R003"
            ),
            false, "CSV_COLUMN_COUNT_MISMATCH", Map.of()
        );

        List<ValidationResult> evaluated = List.of(
            validate(run, r001),
            validate(run, r002),
            validate(run, r003)
        );
        InMemoryJournal journal = new InMemoryJournal();

        for (ValidationResult result : evaluated) {
            journal.persist(result);
            System.out.println(
                result.recordVersionId()
                + " => " + result.initialDisposition()
                + ", failed_findings=" + result.failureCount()
            );
        }

        // Retry trên cùng run/raw không sinh thêm findings.
        journal.persist(validate(run, r001));

        System.out.println(
            "distinct_failed_records="
                + journal.distinctFailedRecords()
        ); // 2
        System.out.println(
            "failed_findings=" + journal.failedFindingCount()
        ); // 3
        System.out.println(
            "all_rule_result_rows="
                + journal.storedFindingCount()
        ); // 7 = 3 + 3 + 1
    }
}
```

### 13.1. Đọc kết quả Java

| Record | Outcome parser | Outcome customer | Outcome amount | Findings FAIL | Xử lý ban đầu |
| --- | --- | --- | --- | ---: | --- |
| R001 | PASS | FAIL | FAIL | 2 | QUARANTINE_CANDIDATE |
| R002 | PASS | PASS | PASS | 0 | RULE_SET_PASSED |
| R003 | FAIL | Chưa chạy vì không parse | Chưa chạy vì không parse | 1 | QUARANTINE_CANDIDATE |

**`QUARANTINE_CANDIDATE` là đề xuất cho workflow theo policy.** Một hàm Java không có quyền tự quyết mọi data product phải quarantine; với một số lỗi, producer được xin correction, với số khác, batch phải chặn toàn bộ.

### 13.2. Những lựa chọn cố ý của ví dụ

1. `SourceLocator` chứa batch, version, locator và raw ref; **không phụ thuộc vào business ID** bị sai hoặc thiếu.
2. `BigInteger` tính tiền đơn vị nhỏ nhất chính xác, không dùng `double` để đối soát số tiền tài chính. Công thức `quantity×unit_price` là **hợp đồng giả định**; nếu nghiệp vụ có thuế/phí/giảm giá, phải dùng công thức được phê duyệt.
3. `Map.copyOf(fields)` yêu cầu các value không phải `null`. Field thiếu được biểu diễn bằng key vắng mặt hoặc chuỗi rỗng. Nếu parser trả `null`, cần chuyển sang kiểu missingness được kiểm soát trước DTO.
4. `safeParserReason` chỉ chấp nhận mã đã biết; không đưa nguyên `Exception.getMessage()`, stack trace chứa raw/PII vào public logs.
5. `FindingKey` gắn `run_id + record_version_id + rule_id/version + ordinal`, để retry không nhân đôi.
6. `sameLogicalFinding` cho phép cùng logical result được ghi lại với `evaluatedAt` khác; **không chấp nhận thay đổi outcome, evidence hoặc lineage** mà không có run/revision mới.
7. `InMemoryJournal` không thread-safe, không durable, không kiểm quyền. Production cần **transaction, unique constraints, immutable evidence và outbox**.
8. Code chỉ chạy ba rule parse, required customer và amount. Nó **không chứng minh source manifest hoàn chỉnh, không kiểm nguồn tham chiếu, không chấm quality score và không gọi publish**; các lớp đó thuộc pipeline.
9. `rawSha256` trong ví dụ là chuỗi giả lập `digest-R001`, không phải digest SHA-256 thật. Trong hệ thống, digest phải được tính và kiểm tra trên đúng bytes bằng thư viện chuẩn.
10. Nếu cùng raw được kiểm tra lại với **rule set mới**, tạo `run_id` mới. Nếu đối tác sửa raw, tạo `record_version_id` mới và liên kết remediation, không thay trường trên R001.

### 13.3. Bảo vệ dữ liệu nhạy cảm khi tạo finding

Một anti-pattern nguy hiểm:

```java
// KHÔNG dùng trong production:
// logger.error("Invalid customer: " + rawCustomerId);
// throw new RuntimeException("Bad row: " + rawCsvLine);
```

Thay bằng:

```text
rule_id        = DQ.ORDER.REQUIRED_CUSTOMER_ID
reason_code    = REQUIRED_FIELD_MISSING
field_path     = $.customer_id
observed_state = MISSING_OR_BLANK
raw_ref        = restricted:raw/record-R001
source_locator = ingest-example-001 / ordinal 1
```

**Khả năng giải thích không đòi hỏi mọi người thấy plaintext.** Reviewer có quyền có thể truy hồi bản gốc qua evidence service được audit; dashboard chỉ cần reason code, field path, số lượng, thời gian và scope đủ khoanh vùng.

## 14. Kiến trúc quarantine và dead-letter: lưu để xử lý, không phải bãi rác

### 14.1. Ba vùng dữ liệu có trách nhiệm khác nhau

Một kiến trúc dễ kiểm toán có thể tách:

| Vùng | Nội dung | Quyền và quy trình |
| --- | --- | --- |
| **Raw evidence store** | Bytes nguồn nguyên bản theo object/message version, checksum, source metadata | Hạn chế cao, audit mỗi lần đọc, retention có kiểm soát |
| **DQ metadata / finding store** | Record locator, run, rule/version, outcome, reason, sanitized evidence và refs | Quyền đọc theo vai trò, dùng cho dashboard/triage |
| **Quarantine / remediation workflow** | Case, owner, trạng thái, quyết định, correction version, release eligibility | Quyền chuyển trạng thái riêng, audit và approval |

Lưu dữ liệu lỗi không đồng nghĩa phải **copy toàn bộ raw vào bảng quarantine**. Có thể giữ raw một lần và để case trỏ tới record version. Nhưng phải kiểm tra việc dùng con trỏ **có thể truy hồi đúng phiên bản**; không trỏ tới file `latest.csv` dễ bị ghi đè.

### 14.2. Dead-letter queue (DLQ) có thể chứa những gì?

Một DLQ/event chuyên dụng thường phù hợp để vận chuyển thông báo:

```json
{
  "event_type": "DATA_QUALITY_REJECTED_RECORD",
  "message_version": "1.0.0",
  "source_system": "partner_portal",
  "source_batch_id": "ingest-example-001",
  "record_version_id": "R001",
  "raw_evidence_ref": "restricted:raw/record-R001",
  "evaluation_run_id": "dq-example-run-v1",
  "finding_refs": [
    "restricted:missing-customer-R001",
    "restricted:amount-R001"
  ],
  "primary_reason_code": "AMOUNT_MISMATCH",
  "case_id": "Q001",
  "quarantine_state": "QUARANTINED",
  "published_at": "2026-12-10T05:03:00Z"
}
```

Đây là **thông báo có nguồn và refs**, không phải “gói raw đầy đủ” phát ra cho mọi subscriber. DLQ cần retention, ACL, DLQ consumer policy và kiểm soát replay; có thể chứa PII qua metadata hoặc ID liên kết nên không mặc nhiên là dữ liệu không nhạy cảm.

**Đừng bỏ event vào DLQ rồi commit source offset trước khi metadata/raw evidence được lưu an toàn** nếu quy trình phụ thuộc khả năng điều tra. Ngược lại, nếu hai bước không chung transaction, cần **outbox pattern**, reconciliation và retry idempotent để không có case mất event hoặc event không có case.

### 14.3. Quarantine không được phá mẫu số DQ

Một anti-pattern:

```text
Raw expected 10.000
  -> filter invalid 120
  -> store 9.880 records only
  -> compute completeness/validity on 9.880 "clean" rows
  -> dashboard says 100%
```

Tỷ lệ “100% trên phần đã lọc sạch” không trả lời chất lượng đầu vào. Cần lưu:

\[
\text{Invalid record rate}
=\frac{\#\text{distinct rejected record versions}}
{\#\text{eligible captured record versions}},
\]

\[
\text{Quarantine share}
=\frac{\#\text{distinct quarantined records}}
{\#\text{eligible captured records}}.
\]

Trong tình huống 120/10.000, tỷ lệ bị cách ly là **1,2%**. `failed_findings=185` là **số rule violations**, không tính `185/10.000` rồi gọi đó là tỷ lệ record lỗi. Với dữ liệu missing từ manifest, còn phải theo dõi **số record kỳ vọng chưa hề được capture** riêng; chúng không thuộc mẫu số captured.

### 14.4. Khi nào cách ly record, khi nào chặn cả batch?

| Lỗi | Quyết định có thể phù hợp | Điều kiện |
| --- | --- | --- |
| Một contact thiếu optional field | Gắn warning, tiếp tục một số use case | Policy cho phép và không mất quyền/ý nghĩa |
| Một đơn thiếu khóa thanh toán trọng yếu | Quarantine record hoặc chặn partition | Risk tier và reconciliation |
| Một file 100% parse failed | Chặn cả batch, incident parsing/producer | Không làm như tất cả dòng có lỗi độc lập không liên quan |
| Ledger sum không cân | Chặn batch/data product | Không tự bỏ một số dòng để sum khớp |
| Nguồn tham chiếu chưa finalized | Hold/retry evaluation | Không kết luận source row invalid |
| Rare combination theo baseline | Review candidate, không tự chặn | Có đánh giá sai số và mục đích sử dụng |
| Rule implementation lỗi | `EVALUATION_ERROR`, sửa engine và replay | Không gắn trách nhiệm dữ liệu nguồn |

Một record được quarantine **không luôn cho phép 9.999 record còn lại phát hành**. Gate về **toàn batch, nguồn đầy đủ, tổng tiền và kỳ dữ liệu** có thể đòi tất cả bản ghi hợp lệ. Hợp đồng data product quyết định phạm vi cho phép.

### 14.5. Một cửa sổ retry không được xóa bằng chứng

Nếu hệ thống kiểm tra timeout 3 lần:

```text
attempt 1: EVALUATION_ERROR
attempt 2: EVALUATION_ERROR
attempt 3: successful FAIL on amount mismatch
```

Nên lưu **execution attempts** riêng khỏi **logical evaluation result**:

```text
evaluation_run_id
evaluation_attempt_id
started_at, ended_at
execution_state
error_class_sanitized
retryable
source/raw checksum
final_logical_outcome
```

Một attempt lỗi hạ tầng **không** phải ba findings invalid. Khi attempt thành công, ta có thể tạo một logical result `FAIL` cho record/rule/run và giữ lịch sử các attempts để phân tích độ ổn định pipeline.

## 15. An toàn dữ liệu, quyền riêng tư và chính sách lưu giữ

### 15.1. Tại sao kho lỗi thường nhạy cảm hơn kho dữ liệu thường?

Dữ liệu lỗi có thể chứa những giá trị mà hệ thống chính **đã từ chối**:

- Email/địa chỉ/số điện thoại sai chuẩn hoặc có ký tự bất thường.
- Thông tin tài khoản hoặc định danh lẽ ra không được đưa vào field này.
- Text rất dài chứa thông tin người dùng, tokens hoặc nội dung hệ thống.
- Payload lỗi parser với nội dung chưa sanitize.
- Các bản ghi trùng dễ làm lộ hồ sơ hai người nếu ghép nhầm.

Một log `"invalid input: " + rawPayload` có thể biến hệ thống logging vốn nhiều người đọc thành **điểm rò rỉ dữ liệu**.

**Biện pháp:**

1. Raw store **mã hóa và phân quyền**, truy cập qua service/audit.
2. DQ metadata chứa **reason codes, field paths, masked/tổng hợp** thay vì raw plaintext khi không cần.
3. Review UI áp **role-based/attribute-based access**, tách quyền xem evidence và quyền duyệt correction.
4. Log lỗi parser bằng **mã lỗi được kiểm soát**, không ghi stack trace/raw vào telemetry rộng.
5. Áp retention/delete đúng quy định lên **raw, quarantine, DLQ, backups, cache, exports và ticket attachments**.
6. Không tự coi hash email/số giấy tờ là ẩn danh; có nguy cơ dò ngược với miền nhỏ.
7. Bảo vệ cả source refs/object paths nếu tên file hoặc key có PII.

### 15.2. Khả năng audit không đồng nghĩa giữ PII vô hạn

Có thể có nhu cầu kiểm toán kết quả DQ sau nhiều tháng nhưng raw chỉ được lưu ngắn hơn theo retention đã duyệt. Cần phân biệt:

```text
record-level raw evidence: may expire under retention policy
aggregated metrics + redacted reason codes: may be retained
decision provenance: retained if lawful and necessary
replay capability: limited once raw/reference snapshots expire
```

Khi raw bị xóa hợp lệ, cập nhật trạng thái evidence `EXPIRED` hoặc `REDACTED` theo audit policy. **Không tự khôi phục từ DLQ/backups trái chính sách**. Nếu yêu cầu kiểm toán bắt buộc giữ dữ liệu, phải xác định cơ sở pháp lý, chủ sở hữu, phạm vi và thời hạn lưu **trước khi thiết kế**, không chờ sự cố rồi mới giữ tất cả.

### 15.3. Chống sửa đè và tái tạo lịch sử giả

Một bảng `dq_record_rule_results` không tự bất biến chỉ nhờ `PRIMARY KEY`. Để bảo vệ lịch sử:

- Hạn chế `UPDATE/DELETE` trên raw envelopes, rule results và case audit events; append version mới.
- Kết hợp **object versioning/immutability controls** nơi phù hợp và checksum.
- Phân biệt kết quả **mới nhất** với kết quả **đã có tại cutoff**.
- Giữ `supersedes`/`corrected_from` khi sửa source hoặc rule.
- Ghi actor, process identity và thời điểm của thao tác quan trọng.
- Tách quyền quản lý policy và quyền duyệt ngoại lệ khỏi tài khoản thực thi pipeline.
- Kiểm định khả năng **reproduce** từ cùng raw/rule/reference snapshots khi retention cho phép.

**Một sai lầm phổ biến:** sửa trực tiếp `raw_payload` của record lỗi cho đến khi rule PASS. Việc đó phá bằng chứng rằng đầu vào từng sai. Cách đúng là **source correction mới có lineage** và kết quả đánh giá mới.

## 16. Chỉ số và giám sát vòng đời dữ liệu lỗi

Một dashboard DQ nên trả lời **bao nhiêu lỗi, ở đâu, từ nguyên nhân nào, còn tồn đọng bao lâu và sau sửa có thực sự hết lỗi không**.

### 16.1. Định nghĩa chỉ số và mẫu số

| Metric | Định nghĩa | Lưu ý |
| --- | --- | --- |
| `expected_source_records` | Số record/kỳ theo manifest được chốt | Phân biệt missing source và captured invalid |
| `captured_source_records` | Số source record versions nhận được đúng cutoff | Bắt cả parse failures |
| `evaluated_record_versions` | Số bản record đủ rule coverage | Không suy từ `0 FAIL` |
| `distinct_invalid_records` | Số record có ≥1 FAIL trong run | Không cộng số findings |
| `failed_findings` | Số rows FAIL theo rule/field | Có thể nhiều findings trên 1 record |
| `review_candidate_records` | Số record có nghi vấn chưa xác minh | Không trộn confirmed invalid |
| `evaluation_error_records` | Số record chưa đánh giá được do engine | Không ghi là lỗi nguồn |
| `reference_not_ready_records` | Số record chờ nguồn chuẩn | Tách khỏi invalid |
| `quarantined_record_count` | Số distinct records đang cách ly trong scope | Có thể khác distinct FAIL nếu policy khác |
| `open_cases_by_age` | Số case đang mở theo thời gian tồn | Backlog, SLA, ưu tiên |
| `reopened_case_count` | Case từng resolved nhưng có vấn đề mới | Cần phân biệt same/new version |
| `correction_recheck_pass_rate` | Số bản sửa qua toàn bộ kiểm tra / số bản sửa đã hoàn tất review | Không chỉ một rule |
| `source_origin_coverage` | Record lỗi có locator và raw ref hợp lệ / total lỗi | Ref có thể hết hạn |
| `evidence_retrieval_success` | Evidence refs truy hồi được dưới kiểm tra quyền / refs đã thử hợp lệ | Không công khai raw |
| `duplicate_processing_conflicts` | Same dedup key nhưng payload/evidence khác | Phát hiện replay/nondeterministic |
| `source_frame_mismatch_count` | Batch có expected≠captured | Không gọi riêng là record-level fail |

Ví dụ với 10.000 captured và 120 distinct invalid:

\[
\text{Invalid Record Rate}
=\frac{120}{10.000}=1,2\%.
\]

Với 185 FAIL findings:

\[
\text{Findings per Invalid Record}
=\frac{185}{120}\approx1,54.
\]

Chỉ số `1,54` **không** có nghĩa mỗi record đều có 1,54 lỗi — đó là số trung bình theo run. Nó có thể tăng do thêm rule mới dù data quality nguồn không đổi. Nên luôn hiển thị **rule set version** và số rule áp dụng khi so theo thời gian.

### 16.2. SQL: số case theo trạng thái và tuổi case

Ví dụ chạy tại một cutoff cố định:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-11 12:00:00+07'
        AS evaluation_as_of
),
scoped AS (
    SELECT
        c.case_id, c.owner_team, c.case_state,
        c.opened_at, r.source_batch_id,
        b.source_system,
        p.evaluation_as_of,
        p.evaluation_as_of - c.opened_at AS case_age
    FROM dq_quarantine_cases AS c
    JOIN dq_source_record_versions AS r
      ON r.source_batch_id = c.source_batch_id
     AND r.record_version_id = c.record_version_id
    JOIN dq_source_batches AS b
      ON b.source_batch_id = r.source_batch_id
    CROSS JOIN params AS p
    WHERE c.opened_at <= p.evaluation_as_of
      AND c.case_state NOT IN (
          'RESOLVED_CORRECTED',
          'CLOSED_VALID_AS_IS',
          'CLOSED_REJECTED'
      )
)
SELECT
    source_system,
    owner_team,
    case_state,
    COUNT(*) AS open_case_n,
    COUNT(*) FILTER (
        WHERE case_age >= INTERVAL '24 hours'
    ) AS open_over_24h_n,
    MAX(case_age) AS oldest_open_age
FROM scoped
GROUP BY source_system, owner_team, case_state
ORDER BY open_over_24h_n DESC, open_case_n DESC;
```

**Lưu ý lịch sử:** Bảng `dq_quarantine_cases.case_state` là **trạng thái hiện tại**, không phải trạng thái **đã tồn tại tại cutoff quá khứ**. Nếu dùng `evaluation_as_of` ở quá khứ, phải xây state tại cutoff từ `dq_case_state_events` hoặc snapshot lịch sử. Truy vấn trên chỉ phù hợp cho **báo cáo tình trạng case hiện hành** với một cutoff hiện tại đã qua, không tái tạo snapshot quá khứ tự động.

### 16.3. SQL: lỗi theo nguồn và run, đừng đếm retry

```sql
SELECT
    b.source_system,
    f.run_id,
    COUNT(*) FILTER (
        WHERE f.outcome = 'FAIL'
    ) AS fail_findings,
    COUNT(DISTINCT f.record_version_id) FILTER (
        WHERE f.outcome = 'FAIL'
    ) AS affected_records,
    COUNT(DISTINCT f.record_version_id) FILTER (
        WHERE f.outcome = 'EVALUATION_ERROR'
    ) AS evaluator_error_records,
    COUNT(DISTINCT f.record_version_id) FILTER (
        WHERE f.outcome = 'REFERENCE_NOT_READY'
    ) AS reference_pending_records
FROM dq_record_rule_results AS f
JOIN dq_source_batches AS b
  ON b.source_batch_id = f.source_batch_id
JOIN dq_evaluation_runs AS v
  ON v.run_id = f.run_id
 AND v.source_batch_id = f.source_batch_id
WHERE v.run_state = 'FINALIZED'
GROUP BY b.source_system, f.run_id
ORDER BY b.source_system, f.run_id;
```

**Các dòng chỉ chứa PASS cũng có trong bảng results**, nhưng không tăng số findings FAIL. Các kết quả run `FAILED` không được dùng để kết luận chất lượng nguồn; cần báo riêng các run/attempt lỗi để không giấu tình trạng đánh giá chưa hoàn tất.

### 16.4. Alert có thể hành động

| Tín hiệu | Alert/owner đề xuất |
| --- | --- |
| Một nguồn đột ngột tăng `CSV_COLUMN_COUNT_MISMATCH` | Incident schema/producer release; owner ingestion |
| `AMOUNT_MISMATCH` tăng nhưng rule version đổi | So shadow run hai rule; owner rule + partner |
| `REFERENCE_NOT_READY` quá SLA | Reference freshness; owner master/reference |
| Số case OPEN > hạn | Backlog escalation theo severity/owner |
| Một case bị retry 1.000 lần | Idempotency/backoff issue, không tạo 1.000 case mới |
| Raw evidence ref không truy hồi được | Incident lineage/evidence retention |
| Bản sửa đã nhận nhưng không được đánh giá lại | Workflow gap; owner remediation |
| Cùng dedup key có hai nội dung khác nhau | Integrity conflict; chặn và điều tra |
| Số records bị quarantine rất thấp nhưng expected manifest thiếu nhiều | Source coverage incident; không coi tỷ lệ lỗi thấp là tốt |

Có thể nhóm các finding cùng `(source_system,producer_version,rule_id,reason_code,window)` thành một incident; tuy nhiên phải giữ **mapping từ group incident tới các record versions** khi cần đối soát hoặc remediation.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ lưu `error_count` | Không truy ngược được dòng nguồn và nguyên nhân | Record locator, findings và case refs |
| Dùng `business_key` làm khóa duy nhất của raw lỗi | Key đang lỗi có thể NULL/trùng | Qualified source locator + immutable record version |
| Chỉ lưu đường dẫn file, không lưu object version/checksum | File bị ghi đè làm replay sai | Immutable object version/ref và digest |
| Xem CSV physical line giống logical record ordinal | Quoted multiline làm lệch vị trí | Parser contract, logical ordinal/byte offset |
| Gộp nhiều findings của một record thành một câu `bad data` | Mất bằng chứng từng rule | Một bản gốc – nhiều rule results |
| Coi `error_message` của exception là nguyên nhân | Có thể lộ raw hoặc kết luận sai | Controlled reason code, sanitized metadata |
| Đồng nhất rule failure với root cause của producer | Đổ lỗi sai khi rule bug | Tách failure reason, hypothesis, verified cause |
| Coi `REFERENCE_NOT_READY` là dữ liệu nguồn invalid | KPI nguồn tăng lỗi giả | Outcome chờ tham chiếu riêng |
| Coi `EVALUATION_ERROR` là FAIL của record | Một sự cố SQL làm “mọi dữ liệu sai” | Hạ tầng retry, evaluation incident riêng |
| Một rule không có result ⇒ mặc định PASS | Bỏ lọt lỗi do timeout/skip | Expected rule manifest và coverage |
| `NULL` được `COALESCE(...,0)` rồi coi không lỗi | Từ không đo thành số 0 | INDETERMINATE/NOT_EVALUATED |
| Đếm 185 findings thành 185 invalid records | Phóng đại tỷ lệ record lỗi | `COUNT(DISTINCT record_version_id)` |
| Lọc 120 lỗi rồi tính KPI trên 9.880 còn lại | Tỷ lệ “sạch” giả | Báo raw/eligible/invalid/quarantine riêng |
| Dùng `ON CONFLICT DO NOTHING` không so payload | Mất conflict thực sự | So checksum/evidence và báo CONFLICT |
| Ghi một case mới cho mỗi retry | Backlog bị nhân bản | Idempotency key, logical run vs attempts |
| Commit Kafka offset trước khi raw/quarantine durable | Mất record không thể replay | Outbox/checkpoint ordering |
| Cập nhật trực tiếp raw record sau correction | Mất lịch sử nguồn ban đầu | Raw version mới + remediation link |
| Chuyển case RESOLVED mà không re-evaluate | Lỗi có thể vẫn tồn tại | Re-run full applicable rule set |
| Xóa finding FAIL sau khi sửa rule | Không audit được việc từng bị chặn | Preserve run history và supersedes |
| Tạo một record giả cho nguồn thiếu cả partition | Sai grain của incident | Batch/partition-level incident |
| Copy plaintext raw vào DLQ, alert và ticket | Rò rỉ dữ liệu nhạy cảm | Source refs, ACL, sanitized evidence |
| Giữ raw vô hạn vì “cần audit” | Trái retention và tăng rủi ro | Retention hợp lệ, redacted audit, replay limited |
| So số lỗi hai kỳ mà không xem rule version | Đổi rule bị nhầm thành thay đổi chất lượng | Phân tách source/model/rule version |
| Một lần parser fail bị tính cho tất cả field-level rules | Phóng đại FAIL | Rule dependencies và scope applicability |
| Đếm số record đã tới rồi kết luận manifest đủ | Có thể missing+duplicate bù nhau | Source locator, IDs, checksum và manifest |
| Lấy raw ref hết hạn làm evidence đầy đủ | Không thể chứng minh nguồn trong tương lai | Evidence availability/expiry status |
| Để worker tự đổi severity và waiver khi dashboard đỏ | Che lỗi nghiêm trọng | Governance/approval/version |

## 18. Kiểm thử chức năng, dữ liệu và luồng xử lý

Một bài kiểm thử đúng phải bao phủ **vị trí nguồn, reason code, khả năng replay và trạng thái sau khi xử lý**, không chỉ “đã tạo 120 dòng trong quarantine table”.

| Test ID | Đầu vào/tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Một record có hai rule FAIL | Một raw version, **hai findings**, một case theo policy |
| T02 | Record có business ID null | Vẫn lưu được bằng source locator |
| T03 | Hai source khác cùng `order_id` | Không ghi đè raw/evidence khác |
| T04 | Một source batch có hai dòng cùng business ID | Hai physical records riêng; rule uniqueness kiểm sau |
| T05 | CSV quoted field chứa xuống dòng | Locator dùng logical record/byte range theo parser |
| T06 | File bị ghi đè cùng tên đường dẫn | Object version/checksum khác, không replay nhầm |
| T07 | Một record parse fail | Chỉ rule raw parse FAIL; field rules chưa chạy/applicability đúng |
| T08 | Một source kỳ vọng file nhưng file không đến | Batch/partition incident, không bịa record |
| T09 | Reference snapshot chưa FINALIZED | `REFERENCE_NOT_READY`, không gắn orphan chắc chắn |
| T10 | SQL timeout | `EVALUATION_ERROR` và retry, không tính như invalid source |
| T11 | Rule không có result | `NOT_EVALUATED` nhờ expected manifest |
| T12 | Rule có hai FAIL findings cho các field khác nhau | Ghi hai findings có identity ổn định, một affected record |
| T13 | Same run/record/rule/field retry giống hệt | Idempotent: không tăng finding count |
| T14 | Same dedup key nhưng outcome/evidence thay đổi | `CONFLICTING_RESULT`, không lặng lẽ bỏ |
| T15 | Ghi quarantine thành công nhưng publish DLQ thất bại | Outbox/retry, không mất event hoặc nhân case |
| T16 | Commit consumer offset khi DB lưu lỗi thất bại | Offset không được coi hoàn tất; replay idempotent |
| T17 | Hai reviewer chuyển cùng case từ state cũ | Một transaction thắng; người còn lại nhận conflict |
| T18 | Sửa bản gốc trong cùng source object version | Từ chối overwrite, yêu cầu version/correction mới |
| T19 | Re-evaluate raw version cũ với rule version mới | Run mới, giữ findings lịch sử |
| T20 | Producer gửi correction cho cùng order ID | New raw version và remediation link |
| T21 | Correction làm hết AMOUNT_MISMATCH nhưng tạo orphan FK | Case chưa được giải quyết cho data product yêu cầu FK |
| T22 | Reviewer chứng minh rule bug, source đúng | `CLOSED_VALID_AS_IS` có evidence; không xóa FAIL lịch sử |
| T23 | Record bị quarantine rồi bị loại khỏi data product | Coverage và số excluded vẫn được báo |
| T24 | Bản ghi nguồn chứa email/số tài khoản | Telemetry chỉ có reason/mask/ref; raw được giới hạn quyền |
| T25 | Evidence raw ref đã hết hạn theo retention | Đánh dấu unavailable; replay limitation, không tạo raw giả |
| T26 | Nguồn lỗi 100% sau schema rollout | Batch-level incident, group mapping tới record |
| T27 | Cùng lỗi 100.000 records | Không gửi 100.000 email; grouped alert và per-record evidence |
| T28 | Số lỗi FAIL giữa hai run tăng sau rule update | Báo rule version, shadow comparison và nguồn |
| T29 | Batch expected 10.000, captured 9.800, FAIL 0 | Không tuyên dữ liệu sạch toàn nguồn; có coverage incident |
| T30 | Case resolved nhưng historical as-of report yêu cầu trước correction | Đọc history as-of, không dùng case_state hiện tại |
| T31 | Nhiều kết quả PASS và FAIL cho cùng rule/run không có multi-item contract | Báo conflict, chặn release |
| T32 | Mất source batch ID nhưng còn record | Từ chối data envelope không có provenance; không chỉ ghi “unknown” |

### 18.1. Kiểm thử SQL–Java parity

Để cùng một rule và một raw snapshot cho kết quả tương đương:

1. Chuẩn bị fixture với `raw_ref,source_batch_id,source_locator,record_version_id` và tất cả field versions.
2. So danh mục `expected_rules`, `rule_id/version`, applicability, outcome và `reason_code`.
3. So `field_path`, đơn vị số tiền, cách làm tròn, NULL/blank và parser semantics.
4. So `affected_record_n` độc lập với `failed_finding_n`.
5. Khi một record có nhiều lỗi, so **tập findings** theo identity ổn định, không theo thứ tự bất kỳ.
6. Test retry/dedup ở cùng run và re-evaluation ở **run mới**, giữ raw version.
7. Test người dùng không đủ quyền **không đọc được raw**, dù xem được số lượng lỗi.
8. Test có thể build **as-of view** hoặc nói rõ giới hạn khi nguồn/evidence đã hết retention.

Nếu hai engine khác nhau, không chọn engine cho ít lỗi hơn rồi coi nó là đúng. Phải mở `EVALUATOR_DISAGREEMENT`, đối chiếu rule semantics và dữ liệu đầu vào.

### 18.2. Kiểm thử vận hành và hiệu năng

- **Load:** Có thể lưu findings cho batch một triệu record mà không phải ghi một JSON payload khổng lồ trên mỗi row không?
- **Hot keys:** Một source duy nhất lỗi nặng có làm nghẽn tất cả partition/case queues không?
- **Index:** Truy vấn `record_version_id, source_batch_id, run_id, rule_id, case_state` có đáp ứng SLA không?
- **Storage growth:** Số findings tăng do rule nhiều hơn, raw object retention, archived runs có được dự báo dung lượng không?
- **Backpressure:** Khi quarantine sink bị chậm, có giữ checkpoint đúng và không tự drop input không?
- **Retries:** Backoff, idempotent writes, poisoned messages, alert escalation có hoạt động không?
- **PII/security:** Tệp lỗi, UI, logs, DLQ, exports có áp đúng quyền/retention không?
- **Recovery:** Có thể tái dựng case projection từ audit events, và phát hiện projection thiếu event không?

## 19. Bài tập thực hành

### 19.1. Tình huống 1 — record lỗi và số findings

Một batch `B2026` nhận từ đối tác qua object store:

```text
batch_id = B2026
source_system = partner_orders
source_object_ref = restricted:raw/orders-20261210
source_object_version = v1
expected_record_n = 1.000
captured_record_n = 1.000
rule_set_version = orders-rules-v3
```

Trong 1.000 record versions:

| Nhóm | Số record | Findings mỗi record |
| --- | ---: | --- |
| Thiếu customer ID nhưng amount đúng | 8 | 1 |
| Amount sai nhưng customer có | 10 | 1 |
| Vừa thiếu customer vừa amount sai | 5 | 2 |
| Không parse được CSV | 2 | 1 parse FAIL; không có field-level outcome |
| Qua các rule trong bài | 975 | 0 FAIL |

Giả sử các nhóm **không chồng nhau ngoài nhóm đã nêu**, các record qua rule đã có coverage đầy đủ và cả 25 record lỗi được quarantine riêng.

**Câu hỏi:**

1. Có bao nhiêu **distinct invalid records**? Có bao nhiêu **failed findings**?
2. Tỷ lệ invalid record trên **captured** là bao nhiêu? Có được dùng `findings/captured` để thay thế không?
3. Có bao nhiêu quarantine cases nếu policy mở một case mỗi record version bị FAIL?
4. File bị ghi đè ở cùng `source_object_ref` nhưng object version chuyển `v2`. Cần tạo ID/version mới ra sao?
5. Một dòng có `order_id=NULL`. Vẫn truy ngược bản nguồn bằng những trường nào?
6. Nếu parser không đọc được record số 35, có được tự tạo `AMOUNT_MISMATCH` dựa trên bytes khó parse không?
7. Nếu expected manifest báo 1.200 records thay vì 1.000, kết luận coverage nào cần ghi? Có thể nói 2,5% lỗi toàn nguồn kỳ vọng không?
8. Viết SQL đếm `COUNT(DISTINCT record_version_id) FILTER (WHERE outcome='FAIL')` và so với `COUNT(*) FILTER (WHERE outcome='FAIL')`.

### 19.2. Tình huống 2 — tìm nguồn phát sinh

Một bản ghi có:

```text
source_system: checkout_partner
source_batch_id: ingest-20261210-07
source_object_ref: restricted:raw/batch-07.csv
source_object_version: obj-v5
locator_type: CSV_LOGICAL_RECORD_ORDINAL
locator_value: 113
record_version_id: RV-113-v1
rule: DQ.ORDER.AMOUNT_RECONCILIATION@2.0.0
reason_code: AMOUNT_MISMATCH
expected_minor: 300000
observed_minor: 500000
```

9. Soạn một **error envelope JSON** với đủ source locator, run/rule/version, reason, observed/expected, raw/evidence refs và cutoff.
10. Vì sao không dùng mỗi `order_id` hoặc `line_number=113` làm khóa record?
11. Nếu raw nằm trong `restricted:raw`, reviewer thường có quyền xem dashboard nhưng **không** có quyền đọc raw, API cần phản ứng thế nào?
12. Nếu source owner nói “đối tác sai”, nhưng sau đó phát hiện validator quên cộng thuế, đâu là **rule failure reason** và đâu là **verified root cause**?
13. Nếu một partner mới có customer ID khác chuẩn nhưng hợp lệ theo policy version mới, có nên xóa finding FAIL của run cũ không?
14. Bạn sẽ lấy `source_sent_at` hay `evaluated_at` làm `event_at` nghiệp vụ khi xác định timeliness?

### 19.3. Tình huống 3 — retry, correction và vòng đời case

Một consumer nhận cùng Kafka record `topic=T, partition=4, offset=77` ba lần do timeout:

```text
Attempt A1: kiểm tra FAIL nhưng DB quarantine timeout.
Attempt A2: đã ghi case, outbox message chưa publish.
Attempt A3: retry sau restart.
```

15. Chọn khóa idempotency nào để không tạo ba raw record versions hoặc ba cases?
16. Nêu thứ tự cần bảo đảm giữa capture raw, ghi findings/case, phát DLQ event và commit input offset.
17. Nếu `ON CONFLICT DO NOTHING` xảy ra nhưng payload checksum khác, xử lý đúng là gì?
18. Nếu producer gửi correction có content khác nhưng cùng `order_id`, phải tạo record version và relation nào?
19. Case R001 đã `QUARANTINED`. Hai reviewer cùng muốn đổi sang hai trạng thái khác nhau. Làm sao tránh lost update?
20. Sau correction, rule amount PASS nhưng rule referential FAIL. Có được `RESOLVED_CORRECTED` ngay không?
21. Phân biệt `REVIEW_REQUIRED`, `REFERENCE_NOT_READY` và `EVALUATION_ERROR` trong run và case.
22. Nếu một source period hoàn toàn mất, bạn tạo record lỗi với ID tự bịa hay tạo incident ở scope nào?

### 19.4. Tình huống 4 — bảo mật, giám sát và tái hiện

23. Có 120 distinct invalid records nhưng 185 failed findings trong 10.000 captured. Tính hai chỉ số: invalid record rate và findings per invalid record.
24. Một số lượng lớn findings mới xuất hiện ngay sau rollout validator v4. Có đủ căn cứ kết luận producer v4 làm sai dữ liệu không?
25. Thiết kế các trường cho grouped incident gồm source, rule, reason, window, affected rows, owner, producer version và evidence refs.
26. Nếu raw object hết retention sau 30 ngày nhưng case vẫn mở sau 45 ngày, hệ thống cần hiển thị giới hạn gì?
27. Vì sao không copy toàn bộ email/số tài khoản vào DLQ và Jira ticket khi lỗi?
28. Thiết kế dashboard phân biệt **source quality** và **quality-evaluation system health**.
29. Viết truy vấn đếm case OPEN theo source và tuổi case, tách dữ liệu hiện hành với lịch sử theo as-of.
30. Liệt kê ít nhất tám trường phải có để một reviewer có thể tái tạo finding cùng rule trên cùng raw snapshot.

### 19.5. Đáp án định hướng

**Câu 1–8:**

- Số distinct invalid records: `8+10+5+2=25`.
- Số findings FAIL: `8×1 + 10×1 + 5×2 + 2×1 = 30`. Hai chỉ số khác nhau vì 5 record vi phạm **hai** rule.
- Invalid record rate `25/1000=2,5%`; số findings trên captured là `30/1000=3%` nhưng **không** phải invalid record rate.
- Nếu mở một case mỗi invalid source record version thì có **25 cases**.
- File `v2` cần **batch/source object version và raw record versions mới**, giữ `v1` có lineage hoặc `supersedes`. Không ghi đè record cũ.
- Business key rỗng vẫn truy hồi bằng `source_system + batch_id + object version + locator_type/value + raw evidence ref/checksum`.
- Parse fail không có field-level values đáng tin; phải lưu `CSV_PARSE_FAIL` và scope/dependency cho parsed rules, không tạo số tiền giả.
- Nếu manifest expected=1.200, captured=1.000 thì có **source coverage gap 200** ở điều kiện count; **2,5% chỉ là tỷ lệ trên captured**. Không suy tỷ lệ invalid toàn nguồn kỳ vọng khi 200 record chưa đến.

**Câu 9–14:**

- Error envelope cần `source_system`, `source_batch_id`, `source_object_ref/version`, `locator_type/value`, `record_version_id`, `raw_evidence_ref`, `evaluation_run_id`, `rule_id/version`, `reason_code`, `field_path`, `observed/expected/delta + unit`, `evidence_ref`, `as_of`, `evaluated_at`, `outcome` và `owner/case_id`; bảo vệ riêng PII.
- `order_id` có thể sai, rỗng hoặc trùng; `line_number` lặp giữa file và không ổn định nếu parser không thống nhất record ordinal.
- Không đủ quyền phải **từ chối truy cập raw**, không trả raw qua một URL hoặc một message lỗi; chỉ cung cấp metadata đã được cho phép.
- Rule failure reason vẫn là `AMOUNT_MISMATCH` trong run cũ; root cause đã xác minh có thể là **VALIDATION_RULE_BUG_MISSING_TAX_COMPONENT**, không phải producer sai.
- Khi policy thay đổi, tạo rule/version/run mới và giữ finding lịch sử của run cũ, kèm decision supersession nếu cần.
- `event_at` dùng thời gian nghiệp vụ xác minh theo contract. `source_sent_at` và `evaluated_at` có mục đích khác, không thay thế ngầm.

**Câu 15–22:**

- Idempotency ở tầng Kafka dựa trên **cluster/topic/partition/offset + source namespace/version** và stable raw identity; run/rule/version thêm vào dedup key findings.
- Raw và metadata/quarantine phải durable theo contract; outbox event được ghi cùng transaction với case nếu cùng DB, rồi worker publish idempotent; source offset/checkpoint chỉ xác nhận sau khi đạt điều kiện an toàn.
- Conflict cùng key nhưng checksum/evidence khác cần **CONFLICTING_RESULT** và điều tra, không lặng lẽ bỏ.
- Correction mới cùng business key là **raw version khác**, liên kết qua `dq_remediation_links` tới case và source version cũ.
- Dùng optimistic version/CAS transaction hoặc row lock; chỉ một transition phù hợp state/version cũ được chấp nhận.
- Recheck amount PASS nhưng FK FAIL thì chưa kết luận data product đã hợp lệ; tiếp tục xử lý theo policy đầy đủ.
- `REVIEW_REQUIRED` là chưa có kết luận lỗi; `REFERENCE_NOT_READY` là nguồn chuẩn chưa sẵn sàng; `EVALUATION_ERROR` là engine chạy lỗi. Không tăng invalid source count từ hai loại sau.
- Thiếu toàn source period → **batch/partition incident**, không tạo raw record giả.

**Câu 23–30:**

- `120/10.000=1,2%` invalid record rate; `185/120≈1,54` findings per invalid record.
- Số findings tăng sau validator rollout có thể do **rule version, field definitions, classification hoặc actual source errors**. Cần shadow compare/rule lineage và kiểm tra nguồn.
- Group incident cần `incident_id, source_system, source_batch/partition, producer_version, rule_id/version, reason_code, business_window, affected_record_count, findings_count, evidence_refs, owner, severity, state`.
- Nếu raw hết retention, phải báo `EVIDENCE_EXPIRED`, giới hạn khả năng replay, không cam kết tái tạo và không khôi phục trái policy.
- Raw có PII phải để trong kho quyền hạn; DLQ/ticket chỉ nên chứa source/evidence refs, mã lỗi và thông tin tối thiểu được phép.
- Dashboard nên tách `FAIL/invalid/quarantine/source coverage` khỏi `EVALUATION_ERROR/retry/ref-not-ready/processing latency`.
- SQL mục 16.2 đo current backlog; muốn số case OPEN tại cutoff quá khứ phải replay audit events/snapshot history thay vì dùng trạng thái hiện tại.
- Ít nhất cần `raw_ref + immutable version/checksum, source batch/locator, record_version_id, evaluation_run_id, rule_id/version, reference_snapshot/as_of, normalized feature/parser version, evidence/reason, policy scope`.

## 20. Checklist khi triển khai lưu dữ liệu lỗi

- [ ] Định nghĩa **mục tiêu sử dụng**, data product, loại lỗi cần lưu và mức rủi ro theo DATA_QUALITY.
- [ ] Xác định **grain/đơn vị nguồn**: record, retry attempt, logical order, file, partition hay batch.
- [ ] Có **expected manifest** và source snapshot đủ điều kiện; không chỉ lấy số dòng đã parse thành công.
- [ ] Ghi `source_system`, `source_batch_id`, object/topic/table, version, locator và thời điểm nguồn.
- [ ] Không dùng một mình business key làm khóa raw; khóa đó có thể đang chính là dữ liệu bị lỗi.
- [ ] Giữ **raw evidence ref bất biến** hoặc lịch sử thay đổi, checksum và parser/schema version phù hợp.
- [ ] Kiểm tra evidence refs truy hồi được với quyền thích hợp trong thời hạn retention đã duyệt.
- [ ] Phân biệt **nguyên nhân rule FAIL**, **giả thuyết root cause**, **root cause đã xác minh** và **hành động sửa**.
- [ ] Dùng taxonomy `reason_code` có owner/version, không chỉ message tự do.
- [ ] Một raw version có thể có **nhiều findings**; một finding phải chỉ rõ run, rule/version, vị trí field và evidence.
- [ ] Tách các outcome `PASS, FAIL, REVIEW_REQUIRED, REFERENCE_NOT_READY, EVALUATION_ERROR, NOT_APPLICABLE`.
- [ ] Có `expected_rule_manifest`; thiếu kết quả không được tự coi PASS, N/A phải có căn cứ scope.
- [ ] Nếu parse thất bại, lưu lỗi ở **raw/parser level**; không bịa field value để tính các rule downstream.
- [ ] Giữ **sample denominator**: expected, captured, eligible, evaluated, invalid distinct, findings, quarantined.
- [ ] Không lấy tổng findings làm số distinct records lỗi; không lấy dữ liệu đã lọc sạch làm tỷ lệ chất lượng đầu vào.
- [ ] Quy định rõ lỗi nào quarantine record, lỗi nào chặn partition/batch/data product.
- [ ] Có **case state** và **append-only audit events**, owner, SLA, reason và evidence khi transition.
- [ ] Đảm bảo concurrent transitions được kiểm soát bằng transaction/CAS/expected state version.
- [ ] Áp **at-least-once + idempotency**, tách logical run khỏi attempts và detection key khỏi business key.
- [ ] Khi một dedup key gặp payload khác, báo conflict, không tự `DO NOTHING` rồi bỏ qua.
- [ ] Nếu dùng queue/DLQ, thiết kế outbox/checkpoint để không mất record hoặc nhân case khi retry.
- [ ] Không sửa trực tiếp raw khi correction; tạo version mới và liên kết `corrected_from/supersedes`.
- [ ] Re-evaluate bộ rule/gates theo scope trước khi đánh `RESOLVED_CORRECTED` hoặc công bố bản sửa.
- [ ] Lưu kết quả lịch sử, reference snapshot, as-of và cách tính để phân biệt bản gốc với bản sửa.
- [ ] Với source period chưa đến, lưu **batch/partition incident**, không tự tạo record giả.
- [ ] Hạn chế PII/raw trong metadata, DLQ, logs và ticket; chỉ dùng controlled evidence refs khi có thể.
- [ ] Áp phân quyền raw/review/approval tách biệt, audit truy cập và retention/xóa hợp lệ.
- [ ] Giám sát source-level invalid rate, finding rate, case backlog, đánh giá lỗi hạ tầng và evidence availability riêng.
- [ ] Đo và báo các mốc `event_at,received_at,evaluated_at,as_of,resolved_at` đúng nghĩa.
- [ ] Khi so batch/runs, giữ `rule_set_version,source_schema_version,producer_version` và đánh giá tác động đổi rule.
- [ ] Viết kiểm thử cho missing key, multi-findings, parse fail, conflict retry, correction, nonresponse, replay và privacy.
- [ ] Không đồng nhất **“case resolved”** với **“raw ban đầu chưa từng lỗi”** hoặc **“data product được phép phát hành”**.

## 21. Ghi nhớ

**Lưu dữ liệu lỗi đúng nghĩa là lưu được một chuỗi bằng chứng: nguồn phát sinh → bản raw/record version → lần đánh giá → quy tắc và nguyên nhân → case xử lý → bản sửa/kiểm tra lại.** Một bộ đếm `invalid_count` không đủ để điều tra; một chuỗi `"bad data"` không đủ để chứng minh lỗi; và việc tự xóa record lỗi khỏi output không làm chất lượng nguồn trở nên tốt hơn.

Trong module **DATA_QUALITY**, hãy ưu tiên **source provenance có thể truy ngược, định danh ổn định, findings có cấu trúc và version, phân biệt lỗi đã xác minh với trạng thái chưa đủ căn cứ, idempotency và audit lịch sử**. PostgreSQL giúp lưu nguồn/findings/cases và thống kê đúng mẫu số; Java giúp tạo kết quả kiểm tra có nguồn gốc và chống ghi lặp; còn **quyền truy cập, retention, remediation có bằng chứng và kiểm tra lại trước phát hành** giúp pipeline xử lý dữ liệu lỗi mà vẫn giữ được tính chính xác, minh bạch và khả năng phục hồi.





