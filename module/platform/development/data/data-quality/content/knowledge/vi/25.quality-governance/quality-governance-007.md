# Theo dõi tồn đọng vấn đề và ưu tiên theo ảnh hưởng

> **Chương:** Quản trị chất lượng  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Thiết lập backlog chất lượng dữ liệu có chủ sở hữu, bằng chứng, phạm vi ảnh hưởng và hạn xử lý; phân biệt dữ liệu lỗi, thiếu khả năng đánh giá và ngoại lệ hợp lệ; chọn ưu tiên minh bạch theo mức tác động, độ khẩn cấp, độ lan rộng, tính tái diễn và điều kiện chặn bắt buộc; triển khai mô hình theo dõi/đối soát bằng PostgreSQL và Java 17; quản trị các vấn đề tồn lâu, phụ thuộc liên nhóm, tái mở và xác nhận khắc phục trên nguồn lẫn consumer.

## 1. Vì sao backlog chất lượng dữ liệu không chỉ là danh sách lỗi?

Giả sử hệ thống bán hàng phát hiện cùng một buổi sáng:

- **Tổng tiền trong báo cáo thanh toán lệch** so với chứng từ đã xác minh.
- Một **partition orders không tới**, dù job xử lý các partition khác báo thành công.
- Reference khách hàng chưa chốt, khiến bộ kiểm liên kết trả **không đủ dữ liệu**.
- Một sự kiện giao dịch bị **replay**, consumer không idempotent nên cộng doanh thu hai lần.
- Vài mã trạng thái trong dataset ít người dùng không thuộc miền cho phép.
- Một rule bắt buộc **timeout**, nên không có kết quả để khẳng định dữ liệu PASS/FAIL.
- Một lỗi định dạng cũ đã được chặn ở staging nhưng chưa sửa tận nguồn.

Nếu sắp việc theo **số dòng báo lỗi**, vấn đề mã trạng thái có thể đứng đầu vì có nhiều rows, trong khi sai tổng thanh toán hoặc pipeline mất khả năng kiểm đang ảnh hưởng quyết định kinh doanh. Nếu sắp theo **ngày tạo ticket**, một vấn đề đã giảm tác động nhưng tồn lâu có thể lấn át sự cố mới cần chặn ngay. Nếu chỉ lấy `COUNT(FAIL)`, một bộ kiểm bị timeout có thể vô tình trở thành “không có lỗi”.

Backlog chất lượng dữ liệu là **tập các nghĩa vụ xử lý, điều tra, giảm rủi ro và xác minh** gắn với một phạm vi dữ liệu và một cam kết chất lượng. Mỗi mục cần trả lời:

1. **Chuyện gì đang không đạt hoặc chưa thể xác định?** Nêu loại vấn đề và chiều DQ.
2. **Ảnh hưởng đến ai, ở đâu, bao lâu và lớn đến mức nào?** Dùng expected source scope, data products, consumer checkpoints và business impact có bằng chứng.
3. **Đang biết chắc điều gì?** Tách confirmed FAIL khỏi U, N/A, thiếu rule result và chưa đủ truth.
4. **Ai sở hữu hành động tiếp theo?** Producer, reference owner, data steward, pipeline, consumer hay business owner.
5. **Khi nào phải làm gì?** Hạn containment, xác nhận, sửa nguồn, revalidation và downstream recovery có thể khác nhau.
6. **Điều kiện nào cho phép đóng?** Không chỉ ticket “Done”; phải có versioned evidence và kiểm tra tác động còn lại.

### 1.1. Kết quả quản trị mong muốn

Một bảng tồn đọng tốt giúp người trực/on-call và data owner phân biệt:

| Tình huống | Quyết định phù hợp |
| --- | --- |
| Số tiền thanh toán đã được chứng minh sai và có consumer đang sử dụng | Chặn/phân tuyến khẩn cấp, bảo toàn evidence, điều tra và sửa. |
| Batch thiếu partition nhưng nguồn chưa sealed | Điều tra readiness trước; sau verified cutoff mới kết luận thiếu thật. |
| Reference chưa đủ, rule trả U | Ưu tiên khôi phục reference và recheck, không gán row FAIL giả. |
| DQ evaluator không sinh quyết định | Xử lý lỗi **đo lường**, bảo vệ publish gate và tiếp tục điều tra dữ liệu. |
| Lỗi mã ít ảnh hưởng, đã quarantine, không vi phạm cam kết sắp tới | Lên kế hoạch theo năng lực và hạn hợp lý; vẫn theo dõi tồn đọng. |
| Một lỗi được giảm tác động nhưng vẫn còn ở nguồn | Trạng thái **MITIGATED**; không gọi là verified resolved. |

Tất cả ví dụ trong bài dùng dữ liệu **giả lập** của hệ DATA_QUALITY. Thang điểm/ưu tiên minh họa là một **chính sách do đội quản trị thiết kế**, không phải công thức phổ quát hoặc yêu cầu pháp lý.

### 1.2. Khung theo dõi khép kín

```mermaid
flowchart TD
    A["Expected source manifests + rule catalog"] --> B["Observed source / DQ results"]
    B --> C["Normalize and deduplicate issues"]
    C --> D["Evidence + impact assessment"]
    D --> E{"Hard gate / urgent risk?"}
    E -->|Yes| F["Immediate containment + escalation"]
    E -->|No| G["Policy score + triage"]
    F --> H["Owner + remediation actions"]
    G --> H
    H --> I["Source fix / reference readiness / evaluator fix"]
    I --> J["Revalidation with pinned snapshots"]
    J --> K{"Verified scope and consumers recovered?"}
    K -->|No / not enough proof| D
    K -->|Yes| L["Verified resolution / approved closure"]
    L --> M["Monitor recurrence + metric revisions"]
    M -->|Recurrence| C
```

Điểm quan trọng: backlog dùng **tập vấn đề dự kiến phải xử lý**, không được tạo chỉ từ những rule-result FAIL đã hiện diện. Một nguồn ngừng gửi data hay một evaluator không chạy hoàn toàn có thể biến khỏi bảng kết quả nếu thiếu inventory độc lập.

## 2. Xác định đúng đơn vị quản trị để không đếm sai

### 2.1. Observation, rule result, issue, incident và work item

| Đối tượng | Grain | Ví dụ |
| --- | --- | --- |
| **Observation / signal** | Một lần detector thấy triệu chứng. | Cảnh báo `orders partition p03 missing` lúc 09:10. |
| **DQ rule instance** | Một rule/scope/version có P/F/U/N/A hoặc thiếu kết quả. | `CUSTOMER_EXISTS v3` trên E03. |
| **Issue / backlog item** | Nghĩa vụ giải quyết một vấn đề có owner, scope, risk và closure condition. | “Sửa thiếu partition SALES_A/W09” hoặc “sửa mandatory evaluator timeout”. |
| **Incident** | Một episode có tác động cần ứng phó theo mức nghiêm trọng. | Sự cố không có báo cáo thanh toán đúng trước hạn. |
| **Remediation action** | Việc có kết quả kiểm chứng, phụ thuộc và owner. | “Sửa nguồn”, “bật idempotent consumer”, “rebuild mart”. |
| **Root cause** | Cơ chế có chứng cứ giải thích lỗi, có thể liên quan nhiều issues. | Mapping sai hoặc transaction/outbox không idempotent. |
| **Consumer exposure** | Consumer nhận phiên bản dữ liệu lỗi trong affected scope. | Finance mart đã áp generation G12 sai. |

**Một issue không đồng nghĩa một bản ghi lỗi**. Hàng trăm nghìn records sai do một mapper có thể là một issue sửa nguồn, với nhiều affected rule instances. Ngược lại, một incident tài chính có thể cần nhiều issues độc lập: sửa producer, khôi phục evaluator, sửa consumer và cải tiến gate.

### 2.2. Khóa định danh và chính sách gộp

Một khóa liên kết sơ bộ có thể là:

```text
environment + tenant_scope + source_system +
failure_family + affected_window_group +
suspected_root_cause_fingerprint
```

Không gộp chỉ vì `rule_id` giống nhau: hai nguồn ở hai tenants có thể có nguyên nhân riêng. Không mở issue mới cho mỗi lần worker retry cùng một check nếu nguyên nhân và scope không đổi. Có thể **merge/split** sau khi có RCA mới, nhưng phải lưu lịch sử liên kết giữa old/new issue IDs, evidence và metric revisions.

### 2.3. Khác biệt giữa duplicate delivery và business defect

Một broker at-least-once có thể gửi E03 hai lần. Raw có hai `delivery_id` nhưng chỉ một logical event. Nếu consumer idempotent, không có duplicate business effect; lúc đó “duplicate delivery count tăng” là tín hiệu vận hành, **không nhất thiết cần mở issue lỗi dữ liệu**. Nếu mart áp cả hai thành hai giao dịch, mở issue uniqueness/consistency/accuracy theo cùng source revision.

Grain đúng thường là `(tenant_id,source_system,event_id)` cho logical event hiện tại; version/CDC có thể cần `source_revision,effective_time`. Không dùng `COUNT(DISTINCT event_id)` xuyên tenants rồi báo nhầm dữ liệu trùng.

### 2.4. Vấn đề đang chờ và vấn đề chưa được kiểm không được biến mất

Một issue có trạng thái `WAITING_EVIDENCE` vẫn nằm trong backlog cho đến khi có proof/owner/next-review. Một rule không sinh result phải được phát hiện bằng **expected rule inventory LEFT JOIN actual results**. Một source không đến phải có expected source windows/manifest từ scheduler hoặc producer độc lập. Điều này tránh dashboard “0 FAIL” khi cả nguồn lẫn bộ kiểm ngừng chạy.

## 3. Phân loại vấn đề bằng các chiều và trạng thái chất lượng

### 3.1. Sáu chiều cốt lõi của DATA_QUALITY

| Chiều | Ví dụ issue | Phép đo có ý nghĩa |
| --- | --- | --- |
| **Đầy đủ (completeness)** | Thiếu expected source partition; missing billing customer. | Expected keys/field applicability, verified missing count. |
| **Hợp lệ (validity)** | Mã trạng thái không thuộc tập mã hiệu lực. | Invalid count trên scope/rule version đã pin. |
| **Chính xác (accuracy)** | Amount khác chứng từ độc lập. | Discrepancy và confirmed truth-review coverage. |
| **Nhất quán (consistency)** | Finance mart dùng correction version cũ. | Cross-system mismatch trên same grain/as-of. |
| **Duy nhất (uniqueness)** | Replay tạo hai effects cho một logical event. | Duplicate business effect, không chỉ raw delivery count. |
| **Kịp thời (timeliness)** | Batch/CDC/consumer đến quá deadline. | Lag theo expected window, event time, business SLA. |

Một issue có thể ảnh hưởng nhiều chiều. Ví dụ missing partition gây completeness FAIL, timeliness breach và một báo cáo số tiền thiếu. Không cộng số violation theo từng chiều thành “số issues” hoặc “số bản ghi lỗi” nếu cùng source logical keys xuất hiện nhiều nơi.

### 3.2. P/F/U/N/A là outcome; MISSING/STALE là vấn đề đo lường

| Trạng thái | Ý nghĩa | Ảnh hưởng đến backlog |
| --- | --- | --- |
| `PASS` | Rule đã chạy đúng scope, có evidence đủ tin, điều kiện đạt. | Không cần tạo defect issue riêng. |
| `FAIL` | Rule áp dụng và vi phạm đã được xác minh. | Tạo/liên kết issue theo root/scope; lượng hóa impact. |
| `INSUFFICIENT_DATA` (U) | Thiếu reference/truth/manifest để kết luận. | Tạo investigation/readiness item nếu ảnh hưởng SLA; deadline và recheck. |
| Verified `NOT_APPLICABLE` (N/A) | Rule không áp dụng cho subtype, có proof. | Không đưa vào denominator applicable; vẫn giám sát NA spike. |
| `MISSING_RESULT` | Dự kiến có decision nhưng worker không sinh hoặc không thu được. | Measurement issue; không gán dữ liệu PASS/FAIL giả. |
| `STALE_RESULT` | Result thuộc payload/rule/reference version sai. | Evidence/provenance issue; re-evaluate đúng snapshot. |

**Khả năng đo lường** và **chất lượng dữ liệu thực** là hai trục. Khi rule mandatory không chạy, hệ có thể mở issue ưu tiên cao để khôi phục kiểm soát và giữ publish gate, dù **chưa biết** các bản ghi liên quan có sai hay không.

### 3.3. Độ chắc chắn của bằng chứng khác trạng thái issue

Một issue có thể `IN_PROGRESS` về việc khôi phục reference trong khi evidence về dữ liệu khách hàng vẫn `PARTIAL`. Tách:

```text
issue_workflow_state = IN_PROGRESS
issue_kind = REFERENCE_READINESS
evidence_state = PARTIAL
quality_outcome = INSUFFICIENT_DATA
impact_scope_confidence = ESTIMATED
```

Không tự đổi `evidence_state` thành `VERIFIED` khi có người “accept ticket” hoặc đổi issue status thành `CLOSED`. Bằng chứng cần source snapshots, rule/reference versions, truth/manifest proofs và quyền phê duyệt.

### 3.4. Ngoại lệ nghiệp vụ hợp lệ phải có scope và hạn

Ví dụ một nguồn không phát orders vào ngày nghỉ có verified zero-volume manifest, đó **có thể** là expected behavior, không phải missing source. Một mã trạng thái `CANCELLED` hợp lệ theo business taxonomy không nên bị đánh FAIL chỉ vì rule list lỗi thời. Waiver/exception cần:

- Rule/contract và population cụ thể.
- Business owner phê duyệt, lý do, bằng chứng.
- Effective start/end, review deadline.
- Hạn chế phạm vi: tenant/source/window/subtype nào.
- Kiểm rằng exemption không che mandatory errors mới.

Không dùng N/A hoặc waiver làm đường tắt để giảm backlog mà không sửa nguyên nhân.

## 4. Lượng hóa ảnh hưởng trước khi chọn độ ưu tiên

### 4.1. Bốn lớp tác động

1. **Confirmed business impact:** chênh lệch amount đã đối soát truth, báo cáo công bố sai, consumer đã áp phiên bản lỗi hoặc SLA deadline đã vi phạm.
2. **Confirmed data quality defect:** nguồn/rule có verified FAIL trên đúng contract, có thể chưa tới người dùng.
3. **Potential exposure:** lineage có đường tới consumers, source/window có nguy cơ nhưng chưa chứng minh họ đã đọc affected rows.
4. **Unknown/unassessable:** source không đến, reference chưa sẵn, rule result vắng, evidence expired hoặc coverage không đủ.

Thứ tư **không có nghĩa tác động bằng 0**. Một backlog tốt giữ unknown scope và hành động xác minh chủ động. Trường hợp ảnh hưởng chưa rõ nhưng thời hạn tài chính sát, ưu tiên *triage/containment* có thể rất cao dù chưa được phép tuyên bố confirmed DQ FAIL.

### 4.2. Các phép đo phải giữ mẫu số

```text
source_arrival = 920 / 1000 expected logical events
parsed_from_arrived = 910 / 920
rule_decided = 850 / 900 applicable expected checks
confirmed_bad = 12 on 850 decided checks
unassessable = 50 applicable checks not decided
```

Không báo “chỉ 12 lỗi/850 nên mọi thứ ổn” mà bỏ qua **80 nguồn chưa tới**, **10 parse failure**, **50 phép kiểm chưa quyết định**, cohort impacted và deadline. Mỗi tỷ lệ cần `source/tenant/window/grain, numerator, denominator, evidence_version, cutoff`.

### 4.3. Đếm số bản ghi ảnh hưởng: không cộng trùng

Một logical order E03 có mặt trong raw, curated, finance mart và dashboard. Nếu một issue tác động đến E03 trong bốn products, không cộng `1+1+1+1=4` rồi gọi “4 đơn hàng lỗi”. Có thể báo:

- **1 affected logical order**.
- **4 potentially/confirmed affected data-product instances** tùy consumer proof.
- **N consumers exposed** theo applied generation/keys.
- **Affected financial amount** theo một currency/rounding policy thống nhất.

Với nhiều nguồn cùng dùng `order_id`, cần composite identity tránh trộn tenants hoặc business events hợp lệ.

### 4.4. Tác động không đồng nghĩa chỉ số lượng

| Thước đo | Khi có ích | Giới hạn |
| --- | --- | --- |
| Affected logical records | Đánh giá khối lượng dữ liệu cần sửa. | Một record thanh toán quan trọng có thể lớn hơn hàng triệu logs. |
| Value discrepancy | Sai lệch tài chính có truth và unit. | Không cộng VND, USD; positive/negative có thể triệt tiêu. |
| Required consumers exposed | Phạm vi downstream thực sự áp bad data. | Lineage reachable chưa chứng minh consumption. |
| SLA breach duration | Thời gian quá hạn của business deadline. | Backfill hoàn tất không xóa breach lịch sử. |
| Data product criticality | Hệ trả phí, đối soát, quản lý rủi ro quan trọng. | Cần business owner định nghĩa, không đoán từ tên bảng. |
| Evidence completeness | Có đủ cơ sở xác minh chất lượng không. | Thiếu proof tăng nhu cầu điều tra, không tự chứng minh FAIL. |
| Remediation complexity | Nguồn, reference, consumer và replay phụ thuộc nhau. | Không thể dùng “khó sửa” để tự hạ rủi ro. |

### 4.5. Business impact và confidence là hai thuộc tính riêng

Ví dụ issue mất reference chưa chốt có khả năng ảnh hưởng tập 5.000 orders. Đó là **estimated at-risk population** chứ chưa là “5.000 orders sai thực tế”. Lưu:

```text
confirmed_affected_count = null / not yet measured
potential_at_risk_count = 5000
impact_confidence = PARTIAL
reference_readiness = NOT_SEALED
next_recheck_after = ...
```

Khi reference chốt và rule chạy lại, các kết luận P/F/U có thể thay đổi. Backlog snapshot mới cần lưu revision; không sửa ngược số “confirmed” cũ mà không có audit.

### 4.6. Phạm vi đã giảm tác động vẫn phải tiếp tục xử lý

Một lỗi invalid code đã được quarantine nên `published_bad_count=0`; producer vẫn gửi lỗi vào source. Backlog có thể chuyển `MITIGATED`, giảm exposure hiện tại, nhưng **source defect vẫn còn**, quarantine có thể làm thiếu dữ liệu doanh nghiệp và tồn đọng reprocess. Closure cần root fix hoặc waiver được phê duyệt với residual risk.

