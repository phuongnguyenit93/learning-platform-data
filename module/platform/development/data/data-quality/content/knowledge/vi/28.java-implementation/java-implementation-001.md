# Thiết kế mô hình kết quả kiểm tra và ngữ cảnh đánh giá

Một hệ thống kiểm soát chất lượng dữ liệu phát hiện rằng **hai đơn hàng thiếu nguồn**, **một bản ghi thiếu mã khách hàng**, **một bản ghi thiếu số tiền**, **một email bắt buộc chưa có**, và **hai sự kiện dùng cùng một khóa giao dịch**. Job chạy thành công, mọi dòng đã nhận đều có kết quả đánh giá, và năm bản ghi hợp lệ được chuyển sang bảng fact. Một dashboard chỉ lưu `success=true` rất dễ hiển thị xanh, mặc dù nguồn chưa đầy đủ và các lỗi nghiêm trọng vẫn tồn tại.

Nguyên nhân là đã gộp **sự thành công của chương trình**, **kết quả của phép kiểm**, **quyết định đối với bản ghi** và **quyền sử dụng data product** thành một biến boolean. Để có một pipeline **DATA_QUALITY** đáng tin, chúng ta phải thiết kế **mô hình kết quả kiểm tra (check result)** và **ngữ cảnh đánh giá (evaluation context)** đủ giàu ngữ nghĩa trước khi triển khai thêm quy tắc.

Bài **“Thiết kế mô hình kết quả kiểm tra và ngữ cảnh đánh giá”** thuộc chương **Triển khai với Java**. Mô-đun **DATA_QUALITY** đánh giá chất lượng theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm định dạng. Người học thực hành data profiling, quy tắc và chỉ số, phát hiện bất thường, bản ghi lỗi/quarantine, giám sát pipeline bằng SQL và Java. Bài này cung cấp một thiết kế **Java 17+ dùng record, enum, kiểu bất biến, phân lớp kết quả và ngữ cảnh có phiên bản**, cùng fixture, phép đối soát và bài tập có đáp án.

> **Nguyên lý thiết kế:** Một kết quả chỉ có thể kiểm toán khi trả lời được **kiểm cái gì, trên population nào, ở thời điểm/as-of nào, với phiên bản luật và reference nào, quan sát giá trị nào, đã có đủ bằng chứng chưa, quy tắc cho kết quả gì, và ai được phép sử dụng sau quyết định đó**. `PASS` của một phép kiểm không đồng nghĩa `READY` của toàn data product.

Trong bài, dữ liệu và ngưỡng được đặt ra **chỉ để minh họa**. Các địa chỉ bằng chứng `restricted://demo/...` và mã băm `sha256:DEMO-...` là nhãn giả, không phải tệp hay SHA-256 có thể xác minh. Đoạn Java chạy độc lập theo Java 17, không đọc dữ liệu production hoặc thực hiện xuất bản dữ liệu thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **kết quả thực thi, kết quả quy tắc, trạng thái đo, quyết định bản ghi, chỉ số tổng hợp và mức sẵn sàng dùng dữ liệu**.
2. Thiết kế `EvaluationContext` gồm source snapshot, tenant/source, window, cutoff, as-of, population, manifest, versions, consumer và provenance.
3. Thiết kế `RuleSpec` và `CheckResult` với ID bất biến, dimension, severity, outcome, reason code, timestamp và evidence reference.
4. Diễn đạt rõ `PASS`, `WARN`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`, `ERROR` và không nhầm `UNKNOWN` với dữ liệu đạt.
5. Phân biệt `MeasurementStatus.FINAL` với `Outcome.PASS`, cũng như `MISSING_MEASUREMENT` với chỉ số lỗi bằng 0.
6. Tổ chức các kết quả kiểm **per-field/per-event**, **per-partition** và **per-dataset/consumer** mà không đổi grain tùy tiện.
7. Thiết kế xử lý `NULL`, trường bắt buộc theo điều kiện, exception, reference chưa sẵn sàng và dữ liệu nguồn đến muộn.
8. Tính đúng numerator/denominator, số violations, số unique failed events và tình trạng không thể đo.
9. Dùng Java 17 để đánh giá 10 sự kiện đã nhận từ 12 sự kiện kỳ vọng; tạo **40 kết quả quy tắc, 5 accepted, 5 quarantined**.
10. Kiểm **manifest→raw→decision→accepted fact** và không lấy accepted-only parity làm bằng chứng toàn nguồn đã đầy đủ.
11. Thiết kế idempotency, immutable evidence, rule/version evolution, serialization, quyền truy cập, replay và các trạng thái lỗi.
12. Tạo test matrix và runbook triển khai rule engine có thể mở rộng, giám sát, kiểm toán.

## 2. Vấn đề của mô hình kết quả chỉ có boolean

Một cách cài đặt thường thấy:

```java
boolean valid = email != null
             && amount != null
             && amount > 0;
```

Nó có ít nhất sáu vấn đề:

- Không biết **email có bắt buộc cho loại sự kiện này không**.
- Không phân biệt **email SQL NULL** với chuỗi rỗng, khoảng trắng, JSON key absent, hoặc dữ liệu chưa được trích xuất.
- Nếu `amount` là `Long` nullable, thao tác unbox có thể gây `NullPointerException`.
- Không có **rule ID/version** nên một lần đổi logic sẽ khiến số liệu các ngày không còn so sánh được.
- Không có **population, expected manifest và as-of** nên chỉ kiểm những bản ghi đã thấy, có thể bỏ lỡ sự kiện nguồn chưa đến.
- Không có **reason, evidence, severity hoặc consumer contract** nên không thể quyết định hợp lý liệu có được publish không.

Tương tự, một DTO:

```java
record CheckResult(boolean success, String message) {}
```

không diễn đạt được **rule không áp dụng**, **đang chờ dependency**, **job exception**, **measurement chưa đến hạn**, **cảnh báo không chặn**, hoặc **thiếu bằng chứng**.

### 2.1. Kết quả cần phản ánh nhiều chiều

| Câu hỏi | Khái niệm cần mô hình hóa |
|---|---|
| Job có chạy xong không? | `ExecutionStatus` |
| Phép kiểm quan sát được gì? | `Observation` / metric |
| Phép kiểm có áp dụng cho row này không? | `Applicability` |
| Rule đạt hay vi phạm? | `RuleOutcome` |
| Bằng chứng có đủ để tin không? | `MeasurementStatus` và provenance |
| Lỗi có nghiêm trọng không? | `Severity` / policy |
| Bản ghi đi vào đâu? | `RowDisposition` |
| Toàn kỳ có dữ liệu nguồn đủ không? | `SourceCompletenessGate` |
| Bảng fact đúng với tập accepted chưa? | `ParityResult` |
| Consumer nào được dùng data product? | `ConsumerReadiness` |
| Cần sửa vấn đề gì, ai làm? | `ReasonCode`, evidence và ownership |

Không có một thuộc tính `success` nào có thể thay tất cả các thông tin này.

## 3. Kiến trúc lớp kết quả

```text
     EvaluationContext (immutable, version-pinned)
     ┌─────────────────────────────────────────┐
     │ source snapshot / manifest / as-of      │
     │ tenant / source / consumer / window      │
     │ rule set / reference / schema versions  │
     └──────────────────┬──────────────────────┘
                        │
             RuleSpec + Input Subjects
                        │
             Evaluation / Profiling
                        │
      ┌─────────────────┴─────────────────┐
      │                                   │
 PER-EVENT CheckResult               AGGREGATE Metric
 outcome, reason, severity           numerator/denominator
 applicability, evidence             unknown/NA, status
      │                                   │
      └───────────────┬───────────────────┘
                      │
            RowDisposition per key
           ACCEPTED / QUARANTINED /
                 PENDING
                      │
         Source manifest completeness
         + accepted→fact exact parity
         + timeliness + hard gates
                      │
          Consumer-specific readiness
          READY / READY_WITH_LIMITATIONS
                / BLOCK / UNKNOWN
                      │
            Immutable audit and alert
```

**Đừng hoán đổi trách nhiệm:**

- `CheckResult` không tự quyết định consumer được publish.
- `RowDisposition` không chứng minh expected source events đã tới.
- `MetricRollup` không thay per-event evidence cần để sửa lỗi.
- `ExecutionStatus.SUCCESS` không có nghĩa `RuleOutcome.PASS`.
- `ConsumerReadiness.READY_WITH_LIMITATIONS` không cho phép bỏ qua hard privacy/financial integrity gates.

## 4. Một ngữ cảnh đánh giá cần trả lời điều gì?

Ngữ cảnh là **tập những giả định cố định của một lần kiểm**. Nó không chỉ chứa `LocalDate.now()` hoặc ngưỡng từ biến môi trường.

| Nhóm | Trường nên có | Vì sao |
|---|---|---|
| Run identity | `runId`, idempotency key | Truy vết và chống ghi trùng |
| Data identity | `datasetId`, `sourceSnapshotId` | Không so kết quả từ hai ảnh nguồn khác nhau |
| Namespace | `tenantId`, `sourceSystem` | Không nhầm event ID giữa tenants/sources |
| Business population | grain, entity kind, cohort, partitions | Mẫu số và khóa đúng |
| Thời gian | event window, source cutoff, evaluatedAt/asOf | Đánh on-time so với eventual |
| Source expected | manifest ID, closed/verified, expected keys/counts | Phát hiện không có bản ghi nguồn |
| Contract | consumer, purpose, policy version | Readiness theo mục đích |
| Semantics | rule set, schema, normalization version | So sánh và replay đúng |
| Reference | reference snapshot/version/effective time | Kiểm accuracy/referential validity |
| Runtime | evaluator build/code digest | Reproducibility |
| Privacy | evidence policy/classification | Không lộ PII trong kết quả |
| Ownership | rule/data/consumer owners | Định tuyến sự cố |

### 4.1. `runId` và `sourceSnapshotId` không giống nhau

- `runId` xác định **lần thực thi/đánh giá**: chạy lại có thể tạo run mới.
- `sourceSnapshotId` xác định **ảnh dữ liệu đầu vào**: nhiều runs có thể cùng đọc một snapshot.
- `ruleSetVersion` xác định **nghĩa của phép kiểm**: cùng snapshot, rule khác có thể cho kết quả khác.
- `consumerPolicyVersion` xác định **cách quy đổi kết quả thành readiness**: cùng results có thể có Finance BLOCK, Ops preview giới hạn.

Không dùng mỗi timestamp làm định danh duy nhất nếu nhiều workers/chạy lại có thể cùng thời điểm.

### 4.2. Ngữ cảnh nên bất biến

```java
record EvaluationContext(
    String runId,
    String sourceSnapshotId,
    String tenantId,
    String sourceSystem,
    String consumer,
    Instant windowStart,
    Instant windowEnd,
    Instant sourceCutoff,
    Instant evaluatedAt,
    String ruleSetVersion,
    String schemaVersion,
    String normalizationVersion,
    String referenceSnapshotId
) {}
```

Đây là **phác thảo**; phần Java hoàn chỉnh bên dưới bổ sung manifest, kiểm invariant và vận hành. Ý tưởng là **truyền context như một value object**, không đọc các biến global mutable giữa lúc xử lý.

Nếu một worker dùng reference v1 còn worker khác dùng v2 mà cả hai ghi cùng `runId`, metric cuối không có một nghĩa thống nhất. Phải **pin** versions và loại bỏ run bị trộn.

## 5. SOURCE MANIFEST và population là một phần context

Một hệ thống nhận 10 events không thể tự biết source còn 2 events chưa tới nếu chỉ kiểm những rows đã có. Vì vậy `EvaluationContext` cần tham chiếu **source manifest đã được xác minh độc lập**.

Fixture:

```text
expected source unique events   = 12
manifest partitions:
    P0 expected 6
    P1 expected 6

received unique source events   = 10
observed partitions:
    P0 observed 6
    P1 observed 4

source completeness             = 10 / 12
                                ≈ 83.3333%
source gap                      = 2 (count only)
```

**Không đặt `expected=observed` chỉ để tránh FAIL**. Manifest cần source owner, generation ID, signature/hash hoặc provenance, expected cycle và closed/verified flags. Nếu manifest chưa verified, chất lượng source completeness là **UNKNOWN**, không phải PASS.

### 5.1. Không bịa event IDs cho phần còn thiếu

Nếu manifest chỉ ghi P1 expected 6, observed 4, ta biết **thiếu hai unique events theo count**, **không biết event IDs hay amount của chúng**. `CheckResult` per-event chỉ có thể được tạo cho những events thực sự có identity/evidence.

Đây là lý do cần **aggregate source result** độc lập với **per-row validation results**.

## 6. Phân biệt sáu chiều chất lượng trong RuleSpec

| Dimension | Rule ví dụ | Mẫu số/chứng cứ cần thiết |
|---|---|---|
| **Completeness** | Source expected vs observed; customer required | Manifest hoặc observed scope, không trộn |
| **Validity** | Amount SALE phải >0; domain/status hợp lệ | Business event type, domain version |
| **Accuracy** | Amount khớp ledger đã xác minh | Reference/fact authoritative snapshot |
| **Consistency** | Currency, đơn vị, status giữa hai hệ | Phiên bản schema/semantic mapping |
| **Uniqueness** | Một sale confirmation per business order key | Business grain, event ID, version/correction |
| **Timeliness** | Nguồn giao trước cutoff; event freshness | Source schedule, cutoff, event/received time |

**Không lập chỉ số chỉ dựa trên tên rule.** Ví dụ `customer_required` thuộc completeness tại observed-event scope, còn `source_receipt` cũng completeness nhưng denominator là verified expected population. Cả hai có thể dùng enum `Dimension.COMPLETENESS` mà vẫn cần **metric definition** riêng.

### 6.1. RuleSpec nên chứa gì?

```text
rule_id / rule_version
dimension / severity
description / owner
applicability predicate version
population and business grain
required fields / normalization contract
accepted condition / unknown strategy
threshold or comparison method (if aggregate)
evidence and privacy policy
effective_from/effective_to
dependency versions
```

Ví dụ “email bắt buộc nếu status=FULFILLED” cần ghi **status dependency**. Nếu status thiếu, không được trả `NOT_APPLICABLE` như thể đã xác định nó không phải FULFILLED.

## 7. RuleOutcome: không chỉ PASS/FAIL

Đề xuất enum:

| Outcome | Ý nghĩa | Có chứng minh rule đạt? |
|---|---|---|
| `PASS` | Đủ bằng chứng để kết luận đạt điều kiện | **Có**, cho đúng scope |
| `WARN` | Có bất thường chưa vượt ngưỡng chặn, hoặc mức cảnh báo đã định nghĩa | Không tương đương PASS |
| `FAIL` | Có bằng chứng vi phạm rule | Không |
| `UNKNOWN` | Chưa thể kết luận do dependency/semantics chưa xác định | Không |
| `NOT_APPLICABLE` | Rule được chứng minh không áp dụng với subject | Không phải PASS; không vào denominator applicable |
| `ERROR` | Evaluator/connector/parsing không hoàn tất đáng tin | Không |

**Hai nguồn UNKNOWN khác nhau:**

1. **Data-dependent UNKNOWN:** ví dụ status NULL nên chưa xác định có phải kiểm email không; evaluation có thể hoàn tất và ghi `MeasurementStatus.FINAL` cho quan sát UNKNOWN.
2. **Measurement-dependent UNKNOWN:** collector không chạy, query timeout, reference không tải được; **không có observation đáng tin**, thường `MISSING_MEASUREMENT` hoặc `ERROR`.

Vì vậy cần enum trạng thái đo riêng, không ép mọi tình huống vào một Outcome.

### 7.1. NOT_APPLICABLE phải chứng minh được

E001 có `status='SUBMITTED'`, email NULL. Quy tắc “email required if FULFILLED” là `NOT_APPLICABLE` do đã xác minh status hợp lệ và **không phải FULFILLED**. Một row với `status=NULL` không được trả N/A theo cùng logic; trước hết phải phát hiện `UNKNOWN_DEPENDENCY_STATUS` hoặc `MISSING_STATUS`.

### 7.2. WARN khác FAIL

Ví dụ một rule giám sát phân bố merchant báo **drift p-value/PSI vượt ngưỡng cảnh báo** nhưng chưa đến hard threshold có thể `WARN`. Nhưng **email bắt buộc thiếu**, **amount của settlement sai**, **privacy leak** hoặc **duplicate critical business key** thường là blocking `FAIL` theo policy. Không sửa `Severity` bằng cách giảm nhãn từ FAIL sang WARN để hợp thức hóa dữ liệu.

## 8. MeasurementStatus độc lập với Outcome

Đề xuất trạng thái:

```text
FINAL
PROVISIONAL
MISSING_MEASUREMENT
UNTRUSTED_EVIDENCE
```

| MeasurementStatus | Ngữ nghĩa | Hệ quả thường gặp |
|---|---|---|
| `FINAL` | Đo đã chốt trong as-of/snapshot và đầy đủ bằng chứng | Có thể xét PASS/FAIL/UNKNOWN |
| `PROVISIONAL` | Đang chờ watermark/finality/dependency | Không thay thế final hard gate |
| `MISSING_MEASUREMENT` | Run/collector expected nhưng chưa có kết quả | Không báo 0 failures |
| `UNTRUSTED_EVIDENCE` | Manifest, reference, digest hoặc scope không xác minh được | UNKNOWN/BLOCK theo risk |

Ví dụ hai kết quả khác nhau hoàn toàn:

```text
rule outcome      = FAIL
measurement       = FINAL
reason            = MISSING_CUSTOMER
→ Đã đánh giá đáng tin và tìm thấy dữ liệu lỗi.

