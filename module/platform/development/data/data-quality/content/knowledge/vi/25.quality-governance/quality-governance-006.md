# Thiết lập thỏa thuận chất lượng giữa bên cung cấp và bên sử dụng

Một bên cung cấp khẳng định: “Tôi đã giao tập dữ liệu đơn hàng lúc 10:18, mọi job đều chạy thành công”. Bên sử dụng tài chính trả lời: “Bộ dữ liệu này vẫn chưa thể quyết toán vì thiếu 50 sự kiện nguồn và có 25 bản ghi chưa qua quy tắc”. Cùng lúc, nhóm vận hành đề nghị hiển thị **bản xem trước chỉ gồm sự kiện đã được chấp nhận**, với cảnh báo và thời hạn rõ ràng.

Nếu không có thỏa thuận, ba nhóm rất dễ tranh luận về cùng một từ **“đủ”**: bên cung cấp nói file có mặt, đội pipeline nói bài kiểm tra chạy xong, bên tài chính nói không đủ để ghi sổ. Một thỏa thuận chất lượng khả thi phải xác định **đối tượng được cung cấp, mức chất lượng cam kết, bằng chứng kiểm chứng, thời điểm đánh giá, quyền quyết định, cách xử lý vi phạm và thay đổi**.

Bài **“Thiết lập thỏa thuận chất lượng giữa bên cung cấp và bên sử dụng”** thuộc chương **Quản trị chất lượng** của mô-đun **DATA_QUALITY**. Phạm vi mô-đun đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** chứ không dừng ở định dạng; người học thực hành data profiling, quy tắc, metrics, bất thường, quarantine, SQL/Java và giám sát pipeline. Bài này dùng những kỹ thuật ấy để xây **cam kết hai chiều có thể đo, có thể kiểm toán và có cách xử lý khi không đạt**.

> **Luận điểm chính:** Thỏa thuận giữa bên cung cấp và bên sử dụng không phải lời hứa “99% dữ liệu tốt”. Nó là **hợp đồng có phiên bản về population, ý nghĩa, các phép đo, ngưỡng, thời hạn, các điều kiện không thể miễn, bằng chứng và quy trình xử lý**. Một chỉ số đạt ở tầng kỹ thuật **không tự động** làm mọi consumer được phép sử dụng.

Tất cả tỷ lệ, hạn giờ, bản ghi và nhân sự ví dụ trong bài là **giả định cho môi trường học tập**, không phải SLA chung, lời khuyên pháp lý hay tiêu chuẩn bắt buộc cho mọi tổ chức.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thỏa thuận nguồn→data product** với **thỏa thuận data product→consumer**, tránh đổ lỗi sai tầng.
2. Xác định rõ bên cung cấp, bên sử dụng, **Data Owner, Steward, Custodian, Producer, Consumer Owner, Reference Owner, Security Owner** và quyền của từng bên.
3. Viết **data quality agreement** với object/grain, semantic schema, coverage, validity, accuracy, consistency, uniqueness, timeliness, source manifest, lineage và ownership.
4. Định nghĩa **SLI/SLO/SLA** với mẫu số, population, as-of, finality, loại trừ, ngưỡng, deadline và chứng cứ không mơ hồ.
5. Phân biệt **observation**, **breach**, **incident**, **exception/waiver**, **remediation** và **consumer readiness**.
6. Thiết kế các **hard gates** và điều kiện riêng cho Finance và Ops mà không dùng điểm tổng để bù lỗi nghiêm trọng.
7. Tính được receipt coverage, quarantined rate, accepted/expected, decision coverage, retry count và key/value parity.
8. Viết SQL PostgreSQL 15+ dựng fixture, đo chỉ số và báo kết quả theo **phiên bản thỏa thuận**.
9. Viết Java 17+ đánh giá evidence, hạn hiệu lực, phê duyệt ngoại lệ, source/provider breach và quyết định dùng dữ liệu.
10. Tổ chức đàm phán, thay đổi hợp đồng, thông báo sự cố, backfill/restate, đánh giá định kỳ và kiểm thử các trường hợp biên.

## 2. Thỏa thuận chất lượng không đồng nghĩa data schema

**Schema contract** mô tả dữ liệu có những field nào, type và đôi khi tính bắt buộc. **Data quality agreement** đi xa hơn:

| Câu hỏi | Kiểm schema đơn thuần | Thỏa thuận chất lượng |
|---|---|---|
| `amount_minor` có kiểu số? | Có thể kiểm | Cần cả đơn vị, precision, quy tắc business, quyền xác minh |
| Có 2.350 dòng? | Có thể đếm | Phải biết nguồn **kỳ vọng bao nhiêu unique events** và tính trên khóa nào |
| Mọi `merchant_id` đều là string? | Có thể kiểm | Phải kiểm merchant có hiệu lực trong snapshot reference đúng event time |
| Có bản cập nhật? | File/table tồn tại | Phải so deadline của **chu kỳ đã cam kết** và publication của consumer |
| Không có duplicate physical rows? | Có thể kiểm PK | Cần **business identity, retry/correction semantics** |
| Pipeline trả status SUCCESS? | Có log | Chưa chứng minh accepted facts đúng khóa/giá trị hoặc consumer được phép dùng |
| Người chịu trách nhiệm? | Thường không | Có owner, on-call, thời gian phản hồi, approver, escalation |
| Khi vi phạm? | Job báo FAIL | Có incident, action, evidence, repair, exception và notification |

**Schema hợp lệ là điều kiện cần, không phải điều kiện đủ.** Ví dụ cùng một tập dữ liệu có `amount_minor` hợp lệ về kiểu nhưng 15 bản ghi âm không phù hợp với loại giao dịch SALE trong bài; 10 bản ghi còn lại tham chiếu merchant chưa tồn tại.

## 3. Hai biên cam kết trong một chuỗi cung ứng dữ liệu

```text
SOURCE / PRODUCER
  ORDER_API
  │
  │ A1: source → receiving data product
  │     schema/identity, manifest, completeness,
  │     delivery deadline, source corrections, retry rules
  ▼
RAW + QUALITY GATE
  delivered attempts → unique events
  → decisions / quarantine
  │
  │ operational contract:
  │     rule/reference version, event-key coverage,
  │     lineage, recovery, no silent dropping
  ▼
ACCEPTED FACT + OUTBOX
  │
  │ A2: curated provider → consumer
  │     usable population, exact keys/values,
  │     publication deadline, privacy, revision,
  │     ready vs limited preview
  ├─────────────────► FINANCE_SETTLEMENT
  │                    complete final settlement
  └─────────────────► OPS_DASHBOARD
                       accepted-only provisional preview
```

**A1 – Thỏa thuận đầu vào:** Source Producer cam kết gửi đúng một số lượng/identity dự kiến, schema và ý nghĩa phù hợp, đầy đủ trước cutoff, kèm manifest/ack. Đây là điều kiện để **data product** nhận nguyên liệu có thể kiểm.

**A2 – Thỏa thuận đầu ra:** Bên cung cấp data product cam kết cung cấp projection đúng grain, rule/reference versions, accepted→published key/value parity và đáp ứng tiêu chí **mỗi consumer**.

Cần phân biệt **source breach** với **data product breach**. Nguồn thiếu 50 events là vấn đề A1; sink tạo dư một row là vấn đề triển khai ở A2; cả hai có thể xảy ra đồng thời. Bản accepted facts được tính đúng **không xóa lỗi của A1**.

### 3.1. Bên cung cấp có thể cũng là bên sử dụng

Đội xây `orders_curated` là **consumer** của `ORDER_API` nhưng là **provider** cho Finance/Ops. Trách nhiệm của họ vì vậy nằm trên hai biên. Không được chuyển trách nhiệm thiếu nguồn sang Finance chỉ vì Finance là nơi nhìn thấy lỗi.

### 3.2. Không biến hợp đồng thành giấy phép che lỗi

Thỏa thuận phải chứa chính sách về **exception**, nhưng ngoại lệ cho một preview không có nghĩa nhà cung cấp đã đạt SLO nguồn. Có thể đồng thời tồn tại:

- `A1_PROVIDER_BREACH`: receipt coverage không đạt.
- `A2_FACT_PARITY_PASS`: projection accepted được tính đúng.
- `FINANCE_NOT_READY`: thiếu source/invalid rules.
- `OPS_READY_WITH_LIMITATIONS`: preview có quyền, có hạn, chỉ accepted.

Một câu “dataset PASS” không biểu đạt được bốn trạng thái này.

## 4. Bên nào ký và bên nào thực hiện?

| Vai trò | Trách nhiệm trong thỏa thuận |
|---|---|
| **Source Producer/Source Owner** | Cam kết identity, manifest, schema, delivery calendar, sửa lỗi nguồn và cung cấp bằng chứng |
| **Data Product Owner** | Chịu trách nhiệm giải trình về ý nghĩa, độ tin cậy, điều kiện chất lượng của data product |
| **Data Steward** | Chuẩn hóa metric, ghi nhận rule/threshold, profiling, issue triage, quality report và audit |
| **Data Custodian/Platform Owner** | Vận hành ingest, dedup, staging, quarantine, transaction, publication, monitor và khôi phục |
| **Reference Data Owner** | Quản lý merchant/currency/reference versions, khoảng hiệu lực, sửa mapping authoritative |
| **Consumer Owner – Finance** | Định nghĩa tiêu chuẩn quyết toán và có quyền quyết định Finance READY/BLOCK |
| **Consumer Owner – Ops** | Định nghĩa mục đích preview, phạm vi chấp nhận thiếu và các cảnh báo cần hiển thị |
| **Security/Privacy Owner** | Quy định quyền truy cập, phân loại dữ liệu, hard gates không thể tự miễn |
| **Incident Owner/On-call** | Điều phối breach, phản hồi, leo thang, tracking và xác nhận recovery |

**Người ký chính sách không nhất thiết là người chạy SQL.** Mỗi điều khoản nên có **A (Accountable)** cho quyết định, **R (Responsible)** cho hành động, **C (Consulted)** và **I (Informed)**. Trường hợp cần **hai phê duyệt độc lập** thì ghi workflow phê duyệt riêng, không xếp hai A vô nghĩa trong cùng một action RACI.

### 4.1. RACI tối thiểu cho việc ký và xử lý thỏa thuận

| Action | Source Owner | Data Owner | Steward | Custodian | Consumer Owner |
|---|---|---|---|---|---|
| Cam kết source manifest/delivery | **A/R** | C | C | R cho connector | I |
| Định nghĩa metric và rule data product | C | **A** | **R** | C | C |
| Triển khai metric/quality gates | C | C | C/R | **A/R** | I |
| Chấp thuận consumer readiness | C | C | R cung cấp evidence | R thực thi | **A** |
| Duyệt waiver accepted-only | C | **Phê duyệt bắt buộc** | R lập risk note | R enforce | **A + phê duyệt** |
| Sửa reference authority | C | C | C/R | R deploy | I |
| Đóng source breach | **A** | C | R xác minh evidence | C | I |
| Đóng consumer impact | C | C | R xác minh | R publication/replay | **A** |

RACI ở đây là ví dụ: quy chế địa phương của tổ chức có thể khác, nhưng **không được để quyền thay schema hoặc duyệt waiver mặc định cho người có quyền database admin**.

## 5. Thỏa thuận phải nói rõ “dữ liệu nào”

Một data quality agreement nên định danh:

```yaml
agreement_id: A2-ORDERS-FINANCE-v1
agreement_layer: CURATED_TO_CONSUMER
provider: orders_curated
provider_owner: orders-data-owner
consumer: FINANCE_SETTLEMENT
consumer_owner: finance-data-owner
source_systems: [ORDER_API]
tenant_scope: T1
data_product: orders_curated
business_grain: tenant+source_system+event_id
dataset_semantic_version: orders-v3
amount_unit: VND minor units
event_time_field: event_at
event_time_timezone: UTC
event_window_convention: "[start,end)"
reference_policy: merchant effective at event_at
publisher_revision_policy: approved-revision-only
effective_from: 2026-12-01T00:00:00Z
effective_to: null
agreement_status: ACTIVE
approval_ref: agreement-demo-finance-01
```

Đây là **mẫu thiết kế minh họa**, không phải schema bắt buộc. Cần xác định **business grain** đủ chính xác: một `event_id` có namespace `tenant+source`, nhưng `order_id` có thể xuất hiện trong nhiều events (created/updated/canceled). Nếu trộn hai grain, phép đo uniqueness sẽ sai.

### 5.1. Phạm vi population phải bất biến trong phép đo

Một agreement có thể chỉ áp dụng cho:

- Tenant T1, source ORDER_API.
- Event `SALE_SUBMITTED` trong một cửa sổ UTC.
- Sự kiện hợp lệ về schema version.
- Các partition bắt buộc có trong source inventory.
- Một revision cụ thể của dữ liệu curated.
- Finance hoặc Ops với mục đích khác nhau.

Không thay population giữa **baseline/actual**, **numerator/denominator**, hoặc giữa producer và consumer mà không ghi **metric version**.

### 5.2. Tác dụng của source manifest

**Verified manifest** là căn cứ mạnh hơn `COUNT(raw)` để nói “nguồn đáng lẽ có bao nhiêu”. Nếu manifest chỉ ghi expected count, bạn có thể nói thiếu **N events theo số lượng**, nhưng **không suy được ID của từng event thiếu**. Để đối soát key exact, manifest có thể cần **key list, hash tree hoặc snapshot checksum** phù hợp.

## 6. SLI, SLO và SLA có liên hệ nhưng không đồng nhất

- **SLI – Service Level Indicator:** chỉ số quan sát được với định nghĩa rõ ràng, ví dụ `observed_unique/verified_expected_unique`.
- **SLO – Service Level Objective:** mục tiêu của SLI, ví dụ receipt coverage **≥99,5%** đúng hạn cho batch.
- **SLA – Service Level Agreement:** cam kết được các bên chấp thuận, có **trách nhiệm, phạm vi, thời hạn, cách thông báo/xử lý và hậu quả/quy trình khi vi phạm**. Không phải mọi SLO nội bộ đều là SLA có hiệu lực pháp lý.
- **Hard quality gate:** điều kiện bắt buộc, ví dụ không có fact sai amount/khóa, không lộ cross-tenant data; **không được bù bằng score trung bình**.
- **Error budget:** phần sai lệch được phép theo một SLO xác định, **không phải giấy phép sử dụng dữ liệu vi phạm quy tắc nghiêm trọng**.

