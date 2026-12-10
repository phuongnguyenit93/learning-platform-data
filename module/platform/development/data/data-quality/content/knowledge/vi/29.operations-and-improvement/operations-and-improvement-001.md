# Triển khai quy tắc mới ở chế độ quan sát trước khi chặn dữ liệu

## Mục tiêu học tập

Trong chương **Vận hành và cải tiến** của dịch vụ **DATA_QUALITY**, một quy tắc có thể đúng trên dữ liệu thử nhưng gây tác hại thật nếu được bật chặn ngay: mất đơn hợp lệ, đình trệ pipeline, báo cáo bị thiếu hoặc các bản ghi không đủ nguồn tham chiếu bị nhận nhầm là sai. Bài học này hướng dẫn đưa **một quy tắc chất lượng dữ liệu mới từ quan sát không tác động (shadow/observe-only) sang canary, rồi mới cân nhắc enforcement**, với kiểm soát bằng chứng, phê duyệt, khả năng quay lại và hậu kiểm.

Sau bài, người học có thể:

1. Phân biệt **đánh giá rule**, **ghi nhận vi phạm**, **mô phỏng hành động nếu chặn**, **hành động thực tế** và **quyết định công bố dữ liệu**.
2. Giải thích vì sao chế độ **SHADOW** phải bảo toàn hành vi của các gate hiện có, bao gồm cả các bản ghi vốn đã bị chặn bởi legacy rules.
3. Thiết kế shadow output có source IDs, grain, rule version, reference snapshot, lý do, mức nghiêm trọng, event/processing times và immutable evidence.
4. Xây lộ trình **OFF → SHADOW → CANARY → ENFORCE**, kèm stop conditions, approvals, kiểm tra độ đúng và rollback.
5. Hiểu điều kiện promotion không thể dựa duy nhất vào **violation rate**: cần false-positive adjudication, source coverage, SLO, drift, data sensitivity, business impact và xử lý UNKNOWN.
6. Đo đúng **numerator/denominator**, phân biệt PASS, VIOLATION, EXEMPT_APPROVED, INVALID_INPUT và UNKNOWN_NOT_FINAL.
7. Viết **PostgreSQL** trên 48 events giả lập để tính candidate statuses và applied actions mà **không tạo tác dụng chặn trong SHADOW**.
8. Viết **Java 17** tái tạo cùng fixture, tách hàm đánh giá thuần với router áp dụng chính sách, kiểm bằng golden assertions.
9. Theo dõi cohort, source, partition, window, traffic, canary exposure và chênh lệch shadow-vs-current-gate; tránh coi tỷ lệ hash bucket kỳ vọng là tỷ lệ tiếp xúc thực tế.
10. Đánh giá trường hợp reference PENDING, discount scale invalid, waiver chưa được phê duyệt, rollback và retry/replay.
11. Phân loại các sự cố liên quan sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, không biến lỗi evaluator thành dữ liệu PASS.
12. Thiết kế runbook on-call, phê duyệt business/steward/SRE, báo cáo sau triển khai và cơ chế cải tiến rule không làm mất lineage.

## 1. Vì sao không bật ngay quy tắc mới?

Một câu SQL kiểm tra dữ liệu có thể trả đúng số lượng rows trong một fixture, nhưng khi dùng để **chặn** ở production, nó có thể loại nhầm đơn hàng đã được chấp thuận hoặc giữ dữ liệu chưa đủ bằng chứng quá lâu. Nguyên nhân điển hình:

- **Reference mới chưa hoàn tất** hoặc bị lag giữa các partitions.
- **Định nghĩa rule** thiếu trường hợp miễn trừ do chiến dịch đã được phê duyệt.
- **Sai ngữ cảnh**: khách hàng VIP có ngưỡng khác STANDARD, currency/tenant/source khác.
- **Sai grain**: một physical replay bị đếm thành hai business records.
- **Rule xung đột với các gate cũ**, làm thay đổi disposition mà không ai phê duyệt.
- **Sai lệch triển khai** giữa SQL kiểm thử và Java/streaming worker.
- **Canary exposure không đúng** vì cohort ít, assignment hash không đều hoặc skew.
- **Thời gian quan sát quá ngắn**, bỏ qua cuối tuần, cao điểm, late events hay batch backfills.
- **Evaluator timeout/OOM**, không phát rule output nhưng monitoring lại hiển thị zero violations.

Cách an toàn là **phát hiện vấn đề trước, giữ pipeline hiện hành làm chuẩn, thu thập evidence và điều tra**, rồi mới cân nhắc tác động tới business.

### 1.1. Câu hỏi thiết kế trước khi triển khai

| Câu hỏi | Quyết định bắt buộc |
|---|---|
| Rule bảo vệ chiều chất lượng nào? | Primary dimension, supporting dimensions, critical dataset |
| Grain chính xác? | Event ID + business entity + revision + snapshot/window |
| Bằng chứng nguồn nào authoritative? | Source/reference snapshot, cutoff, finality |
| Hậu quả nếu chặn nhầm? | Lost revenue, missing records, SLA, manual recovery |
| Hậu quả nếu không chặn? | False acceptance, downstream bad data, audit cost |
| Ai được phê duyệt? | Rule owner, data steward, business owner, platform/SRE |
| UNKNOWN/INVALID làm gì? | Route review/quarantine/hold theo từng mode, không giả PASS |
| Khi nào rollback? | Error budget/SLO/bad blocks/latency/source lag thresholds |
| Làm sao so sánh cùng population? | Parallel compute trên input immutable, versions cố định |
| Cách chứng minh phiên bản áp dụng? | Rule ID/version, config signature, deployment ID, audit log |

### 1.2. Sáu chiều DATA_QUALITY và rule rollout

| Chiều | Rủi ro khi bật rule quá sớm | Bằng chứng cần |
|---|---|---|
| **Completeness** | Hard block làm thiếu đơn hợp lệ ở bảng phục vụ | Key coverage, count by source/cohort, held/blocked count |
| **Validity** | Parser/scale/format chưa xử lý từng nguồn | Lexical & schema reason, invalid-rate |
| **Accuracy** | False-positive hoặc bỏ lọt vi phạm business thực | Adjudicated sample, reference correctness |
| **Consistency** | Rule mới xung đột policy của phân khúc khác | Cohort/tenant policy, version comparison |
| **Uniqueness** | Replay bị gắn trùng, counters/block đôi | Event/revision identity, idempotent sink |
| **Timeliness** | Pending reference bị coi là đã FAIL | Event/ingest/source-finalized time, watermark |

Việc tăng accuracy của một quy tắc **không** biện minh việc mất completeness hoặc làm sai timeliness của toàn data product. Rollout là bài toán **tối ưu giữa các chiều chất lượng theo ngữ cảnh**, không chỉ tăng % PASS.

## 2. Đánh giá không đồng nghĩa chặn: kiến trúc hai đường

### 2.1. Rule engine và action router là hai trách nhiệm

Một hệ thống đáng kiểm thử cần **tách hai chức năng**:

1. **Evaluator:** nhận input bất biến cùng policy/reference snapshot, trả candidate status, evidence, rule version. Nó **không** quyết định publish/block và **không** mutate source.
2. **Action router:** dùng legacy gate, trạng thái rollout được ký/phiên bản hóa, canary assignment và consumer criticality để quyết định đường đi của record.

Chỉ đổi một feature flag trong action router **không** được đổi semantics evaluator; nếu đổi rule version, cần chạy lại tests và so sánh dữ liệu.

### 2.2. Sơ đồ triển khai

~~~mermaid
flowchart TD
  A["Immutable source event + revision"] --> B["Baseline legacy evaluation"]
  A --> C["New candidate rule evaluator"]
  R["Finalized reference + approved waiver catalog"] --> C
  C --> D["Candidate status + evidence ledger"]
  B --> E["Action router"]
  D --> E
  F["Versioned rollout config SHADOW / CANARY / ENFORCE"] --> E
  E -->|Baseline approved| G["Publish current data product"]
  E -->|Legacy fail| H["Block by existing controls"]
  E -->|New rule active + confirmed violation| I["Block new rule"]
  E -->|Active but cannot evaluate safely| J["Hold for review"]
  D --> K["Shadow dashboards, risk review and audit"]
  G --> L["Source/output reconciliation + SLO"]
  H --> L
  I --> L
  J --> L
~~~

Mọi nhánh phải có **idempotency key và audit record**, không dùng một trường `blocked=true` chung mà không biết rule nào làm phát sinh quyết định.

### 2.3. Các khái niệm không được nhập nhằng

| Khái niệm | Có tác động record không? | Cách dùng |
|---|---|---|
| `candidate_status=VIOLATION` | **Không**; chỉ là kết luận của evaluator | Ghi finding, điều tra và đo |
| `would_block_if_full=true` | **Không**; dự báo điều gì sẽ xảy ra | Định lượng tác động giả định |
| `legacy_ok=false` | **Có**, do rule hiện hành | Baseline block không đổi |
| `mode=SHADOW` | Không thêm block/hold từ rule mới | Lấy bằng chứng an toàn |
| `mode=CANARY` | Có, chỉ cho subset đủ điều kiện | Thử giới hạn có guardrails |
| `mode=ENFORCE` | Có, cho population được phê duyệt | Có kill switch và audit |
| `EXEMPT_APPROVED` | Không bị rule mới chặn **nếu waiver hợp lệ** | Không xóa lỗi/nguồn |
| `UNKNOWN_NOT_FINAL` | Không được coi PASS hoặc VIOLATION | Review/HOLD trong phạm vi active |
| `INVALID_*` | Lỗi đánh giá input, không là FAIL vượt ngưỡng | Route theo policy; giữ raw evidence |

**SHADOW phải thật sự non-blocking cho rule mới**, bao gồm các record có UNKNOWN/INVALID. Nếu shadow writer dùng chung queue với critical source reader khiến nguồn dừng vì lỗi kết nối diagnostic sink, kiến trúc đã vô tình biến rule quan sát thành gate vận hành. Cần isolate/circuit-break/bounded diagnostic queues.

## 3. Bốn trạng thái vòng đời rule

### 3.1. OFF — trước khi đánh giá

- Rule có draft contract, test vectors, owner, scope và nguồn tham chiếu.
- Không tính candidate production, không routing.
- Backfill lịch sử bằng environment offline nếu có bằng chứng và khả năng tái lập.
- Legacy policy vẫn chạy; không tắt gate cũ chỉ vì đang thiết kế rule mới.

### 3.2. SHADOW — đánh giá nhưng không làm đổi đường đi

- Chạy rule mới **song song**, không ghi vào quyết định chặn của legacy.
- Persist `candidate_status`/evidence/decision-to-be cho forensic; không sửa row được publish.
- Đếm PASS/VIOLATION/EXEMPT/UNKNOWN/INVALID theo cùng population.
- Bắt buộc kiểm source coverage, input count, eval success/latency, reference finality.
- Dùng human adjudication độc lập để ước lượng **false positive**, không coi mọi candidate VIOLATION là thực sự sai.
- Đối soát ảnh hưởng giả định tới số records/amount, segments, tenant/source.
- Nếu shadow compute lỗi, không được phát hành “0 violations”; báo `EVALUATOR_ERROR` và coverage gap.

### 3.3. CANARY — tác động hữu hạn có phanh

- Bật router chặn mới **chỉ trên tập canary được cấp quyền**.
- Assignment dựa trên stable entity ID + secret salt + policy version, **không** lấy bucket do source tự báo.
- Không phân phối phiên bản canary theo từng retry/physical delivery; cùng business identity nên giữ cùng exposure.
- Chọn một tỷ lệ nhỏ có ý nghĩa, **theo dõi actual exposure và số cases có thể so sánh**, không chỉ tỷ lệ bucket lý thuyết.
- Giữ control group, so treatment/control cùng baseline/risk window, có canary stop rule.
- Điều kiện UNKNOWN/INVALID trong phạm vi chặn phải có đường HOLD/REVIEW đã được duyệt; không publish theo assumption PASS.
- Có kill switch và cách phục hồi blocked/held data bằng workflow có approval.

### 3.4. ENFORCE — chỉ sau phê duyệt có bằng chứng

- Policy và reference version được ký/đóng băng theo release.
- Bật chặn với phạm vi xác định rõ dataset, tenant, cohort, window và business status.
- Monitor blocker rates, false-positive adjudications, ingestion lag, downstream freshness, backlog/cost.
- Giữ read-only shadow signals để so drift và phát hiện rule degradation.
- Không tự tắt quan sát khi bắt đầu chặn; đổi từ “would block” sang “actually blocked” là đổi tác động, không thay điều kiện quality.
- Có rollback, circuit breaker và post-deploy audit.

### 3.5. Không có một nút "enforce" an toàn cho mọi dataset

Đối với dữ liệu tài chính trọng yếu, có thể cần **dual approval, human-review gate và quota rollback**. Đối với dimension không trọng yếu có thể áp chính sách khác. Tuy nhiên cùng một nguyên tắc: quyết định **dựa trên evidence, không dựa trên một ngưỡng mẫu bị suy diễn**.

## 4. Hợp đồng của quy tắc minh họa

### 4.1. Quy tắc về phần trăm chiết khấu

Rule mới `DQ_DISCOUNT_CAP_V1` kiểm `discount_pct` của một event order, theo tier:

| Tier | Giới hạn (%, inclusive) | Khi vượt |
|---|---:|---|
| STANDARD | **20.00** | Candidate VIOLATION |
| VIP | **50.00** | Candidate VIOLATION |
| PARTNER | **40.00** | Candidate VIOLATION |

Điều kiện tiền đề:
- Reference/config snapshot đã **FINAL**.
- Giá trị raw là decimal ASCII hợp lệ theo contract, **0≤discount_pct≤100** và có thể chuyển chính xác về scale2.
- Tier nằm trong catalog đã phê duyệt.
- Nếu có `waiver_id`, waiver phải khớp **đúng event ID + rule version + khoảng hiệu lực + trạng thái APPROVED**. Không cho input producer tự tuyên bố exemption.
- Nếu đủ điều kiện và waiver được xác minh → `EXEMPT_APPROVED`, được tính riêng, không gộp vào PASS mặc định.
- Nếu đủ điều kiện không có waiver → `PASS` khi ≤cap; `VIOLATION` khi >cap.

Đây là quy tắc **mô phỏng**, không phải một mức chiết khấu được dùng thật ở tổ chức. Cả giới hạn theo tier, ưu tiên reason, cách xử lý waiver và gate phải do business owner phê duyệt trước khi thực thi.

### 4.2. Grain và nguồn sự thật

- **48 unique logical event IDs** `E001–E048`; mỗi row là một source event/revision trong fixture, không có physical retry.
- **B01/B02** là hai batch SHADOW; **B03** là CANARY; **B04** là ENFORCE, mỗi batch có12 events. Các mode sau là **đường diễn tập counterfactual** để kiểm router, **không** phải lời khuyên promotion thật.
- Ba tiers STANDARD/VIP/PARTNER, 16 events/tier trên toàn bộ tập.
- Time zone minh họa UTC, event date lần lượt 2026-12-01..04; reference/waiver as-of theo ngày.
- `legacy_ok` là kết quả gate hiện hành **đã tính độc lập**; `false` nghĩa là bị block bởi legacy bất kể rule mới. Có hai rows legacy fail.
- `bucket` là **stable exposure assignment giả lập được cấp bởi rollout coordinator**, 0..9; trong production nguồn event không được tự quyết định bucket. 0 hoặc1 là vùng canary; các buckets khác vẫn được shadow-evaluate nhưng không bị rule mới chặn khi CANARY.
- `discount_text` không được tự trim/cast qua double trước parse; các chuỗi `oops`, `-1.00`, `30.001` cố ý minh họa các trạng thái INVALID khác nhau.
- Waivers APP-001..APP-005 đã được governance phê duyệt cho đúng event IDs/period. Không có giả định rằng mọi mã bắt đầu bằng "APP-" được phê duyệt.

### 4.3. Thứ tự đánh giá candidate (độc lập mode)

1. Reference chưa FINAL → `UNKNOWN_NOT_FINAL`.
2. Decimal lexical invalid → `INVALID_DECIMAL`.
3. Có phần thập phân ngoài scale2 không thể giảm mà giữ nguyên giá trị → `INVALID_SCALE`.
4. Ngoài khoảng 0..100 → `INVALID_RANGE`.
5. Tier không có trong catalog → `UNKNOWN_TIER`.
6. Có waiver_id nhưng không xác minh đủ scope/approval/as-of → `INVALID_WAIVER`.
7. Waiver hợp lệ → `EXEMPT_APPROVED`.
8. Giá trị >cap theo tier → `VIOLATION`.
9. Còn lại → `PASS`.

Một record có thể mang nhiều vấn đề; `candidate_status` chính dùng **precedence đã định nghĩa**, trong khi evidence ledger có thể ghi thêm chi tiết. Không tạo waiver hợp lệ sau khi phát hiện discount input malformed.

### 4.4. Thứ tự áp dụng hành động (thay đổi theo mode)

1. Nếu `legacy_ok=false` → **BLOCK_LEGACY**; candidate finding vẫn được giữ cho điều tra.
2. SHADOW → **PUBLISH_BASELINE** cho mọi record legacy OK; rule mới **không** block hoặc hold.
3. CANARY với bucket≥2 → **PUBLISH_BASELINE**; có thể ghi would-block cho counterfactual.
4. CANARY trong bucket0/1 hoặc ENFORCE:
   - Candidate `VIOLATION` → **BLOCK_NEW_RULE**.
   - Candidate UNKNOWN/INVALID → **HOLD_NEW_RULE_REVIEW** theo safety policy minh họa.
   - Candidate PASS/EXEMPT_APPROVED → **PUBLISH_BASELINE**.

**Không gắn `PUBLISH_BASELINE` = "dữ liệu đạt tất cả quy tắc".** Trong SHADOW hoặc ngoài canary, dữ liệu có finding VIOLATION vẫn đi theo baseline; đó là hành vi được thiết kế để đo tác động trước khi thực thi, với evidence không được mất.

## 5. Những điều kiện bắt buộc trước khi xem xét promotion

### 5.1. Promotion gates minh họa, không áp ngầm cho hệ thống thật

Một bộ tiêu chí có thể được thảo luận với owner:

| Gate | Mục tiêu minh họa | Bằng chứng |
|---|---|---|
| Input coverage | 100% expected IDs/partitions accounted | Manifest, source offsets, reconcile |
| Evaluator coverage | ≥99,5% eligible candidates evaluated | Comparable vs expected; reasons for unassessed |
| Reference finality | 100% reference windows đủ cutoff | Snapshot/manifest/watermark |
| False-positive risk | 0 confirmed false blocks cho financial CDE trong review set, hoặc mức có phê duyệt | Blind adjudication với independent truth |
| Violation rate | Theo business baseline/tier; ví dụ ≤1% trước khi auto-block | Source/tier/time breakouts |
| Latency overhead | Within approved p95/p99 SLO | A/B and load test |
| Backlog/recovery | No unbounded queue, predictable replay | Soak/chaos tests |
| Canary rollout exposure | Actual vs targeted fractions verified | Stable assignment and stratified counts |
| Error ledger & privacy | 100% essential evidence audit, redacted samples | Retention/RBAC/transaction checks |
| Rollback readiness | Reversible config, tested replay/hold release | Drill signed-off by on-call |
| Ownership | Steward, business owner, SRE approved | Change record + reviewer identities |

Các con số ngưỡng ở đây **chỉ để diễn giải cách quyết định**. Với 48 fixtures dưới đây, tỷ lệ VIOLATION trên records đủ đánh giá quá cao nên **không thể coi điều kiện promotion đã đạt**. Các mode CANARY/ENFORCE của B03/B04 là **rehearsal để kiểm hành vi**, không phải lịch sử phê duyệt hợp lệ.

### 5.2. False positive phải được xác minh độc lập

- `candidate VIOLATION` ≠ *false positive*.
- `legacy passes but new rule fails` ≠ *false positive*: legacy rule có thể thiếu bao phủ.
- Chỉ khi **business authority/reference độc lập** xác nhận record thực sự hợp lệ nhưng rule muốn chặn, mới tính confirmed false positive.
- Review samples cần đủ tiers/tenants/batches, có stratification để rare cohorts không bị bỏ quên; high-risk errors nên review toàn bộ.
- Ước lượng confidence interval cho tỷ lệ false positive cần nêu selection bias; không lấy 0 lỗi trong 5 samples làm proof risk=0.
- Khi reference chưa FINAL, đánh dấu UNKNOWN/UNASSESSABLE, không ép vào false-positive hay true-positive.

### 5.3. Shadow window phải đủ đại diện

Không chuyển mode chỉ vì “chạy hai giờ không thấy lỗi”:
- Bao đủ weekday/weekend, batch close, backfill, cuối kỳ nếu nghiệp vụ phụ thuộc.
- Theo dõi distribution drift, source deployments và source schema changes.
- Ghi review coverage per tier, source, amount band, business status, tenant, region.
- Lấy sample cả candidate PASS để kiểm **false negatives**, không chỉ các candidate failures.
- Đếm input population cả khi evaluator timeout.
- Chạy load test với 0%, 1%, 100% candidate violations, reference outage và error ledger writer failure.

## 6. Bộ dữ liệu thực hành: 48 events và 4 batch modes

### 6.1. Ý nghĩa các trường

| Field | Định nghĩa |
|---|---|
| `event_id` | Logical source identity synthetic, unique E001–E048 |
| `batch_id` | B01/B02/B03/B04, mỗi batch 12 events |
| `event_date` | UTC synthetic business date, 2026-12-01..04 |
| `rollout_mode` | Shadow/canary/enforce **trusted config** |
| `tier` | STANDARD/VIP/PARTNER |
| `discount_text` | Raw decimal string, có cases invalid |
| `reference_state` | FINAL/PENDING |
| `waiver_id` | APP-* nếu có; phải validate catalog |
| `bucket` | Coordinator-issued 0..9, bucket0/1 canary |
| `legacy_ok` | Kết quả gate hiện hành; false vẫn block trong SHADOW |

### 6.2. Bảng toàn bộ source + golden dispositions

Chữ **T/F** trong `legacy_ok` tương ứng true/false. Status do evaluator mới tính **độc lập mode**, còn action do router quyết định. Dữ liệu hoàn toàn giả lập.

