# Phân biệt kiểm thử chất lượng và quan sát dữ liệu vận hành

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **kiểm thử chất lượng dữ liệu** (*data quality testing*) với **quan sát dữ liệu vận hành** (*data observability*), chỉ ra điểm giao nhau nhưng không coi chúng là một công cụ hay một chỉ số.
2. Giải thích vì sao một pipeline có **bộ test xanh, job SUCCESS, không có record FAIL** vẫn có thể tạo data product **thiếu dữ liệu, không kịp thời, không đáng tin hoặc chưa được đánh giá hết**.
3. Thiết kế **kỳ vọng tĩnh và động**: quy tắc/hợp đồng được phê duyệt, expected source manifest, bộ golden regression, độ bao phủ kiểm tra, độ tươi, số lượng, phân bố, schema, lineage, tính sẵn có và tiến độ xử lý.
4. Thiết lập các **SLI/SLO**, cảnh báo và cổng phát hành gắn với **grain, source population, cutoff, đơn vị, owners, bằng chứng và chính sách nghiệp vụ**.
5. Phân biệt **lỗi dữ liệu nguồn, lỗi parser/validator, lỗi hạ tầng, thiếu nguồn, reference chưa chốt, sự kiện đến muộn và vấn đề của chính hệ thống giám sát**.
6. Dùng **PostgreSQL** xây một ví dụ ba ngày có source manifest độc lập, delivery attempts, kết quả DQ và telemetry; đối soát đầy đủ, phát hiện missing/duplicate và tình huống **0 FAIL trên phần đã kiểm nhưng vẫn có 42 records chưa có kết luận**.
7. Dùng **Java 17+** minh họa cách tổng hợp chỉ số theo distinct source identity, giữ attempts và phân loại trạng thái vận hành có thể kiểm toán.
8. Thiết kế dashboard, cảnh báo có hành động, runbook phản ứng sự cố, kiểm thử tính đúng của monitoring và vòng phản hồi từ production incident về test suite.
9. Nêu những giới hạn về **trôi phân bố, thống kê mẫu, mùa vụ, privacy, retention, scope và độ tin cậy của telemetry**, tránh phóng đại một biểu đồ đẹp thành chứng nhận chất lượng tuyệt đối.

**Bối cảnh:** Đây là bài tự chứa của chương **Giám sát chất lượng**, module **DATA_QUALITY**. Module đánh giá chất lượng dữ liệu theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, kết hợp data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát bằng **SQL/Java**. Trọng tâm của bài này là câu hỏi **“Đã kiểm thử đúng” khác gì “Đang quan sát đúng dữ liệu production”**.

> **Nguyên tắc chính:** *Test* kiểm một **khẳng định có kỳ vọng** trong phạm vi xác định; *observability* giúp nhận biết và điều tra **trạng thái đang diễn ra** của dữ liệu cùng quá trình sản xuất/vận chuyển/kiểm tra nó. **Test xanh không chứng minh mọi nguồn đã đến. Dashboard xanh không chứng minh mọi quy tắc đã chạy.** Hai năng lực phải nối với nhau bằng cùng định danh nguồn, rule, phiên bản, thời gian và bằng chứng.

## 1. Tình huống mở đầu: test xanh, pipeline chạy, nhưng dữ liệu đã thiếu

Một data product `orders_daily` tổng hợp đơn hàng từ upstream. Các yêu cầu giả định:

- Producer có **manifest chốt** rằng mỗi ngày có **100 source order IDs** cần được nhận và đánh giá.
- Mỗi order, sau khi nhận, được chạy các quy tắc bắt buộc gồm schema/field/reference, có một **kết quả conclusive PASS hoặc FAIL** khi dữ liệu và reference đủ.
- Chỉ phát hành data product FINAL sau khi **source completeness, coverage của required rules, quality gates và evidence** đều đạt.
- Ứng dụng có bộ **unit/golden regression tests** cho validator; build mới nhất vẫn có các test này **PASS**.

Trong ba ngày liên tiếp, xảy ra:

| Ngày nguồn (UTC) | Expected source IDs | Distinct captured | Conclusive DQ | PASS / FAIL đã kết luận | Ghi chú |
| --- | ---: | ---: | ---: | --- | --- |
| 07/12/2026 | 100 | 100 | 100 | 100 PASS / 0 FAIL | Đầy đủ trong ví dụ |
| 08/12/2026 | 100 | 100 | 100 | 98 PASS / 2 FAIL | Nguồn có lỗi đã xác nhận |
| 09/12/2026 | 100 | **60** | **58** | **58 PASS / 0 FAIL** | 40 chưa đến, 2 đã đến nhưng chưa có kết luận |

Ngày 09/12 có thêm **một lần delivery retry** cho một source record đã nhận; hệ ingestion báo **61 attempts** nhưng chỉ có **60 distinct records**. Đáng chú ý:

```text
CI quality unit/regression tests:                PASS
Streaming consumer heartbeat:                   HEALTHY
Parser fatal errors among captured payloads:    0
Confirmed DQ failures on 09/12:                 0
Observed conclusive pass rate:                 58/58 = 100%

BUT:
Source coverage:                               60/100 = 60%
End-to-end conclusive validation coverage:     58/100 = 58%
Unaccounted for conclusive DQ:                  42 source IDs
  - 40 never captured
  - 2 captured but unready/error
Duplicate delivery attempts:                   1 extra attempt
Final release eligibility:                     INDETERMINATE/BLOCKED
```

Nếu dashboard chỉ hiển thị **“0 failed records”** và **“100% PASS among evaluated”**, người vận hành dễ tưởng pipeline an toàn. Thực ra data product còn **42/100 source IDs chưa có DQ verdict**, dù **không** được kết luận cả 42 là dữ liệu nguồn sai.

### 1.1. Test có thể trả lời câu hỏi nào?

Một test trên fixture:

```java
// Dạng minh họa: unit test cho rule.
assertEquals(
    "FAIL",
    evaluateCustomerRequired(null)
);
```

Kiểm rằng **rule CUSTOMER_REQUIRED xử lý NULL đúng trong tình huống test**, không tự kiểm liệu **40 source messages** của ngày 09/12 đã bao giờ được nhận, hay producer có ngừng gửi dữ liệu.

### 1.2. Observability có thể phát hiện gì?

Các tín hiệu production đáng quan sát:

- Manifest nguồn expected 100 nhưng raw capture mới 60.
- Delivery attempts=61, distinct=60: có retry, **không phải 61 đơn hàng**.
- Conclusive DQ=58, tức **hai records đã đến nhưng chưa đánh giá xong**.
- Latest source event, raw ingest, validator completion, sink commit và publication có những **độ trễ khác nhau**.
- Data product FINAL có đang được phát hành dù còn thiếu nguồn hoặc required gates chưa conclusive?

Observability đưa ra **bằng chứng về triệu chứng và phạm vi**, chưa tự biết gốc lỗi nằm ở producer, broker, parser, reference service hay checkpoint. Cần điều tra theo lineage và telemetry.

### 1.3. Không gọi 0 FAIL là đạt chất lượng

Trên ngày 09/12:

\[
\text{Observed pass rate}
 =\frac{58}{58}=100\%.
\]

Nhưng:

\[
\text{Conclusive DQ coverage}
 =\frac{58}{100}=58\%.
\]

**Hai công thức không đối lập**: một cái đo outcome trên **phần đã kiểm**, một cái đo **độ bao phủ với population kỳ vọng**. Không được suy 100% nguồn hợp lệ khi chỉ 58% nguồn có kết luận.

## 2. Hai khái niệm: kiểm thử và quan sát

### 2.1. Kiểm thử chất lượng dữ liệu (*Data Quality Testing*)

Kiểm thử xây một **assertion** có điều kiện đạt/trượt cụ thể, chạy trong một **scope** biết trước và so với **expected outcome**, chẳng hạn:

- Dùng golden snapshot chứng minh bản Java validator mới vẫn bắt lỗi `customer_id=NULL`.
- Dùng SQL assertions chứng minh `order_id` không trùng ở một batch đã chốt.
- Dùng property-based tests thử giá trị âm/NULL/overflow.
- Dùng contract test kiểm column types, nullability và accepted domain.
- Dùng integration test kiểm nguồn tham chiếu bị mất phải cho `REFERENCE_NOT_READY`, không tự PASS.

Đầu ra thường là **PASS/FAIL/SKIP có lý do**, diff cụ thể và artifact của **một run**. Test có thể chạy trong CI, trước merge, trước deploy, theo lịch hoặc như một cổng trong pipeline production.

**Điều cần nhớ:** Test không phải lúc nào chỉ chạy ở môi trường giả lập. **Data quality checks trên production chính là phép kiểm thử khẳng định trên dữ liệu thực**. Chúng trở thành **tín hiệu đầu vào cho observability** khi được lưu theo thời gian, phạm vi và bằng chứng.

### 2.2. Quan sát dữ liệu vận hành (*Data Observability*)

Quan sát dữ liệu là khả năng **thu thập, liên kết, giải thích và hành động dựa trên bằng chứng** về trạng thái dữ liệu/pipeline trong thời gian hoạt động:

- Dữ liệu **có đến đủ**, đúng partitions và thời gian không?
- Dữ liệu đến **muộn** do producer hay validator?
- **Volume, schema, phân bố, null rate, uniqueness, reference match** có thay đổi?
- Rule nào **đã chạy, chưa chạy, bị lỗi hoặc thiếu evidence**?
- Cần liên hệ **owner** nào, lỗi ảnh hưởng **data product/downstream consumer** nào?
- Hệ giám sát có đang **nhận telemetry đầy đủ** hay chính monitor đã ngừng hoạt động?

Observability bao gồm **measurement, timeline, anomaly detection, SLI/SLO, alerts, tracing/lineage và incident response**; nó **không tự thay thế** logic rule nghiệp vụ được kiểm thử.

### 2.3. Mối quan hệ không phải “test hoặc observability”

```mermaid
flowchart LR
    A["Source/data contract"] --> B["Quality tests: assert expected behavior"]
    A --> C["Production source/pipeline/data"]
    B --> D["Build/release and production check artifacts"]
    C --> E["Signals: source, volume, schema, results, latency"]
    D --> F["Data observability: time series + scopes + lineage"]
    E --> F
    F --> G["Alert / triage / impact / incident"]
    G --> H["New regression fixture or stronger rule"]
    H --> B
```

Một hệ trưởng thành **dùng tests để định nghĩa ranh giới đúng**, dùng **observability để phát hiện khi thực tế rời khỏi ranh giới** và chuyển incident thực thành regression test nhằm ngăn lặp lại.

## 3. So sánh trực tiếp theo mục đích sử dụng

| Góc nhìn | Kiểm thử chất lượng | Quan sát dữ liệu vận hành |
| --- | --- | --- |
| Câu hỏi chính | “Với input/scope này, kết quả có đúng kỳ vọng?” | “Trong production hiện đang xảy ra gì và ảnh hưởng tới ai?” |
| Đầu vào | Fixture, golden snapshot, batch hoặc population đã xác định | Data events, lineage, source manifests, measurements, logs/metrics/traces |
| Kỳ vọng | Business rule, invariant, contract, reviewed oracle | SLO, baseline, change detection, heartbeat, freshness/volume bounds |
| Thời gian | Tại một run/cutoff | Chuỗi nhiều runs/windows, có xu hướng và trễ |
| Độ chính xác | Exact hoặc comparator đã được phê duyệt | Nhiều mức: exact metrics, approximate signals, sampled probes |
| Phát hiện | Rule violation, mismatch, missing result trong scope | Source gap, drift, pipeline stall, rising error, lineage impact |
| Kết quả | PASS/FAIL/NOT_EVALUATED, diff/evidence | SLI, status, alert, anomaly, incident, root-cause hypotheses |
| Tác nhân | Developers, QA, data steward | Data platform, SRE, data steward, producer/consumer owners |
| Tốt cho | Ngăn bug hồi quy đã biết, chứng minh contract | Phát hiện thay đổi ngoài dự kiến, sự cố runtime, ảnh hưởng downstream |
| Không tự bảo đảm | Dữ liệu ngoài test scope/expected source đã đến | Từng rule nghiệp vụ đúng, mọi anomaly là lỗi |
| Cần giữ | Test version, expected/actual, artifact | Source/metric grain, timestamps, threshold, lineage, owner |
| Tích hợp | Kết quả test là một observability signal | Incident có thể tạo fixture/test mới |

### 3.1. Kết luận sai phổ biến

```text
“CI tests PASS”        != “All production records arrived”
“Job SUCCESS”          != “All required rules evaluated”
“Zero detected errors” != “Zero true errors in entire expected source”
“Drift alert fired”    != “Business data is definitely invalid”
“Dashboard has charts” != “Observability can explain failure lineage”
“Rule FAIL”            != “The monitoring system itself is broken”
```

### 3.2. Cùng một phép kiểm có hai vai trò

Ví dụ rule:

```sql
SELECT COUNT(*) AS null_customer_n
FROM orders
WHERE customer_id IS NULL;
```

- Trong **CI fixture**, assertion `null_customer_n=1` trên golden được biết trước để chứng minh validator không mất lỗi.
- Trong **production**, đo theo `dataset,partition,as_of,run_id` và so với **policy/baseline** để tạo một tín hiệu theo thời gian. Nếu record count chỉ bằng 60 thay vì 100, `null_customer_n=0` **không chứng minh đầy đủ**; phải có source completeness và evaluation coverage.

Đặt tên, grain và denominator rõ ràng giúp không biến cùng SQL thành **hai loại khẳng định bị lẫn**.

## 4. Cần định nghĩa phạm vi quan sát trước khi đặt ngưỡng

### 4.1. Trục định danh

Một measurement có thể cần:

```text
data_product_id
source_system / topic / table
tenant / country / business_unit
dataset_version / schema_version
partition_date / event-time window
source manifest version
rule and policy version
evaluation_run_id / evaluation_as_of
measurement name + unit + grain
ingested_at / validated_at / observed_at
evidence_ref
```

Đếm **orders** không giống đếm **order_items**, **events**, **delivery attempts** hay **rule findings**. Nhiều alert ồn phát sinh do so hai metrics khác grain. 

### 4.2. Population kỳ vọng phải độc lập với những gì đã đến

Ví dụ manifest có 100 expected IDs. Nếu chỉ dùng:

```sql
SELECT COUNT(*) FROM ingested_orders;
```

để đặt “expected=actual”, dữ liệu thiếu cả partition **không xuất hiện trong bảng để được kiểm**. Muốn phát hiện missing source, phải lấy **expected population** từ producer manifest, lịch nguồn có thẩm quyền hoặc hợp đồng hoàn thành batch.

**Với stream không biết trước tổng số events**, có thể theo dõi producer heartbeat, sequence/checkpoint, min/max expected partitions, độ tươi, watermark và rate baselines; **không bịa expected count 100** khi nguồn không cam kết như vậy.

### 4.3. Thời điểm chốt và trạng thái source

```text
event_at           -> business event happened
producer_sent_at   -> producer emitted
broker_append_at   -> broker accepted
ingested_at        -> consumer persisted raw
validated_at       -> DQ result persisted
published_at       -> consumers can read output
observed_at        -> monitor collected snapshot
evaluation_as_of   -> declared decision cutoff
```

Một kết quả DQ ở `evaluation_as_of=01:00` không được dùng arrivals từ 02:00 để **sửa âm thầm** lịch sử. Late events có thể dẫn tới correction/run mới, nhưng **SLA violation của cutoff cũ vẫn là sự kiện lịch sử**.

### 4.4. Source gap, rule gap và evidence gap là ba loại khác nhau

1. **Source gap:** Manifest expected 100, raw capture có 60 ⇒ thiếu **40 source IDs**.
2. **Rule gap:** Trong 60 captured, 58 có verdict, 2 chưa conclusive ⇒ **2 evaluation gaps**.
3. **Evidence gap:** Verdict được ghi PASS nhưng artifact nguồn/validator không truy hồi hoặc rule version không khớp ⇒ **không được coi là trusted conclusive**.

Đừng cộng source gap và rule gap thành **42 “dữ liệu lỗi”**. Chúng là **42 cases chưa có full conclusive DQ**; phân loại nguyên nhân và độ tin cần tách.

## 5. Kiểm thử, SLI, SLO, SLA và ngưỡng cảnh báo

### 5.1. Test assertion

Một test assertion có phạm vi và kết quả:

```text
Test case:  TC-CUSTOMER-NULL
Golden input: customer_id = NULL
Rule version: CUSTOMER_REQUIRED v3
Expected outcome: FAIL
Candidate outcome: FAIL
Regression test result: PASS
```

**Kết quả test PASS ở đây không nghĩa record hợp lệ**; nó nghĩa validator **nhận diện đúng lỗi**. Nếu candidate trả PASS cho record NULL, regression test phải **FAIL**.

### 5.2. Chỉ báo mức dịch vụ (*SLI*)

SLI là số đo **hành vi quan sát được trong phạm vi và khoảng thời gian cụ thể**:

| SLI | Tử số/mẫu số hoặc phép đo | Điều phải định nghĩa |
| --- | --- | --- |
| `source_capture_coverage` | Distinct captured / authoritative expected | Source identity, snapshot, completed manifest |
| `conclusive_dq_coverage` | Distinct expected records có required verdict đủ / expected | Required rule manifest và evidence |
| `correctly_published_pct` | Outputs đạt các cổng đã xác nhận / expected eligible outputs | Eligibility và quần thể thực |
| `freshness_lag` | As-of − thời điểm dữ liệu mới nhất có hiệu lực | Event vs ingest vs publish timestamp |
| `delivery_delay_p95` | Percentile `ingested_at−producer_sent_at` | Mẫu đủ, tính trên đúng attempts/entities |
| `validation_delay_p95` | Percentile `validated_at−ingested_at` | Conclusive only hay gồm pending, censoring |
| `schema_compatibility_pct` | Compatible messages / expected received messages | Schema version, parser errors |
| `source_duplicate_attempt_rate` | Extra attempts / deliveries | Dùng attempt grain, không nhầm business duplicates |
| `confirmed_invalid_rate` | Distinct source records có verified FAIL / conclusive records | Không dùng như population defect estimate nếu bias |

**Một SLI đo trên “những record có mặt” có thể rất đẹp khi source mất dữ liệu.** Dashboard nên đặt **source coverage** cạnh tỷ lệ PASS và ghi rõ sampled/census, expected frame, cutoff.

### 5.3. Mục tiêu mức dịch vụ (*SLO*)

Ví dụ **chính sách minh họa**, không phải ngưỡng chuẩn dùng cho mọi doanh nghiệp:

```yaml
data_product: orders_daily
policy_version: dq-ops-demo-v1
evaluation_scope: source_day_utc
source_manifest_required: FINALIZED
slo:
  source_capture_coverage:
    target: 0.995
    deadline: next_day_01_00_utc
  conclusive_dq_coverage:
    target: 0.995
    deadline: next_day_01_15_utc
  published_data_freshness_minutes:
    max: 30
    applies_during: scheduled_publication_window
required_release_gates:
  - no_missing_critical_source_records
  - all_required_rules_conclusive_or_approved_disposition
  - no_confirmed_critical_rule_failure
  - evidence_verified
```

Một SLO **99,5%** không tự cấp phép bỏ **0,5% critical records**: cổng phát hành có thể yêu cầu **100% critical source identity coverage**, trong khi SLO đo tổng quát toàn dịch vụ. **SLO và hard gates là hai hợp đồng khác nhau.**

### 5.4. SLA là cam kết có hậu quả ngoài phạm vi kỹ thuật

SLA thường là cam kết dịch vụ với đối tượng tiêu thụ và có thể có hậu quả hợp đồng. Một SLO nội bộ không tự là SLA. Bài học không giả định công ty nào có cam kết pháp lý cụ thể; khi đo SLA phải dựa vào hợp đồng/cutoff/calendar/penalties thực.

### 5.5. Alert threshold khác release decision

Một cảnh báo có thể nổ khi `source_coverage < 95%` sau thời gian dự báo, trong khi cổng final release yêu cầu `source_coverage=100%` với các partitions critical. **Alert** nhắm tới hành động sớm; **gate** quyết định quyền công bố. Không vì chưa đến ngưỡng alert mà tự động coi data product đủ điều kiện final.

## 6. Trạng thái đánh giá cần tách khỏi trạng thái vận hành

### 6.1. Result của data check

```text
PASS                  -> Đã đo, đạt rule trong scope
FAIL                  -> Đã đo, vi phạm rule
NOT_EVALUATED         -> Chưa có kết quả cần thiết
EVALUATION_ERROR      -> Engine/IO/parse/rule execution lỗi
REFERENCE_NOT_READY   -> Nguồn chuẩn chưa sẵn/chốt
NOT_APPLICABLE        -> Ngoài scope có evidence và policy
REVIEW_REQUIRED       -> Chưa có kết luận đáng tin
CONFLICTING_RESULTS   -> Nhiều kết quả cùng key mâu thuẫn
```

### 6.2. Trạng thái pipeline