### 6.1. Viết SLI có đủ tám thuộc tính

```text
metric_id, metric_version
population and identity grain
numerator, denominator
time window, as_of, finalization status
measurement method and source-of-truth
threshold, comparator and unit
excluded records and exception policy
evidence/ref, owner and decision policy
```

Ví dụ `completeness=98%` không đủ để biết bên nào vi phạm. Nếu là source receipt coverage, 98% so với mục tiêu 99,5% là breach. Nếu là decision coverage của raw, 98% có nghĩa còn pending. Nếu là “not-null ratio” của một cột không bắt buộc, nó có thể không tác động consumer.

### 6.2. Đúng mẫu số quan trọng hơn độ đẹp của dashboard

Với source manifest đã xác minh `expected_unique=2.400` và raw unique nhận `2.350`:

\[
receipt\_coverage = \frac{2350}{2400}
=0.979166\ldots=97.9167\%.
\]

Nếu có 2.370 delivery attempts vì 20 lần giao lặp, phép `2370/2400=98.75%` **không phải receipt coverage**, vì deliveries vật lý không cùng grain với expected unique events.

Nếu manifest chưa đóng hoặc chưa verified, không lấy `raw_count` làm expected và kết luận 100%. Trạng thái đúng là **UNKNOWN_MANIFEST**, kể cả khi metric collector chạy thành công.

## 7. Các chiều chất lượng cần được thương lượng riêng

Một thỏa thuận cân bằng nên có ít nhất những nội dung sau:

| Chiều | SLI hoặc rule minh họa | Điều phải chốt với bên sử dụng |
|---|---|---|
| **Completeness** | Raw unique / verified expected | Nguồn tạo expected thế nào, deadline, missing partitions |
| **Validity** | Event đạt required types/domain rules / assessed | Required fields, nullability, enum/amount sign |
| **Accuracy** | Amount được đối soát sổ cái/source truth | Nguồn xác minh độc lập, sampling, sai số chấp nhận |
| **Consistency** | Amount/currency/reference match, inter-table parity | Đơn vị, timezone, reference effective version |
| **Uniqueness** | Unique business keys, retry/hash conflicts | Event identity, corrections, duplicate delivery semantics |
| **Timeliness** | Source delivery/publication deadline; per-partition lag | Calendar, timezone, grace, as-of và cutoff consumer |
| **Lineage/reproducibility** | Snapshot/version/hash present | Điều kiện hỗ trợ RCA/replay và audit |
| **Security/governance** | Không có unauthorized/cross-tenant exposure | Phân loại, quyền truy cập, retention, waivable hay không |

**Không chọn một tỷ lệ lỗi chung thay tất cả.** Có thể có 0,01% sự kiện lộ dữ liệu, nhưng vẫn phải BLOCK theo privacy/security; có thể 99,9% số dòng đúng mà **tổng tiền của một khách hàng trọng yếu sai**.

### 7.1. Mẫu điều khoản bằng chứng và ngưỡng

```yaml
metric_contract:
  id: dq.source.receipt_coverage
  version: v1
  population: source unique business events by tenant/source/window
  numerator: unique raw events received by source cutoff
  denominator: verified expected unique from closed manifest
  target: ">= 0.995"
  reporting_unit: ratio
  as_of_rule: source cutoff 10:16Z for W0
  empty_denominator_policy: distinguish EMPTY_VALID from UNKNOWN
  hash_conflict_policy: BLOCK
  evidence:
    - closed_verified_manifest
    - raw_identity_set
    - delivery_attempt_log
  primary_accountable: source-owner
  monitor_responsible: data-platform
  notification: incident on breach, no silent suppression
```

Một hàng `threshold=0.995` trong bảng không làm hợp đồng hoàn chỉnh nếu không biết **measurement time và denominator source**.

## 8. Fixture: một source window, hai partition, hai consumer

Giả sử nguồn `ORDER_API`, tenant `T1`, data product `orders_curated`, cửa sổ:

```text
window_start_utc             2026-12-10T10:00:00Z
window_end_utc               2026-12-10T10:10:00Z
source_receipt_cutoff        2026-12-10T10:16:00Z
manifest_closed_verified_at  2026-12-10T10:16:00Z
curated_build_completed_at   2026-12-10T10:18:00Z
finance_required_cutoff      2026-12-10T10:20:00Z
ops_preview_deadline         2026-12-10T10:30:00Z
as_of                       2026-12-10T10:25:00Z
ops_preview_release_at       2026-12-10T10:24:00Z
```

Tại as-of, **source manifest đã đóng và được xác minh**, có 2 partition:

| Partition | Verified expected unique | Observed unique | Accepted | Quarantined | Gap |
|---|---:|---:|---:|---:|---:|
| P0 | 1.200 | 1.200 | 1.200 | 0 | 0 |
| P1 | 1.200 | 1.150 | 1.125 | 25 | 50 |
| **Tổng** | **2.400** | **2.350** | **2.325** | **25** | **50** |

Có **2.370 delivery attempts**: 2.350 unique đầu tiên và 20 retries cùng `(tenant,source,event_id,payload_hash)`. Bảng source không có hash conflict trong fixture.

### 8.1. Phân loại 25 quarantined

| Primary reason | Unique events | Chịu trách nhiệm điều tra |
|---|---:|---|
| `INVALID_AMOUNT` | 15 | Source Producer + business domain owner |
| `UNKNOWN_MERCHANT_REFERENCE` | 10 | Reference Data Owner/Steward |
| **Tổng** | **25** | Data Steward tổng hợp evidence |

Ở đây 25 events đã được quan sát **nhưng không được chấp nhận**; 50 events theo manifest **chưa đến**, chưa biết nội dung. Không được gán 50 sự kiện chưa tới vào các reason code.

### 8.2. Đối soát accepted projection

Giả định 2.325 accepted events đều có `amount_minor=20000`, currency=VND, và mỗi accepted event có đúng một fact key:

\[
\text{accepted amount}
=2325\times20000=46\,500\,000\text{ VND}.
\]

Curated fact candidate có **2.325 keys**, **0 missing/extra keys**, **0 value/currency mismatches**, cũng tổng **46.500.000 VND**.

**Đây là accepted projection đã đối soát**, **không phải** tổng tiền authoritative của toàn bộ 2.400 expected source events, vì 50 events chưa tới và 25 events lỗi chưa được chấp nhận. Không suy rằng settlement đầy đủ từ số 46.500.000.

## 9. Tính toàn bộ các chỉ số của fixture

### 9.1. Receipt coverage

\[
\frac{2350}{2400}=97.916666\ldots\% .
\]

P0 đạt `1200/1200=100%`. P1 đạt `1150/1200≈95.8333%`. Khi policy có **per-partition gate**, không lấy P0 bù P1.

### 9.2. Decision coverage

\[
\frac{2325+25}{2350}=100\%.
\]

Tất cả **sự kiện đã nhận** được quyết định. Điều này **không chứng minh** nguồn đã giao đủ.

### 9.3. Observed quarantine rate

\[
\frac{25}{2350}=1.0638298\ldots\%.
\]

Source/provider SLO minh họa yêu cầu `≤0,5%`: **vi phạm**. Ops preview contract cho phép `≤2%` trên tập observed đã đánh giá: **nằm trong dải cho phép**, nếu các hard gates khác đạt.

### 9.4. Accepted share và usable coverage

\[
accepted\_share = \frac{2325}{2350}
\approx98.93617\%;
\]

\[
usable\_vs\_source\_expected
=\frac{2325}{2400}
=96.875\%.
\]

Đây là **hai metric khác nhau**. Không lấy `2325/2350` làm “source completeness”.

### 9.5. Retry attempt share

\[
extra\_attempts=2370-2350=20;
\]

\[
retry\_attempt\_share=\frac{20}{2370}
\approx0.84388\%.
\]

Đây là **tỷ lệ attempts giao thêm**, không phải tỷ lệ bản ghi business trùng. Khi conflict hash >0, ngừng khẳng định retry benign và xử lý `PAYLOAD_CONFLICT`.

### 9.6. Có thể cứu SLO bằng bao nhiêu records?

Source SLO `receipt≥99,5%` trên expected 2.400 đòi ít nhất:

\[
2400\times0.995=2388\text{ unique events}.
\]

Đã nhận 2.350, nên cần **ít nhất 38 unique events bổ sung** để vượt ngưỡng SLO. Nhưng để Finance có 100% expected unique cần **đủ 50 events** (và sửa các lỗi khác).

SLO observed quarantine `≤0,5%` trên 2.350 assessed cho phép tối đa **11 quarantined events** (vì `0,005×2350=11,75`, integer bound `≤11`). Hiện có 25, nên cần **giảm ít nhất 14 affected events** để đạt ngưỡng đó **nếu mẫu số giữ nguyên**, nhưng Finance yêu cầu **0 unresolved quarantine**. Không dùng cách xóa raw lỗi để làm giảm numerator: phải sửa data/rule theo approval và replay có audit.

## 10. Các điều khoản cụ thể giữa bên nguồn và bên nhận

Một **A1 provider-input agreement** có thể có các điều:

| Mã điều khoản | Cam kết | Bằng chứng | Người chịu trách nhiệm |
|---|---|---|---|
| A1-ID | Business key `tenant+source+event_id`; retry same hash no-op; different hash conflict | Delivery logs, hash fingerprint, unique IDs | Source Owner + ingestion Custodian |
| A1-SCHEMA | Field names/types, semantic version, amount VND minor, UTC timestamps | Schema registry, validation results | Producer |
| A1-MANIFEST | Verified manifest expected count và partition inventory cho W0 | Source manifest ID, version, signoff | Source Owner |
| A1-COVERAGE | Receipt ≥99,5% by 10:16Z (example) | Unique raw vs manifest expected | Source Owner |
| A1-RULE | Source-invalid rate ≤0,5% trên assessed unique, với reason attribution rõ | Rule version, quarantine breakdown | Producer + Data Steward |
| A1-LATENCY | Source snapshot/manifest được xác minh trước cutoff | Source timestamps/transaction commit | Source Owner |
| A1-REPAIR | Breach tạo ticket, owner, ETA/communication, immutable correction IDs | Incident + backfill manifest | Producer |
| A1-CHANGE | Thay schema/schedule/identity phải có notice và version/effective date | Change request + consumer acknowledgments | Producer/Data Owner |

**A1-RULE là giới hạn chất lượng quan sát ở biên nhập**, không nên mặc định mọi quarantine đều do producer. Trong fixture, 15 INVALID_AMOUNT gắn nguồn, nhưng 10 UNKNOWN_MERCHANT_REFERENCE có thể bắt nguồn từ **reference dataset không cập nhật**. Hợp đồng cần cơ chế **attribution/triage**, tránh source bị phạt sai trách nhiệm hoặc bên nhận đổ hết lỗi cho nguồn.

### 10.1. Điều khoản sửa lỗi phải nói rõ cách sửa

“Cung cấp dữ liệu chính xác” chưa đủ. Viết cụ thể:

- Giữ raw immutable/lineage.
- Corrections có `source_event_version` hoặc event revision.
- Replay idempotent; không nhân đôi effects khi receiver đã ACK/commit.
- Cập nhật manifest/snapshot version có approval.
- Phân biệt **repair source**, **repair reference**, **revalidate rule** và **restate publication**.
- Consumer được thông báo nếu dữ liệu lịch sử thay đổi.

## 11. Các điều khoản giữa data product và Finance

Finance Settlement dùng dữ liệu để quyết toán nên contract ví dụ yêu cầu:

| Mã | Điều kiện | Hình thức |
|---|---|---|
| F1 | Verified source manifest và full `expected_unique=observed_unique` | **Hard gate** |
| F2 | `quarantined_unique=0` cho settlement scope | **Hard gate** |
| F3 | Tất cả raw đã được quyết định, không PENDING/UNKNOWN | Hard gate |
| F4 | Accepted→published fact keys, amount, currency exact | **Hard gate** |
| F5 | Không có payload ID/hash conflict, critical reference ambiguity | Hard gate |
| F6 | Không có cross-tenant/privacy/access violation | Không miễn |
| F7 | Publisher phát approved revision trước 10:20Z | Timeliness hard gate |
| F8 | Có manifest/rule/ref/consumer contract versions và audit | Evidence gate |

**Kết quả W0:** raw 2.350/2.400 và 25 quarantined ⇒ **FINANCE_NOT_READY / BLOCK**. Cho dù build candidate xong lúc 10:18, **không được phát Finance publication**; điều đó đồng thời là **consumer deadline breach** nếu tới 10:20 vẫn chưa đủ điều kiện.

**Tính đúng của 2.325 accepted facts không đủ để quyết toán 2.400 expected source events.**

## 12. Các điều khoản preview giữa data product và Ops

Ops Dashboard chỉ dùng để **quan sát vận hành**, không làm settlement. Có thể thỏa thuận **preview có giới hạn** như sau:

| Mã | Điều kiện | Ngưỡng/biện pháp |
|---|---|---|
| O1 | Manifest verified/closed | Có source evidence |
| O2 | Receipt coverage theo source expected | ≥97% |
| O3 | Observed quarantine rate | ≤2% |
| O4 | Usable coverage accepted/expected | ≥95% |
| O5 | Accepted→fact key/value/currency parity | **0 mismatches** |
| O6 | Mọi invalid/unknown reference chỉ ở quarantine, không hiển thị | Accepted-only enforced |
| O7 | Security/privacy/cross-tenant incidents | **0, không miễn** |
| O8 | Data Owner và Ops Consumer Owner duyệt cùng scope | **Hai approval hợp lệ** |
| O9 | Preview có source gap, excluded counts, as-of, owner, purpose | Disclosure bắt buộc |
| O10 | Hết hạn hoặc approval bị thu hồi | Dừng preview/cache |
| O11 | Không dùng cho Finance hoặc sổ kế toán | Purpose limitation |

