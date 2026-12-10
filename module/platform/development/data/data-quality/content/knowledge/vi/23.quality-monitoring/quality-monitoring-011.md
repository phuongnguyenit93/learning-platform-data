# Theo dõi thời gian phát hiện, xác nhận và khắc phục vấn đề

> **Chương:** Giám sát chất lượng  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Xây dựng phép đo thời gian cho vòng đời một vấn đề chất lượng dữ liệu: phát sinh, phát hiện, tiếp nhận, xác nhận, giảm thiểu, sửa nguồn, đánh giá lại và khôi phục ở hệ tiêu thụ. Người học xác định mốc thời gian và đơn vị đo đúng, phân biệt lỗi dữ liệu với sự cố phép đo, triển khai nhật ký sự kiện và KPI bằng PostgreSQL/Java 17, xử lý độ trễ/đến muộn, vụ việc chưa kết thúc, cảnh báo, báo sai, tái phát và đánh giá hiệu quả khắc phục.

## 1. Vì sao “phát hiện nhanh” chưa chắc là “khắc phục nhanh”?

Một pipeline bán hàng cập nhật bảng `orders_curated`. Nguồn lẽ ra gửi đủ các partition lúc 09:00; đến 09:07 hệ giám sát phát hiện thiếu partition `p02`. Đến 09:10 người trực nhận trách nhiệm, 09:16 xác minh từ manifest rằng đây là lỗi nguồn thật, 09:20 cách ly dữ liệu không đầy đủ để tránh công bố nhầm. Nguồn gửi lại lúc 09:45, bộ kiểm xác nhận đầy đủ lúc 10:05, nhưng consumer cuối chỉ hoàn tất cập nhật lúc 10:12.

```text
09:00  vấn đề bắt đầu, dựa trên source manifest / deadline đã chốt
09:07  phát hiện (DETECTED)
09:10  người phụ trách tiếp nhận (ACKNOWLEDGED)
09:16  xác nhận vấn đề có thật (CONFIRMED)
09:20  giảm tác động: chặn công bố bản chưa đầy đủ (MITIGATED)
09:45  nguồn được sửa/gửi bù (SOURCE_CORRECTED)
10:05  kiểm lại trên đúng source snapshot: vấn đề được xác nhận đã hết
10:12  downstream đã áp đúng phiên bản dữ liệu sửa
```

Các khoảng thời gian:

| Từ → đến | Phép đo trong tình huống | Khoảng |
| --- | --- | ---: |
| Phát sinh → phát hiện | Time to detect (TTD) | 7 phút |
| Phát hiện → tiếp nhận | Time to acknowledge (TTA) | 3 phút |
| Phát hiện → xác nhận | Time to confirm (TTC) | 9 phút |
| Xác nhận → giảm tác động | Time to mitigate | 4 phút |
| Xác nhận → sửa nguồn | Time to source correction | 29 phút |
| Xác nhận → xác minh khắc phục | Time to verified resolution | 49 phút |
| Phát sinh → downstream khôi phục | End-to-end time to recovery | 72 phút |

**09:20 không phải thời điểm dữ liệu đã được sửa**: chỉ là chặn phát tán. **09:45 không đồng nghĩa hết vấn đề**: cần revalidate, đánh giá đầy đủ, consistency và downstream. **10:05 chưa chắc consumer có dữ liệu đúng**: 10:12 mới có bằng chứng áp dụng. Vì vậy một chỉ số chung tên `MTTR` mà không giải thích hai mốc đầu/cuối rất dễ gây hiểu lầm.

### 1.1. Bốn câu hỏi đo lường khác nhau

1. **Thấy vấn đề nhanh không?** Từ lúc bắt đầu ảnh hưởng cho tới tín hiệu phát hiện được ghi nhận đáng tin cậy.
2. **Nhận biết và xác nhận đúng không?** Từ alert → người phụ trách → xác minh bằng source, rule và evidence; có bao nhiêu cảnh báo sai?
3. **Ngăn tác động và sửa tận gốc nhanh không?** Thời điểm giảm rủi ro khác thời điểm correction/reprocessing hoàn tất.
4. **Người sử dụng đã phục hồi chưa?** Curated, decision ledger, data marts và consumers đã đồng bộ bản đúng chưa?

Để đánh giá đúng, cần lưu từng mốc cùng **bằng chứng, độ tin cậy và mẫu số**; không dùng “ticket closed” thay cho kết quả chất lượng đã được xác minh.

### 1.2. Liên hệ sáu chiều DATA_QUALITY

| Chiều chất lượng | Vấn đề thực tế | Mốc kết thúc đáng tin |
| --- | --- | --- |
| Đầy đủ | Manifest còn thiếu expected keys/partition. | Key-set hoặc count/range đã đối soát sau source sealed. |
| Hợp lệ | JSON sai kiểu, mã không thuộc miền cho phép. | Bản source/transform sửa được parse và rule validity PASS. |
| Chính xác | Tiền tệ hoặc giá thực tế sai. | Đối soát truth source được phê duyệt và backfill đúng. |
| Nhất quán | Hai hệ lưu số tiền/phiên bản khác nhau. | Reconciliation trên cùng grain/as-of/version đạt. |
| Duy nhất | Retry sinh hai current records cho một logical key. | Current projection idempotent và duplicate effects đã xử lý. |
| Kịp thời | Phân vùng/snapshot hoặc consumer đến muộn. | Hiện tại đã bắt kịp; **SLA trễ lịch sử vẫn lưu**. |

Một sự cố có thể ảnh hưởng **nhiều chiều**. Ví dụ missing partition dẫn tới completeness FAIL, dashboard revenue sai (consistency/accuracy risk) và vi phạm timeliness. Chỉ mở **một incident gốc** với nhiều impacted rules/datasets khi có chung nguyên nhân và policy liên kết; không cộng số alert theo chiều thành số vụ việc khác nhau.

## 2. Định nghĩa một “vấn đề” và ranh giới đo lường

### 2.1. DQ failure, measurement failure và incident không đồng nghĩa

- **DQ rule FAIL:** có đủ chứng cứ rằng một phép kiểm áp dụng và dữ liệu vi phạm.
- **INSUFFICIENT_DATA (U):** chưa đủ input/reference/snapshot để kết luận P/F; chưa tự là data FAIL.
- **NOT_APPLICABLE (N/A):** chứng minh rule không áp dụng cho subtype/cohort đã xác định.
- **MISSING_RESULT/STALE_RESULT:** dự kiến có phép kiểm nhưng worker timeout, kết quả thiếu hoặc sai phiên bản; là lỗi đo lường/thu thập.
- **Monitoring alert:** tín hiệu điều kiện đã vượt policy, có thể đúng hoặc báo sai.
- **Confirmed incident:** nhóm tác động đã được xác nhận, có scope, owner, nguyên nhân sơ bộ, mốc thời gian và evidence.

Một rule FAIL trên 10.000 records có thể tạo **một incident** (producer bug) thay vì 10.000 incidents. Ngược lại, một incident có thể chứa nhiều triệu record bị ảnh hưởng. Phải định nghĩa khóa vụ việc/correlation policy trước khi tính MTTR.

### 2.2. Khóa incident và phạm vi ảnh hưởng

Một khóa thực hành:

```text
incident_id: INC-101
incident_family: SOURCE_COMPLETENESS
tenant_scope: T1
source_system: SALES_A
affected_source_window: 2026-12-10T09:00+07/10:00+07
affected_partition: p02
symptom_rule_ids: [EXPECTED_SOURCE_KEYS_PRESENT, PUBLISH_READY]
source_manifest_id: manifest-S12
severity: SEV2
owner: sales-data-ingestion
```

**Không dùng riêng `rule_id` làm incident key.** Cùng rule có thể lỗi ở hai sources với root causes độc lập. Cũng không dùng một `document_id` cho incident kéo dài nhiều partitions. Một correlation key thực tế nên gồm nguồn, cohort/window, failure fingerprint, causal source/revision và cách xử lý merge/split đã được duyệt.

### 2.3. Lỗi bản ghi, lỗi nguồn và lỗi hệ đo

| Grain | Trường hợp | Đo riêng |
| --- | --- | --- |
| Record/rule instance | `buyer.id` thiếu ở một invoice. | Số rule FAIL, tỷ lệ lỗi theo expected population. |
| Batch/partition | 200 expected orders không đến. | Số affected keys/partitions, source window SLIs. |
| Pipeline | Evaluator timeout, không ghi decision. | Rule-execution availability, MISSING_RESULT, retry age. |
| Reference | Registry chưa chốt as-of 09:55. | Reference-readiness lag, U pending age. |
| Consumer | Consumer áp revision cũ. | Consumer recovery lag và applied checkpoint. |
| Incident | Một nguyên nhân/tác động liên kết nhiều triệu records. | TTD/TTC/verified resolution/recovery và severity. |

Nếu tổ chức đổi chính sách **gộp incident** từ “một incident mỗi record” sang “một incident mỗi producer outage”, giá trị trung bình MTTR có thể thay đổi mạnh dù tốc độ sửa không đổi. Lưu version `incident_grouping_policy` và không so trend thiếu điều kiện.

### 2.4. Scope, owner, severity và trạng thái phải có nghĩa

Một incident tối thiểu ghi:

```text
incident_id / episode_id
incident_classification:
  CONFIRMED_DATA_QUALITY / CONFIRMED_PIPELINE /
  CONFIRMED_REFERENCE / FALSE_ALARM / UNDER_REVIEW
impact:
  expected_population, confirmed_affected, unassessable,
  data_products, consumers, business_deadline
owner/oncall_team, escalation_state, severity_policy_version
detection_policy_version, incident_grouping_policy_version
occurrence_start_evidence, timestamps/provenance
root_cause and remediation links
```

Severity phải xuất phát từ business impact (tính chất sản phẩm dữ liệu, số consumers, độ nhạy, SLA), không chỉ số lượng log `ERROR`. Một error trong báo cáo thanh toán có thể nghiêm trọng hơn hàng nghìn thiếu trường không bắt buộc trong dữ liệu tạm.

### 2.5. Vụ việc tái phát hoặc bị mở lại

Một incident “resolved” lúc 10:05 nhưng cùng lỗi trở lại lúc 10:30 có thể là:

- **Reopen episode** vì fix chưa thực sự ổn định.
- **Incident mới** nếu có nguồn/snapshot/nguyên nhân mới.

Phải có policy và evidence xác định; không âm thầm xóa mốc 10:05. Khi reopen, lưu `episode_no`, `reopened_at` và các lần đánh giá lại. Dashboard cần tách **first resolution**, **final sustained resolution**, **reopen rate** và **repeat-incident frequency**.

## 3. Dòng thời gian chuẩn từ phát sinh đến phục hồi

### 3.1. Các mốc quan sát bắt buộc và tùy chọn

| Mốc | Ý nghĩa | Bằng chứng điển hình |
| --- | --- | --- |
| `occurrence_start` | Bắt đầu tác động thực tế. | Source commit/expected deadline/first bad version. |
| `detected_at` | Tín hiệu được monitor ghi nhận đáng tin. | Alert/event có ID và source/rule version. |
| `acknowledged_at` | Người/đội trực thực sự nhận xử lý. | On-call ACK; auto-receipt không thay human ACK nếu SLO quy định. |
| `confirmed_at` | Xác minh đây là vấn đề thật có ảnh hưởng. | Manifest/reference/row proof + triage owner. |
| `mitigated_at` | Giảm rủi ro hoặc dừng lan truyền. | Freeze publish, quarantine, rollback có audit. |
| `source_corrected_at` | Producer/transform đã gửi bản sửa. | New source revision/CDC offset. |
| `revalidation_started_at` | Rule/pipeline tái kiểm. | New evaluation run + pinned snapshots. |
| `verified_resolved_at` | Kiểm chứng bằng dữ liệu/bằng chứng rằng lỗi đã được giải quyết trong scope. | Rule P/F/U/N/A/M accounting + source manifests + RCA. |
| `consumer_recovered_at` | Required downstream consumers đã áp kết quả mới. | Applied decision version/checkpoint/reconciliation. |
| `closed_at` | Hồ sơ sự cố được đóng theo policy. | Approval/audit/RCA/observation window. |

Thời điểm `closed_at` có thể **sau** `consumer_recovered_at` để chờ RCA, nhưng cũng có thể bị ticket bot đóng sớm sai quy trình. Không dùng `closed_at` làm độ trễ khắc phục dữ liệu khi chưa định nghĩa nó có nghĩa gì.

### 3.2. Sơ đồ trạng thái có nhánh báo sai

```mermaid
flowchart TD
    A["Expected data / detector signal"] --> B["DETECTED"]
    B --> C["ACKNOWLEDGED"]
    C --> D{"Triaged with evidence?"}
    D -->|Confirmed impact| E["CONFIRMED"]
    D -->|Verified false alarm| FA["FALSE_ALARM_DISMISSED"]
    D -->|Not enough evidence| U["UNDER_REVIEW / awaiting reference"]
    U --> D
    E --> M["MITIGATED / stop propagation"]
    M --> R["SOURCE_CORRECTED / reprocess"]
    R --> V{"Verified DQ scope passes and complete?"}
    V -->|No| R
    V -->|Yes| VR["VERIFIED_RESOLVED"]
    VR --> CC{"Required consumers caught up?"}
    CC -->|No| CC
    CC -->|Yes| REC["CONSUMER_RECOVERED"]
    REC --> CL["VERIFIED_CLOSED after RCA/approval"]
    CL -->|Recurrence by policy| RE["REOPEN episode or new incident"]
    RE --> E
```

Sơ đồ thể hiện **quan hệ logic**, không khẳng định mọi sự cố đều có đủ tất cả các mốc. Một vấn đề chỉ cần rollback config là khôi phục nhanh mà không có `SOURCE_CORRECTED` truyền thống; một cảnh báo sai được kết thúc bằng `FALSE_ALARM_DISMISSED` chứ không được tính thời gian “sửa dữ liệu” bằng 0.

### 3.3. Trình tự thời gian và causal order

Thông thường:

\[
t_{\mathrm{detected}}\le t_{\mathrm{ack}}
\le t_{\mathrm{confirmed}}\le t_{\mathrm{verified}}
\le t_{\mathrm{consumer\_recovered}}
\]

Nhưng hệ phân tán có thể ghi `recorded_at` trễ hoặc dùng các đồng hồ lệch. Điều kiện cần kiểm là **sự kiện xảy ra thực tế**, nguồn đồng hồ và causal sequence; không sắp xếp theo timestamp thô rồi âm thầm đổi lịch sử. Đôi khi một biện pháp containment được áp trước khi xác nhận đầy đủ—hãy ghi đúng mốc thực tế và định nghĩa metric nào áp dụng, không sửa `mitigated_at` cho hợp “mẫu chuẩn”.

### 3.4. Những mốc cần đo cả business time và observation time

Một thiếu dữ liệu có thể bắt đầu 09:00 nhưng chỉ được xác nhận từ producer manifest sealed lúc 09:20. Cần tách:

```text
source_event_or_deadline_time = 09:00
manifest_sealed_at = 09:20
detector_observed_at = 09:22
alert_recorded_at = 09:22:01
human_acknowledged_at = 09:24
confirmed_at = 09:26
```

Nếu mục tiêu là “phát hiện từ lúc dữ liệu lẽ ra phải có” thì TTD≈22 phút. Nếu mục tiêu là “phát hiện sau khi manifest chốt” thì ≈2 phút. **Cả hai có thể hữu ích nhưng không phải cùng SLI**; đặt tên rõ và báo cả khả năng source chậm xuất manifest.

### 3.5. Stage event vs trạng thái current

Lưu mỗi chuyển trạng thái dạng **append-only event**:

```json
{
  "incident_id": "INC-101",
  "episode_no": 1,
  "event_id": "INC-101-E03",
  "stage": "CONFIRMED",
  "occurred_at": "2026-12-10T09:16:00+07:00",
  "recorded_at": "2026-12-10T09:16:20+07:00",
  "actor": "sales-data-steward",
  "source_snapshot_id": "orders-S12",
  "evidence_ref": "restricted-confirmation-proof",
  "cause_key": "missing-partition-p02"
}
```

Current status là projection từ event ledger; có thể được rebuild/reconciled. **Không chỉ lưu `last_status` và overwrite thời điểm**, vì khi muốn tính thời gian xác nhận/khắc phục hoặc điều tra reopen sẽ mất lịch sử.

## 4. Các KPI thời gian: định nghĩa công thức trước khi gọi tên MTTD/MTTR

### 4.1. Time to detect (TTD) và MTTD

Với incident `i` có thời điểm bắt đầu xác minh được:

\[
TTD_i=t_{\mathrm{detected},i}-t_{\mathrm{occurrence},i}
\]

\[
MTTD=\frac{\sum_{i\in I_{\mathrm{eligible}}}TTD_i}
{|I_{\mathrm{eligible}}|}
\]

**Tập eligible**: incidents thật (hoặc loại cụ thể theo định nghĩa), onset có proof và detection timestamp đáng tin, cùng cohort/cutoff. Không đếm false alarms vào MTTD của true incidents; cũng không loại các vụ khó xác định onset rồi giấu số **unknown-onset**.

### 4.2. Time to acknowledge (TTA), time to confirm (TTC)

\[
TTA_i=t_{\mathrm{acknowledged},i}-t_{\mathrm{detected},i}
\]

\[
TTC_i=t_{\mathrm{confirmed},i}-t_{\mathrm{detected},i}
\]

**TTA** đo tốc độ người/đội phản hồi. **TTC** đo thời gian thu thập đủ chứng cứ để xác nhận. Một bot tự ACK ngay nhưng steward mất 3 giờ mới xác nhận không thể được đánh giá như “xử lý trong 0 giây”.

Tên `MTTA` thường được hiểu là **mean time to acknowledge**, nhưng ở một số tổ chức còn có nghĩa khác; phải xuất định nghĩa với from/to và population. Có thể báo **p50/p90/p95** bên cạnh trung bình vì tail latency trên sự cố nghiêm trọng rất quan trọng.

### 4.3. Time to mitigate và time to correct

\[
TTM_i=t_{\mathrm{mitigated},i}-t_{\mathrm{confirmed},i}
\]

\[
TTCorr_i=t_{\mathrm{source\_corrected},i}
-t_{\mathrm{confirmed},i}
\]

Giảm tác động (ví dụ dừng publish) không chứng minh data đã đúng; source correction (ví dụ bản CDC mới) không chứng minh consumer đã được cập nhật. Những sự cố không có `mitigation` vì lựa chọn khác cần trạng thái **not applicable / not observed according to policy**, không tự gán duration 0.

