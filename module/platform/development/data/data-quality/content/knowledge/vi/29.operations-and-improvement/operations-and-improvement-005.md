# Thiết kế hướng dẫn xử lý cho từng nhóm cảnh báo

Một dashboard báo “tỷ lệ khóa khách hàng bị thiếu tăng”, “nguồn tham chiếu chưa chốt”, “có 9 khóa thanh toán trùng”, “độ lệch phân phối PSI = 0,23” và “hai phép kiểm bị timeout” không thể được xử lý bằng một hướng dẫn chung: *“Kiểm tra dữ liệu, sửa lỗi rồi chạy lại.”* Mỗi tín hiệu có **bằng chứng, nguy cơ, chủ sở hữu, thao tác kiểm chứng, điều kiện được phép sửa, hành vi bảo vệ downstream và tiêu chí đóng khác nhau**. Đặc biệt, **một phép kiểm chưa chạy hoặc nguồn chưa đầy đủ không chứng minh dữ liệu nguồn đang sai**.

Bài **“Thiết kế hướng dẫn xử lý cho từng nhóm cảnh báo”** thuộc chương **Vận hành và cải tiến** của module **DATA_QUALITY**. Người học thiết kế một **alert taxonomy**, một **hợp đồng cảnh báo (alert contract)** và các **runbook/SOP chuyên biệt** cho những nhóm cảnh báo về **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời, toàn vẹn tham chiếu, phân phối dữ liệu, pipeline và khả năng đánh giá chất lượng**. Bài dùng một bộ số liệu thanh toán giả lập xuyên suốt, có PostgreSQL, Java 17, bảng hướng dẫn phản ứng, ví dụ tính chỉ số, quy trình đánh giá lại và bài tập có lời giải.

> **Nguyên tắc cốt lõi:** Cảnh báo là **tín hiệu cần phân loại và xác minh**, chưa phải bằng chứng đầy đủ về nguyên nhân. Hướng dẫn xử lý tốt phải chỉ rõ **đã biết gì, chưa biết gì, phải bảo vệ gì ngay, ai được quyền làm gì và bằng chứng nào cho phép đóng cảnh báo**.

Các ngưỡng, SLA, số bản ghi và owner trong bài là **giả định học tập**, không phải cấu hình chuẩn chung hay chỉ dẫn tác động lên một hệ thống thanh toán thực. Khi áp dụng production phải có phê duyệt của data/business owners, DBA và đội vận hành liên quan.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **metric, anomaly, alert, incident, finding, business impact và remediation**; không coi một cảnh báo là một incident đã được RCA.
2. Tổ chức các cảnh báo thành nhóm theo **data dimension, failure mode, root-cause domain, source/consumer scope và mức độ ảnh hưởng**.
3. Thiết kế **hợp đồng cảnh báo** với rule/metric ID, định nghĩa tử–mẫu, snapshot, eligibility, baseline, ngưỡng, severity, owner, routing, evidence và action.
4. Chọn **threshold tuyệt đối, tương đối, động và persistence**, có hysteresis/dedup/cooldown để tránh alert storm.
5. Xây **SOP/runbook riêng** cho completeness, validity, accuracy, consistency, uniqueness, timeliness, referential integrity và distribution drift.
6. Tách cảnh báo **dữ liệu có bằng chứng sai** khỏi **UNKNOWN, NOT_EVALUATED, TIMEOUT, thiếu source/reference hoặc checker failure**.
7. Quy định **triage → contain → diagnose → repair → re-evaluate → reconcile → close** với điều kiện và quyền phê duyệt.
8. Thiết kế severity/risk, routing và escalation theo **business impact, criticality, scope, confidence, time-to-harm**, không chỉ theo tỷ lệ lỗi.
9. Tạo bản ghi có thể kiểm toán: raw/source snapshot, rule version, time window, affected logical keys, issue/generation, change log, ticket và notification.
10. Thực hành với PostgreSQL để tạo candidates, dedup theo incident key, kiểm ngưỡng và đối soát count.
11. Sử dụng Java 17 mô phỏng engine quyết định cảnh báo và state machine incident với idempotency.
12. Phân biệt hành vi **HOLD, QUARANTINE, PROVISIONAL, DEFER, CONTINUE_WITH_EXCEPTION** và kết quả publish khác nhau.
13. Điều tra cảnh báo nhiều chiều không nhân **affected records** khi findings overlap.
14. Lập runbook cho false positive, reference outage, stale snapshot, schema change, duplicate delivery, delayed partitions và cảnh báo sai ngưỡng.
15. Xây KPI vận hành như MTTD, MTTA, MTTR, breach rate, repeat incidents, alert precision, unknown coverage và remediation durability.
16. Kiểm thử SOP bằng tình huống, fault injection trên dữ liệu giả, bài tập có đáp án và checklist bàn giao.

## 2. Cảnh báo không đồng nghĩa bản ghi sai

| Đối tượng | Câu hỏi trả lời | Ví dụ | Sai lầm phổ biến |
|---|---|---|---|
| **Metric** | Tình trạng đo được là gì? | `missing_customer_rate=0,60%` | Tự suy root cause |
| **Rule evaluation** | Một rule đã chạy và kết luận gì? | 54/8.970 customer IDs NULL | Bỏ denominator/coverage |
| **Finding** | Đối tượng nào vi phạm với evidence nào? | Payment P101 thiếu Customer ID | Đếm nhiều findings thành nhiều bản ghi |
| **Anomaly** | Có bất thường so baseline? | PSI=0,23 >0,20 | Tự khẳng định dữ liệu sai |
| **Alert** | Điều kiện giám sát nào đã kích hoạt? | `DQ-NULL-01` vượt 0,50% | Gửi tới mọi người |
| **Incident** | Sự cố cần điều phối và quyết định? | Critical feed bị HOLD | Tạo một incident mới mỗi 5 phút |
| **Root cause** | Nguyên nhân được chứng minh? | Producer mapping đổi nullable | Gắn nguyên nhân trước điều tra |
| **Remediation** | Điều chỉnh gì, do ai phê duyệt? | Producer phát source correction | Sửa raw/threshold âm thầm |
| **Recovery evidence** | Vì sao có thể đóng? | Re-evaluation pass + consumer ACK | Đóng khi cảnh báo biến mất |

Ví dụ `CHECK_TIMEOUT`: đây là **thất bại thực thi phép kiểm**. Nếu 50 payments chưa được kiểm vì timeout, không có chứng cứ rằng cả 50 đều thiếu Customer. Một runbook tốt sẽ **ghi data outcome UNKNOWN/NOT_EVALUATED, giữ gate theo rủi ro và yêu cầu retry có giới hạn**, không tạo 50 findings `CUSTOMER_NOT_FOUND` giả.

### 2.1. Tách ba cấp độ trạng thái

**Trạng thái dữ liệu**: `PASS / FAIL / UNKNOWN` ở từng rule. **Trạng thái thực thi**: `COMPLETED / TIMEOUT / RESOURCE_EXHAUSTED / CANCELLED / NOT_EVALUATED_DEPENDENCY`. **Trạng thái công bố/incident**: `FINAL / PROVISIONAL / HOLD / QUARANTINED` và `OPEN / ACKED / MITIGATING / MONITORING / RESOLVED`.

Không được dùng một biến `isValid=false` để đại diện cho cả ba cấp độ. Quy tắc triage và close sẽ sai nếu backend timeout bị hiển thị như “dữ liệu không hợp lệ”.

### 2.2. Cảnh báo phải có hành động có thể quyết định

Một tín hiệu chỉ nên trở thành alert có thể hành động khi có:

- **Tác động hoặc rủi ro rõ**: một trường bắt buộc của giao dịch, báo cáo regulatory hoặc chất lượng báo cáo.
- **Độ tin cậy/coverage xác định**: đã đọc đủ source/reference hay chưa?
- **Owner điều phối rõ**: ai nhận, ai làm, ai phê duyệt?
- **Đường xử lý**: bước kiểm chứng, containment, remediation, revalidation.
- **Điều kiện đóng**: số liệu, thời gian theo dõi, bằng chứng downstream.

Một cảnh báo không thể hành động hoặc lặp lại 100 lần cho cùng nguyên nhân là **alert fatigue**, cần xem lại rule và routing, không chỉ tăng ngưỡng cho bớt ồn.

## 3. Trục phân nhóm: chiều chất lượng × nguồn nguyên nhân × mức khẩn cấp

Phân theo **data-quality dimension** giúp biết **đang kiểm thuộc tính nào**, nhưng chưa đủ để chọn đội xử lý. Một lỗi completeness có thể do producer, ingestion, partition mất, source manifest chưa đóng hoặc checker không chạy.

| Nhóm chính | Nhóm con điển hình | Evidence bắt buộc | Đơn vị xử lý thường gặp |
|---|---|---|---|
| **SOURCE_READINESS** | Partition chưa đóng, manifest thiếu, CDC gap | Expected vs observed partitions, watermark, close status | Source/platform |
| **COMPLETENESS** | Missing rows, required field NULL/blank | Eligible population, expected count, field missing keys | Producer/data steward |
| **VALIDITY** | Sai kiểu, range, regex, Unicode/encoding | Raw/normalized value, field, schema version | Producer/contract |
| **ACCURACY** | Sai so nguồn sự thật, amount mismatch | Authority snapshot, matched pairs, confidence | Business/finance/MDM |
| **CONSISTENCY** | Cross-field, cross-system, state transition | Rule dependency, two sides, as-of | Business + pipeline |
| **UNIQUENESS** | Trùng event, trùng key, conflicting payload | Logical key, payload hash, delivery ID | Producer/idempotency owner |
| **TIMELINESS** | Trễ ingest, event-time SLA, late correction | event/ingest/processing timestamps, watermark | Source/platform |
| **REFERENTIAL** | Orphan, inactive/expired parent, ambiguous SCD2 | Composite key, authority health, valid-time | Producer + reference steward |
| **DISTRIBUTION/DRIFT** | PSI, quantile shift, abrupt null/zero spike | Baseline version, cohort, sample sizes | Analytics/model/data owner |
| **CHECK_EXECUTION** | Timeout, resource exhausted, partial rule | Planned/completed keys, error code, backend health | DQ runner/DBA |
| **PUBLICATION** | Stale metric, missing consumer ACK, wrong policy version | Snapshot/run/publication ID, recipient state | DQ publishing |
| **SECURITY/CONTRACT** | Schema incompatible, unauthorized access, PII exposure | Source/schema version, access/audit trace | Security + contract owner |

Một cảnh báo có thể mang **nhiều tags** nhưng nên có **một primary handling group** tại thời điểm triage. Ví dụ `CUSTOMER_REFERENCE_MISSING` cần primary group REFERENTIAL, có tag COMPLETENESS? nếu thiếu `customer_id` từ child thì primary group COMPLETENESS; nếu child key nonblank nhưng parent không có trong authority CLOSED thì REFERENTIAL.

### 3.1. Đừng nhầm alert group với root cause

- **Observed failure group:** `INVALID_AMOUNT_TEXT`.
- **Hypothesis:** Producer vừa đổi locale decimal.
- **Verified root cause:** Release `producer-v42` dùng dấu phẩy trái data contract và hồi quy trên cùng raw sample.

Ghi hypothesis dưới trường riêng; không xuất `ROOT_CAUSE=PRODUCER_RELEASE` khi chưa có deployment timeline, reproduce hoặc evidence.

### 3.2. Nhóm chính có thể đổi sau triage

Ban đầu có cảnh báo `PAYMENT_REFERENCE_NOT_FOUND`, nhưng kiểm thấy reference snapshot chỉ tải được 8/10 shards. Đó có thể được đổi thành primary `SOURCE_READINESS/REFERENCE_UNAVAILABLE`, giữ liên kết tới alert ban đầu, không xóa dấu vết. Khi source đủ, mới re-evaluate từng payment và xác nhận orphan thật.

## 4. Hợp đồng cảnh báo (alert contract) phải đủ để hành động

Một alert definition không chỉ chứa `metric > threshold`. Nó cần:

| Trường | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| `alert_id` | Định danh alert rule ổn định | `DQ.COMPLETENESS.FIELD_NULL.V1` |
| `rule_id` | Rule nguồn tạo metric | `CUSTOMER_ID_REQUIRED` |
| `metric_id` | Tên metric có semantics | `required_customer_null_rate` |
| `dimension/group` | Nhóm chính và tags | COMPLETENESS |
| `asset/source` | Data product | `PAYMENT_EVENTS` |
| `scope` | Tenant, partition, consumer, window | T1–T2, 09/12/2026 |
| `grain` | Đơn vị metric | Logical payment events |
| `eligibility` | Điều kiện áp dụng | `status=PAID`, source manifest CLOSED |
| `numerator` | Số lượng lỗi | 54 |
| `denominator` | Population hợp lệ để đo | 8.970 |
| `coverage` | Required checks đã hoàn tất? | `8.970/8.970` trong closed shards |
| `snapshot` | Source và reference versions | `PAY-20261209-CLOSE` |
| `threshold` | Giá trị + đơn vị + hướng so sánh | `>0,005` (0,50%) |
| `trigger_policy` | Window/persistence | 2 checks liên tiếp; trừ critical |
| `baseline` | Bối cảnh kỳ trước/seasonality | `baseline-v3` |
| `severity_policy` | P0/P1/P2/P3 hoặc tương đương | P2 mặc định, escalates theo impact |
| `confidence` | Đủ chứng cứ data? | CONFIRMED / PROVISIONAL |
| `first_seen/last_seen` | Theo dõi persistence và MTTD | Timestamp có timezone |
| `correlation_key` | Dedup cùng vấn đề | asset+group+scope+window+policy |
| `owner/backup` | Người trực xử lý/đội dự phòng | Producer on-call + Data Steward |
| `business_gate` | HOLD/PROVISIONAL/quarantine | Theo consumer contract |
| `runbook_url/version` | Hướng dẫn đang áp dụng | `RUNBOOK-COMP-v2` |
| `evidence_ref` | Link/query tới chứng cứ có quyền | Evaluation ledger ID |
| `escalation_policy` | Sau bao lâu và tới ai | Theo severity/rota |
| `close_criteria` | Bằng chứng cần thiết | Source repaired + re-eval |
| `privacy` | Loại dữ liệu được log | No raw PII in alert payload |

Không có `denominator` thì `missing=54` có thể mang nghĩa khác nhau ở tập 500 records và tập 8 triệu records. Không có `coverage` thì `0 FAIL` có thể là **0 lỗi đã tìm thấy** hoặc **không chạy được rule**.

### 4.1. Nên cấu hình theo outcome chứ không theo một chuỗi cảnh báo

Ví dụ:

~~~yaml
alert_id: DQ.COMPLETENESS.CUSTOMER_ID.V1
asset: PAYMENT_EVENTS
rule_id: CUSTOMER_ID_REQUIRED
primary_group: COMPLETENESS
scope_keys:
  - tenant_id
  - business_date
data_grain: logical_payment_event
source_snapshot_required: CLOSED
metric:
  numerator: missing_customer_count
  denominator: eligible_closed_event_count
  comparison: ">"
  threshold_ratio: 0.005
  min_denominator: 100
trigger:
  consecutive_complete_windows: 2
  immediate_if_critical_affected: true
  dedup_key:
    - alert_id
    - asset
    - tenant_id
    - business_date
    - policy_version
severity_policy: RISK_BASED
business_gate_policy: CONSUMER_APPROVED
primary_owner: PAYMENT_PRODUCER_ONCALL
backup_owner: DATA_STEWARD
runbook_id: RUNBOOK-COMP-001
close_requires:
  - SOURCE_EVIDENCE
  - APPROVED_CORRECTION
  - RE_EVALUATION
  - CONSUMER_RECONCILIATION
policy_version: "1.0"
~~~

Đây là **hợp đồng minh họa**. `primary_owner` và các ngưỡng không phải tên nhóm/nội quy thật của đơn vị người học. Với tập nhỏ hơn `min_denominator`, không tự coi tỷ lệ dưới ngưỡng là PASS: cần chính sách **insufficient sample/low confidence**, có thể chuyển sang ngưỡng tuyệt đối.

### 4.2. Định nghĩa sự kiện alert khác phiên bản incident

Một alert evaluation xảy ra mỗi window/checkpoint. **Cùng correlation key** có thể xuất hiện ở 10 lần chạy giám sát. Đây nên là **một incident được cập nhật occurrence_count/last_seen**, không tạo 10 tickets. Nhưng cùng rule trên **tenant khác** hoặc **business window khác** có thể là incident riêng nếu ownership/impact độc lập. Không dùng correlation quá rộng khiến hai sự cố khác nhau bị gộp.

## 5. Mức độ nghiêm trọng và quyền quyết định

Mức độ ưu tiên không suy từ tỷ lệ lỗi đơn thuần. Cần đánh giá:

\[
\text{Risk context} =
(\text{business impact},\text{scope},\text{urgency},
\text{reversibility},\text{confidence},\text{consumer criticality}).
\]

| Cấp minh họa | Đặc trưng | Phản ứng điển hình |
|---|---|---|
| **P0 / Critical** | Đã có tác động lớn đến an toàn, tài chính, pháp lý hoặc mất dữ liệu không thể đảo; cần xử lý tức thời | Incident commander, containment, paging đúng rota và business owner |
| **P1 / High** | Critical gate thiếu bằng chứng/vi phạm đáng kể, nguy cơ downstream gần | Hold/limit publication, phối hợp nhiều owners, ưu tiên revalidation |
| **P2 / Moderate** | Vi phạm có phạm vi rõ, có workaround và hạn sửa | Ticket có owner/SLA, monitor và scheduled fix |
| **P3 / Informational** | Trend/diagnostic, không ảnh hưởng critical consumer trước mắt | Dashboard/task backlog, điều tra theo chu kỳ |

**Không tự mặc định cứ có 9 duplicate payments là đã thu tiền hai lần.** Cần kiểm idempotency/settlement side effects. Nhưng **không được đợi chứng minh thiệt hại mới bảo vệ downstream** nếu duplicate có nguy cơ kích hoạt xử lý tài chính không thể đảo; gate HOLD/STOP cần dựa trên hợp đồng rủi ro đã duyệt.

### 5.1. Quyền hạn tại từng quyết định

| Quyết định | Vai trò có thể chịu trách nhiệm | Lưu ý |
|---|---|---|
| ACK/triage | DQ/on-call | Xác nhận đã nhận, chưa phải resolved |
| Tạm dừng publish | Data product owner hoặc incident delegate | Theo policy và quyền truy cập |
| Quarantine affected keys | Pipeline operator có ủy quyền | Không xóa raw |
| Thay source values | Producer/source owner | Correction versioned, không sửa im lặng |
| Sửa authority/reference | MDM/data steward | Xác minh valid-time và uniqueness |
| Thay ngưỡng/rule | DQ + business approver | Change control, không đổi để đóng alert |
| Backfill/replay | Platform owner + downstream consumer | Idempotency và reconciliation |
| Chấp nhận ngoại lệ | Risk/business owner | Có scope, expiry, residual risk |
| Đóng incident | Incident owner và acceptance owner | Đủ evidence và consumer ACK |

### 5.2. Phân biệt response SLO và data repair SLA

Ví dụ minh họa P1 yêu cầu **ACK trong 15 phút**, containment sớm và cập nhật status định kỳ; nhưng producer correction có thể cần 2 giờ nếu phải điều tra source, còn backfill mất lâu hơn. Không dùng MTTA=15 phút làm cam kết dữ liệu đã sửa trong 15 phút. Thời hạn phải theo severity, ca trực, data contract và business constraints.

## 6. Vòng đời chung: từ signal đến đóng có bằng chứng

~~~mermaid
flowchart TD
 A["DQ metric & evaluation evidence"] --> B{"Đủ nguồn, coverage và rule execution?"}
 B -- "Không" --> C["UNKNOWN / SOURCE_NOT_READY / CHECK_EXECUTION"]
 B -- "Có" --> D{"Vượt trigger policy?"}
 D -- "Không" --> E["Healthy/monitor with context"]
 D -- "Có" --> F["Dedup/correlate alert occurrence"]
 C --> F
 F --> G["ACK + triage + assign owner"]
 G --> H{"Downstream impact imminent?"}
 H -- "Có" --> I["HOLD / quarantine / protective gate"]
 H -- "Không" --> J["Observe + gather evidence"]
 I --> K["Diagnose cause with source/authority"]
 J --> K
 K --> L["Approved correction / fix / exception"]
 L --> M["Versioned re-evaluation & regression"]
 M --> N{"Criteria pass & consumers reconciled?"}
 N -- "Không" --> K
 N -- "Có" --> O["MONITORING / CLOSE + prevention action"]