rule outcome      = UNKNOWN
measurement       = MISSING_MEASUREMENT
reason            = COLLECTOR_NOT_RUN
→ Chưa hề chứng minh có hoặc không có lỗi.
```

**Một run có measurements FINAL nhưng kết quả chất lượng FAIL**. “Hoàn tất kiểm tra” không đồng nghĩa “dữ liệu đạt”.

### 8.1. Không cho PASS khi bằng chứng không đáng tin

Một invariant tốt trong model constructor:

```java
if (outcome == Outcome.PASS
        && measurementStatus != MeasurementStatus.FINAL) {
    throw new IllegalArgumentException(
        "PASS requires FINAL evidence"
    );
}
```

Tùy mô hình real-time, có thể có `PROVISIONAL_PASS` hoặc separate provisional result type, nhưng **không được gọi nó là final PASS** trong consumer hard gates.

## 9. Severity là chính sách, không phải Outcome

`Severity.BLOCKING` nghĩa là rule lỗi có thể chặn; `Severity.ADVISORY` là cảnh báo theo hợp đồng. Nhưng Severity không thay outcome:

```text
Blocking rule + PASS    → quy tắc đạt
Blocking rule + FAIL    → cần quarantine/BLOCK
Blocking rule + UNKNOWN → không đủ bằng chứng; thường PENDING/BLOCK
Advisory rule + WARN    → cảnh báo/triage; consumer policy quyết định
Advisory rule + ERROR   → không tự PASS; ghi vận hành
```

Không mã hóa `"BLOCK"` như kết quả duy nhất của từng field rồi suy toàn consumer. Một số consumer được phép **accepted-only preview** dưới waiver có thời hạn, trong khi Finance full settlement vẫn BLOCK.

### 9.1. Severity theo context/version

Cùng phép đo completeness có thể có threshold khác nhau:

- `Finance v2` yêu cầu 100% source, exact amount, zero duplicate critical events.
- `Ops preview v1` có thể xem subset accepted với disclaimer và approved scope.
- `Analytics exploratory` có thể chấp nhận metric phân bố approximate với confidence.

**Không thay đổi giá trị đo** để phù hợp consumer. Giữ observation độc lập rồi áp **consumer-specific gate** có version.

## 10. Đơn vị kết quả: field, event, partition, dataset và consumer

| Cấp | ID subject | Ví dụ |
|---|---|---|
| Field | `snapshot,source,event_id,field_path` | E003 thiếu customer |
| Event | `snapshot,tenant,source,event_id` | E007 bị trùng business key |
| Partition | `snapshot,source,part_id` | P1 nhận 4/6 events |
| Dataset/window | `snapshot,window,cohort` | Source receipt 10/12 |
| Rule/metric | `rule_id,version,population` | Email completeness 2/3 |
| Consumer/data product | `consumer,policy_version,publication_revision` | Finance BLOCK |

**Không gộp tất cả vào một bảng chỉ có `event_id,passed`**: source gap không có event ID; distribution drift là aggregate metric; accepted→fact parity có thể liên quan hai datasets.

### 10.1. SubjectKey

Có thể dùng sealed interface cho nhiều loại subject:

```java
sealed interface SubjectKey
    permits EventSubject, PartitionSubject, DatasetSubject {}

record EventSubject(
    String snapshotId,
    String tenantId,
    String sourceSystem,
    String eventId
) implements SubjectKey {}

record PartitionSubject(
    String snapshotId, String partId
) implements SubjectKey {}

record DatasetSubject(
    String snapshotId, String windowId
) implements SubjectKey {}
```

Java 17 hỗ trợ `sealed` và `record`. Khi dùng polymorphic serialization, phải **định nghĩa discriminator/schema version rõ ràng**, không dựa tùy ý vào tên Java class ở JSON.

## 11. Mẫu số quan trọng hơn một tỷ lệ đẹp

Một `MetricRollup` đáng tin cần ít nhất:

```text
metric_id and metric_definition_version
subject population and business grain
applicable_count
pass_count
warn_count
fail_count
unknown_count
error_count
not_applicable_count
denominator status
source/reference/rule versions
finality and evidence ref
```

Trong fixture, email chỉ bắt buộc khi FULFILLED:

```text
observed source events = 10
FULFILLED events       = 3
known applicable       = 3
email PASS             = 2
email FAIL             = 1
email NOT_APPLICABLE   = 7
email completeness     = 2 / 3 ≈ 66.6667%
```

**Không chia 2/10**, vì bảy SUBMITTED events không phải population của email-required rule. Nhưng cũng **không bỏ các events UNKNOWN** mà không báo `unknown_count`; khi status NULL, mẫu số applicable có thể chưa biết.

### 11.1. Bốn loại đếm

- **`violation_occurrences`:** số cặp (event,rule) vi phạm.
- **`failed_unique_events`:** số distinct event IDs có ít nhất một blocking fail.
- **`failed_business_entities`:** số business keys bị ảnh hưởng.
- **`missing_source_events`:** chênh giữa manifest và observed key population.

Các số này không thể cộng lại tùy ý vì **scope khác nhau** và có thể overlap.

### 11.2. Không auto “100%” khi denominator=0

Nếu không có FULFILLED events, `pass/(pass+fail)` có mẫu số 0. Trả `NO_APPLICABLE_POPULATION` với numeric ratio **không xác định** theo contract, không tự 100% hay 0%. Nếu manifest expected0/observed0 verified, có thể `EMPTY_VALID` ở lớp source; hai tình huống không đồng nhất.

## 12. EvidenceRef: đủ truy vết, tránh rò rỉ

Một kết quả nên tham chiếu evidence, không nhúng mọi payload:

```json
{
  "evidence_ref": "restricted://demo/dq-run-W0-v1/E003",
  "digest": "sha256:DEMO-E003",
  "source_snapshot_id": "snap-W0-v1",
  "rule_id": "required.customer",
  "rule_version": "v1",
  "reason_code": "MISSING_CUSTOMER"
}
```

Đây là **JSON minh họa**. URI không tồn tại; digest là nhãn demo. Sản phẩm thật phải dùng **hash thực**, repository bằng chứng có ACL, retention và lineage. Không viết `contact_email`, số định danh cá nhân hay raw payment details vào log công khai chỉ để giải thích lỗi.

### 12.1. Các mức evidence

1. **Summary:** reason code, số lượng và scope; thường an toàn hơn cho dashboard.
2. **Event-scoped metadata:** opaque event key/ref, rule version, hash, source manifest.
3. **Restricted raw snapshot:** payload thực, permitted reviewers và thời hạn.
4. **Decision/approval:** ai cho phép exception, khi nào hết hạn, consumer nào được dùng.
5. **Replay chain:** original run → correction → re-evaluation → revised publication.

Nếu giảm chi phí lưu trữ bằng cách xóa toàn bộ event-level evidence, một metric “10 events sai” có thể không còn cách khôi phục đúng event nào cần sửa.

## 13. Idempotency và identity của kết quả

Một **logical result identity** có thể gồm:

```text
tenant_id
source_system
source_snapshot_id
run_id
subject_kind + subject_key
rule_id + rule_version
reference/normalization version
measurement revision
```

Có ít nhất hai tình huống:

- **Same identity + same content digest:** retry ghi kết quả có thể no-op/idempotent.
- **Same identity + different content digest:** **không được silently overwrite**; phát hiện `RESULT_ID_CONFLICT` hoặc tạo approved new revision.

`runId` nên định danh immutable evaluation run, nhưng **không thay sourceSnapshot/ruleVersion** nếu muốn biết hai runs có thể so sánh hay không.

### 13.1. Tránh khóa quá ít

`(event_id,rule_id)` không đủ nếu cùng ID xuất hiện ở nhiều tenants/sources/snapshots. `(run_id,event_id,rule_id)` cũng không chứng minh run được gắn đúng policy/reference. Thiết kế storage schema phải pin context hoặc foreign-key đến **immutable context manifest**.

## 14. Immutability: record chưa đủ nếu chứa collection mutable

Java `record` giữ các trường final, nhưng không tự khóa những phần tử của `List`/`Map` được truyền vào:

```java
record UnsafeManifest(Map<String, Integer> expected) {}

Map<String, Integer> source = new HashMap<>();
source.put("P0", 6);
UnsafeManifest unsafe = new UnsafeManifest(source);
source.put("P0", 999);
// unsafe.expected() giờ có thể thấy 999!
```

Giải pháp:

```java
record Manifest(Map<String, Integer> expected) {
    public Manifest {
        expected = Map.copyOf(expected);
    }
}
```

`Map.copyOf` tạo snapshot **của các entries**, nhưng không deep-copy giá trị là objects mutable. Trong ví dụ keys `String`, values `Integer` đều bất biến. Với nested payload structures cần immutable DTOs/deep copy đúng quy tắc.

### 14.1. Constructor phải kiểm invariant

Ví dụ:

- `windowStart < windowEnd`;
- `sourceCutoff ≥ windowEnd` theo source policy của fixture;
- `evaluatedAt ≥ sourceCutoff` nếu đang chạy final daily snapshot;
- `expected counts ≥0` và manifest reference không rỗng;
- `ruleId`, `snapshotId`, `runId` không null/blank;
- `PASS` không đi với `MISSING_MEASUREMENT`;
- `FAIL/UNKNOWN/ERROR` phải có `reasonCode`;
- accepted decision không chứa blocking failures/unknown required checks;
- state `READY` không đi cùng missing source manifest/hard failed rules.

**Đừng ép tất cả context phải final:** real-time provisional runs cần mô hình riêng hoặc cho phép `PROVISIONAL` và policy rõ, không giả final vì convenience.

## 15. Fixture minh họa xuyên suốt

Dữ liệu giả định:

```text
source_snapshot = snap-W0-v1
run_id          = dq-run-W0-v1
tenant/source   = T1 / ORDER_API
window          = [2026-12-10T10:00:00Z,
                   2026-12-10T10:10:00Z)
cutoff          = 2026-12-10T10:16:00Z
evaluated_at    = 2026-12-10T10:18:00Z

manifest:
  P0 expected 6
  P1 expected 6
  CLOSED, VERIFIED
observed:
  P0 event IDs E001...E006 (6)
  P1 event IDs E007...E010 (4)
  total unique observed 10
```

### 15.1. Mười events đã nhận

| Event | Part | Status | Customer | Email | Amount VND minor | Business key |
|---|---|---|---|---|---:|---|
| E001 | P0 | SUBMITTED | C001 | NULL | 1.000 | O001 |
| E002 | P0 | FULFILLED | C002 | a@example.test | 2.000 | O002 |
| E003 | P0 | SUBMITTED | **'   '** | NULL | 3.000 | O003 |
| E004 | P0 | FULFILLED | C004 | **NULL** | 4.000 | O004 |
| E005 | P0 | SUBMITTED | C005 | NULL | **NULL** | O005 |
| E006 | P0 | SUBMITTED | C006 | NULL | 6.000 | O006 |
| E007 | P1 | SUBMITTED | C007 | NULL | 7.000 | **O007** |
| E008 | P1 | FULFILLED | C008 | c@example.test | 8.000 | O008 |
| E009 | P1 | SUBMITTED | C009 | NULL | 9.000 | **O007** |
| E010 | P1 | SUBMITTED | C010 | NULL | 10.000 | O010 |

Tất cả là `SALE_CONFIRMED`, `currency_code='VND'`. Với một SALE_CONFIRMED, amount phải không null và dương; customer phải nonblank; email chỉ bắt buộc nếu status `FULFILLED`; mỗi `tenant+source+orderId+eventKind` phải có đúng một distinct event ID.

### 15.2. Định nghĩa bốn per-event rules

| Rule ID | Điều kiện PASS | FAIL | NOT_APPLICABLE/UNKNOWN |
|---|---|---|---|
| `required.customer` | customer sau normalization nonblank | E003 | Mọi event thuộc scope |
| `validity.sale_amount` | amount != NULL và >0 | E005 | Unsupported kind → UNKNOWN |
| `required.fulfilled_email` | status=FULFILLED và email nonblank | E004 | 7 SUBMITTED → N/A; status khác/null → UNKNOWN |
| `unique.business_confirmation` | business key duy nhất | E007,E009 | key missing/unknown kind → FAIL/UNKNOWN |

### 15.3. Dự đoán trước khi chạy Java

```text
source receipt = 10/12 = 83.3333%, gap2 (P1)
per-event rule observations = 10 * 4 = 40

outcomes:
  PASS            = 28
  FAIL            = 5
  NOT_APPLICABLE  = 7
  UNKNOWN         = 0
  ERROR           = 0

failed event IDs:
  E003: MISSING_CUSTOMER
  E004: MISSING_FULFILLED_EMAIL
  E005: MISSING_AMOUNT
  E007: DUPLICATE_BUSINESS_KEY
  E009: DUPLICATE_BUSINESS_KEY