Với fixture:

- `receipt=97.9167%≥97%`;
- `quarantine=1.0638%≤2%`;
- `accepted/expected=96.875%≥95%`;
- `fact parity=0`;
- nếu có approvals và security PASS → **OPS_READY_WITH_LIMITATIONS**.

**Ops preview là một ngoại lệ có kiểm soát cho use case**, không xóa breach A1 99,5%/0,5%; Source Owner vẫn phải sửa missing/quarantine, Finance tiếp tục BLOCK.

## 13. Tách nguồn chứng cứ, tình trạng đo và kết luận

Đừng lưu một cột `status=PASS` cho tất cả. Nên có:

```text
measurement_status:
  FINAL | PROVISIONAL | UNKNOWN | MISSING_MEASUREMENT

source_agreement_status:
  MET | BREACHED | NOT_DUE | UNKNOWN

technical_quality_status:
  VALIDATED | BLOCKED | UNKNOWN

consumer_readiness:
  READY | READY_WITH_LIMITATIONS | BLOCK | UNKNOWN

exception_status:
  ACTIVE | REVOKED | EXPIRED | NOT_APPLICABLE
```

Ví dụ:

```text
metric collector execution = PASS
manifest/evidence          = FINAL
A1 source coverage SLO      = BREACHED
A1 quarantine SLO           = BREACHED
accepted-to-fact parity     = PASS
FINANCE consumer readiness  = BLOCK
OPS consumer readiness      = READY_WITH_LIMITATIONS
  only while valid approvals and expiry
```

**Test PASS** có thể nghĩa là máy đo đã phát hiện lỗi chính xác. Một issue được phát hiện không phải bằng chứng test framework thất bại; việc phát hành phải dựa trên **quality outcome/contract**, không dựa trên mã exit của monitor.

### 13.1. Có điều kiện đo nào không xác định?

- Manifest thiếu/không verified: không biết denominator authoritative → `UNKNOWN_MANIFEST`.
- Expected=0, observed=0: không gán `0/0=100%`; nếu source xác minh được kỳ không có events thì `EMPTY_VALID`.
- Collector không chạy: `MISSING_MEASUREMENT`; không coi “không có alert” là PASS.
- Decision PENDING: error rate chỉ có thể ghi **assessed subset**, không được gắn FINAL cho toàn raw.
- Baseline/snapshot reference không tương thích: `NOT_COMPARABLE`, không tự lấy con số lịch sử để bảo đảm drift.
- Timestamp tương lai/clock skew: invalid observation, không clamp freshness âm thành 0.

## 14. Định nghĩa metric contract thật chặt

### 14.1. Source receipt coverage

```text
metric_id               source.receipt_coverage
metric_version          v1
scope                   T1 / ORDER_API / W0 / required partitions
grain                   tenant + source + event_id
numerator               distinct validated raw event identities
                        received by source cutoff
denominator             manifest verified expected unique
window_start/end        [10:00Z,10:10Z)
as_of                   10:16Z for on-time source score
late events             counted in eventual coverage, not
                        retroactively on-time score
threshold               >=0.995
zero denominator        EMPTY_VALID only with verified proof
missing manifest        UNKNOWN
source evidence          raw IDs, fingerprints, manifest snapshot
accountable             source-owner
```

**Không dùng data tới lúc 10:25 để đánh giá lại on-time receipt lúc 10:16** nếu không có immutable as-of history. Nếu late events đến sau deadline, tính thêm `eventual_receipt_coverage` nhưng giữ **breach as-of cutoff**.

### 14.2. Observed quarantine rate

```text
metric_id               dq.observed_quarantine_rate
metric_version          v1
numerator               distinct raw events in terminal QUARANTINED
denominator             distinct assessed raw events
required companion      assessment_coverage
                        = assessed/raw_unique
excluded                PENDING (must be disclosed)
source missing           not part of observed denominator
source_target            <=0.005 (A1 example)
ops_preview_limit       <=0.02 (O3 example)
severity                reason-specific overrides
```

**Nhiều violations có thể xảy ra trên cùng event**; numerator phải là `COUNT(DISTINCT affected_event_id)`, không cộng occurrence counts. Trong fixture primary reasons không chồng nhau để kiểm số dễ; thực tế cần bảng violation-event riêng.

### 14.3. Accepted-to-published parity

```text
metric_id         dq.accepted_published_parity
key               tenant+source+event_id+revision policy
comparison        symmetric key difference, per-key amount,
                  currency, status and approved reference
target            missing=0, extra=0, value_mismatch=0
measurement       final materialization snapshot
accountable       curated-provider/service owner
consumer hard     Finance and Ops both require PASS
```

Không chỉ kiểm tổng count và SUM. Một fact thiếu E123 và thừa E999 có thể giữ count bằng nhau; hai amounts sai ngược chiều có thể triệt tiêu tổng.

## 15. Mô hình thời gian và deadline

Thỏa thuận cần chỉ rõ **source cutoff**, **processing deadline**, **consumer publication deadline** và **as-of evidence**:

| Mốc fixture | UTC | Ý nghĩa |
|---|---|---|
| Cửa sổ event kết thúc | 10:10 | Event population W0 khép theo business time |
| Source cutoff | 10:16 | Kiểm source giao đúng hạn |
| Pipeline build xong | 10:18 | Accepted candidate hoàn tất; chưa suy Finance READY |
| Finance deadline | 10:20 | Nếu hard gates còn fail → breach và không publish |
| Data Owner ký Ops preview | 10:22 | Có quyền phê duyệt theo phạm vi |
| Ops Consumer Owner ký | 10:23 | Dual approval hoàn tất |
| Ops preview release | 10:24 | Chỉ accepted-only projection nếu gates PASS |
| Monitor as-of | 10:25 | Báo trạng thái và quyền tại thời điểm này |
| Preview expiry | 11:00 | `as_of≥expires_at` → không còn hiệu lực |

**Độ mới của event** không phải **độ trễ công bố**. Với snapshot 10:00–10:10, 10:18 build xong có thể đúng lịch dù `as_of−max(event_at)` là nhiều phút. Cần dùng **source schedule/cadence** và **business deadline**, không chỉ global freshness static.

### 15.1. Khi giao muộn mà cuối cùng đầy đủ

Nguồn phục hồi 50 events lúc 10:26:

- `on_time_receipt_coverage at 10:16` vẫn 97.9167%, **breach lịch sử giữ nguyên**.
- `eventual_receipt_coverage at 10:26` có thể đạt 100% **nếu đủ keys** và no conflicts.
- Finance vẫn phải revalidate **tất cả events**, 25 quarantined và fact parity trước khi cho phép settlement hoặc late restatement.
- Owner phải thông báo **tác động cutoff**; không sửa lịch sử `deadline_met=true`.

## 16. Những gì hai bên phải thống nhất trước khi ký

Một phiên thương lượng nên được tiến hành có thứ tự:

1. **Mục đích:** consumer cần dữ liệu cho quyết định nào; sai phạm có hậu quả gì?
2. **Phạm vi:** dataset/source, tenant, event grain, partitions, window, versions.
3. **Ý nghĩa business:** amount/unit, currency, refund/correction, entity identity, reference effective time.
4. **Nguồn sự thật:** manifest, ledger, external verified source, semantic owner.
5. **Population và mẫu số:** ai expected, khi nào chốt, trường hợp zero/missing.
6. **Thời gian:** source cadence, grace, holiday, source cutoff và consumer deadline.
7. **Các ngưỡng:** phân biệt hard gate, warning, target mềm, measured/unknown.
8. **Giám sát:** collector, as-of snapshots, metric versions, evidence, alerts và monitor-of-monitor.
9. **Phân quyền:** RACI/action, approval chain, exceptions không thể miễn, independent signoff.
10. **Breach workflow:** ACK, triage, owner, remediation/communication timeline, escalations.
11. **Correction:** retry, replay, restatement/revision, consumer ACK, audit/retention.
12. **Change control:** version/effective date, review, backtest, transition/rollback.
13. **Ký thỏa thuận:** Data Owner/Source Owner/Consumer Owner và Security/Legal khi được yêu cầu.
14. **Thử nghiệm chấp nhận:** samples, contract tests và failure cases trước khi ACTIVE.

### 16.1. Không thương lượng bằng một chỉ số trung bình

Một bên cung cấp đề nghị “DQ score ≥95/100” nhưng không nói cách tính. Bên sử dụng phải yêu cầu **bảng chỉ số nguyên tử + hard gates**. Ví dụ điểm completeness 99 có thể che một lỗi amount nghiêm trọng nếu average được weighted. Chỉ số tổng có thể hỗ trợ ưu tiên cải thiện, **không thay consumer readiness quyết toán**.

## 17. Phần mô tả thỏa thuận: tài liệu có thể ký, máy có thể kiểm

Một cấu trúc tài liệu/bản ghi thỏa thuận:

```yaml
agreement:
  id: ORDERS-T1-W0-FINANCE-v1
  layer: CURATED_TO_CONSUMER
  dataset: orders_curated
  semantic_version: v3
  provider_owner: orders-data-owner
  consumer: FINANCE_SETTLEMENT
  consumer_owner: finance-owner
  status: ACTIVE
  effective_from: 2026-12-01T00:00:00Z
  expiry: null
  authority:
    provider_approval_ref: approved-provider-v1
    consumer_approval_ref: approved-finance-v1
  population:
    tenant: T1
    source: ORDER_API
    event_types: [SALE_SUBMITTED]
    grain: tenant+source+event_id
    source_manifest_required: true
    partition_inventory_required: true
    window: "[start,end)"
  quality:
    require_full_source_unique: true
    require_zero_unresolved_quarantine: true
    require_accepted_fact_key_value_parity: true
    require_zero_security_violations: true
    require_verified_reference_version: true
    missing_measurement_policy: UNKNOWN_AND_NO_RELEASE
  timing:
    publication_due_utc: 2026-12-10T10:20:00Z
  change_management:
    notice_required: true
    approval_required: true
    versioned_backfill_and_restatement: true
  audit:
    metric_manifest_ref: restricted://dq/contracts/finance
    incident_owner: settlement-domain
```

**Machine-readable YAML chỉ là một phương tiện**. Bản đủ hiệu lực còn cần approval identity, enforcement, nghĩa vụ thông báo, xử lý tranh chấp và các quy chế liên quan. Không tự coi một file config không được duyệt là SLA pháp lý.

## 18. Chính sách ngoại lệ có điều kiện và thời hạn

Khi A1 không đạt, bên sử dụng **không mặc định** nhận dữ liệu. Exception cho Ops cần:

```text
exception_id           EX-W0-OPS-01
data_product           orders_curated
source_snapshot        source-W0-v1
consumer               OPS_DASHBOARD
purpose                operational-preview-only
projection             accepted-only / 2325 fact keys
limitations            missing50, quarantined25
not_allowed_for        FINANCE_SETTLEMENT
data_owner_approved_at 2026-12-10T10:22:00Z
ops_owner_approved_at  2026-12-10T10:23:00Z
effective_from         last_required_approval_at
expires_at             2026-12-10T11:00:00Z
security_gate          PASS
fact_parity_gate       PASS
revocation_state       ACTIVE
approval_evidence      restricted://approval/EX-W0-OPS-01
```

**Không dùng waiver để sửa metric đã đo.** A1 vẫn `BREACHED`, Finance vẫn `BLOCK`. Preview không chứa 25 quarantined; không được mô tả 2.325 accepted events là “toàn bộ đơn hàng trong kỳ”.

### 18.1. Điều kiện không thể miễn

Không bỏ qua:

- Cross-tenant disclosure/PII leak, unauthorized data access.
- Accepted→fact khác khóa/amount/currency trong projection cấp cho Ops.
- Manifest/hash/identity conflict chưa rõ nghĩa.
- Reference ambiguity làm nhân business events.
- Deadline/quy định bắt buộc của Finance nếu use case không có ngoại lệ hợp pháp.
- Quyền approval đã hết hạn, chưa được cấp hoặc thuộc sai consumer/snapshot.
- Các ràng buộc pháp lý/compliance ngoài quyền Data Owner.

**Một preview đã có waiver nhưng vi phạm security gate vẫn phải BLOCK.**

### 18.2. Hết hạn theo interval nửa mở

Waiver hiệu lực trong `[effective_from,expires_at)`. Tại **11:00:00Z**, nếu dữ liệu chưa đạt điều kiện dùng đầy đủ thì Ops **không còn** `READY_WITH_LIMITATIONS`. Cache, API token hoặc materialized view phải thực thi revocation/TTL; không chỉ thay màu dashboard.

## 19. Phân định breach, incident, waiver và sửa lỗi

```text
Observation
  ├── metric MEASURED_FINAL
  │     ├── within SLO → MET
  │     └── outside SLO → BREACHED
  │            ├── incident/ticket
  │            ├── severity and accountable owner
  │            ├── consumer impact evaluation
  │            └── repair / root cause / regression
  └── measurement UNKNOWN/MISSING
        └── monitor incident + no automatic READY

Breach remains recorded ─┐
                         ├── optional scoped preview waiver
                         └── eventual repair/new snapshot
                                  └── validation and restatement
```

- **Breach:** so chỉ số/condition đã đo với điều khoản có hiệu lực.
- **Incident:** quy trình xử lý, thông báo, triage root cause, owners/ETA.
- **Waiver:** quyền sử dụng **có hạn/phạm vi**, không xóa breach.
- **Remediation:** nguồn/reference/pipeline được sửa và dữ liệu revalidated có version.
- **Restatement:** một approved publication revision thay kết quả trước, có `supersedes` và consumer ACK.

### 19.1. Không cho phép “chạy lại rồi coi như đúng giờ”

Nếu deadline 10:16 bị vi phạm, một bản sửa lúc 11:05 có thể làm source coverage hiện tại 100%; chỉ số **eventual coverage** cải thiện, nhưng **on-time SLA breach vẫn tồn tại**. Việc báo cáo không được ghi đè historical `as_of` observation.

## 20. PostgreSQL 15+: dữ liệu thỏa thuận và bằng chứng