## 5. Severity, urgency, priority và SLA không phải một thứ

### 5.1. Định nghĩa vận hành

- **Severity (mức nghiêm trọng):** mức tác động hiện tại/đã xác minh đến kinh doanh, người dùng, compliance hoặc tính toàn vẹn. Không tự thay đổi chỉ vì việc sửa đã bị trì hoãn.
- **Urgency (độ khẩn cấp):** thời gian còn lại trước hạn, tốc độ lan truyền, cửa sổ publish hoặc thời điểm business cần kết quả.
- **Priority (thứ tự xử lý):** quyết định phân bổ nguồn lực **hiện tại** dựa trên severity/impact, urgency, exposure, evidence, hard gates và dependencies.
- **SLA/SLO:** cam kết/mục tiêu theo scope, start/end events và policy version cụ thể.
- **OLA:** trách nhiệm giữa các nhóm phụ thuộc như producer, reference, DQ evaluator và consumer.

Một issue severity thấp nhưng đã quá hạn lâu cần escalation, không tự trở thành severity cao nhất nếu business impact không đổi. Ngược lại, một issue có impact nghiêm trọng có thể cần **P0 containment** dù mới phát hiện và chưa overdue.

### 5.2. Quy tắc chặn bắt buộc (hard gates)

Một chính sách có thể quy định **P0** cho sai lệch thanh toán đã được verified, đang ảnh hưởng dữ liệu phát hành và chưa có containment; hoặc mandatory security/privacy condition đã chứng minh vi phạm. **Không dùng điểm tổng hợp để hạ các trường hợp thuộc hard gate**.

Với **lỗi bộ kiểm bắt buộc không có decision** sát deadline, có thể route **P1_MEASUREMENT**: lập tức khôi phục measurement và chặn publish theo policy, nhưng **không gọi đó là confirmed data FAIL**. Với ảnh hưởng còn PARTIAL nhưng impact/urgency lớn, route **P1_TRIAGE**: điều tra/chặn rủi ro trước khi chốt severity dữ liệu.

### 5.3. Hạn theo từng mốc

| Mốc | Khi nào bắt đầu / kết thúc | Chủ sở hữu thường gặp |
| --- | --- | --- |
| Time to acknowledge | Detected → human ACK. | On-call. |
| Time to confirm impact | Detected → evidence-confirmed issue. | Steward/source/truth owner. |
| Time to contain | Confirmed → mitigation; hoặc detected→precautionary hold theo policy. | Platform/on-call. |
| Time to source fix | Confirmed → corrected source revision. | Producer/transform owner. |
| Time to verified resolution | Confirmed → revalidation có proof trên affected scope. | DQ owner. |
| Time to consumer recovery | Onset/confirmed → required consumers applied đúng. | Downstream owners. |
| Time to prevention | RCA approved → regression guard deployed. | Root-cause code owner. |

Không dùng một ngày `due_at` mơ hồ nếu nó chỉ là deadline **triage** nhưng dashboard lại diễn giải là hạn **source fix**. Bài sẽ dùng `response_due_at` làm hạn **hành động kế tiếp**, đồng thời giải thích cách mở rộng thành từng action có deadline.

## 6. Thiết kế thang điểm tác động và chính sách ưu tiên

### 6.1. Thang điểm là công cụ xếp hàng, không phải xác suất thống kê

Một chính sách mẫu dùng bốn biến từ 0 đến 4:

| Biến | Trọng số | Ý nghĩa 0 | Ý nghĩa 4 |
| --- | ---: | --- | --- |
| `I — business_impact_band` | 5 | Không tìm thấy tác động đáng kể trong verified scope. | Sản phẩm rất quan trọng, hậu quả tài chính/nghiệp vụ trọng yếu. |
| `R — reach_band` | 3 | Rất hẹp hoặc chưa có consumer exposure. | Nhiều data products/required consumers hoặc scope rộng. |
| `U — urgency_band` | 2 | Không có hạn gần theo policy. | Sát/quá deadline hoặc đang lan nhanh. |
| `Q — recurrence_band` | 1 | Chưa thấy tái phát trong evidence. | Cơ chế lặp thường xuyên hoặc fix cũ không bền. |

\[
\mathrm{score}=5I+3R+2U+Q
\]

Với `I,R,U,Q ∈ {0,1,2,3,4}`, điểm nằm trong **0–44**. Các phép cộng này chỉ tạo một **heuristic thứ tự ưu tiên**. Chúng không phải tiền thiệt hại, không phải xác suất sự cố và không cho phép cộng các nguồn đánh giá tùy ý. Mọi band cần rubric được business owner phê duyệt và version hóa.

### 6.2. Ví dụ rubric impact (I)

| Điểm | Mô tả minh họa |
| ---: | --- |
| 0 | Không phát hiện ảnh hưởng thực tế trong scope đã xác minh; vẫn có thể cần điều tra nếu evidence thiếu. |
| 1 | Dataset thử nghiệm/ít quan trọng; lỗi đã chặn và chưa có deadline kinh doanh gần. |
| 2 | Chức năng nội bộ có workaround, ảnh hưởng giới hạn. |
| 3 | Data product quan trọng, độ tin cậy báo cáo/khả năng ra quyết định giảm đáng kể. |
| 4 | Tính toàn vẹn thanh toán/đối soát hoặc sản phẩm thiết yếu đang bị ảnh hưởng nghiêm trọng. |

Không tự suy `I=4` chỉ từ một tên cột như `amount`; cần **business-criticality catalog, confirmed impact, consumer usage và chính sách chấp nhận rủi ro**. Một kết quả chưa đủ evidence có thể sử dụng impact *ước tính bảo thủ để quyết định triage*, nhưng phải ghi `evidence_state=PARTIAL`.

### 6.3. Reach và bằng chứng có thể không cùng độ tin cậy

`R` thể hiện phạm vi tiếp xúc/lan truyền theo thang đã duyệt. Với verified consumers đã áp generation sai có thể ghi `reach_basis=VERIFIED`; với lineage chỉ cho thấy đường đi khả dĩ, ghi `reach_basis=ESTIMATED`. Một `R=3` dựa trên estimation **không được hiển thị thành 3 confirmed affected consumers**. Điểm có thể phục vụ hành động phòng ngừa, trong khi dashboard vẫn giữ confirmed/potential/unknown counts riêng.

### 6.4. Quy tắc ưu tiên có thứ tự chặn

Đánh giá theo thứ tự sau:

1. **P0 — Verified hard gate:** vấn đề đã xác minh thuộc điều kiện nghiêm trọng phải ngăn tác động ngay, có source/consumer proof tương ứng.
2. **P1_MEASUREMENT:** bộ kiểm bắt buộc không hoạt động/không có result, deadline gần hoặc publish đang bị ảnh hưởng; ưu tiên khôi phục khả năng đánh giá, không gọi data FAIL.
3. **P1_TRIAGE:** evidence còn PARTIAL, impact từ 3 và urgency từ 3 trở lên; ưu tiên xác minh/containment có điều kiện.
4. **P1:** điểm từ 36 trở lên.
5. **P2:** điểm từ 24 đến 35.
6. **P3:** điểm dưới 24.

Quy tắc là **policy ví dụ**. Trong triển khai thực tế, các ngưỡng phải được kiểm thử trên incidents lịch sử và business truth; không đặt chúng thành “chuẩn ngành”. Một issue `P1_TRIAGE` có thể giảm/đổi loại khi evidence xác nhận không có impact, nhưng không xóa lịch sử cảnh báo/hold đã xảy ra.

### 6.5. Bảy issue minh họa với điểm kiểm được

| ID / vấn đề | I | R | U | Q | Điểm | Kết quả |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| ISS-101 — Sai tổng thanh toán verified, chưa chặn ảnh hưởng | 4 | 4 | 4 | 2 | 42 | **P0** — hard gate verified. |
| ISS-102 — Thiếu partition orders sau verified cutoff | 4 | 3 | 4 | 1 | 38 | **P1**. |
| ISS-103 — Reference khách hàng chưa chốt, scope ước tính | 3 | 2 | 3 | 2 | 29 | **P1_TRIAGE** — evidence PARTIAL. |
| ISS-104 — Một mart áp lặp logical effect sau replay | 3 | 2 | 2 | 3 | 28 | **P2**. |
| ISS-105 — Mã trạng thái sai ở cohort ít quan trọng | 1 | 1 | 1 | 1 | 11 | **P3**. |
| ISS-106 — Rule bắt buộc timeout, không có trusted decisions | 3 | 3 | 4 | 2 | 34 | **P1_MEASUREMENT**. |
| ISS-107 — Lỗi định dạng cũ đã quarantine, nguồn chưa sửa | 1 | 1 | 0 | 3 | 11 | **P3**, nhưng cần aging review. |

Kiểm số học:

```text
ISS-101: 5*4 + 3*4 + 2*4 + 2 = 42
ISS-102: 5*4 + 3*3 + 2*4 + 1 = 38
ISS-103: 5*3 + 3*2 + 2*3 + 2 = 29
ISS-104: 5*3 + 3*2 + 2*2 + 3 = 28
ISS-105: 5*1 + 3*1 + 2*1 + 1 = 11
ISS-106: 5*3 + 3*3 + 2*4 + 2 = 34
ISS-107: 5*1 + 3*1 + 2*0 + 3 = 11
```

**ISS-103:** điểm 29 được tính với reach **ước tính**, nên việc xử lý ở đây là điều tra/giảm rủi ro, không được nói khách hàng thực sự sai. **ISS-106:** P1_MEASUREMENT là ưu tiên khôi phục kiểm soát; không suy ra mandatory rule sẽ FAIL khi chạy lại. **ISS-107:** độ tồn đọng lớn không bị che chỉ vì điểm tác động thấp; cần aging alert riêng.

### 6.6. Điểm tác động không tự quyết định nhân sự thực hiện

Một issue P0 cần người chặn publish ngay, nhưng source fix có thể phụ thuộc producer. Một P1_MEASUREMENT cần evaluator/on-call, đồng thời một P1_TRIAGE cần reference owner cung cấp snapshot. Backlog phải tách:

```text
priority = risk-based order
next_action = concrete executable step
next_action_owner = responsible team/person
response_due_at = deadline for that next step
blocked_by = dependency or missing proof
closure_condition = verified source + affected consumers
```

Không hạ priority của vấn đề nguy hiểm chỉ vì sửa khó; giữ P0/P1 và chia mitigation, remediation, long-term prevention thành các work items có owner khác nhau.

### 6.7. Thang điểm phải có khả năng chống thao túng

Một issue có thể bị đánh `I=1` nếu người tạo ticket không biết consumer finance đã sử dụng dữ liệu. Không để một người tự chọn scores không evidence mà không review; so với business-criticality catalog, impacted product manifest và historical overrides. Mỗi lần đổi band hoặc threshold cần lưu `reason, approver, old/new value, scoring_policy_version, effective_at`.

## 7. Vòng đời issue và quyền sở hữu công việc

### 7.1. Trạng thái làm việc đề xuất

| State | Ý nghĩa | Chuyển tiếp được phép |
| --- | --- | --- |
| `NEW` | Signal/observations được gom thành issue sơ bộ. | TRIAGED, WAITING_EVIDENCE, FALSE_ALARM_DISMISSED. |
| `TRIAGED` | Có phạm vi sơ bộ, owner/priority và bước tiếp. | IN_PROGRESS, WAITING_EVIDENCE. |
| `WAITING_EVIDENCE` | Thiếu manifest/reference/truth/consumer receipt. | TRIAGED, IN_PROGRESS khi có proof. |
| `IN_PROGRESS` | Đang containment/sửa nguồn/khôi phục evaluator. | MITIGATED, VERIFYING, WAITING_EVIDENCE. |
| `MITIGATED` | Đã giảm exposure, nguồn hoặc lịch sử vẫn có thể sai. | IN_PROGRESS, VERIFYING. |
| `VERIFYING` | Có candidate fix, đang kiểm full expected scope. | VERIFIED_RESOLVED hoặc quay lại IN_PROGRESS. |
| `VERIFIED_RESOLVED` | DQ/measurement và required consumer recovery đã được xác minh theo closure policy. | CLOSED hoặc REOPENED. |
| `RISK_ACCEPTED` | Business owner chấp nhận residual risk có hạn và kiểm soát. | Review lại, reopen, hoặc đóng theo governance. |
| `CLOSED` | Hồ sơ đã được duyệt, RCA/metrics lưu lịch sử. | REOPENED khi có recurrence. |
| `REOPENED` | Lỗi tái phát hoặc fix không bền. | TRIAGED/IN_PROGRESS với episode mới. |

Trạng thái `FALSE_ALARM_DISMISSED` áp cho alert/issue được kiểm đúng là báo sai, có evidence/reviewer. Không gán false alarm là “DQ issue đã khắc phục trong 0 phút”. Nếu có sự kiện source vẫn sai nhưng có waiver, nên dùng **RISK_ACCEPTED** và giữ outcome FAIL gốc, không tự chuyển PASS.

### 7.2. Các cờ chặn không nên ép thành trạng thái tuần tự

Một issue `IN_PROGRESS` có thể đang **blocked** vì reference chưa ready nhưng producer vẫn có thể sửa một phần độc lập. Lưu `blocker_reason, blocker_owner, next_check_at, blocked_since` riêng. Đừng để việc chuyển `WAITING_EVIDENCE` mỗi lần retry reset `first_detected_at` hoặc thời hạn SLA.

### 7.3. Append-only lịch sử trạng thái

```text
ISS-102 09:00 NEW
ISS-102 09:08 TRIAGED (source manifest verified)
ISS-102 09:15 IN_PROGRESS (producer replay)
ISS-102 09:30 MITIGATED (publish blocked)
ISS-102 10:20 VERIFYING (partition arrived)
ISS-102 10:28 VERIFIED_RESOLVED (key set/rechecks/consumers)
ISS-102 11:05 CLOSED (RCA and approval)
```

Đây là một **timeline ví dụ thay thế** để minh họa lifecycle, không đồng thời là fixture backlog tại `12:00` của các mục SQL (ở đó ISS-102 vẫn TRIAGED). Một lần cập nhật thực tế phải ghi transition mới, actor/evidence/version; không overwrite trạng thái cũ và làm mất thời gian chờ/sửa.

### 7.4. Một issue có nhiều hành động phụ thuộc

```mermaid
flowchart LR
    I["ISS-101 payment mismatch"] --> A["Contain: hold affected publication"]
    I --> B["Producer correction"]
    I --> C["DQ rule and gate hardening"]
    B --> D["Reprocess affected windows"]
    C --> D
    D --> E["Source / mart reconciliation"]
    E --> F["Consumer applied-version proof"]
    F --> G["Verified resolve + RCA"]
```

Khi hành động containment hoàn tất, issue vẫn có thể `MITIGATED` chứ chưa resolved. Không tạo nhiều “issues giả” để một issue chính nhìn nhẹ đi; có thể theo dõi tasks/action IDs dưới issue và gắn dependencies/owners.

### 7.5. Owner chính và owner từng hành động

| Vai trò | Quyền và trách nhiệm |
| --- | --- |
| Issue accountable owner | Đảm bảo người xử lý, deadline, evidence, follow-up và closure; không nhất thiết tự sửa code. |
| Data producer owner | Source semantic contract, source repair và manifests. |
| DQ steward/rule owner | Business applicability, quality rules, threshold, waiver và decision evidence. |
| Platform/evaluator owner | Pipeline, worker timeout, source/retry monitoring, re-evaluation. |
| Reference owner | Snapshot, CDC completeness, valid-time, U recheck. |
| Consumer owner | Applied version, materialized aggregates, replay/reconciliation. |
| Business risk approver | Hard-gate override, risk acceptance và policy exception trong phạm vi được ủy quyền. |

Một backlog item thiếu owner hoặc owner không còn trong tổ chức phải được **escalate**, không để trôi khỏi báo cáo vì status “waiting for assignment”.

### 7.6. Quản trị reopen và merge/split

Sau verified resolution, cùng root cause có thể xuất hiện ở source window khác. Theo chính sách, issue có thể `REOPENED` hoặc mở issue mới liên kết `recurrence_of`. Cần lưu `first_detected_at, last_reopened_at, reopening_reason, evidence_ref`, và thống kê recurrence không bị làm đẹp bằng cách đổi ID.

Nếu hai issues được merge, giữ old IDs là alias có audit; nếu split vì hai root causes, phân bổ impacted scope để tránh double count cả số issues lẫn affected records.

## 8. Quản trị tuổi tồn đọng, deadline và work-in-progress

### 8.1. Tuổi vấn đề không phải thời gian làm việc thực

Tại cutoff `2026-12-10 12:00:00+07`:

\[
\mathrm{issue\_age}=t_{\mathrm{cutoff}}-t_{\mathrm{first\_detected}}
\]

**ISS-101** tạo 08:50 → 3 giờ 10 phút; **ISS-107** tạo 01/11/2026 09:00 → 39 ngày 3 giờ. Tuổi tồn tại giúp thấy nợ chất lượng, nhưng không tự cho biết thời gian engineer xử lý thực. Theo dõi thêm `work_started_at, active_work_duration, blocked_duration, time_waiting_reference` nếu cần phân tích năng suất/phụ thuộc.

### 8.2. Hạn response khác hạn verified resolution

Trong fixture, `response_due_at` là hạn **chủ động hành động kế tiếp** theo policy. Ví dụ ISS-101 cần triage/containment trước 10:30. Nó không tự có nghĩa tất cả source/consumer đã sửa xong lúc 10:30. Một hệ thật nên ghi deadline theo từng `action_type`:

```text
ack_due_at
confirmation_due_at
containment_due_at
source_fix_due_at
verification_due_at
consumer_recovery_due_at
waiver_review_due_at
```

Nếu chỉ lưu một hạn chung, dashboard có thể báo “quá SLA sửa dữ liệu” dù thực tế đó là hạn ACK. Ghi `deadline_policy_version` và event bắt đầu/kết thúc của từng SLI.

### 8.3. Aging buckets và escalation

Một chính sách minh họa:

