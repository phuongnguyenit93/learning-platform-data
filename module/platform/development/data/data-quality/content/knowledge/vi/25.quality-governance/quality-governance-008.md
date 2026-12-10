# Lưu bằng chứng đánh giá, quyết định và lịch sử thay đổi

## Mục tiêu học tập

Trong chương **Quản trị chất lượng** của module **DATA_QUALITY**, câu “dữ liệu đã đạt” chỉ đáng tin khi trả lời được: **đạt theo quy tắc nào, trên phiên bản dữ liệu nào, được đánh giá lúc nào, dùng nguồn tham chiếu nào, ai quyết định, và kết quả thay đổi ra sao theo thời gian?** Một cột lưu điểm chất lượng mới nhất không đủ chứng minh vì sao hôm qua chặn phát hành nhưng hôm nay cho phép.

DATA_QUALITY đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; người học thực hành data profiling, xác định quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát bằng **SQL/Java**. Bài này chuyển kết quả đánh giá thành **bằng chứng quản trị có thể tái hiện**, phân biệt quan sát nguồn, kết luận của bộ kiểm và quyết định phát hành.

Sau bài học, người học có thể:

1. Phân biệt **raw observation, metric measurement, evaluation result, evidence artifact, governance decision, exception/waiver và publication event**.
2. Thiết kế identity và phiên bản cho **dataset snapshot, rule version, reference snapshot, evaluation run, evidence, decision và release action**.
3. Giải thích vì sao **FAIL không được sửa thành PASS bằng miễn trừ**, và kiểm chưa chạy/ERROR/UNKNOWN không chứng minh dữ liệu tốt.
4. So sánh **append-only history, immutable snapshots, SCD Type 2, quyết định supersedes** và bản chiếu hiện hành.
5. Xây hợp đồng cho **numerator, denominator, eligible population, threshold, affected IDs, as-of, lineage, integrity và quyền phê duyệt**.
6. Thực hành tình huống **6 đơn hàng, hai snapshots S1/S2, hai evaluations EV1/EV2, ba decisions D1/D2/D3 và một ngoại lệ W1**.
7. Viết PostgreSQL lưu snapshots, rules, frozen evidence, approvals, quyết định, gate và đối chiếu **oracle độc lập**.
8. Viết Java 17 dùng **BigDecimal/Instant**, kiểm invariants, chính sách ngoại lệ, quyết định và lịch sử bất biến.
9. Thiết kế **retention, access control, tamper evidence, idempotent replay, dual control và rollback**.
10. Xây dashboard không đánh đồng **data-quality PASS**, **quyết định có điều kiện**, **check chưa đủ bằng chứng** và **đã phát hành**.

> **Nguyên tắc:** **Bằng chứng ghi điều gì đã được kiểm; kết quả đánh giá phản ánh trạng thái dữ liệu; quyết định thể hiện quyền và rủi ro được chấp nhận; lịch sử lưu mọi thay đổi.** Một quyết định miễn trừ **không biến dữ liệu FAIL thành PASS**.

## 1. Sáu đối tượng phải lưu tách biệt

### 1.1. Quan sát dữ liệu — observation

~~~text
batch_id         ORDERS-20261120
snapshot_id      S1
order_id         O103
customer_id      NULL
amount_usd       30.00
event_at_utc     2026-11-20T10:02:00Z
received_at_utc  2026-11-20T10:02:40Z
~~~

**Observation** là sự thật quan sát được trong một snapshot. Nó **không tự chứa verdict** vì giá trị NULL có thể hợp lệ hoặc không tùy rule applicability. Giữ nguồn, thời điểm, schema/snapshot version và provenance.

### 1.2. Chỉ số đo — measurement

~~~text
metric_id          CUSTOMER_PRESENT_RATE
population_grain   logical order
scope              ORDERS-20261120
snapshot_id        S1
eligible_orders    6
present_customers  5
numerator          5
denominator        6
numeric_value      83.333...%
measurement_as_of  2026-11-20T12:05:00Z
~~~

Lưu **tử số và mẫu số**, không chỉ phần trăm làm tròn: 5/6 và 500/600 có cùng tỷ lệ nhưng tác động nghiệp vụ khác nhau. Mẫu số 0 cần N/A hoặc UNKNOWN theo contract, không tự trả 100%.

### 1.3. Kết quả đánh giá — evaluation

~~~text
evaluation_id       EV1
rule_id             CUSTOMER_COMPLETENESS
rule_version        v1
comparison          numerator = denominator
measured            5/6
status              FAIL
affected_id_set     [O103]
evaluated_at        2026-11-20T12:05:00Z
validator_build     dq-java17-v1
evidence_ref        evidence://EV1/CUSTOMER_COMPLETENESS
~~~

Evaluation là **kết luận của bộ kiểm** trên dữ liệu và quy tắc cụ thể. Phân biệt **PASS, FAIL, UNKNOWN, ERROR, NOT_RUN**, không tự điền 0 vi phạm nếu chưa chạy. PASS với numerator không đạt threshold là **INVALID_EVIDENCE**.

### 1.4. Bằng chứng — evidence

Một evidence bundle gồm:

- Source manifest, snapshot và watermark/cutoff; expected IDs.
- Rule/config version: công thức, threshold, eligibility, applicability.
- Eligible population: IDs, count, grain và exclusions có lý do.
- Validator provenance: code commit/build, execution trace, start/finish.
- Metric observations: numerator, denominator, affected IDs, diagnostic SQL.
- Reference snapshot: ledger/customer registry và trạng thái FINAL.
- Integrity data: checksum/digest, signature, immutable object version, access log.
- Lineage: evaluation ID, source/reference snapshots, rule version và as-of.

Đường dẫn log đã hết hạn không đủ kiểm toán; phải có **retention của bằng chứng**. Không coi hash đơn lẻ là chứng minh dữ liệu đúng nghiệp vụ.

### 1.5. Quyết định quản trị — decision

~~~text
decision_id       D1
evaluation_id     EV1
decision_code     BLOCKED
recorded_at       2026-11-20T12:08:00Z
decision_owner    data_product_owner
reason            2 FAIL + 1 UNKNOWN
source_snapshot   S1
waiver_id         NONE
~~~

Decision dựa vào evaluation, policy, scope và approval để **BLOCK, HOLD, RELEASE hoặc RELEASE_WITH_EXCEPTION**. Khi có bằng chứng/phê duyệt mới, tạo **decision mới liên kết supersedes**, không UPDATE decision cũ.

### 1.6. Sự kiện phát hành — publication

~~~text
publication_id      PUB1
approved_decision   D3
released_snapshot   S2
publication_state   SIMULATED_PUBLISHED
idempotency_key     ORDERS-20261120|S2|D3
published_at        2026-11-20T12:29:00Z
consumer_contract   orders-daily-v1
~~~

Đây là **mô phỏng**, không thực sự publish. Decision RELEASE không đồng nghĩa publish job đã hoàn tất; phải lưu action riêng để phát hiện **đã duyệt nhưng job lỗi** hoặc **publish sai snapshot**.

## 2. Dòng thời gian và bất biến lịch sử

### 2.1. Observation, evaluation, decision, publication là bốn trạng thái khác nhau

~~~mermaid
flowchart LR
    A["Source snapshot S1"] --> B["Evaluation EV1"]
    B --> C["Decision D1: BLOCKED"]
    A --> D["Correction + snapshot S2"]
    D --> E["Evaluation EV2"]
    E --> F["Decision D2: BLOCKED"]
    F --> G["Waiver W1 approved"]
    G --> H["Decision D3: RELEASED_WITH_EXCEPTION"]
    H --> I["Publication PUB1 for S2"]
    B -. "Giữ nguyên" .-> E
    C -. "Lịch sử bất biến" .-> H
~~~

**S1/EV1/D1 vẫn tồn tại sau S2/EV2/D3.** D3 có thể dựa trên **cùng EV2** với D2 vì waiver W1 duyệt sau đó. Không chỉnh EV2 để biến FAIL thành PASS.

### 2.2. Vì sao không UPDATE current status?

Một bảng chỉ có trạng thái gần nhất không trả lời được:
- Lúc 12:05, completeness có FAIL không?
- EV1 dùng S1 hay S2? Ledger L1 đã FINAL chưa?
- O104 trễ bao lâu và ai nhận rủi ro?
- Có release trước khi W1 duyệt không?
- Dữ liệu được sửa, miễn trừ, hay bị loại khỏi mẫu số?

Nên lưu **append-only facts/decisions** và tạo **current projection** từ chúng; projection không phải nguồn lịch sử duy nhất.

### 2.3. So sánh append-only với SCD2

| Kiểu lưu | Đặc trưng | Ứng dụng |
|---|---|---|
| **Append-only events** | Ghi facts/decisions mới; không sửa phiên bản trước | Audit events, approvals, check results |
| **Immutable snapshots** | Mỗi snapshot ID cố định payload | Source, ledger, rule definitions |
| **SCD Type 2** | Nhiều phiên bản của entity theo valid_from/valid_to | Master data và owner mapping |
| **Current-state projection** | Truy vấn lấy trạng thái mới nhất | Dashboard/API có thể rebuild |
| **Mutable work queue** | Cập nhật retry count/next_retry_at | Scheduler, không thay audit ledger |

SCD2 có thể dùng UPDATE trường valid_to nên **không tự tương đương append-only storage vật lý**. Với audit mạnh, lưu change events rồi dựng SCD2 projection.

### 2.4. Valid time khác recorded time

- **Valid/effective time:** business fact hoặc rule áp dụng lúc nào.
- **Recorded/system time:** hệ thống biết và ghi fact lúc nào.

O103 được sửa customer_id tại 12:15 trong S2. **S1 lúc 12:05 vẫn có NULL**. Bitemporal giúp hỏi “rule có hiệu lực ở event time nào?” và “khi quyết định tại 12:08, tổ chức đã biết gì?”. Đừng dùng đồng hồ thực khi replay fixture.

### 2.5. Các loại thay đổi

| Thay đổi | Cách lưu |
|---|---|
| O103 NULL→C03 | Source correction **S2**, giữ S1 |
| Ledger L1 chưa chốt→L2 FINAL | New reference snapshot, giữ L1 |
| Timeliness SLA 300→600 giây | New rule version + evaluation, không sửa v1 |
| O104 vẫn trễ nhưng được chấp nhận | **Waiver W1**, quality verdict vẫn FAIL |
| BLOCK→RELEASED_WITH_EXCEPTION | **Decision D3**, supersedes D2 |
| Publisher gửi S1 thay vì S2 | Publication incident, không chỉnh D3 |
| Checker lỗi/chưa chạy | ERROR/NOT_RUN evidence, không tự thành PASS |

## 3. Identity, scope, population và quyền kiểm soát

### 3.1. Grain theo artifact

| Artifact | Grain | Logical key |
|---|---|---|
| Expected manifest | Một batch và một expected order | (manifest_id, order_id) |
| Source snapshot | Một order row trong snapshot | (snapshot_id, source_row_no) |
| Reference ledger | Expected amount theo version | (ledger_snapshot_id, order_id) |
| Rule catalog | Một rule/version | (rule_id, rule_version) |
| Evaluation run | Một lần đánh giá scope/ruleset | evaluation_id |
| Check evidence | Một outcome per eval×rule | (evaluation_id, rule_id) |
| Waiver | Scope/rule/affected IDs/time | waiver_id |
| Decision | Một quyết định quản trị | decision_id |
| Publication action | Một thao tác phát hành idempotent | publication_id |

Trong đa tenant/source, namespace order_id theo đúng contract, không gộp các business events chỉ vì string ID giống nhau.

### 3.2. Điều kiện nhận một PASS hợp lệ

1. Đúng **source snapshot, batch, schema, watermark, expected ID manifest**.
2. Đúng **rule ID/version, threshold, eligible population, applicability**.
3. Checker **thực thi thành công**, không dùng PASS lịch sử cho run hiện hành.
4. Numerator/denominator hợp lệ; affected ID/evidence pointer đầy đủ.
5. Ledger/reference **FINAL** trước khi xác nhận accuracy.
6. Execution trace, as-of, checksum, version/source lineage nhất quán.
7. Rule inventory đủ mọi dimension/scope mà consumer yêu cầu.

Không có attempt → **NOT_RUN**, checker crash → **ERROR**, reference chưa chốt → **UNKNOWN**, evidence sai snapshot/version → **STALE_EVIDENCE**. Không có bằng chứng PASS chưa chứng minh dữ liệu FAIL, nhưng không đủ cho release khi rule bắt buộc.

### 3.3. Bằng chứng cho sáu chiều

| Dimension | Metric ví dụ | Evidence |
|---|---|---|
| **Completeness** | present customer / eligible orders | Required-field rule, missing IDs, manifest |
| **Validity** | amount in domain / eligible | Type/range/comparator |
| **Accuracy** | amount equals FINAL ledger / eligible | Independent ledger snapshot |
| **Consistency** | customer mapping aligned | Effective-date references và lineage |
| **Uniqueness** | distinct order IDs / observed rows | Duplicate groups/grain |
| **Timeliness** | 0≤receive−event≤300s / eligible | UTC event/received times và SLA |

Không thể tuyên bố sáu chiều đều đạt nếu mới kiểm completeness/uniqueness; phải giữ **coverage matrix và rule inventory**.

### 3.4. Không đưa dữ liệu nhạy cảm vào audit tùy tiện

Không copy PII/raw payload sang incident log có nhiều người xem; không đưa keys/tokens vào evidence. Hash của email/phone không có keyed protection vẫn có thể bị dò, checksum không phải anonymization. Lưu **pseudonymous IDs, protected evidence pointers, digest và reason**. Retention, legal hold và quyền xóa/cải chính theo chính sách áp dụng; append-only **không có nghĩa giữ PII vĩnh viễn**.


## 4. Fixture quản trị: một batch, hai snapshots, ba quyết định

### 4.1. Hợp đồng chung

~~~text
data_product                 orders_daily
batch_id                     ORDERS-20261120
expected_manifest_id         M1
expected_order_ids           O101 ... O106
expected_logical_orders      6
currency                     USD
rule_set_version             dq-orders-v1
rule_thresholds              100% on four required rules
timeliness_SLA_seconds       300 inclusive
source_snapshot_initial      S1
source_snapshot_corrected    S2
ledger_snapshot_pending      L1
ledger_snapshot_final        L2
evaluation_1                 EV1
evaluation_2                 EV2
decision_1                   D1 BLOCKED
decision_2                   D2 BLOCKED
waiver                       W1 O104 timeliness only
decision_3                   D3 RELEASED_WITH_EXCEPTION
publication_simulation       PUB1 S2/D3
~~~

Dùng UTC cố định, không phụ thuộc thời điểm chạy. Batch có **6 IDs và 6 source rows ở cả S1 và S2**; chỉ O103 có correction. O104 giao trễ được giữ nguyên event/receive timestamps.

### 4.2. Hai phiên bản nguồn với timestamp bất biến

| order_id | Amount (USD) | customer ở S1 | customer ở S2 | Event time UTC | Receive time UTC | Lag |
|---|---:|---|---|---|---|---:|
| O101 | 10.00 | C01 | C01 | 10:00:00 | 10:00:30 | 30 s |
| O102 | 20.00 | C02 | C02 | 10:01:00 | 10:01:45 | 45 s |
| **O103** | 30.00 | **NULL** | **C03** | 10:02:00 | 10:02:40 | 40 s |
| **O104** | 40.00 | C04 | C04 | 10:03:00 | **10:09:00** | **360 s** |
| O105 | 50.00 | C05 | C05 | 10:04:00 | 10:04:50 | 50 s |
| O106 | 60.00 | C06 | C06 | 10:05:00 | 10:06:20 | 80 s |

Nguồn có amount tổng **210.00 USD** ở cả S1 và S2:

\[
10+20+30+40+50+60=210.00
\]

**210.00 chỉ là tổng diagnostic ở nguồn**, chưa được xem là doanh thu được phát hành. O103 là lỗi completeness của S1. O104 trễ 360 giây so SLA tối đa 300 giây ở **cả hai snapshots**. Không sửa timestamp lịch sử để làm biến mất một vi phạm có thật.

### 4.3. Bốn rule bắt buộc

| rule_id | Phép đo | Ngưỡng | EV1/S1 | EV2/S2 |
|---|---|---|---|---|
| **CUSTOMER_COMPLETENESS** | Nonblank customer_id / 6 expected orders | 6/6 | **FAIL 5/6**, O103 | **PASS 6/6** |
| **ORDER_UNIQUENESS** | Distinct order_id / observed rows | 6/6 | **PASS 6/6** | **PASS 6/6** |
| **EVENT_TIMELINESS** | 0 ≤ received−event ≤ 300s / 6 orders | 6/6 | **FAIL 5/6**, O104 | **FAIL 5/6**, O104 |
| **LEDGER_AMOUNT_ACCURACY** | Equal FINAL independent ledger / 6 orders | 6/6 | **UNKNOWN**, L1 chưa FINAL | **PASS 6/6**, L2 FINAL |

