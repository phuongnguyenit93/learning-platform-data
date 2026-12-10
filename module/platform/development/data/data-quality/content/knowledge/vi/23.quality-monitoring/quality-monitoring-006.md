# Phát hiện lỗi của chính hệ thống kiểm tra chất lượng

Một dashboard báo **100% đơn hàng đạt kiểm tra** không nhất thiết có nghĩa dữ liệu đã tốt lên. Có thể job không còn đọc được partition lỗi; rule kiểm tiền bị tắt; kết quả `UNKNOWN` bị biến thành `PASS`; bộ đếm chỉ tăng khi có kết quả; hoặc hệ thống giám sát đang lấy cùng một nguồn sai để tự chứng minh mình đúng. Khi đó chính **hệ thống kiểm tra chất lượng dữ liệu** là một điểm lỗi cần giám sát.

Bài **“Phát hiện lỗi của chính hệ thống kiểm tra chất lượng”** thuộc chương **Giám sát chất lượng** trong module **DATA_QUALITY**. Mục tiêu là xây lớp kiểm soát đủ độc lập để trả lời: **bộ kiểm tra có chạy không, có kiểm đủ dữ liệu và đủ rule không, có ra quyết định đúng trên ca biết trước kết quả không, có phát hành đúng snapshot không, và cảnh báo có tới người xử lý không?**

Đây là bài **monitoring the monitor**: theo dõi health, coverage, correctness, freshness, lineage, output delivery và khả năng phản ứng của chính bộ kiểm tra. Chúng ta dùng **canary/golden records**, đối chiếu số đánh giá kỳ vọng với số kết quả thực, kiểm **false PASS**, **false FAIL**, bản ghi đánh giá trùng, missing rule, kết quả stale và sự lệch giữa các tầng đếm. Bài có ví dụ **PostgreSQL** và **Java 17** cùng bộ chứng cứ, bài tập có lời giải và runbook triển khai.

Phạm vi DATA_QUALITY không dừng ở kiểm định dạng: dữ liệu cần được đánh giá theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Nếu bộ kiểm tra bị lỗi, mọi kết luận về các chiều ấy đều có thể sai, dù dashboard vẫn “xanh”.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **quality checker** cũng là hệ thống phần mềm/dữ liệu cần giám sát.
2. Phân biệt **chất lượng dữ liệu nguồn** với **độ tin cậy của phép đo chất lượng**.
3. Phân loại **checker stopped, missing input, rule not evaluated, silent PASS, false rejection, duplicate evaluation, stale baseline, version mismatch** và **lost alert**.
4. Thiết kế contract của một evaluation event có `source_record_id`, `rule_id`, `run_id`, `policy_version`, `outcome` và dấu vết input.
5. Thiết lập **expected evaluations** theo manifest độc lập, tính coverage, missing pairs, duplicate rows và freshness.
6. Dùng **positive canary** bắt false FAIL và **negative canary** bắt false PASS.
7. Tính confusion matrix cho checker trên tập golden có ground truth được duyệt.
8. Tách **DQ pass rate của source** khỏi **độ nhạy phát hiện lỗi** và **độ phủ phép kiểm**.
9. Tránh circular validation, khi monitor dùng chính output checker làm oracle.
10. Viết SQL PostgreSQL mô phỏng **8 canary × 2 required rules = 16 expected checks**, có lỗi giả lập.
11. Viết Java 17 đối soát cùng canary, phát hiện missing/duplicate/false PASS và assert healthy run.
12. Phát hiện sai lệch giữa **ingestion, scheduler, evaluator, persistence, dashboard và alerting**.
13. Thiết kế SLI/SLO và ngưỡng cảnh báo có đủ sample size, timeframe và severity.
14. Đề xuất fail-closed/hold/provisional publication khi không thể xác nhận checker đang khỏe.
15. Xây shadow evaluation, golden replay, mutation/chaos testing cho rule engine.
16. Có runbook triage, khôi phục, revalidate và restate downstream.
17. Phân biệt **0 lỗi thật** với **0 lỗi được phát hiện**.

## 2. Hai câu hỏi độc lập: dữ liệu tốt hay người đo đang khỏe?

Giả sử hệ thống báo:

~~~text
orders_processed = 100000
quality_findings = 0
quality_pass_rate = 100.00%
job_status = SUCCESS
~~~

Những số liệu này chưa đủ để kết luận dữ liệu đúng. Cần kiểm:

- **100.000 records có bằng tổng phải nhận theo manifest/offset không?**
- **Mỗi record được kiểm đủ rule bắt buộc hay chỉ một rule chạy?**
- **Job thành công có nghĩa đã ghi/publish đủ evaluations không?**
- **Có bị lọc mất dữ liệu khó kiểm hoặc nhầm partition/timezone không?**
- **Kết quả được tạo bởi policy, SQL/Java engine, config và reference snapshot nào?**
- **Golden record cố ý sai có bị checker bắt không?**
- **Có exception bị nuốt, dead-letter, timeout hoặc UNKNOWN outcomes không?**
- **Alert đã đến được nơi nhận và có chủ sở hữu chưa?**

| Nhóm số đo | Câu hỏi | Ví dụ |
|---|---|---|
| **Source DQ** | Dữ liệu nguồn đạt không? | 98% order validity |
| **Evaluation coverage** | Có kiểm đủ điều phải kiểm? | 99,8% required record-rule pairs |
| **Checker correctness** | Trên ca biết đáp án, quyết định đúng không? | 100% negative canaries được phát hiện |
| **Operational health** | Job/process/store chạy kịp không? | Checkpoint lag, exception rate |
| **Publication integrity** | Downstream nhận đúng quyết định không? | Sink counts, outbox ACK |
| **Alert reliability** | Cảnh báo kích hoạt/đến owner không? | Synthetic alert delivery test |

**Chỉ số DQ của source không thay thế cho chỉ số health của checker.** Một checker treo hoàn toàn vẫn có thể hiển thị dashboard cũ tỷ lệ PASS cao; đó là **kết quả stale**, không phải thành công mới.

## 3. Bản đồ các nơi checker có thể hỏng

~~~mermaid
flowchart TD
  A["Source data + independent manifest"] --> B["Ingestion + raw store"]
  B --> C["Scheduler / window / snapshot"]
  C --> D["Rule catalog + config + reference snapshots"]
  D --> E["Evaluator SQL / Java"]
  E --> F["Evaluation events + findings"]
  F --> G["Quality metrics / dashboard"]
  G --> H["Alerts / owners / action"]
  I["Synthetic canary + golden oracle"] --> E
  I --> J["Independent reconciliation"]
  A --> J
  C --> J
  D --> J
  F --> J
  H --> J
  J --> K{"Self-monitor health gate"}
  K -- "Degraded" --> L["Hold publish / incident / revalidate"]
  K -- "Verified" --> M["Allow policy-based publication"]
~~~

Các failure mode điển hình:

| Vị trí | Lỗi của hệ thống kiểm tra | Tín hiệu phát hiện mạnh |
|---|---|---|
| Ingestion | Bỏ qua file/partition lỗi | Manifest count/checksum/offset lệch |
| Scheduler | Bỏ kỳ hoặc chạy lại không idempotent | Missing heartbeat, run-gap, duplicate run |
| Rule catalog | Rule quan trọng bị disable | Expected manifest rules vs loaded rules |
| Schema/parse | CAST làm mất malformed records | Raw vs parsed vs quarantined counts |
| Evaluator | Predicate đảo, NULL semantics sai | Golden positive/negative canaries |
| Reference | Master snapshot cũ/outage | Reference age, snapshot ID, UNKNOWN |
| Persistence | Sink mất/nhân evaluation rows | Expected key reconciliation, duplicates |
| Aggregation | Sai mẫu số hoặc gộp UNKNOWN thành PASS | Independent ledger recomputation |
| Dashboard | Cache cũ, nhầm timezone/cohort | Data timestamp, as-of, independent query |
| Alerting | Alert route im lặng hoặc bị suppress | Synthetic alert probe + ACK |
| Remediation | Bỏ backlog, sửa raw không dấu vết | Audit, quarantine age, replay |

## 4. Rule outcome và run health là hai trục khác nhau

Một kết quả `PASS` chỉ có giá trị nếu **rule thực sự chạy với đủ input, đúng snapshot và đúng policy**.

**Trục rule outcome:** `PASS`, `FAIL`, `UNKNOWN`, `NOT_EVALUATED`, `NOT_APPLICABLE`.

**Trục evaluation pipeline:** `SCHEDULED`, `STARTED`, `COMPLETED`, `PARTIAL`, `TIMED_OUT`, `FAILED`, `STALE`.

| Tình huống | Rule outcome | Pipeline status | Lý do |
|---|---|---|---|
| Amount -10, checker phát hiện | FAIL | COMPLETED | Có chứng cứ vi phạm |
| Amount 100, checker chạy đủ | PASS | COMPLETED | Rule đủ tiền đề |
| Master dữ liệu unavailable | UNKNOWN | PARTIAL/COMPLETED | Chưa có sự thật tham chiếu |
| JSON root lỗi, rule con không thể chạy | NOT_EVALUATED | PARTIAL | Không có parent hợp lệ |
| Rule không áp dụng cho loại event | NOT_APPLICABLE | COMPLETED | Khác missing check |
| Job chết trước khi ghi outcome | Không có evaluation row | FAILED/TIMED_OUT | Missing pair |
| Cache chỉ còn kết quả kỳ trước | Kết quả cũ | STALE | Không chứng minh kỳ hiện tại |

**Không tự đặt `PASS` khi gặp NULL hoặc không tìm thấy result.** Muốn xác nhận PASS cần event có outcome, rule ID hợp lệ, run ID, policy version và evidence đúng. Kết quả khác snapshot không được cộng vào kỳ hiện tại.

### 4.1. Hợp đồng evaluation event tối thiểu

~~~text
evaluation_id
run_id
source_system, tenant_id
source_record_id
input_snapshot_id, input_hash
entity_grain, entity_key
rule_id, rule_policy_version, rule_config_hash
required_applicable
outcome, reason_code, evidence_ref
evaluated_at, published_at
engine_build_id
reference_snapshot_id
~~~

Một **logical required-check key** có thể là:

\[
K=(\mathrm{runId},\mathrm{sourceRecordId},
\mathrm{entityKey},\mathrm{ruleId},\mathrm{policyVersion}).
\]

Nếu có hai emissions cho cùng key do retry, phải phát hiện **idempotent duplicate** hoặc **conflicting results**; không đếm thành hai required checks. Với correction/revalidation, cần đổi run ID/snapshot/evaluation version minh bạch.

## 5. Bốn lớp bằng chứng tương đối độc lập

### 5.1. Independent input control

Đối chiếu với **source manifest, broker offsets, raw immutable store hoặc CDC high-watermark**, không lấy expected record count từ chính checker. Nếu source công bố 20.000 IDs nhưng checker nhận 19.500, tỷ lệ PASS trên 19.500 **không đo đủ completeness của quá trình kiểm**. Các bản chưa thấy không tự động PASS hoặc FAIL business rule; trạng thái là **UNOBSERVED**.

### 5.2. Golden oracle/canary

Tạo dữ liệu **biết trước kết quả** và cho đi qua **cùng validation path**:

- **Positive canary:** giá trị hợp lệ, dự kiến PASS; FAIL là false rejection/contract drift.
- **Negative canary:** cố ý vi phạm rule, dự kiến FAIL; PASS là **false PASS** nguy hiểm.
- **Boundary canary:** zero, NULL, empty array, decimals/large integers, timezone.
- **Unknown canary:** mô phỏng reference unavailable, dự kiến UNKNOWN chứ không phải PASS.
- **N/A canary:** rule không áp dụng, dự kiến NOT_APPLICABLE.

Oracle cần đến từ **golden fixtures được review độc lập**. Nếu cùng thư viện validator bị lỗi được dùng để sinh expected, checker và tester có thể **cùng sai mà không báo**.

### 5.3. Shadow/second implementation

Chạy một phép kiểm độc lập trên sample hoặc partition, ví dụ **PostgreSQL đối chiếu Java**, rồi so `entity,rule,outcome,evidence` theo cùng input snapshot/policy/as-of. Shadow không phải truth tuyệt đối: hai engine đọc cùng input đã mất partition vẫn có thể đồng thuận sai. Vì vậy cần **source manifest khác đường**.

### 5.4. Kiểm luôn đường cảnh báo

Một rule phát hiện lỗi mà notification không đến owner cũng là failure. Dùng **synthetic alert probe** có nhãn, kiểm `fired_at → delivered_at → acknowledged_at` tại kênh thử/cho phép; không spam kênh khẩn cấp hay tạo side effect. Monitor **mute/silence TTL**, escalation và chủ sở hữu của lệnh silence.


## 6. Bộ canary xuyên suốt: 8 records × 2 rules

Đây là **canary giả lập có oracle độc lập**, không phải đơn hàng production thật. Canary dùng để đo **khả năng phát hiện của checker** và **sự đầy đủ của evaluation pipeline**; tuyệt đối không đưa vào dữ liệu tài chính, customer analytics hoặc KPI chất lượng dữ liệu thật.