Các truy vấn sau chạy trên **database/schema thử nghiệm cô lập** với PostgreSQL 15+. Không chạy seed trên production. Chúng minh họa data governance, không thay validation engine, quyền duyệt thỏa thuận hay các quy trình xử lý pháp lý của tổ chức.

### 20.1. Bảng thỏa thuận có hiệu lực

```sql
CREATE TABLE dq_ag_contract (
    contract_id TEXT PRIMARY KEY,
    layer TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    consumer_id TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    source_or_publication_due TIMESTAMPTZ NOT NULL,
    receipt_min NUMERIC(8,6) NOT NULL,
    quarantine_max NUMERIC(8,6) NOT NULL,
    usable_min NUMERIC(8,6) NOT NULL,
    require_full_source BOOLEAN NOT NULL,
    require_zero_quarantine BOOLEAN NOT NULL,
    allow_limited_preview BOOLEAN NOT NULL,
    status TEXT NOT NULL,
    provider_approver TEXT NOT NULL,
    receiver_approver TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    CHECK (layer IN ('SOURCE_TO_PRODUCT','PRODUCT_TO_CONSUMER')),
    CHECK (status IN ('DRAFT','ACTIVE','SUPERSEDED','REVOKED')),
    CHECK (valid_to IS NULL OR valid_to>valid_from),
    CHECK (receipt_min BETWEEN 0 AND 1),
    CHECK (quarantine_max BETWEEN 0 AND 1),
    CHECK (usable_min BETWEEN 0 AND 1)
);
```

**Giới hạn:** `source_or_publication_due` là mốc **riêng cho batch W0** trong fixture, không phải cách lưu lịch định kỳ đầy đủ. Production cần schedule registry, calendar time zone, grace, effective versions và việc chốt hợp đồng đúng cửa sổ. `consumer_id='CURATED_PROVIDER'` ở layer đầu vào là một role/actor, không phải Finance/Ops.

### 20.2. Manifest, deliveries và decisions

```sql
CREATE TABLE dq_ag_manifest (
    source_snapshot_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    manifest_closed_at TIMESTAMPTZ NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    expected_unique BIGINT NOT NULL,
    expected_p0 BIGINT NOT NULL,
    expected_p1 BIGINT NOT NULL,
    evidence_ref TEXT NOT NULL,
    CHECK (window_end>window_start),
    CHECK (expected_unique>=0),
    CHECK (expected_p0>=0),
    CHECK (expected_p1>=0),
    CHECK (expected_unique=expected_p0+expected_p1)
);

CREATE TABLE dq_ag_delivery (
    source_snapshot_id TEXT NOT NULL
      REFERENCES dq_ag_manifest(source_snapshot_id),
    attempt_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    merchant_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (source_snapshot_id,attempt_id),
    CHECK (partition_id IN ('P0','P1'))
);

CREATE TABLE dq_ag_decision (
    source_snapshot_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    reason_code TEXT,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_snapshot_id,event_id),
    CHECK (disposition IN ('ACCEPTED','QUARANTINED')),
    CHECK (
      (disposition='ACCEPTED' AND reason_code IS NULL)
      OR
      (disposition='QUARANTINED' AND reason_code IS NOT NULL)
    )
);
```

Bảng deliveries giữ **attempts**, không tự xem một delivery là business event. Trong thực tế, namespace của `event_id` gồm tenant/source/correction version; fixture chỉ có một tenant/source nên khóa theo snapshot/event đủ minh họa.

### 20.3. Fact, exception và audit outcomes

```sql
CREATE TABLE dq_ag_fact (
    source_snapshot_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (source_snapshot_id,event_id),
    CHECK (publication_revision>0)
);

CREATE TABLE dq_ag_exception (
    exception_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    consumer_id TEXT NOT NULL,
    accepted_only BOOLEAN NOT NULL,
    limitations TEXT NOT NULL,
    data_owner_principal TEXT NOT NULL,
    consumer_owner_principal TEXT NOT NULL,
    data_owner_approved_at TIMESTAMPTZ NOT NULL,
    consumer_owner_approved_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    approval_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    CHECK (status IN ('ACTIVE','REVOKED','EXPIRED')),
    CHECK (
      expires_at>data_owner_approved_at
      AND expires_at>consumer_owner_approved_at
    )
);

CREATE TABLE dq_ag_metric_observation (
    observation_id TEXT PRIMARY KEY,
    contract_id TEXT NOT NULL
      REFERENCES dq_ag_contract(contract_id),
    source_snapshot_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    metric_version TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    as_of TIMESTAMPTZ NOT NULL,
    numerator NUMERIC(20,6),
    denominator NUMERIC(20,6),
    metric_value NUMERIC(20,10),
    measurement_status TEXT NOT NULL,
    evaluation_status TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    CHECK (
      measurement_status IN (
        'FINAL','PROVISIONAL','UNKNOWN',
        'MISSING_MEASUREMENT','EMPTY_VALID'
      )
    ),
    CHECK (
      evaluation_status IN (
        'MET','BREACHED','UNKNOWN','NOT_DUE'
      )
    )
);
```

Bảng observation là **ví dụ audit tối thiểu**. Production cần append-only revisions, source evidence hashes/lineage, RBAC/ABAC và snapshot isolation. Không ghi một value `0` cho metric thiếu denominator rồi gọi FINAL.

## 21. PostgreSQL: seed ba thỏa thuận riêng

### 21.1. A1 – Source→Curated provider

```sql
INSERT INTO dq_ag_contract VALUES (
    'A1-SOURCE-W0-v1','SOURCE_TO_PRODUCT',
    'orders_curated','T1','ORDER_API','CURATED_PROVIDER',
    'source-v1',
    '2026-12-01T00:00:00Z',NULL,
    '2026-12-10T10:16:00Z',
    0.995000,0.005000,0.000000,
    FALSE,FALSE,FALSE,
    'ACTIVE','u-source-owner','u-data-owner',
    'approval-a1-v1'
);
```

Đây là thỏa thuận về **giao dữ liệu đầu vào**: coverage≥99,5%, observed quarantine rate≤0,5% theo method đã phê duyệt. Điều khoản attribution và responsibility đối với reference errors phải được nêu ngoài ba ngưỡng số.

### 21.2. A2 – Finance quyết toán

```sql
INSERT INTO dq_ag_contract VALUES (
    'A2-FINANCE-W0-v1','PRODUCT_TO_CONSUMER',
    'orders_curated','T1','ORDER_API','FINANCE_SETTLEMENT',
    'finance-v1',
    '2026-12-01T00:00:00Z',NULL,
    '2026-12-10T10:20:00Z',
    1.000000,0.000000,1.000000,
    TRUE,TRUE,FALSE,
    'ACTIVE','u-data-owner','u-finance-owner',
    'approval-a2-finance-v1'
);
```

### 21.3. A2 – Ops preview có điều kiện

```sql
INSERT INTO dq_ag_contract VALUES (
    'A2-OPS-W0-v1','PRODUCT_TO_CONSUMER',
    'orders_curated','T1','ORDER_API','OPS_DASHBOARD',
    'ops-v1',
    '2026-12-01T00:00:00Z',NULL,
    '2026-12-10T10:30:00Z',
    0.970000,0.020000,0.950000,
    FALSE,FALSE,TRUE,
    'ACTIVE','u-data-owner','u-ops-owner',
    'approval-a2-ops-v1'
);
```

Các hợp đồng được seed trước khi dữ liệu W0 được đánh giá; **không chỉnh ngưỡng sau khi nhìn thấy kết quả** chỉ để khiến metric PASS. Thay ngưỡng cần **contract v2 có effective time, approval và transition policy**.

## 22. PostgreSQL: seed manifest và 2.350 unique events

### 22.1. Manifest được nguồn xác nhận

```sql
INSERT INTO dq_ag_manifest VALUES (
    'source-W0-v1','orders_curated','ORDER_API','T1',
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:10:00Z',
    '2026-12-10T10:16:00Z',
    TRUE,TRUE,2400,1200,1200,
    'restricted://manifest/source-W0-v1'
);
```

**Manifest expected 2.400** được coi đã xác minh trong fixture. Trong hệ thống thật phải xác thực **source-owned evidence**; nếu nguồn chỉ gửi một số 2.400 không có nguồn chứng thực, metric contract cần tình trạng UNKNOWN/ESTIMATED.

### 22.2. Tạo first deliveries cố định

```sql
INSERT INTO dq_ag_delivery (
    source_snapshot_id,attempt_id,event_id,
    partition_id,event_at,received_at,
    merchant_id,amount_minor,currency_code,
    payload_fingerprint
)
SELECT
    'source-W0-v1',
    'D' || LPAD(i::TEXT,4,'0'),
    'E' || LPAD(i::TEXT,4,'0'),
    CASE WHEN i<=1200 THEN 'P0' ELSE 'P1' END,
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
      + (i%600)*INTERVAL '1 second',
    TIMESTAMPTZ '2026-12-10T10:12:00Z'
      + (i%200)*INTERVAL '1 second',
    CASE WHEN i BETWEEN 2341 AND 2350
         THEN 'M_UNKNOWN' ELSE 'M_OK' END,
    CASE WHEN i BETWEEN 2326 AND 2340
         THEN -100 ELSE 20000 END,
    'VND',
    'fixture-hash-' || i::TEXT
FROM GENERATE_SERIES(1,2350) AS g(i);
```

Tạo 2.350 unique IDs `E0001..E2350`. Raw negative amount là **fixture invalid có chủ ý** (15 records cuối), không phải quy tắc chung về refunds.

### 22.3. Hai mươi retries giống payload

```sql
INSERT INTO dq_ag_delivery (
    source_snapshot_id,attempt_id,event_id,
    partition_id,event_at,received_at,
    merchant_id,amount_minor,currency_code,
    payload_fingerprint
)
SELECT
    source_snapshot_id,
    'R' || SUBSTRING(event_id FROM 2),
    event_id,partition_id,event_at,
    TIMESTAMPTZ '2026-12-10T10:15:40Z',
    merchant_id,amount_minor,currency_code,
    payload_fingerprint
FROM dq_ag_delivery
WHERE source_snapshot_id='source-W0-v1'
  AND attempt_id LIKE 'D%'
  AND SUBSTRING(event_id FROM 2)::INT<=20;
```

Kỳ vọng `2350+20=2370 delivery attempts`, chỉ **2.350 business event IDs**. Những nhãn `fixture-hash-*` là test fingerprints, **không phải SHA-256 của raw bytes**; production cần fingerprint thật và semantic conflict rules.

### 22.4. Ghi đúng 2.325 ACCEPTED và 25 QUARANTINED

```sql
INSERT INTO dq_ag_decision (
    source_snapshot_id,event_id,disposition,
    reason_code,rule_version,reference_version,
    evaluated_at
)
SELECT
    'source-W0-v1',
    'E' || LPAD(i::TEXT,4,'0'),
    CASE WHEN i<=2325
         THEN 'ACCEPTED'
         ELSE 'QUARANTINED' END,
    CASE
      WHEN i BETWEEN 2326 AND 2340
        THEN 'INVALID_AMOUNT'
      WHEN i BETWEEN 2341 AND 2350
        THEN 'UNKNOWN_MERCHANT_REFERENCE'
      ELSE NULL
    END,
    'order-rules-v4','merchant-ref-v2',
    '2026-12-10T10:17:00Z'::TIMESTAMPTZ
FROM GENERATE_SERIES(1,2350) AS g(i);
```

### 22.5. Materialize accepted-only fact candidate

```sql
WITH raw_unique AS (
    SELECT DISTINCT ON (source_snapshot_id,event_id)
        source_snapshot_id,event_id,amount_minor,
        currency_code
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
    ORDER BY source_snapshot_id,event_id,
             received_at,attempt_id
)
INSERT INTO dq_ag_fact (
    source_snapshot_id,event_id,amount_minor,
    currency_code,publication_revision
)
SELECT
    r.source_snapshot_id,r.event_id,r.amount_minor,
    r.currency_code,1
FROM raw_unique r
JOIN dq_ag_decision d
  ON d.source_snapshot_id=r.source_snapshot_id
 AND d.event_id=r.event_id
WHERE d.disposition='ACCEPTED';
```

**Điều kiện bắt buộc trước `DISTINCT ON` trong production:** kiểm cùng event ID có hashes/typed payload giống nhau, source snapshot bất biến, không có conflict; nếu không phải BLOCK/QUARANTINE identity conflict. Fixture đã giả định đúng; seed này không chứng minh pipeline ngoài đời thật đã xử lý đúng.

Bảng `dq_ag_fact` là **candidate đã vật hóa**, chưa đồng nghĩa Finance có quyền xem hay một revision đã được công bố. Publication phải qua readiness gate và giao dịch có audit/outbox.

### 22.6. Seed ngoại lệ Ops đã phê duyệt

```sql
INSERT INTO dq_ag_exception VALUES (
    'EX-W0-OPS-01','orders_curated',
    'source-W0-v1','OPS_DASHBOARD',
    TRUE,
    'Accepted-only; source gap 50; quarantine 25; '
      || 'not for settlement',
    'u-data-owner','u-ops-owner',
    '2026-12-10T10:22:00Z',
    '2026-12-10T10:23:00Z',
    '2026-12-10T11:00:00Z',
    'approval-ex-w0-ops-01',
    'ACTIVE'
);
```

Production phải xác thực approvers **thực sự còn authority** tại approval time, có separation of duties nếu policy yêu cầu, đúng scope/expiry và quyền truy cập. Một row trong database tự nó không phải chữ ký đáng tin.

## 23. SQL: kiểm attempts, unique identities và conflicts

```sql
WITH per_event AS (
    SELECT
      source_snapshot_id,event_id,
      COUNT(*) AS attempts,
      COUNT(DISTINCT payload_fingerprint)
        AS distinct_fingerprints,
      COUNT(DISTINCT (
        merchant_id,event_at,amount_minor,currency_code
      )) AS distinct_typed_payloads
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
    GROUP BY source_snapshot_id,event_id
)
SELECT
    COUNT(*) AS unique_events,
    SUM(attempts) AS delivery_attempts,
    SUM(attempts-1) AS extra_attempts,
    COUNT(*) FILTER (
      WHERE distinct_fingerprints>1
         OR distinct_typed_payloads>1
    ) AS conflicting_event_ids
FROM per_event;
```