decisions:
  ACCEPTED        = 5 (E001,E002,E006,E008,E010)
  QUARANTINED     = 5
  PENDING         = 0
  decision coverage = 10/10 = 100%

accepted-only candidate fact:
  keys    = 5
  amount  = 1000+2000+6000+8000+10000
          = 27000 VND minor
  accepted→fact parity = PASS
  Finance full-source readiness = BLOCK
```

**Lưu ý:** Tổng **5 FAIL** ở fixture cũng đúng bằng **5 distinct failed events**, nhưng đây chỉ là **trùng hợp vì không event nào vi phạm hơn một rule**. Trong thực tế một event có thể có nhiều failures; phải dùng `COUNT(DISTINCT event_id)`/set IDs cho failed-event rate.

## 16. Java 17: các enum và tầng mô hình

Đoạn đầy đủ ở phần 19 sẽ định nghĩa:

```java
enum Dimension {
    COMPLETENESS,
    VALIDITY,
    ACCURACY,
    CONSISTENCY,
    UNIQUENESS,
    TIMELINESS
}

enum Outcome {
    PASS, WARN, FAIL,
    UNKNOWN, NOT_APPLICABLE, ERROR
}

enum MeasurementStatus {
    FINAL,
    PROVISIONAL,
    MISSING_MEASUREMENT,
    UNTRUSTED_EVIDENCE
}

enum Severity {
    ADVISORY, BLOCKING
}

enum Disposition {
    ACCEPTED, QUARANTINED, PENDING
}

enum Readiness {
    READY, READY_WITH_LIMITATIONS,
    BLOCK, UNKNOWN
}
```

Điểm quan trọng: **`Outcome.ERROR` không tự động là `Outcome.FAIL`**. Một lỗi mạng/timeout của rule evaluator khác về nguyên nhân so với bản ghi thiếu dữ liệu thật. Cả hai có thể chặn publication, nhưng owner/remediation khác nhau.

### 16.1. Hợp đồng `CheckResult`

Một row-level result nên có:

```text
context_run_id
source_snapshot_id
tenant/source
subject_kind = EVENT
event_id
rule_id and rule_version
dimension and severity
outcome
measurement_status
reason_code (for FAIL/UNKNOWN/ERROR)
evidence_ref + digest
observed_at / as_of
```

Không nhất thiết nhúng email hoặc raw PII vào result. Quan sát số học có thể lưu trong một **typed observation** riêng với unit, precision và privacy classification.

## 17. Java: kiểm tra dữ liệu đầu vào trước khi evaluate

Trước khi thực thi bốn rules, cần bảo đảm mỗi raw event trong batch:

1. Thuộc đúng `tenant_id/source_system` của context.
2. Có `event_id` không rỗng, unique ở **canonical event grain**.
3. Có `partitionId` và source window phù hợp với manifest.
4. Không bị mất delivery attempts/identity conflicts trước khi tạo canonical events.
5. Có kiểu dữ liệu ổn định: `Long amountMinor` cho VND minor units, `Instant` cho timestamp UTC.
6. Không trộn `runId`/snapshot/reference version giữa nhiều workers.

Trong fixture, Java giả định **10 event IDs đã canonicalize từ landing attempts**. Nếu ingest thực có at-least-once retries hoặc same-ID different-payload conflict, cần **lớp identity validation/quarantine upstream** trước các phép kiểm per-event này. Một exception phát hiện source ID trùng **không cho phép drop một trong hai rồi tiếp tục như đã PASS**.

### 17.1. Những lỗi trước khi chạy rule không phải PASS

Ví dụ:

```text
Input source snapshot hash does not match manifest:
  MeasurementStatus.UNTRUSTED_EVIDENCE
  Outcome.UNKNOWN
  reason=SOURCE_SNAPSHOT_MISMATCH

Reference service timeout:
  MeasurementStatus.MISSING_MEASUREMENT
  Outcome.ERROR
  reason=REFERENCE_UNAVAILABLE

Unexpected event ID duplicated with differing payload:
  source identity hard conflict / quarantine
  not "use first row, ignore rest"
