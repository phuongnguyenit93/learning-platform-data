# Tách quy tắc, bộ thực thi và chính sách xử lý lỗi

> **Chương:** Triển khai với Java  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Thiết kế hệ kiểm tra chất lượng dữ liệu bằng Java 17 mà trong đó **quy tắc chất lượng (rule)**, **bộ thực thi và thu thập bằng chứng (executor)**, **chính sách xử lý kết quả và lỗi (policy)** có ranh giới rõ ràng. Người học xây dựng bộ kết quả có kiểu PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE, phân biệt lỗi chạy rule và kết quả dữ liệu, xử lý mất nguồn, replay, version, retry/quarantine/hold/publish, kiểm đủ expected rule instances, lưu metric/evidence với SQL và thử các tình huống bất thường trên dữ liệu mẫu. Các nguyên tắc áp dụng cho sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## 1. Vấn đề thiết kế: một hàm `boolean isValid` không đủ cho DATA_QUALITY

Trong dự án xử lý đơn hàng, một developer có thể bắt đầu từ đoạn Java:

```java
// Mẫu cố ý đơn giản hóa quá mức, KHÔNG dùng làm kiến trúc DQ.
boolean isValid(Order o) {
    return o.customerId() != null
        && o.amount().signum() > 0;
}
```

Mã này bỏ qua hàng loạt câu hỏi quan trọng:

- Khi `status=REFUNDED`, amount âm có thể hợp lệ; áp quy tắc amount dương cho mọi loại đơn là **sai applicability**.
- Khi `status=UNKNOWN_CODE`, chưa đủ thông tin để quyết định PAID-only rule có áp dụng hay không; trả false và coi là amount FAIL sẽ **báo sai nguyên nhân**.
- Khi customer registry/CDC chưa sealed, lookup không thấy customer không đủ chứng minh ID sai; có thể cần `INSUFFICIENT_DATA`.
- Nếu database lookup timeout, đó là **lỗi thực thi**, không phải dữ liệu sai.
- Nếu nguồn không gửi sự kiện O12, một pipeline chỉ duyệt 11 records không có đối tượng để gọi `isValid(O12)`; completeness phải dùng **expected manifest** độc lập.
- Nếu broker retry O04 dưới delivery ID mới, duyệt raw deliveries sẽ đếm O04 hai lần.
- Khi một record có đồng thời hai quy tắc FAIL, phải đếm **hai lần vi phạm** nhưng **một logical record lỗi**.
- Nếu kiểm tra FAIL, có nên cách ly record, cảnh báo, chặn cả batch hay sửa source? **Chính sách vận hành** không phải định nghĩa phép kiểm.
- Nếu worker crash ngay sau ghi result nhưng trước ACK, retry có thể nhân đôi metric/effect khi thiếu idempotency.
- Nếu rule đổi version, dashboard không thể so PASS-rate cũ/mới mà không lưu phiên bản và mẫu số.

Một cấu trúc `try { if (!valid) throw ...; sendToDLQ(); } catch(Exception e) { retry(); }` sẽ trộn lẫn **dữ liệu sai**, **hạ tầng lỗi** và **cách xử lý**, khiến retry một record dữ liệu sai vô hạn hoặc cách ly cả những records chỉ bị timeout.

**Ý tưởng chính:** một kết quả DQ đáng tin cần ít nhất ba thành phần tách trách nhiệm:

1. **Rule:** “Dữ liệu này có đáp ứng hợp đồng nghiệp vụ nào, trên tập áp dụng nào, với evidence nào?”
2. **Executor:** “Rule đã được chạy ở snapshot/version nào? Có tạo đủ kết quả tin cậy không? Lỗi kỹ thuật và retry ra sao?”
3. **Policy:** “Dựa trên kết quả đã xác minh, mức độ nghiêm trọng, source readiness và business risk, hệ được phép accept, cảnh báo, quarantine, hold hay reject publication?”

### 1.1. Tách trách nhiệm không có nghĩa mất liên kết

Rule **không** trực tiếp gửi email/quarantine hoặc cập nhật dashboard. Executor **không** tùy tiện đổi kết quả U thành FAIL để đơn giản hóa. Policy **không** tính lại sự thật nghiệp vụ bằng một predicate riêng rồi bỏ qua output rule. Ba lớp được nối bằng **hợp đồng dữ liệu có kiểu, version và provenance**.

### 1.2. Ví dụ một bản ghi có hai vi phạm nhưng một hành động

Đơn hàng O10 thiếu `customer_id` và đến muộn 35 phút. Các rule cho:

```text
CUSTOMER_REQUIRED     -> FAIL / missing customer
STATUS_DOMAIN         -> PASS
PAID_AMOUNT_POSITIVE  -> NOT_APPLICABLE / status PENDING
ARRIVAL_WITHIN_15M    -> FAIL / 35 minutes

quality counts:
    rule FAIL instances = 2
    distinct bad logical events = 1

policy:
    QUARANTINE record because required customer missing
    ALSO emit lateness telemetry/alert according to policy
```

Policy ưu tiên action bảo vệ nghiệp vụ **QUARANTINE**, nhưng vẫn giữ mọi rule outcomes để root-cause analysis. Không viết `else if` ở rule layer khiến phát hiện customer FAIL rồi bỏ qua rule timeliness.

## 2. Kiến trúc ba lớp và các hợp đồng quanh chúng

### 2.1. Sơ đồ tổng thể

```mermaid
flowchart TD
    A["Producer manifests + raw deliveries"] --> B["Canonical input / revision guard"]
    B --> C["RuleExecutor: snapshot, attempt, budget, evidence"]
    R["Versioned rule catalog + pure rule implementations"] --> C
    F["Reference snapshots / contracts"] --> C
    C --> D["Typed evaluation receipts + execution states"]
    E["Expected rule-instance inventory"] --> G["Result reconciliation"]
    D --> G
    G --> H["DecisionPolicy: severity, retry, quarantine, hold"]
    H --> I["Idempotent effect executor + outbox"]
    I --> J["Accepted view / quarantine / alerts / publish gate"]
    J --> K["Consumer applied-generation proof"]
    G --> L["P/F/U/N/A/M metrics + coverage + evidence"]
    K --> L
```

Bên cạnh ba lớp cốt lõi còn có **vùng quản lý đầu vào/đầu ra**: source manifest, authoritative revision, reference readiness, output ledger và consumers. Nếu đầu vào thiếu hoặc kết quả không có, không một rule Java thuần nào tự phát hiện đầy đủ mọi lỗi.

### 2.2. Bảng ranh giới trách nhiệm

| Thành phần | Chịu trách nhiệm | Tuyệt đối tránh |
| --- | --- | --- |
| **Rule definition** | Rule ID/version, dimension, applicable population, ngưỡng, reason codes, logic kiểm bằng dữ liệu đã chuẩn hóa. | Retry network, commit DB, gửi alert, tự xóa record. |
| **Rule evaluator** | Trả outcome P/F/U/N/A có căn cứ từ input/context đã được pin. | Quyết định business action hoặc gán timeout thành data FAIL. |
| **Executor/orchestrator** | Lên kế hoạch expected checks, concurrency/attempt, timeout, error classification, receipt, trace, idempotency. | Tự viết lại rule nghiệp vụ trong các `catch`. |
| **Policy engine** | Map trusted outcomes + severity + nguồn/scope risk → action/hold/escalation. | Thay đổi source truth hoặc bỏ qua U/MISSING vì muốn pipeline xanh. |
| **Effect handler** | Ghi quarantine, metric run, outbox, alert/consumer reconciliation theo idempotency key. | Dùng `event_id` trần khi namespace/version quan trọng. |
| **Governance/catalog** | Approve version, rule ownership, exception, priority, SLA/threshold, audit. | Cấu hình âm thầm thay đổi làm mất tính tái lập. |

### 2.3. Dependency direction

```text
domain model / Rule contracts
           ↑
     pure rules
           ↑
    executor adapters
           ↑
         policy
           ↑
     effect adapters

External source/ref/storage/broker APIs are injected through ports,
not hardcoded inside business predicates.
```

Sơ đồ mũi tên ở đây biểu diễn **phụ thuộc vào hợp đồng chung**; trong implementation có thể dùng hexagonal/clean architecture để các lớp orchestration phụ thuộc vào interface Rule, ResultStore, ReferenceProvider, ActionSink thay vì concrete database vendor.

### 2.4. Khi nào rule cần dữ liệu tham chiếu?

Không nhất thiết mọi rule đều là pure predicate chỉ nhìn một row. Một rule accuracy hoặc referential integrity có thể cần **verified reference snapshot**. Có hai cách:

1. Executor chuẩn bị `EvaluationContext` gồm customer registry as-of/proof rồi gọi **deterministic rule** trên snapshot đó.
2. Rule nhận một **read-only reference port**, nhưng executor phải pin source/ref version, cấp budget và classify timeout để rule không nuốt lỗi rồi trả FAIL.

Đối với bài thực hành, chọn cách (1): rule không làm I/O. Điều đó giúp unit test cực nhanh và reproducible; reference readiness/incompleteness được diễn đạt trong context/outcome, không trong bất kỳ `catch(SQLException)` nào của rule.

## 3. Ba không gian trạng thái không được nhập làm một

### 3.1. Kết quả đánh giá dữ liệu

| Outcome | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **PASS** | Rule áp dụng, có dữ liệu/bằng chứng đủ, điều kiện đạt. | PAID amount=100 VND >0. |
| **FAIL** | Rule áp dụng, có bằng chứng đủ, điều kiện vi phạm. | PAID amount=-20 VND. |
| **INSUFFICIENT_DATA (U)** | Rule đã chạy nhưng điều kiện/bằng chứng cần thiết chưa đủ. | Status unknown nên chưa xác định paid-only applicability; reference chưa sealed. |
| **NOT_APPLICABLE (N/A)** | Có căn cứ rõ rằng rule không áp cho event/scope này. | Amount-positive rule chỉ áp PAID; REFUNDED không thuộc diện. |

**Rule logic có thể nhận diện dữ liệu không hợp lệ đã biết mà rule phụ thuộc chưa quyết định được.** Ví dụ STATUS_DOMAIN=FAIL trên `UNKNOWN_CODE` trong khi PAID_AMOUNT_POSITIVE=U, không được đếm U thành một FAIL thứ hai. Muốn biết bao nhiêu records sai, phải đếm theo *rule FAIL* và union theo logical grain.

### 3.2. Trạng thái thực thi và thu thập phép đo

| Execution/collection state | Ý nghĩa | Hành động sơ bộ |
| --- | --- | --- |
| **SUCCEEDED** | Đã có rule outcome được tạo đúng snapshot; vẫn cần validate/persist proof. | Đưa vào result reconciliation. |
| **RETRYABLE_FAILURE** | Lỗi cơ sở hạ tầng tạm thời; chưa có trusted outcome. | Retry theo budget/idempotency. |
| **PERMANENT_FAILURE** | Lỗi cấu hình/contract/code không giải quyết bằng retry tức thời. | Escalate/dead-letter việc thực thi, chặn phép đo bắt buộc. |
| **MISSING_RESULT** | Expected check không xuất hiện trong trusted result store tại cutoff. | Reconcile/retry worker, không tự gán PASS. |
| **STALE_RESULT** | Có result nhưng source/rule/ref version khác expected. | Re-evaluate, không gộp cùng metric run. |
| **DUPLICATE_CONFLICT** | Hai receipts cùng idempotency scope nhưng kết quả/hashes khác nhau. | Quarantine evidence và điều tra. |

**MISSING_RESULT** được phát hiện khi đối soát expected inventory với actual trusted receipts; rule code đơn lẻ không thể trả MISSING_RESULT cho một event mà chính executor chưa hề gọi.

### 3.3. Quyết định vận hành không phải dữ liệu hay execution outcome

| Action | Ý nghĩa | Scope |
| --- | --- | --- |
| **ACCEPT** | Cho row vào accepted stream/view khi rule gates đủ. | Record/effect. |
| **ACCEPT_WITH_ALERT** | Vẫn sử dụng row, nhưng phát cảnh báo/metric về rule mềm. | Record + alert. |
| **QUARANTINE** | Giữ raw/evidence và không phát row vào trusted outputs. | Record/partition. |
| **HOLD_FOR_EVIDENCE** | Đợi source/ref/truth hoặc rule result đủ, không tự FAIL/ACCEPT. | Record/partition/batch. |
| **RETRY_EVALUATION** | Chạy lại tác vụ đo, không retry “sửa” dữ liệu sai. | Evaluation attempt. |
| **REJECT_PUBLICATION** | Chặn phát hành data product/run theo gate bắt buộc. | Batch/window/product. |
| **ESCALATE** | Gửi issue tới owner kèm reason, impact, deadline. | Incident/operations. |

Một record có thể có **primary action** là QUARANTINE và nhiều **secondary effects** như alert, recheck, evidence write. Policy cần lưu **lý do và phiên bản**; không chỉ ghi một boolean accepted.

### 3.4. Ba cấu trúc kết quả khác nhau

```text
RuleDecision:
  rule_id, rule_version
  outcome = P/F/U/N
  reason_code
  evidence_ref / applicability_proof

ExecutionReceipt:
  logical_event_key, source_revision
  rule_id/version, reference snapshot
  run_id/attempt_id
  execution_state
  optional RuleDecision when succeeded
  error_class (sanitized)

PolicyDecision:
  policy_version, scope, triggering rule(s)
  primary_action + secondary effects
  reason, owner, review_deadline
  input receipt IDs / evidence digest
```

Trạng thái **SUCCEEDED** cùng với `outcome=FAIL` là hoàn toàn bình thường: phép đo **đã chạy thành công và phát hiện dữ liệu sai**. Ngược lại, một lần chạy lỗi timeout không có `outcome=FAIL` vì dữ liệu chưa được đánh giá.

## 4. Tình huống xuyên suốt: 12 expected orders, 11 logical arrivals, 12 deliveries

### 4.1. Hợp đồng nguồn và grain

Nguồn `POS_A`, tenant `T1`, batch `B-2026-12-10`, logical key:

```text
(tenant_id, source_system, batch_id, order_id)
```

Manifest `M1` đã **sealed và verified** liệt kê expected O01..O12 (12 keys). Producer gửi 11 logical events O01..O11; O12 không đến trước cutoff. O04 được giao lại dưới một delivery ID khác, nên raw delivery count=12. Trong fixture, mỗi logical event chỉ có một authoritative source revision 1.

Rule catalog version `rules-v1`:

| Rule ID | Dimension | Applicable population | Điều kiện PASS |
| --- | --- | --- | --- |
| `CUSTOMER_REQUIRED` | Completeness | Mọi arrived canonical order. | Customer ID có giá trị không blank theo normalization policy. |
| `STATUS_DOMAIN` | Validity | Mọi arrived canonical order. | Status thuộc PAID/PENDING/CANCELLED/REFUNDED. |
| `PAID_AMOUNT_POSITIVE` | Validity | Chỉ status PAID hợp lệ. | Amount numeric >0 VND; status invalid → U; non-PAID hợp lệ → verified N/A. |
| `ARRIVAL_WITHIN_15M` | Timeliness | Mọi canonical order có event/first-arrival time đáng tin. | First arrival không âm và không trễ quá 15 phút. |

Các rule trên **không** đủ chứng minh financial accuracy hay referential existence; điều đó cần truth/reference independent và versioned.

### 4.2. Dữ liệu mẫu

| Order | Customer | Status | Amount VND | Arrival lag | Chú ý |
| --- | --- | --- | ---: | ---: | --- |
| O01 | C01 | PAID | 100 | 2 phút | Đạt bốn rule. |
| O02 | C02 | PAID | 200 | 3 phút | Đạt. |
| O03 | Blank | PAID | 150 | 3 phút | Customer required FAIL. |
| O04 | C04 | PAID | 80 | 2 phút | Có thêm delivery replay. |
| O05 | C05 | PAID | -20 | 3 phút | Paid amount FAIL. |
| O06 | C06 | REFUNDED | -30 | 2 phút | Paid-only rule N/A. |
| O07 | C07 | CANCELLED | 70 | 2 phút | Paid-only rule N/A. |
| O08 | C08 | PENDING | 90 | 4 phút | Paid-only rule N/A. |
| O09 | C09 | PAID | 50 | 21 phút | Arrival late FAIL. |
| O10 | NULL | PENDING | 60 | 35 phút | Customer FAIL **và** late FAIL. |
| O11 | C11 | UNKNOWN_CODE | 120 | 3 phút | Status FAIL; paid amount U. |
| O12 | — | **Không đến** | — | — | Expected missing source, không có row để chạy rule. |

Không ngẫu nhiên gán FAIL cho O12 ở cả bốn row rules. Nó là **source missing** theo verified manifest; record-level validity/timeliness không có dữ liệu để đánh giá.

### 4.3. Oracle kết quả

```text
expected logical source keys          12
arrived canonical logical orders      11
raw transport deliveries              12
missing source keys                    1  (O12)
extra delivery                         1  (O04 replay)

CUSTOMER_REQUIRED:       P=9,  F=2, U=0, N=0
STATUS_DOMAIN:           P=10, F=1, U=0, N=0
PAID_AMOUNT_POSITIVE:    P=5,  F=1, U=1, N=4
ARRIVAL_WITHIN_15M:      P=9,  F=2, U=0, N=0

trusted logical rule decisions        44 (11 x 4)
outcomes overall P/F/U/N          33 / 6 / 1 / 4
distinct logical orders with FAIL      5
total rule FAIL instances              6
observed canonical amount VND        870
observed PAID amount VND             560
```

Từ 11 canonical orders:

- O03, O05, O09, O10, O11 là **5 distinct orders** có ít nhất một FAIL.
- O10 có **hai** violations, nên total FAIL instances =6.
- `PAID_AMOUNT_POSITIVE` có đúng 6 applicable confirmed PAID orders: 5 PASS, 1 FAIL; N/A=4, U=1.
- Raw amount nếu cộng O04 replay thêm 80 sẽ thành **950 VND**, nhưng đó là delivery-level sum, không phải observed logical order sum hay verified revenue.
- Timeliness “on time among arrived” =`9/11≈81,82%`; “source arrival completeness”=`11/12≈91,67%`. Không tráo mẫu số hoặc gọi missed O12 “on time”.

### 4.4. Chính sách ứng dụng minh họa

**Rule severity/gating** được policy owner phê duyệt cho bài:

```text
HARD:
  CUSTOMER_REQUIRED
  STATUS_DOMAIN
  PAID_AMOUNT_POSITIVE

SOFT / observe-and-alert:
  ARRIVAL_WITHIN_15M

If mandatory rule execution missing/error:
  RETRY_EVALUATION, HOLD record/product until reconciled
If any trusted HARD FAIL:
  QUARANTINE
Else if HARD U:
  HOLD_FOR_EVIDENCE
Else if only SOFT FAIL:
  ACCEPT_WITH_ALERT
Else:
  ACCEPT

Batch source completeness:
  O12 missing at verified cutoff -> REJECT_PUBLICATION
  unless an explicit scoped waiver is approved and audited
```

Điểm cần nhớ: **quarantine record** không tự sửa source; **reject publication** là gate của data product, không phải một row outcome. Chính sách minh họa có thể thay đổi theo risk (tài chính, báo cáo, monitoring) và phải giữ version/owner/cutoff.

### 4.5. Phân loại action dự kiến

| Policy action trên 11 arrived orders | Orders | Số lượng |
| --- | --- | ---: |
| QUARANTINE (HARD FAIL) | O03, O05, O10, O11 | 4 |
| ACCEPT_WITH_ALERT (SOFT FAIL only) | O09 | 1 |
| ACCEPT | O01, O02, O04, O06, O07, O08 | 6 |
| HOLD_FOR_EVIDENCE | Không có trong fixture đủ kết quả. | 0 |
| RETRY_EVALUATION | Không có trong fixture chạy rule thành công. | 0 |

