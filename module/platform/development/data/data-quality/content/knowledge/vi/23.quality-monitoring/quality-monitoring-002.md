# Thu thập chỉ số, nhật ký và bằng chứng kiểm tra

> **Chương:** Giám sát chất lượng  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Thiết kế hoạt động thu thập metrics, structured logs và evidence cho các phép đánh giá độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời. Người học xác định đúng grain, mẫu số và tính sẵn sàng của nguồn; lưu kết quả PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE cùng trạng thái thiếu kết quả; theo dõi source, rule engine và downstream riêng biệt; thực hành data profiling, SQL PostgreSQL, Java 17, cảnh báo và runbook truy vết có thể kiểm toán.

## 1. Tình huống: bảng điều khiển xanh nhưng dữ liệu chưa đủ

Pipeline `orders` nhận dữ liệu từ các nguồn bán hàng và đánh giá sáu chiều chất lượng bằng các quy tắc có phiên bản. Đêm qua dashboard báo:

```text
job_status = SUCCEEDED
quality_alerts = 0
available_rule_results = 1120
```

Người vận hành có thể kết luận “không có lỗi”. Nhưng nguồn có **1.200 tài liệu kỳ vọng**, trong khi chỉ **1.160 tài liệu raw** đến kho ingest. Trong 1.160 tài liệu đó, **1.120 parse được**. Bộ kiểm sau parse được kỳ vọng có 1.120 rule instances cho một phép đo minh họa, với:

| Trạng thái kiểm | Số lượng | Ý nghĩa |
| --- | ---: | --- |
| `PASS` | 800 | Rule áp dụng và thỏa theo bằng chứng. |
| `FAIL` | 100 | Rule áp dụng và vi phạm có bằng chứng. |
| `INSUFFICIENT_DATA` | 40 | Rule áp dụng nhưng thiếu reference/nguồn để kết luận. |
| `NOT_APPLICABLE` có chứng cứ | 160 | Rule không áp dụng cho subtype đã xác minh. |
| `MISSING_RESULT` | 20 | Kỳ vọng chạy rule nhưng không có kết quả tin cậy, ví dụ timeout. |
| **Tổng** | **1.120** | Đúng mẫu số của lớp kiểm sau parse. |

Ngoài ra **40 tài liệu kỳ vọng không đến** và **40 raw documents không parse được**. Các trường hợp này nằm **ngoài** 1.120 rule instances đã chọn nhưng phải xuất hiện ở hai phép đo arrival/parse. Không nên tính “20 missing rule results” thay cho “40 missing source documents”: đây là **những lớp lỗi khác nhau**.

### 1.1. Một vài tỷ lệ cùng đúng nhưng trả lời câu hỏi khác nhau

\[
\mathrm{source\_arrival\_coverage}
=\frac{1160}{1200}\approx96{,}67\%
\]

\[
\mathrm{parse\_success\_among\_arrived}
=\frac{1120}{1160}\approx96{,}55\%
\]

\[
\mathrm{rule\_decision\_coverage}
=\frac{800+100}{1120-160}
=\frac{900}{960}=93{,}75\%
\]

\[
\mathrm{pass\_share\_among\_decided}
=\frac{800}{800+100}\approx88{,}89\%
\]

**Không tỷ lệ nào ở trên cho phép khẳng định “88,89% trong 1.200 tài liệu kỳ vọng là đúng toàn diện”.** Chúng khác mẫu số, khác grain và chỉ đo một lớp trong nhiều chiều chất lượng. Đối với công bố score tổng hợp, phải định nghĩa riêng weights/coverage, chính sách U/N/A và expected population.

### 1.2. Ba câu hỏi phải trả lời bằng ba loại tín hiệu

| Câu hỏi vận hành | Tín hiệu chính | Ví dụ |
| --- | --- | --- |
| **Bao nhiêu, nhanh/chậm thế nào, theo xu hướng nào?** | Chỉ số (*metrics*). | `source_arrival_coverage=96.67%` trong window W. |
| **Chuyện gì đã xảy ra trong một lần chạy/record?** | Nhật ký cấu trúc (*structured logs/events*). | Worker retry attempt 3 do reference timeout. |
| **Căn cứ nào chứng minh quyết định PASS/FAIL/U/N/A?** | Bằng chứng (*evidence*) và lineage. | Manifest S12, rule v4, hash payload, reference snapshot R9. |

Metric trả lời mức độ/diễn biến; log trả lời tiến trình và chẩn đoán; evidence trả lời **tại sao kết luận được tin**. Một log `"DQ PASS"` không tự thay thế chứng cứ: cần chỉ ra đã kiểm **đầu vào gì, theo quy tắc nào, trên dữ liệu tham chiếu phiên bản nào và tại thời điểm nào**.

### 1.3. Mục tiêu của bài học

Sau khi thực hành, người học có thể:

1. Xác định đơn vị đo, expected population, window, snapshot, source và denominator trước khi tính KPI.
2. Phân biệt kết quả DQ với tình trạng thực thi/thu thập, không làm mất U/N/A/M.
3. Định nghĩa metric contract có numerator/denominator, rule version, business time và freshness.
4. Thiết kế logs có `run_id/attempt_id/correlation_id` nhưng không rò rỉ PII.
5. Lưu evidence có nguồn gốc, hash, version, quyền truy cập, retention và đường tái lập.
6. Dựng SQL đối soát expected-vs-observed và thu thập chỉ số có thể kiểm toán.
7. Viết Java 17 cho bộ gom kết quả có kiểm trùng, sinh metric/log nhất quán.
8. Thiết lập cảnh báo có mẫu số, SLA và runbook tìm nguyên nhân, kiểm hậu quả ở downstream.

## 2. Định nghĩa rành mạch metrics, logs, traces, kết quả và evidence

### 2.1. Chỉ số định lượng (*metric*)

Metric thường biểu diễn giá trị đo theo **thời gian và tập nhãn thấp cardinality**: số document nhận, tỷ lệ parse FAIL, số rule FAIL, reference readiness, p95 latency, tuổi pending backlog.

Một điểm metric đáng tin cần mang ít nhất:

```yaml
metric_id: "dq.rule_decision_coverage"
metric_version: "v1"
window_start: "2026-12-10T09:00:00+07:00"
window_end_exclusive: "2026-12-10T10:00:00+07:00"
window_timezone: "Asia/Ho_Chi_Minh"
tenant_scope: "T1"
source_system: "SALES_A"
rule_id: "CUSTOMER_REFERENCE_EXISTS"
rule_version: "v4"
numerator: 900
denominator: 960
value: 0.9375
aggregation_grain: "expected_applicable_rule_instance"
input_snapshot_id: "orders-snapshot-S12"
reference_snapshot_id: "customer-ref-R9"
evaluation_cutoff: "2026-12-10T10:15:00+07:00"
collection_state: "COMPLETE_AS_OF_CUTOFF"
```

Đây là **schema minh họa**, không phải định dạng bắt buộc của mọi hệ thống metrics. Không thể tự biến mẫu số thành “mọi documents” vì `aggregation_grain` ở đây là **rule instances áp dụng**.

### 2.2. Nhật ký có cấu trúc (*structured log*)

Log diễn tả **sự kiện vận hành và quyết định cụ thể**:

```json
{
  "timestamp": "2026-12-10T10:15:02Z",
  "severity": "WARN",
  "service": "DATA_QUALITY",
  "event_name": "RULE_ATTEMPT_FINISHED",
  "run_id": "RUN-20261210-09",
  "attempt_id": "A-003",
  "rule_id": "CUSTOMER_REFERENCE_EXISTS",
  "source_system": "SALES_A",
  "tenant_bucket": "tenant-tier-1",
  "execution_status": "TIMEOUT",
  "result_state": "MISSING_RESULT",
  "reason_code": "REFERENCE_LOOKUP_TIMEOUT",
  "duration_ms": 30000,
  "trace_id": "trace-example-001",
  "evidence_ref": "restricted-attempt-evidence-A003"
}
```

Log chứa `attempt_id` giúp truy ra lần chạy và `trace_id` liên kết những bước, nhưng **không** nên đưa `event_id`, `customer_id`, payload, tax ID, số tài khoản hoặc secrets vào labels của metrics. Với logs, những ID cá biệt chỉ nên có nếu cần và được bảo vệ bằng quyền truy cập/retention phù hợp.

### 2.3. Trace phân tán và correlation

Một trace có thể nối:

```text
ingest receipt
  -> decode/parse
  -> validate contract
  -> execute quality rules
  -> reference lookup
  -> persist decision
  -> publish outbox
  -> consumer apply/reconcile
```

`trace_id` liên kết thời gian, nơi bị nghẽn và các spans; nhưng **trace không mặc nhiên chứa full evidence**, nhiều hệ có sampling. Nếu trace đã hết retention, audit quyết định vẫn phải tồn tại qua ledger/evidence manifest theo chính sách.

### 2.4. Kết quả phép kiểm là bản ghi nghiệp vụ của hệ DQ

Một `RuleEvaluationResult` thường gồm:

```text
evaluation_key =
  (run_id, tenant_id, source_system, logical_event_id,
   rule_id, rule_version, decision_version)

outcome = PASS | FAIL | INSUFFICIENT_DATA | NOT_APPLICABLE
reason_code
applicability_evidence
input_snapshot_id / payload_hash
reference_snapshot_id / checkpoint
evaluated_at
evidence_ref
```

Đó là **bản ghi quyết định có thể audit**, không chỉ là event log; cần khóa, version và transaction phù hợp. PASS/FAIL thuộc bản đánh giá dữ liệu. Một `SUCCEEDED` của job thuộc **execution**, không tự đồng nghĩa PASS.

### 2.5. Bằng chứng kiểm tra (*evidence*)

Evidence có thể là:

- Source manifest chứa expected keys/counts/checkpoints đã được owner xác minh.
- Hash/locator của raw payload hoặc immutable source snapshot được phép truy cập.
- Bản SQL/contract/rule version và parameters đã chạy.
- Reference snapshot/effective-time range có chứng thực.
- Tập keys bị lỗi, row-level predicate evidence, kết quả đối soát.
- Producer/consumer checkpoints, acceptance receipt, log incident và approval.

Một evidence record phải cho người khác **truy ngược quy tắc, đầu vào và kết luận**, không chỉ chứa câu mô tả `"record invalid"`.

### 2.6. Chỉ một loại tín hiệu không thể thay cả ba

| Thiếu loại nào? | Hậu quả |
| --- | --- |
| Thiếu metrics | Không nhận ra tỷ lệ U tăng, nguồn bị trễ, xu hướng lỗi. |
| Thiếu logs/traces | Khó xác định lần chạy, retry hay nơi timeout. |
| Thiếu evidence/lineage | Không xác minh được FAIL là lỗi thật hay báo sai; khó audit/reprocess. |
| Thiếu expected manifests | Các source keys hoàn toàn không đến sẽ vô hình trong mọi KPI tính từ observed data. |
| Thiếu quyết định có version | Retry/correction tạo nhiều bản PASS/FAIL nhưng không biết bản nào authoritative. |

## 3. Grain, mẫu số, thời điểm và phiên bản: hợp đồng đầu tiên của giám sát

### 3.1. Grain không giống nhau

| Đơn vị | Khóa/góc nhìn | Ví dụ phép đếm |
| --- | --- | --- |
| **Source window** | `tenant,source,window_id` | Có đủ partitions theo lịch không? |
| **Partition** | `source,partition_id,source_checkpoint` | Một shard bị kẹt không? |
| **Raw delivery** | `delivery_id` | Broker đã phát bao nhiêu message? |
| **Logical event** | `tenant,source,event_id,source_revision` | Có bao nhiêu giao dịch nghiệp vụ? |
| **Rule instance** | `logical_event_id,rule_id,rule_version` | Bao nhiêu phép kiểm được kỳ vọng? |
| **Rule attempt** | `rule_instance,attempt_id` | Có mấy lần retry/timeout? |
| **Decision version** | `rule_instance,decision_version` | Có revision PASS→FAIL sau correction? |
| **Consumer receipt** | `consumer_id,decision_version` | Đã áp đúng output nào? |
| **Evidence artifact** | `evidence_ref,version` | Chứng cứ nào giữ được? |

**Một record có thể có nhiều attempts và decision versions**. Không đếm attempts như số documents; không cộng mọi decision revisions vào tỷ lệ lỗi current-state. Cần phân biệt `delivery_count` với `distinct_logical_event_count`; một nguồn gửi trùng hai delivery IDs có thể vẫn chỉ là **một event** hợp lệ.

### 3.2. Mẫu số phải đến từ nguồn độc lập khi đo completeness

Giả sử `SALES_B` đáng lẽ gửi 10.000 events mỗi ngày nhưng không gửi gì. Một dashboard chỉ nhóm trên records đã nhận không có dòng `SALES_B`; hiển thị “không có lỗi” không có giá trị.

Khi có thể, dùng:

1. **Source manifest**: expected partitions/keys/counts được producer chốt.
2. **Sequence/offset ledger**: phạm vi sequence/CDC positions mà nguồn cam kết.
3. **Lịch nghiệp vụ đã phê duyệt**: các nguồn, ngày/giờ buộc phải có dữ liệu.
4. **Independent control totals**: snapshot counts, tổng số giao dịch hoặc tài liệu từ nguồn có thẩm quyền.

Không tạo `expected_count=COUNT(observed)` rồi báo arrival coverage 100%. Một manifest chưa chốt có thể chứa expected sơ bộ: kết luận completeness lúc đó nên là U/PROVISIONAL, không tự FAIL hay PASS cuối.

### 3.3. Event time, processing time và evaluation time

| Thời điểm | Ý nghĩa | Dùng vào đâu |
| --- | --- | --- |
| `event_at` | Giao dịch thực sự xảy ra theo hợp đồng nguồn. | Window business, as-of reference, timeliness rule. |
| `ingested_at` | Raw message đến ingest. | Arrival latency và pipeline monitoring. |
| `processed_at` | Worker xử lý message. | Tìm queue lag, throughput. |
| `evaluated_at` | Rule tạo quyết định. | Audit lần kiểm, rule freshness. |
| `published_at` | Decision/curated generation công bố. | Publish SLA và downstream sync. |
| `consumer_applied_at` | Đích đã áp revision. | End-to-end delivery SLA. |
| `manifest_sealed_at` | Producer chứng minh expected scope đã hoàn chỉnh. | Quyết định khi nào có thể kết luận missing. |

Không thay `event_at` bằng `ingested_at` để “có ngày hợp lệ”. Một event 09:00 đến 10:00 phải thuộc business cohort 09:00 nếu contract yêu cầu event time; quan sát ingest latency vẫn thuộc 10:00. Cần **hai trục thời gian** thay vì trộn.

### 3.4. Window và chốt dữ liệu

Ví dụ window `[09:00,10:00)` theo múi giờ `Asia/Ho_Chi_Minh`:

```text
window_start = 09:00 inclusive
window_end   = 10:00 exclusive
source_watermark = 09:58
reference_watermark = 09:40
manifest_sealed = false
```

Không thể công bố completeness cuối cùng của cả window khi nguồn còn chưa xác minh hoàn chỉnh. Sự kiện đến muộn hoặc reference CDC sửa hồi tố có thể tạo **metric revision**; nên phân biệt `provisional` và `final_as_of_cutoff`, luôn lưu `metric_version/measurement_run_id`.

### 3.5. N/A không được dùng để giấu khoảng thiếu

Một rule kiểm số theo dõi vận chuyển không áp dụng cho đơn nhận tại cửa hàng **nếu delivery mode=PICKUP đã được xác minh**. Đó là N/A. Nếu delivery mode không có do source thiếu trường hoặc parser crash, không được gán N/A; cần U, validity/completeness FAIL ở rule liên quan hoặc MISSING_RESULT nếu rule chưa chạy.

### 3.6. Version mọi thứ có thể làm thay kết luận

Một metric có thể đổi dù dữ liệu source không đổi, vì:

- Rule version đổi điều kiện bắt buộc.
- Data schema/parser chuẩn hóa khác.
- Reference snapshot sửa hồi tố.
- Ngưỡng/tolerance hoặc business calendar thay đổi.
- Cohort/denominator policy thay đổi.
- Late events đến sau cutoff.

Do đó lưu `rule_id + rule_version`, `metric_definition_version`, `source_snapshot_id`, `reference_snapshot_id`, `calculated_as_of` và **revision number**. Không ghi đè giá trị hôm qua bằng định nghĩa khác rồi so biểu đồ như một chuỗi đồng nhất.

## 4. Kết quả DQ và trạng thái thu thập là hai trục độc lập

### 4.1. Bốn trạng thái của một phép kiểm đã chạy

| DQ outcome | Định nghĩa ngắn | Bằng chứng bắt buộc |
| --- | --- | --- |
| `PASS` | Rule áp dụng và thỏa. | Rule/snapshot/scope tin cậy, giá trị đo đạt tiêu chí. |
| `FAIL` | Rule áp dụng và vi phạm có chứng cứ. | Điều kiện áp dụng, source readiness và failure predicate. |
| `INSUFFICIENT_DATA` | Rule không đủ input/reference/evidence để quyết định. | Lý do thiếu, required evidence, owner/recheck trigger. |
| `NOT_APPLICABLE` | Rule chắc chắn không áp dụng trong scope. | Applicability proof: type/version/business condition. |

Ví dụ `LEFT JOIN reference` trả `NULL` khi reference CDC còn trễ → U, **không** tự FAIL “khách không tồn tại”. Một trường `country` không xác định → rule tax-ID theo VN/BUSINESS có thể U; không tự N/A.

### 4.2. Trạng thái thực thi

```text
execution_status =
  NOT_STARTED | RUNNING | SUCCEEDED | FAILED | TIMEOUT | CANCELLED
collection_status =
  EXPECTED | RECEIVED | MISSING_RESULT | STALE_RESULT
quality_outcome =
  PASS | FAIL | INSUFFICIENT_DATA | NOT_APPLICABLE
```

Nếu worker timeout, **không có quality outcome đáng tin**. Nếu worker chạy thành công và trả `INSUFFICIENT_DATA` vì reference chưa đến, outcome U là một quyết định **hợp lệ của evaluator**. Nếu worker trả PASS nhưng evidence hash khác input snapshot, collector nên đánh **không đủ tin cậy/MISSING_RESULT** cho lần đo, thay vì công bố PASS.

### 4.3. Bảng trường hợp dễ nhầm