~~~text
EV1:
 PASS=1 (uniqueness)
 FAIL=2 (completeness, timeliness)
 UNKNOWN=1 (accuracy)
 D1=BLOCKED

EV2:
 PASS=3 (completeness, uniqueness, accuracy)
 FAIL=1 (timeliness)
 UNKNOWN=0
 D2=BLOCKED

D3:
 based_on=EV2
 approved waiver W1 covers EVENT_TIMELINESS / O104 only
 decision=RELEASED_WITH_EXCEPTION
 EV2 timeliness remains FAIL 5/6
~~~

**Không ghi EV2 là 4/4 PASS** khi W1 được duyệt: D3 là sự chấp nhận rủi ro có điều kiện, **không phải phép đo mới làm dữ liệu lịch sử hết trễ**.

### 4.4. Timeline có thể kiểm toán

| Thời điểm UTC 20/11/2026 | Hành động | Artifact |
|---|---|---|
| 12:00 | Chốt S1, ledger L1 chưa FINAL | S1, L1 |
| 12:05 | Chạy bốn checks trên S1/L1 | EV1 + bốn results |
| 12:08 | Hai FAIL, một UNKNOWN | **D1 BLOCKED** |
| 12:15 | Source correction O103, ledger L2 FINAL | S2, L2 |
| 12:20 | Tái kiểm S2/L2 | EV2 + bốn results |
| 12:23 | Timeliness O104 vẫn FAIL | **D2 BLOCKED** |
| 12:25 | Duyệt ngoại lệ có giới hạn | **W1 APPROVED** |
| 12:28 | Quyết định mới dựa vào EV2 và W1 | **D3 RELEASED_WITH_EXCEPTION** |
| 12:29 | Tạo sự kiện publish mô phỏng S2 | **PUB1** |

Tại 12:24, trạng thái là **BLOCKED**, dù dashboard hiện tại sau 12:28 có thể cho thấy D3. Cần truy vấn **as-of decision time** để tái hiện lịch sử.

### 4.5. Nội dung ngoại lệ W1

~~~text
waiver_id                   W1
batch_id                    ORDERS-20261120
evaluation_id               EV2
source_snapshot             S2
rule_id                     EVENT_TIMELINESS
affected_order_ids          [O104]
observed_latency_seconds    360
SLA_seconds                 300
requested_by                operations
approved_by_data_owner      data_owner
approved_by_risk_owner      risk_owner
valid_from                  2026-11-20T12:25:00Z
expires_at                  2026-11-21T12:25:00Z
reason                      consumer accepts 60s excess for O104
compensating_control        late flag + downstream notification
corrective_action_owner     ingestion_platform
state                       APPROVED
~~~

Ngoại lệ **không áp dụng cho lỗi customer, sai ledger, batch khác hoặc event khác**. Có hạn, hai người phê duyệt khác người yêu cầu; không dùng một “waive all” cho bất kỳ FAIL nào trong hệ thống.

### 4.6. Các chỉ số quản trị không thể gộp

| Metric | EV1 | EV2 |
|---|---:|---:|
| Required rule slots | 4 | 4 |
| PASS slots | 1 | 3 |
| FAIL slots | 2 | 1 |
| UNKNOWN slots | 1 | 0 |
| Execution evidence coverage | 4/4=100% | 4/4=100% |
| Decisive PASS/FAIL coverage | 3/4=75% | 4/4=100% |
| Strict quality pass coverage | 1/4=25% | 3/4=75% |
| Verified-only pass rate | 1/3≈33.33% | 3/4=75% |
| Full-coverage release without waiver | BLOCKED | BLOCKED |

**D3 cho phép release có ngoại lệ không tăng strict quality pass coverage lên 100%.** Cũng không dùng PASS/(PASS+FAIL) để giấu UNKNOWN của EV1. Rule coverage toàn bộ sáu dimensions cần được đánh giá theo inventory của sản phẩm, không suy từ bốn rules minh họa.

## 5. Evidence bundle, lineage và integrity

### 5.1. Trường bắt buộc trong bằng chứng

~~~text
manifest_id / batch_id / expected_ids / source_window
source_snapshot_id / source_schema_version / source_watermark
reference_snapshot_id / reference_finalized_at
rule_set_version / rule_id / rule_version / threshold
evaluation_id / started_at / completed_at / evaluation_as_of
validator_build_id / code_commit / execution_trace_id
metric_numerator / metric_denominator / eligible_population
affected_ids / result_status / reason_code
evidence_object_ref / evidence_digest / digest_algorithm
canonicalization_version / artifact_signature
decision_id / decision_code / policy_version
waiver_id / waiver_scope / approvals / valid_from / expires_at
supersedes_decision_id / decision_recorded_at
publication_id / published_snapshot_id / consumer_contract
release_idempotency_key / access_audit / retention_class
~~~

Không nhét tất cả vào một bảng; đảm bảo có **khóa liên kết chính xác** để tái tạo evidence bundle phục vụ một quyết định hoặc incident.

### 5.2. Mô hình quan hệ