~~~

Một quy trình tối thiểu có bảy bước:

1. **Detect** — phát hiện metric/candidate, ghi source snapshot, window và rule outcome.
2. **Qualify** — kiểm denominator, coverage, baseline, source/reference readiness và false-positive possibility.
3. **Route/acknowledge** — xác định primary group, severity, owner, backup, deadline và correlation key.
4. **Contain** — bảo vệ downstream theo contract, không tạo side effects sai thêm.
5. **Diagnose/repair** — phân biệt root cause và symptom, sửa bằng versioned change.
6. **Re-evaluate/reconcile** — chạy lại trên nguồn/chính sách tương thích, so issue keys và downstream state.
7. **Close/improve** — có bằng chứng closure, postmortem phù hợp mức nghiêm trọng, cập nhật prevention/test.

### 6.1. Mẫu runbook tối thiểu cho bất kỳ nhóm nào

~~~text
Runbook ID / Version:
Purpose / Alert group / Applicability:
User-visible symptom:
Metric definition and source readiness prerequisites:
Primary owner / Backup / Escalation:
Severity / business gate:
Immediate safety & containment:
Evidence to capture:
Triage decision tree:
Root-cause hypotheses and verification queries:
Approved remediation by cause:
Re-evaluation and replay prerequisites:
Acceptance & closure criteria:
Monitoring period after fix:
Incident/logging/privacy requirements:
Known false positives and constraints:
Related policy/change IDs:
~~~

**Runbook không phải script tự động thực thi không điều kiện.** Một thao tác như terminate query, quarantine giao dịch, replay dữ liệu hoặc sửa MDM có thể tác động thật và cần phê duyệt, quyền hạn, kiểm idempotency. Hướng dẫn nên ghi **“khi nào không được thao tác”** cùng với thao tác đề xuất.

## 7. Bộ dữ liệu xuyên suốt: 10 phân vùng thanh toán

Một data product giả lập `PAYMENT_EVENTS` cho **ngày nghiệp vụ 2026-12-09, múi giờ Asia/Ho_Chi_Minh**, theo contract mỗi partition có **1.000 logical events kỳ vọng**. Tại checkpoint học thuật **2026-12-10 10:20+07**, `P01–P09` đã **CLOSED/EXHAUSTIVE**, `P10` vẫn OPEN và đã quá hạn hoàn tất nguồn **10:10+07**.

| Partition | Expected | Observed | Source status | Known missing after close |
|---|---:|---:|---|---:|
| P01 | 1.000 | 995 | CLOSED | 5 |
| P02 | 1.000 | 995 | CLOSED | 5 |
| P03 | 1.000 | 1.000 | CLOSED | 0 |
| P04 | 1.000 | 990 | CLOSED | 10 |
| P05 | 1.000 | 1.000 | CLOSED | 0 |
| P06 | 1.000 | 995 | CLOSED | 5 |
| P07 | 1.000 | 1.000 | CLOSED | 0 |
| P08 | 1.000 | 995 | CLOSED | 5 |
| P09 | 1.000 | 1.000 | CLOSED | 0 |
| **P10** | **1.000** | **970** | **OPEN/late** | **Chưa kết luận 30 missing** |
| **Tổng** | **10.000** | **9.940** | **9/10 CLOSED** | **30 confirmed closed gap** |

- Trong **9 phân vùng CLOSED**, expected=**9.000**, observed=**8.970**, thiếu **30 logical events có đủ nguồn để xác minh count** theo fixture.
- P10 có **970/1.000 observed**, còn 30 chỉ là **chênh lệch tạm thời của nguồn OPEN**, không có bằng chứng final 30 events thật sự thiếu. Nếu deadline nguồn đã qua, tạo **SOURCE_READINESS_LATE** cho P10; không trộn vào `CLOSED_RECORD_GAP`.
- Tổng observed là **8.970+970=9.940**, tổng source expected=10.000. Không nói “60 bản ghi đã xác nhận thiếu” vì 30 thuộc P10 OPEN.
- Các tỷ lệ data-quality chi tiết chỉ được tính trên **8.970 logical events ở 9 CLOSED partitions**, với từng rule hoàn tất và nguồn tham chiếu tương thích; 970 events OPEN không tự động được PASS hoặc FAIL.

### 7.1. Các finding counts được xác định trong closed cohort

| Rule/group | Numerator | Denominator | Rate hoặc giá trị | Ngưỡng ví dụ |
|---|---:|---:|---:|---:|
| `CLOSED_RECORD_GAP` / completeness | 30 | 9.000 expected | **0,333%** | >0,20% |
| `CUSTOMER_ID_NULL` / completeness | 54 | 8.970 observed | **0,602%** | >0,50% |
| `INVALID_AMOUNT_TEXT` / validity | 18 | 8.970 | **0,201%** | >0,15% |
| `CUSTOMER_REF_MISSING` / referential | 27 | 8.970 | **0,301%** | >0,20% |
| `DUPLICATE_EVENT_KEY` / uniqueness | 9 | 8.970 | **0,100%** | >0% |
| `STATUS_CONFLICT` / consistency | 12 | 8.970 | **0,134%** | >0,10% |
| `LATE_AFTER_SLA` / timeliness | 45 | 8.970 | **0,502%** | >0,40% |
| `AMOUNT_MISMATCH_SAMPLE` / accuracy | 6 | **300 verified sampled** | **2,00% sample** | >1,00% sample |
| `AMOUNT_DISTRIBUTION_PSI` / drift | — | Baseline/current bins | **0,23 PSI** | >0,20 PSI |

Các finding counts được tạo độc lập từ dữ liệu synthetic và **có thể overlap trên cùng event**. Không cộng \(54+18+27+9+12+45+6\) rồi gọi là số bản ghi lỗi duy nhất. `AMOUNT_MISMATCH_SAMPLE` có **mẫu số 300** khác `8.970`; tỷ lệ 2% **không thể ngoại suy chính xác** thành 179 bản ghi sai nếu chưa có thiết kế lấy mẫu và khoảng không chắc chắn. PSI 0,23 là **chỉ số phân phối**, không phải 23% bản ghi sai.

### 7.2. Tỷ lệ cần đọc đúng

\[
\mathrm{ClosedRecordGap}
=\frac{30}{9000}\times100
=\boxed{0{,}333\%},
\]

\[
\mathrm{CustomerIdNullRate}
=\frac{54}{8970}\times100
\approx\boxed{0{,}602\%},
\]

\[
\mathrm{AccuracyMismatchSampleRate}
=\frac6{300}\times100
=\boxed{2{,}00\%}.
\]

Với partition P10, `30/1000=3%` chỉ là **current observed gap**, không phải final missing rate; phải lưu `SOURCE_OPEN/UNKNOWN_FINAL_MISSING` và đối chiếu sau source close. Nếu một required checker chưa chạy, các data rates của nhóm ấy cũng phải hiển thị **NOT_EVALUATED/COVERAGE_GAP** thay vì tự 0%.

### 7.3. Nhãn incident không bằng kết luận root cause

Bộ số liệu có thể sinh **9 alert candidates về data metrics** và **1 readiness alert cho P10** (nếu trigger policy ví dụ là immediate). Đây là **10 tín hiệu khác loại**, không nhất thiết tạo 10 sự cố độc lập: có thể cùng một producer release gây field null và invalid amount, hoặc một incident nguồn gây nguồn trễ và false reference alert. Để correlate phải có **evidence** về shared deployment/time/lineage, không chỉ thấy các metric tăng cùng lúc.

**Lưu ý về trigger:** Các số liệu so ngưỡng chỉ tạo **candidate breach tại một checkpoint**. Nếu policy yêu cầu hai lần liên tiếp, chưa được tự tuyên bố 9 paging alerts đã kích hoạt từ một lần đo. Phần SQL phía sau sẽ cố ý dùng **immediate trigger cho fixture** để thực hành; production cần persistence/hysteresis được phê duyệt.


## 8. Runbook nhóm SOURCE_READINESS: phân vùng chưa đóng, manifest thiếu, CDC gián đoạn

**Tín hiệu:** `SOURCE_PARTITION_NOT_CLOSED`, `EXPECTED_PARTITION_MISSING`, `CDC_GAP`, `REFERENCE_NOT_EXHAUSTIVE`, `WATERMARK_STALLED`. **Mục tiêu:** xác minh phạm vi nguồn và khả năng kết luận âm trước khi tính DQ rates cuối kỳ.

| Hạng mục | Hướng dẫn |
|---|---|
| **Điều kiện đầu vào** | Publisher/source manifest, expected partitions, close time, watermark, source retry status |
| **Check nhanh** | Có bao nhiêu partition expected/observed/CLOSED? Ở P10: OPEN quá deadline 10:10 tại checkpoint 10:20 |
| **Lỗi phải tránh** | Gắn 30 record gap P10 thành confirmed missing khi source vẫn OPEN |
| **Owner chính** | Source platform/ingestion on-call; DQ owner theo dõi evidence |
| **Containment** | Giữ P10 ở `PENDING/UNKNOWN`, không chứng nhận quality metrics toàn kỳ |
| **Investigation** | Producer backlog, CDC offset lag, failed shards, schema/source throttling, checkpoint, network, manifest version |
| **Remediation** | Khôi phục luồng/partition, đối soát expected key-set, xác nhận close và watermark bằng publisher evidence |
| **Recheck** | Chỉ sau source-close mới chạy rule về completeness, validity, reference trên P10 |
| **Closure** | Manifest P10 CLOSED/EXHAUSTIVE; 1.000 expected keys đối soát với kết quả, re-evaluation hoàn tất, downstream nhận bản mới |

### 8.1. Quy trình chi tiết

1. Xem chính xác `(source,tenant,partition,business_window,manifest_version)`; tránh dùng trạng thái “all green” toàn nguồn thay cho P10.
2. Kiểm producer có **công bố expected IDs/count** hay chỉ một ước lượng. Một `count=1000` chưa chắc đủ nếu có bản ghi thiếu và trùng bù nhau.
3. So `source_published_at`, `partition_closed_at`, `watermark` và `ingested_at`. Nếu mốc deadline 10:10 đã qua tại 10:20, mở incident nguồn trễ với owner.
4. Ghi **30 unmatched-by-count ở P10** là “temporary gap” và **completeness final=NOT_EVALUATED_SOURCE_OPEN**.
5. Nếu downstream là report không critical, chỉ phát hành phần **P01–P09 closed scope** với nhãn và denominator rõ. Nếu consumer yêu cầu **toàn bộ 10 partitions**, thực hiện HOLD theo contract.
6. Khôi phục partition/backfill, đối chiếu source manifest bằng **key sets** và counts, xử lý duplicate/retractions.
7. Khi P10 thực sự CLOSED, chạy lại DQ checks trên snapshot xác định, phát hành kết quả có generation mới; không tự giữ tỷ lệ cũ từ P01–P09 như full-scope final.

**Không làm:** tự chèn 30 bản ghi giả, tự set `is_closed=true` trong control table, sửa deadline để cảnh báo mất màu, hay dùng `COUNT(*)` trên sink làm bằng chứng không thiếu nếu source manifests chưa chốt.

### 8.2. Phân biệt readiness của child source và reference source

Một `CUSTOMER_REF_MISSING` khi **Customer MDM chưa CLOSED** phải được chuyển sang **UNKNOWN_REFERENCE_NOT_READY**. Khi **payment source chưa CLOSED**, population denominator chưa cố định. Hai trường hợp đều ảnh hưởng độ tin cậy kết quả nhưng cần owner/khôi phục khác nhau.

## 9. Runbook nhóm COMPLETENESS: thiếu bản ghi và thiếu trường bắt buộc

**Tín hiệu:** `CLOSED_RECORD_GAP`, `REQUIRED_FIELD_NULL`, `MISSING_PARTITION`, `MISSING_EVENT_INTERVAL`, `NULL_SPIKE`. Cần tách **missing entire logical records** với **present records thiếu field**.

### 9.1. Missing records ở closed shards

Ở P01–P09 có **9.000 expected, 8.970 observed**, gap=30. Hướng dẫn:

1. **Chốt denominator:** xác nhận source manifest có 9.000 logical keys, snapshot CLOSE không còn dữ liệu chờ.
2. **Dựng key diff:** sử dụng `expected_keys EXCEPT observed_keys` hoặc `NOT EXISTS` theo đúng tenant/partition/event ID, không chỉ dựa vào chênh lệch `COUNT(*)`.
3. **Tách duplicate bù thiếu:** nếu observed count đủ 9.000 nhưng có 10 event trùng và 10 event thiếu, `COUNT(*)` vẫn đẹp. Distinct key-set là nguồn evidence tốt hơn.
4. **Khoanh vùng:** P01 thiếu 5, P02 5, P04 10, P06 5, P08 5; ưu tiên xem shard/retry ingestion theo các phân vùng này.
5. **Containment:** giữ full-scope publication nếu missing làm sai doanh thu/đối soát; các metrics subset vẫn phải mang label incomplete.
6. **Root-cause verification:** producer chưa gửi? transport drop? filter sai eligibility? sink write fail? partition index lỗi? dataset bị replace?
7. **Repair:** producer/ingest owner re-emit/replay đúng missing keys, có idempotency; không tự fabricate values.
8. **Closure:** key-set diff=0 hoặc exception có phê duyệt, manifest/sink reconciled, downstream figures và side effects đã kiểm.

SQL phác thảo trên schema expected keys giả định:

~~~sql
-- Những bảng sau là KHÁI NIỆM của pipeline thật,
-- không phải TEMP fixture metric ở phần thực hành.
SELECT e.tenant_id,e.partition_id,e.event_id
FROM expected_payment_keys AS e
WHERE e.business_date=DATE '2026-12-09'
  AND NOT EXISTS (
    SELECT 1
    FROM observed_payment_keys AS o
    WHERE o.tenant_id=e.tenant_id
      AND o.partition_id=e.partition_id
      AND o.event_id=e.event_id
      AND o.source_snapshot_id=e.source_snapshot_id
  );
~~~

Muốn xử lý cases retraction/correction, phải định nghĩa versioned key set; không dùng một raw attempt trùng như một logical event mới.

### 9.2. Missing required field trên bản đã có

Ở 8.970 records closed, **54 thiếu `customer_id`**. Cách xử lý:

| Phần việc | Câu hỏi/chứng cứ |
|---|---|
| **Xác minh** | `NULL`, empty, whitespace, JSON missing hay mapper đã thay đổi? |
| **Scope** | Source version, tenant, channel, partition, producer release |
| **Rule** | Trường bắt buộc với mọi status hay chỉ `PAID`? |
| **Impact** | Bản ghi cần kiểm referential có bị `NOT_EVALUATED_DEPENDENCY` không? |
| **Owner** | Producer có dữ liệu gốc để bổ sung? |
| **Repair** | Correction đúng source ID, không auto gán Customer bất kỳ |
| **Recheck** | Completeness PASS + reference check + các rules phụ thuộc |
| **Close** | Các 54 events được sửa/ngoại lệ rõ + đối soát downstream |

Tỷ lệ `54/8970≈0,602%` vượt threshold 0,50%, nhưng còn cần check **minimum denominator, 2-window persistence** theo policy thực tế và critical subset impact. Nếu số thiếu nằm trên giao dịch quan trọng, có thể HOLD ngay; nếu chỉ metadata bổ sung không critical, một data product có thể vẫn PROVISIONAL.

### 9.3. Khi nào không nên “điền giá trị mặc định”?

Tự điền `customer_id='UNKNOWN'` làm field nonblank nhưng không có nghĩa parent hợp lệ. Tự điền `amount=0` có thể biến lỗi nguồn thành sai doanh thu. Imputation chỉ được thực hiện khi **data contract, method, confidence, business approval và lineage** cho phép; không dùng để dập alert.

## 10. Runbook nhóm VALIDITY: định dạng, chuyển kiểu, miền giá trị

**Tín hiệu:** `INVALID_AMOUNT_TEXT`, `DATE_PARSE_ERROR`, `ENUM_UNRECOGNIZED`, `SCHEMA_TYPE_MISMATCH`, `UNICODE_LENGTH_INVALID`. Trong fixture có **18 amount text không hợp lệ** trên **8.970 closed records** (0,201% >0,15%).

### 10.1. Checklist triage

1. So **raw payload** với schema version và producer release; không chỉ nhìn một value đã được normalized/cast.
2. Tách **MISSING_FIELD/NULL** khỏi **INVALID_TEXT** và **TYPE_OVERFLOW**.
3. Kiểm locale/case/Unicode/byte-length/decimal separators/timezone policies.
4. Lấy sample an toàn từ 18 keys, kiểm patterns cụ thể; không log PII/secret.
5. Xác định **converter bug** hay **producer phá contract**. Nếu Java dùng `int` cho amount đáng lẽ `long`, có thể phải sửa converter, không phải producer.
6. Phân biệt **conversion failure** với **đã chuyển được nhưng business range FAIL**.
7. Containment: giữ rejected records trong durable quarantine, không chuyển số lỗi thành 0 hoặc `Instant.now()`.
8. Repair/re-evaluation: producer correction có source version, hoặc parser policy change có golden compatibility tests.
9. Closure: toàn bộ 18 issues được giải quyết hoặc approved exception; typed values đúng, downstream business checks đã chạy.

| Ví dụ | Nhóm | Lý do |
|---|---|---|
| `"12x00"` amount | Conversion validity | Không là integer text hợp đồng |
| `"9223372036854775808"` sang long | Type range | Tràn signed long |
| `"-200"` sang long | Business rule sau conversion | Chuyển được; có thể sai PAID amount |
| `"2026-02-30T09:00:00+07:00"` | Date-time conversion | Ngày không tồn tại |
| `"2026-12-09T09:00:00"` thiếu offset | Representation | Không được tự gán timezone |
| `"1,234"` khi yêu cầu canonical integer | Representation policy | Không tự đoán locale |

**Không làm:** catch mọi `Exception` và trả `INVALID_BUSINESS_DATA`; đổi parser thành lenient để số invalid giảm; bỏ 18 rejected records khỏi raw denominator rồi báo pass rate tăng.

### 10.2. Chỗ đứng của owner

Nếu root cause là thay đổi schema không tương thích, **producer + contract owner** cần phối hợp. Nếu converter bị bug do thư viện, **data platform** chịu trách nhiệm fix. Nếu value parse thành công nhưng vượt ngưỡng nghiệp vụ, route sang **business rule owner**. Runbook cần cho phép **chuyển nhóm sau xác minh**, không tự mặc định lỗi luôn ở producer.

### 10.3. Đóng alert theo cùng policy

Một bản ghi từ `"12x00"` được correction thành `"12000"` mới **PARSED**; vẫn cần kiểm `amount>0`, currency/status, Customer MDM, duplicates và effective time. **“Parse được” không đồng nghĩa “đủ điều kiện publish”.**

## 11. Runbook nhóm ACCURACY: sai khác với nguồn có thẩm quyền

**Tín hiệu:** `AMOUNT_MISMATCH_VS_LEDGER`, `CUSTOMER_IDENTITY_CONFLICT`, `SOURCE_OF_TRUTH_DISAGREEMENT`, `REFERENCE_QUALITY_DEGRADED`. Đây là nhóm có nguy cơ **false certainty** cao vì người kiểm dễ tin một bảng “master” chưa chắc có thẩm quyền.

Trong fixture, kiểm **mẫu 300 logical payments** với settlement ledger được giả định có thẩm quyền và phát hiện **6 bất đồng** (**2% sample**) so với threshold **1% sample**. Không suy ra 2% toàn tập là một sự thật đã được xác nhận cho 8.970 events.

### 11.1. Trước tiên xác minh “sự thật tham chiếu”

- Ai sở hữu ledger? Là **settled amount** hay **authorized amount**, có cùng nghĩa với amount ở source không?
- Reference snapshot và `as_of` có cùng transaction cut-off với payment event không?
- Có refund/fee/currency/tax/rounding/FX conversion khiến amount khác hợp lệ không?
- Join theo `tenant+payment_id+business_version` hay chỉ amount/date gần đúng?
- Sample có ngẫu nhiên không, stratified hay oversample critical amounts? Có selection bias không?
- Reference có lỗi/correction chưa đồng bộ không? Có khả năng sai ở **cả hai phía** không?

### 11.2. Hành vi chuẩn