### 4.4. Thời gian tới khi xác minh giải quyết và khôi phục cuối

Đặt chỉ số **TTVR** rõ mốc:

\[
TTVR_i=t_{\mathrm{verified\_resolved},i}
-t_{\mathrm{confirmed},i}
\]

Và **end-to-end recovery**:

\[
TTER_i=t_{\mathrm{consumer\_recovered},i}
-t_{\mathrm{occurrence},i}
\]

Nếu tổ chức gọi `MTTR` là mean time to resolve **tính từ detected**, nó **khác** mean từ confirmed→verified và khác onset→consumer recovery. Trong báo cáo này **không dùng ký hiệu MTTR đơn độc**; viết `mean_time_confirmed_to_verified` hoặc `mean_time_onset_to_consumer_recovered`, ghi công thức và đối tượng.

### 4.5. Khoảng từ sửa nguồn tới kiểm lại cũng cần đo

\[
TTValidate_i=t_{\mathrm{verified\_resolved},i}
-t_{\mathrm{source\_corrected},i}
\]

Khoảng này phản ánh **reprocessing, backlog, kiểm lại quy tắc, chờ manifest/reference và publish gate**. Nếu source sửa lúc 09:45 nhưng đến 10:05 mới xác nhận thì `TTValidate=20 phút`. Rút ngắn công đoạn này cần tự động hóa recheck/reconciliation, không nhất thiết là yêu cầu producer sửa nhanh hơn.

### 4.6. Time to dismiss false alert là KPI khác

\[
TTDismiss_j=t_{\mathrm{false\_alarm\_dismissed},j}
-t_{\mathrm{detected},j}
\]

Với cảnh báo đã xác minh là báo sai, đo thời gian xác minh và bác bỏ, **không tính vào MTTR cho vấn đề thật**. Alert **chưa xác định** không được tự gọi false positive; có thể U/open. Muốn đo recall của detection còn cần cách tìm **các vấn đề thật không có alert**, không chỉ review những alert được phát.

### 4.7. Mẫu số, tình trạng chưa hoàn tất và không có kết quả

Ví dụ tại cutoff 12:00:

```text
detected incidents = 5
confirmed genuine incidents = 4
verified resolved incidents = 3
open confirmed incidents = 1
confirmed false alarms = 1
```

TTVR trung bình **chỉ của 3 resolved** có thể thấp nhưng che incident thứ tư đang kéo dài. Báo đồng thời **eligible counts, open counts, age of unresolved, censored cases và percent resolved within SLA**. Không gán duration 0 cho incident chưa resolve, cũng không tự coi nó “biến mất” khỏi báo cáo vì chưa có endpoint.

## 5. Phát sinh thực tế có thể không biết chính xác: xử lý thời điểm bất định

### 5.1. Vấn đề được phát hiện muộn hơn lúc bắt đầu

Source phát dữ liệu sai từ 08:30, nhưng bản đầu tiên có evidence được lưu từ 08:45 và monitor chỉ phát hiện lúc 09:00. **Không tự gán onset=09:00** vì đó là lúc phát hiện, sẽ làm TTD=0 và giấu độ trễ phát hiện.

Phải đi tìm bằng chứng từ source revision/history, expected partition deadline, consumer lineage, audit log hoặc backward profiling. Nếu không có đủ evidence, báo onset chưa xác định.

### 5.2. Onset interval thay vì đoán một timestamp

Nếu biết **dữ liệu vẫn tốt ở 08:30** và **đã xấu ở 08:45**, thời điểm onset thực nằm trong:

\[
t_{\mathrm{onset}}\in[08{:}30,\ 08{:}45]
\]

Alert lúc 09:00 dẫn tới:

\[
TTD \in [15,\ 30]\text{ phút}
\]

Không lấy trung điểm 08:37:30 làm **fact** trừ khi báo rõ đó là phép ước lượng với giả định. Với báo cáo, có thể lưu `occurrence_lower_at, occurrence_upper_at, onset_confidence` và hiển thị khoảng thay cho một “MTTD chính xác” giả.

### 5.3. Dữ liệu không tới khác dữ liệu tới nhưng sai

Nếu source kỳ vọng event E1 tại deadline 09:00 nhưng chưa nhận đến 09:15:

- **Missing source incident** có thể có onset theo *expected due time* 09:00 **nếu** manifest/lịch nguồn đã xác minh.
- **Rule validity incident** không thể được đánh FAIL trên payload E1 khi payload chưa đến.
- Một **consumer staleness incident** có thể bắt đầu ở business SLA khác (ví dụ 09:30), không phải cùng 09:00.

Chọn onset theo **loại sự cố và SLO contract**, không gắn một thời điểm vào mọi chiều DQ.

### 5.4. Source manifest chốt muộn làm ẩn detection latency

Một detector chỉ chạy sau khi producer đặt `sealed=true` lúc 10:00 cho window lẽ ra hết 09:00; detector phát hiện ngay 10:01. Nếu tính từ `sealed_at`, TTD chỉ 1 phút, nhưng người dùng đã mất dữ liệu 61 phút.

Giám sát ít nhất **hai độ trễ**: source-manifest-seal lag so với deadline và detector delay sau readiness. Tùy cam kết đối với người tiêu dùng, end-to-end onset-to-detect sẽ bao gồm thời gian chậm của producer.

### 5.5. Cảnh báo dự báo và phát hiện trước khi tác động xảy ra

Một monitor dự đoán partition sẽ bị thiếu từ 08:55 trong khi SLA 09:00. Đây là **early warning**, không nên tạo TTD=-5 phút như thể phát hiện “sự cố đã xảy ra”. Ghi riêng:

```text
warning_at=08:55
expected_deadline=09:00
incident_occurrence_at=09:00 (if missing at deadline)
incident_detected_at=09:01
lead_time_before_deadline=5 minutes
confirmed TTD=1 minute
```

Early warnings có thể ngăn incident xảy ra; theo dõi **prevented incidents, forecast precision và lead time** riêng thay vì trộn với những sự cố thật đã phát sinh.

### 5.6. Đồng hồ phân tán và timestamp provenance

`occurred_at` ghi theo source system có thể lệch `recorded_at` ở observability store; event tới muộn còn có thể replay với timestamp cũ. Cần:

- UTC instant hoặc `timestamptz` chuẩn hóa, timezone hiển thị riêng.
- NTP/clock skew health, source clock quality và ingest offset.
- `occurred_at` (theo chứng cứ sự kiện), `recorded_at` (vào ledger), `observed_at` (detector thấy) tách biệt.
- `causality_seq` hoặc source version để xử lý sự kiện đến sai thứ tự.
- Chính sách xử lý negative durations/unknown timestamps, không âm thầm `ABS(duration)`.

Một duration âm có thể là **clock/order/provenance defect** phải quarantine metric/review, không gán 0 để cải thiện SLO.

## 6. Thiết kế phát hiện: từ tín hiệu đến incident thật

### 6.1. Nguồn phát hiện và chi phí độ trễ

| Cơ chế | Bắt được gì | Điều có thể bỏ sót |
| --- | --- | --- |
| **Ingest-time validation** | JSON sai, trường thiếu, schema/type. | Source hoàn toàn không gửi event nên không có gì để validate. |
| **Source manifest reconciliation** | Expected key/partition thiếu, count lệch. | Manifest chưa chốt hoặc chính manifest sai. |
| **Rule-based quality monitor** | Completeness, validity, uniqueness, reference/consistency. | Rule chưa có, unknown applicability, execution MISSING. |
| **Drift/anomaly detector** | Thay đổi phân phối, spike lỗi hoặc source mix. | Drift hợp lệ, lỗi nhỏ dưới ngưỡng, nguyên nhân chưa biết. |
| **Consumer reconciliation** | Curated/consumer version lệch hoặc tổng báo cáo sai. | Source bug và consumer cùng sai theo cách giống nhau. |
| **Người dùng báo cáo** | Lỗi nghiệp vụ chỉ người dùng mới phát hiện. | Tốn thời gian, phụ thuộc luồng phản hồi. |

Những cơ chế này có latency và provenance khác nhau. Ví dụ một **rule monitor** chạy mỗi 30 phút có thể phát hiện chậm tối đa gần 30 phút ngay cả khi phép kiểm tính chỉ mất vài mili giây. Tách **time from onset to next evaluation**, **evaluation latency** và **alert delivery latency** nếu muốn tối ưu đúng công đoạn.

### 6.2. Tín hiệu đầu tiên không nhất thiết là tín hiệu có thể kết luận

Một data drift alarm lúc 09:00 có thể do chiến dịch khuyến mại hợp lệ, còn đến 09:20 mới có evidence source missing. Hệ nên lưu:

```text
first_suspected_at = 09:00
first_actionable_detected_at = 09:20
confirmed_at = 09:30
signal_types = [DISTRIBUTION_DRIFT, SOURCE_KEY_GAP]
evidence = [source manifest, campaign schedule, row-level checks]
```

Tổ chức phải định nghĩa **`detected_at` là mốc nào**. Nếu coi mọi tín hiệu drift là detection thì MTTD giảm nhưng false alarms có thể tăng; nếu chỉ coi khi đã confirmed thì TTD bị trộn với TTC, không đo được chất lượng detector. Khuyến nghị giữ các mốc **suspected / actionable_detected / confirmed** riêng với policy có version.

### 6.3. Phát hiện hiện tượng lỗi chứ không chỉ lỗi bộ kiểm

Một rule worker timeout có thể tạo alert lúc 09:07. Điều này chứng minh **khả năng đánh giá bị gián đoạn**, không chứng minh nguồn có lỗi. Một kiểm tra không có kết quả còn có thể che 200 records sai. Dashboard cần:

- `expected_rule_instances` và `executed_rule_instances`.
- `PASS/FAIL/U/verified_NA/MISSING/STALE`.
- `first_missing_evaluation_at` và `time_to_restore_measurement`.
- `source expected/received` độc lập.
- Tình trạng rule catalog, reference readiness và chính metric collection.

Khi khôi phục evaluator, có thể phát hiện **DQ incident bị che trước đó**. Nếu thời điểm nguồn bắt đầu sai đã có bằng chứng, TTD của DQ incident tính từ onset thật tới detection, không từ lúc evaluator được restart.

### 6.4. Alert grouping và vấn đề trùng lặp

Một producer gửi sai `currency` làm 50.000 rules FAIL và phát nhiều alerts. Nếu incident platform mở 50.000 tickets, `mean_time_to_confirm` và `MTTR` bị bóp méo theo số records; nếu gộp mọi lỗi `CURRENCY` của mọi tenants thành một ticket, lại có thể che hai nguồn lỗi độc lập.

Grouping policy ví dụ:

```text
correlation_key =
  environment + tenant_scope + source_system
  + root_failure_fingerprint
  + impacted_source_window_group
  + source_version

do not group solely by:
  rule_id, document_id or human-readable error text
```

Giữ `alert_id` để đếm alerts và `incident_id` để đếm incidents. Một alert được dedup/gộp vào incident đang mở phải giữ `first_seen_at`, nguồn chứng cứ và impacted scope; không xóa lịch sử rồi làm TTD ngắn hơn.

### 6.5. Precision/recall của bộ phát hiện

Với một truth set từ review độc lập:

| Ground truth | Có alert | Không alert |
| --- | --- | --- |
| Có vấn đề thật | TP | FN |
| Không có vấn đề thật | FP | TN |