```

Các trạng thái này có thể được tạo bởi orchestration layer, không nhất thiết phải gán cho event-level rule nếu chưa có event ID tin cậy.

## 18. Quy tắc fail-closed và chính sách unknown

“Fail-closed” không nhất thiết có nghĩa mọi event có `UNKNOWN` đều tự động mang lý do “field invalid”. Chẳng hạn:

- **`FAIL` hard rule:** có bằng chứng bản ghi vi phạm → **QUARANTINED**.
- **`UNKNOWN` hard rule:** chưa thể kết luận vì dependency thiếu → **PENDING/BLOCKED** chứ không ACCEPTED.
- **`ERROR` rule engine:** cần retry/incident → **PENDING/BLOCKED**; lưu owner kỹ thuật.
- **`NOT_APPLICABLE` đã chứng minh:** không cản accepted nếu các required rules khác đạt.
- **`WARN` advisory:** quyết định theo policy, không âm thầm đổi thành PASS.
- **Missing rule result:** nếu rule bắt buộc mà không có kết quả → **PENDING/MISSING_MEASUREMENT**, không chấp nhận chỉ vì không tìm thấy FAIL.

Nếu đã có blocking FAIL và đồng thời một rule khác UNKNOWN, có thể **quarantine event vì FAIL đã xác thực**, nhưng phải **giữ cả UNKNOWN reason** để không nhầm toàn bộ evaluation đã xong. Consumer full-source vẫn không READY.

## 19. Java 17: chương trình chạy độc lập từ context đến readiness

Mã sau dùng một file `QualityEvaluationModelDemo.java` nếu bạn muốn thực hành trong sandbox Java riêng. Theo nhiệm vụ viết bài ở đây, **không chạy test trên hệ thống production**. Chương trình không cần framework hay database, sử dụng thời gian cố định để kết quả tái lập được.

Đoạn code bao gồm:

- immutable `Manifest` và `EvaluationContext`;
- typed `RuleSpec`, `CheckResult`, `EvidenceRef`;
- bốn rule theo fixture;
- `MetricRollup` giữ PASS/FAIL/UNKNOWN/N/A riêng;
- `SourceMetric` từ manifest và observed partitions;
- `RowDecision` với PENDING/fail-closed;
- `Fact` và exact accepted-to-fact parity;
- `ConsumerGate` cho Finance;
- assertions cho mọi kết quả chính và tình huống status UNKNOWN.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class QualityEvaluationModelDemo {

    enum Dimension {
        COMPLETENESS, VALIDITY, ACCURACY,
        CONSISTENCY, UNIQUENESS, TIMELINESS
    }

    enum Outcome {
        PASS, WARN, FAIL,
        UNKNOWN, NOT_APPLICABLE, ERROR
    }

    enum MeasurementStatus {
        FINAL, PROVISIONAL,
        MISSING_MEASUREMENT, UNTRUSTED_EVIDENCE
    }

    enum Severity {
        ADVISORY, BLOCKING
    }

    enum Disposition {
        ACCEPTED, QUARANTINED, PENDING
    }

    enum Readiness {
        READY, READY_WITH_LIMITATIONS,
        BLOCK, UNKNOWN
    }

    record RuleSpec(
        String id, String version,
        Dimension dimension, Severity severity
    ) {
        RuleSpec {
            requireText(id, "rule id");
            requireText(version, "rule version");
            Objects.requireNonNull(dimension);
            Objects.requireNonNull(severity);
        }
    }

    record Manifest(
        String reference,
        Map<String,Integer> expectedByPartition,
        boolean closed,
        boolean verified
    ) {
        Manifest {
            requireText(reference, "manifest reference");
            expectedByPartition =
                Map.copyOf(expectedByPartition);
            for (var entry : expectedByPartition.entrySet()) {
                requireText(entry.getKey(), "partition");
                if (entry.getValue() < 0) {
                    throw new IllegalArgumentException(
                        "negative expected population"
                    );
                }
            }
        }

        long expectedUnique() {
            return expectedByPartition.values().stream()
                .mapToLong(Integer::longValue).sum();
        }
    }

    record EvaluationContext(
        String runId,
        String sourceSnapshotId,
        String tenantId,
        String sourceSystem,
        String consumer,
        Instant windowStart,
        Instant windowEnd,
        Instant sourceCutoff,
        Instant evaluatedAt,
        Manifest manifest,
        String ruleSetVersion,
        String schemaVersion,
        String normalizationVersion,
        String referenceSnapshotId,
        String evaluatorBuild
    ) {
        EvaluationContext {
            requireText(runId, "run id");
            requireText(sourceSnapshotId, "snapshot");
            requireText(tenantId, "tenant");
            requireText(sourceSystem, "source");
            requireText(consumer, "consumer");
            requireText(ruleSetVersion, "rules");
            requireText(schemaVersion, "schema");
            requireText(normalizationVersion, "normalization");
            requireText(referenceSnapshotId, "reference");
            requireText(evaluatorBuild, "build");
            Objects.requireNonNull(manifest);
            Objects.requireNonNull(windowStart);
            Objects.requireNonNull(windowEnd);
            Objects.requireNonNull(sourceCutoff);
            Objects.requireNonNull(evaluatedAt);
            if (!windowStart.isBefore(windowEnd)
                 || sourceCutoff.isBefore(windowEnd)
                 || evaluatedAt.isBefore(sourceCutoff)) {
                throw new IllegalArgumentException(
                    "invalid event/cutoff/evaluation timeline"
                );
            }
        }
    }

    record RawEvent(
        String eventId,
        String tenantId,
        String sourceSystem,
        String partitionId,
        String orderId,
        String eventKind,
        String statusCode,
        String customerId,
        String contactEmail,
        Long amountMinor,
        String currencyCode,
        Instant eventAt
    ) {
        RawEvent {
            requireText(eventId, "event id");
            requireText(tenantId, "event tenant");
            requireText(sourceSystem, "event source");
            requireText(partitionId, "event partition");
            // orderId, statusCode, customerId, email,
            // amountMinor and eventAt may be missing in raw.
        }
    }

    record BusinessKey(
        String tenantId,
        String sourceSystem,
        String normalizedOrderId,
        String eventKind
    ) {}

    record EvidenceRef(
        String restrictedRef,
        String digest
    ) {
        EvidenceRef {
            requireText(restrictedRef, "evidence ref");
            requireText(digest, "evidence digest");
        }
    }

    record CheckResult(
        String runId,
        String sourceSnapshotId,
        String eventId,
        RuleSpec rule,
        Outcome outcome,
        MeasurementStatus measurementStatus,
        String reasonCode,
        EvidenceRef evidence,
        Instant observedAt
    ) {
        CheckResult {
            requireText(runId, "result run");
            requireText(sourceSnapshotId, "result snapshot");
            requireText(eventId, "result event");
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(measurementStatus);
            Objects.requireNonNull(evidence);
            Objects.requireNonNull(observedAt);

            if (outcome == Outcome.PASS
                && measurementStatus
                   != MeasurementStatus.FINAL) {
                throw new IllegalArgumentException(
                    "PASS cannot use nonfinal evidence"
                );
            }
            if (outcome == Outcome.FAIL
                || outcome == Outcome.UNKNOWN
                || outcome == Outcome.ERROR) {
                requireText(reasonCode, "failure/unknown reason");
            }
            if ((outcome == Outcome.PASS
                || outcome == Outcome.NOT_APPLICABLE)
                && reasonCode != null) {
                throw new IllegalArgumentException(
                    "PASS/NA should not have violation reason"
                );
            }
        }
    }

    record RuleRollup(
        String ruleId,
        long pass,
        long warn,
        long fail,
        long unknown,
        long error,
        long notApplicable,
        long totalResults
    ) {
        long knownApplicable() {
            return pass + warn + fail;
        }

        BigDecimal passRate() {
            long denominator = knownApplicable();
            if (denominator == 0) return null;
            return BigDecimal.valueOf(pass).divide(
                BigDecimal.valueOf(denominator),
                6,
                RoundingMode.HALF_UP
            );
        }
    }

    record SourceMetric(
        long expectedUnique,
        long observedUnique,
        Map<String,Long> observedByPartition,
        Outcome outcome,
        MeasurementStatus measurementStatus,
        String reasonCode
    ) {
        SourceMetric {
            observedByPartition =
                Map.copyOf(observedByPartition);
        }

        BigDecimal receiptRatio() {
            if (expectedUnique == 0
                || measurementStatus
                   != MeasurementStatus.FINAL) {
                return null;
            }
            return BigDecimal.valueOf(
                observedUnique
            ).divide(
                BigDecimal.valueOf(expectedUnique),
                6,
                RoundingMode.HALF_UP
            );
        }
    }

    record RowDecision(
        String runId,
        String eventId,
        Disposition disposition,
        List<String> reasons
    ) {
        RowDecision {
            reasons = List.copyOf(reasons);
        }
    }

    record Fact(
        String sourceSnapshotId,
        String tenantId,
        String sourceSystem,
        String eventId,
        String orderId,
        long amountMinor,
        String currencyCode
    ) {}

    record Parity(
        boolean exact,
        List<String> differences,
        long factAmountMinor
    ) {
        Parity {
            differences = List.copyOf(differences);
        }
    }

    record ConsumerGate(
        String runId,
        String consumer,
        Readiness readiness,
        List<String> reasons
    ) {
        ConsumerGate {
            reasons = List.copyOf(reasons);
        }
    }

    static final RuleSpec CUSTOMER = new RuleSpec(
        "required.customer", "v1",
        Dimension.COMPLETENESS, Severity.BLOCKING
    );
    static final RuleSpec AMOUNT = new RuleSpec(
        "validity.sale_amount", "v1",
        Dimension.VALIDITY, Severity.BLOCKING
    );
    static final RuleSpec EMAIL = new RuleSpec(
        "required.fulfilled_email", "v1",
        Dimension.COMPLETENESS, Severity.BLOCKING
    );
    static final RuleSpec UNIQUE = new RuleSpec(
        "unique.business_confirmation", "v1",
        Dimension.UNIQUENESS, Severity.BLOCKING
    );

    static final Set<String> REQUIRED_RULES = Set.of(
        CUSTOMER.id(), AMOUNT.id(),
        EMAIL.id(), UNIQUE.id()
    );

    static void requireText(String value,String label) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "missing "+label
            );
        }
    }

    static void check(
        boolean condition,String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static String normalize(String raw) {
        if (raw == null) return null;
        String value = raw.strip();
        return value.isEmpty() ? null : value;
    }

    static EvaluationContext context() {
        return new EvaluationContext(
            "dq-run-W0-v1",
            "snap-W0-v1",
            "T1",
            "ORDER_API",
            "Finance",
            Instant.parse("2026-12-10T10:00:00Z"),
            Instant.parse("2026-12-10T10:10:00Z"),
            Instant.parse("2026-12-10T10:16:00Z"),
            Instant.parse("2026-12-10T10:18:00Z"),
            new Manifest(
                "manifest-W0-v1",
                Map.of("P0",6,"P1",6),
                true,
                true
            ),
            "dq-rules-v1",
            "orders-schema-v1",
            "trim-ascii-v1",
            "merchant-ref-v1",
            "quality-evaluator-build-v1"
        );
    }

    static List<RawEvent> fixture() {
        List<RawEvent> events = new ArrayList<>();
        Instant base = Instant.parse(
            "2026-12-10T10:00:00Z"
        );

        for (int i=1; i<=10; i++) {
            String id = String.format(
                java.util.Locale.ROOT,"E%03d",i
            );
            String order = i==9 ? "O007" :
                String.format(java.util.Locale.ROOT,"O%03d",i);
            String customer = i==3 ? "   " :
                String.format(java.util.Locale.ROOT,"C%03d",i);
            String status = (i==2 || i==4 || i==8)
                ? "FULFILLED" : "SUBMITTED";
            String email = i==2 ? "a@example.test" :
                i==8 ? "c@example.test" : null;
            Long amount = i==5
                ? null : 1000L*i;

            events.add(new RawEvent(
                id,"T1","ORDER_API",
                i<=6 ? "P0" : "P1",
                order,"SALE_CONFIRMED",
                status,customer,email,amount,
                "VND",base.plusSeconds(i*30L)
            ));
        }
        return List.copyOf(events);
    }

    static void assertCanonicalPopulation(
        EvaluationContext ctx,
        List<RawEvent> events
    ) {
        Set<String> ids = new HashSet<>();
        for (RawEvent event : events) {
            check(ctx.tenantId().equals(event.tenantId())
                && ctx.sourceSystem().equals(
                    event.sourceSystem()),
                "event scope differs from context"
            );
            check(ids.add(event.eventId()),
                "duplicate source event identity:"
                + event.eventId()
            );
            check(event.eventAt()!=null
                    && !event.eventAt().isBefore(
                        ctx.windowStart())
                    && event.eventAt().isBefore(
                        ctx.windowEnd()),
                "wrong event-time window"
            );
        }
    }

    static CheckResult result(
        EvaluationContext ctx,
        RawEvent event,
        RuleSpec rule,
        Outcome outcome,
        String reason
    ) {
        // Demo placeholders; NOT actual SHA-256 digests.
        EvidenceRef evidence = new EvidenceRef(
            "restricted://demo/"+ctx.runId()
                +"/"+event.eventId(),
            "sha256:DEMO-"+event.eventId()
        );
        return new CheckResult(
            ctx.runId(),ctx.sourceSnapshotId(),
            event.eventId(),rule,outcome,
            MeasurementStatus.FINAL,
            reason,evidence,ctx.evaluatedAt()
        );
    }

    static List<CheckResult> evaluate(
        EvaluationContext ctx,
        List<RawEvent> events
    ) {
        assertCanonicalPopulation(ctx,events);
        Map<BusinessKey,Long> businessCounts =
            new HashMap<>();

        for (RawEvent e : events) {
            String order = normalize(e.orderId());
            if (order!=null
                && "SALE_CONFIRMED".equals(e.eventKind())) {
                BusinessKey key = new BusinessKey(
                    e.tenantId(),e.sourceSystem(),
                    order,e.eventKind()
                );
                businessCounts.merge(key,1L,Long::sum);
            }
        }

        List<CheckResult> results = new ArrayList<>();

        for (RawEvent e : events) {
            // Rule 1: customer must be nonblank.
            results.add(result(
                ctx,e,CUSTOMER,
                normalize(e.customerId())==null
                    ? Outcome.FAIL : Outcome.PASS,
                normalize(e.customerId())==null
                    ? "MISSING_CUSTOMER" : null
            ));

            // Rule 2: positive amount for SALE_CONFIRMED.
            if (!"SALE_CONFIRMED".equals(e.eventKind())) {
                results.add(result(
                    ctx,e,AMOUNT,Outcome.UNKNOWN,
                    "UNSUPPORTED_EVENT_KIND"
                ));
            } else if (e.amountMinor()==null) {
                results.add(result(
                    ctx,e,AMOUNT,Outcome.FAIL,
                    "MISSING_AMOUNT"
                ));
            } else if (e.amountMinor()<=0) {
                results.add(result(
                    ctx,e,AMOUNT,Outcome.FAIL,
                    "INVALID_SALE_AMOUNT"
                ));
            } else {
                results.add(result(
                    ctx,e,AMOUNT,Outcome.PASS,null
                ));
            }

            // Rule 3: email is required if FULFILLED.
            if ("FULFILLED".equals(e.statusCode())) {
                boolean missing =
                    normalize(e.contactEmail())==null;
                results.add(result(
                    ctx,e,EMAIL,
                    missing ? Outcome.FAIL : Outcome.PASS,
                    missing
                        ? "MISSING_FULFILLED_EMAIL"
                        : null
                ));
            } else if ("SUBMITTED".equals(e.statusCode())) {
                results.add(result(
                    ctx,e,EMAIL,
                    Outcome.NOT_APPLICABLE,null
                ));
            } else {
                results.add(result(
                    ctx,e,EMAIL,Outcome.UNKNOWN,
                    "UNKNOWN_DEPENDENCY_STATUS"
                ));
            }

            // Rule 4: one SALE_CONFIRMED per order key.
            String order = normalize(e.orderId());
            if (order==null) {
                results.add(result(
                    ctx,e,UNIQUE,Outcome.FAIL,
                    "MISSING_BUSINESS_KEY"
                ));
            } else if (!"SALE_CONFIRMED".equals(
                    e.eventKind())) {
                results.add(result(
                    ctx,e,UNIQUE,Outcome.UNKNOWN,
                    "UNSUPPORTED_EVENT_KIND"
                ));
            } else {
                BusinessKey key = new BusinessKey(
                    e.tenantId(),e.sourceSystem(),
                    order,e.eventKind()
                );
                long count=businessCounts.getOrDefault(
                    key,0L
                );
                results.add(result(
                    ctx,e,UNIQUE,
                    count==1 ? Outcome.PASS : Outcome.FAIL,
                    count==1 ? null :
                        "DUPLICATE_BUSINESS_KEY"
                ));
            }
        }

        return List.copyOf(results);
    }

    static Map<String,RuleRollup> rollup(
        List<CheckResult> results
    ) {
        Map<String,List<CheckResult>> byRule =
            results.stream().collect(
                Collectors.groupingBy(
                    r -> r.rule().id(),
                    TreeMap::new,
                    Collectors.toList()
                )
            );
        Map<String,RuleRollup> out = new TreeMap<>();

        for (var entry : byRule.entrySet()) {
            List<CheckResult> subset=entry.getValue();
            long pass=0,warn=0,fail=0;
            long unknown=0,error=0,na=0;
            for (CheckResult r : subset) {
                switch(r.outcome()) {
                    case PASS -> pass++;
                    case WARN -> warn++;
                    case FAIL -> fail++;
                    case UNKNOWN -> unknown++;
                    case ERROR -> error++;
                    case NOT_APPLICABLE -> na++;
                }
            }
            out.put(entry.getKey(),new RuleRollup(
                entry.getKey(),pass,warn,fail,
                unknown,error,na,subset.size()
            ));
        }
        return Map.copyOf(out);
    }

    static SourceMetric sourceMetric(
        EvaluationContext ctx,
        List<RawEvent> events
    ) {
        Map<String,Long> observed = new HashMap<>();
        for (RawEvent e : events) {
            observed.merge(e.partitionId(),1L,Long::sum);
        }
        long total = events.size();
        long expected = ctx.manifest().expectedUnique();

        if (!ctx.manifest().closed()
            || !ctx.manifest().verified()) {
            return new SourceMetric(
                expected,total,observed,
                Outcome.UNKNOWN,
                MeasurementStatus.UNTRUSTED_EVIDENCE,
                "UNVERIFIED_SOURCE_MANIFEST"
            );
        }

        if (expected == 0) {
            return new SourceMetric(
                0,total,observed,
                total==0
                    ? Outcome.NOT_APPLICABLE
                    : Outcome.FAIL,
                MeasurementStatus.FINAL,
                total==0
                    ? "EMPTY_VALID_REQUIRES_POLICY"
                    : "UNEXPECTED_SOURCE_EVENTS"
            );
        }

        boolean unexpected = observed.keySet().stream()
            .anyMatch(part ->
                !ctx.manifest().expectedByPartition()
                    .containsKey(part)
            );

        boolean partitionMismatch =
            ctx.manifest().expectedByPartition()
                .entrySet().stream().anyMatch(entry ->
                    observed.getOrDefault(
                        entry.getKey(),0L
                    ) != entry.getValue()
                );

        boolean complete =
            !unexpected && !partitionMismatch
            && total==expected;

        return new SourceMetric(
            expected,total,observed,
            complete ? Outcome.PASS : Outcome.FAIL,
            MeasurementStatus.FINAL,
            complete ? null
                     : "SOURCE_PARTITION_COUNT_MISMATCH"
        );
    }

    static List<RowDecision> decide(
        EvaluationContext ctx,
        List<RawEvent> events,
        List<CheckResult> results
    ) {
        Map<String,List<CheckResult>> byEvent =
            results.stream().collect(
                Collectors.groupingBy(
                    CheckResult::eventId
                )
            );
        List<RowDecision> out = new ArrayList<>();

        for (RawEvent e : events) {
            List<CheckResult> checks =
                byEvent.getOrDefault(e.eventId(),List.of());

            Set<String> seen = checks.stream()
                .map(c -> c.rule().id())
                .collect(Collectors.toSet());

            if (checks.size()!=REQUIRED_RULES.size()
                || !seen.equals(REQUIRED_RULES)) {
                out.add(new RowDecision(
                    ctx.runId(),e.eventId(),
                    Disposition.PENDING,
                    List.of("MISSING_REQUIRED_RULE_RESULTS")
                ));
                continue;
            }

            List<String> reasons = new ArrayList<>();
            boolean blockingFail = false;
            boolean untrusted = false;

            for (CheckResult c : checks) {
                if (!c.runId().equals(ctx.runId())
                    || !c.sourceSnapshotId().equals(
                        ctx.sourceSnapshotId())) {
                    untrusted=true;
                    reasons.add("CONTEXT_MISMATCH");
                    continue;
                }

                if (c.measurementStatus()
                    != MeasurementStatus.FINAL) {
                    untrusted=true;
                    reasons.add("NONFINAL_MEASUREMENT:"
                        + c.rule().id());
                }

                if (c.outcome()==Outcome.FAIL
                    && c.rule().severity()
                       == Severity.BLOCKING) {
                    blockingFail=true;
                    reasons.add(c.reasonCode());
                } else if (c.outcome()==Outcome.UNKNOWN
                    || c.outcome()==Outcome.ERROR) {
                    untrusted=true;
                    reasons.add(c.reasonCode());
                }
            }

            Disposition action =
                blockingFail
                ? Disposition.QUARANTINED
                : untrusted
                  ? Disposition.PENDING
                  : Disposition.ACCEPTED;

            out.add(new RowDecision(
                ctx.runId(),e.eventId(),action,reasons
            ));
        }
        return List.copyOf(out);
    }

    static List<Fact> candidateFacts(
        EvaluationContext ctx,
        List<RawEvent> events,
        List<RowDecision> decisions
    ) {
        Map<String,RawEvent> rawById =
            events.stream().collect(
                Collectors.toMap(
                    RawEvent::eventId,e -> e
                )
            );
        List<Fact> facts=new ArrayList<>();
        Set<BusinessKey> acceptedKeys=new HashSet<>();

        for (RowDecision d : decisions) {
            if (d.disposition()!=Disposition.ACCEPTED)
                continue;
            RawEvent e=rawById.get(d.eventId());
            if (e==null || e.amountMinor()==null
                || e.amountMinor()<=0) {
                throw new IllegalStateException(
                    "invalid accepted fact materialization"
                );
            }
            String order=normalize(e.orderId());
            if (order==null) {
                throw new IllegalStateException(
                    "accepted missing business key"
                );
            }
            BusinessKey key=new BusinessKey(
                e.tenantId(),e.sourceSystem(),
                order,e.eventKind()
            );
            if (!acceptedKeys.add(key)) {
                throw new IllegalStateException(
                    "accepted business-key duplicate"
                );
            }
            facts.add(new Fact(
                ctx.sourceSnapshotId(),
                e.tenantId(),e.sourceSystem(),
                e.eventId(),order,e.amountMinor(),
                e.currencyCode()
            ));
        }
        return List.copyOf(facts);
    }

    static Parity parity(
        EvaluationContext ctx,
        List<RawEvent> events,
        List<RowDecision> decisions,
        List<Fact> facts
    ) {
        Map<String,RawEvent> raw = events.stream()
            .collect(Collectors.toMap(
                RawEvent::eventId,e -> e
            ));
        Map<String,Fact> factById=new LinkedHashMap<>();
        List<String> differences=new ArrayList<>();

        for (Fact f : facts) {
            if (factById.putIfAbsent(
                f.eventId(),f)!=null) {
                differences.add(
                    "DUPLICATED_FACT:"+f.eventId()
                );
            }
        }

        Set<String> accepted=new HashSet<>();
        for (RowDecision d : decisions) {
            if (d.disposition()!=Disposition.ACCEPTED)
                continue;
            accepted.add(d.eventId());
            Fact f=factById.get(d.eventId());
            RawEvent r=raw.get(d.eventId());

            if (f==null || r==null) {
                differences.add(
                    "MISSING_FACT:"+d.eventId()
                );
            } else if (!ctx.sourceSnapshotId().equals(
                       f.sourceSnapshotId())
                || !r.tenantId().equals(f.tenantId())
                || !r.sourceSystem().equals(
                    f.sourceSystem())
                || !Objects.equals(
                    normalize(r.orderId()),f.orderId())
                || !Objects.equals(
                    r.amountMinor(),f.amountMinor())
                || !Objects.equals(
                    r.currencyCode(),f.currencyCode())) {
                differences.add(
                    "FACT_VALUE_MISMATCH:"+d.eventId()
                );
            }
        }

        for (Fact f : facts) {
            if (!accepted.contains(f.eventId())) {
                differences.add(
                    "EXTRA_FACT:"+f.eventId()
                );
            }
        }

        long total=0;
        for (Fact f : facts) {
            total=Math.addExact(total,f.amountMinor());
        }
        return new Parity(
            differences.isEmpty(),differences,total
        );
    }

    static ConsumerGate financeGate(
        EvaluationContext ctx,
        SourceMetric source,
        List<RowDecision> decisions,
        Parity parity
    ) {
        List<String> blockers=new ArrayList<>();
        boolean unknown=false;

        if (source.measurementStatus()
            != MeasurementStatus.FINAL
            || source.outcome()==Outcome.UNKNOWN) {
            unknown=true;
        } else if (source.outcome()!=Outcome.PASS) {
            blockers.add("SOURCE_NOT_COMPLETE");
        }

        for (RowDecision d : decisions) {
            if (d.disposition()
                ==Disposition.QUARANTINED) {
                blockers.add("CRITICAL_ROW_FAILURE");
                break;
            }
        }
        if (decisions.stream().anyMatch(d ->
            d.disposition()==Disposition.PENDING)) {
            unknown=true;
        }
        if (!parity.exact()) {
            blockers.add("ACCEPTED_FACT_PARITY_FAILED");
        }

        Readiness readiness =
            !blockers.isEmpty()
            ? Readiness.BLOCK
            : unknown
              ? Readiness.UNKNOWN
              : Readiness.READY;

        List<String> explanations =
            new ArrayList<>(blockers);
        if (unknown) {
            explanations.add(
                "UNVERIFIED_OR_PENDING_MEASUREMENT"
            );
        }

        return new ConsumerGate(
            ctx.runId(),ctx.consumer(),readiness,
            explanations
        );
    }

    public static void main(String[] args) {
        EvaluationContext ctx=context();
        List<RawEvent> events=fixture();

        check(events.size()==10,
            "ten observed source event IDs");

        List<CheckResult> checks=evaluate(ctx,events);
        check(checks.size()==40,
            "four checks per event");

        Map<String,RuleRollup> metrics=
            rollup(checks);

        check(metrics.get(CUSTOMER.id()).pass()==9
            && metrics.get(CUSTOMER.id()).fail()==1,
            "customer completeness");
        check(metrics.get(AMOUNT.id()).pass()==9
            && metrics.get(AMOUNT.id()).fail()==1,
            "amount validity");
        check(metrics.get(EMAIL.id()).pass()==2
            && metrics.get(EMAIL.id()).fail()==1
            && metrics.get(EMAIL.id())
                .notApplicable()==7,
            "conditional email 2/3");
        check(metrics.get(UNIQUE.id()).pass()==8
            && metrics.get(UNIQUE.id()).fail()==2,
            "two events share O007");

        long pass=checks.stream().filter(
            c -> c.outcome()==Outcome.PASS
        ).count();
        long fail=checks.stream().filter(
            c -> c.outcome()==Outcome.FAIL
        ).count();
        long na=checks.stream().filter(
            c -> c.outcome()==Outcome.NOT_APPLICABLE
        ).count();

        check(pass==28 && fail==5 && na==7,
            "28 PASS / 5 FAIL / 7 NA = 40");

        SourceMetric source=sourceMetric(
            ctx,events
        );
        check(source.expectedUnique()==12
            && source.observedUnique()==10
            && source.outcome()==Outcome.FAIL,
            "verified manifest gap two");
        check(source.observedByPartition()
                .get("P0")==6L
            && source.observedByPartition()
                .get("P1")==4L,
            "P0=6/P1=4");

        List<RowDecision> decisions=decide(
            ctx,events,checks
        );

        long accepted=decisions.stream().filter(
            d -> d.disposition()==Disposition.ACCEPTED
        ).count();
        long quarantined=decisions.stream().filter(
            d -> d.disposition()
                ==Disposition.QUARANTINED
        ).count();
        long pending=decisions.stream().filter(
            d -> d.disposition()==Disposition.PENDING
        ).count();

        check(accepted==5 && quarantined==5
            && pending==0,
            "5 accepted/5 quarantined");

        List<String> acceptedIds=decisions.stream()
            .filter(d -> d.disposition()
                ==Disposition.ACCEPTED)
            .map(RowDecision::eventId)
            .toList();

        check(acceptedIds.equals(List.of(
            "E001","E002","E006","E008","E010"
        )), "exact accepted identities");

        List<Fact> facts=candidateFacts(
            ctx,events,decisions
        );
        Parity parity=parity(
            ctx,events,decisions,facts
        );
        check(facts.size()==5 && parity.exact()
            && parity.factAmountMinor()==27000,
            "accepted fact parity and VND amount");

        ConsumerGate finance=financeGate(
            ctx,source,decisions,parity
        );
        check(finance.readiness()==Readiness.BLOCK,
            "Finance must block missing source");

        // Dependency state is unknown, NOT N/A.
        RawEvent unknownStatus=new RawEvent(
            "TEST","T1","ORDER_API","P1",
            "O999","SALE_CONFIRMED",
            null,"C999",null,9999L,"VND",
            Instant.parse("2026-12-10T10:03:00Z")
        );
        List<CheckResult> extra=evaluate(
            ctx,List.of(unknownStatus)
        );
        check(extra.stream().anyMatch(c ->
            c.rule().id().equals(EMAIL.id())
            && c.outcome()==Outcome.UNKNOWN),
            "NULL status gives UNKNOWN email applicability"
        );
        check(decide(
            ctx,List.of(unknownStatus),extra
        ).get(0).disposition()==Disposition.PENDING,
            "unknown hard dependency must not ACCEPT"
        );

        System.out.println(
            "Source: expected="+source.expectedUnique()
                +" observed="+source.observedUnique()
                +" receipt="+source.receiptRatio()
        );
        System.out.println(
            "Checks: PASS="+pass
                +" FAIL="+fail+" NA="+na
        );
        System.out.println(
            "Decisions: ACCEPTED="+accepted
                +" QUARANTINED="+quarantined
                +" PENDING="+pending
        );
        System.out.println(
            "Fact parity="+parity.exact()
                +" amount VND="+parity.factAmountMinor()
        );
        System.out.println(
            "Finance readiness="+finance.readiness()
        );
        System.out.println(
            "PASS: context, evidence, rule results, "
            + "manifest and consumer gate"
        );
    }
}
```

