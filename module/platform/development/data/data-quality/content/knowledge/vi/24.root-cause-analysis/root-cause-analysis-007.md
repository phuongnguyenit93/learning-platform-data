# Dựng lại điều kiện gây lỗi bằng dữ liệu và phiên bản đã lưu

Một dashboard quyết toán hiển thị **900.000 VND**, trong khi các giao dịch nguồn của cùng lô chỉ có **700.000 VND**. Trong nhật ký, job báo `SUCCESS`, không có bản ghi sai định dạng và consumer đã nhận bản báo cáo. Hôm sau, chạy lại pipeline trên dữ liệu hiện tại chỉ ra 700.000 VND. Vậy lỗi đã tự hết, hay môi trường chạy lại không còn giống môi trường gây lỗi?

Điều tra nguyên nhân (*root cause analysis – RCA*) đòi hỏi nhiều hơn xem stack trace hoặc chạy lại code mới nhất. Ta phải **dựng lại đúng điều kiện**: *tập dữ liệu nguồn, thứ tự hoặc tập lần giao, phiên bản mã xử lý, quy tắc chất lượng, snapshot tham chiếu, cấu hình, thời gian và trạng thái lưu trữ* tại lần lỗi. Sau đó dùng **phép thử đối chứng** để phân biệt một giả thuyết hợp lý với một nguyên nhân có bằng chứng.

Bài **“Dựng lại điều kiện gây lỗi bằng dữ liệu và phiên bản đã lưu”** thuộc chương **Điều tra nguyên nhân**, mô-đun **DATA_QUALITY**. Mục tiêu của mô-đun là đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** qua profiling, quy tắc/chỉ số, phát hiện bất thường, cách ly bản ghi lỗi, giám sát pipeline và kiểm soát bằng **SQL/Java**, thay vì chỉ kiểm tra định dạng.

> **Nguyên tắc:** *Replay thành công* chưa chứng minh lỗi đã được tái hiện. Một kết luận RCA chỉ đáng tin khi ta xác nhận **bằng chứng đầu vào là cùng một snapshot**, các **phiên bản phụ thuộc được pin**, **triệu chứng tái hiện đúng**, và **một biến đổi có kiểm soát** làm triệu chứng xuất hiện hoặc biến mất. Không sửa dữ liệu hoặc tái chạy tác động bên ngoài trong production để thử giả thuyết.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **symptom**, **trigger**, **contributing factor**, **root cause**, **data impact** và **remediation**.
2. Xây một **incident evidence bundle** có source snapshot, raw payload/manifest, hash, code artifact, rule/schema/reference versions, cấu hình, môi trường, thời gian và lineage.
3. Phân biệt **exact replay**, **re-evaluation**, **counterfactual reproduction** và **restatement** có approval.
4. Khôi phục dữ liệu tham chiếu theo **event time** lẫn **knowledge/snapshot time** (*bitemporal reasoning*) để tránh dùng “reference hiện tại” cho lỗi quá khứ.
5. Xác minh grain và invariant **delivery attempts→raw unique→join cardinality→decision→fact→publication**.
6. Dựng lại một sự cố **fan-out do SCD reference overlap**, tách khỏi nghi ngờ “broker retry nhân bản”.
7. Sử dụng PostgreSQL 15+ để tạo fixture, phát lại phép join, đo khóa/số tiền sai, dò SCD overlap và chạy thử đối chứng 2×2.
8. Viết Java 17 để mô phỏng deterministic replay có kiểm tra payload conflict, effective reference và assertion độc lập.
9. Kiểm chứng **giả thuyết nhân quả** bằng thay một biến, giữ nguyên các biến khác và đánh giá kết quả phủ định giả thuyết.
10. Thiết kế RCA runbook, post-incident regression suite, quyền truy cập dữ liệu nhạy cảm, kế hoạch sửa/replay và báo cáo có thể kiểm toán.

## 2. Một lỗi và bốn câu hỏi khác nhau

| Câu hỏi | Ví dụ với lô giao dịch | Loại bằng chứng |
|---|---|---|
| **Triệu chứng là gì?** | Consumer nhận 900.000 thay vì 700.000 | Publication, ledger reconciliation |
| **Điều gì trực tiếp tạo triệu chứng?** | Hai event M02 bị join thành hai hàng mỗi event | Join cardinality theo event key |
| **Vì sao cơ chế bảo vệ không chặn?** | Version transform không kiểm 1-to-1, sink chỉ có surrogate key | Code artifact, DB schema, rule config |
| **Điều kiện nào kích hoạt?** | Snapshot reference v2 có hai dòng M02 cùng hiệu lực | Immutable reference snapshot, valid-time ranges |

**Triệu chứng** không phải **nguyên nhân**. “Tổng tiền tăng” là triệu chứng. “Hai dòng M02 bị nhân” là cơ chế gây sai. “Reference overlap + join thiếu cardinality gate + sink không enforce uniqueness theo event” là chuỗi điều kiện gây lỗi. “Broker có hai lần giao lại” chỉ là một **giả thuyết cạnh tranh** cần kiểm.

### 2.1. Phân biệt nguyên nhân gốc và điều kiện góp phần

Trong ví dụ, có thể kết luận:

- **Trigger data:** reference snapshot có hai phiên bản M02 chồng lấn hiệu lực.
- **Defect xử lý:** transform thực hiện `JOIN` 1-to-many nhưng ngầm giả định 1-to-1.
- **Control gap:** thiếu quality rule `effective_matches=1`, thiếu unique business key ở output và thiếu reconciled amount gate trước publication.
- **Observed effect:** event E203 và E205 xuất hiện hai lần; số tiền tăng 200.000.
- **Không phải nguyên nhân trong phép thử đã pin:** hai retry delivery có cùng event ID/hash đã được dedup trước reference join.

RCA tốt tránh quy trách nhiệm chung chung như “do dữ liệu bẩn” hoặc “do con người” khi chưa chỉ ra **điểm phát sinh sai lệch và biện pháp chặn có thể kiểm chứng**.

## 3. Case study: lô B42 bị nhân tổng tiền

Giả định pipeline `ORDER_API→raw→deduplicated staging→merchant SCD lookup→settlement fact→Finance`. Lần công bố lỗi có:

```text
incident_id           = RCA-20261210-42
tenant                = T1
source_system         = ORDER_API
batch_id              = B42
source_snapshot_id    = source-B42-v1
source_manifest       = CLOSED, VERIFIED
expected_unique       = 6
expected_vnd_minor    = 700000
delivery_attempts     = 8
code_artifact         = build-unsafe-1
schema_version        = order-event-v1
rule_version          = dq-settlement-v1
reference_snapshot    = merchant-ref-v2
execution_run_id      = run-20261210-1100
event_window_utc      = [2026-12-10 10:00,10:10)
published_vnd_minor   = 900000
published_rows        = 8
```

`expected_vnd_minor` là **oracle nguồn độc lập được xác minh** trong fixture. Trong hệ thống thật cần đối soát manifest đã xác minh, sổ cái hoặc một nguồn có thẩm quyền khác; không tự lấy tổng của output đang điều tra làm “expected”.

### 3.1. Sáu sự kiện nguồn

Mọi amount là **số nguyên VND minor units** trong cùng namespace `(T1,ORDER_API,event_id)`:

| Event ID | Merchant | Event time UTC | Amount VND | Nơi dùng |
|---|---|---|---:|---|
| E201 | M01 | 10:01 | 100.000 | Một merchant reference row |
| E202 | M01 | 10:02 | 200.000 | Một row |
| **E203** | **M02** | **10:03** | **50.000** | Reference v2 có hai rows hiệu lực |
| E204 | M03 | 10:04 | 120.000 | Một row |
| **E205** | **M02** | **10:05** | **150.000** | Reference v2 có hai rows hiệu lực |
| E206 | M01 | 10:06 | 80.000 | Một row |
| **Tổng sáu unique** | | | **700.000** | |

Ngoài sáu deliveries đầu, nguồn gửi lại **E201 và E205** một lần với **cùng event ID và payload fingerprint**, tạo **tám delivery attempts**. Những lần giao lại là **at-least-once delivery**, không phải giao dịch kinh doanh mới.

\[
100000+200000+50000+120000+150000+80000
=700000.
\]

### 3.2. Hai snapshot tham chiếu merchant

| Snapshot | Merchant | Row ID | Effective interval UTC |
|---|---|---|---|
| **merchant-ref-v1** | M01 | R01 | `[2026-01-01,+∞)` |
| merchant-ref-v1 | M02 | R02 | `[2026-01-01,+∞)` |
| merchant-ref-v1 | M03 | R03 | `[2026-01-01,+∞)` |
| **merchant-ref-v2** | M01 | R11 | `[2026-01-01,+∞)` |
| merchant-ref-v2 | **M02** | **R12** | `[2026-01-01,+∞)` |
| merchant-ref-v2 | **M02** | **R13** | `[2026-12-01,+∞)` |
| merchant-ref-v2 | M03 | R14 | `[2026-01-01,+∞)` |

Đối với `event_at` 10/12/2026, **R12 và R13 cùng hiệu lực**, nên `M02` có **hai matches**. Fixture minh họa lỗi SCD overlap; không ám chỉ merchant thật nào có trạng thái này.

### 3.3. Hai phiên bản code có hành vi khác nhau

- `build-unsafe-1`: raw dedup theo ID/hash, sau đó `JOIN` reference theo merchant/event time, **không kiểm số match**, ghi từng joined row vào sink với surrogate PK.
- `build-safe-2`: xác minh **mỗi unique event có đúng một enabled reference match** trước publish; nếu bất kỳ event nào có 0 hoặc ≥2 matches, **BLOCK toàn batch**, ghi affected keys/reasons vào khu vực điều tra và **không tạo publication mới**.

**Không nhầm:** code safe không “sửa” hai dòng reference thành một bằng `LIMIT 1`; nó **phát hiện và dừng** để owner xử lý nguyên nhân tham chiếu.

## 4. Kết quả cần tái hiện và những số kiểm tay

Với `build-unsafe-1 + merchant-ref-v2`:

| Event | Source count | Reference matches | Sink rows | Contributed amount |
|---|---:|---:|---:|---:|
| E201 | 1 | 1 | 1 | 100.000 |
| E202 | 1 | 1 | 1 | 200.000 |
| **E203** | 1 | **2** | **2** | **100.000** |
| E204 | 1 | 1 | 1 | 120.000 |
| **E205** | 1 | **2** | **2** | **300.000** |
| E206 | 1 | 1 | 1 | 80.000 |
| **Tổng** | **6** | | **8** | **900.000** |

\[
\text{extra rows}=8-6=2;
\quad
\text{extra VND}=50000+150000=200000.
\]

Nguồn có tám delivery attempts **và** sink có tám rows nhưng đây chỉ là **hai con số trùng nhau tình cờ**: sink tám rows đến từ **reference join**, không phải retries. Để chứng minh phải thử loại retry mà vẫn giữ reference v2. Khi dùng chỉ **sáu first deliveries**, kết quả sink vẫn **8 rows, 900.000 VND**.

### 4.1. Các invariant đầu tiên

```text
source attempts          = 8
unique event IDs         = 6
duplicate retry attempts = 2
payload conflict IDs     = 0
manifest unique          = 6
source amount            = 700000 VND
reference matches M02    = 2 per event
unsafe joined rows       = 8
unsafe joined amount     = 900000 VND
sink distinct event IDs  = 6
sink duplicated IDs      = {E203,E205}
```

**Không chỉ so COUNT.** Nếu sink có sáu rows nhưng E203 bị thiếu và E999 xuất hiện, counts vẫn bằng; cần so **key set, key multiplicity, amount/currency từng key**, source→decision→fact và publication revision.