| Tuổi chưa resolved | Cách theo dõi |
| --- | --- |
| Dưới 24 giờ | Mới; theo SLA/priority thông thường. |
| 1–7 ngày | Yêu cầu owner cập nhật tiến độ/hạn xử lý. |
| 7–30 ngày | Review trong backlog planning, xác định blocker/root cause. |
| Trên 30 ngày | Escalate governance review/waiver expiry hoặc quyết định chia nhỏ. |

Không dùng tuổi trên 30 ngày để tự đánh mọi issue thành P0. Một P3 tồn lâu cần **review và quyết định minh bạch**, trong khi P0 mới phải xử lý ngay. Tuổi tồn đọng cũng không được reset khi đổi owner, sửa priority hoặc chuyển status từ WAITING sang IN_PROGRESS.

### 8.4. Cảnh báo “không có dữ liệu mới” khác zero backlog

Nếu ingestion/evaluator/issue collector dừng, bảng issue có thể không phát sinh ticket mới. Đừng hiển thị “0 new issues” như tín hiệu tốt nếu expected source windows hoặc metrics pipeline đã stale. Theo dõi `last_successful_detection_at, expected_check_inventory_count, metric_ingest_lag` và heartbeat độc lập.

### 8.5. WIP và giới hạn năng lực xử lý

Một nhóm có 30 issues cùng `IN_PROGRESS` nhưng không issue nào tới `VERIFYING` có thể đang context-switch quá nhiều. Xem:

- `ready_count`, `in_progress_count`, `blocked_count`, `verifying_count` theo owner.
- `lead_time` từ detected đến verified resolution; `cycle_time` từ bắt đầu làm đến verified.
- `age_of_oldest_open_issue`, số vượt deadline, số không owner.
- Throughput verified resolved theo tuần **kèm reopen/false-closure rate**.
- Độ tin cậy của metrics: unknown impact, missing measurements, evidence availability.

Hạn mức WIP có thể được đặt theo team, nhưng **không được trì hoãn P0/hard gate** chỉ vì queue đang đầy; cần cơ chế escalation/on-call riêng.

### 8.6. Giới hạn của biểu đồ burn-down

Backlog count giảm khi issues được đóng, merge, accepted risk hoặc **ngừng detector**. Một đường đi xuống không tự chứng minh chất lượng tăng. Hiển thị đồng thời **newly detected, newly verified, reopened, merged, waived, outstanding confirmed impact, source defects và measurement coverage**. Khi thay đổi chính sách issue grouping, cần version hóa và restate trend trước khi so sánh.

## 9. PostgreSQL: lược đồ quản trị issue, ảnh hưởng và quyết định ưu tiên

Các câu SQL dưới đây dùng **PostgreSQL** và dữ liệu tổng hợp. Đây là lược đồ huấn luyện, không phải migration đã được audit cho production. Không chạy câu ghi dữ liệu minh họa vào database kinh doanh thực. Tách issue hiện tại, phạm vi impact, observation, action, stage events và priority snapshots để tránh dùng một trường `status` làm toàn bộ sự thật.

### 9.1. Issue registry và thang điểm phiên bản hóa

```sql
CREATE SCHEMA IF NOT EXISTS dq_governance;

CREATE TABLE dq_governance.issues (
    issue_id text PRIMARY KEY,
    issue_kind text NOT NULL CHECK (
        issue_kind IN (
            'CONFIRMED_DATA_DEFECT',
            'REFERENCE_READINESS',
            'MEASUREMENT_GAP'
        )
    ),
    primary_dimension text NOT NULL CHECK (
        primary_dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS',
            'MEASUREMENT'
        )
    ),
    tenant_scope text NOT NULL,
    source_system text NOT NULL,
    data_product text NOT NULL,
    severity text NOT NULL CHECK (
        severity IN ('S1','S2','S3','S4')
    ),
    work_state text NOT NULL CHECK (
        work_state IN (
            'NEW','TRIAGED','WAITING_EVIDENCE',
            'IN_PROGRESS','MITIGATED','VERIFYING',
            'VERIFIED_RESOLVED','RISK_ACCEPTED',
            'CLOSED','REOPENED'
        )
    ),
    evidence_state text NOT NULL CHECK (
        evidence_state IN (
            'VERIFIED','PARTIAL','UNVERIFIED'
        )
    ),
    reach_basis text NOT NULL CHECK (
        reach_basis IN ('VERIFIED','ESTIMATED')
    ),
    impact_band smallint NOT NULL
        CHECK (impact_band BETWEEN 0 AND 4),
    reach_band smallint NOT NULL
        CHECK (reach_band BETWEEN 0 AND 4),
    urgency_band smallint NOT NULL
        CHECK (urgency_band BETWEEN 0 AND 4),
    recurrence_band smallint NOT NULL
        CHECK (recurrence_band BETWEEN 0 AND 4),
    verified_hard_gate boolean NOT NULL DEFAULT false,
    critical_measurement_gap boolean NOT NULL DEFAULT false,
    accountable_team text,
    first_detected_at timestamptz NOT NULL,
    response_due_at timestamptz NOT NULL,
    scoring_policy_version text NOT NULL,
    grouping_policy_version text NOT NULL,
    source_snapshot_ref text,
    last_reviewed_at timestamptz,
    created_at timestamptz NOT NULL,
    CHECK (
        NOT verified_hard_gate
        OR evidence_state = 'VERIFIED'
    ),
    CHECK (
        NOT critical_measurement_gap
        OR issue_kind = 'MEASUREMENT_GAP'
    )
);
```

`verified_hard_gate=true` cần **verified evidence và policy approval** ngoài constraint SQL. Cột này không phải “đánh dấu true vì muốn được ưu tiên”. `issue_kind=MEASUREMENT_GAP` mô tả tình trạng hệ đo, không khẳng định dữ liệu thực có lỗi; `evidence_state=VERIFIED` ở loại này nghĩa đã xác nhận **hệ đo không tạo trusted result**.

### 9.2. Impact scope giữ numerator/denominator và uncertainty

```sql
CREATE TABLE dq_governance.issue_impact_scope (
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    scope_id text NOT NULL,
    source_window text NOT NULL,
    data_product text NOT NULL,
    source_manifest_ref text,
    truth_snapshot_ref text,
    expected_logical_events bigint
        CHECK (expected_logical_events >= 0),
    independently_assessed_events bigint
        CHECK (independently_assessed_events >= 0),
    confirmed_bad_events bigint
        CHECK (confirmed_bad_events >= 0),
    confirmed_missing_source_events bigint
        CHECK (confirmed_missing_source_events >= 0),
    potentially_affected_events bigint
        CHECK (potentially_affected_events >= 0),
    unassessable_events bigint
        CHECK (unassessable_events >= 0),
    quarantined_events bigint
        CHECK (quarantined_events >= 0),
    confirmed_amount_discrepancy_vnd numeric(22,0),
    consumer_generation text,
    impact_evidence_ref text NOT NULL,
    impact_snapshot_version text NOT NULL,
    PRIMARY KEY (issue_id, scope_id)
);
```

Một count `confirmed_missing_source_events` là **độ đầy đủ nguồn**, khác `confirmed_bad_events` ở lớp kiểm record đã nhận. `potentially_affected_events` và `unassessable_events` có thể là **cùng cohort** và không được cộng với nhau để suy tổng số lỗi. Nếu một issue ảnh hưởng nhiều products, cùng logical event có thể xuất hiện trong nhiều scope; không sum mọi `confirmed_bad_events` xuyên products thành “số bản ghi lỗi duy nhất” nếu không có dedup.

### 9.3. Observation/evidence: nhiều signals gắn một issue

```sql
CREATE TABLE dq_governance.issue_observations (
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    observation_id text NOT NULL,
    observation_type text NOT NULL,
    source_run_id text NOT NULL,
    rule_id text,
    rule_version text,
    result_outcome text,
    execution_state text NOT NULL,
    evidence_ref text NOT NULL,
    occurred_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    PRIMARY KEY (issue_id, observation_id)
);
```

Một issue có thể nối hàng trăm cảnh báo và rule instances. Để tránh thổi phồng issue count, giữ `observation_id` riêng, có correlation/dedup. Một observation `MISSING_RESULT` có thể có `result_outcome=NULL` và `execution_state='TIMEOUT'`; không gán outcome FAIL chỉ vì timeout.

### 9.4. Remediation actions có chủ sở hữu và deadline riêng

```sql
CREATE TABLE dq_governance.issue_actions (
    action_id text PRIMARY KEY,
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    action_type text NOT NULL,
    owner_team text NOT NULL,
    action_state text NOT NULL CHECK (
        action_state IN (
            'TODO','IN_PROGRESS','BLOCKED',
            'VERIFYING','VERIFIED_DONE','CANCELLED'
        )
    ),
    depends_on_action_id text
        REFERENCES dq_governance.issue_actions(action_id),
    deadline_at timestamptz NOT NULL,
    evidence_ref text,
    completed_at timestamptz,
    CHECK (
        action_state <> 'VERIFIED_DONE'
        OR (completed_at IS NOT NULL AND evidence_ref IS NOT NULL)
    )
);
```

Những `action_type` như `CONTAIN, RESTORE_REFERENCE, REPROCESS, REVALIDATE, CONSUMER_RECONCILE, PREVENT_RECURRENCE` có thời hạn riêng. Constraint chưa kiểm toàn bộ dependency DAG, người phê duyệt và proof integrity; production cần state machine và transactional guards.

### 9.5. Lịch sử trạng thái append-only

```sql
CREATE TABLE dq_governance.issue_state_events (
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    event_seq bigint NOT NULL CHECK (event_seq >= 1),
    transition_id text NOT NULL UNIQUE,
    from_state text,
    to_state text NOT NULL,
    occurred_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    actor_team text NOT NULL,
    reason_code text NOT NULL,
    evidence_ref text,
    PRIMARY KEY (issue_id, event_seq)
);
```

`issues.work_state` là projection hiện tại. Event ledger phải giữ nguyên old/new state, không bị sửa/xóa mỗi lần reopen hoặc đổi owner. Với event đến sai thứ tự, cần `event_seq` từ writer có thẩm quyền và correction protocol; không dùng `MAX(recorded_at)` làm causality tự động.

### 9.6. Priority snapshots theo policy và as-of

```sql
CREATE TABLE dq_governance.priority_snapshots (
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    as_of_cutoff timestamptz NOT NULL,
    scoring_policy_version text NOT NULL,
    priority_revision bigint NOT NULL
        CHECK (priority_revision >= 1),
    score integer NOT NULL CHECK (score BETWEEN 0 AND 44),
    priority_code text NOT NULL CHECK (
        priority_code IN (
            'P0','P1','P1_TRIAGE',
            'P1_MEASUREMENT','P2','P3'
        )
    ),
    evidence_state text NOT NULL,
    reach_basis text NOT NULL,
    priority_reason text NOT NULL,
    evaluated_at timestamptz NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        issue_id, as_of_cutoff,
        scoring_policy_version, priority_revision
    )
);
```

Không ghi đè revision 1 bằng revision 2 khi impact thay đổi do source correction/consumer ACK. Một time-series backlog có thể cập nhật trạng thái hiện tại, nhưng audit phải trả lời: **tại sao ISS-103 được đẩy lên P1_TRIAGE vào ngày đó, evidence nào hỗ trợ và ai duyệt?**

### 9.7. Constraints chưa đủ: các kiểm soát ngoài bảng

- Không cho tạo `verified_hard_gate` chỉ dựa input UI tự khai; phải kiểm approval và evidence.
- Không cho người không thuộc owner/risk steward tự sửa `impact_band` hoặc chấp nhận waiver.
- Không đóng issue khi còn mandatory U/M, source gaps hoặc required consumers stale trái closure policy.
- Không cho `response_due_at` bị sửa ngược để xóa overdue; lưu deadline changes có reason/version.
- Không cho retry tạo trùng observation/transition/action.
- Không phát sinh score từ các nguồn thiếu expected scope mà hiển thị như verified.
- Kiểm source manifest signatures/checkpoints, reference truth readiness, provenance, ACL và retention.

## 10. PostgreSQL: fixture bảy vấn đề và phạm vi tác động

### 10.1. Nạp bảy issues

Tất cả thời gian dùng mốc offset `+07`; các con số giả lập. `response_due_at` là hạn **hành động kế tiếp**, không phải nhất thiết hạn verified resolution.

```sql
INSERT INTO dq_governance.issues (
    issue_id,issue_kind,primary_dimension,
    tenant_scope,source_system,data_product,
    severity,work_state,evidence_state,reach_basis,
    impact_band,reach_band,urgency_band,recurrence_band,
    verified_hard_gate,critical_measurement_gap,
    accountable_team,first_detected_at,response_due_at,
    scoring_policy_version,grouping_policy_version,
    source_snapshot_ref,last_reviewed_at,created_at
) VALUES
('ISS-101','CONFIRMED_DATA_DEFECT','ACCURACY',
 'T1','SALES_A','finance_mart',
 'S1','IN_PROGRESS','VERIFIED','VERIFIED',
 4,4,4,2,true,false,'finance-data',
 '2026-12-10 08:50+07','2026-12-10 10:30+07',
 'priority-v1','group-v1','billing-S12',
 '2026-12-10 11:30+07','2026-12-10 08:50+07'),

('ISS-102','CONFIRMED_DATA_DEFECT','COMPLETENESS',
 'T1','SALES_A','orders_curated',
 'S2','TRIAGED','VERIFIED','VERIFIED',
 4,3,4,1,false,false,'sales-ingestion',
 '2026-12-10 09:00+07','2026-12-10 10:15+07',
 'priority-v1','group-v1','manifest-W09',
 '2026-12-10 11:00+07','2026-12-10 09:00+07'),

('ISS-103','REFERENCE_READINESS','CONSISTENCY',
 'T1','CUSTOMER_REGISTRY','customer_enrichment',
 'S2','WAITING_EVIDENCE','PARTIAL','ESTIMATED',
 3,2,3,2,false,false,'customer-registry',
 '2026-12-10 09:10+07','2026-12-10 11:00+07',
 'priority-v1','group-v1','reference-R7',
 '2026-12-10 11:40+07','2026-12-10 09:10+07'),

('ISS-104','CONFIRMED_DATA_DEFECT','UNIQUENESS',
 'T1','SALES_A','revenue_mart',
 'S2','IN_PROGRESS','VERIFIED','VERIFIED',
 3,2,2,3,false,false,'revenue-platform',
 '2026-12-10 09:20+07','2026-12-10 14:00+07',
 'priority-v1','group-v1','replay-R1',
 '2026-12-10 11:45+07','2026-12-10 09:20+07'),

('ISS-105','CONFIRMED_DATA_DEFECT','VALIDITY',
 'T1','CRM_A','marketing_lookup',
 'S3','TRIAGED','VERIFIED','VERIFIED',
 1,1,1,1,false,false,'crm-steward',
 '2026-12-10 10:00+07','2026-12-12 12:00+07',
 'priority-v1','group-v1','crm-C1',
 '2026-12-10 11:20+07','2026-12-10 10:00+07'),

('ISS-106','MEASUREMENT_GAP','MEASUREMENT',
 'T1','SALES_A','orders_curated',
 'S2','IN_PROGRESS','VERIFIED','ESTIMATED',
 3,3,4,2,false,true,'dq-platform',
 '2026-12-10 09:30+07','2026-12-10 10:00+07',
 'priority-v1','group-v1','rule-run-R8',
 '2026-12-10 11:50+07','2026-12-10 09:30+07'),

('ISS-107','CONFIRMED_DATA_DEFECT','VALIDITY',
 'T1','LEGACY_A','legacy_orders_staging',
 'S3','MITIGATED','VERIFIED','VERIFIED',
 1,1,0,3,false,false,'legacy-ingestion',
 '2026-11-01 09:00+07','2026-12-31 17:00+07',
 'priority-v1','group-v1','legacy-L4',
 '2026-12-01 10:00+07','2026-11-01 09:00+07');
```

**ISS-106 VERIFIED** nghĩa monitor đã chứng minh rule bắt buộc không ra trusted result; **không** có kết luận records PASS/FAIL. **ISS-103 PARTIAL** và `reach_basis=ESTIMATED`, điểm triage không được trình bày là sai dữ liệu confirmed. **ISS-107 MITIGATED** nhưng còn mở để sửa nguồn và đánh giá aging.

### 10.2. Nạp impact scope không trộn các số đếm khác grain

```sql
INSERT INTO dq_governance.issue_impact_scope (
    issue_id,scope_id,source_window,data_product,
    source_manifest_ref,truth_snapshot_ref,
    expected_logical_events,independently_assessed_events,
    confirmed_bad_events,confirmed_missing_source_events,
    potentially_affected_events,unassessable_events,
    quarantined_events,confirmed_amount_discrepancy_vnd,
    consumer_generation,impact_evidence_ref,
    impact_snapshot_version
) VALUES
('ISS-101','finance-W09','W09','finance_mart',
 'manifest-S12','billing-B9',
 1000,1000,200,0,0,0,0,2500000,
 'M12','restricted-impact-101','impact-v1'),

('ISS-102','orders-W09','W09','orders_curated',
 'manifest-W09',NULL,
 1000,920,NULL,80,80,80,0,NULL,
 'G11','restricted-impact-102','impact-v1'),

('ISS-103','registry-W09','W09','customer_enrichment',
 'registry-R7',NULL,
 5000,0,NULL,NULL,5000,5000,0,NULL,
 NULL,'restricted-impact-103','impact-v1'),

('ISS-104','revenue-W09','W09','revenue_mart',
 'manifest-S12','billing-B9',
 500,500,1,0,0,0,0,100000,
 'M12','restricted-impact-104','impact-v1'),

('ISS-105','crm-W09','W09','marketing_lookup',
 'manifest-C1','crm-codes-C2',
 200,200,12,0,0,0,12,NULL,
 'C2','restricted-impact-105','impact-v1'),

('ISS-106','dq-W09','W09','orders_curated',
 'manifest-W09',NULL,
 3000,0,NULL,NULL,3000,3000,0,NULL,
 NULL,'restricted-impact-106','impact-v1'),

('ISS-107','legacy-W44','W44','legacy_orders_staging',
 'manifest-L4','legacy-codebook-L3',
 600,600,20,0,0,0,20,NULL,
 'L4','restricted-impact-107','impact-v1');
```