\[
\mathrm{precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{recall}=\frac{TP}{TP+FN}
\]

Để đo **MTTD đáng tin**, detector cần phát hiện các sự cố đủ sớm và giảm false alarms. Một monitor phát 100 cảnh báo/ngày, 99 là báo sai, có thể có TTD thấp trên 1 incident thật nhưng tạo **chi phí xác nhận** rất lớn. Ngược lại, monitor không phát gì có 0 false alerts nhưng không thể gọi là tốt nếu bỏ sót incidents thật. Khi thiếu truth-reviewed non-alerts, không tuyên bố recall.

### 6.6. Alert có thể đến trước khi xác minh source completeness

Nguồn kỳ vọng 1.000 messages, đã nhận 800, producer manifest chưa chốt. Phát cảnh báo `SOURCE_INCOMPLETE_PROVISIONAL` để người trực điều tra có thể hữu ích, nhưng **không kết luận confirmed DQ FAIL** khi chưa đủ proof. Sau source seal và deadline, nếu thiếu 200 có thể cập nhật incident cùng evidence, `confirmed_at` mới và trigger remediation.

Điều này làm TTC không bằng 0 dù hệ detection đã đúng. Đó là chi phí **xác nhận bằng chứng**, không nhất thiết là detector kém.

## 7. Xác nhận sự cố: kiểm chứng để không đóng nhầm hay làm mất thời gian

### 7.1. Bảng phân loại khi triage

| Tín hiệu | Điều cần xác nhận | Outcome vận hành |
| --- | --- | --- |
| `count_expected=1000, received=800` | Manifest nguồn đã sealed và keyspace verified? | Confirmed missing source hoặc pending/U. |
| `customer reference JOIN NULL` | Reference snapshot đã đủ theo tenant/keyspace/as-of chưa? | Confirmed orphan/FAIL hoặc U. |
| `amount_vnd < 0` | Đây là SALE hay REFUND hợp lệ? | Confirmed validity FAIL hoặc business exception. |
| `duplicate order_id` | Grain là order hay event/CDC revision? | DQ duplicate hoặc multiple legitimate events. |
| `PSI lớn` | Source mix/campaign/schema change/arrival completeness? | Drift cần điều tra; không tự là DQ FAIL. |
| `job timeout` | Decision đã commit nhưng client không ACK? | Infra incident, MISSING_RESULT hoặc already committed. |
| `consumer stale` | Consumer required list và authoritative decision version? | Confirmed downstream consistency issue. |

Một vụ việc có thể **được xác nhận là vấn đề availability** của data product mà root cause dữ liệu chưa biết. Phân biệt `CONFIRMED_IMPACT` và `ROOT_CAUSE_VERIFIED`; không bắt người trực chờ RCA đầy đủ mới được xem là confirmed.

### 7.2. Mức bằng chứng tối thiểu

Với incident thật nên có:

```yaml
incident_id: "INC-101"
confirmation:
  incident_classification: "CONFIRMED_DATA_QUALITY"
  occurred_from: "2026-12-10T09:00:00+07:00"
  detection_signal_ref: "alert-source-gap-009"
  source_manifest_ref: "manifest-S12"
  expected_partition: "p02"
  observed_partition: null
  source_sealed: true
  manifest_integrity_verified: true
  confirmed_at: "2026-12-10T09:16:00+07:00"
  confirmed_by: "sales-data-steward"
  rule_id: "EXPECTED_SOURCE_PARTITIONS_PRESENT"
  rule_version: "v3"
  evidence_ref: "restricted-proof-INC-101"
```

**Các ID chỉ minh họa.** `manifest_integrity_verified=true` là kết quả của bước xác thực độc lập trên manifest/signature/checkpoint, không tự trở thành fact chỉ vì YAML ghi true. Với hồ sơ cá nhân/tài chính, lưu evidence metadata và locator có quyền, tránh in raw payload/PII trong ticket.

### 7.3. Xác nhận từng lớp sự cố riêng

Với source missing:

1. Kiểm expected source windows/partitions đã được producer cam kết.
2. Kiểm receipt/offset ledger, detect gaps và unexpected keys.
3. Kiểm cutoff, watermark và thông tin sửa hồi tố.
4. Xác định impacted data products/consumers.
5. Ghi `confirmed_at` và evidence; nếu nguồn chưa đủ proof thì tiếp tục pending.

Với reference:

1. Kiểm key namespace/tenant, source revision và event as-of time.
2. Kiểm registry completeness/CDC watermark và valid-time interval.
3. Phân biệt `NOT_FOUND_WITH_READY_REFERENCE` với `NOT_FOUND_REFERENCE_NOT_READY`.
4. Xác nhận impact và lưu reference snapshot version.

Với accuracy:

1. Chọn truth source độc lập có thẩm quyền.
2. Kiểm same grain, unit/currency, FX version và rounding.
3. Kiểm sample design nếu chỉ review một số records; không khẳng định toàn population từ mẫu chọn thiên lệch.
4. Xác nhận lỗi, mức ảnh hưởng và reviewer evidence.

### 7.4. Time to confirm phải gồm cả độ chờ bằng chứng

`TTC` có thể kéo dài vì producer manifest trễ hoặc cần xác minh chứng từ. Để tối ưu, tách:

```text
alert_to_first_triage
triage_to_source_manifest_ready
triage_to_reference_ready
time_waiting_for_business_owner
verification_compute_duration
decision_recording_lag
```

Không gán tất cả thời gian này cho on-call. Nếu 60 phút TTC do **reference snapshot chưa sealed**, cần ưu tiên reference readiness, không chỉ ép nhân viên “ack nhanh”.

### 7.5. Xác nhận nhầm: false alarms và thay đổi phân loại

Alert ban đầu có thể được đánh `UNDER_REVIEW`, rồi `FALSE_ALARM_DISMISSED` do nguồn gửi đúng theo thay đổi lịch nghiệp vụ đã duyệt. Lưu:

- `detected_at`, `dismissed_at` và reason `VALID_BUSINESS_EXCEPTION`.
- Evidence của exception/change calendar/contract version.
- Reviewer và approval.
- Impact on detector rule (cần sửa threshold/generator không?).

**Không tính một false alarm là “resolved DQ incident trong 0 phút”.** Nếu alert đã được báo sai rồi sau đó phát hiện thực ra có lỗi, tạo **classification correction** có audit và cập nhật metric revision, không xóa nhãn cũ âm thầm.

### 7.6. Không đồng nhất “confirmed” với “nguyên nhân đã biết”

Ví dụ revenue dashboard lệch nguồn ledger 5% với proof đầy đủ → **impact đã confirmed** ngay khi chưa biết là FX bug, duplicate join hay source correction. Tách các milestones:

```text
confirmed_impact_at
suspected_root_cause_at
verified_root_cause_at
fix_approved_at
```

Việc ghi `confirmed_at` sau khi đã tìm được root cause sẽ làm TTC dài giả tạo và che khả năng triage phát hiện impact từ sớm.

## 8. Khắc phục: containment, correction, verification và consumer recovery

### 8.1. Một lỗi có nhiều “đã xong”

Một batch source có 200 records sai:

| Hành động | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| Chặn publish lúc 09:20 | Ngừng phát tán dữ liệu lỗi mới. | 200 records đã được sửa. |
| Gửi source revision 2 lúc 09:45 | Producer phát bản correction. | Parser/rule/consumer đều đã nhận. |
| Backfill staging lúc 09:55 | Transform đã chạy lại. | Full manifest/quality checks đã đủ. |
| Verified data DQ lúc 10:05 | Scope đã đạt theo evidence và rule-set version. | Consumer/dashboard đã cập nhật. |
| Consumer applied lúc 10:12 | Required destinations cùng decision/data revision. | Historical SLA breach biến mất. |
| RCA approved lúc 11:30 | Hồ sơ sự cố có action chống tái phát. | Không thể reopen sau đó. |

Một **fix patch** không có validation proof là **candidate correction**, không phải resolution. Một replay job trả exit code 0 không chứng minh mọi expected keys đã đến hoặc outputs downstream đã đổi.

### 8.2. Điều kiện verified resolution cho DATA_QUALITY

Tối thiểu:

1. Expected impacted scope có manifest/source checkpoint đã xác minh; không dùng received-only denominator.
2. Source/current authoritative revisions đã được xác định; không trộn source versions.
3. Các hard DQ checks liên quan đã **chạy đúng rule/snapshot và có bằng chứng**.
4. Không còn confirmed FAIL trong scope cần sửa, hoặc có waiver/exception được owner phê duyệt rõ ràng.
5. Mandatory U/MISSING có owner và explicit closure policy; **không tự đổi U/M thành PASS/N/A**.
6. Kiểm uniqueness/idempotency sau replay để không nhân đôi logical effects.
7. Reconciliation giữa source, staging, curated và required data products.
8. Lưu `verified_resolved_at` theo thời điểm **bằng chứng đánh giá đạt**, không lấy thời gian người sửa ticket.

Một sự cố có waiver được phê duyệt có thể chuyển trạng thái **RISK_ACCEPTED** và đóng theo governance, nhưng phải **giữ rule FAIL gốc**; không gọi đó là “khắc phục thành công” nếu data thực vẫn sai.

### 8.3. Đo thời gian source fix và hệ đo recheck

`TTSourceFix` phản ánh thời gian producer cần sửa; `TTValidation` phản ánh thời gian chờ pipeline/manifest/reference/recheck. Hệ có thể cải thiện TTVR theo hai cách khác nhau:

- Đưa root cause về source, thêm validation trước khi producer publish.
- Tăng khả năng reprocess tự động, tránh queue lag, giảm thời gian chờ evidence/owner.

Nếu chỉ chấm một chỉ số MTTR cho team DQ, rất dễ quy trách nhiệm sai cho thời gian producer hoặc consumer. Breakdown theo owner/đoạn trong hành trình giúp phân bổ công việc rõ hơn.

### 8.4. Consumer recovery: phần thường bị bỏ sót

Decision ledger đã PASS v2 nhưng BI mart còn dùng v1. Muốn xác nhận consumer recovered:

```text
required_consumers = [finance_mart, order_search, fraud_view]
authoritative_decision_version = 2

finance_mart.applied_version = 2
order_search.applied_version = 2
fraud_view.applied_version = 1

consumer_recovered = false
```

Không kết thúc **end-to-end recovery** khi còn một consumer bắt buộc stale. Phải quản trị `required_consumer_set_version` và effective time: nếu thêm một consumer sau sự cố, không tự hồi tố làm TTER kéo dài mà không restate policy.

### 8.5. Replay/backfill và idempotency

Một source revision mới có thể được truyền nhiều lần do at-least-once delivery. Kiểm:

- Stable key `(tenant,source,event_id,source_revision)`.
- `decision_version` và `applied_version` không giảm.
- Idempotency của upsert/outbox/inbox; replay không nhân đôi amount.
- Append-only audit nguồn/decision cũ.
- Rebuild impacted aggregates với same business grain/cutoff.

**Một pipeline “sửa dữ liệu” nhưng tạo duplicate effects là chưa hoàn thành khắc phục.** Với accuracy/consistency cần đối soát independent truth/source control totals, không chỉ kiểm job status.

### 8.6. Giảm tác động có thể xảy ra trước confirmed

Để tránh phát tán dữ liệu nhạy cảm hoặc khoản tiền sai, on-call có thể **quarantine ngay khi signal có rủi ro cao**, trước khi có proof cuối. Ghi `mitigated_at` theo hành động thật và `mitigation_basis=PRECAUTIONARY`; không ép timeline sửa từ confirmation sang mitigation sau để đảm bảo thứ tự đẹp.

Nếu công thức `confirmed→mitigated` cho duration âm trong trường hợp này, **không dùng nó** hoặc định nghĩa lại `detected→containment` cho toàn population. Không dùng `ABS()` hoặc max(0,duration) để xóa nguyên nhân.

### 8.7. Reopen và sustained recovery

Sự cố được kiểm PASS lúc 10:05 nhưng dòng dữ liệu mới lại lỗi lúc 10:30; nếu bug cùng root cause chưa giải quyết triệt để, incident nên được reopen hoặc mở episode mới theo policy. Metrics cần:

```text
first_verified_resolution_at
reopened_at
final_verified_resolution_at
sustained_stable_window_minutes
reopen_count / reopen_rate
number_of_fix_attempts
```

Không xóa first verified resolution, vì nó giúp đo **false fixes/relapse**. Một báo cáo chỉ tính lần sửa đầu có thể quá lạc quan; một báo cáo chỉ tính lần cuối cần công bố rõ sự thay đổi và các open/censored cases.

### 8.8. Timeliness lịch sử không được “chữa” bằng backfill

Nếu dữ liệu đúng xuất hiện sau deadline 60 phút, **current completeness** có thể đạt 100% nhưng **historical timeliness** vẫn FAIL. Bảng điều khiển cần hai series:

```text
current_dataset_completeness = PASS after backfill
historical_arrival_sla = FAIL for the original deadline
incident_verified_resolution = 10:05
incident_end_to_end_recovery = 10:12
```

Không xóa SLA breach trong lịch sử khi bộ dữ liệu đã được sửa; nếu cần thêm metric revision để phản ánh dữ liệu mới, giữ as-of cutoff và bản đo cũ.

## 9. PostgreSQL: mô hình incident và nhật ký chuyển trạng thái bất biến

Ví dụ sau dùng **PostgreSQL**. Các bảng chỉ minh họa cho bài học, không thay thế mọi constraint/transaction của hệ incident thật. Phân tách **incident**, **episode**, **transition events** để không mất mốc thời gian khi vụ việc được mở lại. Timestamps dùng `timestamptz`; biểu diễn giờ địa phương trong dữ liệu mẫu để dễ đọc, nhưng PostgreSQL lưu instant.

### 9.1. Danh mục incident và chính sách liên kết

```sql
CREATE SCHEMA IF NOT EXISTS dq_incident;

CREATE TABLE dq_incident.incidents (
    incident_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    incident_family text NOT NULL,
    classification text NOT NULL CHECK (
        classification IN (
            'CONFIRMED_DQ',
            'CONFIRMED_PIPELINE',
            'CONFIRMED_REFERENCE',
            'FALSE_ALARM',
            'UNDER_REVIEW'
        )
    ),
    severity text NOT NULL,
    grouping_policy_version text NOT NULL,
    detection_policy_version text NOT NULL,
    source_manifest_ref text,
    created_at timestamptz NOT NULL
);
```

`classification` là projection hiện tại, cần lịch sử **phân loại có version/evidence** khi thay đổi nhãn. Một detector có thể sửa chính sách grouping khiến số incidents thay đổi; không so số incidents/trend giữa hai grouping versions mà không giải thích.

### 9.2. Mỗi episode có mốc bắt đầu và độ chắc chắn riêng

```sql
CREATE TABLE dq_incident.episodes (
    incident_id text NOT NULL
        REFERENCES dq_incident.incidents(incident_id),
    episode_no integer NOT NULL CHECK (episode_no >= 1),
    occurrence_lower_at timestamptz,
    occurrence_upper_at timestamptz,
    onset_quality text NOT NULL CHECK (
        onset_quality IN ('EXACT','BOUNDED','UNKNOWN')
    ),
    onset_evidence_ref text,
    source_snapshot_id text,
    reference_snapshot_id text,
    PRIMARY KEY (incident_id, episode_no),
    CHECK (
        (
            onset_quality = 'UNKNOWN'
            AND occurrence_lower_at IS NULL
            AND occurrence_upper_at IS NULL
        )
        OR
        (
            onset_quality IN ('EXACT','BOUNDED')
            AND occurrence_lower_at IS NOT NULL
            AND occurrence_upper_at IS NOT NULL
            AND occurrence_lower_at <= occurrence_upper_at
        )
    ),
    CHECK (
        onset_quality <> 'EXACT'
        OR occurrence_lower_at = occurrence_upper_at
    )
);
```

Khi có `BOUNDED` onset, lưu **lower/upper bounds**; không đoán ngày từ detection. Khi source reference/correction làm đổi thời điểm được cho là bắt đầu, phải ghi **onset evidence/version revision**, không thay cột cũ âm thầm. Bài thực hành dùng các onset dạng EXACT cho 4 incidents thật, còn false alarm có UNKNOWN.

### 9.3. Append-only stage events

```sql
CREATE TABLE dq_incident.stage_events (
    incident_id text NOT NULL,
    episode_no integer NOT NULL,
    event_seq integer NOT NULL CHECK (event_seq >= 1),
    transition_id text NOT NULL UNIQUE,
    stage text NOT NULL CHECK (
        stage IN (
            'DETECTED',
            'ACKNOWLEDGED',
            'CONFIRMED',
            'MITIGATED',
            'SOURCE_CORRECTED',
            'REVALIDATION_STARTED',
            'VERIFIED_RESOLVED',
            'CONSUMER_RECOVERED',
            'FALSE_ALARM_DISMISSED',
            'REOPENED',
            'VALIDATION_FAILED'
        )
    ),
    occurred_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    actor_type text NOT NULL,
    evidence_ref text,
    reason_code text,
    PRIMARY KEY (incident_id, episode_no, event_seq),
    FOREIGN KEY (incident_id, episode_no)
        REFERENCES dq_incident.episodes (
            incident_id, episode_no
        )
);

CREATE INDEX incident_stage_by_time
ON dq_incident.stage_events (
    incident_id, episode_no, stage, occurred_at
);
```

**`event_seq` là thứ tự sự kiện có thẩm quyền**, `occurred_at` là thời điểm được chứng minh, `recorded_at` là thời điểm hệ thống lưu. Khi một event đến trễ, nó có thể có `recorded_at` lớn nhưng `occurred_at` nhỏ hơn những event đã đến trước. Không suy stage order chỉ bằng `recorded_at` hoặc `MIN(timestamp)` nếu có reopen/correction mà chưa xử lý event causality.

### 9.4. Impact scope và dữ liệu dùng để đóng incident

```sql
CREATE TABLE dq_incident.impact_scope (
    incident_id text NOT NULL,
    scope_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_window_id text,
    data_product text NOT NULL,
    expected_population bigint CHECK (
        expected_population >= 0
    ),
    confirmed_affected bigint CHECK (
        confirmed_affected >= 0
    ),
    unassessable_count bigint CHECK (
        unassessable_count >= 0
    ),
    source_manifest_ref text,
    rule_set_version text,
    impact_snapshot_version text NOT NULL,
    PRIMARY KEY (incident_id, scope_id),
    FOREIGN KEY (incident_id)
        REFERENCES dq_incident.incidents(incident_id)
);
```

Một incident có thể tác động nhiều `data_product` và nhiều source windows. `confirmed_affected` không nhất thiết cộng trực tiếp qua các data products vì cùng logical event có thể xuất hiện ở nhiều products. Muốn đếm tổng affected records, phải chọn grain/dedup policy; không cộng theo bảng này rồi bảo “số giao dịch lỗi toàn công ty”.

### 9.5. Bằng chứng và tính bất biến chưa do DDL bảo vệ hết

Những constraint còn cần trong production:

- Không sửa/xóa stage events lịch sử; append correction/retraction events có approval.
- `transition_id` là idempotency key; retry sau commit không tạo transition khác vô lý.
- Event `CONFIRMED` cần evidence, source/reference readiness và reviewer theo policy.
- `VERIFIED_RESOLVED` cần kiểm actual rule/source/consumer scope và evidence artifacts, không chỉ stage string.
- Một episode không có hai authoritative `DETECTED` đầu tiên; event correction/rollback phải có protocol rõ.
- Event seq/causal ordering/fencing do trusted event writer kiểm.
- Classification changes, stage/metric policy version, source snapshots có ledger và audit riêng.

Nếu một on-call gửi `VERIFIED_RESOLVED` mà chưa xác minh consumer, hệ có thể vẫn lưu **verified data-layer resolution**, nhưng `CONSUMER_RECOVERED` phải là stage khác với consumer receipts/proof.

### 9.6. Metric snapshots và version hóa kết quả

```sql
CREATE TABLE dq_incident.metric_snapshots (
    metric_id text NOT NULL,
    metric_definition_version text NOT NULL,
    report_scope text NOT NULL,
    as_of_cutoff timestamptz NOT NULL,
    metric_revision bigint NOT NULL
        CHECK (metric_revision >= 1),
    eligible_count bigint NOT NULL
        CHECK (eligible_count >= 0),
    unknown_onset_count bigint NOT NULL
        CHECK (unknown_onset_count >= 0),
    unresolved_count bigint NOT NULL
        CHECK (unresolved_count >= 0),
    value_seconds numeric(24,3),
    numerator_seconds numeric(28,3),
    denominator_count bigint,
    evidence_ref text NOT NULL,
    calculated_at timestamptz NOT NULL,
    PRIMARY KEY (
        metric_id, metric_definition_version, report_scope,
        as_of_cutoff, metric_revision
    )
);
```

Không chỉ lưu mỗi “MTTR=40”: cần cohort, count, thời gian đánh giá, definition version, unknown/censored và evidence. Metric lịch sử được tính lại sau late detection/retrospective onset correction phải tạo `metric_revision` mới và có liên kết phiên bản cũ, tránh làm chart thay ý nghĩa âm thầm.

## 10. PostgreSQL: fixture năm cảnh báo với bốn vấn đề thật

Fixture dưới đây là **dữ liệu kiểm thử tổng hợp**, không phải bản ghi một hệ thống thật. Mọi mốc đều trong ngày 10/12/2026, múi giờ `+07`. Ba incidents đã phục hồi, một incident xác nhận nhưng đang mở, một alert bị xác minh là báo sai.

### 10.1. Tạo năm incidents và episodes

```sql
INSERT INTO dq_incident.incidents (
    incident_id, tenant_id, source_system,
    incident_family, classification,
    severity, grouping_policy_version,
    detection_policy_version, source_manifest_ref,
    created_at
) VALUES
('INC-101','T1','SALES_A','SOURCE_MISSING',
 'CONFIRMED_DQ','SEV2','g-v1','det-v1','manifest-S12',
 '2026-12-10 09:07:00+07'),
('INC-102','T1','ERP_A','INVALID_JSON',
 'CONFIRMED_DQ','SEV3','g-v1','det-v1','manifest-E20',
 '2026-12-10 09:35:00+07'),
('INC-103','T1','REF_A','REFERENCE_LAG',
 'CONFIRMED_REFERENCE','SEV2','g-v1','det-v1','registry-R9',
 '2026-12-10 09:45:00+07'),
('INC-104','T1','SALES_A','DRIFT_WARNING',
 'FALSE_ALARM','SEV4','g-v1','det-v1','campaign-C4',
 '2026-12-10 11:00:00+07'),
('INC-105','T1','SALES_B','SOURCE_MISSING',
 'CONFIRMED_DQ','SEV2','g-v1','det-v1','manifest-SB8',
 '2026-12-10 11:12:00+07');

INSERT INTO dq_incident.episodes (
    incident_id, episode_no,
    occurrence_lower_at, occurrence_upper_at,
    onset_quality, onset_evidence_ref, source_snapshot_id
) VALUES
('INC-101',1,'2026-12-10 09:00:00+07',
 '2026-12-10 09:00:00+07',
 'EXACT','manifest-S12-due-time','orders-S12'),
('INC-102',1,'2026-12-10 09:30:00+07',
 '2026-12-10 09:30:00+07',
 'EXACT','source-revision-E20','erp-E20'),
('INC-103',1,'2026-12-10 09:40:00+07',
 '2026-12-10 09:40:00+07',
 'EXACT','reference-slo-R9','reference-R9'),
('INC-104',1,NULL,NULL,
 'UNKNOWN',NULL,'orders-S12'),
('INC-105',1,'2026-12-10 11:00:00+07',
 '2026-12-10 11:00:00+07',
 'EXACT','manifest-SB8-due-time','orders-SB8');
```

Giả định “EXACT” đến từ **nguồn chứng cứ được xác minh của fixture**. Với dữ liệu production, missing source có thể chỉ biết onset trong một khoảng do lịch đã thay đổi; khi đó phải sửa evidence/quality theo policy, không chỉ thay flag.

### 10.2. Sinh stage events bằng bảng offset có mốc tuyệt đối

Mỗi giá trị `minutes_after_detection` tính từ thời điểm detection của incident tương ứng. Điều này tránh phải gõ 27 timestamps thủ công và cho phép tự tính duration để kiểm.

```sql
WITH baseline(incident_id, detected_at) AS (
    VALUES
      ('INC-101',
       '2026-12-10 09:07:00+07'::timestamptz),
      ('INC-102',
       '2026-12-10 09:35:00+07'::timestamptz),
      ('INC-103',
       '2026-12-10 09:45:00+07'::timestamptz),
      ('INC-104',
       '2026-12-10 11:00:00+07'::timestamptz),
      ('INC-105',
       '2026-12-10 11:12:00+07'::timestamptz)
),
stage_offsets(incident_id, event_seq, stage,
              minutes_after_detection) AS (
    VALUES
      ('INC-101',1,'DETECTED',0),
      ('INC-101',2,'ACKNOWLEDGED',3),
      ('INC-101',3,'CONFIRMED',9),
      ('INC-101',4,'MITIGATED',13),
      ('INC-101',5,'SOURCE_CORRECTED',38),
      ('INC-101',6,'VERIFIED_RESOLVED',58),
      ('INC-101',7,'CONSUMER_RECOVERED',65),

      ('INC-102',1,'DETECTED',0),
      ('INC-102',2,'ACKNOWLEDGED',3),
      ('INC-102',3,'CONFIRMED',6),
      ('INC-102',4,'MITIGATED',15),
      ('INC-102',5,'SOURCE_CORRECTED',25),
      ('INC-102',6,'VERIFIED_RESOLVED',35),
      ('INC-102',7,'CONSUMER_RECOVERED',40),

      ('INC-103',1,'DETECTED',0),
      ('INC-103',2,'ACKNOWLEDGED',3),
      ('INC-103',3,'CONFIRMED',8),
      ('INC-103',4,'MITIGATED',20),
      ('INC-103',5,'SOURCE_CORRECTED',45),
      ('INC-103',6,'VERIFIED_RESOLVED',50),
      ('INC-103',7,'CONSUMER_RECOVERED',60),

      ('INC-104',1,'DETECTED',0),
      ('INC-104',2,'ACKNOWLEDGED',2),
      ('INC-104',3,'FALSE_ALARM_DISMISSED',10),

      ('INC-105',1,'DETECTED',0),
      ('INC-105',2,'ACKNOWLEDGED',3),
      ('INC-105',3,'CONFIRMED',8)
)
INSERT INTO dq_incident.stage_events (
    incident_id, episode_no, event_seq, transition_id,
    stage, occurred_at, recorded_at,
    actor_type, evidence_ref, reason_code
)
SELECT
    s.incident_id,
    1,
    s.event_seq,
    s.incident_id || '-T-' || s.event_seq::text,
    s.stage,
    b.detected_at
        + s.minutes_after_detection * INTERVAL '1 minute',
    b.detected_at
        + s.minutes_after_detection * INTERVAL '1 minute'
        + INTERVAL '10 seconds',
    CASE WHEN s.stage = 'ACKNOWLEDGED'
         THEN 'HUMAN' ELSE 'TRUSTED_WORKFLOW' END,
    'evidence-' || s.incident_id || '-'
        || s.event_seq::text,
    'FIXTURE_' || s.stage
FROM stage_offsets AS s
JOIN baseline AS b USING (incident_id);
```

Mục này dùng **một episode** cho mỗi incident nên có thể lấy timestamp stage đầu tiên trong query. Với production có `REOPENED`, multiple attempts/re-evaluations và correction events, cần chọn đúng authoritative transitions theo `episode_no, event_seq, decision_version` và không dùng `MIN(stage_time)` không điều kiện để gộp các episodes.

### 10.3. Bảng kỳ vọng sau INSERT

| Incident | Phát sinh | Detect | Ack | Confirm | Mitigate | Source corrected | Verified | Consumer recovered |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| INC-101 | 09:00 | 09:07 | 09:10 | 09:16 | 09:20 | 09:45 | 10:05 | 10:12 |
| INC-102 | 09:30 | 09:35 | 09:38 | 09:41 | 09:50 | 10:00 | 10:10 | 10:15 |
| INC-103 | 09:40 | 09:45 | 09:48 | 09:53 | 10:05 | 10:30 | 10:35 | 10:45 |
| INC-104 | — | 11:00 | 11:02 | *False alarm 11:10* | — | — | — | — |
| INC-105 | 11:00 | 11:12 | 11:15 | 11:20 | — | — | **Đang mở lúc 12:00** | — |

**Không gán trống là 0 phút.** INC-104 là false alarm được dismiss; INC-105 chưa có endpoint verified. Hai trường hợp này không nằm trong tập durations confirmed→verified đã hoàn tất, nhưng vẫn phải báo trong denominator của alert/pending metrics.

### 10.4. Kiểm impact scope độc lập

```sql
INSERT INTO dq_incident.impact_scope (
    incident_id, scope_id, tenant_id, source_system,
    source_window_id, data_product,
    expected_population, confirmed_affected,
    unassessable_count, source_manifest_ref,
    rule_set_version, impact_snapshot_version
) VALUES
('INC-101','orders-curated-W09','T1','SALES_A','W09',
 'orders_curated',1000,200,0,'manifest-S12','dq-rules-v4','S12'),
('INC-102','erp-parser-W09','T1','ERP_A','W09',
 'invoice_staging',500,20,0,'manifest-E20','dq-rules-v4','E20'),
('INC-103','customer-reference-W09','T1','REF_A','W09',
 'customer_enrichment',800,0,80,'registry-R9','dq-rules-v4','R9'),
('INC-105','orders-curated-W11','T1','SALES_B','W11',
 'orders_curated',600,140,0,'manifest-SB8','dq-rules-v4','SB8');
```

Với INC-103 có 80 records **unassessable** do reference lag nhưng chưa thể kết luận 80 records là sai thực tế. Incident về availability của reference đã confirmed, còn các row-level referential outcomes có thể là U. Nếu nguồn cố tình ghi `confirmed_affected=0` nghĩa **không có records sai được chứng minh**, không phải “reference incident không có tác động”.

## 11. PostgreSQL: dựng timeline và kiểm tính hợp lệ các mốc

### 11.1. Từ event ledger ra một timeline cho một episode

```sql
WITH timeline AS (
    SELECT
        c.incident_id,
        p.episode_no,
        c.incident_family,
        c.classification,
        c.severity,
        p.onset_quality,
        p.occurrence_lower_at,
        p.occurrence_upper_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'DETECTED'
        ) AS detected_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'ACKNOWLEDGED'
        ) AS acknowledged_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'CONFIRMED'
        ) AS confirmed_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'MITIGATED'
        ) AS mitigated_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'SOURCE_CORRECTED'
        ) AS source_corrected_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'VERIFIED_RESOLVED'
        ) AS verified_resolved_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'CONSUMER_RECOVERED'
        ) AS consumer_recovered_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'FALSE_ALARM_DISMISSED'
        ) AS false_alarm_dismissed_at
    FROM dq_incident.incidents AS c
    JOIN dq_incident.episodes AS p
      ON p.incident_id = c.incident_id
    LEFT JOIN dq_incident.stage_events AS e
      ON e.incident_id = p.incident_id
     AND e.episode_no = p.episode_no
    GROUP BY
        c.incident_id, p.episode_no,
        c.incident_family, c.classification,
        c.severity, p.onset_quality,
        p.occurrence_lower_at, p.occurrence_upper_at
)
SELECT
    incident_id, episode_no, classification, severity,
    occurrence_lower_at, detected_at,
    acknowledged_at, confirmed_at,
    mitigated_at, source_corrected_at,
    verified_resolved_at, consumer_recovered_at,
    false_alarm_dismissed_at
FROM timeline
ORDER BY incident_id, episode_no;
```

`MIN(FILTER)` ở đây dùng được vì **fixture chỉ có tối đa một transition có ý nghĩa của mỗi stage trong mỗi episode**. Hệ thật phải chọn đúng `event_seq` của authoritative state, xử lý correction/reopen/retraction, không giả định MIN luôn là transition hợp lệ.

### 11.2. Phát hiện duration âm hoặc milestone vô lý

Sao chép CTE `timeline` từ mục 11.1 rồi thay SELECT cuối:

```sql
SELECT
    incident_id,
    CASE
      WHEN detected_at IS NULL
        THEN 'DETECTION_NOT_RECORDED'
      WHEN onset_quality = 'EXACT'
       AND detected_at < occurrence_lower_at
        THEN 'DETECTION_BEFORE_ONSET_REVIEW'
      WHEN acknowledged_at IS NOT NULL
       AND acknowledged_at < detected_at
        THEN 'ACK_BEFORE_DETECTION_REVIEW'
      WHEN confirmed_at IS NOT NULL
       AND confirmed_at < detected_at
        THEN 'CONFIRM_BEFORE_DETECTION_REVIEW'
      WHEN verified_resolved_at IS NOT NULL
       AND confirmed_at IS NULL
        THEN 'VERIFIED_WITHOUT_CONFIRM_REVIEW'
      WHEN verified_resolved_at IS NOT NULL
       AND verified_resolved_at < confirmed_at
        THEN 'NEGATIVE_VERIFICATION_DURATION_REVIEW'
      WHEN consumer_recovered_at IS NOT NULL
       AND verified_resolved_at IS NULL
        THEN 'CONSUMER_RECOVERY_WITHOUT_VERIFY_REVIEW'
      ELSE 'TIMELINE_BASIC_CHECK_PASS'
    END AS timeline_health
FROM timeline
ORDER BY incident_id;
```

Query không ép thứ tự giữa **mitigation** và confirmation vì containment có thể bắt đầu trước confirmation theo risk policy. Một alert `FALSE_ALARM` không có `CONFIRMED` là bình thường. Cần thêm policy checks cho mỗi incident class; việc bỏ toàn bộ transitions vắng không thể coi là timeline hợp lệ nếu stage bắt buộc không có.

### 11.3. Kiểm thiếu stage theo classification

```sql
WITH summary AS (
    SELECT
        c.incident_id,
        c.classification,
        BOOL_OR(e.stage = 'DETECTED') AS has_detected,
        BOOL_OR(e.stage = 'ACKNOWLEDGED') AS has_ack,
        BOOL_OR(e.stage = 'CONFIRMED') AS has_confirm,
        BOOL_OR(
            e.stage = 'FALSE_ALARM_DISMISSED'
        ) AS has_false_dismissal
    FROM dq_incident.incidents AS c
    LEFT JOIN dq_incident.stage_events AS e
      ON e.incident_id = c.incident_id
     AND e.episode_no = 1
    GROUP BY c.incident_id, c.classification
)
SELECT
    incident_id,
    classification,
    CASE
      WHEN has_detected IS DISTINCT FROM true
        THEN 'MISSING_DETECTION'
      WHEN classification IN (
           'CONFIRMED_DQ',
           'CONFIRMED_PIPELINE',
           'CONFIRMED_REFERENCE'
      )
       AND has_confirm IS DISTINCT FROM true
        THEN 'MISSING_CONFIRMATION'
      WHEN classification = 'FALSE_ALARM'
       AND has_false_dismissal IS DISTINCT FROM true
        THEN 'MISSING_FALSE_ALARM_PROOF'
      ELSE 'BASIC_STAGES_PRESENT'
    END AS stage_coverage
FROM summary
ORDER BY incident_id;
```

Kết quả fixture: năm incidents đều `BASIC_STAGES_PRESENT`. INC-105 chưa resolved nhưng không phải **missing incident record**; nó là **open/censored**, phải tính pending age và escalation. Production cần kiểm đầy đủ expected stage/event rules cho multi-episode, reopen và evidence proof.

## 12. PostgreSQL: tính TTD, TTC, thời gian khắc phục và khôi phục

### 12.1. Tạo view timeline để các truy vấn có thể chạy độc lập

Để không cần chép CTE từ mục 11 cho mỗi phép tính, tạo một view:

```sql
CREATE OR REPLACE VIEW dq_incident.v_episode_timeline AS
SELECT
    c.incident_id,
    p.episode_no,
    c.tenant_id,
    c.source_system,
    c.incident_family,
    c.classification,
    c.severity,
    c.grouping_policy_version,
    c.detection_policy_version,
    p.onset_quality,
    p.occurrence_lower_at,
    p.occurrence_upper_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'DETECTED'
    ) AS detected_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'ACKNOWLEDGED'
    ) AS acknowledged_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'CONFIRMED'
    ) AS confirmed_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'MITIGATED'
    ) AS mitigated_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'SOURCE_CORRECTED'
    ) AS source_corrected_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'VERIFIED_RESOLVED'
    ) AS verified_resolved_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'CONSUMER_RECOVERED'
    ) AS consumer_recovered_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'FALSE_ALARM_DISMISSED'
    ) AS false_alarm_dismissed_at
FROM dq_incident.incidents AS c
JOIN dq_incident.episodes AS p
  ON p.incident_id = c.incident_id
LEFT JOIN dq_incident.stage_events AS e
  ON e.incident_id = p.incident_id
 AND e.episode_no = p.episode_no
GROUP BY
    c.incident_id, p.episode_no,
    c.tenant_id, c.source_system,
    c.incident_family, c.classification, c.severity,
    c.grouping_policy_version, c.detection_policy_version,
    p.onset_quality, p.occurrence_lower_at,
    p.occurrence_upper_at;
```

View này là **current interpretation** của event ledger theo mô hình minh họa. Với nhiều transitions cùng stage, phải dùng stage version/causal sequence đã chọn bởi state machine, không coi `MIN(occurred_at)` là đủ để xác định final sustained resolution. Một view production nên có `report_as_of`, `decision_version` và `episode_no` được chọn rõ.

### 12.2. Tính từng thành phần trên từng incident

```sql
SELECT
    incident_id,
    classification,
    onset_quality,
    CASE
      WHEN onset_quality = 'EXACT'
       AND detected_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (detected_at - occurrence_lower_at)
        ) / 60, 2)
    END AS time_to_detect_min,
    CASE
      WHEN detected_at IS NOT NULL
       AND acknowledged_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (acknowledged_at - detected_at)
        ) / 60, 2)
    END AS time_to_ack_min,
    CASE
      WHEN detected_at IS NOT NULL
       AND confirmed_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (confirmed_at - detected_at)
        ) / 60, 2)
    END AS time_to_confirm_min,
    CASE
      WHEN confirmed_at IS NOT NULL
       AND mitigated_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (mitigated_at - confirmed_at)
        ) / 60, 2)
    END AS time_to_mitigate_min,
    CASE
      WHEN confirmed_at IS NOT NULL
       AND source_corrected_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (source_corrected_at - confirmed_at)
        ) / 60, 2)
    END AS time_to_source_fix_min,
    CASE
      WHEN confirmed_at IS NOT NULL
       AND verified_resolved_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (verified_resolved_at - confirmed_at)
        ) / 60, 2)
    END AS time_confirmed_to_verified_min,
    CASE
      WHEN onset_quality = 'EXACT'
       AND consumer_recovered_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (
                consumer_recovered_at - occurrence_lower_at
            )
        ) / 60, 2)
    END AS end_to_end_recovery_min
FROM dq_incident.v_episode_timeline
ORDER BY incident_id, episode_no;
```

Kết quả kỳ vọng, tính theo **phút**:

| Incident | TTD | TTA | TTC | TTM | Confirm → source fix | Confirm → verified | Onset → consumer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| INC-101 | 7 | 3 | 9 | 4 | 29 | 49 | 72 |
| INC-102 | 5 | 3 | 6 | 9 | 19 | 29 | 45 |
| INC-103 | 5 | 3 | 8 | 12 | 37 | 42 | 65 |
| INC-104 (false alert) | — | 2 | — | — | — | — | — |
| INC-105 (đang mở) | 12 | 3 | 8 | — | — | — | — |

INC-102 được confirmed lúc 09:41, mitigated 09:50 (9 phút), source fix 10:00 (19 phút), verified 10:10 (29 phút). INC-103 confirmed 09:53, mitigated 10:05 (12 phút), source fix 10:30 (37 phút), verified 10:35 (42 phút). Những con số cần được đối chiếu với timeline, không làm tròn bằng timestamp input có giờ không rõ timezone.

### 12.3. Trung bình trên đúng confirmed population

```sql
SELECT
    COUNT(*) FILTER (
        WHERE classification IN (
            'CONFIRMED_DQ',
            'CONFIRMED_PIPELINE',
            'CONFIRMED_REFERENCE'
        )
    ) AS confirmed_incidents,
    COUNT(*) FILTER (
        WHERE classification IN (
            'CONFIRMED_DQ',
            'CONFIRMED_PIPELINE',
            'CONFIRMED_REFERENCE'
        )
        AND verified_resolved_at IS NOT NULL
    ) AS verified_resolved_incidents,
    COUNT(*) FILTER (
        WHERE classification IN (
            'CONFIRMED_DQ',
            'CONFIRMED_PIPELINE',
            'CONFIRMED_REFERENCE'
        )
        AND verified_resolved_at IS NULL
    ) AS open_confirmed_incidents,
    COUNT(*) FILTER (
        WHERE classification = 'FALSE_ALARM'
    ) AS verified_false_alarms,
    ROUND(
        AVG(EXTRACT(
            EPOCH FROM (detected_at - occurrence_lower_at)
        ) / 60) FILTER (
            WHERE classification IN (
                'CONFIRMED_DQ',
                'CONFIRMED_PIPELINE',
                'CONFIRMED_REFERENCE'
            )
            AND onset_quality = 'EXACT'
        ), 2
    ) AS mean_time_to_detect_min,
    ROUND(
        AVG(EXTRACT(
            EPOCH FROM (confirmed_at - detected_at)
        ) / 60) FILTER (
            WHERE classification IN (
                'CONFIRMED_DQ',
                'CONFIRMED_PIPELINE',
                'CONFIRMED_REFERENCE'
            )
        ), 2
    ) AS mean_time_to_confirm_min,
    ROUND(
        AVG(EXTRACT(
            EPOCH FROM (
                verified_resolved_at - confirmed_at
            )
        ) / 60) FILTER (
            WHERE classification IN (
                'CONFIRMED_DQ',
                'CONFIRMED_PIPELINE',
                'CONFIRMED_REFERENCE'
            )
            AND verified_resolved_at IS NOT NULL
        ), 2
    ) AS mean_confirmed_to_verified_min,
    ROUND(
        AVG(EXTRACT(
            EPOCH FROM (
                consumer_recovered_at - occurrence_lower_at
            )
        ) / 60) FILTER (
            WHERE classification IN (
                'CONFIRMED_DQ',
                'CONFIRMED_PIPELINE',
                'CONFIRMED_REFERENCE'
            )
            AND onset_quality = 'EXACT'
            AND consumer_recovered_at IS NOT NULL
        ), 2
    ) AS mean_end_to_end_recovery_min
FROM dq_incident.v_episode_timeline
WHERE episode_no = 1;
```

Kết quả trên fixture:

```text
confirmed_incidents           = 4
verified_resolved_incidents   = 3
open_confirmed_incidents      = 1
verified_false_alarms         = 1
mean_time_to_detect_min       = (7+5+5+12)/4 = 7.25
mean_time_to_confirm_min      = (9+6+8+8)/4 = 7.75
mean_confirmed_to_verified    = (49+29+42)/3 = 40.00
mean_end_to_end_recovery_min  = (72+45+65)/3 = 60.67
```

**40 phút không phải thời gian phục hồi của cả bốn confirmed incidents.** Nó chỉ là mean trên ba incidents đã verified; INC-105 còn mở và có thể kéo dài hơn. Báo cả `open_count`, `age`, SLO compliance và phương pháp xử lý right-censoring.

### 12.4. Trung vị, p90 và tail latency

```sql
WITH resolved AS (
    SELECT
        incident_id,
        EXTRACT(
            EPOCH FROM (
                verified_resolved_at - confirmed_at
            )
        ) / 60 AS minutes_to_verified
    FROM dq_incident.v_episode_timeline
    WHERE classification IN (
        'CONFIRMED_DQ',
        'CONFIRMED_PIPELINE',
        'CONFIRMED_REFERENCE'
    )
      AND confirmed_at IS NOT NULL
      AND verified_resolved_at IS NOT NULL
)
SELECT
    COUNT(*) AS completed_count,
    ROUND(AVG(minutes_to_verified), 2)
        AS mean_minutes,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY minutes_to_verified
    ) AS median_minutes,
    PERCENTILE_CONT(0.90) WITHIN GROUP (
        ORDER BY minutes_to_verified
    ) AS p90_minutes,
    MAX(minutes_to_verified) AS worst_minutes
FROM resolved;
```

Ba durations 29, 42, 49 cho **median=42**, mean=40, worst=49. Giá trị p90 nội suy từ **chỉ ba mẫu** có độ bất định rất cao; không dùng p90 nhỏ-sample để tuyên bố cải thiện SLO. Nên phân nhóm severity/source/incident family nhưng tránh dashboard vỡ thành cohort 1–2 incidents không đủ sức thống kê.

### 12.5. Tách thời gian false alarm và cả nhóm chưa xác nhận

```sql
SELECT
    incident_id,
    detected_at,
    false_alarm_dismissed_at,
    ROUND(
        EXTRACT(
            EPOCH FROM (
                false_alarm_dismissed_at - detected_at
            )
        ) / 60, 2
    ) AS minutes_to_dismiss
FROM dq_incident.v_episode_timeline
WHERE classification = 'FALSE_ALARM'
  AND false_alarm_dismissed_at IS NOT NULL;
```

INC-104 có 10 phút để bác bỏ cảnh báo. Có 1 false alert trong 5 detected alerts, tức **20% alert false-positive share trên tập đã review đầy đủ trong fixture**; không suy precision/recall ngoài production, vì cần truth-review các vấn đề không phát cảnh báo, các alert còn under review và độ đại diện cohort.

## 13. Vụ việc chưa kết thúc, SLA deadline và sai lệch do chọn mẫu

### 13.1. Right-censoring: biết đã chờ bao lâu, chưa biết tổng thời gian

Tại mốc báo cáo 12:00:

```text
INC-105 onset=11:00, detect=11:12, confirm=11:20
verified_resolved_at = unknown / not happened yet

current_age_from_onset = 60 minutes
time_since_detected = 48 minutes
time_since_confirmed = 40 minutes
```

Không tạo `TTVR=40` như thể incident đã kết thúc. Ta chỉ biết **nếu chưa resolved tới cutoff, thời gian sẽ ít nhất 40 phút** (right-censored). Cần hiển thị **ongoing duration** hoặc survival/censoring-aware metric, không đưa vào mean của completed incidents như kết quả cuối.

### 13.2. SQL tính completed vs censored đúng cutoff

```sql
WITH report AS (
    SELECT
        v.*,
        '2026-12-10 12:00:00+07'::timestamptz
            AS report_cutoff
    FROM dq_incident.v_episode_timeline AS v
    WHERE v.classification IN (
        'CONFIRMED_DQ',
        'CONFIRMED_PIPELINE',
        'CONFIRMED_REFERENCE'
    )
      AND v.confirmed_at <=
          '2026-12-10 12:00:00+07'::timestamptz
)
SELECT
    incident_id,
    confirmed_at,
    verified_resolved_at,
    CASE
      WHEN verified_resolved_at IS NOT NULL
       AND verified_resolved_at <= report_cutoff
        THEN 'OBSERVED_VERIFIED'
      ELSE 'RIGHT_CENSORED_AT_CUTOFF'
    END AS resolution_observation,
    ROUND(
        EXTRACT(
            EPOCH FROM (
                LEAST(
                    COALESCE(verified_resolved_at, report_cutoff),
                    report_cutoff
                ) - confirmed_at
            )
        ) / 60, 2
    ) AS observed_or_lower_bound_minutes
FROM report
ORDER BY incident_id;
```

INC-105 có `RIGHT_CENSORED_AT_CUTOFF=40 phút`. Những durations khác 49,29,42 là observed endpoints. Nếu có incident được reopen sau một verified state, cần episode/policy quyết định endpoint nào authoritative; demo chỉ có một episode và không reopen.

### 13.3. “Mean chỉ trên completed” bị selection bias

Nếu dashboard chỉ tính mean duration của incidents đã đóng, các sự cố **dài nhất thường vẫn đang mở** và bị bỏ khỏi mẫu số, khiến kết quả lạc quan. Ngược lại, tính age của open như thời gian kết thúc sẽ **đánh giá thấp** true duration. Cách báo hợp lý:

- Completed-only mean/median, **gắn nhãn rõ**.
- Open count và age distribution, worst currently open.
- Cohort-based `% resolved within SLO by deadline` chỉ trên cases **đã đủ thời gian quan sát**.
- Nếu phân tích chuyên sâu: survival curves/Kaplan–Meier hoặc hazard models **với giả định censoring phù hợp**, segmentation và confidence intervals; không dùng chúng như phép màu khi incident detection bị thiếu nghiêm trọng.
- Theo dõi **unknown onset** và **undetected incidents** nếu có nguồn truth độc lập.

### 13.4. Ví dụ SLO: xác minh khắc phục trong 45 phút tính từ confirmed

Với `SLO=45 phút` và cutoff 12:00:

| Incident | Confirmed | Deadline | Verified | Kết quả tại 12:00 |
| --- | --- | --- | --- | --- |
| INC-101 | 09:16 | 10:01 | 10:05 | Breached (trễ 4 phút). |
| INC-102 | 09:41 | 10:26 | 10:10 | Met. |
| INC-103 | 09:53 | 10:38 | 10:35 | Met. |
| INC-105 | 11:20 | 12:05 | Chưa có | Pending, **chưa tới hạn** tại cutoff. |

Chỉ ba incidents đã **đến hạn** tại 12:00; hai met và một breach → **SLO compliance matured cohort = 2/3 ≈ 66,67%**. Không gán INC-105 là “met” chỉ vì còn trong hạn, và không gán “breached” trước 12:05.

### 13.5. SQL tính SLO trên matured cohort

```sql
WITH scope AS (
    SELECT
        incident_id,
        confirmed_at,
        verified_resolved_at,
        confirmed_at + INTERVAL '45 minutes'
            AS resolution_deadline,
        '2026-12-10 12:00:00+07'::timestamptz
            AS report_cutoff
    FROM dq_incident.v_episode_timeline
    WHERE classification IN (
        'CONFIRMED_DQ',
        'CONFIRMED_PIPELINE',
        'CONFIRMED_REFERENCE'
    )
      AND confirmed_at <=
          '2026-12-10 12:00:00+07'::timestamptz
)
SELECT
    COUNT(*) AS confirmed_as_of_cutoff,
    COUNT(*) FILTER (
        WHERE resolution_deadline <= report_cutoff
    ) AS matured_by_cutoff,
    COUNT(*) FILTER (
        WHERE resolution_deadline <= report_cutoff
          AND verified_resolved_at <= resolution_deadline
    ) AS met_slo,
    COUNT(*) FILTER (
        WHERE resolution_deadline <= report_cutoff
          AND (
              verified_resolved_at IS NULL
              OR verified_resolved_at > resolution_deadline
          )
    ) AS breached_slo,
    COUNT(*) FILTER (
        WHERE resolution_deadline > report_cutoff
          AND verified_resolved_at IS NULL
    ) AS pending_not_due,
    ROUND(
        COUNT(*) FILTER (
            WHERE resolution_deadline <= report_cutoff
              AND verified_resolved_at <= resolution_deadline
        )::numeric
        / NULLIF(
            COUNT(*) FILTER (
                WHERE resolution_deadline <= report_cutoff
            ), 0
        ), 4
    ) AS slo_compliance
FROM scope;
```

Kỳ vọng: `confirmed=4, matured=3, met=2, breached=1, pending_not_due=1, compliance≈0.6667`. Với case đã hoàn tất trước hạn nhưng deadline vẫn chưa tới, cần thêm metric **completed_early** và chính sách cohort để tránh bỏ achievement đó khỏi operational reporting; phương pháp ở đây cố ý chấm **cohort đã đến hạn** để không cho các vụ trẻ chưa đủ thời gian quan sát làm tỷ lệ đẹp giả.

### 13.6. Mẫu số không chỉ là incidents có alert

MTTD tính từ những incidents **đã phát hiện** sẽ bỏ sót vụ việc hoàn toàn **không có alert**. Nếu truth review hoặc independent source control phát hiện 10 incidents thật mà monitor chỉ phát 8 alerts, thì mean TTD chỉ trên 8 detections **không phản ánh** hiệu quả phát hiện toàn bộ.

Một báo cáo cân bằng:

```text
true_incidents_from_independent_review = 10
detected_by_monitor = 8
missed_or_found_by_other_channel = 2
detector_recall_on_reviewed_scope = 8/10 = 80%
mean_TTD_on_8_detected = ... (state its scope)
unknown_onset_count = ...
```

Không tự suy detector recall từ `COUNT(alerts)`: truth set phải có evidence và sampling method. Hai incidents không phát hiện có detection latency **không quan sát được**, không gán 0 hoặc thời gian nhỏ tùy ý.

### 13.7. SLO theo giờ làm việc khác SLO theo giờ thực

Một vấn đề được confirmed thứ Sáu 17:50 và resolved thứ Hai 09:10 có thể là:

- `wall_clock_duration` nhiều ngày.
- `business_minutes` chỉ 20 phút nếu giờ làm việc là 09:00–18:00, không tính ngày nghỉ.

Không dùng `EXTRACT(EPOCH)` để tính **business-time SLO** nếu contract yêu cầu bỏ weekend/holiday. Cần versioned calendar/working intervals và tính phần giao của `[confirmed,resolved)` với các khoảng làm việc. Đối với sự cố nghiêm trọng 24/7, giờ thực thường mới đúng; policy cần rõ theo severity/service.

### 13.8. Incident không có đủ mốc để tính có nghĩa gì?

| Thiếu mốc | Cách diễn giải |
| --- | --- |
| Không biết onset | Không tính exact TTD, giữ unknown/bounded onset. |
| Chưa có detection nhưng truth biết incident | Undetected incident, cần detection-coverage metric. |
| Chưa ACK | Open unacknowledged, theo dõi age và ACK SLA. |
| Chưa confirmed | Under review; không đưa vào confirmed→verified SLO. |
| Đã confirmed, chưa verified | Right-censored/open pending, không ghi duration 0. |
| Đã verified, consumer chưa recovered | Data-layer resolved nhưng end-to-end recovery chưa đạt. |
| Evidence mất hoặc stale | Metric/decision không đủ tin, cần reverify. |

## 14. Metric contract, segmentation và khả năng so sánh theo thời gian

### 14.1. Một definition có thể kiểm toán

```yaml
metric_id: "dq.mean_confirmed_to_verified_minutes"
definition_version: "v1"
unit: "minute"
start_stage: "CONFIRMED"
end_stage: "VERIFIED_RESOLVED"
population:
  classification:
    - "CONFIRMED_DQ"
    - "CONFIRMED_PIPELINE"
    - "CONFIRMED_REFERENCE"
  episode_policy: "one_authoritative_episode"
  severity_filter: "all"
aggregation: "mean_of_completed_episodes"
include_open_in_mean: false
report_open_and_censored_separately: true
onset_required: false
time_basis: "wall_clock_utc_instant"
as_of_cutoff: "2026-12-10T12:00:00+07:00"
grouping_policy_version: "g-v1"
evidence_ref: "restricted-metric-proof-RUN1"
```

Nhãn `mean_of_completed_episodes` nhắc rõ đây là **completed-only mean**, không phải true mean của toàn bộ cohort đang mở. Với SLO matured cohort, cần một metric ID/definition riêng.

### 14.2. Phân nhóm có ý nghĩa vận hành

Nên so và drill down theo:

- `incident_family` (completeness, schema, reference, accuracy, uniqueness, timeliness).
- `severity` và data product/business impact.
- `source_system`, tenant tier/region (cân nhắc PII/cardinality).
- `detection_channel` (source manifest vs rule vs consumer vs user report).
- `time basis` (wall clock vs business calendar).
- `grouping_policy_version`, rule/alert policy version.
- `responsible_team` cho source/validator/consumer stages.
- `source snapshot readiness`, reopens, validation attempts.

Nếu `MTTD` toàn hệ giảm vì period mới chủ yếu gặp lỗi dễ phát hiện trong một source, trong khi nguồn khó hơn không được monitor, không kết luận cải thiện detector. Segmentation và detection coverage theo cohort giúp nhìn mix shift.

### 14.3. Chỉ số latency khác chỉ số quality hoặc capacity

Một team có MTTD thấp nhưng **false alarms 60%** sẽ chịu chi phí triage cao; một team TTVR ngắn nhưng **reopen rate 30%** có thể sửa hời hợt; một team phục hồi nhanh nhưng **SLA data timeliness** đã bị vi phạm suốt giờ đầu. Vì vậy báo theo cặp:

| Time metric | Quality/capacity guardrail |
| --- | --- |
| TTD | Detector precision/recall, expected window coverage. |
| TTA | True human ACK, alert volume/correlation, shift capacity. |
| TTC | Evidence correctness, false-confirmation rate, U pending. |
| TTM | Exposure reduction, số consumers được chặn, residual risk. |
| TTVR | Revalidation coverage, reopen rate, source correctness. |
| End-to-end recovery | Applied consumer versions, reconciliation lag, historic SLA breaches. |

### 14.4. Không làm đẹp xu hướng bằng cách đổi định nghĩa

Nếu tháng 1 dùng `MTTR=detected→ticket closed`, tháng 2 dùng `MTTR=confirmed→source corrected`, so 60→30 phút là **sai**. Một metric snapshot phải giữ:

```text
metric_id
definition_version
start_event / end_event
eligible incident cohorts
grouping_policy_version
source_manifest or truth scope
sample_size, completed/open/unknown/censored counts
calculated_at, as_of_cutoff, metric_revision
evidence_ref
```

Muốn so thật sự, cần **restate** cả hai periods theo cùng definition hoặc trình bày chúng là hai series khác nhau. Không chỉnh lịch sử sự cố bằng tay cho số đẹp.

### 14.5. Bằng chứng ảnh hưởng và timeseries audit

Một incident có `confirmed_affected=200` nhưng hậu kiểm thấy 250 records sai; giữ **impact revision** và source evidence mới. Nếu lấy impact-weighted mean time to repair:

\[
\frac{\sum_i \mathrm{affected}_i \cdot TTVR_i}
{\sum_i \mathrm{affected}_i}
\]

chỉ có ý nghĩa khi `affected_i` là cùng đơn vị, tập records không giao nhau hoặc policy phân bổ trọng số minh bạch. Không dùng nó thay mean theo incidents mà không đổi tên; vụ việc nhiều records được trọng số lớn làm ý nghĩa khác. Nếu một record hiện trong nhiều data products, cần dedup impacted business key trước khi tính.

## 15. Java 17: tính timeline và KPI theo cutoff bằng mô hình độc lập

Đoạn code dùng **Java 17 chuẩn**, không phụ thuộc thư viện bên ngoài. Nó nhận incidents và stage events của **một authoritative episode** mỗi incident (để giữ ví dụ ngắn), chống đếm trùng stage và tính report ở mốc cutoff cố định. Production cần event ledger/DB adapter, verified evidence, source manifest, multi-episode versioning, distributed clock checks và metric writer theo version; **code này không tự chứng minh evidence đáng tin**.

### 15.1. Mô hình ngày giờ dùng `Instant`

Với timestamp thực tế, nên dùng `Instant`, `Duration` thay vì chuỗi hoặc kiểu ngày giờ không có timezone. Giờ địa phương `09:07+07` tương ứng `02:07Z`. Không dùng `LocalDateTime` trần để tính mốc giữa hệ thống có múi giờ khác nhau.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class IncidentTimingCollector {

    enum Classification {
        CONFIRMED_DQ, CONFIRMED_PIPELINE,
        CONFIRMED_REFERENCE, FALSE_ALARM, UNDER_REVIEW
    }

    enum Stage {
        DETECTED, ACKNOWLEDGED, CONFIRMED, MITIGATED,
        SOURCE_CORRECTED, VERIFIED_RESOLVED,
        CONSUMER_RECOVERED, FALSE_ALARM_DISMISSED
    }

    record Incident(
        String id,
        Classification classification,
        Instant onset,
        boolean onsetExact
    ) {}

    record Transition(
        String incidentId,
        String transitionId,
        Stage stage,
        Instant occurredAt
    ) {}

    record Step(Stage stage, long minutesAfterDetection) {}

    record Report(
        long detectedAlerts,
        long confirmedIncidents,
        long falseAlarms,
        long verifiedResolved,
        long openConfirmed,
        long maturedSloCases,
        long metSloCases,
        long breachedSloCases,
        long pendingNotDue,
        Double meanTimeToDetectMinutes,
        Double meanTimeToConfirmMinutes,
        Double meanConfirmedToVerifiedMinutes,
        Double meanOnsetToConsumerRecoveryMinutes
    ) {}

    private static final class Average {
        private long count;
        private double sum;

        void add(double sample) {
            if (Double.isNaN(sample)
                    || Double.isInfinite(sample)
                    || sample < 0) {
                throw new IllegalArgumentException(
                    "Invalid duration sample"
                );
            }
            sum += sample;
            count++;
        }

        Double valueOrNull() {
            return count == 0 ? null : sum / count;
        }
    }

    private static boolean isConfirmed(
        Classification classification
    ) {
        return classification == Classification.CONFIRMED_DQ
            || classification == Classification.CONFIRMED_PIPELINE
            || classification == Classification.CONFIRMED_REFERENCE;
    }

    private static Instant required(
        Map<Stage, Instant> timeline,
        Stage stage,
        String incidentId
    ) {
        Instant value = timeline.get(stage);
        if (value == null) {
            throw new IllegalStateException(
                "Missing " + stage + " for " + incidentId
            );
        }
        return value;
    }

    private static double minutesBetween(
        Instant from,
        Instant to
    ) {
        long milliseconds = Duration.between(
            from, to
        ).toMillis();
        if (milliseconds < 0) {
            throw new IllegalStateException(
                "Negative duration: investigate clock/evidence"
            );
        }
        return milliseconds / 60_000.0;
    }

    public static Report summarize(
        List<Incident> cases,
        List<Transition> events,
        Instant reportCutoff,
        Duration verifiedResolutionSlo
    ) {
        if (reportCutoff == null
                || verifiedResolutionSlo == null
                || verifiedResolutionSlo.isNegative()
                || verifiedResolutionSlo.isZero()) {
            throw new IllegalArgumentException(
                "Invalid cutoff or SLO"
            );
        }

        Map<String, Incident> byId = new HashMap<>();
        for (Incident incident : cases) {
            if (incident == null || incident.id() == null
                    || incident.classification() == null
                    || byId.putIfAbsent(
                        incident.id(), incident
                    ) != null) {
                throw new IllegalArgumentException(
                    "Invalid or duplicate incident"
                );
            }
        }

        Map<String, EnumMap<Stage, Instant>> timelines =
            new HashMap<>();
        Set<String> transitionIds = new HashSet<>();
        for (Transition event : events) {
            if (event == null
                    || !byId.containsKey(event.incidentId())
                    || event.transitionId() == null
                    || event.occurredAt() == null
                    || event.stage() == null
                    || !transitionIds.add(event.transitionId())) {
                throw new IllegalArgumentException(
                    "Invalid/duplicate transition"
                );
            }
            // Report is an AS-OF view. Future events are
            // excluded, not pulled back into earlier cutoffs.
            if (event.occurredAt().isAfter(reportCutoff)) {
                continue;
            }
            EnumMap<Stage, Instant> t =
                timelines.computeIfAbsent(
                    event.incidentId(),
                    ignored -> new EnumMap<>(Stage.class)
                );
            if (t.putIfAbsent(
                    event.stage(), event.occurredAt()
                ) != null) {
                throw new IllegalArgumentException(
                    "Multiple same-stage transitions: "
                    + event.incidentId()
                );
            }
        }

        Average ttd = new Average();
        Average ttc = new Average();
        Average verified = new Average();
        Average recovered = new Average();
        long confirmed = 0, falseAlarms = 0;
        long resolved = 0, open = 0, detected = 0;
        long matured = 0, met = 0, breached = 0;
        long pendingNotDue = 0;

        for (Incident incident : cases) {
            Map<Stage, Instant> t = timelines.get(
                incident.id()
            );
            if (t == null) {
                // In production, a case may have no signal yet:
                // account it in an expected-incident inventory.
                throw new IllegalStateException(
                    "Incident has no transition: "
                    + incident.id()
                );
            }
            Instant detectedAt = required(
                t, Stage.DETECTED, incident.id()
            );
            detected++;

            if (incident.classification()
                    == Classification.FALSE_ALARM) {
                Instant dismissed = required(
                    t, Stage.FALSE_ALARM_DISMISSED,
                    incident.id()
                );
                minutesBetween(detectedAt, dismissed);
                falseAlarms++;
                continue;
            }

            if (!isConfirmed(incident.classification())) {
                // UNDER_REVIEW: not in confirmed incident
                // resolution metrics. Account separately
                // in real monitoring.
                continue;
            }

            confirmed++;
            Instant confirmedAt = required(
                t, Stage.CONFIRMED, incident.id()
            );
            ttc.add(minutesBetween(
                detectedAt, confirmedAt
            ));

            if (incident.onsetExact()) {
                if (incident.onset() == null) {
                    throw new IllegalStateException(
                        "Exact onset is missing"
                    );
                }
                ttd.add(minutesBetween(
                    incident.onset(), detectedAt
                ));
            }

            Instant verifiedAt = t.get(
                Stage.VERIFIED_RESOLVED
            );
            Instant deadline = confirmedAt.plus(
                verifiedResolutionSlo
            );

            if (verifiedAt != null) {
                minutesBetween(
                    confirmedAt, verifiedAt
                );
                verified.add(minutesBetween(
                    confirmedAt, verifiedAt
                ));
                resolved++;

                Instant recoveryAt = t.get(
                    Stage.CONSUMER_RECOVERED
                );
                if (recoveryAt != null) {
                    minutesBetween(verifiedAt, recoveryAt);
                    if (incident.onsetExact()) {
                        recovered.add(minutesBetween(
                            incident.onset(), recoveryAt
                        ));
                    }
                }
            } else {
                open++;
            }

            if (!deadline.isAfter(reportCutoff)) {
                matured++;
                if (verifiedAt != null
                        && !verifiedAt.isAfter(deadline)) {
                    met++;
                } else {
                    breached++;
                }
            } else if (verifiedAt == null) {
                pendingNotDue++;
            }
        }

        return new Report(
            detected,
            confirmed,
            falseAlarms,
            resolved,
            open,
            matured,
            met,
            breached,
            pendingNotDue,
            ttd.valueOrNull(),
            ttc.valueOrNull(),
            verified.valueOrNull(),
            recovered.valueOrNull()
        );
    }

    private static void addSequence(
        List<Transition> dst,
        String incidentId,
        Instant detectedAt,
        Step... steps
    ) {
        int sequence = 0;
        for (Step step : steps) {
            sequence++;
            dst.add(new Transition(
                incidentId,
                incidentId + "-T-" + sequence,
                step.stage(),
                detectedAt.plus(
                    Duration.ofMinutes(
                        step.minutesAfterDetection()
                    )
                )
            ));
        }
    }

    private static Step s(Stage stage, long minuteOffset) {
        return new Step(stage, minuteOffset);
    }

    public static void main(String[] args) {
        List<Incident> incidents = List.of(
            new Incident(
                "INC-101", Classification.CONFIRMED_DQ,
                Instant.parse("2026-12-10T02:00:00Z"), true
            ),
            new Incident(
                "INC-102", Classification.CONFIRMED_DQ,
                Instant.parse("2026-12-10T02:30:00Z"), true
            ),
            new Incident(
                "INC-103", Classification.CONFIRMED_REFERENCE,
                Instant.parse("2026-12-10T02:40:00Z"), true
            ),
            new Incident(
                "INC-104", Classification.FALSE_ALARM,
                null, false
            ),
            new Incident(
                "INC-105", Classification.CONFIRMED_DQ,
                Instant.parse("2026-12-10T04:00:00Z"), true
            )
        );

        List<Transition> events = new ArrayList<>();
        addSequence(
            events, "INC-101",
            Instant.parse("2026-12-10T02:07:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 3),
            s(Stage.CONFIRMED, 9),
            s(Stage.MITIGATED, 13),
            s(Stage.SOURCE_CORRECTED, 38),
            s(Stage.VERIFIED_RESOLVED, 58),
            s(Stage.CONSUMER_RECOVERED, 65)
        );
        addSequence(
            events, "INC-102",
            Instant.parse("2026-12-10T02:35:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 3),
            s(Stage.CONFIRMED, 6),
            s(Stage.MITIGATED, 15),
            s(Stage.SOURCE_CORRECTED, 25),
            s(Stage.VERIFIED_RESOLVED, 35),
            s(Stage.CONSUMER_RECOVERED, 40)
        );
        addSequence(
            events, "INC-103",
            Instant.parse("2026-12-10T02:45:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 3),
            s(Stage.CONFIRMED, 8),
            s(Stage.MITIGATED, 20),
            s(Stage.SOURCE_CORRECTED, 45),
            s(Stage.VERIFIED_RESOLVED, 50),
            s(Stage.CONSUMER_RECOVERED, 60)
        );
        addSequence(
            events, "INC-104",
            Instant.parse("2026-12-10T04:00:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 2),
            s(Stage.FALSE_ALARM_DISMISSED, 10)
        );
        addSequence(
            events, "INC-105",
            Instant.parse("2026-12-10T04:12:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 3),
            s(Stage.CONFIRMED, 8)
        );

        Report report = summarize(
            incidents,
            events,
            Instant.parse("2026-12-10T05:00:00Z"),
            Duration.ofMinutes(45)
        );

        if (report.detectedAlerts() != 5
                || report.confirmedIncidents() != 4
                || report.falseAlarms() != 1
                || report.verifiedResolved() != 3
                || report.openConfirmed() != 1
                || report.maturedSloCases() != 3
                || report.metSloCases() != 2
                || report.breachedSloCases() != 1
                || report.pendingNotDue() != 1
                || Math.abs(
                    report.meanTimeToDetectMinutes() - 7.25
                ) > 0.001
                || Math.abs(
                    report.meanTimeToConfirmMinutes() - 7.75
                ) > 0.001
                || Math.abs(
                    report.meanConfirmedToVerifiedMinutes() - 40.0
                ) > 0.001
                || Math.abs(
                    report.meanOnsetToConsumerRecoveryMinutes()
                        - (182.0 / 3.0)
                ) > 0.001) {
            throw new AssertionError(
                "Timing report differs from fixture: " + report
            );
        }

        System.out.println(report);
    }
}
```

### 15.2. Giải thích kết quả

```text
detected=5, confirmed=4, falseAlarms=1
verifiedResolved=3, openConfirmed=1
maturedSloCases=3, metSloCases=2
breachedSloCases=1, pendingNotDue=1
meanTimeToDetectMinutes=7.25
meanTimeToConfirmMinutes=7.75
meanConfirmedToVerifiedMinutes=40.0
meanOnsetToConsumerRecoveryMinutes≈60.6667
```

Đoạn kiểm dùng `Math.abs(...-expected)` chỉ để tránh khác biệt cách trình bày số trong assertions, không phải tolerance tùy ý cho DQ amount. Mọi duration có **đơn vị phút**, nhưng các `Instant` có độ phân giải mili giây trở lên; trong sản xuất cần policy rounding và clock provenance.

### 15.3. Những điều code cố ý kiểm

| Điều kiện | Hành vi |
| --- | --- |
| Duplicate incident ID | Throw, không nhân incident count. |
| Duplicate transition ID | Throw, tránh retry đếm cùng transition nhiều lần. |
| Hai mốc cùng stage trong một episode | Throw; stateful production phải chọn authoritative transition. |
| Negative duration | Throw; không ép về 0 hoặc lấy giá trị tuyệt đối. |
| Onset không chắc chắn | Không đưa vào exact MTTD; cần report unknown/bounded riêng. |
| False alarm | Dismiss riêng, không đưa vào confirmed resolution mean. |
| INC-105 chưa verified | Open, không biến thành resolved trong mean. |
| Deadline chưa tới | Pending, không tự coi SLO met/breached. |
| Timeline có transition sau report cutoff | Không kéo kết quả tương lai vào snapshot quá khứ. |

### 15.4. Những điều **không** được suy từ code minh họa

Không thể gọi ứng dụng này là production-ready chỉ vì nó biên dịch. Nó chưa có:

- **Kiểm evidence độc lập** và source manifest/detection policy.
- Multi-episode reopen, classification correction, stage reversals và authoritative `event_seq`.
- Quản lý source clock skew và bounded onset intervals.
- Report unknown-onset count, under-review cases, unresolved age distribution và confidence intervals.
- Business calendar, severity-specific SLA và holidays.
- Cơ chế ghi metrics/decision revisions, DB transaction, idempotent outbox và consumer ACKs.
- Quản lý API credentials/ACL/PII/retention.

Với ứng dụng thật, viết property-based/stateful tests cho crash sau COMMIT nhưng trước ACK, update out-of-order và retention. **Code trong bài không được chạy bằng công cụ shell**; đây là ví dụ thiết kế để người học đưa vào môi trường Java 17 và tự kiểm thử.

### 15.5. Làm thế nào để lưu report Java vào hệ metrics?

Không xuất mỗi `meanConfirmedToVerified=40.0`. Một metric payload nên có:

```json
{
  "metric_id": "dq.mean_confirmed_to_verified_minutes",
  "definition_version": "v1",
  "grouping_policy_version": "g-v1",
  "as_of_cutoff": "2026-12-10T12:00:00+07:00",
  "unit": "minute",
  "numerator_minutes": 120.0,
  "denominator_completed_incidents": 3,
  "value": 40.0,
  "confirmed_incidents": 4,
  "open_confirmed_incidents": 1,
  "unknown_onset_count": 0,
  "collection_state": "COMPLETE_AS_OF_CUTOFF",
  "metric_revision": 1,
  "evidence_ref": "restricted-metric-RUN1"
}
```

`COMPLETE_AS_OF_CUTOFF` nghĩa **bộ gom đã accounting đúng các incidents thuộc scope/cutoff**, không có nghĩa tất cả incidents resolved. Với production, `evidence_ref` phải trỏ tới source/stage ledger/query/manifest đã được kiểm tra; trong bài là dữ liệu minh họa.

## 16. Thu thập thời gian thực: metrics, logs, traces và bằng chứng

### 16.1. Ba tầng quan sát khác nhau

| Tầng | Cần lưu gì | Mục đích |
| --- | --- | --- |
| **Incident/decision ledger** | Incident/episode/transition IDs, stage, occurred_at/recorded_at, evidence, version, owner. | Source of truth để tái tính thời gian. |
| **Aggregate metric snapshots** | Tử/mẫu, mean/quantiles, open/censored/unknown counts, definition, cutoff. | Dashboard và so trend có thể audit. |
| **Logs/traces** | Detector job, rule attempt, on-call ACK, source replay, validator/consumer spans. | Điều tra latency từng công đoạn. |

Không lấy `COUNT(stage logs)` từ hệ log có sampling làm số incidents thật. Log `"source fixed"` do producer gửi không đủ chứng minh `VERIFIED_RESOLVED`; phải có revalidation/lineage evidence và đúng affected scope.

### 16.2. Structured event log có timestamps tách biệt

```json
{
  "schema_version": "dq-incident-event-v1",
  "service": "DATA_QUALITY",
  "event_name": "INCIDENT_STAGE_RECORDED",
  "incident_id": "INC-101",
  "episode_no": 1,
  "transition_id": "INC-101-T-6",
  "stage": "VERIFIED_RESOLVED",
  "occurred_at": "2026-12-10T10:05:00+07:00",
  "recorded_at": "2026-12-10T10:05:10+07:00",
  "actor_type": "TRUSTED_WORKFLOW",
  "source_system": "SALES_A",
  "tenant_bucket": "tier-1",
  "rule_set_version": "dq-rules-v4",
  "input_snapshot_id": "orders-S12-repaired",
  "source_manifest_id": "manifest-S12",
  "evidence_ref": "restricted-INC101-revalidation",
  "trace_id": "trace-INC101-revalidation",
  "reason_code": "SOURCE_SCOPE_REVALIDATED"
}
```

Một timestamp có `occurred_at` trước `recorded_at` thường hợp lý; không kết luận pipeline “ngược thời gian”. Nếu `recorded_at−occurred_at` tăng bất thường, đó là **lag trong pipeline incident/evidence**, có thể làm dashboard chậm phát hiện. Dùng cả hai timestamp để phân biệt **lúc sự kiện xảy ra** và **lúc hệ giám sát biết**.

### 16.3. Đo độ trễ của từng span

```mermaid
flowchart LR
    A["Source impact starts"] --> B["Next scheduled check"]
    B --> C["Detector creates signal"]
    C --> D["Alert delivered"]
    D --> E["Human ACK"]
    E --> F["Manifest/truth/reference ready"]
    F --> G["Impact confirmed"]
    G --> H["Contain/quarantine"]
    H --> I["Producer correction"]
    I --> J["Revalidation"]
    J --> K["Publish revision"]
    K --> L["Consumer reconciliation"]
    L --> M["Verified end-to-end recovery"]
```

Nếu `TTC` tăng, tìm span nào tăng: on-call queue, reference readiness, source proof hay computation. Nếu `TTVR` tăng, tìm source correction, reprocessing backlog hay validator MISSING_RESULT. Một chỉ số tổng quá mức không chỉ ra cần tối ưu thành phần nào.

### 16.4. Các series nên phát ra hệ metrics

Ví dụ tên khái niệm:

```text
dq_incident_detected_total
dq_incident_acknowledged_total
dq_incident_confirmed_total
dq_incident_false_alarm_total
dq_incident_verified_resolved_total
dq_incident_reopened_total

dq_incident_open_confirmed
dq_incident_oldest_open_age_seconds
dq_incident_unknown_onset_count
dq_incident_pending_confirmation_count
dq_incident_slo_due_count
dq_incident_slo_breached_count

dq_incident_time_to_detect_seconds_bucket
dq_incident_time_to_confirm_seconds_bucket
dq_incident_confirmed_to_verified_seconds_bucket
dq_incident_onset_to_consumer_seconds_bucket

dq_incident_stage_event_ingestion_lag_seconds
dq_incident_last_successful_aggregation_timestamp_seconds
```

**Counters** cho các incident events/lifecycle transitions với idempotency; **gauges** cho số vụ đang mở/tuổi lâu nhất; **histograms** cho duration distributions có count. Một incident chưa resolved **không** được ghi duration=0 vào histogram of completed durations. Các metric names chỉ minh họa ý nghĩa, không khẳng định là những conventions bắt buộc của mọi backend.

### 16.5. Labels có cardinality phù hợp

Nên dùng các labels có tập giá trị hữu hạn, được quản trị:

```text
environment
source_group
incident_family
severity
stage
classification
policy_version_group
team
```

Không dùng `incident_id, event_id, customer_id, payload_hash, evidence_ref, full_trace_id` thành metric labels; số series và chi phí có thể tăng gần như theo số vụ việc, đồng thời gây rò rỉ PII. Chi tiết cá thể thuộc incident ledger/log/tracing có phân quyền.

### 16.6. Không cộng counter lần nữa khi retry

Một worker ghi `VERIFIED_RESOLVED` vào DB, bị timeout trước ACK rồi retry. Nếu mỗi retry thực hiện `counter.inc()`, dashboard có **2 resolved events** dù ledger chỉ có một authoritative transition. Mô hình an toàn:

1. Stage event có `transition_id` duy nhất.
2. Ghi stage event và outbox trong cùng transaction.
3. Dispatcher/metric consumer dùng inbox idempotency key.
4. Aggregator có thể tái tính từ authoritative event ledger/source data.
5. Khi gặp out-of-order event hoặc reopen, tạo metric revision và update current gauge, không giả định counters cũ đã phản ánh “trạng thái cuối”.

Không hứa exactly-once delivery qua network; mục tiêu là **exactly-once effect** theo key/transaction protocol đã được thử nghiệm.

### 16.7. Metric missing/stale và giám sát chính monitor

Nếu incident aggregator dừng 6 giờ, dashboard chỉ còn điểm `open_incidents=0` cũ, người vận hành có thể hiểu nhầm hệ ổn. Theo dõi:

```text
expected_incident_metric_windows
last_stage_event_observed_at
last_successful_metric_aggregation_at
metric_ingestion_lag
source_manifest_heartbeat
notification_delivery_success
unmatched_alert_to_incident_count
evidence_verification_backlog
```

Heartbeat nên có nguồn kiểm độc lập từ scheduler/expected window inventory, không chỉ một metric do **chính worker có thể chết** phát. Một series absent không đồng nghĩa với 0.

### 16.8. Privacy và retention của incident evidence

Mốc thời gian có thể liên quan giao dịch tài chính, khách hàng hoặc nhân sự trực ca. Cần:

- Lưu `incident_id`/reason/owner team, nhưng hạn chế individual personal identifiers khi không cần.
- Evidence ở restricted store, có ACL, retention, integrity hash và audit access.
- Không đưa raw payload/tax ID vào alert message công khai hoặc time-series labels.
- Phân tầng retention: debugging traces ngắn, aggregated metrics dài hơn, decision/evidence theo audit/business policy.
- Nếu raw expired theo chính sách, giữ metadata đủ để mô tả **giới hạn tái xác minh**, không bịa lại evidence.

## 17. SLO, cảnh báo và điều hành trách nhiệm theo từng công đoạn

### 17.1. Một bộ SLO minh họa theo severity

Các ngưỡng **chỉ là ví dụ thực hành**, phải được data owner/on-call/security/legal phê duyệt theo rủi ro:

| Nhóm | SLI/SLO | Đơn vị và mốc |
| --- | --- | --- |
| SEV1 | 95% actionable alerts được ACK trong 5 phút. | Detected → human ACK. |
| SEV1 | 90% confirmed incidents có mitigation trong 15 phút. | Confirmed → mitigation. |
| SEV2 | 95% confirmed incidents được verified trong 45 phút. | Confirmed → verified, matured cohort. |
| SEV2 | 95% consumer recovery trong 90 phút. | Onset → all required consumers applied. |
| Tất cả | 100% incidents có source/evidence lineage và no missing transitions theo policy. | Measurement integrity, không phải data pass rate. |
| Tất cả | False-alarm triage hoàn tất trong thời gian đã duyệt. | Detected → dismissed, verified false alarms. |

Một SLO **95% verified trong 45 phút** phải nói rõ SLO window, severity mix, holidays, onset policy, reopens, denominator matured và waiver. Không biến nó thành lời hứa cho mọi nguồn hoặc mọi múi giờ.

### 17.2. Alert từ pending age, không chỉ average lịch sử

Nếu `INC-105` còn open và confirmed lúc 11:20:

```text
at 12:00  -> pending age 40m, resolution deadline 12:05
at 12:04  -> 44m, proactively escalate before due if policy
at 12:06  -> 46m, confirmed-to-verified SLA breached
```

Một monitor chỉ chạy `AVG(TTVR)` trên những incidents đã đóng sẽ không phát hiện INC-105 vượt hạn đúng thời điểm. Cần `open_age`, `deadline_remaining`, `deadline_breached` và SLO state theo mỗi open incident (lưu chi tiết trong DB; time series chỉ aggregate).

### 17.3. Báo động hai cửa sổ và điều kiện mẫu số

Với nhóm có nhiều incidents, có thể kết hợp:

- **Fast window:** bất thường lớn hoặc quá hạn SLO ngay.
- **Long window:** xu hướng TTD/TTC/SLO breach nhiều giờ/ngày.
- **Minimum eligible counts** để tránh phần trăm từ một incident gây nhiễu.
- **Absolute high-impact thresholds** cho SEV1 dù số mẫu nhỏ.
- **Expected source/monitoring coverage** để phát hiện source không hiện trong incident sample.

Không dùng một quy tắc “p90 TTD > 30m” khi chỉ có hai confirmed incidents rồi đánh giá mọi nguồn. Báo sample size, count open/unknown và confidence/quality của onset evidence.

### 17.4. Route đúng nhóm theo thành phần bị chậm

| Chậm ở đâu | Signal | Owner chính |
| --- | --- | --- |
| Source manifest/seal | Expected window quá hạn, thiếu keyspace. | Producer/ingestion. |
| Detector schedule | Source ready nhưng next scan chậm. | DQ observability team. |
| Alert delivery/ACK | Detected nhưng human ACK chậm. | On-call/notification system. |
| Confirmation | Reference/truth source chưa chốt. | Data steward/reference owner. |
| Mitigation | Gate/quarantine/rollback chưa áp. | Data platform/on-call. |
| Source correction | Producer/transform fix chưa được phát. | Source service owner. |
| Revalidation | Worker/rule missing/timeout/backfill chậm. | DQ evaluator/platform. |
| Consumer recovery | Outbox/inbox/stale applied version. | Downstream data product owner. |
| RCA/reopen prevention | Cùng bug tái diễn. | Code owner/governance. |

Một incident có thể cần nhiều owner, nhưng **mỗi bước nên có RACI/OLA** rõ. Không đặt toàn bộ TTC/TTVR dưới KPI cá nhân của một team nếu phụ thuộc vào producer/reference/consumer ngoài quyền kiểm soát.

### 17.5. Phân biệt SLA, OLA và end-to-end SLO

- **SLA:** cam kết với consumer/business về data product, ví dụ báo cáo đủ trước 10:30.
- **SLO:** mục tiêu nội bộ đo bằng SLIs theo population/time basis rõ.
- **OLA:** thỏa thuận trách nhiệm giữa producer, reference, evaluator, consumer về từng đoạn.

Một source có OLA “trả manifest trong 5 phút” và DQ team có OLA “check trong 3 phút sau manifest” vẫn có thể vi phạm **end-to-end SLA** nếu consumer chậm. Đo các đoạn riêng và toàn tuyến; không dùng success của một team để tuyên bố người dùng cuối đã phục hồi.

### 17.6. Điều kiện đóng alert và chốt số thời gian

Để đánh dấu `VERIFIED_CLOSED`:

1. Có proof của `confirmed_at` và impacted source scope.
2. Source/dataset đã được xử lý hoặc có risk acceptance hợp lệ; không viết lại FAIL thành PASS giả.
3. Revalidation dùng rule/reference/snapshot versions đúng, expected checks đủ accounted.
4. Required consumers đã áp version đúng (nếu scope của closure là end-to-end).
5. Historical SLA breach/open age/reopen risk được giữ.
6. Metric snapshots/revisions, source clocks và evidence refs còn truy xuất đúng policy.
7. RCA/prevention action có owner, deadline và monitoring hậu sửa.

Không phải mọi incident buộc phải có **CONFIRMED_DQ FAIL**: reference availability, evaluator outage cũng là incident có thể gây gián đoạn measurement. Closure criteria phải phù hợp **incident classification**.

### 17.7. Tài chính hóa “giảm MTTR” phải tránh động cơ sai

Nếu chỉ thưởng theo **số ticket đóng nhanh**, nhân viên có thể:

- Đóng trước khi revalidation đủ bằng chứng.
- Gộp incidents dài vào incident lớn rồi đổi mẫu số.
- Đánh U thành N/A hoặc waiver cho nhanh.
- Chỉ làm source fix, bỏ consumer stale.
- Không tạo alert cho lỗi khó để MTTD tính trên nhóm dễ.

Thiết kế scorecard có **phản chứng**: % reopens, confirmed false resolutions, evidence completeness, detected/undetected coverage, consumer applied lag và source/data SLA. Một chỉ số tốc độ chỉ có giá trị khi kết hợp **độ đúng của phép xác nhận và khắc phục**.

## 18. Runbook xử lý sự cố và các bẫy đo lường thường gặp

### 18.1. Từ alert tới timeline có bằng chứng

**Bước A — Kiểm thông tin alert và trạng thái quan sát.**

1. Mở `incident_id, alert_id, episode_no` và `first_suspected_at, detected_at, recorded_at`; xác định chúng khác nhau thế nào.
2. Đọc `incident_family, source/tenant, impacted business window, severity, grouping_policy_version`.
3. Kiểm monitor có chạy đủ expected windows và metrics/logs có còn tươi không; zero alerts từ collector chết không phải an toàn.
4. Xem nguồn nào phát tín hiệu: source manifest, DQ rule, anomaly detector, consumer reconciliation hay user report.
5. Kiểm source event/manifest/reference snapshots và nguyên tắc *time-to-detect* đang áp; đừng lấy timestamp detector làm onset nếu chưa có proof.
6. Dùng trace/attempt logs để xác minh detection pipeline không bỏ sót vì timeout/MISSING_RESULT.

**Kết quả:** một hồ sơ gồm source, scope, đầu mối, suspected incident, evidence refs và mốc thời gian ban đầu được đánh dấu `PROVISIONAL` nếu chưa đủ chứng cứ.

### 18.2. Bước B — Xác nhận đúng vấn đề

1. Liệt kê hypotheses: nguồn thiếu, parse/schema sai, reference CDC chưa ready, business exception, duplicate delivery hợp lệ, transform bug, consumer lag.
2. Kiểm expected source manifest/sequence/keyspace độc lập với received-only rows.
3. Đối chiếu rule version, grain, tenant/source namespace, event-time và business cutoff.
4. Với reference/accuracy, kiểm truth source có thẩm quyền theo as-of và completeness.
5. Ghi confirmed impact khi đủ proof; root cause có thể tiếp tục điều tra riêng.
6. Nếu false alarm, ghi `FALSE_ALARM_DISMISSED`, reason/evidence và reviewer, giữ nguyên alert để đo false-alarm cost.
7. Nếu thiếu bằng chứng, ghi `UNDER_REVIEW` với owner/next_check_after; không gán FAIL/N/A giả để đóng nhanh.

**Kết quả:** `CONFIRMED`/`FALSE_ALARM`/`UNDER_REVIEW` có reason, proof, timestamps và classification version.

### 18.3. Bước C — Giảm rủi ro và sửa đúng nguồn

1. Xác định data products và consumers bị ảnh hưởng, số expected/confirmed/unassessable records.
2. Chặn/quarantine/rollback theo severity/risk policy; ghi mitigation thật, không sửa timestamp retroactively.
3. Phân trách nhiệm producer/transform/reference/evaluator/consumer.
4. Source owner sửa bản gốc, tăng source revision hoặc phát correction event có idempotency key.
5. Pipeline reprocess trên đúng source snapshot/rule/reference versions, kiểm uniqueness sau replay.
6. Chạy lại completeness/validity/accuracy/consistency/uniqueness/timeliness rules phù hợp với affected scope.
7. Nếu không thể xử lý hết, có risk acceptance/waiver và approval minh bạch, giữ outcome gốc.

**Kết quả:** candidate correction được kiểm chứng, `source_corrected_at`/`revalidation_started_at`/`verified_resolved_at` có evidence, không phải chỉ job exit 0.

### 18.4. Bước D — Kiểm phục hồi downstream và đóng vòng

1. So authoritative decision version với consumer applied versions cho **đúng required consumer set**.
2. Rebuild affected marts/reports/aggregates và kiểm source-to-consumer reconciliation.
3. Lưu `consumer_recovered_at` khi mọi required consumers đã được xác minh, không chỉ khi outbox dispatched.
4. Recompute incident KPI với as-of cutoff, giữ metric revisions cũ và historical SLA violations.
5. Theo dõi reopens/repeat failures trong observation window được phê duyệt.
6. Đóng incident theo policy, giữ nguyên lịch sử transitions, RCA, approvals và residual risk.

**Kết quả:** một phiên bản hồ sơ sự cố có thể audit, với time-to-detect, confirm, mitigate, verified resolve, consumer recover và thời điểm closure được phân biệt.

### 18.5. Mẫu incident report không rò rỉ dữ liệu nhạy cảm

```yaml
incident_id: "INC-101"
episode_no: 1
service: "DATA_QUALITY"
classification: "CONFIRMED_DQ"
incident_family: "SOURCE_MISSING"
source_system: "SALES_A"
affected_scope_ref: "restricted-impact-scope-101"
severity: "SEV2"
grouping_policy_version: "g-v1"
detection_policy_version: "det-v1"
timeline:
  onset: "2026-12-10T09:00:00+07:00"
  onset_quality: "EXACT"
  detected: "2026-12-10T09:07:00+07:00"
  acknowledged: "2026-12-10T09:10:00+07:00"
  confirmed: "2026-12-10T09:16:00+07:00"
  mitigated: "2026-12-10T09:20:00+07:00"
  source_corrected: "2026-12-10T09:45:00+07:00"
  verified_resolved: "2026-12-10T10:05:00+07:00"
  consumer_recovered: "2026-12-10T10:12:00+07:00"
durations_minutes:
  onset_to_detect: 7
  detected_to_ack: 3
  detected_to_confirm: 9
  confirmed_to_mitigate: 4
  confirmed_to_verified: 49
  onset_to_consumer_recovery: 72
proof:
  source_manifest_ref: "manifest-S12"
  onset_evidence_ref: "restricted-manifest-due-101"
  confirmation_evidence_ref: "restricted-confirmation-101"
  revalidation_evidence_ref: "restricted-recheck-101"
  consumer_checkpoint_ref: "restricted-consumer-ack-101"
closure:
  state: "RECOVERY_VERIFIED"
  root_cause_owner: "sales-ingestion"
  prevention_action_ref: "restricted-prevent-101"
  historical_sla_breach_retained: true
```

Mọi `restricted-*` là locator minh họa; trong production cần ACL, hash/integrity verification, retention và audit access. Nếu onset chỉ biết khoảng, thay `onset` bằng `onset_lower/upper` và báo interval TTD; không viết một giờ chính xác giả.

### 18.6. Bảng anti-pattern theo từng đoạn thời gian

| Sai lầm | Vì sao nguy hiểm | Thiết kế đúng |
| --- | --- | --- |
| Lấy `detected_at` làm onset. | TTD luôn gần 0, che sự cố bắt đầu trước đó. | Source/manifest/onset evidence hoặc interval/unknown. |
| Dùng `ticket_closed_at` làm end-to-end recovery. | Consumer có thể còn stale. | Verified data và consumer applied checkpoints riêng. |
| Gộp ACK với CONFIRM. | Bot ack ngay, proof vẫn đến trễ. | Human ACK vs evidence confirmation rõ. |
| Gộp MITIGATED với RESOLVED. | Chỉ chặn publish, data vẫn sai. | Stage riêng và full revalidation. |
| Gộp source fix với consumer recovery. | Mart cũ chưa replay. | Required consumer set và version guard. |
| Tính mean trên resolved mà không báo open. | Thiên lệch lạc quan. | Open/censored counts và matured SLO. |
| Gán duration 0 cho unresolved. | Làm mean thấp giả. | Right-censoring và pending age. |
| Tính cả false alerts là resolved incidents 0 phút. | MTTR đẹp giả khi detector ồn. | Time-to-dismiss và FP share riêng. |
| Gán unknown onset bằng confirmed time. | Che detection lag. | Unknown/interval onset và coverage. |
| So time metrics trước/sau đổi grouping policy. | Denominator/số tickets thay đổi. | Version metadata hoặc restatement. |
| Lấy `ABS(end-start)` cho duration âm. | Giấu clock/order bug. | Quarantine metric, điều tra clocks/provenance. |
| Dùng `MIN(stage_time)` trên nhiều episodes. | Reopen/final resolution bị chọn sai. | Episode/causal sequence và stage revisions. |
| Chỉ nhìn incident alerts để đo recall. | Bỏ sót sự cố detector không phát hiện. | Independent truth review/source control. |
| Tính duration từ processing timestamp thay event time. | Chạy lại lịch sử có kết quả khác. | Pin time semantics và observed/recorded separation. |
| Đếm nhiều rule FAIL là nhiều incidents. | Thổi phồng volume và thay đổi mean. | Incident grouping/cause key/version. |
| Biến reference U thành confirmed FAIL. | Gây báo sai và quarantine nhầm. | Kiểm reference readiness trước verdict. |
| Xóa history khi replay/source sửa. | Mất SLA/audit và false-fix diagnosis. | Append-only decisions, event/metric revisions. |
| Log PII cho dễ tìm lỗi. | Rủi ro bảo mật và tăng chi phí. | Restricted evidence refs và low-cardinality metrics. |
| Dashboard 0 alerts khi collector im lặng. | Monitoring blind spot. | Independent heartbeat/expected windows. |
| Quá chú trọng MTTR mà bỏ reopen. | Khuyến khích chữa tạm để đóng ticket. | Reopen rate, sustained recovery và proof quality. |

### 18.7. Khi thời gian đo xấu nhưng vấn đề thật không nghiêm trọng

Một incident nhẹ có `TTVR=180 phút` vì chờ approval, nhưng dữ liệu chưa publish và không có consumer chịu ảnh hưởng. Một incident ngắn `TTVR=5 phút` lại làm sai chuyển tiền quan trọng. Vì vậy chỉ số thời gian là **một chiều năng lực ứng phó**, không thay `severity, exposure duration, affected population, financial/risk impact, truth confidence`.

Một scorecard tốt đi kèm:

```text
number of affected logical events
number of affected required consumers
exposure duration before mitigation
confirmed DQ violations and U/MISSING counts
evidence completeness and quality
severity/business criticality
reopen rate / repeat root cause
source SLA and end-to-end consumer SLA breaches
```

### 18.8. Những phép kiểm của chính metric pipeline

1. Expected incident stage event có đủ khi classification/policy yêu cầu.
2. Mỗi `transition_id` duy nhất và được log idempotent.
3. Timestamp/event_seq/episode causal order hợp lệ hoặc có exception/proof.
4. Onset EXACT có verified proof; BOUNDED có lower/upper, UNKNOWN không tự gán giờ.
5. False alarms được xác minh và không có data remediation duration giả.
6. Open/censored incidents có tuổi tồn đọng và deadline/owner.
7. `metric_snapshots` có numerator/denominator/counts/definition/cutoff/revision.
8. Metric generator/alert manager có heartbeat độc lập và báo ingestion lag.
9. Evidence refs cần thiết còn truy xuất và có hash/ACL phù hợp retention.
10. Chỉ báo completed-only mean kèm **completed/open/unknown/unobserved**; không suy tổng thể từ subset.

Nếu các kiểm này FAIL, metric phải có `MEASUREMENT_INSUFFICIENT_DATA` hoặc health alert riêng; **không** sử dụng một MTTD/MTTR không đủ bằng chứng để đánh giá hiệu quả đội vận hành.

## 19. Bài thực hành có đáp án

### Bài 1 — Xác định từng mốc của một sự cố

Một lỗi source bắt đầu 09:00, detected 09:07, human ACK 09:10, confirmed 09:16, mitigation 09:20, source correction 09:45, verified 10:05, consumer recovered 10:12.

**Yêu cầu:** tính TTD, TTA, TTC, confirmed→mitigated, confirmed→verified, onset→consumer recovery.

**Đáp án:**

```text
TTD = 09:07 - 09:00 = 7 phút
TTA = 09:10 - 09:07 = 3 phút
TTC = 09:16 - 09:07 = 9 phút
confirmed_to_mitigated = 09:20 - 09:16 = 4 phút
confirmed_to_verified = 10:05 - 09:16 = 49 phút
onset_to_consumer = 10:12 - 09:00 = 72 phút
```

Không gọi 09:20 là “đã sửa”, 09:45 là “đã verified” hay 10:05 là “mọi consumers recovered”.

### Bài 2 — Tính mean TTD trên đúng true incidents

Fixture có bốn incidents thật có onset chính xác với TTD lần lượt 7, 5, 5, 12 phút; còn một alert sai không có onset.

**Đáp án:** `MTTD=(7+5+5+12)/4=29/4=7,25 phút`. False alert không nằm trong population của MTTD true incidents, nhưng phải được ghi vào `false_alarm_count/time_to_dismiss`.

### Bài 3 — Phân biệt TTA và TTC

Bot tạo ticket/ACK sau 1 giây, người trực nhận xử lý sau 4 phút và incident confirmed sau 25 phút.

**Đáp án:** nếu SLO về **human acknowledgement**, TTA≈4 phút, không phải 1 giây. TTC=25 phút nếu tính từ detected. Ghi `automated_ticket_receipt_at` riêng; không lấy phản hồi tự động làm proof người đã xử lý. Cần xem reference/source readiness để hiểu 21 phút thêm là chờ bằng chứng hay triage chậm.

### Bài 4 — Sửa nguồn không đồng nghĩa khôi phục consumer

INC-101 source correction lúc 09:45, verified DQ lúc 10:05, consumer recovered lúc 10:12.

**Đáp án:** `source_fix_to_verified=20 phút`, `verified_to_consumer=7 phút`. Với product end-to-end, recovery chỉ đạt lúc 10:12. Nếu consumer vẫn giữ old revision, không được dùng `SOURCE_CORRECTED` làm event kết thúc SLA.

### Bài 5 — False alarm không phải resolved DQ trong 0 phút

Alert phát lúc 11:00, human ACK 11:02, bị xác minh là báo sai lúc 11:10.

**Đáp án:** `time_to_dismiss=10 phút` và `TTA=2 phút`; phân loại `FALSE_ALARM` với proof. Không chấm confirmed→verified bằng 0 hay đưa alert này vào mean resolution của incidents thật. Cần đánh giá detector precision/FP rate trên samples được review.

### Bài 6 — Right-censoring và tuổi sự cố

INC-105 onset 11:00, detected 11:12, confirmed 11:20. Tại 12:00 chưa verified.

**Đáp án:** pending age tính từ confirmed là 40 phút; time since detection 48 phút; age since onset 60 phút. **Không** ghi `TTVR=40` như một duration hoàn chỉnh, chỉ biết `TTVR >= 40` tại cutoff (right-censored). Report gồm open count và SLA pending/due.

### Bài 7 — SLO 45 phút tại mốc 12:00

INC-101 confirmed 09:16 verified 10:05; INC-102 confirmed 09:41 verified 10:10; INC-103 confirmed 09:53 verified 10:35; INC-105 confirmed 11:20 chưa resolved.

**Đáp án:**

```text
INC-101 deadline 10:01: breached (verified 10:05)
INC-102 deadline 10:26: met (verified 10:10)
INC-103 deadline 10:38: met (verified 10:35)
INC-105 deadline 12:05: not yet due at 12:00

matured = 3
met = 2
breached = 1
pending_not_due = 1
compliance_on_matured = 2/3 ≈ 66.67%
```

Không tính incident đang mở trước deadline là đạt, cũng không tính nó là breach sớm.

### Bài 8 — Trung bình confirmed→verified có thiên lệch

Ba incidents đã resolved có durations 49, 29, 42; một incident còn mở sau 40 phút tại cutoff.

**Đáp án:** completed-only mean `(49+29+42)/3=40 phút`. Đây **không** là mean resolution duration của bốn incidents thật, vì vụ đang mở chưa có endpoint. Nếu sau đó vụ thứ tư kéo dài 200 phút, mean cuối sẽ lớn hơn. Phải báo completed=3/open=1, age open, matured SLO và xử lý censoring thích hợp.

### Bài 9 — Onset chỉ biết khoảng

Nguồn được xác minh tốt lúc 08:30, xấu lúc 08:45; detector alert lúc 09:00.

**Đáp án:** `onset∈[08:30,08:45]`, `TTD∈[15,30] phút`. Không thay onset bằng detected 09:00 (TTD=0) hoặc tự lấy trung điểm như fact. Có thể báo estimate nếu công khai giả định, còn exact MTTD cần loại khỏi numerator và báo unknown/bounded count riêng.

### Bài 10 — Manifest chốt trễ

Window dữ liệu đáng lẽ đủ 09:00, producer sealed manifest lúc 10:00, detector phát hiện thiếu lúc 10:01.

**Đáp án:** từ `sealed_at` tới detect = 1 phút, nhưng từ due time tới detect = 61 phút. Đó là hai SLIs khác nhau: detector responsiveness **sau source readiness** và end-to-end source-due-to-detection. Cần metric source-manifest seal lag để không báo hệ phát hiện “rất nhanh” trong khi người dùng đã chờ quá lâu.

### Bài 11 — Nhiều alerts nhưng một root cause

Một source schema bug làm 40.000 records FAIL validity, phát 2.000 alert events. Team tính `MTTR` trên 2.000 alerts và cho đó là 2.000 incidents.

**Đáp án:** sai grain. Có thể một incident gốc, nhiều affected records/rule instances/alerts theo grouping policy. Tạo `incident_id`, giữ `alert_id` và impact counts riêng. Với nhiều sources/root causes, phải phân biệt incidents độc lập, không gộp toàn bộ theo rule ID rồi làm đẹp thời gian sửa.

### Bài 12 — Missing rule result không phải data FAIL

Rule worker timeout từ 09:07–09:15; không có kết quả kiểm cho một expected rule instance. Source có thể vẫn đúng hoặc sai.

**Đáp án:** `execution_status=TIMEOUT`, `collection_status=MISSING_RESULT`, chưa có verified DQ outcome. Có thể mở **measurement availability incident**; không tạo data FAIL giả. Kiểm authoritative ledger trước retry vì timeout sau COMMIT có thể đã ghi decision; re-evaluate với idempotency key nếu chưa có.

### Bài 13 — Reference chưa đủ

Event 09:55 có customer ID, nhưng customer registry chỉ đầy đủ tới 09:40; LEFT JOIN không tìm thấy key. Alert về reference delay xác nhận lúc 09:53 cho cohort liên quan.

**Đáp án:** trên event 09:55, `CUSTOMER_REFERENCE_EXISTS` nên là U khi reference chưa đủ, không FAIL “customer không tồn tại”. Incident về **reference availability** có thể được confirmed độc lập, và `time_to_restore_reference` vẫn đo được. Khi registry chốt tới 09:55, re-evaluate sang P/F, lưu decision revision và consumer updates.

### Bài 14 — Duration âm do đồng hồ lệch

On-call hệ A ghi detected=09:07, hệ B ghi acknowledged=09:06 do clock skew. SQL cho TTA=-1 phút.

**Đáp án:** không dùng `ABS(-1)=1` hoặc ép về 0 rồi chấm SLO. Kiểm UTC instants, NTP/clock metadata, `occurred_at/recorded_at` và causal `event_seq`, evidence từ hệ on-call. Khi chưa thể sửa đáng tin, đánh `INVALID_TIMELINE/MEASUREMENT_INSUFFICIENT_DATA` và báo số durations bị loại.

### Bài 15 — Số ticket đóng giảm không có nghĩa khắc phục nhanh

Tháng A có 20 incidents, 18 verified; tháng B có 20, 10 verified, nhưng mean trên resolved giảm từ 50 xuống 20 phút.

**Đáp án:** không thể kết luận hiệu quả tốt lên chỉ từ mean completed-only; tháng B còn 10 open có thể rất lâu. So `% verified within matured SLO, open age, right-censored cases` và tương thích cohorts/severity/grouping versions. Kiểm detector coverage/incident creation vì ít incidents mới cũng có thể do monitor hỏng.

### Bài 16 — Metric definition thay đổi

Dashboard tháng trước dùng `detected→ticket closed`, tháng này dùng `confirmed→source corrected`, nhưng cùng tên “MTTR”.

**Đáp án:** không so trực tiếp hai series. Phải version hóa metric ID/definition, start/end stages, incident population/time basis và restate dữ liệu lịch sử theo cùng contract nếu muốn kết luận xu hướng. Vẫn nên báo time-to-verified và consumer recovery riêng.

### Bài 17 — Reopen sau khi đã sửa

INC-101 verified lần đầu lúc 10:05; dữ liệu mới lại sai lúc 10:30 và verified lần cuối 11:20.

**Đáp án:** giữ first resolution và stage `REOPENED`/episode mới hoặc incident mới theo grouping/reopen policy. Báo `reopen_count`, `final_sustained_resolution_at`, observation window và risk. Nếu coi 10:05 là điểm kết thúc cuối sẽ che fix yếu; nếu xoá 10:05 thì mất bằng chứng từng sửa thử và hồi quy.

### Bài 18 — Thiết kế hệ theo dõi DQ incident từ đầu đến cuối

Một hệ thống xử lý orders bằng batch/stream, có CDC reference trễ, expected manifest, data quality rules, quarantine, retries và ba downstream consumers. Hãy đề xuất data model, KPI và runbook có khả năng audit.

**Đáp án gợi ý:**

1. **Scope:** source/tenant/window/partition, expected logical events, rule instances, source revision, data products, required consumers; có grouping/alert policy version.
2. **Stages:** onset lower/upper/proof, suspected, detected, human ACK, confirmed, mitigated, source corrected, revalidated, verified resolved, consumer recovered, closed/reopened; tách occurred/recorded time.
3. **Ledger:** PostgreSQL incident/episode/append-only stage events, incident impact, source manifests, expected checks, decision and metric revision ledger, evidence locators.
4. **Mốc thời gian:** dùng UTC instants + business timezone/calendar; TTD, TTA, TTC, confirmed→mitigated, source fix, confirmed→verified, onset→consumer recovered có công thức.
5. **Không chắc chắn:** unknown/bounded onset; U/reference not ready; missing rule results; duration anomalies và clock skew; không giả định mọi timestamp chính xác.
6. **Dedupe:** alert IDs khác incident IDs; policy correlation root cause; retries không nhân counters hoặc tạo transitions lặp.
7. **Confirmation:** independent manifest/reference/truth evidence, không suy root cause từ PSI/NULL JOIN đơn thuần; tách confirmed impact với root cause verified.
8. **Mitigation & correction:** quarantine/gate có audit, source revision mới, reprocess idempotent, run DQ trên correct snapshots, không chỉnh outcome gốc cho qua.
9. **Recovery:** kiểm source completeness, P/F/U/N/A/M, uniqueness/current projection và applied decision versions cho cả ba required consumers.
10. **Metrics:** completed/open/censored/unknown counts, mean/median/p90 và matured SLO compliance; sample size, cutoff, definition/grouping versions; detector FP/FN từ truth review.
11. **Alerting:** source/detector/on-call/reference/validator/consumer SLIs, pending ages/deadlines, owner/routes và independent metric pipeline heartbeat.
12. **Safety:** PII không thành metric labels/log plaintext; evidence có ACL/hash/retention và audit.
13. **Reopen:** episode version và false-fix monitoring; historical timeliness breaches không bị xóa bởi backfill.
14. **Closure:** proof theo scope/rule/version, consumer checkpoint, RCA/prevention owner và metric revision mới nếu correction đến muộn.

**Thông điệp cuối:** một hệ thống không được đánh giá chỉ bởi tốc độ **đóng ticket**. Điều phải chứng minh là **sự cố bắt đầu khi nào, được thấy lúc nào, có thật hay không, đã giảm rủi ro ra sao, dữ liệu đã đúng lại chưa và người sử dụng đã được cập nhật chưa**.

## 20. Checklist triển khai và ghi nhớ

### 20.1. Định nghĩa incident và mốc thời gian

- [ ] Có chính sách **incident grouping**, correlation/dedup và quy tắc reopen có phiên bản.
- [ ] Phân biệt **record DQ FAIL**, **reference U**, **MISSING_RESULT**, **alert**, **confirmed incident** và **false alarm**.
- [ ] Xác định đúng grain incident vs rule instance vs alert vs raw delivery vs consumer receipt.
- [ ] Ghi `tenant/source/partition/window/data_product` và impacted expected population từ manifest.
- [ ] Onset có `EXACT/BOUNDED/UNKNOWN`, bằng chứng, mốc lower/upper, không lấy detection làm onset giả.
- [ ] Lưu `occurred_at/recorded_at` và timezone/clock health/causal sequence.
- [ ] Tách `first_suspected/detected/human_ACK/confirmed`; không dùng bot ACK làm evidence confirmed.
- [ ] Tách `mitigated/source_corrected/revalidation/verified_resolved/consumer_recovered/closed`.
- [ ] Multiple attempts/reopen có `episode_no` và event-version audit; không overwrite stage cũ.
- [ ] Nhiều vấn đề cùng root cause có một incident đã được duyệt, vẫn giữ số affected records/alerts theo grain.

### 20.2. Thiết kế KPI đúng mẫu số

- [ ] Mỗi metric có `definition_version, start_stage, end_stage, eligible cohorts, grouping version`.
- [ ] `TTD` tính từ onset thật (hoặc báo interval/unknown), không lấy `detected_at` làm onset.
- [ ] `TTA` và `TTC` đo khác nhau; human acknowledgement không đồng nghĩa xác nhận bằng chứng.
- [ ] `TTM` không đồng nghĩa `TTVR`; source fix không đồng nghĩa consumer recovery.
- [ ] Tránh tên `MTTR` đơn độc khi thiếu công thức; nêu confirmed→verified hoặc onset→consumer end-to-end.
- [ ] Completed-only mean có count và **open/censored/unknown onset** riêng.
- [ ] Open incidents có `age` và `deadline_remaining/breached`, không biến mất khỏi dashboard.
- [ ] SLO theo matured cohort, không coi incidents chưa tới hạn là met hay breached.
- [ ] Kiểm severity/source/incident family mix, số samples và grouping policy trước khi so trends.
- [ ] Không gộp false alarms vào mean của incidents thật; có `time_to_dismiss`/FP share riêng.
- [ ] Kiểm missed incidents từ independent truth/sources; MTTD trên detected-only không chứng minh detector recall.
- [ ] Duration âm hoặc mốc sai thứ tự phải được xử lý như measurement integrity issue, không tự `ABS()`.
- [ ] Business calendar SLO phải có calendar version; không dùng wall-clock SQL thay calendar nếu contract khác.
- [ ] Có metric revisions cho late data và onset/incident classification corrections, không xóa lịch sử.

### 20.3. Thu thập logs, evidence và metrics

- [ ] Incident/episode stage events được lưu append-only với idempotency `transition_id`.
- [ ] Một stage change gắn evidence, actor, source snapshot, rule/reference version và causal sequence.
- [ ] Manifest/expected-key inventory độc lập giúp nhìn thấy **source hoàn toàn không đến**.
- [ ] Confirmed DQ FAIL cần đủ proof; reference chưa ready phải U hoặc incident về reference availability riêng.
- [ ] Evidence verified theo hash/locator/ACL/retention, không chỉ tin `sealed=true` tự khai.
- [ ] Logs/traces giúp chẩn đoán attempts, nhưng sampled logs không phải nguồn đếm incidents cuối.
- [ ] Metrics giữ numerator/denominator, count open/unknown/censored, cutoff và definition version.
- [ ] Low-cardinality metric labels, không dùng `incident_id, customer_id, payload_hash, evidence_ref` làm labels.
- [ ] Có heartbeat từ independent scheduler/expected windows để phát hiện monitor chết.
- [ ] Dashboard ghi `metric_age` và state `NO_DATA/PROVISIONAL/COMPLETE_AS_OF_CUTOFF`.
- [ ] Retries/uncertain commit không nhân đôi stage events, counters, decisions hoặc consumer effects.
- [ ] Evidence/PII được phân quyền, xử lý retention/erasure theo policy và audit access.

### 20.4. Khắc phục và đóng vòng phản hồi

- [ ] Mỗi vấn đề có owner/OLA, severity và business impact, không chỉ số lượng alerts.
- [ ] Incident triage phân biệt false alarm, legitimate exception, DQ error, reference readiness và measurement outage.
- [ ] Quarantine/gate/rollback có mốc mitigation và residual risk, không tự gọi đã sửa.
- [ ] Source correction tạo revision mới, không xóa raw/quyết định lỗi cũ.
- [ ] Revalidation trên đúng source/rule/reference snapshot, đầy đủ P/F/U/N/A/M và manifests.
- [ ] Backfill/replay kiểm idempotency và uniqueness, không nhân đôi amounts/records.
- [ ] Consumer recovery được xác minh bằng applied version/checkpoint ở **mọi required consumer**.
- [ ] Historical timeliness breach vẫn được giữ sau khi current completeness đạt.
- [ ] Close incident cần verified evidence, owner approval, RCA, prevention action và observation window.
- [ ] Nếu reopen, giữ first resolution, thêm episode và đo **sustained recovery/reopen rate**.
- [ ] Khi đánh giá team, kết hợp speed với false alarms, undetected incidents, evidence completeness và reopen risk.

### 20.5. Tóm tắt nguyên tắc

1. **Đừng đo thời gian theo tên trạng thái thiếu nghĩa.** Phát hiện, xác nhận, sửa nguồn, kiểm lại, phục hồi ở consumer và đóng hồ sơ là những mốc khác nhau.
2. **Biết mình đang đo những vụ việc nào.** Alert ≠ incident ≠ record lỗi; vụ đang mở, onset chưa biết và cảnh báo sai không được biến mất hay tính như hoàn tất trong 0 phút.
3. **Mốc thời gian cần bằng chứng độc lập.** Event time, source manifest, reference readiness, snapshots, actor/event logs và causal sequence quyết định độ tin cậy của TTD/TTC/TTVR.
4. **Một duration trung bình không đủ quản trị.** Kèm eligibility, completed/open/censored/unknown, distributions, matured SLO compliance, severity/source segmentation và detector FP/FN.
5. **Khắc phục phải qua revalidation và downstream reconciliation.** Mitigation chỉ giảm tác động; source correction chỉ là ứng viên sửa; consumer recovery cần applied versions và evidence.
6. **Lưu revision, không làm đẹp lịch sử.** Late data, reference correction hoặc reopen tạo metric/decision versions; historical SLA violations được bảo toàn.
7. Với module **DATA_QUALITY**, kết hợp data profiling, quy tắc về **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, PostgreSQL, Java 17, expected source manifests, evidence ledger và incident monitoring để đánh giá **tốc độ phát hiện, chất lượng xác nhận và hiệu quả khắc phục** mà không đánh tráo mẫu số hay bằng chứng.