```text
HEALTHY        -> Worker/control plane đang hoạt động theo health probe
DEGRADED       -> Có suy giảm throughput/capacity/dependency
PAUSED         -> Chủ động ngừng nhận hoặc xử lý
FAILED         -> Một component/job đã báo lỗi
UNKNOWN        -> Không có telemetry đủ tin để đánh giá
```

Pipeline có thể **HEALTHY** trong nghĩa heartbeat và **data completeness vẫn FAIL**; cũng có thể **pipeline FAILED** nhưng dữ liệu đã phát hành hôm trước vẫn đúng theo snapshot cũ. **Đừng gộp hai trục trạng thái.**

### 6.3. Trạng thái quyết định cho data product

Đề xuất semantics:

| Quyết định | Khi nào phù hợp? | Có được FINAL publish? |
| --- | --- | --- |
| `ELIGIBLE_AFTER_ALL_GATES` | Expected scope đầy đủ, required rules/evidence đủ, hard gates PASS | Có thể tiếp tục approval |
| `BLOCKED_CONFIRMED_QUALITY_FAILURE` | Có critical FAIL xác minh | Không |
| `INDETERMINATE_MISSING_SOURCE` | Expected source chưa đầy đủ, chưa chứng minh không có lỗi | Không |
| `INDETERMINATE_EVALUATION` | Còn rule error/reference pending | Không |
| `INDETERMINATE_MONITOR_UNTRUSTED` | Thiếu telemetry/source manifest/evidence | Không |
| `PROVISIONAL_BY_APPROVED_POLICY` | Có approval giới hạn mục đích, phạm vi, recheck | Không được gắn nhãn FINAL |

Ngày 07/12 trong fixture có thể đạt **data prechecks**, ngày 08/12 có **2 FAIL đã biết**, ngày 09/12 **thiếu nguồn/thiếu kết luận**. Một người giám sát phải phân biệt **“đã thấy có lỗi”** và **“chưa thể biết có lỗi hay không”**; cả hai có thể chặn final nhưng yêu cầu hành động khác nhau.

### 6.4. Sự cố observability bị mù

Nếu monitor ngừng collect lúc 01:30 nhưng data pipeline vẫn chạy, dashboard có thể giữ **last-known green**. UI phải biểu thị **stale telemetry/unknown**, không biến số cũ thành “đang healthy”:

```text
metric timestamp = 01:30
now              = 03:00
max telemetry age = 5 minutes
-> MONITOR_STALE / UNKNOWN
```

Đó là lý do cần **monitor monitoring**: last-scrape time, probe errors, cardinality budget, collector lag, artifact access và rule manifest drift.

## 7. Sáu chiều DATA_QUALITY và tín hiệu production

| Chiều | Test assertion thường dùng | Observability cần quan sát bổ sung |
| --- | --- | --- |
| **Completeness** | Required fields có mặt trên fixture; batch expected files đủ | Mất ngày/partition, record count, NULL rate theo phân khúc, source capture coverage |
| **Validity** | Type/domain/regex/format và parser edge cases | Invalid rate, unexpected schema/version, invalid node types theo thời gian |
| **Accuracy** | Giá trị đối chiếu source chuẩn, money/unit conversion | Reference version changes, match rate, delta với authoritative totals, time lag của reference |
| **Consistency** | Cross-field/foreign key/sum-reconciliation invariants | Deltas theo ngày/hệ nguồn, lost joins, cross-product fan-out, dependency freshness |
| **Uniqueness** | Không trùng theo business key/scope đúng grain | Duplicate group trend, delivery retry volume, upsert conflict, source vs transform duplicates |
| **Timeliness** | Event timestamp trong SLA của fixture | Freshness/lag p95, missing periods, late arrivals, watermark and publication timeliness |

### 7.1. Ví dụ một rule không bao quát hết chiều

```sql
SELECT COUNT(*) AS missing_customer_n
FROM delivered_orders
WHERE customer_id IS NULL;
```

Nếu nguồn chỉ nhận 60/100 orders, `missing_customer_n=0` có thể đúng **cho 60 captured** nhưng không chứng minh completeness của **100 expected**. Muốn đánh giá chiều completeness cần **source manifest coverage**; muốn đánh giá accuracy cần authoritative reference; muốn đánh giá timeliness cần timestamps/cutoff. **Không gắn một cờ PASS duy nhất cho toàn bộ chất lượng.**

### 7.2. Sự kiện bất thường chưa chắc là lỗi

Một cửa hàng khuyến mại làm volume tăng 300%, country mix thay, và average basket size tăng. Observability có thể báo anomaly; chưa thể kết luận dữ liệu sai nếu:

- Campaign được ghi trong lịch vận hành, schema vẫn đúng.
- Source manifest đầy đủ, currency valid và totals reconcile.
- Sự thay đổi xuất hiện đúng ở phân khúc chịu tác động.

Anomaly nên dẫn đến **triage và kiểm chứng**, không tự biến thành FAIL nghiệp vụ nếu chưa có rule/threshold được duyệt.

### 7.3. Ngược lại, dữ liệu có thể sai mà volume không đổi

Một transform đổi `currency=VND` thành `USD` ở cùng 100 orders. Volume SLI **100/100** không phát hiện. Phải có **validity/accuracy/ref consistency** và có thể monitoring currency distribution. Không nên chỉ giám sát “freshness + row count”.

## 8. Các tầng tín hiệu của một hệ quan sát có ích

| Tầng | Tín hiệu minh họa | Vì sao cần |
| --- | --- | --- |
| **Nguồn** | Producer manifest/version, files/partitions, watermark, event count | Chứng minh expected universe |
| **Thu nhận** | Broker offsets, durable raw receipts, attempts, dropped/rejected | Phát hiện mất trước evaluator |
| **Cấu trúc** | Parse success, schema IDs, field presence, nested shape | Phát hiện schema drift, malformed payload |
| **Chất lượng** | Rule PASS/FAIL/error, metric units, evidence refs, coverage | Có verdict và mức tin |
| **Định lượng** | Counts, null rate, distinct keys, distribution/skew, reconciliation | Phát hiện biến đổi bất thường |
| **Vận hành** | Worker queue, throughput, CPU/memory, reference and sink health | Giải thích lag/hoàn tất chậm |
| **Dòng thời gian** | Source event/ingest/validate/publish time | Phân loại nguồn trễ hay pipeline trễ |
| **Lineage** | Source→table→data product→consumers | Tác động và owner |
| **Tiêu thụ** | Query volume, consumer SLA, stale dashboard, downstream incident | Ưu tiên mức nghiêm trọng |
| **Tự giám sát** | Collector heartbeat, missing metrics, config/rule inventory | Tránh “mù” nhưng báo xanh |

### 8.1. Logs, metrics, traces và evidence không thay thế nhau

- **Metrics:** phù hợp theo dõi xu hướng và ngưỡng như `captured_distinct_n`, `dq_fail_n`. Labels phải bounded; không gắn raw customer ID/email vào metric label.
- **Logs:** ghi thay đổi trạng thái, reason code, context. Không dump payload nhạy cảm hoặc vô hạn log mỗi record.
- **Traces:** liên kết source append → raw capture → validation → publish, hữu ích khi chẩn đoán độ trễ; cần sampling phù hợp và vẫn giữ audit ledger authoritative.
- **Evidence/artifacts:** raw/source version, rule findings, snapshot/digest/manifest, reconcile result. Đây là nguồn kiểm toán không thể thay chỉ bằng số metric aggregate.

**Metric thường mất tính chi tiết của từng record; artifact có thể mất nếu retention/quyền không được thiết kế.** Hệ thống trưởng thành liên kết chúng bằng cùng run/scope IDs và cho phép drill-down có kiểm quyền.

### 8.2. Phân chia quyền sở hữu tín hiệu

| Tín hiệu lỗi | Chủ sở hữu điều tra đầu tiên (gợi ý) |
| --- | --- |
| Missing source manifest/file | Producer / source operations |
| Raw capture gap/broker commit | Ingestion / streaming platform |
| Parser/schema mismatch | Data contract / ingestion developer |
| Required rule missing | DQ rule engine / orchestration owner |
| Reference not ready | Reference data steward/service owner |
| Critical business rule FAIL | Data steward / business data owner |
| Evidence sink unresponsive | Storage/data platform |
| Alert stale/collector failure | Observability platform |
| Downstream published stale/partial | Data product owner / release approver |

**Owner assignment không được suy chỉ từ triệu chứng.** Ví dụ “DQ lag tăng” có thể do reference DB timeout, queue quá tải hoặc missing events; cần telemetry để định nguyên nhân gốc trước khi giao sửa.

## 9. Kiến trúc kết nối kiểm thử và quan sát

### 9.1. Hai luồng bằng chứng cùng đi về một data product

```mermaid
flowchart TD
    S["Authoritative producer/source manifest"] --> R["Durable raw arrivals and source identities"]
    G["Golden fixtures + approved rules"] --> T["CI/integration/regression tests"]
    T --> C["Candidate build with verified rule versions"]
    C --> V["Production validator and transformation"]
    R --> V
    R --> O["Source coverage / freshness / volume"]
    V --> Q["Rule results + findings + evidence"]
    Q --> O
    P["Pipeline, reference and sink telemetry"] --> O
    O --> M["Time series, SLI/SLO, provenance and lineage"]
    M --> A["Alerts + incident investigation"]
    A --> N["New tests/fixtures and approved rule changes"]
    N --> G
    M --> D["Release gates and data-product owner"]
    Q --> D
```

### 9.2. Tín hiệu nào nên lấy ở đâu?

| Tín hiệu | Nguồn có thẩm quyền tương đối | Cần đối soát |
| --- | --- | --- |
| Expected source records | Producer manifest đã finalized, batch/partition commitment | Chữ ký/quyền, version, source scope |
| Raw received | Durable raw ledger, broker delivery evidence | Dedup attempts và lost messages |
| Rule expected | Approved rule manifest/applicability | Required rules không biến mất khi code đổi |
| Rule actual | Validator result ledger có rule version và evidence | Missing, duplicate, error và mismatch |
| Reference readiness | Reference snapshot/service trạng thái có version | Thời điểm đã chốt |
| Validator health | Worker heartbeat, queue/latency, process metrics | Không thay thế source/DQ metrics |
| Consumer impact | Data product publication/consumer lineage | Cái gì đã phát hành và được ai dùng |
| Alert/incident | Monitoring event store và runbook log | Alert đã xử lý hay collector bị mù |

### 9.3. Observation không phải bản sao dữ liệu nguồn

Metrics thường chỉ ghi `captured_count=60`, không tự chứng minh **đó là 60 identities nào**. Để truy nguồn, cần durable ledger hoặc truy vấn nguồn có đủ record IDs/versions. Nhưng đưa tất cả IDs nhạy cảm làm **metric labels** là không hợp lý về bảo mật và cardinality. Thiết kế thường là **aggregate metrics với bounded labels** + **restricted drill-down/evidence refs**.

### 9.4. Thời gian hiển thị phải có bốn dấu mốc

Một ô dashboard về `source_coverage` nên có:

```text
Metric:             source_capture_coverage
Value:              60.00%
Scope:              orders_daily / 2026-12-09 UTC
Expected frame:     producer manifest v1, FINALIZED
Observed as-of:     2026-12-10 02:00:00Z
Last metric refresh: 2026-12-10 01:59:50Z
Evidence:           restricted:reconciliation/2026-12-09
```

Thiếu scope/cutoff/refresh, một số `60%` không cho biết nó đang **trước deadline**, **đã trễ deadline** hay là **một ảnh lịch sử**.

## 10. PostgreSQL: mô hình nguồn, kết quả DQ và telemetry

Phần SQL sử dụng **PostgreSQL**, có thể chạy trên database sandbox. Đây là **fixture minh họa** cho cách quan sát theo expected identity; không phải bộ chứng thực nguồn production. Không thực hiện trên data thật khi chưa có quyền, và các refs `restricted:...` chỉ là chuỗi minh họa.

### 10.1. Bảng manifest ngày có thẩm quyền

```sql
CREATE TABLE dq_mon_source_days (
    dataset_id              TEXT NOT NULL,
    source_day              DATE NOT NULL,
    manifest_version        TEXT NOT NULL,
    manifest_state          TEXT NOT NULL
        CHECK (manifest_state IN (
            'DRAFT','FINALIZED','REVOKED'
        )),
    expected_source_record_n INTEGER NOT NULL
        CHECK (expected_source_record_n >= 0),
    expected_complete_by    TIMESTAMPTZ NOT NULL,
    source_manifest_ref     TEXT NOT NULL,
    PRIMARY KEY (dataset_id, source_day)
);

CREATE TABLE dq_mon_expected_source_ids (
    dataset_id         TEXT NOT NULL,
    source_day         DATE NOT NULL,
    source_record_id   TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    expected_ref       TEXT NOT NULL,
    PRIMARY KEY (
        dataset_id, source_day,
        source_record_id, source_version_id
    ),
    FOREIGN KEY (dataset_id,source_day)
        REFERENCES dq_mon_source_days(dataset_id,source_day)
);
```

**Tách declared count và bản kê identities là có chủ đích.** Cần kiểm `expected_source_record_n` có khớp số IDs trong manifest. Tuy nhiên hai số có thể **cùng sai** nếu manifest không có thẩm quyền; production phải xác minh **source completeness commitment** riêng.

### 10.2. Durable arrivals giữ attempts và source versions

```sql
CREATE TABLE dq_mon_raw_deliveries (
    attempt_id        TEXT PRIMARY KEY,
    dataset_id        TEXT NOT NULL,
    source_day        DATE NOT NULL,
    source_record_id  TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    raw_durable       BOOLEAN NOT NULL,
    raw_evidence_ref  TEXT NOT NULL,
    ingested_at       TIMESTAMPTZ NOT NULL
);
```

Tại **attempt grain**, một source record có thể được delivery nhiều lần sau retry. Không gắn UNIQUE vào `(dataset,day,source_record_id,version)` ở bảng **attempts** vì cần giữ dấu vết. Một settled/raw entity table có thể dùng unique logical key + idempotency/content-conflict policy.

**Không dùng FK từ raw deliveries tới expected IDs để chặn hết ngoài manifest**: cần còn thấy **unexpected source identities** để điều tra producer gửi nhầm ngày/tenant/snapshot.

### 10.3. Rule manifest và phiên đánh giá

```sql
CREATE TABLE dq_mon_expected_rules (
    dataset_id       TEXT NOT NULL,
    rule_id          TEXT NOT NULL,
    rule_version     TEXT NOT NULL,
    required         BOOLEAN NOT NULL,
    applies_to       TEXT NOT NULL,
    evaluation_mode  TEXT NOT NULL
        CHECK (evaluation_mode IN (
            'FULL_CENSUS','SAMPLE','WINDOW'
        )),
    PRIMARY KEY (dataset_id,rule_id)
);

CREATE TABLE dq_mon_eval_runs (
    run_id           TEXT PRIMARY KEY,
    dataset_id       TEXT NOT NULL,
    source_day       DATE NOT NULL,
    rule_bundle      TEXT NOT NULL,
    run_state        TEXT NOT NULL
        CHECK (run_state IN (
            'CREATED','RUNNING','PARTIAL',
            'FINISHED','FAILED'
        )),
    evaluation_as_of TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (dataset_id,source_day)
        REFERENCES dq_mon_source_days(dataset_id,source_day),
    UNIQUE (run_id,dataset_id,source_day)
);
```

Trong ví dụ có **hai required FULL_CENSUS rules** trên mọi record:

- `AMOUNT_NONNEGATIVE`: amount theo minor units không âm.
- `CUSTOMER_REFERENCE_EXISTS`: customer reference tồn tại trong một snapshot đã chốt; có thể trả `REFERENCE_NOT_READY` nếu nguồn chuẩn chưa sẵn.

Một record đầy đủ về kiểm tra chỉ khi **cả hai rules đều conclusive PASS/FAIL** và có evidence hợp lệ. Bài không giả định hai rules đại diện cho toàn bộ sáu chiều: các rule khác/cổng dataset-level được kiểm thêm ở hệ thực.

### 10.4. Kết quả từng rule theo run và source key

```sql
CREATE TABLE dq_mon_rule_results (
    result_id         TEXT PRIMARY KEY,
    run_id            TEXT NOT NULL
        REFERENCES dq_mon_eval_runs(run_id),
    source_record_id  TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    rule_id           TEXT NOT NULL,
    rule_version      TEXT NOT NULL,
    outcome           TEXT NOT NULL
        CHECK (outcome IN (
            'PASS','FAIL','EVALUATION_ERROR',
            'REFERENCE_NOT_READY','REVIEW_REQUIRED',
            'NOT_APPLICABLE'
        )),
    reason_code       TEXT,
    evidence_ref      TEXT,
    evaluated_at      TIMESTAMPTZ NOT NULL,
    CHECK (
        outcome NOT IN ('PASS','FAIL')
        OR NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    )
);
```

**Vì sao `result_id` thay vì UNIQUE(run,record,rule)?** Ta muốn **quan sát được duplicate result emissions/conflict** trong tầng results/attempts. View so sánh sẽ nhóm actual theo logical key và báo nếu có >1. Final settled-result storage có thể enforce UNIQUE kèm compare-on-conflict, nhưng vẫn giữ attempts riêng.

### 10.5. Telemetry tách khỏi DQ verdict

```sql
CREATE TABLE dq_mon_telemetry (
    sample_id              TEXT PRIMARY KEY,
    dataset_id             TEXT NOT NULL,
    source_day             DATE NOT NULL,
    sampled_at             TIMESTAMPTZ NOT NULL,
    worker_heartbeat_at    TIMESTAMPTZ,
    collector_heartbeat_at TIMESTAMPTZ,
    latest_raw_ingest_at   TIMESTAMPTZ,
    latest_dq_result_at    TIMESTAMPTZ,
    queue_depth_records    INTEGER NOT NULL
        CHECK (queue_depth_records >= 0),
    reference_service_state TEXT NOT NULL,
    evidence_sink_state    TEXT NOT NULL,
    telemetry_source_ref   TEXT NOT NULL
);
```

Trong production, telemetry được thu bởi collector **độc lập** tại nhiều points và có retention; bảng này chỉ giữ **một ảnh** để minh họa rằng **worker heartbeat không thay source completeness**.

### 10.6. Khái niệm snapshot vs timeseries

`dq_mon_telemetry` với nhiều `sampled_at` tạo một chuỗi số đo; mỗi row là một **observation sample**, không phải toàn bộ raw evidence. `dq_mon_rule_results` là kết quả theo **run,source,rule**; không thể gom các kết quả của các runs có reference/cutoff khác nhau rồi gọi cùng một quality score.

## 11. PostgreSQL: fixture ba ngày có source gap và DQ gap

Trong fixture này, ngày 09/12 có **61 delivery attempts** nhưng chỉ 60 source IDs; ngày 08/12 có **2 verified FAIL**, và ngày 09/12 có **2 records chưa conclusive**. Số liệu hoàn toàn giả lập để thực hành.

### 11.1. Tạo ba manifest kỳ vọng

```sql
INSERT INTO dq_mon_source_days (
    dataset_id,source_day,manifest_version,
    manifest_state,expected_source_record_n,
    expected_complete_by,source_manifest_ref
) VALUES
(
    'orders_daily',DATE '2026-12-07','source-v1',
    'FINALIZED',100,
    TIMESTAMPTZ '2026-12-08 01:00:00+00',
    'restricted:source-manifest/orders/2026-12-07/v1'
),
(
    'orders_daily',DATE '2026-12-08','source-v1',
    'FINALIZED',100,
    TIMESTAMPTZ '2026-12-09 01:00:00+00',
    'restricted:source-manifest/orders/2026-12-08/v1'
),
(
    'orders_daily',DATE '2026-12-09','source-v1',
    'FINALIZED',100,
    TIMESTAMPTZ '2026-12-10 01:00:00+00',
    'restricted:source-manifest/orders/2026-12-09/v1'
);
```

**Giả định quan trọng:** Producer đã thực sự chốt danh sách 100 IDs theo từng ngày. Với stream không có producer manifest hoặc lịch batch đáng tin, không thể mặc định expected=100; dùng nguồn kỳ vọng khác có thẩm quyền hoặc trạng thái `SOURCE_FRAME_UNKNOWN`.

### 11.2. Bản kê expected IDs độc lập với raw arrivals

```sql
INSERT INTO dq_mon_expected_source_ids (
    dataset_id,source_day,
    source_record_id,source_version_id,expected_ref
)
SELECT
    d.dataset_id,
    d.source_day,
    'O-' || to_char(d.source_day,'YYYYMMDD')
        || '-' || lpad(g.i::text,3,'0'),
    'V1',
    'restricted:expected/'
        || to_char(d.source_day,'YYYYMMDD')
        || '/' || lpad(g.i::text,3,'0')
FROM dq_mon_source_days AS d
CROSS JOIN generate_series(1,100) AS g(i)
WHERE d.dataset_id='orders_daily';
```

Expected identities ngày 09/12 là:

```text
O-20261209-001
O-20261209-002
...
O-20261209-100
```