### 19.1. Đọc kỹ những điều mã mẫu chủ ý không làm

- Không gọi database, source connector hoặc queue; dữ liệu là fixture.
- Không tính SHA-256 thực hay kiểm ACL của `restricted://demo`.
- Không parse raw JSON, do đó không tách JSON absent vs JSON null; pipeline thật cần typed ingestion envelope.
- Không giữ transport delivery attempts; **giả định đã được canonicalize và kiểm same-ID payload conflict** trước.
- Không thực hiện reference join/accuracy comparison hoặc timeliness SLA ngoài giả định time-window; enum chỉ cho thấy mô hình mở rộng.
- Không có persisted decision revisions, transaction/outbox, CDC correction, approval/waiver.
- Không kiểm business key xuyên snapshots; code chỉ xử lý một source snapshot.
- Không mô phỏng heavy distribution anomalies, streaming watermark hoặc histogram.
- `Math.addExact` tránh silent overflow khi cộng `long` nhưng production cần tính theo currency/scale, có thể dùng `BigInteger/BigDecimal`.
- `String.strip()` là normalization Java; không mặc định tương đương `BTRIM()` của PostgreSQL với mọi Unicode.
- `Map.copyOf` không phải deep copy cho nested mutable payloads.
- Thực thi Java được trình bày như **một ví dụ học tập**, không thay STEP 6 Content QA hay kiểm chứng runtime production.

### 19.2. Một điểm phải hiểu về `SourceMetric`

`sourceMetric()` trong demo kiểm manifest verified/closed, expected counts và các partitions đã quan sát. Nó **không xác minh manifest thực sự do source owner ký**, không dò global unexpected tenant/source khác và không kiểm raw duplicates trong transport. Trong hệ thống thật, các điều kiện đó cần được đo ở source ingestion pipeline trước khi kết luận `FINAL`.

### 19.3. Vì sao check Java trả FAIL nhưng run hoàn tất?

Trong `main`, mọi rule results có `MeasurementStatus.FINAL`, source metric cũng FINAL, nhưng source metric `Outcome.FAIL` và năm per-event rules FAIL. Điều này chính xác: **đã kiểm xong và chứng minh dữ liệu có lỗi**. Một exception/timeout khiến thiếu kết quả sẽ có trạng thái khác, và không được bị đổi thành PASS.

## 20. Kết quả fixture và cách đọc

### 20.1. Bốn rule rollups

| Rule | PASS | FAIL | N/A | Known applicable | Pass rate |
|---|---:|---:|---:|---:|---:|
| `required.customer` | 9 | 1 | 0 | 10 | 90% |
| `validity.sale_amount` | 9 | 1 | 0 | 10 | 90% |
| `required.fulfilled_email` | 2 | 1 | 7 | 3 | 66,6667% |
| `unique.business_confirmation` | 8 | 2 | 0 | 10 | 80% |
| **Tổng số rule observations** | **28** | **5** | **7** | **33** | Không gộp làm “điểm chất lượng” mặc định |

Tổng `knownApplicable=33` là **số phép kiểm có áp dụng**, không phải 33 source events. Mỗi event có nhiều rules, nên không chia `28/33` rồi gọi là “28 trong 33 records đạt”.

### 20.2. Event decisions

| Event | Kết quả | Primary reason |
|---|---|---|
| E001 | ACCEPTED | — |
| E002 | ACCEPTED | — |
| E003 | QUARANTINED | MISSING_CUSTOMER |
| E004 | QUARANTINED | MISSING_FULFILLED_EMAIL |
| E005 | QUARANTINED | MISSING_AMOUNT |
| E006 | ACCEPTED | — |
| E007 | QUARANTINED | DUPLICATE_BUSINESS_KEY |
| E008 | ACCEPTED | — |
| E009 | QUARANTINED | DUPLICATE_BUSINESS_KEY |
| E010 | ACCEPTED | — |

Ở đây `accepted=5`, `quarantined=5`, `pending=0`. **Zero PENDING chỉ chứng minh tất cả events quan sát được đã được phân loại**, không chứng minh expected source population đã đầy đủ.

### 20.3. Source và Fact cùng có “đúng”, nhưng theo scope khác

```text
Source manifest:
  expected12 / observed10 = 83.3333% → FAIL

Row decisions:
  observed10 / decided10 = 100% → complete execution

Accepted projection:
  accepted5 / fact5, sum27000 VND → exact parity PASS

Finance full-source consumer:
  source short2 + quarantined5
  → Readiness.BLOCK
```

Không “sửa” source receipt thành `10/10=100%`, cũng không coi năm rejected events là số nguồn chưa đến. Hai source missing events **không có per-event CheckResult**, vì không có row/evidence để đánh giá trường.

## 21. SQL đối soát cùng fixture Java

Dù trọng tâm là Java, vẫn cần so **giá trị đã tính** với phép đo SQL tương đương. Sau đây là query chạy độc lập qua `VALUES` trong PostgreSQL 15+, không tạo bảng.

### 21.1. Kiểm customer, amount, email bằng FILTER

```sql
WITH raw (
  event_id,part_id,order_id,status_code,
  customer_id,email,amount_minor
) AS (
  VALUES
    ('E001','P0','O001','SUBMITTED','C001',
       NULL::TEXT,1000::BIGINT),
    ('E002','P0','O002','FULFILLED','C002',
       'a@example.test',2000::BIGINT),
    ('E003','P0','O003','SUBMITTED','   ',
       NULL::TEXT,3000::BIGINT),
    ('E004','P0','O004','FULFILLED','C004',
       NULL::TEXT,4000::BIGINT),
    ('E005','P0','O005','SUBMITTED','C005',
       NULL::TEXT,NULL::BIGINT),
    ('E006','P0','O006','SUBMITTED','C006',
       NULL::TEXT,6000::BIGINT),
    ('E007','P1','O007','SUBMITTED','C007',
       NULL::TEXT,7000::BIGINT),
    ('E008','P1','O008','FULFILLED','C008',
       'c@example.test',8000::BIGINT),
    ('E009','P1','O007','SUBMITTED','C009',
       NULL::TEXT,9000::BIGINT),
    ('E010','P1','O010','SUBMITTED','C010',
       NULL::TEXT,10000::BIGINT)
)
SELECT
    COUNT(*) AS observed_events,
    COUNT(*) FILTER (
      WHERE NULLIF(BTRIM(customer_id),'') IS NULL
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE amount_minor IS NULL
         OR amount_minor<=0
    ) AS invalid_or_missing_amount,
    COUNT(*) FILTER (
      WHERE status_code='FULFILLED'
    ) AS email_applicable,
    COUNT(*) FILTER (
      WHERE status_code='FULFILLED'
        AND NULLIF(BTRIM(email),'') IS NULL
    ) AS missing_fulfilled_email
FROM raw;
```

Expected `10,1,1,3,1`. Chú ý `BTRIM` vs Java `strip`, fixture dùng ASCII spaces nên kết quả như nhau; với NBSP/Unicode cần cross-runtime test riêng.

### 21.2. Kiểm business duplicate groups bằng GROUP BY/HAVING

```sql
WITH raw(event_id,tenant_id,source_system,order_id,event_kind) AS (
  VALUES
  ('E001','T1','ORDER_API','O001','SALE_CONFIRMED'),
  ('E002','T1','ORDER_API','O002','SALE_CONFIRMED'),
  ('E003','T1','ORDER_API','O003','SALE_CONFIRMED'),
  ('E004','T1','ORDER_API','O004','SALE_CONFIRMED'),
  ('E005','T1','ORDER_API','O005','SALE_CONFIRMED'),
  ('E006','T1','ORDER_API','O006','SALE_CONFIRMED'),
  ('E007','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E008','T1','ORDER_API','O008','SALE_CONFIRMED'),
  ('E009','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E010','T1','ORDER_API','O010','SALE_CONFIRMED')
)
SELECT
    tenant_id,source_system,
    order_id,event_kind,
    COUNT(DISTINCT event_id) AS event_ids,
    ARRAY_AGG(event_id ORDER BY event_id) AS affected
FROM raw
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

Expected **một nhóm O007 với E007/E009**. Trong production phải kiểm same-ID payload conflict/transport retries trước khi tính distinct business events; demo Java giả định input là **canonical unique source event IDs**.

### 21.3. SQL NULL và conditional rule phải tương thích Java

```sql
SELECT
  CASE
    WHEN 'SUBMITTED'='FULFILLED'
      THEN 'APPLICABLE'
    WHEN 'SUBMITTED'='SUBMITTED'
      THEN 'NOT_APPLICABLE'
    ELSE 'UNKNOWN_DEPENDENCY'
  END AS status_outcome;
```

Nếu `status_code=NULL`, predicate equality là UNKNOWN, nên dùng `CASE` tường minh với `ELSE 'UNKNOWN_DEPENDENCY'`. Trong Java, cũng không viết đơn giản `!status.equals("FULFILLED")` nếu status có thể null.

### 21.4. Một bảng metrics kết quả SQL phải giữ context keys

```sql
-- Schema phác thảo: chạy trong sandbox nếu cần.
CREATE TABLE dqj_metric_result (
    run_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    subject_kind TEXT NOT NULL,
    subject_key TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    outcome TEXT NOT NULL,
    measurement_status TEXT NOT NULL,
    reason_code TEXT,
    evidence_ref TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      run_id,source_snapshot_id,tenant_id,
      source_system,subject_kind,subject_key,
      rule_id,rule_version
    ),
    CHECK (outcome IN (
      'PASS','WARN','FAIL','UNKNOWN',
      'NOT_APPLICABLE','ERROR'
    )),
    CHECK (measurement_status IN (
      'FINAL','PROVISIONAL',
      'MISSING_MEASUREMENT','UNTRUSTED_EVIDENCE'
    ))
);
```

Schema này là **phác thảo per-subject result**, chưa đủ cho batch audit/observation revisions; production cần chính sách append-only, context/manifest FK, payload digest/version và invariants cho reason/outcome. Một bảng aggregation `metric numerator/denominator` nên được tách vì subject khác grain.

## 22. Mapping SQL ba giá trị sang Java result

SQL search condition có **TRUE, FALSE, UNKNOWN**; Java `boolean` chỉ có TRUE/FALSE, còn `Boolean` nullable. Cách chuyển:

| SQL | Java rule outcome, với rule “field bắt buộc và hợp lệ” |
|---|---|
| Predicate TRUE | PASS |
| Predicate FALSE | FAIL nếu rule áp dụng |
| Predicate UNKNOWN vì required field NULL | FAIL + `MISSING_FIELD` |
| Predicate UNKNOWN vì status dependency NULL | UNKNOWN + dependency reason |
| Predicate không áp dụng theo status đã xác minh | NOT_APPLICABLE |
| Query timeout/no measurement | ERROR/UNKNOWN + MISSING_MEASUREMENT |
| Không có source row dù manifest expected | Aggregate source FAIL/UNKNOWN, **không tạo fake row result** |

Đừng xây generic helper:

```java
boolean ok = Boolean.TRUE.equals(predicate);
```

rồi đánh mọi `null` thành cùng một loại lỗi. Câu này có thể dùng cho **boolean condition yêu cầu TRUE**, nhưng vẫn phải giữ **nguyên nhân, requiredness và applicability**.

### 22.1. Thiết kế typed tri-state nếu cần

```java
enum Truth {
    TRUE, FALSE, UNKNOWN
}