| Hiện tượng | DQ outcome | Trạng thái vận hành |
| --- | --- | --- |
| SALE có customer ID usable, reference/contract đủ. | PASS required-field. | Execution SUCCEEDED. |
| SALE có customer ID blank, contract rõ. | FAIL required-field. | Execution SUCCEEDED. |
| Không biết `event_type`, rule conditional. | U cho rule phụ thuộc, rule type có thể FAIL. | Execution SUCCEEDED. |
| REFUND được loại khỏi rule SALE đã được chứng minh. | N/A. | Execution SUCCEEDED. |
| Reference mới tới 09:55, event 10:00. | U referential existence. | Execution SUCCEEDED. |
| SQL rule crash trước khi ghi decision. | Không có outcome được tin. | FAILED/MISSING_RESULT. |
| Kết quả từ source snapshot S10 nhưng expected S11. | Kết quả cũ không đủ dùng cho run mới. | STALE_RESULT/RE-EVALUATE. |
| Source manifest kỳ vọng event E9 nhưng raw chưa đến. | Chưa thể chạy các rule event-level. | MISSING_SOURCE, sau deadline có thể FAIL source completeness. |

**Tránh một enum gộp tất cả**. “Quality outcome” và “job execution” là hai câu hỏi khác nhau, cần tách trong schema, metric và runbook.

### 4.4. Một phép kiểm bắt buộc chưa chạy không được biến mất

Nếu hệ chỉ ghi results thực sự trả về, một rule worker chết sẽ không có dòng và dashboard `COUNT(FAIL)=0`. Cần tạo **expected rule instances độc lập** từ rule catalog + expected entities/partitions, rồi LEFT JOIN results:

```text
expected = 100
PASS = 75
FAIL = 10
U = 5
verified_NA = 5
MISSING_RESULT = 5

100 = 75 + 10 + 5 + 5 + 5
```

Phân hoạch đúng **không chứng minh** từng quyết định đúng, nhưng nó đảm bảo không có trạng thái mất khỏi mẫu số. Kiểm thêm version, source completeness và evidence.

### 4.5. Chính sách trên mẫu số 0

Nếu không có rule instance nào được kỳ vọng trong window do ngày nghỉ hợp lệ có manifest:

- `expected=0` được xác minh.
- Một số KPI theo rule có thể `NOT_APPLICABLE`/**not defined**; tùy contract không cần gán 100%.
- Kiểm source schedule vẫn PASS nếu chứng cứ ngày nghỉ và expected zero tin dùng.

Nếu expected chưa biết và observed zero, đó là **monitoring/configuration blind spot**, không phải zero errors. Dashboard nên hiển thị `NO_EXPECTED_SCOPE` hoặc `INSUFFICIENT_DATA` với owner.

## 5. Xây metric contract có thể đối soát

### 5.1. Các trường tối thiểu

| Trường | Tại sao cần |
| --- | --- |
| `metric_id`, `definition_version` | Ý nghĩa toán học và thay đổi schema. |
| `source/tenant/cohort` | Tránh gộp hai quần thể khác biệt. |
| `window_start/end`, timezone, `as_of_cutoff` | Thời gian và mốc chốt. |
| `grain` | Logical event, rule instance, partition, consumer receipt? |
| `numerator`, `denominator` | Có thể tính lại; không chỉ lưu 97,3%. |
| `unit`, `value_format` | Count, ratio, milliseconds, bytes, VND. |
| `source_snapshot/manifest_id` | Chứng minh quần thể được đo. |
| `rule/reference/version` | Biết policy nào đã đánh giá. |
| `readiness_state`, `coverage_state` | Tỷ lệ là provisional hay complete. |
| `evidence_ref`, `calculated_at` | Reproduce và audit. |
| `revision/previous_revision` | Xử lý late data, backfill và sửa sai. |
| `owner`, `threshold/SLO_version` | Cảnh báo có người chịu trách nhiệm. |

### 5.2. Tách raw counters và computed ratios

Ưu tiên lưu **counts đủ chi tiết** và cả định nghĩa ratio. Ví dụ:

```text
dq_expected_rule_instances_total = 960
dq_rule_pass_total = 800
dq_rule_fail_total = 100
dq_rule_insufficient_total = 40
dq_rule_missing_result_total = 20

decision_coverage = (800+100)/960 = 93.75%
```

Đừng lưu mỗi ratio 0.9375; khi cần gộp hai tenants, phải biết denominators. Cũng đừng đo lại từ `COUNT(*)` trên ledger chứa **cả retry và revisions**; cần đúng current authoritative result per rule instance.

### 5.3. Không bình quân các tỷ lệ nếu denominator khác

Tenant A có 9 PASS trên 10 decided; tenant B có 100 PASS trên 200 decided:

```text
A pass rate = 9/10 = 90%
B pass rate = 100/200 = 50%
simple mean = 70%          <-- không phải tỷ lệ toàn hệ thống
weighted aggregate = 109/210 ≈ 51.90%
```

Đây là một nguồn gây hiểu lầm gần với **mix shift/Simpson's paradox**. Muốn so theo thời gian, giữ segmentation theo tenant/source/type và version, công khai thay đổi cơ cấu mẫu; sự cải thiện tỷ lệ tổng có thể do chuyển sang nhóm ít rủi ro chứ không phải rule sửa được vấn đề.

### 5.4. Quy tắc dành cho metrics độ trễ

Độ trễ là một **phân phối**, không chỉ average:

- `event_to_ingest_ms`: `ingested_at − event_at`.
- `ingest_to_evaluate_ms`: `evaluated_at − ingested_at`.
- `evaluate_to_publish_ms`: `published_at − evaluated_at`.
- `publish_to_consumer_ms`: `consumer_applied_at − published_at`.

Theo dõi p50/p95/p99 cùng **sample count**, nhóm source/tenant và điều kiện late events. Không cộng p95 của hai partitions rồi gọi đó là p95 toàn bộ. Nếu không có samples vì pipeline dừng, metric latency **mất dữ liệu**; không báo `0 ms` như thể rất nhanh.

### 5.5. Histogram và outlier

Một vài timeout rất dài có thể bị average che; histogram đo bucket counts giúp xem tail latency và tỷ lệ vượt SLA. Với accuracy về tiền, `difference_amount` cần đơn vị và cohort; không histogram raw customer IDs hay payload hashes thành metric labels. Log và evidence giữ chi tiết; metric chỉ giữ phân phối nhóm được phép.

## 6. Danh mục chỉ số theo sáu chiều chất lượng

### 6.1. Tính đầy đủ (*completeness*)

Tối thiểu cần đo **hai mức**:

1. **Source arrival completeness**: expected logical records/partitions đã đến kho raw, sử dụng manifest độc lập.
2. **Field/relationship completeness**: expected applicable rule instances có giá trị required usable hoặc expected child links đã xuất hiện.

\[
\mathrm{arrival\_coverage}
=\frac{|\text{expected keys đã nhận}|}{|\text{expected keys từ manifest}|}
\]

\[
\mathrm{required\_field\_pass\_share}
=\frac{P_{\text{required}}}
{P_{\text{required}}+F_{\text{required}}+U_{\text{required}}+M_{\text{required}}}
\]

Đây là định nghĩa **coverage trọn mẫu số áp dụng**, không phải pass share chỉ trên những record đã quyết định được. N/A đã có proof được loại khỏi tập áp dụng; nếu applicability còn chưa biết, không âm thầm loại khỏi mẫu số hoặc gán N/A. Có thể cần metric **applicability unknown** riêng.

**Ví dụ:** 1.000 expected files, 950 received; trong 950 nhận, 900 parse được; 850 applicable field checks có P=700, F=100, U=30, M=20. `arrival_coverage=95%`, `required_field_pass_share=700/850≈82,35%`. Hai tỷ lệ khác scope, không nhân/chia tự động để tạo “total data quality” nếu chưa định nghĩa model tổng hợp.

### 6.2. Tính hợp lệ (*validity*)

Các nhóm chỉ số:

- `schema_parse_success_count` / expected raw receipts.
- `domain_code_violation_count` / expected applicable code checks.
- `range_violation_count` / numeric value checks có đủ input.
- `conditional_rule_coverage` theo `document_type, schema_version`.
- `unsupported_schema_rate` và số event có version chưa nhận diện.

**Không** coi parse thành công là validity nghiệp vụ: `amount="100"` đọc được thành string nhưng contract có thể yêu cầu JSON number; `country="XX"` có đúng pattern hai ký tự nhưng không được catalog chấp nhận. Metric phải nêu rule/version và loại lỗi; không trộn wrong type với missing path.

### 6.3. Tính chính xác (*accuracy*)

Accuracy muốn báo `PASS/FAIL` đáng tin cần **nguồn đối chứng**:

```text
truth_match_count
truth_mismatch_count
truth_unavailable_count
truth_reviewed_count
reference_source_version
evidence_confidence / sample_design
```

Nếu một pipeline so curated amount với raw amount mà cả hai cùng sai do lỗi nguồn, “MATCH” chỉ chứng minh consistency giữa hai bản, không chứng minh chính xác thực tế. Khi truth review lấy **mẫu có chủ đích** để tìm lỗi, báo kết quả theo mẫu và sampling methodology, không suy tỷ lệ sai của toàn population mà không có thiết kế chọn mẫu/trọng số.

### 6.4. Tính nhất quán (*consistency*)

Theo dõi:

- `reconciliation_matched_keys` và `reconciliation_missing_or_extra_keys`.
- `aggregate_amount_difference` cùng currency/rounding policy.
- `cross_system_contract_mismatch` theo nguồn.
- `reference_version_mismatch` và số event được join nhầm snapshot.
- `consumer_revision_lag` giữa authoritative decision và các hệ nhận.

Đối soát phải có **hai chiều**: expected keys không có trong curated **và** curated keys không có trong expected. `expected_count = actual_count` không chứng minh hai tập khóa bằng nhau. Chênh lệch tổng amount=0 cũng có thể do hai sai số dương/âm triệt tiêu; cần row-level reconciliation.

### 6.5. Tính duy nhất (*uniqueness*)

Phân biệt:

| Grain | Chỉ số phù hợp | Không được suy |
| --- | --- | --- |
| Raw delivery | Retry count, same event ID/payload hash repeated. | Không kết luận mọi retry là duplicate business event. |
| Logical event | Distinct event keys theo tenant/source/version. | Không bỏ các events hợp lệ cùng order ID. |
| Current projection | `current_key_duplicate_count`, khóa authoritative. | Không áp UNIQUE chung lên append-only history. |
| Entity matching | Candidate duplicate pairs, false merge/split incidents. | Không gộp hai người vì tên giống. |

Nếu broker gửi một event ba lần, `raw_delivery_count=3`, `logical_event_count=1` có thể hoàn toàn đúng. Bất biến ở current projection là một authoritative state mỗi key; event history nhiều revisions vẫn hợp lệ. Metric cần nêu scope và cách xử lý CDC/tombstones.

### 6.6. Tính kịp thời (*timeliness*)

Theo dõi riêng:

1. `source_event_arrival_lag`.
2. `source_watermark_lag` theo partition.
3. `reference_readiness_lag` (tham chiếu cần cho rule).
4. `rule_evaluation_lag` và `pending_age`.
5. `quality_decision_publish_lag`.
6. `consumer_applied_lag` và `sla_breach_count`.

Khi một partition không đến, các phép đo latency **trên observed events** có thể nhìn rất đẹp; vẫn cần `expected_partition_presence` và `last_successful_check_at`. Một sự cố SLA quá hạn **không biến mất khỏi lịch sử** chỉ vì backfill hôm sau đã làm dữ liệu hiện tại đầy đủ.

### 6.7. Chỉ số đa chiều và không trộn ý nghĩa

Một score chung có thể cân P/F theo severity/weights, nhưng phải:

- Nêu rõ aggregation level (record, rule instance, partition hay dataset).
- Công bố U/M/N/A và **measurement coverage** kèm score.
- Xác minh từng thành phần đã đo trên expected population.
- Version hóa trọng số, threshold và mẫu số.
- Không so score giữa periods có rule set/cohort khác nếu chưa restate/harmonize.

Một tỷ lệ FAIL tăng sau khi cải thiện measurement coverage có thể là **hệ thống nhìn thấy lỗi trước đây bị bỏ sót**, chứ không nhất thiết chất lượng thật xấu đi. Theo dõi cả chất lượng dữ liệu và chất lượng phép đo.

## 7. Độ bao phủ, tình trạng nguồn và tiến độ pipeline

### 7.1. Cần manifest theo source window

Một nguồn có thể cung cấp:

```yaml
source_manifest_id: "SALES_A-20261210-W09"
source_system: "SALES_A"
tenant_id: "T1"
window_id: "2026-12-10T09:00+07/10:00+07"
expected_event_count: 1000
expected_partitions: ["p00", "p01", "p02", "p03"]
expected_key_range_ref: "restricted-expected-keys-S12"
source_checkpoint: "topic-08-offset-141250"
source_watermark: "2026-12-10T10:00:00+07:00"
sealed: true
sealed_at: "2026-12-10T10:20:00+07:00"
producer_signature_ref: "manifest-signature-S12"
```

Những trường này là **metadata được producer chứng minh**. `sealed=true` không thể do consumer tự đặt khi thấy `MAX(event_at)` đã vượt cuối window. Một source có 1.000 expected records trên 4 partitions nhưng chỉ đến p00,p01,p03 sẽ có một **source gap**, dù p03 chứa record mới hơn cả window.

### 7.2. Coverage theo partition và cohort

Đôi khi một window có đủ **tổng count** nhưng lệch phân bổ:

```text
expected by partition: [250, 250, 250, 250]
received by partition: [300, 250, 200, 250]
total expected = 1000
total observed = 1000
```

Tổng bằng nhau nhưng p00 có 50 unexpected deliveries hoặc p02 thiếu 50. Nếu source được phép skew count, cần **expected key/sequence proof** chứ không chỉ các count cố định; điều quan trọng là kiểm đúng contract, không giả định partitions phải cân bằng trong mọi hệ thống.

### 7.3. Watermark là tín hiệu tiến độ, không phải chân lý tuyệt đối

`event_time_watermark` có ý nghĩa theo ngữ nghĩa connector/stream engine và chính sách late events. Nó không tự chứng minh:

- Mọi expected source key đã đến.
- Tham chiếu customer registry đã chốt.
- Downstream consumer đã apply decision revisions.
- Không có correction hồi tố về sau.

Với phép đo tham chiếu, cần **reference coverage/readiness** độc lập. Khi source watermark tới 10:00 nhưng reference chỉ verified qua 09:40, `CUSTOMER_REFERENCE_EXISTS` đối với event 09:55 có thể là U. Nếu source SLA quá hạn và đã chốt, **timeliness rule** có thể FAIL dù **referential rule** vẫn U.

### 7.4. Phân biệt backlog với lỗi dữ liệu

| Trường hợp | Tín hiệu cần thu | Hành động |
| --- | --- | --- |
| Source chưa gửi partition | Manifest expected, source/CDC gap, due time. | Source completeness/ingestion owner. |
| Raw đã có nhưng parse FAIL | Parse error code, raw evidence hash, schema. | Producer/serializer/contract owner. |
| Parser OK, rule worker timeout | Expected rule instance, attempt logs, MISSING_RESULT. | Retry worker/infra, chưa kết luận DQ. |
| Rule chạy, reference chưa ready | U với required_ref_time và checkpoint. | Giám sát reference readiness/pending, không gán FAIL. |
| Rule FAIL có chứng cứ | Evidence/ref, severity, violated predicate. | Quarantine hoặc remediation theo risk policy. |
| Decision đã publish, consumer chưa áp | Outbox ack, consumer version/checkpoint. | Reconcile/replay downstream. |
| New ref correction làm PASS→FAIL | Reference snapshot diff, decision ledger revisions. | Re-evaluate affected events, cập nhật aggregates. |

### 7.5. Độ mới (*freshness*) của chính hệ thống quan sát

Một dashboard hiển thị `quality_fail_count=0` nhưng đã **6 giờ không nhận điểm metric mới**. Giá trị 0 cũ không chứng minh hiện tại không có FAIL. Cần theo dõi:

```text
last_metric_emitted_at
last_metric_ingested_at
last_successful_evaluation_at
last_manifest_seen_at
metric_pipeline_lag
expected_metric_heartbeat
collection_gap_count
```

Không dựa duy nhất vào heartbeat do chính worker có nguy cơ chết phát. Giám sát độc lập từ scheduler/expected schedule, metric ingestion và source ledger để phát hiện **monitoring blind spots**.

### 7.6. Chưa đủ dữ liệu phải có đường hồi phục

Một U đáng tin nên ghi `reason_code` cụ thể và:

- `required_reference_snapshot` hoặc `required_event_time`.
- `observed_reference_coverage` / watermark.
- `retry_trigger` và `next_check_after`.
- `owner` và `business_deadline`.
- `pending_attempt_count`/age.
- Khả năng `HOLD/PUBLISH_PROVISIONAL/ESCALATE` theo risk policy.

U không phải “để đó mãi”. Theo dõi chuyển trạng thái U→P/F sau khi đủ bằng chứng; không tự xóa U khỏi denominator khi quá hạn.

## 8. Thiết kế structured logs cho rule engine

### 8.1. Tên sự kiện và bộ trường log chuẩn

Để có thể query theo tiến trình, nên dùng các `event_name` ổn định:

```text
SOURCE_MANIFEST_SEALED
SOURCE_GAP_DETECTED
RAW_RECEIPT_RECORDED
DOCUMENT_PARSE_FAILED
RULE_EVALUATION_STARTED
RULE_EVALUATION_FINISHED
RULE_EVALUATION_TIMED_OUT
EVIDENCE_SEALED
QUALITY_DECISION_PERSISTED
QUALITY_DECISION_SUPERSEDED
QUALITY_OUTBOX_DISPATCHED
CONSUMER_DECISION_APPLIED
METRIC_WINDOW_FINALIZED
DQ_ALERT_OPENED
DQ_ALERT_RESOLVED
```

Mỗi log cần `schema_version, event_name, timestamp, severity, service, run_id, attempt_id, trace_id, rule/source/scope, duration, reason_code, result or error_class` **nếu áp dụng**. Không lấp đầy mọi field bằng `null` rồi gọi logs “chuẩn”.

### 8.2. Ví dụ log một phép kiểm U có chứng cứ

```json
{
  "timestamp": "2026-12-10T03:16:14Z",
  "schema_version": "dq-log-v2",
  "level": "INFO",
  "service": "DATA_QUALITY",
  "event_name": "RULE_EVALUATION_FINISHED",
  "run_id": "RUN-W09",
  "attempt_id": "ATT-081",
  "trace_id": "trace-7f1",
  "rule_id": "CUSTOMER_REFERENCE_EXISTS",
  "rule_version": "v4",
  "event_key_ref": "restricted-event-key-A17",
  "input_snapshot_id": "orders-S12",
  "reference_snapshot_id": "customer-R9",
  "quality_outcome": "INSUFFICIENT_DATA",
  "reason_code": "REFERENCE_WATERMARK_BEHIND_EVENT",
  "required_event_time": "2026-12-10T09:55:00+07:00",
  "reference_complete_through": "2026-12-10T09:40:00+07:00",
  "execution_status": "SUCCEEDED",
  "evaluation_duration_ms": 12,
  "evidence_ref": "evidence-ATT-081"
}
```

Log cho biết **rule đã chạy thành công** nhưng **thiếu tham chiếu**, không được tạo alert “data FAIL” chỉ vì U. Cảnh báo thích hợp là `reference_ready_lag` hoặc `pending_age` nếu vượt ngưỡng/SLA.

### 8.3. Ví dụ log lỗi thực thi hoàn toàn khác

```json
{
  "timestamp": "2026-12-10T03:17:00Z",
  "schema_version": "dq-log-v2",
  "level": "ERROR",
  "service": "DATA_QUALITY",
  "event_name": "RULE_EVALUATION_TIMED_OUT",
  "run_id": "RUN-W09",
  "attempt_id": "ATT-082",
  "rule_id": "CUSTOMER_REFERENCE_EXISTS",
  "execution_status": "TIMEOUT",
  "collection_status": "MISSING_RESULT",
  "error_class": "REFERENCE_SERVICE_TIMEOUT",
  "retryable": true,
  "attempt_number": 2,
  "duration_ms": 30000,
  "trace_id": "trace-7f2"
}
```

**Không ghi `quality_outcome=FAIL`** vì không có phép kiểm kết luận. Nếu một request timeout **sau khi DB commit decision** nhưng trước ACK, phải đọc ledger theo idempotency key trước khi replay; log lỗi client không chứng minh transaction thực sự rollback.

### 8.4. Log levels và signal-to-noise

| Mức | Nên dùng | Tránh |
| --- | --- | --- |
| DEBUG | Chi tiết selectivity, rule steps khi được bật có kiểm soát. | Raw PII/payload mặc định ở production. |
| INFO | Start/finish run, commit decision, manifest sealed. | Một log cho từng field của mọi record nếu không cần. |
| WARN | Reference chậm, U tồn lâu, missing keys đang điều tra. | Biến mọi N/A hợp lệ thành warning. |
| ERROR | Worker crash, persistence failure, evidence hash mismatch. | Coi mọi record DQ FAIL là lỗi hệ thống ERROR cần pager. |

FAIL DQ ở record-level thường là **sự kiện đánh giá dữ liệu**; severity của alert/pager phụ thuộc quy mô, business impact và SLO, không phải luôn mức ERROR.

### 8.5. Tính tương quan giữa attempts và decisions

`attempt_id` tăng khi retry; `evaluation_key` giữ nguyên cho cùng logical event/rule/source version; `decision_version` tăng khi có kết luận authoritative mới. Một request có thể được thực thi nhiều lần:

```text
ATT-1: TIMEOUT, no trusted result
ATT-2: SUCCEEDED -> INSUFFICIENT_DATA
ATT-3: SUCCEEDED -> PASS after reference ready
```

Metric `attempt_timeout_count=1`, quality current PASS, decision history có U→PASS, còn expected event count **1**. Không đếm các attempts là ba documents.

### 8.6. Sampling logs nhưng không làm mất sự thật

Có thể sample **DEBUG/INFO** logs để kiểm chi phí, nhưng không nên dùng sampled logs làm **nguồn duy nhất** của expected/FAIL/decision counts. Kết quả có thẩm quyền phải được ghi vào ledger hoặc store có accounting, còn metrics aggregate từ đó hoặc từ transactional counters có bảo đảm. Các sự kiện quan trọng (audit, security, publish, final decision revision) cần retention/sampling policy phù hợp, với giám sát log-drop rate.

### 8.7. Log là dữ liệu có chất lượng riêng

Thu thập `logs_dropped_total`, `log_ingest_lag`, `invalid_log_schema_count` và `trace_sampling_policy_version`. Một log pipeline bị nghẽn khiến “0 error logs” nhưng không có gì tới, không phải dịch vụ khỏe. Logs/traces cũng cần versioning, parseability và access controls như bất kỳ data pipeline nào.

## 9. Bằng chứng kiểm tra: thiết kế để truy xuất và tái lập

### 9.1. Một bằng chứng tốt phải trả lời được bảy câu hỏi

1. **Đã kiểm cái gì?** Dataset, event ID/partition, tenant/source, logical grain.
2. **Bản nào?** Source snapshot, payload hash, schema/rule/reference versions.
3. **Khi nào?** Business as-of, source cutoff, evaluated_at, recorded_at.
4. **Bằng quy tắc gì?** Rule ID, parameter/threshold version, SQL/code revision.
5. **Với nguồn chứng cứ nào?** Manifest, reference snapshot, truth source, signed approvals.
6. **Kết quả và giải thích?** Outcome, reason_code, measured value, sample size.
7. **Ai có thể xác minh?** Owner, quyền truy cập, retention và đường tái lập.

`"invoice missing"` không đủ; `"INVOICE/v2, path $.seller.id absent, evaluated on payload hash H at schema v2/rule v4, source manifest S12, expected key INV-2001"` là một bằng chứng có khả năng điều tra.

### 9.2. Bằng chứng theo quy mô

| Cấp | Ví dụ | Cách lưu |
| --- | --- | --- |
| Source window | Expected count, partition/key manifest, checkpoint | Immutable manifest + metadata và chữ ký/checksum khi cần. |
| Rule run | SQL template/hash, parameters, code digest, run context | Rule/evaluation ledger liên kết artifact. |
| Record failure | Key/path, observed type, predicate, reason | Restricted row evidence/URI, không lộ raw values công khai. |
| Reference lookup | Snapshot ID, valid interval, watermark, row version | Reference evidence ref theo as-of. |
| Aggregate metric | Numerator/denominator, cohort snapshot, calculation version | Metric snapshot/ledger và source refs. |
| Publish/consumer | Decision version, outbox key, ack/checkpoint | Append-only event/outbox/inbox logs. |
| Incident | Owner, RCA, affected range, approval, remediation | Incident audit log với link tới evidence gốc. |

### 9.3. Khóa và manifest evidence

```yaml
evidence_id: "EV-RUN-W09-RULE-04-v1"
evidence_type: "RULE_EVALUATION"
evidence_version: 1
scope:
  tenant_id: "T1"
  source_system: "SALES_A"
  window_id: "W09"
  evaluation_key_ref: "restricted-event-key-17"
rule:
  id: "CUSTOMER_REFERENCE_EXISTS"
  version: "v4"
  code_digest: "sha256:illustrative-code-digest"
input:
  source_manifest_id: "SALES_A-20261210-W09"
  input_snapshot_id: "orders-S12"
  payload_hash_ref: "restricted-payload-hash"
  reference_snapshot_id: "customer-R9"
  reference_checkpoint: "registry-offset-840"
decision:
  outcome: "INSUFFICIENT_DATA"
  reason_code: "REFERENCE_COVERAGE_BEHIND_EVENT"
  measured_value: null
  evaluated_at: "2026-12-10T10:16:14+07:00"
artifact:
  locator: "restricted://evidence/EV-RUN-W09-RULE-04-v1"
  content_sha256: "sha256:illustrative-not-real"
  sealed: true
  access_class: "RESTRICTED_DQ_AUDIT"
  retention_policy: "DQ_AUDIT_V2"
```

Các chuỗi có từ `illustrative` **không phải hash SHA-256 thực**. Trong hệ thật, tính hash bằng thuật toán được duyệt trên **bytes đã canonicalize theo policy**, kiểm tính toàn vẹn khi đọc và bảo đảm evidence locator được phép truy xuất. `sealed=true` là trạng thái được **storage/audit workflow xác thực**, không chỉ một boolean do worker tùy ý gửi.

### 9.4. Hash, provenance và giới hạn của “immutable”

Hash giúp nhận biết artifact đã thay đổi, **không tự chứng minh** artifact vốn đúng hay nguồn đáng tin. Quy trình đáng tin hơn:

1. Producer hoặc trusted collector tạo artifact từ source snapshot/manifest.
2. Tính digest trên canonical representation (ghi version/algorithm).
3. Lưu content ở kho được kiểm soát ghi-sửa, với retention và versioning.
4. Lưu digest, locator, who/when/seal provenance trong evidence manifest.
5. Khi người khác kiểm tra, đọc artifact có quyền và xác minh digest/lineage.
6. Nếu có sửa hợp lệ, tạo **evidence version mới**, không thay evidence cũ không dấu vết.

Nếu requirement là **chống sửa trái phép bởi administrator hoặc audit pháp lý**, cần bổ sung chữ ký số, WORM/append-only controls, separation of duties và audit trail theo môi trường—không chỉ kiểm SHA-256 trên cùng một database mà người sửa dữ liệu cũng có thể sửa hash.

### 9.5. Không tạo log “chi tiết” bằng cách lộ dữ liệu nhạy cảm

**Ưu tiên ghi**: `rule_id`, `json_path`, `error_kind`, `value_type`, `source_revision`, `manifest_id`, `evidence_ref`, `duration_ms`. Với `customer_id`, `tax_id`, địa chỉ, dữ liệu tài chính:

- Không dùng chúng làm metric labels.
- Không ghi plaintext vào log/alert công khai.
- Giữ raw/row evidence trong kho hạn chế quyền, truy cập theo least privilege.
- Với domain nhỏ, hash đơn giản vẫn có nguy cơ bị brute-force; cần tokenization/HMAC hoặc thiết kế thích hợp.
- Quy định thời hạn lưu phù hợp với hợp đồng và pháp lý, xử lý yêu cầu xóa/ẩn thông tin theo policy.
- Audit ai xem evidence, khi nào và vì sao; không dùng data-quality monitoring làm đường vòng vượt ACL.

### 9.6. Retention nhiều lớp

Không phải mọi dữ liệu phải giữ cùng thời gian:

| Dữ liệu | Retention thường cần cân nhắc | Lưu ý |
| --- | --- | --- |
| High-cardinality DEBUG logs | Ngắn và có sampling. | Chi phí và PII risk. |
| Aggregated metrics | Có thể dài để so xu hướng. | Mất chi tiết row-level; ghi definition versions. |
| Decision ledger/manifest | Theo audit/backfill horizon. | Versioned, hạn chế quyền. |
| Raw payloads/row evidence | Theo consent/contract/retention. | Không lưu vô hạn chỉ để replay. |
| Incident/approval | Theo compliance policy. | Ghi residual risk và owner. |
| Reference snapshots | Đủ để tái lập as-of trong horizon hợp lệ. | Có thể chứa PII, cần lịch sử/erasure policy. |

Nếu raw evidence đã hết hạn lưu hợp lệ, không được **bịa** bằng chứng từ kết quả dashboard. Phải biểu diễn hạn chế xác minh lịch sử, giữ metadata tối thiểu được phép và xin owner đánh giá phạm vi/rủi ro.

### 9.7. Evidence sau correction không xóa kết luận trước

Một document từng FAIL theo snapshot S10 và PASS sau bản sửa S11. Giữ:

```text
decision_version=1, source_snapshot=S10, FAIL, reason=MISSING_REQUIRED_FIELD
decision_version=2, source_snapshot=S11, PASS, supersedes=1
```

Current projection có thể hiển thị PASS v2; audit history vẫn cho thấy đã có FAIL và thời gian khắc phục. Tương tự, reference sửa hồi tố có thể đảo PASS→FAIL; giám sát phải phát decision revision, metric revision và reconciliation downstream thay vì âm thầm ghi đè số liệu cũ.

## 10. Kiến trúc thu thập tín hiệu và những điểm cần chốt

### 10.1. Dòng dữ liệu và tín hiệu

```mermaid
flowchart TD
    A["Producer/source ledger + expected manifests"] --> B["Raw ingest receipts"]
    A --> C["Source expected-key/partition inventory"]
    B --> D["Parser + profiling/structure checks"]
    D --> E["Rule catalog/version + expected checks"]
    E --> F["DQ evaluator + reference snapshot"]
    F --> G["Attempt logs/traces"]
    F --> H["Versioned rule decisions"]
    H --> I["Evidence manifest + restricted artifacts"]
    H --> J["Current authoritative results"]
    J --> K["Aggregate metrics by expected scope"]
    C --> K
    B --> K
    E --> K
    G --> K
    K --> L["Metrics store + dashboards + alert manager"]
    J --> M["Publish/outbox + consumers"]
    M --> N["Consumer applied checkpoints"]
    N --> K
    L --> O["Runbook/incident + source/owner remediation"]
    O --> P["Re-evaluate/backfill/reconcile"]
    P --> F
```

**Đường dữ liệu/kiểm được nối với đường tín hiệu** qua `run_id`, manifest ID, rule version và evidence refs. Một dashboard không nên tính tỷ lệ FAIL từ log sample, cũng không nên tự đo completeness bằng COUNT(*) của bảng curated vốn chỉ chứa records đã qua kiểm.

### 10.2. Chốt ở đâu để không mất evidence?

Một flow đáng tin cho từng lần đánh giá:

1. **Lưu expected work** (manifest/rule instances) trước khi worker thực thi; nếu worker chết, có chỗ để phát hiện MISSING.
2. Worker ghi attempt state/trace; chọn input/reference snapshot đã pin.
3. Tạo outcome và evidence candidate; xác minh kiểu/evidence validity.
4. Ghi **decision authoritative** và outbox/commit marker **trong một transaction hoặc giao thức reconciliation tương đương**.
5. Commit rồi mới phát thông báo cho downstream; retries phải idempotent.
6. Derived metrics tính từ **expected work và current authoritative decisions**, không tính từ số lần worker gửi log.
7. Đóng window sau khi source/decision/consumer readiness được chứng minh; tạo revision nếu late data/correction tới.

**Quan trọng:** một artifact bên ngoài DB có thể đã lưu nhưng transaction decision rollback; phải có staging lifecycle và cleanup/garbage collection an toàn. Ngược lại, decision commit nhưng link evidence bị mất là **audit integrity incident**. Tách `PENDING_EVIDENCE` và `SEALED_EVIDENCE`, không công bố verdict dựa trên evidence chưa khả dụng.

### 10.3. Delivery at-least-once và exactly-once effect

Một worker có thể bị timeout **sau khi đã commit** decision. Nếu retry ghi lại cùng rule result và cộng counter lần nữa, metric sai. Do đó:

- Một evaluation key phải có **idempotency key** dựa trên run/input/rule/snapshot version.
- Ledger/outbox dùng unique constraints và kiểm conflict payload hash.
- Aggregator có thể tính lại từ authoritative rows (dễ audit) thay vì cộng trực tiếp trên mỗi retry.
- Nếu dùng streaming counters, phải bảo vệ **exactly-once effect** trên key/transition; không hứa exactly-once delivery toàn mạng.
- Metric revision cần CAS/sequence, không cho snapshot cũ ghi đè snapshot mới.

### 10.4. Ranh giới giữa observability và quyết định nghiệp vụ

Một FAIL cho `CUSTOMER_STATUS_RULE` có thể kích hoạt quarantine; nó không tự có quyền hủy giao dịch hay hoàn tiền. Alert phải có owner, runbook và action policy. Điều hành cần biết:

```text
data verdict     = PASS/FAIL/U/N/A
execution health = SUCCEEDED/FAILED/TIMEOUT
publish gate     = ALLOW/HOLD/QUARANTINE/WAIVED_BY_APPROVAL
incident state   = OPEN/INVESTIGATING/MITIGATED/VERIFIED_CLOSED
```

Không biến `incident CLOSED` thành `data PASS`, và không gắn `publish ALLOW` nếu mandatory U/M không có waiver/risk acceptance phù hợp.

### 10.5. Mẫu source→metric lineage

```text
manifest S12 -> expected event keys W09
raw receipts D001 ... Dnn -> parse classifications
rule catalog v4 -> expected rule instances
evaluator attempt ATT-081 -> result U, evidence EV-081
attempt ATT-082 -> TIMEOUT, no trusted result
current decisions at cutoff C10 -> numerator/denominator
metric definition M-v2 -> snapshot metric revision 1
alert policy SLO-v3 -> incident INC-001 (if threshold breached)
consumer ACKs -> eventual reconciliation/metric revision 2
```

Mỗi mũi tên phải kiểm được trên cùng namespace/snapshot/version; không thể dựng tính đúng đắn chỉ từ một `trace_id` nếu trace được sample hoặc hết retention.

## 11. PostgreSQL: mô hình dữ liệu cho source, checks, attempts và evidence

Các câu dưới đây dùng **PostgreSQL**. Tên schema `dq_monitor` dành riêng cho bài thực hành. Dữ liệu timestamp là `timestamptz` để xử lý instant, còn business window có timezone và mốc `[start,end)`. Ký hiệu `:run_id` trong query phía sau là **bind parameter của ứng dụng**, không phải cú pháp biến tự động của psql.

### 11.1. Expected source windows và expected logical events

```sql
CREATE SCHEMA IF NOT EXISTS dq_monitor;

CREATE TABLE dq_monitor.source_windows (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    window_id text NOT NULL,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    expected_event_count bigint NOT NULL
        CHECK (expected_event_count >= 0),
    source_sealed boolean NOT NULL DEFAULT false,
    keyspace_verified boolean NOT NULL DEFAULT false,
    source_checkpoint text,
    source_complete_through timestamptz,
    sealed_at timestamptz,
    manifest_evidence_ref text,
    PRIMARY KEY (
        run_id, tenant_id, source_system, window_id
    ),
    CHECK (window_end > window_start)
);

CREATE TABLE dq_monitor.expected_events (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    window_id text NOT NULL,
    event_id text NOT NULL,
    expected_event_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, window_id
    ) REFERENCES dq_monitor.source_windows (
        run_id, tenant_id, source_system, window_id
    )
);
```

Ở mô hình này `expected_event_count` có thể được kiểm với số dòng `expected_events`; nếu manifest chỉ đưa **count mà không có danh sách keys**, không được tự sinh IDs giả rồi coi là source proof. Production có thể lưu expected range/checkpoint/partition một cách gọn hơn, miễn có cách chứng minh **thiếu hẳn partition/keys**. `keyspace_verified=true` cần evidence độc lập, không suy từ dữ liệu consumer đã thấy.

### 11.2. Raw receipts: nhiều deliveries có thể cùng một logical event

```sql
CREATE TABLE dq_monitor.raw_receipts (
    run_id text NOT NULL,
    delivery_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL DEFAULT 1,
    event_type text,
    event_at timestamptz,
    ingested_at timestamptz NOT NULL,
    parse_status text NOT NULL CHECK (
        parse_status IN ('PARSED','PARSE_FAILED')
    ),
    payload_hash text NOT NULL,
    error_code text,
    PRIMARY KEY (run_id, delivery_id)
);

CREATE INDEX receipt_by_logical_event
ON dq_monitor.raw_receipts (
    run_id, tenant_id, source_system, event_id
);
```

Không đặt foreign key từ `raw_receipts` tới `expected_events` vì hệ cần phát hiện cả **unexpected keys**. `event_at` có thể SQL NULL nếu raw không parse; không tự điền thời gian ingest rồi gọi đó là event time. `source_revision` giúp phân biệt source correction với duplicate delivery—cần chính sách xác định authoritative revision.

### 11.3. Inventory của các phép kiểm phải chạy

```sql
CREATE TABLE dq_monitor.expected_checks (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    applicable_expected boolean,
    mandatory boolean NOT NULL DEFAULT true,
    reference_snapshot_id text,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id, rule_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, event_id
    ) REFERENCES dq_monitor.expected_events (
        run_id, tenant_id, source_system, event_id
    )
);
```

Giá trị `applicable_expected=NULL` có nghĩa điều kiện áp dụng **chưa xác định**. Đây là tính năng cần để không biến unknown thành N/A. `expected_checks` có thể chỉ sinh sau khi parse và chọn schema (như fixture của bài), nhưng khi đó **cổng nguồn/parse phải có metric riêng**; cũng cần kiểm số expected rules đối với từng document có thể parse từ một **rule catalog đáng tin** để tránh cấu hình rule trống mà dashboard vẫn 100% PASS.

### 11.4. Attempt logs có trạng thái thực thi

```sql
CREATE TABLE dq_monitor.rule_attempts (
    run_id text NOT NULL,
    attempt_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    attempt_number integer NOT NULL
        CHECK (attempt_number >= 1),
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'NOT_STARTED','RUNNING','SUCCEEDED',
            'FAILED','TIMEOUT','CANCELLED'
        )
    ),
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    error_class text,
    trace_id text,
    PRIMARY KEY (run_id, attempt_id),
    FOREIGN KEY (
        run_id, tenant_id, source_system, event_id, rule_id
    ) REFERENCES dq_monitor.expected_checks (
        run_id, tenant_id, source_system, event_id, rule_id
    )
);

CREATE INDEX attempts_by_rule
ON dq_monitor.rule_attempts (
    run_id, rule_id, execution_status, started_at
);
```

Một expected check có thể có nhiều attempts. **Không tính `COUNT(*)` của `rule_attempts` là expected checks**. `finished_at` nên có cho terminal states; ví dụ DDL chưa bổ sung constraint xuyên cột đó, production nên enforce/test. Nếu attempt kết thúc TIMEOUT, kết quả DQ còn chưa có; một attempt trước đó SUCCEEDED có thể đã commit decision, phải kiểm authoritative ledger trước khi retry.

### 11.5. Danh mục evidence và kết quả authoritative cho một run

```sql
CREATE TABLE dq_monitor.evidence_catalog (
    evidence_id text PRIMARY KEY,
    evidence_type text NOT NULL,
    artifact_locator text NOT NULL,
    digest_algorithm text NOT NULL,
    artifact_digest text NOT NULL,
    sealed boolean NOT NULL DEFAULT false,
    access_class text NOT NULL,
    retention_policy text NOT NULL,
    created_at timestamptz NOT NULL,
    sealed_at timestamptz
);

CREATE TABLE dq_monitor.rule_results_current (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    decision_version bigint NOT NULL
        CHECK (decision_version >= 1),
    attempt_id text NOT NULL,
    quality_outcome text NOT NULL CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    applicability_verified boolean NOT NULL,
    evidence_id text REFERENCES dq_monitor.evidence_catalog(
        evidence_id
    ),
    input_payload_hash text NOT NULL,
    reference_snapshot_id text,
    evaluated_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id, rule_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, event_id, rule_id
    ) REFERENCES dq_monitor.expected_checks (
        run_id, tenant_id, source_system, event_id, rule_id
    ),
    FOREIGN KEY (
        run_id, attempt_id
    ) REFERENCES dq_monitor.rule_attempts (
        run_id, attempt_id
    )
);
```

Đây là **current projection** của quyết định authoritative cho run, không phải đủ lịch sử của một hệ thực. Production nên có **append-only decision ledger**, `supersedes_decision_id`, version guard/CAS, audit events và transactional outbox. DDL không tự bảo đảm evidence bất biến hoặc chứng cứ đúng; một foreign key tới evidence row vẫn có thể trỏ artifact chưa sealed. Tầng collector phải kiểm `sealed=true` và version/evidence integrity trước khi chấp nhận P/F/N/A.

### 11.6. Bảng metric snapshots có revision và nguồn chứng cứ

```sql
CREATE TABLE dq_monitor.metric_snapshots (
    run_id text NOT NULL,
    metric_id text NOT NULL,
    metric_definition_version text NOT NULL,
    scope_key text NOT NULL,
    metric_revision bigint NOT NULL
        CHECK (metric_revision >= 1),
    numerator numeric(24,6),
    denominator numeric(24,6),
    value numeric(24,10),
    unit text NOT NULL,
    collection_state text NOT NULL CHECK (
        collection_state IN (
            'PROVISIONAL','COMPLETE_AS_OF_CUTOFF',
            'INSUFFICIENT_DATA','REVISED'
        )
    ),
    calculated_at timestamptz NOT NULL,
    evidence_id text REFERENCES dq_monitor.evidence_catalog(
        evidence_id
    ),
    PRIMARY KEY (
        run_id, metric_id, metric_definition_version,
        scope_key, metric_revision
    ),
    CHECK (
        denominator IS NULL OR denominator >= 0
    )
);
```

`scope_key` là canonical scope identifier được ghi cùng definition (tenant/source/window/rule/snapshot), **không phải raw PII**. Tính ratio và validate numerator/denominator **trước khi commit** metric snapshot. Với revision mới, append row và cập nhật current metric pointer có version guard; không overwrite giá trị cũ không dấu vết.

### 11.7. Cần enforce những điều DDL chưa bảo đảm

- Chỉ một authoritative decision version tại một thời điểm cho một rule instance.
- `rule_version` của kết quả khớp `expected_checks`.
- `attempt_id` thực sự thuộc cùng event/rule/tenant/source, không chỉ cùng `run_id`.
- PASS/FAIL/N/A có evidence sealed và verdict được policy xác thực.
- U có reason/owner/recheck, không tự kết thúc quá hạn.
- Egress/consumer outbox và decision commit cùng transaction; retries có idempotency.
- Chỉ số kết xuất từ đúng source manifest, expected work và as-of cutoff.
- Mọi kết quả bị lỗi schema/thiếu evidence vẫn **được accounted** nhưng không thành verified P/F.

Hệ sản xuất có thể dùng triggers, unique constraints, view hoặc application-level validation trong transaction; bài này tách SQL DDL, collector và logic policy để người học thấy rõ **“DB constraint hợp lệ” không đồng nghĩa “bằng chứng chất lượng đã đủ”**.

## 12. PostgreSQL: bộ dữ liệu kiểm thử có duplicate, parse error và missing result

Bộ fixture nhỏ sau cho phép chạy lại các truy vấn. Nó sử dụng **10 expected logical events**, **9 raw deliveries cho 8 logical events**, trong đó E03 được gửi lặp, E08 không parse được, E09/E10 chưa tới. Có **7 parsed events**, từ đó sinh 7 expected checks: P=3, F=1, U=1, N/A=1, M=1.

### 12.1. Chốt một source window và mười expected events

```sql
INSERT INTO dq_monitor.source_windows (
    run_id, tenant_id, source_system, window_id,
    window_start, window_end, expected_event_count,
    source_sealed, keyspace_verified,
    source_checkpoint, source_complete_through,
    sealed_at, manifest_evidence_ref
) VALUES (
    'RUN1','T1','SALES_A','W09',
    '2026-12-10 09:00:00+07',
    '2026-12-10 10:00:00+07',
    10,
    true, true,
    'topic-08-offset-300',
    '2026-12-10 10:00:00+07',
    '2026-12-10 10:20:00+07',
    'producer-verified-manifest-M1'
);

INSERT INTO dq_monitor.expected_events (
    run_id, tenant_id, source_system,
    window_id, event_id, expected_event_at
)
SELECT
    'RUN1','T1','SALES_A','W09',
    'E' || LPAD(n::text, 2, '0'),
    '2026-12-10 09:00:00+07'::timestamptz
      + n * INTERVAL '1 minute'
FROM generate_series(1,10) AS g(n);
```

`source_sealed=true` và `keyspace_verified=true` **chỉ là giả định về fixture có truth**. Trong production, phải có actual evidence/signature/checkpoint đã được kiểm; không được dùng hai boolean do producer tùy ý cung cấp làm bằng chứng cuối khi chưa xác minh.

### 12.2. Chín deliveries, tám logical events và một parse error

```sql
WITH deliveries(delivery_id, event_id) AS (
    VALUES
      ('D01','E01'),
      ('D02','E02'),
      ('D03','E03'),
      ('D04','E04'),
      ('D05','E05'),
      ('D06','E06'),
      ('D07','E07'),
      ('D08','E08'),
      ('D09','E03')
)
INSERT INTO dq_monitor.raw_receipts (
    run_id, delivery_id, tenant_id, source_system,
    event_id, source_revision, event_type, event_at,
    ingested_at, parse_status, payload_hash, error_code
)
SELECT
    'RUN1', d.delivery_id, 'T1','SALES_A',
    d.event_id, 1,
    CASE WHEN d.event_id = 'E06'
         THEN 'HEARTBEAT' ELSE 'SALE' END,
    CASE WHEN d.event_id = 'E08' THEN NULL
         ELSE '2026-12-10 09:00:00+07'::timestamptz
          + SUBSTRING(d.event_id FROM 2)::integer
            * INTERVAL '1 minute'
    END,
    '2026-12-10 09:10:00+07'::timestamptz
      + SUBSTRING(d.delivery_id FROM 2)::integer
        * INTERVAL '1 minute',
    CASE WHEN d.event_id = 'E08'
         THEN 'PARSE_FAILED' ELSE 'PARSED' END,
    'hash-' || d.event_id,
    CASE WHEN d.event_id = 'E08'
         THEN 'INVALID_JSON' ELSE NULL END
FROM deliveries AS d;
```

Trong ví dụ có `event_id` ở **envelope** ngay cả khi payload E08 không parse; nếu hệ thực chỉ có ID bên trong JSON bị hỏng, phải dùng source offset/delivery/manifest reconciliation và lưu tình trạng không định danh được thay vì bịa ID.

### 12.3. Sinh expected checks chỉ từ 7 parsed logical events

```sql
INSERT INTO dq_monitor.expected_checks (
    run_id, tenant_id, source_system, event_id,
    rule_id, rule_version, applicable_expected,
    mandatory, reference_snapshot_id
)
SELECT
    e.run_id,
    e.tenant_id,
    e.source_system,
    e.event_id,
    'CUSTOMER_REFERENCE_EXISTS',
    'v1',
    CASE WHEN e.event_id = 'E06'
         THEN false ELSE true END,
    true,
    'customer-ref-R1'
FROM dq_monitor.expected_events AS e
WHERE e.run_id = 'RUN1'
  AND EXISTS (
      SELECT 1
      FROM dq_monitor.raw_receipts AS r
      WHERE r.run_id = e.run_id
        AND r.tenant_id = e.tenant_id
        AND r.source_system = e.source_system
        AND r.event_id = e.event_id
        AND r.parse_status = 'PARSED'
  );
```

Đối với fixture, E06 được nguồn xác minh là HEARTBEAT nên **rule kiểm customer cho SALE** không áp dụng. Một hệ thật phải chọn applicability từ **type/schema đã qua validity**, không chỉ hardcode event ID. Bảy checks này là *lớp sau parse*: E08 parse failure và E09/E10 missing source phải được accounting ở **hai lớp trước**, không gán P/F giả cho checks chưa thể sinh.

### 12.4. Attempt logs: E07 timeout, những checks khác thành công

```sql
INSERT INTO dq_monitor.rule_attempts (
    run_id, attempt_id, tenant_id,
    source_system, event_id, rule_id, attempt_number,
    execution_status, started_at, finished_at,
    error_class, trace_id
)
SELECT
    e.run_id, 'ATT-' || e.event_id, e.tenant_id,
    e.source_system, e.event_id, e.rule_id, 1,
    CASE WHEN e.event_id = 'E07'
         THEN 'TIMEOUT' ELSE 'SUCCEEDED' END,
    '2026-12-10 10:25:00+07'::timestamptz,
    '2026-12-10 10:26:00+07'::timestamptz,
    CASE WHEN e.event_id = 'E07'
         THEN 'RULE_WORKER_TIMEOUT' ELSE NULL END,
    'trace-' || e.event_id
FROM dq_monitor.expected_checks AS e
WHERE e.run_id = 'RUN1';
```

E07 **không có trusted rule result** dù attempt đã được ghi. Trong thực tế, timeout sau COMMIT có thể cần đối soát ledger trước retry; dữ liệu mẫu giả định E07 không commit.

### 12.5. Sáu evidence entries đã “sealed” trong fixture

```sql
INSERT INTO dq_monitor.evidence_catalog (
    evidence_id, evidence_type, artifact_locator,
    digest_algorithm, artifact_digest,
    sealed, access_class, retention_policy,
    created_at, sealed_at
)
SELECT
    'EV-E' || LPAD(n::text, 2, '0'),
    'RULE_EVALUATION',
    'restricted://dq-fixtures/E' || LPAD(n::text, 2, '0'),
    'SHA-256',
    'illustrative-only-digest-E' || LPAD(n::text, 2, '0'),
    true,
    'DQ_AUDIT_RESTRICTED',
    'TRAINING_FIXTURE',
    '2026-12-10 10:26:00+07'::timestamptz,
    '2026-12-10 10:26:00+07'::timestamptz
FROM generate_series(1,6) AS g(n);
```

**Không dùng `illustrative-only-digest-*` làm hash thật.** Fixture đặt `sealed=true` để minh họa query verification; một hệ production phải xác minh digest/content/ACL/retention và không chấp nhận chuỗi minh họa này như chứng cứ.

### 12.6. Sáu kết quả: P3, F1, U1, N/A1

```sql
INSERT INTO dq_monitor.rule_results_current (
    run_id, tenant_id, source_system, event_id,
    rule_id, rule_version, decision_version, attempt_id,
    quality_outcome, reason_code, applicability_verified,
    evidence_id, input_payload_hash,
    reference_snapshot_id, evaluated_at
)
SELECT
    e.run_id, e.tenant_id, e.source_system, e.event_id,
    e.rule_id, e.rule_version,
    1, 'ATT-' || e.event_id,
    CASE e.event_id
      WHEN 'E03' THEN 'FAIL'
      WHEN 'E05' THEN 'INSUFFICIENT_DATA'
      WHEN 'E06' THEN 'NOT_APPLICABLE'
      ELSE 'PASS'
    END,
    CASE e.event_id
      WHEN 'E03' THEN 'REFERENCE_KEY_ABSENT_VERIFIED'
      WHEN 'E05' THEN 'REFERENCE_NOT_READY'
      WHEN 'E06' THEN 'VERIFIED_HEARTBEAT_NOT_SALE'
      ELSE 'REFERENCE_KEY_FOUND'
    END,
    true,
    'EV-' || e.event_id,
    'hash-' || e.event_id,
    'customer-ref-R1',
    '2026-12-10 10:26:00+07'::timestamptz
FROM dq_monitor.expected_checks AS e
WHERE e.run_id = 'RUN1'
  AND e.event_id IN (
      'E01','E02','E03','E04','E05','E06'
  );
```

Mẫu này giả định E03 có proof rằng customer key absent sau reference readiness, còn E05 thiếu reference readiness, do đó **FAIL** và **U** phải tách. E07 không có hàng `rule_results_current`, nên thuộc nhóm `MISSING_RESULT` qua LEFT JOIN với expected checks.

### 12.7. Bảng kỳ vọng để tự đối chiếu

| Tập | Kỳ vọng |
| --- | ---: |
| Source manifest logical events | 10 (E01–E10) |
| Raw delivery rows | 9 |
| Unique raw logical events | 8 (E01–E08) |
| Unique parsed logical events | 7 (E01–E07) |
| Unique parse-failed logical events | 1 (E08) |
| Missing source logical events | 2 (E09, E10) |
| Expected rule instances sau parse | 7 |
| Verified PASS | 3 (E01,E02,E04) |
| Verified FAIL | 1 (E03) |
| INSUFFICIENT_DATA | 1 (E05) |
| Verified N/A | 1 (E06) |
| MISSING_RESULT | 1 (E07) |

**Bốn tính chất đồng thời đúng:** nhận thiếu nguồn, có một bản parse lỗi, có duplicate delivery, và có một rule timeout. Nếu dashboard chỉ nhìn `COUNT(*)` ở `rule_results_current`, nó thấy 6 outcomes mà bỏ sót phần lớn vấn đề.

## 13. PostgreSQL: truy vấn coverage và bằng chứng từ expected scope

### 13.1. Đếm source expected, arrived, parsed, lỗi parse và deliveries

Truy vấn sau đếm theo expected logical event key. Nó **không** nhân đôi E03 vì có hai deliveries:

```sql
WITH per_expected AS (
    SELECT
        e.run_id,
        e.tenant_id,
        e.source_system,
        e.event_id,
        w.source_sealed,
        w.keyspace_verified,
        receipt.delivery_count,
        receipt.has_parsed,
        receipt.has_parse_failure
    FROM dq_monitor.expected_events AS e
    JOIN dq_monitor.source_windows AS w
      ON w.run_id = e.run_id
     AND w.tenant_id = e.tenant_id
     AND w.source_system = e.source_system
     AND w.window_id = e.window_id
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*)::bigint AS delivery_count,
            COALESCE(
                BOOL_OR(r.parse_status = 'PARSED'), false
            ) AS has_parsed,
            COALESCE(
                BOOL_OR(r.parse_status = 'PARSE_FAILED'), false
            ) AS has_parse_failure
        FROM dq_monitor.raw_receipts AS r
        WHERE r.run_id = e.run_id
          AND r.tenant_id = e.tenant_id
          AND r.source_system = e.source_system
          AND r.event_id = e.event_id
    ) AS receipt ON TRUE
    WHERE e.run_id = 'RUN1'
)
SELECT
    COUNT(*) AS expected_logical_events,
    COUNT(*) FILTER (
        WHERE delivery_count > 0
    ) AS received_logical_events,
    COUNT(*) FILTER (
        WHERE has_parsed
    ) AS parsed_logical_events,
    COUNT(*) FILTER (
        WHERE has_parse_failure AND NOT has_parsed
    ) AS only_parse_failed_logical_events,
    COUNT(*) FILTER (
        WHERE delivery_count = 0
    ) AS missing_source_events,
    SUM(delivery_count) AS raw_delivery_count,
    BOOL_AND(
        source_sealed AND keyspace_verified
    ) AS source_ready
FROM per_expected;
```

Kết quả đúng fixture: `10,8,7,1,2,9,true`. Với dữ liệu thật, nếu một logical key có **nhiều payload hashes/source revisions mâu thuẫn**, cần một metric conflict và chọn authoritative revision trước khi gọi parseable. Truy vấn `BOOL_OR(PARSED)` chỉ là coverage tối thiểu **“đã có ít nhất một delivery parse được”**; không thay cho kiểm version/conflict và không lấy nó làm source truth.

### 13.2. Kiểm received keys ngoài manifest

```sql
SELECT DISTINCT
    r.run_id, r.tenant_id, r.source_system, r.event_id
FROM dq_monitor.raw_receipts AS r
WHERE r.run_id = 'RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_monitor.expected_events AS e
      WHERE e.run_id = r.run_id
        AND e.tenant_id = r.tenant_id
        AND e.source_system = r.source_system
        AND e.event_id = r.event_id
  );
```

Fixture này không có unexpected keys, nhưng query vẫn cần chạy. Một count source bằng observed count **không chứng minh** key-set equality; có thể thiếu E09 mà nhận EXTRA thay thế, cả hai counts vẫn bằng nhau.

### 13.3. Kiểm các lần delivery trùng hoặc payload khác nhau

```sql
SELECT
    run_id, tenant_id, source_system, event_id,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT payload_hash) AS payload_variants,
    CASE
      WHEN COUNT(DISTINCT payload_hash) > 1
        THEN 'POSSIBLE_REVISION_OR_CONFLICT'
      WHEN COUNT(*) > 1
        THEN 'DUPLICATE_DELIVERY_CANDIDATE'
      ELSE 'SINGLE_DELIVERY'
    END AS diagnosis
FROM dq_monitor.raw_receipts
WHERE run_id = 'RUN1'
GROUP BY run_id, tenant_id, source_system, event_id
HAVING COUNT(*) > 1;
```

E03 xuất hiện hai lần cùng `payload_hash`. Đây có thể là duplicate delivery bình thường; không đếm hai lần vào chất lượng customer. Nếu hashes khác, phải kiểm source revision/CDC semantics: **khác hash chưa đủ chứng minh dữ liệu sai**, có thể là correction hợp lệ.

### 13.4. Phân loại từng expected rule instance với evidence

Một collector tin cậy không chỉ kiểm `quality_outcome` mà cả attempt, version, input hash và evidence sealed. Query sau chọn **một hàng cho mỗi expected check**:

```sql
WITH classified AS (
    SELECT
        e.run_id,
        e.tenant_id,
        e.source_system,
        e.event_id,
        e.rule_id,
        e.rule_version,
        e.applicable_expected,
        r.quality_outcome,
        r.reason_code,
        a.execution_status,
        ev.sealed AS evidence_sealed,
        CASE
          WHEN r.event_id IS NULL
            THEN 'MISSING_RESULT'
          WHEN a.execution_status IS DISTINCT FROM 'SUCCEEDED'
            THEN 'MISSING_RESULT'
          WHEN r.rule_version IS DISTINCT FROM e.rule_version
            THEN 'STALE_RESULT'
          WHEN r.reference_snapshot_id IS DISTINCT FROM
               e.reference_snapshot_id
            THEN 'STALE_RESULT'
          WHEN source_input.payload_variants <> 1
            OR source_input.has_parsed IS DISTINCT FROM true
            OR r.input_payload_hash IS DISTINCT FROM
               source_input.payload_hash
            THEN 'STALE_RESULT'
          WHEN r.quality_outcome IN ('PASS','FAIL')
           AND e.applicable_expected IS TRUE
           AND ev.sealed IS TRUE
            THEN r.quality_outcome
          WHEN r.quality_outcome = 'NOT_APPLICABLE'
           AND e.applicable_expected IS FALSE
           AND r.applicability_verified IS TRUE
           AND ev.sealed IS TRUE
            THEN 'NOT_APPLICABLE'
          WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
           AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
           AND ev.sealed IS TRUE
            THEN 'INSUFFICIENT_DATA'
          ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_monitor.expected_checks AS e
    LEFT JOIN dq_monitor.rule_results_current AS r
      ON r.run_id = e.run_id
     AND r.tenant_id = e.tenant_id
     AND r.source_system = e.source_system
     AND r.event_id = e.event_id
     AND r.rule_id = e.rule_id
    LEFT JOIN dq_monitor.rule_attempts AS a
      ON a.run_id = r.run_id
     AND a.attempt_id = r.attempt_id
     AND a.tenant_id = e.tenant_id
     AND a.source_system = e.source_system
     AND a.event_id = e.event_id
     AND a.rule_id = e.rule_id
    LEFT JOIN dq_monitor.evidence_catalog AS ev
      ON ev.evidence_id = r.evidence_id
    LEFT JOIN LATERAL (
      SELECT
          MIN(x.payload_hash) AS payload_hash,
          COUNT(DISTINCT x.payload_hash) AS payload_variants,
          COALESCE(
              BOOL_OR(x.parse_status = 'PARSED'),false
          ) AS has_parsed
      FROM dq_monitor.raw_receipts AS x
      WHERE x.run_id = e.run_id
        AND x.tenant_id = e.tenant_id
        AND x.source_system = e.source_system
        AND x.event_id = e.event_id
    ) AS source_input ON TRUE
    WHERE e.run_id = 'RUN1'
)
SELECT
    event_id, rule_id, applicable_expected,
    quality_outcome, execution_status,
    evidence_sealed, effective_outcome, reason_code
FROM classified
ORDER BY event_id, rule_id;
```

Kỳ vọng:

```text
E01 PASS
E02 PASS
E03 FAIL
E04 PASS
E05 INSUFFICIENT_DATA
E06 NOT_APPLICABLE
E07 MISSING_RESULT
```

`STALE_RESULT` là trạng thái kiểm **không đủ tin cậy về version/input**, nằm ngoài bốn outcomes dữ liệu. Để có phân hoạch `P+F+U+NA+M=N`, trong reporting có thể **gộp STALE_RESULT vào M** sau khi ghi count và reason riêng. Không bao giờ đưa STALE_RESULT vào PASS/FAIL cũ.

**Giới hạn query:** nó xác minh rằng evidence metadata nói `sealed=true`, không tự đọc artifact và tính SHA-256; production cần một evidence verification workflow độc lập. Nó cũng giả định một authoritative result per check/run theo primary key; correction phải tạo decision ledger version, current projection và metric revision có CAS.

### 13.5. Tính tỷ lệ từ đúng expected checks

Tái sử dụng **toàn bộ CTE `classified`** của mục 13.4, thay SELECT cuối bằng:

```sql
SELECT
    COUNT(*) AS expected_check_instances,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'INSUFFICIENT_DATA'
    ) AS insufficient_count,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'NOT_APPLICABLE'
    ) AS verified_na_count,
    COUNT(*) FILTER (
        WHERE effective_outcome IN (
            'MISSING_RESULT','STALE_RESULT'
        )
    ) AS missing_or_stale_count,
    COUNT(*) FILTER (
        WHERE applicable_expected IS TRUE
    ) AS applicable_expected_count,
    COUNT(*) FILTER (
        WHERE applicable_expected IS NULL
    ) AS applicability_unknown_count,
    ROUND(
        COUNT(*) FILTER (
            WHERE effective_outcome IN ('PASS','FAIL')
        )::numeric
        / NULLIF(
            COUNT(*) FILTER (
                WHERE applicable_expected IS TRUE
            ), 0
        ), 4
    ) AS rule_decision_coverage,
    ROUND(
        COUNT(*) FILTER (
            WHERE effective_outcome = 'PASS'
        )::numeric
        / NULLIF(
            COUNT(*) FILTER (
                WHERE effective_outcome IN ('PASS','FAIL')
            ), 0
        ), 4
    ) AS pass_share_among_decided
FROM classified;
```

Các kết quả đúng cho fixture:

```text
expected_check_instances = 7
PASS=3, FAIL=1, U=1, verified_NA=1, MISSING=1
applicable_expected_count = 6
rule_decision_coverage = 4/6 ≈ 0.6667
pass_share_among_decided = 3/4 = 0.7500
```

`NULLIF(denominator,0)` khiến ratio là **SQL NULL** khi không có mẫu số; dashboard phải biểu diễn "not defined/no applicable scope" theo policy, không tự đổi thành 0% hay 100%.

Nếu `applicability_unknown_count>0`, công bố riêng số rule instances chưa xác định nhánh áp dụng; chúng **không tự thành N/A** và không được dùng để tuyên bố “decision coverage toàn bộ đã đủ”. Với bài mẫu, số này bằng 0 vì tất cả E01–E07 đã được phân loại theo loại sự kiện. Với production, cần một metric applicability-resolution trên **toàn expected rule inventory**, vì chỉ số coverage trên các instances đã biết áp dụng có thể che nhóm chưa phân loại.

### 13.6. Phát hiện rule-result mồ côi và source metric chưa chốt

Ngoài LEFT JOIN từ expected checks, phải tìm results không thuộc expected inventory:

```sql
-- Với bảng demo có FK expected_checks, query này thường trả 0.
-- Nó vẫn là một control hữu ích khi dữ liệu nằm trong
-- nhiều storage hoặc ingest trước lúc kiểm FK.
SELECT r.run_id, r.event_id, r.rule_id
FROM dq_monitor.rule_results_current AS r
WHERE r.run_id = 'RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_monitor.expected_checks AS e
      WHERE e.run_id = r.run_id
        AND e.tenant_id = r.tenant_id
        AND e.source_system = r.source_system
        AND e.event_id = r.event_id
        AND e.rule_id = r.rule_id
  );
```

Và kiểm source window status:

```sql
SELECT
    run_id, tenant_id, source_system, window_id,
    expected_event_count, source_sealed,
    keyspace_verified, source_checkpoint,
    source_complete_through, sealed_at
FROM dq_monitor.source_windows
WHERE run_id = 'RUN1'
  AND (
      source_sealed IS DISTINCT FROM true
      OR keyspace_verified IS DISTINCT FROM true
      OR source_checkpoint IS NULL
      OR sealed_at IS NULL
  );
```

Nếu window chưa chốt, không đưa `missing_source_count` thành confirmed FAIL chỉ dựa trên thiếu records; giữ provisional/U và theo dõi SLA. Nếu window chốt mà E09/E10 vẫn thiếu, completeness FAIL ở **tầng source**, không gán hai FAIL này vào **bảy rule instances sau parse**.

### 13.7. Manifest count phải khớp với inventory kỳ vọng

Ngay cả khi một window có metadata `expected_event_count`, quá trình nạp expected key inventory có thể thiếu dòng. Dùng phép đối soát độc lập:

```sql
SELECT
    w.run_id,
    w.tenant_id,
    w.source_system,
    w.window_id,
    w.expected_event_count AS declared_expected_count,
    COUNT(e.event_id) AS inventoried_expected_keys,
    CASE
      WHEN w.source_sealed
       AND w.keyspace_verified
       AND COUNT(e.event_id) = w.expected_event_count
        THEN 'MANIFEST_INVENTORY_MATCH'
      ELSE 'MANIFEST_NOT_READY_OR_COUNT_MISMATCH'
    END AS inventory_state
FROM dq_monitor.source_windows AS w
LEFT JOIN dq_monitor.expected_events AS e
  ON e.run_id = w.run_id
 AND e.tenant_id = w.tenant_id
 AND e.source_system = w.source_system
 AND e.window_id = w.window_id
WHERE w.run_id = 'RUN1'
GROUP BY
    w.run_id, w.tenant_id, w.source_system,
    w.window_id, w.expected_event_count,
    w.source_sealed, w.keyspace_verified;
```

Fixture trả `MANIFEST_INVENTORY_MATCH` với `10=10`. **Đẳng thức count vẫn chưa chứng minh expected keys là danh sách đúng thực tế**: cần kiểm chứng manifest signature/provenance, source snapshot/sequence ranges; một ID thừa bù một ID thiếu vẫn có thể cho count bằng. Phép này chỉ phát hiện bất nhất giữa **metadata count và bảng inventory**, là một lớp kiểm khác với source arrival.

## 14. PostgreSQL: freshness, latency và metric snapshots có phiên bản

### 14.1. Thống kê độ trễ theo logical event, không theo delivery

Nếu E03 được broker gửi hai lần, để đánh giá *first arrival latency* chỉ lấy lần đầu **đã nhận hợp lệ** cho cùng logical event. Câu query minh họa trên fixture:

```sql
WITH per_event AS (
    SELECT
        r.tenant_id,
        r.source_system,
        r.event_id,
        MIN(r.event_at) AS event_at,
        MAX(r.event_at) AS latest_declared_event_at,
        MIN(r.ingested_at) AS first_ingested_at,
        COUNT(DISTINCT r.payload_hash) AS payload_variants
    FROM dq_monitor.raw_receipts AS r
    WHERE r.run_id = 'RUN1'
      AND r.parse_status = 'PARSED'
    GROUP BY r.tenant_id, r.source_system, r.event_id
),
stable_events AS (
    SELECT
        tenant_id, source_system, event_id,
        EXTRACT(
            EPOCH FROM (first_ingested_at - event_at)
        ) * 1000 AS arrival_latency_ms
    FROM per_event
    WHERE payload_variants = 1
      AND event_at = latest_declared_event_at
)
SELECT
    source_system,
    COUNT(*) AS sampled_logical_events,
    ROUND(AVG(arrival_latency_ms), 2) AS mean_arrival_ms,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY arrival_latency_ms
    ) AS p50_arrival_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY arrival_latency_ms
    ) AS p95_arrival_ms,
    MAX(arrival_latency_ms) AS max_arrival_ms
FROM stable_events
GROUP BY source_system;
```

Đây là phép đo **trên 7 parsed logical events**, không phải trên hai expected events E09/E10 chưa đến hoặc E08 parse lỗi. Nếu chỉ xem p95 ở query này, source gap sẽ vô hình; phải hiển thị kèm `expected/arrived/parsed`. Với những deliveries mâu thuẫn `event_at/source revision`, query cố ý loại ra khỏi tập stable; cần metric **excluded_count** và pipeline reconciliation chứ không xóa khỏi population.

### 14.2. Không dùng MAX(event_at) làm bằng chứng completeness

```sql
SELECT
    MAX(event_at) AS max_event_at_seen,
    MAX(ingested_at) AS latest_ingest_at,
    COUNT(*) AS delivery_count,
    COUNT(DISTINCT (
        tenant_id, source_system, event_id
    )) AS distinct_logical_event_count
FROM dq_monitor.raw_receipts
WHERE run_id = 'RUN1';
```

`MAX(event_at)` chỉ cho biết **mốc lớn nhất đã nhìn thấy**, không nói E09/E10 đã đến. Một event tương lai do đồng hồ sai có thể đẩy max lên rất xa. Muốn xác minh completeness cần independent expected key/manifest/checkpoint, không dùng timestamp cao nhất thay bằng chứng.

### 14.3. Phát hiện pending U và quá hạn bằng mốc cố định

Giả sử một pending result có `evaluated_at=10:26` và `reason_code=REFERENCE_NOT_READY`. Đánh tuổi tồn đọng:

```sql
SELECT
    r.event_id,
    r.rule_id,
    r.quality_outcome,
    r.reason_code,
    r.evaluated_at,
    EXTRACT(
        EPOCH FROM (
            '2026-12-10 11:00:00+07'::timestamptz
            - r.evaluated_at
        )
    ) / 60 AS minutes_since_evaluation
FROM dq_monitor.rule_results_current AS r
WHERE r.run_id = 'RUN1'
  AND r.quality_outcome = 'INSUFFICIENT_DATA';
```

**Lưu ý:** tuổi từ `evaluated_at` không nhất thiết là tuổi **pending thật** nếu U đã được phát hiện trước đó qua nhiều attempts; production cần `first_entered_pending_at`, `last_rechecked_at` và `business_deadline` từ decision/pending ledger. Không reset tuổi pending mỗi lần retry để tránh né SLA.

### 14.4. Lưu một metric ratio cùng numerator, denominator và proof

Tạo artifact minh họa cho một điểm metric từ fixture:

```sql
INSERT INTO dq_monitor.evidence_catalog (
    evidence_id, evidence_type, artifact_locator,
    digest_algorithm, artifact_digest,
    sealed, access_class, retention_policy,
    created_at, sealed_at
) VALUES (
    'EV-METRIC-RUN1',
    'METRIC_RECONCILIATION',
    'restricted://dq-fixtures/metric-RUN1',
    'SHA-256',
    'illustrative-only-metric-digest',
    true,
    'DQ_AUDIT_RESTRICTED',
    'TRAINING_FIXTURE',
    '2026-12-10 10:35:00+07',
    '2026-12-10 10:35:00+07'
);

WITH expected AS (
    SELECT COUNT(*)::numeric AS n
    FROM dq_monitor.expected_events
    WHERE run_id = 'RUN1'
      AND tenant_id = 'T1'
      AND source_system = 'SALES_A'
),
arrived AS (
    SELECT COUNT(*)::numeric AS n
    FROM dq_monitor.expected_events AS e
    WHERE e.run_id = 'RUN1'
      AND e.tenant_id = 'T1'
      AND e.source_system = 'SALES_A'
      AND EXISTS (
        SELECT 1
        FROM dq_monitor.raw_receipts AS r
        WHERE r.run_id = e.run_id
          AND r.tenant_id = e.tenant_id
          AND r.source_system = e.source_system
          AND r.event_id = e.event_id
      )
)
INSERT INTO dq_monitor.metric_snapshots (
    run_id, metric_id, metric_definition_version,
    scope_key, metric_revision, numerator, denominator,
    value, unit, collection_state,
    calculated_at, evidence_id
)
SELECT
    'RUN1',
    'dq.source_arrival_coverage',
    'v1',
    'T1|SALES_A|W09|source-manifest-M1',
    1,
    a.n,
    e.n,
    a.n / NULLIF(e.n,0),
    'ratio',
    'COMPLETE_AS_OF_CUTOFF',
    '2026-12-10 10:35:00+07'::timestamptz,
    'EV-METRIC-RUN1'
FROM expected AS e
CROSS JOIN arrived AS a;
```

Kết quả ratio **8/10 = 0,8**. `collection_state='COMPLETE_AS_OF_CUTOFF'` nghĩa **đã hoàn chỉnh phép đo số events tới theo scope/cutoff đã chốt**, **không** có nghĩa data quality PASS: coverage chỉ đạt 80%, có hai expected events missing. Một hệ thật chỉ đánh trạng thái complete sau khi xác minh manifest + keyspace + evidence integrity; fixture giả định các bằng chứng đó.

### 14.5. Metric revision sau late data hoặc correction

Nếu E09 đến muộn và producer xác minh payload thuộc cùng expected window, `received` đổi 8→9, coverage 0,8→0,9. Không ghi đè row metric revision 1:

```text
metric_id/source_scope = dq.source_arrival_coverage / T1-SA-W09
revision 1: 8/10, as_of=10:35, COMPLETE_AS_OF_CUTOFF
revision 2: 9/10, as_of=11:05, REVISED
revision 2 supersedes revision 1
```

Khi là **late delivery sau SLA**, current coverage có thể tăng nhưng **historical timeliness breach** vẫn phải giữ. Với các bảng tổng hợp theo cửa sổ, version guard phải đảm bảo metric revision 1 không ghi đè revision 2 khi collector retry.

### 14.6. Kiểm tính đầy đủ của metric snapshots

Một hệ monitoring cũng cần expected metric inventory:

```text
expected_metrics_per_window =
  source_arrival_coverage
  parse_success_share
  mandatory_rule_decision_coverage
  applicable_rule_fail_share
  pending_reference_age
  publish/consumer_checkpoint_lag
```

Nếu cả nguồn, evaluator hay metrics pipeline ngừng, việc không thấy series metric mới là một **monitoring failure**, không phải giá trị metric=0. Có thể dùng `last_successful_metric_at` từ scheduler/independent observer, kiểm expected windows, hoặc một `present`/heartbeat được giám sát từ bên ngoài. Không tạo expected metric list từ chính những metrics đã đến.

## 15. Phát metric ra hệ giám sát: cardinality, sampling và chi phí

### 15.1. Phân tầng nguồn sự thật và tín hiệu hiển thị

| Tầng | Nội dung | Điểm mạnh / giới hạn |
| --- | --- | --- |
| Source & expected manifests | Raw, expected key ranges, checkpoints | Gốc để đo completeness, có thể lớn. |
| Decision/evidence ledger | Outcome per rule instance/version | Audit/replay, chứa metadata nhạy cảm nên hạn chế quyền. |
| Aggregate metric snapshots | Tử/mẫu/cohort/window/definition version | Reproducible, dễ đối soát. |
| Monitoring time series | Counts/gauges/histograms low-cardinality | Dashboard/alert nhanh, không nên là audit source duy nhất. |
| Logs/traces | Sự kiện chẩn đoán có correlation IDs | Tìm lỗi, có sampling/retention khác nhau. |

Chọn data store có kiểm toán cho decisions/evidence; Prometheus/OpenTelemetry hoặc nền tảng tương đương dùng để **xuất tín hiệu** từ dữ liệu đã kiểm, không thay ledger.

### 15.2. Counters, gauges và histograms

**Counter** phù hợp số lần sự kiện vận hành có thể cộng như `rule_attempt_timeout_total` hoặc `evidence_verification_failures_total`, với nguyên tắc phát/replay chống double-count.

**Gauge** phù hợp `pending_rule_instances`, `metric_pipeline_lag_seconds`, `current_reference_readiness_percent` và `last_successful_run_timestamp_seconds`; gauge là trạng thái tức thời, không phải tổng suốt lịch sử.

**Histogram** phù hợp `dq_rule_evaluation_duration_seconds`, `source_arrival_lag_seconds`. Cần bucket phù hợp SLA và sample count. Không đặt sample rate không công bố rồi suy tổng thời gian/tỷ lệ từ logs sample.

### 15.3. Ví dụ exposition minh họa cho monitoring

```text
# TYPE dq_rule_attempts_total counter
dq_rule_attempts_total{service="DATA_QUALITY",rule="CUSTOMER_REFERENCE_EXISTS",status="TIMEOUT",source="SALES_A"} 2

# TYPE dq_pending_rule_instances gauge
dq_pending_rule_instances{service="DATA_QUALITY",rule="CUSTOMER_REFERENCE_EXISTS",source="SALES_A"} 23

# TYPE dq_last_successful_evaluation_timestamp_seconds gauge
dq_last_successful_evaluation_timestamp_seconds{service="DATA_QUALITY",source="SALES_A"} 1796880000
```

Các con số là ví dụ, **không liên hệ trực tiếp fixture RUN1**. Timestamp dạng Unix seconds cần được tạo từ mốc thật, không gán bằng chuỗi ngày không khớp. Khi xuất dữ liệu vào hệ metric, nên dùng các naming/semantic conventions theo hệ thống và phiên bản instrumentation đang triển khai.

### 15.4. Không đặt high-cardinality IDs thành metric labels

Các nhãn **thường hợp lý** ở scope được giới hạn:

```text
service, environment, bounded_source, rule_id,
rule_version_group, outcome, execution_status,
severity, region
```

Các nhãn **nguy hiểm** nếu số giá trị gần như không giới hạn:

```text
event_id, document_id, customer_id, raw_sql,
payload_hash, evidence_id, trace_id, attempt_id,
full_error_message, arbitrary_user_id
```

Một time series trên mỗi event/document làm nổ cardinality, chi phí và rủi ro lộ PII. Dữ liệu chi tiết thuộc ledger/log/tracing có phân quyền. Nếu số tenants hàng triệu, cân nhắc tenant **tiers/segments** hoặc metric snapshots trong DB/warehouse thay vì gắn mọi tenant làm time-series label.

### 15.5. Metrics sinh từ retries phải tránh double count

Một worker có thể gửi metric increment `rule_decision_pass_total` rồi bị crash trước khi ACK. Sau retry, nó gửi lại increment; hệ giám sát đếm hai PASS. Cách an toàn:

1. Lưu decision authoritative với idempotency key.
2. Tính lại metric theo latest decisions/expected inventory hoặc transactional change events có inbox.
3. Emit **window-level value/snapshot version** nếu cần đối soát.
4. Dedup/reconcile trên collector, không tự tin một HTTP call tới metric backend là exactly-once.

Counter attempts có thể tăng vì retry là sự kiện vận hành thật, nhưng **không** được lấy nó làm số logical PASS/FAIL trên dữ liệu.

### 15.6. Sampling và khả năng đếm tổng

Nếu log pipeline sample 10% INFO events, `COUNT(*)` trên logs sample **không** là total raw receipts. Histogram có thể sample theo policy và ghi sampling rate/ước lượng, nhưng **đừng đo expected completeness bằng sampled events** khi không có phương pháp thống kê và confidence phù hợp. Các phép đo chặn publish và SLA quan trọng nên dùng **full accounting** hoặc chứng cứ source manifests/control totals, không chỉ traces được sample.

### 15.7. Theo dõi chi phí observability

Chỉ số vận hành bản thân hệ giám sát:

- `log_bytes_ingested_per_day`, `log_drop_count` và retention tier.
- `metric_active_series_count`, số labels/cardinality theo source.
- `evidence_storage_bytes`, artifact verification queue.
- `metric_ingestion_lag`, `evidence_seal_latency`.
- `cost_per_1m_rule_instances` có tách compute/storage/egress.
- `audit_lookup_success_rate` đối với những evidence refs còn retention.

Không tối ưu chi phí bằng cách ngừng ghi **bằng chứng chốt quyết định quan trọng** mà không có risk review. Thay vào đó giảm DEBUG verbosity, aggregate low-cardinality metrics và chọn tier retention phù hợp chính sách.

## 16. Java 17: gom kết quả có mẫu số, version và bằng chứng

Phần này là **một lớp Java 17 độc lập, có thể biên dịch với JDK 17 chuẩn**. Nó mô phỏng tầng **measurement collector**, không truy cập DB, không ghi file và không gửi metrics thật. Đầu vào là danh sách expected rule instances và các quyết định authoritative; đầu ra là số đếm/tỷ lệ. Điểm chính: **không đếm attempts**, từ chối duplicate current decisions, kiểm chứng phiên bản/hash/reference và phân biệt N/A/U/M.

### 16.1. Một bộ gom chỉ số từ expected work

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class QualityMonitoringCollector {

    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public enum Effective {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE,
        MISSING_RESULT, STALE_RESULT
    }

    public record Key(
        String runId,
        String tenantId,
        String sourceSystem,
        String eventId,
        String ruleId
    ) {}

    public record Expected(
        Key key,
        String ruleVersion,
        String payloadHash,
        String referenceSnapshotId,
        Boolean applicableExpected
    ) {}

    public record Decision(
        Key key,
        String ruleVersion,
        String payloadHash,
        String referenceSnapshotId,
        Outcome outcome,
        String reasonCode,
        boolean executionSucceeded,
        boolean applicabilityVerified,
        boolean evidenceSealed
    ) {}

    public record Report(
        long expected,
        long applicableExpected,
        long pass,
        long fail,
        long insufficient,
        long verifiedNotApplicable,
        long missing,
        long stale,
        Double decisionCoverage,
        Double passShareAmongDecided
    ) {}

    public static Effective classify(
        Expected expected,
        Decision decision
    ) {
        Objects.requireNonNull(
            expected, "Expected rule instance is required"
        );
        if (decision == null || !decision.executionSucceeded()) {
            return Effective.MISSING_RESULT;
        }
        if (!Objects.equals(
                    expected.key(), decision.key())
                || !Objects.equals(
                    expected.ruleVersion(), decision.ruleVersion())
                || !Objects.equals(
                    expected.payloadHash(), decision.payloadHash())
                || !Objects.equals(
                    expected.referenceSnapshotId(),
                    decision.referenceSnapshotId())) {
            return Effective.STALE_RESULT;
        }
        if (!decision.evidenceSealed()
                || decision.outcome() == null) {
            return Effective.MISSING_RESULT;
        }

        return switch (decision.outcome()) {
            case PASS -> Boolean.TRUE.equals(
                    expected.applicableExpected())
                ? Effective.PASS
                : Effective.MISSING_RESULT;
            case FAIL -> Boolean.TRUE.equals(
                    expected.applicableExpected())
                ? Effective.FAIL
                : Effective.MISSING_RESULT;
            case NOT_APPLICABLE -> Boolean.FALSE.equals(
                    expected.applicableExpected())
                && decision.applicabilityVerified()
                ? Effective.NOT_APPLICABLE
                : Effective.MISSING_RESULT;
            case INSUFFICIENT_DATA ->
                decision.reasonCode() != null
                && !decision.reasonCode().isBlank()
                ? Effective.INSUFFICIENT_DATA
                : Effective.MISSING_RESULT;
        };
    }

    public static Report summarize(
        List<Expected> expectedList,
        List<Decision> currentDecisions
    ) {
        Objects.requireNonNull(expectedList);
        Objects.requireNonNull(currentDecisions);

        Map<Key, Expected> expectedByKey = new HashMap<>();
        for (Expected e : expectedList) {
            if (e == null || e.key() == null
                    || expectedByKey.putIfAbsent(
                        e.key(), e) != null) {
                throw new IllegalArgumentException(
                    "Duplicate or invalid expected check"
                );
            }
        }

        Map<Key, Decision> decidedByKey = new HashMap<>();
        for (Decision d : currentDecisions) {
            if (d == null || d.key() == null
                    || !expectedByKey.containsKey(d.key())
                    || decidedByKey.putIfAbsent(
                        d.key(), d) != null) {
                throw new IllegalArgumentException(
                    "Unexpected/duplicate current decision"
                );
            }
        }

        long pass = 0, fail = 0, unknown = 0;
        long notApplicable = 0, missing = 0, stale = 0;
        long applicableExpected = 0;

        for (Expected expected : expectedList) {
            if (Boolean.TRUE.equals(
                    expected.applicableExpected())) {
                applicableExpected++;
            }
            Effective state = classify(
                expected, decidedByKey.get(expected.key())
            );
            switch (state) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case INSUFFICIENT_DATA -> unknown++;
                case NOT_APPLICABLE -> notApplicable++;
                case MISSING_RESULT -> missing++;
                case STALE_RESULT -> stale++;
            }
        }

        long decided = pass + fail;
        Double decisionCoverage = applicableExpected == 0
            ? null
            : (double) decided / applicableExpected;
        Double passShare = decided == 0
            ? null
            : (double) pass / decided;

        return new Report(
            expectedList.size(),
            applicableExpected,
            pass, fail, unknown, notApplicable,
            missing, stale,
            decisionCoverage, passShare
        );
    }

    public static void main(String[] args) {
        List<Expected> expected = new ArrayList<>();
        List<Decision> results = new ArrayList<>();
        for (int i = 1; i <= 7; i++) {
            String eventId = "E" + String.format("%02d", i);
            Key k = new Key(
                "RUN1", "T1", "SALES_A", eventId,
                "CUSTOMER_REFERENCE_EXISTS"
            );
            expected.add(new Expected(
                k, "v1", "hash-" + eventId,
                "customer-ref-R1", i != 6
            ));
            if (i == 7) {
                // Worker TIMED_OUT -> no trustworthy decision.
                continue;
            }
            Outcome outcome = switch (i) {
                case 3 -> Outcome.FAIL;
                case 5 -> Outcome.INSUFFICIENT_DATA;
                case 6 -> Outcome.NOT_APPLICABLE;
                default -> Outcome.PASS;
            };
            String reason = switch (i) {
                case 3 -> "REFERENCE_KEY_ABSENT_VERIFIED";
                case 5 -> "REFERENCE_NOT_READY";
                case 6 -> "VERIFIED_HEARTBEAT_NOT_SALE";
                default -> "REFERENCE_KEY_FOUND";
            };
            results.add(new Decision(
                k, "v1", "hash-" + eventId,
                "customer-ref-R1",
                outcome, reason,
                true, true, true
            ));
        }

        Report report = summarize(expected, results);

        if (report.expected() != 7
                || report.pass() != 3
                || report.fail() != 1
                || report.insufficient() != 1
                || report.verifiedNotApplicable() != 1
                || report.missing() != 1
                || report.stale() != 0
                || report.applicableExpected() != 6) {
            throw new AssertionError(
                "Unexpected monitoring report: " + report
            );
        }

        // Demo output: only bounded aggregate counts.
        // Use a proper structured logging library in production.
        System.out.printf(
            "expected=%d applicable=%d pass=%d fail=%d "
              + "unknown=%d na=%d missing=%d stale=%d%n",
            report.expected(), report.applicableExpected(),
            report.pass(), report.fail(), report.insufficient(),
            report.verifiedNotApplicable(),
            report.missing(), report.stale()
        );
        System.out.printf(
            "decision_coverage=%s pass_share_decided=%s%n",
            report.decisionCoverage(),
            report.passShareAmongDecided()
        );
    }
}
```

### 16.2. Kết quả dự kiến

```text
expected=7 applicable=6 pass=3 fail=1 unknown=1 na=1 missing=1 stale=0
decision_coverage=0.6666666666666666 pass_share_decided=0.75
```

Java dùng `Double=null` cho tỷ lệ không có mẫu số; **không** trả 1.0 giả khi expected=0. Khi xuất metric cần format/rounding phù hợp (ví dụ 0,6667), giữ integer numerator/denominator để không mất độ chính xác của báo cáo. Con số này chỉ là **rule decision coverage của 7 parsed events**, không thay `source arrival=8/10` hoặc parse success=7/8.

### 16.3. Những điểm code đã bảo vệ

| Cơ chế | Lỗi được hạn chế |
| --- | --- |
| `Map<Key,Expected>` kiểm trùng | Expected catalog có duplicate rule instance. |
| `Map<Key,Decision>` kiểm trùng | Đếm hai authoritative decisions cho cùng run/rule. |
| So `key/ruleVersion/payloadHash/referenceSnapshotId` | Sử dụng kết quả cũ hoặc sai context. |
| `executionSucceeded` | Timeout không biến thành FAIL dữ liệu. |
| `evidenceSealed` | Không tin P/F khi chưa có proof. |
| `Boolean.TRUE/FALSE` cho applicability | UNKNOWN không tự N/A. |
| `reasonCode` cho U | U phải giải thích được. |
| Tách `missing` và `stale` | Dễ cảnh báo lỗi thực thi và lỗi đồng bộ version. |
| Không đếm attempt trong `summarize` | Retry không nhân số logical rule instances. |

### 16.4. Các giới hạn cần hoàn thiện khi đưa vào production

Lớp demo **không xác minh nội dung evidence artifact**, không truy cập manifest/expected source windows, không chạy SQL, không lưu decision ledger/metric version, không có owner của U hoặc incident closure. `Decision.evidenceSealed=true` chỉ là một input do caller đưa; production cần:

1. **Trusted evidence verifier** đọc evidence manifest, quyền và hash trước khi công bố P/F/N/A.
2. **Authoritative decision store** với CAS/version và source snapshots được pin.
3. **Persistence/outbox** để commit decision và signal theo idempotency key.
4. **Metrics writer** xuất cùng metric ID/definition/denominator/revision, chống double counting.
5. **Stateful pending manager** quản lý first-U-at, retry trigger/deadline và reference readiness.
6. **Consumer reconciliation** xác minh data downstream đã áp đúng decision/version.

Nếu có một decision `PASS` nhưng `applicableExpected=null`, collector demo ghi MISSING_RESULT (không tin được applicability), **không biến nó thành N/A hoặc PASS**. Một hệ production có thể chọn trạng thái `INSUFFICIENT_DATA_FROM_MEASUREMENT` thay vì MISSING; điều kiện là **giữ tách biệt với verified DQ PASS/FAIL** và giải thích rõ taxonomy.

### 16.5. Bài kiểm cho collector

Tự thêm các test:

1. E02 trả `PASS` nhưng `referenceSnapshotId` khác → `STALE_RESULT`.
2. E06 N/A với `applicabilityVerified=false` → MISSING_RESULT, không verified N/A.
3. E03 FAIL nhưng `evidenceSealed=false` → MISSING_RESULT, không verified FAIL.
4. E05 U nhưng `reasonCode=""` → MISSING_RESULT.
5. Thêm hai results cùng `Key` → collector báo trùng, không cộng hai lần.
6. Xóa tất cả expected checks → denominator 0, `decisionCoverage=null`, không 100%.
7. Đưa result có event key khác expected → reject unexpected output.
8. Đổi amount/currency ở source nhưng giữ old payload hash trong expected → test data lineage/canonical-hash conflict; đảm bảo caller tính hash mới từ **actual payload** trước khi thu.

**Kết luận của Java ví dụ:** việc sinh báo cáo chất lượng cần **trước hết xác minh tập phép đo kỳ vọng, trạng thái thực thi và evidence**, sau đó mới cộng P/F/U/N/A. Nếu bỏ những lớp này, code chạy rất nhanh nhưng biểu đồ không đáng tin.

## 17. SLIs, SLOs và cảnh báo có thể hành động

### 17.1. SLI là phép đo, SLO là mục tiêu, alert là quyết định vận hành

Ví dụ cho một nguồn bán hàng:

```yaml
service: "DATA_QUALITY"
sli_id: "source_arrival_coverage_by_cutoff"
definition_version: "v2"
scope:
  source: "SALES_A"
  grain: "expected_logical_event"
  window: "hourly"
slo:
  target: 0.995
  evaluation_period: "rolling_30_days"
  cutoff_policy: "manifest_sealed_plus_15m"
alert:
  condition: "coverage_below_slo_and_expected_scope_verified"
  minimum_expected_sample: 100
  owner: "sales-data-ingestion"
  severity: "based_on_impact_and_duration"
```

**Đây là SLO minh họa, không phải chuẩn chung**. Mục tiêu 99,5% và tối thiểu 100 expected events cần được chọn theo risk, lịch nguồn, business impact và độ tin cậy của manifests; không tự áp cho source chỉ phát 5 records/ngày.

### 17.2. Các SLI nên tách theo ba miền

| Miền | SLI | Điều được bảo đảm |
| --- | --- | --- |
| **Dữ liệu đầu vào** | Source arrival, parse success, expected partition coverage. | Nguồn đủ/đọc được theo scope. |
| **Khả năng đo lường** | Rule execution coverage, P/F decision coverage, U/M age, evidence integrity. | Hệ kiểm có đủ chứng cứ để kết luận. |
| **Dữ liệu sau kiểm** | Confirmed fail rate, reference consistency, uniqueness, accuracy trên truth sample, timeliness. | Chất lượng data đã quan sát được theo contract. |
| **Kết quả được sử dụng** | Decision publish, consumer applied version, checkpoint reconciliation. | Người dùng downstream nhận đúng bản đã duyệt. |

SLO về “rule được chấm đúng hạn” là **SLO của phép đo**, không nhất thiết là “tỷ lệ source records đúng”. Một đợt U tăng có thể do reference chậm; một đợt FAIL tăng có thể do hệ đo tìm thấy nhiều lỗi thật hơn sau khi coverage cải thiện.

### 17.3. Đừng gửi pager cho mọi FAIL của một record

Một record bị thiếu `customer_id` là dữ liệu lỗi có thể route quarantine/ticket; có thể không cần đánh thức on-call. Pager khi:

- Một nguồn quan trọng mất cả partition/window.
- Tỷ lệ confirmed FAIL vượt ngưỡng trên **mẫu số đủ tin**.
- Số mandatory U/M lớn hoặc pending age vượt SLA.
- Reference CDC/manifest không tiến nhiều windows.
- Evidence integrity mismatch, decision revision bị áp sai ở consumer.
- Data product hard gate bị BLOCK và ảnh hưởng deadline.

Cần runbook, business impact, owner và action cho từng alert. Nếu on-call không thể làm gì khác ngoài “xem dashboard”, nên điều chỉnh tuyến thông báo hoặc bổ sung remediation workflow.

### 17.4. Multi-window và lượng dữ liệu tối thiểu

Một tỷ lệ lỗi trên 2 events biến động rất mạnh; alert số học kiểu `FAIL/2 > 10%` dễ nhiễu. Có thể kết hợp:

1. **Fast window** để phát hiện tăng đột biến hoặc hard safety violation.
2. **Long window** để xác nhận xu hướng và hạn chế báo giả.
3. **Minimum sample/expected counts** theo loại source.
4. **Absolute count/impact** cho các lỗi nghiêm trọng dù mẫu số thấp.
5. **Data readiness**: nếu source chưa chốt, alert về readiness/missing evidence thay vì “quality failure rate tăng”.

Nếu doanh nghiệp có SLO/error budget, có thể dùng **burn-rate alerts** theo cửa sổ nhanh/chậm. Nhưng phải công bố numerator/denominator và tính chất các budget violations; không biến `U/MISSING` thành “confirmed data error” chỉ để có một chỉ số đơn giản.

### 17.5. Cảnh báo theo lỗi nào, tuyến xử lý nào?

| Tình huống | Tín hiệu | Owner chính |
| --- | --- | --- |
| E09/E10 không đến sau source sealed | `source_gap_count=2` | Producer/ingestion. |
| E08 parse FAIL | `parse_failure_count=1` | Producer schema/serializer. |
| E03 customer reference absent verified | `confirmed_fail_count=1` | DQ data steward/source business owner. |
| E05 U do reference chưa chốt | `reference_pending_count=1` | Reference CDC/registry owner. |
| E06 N/A có proof | `verified_not_applicable_count=1` | Không cần incident; giám sát tỷ lệ bất thường theo subtype. |
| E07 timeout không có decision | `missing_result_count=1` | Rule engine/infra owner. |
| Dashboard im lặng 2 giờ | `metric_pipeline_stale` | Observability/scheduler owner. |
| Consumer có decision v1 dù v2 đã publish | `consumer_revision_lag` | Downstream consumer/data product owner. |

Những alert có thể cùng xảy ra trong một incident lớn. Dùng correlation `run_id/source/window/reference checkpoint` và incident dedup để tránh mở nhiều pager cho cùng root cause; vẫn phải ghi **từng loại tác động** trong evidence.

### 17.6. Alert state và ack/closure

```text
DETECTED -> OPEN -> ACKNOWLEDGED -> INVESTIGATING
         -> MITIGATED -> VERIFIED_CLOSED
         -> REOPENED (if new evidence or regression)
```

`MITIGATED` có thể nghĩa đã cho source replay, nhưng `VERIFIED_CLOSED` yêu cầu **số expected keys đã accounting, rule results đã tái kiểm, consumer đã reconcile và historical SLA breach đã ghi**. Không đóng alert chỉ vì giá trị metric mới đã giảm sau khi denominator đổi.

### 17.7. Cảnh báo của chính hệ giám sát

Hãy có tín hiệu độc lập khi:

```text
expected_window_exists = true
last_metric_ingest_age > allowed_delay
OR last_manifest_seen_age > source_schedule_allowance
OR expected_check_inventory_not_created
OR evidence_verification_worker_stopped
```

Nếu collector dừng hoàn toàn, “0 quality failures” là **không có dữ liệu**, không phải service khỏe. Một cơ chế heartbeats được cùng collector phát có thể cũng ngừng khi collector ngừng; dùng scheduler/source-of-truth ngoài collector để phát hiện thiếu.

### 17.8. False positives của cảnh báo

Khi quy tắc alert đổi ngưỡng:

- Đánh giá trên các historical windows có cohorts/definition versions tương thích.
- So TP/FP/FN/TN theo incident/ground truth được owner review.
- Giữ exceptions hợp lệ: holiday, planned maintenance, source zero-volume có manifest.
- Không chỉ đo precision trên alerts đã phát: cần xem missed incidents.
- Không tự “chữa” false alarms bằng chuyển U→N/A hoặc loại source gặp lỗi ra khỏi denominator.

Monitoring alert cũng là **một bộ quy tắc cần kiểm thử chất lượng** chứ không miễn khỏi data profiling, edge cases và regression tests.

## 18. Runbook: điều tra từ một con số trên dashboard tới bằng chứng gốc

### 18.1. Tình huống thực hành từ fixture RUN1

Dashboard của window W09 cho thấy:

```text
source arrival: 8/10 = 80%
parse success on arrived logical events: 7/8 = 87.5%
rule decision coverage on applicable instances: 4/6 ≈ 66.67%
pass share among decided: 3/4 = 75%
verified FAIL: E03
U due to reference readiness: E05
verified N/A: E06
missing rule result: E07
raw E03 duplicate delivery: D03 and D09
```

**Tất cả những tín hiệu trên có thể cùng đúng**, không có gì mâu thuẫn. Nếu chỉ báo cáo “FAIL count = 1”, người quản trị sẽ không biết E09/E10 mất, E08 parse sai, E07 không được kiểm và E05 đang chờ reference.

### 18.2. Bước A — Xác minh điểm đo còn mới và đúng nghĩa

1. Xác định `metric_id` và `definition_version`; đọc numerator/denominator, không chỉ một phần trăm.
2. Kiểm `tenant,source,window_id,rule_id,rule_version,as_of_cutoff`.
3. Đọc `calculated_at` và `last_metric_ingested_at`; xác định metric có stale hay không.
4. Kiểm source/manifest sealed, keyspace verified, snapshot/checkpoint.
5. So các revision của metric cùng scope; tránh xem revision cũ sau backfill.
6. Chỉ so với baseline có cùng ngữ nghĩa/cohort, không trộn populations.

Nếu `metric_definition_version` hoặc denominator đổi so với hôm qua, không vội kết luận data quality tăng/giảm. Cần restatement hoặc phân tích mix/coverage shift.

### 18.3. Bước B — Truy theo expected source keys

1. Từ source manifest lấy expected events E01–E10.
2. Từ raw receipts nhóm theo `tenant,source,event_id`; thấy E01–E08 đến, E03 lặp.
3. Anti-join expected→raw xác định E09/E10 thiếu; nếu manifest sealed/verified và quá cutoff thì confirmed source completeness issue.
4. Xác minh E08 có raw evidence và parse error `INVALID_JSON`, không gán parse PASS.
5. Kiểm có unexpected deliveries ngoài manifest; count equality không đủ.
6. Lưu query/result/evidence refs, tránh đưa raw payload nhạy cảm vào incident message.

### 18.4. Bước C — Truy theo expected rule instances

1. Chọn **bảy parsed events** cho rule example; xác minh vì sao E08/E09/E10 không tạo expected check ở lớp sau parse.
2. Đọc rule catalog `CUSTOMER_REFERENCE_EXISTS/v1` và applicability.
3. LEFT JOIN expected checks→attempts→current results→evidence catalog.
4. E01/E02/E04 PASS, E03 FAIL có proof, E05 U do reference, E06 N/A với subtype proof, E07 M.
5. Với E07, kiểm `ATT-E07 TIMEOUT`, worker retry/reconciliation; không tạo verdict FAIL giả.
6. Với E05, kiểm reference coverage và pending age; lên lịch recheck thay vì mặc định customer không tồn tại.
7. Với E03, dùng reference snapshot/effective time để xác minh violation thật; không chỉ nhìn `JOIN NULL`.

### 18.5. Bước D — Phân tuyến, xử lý và kiểm tác động

| Nhóm vấn đề | Hành động | Bằng chứng đóng |
| --- | --- | --- |
| Source E09/E10 thiếu | Producer replay/đối soát source ranges. | Expected IDs có receipt hoặc business exclusion có approval; SLA history giữ lại. |
| E08 parse lỗi | Sửa serializer/transform và version schema. | Raw revision mới parse được, rule re-evaluation có evidence. |
| E03 verified FAIL | Quarantine/review source business record. | Corrected source or approved waiver, rule decision revision. |
| E05 U | Reference owner chốt snapshot/keyspace đúng event time. | Rule recheck P/F, pending closed có proof. |
| E07 MISSING | Rule engine retry, đọc ledger để tránh commit lặp. | Verified decision persisted, idempotent evidence link. |
| Duplicate D09 | Kiểm dedup và current projection. | Một logical effect, raw audit giữ hai deliveries. |
| Consumer stale | Replay outbox/version guard. | Applied version/checkpoint và materialized totals đúng. |

Không dùng một thao tác “rerun all” mà không pin source/rule/reference versions và không kiểm idempotency. Khi dữ liệu đã publish sai, cần impact analysis theo partitions/windows/consumers và runbook backfill/reconciliation.

### 18.6. Bước E — Recompute metric và kiểm lịch sử

Sau sửa:

1. Rebuild expected/observed/current decision counts cho cùng source snapshot hoặc tạo snapshot/version mới có audit.
2. Tạo metric revision mới; **không xóa metric revision trước**.
3. Kiểm rule decision versions, source correction provenance và reprocessing checkpoint.
4. Đối soát downstream; nếu lỗi đã tác động báo cáo, rebuild partitions/aggregates liên quan.
5. Giữ historical freshness/timeliness SLA violations dù current completeness tăng.
6. Tính measurement coverage/P/F/U/M sau sửa, không tự đổi sample size/cohort.
7. Chỉ đóng incident nếu owner chấp nhận residual U/M, có chứng cứ recheck và lịch giám sát hậu sửa.

### 18.7. Mẫu ghi incident evidence-first

```yaml
incident_id: "INC-DQ-RUN1-W09"
service: "DATA_QUALITY"
state: "INVESTIGATING"
tenant_id: "T1"
source_system: "SALES_A"
window_id: "W09"
source_manifest_id: "producer-verified-manifest-M1"
source_checkpoint: "topic-08-offset-300"
observations:
  expected_logical_events: 10
  arrived_logical_events: 8
  parseable_logical_events: 7
  duplicate_deliveries: 1
  expected_rule_instances: 7
  verified_pass: 3
  verified_fail: 1
  insufficient_data: 1
  verified_not_applicable: 1
  missing_rule_results: 1
evidence:
  missing_source_keys_ref: "restricted:E09-E10"
  parse_failure_ref: "restricted:E08"
  rule_failure_ref: "EV-E03"
  reference_pending_ref: "EV-E05"
  timeout_trace_ref: "trace-E07"
owners:
  source: "sales-ingestion"
  parser: "sales-schema-steward"
  reference: "customer-registry"
  evaluator: "dq-platform"
next_action: "reconcile source and rerun missing checks"
closure_requirements:
  - "expected key coverage accounted"
  - "mandatory U/M reviewed or resolved"
  - "consumers reconciled to authoritative decisions"
  - "historical SLA breaches and RCA retained"
```

Các `restricted:...` và `EV-E03` là **định danh minh họa**; không thay cho artifacts thật. Incident nên lưu references có phân quyền và hash chứng cứ khi có, không chứa toàn bộ source payload.

### 18.8. Các anti-pattern trong giám sát chất lượng

| Sai lầm | Hệ quả | Biện pháp |
| --- | --- | --- |
| Chỉ nhìn `job_status=SUCCEEDED`. | Không thấy data FAIL, U hoặc missing source. | Ba tầng source/execution/DQ và evidence. |
| `COUNT(FAIL)=0` trên bảng kết quả rỗng. | Worker hoặc nguồn dừng làm dashboard xanh giả. | Expected inventory + stale metric alerts. |
| Tính denominator từ rows đã PASS. | Tỷ lệ luôn 100%. | Expected manifests/expected rule instances độc lập. |
| U bị gộp vào FAIL hoặc N/A. | Chẩn đoán sai và report misleading. | Taxonomy tách 4 outcomes + M. |
| Đếm retries thành nhiều FAIL. | Inflated errors/alert storm. | Idempotent decision keys, attempts metric riêng. |
| Tính average của percentages từ tenants. | Kết quả tổng không đúng mẫu số. | Cộng numerator/denominator cùng grain. |
| Logs INFO bị sample nhưng dùng làm counts. | Mất 90% events mà không biết. | Ledger/manifest accounting, log sampling chỉ chẩn đoán. |
| Metric labels chứa event/customer IDs. | Cardinality explosion và PII leak. | Low-cardinality labels, chi tiết trong evidence store. |
| Lưu hash không có artifact/version. | Không chứng minh được input ban đầu. | Verified evidence locator+digest+retention. |
| Dùng max event time để chứng minh full source. | Bỏ sót key ranges/partitions. | Producer manifest/checkpoint. |
| Dùng latest reference cho lịch sử. | Bị false FAIL/PASS khi CDC sửa. | As-of snapshot và reference completeness. |
| Xóa metric/decision cũ khi sửa. | Mất audit và lịch sử SLA. | Append revision/supersedes. |
| Chỉ thấy outbox dispatched là consumer đã áp. | Downstream vẫn stale. | Applied version/checkpoint reconciliation. |
| Cho alert closed khi source count vừa đủ. | Missing keys có thể được bù bằng extra keys. | Set equality/sequence/manifest proof. |
| Không theo dõi chính metrics pipeline. | Dashboard im lặng bị xem là tốt. | Independent expected-heartbeat/ingest lag. |

### 18.9. Kiểm việc khắc phục có thực sự thành công

Một incident chỉ được xem là đã giải quyết về mặt data khi:

- Expected raw/source/partition scope được accounting với bằng chứng.
- Rule instances bắt buộc có P/F tin dùng, verified N/A hoặc U/M còn lại được xử lý theo policy.
- Các FAIL thật được sửa ở nguồn/transform hoặc có documented risk acceptance; không tự làm giả PASS.
- Reference/contract versions của kết quả khớp run, mọi evidence refs cần giữ vẫn truy xuất được.
- Publish/consumer checkpoints và derived aggregates đã reconcile.
- Metric revisions, outage durations và historical SLA breaches được bảo toàn.
- RCA có root cause, owner, regression tests và observation window.

Không yêu cầu mọi FAIL biến mất **bằng mọi giá**: có những bản ghi lỗi thật cần giữ quarantine/ticket. Mục tiêu là **biết chính xác chất lượng đến đâu, chưa biết gì và hành động nào đã hoàn tất**, chứ không chỉ làm dashboard có màu xanh.

## 19. Bài thực hành có đáp án

### Bài 1 — Tách metric, log và evidence

Một dashboard có `dq_fail_count=10`; log ghi `RULE_EVALUATION_FINISHED`; evidence lưu source snapshot/rule ID/version. Hãy giải thích vai trò riêng của ba thứ.

**Đáp án:** Metric `dq_fail_count=10` cho biết có **10 đơn vị FAIL trên một scope/time/grain** nhưng muốn hiểu tỷ lệ phải biết denominator và định nghĩa. Log ghi **lần thực thi nào** tạo kết quả, thời gian và reason, giúp tìm lỗi hệ thống. Evidence liên kết **input/rule/reference/snapshot/đầu ra** để độc lập xác minh đúng/sai. Không dùng log một dòng `"PASS"` thay evidence hay dùng `COUNT(error logs)` làm definitive event count khi logs có sampling/retry.

### Bài 2 — Tính source arrival và parse coverage

Source kỳ vọng 1.200 logical documents, nhận 1.160, parse được 1.120.

**Đáp án:**

```text
source_arrival_coverage = 1160/1200 ≈ 96.67%
missing_source_documents = 1200-1160 = 40
parse_success_among_arrived = 1120/1160 ≈ 96.55%
unparseable_received_documents = 1160-1120 = 40
```

Không gộp `40 missing source` và `40 parse failures` thành một lỗi duy nhất; source đã gửi parse failure nhưng chưa gửi missing source. Muốn tính parse success trên toàn expected source, `1120/1200≈93,33%` là **end-to-end usable-arrival share**, không phải parse success **trong những tài liệu đã nhận**.

### Bài 3 — Phân hoạch rule result

Trong 1.120 expected rule instances đã chọn: PASS 800, FAIL 100, U 40, verified N/A 160, MISSING 20.

**Đáp án:** `800+100+40+160+20=1120`. Applicable denominator theo contract minh họa = `1120-160=960`. Decision coverage = `900/960=93,75%`; pass share among decided = `800/900≈88,89%`. 20 MISSING không phải DQ FAIL; 40 U cần reference/source readiness; 160 N/A phải có applicability proof. Không tuyên bố tất cả 1.200 source documents đạt 88,89%.

### Bài 4 — Bảy rule instances từ fixture SQL

Fixture RUN1 có E01–E07 parse được. E03 FAIL, E05 U, E06 N/A, E07 timeout, còn lại PASS.

**Đáp án:** `expected=7, P=3, F=1, U=1, NA=1, M=1`; applicable=6; `decision_coverage=4/6≈66,67%` và `pass_share_among_decided=3/4=75%`. Timeout E07 không có row DQ result, nhưng phải có row `expected_checks` để LEFT JOIN thành MISSING_RESULT.

### Bài 5 — Retry làm raw count tăng nhưng event không tăng

Raw receipts gồm D01–D08 nhận E01–E08, thêm D09 nhận lại E03 cùng payload hash.

**Đáp án:** `raw_delivery_count=9`, `distinct_logical_event_count=8`. E03 retry có thể đúng theo at-least-once transport, **không** nhân số expected events hoặc rule FAIL. Khi cùng event ID có payload hash khác, cần phân biệt correction hợp lệ và conflict; không tự loại một bản chỉ dựa ID.

### Bài 6 — Một nguồn mất hẳn không hiện trong bảng results

Hệ thống chỉ tạo dashboard `COUNT(*) GROUP BY source` trên bảng đã nhận. `SALES_B` không gửi bất cứ record nào nhưng vẫn phải gửi theo lịch.

**Đáp án:** cần `expected_source_windows/partitions` từ scheduler hoặc producer manifest độc lập rồi LEFT JOIN observed receipts. Khi source chưa chốt, metric completeness có thể U/provisional; sau deadline và manifest đã xác minh, kết luận thiếu là source completeness FAIL. **Không** xem `SALES_B` biến khỏi dashboard là không có lỗi.

### Bài 7 — U khác MISSING_RESULT

E05 có result `INSUFFICIENT_DATA` vì reference watermark chỉ tới 09:40 trong khi event 09:55; E07 timeout, chưa ghi result.

**Đáp án:** E05 có **quality outcome U** đã được rule tính, reason `REFERENCE_NOT_READY` và pending recheck. E07 là **execution/collection MISSING_RESULT**, phải điều tra worker/timeout và đọc ledger nếu commit không chắc. Không gán FAIL cho cả hai; reference delivery SLA có thể FAIL **riêng** khi quá hạn.

### Bài 8 — N/A chỉ khi có bằng chứng

Rule customer existence áp cho SALE; E06 type=HEARTBEAT đã xác minh. E11 không có event_type vì dữ liệu bị hỏng.

**Đáp án:** E06 có thể verified N/A, nhưng E11 cần phân loại validity của discriminator và **U** cho rule phụ thuộc; nếu worker không chạy thì M. N/A không phải giá trị mặc định để bỏ những bản ghi khó xử lý.

### Bài 9 — Metric ratio của hai tenants

Tenant A PASS 9/10, B PASS 100/200.

**Đáp án:** simple mean=(90%+50%)/2=70% không phải tỷ lệ toàn bộ; weighted by denominator = `(9+100)/(10+200)=109/210≈51,90%`. Khi so giữa periods, còn phải kiểm cohorts/versions và weights thay đổi.

### Bài 10 — Hai tập khóa cùng số lượng

Manifest expected `{E1,E2,E3,E4}`; curated `{E1,E2,E3,EXTRA}`. KPI chỉ so count=4 và kết luận PASS.

**Đáp án:** count equality quá yếu. `expected_minus_observed={E4}`, `observed_minus_expected={EXTRA}`. Dùng `EXCEPT` hai chiều/anti-join theo composite key và source manifest đã chốt; metric completeness/integrity phải báo lỗi dù tổng counts bằng nhau.

### Bài 11 — Latency thấp vì nguồn thiếu

Chỉ có 7 records parse được, tất cả ingest trong 100 ms. Nguồn kỳ vọng 10 logical events, 2 missing và 1 parse FAIL.

**Đáp án:** p95 latency trên 7 parsed records có thể thấp và đúng, nhưng **không đo** missing events hay parse failure. Dashboard cần sample count, source arrival `8/10=80%`, parse among arrived `7/8=87,5%` và SLA completeness. Không dùng p95 nhanh để che missing expected population.

### Bài 12 — Không để PII thành metric labels

Kỹ sư đề xuất metric `dq_rule_fail_total{customer_id="C1001",tax_id="..."}` để truy log.

**Đáp án:** sai vì high cardinality, rủi ro PII và chi phí. Dùng low-cardinality labels như `rule_id,source,region,severity,outcome`; row/event detail đi vào restricted evidence/structured log với ACL và retention. Metric hiển thị số FAIL, không phải danh sách khách hàng.

### Bài 13 — Hash và evidence

Một evidence row có `sealed=true`, `sha256="abc"` nhưng object lưu tại locator không đọc được và digest không được kiểm.

**Đáp án:** không đủ bằng chứng. Hash phải có thuật toán, canonical byte representation, locator truy xuất được, digest thực và provenance/ACL. `sealed` phải từ workflow được kiểm soát; một boolean tự khai không chứng minh artifact đúng hoặc chưa từng bị sửa. Khi không còn evidence, kết quả P/F chưa đủ được tin theo policy → collector báo untrusted/missing, tạo incident/recheck.

### Bài 14 — Source window có timestamp mới nhưng thiếu một partition

Nguồn kỳ vọng p00–p03. p03 đã gửi event 10:00 nhưng p02 chưa có; `MAX(event_at)=10:00`.

**Đáp án:** MAX timestamp **không** chứng minh đủ keyspace. Dùng partition manifest, expected offsets/key ranges và source owner seal. Theo dõi p02 missing/pending, không auto PASS chỉ vì global watermark hay max đã tiến. Nếu contract cho phép late corrections, phải có metric revisions/reconciliation sau chốt.

### Bài 15 — Java collector với version không khớp

`Expected(E01)` ghi rule v1, payload hash H1 và reference R1. `Decision(E01)` báo PASS nhưng dùng payload H0 hoặc reference R0.

**Đáp án:** `STALE_RESULT`, không verified PASS dù `evidenceSealed=true`. Cần đánh giá lại với đúng input/rule/reference context. Trong một summary partition, stale phải được accounted như **untrusted/missing class** kèm reason riêng; không gộp thẳng vào DQ FAIL.

### Bài 16 — Metric correction sau late data

Window đã phát revision 1 với arrival coverage 8/10 lúc 10:35. E09 đến 11:05; hệ cho phép cập nhật lịch sử.

**Đáp án:** ghi metric revision 2 `9/10=90%` với `as_of=11:05`, giữ revision 1 và lineage. Nếu E09 đến quá SLA, historical timeliness FAIL/violation vẫn được giữ. Không xóa revision cũ hoặc biến một dữ liệu trễ thành “không hề có sự cố”.

### Bài 17 — Giám sát chính hệ thống giám sát

Dashboard không có điểm metric mới trong 6 giờ nhưng điểm cuối `quality_fail_count=0`. Worker có thể đã dừng.

**Đáp án:** cần independent expected metric schedule/heartbeat, `last_metric_ingested_at`, `last_successful_evaluation_at`, source/window inventory và alert về **metric pipeline stale**. Không hiển thị 0 như kết luận “không có lỗi”; phân biệt `NO_DATA`, `NOT_APPLICABLE` và verified zero.

### Bài 18 — Case tổng hợp: thiết kế hệ thu thập tín hiệu DATA_QUALITY

Một tổ chức xử lý đơn hàng theo batch mỗi đêm và streaming trong ngày. Có kiểm trường bắt buộc, mã tham chiếu khách hàng, số tiền, duplicate và timeliness. Source có CDC trễ, worker retry, một phần records được quarantine và downstream nhận revisions bất đồng bộ. Hãy thiết kế kiến trúc, metrics, logs, evidence, SQL controls, cảnh báo và quy trình đóng sự cố.

**Đáp án gợi ý theo trình tự:**

1. **Chốt contract và grain:** source window/partition, raw delivery, logical event, rule instance, attempt, decision version, consumer; namespace tenant/source và event time/business time.
2. **Source manifests:** lấy expected keys/ranges/counts/checkpoints độc lập; theo dõi sealed/readiness, phát hiện nguồn vắng hoàn toàn.
3. **Rule inventory:** sinh expected checks từ catalog versioned, giữ applicability TRUE/FALSE/UNKNOWN, kiểm rule catalog coverage.
4. **Kết quả DQ:** lưu PASS/FAIL/U/N/A có reason/evidence; execution/collection MISSING/STALE là trục riêng.
5. **Logs/traces:** correlate run/attempt/trace, source checkpoint, error class, retry; không log PII/traces sample làm nguồn đếm tổng.
6. **Evidence:** source snapshot, payload hash, rule/threshold/reference versions, query code digest, proof manifest/row result, sealed artifact với ACL/retention.
7. **Data model:** PostgreSQL expected source, receipts, expected checks, attempts, current decisions + append-only ledger, evidence catalog, metric revisions/outbox.
8. **SQL controls:** expected-vs-observed LEFT JOIN, anti-join hai chiều, distinct logical keys, conflict hash, parse/accounting, P/F/U/N/A/M partition, freshness/lag có sample count.
9. **KPI:** arrival, parse, decision coverage, confirmed fails, reference U backlog, missing results, data timeliness, consumer applied versions; giữ numerator/denominator/grain/definition version.
10. **Java collector:** kiểm key/rule/payload/reference, evidence sealed và applicability; từ chối duplicate current decisions, không đếm attempts như rule instances.
11. **Monitoring output:** low-cardinality counters/gauges/histograms; chi tiết record chỉ trong restricted ledger/log, kiểm cả metrics pipeline stale/cost.
12. **Alert & runbook:** route source gap, parser, verified FAIL, reference pending, evaluator timeout, consumer lag cho owners riêng với SLA/impact.
13. **Correction/replay:** pin source/rule/reference versions, idempotent ledger/outbox/inbox; late data tạo metric/decision revisions, không xóa historical SLA breaches.
14. **Closure:** reconcile expected partitions/events, mandatory outcomes và consumers; giữ RCA/approvals, regression tests, monitoring hậu sửa và residual risk.

**Kết luận của bài tập:** một hệ thống chỉ thu logs hoặc phát ra biểu đồ đẹp chưa giám sát được dữ liệu. Nó phải chứng minh **nguồn nào được kỳ vọng, phép kiểm nào thực sự chạy, kết quả nào được tin, căn cứ nằm ở đâu, và downstream đã nhận bản nào**.

## 20. Checklist triển khai và ghi nhớ

### 20.1. Khi định nghĩa phép đo

- [ ] Có **expected source/partition manifest độc lập**, source checkpoint, sealed cutoff và owner.
- [ ] Đã xác định grain: delivery, logical event, rule instance, attempt, current decision hay consumer receipt.
- [ ] Mỗi KPI có `metric_id, definition_version, window, timezone, as_of_cutoff, numerator, denominator, unit`.
- [ ] Phân biệt `event_at, ingested_at, evaluated_at, published_at` và thời điểm consumer apply.
- [ ] Rule ID/version và source/schema/reference snapshot/threshold version được pin.
- [ ] Tỷ lệ trên mẫu số 0 được biểu diễn **not defined/không đủ scope**, không mặc định 100%.
- [ ] Không lấy `COUNT(observed)` làm expected denominator cho completeness.
- [ ] Không dùng `MAX(timestamp)` hoặc heartbeat một mình làm bằng chứng nguồn đầy đủ.
- [ ] Dashboard không bình quân percentages từ cohorts khác mẫu số; gộp counts có cùng grain.
- [ ] Có metrics cho sáu chiều: completeness, validity, accuracy, consistency, uniqueness, timeliness.
- [ ] Metric quality được hiển thị cùng **measurement coverage và readiness**, không chỉ pass rate.

### 20.2. Khi thu rule results và logs

- [ ] Có inventory expected checks từ rule catalog; worker timeout không làm kết quả biến mất.
- [ ] **PASS/FAIL/U/N/A** là outcomes của phép đo, **MISSING/STALE** là trạng thái collection/execution riêng.
- [ ] N/A phải có applicability proof; U phải có reason, owner và recheck trigger/deadline.
- [ ] PASS/FAIL cần evidence đủ, rule/payload/reference versions khớp; không dùng old decision.
- [ ] Attempts/retries được theo dõi riêng, không đếm lặp logical decisions và source events.
- [ ] Structured logs chứa event name, run/attempt/trace ID, error class, duration và correlation.
- [ ] Logs được phân mức phù hợp; record-level DQ FAIL không nhất thiết là hệ thống ERROR.
- [ ] DEBUG/INFO sampling không làm mất source/rule authoritative counts.
- [ ] Không đưa event ID/customer ID/tax ID/hash payload vào metric labels.
- [ ] Giám sát chính log pipeline, trace sampling và metric ingestion lag.

### 20.3. Khi lưu bằng chứng và công bố metrics

- [ ] Evidence trả lời được scope, input, rule, version, as-of, result và lineage.
- [ ] Source manifest, rule code/SQL digest, payload/reference snapshot, proof/decision được liên kết.
- [ ] Artifact digest được kiểm trên canonical bytes; `sealed=true` có workflow đáng tin.
- [ ] Evidence có ACL, retention, audit access, kiểm thông tin nhạy cảm và quyền erasure.
- [ ] Một correction tạo evidence/decision **version mới**, không xóa lịch sử.
- [ ] Metric snapshots giữ numerator/denominator, definition version, revision và calculated_at.
- [ ] Nếu late data đến, current completeness có thể tăng nhưng historical SLA breach vẫn được lưu.
- [ ] Decision/outbox/metric writer có idempotency và transaction/CAS/version guard.
- [ ] Consumer được đối soát **applied version/checkpoint**, không chỉ outbox-dispatched.
- [ ] Lưu source/truth evidence độc lập trước khi khẳng định accuracy; bản sao giống nhau không đủ.

### 20.4. Khi cảnh báo và vận hành

- [ ] Có SLI/SLO minh bạch với sample count, source readiness và threshold version.
- [ ] Cảnh báo theo đúng chủ sở hữu: producer, parser, reference, rule engine, DQ steward, consumer.
- [ ] Nguồn vắng hoàn toàn, rule execution missing và monitoring stale có cảnh báo độc lập.
- [ ] Fast/long windows, business calendar và minimum sample được chọn theo rủi ro.
- [ ] Cảnh báo có owner, impact, evidence ref, runbook, deadline và correlation/incident dedup.
- [ ] Runbook kiểm numerator/denominator/source snapshot trước khi tin biểu đồ.
- [ ] Khi remediation, kiểm source sets hai chiều và re-evaluate trên full expected scope.
- [ ] Metric/decision revisions, outbox replay và consumer aggregates được reconciliation.
- [ ] Incident closure đòi evidence + source/measurement/consumer accounting, không chỉ job xanh.
- [ ] Có regression tests cho late events, duplicate delivery, reference readiness, timeout và evidence loss.
- [ ] Định kỳ rà lại FP/FN của alert/rule từ ground-truth sample có kiểm soát.

### 20.5. Những nguyên tắc cuối cùng

1. **Đếm đúng mẫu số trước khi đánh giá tỷ lệ.** Expected source keys, expected rule instances và consumer receipts là những tập khác nhau. Một source không đến hoàn toàn không được biến mất khỏi dashboard.
2. **Metrics trả lời “bao nhiêu”, logs/traces trả lời “đã xảy ra điều gì”, evidence trả lời “dựa trên chứng cứ nào”.** Không thay ba loại này cho nhau; log job success không chứng minh dữ liệu đúng.
3. **Giữ riêng P/F/U/N/A và MISSING/STALE.** Khi reference chưa chốt, không kết luận FAIL bừa; khi rule worker timeout, không báo PASS giả; khi một rule không áp dụng, phải có proof.
4. **Version hóa mọi thứ có thể làm đổi kết luận.** Rule, metric definition, source manifest, reference snapshot, decision, evidence, cutoff và consumer applied state phải có lineage; sửa hồi tố không xóa audit và SLA history.
5. **Giám sát phải giám sát cả khả năng quan sát của chính nó.** Zero alerts từ pipeline ngừng chạy có thể là blind spot. Theo dõi source completeness, freshness của metrics/logs, evidence integrity và downstream reconciliation.
6. **Bảo vệ dữ liệu nhưng vẫn đủ khả năng giải thích.** Sử dụng hash có kiểm chứng, locator có quyền, retention theo policy và low-cardinality metrics; không thu tràn lan PII dưới danh nghĩa “bằng chứng đầy đủ”.
7. Với **DATA_QUALITY**, kết hợp data profiling, PostgreSQL, Java 17, rule catalog, source manifests, decision ledger, giám sát pipeline và runbook để đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** trên dữ liệu thực, với bằng chứng đủ tin cậy và có thể tái lập.