Đây là **identity frame giả lập**; khi làm việc với nguồn thật cần kiểm producer namespace, keys/version, duplicate business IDs, idempotency và trust của manifest, không chỉ sinh thứ tự 1..100 trong hệ DQ.

### 11.3. Raw deliveries: 100, 100, 60 và một retry

```sql
INSERT INTO dq_mon_raw_deliveries (
    attempt_id,dataset_id,source_day,
    source_record_id,source_version_id,
    raw_durable,raw_evidence_ref,ingested_at
)
SELECT
    'A1-' || e.source_record_id,
    e.dataset_id,
    e.source_day,
    e.source_record_id,
    e.source_version_id,
    TRUE,
    'restricted:raw/' || e.source_record_id || '/V1',
    ((e.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '5 minutes'
FROM dq_mon_expected_source_ids AS e
WHERE e.dataset_id='orders_daily'
  AND (
      e.source_day < DATE '2026-12-09'
      OR RIGHT(e.source_record_id,3)::integer <= 60
  );

-- Delivery attempt lần thứ hai cho đúng một source version.
INSERT INTO dq_mon_raw_deliveries (
    attempt_id,dataset_id,source_day,
    source_record_id,source_version_id,
    raw_durable,raw_evidence_ref,ingested_at
)
VALUES (
    'A2-O-20261209-042',
    'orders_daily',DATE '2026-12-09',
    'O-20261209-042','V1',TRUE,
    'restricted:raw/O-20261209-042/V1',
    TIMESTAMPTZ '2026-12-10 00:06:00+00'
);
```

Ngày 09/12 vẫn có **60 distinct source IDs**, dù thêm một delivery attempt. Hai dòng attempt cho `042` có cùng `source_record_id,source_version_id`; nếu payload/fingerprint khác nhau dù key giống, phải báo **source content conflict**, không tự gọi retry idempotent.

### 11.4. Tạo hai required rules

```sql
INSERT INTO dq_mon_expected_rules (
    dataset_id,rule_id,rule_version,
    required,applies_to,evaluation_mode
) VALUES
(
    'orders_daily','AMOUNT_NONNEGATIVE','1.0.0',
    TRUE,'ALL_RECORDS','FULL_CENSUS'
),
(
    'orders_daily','CUSTOMER_REFERENCE_EXISTS','1.0.0',
    TRUE,'ALL_RECORDS','FULL_CENSUS'
);

INSERT INTO dq_mon_eval_runs (
    run_id,dataset_id,source_day,
    rule_bundle,run_state,evaluation_as_of
)
SELECT
    'R-' || to_char(source_day,'YYYYMMDD'),
    dataset_id,source_day,'rules-v1',
    CASE WHEN source_day=DATE '2026-12-09'
        THEN 'PARTIAL' ELSE 'FINISHED'
    END,
    ((source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '2 hours'
FROM dq_mon_source_days
WHERE dataset_id='orders_daily';
```

### 11.5. Kết quả DQ: một số lỗi xác minh và hai trạng thái chưa kết luận

Tạo một result cho mỗi `(run,distinct captured source,required rule)`. Trong fixture kết quả của ngày 08/12 có hai FAIL, còn 09/12 có hai outcomes không conclusive:

```sql
WITH distinct_captured AS (
    SELECT DISTINCT
        dataset_id,source_day,
        source_record_id,source_version_id
    FROM dq_mon_raw_deliveries
    WHERE raw_durable
),
candidate_pairs AS (
    SELECT
        r.run_id,c.source_day,
        c.source_record_id,c.source_version_id,
        q.rule_id,q.rule_version
    FROM distinct_captured AS c
    JOIN dq_mon_eval_runs AS r
      ON r.dataset_id=c.dataset_id
     AND r.source_day=c.source_day
    JOIN dq_mon_expected_rules AS q
      ON q.dataset_id=c.dataset_id
     AND q.required
     AND q.applies_to='ALL_RECORDS'
     AND q.evaluation_mode='FULL_CENSUS'
),
decided AS (
    SELECT
        p.*,
        CASE
            WHEN source_day=DATE '2026-12-08'
             AND RIGHT(source_record_id,3)='013'
             AND rule_id='AMOUNT_NONNEGATIVE'
                THEN 'FAIL'
            WHEN source_day=DATE '2026-12-08'
             AND RIGHT(source_record_id,3)='014'
             AND rule_id='CUSTOMER_REFERENCE_EXISTS'
                THEN 'FAIL'
            WHEN source_day=DATE '2026-12-09'
             AND RIGHT(source_record_id,3)='059'
             AND rule_id='CUSTOMER_REFERENCE_EXISTS'
                THEN 'EVALUATION_ERROR'
            WHEN source_day=DATE '2026-12-09'
             AND RIGHT(source_record_id,3)='060'
             AND rule_id='CUSTOMER_REFERENCE_EXISTS'
                THEN 'REFERENCE_NOT_READY'
            ELSE 'PASS'
        END AS outcome
    FROM candidate_pairs AS p
)
INSERT INTO dq_mon_rule_results (
    result_id,run_id,
    source_record_id,source_version_id,
    rule_id,rule_version,outcome,
    reason_code,evidence_ref,evaluated_at
)
SELECT
    'RES-' || run_id || '-' || source_record_id
        || '-' || rule_id,
    run_id,source_record_id,source_version_id,
    rule_id,rule_version,outcome,
    CASE outcome
        WHEN 'FAIL' THEN
            CASE rule_id
                WHEN 'AMOUNT_NONNEGATIVE'
                    THEN 'NEGATIVE_AMOUNT'
                ELSE 'CUSTOMER_REF_UNKNOWN'
            END
        WHEN 'EVALUATION_ERROR'
            THEN 'REFERENCE_LOOKUP_TIMEOUT'
        WHEN 'REFERENCE_NOT_READY'
            THEN 'REFERENCE_SNAPSHOT_UNFINALIZED'
        ELSE NULL
    END,
    'restricted:dq/' || run_id
        || '/' || source_record_id || '/' || rule_id,
    ((source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '10 minutes'
FROM decided;
```

Trong thực tế, `actual` phải do engine chạy trên raw/source/reference **độc lập**, không thể tin một câu lệnh tạo `PASS` mặc định như fixture. Code chỉ dựng kết quả giả lập để thực hành cách giám sát; **không** chứng minh sáu chiều DQ thực sự đã được kiểm.

**Kỳ vọng sau INSERT:**

| Ngày | Expected rule pairs | Actual rule results | Conclusive pair results | FAIL pairs | Non-conclusive pair results |
| --- | ---: | ---: | ---: | ---: | ---: |
| 07/12 | 200 | 200 | 200 | 0 | 0 |
| 08/12 | 200 | 200 | 200 | 2 | 0 |
| 09/12 | 200 | 120 | **118** | 0 | **2** |

Tại ngày 09/12, **80 expected rule pairs thiếu hẳn** do 40 records không được capture (mỗi record cần 2 rules); 2 pairs có result không conclusive. Tổng **82/200 required pairs chưa có PASS/FAIL**, nhưng ở grain record chỉ có **42/100 source IDs chưa fully validated**. Không cộng hai số khác grain.

### 11.6. Telemetry heartbeat khỏe nhưng dữ liệu chưa đủ

```sql
INSERT INTO dq_mon_telemetry (
    sample_id,dataset_id,source_day,sampled_at,
    worker_heartbeat_at,collector_heartbeat_at,
    latest_raw_ingest_at,latest_dq_result_at,
    queue_depth_records,reference_service_state,
    evidence_sink_state,telemetry_source_ref
)
SELECT
    'S-' || to_char(d.source_day,'YYYYMMDD'),
    d.dataset_id,d.source_day,
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '2 hours',
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '1 hour 59 minutes 40 seconds',
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '1 hour 59 minutes 50 seconds',
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '5 minutes',
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '10 minutes',
    CASE WHEN d.source_day=DATE '2026-12-09'
        THEN 2 ELSE 0 END,
    CASE WHEN d.source_day=DATE '2026-12-09'
        THEN 'DEGRADED' ELSE 'HEALTHY' END,
    'HEALTHY',
    'restricted:telemetry/' || to_char(d.source_day,'YYYYMMDD')
FROM dq_mon_source_days AS d
WHERE d.dataset_id='orders_daily';
```

Ở ngày 09/12, monitor lấy mẫu lúc **02:00 UTC**; worker heartbeat cách 20 giây, collector heartbeat cách 10 giây (**đều fresh trong giả định max age 60 giây**), queue có 2 records, reference service DEGRADED. Tuy nhiên **40 source IDs chưa đến** không được phản ánh bằng `queue_depth=2`. Nếu chỉ xem CPU/heartbeat/queue depth, người vận hành có thể bỏ qua upstream source gap.

### 11.7. Mô tả các nguồn không biết được từ fixture

Các bảng trên không có **producer send log có chữ ký, broker offset ledger, authoritative raw SHA-256, reference bytes, pipeline source Kafka checkpoint hoặc deployment approval**. Vì vậy chỉ có thể kết luận theo **giả định manifest và result metadata đáng tin**. Không dùng chúng như chứng nhận production-grade hay đề nghị auto-publish.

## 12. PostgreSQL: tính source coverage và phát hiện duplicate deliveries

### 12.1. Đếm delivery attempts khác distinct source versions

```sql
SELECT
    dataset_id,source_day,
    COUNT(*) AS delivery_attempt_n,
    COUNT(DISTINCT (
        source_record_id,source_version_id
    )) AS distinct_source_version_n,
    COUNT(*) -
        COUNT(DISTINCT (
            source_record_id,source_version_id
        )) AS extra_attempt_n
FROM dq_mon_raw_deliveries
WHERE dataset_id='orders_daily'
  AND raw_durable
GROUP BY dataset_id,source_day
ORDER BY source_day;
```

**Kỳ vọng:**

| Source day | Delivery attempts | Distinct source versions | Extra attempts |
| --- | ---: | ---: | ---: |
| 07/12 | 100 | 100 | 0 |
| 08/12 | 100 | 100 | 0 |
| 09/12 | **61** | **60** | **1** |

`extra_attempt_n=1` **không có nghĩa một đơn hàng nguồn bị trùng nghiệp vụ**. Nó chỉ nói có nhiều delivery attempts so với logical source identities được lưu. Cần kiểm payload fingerprint/versions mới xác định retry identical hay conflicting record.

### 12.2. Manifest expected→raw: tìm từng source chưa đến

```sql
SELECT
    e.dataset_id,e.source_day,
    e.source_record_id,e.source_version_id,
    e.expected_ref
FROM dq_mon_expected_source_ids AS e
LEFT JOIN (
    SELECT DISTINCT
        dataset_id,source_day,
        source_record_id,source_version_id
    FROM dq_mon_raw_deliveries
    WHERE raw_durable
) AS a
  ON a.dataset_id=e.dataset_id
 AND a.source_day=e.source_day
 AND a.source_record_id=e.source_record_id
 AND a.source_version_id=e.source_version_id
WHERE e.dataset_id='orders_daily'
  AND e.source_day=DATE '2026-12-09'
  AND a.source_record_id IS NULL
ORDER BY e.source_record_id;
```

**Kỳ vọng:** **40 hàng**, từ `O-20261209-061` đến `O-20261209-100`. Chúng là **missing source deliveries tại cutoff**, không phải dữ liệu nguồn đã được xác nhận là không hợp lệ.

### 12.3. Raw→manifest: tìm deliveries ngoài kỳ vọng

```sql
SELECT
    a.dataset_id,a.source_day,
    a.source_record_id,a.source_version_id,
    COUNT(*) AS attempt_n
FROM dq_mon_raw_deliveries AS a
LEFT JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=a.dataset_id
 AND e.source_day=a.source_day
 AND e.source_record_id=a.source_record_id
 AND e.source_version_id=a.source_version_id
WHERE a.dataset_id='orders_daily'
  AND a.raw_durable
  AND e.source_record_id IS NULL
GROUP BY
    a.dataset_id,a.source_day,
    a.source_record_id,a.source_version_id
ORDER BY a.source_day,a.source_record_id;
```

**Kỳ vọng:** không có hàng. Nếu một record `O-20261209-101` đến bất ngờ, phải điều tra **producer manifest/scope/version**, không tự thêm raw vào expected denominator rồi tuyên source coverage đạt.

### 12.4. Đối soát số khai báo với danh sách IDs

```sql
SELECT
    d.dataset_id,d.source_day,
    d.expected_source_record_n AS declared_n,
    COUNT(e.source_record_id) AS listed_n
FROM dq_mon_source_days AS d
LEFT JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=d.dataset_id
 AND e.source_day=d.source_day
WHERE d.dataset_id='orders_daily'
GROUP BY
    d.dataset_id,d.source_day,
    d.expected_source_record_n
HAVING d.expected_source_record_n
    <> COUNT(e.source_record_id);
```

**Kỳ vọng:** 0 hàng trong fixture. **Giới hạn:** Nếu producer phát thiếu cả ngày và hệ thống vừa tạo expected manifest từ raw đã nhận thì cả hai cùng thiếu; kết quả query vẫn “khớp”. Muốn kết luận đáng tin cần **manifest được phê duyệt độc lập** với ingest.

### 12.5. Duplicate logical key trong deliveries

```sql
SELECT
    source_day,source_record_id,source_version_id,
    COUNT(*) AS attempt_count,
    ARRAY_AGG(attempt_id ORDER BY attempt_id)
        AS attempts,
    COUNT(DISTINCT raw_evidence_ref)
        AS distinct_raw_refs
FROM dq_mon_raw_deliveries
WHERE dataset_id='orders_daily'
GROUP BY source_day,source_record_id,source_version_id
HAVING COUNT(*) > 1
ORDER BY source_day,source_record_id;
```

**Kỳ vọng:** `O-20261209-042` với attempts `A1`, `A2` và cùng raw ref. **Cùng ref text chưa chứng minh bytes giống nhau**: production phải so immutable raw object version, digest/canonical representation và source authority. Nếu khác payload, mở **source/version integrity incident**.

## 13. PostgreSQL: kiểm full required-rule coverage từ expected manifest

### 13.1. Rollup actual để không mất dấu duplicate results

```sql
CREATE VIEW dq_mon_rule_actual_rollup AS
SELECT
    run_id,source_record_id,source_version_id,rule_id,
    COUNT(*) AS emission_n,
    COUNT(DISTINCT rule_version) AS rule_version_n,
    COUNT(DISTINCT outcome) AS outcome_n,
    MIN(rule_version) AS min_rule_version,
    MAX(rule_version) AS max_rule_version,
    MIN(outcome) AS min_outcome,
    MAX(outcome) AS max_outcome,
    BOOL_AND(
        NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    ) AS all_have_evidence_refs
FROM dq_mon_rule_results
GROUP BY
    run_id,source_record_id,source_version_id,rule_id;
```

Nếu cùng record–rule có hai emissions, ta **không chọn ngẫu nhiên một row** hoặc dựa vào `MIN(outcome)` làm kết luận. `emission_n>1` là dấu hiệu **duplicate/conflicting results** cần xử lý theo policy idempotency.

### 13.2. View expected source×required rule, LEFT JOIN actual

```sql
CREATE VIEW dq_mon_expected_pair_audit AS
SELECT
    t.dataset_id,t.source_day,t.run_id,
    e.source_record_id,e.source_version_id,
    q.rule_id,q.rule_version AS expected_rule_version,
    a.emission_n,
    a.min_rule_version,
    a.min_outcome AS actual_outcome,
    a.all_have_evidence_refs,
    CASE
        WHEN a.rule_id IS NULL
            THEN 'NOT_EVALUATED'
        WHEN a.emission_n <> 1
            THEN 'DUPLICATE_OR_CONFLICTING_RESULTS'
        WHEN a.min_rule_version IS DISTINCT FROM
             q.rule_version
            THEN 'RULE_VERSION_MISMATCH'
        WHEN a.min_outcome IN ('PASS','FAIL')
         AND NOT COALESCE(
             a.all_have_evidence_refs,FALSE
         )
            THEN 'INCOMPLETE_EVIDENCE'
        WHEN a.min_outcome IN ('PASS','FAIL')
            THEN a.min_outcome
        WHEN a.min_outcome IN (
            'EVALUATION_ERROR','REFERENCE_NOT_READY',
            'REVIEW_REQUIRED'
        ) THEN a.min_outcome
        WHEN a.min_outcome='NOT_APPLICABLE'
            THEN 'N_A_NEEDS_APPLICABILITY_EVIDENCE'
        ELSE 'INDETERMINATE'
    END AS audited_outcome
FROM dq_mon_eval_runs AS t
JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=t.dataset_id
 AND e.source_day=t.source_day
JOIN dq_mon_expected_rules AS q
  ON q.dataset_id=t.dataset_id
 AND q.required
 AND q.applies_to='ALL_RECORDS'
 AND q.evaluation_mode='FULL_CENSUS'
LEFT JOIN dq_mon_rule_actual_rollup AS a
  ON a.run_id=t.run_id
 AND a.source_record_id=e.source_record_id
 AND a.source_version_id=e.source_version_id
 AND a.rule_id=q.rule_id;
```

**Giới hạn:** View cố ý chỉ làm **hai FULL_CENSUS/ALL_RECORDS rules** của fixture. Với window/group, conditional applicability, sampling hoặc dataset-level reconciliation cần expected manifest theo đúng scope/metric grain riêng. `evidence_ref` có mặt vẫn **chưa chứng minh artifact bytes đã được verify**; một cổng release thật cần kiểm integrity và quyền.

### 13.3. Kiểm 200 expected pairs ngày 09/12

```sql
SELECT
    source_day,audited_outcome,
    COUNT(*) AS expected_pair_n
FROM dq_mon_expected_pair_audit
WHERE dataset_id='orders_daily'
GROUP BY source_day,audited_outcome
ORDER BY source_day,audited_outcome;
```

**Kỳ vọng:**

| Ngày | Trạng thái audited pair | Số cặp |
| --- | --- | ---: |
| 07/12 | PASS | 200 |
| 08/12 | PASS | 198 |
| 08/12 | FAIL | 2 |
| 09/12 | PASS | **118** |
| 09/12 | EVALUATION_ERROR | 1 |
| 09/12 | REFERENCE_NOT_READY | 1 |
| 09/12 | NOT_EVALUATED | **80** |

**80 NOT_EVALUATED pairs** là do **40 source IDs chưa được nhận** nhân hai required rules. Nếu một rule execution cũng bị skip trên record đã capture, nó sẽ xuất hiện cùng trạng thái `NOT_EVALUATED` nhưng nguyên nhân khác; phải liên kết với raw capture để phân loại.

### 13.4. Tìm danh sách “nợ kiểm tra” chưa conclusive

```sql
SELECT
    source_record_id,
    source_version_id,
    rule_id,
    audited_outcome
FROM dq_mon_expected_pair_audit
WHERE dataset_id='orders_daily'
  AND source_day=DATE '2026-12-09'
  AND audited_outcome NOT IN ('PASS','FAIL')
ORDER BY source_record_id,rule_id;
```

**Kỳ vọng:** **82 rows**. Hai rows có result không conclusive ở `O-20261209-059` và `060` cho `CUSTOMER_REFERENCE_EXISTS`; 80 rows không có result ở source IDs 061–100. Không coi 82 là “82 bản ghi hỏng”: grain ở đây là **cặp record–rule**.

### 13.5. Tìm actual rule outputs ngoài expected matrix

```sql
SELECT
    a.run_id,a.source_record_id,
    a.source_version_id,a.rule_id,a.emission_n
FROM dq_mon_rule_actual_rollup AS a
LEFT JOIN dq_mon_expected_pair_audit AS e
  ON e.run_id=a.run_id
 AND e.source_record_id=a.source_record_id
 AND e.source_version_id=a.source_version_id
 AND e.rule_id=a.rule_id
WHERE a.run_id='R-20261209'
  AND e.rule_id IS NULL;
```

**Kỳ vọng:** 0 hàng ở fixture. Nếu engine phát rule ngoài manifest hoặc source không nằm trong ngày này, query phải phát hiện **unexpected result**. Các diagnostics optional cần một manifest/allowlist riêng, không âm thầm xóa.

## 14. PostgreSQL: tổng hợp ở record grain, không lấy tỷ lệ PASS trên mẫu thiếu

### 14.1. View record-level đầy đủ và mối liên hệ raw capture