ISS-102 có 80 missing expected source logical events; **80 không tự là 80 record validity FAIL**. Ở ISS-104, `confirmed_bad_events=1` biểu diễn *một logical event có consumer effect sai*, không phải 1 raw delivery hay một rule instance. ISS-103/106 có `confirmed_bad_events=NULL`, nghĩa **chưa có kết luận data bad**, không phải 0. Hai tập `potentially_affected_events` và `unassessable_events` có thể cùng 5.000/3.000 records; chúng là **các cách nhìn khác nhau của cùng population**.

### 10.3. Observations và nguyên nhân chưa khẳng định

```sql
INSERT INTO dq_governance.issue_observations (
    issue_id,observation_id,observation_type,
    source_run_id,rule_id,rule_version,result_outcome,
    execution_state,evidence_ref,occurred_at,recorded_at
) VALUES
('ISS-101','OBS-101','TRUTH_RECONCILIATION',
 'R09','AMOUNT_MATCHES_BILLING','v3','FAIL',
 'SUCCEEDED','restricted-proof-101',
 '2026-12-10 08:50+07','2026-12-10 08:51+07'),
('ISS-102','OBS-102','SOURCE_MANIFEST_GAP',
 'R09','SOURCE_WINDOW_COMPLETE','v2','FAIL',
 'SUCCEEDED','restricted-proof-102',
 '2026-12-10 09:00+07','2026-12-10 09:01+07'),
('ISS-103','OBS-103','REFERENCE_NOT_READY',
 'R09','CUSTOMER_EXISTS','v4','INSUFFICIENT_DATA',
 'SUCCEEDED','restricted-proof-103',
 '2026-12-10 09:10+07','2026-12-10 09:11+07'),
('ISS-104','OBS-104','DUPLICATE_CONSUMER_EFFECT',
 'R09','BUSINESS_EFFECT_UNIQUE','v2','FAIL',
 'SUCCEEDED','restricted-proof-104',
 '2026-12-10 09:20+07','2026-12-10 09:21+07'),
('ISS-105','OBS-105','CODE_DOMAIN_VIOLATION',
 'R09','STATUS_CODE_VALID','v5','FAIL',
 'SUCCEEDED','restricted-proof-105',
 '2026-12-10 10:00+07','2026-12-10 10:01+07'),
('ISS-106','OBS-106','RULE_EXECUTION_TIMEOUT',
 'R09','MANDATORY_ORDER_RULE','v6',NULL,
 'TIMEOUT','restricted-timeout-106',
 '2026-12-10 09:30+07','2026-12-10 09:31+07'),
('ISS-107','OBS-107','SOURCE_FORMAT_DEFECT',
 'R44','LEGACY_FORMAT_VALID','v3','FAIL',
 'SUCCEEDED','restricted-proof-107',
 '2026-11-01 09:00+07','2026-11-01 09:01+07');
```

`OBS-106` có `execution_state=TIMEOUT` và `result_outcome=NULL`, vì **MISSING_RESULT không phải quality outcome trả về từ rule**. ISS-103 có U đã chạy xong; cần recheck khi reference đủ. Chỉ có một observation mỗi issue trong fixture; production giữ nhiều observations theo window/version nhưng không tạo trùng issues.

### 10.4. Status ledger và action mẫu

```sql
INSERT INTO dq_governance.issue_state_events (
    issue_id,event_seq,transition_id,from_state,to_state,
    occurred_at,recorded_at,actor_team,reason_code,evidence_ref
)
SELECT
    issue_id,1,'INITIAL-'||issue_id,
    NULL,work_state,
    created_at,created_at,
    COALESCE(accountable_team,'unassigned'),
    'FIXTURE_INITIAL_STATE',
    'restricted-state-'||issue_id
FROM dq_governance.issues;

INSERT INTO dq_governance.issue_actions (
    action_id,issue_id,action_type,owner_team,action_state,
    depends_on_action_id,deadline_at,evidence_ref,completed_at
) VALUES
('ACT-101A','ISS-101','CONTAIN_PUBLICATION','finance-data',
 'IN_PROGRESS',NULL,'2026-12-10 10:30+07',NULL,NULL),
('ACT-102A','ISS-102','REPLAY_SOURCE_PARTITION','sales-ingestion',
 'TODO',NULL,'2026-12-10 10:15+07',NULL,NULL),
('ACT-103A','ISS-103','SEAL_REFERENCE_SNAPSHOT','customer-registry',
 'BLOCKED',NULL,'2026-12-10 11:00+07',NULL,NULL),
('ACT-104A','ISS-104','ADD_CONSUMER_IDEMPOTENCY','revenue-platform',
 'IN_PROGRESS',NULL,'2026-12-10 14:00+07',NULL,NULL),
('ACT-105A','ISS-105','CORRECT_CODE_LIST','crm-steward',
 'TODO',NULL,'2026-12-12 12:00+07',NULL,NULL),
('ACT-106A','ISS-106','RESTORE_RULE_EVALUATION','dq-platform',
 'IN_PROGRESS',NULL,'2026-12-10 10:00+07',NULL,NULL),
('ACT-107A','ISS-107','CORRECT_LEGACY_SOURCE','legacy-ingestion',
 'TODO',NULL,'2026-12-31 17:00+07',NULL,NULL);
```

Ở đây `issues.work_state` là current state tại fixture cutoff; status ledger chỉ có initial events để người học thấy structure. Production phải append **tất cả** transitions/historical owner changes từ lúc detected và chọn authoritative projection, không coi một row initial là đủ để tính lead/cycle time.

## 11. PostgreSQL: tính ưu tiên minh bạch và sắp xếp công việc

### 11.1. Một query với hard gates và nhãn điều tra

```sql
WITH scored AS (
    SELECT
        i.*,
        (
            5 * impact_band
          + 3 * reach_band
          + 2 * urgency_band
          + recurrence_band
        )::integer AS impact_score
    FROM dq_governance.issues AS i
    WHERE work_state NOT IN (
        'CLOSED','VERIFIED_RESOLVED'
    )
),
prioritized AS (
    SELECT
        s.*,
        CASE
          WHEN verified_hard_gate
            THEN 'P0'
          WHEN critical_measurement_gap
            THEN 'P1_MEASUREMENT'
          WHEN evidence_state <> 'VERIFIED'
           AND impact_band >= 3
           AND urgency_band >= 3
            THEN 'P1_TRIAGE'
          WHEN impact_score >= 36
            THEN 'P1'
          WHEN impact_score >= 24
            THEN 'P2'
          ELSE 'P3'
        END AS priority_code,
        CASE
          WHEN verified_hard_gate
            THEN 'VERIFIED_HARD_GATE'
          WHEN critical_measurement_gap
            THEN 'RESTORE_MANDATORY_MEASUREMENT'
          WHEN evidence_state <> 'VERIFIED'
           AND impact_band >= 3
           AND urgency_band >= 3
            THEN 'URGENT_EVIDENCE_TRIAGE'
          WHEN reach_basis = 'ESTIMATED'
            THEN 'SCORED_WITH_ESTIMATED_REACH'
          ELSE 'RISK_BAND_SCORE'
        END AS priority_reason
    FROM scored AS s
)
SELECT
    issue_id, issue_kind, work_state,
    accountable_team, evidence_state, reach_basis,
    impact_band, reach_band, urgency_band,
    recurrence_band, impact_score,
    priority_code, priority_reason,
    response_due_at,
    CASE
      WHEN priority_code = 'P0' THEN 0
      WHEN priority_code IN (
          'P1','P1_TRIAGE','P1_MEASUREMENT'
      ) THEN 1
      WHEN priority_code = 'P2' THEN 2
      ELSE 3
    END AS priority_order
FROM prioritized
ORDER BY
    priority_order,
    response_due_at,
    impact_score DESC,
    issue_id;
```

Kết quả mong đợi theo loại ưu tiên:

| Issue | Điểm | Priority | Lý do |
| --- | ---: | --- | --- |
| ISS-101 | 42 | P0 | Confirmed hard gate, không chờ score cao/thấp. |
| ISS-102 | 38 | P1 | High impact/urgency và source completeness đã xác minh. |
| ISS-103 | 29 | P1_TRIAGE | Chưa có proof dữ liệu sai, nhưng phạm vi tiềm ẩn và hạn gần. |
| ISS-104 | 28 | P2 | Duplicate consumer effect đã xác minh, ảnh hưởng có giới hạn hơn fixture. |
| ISS-105 | 11 | P3 | Cohort nhỏ, được xử lý theo plan/hạn. |
| ISS-106 | 34 | P1_MEASUREMENT | Mandatory evaluator timeout; dữ liệu chưa có verdict. |
| ISS-107 | 11 | P3 | Mitigated nhưng cần aging review/owner follow-up. |

Trong nhóm P1, query sắp theo `response_due_at`: ISS-106 (10:00), ISS-102 (10:15), ISS-103 (11:00). Đây chỉ là thứ tự **gợi ý hành động trong cùng lớp**, không yêu cầu một người xử lý tuần tự trong khi các nhóm có thể làm song song.

### 11.2. Phân biệt **priority** và **work-order**

`P0/P1/P2/P3` là tín hiệu quản trị rủi ro; hàng đợi làm việc còn cần:

- **Blockers:** có làm được ngay không? Ai cung cấp manifest/reference/approval?
- **Next action:** cần contain, triage, sửa nguồn hay revalidate?
- **Dependencies:** hoàn tất fix reference trước khi chạy consumer reconciliation.
- **Capacity/skill:** đúng team sở hữu mới giải quyết được.
- **Age/SLA:** overdue hoặc quá lâu không review phải escalated.
- **Business window:** gần closing/payment cutoff có thể thay đổi mức urgency.

Không làm sai ưu tiên rủi ro chỉ vì chưa có người rảnh; nếu P0 blocked, hệ cần điều phối lên owner/incident commander, không hạ thành P3 “vì chưa sửa được”.

### 11.3. Tính tuổi và overdue tại cutoff tái lập được

```sql
WITH ref AS (
    SELECT
      '2026-12-10 12:00:00+07'::timestamptz
        AS report_cutoff
)
SELECT
    i.issue_id, i.work_state,
    i.first_detected_at,
    i.response_due_at,
    ROUND(
        EXTRACT(
            EPOCH FROM (
                r.report_cutoff - i.first_detected_at
            )
        ) / 60, 2
    ) AS age_minutes,
    i.response_due_at < r.report_cutoff
        AS response_action_overdue,
    CASE
      WHEN i.response_due_at < r.report_cutoff
        THEN ROUND(EXTRACT(
            EPOCH FROM (
                r.report_cutoff - i.response_due_at
            )
        ) / 60, 2)
      ELSE 0
    END AS overdue_minutes
FROM dq_governance.issues AS i
CROSS JOIN ref AS r
WHERE i.work_state NOT IN (
    'CLOSED','VERIFIED_RESOLVED'
)
ORDER BY i.response_due_at;
```

Ở cutoff 12:00, ISS-101 quá hạn **90 phút**, ISS-102 **105 phút**, ISS-103 **60 phút**, ISS-106 **120 phút**. ISS-104/105/107 chưa quá hạn response; ISS-107 vẫn rất lâu ngày nên cần aging review. **Overdue của response action không tự là SLA verified resolution breach**.

### 11.4. Aging buckets: ngày được đo bằng duration, không lấy ngày lịch trừ nhau

```sql
WITH ages AS (
    SELECT
        issue_id, accountable_team, work_state,
        '2026-12-10 12:00+07'::timestamptz
          - first_detected_at AS issue_age
    FROM dq_governance.issues
    WHERE work_state NOT IN (
        'CLOSED','VERIFIED_RESOLVED'
    )
)
SELECT
    issue_id, accountable_team, work_state,
    CASE
      WHEN issue_age < INTERVAL '1 day'
        THEN 'UNDER_1_DAY'
      WHEN issue_age < INTERVAL '7 days'
        THEN 'FROM_1_TO_7_DAYS'
      WHEN issue_age < INTERVAL '30 days'
        THEN 'FROM_7_TO_30_DAYS'
      ELSE 'OVER_30_DAYS'
    END AS age_bucket
FROM ages
ORDER BY issue_id;
```

ISS-107 rơi vào `OVER_30_DAYS`; sáu issues khác ở `UNDER_1_DAY`. Nếu cần **ngày làm việc** thay vì giờ thực, phải dùng lịch làm việc/holiday versioned, không lấy khoảng thời gian `EXTRACT(EPOCH)` rồi gọi là business days.

### 11.5. Bảng điểm snapshot có audit

Để lưu priority, lặp logic `scored/prioritized` với cùng policy, sau đó thêm INSERT. Ví dụ đầy đủ:

```sql
WITH scored AS (
    SELECT
        i.*,
        5*impact_band + 3*reach_band
        + 2*urgency_band + recurrence_band
            AS impact_score
    FROM dq_governance.issues AS i
    WHERE work_state NOT IN (
        'CLOSED','VERIFIED_RESOLVED'
    )
),
classified AS (
    SELECT
        s.*,
        CASE
          WHEN verified_hard_gate THEN 'P0'
          WHEN critical_measurement_gap
            THEN 'P1_MEASUREMENT'
          WHEN evidence_state <> 'VERIFIED'
           AND impact_band >= 3 AND urgency_band >= 3
            THEN 'P1_TRIAGE'
          WHEN impact_score >= 36 THEN 'P1'
          WHEN impact_score >= 24 THEN 'P2'
          ELSE 'P3'
        END AS priority_code
    FROM scored AS s
)
INSERT INTO dq_governance.priority_snapshots (
    issue_id,as_of_cutoff,scoring_policy_version,
    priority_revision,score,priority_code,
    evidence_state,reach_basis,priority_reason,
    evaluated_at,evidence_ref
)
SELECT
    issue_id,
    '2026-12-10 12:00+07'::timestamptz,
    scoring_policy_version,
    1,impact_score,priority_code,
    evidence_state,reach_basis,
    CASE
      WHEN verified_hard_gate
        THEN 'VERIFIED_HARD_GATE'
      WHEN critical_measurement_gap
        THEN 'RESTORE_MANDATORY_MEASUREMENT'
      WHEN evidence_state <> 'VERIFIED'
       AND impact_band >= 3 AND urgency_band >= 3
        THEN 'URGENT_EVIDENCE_TRIAGE'
      WHEN reach_basis='ESTIMATED'
        THEN 'SCORED_WITH_ESTIMATED_REACH'
      ELSE 'RISK_BAND_SCORE'
    END,
    '2026-12-10 12:00+07'::timestamptz,
    'restricted-priority-' || issue_id || '-v1'
FROM classified;
```

Nếu thay band/evidence/owner ở 13:00, ghi **priority_revision=2** với `as_of_cutoff` được xác định đúng theo contract; không overwrite row revision 1. `evidence_ref` trong fixture là locator minh họa, chưa phải proof đã verify. Production cần auditable priority approval và truy vết input snapshots.

### 11.6. Kiểm trùng snapshot và semantic policy

```sql
SELECT
    scoring_policy_version,as_of_cutoff,
    COUNT(*) AS issue_snapshots,
    COUNT(DISTINCT issue_id) AS distinct_issues,
    COUNT(*) FILTER (
        WHERE reach_basis='ESTIMATED'
    ) AS estimates_used
FROM dq_governance.priority_snapshots
GROUP BY scoring_policy_version,as_of_cutoff;
```

Fixture có 7 snapshots revision 1 và hai estimates (`ISS-103`, `ISS-106`). **Hai estimates không phải hai confirmed DQ failures**; chúng ghi rõ điểm phạm vi dựa trên ước lượng phục vụ hành động. Nếu cùng cutoff có revision 2, query cần chọn **latest authoritative revision per issue/cutoff** trước khi đếm; không tính hai snapshots như hai issues.

## 12. PostgreSQL: backlog health, deadline, owner và impact proof

### 12.1. Scorecard tổng theo cutoff

```sql
WITH prioritized AS (
    SELECT DISTINCT ON (
        p.issue_id
    )
        p.issue_id,p.priority_code,p.score
    FROM dq_governance.priority_snapshots AS p
    WHERE p.as_of_cutoff =
      '2026-12-10 12:00+07'::timestamptz
      AND p.scoring_policy_version='priority-v1'
    ORDER BY p.issue_id,p.priority_revision DESC
)
SELECT
    COUNT(*) AS open_issues,
    COUNT(*) FILTER (
        WHERE p.priority_code='P0'
    ) AS p0_issues,
    COUNT(*) FILTER (
        WHERE p.priority_code IN (
            'P1','P1_TRIAGE','P1_MEASUREMENT'
        )
    ) AS p1_class_issues,
    COUNT(*) FILTER (
        WHERE p.priority_code='P2'
    ) AS p2_issues,
    COUNT(*) FILTER (
        WHERE p.priority_code='P3'
    ) AS p3_issues,
    COUNT(*) FILTER (
        WHERE i.response_due_at <
          '2026-12-10 12:00+07'::timestamptz
    ) AS response_overdue_count,
    COUNT(*) FILTER (
        WHERE i.work_state='WAITING_EVIDENCE'
    ) AS waiting_evidence_count,
    COUNT(*) FILTER (
        WHERE i.evidence_state <> 'VERIFIED'
    ) AS partial_or_unverified_count,
    COUNT(*) FILTER (
        WHERE i.issue_kind='MEASUREMENT_GAP'
    ) AS measurement_gap_count,
    COUNT(*) FILTER (
        WHERE i.first_detected_at <
          '2026-11-10 12:00+07'::timestamptz
    ) AS older_than_30_days
FROM dq_governance.issues AS i
JOIN prioritized AS p USING (issue_id)
WHERE i.work_state NOT IN (
    'CLOSED','VERIFIED_RESOLVED'
);
```

Kết quả dự kiến:

```text
open_issues             = 7
p0_issues               = 1
p1_class_issues         = 3
p2_issues               = 1
p3_issues               = 2
response_overdue_count  = 4
waiting_evidence_count  = 1
partial_or_unverified   = 1
measurement_gap_count   = 1
older_than_30_days      = 1
```

Không gọi một **issue_count=7** là “7 sự kiện dữ liệu sai”. Trong đó ISS-103 là reference U, ISS-106 là measurement gap; ISS-102 thiếu source records chứ không phải 80 bản ghi arrival có validity FAIL.

### 12.2. Phân tuyến owner và hành động quá hạn