Kỳ vọng:

```text
unique_events         = 2350
delivery_attempts     = 2370
extra_attempts        = 20
conflicting_event_ids = 0
```

**Không nhận `DISTINCT ON` là giải pháp mặc định cho same-ID/different-hash.** Nếu conflict>0 phải chuyển sang `BLOCK_PAYLOAD_CONFLICT`/quy trình source correction có version. Một event được giao lặp đúng hash là benign delivery retry; nếu hệ thống ghi business effect hai lần thì vẫn là lỗi **idempotency ở receiver**.

## 24. SQL: đối chiếu source manifest theo partition

```sql
WITH observed AS (
    SELECT
      source_snapshot_id,partition_id,
      COUNT(DISTINCT event_id) AS unique_events
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
    GROUP BY source_snapshot_id,partition_id
),
expected AS (
    SELECT source_snapshot_id,
        'P0'::TEXT AS partition_id,
        expected_p0 AS expected_unique
    FROM dq_ag_manifest
    WHERE source_snapshot_id='source-W0-v1'
    UNION ALL
    SELECT source_snapshot_id,
        'P1',expected_p1
    FROM dq_ag_manifest
    WHERE source_snapshot_id='source-W0-v1'
)
SELECT
  e.partition_id,e.expected_unique,
  COALESCE(o.unique_events,0) AS observed_unique,
  e.expected_unique-COALESCE(o.unique_events,0)
    AS missing_count,
  ROUND(
    COALESCE(o.unique_events,0)::NUMERIC
      / NULLIF(e.expected_unique,0),6
  ) AS receipt_coverage
FROM expected e
LEFT JOIN observed o
  ON o.source_snapshot_id=e.source_snapshot_id
 AND o.partition_id=e.partition_id
ORDER BY e.partition_id;
```

Expected P0 `1200/1200=1.000000`; P1 `1150/1200≈0.958333`. Có **50 missing count** trong P1.

**Lưu ý**: truy vấn này dựa trên P0/P1 trong manifest fixture; production phải đối soát `expected partition inventory↔manifest↔observed`, tránh partition bị thiếu cả manifest rồi biến mất khỏi mẫu số. Nếu expected=0, dùng status riêng, không coi `NULL coverage` là PASS.

### 24.1. Khi source contract dùng global, consumer dùng partition hard gate

Một source SLO 99,5% global sẽ breach trong fixture. Nếu producer có nhiều partition với mức quan trọng khác nhau, contract có thể yêu cầu **mọi partition ≥99,5%**, hoặc quy định critical partitions 100%. Phải ghi rõ; không lấy **trung bình các tỷ lệ partition không trọng số** làm global coverage.

## 25. SQL: đo source/provider breach với mẫu số đúng

```sql
WITH unique_raw AS (
    SELECT DISTINCT source_snapshot_id,event_id
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
),
decision_stats AS (
    SELECT
      COUNT(*) AS assessed,
      COUNT(*) FILTER (
        WHERE disposition='ACCEPTED'
      ) AS accepted,
      COUNT(*) FILTER (
        WHERE disposition='QUARANTINED'
      ) AS quarantined
    FROM dq_ag_decision
    WHERE source_snapshot_id='source-W0-v1'
),
raw_stats AS (
    SELECT COUNT(*) AS observed_unique FROM unique_raw
),
metrics AS (
    SELECT
      m.expected_unique,
      r.observed_unique,d.assessed,
      d.accepted,d.quarantined,
      r.observed_unique::NUMERIC
        / NULLIF(m.expected_unique,0) AS coverage,
      d.quarantined::NUMERIC
        / NULLIF(d.assessed,0) AS error_rate,
      d.accepted::NUMERIC
        / NULLIF(m.expected_unique,0) AS usable_rate,
      m.manifest_closed,m.manifest_verified
    FROM dq_ag_manifest m
    CROSS JOIN raw_stats r
    CROSS JOIN decision_stats d
    WHERE m.source_snapshot_id='source-W0-v1'
)
SELECT
    c.contract_id,
    c.receipt_min,c.quarantine_max,
    ROUND(k.coverage,6) AS receipt_coverage,
    ROUND(k.error_rate,6) AS error_rate,
    ROUND(k.usable_rate,6) AS usable_coverage,
    CASE
      WHEN NOT k.manifest_closed OR NOT k.manifest_verified
        THEN 'UNKNOWN_MANIFEST'
      WHEN k.expected_unique=0 OR k.assessed=0
        THEN 'NOT_MEASURABLE_DENOMINATOR'
      WHEN k.assessed<>k.observed_unique
        THEN 'UNKNOWN_DECISION_COVERAGE'
      WHEN k.coverage<c.receipt_min
         OR k.error_rate>c.quarantine_max
        THEN 'BREACHED'
      ELSE 'MET'
    END AS provider_slo_status
FROM dq_ag_contract c
CROSS JOIN metrics k
WHERE c.contract_id='A1-SOURCE-W0-v1'
  AND c.status='ACTIVE';
```

Kỳ vọng: receipt `0.979167`, quarantine `0.010638`, **BREACHED** với A1. Phép query dùng aggregate counts; **không đủ để thay key-level raw→decision audit**, vì hai tập keys khác nhau vẫn có thể trùng count. Hãy kết hợp `FULL OUTER JOIN` kiểm quyết định có đúng trên raw identities trước khi đánh dấu measured FINAL.

### 25.1. Ghi breach evidence

```text
contract_id = A1-SOURCE-W0-v1
window = W0
as_of = 10:16Z source cutoff
measurement_status = FINAL
source_receipt_coverage = 2350/2400 = 97.9167%
target = >=99.5%
breach = true
observed_quarantine_rate = 25/2350 = 1.0638%
target = <=0.5%
breach = true
affected partition = P1
reason attribution = pending per issue
source gap = 50 expected unique events
evidence = manifest + raw attempts + decision evidence
```

Đừng ghi **“50 invalid”**; 50 là nguồn chưa quan sát. Đừng ghi **“nhà cung cấp gây ra cả 25 lỗi”** khi 10 reference unknown có thể thuộc Reference Owner.

## 26. SQL: đối soát raw→decision và accepted→fact

### 26.1. Check raw key set vs decision key set

```sql
WITH raw_keys AS (
    SELECT DISTINCT event_id
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
),
decision_keys AS (
    SELECT event_id,disposition
    FROM dq_ag_decision
    WHERE source_snapshot_id='source-W0-v1'
)
SELECT
  CASE
    WHEN r.event_id IS NULL
      THEN 'DECISION_WITHOUT_RAW'
    WHEN d.event_id IS NULL
      THEN 'RAW_WITHOUT_DECISION'
    ELSE 'MATCH'
  END AS comparison,
  COUNT(*) AS event_count
FROM raw_keys r
FULL OUTER JOIN decision_keys d
  ON d.event_id=r.event_id
GROUP BY comparison
ORDER BY comparison;
```

Expected `MATCH=2350`, missing/extra=0. Dù decision coverage bằng 100% theo counts, phải kiểm keys để tránh **một missing event và một extra event triệt tiêu số lượng**.

### 26.2. Chênh lệch accepted→fact theo từng khóa và giá trị

```sql
WITH raw_unique AS (
  SELECT DISTINCT ON (source_snapshot_id,event_id)
      source_snapshot_id,event_id,
      amount_minor,currency_code
  FROM dq_ag_delivery
  WHERE source_snapshot_id='source-W0-v1'
  ORDER BY source_snapshot_id,event_id,received_at,attempt_id
),
accepted AS (
  SELECT r.event_id,r.amount_minor,r.currency_code
  FROM raw_unique r
  JOIN dq_ag_decision d
    ON d.source_snapshot_id=r.source_snapshot_id
   AND d.event_id=r.event_id
  WHERE d.disposition='ACCEPTED'
),
facts AS (
  SELECT event_id,amount_minor,currency_code
  FROM dq_ag_fact
  WHERE source_snapshot_id='source-W0-v1'
),
key_diff AS (
  SELECT
    COALESCE(a.event_id,f.event_id) AS event_id,
    CASE
      WHEN a.event_id IS NULL THEN 'EXTRA_FACT_KEY'
      WHEN f.event_id IS NULL THEN 'MISSING_FACT_KEY'
      WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
        OR a.currency_code IS DISTINCT FROM f.currency_code
        THEN 'VALUE_OR_CURRENCY_MISMATCH'
      ELSE 'MATCH'
    END AS result
  FROM accepted a FULL OUTER JOIN facts f
    ON f.event_id=a.event_id
)
SELECT result,COUNT(*) AS event_count
FROM key_diff
GROUP BY result
ORDER BY result;
```

Expected `MATCH=2325`, khác biệt **0**. Điều này hỗ trợ Ops accepted-only preview. Nó **không** làm Finance đủ 2.400 source events hay sửa 25 quarantined.

### 26.3. Accepted amount sum và currency

```sql
SELECT
    currency_code,
    COUNT(*) AS fact_events,
    SUM(amount_minor) AS fact_minor_total
FROM dq_ag_fact
WHERE source_snapshot_id='source-W0-v1'
GROUP BY currency_code
ORDER BY currency_code;
```

Expected `VND,2325,46500000`. Nếu thêm USD, không cộng VND+USD thành một số chung không có FX policy/version.

## 27. SQL: quyết định Finance và Ops từ cùng evidence

Cần kiểm **manifest verified, raw/decision/fact parity và conflicts** trước khi dựa trên bảng contract. Truy vấn sau minh họa evaluation **sau các preflight key/hash checks PASS** của mục 23 và 26. Production còn phải kiểm publication/security/source inventory/approval identity theo chính sách đã duyệt.

```sql
WITH p AS (
    SELECT TIMESTAMPTZ
      '2026-12-10T10:25:00Z' AS as_of
),
m AS (
    SELECT *
    FROM dq_ag_manifest
    WHERE source_snapshot_id='source-W0-v1'
),
raw AS (
    SELECT COUNT(DISTINCT event_id)::NUMERIC AS n
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
),
d AS (
    SELECT
      COUNT(*)::NUMERIC AS assessed,
      COUNT(*) FILTER (
        WHERE disposition='ACCEPTED'
      )::NUMERIC AS accepted,
      COUNT(*) FILTER (
        WHERE disposition='QUARANTINED'
      )::NUMERIC AS quarantined
    FROM dq_ag_decision
    WHERE source_snapshot_id='source-W0-v1'
),
f AS (
    SELECT COUNT(*)::NUMERIC AS accepted_fact_rows
    FROM dq_ag_fact
    WHERE source_snapshot_id='source-W0-v1'
)
SELECT
    c.consumer_id,
    ROUND(raw.n/NULLIF(m.expected_unique,0),6)
      AS source_coverage,
    ROUND(d.quarantined/NULLIF(d.assessed,0),6)
      AS observed_quarantine_rate,
    ROUND(d.accepted/NULLIF(m.expected_unique,0),6)
      AS usable_coverage,
    CASE
      WHEN NOT m.manifest_verified OR NOT m.manifest_closed
        THEN 'UNKNOWN_MANIFEST'
      WHEN m.expected_unique=0 OR d.assessed=0
        THEN 'UNKNOWN_DENOMINATOR'
      WHEN d.assessed<>raw.n
        THEN 'UNKNOWN_ASSESSMENT_COVERAGE'
      WHEN f.accepted_fact_rows<>d.accepted
        THEN 'BLOCK_FACT_COUNT_PARITY'
      WHEN c.require_full_source
       AND raw.n<>m.expected_unique
        THEN 'BLOCK_SOURCE_COVERAGE'
      WHEN c.require_zero_quarantine
       AND d.quarantined<>0
        THEN 'BLOCK_INVALID_EVENTS'
      WHEN raw.n/m.expected_unique>=c.receipt_min
       AND d.quarantined/d.assessed<=c.quarantine_max
       AND d.accepted/m.expected_unique>=c.usable_min
       AND NOT c.allow_limited_preview
       AND raw.n=m.expected_unique
       AND d.quarantined=0
        THEN 'READY_CANDIDATE'
      WHEN c.allow_limited_preview
       AND raw.n/m.expected_unique>=c.receipt_min
       AND d.quarantined/d.assessed<=c.quarantine_max
       AND d.accepted/m.expected_unique>=c.usable_min
       AND EXISTS (
         SELECT 1
         FROM dq_ag_exception x
         CROSS JOIN p
         WHERE x.dataset_id=c.dataset_id
           AND x.consumer_id=c.consumer_id
           AND x.source_snapshot_id=m.source_snapshot_id
           AND x.status='ACTIVE'
           AND x.accepted_only
           AND x.data_owner_principal=c.provider_approver
           AND x.consumer_owner_principal=c.receiver_approver
           AND x.data_owner_approved_at<=p.as_of
           AND x.consumer_owner_approved_at<=p.as_of
           AND p.as_of<x.expires_at
       )
        THEN 'READY_WITH_LIMITATIONS_CANDIDATE'
      ELSE 'BLOCK'
    END AS contract_data_gate
FROM dq_ag_contract c
JOIN m ON m.dataset_id=c.dataset_id
CROSS JOIN raw
CROSS JOIN d
CROSS JOIN f
CROSS JOIN p
WHERE c.layer='PRODUCT_TO_CONSUMER'
  AND c.status='ACTIVE'
  AND c.tenant_id='T1'
  AND c.valid_from<=p.as_of
  AND (c.valid_to IS NULL OR p.as_of<c.valid_to)
ORDER BY c.consumer_id;
```

Expected:

```text
FINANCE_SETTLEMENT
  coverage=0.979167, quarantine=0.010638,
  usable=0.968750 → BLOCK_SOURCE_COVERAGE

OPS_DASHBOARD
  coverage=0.979167, quarantine=0.010638,
  usable=0.968750 → READY_WITH_LIMITATIONS_CANDIDATE
```