record PredicateObservation(
    Truth truth,
    String operandEvidenceRef,
    String reasonCode
) {}
```

Từ `PredicateObservation`, business policy mới chọn Outcome. Không nên gắn `UNKNOWN→FAIL` tự động cho mọi rule, vì các trường optional và dependency sẽ bị hiểu sai.

## 23. Thời gian: event-time, processing-time, as-of và finality

Một `EvaluationContext` nên tách:

- **`eventAt`:** thời điểm sự kiện thực sự xảy ra theo source contract.
- **`receivedAt`:** thời điểm hạ tầng nhận.
- **`windowStart/windowEnd`:** population thời gian đang đánh giá.
- **`sourceCutoff`:** mốc chốt kỳ nhận đủ/on-time.
- **`evaluatedAt`:** thời điểm thực thi phép đo.
- **`publishedAt`:** thời điểm consumer được phép xem phiên bản dữ liệu.
- **`finality`/watermark:** mức chắc chắn không còn events hợp lệ đến muộn hoặc policy correction đã chốt.

Trong fixture, event time thuộc `[10:00,10:10)Z`, source cutoff `10:16Z` và evaluatedAt `10:18Z`. Nhưng mô hình `RawEvent` ở demo chưa lưu `receivedAt` nên **không thể từ code này xác minh từng event đến trước cutoff**. Source owner/ingestion gate phải cung cấp bằng chứng receipt as-of và late-arrival counts; không tự gọi `source on-time PASS` chỉ vì event times hợp lệ.

### 23.1. Tránh `Instant.now()` bên trong mỗi rule

Nếu các rules lấy đồng hồ độc lập, một record có thể bị đánh ở hai thời điểm/as-of khác nhau khi job kéo dài qua cutoff. Dùng **context-scoped clock/timestamps** và injected clock cho unit tests; nếu rule thật sự cần wall clock, ghi rõ clock source/version và observedAt cụ thể.

### 23.2. Re-evaluation và history

Khi late source events tới sau cutoff:

1. Giữ **historical on-time observation** 10/12 tại cutoff.
2. Tạo **source snapshot/revision mới** khi thêm missing events.
3. Chạy lại impacted checks, including global uniqueness and fact parity.
4. So source/rule/reference versions.
5. Publish approved restatement nếu consumer cần.
6. Không update đè bản metric cũ để che SLA breach.

## 24. Thiết kế result cho kiểm reference và accuracy

Không phải mọi rule đều là row-local.

Ví dụ merchant reference:

```text
subject: E123
rule: merchant.valid_at_event_time
context:
  sourceSnapshot: snap-W0-v1
  referenceSnapshot: merchants-ref-v3
  effectiveAt: source eventAt

observed:
  matching_valid_reference_rows = 0
outcome:
  FAIL / UNKNOWN depending on verified reference availability
reason:
  REFERENCE_NOT_FOUND / REFERENCE_SNAPSHOT_UNAVAILABLE
```

Nếu reference snapshot đã verified và đúng effective time, **0 match** là một **FAIL** nghiệp vụ. Nếu reference store timeout, **không được gọi 0 match**: tình huống là **UNKNOWN/ERROR measurement**, không phải merchant không tồn tại.

### 24.1. Fact parity là kết quả two-sided

```text
subject = accepted_snapshot ↔ published_fact_revision
expected keys = accepted business event keys
actual keys = materialized fact keys
compare:
  event keys + business keys
  amount minor units + currency + revision
result:
  missing, extra, value mismatch, unchanged
```

Một fact-level result nên mang **hai data snapshot IDs** và một comparison policy. Chỉ so `COUNT(*)` hoặc `SUM(amount)` có thể bỏ sót lỗi bù trừ.

## 25. Tạo một mô hình Error/Evidence có giới hạn bảo mật

Phân biệt:

| Trường | Ví dụ | Cách lưu |
|---|---|---|
| `reasonCode` | `MISSING_CUSTOMER` | Chuỗi kiểm soát bởi enum/catalog |
| `fieldPath` | `$.customer.id` | Schema path đã version |
| `observedType` | `JSON_NULL` | Không chứa raw PII |
| `expectedRule` | `required.nonblank` | Rule definition reference |
| `evidenceRef` | Opaque restricted reference | ACL + retention |
| `digest` | Actual SHA-256 | Verify integrity |
| `owner` | Source/Steward/Platform | Routing |
| `rawValue` | Email/customer value | **Không nhúng vào public result/log** |
| `suggestedFix` | Re-submit key/amount | Dựa domain, không tự impute |
| `exceptionApproval` | Scope, approvers, expiry | Separate governance record |

Lưu raw evidence trong kho có kiểm soát, có thể dùng ID tham chiếu thay vì copy thông tin nhạy cảm. Nếu logs cần phục vụ incident, nên redaction/sampling theo policy nhưng **đừng drop dấu vết khóa và reason** của các hard errors.

## 26. Quy tắc so sánh hai kết quả để phát hiện drift

Hai `CheckResult` chỉ so sánh trực tiếp nếu:

```text
same source snapshot?   yes for exact rerun parity
same subject key/grain? yes
same rule id/version?   yes for semantic equivalence
same normalization?     yes
same reference version? yes for reference-based rules
same as-of/finality?    yes for historical comparison
same denominator?       yes for aggregate metric comparison
same consumer purpose?  yes for readiness comparison
```

Nếu thay rule v1 sang v2, observation có thể thay do **nghĩa của rule thay đổi**, không phải dữ liệu drift. Nếu thay source snapshot, phải phân biệt **data change** với **execution nondeterminism**. Một hệ thống cần versioned metric registry và comparison compatibility policy.

### 26.1. Same-run result conflict

Nếu `runId,subject,ruleVersion` giống nhau nhưng hai workers ghi `PASS` và `FAIL`:

- Không chọn last write wins.
- So input snapshot/row fingerprint, reference versions, rule-set digest.
- Ghi incident `RUN_RESULT_CONFLICT`.
- Fail publication cho hard scope.
- Replay deterministically với source/context pinned.

### 26.2. Exception/waiver không được mutate Outcome

Một nguồn có rule FAIL nhưng consumer đã phê duyệt **limited use** không nên sửa `Outcome.FAIL → PASS`. Giữ observation FAIL; ghi waiver riêng:

```yaml
waiver:
  rule_id: optional_distribution_drift
  consumer: OpsPreview
  source_snapshot: snap-W0-v1
  scope: accepted_only
  approved_by:
    - data_owner
    - consumer_owner
  expires_at: "2026-12-10T11:00:00Z"
  nonwaivable_gates:
    - security
    - source_identity_conflicts
    - accepted_fact_exact_parity
```

Đây là **mẫu kiến trúc giả định**; không chứng minh waiver cụ thể đã được cấp. Hết hạn hoặc sai scope phải BLOCK/UNKNOWN, không tự gia hạn.

## 27. Phân biệt check result và event disposition

Một event có thể có nhiều kết quả:

```text
E007
  required.customer                 PASS
  validity.sale_amount              PASS
  required.fulfilled_email          NOT_APPLICABLE
  unique.business_confirmation      FAIL
                                    DUPLICATE_BUSINESS_KEY
            ↓
  RowDisposition.QUARANTINED
```

Sự kiện có **3 rules không vi phạm** không thể “đạt 75% nên accepted” nếu rule bị FAIL là blocking uniqueness.

### 27.1. Thứ tự ưu tiên ở hàng

Một cách policy thường dùng:

```text
if trusted BLOCKING FAIL exists:
    QUARANTINED
else if BLOCKING UNKNOWN/ERROR/nonfinal
    or mandatory check result missing:
    PENDING
else:
    ACCEPTED
```

**Không phải mọi FAIL đều có thể sửa tự động.** Một incident reference accuracy cần source steward; conflict business key cần Data Owner xác minh authority; một collector failure cần Platform on-call.

### 27.2. Giữ tất cả reasons

Khi E003 đồng thời thiếu customer và amount, `primaryReason` có thể là một lý do ưu tiên nhưng `allViolations` phải giữ cả hai. Không dùng total rule FAIL count làm unique failed-events count; dữ liệu fixture tình cờ không overlap.

## 28. Consumer readiness là một đánh giá cấp sản phẩm

Chỉ khi đi qua các lớp:

1. **Source manifest**: expected, observed, finality.
2. **Rule results**: hard failures và unknown.
3. **Decisions**: accepted/quarantined/pending coverage.
4. **Accepted→fact parity**: exact keys/values/currencies.
5. **Consumer contract**: scope, SLA, privacy/accuracy requirements.
6. **Governance exception**: nếu được phép, scope/owner/expiry.

mới có thể ra `READY/BLOCK/UNKNOWN` cho consumer.

```text
Java evaluator completes all 40 checks
                 │
       28 PASS / 5 FAIL / 7 N/A
                 │
        5 accepted / 5 quarantined
                 │
            fact parity PASS
                 │
         source manifest FAIL 10/12
                 │
        Finance full-settlement BLOCK
```

**Điều này không mâu thuẫn.** Năm accepted facts có thể chính xác nhưng nguồn chưa đầy đủ; total amount 27.000 chỉ là tổng accepted-only, không phải toàn kỳ.

### 28.1. READY_WITH_LIMITATIONS không tự được bật

Mã Java mẫu chỉ tạo `READY/BLOCK/UNKNOWN`. Enum có `READY_WITH_LIMITATIONS` để thiết kế có chỗ cho policy đã được duyệt, **không** tự cho Ops xem vì “đã có accepted rows”. Limited release cần approval, effective time, purpose, access controls, fact parity và quy tắc không-waive được.

## 29. Thiết kế API hoặc message contract

Mẫu event-level result gửi qua queue hoặc lưu:

```json
{
  "schema_version": "quality.result.v1",
  "result_id": "dq-run-W0-v1/E003/required.customer/v1",
  "context": {
    "run_id": "dq-run-W0-v1",
    "source_snapshot_id": "snap-W0-v1",
    "tenant_id": "T1",
    "source_system": "ORDER_API",
    "rule_set_version": "dq-rules-v1",
    "normalization_version": "trim-ascii-v1",
    "evaluated_at": "2026-12-10T10:18:00Z"
  },
  "subject": {
    "kind": "EVENT",
    "event_id": "E003"
  },
  "rule": {
    "id": "required.customer",
    "version": "v1",
    "dimension": "COMPLETENESS",
    "severity": "BLOCKING"
  },
  "outcome": "FAIL",
  "measurement_status": "FINAL",
  "reason_code": "MISSING_CUSTOMER",
  "evidence_ref": "restricted://demo/dq-run-W0-v1/E003",
  "digest": "sha256:DEMO-E003"
}
```

Đừng coi JSON này là full schema production: source manifest ID, schema/ref versions, policy/evaluator build, event key namespace và actual cryptographic digest cần được bổ sung hoặc tham chiếu immutable context manifest. `result_id` chỉ là ví dụ dạng readable; production dùng opaque idempotency key/canonical encoding để tránh collision khi string chứa dấu phân tách.

### 29.1. Compatibility khi thay schema

- Thêm field optional với semantic default rõ, không tự PASS.
- Thay ý nghĩa field cần nâng `schema_version`.
- Rule catalog có `effective_from`, không rewrite các results cũ.
- Consumer parser gặp outcome enum mới phải **UNKNOWN/REJECT**, không default PASS.
- Versioned codec phải giữ `BigDecimal/Long`, timestamp UTC và null/missing semantics.
- Cần test round-trip serialization/deserialization của context và result.

### 29.2. Không lưu Java object bằng native serialization làm hợp đồng lâu dài

`Serializable` của Java có thể không phù hợp làm cross-language contract/versioned event log. Có thể chọn JSON Schema, Avro, Protobuf hoặc typed schema registry tùy hạ tầng, nhưng phải quy định **field presence, enum evolution, privacy classification và backward compatibility**. Bài không bắt buộc dùng một thư viện cụ thể.

## 30. Error handling và vận hành giám sát

| Tình huống | Trạng thái đúng | Hành động |
|---|---|---|
| Customer nonblank, rule final | PASS | Tiếp tục |
| Customer blank | FAIL/MISSING_CUSTOMER | Quarantine và RCA |
| Email NULL khi SUBMITTED | NOT_APPLICABLE | Không tăng failure count |
| Status NULL nên chưa biết email required | UNKNOWN | PENDING/dependency failure |
| Reference timeout | ERROR/MISSING_MEASUREMENT | Retry, báo Platform, không PASS |
| Manifest chưa xác minh | UNKNOWN/UNTRUSTED_EVIDENCE | Không dùng source completeness gate |
| Không chạy được rule bắt buộc | MISSING_REQUIRED_RULE_RESULTS | PENDING/BLOCK |
| Rule trả PASS trên provisional input | Invariant violation | Reject result |
| Source expected12/observed10 | FINAL+FAIL | Source incident |
| Fact parity mismatch | FAIL | BLOCK consumer publication |
| Approved limited-use waiver | Original FAIL giữ nguyên | Scope/expiry-specific gate |
| Same result ID different digest | RESULT_ID_CONFLICT | Quarantine result revision |
| Collector không có metrics dù expected run đã chốt | MISSING_MEASUREMENT | Monitor the monitor |

### 30.1. Monitor theo lớp

- **Ingestion:** expected partitions, raw attempts, source received unique, conflict/retry.
- **Execution:** evaluator success/errors/timeouts, rule coverage, latency, retries.
- **Measurement:** FINAL/PROVISIONAL/MISSING/UNTRUSTED distribution, stale versions.
- **Quality:** outcomes per rule/cohort, unknown rate, quarantine rate, dedup impact.
- **Publication:** accepted→fact key/value parity, consumer readiness revisions.
- **Operations:** incident age, owner ACK, evidence access, retention expiry.
- **Governance:** rule/schema/reference/policy version drift, waiver expiry.

Một quality dashboard “0 failed” khi collector chết là lỗi giám sát; phải có **expected evaluation schedule/manifest** để phát hiện không có observation.

## 31. Những rủi ro khi chạy song song và streaming

### 31.1. Context pinning xuyên workers

Với nhiều Java workers, phải propagate **một immutable evaluation context** cho mọi partitions. Không để worker A nhận rule v1, worker B nhận rule v2 trong cùng result namespace. Nếu reference cache reload khi job đang chạy, phải pin snapshot ID và verify digest.

### 31.2. Out-of-order và late events

Đối với streaming:

- `EventSubject` phải gắn event-time window.
- Metric có **revision/finality** (PROVISIONAL→FINAL).
- Late event hợp lệ có thể tạo **new metric revision**, không sửa âm thầm số FINAL cũ.
- Cross-window uniqueness cần state/index có chính sách TTL và correction handling.
- Source completeness lấy **expected manifest/schedule**, không chỉ số stream events đã tới.

### 31.3. At-least-once và exactly-once effect

Một event có thể giao nhiều lần. `runId,eventId,ruleId` cần idempotent output semantics; fact publication phải có transaction/unique constraint hoặc outbox để tránh **double effect**. Exactly-once delivery của transport không thay thế idempotent business ledger.

### 31.4. Memory và result cardinality

Nếu 100 triệu events × 20 rules, lưu mọi `CheckResult` cho mọi PASS có thể tạo hàng tỷ records. Các chiến lược:

- Lưu aggregate metrics cho PASS theo cohort, có digest/coverage.
- Lưu per-event FAIL/UNKNOWN/evidence refs theo retention.
- Giữ authoritative decisions/key lineage theo requirement.
- Sử dụng streaming reduce và partitioned state.
- Có cơ chế sampling chỉ cho **observability/exploratory** được duyệt, không bỏ full hard checks.

**Không giảm storage bằng cách bỏ hết các FAIL event keys**; sau đó không thể sửa/replay đúng các records.

## 32. Tính đúng của phép tổng hợp kết quả

Trong hệ thống có nhiều rules, một metric:

```text
passRate = pass / applicable
```

chỉ có ý nghĩa khi:

1. `applicable` được định nghĩa và tính riêng, không tính N/A.
2. UNKNOWN/ERROR được đếm và hiển thị riêng.
3. Rule observations không bị nhân bởi delivery retry.
4. Schema/rule versions giống nhau trong phạm vi metric.
5. Không loại bỏ nhóm source/partition chưa nhận.
6. Denominator=0 được ghi là N/A hoặc unknown theo policy.
7. Tính numerator/denominator trước khi round, không trung bình các tỷ lệ các partitions không trọng số.

### 32.1. Ví dụ trung bình sai khi partition size khác nhau

P0 có 1000 events, 990 PASS (99%); P1 có 10 events, 5 PASS (50%).

Trung bình hai tỷ lệ:

\[
(99\% + 50\%)/2 = 74.5\%
\]

nhưng **weighted global pass rate** đúng là:

\[
\frac{990+5}{1000+10}
=\frac{995}{1010}
\approx 98.5149\%.
\]

Cả hai có thể là metric hợp lệ nếu có **mục đích khác nhau** (unweighted partition health vs event-weighted global pass), nhưng không được gọi chung một `passRate`. Giữ **raw numerators/denominators** là điều kiện để roll up đúng.

### 32.2. Không trộn các currency khi SUM

Nếu có VND và USD, không tính `SUM(amount_minor)` toàn dataset và gọi là tổng tiền. `Metric`/`Parity` phải giữ `currency_code`, minor-unit scale và exchange-rate/reference version nếu có chuyển đổi. Fixture chỉ VND nên tổng 27.000 có nghĩa rõ.

## 33. Đảm bảo quyết định có thể tái lập

Một bộ **replay manifest** có thể gồm:

```yaml
evaluation:
  run_id: dq-run-W0-v1
  source_snapshot_id: snap-W0-v1
  tenant: T1
  source: ORDER_API
  consumer: Finance
  window_utc:
    start: 2026-12-10T10:00:00Z
    end: 2026-12-10T10:10:00Z
  source_cutoff: 2026-12-10T10:16:00Z
  evaluated_at: 2026-12-10T10:18:00Z
  manifest:
    ref: manifest-W0-v1
    closed: true
    verified: true
    expected: {P0: 6, P1: 6}
  grain:
    event_id: tenant+source+event_id
    business_key: tenant+source+normalized_order+event_kind
  semantics:
    schema_version: orders-schema-v1
    rules_version: dq-rules-v1
    normalization_version: trim-ascii-v1
    reference_snapshot: merchant-ref-v1
    evaluator_build: quality-evaluator-build-v1
  evidence:
    level: restricted_event_refs
  source_observation:
    observed: 10
    expected: 12
    outcome: FAIL
  consumer_gate:
    policy: finance-full-source-v1
    readiness: BLOCK