```sql
CREATE VIEW dq_mon_record_audit AS
WITH per_record AS (
    SELECT
        dataset_id,source_day,run_id,
        source_record_id,source_version_id,
        COUNT(*) AS expected_rule_n,
        COUNT(*) FILTER (
            WHERE audited_outcome IN ('PASS','FAIL')
        ) AS conclusive_rule_n,
        BOOL_AND(
            audited_outcome IN ('PASS','FAIL')
        ) AS fully_conclusive,
        BOOL_OR(
            audited_outcome='FAIL'
        ) AS has_confirmed_fail
    FROM dq_mon_expected_pair_audit
    GROUP BY
        dataset_id,source_day,run_id,
        source_record_id,source_version_id
),
captured AS (
    SELECT DISTINCT
        dataset_id,source_day,
        source_record_id,source_version_id
    FROM dq_mon_raw_deliveries
    WHERE raw_durable
)
SELECT
    p.*,
    (c.source_record_id IS NOT NULL) AS captured,
    CASE
        WHEN c.source_record_id IS NULL
            THEN 'MISSING_SOURCE'
        WHEN NOT p.fully_conclusive
            THEN 'PENDING_OR_ERROR'
        WHEN p.has_confirmed_fail
            THEN 'COMPLETE_FAIL'
        ELSE 'COMPLETE_PASS'
    END AS record_state
FROM per_record AS p
LEFT JOIN captured AS c
  ON c.dataset_id=p.dataset_id
 AND c.source_day=p.source_day
 AND c.source_record_id=p.source_record_id
 AND c.source_version_id=p.source_version_id;
```

**Chú ý thứ tự ưu tiên:** Record chưa conclusive nhưng đã có một rule FAIL sẽ được gắn `PENDING_OR_ERROR` ở view minh họa này (không phải PASS). Trong cổng phát hành, một **confirmed critical FAIL vẫn có thể BLOCK ngay** trong khi pending obligations còn nguyên. Production nên lưu **hai cờ độc lập** `has_confirmed_fail` và `fully_conclusive` thay vì chỉ một state tổng.

### 14.2. Tổng hợp theo ngày

```sql
SELECT
    source_day,
    COUNT(*) AS expected_source_n,
    COUNT(*) FILTER (WHERE captured)
        AS captured_source_n,
    COUNT(*) FILTER (
        WHERE captured AND fully_conclusive
    ) AS fully_validated_source_n,
    COUNT(*) FILTER (
        WHERE fully_conclusive AND NOT has_confirmed_fail
    ) AS complete_pass_source_n,
    COUNT(*) FILTER (
        WHERE has_confirmed_fail
    ) AS confirmed_fail_source_n,
    COUNT(*) FILTER (
        WHERE NOT captured
    ) AS missing_source_n,
    COUNT(*) FILTER (
        WHERE captured AND NOT fully_conclusive
    ) AS captured_pending_n,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE captured)
          / NULLIF(COUNT(*),0),2
    ) AS capture_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE captured AND fully_conclusive
        ) / NULLIF(COUNT(*),0),2
    ) AS conclusive_dq_pct
FROM dq_mon_record_audit
WHERE dataset_id='orders_daily'
GROUP BY source_day
ORDER BY source_day;
```

**Kỳ vọng:**

| Day | Expected | Captured | Fully DQ | Complete PASS | Confirmed FAIL | Missing source | Captured pending |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 07/12 | 100 | 100 | 100 | 100 | 0 | 0 | 0 |
| 08/12 | 100 | 100 | 100 | 98 | 2 | 0 | 0 |
| 09/12 | 100 | 60 | **58** | **58** | 0 | **40** | **2** |

Ngày 09/12, `capture_pct=60%`, `conclusive_dq_pct=58%`. Những con số này có thể tính tự động với expected manifest **đúng**. Trong production cần bổ sung **quy tắc source manifest status, rule version/evidence verification, unexpected results và publication gating**.

### 14.3. Một tỷ lệ 100% dễ gây hiểu lầm

```sql
SELECT
    source_day,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE fully_conclusive
              AND NOT has_confirmed_fail
        ) / NULLIF(
            COUNT(*) FILTER (WHERE fully_conclusive),0
        ),2
    ) AS pass_rate_among_conclusive
FROM dq_mon_record_audit
WHERE dataset_id='orders_daily'
GROUP BY source_day
ORDER BY source_day;
```

**Kỳ vọng:** ngày 07/12 **100%**, ngày 08/12 **98%**, ngày 09/12 **100%**. Nhưng ngày 09/12 chỉ **58/100** expected source records có conclusive verdict. Tỷ lệ PASS trên **phần đã kiểm** không phải tỷ lệ business validity trên **toàn population** nếu những record chưa kiểm có thể bị thiên lệch.

### 14.4. Không biến lỗi reference thành lỗi nguồn

Hai outcomes của ngày 09/12:

```text
O-20261209-059 CUSTOMER_REFERENCE_EXISTS:
  EVALUATION_ERROR / REFERENCE_LOOKUP_TIMEOUT

O-20261209-060 CUSTOMER_REFERENCE_EXISTS:
  REFERENCE_NOT_READY / REFERENCE_SNAPSHOT_UNFINALIZED
```

Chúng là **trạng thái không thể kết luận**, không phải `FAIL` của dữ liệu nguồn. Alert và runbook phải phân tuyến tới reference/validation service owners. Khi reference khôi phục, cần **re-evaluate cùng source version và approved reference as-of**, ghi result/run mới theo policy; không tự chuyển sang PASS.

## 15. PostgreSQL: đánh giá độ tươi và sức khỏe telemetry

### 15.1. Worker heartbeat đang tươi không chứng minh data đủ

```sql
SELECT
    source_day,sampled_at,
    worker_heartbeat_at,collector_heartbeat_at,
    queue_depth_records,reference_service_state,
    ROUND(
        EXTRACT(
            EPOCH FROM sampled_at-worker_heartbeat_at
        )::numeric,0
    ) AS worker_heartbeat_age_s,
    ROUND(
        EXTRACT(
            EPOCH FROM sampled_at-collector_heartbeat_at
        )::numeric,0
    ) AS collector_heartbeat_age_s,
    CASE
        WHEN worker_heartbeat_at IS NULL
          OR sampled_at-worker_heartbeat_at
             > INTERVAL '60 seconds'
            THEN 'WORKER_HEARTBEAT_STALE'
        ELSE 'WORKER_HEARTBEAT_FRESH'
    END AS worker_health_signal
FROM dq_mon_telemetry
WHERE dataset_id='orders_daily'
ORDER BY source_day;
```

**Kỳ vọng:** cả ba ngày có worker heartbeat age=**20 giây**, collector heartbeat age=**10 giây**; health signal **WORKER_HEARTBEAT_FRESH**. Ngày 09/12 vẫn thiếu 40 source IDs và có 2 records chưa conclusive. **Health probe nói worker còn sống**, không phải data product đã có đủ và hợp lệ.

**Giới hạn:** Trong production, `sampled_at`/`heartbeat_at` cần đồng bộ clock/sai số cho phép. Nếu heartbeat timestamp **tương lai** so với sample, không được tự coi nó “rất mới”; phát hiện clock skew/instrumentation error. Query đơn giản trên chưa bắt future timestamps.

### 15.2. Độ trễ raw ingest khác độ trễ DQ

```sql
SELECT
    source_day,
    sampled_at,
    latest_raw_ingest_at,
    latest_dq_result_at,
    ROUND(
        EXTRACT(
            EPOCH FROM sampled_at-latest_raw_ingest_at
        )::numeric / 60.0,2
    ) AS minutes_since_latest_raw_ingest,
    ROUND(
        EXTRACT(
            EPOCH FROM sampled_at-latest_dq_result_at
        )::numeric / 60.0,2
    ) AS minutes_since_latest_dq_result
FROM dq_mon_telemetry
WHERE dataset_id='orders_daily'
ORDER BY source_day;
```

**Kỳ vọng:** ở cả ba ngày, `minutes_since_latest_raw_ingest=115` và `minutes_since_latest_dq_result=110` vì telemetry lấy lúc 02:00 UTC, raw vào 00:05 và evaluator kết quả lúc 00:10.

**Tuy nhiên không tự kết luận 115 phút là freshness SLA failure.** Đây là dữ liệu **batch theo ngày**; sau khi ngày đã đóng, không kỳ vọng cứ mỗi 5 phút có event mới. Phải dùng **expected_complete_by=01:00**, source manifest, event-time schedule và trạng thái finished. Với một stream liên tục, freshness SLO mới dựa trên nhịp tối thiểu và event-time watermark thích hợp.

### 15.3. Kiểm deadline của nguồn và coverage

```sql
WITH coverage AS (
    SELECT
        dataset_id,source_day,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (
            WHERE captured
        ) AS captured_n
    FROM dq_mon_record_audit
    GROUP BY dataset_id,source_day
)
SELECT
    d.source_day,
    d.expected_complete_by,
    t.sampled_at,
    c.expected_n,c.captured_n,
    CASE
        WHEN d.manifest_state <> 'FINALIZED'
            THEN 'MANIFEST_NOT_FINALIZED'
        WHEN t.sampled_at < d.expected_complete_by
            THEN 'BEFORE_DEADLINE'
        WHEN c.captured_n < c.expected_n
            THEN 'SOURCE_COMPLETENESS_SLO_BREACH'
        ELSE 'SOURCE_COVERAGE_MET_BY_DEADLINE_AS_OBSERVED'
    END AS source_deadline_state
FROM dq_mon_source_days AS d
JOIN dq_mon_telemetry AS t
  ON t.dataset_id=d.dataset_id
 AND t.source_day=d.source_day
JOIN coverage AS c
  ON c.dataset_id=d.dataset_id
 AND c.source_day=d.source_day
WHERE d.dataset_id='orders_daily'
ORDER BY d.source_day;
```

**Kỳ vọng:** 07/12 và 08/12 đạt source coverage tại ảnh **02:00**; 09/12 **SOURCE_COMPLETENESS_SLO_BREACH**, vì deadline 01:00 đã qua, hiện mới có 60/100. Cụm “AS_OBSERVED” nhấn mạnh query chỉ có **snapshot ở 02:00**, không có đủ timeline để chứng minh các source IDs đã xuất hiện **trước 01:00**. Muốn chứng minh “by deadline”, phải đối soát `ingested_at<=expected_complete_by` cho từng expected source, không chỉ count current.

### 15.4. Kiểm chính xác số source đến kịp hạn

```sql
SELECT
    d.source_day,
    d.expected_source_record_n,
    COUNT(e.source_record_id) FILTER (
        WHERE EXISTS (
            SELECT 1
            FROM dq_mon_raw_deliveries AS a
            WHERE a.dataset_id=e.dataset_id
              AND a.source_day=e.source_day
              AND a.source_record_id=e.source_record_id
              AND a.source_version_id=e.source_version_id
              AND a.raw_durable
              AND a.ingested_at <= d.expected_complete_by
        )
    ) AS distinct_expected_received_by_deadline
FROM dq_mon_source_days AS d
JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=d.dataset_id
 AND e.source_day=d.source_day
WHERE d.dataset_id='orders_daily'
GROUP BY d.source_day,d.expected_source_record_n
ORDER BY d.source_day;
```

**Kỳ vọng:** 100, 100, **60** nhận trước hạn; retry lúc 00:06 không làm tăng số distinct. Truy vấn dùng **source identities** từ manifest chứ không cộng attempts.

### 15.5. Collector stale phải tách khỏi source stale

Một collector không gửi metrics 40 phút có thể khiến data thực đã hoàn tất nhưng dashboard không biết. Một kiểm tra cần dùng **thời gian quan sát độc lập**:

```sql
SELECT
    sample_id,source_day,sampled_at,
    collector_heartbeat_at,
    CASE
        WHEN collector_heartbeat_at IS NULL
            THEN 'MONITOR_UNKNOWN'
        WHEN collector_heartbeat_at
             > sampled_at + INTERVAL '10 seconds'
            THEN 'CLOCK_SKEW_OR_BAD_TIMESTAMP'
        WHEN sampled_at-collector_heartbeat_at
             > INTERVAL '60 seconds'
            THEN 'MONITOR_STALE'
        ELSE 'MONITOR_FRESH_AT_SAMPLE'
    END AS monitor_state
FROM dq_mon_telemetry
WHERE dataset_id='orders_daily';
```

**Kỳ vọng fixture:** `MONITOR_FRESH_AT_SAMPLE` cho cả ba samples. Nhưng nếu **bây giờ** đã cách `sampled_at` nhiều giờ, những samples đó vẫn là **ảnh lịch sử**, **không phải trạng thái live**. Dashboard production cần so **trusted current collection clock** với `MAX(sampled_at)`; không chỉ so heartbeat với timestamp trong cùng sample.

## 16. PostgreSQL: quyết định theo bằng chứng và không bỏ qua nghĩa vụ

### 16.1. Phân loại kết quả theo ngày, không bù hard gates bằng điểm

```sql
WITH day_counts AS (
    SELECT
        dataset_id,source_day,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (WHERE captured)
            AS captured_n,
        COUNT(*) FILTER (
            WHERE captured AND fully_conclusive
        ) AS conclusive_n,
        COUNT(*) FILTER (
            WHERE has_confirmed_fail
        ) AS confirmed_fail_n,
        COUNT(*) FILTER (WHERE NOT captured)
            AS source_missing_n,
        COUNT(*) FILTER (
            WHERE captured AND NOT fully_conclusive
        ) AS evaluation_pending_n
    FROM dq_mon_record_audit
    WHERE dataset_id='orders_daily'
    GROUP BY dataset_id,source_day
)
SELECT
    d.source_day,
    c.expected_n,c.captured_n,c.conclusive_n,
    c.confirmed_fail_n,c.source_missing_n,
    c.evaluation_pending_n,
    CASE
        WHEN c.confirmed_fail_n > 0
            THEN 'BLOCKED_CONFIRMED_QUALITY_FAILURE'
        WHEN d.manifest_state <> 'FINALIZED'
          OR c.expected_n <> d.expected_source_record_n
            THEN 'INDETERMINATE_SOURCE_CONTEXT'
        WHEN c.source_missing_n > 0
            THEN 'INDETERMINATE_MISSING_SOURCE'
        WHEN c.evaluation_pending_n > 0
            THEN 'INDETERMINATE_EVALUATION'
        WHEN c.expected_n = 0
            THEN 'INDETERMINATE_EMPTY_SCOPE'
        WHEN r.run_state <> 'FINISHED'
            THEN 'INDETERMINATE_RUN_NOT_FINALIZED'
        ELSE 'PRECHECK_CLEAR_PENDING_OTHER_GATES'
    END AS monitoring_precheck
FROM day_counts AS c
JOIN dq_mon_source_days AS d
  ON d.dataset_id=c.dataset_id
 AND d.source_day=c.source_day
JOIN dq_mon_eval_runs AS r
  ON r.dataset_id=c.dataset_id
 AND r.source_day=c.source_day
ORDER BY d.source_day;
```

**Kỳ vọng:**

| Ngày | Monitoring precheck | Giải thích |
| --- | --- | --- |
| 07/12 | PRECHECK_CLEAR_PENDING_OTHER_GATES | Đủ 100 source, 2 required rules đều conclusive, 0 known FAIL |
| 08/12 | BLOCKED_CONFIRMED_QUALITY_FAILURE | 2 source records có verified FAIL |
| 09/12 | INDETERMINATE_MISSING_SOURCE | 40 source IDs chưa tới; 2 captured còn pending |

**Không biến `PRECHECK_CLEAR_PENDING_OTHER_GATES` thành quyền publish.** Query minh họa **chưa** xác minh artifact bytes, reference snapshot authority, dataset/window rules, schema/accuracy toàn diện, downstream approval và những rules khác. Khi có critical FAIL và đồng thời pending, cổng có thể **BLOCK** ngay nhưng vẫn phải giữ `pending_count` để không bỏ quên re-evaluation.

### 16.2. Tự bảo vệ khỏi trường hợp missing source bù duplicate

Nếu ngày 09/12 có 40 source identities thiếu nhưng một trong 60 delivered được retry 40 lần, `COUNT(delivery attempts)=100`, một phép đối soát dựa trên row count sẽ báo **đầy đủ giả**. Cần:

```text
expected set of (source_namespace,record_id,version)
   vs
observed distinct set at same cutoff

AND
duplicates/extra attempts
AND
unexpected keys
AND
content-conflict checks
```

### 16.3. Không bù thiếu rule bằng một rule PASS lặp lại

Nếu source record cần hai rules, nhưng chỉ có một rule PASS phát hai lần, `COUNT(results)=2` không chứng minh đầy đủ. `dq_mon_expected_pair_audit` phân biệt **một expected rule missing** và **một duplicated result key**, không lấy tổng làm chứng cứ.

### 16.4. Đặt expected data cùng với trạng thái freshness

```text
Daily as-of snapshot 2026-12-10 02:00 UTC
Producer manifest 2026-12-09: FINALIZED
Source deadline:                  01:00 UTC
Captured source IDs:             60 / 100
DQ fully conclusive:             58 / 100
Known critical FAIL:             0
Reference:                       DEGRADED
Consumer worker heartbeat:       FRESH
Monitor collector heartbeat:     FRESH AT SAMPLE
Publication:                     NOT_ELIGIBLE_FINAL
```

Đó là cách diễn đạt có ích cho người vận hành hơn một badge đơn `"green"`. Sự khác nhau giữa **liveness** và **data readiness** được giữ nguyên.

## 17. Java 17+: đo coverage từ nguồn kỳ vọng, không từ output đã lọc

Ví dụ sau chạy bằng **Java 17+ với JDK thuần** (không cần Kafka, Spring hay thư viện ngoài). Nó dựng **manifest giả lập**, **delivery attempts** và **rule results** có cùng các con số như PostgreSQL:

- 07/12: 100/100 captured, 100 fully conclusive, 100 complete PASS.
- 08/12: 100/100 captured, 100 fully conclusive, 2 confirmed FAIL.
- 09/12: 60 distinct captured từ 61 delivery attempts; 58 fully conclusive, 40 source missing, 2 reference rule unready/error.
- Quyết định ngày 09/12 là **INDETERMINATE_MISSING_SOURCE** dù observed complete pass rate của 58 conclusive records bằng 100%.

**Ranh giới:** Dữ liệu trong code được dựng tay từ các con số giáo dục, không có producer trust chain, source/object digest, rule engine production hay durable storage. `PRECHECK_CLEAR_PENDING_OTHER_GATES` là trạng thái minh họa, **không phải approval**.