**Hậu tố `_CANDIDATE` có chủ đích**: query chỉ là **một phần** của policy engine. Nó chưa bảo đảm identity hash không conflict, fact **key/value** parity, security/privacy, consumer ACL, producer/version authority, correct cutoff và actual publication. Ở production, **không cấp READY nếu bất kỳ required preflight nào UNKNOWN/FAIL**, dù query trên trả candidate.

### 27.1. Thử thời hạn waiver

Đổi `p.as_of` thành `2026-12-10T11:00:00Z` trong snapshot chưa sửa: điều kiện `as_of<expires_at` không còn đúng. Ops rơi về `BLOCK` nếu chưa đạt normal READY; không tự gia hạn.

### 27.2. Tách quality contract với authorization

Nếu contract Finance có `require_full_source=true`, query có thể BLOCK trước khi xem waiver; không có bản ghi Ops waiver nào hợp lệ với consumer Finance. Nếu source complete nhưng còn critical amount error, Finance vẫn BLOCK theo `require_zero_quarantine` và các hard-rule gates.

## 28. Java 17+: đánh giá evidence, contract và ngoại lệ

Đoạn Java dưới là **reference evaluator thuần bộ nhớ**. Dữ liệu số được cung cấp từ collector đã kiểm source snapshot; code tự tính ratio bằng `BigDecimal` và giữ các hard gates độc lập. Nó không làm signing, RBAC, đọc database hoặc publication. Trong production, những yêu cầu này phải được kiểm ở các thành phần có authority.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class QualityAgreementGate {
    static final MathContext MC = MathContext.DECIMAL64;

    record Evidence(
        String snapshotId,
        long expectedUnique,
        long observedUnique,
        long attempts,
        long acceptedUnique,
        long quarantinedUnique,
        long pendingUnique,
        long hashConflictIds,
        long factMissingKeys,
        long factExtraKeys,
        long factValueMismatches,
        long securityIncidents,
        boolean manifestClosed,
        boolean manifestVerified
    ) {}

    record Contract(
        String id,
        String consumerId,
        BigDecimal receiptMin,
        BigDecimal quarantineMax,
        BigDecimal usableMin,
        boolean requireFullSource,
        boolean requireZeroQuarantine,
        boolean allowLimitedPreview,
        Instant validFrom,
        Instant validTo
    ) {
        boolean effective(Instant t) {
            return !t.isBefore(validFrom)
                && (validTo==null || t.isBefore(validTo));
        }
    }

    record ExceptionGrant(
        String snapshotId,String consumerId,
        String dataOwnerApprover,
        String consumerOwnerApprover,
        Instant dataOwnerSigned,
        Instant consumerOwnerSigned,
        Instant expiresAt,
        boolean active,
        boolean acceptedOnly
    ) {
        boolean validAt(
            String snapshot, String consumer,
            Instant asOf
        ) {
            return active && acceptedOnly
                && snapshotId.equals(snapshot)
                && consumerId.equals(consumer)
                && !dataOwnerSigned.isAfter(asOf)
                && !consumerOwnerSigned.isAfter(asOf)
                && expiresAt.isAfter(asOf)
                && expiresAt.isAfter(dataOwnerSigned)
                && expiresAt.isAfter(consumerOwnerSigned)
                && !dataOwnerApprover.equals(
                    consumerOwnerApprover
                );
        }
    }

    record Finding(String code,String detail) {}

    record Decision(
        String status,
        BigDecimal receipt,
        BigDecimal quarantine,
        BigDecimal usable,
        List<Finding> findings
    ) {}

    static BigDecimal ratio(long n,long d) {
        if (n<0 || d<=0) {
            throw new IllegalArgumentException(
                "Invalid numerator/denominator"
            );
        }
        return BigDecimal.valueOf(n).divide(
            BigDecimal.valueOf(d),MC
        );
    }

    static Decision assess(
        Evidence e,Contract c,
        ExceptionGrant grant,Instant asOf
    ) {
        List<Finding> reasons=new ArrayList<>();

        if (!c.effective(asOf)) {
            return new Decision(
                "UNKNOWN_CONTRACT",
                null,null,null,
                List.of(new Finding(
                    "CONTRACT_NOT_EFFECTIVE",c.id()
                ))
            );
        }
        if (!e.manifestClosed()
                || !e.manifestVerified()) {
            return new Decision(
                "UNKNOWN",
                null,null,null,
                List.of(new Finding(
                    "UNVERIFIED_MANIFEST",e.snapshotId()
                ))
            );
        }
        if (e.expectedUnique()<0
                || e.observedUnique()<0
                || e.attempts()<0
                || e.acceptedUnique()<0
                || e.quarantinedUnique()<0
                || e.pendingUnique()<0
                || e.hashConflictIds()<0
                || e.factMissingKeys()<0
                || e.factExtraKeys()<0
                || e.factValueMismatches()<0
                || e.securityIncidents()<0) {
            return new Decision(
                "UNKNOWN",null,null,null,
                List.of(new Finding(
                    "INVALID_COUNTS","Negative count"
                ))
            );
        }

        // Empty population needs a separate approved policy.
        if (e.expectedUnique()==0
                || e.observedUnique()==0) {
            return new Decision(
                "UNKNOWN",null,null,null,
                List.of(new Finding(
                    "EMPTY_OR_UNKNOWN_DENOMINATOR",
                    "Needs verified EMPTY_VALID policy"
                ))
            );
        }

        long classified;
        try {
            classified=Math.addExact(
                Math.addExact(
                    e.acceptedUnique(),
                    e.quarantinedUnique()
                ),e.pendingUnique()
            );
        } catch (ArithmeticException ex) {
            return new Decision(
                "UNKNOWN",null,null,null,
                List.of(new Finding(
                    "COUNT_OVERFLOW","Invalid total"
                ))
            );
        }
        if (classified!=e.observedUnique()
                || e.pendingUnique()!=0
                || e.attempts()<e.observedUnique()) {
            return new Decision(
                "UNKNOWN",null,null,null,
                List.of(new Finding(
                    "INCOMPLETE_ASSESSMENT",
                    "Raw/decisions/attempts mismatch"
                ))
            );
        }

        BigDecimal receipt=ratio(
            e.observedUnique(),e.expectedUnique()
        );
        BigDecimal quarantine=ratio(
            e.quarantinedUnique(),classified
        );
        BigDecimal usable=ratio(
            e.acceptedUnique(),e.expectedUnique()
        );

        // Non-waivable controls.
        if (e.hashConflictIds()>0)
            reasons.add(new Finding(
                "HASH_CONFLICT","Event identity ambiguous"
            ));
        if (e.factMissingKeys()>0
                || e.factExtraKeys()>0
                || e.factValueMismatches()>0)
            reasons.add(new Finding(
                "FACT_PARITY",
                "Accepted key/value set not equal to fact"
            ));
        if (e.securityIncidents()>0)
            reasons.add(new Finding(
                "SECURITY","Cross-tenant/privacy incident"
            ));

        if (!reasons.isEmpty()) {
            return new Decision(
                "BLOCK",receipt,quarantine,usable,
                List.copyOf(reasons)
            );
        }

        boolean ratioPass=
            receipt.compareTo(c.receiptMin())>=0
            && quarantine.compareTo(c.quarantineMax())<=0
            && usable.compareTo(c.usableMin())>=0;

        boolean fullSource=
            e.expectedUnique()==e.observedUnique();
        boolean noQuarantine=e.quarantinedUnique()==0;

        if (!fullSource)
            reasons.add(new Finding(
                "SOURCE_GAP",
                "Expected-observed="+
                  (e.expectedUnique()-e.observedUnique())
            ));
        if (!noQuarantine)
            reasons.add(new Finding(
                "QUARANTINED",
                "Quarantined="+e.quarantinedUnique()
            ));

        // Full READY requires no missing/invalid events.
        if (ratioPass && fullSource && noQuarantine)
            return new Decision(
                "READY",receipt,quarantine,usable,
                List.of()
            );

        if (c.requireFullSource() && !fullSource
                || c.requireZeroQuarantine()
                    && !noQuarantine) {
            reasons.add(new Finding(
                "HARD_CONSUMER_GATE",
                "Full source / zero quarantine required"
            ));
            return new Decision(
                "BLOCK",receipt,quarantine,usable,
                List.copyOf(reasons)
            );
        }

        if (c.allowLimitedPreview()
                && ratioPass
                && grant!=null
                && grant.validAt(
                    e.snapshotId(),c.consumerId(),asOf
                )) {
            reasons.add(new Finding(
                "APPROVED_LIMITED_PREVIEW",
                "Accepted-only; cannot use for settlement"
            ));
            return new Decision(
                "READY_WITH_LIMITATIONS",
                receipt,quarantine,usable,
                List.copyOf(reasons)
            );
        }

        if (!ratioPass)
            reasons.add(new Finding(
                "CONTRACT_RATIO_BREACH",
                "One or more thresholds failed"
            ));
        else
            reasons.add(new Finding(
                "NO_VALID_EXCEPTION",
                "Limited preview requires approval"
            ));

        return new Decision(
            "BLOCK",receipt,quarantine,usable,
            List.copyOf(reasons)
        );
    }

    static void check(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Instant asOf=Instant.parse(
            "2026-12-10T10:25:00Z"
        );
        Instant from=Instant.parse(
            "2026-12-01T00:00:00Z"
        );

        Evidence w0=new Evidence(
            "source-W0-v1",
            2400,2350,2370,
            2325,25,0,
            0,0,0,0,0,
            true,true
        );

        Contract finance=new Contract(
            "A2-FINANCE-W0-v1",
            "FINANCE_SETTLEMENT",
            new BigDecimal("1.000"),
            new BigDecimal("0.000"),
            new BigDecimal("1.000"),
            true,true,false,from,null
        );

        Contract ops=new Contract(
            "A2-OPS-W0-v1",
            "OPS_DASHBOARD",
            new BigDecimal("0.970"),
            new BigDecimal("0.020"),
            new BigDecimal("0.950"),
            false,false,true,from,null
        );

        Contract source=new Contract(
            "A1-SOURCE-W0-v1",
            "CURATED_PROVIDER",
            new BigDecimal("0.995"),
            new BigDecimal("0.005"),
            BigDecimal.ZERO,
            false,false,false,from,null
        );

        ExceptionGrant approved=new ExceptionGrant(
            "source-W0-v1","OPS_DASHBOARD",
            "u-data-owner","u-ops-owner",
            Instant.parse("2026-12-10T10:22:00Z"),
            Instant.parse("2026-12-10T10:23:00Z"),
            Instant.parse("2026-12-10T11:00:00Z"),
            true,true
        );

        Decision sourceSlo=assess(
            w0,source,null,asOf
        );
        Decision f=assess(w0,finance,null,asOf);
        Decision o=assess(w0,ops,approved,asOf);

        check("BLOCK".equals(sourceSlo.status()),
            "A1 must be breached");
        check("BLOCK".equals(f.status()),
            "Finance needs 100% source, 0 quarantine");
        check(
            "READY_WITH_LIMITATIONS".equals(o.status()),
            "Ops approved accepted-only preview"
        );

        check(
            o.receipt().compareTo(
                new BigDecimal("0.979166"))>0,
            "Receipt must be ~97.9167%"
        );
        check(
            o.quarantine().compareTo(
                new BigDecimal("0.010638"))>=0,
            "Quarantine ~1.0638%"
        );
        check(
            o.usable().compareTo(
                new BigDecimal("0.96875"))==0,
            "Usable 96.875%"
        );

        Decision expired=assess(
            w0,ops,approved,
            Instant.parse("2026-12-10T11:00:00Z")
        );
        check("BLOCK".equals(expired.status()),
            "Preview expires at exact boundary");

        Evidence wrongFact=new Evidence(
            "source-W0-v1",
            2400,2350,2370,
            2325,25,0,
            0,1,0,0,0,
            true,true
        );
        check(
            "BLOCK".equals(
                assess(wrongFact,ops,approved,asOf)
                    .status()
            ),
            "Accepted fact key mismatch non-waivable"
        );

        Evidence unknownManifest=new Evidence(
            "source-W0-v1",
            2400,2350,2370,
            2325,25,0,
            0,0,0,0,0,
            true,false
        );
        check(
            "UNKNOWN".equals(
                assess(unknownManifest,ops,approved,asOf)
                    .status()
            ),
            "Unverified manifest cannot be READY"
        );

        Evidence securityBreach=new Evidence(
            "source-W0-v1",
            2400,2350,2370,
            2325,25,0,
            0,0,0,0,1,
            true,true
        );
        check(
            "BLOCK".equals(
                assess(securityBreach,ops,approved,asOf)
                    .status()
            ),
            "Security breach non-waivable"
        );

        System.out.println("A1: "+sourceSlo);
        System.out.println("Finance: "+f);
        System.out.println("Ops: "+o);
        System.out.println(
          "PASS: independent agreements and hard gates"
        );
    }
}
```

### 28.1. Ranh giới sử dụng Java evaluator

- Input evidence **giả định đã được collector độc lập xác minh**. Không dùng một snapshot do chính candidate pipeline tự sản xuất như authoritative oracle.
- `sourceSlo.status()==BLOCK` trong Java thể hiện **không đạt mức mục tiêu của hợp đồng A1**; bản ghi sự cố nên hiển thị **BREACHED** thay vì mặc định gọi đây là một consumer release decision. Production tách hai trường như mục 13.
- Method `assess` chưa kiểm **identity của approvers có quyền**, exact source cutoff, data product ACL/purpose, publication revision, reference metadata và consumer cache.
- Java trả `UNKNOWN` nếu expected=0/observed=0; production có thể có `EMPTY_VALID` nếu manifest xác minh và policy cho phép.
- Mã dùng `BigDecimal` để tránh sai ngưỡng do số thực binary; tiền cần dùng integer minor units/BigInteger hoặc decimal scale rõ, **không dùng double**.
- Grant có two distinct principal strings nhưng chưa chứng minh **separation of duties từ directory/trust identity**; phải xác minh thực.
- SQL/Java mẫu không chứng minh rằng một output thực đã được công bố đúng deadline hoặc consumer đã ACK. Chúng là **decision tests**, không phải toàn bộ publication workflow.
- Khi provider sửa source quá cutoff, giữ **on-time breach** rồi đánh giá revision mới; không viết đè observation lịch sử.

## 29. Giám sát liên tục các thỏa thuận đang có hiệu lực

Thỏa thuận chỉ hiệu quả khi metrics và alerts được đo **đúng lịch và đúng scope**.

| Chỉ số | Ý nghĩa | Người nhận |
|---|---|---|
| `on_time_receipt_coverage` | Giao đủ trong source cutoff | Source Owner |
| `eventual_receipt_coverage` | Giao đủ sau repair, không thay on-time history | Source/Steward |
| `manifest_verification_status` | Denominator có đáng tin không | Source Owner, Data Owner |
| `distinct_payload_conflicts` | Identity/correction vi phạm | Producer/Custodian |
| `assessment_coverage` | Raw đã có quyết định hay chưa | Steward/Custodian |
| `quarantine_rate_by_reason` | Lỗi được phân loại theo nguồn/ref | Source/Reference Owners |
| `missing_source_partition_count` | Partition không có manifest/data | Source Owner |
| `accepted_fact_key_diff` | Missing/extra facts | Curated Provider |
| `accepted_fact_value_diff` | Amount/currency sai | Curated Provider/Finance |
| `publication_deadline_breaches` | Consumer nhận trễ | Service + Consumer Owner |
| `active_waiver_count/age` | Ngoại lệ tạm kéo dài | Data Owner, Consumer Owner |
| `consumer_readiness_by_contract` | Finance khác Ops | Mỗi Consumer Owner |
| `metric_collector_health` | Monitoring có chạy đủ không | Platform |
| `incident_ack_latency` | Có người xử lý kịp không | Incident Owner |
| `repeat_breach_rate` | Sửa symptom hay root cause | Data Owner |
| `data_contract_change_lead_time` | Chuyển version có thông báo | Governance Steward |

### 29.1. Monitor the monitor

Nếu monitor dự kiến đo 12 windows/ngày nhưng chỉ thực hiện 9, một báo cáo “9/9 pass” che **3 missing measurements**. Cần:

\[
measurement\_coverage
=\frac{9}{12}=75\%.
\]

**Không có alert vì collector chết** không được dịch thành “mọi quality contract đạt”. Mỗi expected evaluation tick phải có measurement record hoặc trạng thái `MISSING_MEASUREMENT`, được leo thang với owner.

### 29.2. Alert routing theo điều khoản, không theo tên cột

Một lô có:

- missing source count 50 → **Source Owner**.
- 15 INVALID_AMOUNT → **Source Producer + domain SME**.
- 10 UNKNOWN_MERCHANT_REFERENCE → **Reference Owner**.
- fact mismatch 1 → **Curated Provider/Custodian**.
- Finance không được chốt → **Finance Consumer Owner** được thông báo ngay.

Bảng sự cố nên có **một incident ID** và sub-tasks theo root-cause owner; không tạo năm incident không liên hệ chỉ vì mỗi metric có một alert rule.

## 30. Xử lý vi phạm thỏa thuận: quy trình và trách nhiệm

Một quy trình tối thiểu:

1. **Phát hiện:** collector chụp đúng snapshot/as-of, metric definition, contract/version.
2. **Xác minh:** manifest/denominator, raw identity/hash, partitions, decision/fact parity, monitoring health.
3. **Phân loại:** source breach, reference issue, curated provider failure hay consumer misuse.
4. **Xác định tác động:** Finance cutoff, Ops preview, affected currencies/tenants/keys.
5. **Thông báo:** producer/provider/consumer owners đúng escalation list; không chỉ gửi email chung.
6. **Chặn nguy cơ:** không publish fact sai, không dùng Finance settlement khi source thiếu.
7. **Lập kế hoạch khắc phục:** owner, deadline, source/reference repair, replay mode, rollback.
8. **Đánh giá ngoại lệ:** chỉ Ops accepted-only nếu metrics/hard gates/duyệt hợp lệ; lưu risk.
9. **Thực hiện sửa:** source replay/repair, effective-dated reference fix, deterministic revalidation.
10. **Đối soát:** source manifest→raw unique→decision→fact→publication revision.
11. **Thông báo revision:** consumer ACK, cache invalidation, expiry handling.
12. **Kiểm chứng hồi phục:** on-time breach history giữ nguyên, eventual data quality đo mới.
13. **Đóng incident:** root cause, regression tests, evidence và consumer owner confirmation.
14. **Cải tiến thỏa thuận:** nếu mô hình kinh doanh thực sự đổi, lập change request; không sửa threshold âm thầm.

### 30.1. Breach không tự chuyển thành đã giải quyết sau waiver

`OPS_READY_WITH_LIMITATIONS` chỉ có nghĩa Ops **được dùng một phần**. Source breach vì thiếu 50 events và quarantine issues vẫn tồn tại. Phải giữ ticket và root-cause SLA cho đến khi có repair proof.

## 31. Thay đổi, phiên bản hóa và đàm phán lại

Một agreement có thể cần chỉnh khi:

- Source đổi cadence/holiday/cutoff.
- Thay grain của event, schema, currency units, reference lookup semantics.
- Tăng volume khiến baseline cũ không phù hợp.
- Consumer mở rộng use case từ Ops preview sang Finance reporting.
- SLO quá chặt tạo false alarms hoặc quá lỏng gây false negatives.
- Thay đổi bảo mật, pháp lý, quyền truy cập.
- Bổ sung partition/tenant mới hoặc chuyển Data Owner.
- Cần policy mới cho source late events, corrections hay CDC.

### 31.1. Thay đổi phải có thời điểm áp dụng

```text
change_request_id
old_contract_id/version
proposed_contract_id/version
reason and measured evidence
impacted data products, tenants, consumers
old/new metric definitions and thresholds
effective_from / backfill policy
data owner and consumer owner approvals
security review if applicable
migration, dry-run, rollback
notification/ACK, incident carry-over
monitoring after activation
```

Không sửa bản A1-v1 từ 99,5% thành 97% sau khi thấy 97,9167%, rồi báo source chưa từng vi phạm. Nếu business quyết định chính thức đổi target, tạo **A1-v2** effective date được phê duyệt và giữ **A1-v1 breach history**.

### 31.2. Backtest candidate policy trước rollout

Chạy hai phiên bản policy trên **cùng snapshot/as-of**:

- Có bao nhiêu breaches không còn báo?
- Những breaches đã gây thiệt hại liệu bị bỏ sót?
- Consumer critical SLA có thay đổi không?
- Có ngưỡng mới làm một tenant/partition xấu bị che?
- Có cần nguồn manifest/metric collector mới?
- Ownership và on-call routing đã cập nhật?

**Ít cảnh báo hơn** không nhất thiết là thỏa thuận tốt hơn; phải xem **false-negative cost và consumer impact**.

## 32. Ma trận kiểm thử thỏa thuận chất lượng

| ID | Điều kiện/fixture | Kết quả phải có |
|---|---|---|
| C01 | Verified expected 2400, raw 2350 | Receipt≈97.9167%, A1 BREACH |
| C02 | Attempts 2370, 20 identical retries | Raw unique2350, conflicts0 |
| C03 | Same ID, different payload hash | BLOCK_IDENTITY_CONFLICT |
| C04 | Manifest chưa verified | UNKNOWN_MANIFEST, không READY |
| C05 | Manifest expected0/raw0 verified | EMPTY_VALID theo policy, không 0/0 |
| C06 | Manifest expected>0/raw0 | BLOCK_MISSING_SOURCE |
| C07 | P0 full, P1 thiếu50 | Per-partition gap50, không bù P0 |
| C08 | Decision accepted2325/quarantine25 | Assessment coverage100% |
| C09 | 25/2350 quarantined | 1.0638%, A1 0.5% BREACH |
| C10 | 15 amount invalid, 10 reference unknown | Reason routing đúng owner |
| C11 | Raw2350 nhưng decisions 2349 | UNKNOWN_INCOMPLETE_ASSESSMENT |
| C12 | 25 violations trên 10 events | Event error rate theo 10 events, không25 |
| C13 | Accepted2325, fact2325, key/value đồng nhất | Fact parity PASS |
| C14 | Fact mất E0500, thừa E2300, count bằng | FULL OUTER diff FAIL |
| C15 | Fact sai amount/currency nhưng key count đúng | BLOCK_VALUE_PARITY |
| C16 | Finance coverage<100% | FINANCE BLOCK |
| C17 | Finance source full nhưng quarantine>0 | FINANCE BLOCK |
| C18 | Ops coverage>=97%, error<=2%, usable>=95% | Chỉ candidate; cần approvals/hard gates |
| C19 | Ops đủ dual approval, accepted-only, security0 | READY_WITH_LIMITATIONS |
| C20 | Ops thiếu một approver | BLOCK |
| C21 | Hai chữ ký cùng principal, policy đòi độc lập | BLOCK_APPROVAL_CONFLICT |
| C22 | Waiver consumer/snapshot khác | BLOCK_SCOPE |
| C23 | Waiver revoked trước expiry | BLOCK |
| C24 | As-of đúng expiresAt 11:00 | BLOCK/NO_WAIVER |
| C25 | Ops preview bao gồm quarantine records | BLOCK_PROJECTION |
| C26 | Security/PII incident>0 | BLOCK bất kể tỷ lệ |
| C27 | Source late repair sau cutoff | Eventual cải thiện, on-time breach giữ |
| C28 | Collector không chạy | MISSING_MEASUREMENT, không PASS |
| C29 | Rule metric denominator đổi mà không version | BLOCK_CONTRACT_CHANGE |
| C30 | Reference snapshot thay khi replay | NOT_COMPARABLE / new evaluation |
| C31 | Owner/approver mất quyền giữa hai bước | Revalidate authority at release |
| C32 | Ops cached preview sau expiry | Revoke/invalidate |
| C33 | Finance không được waiver nhưng có Ops waiver | Finance vẫn BLOCK |
| C34 | Source expected manifest count được tự điền raw | INVALID_EXPECTED_EVIDENCE |
| C35 | Zero hash conflicts nhưng same typed ID differs | BLOCK_TYPED_CONFLICT |
| C36 | Curated candidate hoàn tất 10:18 nhưng Finance BLOCK | No Finance publication |
| C37 | Ops approved 10:23, publish 10:24, due 10:30 | On-time Ops limited preview |
| C38 | Consumer nhận hai publication revisions | Supersedes/retraction; không cộng đôi |
| C39 | Source A1 threshold đổi sau incident | Audit old breach, new effective version |
| C40 | Source manifest thiếu một required partition | UNKNOWN_PARTITION_INVENTORY |
| C41 | Quarantine sửa 14 events, denom2350 không đổi | A1 quarantine target có thể đạt, Finance chưa READY |
| C42 | Source bổ sung 38 events đúng hạn theo giả định phản chứng | ≥99.5% source SLO, không đồng nghĩa 100% Finance |
| C43 | Report dùng current snapshot cho as-of lịch sử | Reject historical look-ahead |
| C44 | Ops metric đạt nhưng accepted fact mismatch | BLOCK hard gate |
| C45 | Lỗi chỉ xảy ra ở tenant khác | Không làm sai scope T1 agreement |

**Unit tests** xử lý tỷ lệ, mẫu số, boundary/expiry; **integration tests** kiểm manifest/key parity/source snapshots; **contract tests** kiểm nguồn và schema semantics; **end-to-end tests** kiểm approval→publication→ACL/TTL→consumer ACK. Mỗi test phải ghi **input, expected status, reason và evidence**, không chỉ “SQL không lỗi”.

## 33. Bài thực hành có đáp án

### 33.1. Bài tập A — Tính chất lượng nguồn theo manifest

Nguồn cam kết expected 2.400 unique, đã nhận 2.350, có thêm 20 attempts retry. SLO source receipt≥99,5%.

**Đáp án A:** Unique receipt `2350/2400≈97.9167%`, **BREACHED**. `2370/2400` sai vì attempt không phải unique business events. Source gap theo count=50.

### 33.2. Bài tập B — Đánh giá theo partition

P0 expected/observed `1200/1200`; P1 `1200/1150`.

**Đáp án B:** P0 100%; P1 `1150/1200≈95.8333%`. Global≈97.9167%. Nếu policy yêu cầu từng partition ≥99,5%, P1 vi phạm; P0 không bù được P1. Không suy danh sách event IDs còn thiếu nếu manifest không cung cấp.

### 33.3. Bài tập C — Ngưỡng source 99,5% yêu cầu thêm bao nhiêu?

Expected 2.400; raw 2.350. Cần bao nhiêu unique events để đạt target, và để Finance có đủ nguồn?

**Đáp án C:** Target 99,5% cần `ceil(2400×0.995)=2388` → thiếu **38** so với observed. Finance 100% cần **50** events, cộng các quality gates khác. Hai nhu cầu khác nhau.

### 33.4. Bài tập D — Error rate theo đúng mẫu số

Raw unique 2.350, accepted 2.325, quarantined 25, pending 0. Source max error 0,5%, Ops max 2%.

**Đáp án D:** `25/2350≈1.0638%` → **A1 BREACH**, nhưng dưới ngưỡng 2% của Ops preview. Decision coverage `(2325+25)/2350=100%`, không có nghĩa nguồn đầy đủ.

### 33.5. Bài tập E — Sửa bao nhiêu quarantine để đạt nguồn target?

Quarantine 25/2350; ngưỡng ≤0,5%; denominator giữ nguyên.

**Đáp án E:** Số quarantined tối đa là 11 (vì `0.005×2350=11.75`). Phải sửa **ít nhất 14** để còn 11 hoặc ít hơn. Không xóa raw hoặc giảm denominator giả. Finance vẫn cần **zero** unresolved quarantines.

### 33.6. Bài tập F — Accepted share và usable expected

Accepted 2.325, observed 2.350, expected 2.400.

**Đáp án F:** `accepted_share=2325/2350≈98.9362%`; `usable_vs_expected=2325/2400=96.875%`. Không gọi 98,9362% là source completeness.

### 33.7. Bài tập G — Số tiền fact projection

2.325 accepted events, mỗi event đúng 20.000 VND minor. Fact có đầy đủ và chính xác 2.325 keys.

**Đáp án G:** Total accepted/fact **46.500.000 VND**. Đây **không phải tổng authoritative của 2.400 expected**; thiếu 50 và 25 quarantine chưa thể kết luận có cùng amount.

### 33.8. Bài tập H — Vì sao Finance vẫn BLOCK?

Curated build đã hoàn tất 10:18 trước Finance deadline 10:20; accepted-fact diff=0.

**Đáp án H:** Build đúng giờ **không** nghĩa Finance ready. Source 2350/2400 và 25 quarantined vi phạm F1/F2; **Finance BLOCK/NOT_READY**, không publish settlement. Nếu 10:20 chưa đạt điều kiện, còn **consumer deadline breach**.

### 33.9. Bài tập I — Vì sao Ops có thể preview?

Ops threshold receipt≥97%, error≤2%, usable≥95%; fact parity0, no security issue, hai người duyệt đúng scope, expiry11:00.

**Đáp án I:** `receipt≈97.9167%`, `error≈1.0638%`, `usable=96.875%` đều trong dải. **READY_WITH_LIMITATIONS** chỉ cho accepted-only 2.325 keys, disclose 50 source missing/25 quarantined, không dùng settlement, chỉ trước expiry. A1 breach vẫn mở.

### 33.10. Bài tập J — Waiver hết hạn

Ops waiver có `expires_at=11:00:00Z`. Xét `10:59:59Z` và `11:00:00Z` khi source chưa sửa.

**Đáp án J:** Tại 10:59:59 có thể còn hiệu lực nếu không bị revoked và hard gates PASS; tại 11:00:00 **hết hạn** theo interval `[start,end)`, phải BLOCK preview mới/thu hồi cache. Không gia hạn bằng cách sửa row cũ thiếu audit.

### 33.11. Bài tập K — Một lỗi privacy nhỏ

Có một incident cross-tenant trong 2.350 events, còn mọi metric source khác gần target.

**Đáp án K:** BLOCK theo **non-waivable security gate**; không chia `1/2350` để kết luận rủi ro nhỏ có thể bỏ qua. Security Owner cần điều tra quyền truy cập, exposure và consumer impact.

### 33.12. Bài tập L — Thỏa thuận khi thiếu manifest

Raw có 2.350 unique nhưng manifest chưa đóng; source nói “khoảng 2.400”.

**Đáp án L:** Authoritative coverage **UNKNOWN_MANIFEST**, không gán 97,9167% như phép đo FINAL. Có thể hiển thị estimated volume signal riêng với confidence, nhưng không dùng để duyệt Finance/preview theo hợp đồng yêu cầu verified manifest.

### 33.13. Bài tập M — Quarantine do nhiều chủ sở hữu

15 `INVALID_AMOUNT` và 10 `UNKNOWN_MERCHANT_REFERENCE`.

**Đáp án M:** Source Producer/domain owner điều tra 15 events âm; Reference Data Owner điều tra 10 reference unknown; Data Steward triage/đo đúng unique count, Custodian hỗ trợ reprocess. Không tự khẳng định cả 25 đều là vi phạm do producer nếu reference source khác.

### 33.14. Bài tập N — COUNT bằng nhưng khóa sai

Accepted có 2.325 unique events. Fact cũng có 2.325 rows nhưng thiếu E0050 và thêm E2330 bị quarantined.

**Đáp án N:** `COUNT` bằng nhau nhưng **FULL OUTER KEY DIFF** cho 1 missing, 1 extra ⇒ **BLOCK_FACT_PARITY**, kể cả Ops đang có waiver. Không được dùng tổng tiền trùng tình cờ để PASS.

### 33.15. Bài tập O — Hợp đồng A1 được nới ngưỡng

Sau sự cố, producer đề xuất đổi A1 source coverage từ 99,5% sang 97%. Có thể ghi lại incident W0 thành `MET` không?

**Đáp án O:** **Không.** Cần A1-v2 với approvals, effective_from, đánh giá consumer impact và backtest; giữ W0 violation theo A1-v1. Đổi hợp đồng không tự sửa dữ liệu lịch sử hay consumer settlement.

### 33.16. Bài tập P — Giao muộn sau cutoff

Nguồn giao đủ 50 events còn thiếu lúc 10:26, deadline source 10:16, Finance 10:20.

**Đáp án P:** `eventual coverage` có thể 100% nếu keys hợp lệ, nhưng **on-time coverage 97.9167%** và deadline breaches vẫn có. Cần run/snapshot/revalidation mới và không được tự xóa SLA breach; Finance phải đánh giá lại 25 quarantined/accuracy/consumer revision.

### 33.17. Bài tập Q — 20 retries có xấu không?

Có 20 attempts giống ID/hash trong 2.370 delivery attempts, raw unique 2.350.

**Đáp án Q:** Retry attempts share `20/2370≈0.84388%`; bản thân at-least-once retry có thể bình thường. Nếu receiver idempotent, không tạo thêm unique facts. Cùng ID/hash **khác** hoặc sink nhân effects phải BLOCK và điều tra.

### 33.18. Bài tập R — Collector không chạy

Contract yêu cầu đo 12 windows/ngày nhưng collector chỉ có 9 observations, cả 9 đều MET.

**Đáp án R:** Measurement coverage `9/12=75%`. **Không báo 100% contracts đạt** khi 3 windows chưa có đo. Gắn `MISSING_MEASUREMENT`/UNKNOWN và mở incident monitor.

### 33.19. Bài tập S — Viết điều khoản có thể kiểm

Một team đề xuất “dữ liệu sẽ đầy đủ, chính xác, kịp thời; nếu có lỗi sẽ sửa nhanh”.

**Đáp án S:** Thiếu **dataset/tenant/source, grain, expected source authority, numerator/denominator, rule versions, target, deadline, as-of, severity, owner, evidence, escalation, fix/restate protocol, rights/approvals, effective dates**. Viết lại ví dụ `source.receipt_coverage≥0.995, at 10:16Z per W0, denominator verified manifest expected unique, raw IDs dedup, source owner responsible, breach creates incident+consumer notification`.

### 33.20. Bài tập T — Một người ký hai phía

Policy yêu cầu Data Owner và Ops Consumer Owner **độc lập**, nhưng cả hai fields trong waiver cùng principal.

**Đáp án T:** Không đáp ứng separation of duties dù có hai role labels. Cần approver/delegate độc lập được phép theo policy, xác minh directory identity và lưu evidence. Preview không được phát nếu approval chưa hợp lệ.

## 34. Runbook triển khai thỏa thuận W0

1. **Chốt subject:** `orders_curated/T1/ORDER_API/W0`, event identity và source inventory.
2. **Chọn nguồn expected:** verified manifest 2.400, P0/P1 mỗi 1.200.
3. **Chốt deadline:** source 10:16, Finance 10:20, Ops preview 10:30 UTC; timezone và lịch rõ.
4. **Chốt versions:** source schema, manifest, rule, reference, data product, contract.
5. **Định nghĩa metrics:** receipt/quarantine/accepted/usable, exact key/value parity, timestamp/finality.
6. **Cấp trách nhiệm:** Source Owner A cho giao nguồn; Data Owner A cho quality policy; Custodian triển khai; Consumer Owners ký từng use case.
7. **Thu thập evidence:** attempts 2.370, unique 2.350, quarantine reasons và accepted facts.
8. **Kiểm identity:** 20 retries identical, không có same-ID conflicting payload.
9. **Tính metrics:** receipt 97,9167%; quarantine 1,0638%; usable 96,875%; source gap 50.
10. **Đánh dấu A1 BREACHED**, giữ thresholds v1 và source cutoff evidence.
11. **Đối soát accepted→fact:** 2.325 keys, 46.500.000 VND, diff0.
12. **Chặn Finance** theo F1/F2 và ghi deadline impact.
13. **Ops yêu cầu preview:** so O1–O11, security gate và dual approvals.
14. **Cấp Ops accepted-only** sau approvals lúc 10:22/10:23, release 10:24, expiry 11:00.
15. **Công bố limitations** rõ 50 source missing/25 quarantined, as-of và cấm settlement.
16. **Mở sub-tasks:** source gap, invalid amount, reference unknown; xác định từng root owner.
17. **Sửa và replay có kiểm soát:** không ghi đè raw, dùng source/reference snapshots có version.
18. **Kiểm lại on-time vs eventual:** giữ breach cũ, capture observation mới, không backdate.
19. **Nếu source và rules đạt**, xem xét Finance readiness, publication revision và consumer ACK.
20. **Đóng incident/đánh giá lại hợp đồng:** root cause, regression, rate/trend, owner acknowledgments.

### 34.1. Biên bản kết quả minh họa

```text
Dataset          orders_curated / T1
Source snapshot  source-W0-v1
As-of            2026-12-10T10:25:00Z
Manifest         CLOSED / VERIFIED / 2400 expected
Raw unique       2350 (50 missing by count)
Attempts         2370 (20 benign retries)
Decision         2325 accepted + 25 quarantined
Rule reasons     15 invalid amount; 10 unknown merchant ref
Fact projection  2325 keys, 46500000 VND, key/value diff=0