## 5. “Dựng lại” gồm những mức bằng chứng nào?

| Mức | Có thể khẳng định | Chưa thể khẳng định |
|---|---|---|
| **L0 – Symptom confirmed** | Có sai lệch 900.000/700.000, timestamp và scope | Nguyên nhân |
| **L1 – Evidence preserved** | Đã lưu raw/reference/code/config/logs bằng chứng có hash | Lỗi tái lập |
| **L2 – Reproduced** | Chạy trên snapshot/versions đã pin tạo đúng sai lệch | Nhân quả duy nhất |
| **L3 – Controlled isolation** | Đổi một biến làm lỗi xuất hiện/biến mất theo dự đoán | Không còn giả thuyết khác |
| **L4 – Causal explanation** | Có cơ chế join fan-out, affected keys và control gap | Đã sửa triệt để trong mọi môi trường |
| **L5 – Fix/regression verified** | Safe code/constraints/gates chặn lỗi, đã kiểm replay | Tất cả lịch sử đã restate đúng |
| **L6 – Impact/remediation closed** | Affected consumers, revisions, corrections, approvals được đối soát | — |

**Một lần replay tạo cùng con số sai** cho thấy có thể tái hiện, nhưng chưa xác nhận **điều kiện cần/đủ**. Ngược lại, replay **không** tạo lỗi khi chỉ dùng reference hiện tại **không phủ định** incident đã xảy ra theo snapshot cũ.

### 5.1. Phân biệt exact replay và counterfactual

- **Exact replay:** giữ nguyên source snapshot, code artifact, rules, reference snapshot, config, clock/progress semantics và sink behavior; mong cùng canonical output.
- **Counterfactual replay:** chủ động thay **một biến**, ví dụ giữ source+code nhưng đổi reference v2→v1, để kiểm giả thuyết.
- **Re-evaluation:** dùng rule/reference mới để xác định kết quả nghiệp vụ theo chính sách mới; không được trình bày như “hành vi lịch sử thực tế”.
- **Recovery replay:** phát lại source sau crash để kiểm độ bền/idempotency; có thể không ghi thêm effects.
- **Restatement:** phát revision mới thay bản đã công bố **chỉ sau authorization và consumer impact review**.

Mỗi run phải có **mode, evidence pointers, immutable input hashes, policy/build versions, output hash, comparison result và approval**. Không gán cùng một `run_id` cho exact replay và policy mới.

## 6. Evidence bundle: phải lưu những gì?

Một manifest tối thiểu (dữ liệu minh họa, không có secret):

```yaml
incident_id: RCA-20261210-42
evidence_bundle_version: rca-bundle-v1
data_owner: settlement-domain
source:
  system: ORDER_API
  tenant: T1
  snapshot_id: source-B42-v1
  window_start_utc: 2026-12-10T10:00:00Z
  window_end_utc: 2026-12-10T10:10:00Z
  manifest_closed: true
  manifest_verified: true
  expected_unique_events: 6
  expected_amount_minor:
    currency: VND
    value: 700000
  raw_object_uri: restricted://evidence/B42/raw
  raw_sha256: RECORDED_FROM_ACTUAL_BYTES
  raw_encoding: UTF-8
  identity_contract: tenant+source+event_id
  delivery_attempts: 8
  source_partition_offsets: recorded-separately
execution:
  code_commit: pinned-commit-sha
  build_artifact_digest: pinned-container-digest
  transform_version: build-unsafe-1
  schema_version: order-event-v1
  validation_rule_version: dq-settlement-v1
  config_bundle_digest: pinned-config-digest
  feature_flags_snapshot_id: flags-incident-v1
  reference_snapshot_id: merchant-ref-v2
  db_schema_migration: migration-42
  db_isolation_policy: recorded
  runtime_jdk: recorded
  time_zone: UTC
  tzdb_version: recorded
  clock_and_watermark_snapshot: recorded
output:
  publication_id: settlement-B42-r1
  published_row_count: 8
  published_amount_minor: 900000
  publication_digest: RECORDED_FROM_ACTUAL_BYTES
  consumer_ack_and_access: recorded-separately
retention:
  storage_class: immutable-restricted
  approval_reference: incident-owner-approval
  evidence_custodian: designated-data-steward
```

**Các placeholder không phải hash hợp lệ.** Trong một ca thực phải lưu **giá trị SHA-256 thực** tính từ đúng bytes đã thu thập và xác minh lại khi phục hồi, kèm thuật toán, phạm vi bytes và nơi lưu bất biến. **Không chứa password/token/PII trong manifest**; dùng restricted references và quyền riêng cho raw data.

### 6.1. Bảng checklist theo nguồn bằng chứng

| Lớp | Bằng chứng phải pin | Vì sao cần |
|---|---|---|
| **Source** | Raw bytes, schema, manifest, expected counts/keys, partitions/offsets | Không nhầm dữ liệu đang có với dữ liệu lúc lỗi |
| **Identity/dedup** | Tenant/source/event ID, attempts, hashes, retry policy | Phân biệt delivery duplicate và output fan-out |
| **Transform** | Commit, build digest, dependency lock, feature flags, SQL view definition | “Cùng branch” không bảo đảm cùng code |
| **Rules** | Rule version/threshold/null/rounding policy | Quy tắc đổi sẽ cho decisions khác |
| **Reference** | Snapshot ID, valid-time rows, ingest/knowledge version | SCD hiệu lực thay đổi theo thời gian |
| **Clock/progress** | Event time, processing time, watermark, time zone, schedule cutoff | Tránh phân loại late/expiry khác |
| **Database** | Schema/constraints/indexes, isolation, transaction boundaries | Join/uniqueness/partial write có thể khác |
| **Publication** | Output row keys/amounts, revisions, outbox and consumer ACK | Phân biệt calculated và thực sự published |
| **Runtime** | DB engine version, JDK, locale, encoding, deterministic seeds | Tránh khác biệt phụ thuộc môi trường |
| **Audit** | Captured-at, actor, change record, hash verification log | Có thể kiểm chứng evidence không bị sửa |

### 6.2. Bằng chứng âm tính cũng quan trọng

Nếu test xác nhận **không có payload conflict**, lưu query/row count và snapshot được kiểm. Nếu không lưu, người đọc hậu kiểm chỉ thấy kết luận “không phải duplicate” mà không thấy **vì sao**. Nếu source manifest không có expected key list, không được bịa ra các event IDs thiếu; ghi giới hạn chứng cứ.

## 7. Bảo toàn chuỗi chứng cứ và quyền truy cập

Dữ liệu phục vụ RCA có thể là giao dịch, địa chỉ, định danh cá nhân hoặc secret. Bắt buộc xác định:

1. Ai là **custodian**, ai được xem raw/PII và thời hạn lưu.
2. Byte stream lấy ở đâu, thời điểm nào, trong transaction/snapshot nào.
3. **Hash thực** và thuật toán cho mỗi artifact, ghi cả hash manifest.
4. Cách bảo đảm **immutable**: object lock/read-only bucket, access logs, versioning.
5. Bản **masked/synthetic** dùng cho điều tra phổ thông, và bằng chứng hash mapping được quản lý riêng.
6. Cơ chế **redaction** không làm sai thứ tự/keys/format cần tái hiện; nếu ảnh hưởng phải nêu.
7. Cách **thu hồi quyền, xóa đúng retention** và không lộ dữ liệu vào chat/log.
8. Khác biệt giữa **bản forensic có quyền hạn chế** và **fixture đã tổng hợp** có thể chia sẻ với nhóm phát triển.

**Không copy nguyên production database ra laptop không bảo vệ** để tái hiện. Không chạy SQL ghi fact/outbox thật trong production khi đang điều tra. Nguyên tắc là **isolated sandbox, least privilege, no external publication**, có kiểm tra destination trước mỗi phép replay.

### 7.1. Hash không thay thế source truth

SHA-256 chứng minh hai byte streams có thể so sánh integrity trong điều kiện sử dụng phù hợp; **không chứng minh source đã cung cấp đủ** hay đã đúng nghiệp vụ. Một JSON `amount=900000` có thể được hash hoàn toàn chính xác nhưng nội dung vẫn sai. Cần manifest/ledger/key counts độc lập.

## 8. Chụp đúng snapshot và version, không chỉ tên file

“Lấy dữ liệu ngày 10/12” còn quá mơ hồ. Một tập dữ liệu có thể bị thay đổi hồi tố, CDC corrections hoặc thêm late arrivals. Cần:

```text
source_snapshot_id      (immutable raw set)
source_manifest_version (expected population)
reference_snapshot_id   (merchant SCD contents)
schema_version          (parser and semantic meaning)
rule_version            (validation decisions)
build_digest            (actual executable)
config/flags_digest     (feature toggles)
runtime/DB version      (execution semantics)
clock/progress capture  (time-dependent decisions)
output_revision         (what consumer saw)
```

### 8.1. Dữ liệu tham chiếu có hai trục thời gian

Một SCD reference có ít nhất:

- **Valid time:** khoảng áp dụng cho một business event, ví dụ `[2026-12-01,+∞)`.
- **Knowledge/transaction time:** thời điểm hệ thống biết hoặc phát hành row mới, ví dụ snapshot `merchant-ref-v2`.

Nếu record R13 có `valid_from=2026-12-01` nhưng **chỉ được bổ sung ngày 10/12 lúc 10:55**, thì khi replay một run ngày 10/12 lúc 10:30 dùng reference v1, R13 **không tồn tại trong knowledge snapshot của run đó**, dù về valid time nó có hiệu lực từ 01/12. Bởi vậy:

\[
\text{effective reference row}
=\text{exists in pinned knowledge snapshot}
\land
valid\_from\le event\_at<valid\_to.
\]

Chỉ filter `event_at` và `valid_from` mà không pin snapshot/version sẽ không dựng lại đúng điều kiện lịch sử.

### 8.2. Khoảng hiệu lực là nửa mở

\[
[valid\_from,valid\_to)
\]

Một event đúng `valid_to` **không match** row đã hết hạn. `NULL valid_to` biểu diễn không có hạn trên. Nếu các khoảng của một merchant chồng nhau, join có thể tạo **n rows cho một event**; không chọn `LIMIT 1` chỉ để phục hồi tổng tiền đúng vì có thể che nguồn lỗi.

## 9. Khôi phục thứ tự và đồng hồ khi lỗi phụ thuộc thời gian

Không phải mọi lỗi đều do SCD. Những tình huống khác có thể cần:

- **Event time** và source timezone/precision.
- **Arrival/processing time**, wall clock, time sync.
- **Watermark** ngay trước first-decision, window/grace policy.
- **Broker offsets/partitions**, batch order, retry attempts.
- **Source CDC version/LSN** nếu current state phụ thuộc thứ tự phiên bản.
- **Scheduler calendar**, holiday/maintenance overrides, business cutoff.
- **Lock contention, transaction isolation, concurrent workers**.
- **Random seed** nếu sampling/ML/anomaly threshold có tính ngẫu nhiên.

Ví dụ, replay một event đã được nhận trong grace bằng **watermark hiện tại** có thể đổi `LATE_WITHIN_GRACE` thành `TOO_LATE`, nhưng đó là **re-evaluation**, không phải exact replay. Replay CDC v11 đến sau v12 phải dùng authoritative source sequence, không dùng wall-clock arrival làm version.

### 9.1. Không thể “pin” một hệ thống đang biến động bằng ghi chú

Nếu dependency bên ngoài chỉ trả trạng thái “latest” mà không có snapshot/version/ETag, **exact replay có thể bất khả thi**. Khi đó báo `NOT_REPRODUCIBLE_MISSING_DEPENDENCY_SNAPSHOT`, cung cấp bằng chứng còn lại và đánh dấu giới hạn kết luận; không tạo dữ liệu giả giống production rồi tự gọi là tái hiện chính xác.