```sql
SELECT
    a.issue_id, i.accountable_team,
    a.action_id, a.action_type,
    a.owner_team AS action_owner,
    a.action_state, a.deadline_at,
    CASE
      WHEN a.deadline_at <
           '2026-12-10 12:00+07'::timestamptz
       AND a.action_state NOT IN (
           'VERIFIED_DONE','CANCELLED'
       )
        THEN 'ACTION_OVERDUE'
      WHEN a.action_state='BLOCKED'
        THEN 'BLOCKED_NEEDS_ESCALATION'
      ELSE 'NOT_OVERDUE'
    END AS action_alert
FROM dq_governance.issue_actions AS a
JOIN dq_governance.issues AS i
  ON i.issue_id=a.issue_id
ORDER BY a.deadline_at,a.issue_id;
```

ISS-103 đang `BLOCKED` nhưng đã quá deadline nên query hiển thị `ACTION_OVERDUE` trước. Điều này **không có nghĩa blocker biến mất**; dashboard phải đồng thời hiển thị cả `action_state=BLOCKED` và hạn quá. Production có thể phát hai tín hiệu **blocked and overdue** với cùng correlation key để tránh nhiều pager.

### 12.3. Kiểm một issue không có owner hoặc next action

```sql
SELECT
    i.issue_id, i.work_state,
    i.accountable_team,
    COUNT(a.action_id) AS active_action_count,
    CASE
      WHEN i.accountable_team IS NULL
        OR BTRIM(i.accountable_team)=''
        THEN 'MISSING_ACCOUNTABLE_OWNER'
      WHEN COUNT(a.action_id)=0
        THEN 'NO_ACTIVE_ACTION'
      ELSE 'OWNER_AND_ACTION_PRESENT'
    END AS governance_health
FROM dq_governance.issues AS i
LEFT JOIN dq_governance.issue_actions AS a
  ON a.issue_id=i.issue_id
 AND a.action_state NOT IN (
    'VERIFIED_DONE','CANCELLED'
 )
WHERE i.work_state NOT IN (
    'CLOSED','VERIFIED_RESOLVED'
)
GROUP BY i.issue_id,i.work_state,i.accountable_team
ORDER BY i.issue_id;
```

Fixture trả `OWNER_AND_ACTION_PRESENT` cho cả bảy. Nếu data steward tạo issue P0 mà owner/action còn trống, phải escalation ngay; không suy “chắc team khác đang xử lý”.

### 12.4. Tỷ lệ dữ liệu lỗi phải giữ đúng scope và đủ truth

```sql
SELECT
    s.issue_id,s.data_product,s.source_window,
    s.expected_logical_events,
    s.independently_assessed_events,
    s.confirmed_bad_events,
    s.confirmed_missing_source_events,
    s.potentially_affected_events,
    s.unassessable_events,
    CASE
      WHEN s.confirmed_bad_events IS NOT NULL
       AND s.independently_assessed_events > 0
        THEN ROUND(
            s.confirmed_bad_events::numeric
            / s.independently_assessed_events,
            4
        )
    END AS confirmed_bad_share_among_assessed,
    CASE
      WHEN s.expected_logical_events > 0
        THEN ROUND(
            s.independently_assessed_events::numeric
            / s.expected_logical_events,
            4
        )
    END AS assessed_coverage
FROM dq_governance.issue_impact_scope AS s
ORDER BY s.issue_id;
```

Ví dụ ISS-101 có `confirmed_bad_share=200/1000=20%` trên scope đã đánh giá; ISS-105 có `12/200=6%`. ISS-103 và ISS-106 trả **NULL** cho confirmed_bad_share; đó không phải 0% confirmed bad. Với ISS-102, `920/1000=92%` là **assessed coverage minh họa**, còn source completeness cần count expected-versus-arrived (80 missing) từ manifest/receipts chứ không tự coi assessed count luôn bằng arrived count.

### 12.5. Không cộng chồng impact qua các sản phẩm

Một issue có thể có hai rows impact:

```text
issue ISS-X, source logical event E03:
  finance_mart affected count = 1
  customer_analytics affected count = 1

distinct affected logical events = 1
affected data-product instances = 2
```

Muốn tổng affected logical events phải có **row-key level mapping** hoặc bản aggregation dedup theo source key trước khi cộng; bảng scope aggregate ở trên không đủ để lấy union chính xác nếu các tập giao nhau. Nếu chỉ có aggregate per product, nên báo upper bound/overlap unknown thay vì bịa total unique.

### 12.6. Kiểm source không gửi gì và rule không chạy

```sql
-- Pattern: producer/scheduler expected windows must exist
-- independent of observation rows.
WITH expected_source_windows AS (
    SELECT
        'T1'::text AS tenant_id,
        'SALES_A'::text AS source_system,
        'W09'::text AS window_id,
        1000::bigint AS expected_events
),
observed_counts AS (
    SELECT
        'T1'::text AS tenant_id,
        'SALES_A'::text AS source_system,
        'W09'::text AS window_id,
        920::bigint AS arrived_logical_events
)
SELECT
    e.tenant_id,e.source_system,e.window_id,
    e.expected_events,
    COALESCE(o.arrived_logical_events,0) AS arrived,
    e.expected_events
      - COALESCE(o.arrived_logical_events,0) AS missing
FROM expected_source_windows AS e
LEFT JOIN observed_counts AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.window_id=e.window_id;
```

Fixture pattern trả `1000 expected, 920 arrived, 80 missing`. **Chỉ kết luận CONFIRMED missing** nếu manifest/source keyspace đã sealed và verified theo cutoff; nếu chưa, trạng thái U/provisional, không gán nguồn FAIL bừa. Tương tự, expected rule instances phải LEFT JOIN actual decisions để tìm `MISSING_RESULT`; result-only `COUNT(FAIL)=0` không có ý nghĩa khi evaluator chết.

### 12.7. Prioritization có nguy cơ sai khi source evidence hết hạn

Một issue trước đây được đánh `VERIFIED` dựa trên artifact đã expired. Hệ quản trị nên đánh `evidence_accessible=false` hoặc `verification_confidence_degraded`, yêu cầu reverify/reopen theo policy; không tự hạ score xuống 0, cũng không tiếp tục tuyên bố proof có thể tái lập. Retention có thể khác giữa raw PII và audit summary; bảo vệ quyền riêng tư nhưng ghi giới hạn xác minh.

## 13. Dashboard và chỉ số quản trị backlog không đánh lừa người dùng

### 13.1. Một dashboard cần hiển thị nhiều trục

| Nhóm | KPI | Cần đi kèm |
| --- | --- | --- |
| **Tồn đọng** | Open issues, P0/P1/P2/P3, theo owner/work state. | Grouping policy version và độ tin cậy số issue. |
| **Tuổi và SLA** | Overdue response actions, oldest open issue, age buckets. | Loại deadline, timezone, calendar version. |
| **Chất lượng có chứng cứ** | Confirmed FAIL, source completeness, wrong value/duplicate effects. | Logical grain, truth/manifest scope và numerator/denominator. |
| **Phạm vi chưa xác định** | U, MISSING_RESULT, stale evidence, unassessable population. | Loại thiếu chứng cứ, owner và next recheck. |
| **Năng lực xử lý** | New, started, verified resolved, reopened, blocked, cycle/lead times. | Open/censored counts, WIP theo team và policy. |
| **Hậu quả thực tế** | Required consumers exposed, amount discrepancy, breach duration. | Currency, source generation, applied version, proven scope. |
| **Hiệu quả phòng ngừa** | Recurrence, gate escape rate, root fix verified. | Source defect rate và quarantine/reprocess backlog. |
| **Độ tin cậy monitor** | Expected checks/win coverage, metric age, evidence verification backlog. | Heartbeat độc lập, tránh “0 issue vì monitor chết”. |

### 13.2. Minh họa scorecard tại 12:00

| KPI minh họa | Giá trị tại cutoff |
| --- | ---: |
| Vấn đề còn mở | **7** |
| P0 / tổng lớp P1 | **1 / 3** |
| Hành động quá hạn | **4** |
| Evidence còn PARTIAL | **1** |
| Measurement gap đã xác minh | **1** |
| Vấn đề tồn trên 30 ngày | **1** |

Đây là **số liệu mẫu**, không phải dashboard dữ liệu thực. Bảng chi tiết và truy vấn đối soát nằm ở mục 12.1. Chỉ số P0=1, lớp P1=3 **không** có nghĩa bốn issues đều đã xác minh là dữ liệu sai: trong lớp P1 có cả **reference evidence partial** và **measurement gap**.

### 13.3. Pareto theo root cause nhưng không đếm chồng

Một team có thể xếp các nhóm nguyên nhân: source mapping, upstream completeness, reference readiness, evaluator availability, join multiplicity, non-idempotent consumer. Dùng **distinct issues** hoặc **affected logical events** theo grain và root-cause grouping policy, không cộng số alerts/rules/records thành một Pareto hỗn hợp.

Nếu một incident có hai root causes song song, một số biểu đồ có thể đếm issue hai lần theo root causes; phải ghi rõ `multi-label allocation` (phân bổ hoặc không) và không dùng tổng stacked bars đó như tổng issue duy nhất.

### 13.4. Burn-up/burn-down đi kèm chất lượng nguồn

Số backlog cuối kỳ:

\[
B_{\mathrm{end}} = B_{\mathrm{start}}
 + B_{\mathrm{new}}
 + B_{\mathrm{reopened}}
 - B_{\mathrm{verified\_closed}}
 - B_{\mathrm{approved\_transfers}}
\]

Đây là **đẳng thức accounting nếu các luồng được định nghĩa không chồng lặp**; merge/split/waiver cần các dòng điều chỉnh riêng. Không giấu `RISK_ACCEPTED` vào “verified closed” nếu nguồn vẫn sai. Một biểu đồ backlog giảm nhờ đóng issue không evidence hoặc monitor im lặng không phải cải thiện chất lượng.

### 13.5. Giám sát tỷ lệ đến hạn có ý nghĩa

Ví dụ SLA “xác minh và sửa trong 24 giờ sau confirmed” cần **matured cohort**: các issues đã qua hạn quan sát mới được chấm met/breached; issues đang mở nhưng chưa đến hạn là pending. Tránh tỷ lệ đẹp giả khi chỉ lấy issues đã closed để tính mean. Một issue đã đến hạn nhưng chưa resolved phải được tính breach theo deadline policy, không chờ nó đóng.

### 13.6. Cảnh báo ưu tiên và cảnh báo suy giảm phép đo

Các alerts thường hữu ích:

- P0 được xác minh mà chưa có human acknowledgement/containment.
- P1/P1_TRIAGE/P1_MEASUREMENT sắp hoặc đã quá response due.
- Issue không có accountable owner/active action.
- Reference U tồn quá thời hạn chốt snapshot.
- Mandatory rule coverage giảm, result MISSING/STALE tăng.
- Oldest open issue vượt governance aging threshold.
- Số issues reopen cùng root cause tăng.
- Required consumers chưa apply corrected version sau verified data fix.
- Metric ingestion hoặc expected source window pipeline im lặng.

Mỗi alert phải có owner, action/runbook và correlation key; không mở nhiều pager cho cùng root cause chỉ vì issue có ba data dimensions.

### 13.7. Chống chọn mẫu thuận tiện

Một team có thể chỉ mở issues cho alerts lớn, bỏ qua các nguồn chưa được monitor; khi đó backlog ít nhưng **coverage thấp**. Định kỳ đối chiếu:

```text
source/data-product inventory
  -> expected source windows
  -> expected DQ rule instances
  -> actual decisions/monitor coverage
  -> issues/actions created from confirmed defects/gaps
```

Đo **issue discovery coverage** trên source/rule inventory, không chỉ năng suất đóng ticket. Các defects không phát alert cần được tìm từ independent truth review, source reconciliation hoặc consumer feedback.

## 14. Java 17: bộ ưu tiên nhất quán, có hard gate và mốc báo cáo cố định

Đoạn code sử dụng **Java 17 chuẩn**, không đọc/ghi file, không gọi dịch vụ bên ngoài. Nó mô phỏng chính sách `priority-v1` trên đúng bảy issues của PostgreSQL. `Instant` giúp tránh mơ hồ về timezone; `Duration` được tính so với một cutoff cố định để kết quả có thể tái lập.

### 14.1. Chương trình hoàn chỉnh

```java
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class DataQualityBacklogPrioritizer {

    enum Kind {
        CONFIRMED_DATA_DEFECT,
        REFERENCE_READINESS,
        MEASUREMENT_GAP
    }

    enum Evidence {
        VERIFIED, PARTIAL, UNVERIFIED
    }

    enum ReachBasis {
        VERIFIED, ESTIMATED
    }

    enum WorkState {
        NEW, TRIAGED, WAITING_EVIDENCE,
        IN_PROGRESS, MITIGATED, VERIFYING,
        VERIFIED_RESOLVED, RISK_ACCEPTED,
        CLOSED, REOPENED
    }

    enum Priority {
        P0(0),
        P1(1),
        P1_TRIAGE(1),
        P1_MEASUREMENT(1),
        P2(2),
        P3(3);

        private final int rank;
        Priority(int rank) { this.rank = rank; }
        int rank() { return rank; }
    }

    record Issue(
        String id,
        Kind kind,
        Evidence evidence,
        ReachBasis reachBasis,
        int impact,
        int reach,
        int urgency,
        int recurrence,
        boolean verifiedHardGate,
        boolean criticalMeasurementGap,
        String ownerTeam,
        WorkState state,
        Instant firstDetectedAt,
        Instant responseDueAt
    ) {}

    record Decision(
        String issueId,
        Priority priority,
        int score,
        boolean overdue,
        long overdueMinutes,
        boolean over30DaysOld,
        boolean usedEstimatedReach,
        String nextActionCategory,
        Instant responseDueAt
    ) {}

    private static Instant at(String isoWithOffset) {
        return OffsetDateTime.parse(
            isoWithOffset
        ).toInstant();
    }

    private static void validate(
        Issue i, Instant cutoff
    ) {
        if (i == null || i.id() == null
            || i.kind() == null || i.evidence() == null
            || i.reachBasis() == null || i.state() == null
            || i.ownerTeam() == null
            || i.firstDetectedAt() == null
            || i.responseDueAt() == null) {
            throw new IllegalArgumentException(
                "Incomplete issue evidence/ownership"
            );
        }

        int[] bands = {
            i.impact(),i.reach(),
            i.urgency(),i.recurrence()
        };
        for (int value : bands) {
            if (value < 0 || value > 4) {
                throw new IllegalArgumentException(
                    "Band must be within 0..4"
                );
            }
        }
        if (i.verifiedHardGate()
            && i.evidence() != Evidence.VERIFIED) {
            throw new IllegalArgumentException(
                "Unverified issue cannot claim hard gate"
            );
        }
        if (i.criticalMeasurementGap()
            && i.kind() != Kind.MEASUREMENT_GAP) {
            throw new IllegalArgumentException(
                "Measurement override requires measurement issue"
            );
        }
        if (i.firstDetectedAt().isAfter(cutoff)) {
            throw new IllegalArgumentException(
                "Future issue outside report cutoff"
            );
        }
    }

    public static Decision prioritize(
        Issue issue, Instant cutoff
    ) {
        validate(issue,cutoff);

        int score = 5*issue.impact()
                  + 3*issue.reach()
                  + 2*issue.urgency()
                  + issue.recurrence();
        Priority priority;
        String nextAction;

        if (issue.verifiedHardGate()) {
            priority = Priority.P0;
            nextAction = "CONTAIN_AND_ESCALATE";
        } else if (issue.criticalMeasurementGap()) {
            priority = Priority.P1_MEASUREMENT;
            nextAction = "RESTORE_MANDATORY_MEASUREMENT";
        } else if (issue.evidence() != Evidence.VERIFIED
                   && issue.impact() >= 3
                   && issue.urgency() >= 3) {
            priority = Priority.P1_TRIAGE;
            nextAction = "URGENT_EVIDENCE_TRIAGE";
        } else if (score >= 36) {
            priority = Priority.P1;
            nextAction = "HIGH_RISK_REMEDIATION";
        } else if (score >= 24) {
            priority = Priority.P2;
            nextAction = "PLANNED_REMEDIATION";
        } else {
            priority = Priority.P3;
            nextAction = "SCHEDULED_REVIEW_OR_REPAIR";
        }

        boolean overdue =
            issue.responseDueAt().isBefore(cutoff);
        long overdueMinutes = overdue
            ? Duration.between(
                issue.responseDueAt(),cutoff
              ).toMinutes()
            : 0L;

        boolean old = Duration.between(
            issue.firstDetectedAt(),cutoff
        ).compareTo(Duration.ofDays(30)) > 0;

        return new Decision(
            issue.id(), priority, score,
            overdue,overdueMinutes,old,
            issue.reachBasis() == ReachBasis.ESTIMATED,
            nextAction,issue.responseDueAt()
        );
    }

    public static List<Decision> prioritizeAll(
        List<Issue> issues, Instant cutoff
    ) {
        Set<String> keys = new HashSet<>();
        List<Decision> out = new ArrayList<>();
        for (Issue i : issues) {
            if (i == null || i.id() == null) {
                throw new IllegalArgumentException(
                    "Null or invalid issue"
                );
            }
            if (!keys.add(i.id())) {
                throw new IllegalArgumentException(
                    "Duplicate issue ID: " + i.id()
                );
            }
            if (i.state() == WorkState.CLOSED
                || i.state() == WorkState.VERIFIED_RESOLVED) {
                continue;
            }
            out.add(prioritize(i,cutoff));
        }
        out.sort(
            Comparator
              .comparingInt(
                  (Decision d) -> d.priority().rank()
              )
              .thenComparing(Decision::responseDueAt)
              .thenComparing(
                  Comparator.comparingInt(
                      Decision::score
                  ).reversed()
              )
              .thenComparing(Decision::issueId)
        );
        return List.copyOf(out);
    }

    public static void main(String[] args) {
        Instant cutoff = at(
            "2026-12-10T12:00:00+07:00"
        );
        List<Issue> issues = List.of(
            new Issue(
                "ISS-101",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                4,4,4,2,true,false,"finance-data",
                WorkState.IN_PROGRESS,
                at("2026-12-10T08:50:00+07:00"),
                at("2026-12-10T10:30:00+07:00")
            ),
            new Issue(
                "ISS-102",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                4,3,4,1,false,false,"sales-ingestion",
                WorkState.TRIAGED,
                at("2026-12-10T09:00:00+07:00"),
                at("2026-12-10T10:15:00+07:00")
            ),
            new Issue(
                "ISS-103",Kind.REFERENCE_READINESS,
                Evidence.PARTIAL,ReachBasis.ESTIMATED,
                3,2,3,2,false,false,"customer-registry",
                WorkState.WAITING_EVIDENCE,
                at("2026-12-10T09:10:00+07:00"),
                at("2026-12-10T11:00:00+07:00")
            ),
            new Issue(
                "ISS-104",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                3,2,2,3,false,false,"revenue-platform",
                WorkState.IN_PROGRESS,
                at("2026-12-10T09:20:00+07:00"),
                at("2026-12-10T14:00:00+07:00")
            ),
            new Issue(
                "ISS-105",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                1,1,1,1,false,false,"crm-steward",
                WorkState.TRIAGED,
                at("2026-12-10T10:00:00+07:00"),
                at("2026-12-12T12:00:00+07:00")
            ),
            new Issue(
                "ISS-106",Kind.MEASUREMENT_GAP,
                Evidence.VERIFIED,ReachBasis.ESTIMATED,
                3,3,4,2,false,true,"dq-platform",
                WorkState.IN_PROGRESS,
                at("2026-12-10T09:30:00+07:00"),
                at("2026-12-10T10:00:00+07:00")
            ),
            new Issue(
                "ISS-107",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                1,1,0,3,false,false,"legacy-ingestion",
                WorkState.MITIGATED,
                at("2026-11-01T09:00:00+07:00"),
                at("2026-12-31T17:00:00+07:00")
            )
        );

        List<Decision> decisions =
            prioritizeAll(issues,cutoff);
        if (decisions.size() != 7) {
            throw new AssertionError("Wrong backlog size");
        }

        int p0 = 0, p1 = 0, p2 = 0, p3 = 0;
        int overdue = 0, estimatedReach = 0, old = 0;
        for (Decision d : decisions) {
            switch (d.priority()) {
                case P0 -> p0++;
                case P1, P1_TRIAGE, P1_MEASUREMENT -> p1++;
                case P2 -> p2++;
                case P3 -> p3++;
            }
            if (d.overdue()) overdue++;
            if (d.usedEstimatedReach()) estimatedReach++;
            if (d.over30DaysOld()) old++;

            System.out.printf(
                "%s score=%d priority=%s overdue=%s "
                  + "overdueMinutes=%d old=%s estimate=%s%n",
                d.issueId(), d.score(), d.priority(),
                d.overdue(), d.overdueMinutes(),
                d.over30DaysOld(),d.usedEstimatedReach()
            );
        }
        if (p0 != 1 || p1 != 3 || p2 != 1 || p3 != 2
            || overdue != 4 || estimatedReach != 2
            || old != 1) {
            throw new AssertionError(
                "Mismatch with PostgreSQL fixture"
            );
        }
    }
}
```