O11 có STATUS_DOMAIN FAIL và PAID rule U; policy chọn **QUARANTINE vì HARD FAIL**, không để HARD U che FAIL. O10 có hard customer FAIL và soft late FAIL, vì thế cũng QUARANTINE và vẫn lưu lateness evidence. O12 không nằm trong bảng row-level actions; batch gate reject theo manifest. Đây là **hai scopes** cần được tính riêng.

## 5. Thiết kế domain model bằng Java 17: kết quả có kiểu, không dùng boolean mơ hồ

### 5.1. Immutable records cho input

Java 17 có `record` phù hợp với dữ liệu không cần mutable setter:

```java
import java.math.BigDecimal;
import java.time.Instant;

record OrderEvent(
    String tenantId,
    String sourceSystem,
    String batchId,
    String orderId,
    long sourceRevision,
    String customerId,
    String status,
    BigDecimal amountVnd,
    Instant eventAt,
    Instant firstIngestedAt,
    String payloadFingerprint
) {}
```

Không dùng `double` cho tiền, không cho presentation/UI tự chuẩn hóa status rồi âm thầm đổi source evidence. Một `record` chỉ bất biến ở mức field references (**shallow immutable**); nếu chứa `List`/`Map` mutable, cần defensive copy/unmodifiable context. Dữ liệu JSON/PII nên được xử lý ở boundary theo ACL, không in toàn bộ payload vào error logs.

### 5.2. Bốn outcomes và các reason codes có ý nghĩa

```java
enum QualityOutcome {
    PASS,
    FAIL,
    INSUFFICIENT_DATA,
    NOT_APPLICABLE
}

record RuleDecision(
    QualityOutcome outcome,
    String reasonCode,
    String evidenceRef
) {
    RuleDecision {
        java.util.Objects.requireNonNull(outcome);
        java.util.Objects.requireNonNull(reasonCode);
        java.util.Objects.requireNonNull(evidenceRef);
    }
}
```

**Evidence reference** có thể là locator/manifest digest/hashed assertion trong hệ thật. Trong fixture dùng nhãn giả để minh họa cấu trúc; không coi một string `"evidence-ok"` là proof đã được ký. Tránh reasonCode chứa customer ID, raw SQL hoặc secrets.

Ví dụ:

```text
PASS + "PAID_AMOUNT_POSITIVE" + rule-input-snapshot-ref
FAIL + "PAID_AMOUNT_NON_POSITIVE" + rule-input-snapshot-ref
U    + "STATUS_UNKNOWN_FOR_PAID_RULE" + rule-input-snapshot-ref
N/A  + "NON_PAID_STATUS_EXCLUDED" + applicability-contract-ref
```

RuleDecision không tự chứa `status=SUCCEEDED`; đó là thuộc tính của **ExecutionReceipt**.

### 5.3. Execution record giữ quyền độc lập của trạng thái vận hành

```java
enum ExecutionState {
    SUCCEEDED,
    RETRYABLE_FAILURE,
    PERMANENT_FAILURE,
    MISSING_RESULT,
    STALE_RESULT
}

record ExecutionReceipt(
    String evaluationKey,
    String ruleId,
    String ruleVersion,
    String attemptId,
    ExecutionState state,
    RuleDecision decision,
    String safeFailureCode
) {
    ExecutionReceipt {
        if (state == ExecutionState.SUCCEEDED
            && decision == null) {
            throw new IllegalArgumentException(
                "Succeeded execution needs a decision"
            );
        }
        if (state != ExecutionState.SUCCEEDED
            && decision != null) {
            throw new IllegalArgumentException(
                "Non-success cannot claim trusted DQ outcome"
            );
        }
    }
}
```

Đoạn mẫu trên là **mô hình hợp đồng riêng** để giải thích; mục 9 sẽ đưa **một file Java hoàn chỉnh** dùng cùng nguyên tắc nhưng tên loại nội bộ ngắn hơn. `MISSING_RESULT` không sinh từ một lần thực thi thất bại cụ thể; nó xuất hiện ở reconciliation layer khi không có expected receipt, vì thế hệ thực thường lưu nó như collection status, không bắt rule code phát ra.

### 5.4. Quy tắc thuần và context có version

```java
interface QualityRule<T> {
    String id();
    String version();
    RuleDecision evaluate(
        T record,
        EvaluationContext context
    );
}

record EvaluationContext(
    String sourceSnapshotId,
    String ruleSetVersion,
    String referenceSnapshotId,
    boolean referenceReady,
    Instant asOfCutoff
) {}
```

Trong kiến trúc production, `EvaluationContext` còn chứa permissions/tenant, currency/rule semantics, verified expected manifest locator và provenance. Không dùng boolean `referenceReady=true` vô điều kiện để kết luận mọi references tồn tại; cần xác nhận **snapshot sealed/verified và complete for keyspace**. Nếu context immutable và đã pin source/ref versions, rule có thể replay deterministic.

### 5.5. Typed outcomes giúp tránh catch-all

So sánh:

```java
// Sai: mọi lỗi đều biến thành data FAIL.
try {
    return lookupAndValidate(input);
} catch (Exception ignored) {
    return false;
}
```

Với thiết kế mới:

```text
source has authoritative contradictory value
    -> RuleDecision FAIL

reference absent because not sealed
    -> RuleDecision INSUFFICIENT_DATA

reference lookup cannot connect
    -> ExecutionState RETRYABLE_FAILURE

rule code throws NullPointerException
    -> ExecutionState PERMANENT_FAILURE
       or incident investigation, not data FAIL

rule expected but no persisted receipt
    -> MISSING_RESULT on reconciliation
```

Một rule không có external I/O vẫn có thể ném exception vì code bug; executor phải bảo vệ việc ghi kết quả/giám sát, không dùng fallback PASS. Phân loại transient vs permanent cần chính sách lỗi hạ tầng/version cụ thể; không tự mặc định mọi `RuntimeException` đều có thể retry.

## 6. Thiết kế rule: applicability, predicates và evidence

### 6.1. Rule catalog là hợp đồng, không chỉ tên class

Mỗi rule cần metadata phiên bản:

```yaml
id: "PAID_AMOUNT_POSITIVE"
version: "1.0.0"
dimension: "VALIDITY"
target_grain: "tenant,source,batch,order_id,source_revision"
applicability:
  source_status_version: "status-contract-v1"
  known_paid_status: "PAID"
  verified_exclusions:
    - "PENDING"
    - "CANCELLED"
    - "REFUNDED"
  unknown_status: "INSUFFICIENT_DATA"
predicate:
  amount_currency: "VND"
  amount_format: "NUMERIC"
  required_for_paid: true
  strictly_greater_than: 0
evidence:
  require_source_payload_version: true
  require_rule_version: true
owner: "data-quality-rule-owner"
```

Với real source nhiều currency, amount phải kèm currency và quy tắc chuyển đổi có hiệu lực; không so trực tiếp `amount>0` với string không được parse/loại tiền tùy tiện. Rule "paid amount positive" là **validity business rule**, không tự chứng minh amount đúng hóa đơn (accuracy).

### 6.2. Phân biệt applicability khỏi predicate

Một quy tắc conditional có hai bước logic:

1. **Xác định applicability bằng chứng cứ:** status PAID → áp dụng; status hợp lệ khác → N/A; status unknown → U.
2. **Chỉ khi áp dụng:** amount >0 → PASS, còn NULL/0/âm → FAIL theo contract.

```java
// Pseudocode: no external I/O, evidenceRef is illustrative.
RuleDecision paidAmount(OrderEvent e) {
    if (e.status() == null) {
        return new RuleDecision(
            QualityOutcome.INSUFFICIENT_DATA,
            "STATUS_MISSING_FOR_APPLICABILITY","evidence"
        );
    }
    if ("PAID".equals(e.status())) {
        boolean positive = e.amountVnd() != null
            && e.amountVnd().signum() > 0;
        return new RuleDecision(
            positive ? QualityOutcome.PASS
                     : QualityOutcome.FAIL,
            positive ? "PAID_AMOUNT_POSITIVE"
                     : "PAID_AMOUNT_NON_POSITIVE",
            "evidence"
        );
    }
    if (java.util.Set.of(
        "PENDING","CANCELLED","REFUNDED"
    ).contains(e.status())) {
        return new RuleDecision(
            QualityOutcome.NOT_APPLICABLE,
            "VERIFIED_NON_PAID_STATUS","evidence"
        );
    }
    return new RuleDecision(
        QualityOutcome.INSUFFICIENT_DATA,
        "UNKNOWN_STATUS_FOR_APPLICABILITY","evidence"
    );
}
```

Ở đây `Set.of(...).contains(e.status())` được gọi **sau** nhánh NULL; Java immutable `Set.of` không nhận null, và `contains(null)` có thể ném `NullPointerException`. Đưa NULL vào đầu sẽ là **PERMANENT_FAILURE** do bug thay vì U, làm benchmark DQ đo sai; phải có conformance tests.

### 6.3. Chuẩn hóa và khoảng cách giữa SQL/Java

Một required customer rule thường dùng:

```sql
customer_id IS NULL OR BTRIM(customer_id)=''
```

Trong PostgreSQL, `BTRIM` mặc định xóa **dấu cách** đầu/cuối, không tự đồng nghĩa toàn bộ Unicode whitespace. Trong Java, `String.isBlank()` kiểm các Unicode whitespace theo định nghĩa JDK, nên hai môi trường có thể khác nhau đối với tabs/non-breaking spaces/Unicode. Với bài mẫu, ta dùng **blank chỉ gồm ký tự ASCII space** để phép đo Java tương thích với chính sách SQL mẫu; trên production cần định nghĩa normalization version, tests SQL↔Java và yêu cầu nguồn.

### 6.4. Rule cần reference snapshot: chưa sẵn không là orphan

Ví dụ `CUSTOMER_EXISTS`:

```text
if customerId is missing:
  required-field rule = FAIL
  existence rule = U or BLOCKED_BY_REQUIRED_FIELD
  depending explicit applicability contract

else if authoritative customer registry not ready:
  existence rule = U / REFERENCE_NOT_READY

else if verified snapshot says customerId absent:
  existence rule = FAIL / CONFIRMED_ORPHAN

else:
  existence rule = PASS
```

Nếu external registry lookup bị timeout, executor nhận **RETRYABLE_FAILURE** trước khi có trusted rule decision. Không nuốt timeout và trả `FAIL/ORPHAN`. Cần nguồn registry as-of/version và timestamp/tenant scoping, tránh false orphan do CDC lag.

### 6.5. Không thực thi rules phụ thuộc theo thứ tự làm mất evidence

Nếu STATUS_DOMAIN FAIL, PAID amount applicability U; nếu CUSTOMER_REQUIRED FAIL, timeliness vẫn có thể kiểm. Tránh dạng:

```java
if (!validCustomer(e)) return failed;
if (!validStatus(e)) return failed;
if (!validAmount(e)) return failed;
// ...
```

Thay bằng executor chạy **tất cả expected applicable/conditional checks theo catalog** và thu từng outcome. Với rule phụ thuộc source chuẩn hóa, có thể dùng dependency DAG; rule bị chặn phải phát **U/blocked reason** hoặc collection-state rõ, không biến mất khỏi inventory.

### 6.6. Rule semantics nên giữ stable reason codes

Ví dụ reason codes:

| Rule | Outcome | Reason |
| --- | --- | --- |
| CUSTOMER_REQUIRED | PASS | `CUSTOMER_PRESENT` |
| CUSTOMER_REQUIRED | FAIL | `CUSTOMER_NULL_OR_BLANK` |
| STATUS_DOMAIN | FAIL | `STATUS_OUT_OF_DOMAIN` |
| PAID_AMOUNT_POSITIVE | U | `STATUS_UNKNOWN_FOR_APPLICABILITY` |
| PAID_AMOUNT_POSITIVE | N/A | `VERIFIED_NON_PAID_STATUS` |
| ARRIVAL_WITHIN_15M | FAIL | `ARRIVAL_LAG_ABOVE_15M` |
| ARRIVAL_WITHIN_15M | U | `TIMESTAMP_INTEGRITY_UNKNOWN` |

Reason code thay đổi có version để RCA dashboards không phá nhóm lỗi. **Không** nhét PII, SQL error stack hoặc raw payload vào reason labels/tags.

## 7. Bộ thực thi: orchestrate, retry, receipts và missing checks

### 7.1. Quy trình executor

```mermaid
flowchart TD
    A["Expected rules for logical source event"] --> B["Pin source + rule + reference versions"]
    B --> C{"Input ready?"}
    C -->|No source event| D["SOURCE_MISSING in manifest reconciliation"]
    C -->|Input present| E["Run rule with timeout/budget"]
    E -->|Return RuleDecision| F["SUCCEEDED + P/F/U/N/A"]
    E -->|Transient error| G["RETRYABLE_FAILURE no DQ outcome"]
    E -->|Permanent error| H["PERMANENT_FAILURE no DQ outcome"]
    F --> I["Persist idempotent receipt"]
    G --> I
    H --> I
    I --> J["Compare expected instances vs trusted receipts"]
    J --> K{"Complete and versions match?"}
    K -->|No| L["MISSING/STALE/CONFLICT -> hold/retry/escalate"]
    K -->|Yes| M["Policy engine may decide actions"]
```

### 7.2. Expected inventory là trung tâm

Với 11 arrived canonical orders và 4 mandatory/declared rules, executor dự kiến **44 rule instances**. Nó phải ghi expected keys **trước hoặc atomically với run scheduling**:

```text
eval_key =
  tenant/source/batch/order_id/source_revision
  + rule_id/rule_version
  + source_snapshot_id/reference_snapshot_id
  + evaluation_run_id
```

Nếu chỉ tính `COUNT(actual_result_rows)` để làm số expected, worker chết trước khi ghi sẽ tự làm mất denominator. Cần expected rule inventory từ rule catalog+canonical source keys (theo applicability planning đã version hóa) và LEFT JOIN actual trusted results.

### 7.3. Retry thuộc executor, không thuộc rule

Một rule class không nên tự `Thread.sleep(2000)` và gọi DB lại khi timeout. Executor quyết:

- Có lỗi transient được nhận diện không (timeout, 429, connection reset)?
- Retry budget tối đa, exponential backoff và jitter?
- Circuit breaker/reference readiness và deadline còn đủ không?
- Same snapshot/version còn khả dụng không hay cần replan?
- Đã có committed result cho idempotency key này chưa?
- Có poison bug/permanent config/schema mismatch không?

Retry **không biến** một business FAIL thành PASS. Nếu `PAID_AMOUNT_POSITIVE=FAIL` vì amount -20, chạy lại rule với cùng source snapshot vẫn cho FAIL; nên quarantine/escalate theo policy, không retry vô hạn với hy vọng “tự hết lỗi”.

### 7.4. Timeout không có trusted outcome

Nếu worker timeout sau 5 giây, executor ghi `RETRYABLE_FAILURE` hoặc trạng thái lỗi phù hợp, **không** ghi `RuleDecision(FAIL)` cho record. Nếu bản thực thi cũ đã commit nhưng ACK mất, retry phải fetch/dedup result theo key trước khi ghi; không tạo hai trusted outcomes cho một phiên bản.

### 7.5. Execution error budget và cách cô lập

| Error cause | Có thể retry? | Không được làm |
| --- | --- | --- |
| 503/reference service unavailable | Có, theo budget và pinned snapshot. | Tạo orphan FAIL. |
| Network timeout/connection reset | Có, bảo đảm idempotency và cutoff. | Ghi PASS từ cached stale result. |
| Unsupported rule version | Không cho tới khi config được sửa. | Dùng rule version cũ thay thế âm thầm. |
| Malformed source schema/payload | Thường permanent input/contract issue hoặc quarantine. | Retry vô hạn làm nghẽn queue. |
| `NullPointerException` trong rule code | Bug; điều tra/deploy fix. | Đánh dữ liệu FAIL không bằng chứng. |
| Source event missing | Re-fetch/replay theo manifest, scope-level issue. | Sinh event giả và bắt mọi rule FAIL. |
| Reference not sealed but lookup available | Rule U hoặc executor hold theo contract. | Coi lookup âm tính là confirmed orphan. |
| Worker crash before result write | Missing on reconciliation, retry. | Báo 0 FAIL thành 100% PASS. |

### 7.6. Parallelism không bỏ qua thứ tự nguồn

Rules độc lập về mặt toán học có thể chạy song song trên nhiều records, nhưng cần giữ:

- Source-key/tenant namespace và authoritative revision.
- Per-record expected rule inventory.
- Correlation ID và one committed result/version.
- Rules phụ thuộc stateful sequence, window/watermark phải dùng đúng source order/as-of.
- Deadline và backpressure; không phát “complete” khi vẫn có pending checks.

Một executor dùng `CompletableFuture.allOf` rồi đọc results phải xử lý timeout/errors **cho từng expected check**, không chỉ một exception tổng khiến 43 successful results bị quên hoặc check thứ 44 được đánh PASS giả.

### 7.7. Batch partial results và checkpoint

Đối với batch 1 triệu events:

```text
run inventory: expected source keys and rule checks
  -> partition/attempt lease with fencing token
  -> evaluator workers write idempotent receipts
  -> reconciliation counts trusted/stale/missing
  -> rule + data quality gates
  -> atomic metric generation publish
  -> outbox and consumer applied-version proof
```

**Checkpoint thành công** phải phản ánh dữ liệu/receipts đã commit, không chỉ vị trí worker đang xử lý trong memory. Khi crash/replay, leases/fencing/token CAS ngăn stale worker commit thay generation mới. Tầng policy không thay source events để “đảm bảo hết pending”.

## 8. Chính sách xử lý: một bộ quyết định có version và precedence

### 8.1. Chính sách không quyết định lại facts

Policy nhận `ExecutionReceipt` **đã xác minh** từ executor; nó không tự query một bảng khác với source snapshot khác để quyết định `amount>0`. Nếu logic rule đổi, tạo phiên bản mới và re-evaluate, không patch policy để giả như data PASS.

### 8.2. Bảng precedence áp dụng cho record

| Điều kiện | Primary action | Secondary effects |
| --- | --- | --- |
| Expected mandatory receipt thiếu/lỗi/stale | RETRY_EVALUATION hoặc HOLD khi hết retry budget. | Alert evaluator owner, giữ expected inventory. |
| Có trusted **HARD FAIL** | QUARANTINE. | Log rule FAIL, incident/source owner. |
| Không HARD FAIL nhưng có **HARD U** | HOLD_FOR_EVIDENCE. | Recheck reference/applicability. |
| Không hard issue nhưng có **SOFT FAIL** | ACCEPT_WITH_ALERT. | Lateness metric/alert. |
| Không issue có ảnh hưởng theo policy | ACCEPT. | Metric/evidence bình thường. |

Nếu đồng thời HARD FAIL và HARD U, vẫn quarantine vì có lỗi đã được xác minh; **không xóa U** trong evidence. Nếu mandatory evaluation chưa tạo trusted receipt, không chắc tổng outcome đã đầy đủ; thông thường ưu tiên **HOLD/RETRY** ngay cả khi một rule khác đã FAIL, để bảo đảm quan sát đầy đủ và tránh mất lỗi kỹ thuật. Policy có thể **cách ly tạm ngay** dựa confirmed hard FAIL và đồng thời giữ run chưa complete; cần ghi rõ action scope khác nhau.

### 8.3. Record-level action khác batch publication gate

Một batch có thể có 6 records được ACCEPT, 1 ACCEPT_WITH_ALERT, 4 QUARANTINE, nhưng **O12 expected chưa đến**. Nếu source completeness threshold của batch là 100%, publication gate `REJECT_PUBLICATION`, dù accepted records có thể được giữ trong staging.

Khi business cho phép partial publication:

- Cần waiver với owner, phạm vi source/partition/window, expiration và residual risk.
- Downstream biết `PARTIAL`, expected count, missing count và manifest version.
- Không gọi partial delivery 100% source-complete.
- Khi O12 đến muộn, revalidate, publish generation/revision mới; giữ historical late/missing breach.

### 8.4. Policy matrix lưu ngoài rule implementation

```yaml
policy_id: "dq-order-policy-v1"
scope: "T1/POS_A/order-batch"
rule_set_version: "rules-v1"
hard_rules:
  - "CUSTOMER_REQUIRED"
  - "STATUS_DOMAIN"
  - "PAID_AMOUNT_POSITIVE"
soft_rules:
  - "ARRIVAL_WITHIN_15M"
on_hard_fail: "QUARANTINE"
on_hard_insufficient: "HOLD_FOR_EVIDENCE"
on_soft_fail_only: "ACCEPT_WITH_ALERT"
on_execution_failure: "RETRY_EVALUATION"
on_missing_trusted_result_at_cutoff: "HOLD_AND_ESCALATE"
batch_source_coverage_gate:
  expected_manifest_required: true
  threshold: 1.0
  on_breach: "REJECT_PUBLICATION"
owners:
  policy_owner: "business-data-owner"
  evaluator_owner: "dq-platform-team"
  quarantine_owner: "source-steward"
```

Đây là policy ví dụ, không có nghĩa tất cả các data products đều cần 100% completeness hoặc cho late rule SOFT. Thresholds, owners và waiver cần được phê duyệt cho use case thực.

### 8.5. Không nhét side effects vào policy function

Một thiết kế đơn giản, test được:

```java
// Conceptual contract:
// DecisionPolicy decides; EffectExecutor performs.
PolicyDecision decide(
    List<ExecutionReceipt> verifiedReceipts,
    PolicyConfiguration policy
);

// Side-effect boundary:
// void persistDecisionAndOutbox(PolicyDecision decision);
```

Đoạn trên là **chữ ký khái niệm**, chưa phải file Java độc lập biên dịch vì các kiểu có thể nằm trong class production. Ở mục 9, chương trình tự chứa mô phỏng decision và assertions mà không gọi external I/O.

### 8.6. Thứ tự nghiệp vụ và lý do quyết định

Một policy explanation nên lưu:

```text
order O10:
  policy_version: dq-order-policy-v1
  action: QUARANTINE
  triggering_hard_rule: CUSTOMER_REQUIRED/FAIL
  additional_observation:
    ARRIVAL_WITHIN_15M/FAIL (35 minutes)
  evidence:
    source revision + rule result receipts
  executor_health: all four SUCCEEDED
  consumer_effects: not published to trusted view
```

Không log full customer payload; chỉ giữ reason codes, restricted evidence refs và counts. Các lỗi dữ liệu/quarantine records phải tuân SLA remediation và retention, tránh vùng quarantine thành kho dữ liệu nhạy cảm không quản trị.

## 9. Java 17 tự chứa: rule → executor → policy → kiểm oracle

Ví dụ sau được viết như **một file nguồn duy nhất** tên `SeparatedDqPipelineDemo.java`, chỉ dùng thư viện Java 17 chuẩn. Nó không có network, database hay file I/O; tất cả side effects chỉ là in summary. Dùng để kiểm chức năng tách lớp và số học, **không phải** một service production đã triển khai. Đầu vào là các synthetic `Order` với 12 transport deliveries/11 logical events; một expected manifest độc lập khai báo 12 orders.

### 9.1. Toàn bộ chương trình

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SeparatedDqPipelineDemo {

    enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    enum ExecState {
        SUCCEEDED, RETRYABLE_FAILURE, PERMANENT_FAILURE
    }

    enum Action {
        ACCEPT,
        ACCEPT_WITH_ALERT,
        QUARANTINE,
        HOLD_FOR_EVIDENCE,
        RETRY_EVALUATION,
        REJECT_PUBLICATION
    }

    record Order(
        String tenantId,
        String sourceSystem,
        String batchId,
        String orderId,
        long sourceRevision,
        String customerId,
        String status,
        BigDecimal amountVnd,
        Instant eventAt,
        Instant firstIngestedAt,
        String payloadFingerprint
    ) {
        Order {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(sourceSystem);
            Objects.requireNonNull(batchId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(payloadFingerprint);
            if (sourceRevision < 1) {
                throw new IllegalArgumentException(
                    "Invalid source revision"
                );
            }
        }

        String logicalKey() {
            return tenantId+"|"+sourceSystem+"|"
                +batchId+"|"+orderId;
        }
    }

    record Delivery(
        String deliveryId,
        Order order
    ) {}

    record Context(
        String sourceSnapshotId,
        String ruleSetVersion,
        String policyVersion
    ) {}

    record Result(
        Outcome outcome,
        String reasonCode,
        String evidenceRef
    ) {
        Result {
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(reasonCode);
            Objects.requireNonNull(evidenceRef);
        }
    }

    interface QualityRule {
        String id();
        String version();
        Result evaluate(Order order,Context context);
    }

    static Result result(
        Outcome outcome,String reason,
        Context context,Order order
    ) {
        // Demonstration locator, NOT cryptographic evidence.
        String ref=context.sourceSnapshotId()
            +"|"+order.logicalKey()
            +"|rev"+order.sourceRevision();
        return new Result(outcome,reason,ref);
    }

    static boolean missingCustomer(String value) {
        if (value == null) return true;
        // Only ASCII space is considered blank in this
        // fixture, matching default SQL BTRIM behavior.
        for (int i=0; i<value.length(); i++) {
            if (value.charAt(i) != ' ') return false;
        }
        return true;
    }

    static final Set<String> VALID_STATUSES =
        Set.of("PAID","PENDING","CANCELLED","REFUNDED");

    static final class CustomerRule implements QualityRule {
        public String id() { return "CUSTOMER_REQUIRED"; }
        public String version() { return "1"; }
        public Result evaluate(Order o,Context c) {
            boolean missing=missingCustomer(o.customerId());
            return result(
                missing ? Outcome.FAIL : Outcome.PASS,
                missing ? "CUSTOMER_NULL_OR_BLANK"
                        : "CUSTOMER_PRESENT",
                c,o
            );
        }
    }

    static final class StatusRule implements QualityRule {
        public String id() { return "STATUS_DOMAIN"; }
        public String version() { return "1"; }
        public Result evaluate(Order o,Context c) {
            // Avoid Set.of(...).contains(null).
            boolean valid=o.status()!=null
                && VALID_STATUSES.contains(o.status());
            return result(
                valid ? Outcome.PASS : Outcome.FAIL,
                valid ? "STATUS_ALLOWED" : "STATUS_UNKNOWN",
                c,o
            );
        }
    }

    static final class PaidAmountRule implements QualityRule {
        public String id() {
            return "PAID_AMOUNT_POSITIVE";
        }
        public String version() { return "1"; }
        public Result evaluate(Order o,Context c) {
            String status=o.status();
            if (status==null
                || !VALID_STATUSES.contains(status)) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "STATUS_UNKNOWN_FOR_PAID_RULE",c,o
                );
            }
            if (!"PAID".equals(status)) {
                return result(
                    Outcome.NOT_APPLICABLE,
                    "VERIFIED_NON_PAID_STATUS",c,o
                );
            }
            boolean positive=o.amountVnd()!=null
                && o.amountVnd().signum()>0;
            return result(
                positive ? Outcome.PASS : Outcome.FAIL,
                positive ? "PAID_AMOUNT_POSITIVE"
                         : "PAID_AMOUNT_NON_POSITIVE",
                c,o
            );
        }
    }

    static final class TimelinessRule implements QualityRule {
        public String id() {
            return "ARRIVAL_WITHIN_15M";
        }
        public String version() { return "1"; }
        public Result evaluate(Order o,Context c) {
            if (o.eventAt()==null
                || o.firstIngestedAt()==null) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "TIMESTAMP_MISSING",c,o
                );
            }
            Duration lag=Duration.between(
                o.eventAt(),o.firstIngestedAt()
            );
            if (lag.isNegative()) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "CLOCK_INTEGRITY_UNKNOWN",c,o
                );
            }
            boolean onTime=lag.compareTo(
                Duration.ofMinutes(15)
            )<=0;
            return result(
                onTime ? Outcome.PASS : Outcome.FAIL,
                onTime ? "ON_TIME"
                       : "ARRIVAL_LAG_ABOVE_15M",
                c,o
            );
        }
    }

    static final class RetryableRuleException
        extends RuntimeException {
        RetryableRuleException(String safeCode) {
            super(safeCode);
        }
    }

    record Receipt(
        String evaluationKey,
        String logicalKey,
        String ruleId,
        String ruleVersion,
        ExecState state,
        Result decision,
        String safeErrorCode
    ) {
        Receipt {
            Objects.requireNonNull(evaluationKey);
            Objects.requireNonNull(logicalKey);
            Objects.requireNonNull(ruleId);
            Objects.requireNonNull(state);
            if (state==ExecState.SUCCEEDED
                && decision==null) {
                throw new IllegalArgumentException(
                    "Succeeded without rule result"
                );
            }
            if (state!=ExecState.SUCCEEDED
                && decision!=null) {
                throw new IllegalArgumentException(
                    "Execution failure cannot claim DQ result"
                );
            }
        }
    }

    static final class Runner {
        List<Receipt> execute(
            Order order,List<QualityRule> rules,
            Context context
        ) {
            List<Receipt> receipts=new ArrayList<>();
            for (QualityRule rule : rules) {
                String key=context.sourceSnapshotId()
                    +"|"+order.logicalKey()
                    +"|rev"+order.sourceRevision()
                    +"|"+rule.id()+"@"+rule.version();
                try {
                    Result decision=Objects.requireNonNull(
                        rule.evaluate(order,context)
                    );
                    receipts.add(new Receipt(
                        key,order.logicalKey(),
                        rule.id(),rule.version(),
                        ExecState.SUCCEEDED,
                        decision,null
                    ));
                } catch (RetryableRuleException error) {
                    receipts.add(new Receipt(
                        key,order.logicalKey(),
                        rule.id(),rule.version(),
                        ExecState.RETRYABLE_FAILURE,
                        null,"DEPENDENCY_TEMPORARY"
                    ));
                } catch (RuntimeException error) {
                    // Sanitized classification; never return
                    // a data-quality FAIL from this catch.
                    receipts.add(new Receipt(
                        key,order.logicalKey(),
                        rule.id(),rule.version(),
                        ExecState.PERMANENT_FAILURE,
                        null,"RULE_EXECUTION_ERROR"
                    ));
                }
            }
            return List.copyOf(receipts);
        }
    }

    record PolicyDecision(
        Action action,
        String reason,
        List<String> triggeringRules
    ) {
        PolicyDecision {
            triggeringRules=List.copyOf(triggeringRules);
        }
    }

    static final class PolicyEngine {
        private final Set<String> hardRules=Set.of(
            "CUSTOMER_REQUIRED",
            "STATUS_DOMAIN",
            "PAID_AMOUNT_POSITIVE"
        );
        private final Set<String> softRules=Set.of(
            "ARRIVAL_WITHIN_15M"
        );
        private final Set<String> mandatoryRules=Set.of(
            "CUSTOMER_REQUIRED",
            "STATUS_DOMAIN",
            "PAID_AMOUNT_POSITIVE",
            "ARRIVAL_WITHIN_15M"
        );

        PolicyDecision decide(List<Receipt> receipts) {
            Map<String,Receipt> byRule=new HashMap<>();
            for (Receipt r : receipts) {
                // Conflicting duplicate receipts are not
                // silently chosen or overwritten.
                if (byRule.putIfAbsent(r.ruleId(),r)!=null) {
                    return new PolicyDecision(
                        Action.HOLD_FOR_EVIDENCE,
                        "DUPLICATE_RULE_RECEIPT",
                        List.of(r.ruleId())
                    );
                }
            }
            if (!byRule.keySet().equals(mandatoryRules)) {
                return new PolicyDecision(
                    Action.RETRY_EVALUATION,
                    "MISSING_OR_UNKNOWN_RULE_RECEIPT",
                    List.of()
                );
            }
            for (Receipt r : receipts) {
                if (r.state()!=ExecState.SUCCEEDED
                    || r.decision()==null) {
                    return new PolicyDecision(
                        Action.RETRY_EVALUATION,
                        "EVALUATION_NOT_COMPLETE",
                        List.of(r.ruleId())
                    );
                }
            }

            List<String> hardFailures=new ArrayList<>();
            List<String> hardUnknowns=new ArrayList<>();
            List<String> softIssues=new ArrayList<>();

            for (Receipt r : receipts) {
                Outcome outcome=r.decision().outcome();
                if (hardRules.contains(r.ruleId())) {
                    if (outcome==Outcome.FAIL) {
                        hardFailures.add(r.ruleId());
                    } else if (
                        outcome==Outcome.INSUFFICIENT_DATA
                    ) {
                        hardUnknowns.add(r.ruleId());
                    }
                } else if (softRules.contains(r.ruleId())) {
                    if (outcome==Outcome.FAIL
                        || outcome==Outcome.INSUFFICIENT_DATA) {
                        softIssues.add(r.ruleId());
                    }
                }
            }

            if (!hardFailures.isEmpty()) {
                return new PolicyDecision(
                    Action.QUARANTINE,
                    "HARD_RULE_FAIL",hardFailures
                );
            }
            if (!hardUnknowns.isEmpty()) {
                return new PolicyDecision(
                    Action.HOLD_FOR_EVIDENCE,
                    "HARD_RULE_UNKNOWN",hardUnknowns
                );
            }
            if (!softIssues.isEmpty()) {
                return new PolicyDecision(
                    Action.ACCEPT_WITH_ALERT,
                    "SOFT_RULE_ISSUE",softIssues
                );
            }
            return new PolicyDecision(
                Action.ACCEPT,"RULE_GATES_CLEAR",List.of()
            );
        }
    }

    record CanonicalView(
        List<Order> canonicalOrders,
        int rawDeliveries,
        int replayDeliveries
    ) {}

    static CanonicalView canonicalize(
        List<Delivery> raw
    ) {
        Map<String,Order> current=new LinkedHashMap<>();
        int replays=0;
        Set<String> deliveryIds=new HashSet<>();
        for (Delivery d : raw) {
            if (!deliveryIds.add(d.deliveryId())) {
                throw new IllegalArgumentException(
                    "Duplicate transport delivery ID"
                );
            }
            Order o=d.order();
            Order existing=current.putIfAbsent(
                o.logicalKey(),o
            );
            if (existing!=null) {
                if (!existing.equals(o)) {
                    // Source correction or conflicting
                    // same-revision delivery needs a
                    // separate authoritative protocol.
                    throw new IllegalArgumentException(
                        "SOURCE_VERSION_OR_PAYLOAD_CONFLICT"
                    );
                }
                replays++;
            }
        }
        return new CanonicalView(
            List.copyOf(current.values()),
            raw.size(),replays
        );
    }

    static Order order(
        int n,String customerId,
        String status,long amount,int lagMinutes
    ) {
        String id=String.format("O%02d",n);
        Instant occurredAt=OffsetDateTime.parse(
            "2026-12-10T08:00:00+07:00"
        ).toInstant().plus(
            Duration.ofMinutes(n)
        );
        return new Order(
            "T1","POS_A","B-2026-12-10",
            id,1L,customerId,status,
            BigDecimal.valueOf(amount),
            occurredAt,
            occurredAt.plus(
                Duration.ofMinutes(lagMinutes)
            ),
            "fixture-payload-"+id
        );
    }

    static List<Delivery> fixtureDeliveries() {
        List<Order> orders=List.of(
            order(1,"C01","PAID",100,2),
            order(2,"C02","PAID",200,3),
            order(3,"  ","PAID",150,3),
            order(4,"C04","PAID",80,2),
            order(5,"C05","PAID",-20,3),
            order(6,"C06","REFUNDED",-30,2),
            order(7,"C07","CANCELLED",70,2),
            order(8,"C08","PENDING",90,4),
            order(9,"C09","PAID",50,21),
            order(10,null,"PENDING",60,35),
            order(11,"C11","UNKNOWN_CODE",120,3)
        );
        List<Delivery> raw=new ArrayList<>();
        Order o04=null;
        for (Order o : orders) {
            raw.add(new Delivery(
                "D-"+o.orderId(),o
            ));
            if (o.orderId().equals("O04")) {
                o04=o;
            }
        }
        raw.add(new Delivery("REPLAY-O04",o04));
        return List.copyOf(raw);
    }

    static Set<String> expectedLogicalKeys() {
        Set<String> expected=new LinkedHashSet<>();
        for (int i=1; i<=12; i++) {
            String id=String.format("O%02d",i);
            expected.add(
                "T1|POS_A|B-2026-12-10|"+id
            );
        }
        return Set.copyOf(expected);
    }

    static void require(
        boolean ok,String reason
    ) {
        if (!ok) throw new AssertionError(reason);
    }

    static int countOutcome(
        List<Receipt> all,Outcome outcome
    ) {
        int count=0;
        for (Receipt r : all) {
            if (r.state()==ExecState.SUCCEEDED
                && r.decision().outcome()==outcome) {
                count++;
            }
        }
        return count;
    }

    static int countRuleOutcome(
        List<Receipt> all,
        String id,Outcome outcome
    ) {
        int count=0;
        for (Receipt r : all) {
            if (r.ruleId().equals(id)
                && r.state()==ExecState.SUCCEEDED
                && r.decision().outcome()==outcome) {
                count++;
            }
        }
        return count;
    }

    public static void main(String[] args) {
        Set<String> expected=expectedLogicalKeys();
        CanonicalView input=canonicalize(
            fixtureDeliveries()
        );
        Set<String> arrived=new HashSet<>();
        BigDecimal logicalAmount=BigDecimal.ZERO;
        BigDecimal paidAmount=BigDecimal.ZERO;
        for (Order o : input.canonicalOrders()) {
            arrived.add(o.logicalKey());
            logicalAmount=logicalAmount.add(o.amountVnd());
            if ("PAID".equals(o.status())) {
                paidAmount=paidAmount.add(o.amountVnd());
            }
        }

        Set<String> missing=new HashSet<>(expected);
        missing.removeAll(arrived);
        Set<String> unexpected=new HashSet<>(arrived);
        unexpected.removeAll(expected);

        require(expected.size()==12,"expected=12");
        require(arrived.size()==11,"arrived=11");
        require(input.rawDeliveries()==12,"raw=12");
        require(input.replayDeliveries()==1,"replay=1");
        require(missing.size()==1
            && missing.iterator().next().endsWith("|O12"),
            "missing source O12");
        require(unexpected.isEmpty(),"unexpected source keys");
        require(logicalAmount.compareTo(
            BigDecimal.valueOf(870)
        )==0,"logical amount 870");
        require(paidAmount.compareTo(
            BigDecimal.valueOf(560)
        )==0,"PAID amount 560");

        List<QualityRule> rules=List.of(
            new CustomerRule(),
            new StatusRule(),
            new PaidAmountRule(),
            new TimelinessRule()
        );
        Context context=new Context(
            "CANONICAL-S1",
            "rules-v1",
            "dq-order-policy-v1"
        );
        Runner runner=new Runner();
        PolicyEngine policy=new PolicyEngine();
        Map<Action,Integer> actions=new EnumMap<>(
            Action.class
        );
        List<Receipt> allReceipts=new ArrayList<>();
        Set<String> distinctBadOrders=new HashSet<>();

        for (Order o : input.canonicalOrders()) {
            List<Receipt> receipts=runner.execute(
                o,rules,context
            );
            require(receipts.size()==4,
                "four results per observed order");
            allReceipts.addAll(receipts);

            for (Receipt r : receipts) {
                if (r.state()==ExecState.SUCCEEDED
                    && r.decision().outcome()==Outcome.FAIL) {
                    distinctBadOrders.add(o.logicalKey());
                }
            }
            PolicyDecision decision=policy.decide(
                receipts
            );
            actions.merge(
                decision.action(),1,Integer::sum
            );
        }

        require(allReceipts.size()==44,"44 rule results");
        require(countOutcome(allReceipts,Outcome.PASS)==33,
            "33 P");
        require(countOutcome(allReceipts,Outcome.FAIL)==6,
            "6 F");
        require(countOutcome(
            allReceipts,Outcome.INSUFFICIENT_DATA
        )==1,"1 U");
        require(countOutcome(
            allReceipts,Outcome.NOT_APPLICABLE
        )==4,"4 NA");
        require(distinctBadOrders.size()==5,
            "5 distinct bad logical orders");

        String amountRule="PAID_AMOUNT_POSITIVE";
        require(countRuleOutcome(
            allReceipts,amountRule,Outcome.PASS
        )==5,"paid P");
        require(countRuleOutcome(
            allReceipts,amountRule,Outcome.FAIL
        )==1,"paid F");
        require(countRuleOutcome(
            allReceipts,amountRule,Outcome.NOT_APPLICABLE
        )==4,"paid NA");
        require(countRuleOutcome(
            allReceipts,amountRule,Outcome.INSUFFICIENT_DATA
        )==1,"paid U");

        require(actions.getOrDefault(
            Action.QUARANTINE,0
        )==4,"4 quarantined");
        require(actions.getOrDefault(
            Action.ACCEPT_WITH_ALERT,0
        )==1,"1 accepted-with-alert");
        require(actions.getOrDefault(
            Action.ACCEPT,0
        )==6,"6 accepted");
        require(actions.values().stream()
            .mapToInt(Integer::intValue).sum()==11,
            "all 11 records accounted");

        // Simulate one missing result:
        // policy does not fabricate a data FAIL/PASS.
        Order testOrder=input.canonicalOrders().get(0);
        List<Receipt> incomplete=new ArrayList<>(
            runner.execute(testOrder,rules,context)
        );
        incomplete.remove(0);
        require(
            policy.decide(incomplete).action()
                ==Action.RETRY_EVALUATION,
            "missing receipt -> retry/hold"
        );

        Action batchPublication=missing.isEmpty()
            ? Action.ACCEPT
            : Action.REJECT_PUBLICATION;
        require(
            batchPublication==Action.REJECT_PUBLICATION,
            "verified source M1 missing O12"
        );

        System.out.println(
            "expected=12, arrived=11, raw=12, "
            +"missing=1, replays=1"
        );
        System.out.println(
            "rule=P33/F6/U1/N4, badOrders=5"
        );
        System.out.println(
            "actions: ACCEPT=6, ALERT=1, QUARANTINE=4"
        );
        System.out.println(
            "batch: REJECT_PUBLICATION, source missing O12"
        );
    }
}
```

### 9.2. Kết quả kỳ vọng

```text
expected=12, arrived=11, raw=12, missing=1, replays=1
rule=P33/F6/U1/N4, badOrders=5
actions: ACCEPT=6, ALERT=1, QUARANTINE=4
batch: REJECT_PUBLICATION, source missing O12
```

**Đây là output kỳ vọng theo assertions, không phải nhật ký chạy Java đã được thực thi trong quá trình soạn bài.** Chạy bằng JDK 17 trong môi trường học nếu muốn tự kiểm, ví dụ `javac SeparatedDqPipelineDemo.java` rồi `java SeparatedDqPipelineDemo`; không dùng Java loop này như bằng chứng workload production hay service throughput.

## 10. Phân tích chương trình: những ranh giới đã giữ và những gì còn thiếu

### 10.1. Các tính chất đúng của chương trình

- Bốn rule nhận `Order + Context` và chỉ trả `Result`; không gửi alert, ghi database hay tự quarantine.
- `Runner` chịu trách nhiệm dựng `evaluationKey`, gọi rule, phân loại exception thành execution status; không biến runtime failure thành data FAIL.
- `PolicyEngine` không kiểm lại `amountVnd.signum()`; chỉ đọc rule receipts và catalog severity.
- `canonicalize` giữ một logical event cho O04, không cộng transport retry thành order thứ mười hai.
- Expected manifest **được tạo độc lập** từ source receipts; O12 được nhận ra dù không có event row.
- Các assertions kiểm **44 expected decisions** và đồng thời tách **5 bad orders vs 6 failures**.
- Batch gate và record action được đánh giá riêng: O12 missing làm batch reject, không biến 11 row-level decisions thành false.
- Rule money check dùng `BigDecimal`; không dùng `double` cho financial amount.

### 10.2. Ranh giới của demo chưa thể gọi production-ready

| Thiếu trong demo | Vì sao production cần |
| --- | --- |
| Không có persistent expected-instance ledger. | Crash sau lập kế hoạch trước khi ghi receipt sẽ mất mẫu số nếu chỉ dựa list memory. |
| Không có stable source/manifest signature verification. | `Set<String> expected` trong code là giả định, không phải chứng cứ publisher. |
| Không có per-attempt retry deadline/backoff/circuit breaker. | `RETRYABLE_FAILURE` trong receipt chỉ phân loại, chưa tự thực hiện retry. |
| Không có verified reference truth/as-of. | Chưa thể kết luận referential accuracy/financial accuracy. |
| Không kiểm rule/set/reference versions trong `PolicyEngine`. | Có thể trộn kết quả stale nếu storage đưa nhầm receipts. |
| Không kiểm evaluationKey từ trusted persisted store. | Demo có thể chỉ ra kết quả trên same input nhưng không chống mọi replay/race transaction. |
| Không có idempotent decision/outbox/consumer ACK. | Không đạt exactly-once **effect** trong hệ phân tán. |
| Không xử lý source revision n+1. | Code cố ý từ chối source correction; production cần compare-and-swap/retractions. |
| Không có secure evidence store/PII redaction. | String demo không phải signed trace/evidence bảo mật. |
| Hard/soft mapping hardcode. | Production cần versioned policy catalog, approvals và change control. |
| Không có source SLA/currency/unit/dimension lineage. | Chưa đủ để tính quality score hoặc acceptance gate toàn data product. |
| Không kiểm source event-first ingest clock integrity ngoài rule. | Timeliness U phải được tính trong stage data+measurement health theo policy. |

**Không thêm “try/catch mọi thứ rồi continue” để che những thiếu sót này.** Thay bằng interfaces/versioned stores/reconciliation và tests đúng failure mode.

### 10.3. Kiểm riêng trạng thái retryable và permanent

Một test có thể inject hai rule implementations:

```java
// Snippet inside SeparatedDqPipelineDemo (conceptual).
// A dependency adapter may raise a typed retryable exception:
QualityRule temporarilyUnavailable = new QualityRule() {
    public String id() { return "CUSTOMER_EXISTS"; }
    public String version() { return "1"; }
    public Result evaluate(Order o,Context c) {
        throw new RetryableRuleException(
            "REFERENCE_TIMEOUT"
        );
    }
};