## 10. Xây một test oracle độc lập

Trong B42, oracle có thể được xác minh từ **manifest nguồn** và danh sách unique source events:

```text
expected unique keys:
E201 E202 E203 E204 E205 E206

expected amount by key (VND minor):
E201 100000
E202 200000
E203  50000
E204 120000
E205 150000
E206  80000

expected unique total = 700000
expected source retries = 2 identical deliveries
expected reference cardinality under v1:
  every key=1
expected cardinality under v2:
  E203=2, E205=2, other keys=1
```

**Không lấy output của pipeline đang bị nghi lỗi để tạo expected data**; nếu pipeline tính 900.000 rồi oracle cũng dùng logic join đó, bài test sẽ PASS sai. Nên có source owner/Finance reviewer ký xác nhận số tiền/key oracle và giữ snapshot bất biến.

### 10.1. Một invariant đếm hàng có thể chưa đủ

\[
|\operatorname{unique\_source\_keys}|=6,
\quad
|\operatorname{sink\_rows}|=8.
\]

Lỗi rõ, nhưng cần truy về từng event:

\[
\operatorname{sink\_multiplicity}(E203)=2,
\quad
\operatorname{sink\_multiplicity}(E205)=2.
\]

Và amount differential:

\[
\sum_{k}
\left(\operatorname{sink\_amount}(k)-
\operatorname{source\_amount}(k)\right)
=200000.
\]

Nếu source/sink có nhiều currencies, **không cộng trực tiếp**. Đối soát theo `tenant,source,event_id,currency` và chỉ quy đổi khi có FX contract/version.

## 11. Phục dựng sandbox được cô lập

Quy trình trước khi chạy SQL replay:

1. Tạo **disposable PostgreSQL database/schema** được phép sử dụng; xác minh connection string không trỏ production.
2. Ghi `incident_id,source_snapshot,code_digest,rule/reference versions,DB migration` và operator.
3. Nạp **raw đã kiểm hash**, source manifest và reference snapshots theo pinned version.
4. Khôi phục **schema/index/constraint** của phiên bản incident; một unique constraint thêm sau sự cố có thể làm lỗi biến mất.
5. Đặt **timezone/locale/runtime config** theo evidence; dùng `as_of` cố định thay `NOW()`.
6. Vô hiệu hóa **external side effects**: email, payment, real broker publish, webhook, CDC offset ACK.
7. Chạy exact replay một lần, **capture output trước khi sửa**.
8. So output với incident publication digest/keys/amount; phân loại `EXACT_PARITY / PARTIAL / NOT_REPRODUCED`.
9. Chạy **counterfactuals trong sandbox riêng/cùng immutable input**, không sửa snapshots gốc.
10. Thu thập evidence và revert/destroy sandbox theo retention; không xóa incident archive.

**Sai lầm nguy hiểm:** sửa reference v2 ngay trong bảng đang dùng để tái hiện, sau đó không thể chứng minh tại sao run đầu nhân tiền. Thay vì overwrite, tạo/copy snapshot v1 hoặc v2 với ID bất biến.

## 12. PostgreSQL 15+: tạo bảng fixture cho điều tra

Các đoạn SQL sau minh họa trên **schema/database test cô lập**. Chúng chỉ tạo object `dq_rca_*` ở môi trường test, không xóa hay thay các bảng production. Thứ tự chạy: DDL → seed manifest/raw/reference → source preflight → unsafe replay → assertions → controlled comparison.

### 12.1. Lưu manifest với số kiểm độc lập

```sql
CREATE TABLE dq_rca_manifest (
    source_snapshot_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    expected_unique BIGINT NOT NULL,
    expected_amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    CHECK (expected_unique>=0),
    CHECK (expected_amount_minor>=0),
    CHECK (window_end>window_start)
);
```

### 12.2. Tám delivery attempts (không dedup từ lúc lưu raw)

```sql
CREATE TABLE dq_rca_delivery (
    source_snapshot_id TEXT NOT NULL
      REFERENCES dq_rca_manifest(source_snapshot_id),
    delivery_id TEXT NOT NULL,
    source_offset BIGINT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_snapshot_id,delivery_id),
    UNIQUE (source_snapshot_id,source_offset),
    CHECK (amount_minor>=0),
    CHECK (BTRIM(event_id)<>''),
    CHECK (BTRIM(payload_fingerprint)<>'')
);
```

Trong fixture chỉ có tenant/source duy nhất; production phải dùng identity namespace **`(tenant_id,source_system,event_id)`** hoặc hợp đồng tương đương. `payload_fingerprint='h-E201'` chỉ là **nhãn test**, không phải hash cryptographic của raw bytes; production cần SHA-256/validation trên dữ liệu bất biến thực.

### 12.3. Reference snapshots có valid-time

```sql
CREATE TABLE dq_rca_merchant_ref (
    reference_snapshot_id TEXT NOT NULL,
    reference_row_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    enabled BOOLEAN NOT NULL,
    PRIMARY KEY (
      reference_snapshot_id,reference_row_id
    ),
    CHECK (
      valid_to IS NULL
      OR valid_to>valid_from
    )
);
```

PK đảm bảo `reference_row_id` không trùng trong snapshot nhưng **không cấm hai valid-time intervals overlap** cùng merchant. Đây là lỗ hổng được mô phỏng có chủ ý; trong production nên thêm overlap constraint hoặc release-validation, đồng thời vẫn kiểm join cardinality.

### 12.4. Sink ghi output dạng append để lộ fan-out

```sql
CREATE TABLE dq_rca_observed_sink (
    sink_row_id BIGINT GENERATED ALWAYS
       AS IDENTITY PRIMARY KEY,
    run_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    reference_snapshot_id TEXT NOT NULL,
    transform_version TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    reference_row_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL
);
```

**Surrogate PK cho phép E203/E205 xuất hiện hai lần**, đúng hành vi muốn tái hiện. Bảng sink production có thể khác; nếu production dùng PK theo event ID, lỗi có thể biểu hiện thành **unique violation/transaction failure** thay vì tăng tiền. Vì thế phải **pin DB schema/migration thực tế**, không giả định mọi sink sẽ nhân tiền.

## 13. SQL: seed dữ liệu và phiên bản đã lưu

### 13.1. Manifest B42

```sql
INSERT INTO dq_rca_manifest VALUES (
    'source-B42-v1','RCA-20261210-42',
    'T1','ORDER_API',6,700000,'VND',
    TRUE,TRUE,
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:10:00Z'
);
```

### 13.2. Sáu deliveries đầu và hai retries

```sql
INSERT INTO dq_rca_delivery (
    source_snapshot_id,delivery_id,source_offset,
    tenant_id,event_id,merchant_id,event_at,
    amount_minor,currency_code,payload_fingerprint,
    received_at
) VALUES
('source-B42-v1','D01',101,'T1','E201','M01',
 '2026-12-10T10:01:00Z',100000,'VND','h-E201',
 '2026-12-10T10:01:03Z'),
('source-B42-v1','D02',102,'T1','E202','M01',
 '2026-12-10T10:02:00Z',200000,'VND','h-E202',
 '2026-12-10T10:02:03Z'),
('source-B42-v1','D03',103,'T1','E203','M02',
 '2026-12-10T10:03:00Z', 50000,'VND','h-E203',
 '2026-12-10T10:03:02Z'),
('source-B42-v1','D04',104,'T1','E204','M03',
 '2026-12-10T10:04:00Z',120000,'VND','h-E204',
 '2026-12-10T10:04:02Z'),
('source-B42-v1','D05',105,'T1','E205','M02',
 '2026-12-10T10:05:00Z',150000,'VND','h-E205',
 '2026-12-10T10:05:01Z'),
('source-B42-v1','D06',106,'T1','E206','M01',
 '2026-12-10T10:06:00Z', 80000,'VND','h-E206',
 '2026-12-10T10:06:03Z'),
-- Valid at-least-once retries: same ID/meaning/hash
('source-B42-v1','D07',107,'T1','E201','M01',
 '2026-12-10T10:01:00Z',100000,'VND','h-E201',
 '2026-12-10T10:31:00Z'),
('source-B42-v1','D08',108,'T1','E205','M02',
 '2026-12-10T10:05:00Z',150000,'VND','h-E205',
 '2026-12-10T10:32:00Z');
```

### 13.3. Hai immutable reference snapshots

```sql
INSERT INTO dq_rca_merchant_ref (
    reference_snapshot_id,reference_row_id,
    tenant_id,merchant_id,valid_from,valid_to,enabled
) VALUES
('merchant-ref-v1','R01','T1','M01',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v1','R02','T1','M02',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v1','R03','T1','M03',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v2','R11','T1','M01',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v2','R12','T1','M02',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v2','R13','T1','M02',
 '2026-12-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v2','R14','T1','M03',
 '2026-01-01T00:00:00Z',NULL,TRUE);
```

**Không sửa R12 để có `valid_to=2026-12-01` ngay trong snapshot v2 đang tái hiện.** Đó có thể là **một bản correction candidate** mới được duyệt sau RCA, nhưng sẽ phá khả năng chứng minh incident.

## 14. SQL: source preflight và loại giả thuyết retry

### 14.1. Verify attempts, unique, conflict và total amount

```sql
WITH per_event AS (
  SELECT
    source_snapshot_id,tenant_id,event_id,
    COUNT(*) AS attempts,
    COUNT(DISTINCT payload_fingerprint)
      AS hash_versions,
    COUNT(DISTINCT (
      merchant_id,event_at,amount_minor,currency_code
    )) AS typed_versions,
    MIN(amount_minor) AS amount_minor
  FROM dq_rca_delivery
  WHERE source_snapshot_id='source-B42-v1'
  GROUP BY source_snapshot_id,tenant_id,event_id
),
counts AS (
  SELECT
    COUNT(*)::BIGINT AS unique_events,
    COALESCE(SUM(attempts),0)::BIGINT AS attempts,
    COALESCE(SUM(attempts-1),0)::BIGINT AS retries,
    COUNT(*) FILTER (
      WHERE hash_versions>1 OR typed_versions>1
    )::BIGINT AS conflict_ids,
    COALESCE(SUM(amount_minor),0) AS unique_amount
  FROM per_event
)
SELECT
    m.expected_unique,m.expected_amount_minor,
    c.unique_events,c.attempts,c.retries,
    c.conflict_ids,c.unique_amount,
    CASE
      WHEN m.manifest_closed IS DISTINCT FROM TRUE
        OR m.manifest_verified IS DISTINCT FROM TRUE
        THEN 'UNKNOWN_MANIFEST'
      WHEN c.conflict_ids>0
        THEN 'BLOCK_PAYLOAD_CONFLICT'
      WHEN c.unique_events<>m.expected_unique
        OR c.unique_amount<>m.expected_amount_minor
        THEN 'BLOCK_SOURCE_RECONCILIATION'
      ELSE 'PASS_SOURCE'
    END AS source_gate
FROM dq_rca_manifest m
CROSS JOIN counts c
WHERE m.source_snapshot_id='source-B42-v1';
```

Kỳ vọng:

```text
expected_unique = 6   unique_events = 6
attempts = 8          retries = 2
conflict_ids = 0      unique_amount = 700000
source_gate = PASS_SOURCE
```

**Lưu ý SQL:** `COUNT(DISTINCT (merchant_id,event_at,amount_minor,currency_code))` đếm distinct composite row, được dùng để phát hiện payload typed mâu thuẫn ngay cả khi nhãn hash giả không đổi. Production cần so raw bytes/hash thực, schema/tenant và correction semantics. Nếu ID/hash conflict, **BLOCK trước khi `DISTINCT ON`**; không tự chọn attempt cuối.