1. **Kiểm confidence:** nguồn authority và khả năng tái lập 6 mismatches.
2. **Khoanh sự khác biệt:** theo tenant, channel, amount band, merchant, data version; phân biệt đơn vị VND và minor units.
3. **Assess impact:** có đi vào báo cáo tài chính/settlement/customer-facing balance không? Nếu có, kích hoạt critical gate và phối hợp finance/owner.
4. **So chứng cứ nguồn:** original signed event, settlement record, adjustment/reversal, correction lineage.
5. **Chỉ sửa đúng hệ được chủ sở hữu xác nhận**; không ép source khớp reference khi reference sai.
6. **Re-evaluate:** đối soát từng payment IDs, xác nhận số tiền và downstream balances.
7. **Publish:** giữ phạm vi sample và statistical uncertainty; nếu phải kết luận toàn tập, nâng kiểm sang full population/approved sampling inference.

**Không làm:** lấy `6/300=2%` nhân `8.970` và kết luận chính xác **179 bản ghi sai**. Dùng sampling method có inclusion probabilities/confidence intervals nếu muốn ước lượng; kể cả ước lượng cũng không thay bằng chứng theo từng record.

### 11.3. Mẫu tìm mismatch sau khi cả hai phía đã normalize đúng

~~~sql
-- Schema minh họa, không phải TEMP metrics fixture.
SELECT
    e.tenant_id,e.payment_id,
    e.amount_vnd AS source_amount_vnd,
    l.settled_amount_vnd,
    l.ledger_snapshot_id
FROM payment_events_verified AS e
JOIN settlement_ledger_verified AS l
  ON l.tenant_id=e.tenant_id
 AND l.payment_id=e.payment_id
 AND l.transaction_version=e.transaction_version
WHERE e.currency='VND'
  AND l.currency='VND'
  AND e.amount_vnd IS DISTINCT
      FROM l.settled_amount_vnd;
~~~

Phải chứng minh hai trường cùng **business definition** trước khi so. `IS DISTINCT FROM` phân biệt null, nhưng một phía null còn cần cách phân loại **missing** riêng, không tự gọi một con số sai accuracy nếu không có amount để so.

## 12. Runbook nhóm CONSISTENCY: mâu thuẫn trường, hệ thống hoặc trạng thái

**Tín hiệu:** `STATUS_CONFLICT`, `AMOUNT_CURRENCY_INCONSISTENT`, `ORDER_PAYMENT_STATE_MISMATCH`, `EVENT_SEQUENCE_VIOLATION`. Fixture có **12/8.970 records** với status conflict theo rule đã chốt (0,134% >0,10%).

### 12.1. Phải nêu rõ quan hệ logic

Một payment event `status=PAID` trong source A nhưng `order_state=CANCELLED` trong source B có thể có nhiều diễn giải:

- B xử lý hoàn tiền sau thanh toán và hai mốc `as_of` khác nhau.
- Event A đến muộn, B đã chuyển trạng thái hợp lệ.
- Producer mapping trạng thái sai.
- Hai hệ dùng **khác định nghĩa** `PAID`/`SETTLED`.
- Cùng business object nhưng join sai identity/tenant.

Không được suy “source B sai” chỉ vì nó là hệ đối chiếu; cần contract về **allowed state transitions**, thời điểm business và event ordering.

### 12.2. Triage theo đường kiểm chứng

1. Pin order/payment ID, tenant, source versions, event-time/processing-time và authority.
2. Kiểm hai dữ liệu đang mô tả **cùng đối tượng và cùng business milestone** không.
3. Kiểm cross-field invariants: `PAID⇒amount>0`, `REFUNDED⇒refund_authorization_exists`, sequence hợp lệ.
4. Xác định việc **join sai** hay **trình tự đến lệch** có tạo false conflict không.
5. So lifecycle event ledger, không chỉ snapshot current.
6. Contain affected state transitions và báo downstream nếu có double execution risk.
7. Chọn owner của nguồn thật sự cần sửa sau khi xác minh causal history.
8. Re-evaluate theo as-of snapshot mới, kiểm không còn xung đột và không tạo regression.
9. Closure phải chứng minh **state machine** nhất quán, không chỉ làm hai text fields giống nhau.

### 12.3. Query minh họa state invariant

~~~sql
SELECT tenant_id,payment_id,status,amount_vnd
FROM payment_events_typed
WHERE (status='PAID' AND amount_vnd<=0)
   OR (status='REFUNDED'
       AND refund_authorization_id IS NULL);
~~~

Đây là schema giả định. Nếu amount chưa parse, rule liên quan là `NOT_EVALUATED_DEPENDENCY`, không tự chấm `amount<=0` là FALSE rồi cho PASS. Nếu trạng thái được chỉnh sửa sau kỳ đóng, phải version restatement rõ.

## 13. Runbook nhóm UNIQUENESS: delivery trùng, logical key trùng, xung đột payload

**Tín hiệu:** `DUPLICATE_EVENT_KEY`, `CONFLICTING_DUPLICATE`, `NON_IDEMPOTENT_REPLAY`. Fixture có **9 events bị ảnh hưởng** theo logical-key uniqueness check ở closed cohort (0,100%); threshold là **>0%** vì pipeline giả định unique event identity.

### 13.1. Phân biệt bốn trường hợp

| Trường hợp | Đặc trưng | Hành động |
|---|---|---|
| **Delivery duplicate** | Same logical key, same source version/payload hash, at-least-once transport | Dedupe có audit; không tính doanh thu hai lần |
| **Logical duplicate** | Hai raw records cùng business key nhưng metadata/version khác | Xác minh authority/canonicalization |
| **Conflicting duplicate** | Same key/version nhưng payload khác | Hold, producer investigation, preserve both evidence |
| **Intentional correction** | Same business object, new **approved version** | Supersede theo event-time/version, không gọi duplicate nếu contract cho phép |

Tỷ lệ `9/8970` là **affected logical-event count**, không phải “có chín raw extra deliveries” theo mặc định; để biết chính xác có bao nhiêu thừa phải đếm attempts và conflict groups riêng.

### 13.2. Runbook tránh double side effects

1. Tìm **dedup key** chuẩn: `(tenant_id,source_system,payment_id,source_event_version)` hoặc business transaction ID tương ứng.
2. So payload hashes/canonical fields, production event ID, ingest retry ID và timestamps.
3. Trước khi replay, kiểm downstream **idempotency key và settlement side effects**; nếu chưa chắc chắn, HOLD giao dịch liên quan.
4. Với exact retry, giữ một logical event theo contract, đánh dấu các attempt là duplicate transport; không xóa raw evidence.
5. Với payload conflict, escalate producer/business; không chọn arbitrarily latest record nếu chưa có supersession semantics.
6. Xác minh unique constraint/upsert/concurrency ở sink; kiểm race conditions và checkpoint restore.
7. Sửa đúng upstream event version hoặc idempotency logic; ghi change ID, replay plan.
8. Đối soát affected payment IDs, invoice/settlement ledger, audit trails và consumer ACK.
9. Closure khi uniqueness invariant và downstream side effects được xác minh, không còn double-count/double-charge risk.

SQL tìm nhóm logical key trùng, trên schema giả định:

~~~sql
SELECT
  tenant_id,source_system,payment_id,
  COUNT(*) AS delivery_rows,
  COUNT(DISTINCT payload_hash) AS payload_variants
FROM payment_raw_deliveries
WHERE business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,payment_id
HAVING COUNT(*)>1;
~~~

**Chú ý:** Nếu `payload_hash` có NULL, `COUNT(DISTINCT payload_hash)` không đếm NULL, nên cần completeness validation và hash canonicalization riêng; không dùng một hash thiếu để kết luận identical payload. Chỉ một grouping query chưa phân biệt retries với versioned corrections.

### 13.3. Không cho việc dedupe làm mất dữ liệu thật

Nếu hai payments hợp lệ cùng amount, cùng customer, cùng timestamp gần nhau nhưng **payment_id khác**, không được gộp vì “trông giống nhau”. Đó là lỗi false positive của entity matching/dedup. Chính sách fuzzy dedup cần nhiều bằng chứng, threshold và human review; không dùng exact-key idempotency rule để giả thiết hai giao dịch gần nhau là một.


## 14. Runbook nhóm TIMELINESS: trễ dữ liệu, stale snapshot và event-time

**Tín hiệu:** `LATE_AFTER_SLA`, `PARTITION_COMPLETION_LATE`, `WATERMARK_STALL`, `STALE_REFERENCE`, `EVENT_TIME_FUTURE_SKEW`. Trong fixture có **45/8.970 events** thuộc closed cohort vượt SLA về thời điểm nhận so với event-time (0,502% >0,40%).

**Đừng nhầm:** `LATE_AFTER_SLA` trên **45 events đã biết** khác `SOURCE_PARTITION_NOT_CLOSED` của P10. Cái thứ nhất đã quan sát event nhưng nhận trễ; cái thứ hai thiếu chứng cứ rằng nguồn đã xuất bản đủ population.

### 14.1. Các loại mốc thời gian cần thu

| Mốc | Dùng để làm gì? | Sai lầm |
|---|---|---|
| `event_at` | Thời điểm sự kiện nghiệp vụ | Dùng nó như giờ ingest |
| `produced_at` | Khi producer phát message | Không đồng nhất với business event time |
| `ingested_at` | Khi pipeline nhận | Bỏ queue/network delay |
| `processed_at` | Khi validator xử lý | Không tự là thời điểm phát sinh |
| `source_closed_at` | Khi publisher chốt source snapshot | Bỏ qua lúc nguồn còn OPEN |
| `watermark` | Biên kết luận theo event-time với chính sách late allowance | Watermark không đảm bảo mọi event đã tới tuyệt đối |
| `published_at` | Khi kết quả DQ tới consumers | Không đồng nhất với ingestion SLA |
| `correction_recorded_at` | Khi correction được biết | Không tự thay event-time gốc |

Một SLA minh họa `ingested_at-event_at ≤10 phút` chỉ có ý nghĩa khi clocks/offsets được chuẩn hóa và xác định cách xử lý negative skew. Nếu `event_at` là thời gian khách hàng bấm nút offline còn `ingested_at` lúc reconnect, hợp đồng khác. Không tự dùng `processed_at-event_at` thay cho ingestion delay nếu queue lag lớn.

### 14.2. Triage và khắc phục

1. Kiểm raw timestamps parse được và timezone/clock synchronization; data time invalid thuộc VALIDITY.
2. Đo latency theo **source/tenant/partition/cohort**; tách network delay, producer buffering, CDC lag, consumer backlog và clock skew.
3. Phân biệt **event quá hạn nhưng đã tới**, **chưa có event**, **source chưa closed**, **late correction sau kỳ đã công bố**.
4. Kiểm watermark allowed lateness, idle partitions và grace period đã được data contract xác nhận.
5. Containment: nếu critical real-time decision, hạn chế sử dụng stale snapshots; nếu batch report không critical, có thể PROVISIONAL với age và coverage.
6. Repair: khôi phục backlog, tăng capacity có kiểm soát, sửa timestamp producer hoặc pipeline ordering khi có root cause.
7. Reconcile: backfill đúng windows, tạo correction/restate phiên bản mới khi dữ liệu muộn làm đổi số đã công bố.
8. Closure: xác nhận event-time/ingest-time policy, latency SLO và downstream ACK cho các windows bị ảnh hưởng.

SQL kiểu PostgreSQL trên bảng giả định:

~~~sql
SELECT
    tenant_id,partition_id,
    COUNT(*) FILTER (
      WHERE ingested_at-event_at > INTERVAL '10 minutes'
    ) AS late_event_n,
    COUNT(*) AS observed_event_n
FROM payment_event_times
WHERE source_snapshot_status='CLOSED'
GROUP BY tenant_id,partition_id;
~~~

Query trên chỉ minh họa **ingest lag theo event timestamps hợp lệ**; cần kiểm clock skew, retry/dedup, snapshot/timezone và business applicability trước khi dùng làm SLO production.

### 14.3. Không sửa event-time để đẹp tỷ lệ

Gán mọi `event_at=ingested_at` có thể làm latency luôn 0 nhưng phá business time, window attribution và audit. Nếu raw time sai thực sự, source owner phát correction có chứng cứ; nếu sự kiện hợp lệ nhưng đến muộn, xử lý bằng **late-event policy**, không làm mất lịch sử.

## 15. Runbook nhóm REFERENTIAL: orphan, parent inactive và source of truth

**Tín hiệu:** `CUSTOMER_REF_MISSING`, `PARENT_NOT_EFFECTIVE`, `PARENT_INACTIVE`, `AMBIGUOUS_PARENT`, `REFERENCE_NOT_READY`. Trong fixture **27/8.970 events** có child key nonblank nhưng chưa match authoritative Customer theo rule referential (0,301% >0,20%), **giả định MDM đã CLOSED và evaluation hoàn tất**.

### 15.1. Không gọi tất cả “không nối được” là orphan

| Trường hợp | Phân loại | Hành động |
|---|---|---|
| Child `customer_id` NULL/blank | COMPLETENESS | Producer bổ sung key |
| Child key nonblank, parent thật sự không tồn tại trong CLOSED MDM | REFERENTIAL / ORPHAN | Xác minh source mapping hoặc MDM identity |
| Parent tồn tại ở tenant khác | Wrong namespace / orphan in correct scope | Giữ tenant; không join chéo |
| Parent có lịch sử nhưng hết hiệu lực ở business date | TEMPORAL_REFERENCE | MDM valid-time steward |
| Parent inactive, policy yêu cầu ACTIVE | PARENT_INACTIVE | Business status policy owner |
| Có hai ACTIVE SCD2 rows overlap | AMBIGUOUS_REFERENCE | Steward giải conflict, không LIMIT 1 |
| MDM shard chưa closed/authority unavailable | UNKNOWN_REFERENCE | Chờ source, không fake orphan |
| Lookup timeout | CHECK_EXECUTION/TIMEOUT | Runner/DBA, không data FAIL |

### 15.2. Hướng dẫn vận hành

1. Pin `(tenant,customer_id,identity_namespace,as_of_business_date,reference_snapshot)`.
2. Kiểm child ID có giá trị và đúng format; không đánh trùng missing child thành missing parent.
3. Kiểm MDM authority, scope, CLOSED/EXHAUSTIVE và reference health; nếu không đủ → UNKNOWN, escalate source availability.
4. Chạy `NOT EXISTS` với full tenant/namespace predicate để xác nhận physical orphan; dùng temporal join/eligible parent counts để phân biệt expired, inactive, ambiguous.
5. Kiểm các event bị ảnh hưởng có critical downstream identity/billing risk không, áp HOLD khi cần.
6. Điều tra source mapping và MDM lineage; không tự tạo “ghost Customer” hoặc chuyển tenant cho khớp.
7. Chỉ sửa child ID/MDM history qua approved versioned correction.
8. Re-evaluate trên source/reference snapshots đúng as-of, đối soát từng affected ID và downstream uses.
9. Closure có evidence **đúng một eligible parent** hoặc ngoại lệ đã phê duyệt, không chỉ “lookup trả 1 row” khi SCD2 conflict.

### 15.3. Khung NOT EXISTS

~~~sql
SELECT
    p.tenant_id,p.payment_id,p.customer_id
FROM payment_events_typed AS p
WHERE p.customer_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM customer_mdm_snapshot AS c
    WHERE c.snapshot_id=p.reference_snapshot_id
      AND c.tenant_id=p.tenant_id
      AND c.customer_id=p.customer_id
      AND c.valid_from<=p.business_date
      AND (
        c.valid_to IS NULL
        OR p.business_date<c.valid_to
      )
      AND c.customer_status='ACTIVE'
  );
~~~

**Lưu ý:** Query này cho biết **không có ACTIVE parent tại as-of**, không chứng minh **physical parent hoàn toàn không tồn tại**. Phải chạy sau reference readiness gate; các parent conflict có ≥1 match nên không xuất hiện ở đây, cần thêm `COUNT eligible parents>1`.

### 15.4. Đóng theo đúng điều kiện

Nếu 27 findings giảm về 0 do **MDM service outage** làm mọi lookup bị skip, đó **không phải phục hồi**. Chỉ đóng khi đã xác nhận MDM closed/healthy, checks completed, affected IDs re-evaluated, những parent sai được sửa hoặc exception chính thức, và downstream reconciled.

## 16. Runbook nhóm DISTRIBUTION/DRIFT: bất thường phân phối chưa phải lỗi record

**Tín hiệu:** `AMOUNT_DISTRIBUTION_PSI`, `NULL_SPIKE`, `HIGH_CARDINALITY_SHIFT`, `QUANTILE_SHIFT`, `SEASONAL_BASELINE_BREAK`. Fixture có `PSI=0,23` vượt ngưỡng minh họa `0,20`.

### 16.1. Trước khi báo sai phải kiểm baseline

- Baseline có **cùng tenant/source, business calendar, mùa vụ và eligibility** không?
- Có đổi đơn vị tiền, currency mix, segmentation, schema hoặc cách chuẩn hóa amount không?
- Có ít nhất một phần dữ liệu thuộc **P10 chưa closed** làm current distribution bị lệch do population chưa đủ không?
- Có đủ sample size/cell count cho từng bin không? Bins, smoothing và policy xử lý zero counts có version không?
- Có lỗi instrumentation/pipeline hơn là drift thật không?
- PSI phản ánh chênh lệch **phân phối**, không chứng minh mỗi record đang sai.

### 16.2. Công thức và cách hiểu giới hạn

PSI thường có dạng:

\[
\mathrm{PSI}=
\sum_i
(p_i-q_i)\ln\left(\frac{p_i}{q_i}\right),
\]

với \(p_i,q_i\) là tỷ trọng trong từng bin của hai phân phối (quy ước chiều có thể đảo đồng thời hai vế trong mỗi hiệu). Công thức đòi các xác suất dương hoặc có **smoothing policy** cho bin bằng 0, và cùng hệ thống bins. `PSI=0,23` không phải “23% số bản ghi hỏng”; mức nghiêm trọng phụ thuộc consumer sensitivity và chất lượng baseline.

### 16.3. SOP

1. Kiểm current source và baseline đã đủ/CLOSED ở cùng scope. Không đánh giá drift từ partial P10 như full source.
2. Kiểm phiên bản binning, normalization, sample sizes, cohort selection và baseline provenance.
3. So các phân vị, histogram, missing/zero rates, currency mix, theo tenant/channel.
4. Liên hệ deployment/release/campaign/seasonality đã biết; phân biệt **legitimate business shift** với data pipeline mapping lỗi.
5. Nếu downstream analytics/model nhạy cảm, gắn warning hoặc tạm ngừng model decision theo owner policy; không tự quarantine tất cả record.
6. Điều tra và sửa nếu có pipeline defect; nếu thay đổi hợp lệ, owner có thể **phê duyệt cập nhật baseline** sau đánh giá.
7. Re-run profiling trên snapshot đúng, kiểm ảnh hưởng đến model/metrics và alert behavior.
8. Closure khi root cause và impact rõ, baseline/rule version được lưu, không còn unreviewed material risk.

**Không làm:** tăng PSI threshold hoặc đổi baseline ngay khi alert xuất hiện để nó tự biến mất. Baseline change cần version/effective window, backward comparability và approval.

## 17. Runbook nhóm CHECK_EXECUTION: timeout, thiếu coverage, resource guard

Nhóm này có thể nghiêm trọng như dữ liệu sai vì một hệ thống **không kiểm được** vẫn có thể đang phát hành dữ liệu. Tín hiệu: `RULE_TIMEOUT`, `RESOURCE_EXHAUSTED`, `RULE_NOT_EVALUATED`, `CHECKER_CRASH`, `INSUFFICIENT_RULE_COVERAGE`, `UNKNOWN_RESULT`.

### 17.1. Chẩn đoán theo thứ tự

1. Lấy **planned key set** theo `(run,partition,rule,policy,snapshot)` từ manifest/rule catalog.
2. So attempted/completed/timeout/cancelled/not-evaluated/unknown **không đếm attempts trùng**.
3. Xác định rule nào critical và có phục vụ business gate.
4. Kiểm queue wait, connection acquire, DB statement time, lock wait, memory/temp spill, reference availability, worker GC/network.
5. Không suy dữ liệu FAIL nếu rule không hoàn tất; giữ **data outcome UNKNOWN** hoặc `NOT_EVALUATED_DEPENDENCY`.
6. Containment: HOLD critical publication, PROVISIONAL nếu hợp đồng cho phép partial scope, tránh retry storm.
7. Recovery: bounded retry với **original absolute deadline**, cancellation+rollback và kiểm backend clean; tăng cap chỉ sau capacity/DBA review.
8. Re-evaluation: chạy lại những planned keys còn thiếu trên đúng source/ref snapshots, dùng generation mới.
9. Closure: **coverage đạt** và terminal decisions đầy đủ, không còn ghost DB queries, downstream nhận kết quả.

### 17.2. Ví dụ count dễ gây nhầm