QualityRule buggyRule = new QualityRule() {
    public String id() { return "BROKEN_RULE"; }
    public String version() { return "1"; }
    public Result evaluate(Order o,Context c) {
        throw new IllegalStateException(
            "Unexpected rule state"
        );
    }
};
```

Expected:

```text
CUSTOMER_EXISTS:
  execution_state = RETRYABLE_FAILURE
  rule_result = null

BROKEN_RULE:
  execution_state = PERMANENT_FAILURE
  rule_result = null
```

Không ghi `FAIL/REFERENCE_NOT_FOUND` cho timeout, và không retry vĩnh viễn một bug code. Nếu rule engine gặp `Error` nặng như out-of-memory, executor không nên coi đây là permanent row defect để tiếp tục như không có gì; process supervisor/resource monitoring phải có fault boundary riêng.

### 10.4. Retry policy: lỗi transient có thể ngừng retry khi hết deadline

Thay vì retry vô hạn:

```text
attempt 1: dependency unavailable
  -> RETRYABLE_FAILURE
  -> backoff with jitter

attempt 2: dependency unavailable
  -> RETRYABLE_FAILURE
  -> backoff with jitter

attempt 3: deadline exceeded
  -> execution state remains unresolved
  -> HOLD mandatory metric + escalate dependency owner
  -> do not invent PASS/FAIL
```

Số lần attempt là chính sách minh họa; real budget phụ thuộc source/reference SLA, retry storm risk, task concurrency, business deadline và các idempotency safeguards. Nếu timeout sau commit trước ACK, cần read-after-write/reconcile, không tạo hai accepted effects.

### 10.5. Phân biệt error *ở nguồn dữ liệu* và error *khi đo*

“Payload JSON malformed” là một tính chất của **nguồn dữ liệu** hoặc contract ingestion. Nếu parser đủ bằng chứng và rule `SCHEMA_VALIDITY` đánh giá thành công, đó có thể là **FAIL** của dữ liệu. Nhưng nếu parser process crash do out-of-memory, ta **không biết** payload có sai hay không; là lỗi thực thi. Một loại exception `JsonProcessingException` có thể do source invalid, hoặc schema/version config không đồng bộ; policy phân loại phải dựa stage/provenance và evidence, không chỉ tên class exception.

### 10.6. Một source key hai source revisions

Nếu O05 được sửa amount từ -20 thành +20 ở source revision 2:

```text
rev1 authoritative at earlier as-of:
  PAID_AMOUNT_POSITIVE -> FAIL
  observed canonical amount sum = 870 VND

rev2 authoritative at later as-of:
  PAID_AMOUNT_POSITIVE -> PASS
  observed current amount sum = 910 VND
  paid amount sum = 600 VND
  distinct logical orders still = 11

re-evaluation must carry:
  source_snapshot/version + rule_version
  old/new metric revision
  correction reason and approved evidence
  downstream effects/retraction protocol
```

Nếu executor coi rev2 như một order thứ mười hai, canonical counts và metrics sẽ bị nhân. Nếu policy tự chuyển FAIL→PASS mà không re-evaluate nguồn, sẽ mất provenance. Bản lưu trữ có thể append audit revisions nhưng **current logical view** phải đảm bảo một authoritative version mỗi event/as-of.

## 11. SQL đối chiếu độc lập: source expected, canonical và rule outcomes

SQL có vai trò **oracle/reconciliation và lưu kết quả**, không thay thế toàn bộ Java executor. Dưới đây là một schema PostgreSQL riêng cho bài với prefix `dq_java`, có thể nạp để kiểm cùng fixture. Các statements được thiết kế cho môi trường thử **trống và được cấp quyền**, không chạy tùy tiện trên production.

### 11.1. Dựng verified source manifests và nguồn canonical

```sql
CREATE SCHEMA IF NOT EXISTS dq_java;

CREATE TABLE dq_java.source_manifest (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    sealed boolean NOT NULL,
    verified boolean NOT NULL,
    cutoff_at timestamptz NOT NULL,
    expected_count integer NOT NULL
        CHECK (expected_count>=0),
    PRIMARY KEY (
        tenant_id,source_system,batch_id,manifest_id
    )
);

CREATE TABLE dq_java.expected_source_keys (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        manifest_id,order_id
    ),
    FOREIGN KEY (
        tenant_id,source_system,batch_id,manifest_id
    ) REFERENCES dq_java.source_manifest (
        tenant_id,source_system,batch_id,manifest_id
    )
);

CREATE TABLE dq_java.canonical_orders (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision>=1),
    customer_id text,
    status text,
    amount_vnd numeric(18,0),
    event_at timestamptz NOT NULL,
    first_ingested_at timestamptz NOT NULL,
    source_payload_ref text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        source_snapshot_id,order_id
    )
);

INSERT INTO dq_java.source_manifest (
    tenant_id,source_system,batch_id,manifest_id,
    sealed,verified,cutoff_at,expected_count
) VALUES (
    'T1','POS_A','B-2026-12-10','M1',
    true,true,'2026-12-10 12:00:00+07',12
);

INSERT INTO dq_java.expected_source_keys (
    tenant_id,source_system,batch_id,
    manifest_id,order_id
)
SELECT
    'T1','POS_A','B-2026-12-10','M1',
    'O' || LPAD(n::text,2,'0')
FROM generate_series(1,12) AS g(n);
```

**Verified/sealed trong fixture là giả định chủ đích**, không phải `INSERT true` tự tạo ra một chữ ký nguồn đáng tin. Production phải có evidence signer/manifest source, schema/version, expected partition completeness và trusted deadline. `source_payload_ref` chỉ là locator cho từng source record; không đưa raw PII vào metrics.

### 11.2. Nạp 11 canonical orders theo fixture

```sql
WITH records (
    n,customer_id,status,amount_vnd,lag_minutes
) AS (
    VALUES
      (1,'C01'::text,'PAID'::text,100::numeric,2),
      (2,'C02','PAID',200,3),
      (3,'  ','PAID',150,3),
      (4,'C04','PAID',80,2),
      (5,'C05','PAID',-20,3),
      (6,'C06','REFUNDED',-30,2),
      (7,'C07','CANCELLED',70,2),
      (8,'C08','PENDING',90,4),
      (9,'C09','PAID',50,21),
      (10,NULL::text,'PENDING',60,35),
      (11,'C11','UNKNOWN_CODE',120,3)
)
INSERT INTO dq_java.canonical_orders (
    tenant_id,source_system,batch_id,
    source_snapshot_id,order_id,source_revision,
    customer_id,status,amount_vnd,
    event_at,first_ingested_at,source_payload_ref
)
SELECT
    'T1','POS_A','B-2026-12-10',
    'CANONICAL-S1','O' || LPAD(n::text,2,'0'),
    1,customer_id,status,amount_vnd,
    '2026-12-10 08:00:00+07'::timestamptz
      + n*INTERVAL '1 minute',
    '2026-12-10 08:00:00+07'::timestamptz
      + (n+lag_minutes)*INTERVAL '1 minute',
    'synthetic-payload-' || LPAD(n::text,2,'0')
FROM records;
```

Raw transport ledger không được tạo trong lược đồ này: nó được mô phỏng đầy đủ bằng `Delivery` của Java và được lưu riêng trong hệ production. Vì vậy PostgreSQL canonical fixture có **11 rows**, không có raw replay O04 và không tự xác minh raw deliveries=12. Không diễn giải canonical-only SQL như thể đã đối soát transport retry/audit.

### 11.3. Đối soát source expected hai chiều

```sql
WITH expected AS (
    SELECT e.*
    FROM dq_java.expected_source_keys AS e
    JOIN dq_java.source_manifest AS m
      ON m.tenant_id=e.tenant_id
     AND m.source_system=e.source_system
     AND m.batch_id=e.batch_id
     AND m.manifest_id=e.manifest_id
    WHERE e.tenant_id='T1'
      AND e.source_system='POS_A'
      AND e.batch_id='B-2026-12-10'
      AND m.sealed AND m.verified
),
missing AS (
    SELECT e.order_id
    FROM expected AS e
    LEFT JOIN dq_java.canonical_orders AS c
      ON c.tenant_id=e.tenant_id
     AND c.source_system=e.source_system
     AND c.batch_id=e.batch_id
     AND c.source_snapshot_id='CANONICAL-S1'
     AND c.order_id=e.order_id
    WHERE c.order_id IS NULL
),
unexpected AS (
    SELECT c.order_id
    FROM dq_java.canonical_orders AS c
    WHERE c.tenant_id='T1'
      AND c.source_system='POS_A'
      AND c.batch_id='B-2026-12-10'
      AND c.source_snapshot_id='CANONICAL-S1'
      AND NOT EXISTS (
          SELECT 1
          FROM expected AS e
          WHERE e.tenant_id=c.tenant_id
            AND e.source_system=c.source_system
            AND e.batch_id=c.batch_id
            AND e.order_id=c.order_id
      )
)
SELECT
    (SELECT COUNT(*) FROM expected)
        AS expected_logical,
    (SELECT COUNT(*) FROM dq_java.canonical_orders
     WHERE tenant_id='T1'
       AND source_system='POS_A'
       AND batch_id='B-2026-12-10'
       AND source_snapshot_id='CANONICAL-S1')
        AS arrived_logical,
    (SELECT COUNT(*) FROM missing) AS missing,
    (SELECT COUNT(*) FROM unexpected) AS unexpected,
    (SELECT STRING_AGG(order_id,',' ORDER BY order_id)
     FROM missing) AS missing_keys;
```

Kết quả `expected=12,arrived=11,missing=1,unexpected=0,missing_keys='O12'`. Phải kiểm **key set equality** hai chiều, không chỉ `expected_count=arrived_count`; một unexpected event có thể bù một missing event mà count vẫn bằng nhau.

### 11.4. SQL tái tính rule outcomes để đối chiếu logic Java

```sql
WITH scoped AS (
    SELECT *
    FROM dq_java.canonical_orders
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
      AND source_snapshot_id='CANONICAL-S1'
),
flags AS (
    SELECT
        c.order_id,
        CASE
          WHEN customer_id IS NULL
            OR BTRIM(customer_id)=''
            THEN 'FAIL' ELSE 'PASS'
        END AS customer_outcome,
        CASE
          WHEN status IS NULL
            OR status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            ) THEN 'FAIL'
          ELSE 'PASS'
        END AS status_outcome,
        CASE
          WHEN status IS NULL
            OR status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            ) THEN 'INSUFFICIENT_DATA'
          WHEN status<>'PAID'
            THEN 'NOT_APPLICABLE'
          WHEN amount_vnd>0
            THEN 'PASS'
          ELSE 'FAIL'
        END AS amount_outcome,
        CASE
          WHEN first_ingested_at<event_at
            THEN 'INSUFFICIENT_DATA'
          WHEN first_ingested_at>
               event_at+INTERVAL '15 minutes'
            THEN 'FAIL'
          ELSE 'PASS'
        END AS timeliness_outcome,
        amount_vnd,status
    FROM scoped AS c
),
unpivot AS (
    SELECT
        f.order_id,v.rule_id,v.outcome
    FROM flags AS f
    CROSS JOIN LATERAL (
        VALUES
          ('CUSTOMER_REQUIRED',customer_outcome),
          ('STATUS_DOMAIN',status_outcome),
          ('PAID_AMOUNT_POSITIVE',amount_outcome),
          ('ARRIVAL_WITHIN_15M',timeliness_outcome)
    ) AS v(rule_id,outcome)
)
SELECT
    rule_id,
    COUNT(*) AS trusted_decisions_simulated,
    COUNT(*) FILTER (
        WHERE outcome='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE outcome='FAIL'
    ) AS failed,
    COUNT(*) FILTER (
        WHERE outcome='INSUFFICIENT_DATA'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    ) AS not_applicable
FROM unpivot
GROUP BY rule_id
ORDER BY rule_id;
```

Kỳ vọng từng rule giống **oracle tại `4.3`**. Đây là truy vấn **tự tính rule flags trong SQL** nhằm so semantics với Java, **không chứng minh executor thực tế đã chạy và persist trusted results**. Tên cột `trusted_decisions_simulated` nhấn mạnh cách diễn đạt; nếu dùng làm actual production result count sẽ sai. Phần tiếp theo tách **expected check inventory** và **persisted execution receipts** để thấy lỗ hổng này.

## 12. PostgreSQL: expected rule instances, attempts và trusted result ledger

### 12.1. Versioned catalog là nguồn expected rules

```sql
CREATE TABLE dq_java.rule_catalog (
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    severity text NOT NULL
        CHECK (severity IN ('HARD','SOFT')),
    mandatory boolean NOT NULL,
    PRIMARY KEY (
        rule_set_version,rule_id,rule_version
    )
);

INSERT INTO dq_java.rule_catalog (
    rule_set_version,rule_id,rule_version,
    dimension,severity,mandatory
) VALUES
('rules-v1','CUSTOMER_REQUIRED','1',
 'COMPLETENESS','HARD',true),
('rules-v1','STATUS_DOMAIN','1',
 'VALIDITY','HARD',true),
('rules-v1','PAID_AMOUNT_POSITIVE','1',
 'VALIDITY','HARD',true),