### 17.1. Mã Java hoàn chỉnh

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class QualityMonitoringVsTestingDemo {
    enum Outcome {
        PASS,
        FAIL,
        EVALUATION_ERROR,
        REFERENCE_NOT_READY
    }

    record SourceKey(
        LocalDate sourceDay,
        String sourceRecordId,
        String sourceVersionId
    ) {}

    record Delivery(
        String attemptId,
        SourceKey source,
        boolean durable
    ) {}

    record RuleSpec(
        String ruleId,
        String ruleVersion,
        boolean required
    ) {}

    record RuleKey(
        SourceKey source,
        String ruleId
    ) {}

    record ResultEmission(
        String resultId,
        RuleKey ruleKey,
        String ruleVersion,
        Outcome outcome,
        String evidenceRef
    ) {}

    record DailySummary(
        LocalDate sourceDay,
        int expectedSources,
        int deliveryAttempts,
        int capturedDistinct,
        int fullyConclusiveSources,
        int completePassSources,
        int confirmedFailedSources,
        int missingSources,
        int capturedPending,
        int expectedRulePairs,
        int conclusiveRulePairs,
        int duplicateDeliveryAttempts,
        int unexpectedCapturedKeys,
        int unexpectedResultKeys,
        int duplicateResultKeys,
        String precheckDecision
    ) {
        double sourceCoveragePct() {
            return expectedSources == 0
                ? Double.NaN
                : 100.0 * capturedDistinct / expectedSources;
        }

        double conclusiveCoveragePct() {
            return expectedSources == 0
                ? Double.NaN
                : 100.0 * fullyConclusiveSources / expectedSources;
        }

        double passRateAmongConclusivePct() {
            return fullyConclusiveSources == 0
                ? Double.NaN
                : 100.0 * completePassSources
                    / fullyConclusiveSources;
        }
    }

    static final RuleSpec AMOUNT =
        new RuleSpec(
            "AMOUNT_NONNEGATIVE", "1.0.0", true
        );

    static final RuleSpec CUSTOMER_REF =
        new RuleSpec(
            "CUSTOMER_REFERENCE_EXISTS", "1.0.0", true
        );

    static String sourceId(LocalDate day, int n) {
        String date = String.format(
            "%04d%02d%02d",
            day.getYear(), day.getMonthValue(),
            day.getDayOfMonth()
        );
        return "O-" + date + "-"
            + String.format("%03d", n);
    }

    static Set<SourceKey> expectedFor(LocalDate day) {
        Set<SourceKey> result = new HashSet<>();
        for (int n = 1; n <= 100; n++) {
            result.add(new SourceKey(
                day, sourceId(day,n), "V1"
            ));
        }
        return Set.copyOf(result);
    }

    static List<Delivery> deliveryFixture(
        List<LocalDate> days
    ) {
        List<Delivery> deliveries = new ArrayList<>();
        LocalDate affectedDay = LocalDate.of(
            2026, 12, 9
        );
        for (LocalDate day : days) {
            int n = day.equals(affectedDay) ? 60 : 100;
            for (int i = 1; i <= n; i++) {
                SourceKey key = new SourceKey(
                    day, sourceId(day,i), "V1"
                );
                deliveries.add(new Delivery(
                    "A1-" + key.sourceRecordId(),
                    key, true
                ));
            }
        }
        SourceKey retried = new SourceKey(
            affectedDay,
            sourceId(affectedDay,42), "V1"
        );
        deliveries.add(new Delivery(
            "A2-" + retried.sourceRecordId(),
            retried, true
        ));
        return List.copyOf(deliveries);
    }

    static int trailingSourceNumber(SourceKey key) {
        return Integer.parseInt(
            key.sourceRecordId()
                .substring(key.sourceRecordId().length() - 3)
        );
    }

    static Outcome simulatedRuleOutcome(
        SourceKey key, RuleSpec rule
    ) {
        LocalDate day8 = LocalDate.of(2026,12,8);
        LocalDate day9 = LocalDate.of(2026,12,9);
        int n = trailingSourceNumber(key);

        if (key.sourceDay().equals(day8)
                && n == 13
                && rule.ruleId().equals(
                    AMOUNT.ruleId()
                )) {
            return Outcome.FAIL;
        }
        if (key.sourceDay().equals(day8)
                && n == 14
                && rule.ruleId().equals(
                    CUSTOMER_REF.ruleId()
                )) {
            return Outcome.FAIL;
        }
        if (key.sourceDay().equals(day9)
                && n == 59
                && rule.ruleId().equals(
                    CUSTOMER_REF.ruleId()
                )) {
            return Outcome.EVALUATION_ERROR;
        }
        if (key.sourceDay().equals(day9)
                && n == 60
                && rule.ruleId().equals(
                    CUSTOMER_REF.ruleId()
                )) {
            return Outcome.REFERENCE_NOT_READY;
        }
        return Outcome.PASS;
    }

    static List<ResultEmission> resultFixture(
        List<Delivery> deliveries,
        List<RuleSpec> rules
    ) {
        Set<SourceKey> distinctDurable = new HashSet<>();
        for (Delivery attempt : deliveries) {
            if (attempt.durable()) {
                distinctDurable.add(attempt.source());
            }
        }

        List<ResultEmission> output = new ArrayList<>();
        for (SourceKey key : distinctDurable) {
            for (RuleSpec rule : rules) {
                Outcome outcome =
                    simulatedRuleOutcome(key,rule);
                String resultId = "RES-"
                    + key.sourceRecordId()
                    + "-" + rule.ruleId();
                output.add(new ResultEmission(
                    resultId,
                    new RuleKey(key,rule.ruleId()),
                    rule.ruleVersion(),outcome,
                    "restricted:dq/" + resultId
                ));
            }
        }
        return List.copyOf(output);
    }

    static boolean isConclusive(Outcome outcome) {
        return outcome == Outcome.PASS
            || outcome == Outcome.FAIL;
    }

    static DailySummary summarize(
        LocalDate day,
        Set<SourceKey> expected,
        List<Delivery> allDeliveries,
        List<ResultEmission> allResults,
        List<RuleSpec> approvedRules
    ) {
        Objects.requireNonNull(day);
        Objects.requireNonNull(expected);
        Objects.requireNonNull(allDeliveries);
        Objects.requireNonNull(allResults);
        Objects.requireNonNull(approvedRules);

        List<RuleSpec> required = approvedRules.stream()
            .filter(RuleSpec::required)
            .toList();
        if (required.isEmpty()) {
            throw new IllegalStateException(
                "Empty required-rule manifest"
            );
        }

        int attempts = 0;
        Set<SourceKey> capturedAll = new HashSet<>();
        for (Delivery d : allDeliveries) {
            if (!d.source().sourceDay().equals(day)) {
                continue;
            }
            attempts++;
            if (d.durable()) {
                capturedAll.add(d.source());
            }
        }

        Map<RuleKey,List<ResultEmission>> actual =
            new HashMap<>();
        for (ResultEmission r : allResults) {
            if (!r.ruleKey().source().sourceDay()
                    .equals(day)) {
                continue;
            }
            actual.computeIfAbsent(
                r.ruleKey(), ignored -> new ArrayList<>()
            ).add(r);
        }

        Set<SourceKey> capturedExpected = new HashSet<>(
            capturedAll
        );
        capturedExpected.retainAll(expected);
        int unexpectedCaptured = capturedAll.size()
            - capturedExpected.size();
        int duplicateDeliveryAttempts = attempts
            - capturedAll.size();

        Set<String> requiredRuleIds = new HashSet<>();
        for (RuleSpec spec : required) {
            if (!requiredRuleIds.add(spec.ruleId())) {
                throw new IllegalStateException(
                    "Duplicate rule in policy"
                );
            }
        }

        int unexpectedResultKeys = 0;
        int duplicatedResultKeys = 0;
        for (Map.Entry<RuleKey,List<ResultEmission>> entry
                : actual.entrySet()) {
            RuleKey key = entry.getKey();
            if (!expected.contains(key.source())
                    || !requiredRuleIds.contains(
                        key.ruleId()
                    )) {
                unexpectedResultKeys++;
            }
            if (entry.getValue().size() > 1) {
                duplicatedResultKeys++;
            }
        }

        int conclusiveSourceN = 0;
        int completePassSourceN = 0;
        int confirmedFailedSourceN = 0;
        int conclusiveRulePairN = 0;
        int capturedPendingN = 0;

        for (SourceKey source : expected) {
            boolean captured = capturedExpected.contains(
                source
            );
            boolean allConclusive = captured;
            boolean anyFail = false;

            for (RuleSpec spec : required) {
                RuleKey logical = new RuleKey(
                    source,spec.ruleId()
                );
                List<ResultEmission> results =
                    actual.get(logical);

                if (results == null
                        || results.size() != 1) {
                    allConclusive = false;
                    continue;
                }

                ResultEmission r = results.get(0);
                boolean trustedMetadata =
                    spec.ruleVersion().equals(
                        r.ruleVersion()
                    )
                    && r.evidenceRef() != null
                    && !r.evidenceRef().isBlank();

                if (!trustedMetadata
                        || !isConclusive(r.outcome())) {
                    allConclusive = false;
                    continue;
                }

                // Count expected-pair verdicts, not attempts.
                conclusiveRulePairN++;
                if (r.outcome() == Outcome.FAIL) {
                    anyFail = true;
                }
            }

            if (allConclusive) {
                conclusiveSourceN++;
                if (!anyFail) {
                    completePassSourceN++;
                }
            }
            if (anyFail) {
                confirmedFailedSourceN++;
            }
            if (captured && !allConclusive) {
                capturedPendingN++;
            }
        }

        int missingN = expected.size()
            - capturedExpected.size();
        String decision;
        if (confirmedFailedSourceN > 0) {
            decision = "BLOCKED_CONFIRMED_QUALITY_FAILURE";
        } else if (unexpectedCaptured > 0
                || unexpectedResultKeys > 0
                || duplicatedResultKeys > 0) {
            decision = "INDETERMINATE_INTEGRITY_OR_SCOPE";
        } else if (missingN > 0) {
            decision = "INDETERMINATE_MISSING_SOURCE";
        } else if (capturedPendingN > 0) {
            decision = "INDETERMINATE_EVALUATION";
        } else {
            decision = "PRECHECK_CLEAR_PENDING_OTHER_GATES";
        }

        return new DailySummary(
            day,expected.size(),attempts,
            capturedExpected.size(),conclusiveSourceN,
            completePassSourceN,confirmedFailedSourceN,
            missingN,capturedPendingN,
            expected.size()*required.size(),
            conclusiveRulePairN,
            duplicateDeliveryAttempts,
            unexpectedCaptured,unexpectedResultKeys,
            duplicatedResultKeys,decision
        );
    }

    static void verifyFixture(DailySummary s) {
        LocalDate day9 = LocalDate.of(2026,12,9);
        if (!s.sourceDay().equals(day9)) {
            return;
        }
        if (s.expectedSources() != 100
                || s.deliveryAttempts() != 61
                || s.capturedDistinct() != 60
                || s.fullyConclusiveSources() != 58
                || s.completePassSources() != 58
                || s.confirmedFailedSources() != 0
                || s.missingSources() != 40
                || s.capturedPending() != 2
                || s.expectedRulePairs() != 200
                || s.conclusiveRulePairs() != 118
                || s.duplicateDeliveryAttempts() != 1) {
            throw new AssertionError(
                "Monitoring fixture mismatch"
            );
        }
    }

    public static void main(String[] args) {
        List<LocalDate> days = List.of(
            LocalDate.of(2026,12,7),
            LocalDate.of(2026,12,8),
            LocalDate.of(2026,12,9)
        );
        List<RuleSpec> rules = List.of(
            AMOUNT,CUSTOMER_REF
        );
        List<Delivery> deliveries =
            deliveryFixture(days);
        List<ResultEmission> results =
            resultFixture(deliveries,rules);

        for (LocalDate day : days) {
            DailySummary summary = summarize(
                day,expectedFor(day),
                deliveries,results,rules
            );
            verifyFixture(summary);
            System.out.printf(
                "%s expected=%d captured=%d fully=%d "
                + "confirmedFail=%d missing=%d pending=%d "
                + "passRateAmongConclusive=%.2f%% %s%n",
                day,
                summary.expectedSources(),
                summary.capturedDistinct(),
                summary.fullyConclusiveSources(),
                summary.confirmedFailedSources(),
                summary.missingSources(),
                summary.capturedPending(),
                summary.passRateAmongConclusivePct(),
                summary.precheckDecision()
            );
        }
    }
}
```

### 17.2. Kỳ vọng output

```text
2026-12-07 expected=100 captured=100 fully=100 confirmedFail=0 missing=0 pending=0 passRateAmongConclusive=100.00% PRECHECK_CLEAR_PENDING_OTHER_GATES
2026-12-08 expected=100 captured=100 fully=100 confirmedFail=2 missing=0 pending=0 passRateAmongConclusive=98.00% BLOCKED_CONFIRMED_QUALITY_FAILURE
2026-12-09 expected=100 captured=60 fully=58 confirmedFail=0 missing=40 pending=2 passRateAmongConclusive=100.00% INDETERMINATE_MISSING_SOURCE
```

Trong source code, `verifyFixture` là **một test bất biến rất nhỏ** trên ví dụ ngày 09/12: nếu ai đó đổi count hoặc logic khiến mất số pending, chương trình ném `AssertionError`. Nhưng nó không thay bộ unit/integration/golden tests đầy đủ cho chính monitoring engine.

### 17.3. Điều code minh họa đúng

1. Expected universe đến từ `expectedFor(day)`, **độc lập với captured list**.
2. Delivery attempts được đếm **riêng** với distinct captured source identities.
3. Một source record cần **hai required rule verdicts**; một PASS không bù một reference unready.
4. `RuleKey` có source version và rule ID, ngăn nhầm attempts với logical outcomes.
5. Duplicate result emissions không bị ghi đè: `Map<RuleKey,List<ResultEmission>>`.
6. Không có result ⇒ source chưa đủ DQ, không tự PASS.
7. `EVALUATION_ERROR` và `REFERENCE_NOT_READY` không được đếm là confirmed source FAIL.
8. Một critical FAIL đã xác minh có thể chặn trước dù có pending, nhưng các số pending vẫn ở summary.
9. Percentage trên denominator=0 trả `NaN` thay vì 100%; production nên xuất **N/A/UNKNOWN** có lý do, không đưa NaN tùy tiện vào UI.
10. Precheck không gán quyền publish và không tuyên đo được mọi dimensions.

### 17.4. Các giới hạn phải sửa nếu dùng với hệ thật

| Giới hạn của demo | Khi production cần bổ sung |
| --- | --- |
| Expected IDs sinh `1..100` bằng Java | Approved producer manifest và immutable identity frame |
| Deliveries là in-memory list | Durable raw capture, broker/source ledger, offset/replay semantics |
| Rule results được mô phỏng | Evaluator thật, evidence artifacts, policy/applicability |
| Rule versions hardcoded | Approved versioned rule registry và config snapshot |
| Evidence chỉ là chuỗi ref | Digest/object version, content verification, restricted access |
| Chưa so payload fingerprints | Compare-on-conflict cho replay cùng logical source key |
| Không có metric timestamps | Event/ingest/validate/publish clocks, SLO cutoff/watermarks |
| Không có partial conditional scope | Manifest rules theo tenant/record/window/dataset |
| Không có nhiều test runs/corrections | Run ID, as-of, supersedes, append-only history |
| Chưa phân tích source/consumer lineages | Downstream impact graph và owner routing |
| Không có monitor health | Telemetry freshness và collector heartbeat |
| Chưa có release authority | Approval, hard gates, privacy/retention và audit |

**Lưu ý đặc biệt:** Việc gọi `Set.copyOf` để dedup source deliveries là đúng **khi đếm logical source keys**, nhưng **không có nghĩa duplicate delivery attempt đã được phép bỏ khỏi audit**. Code giữ `List<Delivery>` và `duplicateDeliveryAttempts` riêng; production còn phải so **content fingerprint**, nếu cùng key nhưng bytes khác phải mở integrity incident.

## 18. Đặt baseline và ngưỡng cảnh báo một cách có căn cứ

### 18.1. Ba nhóm ngưỡng

| Nhóm | Ví dụ | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Business hard rule** | Không được phát hành khi thiếu critical partition | Rõ nghĩa, fail-closed | Cần source expected manifest đáng tin |
| **Static threshold/SLO** | Capture coverage ≥99,5% trước deadline | Dễ audit, ổn định | Có thể không phù hợp mọi tenant/ngày |
| **Adaptive/anomaly baseline** | Volume giảm hơn mức biến động bình thường của cùng thứ trong tuần | Phát hiện thay đổi chưa biết | Phụ thuộc seasonality, lịch, số mẫu, drift |

Một sản phẩm nên dùng **kết hợp**: hard gate bắt vi phạm contract, ngưỡng SLO cho độ tin cậy vận hành, anomaly detection để tìm những thay đổi chưa có rule rõ. **Không tự biến anomaly score thành chứng cứ dữ liệu sai.**

### 18.2. Ví dụ static threshold trên source capture

Giả sử giả định SLO source coverage ≥99% lúc 01:00 UTC, khi manifest đã FINALIZED. Với ngày 09/12 ở 02:00, `60/100=60%` **vi phạm rõ**. Nhưng:

- Trước deadline, phải ghi trạng thái **PROVISIONAL/IN_PROGRESS**; không nổ critical incident quá sớm nếu lịch upstream cho phép gửi tới 01:00.
- Sau deadline, tiếp tục ghi cả số missing IDs và tuổi missing; không chỉ nêu 40%.
- Nếu manifest chưa chốt, “60/100” chưa chắc là mẫu số hợp lệ; cần báo **UNKNOWN_SOURCE_FRAME** và điều tra contract.
- Một threshold 99% không thay cổng hard gate **0 missing critical IDs** nếu có.

### 18.3. Adaptive baseline phải xét lịch

Giả định volume các **thứ Ba** trước đó:

```text
900, 960, 940, 930, 970, 950, 945, 955
```

Một thứ Ba mới chỉ có 600 records có thể là anomaly đáng điều tra. Nhưng không nên:

```text
Compare 600 to yesterday=200
-> conclude +200% increase -> healthy
```

vì hôm qua có thể là ngày nghỉ. Cần:

1. Chọn **comparable windows** cùng timezone/tenant/source/calendar.
2. Ghi seasonality, holiday/promotional windows và thay đổi sản phẩm.
3. Có minimum baseline sample count và cách xử lý outlier/previous incidents.
4. Không dùng cùng dữ liệu bị sự cố tạo baseline cho chính sự cố.
5. Áp policy điều chỉnh baseline có owner/version, không cập nhật tự động không audit.

Với chỉ **hai ngày lịch sử** 100 và 100 trong SQL fixture, không đủ bằng chứng để xây mô hình thống kê đáng tin. Có thể dùng để minh họa **volume drop 40%**, nhưng **không** gọi đó là p-value, confidence interval hay anomaly probability.

### 18.4. Absolute vs relative change

```text
Previous comparable expected volume: 100
Current captured volume:             60
Absolute delta:                     -40 records
Relative delta:                     -40%
```

Nếu expected volume chỉ 2, giảm từ 2 còn 1 là -50% nhưng có thể do variation tự nhiên; nếu expected 10 triệu, giảm 1% là 100.000 records có thể gây tác động lớn. Alert nên cân nhắc **absolute impact, relative change, business criticality và confidence**.

### 18.5. Histogram và phân bố cần phân đoạn đúng

Một tỷ lệ null tăng từ 0,1% lên 2% là tín hiệu mạnh khi cùng source schema/mix. Nếu một tenant lớn vừa mở rộng với field optional, tỷ lệ tổng thể thay đổi nhưng từng phân khúc vẫn bình thường (*mix shift*). Nên đo:

```text
null_rate by schema_version,tenant,country,source_day
invalid_amount_rate by currency/business_type
customer_reference_match_rate by reference_version
duplicate_group_rate by source_identity_scope
```

Nhưng **đừng gắn mỗi customer_id hoặc order_id làm metric label** (cardinality và privacy). Dùng dimensions có giới hạn, drill-down tới restricted evidence khi cần.

### 18.6. Hysteresis và cảnh báo bền

Một chỉ số dao động quanh ngưỡng 95% có thể khiến alert bật/tắt liên tục:

```text
Fire when coverage < 95% for 3 consecutive finalized checks.
Resolve when coverage >= 98% for 2 consecutive checks.
```

Đây là **ví dụ minh họa**, không phù hợp mọi critical source gate. Với sự kiện bắt buộc phải có 100% trước cutoff, chỉ cần một missing critical partition sau deadline có thể phải cảnh báo ngay. **Hysteresis giúp giảm ồn**, không được biến **cổng hard gate** thành sự chờ đợi bỏ qua vi phạm.

## 19. Cảnh báo có hành động: severity, owner và impact

### 19.1. Mỗi alert cần một contract

Một alert hữu ích nên có:

```yaml
alert_id: DQ_SOURCE_COVERAGE_BELOW_DEADLINE
data_product: orders_daily
source_day_utc: 2026-12-09
trigger:
  manifest_state: FINALIZED
  after_deadline: true
  source_capture_coverage_below: 0.99
observed:
  expected_source_count: 100
  captured_distinct_count: 60
  missing_source_count: 40
severity: CRITICAL
owner_role: source_ingestion_oncall
evidence_ref: restricted:reconciliation/2026-12-09
runbook_ref: restricted:runbooks/dq-source-gap
```

**Các giá trị là mô phỏng.** Trong production, alert thêm event IDs, first_seen/last_seen, repeat/suppression reason, metric source freshness, tenant, policy version, impacted downstream products và acknowledgment; không cho alert im lặng tự giải quyết nếu nguồn còn thiếu.

### 19.2. Ma trận signal→triage

| Signal | Khả năng nguyên nhân | Kiểm tra tiếp | Owner đầu tiên |
| --- | --- | --- | --- |
| Expected 100, captured 60 | Producer/ingestion/source gap | Manifest, broker deliveries, raw ledger | Producer + ingestion |
| Captured 60, evaluated 58 | Validator/reference pending | Rule attempts, reference state, queue | DQ/platform |
| Worker heartbeat healthy, data stale | Chỉ liveness tốt | Event vs ingest vs validation timestamps | Data product/oncall |
| Monitor heartbeat stale | Collector/exporter mất tín hiệu | Scrape, collector queue, telemetry sink | Observability platform |
| DQ FAIL tăng, coverage đầy đủ | Nguồn có lỗi thật hoặc rule đổi | Source samples, rule version, ref | Data steward |
| DQ FAIL giảm đột ngột, coverage giảm | Lọc/bỏ qua phần khó kiểm | Expected source/rule matrix | DQ QA |
| Schema mismatch tăng sau deploy | Producer contract đổi hoặc parser bug | Schema registry, raw version | Producer/schema owner |
| Reference-not-ready tăng | Reference snapshot chậm, timeout | Ref as-of, QPS, circuit breaker | Reference owner |
| Duplicate attempts tăng | Retry/ack/sink backpressure | Attempt ledger, content fingerprint | Ingestion/platform |
| Business totals drift nhưng count ổn | Mapping/accuracy/join fan-out | Grain-specific reconciliation | Data engineering |
| Dataset-level rule không chạy | Orchestration missing window/partition | Expected rule manifest, watermark | DQ rule owner |
| Published output khi pending required gates | Release policy breach | Publication ledger, approvals | Data product/release |

### 19.3. Severity theo hậu quả, không chỉ theo phần trăm

Một missing source record thuộc **settlement ledger** có thể nghiêm trọng hơn 1.000 missing debug events. Một số tiền bị nhân đôi có thể nghiêm trọng hơn 30% traffic tăng do khuyến mại hợp lệ. Severity nên căn cứ:

- Contract của data product, criticality của field/record/window.
- Số consumers bị ảnh hưởng, khả năng rollback/replay.
- Độ trễ tới deadline, broker/source retention.
- Dữ liệu đã **được phát hành hoặc dùng ra quyết định** chưa.
- Có **confirmed rule FAIL** hay chỉ **unknown signal**.
- Có bằng chứng đáng tin hay telemetry đang stale.

**Không chấm criticality theo “giá trị metric đỏ lớn nhất”** khi so những metrics khác đơn vị và grain.

### 19.4. Tránh alert storm và che sự cố gốc

Nếu một reference store outage khiến 500 rule evaluations `REFERENCE_NOT_READY`, tạo 500 trang on-call có thể không hữu ích. Nên:

```text
Incident grouping key:
  reference_service + reference_version
  + region + first_seen_window