### 14.2. Kiểm kết quả mong đợi của Java 17

Các thành phần cần khớp SQL:

```text
ISS-101 score=42 P0              overdue=90 minutes
ISS-106 score=34 P1_MEASUREMENT  overdue=120 minutes
ISS-102 score=38 P1              overdue=105 minutes
ISS-103 score=29 P1_TRIAGE       overdue=60 minutes, estimated
ISS-104 score=28 P2              not overdue
ISS-105 score=11 P3              not overdue
ISS-107 score=11 P3              not overdue, age > 30 days

P0=1
P1 class=3
P2=1
P3=2
overdue=4
estimated-reach issues=2
over-30-day issues=1
```

**Chú ý thứ tự in dòng:** với comparator hiện tại, trong cùng lớp P1, deadline tăng dần (ISS-106 trước ISS-102 rồi ISS-103). Score 34 của ISS-106 thấp hơn 38 nhưng có **override về lỗi đo lường** và deadline đến trước; đây không phải lỗi sắp xếp.

### 14.3. Các kiểm soát code đã có và còn thiếu

| Có trong demo | Chưa có trong demo production |
| --- | --- |
| Kiểm duplicate issue ID và band 0–4. | Phê duyệt score/thresholds và historical policy revisions. |
| Hard gate chỉ khi evidence VERIFIED. | Xác minh artifact/hash/approval thực, không chỉ tin enum do caller truyền. |
| Measurement gap chỉ cho đúng issue kind. | Expected rule inventory và enforcement của publish gate. |
| PARTIAL high impact/urgency → P1_TRIAGE. | Confidence intervals/impact range và ground-truth review. |
| `Instant` và cutoff cố định. | Business calendar, SLA per action/event, clock skew. |
| Overdue và age >30 ngày. | Reopen episodes, priority history, sustained closure. |
| Loại CLOSED/VERIFIED_RESOLVED khỏi open queue. | RISK_ACCEPTED/expiry, waiver governance, consumer reconciliation. |

Không sử dụng chương trình như một hệ điều phối production chỉ vì assertions pass; bộ gom còn cần transactional issue/priority ledger, ACL, independent evidence và regression tests trên data thực theo quyền.

### 14.4. Test phản ví dụ cho priority engine

1. Issue có `impact=5` → reject thay vì tính score ngoài rubric.
2. `verifiedHardGate=true` nhưng `Evidence.PARTIAL` → reject, không tự P0 confirmed.
3. `criticalMeasurementGap=true` trên `CONFIRMED_DATA_DEFECT` → reject taxonomy không hợp lệ.
4. ISSUE PARTIAL với `impact=3, urgency=3` → P1_TRIAGE dù score chỉ 29.
5. ISSUE VERIFIED measurement gap với `criticalMeasurementGap=true` → P1_MEASUREMENT, không gọi data FAIL.
6. Thêm hai records cùng issue ID → reject, tránh nhân backlog.
7. Cho `firstDetectedAt` sau cutoff → reject future item của snapshot quá khứ.
8. Một issue CLOSED trước cutoff → không nằm trong open queue (production còn cần stage event time để kiểm **đã đóng trước cutoff**, demo dựa vào current state).
9. Một issue P3 tồn 40 ngày → vẫn P3 score nhưng `over30DaysOld=true` và đưa vào governance review.
10. Đổi score của cùng issue sau correction → ghi **priority snapshot revision mới**, không overwrite lịch sử.

## 15. Quản trị chủ sở hữu, escalation và chấp nhận rủi ro

### 15.1. RACI không chỉ là một cột owner

Một vấn đề có **một accountable owner** điều phối, nhưng nhiều responsible teams thực thi các bước khác nhau:

| Hoạt động | Accountable | Responsible | Cần tham vấn |
| --- | --- | --- | --- |
| Phân loại business impact/severity | Data product owner hoặc business owner | Data steward | Consumers, security/risk nếu liên quan. |
| Kiểm source manifest/expected keys | Source owner | Ingestion/producer team | DQ platform. |
| Chốt reference snapshot/as-of | Reference registry owner | Reference/CDC team | Rule owner, business steward. |
| Tính rule P/F/U/N/A/M và coverage | DQ rule/data owner | DQ evaluator platform | Producer, reference owner. |
| Chặn phát tán dữ liệu sai | Product/incident owner theo policy | Platform/on-call | Consumers và business risk approver. |
| Sửa source truth/mapper/schema | Producer owner | Producer development team | DQ steward. |
| Reprocess và xác nhận effects idempotent | Data product owner | Pipeline/consumer engineer | DQ platform. |
| Waiver/risk acceptance | Người có thẩm quyền nghiệp vụ | Governance/steward ghi evidence | Security/compliance nếu thuộc phạm vi. |
| Verified close | Accountable issue owner | Reviewer/evidence verifier | Affected consumer owners. |

RACI phải phù hợp quyền thực tế. Người nhận **notify** không mặc nhiên có quyền chấp nhận rủi ro; người sửa code không tự duyệt waiver cho lỗi tài chính nếu chính sách yêu cầu business approval.

### 15.2. Escalation nhiều cấp theo sự kiện cụ thể

Một chính sách vận hành có thể:

```text
P0 verified impact:
  alert on-call immediately
  require containment owner and business notification
  evidence / consumer scope tracked continuously

P1 measurement:
  restore expected evaluator coverage
  hold publication under mandatory-rule policy
  escalate when no reliable decision by cutoff

P1 triage:
  verify manifest/reference/truth rapidly
  maintain potential exposure and precautionary controls
  promote/demote classification with new evidence

P2:
  assign remediation owner and agreed action deadline
  monitor actual exposure, SLA and recurrence

P3 old:
  monthly/weekly governance review as policy specifies
  resolve root, approve expiry-limited exception or retire scope
```

Không sử dụng cùng cách gửi pager cho mọi P3; cũng không im lặng với P1_MEASUREMENT vì “chưa có data FAIL”. Các hành động phải có **điểm kết thúc có thể kiểm**.

### 15.3. Điều kiện để nhận diện issue bị chặn

Một blocker có cấu trúc:

```yaml
issue_id: "ISS-103"
blocker:
  reason_code: "REFERENCE_SNAPSHOT_NOT_SEALED"
  blocked_since: "2026-12-10T09:10:00+07:00"
  accountable_owner: "customer-registry"
  expected_artifact: "customer reference R7 sealed coverage proof"
  next_check_after: "2026-12-10T12:30:00+07:00"
  escalation_at: "2026-12-10T11:00:00+07:00"
  affected_rule_outcome: "INSUFFICIENT_DATA"
  impact_evidence_state: "PARTIAL"
  expected_result_after_unblock: "P/F on same pinned as-of scope"
```

Nếu deadline escalation đã qua, **không reset** `blocked_since` khi người trực bấm “retry”. Một rule đã được evaluate U là khác worker chưa chạy, nên recheck trigger và remediation route cũng khác.

### 15.4. Waiver là quyết định có hạn, không phải xóa ticket

Ví dụ một sai lệch mã ở dataset legacy được business owner chấp nhận đến ngày chuyển đổi:

```yaml
waiver_id: "WAIVER-107-A"
issue_id: "ISS-107"
scope:
  source_system: "LEGACY_A"
  data_product: "legacy_orders_staging"
  schema_version: "legacy-v4"
  allowed_exception: "known legacy status-code representation"
owner: "legacy-business-owner"
approved_by_role: "delegated-data-risk-approver"
approved_at: "2026-12-10T12:00:00+07:00"
effective_until: "2026-12-31T17:00:00+07:00"
control:
  quarantine_unexpected_new_codes: true
  no_customer_facing_publish: true
  daily_review_of_exception_counts: true
evidence_ref: "restricted-waiver-107"
review_required_at: "2026-12-24T09:00:00+07:00"
```

Đây là **mẫu giả lập**, không phải approval thật. Waiver phải gắn **đúng scope, condition, thời hạn, owner, control và residual impact**. Khi hết hạn, issue cần re-review/escalate; không đổi source FAIL gốc thành PASS chỉ vì waiver tồn tại.

### 15.5. Quy tắc ưu tiên lại khi impact thay đổi

Các event làm phát sinh priority revision:

- Truth/manifest mới xác nhận issue đã ảnh hưởng payment/report.
- Consumer áp bad generation hoặc phục hồi sau correction.
- Reference đã chốt, U chuyển sang P/F sau recheck.
- Worker từ MISSING_RESULT sang reliable decision.
- Producer deploy fix nhưng defect tái phát ở cohort mới.
- Business deadline thay đổi theo versioned policy/approval.
- Waiver hết hạn hoặc bị rút.
- Issue split/merge sau RCA có bằng chứng root causes khác nhau.

Khi một issue được hạ P1_TRIAGE xuống P3 vì **chứng minh không có risk**, giữ history của lần triage khẩn và source evidence. Không “dọn lại” dashboard bằng cách đổi cutoff/correlation key khiến issue cũ biến mất khỏi báo cáo lịch sử.

### 15.6. Tách ownership của issue và ownership của nguồn dữ liệu

Issue backlog là **quy trình liên nhóm**, nhưng quyền thay đổi source truth thuộc producer/business owner. Một data steward không nên trực tiếp “sửa” raw source chỉ để rule PASS nếu chưa có thẩm quyền. Đối với dữ liệu tài chính/chứng từ, correction cần source revision có audit và quy trình phê duyệt, sau đó DQ revalidation.

## 16. Lựa chọn công việc theo phụ thuộc, sức chứa và rủi ro

### 16.1. Priority không phải thuật toán tối ưu một biến

Một score cao có thể có root fix mất hai tuần nhưng mitigation làm được trong mười phút. Một P2 có hotfix nhỏ giúp P1 source được kiểm lại. Chính sách tốt phân biệt:

- **Risk-based priority** của issue (mức cần quan tâm).
- **Executable next-action** (việc cụ thể, bắt đầu ngay được).
- **Dependency graph** (đợi ai/đợi artifact nào).
- **Work size/skill** (ước lượng effort và người phụ trách).
- **Risk reduction per step** (containment, detection improvement, root repair).

Không dùng `effort` làm lý do để hạ P0 đã verified xuống P3. Thay vào đó **chia hành động** để giảm exposure ngay rồi xử lý root fix dài hạn.

### 16.2. Đồ thị phụ thuộc minh họa cho ISS-101/102/106

```mermaid
flowchart TD
    P["ISS-101 confirmed finance discrepancy"] --> H["Hold affected publish scope"]
    S["ISS-102 missing source partition"] --> R["Producer replay missing source"]
    M["ISS-106 mandatory rule timeout"] --> E["Restore evaluator / decision coverage"]
    R --> V["Revalidate expected source and DQ checks"]
    E --> V
    H --> V
    V --> C["Rebuild finance mart from authoritative versions"]
    C --> A["Consumer applied version + control total proof"]
    A --> Z["Verify closure / retain historical SLA breach"]
```

**Ba issues có thể có ba owners**, nhưng cùng hội tụ tại bước revalidation. Tập trung sửa source mà không khôi phục evaluator khiến `V` không có proof; sửa evaluator mà source vẫn thiếu cũng chưa có dữ liệu đủ. Điều phối phụ thuộc giúp tránh các vòng “rerun all” không pin snapshot hoặc reset backlogs.

### 16.3. Một phụ thuộc chưa hoàn thành không phải lỗi của mọi team

Ví dụ source đã phát correction lúc 10:20 nhưng reference chưa chốt tới đúng event-time, DQ rule vẫn U. Đo riêng:

```text
source_correction_state = DONE_WITH_PROOF
reference_readiness_state = BLOCKED
mandatory_dq_recheck_state = WAITING_EVIDENCE
consumer_recovery_state = NOT_READY
```

Nếu cùng một issue chủ động chuyển owner mỗi ngày vì “team A đã xong việc của họ”, tổng lead time bị che. Giữ **accountable issue owner** và các action owners/blocked durations riêng.

### 16.4. Chọn việc ngắn hạn có hiệu quả phòng thủ

Khi có P0 finance mismatch, các lựa chọn:

| Action | Effort tương đối | Giảm rủi ro | Chưa giải quyết |
| --- | --- | --- | --- |
| Hold publish generation lỗi | Nhỏ | Ngăn thêm consumer đọc dữ liệu mới sai. | Source truth và historical exposure. |
| Khôi phục mandatory evaluator | Trung bình | Đưa lại khả năng xác minh P/F/U/N/A và gate. | Độ đúng của source. |
| Producer correction | Tùy độ phức tạp | Ngăn defect mới. | Backfill/consumer stale. |
| Backfill và reconcile downstream | Trung bình–lớn | Sửa các outputs đã phát. | Regression prevention nếu root code chưa sửa. |
| Contract/failure-injection tests | Trung bình | Giảm recurrence sau rollout. | Không tự sửa records đã sai. |

Trong kế hoạch thật cần risk review, change-control và dữ liệu effort thực; bảng này chỉ mô tả tính chất, không cung cấp ước lượng thời gian cụ thể không có chứng cứ.

### 16.5. Phân bổ capacity cho từng loại công việc

Không nên dùng **toàn bộ** công suất cho “ticket throughput” mà bỏ prevention và data profiling. Có thể bảo vệ một phần năng lực cho:

- P0/P1 và nguồn/measurement availability đang gây tác động.
- Remediation P2 theo deadline.
- Nợ dài hạn P3 có rủi ro tái phát/waiver sắp hết hạn.
- Contract/regression tests và improvements tìm missing source/undetected defects.

Tỷ lệ capacity cụ thể cần dữ liệu incidents thực và business goals; không đặt một tỉ lệ cứng như 70/20/10 thành chuẩn chung.

### 16.6. Cảnh báo khi thứ tự score phản trực giác

Nếu 100.000 events bị lỗi format nhưng đã quarantine (impact1) còn một thanh toán sai được verified (impact4), chính sách không nên chỉ lấy count và ưu tiên format trước. Ngược lại, một issue impact4 nhưng đã được containment và không còn exposure cần sửa root vẫn quan trọng, nhưng một issue impact3 **đang lan nhanh** có thể cần action ngay theo urgency.

Hãy thử rubric trên historical incidents có business owner đánh giá, kiểm số cases ưu tiên sai, sửa policy version với approval. Đừng chỉ tối ưu score để khớp các mức priority đã có từ ticket cũ—chúng có thể chứa cùng thiên lệch mà bạn đang muốn sửa.

### 16.7. Fairness và dữ liệu khó quan sát

Một source ít được monitor sẽ có ít issues trên dashboard hơn nguồn được kiểm đầy đủ; nếu phân bổ công suất hoàn toàn theo ticket count, nguồn kém quan sát có thể mãi bị bỏ quên. Quản trị cần **coverage của source catalog/rule catalog**, source-owner fairness và business criticality, không chỉ số lượng issue. Một tenant/source có không đủ privacy permissions để audit cũng cần flag **limited evidence**, không được coi là quality tốt hơn.

## 17. Runbook ưu tiên backlog hằng ngày, hằng tuần và khi có sự cố

### 17.1. Mở phiên triage bằng dữ liệu đáng tin

1. Chọn report cutoff và time basis, kiểm metric pipeline/expected inventory có mới không.
2. Đối chiếu source manifests và expected rule instances để tìm nguồn/checks vắng hẳn.
3. Dedup observations theo issue grouping policy, giữ các tickets/alerts có correlation.
4. Phân loại DQ FAIL, U, verified N/A, MISSING/STALE, true source missing và false alarm.
5. Gắn evidence state, source/tenant/window, business criticality, consumer applied versions.
6. Xác định confirmed/potential/unknown impact theo grain.
7. Kiểm owner/active action/response_due_at và trạng thái blockage.

**Đầu ra:** issue registry có thể giải thích vì sao mỗi item thuộc backlog, không phải danh sách alert thô.

### 17.2. Ưu tiên và điều phối