('rules-v1','ARRIVAL_WITHIN_15M','1',
 'TIMELINESS','SOFT',true);
```

`mandatory=true` cho rule SOFT chỉ nói **phép đo phải được thu đầy đủ**; không có nghĩa một record trễ sẽ bị reject. Phân biệt **mandatory measurement coverage** với **hard data quality gate**.

### 12.2. Expected evaluation inventory từ source snapshot + catalog

```sql
CREATE TABLE dq_java.expected_checks (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    PRIMARY KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,rule_version
    )
);

INSERT INTO dq_java.expected_checks (
    run_id,tenant_id,source_system,batch_id,
    source_snapshot_id,order_id,source_revision,
    rule_set_version,rule_id,rule_version
)
SELECT
    'DQ-RUN-1',
    c.tenant_id,c.source_system,c.batch_id,
    c.source_snapshot_id,c.order_id,c.source_revision,
    r.rule_set_version,r.rule_id,r.rule_version
FROM dq_java.canonical_orders AS c
CROSS JOIN dq_java.rule_catalog AS r
WHERE c.tenant_id='T1'
  AND c.source_system='POS_A'
  AND c.batch_id='B-2026-12-10'
  AND c.source_snapshot_id='CANONICAL-S1'
  AND r.rule_set_version='rules-v1'
  AND r.mandatory;
```

Expected checks = `11 arrived canonical orders×4 rules=44`. **O12 missing source không nằm trong 44 expected row checks**, vì chưa có canonical row để kiểm predicates; đó là **source manifest coverage FAIL** riêng. Nếu sản phẩm yêu cầu inventory cho mỗi **expected source key×rule**, có thể lập kế hoạch 48 potential checks, nhưng phải phân biệt **4 blocked-by-source-missing** với 44 evaluable checks, tránh gọi bốn lần data FAIL giả.

### 12.3. Attempt ledger chỉ ghi tình trạng chạy

```sql
CREATE TABLE dq_java.execution_attempts (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    attempt_id text NOT NULL,
    execution_state text NOT NULL CHECK (
        execution_state IN (
            'SUCCEEDED','RETRYABLE_FAILURE',
            'PERMANENT_FAILURE'
        )
    ),
    safe_error_code text,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    PRIMARY KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,
        rule_version,attempt_id
    )
);
```

Retry tạo thêm **attempt** nhưng không tạo thêm **authoritative trusted decision**. Nếu thực thi thất bại, đây là evidence về measurement health; không tự ghi data FAIL trong result ledger.

### 12.4. Trusted decision ledger được khóa theo logical check

```sql
CREATE TABLE dq_java.trusted_rule_results (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL',
            'INSUFFICIENT_DATA','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    producer_attempt_id text NOT NULL,
    committed_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,rule_version
    ),
    FOREIGN KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,rule_version
    ) REFERENCES dq_java.expected_checks (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,rule_version
    )
);
```

`source_snapshot_id` và `rule_set_version` nằm ở result row để kiểm **khớp expected**, nhưng trong lược đồ đơn giản chúng chưa thuộc khóa ngoại, nên cần reconciliation/triggers/transaction assertions ở application. Trong production nên ràng buộc source/rule/reference snapshot qua immutable run manifest hoặc composite foreign keys đầy đủ và immutable constraints. `reason_code`/`evidence_ref` cần kiểm nguồn ký/provenance/ACL, không được tin chỉ vì cột NOT NULL.

### 12.5. Khi chưa có worker result, không được tự tuyên bố PASS

Ngay sau khi seed source+catalog+expected checks, bảng `trusted_rule_results` còn rỗng:

```sql
SELECT
    COUNT(*) AS expected_rule_instances,
    COUNT(r.outcome) AS trusted_results_present,
    COUNT(*) FILTER (
        WHERE r.outcome IS NULL
    ) AS missing_results,
    COUNT(*) FILTER (
        WHERE r.outcome='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE r.outcome='FAIL'
    ) AS failed
FROM dq_java.expected_checks AS e
LEFT JOIN dq_java.trusted_rule_results AS r
  ON r.run_id=e.run_id
 AND r.tenant_id=e.tenant_id
 AND r.source_system=e.source_system
 AND r.batch_id=e.batch_id
 AND r.order_id=e.order_id
 AND r.source_revision=e.source_revision
 AND r.rule_id=e.rule_id
 AND r.rule_version=e.rule_version
 AND r.source_snapshot_id=e.source_snapshot_id
 AND r.rule_set_version=e.rule_set_version
WHERE e.run_id='DQ-RUN-1';
```

Kết quả **trước khi executor persist**:

```text
expected_rule_instances = 44
trusted_results_present = 0
missing_results         = 44
passed                  = 0
failed                  = 0
```

Đây không có nghĩa “mọi order đều đạt và không có lỗi”. Nó nghĩa **44 phép đo dự kiến chưa có trusted results**. Kể cả SQL query ở mục 11.4 tự tính ra 33 PASS/6 FAIL, đó là **independent simulation**, không biến thành persisted execution receipts. Production cần Java executor thực sự ghi results và reconciler xác nhận.

### 12.6. Một attempt timeout không là DQ FAIL

```sql
INSERT INTO dq_java.execution_attempts (
    run_id,tenant_id,source_system,batch_id,
    order_id,source_revision,rule_id,rule_version,
    attempt_id,execution_state,safe_error_code,
    started_at,finished_at
) VALUES (
    'DQ-RUN-1','T1','POS_A','B-2026-12-10',
    'O09',1,'ARRIVAL_WITHIN_15M','1',
    'ATTEMPT-O09-R1','RETRYABLE_FAILURE',
    'WORKER_TIMEOUT',
    '2026-12-10 12:00+07',
    '2026-12-10 12:00:05+07'
);
```

Rule `ARRIVAL_WITHIN_15M` theo SQL fixture sẽ cho O09 FAIL vì 21 phút. Nhưng **worker attempt riêng này timeout**, nên chưa có trusted decision từ nó. Reconciler vẫn thấy missing result O09/rule cho tới khi một attempt thành công, commit đúng source/rule versions và evidence. Không được copy SQL predicate vào catch block để tự đóng lỗi mà không tuân protocol.

### 12.7. Một kết quả stale không được cộng vào trusted coverage

Giả sử bảng kết quả có `rule_version='0'` từ batch cũ và expected cần `'1'`. Một JOIN chỉ theo `order_id,rule_id` sẽ đếm nhầm. Reconciler phải kiểm:

```text
tenant/source/batch/order_id + authoritative source_revision
source_snapshot_id + rule_set_version
rule_id + rule_version
reference_snapshot_id / applicability evidence
run_id + trusted commit state
```

`STALE_RESULT` là trạng thái collection, không phải một outcome P/F/U/N. Nếu có hai results khác nhau cho cùng logical check/source/rule versions, đánh `DUPLICATE_CONFLICT` và giữ evidence; không tự lấy `MAX(outcome)`.

### 12.8. Source coverage và evaluator coverage có thể sai độc lập

Hai coverage ratios:

\[
\text{Source arrival coverage} = \frac{11}{12} \approx 91{,}67\%.
\]

\[
\text{Trusted evaluator coverage} =
\frac{\text{trusted matching results}}{44}.
\]

Ở trạng thái bảng mới seed, evaluator coverage =`0/44=0%`. Nếu sau đó executor ghi 43 trusted results đúng version thì coverage=`43/44≈97,73%`; `1 MISSING_RESULT` vẫn phải giữ. Không chia trusted results cho **48 potential checks** mà không nêu bốn checks bị chặn do O12 missing, và không gọi một tỷ lệ là thay thế tỷ lệ còn lại.

## 13. Data quality metrics: đủ coverage rồi mới chấm chất lượng

### 13.1. Tách số PASS, FAIL, U, N/A và missing

Với một rule cụ thể:

\[
\text{pass share on applicable evaluated}
=\frac{P}{P+F}.
\]

Đối với PAID amount fixture: `P=5,F=1,N/A=4,U=1`, pass share =`5/6≈83,33%`. Nếu áp dụng `P/11`, status chưa xác định và verified non-PAID bị đưa vào mẫu số sai. Nếu denominator `P+F=0`, tỷ lệ **không ước lượng được**; không tự cho 100%.

**Evaluator coverage** phải báo riêng theo `expected checks`, bao gồm MISSING/STALE/ERROR. P/F/U/N/A là decision outcomes **có trusted evidence**, không có quyền chứa một số MISSING do worker chết.

### 13.2. Đếm bad logical events một lần

```sql
-- Query for after a Java executor has actually written
-- trusted results for run DQ-RUN-1.
WITH per_order AS (
    SELECT
        tenant_id,source_system,batch_id,
        order_id,source_revision,
        COUNT(*) FILTER (
            WHERE outcome='FAIL'
        ) AS failed_rule_instances
    FROM dq_java.trusted_rule_results
    WHERE run_id='DQ-RUN-1'
    GROUP BY
        tenant_id,source_system,batch_id,
        order_id,source_revision
)
SELECT
    COUNT(*) FILTER (
        WHERE failed_rule_instances>0
    ) AS distinct_bad_orders,
    SUM(failed_rule_instances)
        AS total_rule_fail_instances
FROM per_order;
```

Khi 44 trusted results của fixture đã persist đầy đủ, kỳ vọng **5 distinct bad orders** và **6 rule FAIL instances**. **Nếu bảng kết quả vẫn rỗng như ở `12.5`**, aggregate trả không có group (bad orders=0; `SUM` có thể NULL), **không** được dùng số 0/NULL ấy để tuyên bố dữ liệu sạch. Luôn đặt điều kiện measurement coverage gate bên cạnh truy vấn.

### 13.3. Coverage rule và completeness nguồn không thể cộng trực tiếp

Nếu O12 missing source, không có row-level amounts/status/customer để check. Hệ có thể vẫn có:

```text
source:
  expected=12, arrived=11, missing=1

among 11 observed canonical rows:
  expected rule instances=44
  trusted evaluations=44
  rule outcomes P33/F6/U1/N4

product publication:
  REJECT_PUBLICATION due missing expected source O12
```

Một batch có thể measurement-complete **trên arrived population** nhưng data-source-incomplete **trên expected population**. Báo rõ grain và reason, không gộp thành một `100% pass`.

### 13.4. Six dimensions không tự đầy đủ từ bốn rule

| Dimension | Đã có trong fixture | Điều cần mở rộng |
| --- | --- | --- |
| Completeness | Required customer và expected source keys. | Required-by-condition fields, expected partitions/horizon. |
| Validity | Status domain, PAID positive amount. | Currency, schema contracts, source exceptions. |
| Accuracy | Chưa có independent truth. | Billing/CRM source-of-truth as-of + discrepancy policy. |
| Consistency | Chưa có cross-layer canonical/ref/consumer equality checks. | Pinned reference snapshots, reconciliation. |
| Uniqueness | O04 replay dedup và one logical key. | Duplicate business effect detection, same-revision conflict, entity matching. |
| Timeliness | First arrival lag ≤15 phút. | Source deadline, batch/window freshness và consumer apply lag. |

Một bộ rule code được tổ chức tốt không tự bảo đảm **đã kiểm đủ sáu chiều**. Catalog/coverage report phải ghi cả rules **NOT_MEASURED** và dimensions cần thêm truth, tránh suy accuracy từ validity.

### 13.5. Conditional, exception và sampled rule populations

Nếu rule có business exception hợp lệ, outcome N/A phải có applicability proof. Nếu rule chỉ kiểm sample 1%, cần:

```text
sample selection method + seed + target population
sampled expected checks + actual trusted results
sampling weights / uncertainty for population estimates
explicit distinction from exact hard gates
```

Không dùng kết quả 100% PASS trong sample để khẳng định toàn bộ product đạt uniqueness/financial accuracy nếu hard rule đòi exact check. Rule engine/ledger phải biết scope được duyệt và metric definition version.

### 13.6. Quality score chỉ hợp lý sau khi mô hình hóa measurement trust

Một score tổng hợp có thể gán trọng số các dimensions nhưng phải giữ:

- Dimension/rule nào chưa đo hoặc reference chưa sẵn?
- P/F/U/N/A/M của từng rule?
- Số expected logical records/source windows đã đủ?
- Thresholds/waivers/version có chủ sở hữu không?
- Consumer có nhận đúng version kết quả được chấm không?

Không lấy trung bình số PASS-rates bằng cách bỏ dimensions U hoặc coi N/A=PASS; đó là **selection bias** và làm score tăng khi hệ mất khả năng đo. Nếu score cần publication gate, status incomplete phải được xử lý theo policy trước khi phát score.

## 14. Nguồn tham chiếu và chuỗi phụ thuộc: khi nào rule U, khi nào executor lỗi?

### 14.1. Ba tình huống giống nhau ở bề mặt nhưng khác bản chất

Đối với rule `CUSTOMER_EXISTS`, cả ba trường hợp sau có thể làm lookup “không có kết quả”:

| Tình huống | Điều đã biết | Kết quả đúng |
| --- | --- | --- |
| Registry `REF-S1` sealed/verified, keyspace đủ, C09 không tồn tại. | Có bằng chứng độc lập xác nhận key vắng. | Rule `FAIL/CONFIRMED_ORPHAN`. |
| Registry CDC đang lag, partition C chưa sealed. | Không biết key còn chưa đến hay thật sự không tồn tại. | Rule `INSUFFICIENT_DATA/REFERENCE_NOT_READY`. |
| Registry API timeout trước khi trả response. | Rule không chạy xong đáng tin. | Executor `RETRYABLE_FAILURE`, không có RuleDecision. |

Nếu ghi cả ba thành `FAIL/ORPHAN`, DQ sẽ tạo false positives lớn khi reference chậm hoặc hạ tầng lỗi. Nếu ghi cả ba thành `NOT_APPLICABLE`, hệ sẽ che referential problems thật. Ranh giới Rule/Executor/Policy giải quyết lỗi này bằng các trạng thái có nghĩa riêng.

### 14.2. Ports để lấy snapshot, không truy vấn trong predicate

Một thiết kế adapter:

```java
// Conceptual interfaces, not a standalone compilation unit.
interface ReferenceSnapshotProvider {
    VerifiedReferenceSnapshot pin(
        String tenantId,
        String referenceVersion,
        java.time.Instant asOfCutoff
    ) throws TemporaryDependencyUnavailable;
}

interface CustomerLookup {
    boolean exists(
        String customerId,
        VerifiedReferenceSnapshot snapshot
    );
}
```

Ở production, những kiểu `VerifiedReferenceSnapshot`/`TemporaryDependencyUnavailable` phải được khai báo và có contract rõ; đoạn trên **chỉ minh họa ranh giới**. Executor gọi provider **trước** khi rule evaluate, kiểm timestamp/signature/completeness, truyền read-only context. Rule chỉ nhìn pinned snapshot/index, không quyết định retry khi API lỗi.

### 14.3. Cấu trúc dependency graph cho conditional rules

```mermaid
flowchart LR
    A["STATUS_DOMAIN"] --> B["PAID_AMOUNT_POSITIVE"]
    C["CUSTOMER_REQUIRED"] --> D["CUSTOMER_EXISTS"]
    E["REFERENCE_SNAPSHOT_READY"] --> D
    F["EVENT_TIMESTAMP_INTEGRITY"] --> G["ARRIVAL_WITHIN_15M"]
    H["SOURCE_EXPECTED_MANIFEST"] --> I["SOURCE_ARRIVAL_COMPLETENESS"]
    J["EXECUTION_RECEIPTS"] --> K["MANDATORY_RULE_COVERAGE"]
```

Edges biểu thị **cần hiểu/kiểm predecessor** chứ không nhất thiết tuần tự chạy rồi bỏ successor. Ví dụ STATUS_DOMAIN FAIL vẫn cần một **PAID_AMOUNT_POSITIVE=U** để expected inventory có trạng thái rõ, thay vì không có output và bị hiểu nhầm MISSING_RESULT.

### 14.4. Phân biệt blocked-by-failed-precondition với NOT_APPLICABLE

O03 customer blank:

```text
CUSTOMER_REQUIRED = FAIL
CUSTOMER_EXISTS   = U / BLOCKED_BY_MISSING_ID
                    (or valid N/A only if contract
                     explicitly excludes missing IDs)