Impacted scope:
  affected data products
  affected required rules
  pending distinct source record count
```

Vẫn cần giữ **record-level evidence** để re-evaluate sau hồi phục. Gộp alerts **không** nghĩa dedup/delete findings hoặc biến 500 pending thành một source defect.

## 20. Runbook điều tra trạng thái “test xanh, production không đủ”

### Bước 1 — Chốt thời điểm, mục đích và phạm vi

Lập incident với:

```text
data product and consumers
source day/window + timezone
approved source manifest/version
expected IDs/partitions count
raw capture cutoff
rule manifest/versions
evaluation run/as-of
last-known telemetry refresh and health
release status
```

Nếu production chưa đến deadline, phân biệt `IN_PROGRESS` với `BREACH`. Nếu monitor đã quá stale, **không dùng số cũ kết luận hiện tại**.

### Bước 2 — Phân biệt ba kiểu thiếu

1. **Missing producer/source:** Không có record trong producer/source commitment/delivery. Kiểm producer manifest, scheduled exports, upstream outage.
2. **Missing ingestion:** Producer nói đã gửi, broker/source có evidence nhưng raw ledger không có. Kiểm partitions/offsets, consumer commits, DLQ và retries.
3. **Missing evaluation:** Raw durable có nhưng required results không conclusive. Kiểm rule executor, reference availability, evidence sink, schema/gating.

Khi chưa biết gốc, ghi `SOURCE_NOT_OBSERVED_AT_CUTOFF` thay vì gán ngay lỗi “producer không gửi”.

### Bước 3 — Chạy đối soát source hai chiều

- Expected→captured: tìm IDs còn thiếu.
- Captured→expected: tìm unexpected IDs.
- Attempts→distinct: tìm retries/duplicates.
- Same logical key→content fingerprint: phát hiện conflicting payload.
- Declared manifest count→listed expected IDs: kiểm source frame.

Ở fixture ngày 09/12, missing 061–100 và duplicate attempt 042 phải hiện riêng. **Không dùng `COUNT(*)=61` để nói đã nhận 61 orders**.

### Bước 4 — Kiểm full required-rule coverage

- Expected source×required rules từ approved manifest.
- Actual results, outcome, version, evidence và attempts.
- Các cặp thiếu result, duplicate, error, reference not ready, N/A không có chứng cứ.
- Đối chiếu rule-level và record-level grain.
- Đánh dấu **confirmed defects** tách khỏi **unknown evaluations**.

Ở fixture, 82 required rule pairs chưa conclusive nhưng chỉ 42 records chưa fully evaluated; phải ghi đúng đơn vị.

### Bước 5 — Dùng telemetry để giải thích lag, không thay DQ verdict

```mermaid
flowchart TD
    A["Production data missing or delayed"] --> B{"Producer manifest finalized and trusted?"}
    B -->|"Không"| C["SOURCE_FRAME_UNKNOWN: validate manifest/authority"]
    B -->|"Có"| D{"Expected source IDs all in raw ledger?"}
    D -->|"Không"| E["Source/ingestion branch: broker, manifest, retries, retention"]
    D -->|"Có"| F{"All mandatory DQ verdicts conclusive?"}
    F -->|"Không"| G["Evaluator/reference/evidence branch"]
    F -->|"Có"| H{"Any confirmed critical FAIL?"}
    H -->|"Có"| I["BLOCK + business/source remediation"]
    H -->|"Không"| J["Check dataset/window gates, lineage and approvals"]
    E --> K["Evidence/impact/owner incident"]
    G --> K
    I --> K
```

Khi monitor liveness healthy mà dữ liệu thiếu, không tăng worker threads theo phản xạ: nguyên nhân có thể ở **source producer** và một số events **không nằm trong queue** để worker xử lý.

### Bước 6 — Bảo vệ data product và downstream

- Chặn/giữ **FINAL publish** nếu thiếu critical source hoặc required DQ outcomes.
- Nếu policy cho phép **PROVISIONAL**, ghi đầy đủ scope, coverage, unknowns, downstream restrictions, owner và deadline recheck.
- Thông báo consumers đã nhận dữ liệu incomplete; lập correction/retraction/version plan.
- Không tự xóa record invalid khỏi denominator rồi báo “100% pass”.
- Không dùng telemetry missing =0 làm chứng cứ job đã chạy khi collector đang mất tín hiệu.

### Bước 7 — Replay/reprocess và đối soát sau hồi phục

```text
Verify source version/retention and replay rights
  -> capture missing source with source identity
  -> rerun required validation with pinned reference as-of
  -> persist verdict + evidence + disposition
  -> recalculate source and DQ coverage at new cutoff
  -> reconcile corrections with downstream outputs
  -> record final decision in a NEW versioned run
```

Không overwrite as-of decision cũ: nếu ngày 09/12 trễ cutoff rồi được backfill thành 100/100 ngày 11/12, **tình trạng final coverage hiện tại có thể tốt hơn**, nhưng **SLO breach lịch sử** vẫn phải lưu để đo độ tin cậy.

### Bước 8 — Bổ sung regression test ngăn sự cố lặp

Sự cố production phải tạo những ca kiểm:

- Missing 40 source IDs nhưng tất cả captured PASS.
- One delivery retry bù một missing row count.
- Một required rule chưa chạy nhưng validator process exit=0.
- Reference timeout không biến thành PASS.
- Monitoring collector stale không được giữ green trạng thái cũ.
- Downstream không publish FINAL khi source gap.

Đây là **vòng phản hồi từ observability về test design**, không đơn thuần là tăng số dashboard.

## 21. Batch, streaming và CDC: cùng khái niệm nhưng khác cách đo

### 21.1. Batch theo lịch và cam kết nguồn

Một batch `orders_daily` có thể có:

```text
day D data emitted by producer until D+1 00:45 UTC
manifest finalized at D+1 00:50 UTC
source capture deadline D+1 01:00 UTC
required DQ decision deadline D+1 01:15 UTC
publish deadline D+1 01:30 UTC
```

Các mốc khác nhau tạo ra **ba SLI timeliness**:

1. **Producer/source timeliness:** producer hoàn thành và manifest chốt đúng lịch.
2. **Ingestion timeliness:** mọi expected sources được capture durable đúng giờ.
3. **Validation/publication timeliness:** DQ verdict đủ và data product phát hành đúng thời điểm.

Batch có thể **nguồn giao đúng giờ nhưng DQ chậm** hoặc **DQ xử lý nhanh nhưng upstream giao thiếu**. Một test validator trên fixture không thể thay ba phép đo thời gian này.

### 21.2. Stream liên tục thường không biết trước tổng events

Không có final producer manifest theo ngày trong nhiều stream. Khi đó các tín hiệu thay thế có thể gồm:

- Producer event rate/heartbeat và committed sequence.
- Broker append positions, consumer fetch positions và durable capture checkpoints.
- Partition liveness, watermark, ingestion/event time gaps.
- Inflight/pending DQ validations, oldest pending age, queue/backpressure state.
- Downstream version/retraction/correction events.

**Cẩn thận:** Offset differences không phải lúc nào bằng số business records (Kafka compaction/gaps, transactional visibility, một message chứa nhiều business records). Ghi **units và broker semantics**, dùng source/delivery ledger khi cần chính xác.

### 21.3. Stream freshness và watermark không phải cùng metric

```text
latest event_at seen         = 10:00
latest broker_append_at      = 10:03
latest raw_ingested_at       = 10:04
latest fully_validated_at    = 09:57
event-time watermark        = 09:45
current clock               = 10:10
```

Tùy nghĩa:

- **Event freshness of observed events:** 10 phút từ latest event_at, nhưng **không chứng minh mọi events trước 10:00 đều đến**.
- **Raw ingestion recency:** 6 phút từ latest raw ingest.
- **Validation completion recency:** 13 phút từ latest fully-validated event.
- **Watermark gap:** 25 phút nếu so current clock với watermark, theo operator semantics.

Một watermark chỉ là **cam kết/ước lượng tiến độ event-time theo framework và producer assumptions**; `MAX(event_at)` không tự chứng minh completeness của cửa sổ. Tests phải bảo đảm rule vận hành đúng khi late events/out-of-order.

### 21.4. CDC có bản cập nhật một phần

Đối với `PATCH`:

```json
{
  "entity_id": "A-001",
  "operation": "PATCH",
  "change_sequence": 123,
  "changed_fields": {"address_city": "HCM"}
}
```

Không được coi những trường **không có trong PATCH** là thiếu field trong **full entity snapshot**. Monitoring phải hiểu `operation type`, `base_version`, `change_sequence`, snapshot rebuild policy và tombstone semantics; test trên một **full row** có thể PASS nhưng CDC assembler production vẫn sai.

### 21.5. Schema evolution có thể làm metrics thay đổi hợp lệ

Khi schema V1 chuyển sang V2, ví dụ một field mới optional được thêm, null rate có thể tăng do records cũ. Cần phân đoạn `schema_version` và chạy **contract/migration tests** để xác nhận expected behavior. Không tự tắt null-rate alert; phải review **nghĩa business của thay đổi** và ghi baseline version.

### 21.6. Empty population có thể hợp lệ, không tự FAIL

Một ngày nghỉ thật sự có **0 expected orders** theo manifest đáng tin. `0 captured/0 expected` không phải **100% coverage theo phép chia số học**. Có thể có trạng thái:

```text
source_scope_state = VALID_EMPTY
manifest_state     = FINALIZED
coverage_pct       = N/A
release_gate       = PASS only if empty is allowed by business policy
```

Nếu không có manifest và bảng raw rỗng, trạng thái phải là **UNKNOWN**, không được gọi VALID_EMPTY. Một hệ giám sát tốt phân biệt **không có việc theo lịch** và **pipeline mất nguồn**.

## 22. Trôi phân bố (drift), anomaly và điều mà test không tự bắt được

### 22.1. Test schema vẫn PASS nhưng phân bố thay đổi

Giả sử field `payment_method` có ba giá trị hợp lệ. Các tests kiểm `IN ('CARD','BANK','WALLET')` đều PASS. Nhưng tỷ trọng production:

| Payment method | Baseline đã chốt | Hôm nay |
| --- | ---: | ---: |
| CARD | 50% | 90% |
| BANK | 30% | 7% |
| WALLET | 20% | 3% |

Không có giá trị sai domain, nhưng có **distribution drift**. Nguyên nhân có thể là campaign, business product change, một kênh input mất hoặc mapping bug. Observability phát hiện **sự thay đổi cần điều tra**, còn test/invariant bổ sung có thể kiểm **business expectation** nếu policy có thẩm quyền.

### 22.2. Data profiling là nền đo, không phải phán quyết tự động

Một profile theo run có:

```text
record_count
distinct entity_count
missing/null/empty fraction
min/max and quantiles
top values and category mix
distribution histogram
reference-match rate
late-arrival fraction
duplicate business key groups
```

Các chỉ số phải giữ **denominator, source coverage, sampling method và as-of**. Nếu profile ngày hôm nay chỉ tính 60/100 captured records, histogram có thể thay chỉ vì 40 missing source records có phân bố khác. Trước khi phân tích drift, cần kiểm **source population compatibility**.

### 22.3. Các phép đo drift hay dùng

| Loại dữ liệu | Công cụ đo minh họa | Cảnh báo |
| --- | --- | --- |
| Numeric continuous | Change of quantiles, histogram distance, KS-style comparison | Cần sample/frame assumptions |
| Categorical | Chi-square-style tests, Jensen–Shannon divergence | Nhạy với category grouping/smoothing |
| Missingness | Null/missing rate deltas theo field/source | Bị lệch nếu schema/mix đổi |
| Cardinality | Distinct key counts, duplicate groups | Không dùng cardinality gần đúng thay mandatory uniqueness |
| Time series | Seasonal residuals, rolling baseline | Không dùng 2–3 điểm làm mô hình mùa vụ |
| Embeddings/text | Drift theo embedding/semantic buckets | Model/reference version phải cố định |

Không áp một ngưỡng chung cho mọi phân bố. Ví dụ kiểm định KS/chi-square có phụ thuộc **n, assumptions, multiple tests**; một p-value nhỏ không nói trực tiếp mức độ nghiêm trọng nghiệp vụ. Nếu quét hàng nghìn fields/histograms mỗi giờ mà không điều chỉnh multiple comparisons, sẽ có nhiều false alarms.

### 22.4. Data drift vs concept drift vs pipeline drift

- **Data/distribution drift:** `P(X)` thay đổi, ví dụ country mix.
- **Concept drift:** quan hệ giữa `X` và mục tiêu/nhãn thay đổi, phải có ground truth để xác nhận; không suy chỉ từ input histogram.
- **Pipeline/measurement drift:** parser, schema mapping, reference snapshot, sampling hoặc cách đo thay, khiến metric khác dù business không đổi.

Trong DATA_QUALITY, trước khi kết luận “dữ liệu người dùng thay”, cần kiểm **measurement version và source frame**. Một null rate giảm sau deploy có thể do code **loại bỏ NULL rows**, không phải nguồn tốt lên.

### 22.5. Alert cần được xác minh bằng nguồn có thẩm quyền

Ví dụ country mix đột ngột mất country B:

1. Kiểm manifest và expected partitions theo country.
2. So source deliveries và ingestion.
3. Kiểm schema/mapping version, reference version.
4. Kiểm raw sample có quyền ở B.
5. Xác định có campaign/operational change đã phê duyệt hay không.
6. Nếu mapping/filter bug, tạo regression test với **country B expected**.

Không chỉ nới ngưỡng baseline để tắt alert khi chưa biết vì sao một phân khúc biến mất.

## 23. Monitoring phải tự được kiểm thử

### 23.1. “Ai giám sát hệ thống giám sát?”

Các failure modes:

| Lỗi monitor | Hiệu ứng | Kiểm soát |
| --- | --- | --- |
| Collector dừng | Last-known green kéo dài | Missing-scrape/heartbeat probe, unknown state |
| Metrics emit từ cache | Số liệu cũ trông mới | Source event timestamp/as-of/collector ingest timestamp |
| Dùng actual count làm expected | 40 missing bị ẩn | Approved independent source manifest |
| Bỏ rule khỏi config | Không còn FAIL từ rule đó | Expected rule inventory/version checks |
| Dataset label đổi sau deploy | Time series tách, alert không đọc được | Stable metric labels/version migration |
| High cardinality source IDs | Metrics backend quá tải/drop series | Bounded labels, evidence drill-down |
| Incorrect timezone | Cảnh báo chệch deadline | Explicit timezone/calendar tests |
| Missing metrics được điền 0 | Unknown biến thành 0 errors | Null/unknown semantics |
| Duplicate retries tăng | Count được thổi phồng | Distinct source identities + attempt metrics |
| Telemetry ingest fail | Pipeline khỏe nhưng monitor mù | End-to-end synthetic probes + collector alert |
| Parser của metric thay unit | ms bị đọc thành s | Unit contract/versioning tests |
| Chỉ nhìn p95 | Một số critical outliers bị che | Critical path max/oldest age and per-source evidence |

### 23.2. Synthetic canary và end-to-end probe

Một canary được gắn nhãn riêng có thể đi qua:

```text
known synthetic input
  -> expected producer event/manifest
  -> durable ingestion
  -> expected validation outcome
  -> evidence write
  -> metrics/alerts path
```

Nếu canary không xuất hiện, có khả năng pipeline hoặc monitor bị lỗi. **Không để synthetic records chảy vào data product production chưa phân tách**; sử dụng test namespace/canary flag, kiểm quyền, và nếu có tác động nghiệp vụ cần phê duyệt.

### 23.3. Test alert logic như test code

Ví dụ:

```text
Given:
  finalized manifest expected=100
  captured distinct=60
  sampled_at > expected_complete_by

Then:
  DQ_SOURCE_COVERAGE_BELOW_DEADLINE alert fires
  owner=source_ingestion_oncall
  release=NOT_ELIGIBLE_FINAL