| ID | Batch | Tier | Discount raw | Ref | Waiver | Bucket | Legacy OK | Candidate status | Actual action |
|---|---|---|---|---|---|---:|---|---|---|
| E001 | B01 | STANDARD | `10.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E002 | B01 | STANDARD | `25.00` | FINAL | — | 1 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E003 | B01 | STANDARD | `20.00` | FINAL | — | 7 | T | `PASS` | `PUBLISH_BASELINE` |
| E004 | B01 | STANDARD | `21.00` | FINAL | — | 6 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E005 | B01 | VIP | `49.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E006 | B01 | VIP | `60.00` | FINAL | — | 1 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E007 | B01 | VIP | `55.00` | FINAL | APP-001 | 4 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E008 | B01 | VIP | `45.00` | PENDING | — | 7 | T | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| E009 | B01 | PARTNER | `39.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E010 | B01 | PARTNER | `45.00` | FINAL | — | 1 | F | `VIOLATION` | `BLOCK_LEGACY` |
| E011 | B01 | PARTNER | `oops` | FINAL | — | 8 | T | `INVALID_DECIMAL` | `PUBLISH_BASELINE` |
| E012 | B01 | PARTNER | `41.00` | FINAL | — | 9 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E013 | B02 | STANDARD | `5.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E014 | B02 | STANDARD | `22.00` | FINAL | — | 1 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E015 | B02 | STANDARD | `20.00` | FINAL | — | 2 | T | `PASS` | `PUBLISH_BASELINE` |
| E016 | B02 | STANDARD | `25.00` | PENDING | — | 3 | T | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| E017 | B02 | VIP | `51.00` | FINAL | — | 0 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E018 | B02 | VIP | `50.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E019 | B02 | VIP | `70.00` | FINAL | APP-002 | 5 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E020 | B02 | VIP | `30.00` | FINAL | — | 6 | T | `PASS` | `PUBLISH_BASELINE` |
| E021 | B02 | PARTNER | `41.00` | FINAL | — | 0 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E022 | B02 | PARTNER | `39.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E023 | B02 | PARTNER | `-1.00` | FINAL | — | 8 | T | `INVALID_RANGE` | `PUBLISH_BASELINE` |
| E024 | B02 | PARTNER | `45.00` | FINAL | — | 9 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E025 | B03 | STANDARD | `21.00` | FINAL | — | 0 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E026 | B03 | STANDARD | `10.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E027 | B03 | STANDARD | `20.00` | FINAL | — | 2 | T | `PASS` | `PUBLISH_BASELINE` |
| E028 | B03 | STANDARD | `21.00` | FINAL | — | 3 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E029 | B03 | VIP | `55.00` | FINAL | — | 0 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E030 | B03 | VIP | `49.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E031 | B03 | VIP | `60.00` | FINAL | — | 2 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E032 | B03 | VIP | `30.001` | FINAL | — | 3 | T | `INVALID_SCALE` | `PUBLISH_BASELINE` |
| E033 | B03 | PARTNER | `42.00` | FINAL | — | 0 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E034 | B03 | PARTNER | `40.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E035 | B03 | PARTNER | `60.00` | FINAL | APP-003 | 2 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E036 | B03 | PARTNER | `44.00` | PENDING | — | 3 | T | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| E037 | B04 | STANDARD | `18.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E038 | B04 | STANDARD | `26.00` | FINAL | — | 1 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E039 | B04 | STANDARD | `20.00` | FINAL | — | 2 | T | `PASS` | `PUBLISH_BASELINE` |
| E040 | B04 | STANDARD | `23.00` | FINAL | — | 3 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E041 | B04 | VIP | `48.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E042 | B04 | VIP | `53.00` | FINAL | — | 1 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E043 | B04 | VIP | `60.00` | FINAL | APP-004 | 2 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E044 | B04 | VIP | `60.00` | PENDING | — | 3 | T | `UNKNOWN_NOT_FINAL` | `HOLD_NEW_RULE_REVIEW` |
| E045 | B04 | PARTNER | `39.00` | FINAL | — | 0 | F | `PASS` | `BLOCK_LEGACY` |
| E046 | B04 | PARTNER | `50.00` | FINAL | — | 1 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E047 | B04 | PARTNER | `60.00` | FINAL | APP-005 | 2 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E048 | B04 | PARTNER | `42.00` | FINAL | — | 3 | T | `VIOLATION` | `BLOCK_NEW_RULE` |

### 6.3. Tóm tắt số liệu kỳ vọng

| Batch | Mode | Input | PASS | VIOLATION | EXEMPT | UNKNOWN | INVALID | Publish baseline | Block legacy | Block new | Hold new |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B01 | SHADOW | 12 | 4 | 5 | 1 | 1 | 1 | 11 | 1 | 0 | 0 |
| B02 | SHADOW | 12 | 5 | 4 | 1 | 1 | 1 | 12 | 0 | 0 | 0 |
| B03 | CANARY | 12 | 4 | 5 | 1 | 1 | 1 | 9 | 0 | 3 | 0 |
| B04 | ENFORCE | 12 | 4 | 5 | 2 | 1 | 0 | 5 | 1 | 5 | 1 |
| **Tổng** | | **48** | **17** | **19** | **5** | **4** | **3** | **37** | **2** | **8** | **1** |

**Bảo toàn population:** `48 = 37 published + 2 blocked by legacy + 8 blocked by new rule + 1 held by new rule`. Không dùng `published=37` làm “37 PASS”: một số candidate VIOLATION vẫn được published **có chủ đích** trong SHADOW/outside CANARY.

### 6.4. Ratio và tác động phản thực tế

Trong toàn bộ 48 events:
- Candidate comparable: **17 PASS+19 VIOLATION=36**, comparable coverage **36/48=75%**.
- Violation among comparable: **19/36≈52,78%**; đây là finding rate, **không** là false-positive rate.
- **5 EXEMPT_APPROVED**, **4 UNKNOWN_NOT_FINAL**, **3 INVALID*** cần báo riêng.
- Legacy blocked **2** events: E010 (cũng VIOLATION), E045 (candidate PASS).
- **18** events sẽ bị rule mới **chặn thêm** nếu full enforcement trên toàn bộ baseline-eligible population (19 violation trừ E010 vốn đã bị legacy block).
- Thực tế của các modes giả lập: **8** new blocks; **10** candidate violations vẫn được published theo baseline (8 trong SHADOW và2 ngoài exposure CANARY).
- Ở B03, exposure `bucket<2` trên **6/12=50%** events, dù hai buckets trong mười buckets tương ứng 20% **hash space**; fixture cố ý dồn buckets0..3. **Phải đo observed exposure thực, không khẳng định traffic=20% chỉ vì mod10<2**.
- B04 có **5 blocked by new rule,1 HOLD,1 blocked by legacy,5 published** trong tập12.

Các tỷ lệ cao được đưa vào **để kiểm router và nêu tình huống phải dừng rollout**, không nhằm thể hiện policy này đủ chất lượng để promotion.

## 7. PostgreSQL: chuẩn bị bảng dữ liệu và các bản phê duyệt

### 7.1. PostgreSQL 14+, cùng một session

Các ví dụ SQL ở mục 7–12 chạy trên bảng `TEMP`, không tác động production. Tạo theo thứ tự; nếu chạy lại, dùng session mới hoặc dọn TEMP objects của phiên thử cũ. Đừng chạy lệnh trên bảng đơn hàng thực.

### 7.2. Tạo fixture

~~~sql
CREATE TEMP TABLE dq_rollout_events (
    event_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    event_date DATE NOT NULL,
    rollout_mode TEXT NOT NULL
        CHECK (rollout_mode IN ('SHADOW','CANARY','ENFORCE')),
    tier TEXT NOT NULL,
    discount_text TEXT,
    reference_state TEXT NOT NULL,
    waiver_id TEXT,
    bucket SMALLINT NOT NULL CHECK (bucket BETWEEN 0 AND 9),
    legacy_ok BOOLEAN NOT NULL
);

INSERT INTO dq_rollout_events (
    event_id,batch_id,event_date,rollout_mode,
    tier,discount_text,reference_state,waiver_id,
    bucket,legacy_ok
) VALUES
    ('E001', 'B01', DATE '2026-12-01', 'SHADOW', 'STANDARD', '10.00', 'FINAL', NULL, 0, TRUE),
    ('E002', 'B01', DATE '2026-12-01', 'SHADOW', 'STANDARD', '25.00', 'FINAL', NULL, 1, TRUE),
    ('E003', 'B01', DATE '2026-12-01', 'SHADOW', 'STANDARD', '20.00', 'FINAL', NULL, 7, TRUE),
    ('E004', 'B01', DATE '2026-12-01', 'SHADOW', 'STANDARD', '21.00', 'FINAL', NULL, 6, TRUE),
    ('E005', 'B01', DATE '2026-12-01', 'SHADOW', 'VIP', '49.00', 'FINAL', NULL, 0, TRUE),
    ('E006', 'B01', DATE '2026-12-01', 'SHADOW', 'VIP', '60.00', 'FINAL', NULL, 1, TRUE),
    ('E007', 'B01', DATE '2026-12-01', 'SHADOW', 'VIP', '55.00', 'FINAL', 'APP-001', 4, TRUE),
    ('E008', 'B01', DATE '2026-12-01', 'SHADOW', 'VIP', '45.00', 'PENDING', NULL, 7, TRUE),
    ('E009', 'B01', DATE '2026-12-01', 'SHADOW', 'PARTNER', '39.00', 'FINAL', NULL, 0, TRUE),
    ('E010', 'B01', DATE '2026-12-01', 'SHADOW', 'PARTNER', '45.00', 'FINAL', NULL, 1, FALSE),
    ('E011', 'B01', DATE '2026-12-01', 'SHADOW', 'PARTNER', 'oops', 'FINAL', NULL, 8, TRUE),
    ('E012', 'B01', DATE '2026-12-01', 'SHADOW', 'PARTNER', '41.00', 'FINAL', NULL, 9, TRUE),
    ('E013', 'B02', DATE '2026-12-02', 'SHADOW', 'STANDARD', '5.00', 'FINAL', NULL, 0, TRUE),
    ('E014', 'B02', DATE '2026-12-02', 'SHADOW', 'STANDARD', '22.00', 'FINAL', NULL, 1, TRUE),
    ('E015', 'B02', DATE '2026-12-02', 'SHADOW', 'STANDARD', '20.00', 'FINAL', NULL, 2, TRUE),
    ('E016', 'B02', DATE '2026-12-02', 'SHADOW', 'STANDARD', '25.00', 'PENDING', NULL, 3, TRUE),
    ('E017', 'B02', DATE '2026-12-02', 'SHADOW', 'VIP', '51.00', 'FINAL', NULL, 0, TRUE),
    ('E018', 'B02', DATE '2026-12-02', 'SHADOW', 'VIP', '50.00', 'FINAL', NULL, 1, TRUE),
    ('E019', 'B02', DATE '2026-12-02', 'SHADOW', 'VIP', '70.00', 'FINAL', 'APP-002', 5, TRUE),
    ('E020', 'B02', DATE '2026-12-02', 'SHADOW', 'VIP', '30.00', 'FINAL', NULL, 6, TRUE),
    ('E021', 'B02', DATE '2026-12-02', 'SHADOW', 'PARTNER', '41.00', 'FINAL', NULL, 0, TRUE),
    ('E022', 'B02', DATE '2026-12-02', 'SHADOW', 'PARTNER', '39.00', 'FINAL', NULL, 1, TRUE),
    ('E023', 'B02', DATE '2026-12-02', 'SHADOW', 'PARTNER', '-1.00', 'FINAL', NULL, 8, TRUE),
    ('E024', 'B02', DATE '2026-12-02', 'SHADOW', 'PARTNER', '45.00', 'FINAL', NULL, 9, TRUE),
    ('E025', 'B03', DATE '2026-12-03', 'CANARY', 'STANDARD', '21.00', 'FINAL', NULL, 0, TRUE),
    ('E026', 'B03', DATE '2026-12-03', 'CANARY', 'STANDARD', '10.00', 'FINAL', NULL, 1, TRUE),
    ('E027', 'B03', DATE '2026-12-03', 'CANARY', 'STANDARD', '20.00', 'FINAL', NULL, 2, TRUE),
    ('E028', 'B03', DATE '2026-12-03', 'CANARY', 'STANDARD', '21.00', 'FINAL', NULL, 3, TRUE),
    ('E029', 'B03', DATE '2026-12-03', 'CANARY', 'VIP', '55.00', 'FINAL', NULL, 0, TRUE),
    ('E030', 'B03', DATE '2026-12-03', 'CANARY', 'VIP', '49.00', 'FINAL', NULL, 1, TRUE),
    ('E031', 'B03', DATE '2026-12-03', 'CANARY', 'VIP', '60.00', 'FINAL', NULL, 2, TRUE),
    ('E032', 'B03', DATE '2026-12-03', 'CANARY', 'VIP', '30.001', 'FINAL', NULL, 3, TRUE),
    ('E033', 'B03', DATE '2026-12-03', 'CANARY', 'PARTNER', '42.00', 'FINAL', NULL, 0, TRUE),
    ('E034', 'B03', DATE '2026-12-03', 'CANARY', 'PARTNER', '40.00', 'FINAL', NULL, 1, TRUE),
    ('E035', 'B03', DATE '2026-12-03', 'CANARY', 'PARTNER', '60.00', 'FINAL', 'APP-003', 2, TRUE),
    ('E036', 'B03', DATE '2026-12-03', 'CANARY', 'PARTNER', '44.00', 'PENDING', NULL, 3, TRUE),
    ('E037', 'B04', DATE '2026-12-04', 'ENFORCE', 'STANDARD', '18.00', 'FINAL', NULL, 0, TRUE),
    ('E038', 'B04', DATE '2026-12-04', 'ENFORCE', 'STANDARD', '26.00', 'FINAL', NULL, 1, TRUE),
    ('E039', 'B04', DATE '2026-12-04', 'ENFORCE', 'STANDARD', '20.00', 'FINAL', NULL, 2, TRUE),
    ('E040', 'B04', DATE '2026-12-04', 'ENFORCE', 'STANDARD', '23.00', 'FINAL', NULL, 3, TRUE),
    ('E041', 'B04', DATE '2026-12-04', 'ENFORCE', 'VIP', '48.00', 'FINAL', NULL, 0, TRUE),
    ('E042', 'B04', DATE '2026-12-04', 'ENFORCE', 'VIP', '53.00', 'FINAL', NULL, 1, TRUE),
    ('E043', 'B04', DATE '2026-12-04', 'ENFORCE', 'VIP', '60.00', 'FINAL', 'APP-004', 2, TRUE),
    ('E044', 'B04', DATE '2026-12-04', 'ENFORCE', 'VIP', '60.00', 'PENDING', NULL, 3, TRUE),
    ('E045', 'B04', DATE '2026-12-04', 'ENFORCE', 'PARTNER', '39.00', 'FINAL', NULL, 0, FALSE),
    ('E046', 'B04', DATE '2026-12-04', 'ENFORCE', 'PARTNER', '50.00', 'FINAL', NULL, 1, TRUE),
    ('E047', 'B04', DATE '2026-12-04', 'ENFORCE', 'PARTNER', '60.00', 'FINAL', 'APP-005', 2, TRUE),
    ('E048', 'B04', DATE '2026-12-04', 'ENFORCE', 'PARTNER', '42.00', 'FINAL', NULL, 3, TRUE);
~~~

Ở môi trường thật, rollout_mode/bucket do **trusted rollout service** tạo dựa trên stable business entity identity và config đã ký, không do producer của event tự cung cấp. Trường được lưu trong fixture chỉ để kiểm thuật toán.

### 7.3. Catalog các ngưỡng

~~~sql
CREATE TEMP TABLE dq_rollout_limits (
    tier TEXT PRIMARY KEY,
    cap_pct NUMERIC(5,2) NOT NULL
       CHECK (cap_pct>=0 AND cap_pct<=100),
    policy_version TEXT NOT NULL
);
INSERT INTO dq_rollout_limits(tier,cap_pct,policy_version)
VALUES
    ('STANDARD',20.00,'DQ_DISCOUNT_CAP_V1'),
    ('VIP',50.00,'DQ_DISCOUNT_CAP_V1'),
    ('PARTNER',40.00,'DQ_DISCOUNT_CAP_V1');
~~~

Dùng `NUMERIC` và không ép discount_text vào `NUMERIC(5,2)` **trước** khi kiểm scale: PostgreSQL có thể làm tròn input như 30.001 thành 30.00 khi cast fixed scale và che invalid input.

### 7.4. Waiver catalog có scope và thời hạn

~~~sql
CREATE TEMP TABLE dq_approved_waivers (
    waiver_id TEXT PRIMARY KEY,
    event_id TEXT UNIQUE NOT NULL,
    rule_version TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('APPROVED','REVOKED')),
    valid_from DATE NOT NULL,
    valid_to DATE NOT NULL,
    CHECK (valid_to>valid_from)
);

INSERT INTO dq_approved_waivers(
    waiver_id,event_id,rule_version,approved_by,
    state,valid_from,valid_to
) VALUES
    ('APP-001','E007','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01'),
    ('APP-002','E019','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01'),
    ('APP-003','E035','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01'),
    ('APP-004','E043','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01'),
    ('APP-005','E047','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01');
~~~

Một `waiver_id` trong input **không tự có giá trị miễn trừ** nếu không tồn tại bản phê duyệt đúng scope, actor, version và thời hạn. Production cần kiểm quyền ký waiver, mốc thu hồi, phạm vi tenant/consumer và audit cả phiên bản lịch sử.

## 8. PostgreSQL: evaluator chỉ tính finding, không chặn

### 8.1. Parse raw text và tra source-of-truth

~~~sql
CREATE TEMP VIEW dq_rollout_parsed AS
SELECT
    e.event_id,e.batch_id,e.event_date,
    e.rollout_mode,e.tier,e.discount_text,
    e.reference_state,e.waiver_id,e.bucket,e.legacy_ok,
    l.cap_pct,l.policy_version,
    w.waiver_id AS verified_waiver_id,
    (
       e.discount_text IS NOT NULL
       AND char_length(e.discount_text)<=48
       AND e.discount_text ~
          '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
    ) AS lexical_valid,
    CASE
       WHEN e.discount_text IS NOT NULL
        AND char_length(e.discount_text)<=48
        AND e.discount_text ~
          '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
       THEN e.discount_text::NUMERIC
       ELSE NULL::NUMERIC
    END AS discount_numeric
FROM dq_rollout_events AS e
LEFT JOIN dq_rollout_limits AS l
  ON l.tier=e.tier
 AND l.policy_version='DQ_DISCOUNT_CAP_V1'
LEFT JOIN dq_approved_waivers AS w
  ON w.waiver_id=e.waiver_id
 AND w.event_id=e.event_id
 AND w.rule_version='DQ_DISCOUNT_CAP_V1'
 AND w.state='APPROVED'
 AND w.approved_by<>''
 AND w.valid_from<=e.event_date
 AND e.event_date<w.valid_to;
~~~

Trong SHADOW, evaluator ghi findings/evidence nhưng **không thực hiện UPDATE, DELETE hoặc gửi lệnh chặn**. Ở quy mô thật phải giới hạn input bytes, JSON nesting, SQL memory/spill và writer queue. `NUMERIC(5,2)` không phù hợp để phát hiện input discount 30.001 nếu giá trị đã được làm tròn trong phép cast trước validation.

### 8.2. Candidate classification độc lập rollout mode

~~~sql
CREATE TEMP VIEW dq_rollout_evaluation AS
SELECT
    p.*,
    'DQ_DISCOUNT_CAP_V1'::TEXT AS evaluated_rule_version,
    CASE
      WHEN p.reference_state<>'FINAL'
        THEN 'UNKNOWN_NOT_FINAL'
      WHEN p.discount_text IS NULL
        THEN 'MISSING_DISCOUNT'
      WHEN NOT COALESCE(p.lexical_valid,FALSE)
        THEN 'INVALID_DECIMAL'
      WHEN p.discount_numeric<>
           TRUNC(p.discount_numeric,2)
        THEN 'INVALID_SCALE'
      WHEN p.discount_numeric<0
        OR p.discount_numeric>100
        THEN 'INVALID_RANGE'
      WHEN p.cap_pct IS NULL
        THEN 'UNKNOWN_TIER'
      WHEN p.waiver_id IS NOT NULL
        AND p.verified_waiver_id IS NULL
        THEN 'INVALID_WAIVER'
      WHEN p.verified_waiver_id IS NOT NULL
        THEN 'EXEMPT_APPROVED'
      WHEN p.discount_numeric>p.cap_pct
        THEN 'VIOLATION'
      ELSE 'PASS'
    END AS candidate_status
FROM dq_rollout_parsed AS p;
~~~

`MISSING_DISCOUNT` là một disposition bổ sung cho input NULL (không xảy ra trong 48 fixture). Nó không phải business VIOLATION đã được so với cap. Nếu một field thật sự optional, cần rule applicability riêng có owner và version.

### 8.3. Why a filtered query cannot replace evaluation

~~~sql
-- Không dùng làm bộ đo DQ đầy đủ:
SELECT *
FROM dq_rollout_parsed
WHERE discount_numeric>cap_pct;
~~~

Cách lọc này bỏ input invalid, reference PENDING, các waivers và PASS records — khiến **mẫu số biến mất**. Nó còn không xét mode, quyền chặn, legacy gate hay source finality. Một evaluator tốt phải cho **mỗi logical input key đúng một disposition** và các trạng thái chưa đủ bằng chứng phải tồn tại trong ledger.

### 8.4. Kỳ vọng theo reason

~~~sql
SELECT candidate_status,COUNT(*) AS n
FROM dq_rollout_evaluation
GROUP BY candidate_status
ORDER BY candidate_status;
~~~

| Status | N |
|---|---:|
| PASS | 17 |
| VIOLATION | 19 |
| EXEMPT_APPROVED | 5 |
| UNKNOWN_NOT_FINAL | 4 |
| INVALID_DECIMAL | 1 |
| INVALID_RANGE | 1 |
| INVALID_SCALE | 1 |
| **Tổng** | **48** |

Đặc biệt: E011 input `oops` → INVALID_DECIMAL; E023 `-1.00` → INVALID_RANGE; E032 `30.001` → INVALID_SCALE. Những lỗi này cần quality evidence, **không tự tăng VIOLATION numerator**, cũng không coi PASS.

## 9. PostgreSQL: action router, shadow và legacy gate

### 9.1. Một view riêng cho applied action

~~~sql
CREATE TEMP VIEW dq_rollout_actions AS
SELECT
    e.*,
    (e.candidate_status='VIOLATION')
        AS would_block_if_full,
    (
      e.candidate_status='VIOLATION'
      AND e.legacy_ok
    ) AS incremental_block_if_full,
    (
      e.rollout_mode='CANARY'
      AND e.bucket<2
    ) AS canary_exposed,
    CASE
      WHEN NOT e.legacy_ok
        THEN 'BLOCK_LEGACY'
      WHEN e.rollout_mode='SHADOW'
        THEN 'PUBLISH_BASELINE'
      WHEN e.rollout_mode='CANARY'
       AND e.bucket>=2
        THEN 'PUBLISH_BASELINE'
      WHEN e.candidate_status='VIOLATION'
        THEN 'BLOCK_NEW_RULE'
      WHEN e.candidate_status NOT IN (
          'PASS','EXEMPT_APPROVED'
        )
        THEN 'HOLD_NEW_RULE_REVIEW'
      ELSE 'PUBLISH_BASELINE'
    END AS applied_action
FROM dq_rollout_evaluation AS e;
~~~

`would_block_if_full` là **dự đoán thuần** (counterfactual), không là lệnh thực. `incremental_block_if_full` loại event vốn đã bị legacy block. `applied_action` mới là routing decision; trong fixture nó vẫn chỉ là kết quả view chứ không đẩy vào production sink.

### 9.2. Tổng tác động của router

~~~sql
SELECT applied_action,COUNT(*) AS n
FROM dq_rollout_actions
GROUP BY applied_action
ORDER BY applied_action;
~~~

| Action | N | Ý nghĩa |
|---|---:|---|
| PUBLISH_BASELINE | **37** | Có thể còn candidate VIOLATION ở SHADOW/control |
| BLOCK_LEGACY | **2** | E010 và E045, không do rule mới |
| BLOCK_NEW_RULE | **8** | B03 có 3, B04 có 5 |
| HOLD_NEW_RULE_REVIEW | **1** | E044 PENDING trong ENFORCE |
| **Tổng** | **48** | Không mất input |

Nếu dashboard gộp cả legacy blocks và new blocks thành “10 bản ghi bị rule mới chặn”, đó là **sai attribution**. Rollback rule mới không được làm mất bảo vệ hiện hành của E010/E045.

### 9.3. Counterfactual khác hành động thật

~~~sql
SELECT
    COUNT(*) FILTER (
      WHERE would_block_if_full
    ) AS candidate_violations,
    COUNT(*) FILTER (
      WHERE incremental_block_if_full
    ) AS incremental_if_full,
    COUNT(*) FILTER (
      WHERE applied_action='BLOCK_NEW_RULE'
    ) AS actually_new_blocked,
    COUNT(*) FILTER (
      WHERE candidate_status='VIOLATION'
        AND applied_action='PUBLISH_BASELINE'
    ) AS published_violations_in_control
FROM dq_rollout_actions;
~~~

Kỳ vọng `candidate_violations=19`, `incremental_if_full=18`, `actually_new_blocked=8`, `published_violations_in_control=10`. Một record lịch sử được published trong SHADOW **không** bị chặn ngược chỉ vì sau đó rollout mode thay đổi. Sửa dữ liệu đã công bố phải qua remediation/restate có authorization.

### 9.4. Các trường ledger cần giữ

Mỗi event evaluation/action cần một idempotency key ít nhất gồm:
- `source_event_id + logical_revision + rule_version + rollout_config_version`;
- `source_snapshot, reference_snapshot, cutoff, finalized_at`;
- `candidate_status, reason, cap, raw/source pointer, waiver approval/ref`;
- `legacy gate disposition, shadow/canary exposure, applied_action`;
- `would_block_if_full` được ghi nhãn SIMULATED/NOT_APPLIED;
- `evaluated_at, worker_version, checkpoint_tx, sink_commit_state`;
- `change_request, owner, review_state, publication_ack`.

Essential ledger phải bền ngay cả khi sampler bỏ mẫu vì quota. Không dùng raw order/customer IDs, PII hoặc payload làm metric labels.

## 10. PostgreSQL: SLI theo batch và theo cohort

### 10.1. Mẫu số không được thay đổi âm thầm

~~~sql
CREATE TEMP VIEW dq_rollout_batch_metrics AS
SELECT
    batch_id,rollout_mode,
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
      WHERE candidate_status='PASS'
    ) AS pass_rows,
    COUNT(*) FILTER (
      WHERE candidate_status='VIOLATION'
    ) AS violation_rows,
    COUNT(*) FILTER (
      WHERE candidate_status='EXEMPT_APPROVED'
    ) AS exempt_rows,
    COUNT(*) FILTER (
      WHERE candidate_status='UNKNOWN_NOT_FINAL'
    ) AS pending_rows,
    COUNT(*) FILTER (
      WHERE candidate_status LIKE 'INVALID_%'
         OR candidate_status IN (
           'UNKNOWN_TIER','MISSING_DISCOUNT'
         )
    ) AS invalid_rows,
    COUNT(*) FILTER (
      WHERE candidate_status IN ('PASS','VIOLATION')
    ) AS comparable_rows,
    COUNT(*) FILTER (
      WHERE applied_action='PUBLISH_BASELINE'
    ) AS publish_rows,
    COUNT(*) FILTER (
      WHERE applied_action='BLOCK_LEGACY'
    ) AS legacy_block_rows,
    COUNT(*) FILTER (
      WHERE applied_action='BLOCK_NEW_RULE'
    ) AS new_block_rows,
    COUNT(*) FILTER (
      WHERE applied_action='HOLD_NEW_RULE_REVIEW'
    ) AS new_hold_rows,
    COUNT(*) FILTER (
      WHERE canary_exposed
    ) AS canary_exposed_rows,
    COUNT(*) FILTER (
      WHERE incremental_block_if_full
    ) AS incremental_if_full_rows
FROM dq_rollout_actions
GROUP BY batch_id,rollout_mode;

SELECT *
FROM dq_rollout_batch_metrics
ORDER BY batch_id;
~~~

Kỳ vọng theo batch:
- B01: 12 input, pass4, violation5, exempt1, pending1, invalid1, published11, legacy1, newblock0, hold0.
- B02: 12 input, pass5, violation4, exempt1, pending1, invalid1, published12, legacy0, newblock0, hold0.
- B03: 12 input, pass4, violation5, exempt1, pending1, invalid1, published9, legacy0, newblock3, hold0.
- B04: 12 input, pass4, violation5, exempt2, pending1, invalid0, published5, legacy1, newblock5, hold1.

**Không** lấy toàn bộ rows đã published làm PASS rate; trong SHADOW có nhiều bản VIOLATION vẫn published đúng thiết kế thử nghiệm.

### 10.2. Violation rate trên comparable denominator

~~~sql
SELECT
    tier,
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
      WHERE candidate_status IN ('PASS','VIOLATION')
    ) AS comparable,
    COUNT(*) FILTER (
      WHERE candidate_status='VIOLATION'
    ) AS violations,
    ROUND(
      COUNT(*) FILTER (
        WHERE candidate_status='VIOLATION'
      )::NUMERIC
      / NULLIF(
        COUNT(*) FILTER (
          WHERE candidate_status IN ('PASS','VIOLATION')
        ),0),
      4
    ) AS violation_rate
FROM dq_rollout_actions
GROUP BY tier
ORDER BY tier;
~~~

| Tier | Input | Comparable | Violations | Rate |
|---|---:|---:|---:|---:|
| STANDARD | 16 | 15 | 7 | 46,67% |
| VIP | 16 | 10 | 5 | 50,00% |
| PARTNER | 16 | 11 | 7 | 63,64% |

Đây là **candidate finding rate**, không phải tỷ lệ false positive. Một false positive chỉ được xác nhận khi nguồn/business authority độc lập kết luận data hợp lệ nhưng rule muốn chặn.

### 10.3. Canary bucket 20% nhưng actual exposure 50%

~~~sql
SELECT
    batch_id,
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (
      WHERE canary_exposed
    ) AS exposed_rows,
    ROUND(
      COUNT(*) FILTER (
        WHERE canary_exposed
      )::NUMERIC/NULLIF(COUNT(*),0),4
    ) AS actual_exposure_rate
FROM dq_rollout_actions
WHERE rollout_mode='CANARY'
GROUP BY batch_id;
~~~

B03 có **6 exposed/12 input=50%**, không phải 20%. Bucket0/1 trên0..9 tương ứng20% **không gian hash** nếu assignment uniform, nhưng fixture cố ý có buckets0..3 lặp trong từng tier. Khi lượng entity ít hoặc phân phối skew, actual sample có thể lệch đáng kể. Production dùng stable HMAC/entity assignment từ **trusted coordinator**, theo dõi actual exposure, cohort balance và risk impact; không nhận bucket do source producer cung cấp.

Trong B03, sáu canary-exposed events có **3 candidate VIOLATION bị new block và3 PASS published**. E028/E031 là VIOLATION **ngoài canary** nên vẫn published với finding trong ledger.

### 10.4. SLI vận hành và giá trị bị thiếu

Theo dõi các nhóm chỉ số:
- **Population:** expected-source counts, physical deliveries, logical IDs, unique revisions, evaluator coverage.
- **Candidate:** pass, violation, approved exemption, unknown finality, invalid parser, rule errors.
- **Counterfactual:** would-block count, incremental-to-baseline count, estimated impact by tier/tenant/source/time window.
- **Applied:** actual new blocks, legacy blocks, new holds, published unchanged, replay/backfill.
- **Risk:** independently adjudicated false positives/negatives, review backlog/age, criticality, waiver issuance/revocation.
- **Performance:** p95/p99 additional latency, queue depth/bytes, checkpoint age, rule CPU, spill bytes, source lag, alert delivery.
- **Governance:** config hash/version, owner/approver, cutoff, incident and rollback authority.

Nếu không có gross order amounts, chỉ có discount percent, **không thể suy chính xác “tiền doanh thu bị chặn”** từ count/discount alone. Cần monetary measures at correct grain, source snapshot và currency để ước lượng financial impact.

## 11. PostgreSQL: kiểm thử tổng và bất biến

### 11.1. So chi tiết từng batch, kỳ vọng 0 rows khác biệt

~~~sql
WITH expected(
  batch_id,mode,inputs,pass_n,violation_n,
  exempt_n,pending_n,invalid_n,
  publish_n,legacy_n,newblock_n,hold_n
) AS (
 VALUES
  ('B01'::TEXT,'SHADOW'::TEXT,12,4,5,1,1,1,11,1,0,0),
  ('B02','SHADOW',12,5,4,1,1,1,12,0,0,0),
  ('B03','CANARY',12,4,5,1,1,1,9,0,3,0),
  ('B04','ENFORCE',12,4,5,2,1,0,5,1,5,1)
)
SELECT e.batch_id
FROM expected AS e
LEFT JOIN dq_rollout_batch_metrics AS a
  ON a.batch_id=e.batch_id
WHERE a.batch_id IS NULL
 OR a.rollout_mode IS DISTINCT FROM e.mode
 OR a.input_rows IS DISTINCT FROM e.inputs
 OR a.pass_rows IS DISTINCT FROM e.pass_n
 OR a.violation_rows IS DISTINCT FROM e.violation_n
 OR a.exempt_rows IS DISTINCT FROM e.exempt_n
 OR a.pending_rows IS DISTINCT FROM e.pending_n
 OR a.invalid_rows IS DISTINCT FROM e.invalid_n
 OR a.publish_rows IS DISTINCT FROM e.publish_n
 OR a.legacy_block_rows IS DISTINCT FROM e.legacy_n
 OR a.new_block_rows IS DISTINCT FROM e.newblock_n
 OR a.new_hold_rows IS DISTINCT FROM e.hold_n
ORDER BY e.batch_id;
~~~

Kỳ vọng **0 rows**. Kiểm theo batch sẽ bắt được việc một đợt có nhiều lỗi nhưng totals bị bù ở đợt khác.

### 11.2. Kiểm source conservation và shadow non-blocking

~~~sql
WITH totals AS (
 SELECT
   COUNT(*) AS input_rows,
   COUNT(DISTINCT event_id) AS distinct_ids,
   COUNT(*) FILTER (
     WHERE applied_action='PUBLISH_BASELINE'
   ) AS published,
   COUNT(*) FILTER (
     WHERE applied_action='BLOCK_LEGACY'
   ) AS legacy_block,
   COUNT(*) FILTER (
     WHERE applied_action='BLOCK_NEW_RULE'
   ) AS new_block,
   COUNT(*) FILTER (
     WHERE applied_action='HOLD_NEW_RULE_REVIEW'
   ) AS new_hold,
   COUNT(*) FILTER (
     WHERE rollout_mode='SHADOW'
       AND legacy_ok
       AND applied_action<>'PUBLISH_BASELINE'
   ) AS illicit_shadow_block
 FROM dq_rollout_actions
)
SELECT *,
  (input_rows=48
    AND distinct_ids=48
    AND published=37
    AND legacy_block=2
    AND new_block=8
    AND new_hold=1
    AND published+legacy_block+new_block+new_hold=input_rows
    AND illicit_shadow_block=0
  ) AS golden_route_pass
FROM totals;
~~~

Kỳ vọng `golden_route_pass=TRUE`. Không so row count output cùng input khi có legítimate retries mà chưa dedup theo logical event/revision. Fixture này có 48 unique IDs và không có replay.

### 11.3. Không đánh tráo predicted finding thành action

~~~sql
SELECT event_id,candidate_status,applied_action
FROM dq_rollout_actions
WHERE rollout_mode='SHADOW'
  AND legacy_ok
  AND applied_action<>'PUBLISH_BASELINE'
ORDER BY event_id;
~~~

Kỳ vọng **0 rows**. E010 shadow nhưng legacy_ok=false vẫn BLOCK_LEGACY: đó là **đúng**, không phải false shadow block.

### 11.4. Với waiver cần scope và phê duyệt

~~~sql
SELECT
    event_id,waiver_id,candidate_status
FROM dq_rollout_actions
WHERE waiver_id IS NOT NULL
  AND candidate_status<>'EXEMPT_APPROVED';
~~~

Kỳ vọng **0 rows** trong fixture. Với dữ liệu thật, waiver mất hiệu lực hoặc không đúng event/policy/version phải thành **INVALID_WAIVER**, không tự cho PASS.

## 12. Đánh giá điều kiện promotion và bằng chứng

### 12.1. Ví dụ SQL về cổng xét duyệt read-only

~~~sql
WITH metric AS (
 SELECT
   COUNT(*) AS total,
   COUNT(*) FILTER (
     WHERE candidate_status IN ('PASS','VIOLATION')
   ) AS comparable,
   COUNT(*) FILTER (
     WHERE candidate_status='VIOLATION'
   ) AS violations,
   COUNT(*) FILTER (
     WHERE reference_state<>'FINAL'
   ) AS not_final
 FROM dq_rollout_actions
)
SELECT
    total,comparable,violations,not_final,
    CASE
      WHEN total<>48 OR not_final>0
        THEN 'STOP_NOT_FINAL_OR_INCOMPLETE'
      WHEN comparable=0
        THEN 'STOP_NO_COMPARABLE_DATA'
      WHEN violations::NUMERIC/comparable>0.01
        THEN 'STOP_HIGH_FINDING_RATE'
      ELSE 'REQUIRES_ADJUDICATION_AND_OWNER_APPROVAL'
    END AS illustrative_promotion_decision
FROM metric;
~~~

Kỳ vọng **STOP_NOT_FINAL_OR_INCOMPLETE** vì 4 records PENDING. Kể cả khi nguồn tham chiếu đã FINAL, tỷ lệ hiện tại 19/36≈52,78% vượt ngưỡng illustrative1%; không tự hiểu câu SQL “REQUIRES_...” là approval.

### 12.2. Mẫu evidence và attribution

~~~json
{
  "event_id": "E002",
  "revision": 1,
  "rule_id": "DQ_DISCOUNT_CAP_V1",
  "rollout_config_version": "sim-rollout-v1",
  "mode": "SHADOW",
  "tier": "STANDARD",
  "source_snapshot": "synthetic-b01",
  "reference_snapshot": "synthetic-cap-policy-v1",
  "discount_text": "25.00",
  "cap_pct": "20.00",
  "candidate_status": "VIOLATION",
  "would_block_if_full": true,
  "legacy_ok": true,
  "actual_action": "PUBLISH_BASELINE",
  "new_rule_action_applied": false,
  "review_state": "NOT_ADJUDICATED"
}
~~~

Có thể lưu thêm signed/secured source pointers, event time, reference finalized_at, rule hash và policy signature. Nhưng không tự export PII, customer IDs, waiver actor hoặc raw payload vào dashboard công cộng.

### 12.3. UNKNOWN không phải vi phạm, cũng không phải PASS

B01 E008, B02 E016, B03 E036, B04 E044 đều `UNKNOWN_NOT_FINAL`:
- Ba trường hợp đầu **PUBLISH_BASELINE** vì mode SHADOW hoặc ngoài CANARY — rule mới không được chặn.
- E044 **HOLD_NEW_RULE_REVIEW** vì mode ENFORCE; cần reference/cutoff/restatement.
- Không gọi những người đang chờ nguồn tham chiếu là “bốn discounts sai”.
- Nếu evaluator không trả record vì timeout/OOM, phải ghi trạng thái lỗi monitor riêng, giữ source-input denominator, không làm biến UNKNOWN thành 0 lỗi.
- Một lần backfill chỉ được cập nhật new assessment/revision, không sửa kết quả as-was-known tại window cũ.

## 13. Java 17: evaluator thuần và action router độc lập

### 13.1. Hợp đồng Java/SQL parity

Class Java 17 ở mục 13 dùng **chính 48 dòng trong INSERT SQL** và các expected statuses/actions của bảng 6.2. Nó sử dụng:
- `BigDecimal` từ raw discount text, regex ASCII, `setScale(2,UNNECESSARY)` để tránh làm tròn input sai.
- `LocalDate` và khoảng hiệu lực nửa mở của waiver.
- `Map tier→cap` có phiên bản, waiver catalog với event-specific approval.
- Hai hàm khác nhau: `evaluate(Event)` trả candidate status, `route(Event,status)` trả applied action.
- Không gọi API publish/block, không ghi file/network; ví dụ mô phỏng **không** tự tạo tác động thật.
- 48 assertions theo từng event, các counters theo batch/cohort, phép so đảo thứ tự input, negative tests và nguồn đếm.
- Không chạy java compiler hoặc STEP 6 Content QA trong bước viết Markdown; expected outputs là tính toán từ fixture.

### 13.2. Mã Java 17 độc lập

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class ShadowRuleRolloutDemo {
    static final String RULE_VERSION =
        "DQ_DISCOUNT_CAP_V1";
    static final String CONFIG_VERSION =
        "sim-rollout-v1";

    static final BigDecimal ZERO = BigDecimal.ZERO;
    static final BigDecimal ONE_HUNDRED =
        new BigDecimal("100");

    static final Pattern DECIMAL = Pattern.compile(
        "^[+-]?(?:0|[1-9][0-9]*)(?:[.][0-9]+)?$");

    static final Map<String, BigDecimal> CAPS = Map.of(
        "STANDARD", new BigDecimal("20.00"),
        "VIP", new BigDecimal("50.00"),
        "PARTNER", new BigDecimal("40.00")
    );

    record Event(
        String id,
        String batch,
        String dateText,
        String mode,
        String tier,
        String discountText,
        String referenceState,
        String waiverId,
        int bucket,
        boolean legacyOk,
        String goldenStatus,
        String goldenAction
    ) {
        LocalDate eventDate() {
            return LocalDate.parse(dateText);
        }
    }

    record Waiver(
        String id,
        String eventId,
        String ruleVersion,
        String approvedBy,
        String state,
        LocalDate validFrom,
        LocalDate validTo
    ) {
        boolean applies(Event e) {
            return id.equals(e.waiverId())
                && eventId.equals(e.id())
                && ruleVersion.equals(RULE_VERSION)
                && "APPROVED".equals(state)
                && !approvedBy.isBlank()
                && !e.eventDate().isBefore(validFrom)
                && e.eventDate().isBefore(validTo);
        }
    }

    record Decision(
        String id,String candidateStatus,
        boolean wouldBlockFull,
        boolean incrementalIfFull,
        boolean canaryExposed,
        String appliedAction,
        String configVersion
    ) {}

    static void must(boolean condition,String message) {
        if (!condition) throw new IllegalStateException(message);
    }

    static Map<String, Waiver> catalog() {
        Map<String, Waiver> result=new LinkedHashMap<>();
        String[][] approvals = {
            {"APP-001","E007"},
            {"APP-002","E019"},
            {"APP-003","E035"},
            {"APP-004","E043"},
            {"APP-005","E047"}
        };
        for (String[] approval:approvals) {
            Waiver w=new Waiver(
                approval[0],approval[1],RULE_VERSION,
                "data-steward","APPROVED",
                LocalDate.parse("2026-11-01"),
                LocalDate.parse("2027-01-01")
            );
            must(result.put(w.id(),w)==null,
                "Duplicate waiver catalog ID");
        }
        return Map.copyOf(result);
    }

    static List<Event> fixture() {
        return List.of(
            new Event("E001", "B01", "2026-12-01", "SHADOW", "STANDARD", "10.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E002", "B01", "2026-12-01", "SHADOW", "STANDARD", "25.00", "FINAL", null, 1, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E003", "B01", "2026-12-01", "SHADOW", "STANDARD", "20.00", "FINAL", null, 7, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E004", "B01", "2026-12-01", "SHADOW", "STANDARD", "21.00", "FINAL", null, 6, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E005", "B01", "2026-12-01", "SHADOW", "VIP", "49.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E006", "B01", "2026-12-01", "SHADOW", "VIP", "60.00", "FINAL", null, 1, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E007", "B01", "2026-12-01", "SHADOW", "VIP", "55.00", "FINAL", "APP-001", 4, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E008", "B01", "2026-12-01", "SHADOW", "VIP", "45.00", "PENDING", null, 7, true, "UNKNOWN_NOT_FINAL", "PUBLISH_BASELINE"),
            new Event("E009", "B01", "2026-12-01", "SHADOW", "PARTNER", "39.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E010", "B01", "2026-12-01", "SHADOW", "PARTNER", "45.00", "FINAL", null, 1, false, "VIOLATION", "BLOCK_LEGACY"),
            new Event("E011", "B01", "2026-12-01", "SHADOW", "PARTNER", "oops", "FINAL", null, 8, true, "INVALID_DECIMAL", "PUBLISH_BASELINE"),
            new Event("E012", "B01", "2026-12-01", "SHADOW", "PARTNER", "41.00", "FINAL", null, 9, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E013", "B02", "2026-12-02", "SHADOW", "STANDARD", "5.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E014", "B02", "2026-12-02", "SHADOW", "STANDARD", "22.00", "FINAL", null, 1, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E015", "B02", "2026-12-02", "SHADOW", "STANDARD", "20.00", "FINAL", null, 2, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E016", "B02", "2026-12-02", "SHADOW", "STANDARD", "25.00", "PENDING", null, 3, true, "UNKNOWN_NOT_FINAL", "PUBLISH_BASELINE"),
            new Event("E017", "B02", "2026-12-02", "SHADOW", "VIP", "51.00", "FINAL", null, 0, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E018", "B02", "2026-12-02", "SHADOW", "VIP", "50.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E019", "B02", "2026-12-02", "SHADOW", "VIP", "70.00", "FINAL", "APP-002", 5, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E020", "B02", "2026-12-02", "SHADOW", "VIP", "30.00", "FINAL", null, 6, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E021", "B02", "2026-12-02", "SHADOW", "PARTNER", "41.00", "FINAL", null, 0, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E022", "B02", "2026-12-02", "SHADOW", "PARTNER", "39.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E023", "B02", "2026-12-02", "SHADOW", "PARTNER", "-1.00", "FINAL", null, 8, true, "INVALID_RANGE", "PUBLISH_BASELINE"),
            new Event("E024", "B02", "2026-12-02", "SHADOW", "PARTNER", "45.00", "FINAL", null, 9, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E025", "B03", "2026-12-03", "CANARY", "STANDARD", "21.00", "FINAL", null, 0, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E026", "B03", "2026-12-03", "CANARY", "STANDARD", "10.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E027", "B03", "2026-12-03", "CANARY", "STANDARD", "20.00", "FINAL", null, 2, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E028", "B03", "2026-12-03", "CANARY", "STANDARD", "21.00", "FINAL", null, 3, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E029", "B03", "2026-12-03", "CANARY", "VIP", "55.00", "FINAL", null, 0, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E030", "B03", "2026-12-03", "CANARY", "VIP", "49.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E031", "B03", "2026-12-03", "CANARY", "VIP", "60.00", "FINAL", null, 2, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E032", "B03", "2026-12-03", "CANARY", "VIP", "30.001", "FINAL", null, 3, true, "INVALID_SCALE", "PUBLISH_BASELINE"),
            new Event("E033", "B03", "2026-12-03", "CANARY", "PARTNER", "42.00", "FINAL", null, 0, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E034", "B03", "2026-12-03", "CANARY", "PARTNER", "40.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E035", "B03", "2026-12-03", "CANARY", "PARTNER", "60.00", "FINAL", "APP-003", 2, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E036", "B03", "2026-12-03", "CANARY", "PARTNER", "44.00", "PENDING", null, 3, true, "UNKNOWN_NOT_FINAL", "PUBLISH_BASELINE"),
            new Event("E037", "B04", "2026-12-04", "ENFORCE", "STANDARD", "18.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E038", "B04", "2026-12-04", "ENFORCE", "STANDARD", "26.00", "FINAL", null, 1, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E039", "B04", "2026-12-04", "ENFORCE", "STANDARD", "20.00", "FINAL", null, 2, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E040", "B04", "2026-12-04", "ENFORCE", "STANDARD", "23.00", "FINAL", null, 3, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E041", "B04", "2026-12-04", "ENFORCE", "VIP", "48.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E042", "B04", "2026-12-04", "ENFORCE", "VIP", "53.00", "FINAL", null, 1, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E043", "B04", "2026-12-04", "ENFORCE", "VIP", "60.00", "FINAL", "APP-004", 2, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E044", "B04", "2026-12-04", "ENFORCE", "VIP", "60.00", "PENDING", null, 3, true, "UNKNOWN_NOT_FINAL", "HOLD_NEW_RULE_REVIEW"),
            new Event("E045", "B04", "2026-12-04", "ENFORCE", "PARTNER", "39.00", "FINAL", null, 0, false, "PASS", "BLOCK_LEGACY"),
            new Event("E046", "B04", "2026-12-04", "ENFORCE", "PARTNER", "50.00", "FINAL", null, 1, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E047", "B04", "2026-12-04", "ENFORCE", "PARTNER", "60.00", "FINAL", "APP-005", 2, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E048", "B04", "2026-12-04", "ENFORCE", "PARTNER", "42.00", "FINAL", null, 3, true, "VIOLATION", "BLOCK_NEW_RULE")
        );
    }

    // Pure candidate evaluation; no publishing or blocking.
    static String evaluate(
        Event e,Map<String,Waiver> waivers
    ) {
        if (!"FINAL".equals(e.referenceState())) {
            return "UNKNOWN_NOT_FINAL";
        }
        if (e.discountText()==null) {
            return "MISSING_DISCOUNT";
        }

        String raw=e.discountText();
        if (raw.length()>48
            || !DECIMAL.matcher(raw).matches()) {
            return "INVALID_DECIMAL";
        }

        final BigDecimal parsed;
        try {
            parsed=new BigDecimal(raw);
        } catch (NumberFormatException invalid) {
            return "INVALID_DECIMAL";
        }

        final BigDecimal discount;
        try {
            discount=parsed.setScale(
                2,RoundingMode.UNNECESSARY);
        } catch (ArithmeticException precision) {
            return "INVALID_SCALE";
        }

        if (discount.compareTo(ZERO)<0
            || discount.compareTo(ONE_HUNDRED)>0) {
            return "INVALID_RANGE";
        }

        BigDecimal cap=CAPS.get(e.tier());
        if (cap==null) {
            return "UNKNOWN_TIER";
        }

        if (e.waiverId()!=null) {
            Waiver approved=waivers.get(e.waiverId());
            if (approved==null || !approved.applies(e)) {
                return "INVALID_WAIVER";
            }
            return "EXEMPT_APPROVED";
        }

        return discount.compareTo(cap)>0
            ?"VIOLATION":"PASS";
    }

    static String route(Event e,String candidate) {
        must(Set.of("SHADOW","CANARY","ENFORCE")
                 .contains(e.mode()),
            "Unknown trusted rollout mode");
        must(e.bucket()>=0 && e.bucket()<=9,
            "Invalid coordinator-issued bucket");

        // Existing controls always take precedence.
        if (!e.legacyOk()) return "BLOCK_LEGACY";

        // New rule must have ZERO side effects in shadow.
        if ("SHADOW".equals(e.mode())) {
            return "PUBLISH_BASELINE";
        }

        // Outside canary assignment, publish as before.
        if ("CANARY".equals(e.mode())
            && e.bucket()>=2) {
            return "PUBLISH_BASELINE";
        }

        if ("VIOLATION".equals(candidate)) {
            return "BLOCK_NEW_RULE";
        }
        if (!"PASS".equals(candidate)
            && !"EXEMPT_APPROVED".equals(candidate)) {
            return "HOLD_NEW_RULE_REVIEW";
        }
        return "PUBLISH_BASELINE";
    }

    static Decision decide(
        Event e,Map<String,Waiver> waivers
    ) {
        String candidate=evaluate(e,waivers);
        boolean wouldBlockFull=
            "VIOLATION".equals(candidate);
        return new Decision(
            e.id(),candidate,
            wouldBlockFull,
            wouldBlockFull && e.legacyOk(),
            "CANARY".equals(e.mode()) && e.bucket()<2,
            route(e,candidate),CONFIG_VERSION
        );
    }

    static Event synthetic(
        String id,String mode,String tier,
        String discount,String ref,String waiver,
        int bucket,boolean legacy
    ) {
        return new Event(
            id,"NEGATIVE_TEST","2026-12-04",mode,
            tier,discount,ref,waiver,
            bucket,legacy,"NOT_SET","NOT_SET"
        );
    }

    static void negativeTests(Map<String,Waiver> w) {
        Event wrongWaiver=synthetic(
            "E999","ENFORCE","VIP","70.00",
            "FINAL","APP-001",0,true);
        must("INVALID_WAIVER".equals(
            evaluate(wrongWaiver,w)),
            "Waiver must match event identity");
        must("HOLD_NEW_RULE_REVIEW".equals(
            decide(wrongWaiver,w).appliedAction()),
            "Invalid waiver must not bypass enforcement");

        Event invalidTier=synthetic(
            "E998","ENFORCE","UNKNOWN_TIER",
            "10.00","FINAL",null,0,true);
        must("UNKNOWN_TIER".equals(
            evaluate(invalidTier,w)),
            "Unknown tier is not PASS");

        Event validBoundary=synthetic(
            "E997","CANARY","STANDARD",
            "20.00","FINAL",null,0,true);
        must("PASS".equals(evaluate(validBoundary,w)),
            "Cap threshold is inclusive");
        must("PUBLISH_BASELINE".equals(
            decide(validBoundary,w).appliedAction()),
            "Passing canary record must publish");

        Event justOver=synthetic(
            "E996","CANARY","STANDARD",
            "20.01","FINAL",null,0,true);
        must("BLOCK_NEW_RULE".equals(
            decide(justOver,w).appliedAction()),
            "Active canary over cap blocks");

        Event outside=synthetic(
            "E995","CANARY","STANDARD",
            "20.01","FINAL",null,2,true);
        must("PUBLISH_BASELINE".equals(
            decide(outside,w).appliedAction()),
            "Control group is not blocked");

        Event pendingShadow=synthetic(
            "E994","SHADOW","VIP",
            "90.00","PENDING",null,0,true);
        must("PUBLISH_BASELINE".equals(
            decide(pendingShadow,w).appliedAction()),
            "Shadow must not hold pending reference");

        Event pendingCanary=synthetic(
            "E993","CANARY","VIP",
            "90.00","PENDING",null,0,true);
        must("HOLD_NEW_RULE_REVIEW".equals(
            decide(pendingCanary,w).appliedAction()),
            "Active canary pending reference needs review");

        Event legacyBlocked=synthetic(
            "E992","SHADOW","VIP",
            "10.00","FINAL",null,9,false);
        must("BLOCK_LEGACY".equals(
            decide(legacyBlocked,w).appliedAction()),
            "Shadow must retain existing hard gate");

        Event invalidScale=synthetic(
            "E991","ENFORCE","VIP",
            "30.001","FINAL",null,0,true);
        must("INVALID_SCALE".equals(
            evaluate(invalidScale,w)),
            "Do not round input to bypass validity");
        must("HOLD_NEW_RULE_REVIEW".equals(
            decide(invalidScale,w).appliedAction()),
            "Invalid amount cannot be assumed PASS");

        Event noDiscount=synthetic(
            "E990","ENFORCE","VIP",
            null,"FINAL",null,0,true);
        must("MISSING_DISCOUNT".equals(
            evaluate(noDiscount,w)),
            "Missing amount differs from zero");

        Event badMode=synthetic(
            "E989","FORGED","VIP",
            "20.00","FINAL",null,0,true);
        boolean rejected=false;
        try {
            decide(badMode,w);
        } catch (IllegalStateException correct) {
            rejected=true;
        }
        must(rejected,"Unknown mode must fail closed");
    }

    static void golden(
        List<Event> records,
        Map<String,Waiver> waivers
    ) {
        must(records.size()==48,"Expected 48 source rows");
        must(waivers.size()==5,"Expected 5 approved waivers");
        Set<String> seen=new HashSet<>();
        Map<String,Integer> candidateCounts=new HashMap<>();
        Map<String,Integer> actionCounts=new HashMap<>();
        Map<String,Map<String,Integer>> perBatch=new HashMap<>();
        Map<String,Decision> decisionsById=new HashMap<>();

        int comparable=0;
        int incrementalFull=0;
        int actuallyCanaryExposed=0;
        int publishedViolations=0;
        int shadowUnexpectedActions=0;
        int vip=0,standard=0,partner=0;

        for (Event e:records) {
            must(seen.add(e.id()),"Duplicate source event ID");
            Decision decision=decide(e,waivers);
            must(e.goldenStatus().equals(
                decision.candidateStatus()),
                "Candidate differs for "+e.id());
            must(e.goldenAction().equals(
                decision.appliedAction()),
                "Action differs for "+e.id());
            must(CONFIG_VERSION.equals(
                decision.configVersion()),
                "Config provenance missing");
            decisionsById.put(e.id(),decision);

            candidateCounts.merge(
                decision.candidateStatus(),1,Integer::sum);
            actionCounts.merge(
                decision.appliedAction(),1,Integer::sum);
            perBatch.computeIfAbsent(
                e.batch(),key -> new HashMap<>())
                .merge(decision.appliedAction(),1,Integer::sum);

            if ("PASS".equals(decision.candidateStatus())
                || "VIOLATION".equals(
                    decision.candidateStatus())) {
                comparable++;
            }
            if (decision.incrementalIfFull()) {
                incrementalFull++;
            }
            if (decision.canaryExposed()) {
                actuallyCanaryExposed++;
            }
            if ("VIOLATION".equals(
                    decision.candidateStatus())
                && "PUBLISH_BASELINE".equals(
                    decision.appliedAction())) {
                publishedViolations++;
            }
            if ("SHADOW".equals(e.mode())
                && e.legacyOk()
                && !"PUBLISH_BASELINE".equals(
                    decision.appliedAction())) {
                shadowUnexpectedActions++;
            }
            switch (e.tier()) {
                case "VIP" -> vip++;
                case "STANDARD" -> standard++;
                case "PARTNER" -> partner++;
                default -> throw new IllegalStateException(
                    "Unexpected fixture tier");
            }
        }

        must(candidateCounts.getOrDefault("PASS",0)==17
            && candidateCounts.getOrDefault("VIOLATION",0)==19
            && candidateCounts.getOrDefault(
                "EXEMPT_APPROVED",0)==5
            && candidateCounts.getOrDefault(
                "UNKNOWN_NOT_FINAL",0)==4
            && candidateCounts.getOrDefault(
                "INVALID_DECIMAL",0)==1
            && candidateCounts.getOrDefault(
                "INVALID_SCALE",0)==1
            && candidateCounts.getOrDefault(
                "INVALID_RANGE",0)==1,
            "Candidate status totals");
        must(actionCounts.getOrDefault(
                "PUBLISH_BASELINE",0)==37
            && actionCounts.getOrDefault(
                "BLOCK_LEGACY",0)==2
            && actionCounts.getOrDefault(
                "BLOCK_NEW_RULE",0)==8
            && actionCounts.getOrDefault(
                "HOLD_NEW_RULE_REVIEW",0)==1,
            "Applied action totals");

        must(comparable==36
            && incrementalFull==18
            && actuallyCanaryExposed==6
            && publishedViolations==10
            && shadowUnexpectedActions==0,
            "Evaluation/action attribution mismatch");
        must(vip==16 && standard==16 && partner==16,
            "Expected tier composition");

        must(perBatch.get("B01")
              .getOrDefault("PUBLISH_BASELINE",0)==11
              && perBatch.get("B01")
              .getOrDefault("BLOCK_LEGACY",0)==1,
            "B01 shadow behavior");
        must(perBatch.get("B02")
              .getOrDefault("PUBLISH_BASELINE",0)==12,
            "B02 shadow behavior");
        must(perBatch.get("B03")
              .getOrDefault("BLOCK_NEW_RULE",0)==3
              && perBatch.get("B03")
              .getOrDefault("PUBLISH_BASELINE",0)==9,
            "B03 canary behavior");
        must(perBatch.get("B04")
              .getOrDefault("BLOCK_NEW_RULE",0)==5
              && perBatch.get("B04")
              .getOrDefault("HOLD_NEW_RULE_REVIEW",0)==1
              && perBatch.get("B04")
              .getOrDefault("BLOCK_LEGACY",0)==1
              && perBatch.get("B04")
              .getOrDefault("PUBLISH_BASELINE",0)==5,
            "B04 enforce behavior");

        must("BLOCK_LEGACY".equals(
            decisionsById.get("E010").appliedAction())
            && "BLOCK_LEGACY".equals(
              decisionsById.get("E045").appliedAction()),
            "Legacy attribution");
        must("HOLD_NEW_RULE_REVIEW".equals(
            decisionsById.get("E044").appliedAction()),
            "Pending reference must hold in enforced scope");
        must("PUBLISH_BASELINE".equals(
            decisionsById.get("E036").appliedAction()),
            "Canary control group not blocked");

        Map<String,Decision> first=Map.copyOf(decisionsById);
        List<Event> reversed=new ArrayList<>(records);
        Collections.reverse(reversed);
        for (Event e:reversed) {
            must(first.get(e.id()).equals(
                decide(e,waivers)),
                "Pure evaluation must be order independent");
        }
        negativeTests(waivers);

        int actionSum=0;
        for (int count:actionCounts.values()) {
            actionSum+=count;
        }
        must(actionSum==records.size(),
            "Every source event has one applied action");

        System.out.println(
            "input=48 candidate_pass=17 violations=19 "
            +"exempt=5 pending=4 invalid=3");
        System.out.println(
            "actions: publish=37 legacy_block=2 "
            +"new_block=8 new_hold=1");
        System.out.println(
            "comparable=36 violation_rate=19/36 "
            +"incremental_if_full=18");
        System.out.println(
            "canary_exposed=6/12 published_violations=10");
        System.out.println("Golden tests PASS");
    }

    public static void main(String[] args) {
        golden(fixture(),catalog());
    }
}
~~~

### 13.3. Output kỳ vọng

~~~text
input=48 candidate_pass=17 violations=19 exempt=5 pending=4 invalid=3
actions: publish=37 legacy_block=2 new_block=8 new_hold=1
comparable=36 violation_rate=19/36 incremental_if_full=18
canary_exposed=6/12 published_violations=10
Golden tests PASS
~~~

Đây là **expected output qua phân tích fixture**, không phải log từ một lần chạy Java compiler. Mọi `new Event` khớp chính xác các nguồn SQL và golden table; khi kiểm runtime thật, người học phải biên dịch và chạy test trong môi trường riêng.

### 13.4. Vì sao giao diện hai hàm là quan trọng?

Một evaluator thuần có thể được gọi trong:
- SHADOW production nhưng không cấp quyền publish/block;
- offline backfill/simulation;
- canary treatment và control;
- re-evaluation theo policy version mới;
- SQL/Java differential tests.

Nếu evaluator tự gọi `blockOrder(event_id)` ngay khi trả VIOLATION, thì ngay cả khi cấu hình SHADOW, một lỗi config/network có thể làm mất data. Tách router giúp kiểm toán **quy tắc đánh giá** và **quyền hành động** độc lập.

### 13.5. Tính ổn định và giới hạn của ví dụ

- Fixture dùng `bucket` giả lập đã được coordinator cấp; production phải tính bucket từ stable business identity và secret salt/version được kiểm quyền. Không để producer ghi lại bucket từ phía client.
- Các waivers trong Java được kiểm event/date/rule/version/state/approver để tránh miễn trừ tự cấp.
- Quản trị expiry/revocation/tenant scope có thể phức tạp hơn; mô hình này chỉ xác minh một tập năm waivers.
- `LocalDate` đúng cho bản mô phỏng chỉ hiệu lực theo **ngày**, không thay cho temporal as-of có timezone/instant ở hệ thống tiền thật.
- Biến `legacy_ok` là kết quả đã tin cậy của legacy evaluator; trong production phải giữ cùng source snapshot/checkpoint và reason của old gate.
- Không có physical retries trong 48 records; production phải có idempotency keyed theo source event ID + revision và durable action acknowledgments.
- Chạy lại `decide` không gây side effects vì chỉ trả Java record. Hệ thống thật cần transaction/outbox để tránh publish/block đôi.
- Negative tests cố ý dùng forged mode/waiver/tier; chúng là synthetic test cases bổ sung, **không** được cộng vào denominator 48.

## 14. Không đánh đồng finding rate, precision và false-positive risk

### 14.1. Ba tỷ lệ trả lời ba câu hỏi khác nhau

| Metric | Numerator | Denominator | Kết luận hợp lệ |
|---|---|---|---|
| Candidate finding rate | VIOLATION | PASS+VIOLATION | Tỷ lệ rule gắn cờ **trên input so được** |
| Comparable coverage | PASS+VIOLATION | Expected source candidates | Bao nhiêu records đủ điều kiện đánh giá |
| Confirmed false-positive rate trong review | VIOLATION được reviewer xác nhận hợp lệ | VIOLATION đã review có nhãn cuối | Rủi ro **trong reviewed sample**, không tự là toàn population |
| Confirmed false-negative rate trong review | PASS được reviewer chứng minh lẽ ra fail | PASS đã review có nhãn cuối | Rule bỏ sót theo gold truth |
| Blocked-by-new rate | Applied BLOCK_NEW_RULE | Source baseline-eligible exposure | Tác động thực tế, khác candidate rate |
| Review hold rate | Applied HOLD_NEW_RULE_REVIEW | Active-rule exposure | Backlog/uncertainty |
| Actual canary exposure rate | Treatment-group unique identities | Eligible unique identities trong window | Phân phối treatment thực |
| Legacy-block rate | BLOCK_LEGACY | Input | Chỉ liên quan gate hiện có |
| Promotion readiness | Các SLI + approvals/ownership | Change record | Không rút về một tỷ lệ |

Trong fixture, **19/36=52,78%** là finding rate; không hề có independent human truth labels nên **false-positive rate chưa được đánh giá**. Điều này rất quan trọng: có vẻ nhiều vi phạm không đồng nghĩa rule sai, và không có verified false positives không đồng nghĩa false-positive rate bằng0.

### 14.2. SQL minh họa trạng thái adjudication chưa đủ

~~~sql
CREATE TEMP TABLE dq_rollout_review_labels (
    event_id TEXT PRIMARY KEY
       REFERENCES dq_rollout_events(event_id),
    reviewer_role TEXT NOT NULL,
    review_label TEXT NOT NULL CHECK (
      review_label IN (
       'TRUE_VIOLATION',
       'FALSE_POSITIVE',
       'FALSE_NEGATIVE',
       'TRUE_PASS',
       'INCONCLUSIVE'
      )
    ),
    evidence_snapshot_id TEXT NOT NULL,
    reviewed_at TIMESTAMPTZ NOT NULL
);

-- Bảng để trống có chủ ý: fixture không có ground truth từ reviewer.
SELECT
    COUNT(*) FILTER (
      WHERE a.candidate_status='VIOLATION'
        AND r.review_label IN (
          'TRUE_VIOLATION','FALSE_POSITIVE'
        )
    ) AS adjudicated_violations,
    COUNT(*) FILTER (
      WHERE a.candidate_status='VIOLATION'
        AND r.review_label='FALSE_POSITIVE'
    ) AS confirmed_false_positives,
    (
      COUNT(*) FILTER (
        WHERE a.candidate_status='VIOLATION'
          AND r.review_label='FALSE_POSITIVE'
      )::NUMERIC
      / NULLIF(
         COUNT(*) FILTER (
           WHERE a.candidate_status='VIOLATION'
             AND r.review_label IN (
               'TRUE_VIOLATION','FALSE_POSITIVE'
             )
         ),0)
    ) AS reviewed_fp_rate_or_null
FROM dq_rollout_actions AS a
LEFT JOIN dq_rollout_review_labels AS r
  ON r.event_id=a.event_id;
~~~

Kỳ vọng: `adjudicated_violations=0`, `confirmed_false_positives=0`, và `reviewed_fp_rate_or_null=NULL`. Tỷ lệ NULL ở đây mang ý nghĩa **NOT_ASSESSED**, không phải “0% false positives”.

### 14.3. Review sample phải không thiên lệch

Một quy trình review có thể:
1. Random/stratified sample candidate VIOLATION theo tier/source/time/reason.
2. Lấy mẫu candidate PASS để tìm **false negatives**, tránh chỉ xác minh lỗi.
3. Include edge cohorts: VIP campaign, pending references, late revisions, account migrations.
4. Dùng reviewer độc lập hoặc dual adjudication cho high-risk cases.
5. Khóa reference/cutoff/policy version trước khi nhãn "true/false" có nghĩa.
6. Báo selection design, n, n_disputed, unresolved, confidence interval và affected business value.
7. Escalate confirmed false blocks hoặc drift; tránh tự tune threshold trên một mẫu mà chưa test holdout.
8. Giữ lịch sử review quyết định cũ khi reference được corrected, kèm restatement.

Một trường hợp VIOLATION có waiver catalog bị thiếu có thể thành false-positive **sau khi nguồn authoritative xác nhận ngoại lệ đã được phê duyệt từ trước**; không tự coi là false positive chỉ vì người sở hữu đơn hàng phản đối.

### 14.4. Golden classification không thay independent review

Trong bài, expected statuses trong bảng 6.2 được tính từ **rule contract của fixture**; chúng xác minh **code đúng theo đặc tả**, không xác minh đặc tả là đúng với nhu cầu nghiệp vụ. STEP 6 academic QA, review business policy và phê duyệt production vẫn là công việc khác.

## 15. Phân nhóm canary và phép so với control

### 15.1. Hash assignment và đơn vị ổn định

Một rollout thật nên chọn treatment bằng một hàm ổn định trên **business identity**, ví dụ:

~~~text
canonical_key = tenant_id || "|" || business_order_id
assignment = HMAC_SHA256(secret_seed_version, canonical_key)
bucket = uniform_integer_0_to_9999(assignment)
treatment = (bucket < configured_cutoff)
~~~

Đây là **mô tả thuật toán**, không phải HMAC code đã thực thi. Phải định nghĩa cách chuyển bytes→unsigned integer để không có modulo bias đáng kể; không dùng client-supplied hash bucket, raw PII trong logs hay RNG mỗi retry. Khi thay seed cần versioning/migration plan vì phân nhóm có thể đảo.

Nếu nghiệp vụ cùng khách hàng bị ảnh hưởng bởi nhiều orders liên quan, có thể cần **customer-level assignment** để tránh contamination; nhưng khi đó ratio tính trên customer vs order có thể khác nhau. Phải nêu **unit of assignment** và **unit of measurement**.

### 15.2. Một canary không cần đúng tỷ lệ đến từng record

B03 có12 events, six in buckets0/1. Target hash-space20%, realized sample50%. Với sample nhỏ, tỷ lệ dao động mạnh. Không báo:
- "20% đơn đã chặn" chỉ dựa vào expression `bucket<2`;
- "canary thành công" vì không có production outage trong 6 records synthetic;
- "false-positive rate=0" vì chưa có reviewer.

Phải kiểm realized assignment fraction, treatment/control balance theo tier, source, error history và temporal behavior. Nếu skew nặng, cần điều chỉnh design hoặc kéo dài observation period, không thay bucket của event đã xử lý một cách không có kiểm soát.

### 15.3. Bẫy so tỷ lệ sau khi canary tự chặn

Nếu đo downstream table:
- Tập treatment thiếu các records bị block.
- Control giữ nguyên records.
- So `average_discount` trên published treatment vs published control sẽ bị **selection bias**: rule đã thay đổi population.
- Muốn đánh giá tác động phải bắt đầu từ **pre-routing source cohort**, ghi tất cả decisions kể cả blocked/held, và tính intents-to-treat outcome.
- Với business KPIs cần kiểm các yếu tố khác cùng thay đổi trong window, sample size và confounders.
- Không kết luận trực tiếp một chênh lệch là do rule nếu source cohorts/time windows không tương đương.

### 15.4. Adjudication và canary stop rules

Các điều kiện dừng có thể bao gồm:
- Bất kỳ **confirmed false block** ở critical data product.
- New blocked/held rate vượt error budget có owner xác nhận.
- Source population mismatch, input loss, missing output acknowledgments.
- P99 latency hoặc source lag vượt SLO, backpressure không bounded.
- Reference PENDING tăng hoặc waiver catalog unavailable.
- Discrepancy SQL vs Java, rule version mismatch, corrupted audit evidence.
- Canary exposure vượt phạm vi phê duyệt.
- Không có on-call/rollback authority.

Stop rule nên có **threshold, measured window, minimum sample, severity, who can trigger và action after trigger**; một người không thể sửa gate thresholds tùy tiện để tiếp tục promotion.

## 16. Feature flag, risk approvals và versioning

### 16.1. Không thể để producer tự bật ENFORCE

Tách trusted rollout config khỏi payload:

~~~yaml
rule_id: DQ_DISCOUNT_CAP_V1
config_version: sim-rollout-v1
business_owner: synthetic-discount-policy-owner
data_steward: synthetic-data-steward
platform_owner: synthetic-dq-platform
dataset: order_discount_events
grain: source_event_id+revision
candidate_reference: finalized_tier_policy_snapshot
mode: SHADOW
canary:
  unit_of_assignment: order_id
  bucket_space: 10000
  target_fraction: "0.02"
  seed_key_version: hmac-assignment-v1
  exposure_approved: false
  note: Synthetic policy example, not an enabled release
action_router:
  legacy_gates_always_apply: true
  unknown_in_enforced_scope: HOLD_NEW_RULE_REVIEW
  invalid_in_enforced_scope: HOLD_NEW_RULE_REVIEW
  confirmed_violation_in_enforced_scope: BLOCK_NEW_RULE
evidence:
  immutable_decision_log: required
  source_snapshot_and_rule_version: required
  no_side_effects_in_shadow: required
rollback:
  allowed_target: SHADOW
  do_not_disable_legacy: true
  require_replay_approval: true
~~~

Đây là **ví dụ YAML trong bài**, không phải file config mà worker cần ghi. Cấu hình minh họa có `mode=SHADOW`; B03/B04 trong fixture là **rehearsal** để kiểm router, không phải config này đã bật production. Tỷ lệ `target_fraction=0.02` là ví dụ thận trọng cho một release khác, **không** phải bucket<2/10 của fixture. Không sử dụng hai giá trị này như một policy duy nhất nếu chưa có mapping/approval riêng.

### 16.2. Các quyền cần tách

| Hành động | Ai được phép |
|---|---|
| Đề xuất rule version | Data engineering/rule author |
| Phê duyệt business semantics/cap | Business owner |
| Phê duyệt nguồn reference/waiver catalog | Data steward/source owner |
| Đánh giá false-positive impact | Independent reviewers |
| Cho phép CANARY | Business + steward + SRE theo risk tier |
| Cho phép ENFORCE | Change approver/data product owner |
| Bật rollback khẩn cấp | On-call/SRE được phân quyền |
| Release held/blocked data | Authorized business/data owner, audited workflow |
| Thay waiver/exception | Authorized approver; không phải event producer |
| Đóng incident và restate historical results | Owner với audit evidence |

Quyền ký waiver **không** đồng nghĩa quyền tự approve chuyển mode. Người tạo rule không nên là người duy nhất đánh dấu rule đã pass review.

### 16.3. Version hóa ít nhất bốn lớp

- **Source schema/contract version:** ý nghĩa discount field/tier/source event.
- **Rule version:** threshold, precedence, applicability và waiver semantics.
- **Reference/waiver version:** snapshot/cutoff/source-of-truth trạng thái.
- **Rollout config version:** OFF/SHADOW/CANARY/ENFORCE, treatment fraction, seed, signer, start/end.

Một production decision nên lưu cả bốn, cùng code artifact digest và evaluator timestamp. Khi policy đổi, phải re-evaluate hoặc restate có version; không overwrite lịch sử as-was-known rồi gây ra dashboard không thể tái lập.

## 17. Triển khai theo pha với release checklist có điều kiện dừng

### 17.1. Pha thiết kế và offline verification

1. Mô tả use case và ảnh hưởng nếu FALSE BLOCK/false accept.
2. Xác định grain/source events, expected manifest, duplicates/revisions.
3. Chốt rule contract cho từng tier, reference finality và scale.
4. Chốt waivers có scope, validity, expiry, signer, audit.
5. Chạy SQL/Java differential tests với golden và data distribution edge.
6. Chọn SLI/SLO, error budget, rollback triggers và on-call.
7. Xây idempotent action router/ledger tách khỏi evaluator.
8. Đảm bảo code SHADOW không có quyền block/publish.
9. Định nghĩa test cohorts và privacy controls.
10. Có risk record; chưa cần bật mode nếu thiếu approval.

### 17.2. Pha SHADOW

1. Rollout config ký SHADOW, giữ all legacy gates.
2. Đọc source immutable cùng snapshot, tạo candidate status nhưng không action.
3. Kiểm input vs output evaluation conservation và pending/invalid coverage.
4. Review sample flagged và passed, stratify theo tier/source/time.
5. Theo dõi additional CPU/p99 latency, writer queue, reference lookup, watermarks.
6. Phát hiện source-specific issues/false positives, sửa rule hoặc catalog với version mới.
7. Repeat observation window nếu rule/reference thay đổi đáng kể.
8. Lưu quyết định *would-block* cùng evidence nhưng không gửi downstream deletion.
9. Chuẩn bị rollback drill và release path cho dữ liệu held.
10. Chỉ đề xuất CANARY khi gate và reviewer approval đạt.

### 17.3. Pha CANARY

1. Bật cho một population nhỏ/low-risk đã approved, cùng stable assignment.
2. Xác minh actual exposure, không chỉ target fraction.
3. Đếm blocked, held, published, legacy blocks theo cùng source population.
4. So treatment/control với pre-routing denominators.
5. Giới hạn automatic block rate/error budget và on-call notifications.
6. Có policy xử lý reference unavailable; không cho silent fallback.
7. Test kill switch và audit before wider rollout.
8. Không tăng tỷ lệ khi thấy xác nhận false block hoặc missing evidence.
9. Chỉ sau nhiều windows được kiểm đủ/approved mới cân nhắc tăng scope.
10. Giữ active incidents nếu false-positive source unresolved.

### 17.4. Pha ENFORCE

1. Dùng frozen rule/reference/canary config đã sign off.
2. Bảo vệ full published population chỉ trong approved scope.
3. Monitor first-hours and first-cycle heightened alerts, affected cohorts and data freshness.
4. Giữ sample review và periodic false-negative check.
5. Tracking automatic blocks vs manual overrides/waivers.
6. Checkpoint and idempotency ensure no double-action.
7. Có tiêu chí rollback được kiểm bằng drill, không chỉ tài liệu.
8. Record deployment decision, reviewer, scope, time and rollback link.
9. Reassess policy khi seasonal drift/business changes.
10. Không đóng incident ngay khi rule chạy thành công nếu dữ liệu held vẫn tồn đọng.

**Kết luận release cho fixture này:** không đủ bằng chứng để qua gate SHADOW, vì reference PENDING4/48, coverage chỉ75% và finding rate≈52,78%; **B03/B04 là dữ liệu rehearsal của router**. Không dùng những kết quả mô phỏng đó làm justification để bật CANARY/ENFORCE cho dữ liệu thực.

## 18. Backpressure, SLA và thất bại của shadow observer

### 18.1. Shadow không được gây biến đổi đường dữ liệu

Nếu shadow evaluator dùng chung thread/queue không giới hạn với source ingress, một lỗi diagnostic sink có thể làm:
- Source consumption chậm lại hoặc tắc.
- Container OOM vì lưu vô hạn evidence/sample objects.
- Source checkpoint tiến nhưng evidence không commit.
- Một batch bị đánh giá thiếu nhưng dashboard vắng rows bị hiểu là0 VIOLATION.
- Producers retry làm physical deliveries tăng; hành động bị lặp nếu không idempotent.

Bởi vậy **tách critical path khỏi optional observation path**. Trong SHADOW, để thỏa non-blocking có thể dùng bounded queue, independent worker/resource budget, timeout, circuit breaker, overload mode chỉ giảm diagnostic samples, **không** bỏ essential audit theo một policy đã tuyên bố bảo toàn bằng chứng.

### 18.2. Thiết kế queue và sink outage

~~~text
Immutable input / source replay-log
  +--> Baseline path -> current gate -> publication
  |
  +--> Shadow candidate evaluator (isolated budget)
         +--> essential counters + durable ledger
         +--> bounded redacted diagnostic sample queue
                 |
                 +--> healthy sink -> stored samples
                 +--> slow sink -> bounded retry/spill/drop-sample-only
~~~

Nếu **essential ledger** không ghi được, cần signal `ERROR_EVALUATING` và chính sách failure/hold phù hợp; không được giả đã giám sát đủ. Nếu diagnostic samples được phép bỏ vì quota, số candidate findings vẫn được counter đầy đủ. Việc không làm block trong SHADOW không đồng nghĩa “được phép im lặng mất mọi evidence”.

### 18.3. SLA và nguồn chậm

Có ba kiểu "độ trễ":
- Event time của discount event theo nghiệp vụ.
- Ingestion/processing time của pipeline.
- Reference catalog finalized/available time.

Reference PENDING có thể biến từ UNKNOWN sang PASS/VIOLATION sau đó; muốn so với kết quả trước phải version assessment. Watermark/manifest FINAL có nghĩa một cửa sổ **đủ điều kiện xác nhận** theo hợp đồng, không phải nguồn đã gửi hết mọi record không thể có correction sau này.

### 18.4. Test sự cố bắt buộc

| Inject fault | Kết quả cần |
|---|---|
| Shadow diagnostics object store timeout | Legacy publication không bị block bởi new rule |
| Shadow evaluator exception | Record evaluation ERROR, monitor coverage giảm; không trả PASS |
| Reference catalog delayed | UNKNOWN_NOT_FINAL, không business VIOLATION |
| Waiver catalog unreachable | Không tự EXEMPT; review/UNKNOWN/ERROR tùy contract |
| Event replay đồng nhất | Một logical outcome/idempotent action |
| Same ID nhưng conflicting payload | HOLD_CONFLICT, không last-write-wins |
| CANARY canary bucket spoofed by event producer | Reject; coordinator quyết định |
| ENFORCE writer ack lost | Retry idempotently, không double-block |
| Emergency rollback to SHADOW | Stop new-rule actions; legacy gates remain |
| Backpressure unbounded queue | Test phải FAIL capacity acceptance |
| Metric sink gaps | Source reconciliation báo missing evaluation, không zero finding |
| Policy reference version mismatch | Stop/UNKNOWN, không đổi ngưỡng mù |
| Source schema drift | Parser/contract invalid, không tự coerce |

## 19. Rollback không giống việc cho phép lại mọi dữ liệu

### 19.1. Trình tự rollback chuẩn

Giả sử B03 canary thật phát hiện confirmed false block:
1. On-call kích hoạt emergency stop theo quyền và incident ID.
2. Chuyển **rollout config của rule mới** từ CANARY/ENFORCE về SHADOW/OFF, giữ code/legacy control nguyên.
3. Xác minh từng sink đã nhận config version mới; không dựa vào one-node acknowledgment.
4. Ngừng tạo BLOCK_NEW_RULE/HOLD_NEW_RULE_REVIEW mới sau kill-switch propagation.
5. Ghi freeze marker/cutoff, source offsets và blocked/held inventory.
6. **Không** tự publish tất cả dữ liệu blocked. Xác định records nào hợp lệ bằng authoritative review.
7. Với confirmed false block: release/reprocess bằng transaction idempotent, có business approval và downstream reconciliation.
8. Với confirmed true violation: tiếp tục giữ quarantine/incident; rollback rule không làm dữ liệu đó tự hợp lệ.
9. Đối soát source→published/blocked/held/released counts để không mất records.
10. Ghi root cause, false-positive reason, remediation, re-test, revised policy version và quyết định khi nào quay SHADOW.

### 19.2. Rollback phải có hai quan sát riêng

- **Configuration rollback succeeded:** router đã trở về SHADOW và không tạo block mới.
- **Data recovery succeeded:** những records bị chặn nhầm được review và khôi phục đúng, không đếm đôi hoặc bỏ sót.

Hai việc không tương đương. Một lệnh đổi feature flag thành công nhưng 1000 orders vẫn held vô hạn là **rollback chưa hoàn tất về mặt nghiệp vụ**.

### 19.3. Hành vi đối với các loại dữ liệu đã bị xử lý

| Trạng thái trước rollback | Sau rollback cần làm gì? |
|---|---|
| Published trong SHADOW | Giữ unchanged; không retroactive block |
| Candidate VIOLATION ngoài canary nhưng published | Evidence + optional review, không block ngược tự động |
| BLOCK_LEGACY | **Vẫn giữ block**; không được tắt gate cũ |
| BLOCK_NEW_RULE confirmed true | Có thể giữ hold/quarantine theo contract |
| BLOCK_NEW_RULE confirmed false | Authorized release + idempotent replay + restatement |
| HOLD_NEW_RULE_REVIEW | Resolve source/reference finality và business authority |
| Waiver APPROVED | Giữ audit, TTL, revoke/version workflow |
| EVALUATOR_ERROR | Reprocess/measure missing evaluations, không cho PASS giả |

## 20. Continuous improvement sau shadow và enforcement

### 20.1. Tìm root cause, không chỉ hạ ngưỡng để dashboard xanh

Khi shadow cho thấy tỷ lệ VIOLATION cao:
- Có phải producer thực sự gửi discount sai?
- Có phải cap không còn đúng cho chiến dịch mùa vụ?
- Một nhóm VIP có waiver được phép nhưng catalog chưa đồng bộ?
- Data drift do source đổi format/currency/tenant?
- Reference snapshot PENDING khiến nhiều records không comparable?
- Có replay/double ingest làm counts tăng?
- Có vấn đề rounding/scale hoặc field mapping?
- Rule đang chạy ở sai grain order vs line-item?
- Có false-positive adjudicated evidence hay chỉ cảm giác “số cao quá”?
- Business impact nếu reject đúng 19/36 có được chấp nhận?

Không chọn threshold mới chỉ để VIOLATION rate giảm mà không có approval. Thay rule là **new version**, chạy shadow lại, so counterfactual trên cùng stable historical snapshots để biết change impact.

### 20.2. Measure–learn–change loop

~~~mermaid
flowchart LR
  A["Observe-only evaluation"] --> B["Reliable evidence + coverage"]
  B --> C["Stratified adjudication"]
  C --> D{"Contract/threshold correct?"}
  D -->|No| E["Change proposal + approvals"]
  E --> F["New version + golden regression"]
  F --> A
  D -->|Yes| G["Canary rehearsal + guardrails"]
  G --> H{"Approved promotion gates pass?"}
  H -->|No| I["Stop / rollback / RCA"]
  I --> A
  H -->|Yes| J["Limited enforcement"]
  J --> K["Drift, SLO, periodic review"]
  K --> A
~~~

### 20.3. SLO và hậu kiểm định kỳ

Một release đã ENFORCE cũng có thể cần quay SHADOW sau:
- Source implementation/schema thay đổi.
- Reference waiver catalog mất tính sẵn sàng.
- False-positive incidents tăng.
- New tier/country/business purpose xuất hiện.
- DQ evaluator p99 latency vượt SLO.
- Input completeness/reference finality xuống dưới ngưỡng.
- Risk appetite thay đổi hoặc regulation/contract cập nhật.

Nên có owner cho từng alert và đánh giá chu kỳ; không coi rule “đã deploy một lần” là hết nhiệm vụ.

## 21. Bài tập thực hành A–AD có lời giải

### Bài tập A — Bảo toàn population

Tập dữ liệu có48 events. Các actual actions là37 published,2 legacy-blocked,8 new-blocked và1 new-held.

**Lời giải:** \(37+2+8+1=\mathbf{48}\). Nếu tổng không bằng input logical event population, phải điều tra missing outcomes, double actions hoặc retry, không tự coi phần thiếu là pass.

### Bài tập B — VIOLATION khác thực sự BLOCK

Có19 candidate VIOLATION nhưng chỉ8 lần BLOCK_NEW_RULE.

**Lời giải:** Candidate status được tính **không phụ thuộc mode**; trong SHADOW/control group có finding nhưng action không đổi. Việc chỉ8 block là đúng router fixture, không thể lấy8 làm tổng lỗi nghiệp vụ.

### Bài tập C — Legacy gate trong SHADOW

E010 có candidate VIOLATION, mode SHADOW nhưng `legacy_ok=false`.

**Lời giải:** **BLOCK_LEGACY**, không phải PUBLISH_BASELINE hay BLOCK_NEW_RULE. SHADOW không làm thay đổi gate hiện hành.

### Bài tập D — Shadow B01 có bao nhiêu findings?

B01 có5 candidate VIOLATION, một trong số đó E010 đã bị legacy block.

**Lời giải:** **5 findings**, nhưng chỉ **4 findings đi tới PUBLISH_BASELINE**, còn1 BLOCK_LEGACY. New rule không phát sinh block/hold nào.

### Bài tập E — Shadow B02 có bao nhiêu publication?

B02 gồm12 records và tất cả legacy_ok=true.

**Lời giải:** Cả **12 PUBLISH_BASELINE**, dù có4 VIOLATION,1 UNKNOWN,1 INVALID. Đây là shadow non-blocking cho rule mới, không chứng minh data product PASS.

### Bài tập F — Comparable coverage

Candidate PASS17, VIOLATION19, input48.

**Lời giải:** Comparable=**36**, coverage \(36/48=\mathbf{75\%}\). Phải báo12 không comparable gồm5 exempt,4 pending,3 invalid, không bỏ chúng khỏi input denominator.

### Bài tập G — Violation rate among comparable

Có19 VIOLATION trong36 comparable.

**Lời giải:** \(19/36\approx\mathbf{52,78\%}\). Đây là **finding rate**, không phải false-positive rate. Tỷ lệ này cao hơn ngưỡng promotion mẫu1%, cần dừng điều tra.

### Bài tập H — Các nguyên nhân chưa so được

5 EXEMPT_APPROVED,4 UNKNOWN_NOT_FINAL,3 INVALID.

**Lời giải:** Tổng **12** records khác PASS/VIOLATION. Miễn trừ được duyệt là trạng thái riêng, không tự gộp vào PASS; pending reference và parser errors không là confirmed violation.

### Bài tập I — Kiểm lỗi scale khác lỗi range

E011 có `oops`; E023 có `-1.00`; E032 có `30.001`.

**Lời giải:** Lần lượt **INVALID_DECIMAL**, **INVALID_RANGE**, **INVALID_SCALE**. Không `TRIM` hoặc `ROUND` để biến input malformed thành data hợp lệ khi chưa có contract normalization.

### Bài tập J — Nhầm bucket target với actual exposure

B03 có bucket0/1 trên10 buckets, nhưng trong12 rows có6 buckets0/1.

**Lời giải:** 2/10=**20% hash space** (target theo assignment uniform), song actual exposure=**6/12=50%** trong fixture. Không tuyên bố đã xử lý 20% traffic khi thực tế chạm50%.

### Bài tập K — Canary block mới

Các records trong canary bucket0/1 vi phạm cap là E025,E029,E033.

**Lời giải:** **3 BLOCK_NEW_RULE** ở B03. E026,E030,E034 ở treatment nhưng PASS, nên vẫn PUBLISH_BASELINE.

### Bài tập L — Hai violation ngoài canary

E028 STANDARD21.00 bucket3 và E031 VIP60.00 bucket2.

**Lời giải:** **VIOLATION** candidate nhưng **PUBLISH_BASELINE** theo canary control group. Findings vẫn cần evidence, không được mất vì không bị chặn.

### Bài tập M — ENFORCE new blocks

B04 vi phạm ở E038,E040,E042,E046,E048.

**Lời giải:** **5 BLOCK_NEW_RULE**. Đây là kết quả **rehearsal** của config ENFORCE, không phải approval dùng thật.

### Bài tập N — Pending reference trong ENFORCE

E044 reference_state=PENDING, discount60.00 của VIP.

**Lời giải:** **UNKNOWN_NOT_FINAL** và **HOLD_NEW_RULE_REVIEW** trong phạm vi active. Không chứng minh VIOLATION dù60>50 vì reference/policy evidence chưa FINAL.

### Bài tập O — Legacy block dù candidate PASS

E045 discount39.00 ở PARTNER, cap40, legacy_ok=false.

**Lời giải:** Candidate **PASS**, applied action **BLOCK_LEGACY**. Không gọi E045 “false-positive của rule mới”, vì rule mới không quyết định block nó.

### Bài tập P — APPROVED waiver scope

E007 có waiver APP-001 được duyệt đúng event/date/rule; discount55.00 của VIP vượt cap50.

**Lời giải:** **EXEMPT_APPROVED**, không phải VIOLATION/PASS mặc định. Waiver không xóa raw discount; cần audit approver, expiry, scope.

### Bài tập Q — Waiver giả mạo

Một event E999 mang APP-001 của E007, muốn bỏ qua discount70.00.

**Lời giải:** **INVALID_WAIVER** vì approval không khớp event identity, dù mã waiver tồn tại. Trong ENFORCE, router minh họa **HOLD_NEW_RULE_REVIEW**; không được exempt chỉ do input text bắt đầu bằng APP.

### Bài tập R — Candidate full-enforce count

Có19 VIOLATION, trong đó E010 vốn đã bị legacy block.

**Lời giải:** `would_block_if_full=19`, nhưng **incremental block to baseline if full=18**. Nếu gộp thành19 “newly blocked records”, tác động bị đếm thừa1.

### Bài tập S — Violation vẫn published

Có8 VIOLATION được published trong hai SHADOW batches và2 ngoài canary treatment.

**Lời giải:** **10** findings VIOLATION vẫn có actual action PUBLISH_BASELINE. Đây là **đúng chức năng observe-only/control**, không được xóa evidence, cũng không tự retroactive block.

### Bài tập T — Source checksum và mẫu số

Một worker lỗi khi parse một event nhưng dashboard không có row candidate cho event đó.

**Lời giải:** Source input vẫn tính trong expected48, evaluator coverage giảm; ghi **EVALUATOR_ERROR/UNKNOWN**, reconcile source IDs và checkpoint. Không tạo PASS cho missing evaluation.

### Bài tập U — False-positive rate từ fixture

Fixture có19 candidate VIOLATION và không có reviewer gold labels.

**Lời giải:** **Không xác định được** false-positive rate. Không tính 0/19 hay19/19; cần independent adjudication cho reviewed examples với evidence/denominator được nêu rõ.

### Bài tập V — Cần review cả candidate PASS

Nếu chỉ review 19 flagged records, có biết rule bỏ sót bao nhiêu violation không?

**Lời giải:** **Không.** Cần sample candidate PASS và independent truth để đo false negatives, đặc biệt low-volume cohorts và source drift.

### Bài tập W — SOURCE PENDING trước khi promotion

Có4 records UNKNOWN_NOT_FINAL trong48 inputs.

**Lời giải:** Với gate mẫu yêu cầu finality100%, promotion phải **STOP_NOT_FINAL_OR_INCOMPLETE** trước cả khi xét 19/36 finding rate. Các batch CANARY/ENFORCE chỉ là mô phỏng, không đạt approval.

### Bài tập X — New rule rollback có được bỏ legacy gate?

Khi emergency rollback, E010/E045 vốn bị legacy block.

**Lời giải:** **Không.** Kill switch chỉ tắt tác động của **rule mới**. Legacy gates còn hiệu lực, source states vẫn có audit.

### Bài tập Y — Records đã bị block nhầm sau rollback

Một canary record bị xác nhận false block do reference thiếu exception.

**Lời giải:** Chuyển config về SHADOW chỉ chặn phát sinh block mới; record đã bị chặn cần **authorized review/release/replay idempotent**, không tự publish toàn bộ quarantined data.

### Bài tập Z — SHA/HMAC assignment theo record hay business identity?

Physical delivery retry làm source_event_id thay nhưng vẫn cùng business order.

**Lời giải:** Nếu muốn stable treatment theo business, hash **canonical business entity key + seed version**, không random theo delivery, để không một order vào treatment rồi control khi retry. Unit of assignment phải ghi trong config.

### Bài tập AA — Điều gì sai khi so treatment/control sau publication?

Treatment group đã block3 records, control group vẫn publish toàn bộ.

**Lời giải:** Tỷ lệ lỗi/số lượng trên **published-only** có selection bias. Phải so trên **pre-routing source population** và giữ mọi treatment/control outcome, bao gồm blocked/held.

### Bài tập AB — Shadow observer gây nghẽn source

Optional diagnostic sample writer chậm làm queue vô hạn rồi block source ingestion.

**Lời giải:** Đây là **vi phạm mục tiêu shadow non-intrusive**, dù router không gửi BLOCK_NEW_RULE. Tách budget/queue, bounded retries, isolate paths, alert failures; không âm thầm bỏ essential audit ledger.

### Bài tập AC — Approved waiver hết hiệu lực

Waiver APP-003 bị revoked trước event_date E035, nhưng producer vẫn gửi mã đó.

**Lời giải:** Candidate không thể EXEMPT_APPROVED; **INVALID_WAIVER** hoặc trạng thái policy error theo contract. Trong active scope cần HOLD/REVIEW; thay config/waiver phải có version và audit.

### Bài tập AD — Khi nào được ENFORCE thật?

B01/B02 có9 candidate VIOLATION; source reference chưa FINAL đầy đủ, false positives chưa được review, 75% coverage trên toàn fixture.

**Lời giải:** **Chưa đủ điều kiện**. Cần source/reference completeness, adjudication, representative observation, SLO/budget tests, sign-offs, rollback drill rồi canary theo scope được duyệt. B03/B04 là *diễn tập router*, không phải bằng chứng promotion.

## 22. Golden tests G01–G50 và truy vấn so từng event

### 22.1. Ma trận G01–G48: status và action là hai cột khác nhau

Mỗi test bắt buộc **đúng cả candidate status lẫn applied action**. Nếu chỉ so overall totals, chương trình có thể tráo hành động giữa hai events mà tổng vẫn bằng. Bảng được xác định bằng fixture và rule contract; người học đối chiếu với cả PostgreSQL và Java.

| ID | Event / batch / tier | Candidate expected | Applied action expected |
|---|---|---|---|
| G01 | E001 / B01 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G02 | E002 / B01 / STANDARD | `VIOLATION` | `PUBLISH_BASELINE` |
| G03 | E003 / B01 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G04 | E004 / B01 / STANDARD | `VIOLATION` | `PUBLISH_BASELINE` |
| G05 | E005 / B01 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G06 | E006 / B01 / VIP | `VIOLATION` | `PUBLISH_BASELINE` |
| G07 | E007 / B01 / VIP | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G08 | E008 / B01 / VIP | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| G09 | E009 / B01 / PARTNER | `PASS` | `PUBLISH_BASELINE` |
| G10 | E010 / B01 / PARTNER | `VIOLATION` | `BLOCK_LEGACY` |
| G11 | E011 / B01 / PARTNER | `INVALID_DECIMAL` | `PUBLISH_BASELINE` |
| G12 | E012 / B01 / PARTNER | `VIOLATION` | `PUBLISH_BASELINE` |
| G13 | E013 / B02 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G14 | E014 / B02 / STANDARD | `VIOLATION` | `PUBLISH_BASELINE` |
| G15 | E015 / B02 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G16 | E016 / B02 / STANDARD | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| G17 | E017 / B02 / VIP | `VIOLATION` | `PUBLISH_BASELINE` |
| G18 | E018 / B02 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G19 | E019 / B02 / VIP | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G20 | E020 / B02 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G21 | E021 / B02 / PARTNER | `VIOLATION` | `PUBLISH_BASELINE` |
| G22 | E022 / B02 / PARTNER | `PASS` | `PUBLISH_BASELINE` |
| G23 | E023 / B02 / PARTNER | `INVALID_RANGE` | `PUBLISH_BASELINE` |
| G24 | E024 / B02 / PARTNER | `VIOLATION` | `PUBLISH_BASELINE` |
| G25 | E025 / B03 / STANDARD | `VIOLATION` | `BLOCK_NEW_RULE` |
| G26 | E026 / B03 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G27 | E027 / B03 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G28 | E028 / B03 / STANDARD | `VIOLATION` | `PUBLISH_BASELINE` |
| G29 | E029 / B03 / VIP | `VIOLATION` | `BLOCK_NEW_RULE` |
| G30 | E030 / B03 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G31 | E031 / B03 / VIP | `VIOLATION` | `PUBLISH_BASELINE` |
| G32 | E032 / B03 / VIP | `INVALID_SCALE` | `PUBLISH_BASELINE` |
| G33 | E033 / B03 / PARTNER | `VIOLATION` | `BLOCK_NEW_RULE` |
| G34 | E034 / B03 / PARTNER | `PASS` | `PUBLISH_BASELINE` |
| G35 | E035 / B03 / PARTNER | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G36 | E036 / B03 / PARTNER | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| G37 | E037 / B04 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G38 | E038 / B04 / STANDARD | `VIOLATION` | `BLOCK_NEW_RULE` |
| G39 | E039 / B04 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G40 | E040 / B04 / STANDARD | `VIOLATION` | `BLOCK_NEW_RULE` |
| G41 | E041 / B04 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G42 | E042 / B04 / VIP | `VIOLATION` | `BLOCK_NEW_RULE` |
| G43 | E043 / B04 / VIP | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G44 | E044 / B04 / VIP | `UNKNOWN_NOT_FINAL` | `HOLD_NEW_RULE_REVIEW` |
| G45 | E045 / B04 / PARTNER | `PASS` | `BLOCK_LEGACY` |
| G46 | E046 / B04 / PARTNER | `VIOLATION` | `BLOCK_NEW_RULE` |
| G47 | E047 / B04 / PARTNER | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G48 | E048 / B04 / PARTNER | `VIOLATION` | `BLOCK_NEW_RULE` |
| G49 | Tổng nguồn/status/action | **48 input; PASS17, VIOLATION19, EXEMPT5, PENDING4, INVALID3** | **PUBLISH37, LEGACY2, NEWBLOCK8, HOLD1** |
| G50 | Promotion readiness | **36/48 comparable; 19/36 finding; 4 PENDING; no reviewer truth** | **STOP, not approved; B03/B04 rehearsal only** |

### 22.2. SQL expected-values regression theo 48 event IDs

~~~sql
WITH expected (
    event_id,expected_status,expected_action
) AS (
 VALUES
    ('E001', 'PASS', 'PUBLISH_BASELINE'),
    ('E002', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E003', 'PASS', 'PUBLISH_BASELINE'),
    ('E004', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E005', 'PASS', 'PUBLISH_BASELINE'),
    ('E006', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E007', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E008', 'UNKNOWN_NOT_FINAL', 'PUBLISH_BASELINE'),
    ('E009', 'PASS', 'PUBLISH_BASELINE'),
    ('E010', 'VIOLATION', 'BLOCK_LEGACY'),
    ('E011', 'INVALID_DECIMAL', 'PUBLISH_BASELINE'),
    ('E012', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E013', 'PASS', 'PUBLISH_BASELINE'),
    ('E014', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E015', 'PASS', 'PUBLISH_BASELINE'),
    ('E016', 'UNKNOWN_NOT_FINAL', 'PUBLISH_BASELINE'),
    ('E017', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E018', 'PASS', 'PUBLISH_BASELINE'),
    ('E019', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E020', 'PASS', 'PUBLISH_BASELINE'),
    ('E021', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E022', 'PASS', 'PUBLISH_BASELINE'),
    ('E023', 'INVALID_RANGE', 'PUBLISH_BASELINE'),
    ('E024', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E025', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E026', 'PASS', 'PUBLISH_BASELINE'),
    ('E027', 'PASS', 'PUBLISH_BASELINE'),
    ('E028', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E029', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E030', 'PASS', 'PUBLISH_BASELINE'),
    ('E031', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E032', 'INVALID_SCALE', 'PUBLISH_BASELINE'),
    ('E033', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E034', 'PASS', 'PUBLISH_BASELINE'),
    ('E035', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E036', 'UNKNOWN_NOT_FINAL', 'PUBLISH_BASELINE'),
    ('E037', 'PASS', 'PUBLISH_BASELINE'),
    ('E038', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E039', 'PASS', 'PUBLISH_BASELINE'),
    ('E040', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E041', 'PASS', 'PUBLISH_BASELINE'),
    ('E042', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E043', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E044', 'UNKNOWN_NOT_FINAL', 'HOLD_NEW_RULE_REVIEW'),
    ('E045', 'PASS', 'BLOCK_LEGACY'),
    ('E046', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E047', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E048', 'VIOLATION', 'BLOCK_NEW_RULE')
)
SELECT
    e.event_id,
    e.expected_status,a.candidate_status AS actual_status,
    e.expected_action,a.applied_action AS actual_action
FROM expected AS e
LEFT JOIN dq_rollout_actions AS a
  ON a.event_id=e.event_id
WHERE a.event_id IS NULL
   OR a.candidate_status
        IS DISTINCT FROM e.expected_status
   OR a.applied_action
        IS DISTINCT FROM e.expected_action
ORDER BY e.event_id;
~~~

Kỳ vọng **0 rows**. Nếu có sai khác, kiểm source fixture, baseline legacy state, reference finality, waiver catalog, candidate precedence, canary bucket/mode và action config version. Không sửa expected matrix theo output chỉ để test xanh.

### 22.3. SQL bổ sung kiểm key ngoài expected population

~~~sql
WITH expected(event_id) AS (
 VALUES
    ('E001'),
    ('E002'),
    ('E003'),
    ('E004'),
    ('E005'),
    ('E006'),
    ('E007'),
    ('E008'),
    ('E009'),
    ('E010'),
    ('E011'),
    ('E012'),
    ('E013'),
    ('E014'),
    ('E015'),
    ('E016'),
    ('E017'),
    ('E018'),
    ('E019'),
    ('E020'),
    ('E021'),
    ('E022'),
    ('E023'),
    ('E024'),
    ('E025'),
    ('E026'),
    ('E027'),
    ('E028'),
    ('E029'),
    ('E030'),
    ('E031'),
    ('E032'),
    ('E033'),
    ('E034'),
    ('E035'),
    ('E036'),
    ('E037'),
    ('E038'),
    ('E039'),
    ('E040'),
    ('E041'),
    ('E042'),
    ('E043'),
    ('E044'),
    ('E045'),
    ('E046'),
    ('E047'),
    ('E048')
)
SELECT a.event_id
FROM dq_rollout_actions AS a
WHERE NOT EXISTS (
  SELECT 1 FROM expected AS e
  WHERE e.event_id=a.event_id
)
ORDER BY a.event_id;
~~~

Kỳ vọng **0 rows**. Kết hợp query này với kiểm thiếu expected IDs ở mục22.2 để loại trường hợp source có row mới không có contract test.

### 22.4. Negative regression quan trọng

| Test condition | Expected action/meaning |
|---|---|
| Candidate VIOLATION trong SHADOW + legacy OK | PUBLISH_BASELINE; finding preserved |
| Candidate VIOLATION trong SHADOW + legacy fail | BLOCK_LEGACY, not new block |
| Candidate VIOLATION CANARY bucket0/1 | BLOCK_NEW_RULE |
| Candidate VIOLATION CANARY bucket≥2 | PUBLISH_BASELINE |
| Candidate PASS CANARY bucket0/1 | PUBLISH_BASELINE |
| PENDING reference CANARY bucket0 | HOLD_NEW_RULE_REVIEW |
| PENDING reference CANARY bucket≥2 | PUBLISH_BASELINE |
| PENDING reference ENFORCE | HOLD_NEW_RULE_REVIEW |
| APPROVED waiver đúng event/version/date | EXEMPT_APPROVED |
| APP-001 được E999 dùng lại | INVALID_WAIVER, active mode HOLD |
| REVOKED/expired waiver | INVALID_WAIVER, not self-exempt |
| Unknown tier | UNKNOWN_TIER, not PASS |
| Missing discount NULL | MISSING_DISCOUNT |
| Raw `oops` | INVALID_DECIMAL |
| Raw `-1.00` | INVALID_RANGE |
| Raw `30.001` | INVALID_SCALE, not rounded |
| Discount đúng cap | PASS (inclusive) |
| Discount cao hơn cap0.01 | VIOLATION |
| Unknown rollout mode | Reject trusted config, not publish |
| Invalid bucket outside0..9 | Reject trusted config, not default |
| Source replay same event/revision | One idempotent outcome/action |
| Same event ID conflicting payload | Conflict HOLD, immutable evidence |
| New rule disabled after rollback | Legacy gate unchanged |
| Shadow evaluator OOM | ERROR_EVALUATING and coverage gap |
| Shadow diagnostics writer timeout | No new rule block through baseline path |
| Candidate outputs missing despite source manifest | Source/eval reconciliation FAIL |
| Canary exposure config 20%, actual sample50% | Actual exposure displayed; no claim20% traffic |
| Reference snapshot changed between comparison runs | Re-evaluation versioned, not silent overwrite |
| No independent review labels | False-positive rate NOT_ASSESSED/NULL |
| Hard gate fails promotion | CANARY/ENFORCE not enabled on real data |
| Release held data without steward approval | Reject unauthorized action |

**G49/G50 là kiểm conservation và governance**, không phải chỉ cần chạy G01–G48 là được quyền triển khai. Khi chuyển sang nguồn thật, bổ sung tests với volume, skew, late records, weekend cycles và các nhóm có rủi ro cao.

## 23. Runbook tác nghiệp cho on-call và chủ sở hữu dữ liệu

### 23.1. Khi shadow suddenly finds many violations

1. Mở incident với rule ID/version, dataset, population/window và severity.
2. Kiểm nguồn input/manifest có đủ và evaluator coverage bao nhiêu.
3. Kiểm reference catalog FINAL, waiver validity, source event and processing time.
4. Kiểm chính sách tier/tenant/source và actual discount scale, schema version.
5. So counts candidate PASS/VIOLATION/UNKNOWN/INVALID/EXEMPT theo cohort.
6. Đối chiếu old legacy gate với candidate: tránh quy block cũ thành block mới.
7. Lấy sample đã redact và review độc lập business records đủ bằng chứng.
8. Kiểm ưu tiên reason và treatment/control if CANARY đang chạy.
9. Tìm confirmed false positives/false negatives và confidence về review set.
10. Chạy query SQL/Java golden/differential tests theo same source snapshot.
11. Nếu policy sai, đề xuất version mới, không sửa threshold trực tiếp trên production đang enforce.
12. Nếu source sai, route producer/reference owner; không tự rewrite source values.
13. Nếu evaluator lỗi, ghi ERROR_EVALUATING, không cho PASS giả.
14. Ghi impact và corrective action, next review cutoff, owner và status.
15. Chỉ mở promotion discussion khi tất cả release gates có evidence, sign-off và rollback drill.

### 23.2. Khi CANARY/ENFORCE tạo false block đã xác nhận

1. On-call nhận confirmed false-block signal, gắn severity và evidence.
2. Dừng/tạm hoãn tăng exposure; nếu critical, bật kill switch theo quyền.
3. Chuyển **chỉ new-rule action router** về SHADOW, legacy giữ nguyên.
4. Check config propagation và source offset/checkpoint boundaries.
5. Freeze inventory blocked/held data, không xóa audit.
6. Phân nhóm confirmed true vs confirmed false vs unknown.
7. Authorized reviewer phê duyệt release cho từng nhóm eligible, không release hàng loạt không kiểm.
8. Reprocess idempotently với source identity+revision, ghi downstream restatement nếu cần.
9. Reconcile counts/amounts trước và sau recovery.
10. Root-cause rule/waiver/reference/source schema và tạo version correction.
11. Chạy stress/golden/holdout tests với corrected policy.
12. Chờ shadow observation evidence đủ, không tự trả ENFORCE ngay.
13. Đóng incident sau sign-off và kiểm các records không còn bị giữ vô hạn.
14. Ghi retrospective: guardrail nào bỏ sót và cải tiến rollback automation.
15. Cập nhật runbook/alerts/owner, bao phủ cohort mới nếu phát hiện.

### 23.3. Phân công theo root cause

| Symptom | Owner chính | Phối hợp |
|---|---|---|
| Rule threshold sai theo tier | Business rule owner | Data steward/analytics |
| Waiver missing/expired/revoked | Waiver approval owner | Campaign/compliance |
| Reference PENDING/late | Source/manifest owner | Platform/SRE |
| Parser scale lỗi | Producer/schema owner | Data engineering |
| Shadow làm chậm ingest | Platform/SRE | DQ implementation owner |
| Canary exposure lệch | Rollout coordinator owner | Data science/business |
| Confirmed false block | Incident commander + business owner | Steward/SRE |
| Event replay làm double block | Sink/checkpoint owner | Source producer |
| Review sample không đại diện | Quality governance/review owner | Analytics |
| UNKNOWN bị hiển thị PASS | Monitoring/metrics owner | DQ rule author |
| Dữ liệu blocked vẫn chưa recovery | Consumer/data product owner | SRE/steward |

### 23.4. Thế nào là được đóng một thay đổi?

- Quyết định promotion/rollback có danh tính người phê duyệt, scope, timestamp và version.
- Source event population và action outcomes được reconcile.
- Chênh lệch candidate vs actual action giải thích được theo mode/legacy/waiver.
- Tất cả incident high severity có owner và trạng thái rõ; không có false blocks chưa được xử lý.
- Reference finality, evaluator coverage, source lag, latency và writer reliability đạt gate phù hợp.
- Dữ liệu held/blocked đã được triage, không chỉ config switch thành công.
- Dashboard giữ cả pass/fail/unknown và correct denominators.
- Risk acceptance (nếu có) được ghi theo chính sách, không phải câu bình luận miệng.
- Monitoring, alerts, aftercare và downstream communications được xác nhận.
- Lịch review rule khi data drift/source change đã được chốt.

## 24. Anti-patterns và checklist sẵn sàng

### 24.1. Những sai lầm phải tránh

| Anti-pattern | Hậu quả | Điều chỉnh |
|---|---|---|
| Bật BLOCK ngay sau unit tests | False block trên production cohorts | Shadow + review + canary |
| Đổi `if (violation) block()` ngay trong evaluator | SHADOW có side effects | Pure evaluator + authorized router |
| SHADOW tự trì hoãn publish vì UNKNOWN | Hidden new hard gate | Baseline action preserved |
| Bật SHADOW rồi tắt legacy validation | Mất kiểm soát hiện hành | Keep legacy gates |
| Đếm BLOCK_LEGACY là BLOCK_NEW_RULE | Sai attribution/risk impact | Separate reason + action |
| Chỉ đếm actual new blocks làm violation count | Mất shadow/control findings | Candidate SLI independent |
| Chỉ lưu sample lỗi | Numerator bị giảm theo quota | Count all findings + durable ledger |
| Lọc `WHERE discount>cap` bỏ NULL/PENDING | Coverage giả | One disposition per source key |
| NULL reference thành discount0 | Mất source incompleteness | UNKNOWN_NOT_FINAL |
| Raw decimal sai scale được ROUND thành hợp lệ | False PASS | Strict lexical/scale validation |
| Producer tự gửi `waiver=true` | Bypass rule bằng input | Verified scope-bound catalog |
| Waiver không có expiry/revocation | Miễn trừ vô hạn | Policy approval/version/TTL |
| Dùng bucket client-supplied | Canary dễ bị thao túng | Trusted stable assignment |
| Báo 20% traffic vì bucket<2/10 | Sai observed exposure | Count actual exposed identities |
| Random bucket mỗi physical retry | Cùng order treatment/control | Stable business identity |
| Đánh giá impact trên published-only data | Selection bias | Pre-routing denominators |
| Legacy pass/new fail được gọi false positive | Không có gold truth | Independent adjudication |
| Chỉ review flagged examples | Không đo false negatives | Also sample PASS |
| Không có minimum sample/power | Too-early promotion | Confidence and coverage gate |
| Chỉ quan sát một vài phút | Không thấy weekend/batch drift | Representative windows |
| Chạy reference PENDING nhưng kết luận PASS | False confidence | Finality gate |
| Không tách policy/source/config versions | Không tái lập decision | Immutable versions |
| Đổi threshold trực tiếp để đẩy finding rate xuống | Che business issue | Change approval + versioned re-run |
| Canary tiếp tục khi có confirmed false block | Business harm kéo dài | Stop/rollback trigger |
| Kill switch tắt cả legacy gates | Bỏ mất bảo vệ cũ | Scope rollback to new rule only |
| Sau rollback tự publish mọi quarantine | Release true violations | Authorized individual review |
| No idempotency khi release/replay | Double publish/charge | Event/revision action key |
| Shadow diagnostic queue không bound | OOM/ingestion slowdown | Isolate, cap, backpressure |
| Evidence sink fail nhưng dashboard zero findings | False PASS | ERROR_EVALUATING and reconciliation |
| Metric labels dùng event_id/raw payload | PII/cardinality explosion | Finite labels, secure pointer |
| Không đo affected amount theo proper grain | Sai financial impact | Source measures+currency+snapshot |
| Không có on-call/owner cho HOLD | Backlog tồn đọng | SLA, triage, alerts |
| B03/B04 synthetic rehearsal được coi approved release | Sai governance | Explicitly not production promotion |

### 24.2. Checklist kỹ thuật

- [ ] Data contract của source, tier, discount scale và waiver được ghi đúng version.
- [ ] Rule ID/version và source/reference snapshot/cutoff được định nghĩa.
- [ ] Source grain xác định logical event + revision; retry không đếm đôi.
- [ ] Existing legacy gates vẫn chạy khi OFF/SHADOW/CANARY/ENFORCE.
- [ ] Candidate evaluator là hàm thuần, không có API block/publish.
- [ ] SHADOW không thêm blocking, holding hoặc source mutation.
- [ ] SHADOW resource failure không tắc critical baseline path.
- [ ] Bất kỳ candidate input nào đều có disposition hoặc EVALUATOR_ERROR.
- [ ] Output completeness kiểm với source manifest, không bỏ PENDING/INVALID.
- [ ] Approved waiver xác thực event ID/rule version/as-of/actor/state.
- [ ] Invalid/unknown waiver không tự miễn trừ.
- [ ] Rule source tier caps là authoritative và có version/approval.
- [ ] Source discount parse decimal strict và không round input malformed.
- [ ] Comparable/invalid/pending/exempt numerators, denominators tách biệt.
- [ ] Candidate status và actual action ghi ở hai cột khác nhau.
- [ ] Would-block/counterfactual không kích hoạt side effects.
- [ ] Canary unit/seed/cutoff có version và được cấp từ trusted coordinator.
- [ ] Theo dõi actual exposure, không dựa vào target bucket ratio.
- [ ] Reviewer độc lập xác nhận true/false flags, có cohort coverage.
- [ ] Có sample PASS để đo false negatives.
- [ ] Tất cả promotion gates gồm completeness, finality, FP, latency/SLO, approvers.
- [ ] Config mode/scope có signer và audit, không do producer tự cấp.
- [ ] On-call có kill switch chỉ cho new rule.
- [ ] Rollback propagation/ack được test trong môi trường đại diện.
- [ ] Blocked/held inventory có owner và procedure release có phép.
- [ ] Release/replay idempotent; không đếm lại transaction/payment.
- [ ] Essential evidence ledger và checkpoint giữ được consistency.
- [ ] Diagnostic sampling có quotas và redact/privacy TTL.
- [ ] Alerts có severities, action runbook và escalation contacts.
- [ ] Source/reference lateness có hold/re-evaluation policy.
- [ ] SQL fixtures và Java Event rows có cùng 48 source identities.
- [ ] Gold G01–G50 và 30 bài tập A–AD được đối chiếu.
- [ ] Tổng output actions 37+2+8+1=48, không có row mất.
- [ ] Shadow B01/B02 không có block/hold mới.
- [ ] Canary B03 actual exposure6/12, không giả là20% traffic.
- [ ] Total candidate PASS17, VIOLATION19, EXEMPT5, PENDING4, INVALID3.
- [ ] Comparable 36/48, violation19/36, incremental full would-block18.
- [ ] Tất cả pending/invalid không bị coi là confirmed business violation.
- [ ] B03/B04 chỉ rehearsal vì promotion gates không đạt.
- [ ] STEP 6 Content QA và runtime testing được thực hiện ở giai đoạn riêng.

## 25. Tổng kết

1. **Triển khai một quy tắc mới không phải chỉ là viết câu IF.** Cần đúng business context, scope, version, finality, evidence, owner và rollback.
2. **SHADOW là quan sát không gây tác động do rule mới.** Với legacy_ok=true, dù evaluator trả VIOLATION, UNKNOWN hay INVALID, hành động vẫn theo baseline; gate cũ vẫn có quyền chặn.
3. **Candidate status khác applied action.** Trong fixture 48 events có19 candidate violations, nhưng chỉ8 new-rule blocks thực tế trong diễn tập; không đánh tráo findings, would-block và applied blocks.
4. **Tính đúng mẫu số và nguồn.** Có17 PASS +19 VIOLATION=36 comparable trên48, còn5 exemptions,4 pending và3 invalid. Coverage75% không phải evidence đủ để promotion.
5. **Counterfactual cần baseline-aware.** Rule phát19 VIOLATION, nhưng một event E010 vốn đã bị legacy block; incremental full-enforcement impact là18, không phải19.
6. **Canary thực tế phải đo.** Bucket0/1 của10 buckets biểu thị20% hash space, nhưng B03 có6/12 events thuộc treatment tức50% exposure, không được báo lệch như thể cùng một tỷ lệ.
7. **False-positive rate cần review độc lập.** Một finding rate cao là tín hiệu điều tra, không chứng minh rule sai; không có reviewer truth thì false-positive rate là NOT_ASSESSED, không bằng0.
8. **Miễn trừ và UNKNOWN phải có nguồn có thẩm quyền.** Waiver hợp lệ gắn đúng event/rule/version/as-of; reference PENDING phải giữ trạng thái bất định, không tự FAIL hay PASS.
9. **Rollback không phải xóa mọi block.** Chỉ ngừng tác động mới của rule mới, bảo toàn legacy, sau đó review và recovery records đúng quyền, có idempotency và downstream reconciliation.
10. **B03/B04 là bài diễn tập, không là lịch sử được approved.** Bằng chứng fixture có reference PENDING và finding≈52,78%; trước khi chặn thật phải sửa source/rule, quan sát đủ, xác nhận false positives, kiểm SLO, được phê duyệt và sẵn sàng rollback.
11. Điều hành chất lượng **DATA_QUALITY** là bảo vệ đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** — dùng SQL/Java để đo, nhưng dùng governance và bằng chứng để quyết định khi nào phép đo được quyền **chặn dữ liệu**.