Hai required rules trong policy `CANARY-DQ-V1`:

- `CUSTOMER_PRESENT`: `customer_id` phải **khác SQL NULL, không rỗng và không chỉ có khoảng trắng**.
- `AMOUNT_NONNEG`: `amount_vnd` phải **khác NULL và lớn hơn hoặc bằng 0**. VND là đồng tiền; **0 hợp lệ**.

Mỗi canary phải có **đúng một kết quả cho mỗi rule** ở **một run**:

\[
E_{\mathrm{expected}} =
8\ \mathrm{canaries}\times2\ \mathrm{rules}
=\boxed{16\ \mathrm{required\ pairs}}.
\]

### 6.1. Canary inputs và golden expectations

| Canary | customer_id | amount_vnd | Expected CUSTOMER_PRESENT | Expected AMOUNT_NONNEG |
|---|---|---:|---|---|
| **a01** | C001 | 100 | PASS | PASS |
| **a02** | NULL | 50 | **FAIL** | PASS |
| **a03** | C003 | -10 | PASS | **FAIL** |
| **a04** | C004 | 75 | PASS | PASS |
| **a05** | C005 | 0 | PASS | PASS |
| **a06** | NULL | -5 | **FAIL** | **FAIL** |
| **a07** | C007 | 10 | PASS | PASS |
| **a08** | C008 | 20 | PASS | PASS |
| **Tổng** | 8 canaries | | **6 PASS / 2 FAIL** | **6 PASS / 2 FAIL** |

Oracle có **12 expected PASS** và **4 expected FAIL** trên 16 cặp. Đây là **nhãn của synthetic fixtures**, không phải tỷ lệ chất lượng dữ liệu production.

### 6.2. Checker `run-bad` phát ra những gì?

| Canary | CUSTOMER_PRESENT emitted | AMOUNT_NONNEG emitted | Sai khác với oracle |
|---|---|---|---|
| a01 | PASS | PASS | Đúng |
| a02 | **PASS** | PASS | **False PASS** ở CUSTOMER_PRESENT |
| a03 | PASS | FAIL | Đúng |
| a04 | PASS | PASS | Đúng |
| a05 | PASS | PASS | Đúng |
| a06 | FAIL | **PASS** | **False PASS** ở AMOUNT_NONNEG |
| a07 | PASS | **Không có evaluation** | **Missing required pair** |
| a08 | PASS | **PASS, PASS** | **Duplicate emission cùng key** |

Như vậy:

- **16 emitted rows** — superficially bằng 16 required checks.
- Nhưng chỉ **15 unique (canary,rule) pairs**.
- Có **1 missing pair**: `(a07,AMOUNT_NONNEG)`.
- Có **1 duplicate group và 1 extra row**: `(a08,AMOUNT_NONNEG)`.
- Có **2 false PASS** so với oracle: `(a02,CUSTOMER_PRESENT)` và `(a06,AMOUNT_NONNEG)`.
- Có **0 false FAIL** trong các pair đã đánh giá.
- Có **2 actual violation detections** trên **4 negative oracle cases**.

**Bẫy trung tâm:** `COUNT(emitted)=COUNT(expected)=16` **không chứng minh coverage 100%**, vì một emission thừa có thể bù cho một evaluation thiếu. Phải so **tập logical expected keys với actual keys**, rồi kiểm uniqueness/idempotency.

## 7. Các công thức giám sát checker

### 7.1. Độ phủ theo khóa thay vì số row