```

Nếu rule catalog đã quy định `CUSTOMER_EXISTS` chỉ applicable cho nonblank IDs, có thể dùng N/A kèm proof. Nếu catalog yêu cầu “customer must exist for every order” thì việc thiếu ID là **không đủ dữ liệu để kiểm existence**, trong khi required rule đã FAIL. Điều cần tránh là tự biến cả hai thành PASS hoặc tự tạo thêm confirmed orphan FAIL khi chưa có ID để tra cứu.

### 14.5. Consumer consistency là một rule khác hoặc một gate

Source order đúng và executor có receipt không đồng nghĩa downstream mart đã nhận đúng. Một end-to-end check có thể cần:

```text
source_snapshot_id / order revision
quality_run_id / policy version / accepted generation
consumer_id / applied_generation / applied_at
source-vs-consumer key set and amount reconciliation
```

Nếu consumer chưa applied, đó có thể là **pipeline delivery lag** hoặc **execution gate incomplete**, không tự xem source dữ liệu sai. Có thể tạo rule `CONSUMER_APPLIED_VERSION` trên batch/partition scope hoặc policy publication checkpoint. Mỗi rule cần grain đúng; không ép một batch-level rule vào 11 row-level events để nhân denominator.

### 14.6. Thời điểm kiểm phải nhất quán

Nếu executor lấy source snapshot S1 lúc 10:00 và reference snapshot R2 lúc 10:30 khi R2 đã có corrections, một rule referential as-of có thể cho kết quả khác run S1/R1. Không dùng mutable "latest" không kiểm:

1. Pin source revision và as-of cutoff.
2. Pin reference source/snapshot and effective-time semantics.
3. Pin rule set/version và business exception catalog.
4. Emit receipts gắn mọi version/evidence cần.
5. Sau correction, tạo **new run/metric revision**, không sửa ngược receipts.

Sự chính xác của phép đo là một vấn đề **temporal consistency**, không chỉ exception handling.

## 15. Idempotency, giao dịch và side effects: PolicyDecision chưa đủ

### 15.1. Hai tầng lặp phải chống

**Input replay:** cùng logical source revision O04 có hai delivery IDs. Canonicalizer phải không tính lại business event, dù raw attempts vẫn được audit.

**Output replay:** policy đã quyết định QUARANTINE O05, ghi kết quả thành công nhưng ACK bị mất; worker chạy lại và gửi action lần hai. Nếu effect handler chỉ có “append quarantine record” và “send alert” không dedup, hệ có thể tạo duplicate actions/incidents dù dữ liệu chỉ sai một lần.

Idempotency keys cần đầy đủ:

```text
source logical key + source revision
rule ID + version + reference snapshot
evaluation run / source snapshot
policy ID + version + scope
action type + decision generation
```

**Không chỉ dùng delivery ID**: replay có delivery ID mới. **Không chỉ dùng order ID**: cùng ID có thể tồn tại ở tenants khác hoặc source revision khác.

### 15.2. Ghi một decision duy nhất cho policy generation

```sql
CREATE TABLE dq_java.policy_decisions (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    source_snapshot_id text NOT NULL,
    policy_version text NOT NULL,
    decision_generation bigint NOT NULL
        CHECK (decision_generation>=1),
    action text NOT NULL CHECK (
        action IN (
            'ACCEPT','ACCEPT_WITH_ALERT',
            'QUARANTINE','HOLD_FOR_EVIDENCE',
            'RETRY_EVALUATION','REJECT_PUBLICATION'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    created_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,
        policy_version,decision_generation
    )
);

CREATE TABLE dq_java.policy_outbox (
    outbox_event_id text PRIMARY KEY,
    effect_key text NOT NULL UNIQUE,
    run_id text NOT NULL,
    topic text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL,
    delivered_at timestamptz
);
```

Schema có `REJECT_PUBLICATION` trong enum actions để minh họa chung, nhưng **batch gate không có order_id cụ thể**. Với production, tách `batch_publication_decisions` có key theo tenant/source/batch/run, không tạo một fake order ID rồi đưa batch action vào bảng row actions.

### 15.3. Một transaction cho quyết định và outbox

```sql
BEGIN;

INSERT INTO dq_java.policy_decisions (
    run_id,tenant_id,source_system,batch_id,
    order_id,source_revision,
    source_snapshot_id,policy_version,
    decision_generation,action,reason_code,
    evidence_ref,created_at
) VALUES (
    'DQ-RUN-1','T1','POS_A','B-2026-12-10',
    'O05',1,'CANONICAL-S1','dq-order-policy-v1',
    1,'QUARANTINE','HARD_RULE_FAIL',
    'restricted-O05-rule-results',
    '2026-12-10 12:15+07'
)
ON CONFLICT DO NOTHING;

INSERT INTO dq_java.policy_outbox (
    outbox_event_id,effect_key,run_id,
    topic,payload,created_at
) VALUES (
    'OUTBOX-O05-Q-v1',
    'T1|POS_A|B-2026-12-10|O05|rev1|policy-v1|Q',
    'DQ-RUN-1','dq.quarantine',
    '{"order_id":"O05","action":"QUARANTINE","evidence_ref":"restricted-O05-rule-results"}'::jsonb,
    '2026-12-10 12:15+07'
)
ON CONFLICT DO NOTHING;

COMMIT;
```

**Cảnh báo quan trọng:** Đây là **minh họa transaction semantics**, không phải procedure production đầy đủ. Hai câu `ON CONFLICT DO NOTHING` có thể im lặng bỏ qua **payload khác** cùng key. Application/stored procedure phải kiểm existing row **trùng toàn bộ decision/effect payload, source snapshot, policy version/evidence**; nếu khác, báo `IDEMPOTENCY_CONFLICT` và không phát hành. Cần ràng buộc rằng policy quyết định dựa trên đủ trusted receipts trước transaction. Outbox payload mẫu không chứa PII và event ID dùng synthetic label; consumer vẫn cần inbox/dedup và verified applied state.

### 15.4. At-least-once delivery, exactly-once business effect

```mermaid
sequenceDiagram
    participant W as DQ policy worker
    participant DB as Decision DB + outbox
    participant O as Outbox publisher
    participant C as Consumer inbox
    W->>DB: Commit policy decision + outbox atomically
    DB-->>W: Commit success
    W--xDB: ACK lost / worker restarted
    W->>DB: Retry same idempotency scope
    DB-->>W: Same committed decision (no duplicate effect)
    O->>C: Publish outbox event
    C->>C: Inbox key CAS / dedup
    C-->>O: ACK
    O->>C: At-least-once retry delivery
    C->>C: Duplicate key -> do not apply effect again
```

Network/broker có thể giao cùng message nhiều lần. Hệ có thể đạt **exactly-once effect** ở trạng thái nghiệp vụ bằng transaction/idempotency/inbox protocol, **không** tuyên bố bảo đảm exactly-once message delivery vật lý.

### 15.5. Alerting cũng phải chống nhân đôi

Nếu một record có CUSTOMER_REQUIRED FAIL và ARRIVAL late FAIL, policy có thể phát:

```text
one quarantined-record effect
one required-field issue observation
one lateness observation
zero accepted financial business effects
```

Không tạo ba bản ghi quarantine cho ba lần worker retry; audit attempt counts có thể tăng mà effect count vẫn một theo policy generation. Gom nhiều rule alerts cùng root cause theo incident grouping, nhưng đừng xóa observation IDs vì cần RCA và trend data.

### 15.6. Quarantine không được biến thành kho bị bỏ quên

Một quarantined record cần:

- Stable source key, source revision, reasons và restricted evidence locator.
- Owner/source steward, remediation priority và deadline.
- ACL, retention, PII minimization và lineage sang source.
- Recheck trigger khi source/reference/rule version thay đổi.
- Accepted/rejected status sau remediation và downstream apply proof.
- Lịch sử chuyển trạng thái để audit, không xóa evidence cũ khi reprocess.

Một cách làm sai là `catch(SQLException){ sendToQuarantine(record); }`. Lỗi DB SQL không chứng minh data sai; nếu external dependency lỗi, cần retry/measurement gate và incident đúng loại.

### 15.7. HOLD không đồng nghĩa retry vô hạn

`HOLD_FOR_EVIDENCE` chờ input/authority rõ, ví dụ reference snapshot chưa sealed. `RETRY_EVALUATION` gọi lại evaluator theo budget. Khi tham chiếu không có checkpoint sau business deadline, retry dày đặc chỉ tạo load, không sinh evidence mới; cần event-driven recheck/scheduled check, owner escalation và backoff. Những quyết định này thuộc policy/orchestrator, không nằm trong code rule.

## 16. Kiểm thử theo lớp: unit, contract, integration và failure injection

### 16.1. Test pyramid có ranh giới trách nhiệm

| Layer | Loại kiểm | Oracle |
| --- | --- | --- |
| Pure rule unit | Field values, applicable/N/A/U, NULL/blank, boundary time. | Outcome/reason đúng contract. |
| Executor unit | Success, transient/permanent exception, timeout, missing receipts. | Execution state, không tạo data FAIL giả. |
| Policy unit | Hard/soft precedence, U, missing/stale, approval/waiver. | Primary/secondary actions đúng version. |
| Catalog/SQL conformance | Cùng synthetic fixture qua Java và SQL. | P/F/U/N/A counts, amounts/keys. |
| Ledger integration | Commit/retry, duplicate attempts, unique result/effect keys. | No duplicate trusted/effect; conflict raises. |
| Batch/stream end-to-end | Missing partition, replay, reference outage, CDC correction. | Manifest coverage, consumer apply, metric revisions. |
| Performance/resilience | Hot tenant, many rule instances, slow references, backpressure. | Tail latency, memory/CPU, zero silent result loss. |

Một unit test cho `CustomerRule` chạy PASS chưa chứng minh source expected manifest đầy đủ; một SQL aggregation đúng không chứng minh policy effect idempotent; một thử nghiệm throughput tốt không chứng minh accepted records đúng nghiệp vụ. Các lớp kiểm bổ sung chứ không thay nhau.

### 16.2. Rule table-driven tests với outcome rõ ràng

| Input | Rule | Expected |
| --- | --- | --- |
| Customer SQL NULL | CUSTOMER_REQUIRED | FAIL |
| Customer empty string | CUSTOMER_REQUIRED | FAIL |
| Customer spaces-only | CUSTOMER_REQUIRED | FAIL |
| Customer `" C01 "` | CUSTOMER_REQUIRED | PASS theo rule presence; normalization/trimming để khớp ID là rule khác. |
| Status PAID | STATUS_DOMAIN | PASS |
| Status UNKNOWN_CODE | STATUS_DOMAIN | FAIL |
| Status NULL | STATUS_DOMAIN | FAIL |
| PAID amount 0 | PAID_AMOUNT_POSITIVE | FAIL |
| PAID amount -20 | PAID_AMOUNT_POSITIVE | FAIL |
| PAID amount NULL | PAID_AMOUNT_POSITIVE | FAIL |
| PAID amount 100 | PAID_AMOUNT_POSITIVE | PASS |
| REFUNDED amount -30 | PAID_AMOUNT_POSITIVE | N/A |
| UNKNOWN_CODE amount 120 | PAID_AMOUNT_POSITIVE | U |
| Arrival lag exactly 15 phút | ARRIVAL_WITHIN_15M | PASS |
| Arrival lag 15 phút + 1 giây | ARRIVAL_WITHIN_15M | FAIL |
| Arrival lag âm | ARRIVAL_WITHIN_15M | U/clock integrity |

**Normalization conformance:** Java space-only policy khác Java `String.isBlank()`, khác SQL `TRIM` nếu Unicode. Các dấu tab, non-breaking space, zero-width characters cần tests theo source-specific normalization version; không thay hàm tiện lợi rồi coi kết quả tương đương.

### 16.3. Executor injection tests

| Given | Expected receipt | Điều không được xảy ra |
| --- | --- | --- |
| Rule returns PASS | SUCCEEDED + PASS. | Ghi FAIL. |
| Rule returns FAIL | SUCCEEDED + FAIL. | Retry do data sai như lỗi mạng. |
| Rule returns U | SUCCEEDED + U. | Coi execution timeout. |
| Rule returns N/A với proof | SUCCEEDED + N/A. | Đếm N/A như PASS applicable. |
| Reference adapter timeout | RETRYABLE_FAILURE, no outcome. | Ghi orphan FAIL. |
| Rule throws unexpected code bug | PERMANENT_FAILURE, no outcome. | Ghi data FAIL/PASS. |
| Rule returns NULL result | PERMANENT_FAILURE (contract error). | Claim SUCCEEDED. |
| Expected receipt không persisted | MISSING_RESULT tại reconciler. | Đếm PASS 100%. |
| Receipt có rule version cũ | STALE_RESULT tại reconciler. | Dùng để vượt mandatory gate. |
| Two receipts same key different outcome | DUPLICATE_CONFLICT. | Chọn last-writer wins im lặng. |

### 16.4. Policy test: precedence và action counts

Trên dữ liệu mẫu:

```text
O03: HARD FAIL customer        -> QUARANTINE
O05: HARD FAIL paid amount     -> QUARANTINE
O09: SOFT FAIL lateness only   -> ACCEPT_WITH_ALERT
O10: HARD FAIL + SOFT FAIL     -> QUARANTINE
O11: HARD FAIL status + HARD U -> QUARANTINE
O01/O02/O04/O06/O07/O08        -> ACCEPT
O12: missing source key       -> batch REJECT_PUBLICATION
```

Property tests cần kiểm rằng thêm một **SOFT PASS** không làm record bị QUARANTINE, nhưng thêm một **HARD FAIL** không được làm hành động từ QUARANTINE thành ACCEPT. Nếu execution receipt bị xóa, run phải trở thành incomplete/hold, không giữ ACCEPT như cũ.

### 16.5. Lỗi “quarantine nhiều bản ghi” khi retry sau commit

Inject:

1. Executor đánh O05 PAID amount FAIL, policy ra QUARANTINE.
2. DB transaction đã commit decision + outbox.
3. ACK tới worker bị mất, worker retry.
4. Worker đọc lại cùng idempotency key/decision, không append một effect mới.
5. Outbox publisher giao message hai lần, consumer inbox chỉ apply một lần.
6. Nếu cùng key nhưng result/policy payload khác, hệ phải báo conflict hoặc tạo version mới theo protocol, không silently ignore.

Kiểm `COUNT(authoritative quarantine effect for O05 rev1 policy-v1)=1`; attempts/transport deliveries vẫn có thể >1. Đó là tiêu chí **effect correctness**, không phải chỉ “không có duplicate delivery”.

### 16.6. Thử source correction có approval

Với O05 correction -20→+20, expected:

```text
observed current amount 870 -> 910
observed PAID amount    560 -> 600
PAID_AMOUNT_POSITIVE F   1 ->   0
PAID_AMOUNT_POSITIVE P   5 ->   6
distinct bad orders      5 ->   4
total FAIL instances     6 ->   5
arrived logical orders        11 (unchanged)
```

Policy hiện tại của O05 có thể đổi QUARANTINE→ACCEPT, nhưng chỉ sau authoritative source correction, new evaluation run và downstream apply/retract, không mutate policy outcome cũ. **Metric revision mới** phải giữ original rule FAIL để xem historical DQ incident.

### 16.7. Property tests và invariant dễ bỏ sót

- **Replay invariance:** thêm duplicate delivery cùng source revision/hash không đổi canonical outcome/amount.
- **Permutation invariance:** đổi thứ tự duyệt 11 canonical orders không đổi counts/actions; order-sensitive rules phải có explicit source ordering.
- **Set equality:** expected source keys−arrived = {O12}; arrived−expected = ∅.
- **Outcome partition:** mỗi succeeded rule chỉ có một trong P/F/U/N/A.
- **Coverage:** sau 11×4 successful evaluations, expected/actual=44/44; remove one ⇒ 43/44, MISSING_RESULT=1.
- **Distinct row accounting:** O10 hai FAIL nhưng một bad logical order.
- **Policy monotonic hard risk:** thêm hard FAIL không làm action yếu hơn, nếu không có execution uncertainty mới.
- **No source inflation:** retry O04 làm raw count tăng, không tăng logical count/source revenue.
- **No manufactured truth:** absent reference/readiness không tạo orphan FAIL.
- **Version guard:** stale receipts không được seal cùng run.
- **Correction:** current effects reflect newest authorized revision; historical audit không bị overwrite.
- **Empty denominator:** zero applicable checks → pass share not estimable, không 100%.

### 16.8. Kiểm thời gian và tải trong hệ thật

Pure rule microbenchmarks khác pipeline benchmarks. Với hệ lớn:

```text
raw ingest → canonicalize/revision guard
  → reference snapshot pin/fetch
  → expected inventory scheduling
  → rule execution (CPU/heap/GC)
  → result persistence/reconciliation
  → policy/decision outbox
  → consumer applied and audit
```

Đo latency p50/p95/p99 theo stage, CPU, memory, sort/hash, network/reference QPS, retry storms, queue lag và cost/verified rule instance. Nếu tắt rule khó hoặc bỏ U/MISSING thì benchmark nhanh hơn nhưng không là hiệu năng DQ đúng. Không công bố tốc độ production từ chương trình Java loop ở mục 9.

## 17. Hiệu năng, scale và giám sát khi ba lớp chạy phân tán

### 17.1. Tách throughput của ba giai đoạn

Một service có thể nhận 50.000 raw deliveries/s nhưng chỉ canonicalize được 45.000 logical events/s, hoàn thành 40.000 rule instances/s và publish 9.000 logical orders/s. Những đơn vị đo này **không hoán đổi**:

```text
raw_deliveries_per_second
canonical_logical_events_per_second
expected_rule_instances_per_second
trusted_rule_decisions_per_second
policy_decisions_per_second
accepted_business_effects_per_second
consumer_applied_effects_per_second
```

Khi một event có 4 mandatory rules, 10.000 canonical events/s có thể tạo **40.000 rule instances/s** trước khi tính retries. Một rule reference lookup tốn 100ms không đồng nghĩa evaluator capacity bằng số thread×10/s nếu pool size, queue, cache, QPS limits và dependency contention khác.

### 17.2. Bounded concurrency thay vì futures vô hạn

Với Java 17, có thể dùng `ThreadPoolExecutor` với bounded queue/backpressure và per-rule budget. Tránh sinh một `CompletableFuture` cho mỗi event trong hàng tỷ sự kiện rồi `allOf` giữ hết references trong memory. Thiết kế theo:

1. Partition/window/snapshot scheduling và backpressure tới producer.
2. Per-rule class concurrency budget (cheap predicates khác reference joins).
3. Retry budget/circuit breaker theo dependency, có jitter tránh retry storm.
4. Checkpoint/claim/lease với fencing token và timeouts.
5. Limit số in-flight receipts, flush theo transaction batch, không seal partial.
6. Independent expected run/metric inventory và heartbeat.

**Rule thuần không tự block quá lâu**; các dependency I/O nặng được chuẩn bị ở executor/adapters. Nếu toàn bộ engine chạy mọi rule trong một thread, SLA có thể không đạt; nếu chạy tất cả song song không giới hạn, hệ có thể chết vì resource exhaustion. Cần đo và kiểm có kiểm soát.

### 17.3. Partitioning theo business grain và source order

Một số rule độc lập per-row có thể shard theo hash logical event. Các rules kiểm **trình tự sự kiện, window completeness, CDC reference order** cần state được sắp theo đúng producer partition/aggregate key; executor không thể coi mọi event độc lập. Khi gán event O10/O11 vào hai workers, policy still handles outcomes, nhưng rule order-sensitive phải có:

```text
source partition / producer epoch / sequence
event time + watermark
state checkpoint version
allowed lateness / corrections policy
fencing ownership
```

Không dùng time order của worker arrivals thay source sequence nếu contract đòi thứ tự nguồn. Trễ/arrive out-of-order có thể hợp lệ về vận chuyển nhưng vẫn ảnh hưởng watermark/state memory/tail latency.

### 17.4. Monitoring cần bao phủ cả kết quả trống

Các chỉ số gợi ý:

| Metric | Grain | Ý nghĩa |
| --- | --- | --- |
| `expected_source_windows` vs `arrived_windows` | tenant/source/window | Phát hiện cả partition không phát. |
| `raw_deliveries_per_logical_event` | source cohort | Phân biệt replay và logical counts. |
| `expected_rule_instances` vs `trusted_decisions` | rule/run/partition | MISSING_RESULT hoặc stale. |
| `quality_outcome_count{P,F,U,N}` | rule/version/limited scope | Kết quả data có bằng chứng. |
| `executor_attempt_failure_count` | dependency/error class | Lỗi hạ tầng, không nhập FAIL. |
| `quarantine_effect_count` | policy/version | Actions đã commit, không phải attempts. |
| `hold_pending_age_seconds` | source/ref/rule scope | Reference U hoặc missing result kéo dài. |
| `alert_delivery_retry_count` | outbox/topic | At-least-once delivery effects. |
| `metric_run_age/coverage` | product/window | Phát hiện collector/worker chết. |
| `consumer_applied_generation_lag` | consumer/product | End-to-end result consistency. |

**Không thêm event_id, customer_id, payload hash hoặc raw PII vào monitoring labels**: làm nổ cardinality/chi phí và có thể lộ thông tin. Giữ keys trong restricted drill-down evidence store có ACL.

### 17.5. Một metric không phát khi hệ chết còn nguy hiểm hơn metric FAIL tăng

Nếu DQ executor ngừng chạy, `quality_outcome_count{FAIL}=0` có thể xuất hiện đơn giản vì **không còn kết quả**. Dùng expected manifest/scheduler **ngoài executor** để cảnh báo:

```text
expected DQ run for 10:00 window
  -> no trusted decisions by deadline
  -> MISSING_RESULT / RUN_STALE
  -> alert independent operator
  -> HOLD mandatory publication
```

Independent heartbeat/check là điều kiện thiết yếu để đánh giá **độ đầy đủ của phép đo**, không chỉ chất lượng nguồn.

### 17.6. Mỗi policy action có chi phí vận hành

Quarantine ghi raw evidence/restricted storage, alert qua outbox, HOLD tạo recheck backlog, retry tốn dependency QPS, REJECT_PUBLICATION ảnh hưởng business deadline. Một benchmark cần đo **tổng**:

```text
source ingest + canonicalization
rule CPU/reference lookups
execution attempts and retries
trusted result persistence/reconciliation
policy decision and effect commit
quarantine/alert/hold operations
consumer apply and recovery
```

Không tối ưu bằng cách tắt rule có false-positive alerts mà chưa đánh precision/recall hoặc business risk. Nếu rule quá đắt, tối ưu lookup, projection/cache/partitioning hoặc sử dụng screening+verified final check, giữ measurement coverage và false-negative budget được phê duyệt.

### 17.7. Batch capacity và stream SLA khác nhau

**Batch:** measure windows completed / deadline, expected source/quality results, max partition skew và time-to-seal. Nếu worker nhận ít data vì source thiếu O12, query nhanh không phải source completeness success.

**Stream:** measure offered raw rate vs accepted/canonical rate, per-rule decision latency, watermark, in-flight state, retry queue, backpressure và recovery after bursts. Nếu source correction đổi current outcome, phải retract/recompute idempotently.

Một rule catalog/policy version update giữa window có thể khiến metric run trộn versions. Nên **pin contract theo run/window**, phát version mới cho future runs hoặc reprocess đúng scope.

### 17.8. Chỉ số độ tin cậy và chi phí theo một đơn vị kiểm

```text
CPU-seconds / 1 million trusted mandatory rule instances
reference calls / 1 million eligible rules
retry attempts / source logical record
persisted result bytes / evaluation run
quarantine storage / confirmed bad logical record
unknown (U) ageing and recheck lag
MISSING_RESULT ageing and rate
end-to-end consumer applied completion
```

Khi compare hai versions, phải cùng source snapshot/rule scope. Nếu candidate chạy 30% rules ít hơn vì có bug scheduler, ít CPU không phải cải thiện. Tương tự U và N/A có chi phí thấp hơn full reference lookup có thể làm kết quả rẻ nhưng evidence kém; phải báo decision coverage/trust.

## 18. Runbook triển khai và ứng cứu sự cố DQ có tách lớp

### 18.1. Pha A — Chốt contract, scope và owner

1. Liệt kê source, tenant, batch/window, logical key, revision, delivery semantics.
2. Xác nhận verified expected manifests/keyspace và business deadline.
3. Định nghĩa rule ID/version, dimension, applicability, thresholds/units, reason codes và independent truth/reference dependencies.
4. Định nghĩa execution attempts, transient/permanent error taxonomy, timeout/deadline, retry budget.
5. Phê duyệt policy ID/version, HARD/SOFT, actions, exception/waiver approval, quarantine/alert owners.
6. Xác nhận required consumer IDs, publication gate và metric snapshot scope.
7. Ghi privacy/retention/PII/ACL và evidence policy.

**Đầu ra:** một contract chạy được bằng code/test nhưng vẫn có người chịu trách nhiệm, không phải một method `boolean isValid` mơ hồ.

### 18.2. Pha B — Chuẩn bị canonical input đáng tin

1. Giữ raw delivery ledger và source publication proof.
2. Xác minh composite source event identity, same-revision payload conflicts, approved corrections.
3. Tách retry duplicate khỏi legitimate source events và version updates.
4. Pin source snapshot/cutoff, reference snapshots đúng as-of, rule catalog versions.
5. Dựng expected source key inventory độc lập; đối chiếu cả missing/unexpected.
6. Đưa schema/parse failures vào appropriate ingestion DQ/measurement status, không xóa records im lặng.
7. Báo source missing/error ngay cả khi 0 canonical rows đến.

**Đầu ra:** không bắt rule Java đánh giá source rows chưa tồn tại hoặc nhiều delivery versions không authoritative.

### 18.3. Pha C — Lên lịch và chạy rules

1. Sinh expected rule-instance inventory cho **arrived canonical** scope, giữ source-blocked scope riêng.
2. Pin evaluation context, rule versions, reference readiness và evidence.
3. Executor claim/lease tasks có fencing và budget; chạy rules đủ outcome.
4. Ghi attempts/technical errors độc lập với data RuleDecision.
5. Persist trusted result idempotently, không ghi hai outcomes cho cùng logical evaluation.
6. Retry transient lỗi theo budget, không retry business FAIL vô hạn.
7. Đối soát expected/actual/stale/conflicting receipts, giữ mandatory gate khi thiếu.

**Đầu ra:** mỗi expected evaluable rule có một trusted outcome hoặc một gap/failed execution minh bạch.

### 18.4. Pha D — Policy, actions và publication

1. Kiểm tất cả mandatory receipts đã SUCCEEDED, versions/readiness khớp.
2. Policy tổng hợp trusted hard/soft FAIL/U/N/A có reason, không tự kiểm predicate khác.
3. Dùng action priority đã version hóa và không che secondary observations.
4. Commit policy decision + outbox atomically với idempotency checks.
5. Ghi quarantine/holds/alerts cùng restricted evidence, owner, deadline.
6. Kiểm source expected coverage/quality thresholds và batch/product gate riêng.
7. Consumer dedup inbox, applied-generation proof trước khi báo end-to-end complete.

**Đầu ra:** accepted/quarantined/rejected outputs có đầy đủ lineage, không nhân side effects bởi retry.

### 18.5. Pha E — Khi data quality FAIL

Nếu O05 amount -20:

1. Rule `PAID_AMOUNT_POSITIVE=FAIL` với evidence; executor `SUCCEEDED`.
2. Policy `QUARANTINE`, giữ accepted view không có O05.
3. Steward xác minh invoice/source-of-truth; không tự sửa amount thành giá trị mong muốn.
4. Nếu source owner sửa approved revision n+1, re-evaluate mọi rule affected.
5. Publish metric revision mới và reconcile consumer; giữ old FAIL/audit.
6. Đóng issue khi source/measurement/consumer chứng minh bền vững, không chỉ vì số FAIL dashboard về 0.

Nếu outcome FAIL do rule false positive, phải điều tra rule version/exception/truth, không xóa record để giảm alert.

### 18.6. Pha F — Khi executor hoặc dependency lỗi

Nếu reference service timeout:

1. Executor tạo RETRYABLE_FAILURE + attempt reason, không có RuleDecision.
2. Check reference/readiness, circuit breaker, retry budget và pinned snapshot.
3. Reconcile expected checks: chưa có trusted result → MISSING/ERROR.
4. Policy HOLD/RETRY, không coi customer orphan và không phát accepted result.
5. Sau recovery, retry idempotently và xác minh evidence/version.
6. Nếu quá deadline, escalate evaluator/ref owner và cập nhật consumer SLO.

Nếu rule bug gây NPE, không retry cùng binary hàng triệu lần. Cần deploy fix/version, reproduce synthetic fixture, review impact và reprocess đúng scope. Làm rõ code bug vs source contract problem.

### 18.7. Pha G — Khi source thiếu hoặc batch chưa đủ

Nếu O12 không đến nhưng 44 arrived-instance rules đã chạy:

1. Independent manifest báo missing 1/12 at cutoff.
2. Product publication gate REJECT_PUBLICATION theo threshold fixture.
3. Không tạo bốn row-level FAIL giả cho O12.
4. Yêu cầu producer replay/source investigation có proof.
5. Nếu O12 đến muộn, ghi first arrival và historical deadline breach.
6. Tạo new evaluation/metric generation, re-evaluate affected scope.
7. Consumer apply đúng generation; giữ old snapshot cho audit.

Nếu business cho phép partial publish, phải có waiver/policy version, scope, owner, expiry, residual risk và downstream awareness, không tự đổi `source_coverage=100%`.

### 18.8. Pha H — Xác nhận chất lượng sau sửa và đóng vòng phản hồi

Một incident chỉ được đóng khi:

```text
source evidence verified / correct revision authoritative
expected source population reconciled or explicit waiver
mandatory rule trusted results / no unexpected stale/missing
P/F/U/N/A and applicability correct under current rule version
policy actions re-evaluated and effects idempotently applied
consumer required generations applied and reconciled
original breach/history retained
RCA action owner + recurrence monitor installed
```

Như vậy không xảy ra tình trạng “source đã sửa” nhưng mart còn version cũ, hoặc “policy ACCEPT” dù evaluator đang mất kết quả.

### 18.9. Báo cáo vận hành mẫu có cả ba lớp

```yaml
report:
  service: "DATA_QUALITY"
  tenant: "T1"
  source: "POS_A"
  batch: "B-2026-12-10"
  source_snapshot: "CANONICAL-S1"
  source_manifest: "M1"
  source_manifest_verified: true
  rule_set: "rules-v1"
  policy_version: "dq-order-policy-v1"
  source:
    expected_logical: 12
    arrived_logical: 11
    raw_transport_deliveries: 12
    missing_logical: 1
    extra_delivery: 1
  expected_rule_instances_on_arrived: 44
  illustrative_completed_evaluations:
    P: 33
    F: 6
    U: 1
    N: 4
    distinct_bad_logical_orders: 5
  policy_actions_on_arrived:
    accept: 6
    accept_with_alert: 1
    quarantine: 4
  batch_publication: "REJECT_PUBLICATION"
  evidence_ref: "restricted-fixture-report-not-a-signed-proof"
  status: "SYNTHETIC_ORACLE_NOT_PRODUCTION_RUN"
```

Các trị số minh họa là **oracle của fixture và chương trình Java dự kiến**, không phải kết quả executor production đã persist. Khi sử dụng với hệ thật, chỉ xuất `trusted_evaluations=44` sau khi đã kiểm ledger/evidence/versions; nếu không, ghi MISSING/STALE đúng sự thật. Các action counts trong report là **quyết định mô phỏng**, chưa phải bằng chứng outbox/consumer đã apply.

## 19. Anti-pattern: kiến trúc nhìn đơn giản nhưng làm sai DQ

### 19.1. Trộn rule với action

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| `if(amount<=0) sendToDLQ(order)` ngay trong rule. | Rule có side effect, khó unit test/replay; policy thay đổi phải sửa code rule. | Rule trả FAIL; policy quyết định QUARANTINE; effect handler ghi DLQ. |
| Rule gửi email trên từng FAIL. | Retry khiến gửi trùng; mất incident grouping. | Versioned policy + idempotent outbox. |
| Rule gọi `System.exit` khi thấy record sai. | Một bad row làm chết worker và mất các checks khác. | Emit structured FAIL và isolate record. |
| Rule tự sửa amount/customer ID. | Mất source truth/lineage; dễ tạo false accuracy. | Owner remediation/source correction có approval. |
| Rule tự `Thread.sleep`/retry lookup. | Không kiểm deadline/concurrency, dễ retry storm. | Executor timeout/backoff/circuit breaker. |
| Rule class đọc policy severity từ global mutable variable. | Same rule/snapshot cho kết quả không reproducible. | Pure rule semantics; versioned policy riêng. |
| Rule trả `boolean` duy nhất. | Không có U/N/A/reason/evidence, dễ sai denominator. | Typed RuleDecision. |

### 19.2. Trộn lỗi dữ liệu với lỗi phép đo

| Anti-pattern | Sai ở đâu | Cách sửa |
| --- | --- | --- |
| `catch(Exception){return FAIL;}` | Network timeout thành data defect giả. | Executor error state, no rule result. |
| `catch(Exception){return PASS;}` | Lỗi hạ tầng bị che thành data sạch. | Hold/retry/alert measurement gap. |
| Java NPE thành `INVALID_CUSTOMER`. | Code bug không chứng minh dữ liệu sai. | PERMANENT_FAILURE + code owner. |
| Ref không sealed nhưng lookup âm tính → orphan FAIL. | False positive do CDC lag. | Rule U/REFERENCE_NOT_READY, snapshot pin. |
| Rule worker timeout nhưng COUNT(FAIL)=0 → PASS rate 100%. | Missing result không trong denominator. | Expected-instance LEFT JOIN results. |
| Receipt tồn tại nhưng version cũ vẫn tính. | P/F của rule/snapshot khác bị trộn. | Validate source/rule/ref/policy versions. |
| Status invalid khiến PAID amount cũng FAIL. | Không chứng minh applicability PAID. | STATUS FAIL + amount U. |
| Non-PAID amount âm làm PAID amount FAIL. | Rule bị áp ngoài population. | Verified N/A theo status contract. |
| N/A và U đều coi PASS. | Missing evidence làm tỷ lệ đẹp giả. | P/F applicable rate, báo U/N riêng. |
| Lấy `String.isBlank` mà nghĩ giống SQL `BTRIM`. | Unicode/tab semantics có thể khác. | Versioned normalization/conformance tests. |

### 19.3. Trộn deliveries với business logical grain

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mỗi `delivery_id` tạo một accepted order. | O04 replay làm tăng count/amount. | Stable logical key/revision canonicalization. |
| Dùng `order_id` đơn lẻ làm key. | Hai tenants/source cùng ID bị gộp sai. | Composite tenant/source/batch/event identity. |
| `DISTINCT` trên toàn row để dedup. | Correction n+1 khác payload có thể thành order mới, source conflict bị che. | Source revision guard và approval/provenance. |
| O12 không có row nên không kiểm. | Source completeness 100% giả trên arrived-only. | Independent verified expected manifest. |
| Xóa raw retry delivery để sạch dữ liệu. | Mất transport forensic evidence. | Raw ledger immutable, canonical current riêng. |
| Source correction overwrite cả old result. | Không thể tái lập historical DQ incident. | Append revisions, knowledge as-of, re-evaluate. |
| Một record FAIL hai rules → đếm hai bad rows. | Inflated count, RCA nhầm impact. | Distinct logical bad records và rule FAIL instances riêng. |

### 19.4. Trộn policy với execution

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Policy thử chạy lại rule nếu outcome FAIL. | Business defect không biến mất bằng retry. | Retry only technical failed evaluation. |
| Policy tự kiểm amount theo logic khác. | Rule và policy divergences, không có single source of semantics. | Policy tiêu thụ trusted receipts. |
| Một HARD U vẫn ACCEPT vì không thấy FAIL. | Chưa đủ bằng chứng đã phát thành trusted output. | HOLD_FOR_EVIDENCE khi hard U. |
| SOFT FAIL luôn quarantine. | Mọi lateness trở thành false hard action nếu không được phê duyệt. | Versioned severity map. |
| HARD FAIL che mọi lỗi mềm rồi bỏ trace. | RCA thiếu thông tin và trend sai. | Giữ tất cả rule receipts/secondary observations. |
| Policy dùng result của rule version cũ. | Có thể cho ACCEPT dù contract hiện tại FAIL. | Expected vs trusted version reconciliation. |
| Batch gate được giải quyết bằng accept 11 rows. | Missing expected source O12 vẫn bị bỏ qua. | Batch manifest gate riêng. |
| Waiver vô hạn không owner. | Cấp quyền PASS cho risk chưa xác minh. | Scoped approval, expiry, residual risk, audit. |
| Quarantine dùng raw payload làm metric label. | PII leak/cardinality blow-up. | Restricted evidence locator và bounded labels. |

### 19.5. Trộn retries với exactly-once effect

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| ACK mất → gửi alert/quarantine mới mọi attempt. | Duplicate business effects/incidents. | Idempotency key đủ scope + outbox/inbox. |
| `ON CONFLICT DO NOTHING` mà không so payload. | Conflicting decisions bị im lặng bỏ qua. | Assert equality hoặc conflict escalation. |
| Worker cũ commit sau generation mới. | Stale outcomes ghi đè authoritative current. | Lease/fencing + CAS version guard. |
| Transaction chỉ ghi decision, outbox riêng. | Crash giữa hai bước làm mất action event. | Transactional outbox/atomic commit. |
| Tin network delivery exactly once. | Consumer duplicate effects khi retry. | Exactly-once effect contract, dedup inbox. |
| Retry không deadline/backoff. | Quá tải reference/DB và trễ window. | Bounded retry + circuit breaker/hold/escalation. |
| Tăng throughput bằng cách bỏ result persistence. | No trusted result/coverage, publish giả. | Measurement contract first, benchmark end-to-end. |

### 19.6. Trường hợp đối nghịch: một record FAIL, executor vẫn thành công

```text
O05 input amount=-20:
  PAID_AMOUNT_POSITIVE -> FAIL
  rule execution        -> SUCCEEDED
  policy               -> QUARANTINE
  executor retry?       -> NO
  source remediation?   -> YES, via source owner
```

Nếu hệ thấy `state=SUCCEEDED` và gọi record PASS, đã trộn **execution state** với **data outcome**. Ngược lại, nếu hệ thấy FAIL và gọi executor thất bại, sẽ retry vô ích. Hai cột cần tồn tại độc lập ở database/metrics.

### 19.7. Trường hợp đối nghịch: data chưa rõ, executor vẫn thành công

```text
O11 status=UNKNOWN_CODE:
  STATUS_DOMAIN        -> FAIL
  PAID_AMOUNT_POSITIVE -> INSUFFICIENT_DATA
  both rule calls      -> SUCCEEDED
  policy               -> QUARANTINE (hard status FAIL)
  unknown count        -> 1, still visible
```

Một policy có thể quyết định action dù một dependent rule U, nhưng metric catalog vẫn giữ U để phản ánh evidence còn thiếu. Không tạo additional amount FAIL từ một status không nhận diện, và không đặt PAID amount N/A khi chưa chứng minh non-PAID.

### 19.8. Trường hợp đối nghịch: rule không chạy, chưa có data outcome

```text
CUSTOMER_EXISTS:
  reference call -> timeout
  execution      -> RETRYABLE_FAILURE
  decision       -> absent
  result ledger  -> MISSING_RESULT until recovered
  policy         -> HOLD/RETRY
```

Trạng thái này **khác** RuleDecision U: U là **một quyết định được checker tạo thành công** sau khi quan sát reference not-ready/insufficient evidence theo contract. Timeout trước khi checker quyết định là **không có trusted outcome**.

### 19.9. Trường hợp đối nghịch: source vắng nhưng không phải record FAIL

```text
source M1:
  expected O01..O12
  canonical arrived O01..O11

source manifest completeness -> FAIL (1 missing)
row-level rule results      -> only 11*4 eligible checks
batch publication           -> REJECT_PUBLICATION
```

Nếu fake một Order O12 toàn NULL rồi chạy các rule, hệ có thể tự tạo customer FAIL/status FAIL/timeliness U không có evidence. Điều đó làm sai incident counts, false positive rate và recovery semantics. Source missing có owner/protocol riêng.

## 20. Bài thực hành có đáp án

### Bài 1 — Chia một phương thức Java thành ba lớp

Cho pseudocode:

```java
void process(Order o) {
    if (o.amountVnd().signum() <= 0) {
        saveToQuarantine(o);
        emailOwner(o);
    } else {
        saveAccepted(o);
    }
}
```

**Yêu cầu:** tách rule, executor và policy; chỉ ra lỗi ở pseudocode.

**Đáp án:** Rule `PAID_AMOUNT_POSITIVE` cần trước tiên kiểm status/applicability và trả P/F/U/N/A kèm reason; không phải mọi amount âm đều FAIL (REFUNDED N/A). Executor nhận authoritative source revision/context, chạy rule, ghi execution receipt/expected check. Policy dựa trên trusted result + severity để QUARANTINE/HOLD/ACCEPT; effect handler ghi quarantine/alert/accepted cùng outbox/idempotency. Code mẫu có thể NPE khi amount NULL, không kiểm status, trộn side effects và làm email lặp khi retry.

### Bài 2 — Vì sao SUCCEEDED không đồng nghĩa PASS?

O05 là PAID amount -20, `PaidAmountRule` chạy bình thường và trả FAIL.

**Đáp án:** `execution_state=SUCCEEDED`, `data_outcome=FAIL`, `policy_action=QUARANTINE`. Không retry vì giá trị sai đã có evidence và chạy lại cùng input không tự sửa dữ liệu. Cần source owner remediation/correction. Nếu dashboard thống kê SUCCEEDED như PASS là lỗi định nghĩa measurement.

### Bài 3 — Tính bốn kết quả của paid-only rule

Trên 11 arrived orders: PAID có O01,O02,O03,O04,O05,O09; REFUNDED/CANCELLED/PENDING có O06,O07,O08,O10; O11 có UNKNOWN_CODE.

**Đáp án:** P=5 (O01,O02,O03,O04,O09), F=1 (O05), N/A=4 (O06,O07,O08,O10), U=1 (O11). Tỷ lệ PASS trong applicable confirmed =`5/(5+1)=83,33%`. Không tính `5/11` và không gán O11 là N/A khi chưa xác nhận status non-PAID.

### Bài 4 — Kết quả theo 44 expected rule instances

CUSTOMER_REQUIRED P9/F2, STATUS_DOMAIN P10/F1, PAID_AMOUNT_POSITIVE P5/F1/N4/U1, ARRIVAL_WITHIN_15M P9/F2.

**Đáp án:**

```text
P=9+10+5+9=33
F=2+1+1+2=6
U=1
N=4
P+F+U+N=44 = 11 arrived * 4 rules
```

Đây là **outcome oracle** nếu đủ 44 successful executions/verified receipts. Khi executor mới seed expected checks mà chưa chạy, actual trusted=0, MISSING_RESULT=44; không dùng oracle giả như results đã persist.

### Bài 5 — Số bản ghi sai không bằng số rule FAIL

O03 customer FAIL, O05 amount FAIL, O09 late FAIL, O10 customer+late FAIL, O11 status FAIL.

**Đáp án:** distinct bad logical orders=5 (O03,O05,O09,O10,O11), total rule FAIL instances=6. O10 có hai FAIL nhưng chỉ một record. Dùng set of composite logical keys có ít nhất một FAIL; giữ individual rule violations để RCA.

### Bài 6 — Status invalid và rule conditional

O11 status UNKNOWN_CODE, amount 120 VND. STATUS_DOMAIN chạy SUCCESS và trả FAIL; PAID_AMOUNT_POSITIVE cũng chạy SUCCESS.

**Đáp án:** amount rule phải trả **INSUFFICIENT_DATA/STATUS_UNKNOWN_FOR_PAID_RULE**, không FAIL vì amount 120 và cũng không N/A. Policy ưu tiên status HARD FAIL → QUARANTINE, nhưng vẫn báo paid-only U=1. Đây là một record lỗi đã xác minh và một dependent rule chưa quyết định được applicability.

### Bài 7 — Tính các action theo policy

HARD rules: customer/status/paidAmount; SOFT: timeliness. Rule execution đủ 44 trusted results.

**Đáp án:** QUARANTINE=4 (O03,O05,O10,O11), ACCEPT_WITH_ALERT=1 (O09), ACCEPT=6 (O01,O02,O04,O06,O07,O08), HOLD=0, RETRY=0. Tổng `4+1+6=11`. O10 vẫn có late observation dù action chính là quarantine; không đếm thêm một record.

### Bài 8 — Nguồn thiếu bản ghi O12

Manifest verified M1 có O01..O12, canonical chỉ có O01..O11; mọi 44 rule evaluations trên arrived records đều SUCCEEDED.

**Đáp án:** source arrival completeness `11/12≈91,67%`, missing expected key=O12. Measurement coverage trên arrived `44/44=100%`. Theo policy threshold 100% source, batch `REJECT_PUBLICATION`. Không tạo 4 row-level FAIL cho O12 vì chưa có source row. Hai loại coverage tách rời.

### Bài 9 — Duplicate delivery làm sai amount

O04 amount 80 được giao hai lần, nhưng chỉ có một business logical event.

**Đáp án:** canonical amount sum=870 VND, raw delivery amount sum=`870+80=950 VND`. Raw count=12 deliveries, canonical=11 orders, expected=12 keys; ba số không thể tráo. Không xóa raw retry khỏi forensic ledger; canonicalizer dedup bằng tenant/source/batch/order ID và source revision.

### Bài 10 — Một source key/revision có payload khác

Hai deliveries cho O04 revision 1 nhưng amount một bản 80, bản kia 180; cùng stable key.

**Đáp án:** đây là **same-revision payload conflict** (hoặc source provenance bất thường), không tự chọn bản “đến sau” hay `MAX(amount)`. Canonicalizer demo sẽ từ chối vì `existing.equals(o)==false`. Production quarantine evidence, verify signatures/source authority, escalate producer. Nếu thực sự có revision 2 được approved, xử lý correction protocol/version guard, không gộp như duplicate transport.

### Bài 11 — Lookup customer registry timeout

Customer C09 có ID hợp lệ về định dạng. Rule `CUSTOMER_EXISTS` cần reference snapshot nhưng API bị timeout trước khi có kết quả.

**Đáp án:** executor `RETRYABLE_FAILURE`, `RuleDecision=null`, result inventory chưa có trusted decision; retry có budget. Không gán FAIL/ORPHAN vì thiếu evidence. Nếu registry đã verified và trả lookup negative cho C09 thì rule có thể FAIL; nếu CDC chưa sealed thì rule U; ba trường hợp khác nhau.

### Bài 12 — Reference chưa sealed nhưng executor vẫn chạy

Checker kiểm `CustomerExists`, nhận verified metadata rằng reference partition chưa sealed, không gặp exception.

**Đáp án:** executor **SUCCEEDED**, data outcome **INSUFFICIENT_DATA/REFERENCE_NOT_READY**. Policy HOLD nếu rule hard, có recheck trigger khi snapshot sealed. Không gọi MISSING_RESULT vì checker đã trả một trusted U có evidence về readiness. Nếu worker không ghi kết quả sau khi gọi, collection ledger vẫn có thể báo MISSING_RESULT.

### Bài 13 — Worker thiếu một receipt trong 44 expected checks

Đã ghi 43 trusted results, một rule check chưa có result tại cutoff.

**Đáp án:** evaluator coverage `43/44≈97,73%`; missing=1. Chưa được báo measurement-complete, kể cả 43 results có 0 FAIL. Policy HOLD/RETRY mandatory evaluation và operator alert theo deadline. Không tự điền missing = FAIL, U hoặc N/A; chúng là **quality outcomes**, còn MISSING là **collection state**.

### Bài 14 — Receipt của version cũ

Expected `rule_set_version=rules-v1, PAID_AMOUNT_POSITIVE ruleVersion=1`; storage có kết quả cũ ruleVersion=0 cho O05.

**Đáp án:** result **STALE_RESULT/VERSION_MISMATCH** đối với check expected rule1, không cộng vào PASS/FAIL numerator. Re-evaluate source snapshot và rule1, giữ old result để audit. A query JOIN theo order ID và rule ID mà bỏ ruleVersion có thể báo coverage giả 100%.

### Bài 15 — Retry sau commit, ACK bị mất

Worker đã commit QUARANTINE O05 và outbox, sau đó crash trước khi nhận ACK, rồi chạy lại.

**Đáp án:** retry dùng same idempotency scope/key; đọc hoặc insert no-op **sau khi kiểm existing payload khớp**, không tạo quarantine effect mới. Outbox/inbox dedup tiếp tục bảo vệ consumer. Nếu cùng key nhưng action/evidence khác, báo conflict hoặc tạo decision generation mới đúng protocol; không dùng `ON CONFLICT DO NOTHING` để che dữ liệu mâu thuẫn.

### Bài 16 — So `String.isBlank()` và PostgreSQL `BTRIM`

Java `isBlank()` và SQL `BTRIM(customer_id)=''` được dùng cho cùng required-field rule. Một source gửi customer ID chỉ gồm tab hoặc Unicode whitespace.

**Đáp án:** hai phép chuẩn hóa **không được mặc định tương đương**. PostgreSQL `BTRIM` mặc định xóa space, Java `isBlank()` theo Unicode whitespace JDK; kết quả có thể khác với tab/một số Unicode characters. Phải có normalization contract/version, edge-case fixtures và conformance tests; không đổi rule Java mà chưa re-evaluate metric/rule version.

### Bài 17 — Sửa source amount của O05

Source owner approved correction O05 amount -20→+20 ở revision 2, các fields khác giữ nguyên.

**Đáp án:** canonical current amount sum `870→910 VND`, PAID sum `560→600 VND`; paidAmount P5→6, F1→0; distinct bad orders 5→4, rule FAIL instances 6→5; logical arrived vẫn 11, source missing O12 vẫn 1. Policy O05 có thể chuyển QUARANTINE→ACCEPT trong **generation mới**, sau khi re-evaluate/retract and consumer apply; không overwrite old incident.

### Bài 18 — Mandatory rule SOFT có nghĩa gì?

Rule timeliness là SOFT (late có thể ACCEPT_WITH_ALERT) nhưng mandatory evaluation=true. Worker timeout trên timeliness O09.

**Đáp án:** SOFT nghĩa một **trusted FAIL** có thể không chặn sử dụng record. Mandatory nghĩa **phải có trusted result** hoặc trạng thái thiếu được xử lý; timeout làm check thiếu, nên HOLD/RETRY evaluation theo policy. Không biến “soft” thành quyền bỏ qua worker receipt; không cho ACCEPT chỉ vì chưa thấy FAIL.

### Bài 19 — Xác định tình huống cần block/quarantine/alert

Một data product có 2 partitions: p0 đã đủ, có 3 hard FAIL; p1 expected 500 keys nhưng chỉ nhận 450. Rule evaluator cho p1 đã đánh giá đủ trên 450 arrivals, có 20 soft late FAIL. Business gate yêu cầu 100% expected source và không hard FAIL chưa khắc phục.

**Đáp án:** p0 hard-Failing records cần QUARANTINE và issue source owner. p1 late-only records có thể ACCEPT_WITH_ALERT theo policy row-level, nhưng p1 source missing=50 nên product-level **REJECT_PUBLICATION/HOLD**. Executor may be complete trên 450 arrived rows, không chứng minh expected500 đã đầy đủ. Không tắt source gate để dùng 450 rows còn lại như data product đã complete.

### Bài 20 — Thiết kế Java DATA_QUALITY engine sản xuất theo ba lớp

Một hệ có hàng trăm source, PostgreSQL, Java 17, Kafka at-least-once, reference CDC, batch/stream, source corrections và cần báo cáo sáu chiều. Hãy đề xuất thiết kế và điều kiện kiểm nhận.

**Đáp án theo thứ tự thực thi:**

1. **Rule catalog:** rule ID/version/dimension, target grain, applicability, thresholds/units, reason codes và owner.
2. **Immutable inputs:** stable tenant/source/batch/event/revision, source/ref snapshot IDs, as-of cutoff và evidence digests.
3. **Source inventory:** verified expected key/window manifests, expected rule-instance catalog riêng.
4. **Canonical layer:** raw attempts audit, dedup replay, same-revision conflict, authoritative source correction protocol.
5. **Pure rule functions:** P/F/U/verified N/A; không chứa side effects, retry hoặc source write.
6. **Executor orchestration:** attempt ID, error classification, bounded concurrency/backoff, snapshot pin, fencing and idempotent receipts.
7. **Result ledger:** trusted outcome chỉ khi execution SUCCEEDED và context/version khớp; MISSING/STALE/conflict ở reconciliation.
8. **Policy layer:** versioned HARD/SOFT/gates, precedence, record/partition/batch scopes, waiver approval/expiration.
9. **Effect handler:** atomic decision+outbox, quarantine/alerts, inbox dedup và exactly-once **effect**.
10. **Six dimensions:** completeness/validity/timeliness cùng independent accuracy/consistency/uniqueness evidence.
11. **Metrics:** P/F/U/N/A/M, unique bad logical records, rule FAIL instances, source expected/arrived, no empty-denominator PASS.
12. **Batch/stream:** source manifests + event-time/first arrival, watermark/late correction, retraction and revisioned snapshots.
13. **Conformance tests:** Java/SQL fixture equal, NULL/Unicode/status unknown/amount boundaries, dependency outage, missing results, replay and correction.
14. **Operations:** independent heartbeat, owner-driven remediation, end-to-end consumer applied proof, SLO, privacy, RCA, canary/rollback.

**Cốt lõi:** Rule nói **điều dữ liệu chứng minh**, executor nói **phép đo đã chạy và có bằng chứng tới đâu**, policy nói **được phép hành động gì**. Giữ ba câu hỏi độc lập khiến DATA_QUALITY có thể kiểm thử, mở rộng, phục hồi và giải trình mà không làm sai dữ liệu vì lỗi kỹ thuật.

## 21. Checklist triển khai và bảy nguyên tắc ghi nhớ

### 21.1. Contract đầu vào và quy tắc

- [ ] Xác định tenant/source/batch/window/business event grain và source revision.
- [ ] Tách raw delivery ID khỏi logical event/effect key.
- [ ] Có verified expected source manifest/keyspace độc lập với arrived records.
- [ ] Source snapshot/as-of cutoff, schema/version, producer epoch và correction policy rõ.
- [ ] Rule catalog có unique rule ID/version, dimension, owner, applicability và target population.
- [ ] Rule xác định required/optional/conditional fields đúng business contract.
- [ ] Rule outputs có typed P/F/U/N/A, reasonCode, evidenceRef và version.
- [ ] N/A chỉ khi có verified applicability exclusion, không dùng cho missing reference mặc định.
- [ ] U được giữ khi reference/as-of/condition chưa đủ bằng chứng.
- [ ] Rule không tự retry, commit, quarantine, gửi alert hay sửa source.
- [ ] Rule money dùng BigDecimal/currency-unit semantics, không dùng double.
- [ ] Normalization policy SQL/Java có version, kiểm NULL/blank/Unicode conformance.
- [ ] Không dùng required-field validity để tuyên bố independent financial accuracy.
- [ ] Referential/accuracy rules pin verified reference/truth snapshot đúng as-of.
- [ ] Source events thiếu hẳn không bị tạo thành row data FAIL giả.

### 21.2. Executor, attempts và bộ kết quả

- [ ] Executor dùng expected-rule-instance inventory từ catalog + canonical source scope.
- [ ] Phân biệt mandatory measurement coverage với HARD business quality gate.
- [ ] Một rule instance có stable evaluation key đủ source/rule/ref/version context.
- [ ] Execution state SUCCEEDED khác data outcome PASS.
- [ ] Retryable/transient failure không được ghi thành data FAIL/PASS.
- [ ] Permanent code/config failure có error class/owner và không retry vô hạn.
- [ ] Lỗi parser/schema được phân loại theo provenance: data defect hay execution error.
- [ ] Rule trả null hoặc exception được ghi execution error, không tự tạo PASS.
- [ ] Retry có deadline, budget, jitter, backoff và circuit breaker.
- [ ] Executor có bounded concurrency, queue backpressure và resource limits.
- [ ] Worker task có claim/lease/fencing để tránh stale commit sau failover.
- [ ] Result receipts lưu run/attempt IDs, source/rule/ref versions và evidence.
- [ ] Trusted result chỉ được tính khi đúng expected check và mọi version khớp.
- [ ] Expected-vs-actual reconciliation phát MISSING_RESULT nếu worker không ghi kết quả.
- [ ] STALE_RESULT/DUPLICATE_CONFLICT có status riêng, không gộp vào outcome.
- [ ] Mỗi logical evaluation chỉ có một authoritative trusted result cho một generation.
- [ ] Không cho 0 actual FAIL do collector chết thành 100% data quality PASS.

### 21.3. Policy, side effects và chất lượng sản phẩm

- [ ] Policy có ID/version và owner phê duyệt HARD/SOFT, thresholds, gating.
- [ ] Policy chỉ tiêu thụ trusted outcomes, không viết lại rule semantics.
- [ ] Hard FAIL → quarantine theo policy; hard U → hold khi không có hard FAIL.
- [ ] Soft FAIL → alert/accept chỉ khi policy cho phép.
- [ ] Soft U không bị bỏ qua im lặng nếu measurement rule mandatory.
- [ ] Missing/STALE mandatory results làm run incomplete, có retry/hold/escalation.
- [ ] Primary action và secondary rule observations được lưu tách biệt.
- [ ] Record-level action không được thay batch source completeness gate.
- [ ] Source manifest completeness có numerator/denominator/cutoff và quality outcome.
- [ ] Waiver/override có scope, owner, approval, expiry và residual risk.
- [ ] Quarantine giữ source evidence, issue owner/retention/recheck, không xóa raw.
- [ ] Policy decision+outbox được commit atomically/idempotently.
- [ ] `ON CONFLICT DO NOTHING` được kèm kiểm identical payload, không che conflict.
- [ ] Consumer inbox/dedup và applied-generation proof tránh duplicate business effects.
- [ ] Không hứa exactly-once network delivery; định nghĩa exactly-once effect.
- [ ] Historical source/data/measurement failures và corrected revisions cùng được audit.
- [ ] Policy không đánh ACCEPT nếu accepted set phụ thuộc source hoặc mandatory results còn thiếu.

### 21.4. Chỉ số, giám sát và governance

- [ ] Báo P/F/U/N/A/MISSING/STALE và rule dimensions/grain riêng.
- [ ] Conditional pass share dùng P/(P+F) trên applicable trusted results.
- [ ] Denominator 0 hoặc source/ref unknown → NOT_ESTIMABLE/U, không 100%.
- [ ] Đếm distinct bad logical records khác số rule FAIL instances.
- [ ] Raw delivery sum/count khác canonical business effects và source expected counts.
- [ ] Tách số rule attempts, successful executions và trusted persisted results.
- [ ] Source completeness và evaluator coverage có hai mẫu số độc lập.
- [ ] DQ score ghi dimensions NOT_MEASURED và missing external truth, không giả verified.
- [ ] Independent monitor phát hiện expected windows/metric runs/receipts vắng hẳn.
- [ ] Source/ref U và missing results có age, owner và recheck deadlines.
- [ ] Dashboards không dùng event/customer IDs hoặc raw PII làm high-cardinality labels.
- [ ] Evidence/provenance có ACL, retention, lineages và approved audit access.
- [ ] Source correction re-evaluate đúng rules, metric revision và consumer effects.
- [ ] Không xóa historical lateness/source-missing SLA breach khi backfill.
- [ ] Có root-cause review và regression tests từ những sự cố đã xác nhận.

### 21.5. Testing, performance và rollout

- [ ] Unit tests cho từng rule P/F/U/N/A, applicability, NULL/blank/boundary.
- [ ] Executor tests cho success/transient/permanent/null result/missing/stale.
- [ ] Policy tests cho HARD/SOFT precedence và mixed failures.
- [ ] SQL-Java conformance dùng cùng fixture/source/catalog version.
- [ ] Source expected key set được kiểm cả missing/unexpected, không chỉ count totals.
- [ ] Có replay test O04 và source correction n+1 không tạo logical order mới.
- [ ] Có exact assertions 12 expected/11 arrived/12 raw/44 rule instances.
- [ ] Có assertions P33/F6/U1/N4, 5 bad orders, 6 failures và action 6/1/4.
- [ ] Retry sau committed result/outbox/consumer ACK loss không nhân effect.
- [ ] Hai receipts cùng key khác payload được báo conflict, không last-writer wins.
- [ ] Test all-source-missing partition và evaluator no-results scenario.
- [ ] Đo p50/p95/p99, CPU/heap/GC, queue/reference QPS và temp/memory under load.
- [ ] Scale benchmark không bỏ rule khó, U/MISSING hoặc source coverage để nhanh hơn.
- [ ] Có canary/shadow, source/consumer reconciliation và rollback/reopen plan.
- [ ] Chỉ đóng incident khi source, measurement, policy và consumer đủ evidence.

### 21.6. Bảy nguyên tắc cuối

1. **Rule là sự thật phép kiểm, không phải hành động.** Nó xác định applicability và trả PASS/FAIL/U/N/A cùng reason, không quarantine, email hay retry.
2. **Executor có thể thành công khi phát hiện dữ liệu sai.** `SUCCEEDED + FAIL` là trường hợp bình thường; `RETRYABLE_FAILURE + no outcome` là lỗi kỹ thuật, không tự là data FAIL.
3. **Policy quyết định theo mức độ ảnh hưởng đã được duyệt.** HARD/SOFT, action precedence, waiver và publication gate phải có version và chủ sở hữu.
4. **Nguồn vắng hoặc rule không chạy không có outcome row.** Expected manifests và expected rule-instance inventories độc lập giúp thấy O12 missing và MISSING_RESULT ngay cả khi table actual rỗng.
5. **Một delivery không đồng nghĩa một business event, một FAIL không đồng nghĩa một bad row mới.** Bảo toàn composite key, revisions, dedup, unique bad records và failure-instance metrics.
6. **Retry, correction và side effects cần idempotency và audit.** Atomic decisions/outbox/inbox, source revision guards, metric generations và consumer checkpoints ngăn trùng tác động hoặc xóa sự cố lịch sử.
7. Với **DATA_QUALITY**, tách ba lớp giúp triển khai và giám sát đồng thời **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** bằng Java/SQL một cách có thể kiểm thử, giải thích và phục hồi. **Một pipeline “chạy xong” chỉ đáng tin khi cả dữ liệu, phép đo và hành động đã được đối soát đúng phạm vi, phiên bản và bằng chứng.**