### 14.2. Chọn unique events sau preflight

```sql
WITH first_unique AS (
  SELECT DISTINCT ON (
    source_snapshot_id,tenant_id,event_id
  )
    source_snapshot_id,tenant_id,event_id,
    merchant_id,event_at,amount_minor,currency_code,
    payload_fingerprint
  FROM dq_rca_delivery
  WHERE source_snapshot_id='source-B42-v1'
  ORDER BY
    source_snapshot_id,tenant_id,event_id,
    received_at,source_offset,delivery_id
)
SELECT *
FROM first_unique
ORDER BY event_id;
```

Chạy query này **chỉ sau** khi gate không có conflict và cùng pinned DB snapshot; nếu kiểm gate tại transaction khác trong khi có delivery mới, có thể gặp race. Fixture là immutable snapshot nên ổn định; production cần isolation/transaction contract.

## 15. SQL: xác nhận reference overlap trước khi chạy transform

### 15.1. Đếm effective matches theo từng event

```sql
WITH first_unique AS (
    SELECT DISTINCT ON (
      source_snapshot_id,tenant_id,event_id
    )
      source_snapshot_id,tenant_id,event_id,
      merchant_id,event_at
    FROM dq_rca_delivery
    WHERE source_snapshot_id='source-B42-v1'
    ORDER BY source_snapshot_id,tenant_id,event_id,
             received_at,source_offset,delivery_id
)
SELECT
    s.event_id,s.merchant_id,
    r.reference_matches,
    r.enabled_matches,
    CASE
      WHEN r.reference_matches=0
        THEN 'REF_MISSING'
      WHEN r.reference_matches>1
        THEN 'REF_AMBIGUOUS_OVERLAP'
      WHEN r.enabled_matches<>1
        THEN 'REF_DISABLED'
      ELSE 'REF_OK'
    END AS reference_gate
FROM first_unique s
CROSS JOIN LATERAL (
    SELECT
      COUNT(*) AS reference_matches,
      COUNT(*) FILTER (WHERE enabled) AS enabled_matches
    FROM dq_rca_merchant_ref x
    WHERE x.reference_snapshot_id='merchant-ref-v2'
      AND x.tenant_id=s.tenant_id
      AND x.merchant_id=s.merchant_id
      AND s.event_at>=x.valid_from
      AND (
          x.valid_to IS NULL
          OR s.event_at<x.valid_to
      )
) r
ORDER BY s.event_id;
```

Kỳ vọng `E203, E205→reference_matches=2, REF_AMBIGUOUS_OVERLAP`; bốn keys còn lại `=1, REF_OK`. **Đếm match trước khi join output** để không làm mất record missing hoặc nhân record ambiguous.

### 15.2. Tìm các cặp khoảng thời gian chồng lấn

```sql
SELECT
  a.reference_snapshot_id,
  a.tenant_id,a.merchant_id,
  a.reference_row_id AS row_a,
  b.reference_row_id AS row_b,
  a.valid_from AS a_from,a.valid_to AS a_to,
  b.valid_from AS b_from,b.valid_to AS b_to
FROM dq_rca_merchant_ref a
JOIN dq_rca_merchant_ref b
  ON a.reference_snapshot_id=b.reference_snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.merchant_id=b.merchant_id
 AND a.reference_row_id<b.reference_row_id
WHERE a.valid_from<
      COALESCE(b.valid_to,'infinity'::TIMESTAMPTZ)
  AND b.valid_from<
      COALESCE(a.valid_to,'infinity'::TIMESTAMPTZ)
ORDER BY a.reference_snapshot_id,a.merchant_id;
```

Kỳ vọng **một cặp** `merchant-ref-v2, M02, R12/R13`. Không có cặp tương ứng ở `merchant-ref-v1`. Query tìm **overlap toàn snapshot**, không chỉ overlap tại event time; combine với query effective matches để xác định **affected event keys**.

## 16. SQL: chạy lại phiên bản unsafe và quan sát triệu chứng

Đoạn dưới **chỉ thực hiện trong sandbox test**, tương đương code `build-unsafe-1`: đã dedup raw nhưng join reference không kiểm cardinality và append vào sink có surrogate PK.

```sql
BEGIN;

WITH first_unique AS (
    SELECT DISTINCT ON (
      source_snapshot_id,tenant_id,event_id
    )
      source_snapshot_id,tenant_id,event_id,
      merchant_id,event_at,amount_minor,currency_code
    FROM dq_rca_delivery
    WHERE source_snapshot_id='source-B42-v1'
    ORDER BY source_snapshot_id,tenant_id,event_id,
             received_at,source_offset,delivery_id
)
INSERT INTO dq_rca_observed_sink (
    run_id,source_snapshot_id,reference_snapshot_id,
    transform_version,tenant_id,event_id,
    reference_row_id,amount_minor,currency_code
)
SELECT
    'repro-unsafe-v2','source-B42-v1',
    'merchant-ref-v2','build-unsafe-1',
    s.tenant_id,s.event_id,r.reference_row_id,
    s.amount_minor,s.currency_code
FROM first_unique s
JOIN dq_rca_merchant_ref r
  ON r.reference_snapshot_id='merchant-ref-v2'
 AND r.tenant_id=s.tenant_id
 AND r.merchant_id=s.merchant_id
 AND r.enabled=TRUE
 AND s.event_at>=r.valid_from
 AND (
     r.valid_to IS NULL
     OR s.event_at<r.valid_to
 );

COMMIT;
```

**Không chạy lại cùng `run_id` hai lần và tưởng số mới là triệu chứng ban đầu**: append sẽ tạo thêm rows từ chính replay. Một phép exact replay cần **fresh sandbox/sink namespace** hoặc idempotency semantics đã được pin. Trong demo, giữ một lần insert cho `repro-unsafe-v2`.

### 16.1. Xác nhận triệu chứng bằng SQL

```sql
SELECT
    COUNT(*) AS sink_rows,
    COUNT(DISTINCT event_id) AS sink_unique_events,
    SUM(amount_minor) AS published_minor
FROM dq_rca_observed_sink
WHERE run_id='repro-unsafe-v2'
  AND currency_code='VND';
```

Kỳ vọng `8 rows, 6 unique events, 900000 VND`. Đây là **symptom parity**. Với production, còn cần so **canonical output key+amount multiset hash**, publication ID/revision, schema, flags, partition, transaction effects; count/sum đúng chỉ là điều kiện cần.

### 16.2. Đo số lần mỗi event bị nhân

```sql
SELECT
    event_id,
    COUNT(*) AS sink_multiplicity,
    ARRAY_AGG(reference_row_id
              ORDER BY reference_row_id) AS matched_refs,
    SUM(amount_minor) AS contributed_vnd_minor
FROM dq_rca_observed_sink
WHERE run_id='repro-unsafe-v2'
GROUP BY event_id
HAVING COUNT(*)<>1
ORDER BY event_id;
```

Kỳ vọng:

```text
E203 | 2 | {R12,R13} | 100000
E205 | 2 | {R12,R13} | 300000
```

Một retry của E201 **không** có `sink_multiplicity=2`; nếu sink nhân từ retry thay vì reference, cặp duplicated IDs thường khác. Đừng chỉ nhìn tổng 8 và suy nguyên nhân.

## 17. SQL: đối soát theo khóa và số tiền, không chỉ tổng

Dùng **unique source oracle** so với produced sink, để nêu chính xác affected keys:

```sql
WITH oracle AS (
    SELECT DISTINCT ON (
      source_snapshot_id,tenant_id,event_id
    )
      tenant_id,event_id,
      amount_minor,currency_code
    FROM dq_rca_delivery
    WHERE source_snapshot_id='source-B42-v1'
    ORDER BY source_snapshot_id,tenant_id,event_id,
             received_at,source_offset,delivery_id
),
sink AS (
    SELECT
      tenant_id,event_id,currency_code,
      COUNT(*) AS sink_rows,
      SUM(amount_minor) AS sink_total_minor
    FROM dq_rca_observed_sink
    WHERE run_id='repro-unsafe-v2'
    GROUP BY tenant_id,event_id,currency_code
),
diff AS (
    SELECT
      COALESCE(o.event_id,s.event_id) AS event_id,
      COALESCE(o.tenant_id,s.tenant_id) AS tenant_id,
      o.amount_minor AS expected_minor,
      s.sink_total_minor,
      s.sink_rows,
      CASE
        WHEN o.event_id IS NULL
          THEN 'EXTRA_SINK_KEY'
        WHEN s.event_id IS NULL
          THEN 'MISSING_SINK_KEY'
        WHEN s.sink_rows<>1
          THEN 'DUPLICATE_SINK_CONTRIBUTION'
        WHEN o.amount_minor IS DISTINCT FROM
             s.sink_total_minor
          THEN 'AMOUNT_MISMATCH'
        ELSE 'MATCH'
      END AS diff_reason
    FROM oracle o FULL OUTER JOIN sink s
      ON s.tenant_id=o.tenant_id
     AND s.event_id=o.event_id
     AND s.currency_code=o.currency_code
)
SELECT *
FROM diff
ORDER BY event_id;
```

Kỳ vọng: **E203 và E205 bị `DUPLICATE_SINK_CONTRIBUTION`**, bốn keys khác `MATCH`. Nếu output có currency mới, join điều kiện `currency_code` có thể làm lộ **extra + missing** thay vì cùng key một row mismatch; đó là biểu hiện đúng cần điều tra. Với production nên định nghĩa **business key bao gồm currency hay không** theo contract và tách currency mismatch reason rõ.

### 17.1. Đối soát amount delta theo key

```sql
WITH base AS (
  SELECT DISTINCT ON (event_id)
      event_id,amount_minor
  FROM dq_rca_delivery
  WHERE source_snapshot_id='source-B42-v1'
  ORDER BY event_id,received_at,source_offset
),
sink AS (
  SELECT event_id,SUM(amount_minor) AS total_minor
  FROM dq_rca_observed_sink
  WHERE run_id='repro-unsafe-v2'
  GROUP BY event_id
)
SELECT
    b.event_id,b.amount_minor AS source_minor,
    s.total_minor AS sink_minor,
    s.total_minor-b.amount_minor AS extra_minor
FROM base b
JOIN sink s USING(event_id)
WHERE s.total_minor<>b.amount_minor
ORDER BY b.event_id;
```

Kỳ vọng `E203 extra 50000` và `E205 extra 150000`, tổng **200000**. Truy vấn dùng `JOIN` để minh họa số tiền trên matched keys đã biết; kiểm **missing/extra keys** bằng `FULL OUTER JOIN` phía trên trước, nếu không `JOIN` có thể che missing records.

## 18. Đối chứng 2×2 để kiểm giả thuyết nhân quả

Giữ source snapshot `source-B42-v1`, schema/rule/clock giống nhau, chỉ đổi **code build** và **reference snapshot**.

| Transform | merchant-ref-v1, mỗi merchant 1 match | merchant-ref-v2, M02 overlap |
|---|---|---|
| **build-unsafe-1** | 6 rows, 700.000 VND | **8 rows, 900.000 VND** |
| **build-safe-2** | 6 rows, 700.000 VND | **BLOCK_REF_AMBIGUOUS**, không publish |

Đây là hai yếu tố tương tác:

1. **Reference overlap** là điều kiện dữ liệu gây fan-out.
2. **Thiếu cardinality gate** ở unsafe transform cho phép fan-out đi tới sink và consumer.

Chỉ sửa reference mà không chặn overlap trong code sẽ khiến cùng lớp lỗi tái phát khi một snapshot mới bị sai. Chỉ sửa code mà không sửa reference sẽ chặn xuất bản nhưng còn data quality incident cần owner xử lý.