~~~mermaid
erDiagram
    MANIFEST ||--o{ SOURCE_SNAPSHOT : scopes
    SOURCE_SNAPSHOT ||--o{ EVALUATION_RUN : evaluated_by
    REFERENCE_SNAPSHOT ||--o{ EVALUATION_RUN : provides_reference
    RULE_VERSION ||--o{ CHECK_EVIDENCE : evaluated_as
    EVALUATION_RUN ||--o{ CHECK_EVIDENCE : produces
    EVALUATION_RUN ||--o{ GOVERNANCE_DECISION : based_on
    EVALUATION_RUN ||--o{ WAIVER : exception_for
    WAIVER o|--o{ GOVERNANCE_DECISION : authorizes
    GOVERNANCE_DECISION ||--o{ PUBLICATION_ACTION : permits
~~~

Một evaluation có nhiều check evidence và có thể dẫn tới **nhiều quyết định nối tiếp**. Một decision tham chiếu **đúng một evaluation đã chốt** và tùy chọn waiver hợp lệ; không tham chiếu “latest evidence” động vì phiên bản này có thể đổi sau đó.

### 5.3. Vì sao evidence pointer cần integrity?

Nếu result chỉ lưu **path/to/results.json**, đối tượng có thể bị ghi đè. Nên dùng:

- Object storage version ID hoặc immutable/WORM chính sách phù hợp.
- **SHA-256 của canonical bytes** (hoặc digest thuật toán được duyệt) để kiểm payload thay đổi.
- Chữ ký số/HMAC và quản lý khóa tin cậy để xác thực nguồn và chống chỉnh sửa.
- Signed manifest liên kết source/rules/reference/runtime và result IDs.
- Trusted timestamp, append-only decision ledger, audit truy cập và quyền ghi.
- Retention/legal hold; tạo revision mới khi bổ sung/cải chính.

**Digest một mình không chứng minh ai tạo bản ghi** và không đảm bảo tính bất biến nếu người có quyền sửa raw cũng sửa digest. MD5 có thể minh họa checksum nhưng không nên dùng để chứng minh chống giả mạo mạnh. Canonicalization phải có version; hai JSON có thứ tự key khác nhau có thể có byte digest khác nhau dù ngữ nghĩa giống.

### 5.4. Integrity không thay kiểm nghiệp vụ

Một chữ ký hợp lệ của S1 chỉ chứng minh một chủ thể đã ký bytes, **không biến O103 customer NULL thành hợp lệ**. Chữ ký của approval cũng không chứng minh quyết định đã tuân thủ policy; phải kiểm **separation of duties, rule result, waiver scope và thời hạn**.

### 5.5. Hợp đồng reference FINAL

L1 còn pending, nên **ledger accuracy ở EV1 UNKNOWN**, dù input có thể trùng các số sẽ xuất hiện trong L2. Sau L2 FINAL, EV2 có thể đo accuracy 6/6; evidence phải tham chiếu **chính L2** và version của ledger. Không dùng kết quả L2 để viết lại EV1 thành PASS, vì tại EV1 tổ chức chưa có chứng cứ FINAL.

### 5.6. Thay đổi rule/threshold phải tạo version mới

Giả sử owner muốn tăng SLA từ 300 lên 600 giây. Khi đó O104 360 giây sẽ PASS theo **rule v2** nếu những rule khác đạt. Cần:
- Review lý do business thay đổi và những consumer bị ảnh hưởng.
- Tạo **EVENT_TIMELINESS v2** với effective time.
- Chạy evaluation mới theo v2 trên snapshot được duyệt.
- Giữ EV1/EV2 theo v1 và D1/D2/D3 không thay đổi.
- Báo cáo chất lượng so sánh theo **rule version**, không gộp tỷ lệ không tương thích.

**Thay đổi chính sách không đồng nghĩa sửa dữ liệu nguồn.** Không retroactively coi một bản ghi đã chậm theo v1 thành đúng v1.


## 6. PostgreSQL: dựng fixture và lưu bằng chứng đánh giá

Các ví dụ dùng **PostgreSQL** và các bảng/view **TEMP** trong một session; chạy tuần tự. Không đọc hoặc ghi production. **Source/ledger ở đây là synthetic fixture**, không thay cho bằng chứng từ hệ thống thật.

### 6.1. Manifest độc lập và versioned source snapshots

~~~sql
CREATE TEMP TABLE dq_gov_manifest (
    manifest_id text PRIMARY KEY,
    batch_id text NOT NULL,
    expected_rows integer NOT NULL CHECK (expected_rows > 0),
    source_final boolean NOT NULL
);

INSERT INTO dq_gov_manifest VALUES
('M1','ORDERS-20261120',6,true);

CREATE TEMP TABLE dq_gov_expected_ids (
    manifest_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY(manifest_id,order_id)
);

INSERT INTO dq_gov_expected_ids VALUES
('M1','O101'),('M1','O102'),('M1','O103'),
('M1','O104'),('M1','O105'),('M1','O106');

CREATE TEMP TABLE dq_gov_source_snapshots (
    snapshot_id text PRIMARY KEY,
    batch_id text NOT NULL,
    captured_at timestamptz NOT NULL,
    supersedes_snapshot_id text
);

INSERT INTO dq_gov_source_snapshots VALUES
('S1','ORDERS-20261120',
 '2026-11-20 12:00:00+00',NULL),
('S2','ORDERS-20261120',
 '2026-11-20 12:15:00+00','S1');

CREATE TEMP TABLE dq_gov_source_rows (
    snapshot_id text NOT NULL,
    source_row_no integer NOT NULL,
    order_id text NOT NULL,
    customer_id text,
    amount_usd numeric(12,2) NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    PRIMARY KEY(snapshot_id,source_row_no)
);

INSERT INTO dq_gov_source_rows VALUES
('S1',1,'O101','C01',10.00,
 '2026-11-20 10:00:00+00','2026-11-20 10:00:30+00'),
('S1',2,'O102','C02',20.00,
 '2026-11-20 10:01:00+00','2026-11-20 10:01:45+00'),
('S1',3,'O103',NULL,30.00,
 '2026-11-20 10:02:00+00','2026-11-20 10:02:40+00'),
('S1',4,'O104','C04',40.00,
 '2026-11-20 10:03:00+00','2026-11-20 10:09:00+00'),
('S1',5,'O105','C05',50.00,
 '2026-11-20 10:04:00+00','2026-11-20 10:04:50+00'),
('S1',6,'O106','C06',60.00,
 '2026-11-20 10:05:00+00','2026-11-20 10:06:20+00'),

('S2',1,'O101','C01',10.00,
 '2026-11-20 10:00:00+00','2026-11-20 10:00:30+00'),
('S2',2,'O102','C02',20.00,
 '2026-11-20 10:01:00+00','2026-11-20 10:01:45+00'),
('S2',3,'O103','C03',30.00,
 '2026-11-20 10:02:00+00','2026-11-20 10:02:40+00'),
('S2',4,'O104','C04',40.00,
 '2026-11-20 10:03:00+00','2026-11-20 10:09:00+00'),
('S2',5,'O105','C05',50.00,
 '2026-11-20 10:04:00+00','2026-11-20 10:04:50+00'),
('S2',6,'O106','C06',60.00,
 '2026-11-20 10:05:00+00','2026-11-20 10:06:20+00');
~~~

Không đặt UNIQUE(order_id) trên bảng raw nếu cần quan sát duplicate deliveries; primary key ở đây là **(snapshot_id,source_row_no)** và rule uniqueness sẽ tính distinct logical keys. Không UPDATE S1 để tạo S2.

### 6.2. Ledger L1 chưa chốt và L2 FINAL

~~~sql
CREATE TEMP TABLE dq_gov_ledger_snapshots (
    ledger_snapshot_id text PRIMARY KEY,
    finalized boolean NOT NULL,
    finalized_at timestamptz
);

INSERT INTO dq_gov_ledger_snapshots VALUES
('L1',false,NULL),
('L2',true,'2026-11-20 12:15:00+00');

CREATE TEMP TABLE dq_gov_ledger_values (
    ledger_snapshot_id text NOT NULL,
    order_id text NOT NULL,
    expected_amount_usd numeric(12,2) NOT NULL,
    PRIMARY KEY(ledger_snapshot_id,order_id)
);

-- L1 chưa FINAL nên không dùng làm ground truth.
INSERT INTO dq_gov_ledger_values VALUES
('L2','O101',10.00),
('L2','O102',20.00),
('L2','O103',30.00),
('L2','O104',40.00),
('L2','O105',50.00),
('L2','O106',60.00);
~~~

**Vắng reference ở L1 không chứng minh amount sai**. Accuracy ở EV1 là UNKNOWN_REFERENCE_NOT_FINAL. EV2 dùng L2 FINAL có đủ sáu expected amounts đúng.

### 6.3. Rule catalog và evaluation runs

~~~sql
CREATE TEMP TABLE dq_gov_rules (
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    required boolean NOT NULL,
    requires_all_match boolean NOT NULL,
    exception_allowed boolean NOT NULL,
    PRIMARY KEY(rule_id,rule_version)
);

INSERT INTO dq_gov_rules VALUES
('CUSTOMER_COMPLETENESS','v1',true,true,false),
('ORDER_UNIQUENESS','v1',true,true,false),
('EVENT_TIMELINESS','v1',true,true,true),
('LEDGER_AMOUNT_ACCURACY','v1',true,true,false);

CREATE TEMP TABLE dq_gov_evaluations (
    evaluation_id text PRIMARY KEY,
    manifest_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    ledger_snapshot_id text NOT NULL,
    rule_set_version text NOT NULL,
    evaluated_at timestamptz NOT NULL,
    validator_build text NOT NULL
);

INSERT INTO dq_gov_evaluations VALUES
('EV1','M1','S1','L1','dq-orders-v1',
 '2026-11-20 12:05:00+00','dq-java17-v1'),
('EV2','M1','S2','L2','dq-orders-v1',
 '2026-11-20 12:20:00+00','dq-java17-v1');
~~~

Rule versions và evaluation IDs là **frozen identities**. Khi code/threshold đổi, cần version mới. Bài đơn giản hóa mỗi rule có v1 trong cùng ruleset; production lưu quan hệ ruleset→rule-version membership.


### 6.4. Profiling hai snapshots trước khi lưu kết quả

~~~sql
SELECT
    snapshot_id,
    count(*) AS observed_rows,
    count(DISTINCT order_id) AS distinct_orders,
    count(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND btrim(customer_id) <> ''
    ) AS present_customers,
    count(*) FILTER (
        WHERE extract(epoch FROM
            received_at - event_at) BETWEEN 0 AND 300
    ) AS on_time_orders,
    sum(amount_usd) AS amount_usd
FROM dq_gov_source_rows
GROUP BY snapshot_id
ORDER BY snapshot_id;
~~~

Kỳ vọng:

~~~text
snapshot observed distinct customer_present on_time amount
S1          6       6            5          5    210.00
S2          6       6            6          5    210.00
~~~

Đây là số liệu **profiling**, chưa là evidence record bất biến cho governance. Một hệ thống thực phải lưu execution metadata, artifact pointer và eligible population; không chỉ in SELECT ra log rồi tuyên bố đã kiểm toán.

### 6.5. Kiểm expected ID set độc lập với data đã nhận

~~~sql
CREATE TEMP VIEW dq_gov_population_integrity AS
SELECT
    e.evaluation_id,
    m.expected_rows,
    (SELECT count(*)
     FROM dq_gov_expected_ids AS x
     WHERE x.manifest_id = e.manifest_id)
        AS manifest_id_count,
    (SELECT count(*)
     FROM dq_gov_source_rows AS s
     WHERE s.snapshot_id = e.source_snapshot_id)
        AS observed_rows,
    (SELECT count(DISTINCT s.order_id)
     FROM dq_gov_source_rows AS s
     WHERE s.snapshot_id = e.source_snapshot_id)
        AS observed_unique_ids,
    (SELECT count(*)
     FROM dq_gov_expected_ids AS x
     WHERE x.manifest_id = e.manifest_id
       AND NOT EXISTS (
          SELECT 1
          FROM dq_gov_source_rows AS s
          WHERE s.snapshot_id = e.source_snapshot_id
            AND s.order_id = x.order_id
       )) AS missing_expected_ids,
    (SELECT count(DISTINCT s.order_id)
     FROM dq_gov_source_rows AS s
     WHERE s.snapshot_id = e.source_snapshot_id
       AND NOT EXISTS (
          SELECT 1
          FROM dq_gov_expected_ids AS x
          WHERE x.manifest_id = e.manifest_id
            AND x.order_id = s.order_id
       )) AS unexpected_ids
FROM dq_gov_evaluations AS e
JOIN dq_gov_manifest AS m
  ON m.manifest_id = e.manifest_id;
~~~

~~~sql
SELECT * FROM dq_gov_population_integrity
ORDER BY evaluation_id;
~~~

Cả EV1 và EV2 kỳ vọng **expected_rows=6, manifest_id_count=6, observed_rows=6, observed_unique_ids=6, missing_expected_ids=0, unexpected_ids=0**. Nếu source có 6 rows nhưng một ID lặp thay cho một ID mất, chỉ so COUNT(*) sẽ báo xanh giả.

**Manifest phải độc lập** với những records đã đến; không sinh expected IDs từ source sau khi đã lọc.

### 6.6. Tính bốn metrics dùng chính snapshots đã chốt

~~~sql
CREATE TEMP VIEW dq_gov_rule_metrics AS
WITH metrics AS (
    SELECT
        e.evaluation_id,
        e.source_snapshot_id,
        e.ledger_snapshot_id,
        ls.finalized AS reference_final,
        count(*)::integer AS source_rows,
        count(DISTINCT s.order_id)::integer
            AS distinct_orders,
        count(*) FILTER (
            WHERE s.customer_id IS NOT NULL
              AND btrim(s.customer_id) <> ''
        )::integer AS present_customers,
        count(*) FILTER (
            WHERE extract(epoch FROM
                s.received_at - s.event_at) BETWEEN 0 AND 300
        )::integer AS on_time_orders,
        count(*) FILTER (
            WHERE lv.expected_amount_usd IS NOT NULL
              AND lv.expected_amount_usd = s.amount_usd
        )::integer AS matched_ledger_amounts
    FROM dq_gov_evaluations AS e
    JOIN dq_gov_source_rows AS s
      ON s.snapshot_id = e.source_snapshot_id
    JOIN dq_gov_ledger_snapshots AS ls
      ON ls.ledger_snapshot_id = e.ledger_snapshot_id
    LEFT JOIN dq_gov_ledger_values AS lv
      ON lv.ledger_snapshot_id = e.ledger_snapshot_id
     AND lv.order_id = s.order_id
    GROUP BY e.evaluation_id,
        e.source_snapshot_id,
        e.ledger_snapshot_id,
        ls.finalized
),
prepared AS (
    SELECT
        m.evaluation_id,
        r.rule_id,
        CASE r.rule_id
            WHEN 'CUSTOMER_COMPLETENESS'
                THEN m.present_customers
            WHEN 'ORDER_UNIQUENESS'
                THEN m.distinct_orders
            WHEN 'EVENT_TIMELINESS'
                THEN m.on_time_orders
            WHEN 'LEDGER_AMOUNT_ACCURACY'
                THEN CASE WHEN m.reference_final
                    THEN m.matched_ledger_amounts
                    ELSE NULL END
        END AS numerator,
        CASE
            WHEN r.rule_id = 'LEDGER_AMOUNT_ACCURACY'
             AND NOT m.reference_final THEN NULL
            ELSE m.source_rows
        END AS denominator,
        CASE
            WHEN r.rule_id = 'LEDGER_AMOUNT_ACCURACY'
             AND NOT m.reference_final
                THEN 'UNKNOWN_REFERENCE_NOT_FINAL'
            ELSE NULL
        END AS unknown_reason
    FROM metrics AS m
    CROSS JOIN dq_gov_rules AS r
)
SELECT
    evaluation_id,
    rule_id,
    numerator,
    denominator,
    CASE
        WHEN unknown_reason IS NOT NULL THEN 'UNKNOWN'
        WHEN numerator = denominator THEN 'PASS'
        ELSE 'FAIL'
    END AS result_status,
    unknown_reason
FROM prepared;
~~~

~~~sql
SELECT evaluation_id, rule_id,
       numerator, denominator,
       result_status, unknown_reason
FROM dq_gov_rule_metrics
ORDER BY evaluation_id,rule_id;
~~~

Kỳ vọng **8 rows**: EV1 có FAIL/PASS/FAIL/UNKNOWN; EV2 có PASS/PASS/FAIL/PASS theo thứ tự rule_id. Accuracy EV1 giữ **numerator và denominator SQL NULL**, không dùng 0/6 để suy FAIL khi ledger chưa FINAL.

**Giới hạn:** Các rules ở fixture đều dùng ngưỡng 100% và số đo từ một nguồn đã freeze. Với rule threshold khác, comparator phải versioned; để thực sự kết luận PASS còn cần **population integrity**, nguồn FINAL và execution evidence hợp lệ.

### 6.7. Lưu frozen check evidence riêng khỏi view tính toán

~~~sql
CREATE TEMP TABLE dq_gov_check_evidence (
    evaluation_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    ledger_snapshot_id text NOT NULL,
    result_status text NOT NULL CHECK (
        result_status IN ('PASS','FAIL','UNKNOWN')
    ),
    numerator integer,
    denominator integer,
    affected_order_ids text[] NOT NULL,
    reason_code text,
    evidence_ref text NOT NULL,
    validator_build text NOT NULL,
    recorded_at timestamptz NOT NULL,
    PRIMARY KEY(evaluation_id,rule_id),
    CHECK (
        (result_status = 'UNKNOWN'
         AND numerator IS NULL
         AND denominator IS NULL)
        OR
        (result_status IN ('PASS','FAIL')
         AND numerator IS NOT NULL
         AND denominator > 0
         AND numerator BETWEEN 0 AND denominator
         AND (
             (result_status = 'PASS' AND numerator = denominator)
             OR
             (result_status = 'FAIL' AND numerator < denominator)
         ))
    )
);

INSERT INTO dq_gov_check_evidence (
    evaluation_id,rule_id,rule_version,
    source_snapshot_id,ledger_snapshot_id,
    result_status,numerator,denominator,
    affected_order_ids,reason_code,
    evidence_ref,validator_build,recorded_at
)
SELECT
    m.evaluation_id,
    m.rule_id,
    'v1',
    e.source_snapshot_id,
    e.ledger_snapshot_id,
    m.result_status,
    m.numerator,
    m.denominator,
    CASE m.rule_id
        WHEN 'CUSTOMER_COMPLETENESS' THEN
            ARRAY(
                SELECT s.order_id
                FROM dq_gov_source_rows AS s
                WHERE s.snapshot_id = e.source_snapshot_id
                  AND (
                     s.customer_id IS NULL
                     OR btrim(s.customer_id) = ''
                  )
                ORDER BY s.order_id
            )
        WHEN 'EVENT_TIMELINESS' THEN
            ARRAY(
                SELECT s.order_id
                FROM dq_gov_source_rows AS s
                WHERE s.snapshot_id = e.source_snapshot_id
                  AND NOT (
                    extract(epoch FROM
                        s.received_at-s.event_at)
                    BETWEEN 0 AND 300
                  )
                ORDER BY s.order_id
            )
        ELSE ARRAY[]::text[]
    END,
    CASE
        WHEN m.unknown_reason IS NOT NULL
            THEN m.unknown_reason
        WHEN m.result_status = 'FAIL'
         AND m.rule_id = 'CUSTOMER_COMPLETENESS'
            THEN 'CUSTOMER_REQUIRED_MISSING'
        WHEN m.result_status = 'FAIL'
         AND m.rule_id = 'EVENT_TIMELINESS'
            THEN 'EVENT_TOO_LATE'
        ELSE NULL
    END,
    'evidence://' || m.evaluation_id
       || '/' || m.rule_id,
    e.validator_build,
    e.evaluated_at
FROM dq_gov_rule_metrics AS m
JOIN dq_gov_evaluations AS e
  ON e.evaluation_id = m.evaluation_id;
~~~

**Đây là bước materialize vào bảng evidence**. View metric có thể được tính lại theo snapshot nhưng các results đã chấp nhận phải giữ riêng, có run identity, nguồn, rule version, affected IDs và proof pointer. Tại production, không cho phép ứng dụng tự cập nhật lại evidence đã ký; cần quyền INSERT có kiểm soát, digest/immutable storage, foreign keys và audit log.

Trong fixture, **evidence://...** là placeholder có chủ đích. Muốn phát hành thật phải kiểm referenced artifacts thực sự tồn tại, đúng fingerprint/version và thuộc quyền quản lý đã duyệt.

### 6.8. Bảng tổng hợp bằng chứng theo evaluation

~~~sql
SELECT
    evaluation_id,
    count(*) AS recorded_rule_results,
    count(*) FILTER (WHERE result_status='PASS') AS passed,
    count(*) FILTER (WHERE result_status='FAIL') AS failed,
    count(*) FILTER (
        WHERE result_status='UNKNOWN'
    ) AS unknowns
FROM dq_gov_check_evidence
GROUP BY evaluation_id
ORDER BY evaluation_id;
~~~

~~~text
evaluation_id  checks  PASS  FAIL  UNKNOWN
EV1               4     1     2      1
EV2               4     3     1      0
~~~

Nếu check execution đã lỗi/không chạy, production cần có trạng thái **ERROR/NOT_RUN** trong một schema tổng quát và policy riêng. Không chèn một bản PASS giả hoặc không lưu check bị thiếu. Ví dụ này chỉ chọn ba terminal statuses cần cho fixture.

### 6.9. Rule inventory vẫn là mẫu số, không chỉ evidence table

~~~sql
SELECT
    e.evaluation_id,
    r.rule_id,
    r.rule_version,
    c.result_status,
    CASE
        WHEN c.evaluation_id IS NULL THEN 'NOT_RUN'
        ELSE c.result_status
    END AS effective_status
FROM dq_gov_evaluations AS e
CROSS JOIN dq_gov_rules AS r
LEFT JOIN dq_gov_check_evidence AS c
  ON c.evaluation_id = e.evaluation_id
 AND c.rule_id = r.rule_id
 AND c.rule_version = r.rule_version
ORDER BY e.evaluation_id,r.rule_id;
~~~

Nếu một result bị mất, **inventory CROSS JOIN sẽ vẫn tạo expected slot**, và LEFT JOIN đánh dấu NOT_RUN (giả định evaluation run đã FINAL). Cần deadline/scheduler state để phân biệt **PENDING** với **NOT_RUN** trong một run đang diễn ra.

### 6.10. Truy các affected IDs mà không gộp mẫu số

~~~sql
SELECT
    evaluation_id,
    rule_id,
    result_status,
    numerator,
    denominator,
    affected_order_ids,
    reason_code,
    evidence_ref
FROM dq_gov_check_evidence
WHERE result_status <> 'PASS'
ORDER BY evaluation_id,rule_id;
~~~

Kỳ vọng EV1 có O103 (completeness), O104 (timeliness), ledger UNKNOWN; EV2 có O104 (timeliness) và không còn O103. **Sự vắng O103 trong affected IDs của EV2 là kết quả sửa trên S2**, không chứng minh S1 chưa từng FAIL.


## 7. PostgreSQL: ngoại lệ, quyết định và lịch sử bất biến

### 7.1. Waiver phải có scope và phê duyệt tách biệt

~~~sql
CREATE TEMP TABLE dq_gov_waivers (
    waiver_id text PRIMARY KEY,
    evaluation_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    rule_id text NOT NULL,
    affected_order_id text NOT NULL,
    requested_by text NOT NULL,
    approved_by_data_owner text NOT NULL,
    approved_by_risk_owner text NOT NULL,
    state text NOT NULL CHECK (
        state IN ('REQUESTED','APPROVED','REVOKED')
    ),
    valid_from timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    reason text NOT NULL,
    compensating_control text NOT NULL,
    corrective_action_owner text NOT NULL,
    CHECK (expires_at > valid_from),
    CHECK (requested_by <> approved_by_data_owner),
    CHECK (requested_by <> approved_by_risk_owner),
    CHECK (approved_by_data_owner <> approved_by_risk_owner)
);

INSERT INTO dq_gov_waivers VALUES
('W1','EV2','S2','EVENT_TIMELINESS','O104',
 'operations','data_owner','risk_owner',
 'APPROVED',
 '2026-11-20 12:25:00+00',
 '2026-11-21 12:25:00+00',
 '2026-11-20 12:25:00+00',
 'Consumer accepts 60 seconds late arrival for O104',
 'Attach late flag and notify downstream consumer',
 'ingestion_platform');
~~~

Trong production, approval không nên là các string do requester tự điền. Cần **identity service, chữ ký/approval events độc lập, kiểm quyền tại thời điểm phê duyệt, SoD và chính sách revocation**. Một row chứa chuỗi **approved_by** chỉ là fixture mô phỏng, không chứng minh có sự phê duyệt thật.

**Waiver W1 chỉ đúng cho một tuple cụ thể:** EV2 + S2 + EVENT_TIMELINESS + O104 + valid window. Nếu rule khác FAIL hoặc snapshot đổi, không được kế thừa W1 tự động.

### 7.2. Decision ledger ghi mới, không sửa bản cũ

~~~sql
CREATE TEMP TABLE dq_gov_decisions (
    decision_id text PRIMARY KEY,
    evaluation_id text NOT NULL,
    decision_code text NOT NULL CHECK (
        decision_code IN (
            'BLOCKED',
            'RELEASED',
            'RELEASED_WITH_EXCEPTION'
        )
    ),
    recorded_at timestamptz NOT NULL,
    actor text NOT NULL,
    waiver_id text,
    supersedes_decision_id text,
    reason text NOT NULL
);

INSERT INTO dq_gov_decisions VALUES
('D1','EV1','BLOCKED',
 '2026-11-20 12:08:00+00',
 'data_product_owner',NULL,NULL,
 'Two FAILs and ledger reference not final'),
('D2','EV2','BLOCKED',
 '2026-11-20 12:23:00+00',
 'data_product_owner',NULL,NULL,
 'EVENT_TIMELINESS is still 5 of 6'),
('D3','EV2','RELEASED_WITH_EXCEPTION',
 '2026-11-20 12:28:00+00',
 'release_authority','W1','D2',
 'Approved bounded timeliness exception for O104');
~~~

D3 **supersedes D2 cùng evaluation EV2**, không sửa EV2 và không xóa D2. D1 gắn EV1/S1, vẫn bất biến. Trong hệ thống production cần foreign keys, unique decision sequence, optimistic concurrency, authorization và **append-only enforcement** ở DB/storage.

### 7.3. Tổng hợp evidence trên inventory trước khi quyết định

~~~sql
CREATE TEMP VIEW dq_gov_evaluation_guard AS
SELECT
    e.evaluation_id,
    e.source_snapshot_id,
    e.ledger_snapshot_id,
    e.evaluated_at,
    count(*)::integer AS required_rules,
    count(c.evaluation_id)::integer AS recorded_results,
    count(*) FILTER (
        WHERE c.result_status = 'PASS'
    )::integer AS passed,
    count(*) FILTER (
        WHERE c.result_status = 'FAIL'
    )::integer AS failed,
    count(*) FILTER (
        WHERE c.result_status = 'UNKNOWN'
    )::integer AS unknowns,
    count(*) FILTER (
        WHERE c.evaluation_id IS NULL
    )::integer AS missing_results,
    count(*) FILTER (
        WHERE c.evaluation_id IS NOT NULL
          AND (
            c.result_status
                IS DISTINCT FROM computed.result_status
            OR c.numerator
                IS DISTINCT FROM computed.numerator
            OR c.denominator
                IS DISTINCT FROM computed.denominator
          )
    )::integer AS recomputed_mismatches,
    count(*) FILTER (
        WHERE c.evaluation_id IS NOT NULL
          AND (
            c.source_snapshot_id
                IS DISTINCT FROM e.source_snapshot_id
            OR c.ledger_snapshot_id
                IS DISTINCT FROM e.ledger_snapshot_id
            OR c.validator_build
                IS DISTINCT FROM e.validator_build
            OR c.recorded_at
                IS DISTINCT FROM e.evaluated_at
          )
    )::integer AS invalid_lineage
FROM dq_gov_evaluations AS e
CROSS JOIN dq_gov_rules AS r
LEFT JOIN dq_gov_check_evidence AS c
  ON c.evaluation_id = e.evaluation_id
 AND c.rule_id = r.rule_id
 AND c.rule_version = r.rule_version
LEFT JOIN dq_gov_rule_metrics AS computed
  ON computed.evaluation_id = e.evaluation_id
 AND computed.rule_id = r.rule_id
WHERE r.required
GROUP BY
    e.evaluation_id,e.source_snapshot_id,
    e.ledger_snapshot_id,e.evaluated_at;
~~~

Kỳ vọng EV1 **4 required/4 recorded/1 PASS/2 FAIL/1 UNKNOWN**, EV2 **4/4/3 PASS/1 FAIL/0 UNKNOWN**, không missing hay invalid lineage.

**Đếm từ rule inventory** nên một evidence bị xóa sẽ hiển thị **missing_results**, không bị loại khỏi denominator. Với rule có điều kiện applicability, cần sinh inventory theo scope và giữ N/A có phê duyệt riêng.

### 7.4. Kiểm quyết định bằng dữ liệu và policy

~~~sql
CREATE TEMP VIEW dq_gov_decision_verification AS
SELECT
    d.decision_id,
    d.evaluation_id,
    d.decision_code,
    d.recorded_at,
    e.source_snapshot_id,
    g.required_rules,
    g.recorded_results,
    g.passed,
    g.failed,
    g.unknowns,
    w.waiver_id,
    CASE
        WHEN p.manifest_id_count <> p.expected_rows
          OR p.observed_rows <> p.expected_rows
          OR p.observed_unique_ids <> p.expected_rows
          OR p.missing_expected_ids <> 0
          OR p.unexpected_ids <> 0
          OR g.recorded_results <> g.required_rules
          OR g.invalid_lineage > 0
          OR g.recomputed_mismatches > 0
          OR g.missing_results > 0
            THEN 'INVALID_EVIDENCE_OR_POPULATION'

        WHEN d.decision_code = 'BLOCKED'
         AND (g.failed > 0 OR g.unknowns > 0)
            THEN 'CONSISTENT_BLOCK'

        WHEN d.decision_code = 'RELEASED'
         AND g.passed = g.required_rules
         AND g.failed = 0
         AND g.unknowns = 0
         AND d.waiver_id IS NULL
            THEN 'CONSISTENT_STRICT_RELEASE'

        WHEN d.decision_code = 'RELEASED_WITH_EXCEPTION'
         AND g.required_rules = 4
         AND g.passed = 3
         AND g.failed = 1
         AND g.unknowns = 0
         AND w.waiver_id IS NOT NULL
         AND w.evaluation_id = d.evaluation_id
         AND w.source_snapshot_id = e.source_snapshot_id
         AND w.rule_id = 'EVENT_TIMELINESS'
         AND w.affected_order_id = 'O104'
         AND w.state = 'APPROVED'
         AND w.valid_from <= d.recorded_at
         AND d.recorded_at < w.expires_at
         AND w.recorded_at <= d.recorded_at
         AND w.requested_by <> w.approved_by_data_owner
         AND w.requested_by <> w.approved_by_risk_owner
         AND w.approved_by_data_owner
               <> w.approved_by_risk_owner
         AND time_rule.result_status = 'FAIL'
         AND time_rule.affected_order_ids
               = ARRAY['O104']::text[]
         AND time_policy.exception_allowed IS TRUE
         AND d.supersedes_decision_id = 'D2'
         AND previous.evaluation_id = d.evaluation_id
         AND previous.decision_code = 'BLOCKED'
         AND previous.recorded_at < d.recorded_at
            THEN 'CONSISTENT_EXCEPTION_RELEASE'

        ELSE 'INVALID_OR_UNAUTHORIZED_DECISION'
    END AS verification_status
FROM dq_gov_decisions AS d
JOIN dq_gov_evaluations AS e
  ON e.evaluation_id = d.evaluation_id
JOIN dq_gov_evaluation_guard AS g
  ON g.evaluation_id = d.evaluation_id
JOIN dq_gov_population_integrity AS p
  ON p.evaluation_id = d.evaluation_id
LEFT JOIN dq_gov_waivers AS w
  ON w.waiver_id = d.waiver_id
LEFT JOIN dq_gov_check_evidence AS time_rule
  ON time_rule.evaluation_id = d.evaluation_id
 AND time_rule.rule_id = 'EVENT_TIMELINESS'
LEFT JOIN dq_gov_rules AS time_policy
  ON time_policy.rule_id = time_rule.rule_id
 AND time_policy.rule_version = time_rule.rule_version
LEFT JOIN dq_gov_decisions AS previous
  ON previous.decision_id = d.supersedes_decision_id;
~~~

~~~sql
SELECT
    decision_id,
    evaluation_id,
    decision_code,
    verification_status
FROM dq_gov_decision_verification
ORDER BY recorded_at;
~~~

Kỳ vọng:

~~~text
D1  EV1  BLOCKED                  CONSISTENT_BLOCK
D2  EV2  BLOCKED                  CONSISTENT_BLOCK
D3  EV2  RELEASED_WITH_EXCEPTION  CONSISTENT_EXCEPTION_RELEASE
~~~

**Điều kiện ở trên được cố ý khóa vào fixture** để dạy nguyên tắc. Production không nên hardcode D2, O104 hay bốn rules; phải lưu **policy version, allowed-exception inventory, exact failed ID set, approver roles, risk limits, expiry và scope binding** rồi áp bộ policy engine có kiểm thử độc lập. Nếu có hai FAIL, W1 không được “che” cả hai; nếu một FAIL ngoài EVENT_TIMELINESS xuất hiện, không được release.

### 7.5. Đọc current decision không làm mất lịch sử

~~~sql
-- Trạng thái mới nhất tại thời điểm hiện nay của fixture:
SELECT decision_id, evaluation_id, decision_code, recorded_at
FROM dq_gov_decisions
ORDER BY recorded_at DESC, decision_id DESC
LIMIT 1;
~~~

Kỳ vọng **D3**.

~~~sql
-- Tái hiện điều tổ chức biết ở thời điểm 12:24:
SELECT decision_id, evaluation_id, decision_code, recorded_at
FROM dq_gov_decisions
WHERE recorded_at <= '2026-11-20 12:24:00+00'
ORDER BY recorded_at DESC, decision_id DESC
LIMIT 1;
~~~

Kỳ vọng **D2 BLOCKED**, không phải D3. Với nhiều batches, luôn lọc batch/tenant qua evaluation+manifest; truy vấn minh họa này chỉ có một batch.

### 7.6. Lưu publication action riêng và kiểm đúng source được duyệt

~~~sql
CREATE TEMP TABLE dq_gov_publication_actions (
    publication_id text PRIMARY KEY,
    decision_id text NOT NULL,
    published_snapshot_id text NOT NULL,
    published_at timestamptz NOT NULL,
    state text NOT NULL,
    idempotency_key text NOT NULL UNIQUE,
    consumer_contract text NOT NULL
);

INSERT INTO dq_gov_publication_actions VALUES
('PUB1','D3','S2',
 '2026-11-20 12:29:00+00',
 'SIMULATED_PUBLISHED',
 'ORDERS-20261120|S2|D3',
 'orders-daily-v1');

SELECT
    a.publication_id,
    a.state,
    a.published_snapshot_id,
    e.source_snapshot_id AS approved_snapshot,
    v.verification_status,
    CASE
        WHEN a.published_snapshot_id = e.source_snapshot_id
         AND a.published_at >= d.recorded_at
         AND v.verification_status IN (
             'CONSISTENT_STRICT_RELEASE',
             'CONSISTENT_EXCEPTION_RELEASE'
         )
            THEN 'PUBLICATION_LINKAGE_VALID'
        ELSE 'PUBLICATION_LINKAGE_INVALID'
    END AS publication_check
FROM dq_gov_publication_actions AS a
JOIN dq_gov_decisions AS d
  ON d.decision_id = a.decision_id
JOIN dq_gov_evaluations AS e
  ON e.evaluation_id = d.evaluation_id
JOIN dq_gov_decision_verification AS v
  ON v.decision_id = d.decision_id;
~~~

Kỳ vọng **PUB1/S2, approved snapshot S2, PUBLICATION_LINKAGE_VALID**. Đó mới chỉ là **linkage hợp lệ trên bảng mô phỏng**, không chứng minh consumer thực nhận dữ liệu hoặc phát hành vật lý thành công. Production cần publication acknowledgments, versioned destination manifest và reconciliation consumer.

### 7.7. Audit event timeline không update verdict cũ

~~~sql
CREATE TEMP TABLE dq_gov_audit_events (
    audit_event_id text PRIMARY KEY,
    artifact_type text NOT NULL,
    artifact_id text NOT NULL,
    action_code text NOT NULL,
    recorded_at timestamptz NOT NULL
);

INSERT INTO dq_gov_audit_events VALUES
('A01','SOURCE_SNAPSHOT','S1','SNAPSHOT_CAPTURED',
 '2026-11-20 12:00:00+00'),
('A02','EVALUATION','EV1','EVALUATION_RECORDED',
 '2026-11-20 12:05:00+00'),
('A03','DECISION','D1','BLOCKED',
 '2026-11-20 12:08:00+00'),
('A04','SOURCE_SNAPSHOT','S2','CORRECTION_SNAPSHOT',
 '2026-11-20 12:15:00+00'),
('A05','EVALUATION','EV2','EVALUATION_RECORDED',
 '2026-11-20 12:20:00+00'),
('A06','DECISION','D2','BLOCKED',
 '2026-11-20 12:23:00+00'),
('A07','WAIVER','W1','APPROVED',
 '2026-11-20 12:25:00+00'),
('A08','DECISION','D3','RELEASED_WITH_EXCEPTION',
 '2026-11-20 12:28:00+00'),
('A09','PUBLICATION','PUB1','SIMULATED_PUBLISHED',
 '2026-11-20 12:29:00+00');

SELECT *
FROM dq_gov_audit_events
ORDER BY recorded_at,audit_event_id;
~~~

Kỳ vọng **9 sự kiện audit** theo thứ tự. Trong production, ghi audit event và thay đổi có tính nghiệp vụ bằng transaction/outbox đáng tin hoặc event store, hạn chế trạng thái “decision có mà audit log chưa được ghi”. Chỉ INSERT vào bảng audit có thể bị giả mạo nếu quyền ghi không được kiểm soát; cần immutable retention và kiểm chứng provenance.


### 7.8. Oracle độc lập cho bốn rule ở hai lần đánh giá

Một bộ test tốt khai báo **expected** trước khi gọi logic tạo actual; không lấy bảng kết quả actual làm oracle của chính nó.

~~~sql
CREATE TEMP TABLE dq_gov_golden_oracle (
    evaluation_id text NOT NULL,
    rule_id text NOT NULL,
    expected_status text NOT NULL,
    expected_num integer,
    expected_den integer,
    expected_affected_ids text[] NOT NULL,
    PRIMARY KEY(evaluation_id,rule_id)
);

INSERT INTO dq_gov_golden_oracle VALUES
('EV1','CUSTOMER_COMPLETENESS','FAIL',5,6,ARRAY['O103']),
('EV1','ORDER_UNIQUENESS','PASS',6,6,ARRAY[]::text[]),
('EV1','EVENT_TIMELINESS','FAIL',5,6,ARRAY['O104']),
('EV1','LEDGER_AMOUNT_ACCURACY','UNKNOWN',
 NULL,NULL,ARRAY[]::text[]),

('EV2','CUSTOMER_COMPLETENESS','PASS',6,6,ARRAY[]::text[]),
('EV2','ORDER_UNIQUENESS','PASS',6,6,ARRAY[]::text[]),
('EV2','EVENT_TIMELINESS','FAIL',5,6,ARRAY['O104']),
('EV2','LEDGER_AMOUNT_ACCURACY','PASS',6,6,ARRAY[]::text[]);
~~~

~~~sql
CREATE TEMP VIEW dq_gov_oracle_mismatches AS
SELECT
    coalesce(o.evaluation_id,c.evaluation_id)
        AS evaluation_id,
    coalesce(o.rule_id,c.rule_id) AS rule_id,
    o.expected_status,
    c.result_status AS actual_status,
    o.expected_num,
    c.numerator AS actual_num,
    o.expected_den,
    c.denominator AS actual_den,
    o.expected_affected_ids,
    c.affected_order_ids AS actual_affected_ids
FROM dq_gov_golden_oracle AS o
FULL JOIN dq_gov_check_evidence AS c
  ON c.evaluation_id = o.evaluation_id
 AND c.rule_id = o.rule_id
WHERE o.expected_status
          IS DISTINCT FROM c.result_status
   OR o.expected_num
          IS DISTINCT FROM c.numerator
   OR o.expected_den
          IS DISTINCT FROM c.denominator
   OR o.expected_affected_ids
          IS DISTINCT FROM c.affected_order_ids;
~~~

~~~sql
SELECT * FROM dq_gov_oracle_mismatches
ORDER BY evaluation_id,rule_id;
~~~

Kỳ vọng **0 rows**, kể cả số lượng phần tử và order IDs affected. FULL JOIN phát hiện **expected-only** và **actual-only** rows; so tổng PASS/FAIL có thể bị hai sai lệch bù nhau.

### 7.9. Decision oracle và assertions cho lần chạy

~~~sql
CREATE TEMP TABLE dq_gov_expected_decisions (
    decision_id text PRIMARY KEY,
    expected_code text NOT NULL,
    expected_verification text NOT NULL
);

INSERT INTO dq_gov_expected_decisions VALUES
('D1','BLOCKED','CONSISTENT_BLOCK'),
('D2','BLOCKED','CONSISTENT_BLOCK'),
('D3','RELEASED_WITH_EXCEPTION',
 'CONSISTENT_EXCEPTION_RELEASE');

SELECT
    x.decision_id,
    x.expected_code,
    a.decision_code AS actual_code,
    x.expected_verification,
    a.verification_status AS actual_verification
FROM dq_gov_expected_decisions AS x
FULL JOIN dq_gov_decision_verification AS a
  ON a.decision_id = x.decision_id
WHERE x.expected_code IS DISTINCT FROM a.decision_code
   OR x.expected_verification
        IS DISTINCT FROM a.verification_status;
~~~

Kỳ vọng **0 decision mismatches**. Tổng hợp regression:

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_gov_golden_oracle) = 8
         AND (SELECT count(*)
              FROM dq_gov_check_evidence) = 8
         AND (SELECT count(*)
              FROM dq_gov_oracle_mismatches) = 0
         AND (SELECT count(*)
              FROM dq_gov_decision_verification
              WHERE verification_status IN (
                  'CONSISTENT_BLOCK',
                  'CONSISTENT_EXCEPTION_RELEASE'
              )) = 3
         AND (SELECT count(*)
              FROM dq_gov_audit_events) = 9
         AND (SELECT count(*)
              FROM dq_gov_publication_actions
              WHERE state = 'SIMULATED_PUBLISHED') = 1
        THEN 'PASS_GOVERNANCE_FIXTURE_TEST'
        ELSE 'FAIL_GOVERNANCE_FIXTURE_TEST'
    END AS test_outcome;
~~~

**PASS_GOVERNANCE_FIXTURE_TEST** là kết quả của **bộ kiểm thử quản trị**, không phải tuyên bố dữ liệu EV2 có 4/4 PASS. EV2 vẫn có một rule FAIL; D3 là quyết định có ngoại lệ được kiểm chứng.

## 8. Mutation tests: chứng minh evidence và decision gate đủ nhạy

Chạy từng mutation trong một transaction rồi **ROLLBACK**, không để lại thay đổi baseline. Các UPDATE bên dưới **chỉ dành cho bảng TEMP fixture**; production phải dùng revision/compensating events, không sửa bản ghi lịch sử.

### 8.1. Ngoại lệ hết hạn trước khi quyết định

~~~sql
BEGIN;

UPDATE dq_gov_waivers
SET expires_at = '2026-11-20 12:26:00+00'
WHERE waiver_id = 'W1';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id = 'D3';

ROLLBACK;
~~~

Kỳ vọng **D3 INVALID_OR_UNAUTHORIZED_DECISION** vì thời điểm quyết định 12:28 nằm **sau** expiry 12:26. Sau rollback trở về CONSISTENT_EXCEPTION_RELEASE.

### 8.2. Waiver chỉ cho sai ID

~~~sql
BEGIN;

UPDATE dq_gov_waivers
SET affected_order_id = 'O103'
WHERE waiver_id = 'W1';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id = 'D3';

ROLLBACK;
~~~

Kỳ vọng **INVALID_OR_UNAUTHORIZED_DECISION**. Không dùng ngoại lệ cho O104 để cho qua lỗi của O103 hoặc đơn khác.

### 8.3. Metric bị sửa nhưng status vẫn FAIL

~~~sql
BEGIN;

UPDATE dq_gov_check_evidence
SET numerator = 4,
    affected_order_ids = ARRAY['O104','O105']
WHERE evaluation_id = 'EV2'
  AND rule_id = 'EVENT_TIMELINESS';

SELECT evaluation_id, rule_id,
       numerator, denominator, result_status
FROM dq_gov_check_evidence
WHERE evaluation_id = 'EV2'
  AND rule_id = 'EVENT_TIMELINESS';

SELECT evaluation_id,recomputed_mismatches
FROM dq_gov_evaluation_guard
WHERE evaluation_id = 'EV2';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id = 'D3';

ROLLBACK;
~~~

Dù **4/6 FAIL** qua constraint hình thức, nó **mâu thuẫn với snapshot S2** (5/6). Expected **recomputed_mismatches=1** và D3 **INVALID_EVIDENCE_OR_POPULATION**. Đây là minh họa rằng chỉ kiểm chuỗi FAIL/đúng kiểu dữ liệu chưa đủ.

### 8.4. Sửa raw S1 trong lúc lưu bằng chứng cũ

~~~sql
BEGIN;

UPDATE dq_gov_source_rows
SET customer_id='C03'
WHERE snapshot_id='S1'
  AND order_id='O103';

SELECT evaluation_id,rule_id,numerator
FROM dq_gov_rule_metrics
WHERE evaluation_id='EV1'
  AND rule_id='CUSTOMER_COMPLETENESS';

SELECT evaluation_id,recomputed_mismatches
FROM dq_gov_evaluation_guard
WHERE evaluation_id='EV1';

ROLLBACK;
~~~

Trong transaction, **recomputed metric EV1 thành 6/6** trong khi frozen evidence EV1 vẫn **5/6 FAIL**; mismatch cảnh báo snapshot có thể đã bị viết lại. Sau rollback, S1 trở về bất biến.

**Cảnh báo bằng chứng độc lập:** Recompute từ bản raw có thể bị sửa **không đủ chống giả mạo** nếu người sửa cũng sửa evidence. Production cần immutable object/version, trusted timestamp, digest/chữ ký và kiểm soát quyền.

### 8.5. Một quyết định release tự mâu thuẫn với kết quả

~~~sql
BEGIN;

UPDATE dq_gov_decisions
SET decision_code='RELEASED'
WHERE decision_id='D2';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id='D2';

ROLLBACK;
~~~

D2 dựa trên EV2 còn **EVENT_TIMELINESS FAIL** và chưa có waiver; quyết định RELEASED phải **INVALID_OR_UNAUTHORIZED_DECISION**. Không được cho qua chỉ vì phần lớn rules PASS.

### 8.6. Mất một evidence result trong quá khứ

~~~sql
BEGIN;

DELETE FROM dq_gov_check_evidence
WHERE evaluation_id='EV1'
  AND rule_id='LEDGER_AMOUNT_ACCURACY';

SELECT evaluation_id,required_rules,
       recorded_results,missing_results
FROM dq_gov_evaluation_guard
WHERE evaluation_id='EV1';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id='D1';

ROLLBACK;
~~~

Kỳ vọng EV1 **required=4, recorded=3, missing=1**; D1 **INVALID_EVIDENCE_OR_POPULATION** theo policy verifier của fixture. D1 vẫn là quyết định BLOCK đúng về mặt ý định, nhưng **bằng chứng phục vụ kiểm toán bị thiếu**, không thể gọi verification PASS.

### 8.7. Source ID set sai dù đủ sáu rows

~~~sql
BEGIN;

UPDATE dq_gov_source_rows
SET order_id='O105'
WHERE snapshot_id='S2'
  AND order_id='O106';

SELECT evaluation_id,expected_rows,observed_rows,
       observed_unique_ids,missing_expected_ids
FROM dq_gov_population_integrity
WHERE evaluation_id='EV2';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id='D3';

ROLLBACK;
~~~

S2 vẫn có **6 rows** nhưng chỉ **5 distinct business IDs**, thiếu O106. **Gate không được release**, dù COUNT(*) đúng. Nếu lấy expected IDs từ source thay manifest M1, lỗi này sẽ biến mất khỏi cả tử số và mẫu số.

### 8.8. Một trường hợp không được sửa bằng waiver

Thử thay result **CUSTOMER_COMPLETENESS EV2** thành FAIL (với evidence snapshot hợp lệ ở một run mới) rồi áp W1 timeliness. Quyết định D3 phải **bị chặn**, vì W1 chỉ bao phủ O104/EVENT_TIMELINESS. Một exception engine kiểu “nếu bất kỳ waiver approved thì release” là **lỗi quản trị nghiêm trọng**.

### 8.9. Các assertion cần có trong CI

Một job regression đạt khi các điều kiện sau đều đúng:
- 2 snapshots nguồn, mỗi bản có 6 rows, đúng expected ID set M1.
- EV1 có 1 PASS/2 FAIL/1 UNKNOWN; EV2 có 3 PASS/1 FAIL/0 UNKNOWN.
- EV1 accuracy tham chiếu L1 NOT_FINAL; EV2 accuracy tham chiếu L2 FINAL.
- O103 chỉ được sửa trên S2; O104 vẫn có latency 360 giây.
- Decision D1/D2/D3 có đủ identity, scope, thời gian và supersedes.
- Waiver W1 không áp dụng ngoài EV2/S2/timeliness/O104 hoặc ngoài hiệu lực.
- D3 không được xem là strict quality PASS hay strict RELEASE.
- Các bản ghi goldens khớp per-rule và per-decision; 0 oracle mismatch.
- Bất kỳ mutation sai ở trên phải khiến verifier báo sai.
- Publication chỉ liên kết đúng **S2/D3**, không dùng S1/D2 hoặc snapshot không được duyệt.

**Trong bài, các SQL/Java là tài liệu thực hành chưa được chạy thực tế.** Để triển khai, CI cần chạy trong môi trường PostgreSQL/JDK tương ứng, kiểm exit codes, assertions và quyền, nhưng không thay phần QA nội dung học thuật ở bước sau.


## 9. Java 17: kiểm chứng evidence và quyết định có ngoại lệ

Chương trình dưới đây dùng **Java 17, BigDecimal, Instant, immutable record và Map/Set**. Không cần thư viện ngoài. Nó tái hiện hai snapshots, bốn checks cho hai lần đánh giá, bộ expected oracle độc lập, waiver W1, ba quyết định và một publication mô phỏng.

**Lưu ý phạm vi:** Đây là **chương trình minh họa fixture/contract**. Nó không kết nối PostgreSQL hoặc xác thực chữ ký phê duyệt thật. Production cần đọc audit artifacts từ storage có quyền, ledger/reference đã chốt và policy engine.

### 9.1. Chương trình tham khảo có assertions

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class QualityEvidenceGovernanceInspector {
    enum Status { PASS, FAIL, UNKNOWN }

    enum DecisionCode {
        BLOCKED,
        RELEASED,
        RELEASED_WITH_EXCEPTION
    }

    record Order(
        String orderId,
        String customerId,
        BigDecimal amountUsd,
        Instant eventAt,
        Instant receivedAt
    ) {}

    record Snapshot(
        String id,
        List<Order> rows
    ) {}

    record Ledger(
        String id,
        boolean finalized,
        Map<String, BigDecimal> expectedAmounts
    ) {}

    record Evaluation(
        String id,
        String sourceSnapshotId,
        String ledgerSnapshotId,
        Instant evaluatedAt
    ) {}

    record Evidence(
        String evaluationId,
        String ruleId,
        String sourceSnapshotId,
        String ledgerSnapshotId,
        String ruleVersion,
        Status status,
        Integer numerator,
        Integer denominator,
        Set<String> affectedIds,
        String evidenceRef
    ) {}

    record Expected(
        Status status,
        Integer numerator,
        Integer denominator,
        Set<String> affectedIds
    ) {}

    record Waiver(
        String id,
        String evaluationId,
        String sourceSnapshotId,
        String ruleId,
        String affectedOrderId,
        String requestedBy,
        String dataApprover,
        String riskApprover,
        Instant recordedAt,
        Instant validFrom,
        Instant expiresAt,
        boolean approved
    ) {}

    record Decision(
        String id,
        String evaluationId,
        DecisionCode code,
        Instant recordedAt,
        String waiverId,
        String supersedesId
    ) {}

    record Publication(
        String id,
        String decisionId,
        String sourceSnapshotId,
        Instant publishedAt,
        String idempotencyKey
    ) {}

    static final Set<String> REQUIRED_RULES = Set.of(
        "CUSTOMER_COMPLETENESS",
        "ORDER_UNIQUENESS",
        "EVENT_TIMELINESS",
        "LEDGER_AMOUNT_ACCURACY"
    );

    static final Instant D1_AT =
        Instant.parse("2026-11-20T12:08:00Z");
    static final Instant D2_AT =
        Instant.parse("2026-11-20T12:23:00Z");
    static final Instant W1_AT =
        Instant.parse("2026-11-20T12:25:00Z");
    static final Instant D3_AT =
        Instant.parse("2026-11-20T12:28:00Z");

    static void check(boolean ok, String label) {
        if (!ok) {
            throw new AssertionError(label);
        }
    }

    static Instant instant(String value) {
        return Instant.parse(value);
    }

    static Order row(
            String id,
            String customer,
            String amount,
            String eventTime,
            String receiveTime) {
        return new Order(
            id, customer, new BigDecimal(amount),
            instant(eventTime), instant(receiveTime));
    }

    static Snapshot snapshot(
            String id, List<Order> rows) {
        return new Snapshot(id, List.copyOf(rows));
    }

    static Ledger ledger(
            String id,
            boolean finalized,
            Map<String, BigDecimal> values) {
        return new Ledger(id, finalized, Map.copyOf(values));
    }

    static BigDecimal amount(String value) {
        return new BigDecimal(value);
    }

    static BigDecimal sum(List<Order> rows) {
        BigDecimal total = BigDecimal.ZERO;
        for (Order row : rows) {
            total = total.add(row.amountUsd());
        }
        return total;
    }

    static Evidence evidence(
            Evaluation evaluation,
            String ruleId,
            Status status,
            Integer numerator,
            Integer denominator,
            Set<String> affectedIds) {
        return new Evidence(
            evaluation.id(), ruleId,
            evaluation.sourceSnapshotId(),
            evaluation.ledgerSnapshotId(),
            "v1", status, numerator, denominator,
            Set.copyOf(affectedIds),
            "evidence://" + evaluation.id() + "/" + ruleId);
    }

    static Map<String,Evidence> evaluate(
            Evaluation evaluation,
            Snapshot snapshot,
            Ledger reference,
            Set<String> expectedOrderIds) {

        check(
            snapshot.id().equals(
                evaluation.sourceSnapshotId()),
            "Source snapshot does not match evaluation");
        check(
            reference.id().equals(
                evaluation.ledgerSnapshotId()),
            "Ledger snapshot does not match evaluation");

        int observed = snapshot.rows().size();
        Set<String> observedIds = new HashSet<>();
        Set<String> duplicateIds = new HashSet<>();
        Set<String> missingCustomers = new HashSet<>();
        Set<String> lateIds = new HashSet<>();
        Set<String> incorrectAmounts = new HashSet<>();
        Map<String,Order> byId = new HashMap<>();

        for (Order row : snapshot.rows()) {
            if (!observedIds.add(row.orderId())) {
                duplicateIds.add(row.orderId());
            }
            byId.putIfAbsent(row.orderId(), row);
            if (row.customerId() == null
                    || row.customerId().isBlank()) {
                missingCustomers.add(row.orderId());
            }
            Duration lag = Duration.between(
                row.eventAt(), row.receivedAt());
            if (lag.isNegative()
                    || lag.compareTo(
                        Duration.ofSeconds(300)) > 0) {
                lateIds.add(row.orderId());
            }
            if (reference.finalized()) {
                BigDecimal expectedAmount =
                    reference.expectedAmounts().get(
                        row.orderId());
                if (expectedAmount == null
                        || expectedAmount.compareTo(
                            row.amountUsd()) != 0) {
                    incorrectAmounts.add(row.orderId());
                }
            }
        }

        // Release guard: manifest independent from observed.
        check(observed == 6, "Fixture source row count");
        check(
            observedIds.equals(expectedOrderIds),
            "Source ID set mismatch");
        check(duplicateIds.isEmpty(),
            "Duplicate business order IDs");
        check(
            reference.finalized()
                ? reference.expectedAmounts().keySet()
                    .equals(expectedOrderIds)
                : reference.expectedAmounts().isEmpty(),
            "Reference maturity/manifest mismatch");

        Map<String,Evidence> result = new LinkedHashMap<>();
        result.put(
            "CUSTOMER_COMPLETENESS",
            evidence(evaluation,"CUSTOMER_COMPLETENESS",
                missingCustomers.isEmpty()
                    ? Status.PASS : Status.FAIL,
                observed-missingCustomers.size(),
                observed,missingCustomers));

        result.put(
            "ORDER_UNIQUENESS",
            evidence(evaluation,"ORDER_UNIQUENESS",
                duplicateIds.isEmpty()
                    ? Status.PASS : Status.FAIL,
                observedIds.size(),observed,duplicateIds));

        result.put(
            "EVENT_TIMELINESS",
            evidence(evaluation,"EVENT_TIMELINESS",
                lateIds.isEmpty() ? Status.PASS : Status.FAIL,
                observed-lateIds.size(),observed,lateIds));

        if (!reference.finalized()) {
            result.put(
                "LEDGER_AMOUNT_ACCURACY",
                evidence(evaluation,
                    "LEDGER_AMOUNT_ACCURACY",
                    Status.UNKNOWN,null,null,Set.of()));
        } else {
            result.put(
                "LEDGER_AMOUNT_ACCURACY",
                evidence(evaluation,
                    "LEDGER_AMOUNT_ACCURACY",
                    incorrectAmounts.isEmpty()
                        ? Status.PASS : Status.FAIL,
                    observed-incorrectAmounts.size(),
                    observed,incorrectAmounts));
        }
        return Map.copyOf(result);
    }

    // Expected oracle không gọi evaluate() để sinh expected.
    static Map<String,Expected> golden() {
        return Map.ofEntries(
            Map.entry(
                "EV1|CUSTOMER_COMPLETENESS",
                new Expected(
                    Status.FAIL,5,6,Set.of("O103"))),
            Map.entry(
                "EV1|ORDER_UNIQUENESS",
                new Expected(
                    Status.PASS,6,6,Set.of())),
            Map.entry(
                "EV1|EVENT_TIMELINESS",
                new Expected(
                    Status.FAIL,5,6,Set.of("O104"))),
            Map.entry(
                "EV1|LEDGER_AMOUNT_ACCURACY",
                new Expected(
                    Status.UNKNOWN,null,null,Set.of())),

            Map.entry(
                "EV2|CUSTOMER_COMPLETENESS",
                new Expected(
                    Status.PASS,6,6,Set.of())),
            Map.entry(
                "EV2|ORDER_UNIQUENESS",
                new Expected(
                    Status.PASS,6,6,Set.of())),
            Map.entry(
                "EV2|EVENT_TIMELINESS",
                new Expected(
                    Status.FAIL,5,6,Set.of("O104"))),
            Map.entry(
                "EV2|LEDGER_AMOUNT_ACCURACY",
                new Expected(
                    Status.PASS,6,6,Set.of()))
        );
    }

    static boolean waiverValid(
            Waiver w,
            Decision d,
            Evaluation evaluation,
            Map<String,Evidence> evidence) {
        if (w == null || !w.approved()) {
            return false;
        }

        Evidence time = evidence.get("EVENT_TIMELINESS");
        return w.id().equals(d.waiverId())
            && w.evaluationId().equals(evaluation.id())
            && w.sourceSnapshotId()
                .equals(evaluation.sourceSnapshotId())
            && "EVENT_TIMELINESS".equals(w.ruleId())
            && "O104".equals(w.affectedOrderId())
            && w.recordedAt().compareTo(d.recordedAt()) <= 0
            && w.validFrom().compareTo(d.recordedAt()) <= 0
            && d.recordedAt().isBefore(w.expiresAt())
            && !w.requestedBy().equals(w.dataApprover())
            && !w.requestedBy().equals(w.riskApprover())
            && !w.dataApprover().equals(w.riskApprover())
            && time != null
            && time.status() == Status.FAIL
            && Objects.equals(
                time.numerator(), 5)
            && Objects.equals(
                time.denominator(), 6)
            && time.affectedIds().equals(Set.of("O104"));
    }

    static boolean verifyDecision(
            Decision decision,
            Evaluation evaluation,
            Map<String,Evidence> results,
            Waiver waiver,
            Decision priorDecision) {

        if (!decision.evaluationId().equals(
                evaluation.id())
                || decision.recordedAt().isBefore(
                    evaluation.evaluatedAt())
                || !results.keySet().equals(REQUIRED_RULES)) {
            return false;
        }
        int passed = 0;
        int failed = 0;
        int unknowns = 0;

        for (Evidence result : results.values()) {
            if (!result.evaluationId().equals(
                    evaluation.id())
                    || !result.sourceSnapshotId().equals(
                        evaluation.sourceSnapshotId())
                    || !result.ledgerSnapshotId().equals(
                        evaluation.ledgerSnapshotId())
                    || !"v1".equals(result.ruleVersion())) {
                return false;
            }
            if (result.status() == Status.PASS) {
                passed++;
                if (result.numerator() == null
                        || result.denominator() == null
                        || !result.numerator()
                            .equals(result.denominator())) {
                    return false;
                }
            } else if (result.status() == Status.FAIL) {
                failed++;
                if (result.numerator() == null
                        || result.denominator() == null
                        || result.numerator()
                            >= result.denominator()) {
                    return false;
                }
            } else {
                unknowns++;
                if (result.numerator() != null
                        || result.denominator() != null) {
                    return false;
                }
            }
        }

        return switch (decision.code()) {
            case BLOCKED ->
                (failed > 0 || unknowns > 0)
                && decision.waiverId() == null;

            case RELEASED ->
                passed == REQUIRED_RULES.size()
                && failed == 0 && unknowns == 0
                && decision.waiverId() == null;

            case RELEASED_WITH_EXCEPTION ->
                passed == 3 && failed == 1 && unknowns == 0
                && priorDecision != null
                && priorDecision.id()
                    .equals(decision.supersedesId())
                && priorDecision.evaluationId()
                    .equals(decision.evaluationId())
                && priorDecision.code() == DecisionCode.BLOCKED
                && priorDecision.recordedAt().isBefore(
                    decision.recordedAt())
                && waiverValid(
                    waiver,decision,evaluation,results);
        };
    }
~~~

Đoạn Java ở phần này định nghĩa model và policy; tiếp theo là hàm **main** với hai snapshots và assertions. Khi chép thành file Java để chạy, **ghép cả hai đoạn Java liền nhau trong cùng class**, không ghép hai dấu đóng class. Phần tiếp theo tiếp tục ngay sau phương thức verifyDecision.


### 9.2. Tiếp tục chương trình Java: fixture và assertions

~~~java
    public static void main(String[] args) {
        Set<String> expectedOrderIds = Set.of(
            "O101","O102","O103","O104","O105","O106"
        );

        Snapshot s1 = snapshot("S1", List.of(
            row("O101","C01","10.00",
                "2026-11-20T10:00:00Z",
                "2026-11-20T10:00:30Z"),
            row("O102","C02","20.00",
                "2026-11-20T10:01:00Z",
                "2026-11-20T10:01:45Z"),
            row("O103",null,"30.00",
                "2026-11-20T10:02:00Z",
                "2026-11-20T10:02:40Z"),
            row("O104","C04","40.00",
                "2026-11-20T10:03:00Z",
                "2026-11-20T10:09:00Z"),
            row("O105","C05","50.00",
                "2026-11-20T10:04:00Z",
                "2026-11-20T10:04:50Z"),
            row("O106","C06","60.00",
                "2026-11-20T10:05:00Z",
                "2026-11-20T10:06:20Z")
        ));

        Snapshot s2 = snapshot("S2", List.of(
            row("O101","C01","10.00",
                "2026-11-20T10:00:00Z",
                "2026-11-20T10:00:30Z"),
            row("O102","C02","20.00",
                "2026-11-20T10:01:00Z",
                "2026-11-20T10:01:45Z"),
            row("O103","C03","30.00",
                "2026-11-20T10:02:00Z",
                "2026-11-20T10:02:40Z"),
            row("O104","C04","40.00",
                "2026-11-20T10:03:00Z",
                "2026-11-20T10:09:00Z"),
            row("O105","C05","50.00",
                "2026-11-20T10:04:00Z",
                "2026-11-20T10:04:50Z"),
            row("O106","C06","60.00",
                "2026-11-20T10:05:00Z",
                "2026-11-20T10:06:20Z")
        ));

        Ledger l1 = ledger(
            "L1", false, Map.of());

        Ledger l2 = ledger(
            "L2", true,
            Map.of(
                "O101",amount("10.00"),
                "O102",amount("20.00"),
                "O103",amount("30.00"),
                "O104",amount("40.00"),
                "O105",amount("50.00"),
                "O106",amount("60.00")
            ));

        Evaluation ev1 = new Evaluation(
            "EV1","S1","L1",
            instant("2026-11-20T12:05:00Z"));
        Evaluation ev2 = new Evaluation(
            "EV2","S2","L2",
            instant("2026-11-20T12:20:00Z"));

        Map<String,Evidence> results1 =
            evaluate(ev1,s1,l1,expectedOrderIds);
        Map<String,Evidence> results2 =
            evaluate(ev2,s2,l2,expectedOrderIds);

        check(
            sum(s1.rows()).compareTo(amount("210.00")) == 0,
            "S1 amount");
        check(
            sum(s2.rows()).compareTo(amount("210.00")) == 0,
            "S2 amount");
        check(
            s1.rows().get(2).customerId() == null,
            "S1 O103 missing customer is historical fact");
        check(
            "C03".equals(s2.rows().get(2).customerId()),
            "S2 O103 correction");
        check(
            Duration.between(
                s2.rows().get(3).eventAt(),
                s2.rows().get(3).receivedAt())
                .equals(Duration.ofSeconds(360)),
            "O104 still 360 seconds late");

        Map<String,Expected> expected = golden();
        check(expected.size() == 8, "Eight golden slots");

        int oracleMismatches = 0;
        for (Evaluation ev : List.of(ev1,ev2)) {
            Map<String,Evidence> results =
                ev.id().equals("EV1") ? results1 : results2;
            check(
                results.keySet().equals(REQUIRED_RULES),
                "Missing rule result for " + ev.id());

            for (String rule : new TreeSet<>(REQUIRED_RULES)) {
                Evidence actual = results.get(rule);
                Expected goldenResult =
                    expected.get(ev.id() + "|" + rule);

                if (goldenResult == null
                        || actual.status()
                           != goldenResult.status()
                        || !Objects.equals(
                            actual.numerator(),
                            goldenResult.numerator())
                        || !Objects.equals(
                            actual.denominator(),
                            goldenResult.denominator())
                        || !actual.affectedIds().equals(
                            goldenResult.affectedIds())) {
                    oracleMismatches++;
                    System.out.println(
                        "MISMATCH " + ev.id() + "/" + rule);
                }

                System.out.printf(
                    "%s %-24s %-7s %s/%s affected=%s%n",
                    ev.id(),rule,actual.status(),
                    actual.numerator(),actual.denominator(),
                    actual.affectedIds());
            }
        }

        check(oracleMismatches == 0,
            "Oracle evidence mismatch");

        check(
            results1.get("LEDGER_AMOUNT_ACCURACY")
                .status() == Status.UNKNOWN,
            "EV1 reference not final");
        check(
            results2.get("LEDGER_AMOUNT_ACCURACY")
                .status() == Status.PASS,
            "EV2 reference finalized");
        check(
            results2.get("EVENT_TIMELINESS")
                .status() == Status.FAIL,
            "Waiver must not change timeliness evidence");

        Waiver w1 = new Waiver(
            "W1","EV2","S2","EVENT_TIMELINESS","O104",
            "operations","data_owner","risk_owner",
            W1_AT,W1_AT,
            instant("2026-11-21T12:25:00Z"),true
        );

        Decision d1 = new Decision(
            "D1","EV1",DecisionCode.BLOCKED,
            D1_AT,null,null);
        Decision d2 = new Decision(
            "D2","EV2",DecisionCode.BLOCKED,
            D2_AT,null,null);
        Decision d3 = new Decision(
            "D3","EV2",
            DecisionCode.RELEASED_WITH_EXCEPTION,
            D3_AT,"W1","D2");

        check(
            verifyDecision(d1,ev1,results1,null,null),
            "D1 should be blocked");
        check(
            verifyDecision(d2,ev2,results2,null,null),
            "D2 should be blocked");
        check(
            verifyDecision(d3,ev2,results2,w1,d2),
            "D3 waiver release should be valid");

        // Không gọi D3 là RELEASED strict.
        Decision falseStrict = new Decision(
            "D3-bad","EV2",DecisionCode.RELEASED,
            D3_AT,null,"D2");
        check(
            !verifyDecision(
                falseStrict,ev2,results2,null,d2),
            "EV2 not eligible for strict release");

        // Ngoại lệ hết hạn trước quyết định 12:28.
        Waiver expired = new Waiver(
            w1.id(),w1.evaluationId(),
            w1.sourceSnapshotId(),
            w1.ruleId(),w1.affectedOrderId(),
            w1.requestedBy(),w1.dataApprover(),
            w1.riskApprover(),w1.recordedAt(),
            w1.validFrom(),
            instant("2026-11-20T12:26:00Z"),true
        );
        check(
            !verifyDecision(
                d3,ev2,results2,expired,d2),
            "Expired waiver must be rejected");

        // Ngoại lệ cho O103 không thể chấp nhận O104.
        Waiver wrongScope = new Waiver(
            w1.id(),w1.evaluationId(),
            w1.sourceSnapshotId(),
            w1.ruleId(),"O103",
            w1.requestedBy(),w1.dataApprover(),
            w1.riskApprover(),w1.recordedAt(),
            w1.validFrom(),w1.expiresAt(),true
        );
        check(
            !verifyDecision(
                d3,ev2,results2,wrongScope,d2),
            "Wrong waiver ID scope must be rejected");

        // Một publication đúng phải gắn decision và snapshot
        // đã được duyệt, không chỉ một chữ RELEASE bất kỳ.
        Publication pub1 = new Publication(
            "PUB1","D3","S2",
            instant("2026-11-20T12:29:00Z"),
            "ORDERS-20261120|S2|D3"
        );
        check(
            pub1.decisionId().equals(d3.id())
            && pub1.sourceSnapshotId().equals(
                ev2.sourceSnapshotId())
            && !pub1.publishedAt().isBefore(
                d3.recordedAt()),
            "Publication lineage mismatch");

        Publication badPub = new Publication(
            "PUB1-wrong","D3","S1",
            instant("2026-11-20T12:29:00Z"),
            "ORDERS-20261120|S1|D3"
        );
        check(
            !badPub.sourceSnapshotId().equals(
                ev2.sourceSnapshotId()),
            "Reject publishing wrong source snapshot");

        // Current-state projection phải chọn theo as-of.
        List<Decision> history = List.of(d1,d2,d3);
        Instant asOf = instant("2026-11-20T12:24:00Z");
        Decision lastKnown = null;
        for (Decision item : history) {
            if (!item.recordedAt().isAfter(asOf)
                    && (lastKnown == null
                        || item.recordedAt().isAfter(
                            lastKnown.recordedAt()))) {
                lastKnown = item;
            }
        }
        check(
            lastKnown != null
                && lastKnown.id().equals("D2"),
            "As-of 12:24 must be D2 BLOCKED");

        // Không sửa, xóa hoặc thay thế old evidence.
        check(
            results1.get("CUSTOMER_COMPLETENESS")
                .status() == Status.FAIL,
            "EV1 historical result unchanged");
        check(
            results2.get("EVENT_TIMELINESS")
                .affectedIds().equals(Set.of("O104")),
            "EV2 still records late order O104");

        System.out.println("SOURCE_S1_AMOUNT=210.00");
        System.out.println("SOURCE_S2_AMOUNT=210.00");
        System.out.println(
            "EV1=1_PASS_2_FAIL_1_UNKNOWN");
        System.out.println(
            "EV2=3_PASS_1_FAIL_0_UNKNOWN");
        System.out.println("D1=BLOCKED");
        System.out.println("D2=BLOCKED");
        System.out.println(
            "D3=RELEASED_WITH_EXCEPTION");
        System.out.println(
            "D3_WAIVER=W1 O104 TIMELINESS ONLY");
        System.out.println(
            "AS_OF_12_24=D2_BLOCKED");
        System.out.println(
            "PUBLICATION=SIMULATED_PUBLISHED S2 VIA D3");
        System.out.println(
            "ORACLE_MISMATCHES=" + oracleMismatches);
    }
}
~~~

### 9.3. Kết quả kỳ vọng

~~~text
SOURCE_S1_AMOUNT=210.00
SOURCE_S2_AMOUNT=210.00
EV1=1_PASS_2_FAIL_1_UNKNOWN
EV2=3_PASS_1_FAIL_0_UNKNOWN
D1=BLOCKED
D2=BLOCKED
D3=RELEASED_WITH_EXCEPTION
D3_WAIVER=W1 O104 TIMELINESS ONLY
AS_OF_12_24=D2_BLOCKED
PUBLICATION=SIMULATED_PUBLISHED S2 VIA D3
ORACLE_MISMATCHES=0
~~~

Đầu ra còn liệt kê đủ tám evidence results và affected IDs. Khi dùng hai đoạn mã trong mục 9, ghép đoạn 9.2 **ngay sau method verifyDecision** ở mục 9.1, trước khi đóng class. Các import ở đầu mục 9.1 chỉ viết một lần.

### 9.4. Các invariant quan trọng

- **Không tạo expected bằng actual:** phương thức golden khai báo literal, không gọi evaluate.
- **Không làm tròn tiền:** BigDecimal đọc từ string decimal và so compareTo.
- **Không dùng Instant.now:** as-of là mốc UTC được chốt, tránh flaky tests.
- **Không xóa lịch sử FAIL:** S1 O103 vẫn NULL; EV1 customer FAIL không đổi.
- **Không che latency:** S2 O104 360 giây vẫn FAIL trong EV2.
- **Không nhầm UNKNOWN với FAIL:** ledger L1 chưa FINAL không có num/den.
- **Không nhân số lần phát hành:** publication dùng idempotency key và decision/source identity.
- **Không tin string approver tùy tiện:** Java chỉ minh họa checks; production phải xác thực danh tính, quyền và approval signatures.
- **Không gọi chương trình này là một bản phát hành thật:** trạng thái SIMULATED_PUBLISHED chỉ kiểm linkage trong fixture.

### 9.5. Giới hạn của ví dụ Java

Chương trình không kiểm chữ ký, nguồn object storage, tính bất biến vật lý hay DB transaction isolation. Nó cũng **chủ động fail nếu manifest không trùng source IDs**, thay vì tự xử lý thiếu bản ghi trong population. Production phải biểu diễn sự thiếu bằng status/reason được giám sát, không để toàn bộ dashboard mất kết quả vì một exception chưa được lưu.

Model Java **chỉ minh họa bốn rule**. Để đánh giá sáu chiều của DATA_QUALITY, rule catalog cần đủ các kiểm validity và cross-system consistency khác theo consumer contract. Đừng coi bốn results PASS là bằng chứng mọi yêu cầu chất lượng đều hoàn tất.


## 10. Quy trình quản trị: ai làm gì và khi nào được quyết định?

### 10.1. RACI theo loại thay đổi

| Vai trò | Trách nhiệm chính | Không được tự ý làm |
|---|---|---|
| **Producer/source owner** | Xác thực snapshot, correction event, source contract | Sửa EV1 để che lỗi đã phát |
| **DQ engineer/platform** | Chạy checker, lưu metrics/evidence/version, monitor | Tự ký chấp nhận rủi ro nghiệp vụ |
| **Data steward** | Xem xét affected IDs, applicability và lineage | Tự sửa source truth không qua owner |
| **Data product owner** | Consumer impact và acceptance criteria | Tự phê duyệt cả rủi ro độc lập nếu policy yêu cầu hai người |
| **Risk/compliance approver** | Duyệt exception scope, expiry và compensating controls | Coi miễn trừ là thay đổi PASS quality |
| **Release authority/service** | Kiểm gate, publish đúng snapshot và decision | Phát hành snapshot chưa được duyệt |
| **Auditor** | Truy bằng chứng, kiểm lịch sử, SoD | Chỉnh raw evidence hoặc override quyết định |

RACI được version hóa theo policy. Một người có thể có nhiều vai trò về tổ chức nhưng **không được giữ vai trò không tương thích trên cùng quyết định** nếu chính sách yêu cầu separation of duties.

### 10.2. Luồng phê duyệt và phát hành

1. Producer chốt **source snapshot** và **manifest expected population**.
2. Reference owner chốt ledger/customer registry; nếu chưa FINAL, lưu **UNKNOWN**.
3. DQ checker chạy required rules đúng snapshot/rule version.
4. Lưu frozen **per-rule evidence** gồm numerator, denominator, affected IDs, code version, as-of.
5. DQ platform xác minh **completeness, integrity và snapshot/version parity**.
6. Data steward kiểm lỗi trọng yếu, quarantine/correction và impact.
7. Data product owner xác định quyết định **BLOCK, HOLD hoặc RELEASE**.
8. Nếu không đạt, giữ BLOCKED hoặc yêu cầu waiver đúng policy/scope.
9. Risk approvers kiểm business reason, expiry, compensating control, SoD.
10. Release authority kiểm **decision_verification và publication linkage**.
11. Publisher phát hành đúng snapshot bằng idempotency key, lưu destination acknowledgments.
12. Audit ghi timeline và mọi lần thay đổi/correction tiếp theo.

**Không có bằng chứng đầy đủ thì không tự phát hành**, kể cả khi dashboard không hiển thị lỗi. Bằng chứng cho biết những gì đã đo; decision cho biết rủi ro nào được chấp nhận; publication cho biết action thực hiện ra sao.

### 10.3. Hợp đồng waiver tối thiểu

~~~text
waiver_id / batch_id / product_id / source_snapshot_id
evaluation_id / rule_id / rule_version / affected_id_set
observed_value / threshold / deviation / business_impact
business_justification / alternative evidence
requested_by / requested_at / approval_roles / signatures
approved_at / valid_from / expires_at / revocation
compensating_control / monitoring_plan / remediation_owner
consumer_notification / data_contract_impact
linked_decision_id / waiver_usage_count / audit_trace
~~~

Không cho ngoại lệ **trống scope**, **không hết hạn**, hoặc tự động áp cho snapshot/rule version mới. Ngoại lệ W1 chỉ được phép dùng khi timeliness của **O104** là vi phạm duy nhất ở EV2 và các rule bắt buộc khác PASS. Một O105 trễ ở lần đánh giá mới không thể dùng W1 để bỏ qua.

### 10.4. Vì sao ngoại lệ không sửa verdict?

| Trường | EV2/D3 | Ý nghĩa |
|---|---|---|
| **quality_result** | EVENT_TIMELINESS FAIL 5/6 | O104 trễ thực tế 360 giây |
| **governance_decision** | RELEASED_WITH_EXCEPTION | Chủ thể được ủy quyền chấp nhận rủi ro |
| **publication_action** | SIMULATED_PUBLISHED S2 | Thao tác mô phỏng theo quyết định |

Nếu dashboard biến timeliness thành PASS khi W1 duyệt, xu hướng vi phạm sẽ biến mất khỏi monitoring. Phải hiển thị **quality FAIL và decision with exception** ở các trường riêng.

### 10.5. Không dùng ngoại lệ chất lượng để bỏ qua checker bị lỗi

Nếu checker crash, không có metric tin cậy → **ERROR**. Nếu không chạy → **NOT_RUN**. Một tổ chức có thể có emergency release policy khi monitoring outage, nhưng đó là **quy trình khác**, cần authorization độc lập, evidence thay thế, hạn rất ngắn, post-mortem và consumer notification; không được cho W1 timeliness bỏ qua accuracy UNKNOWN.

### 10.6. Phân quyền và integrity của audit

- Producer chỉ có quyền tạo correction snapshots, không sửa check-results audit.
- Checker service chỉ append evidence đã xác thực runtime, không tự duyệt waiver.
- Requester và approvers phải độc lập theo SoD.
- Release service chỉ được publish snapshot khớp decision/evaluation có thẩm quyền.
- Auditor được xem dữ liệu theo phạm vi cho phép, không được sửa lịch sử.
- Storage cần **immutable retention/WORM khi phù hợp, access audit, trusted timestamp, digest/signature và key management**.
- Một SQL CHECK constraint không chống được DBA hoặc process có quyền sửa raw và audit; cần kiểm soát đa lớp.

### 10.7. Hash chain và giới hạn

Với event thứ i trong một chuỗi có thứ tự được chốt:

\[
H_i=\operatorname{SHA256}
 \left(H_{i-1}\Vert\operatorname{canonical}(event_i)
 \Vert sequence_i\right)
\]

Hash chain có thể phát hiện sự thay đổi nếu **anchor, timestamp hoặc chữ ký cuối được bảo vệ độc lập**, nhưng một chủ thể có quyền sửa toàn bộ chuỗi và tính lại hashes vẫn có thể giả mạo nếu không có external anchor. Cần thiết kế **concurrent appends, key rotation, canonicalization version, tombstones và retention**.

Hash hợp lệ chứng minh bit-level integrity theo mô hình tin cậy, **không chứng minh một kết quả PASS là đúng nghiệp vụ**.

### 10.8. Correction record có lineage

~~~text
original_snapshot     S1
order_id              O103
original_customer     NULL
correction_snapshot   S2
corrected_customer    C03
recorded_at           2026-11-20T12:15:00Z
supersedes_snapshot   S1
reason                SOURCE_CUSTOMER_COMPLETED
approved_by           source_owner
revalidation_rule     CUSTOMER_COMPLETENESS v1
~~~

Đây là metadata minh họa. Production nên lưu correction event có identity, business effective time và source provenance. Không đổi record cũ rồi tuyên bố S1 đã biết giá trị mới từ đầu.


## 11. Giám sát chất lượng và tính đáng tin của bằng chứng

### 11.1. Hai health signals

| Tình huống | Data quality | Evidence/governance | Cách xử lý |
|---|---|---|---|
| EV1 completeness 5/6 | FAIL | Evidence healthy | Sửa nguồn O103 |
| EV1 accuracy UNKNOWN | Chưa xác minh | Reference L1 chưa FINAL | Chờ L2 |
| EV2 timeliness 5/6 | FAIL | Evidence healthy | BLOCK hoặc xét waiver |
| Result check bị mất | Chưa kết luận | NOT_RUN/inventory gap | Khôi phục checker |
| Result sai snapshot/version | Không đáng tin | STALE_EVIDENCE | Tái kiểm |
| W1 hết hạn | Timeliness vẫn FAIL | Authorization invalid | Dừng release mới |
| Publisher gửi S1 | S1 có lỗi | Publication linkage invalid | Incident/rollback |
| Digest mismatch | Chưa đủ bằng chứng | Integrity incident | Quarantine evidence |

Một checker trả FAIL có thể đang hoạt động tốt. Không có FAIL vì checker **không chạy** phải gây monitoring outage alert, không phải dashboard xanh.

### 11.2. Metric contract với mẫu số rõ ràng

| Metric | Tử số / mẫu số | Fixture |
|---|---|---|
| **EVIDENCE_EXECUTION_COVERAGE** | Required slots có attempt / expected applicable | EV1 4/4, EV2 4/4 |
| **DECISIVE_EVIDENCE_COVERAGE** | PASS+FAIL / expected applicable | EV1 3/4, EV2 4/4 |
| **STRICT_QUALITY_PASS_COVERAGE** | PASS / expected applicable | EV1 1/4, EV2 3/4 |
| **VERIFIED_ONLY_PASS_RATE** | PASS / (PASS+FAIL) | EV1 1/3, EV2 3/4 |
| **POPULATION_ID_COVERAGE** | Observed expected IDs / manifest IDs | S1 6/6, S2 6/6 |
| **EVIDENCE_LINEAGE_VALID_RATE** | Results đúng run/source/ref/rule / results | 8/8 |
| **ORACLE_MATCH_RATE** | Golden per-rule match / golden slots | 8/8 |
| **DECISION_POLICY_CONFORMANCE** | Verified decisions / decisions | 3/3 |
| **WAIVER_SCOPE_CONFORMANCE** | Valid waivers / total waivers | 1/1 |
| **RELEASE_WITH_EXCEPTION_COUNT** | Decisions exception release | 1 (D3) |
| **PUBLICATION_LINKAGE_CONFORMANCE** | Actions đúng source/decision / actions | 1/1 simulated |
| **AUDIT_EVENT_COMPLETENESS** | Logged expected events / expected events | 9/9 fixture |

**Decision policy conformance 100% không đồng nghĩa data quality 100%.** Decision BLOCKED đúng chính sách vẫn governance-conformant.

### 11.3. Những mẫu số làm báo xanh giả

- Chỉ đọc những check results đã có, không sinh expected inventory.
- Chỉ đếm orders đã tới, bỏ expected manifest missing IDs.
- Bỏ UNKNOWN/ERROR khỏi mẫu số strict pass.
- Chỉ tính RELEASED, bỏ BLOCKED/HOLD decisions.
- Giữ active waivers nhưng xóa lịch sử expired/revoked.
- Gộp rule versions có thresholds khác nhau vào cùng một trend.

Mọi metric cần ghi **grain, numerator/denominator, version, as-of, source scope và inclusion/exclusion policy**.

### 11.4. Dashboard ba trục

~~~text
PRODUCT             orders_daily
BATCH               ORDERS-20261120
MANIFEST            M1 / 6 expected IDs
RULESET             dq-orders-v1

EVALUATION          EV1                   EV2
SOURCE              S1                    S2
REFERENCE           L1 NOT_FINAL          L2 FINAL
PASS                1/4                   3/4
FAIL                2/4                   1/4
UNKNOWN             1/4                   0/4
TIMELINESS          FAIL 5/6 O104         FAIL 5/6 O104

DECISION TIMELINE
12:08 D1 BLOCKED (EV1)
12:23 D2 BLOCKED (EV2)
12:25 W1 APPROVED (TIMELINESS O104)
12:28 D3 RELEASED_WITH_EXCEPTION (EV2; supersedes D2)

PUBLICATION
12:29 PUB1 SIMULATED_PUBLISHED S2 via D3
~~~

Khi xem thời điểm 12:24, dashboard phải cho **D2 BLOCKED**, không lấy quyết định hiện hành D3 áp ngược vào lịch sử. Một màn hình cần phân biệt **quality-result, governance-decision và publication-action**.

### 11.5. Alert monitoring

- Missing required check evidence sau cutoff.
- Evidence stale hoặc sai source/reference/rule version.
- UNKNOWN tồn đọng quá reference SLA.
- Evidence artifact mất/digest mismatch.
- Release khi còn required FAIL/UNKNOWN không có waiver đúng scope.
- Waiver sai approver/expiry/revoked hoặc lạm dụng số lần.
- Publication dùng snapshot không được phê duyệt.
- Waiver count tăng bất thường, corrective action quá hạn.
- Strict quality coverage giảm nhưng release decision tăng.
- Nhiều source correction/replay bất thường.

Không chỉ dựa vào FAIL_count; theo dõi **data quality, checker health, decision health và publication health**.

## 12. Runbook xử lý governance incident

### 12.1. Bằng chứng bị thay đổi sau khi được ghi

1. Đóng băng artifact IDs, version, digest, signature và access logs.
2. So evidence với trusted snapshots và recomputed metrics.
3. Điều tra actor, IAM, storage versions, database audit.
4. Đánh dấu evidence **UNTRUSTED**, chặn publication mới.
5. Không UPDATE dữ liệu lịch sử cho khớp; tạo incident/correction event.
6. Chạy evaluation mới nếu nguồn/reference đủ tin cậy.
7. Kiểm decisions và releases phụ thuộc, xử lý revocation nếu cần.
8. Đối soát consumer impact, backfill/correction có version.
9. Lưu RCA: root mechanism, detection gap, prevention, audit verification.

### 12.2. Waiver hết hạn hoặc bị thu hồi

Giữ W1/D3 trong lịch sử tại thời điểm đã được ghi; **không dùng W1 để cho phép release mới sau expiry/revocation**. Nếu dữ liệu đã publish, theo policy có thể thông báo consumer, thu hồi, bù trừ hoặc phát correction version. Ghi revocation event và xét lại risk, không xóa nguồn gốc ngoại lệ.

### 12.3. Publisher dùng sai snapshot

Nếu D3 phê duyệt S2 nhưng publisher gửi S1: trả **PUBLICATION_LINKAGE_INVALID**, dừng retries, xác định consumers/offsets đã nhận, lập remediation, release lại S2 qua idempotent key/atomic swap. **Không sửa D3 để hợp thức hóa S1 sau sự kiện**; không lấy latest snapshot tự động thay source snapshot được duyệt.

### 12.4. Sửa một lỗi không làm mọi rules PASS

S2 sửa O103 nhưng O104 timeliness vẫn FAIL. Phải chạy lại toàn bộ required rules hoặc chứng minh policy evidence reuse an toàn về version/freshness. Nếu business đổi threshold 300→600 giây, tạo **rule version v2 + evaluation mới**, không viết lại EV2/v1.

### 12.5. Retention, quyền riêng tư và pháp lý

Tách metadata audit khỏi raw chứa PII. Sử dụng encryption/key rotation, redacted projections, access-controlled retrieval và lưu audit của thao tác xóa/tombstone khi chính sách yêu cầu. Không khẳng định append-only là cho phép giữ dữ liệu cá nhân vô hạn. Quy định áp dụng tùy tổ chức/loại dữ liệu/quốc gia.

### 12.6. Replay và idempotency

Retry cùng logical evaluation không được sinh hai terminal results trái nhau mà không có attempt/revision lineage. Correction S2 phải tạo EV2, không copy PASS EV2 vào EV1. Publication idempotency key nên gắn **batch+source_snapshot+decision_id**, và vẫn phải đối soát downstream effects; một HTTP retry an toàn không tự chứng minh transaction nghiệp vụ chỉ hạch toán một lần.

### 12.7. RCA của một release sai có hai lớp

Nếu consumer nhận dữ liệu lỗi, xác định:
- **First bad data stage:** source, transport hay transform tạo dữ liệu sai?
- **First failed governance control:** inventory thiếu, checker không chạy, evidence bị sửa, waiver bị lạm dụng hay publisher bỏ qua decision?

Báo cáo cần cả hai nguyên nhân và hành động phòng ngừa, không chỉ nói “đã có waiver”.


## 13. Bài tập thực hành

### Bài 1 — Sáu đối tượng khác nhau

Hãy phân loại source snapshot S1, metric 5/6, evaluation status FAIL, decision D1 BLOCKED, waiver W1 và publication PUB1. Vì sao không lưu tất cả thành một cột status?

### Bài 2 — Completeness của S1

S1 có 6 đơn nhưng O103 customer_id=NULL. Tính numerator, denominator và verdict theo ngưỡng 100%.

### Bài 3 — Timeliness của O104

O104 event 10:03, receive 10:09 UTC. Ngưỡng 300 giây. Tính độ trễ, số giây vượt SLA và verdict trong cả S1/S2.

### Bài 4 — Accuracy khi ledger chưa FINAL

EV1 chạy checker accuracy khi L1 chưa FINAL. Có được gọi PASS hoặc FAIL dựa vào số tiền nhìn giống L2 không? Numerator/denominator nên lưu ra sao?

### Bài 5 — Ma trận hai evaluations

Tính PASS/FAIL/UNKNOWN của EV1 và EV2. Vì sao EV2 có strict PASS cao hơn nhưng vẫn không đủ điều kiện release?

### Bài 6 — Một tỷ lệ mất ngữ cảnh

Dashboard chỉ hiển thị 83,33% mà không giữ numerator/denominator. Những thông tin và rủi ro nào bị mất?

### Bài 7 — Sửa nguồn mà không xóa lịch sử

O103 customer NULL ở S1, sau đó thành C03 ở S2. Có được UPDATE S1 thành C03 để tiết kiệm storage không? Điều gì xảy ra với truy vấn as-of?

### Bài 8 — Sửa timestamp cho đẹp KPI

Một kỹ sư muốn đổi received_at O104 từ 10:09 thành 10:08 để vượt ngưỡng 300 giây. Vì sao không hợp lệ nếu thời gian giao thực đã ghi đúng?

### Bài 9 — D3 có làm EV2 PASS không?

W1 đã được duyệt cho O104. Event timeliness result trong EV2 phải là gì và nên hiển thị quyết định phát hành thế nào?

### Bài 10 — Strict và verified-only

Tính strict quality pass coverage và verified-only pass rate của EV1 và EV2; giải thích tác động của UNKNOWN lên mẫu số.

### Bài 11 — Trạng thái tại 12:24 và 12:30

Ở 12:24 UTC, quyết định mới nhất là gì? Ở 12:30 là gì? Vì sao không được áp D3 ngược về 12:24?

### Bài 12 — Supersedes

D3 supersedes D2 nhưng cùng tham chiếu EV2. Có cần xóa D2 hoặc sửa D2 thành release không?

### Bài 13 — Waiver hết hạn

W1 bị thử sửa expires_at thành 12:26, còn D3 được ghi lúc 12:28. Verifier phải cho kết quả gì?

### Bài 14 — Waiver áp sai ID

W1 được ghi cho O103 nhưng timeliness fail ở O104. D3 có hợp lệ không?

### Bài 15 — Phê duyệt trùng người yêu cầu

Requester và risk approver cùng là operations. Tại sao đây là SoD violation và cần ràng buộc gì?

### Bài 16 — Waiver sai rule

Nếu accuracy cũng FAIL, W1 timeliness có thể bỏ qua accuracy không? Tại sao chỉ kiểm state APPROVED là chưa đủ?

### Bài 17 — Đủ row count, sai ID set

Một snapshot có 6 rows, O105 xuất hiện hai lần và O106 biến mất. Truy vấn nào phát hiện lỗi mà COUNT(*) bỏ qua?

### Bài 18 — Check evidence bị mất

EV1 thiếu result LEDGER_AMOUNT_ACCURACY. Vì sao truy vấn chỉ trên bảng evidence có thể báo tốt giả? Inventory JOIN phải phát hiện gì?

### Bài 19 — PASS 5/6

Một result báo PASS với numerator=5, denominator=6 nhưng threshold=100%. Bản ghi có hợp lệ không?

### Bài 20 — Recompute và biến đổi dữ liệu lịch sử

Sau EV1, ai đó sửa raw S1 O103 thành C03, trong khi frozen evidence vẫn là 5/6. So metric mới và cũ chứng minh điều gì? Đủ chống giả mạo chưa?

### Bài 21 — Governance đúng dù data FAIL

D1, D2 và D3 đều được policy verifier xác nhận. Decision conformance là bao nhiêu và có thể suy data quality 100% không?

### Bài 22 — Publication sai snapshot

D3 duyệt S2 nhưng publisher dùng S1. Kết quả linkage và hành động phải làm là gì?

### Bài 23 — Duyệt release nhưng publisher thất bại

D3 đã được duyệt; publication job lỗi và consumer chưa nhận dữ liệu. Nên lưu decision và publication state thế nào?

### Bài 24 — Hash và PII

Một team gửi raw customer payload kèm SHA-256 trong email alert. Hash có làm dữ liệu trở nên ẩn danh không?

### Bài 25 — Chữ ký không chứng minh business truth

Một result PASS có chữ ký hợp lệ nhưng population thiếu O106. Có được release không? Vì sao?

### Bài 26 — Append-only và SCD Type 2

Phân biệt event ledger, SCD2 và current-state projection. Vì sao SCD2 dùng UPDATE valid_to không đồng nghĩa immutable audit?

### Bài 27 — Đổi SLA

Nếu business tăng timeliness threshold từ 300 lên 600 giây, cần tạo versions/artifacts nào? Có được UPDATE verdict EV2/v1 không?

### Bài 28 — Retention và quyền xóa

Audit decision cần lưu lâu dài nhưng raw chứa PII phải xóa theo chính sách. Đề xuất giải pháp vừa giữ provenance vừa bảo vệ dữ liệu.

### Bài 29 — Emergency release khi checker ERROR

Checker accuracy crash, các rule khác PASS. Có thể dùng W1 timeliness để bỏ qua checker không? Nếu có emergency process, cần những biện pháp bảo vệ nào?

### Bài 30 — Correction so với waiver

S2 sửa O103, W1 chấp nhận rủi ro O104. Hai thay đổi tác động khác nhau lên snapshot, evidence, decision và consumer thế nào?

### Bài 31 — Query hiện tại và as-of

Nêu ý tưởng SQL lấy decision gần nhất của batch tại 12:24 và 12:30, cách lọc tenant/batch, tie-break nếu timestamps bằng nhau.

### Bài 32 — Replay và idempotency

Publisher retry PUB1 ba lần. Làm sao tránh phát hành trùng? Vì sao idempotent API không tự bảo đảm exactly-once business effect?

### Bài 33 — Coverage sáu chiều

Fixture có rules completeness/uniqueness/timeliness/accuracy. Có được tuyên bố validity và cross-source consistency đã được kiểm và đạt không?

### Bài 34 — Waiver bị thu hồi

D3 hợp lệ tại 12:28 và PUB1 đã phát 12:29, W1 bị REVOKED lúc 13:00. Có nên viết lại D3 thành INVALID từ 12:28? Nêu xử lý đúng.

### Bài 35 — Thiết kế một audit bundle

Hãy thiết kế evidence, decision và publication schema cho shipment_events gồm 10.000 events, ba source systems, late events, customer registry, corrections và replay. Nêu keys, versions, signatures, approvers, retention và release gate.

### Bài 36 — Quality tốt nhưng publication sai

Một batch có đủ required checks PASS nhưng publisher dùng sai snapshot. Phân biệt quality health và governance/publication health.

### Bài 37 — Checker tuyên bố PASS khi reference pending

Checker ghi amount accuracy PASS 6/6 dựa vào ledger L1 chưa FINAL. Vì sao không hợp lệ và verifier cần kiểm metadata gì?

### Bài 38 — Hash chain có admin toàn quyền

Một admin có thể sửa mọi audit event và tính lại tất cả hashes. Một hash chain nội bộ liệu có đủ tamper-proof? Cần bổ sung gì?

### Bài 39 — Quyết định phù hợp policy nhưng điểm chất lượng thấp

Decision conformance 100%, strict quality pass 75%. Có mâu thuẫn không? Nên báo hai con số thế nào?

### Bài 40 — Partial release trước D3

Nếu consumer muốn nhận riêng O101,O102,O105,O106 trước D3, có thể gọi đây là full FINAL batch M1 không? Partial-release contract phải ghi gì?


### Đáp án và hướng dẫn

1. **S1=observation snapshot**, **5/6=metric measurement**, **FAIL=evaluation**, **D1=governance decision**, **W1=exception** và **PUB1=publication action**. Chúng có identity/grain/trách nhiệm khác nhau, không nên gộp một status mất lineage.
2. **5/6**, verdict **FAIL CUSTOMER_COMPLETENESS**; affected ID=O103. Phải giữ eligible population 6.
3. Lag **360 giây**, vượt **60 giây**, **FAIL EVENT_TIMELINESS** tại S1 và S2, vì received timestamp lịch sử không đổi.
4. **UNKNOWN_REFERENCE_NOT_FINAL**, numerator/denominator để NULL cho evaluation accuracy EV1. Một số tiền trùng với reference sau này không chứng minh EV1 biết điều đó.
5. **EV1=1 PASS,2 FAIL,1 UNKNOWN; EV2=3 PASS,1 FAIL,0 UNKNOWN**. S2 sửa customer và L2 FINAL nhưng O104 vẫn quá SLA, nên EV2 chưa strict RELEASE.
6. Không biết **n và d gốc**, eligible IDs, độ ảnh hưởng số lượng, exclusions, rule version và liệu tỷ lệ có trên đủ scope hay không. 5/6 rất khác 500/600 về rủi ro.
7. **Không** sửa S1; tạo S2 với correction lineage. Nếu viết lại S1, truy vấn as-of 12:05 sẽ sai, khiến EV1 trở nên khó giải thích.
8. Không sửa event/receive time nếu là quan sát thật. Phải **giữ FAIL**, sửa nguyên nhân pipeline để không tái diễn, hoặc xét waiver giới hạn theo policy/consumer risk.
9. EV2 EVENT_TIMELINESS vẫn **FAIL 5/6**. D3 là **RELEASED_WITH_EXCEPTION**, waiver W1 gắn riêng O104. Dashboard tách quality status và decision.
10. **EV1 strict=1/4=25%, verified-only=1/3≈33,33%**. **EV2 strict=3/4=75%, verified-only=3/4=75%**. EV1 bỏ UNKNOWN làm mẫu số nhỏ hơn nhưng không tăng số PASS có bằng chứng.
11. **12:24 D2 BLOCKED**, **12:30 D3 RELEASED_WITH_EXCEPTION**. D3 chưa được ghi lúc 12:24, nên không áp ngược.
12. **Không xóa/sửa D2**. D3 tạo decision mới với **supersedes D2**, bảo toàn câu trả lời “lúc 12:23 đã quyết định gì” và reason thay đổi.
13. **INVALID_OR_UNAUTHORIZED_DECISION** vì D3 12:28 sau expiry12:26. Sau rollback baseline D3 trở thành **CONSISTENT_EXCEPTION_RELEASE**.
14. **Không**. W1 phải khớp rule, snapshot, evaluation, affected ID và thời điểm; O103 không thể thay O104.
15. Vi phạm **separation of duties**; approver cần khác requester và các approvers cần độc lập theo policy. Cần identity/permission checks và chữ ký có thẩm quyền, không chỉ string.
16. **Không**. Waiver EVENT_TIMELINESS chỉ cho đúng rule/ID/version/scope/time. Policy phải bác mọi FAIL/UNKNOWN ngoài phạm vi ngoại lệ; approved=true đơn lẻ không đủ.
17. **COUNT DISTINCT(order_id)=5** và expected manifest anti-join phát hiện thiếu **O106**; cũng nên kiểm duplicate group O105 và unexpected IDs. COUNT(*)=6 không bảo đảm completeness.
18. Dashboard chỉ đếm evidence còn lại có thể biến thiếu thành không tồn tại. Inventory CROSS JOIN phải vẫn có 4 expected slots, 3 recorded và 1 **NOT_RUN/missing result** (theo deadline); verification không PASS.
19. **Không hợp lệ** với rule numerator=denominator. DB CHECK hoặc evidence validator phải đưa **INVALID_EVIDENCE**, không nhận PASS; phải kiểm rule version/threshold và eligible denominator.
20. Recompute **6/6** khác frozen **5/6** → evidence/source snapshot có dấu hiệu bị sửa hoặc không cùng version. Recompute **chưa đủ chống giả mạo** nếu cả raw và evidence có thể bị sửa; cần digest/signature, trusted timestamps và storage/rights độc lập.
21. **3/3=100% governance conformance**, không suy 100% data quality. EV2 còn một FAIL; decision BLOCKED hoặc decision có waiver đúng policy đều được xem là quyết định phù hợp.
22. **PUBLICATION_LINKAGE_INVALID**. Chặn/revoke action, kiểm consumers, điều tra incident và publish đúng S2 theo D3; không “sửa” D3 để cho phép S1 sau sự kiện.
23. Decision **D3 approved** vẫn đúng; publication action phải là **FAILED/PENDING**, không PUBLISHED. Lưu attempt, retry ID, destination ack và consumer reconciliation.
24. **Không**. Hash không anonymize raw PII; email vẫn chứa dữ liệu. Lưu protected object pointer, pseudonymous IDs, role-based access, encrypted storage, retention và audit.
25. **Không**. Signature chứng minh provenance/integrity của signed payload, không chứng minh scope đủ. Cần expected manifest/ID-set, source FINAL, eligible population và rule coverage.
26. **Append-only** giữ events bất biến, **SCD2** giữ phiên bản theo effective time (có thể UPDATE valid_to), **current projection** hiển thị phiên bản hiện hành. SCD2 không tự đảm bảo audit log vật lý không bị sửa.
27. Tạo **EVENT_TIMELINESS v2**, policy/approval và evaluation mới với snapshot/version xác định. Giữ EV2/v1 FAIL 5/6; không UPDATE lịch sử.
28. Tách audit metadata/digest/pointers khỏi raw; bảo vệ raw bằng encryption/access control/retention và ghi tombstone/redaction audit theo chính sách. Không xem giữ hash là thay cho kiểm soát PII.
29. **Không**. W1 chỉ áp EVENT_TIMELINESS/O104. Emergency release phải có authorization/policy riêng, risk owner, evidence thay thế, hạn ngắn, consumer notice, remediation và postmortem.
30. **S2** thay observation customer, làm completeness từ FAIL thành PASS trong **EV2**. **W1** không sửa observation hay timeliness FAIL; nó bổ sung quyền chấp nhận rủi ro cho **D3**, có thời hạn và notification.
31. JOIN decisions→evaluation→manifest để lọc **batch/tenant**, chọn recorded_at không quá as-of và ORDER BY recorded_at DESC, decision sequence DESC. 12:24→D2; 12:30→D3. Tie-break dùng sequence bất biến, không dựa vào thứ tự bảng.
32. Key idempotency **batch+snapshot+decision**, durable publication ledger, unique constraint, atomic publish và consumer acknowledgments. End-to-end exactly-once business effect còn cần consumer dedupe/transaction logic, không chỉ HTTP retry.
33. **Không**. Cần rule catalog/applicability cho **validity** (domain/syntax/state), **consistency** (cross-source mappings/reference), cùng required coverage của sáu dimensions và evidence FINAL đúng version.
34. **Không viết lại D3 từ 12:28** nếu nó hợp lệ lúc đó. Ghi **REVOKED event tại 13:00**, ngừng reuse authorization, xem xét published consumer impact/correction/revoke và giữ original decision chronology.
35. Cần manifest expected event IDs theo source/tenant/time; source/reference snapshots, rule version và eligible populations; per-rule evidence with affected IDs/numerator/denominator; signed/immutable artifacts, approved exception scope/time/SoD, decision revisions, publication idempotency, retention/redaction và full-coverage gate. Các ledger/cross-source references phải FINAL trước khi kết luận accuracy.
36. **Data quality có thể PASS** trên approved snapshot, nhưng **publication governance FAIL** vì xuất nhầm snapshot. Cần incident/compensation và publish lại đúng source; không chỉnh result PASS thành FAIL nếu phép đo đúng.
37. **Không hợp lệ** vì L1 chưa FINAL. Verifier cần **reference snapshot ID, finalization/watermark/as-of, population coverage, rule version** và nguồn độc lập; outcome đúng là UNKNOWN.
38. **Không đủ tamper-proof** nếu admin có thể tính lại cả chuỗi. Cần independent trusted anchor/timestamp, ký số/HMAC với key separation, immutable storage/replication và access audit.
39. **Không mâu thuẫn**. Governance đo compliance với quyết định và policy, không đo tỷ lệ dữ liệu PASS. Báo hai chỉ số riêng: **decision conformance 100%** và **strict data quality pass 75%**, kèm số ngoại lệ.
40. **Không được gọi FINAL toàn M1**; partial release cần product contract riêng gồm exact included/excluded IDs, coverage, PROVISIONAL label, expected late/correction behavior, consumer acceptance, lineage, manifest và revision/expiry. Phải kiểm từng clean candidate đúng các rules áp dụng.

## 14. Checklist lưu bằng chứng, quyết định và lịch sử

- [ ] Có **business purpose, consumer và risk class** cho data product.
- [ ] Có **expected manifest độc lập**, grain và logical IDs theo source/tenant.
- [ ] Mỗi nguồn có **immutable snapshot ID, schema version, watermark và source FINAL**.
- [ ] Có **reference snapshot/version, FINAL status và as-of** cho accuracy.
- [ ] Có **versioned rule inventory**, applicability, threshold, eligible population.
- [ ] Có **evaluation_id, rule_set_version, validator_build, start/end/as-of**.
- [ ] Mỗi required slot đều có **execution evidence hoặc status NOT_RUN/ERROR/UNKNOWN**.
- [ ] Không mặc định **NULL metric = 0 vi phạm**.
- [ ] Lưu **numerator, denominator, affected IDs, reason và evidence pointer**.
- [ ] Giữ **measurement, evaluation, decision và publication** làm các artifact tách biệt.
- [ ] Không gọi **decision RELEASE_WITH_EXCEPTION** là dữ liệu PASS.
- [ ] Bản ghi PASS khớp metric/threshold, reference FINAL và source/rule version.
- [ ] Kiểm **source ID-set**, không chỉ row COUNT(*).
- [ ] Đo **completeness, validity, accuracy, consistency, uniqueness và timeliness** theo rule coverage được duyệt.
- [ ] Có **versioned source/reference corrections**, không overwrite S1/EV1.
- [ ] Có **decision_id, actor, policy version, reason và supersedes**.
- [ ] Có **waiver_id, exact scope/rule/affected IDs, risk, expiry và remediation owner**.
- [ ] Có **SoD/approval signatures** và quyền người phê duyệt kiểm được.
- [ ] Không áp waiver cho rule/ID/snapshot mới nếu chưa xét lại.
- [ ] Có **decision verifier** chặn release khi check thiếu hoặc evidence stale/invalid.
- [ ] Có **golden oracle độc lập** cho evaluation outcomes và decisions.
- [ ] Có **mutation tests** cho expired waiver, wrong scope, tampered metric, missing evidence, duplicate IDs và wrong publication snapshot.
- [ ] Có **append-only events hoặc equivalent immutable audit**, kèm integrity verification.
- [ ] Có **snapshot/object versioning, digest/canonicalization, signatures/trusted timestamps** khi yêu cầu.
- [ ] Không nhầm **hash integrity** với dữ liệu đúng nghiệp vụ hoặc ẩn danh hóa.
- [ ] Có **bitemporal/as-of queries** trả đúng quyết định tại thời điểm quá khứ.
- [ ] Có **publication action** và kiểm đúng source snapshot/decision, không tự dùng latest.
- [ ] Có **idempotency key/consumer acknowledgement**, không nhân business effects khi replay.
- [ ] Phân quyền **producer, checker, requester, approver, publisher, auditor** hợp lý.
- [ ] Có **retention/legal hold/PII redaction/access log** theo chính sách áp dụng.
- [ ] Dashboard thể hiện **quality status, governance decision, publication state** riêng.
- [ ] Báo **strict PASS, decisive coverage, evidence completeness và policy conformance** với tử số/mẫu số rõ.
- [ ] Có **runbook xử lý tampering, revocation, checker outage, publish nhầm snapshot**.
- [ ] Không đóng incident chỉ vì waiver đã được chấp thuận; vẫn phải có corrective/preventive action.
- [ ] Khi thay rule/threshold, tạo **new rule version/evaluation**, giữ lịch sử.
- [ ] Chỉ phát hành đúng sản phẩm/snapshot và scope đã được quyết định có thẩm quyền phê duyệt.

**Kết luận:** Quản trị DATA_QUALITY không dừng ở việc lưu một cột PASS/FAIL. Cần giữ **nguồn, phép đo, evidence, evaluation, decision, waiver và publication** dưới các identities và versions riêng, có thể truy xuất theo thời điểm. **S1/EV1/D1** tiếp tục tồn tại sau correction **S2/EV2**; **O104 trễ vẫn FAIL** dù quyết định **D3 RELEASED_WITH_EXCEPTION** đã được phê duyệt. Bằng cách kết hợp manifest độc lập, frozen metrics, versioned rules, approval scope/time, append-only audit, privacy controls và SQL/Java assertions, tổ chức có thể giải thích **điều gì đã biết, ai đã quyết định, vì sao được phát hành và lịch sử thay đổi có được bảo toàn hay không**.