Giả sử planned=100 checks, 80 completed (70 PASS,10 FAIL), 15 TIMEOUT, 5 SKIPPED do dependency:

\[
\mathrm{Coverage}=80/100=80\%,
\quad
\mathrm{PASS\ among\ completed}=70/80=87{,}5\%.
\]

**Không công bố “87,5% tất cả dữ liệu đạt”**. Trên toàn planned checks chỉ có **70/100 known PASS**, 20 chưa kiểm được. Một critical rule TIMEOUT có thể đòi HOLD dù “PASS among completed” rất cao.

### 17.3. Không chèn no-result thành metric zero

Nếu một `invalid_amount_rate` bị timeout, không ghi `value=0` rồi báo healthy. Metric result phải có `status=UNKNOWN` cùng `reason=CHECK_TIMEOUT`; dashboard và alert router vẫn phải nhận tín hiệu **checker failure** để xử lý. Cũng không chuyển TIMEOUT thành `INVALID_AMOUNT`: đó là tạo một finding nghiệp vụ không có evidence.

## 18. Runbook nhóm PUBLICATION: stale kết quả, nhầm phiên bản, consumer thiếu ACK

Tín hiệu: `STALE_DQ_REPORT`, `PUBLISHED_WITH_UNVERIFIED_CRITICAL_RULE`, `VERSION_MISMATCH`, `RESTATEMENT_PENDING`, `CONSUMER_ACK_MISSING`.

### 18.1. Kiểm các tầng publication

- `source_snapshot_id`/manifest có đúng kỳ cần công bố không?
- `reference_snapshot_id` có phù hợp valid-time/business window không?
- `rule_policy_version` có hiệu lực ở thời điểm đánh giá không?
- `evaluation_generation` nào đang làm nguồn cho dashboard?
- Đã có đủ critical checks và coverage, các trạng thái HOLD/PROVISIONAL có được hiển thị đúng?
- Result outbox/transaction đã ghi đồng bộ hay trạng thái “PUBLISHED” mới là cờ chưa thật sự delivery?
- Consumer có ACK đúng `publication_id` không; có xử lý duplicate delivery idempotent không?
- Nếu một kết quả cũ đã được sửa, đã thông báo restatement/impact chưa?

### 18.2. Hành động

1. Ngừng công bố **FINAL** nếu thiếu required evidence hoặc đang hiển thị snapshot cũ như mới.
2. Xác định người đã nhận báo cáo/stream output, audit downstream consumption.
3. Roll forward/rollback theo **publication version**, không sửa database rows lịch sử không dấu vết.
4. Phát outbox message idempotent, đợi consumer ACK hoặc ghi trạng thái pending rõ ràng.
5. Reconcile business decisions đã thực hiện dựa trên dữ liệu lỗi; có thể cần compensation được phê duyệt.
6. Closure khi corrected publication được consumer nhận, dashboards ghi rõ mới/cũ và evidence report đầy đủ.

**Không tự coi một email “đã gửi” là consumer đã xử lý**; ACK hoặc quy trình nhận xác minh mới đủ. Một alert vẫn OPEN nếu report đã sửa nhưng critical consumer chưa được thông báo theo contract.

## 19. Ma trận quyết định: nhóm nào cần HOLD, PROVISIONAL hay chỉ theo dõi?

| Nhóm | Evidence sẵn sàng? | Risk critical | Gate ví dụ | Ghi chú |
|---|---|---|---|---|
| SOURCE_READINESS P10 OPEN | **Chưa** | Full-run report cần P10 | **HOLD** full scope | Có thể PROVISIONAL closed P01–P09 |
| COMPLETENESS closed gap 30 | Có | Sổ cái cần đủ events | HOLD/repair | Missing-key evidence cần manifest |
| COMPLETENESS field null 54 | Có | Customer required trước thanh toán | Quarantine affected keys | Không auto-impute |
| VALIDITY invalid amount 18 | Có ở parse layer | Amount critical | Quarantine affected keys | Dependent business checks chưa chạy |
| ACCURACY sample mismatch 6/300 | Sample evidence | Financial accuracy | Review/HOLD affected | Không suy exact full count |
| CONSISTENCY status conflict 12 | Có nếu as-of đúng | Side-effect risk | HOLD affected transitions | Xác minh event sequence |
| UNIQUENESS duplicate 9 | Có nếu key đúng | Double charge risk | HOLD affected / assess | Check idempotency ledger |
| TIMELINESS late 45 | Có event timestamps | Depends consumer | Provisional/backfill | Late không nhất thiết sai amount |
| REFERENTIAL missing 27 | Có nếu MDM CLOSED | Identity critical | Quarantine affected | Không tạo ghost parent |
| DRIFT PSI=0,23 | Baseline/closed scope đủ | Model/report sensitivity | Review/model gate | Không auto gắn data FAIL |
| CHECK_EXECUTION timeout | **Không** | Required rule missing | HOLD/UNKNOWN | Không đổi thành data FAIL |
| PUBLICATION stale | Publication evidence | Consumers đã dùng | Stop/restate | Cần consumer ACK |

Đây là **ma trận định hướng**, không tự quy định mức xử lý thực tế cho mọi tổ chức. Nếu hai sự cố xuất hiện cùng lúc, ví dụ P10 source OPEN và reference MDM outage, áp **policy rủi ro cao hơn** cho consumer cần cả hai bằng chứng, nhưng giữ hai incident causes và đội chủ trì phù hợp.

### 19.1. Điều kiện dừng khi khắc phục

Một hành động xử lý phải tạm dừng để xin phê duyệt nếu:

- Có nguy cơ gây double charge, hoàn tiền nhầm hoặc thay đổi ledger không thể đảo.
- Có thể xóa/sửa raw evidence hoặc làm mất lineage.
- Quarantine/replay ảnh hưởng giao dịch đang xử lý hoặc người dùng.
- Thay đổi rule threshold/baseline có thể che sự cố regulatory/financial.
- Cần truy cập PII hoặc secret vượt quyền.
- Phải terminate DB transaction/worker của hệ nghiệp vụ khác.
- Không có source/reference authority đủ chứng minh correction là đúng.

**Escalate đúng người khi thiếu quyền**, thay vì tự bypass control. Runbook phải có đường điều phối khi primary owner vắng mặt và điều kiện handover.


## 20. Chống alert storm: dedup, grouping, persistence và hysteresis

Một lỗi source kéo dài một giờ không nên tạo 60 tickets giống nhau nếu monitor chạy mỗi phút. Ngược lại, gộp tất cả `COMPLETENESS` của mọi tenant vào một ticket làm mất owner và phạm vi. Phải thiết kế **alert identity** và **incident lifecycle** trước khi tăng số quy tắc.

### 20.1. Phân biệt các khóa

| Khóa | Định nghĩa | Ví dụ |
|---|---|---|
| **Metric sample key** | `(asset,metric,tenant,window,snapshot,checkpoint)` | Một lần tính null rate |
| **Alert occurrence key** | `(rule,scope,policy,evaluation_generation)` | Một candidate breach ở T1 lúc 10:20 |
| **Incident correlation key** | `(root alert family,asset,scope,impact window,policy)` | Một incident liên tục P10 OPEN |
| **Finding key** | `(entity key,rule,source version,policy)` | Một payment thiếu ID |
| **Notification key** | `(incident,recipient,delivery generation)` | Một lần thông báo đã ghi outbox |

**Khóa metric sample** và **khóa incident** có độ hạt khác nhau: có thể có 20 samples và một incident. **Key khác generation** được dùng khi source được correction/re-evaluate, không được ghi đè kết quả cũ để tránh biến mất evidence.

### 20.2. Hysteresis để tránh bật/tắt liên tục

Giả sử cảnh báo null rate kích hoạt khi **>0,50%**, nhưng nếu tỷ lệ dao động 0,49%–0,51% từng phút, không muốn alert OPEN/CLOSED liên tục.

Có thể đặt:

- **Open threshold:** rate **>0,50%** trong **2 cửa sổ hoàn chỉnh liên tiếp**.
- **Close threshold:** rate **<0,30%** trong **3 cửa sổ hoàn chỉnh liên tiếp**, đồng thời không còn critical finding theo close policy.
- **Cooldown:** không paging lại incident đã ACK mỗi phút nếu chưa thay đổi impact; vẫn cập nhật occurrences.
- **Reopen:** khi sau khi RESOLVED có vi phạm mới với cùng key, mở incident generation mới liên kết previous issue.
- **Escalation:** lập tức tăng severity nếu có critical consumer impact, dù threshold persistence chưa đạt.

**Đây là minh họa, không áp dụng chung cho mọi critical rule.** `DUPLICATE_EVENT_KEY>0` trong tài chính có thể kích hoạt containment ngay khi có một duplicate conflicting side effect; không chờ hai windows nếu quá muộn để ngăn mất mát.

### 20.3. Hysteresis không được che bản ghi critical

Quy tắc `CUSTOMER_ID_NULL` cho dashboard có thể cần persistence chống nhiễu, nhưng **một khoản thanh toán đang chuẩn bị chuyển tiền với customerId NULL** vẫn cần immediate per-record validation/quarantine theo business gate. **Monitoring alert** và **synchronous critical validator** là hai cơ chế khác nhau, không được dùng độ trễ alert để bỏ gate.

### 20.4. Correlation theo chứng cứ thay vì “mọi cảnh báo cùng lúc”

Ví dụ sau producer release X:

- `CUSTOMER_ID_NULL` tăng;
- `INVALID_AMOUNT_TEXT` tăng;
- `STATUS_CONFLICT` tăng.

Có thể cùng root cause do schema mapping lỗi, nhưng **cần so deployment ID, producer version, same affected cohorts, payload samples và mốc first_seen**. Sau xác minh, có thể tạo **một parent incident** cho release X với ba **child alerts/findings**. Vẫn giữ metrics riêng và owner phụ trách các repair actions, không cộng số lỗi thiếu khóa + sai kiểu + xung đột thành một affected-event count.

### 20.5. Rate-alert có thể tạo false positives khi denominator thấp

Nếu cohort có 4 events, 1 NULL tạo 25% rate, vượt ngưỡng 0,50% nhưng có thể không đại diện xu hướng. Tránh cách “bỏ alert vì sample nhỏ” một cách mặc định: dùng **absolute threshold + minimum sample size + severity policy**. Critical defect có thể xử lý ngay dù cohort nhỏ; diagnostic trend có thể vào state `INSUFFICIENT_SAMPLE` và theo dõi thêm.

## 21. Checklist nhanh của điều phối viên trước khi xử lý alert

Ngay cả khi SOP riêng từng nhóm, một người nhận alert cần nắm tám câu hỏi trong những phút đầu:

1. **Metric thực tế là gì, đo trên population nào?** Tử số, mẫu số, as-of, source/ref snapshot.
2. **Cảnh báo là data FAIL, data UNKNOWN hay checker failure?** Không lẫn vào một nhãn `ERROR`.
3. **Source đã CLOSED và checker đã chạy đủ chưa?** Nếu chưa, tìm completeness-of-evidence trước.
4. **Ai có thể bị tác động ngay?** Business gate, external consumers, regulatory report, payment side effects.
5. **Đã có incident cùng correlation key chưa?** Dedup/attach thay vì spam.
6. **Owner nào thực sự được phép sửa?** Producer, MDM steward, platform, DBA, finance, security.
7. **Cần bảo vệ dữ liệu/side effects nào trước?** Hold, quarantine, stop publication, rate limit, snapshot freeze.
8. **Điều kiện nào cho phép đóng?** Re-evaluation trên đúng policy/snapshot, reconciliation và notification ACK.

### 21.1. Bàn giao giữa các ca trực

Một handover cần ít nhất:

~~~text
incident_id, severity, primary_group, current_owner
asset, tenant/partition/business_window, rule/version
first_seen, last_seen, last_action_at, next_update_due
numerator, denominator, coverage, source_ready
known_failing_keys_ref, unknown_count, suspected_cause
confirmed_cause_and_evidence, containment_state
pending_approval, replay/correction_plan
downstream_impacts, consumer_ACKs, residual_risk
next_action_and_owner, escalation_deadline, runbook_version
~~~

Nếu on-call mới chỉ nhìn thấy thông điệp “DQ red”, người đó có thể vô tình chạy lại dữ liệu đang bị corrected, gọi sai team hoặc đóng alert quá sớm. Handover là một phần của runbook, không phải ghi chú tự phát.

### 21.2. Kế hoạch cập nhật thông tin khi chưa rõ nguyên nhân

Nên dùng **mốc cập nhật theo severity**, ví dụ P1 cập nhật thường xuyên theo policy. Thông điệp ban đầu phải phân biệt:

- **Sự kiện đã xác nhận:** “P10 vẫn OPEN sau deadline 10:10; 970/1.000 keys observed.”
- **Chưa thể kết luận:** “30 keys chênh lệch chưa được phân loại missing FINAL vì nguồn chưa đóng.”
- **Containment đã thực hiện:** “Không publish FINAL full-scope.”
- **Đang kiểm tra:** “Producer offset, CDC backlog, manifest close.”
- **Hành động tiếp:** “Đợi source owner xác nhận và re-evaluate sau close.”

Đừng hứa thời gian sửa hoặc độ chính xác của số liệu khi chưa có bằng chứng. Cập nhật trung thực giảm khả năng stakeholder quyết định dựa trên giả định chưa được xác minh.

## 22. Thiết kế SQL thực hành: chuẩn hóa metrics rồi sinh alert candidates

Các đoạn PostgreSQL dưới đây chạy tuần tự trong **cùng một session**. Chúng dùng **TEMP tables** và fixed timestamp để thực hành logic alert; không kết nối pipeline thật và không sửa bảng production. Mục tiêu là tự chứng minh số liệu `9 closed/1 open`, `30 confirmed closed gap`, `9 metric breaches` và `1 readiness breach`, sau đó dedup incidents đúng grain.

### 22.1. Manifest của 10 partitions

~~~sql
CREATE TEMP TABLE dq_ops_partitions (
    asset TEXT NOT NULL,
    business_date DATE NOT NULL,
    partition_id TEXT NOT NULL,
    expected_logical_events INTEGER NOT NULL
        CHECK (expected_logical_events>=0),
    observed_logical_events INTEGER NOT NULL
        CHECK (observed_logical_events>=0),
    source_state TEXT NOT NULL
        CHECK (source_state IN ('CLOSED','OPEN')),
    source_close_deadline TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset,business_date,partition_id)
);