```

Mutation tests:

```text
missing 40 + duplicate 40 attempts -> alert still fires
all records PASS but 2 rules not evaluated -> alert still fires
collector stale -> status UNKNOWN, not HEALTHY
valid empty manifest expected=0 -> N/A per policy, not divide-by-zero
one critical confirmed FAIL -> block even if SLO percentage high
```

Những tests này xác nhận **monitor tính và báo đúng**, trong khi production monitoring theo dõi **nguồn thực**. Cả hai cần thiết.

### 23.4. Định nghĩa reliability của telemetry

Một bộ SLI tự giám sát:

```text
metric_collection_success_pct
metric_sample_age_p95
missing_expected_metric_series_n
label_cardinality_by_metric
reference/evidence artifact accessibility
alert_delivery_and_ack_latency
telemetry_ingest_dedup_conflicts
```

Truy vấn monitoring cũng là phần mềm: nó có thể chứa bug, làm sai denominator hoặc NULL. **Hãy version hóa query, kiểm bằng fixture cố ý missing/duplicate, so kết quả SQL–Java và giữ run reports**.

## 24. Bảo mật, dữ liệu nhạy cảm và retention trong observability

### 24.1. Tăng quan sát không có nghĩa sao chép toàn bộ dữ liệu

Một pipeline dữ liệu chứa tên, email, địa chỉ, số định danh hoặc thông tin tài chính có thể cần giám sát lỗi. Nếu mọi FAIL đều ghi toàn bộ raw payload vào logs, tracing hoặc metrics, hệ thống quan sát trở thành một **bản sao dữ liệu nhạy cảm ít kiểm soát hơn nguồn gốc**.

| Đối tượng | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Metrics labels | PII/record ID lộ và high cardinality | Bounded categorical labels, aggregate by tenant/region đã duyệt |
| Alert body | Raw bad values gửi tới kênh rộng | Reason code + counts + restricted evidence ref |
| Logs/traces | Exception kèm payload, token hoặc SQL params | Sanitization, field allowlist, secure tracing |
| Raw source evidence | Truy quá phạm vi cho phép | Object version + RBAC/ABAC + audit access |
| Golden monitoring fixtures | Thông tin production tồn tại lâu hơn policy | Synthetic/redacted, retention approvals |
| Dashboard exports | Dễ tải xuống/chia sẻ ngoài tổ chức | Access controls, export audit, minimal detail |
| DLQ/quarantine | Bản sao nguồn lỗi giữ vô hạn | Bounded retention + source refs + deletion lifecycle |
| Long-lived storage | Bị lệch quyền sau schema/team changes | Periodic access review, classification and lifecycle |

### 24.2. Một alert không chứa raw payload

```json
{
  "alert_id": "DQ-SOURCE-GAP-20261209",
  "data_product": "orders_daily",
  "source_day": "2026-12-09",
  "policy_version": "dq-ops-demo-v1",
  "expected_source_n": 100,
  "captured_source_n": 60,
  "missing_source_n": 40,
  "evaluation_pending_source_n": 2,
  "source_manifest_ref": "restricted:source-manifest/orders/2026-12-09/v1",
  "evidence_ref": "restricted:reconciliation/orders/2026-12-09",
  "severity": "CRITICAL",
  "owner_role": "source_ingestion_oncall"
}
```

Alert trên đủ để mở incident và định tuyến; điều tra viên có quyền sẽ mở bằng chứng chi tiết. Ngay cả source references và dataset names cũng có thể nhạy cảm trong một số tổ chức, cần phân quyền theo data product/tenant.

### 24.3. Không dùng hash PII làm “ẩn danh mặc định”

Hash email/phone deterministically có thể bị đoán bằng từ điển. Khi cần liên kết record-level findings qua runs, ưu tiên **restricted source identity**, tokenization có quyền hoặc HMAC với chính sách khóa phù hợp và risk review. **Không** gửi hash PII lên metric label chung rồi gọi đó là dữ liệu ẩn danh an toàn.

### 24.4. Retention của metric và evidence khác nhau

```text
High-resolution metrics -> short retention, aggregations/rollups
Alert/incident history   -> policy retention for audits
Raw source              -> source/classification retention
Validator artifacts     -> evidence retention, access rights
Golden fixtures         -> test-data retention/approval
Source replays          -> broker/log retention and legal basis
```

Nếu raw đã hết retention đúng policy, một incident cũ có thể chỉ còn **aggregate evidence**, không được hứa **replay exact raw bytes**. Nếu cần giữ evidence lâu hơn, phải có authority, minimization và data lifecycle rõ ràng, không tự gia hạn.

### 24.5. Phân quyền thay ngưỡng vs phê duyệt phát hành

Một operator có quyền tăng alert threshold để giảm ồn **không nhất thiết** có quyền:

- Đổi business hard gate.
- Xóa expected source IDs/required rules.
- Cập nhật golden baseline thành output mới.
- Chuyển unknown thành PASS.
- Cho data product incomplete phát hành FINAL.

Nên tách quyền **monitor configuration**, **rule/policy version approval**, **incident remediation**, **data product release** và **audit review**. Mọi thay đổi chính sách có version, owner, effective time và evidence.

## 25. Các sai lầm phổ biến và cách sửa

| Sai lầm | Vì sao sai | Thay bằng |
| --- | --- | --- |
| “CI PASS nên production dữ liệu tốt” | Fixture không bao trùm nguồn đang chạy | Test + source/DQ operational observability |
| “Không có FAIL nên 100% sạch” | Có thể không có dữ liệu/rule evaluation | Expected frame và full coverage |
| “COUNT(raw rows)=COUNT(manifest)” | Duplicate attempts có thể bù missing | Distinct identity, anti-join hai chiều |
| “Worker đang sống nên pipeline hoàn tất” | Heartbeat chỉ đo liveness | Capture+validation+publication readiness |
| “Process exit 0 là quality PASS” | Job success không phản ánh defects | Outcome/evidence/release gates riêng |
| “DQ FAIL=0 nghĩa rule có chạy” | Rule có thể bị disable/skipped | Expected required-rule manifest |
| “Dữ liệu thiếu là dữ liệu sai” | Chưa nhận được record để đánh | Source gap/unknown, không source-invalid |
| “Timeout reference là customer invalid” | Dependency chậm, không phải nguồn sai | REFERENCE_NOT_READY/EVALUATION_ERROR |
| “Metric sample stale vẫn xanh” | Last-known value không phải live | Monitor-of-monitor, unknown state |
| “0/0=100% completeness” | Mẫu số không xác định hoặc valid empty | N/A/UNKNOWN có source evidence |
| “Một ngày không có data là incident” | Có thể nghỉ/lịch không phát sinh | Producer/calendar commitment |
| “Tăng volume là lỗi” | Campaign/business shift hợp lệ | Drift alert → triage/segmentation |
| “Không có volume drift tức accuracy đúng” | Mapping có thể đổi sai giá trị | Accuracy/reference reconciliation |
| “Giá trị min/max ổn là đủ” | Missing partitions/categorical drift | Population and distribution metrics |
| “Dùng pass rate trên captured làm full quality” | Thiên lệch selection khi record khó bị missing | Conclusive coverage + invalid separately |
| “SLO 99% cho phép thiếu critical record” | Business hard gate có thể 100% | SLO ≠ release gate |
| “Alert nổ thì tự chặn mọi dữ liệu” | Anomaly chưa chắc data defect | Severity/verified impact/approved policy |
| “Alert chưa nổ thì được publish” | Ngưỡng cảnh báo khác cổng final | Independent release gate |
| “Mọi tỷ lệ có thể cộng thành quality score” | Khác grain/denominator/units | Versioned dimension metrics & gates |
| “P95 nhỏ nghĩa tất cả records kịp” | Tail critical và missing/censored bị che | Oldest pending, coverage, critical max |
| “Source latest timestamp mới nghĩa đủ events” | Max event_time không chứng minh coverage | Manifest/sequence/window completeness |
| “Fetch lag=0 nghĩa DQ lag=0” | Đã fetch nhưng còn chờ validate | Durable validation progress |
| “Offset delta = đúng số records” | Kafka gaps/one message many items | Ledger và declared grain/semantics |
| “Metric labels dùng record IDs để debug” | High cardinality/PII | Restricted evidence drill-down |
| “Suppress alert bằng cách xóa rule” | Thay đổi mẫu số một cách nguy hiểm | Review thresholds, tune signals, keep required gates |
| “Backfill xong nên xóa sự cố lịch sử” | SLA breach vẫn từng xảy ra | Versioned event history và corrections |
| “Cứ tăng workers khi DQ lag” | Reference/DB có thể nghẽn hơn | Profile bottleneck, bounded concurrency |
| “Một dashboard đủ thay logs/evidence” | Không tái dựng nguồn và versions | Metrics+traces+lineage+artifacts |
| “Rule version không quan trọng” | Outcome có thể đổi khi config thay | Versioned rule/policy/reference |
| “Histogram drift là concept drift” | Không có ground truth target relation | Đo đúng P(X) và P(Y|X) theo scope |
| “Vài điểm baseline đủ kết luận thống kê” | Không có seasonality/uncertainty | Comparable history và minimum samples |
| “Rule dataset-level áp per record” | Wrong grain làm sai số lỗi | Expected scope/metric-specific checks |
| “Đếm findings thay affected records” | Một record có nhiều violations | DISTINCT source key vs finding count |
| “Dùng actual as expected” | Mất source toàn partition sẽ vô hình | Authoritative independent manifest |
| “Để monitor tự điều chỉnh policy không audit” | Threshold thay làm lịch sử không so được | Policy version/approval trail |
| “Golden test xanh nghĩa live monitor khỏe” | Collector/probes có thể hỏng | Independent telemetry health tests |
| “Collector healthy nghĩa số liệu đúng” | Measurement/query có thể sai | SQL/Java parity và synthetic missing/duplicate tests |
| “Raw ref text đủ chứng minh bytes” | Ref có thể sai/expired | Object version/digest/access verification |
| “Mỗi alert một raw payload” | Privacy/data breach | Sanitized reason + restricted evidence |
| “Provisional data dùng như FINAL” | Consumer hiểu sai assurance | Scope label, restrictions, correction plan |

## 26. Bộ kiểm thử cho sự kết hợp test và observability

Bảng sau không chỉ test **data rules**, mà còn kiểm **mẫu số, metadata, phát hiện sự cố, chính sách phát hành và bản thân monitoring**. Mỗi case cần scope/fixture/rule version và kỳ vọng độc lập.

| Test | Tình huống | Kết quả cần đạt |
| --- | --- | --- |
| T01 | CI unit/golden test của validator PASS | Chỉ xác nhận behavior trong fixture, không tự PASS production |
| T02 | Golden có customer NULL expected FAIL, candidate trả PASS | Regression test FAIL dù job trả exit code 0 |
| T03 | Test toàn positive input, engine luôn PASS | Negative-case coverage bị phát hiện thiếu |
| T04 | Manifest ngày 07 có 100 expected, captured 100 | Source coverage 100/100 |
| T05 | Manifest ngày 08 có 100 expected, captured 100 | Source coverage 100/100; DQ vẫn có 2 FAIL |
| T06 | Manifest ngày 09 expected 100, captured 60 | Source coverage 60%; không gọi source hoàn tất |
| T07 | Ngày 09 có 61 deliveries do một retry | Distinct captured=60, extra attempt=1 |
| T08 | Missing 40 records + 40 duplicate delivery attempts | Count attempts có thể=100 nhưng capture coverage vẫn 60% |
| T09 | Manifest declared 100 nhưng expected ID list chỉ 99 | Manifest inventory reconciliation FAIL |
| T10 | Source delivered ID ngoài manifest | Reverse anti-join báo UNEXPECTED_SOURCE |
| T11 | Cùng source ID/version nhưng raw digest khác | Integrity/conflict incident, không silent dedup |
| T12 | Ngày 07 có hai required rules cho mọi 100 source IDs | Expected rule pairs=200, conclusive=200 |
| T13 | Ngày 08 có 2 critical FAIL | BLOCKED_CONFIRMED_QUALITY_FAILURE, dù capture đầy đủ |
| T14 | Ngày 09 có 58 fully conclusive sources | Full record coverage 58/100 |
| T15 | Ngày 09 có 118 conclusive rule pairs | Conclusive pair coverage 118/200 |
| T16 | Ngày 09 có 40 missing records×2 required rules | 80 NOT_EVALUATED expected pairs |
| T17 | Ngày 09 có 1 EVALUATION_ERROR, 1 REFERENCE_NOT_READY | 2 non-conclusive pairs, không source FAIL |
| T18 | Ngày 09 có 0 verified FAIL | Không báo toàn nguồn valid; còn 42 expected records chưa fully conclusive |
| T19 | Ngày 09 pass rate trên 58 conclusive records | 100% observed, hiện rõ coverage 58% |
| T20 | Required rule bị bỏ khỏi executor | Expected-rule LEFT JOIN báo missing |
| T21 | One rule PASS emitted twice, other rule missing | Missing+duplicate, không dùng total 2 results làm full |
| T22 | Rule version actual khác policy | INCOMPLETE_EVIDENCE/RULE_VERSION_MISMATCH |
| T23 | PASS result không có evidence ref | Không coi conclusive trusted |
| T24 | Evidence ref có nhưng artifact bytes mất | Artifact verifier chặn release-grade PASS |
| T25 | NOT_APPLICABLE không có scope/applicability evidence | Không dùng để bù coverage |
| T26 | Thay reference version sau khi rule chạy | Context/integrity review hoặc migration test |
| T27 | Worker heartbeat cách 20 giây | Worker liveness FRESH ở sample, không nói source complete |
| T28 | Collector heartbeat cách 10 giây | Monitor FRESH_AT_SAMPLE, chưa nói live hiện tại |
| T29 | Collector không gửi telemetry suốt 40 phút | UNKNOWN/MONITOR_STALE, không last-known green |
| T30 | Worker health tốt nhưng 40 source IDs missing | SOURCE_COMPLETENESS incident |
| T31 | Queue depth=0 nhưng 40 source never sent | Không gọi pipeline DQ xong |
| T32 | Fetch/broker lag=0 nhưng DQ validation pending | Bật validation lag/coverage alert |
| T33 | Data raw mới nhất 115 phút trước trong daily batch | Không tự coi freshness breach nếu ngoài lịch phát |
| T34 | Deadline source 01:00, at 02:00 capture 60/100 | SOURCE_COMPLETENESS_SLO_BREACH |
| T35 | At 00:30 capture 60/100, deadline 01:00 | IN_PROGRESS; alert theo dự báo, không gọi breach đã xảy ra |
| T36 | Source đến đầy đủ lúc 01:10, deadline 01:00 | Current coverage 100%, historical lateness breach vẫn giữ |
| T37 | Source manifest còn DRAFT | Không tính 100% chính thức nếu expected frame chưa chốt |
| T38 | Ngày nghỉ expected 0 có evidence hợp lệ | Coverage N/A, source state VALID_EMPTY theo policy |
| T39 | Không có manifest, raw=0 | UNKNOWN, không tự cho valid empty |
| T40 | Rule FAIL đã xác nhận và đồng thời nhiều required rules pending | BLOCK và giữ pending counts |
| T41 | Một critical source partition missing nhưng aggregate 99,9% | Hard gate có thể BLOCK dù SLO chung đạt |
| T42 | Anomaly tăng volume do campaign hợp lệ | Alert để review, không tự gán data FAIL |
| T43 | Volume không đổi, currency mapping sai | Accuracy/validity checks bắt dù volume SLI xanh |
| T44 | Mix tenant đổi khiến global null rate tăng | Segment theo tenant/schema, không suy global defect |
| T45 | Baseline chỉ có hai ngày | Không tuyên statistical significance/seasonality |
| T46 | Thêm 100 metrics với mỗi record ID làm label | High-cardinality/security test FAIL |
| T47 | Traces in raw payload lỗi chứa PII | Privacy gate BLOCK |
| T48 | Producer event-time mới nhưng thiếu sequence trước | Không dùng max event_at làm source completeness proof |
| T49 | Stream có offset gaps/compaction | Không trừ offset rồi gọi số business records chính xác |
| T50 | CDC PATCH chỉ có field city | Không đánh thiếu mọi field của full snapshot |
| T51 | Schema V2 optional field mới | Version-aware baseline; không tự đánh regression business |
| T52 | Reference timeout gây 500 pending | Gộp incident theo dependency, giữ record-level evidence |
| T53 | Backfill làm đủ dữ liệu ngày 09 vào ngày 11 | New run/correction, giữ breach lịch sử |
| T54 | Monitor tự điền missing metric series thành 0 | Không diễn giải unknown=0 failures |
| T55 | Alert query dùng COUNT(*) thay DISTINCT source key | Fixture retry/missing bắt được bug |
| T56 | Alert rule version đổi không có approval | Governance/version audit FAIL |
| T57 | SLO alert chậm nhưng final gate đã FAIL | Publication bị BLOCK độc lập với alert threshold |
| T58 | Partial result được xuất provisional có nhãn/quyền | Chỉ permitted consumers, re-evaluation/expiry plan |
| T59 | Provisional output bị downstream settlement coi FINAL | Release/consumer contract incident |
| T60 | Batch empty nhưng source calendar cho phép | Không false alert nếu có evidence |
| T61 | Data quality test trên production phát FAIL | Được thu như signal theo run/scope, không biến thành source manifest |
| T62 | Business rule bị tắt nhưng observed FAIL rate giảm | Expected rule inventory/coverage alert |
| T63 | Metric collector stale trong lúc business rule vẫn PASS | Source quality và monitor health hai trục độc lập |
| T64 | Cùng rule metrics khác đơn vị (% vs fraction) | Unit contract/parser tests tránh ngưỡng sai 100 lần |
| T65 | Incident không có evidence ref/owner | Alert/actionability test FAIL |
| T66 | Một source có 3 rule findings | 1 affected source, 3 findings, không nhầm mẫu số |
| T67 | Data product release dựa trên 98% weighted score dù critical FAIL | Hard gate precedence BLOCK |
| T68 | Alert giải quyết vì metric thiếu hẳn | Monitor stale alert, không auto-resolve incident |
| T69 | Kafka message chứa 3 business items | Record grain nêu rõ offset vs items, không đếm như một |
| T70 | Hệ thống báo health sau restart nhưng checkpoint không khớp | Source/DQ durable ledger reconciliation bắt |

### 26.1. Các bất biến vận hành nên kiểm liên tục

```text
For each finalized source manifest:
  all expected source identities are either captured
  or explicitly reported missing with evidence.

For each required applicable rule:
  an absent result never becomes PASS;
  a dependency error never becomes source-data FAIL.

For each monitoring sample:
  metric grain, denominator, cutoff, rule and source
  versions are recorded and consistent.

For each reported healthy pipeline:
  liveness does not imply source/DQ readiness.

For each final publication:
  required source, quality, window, evidence and
  approval gates have been evaluated.

For each incident remediation:
  new observations correct current status without
  overwriting historical breach evidence.
```

### 26.2. Kiểm SQL/Java parity

Hai cách đo trong bài phải cho kết quả **cùng grain/scope**:

```text
day 2026-12-07:  expected 100, captured 100, full 100, FAIL 0
day 2026-12-08:  expected 100, captured 100, full 100, FAIL 2
day 2026-12-09:  expected 100, captured  60, full  58, FAIL 0

09/12 rule pair audit:
  expected pair total = 200
  conclusive pairs    = 118
  non-conclusive emitted pairs = 2
  not evaluated pairs = 80

09/12 delivery attempts = 61
09/12 distinct captured  = 60
```

Đây là **đối soát logic của fixture**, không chứng minh raw source/reference bytes đã được xác minh độc lập hoặc toàn bộ sáu chiều DQ đã được đánh. SQL/Java minh họa cách kiểm chứng bằng thực hành; muốn áp dụng production cần bổ sung kiểm thử chạy thật, integrity verification, policy approval và hệ thống nguồn có thẩm quyền.

## 27. Bài tập thực hành

### 27.1. Tình huống A — phân biệt test, metrics và quyết định

1. Một golden test kiểm `CUSTOMER_REQUIRED(NULL)=FAIL` đạt. Điều này chứng minh gì? Có chứng minh source production ngày nay nhận đủ orders không?
2. Pipeline nhận 100 records và job trạng thái SUCCESS. Cần thêm những bằng chứng nào để kết luận dữ liệu sẵn sàng phát hành?
3. Một production DQ rule được chạy mỗi ngày. Đó là **test** hay **observability**? Hãy giải thích vai trò của nó trong hai hệ.
4. Vì sao `0 FAIL` có thể đúng mà data product vẫn thiếu?
5. Phân biệt outcome `EVALUATION_ERROR` và `FAIL`; ai cần xử lý trước?
6. Giải thích vì sao một alert volume tăng 300% không tự đủ cơ sở gán business data invalid.
7. Một hệ có dashboard, nhưng không lưu expected source manifest hoặc lineage. Điểm mù lớn nhất là gì?
8. Phân biệt **worker liveness**, **DQ readiness** và **final publication eligibility** bằng một ví dụ.

### 27.2. Tình huống B — tính từ fixture ba ngày

Dùng giả định mọi manifest đã FINALIZED và policy yêu cầu hai required FULL_CENSUS rules cho mỗi source record:

9. Ngày 07/12 có bao nhiêu expected sources, captured sources, full conclusive sources và confirmed failures?
10. Ngày 08/12 có bao nhiêu complete-pass records và complete-fail records?
11. Ngày 09/12 có bao nhiêu expected rule pairs? Bao nhiêu emitted actual rule results?
12. Trong 200 expected rule pairs ngày 09/12, bao nhiêu PASS, NOT_EVALUATED, EVALUATION_ERROR và REFERENCE_NOT_READY?
13. Tính source capture coverage, full conclusive DQ coverage của ngày 09/12.
14. Tính observed pass rate trên full conclusive records ngày 09/12. Vì sao không được gọi đây là độ hợp lệ của toàn bộ 100 expected records?
15. 61 delivery attempts ngày 09/12 tương ứng bao nhiêu distinct source IDs và bao nhiêu extra delivery attempts?
16. Ngày 09/12 thiếu 40 source IDs và hai captured pending: tại sao không gọi “42 records FAIL”?
17. Giả sử có thêm 40 attempts của source ID 042, khiến `COUNT(attempts)=100`; coverage có thay đổi không?
18. Với nguồn 100 expected, một rule PASS cho 60 source records và rule thứ hai không chạy, total result rows có 60. Có được báo 60% full DQ coverage không? Vì sao?

### 27.3. Tình huống C — SQL đối soát

19. Viết PostgreSQL tìm **các source identities được kỳ vọng nhưng chưa có raw_durable deliveries** ở ngày 09/12.
20. Viết SQL đếm số attempts và distinct source identities theo source_day, tính extra_attempt_count.
21. Viết SQL tìm **duplicate delivery source keys** và giữ attempt IDs.
22. Viết SQL liệt kê required record–rule pairs **không conclusive** ở ngày 09/12 bằng view `dq_mon_expected_pair_audit`.
23. Viết SQL đếm đầy đủ và thiếu theo **record grain** từ `dq_mon_record_audit`.
24. Viết SQL phát hiện raw deliveries **ngoài source manifest**.
25. Viết SQL kiểm **manifest declared count khác expected ID list count**.
26. Nếu một rule có hai result emissions trong khi rule khác missing, kiểm nào phát hiện được cả hai và vì sao `COUNT(*)` không đủ?

### 27.4. Tình huống D — SLI/SLO, freshness và alert

27. Source deadline của 09/12 là `2026-12-10 01:00 UTC`. Tại `02:00 UTC` chỉ có 60/100 sources, phân loại SLO thế nào? Nếu tại 00:30 cùng 60/100 thì sao?
28. Một heartbeat worker lúc 01:59:40 và monitor sample 02:00 có age bao nhiêu giây? Nó chứng minh gì?
29. `latest_raw_ingest_at` là 00:05 trong daily batch và sample 02:00. Độ trễ đo được bao nhiêu phút? Có tự là SLA violation không?
30. Một monitor chỉ nhận metric lần cuối 01:00 và bây giờ 03:00; dashboard vẫn hiển thị green. Cần trạng thái/tín hiệu gì?
31. Một SLO source capture ≥99,5% nhưng business gate yêu cầu 0 missing **critical** source IDs. Nếu capture 99,7% mà thiếu một critical ID, có thể final publish không?
32. Tại sao cần tách độ trễ producer, ingest, validator và publisher thay vì chỉ dùng “freshness” chung?
33. Một stream không có manifest đếm trước được. Bạn sẽ chọn tín hiệu nào để giám sát completeness/freshness mà không bịa expected count?
34. Với 8 tuần baseline cùng thứ Ba, làm thế nào cân nhắc ngày lễ/campaign trước khi phát alert drift?

### 27.5. Tình huống E — vận hành và hệ quan sát đáng tin

35. Source schema V2 thêm một field optional khiến null rate tăng. Điều này có chắc là dữ liệu xấu đi không? Cần kiểm gì?
36. Producer gửi CDC `PATCH` chứa chỉ một field. Vì sao một completeness rule thiết kế cho full snapshot có thể báo lỗi giả?
37. Incident source thiếu được backfill vào ngày 11/12. Làm sao hiển thị current state và SLO breach lịch sử đúng?
38. Monitoring metric có label theo mỗi `customer_id` và alert in raw payload. Rủi ro nào và cần thay thế bằng gì?
39. Một KPI tăng sau khi disabled required rule. Hệ test và observability phối hợp phát hiện kiểu gì?
40. Đề xuất một incident report tối thiểu cho ngày 09/12 phân biệt source gap, evaluation gap, heartbeat health, reference status, owner, evidence và quyền publish.

## 28. Đáp án định hướng và giải thích

### 28.1. Đáp án A — câu 1–8

1. Chỉ chứng minh **validator candidate xử lý NULL đúng với golden test và rule version được test**. Không chứng minh source production hôm nay có đủ records/partitions hoặc reference đúng trạng thái.
2. Cần **expected source manifest, identity coverage, required-rule manifest, conclusive results/evidence, critical gates, source/reference versions, timeliness cutoff, publication approval**. `job SUCCESS` chỉ là một tín hiệu thực thi, không phải kết luận business DQ.
3. **Cả hai theo vai trò khác nhau:** Khi áp rule vào một scope và so điều kiện PASS/FAIL, đó là **data quality check/test**. Khi lưu outcome, trend, coverage, timestamps và alert theo nhiều runs, nó trở thành **tín hiệu cho observability**. Observability còn cần nguồn/lineage/telemetry khác.
4. Có thể cả 100 expected records chỉ 60 được capture, hai records chưa kiểm, những phần chưa đến **không có rule results để FAIL**. `0 detected FAIL` khác `0 true failures trên toàn population`.
5. `FAIL` là **vi phạm dữ liệu đã đo được**; `EVALUATION_ERROR` là **lỗi khi cố kiểm**. Với EVALUATION_ERROR, điều tra evaluator/dependency và retry an toàn; không tự gán source invalid. Nếu có critical FAIL đã verified ở record khác, cổng có thể BLOCK ngay.
6. Volume tăng có thể do chiến dịch, ngày lễ hoặc nguồn có thêm khách hàng hợp lệ. Cần kiểm source/contract, event mix, lịch kinh doanh, accuracy và impact; một anomaly chỉ kích hoạt triage.
7. Không biết **dữ liệu chưa từng đến** và không truy được **nguồn/consumer chịu ảnh hưởng**. Dashboard `0 invalid` có thể xanh khi một partition biến mất; không thể tìm đúng owner/root cause.
8. Worker ping đều ⇒ **liveness**. Nhưng source expected100/captured60 ⇒ **readiness FAIL/UNKNOWN**. Cổng final đòi cả source, required rules, evidence, approval ⇒ **not eligible** dù heartbeat healthy.

### 28.2. Đáp án B — câu 9–18

9. Ngày 07/12: **100 expected**, **100 captured**, **100 fully conclusive**, **0 confirmed failures**, 100 complete PASS.
10. Ngày 08/12: **98 complete-pass records**, **2 complete-fail records**; cả 100 đều fully conclusive.
11. **100×2=200 expected rule pairs**, **60×2=120 actual rule result emissions** (một retry raw không sinh thêm DQ result trong fixture).
12. **118 PASS**, **80 NOT_EVALUATED**, **1 EVALUATION_ERROR**, **1 REFERENCE_NOT_READY**, **0 FAIL** trong ngày 09/12. Tổng `118+80+1+1=200` expected pair states.
13. Source capture `60/100=60%`; fully conclusive DQ `58/100=58%`. Denominator lấy từ expected source manifest, không lấy 60.
14. `58/58=100%` trên **58 fully conclusive**. Vì 42 expected sources chưa có full verdict (40 chưa đến, 2 chưa thể kết luận), tập được kiểm có thể không đại diện toàn bộ dữ liệu.
15. **60 distinct IDs**, **1 extra delivery attempt**; không gọi 61 source orders. Extra attempt=61−60=1 vì mọi attempt trong fixture durable và cùng source scope.
16. **40 missing source** chưa có payload để đánh, **2 captured** bị validator/reference pending. Chúng là **not fully evaluated**, không phải confirmed FAIL. Cần gắn reason code và owner riêng.
17. Coverage vẫn **60/100=60%**. Tăng số attempts của một logical key không tạo thêm expected source identities; nếu cùng key nhưng payload khác, điều tra integrity.
18. **Không**. Có 60 required results cho một trong hai rules trên 60 records, nhưng **không record nào đủ cả 2 rules**, nên full DQ coverage **0% trên expected 100**; pair conclusive coverage **60/200=30%** nếu tất cả 60 outcomes conclusive/evidence hợp lệ. Hai metrics khác nhau.

### 28.3. Đáp án C — câu 19–26

19. Expected→raw anti-join:

```sql
SELECT e.source_record_id,e.source_version_id
FROM dq_mon_expected_source_ids AS e
LEFT JOIN (
    SELECT DISTINCT
        dataset_id,source_day,
        source_record_id,source_version_id
    FROM dq_mon_raw_deliveries
    WHERE raw_durable
) AS d
  ON d.dataset_id=e.dataset_id
 AND d.source_day=e.source_day
 AND d.source_record_id=e.source_record_id
 AND d.source_version_id=e.source_version_id