A1 SOURCE_INPUT   BREACHED
  receipt 97.9167% < 99.5%
  quarantine 1.0638% > 0.5%

A2 FINANCE        BLOCK
  full-source and zero-quarantine hard gates fail
  no settlement publication

A2 OPS            READY_WITH_LIMITATIONS
  accepted-only projection
  approved by Data Owner and Ops Consumer Owner
  preview released at 10:24Z
  50 missing and 25 excluded explicitly disclosed
  expires at 11:00Z
  not valid for settlement

Owner follow-up:
  Source Owner       source gap, amount violations
  Reference Owner    unknown merchant references
  Data Steward       metric evidence, incident tracking
  Custodian          replay, parity, publication controls
  Consumer Owners    decision/impact/ACK
```

## 35. Những lỗi thiết kế phải tránh

| Sai lầm | Vì sao nguy hiểm | Cách đúng |
|---|---|---|
| Gọi một SLA “99% chất lượng” | Không có population/hard gates | Metric-by-metric contract |
| Dùng attempts làm unique events | Retry tăng giả completeness | Business identity + hash |
| Không xác minh source manifest | Expected tự tăng/giảm theo actual | Verified source denominator |
| Dùng accepted/raw để nói completeness | Che dữ liệu chưa tới | Receipt vs acceptance metrics |
| Gộp quarantined và source missing | Sai root cause/mẫu số | Hai tập độc lập |
| Đếm violations như unique errors | Rate có thể >100% | COUNT DISTINCT affected keys |
| Đo sau deadline rồi ghi PASS đúng giờ | Xóa SLA breach | Immutable as-of observations |
| Chỉ dùng global count | Partition P1 có thể mất | Per-partition inventory |
| Test execution PASS = Finance READY | Bỏ qua hard business conditions | Separate outcome/readiness |
| Một Data Owner ký mọi consumer readiness | Không hiểu use-case risk | Consumer Owner authority |
| Waiver không giới hạn purpose | Preview bị dùng settlement | Scope/purpose labels |
| Waiver không expiry | Lỗi tồn tại kéo dài | Time-limited revocable approval |
| Waiver ghi “cho qua 25 invalid” | Có thể hiển thị giá trị sai | Accepted-only projection |
| Cho waiver vượt security/ACL | Rò dữ liệu | Non-waivable common gates |
| Quên key/value parity | Count và tổng có thể bù sai | Full outer key/value diff |
| Không có source correction semantics | Replay tạo business duplicates | Idempotent revision protocol |
| Đổi threshold sau incident | Lịch sử bị làm đẹp | Versioned change control |
| Lấy baseline estimated làm authoritative | Kết luận thiếu N events sai | Label ESTIMATED vs VERIFIED |
| “Không có alert” vì collector chết | Missing monitoring windows | Monitor the monitor |
| Phân công source blame khi reference lỗi | Sai owner/remediation | Attribution triage |
| Quên consumer ACK/cache | Bản cũ còn được sử dụng | Revision/TTL/notification |
| Gọi preview là dữ liệu hoàn chỉnh | Business misuse | Explicit limitations |
| Cộng nhiều currencies thành tiền chung | Sai đơn vị | Per-currency reconciliation |
| Thay contract JSON/YAML không approval | Policy drift | Signoff/effective version |
| Có owner name nhưng không có authority | Quyết định không hợp lệ | Registry and active approval |
| “Đã sửa dữ liệu” = “SLA không vi phạm” | Mất audit | On-time vs eventual |
| Dùng production fact/outbox cho replay test | Gây tác động thật | Isolated sandbox, no side effects |

## 36. Ghi nhớ

**Thiết lập thỏa thuận chất lượng giữa bên cung cấp và bên sử dụng** là biến kỳ vọng nghiệp vụ thành **điều khoản có thể đo và có người chịu trách nhiệm**. Cần tách **thỏa thuận nguồn→data product** khỏi **thỏa thuận data product→consumer**, xác định **business grain, verified manifest, denominator, window/as-of, metric/rule/reference versions, source và publication deadlines, hard gates, incident/waiver/change process**.

Trong fixture, **nguồn expected 2.400, nhận 2.350 unique, có 20 retries, accepted 2.325 và quarantined 25**: receipt **97,9167%** vi phạm nguồn target **99,5%**; observed quarantine **1,0638%** vi phạm target **0,5%**; accepted/fact **2.325 keys, 46.500.000 VND, parity0**. **Finance BLOCK** vì thiếu 50 sự kiện nguồn và còn 25 lỗi; **Ops có thể READY_WITH_LIMITATIONS** theo `≥97% receipt, ≤2% quarantine, ≥95% usable`, dual approval, accepted-only, non-waivable gates và expiry. Waiver Ops **không xóa breach của nhà cung cấp**, không hợp lệ cho Finance và không được đổi observation lịch sử. Một thỏa thuận tốt khiến mọi bên biết **phải cung cấp gì, được dùng đến đâu, nhận bằng chứng nào, ai xử lý khi sai và khi nào được phép khôi phục sử dụng**.