INSERT INTO dq_ops_partitions (
    asset,business_date,partition_id,
    expected_logical_events,observed_logical_events,
    source_state,source_close_deadline
) VALUES
('PAYMENT_EVENTS','2026-12-09','P01',1000, 995,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P02',1000, 995,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P03',1000,1000,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P04',1000, 990,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P05',1000,1000,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P06',1000, 995,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P07',1000,1000,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P08',1000, 995,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P09',1000,1000,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P10',1000, 970,'OPEN',  '2026-12-10 10:10:00+07');
~~~

Ở production, `expected_logical_events` phải được publisher/manifest có thẩm quyền xác nhận; một integer nhập tay không chứng minh có đủ đúng **keys**. `observed_logical_events` ở đây đã dedup theo logical-event grain trong giả định, không phải raw Kafka delivery count.

### 22.2. Query đối soát CLOSED vs OPEN

~~~sql
SELECT
    COUNT(*) AS partition_count,
    COUNT(*) FILTER (
      WHERE source_state='CLOSED'
    ) AS closed_partitions,
    COUNT(*) FILTER (
      WHERE source_state='OPEN'
    ) AS open_partitions,
    SUM(expected_logical_events) AS expected_all,
    SUM(observed_logical_events) AS observed_all,
    SUM(expected_logical_events) FILTER (
      WHERE source_state='CLOSED'
    ) AS expected_closed,
    SUM(observed_logical_events) FILTER (
      WHERE source_state='CLOSED'
    ) AS observed_closed,
    SUM(expected_logical_events-observed_logical_events)
      FILTER (WHERE source_state='CLOSED')
      AS confirmed_closed_count_gap
FROM dq_ops_partitions;
~~~

Kỳ vọng:

~~~text
partition_count=10
closed_partitions=9
open_partitions=1
expected_all=10000
observed_all=9940
expected_closed=9000
observed_closed=8970
confirmed_closed_count_gap=30
~~~

**Giới hạn quan trọng:** chỉ khi source manifest `CLOSED/EXHAUSTIVE` đáng tin và `observed` đã dedup, `expected-observed` mới là một **count gap được xác nhận** trong phạm vi đó. Nếu observed count=expected do duplicate bù thiếu, vẫn cần **key-set comparison** để biết exact missing keys.

### 22.3. Bảng metric đã được tính bởi các rule engines

SQL dưới đây minh họa **alert evaluator đọc metric results**, không giả vờ tự phát hiện từng NULL/invalid/reference từ 8.970 raw rows (chúng không tồn tại trong fixture). Mỗi dòng là một **metric result có coverage COMPLETED** và ngưỡng đã version hóa.

~~~sql
CREATE TEMP TABLE dq_ops_metric_results (
    metric_id TEXT PRIMARY KEY,
    primary_group TEXT NOT NULL,
    metric_unit TEXT NOT NULL
       CHECK (metric_unit IN ('RATE','PSI')),
    numerator INTEGER,
    denominator INTEGER,
    observed_value NUMERIC(12,6),
    threshold_value NUMERIC(12,6) NOT NULL,
    evaluation_status TEXT NOT NULL
       CHECK (evaluation_status IN (
           'COMPLETED','UNKNOWN','NOT_EVALUATED'
       )),
    source_scope TEXT NOT NULL,
    source_snapshot TEXT NOT NULL,
    rule_policy_version TEXT NOT NULL,
    CHECK (
      (metric_unit='RATE'
        AND numerator IS NOT NULL
        AND denominator IS NOT NULL
        AND denominator>0
        AND observed_value IS NULL)
      OR
      (metric_unit='PSI'
        AND numerator IS NULL
        AND denominator IS NULL
        AND observed_value IS NOT NULL)
    )
);
~~~

Bảng trên cố ý không có field `business_gate` hoặc `root_cause`; hai thông tin ấy cần đánh giá tác động và triage, không thể suy chỉ từ `threshold`.

### 22.4. Nạp metrics cho closed cohort và sample accuracy

~~~sql
INSERT INTO dq_ops_metric_results (
    metric_id,primary_group,metric_unit,
    numerator,denominator,observed_value,
    threshold_value,evaluation_status,
    source_scope,source_snapshot,rule_policy_version
)
WITH closed AS (
    SELECT
      SUM(expected_logical_events) AS expected_n,
      SUM(observed_logical_events) AS observed_n
    FROM dq_ops_partitions
    WHERE source_state='CLOSED'
)
SELECT
    'CLOSED_RECORD_GAP','COMPLETENESS','RATE',
    (expected_n-observed_n)::INTEGER,
    expected_n::INTEGER,
    NULL,0.002000,'COMPLETED',
    'CLOSED_P01_P09','PAY-20261209-CLOSE',
    'DQ-OPS-V1'
FROM closed;

INSERT INTO dq_ops_metric_results (
    metric_id,primary_group,metric_unit,
    numerator,denominator,observed_value,
    threshold_value,evaluation_status,
    source_scope,source_snapshot,rule_policy_version
)
VALUES
('CUSTOMER_ID_NULL','COMPLETENESS','RATE',
 54,8970,NULL,0.005000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('INVALID_AMOUNT_TEXT','VALIDITY','RATE',
 18,8970,NULL,0.001500,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('CUSTOMER_REF_MISSING','REFERENTIAL','RATE',
 27,8970,NULL,0.002000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('DUPLICATE_EVENT_KEY','UNIQUENESS','RATE',
 9,8970,NULL,0.000000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('STATUS_CONFLICT','CONSISTENCY','RATE',
 12,8970,NULL,0.001000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('LATE_AFTER_SLA','TIMELINESS','RATE',
 45,8970,NULL,0.004000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('AMOUNT_MISMATCH_SAMPLE','ACCURACY','RATE',
 6,300,NULL,0.010000,'COMPLETED',
 'VERIFIED_SAMPLE_300','PAY-20261209-CLOSE','DQ-OPS-V1'),
('AMOUNT_DISTRIBUTION_PSI','DISTRIBUTION','PSI',
 NULL,NULL,0.230000,0.200000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1');
~~~

### 22.5. Kiểm metric ratios và không gộp mẫu số

~~~sql
SELECT
    metric_id,primary_group,metric_unit,
    numerator,denominator,
    CASE
      WHEN metric_unit='RATE'
        THEN numerator::NUMERIC
             /NULLIF(denominator,0)
      ELSE observed_value
    END AS actual,
    threshold_value,
    CASE WHEN evaluation_status<>'COMPLETED'
      THEN 'UNKNOWN'
      WHEN metric_unit='RATE'
        AND numerator::NUMERIC
            /NULLIF(denominator,0)
            >threshold_value
      THEN 'BREACH'
      WHEN metric_unit='PSI'
        AND observed_value>threshold_value
      THEN 'BREACH'
      ELSE 'NO_BREACH'
    END AS metric_decision
FROM dq_ops_metric_results
ORDER BY metric_id;
~~~

Tất cả **9 metric rows** trong fixture là `BREACH`. Đây là **9 alert candidates theo threshold immediate**, chưa có persistence/hysteresis để khẳng định paging behavior production. Nhớ rằng **`AMOUNT_MISMATCH_SAMPLE` dùng denominator 300**, không phải 8.970; **PSI=0,23 là dimensionless distribution score**, không phải ratio của failed events.

### 22.6. Một metric UNKNOWN không được trở thành 0% lành mạnh

Trong một phiên thử riêng có thể mô phỏng, không cần sửa dữ liệu gốc vĩnh viễn:

~~~sql
BEGIN;

UPDATE dq_ops_metric_results
SET evaluation_status='UNKNOWN'
WHERE metric_id='CUSTOMER_REF_MISSING';

SELECT metric_id,evaluation_status,
       numerator,denominator
FROM dq_ops_metric_results
WHERE metric_id='CUSTOMER_REF_MISSING';

ROLLBACK;
~~~

Trong transaction thử này, dù có numbers cũ trong row, **không được dùng chúng làm current certified metric**; `UNKNOWN` yêu cầu source/checker reason và hành vi theo risk. Sau `ROLLBACK`, metric về `CUSTOMER_REF_MISSING` trở lại `COMPLETED` trong fixture.

**Quy tắc:** metric values khi `evaluation_status≠COMPLETED` phải được xử lý như **stale/provisional evidence**, không phải ngưỡng mới được vượt hay không vượt. Cần publish checker-health signal riêng để không bỏ sót sự cố đánh giá.


### 22.7. Sinh 9 metric alert candidates và 1 source readiness candidate

~~~sql
CREATE TEMP VIEW dq_ops_alert_candidates AS
WITH metric_breaches AS (
    SELECT
      'PAYMENT_EVENTS'::TEXT AS asset,
      DATE '2026-12-09' AS business_date,
      metric_id AS alert_id,
      primary_group,
      source_scope AS scope_id,
      rule_policy_version AS policy_version,
      'METRIC_BREACH'::TEXT AS signal_kind,
      CASE
        WHEN metric_unit='RATE'
          THEN numerator::NUMERIC
               /NULLIF(denominator,0)
        ELSE observed_value
      END AS actual_value,
      threshold_value
    FROM dq_ops_metric_results
    WHERE evaluation_status='COMPLETED'
      AND (
        (metric_unit='RATE'
         AND numerator::NUMERIC
             /NULLIF(denominator,0)>threshold_value)
        OR
        (metric_unit='PSI'
         AND observed_value>threshold_value)
      )
),
source_not_ready AS (
    SELECT
      asset,
      business_date,
      'SOURCE_PARTITION_NOT_CLOSED'::TEXT AS alert_id,
      'SOURCE_READINESS'::TEXT AS primary_group,
      partition_id AS scope_id,
      'DQ-OPS-V1'::TEXT AS policy_version,
      'SOURCE_LATE'::TEXT AS signal_kind,
      NULL::NUMERIC AS actual_value,
      NULL::NUMERIC AS threshold_value
    FROM dq_ops_partitions
    WHERE source_state<>'CLOSED'
      AND source_close_deadline
          < TIMESTAMPTZ '2026-12-10 10:20:00+07'
)
SELECT * FROM metric_breaches
UNION ALL
SELECT * FROM source_not_ready;
~~~

~~~sql
SELECT
    alert_id,primary_group,scope_id,
    signal_kind,actual_value,threshold_value
FROM dq_ops_alert_candidates
ORDER BY primary_group,alert_id,scope_id;
~~~

**Kỳ vọng 10 rows**: 9 metric breaches (trong đó `AMOUNT_DISTRIBUTION_PSI` là VALUE/PSI chứ không phải ratio) và 1 `SOURCE_PARTITION_NOT_CLOSED` cho P10. Ở production, view nên lấy **actual evaluation checkpoint** và **versioned source/metric policy** từ bảng điều khiển, không hardcode giờ/ngày và label CLOSE trong SQL.

### 22.8. Kiểm đếm candidates bằng assertion SQL

~~~sql
DO $check$
DECLARE
  metric_n INTEGER;
  readiness_n INTEGER;
  all_n INTEGER;
BEGIN
  SELECT COUNT(*) INTO metric_n
  FROM dq_ops_alert_candidates
  WHERE signal_kind='METRIC_BREACH';

  SELECT COUNT(*) INTO readiness_n
  FROM dq_ops_alert_candidates
  WHERE signal_kind='SOURCE_LATE';

  SELECT COUNT(*) INTO all_n
  FROM dq_ops_alert_candidates;

  IF metric_n<>9 OR readiness_n<>1 OR all_n<>10
  THEN
    RAISE EXCEPTION
      'Unexpected alerts: metrics %, readiness %, total %',
      metric_n,readiness_n,all_n;
  END IF;
END
$check$;
~~~

**Không dùng `ALL_n=10` làm production KPI định sẵn**: đây chỉ là golden assertion cho fixture. Việc ngưỡng/vùng dữ liệu thay đổi phải gắn với approved rule change và cập nhật expected test results.

### 22.9. Event ledger và incident ledger có khóa khác nhau

Bảng **alert events** đếm một lần ghi nhận của một checkpoint. Bảng **incidents** theo dõi vấn đề qua nhiều lần đánh giá; chúng không có cùng grain.

~~~sql
CREATE TEMP TABLE dq_ops_alert_events (
    checkpoint_id TEXT NOT NULL,
    asset TEXT NOT NULL,
    business_date DATE NOT NULL,
    alert_id TEXT NOT NULL,
    primary_group TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    signal_kind TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      checkpoint_id,asset,alert_id,scope_id,policy_version
    )
);

CREATE TEMP TABLE dq_ops_incidents (
    asset TEXT NOT NULL,
    business_date DATE NOT NULL,
    alert_id TEXT NOT NULL,
    primary_group TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN'
       CHECK (status IN (
         'OPEN','ACKED','MITIGATING',
         'MONITORING','RESOLVED'
       )),
    first_seen TIMESTAMPTZ NOT NULL,
    last_seen TIMESTAMPTZ NOT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    owner_id TEXT,
    close_evidence_ref TEXT,
    PRIMARY KEY (
      asset,business_date,alert_id,scope_id,policy_version
    )
);
~~~

### 22.10. Ghi cùng checkpoint hai lần không tạo hai incidents

Khối `DO` sau cố ý thực thi **hai lần** cùng checkpoint `CP-20261210T1020` để mô phỏng consumer replay. Chỉ các alert events **được insert mới** mới có quyền tăng occurrence count trên incident.

~~~sql
DO $replay$
DECLARE
  attempt INTEGER;
BEGIN
  FOR attempt IN 1..2 LOOP
    WITH new_events AS (
      INSERT INTO dq_ops_alert_events (
        checkpoint_id,asset,business_date,
        alert_id,primary_group,scope_id,
        policy_version,signal_kind,detected_at
      )
      SELECT
        'CP-20261210T1020',
        asset,business_date,
        alert_id,primary_group,scope_id,
        policy_version,signal_kind,
        TIMESTAMPTZ '2026-12-10 10:20:00+07'
      FROM dq_ops_alert_candidates
      ON CONFLICT DO NOTHING
      RETURNING
        asset,business_date,alert_id,primary_group,
        scope_id,policy_version,detected_at
    )
    INSERT INTO dq_ops_incidents (
      asset,business_date,alert_id,primary_group,
      scope_id,policy_version,first_seen,last_seen,
      occurrence_count
    )
    SELECT
      asset,business_date,alert_id,primary_group,
      scope_id,policy_version,detected_at,detected_at,1
    FROM new_events
    ON CONFLICT (
      asset,business_date,alert_id,scope_id,policy_version
    )
    DO UPDATE SET
      last_seen=GREATEST(
        dq_ops_incidents.last_seen,
        EXCLUDED.last_seen
      ),
      occurrence_count=
        dq_ops_incidents.occurrence_count
        +EXCLUDED.occurrence_count;
  END LOOP;
END
$replay$;
~~~

~~~sql
SELECT
  (SELECT COUNT(*) FROM dq_ops_alert_events)
      AS unique_alert_events,
  (SELECT COUNT(*) FROM dq_ops_incidents)
      AS incident_rows,
  (SELECT SUM(occurrence_count)
   FROM dq_ops_incidents)
      AS total_unique_occurrences;
~~~

Kỳ vọng:

~~~text
unique_alert_events=10
incident_rows=10
total_unique_occurrences=10
~~~

Vì replay cùng checkpoint bị `ON CONFLICT DO NOTHING` ở alert-event grain, `new_events` lần thứ hai rỗng và `occurrence_count` **không tăng**. Nếu có **checkpoint thực mới** với cùng `(asset,alert,scope,window,policy)`, nên thêm alert event và tăng `occurrence_count` trên **cùng incident**, không tự mở ticket mới.

**Điểm bảo mật/đúng đắn:** bản demo dùng transaction trong `DO` của PostgreSQL. Production cần **atomic durable transaction/outbox** ở hệ thật để tránh trường hợp đã gửi notification nhưng chưa commit incident hoặc ngược lại. `ON CONFLICT` chỉ đảm bảo grain mà primary/unique key thật sự bảo vệ.

### 22.11. ACK không đồng nghĩa RESOLVED

~~~sql
-- Mô phỏng người trực đã nhận một incident.
-- Trong hệ thật phải có auth/role/rota và audit event.
UPDATE dq_ops_incidents
SET
    status='ACKED',
    owner_id='PAYMENT_SOURCE_ONCALL'
WHERE alert_id='SOURCE_PARTITION_NOT_CLOSED'
  AND scope_id='P10'
  AND business_date=DATE '2026-12-09';

SELECT
    alert_id,scope_id,status,owner_id,
    occurrence_count,close_evidence_ref
FROM dq_ops_incidents
WHERE scope_id='P10';
~~~

Mẫu cho thấy `status=ACKED`, nhưng `close_evidence_ref` vẫn NULL; source P10 vẫn OPEN theo fixture. **Không gán RESOLVED** chỉ vì đã nhận cảnh báo hoặc câu query không còn hiển thị một candidate trong một lần chạy khác.

### 22.12. Mô phỏng cập nhật lần đánh giá tiếp theo

Ở production, checkpoint mới cần đánh giá lại **source/metrics mới**. Nếu cùng alert còn vi phạm và dữ liệu nguồn vẫn như fixture, chỉ minh họa event mới bằng cách dùng same candidate view, different checkpoint:

~~~sql
WITH new_events AS (
  INSERT INTO dq_ops_alert_events (
    checkpoint_id,asset,business_date,
    alert_id,primary_group,scope_id,
    policy_version,signal_kind,detected_at
  )
  SELECT
    'CP-20261210T1025',
    asset,business_date,alert_id,primary_group,scope_id,
    policy_version,signal_kind,
    TIMESTAMPTZ '2026-12-10 10:25:00+07'
  FROM dq_ops_alert_candidates
  ON CONFLICT DO NOTHING
  RETURNING
    asset,business_date,alert_id,primary_group,
    scope_id,policy_version,detected_at
)
INSERT INTO dq_ops_incidents (
    asset,business_date,alert_id,primary_group,
    scope_id,policy_version,first_seen,last_seen,
    occurrence_count
)
SELECT
    asset,business_date,alert_id,primary_group,
    scope_id,policy_version,detected_at,detected_at,1
FROM new_events
ON CONFLICT (
    asset,business_date,alert_id,scope_id,policy_version
)
DO UPDATE SET
    last_seen=GREATEST(
      dq_ops_incidents.last_seen,
      EXCLUDED.last_seen
    ),
    occurrence_count=
      dq_ops_incidents.occurrence_count
      +EXCLUDED.occurrence_count;
~~~

Kỳ vọng sau checkpoint giả thứ hai:

~~~text
unique_alert_events=20
incident_rows=10
total_unique_occurrences=20
P10 incident status=ACKED (không tự reset OPEN)
P10 occurrence_count=2
~~~

**Đây là mô phỏng persistence không tạo source mới**, không chứng minh metrics ngoài đời vẫn vượt ngưỡng lúc 10:25. Chính sách close/hysteresis phải nhìn **các lần đánh giá mới có nguồn và kết quả thực**; tuyệt đối không tái sử dụng stale metrics như evidence khôi phục.

### 22.13. Lỗi SQL khi incident grain không đủ khóa

Nếu unique key chỉ gồm `(alert_id,business_date)`, lỗi ở tenant T1 và T2 có thể bị gộp sai. Nếu key chỉ gồm `event_id`, cùng event được đánh giá theo hai policy versions có thể ghi đè. Ngược lại, đưa `checkpoint_id` vào **incident unique key** sẽ tạo một incident mới mỗi 5 phút; `checkpoint_id` thuộc **alert event key**, không thuộc incident correlation key.

**Bài tập mở:** xem xét cách correlating nhiều rules cùng một confirmed producer release vào một **parent incident** riêng, nhưng giữ các child alert keys, metric states và owner-specific actions nguyên vẹn. Không tự suy nguyên nhân chỉ từ cùng timestamp.


## 23. Java 17: mô phỏng rule-to-runbook routing và incident idempotency

Mẫu `DataQualityAlertRunbookDemo.java` tái lập 10 partitions và 9 metrics của SQL. Chương trình phân loại **alert candidates**, áp threshold, giữ **occurrence key theo checkpoint** và **incident key độc lập checkpoint**, rồi minh họa ACK và replay. Không có DB/queue/API; đây là mô phỏng thuật toán bằng JDK 17 để người học hiểu cách tách **phát hiện** và **điều phối xử lý**.

### 23.1. Mã Java 17 tự chứa

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class DataQualityAlertRunbookDemo {

    static final String ASSET = "PAYMENT_EVENTS";
    static final String POLICY = "DQ-OPS-V1";
    static final LocalDate BUSINESS_DATE =
        LocalDate.of(2026,12,9);

    static final Instant DEADLINE =
        Instant.parse("2026-12-10T03:10:00Z");
    static final Instant CHECKPOINT_ONE =
        Instant.parse("2026-12-10T03:20:00Z");
    static final Instant CHECKPOINT_TWO =
        Instant.parse("2026-12-10T03:25:00Z");

    enum Unit { RATE, PSI }

    enum IncidentState {
        OPEN, ACKED, MITIGATING, MONITORING, RESOLVED
    }

    record Partition(
        String partitionId,
        int expected,
        int observed,
        boolean closed,
        Instant deadline
    ) {}

    record Metric(
        String metricId,
        String primaryGroup,
        Unit unit,
        Integer numerator,
        Integer denominator,
        BigDecimal directValue,
        BigDecimal threshold,
        String scope,
        boolean completed
    ) {
        BigDecimal actual() {
            if (unit == Unit.PSI) {
                return directValue;
            }

            if (numerator == null
                || denominator == null
                || denominator <= 0) {
                throw new IllegalArgumentException(
                    "Invalid metric denominator");
            }

            return BigDecimal.valueOf(numerator)
                .divide(
                    BigDecimal.valueOf(denominator),
                    12,RoundingMode.HALF_UP);
        }
    }

    record AlertKey(
        String asset,
        LocalDate businessDate,
        String alertId,
        String primaryGroup,
        String scope,
        String policyVersion
    ) {}

    record Alert(
        AlertKey key,
        String signalKind,
        BigDecimal actual,
        BigDecimal threshold
    ) {}

    record OccurrenceKey(
        String checkpointId,
        AlertKey alertKey
    ) {}

    static final class Incident {
        private final AlertKey key;
        private final Instant firstSeen;
        private Instant lastSeen;
        private int occurrenceCount;
        private IncidentState state;
        private String owner;

        Incident(AlertKey key,Instant firstSeen) {
            this.key=key;
            this.firstSeen=firstSeen;
            this.lastSeen=firstSeen;
            this.occurrenceCount=0;
            this.state=IncidentState.OPEN;
        }

        void observe(Instant at) {
            occurrenceCount++;
            if (at.isAfter(lastSeen)) {
                lastSeen=at;
            }

            // Repeated observations do not silently
            // reset an ACKED incident to OPEN.
        }

        void acknowledge(String owner) {
            if (owner==null || owner.isBlank()) {
                throw new IllegalArgumentException(
                    "Owner must be nonblank");
            }
            this.owner=owner;
            this.state=IncidentState.ACKED;
        }

        int occurrences() { return occurrenceCount; }
        IncidentState state() { return state; }
        String owner() { return owner; }
    }

    static final class Router {
        final Map<OccurrenceKey,Alert> occurrences =
            new LinkedHashMap<>();

        final Map<AlertKey,Incident> incidents =
            new LinkedHashMap<>();

        void ingest(
            String checkpointId,
            Instant checkpointAt,
            List<Alert> alerts
        ) {
            for (Alert alert : alerts) {
                OccurrenceKey occurrenceKey =
                    new OccurrenceKey(
                        checkpointId,alert.key());

                if (occurrences.putIfAbsent(
                    occurrenceKey,alert)!=null) {
                    // Same checkpoint/event key replayed.
                    continue;
                }

                Incident incident =
                    incidents.computeIfAbsent(
                        alert.key(),
                        key -> new Incident(
                            key,checkpointAt));

                incident.observe(checkpointAt);
            }
        }

        int occurrenceTotal() {
            return incidents.values().stream()
                .mapToInt(Incident::occurrences).sum();
        }
    }

    static Partition partition(
        String id,int expected,int observed,
        boolean closed
    ) {
        return new Partition(
            id,expected,observed,closed,DEADLINE);
    }

    static List<Partition> partitions() {
        return List.of(
            partition("P01",1000,995,true),
            partition("P02",1000,995,true),
            partition("P03",1000,1000,true),
            partition("P04",1000,990,true),
            partition("P05",1000,1000,true),
            partition("P06",1000,995,true),
            partition("P07",1000,1000,true),
            partition("P08",1000,995,true),
            partition("P09",1000,1000,true),
            partition("P10",1000,970,false)
        );
    }

    static Metric rate(
        String id,String group,
        int affected,int denominator,
        String threshold,String scope
    ) {
        return new Metric(
            id,group,Unit.RATE,
            affected,denominator,null,
            new BigDecimal(threshold),
            scope,true);
    }

    static Metric psi(
        String id,String actual,
        String threshold
    ) {
        return new Metric(
            id,"DISTRIBUTION",Unit.PSI,
            null,null,new BigDecimal(actual),
            new BigDecimal(threshold),
            "CLOSED_P01_P09",true);
    }

    static List<Metric> metrics(
        int closedExpected,int closedObserved
    ) {
        return List.of(
            rate(
                "CLOSED_RECORD_GAP","COMPLETENESS",
                closedExpected-closedObserved,
                closedExpected,"0.002","CLOSED_P01_P09"),
            rate(
                "CUSTOMER_ID_NULL","COMPLETENESS",
                54,closedObserved,"0.005",
                "CLOSED_P01_P09"),
            rate(
                "INVALID_AMOUNT_TEXT","VALIDITY",
                18,closedObserved,"0.0015",
                "CLOSED_P01_P09"),
            rate(
                "CUSTOMER_REF_MISSING","REFERENTIAL",
                27,closedObserved,"0.002",
                "CLOSED_P01_P09"),
            rate(
                "DUPLICATE_EVENT_KEY","UNIQUENESS",
                9,closedObserved,"0",
                "CLOSED_P01_P09"),
            rate(
                "STATUS_CONFLICT","CONSISTENCY",
                12,closedObserved,"0.001",
                "CLOSED_P01_P09"),
            rate(
                "LATE_AFTER_SLA","TIMELINESS",
                45,closedObserved,"0.004",
                "CLOSED_P01_P09"),
            rate(
                "AMOUNT_MISMATCH_SAMPLE","ACCURACY",
                6,300,"0.01","VERIFIED_SAMPLE_300"),
            psi(
                "AMOUNT_DISTRIBUTION_PSI",
                "0.23","0.20")
        );
    }

    static AlertKey key(
        String alertId,String group,String scope
    ) {
        return new AlertKey(
            ASSET,BUSINESS_DATE,
            alertId,group,scope,POLICY);
    }

    static List<Alert> detect(
        List<Partition> parts,
        List<Metric> values,
        Instant checkpoint
    ) {
        List<Alert> out=new ArrayList<>();

        for (Metric metric : values) {
            if (!metric.completed()) {
                // A real engine must create a separate
                // CHECK_EXECUTION/UNKNOWN signal.
                continue;
            }

            BigDecimal actual=metric.actual();
            if (actual.compareTo(
                metric.threshold())>0) {
                out.add(new Alert(
                    key(metric.metricId(),
                        metric.primaryGroup(),
                        metric.scope()),
                    "METRIC_BREACH",
                    actual,metric.threshold()));
            }
        }

        for (Partition part : parts) {
            if (!part.closed()
                && checkpoint.isAfter(part.deadline())) {
                out.add(new Alert(
                    key(
                        "SOURCE_PARTITION_NOT_CLOSED",
                        "SOURCE_READINESS",
                        part.partitionId()),
                    "SOURCE_LATE",null,null));
            }
        }

        return List.copyOf(out);
    }

    static void require(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+" expected="+expected+
                " actual="+actual);
        }
    }

    static void require(
        boolean ok,String label
    ) {
        if (!ok) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        List<Partition> parts=partitions();

        int closed=0;
        int expectedAll=0;
        int observedAll=0;
        int expectedClosed=0;
        int observedClosed=0;

        for (Partition p : parts) {
            expectedAll+=p.expected();
            observedAll+=p.observed();

            if (p.closed()) {
                closed++;
                expectedClosed+=p.expected();
                observedClosed+=p.observed();
            }
        }

        int gap=expectedClosed-observedClosed;
        require(parts.size(),10,"partitions");
        require(closed,9,"closed partitions");
        require(expectedAll,10000,"expected all");
        require(observedAll,9940,"observed all");
        require(expectedClosed,9000,"expected closed");
        require(observedClosed,8970,"observed closed");
        require(gap,30,"closed count gap");

        List<Metric> metricRows=
            metrics(expectedClosed,observedClosed);

        List<Alert> alerts=
            detect(parts,metricRows,CHECKPOINT_ONE);

        long metricBreaches=alerts.stream()
            .filter(a -> "METRIC_BREACH"
                .equals(a.signalKind())).count();
        long sourceLate=alerts.stream()
            .filter(a -> "SOURCE_LATE"
                .equals(a.signalKind())).count();

        require(metricRows.size(),9,"metric rows");
        require(metricBreaches,9,"metric breaches");
        require(sourceLate,1,"readiness breach");
        require(alerts.size(),10,"all alert candidates");

        Router router=new Router();

        // Simulate at-least-once delivery of
        // the SAME checkpoint twice.
        router.ingest(
            "CP-20261210T1020",
            CHECKPOINT_ONE,alerts);
        router.ingest(
            "CP-20261210T1020",
            CHECKPOINT_ONE,alerts);

        require(
            router.occurrences.size(),10,
            "deduped occurrence log");
        require(
            router.incidents.size(),10,
            "incident key count");
        require(
            router.occurrenceTotal(),10,
            "occurrence count after replay");

        AlertKey p10Key=key(
            "SOURCE_PARTITION_NOT_CLOSED",
            "SOURCE_READINESS","P10");

        Incident p10=router.incidents.get(p10Key);
        require(p10!=null,"P10 incident exists");

        p10.acknowledge("SOURCE_ONCALL");
        require(
            p10.state()==IncidentState.ACKED,
            "P10 ACKED");
        require(
            p10.occurrences(),1,
            "P10 first occurrence");

        // A second distinct checkpoint.
        // For teaching only: it reuses the same
        // immutable metric fixture and assumes
        // the source has not changed.
        List<Alert> second=
            detect(parts,metricRows,CHECKPOINT_TWO);
        router.ingest(
            "CP-20261210T1025",
            CHECKPOINT_TWO,second);

        require(
            router.occurrences.size(),20,
            "two checkpoint occurrences");
        require(
            router.incidents.size(),10,
            "same logical incidents");
        require(
            router.occurrenceTotal(),20,
            "sum of unique occurrences");
        require(
            p10.occurrences(),2,
            "P10 two checkpoints");
        require(
            p10.state()==IncidentState.ACKED,
            "P10 ACK retained");

        System.out.printf(
            "partitions=%d closed=%d open=%d "+
            "expected_all=%d observed_all=%d "+
            "closed_gap=%d%n",
            parts.size(),closed,parts.size()-closed,
            expectedAll,observedAll,gap);

        System.out.printf(
            "metric_rows=%d metric_breaches=%d "+
            "source_late=%d alerts=%d%n",
            metricRows.size(),metricBreaches,
            sourceLate,alerts.size());

        System.out.printf(
            "after_replay events=%d incidents=%d "+
            "occurrence_sum=%d%n",
            10,10,10);

        System.out.printf(
            "after_new_checkpoint events=%d incidents=%d "+
            "occurrence_sum=%d p10_state=%s "+
            "p10_occurrences=%d%n",
            router.occurrences.size(),
            router.incidents.size(),
            router.occurrenceTotal(),
            p10.state(),p10.occurrences());
    }
}
~~~

### 23.2. Đầu ra kỳ vọng

~~~text
partitions=10 closed=9 open=1 expected_all=10000 observed_all=9940 closed_gap=30
metric_rows=9 metric_breaches=9 source_late=1 alerts=10
after_replay events=10 incidents=10 occurrence_sum=10
after_new_checkpoint events=20 incidents=10 occurrence_sum=20 p10_state=ACKED p10_occurrences=2
~~~

Các assertion giúp so logic Java và PostgreSQL ở cùng synthetic fixture. Không nên xem kết quả kỳ vọng này như một phép đo đã thực thi trong STEP 4.

### 23.3. Hạn chế bắt buộc phải hiểu

- `LinkedHashMap` **không durable**, không chịu được crash/restart và không bảo đảm multi-process concurrency. Production cần unique constraints + transactional persistence.
- `Router` chỉ mô hình hóa `OPEN/ACKED`, chưa thể hiện approval state transitions đầy đủ, RBAC, escalations, notifications hay close evidence.
- `Router.ingest` không phát notification; trong production cần **outbox/idempotent delivery** để không mất hoặc nhân paging.
- `detect` bỏ qua metric chưa COMPLETED; production phải tạo **CHECK_EXECUTION/UNKNOWN** alert riêng thay vì im lặng.
- `Actual PSI` và counts trong Java là **số đã được đo/giả định**, không có code profiling bin distributions hoặc quét 8.970 raw events.
- Hai checkpoint dùng cùng metrics để dạy idempotency; **không làm như vậy để tuyên bố vi phạm vẫn còn hoặc đã hết** trên production.
- `BigDecimal` tránh lỗi so threshold do floating-point ở những ngưỡng nhỏ; tuy nhiên **ngưỡng và denominator vẫn phải do policy/evidence nguồn quy định**.
- `SOURCE_PARTITION_NOT_CLOSED` chỉ đánh một alert cho P10; nó **không tạo 30 missing-record findings** của partition OPEN.
- `IncidentState.ACKED` là xác nhận đã có người nhận; code **không tự đặt RESOLVED** sau hai checkpoint hay sau biến mất candidate.
- Correlation key dùng fields typed (`record`) thay vì chuỗi nối tùy tiện với delimiter; production còn cần tenant, asset/data product instance, window type và policy generation nếu thực tế yêu cầu.
- Một engine alert tốt phải có **scope và policy semantic stability**: nếu cùng ID nhưng đổi định nghĩa numerator/denominator, phải version change; đừng coi số liệu trước/sau là cùng phép đo.

### 23.4. Bài tập mở rộng từ class

Hãy thử mô phỏng **metric UNKNOWN** bằng cách thêm field `completed=false` cho `CUSTOMER_REF_MISSING`. Lúc đó candidate metric breach không thể dùng rate cũ; cần tự phát **CHECK_EXECUTION/UNKNOWN_REFERENCE** theo policy. Tiếp theo, tạo `CloseEvidence` record chứa source snapshot, re-evaluation coverage, approved correction, consumer ACK và monitoring window; chỉ cho state `RESOLVED` khi đủ các điều kiện. Đây là mở rộng đề xuất, **không giả nhận demo hiện tại đã triển khai**.


## 24. Tình huống hoàn chỉnh: điều phối một đợt cảnh báo đa nhóm

Giả sử checkpoint 10:20 phát hiện 10 candidates theo fixture. Đây là một tình huống **để luyện phản ứng**, không phải log thực của doanh nghiệp. Không tự nhận các giả thuyết nguyên nhân là sự thật khi chưa kiểm tra.

### 24.1. Bản tin ban đầu cho on-call

~~~text
INCIDENT_CANDIDATES: CP-20261210T1020
DATA_PRODUCT: PAYMENT_EVENTS
BUSINESS_DAY: 2026-12-09 Asia/Ho_Chi_Minh
POLICY: DQ-OPS-V1

SOURCE:
  expected_partitions=10
  closed_partitions=9
  open_partitions=P10
  observed_events=9940 / expected=10000
  closed_scope_expected=9000
  closed_scope_observed=8970
  confirmed_closed_count_gap=30
  P10_current_gap=30 (NOT FINAL)
  P10_close_deadline=10:10+07
  detected_at=10:20+07

METRIC CANDIDATES:
  closed_missing=30/9000
  customer_null=54/8970
  invalid_amount=18/8970
  missing_customer_ref=27/8970
  duplicate_affected=9/8970
  status_conflict=12/8970
  late_after_sla=45/8970
  sample_amount_mismatch=6/300
  PSI=0.23

STATUS:
  9 metric breaches on completed closed-scope checks
  1 source-readiness late breach
  10 candidates ≠ 10 proven root causes
  full-scope final publication not authorized
~~~

### 24.2. Triage theo ưu tiên rủi ro

Thứ tự minh họa có thể thay đổi theo hợp đồng consumer:

1. **Bảo vệ giao dịch có thể tạo double side effect**: kiểm 9 duplicate-affected keys và settlement/idempotency. Nếu nguy cơ double charge, HOLD affected actions ngay theo policy.
2. **Bảo vệ báo cáo toàn kỳ**: P10 chưa CLOSED; không phát hành FULL-SCOPE FINAL. Nếu cần cung cấp closed scope, gắn rõ 9/10 partitions và 8.970 observed logical events.
3. **Bảo vệ customer/reference**: giữ 27 missing-reference cases và 54 missing customer IDs khỏi consumer yêu cầu verified identity.
4. **Bảo vệ accuracy tài chính**: 6 mismatches trong mẫu 300 cần kiểm ledger authority; escalate finance nếu phát hiện ảnh hưởng số tiền thực.
5. **Điều tra status/conflicting transition**: 12 cases, kiểm business time và trạng thái trước khi quyết định compensation.
6. **Điều tra validity**: 18 malformed amounts, yêu cầu producer sửa giá trị chứ không đặt default=0.
7. **Điều tra timeliness**: 45 late events; chấm event-time/ingest-time đúng semantics.
8. **Điều tra drift**: PSI=0,23; xem cohort/baseline/campaign, không tự gọi record errors.
9. **Điều phối và correlate**: so impacted keys và upstream release timeline; chỉ gộp parent incident khi xác minh cùng root cause.
10. **Công bố tiếp**: status update nêu rõ known/unknown, containment, owner và checkpoint đánh giá lại; không tự hứa ngày giờ khôi phục.

### 24.3. Timeline minh họa có điều kiện

| Mốc | Quan sát/việc làm | Trạng thái đúng |
|---|---|---|
| **10:10** | P10 quá deadline close | Condition bắt đầu; source alert có thể eligible |
| **10:20** | Monitor phát hiện P10 OPEN và 9 metric breaches | Alert occurrences ghi, full-scope FINAL HOLD |
| **10:23** | Source on-call ACK incident P10 | ACKED, chưa resolved |
| **10:30** | Điều tra producer/CDC/shard, xác minh 30 keys P10 chưa đến | Vẫn PENDING; không gọi 30 missing FINAL |
| **10:40** | Giả định tìm ra một source transport backlog có trace cụ thể | Có verified cause cho **P10**, không tự giải thích mọi metric |
| **11:00** | Đã phê duyệt replay các event P10 còn thiếu | Phải dùng idempotency và bảo toàn source versions |
| **11:20** | **Giả định** P10 nhận thêm 30 keys, được publisher CLOSED | P10 expected=1.000, observed=1.000 |
| **11:30** | Re-evaluation/consumer ACK hoàn tất cho nhóm P10 | Có thể RESOLVE readiness incident nếu đủ evidence |

Khi P10 closed và nhận thêm 30 **đúng logical keys**, tổng mới:

\[
\mathrm{ObservedAll}=9940+30=9970,
\quad
\mathrm{ExpectedAll}=10000,
\]

\[
\mathrm{ConfirmedGapAllClosed}=10000-9970=30.
\]

**Quan trọng:** 30 missing còn lại là những gaps **đã xác nhận ở P01/P02/P04/P06/P08**, **không** biến mất khi P10 hồi phục. Không được đóng `CLOSED_RECORD_GAP` chỉ vì source-readiness của P10 đã RESOLVED. Nếu về sau replay đủ 30 keys ở các partitions đó, expected và observed có thể cùng 10.000; vẫn phải kiểm **key-set equality**, không chỉ count, và re-evaluate rules trên các records bổ sung.

### 24.4. Chỉ một đợt sửa nguồn không làm mọi metric tự PASS

Sau khi P10 CLOSED, population full-scope tăng từ **8.970 closed observed** lên **9.970 closed observed**. Những rate `54/8970`, `18/8970`, `27/8970` là kết quả của **scope cũ** và không còn là full-scope rates. Cần chạy lại checks trên P10 và thống kê đúng denominator mới; không lấy cũ chia 9.970 rồi gọi đó là current metrics. Có thể có thêm các finding mới trong P10.

Nhóm sample-accuracy cũng có denominator **300**, chỉ thay khi sampling plan/reference snapshot thay đổi. PSI phải tính lại trên **full-scope data** hoặc tiếp tục gắn nhãn **CLOSED_P01_P09**; không giữ số 0,23 như full-source drift.

### 24.5. Mẫu cập nhật stakeholder

> Tại checkpoint 10:20 (giờ Việt Nam), 9/10 phân vùng đã đóng. Chúng tôi xác nhận chênh lệch 30 logical events trong 9 phân vùng đó; P10 còn OPEN và chậm quá hạn 10:10, nên 30 records chênh lệch ở P10 **chưa được kết luận thiếu thật**. Đã ghi các cảnh báo quality riêng theo từng nhóm và đang kiểm khả năng ảnh hưởng downstream; báo cáo toàn kỳ chưa thể công bố FINAL. Bản cập nhật tiếp theo sẽ nêu kết quả kiểm nguồn, các giao dịch cần bảo vệ, tiến độ sửa có phê duyệt và tình trạng đánh giá lại theo snapshot mới.

Một bản tin tốt **không tuyên bố tất cả alert đều cùng một nguyên nhân**, không tiết lộ PII và không dùng từ “đã hoàn tất” khi mới ACK.

### 24.6. Tính ba mốc thời gian vận hành

Theo timeline ví dụ:

- **Detection delay tính từ SLA breach:** condition tại 10:10, phát hiện 10:20 → **10 phút**.
- **Acknowledgment latency:** phát hiện 10:20, ACK 10:23 → **3 phút**.
- **Incident duration theo ví dụ:** phát hiện 10:20, đủ close evidence 11:30 → **70 phút**.

Đây là **một tình huống**, không phải `MTTD/MTTA/MTTR` trung bình của nhiều incidents. Khi báo KPI tổng, phải có population incident đã đóng/mở, timezone chuẩn, censoring policy cho unresolved incidents và tránh lấy thời điểm alert được gửi lại thay first detection.

## 25. Kiểm thử runbook trước khi giao cho ca trực

Một runbook chỉ viết thành văn bản nhưng chưa bao giờ được test có thể làm tình huống xấu hơn trong production. Có thể dùng **tabletop exercise** và **synthetic data fixture** để kiểm từng decision branch mà không chạm dữ liệu thật.

### 25.1. Ma trận ca kiểm tối thiểu

| Ca | Điều kiện giả lập | Hành vi mong đợi |
|---|---|---|
| 1 | Source P10 OPEN trước 10:10 | Không gán final missing; chờ SLA policy |
| 2 | Source P10 OPEN tại 10:20 | SOURCE_READINESS_LATE, owner, full-scope gate |
| 3 | Closed expected 9.000, observed 8.970 | Count gap 30; kiểm exact expected key set |
| 4 | Count expected=observed nhưng missing và duplicate bù nhau | Key-set comparison vẫn phát hiện missing |
| 5 | `customer_id` NULL | COMPLETENESS, không tự missing parent |
| 6 | Customer key nonblank, CLOSED MDM không có | REFERENTIAL finding có authority evidence |
| 7 | MDM incomplete/shard missing | UNKNOWN_REFERENCE, không orphan FINAL |
| 8 | Amount text `12x00` | VALIDITY conversion, business amount NOT_EVALUATED |
| 9 | Amount typed −200 | BUSINESS_FAIL, không NumberFormatException |
| 10 | 6/300 mismatches với ledger sampled | ACCURACY_SAMPLE, không exact full count |
| 11 | PSI 0,23 nhưng current source OPEN một phần | Scope/baseline check trước full-scope drift |
| 12 | Hai ACTIVE SCD2 Customer rows cùng as-of | AMBIGUOUS, không LIMIT 1 |
| 13 | Hai identical delivery attempts | Dedupe, giữ evidence, không nhân payment |
| 14 | Same key, conflicting payload hash | HOLD affected, escalate producer |
| 15 | Accepted correction/new version | Link supersession, không đánh duplicate tùy tiện |
| 16 | Event arrived 15m late | TIMELINESS finding nếu SLA=10m, giữ event-time |
| 17 | Invalid timestamp 30/2 | VALIDITY parse, không tính late bằng timestamp giả |
| 18 | DQ rule timeout | CHECK_EXECUTION/UNKNOWN, không data PASS/FAIL |
| 19 | Critical rule not evaluated nhưng dashboard PASS khác 99% | HOLD theo policy, coverage warning |
| 20 | Source READY nhưng consumer chưa ACK corrected publication | PUBLICATION incident vẫn OPEN |
| 21 | Một alert gửi lại cùng checkpoint | 1 occurrence, không tăng incident count |
| 22 | Cùng alert ở checkpoint mới, chưa resolved | Occurrence mới, cùng incident |
| 23 | Alert severity P1 chưa ACK quá SLO | Escalate backup/on-call rota |
| 24 | Alert với denominator=0 | N/A/UNKNOWN, không 0%/100% |
| 25 | Two-window threshold chưa đủ | Candidate/pending, không paging trừ critical exception |
| 26 | Rate dao động quanh ngưỡng | Hysteresis tránh alert flap |
| 27 | Threshold đổi trong incident | Require policy approval, keep old version evidence |
| 28 | Data corrected nhưng recheck chưa chạy | Remediation pending, không đóng |
| 29 | Recheck passed nhưng downstream side effect chưa reconciled | MONITORING/OPEN, không đóng premature |
| 30 | False positive do join sai tenant | Fix rule, re-evaluate, công bố false-positive lineage |
| 31 | Producer release tạo null và type errors cùng lúc | Correlate có evidence, giữ findings riêng |
| 32 | P10 closed +30, 30 closed gaps còn lại | Resolve readiness, completeness còn issue |
| 33 | Quarantine thao tác trùng trong retry | Idempotency guard tránh side effects |
| 34 | Backend query tiếp tục chạy sau cancel | DBA-led cleanup, không launch chồng tùy tiện |
| 35 | Alert payload chứa Customer PII | Restrict/mask, incident bảo mật khi phù hợp |

### 25.2. Acceptance tests cho engine cảnh báo

- **Metric semantic invariant:** đúng numerator/denominator/grain/snapshot; min denominator; nguồn UNKNOWN không bị dùng như COMPLETED.
- **Threshold invariant:** so `>`, `>=`, threshold units và scale đúng policy; PSI không được diễn giải như rate.
- **Dedup invariant:** cùng `(checkpoint,asset,alert,scope,policy)` lặp lại không tăng occurrence; checkpoint mới tăng occurrence nhưng không mở ticket khác trong cùng incident generation.
- **Lifecycle invariant:** `ACKED` không tự RESOLVED khi alert tạm biến mất; closure cần evidence và approval/consumer ACK.
- **Routing invariant:** nhóm SOURCE_READINESS tới source owner, REFERENTIAL tới MDM+producer, CHECK_EXECUTION tới runner/DBA; escalation fallback tồn tại.
- **Security invariant:** alert payload không lộ secret/PII, chỉ link evidence có phân quyền.
- **Reprocessing invariant:** old/new evaluation generations còn tái lập, không thay raw values.
- **Failure invariant:** monitoring/backpressure/timeouts không biến thành 0 data FAIL, không tạo false data PASS.

### 25.3. Kiểm hysteresis bằng chuỗi cố định

Với policy **open >0,50% trong hai complete windows** và **close <0,30% trong ba complete windows**, chuỗi:

~~~text
Window 1: 0,58% -> pending_open_1
Window 2: 0,61% -> OPEN
Window 3: 0,49% -> vẫn OPEN, chưa đạt close threshold
Window 4: 0,29% -> close_candidate_1
Window 5: 0,25% -> close_candidate_2
Window 6: 0,28% -> metric condition cleared
~~~

Ở cửa sổ 6, **metric condition** đủ điều kiện clear sau ba windows dưới ngưỡng; **incident** chỉ RESOLVED sau khi đạt thêm correction/revalidation/consumer criteria. Nếu cần tránh policy flapping và paging lại, có thể chuyển `MONITORING` trước `RESOLVED`.

Nếu có `critical_payment_violation` ở một record, policy có thể mở incident ngay bất kể hai-window persistence; exception ấy phải version hóa và log rõ.


## 26. Bài tập độc lập: thiết kế runbook cho 8 phân vùng `ORDER_PAYMENTS`

Một hệ thống khác công bố data product `ORDER_PAYMENTS` với **8 phân vùng Q01–Q08** cho ngày nghiệp vụ 2026-12-09. Mỗi partition theo source manifest có **500 logical events kỳ vọng**. Tại checkpoint 10:20+07 ngày 10/12, Q01–Q07 đã CLOSED/EXHAUSTIVE, Q08 OPEN và đã quá source-close deadline 10:10+07.

| Partition | Expected | Observed | State |
|---|---:|---:|---|
| Q01 | 500 | 498 | CLOSED |
| Q02 | 500 | 500 | CLOSED |
| Q03 | 500 | 495 | CLOSED |
| Q04 | 500 | 500 | CLOSED |
| Q05 | 500 | 499 | CLOSED |
| Q06 | 500 | 500 | CLOSED |
| Q07 | 500 | 498 | CLOSED |
| Q08 | 500 | 480 | OPEN |

Chỉ với **7 CLOSED partitions**, rule engines đã tạo các metric sau (giả định sources/reference đầy đủ, checks COMPLETED và numerator đã dedup đúng grain):

| Metric | Issues | Denominator | Threshold | Primary group |
|---|---:|---:|---:|---|
| `CLOSED_RECORD_GAP` | Tính từ manifest | Expected CLOSED | >0,20% | COMPLETENESS |
| `CUSTOMER_ID_NULL` | 28 | Observed CLOSED | >0,50% | COMPLETENESS |
| `INVALID_AMOUNT_TEXT` | 7 | Observed CLOSED | >0,30% | VALIDITY |
| `CUSTOMER_REF_MISSING` | 10 | Observed CLOSED | >0,20% | REFERENTIAL |
| `DUPLICATE_EVENT_KEY` | 4 | Observed CLOSED | >0% | UNIQUENESS |
| `STATUS_CONFLICT` | 6 | Observed CLOSED | >0,20% | CONSISTENCY |
| `LATE_AFTER_SLA` | 21 | Observed CLOSED | >0,50% | TIMELINESS |
| `AMOUNT_MISMATCH_SAMPLE` | 4 | **200 sampled** | >1,50% | ACCURACY |
| `AMOUNT_DISTRIBUTION_PSI` | — | Baseline/current bins | >0,20 | DISTRIBUTION |

Để dễ tính, áp dụng **immediate threshold comparison** cho bài tập và giả định mỗi metric rule có một candidate alert nếu vượt threshold. Trong hệ thật, persistence, severity, confidence và business gate còn phải kiểm riêng.

### 26.1. Câu hỏi số liệu và phạm vi

1. Có bao nhiêu expected/observed logical events trên cả 8 partitions?
2. Có bao nhiêu CLOSED partitions, expected CLOSED và observed CLOSED?
3. Có bao nhiêu **confirmed missing-by-count** trong 7 CLOSED partitions?
4. Q08 có chênh lệch observed–expected bao nhiêu? Được gọi là confirmed missing chưa?
5. Tổng **apparent source gap** giữa expected all và observed all là bao nhiêu? Vì sao không đồng nghĩa confirmed missing?
6. Tính `CLOSED_RECORD_GAP` rate trên expected CLOSED.
7. Tính `CUSTOMER_ID_NULL` rate trên observed CLOSED.
8. Tính `INVALID_AMOUNT_TEXT` rate trên observed CLOSED.
9. Tính `CUSTOMER_REF_MISSING` rate trên observed CLOSED.
10. Tính `DUPLICATE_EVENT_KEY` rate trên observed CLOSED.
11. Tính `STATUS_CONFLICT` rate trên observed CLOSED.
12. Tính `LATE_AFTER_SLA` rate trên observed CLOSED.
13. Tính `AMOUNT_MISMATCH_SAMPLE` rate và giải thích denominator.
14. `PSI=0,18` có nghĩa 18% records sai không? Có vượt ngưỡng không?
15. Những **metric alerts nào** vượt threshold theo giả định immediate?
16. Có bao nhiêu metric breaches? Có bao nhiêu SOURCE_READINESS alerts?
17. Có bao nhiêu **alert candidates tổng** tại checkpoint?
18. Có được cộng tất cả issue counts để có số affected logical events duy nhất không?
19. Nếu một nguồn ngừng đóng Q08 nhưng observed count tăng từ 480 lên 495, có thể đóng readiness incident ngay không?
20. Nếu Q08 nhận đủ 20 events còn chênh và CLOSED, toàn tập expected/observed lúc đó là bao nhiêu và confirmed closed gap còn bao nhiêu?

### 26.2. Câu hỏi lựa chọn runbook và owner

21. Hai cảnh báo `CUSTOMER_ID_NULL` và `CUSTOMER_REF_MISSING` có cùng hướng xử lý không? Tại sao?
22. Khi `CUSTOMER_REF_MISSING` tăng nhưng MDM chưa CLOSED, nên kết luận gì?
23. Khi `INVALID_AMOUNT_TEXT` là `"12x00"`, có nên tạo business finding `AMOUNT_NOT_POSITIVE` không?
24. Khi đã parse amount `-200` sang long, lỗi thuộc nhóm nào?
25. Q03 thiếu năm records trên closed manifest: ai cần kiểm producer/ingest và cần evidence nào?
26. Có bốn duplicate affected payments; kiểm tra gì trước khi replay?
27. Nếu cùng payment key nhưng payload hashes khác nhau, có được chọn row mới nhất không?
28. Nếu status PAID từ hệ A và REFUNDED từ hệ B, làm sao tránh false consistency alert?
29. `LATE_AFTER_SLA` và `Q08 SOURCE_NOT_CLOSED` khác nhau ra sao?
30. Vì sao 4/200 amount mismatches không chứng minh 2% của toàn 3.490 records đều sai?
31. Khi nào drift PSI tăng là thay đổi kinh doanh hợp lệ thay vì dữ liệu hỏng?
32. Nếu rule CHECK_TIMEOUT trả về số FAIL=0, có được báo healthy không?
33. Một alert critical chưa ACK theo SLO cần ai điều phối và escalation nào?
34. Trong trường hợp nào nên HOLD full-scope publication thay vì chỉ PROVISIONAL closed scope?
35. Ai có quyền chấp nhận ngoại lệ và thay threshold để đóng một alert?

### 26.3. Câu hỏi kỹ thuật alert engine và quy trình sửa

36. Tạo correlation key tối thiểu cho một incident nhưng không gộp sai tenant/window/rule version.
37. Nêu khác biệt giữa `alert occurrence key` và `incident correlation key`.
38. Nếu một candidate checkpoint bị replay ba lần, số unique occurrences và incident count nên là bao nhiêu?
39. Khi có một checkpoint mới chứa cùng 7 candidates, unique occurrences và incidents thay đổi thế nào?
40. Vì sao ACK không phải RESOLVED? Cần những evidence nào?
41. Nêu ít nhất 12 metadata fields của một alert contract có thể kiểm toán.
42. Viết SQL phác thảo xác định CLOSED expected/observed gap và OPEN partitions quá SLA.
43. Viết SQL phác thảo tỷ lệ null, có `NULLIF` cho denominator zero.
44. Viết SQL phát hiện expected keys thiếu bằng anti-join, không chỉ count.
45. Viết cách phát hiện rule evaluation chưa hoàn tất mà không gắn dữ liệu FAIL.
46. Áp hysteresis: mở khi >0,50% hai complete windows, đóng khi <0,30% ba complete windows. Chuỗi 0,58%, 0,61%, 0,29%, 0,25%, 0,28% làm alert chuyển thế nào?
47. Thiết kế action khi alert source được sửa nhưng downstream report đã được sử dụng.
48. Đề xuất ít nhất 10 golden tests cho runbook và alert router.
49. Tính detection delay và ACK latency nếu source-close deadline=10:10, alert detected=10:20, ACK=10:24.
50. Viết một thông điệp dashboard/on-call trung thực có các số liệu cần thiết, ít nhất 3 nhóm alerts và trạng thái không thể kết luận.

## 27. Đáp án và lời giải cho 50 câu hỏi

### 27.1. Số liệu, ngưỡng và phạm vi

**Câu 1.** Expected toàn nguồn là `8×500=4.000`. Observed tổng:

\[
498+500+495+500+499+500+498+480
=\boxed{3.970}.
\]

**Câu 2.** Có **7 CLOSED partitions**. Expected CLOSED `7×500=3.500`. Observed CLOSED:

\[
498+500+495+500+499+500+498
=\boxed{3.490}.
\]

**Câu 3.** Confirmed count gap trong CLOSED:

\[
3.500-3.490=\boxed{10}.
\]

Theo partition: Q01 thiếu 2, Q03 thiếu 5, Q05 thiếu 1, Q07 thiếu 2; tổng 10. Để chứng minh **đúng 10 logical keys cụ thể**, phải đối chiếu expected key set với observed key set; chỉ chênh lệch count là evidence cấp tổng.

**Câu 4.** Q08 còn `500−480=20` apparent gap nhưng nguồn **OPEN**, nên **không có final missing finding**; vẫn là `SOURCE_NOT_READY/UNKNOWN_FINAL_COMPLETENESS`. Source-close trễ là một alert vận hành riêng.

**Câu 5.** Apparent gap toàn nguồn:

\[
4.000-3.970=\boxed{30},
\]

trong đó 10 thuộc closed cohort và 20 thuộc Q08 OPEN. Không thể gọi tất cả 30 là **confirmed missing**.

**Câu 6.** Closed gap rate:

\[
\frac{10}{3500}\times100
=\boxed{0{,}2857\%\approx0{,}286\%}.
\]

**Vượt threshold >0,20%.**

**Câu 7.** Customer ID null:

\[
\frac{28}{3490}\times100
=\boxed{0{,}8023\%\approx0{,}802\%}.
\]

**Vượt >0,50%.**

**Câu 8.** Invalid amount text:

\[
\frac7{3490}\times100
=\boxed{0{,}2006\%\approx0{,}201\%}.
\]

**Không vượt >0,30%.** Rule vẫn ghi 7 findings; không vượt alert threshold không có nghĩa dữ liệu PASS.

**Câu 9.** Missing Customer reference:

\[
\frac{10}{3490}\times100
=\boxed{0{,}2865\%\approx0{,}287\%}.
\]

**Vượt >0,20%**, giả định MDM đã CLOSED, child keys nonblank và checker hoàn tất.

**Câu 10.** Duplicate affected:

\[
\frac4{3490}\times100
=\boxed{0{,}1146\%\approx0{,}115\%}.
\]

**Vượt >0%**. Đây là bốn affected logical keys theo đề, không mặc nhiên là bốn giao dịch đã thu hai lần.

**Câu 11.** Status conflicts:

\[
\frac6{3490}\times100
=\boxed{0{,}1719\%\approx0{,}172\%}.
\]

**Không vượt >0,20%**; vẫn cần xử lý per-record critical gate nếu có.

**Câu 12.** Late after SLA:

\[
\frac{21}{3490}\times100
=\boxed{0{,}6017\%\approx0{,}602\%}.
\]

**Vượt >0,50%**.

**Câu 13.** Accuracy mismatch trong sample:

\[
\frac4{200}\times100=\boxed{2{,}00\%}.
\]

**Vượt >1,50%**. Denominator là **200 verified sampled records**, không phải 3.490 toàn closed cohort.

**Câu 14.** PSI=**0,18** là độ dịch chuyển phân phối theo baseline/bins, **không phải 18% bản ghi sai**. Nó **không vượt** ngưỡng minh họa `>0,20`.

**Câu 15.** Sáu metric breaches: `CLOSED_RECORD_GAP`, `CUSTOMER_ID_NULL`, `CUSTOMER_REF_MISSING`, `DUPLICATE_EVENT_KEY`, `LATE_AFTER_SLA`, `AMOUNT_MISMATCH_SAMPLE`. Ba metric không vượt: `INVALID_AMOUNT_TEXT`, `STATUS_CONFLICT`, `AMOUNT_DISTRIBUTION_PSI`.

**Câu 16.** **6 metric breaches** và **1 SOURCE_READINESS alert** cho Q08 OPEN quá deadline 10:10 tại 10:20.

**Câu 17.** Tổng **7 alert candidates** theo immediate threshold policy. Đây là số tín hiệu; không phải số root causes đã xác minh hay số incidents phải tạo sau correlation.

**Câu 18.** Không. Các issue sets có thể overlap cùng logical event; accuracy có denominator sample, PSI không phải số record lỗi. Muốn số affected unique events, đếm distinct event keys trong union findings đã xác minh đúng grain/scope.

**Câu 19.** Không. Q08 từ 480→495 chỉ giảm gap tạm thời từ 20→5; source vẫn OPEN. Runbook readiness chỉ đóng sau publisher xác nhận CLOSED/EXHAUSTIVE, source key-set/re-evaluation và downstream acceptance theo contract.

**Câu 20.** Nếu Q08 nhận thêm đúng 20 keys và CLOSED: observed all `3.970+20=3.990`, expected=4.000, **confirmed closed gap còn 10** ở Q01/Q03/Q05/Q07. Không đóng completeness incident của các phân vùng ấy vì Q08 hồi phục. Các data metrics mới phải re-evaluate trên scope đủ 3.990 events.

### 27.2. Chọn runbook, root cause và hành vi

**Câu 21.** Khác. `CUSTOMER_ID_NULL` là child completeness: source producer phải bổ sung đúng ID; `CUSTOMER_REF_MISSING` là child key nonblank không match authoritative parent: kiểm tenant/namespace, MDM availability, valid-time và owner mapping. Không tạo ghost Customer để chữa cả hai.

**Câu 22.** Nếu MDM chưa CLOSED/EXHAUSTIVE hoặc lookup timeout, phải ghi `UNKNOWN_REFERENCE_NOT_READY`/CHECK_EXECUTION, không khẳng định parent không tồn tại. Gửi source/platform owner và giữ business gate theo risk.

**Câu 23.** Không. `"12x00"` chưa parse thành amount theo contract, nên `AMOUNT_NOT_POSITIVE` là `NOT_EVALUATED_DEPENDENCY`. Lỗi đã chứng minh là `INVALID_AMOUNT_TEXT` ở validity/conversion.

**Câu 24.** `-200` parse được sang long; với PAID amount>0, đó là **business value FAIL**, không phải conversion error.

**Câu 25.** Producer/source owner và ingestion owner kiểm source manifest exact expected IDs, publisher status CLOSED, transport/CDC offsets, sink failures, partition/shard version, eligibility filters, keys có bị duplicate bù thiếu không. Không sửa raw hoặc fabricate 5 keys nếu chưa xác nhận nguồn sự thật.

**Câu 26.** Kiểm tenant/business event key, source version, payload hash, at-least-once retries, idempotency/settlement side effects, downstream ACK và conflict. Tránh replay gây double-charge trước khi có idempotency plan.

**Câu 27.** Không chọn latest row tùy tiện. Phải kiểm correction/supersession semantics có thẩm quyền, phân biệt conflicting duplicate và legitimate version, HOLD affected actions nếu nguy cơ.

**Câu 28.** Pin cả hai hệ vào đúng object, valid-time/recorded-time, sequence và allowed state transitions. REFUNDED sau PAID có thể hợp lệ; hai snapshot ở hai mốc khác nhau không tự là inconsistency.

**Câu 29.** `LATE_AFTER_SLA` đo event đã nhận nhưng đến chậm theo event/ingest time; Q08 OPEN nghĩa là không có bằng chứng source đã đóng để kết luận full population. Một event late không giống một event chưa từng xuất hiện.

**Câu 30.** `4/200=2%` chỉ mô tả sample được kiểm. Không có xác nhận random/stratified frame, inclusion probability, reference authority và uncertainty, không được tuyên bố 2% chính xác của cả 3.490 events sai. Có thể là oversampled high-risk transactions.

**Câu 31.** Nếu source/tenant/bins/baseline tương đương và data changes phản ánh campaign, mùa vụ, price mix hoặc hành vi người dùng thực, drift có thể hợp lệ; cần business review. Nếu do mapper đổi đơn vị/loại bỏ records, đó là pipeline defect. PSI tự nó không xác định cause.

**Câu 32.** Không. CHECK_TIMEOUT khiến result **UNKNOWN/NOT_EVALUATED**, không phải healthy hay data FAIL=0; phải công bố coverage gap và checker health alert.

**Câu 33.** Primary on-call nhận ACK và điều phối. Nếu quá ACK SLO, route theo backup/escalation rota hoặc incident commander theo severity; ghi timestamps, không chờ vô hạn một owner không phản hồi.

**Câu 34.** Khi consumer yêu cầu đầy đủ cả 8 partitions, source chưa CLOSED và không thể tách closed-scope report an toàn, phải HOLD full-scope. PROVISIONAL chỉ khi hợp đồng cho phép partial coverage và người dùng thấy scope/unknown rõ, không dùng cho critical settlement/regulatory quyết định nếu policy cấm.

**Câu 35.** Threshold change cần DQ rule owner và business/risk approver với policy version, evidence và effective time; **approved exception** cần người có thẩm quyền chấp nhận residual risk, có scope/expiry. Không cho on-call tự tăng threshold để đóng alert.


### 27.3. Khóa tương quan, SQL và quản trị incident

**Câu 36.** Một incident correlation key có thể gồm `(asset,primary_alert_family,tenant_or_partition_scope,business_window,policy_version)`. Nếu cùng group chứa nhiều rules có remediation độc lập, thêm `rule_id` để tránh gộp sai. Không dùng một chuỗi đơn thuần `"all-completeness-2026-12-09"` gom T1 và T2 khi owners/causes khác nhau.

**Câu 37.** `Alert occurrence key` phải phân biệt checkpoint/evaluation generation để giữ audit mỗi lần quan sát; `incident correlation key` cố ý **không chứa checkpoint** để nhiều occurrences có thể cập nhật cùng incident OPEN. Nếu có approved correction hoặc incident đã RESOLVED rồi tái phát, policy xác định new incident generation liên kết previous ID.

**Câu 38.** Nếu 7 candidates ở **cùng checkpoint** được giao ba lần, vẫn có **7 unique alert occurrences** và tối đa **7 incident keys** trước khi correlation theo root cause. Không tạo 21 occurrences hoặc tickets.

**Câu 39.** Sau checkpoint mới cũng có 7 candidates cùng correlation keys, unique occurrences tăng thành **14**, nhưng incident keys vẫn **7** (trước khi correlation) nếu chưa có new incident generation. State ACKED/MITIGATING được giữ, không tự reset OPEN.

**Câu 40.** ACK chỉ có nghĩa có người nhận. RESOLVED cần source/reference readiness, data correction được phê duyệt nếu cần, rule re-evaluation đầy đủ trên đúng snapshot/version, affected key-set reconciled, required consumers nhận corrected publication/ACK, risk owner chấp nhận residual exception nếu có, monitoring period theo policy và closure audit.

**Câu 41.** Ví dụ hơn 12 fields: `alert_id,rule_id,metric_id,primary_group,asset,source_system,tenant_id,partition_id,business_date,source_snapshot_id,reference_snapshot_id,policy_version,observed_at,numerator,denominator,coverage,evaluation_status,threshold,trigger_policy,severity,confidence,incident_key,owner_id,backup_owner_id,runbook_version,evidence_ref,required_gate,first_seen,last_seen,close_evidence_ref,notification_status`.

**Câu 42.** Ví dụ SQL dùng `exercise_partitions` đã có expected/observed counts và close deadline:

~~~sql
SELECT
  SUM(expected_count) FILTER (
    WHERE source_state='CLOSED'
  ) AS expected_closed,
  SUM(observed_count) FILTER (
    WHERE source_state='CLOSED'
  ) AS observed_closed,
  SUM(expected_count-observed_count) FILTER (
    WHERE source_state='CLOSED'
  ) AS closed_count_gap
FROM exercise_partitions;

SELECT partition_id,expected_count,observed_count
FROM exercise_partitions
WHERE source_state<>'CLOSED'
  AND source_close_deadline
    < TIMESTAMPTZ '2026-12-10 10:20:00+07';
~~~

Kết quả lần lượt **3.500, 3.490, 10** và **Q08**. Câu SQL chỉ minh họa count gap; cần source manifest/key-set proof để kết luận entity-level missing.

**Câu 43.** Từ rule metric ledger `exercise_customer_null_results` một row theo cohort:

~~~sql
SELECT
    missing_n,eligible_observed_n,
    ROUND(
      100.0*missing_n/NULLIF(eligible_observed_n,0),
      2
    ) AS missing_pct
FROM exercise_customer_null_results
WHERE evaluation_status='COMPLETED'
  AND business_date=DATE '2026-12-09';
~~~

Nếu denominator=0, trả NULL/N/A, không tự 0% hoặc 100%. Nếu evaluation_status UNKNOWN, dashboard phải báo checker/readiness thay vì dùng một metric value cũ.

**Câu 44.** Anti-join theo **đúng logical key**:

~~~sql
SELECT
  e.tenant_id,e.partition_id,e.event_id
FROM expected_events AS e
WHERE e.source_snapshot_id='EXERCISE-CLOSED-V1'
  AND NOT EXISTS (
      SELECT 1
      FROM observed_events AS o
      WHERE o.tenant_id=e.tenant_id
        AND o.partition_id=e.partition_id
        AND o.event_id=e.event_id
        AND o.source_snapshot_id=e.source_snapshot_id
  );
~~~

Đây là schema giả định. Các expected keys phải được source publisher xác nhận, và cần quy tắc tương đương cho retractions/versions. `COUNT(expected)-COUNT(observed)` có thể bằng 0 dù một số keys bị thiếu và others bị nhân trùng.

**Câu 45.** Xây planned evaluation manifest, so terminal `PASS/FAIL` với `TIMEOUT/NOT_EVALUATED/UNKNOWN/CANCELLED` theo `(run,partition,rule,policy,snapshot)`. Cảnh báo `INSUFFICIENT_RULE_COVERAGE` nếu missing; đừng ghi các planned missing keys như business FAIL. Chỉ rerun khi resource/time budget, reference readiness và idempotency cho phép.

**Câu 46.** Window 1 0,58% → `pending_open_1`; window 2 0,61% → **OPEN**; windows 3,4,5 đều dưới 0,30% nên sau window 5 **metric alert condition có thể clear**. Incident vẫn yêu cầu repair/revalidation/downstream close evidence mới chuyển RESOLVED; không tự đóng chỉ vì ba con số đẹp.

**Câu 47.** Khi alert source được sửa nhưng dashboard/report đã có consumer, cần có versioned re-evaluation trên source/reference snapshot, so old/new metric/affected keys, tạo new publication generation và restatement, gửi thông báo idempotent, nhận consumer ACK, kiểm downstream side effects, giữ audit và closing evidence. Không xóa old report rồi thay im lặng.

**Câu 48.** Tối thiểu 10 tests: (1) source OPEN before SLA; (2) OPEN after SLA; (3) closed count gap; (4) count equal nhưng key mismatch; (5) customer ID NULL vs missing parent; (6) MDM unavailable → UNKNOWN; (7) exact delivery duplicate; (8) conflicting duplicate; (9) invalid amount vs negative typed amount; (10) late event vs missing event; (11) PSI drift với partial scope; (12) missing checker outcome; (13) same-checkpoint replay; (14) new checkpoint same incident; (15) ACK không tự RESOLVED; (16) consumer no ACK; (17) threshold equal-boundary `>` vs `>=`; (18) denominator zero; (19) high severity escalation; (20) approved exception expiry và reopening.

**Câu 49.** Source-close breach tại 10:10, detect 10:20 → **10 phút detection delay**; ACK lúc 10:24 → **4 phút acknowledgment latency**. Đó là hai phép đo cho **một event/incident**, không phải MTTD/MTTA trung bình tổ chức.

**Câu 50.** Mẫu thông điệp:

> Kỳ 09/12/2026 của `ORDER_PAYMENTS`, tại 10:20 ngày 10/12: **7/8 partitions CLOSED**. Có **3.500 events kỳ vọng và 3.490 observed trong closed scope**, nên xác nhận chênh lệch count **10**, cần đối soát logical keys. `Q08` OPEN với 480/500 observed, **20 events chênh lệch chưa được kết luận thiếu FINAL**; source đã trễ quá deadline. Trên 3.490 events closed: `CUSTOMER_ID_NULL=28/3490≈0,802%`, `CUSTOMER_REF_MISSING=10/3490≈0,287%`, `DUPLICATE_AFFECTED=4/3490≈0,115%`, `LATE_AFTER_SLA=21/3490≈0,602%`; sample accuracy `4/200=2%`, không phải full-population error rate. Có **6 metric candidates vượt ngưỡng** và **1 source-readiness candidate** theo immediate example policy. Các groups được chuyển owner để xác minh; full-scope FINAL chưa được phép khi Q08 OPEN. Việc sửa và kết quả sau kiểm lại sẽ có publication version riêng.

Mẫu thông điệp không tự nhận đã xác minh root cause, không gọi 30 apparent gap là confirmed missing, không trộn metric sample denominator 200 với 3.490 và không hiển thị PSI 0,18 như 18% bản ghi sai.


## 28. Đánh giá chất lượng runbook và checklist vận hành

Runbook không thể coi là tốt chỉ vì có nhiều trang. Nó cần **dễ tìm đúng phiên bản trong ca trực, chỉ ra quyết định an toàn, giảm thời gian phản ứng, không tạo false fixes và cải thiện chất lượng theo thời gian**.

### 28.1. Scorecard hiệu quả vận hành

| KPI | Định nghĩa | Diễn giải/điểm cần tránh |
|---|---|---|
| **Detection delay** | `alert_detected_at−condition_began_at` | Chỉ khi biết condition start; không tự thay bằng source event time |
| **MTTD** | Trung bình thời gian phát hiện trên incident population đã định nghĩa | Ghi cohort, sample size, event types |
| **MTTA** | Trung bình `first_ack_at−first_alert_at` | ACK không phải sửa xong |
| **Time to containment** | `containment_confirmed_at−first_detected_at` | Bảo vệ downstream; không đồng nghĩa dữ liệu đã sửa |
| **MTTR** | Trung bình thời gian phục hồi theo **định nghĩa recovery đã phê duyệt** | Có thể là recover service, not all records corrected |
| **Time to verified repair** | `revalidation_accepted_at−detected_at` | Tính cả data correction và checks |
| **Consumer reconciliation delay** | `last_required_consumer_ack−corrected_publication_at` | Đúng publication generation |
| **Alert precision (adjudicated)** | Confirmed actionable alerts / alerts đã được phân loại true/false | Không bỏ ẩn inconclusive mà không báo |
| **Alert adjudication coverage** | Alerts có confirmed disposition / alerts đến hạn review | False positives và unknown rõ |
| **Missed-detection rate** | Proven incidents không tạo alert đúng thời hạn / proven incidents | Cần independent audits/instrumentation |
| **Repeated incident rate** | Incident lặp lại cùng confirmed cause trong window quy định | Không chỉ so alert IDs |
| **Auto-resolution without evidence** | Incidents closed thiếu re-evaluation/approval/ACK | Mục tiêu gần 0 với critical scope |
| **Runbook adoption** | Incident handling có đúng runbook/version theo policy | Không ép mọi incident phải giống nhau |
| **Runbook coverage** | Alert groups có SOP có owner/triage/close criteria / required groups | Đếm cả backup/escalation |
| **Quarantine/replay failure rate** | Approved remediation attempts thất bại / attempts | Không đếm lại source delivery retries như incidents |
| **Change-induced alerts** | Alert sau schema/policy/release change được xác nhận causally related | Correlation ≠ causation |
| **Evaluation coverage** | Completed required DQ checks / planned applicable checks | 0 FAIL khi coverage=0 không healthy |
| **Unresolved critical alert age** | Age từ first_seen đến thời điểm kiểm | Theo dõi các incident còn OPEN, không loại khỏi báo cáo |

### 28.2. Ví dụ precision và phạm vi chưa kết luận

Giả sử trong một kỳ có **20 alerts đến hạn adjudication**: **15 confirmed actionable**, **3 false positives** do instrument/rule bug và **2 chưa đủ evidence**. Khi đó:

\[
\mathrm{AdjudicationCoverage}
=\frac{15+3}{20}=\boxed{90\%}.
\]

Trên **18 alert đã được phân loại true/false**:

\[
\mathrm{PrecisionOnAdjudicated}
=\frac{15}{15+3}
=\boxed{83{,}33\%}.
\]

Tỷ lệ `15/20=75%` là **confirmed actionable share trong tất cả alerts nhận**, không phải một ước lượng precision chắc chắn cho cả 20 vì còn hai inconclusive. Nếu hai inconclusive về sau là true hoặc false, precision toàn tập khi phân loại đủ sẽ nằm giữa **15/20=75%** và **17/20=85%**. Đây là **biên logic**, không phải khoảng tin cậy thống kê.

Không dùng precision quá cao làm mục tiêu duy nhất: một hệ thống chỉ cảnh báo khi đã có thiệt hại rõ ràng có thể ít false positives nhưng **miss nhiều sự cố sớm**. Cần cân bằng false positives, missed detection, response cost và business risk.

### 28.3. Đánh giá theo sự cố thật và tabletop

Sau mỗi incident lớn, tổ chức một review ngắn:

1. Alert có đúng tên metric, source scope và severity không?
2. Có cảnh báo sớm hơn hay phát hiện trễ vì source/monitor lag?
3. On-call có tìm đúng runbook version trong một lượt không?
4. Đã xác minh source readiness trước khi kết luận data FAIL chưa?
5. Đã bảo vệ business side effects đúng lúc và đúng phạm vi chưa?
6. Có tạo duplicate notifications, false tickets hoặc route sai owner không?
7. Hướng dẫn có đề cập quyền phê duyệt và **điều gì không được làm** không?
8. Có vấn đề data correctness bị sửa bằng cách **nâng ngưỡng** thay vì xử lý gốc không?
9. Re-evaluation có pin same source/reference/policy generations không?
10. Downstream đã ACK/reconciled chưa?
11. Mọi quá trình sửa có version, rollback và audit evidence không?
12. Có thêm golden test để ngăn lỗi tương tự tái phát không?
13. Có lỗi systemic nào cần sửa data contract, kiến trúc hay quy trình ownership không?
14. Runbook/routing/alert suppression có cần policy change được phê duyệt không?

Mỗi cải tiến nên có **owner, due date, acceptance condition và measurement window**, không chỉ một câu “theo dõi thêm”.

### 28.4. Checklist thiết kế alert contract

- [ ] `alert_id,group,rule_id,metric_id` rõ ràng và version hóa.
- [ ] Có source/asset/tenant/partition/business window và logical grain.
- [ ] Numerator/denominator/eligibility được nêu trong một data contract có owner.
- [ ] Source/ref snapshot CLOSED/EXHAUSTIVE hoặc có trạng thái UNKNOWN riêng.
- [ ] Required rule evaluation coverage được đo và hiển thị.
- [ ] Có ngưỡng đúng đơn vị, comparator `>` hoặc `>=`, policy version.
- [ ] Có minimum population/sample-size/low-confidence behavior.
- [ ] Có baseline/persistence/hysteresis, exception cho critical case.
- [ ] Cảnh báo sample/drift không tự gắn lỗi cho toàn population.
- [ ] Có severity theo business impact và affected scope, không chỉ số lượng.
- [ ] Có owner/backup/escalation và support rota hoạt động.
- [ ] Có correlation key, occurrence key, notification key khác grain.
- [ ] Duplicate delivery không tạo duplicate incident hoặc double paging.
- [ ] Không gộp hai tenants/root causes khác nhau thiếu evidence.
- [ ] Runbook version và evidence links truy cập được nhưng không lộ PII.
- [ ] Cảnh báo không chạy rule/timeout/unknown không bị hiển thị healthy.
- [ ] Có consumer gating policy và đường xin approval.

### 28.5. Checklist nội dung runbook theo nhóm

- [ ] Nêu user-visible symptom và các mã nguyên nhân trong group.
- [ ] Phân biệt những ca **không cùng loại** nhưng có hình thức tương tự.
- [ ] Nêu rõ source/authority/snapshot prerequisites trước khi triage.
- [ ] Có thao tác **immediate containment** và các điều kiện không được tác động.
- [ ] Có tập SQL/query/log/trace evidence cần thu, tránh logging raw PII.
- [ ] Có decision tree phân biệt missing, invalid, inaccurate, inconsistency, duplicate, late, drift và execution failure.
- [ ] Có bước xác minh nguyên nhân với source/business owner, không gắn blame trước evidence.
- [ ] Có hướng dẫn remediation **đúng quyền** và idempotent replay.
- [ ] Không xóa raw history, không tự thay rule threshold/baseline để đóng alert.
- [ ] Có điều kiện xử lý reference unavailable/partial manifest/timeout.
- [ ] Có phương án HOLD/PROVISIONAL/QUARANTINE theo severity và consumer.
- [ ] Re-evaluation trên approved source/ref/policy versions và correct grain.
- [ ] Có metric numerator/denominator recalculation, không lấy stale cohort làm current.
- [ ] Có consumer notification và ACK/reconciliation khi report đã phát hành.
- [ ] Closure criteria rõ gồm evidence, monitoring period và residual risk.
- [ ] Có chương trình regression/tabletop cho false positives, false negatives và rare edge cases.
- [ ] Có on-call handover template và escalation backup.
- [ ] Có field để liên kết issue/recovery với improvement backlog.

### 28.6. Checklist tối thiểu của ca trực khi alert đang OPEN

- [ ] Đã ACK và đặt primary owner/backup.
- [ ] Có evidence scope và kiểm được numerator/denominator.
- [ ] Đã xác minh source/reference readiness và checker execution outcome.
- [ ] Đã kiểm khả năng ảnh hưởng consumer/safety/finance.
- [ ] Đã quyết định protective gate theo policy; chưa thao tác ngoài quyền.
- [ ] Có giả thuyết nguyên nhân tách biệt với verified root cause.
- [ ] Có kế hoạch khắc phục theo đúng hệ nguồn có thẩm quyền.
- [ ] Đã phân biệt raw attempts, logical events và findings để không nhân lỗi.
- [ ] Có correlation key, duplicate occurrences được gộp nhưng không mất audit.
- [ ] Đã ghi các action/time/decision/approval, kể cả action không được thực hiện.
- [ ] Có nguồn kiểm lại sau fix và kế hoạch đối soát downstream.
- [ ] Chưa đóng alert chỉ vì threshold biến mất hoặc đã ACK.
- [ ] Có thông báo stakeholder về điều đã biết/chưa biết và lần cập nhật tiếp theo.

### 28.7. Checklist khi đóng và cải tiến

- [ ] Source/authority snapshot đã chốt đúng window và tenant.
- [ ] Required checks đạt coverage theo policy; không có critical UNKNOWN bị giấu.
- [ ] Affected logical keys đã repaired/reconciled hoặc ngoại lệ có phê duyệt.
- [ ] Có **new evaluation generation** với per-key evidence và regression tests.
- [ ] Metric rates được tính lại trên denominator mới khi population thay đổi.
- [ ] Có monitoring stability theo thời gian quan sát đã duyệt.
- [ ] HOLD/PROVISIONAL được bỏ theo business gate, không do người thao tác tự ý.
- [ ] Corrected publication version và consumer ACK đã đối chiếu.
- [ ] Kết quả cũ/correction/incident được giữ audit và có retention/privacy policy.
- [ ] Root cause và prevention action gắn owner/due date.
- [ ] Runbook, alert definition hoặc routing change được review/version hóa.
- [ ] False-positive case được ghi bài học, không im lặng chỉnh threshold.
- [ ] Incident được chuyển RESOLVED chỉ khi đạt **evidence-based closure**.

## 29. Ghi nhớ: hướng dẫn xử lý tốt là một hợp đồng trách nhiệm

1. **Alert là tín hiệu, không phải nguyên nhân:** một ngưỡng vượt không tự chứng minh lỗi nằm ở producer hoặc dữ liệu nguồn.
2. **Nhóm cảnh báo định hướng SOP:** COMPLETENESS khác VALIDITY, ACCURACY, CONSISTENCY, UNIQUENESS, TIMELINESS, REFERENTIAL và DRIFT; SOURCE_READINESS, CHECK_EXECUTION, PUBLICATION cần hướng xử lý riêng.
3. **Phân loại trước khi sửa:** một field NULL khác một reference orphan; một event nhận trễ khác một event thiếu; một query timeout khác một bản ghi FAIL.
4. **Metric cần tử–mẫu–scope–version:** `54/8970≈0,602%` khác một số 54 không có population. `6/300=2% sample` không phải 2% toàn nguồn.
5. **Cảnh báo khi chưa đủ bằng chứng phải nêu UNKNOWN:** P10 OPEN chậm quá deadline không chứng minh 30 events thiếu FINAL.
6. **Source-close không thay thế key-set validation:** count equal vẫn có thể có duplicate bù missing.
7. **Lỗi nhóm khác nhau có thể overlap trên một event:** không cộng tất cả issue findings thành unique affected records.
8. **Severity dựa vào business risk:** 9 duplicate affected payments có thể nguy hiểm nếu tạo double side effect; PSI=0,23 cần xem downstream sensitivity chứ không tự gắn data FAIL.
9. **Mỗi runbook phải có owner, quyền hạn, triage, containment, remediation, re-evaluation và close criteria**, không chỉ đường dẫn SQL.
10. **Dedup occurrences khác incident correlation:** cùng checkpoint replay không tăng incident count; checkpoint mới có thể thêm occurrence cho một incident vẫn mở.
11. **Hysteresis và persistence giảm flapping**, nhưng critical synchronous business gate không được bỏ chỉ vì monitoring cần hai windows.
12. **ACK không phải RESOLVED:** một alert không còn xuất hiện có thể do checker không chạy, source mất hoặc threshold bị đổi.
13. **Correction/replay phải có version và idempotency:** không tự sửa raw, ghost Customer, event-time hay amount để chạy qua validation.
14. **Re-evaluation phải dùng snapshot và policy có provenance:** population mới đòi denominator mới, chưa được giữ 8.970 như full-scope sau khi P10 đóng.
15. **Consumer reconciliation quan trọng như source fix:** báo cáo được sửa nhưng không được downstream nhận/ACK vẫn có rủi ro.
16. **PostgreSQL** có thể sinh candidates, đối soát source manifests, so thresholds và ghi dedup incident ledger theo khóa.
17. **Java 17** có thể mô hình hóa routing, occurrence key và incident state; bản demo in-memory không thay thế durable DB, authorization hay operational automation.
18. **Đo hiệu quả bằng response/recovery/evidence**, không tối ưu một metric đẹp bằng cách im lặng suppression hoặc thay ngưỡng.
19. **Một runbook được kiểm thử và cải tiến** phải ghi nhận false positives/negatives, rollback, escalation và audit, không chỉ có checklist chưa từng diễn tập.
20. Mục tiêu cuối cùng của **DATA_QUALITY** không phải làm dashboard “xanh”, mà là **bảo vệ quyết định nghiệp vụ bằng dữ liệu có bằng chứng, có người chịu trách nhiệm và có đường phục hồi rõ ràng**.

**Câu hỏi cuối bài:** *“Khi một cảnh báo xuất hiện lúc hệ thống đang chịu tải, người trực có biết chính xác đây là vấn đề chất lượng dữ liệu, nguồn chưa đầy đủ hay bộ kiểm chưa chạy; cần giữ hay phát hành sản phẩm dữ liệu nào; ai có quyền sửa; và bằng chứng nào cho phép an toàn đóng sự cố không?”* Nếu câu trả lời là có đối với **từng nhóm cảnh báo**, tổ chức đã có một nền tảng vận hành và cải tiến chất lượng dữ liệu đáng tin cậy.