### 18.1. SQL một lần chạy để so reference versions

```sql
WITH refs(snapshot_id) AS (
    VALUES ('merchant-ref-v1'::TEXT),
           ('merchant-ref-v2'::TEXT)
),
source_unique AS (
    SELECT DISTINCT ON (
      source_snapshot_id,tenant_id,event_id
    )
      tenant_id,event_id,merchant_id,event_at,
      amount_minor
    FROM dq_rca_delivery
    WHERE source_snapshot_id='source-B42-v1'
    ORDER BY source_snapshot_id,tenant_id,event_id,
             received_at,source_offset,delivery_id
),
per_event AS (
    SELECT
      v.snapshot_id,
      s.event_id,s.amount_minor,
      COUNT(r.reference_row_id) AS effective_matches
    FROM refs v CROSS JOIN source_unique s
    LEFT JOIN dq_rca_merchant_ref r
      ON r.reference_snapshot_id=v.snapshot_id
     AND r.tenant_id=s.tenant_id
     AND r.merchant_id=s.merchant_id
     AND r.enabled
     AND s.event_at>=r.valid_from
     AND (r.valid_to IS NULL OR s.event_at<r.valid_to)
    GROUP BY v.snapshot_id,s.event_id,s.amount_minor
)
SELECT
    snapshot_id,
    COUNT(*) AS unique_source_events,
    SUM(effective_matches) AS unsafe_joined_rows,
    SUM(effective_matches*amount_minor)
       AS unsafe_amount_minor,
    COUNT(*) FILTER (
      WHERE effective_matches<>1
    ) AS unsafe_reference_events,
    CASE
      WHEN COUNT(*) FILTER (
        WHERE effective_matches<>1
      )>0 THEN 'SAFE_BUILD_BLOCKS'
      ELSE 'SAFE_BUILD_CAN_PUBLISH'
    END AS safe_gate
FROM per_event
GROUP BY snapshot_id
ORDER BY snapshot_id;
```

Expected:

```text
merchant-ref-v1 | 6 | 6 | 700000 | 0 | SAFE_BUILD_CAN_PUBLISH
merchant-ref-v2 | 6 | 8 | 900000 | 2 | SAFE_BUILD_BLOCKS
```

**Giới hạn:** truy vấn tái hiện **logic** và so versions, không thay thế việc chạy **bản build artifact thật** để xác minh parser/feature flags/runtime side effects. Trong báo cáo RCA ghi rõ đâu là **controlled SQL model**, đâu là **exact binary replay**.

### 18.2. Phép thử bác bỏ “retry là nguyên nhân”

Chạy cùng `build-unsafe-1 + merchant-ref-v2` nhưng chỉ dùng D01–D06 (sáu first deliveries). Kết quả vẫn **8 joined rows, 900.000 VND**. Với `merchant-ref-v1` dù giữ **cả tám deliveries và dedup** thì chỉ **6 rows, 700.000 VND**.

Hai quan sát đó cho thấy retries **không cần thiết** để tạo fan-out trong điều kiện đã pin. Nếu bỏ source dedup, retries có thể gây **một lỗi thứ hai**, nhưng không phải cơ chế đã tái hiện trong incident build unsafe ở ví dụ. Tránh khẳng định “retry không bao giờ gây trùng dữ liệu” từ một case.

## 19. Safe replay phải chặn trước khi tạo tác động

Một sửa lỗi hợp lý:

```text
BEGIN
  verify source manifest and payload identity
  deduplicate deliveries by authoritative event key
  for every unique event:
     count effective reference matches in pinned snapshot
     if count != 1 or row not enabled:
         collect affected event/reason
  if any blocking reason:
     persist rejected run and evidence, NO publication
  else:
     insert exact one fact per unique event
     compare keys/currency/amount to oracle
     append publication outbox with stable revision/idempotency key
COMMIT
ACK source only after durable transaction
```

Ở `merchant-ref-v2`, safe build phải chặn **E203/E205**. Nếu policy lựa chọn **quarantine per event** thay vì block toàn lô, expected output phải nói rõ accepted subset và consumer limitations, không tự công bố settlement hoàn tất với 4/6 events.

### 19.1. Ngăn overlap từ reference release

Ngoài gate tại pipeline, có thể thêm một constraint cho reference store. PostgreSQL có range types/exclusion constraints nhưng cú pháp phụ thuộc thiết kế loại ID, snapshot, tenant và thời gian; cần kiểm transaction/migration cho production. Ngay cả khi có constraint, **pipeline vẫn nên kiểm 0/1/n effective matches** để phát hiện lỗi từ external reference API hoặc snapshot cũ không được bảo đảm.

### 19.2. Bảo vệ sink business grain

Surrogate PK của fact chỉ đảm bảo mỗi physical row có ID khác nhau, **không** đảm bảo `(tenant,source,event_id,publication_revision)` duy nhất. Cần xác định event grain và enforce uniqueness/idempotent writes, đồng thời so:

\[
keys(accepted)=keys(published)
\]

và

\[
amount_{accepted}(k)=amount_{published}(k).
\]

Nếu business cho phép một event sửa nhiều lần, dùng **revision/generation** riêng, không xóa provenance.

## 20. Java 17: mô phỏng replay và phép thử đối chứng

Đoạn Java tự chạy với **JDK 17**, không cần thư viện ngoài. Đây là **reference model deterministic** để tạo các assertions độc lập; nó không thay thế việc phục hồi binary artifact, PostgreSQL transaction và publisher của môi trường thật.