```

**Đây là manifest mẫu không phải file trên đĩa.** Một thiết kế production cần digest/signature, quyền truy cập, policy approval, code/container hash, exact timezone/retention và thông tin về source retries.

## 34. Tính tương thích giữa Java và SQL cần test chéo

Một số khác biệt:

| Tình huống | Java | PostgreSQL |
|---|---|---|
| Chuỗi rỗng | `""` | `''` không phải SQL NULL |
| Nullable boolean | `Boolean null`; auto-unbox có thể NPE | SQL boolean NULL → UNKNOWN |
| Whitespace trim | `String.strip()` dùng Unicode whitespace | `BTRIM(text)` mặc định trim spaces của DB |
| Amount | `Long` / `BigDecimal` | `BIGINT` / `NUMERIC` |
| Date/time | `Instant` | `TIMESTAMPTZ`, hiển thị phụ thuộc session timezone |
| Null-safe equality | `Objects.equals(a,b)` | `IS NOT DISTINCT FROM` |
| Distinct null | `Set` có thể chứa một null | `COUNT(DISTINCT expr)` bỏ NULL; GROUP BY gom NULL |
| Rounding | `RoundingMode` explicit | `ROUND(NUMERIC,scale)` theo DB |
| JSON absent vs literal null | Decoder/model presence flags | `jsonb ? key` vs `->>` |
| Decimal money | Không dùng `double` cho amount authoritative | Không dùng floating-point cho financial parity |

Test cả **semantic equivalence**, **rule applicability**, **denominator** và **reason codes**; không chỉ so PASS count. Nếu normalization khác ở source bytes Unicode, có thể tạo false duplicates hoặc false missing keys.

## 35. Test design: unit, integration, property và end-to-end

Bốn cấp:

1. **Unit test:** constructors, enum, requiredness, conditional applicability, null/blank, denominators.
2. **Integration test:** SQL-Java fixture counts, source manifest, source→decision→fact key parity, reference pinning.
3. **Property/metamorphic test:** hoán đổi thứ tự events không đổi kết quả; benign delivery retry không làm tăng unique count; thay amount của accepted event tạo parity mismatch.
4. **End-to-end:** queue retries, transaction/outbox, consumer approval/readiness, late correction, alert và audit.

### 35.1. Các bất biến nên được test

```text
sum(outcome counts for rule) = total rule results
PASS + FAIL + WARN + UNKNOWN + ERROR + NA
    = number of evaluated subject-rule pairs

accepted + quarantined + pending
    = observed distinct source event IDs

source expected != source observed
    can coexist with 100% decision coverage

accepted fact key set
    == accepted event key set
    AND exact values equal
    only for parity PASS

FINAL + FAIL is valid
MISSING_MEASUREMENT + PASS is invalid
UNKNOWN dependency != NOT_APPLICABLE

one run + one source snapshot + pinned versions
    → deterministic result under same evaluator semantics