1. Kiểm verified hard gates trước khi tính score; P0 có containment/escalation ngay.
2. Kiểm mandatory measurement outage và high-impact partial evidence; route P1_MEASUREMENT/P1_TRIAGE đúng nghĩa.
3. Tính score `5I+3R+2U+Q` với policy v1 cùng evidence/version.
4. Sắp theo class, deadline và dependency để chọn next actionable steps.
5. Giao accountable owner và action owners; không có owner phải escalate.
6. Cập nhật WIP, blocked_since, next_check_at, overdue và aging review.
7. Lưu priority snapshot/reason/approver nếu thay đổi critical bands hoặc hard gate.

**Đầu ra:** quyết định làm gì ngay, ai làm, lấy bằng chứng ở đâu và khi nào kiểm lại.

### 17.3. Xác minh tiến độ, không chỉ chuyển ticket trạng thái

Khi một team báo “đã fix”:

- Kiểm new source revision/config/commit, không chỉ ticket comment.
- Chạy revalidation trên đúng expected scope, rule/reference versions đã pin.
- Kiểm P/F/U/N/A/M, source completeness và truth coverage.
- Kiểm idempotency và dedup sau replay/backfill.
- Đối soát outputs, consumer applied versions và historical SLA breaches.
- Nếu chưa đủ proof, giữ `VERIFYING` hoặc `WAITING_EVIDENCE`, không verified resolve.

Đóng issue theo policy, giữ old decisions và revisions. Một waiver được duyệt là **risk accepted with conditions**, không phải data corrected.

### 17.4. Review governance hằng tuần

| Câu hỏi | Kiểm bằng chứng nào? |
| --- | --- |
| Có P0/P1 nào chưa có next-action owner? | Issue registry, action board, on-call ACK ledger. |
| Có vấn đề nào chờ external dependency lâu bất thường? | Blocker states/ages, OLA, reference/source readiness. |
| Có issue P3 nào tồn quá 30 ngày? | Aging buckets, recurrence, waiver expiry. |
| Backlog giảm vì verified fix hay chỉ vì merge/waiver? | State event ledger, closure proof, grouping version. |
| Source nào không có issue vì monitor chưa bao phủ? | Source catalog, expected rule inventory/heartbeats. |
| Những root causes nào tái diễn? | RCA links, regression tests, reopen events. |
| Consumer nào còn bản lỗi? | Applied-version checkpoints và materialization reconciliation. |
| Chính sách score còn hợp lý? | Historical business-impact review, false-priority decisions. |

Cuộc họp backlog không chỉ chuyển status; cần quyết định **bổ sung evidence, đổi owner, triển khai containment, chấp nhận rủi ro theo thẩm quyền hoặc đổi policy có audit**.

### 17.5. Điều kiện closure theo loại issue

**CONFIRMED_DATA_DEFECT:**

1. Defect source/transform hoặc contract đã được sửa, có source revision/evidence.
2. Affected expected keyscope đã reprocess hoặc risk acceptance có phạm vi rõ.
3. Mandatory DQ checks và truth reconciliation đã đạt hoặc có exception đúng policy.
4. Required consumers đã áp corrected versions, không còn duplicated effects.
5. Historical impact/SLA breaches được lưu.

**REFERENCE_READINESS:**

1. Registry/keyspace/as-of snapshot đã sealed và proven đủ theo scope.
2. Rule U được re-evaluate thành P/F/verified N/A đúng contract.
3. Những FAIL phát hiện sau readiness được tạo/link đến issue data defect riêng.
4. Downstream reprocess/consumers đã được kiểm nếu trước đó dùng dữ liệu chưa xác minh.

**MEASUREMENT_GAP:**

1. Expected rule inventory/cutoff được khôi phục.
2. Worker results khớp đúng payload/rule/reference versions và evidence.
3. Missing/stale decisions được accounted, không có blind mandatory checks trái policy.
4. DQ FAIL/U sau khi hệ đo phục hồi được route sang issues phù hợp.
5. Monitoring heartbeat/alerts thực sự hoạt động sau fix.

### 17.6. Mẫu báo cáo xử lý theo impact

```yaml
backlog_report:
  service: "DATA_QUALITY"
  as_of_cutoff: "2026-12-10T12:00:00+07:00"
  grouping_policy_version: "group-v1"
  scoring_policy_version: "priority-v1"
  open_issues: 7
  priority_summary:
    P0: 1
    P1_including_triage_and_measurement: 3
    P2: 1
    P3: 2
  response_overdue: 4
  partial_evidence: 1
  mandatory_measurement_gaps: 1
  over_30_day_issues: 1
  high_priority_actions:
    - issue_id: "ISS-101"
      priority: "P0"
      next_action: "CONTAIN_PUBLICATION"
      owner: "finance-data"
      evidence_ref: "restricted-impact-101"
    - issue_id: "ISS-106"
      priority: "P1_MEASUREMENT"
      next_action: "RESTORE_RULE_EVALUATION"
      owner: "dq-platform"
      evidence_ref: "restricted-timeout-106"
    - issue_id: "ISS-102"
      priority: "P1"
      next_action: "REPLAY_SOURCE_PARTITION"
      owner: "sales-ingestion"
      evidence_ref: "restricted-impact-102"
    - issue_id: "ISS-103"
      priority: "P1_TRIAGE"
      next_action: "SEAL_REFERENCE_SNAPSHOT"
      owner: "customer-registry"
      evidence_state: "PARTIAL"
      evidence_ref: "restricted-impact-103"
  audit:
    metric_revision: 1
    evidence_ref: "restricted-governance-report-v1"
```

Các locator `restricted-*` và con số là **synthetic training fixture**. Báo cáo production phải có evidence kiểm được, incident/issue status as-of, nguồn metric, người duyệt các overrides và quy định retention/ACL.

## 18. Những tình huống khó và kiểm thử chống quản trị sai

### 18.1. Một issue ảnh hưởng rộng nhưng chưa có bằng chứng cụ thể

ISS-103 có 5.000 events bị ảnh hưởng **tiềm năng**, reference chưa chốt. Nếu đặt số này vào `confirmed_bad_events`, backlog sẽ ghi sai nghiêm trọng. Nếu đặt bằng 0, vấn đề có thể bị ưu tiên thấp trái thực tế. Cách đúng:

```text
issue_kind = REFERENCE_READINESS
quality_outcome = INSUFFICIENT_DATA
confirmed_bad_events = not established
potentially_affected_events = 5000
unassessable_events = 5000
evidence_state = PARTIAL
priority = P1_TRIAGE (investigate / contain)
```

Sau khi reference chốt, phải re-evaluate cùng event-time/keyspace và có thể tạo verified data defect issue mới. Một score ưu tiên triage **không biến 5.000 potential thành 5.000 confirmed errors**.

### 18.2. Không có source records thì không có FAIL để đếm

Một nguồn không gửi partition P03; `SELECT COUNT(*) FILTER (WHERE result='FAIL')` trên bảng rule results ra 0. Nếu issue registry chỉ nhận rule FAIL thì backlog cũng 0. Phải có **expected source windows từ nguồn độc lập**, kiểm `expected−arrived` và source sealed/cutoff. Sau deadline verified, thiếu source là completeness issue. Khi chưa sealed, source readiness U/provisional cần owner và recheck; không gán hai trạng thái này thành cùng FAIL.

### 18.3. Rule PASS trên received-only nhưng unknown coverage tăng

Một pipeline chỉ kiểm 600/1000 expected logical events. Trong 600 events được kiểm, 594 PASS, 6 FAIL. Nếu chỉ báo **PASS rate 99%**, người dùng có thể không biết 400 source/measurement chưa có evidence.

```text
decided PASS share on received scope = 594/600 = 99%
expected source/measurement coverage = 600/1000 = 60%
unassessable expected population = 400
```

Đây là ví dụ đơn giản giả sử một check per event; production cần đúng grain và tách source arrival/parse/decision coverage. Việc tồn đọng **lỗ hổng đo lường/nguồn** có thể được ưu tiên cao dù confirmed FAIL ít.

### 18.4. Source correction đến muộn nhưng SLA lịch sử vẫn trượt

ISS-102 thiếu 80 source events trước cutoff, producer gửi bù sau deadline. Current completeness tăng lên 100% sau replay, nhưng historical arrival SLA breach vẫn còn. Backlog có thể chuyển `VERIFYING` khi source đã đủ, cần kiểm rule/consumer versions trước `VERIFIED_RESOLVED`. Không xóa issue khỏi trend quá khứ hoặc sửa `first_detected_at` thành lúc reprocess.

### 18.5. Lỗi đã được quarantine nhưng published data thiếu

ISS-107 có 20 records invalid, tất cả bị quarantine. `published_bad_count=0` nhưng source vẫn sai và downstream có thể thiếu 20 expected records. Issue giữ `MITIGATED` và P3/aging review. Một data product có yêu cầu đầy đủ bắt buộc có thể cần nâng urgency khi thiếu records vượt SLA, dù validity escape rate bằng 0.

### 18.6. Hai nguồn gây cùng symptom nhưng khác root cause

Dashboard customer UNKNOWN tăng từ SALES_A và CRM_A. Một source do mapping optional field, nguồn kia do reference CDC chưa sealed. Gộp cả hai thành một issue “UNKNOWN tăng” có thể làm bỏ sót owner và sửa nhầm. Dùng `tenant/source/window/root-cause hypothesis` để phân tích; sau RCA có thể tách issues thành source defect và reference readiness, giữ liên kết incident/alert.

### 18.7. Retry tạo nhiều alerts, issue count không được phình

Worker thất bại 100 lần với cùng mandatory check trên cùng source window. Tạo 100 observations/attempts để điều tra reliability có thể hợp lý, nhưng không tạo 100 issues nếu policy là một issue measurement outage theo cùng root/scope. Khi đã sửa, `attempts_failed_total` vẫn ghi 100 trong lịch sử, còn `open_issues` giảm một.

### 18.8. Same amount ở nhiều currencies không thể cộng thẳng

Một issue accuracy làm lệch 1.000 VND và một issue khác lệch 10 USD. Không gộp thành `1.010 tiền sai` hay xếp theo đơn vị chưa chuẩn. Đối soát amount theo currency, FX source/version, effective time và rounding; business impact band có thể được business owner đánh giá theo các đơn vị được chuẩn hóa, nhưng phải lưu original amounts và conversion provenance.

### 18.9. Nhiều consumer reachable nhưng chưa xác minh đã đọc dữ liệu lỗi

Lineage graph cho thấy finance mart có 15 descendants. Chỉ 2 consumers có applied generation lỗi, 4 chưa chạy và 9 không có checkpoint. Ghi `confirmed_generation_exposure=2`, `potential_or_unknown=13` theo bằng chứng; **không** tự báo 15 confirmed consumers, cũng không bỏ 13 khỏi risk assessment. Lên kế hoạch thu consumer receipts/reconciliation cho scope ưu tiên.

### 18.10. Deadline và điểm ưu tiên thay đổi theo múi giờ/cutoff

Một issue due 10:00 `+07` nhưng hệ dashboard đọc là UTC 10:00 sẽ sai 7 giờ, làm backlog overdue sai. Lưu `timestamptz`/`Instant`, timezone hiển thị riêng, phiên bản business calendar và mốc cutoff cố định. Không tính ngày làm việc chỉ bằng khoảng `EXTRACT(EPOCH)` nếu SLA loại trừ weekend/holiday; phải có working interval calendar.

### 18.11. Việc sửa ticket bị chấm đúng trước khi consumer thực sự phục hồi

Source có bản correction mới và rule đã PASS, nhưng finance mart còn generation cũ. Issue có thể `VERIFYING` hoặc data-layer resolved theo contract riêng, nhưng **end-to-end recovery chưa đạt**. Nếu chính sách đóng yêu cầu consumer applied proof, không chuyển `VERIFIED_RESOLVED`/`CLOSED` trước khi đối soát.

### 18.12. Waiver không hợp lệ bị dùng để “dọn backlog”

Một owner đặt `NOT_APPLICABLE` trên mọi record khó đánh giá mà không có business subtype proof; hoặc set waiver không có expiry để loại issue khỏi queue. Hậu quả: completeness, validity và risk data bị che. Cần governance audit `waiver_scope,approver,effective_until,review_trigger` và cảnh báo waiver sắp hết hạn; vẫn bảo tồn source FAIL/unknown outcomes và residual risk.

### 18.13. Điểm ưu tiên không có nhãn evidence sẽ gây hiểu nhầm

ISS-103 score 29 dựa trên estimated reach, ISS-104 score 28 dựa trên confirmed duplicate effect. Hai điểm gần nhau không nghĩa impact thực tế của 103 đã lớn hơn 104. Chỉ số đủ diễn giải cần:

```text
ISS-103 score=29, PARTIAL, ESTIMATED_REACH, P1_TRIAGE
ISS-104 score=28, VERIFIED, VERIFIED_REACH, P2
```

Chính sách nâng 103 để **xác minh** vì deadline/ảnh hưởng tiềm ẩn, không phải để tuyên bố data FAIL nhiều hơn 104.

### 18.14. Backlog count giảm vì tắt rule hay đổi tên issue

Một nhóm giảm số issues từ 200 xuống 50 sau khi không còn chạy 30 rules hoặc sau khi merge tickets vô căn cứ. Đó có thể là **mất khả năng quan sát** hoặc đổi grouping policy, không phải quality tăng. Dashboard phải có expected rule/source coverage và **issue grouping policy version**. Khi có policy change, restate historical series hoặc tách trend; không so trực tiếp hai mẫu số khác nhau.

### 18.15. Kiểm thử được thang ưu tiên trước rollout

Tạo một bộ scenario/expected decision độc lập:

| Test | Input | Kết quả bắt buộc |
| --- | --- | --- |
| Hard gate override | Verified payment integrity, score thấp do reach hạn chế. | P0 theo policy, không bị score hạ. |
| Unverified hard gate | Evidence PARTIAL, checkbox critical bật. | Reject claim/hard gate proof required; route precautionary triage. |
| Missing measurement | Mandatory evaluator timeout gần deadline. | P1_MEASUREMENT, quality outcome vẫn unknown. |
| High-impact uncertain | Reference PARTIAL, impact≥3, urgency≥3. | P1_TRIAGE, không confirmed data FAIL. |
| Low impact old item | Mitigated P3, age>30d. | P3 score + aging escalation/review. |
| Duplicate observation | Cùng event/run/rule retry 20 lần. | Không nhân issue count ngoài grouping policy. |
| Source completely absent | Expected partition nhưng không có receipts. | Issue/readiness alert vẫn được tạo. |
| No applicable denominator | Chỉ verified N/A scope. | Metric undefined/N/A, không mặc định 100% quality. |
| Timestamp skew | Deadline recorded trước creation do timezone/clock. | Quarantine metric, không dùng ABS duration. |
| Rule missing | Expected check có, actual decision không. | MISSING_RESULT và owner escalation, không PASS. |
| Consumer stale | Correction applied ở source, consumer còn old version. | Không closed end-to-end. |
| Policy revision | Bands/thresholds đổi ở cutoff mới. | Priority snapshot revision mới, old audit preserved. |

### 18.16. Những anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Backlog = `COUNT(FAIL)`. | Không thấy U/MISSING/source absent. | Independent expected inventories, issue types. |
| Một record lỗi = một ticket. | Ticket storm, đếm sai root issues. | Grouping theo root/scope và evidence. |
| Dùng `COUNT(raw)` làm denominator expected. | Source mất hẳn không hiện. | Producer/scheduler manifest đã verified. |
| Chỉ dùng số bản ghi để xếp hạng. | Một lỗi thanh toán quan trọng có thể bị chìm. | Business impact/hard gate + reach/urgency. |
| Gán estimated exposure là confirmed. | Khẳng định sai blast radius. | Confidence và confirmed/potential/unknown riêng. |
| Khi chưa biết thì đặt score=0. | Đẩy rủi ro mù xuống cuối queue. | Investigate/contain flags và evidence owner. |
| Auto P0 mọi ticket quá hạn. | Alert fatigue, mất phân biệt severity. | Overdue escalation riêng với impact risk. |
| Waiver xóa FAIL gốc. | Audit không phản ánh dữ liệu thực. | Risk accepted + expiry + retained verdict. |
| Mark DONE khi producer sửa. | Consumers còn stale, reprocess thiếu. | Full validation/consumer checkpoint. |
| Dùng closed-only mean để đo hiệu suất. | Open lâu nhất biến khỏi mẫu. | Open/censored/age distribution. |
| Reset age khi đổi owner/reopen. | Che nợ tồn đọng và SLA. | Append-only lifecycle timestamps. |
| Hard gate do người tạo ticket tự đánh dấu. | Priority bị thao túng/không có proof. | Policy approval + evidence verifier. |
| SUM affected counts across products. | Double counting logical records. | Grain, source key union và overlap analysis. |
| Không theo dõi metrics pipeline. | “0 issue” trong lúc detector chết. | External heartbeat, expected source/check inventory. |
| Source fix nhưng không regression test. | Lỗi tái diễn ở cohort khác. | Same-fixture tests, canary, root prevention. |
| Log PII thành labels. | Rò rỉ dữ liệu, cardinality và chi phí. | Restricted evidence refs, bounded metric labels. |

## 19. Bài thực hành có đáp án

### Bài 1 — Tính điểm nhưng vẫn phải kiểm hard gate

Một issue có `I=4,R=4,U=4,Q=2`; evidence verified và thuộc verified payment hard gate.

**Đáp án:** `score=5×4+3×4+2×4+2=42`. Priority **P0 do hard gate**; không chỉ vì score 42. Nếu score thấp hơn nhưng hard gate verified theo policy, vẫn P0. Hành động đầu phải xác định containment owner, evidence và affected consumer scope.

### Bài 2 — Tính P1 từ điểm rủi ro thông thường

Issue thiếu source partition sau cutoff có `I=4,R=3,U=4,Q=1`, không có hard gate hoặc special override.

**Đáp án:** `20+9+8+1=38` → **P1** vì ≥36. Cần independent expected source manifest/keyspace đã sealed trước khi gọi missing source confirmed. Nếu manifest chưa chốt, route readiness/U triage thay vì tự FAIL.

### Bài 3 — Score 29 nhưng tại sao là P1_TRIAGE?

ISS-103 có `I=3,R=2,U=3,Q=2`, `evidence_state=PARTIAL`, reach estimated. Một số users nói “score dưới 36 nên phải P2”.