Mô hình cố ý tách **delivery attempts**, **unique event identity**, **reference valid-time rows**, **unsafe fan-out** và **safe gate**. Số tiền dùng `BigDecimal`; không dùng `double` để đối soát tài chính.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public final class ReproduceSavedVersions {
    record Event(
        String tenant, String id, String merchant,
        Instant eventAt, String currency,
        BigDecimal amountMinor, String payloadHash
    ) {}

    record Delivery(String attemptId, Event event) {}

    record ReferenceRow(
        String snapshotId, String rowId,
        String tenant, String merchant,
        Instant validFrom, Instant validTo,
        boolean enabled
    ) {
        boolean matches(String snapshot, Event e) {
            return snapshotId.equals(snapshot)
                && tenant.equals(e.tenant())
                && merchant.equals(e.merchant())
                && !e.eventAt().isBefore(validFrom)
                && (validTo == null
                    || e.eventAt().isBefore(validTo));
        }
    }

    enum Build { UNSAFE_JOIN_APPEND, SAFE_CARDINALITY_GATE }

    record PublishedRow(
        String eventId, String refRowId,
        String currency, BigDecimal amount
    ) {}

    record Result(
        String status, long attempts,
        int uniqueEvents, List<PublishedRow> rows,
        List<String> reasons
    ) {
        int rowCount() { return rows.size(); }

        BigDecimal total(String currency) {
            BigDecimal amount=BigDecimal.ZERO;
            for (PublishedRow r : rows) {
                if (r.currency().equals(currency))
                    amount=amount.add(r.amount());
            }
            return amount;
        }
    }

    static Event e(
        String id, String merchant, String time,
        String amount, String hash
    ) {
        return new Event(
            "T1",id,merchant,Instant.parse(time),
            "VND",new BigDecimal(amount),hash
        );
    }

    static ReferenceRow ref(
        String snapshot,String row,String merchant,
        String start
    ) {
        return new ReferenceRow(
            snapshot,row,"T1",merchant,
            Instant.parse(start),null,true
        );
    }

    static Map<String,Event> unique(
        List<Delivery> deliveries
    ) {
        Map<String,Event> byId=new LinkedHashMap<>();
        for (Delivery d : deliveries) {
            Event incoming=d.event();
            String key=incoming.tenant()+"|"+incoming.id();
            Event existing=byId.get(key);
            if (existing==null) {
                byId.put(key,incoming);
            } else if (
                !existing.payloadHash().equals(
                    incoming.payloadHash()
                )
                || !existing.merchant().equals(
                    incoming.merchant()
                )
                || !existing.eventAt().equals(
                    incoming.eventAt()
                )
                || !existing.amountMinor().equals(
                    incoming.amountMinor()
                )
                || !existing.currency().equals(
                    incoming.currency()
                )
            ) {
                throw new IllegalStateException(
                    "BLOCK_PAYLOAD_CONFLICT: "+key
                );
            }
        }
        return byId;
    }

    static Result run(
        List<Delivery> deliveries,
        List<ReferenceRow> references,
        String snapshot,Build build
    ) {
        Map<String,Event> first=unique(deliveries);
        List<String> reasons=new ArrayList<>();
        List<PublishedRow> candidate=new ArrayList<>();

        List<Event> sorted=first.values().stream()
            .sorted(Comparator.comparing(Event::id))
            .toList();

        for (Event event : sorted) {
            List<ReferenceRow> matching=references.stream()
                .filter(r -> r.matches(snapshot,event))
                .toList();
            if (build==Build.SAFE_CARDINALITY_GATE) {
                if (matching.size()!=1
                    || !matching.get(0).enabled()) {
                    reasons.add(
                        event.id()+": REF_EFFECTIVE_MATCHES="
                        + matching.size()
                    );
                    continue;
                }
            }

            for (ReferenceRow r : matching) {
                if (!r.enabled()) {
                    reasons.add(event.id()+": REF_DISABLED");
                    continue;
                }
                candidate.add(new PublishedRow(
                    event.id(),r.rowId(),
                    event.currency(),event.amountMinor()
                ));
            }
        }

        // SAFE build checks all keys before any external publish.
        if (build==Build.SAFE_CARDINALITY_GATE
                && !reasons.isEmpty()) {
            return new Result(
                "BLOCK_NO_PUBLICATION",
                deliveries.size(),first.size(),
                List.of(),List.copyOf(reasons)
            );
        }

        // UNSAFE build: blindly append each effective join row.
        return new Result(
            "PUBLISHED",
            deliveries.size(),first.size(),
            List.copyOf(candidate),List.copyOf(reasons)
        );
    }

    static void must(boolean condition,String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void check(
        Result r,String expectedStatus,
        int expectedRows,String expectedAmount
    ) {
        must(r.status().equals(expectedStatus),
            "status: "+r.status());
        must(r.rowCount()==expectedRows,
            "rows: "+r.rowCount());
        must(r.total("VND").compareTo(
            new BigDecimal(expectedAmount))==0,
            "amount: "+r.total("VND"));
    }

    static Map<String,Integer> multiplicity(Result r) {
        Map<String,Integer> n=new TreeMap<>();
        for (PublishedRow row : r.rows())
            n.merge(row.eventId(),1,Integer::sum);
        return n;
    }

    public static void main(String[] args) {
        Event a=e("E201","M01",
            "2026-12-10T10:01:00Z","100000","h-E201");
        Event b=e("E202","M01",
            "2026-12-10T10:02:00Z","200000","h-E202");
        Event c=e("E203","M02",
            "2026-12-10T10:03:00Z","50000","h-E203");
        Event d=e("E204","M03",
            "2026-12-10T10:04:00Z","120000","h-E204");
        Event f=e("E205","M02",
            "2026-12-10T10:05:00Z","150000","h-E205");
        Event g=e("E206","M01",
            "2026-12-10T10:06:00Z","80000","h-E206");

        List<Delivery> firstSix=List.of(
            new Delivery("D01",a),
            new Delivery("D02",b),
            new Delivery("D03",c),
            new Delivery("D04",d),
            new Delivery("D05",f),
            new Delivery("D06",g)
        );
        List<Delivery> attempts=new ArrayList<>(firstSix);
        attempts.add(new Delivery("D07",a));
        attempts.add(new Delivery("D08",f));

        List<ReferenceRow> refs=List.of(
            ref("merchant-ref-v1","R01","M01",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v1","R02","M02",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v1","R03","M03",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v2","R11","M01",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v2","R12","M02",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v2","R13","M02",
                "2026-12-01T00:00:00Z"),
            ref("merchant-ref-v2","R14","M03",
                "2026-01-01T00:00:00Z")
        );

        Result unsafeV1=run(
            attempts,refs,"merchant-ref-v1",
            Build.UNSAFE_JOIN_APPEND
        );
        Result unsafeV2=run(
            attempts,refs,"merchant-ref-v2",
            Build.UNSAFE_JOIN_APPEND
        );
        Result safeV1=run(
            attempts,refs,"merchant-ref-v1",
            Build.SAFE_CARDINALITY_GATE
        );
        Result safeV2=run(
            attempts,refs,"merchant-ref-v2",
            Build.SAFE_CARDINALITY_GATE
        );

        check(unsafeV1,"PUBLISHED",6,"700000");
        check(unsafeV2,"PUBLISHED",8,"900000");
        check(safeV1,"PUBLISHED",6,"700000");
        check(safeV2,"BLOCK_NO_PUBLICATION",0,"0");

        must(unsafeV2.attempts()==8
             && unsafeV2.uniqueEvents()==6,
             "8 attempts/6 unique");
        must(multiplicity(unsafeV2).get("E203")==2,
             "E203 fan-out");
        must(multiplicity(unsafeV2).get("E205")==2,
             "E205 fan-out");
        must(safeV2.reasons().size()==2,
             "Two reference mismatches");

        // Counterfactual: remove retries only, keep unsafe+ref-v2.
        Result withoutRetries=run(
            firstSix,refs,"merchant-ref-v2",
            Build.UNSAFE_JOIN_APPEND
        );
        check(withoutRetries,"PUBLISHED",8,"900000");

        // Replaying same inputs in memory yields same projection.
        Result exactReplay=run(
            attempts,refs,"merchant-ref-v2",
            Build.UNSAFE_JOIN_APPEND
        );
        must(
            Objects.equals(
                unsafeV2.rows(),exactReplay.rows()
            ),
            "Deterministic canonical output"
        );

        System.out.println(
          "PASS: v1/unsafe=6/700000, v2/unsafe=8/900000"
        );
        System.out.println(
          "PASS: v1/safe=6/700000, v2/safe=BLOCK"
        );
        System.out.println(
          "PASS: removing retries retains v2 fan-out"
        );
    }
}
```

### 20.1. Code Java chứng minh điều gì?

- Đầu vào có **8 deliveries nhưng 6 business events unique**, source dedup giữ đúng amounts.
- Reference v1 và v2 tạo khác biệt **chỉ khi phiên bản code unsafe**.
- `build-unsafe-1 + ref-v2` tạo **8 rows, 900.000**; `build-safe-2 + ref-v2` **BLOCK, không publish**.
- Bỏ retries mà vẫn dùng ref v2 giữ nguyên lỗi; **loại một giả thuyết cạnh tranh trong fixture**.
- Chạy lại cùng snapshot trả cùng `List<PublishedRow>`, kiểm **canonical deterministic parity**.

**Chưa đủ để kết luận production hoàn toàn tương đương:** lớp Java giả định thứ tự cố định và reference data trong memory, không kiểm JDBC driver/SQL plan, DB migration, concurrency, broker ACK, outbox, runtime flags hoặc thứ tự ngẫu nhiên. Exact binary replay phải dùng artifact thật và infrastructure sandbox với hash evidence.

### 20.2. Giới hạn về số học và bảo mật

`BigDecimal` dành cho tiền, không dùng `double`. So tiền theo **currency và minor unit scale**; nếu khác currency phải có FX/rate version. Không dùng nhãn `h-E201` như SHA-256 thật. Production phải xử lý overflow, NULL, source corrections, timezone precision và duplicate ID across tenants.

## 21. Chạy lại nhiều lần: kiểm deterministic parity đúng cách

Một kết quả tái hiện không nên so nguyên JSON có `processed_at,run_id,worker_id`, vì các trường này biến đổi tự nhiên. Chọn **canonical projection**:

```text
sort by tenant,event_id,reference_row_id,currency,amount
include business key multiplicity
include decision/status/reason/source+rule+reference versions
exclude nondeterministic log/trace/processing timestamps
hash serialized canonical output with documented encoding
```

Kết quả so:

- **EXACT_PARITY:** cùng unique key multiset, multiplicities, amounts, reference associations, status và business projection hash.
- **SYMPTOM_PARITY:** cùng lỗi tổng/key pattern, nhưng metadata hoặc detail khác; chưa gọi exact.
- **NOT_REPRODUCED:** triệu chứng không xuất hiện dù evidence đủ.
- **NOT_COMPARABLE:** source/schema/reference/code/time version không khớp.
- **UNKNOWN_EVIDENCE:** thiếu dependency snapshots/clock config/raw; không dán nhãn “lỗi không tồn tại”.
- **INFRA_ERROR:** sandbox/DB không hoạt động, chưa đo được.

### 21.1. Thứ tự SQL và tác động của concurrency

Không dựa vào thứ tự rows không có `ORDER BY` khi tạo canonical hash. Nếu pipeline dùng `ROW_NUMBER() OVER()` không xác định sort, nguồn lỗi có thể là nondeterminism. Trong trường hợp race:

- pin concurrency level, isolation, transaction sequence, partition distribution;
- dùng barriers/injection để tạo đúng interleaving;
- chạy **nhiều repetitions** và báo probability/seeds/evidence;
- **không tuyên bố đã tái hiện đầy đủ** từ một unit test single-thread.

Một lỗi chỉ xảy ra khi hai workers cùng commit có thể không tái hiện trên laptop một worker. Khi đó tối thiểu giữ transaction traces/lock logs và xây concurrency-specific integration test.

## 22. Phân biệt không tái hiện được vì thiếu dữ liệu hay vì đã sửa lỗi

| Replay result | Khả năng nguyên nhân | Hành động |
|---|---|---|
| Code mới + reference mới = 700k | Đã thay ít nhất 2 biến | Chưa kết luận lỗi ban đầu |
| Code unsafe + ref-v1 = 700k | Không có overlap trong ref v1 | Test đối chứng phù hợp |
| Code unsafe + ref-v2 = 900k | Đã tái hiện fan-out | Thu key-level evidence |
| Code safe + ref-v2 = BLOCK | Gate sửa lỗi có tác dụng | Verify no partial publication |
| Binary cũ nhưng thiếu config flags | Không đủ evidence | `UNKNOWN_CONFIG_VERSION` |
| Source snapshot khác có late/corrected events | Không so được cùng population | Pin raw source & manifest |
| Metadata đúng, output vẫn khác | Isolation/ordering/runtime/clock? | So từng stage và dependencies |
| Không thể đọc raw vì retention đã hết | Evidence gap thực tế | Ghi limitation, không dựng giả |
| Sandbox crash | Test chưa hoàn thành | `INFRA_ERROR` |
| Output sum đúng nhưng key counts sai | Sai lệch triệt tiêu tổng | So multiset/key/value |

### 22.1. Khoanh vùng bằng đối soát từng checkpoint

Một chiến lược **binary search theo pipeline**:

```text
Source raw
  8 attempts, 6 unique, 700k
      ↓
Dedup stage
  6 rows, 6 keys, 700k         → PASS
      ↓
SCD join output
  8 rows, 6 keys, 900k         → FIRST DIVERGENCE
      ↓
Fact append
  8 rows, 6 keys, 900k
      ↓
Published settlement
  8 rows, 6 keys, 900k
```

**First divergence** xác định nơi số tiền đầu tiên bị nhân, không cần bắt đầu từ consumer dashboard. Nếu raw đã là 900k, phải điều tra nguồn/manifest trước; không vội đổ cho reference join.

## 23. Ma trận giả thuyết và phép thử có thể bác bỏ

| Giả thuyết | Bằng chứng ủng hộ | Test bác bỏ/đối chứng | Kết quả fixture |
|---|---|---|---|
| H1: broker retries bị tính hai lần | 8 deliveries, 8 sink rows | Loại retries nhưng giữ ref-v2 | **Vẫn 8/900k → H1 không giải thích symptom** |
| H2: nguồn có event ID trùng hash khác | Có 2 lần giao lại | Đếm distinct hashes/typed payload theo ID | 0 conflict |
| H3: reference SCD fan-out | E203/E205 M02, ref v2 overlap | Join ref-v1 vs ref-v2 | Lỗi chỉ xuất hiện ở v2 với unsafe |
| H4: code thiếu cardinality gate | Unsafe join append | Dùng safe build, giữ ref-v2 | BLOCK trước publication |
| H5: currency conversion sai | Tổng tăng 200k | Kiểm currency=VND và key deltas | Không phải FX trong fixture |
| H6: một event bị overwrite bằng amount sai | Một số tiền bất thường | So source amount vs sink rows theo key | Mỗi duplicated row giữ đúng source amount |
| H7: consumer cộng hai publication revisions | Dashboard tổng tăng | So published revision IDs + sink multiset | Một revision r1; fan-out đã có ở sink |
| H8: sai timezone làm join wrong SCD | Event time theo UTC | Kiểm event_at, valid intervals ở cùng UTC | Overlap hiện hữu dù timezone đúng |

**Không gọi một giả thuyết “chứng minh tuyệt đối”** nếu mới kiểm bằng fixture tổng hợp. Khi có production evidence tương đương, mức confidence tăng; vẫn ghi scope và các giả định đã xác minh.

### 23.1. Khi một biến thay đổi ảnh hưởng nhiều lớp

Đổi `reference_snapshot_id` có thể đồng thời đổi merchant status/valid-time/mapping. Muốn kết luận **chính overlap** là cơ chế, nên tạo một counterfactual bổ sung `merchant-ref-v2-fixed` với **chỉ chỉnh R12.valid_to=2026-12-01** và không đổi field khác trong snapshot test mới. Nếu kết quả quay về 6/700k, bằng chứng nhân quả mạnh hơn.

**Không cập nhật đè ref-v2 gốc**. Counterfactual reference mới có ID, diff, reviewer và purpose “test-only”.

## 24. Kiểm tính đầy đủ và chất lượng của evidence

Có hai đối tượng cần chấm chất lượng:

1. **Dữ liệu nguồn/đầu ra**: completeness, validity, accuracy, consistency, uniqueness, timeliness.
2. **Bằng chứng điều tra**: có đủ để tái hiện, xác minh và truy trách nhiệm hay không.

Một bảng evidence-readiness:

| Requirement | Ví dụ trạng thái | Nếu thiếu |
|---|---|---|
| Immutable raw source + hash | READY | Không xác minh input parity |
| Verified source manifest | READY | Không chứng minh completeness |
| Code artifact digest | READY | Không chứng minh same executable |
| Rule/schema/config flags | READY | Semantic mismatch |
| Reference snapshot + SCD rows | READY | Không tái hiện join cardinality |
| Clock/source offsets/WM | READY cho case này | Thiếu ảnh hưởng khi lỗi thời gian |
| DB schema/migration/isolation | READY | Có thể thay đổi uniqueness/rollback |
| Published output/revision | READY | Không so với điều consumer đã thấy |
| Authorization/RBAC/retention | READY | Không được đưa raw vào sandbox |
| Expected outcome oracle | READY | Chỉ so code với chính code |

Nếu một mục bắt buộc `UNKNOWN`, kết luận **exact replay** phải giảm thành `PARTIAL_REPRODUCTION` hoặc `UNKNOWN`. Không tạo hash/version giả để “lấp ô trống”.

### 24.1. Evidence manifest versioning

Khi phát hiện một snapshot bị thiếu và bổ sung sau, tạo **bundle version mới** với `added_by,added_at,source_ref,hash,reason`. Không sửa yên lặng evidence bundle rca-bundle-v1; cần theo dõi chính xác người điều tra đã dùng evidence set nào.

## 25. Từ RCA đến fix và replay an toàn

### 25.1. Bản sửa gồm nhiều lớp

- **Reference data:** khôi phục SCD không overlap bằng bản phát hành có version/approval, kiểm 0/1/n matches trước release.
- **Transform:** kiểm cardinality và trạng thái reference trước khi join/publish; không chọn row tùy ý.
- **Storage:** unique business grain, transactional decision→fact→outbox, chống duplicate effect.
- **Monitoring:** cảnh báo `reference_match_count>1`, source/fact key multiset diff, accepted/published amount mismatch.
- **Consumer:** không dùng batch sai; báo impacted publications và sửa theo version.
- **Regression tests:** fixture ref-v1, ref-v2 overlap, missing ref, disabled, boundary, retry conflict và concurrent replay.

### 25.2. Restatement phải có revision rõ

Bản sai đã published:

```text
settlement-B42-r1
  published_rows=8
  total=900000 VND
  status=INVALIDATED_AFTER_INCIDENT
```

Sau owner/Finance approval và correction kiểm đủ:

```text
settlement-B42-r2
  supersedes=settlement-B42-r1
  unique_events=6
  published_rows=6
  total=700000 VND
  source_snapshot=source-B42-v1
  reference_snapshot=merchant-ref-v2-fixed
  transform_build=build-safe-2
  status=APPROVED_RESTATEMENT
```

**Không cộng 900000+700000=1600000**: r2 là **replacement/restatement**, không phải lô thanh toán mới. Consumer phải áp `revision/supersedes` hoặc retraction/delta protocol phù hợp; một repeat của r2 phải idempotent.

### 25.3. Đừng gọi fix thành công nếu chỉ “lỗi không còn”

Kỳ vọng tối thiểu:

- `build-safe-2 + ref-v1` → 6/700k.
- `build-safe-2 + ref-v2` → BLOCK, zero new publication.
- `build-safe-2 + ref-v2-fixed` → 6/700k nếu correction đúng.
- Retry cùng raw event/hash → không nhân effect.
- Conflicting same event ID/different payload → quarantine/BLOCK.
- Missing/disabled reference → reason đúng.
- R12/R13 overlap trên exact event time → rejection rõ.
- Fact→consumer revision parity → consumer chỉ đọc current approved revision.

**Không chỉ sửa reference** mà bỏ code guard; **không chỉ sửa code** mà bỏ correction process cho reference.

## 26. Tình huống tái hiện bị lệch và cách xử lý

| Triệu chứng khi replay | Kiểm tra đầu tiên |
|---|---|
| Output có 6 rows, 700k thay vì 8/900k | Build digest/ref snapshot/schema có thực sự là phiên bản cũ? |
| Output có 10 rows | Có ghi sink hai lần vào cùng run_id, không reset sandbox namespace? |
| Output có 9 rows | Retry/source conflict khác, reference rows khác hoặc thiếu dedup? |
| Output đúng sum 900k nhưng duplicated key khác | Source snapshot/order/reference version mismatch |
| Reference M02 chỉ match 1 | Đang dùng ref-v1, ref-v2-fixed hoặc event time khác |
| Event IDs bị thay khi mask dữ liệu | Pseudonymization không bảo toàn identity/join semantics |
| SQL dùng `NOW()` và trả lỗi khác hôm sau | Clock/as-of chưa pin |
| Code compile lại khác dù Git commit giống | Build deps/flags/runtime chưa pin |
| Query ra rows ở staging nhưng consumer không thấy | Transaction chưa commit/outbox/caching/revision |
| Race chỉ xuất hiện production | Thiếu concurrency/offset/isolation traces |
| Reference API trả “latest” | Không có immutable snapshot/ETag |
| Manifest expected thiếu hoặc chưa verified | Không thể gọi source coverage PASS |
| Run mới báo thành công nhưng không có audit output | Evidence collector failed; kiểm monitor |
| Sink vẫn 900k sau khi code mới BLOCK | Bản publication cũ còn current/consumer cache |
| Aggregated amount đúng nhưng count sai | Xác minh key multiplicity và offsetting errors |

**Nếu không tái hiện được**, báo trung thực `NOT_REPRODUCED` hoặc `UNKNOWN_EVIDENCE`. Tái hiện thất bại không đủ bằng chứng kết luận người dùng báo sai.

## 27. Regression test matrix cho lỗi có thể quay lại

| Test | Điều kiện | Kết quả mong đợi |
|---|---|---|
| R01 | Raw 8 deliveries, 6 unique, same retry hashes | 6 source events |
| R02 | E205 retry same ID/different hash | BLOCK_PAYLOAD_CONFLICT |
| R03 | Ref-v1 không overlap | 6 facts / 700k |
| R04 | Ref-v2 M02 overlap | Safe build BLOCK before publish |
| R05 | Ref-v2 overlap với unsafe | Reproduced 8/900k chỉ trong sandbox |
| R06 | Loại retries, giữ unsafe+ref-v2 | Vẫn 8/900k, bác bỏ retry hypothesis |
| R07 | Ref-v2-fixed với một effective M02 row | 6/700k và approval |
| R08 | Event đúng `valid_to` | Row cũ không match |
| R09 | Ref missing | REF_MISSING, không silently drop |
| R10 | Ref disabled | REF_DISABLED, không ACCEPTED |
| R11 | Cross-tenant reference same merchant | Không match sai tenant |
| R12 | Two output rows same event ID | Unique/idempotency guard BLOCK |
| R13 | Fact count bằng nhưng keys thiếu/thừa | Key-level diff phát hiện |
| R14 | Source currency USD lẫn VND | Amount đối soát theo currency |
| R15 | Same raw/rule/ref/build re-run | Canonical output parity |
| R16 | Replay current ref thay pinned ref | NOT_COMPARABLE / explicit new evaluation |
| R17 | Feature flag khác | Hash/flag parity fail, không gọi exact |
| R18 | Config timezone khác | Time-boundary regression |
| R19 | DB migration adds unique key | Safe behavior thay đổi có ghi version |
| R20 | Crash trước transaction commit | Zero partial business effect |
| R21 | Crash sau commit trước source ACK | Retry no-op/idempotent |
| R22 | Two workers race same event | Một effect hoặc transaction retry |
| R23 | Invalid source manifest | UNKNOWN_SOURCE_COMPLETENESS |
| R24 | Source snapshot có late-arrival thêm | NOT_COMPARABLE to old set |
| R25 | Same output sum nhưng different key multiset | Reproduction not exact |
| R26 | Missing raw PII access permission | Không leak data, evidence gap |
| R27 | Sanitized fixture đổi SCD semantics | Synthetic parity cảnh báo |
| R28 | Old revision r1 và restated r2 | Consumer current=r2, không cộng hai |
| R29 | Same revision ID different payload hash | REVISION_CONFLICT |
| R30 | Monitor không ghi test result | INFRA_ERROR/UNKNOWN, không PASS |
| R31 | SCD knowledge-time correction hồi tố | Pin snapshot, old/new được phân biệt |
| R32 | Source zero expected/zero actual | EMPTY_VALID chỉ khi verified |
| R33 | Source expected 6/raw unique 5 | BLOCK_SOURCE_COVERAGE |
| R34 | Ref-v2 overlap không match event vì valid-time khác | Phân biệt global overlap vs affected event |
| R35 | Bitemporal row valid trước khi được publish | Exact run không được “nhìn trước” |

Nên đưa **R01–R15** vào unit/integration CI gần source và database; **R16–R29** vào release/replay tests; production monitoring tập trung key/amount parity, ref effective cardinality và publication revision. Kết quả nào dùng SQL mock vs binary replay cần được ghi rõ.

## 28. Runbook RCA theo thứ tự chứng cứ

1. **Phát hiện và bảo toàn:** ghi alert, consumer affected, batch/window/revision và số tiền sai; không chỉnh output ngay.
2. **Chặn tác động mới:** pause publication hoặc mark unsafe version, nếu cần theo change authority.
3. **Xác nhận symptom:** lấy source oracle và bản consumer thực nhìn thấy, so currency/amount/key counts.
4. **Cô lập evidence:** raw snapshot/manifest, offsets, code/build, schema/rule/reference, config, clock, DB migration, output.
5. **Kiểm integrity/access:** hash, scope, tenant, authorization, retention; không copy raw tự do.
6. **Chọn sandbox:** disposable environment, no external side effects, pinned timestamps/versions.
7. **Kiểm nguồn:** attempts→unique, hash conflicts, manifest count/amount, source partitions.
8. **Đối soát checkpoint:** raw→dedup→SCD join→decision/fact→publisher; tìm first divergence.
9. **Chạy exact replay:** dùng original build+ref snapshot, capture output, phân loại parity.
10. **Lập giả thuyết:** duplicate delivery, SCD overlap, FX, transform, storage, consumer revision.
11. **Chạy đối chứng:** đổi từng biến, giữ source/clock/rule khác bất biến, lưu run IDs.
12. **Kiểm bác bỏ:** không chỉ tìm dấu hiệu hợp giả thuyết; thử làm nó **không còn đủ để gây lỗi**.
13. **Xác nhận cơ chế:** query effective ref matches, duplicated event keys, extra amount delta.
14. **Xác định blast radius:** các batch, dates, merchants, tenants, currencies, consumers, publication versions bị ảnh hưởng.
15. **Đề xuất khắc phục:** reference release validation, cardinality gate, unique sink key, reconciliation, alerts.
16. **Thử regression và failure injection:** including retry, missing/disabled refs, concurrency, transaction rollback, replay parity.
17. **Lập restatement plan:** owner approvals, dry-run, new revision, consumer notifications, rollback.
18. **Kiểm sau correction:** source→fact parity, amount VND 700k, no duplicates, revision ACK.
19. **Đóng RCA:** timeline, evidence pointers, causal chain, root/control gaps, owners, due dates, verification proof.
20. **Theo dõi tái phát:** baseline/SCD overlap alerts, key-multiplicity metric, invoice reconciliation, unowned incidents.

### 28.1. Mẫu kết luận có thể kiểm toán

```text
Incident: RCA-20261210-42
Impact: settlement-B42-r1 published 900000 VND,
        expected verified 700000 VND.
Affected event IDs: E203, E205.
First divergence: merchant time-effective join.
Evidence: source-B42-v1, build-unsafe-1,
          merchant-ref-v2, pinned DB schema.
Mechanism: reference M02 rows R12/R13 overlap;
           two effective matches for E203 and E205.
Control gap: transform did not enforce exactly-one match;
             append sink lacked business event uniqueness;
             release missed key/amount reconciliation.
Counterfactual: ref-v1→700000; safe build+v2→BLOCK;
                removing retries leaves 900000.
Root cause confidence: supported by controlled fixture
          and needs production artifact parity confirmation.
Remediation: validate reference release, gate cardinality,
             constrain fact identity, restate with revision.
Residual risk: old consumer caches and other batches require
               scoped impact analysis.
```

**Không ghi root cause confidence “100%” nếu artifact và dữ liệu thật chưa được so hash/phiên bản.** Trong case giả định, các evidence đã pin đủ cho mô hình; production còn cần kiểm bản build thật và consumer ack.

## 29. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách đúng |
|---|---|---|
| “Hôm nay chạy lại bình thường” ⇒ lỗi chưa từng có | Inputs/reference/code đã thay | Pin exact snapshot/version |
| Chỉ lưu stack trace | Không có data/lineage | Evidence bundle đủ source→sink |
| Lấy output sai làm expected | Oracle cùng sai | Independent manifest/ledger |
| Gộp delivery attempts với events | Retry thành duplicate giả | Identity/hash + source grain |
| Đổ cho retry vì 8=8 | Trùng số đếm ngẫu nhiên | Remove-retry counterfactual |
| Lấy reference “latest” | Không thấy overlap lịch sử | Pinned immutable snapshot |
| Chỉ lọc valid time, bỏ knowledge time | “Nhìn trước” correction | Bitemporal replay |
| Dùng `LIMIT 1` khi SCD match>1 | Che cardinality bug | BLOCK/owner-approved selection |
| Xóa row R13 trong ref-v2 gốc | Phá bằng chứng | New corrected snapshot |
| Chỉ kiểm COUNT(source)=COUNT(fact) | Missing/extra offsetting | Symmetric key diff |
| Chỉ kiểm tổng amount | Hai lỗi triệt tiêu | Per-key amount + currency |
| Sink chỉ có surrogate PK | Duplicate business event | Unique grain+revision |
| Query timestamp bằng `NOW()` | Không deterministic | Pinned as-of/clock |
| Dùng cùng `run_id` để append replay | Nhân chính kết quả thử | Fresh sandbox namespace |
| Recompile từ same Git branch | Dependency/flags khác | Immutable build digest |
| Coi unit model là production exact replay | Không có DB/broker semantics | Binary artifact/integration |
| Bỏ qua timezone/locale | Different parser/time outcomes | Pin IANA/tzdb/encoding |
| Không lưu source manifest | Không biết expected population | Verified manifest |
| Copy PII ra môi trường không quyền | Rò dữ liệu | Authorized masked/sandbox |
| Gán missing dependency thành NULL hợp lệ | Lỗi “biến mất” | UNKNOWN_EVIDENCE |
| Chỉ tìm kết quả ủng hộ giả thuyết | Confirmation bias | Counterfactual/falsification |
| Fix reference, không sửa code gate | Lỗi quay lại khi overlap tái diễn | Multi-layer controls |
| Fix code, không sửa reference | Batch BLOCK mãi | Reference owner remediation |
| Publish bản sửa như một batch mới | Consumer cộng 900k+700k | Versioned restatement |
| Xóa audit lịch sử sau correction | Không giải thích được impact | Retain superseded revision |
| Gọi reproducible khi chỉ giống tổng | Key/value khác | Canonical projection parity |
| Thiếu permission mà vẫn kết luận | Không có raw evidence | Evidence limitation |
| Collector không chạy nhưng báo PASS | Chưa đo | INFRA_ERROR/UNKNOWN |
| Dùng one-off fix không test regression | Lớp lỗi tái phát | CI + SCD/keys tests |

## 30. Bài thực hành có đáp án

### 30.1. Bài tập A — Khác nhau giữa attempts và events

Có 8 deliveries, trong đó E201 và E205 mỗi event gửi lại một lần cùng hash. Manifest có 6 unique events.

**Yêu cầu:** Tính số unique, retry và receipt coverage.

**Đáp án A:** `unique=8−2=6`; retry attempts=2; nếu manifest đã chốt/xác minh, receipt coverage `6/6=100%`. Không thể suy 8 sink rows là do retries nếu pipeline có dedup.

### 30.2. Bài tập B — Tổng tiền nguồn và sai lệch

Sáu event amounts: `100000,200000,50000,120000,150000,80000`, đều VND. Sink công bố 900000.

**Đáp án B:** Source unique total `700000`; extra `900000−700000=200000`, tương đương khoảng **28,57%** của source total. Đây là measure impact, không tự chỉ ra nguyên nhân.

### 30.3. Bài tập C — Tính fan-out theo SCD

E203 amount 50k và E205 amount 150k cùng M02; mỗi event match hai reference rows. Bốn event khác match một.

**Đáp án C:** Joined row count `4×1+2×2=8`. Total `700000+50000+150000=900000`. Fan-out extra rows=2, extra amount=200000. Cần tìm reference row IDs gây overlap và document snapshot.

### 30.4. Bài tập D — Vì sao reference v1 replay không ra lỗi?

Reference v1 chỉ có một effective row cho mỗi merchant; code vẫn là `build-unsafe-1`.

**Đáp án D:** Output `6 rows/700000` vì join 1-to-1. Đây không phủ định lỗi theo reference v2; nó là **đối chứng** chứng minh kết quả phụ thuộc snapshot.

### 30.5. Bài tập E — Bác bỏ giả thuyết retry

Giữ code unsafe và reference v2 nhưng bỏ hai retry D07/D08.

**Đáp án E:** Vẫn **6 unique source events, 8 joined rows và 900000 VND**, do M02 reference overlap. Bằng chứng này bác bỏ “retry cần thiết để tạo fan-out của incident build đang thử”; không phủ nhận retries có thể gây lỗi ở thiết kế khác.

### 30.6. Bài tập F — Safe build trên reference v2

Version mới kiểm mỗi event có đúng một enabled effective merchant row trước khi ghi output. Hai M02 events có match count=2.

**Đáp án F:** Expected **BLOCK_REF_AMBIGUOUS**, affected keys `E203,E205`, **0 new published rows** theo policy block-whole-batch. Không tự chọn `R13` để “sửa” trong code; reference phải được owner duyệt correction.

### 30.7. Bài tập G — Số lượng bằng nhưng khóa khác

Một run sau sửa có 6 output rows, nhưng `E203` mất và `E999` bị thêm. Tổng amount vô tình vẫn 700k.

**Đáp án G:** Dù count/sum có thể bằng, **không đạt exact replay/source parity**. Phải dùng `FULL OUTER JOIN` theo business key để thấy `MISSING E203` và `EXTRA E999`; kiểm amount/currency per key.

### 30.8. Bài tập H — Valid time vs knowledge time

Reference row R13 có `valid_from=01/12` nhưng chỉ được phát hành trong reference v2 ngày 10/12. Một run cũ dùng v1 trước lúc phát hành row này.

**Đáp án H:** Exact replay run cũ **không được nhìn thấy R13**, dù valid time bao gồm event 10/12. Cần pin **knowledge snapshot v1** và áp valid-time filter; re-evaluation với v2 là phép chạy khác mode/version.

### 30.9. Bài tập I — Reproduction khi thiếu evidence

Nhóm chỉ còn code branch mới nhất và CSV đã chỉnh sửa, không còn raw hash, manifest hoặc reference snapshot cũ.

**Đáp án I:** Không đủ điều kiện gọi **exact replay**. Trạng thái nên `UNKNOWN_EVIDENCE` hoặc `PARTIAL_REPRODUCTION`, ghi các giả định và yêu cầu khôi phục từ backup/artifact store nếu được phép. Không dựng hash/version giả và tuyên bố RCA đã chứng minh.

### 30.10. Bài tập J — Dùng timestamp hiện tại

Rule xử lý late records phụ thuộc watermark. Điều tra viên chạy lại sau một ngày, dùng watermark hiện tại thay captured watermark.

**Đáp án J:** Có thể đổi `LATE_WITHIN_GRACE` thành `TOO_LATE`; đây **không phải exact replay**. Khôi phục first-decision watermark/strategy và source progress snapshot, hoặc khai báo new evaluation với policy mới.

### 30.11. Bài tập K — Restatement consumer sai

Finance đã nhận revision r1=900k; sau sửa r2=700k supersedes r1. Consumer cộng hai và báo 1.600.000.

**Đáp án K:** Consumer nhầm replacement snapshots với additive events. Current truth phải là **r2=700000**, r1 chỉ giữ audit. Cần `revision-aware upsert` hoặc delta/retraction protocol có idempotency; kiểm consumer ACK và cache sau phát hành.

### 30.12. Bài tập L — Khắc phục hai lớp

Team A muốn sửa R12.valid_to để M02 chỉ còn một row; Team B muốn thêm cardinality check trong transform. Chọn phương án nào?

**Đáp án L:** **Cả hai** cùng kiểm soát các lớp khác nhau: owner sửa reference snapshot mới có approval, transform **fail closed** nếu 0/>1 effective matches, sink enforce business uniqueness; ngoài ra kiểm source→fact key/amount before release. Không overwrite ref-v2 evidence.

### 30.13. Bài tập M — Tái hiện không ổn định

Trong mười lần replay cùng “file CSV”, chỉ ba lần nhân tiền. Phát hiện code dùng `ROW_NUMBER() OVER()` không có `ORDER BY` và hai workers cùng ghi vào sink.

**Đáp án M:** Chưa có deterministic exact replay; cần pin **source order/offsets, transaction isolation, concurrency/worker count, random seeds và SQL ordering**, thêm barrier/fault injection và ghi từng run ID. Không kết luận ngẫu nhiên là nguyên nhân gốc trước khi có key-level traces.

### 30.14. Bài tập N — Dữ liệu được ẩn danh sai cách

Để đưa dữ liệu vào test, người điều tra thay mọi merchant ID thành `TEST` mà không giữ quan hệ SCD; lỗi join fan-out biến mất.

**Đáp án N:** Masking đã thay **join cardinality**, nên fixture không còn faithful. Cần pseudonymization **nhất quán** bảo toàn các quan hệ key, duplicate counts, SCD effective ranges, data types và expected outcomes, đồng thời tôn trọng phân quyền; ghi giới hạn nếu không thể bảo toàn.

### 30.15. Bài tập O — Snapshot sửa nhưng output vẫn cũ

Đã sửa reference, safe build chạy đúng 6/700k, nhưng Finance dashboard vẫn hiển thị 900k.

**Đáp án O:** Phân biệt **stage result** với **published revision/consumer cache**. Kiểm r1 có còn được đánh dấu current không, r2 có `supersedes`, outbox/consumer ACK, materialized views và cache invalidation. Không gọi incident đóng chỉ vì SQL stage đã đúng.

### 30.16. Bài tập P — Thiết kế tối thiểu RCA bundle

Liệt kê ít nhất mười evidence fields để một người khác có thể dựng lại B42 và kiểm tra kết luận.

**Đáp án P tham khảo:** `incident_id,source_system,tenant,batch_id,source_snapshot_id,raw_sha256,manifest_expected_unique,manifest_expected_amount,source_offsets/schema_version,code_commit,build_digest,rule_version,config_digest,reference_snapshot_id,reference_valid_time_rows,db_schema_version,clock/timezone,run_id,published_revision,published_output_hash,consumer_ack,evidence_owner`. Không đưa password, token hoặc raw PII vào report công khai.

## 31. Ghi nhớ

**Dựng lại điều kiện gây lỗi bằng dữ liệu và phiên bản đã lưu** nghĩa là khôi phục **đúng input population và dependency state của lần lỗi**, có hash/manifest và quyền truy cập, rồi đối soát **từng checkpoint theo business key, multiplicity và amount**. **Không dùng code mới, reference “latest”, đồng hồ hiện tại hoặc bản CSV đã sửa** mà gọi đó là exact replay. Với B42, **8 delivery attempts→6 unique events→700.000 VND ở source**; **merchant-ref-v2 có R12/R13 overlap** khiến unsafe join nhân **E203 và E205**, sinh **8 sink rows/900.000 VND**. Đối chứng `unsafe+ref-v1=6/700k`, `unsafe+ref-v2=8/900k`, `safe+ref-v2=BLOCK`, và **bỏ retries vẫn 8/900k** giúp phân biệt cơ chế join fan-out với nghi ngờ giao lại từ broker. RCA chỉ hoàn tất khi có **bằng chứng nhân quả, correction ở reference và code/storage gates, regression tests, bản restatement có revision/approval và xác nhận consumer nhận đúng kết quả**, tất cả đều có thể kiểm toán.