```

Nếu test chỉ assert `result!=null` hoặc “không exception” thì chưa kiểm giá trị nghiệp vụ.

## 36. Ma trận 75 trường hợp kiểm thử

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| J01 | Context có runId rỗng | Reject |
| J02 | Source snapshot ID thiếu | Reject |
| J03 | windowStart≥windowEnd | Reject |
| J04 | sourceCutoff trước windowEnd trong final fixture | Reject |
| J05 | evaluatedAt trước cutoff | Reject trong fixture |
| J06 | Manifest expected partition âm | Reject |
| J07 | Sửa Map sau khi tạo Manifest | Không làm thay Manifest |
| J08 | Source manifest verified=false | Source UNKNOWN/UNTRUSTED |
| J09 | Manifest closed=false | Source UNKNOWN |
| J10 | Manifest P0=6,P1=6 | Expected unique12 |
| J11 | Raw P0=6,P1=4 | Observed unique10 |
| J12 | Source completeness | 10/12=0.833333 |
| J13 | Source gap count | 2, không bịa event IDs |
| J14 | Unexpected observed partition P2 | Source FAIL |
| J15 | Missing expected partition | Count=0 và source FAIL |
| J16 | Expected=0/observed=0 | N/A/EMPTY_VALID cần policy |
| J17 | Expected=0/observed>0 | FAIL |
| J18 | 10 rows×4 rules | 40 CheckResults |
| J19 | Tổng PASS | 28 |
| J20 | Tổng FAIL | 5 |
| J21 | Tổng N/A | 7 |
| J22 | Tổng UNKNOWN trong fixture | 0 |
| J23 | Customer E003 blank-only | FAIL MISSING_CUSTOMER |
| J24 | Customer E001 nonblank | PASS |
| J25 | Amount E005 NULL | FAIL MISSING_AMOUNT |
| J26 | Amount SALE=0 trong variant | FAIL INVALID_SALE_AMOUNT |
| J27 | Amount SALE âm | FAIL INVALID_SALE_AMOUNT |
| J28 | Email E001 SUBMITTED NULL | NOT_APPLICABLE |
| J29 | Email E004 FULFILLED NULL | FAIL |
| J30 | Email E002/E008 FULFILLED nonblank | PASS |
| J31 | Email FULFILLED denominator | 3 |
| J32 | Email fulfilled pass count | 2 |
| J33 | Email rate | 2/3=0.666667 |
| J34 | Status NULL | Email applicability UNKNOWN |
| J35 | Status invalid enum | Email applicability UNKNOWN |
| J36 | Unsupported event kind | Amount/uniqueness UNKNOWN |
| J37 | Duplicate O007 E007/E009 | Hai FAILs |
| J38 | Distinct source event IDs | 10 |
| J39 | Raw same-ID duplicate xuất hiện ở canonical stage | Precondition failure; no silent dedup |
| J40 | Missing order ID | FAIL MISSING_BUSINESS_KEY |
| J41 | Order ID whitespace | Semantic missing |
| J42 | Source tenant khác ctx | Scope reject |
| J43 | Event time ngoài window | Scope reject trong demo |
| J44 | PASS cùng MISSING_MEASUREMENT | Constructor reject |
| J45 | FAIL thiếu reason | Constructor reject |
| J46 | UNKNOWN thiếu reason | Constructor reject |
| J47 | ERROR thiếu reason | Constructor reject |
| J48 | PASS kèm failure reason | Constructor reject |
| J49 | NOT_APPLICABLE được đếm là PASS | Reject semantics |
| J50 | Missing required rule result | Row PENDING |
| J51 | Unknown mandatory dependency | Row PENDING |
| J52 | Blocking FAIL ở một rule | Row QUARANTINED |
| J53 | E003,E004,E005,E007,E009 | 5 quarantined |
| J54 | E001,E002,E006,E008,E010 | 5 accepted |
| J55 | Decision coverage | 10/10=100% |
| J56 | Source coverage và decision coverage khác | 10/12 vs10/10 |
| J57 | Accepted fact count | 5 |
| J58 | Accepted fact amount VND | 27000 |
| J59 | Accepted→fact key/value parity | PASS |
| J60 | Fact thiếu accepted key | Parity FAIL |
| J61 | Fact thêm quarantined key | Parity FAIL |
| J62 | Fact amount mismatch | Parity FAIL |
| J63 | Fact currency mismatch | Parity FAIL |
| J64 | Duplicate accepted business key | Reject materialization |
| J65 | Aggregate PASS nhưng source missing | Finance BLOCK |
| J66 | One hard rule FAIL dù nhiều PASS | Do not READY |
| J67 | Reference connector timeout | ERROR/MISSING_MEASUREMENT |
| J68 | Collector không chạy | MISSING_MEASUREMENT, not zero failures |
| J69 | Same result identity/different digest | Conflict, not overwrite |
| J70 | Rule set version đổi | New comparison/version |
| J71 | Reference snapshot đổi | Re-evaluate impacted rules |
| J72 | Reorder input events | Same key-level outcomes |
| J73 | Late source correction | New revision, preserve historical cutoff |
| J74 | Redacted result chứa raw email | Privacy test FAIL |
| J75 | Limited-use waiver hết hạn | No READY_WITH_LIMITATIONS |

### 36.1. Test theo biến đổi đầu vào

Một property/metamorphic test quan trọng:

- **Permutation invariance:** Đổi thứ tự 10 events không được đổi `CheckResult` theo identity hay accepted key set.
- **Retry invariance:** Thêm identical delivery retry ở raw transport không được tăng canonical source event count, nhưng attempt count tăng.
- **Conflict sensitivity:** Thêm một delivery cùng ID nhưng amount khác phải khiến **identity upstream FAIL**, không tự chọn winner.
- **Manifest sensitivity:** Nâng expected P1 từ6 lên7, observed giữ4 → source gap tăng từ2 lên3; per-row field outcomes không tự đổi.
- **Version sensitivity:** Đổi status normalization hoặc reference snapshot phải tạo context/version khác.
- **Idempotent replay:** Cùng snapshot/rules/reference nên cho cùng results và evidence digest (nếu canonical hashing deterministic).
- **Denominator invariance:** Thêm SUBMITTED email NULL không làm số fail của `required.fulfilled_email` tăng, nhưng source population và other rule counts có thể tăng.

Đừng giới hạn test vào số liệu fixture; đặc biệt cần tests với non-ASCII whitespace, timezone transitions, nullability, overflows, concurrent workers và stale evidence.

## 37. 20 bài thực hành có đáp án

### 37.1. Bài tập A — Boolean thiếu thông tin gì?

Một DTO trả `CheckResult(success=true, message="OK")`. Chỉ ra năm thông tin không thể kiểm toán.

**Đáp án A:** Ít nhất: `runId/sourceSnapshotId`, `subject key/grain`, `rule ID/version`, `measurement status/evidence`, `applicability`, `as-of/window`, `reason/severity` và `consumer policy`. Có thể bổ sung owner, normalization/reference version. Không thể suy dữ liệu READY từ boolean này.

### 37.2. Bài tập B — Outcome khác measurement status

Evaluator chạy thành công và tìm thấy E003 thiếu customer. `Outcome` và `MeasurementStatus` nào đúng?

**Đáp án B:** `Outcome.FAIL`, `MeasurementStatus.FINAL`, reason `MISSING_CUSTOMER`. Việc evaluator chạy xong không biến FAIL thành PASS.

### 37.3. Bài tập C — Collector chết

Đúng lịch phải có metric `source_receipt`, nhưng collector không khởi động và không có rows.

**Đáp án C:** Ghi `MISSING_MEASUREMENT` (và thường `Outcome.UNKNOWN/ERROR`), alert Platform. Không `COALESCE(missingCount,0)` để báo 0 lỗi và PASS.

### 37.4. Bài tập D — Context thiếu reference snapshot

Rule kiểm merchant đúng tại event-time nhưng context chỉ ghi `sourceSnapshot`, không có `referenceSnapshot`.

**Đáp án D:** Không thể tái hiện join/reference result chính xác sau khi merchant registry đổi. Cần pin `referenceSnapshotId` và effective-date/correction semantics, hoặc kết quả rule phải UNKNOWN nếu không có evidence.

### 37.5. Bài tập E — Email conditional

Trong fixture có ba `FULFILLED`, hai email có giá trị, một NULL; bảy `SUBMITTED` email NULL.

**Đáp án E:** Email rule có PASS2/FAIL1/NA7, applicable denominator3, completeness `2/3≈66.6667%`. Không gọi bảy `NA` là PASS hay FAIL.

### 37.6. Bài tập F — Status NULL

Một event mới `statusCode=NULL`, email NULL, customer/amount/order đúng.

**Đáp án F:** Email applicability `UNKNOWN_DEPENDENCY_STATUS`, **không N/A**; row disposition `PENDING` trong policy ví dụ. Production có thể có rule `MISSING_STATUS` riêng đánh FAIL/quarantine, nhưng không được ACCEPT.

### 37.7. Bài tập G — Bốn rules × mười events

Fixture có 10 events và bốn checks, một trong bốn checks N/A cho bảy events. Tổng outcomes bao nhiêu?

**Đáp án G:** 40 observations gồm **28 PASS, 5 FAIL, 7 NOT_APPLICABLE**, UNKNOWN0/ERROR0. N/A vẫn là một result đánh giá applicability có bằng chứng.

### 37.8. Bài tập H — Source expected và raw observed

Manifest verified P0=6/P1=6; raw P0=6/P1=4.

**Đáp án H:** Expected12, observed10, gap2 ở P1, coverage `10/12≈83.3333%`, source FAIL. Không tạo hai CheckResult cho event IDs chưa biết.

### 37.9. Bài tập I — Distinct failed events

Có 5 rule failures; E003 đồng thời FAIL thêm một rule thứ hai trong biến thể. Tổng violations và failed unique events?

**Đáp án I:** Violations sẽ thành **6** nhưng unique failed events vẫn **5** (nếu không tạo thêm failing event). Đây là lý do cần phân biệt per-rule occurrences và `COUNT(DISTINCT eventId)`.

### 37.10. Bài tập J — Accepted-only facts

Accepted E001,E002,E006,E008,E010; amounts lần lượt 1000,2000,6000,8000,10000 VND minor.

**Đáp án J:** **5 fact keys**, tổng **27000 VND minor**. Exact parity trên accepted scope PASS không chứng minh tổng tiền authoritative của 12 expected events.

### 37.11. Bài tập K — Fact có đúng số rows nhưng sai keys

Accepted IDs năm sự kiện, fact thay E001 bằng E009 đã quarantine.

**Đáp án K:** `COUNT=5` vẫn bằng, nhưng exact parity FAIL: missing E001 và extra E009. Dùng exact business event identity/key-value comparison, không chỉ COUNT/SUM.

### 37.12. Bài tập L — CheckResult nào không hợp lệ?

`Outcome.PASS`, `MeasurementStatus.MISSING_MEASUREMENT`, reason NULL.

**Đáp án L:** Constructor phải reject vì **PASS đòi bằng chứng FINAL**. Mất metric không được gắn success.

### 37.13. Bài tập M — Map mutable trong record

Bạn truyền `HashMap<String,Integer>` vào `Manifest` rồi sau đó sửa `P0=999`.

**Đáp án M:** Nếu record chỉ giữ reference, context đã bị mutate. Dùng `Map.copyOf` cho keys/values bất biến và validation ngay constructor; nested mutable objects cần deep copy/value types.

### 37.14. Bài tập N — So rule v1 với v2

Source snapshot không đổi; v2 áp dụng blank detection Unicode khác v1. Số customer missing tăng.

**Đáp án N:** Đó là **thay đổi rule semantics/normalization version**, chưa chứng minh source tự xấu đi. Giữ rule v1/v2 results riêng, chạy compatibility/diff và so cùng source snapshot.

### 37.15. Bài tập O — Finance readiness

Tất cả 10 raw events có decision, 5 accepted facts đối soát đúng; verified expected12 và còn 5 quarantined.

**Đáp án O:** **Finance BLOCK** vì source gap2 và hard rule failures chưa giải quyết, dù decision coverage100% và accepted→fact parity PASS.

### 37.16. Bài tập P — Weighted và unweighted metrics

Partition A có 990/1000 PASS, partition B có 5/10 PASS.

**Đáp án P:** Unweighted mean partition rates74.5%; event-weighted global `995/1010≈98.5149%`. Phải đặt metric name/denominator rõ; không trộn khi roll up.

### 37.17. Bài tập Q — Reference service lỗi

Merchant lookup timeout nên không có match count đáng tin. Developer trả `REFERENCE_NOT_FOUND` cho mọi row.

**Đáp án Q:** Sai root cause. Trả `ERROR/UNKNOWN` với `MISSING_MEASUREMENT` hoặc `UNTRUSTED_EVIDENCE` và `REFERENCE_UNAVAILABLE`. Chỉ `REFERENCE_NOT_FOUND` khi đã tra cứu trên reference snapshot verified và thật sự không match.

### 37.18. Bài tập R — Giảm lưu 100 triệu per-event PASS

Có 100 triệu events × 20 rules/ngày; muốn giảm chi phí lưu result.

**Đáp án R:** Có thể lưu aggregate per-rule PASS counts, snapshot/coverage hashes, versioned decisions và restricted FAIL/UNKNOWN event evidence; giảm duplicate payload copies. **Không bỏ full hard-gate evaluation hoặc affected key evidence** chỉ vì giảm storage; chọn retention theo remediation/audit/privacy policy.

### 37.19. Bài tập S — Waiver thay Outcome?

Ops được phép preview accepted-only subset trong một giờ, dù source completeness FAIL.

**Đáp án S:** Giữ source result **FAIL**; thêm waiver/governance record có purpose, scope, approvers, expiry và nonwaivable gates. Chỉ consumer gate có thể tạo `READY_WITH_LIMITATIONS` nếu policy thực sự cho phép; không mutate FAIL thành PASS.

### 37.20. Bài tập T — Thiết kế event schema có thể replay

Đề xuất chỉ lưu `ruleId,eventId,failed`. Hãy bổ sung các trường tối thiểu để replay một quyết định.

**Đáp án T:** Cần `runId,tenant/source,sourceSnapshotId,event grain,ruleVersion,normalizationVersion,schema/reference snapshots,window/asOf,measurementStatus,outcome,reasonCode,evidenceRef/digest,observedAt,policy/evaluator build` và revision identity; quyết định consumer phải là record riêng. Nếu một yếu tố nguồn, rule, as-of hoặc reference không thể khôi phục, kết quả cũ chưa thể được kiểm toán đầy đủ.

## 38. Runbook triển khai Java rule engine

1. **Chốt nghiệp vụ:** source, consumer, data product, sáu dimensions và hard gates.
2. **Chốt business grain:** event ID/tenant/source, business key, CDC/revision semantics.
3. **Gắn immutable source snapshot:** raw manifests, provenance, expected partitions, as-of/cutoff.
4. **Tạo `EvaluationContext`:** runId, schema/rules/normalization/reference versions, owner và policy.
5. **Kiểm input integrity:** canonical event IDs, payload conflicts, source scope, event window, hash.
6. **Load `RuleSpec` catalog:** version, severity, applicability, denominator, reason codes.
7. **Evaluate từng rule:** typed result, không dùng boolean success duy nhất.
8. **Tách NOT_APPLICABLE và UNKNOWN:** chỉ N/A khi đủ bằng chứng không thuộc scope.
9. **Phân biệt field-null và source-missing events:** source manifest có aggregate result riêng.
10. **Tạo `CheckResult` bất biến:** subject, versions, outcome, measurement status, evidence ref.
11. **Tổng hợp `RuleRollup`:** PASS/WARN/FAIL/UNKNOWN/ERROR/N/A theo đúng mẫu số.
12. **Phân loại `RowDecision`:** ACCEPTED/QUARANTINED/PENDING; missing rules không ACCEPT.
13. **Giữ all violations:** primary reason có thể riêng, không làm mất phụ thuộc.
14. **Materialize accepted-only fact:** exact key, decimal amount/currency, no duplicate business grain.
15. **Đối soát accepted→fact:** key/value/currency và publication revision.
16. **Đối soát manifest→raw:** expected partitions, missing/extra và on-time/evenual snapshots.
17. **Áp `ConsumerGate`:** policy/version/hard constraints; waiver kiểm scope/expiry.
18. **Persist qua transaction/outbox:** idempotency key + immutable revision, conflict detection.
19. **Giám sát vận hành:** collector health, unknown/stale/error metrics, quarantine/retry, latency.
20. **Run regression:** test matrix 75 trường hợp + SQL/Java equivalence + concurrent/late events.
21. **Thực hành replay:** sửa nguồn có authority, pinned versions, new result revision, audit consumer ACK.
22. **Review chi phí và privacy:** aggregate pass, restricted failure evidence, retention và quyền truy cập.

### 38.1. Scorecard minh họa cuối kỳ

```text
Run             dq-run-W0-v1
Source snapshot snap-W0-v1
Tenant/source   T1 / ORDER_API
Consumer        Finance
As-of           2026-12-10T10:18:00Z
Manifest        CLOSED, VERIFIED

Source:
  expected unique events     12
  observed unique events     10
  missing by count            2
  receipt                    83.3333%
  measurement                FINAL
  outcome                    FAIL

Per-event checks:
  count                      40
  PASS                       28
  FAIL                        5
  NOT_APPLICABLE              7
  UNKNOWN/ERROR               0

Decisions:
  accepted                    5
  quarantined                 5
  pending                     0
  decision coverage          10/10

Accepted fact:
  exact event keys            5
  total VND minor             27000
  key/value parity            PASS

Consumer:
  Finance readiness          BLOCK
  blockers                   SOURCE_NOT_COMPLETE,
                             CRITICAL_ROW_FAILURE
```

## 39. Những sai lầm cần tránh

| Sai lầm | Vì sao sai | Cách đúng |
|---|---|---|
| Một boolean `success` cho mọi lớp | Không biết execution/rule/readiness | Tách các enum/record |
| `job COMPLETED → dataset READY` | Job có thể tìm thấy FAIL | Consumer gate riêng |
| `Outcome.PASS` đi cùng evidence missing | Green dashboard giả | Constructor invariant |
| Dùng `NULL/UNKNOWN` như PASS | Thiếu chứng cứ | Fail-closed với reason |
| Dùng `NOT_APPLICABLE` cho status NULL | Đo applicability sai | UNKNOWN dependency |
| Đếm N/A vào applicable denominator | Completeness sai | Rollup từng outcome |
| Cộng violations thành số events lỗi | Một event có nhiều rules | Distinct affected keys |
| Chia source completeness cho observed | Tự 100% | Verified expected manifest |
| Tạo fake event rows cho source gap | Bịa identity/evidence | Missing-count aggregate |
| Đếm raw attempts thay distinct event IDs | Retry làm phồng population | Identity canonicalization |
| Không pin source snapshot | Replay sai | Immutable source ID |
| Không pin rule/normalization/ref versions | Không so kết quả được | Versioned context |
| Dùng mutable Map trong record | Context đổi giữa run | Defensive copy |
| Timestamp bằng `Instant.now()` mỗi rule | As-of không nhất quán | Inject context clock |
| Boolean nullable unbox trực tiếp | NPE/unknown mất | Explicit tri-state |
| `String.strip` xem như `BTRIM` tuyệt đối | Unicode khác | Cross-runtime tests |
| `Long` amount không xét currency/overflow | Financial parity sai | Minor units/currency/checked arithmetic |
| Error connector thành field FAIL | RCA sai owner | ERROR/UNKNOWN measurement |
| Optional email NULL thành failure | Quarantine sai | Conditional applicability |
| Thiếu mandatory result vẫn ACCEPT | Silent skipped checks | PENDING |
| Chỉ lưu primary reason | Mất lỗi đồng thời | All violations |
| Chỉ lưu aggregate PASS rate | Không sửa được failed event | Restricted per-key evidence |
| Log raw email/customer | Privacy leak | Evidence refs/redaction |
| `ON CONFLICT DO NOTHING` mọi trường hợp | Che changed result | Compare digest/version |
| Chỉ kiểm fact counts | Keys/values có thể bù nhau | Exact parity |
| Gộp amount VND và USD | Mất nghĩa numeric | Per-currency metric |
| Average tỷ lệ partitions không trọng số | Global metric sai | Cộng numerator/denominator |
| Cache qua rule version | Stale quality results | Versioned cache key |
| Sửa lịch sử metric sau late correction | Che on-time breach | Append new revision |
| Xem warning là PASS cho hard privacy | Vi phạm contract | Hard-gate precedence |
| Waiver mutate FAIL thành PASS | Mất audit | Separate exception record |
| Không kiểm collector đã chạy | Missing=0 giả | Monitor of monitor |
| Không xử lý unknown enum khi deserialize | Forward compatibility nguy hiểm | Reject/UNKNOWN |
| Java unit test chỉ assert không exception | Không kiểm semantics | Exact IDs/reasons/denominators |
| Dùng Java demo thay storage constraints | Race, duplicate publish | Unique ledger/transaction/outbox |

## 40. Ghi nhớ

**Thiết kế mô hình kết quả kiểm tra và ngữ cảnh đánh giá** là nền tảng của Data Quality bằng Java: **`EvaluationContext` cố định source snapshot, population, as-of, manifest và các phiên bản**; **`RuleSpec` mô tả ý nghĩa, scope, severity**; **`CheckResult` giữ outcome, measurement status, reason và bằng chứng**; **`MetricRollup` giữ numerator/denominator cùng UNKNOWN/N/A**; **`RowDecision` quyết định ACCEPTED/QUARANTINED/PENDING**; và **`ConsumerGate` quyết định READY/BLOCK/UNKNOWN cho đúng mục đích sử dụng**.

Trong fixture, **12 source events kỳ vọng nhưng mới có 10**: 40 rule observations cho **28 PASS, 5 FAIL, 7 NOT_APPLICABLE**. Có **5 accepted, 5 quarantined**, accepted-only fact **5 keys/27.000 VND** đối soát chính xác, nhưng **source completeness chỉ 10/12≈83,33%**, nên **Finance vẫn BLOCK**. Điều đó minh họa một nguyên lý quan trọng: **đánh giá hoàn tất, fact subset khớp và dữ liệu toàn sản phẩm đạt** là ba kết luận khác nhau.

Một mô hình tốt không cố “bôi xanh” mọi bất định. Nó **giữ nguyên UNKNOWN/ERROR/MISSING_MEASUREMENT**, chứng minh NOT_APPLICABLE, áp dụng fail-closed cho hard gates, lưu bằng chứng với bảo vệ quyền riêng tư, có thể replay khi source/rule/reference thay đổi và tạo nền tảng để người sử dụng dữ liệu hiểu **điều gì đã được kiểm, điều gì được phép sử dụng, điều gì phải sửa, và vì sao**.