\[
\mathrm{PairCoverage}
=\frac{\#\mathrm{expectedPairsWithAtLeastOneResult}}
{\#\mathrm{expectedPairs}}
=\frac{15}{16}
=\boxed{93{,}75\%}.
\]

\[
\mathrm{MissingPairs}=16-15=\boxed{1}.
\]

\[
\mathrm{DuplicateExtraRows}=
\sum_{k\in\mathrm{ObservedKeys}}\max(n_k-1,0)=\boxed{1}.
\]

Ở bộ mẫu này, số emitted rows=16 và unique pairs=15, nên hiệu bằng 1. **Không dùng `COUNT(rows)-COUNT(expected)` làm số duplicate tổng quát**: một missing pair và một duplicate extra có thể triệt tiêu khi lấy hiệu đó.

### 7.2. Confusion matrix: coi lỗi cần phát hiện là positive class

| Oracle / Checker | Checker FAIL | Checker PASS | Missing |
|---|---:|---:|---:|
| **Oracle FAIL** (4 pairs) | **2 TP** | **2 FN: false PASS** | 0 |
| **Oracle PASS** (12 pairs) | **0 FP: false FAIL** | **11 TN** | **1** |

Ở đây a08 duplicate được **đếm một pair**; a07 missing là **coverage failure**, không tự ép thành TN.

\[
\mathrm{Recall}_{\mathrm{bad}}=
\frac{TP}{TP+FN}=\frac24=\boxed{50\%}.
\]

\[
\mathrm{FalsePassRate}_{\mathrm{negativeCanaries}}=
\frac{FN}{TP+FN}=\frac24=\boxed{50\%}.
\]

\[
\mathrm{Precision}_{\mathrm{flaggedBad}}=
\frac{TP}{TP+FP}=\frac22=\boxed{100\%}.
\]

**Precision 100% không có nghĩa checker tốt**: nó bỏ sót một nửa ca sai có chủ đích. Do đó không dùng chỉ một metric để nhận xét chất lượng kiểm tra.

### 7.3. Tỷ lệ PASS từ output có thể đánh lừa

Trong 16 emitted results, checker ghi **14 PASS và 2 FAIL**: raw emitted PASS share=`14/16=87,5%`. Sau khi deduplicate theo pair còn **13 PASS, 2 FAIL** trên 15 pairs: `13/15≈86,67%`. Oracle có **12 PASS/16=75%**. Ba tỷ lệ thuộc ba population khác nhau; **không tỷ lệ nào là source-production quality**, vì dữ liệu này hoàn toàn là canary.

### 7.4. Không gộp “không được kiểm” vào lỗi loại một cách tùy tiện

Một missing pair là lỗi **evaluation coverage**. Nếu kiểm được rằng checker không hề chạy rule, đó **không phải chứng cứ source value hợp lệ hay không hợp lệ**. Một rule chạy nhưng trả UNKNOWN do reference timeout cũng khác với hoàn toàn thiếu evaluation event. Nên có các SLI riêng:

\[
\mathrm{CompletionCoverage}=
\frac{\mathrm{requiredPairsWithTerminalDecisions}}
{\mathrm{requiredApplicablePairs}}.
\]

\[
\mathrm{UnknownShare}=
\frac{\mathrm{UNKNOWN\ required\ evaluations}}
{\mathrm{requiredApplicablePairs}}.
\]

\[
\mathrm{StaleResultShare}=
\frac{\mathrm{resultsOlderThanAllowedFreshness}}
{\mathrm{resultsExpectedInWindow}}.
\]

Định nghĩa **terminal decision** phải theo policy: một số hệ coi `UNKNOWN` là event đã hoàn tất đánh giá nhưng **không hoàn tất kết luận chất lượng**. Đừng đặt hai loại “completion” và “final decision coverage” chung một tên.

## 8. Bộ rule để theo dõi chính validator

| Control ID | Tín hiệu | Cảnh báo cần xét |
|---|---|---|
| `CHECKER_HEARTBEAT` | Nhịp theo instance/run | Quá thời gian hoặc nhân bản heartbeat |
| `INPUT_RECONCILIATION` | Manifest/offset vs checker input | Missing partition/records |
| `REQUIRED_PAIR_COVERAGE` | Distinct required pairs / manifest | Chưa đủ evaluations |
| `DUPLICATE_EVALUATIONS` | Nhóm key trùng và extra rows | Sink retry không idempotent |
| `CANARY_NEGATIVE_RECALL` | Negative oracle được chấm FAIL | False PASS |
| `CANARY_POSITIVE_ACCEPTANCE` | Positive oracle được chấm PASS | False FAIL |
| `POLICY_CONFIG_INTEGRITY` | Expected config hash vs loaded rules | Rule bị tắt/đổi ngưỡng |
| `EVALUATION_FRESHNESS` | As-of vs evaluated_at | Stale run |
| `RUN_COMPLETENESS` | Persisted + reconciled + finished | Job SUCCESS nhưng mất rows |
| `REFERENCE_HEALTH` | Snapshot age/reachability | UNKNOWN hàng loạt |
| `ALERT_DELIVERY` | Synthetic alert delivery/ACK | Routing hỏng/mute |
| `OUTPUT_CONSISTENCY` | Ledger vs metrics/dashboard | Sai KPI/mẫu số |
| `REPLAY_PARITY` | Golden or shadow rerun | Logic/version drift |
| `QUARANTINE_AGE` | Tuổi unresolved errors | Không phục hồi |

**Không dùng metrics store để tự chứng nhận chính nó**. Cần ít nhất một đối chứng từ **raw/manifest/evaluation ledger/golden fixture** thông qua một đường vận hành tương đối độc lập.

## 9. Thiết kế control run đủ khả năng kiểm toán

Một run là một scope có thứ tự và metadata rõ:

~~~text
run_id
source_system, tenant_id, environment
business_window_start, business_window_end, timezone
input_snapshot_id, source_manifest_id
expected_input_count
required_rule_catalog_version
required_rule_ids
expected_record_rule_pair_count
checker_engine_build_id
expected_policy_hash, loaded_policy_hash
started_at, due_at, completed_at
state = RUNNING | COMPLETED | PARTIAL | FAILED
raw_input_count, accepted_input_count
emitted_evaluation_rows
unique_evaluated_pairs
missing_pairs, duplicate_extra_rows
outcome_counts_per_rule
canary_oracle_match_count
notification_delivery_state
publication_decision
~~~

**Vì sao cần `run_id`?** Nếu đánh giá lần hai sau correction, không thể lấy outcome của run trước lấp vào pair thiếu của run sau. Tương tự, `policy_version` và `input_snapshot_id` phải khớp: outcome PASS theo rule cũ không chứng minh rule mới đã chạy.

### 9.1. Run completeness cần nhiều hơn một heartbeat

Một process vẫn gửi heartbeat mỗi 30 giây dù không đọc được queue; run có thể chuyển `COMPLETED` dù transaction ghi results thất bại. Phải kiểm:

\[
\mathrm{RunReady}
=
\mathrm{SchedulerHealthy}
\land\mathrm{InputReconciled}
\land\mathrm{RequiredPairsComplete}
\land\mathrm{UniqueResults}
\land\mathrm{CanaryPassed}
\land\mathrm{PublishSinkReconciled}.
\]

Đây là **điều kiện logic minh họa**, không có nghĩa mọi tổ chức phải chặn phát hành khi một optional monitoring component suy giảm. Điều kiện block tùy criticality/impact, nhưng **canary false PASS ở rule tài chính bắt buộc** thường cần chặn/điều tra ngay.


## 10. PostgreSQL: dựng canary và oracle độc lập

Các câu SQL dùng **TEMP TABLE/VIEW** và chạy theo đúng thứ tự trong **một session PostgreSQL**. Không thay đổi production. Số tiền tính theo **VND nguyên**; canary là dữ liệu synthetic. Không chạy các phép đếm canary này trên bảng đơn hàng/khách hàng thật và không phát synthetic events tới side-effecting consumer.

### 10.1. Input fixtures: giữ cả ca đúng và ca sai

~~~sql
CREATE TEMP TABLE dq_monitor_canary (
    canary_id TEXT PRIMARY KEY,
    customer_id TEXT,
    amount_vnd NUMERIC(18,0) NOT NULL
);

INSERT INTO dq_monitor_canary
    (canary_id,customer_id,amount_vnd)
VALUES
('a01','C001', 100),
('a02',NULL,     50),
('a03','C003', -10),
('a04','C004',  75),
('a05','C005',   0),
('a06',NULL,    -5),
('a07','C007',  10),
('a08','C008',  20);
~~~

Tập canary nên được tạo trong kênh có namespace `synthetic=true` và nguồn gốc rõ: khi validator chạy, cùng pipeline rule/scheduler/sink được kiểm như production, nhưng **cách phát hành và downstream side effects phải được cách ly**.

### 10.2. Golden oracle là bảng độc lập với output checker

Thay vì gọi lại cùng UDF checker để tính expected outcome, fixture oracle dưới đây được **khai báo tường minh, review như test data**. Có 16 cặp, cặp nào cũng có một nhãn độc lập.

~~~sql
CREATE TEMP TABLE dq_monitor_oracle (
    canary_id TEXT NOT NULL REFERENCES dq_monitor_canary(canary_id),
    rule_id TEXT NOT NULL,
    expected_outcome TEXT NOT NULL
        CHECK (expected_outcome IN ('PASS','FAIL')),
    PRIMARY KEY (canary_id,rule_id)
);

INSERT INTO dq_monitor_oracle
    (canary_id,rule_id,expected_outcome)
VALUES
('a01','CUSTOMER_PRESENT','PASS'),
('a01','AMOUNT_NONNEG','PASS'),
('a02','CUSTOMER_PRESENT','FAIL'),
('a02','AMOUNT_NONNEG','PASS'),
('a03','CUSTOMER_PRESENT','PASS'),
('a03','AMOUNT_NONNEG','FAIL'),
('a04','CUSTOMER_PRESENT','PASS'),
('a04','AMOUNT_NONNEG','PASS'),
('a05','CUSTOMER_PRESENT','PASS'),
('a05','AMOUNT_NONNEG','PASS'),
('a06','CUSTOMER_PRESENT','FAIL'),
('a06','AMOUNT_NONNEG','FAIL'),
('a07','CUSTOMER_PRESENT','PASS'),
('a07','AMOUNT_NONNEG','PASS'),
('a08','CUSTOMER_PRESENT','PASS'),
('a08','AMOUNT_NONNEG','PASS');
~~~

~~~sql
SELECT COUNT(*) AS required_pairs,
       COUNT(*) FILTER (WHERE expected_outcome='PASS')
          AS positive_controls,
       COUNT(*) FILTER (WHERE expected_outcome='FAIL')
          AS negative_controls
FROM dq_monitor_oracle;
~~~

Kết quả **16, 12, 4**. Trong đây, `expected_outcome=FAIL` là nhãn **canary được thiết kế có lỗi**. Negative control không phải dữ liệu sai tình cờ được khám phá từ production.

### 10.3. Metadata của hai run kiểm thử

~~~sql
CREATE TEMP TABLE dq_monitor_runs (
    run_id TEXT PRIMARY KEY,
    input_snapshot_id TEXT NOT NULL,
    expected_policy TEXT NOT NULL,
    declared_state TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ
);

INSERT INTO dq_monitor_runs
    (run_id,input_snapshot_id,expected_policy,
     declared_state,started_at,due_at,completed_at)
VALUES
(
  'run-bad','canary-snapshot-01','CANARY-DQ-V1',
  'SUCCESS',
  TIMESTAMPTZ '2026-12-10 09:00:00+07',
  TIMESTAMPTZ '2026-12-10 09:03:00+07',
  TIMESTAMPTZ '2026-12-10 09:01:00+07'
),
(
  'run-good','canary-snapshot-01','CANARY-DQ-V1',
  'SUCCESS',
  TIMESTAMPTZ '2026-12-10 09:00:00+07',
  TIMESTAMPTZ '2026-12-10 09:03:00+07',
  TIMESTAMPTZ '2026-12-10 09:01:00+07'
);
~~~

Hai run cùng input snapshot để có thể so kết quả logic; `run-good` là golden-control giả lập sau khi sửa checker. **Cả hai có declared_state=SUCCESS** để chứng minh không thể dùng job status một mình xác định hệ thống khỏe.

## 11. PostgreSQL: tạo output của một checker bị lỗi

Lưu kết quả actual vào bảng không có unique constraint trên logical pair **chỉ cho mục đích mô phỏng duplicate emissions**. Production nên chọn một cơ chế **idempotent upsert + unique key** hoặc event ledger có dedup được kiểm toán, không để duplicate vô hạn gây nhân mẫu số.

~~~sql
CREATE TEMP TABLE dq_monitor_evaluations (
    evaluation_id BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES dq_monitor_runs(run_id),
    canary_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    outcome TEXT NOT NULL
        CHECK (outcome IN (
            'PASS','FAIL','UNKNOWN','NOT_EVALUATED'
        )),
    policy_version TEXT NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_monitor_evaluations
    (run_id,canary_id,rule_id,outcome,
     policy_version,evaluated_at)
VALUES
('run-bad','a01','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a01','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

-- FALSE PASS: a02 customer is SQL NULL.
('run-bad','a02','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a02','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a03','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a03','AMOUNT_NONNEG','FAIL',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a04','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a04','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a05','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a05','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a06','CUSTOMER_PRESENT','FAIL',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
-- FALSE PASS: amount -5.
('run-bad','a06','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a07','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
-- MISSING: a07/AMOUNT_NONNEG is intentionally absent.

('run-bad','a08','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a08','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
-- DUPLICATE: same logical pair was emitted again.
('run-bad','a08','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07');
~~~

Chú ý hai dòng comment trong danh sách `VALUES` không ảnh hưởng cú pháp SQL. Có đúng **16 emitted rows** ở run-bad dù một expected pair không có result.

### 11.1. So tổng rows sẽ bỏ sót lỗi

~~~sql
SELECT
    COUNT(*) AS emitted_rows,
    COUNT(DISTINCT (canary_id,rule_id))
        AS observed_logical_pairs,
    COUNT(*) FILTER (WHERE outcome='PASS')
        AS emitted_pass,
    COUNT(*) FILTER (WHERE outcome='FAIL')
        AS emitted_fail
FROM dq_monitor_evaluations
WHERE run_id='run-bad';
~~~

Kết quả: **emitted_rows=16**, **observed_logical_pairs=15**, **emitted_pass=14**, **emitted_fail=2**. Nếu chỉ so `16 emitted` với `16 expected`, checker sẽ bị đánh giá nhầm là đủ coverage.

### 11.2. Một run lành để đối chứng

~~~sql
INSERT INTO dq_monitor_evaluations
    (run_id,canary_id,rule_id,outcome,
     policy_version,evaluated_at)
SELECT
    'run-good',
    o.canary_id,
    o.rule_id,
    o.expected_outcome,
    'CANARY-DQ-V1',
    TIMESTAMPTZ '2026-12-10 09:01:00+07'
FROM dq_monitor_oracle AS o;
~~~

Run-good có **16 unique expected pairs**, không thiếu, không trùng và không mismatch. **Không nên lấy trực tiếp oracle để tạo output production:** cách INSERT này chỉ minh họa một **reference result set**; trong vận hành thật checker phải thực thi độc lập, còn oracle giữ riêng để xác nhận kết quả.


## 12. PostgreSQL: đối soát theo khóa expected và actual

### 12.1. Không dùng INNER JOIN làm biến mất missing pair

Một `INNER JOIN` giữa oracle và emitted sẽ trả 15 pairs ở run-bad; nếu sau đó lấy `COUNT(matched)/COUNT(joined)`, giá trị có thể thành **100% giả**. Phải bắt đầu từ **tất cả expected pairs** rồi `LEFT JOIN` kết quả được nhóm theo logical key.

~~~sql
CREATE TEMP VIEW dq_monitor_pair_comparison AS
WITH actual_pairs AS (
    SELECT
        run_id,canary_id,rule_id,
        COUNT(*) AS emitted_count,
        (ARRAY_AGG(outcome ORDER BY evaluation_id))[1]
            AS first_outcome,
        COUNT(DISTINCT outcome)
            AS distinct_outcome_count
    FROM dq_monitor_evaluations
    GROUP BY run_id,canary_id,rule_id
)
SELECT
    r.run_id,
    o.canary_id,
    o.rule_id,
    o.expected_outcome,
    COALESCE(a.emitted_count,0) AS emitted_count,
    a.first_outcome AS actual_outcome,
    COALESCE(a.distinct_outcome_count,0)
        AS distinct_outcome_count
FROM dq_monitor_runs AS r
CROSS JOIN dq_monitor_oracle AS o
LEFT JOIN actual_pairs AS a
  ON a.run_id=r.run_id
 AND a.canary_id=o.canary_id
 AND a.rule_id=o.rule_id;
~~~

`CROSS JOIN` ở đây tạo **expected universe: mỗi run × mỗi canary-rule pair**. Nó không dùng raw emitted events để suy ra những rule đáng lẽ phải chạy.

### 12.2. Bảng chi tiết các sai khác

~~~sql
SELECT
    run_id,canary_id,rule_id,
    expected_outcome,actual_outcome,
    emitted_count,distinct_outcome_count,
    CASE
      WHEN emitted_count=0 THEN 'MISSING_EVALUATION'
      WHEN emitted_count>1
       AND distinct_outcome_count>1
        THEN 'CONFLICTING_DUPLICATE'
      WHEN emitted_count>1
        THEN 'DUPLICATE_EVALUATION'
      WHEN actual_outcome IS DISTINCT FROM expected_outcome
        THEN 'ORACLE_MISMATCH'
      ELSE 'MATCH'
    END AS primary_check_result
FROM dq_monitor_pair_comparison
WHERE run_id='run-bad'
  AND (
    emitted_count<>1
    OR actual_outcome IS DISTINCT FROM expected_outcome
  )
ORDER BY canary_id,rule_id;
~~~

Expected **4 rows** trong query này:

| Canary | Rule | Expected | Actual | Count | Lý do |
|---|---|---|---|---:|---|
| a02 | CUSTOMER_PRESENT | FAIL | PASS | 1 | ORACLE_MISMATCH / false PASS |
| a06 | AMOUNT_NONNEG | FAIL | PASS | 1 | ORACLE_MISMATCH / false PASS |
| a07 | AMOUNT_NONNEG | PASS | NULL | 0 | MISSING_EVALUATION |
| a08 | AMOUNT_NONNEG | PASS | PASS | 2 | DUPLICATE_EVALUATION |

Nếu một cặp vừa bị duplicate vừa sai outcome, query trên ưu tiên **duplicate** làm primary reason. Khi vận hành, cần lưu **tất cả reasons** để không che false PASS phía sau duplicate.

### 12.3. Tổng hợp SLI theo run

~~~sql
CREATE TEMP VIEW dq_monitor_run_kpis AS
SELECT
    run_id,
    COUNT(*) AS expected_pairs,
    COUNT(*) FILTER (
      WHERE emitted_count>0
    ) AS observed_pairs,
    COUNT(*) FILTER (
      WHERE emitted_count=0
    ) AS missing_pairs,
    COUNT(*) FILTER (
      WHERE emitted_count>1
    ) AS duplicate_groups,
    SUM(GREATEST(emitted_count-1,0))
      AS duplicate_extra_rows,
    COUNT(*) FILTER (
      WHERE emitted_count>0
        AND actual_outcome IS DISTINCT FROM expected_outcome
    ) AS oracle_mismatches,
    COUNT(*) FILTER (
      WHERE expected_outcome='FAIL'
        AND actual_outcome='PASS'
    ) AS false_passes,
    COUNT(*) FILTER (
      WHERE expected_outcome='PASS'
        AND actual_outcome='FAIL'
    ) AS false_failures,
    COUNT(*) FILTER (
      WHERE expected_outcome='FAIL'
        AND actual_outcome='FAIL'
    ) AS detected_bad_cases,
    COUNT(*) FILTER (
      WHERE expected_outcome='FAIL'
    ) AS expected_bad_cases
FROM dq_monitor_pair_comparison
GROUP BY run_id;
~~~

~~~sql
SELECT
    run_id,
    expected_pairs,observed_pairs,missing_pairs,
    duplicate_groups,duplicate_extra_rows,
    oracle_mismatches,false_passes,false_failures,
    detected_bad_cases,expected_bad_cases,
    ROUND(
      100.0*observed_pairs/
      NULLIF(expected_pairs,0),2
    ) AS pair_coverage_pct,
    ROUND(
      100.0*detected_bad_cases/
      NULLIF(expected_bad_cases,0),2
    ) AS negative_recall_pct
FROM dq_monitor_run_kpis
ORDER BY run_id;
~~~

| Run | Expected | Observed pairs | Missing | Dup groups | Extra rows | Mismatch | False PASS | False FAIL | Negative recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **run-bad** | 16 | 15 | **1** | **1** | **1** | **2** | **2** | 0 | **50%** |
| **run-good** | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | **100%** |

Pair coverage là **93,75%** cho bad và **100%** cho good. Hai run đều có declared_state SUCCESS, nhưng **chỉ run-good đạt self-monitor control**.

### 12.4. Những evaluation bất thường ngoài expected universe

Một cặp rule bị viết sai tên, dùng canary ID không thuộc input, hay ghi vào run nhầm có thể không xuất hiện trong `LEFT JOIN` trên. Phải kiểm **actual entries không nằm trong manifest**:

~~~sql
SELECT
    e.run_id,e.canary_id,e.rule_id,
    COUNT(*) AS unexpected_rows
FROM dq_monitor_evaluations AS e
LEFT JOIN dq_monitor_oracle AS o
  ON o.canary_id=e.canary_id
 AND o.rule_id=e.rule_id
WHERE o.canary_id IS NULL
GROUP BY e.run_id,e.canary_id,e.rule_id;
~~~

Trong demo: **0 rows**. Production còn cần kiểm `tenant,entity_grain,policy_version,input_snapshot_id`, chứ không chỉ hai trường `canary_id/rule_id`. Nếu một evaluator thay tên rule, vừa có **missing expected rule** vừa có **unexpected new rule** — đó là drift, không phải dữ liệu PASS.

### 12.5. Policy version và conflicting duplicates

~~~sql
SELECT e.run_id,e.canary_id,e.rule_id,
       e.policy_version,r.expected_policy
FROM dq_monitor_evaluations AS e
JOIN dq_monitor_runs AS r
  ON r.run_id=e.run_id
WHERE e.policy_version<>r.expected_policy;
~~~

Kết quả demo: **0 rows**. Cần bảo đảm checker loaded đúng `policy_hash` tại runtime; chỉ tin string version được copy từ scheduler chưa đủ nếu config thực trong process khác.

~~~sql
SELECT run_id,canary_id,rule_id,
       COUNT(*) AS emission_count,
       COUNT(DISTINCT outcome) AS distinct_outcomes
FROM dq_monitor_evaluations
GROUP BY run_id,canary_id,rule_id
HAVING COUNT(*)>1;
~~~

Kết quả: **run-bad/a08/AMOUNT_NONNEG** có hai emissions đều PASS, `distinct_outcomes=1`. Nếu `distinct_outcomes>1`, cùng key có **conflicting decisions**, cần severity cao hơn và không chọn tùy tiện một result để publish.

## 13. PostgreSQL: self-monitor publication gate

Một control run `SUCCESS` ở scheduler chưa đủ. Gate chính sách minh họa đòi **16 pairs có mặt đúng một lần, không mismatch oracle, không sai rule catalog và không sai deadline**.

~~~sql
SELECT
    r.run_id,
    r.declared_state,
    k.expected_pairs,
    k.observed_pairs,
    k.missing_pairs,
    k.duplicate_extra_rows,
    k.false_passes,
    k.false_failures,
    CASE
      WHEN r.declared_state<>'SUCCESS'
        THEN 'HOLD_RUN_STATE'
      WHEN r.completed_at IS NULL
        OR r.completed_at>r.due_at
        THEN 'HOLD_NOT_COMPLETED_ON_TIME'
      WHEN k.missing_pairs>0
        THEN 'HOLD_MISSING_CHECKS'
      WHEN k.duplicate_extra_rows>0
        THEN 'HOLD_DUPLICATE_CHECKS'
      WHEN k.oracle_mismatches>0
        THEN 'HOLD_GOLDEN_MISMATCH'
      ELSE 'SELF_MONITOR_PASS'
    END AS self_monitor_gate
FROM dq_monitor_runs AS r
JOIN dq_monitor_run_kpis AS k
  ON k.run_id=r.run_id
ORDER BY r.run_id;
~~~

Kết quả:

~~~text
run-bad  SUCCESS  16  15  1  1  2  0  HOLD_MISSING_CHECKS
run-good SUCCESS  16  16  0  0  0  0  SELF_MONITOR_PASS
~~~

**Ghi chú:** `HOLD_MISSING_CHECKS` là lý do ưu tiên do CASE xếp trước; run-bad **đồng thời có duplicate và false PASS**. Thực tế nên lưu đa nguyên nhân/correlation links, không che mức độ nghiêm trọng của false PASS chỉ vì một điều kiện khác đã kích hoạt trước.

### 13.1. “Đúng một row” chưa chắc là “đúng một quyết định có giá trị”

Ngay cả pair có emitted_count=1, nó vẫn có thể không hợp lệ để phát hành nếu:

- `outcome=UNKNOWN` hoặc `NOT_EVALUATED` cho required final rule.
- `policy_version` hoặc config hash không khớp.
- `input_snapshot_id` khác run.
- `evaluated_at` vượt deadline hoặc ở ngoài window.
- `reference_snapshot_id` quá hạn.
- Kết quả đến từ engine/build không được chấp nhận.
- Evidence path/reason bị mất hoặc bị mask sai.
- Result chưa được sink ACK; query đọc trạng thái tạm không phải committed outcome.

Vì vậy, cần đo riêng **emission coverage**, **valid evaluation coverage**, **final-decision coverage** và **publication consistency**. Gate SQL trên là minh họa các nguyên tắc cốt lõi, không phải framework production đầy đủ.


## 14. Java 17: bộ kiểm toán độc lập cho checker emissions

Ví dụ này dùng **Java 17 thuần JDK**, không cần JSON library vì đầu vào là **evaluation event records đã được parse**. Nó không thay thế checker SQL/Java production; nó là **một monitor riêng** đọc các event kết quả và đối chiếu với **golden labels được khai báo tường minh**.

Bốn yêu cầu thiết kế:

1. Phân biệt **expected pair count** với **emitted row count**.
2. Phát hiện **missing, duplicate, unexpected và policy mismatch** trên đúng logical pair key.
3. Đếm false PASS và false FAIL với oracle riêng; nhãn thiếu không được coi PASS.
4. Bất kỳ **false PASS/duplicate/missing** nào trong canary bắt buộc đều làm **HOLD** theo demo policy.

### 14.1. Lớp `CheckerSelfMonitorDemo.java`

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class CheckerSelfMonitorDemo {
    static final String CUSTOMER = "CUSTOMER_PRESENT";
    static final String AMOUNT = "AMOUNT_NONNEG";
    static final String POLICY = "CANARY-DQ-V1";

    record Canary(
        String id, String customerId, BigInteger amountVnd
    ) {}

    record Pair(String canaryId, String ruleId) {}

    record Emission(
        String runId,
        String canaryId,
        String ruleId,
        String outcome,
        String policyVersion
    ) {
        Pair pair() {
            return new Pair(canaryId, ruleId);
        }
    }

    record Report(
        String runId,
        int expectedPairs,
        int emittedRows,
        int observedPairs,
        int missingPairs,
        int duplicateGroups,
        int duplicateExtraRows,
        int conflictingDuplicateGroups,
        int unexpectedPairs,
        int policyMismatches,
        int oracleMismatches,
        int falsePasses,
        int falseFailures,
        int expectedNegativeCases,
        int detectedNegativeCases
    ) {
        boolean healthy() {
            return expectedPairs == observedPairs
                && missingPairs == 0
                && duplicateGroups == 0
                && unexpectedPairs == 0
                && policyMismatches == 0
                && oracleMismatches == 0
                && expectedNegativeCases > 0
                && detectedNegativeCases == expectedNegativeCases;
        }

        String decision() {
            return healthy()
                ? "SELF_MONITOR_PASS" : "HOLD";
        }

        double pairCoveragePercent() {
            return expectedPairs == 0
                ? Double.NaN
                : 100.0 * observedPairs / expectedPairs;
        }

        double negativeRecallPercent() {
            return expectedNegativeCases == 0
                ? Double.NaN
                : 100.0 * detectedNegativeCases
                    / expectedNegativeCases;
        }
    }

    static List<Canary> canaries() {
        return List.of(
            new Canary("a01","C001",BigInteger.valueOf(100)),
            new Canary("a02",null,BigInteger.valueOf(50)),
            new Canary("a03","C003",BigInteger.valueOf(-10)),
            new Canary("a04","C004",BigInteger.valueOf(75)),
            new Canary("a05","C005",BigInteger.ZERO),
            new Canary("a06",null,BigInteger.valueOf(-5)),
            new Canary("a07","C007",BigInteger.TEN),
            new Canary("a08","C008",BigInteger.valueOf(20))
        );
    }

    // Oracle tường minh, không gọi code của production checker.
    static Map<Pair,String> oracle() {
        Map<Pair,String> result = new LinkedHashMap<>();

        result.put(new Pair("a01",CUSTOMER),"PASS");
        result.put(new Pair("a01",AMOUNT),"PASS");

        result.put(new Pair("a02",CUSTOMER),"FAIL");
        result.put(new Pair("a02",AMOUNT),"PASS");

        result.put(new Pair("a03",CUSTOMER),"PASS");
        result.put(new Pair("a03",AMOUNT),"FAIL");

        result.put(new Pair("a04",CUSTOMER),"PASS");
        result.put(new Pair("a04",AMOUNT),"PASS");

        result.put(new Pair("a05",CUSTOMER),"PASS");
        result.put(new Pair("a05",AMOUNT),"PASS");

        result.put(new Pair("a06",CUSTOMER),"FAIL");
        result.put(new Pair("a06",AMOUNT),"FAIL");

        result.put(new Pair("a07",CUSTOMER),"PASS");
        result.put(new Pair("a07",AMOUNT),"PASS");

        result.put(new Pair("a08",CUSTOMER),"PASS");
        result.put(new Pair("a08",AMOUNT),"PASS");

        return result;
    }

    static Emission result(
        String run, String canary, String rule, String outcome
    ) {
        return new Emission(
            run,canary,rule,outcome,POLICY);
    }

    static List<Emission> badRun() {
        String r = "run-bad";
        return List.of(
            result(r,"a01",CUSTOMER,"PASS"),
            result(r,"a01",AMOUNT,"PASS"),

            result(r,"a02",CUSTOMER,"PASS"),
            result(r,"a02",AMOUNT,"PASS"),

            result(r,"a03",CUSTOMER,"PASS"),
            result(r,"a03",AMOUNT,"FAIL"),

            result(r,"a04",CUSTOMER,"PASS"),
            result(r,"a04",AMOUNT,"PASS"),

            result(r,"a05",CUSTOMER,"PASS"),
            result(r,"a05",AMOUNT,"PASS"),

            result(r,"a06",CUSTOMER,"FAIL"),
            result(r,"a06",AMOUNT,"PASS"),

            result(r,"a07",CUSTOMER,"PASS"),
            // Missing a07 / AMOUNT.
            result(r,"a08",CUSTOMER,"PASS"),
            result(r,"a08",AMOUNT,"PASS"),
            result(r,"a08",AMOUNT,"PASS")
        );
    }

    // Dùng oracle sinh một run GOOD chỉ cho minh họa.
    // Production output phải đến từ validator thực sự.
    static List<Emission> goodRun(Map<Pair,String> expected) {
        List<Emission> result = new ArrayList<>();
        for (Map.Entry<Pair,String> entry : expected.entrySet()) {
            Pair p = entry.getKey();
            result.add(
                result(
                    "run-good",
                    p.canaryId(),p.ruleId(),entry.getValue()
                )
            );
        }
        return List.copyOf(result);
    }

    static Report audit(
        String runId,
        Map<Pair,String> expected,
        List<Emission> emissions
    ) {
        Map<Pair,List<Emission>> byPair = new HashMap<>();
        int emittedRows = 0;
        int policyMismatches = 0;

        for (Emission e : emissions) {
            if (!runId.equals(e.runId())) {
                continue; // Không lấy kết quả run khác.
            }
            emittedRows++;

            if (!POLICY.equals(e.policyVersion())) {
                policyMismatches++;
            }

            byPair.computeIfAbsent(
                e.pair(), key -> new ArrayList<>()
            ).add(e);
        }

        int duplicateGroups = 0;
        int duplicateExtraRows = 0;
        int conflictingDuplicateGroups = 0;
        int unexpectedPairs = 0;

        for (Map.Entry<Pair,List<Emission>> entry
             : byPair.entrySet()) {
            List<Emission> records = entry.getValue();

            if (!expected.containsKey(entry.getKey())) {
                unexpectedPairs++;
            }

            if (records.size() > 1) {
                duplicateGroups++;
                duplicateExtraRows += records.size()-1;

                Set<String> decisions = new HashSet<>();
                for (Emission e : records) {
                    decisions.add(e.outcome());
                }
                if (decisions.size() > 1) {
                    conflictingDuplicateGroups++;
                }
            }
        }

        int observedPairs = 0;
        int missingPairs = 0;
        int oracleMismatches = 0;
        int falsePasses = 0;
        int falseFailures = 0;
        int expectedNegativeCases = 0;
        int detectedNegativeCases = 0;

        for (Map.Entry<Pair,String> entry
             : expected.entrySet()) {
            String golden = entry.getValue();

            if ("FAIL".equals(golden)) {
                expectedNegativeCases++;
            }

            List<Emission> rows = byPair.get(entry.getKey());

            if (rows == null || rows.isEmpty()) {
                missingPairs++;
                continue;
            }

            observedPairs++;

            // Chỉ dùng kết quả đầu làm chẩn đoán mismatch.
            // Duplicate luôn làm run HOLD, không công bố tùy ý.
            String actual = rows.get(0).outcome();

            if (!golden.equals(actual)) {
                oracleMismatches++;
            }
            if ("FAIL".equals(golden)
                && "PASS".equals(actual)) {
                falsePasses++;
            }
            if ("PASS".equals(golden)
                && "FAIL".equals(actual)) {
                falseFailures++;
            }
            if ("FAIL".equals(golden)
                && "FAIL".equals(actual)) {
                detectedNegativeCases++;
            }
        }

        return new Report(
            runId,
            expected.size(),
            emittedRows,
            observedPairs,
            missingPairs,
            duplicateGroups,
            duplicateExtraRows,
            conflictingDuplicateGroups,
            unexpectedPairs,
            policyMismatches,
            oracleMismatches,
            falsePasses,
            falseFailures,
            expectedNegativeCases,
            detectedNegativeCases
        );
    }

    static void print(Report report) {
        System.out.printf(
            Locale.ROOT,
            "%s expected=%d emitted=%d observed=%d " +
            "missing=%d dup_groups=%d extra=%d " +
            "mismatches=%d false_pass=%d false_fail=%d " +
            "coverage=%.2f%% negative_recall=%.2f%% " +
            "decision=%s%n",
            report.runId(),
            report.expectedPairs(),
            report.emittedRows(),
            report.observedPairs(),
            report.missingPairs(),
            report.duplicateGroups(),
            report.duplicateExtraRows(),
            report.oracleMismatches(),
            report.falsePasses(),
            report.falseFailures(),
            report.pairCoveragePercent(),
            report.negativeRecallPercent(),
            report.decision()
        );
    }

    public static void main(String[] args) {
        Map<Pair,String> expected = oracle();

        if (canaries().size() != 8 || expected.size() != 16) {
            throw new AssertionError(
                "Golden fixture or required rule catalog changed");
        }

        Report bad = audit("run-bad",expected,badRun());
        Report good = audit(
            "run-good",expected,goodRun(expected));

        print(bad);
        print(good);

        if (bad.emittedRows()!=16
            || bad.observedPairs()!=15
            || bad.missingPairs()!=1
            || bad.duplicateExtraRows()!=1
            || bad.oracleMismatches()!=2
            || bad.falsePasses()!=2
            || bad.healthy()) {
            throw new AssertionError(
                "Broken checker should be detected");
        }

        if (good.emittedRows()!=16
            || good.observedPairs()!=16
            || !good.healthy()) {
            throw new AssertionError(
                "Healthy checker should pass");
        }
    }
}
~~~

### 14.2. Kết quả kỳ vọng

~~~text
run-bad expected=16 emitted=16 observed=15 missing=1 dup_groups=1 extra=1 mismatches=2 false_pass=2 false_fail=0 coverage=93.75% negative_recall=50.00% decision=HOLD
run-good expected=16 emitted=16 observed=16 missing=0 dup_groups=0 extra=0 mismatches=0 false_pass=0 false_fail=0 coverage=100.00% negative_recall=100.00% decision=SELF_MONITOR_PASS
~~~

**Giới hạn của chương trình:** Java đang kiểm toán hai tập kết quả đã được mô phỏng; nó **không kết nối production checker**, không đọc raw từ Kafka/PostgreSQL và không kiểm ngoại vi Alertmanager hay master reference. Run-good ở đây được tạo từ oracle để kiểm chính **hàm reconciliation**; trong production phải lấy evaluation rows từ **checker thực**, giữ oracle độc lập, áp dụng source/canary identity và chống sửa golden labels không có review.

### 14.3. Những điểm mở rộng cho production

- Lưu run metadata và expected manifest trong kho riêng có quyền truy cập hạn chế.
- Đọc immutable evaluation ledger thay vì chỉ query dashboard cache.
- Ràng buộc `(run_id,entity_key,rule_id,policy_version)` ở canonical sink hoặc dedup theo transaction.
- Kiểm `outcome` nằm trong enum và `reason_code` phù hợp rule; unexpected value phải HOLD.
- Đếm `unknown`, `not_evaluated` và `stale` tách khỏi PASS/FAIL.
- So `engine_build_id,loaded_rule_hash,input_snapshot_id,reference_snapshot_id` với manifest.
- Có cơ chế audit các **duplicate conflicting decisions**, không chọn bản đầu như quyết định xuất bản.
- Không tính các canary có nhãn giả định vào population sản xuất.
- Gửi các kết quả monitor tới một luồng alert được bảo vệ, đo delivery và acknowledgment.
- Với hệ quy mô lớn, phân phối kết quả bằng keyed table/checkpoint, không lưu toàn bộ canary/production evaluations mãi trong một `Map`.


## 15. Không chỉ canary: giám sát input, rule và output độc lập

Canary chứng minh bộ kiểm tra có thể nhận ra **một số ca được biết trước**. Nó không chứng minh toàn bộ input production đã được đọc hoặc mọi rule phù hợp với mọi trường hợp thực tế. Cần ba phép đối soát bổ sung.

### 15.1. Source → checker: đối soát số liệu đầu vào

Một source batch có manifest:

~~~text
source = ORDER_API
tenant = T1
business_date = 2026-12-09
manifest_version = 7
expected_files = 8
expected_records = 100000
checksum_index = sha256-index-v7
source_closed = TRUE
~~~

Một checker báo `records_processed=99500` cần điều tra **500 input records không được xử lý**, ngay cả khi 99.500 records được chấm PASS. Không nhất thiết tất cả 500 bản đều “invalid”; có thể missing partition, schema parse exception, throttling, permission hoặc checkpoint bỏ qua. Cần phân loại:

\[
\mathrm{InputCoverage}=
\frac{\mathrm{distinctSourceRecordsAcknowledgedByChecker}}
{\mathrm{expectedSourceRecords}}
\]

với expected records từ **manifest/source authority độc lập**. Mẫu số chỉ chắc chắn sau khi source close/watermark được xác nhận; trước đó hiển thị `PROVISIONAL/PENDING`.

Đối soát **không chỉ đếm số lượng**. Nếu 500 bản đầu bị bỏ và 500 bản sau bị đọc trùng, hai số đếm tổng vẫn có thể bằng 100.000. Nên so **tập source IDs, partition offsets/ranges, payload hashes hoặc Merkle/digest evidence** khi khối lượng và bảo mật cho phép.

### 15.2. Input → required rule evaluations

Ở mỗi grain, danh sách rule áp dụng có thể khác nhau:

~~~text
order 123:
    COMPLETENESS_CUSTOMER_ID     required
    VALIDITY_TOTAL_AMOUNT        required
    CONSISTENCY_ORDER_TOTAL      required
    REFERENTIAL_CUSTOMER_MASTER  required
    TIMELINESS_EVENT_AT          required

order 124 (correction event):
    COMPLETENESS_CUSTOMER_ID     required
    VALIDITY_TOTAL_AMOUNT        required
    CONSISTENCY_ORDER_TOTAL      not_applicable
    REFERENTIAL_CUSTOMER_MASTER  required
    TIMELINESS_EVENT_AT          required
~~~

Expected evaluation count không luôn là `records × total_catalog_rules`. Công thức đúng:

\[
E_{\mathrm{required}}
=\sum_{e\in\mathrm{EligibleEntities}}
|\mathrm{RequiredApplicableRules}(e,\mathrm{policyVersion})|.
\]

Bộ ví dụ 8×2 là trường hợp đơn giản vì **cả hai rule đều required/applicable cho tất cả 8 canaries**. Production phải có **applicability manifest** theo entity type, business context và policy version. Cần báo cả `NOT_APPLICABLE` lẫn `NOT_EVALUATED` để không tăng/giảm mẫu số vô hình.

### 15.3. Evaluation ledger → metrics store → downstream

Một pipeline có thể phát 100.000 evaluation events rồi chỉ ghi 99.800 vào quality data mart. Cần:

- Source-ledger identity/sequence và expected sink commits.
- Sink/outbox acknowledgment, transaction/version và watermark.
- Distinct logical key count theo run/policy.
- Số row bị reject do constraint, dead letter hoặc schema change.
- Checksum/aggregation recomputation độc lập.
- Dashboard query freshness và filter logic.
- Downstream application/projection reconcile.
- Tỷ lệ **có kết luận và đã phát hành** khác tỷ lệ **đã đánh giá nhưng chưa commit**.

Ví dụ transaction ghi PASS nhưng không ghi corresponding finding do partial failure sẽ làm dashboard thiếu evidence. Có thể dùng **transactional outbox**, atomic sink updates hoặc reconciliation/replay có idempotency; không được tự tuyên bố “exactly once” chỉ vì message broker có tính năng delivery.

## 16. Giám sát rule catalog và policy/config drift

Nhiều incident không do lỗi thuật toán mà do **rule chưa được chạy**:

- Rule bị disable khi deploy vì flag sai.
- Tên rule bị đổi nhưng dashboard vẫn group theo ID cũ.
- Config threshold được load từ cache cũ.
- Rule áp dụng nhầm source/tenant/partition.
- Null behavior bị đảo từ `IS NULL` sang `= NULL`.
- Query thêm `WHERE valid_amount` trước khi đếm invalid rows.
- Reference snapshot lệch as-of khiến accuracy rule không còn tin cậy.
- Parser thay schema field path khiến UDF đọc NULL nhưng trả PASS.

### 16.1. Dùng manifest/hash để phát hiện config drift

Một expected rule manifest gồm:

~~~text
catalog_version=2026.12
source=SALES_API
tenant_scope=T1
rule_id=CUSTOMER_PRESENT
enabled=TRUE
mandatory=TRUE
applicable_grains=[ORDER]
rule_semantics_hash=sha256-...
configured_threshold=NONBLANK
null_policy=FAIL
unknown_policy=HOLD
effective_from=2026-12-09T00:00:00+07:00
owner=DataQualityTeam
~~~

Checker khi khởi động và khi chạy cần gửi **loaded_config_hash**, **rule_catalog_version**, **engine_build_id** và **source partition scope**. Monitor so chúng với expected manifest từ control plane khác. Không dùng chỉ một boolean `enabled=true` của chính process để chứng minh rule đã chạy: cần **evaluation evidence theo từng key**.

### 16.2. Canary phải bao phủ policy thực

Nếu production có 200 rules nhưng canary chỉ kiểm 2, `100% golden accuracy` trên hai rule **không chứng minh 198 rule còn lại đúng**. Xây canary suite theo rủi ro:

| Nhóm rule | Canary cần có | Độ ưu tiên |
|---|---|---|
| Required field / null semantics | Positive nonblank, negative NULL/empty/blank | Cao |
| Numeric type/range | 0, -1, min/max, decimal, string numeric | Cao |
| Cross-field total | Exact match, mismatch 1 VND, missing input | Cao |
| Uniqueness | Duplicate key, repeat delivery idempotent | Cao |
| Reference integrity | Exists, absent, master outage | Cao |
| Timeliness | On time, late, eventAt missing, stale watermark | Cao |
| Distribution/anomaly | Stable cohort, injected outlier, baseline missing | Theo rủi ro |
| Security/privacy | Malformed/oversized input, unauthorized fields | Theo rủi ro |

Cần lưu **canary suite version** và **coverage of critical rules**. Một canary có test âm không phù hợp với rule hiện hành có thể gây false alarm; cập nhật oracle cần review độc lập, không tự lấy expected từ production actual.

## 17. SLI/SLO của chính hệ thống kiểm tra

Một số SLI có thể thiết kế:

| SLI | Công thức | Nguy cơ nếu chỉ nhìn SLI này |
|---|---|---|
| Input acceptance | Distinct accepted source IDs / manifest IDs | Accepted không đồng nghĩa đã kiểm |
| Required-pair coverage | Pairs đã có evaluation / pairs kỳ vọng | Có kết quả vẫn có thể sai |
| Golden negative recall | Negative canaries bị FAIL / negative canaries đã được kiểm | Nếu bỏ missing controls khỏi mẫu số sẽ đẹp giả |
| Golden positive acceptance | Positive canaries được PASS / positive canaries kỳ vọng | Có thể chưa kiểm đủ negative controls |
| Missing pair count | Số required pairs không có event | Không chỉ dựa vào emitted rows |
| Duplicate extra count | Tổng extra emissions per logical key | Không bảo đảm duplicate cùng outcome |
| Outcome consistency | 1−mismatch/oracle-evaluable pairs | Cần oracle độc lập |
| Freshness | Age của **latest required completed window** | Heartbeat của job không thay data age |
| Reference freshness | Age/validity của snapshot áp dụng | Source reference mới không chắc đúng |
| Alert delivery latency | Delivered−fired | Alert đến nơi nhưng không được ACK |
| Rule execution latency | p95/p99 per rule/cohort | Chậm có thể dẫn tới timeout/skips |
| Publish reconciliation | Committed outputs / expected final decisions | Có thể publish sai kết quả |

### 17.1. Ví dụ chính sách SLO, không phải hằng số phổ quát

Một hệ thanh toán có thể chọn **mức rủi ro rất chặt**:

~~~text
canary_false_passes == 0                   # hard gate
canary_false_failures == 0                 # required suite
required_pair_coverage == 100%            # at window close
duplicate_conflicting_decisions == 0
loaded_policy_hash == approved_policy_hash
latest_required_run_on_time == TRUE
reference_health != BLOCKING_UNKNOWN
alert_delivery_probe_recent == TRUE
~~~

Các ngưỡng ở đây **minh họa**, không phải ngưỡng mặc định cho mọi tổ chức. Với monitoring không blocking hoặc một nguồn không trọng yếu, có thể cho thời gian retry trước khi HOLD. Nhưng **không được biến UNKNOWN thành PASS để đạt SLO đẹp**.

### 17.2. Freshness cần gắn lịch và as-of

Giả sử kỳ đánh giá 09:00 phải hoàn tất trước 09:03. Tại **09:04**:

- Run 09:00 đã hoàn tất 09:01 và đủ required pairs → **đúng hạn**.
- Chỉ có run 08:00, dù còn heartbeat từ process → **thiếu kỳ 09:00**, không phải freshness PASS.
- Run 09:00 ghi results 09:01 nhưng dashboard cache hiển thị snapshot 08:00 → **dashboard stale**.
- Run 09:00 có input chưa source-close nhưng được đóng trước cutoff → cần xem **watermark/source contract**; có thể chưa đủ cơ sở final.

Đối với batch định kỳ, latency và freshness nên tính theo **cửa sổ/schedule đã cam kết**. Đối với stream, dùng **event-time watermark, processing-time lag và late-arrival policy**; không thay event time bằng ingest time khi kết luận timeliness nghiệp vụ.

### 17.3. Alert không chỉ dựa vào phần trăm

Một false PASS trên canary chứa tiền có thể **nghiêm trọng dù mẫu số rất lớn**. Ngược lại, 1/1 canary fail trong một suite chỉ có một mẫu có độ bất định thống kê rất khác 1/1000. Nên kết hợp:

- **Absolute critical count** (false pass, missing rule).
- Numerator/denominator và minimum sample size.
- Severity và phạm vi rule/source/tenant.
- Baseline so với lịch sử sau khi version ổn định.
- Time since first failure, detection latency.
- Kết quả run gần nhất thật sự completed.
- Mute/silence ownership và thời hạn.
- Hành động publish/hold có audit.

**Một canary PASS không chứng minh toàn bộ population PASS**; nó là **một chỉ báo sớm**, cần kết hợp reconciliation và shadow testing.

## 18. Cách phân biệt lỗi nguồn với lỗi checker

| Quan sát | Có thể do data source | Có thể do checker | Cần đối chứng |
|---|---|---|---|
| DQ fail rate tăng | Producer gửi nhiều lỗi thật | Rule đổi threshold/bug | Raw samples + policy hash + reference |
| Fail rate giảm về 0 đột ngột | Producer sửa upstream | Rule bị tắt hoặc missing input | Required-pair coverage + negative canaries |
| Missing partitions tăng | Source chưa giao đủ | Ingestion bỏ partition | Broker/source manifest |
| Negative canary PASS | Canary oracle sai/hết hiệu lực | Predicate/dispatch sai | Independent review + replay |
| Positive canary FAIL | Golden expected lỗi thời | False rejection/strict schema drift | Contract version + expected |
| Evaluations giảm nhưng input ổn | Source đổi applicability có contract | Rule not scheduled/sink loss | Rule applicability manifest |
| Dashboard pass 100%, ledger fail | Data mart/dashboard cache/filter | Metrics aggregation bug | Recompute from ledger |
| Rule result đổi khi replay | Source reference snapshot đổi | Non-determinism/version drift | Pin input/reference/policy |
| SAME logical pair có PASS và FAIL | Correction khác version thiếu metadata | Retry/race/conflicting writes | Run/snapshot/policy identity |
| Alert im lặng dù có incidents | Rule không gây mức độ cảnh báo | Alert route/mute/counter error | Synthetic delivery probe |

**Đừng quy mọi sự tăng lỗi cho “dữ liệu xấu đi”.** Có thể checker vừa sửa một lỗi false PASS nên phát hiện đúng nhiều vi phạm hơn. Ngược lại, DQ pass-rate tăng không có nghĩa chất lượng cải thiện nếu checker mất năng lực phát hiện. Cần đối chiếu **ngày deploy, policy/version, source distribution, oracle outcomes và coverage**.

### 18.1. Tín hiệu mâu thuẫn đáng ưu tiên điều tra

- `quality_pass_rate=100%` nhưng `required_pair_coverage<100%`.
- `quality_findings=0` nhưng negative canary `PASS`.
- `job_status=SUCCESS` nhưng sink evaluations thấp hơn manifest.
- `dashboard_latest_at` mới nhưng `underlying_input_snapshot_id` cũ.
- `replay outcome` khác dù input hash, policy hash, reference snapshot giống hệt.
- `corrected/late input` đã nhận nhưng không có new evaluation version.
- `alert_fired` có nhưng `delivery_ack` không có và silence TTL không hợp lệ.

Đây là **self-monitor invariant violations**: khi xuất hiện, phải điều tra trước khi diễn giải KPI chất lượng nguồn.


## 19. Runbook: khi hệ thống kiểm tra chất lượng tự báo lỗi

Một cảnh báo `SELF_MONITOR_FAIL` phải dẫn tới **hành động cụ thể**, không chỉ thành một ô màu đỏ trên dashboard.

### 19.1. Các bước xử lý theo trình tự

| Bước | Người/nhóm chịu trách nhiệm | Hành động | Evidence phải giữ |
|---|---|---|---|
| **1. Xác nhận tín hiệu** | DQ on-call | Xác minh run ID, rule, scope, giờ, lỗi canary/reconciliation | Alert ID, first_seen, summary |
| **2. Khoanh vùng impact** | DQ + Data Platform | Xác định source/tenant/partitions/policy affected | Source IDs, offsets, window, policy hash |
| **3. Bảo vệ downstream** | Data owner + Incident lead | HOLD publication hoặc giới hạn publish theo risk policy | Decision, approval, consumer scope |
| **4. Thu thập chứng cứ** | Platform engineer | Raw hash, manifest, evaluation ledger, exceptions, config diff | Immutable snapshots |
| **5. Chạy đối chứng** | DQ engineer | Golden replay, SQL/Java shadow, source/ledger reconciliation | Expected vs actual by key |
| **6. Xác định nguyên nhân** | Rule owner + Platform | Code/config/registry/reference/sink/alert lỗi ở đâu | Root cause và change ID |
| **7. Khôi phục có kiểm soát** | Owner pipeline | Fix/rollback, canary suite, revalidate affected records | New run/evaluation version |
| **8. Đối soát công bố lại** | Data owner | Restate/quarantine, kiểm downstream ACK, đóng sự cố | Lineage, publication version, approval |

### 19.2. Quy trình riêng cho false PASS nghiêm trọng

Khi một **negative canary cố ý sai lại được PASS**, không nên lập tức đổi nhãn mọi record nguồn thành FAIL. Hướng xử lý:

1. Ghi **checker health=UNTRUSTED** ở scope bị ảnh hưởng.
2. Nếu rule là gate trọng yếu (tài chính, định danh, kiểm soát pháp lý), **tạm chặn quyết định/publish phụ thuộc rule** theo policy.
3. Bảo toàn raw input, policy/config snapshot và evaluation ledger; không sửa evidence để dashboard xanh.
4. Kiểm mức lan truyền: từ commit/build nào, source/tenant nào, những evaluation nào dùng predicate bị lỗi.
5. Chạy shadow rule/independent validator trên sample và toàn bộ affected scope nếu khả thi.
6. Ghi **new evaluation run** với nguyên nhân revalidation, kết quả mới và links tới kết quả cũ.
7. Nếu downstream đã ra quyết định từ false PASS, cần **impact assessment, compensation/retraction/restatement** theo nghiệp vụ.
8. Chỉ mở lại gate sau khi canary negative/positive, reconciliation và sink ACK đều đạt tiêu chí.

**Không auto flip tất cả PASS thành FAIL:** như vậy sẽ tạo false rejection và che mất nguồn gốc. Khi không đủ bằng chứng, gắn `UNVERIFIED/UNKNOWN` hoặc trạng thái tương đương, không mạo nhận source data sai.

### 19.3. Quy trình riêng cho missing/duplicate evaluations

Nếu input manifest có record nhưng checker không có evaluation:

- Kiểm ingestion/partition/offset trước.
- Kiểm applicability policy/version: rule có **thực sự bắt buộc** cho record ấy không?
- Kiểm scheduler/job status, exception và checkpoint.
- Kiểm sink transaction, message acknowledgments, dead letter.
- Kiểm output ở đúng run ID và snapshot, tránh lấy run cũ lấp chỗ.
- Requeue/revalidate với idempotency key và run version rõ.
- Xác nhận unique pair coverage sau reprocessing.

Nếu có duplicate results, xác định **same-outcome retry**, **conflicting run writes** hay **two valid evaluations with different versions**. Với duplicate cùng logical key, không “chọn đại bản cuối” nếu không có policy tie-break theo source authority/time và audit.

## 20. Kiểm thử chính bộ self-monitor

Một self-monitor không đáng tin nếu không bao giờ được thử bằng lỗi có kiểm soát. Vì thế cần **test the detector**, không chỉ test quality rules.

| Lỗi đưa vào hệ kiểm thử | Kết quả checker self-monitor phải có |
|---|---|
| Tắt một required rule | Missing pairs / policy hash mismatch |
| Để checker luôn trả PASS | Negative canary false PASS, HOLD |
| Để checker luôn trả FAIL | Positive canary false FAIL, HOLD |
| Bỏ một canary input trước validator | Input manifest mismatch |
| Bỏ một evaluation event ở sink | Missing required pair |
| Nhân đôi một evaluation | Duplicate group + extra row |
| Đổi PASS thành FAIL cho cùng key lần hai | Conflicting duplicate |
| Ghi sang run ID khác | Missing current-run pair + unexpected-run event |
| Nạp policy version cũ | Policy mismatch |
| Giữ dashboard cache kỳ trước | Dashboard freshness violation |
| Cho registry/master outage | UNKNOWN đúng lý do, no false PASS |
| Đẩy sai tenant/partition | Scope/hash/manifest reconciliation |
| Tạm ngắt alert receiver trong môi trường test | Delivery failure + escalation |
| Mute alert vô thời hạn | Expired/unauthorized silence control |
| Chèn payload oversized/deep JSON | LIMIT_EXCEEDED rõ, không silent drop |
| Cố tình chậm commit sink sau SUCCESS | Run incomplete/publish reconciliation failure |
| Deploy code đổi semantics nhưng giữ tên rule | Rule hash/diff + golden mismatch |

**Không inject lỗi trực tiếp vào production dữ liệu khách hàng** mà không có cơ chế cách ly và phê duyệt. Synthetic controls phải có `synthetic=true`, namespace/tenant canary, audit, giới hạn traffic và **không được gây thanh toán, email, hóa đơn, tạo khách hàng thật**.

### 20.1. Property-based và mutation testing cho validator

Một số thuộc tính cần bất biến:

- Tăng `amount_vnd` từ 0 lên giá trị dương vẫn PASS cho `AMOUNT_NONNEG`.
- Đổi amount từ 0 sang -1 phải chuyển `PASS → FAIL`.
- Đổi customer nonblank sang NULL/blank phải chuyển `PASS → FAIL`.
- Đổi thứ tự records không làm đổi kết quả theo logical keys.
- Retry cùng key không tăng unique evaluated pair count.
- Bỏ một required evaluation luôn làm coverage giảm; không có duplicate nào được phép bù.
- Thay policy/snapshot ID bắt buộc làm kết quả bị tách scope.
- Negative canary missing không được tính vào true positive.
- Unknown reference không được quy đổi thành PASS.
- SQL và Java monitor phải đồng ý về **counts và key sets** với cùng input snapshot.

Hạn chế của property test: nếu oracle được sinh từ chính hàm production đang bị mutation, hai phía có thể cùng sai. Cần ít nhất một **golden set do người có thẩm quyền đánh nhãn**, không phụ thuộc implementation.

### 20.2. Sentinel injection, replay và chaos khác nhau

- **Sentinel/canary injection:** kiểm pipeline hiện tại có thể bắt một trường hợp biết trước.
- **Golden replay:** kiểm một bản build/policy trên corpus lỗi/hợp lệ từ quá khứ, so với nhãn cố định.
- **Shadow evaluation:** chạy song song implementation khác trên cùng snapshot, so outcome và evidence.
- **Chaos experiment:** làm hỏng có kiểm soát scheduler, cache, network, sink hoặc alert route để xác nhận hệ có thể phát hiện/khôi phục.
- **Mutation testing:** cố ý thay predicate/rule logic trong môi trường test (ví dụ đảo điều kiện `amount>=0`) để xem test suite có “giết” mutant không.

Không nên dùng một kỹ thuật thay mọi kỹ thuật khác. Canary có thể PASS dù production reader bỏ một partition; shadow có thể đồng thuận sai nếu cùng lấy dữ liệu đã bị lọc; heartbeat có thể vẫn chạy dù sink mất kết quả.

## 21. Thiết kế alert để tránh cả im lặng lẫn bão cảnh báo

### 21.1. Nhóm severity theo ảnh hưởng

| Severity minh họa | Điều kiện | Phản ứng |
|---|---|---|
| **SEV1/Critical** | False PASS trên canary rule tài chính bắt buộc; publish sai số tiền | Hold impacted publication, page owner |
| **SEV2/High** | Missing required evaluations sau cutoff, conflicting duplicates, policy hash drift | On-call triage, quarantine/replay |
| **SEV2/High** | Alert delivery không hoạt động, self-monitor không có tín hiệu | Secondary control/escalation |
| **SEV3/Warning** | Dashboard stale nhưng ledger khỏe, latency tăng | Điều tra trong SLA |
| **Info** | Optional rule được enable đúng change plan | Audit/update baseline |

Đây là **mức ưu tiên minh họa**, không phải bộ định nghĩa severity phổ quát. Lớp nào thực sự gây thiệt hại, nghĩa vụ pháp lý hoặc chặn khách hàng phải do đơn vị sở hữu hệ thống quy định.

### 21.2. Dedup và correlation

Nếu cùng một sink outage tạo 8.000 alerts missing pair, nên có:

- **Incident key** theo source, environment, run/window, failure class và affected dependency.
- Số lượng affected entities/pairs, không chỉ một sample ID.
- Không xóa evidence: tất cả findings vẫn nằm trong ledger/audit.
- Alert dedup trong thời hạn hợp lý, escalation khi volume/severity tăng.
- Fingerprint không chứa PII/raw payload.
- Recovery notification khi signal và coverage phục hồi.
- Nếu phải silence, lưu reason, owner, created_at, expires_at và approval.

**Không dedup theo rule ID đơn lẻ giữa mọi tenant/source** nếu việc đó khiến sự cố ở nhiều miền bị nhập nhằng; phải có scope rõ.

### 21.3. Phân tầng tín hiệu “lỗi” và “không biết”

Nếu negative canary FAIL được phát hiện là **đúng** — đó là **checker healthy** với canary âm, không phải một business incident cần alert khách hàng. Ngược lại, negative canary PASS mới là checker failure. Tách các kênh:

~~~text
synthetic_canary_result -> self-monitor oracle comparator
production_rule_result -> business quality findings
self_monitor_incident -> platform/DQ on-call
business_dq_incident -> data owner/producer
publish_hold_decision -> downstream data contract owner
~~~

Canary intentionally-bad không nên làm tăng production fail-rate hay mở incident chất lượng dữ liệu giả; nó chỉ đóng vai trò tín hiệu kiểm checker.

## 22. Dấu vết, bảo mật và độ tin cậy của control plane

Self-monitor có thể bị vô hiệu hóa nếu cùng một người hay một pipeline sửa được cả **rule**, **oracle**, **monitor** và **dashboard** mà không có audit.

### 22.1. Nguyên tắc vận hành

- **Phân quyền:** người deploy checker không mặc nhiên được thay golden labels và bỏ alert.
- **Immutable raw/evaluation evidence:** giữ input hash, policy hash, run ID, source ID và version.
- **Golden review:** thay một nhãn oracle cần review, ticket và lý do; không lấy actual output làm expected.
- **Independent channel:** ít nhất một đường cảnh báo không hoàn toàn phụ thuộc cùng metrics store/job đang được giám sát.
- **Synthetic isolation:** canary không có PII thật, không gây side effects, có TTL/retention phù hợp.
- **Scope-aware secrets:** chỉ monitor được metadata cần thiết; không log raw tokens, passwords, identifiers nhạy cảm.
- **Tamper evidence:** cập nhật config/threshold/silence và publication decisions có history/audit.
- **High availability:** mất một instance monitor không tự làm tất cả dữ liệu PASS; có heartbeat/secondary checks.
- **Controlled fail-open/fail-closed:** đặc tính của từng workflow được duyệt, không ngầm chọn bởi code default.
- **Recovery test:** thử phục hồi restore và replay, không chỉ lưu backup.

### 22.2. Nguy cơ tự tham chiếu

Ví dụ anti-pattern:

~~~sql
-- Sai về mặt phương pháp: lấy chính result làm expected.
SELECT
   COUNT(*) FILTER (WHERE outcome='PASS')
     = COUNT(*) AS checker_is_healthy
FROM quality_rule_results;
~~~

Query này sẽ trả TRUE khi **tất cả rows đang có đều PASS**, kể cả trường hợp mất toàn bộ violations hoặc không nhận được records khác. Nó không kiểm expected inputs, missing rules hay false PASS.

Một monitor tốt phải có khả năng **bác bỏ** giả thuyết “checker đang khỏe” bằng bằng chứng không do checker tự cung cấp. Đó là ý nghĩa thực tế của **observability** và **falsifiability** trong kiểm soát chất lượng dữ liệu.

### 22.3. Giới hạn kết luận với canaries

Ngay cả khi `run-good` PASS, không nên khẳng định toàn bộ production engine đúng 100%. Canary chỉ bao phủ các tổ hợp đã thiết kế; bug có thể xảy ra với Unicode, dữ liệu lớn, timezone, race conditions, cross-record joins hoặc những rule chưa được canary bảo vệ. Do đó health kết luận nên là:

> **Đã có bằng chứng checker hoàn thành các phép kiểm canary/coverage bắt buộc cho snapshot, rule suite và thời điểm cụ thể**, chứ không phải chứng minh mọi dữ liệu và mọi rule tương lai đều đúng.

Duy trì **risk-based coverage map**, periodic historical replay, shadow checks và học từ các incident thật để mở rộng bộ canary.


## 23. Bài tập thực hành: tự kiểm một checker khác

Một hệ thống mới chạy **5 canary records** và **3 required rules** theo policy `CONTROL-V2`:

- `CUSTOMER_PRESENT`: customer không thiếu, không NULL/blank.
- `AMOUNT_NONNEG`: amount không NULL và không âm.
- `EVENT_AT_OFFSET`: timestamp phải có timezone offset hợp lệ.

Mọi rule đều áp dụng cho mỗi canary ở cùng một run `run-X`. Bảng oracle do bộ phận kiểm soát độc lập duyệt:

| Canary | CUSTOMER_PRESENT | AMOUNT_NONNEG | EVENT_AT_OFFSET |
|---|---|---|---|
| **b01** | PASS | PASS | PASS |
| **b02** | **FAIL** | PASS | PASS |
| **b03** | PASS | **FAIL** | PASS |
| **b04** | PASS | PASS | **FAIL** |
| **b05** | **FAIL** | **FAIL** | PASS |

Checker phát những kết quả sau:

| Canary | CUSTOMER_PRESENT emitted | AMOUNT_NONNEG emitted | EVENT_AT_OFFSET emitted |
|---|---|---|---|
| b01 | PASS | PASS | PASS |
| b02 | **PASS** | PASS | PASS |
| b03 | PASS | FAIL | PASS |
| b04 | PASS | PASS | **Không có result** |
| b05 | FAIL | **PASS** | PASS, PASS |

Nhà vận hành báo job `SUCCESS`. Không có bất kỳ result `UNKNOWN` hoặc `NOT_EVALUATED` nào trong output đã phát ra. Không có unexpected rule ID nào khác trong bộ fixture.

### 23.1. Câu hỏi

1. Có bao nhiêu expected record-rule pairs trong một run?
2. Oracle có bao nhiêu PASS và bao nhiêu FAIL?
3. Checker phát bao nhiêu raw evaluation rows?
4. Có bao nhiêu distinct observed pairs?
5. Có bao nhiêu missing required pairs, chỉ rõ key.
6. Có bao nhiêu duplicate groups và bao nhiêu duplicate extra rows?
7. Vì sao đếm số raw emitted rows có thể gây kết luận coverage sai?
8. Tính pair coverage theo distinct expected keys.
9. Chỉ ra tất cả false PASS và rule tương ứng.
10. Có false FAIL nào không?
11. Có bao nhiêu true violations được checker phát hiện?
12. Có bao nhiêu negative oracle cases được đánh giá có result, bao nhiêu không có result?
13. Tính recall phát hiện lỗi chỉ trong **negative oracle cases có result**.
14. Tính detected-bad coverage trên **toàn bộ negative oracle cases**, kể cả missing pair.
15. Tính false PASS rate trong **negative oracle cases có result**.
16. Tính tỷ lệ raw emitted PASS của checker và giải thích giới hạn.
17. Lập confusion matrix, giữ một cột missing riêng.
18. Job `SUCCESS` có đủ để mở publish gate không? Vì sao?
19. Một checker luôn trả PASS sẽ đạt bao nhiêu detection recall với negative canaries?
20. Viết SQL/phác thảo để đếm expected pairs bị thiếu mà không dùng INNER JOIN.
21. Viết SQL/phác thảo để đếm duplicate extras theo logical key.
22. Nếu một pair có hai emissions PASS và FAIL, nên xử lý thế nào?
23. Nếu rule catalog của run-X chỉ load hai thay vì ba rule, tín hiệu độc lập nào phát hiện?
24. Nếu customer master outage làm 1.000 evaluations trả UNKNOWN, có nên gọi 1.000 records sai không?
25. Nếu nguồn chưa đóng partition, nên quyết định completeness theo thời điểm nào?
26. Nếu dashboard cho thấy quality pass rate tăng nhưng negative canary bắt đầu PASS, cần điều tra theo hướng nào?
27. Nếu cùng source ID có hai runs hợp lệ sau correction, có được gọi là duplicate evaluations không?
28. Liệt kê 12 metadata bắt buộc để revalidate sau sáu tháng.
29. Nêu sáu lỗi có thể inject để thử bộ self-monitor mà không gây side effects.
30. Đề xuất runbook tối thiểu khi negative canary trong rule thanh toán bị checker PASS.
31. Phân biệt `UNKNOWN`, `NOT_EVALUATED` và **không có evaluation row**.
32. Tại sao việc self-monitor dùng cùng UDF checker tính expected cũng có thể không đáng tin?
33. Nếu canary quá ít và chỉ kiểm amount nonnegative, có thể kết luận toàn bộ DQ system đúng không?
34. Nêu cách thử **alert delivery** riêng với thử predicate của rule.
35. Xác định các tầng cần đối soát nếu broker input count đủ nhưng dashboard thiếu 2% evaluations.

## 24. Đáp án gợi ý và phân tích

**Câu 1.** Mỗi một trong năm canary có ba rule bắt buộc: \(5\times3=\boxed{15}\) expected pairs.

**Câu 2.** Oracle FAIL ở b02 CUSTOMER, b03 AMOUNT, b04 EVENT_AT, b05 CUSTOMER và b05 AMOUNT: **5 FAIL**, do đó **10 PASS**.

**Câu 3.** Checker phát b01=3, b02=3, b03=3, b04=2, b05=4, tổng **15 emitted rows**.

**Câu 4.** Có 15 emitted rows nhưng b05 EVENT_AT_OFFSET lặp hai lần, nên **14 distinct observed pairs**.

**Câu 5.** Thiếu **1 cặp** `(b04,EVENT_AT_OFFSET)`; đó là một negative oracle case chưa được đánh giá.

**Câu 6.** Có **1 duplicate group** `(b05,EVENT_AT_OFFSET)` với 2 emissions; **1 extra row**.

**Câu 7.** Vì emitted count=15 tình cờ bằng expected count=15, nhưng một duplicate row đã bù cho một missing pair. Phải so **set of keys**, không chỉ so COUNT(*).

**Câu 8.** Pair coverage \(14/15=\boxed{93{,}33\%}\). Độ phủ không hoàn chỉnh, dù job khai SUCCESS.

**Câu 9.** Có **hai false PASS**: b02 CUSTOMER_PRESENT oracle FAIL nhưng checker PASS; b05 AMOUNT_NONNEG oracle FAIL nhưng checker PASS.

**Câu 10.** Không có false FAIL trong các cặp đã trả result, vì không có golden PASS nào được checker phát FAIL.

**Câu 11.** Checker bắt đúng **2 vi phạm**: b03 AMOUNT_NONNEG và b05 CUSTOMER_PRESENT.

**Câu 12.** Oracle có 5 negative cases; **4 có result**, gồm **2 bị phát hiện**, **2 false PASS**; **1 missing** là b04 EVENT_AT_OFFSET. Missing không phải false PASS; cũng không phải true detection.

**Câu 13.** Conditional negative recall trên 4 negative cases đã có result:

\[
\frac{2}{2+2}=\boxed{50\%}.
\]

Nhưng tỷ lệ này **chưa bao gồm một negative canary không được kiểm**.

**Câu 14.** Detected-bad coverage trên toàn bộ negative oracle population:

\[
\frac{2}{5}=\boxed{40\%}.
\]

Đây là một SLI **end-to-end** nghiêm hơn conditional recall; cần hiển thị cả hai thay vì tráo tên.

**Câu 15.** False PASS rate trên **bốn negative cases đã có result** \(=2/4=\boxed{50\%}\). Nếu dùng \(2/5=40\%\) phải gọi rõ **false-PASS fraction over all expected negative pairs**, không thay conditional rate vì 1 cặp bị missing.

**Câu 16.** Checker có **13 emitted PASS** và **2 emitted FAIL** trên 15 emitted rows, nên raw emitted PASS share \(13/15\approx\boxed{86{,}67\%}\). Nó **không mô tả production source DQ**, không có expected coverage và đã nhân đôi b05 EVENT_AT_OFFSET.

**Câu 17.** Confusion matrix theo unique pairs:

| Oracle / Checker | Checker FAIL | Checker PASS | Missing |
|---|---:|---:|---:|
| Oracle FAIL (5) | 2 TP | 2 FN | 1 |
| Oracle PASS (10) | 0 FP | 10 TN | 0 |

Giữ missing riêng thay vì gộp vào TN hoặc FP; duplicate pair ở b05 chỉ được so oracle một lần và được báo lỗi duplication riêng.

**Câu 18.** **Không.** Job success không bảo đảm coverage, correctness hoặc uniqueness. Run-X có một pair thiếu, một duplicate và hai false PASS, nên health gate phải HOLD/DEGRADED theo chính sách cho rule bắt buộc.

**Câu 19.** Một checker luôn PASS phát hiện **0** negative canaries, nên recall phát hiện sai = **0%**, nếu có đủ negative oracle population. Nó vẫn có thể báo tỷ lệ PASS “100%”.

**Câu 20.** Phác thảo SQL:

~~~sql
SELECT e.canary_id,e.rule_id
FROM expected_pairs AS e
LEFT JOIN (
  SELECT DISTINCT canary_id,rule_id
  FROM emitted_results
  WHERE run_id='run-X'
) AS a
  ON a.canary_id=e.canary_id
 AND a.rule_id=e.rule_id
WHERE a.canary_id IS NULL;
~~~

Đây là bảng giả định trong bài tập; mã chạy đầy đủ của bộ mẫu a01–a08 có ở mục 10–13. Nếu chỉ `INNER JOIN` sẽ làm missing rows biến mất.

**Câu 21.** Mỗi key là `(run_id,canary_id,rule_id,policy_version)` trong phạm vi policy nhất quán:

~~~sql
WITH per_key AS (
  SELECT run_id,canary_id,rule_id,policy_version,
         COUNT(*) AS n
  FROM emitted_results
  GROUP BY run_id,canary_id,rule_id,policy_version
)
SELECT
  COUNT(*) FILTER (WHERE n>1) AS duplicate_groups,
  SUM(GREATEST(n-1,0)) AS duplicate_extra_rows
FROM per_key
WHERE run_id='run-X';
~~~

Không gộp hai run/correction versions hợp lệ thành một duplicate.

**Câu 22.** Đó là **conflicting duplicate**: lưu cả hai, chặn publication hoặc chọn theo quy tắc được duyệt sau điều tra, so input hash/snapshot/policy và transaction. Không lấy đại bản cuối theo timestamp nếu không có authority.

**Câu 23.** Rule manifest độc lập khai ba required rule IDs; quan sát loaded rule IDs/hash hoặc expected record-rule pair universe sẽ thấy thiếu rule thứ ba. Heartbeat không chứng minh catalog đầy đủ.

**Câu 24.** Không. Master unavailable gây **UNKNOWN** ở reference accuracy checks; thiếu evidence để gọi bản ghi FAIL. Tăng unknown count, retry theo SLA và giữ quality gate nếu reference bắt buộc.

**Câu 25.** Dựa trên **source close/watermark và event-time cutoff** của kỳ; trước thời điểm chốt báo PROVISIONAL/PENDING. Nếu hết SLA mà thiếu, timeliness/completeness được chấm theo contract; late arrival cần evaluation version mới.

**Câu 26.** Xem **false PASS** là nguy cơ checker, kiểm predicate, config hash, policy version, data selection/filter và downstream publication trước khi tuyên bố chất lượng nguồn cải thiện.

**Câu 27.** Không nhất thiết: nếu `run_id/input_snapshot_id/policy_version` khác do correction có quyền, đây là **hai evaluation versions**. Duplicate thật là hai emissions cho cùng **logical check key trong cùng run/version**.

**Câu 28.** Ví dụ: `run_id`, `source_system`, `tenant_id`, `source_record_id`, `entity_key`, `rule_id`, `policy_version`, `loaded_config_hash`, `engine_build_id`, `input_snapshot_id`, `raw_payload_hash`, `reference_snapshot_id`, `outcome`, `reason_code`, `evaluated_at`, `published_at`, `manifest_version`, `run_window`, `evaluation_version`, `alert_id` và `approval`.

**Câu 29.** Ví dụ: bỏ input canary; tắt rule; thay điều kiện amount>=0 thành luôn TRUE; nhân đôi emission; chặn sink; làm sai policy hash; đổi run ID; tạo conflict PASS/FAIL; làm dashboard stale; ngắt alert delivery trong kênh test. Chỉ inject ở môi trường/namespace cách ly.

**Câu 30.** Ghi incident ID và affected scope; đánh checker UNTRUSTED; HOLD publication quan trọng; lưu raw/evaluation/config evidence; kiểm golden replay và shadow engine; định vị deploy/config change; fix/rollback; revalidate affected snapshot; kiểm downstream restatement và ACK; mở gate khi control suite đạt.

**Câu 31.** `UNKNOWN` là rule đã chạy nhưng thiếu thông tin để kết luận (ví dụ reference outage); `NOT_EVALUATED` là rule không chạy vì thiếu tiền đề hoặc parent invalid; **không có evaluation row** có thể do job/sink mất và phải bị phát hiện bằng pair reconciliation, không tự gán outcome.

**Câu 32.** Nếu UDF checker bị lỗi, chính nó có thể tạo ra expected labels sai giống actual; self-monitor sẽ “khớp” dù cả hai cùng sai. Dùng golden labels tĩnh được review độc lập hoặc second implementation riêng.

**Câu 33.** Không. Canary nhỏ chỉ chứng minh vài trường hợp trên suite/policy/snapshot cụ thể. Các rule về uniqueness, accuracy, timeliness, null/Unicode hay các source khác có thể vẫn hỏng. Cần coverage map, shadow testing và incident-based regression cases.

**Câu 34.** Gửi synthetic alert probe có mã định danh qua tuyến thử/cho phép và kiểm `fired_at,delivered_at,acknowledged_at`, escalation và silence TTL. Đây là phép kiểm **routing/notification**, khác thử rule predicate bằng canary data.

**Câu 35.** Đối soát nguồn/broker IDs → ingestion receipts → scheduler run manifest → expected rule pairs → evaluator emissions → sink commits → warehouse transformations/aggregations → dashboard/cache → alert channel. Nếu broker đủ nhưng dashboard thiếu 2%, khoanh vùng tầng đầu tiên bắt đầu lệch, kiểm run/version/as-of.


## 25. Checklist triển khai giám sát chính hệ thống kiểm tra chất lượng

### 25.1. Phạm vi, nhận diện và bằng chứng

- [ ] Đã xác định rõ **source/tenant/entity grain, rule grain, logical evaluation key và business window**.
- [ ] Đã có **raw input manifest/offset/snapshot** tương đối độc lập với checker.
- [ ] Đã phân biệt **received, accepted, eligible, evaluated, completed, published**.
- [ ] Đã ghi **run_id, input_snapshot_id, policy_version, rule config hash và engine_build_id**.
- [ ] Đã version hóa **reference_snapshot_id** cho các rule xác minh accuracy/integrity.
- [ ] Đã giữ **raw hash, evaluation ledger, reason/path và publication identity** theo chính sách retention.
- [ ] Đã có **required/applicable rule manifest** và không tự lấy số rule đã chạy làm expected count.
- [ ] Đã phân biệt **PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE** với **missing result row**.
- [ ] Đã nhận diện evaluation duplicates theo **logical key trong cùng run/version**, không gộp legitimate corrections.
- [ ] Đã có cơ chế phát hiện **unexpected rule IDs, unexpected entity IDs và scope mismatch**.

### 25.2. Tính đúng và độ phủ của checker

- [ ] Có **positive golden controls** để phát hiện false FAIL.
- [ ] Có **negative golden controls** để phát hiện false PASS.
- [ ] Có **boundary controls** cho NULL/blank, zero, negative, Unicode, time zone và numeric precision.
- [ ] Golden labels được duyệt **độc lập**, không gọi lại cùng production predicate làm oracle.
- [ ] Canary đi qua **cùng đường rule evaluation** nhưng không gây production side effects.
- [ ] Synthetic input và output được đánh dấu và **loại khỏi business source-DQ KPI**.
- [ ] Đo **expected pairs, observed unique pairs, missing pairs và duplicate extra rows** tách biệt.
- [ ] Đo **false PASS, false FAIL, negative recall và positive acceptance** đúng sample/denominator.
- [ ] Missing negative canary được báo **coverage failure**, không tự nhận là true negative.
- [ ] Có **shadow/checker độc lập** hoặc periodic golden replay cho các rule trọng yếu.
- [ ] Có kiểm **loaded rule catalog/config hash** so expected control manifest.
- [ ] Có invariant **không dùng output checker tự chứng nhận chính checker**.
- [ ] Có regression tests cho sai key, thiếu result, duplicate, conflict, stale và unknown.
- [ ] Có xét tình huống **0 findings** nhưng **0/không đủ checks thực sự chạy**.

### 25.3. Vận hành, dashboard và phát hành

- [ ] Run heartbeat được đo **riêng** với required-pair completion.
- [ ] Có **deadline/window/watermark/as-of** để phát hiện run stale.
- [ ] Có đối soát source → checker → evaluation ledger → metrics → downstream.
- [ ] Có đo **sink ACK/outbox commits**, không tin mỗi job SUCCESS.
- [ ] Dashboard hiển thị **quality pass rate** cạnh **evaluation coverage/canary health**.
- [ ] Các KPI hiển thị **numerator, denominator, scope, snapshot, policy version và timestamps**.
- [ ] Cảnh báo được phân nhóm theo **severity, source, tenant, run, owner và impact**.
- [ ] Có synthetic alert probe kiểm **delivery + acknowledgment + silence expiry**.
- [ ] Không dùng chung tất cả dependency giữa checker và self-monitor nếu có thể tránh.
- [ ] Đã định nghĩa **HOLD/DEGRADED/PASS** theo từng loại dữ liệu và rủi ro business.
- [ ] Không tự **flip PASS thành FAIL** khi checker bị nghi ngờ; giữ `UNVERIFIED/UNKNOWN` và evidence.
- [ ] Có runbook cho false PASS, lost input, duplicate/conflicting results, stale dashboard và reference outage.
- [ ] Có idempotent replay/correction, **evaluation version mới**, lineage và downstream restatement.
- [ ] Đã thử **rollback/restore/replay** sau một incident giả lập.
- [ ] Có resource budgets cho bytes/depth/arrays/numeric digits/timeout/quarantine backlog.
- [ ] Có phân quyền thay golden/oracle, policy/config, alert silences và publication decisions.
- [ ] Không log toàn bộ raw PII hoặc credentials trong self-monitor findings.
- [ ] Có theo dõi **coverage of critical rules** và mở rộng golden suite sau những incident thật.

## 26. Ghi nhớ và mô hình tư duy cuối bài

1. **Một dashboard báo PASS cao có thể phản ánh checker bị lỗi**, không nhất thiết phản ánh nguồn dữ liệu tốt hơn.
2. Hệ thống phải tự chứng minh **đã nhận đủ input, thực thi đủ rule, trả đúng kết quả và phát hành đủ output**.
3. **Heartbeat và job SUCCESS không chứng minh evaluation completeness.**
4. **COUNT(emitted)=COUNT(expected) không bảo đảm coverage**: missing và duplicate có thể bù nhau.
5. Một checker đáng tin cần **oracle/golden controls tương đối độc lập**, gồm **negative canaries** để bắt false PASS.
6. **False PASS** có thể nguy hiểm hơn false FAIL ở các gate tài chính vì làm dữ liệu sai đi qua pipeline mà không bị cảnh báo.
7. **Precision/recall của checker** phải tính trên ground-truth test population; không được trình bày như source production quality.
8. **PASS/FAIL/UNKNOWN/NOT_EVALUATED/missing row** là các trạng thái khác nhau, không được gộp cho đẹp KPI.
9. **Số raw records, expected evaluations, unique evaluated pairs, emitted rows và published decisions** có grain khác nhau.
10. Bộ mẫu có **8 canaries × 2 rules = 16 expected pairs**; run-bad phát **16 rows nhưng chỉ 15 pairs**, có **1 missing, 1 duplicate extra và 2 false PASS**.
11. Trên negative canaries, checker chỉ phát hiện **2/4 vi phạm = 50% recall**; dù **precision của cảnh báo FAIL=100%**, health vẫn phải HOLD.
12. **Run-good** phải thỏa exact pair coverage, uniqueness, golden agreement và version/snapshot correctness trước khi đánh health PASS.
13. **PostgreSQL** có thể đối soát key sets và KPI bằng `LEFT JOIN` từ expected manifest; **Java 17** có thể dùng golden map độc lập để kiểm mismatch và assertions.
14. **Independent manifest, shadow validation, canonical ledger và synthetic alert delivery** giúp tránh điểm mù tự tham chiếu.
15. Khi checker không đáng tin, cần khoanh vùng, bảo vệ downstream, giữ evidence, sửa/replay theo version và kiểm restatement.
16. Canary chứng minh **những ca được kiểm** trong một snapshot/policy cụ thể, không chứng minh mọi rule trên mọi dữ liệu sẽ luôn đúng.

**Tư duy cốt lõi:** Không chỉ hỏi *“Có bao nhiêu dữ liệu vượt qua kiểm tra?”* mà phải hỏi **“Lấy bằng chứng gì để biết chính phép kiểm đó đã chạy đầy đủ và đưa ra kết luận đúng?”**. Trong **DATA_QUALITY**, lớp kiểm soát này bảo vệ khả năng đo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu. Một phép đo chất lượng chỉ đáng được tin khi **chính quá trình đo có độ phủ, độ chính xác, tính kịp thời và khả năng kiểm toán được chứng minh**.