WHERE e.dataset_id='orders_daily'
  AND e.source_day=DATE '2026-12-09'
  AND d.source_record_id IS NULL;
```

Kỳ vọng **40 IDs** từ 061 tới 100.

20. Tách raw attempt và distinct logical keys:

```sql
SELECT
    source_day,
    COUNT(*) AS delivery_attempt_n,
    COUNT(DISTINCT (
        source_record_id,source_version_id
    )) AS distinct_source_n,
    COUNT(*) - COUNT(DISTINCT (
        source_record_id,source_version_id
    )) AS extra_attempt_n
FROM dq_mon_raw_deliveries
WHERE dataset_id='orders_daily'
  AND raw_durable
GROUP BY source_day
ORDER BY source_day;
```

Kỳ vọng ngày 09/12 là `61/60/1`.

21. Đếm duplicate keys:

```sql
SELECT
    source_record_id,source_version_id,
    COUNT(*) AS n,
    ARRAY_AGG(attempt_id ORDER BY attempt_id)
        AS attempt_ids
FROM dq_mon_raw_deliveries
WHERE dataset_id='orders_daily'
  AND source_day=DATE '2026-12-09'
GROUP BY source_record_id,source_version_id
HAVING COUNT(*) > 1;
```

Kỳ vọng `O-20261209-042` với `A1` và `A2`; để kết luận retry identical phải so raw version/digest thật.

22. Từ expected pair audit:

```sql
SELECT source_record_id,rule_id,audited_outcome
FROM dq_mon_expected_pair_audit
WHERE dataset_id='orders_daily'
  AND source_day=DATE '2026-12-09'
  AND audited_outcome NOT IN ('PASS','FAIL')
ORDER BY source_record_id,rule_id;
```

Kỳ vọng **82 rows**, ở **pair grain**, không phải 82 source records.

23. Từ record-level audit:

```sql
SELECT
    COUNT(*) AS expected_source_n,
    COUNT(*) FILTER (
        WHERE captured AND fully_conclusive
    ) AS full_dq_n,
    COUNT(*) FILTER (
        WHERE NOT captured
    ) AS missing_source_n,
    COUNT(*) FILTER (
        WHERE captured AND NOT fully_conclusive
    ) AS evaluation_pending_n
FROM dq_mon_record_audit
WHERE dataset_id='orders_daily'
  AND source_day=DATE '2026-12-09';
```

Kỳ vọng `100/58/40/2`. Đếm distinct record grain giúp không nhân kết quả lên theo hai rules.

24. Raw→expected anti-join:

```sql
SELECT DISTINCT
    d.source_record_id,d.source_version_id
FROM dq_mon_raw_deliveries AS d
LEFT JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=d.dataset_id
 AND e.source_day=d.source_day
 AND e.source_record_id=d.source_record_id
 AND e.source_version_id=d.source_version_id
WHERE d.dataset_id='orders_daily'
  AND d.source_day=DATE '2026-12-09'
  AND d.raw_durable
  AND e.source_record_id IS NULL;
```

Kỳ vọng 0 rows. Nếu source 101 đến ngoài manifest, không dùng nó để bù missing IDs khác.

25. So declared vs listed:

```sql
SELECT
    d.source_day,d.expected_source_record_n,
    COUNT(e.source_record_id) AS expected_id_n
FROM dq_mon_source_days AS d
LEFT JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=d.dataset_id
 AND e.source_day=d.source_day
WHERE d.dataset_id='orders_daily'
GROUP BY d.source_day,d.expected_source_record_n
HAVING d.expected_source_record_n
    <> COUNT(e.source_record_id);
```

Kỳ vọng 0 rows trong fixture; vẫn phải xác minh authority của manifest.

26. `dq_mon_rule_actual_rollup` báo `emission_n>1` cho logical key trùng; `dq_mon_expected_pair_audit` bắt đầu từ expected rule matrix và báo rule chưa có result. `COUNT(*)` có thể là 2 dù đó là **hai emissions cho cùng rule**, không phải 2 required rules khác nhau.

### 28.4. Đáp án D — câu 27–34

27. Tại **02:00** đã qua deadline **01:00**, capture 60/100 ⇒ **SOURCE_COMPLETENESS_SLO_BREACH**. Tại **00:30** còn trước deadline ⇒ `IN_PROGRESS`; có thể cảnh báo dự báo rủi ro nhưng chưa gọi breach quá hạn.
28. `02:00−01:59:40=20 giây`. Chứng minh worker vừa phát heartbeat (liveness trong ngữ cảnh sample), không chứng minh đã nhận/kiểm đủ dữ liệu.
29. `02:00−00:05=115 phút`. Đó là thời gian từ last raw ingest đến sample. Batch daily **không cần event liên tục mỗi vài phút**; muốn xác định vi phạm phải kiểm source schedule/deadline, expected IDs và loại freshness SLI.
30. Báo **MONITOR_STALE/UNKNOWN** theo last metric collection age, phát alert cho collector hoặc telemetry pipeline; không dùng last-known green làm trạng thái live.
31. **Không**, nếu critical source identity là mandatory hard gate. `99,7%` đạt SLO tổng quan có thể vẫn **FAIL cổng phát hành** yêu cầu không thiếu critical data.
32. Producer trễ cần producer owner; ingest trễ cần broker/consumer owner; validation trễ cần evaluator/reference owner; publish trễ cần release/sink owner. Gộp một freshness number làm khó định root cause và bỏ sót trách nhiệm.
33. Theo dõi **producer heartbeat/rate, broker sequences/offset commitments, raw and validated progress, source partitions, watermark, oldest pending age, consumer lag và downstream publish lag**. Ghi rõ offset/unit semantics; không tự suy expected volume từ actual.
34. Dùng **comparable seasonal windows** cùng ngày trong tuần, tenant/schema, calendar/holiday/promotion annotations, source availability, baseline version, minimum sample size. Anomaly score cần được xác minh bằng source/contract trước khi kết luận business defect.

### 28.5. Đáp án E — câu 35–40

35. Không chắc. Field optional mới có thể tạo null/missing hợp lệ ở source V1 hoặc thay đổi tỷ trọng schema. Cần **schema version/migration tests, segmentation, field presence semantics và business contract**, không tăng ngưỡng alert vô điều kiện.
36. PATCH chỉ mang **thay đổi**, không phải full entity snapshot; những fields vắng mặt có thể giữ nguyên từ base version. Cần CDC operation/sequence/merge semantics và kiểm completeness **sau khi dựng full version**.
37. Tạo **new run/as-of correction** cho current completeness=100% nếu evidence đạt, đồng thời lưu event/metric **breach tại deadline 01:00 ngày 10/12** và thời gian hồi phục. Không overwrite số lịch sử để làm SLO đẹp.
38. Record ID trong metric labels gây **nổ cardinality** và có thể lộ PII; raw payload trong alert làm lộ dữ liệu. Dùng **aggregate metrics bounded dimensions, sanitized reason codes, restricted refs và audit/RBAC** cho drill-down.
39. **Test:** golden/manifest test đòi required rule còn chạy và phát outcome đúng. **Observability:** so expected rule inventory/coverage, rule version, total conclusive pairs và số skipped/error qua runs. Một tỷ lệ FAIL giảm khi required results thiếu phải báo **suspicious coverage regression**, không coi “chất lượng tăng”.
40. Ví dụ một incident report có phạm vi:

```json
{
  "incident_id": "INC-DQ-20261209-01",
  "data_product": "orders_daily",
  "source_day_utc": "2026-12-09",
  "observed_as_of": "2026-12-10T02:00:00Z",
  "producer_manifest_state": "FINALIZED",
  "source_manifest_ref": "restricted:source-manifest/orders/2026-12-09/v1",
  "expected_source_record_n": 100,
  "captured_distinct_source_n": 60,
  "raw_delivery_attempt_n": 61,
  "missing_source_n": 40,
  "required_rule_pair_n": 200,
  "conclusive_rule_pair_n": 118,
  "not_evaluated_rule_pair_n": 80,
  "evaluation_error_pair_n": 1,
  "reference_not_ready_pair_n": 1,
  "fully_conclusive_source_n": 58,
  "captured_pending_source_n": 2,
  "confirmed_invalid_source_n": 0,
  "worker_heartbeat_age_seconds_at_sample": 20,
  "collector_heartbeat_age_seconds_at_sample": 10,
  "reference_service_state": "DEGRADED",
  "source_deadline": "2026-12-10T01:00:00Z",
  "source_slo_state": "BREACHED",
  "release_decision": "INDETERMINATE_MISSING_SOURCE",
  "final_publication_allowed": false,
  "first_owner_role": "source_ingestion_oncall",
  "secondary_owner_role": "dq_reference_oncall",
  "source_diff_ref": "restricted:reconciliation/2026-12-09",
  "rule_diff_ref": "restricted:dq/run-R-20261209/pending"
}
```

**Đây là report giả lập.** Một incident thật cần actual immutable source/raw refs, metric collector trust, policy/rule/reference versions, impact/consumers, alert history và người phê duyệt. Kết luận **INDETERMINATE** không phủ nhận nguy cơ nghiêm trọng; nó nói hệ **chưa có đủ dữ liệu để khẳng định final quality**.

## 29. Checklist thiết kế kiểm thử và observability không nhầm lẫn

### 29.1. Kỳ vọng và ranh giới kiểm thử

- [ ] Mọi data quality rule có **business purpose, rule ID/version, input scope, grain, metric unit, comparator/threshold, owner**.
- [ ] Unit/integration/golden regression tests xác nhận **PASS đúng và FAIL đúng**, gồm negative/null/boundary/retry cases.
- [ ] Phân biệt **test PASS** với **input record PASS**; expected known-invalid records vẫn được giữ trong golden.
- [ ] Source manifest có expected identities/partitions và source authority; **độc lập với tập raw thực sự nhận**.
- [ ] Expected required-rule manifest độc lập với actual results, bao gồm conditional/record/window scopes thích hợp.
- [ ] Dùng pinned schema/parser/rule/reference/timezone/cutoff khi kiểm compatibility; version changes có migration test riêng.
- [ ] Không tự coi `NOT_EVALUATED,EVALUATION_ERROR,REFERENCE_NOT_READY` là PASS hoặc source-invalid.
- [ ] `NOT_APPLICABLE` có **scope/applicability evidence** và policy version.
- [ ] So expected→actual và actual→expected; không dùng số dòng tổng đơn độc làm proof.
- [ ] Giữ attempts/emissions để phát hiện duplicate, nhưng đếm distinct **logical source/result keys** theo grain.
- [ ] Kiểm same-key different-content như integrity conflict, không silent dedup bằng `DISTINCT`/`DO NOTHING`.

### 29.2. Metrics vận hành và SLI/SLO

- [ ] Source coverage, rule evaluation coverage và observed pass rate **là ba metrics khác nhau**.
- [ ] Mọi metric có scope, source version, as-of, sampled_at, unit và denominator được công bố.
- [ ] Manifest declared count khớp approved expected IDs; không dùng actual count thay expected frame.
- [ ] Nếu expected=0 hợp lệ, xử lý **N/A theo policy**; expected không biết ⇒ **UNKNOWN**, không 100%.
- [ ] Tách source/producer delay, raw-ingest delay, DQ-validation delay và publication delay.
- [ ] Job/worker/collector heartbeat không được thay cổng source/DQ completeness.
- [ ] Có monitor freshness/collector liveness và state **STALE/UNKNOWN**, không giữ last-known green vô thời hạn.
- [ ] Theo dõi volume, null rate, domain, schema version, duplicate groups, reference match, data distribution và lineage impact theo đúng grain.
- [ ] Có alert source missing theo **identity/partition**, không chỉ deviation của tổng row count.
- [ ] Có alert required-rule missing/error, artifact inaccessible, unexpected rule/source và version mismatch.
- [ ] Alert volume/drift có baseline version, sufficient comparable history và segmentation; không tự gán data FAIL.
- [ ] SLO có source scope, effective window, deadline, denominator và business objective; không dùng nó thay hard gate.
- [ ] Deadline/holiday/calendar/timezone được ghi rõ; không dùng server local time tùy ý.
- [ ] SLO breach lịch sử được lưu, dù backfill/correction làm current state tốt hơn.

### 29.3. Monitoring architecture và phản ứng

- [ ] Logs/metrics/traces/evidence có identifiers liên kết và quyền truy cập phù hợp.
- [ ] Không đưa raw customer/order IDs vào metric labels làm nổ cardinality hoặc lộ PII.
- [ ] Dashboard hiển thị **expected, captured, fully validated, confirmed FAIL, pending, source missing** cùng timeframe.
- [ ] Decision outcome tách pipeline health, monitoring health và data-product publication readiness.
- [ ] Khi có confirmed critical FAIL, cổng BLOCK; khi source/rules/evidence unknown, không publish FINAL như đã PASS.
- [ ] Alert có severity theo impact, owner, first_seen/last_seen, runbook link, restricted evidence refs và acknowledgment.
- [ ] Phân tuyến producer gap, ingestion gap, evaluator gap, reference gap và monitor gap bằng source/telemetry evidence.
- [ ] Khi một dependency down gây nhiều pending, gộp incident hợp lý nhưng giữ từng source/rule findings.
- [ ] Trước khi replay/backfill xác nhận source version, broker retention và quyền; dùng idempotent output/checkpoints.
- [ ] Run lịch sử và current correction là **hai phiên bản**, không overwrite bằng chứng SLO trước đây.
- [ ] Nếu policy cho PROVISIONAL output, cần scope/consumer restrictions/owner/recheck/expiry; không gắn FINAL.
- [ ] Kiểm external/downstream impacts trước khi cho phép republish và lập correction/retraction plan.
- [ ] Có product owner/policy owner/security reviewer tương ứng với quyền thay rule, threshold, publish.

### 29.4. Monitoring tự được kiểm chứng

- [ ] Mutation test cố ý **40 missing + extra 40 attempts** không đánh lừa source coverage.
- [ ] Mutation test xóa required rule result và phát lặp rule khác không đánh lừa evaluation coverage.
- [ ] Test collector/worker stale, future timestamps, clock skew và missing metric series.
- [ ] Test valid empty population và source frame unknown khác nhau.
- [ ] Test không có FAIL trên phần đã kiểm nhưng source coverage thấp ⇒ không final PASS.
- [ ] Test critical gate FAIL được ưu tiên dù aggregate SLO/quality score đẹp.
- [ ] Test drift alert khi business campaign hợp lệ phải cho điều tra, không tự tạo source-invalid verdict.
- [ ] Kiểm source IDs/versions/trust cùng denominator trong SQL và Java.
- [ ] Mỗi lần đổi schema/rule/monitor query, chạy regression tests và ghi policy version/approval.
- [ ] Tự giám sát metric collection, alert delivery, evidence access và telemetry freshness.
- [ ] Synthetic canary không làm bẩn business production và có namespace/quyền tách biệt.
- [ ] Raw/evidence/golden có retention và privacy deletion lifecycle, không sao chép vô hạn sang DLQ/observability.
- [ ] Khi không thể xác minh evidence hoặc monitor bị mù, báo **INDETERMINATE/UNKNOWN**, không tự cấp phép phát hành.
- [ ] Định kỳ biến production incident đã được xác minh thành **bài test/hợp đồng mới** nhằm ngăn lặp lại.

## 30. Ghi nhớ

**Kiểm thử chất lượng** trả lời: *“Với dữ liệu, quy tắc và kỳ vọng đã xác định, hệ thống có đánh giá đúng không?”* **Quan sát dữ liệu vận hành** trả lời: *“Ngoài production thực tế đã nhận dữ liệu gì, còn thiếu gì, đang thay đổi thế nào, khâu nào chậm/hỏng và ai bị ảnh hưởng?”* Chúng giao nhau ở các phép đo DQ nhưng **không thay thế cho nhau**.

Trong module **DATA_QUALITY**, một hệ thống tin cậy cần đi từ **kỳ vọng nguồn có thẩm quyền → dữ liệu capture có định danh → required-rule outcomes/evidence → metrics theo thời gian và coverage → lineage/alerts/runbook → quyết định phát hành**. PostgreSQL giúp đối soát **100 expected nhưng chỉ 60 captured và 58 fully validated**; Java 17 cho thấy cách không nhầm **61 delivery attempts** với **60 distinct source records**. **Một test xanh chỉ có giá trị trong phạm vi đã kiểm, và một dashboard xanh chỉ đáng tin khi dữ liệu, rule coverage, nguồn tín hiệu và bằng chứng đều được quan sát đầy đủ tại đúng thời điểm.**