**Đáp án:** raw score `15+6+6+2=29`, nhưng policy override **P1_TRIAGE** vì impact≥3, urgency≥3 và evidence chưa VERIFIED. Ý nghĩa là ưu tiên xác minh reference/containment, **không** xác nhận 5.000 records sai. Nếu reference sealed và recheck PASS, issue được điều chỉnh/đóng có evidence; nếu FAIL, cập nhật impact/priority có revision mới.

### Bài 4 — Mandatory evaluator timeout và quality outcome

Một rule bắt buộc chưa có kết quả trên 3.000 events, worker timeout. `I=3,R=3,U=4,Q=2`, issue type MEASUREMENT_GAP, critical gap flag true.

**Đáp án:** score `15+9+8+2=34`; priority **P1_MEASUREMENT**, không phải P2. Trọng tâm khôi phục evaluator, tìm expected-vs-actual rule decisions và bảo vệ gate. **Không được nói 3.000 events FAIL** vì chưa có P/F verdict.

### Bài 5 — Vấn đề P3 tồn lâu có tự lên P0 không?

ISS-107 có `I=1,R=1,U=0,Q=3`, detected 01/11/2026 09:00, report cutoff 10/12/2026 12:00.

**Đáp án:** `score=5+3+0+3=11` → P3; tuổi **39 ngày 3 giờ** → `OVER_30_DAYS`, cần governance aging review, owner, waiver expiry hoặc root fix. Không tự P0 khi severity/impact chưa thay đổi. Nếu sản phẩm bắt đầu phục vụ downstream quan trọng hoặc waiver hết hạn, đánh giá lại `I/U` bằng evidence và ghi priority revision.

### Bài 6 — Tính quá hạn theo mốc cố định

Cutoff 10/12/2026 12:00 +07; response due:

```text
ISS-101 10:30
ISS-102 10:15
ISS-103 11:00
ISS-104 14:00
ISS-105 12/12 12:00
ISS-106 10:00
ISS-107 31/12 17:00
```

**Đáp án:** quá hạn ISS-101 **90 phút**, ISS-102 **105 phút**, ISS-103 **60 phút**, ISS-106 **120 phút**; tổng **4 issues có response actions overdue**. Ba vấn đề còn lại chưa quá hạn response. Không diễn giải 4 là “4 data resolution SLA breached”, vì đây là deadline hành động tiếp theo.

### Bài 7 — Sắp work order khi nhiều lớp P1 khác nhau

P0 ISS-101 due 10:30; P1_MEASUREMENT ISS-106 due 10:00; P1 ISS-102 due 10:15; P1_TRIAGE ISS-103 due 11:00.

**Đáp án:** thứ tự theo lớp+deadline trong query mẫu là **ISS-101 → ISS-106 → ISS-102 → ISS-103**; các nhóm có thể hành động **song song**. P0 hard gate được ưu tiên dù ISS-106 deadline sớm hơn. Một incident commander có thể đồng thời giao on-call hold publish, evaluator khôi phục rule, producer replay partition và reference owner chốt snapshot.

### Bài 8 — Đếm đúng số issue theo loại

Bảy issues có kết quả P0=1, P1=1, P1_TRIAGE=1, P1_MEASUREMENT=1, P2=1, P3=2.

**Đáp án:** tổng backlog **7**, lớp P1 **3**, nhưng số confirmed data-defect issues chỉ là **5** (ISS-101,102,104,105,107). ISS-103 là readiness U, ISS-106 là measurement gap. Đừng xem 7 là bảy dòng dữ liệu FAIL hoặc ba P1 đều là confirmed DQ FAIL.

### Bài 9 — Nguồn thiếu nhưng bảng rule không có row

Nguồn expected 1.000 logical events, chỉ nhận 920. Query trên rule results trả `FAIL_count=0` vì rule chỉ chạy trên received events.

**Đáp án:** expected manifest/observed receipts cho thấy **80 missing source events**, source arrival coverage `920/1000=92%`, nếu manifest/sealed cutoff đã verified thì là completeness issue. Không gán 80 events missing thành 80 validity FAIL. Nếu manifest chưa verified, giữ U/provisional và kiểm source readiness.

### Bài 10 — Phân biệt confirmed data bad với unassessable

ISS-103 có expected=5.000, assessed=0, potentially affected=5.000, unassessable=5.000, confirmed bad=NULL.

**Đáp án:** không cộng 5.000 potential và 5.000 unassessable thành 10.000; đây có thể là **cùng tập 5.000**. Không ghi confirmed_bad=0 để suy data sạch. Giữ confidence PARTIAL, P1_TRIAGE, reference owner và recheck khi snapshot sealed.

### Bài 11 — Phân biệt outcome U với MISSING_RESULT

ISS-103 rule chạy và trả `INSUFFICIENT_DATA` vì reference chưa chốt. ISS-106 worker timeout, không có trusted decision.

**Đáp án:** ISS-103 là một **quality measurement U có reason**, owner reference và recheck trigger. ISS-106 là **execution/collection MISSING_RESULT**, owner DQ platform, retry/reconcile commit và kiểm expected rule inventory. Hai vấn đề đều cần theo dõi, nhưng không được gộp như confirmed data FAIL; source data có thể đúng hoặc sai.

### Bài 12 — Tại sao tổng impacted counts không được cộng xuyên sản phẩm?

Order E03 xuất hiện sai trong finance_mart và customer_analytics. Mỗi product ghi `confirmed_bad_count=1`.

**Đáp án:** có **1 distinct affected logical order** trên source-key grain, **2 affected product instances**, và số consumer exposed cần applied-version evidence. `SUM(1+1)=2` đúng khi đếm product instances nhưng **sai** nếu gọi đó là “2 đơn hàng khác nhau”. Cần row-key union hoặc overlap proof.

### Bài 13 — Lỗi invalid được quarantine có thể đóng issue ngay không?

20 records legacy sai định dạng đều vào quarantine, published bad records=0; source chưa được sửa.

**Đáp án:** có thể ghi `MITIGATED` vì đã chặn lan, nhưng chưa gọi verified source resolved. Cần kiểm source defect, quarantined backlog, business completeness, reprocessing plan hoặc waiver/exception đã được duyệt với expiry và residual risk. Nếu downstream cần 20 records để hoàn thành báo cáo, việc quarantine có thể gây completeness/timeliness issue mới.

### Bài 14 — Thang điểm dùng estimated reach gây hiểu sai

ISS-103 `score=29` với ESTIMATED reach; ISS-104 `score=28` với VERIFIED reach. Một báo cáo kết luận “ISS-103 gây hậu quả thật lớn hơn ISS-104”.

**Đáp án:** kết luận không đủ bằng chứng. Score 103 là **heuristic ưu tiên triage**, không đo expected financial loss đã xác minh. Trình bày cùng `evidence_state,reach_basis,confirmed/potential/unknown populations` và kiểm lại sau khi reference có proof.

### Bài 15 — Chọn waiver hợp lệ

Một business owner muốn bỏ yêu cầu mã trạng thái cho legacy source đến cuối tháng; kỹ sư đề xuất đánh mọi invalid record thành PASS để giảm backlog.

**Đáp án:** không đổi outcome gốc thành PASS. Nếu business chấp nhận, tạo waiver gắn `source/schema/version/rule/cohort,reason,approver,effective_until,review_date,compensating_control`, giữ FAIL và trạng thái `RISK_ACCEPTED` cùng residual risk. Sau expiry phải re-review và triage lại; không dùng waiver vô hạn làm N/A mặc định.

### Bài 16 — Tại sao mean resolution của chỉ những tickets đã đóng có thể giả?

Trong tháng có 10 confirmed issues: 6 verified resolved nhanh (mỗi issue 20 phút), 4 vẫn mở quá 5 ngày. Dashboard chỉ hiện `MTTR=20 phút`.

**Đáp án:** đó là **completed-only mean trên 6 issues**, không thể suy tổng thể 10 issues khôi phục trong 20 phút. Công bố completed=6, open=4, age distribution, percent resolved within matured SLO, right-censored cases, severity/source mix và detector coverage. Không gán open duration 0 để trung bình thấp hơn.

### Bài 17 — Thay đổi mức độ rủi ro sau khi có proof mới

Ngày 10/12 ISS-103 được P1_TRIAGE, scope estimated 5.000. Ngày 11/12 reference verified, recheck phát hiện 100 confirmed orphan records trong cohort và 4.900 PASS.

**Đáp án:** lưu priority/impact **revision 2** với reference snapshot/version và proof; có thể tách reference-readiness issue (khôi phục measurement đã xong) và confirmed referential-integrity defect issue để xử lý 100 orphan records. Giữ audit P1_TRIAGE tại cutoff cũ. Không overwrite ngày 10/12 thành “đã biết 100 lỗi” hoặc duy trì 5.000 confirmed FAIL giả.

### Bài 18 — Thiết kế backlog governance hoàn chỉnh cho DATA_QUALITY

Một tổ chức xử lý batch/stream có nhiều sources, rule catalog theo phiên bản, partial reference, correction/CDC, dữ liệu tài chính, data marts, producer deadlines và đội vận hành nhiều nhóm. Hãy đề xuất mô hình vấn đề, scoring, metric và quy trình đóng.

**Đáp án theo trình tự triển khai:**

1. **Định nghĩa grain và inventory:** sources/expected windows/partitions, logical keys, rule instances, source/reference versions; tách raw deliveries khỏi business events.
2. **Chuẩn hóa observations:** P/F/U/verified N/A, MISSING/STALE, anomaly, source gap, consumer reconciliation; giữ source evidence refs.
3. **Issue grouping/version:** liên kết observations cùng root/scope, giữ merge/split/reopen audit, không tạo một ticket per record/retry.
4. **Impact model:** confirmed/potential/unknown affected, business criticality, consumers/financial amount theo unit và truth, source coverage/numerator/denominator.
5. **Scoring policy:** I/R/U/Q có rubric, weighted score được version hóa, hard P0 verified, P1_MEASUREMENT và P1_TRIAGE khi cần, review priority overrides.
6. **Ownership:** accountable issue owner, action owners, blocked-by/next-check/dependencies, OLA/SLA cho từng milestone.
7. **Data model:** PostgreSQL registry, impact scopes, observations, actions, append-only stage ledger, priority snapshot revisions và evidence catalog; ACL/retention.
8. **Automated calculations:** SQL LEFT JOIN expected manifests, score/overdue/aging dashboard; Java 17 pure decision engine có validation/clock cutoff/idempotency.
9. **Operational prioritization:** P0 containment, P1 evidence/measurement readiness, P2 scheduled fixes, P3 aging debt; không dùng effort để hạ verified risk.
10. **Remediation:** source correction, reference seal, evaluator restore, rule re-evaluation, replay/backfill idempotent, consumer version reconciliation.
11. **Governance reports:** open/P0/P1/P2/P3, due/overdue, unknown/U/M, age/WIP/reopen, truth and source coverage, business impact, historical SLA breaches.
12. **Closure/risk acceptance:** verified evidence, correct source/result/version, required consumers applied, approved waiver với hạn, RCA/prevention/reopen monitoring.
13. **Safety:** PII-free metric labels, evidence restricted ACL/hash/retention, source owner approvals và independent reviewer đối với critical impacts.
14. **Regression:** missing source, missing rule, partial reference, duplicate retry, source correction, consumer stale, clock skew, grouping/version change và expired waiver.

**Kết luận thực hành:** backlog hiệu quả không phải bảng có ít tickets nhất; nó là bảng mà **mọi rủi ro quan trọng đều được phát hiện, được ưu tiên đúng mức, có người chịu trách nhiệm, có bằng chứng tiến độ và có điều kiện đóng thực sự kiểm chứng được**.

## 20. Checklist kiểm tra và các nguyên tắc cuối cùng

### 20.1. Mô hình vấn đề có đúng không?

- [ ] Phân biệt alert/observation, rule instance, issue, incident, remediation action và consumer exposure.
- [ ] Có issue grouping/correlation policy theo tenant/source/window/root-cause hypothesis và version.
- [ ] Không tạo ticket cho mỗi raw retry hoặc mỗi record khi chỉ có một issue gốc.
- [ ] Có cơ chế merge/split/reopen có audit, không làm mất old IDs/evidence/age.
- [ ] Có expected source windows/partitions và expected rule inventory độc lập với observed rows.
- [ ] Phân biệt completeness theo source với field completeness và availability của measurement.
- [ ] P/F/U/verified N/A và MISSING/STALE không bị gộp như nhau.
- [ ] Có reason, source/version, scope và recheck trigger cho U/MISSING.
- [ ] Business exceptions/waivers có applicability proof, effective interval và approval.

### 20.2. Tác động và độ tin cậy có kiểm được không?

- [ ] Giữ confirmed/potential/unknown impact và impact-confidence riêng.
- [ ] Đếm theo correct business grain; không cộng logical event nhiều lần qua products.
- [ ] Source manifest/keyspace đã chốt trước khi xác nhận missing source FAIL.
- [ ] Reference/truth source có valid-time và readiness proof trước khi xác định accuracy/orphan FAIL.
- [ ] Financial discrepancies có currency, truth snapshot, unit và rounding/FX version.
- [ ] Consumer exposure dựa applied generation/key scope, không chỉ lineage reachable.
- [ ] Có numerator/denominator, sampled/assessed coverage, expected population và as-of cutoff.
- [ ] Unassessable records và missing results không tự gán 0 confirmed errors.
- [ ] Evidence refs cần thiết có artifact integrity/ACL/retention và reviewer có quyền.
- [ ] Bảo toàn historical SLA breaches, bad generations và correction revisions.

### 20.3. Priority/risk policy có minh bạch không?

- [ ] Impact/Reach/Urgency/Recurrence bands có rubric 0–4 và policy version được phê duyệt.
- [ ] Score `5I+3R+2U+Q` được tính đúng và chỉ là heuristic ranking, không là xác suất.
- [ ] Verified hard gates được kiểm **trước** score và cần approval/evidence.
- [ ] Mandatory measurement gaps không bị hạ vì `COUNT(FAIL)=0`.
- [ ] PARTIAL high impact/urgency được route điều tra mà không khai data FAIL.
- [ ] Reach ESTIMATED được hiển thị như ước tính, không biến thành confirmed exposure.
- [ ] Priority khác severity; overdue/age được báo riêng thay vì tự P0 tất cả ticket cũ.
- [ ] Score/priority override lưu lý do, approver, evidence và revision/as-of.
- [ ] Đã thử policy trên các case lịch sử có business truth và phản ví dụ.
- [ ] Nguồn ít được monitor vẫn có expected coverage và không bị “ít issue = tốt”.

### 20.4. Tồn đọng có chủ sở hữu và action được không?

- [ ] Mỗi issue open có accountable owner và ít nhất một active/next action.
- [ ] Action có responsible owner, state, due_at, dependency và expected proof riêng.
- [ ] Hạn `response_due_at` không bị nhầm với hạn source fix/verified resolution.
- [ ] Có escalation P0/P1 và governance aging review P3 tồn lâu.
- [ ] Blocked time, blocker reason/owner và next_check_at không reset khi retry.
- [ ] Có WIP counts/blocked queue và tránh context-switch quá mức.
- [ ] Open/censored issues không bị bỏ khỏi mean/SLO reports mà không khai báo.
- [ ] Có hazard/reopen/recurrence monitoring cho fix kém bền.
- [ ] Risk acceptance có hạn, compensating controls và điều kiện review.

### 20.5. Closure, giám sát và an toàn

- [ ] Source correction tạo version mới, không sửa raw/evidence lịch sử cho đẹp.
- [ ] Mandatory DQ revalidation chạy trên đúng source/rule/reference snapshots.
- [ ] Reprocessing kiểm uniqueness/idempotency và set equality/source counts.
- [ ] Required consumers áp corrected versions; outbox dispatched chưa phải recovery proof.
- [ ] U/MISSING còn lại có owner/policy chấp nhận rõ; không chuyển PASS/N/A vô chứng cứ.
- [ ] Incident/issue closures có reviewer, evidence, RCA, prevention action và observation window.
- [ ] Metrics là snapshots versioned với numerator/denominator/definition/cutoff.
- [ ] Có alert độc lập khi source/monitor/evidence pipeline stale hoặc expected checks không đến.
- [ ] Không đưa customer IDs, raw payloads, evidence URLs có token hoặc trace IDs vào metric labels.
- [ ] ACL/retention/audit access của bằng chứng phù hợp mức nhạy cảm của dữ liệu.
- [ ] Regression tests bao gồm source missing, reference U, rule timeout, duplicate replay, clock skew, waiver expiry và consumer stale.
- [ ] Chính sách scoring, workflow và grouping có owner, lịch review và có thể rollback khi phát hiện thiên lệch.

### 20.6. Ghi nhớ bảy nguyên tắc quản trị

1. **Một backlog item đại diện cho nghĩa vụ giải quyết rủi ro, không phải một dòng FAIL.** Lỗi nguồn, thiếu khả năng đo lường và phụ thuộc reference đều cần được theo dõi đúng loại.
2. **Ưu tiên theo ảnh hưởng kinh doanh và thời hạn, không chỉ số bản ghi.** Hard gates đã xác minh, nguy cơ đang lan và source/measurement readiness phải có hành động phù hợp.
3. **Score không thay thế bằng chứng.** Phải đi cùng confidence, expected population, verified/estimated exposure, grouping version và khả năng kiểm toán.
4. **Tồn lâu khác nghiêm trọng.** Aging/SLA/escalation giúp tránh nợ bị quên, còn severity/priority phản ánh rủi ro và quyết định xử lý hiện tại.
5. **Quản trị là liên nhóm và có phụ thuộc.** Một issue phải có accountable owner; producer, reference, evaluator và consumer có actions/OLA/proofs riêng.
6. **Đóng issue không đồng nghĩa làm bảng xanh.** Chỉ verified source, rule results, consumer recovery hoặc risk acceptance có hạn mới bảo đảm kết quả có nghĩa; vẫn giữ historical failures và reopen evidence.
7. Với **DATA_QUALITY**, hãy kết hợp data profiling, sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, SQL/PostgreSQL, Java 17, expected manifests, evidence ledger và giám sát pipeline để duy trì backlog mà **người có trách nhiệm biết vấn đề nào cần xử lý trước, vì sao, xử lý bằng bước gì và kiểm chứng kết quả như thế nào**.
