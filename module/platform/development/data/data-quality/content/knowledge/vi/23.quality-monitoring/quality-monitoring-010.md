# Liên kết cảnh báo với nguồn gốc và các hệ thống sử dụng dữ liệu

**Chương:** Giám sát chất lượng  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt

Một bảng dữ liệu thanh toán xuất hiện 120 khóa giao dịch thiếu so với manifest của ngân hàng. Hệ thống giám sát phát cảnh báo `DQ_KEYSET_INCOMPLETE`. Nếu thông báo chỉ gồm “có 120 dòng thiếu” thì người trực vẫn không biết: **nguồn nào thiếu, thiếu ở bước nào, báo cáo hoặc hệ thống nghiệp vụ nào đang sử dụng dữ liệu, có nên ngừng phát hành hay không và ai cần nhận cảnh báo ngay**.

Trong hệ thống dữ liệu thực, một sự cố có thể đi qua nhiều tầng: producer → file/broker → raw table → chuẩn hóa → join → curated table → materialized view → dashboard, API hoặc mô hình. Để quyết định đúng, ta phải liên kết ba loại bằng chứng:

1. **Chất lượng đã đo được:** rule, scope, snapshot, mẫu số, trạng thái đo và outcome.
2. **Nguồn gốc và đường đi dữ liệu (*provenance/lineage*):** dữ liệu đến từ nguồn nào, đã qua phiên bản transform/reference nào và các phụ thuộc có hiệu lực ở thời điểm nào.
3. **Hệ thống sử dụng dữ liệu (*downstream consumers*):** báo cáo, model, API, vận hành, hệ thống ra quyết định và chủ sở hữu nào có thể chịu ảnh hưởng.

Ví dụ, `settlement_daily` có thể phục vụ đối soát tài chính bắt buộc, trong khi `payment_exploration_dashboard` dùng dữ liệu tương tự cho thử nghiệm. Cùng một thiếu hụt dữ liệu có thể là **hard release gate** với nghiệp vụ đối soát nhưng chỉ là **cảnh báo minh bạch kèm giới hạn sử dụng** đối với một sản phẩm nghiên cứu, tùy chính sách được phê duyệt. Ngược lại, một cảnh báo trên source upstream **không tự chứng minh** mọi consumer downstream đều đã nhận dữ liệu sai: phải xem đường lineage, cửa sổ thời gian, phạm vi trường, snapshot được dùng, tình trạng refresh và quyền sử dụng.

Bài học này xây dựng cách giám sát theo tinh thần `DATA_QUALITY`: đánh giá **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, dùng data profiling và quy tắc chất lượng, xử lý bất thường/bản ghi lỗi, giám sát pipeline và viết kiểm soát thực hành bằng **PostgreSQL/SQL và Java 17+**.

**Phạm vi:** tất cả tên hệ thống, ID, ngày, con số, sơ đồ, schema và dữ liệu bên dưới là **giả lập dành cho học tập**; không phải mô tả hạ tầng hiện có. “Có cạnh lineage” là bằng chứng **phụ thuộc đã đăng ký**, không phải kết luận nguyên nhân. Các phần trình bày phân biệt rõ **dependency**, **potential impact**, **confirmed data exposure** và **confirmed consumer failure**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **data provenance, lineage, dependency, ownership, blast radius, root-cause hypothesis và consumer impact**.
2. Thiết kế mô hình đồ thị `asset/field/transform/consumer` có version, tenant/source scope, business period, as-of và mức tin cậy.
3. Liên kết một alert với phép đo cụ thể theo **asset, rule, dimension, snapshot, grain, cửa sổ và policy**.
4. Đi theo cạnh upstream để tìm **nguồn có khả năng liên quan**, không vội kết luận nguyên nhân khi chưa có evidence.
5. Đi downstream để xác định **consumer có thể ảnh hưởng**, lọc theo trường được dùng, thời gian refresh, contract, snapshot và intended usage.
6. Xây dựng **impact assessment** phân biệt đã phát hành, chưa phát hành, chưa kiểm được, chưa refresh và chịu chặn bởi release gate.
7. Phân tuyến cảnh báo đến data producer, pipeline owner, data steward, consumer owner, on-call và người quyết định phát hành.
8. Thiết kế alert fingerprint, dedup, grouping, correlation, escalation và lifecycle mà không làm biến mất cảnh báo độc lập.
9. Viết SQL để lưu asset/lineage/alert, truy vấn ancestors/descendants và kiểm graph coverage, stale metadata, chu trình, sources không có heartbeat.
10. Dùng Java 17+ để duyệt đồ thị lineage có giới hạn, giữ evidence path và ngăn kết luận “không ảnh hưởng” khi graph thiếu.
11. Áp dụng sáu chiều DQ vào incident runbook, quarantine/replay, versioned restatement, historical SLA và quyết định phát hành.
12. Thiết kế bảng điều khiển và kiểm thử production để giảm **mean time to detect, identify impacted consumers, notify và recover** mà không che `CHECK_ERROR/PENDING`.

## 1. Một cảnh báo DQ phải trả lời được câu hỏi nào?

### 1.1. Năm câu hỏi thực hành

| Câu hỏi | Bằng chứng cần có | Tránh kết luận sai |
| --- | --- | --- |
| **Điều gì xảy ra?** | Rule ID, dimension, expected/observed, threshold, grain, measurement state. | “120 lỗi” nhưng không biết là 120 receipts, keys hay orders. |
| **Xảy ra ở đâu và lúc nào?** | Asset, tenant/source, business period, event time, as-of, input/output snapshot. | Trộn hai phiên bản hoặc hai kỳ thời gian. |
| **Dữ liệu đến từ đâu?** | Upstream lineage path, manifest, transform/code version, reference snapshot. | Cạnh phụ thuộc bị hiểu thành nguyên nhân chắc chắn. |
| **Ai có thể chịu ảnh hưởng?** | Downstream consumers, field usage, materialization, refresh state, active snapshot, intended usage. | Gửi cảnh báo đến mọi consumer từng đăng ký dù chưa dùng dữ liệu lỗi. |
| **Cần làm gì, ai chịu trách nhiệm?** | Severity, critical usage, owner, on-call, release gate, runbook, SLA, privacy policy. | Alert “FYI” nhưng thực tế phải dừng settlement. |

Một bản ghi alert chỉ có `message` và `created_at` không đủ để điều tra có thể tái lập. Ngược lại, một alert payload chứa toàn bộ dữ liệu khách hàng không cần thiết và có thể làm lộ PII. Bằng chứng chi tiết nên nằm ở kho bảo vệ, được trỏ qua **opaque evidence reference**.

### 1.2. Phân biệt bốn mức phát biểu

~~~text
DEPENDENCY:
  Dashboard D có lineage path từ table T.

POTENTIALLY_IMPACTED:
  Cảnh báo trên T cùng field/scope/window có thể ảnh hưởng D.

EXPOSURE_CONFIRMED:
  D đã refresh/sử dụng đúng snapshot chứa dữ liệu bị lỗi.

BUSINESS_EFFECT_CONFIRMED:
  Có chứng cứ D phát hành chỉ số sai hoặc một quyết định
  nghiệp vụ đã dùng dữ liệu lỗi.
~~~

Không chuyển thẳng từ `DEPENDENCY` sang `BUSINESS_EFFECT_CONFIRMED`. Một dataset có thể đã bị chặn trước publish; dashboard có thể vẫn đọc snapshot cũ; hoặc rule FAIL nằm ở một trường mà consumer không dùng. Ngược lại, khi graph chưa đủ, **không được** kết luận “không consumer nào ảnh hưởng”; trạng thái đúng thường là **UNKNOWN_LINEAGE_COVERAGE**.

### 1.3. Mục tiêu giám sát không phải gửi nhiều thông báo hơn

Một hệ thống tốt giảm thời gian:

- Phát hiện đúng lỗi **với mẫu số đầy đủ**.
- Tìm được **đường nguồn–biến đổi–consumer** có thể kiểm.
- Nhóm những alert cùng incident mà không xóa finding độc lập.
- Đưa thông tin đúng cho người có thẩm quyền ra quyết định.
- Chặn phát hành khi nguồn hoặc phép đo bắt buộc chưa đáng tin.
- Tái kiểm sau sửa và xác định consumer nào cần **invalidate, refresh hoặc restatement**.

## 2. Từ quy tắc chất lượng đến ngữ cảnh nghiệp vụ

### 2.1. Một alert có ít nhất ba lớp dữ liệu

**Lớp measurement** mô tả cái đã đo:

~~~text
rule_id / rule_version / dimension
asset_id / field_path / business_key_grain
tenant_id / source_system / business_period
snapshot_id / evaluation_id / policy_version
expected_count / observed_count / denominator
measurement_state / outcome / severity
first_seen_at / evaluated_at / evidence_ref
~~~

**Lớp dependency** mô tả đường đi:

~~~text
producer/source -> raw -> normalized -> curated
transform_id/code_digest/reference_snapshot
edge_type / upstream_field / downstream_field
valid_from / valid_to / coverage_scope / lineage_version
edge_confidence / metadata_last_verified_at
~~~

**Lớp consumer** mô tả ảnh hưởng:

~~~text
consumer_id / consumer_type / owner / oncall
input_asset_id / consumed_fields / intended_usage
active_snapshot / last_refresh / last_successful_read
criticality / business_decision_deadline / SLA
permission_scope / impacted_state / notification_state
~~~

Nếu thiếu `source_manifest`, measurement **đầy đủ** có thể là UNKNOWN. Nếu thiếu graph registration, consumer impact là UNKNOWN. Nếu thiếu refresh evidence, exposure là POTENTIAL — không bịa thành CONFIRMED.

### 2.2. Chọn đúng đơn vị và số lượng

| Đơn vị | Ví dụ | Lỗi nếu nhầm |
| --- | --- | --- |
| Physical receipt | Kafka record, file row. | Retry tạo “nhiều payment” giả. |
| Logical event key | `(tenant,source,event_id)`. | Gộp hai tenants thành một. |
| Event revision | `(logical key,source revision)`. | Dùng revision cũ làm current. |
| Business operation | `(tenant,operation_type,operation_id)`. | Không phát hiện duplicate charge trên hai event IDs. |
| Alert instance | Một rule, scope, snapshot, evaluation. | Cùng lỗi chạy lại thành nhiều incidents. |
| Root-cause candidate | Một node/edge có bằng chứng liên quan. | Đếm candidate như đã xác minh nguyên nhân. |
| Consumer dependency | Một đường/cạnh, có thể nhiều paths. | Đếm một consumer nhiều lần vì nhiều đường. |
| Affected consumer | Một system/dashboard/model theo snapshot/scope. | Nhầm số consumers với số views/refresh jobs. |

Một **alert** có thể liên quan 20 consumers, và một **consumer** có thể có ba đường lineage đến cùng source. Dashboard phải đếm **distinct consumer IDs**, không cộng số đường duyệt graph làm số hệ thống bị lỗi.

### 2.3. Hợp đồng scope bắt buộc

Một correlation query chỉ đáng tin khi source và consumer có điều kiện phù hợp:

\[
C=(\mathrm{tenant}, \mathrm{source}, \mathrm{businessPeriod},
\mathrm{snapshot}, \mathrm{field}, \mathrm{usage}, \mathrm{policy}).
\]

Từng cạnh lineage phải nói nó áp dụng cho scope nào; phép nối có thể chỉ áp dụng source A, không phải source B. Nếu edge không có metadata tenant/source, đó là **coverage gap**, không mặc định áp hoặc loại bỏ tùy tiện.

## 3. Ví dụ xuyên suốt: nguồn thanh toán → dữ liệu phục vụ → consumer

Một tổ chức có quy trình giả lập:

~~~text
PAYMENT_GATEWAY_A   BANK_SETTLEMENT
        |                 |
        v                 v
raw_payment_events   raw_bank_entries
        |                 |
        v                 v
normalized_payments  normalized_bank
        |                 |
        +-----+-----------+
              |
              v
      reconciliation_job
              |
              v
       settlement_daily
          /    |     \
         v     v      v
 finance_report payment_api risk_feature_daily
                 |             |
                 v             v
           merchant_portal  risk_model
~~~

Giả định `settlement_daily` dùng cả nguồn gateway và ngân hàng, một business date, tenant `A` và hai manifests có thẩm quyền; cần đối soát theo **business operation mapping** chứ không so số receipts trực tiếp. Cùng một payment có thể có nhiều ledger entries; việc map phải được nghiệp vụ phê duyệt.

### 3.1. Sự cố nguồn: thiếu 120 bank operation IDs

~~~text
business_date = 2026-12-09
tenant = A
bank_expected_operation_ids = 1,000
bank_observed_distinct_operation_ids = 880
bank_manifest = COMPLETE (authoritative)
bank_keyset_missing = 120
bank_keyset_coverage = 88%

DQ rule = BANK_KEYSET_COMPLETE
measurement_state = COMPLETE
outcome = FAIL
source_snapshot = BANK-SNAP-09
candidate_output = SETTLEMENT-CANDIDATE-09-v2
~~~

Với manifest đầy đủ và keyset có authority, đây là confirmed completeness failure cho source bank trong scope đã chốt. **Không** suy ngay đã có 120 khoản thanh toán bị mất: bank operation ID và payment ID có thể khác grain; cần mapping.

### 3.2. Tình trạng của ba consumers

| Consumer | Quan hệ với dữ liệu | Tình trạng hiện tại | Đánh giá sơ bộ |
| --- | --- | --- | --- |
| `finance_report` | Đọc `settlement_daily` đã publish theo business date. | Vẫn ở snapshot `v1`, candidate `v2` chưa publish. | **POTENTIAL_DEPENDENCY**, chưa có bằng chứng đã xem v2. |
| `payment_api` | Chỉ trả `payment_status` từ bảng normalized gateway. | Không đọc bank/reconciliation field. | **NOT_IMPACTED_FOR_THIS_RULE** *nếu field-level lineage đủ và contract xác nhận*. |
| `risk_model` | Dùng feature `bank_match_ratio` từ settlement candidate khi batch train. | Training job đang chờ stage gate. | **BLOCKED_BEFORE_USE**, chưa confirmed model exposure. |

**Nếu** finance report đã refresh từ v2 trước khi gate phát hiện FAIL, cần điều tra `EXPOSURE_CONFIRMED`. **Nếu** báo cáo chưa refresh, vẫn có vấn đề **freshness** nếu phải dùng v2 đúng deadline: cùng lúc có thể **không bị lộ số liệu sai** nhưng **bị trễ dữ liệu**.

### 3.3. Hai giả thuyết nguyên nhân đối nghịch

**Giả thuyết H1 — Source bank bị thiếu**: manifest xác nhận expected 1.000 operations, raw bank chỉ có 880, không có 120 keys. Nếu raw ingestion đã đủ watermark/segments và verified hash, cần xác minh source delivery/manifest discrepancy.

**Giả thuyết H2 — Transform làm mất 120 keys**: raw bank có đủ 1.000, nhưng normalized có 880 sau một phép `INNER JOIN` hoặc filter không hợp lệ.

Alert trên `settlement_daily` có thể giống nhau trong H1 và H2, nhưng **owner và fix khác nhau**. Duyệt lineage cho danh sách nơi cần kiểm; so manifests và keysets ở từng hop để tìm **bước đầu tiên xuất hiện sai lệch có bằng chứng**. Không xem downstream alert như bằng chứng chắc rằng producer upstream gây lỗi.

## 4. Sáu chiều chất lượng quyết định cách đi theo lineage

| Chiều DQ | Dạng cảnh báo | Nút/đường cần kiểm | Consumer impact điển hình |
| --- | --- | --- | --- |
| **Đầy đủ** | Missing expected file, source key, mandatory field. | Source registry → manifest → ingestion → filtered output. | Báo cáo thiếu giao dịch, model ít dữ liệu. |
| **Hợp lệ** | Bad currency enum, JSON type, amount≤0 cho CAPTURE. | Producer schema → parser → normalization/quarantine. | API không parse, pipeline bỏ/hold record. |
| **Chính xác** | Amount sai so authoritative ledger. | Original transaction → FX/reference → transform → serving. | Báo cáo tài chính sai; quyết định tiền bạc không an toàn. |
| **Nhất quán** | Orphan customer, cross-source status conflict. | SCD reference/temporal join → dependent fields. | Dashboard có sai customer linkage. |
| **Duy nhất** | Duplicate logical event hoặc double business effect. | Retry/CDC/inbox/dedup/output sink/operation ledger. | Double count, khả năng double charge. |
| **Kịp thời** | Source ready sau deadline, stale feature refresh. | Source heartbeat → watermark → output ready → consumer refresh. | SLA bị trễ dù current dataset đã đủ sau backfill. |

### 4.1. Một alert có thể tác động nhiều chiều, nhưng không nhân số bản ghi sai

Một bank source thiếu hoàn toàn có thể gây **completeness = UNKNOWN/FAIL** tùy manifest, **timeliness = breach** khi vượt deadline, và **accuracy = chưa thể kiểm** do ledger không có. Đừng cộng ba findings thành “ba giao dịch lỗi” hoặc tự quy `CHECK_ERROR` thành dữ liệu sai.

### 4.2. Trạng thái phép đo khác trạng thái sản phẩm

~~~text
metric measurement:
  COMPLETE / PENDING / CHECK_ERROR / PARTIAL

DQ outcome:
  PASS / FAIL / UNKNOWN / NOT_APPLICABLE

consumer impact:
  NOT_A_DEPENDENCY / POTENTIAL / EXPOSED /
  BLOCKED_BEFORE_USE / UNKNOWN_COVERAGE

release:
  READY / HOLD / BLOCKED / SUPPRESSED / PUBLISHED
~~~

Một phép đo `FAIL` có thể khiến sản phẩm `BLOCKED_BEFORE_USE`; một phép đo `CHECK_ERROR` có thể khiến sản phẩm `HOLD` nhưng không xác nhận dữ liệu lỗi. Một nguồn có `COMPLETE_ZERO` thật phải có chứng cứ từ manifest; không suy “không có alert” là dữ liệu tốt.

## 5. Hiểu đúng provenance, lineage, dependency và impact

### 5.1. Data provenance: câu chuyện của một quan sát

**Provenance** mô tả một bản ghi/giá trị đã được tạo ra từ đâu, vào thời điểm nào và qua những phép xử lý nào. Một evidence chain hữu ích:

~~~text
source_manifest_id
physical_receipt_id (file path + row number
  hoặc topic/partition/offset)
tenant + source + business_event_id + revision
raw_payload_digest / schema_version
transform_build_digest + config/rule_policy_version
reference_snapshot_id + canonicalization_version
output_snapshot_id + output_business_key
validation_rule_id + evaluation_id
~~~

**Không** đồng nhất physical receipt với logical event: một event có thể được gửi lại; một business operation có thể sinh nhiều event revisions. Provenance của một output row có thể chứa **nhiều input records** do join/aggregate. Cần giới hạn evidence/PII và retention.

### 5.2. Data lineage: đồ thị quan hệ biến đổi

Một mô hình phổ biến coi **node** là source, dataset/table, field, transform/job, consumer và **edge** mô tả quan hệ:

| Edge type | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| `READS_FROM` | Job đọc một dataset. | Chưa chứng minh mọi field đều được dùng. |
| `PRODUCES` | Job ghi một asset/output. | Có thể có nhiều outputs; mỗi output có policy khác. |
| `DERIVES_FROM` | Field/dataset được tạo từ input khác. | Có thể là projection không bảo toàn 1:1. |
| `JOINS_WITH` | Phụ thuộc reference/customer dimension. | Đúng as-of và tenant/source scope. |
| `CONSUMED_BY` | Consumer có dependency với data asset. | Có thể chưa refresh/sử dụng snapshot lỗi. |
| `FILTERS` | Transform có thể loại records theo predicate. | Thiếu rows có thể là expected nếu filter đúng. |
| `AGGREGATES` | N inputs → một hoặc nhiều group outputs. | Count/multiplicity không bảo toàn tuyệt đối. |
| `REPLACES_VERSION` | Snapshot/field version mới thay version cũ. | Không xóa lineage/evidence lịch sử. |

Lineage là **đồ thị có hướng** có thể có nhiều nhánh. Dự án phức tạp thường có chu trình ở cấp workflow (feedback loops) hoặc metadata lỗi; cần bảo vệ traversal không vô hạn. Không mặc định DAG trong mọi trường hợp.

### 5.3. Dependency khác causality

Nếu `settlement_daily` phụ thuộc vào `normalized_bank` và `normalized_payments`, cảnh báo ở settlement tạo **hai upstream dependency candidates**. Chỉ sau khi kiểm đủ:

~~~text
manifest completeness
per-hop input/output keyset
transformation policy/filter
source/reference as-of
pipeline errors / quarantine reasons
actual observed missing keys
~~~

mới xác định bước nào tạo sai lệch đầu tiên. Lỗi có thể nằm **ngay tại node đang đo** (ví dụ output aggregate sai), không nhất thiết do upstream source. Trong báo cáo incident, dùng nhãn:

~~~text
candidate_cause
evidence_support_level
first_confirmed_bad_hop
confirmed_root_cause
uncertain_dependencies
~~~

để người xử lý không đọc nhầm **suy luận** thành **chứng cứ**.

### 5.4. Graph coverage và confidence

Không phải mọi hệ thống đều khai báo lineage đầy đủ. Một đường suy từ SQL parser, query logs hoặc khai báo thủ công có độ tin cậy khác một đường xác nhận qua runtime job manifests và output snapshot IDs.

| Coverage/evidence | Ví dụ | Cách dùng |
| --- | --- | --- |
| **Verified runtime lineage** | Job commit manifest ghi input/output snapshots, build digest. | Dùng để khoanh vùng với độ tin cậy cao, vẫn kiểm actual exposure. |
| **Verified contract lineage** | Producer/consumer hợp đồng có owner duyệt. | Dùng để đánh giá expected dependency và source scope. |
| **Discovered lineage** | Parser tĩnh đọc SQL job definition. | Gợi ý ảnh hưởng; kiểm dynamic SQL, UDF, branch. |
| **Inferred lineage** | Cùng tên cột hoặc query history không đầy đủ. | Không coi là verified; làm hypothesis. |
| **Unknown lineage** | Asset không có metadata hoặc metadata hết hạn. | Bật cảnh báo `LINEAGE_COVERAGE_GAP` và điều tra; không kết luận an toàn. |

Một đồ thị nhiều node nhưng quá hạn cập nhật không tự đáng tin hơn đồ thị nhỏ đã đối soát với runtime.

## 6. Thiết kế node, edge và consumer contract

### 6.1. Node identity phải ổn định và có version

Nên tách **logical asset ID** khỏi **physical deployment**:

~~~text
logical asset:
  dataset://settlement_daily

physical representation:
  postgres://warehouse/public/settlement_daily
  object://bucket/table/snapshot=S2

version:
  schema_version
  snapshot_id
  transformation_version
  environment (dev/stage/prod)
~~~

Không gộp table ở staging và production vì cùng tên `settlement_daily`; một alert staging không được paging tất cả consumers production nếu graph thiếu environment boundary.

### 6.2. Field-level lineage bổ sung bảng-level lineage

Giả sử cùng `normalized_payments`:

~~~text
field payment_status
  -> payment_api.status

field amount_minor + currency
  -> settlement_daily.net_amount
  -> finance_report.net_revenue

field bank_match_status
  -> risk_feature_daily.bank_match_ratio
  -> risk_model
~~~

Nếu lỗi chỉ ở `bank_match_status`, consumer `payment_api` dùng mỗi `payment_status` **có thể** không ảnh hưởng, **khi** query thực và field metadata đủ đáng tin. Nếu lineage mới có table-level, phải giữ `POTENTIAL_IMPACT` cho payment_api hoặc đánh dấu `UNKNOWN_FIELD_COVERAGE`, thay vì gạch khỏi danh sách theo suy đoán.

**Field path** có thể là:

~~~text
column: settlement_daily.bank_match_status
JSON path: raw_orders.items[*].price.amount
metric: finance_report.net_settlement_amount
feature: risk_feature_daily.bank_match_ratio
~~~

Với nested JSON, `items[*]` có thể đổi cardinality khi flatten; lineage field không tự đảm bảo uniqueness/parent-child consistency.

### 6.3. Edge phải có thời gian hiệu lực và phạm vi

Một edge metadata nên ghi:

~~~text
from_node / to_node / edge_type
from_field_path / to_field_path
tenant_scope / source_scope / environment
valid_from / valid_to (half-open interval)
code_digest / sql_version / reference_version
metadata_source / verified_at / verification_level
edge_id / graph_version / evidence_ref
~~~

Ví dụ trước 01/12 report đọc `settlement_daily_v1`; sau 01/12 report đổi sang `settlement_daily_v2`. Khi điều tra alert của ngày 15/11, không dùng graph “hiện tại” để kết luận report thời điểm đó đã đọc v2. Phải lưu graph history hoặc lấy **lineage as-of** phù hợp.

### 6.4. Consumer contract cần cả “có dùng” và “dùng khi nào”

| Metadata | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Consumer type | API, dashboard, model, extract, alerting rule. | Rủi ro/owner khác nhau. |
| Dataset/field dependency | `settlement_daily.net_amount`. | Lọc blast radius theo trường. |
| Refresh mode | On-demand, hourly, daily snapshot. | Chưa chắc đã xem candidate. |
| Active input snapshot | `SETTLEMENT-S1`. | Xác nhận exposure, chống suy từ logical lineage. |
| Last successful refresh | `2026-12-10T06:00+07`. | Đánh giá timeliness và stale result. |
| Intended usage | Financial settlement, exploratory analytics. | Mức độ critical khác nhau. |
| Consumer deadline/SLO | `08:00+07` cho report. | Cùng dữ liệu cũ có thể trễ nghiệp vụ. |
| Owner/on-call | Steward, finance reporting team. | Điều hướng đúng người. |
| Permission/consent | Usage allowed / suppressed. | Chất lượng tốt chưa chắc được dùng. |
| Evidence/access | Secure run/event refs. | Hỗ trợ xác minh không lộ dữ liệu nhạy cảm. |

**Contract registration** không chứng minh consumer đang chạy: phải kết hợp observed query/job runs và publish manifests. Một consumer chưa khai báo vẫn có thể tồn tại trong logs; đó là **UNKNOWN_CONSUMER_DISCOVERY_GAP** cần giám sát.

## 7. Sơ đồ giám sát gắn source, lineage và consumers

~~~mermaid
flowchart TD
    R[Expected source registry + manifests] --> V[Input completeness checks]
    S[Raw + transform + reference snapshots] --> V
    V --> A[DQ observations + rule verdicts]
    L[Versioned lineage graph] --> C[Alert correlation + impact traversal]
    U[Consumer contracts + usage/refresh evidence] --> C
    A --> C
    C --> D{Enough evidence for severity and scope?}
    D -->|Confirmed violation| E[Incident + verified findings]
    D -->|CHECK_ERROR / graph gap| F[Hold + coverage uncertainty]
    D -->|Potential impact| G[Consumer impact assessment]
    E --> G
    F --> G
    G --> H[Route to source, pipeline, consumer owners]
    H --> I{Business and governance release gate}
    I -->|Block| J[Keep last-known-good / quarantine / repair]
    I -->|May publish| K[Atomic promotion + notification]
    J --> M[Reprocess/revalidate with new versions]
    M --> A
    K --> N[Monitor consumer refresh and exposure]
    N --> C
~~~

Ở đây **đồ thị** cung cấp candidates/phụ thuộc, **manifest** cung cấp source readiness, **DQ observations** chứng minh lỗi ở từng phép đo, còn **consumer usage** cung cấp exposure. Không có lớp nào riêng lẻ đủ bảo đảm “toàn bộ downstream an toàn”.

## 8. Thiết kế cảnh báo có thể liên kết xuyên tầng

### 8.1. Alert envelope khuyến nghị

~~~json
{
  "alertId": "ALERT-20261210-BANK-001",
  "alertFingerprint": "dq:v3:bank-keyset:A:2026-12-09:BANK-SNAP-09",
  "ruleId": "BANK_KEYSET_COMPLETE",
  "ruleVersion": "3",
  "dimension": "COMPLETENESS",
  "assetId": "normalized_bank",
  "fieldPath": null,
  "tenantId": "A",
  "sourceSystem": "BANK_SETTLEMENT",
  "businessDate": "2026-12-09",
  "businessGrain": "(tenant,bank_operation_id)",
  "sourceManifestId": "BANK-MANIFEST-09",
  "inputSnapshotId": "BANK-SNAP-09",
  "outputSnapshotId": "BANK-NORMALIZED-09",
  "policyVersion": "DQ-POLICY-v3",
  "evaluationId": "EVAL-BANK-09-02",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "expectedKeys": 1000,
  "observedDistinctKeys": 880,
  "missingKeys": 120,
  "lineageGraphVersion": "LINEAGE-2026-12-10-v1",
  "impactState": "POTENTIAL_IMPACT",
  "causeState": "NOT_YET_CONFIRMED",
  "evidenceRef": "secure-ref:evidence/bank-keyset-09",
  "detectedAt": "2026-12-10T01:10:00Z"
}
~~~

**Lưu ý:** `alertFingerprint` được ghi dạng dễ đọc để minh họa; production có thể lưu stable hash/versioned key nhằm tránh dài và lộ thông tin. Không chứa PII hoặc raw financial payload. Trạng thái `causeState` chưa xác nhận là **bắt buộc trung thực**, dù alert numeric đã FAIL rõ.

### 8.2. Fingerprint, group key và incident ID không phải một

- **Alert instance ID:** một phát hiện cụ thể, gắn evaluation/snapshot.
- **Fingerprint:** nhận ra cùng một rule/scope/snapshot qua retries; không nhân alert vì checker chạy lại.
- **Group key:** tập hợp các alerts có khả năng cùng incident, ví dụ cùng source/period/lineage path. Có thể thay đổi theo correlation.
- **Incident ID:** ticket vận hành với owner, timeline, decisions, remediation, xác nhận/loại bỏ hypotheses.

Một incident có thể chứa 30 alerts tương quan từ nhiều downstream tables, nhưng phải giữ **30 rule evaluations** với evidence để audit. Ngược lại, hai incidents ở hai tenants không nên bị gộp chỉ vì cùng `rule_id`.

### 8.3. Khi nào nên mở lại một incident?

Ví dụ:

~~~text
Evaluation E1:
  bank source snapshot S1
  missing 120 IDs -> incident I1

Evaluation E2:
  same S1, checker replay
  missing 120 IDs -> update I1, no duplicate page

Evaluation E3:
  source correction snapshot S2
  missing 20 IDs -> new measurement under I1

Evaluation E4:
  following business date, separate S3
  missing 80 IDs -> separate scope/incident unless
  verified same continuing upstream outage
~~~

Một rule FAIL lặp lại không tự là hai independent source incidents. Nhưng cũng không tự đóng I1 chỉ vì một **optional checker đã dừng chạy**, làm không còn alert mới.

## 9. Từ alert đến upstream: suy luận nguồn có kiểm chứng

### 9.1. Tìm ancestors không phải tìm “thủ phạm”

Với đồ thị cạnh `upstream → downstream`, đi ngược từ asset bị cảnh báo qua các cạnh để tìm:

~~~text
alert asset
  <- transformation inputs
  <- reference/lookup inputs
  <- raw datasets
  <- source producers / manifests
~~~

Kết quả là **tập các dependencies có đường đi** trong graph as-of. Để tìm nguyên nhân, đi thêm một bước **đối soát tại từng ranh giới**:

| Hop | Kiểm tra | Nếu đã sai ở upstream | Nếu đúng upstream nhưng sai downstream |
| --- | --- | --- | --- |
| Producer → raw | Manifest, checksums, expected keyset, ingestion gap. | Source/delivery hypothesis tăng độ tin cậy. | Ingest/parser/capture hypothesis. |
| Raw → normalized | Per-key mapping, rule predicate, quarantine coverage. | Lỗi upstream được mang qua, có thể bị filter đúng. | Transform/canonicalization likely. |
| Normalized → joined | Parent/reference cardinality, as-of, keyset. | Data problem upstream có thể vẫn được chặn. | Join fanout, orphan handling, wrong reference. |
| Joined → aggregate | Grouping keys, currency unit, sums, revisions. | Lỗi có thể truyền xuống aggregate. | Aggregate/rounding/partition logic. |
| Aggregate → serving | Promotion manifest, active snapshot, view query. | Candidate có thể lỗi nhưng chưa publish. | Serving pointer/view/refresh issue. |

**Từ “likely” luôn cần evidence.** Không tự chọn node upstream xa nhất làm root cause vì mọi consumer đều có đường từ nguồn ấy.

### 9.2. “Bước đầu tiên sai” cần biết expected ở mỗi bước

Giả sử bank source manifest là 1.000 keys:

~~~text
source manifest expects:         1000 distinct bank IDs
raw_bank snapshot:              1000
normalized_bank snapshot:        880
settlement candidate:            880 mapped IDs
~~~

Trong scope có mapping 1:1 và không có authorized exclusions, **raw→normalized** là hop đầu tiên confirmed missing. Khả năng cao lỗi nằm ở filter/parser/transform, **không phải bank không gửi đủ**. Nhưng nếu 120 records được quarantine hợp lệ theo policy, curated 880 **có thể đúng**, còn usable coverage dưới threshold; cần xem quarantine decisions thay vì kết luận transform làm mất.

Ngược lại:

~~~text
source manifest expects:         1000
raw_bank snapshot:               880
normalized_bank snapshot:        880
~~~

Không thể quy hoàn toàn cho bank producer khi chưa xem file manifest delivery, skipped partitions, ingest offsets và source transport logs. Có thể producer đã gửi đủ mà ingestion bỏ mất.

### 9.3. Root cause có thể liên quan nhiều nguồn

Một discrepancy sau join có thể do cả:

- Source payment corrections đến muộn.
- Bank ledger source chưa final.
- Customer reference SCD có overlapping valid intervals.
- Code mới đổi conversion rounding.

Không ép mọi incident thành **một** source cause nếu evidence chỉ xác nhận multi-factor. Một **root-cause hypothesis graph** có thể gắn confidence/evidence riêng từng cạnh; tuyệt đối không tính confidence bằng cách cộng số hops thành “xác suất lỗi”.

### 9.4. Chọn graph tại thời điểm alert

Lineage edge `bank→settlement` có thể được thêm ngày 10/12 sau một deploy mới. Cảnh báo đánh giá cho output snapshot dựng ngày 09/12 cần biết **build/version thực dùng**, không chỉ thời gian event. Ghi hai mốc:

~~~text
data_business_as_of
transformation_executed_at
graph_valid_as_of
graph_metadata_observed_at
~~~

Nếu graph as-of không xác định được, báo `LINEAGE_VERSION_UNKNOWN` và mở rộng nhóm consumer được cảnh báo tạm thời khi rủi ro cao; không tự coi graph hiện tại là lịch sử đúng.

## 10. Từ alert đến downstream: blast radius có giới hạn

### 10.1. Quy tắc cơ bản

Xuất phát từ node đang FAIL, đi theo `upstream → downstream` để tạo tập **candidate consumers**. Sau đó lọc từng đường:

1. Cạnh có tồn tại và **hiệu lực** đối với transform/snapshot/version liên quan.
2. Không vượt nhầm **environment, tenant/source, permission boundary**.
3. **Field/metric dependency** của consumer có giao với trường bị ảnh hưởng, nếu có lineage đáng tin.
4. Business period/window có overlap; không gán lỗi hôm nay sang dashboard tháng trước đang đóng băng.
5. Consumer thực **active snapshot** nào; output lỗi đã publish/chưa publish?
6. Refresh/read evidence có xác nhận consumer đã sử dụng affected snapshot không?
7. Có suppression/filter/corrective rule chặn lỗi giữa các hops không?
8. Nếu metadata thiếu, gán **UNKNOWN_COVERAGE**, không mặc định `NOT_IMPACTED`.

Đường reachable là **điều kiện gợi ý**, không là kết luận đã phơi nhiễm.

### 10.2. Bảng trạng thái ảnh hưởng hữu ích

| Impact state | Điều kiện | Hành động |
| --- | --- | --- |
| `NOT_A_DEPENDENCY` | Verified graph và scope xác nhận không có đường liên quan. | Không gửi page cho consumer ấy; lưu evidence. |
| `POTENTIAL_DEPENDENCY` | Có lineage path nhưng chưa biết snapshot đã dùng. | Gửi context/owner khi critical, kiểm refresh logs. |
| `BLOCKED_BEFORE_USE` | Candidate lỗi bị gate chặn, consumer chưa dùng snapshot. | Theo dõi freshness/SLA; báo chậm dữ liệu nếu vượt hạn. |
| `EXPOSURE_CONFIRMED` | Verified consumer read/refresh đúng affected snapshot. | Thông báo owner, đóng băng/refresh/restatement. |
| `BUSINESS_EFFECT_CONFIRMED` | Có bằng chứng report/decision/side effect đã sai. | Incident critical/finance/security tùy impact. |
| `NOT_IMPACTED_VERIFIED` | Có lineage path nhưng verified field/scope hoặc sanitization chặn hoàn toàn lỗi. | Lưu bằng chứng loại trừ, không gọi khi thiếu metadata. |
| `UNKNOWN_LINEAGE_COVERAGE` | Graph/consumer logs/snapshot metadata thiếu. | Ưu tiên khảo sát và cảnh báo theo rủi ro. |

Không dùng một enum đơn giản để ép **freshness failure** cùng **wrong-value exposure** nếu consumer có thể đồng thời bị cả hai: lưu ít nhất `exposure_state`, `data_correctness_impact` và `availability/timeliness_impact`.

### 10.3. Field propagation có thể ngừng ở một transform

Ví dụ `raw_phone_number` sai định dạng nhưng transform chuẩn hóa theo rule đã kiểm và output `canonical_phone` hợp lệ. Consumer chỉ đọc canonical field **có thể không tiếp xúc raw error** nếu transform có evidence xử lý hoàn toàn. Tuy vậy, provenance của canonical value vẫn từ raw; graph alone không chứng minh fix đúng. Cần:

~~~text
transforming_rule_version
quarantine/correction outcomes
per-key expected vs observed canonical values
verified output snapshot
consumer field usage
~~~

### 10.4. Một candidate không publish vẫn tạo ảnh hưởng kịp thời

Nếu `settlement_daily v2` bị chặn ở 07:45, finance report vẫn đọc v1 và yêu cầu dữ liệu ngày mới trước 08:00:

- **Correctness exposure:** chưa có chứng cứ finance đọc v2 lỗi.
- **Timeliness risk:** có thể FAIL nếu v1 không đáp ứng ngày báo cáo.
- **Action:** giữ last-known-good, báo consumer owner về sự chậm trễ và yêu cầu hướng xử lý nghiệp vụ, không phát hành v2 sai.

Không biến “không bị phơi nhiễm lỗi” thành “không ảnh hưởng”; chậm dữ liệu có thể là tác động quan trọng.

## 11. Đánh giá mức độ nghiêm trọng theo usage, không chỉ tỷ lệ

### 11.1. Phân biệt technical severity và business criticality

Một rule báo `missing=120/1000=12%` là chỉ số completeness. Severity thực cần thêm:

~~~text
confirmed vs uncertain measurement
field/business key affected
source/customer/tenant scope
critical business operations or decisions
deadline/time sensitivity
number and criticality of reachable consumers
confirmed exposure and side effects
privacy/security/financial integrity concerns
active publish gate and previous-good availability
owner/incident escalation policy
~~~

**Không lấy một công thức trọng số làm quyền vượt hard gate.** Ví dụ một confirmed duplicate external capture có thể critical dù tỷ lệ 0,001%; còn một alert NULL optional tag 10% có thể chỉ WARN đối với usage không cần tag.

### 11.2. Severity rubric minh họa

| Mức | Bằng chứng/điều kiện điển hình | Đối tượng nhận |
| --- | --- | --- |
| `CRITICAL` | Confirmed duplicate financial effect; privacy breach; critical service dùng wrong data. | Incident commander + affected business owner + security/finance. |
| `HIGH` | Mandatory settlement data FAIL, source complete nhưng keyset sai; release bị chặn trước deadline. | Data platform on-call + source/consumer owners. |
| `MEDIUM` | Một noncritical report có source thiếu, ảnh hưởng chưa rõ; hoặc graph coverage gap đáng kể. | Steward + product owner, ticket có SLA. |
| `LOW/WARN` | Drift đáng chú ý nhưng chưa có confirmed violation, optional metric vượt soft threshold. | Dashboard/owner theo dõi, không tự gọi data-invalid. |
| `UNKNOWN/PENDING` | Checker outage, source chưa final, missing lineage metadata. | Platform/checker/metadata owner, hold gate nếu mandatory. |

Severity là **quyết định chính sách** có owner, scope, approval và version; ví dụ không thay quy định thực của tổ chức.

### 11.3. Ưu tiên theo critical path, không theo số cạnh

Nếu một source nối 50 dashboards không quan trọng và 1 hệ thống tính lương, **số consumer=51** không thể tự cho biết rủi ro lớn hơn một incident khác chỉ ảnh hưởng một payment capture API. Cần **business usage criticality** và actual exposure. Cũng không thể tự nói “50 dashboards bị sai” nếu 49 dashboard không refresh từ affected snapshot.

### 11.4. SLA và escalation

Một alert cần có:

~~~text
time_to_ack_target
time_to_classify_impact_target
time_to_restore_source_target
consumer_notification_deadline
business_data_ready_deadline
revalidation_window
fallback/escalation_when_owner_unreachable
~~~

Tất cả timestamps phải ghi timezone. Một backfill ngày sau có thể sửa **current completeness** nhưng không xóa `on_time_at_original_deadline=FAIL`. Notification SLA là thời gian từ incident detection đến owner đã nhận/xác nhận, không phải từ source event time nếu alert chỉ được tạo muộn.

## 12. Liên kết đúng owner: ai phải làm gì?

### 12.1. Không phải mọi người nhận alert đều phải sửa source

| Vai trò | Trách nhiệm chính | Ví dụ hành động |
| --- | --- | --- |
| **Source producer/owner** | Manifest/schema/delivery semantics, source corrections. | Xác minh bank đã xuất đủ files/operations. |
| **Ingestion/pipeline owner** | Parser, offsets, transform/filter/join, sink. | Xác minh raw→normalized có drop keys. |
| **Data steward/quality owner** | Rule contract, applicability, severity, evidence, data usage. | Chốt tính hợp lệ của exclusion/quarantine. |
| **Lineage/catalog owner** | Đầy đủ/version của graph, owner/consumer registration. | Bổ sung edge/field lineage thiếu. |
| **Consumer owner** | Business impact, deadline, refresh, communication. | Giữ báo cáo cũ, cảnh báo người dùng, rerun. |
| **Incident commander/on-call** | Phối hợp critical incident, escalation. | Quyết định nhánh xử lý đồng thời. |
| **Release/data product owner** | Publish/HOLD, snapshot promotion, rollback/restatement. | Không promote candidate chưa verified. |
| **Security/privacy owner** | Permissions, consent, suppression, exposure review. | Dừng phát hành dữ liệu bị cấm. |

Alert router không nên chỉ dựa vào **last committer** của code hoặc **tên bảng** để xác định owner. Hợp đồng owner cần có `effective_from/to`, primary/backup, on-call schedule và escalation khi không liên hệ được.

### 12.2. Một alert có thể cần hai tuyến khác nhau

Với bank completeness FAIL:

~~~text
TECHNICAL INVESTIGATION:
  bank source steward + ingestion owner
  -> tìm hop đầu tiên sai và xác minh manifest

BUSINESS IMPACT:
  settlement release owner + finance report owner
  -> chặn publish, đánh giá báo cáo có bị trễ

METADATA UNCERTAINTY:
  lineage/catalog owner
  -> xác minh edges/snapshot coverage nếu graph chưa đủ
~~~

Không để data platform tự quyết định khoản thanh toán nào nên bỏ khỏi sổ, cũng không yêu cầu finance report owner sửa parser. Một incident có thể có **một điều phối viên** nhưng nhiều workstreams với nhiệm vụ/owner rõ.

### 12.3. Hợp đồng notification

Một thông báo đến consumer nên ngắn, có kết luận được phép nói:

~~~text
Incident: INC-DQ-BANK-09
Asset: settlement_daily
Scope: tenant A, business date 2026-12-09
Finding: bank keyset 880/1000, 120 missing IDs (confirmed)
Affected snapshot: candidate-S2 (not published)
Consumer: finance_report (last active=S1)
Exposure: not confirmed / candidate blocked before use
Business impact: latest report may miss deadline
Action: keep S1, do not use S2, await verified restatement
Owner: settlement-data on-call
Next verification: recheck source manifest + amount reconciliation
Evidence: secure-ref:INC-DQ-BANK-09
~~~

Không ghi “báo cáo tài chính đã sai” nếu report vẫn đọc S1. Khi xác minh được report đã refresh S2, cập nhật một **consumer-impact event** với thời gian, owner và tác động.

### 12.4. Alert lifecycle

Một vòng đời thực tế:

~~~text
DETECTED -> TRIAGED -> IMPACT_ASSESSING
    -> ACKNOWLEDGED / OWNED
    -> MITIGATING / QUARANTINED / HOLDING
    -> FIX_APPLIED -> REVALIDATING
    -> RECOVERED / RELEASED -> CLOSED
~~~

Các bước không nhất thiết tuyến tính; incident có thể chuyển lại `TRIAGED` nếu source correction tạo finding mới. `CLOSED` không có nghĩa xóa history; cần retaining evaluation snapshots, notification acknowledgments, impact decisions và override approvals theo retention policy.

## 13. PostgreSQL: thiết kế graph lineage và dữ liệu giám sát

Các khối SQL từ đây minh họa **PostgreSQL 14+** trên môi trường **test cô lập**. Để chạy như một bài lab, dùng cùng một database session/transaction cho các `TEMP TABLE` và fixture tiếp theo; **không chạy DDL này trên production schema thật**. Bài dùng `TEXT` làm IDs cho dễ đọc; production có thể dùng UUID, RLS, partitioning, schema registry, graph store và lịch sử SCD theo nhu cầu.

### 13.1. Định nghĩa node và edge có version, hiệu lực

~~~sql
CREATE TEMP TABLE dq_nodes (
    node_id TEXT PRIMARY KEY,
    node_kind TEXT NOT NULL CHECK (
        node_kind IN (
            'SOURCE','DATASET','TRANSFORM','CONSUMER'
        )
    ),
    logical_name TEXT NOT NULL,
    environment TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TEMP TABLE dq_edges (
    edge_id TEXT PRIMARY KEY,
    upstream_node_id TEXT NOT NULL
        REFERENCES dq_nodes(node_id),
    downstream_node_id TEXT NOT NULL
        REFERENCES dq_nodes(node_id),
    edge_type TEXT NOT NULL CHECK (
        edge_type IN (
            'PRODUCES','DERIVES_FROM',
            'JOINS_WITH','CONSUMED_BY'
        )
    ),
    upstream_field_path TEXT,
    downstream_field_path TEXT,
    tenant_scope TEXT,
    source_scope TEXT,
    environment TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    lineage_version TEXT NOT NULL,
    evidence_level TEXT NOT NULL CHECK (
        evidence_level IN (
            'VERIFIED_RUNTIME',
            'VERIFIED_CONTRACT',
            'DISCOVERED','INFERRED'
        )
    ),
    verified_at TIMESTAMPTZ,
    evidence_ref TEXT,
    CHECK (
        valid_to IS NULL OR valid_to > valid_from
    ),
    CHECK (upstream_node_id <> downstream_node_id)
);

CREATE INDEX dq_edges_upstream_idx
    ON dq_edges(upstream_node_id, lineage_version);
CREATE INDEX dq_edges_downstream_idx
    ON dq_edges(downstream_node_id, lineage_version);
~~~

**Giới hạn mô hình:** `valid_from/to` là thời gian hiệu lực của **edge metadata/transform deployment** do contract xác định, không mặc định là business event time. Production nên ghi **graph observed_at**, deployment/code digests và input/output snapshot links. Cạnh `DERIVES_FROM` ở đây có hướng **upstream→downstream**; dù tên ngữ nghĩa “derived from” nghe như ngược, mọi traversal đều dùng cột vật lý này nhất quán.

### 13.2. Lưu consumer contract và exposure evidence

~~~sql
CREATE TEMP TABLE dq_consumers (
    consumer_node_id TEXT PRIMARY KEY
        REFERENCES dq_nodes(node_id),
    intended_usage TEXT NOT NULL,
    criticality TEXT NOT NULL CHECK (
        criticality IN (
            'CRITICAL','HIGH','MEDIUM','LOW'
        )
    ),
    owner_team TEXT NOT NULL,
    oncall_route TEXT NOT NULL,
    active_input_snapshot_id TEXT,
    last_successful_refresh_at TIMESTAMPTZ,
    contract_deadline TIMESTAMPTZ,
    registered_fields TEXT[] NOT NULL
        DEFAULT ARRAY[]::TEXT[],
    usage_evidence_level TEXT NOT NULL CHECK (
        usage_evidence_level IN (
            'VERIFIED_READ','REGISTERED_ONLY','UNKNOWN'
        )
    )
);

CREATE TEMP TABLE dq_consumer_reads (
    read_id TEXT PRIMARY KEY,
    consumer_node_id TEXT NOT NULL
        REFERENCES dq_consumers(consumer_node_id),
    input_snapshot_id TEXT NOT NULL,
    read_at TIMESTAMPTZ NOT NULL,
    field_paths TEXT[] NOT NULL,
    verified BOOLEAN NOT NULL,
    evidence_ref TEXT NOT NULL
);
~~~

`active_input_snapshot_id` trong consumer contract là metadata trạng thái **gần nhất**, không thay lịch sử các `dq_consumer_reads`. Nếu consumer có nhiều input assets, production cần bảng **consumer input binding** theo asset/snapshot/field; ví dụ giản lược này giả định một input chính cho minh họa.

### 13.3. Alert observations phải liên kết tới rule scope

~~~sql
CREATE TEMP TABLE dq_alerts (
    alert_id TEXT PRIMARY KEY,
    alert_fingerprint TEXT NOT NULL,
    asset_node_id TEXT NOT NULL
        REFERENCES dq_nodes(node_id),
    rule_id TEXT NOT NULL,
    dimension TEXT NOT NULL CHECK (
        dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS'
        )
    ),
    field_path TEXT,
    tenant_id TEXT NOT NULL,
    source_system TEXT,
    business_date DATE NOT NULL,
    input_snapshot_id TEXT NOT NULL,
    output_snapshot_id TEXT,
    lineage_version TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    evaluation_id TEXT NOT NULL,
    measurement_state TEXT NOT NULL CHECK (
        measurement_state IN (
            'COMPLETE','PENDING','CHECK_ERROR',
            'PARTIAL_WITH_CONFIRMED_FAIL'
        )
    ),
    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL','UNKNOWN','NOT_APPLICABLE'
        )
    ),
    expected_keys BIGINT,
    observed_keys BIGINT,
    evidence_ref TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL,
    CHECK (
        expected_keys IS NULL OR expected_keys >= 0
    ),
    CHECK (
        observed_keys IS NULL OR observed_keys >= 0
    ),
    CHECK (
        (measurement_state = 'COMPLETE'
            AND outcome <> 'UNKNOWN')
        OR
        (measurement_state IN (
            'PENDING','CHECK_ERROR'
        ) AND outcome = 'UNKNOWN')
        OR
        (measurement_state =
            'PARTIAL_WITH_CONFIRMED_FAIL'
            AND outcome = 'FAIL')
    )
);

CREATE UNIQUE INDEX dq_alert_evaluation_idx
    ON dq_alerts(
        asset_node_id, rule_id, tenant_id,
        business_date, input_snapshot_id,
        policy_version, evaluation_id
    );
~~~

**Thiết kế production cần bổ sung:**

- `rule_instance_id` khi rule kiểm từng field/partition/JSON path; key hiện tại chỉ minh họa một instance per rule/scope.
- Source manifest ID, expected-source registry, business grain, threshold/unit, exact missing/extra keysets, verified snapshot version.
- Partition/tenant ACL, metadata provenance/graph coverage, verification-attempt/incident IDs.
- Các trạng thái `SUPPRESSED, REJECTED, NOT_READY` ở **release/decision model** riêng, không nhét tất cả vào `measurement_state`.
- Không suy `COMPLETE` chỉ vì worker đã dừng; status từ validator phải phản ánh **phạm vi đo thực sự hoàn tất**.
- Bản ghi alert mới cho re-evaluation, không ghi đè phiên bản cũ. Unique index theo evaluation có mục đích chặn double-writes do retry; sản phẩm thực cần idempotent upsert và lịch sử immutable.

### 13.4. Metadata đòi cơ chế xác minh riêng

Foreign key bảo đảm `node_id` có tồn tại; nó **không chứng minh** cạnh đúng, đủ hay có hiệu lực. Tương tự, `dq_consumers.active_input_snapshot_id` có thể quá cũ. Thiết kế production nên có:

~~~text
expected_asset_registry
expected_consumer_dependency_registry
edge_verification_sla
graph_snapshot_manifest / graph_version
source_heartbeat_and_manifest_evidence
consumer_refresh/read_capture_coverage
metadata_staleness_rules
manual_override_approval_and_expiry
~~~

Không chỉ đo tỷ lệ nodes có owner; một consumer chưa được đăng ký **không xuất hiện trong denominator** nếu thiếu **expected consumer inventory** độc lập.

## 14. PostgreSQL: dựng graph và alert fixture

### 14.1. Nodes xuyên suốt

~~~sql
INSERT INTO dq_nodes(
    node_id,node_kind,logical_name,environment,owner_team
) VALUES
 ('src-gw','SOURCE','PAYMENT_GATEWAY_A',
  'prod','payments-source'),
 ('src-bank','SOURCE','BANK_SETTLEMENT',
  'prod','bank-source'),
 ('raw-gw','DATASET','raw_payment_events',
  'prod','data-ingestion'),
 ('raw-bank','DATASET','raw_bank_entries',
  'prod','data-ingestion'),
 ('norm-gw','DATASET','normalized_payments',
  'prod','payments-data'),
 ('norm-bank','DATASET','normalized_bank',
  'prod','bank-data'),
 ('settlement','DATASET','settlement_daily',
  'prod','settlement-data'),
 ('risk-feature','DATASET','risk_feature_daily',
  'prod','risk-features'),
 ('finance-report','CONSUMER','finance_report',
  'prod','finance-reporting'),
 ('risk-model','CONSUMER','risk_model',
  'prod','risk-ml'),
 ('payment-api','CONSUMER','payment_api',
  'prod','payment-api');
~~~

Trong graph này một node dataset đại diện **logical asset**, còn `snapshot_id` nằm ở alert/consumer contract. Điều này thuận tiện cho truy vấn phụ thuộc nhưng **không đủ chứng minh phiên bản cụ thể đã đi qua cạnh nào**; vì vậy kết quả traversal sẽ chỉ là *candidate impact* cho đến khi đối soát runtime versions.

### 14.2. Cạnh có hướng, version và field dependencies

~~~sql
INSERT INTO dq_edges(
    edge_id,upstream_node_id,downstream_node_id,
    edge_type,upstream_field_path,downstream_field_path,
    tenant_scope,source_scope,environment,
    valid_from,valid_to,lineage_version,
    evidence_level,verified_at,evidence_ref
) VALUES
 ('e1','src-gw','raw-gw','PRODUCES',
  NULL,NULL,'A','PAYMENT_GATEWAY_A','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e1'),
 ('e2','src-bank','raw-bank','PRODUCES',
  NULL,NULL,'A','BANK_SETTLEMENT','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e2'),
 ('e3','raw-gw','norm-gw','DERIVES_FROM',
  NULL,NULL,'A','PAYMENT_GATEWAY_A','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e3'),
 ('e4','raw-bank','norm-bank','DERIVES_FROM',
  NULL,NULL,'A','BANK_SETTLEMENT','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e4'),
 ('e5','norm-gw','settlement','DERIVES_FROM',
  'amount_minor','net_amount_minor',
  'A',NULL,'prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_CONTRACT',TIMESTAMPTZ '2026-12-09T12:00:00Z',
  'secure-ref:edge/e5'),
 ('e6','norm-bank','settlement','JOINS_WITH',
  'bank_operation_id','bank_match_status',
  'A','BANK_SETTLEMENT','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e6'),
 ('e7','settlement','finance-report','CONSUMED_BY',
  'net_amount_minor','net_settlement_amount',
  'A',NULL,'prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_CONTRACT',TIMESTAMPTZ '2026-12-09T12:00:00Z',
  'secure-ref:edge/e7'),
 ('e8','settlement','risk-feature','DERIVES_FROM',
  'bank_match_status','bank_match_ratio',
  'A','BANK_SETTLEMENT','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e8'),
 ('e9','risk-feature','risk-model','CONSUMED_BY',
  'bank_match_ratio','risk_feature_bank_ratio',
  'A',NULL,'prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_CONTRACT',TIMESTAMPTZ '2026-12-09T12:00:00Z',
  'secure-ref:edge/e9'),
 ('e10','norm-gw','payment-api','CONSUMED_BY',
  'payment_status','payment_status',
  'A','PAYMENT_GATEWAY_A','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_CONTRACT',TIMESTAMPTZ '2026-12-09T12:00:00Z',
  'secure-ref:edge/e10');
~~~

Trong fixture, `norm-bank → settlement → risk-feature → risk-model` là **một đường có thể truyền bank mismatch**. `payment-api` chỉ có đường từ `norm-gw`, nên không reachable từ `norm-bank` trong **graph đã khai báo**. Còn finance-report reachable từ settlement, nhưng **field-level analysis** vẫn cần xem rule ảnh hưởng `net_amount_minor` hay chỉ `bank_match_status`; không suy luôn nó đã sai.

### 14.3. Consumer contracts và read logs

~~~sql
INSERT INTO dq_consumers(
    consumer_node_id,intended_usage,criticality,
    owner_team,oncall_route,active_input_snapshot_id,
    last_successful_refresh_at,contract_deadline,
    registered_fields,usage_evidence_level
) VALUES
 ('finance-report','financial_reporting','CRITICAL',
  'finance-reporting','oncall:finance','SETTLEMENT-S1',
  TIMESTAMPTZ '2026-12-10T06:00:00+07',
  TIMESTAMPTZ '2026-12-10T08:00:00+07',
  ARRAY['net_amount_minor'], 'VERIFIED_READ'),
 ('risk-model','credit_risk_scoring','HIGH',
  'risk-ml','oncall:risk','RISK-FEATURE-S1',
  TIMESTAMPTZ '2026-12-10T05:30:00+07',
  TIMESTAMPTZ '2026-12-10T09:00:00+07',
  ARRAY['bank_match_ratio'], 'REGISTERED_ONLY'),
 ('payment-api','payment_status_lookup','HIGH',
  'payment-api','oncall:payments','NORM-GW-S1',
  TIMESTAMPTZ '2026-12-10T06:30:00+07',
  TIMESTAMPTZ '2026-12-10T08:00:00+07',
  ARRAY['payment_status'],'VERIFIED_READ');

INSERT INTO dq_consumer_reads(
    read_id,consumer_node_id,input_snapshot_id,read_at,
    field_paths,verified,evidence_ref
) VALUES
 ('read-finance-S1','finance-report','SETTLEMENT-S1',
  TIMESTAMPTZ '2026-12-10T06:00:00+07',
  ARRAY['net_amount_minor'],TRUE,
  'secure-ref:read/finance-S1'),
 ('read-payments-S1','payment-api','NORM-GW-S1',
  TIMESTAMPTZ '2026-12-10T06:30:00+07',
  ARRAY['payment_status'],TRUE,
  'secure-ref:read/payments-S1');
~~~

`risk-model` mới được đăng ký chứ chưa có read log được kiểm; không được báo `EXPOSURE_CONFIRMED`. `finance-report` có read evidence đối với `SETTLEMENT-S1`, không phải candidate `SETTLEMENT-S2`.

### 14.4. Alert có chứng cứ và ngữ cảnh

~~~sql
INSERT INTO dq_alerts(
    alert_id,alert_fingerprint,asset_node_id,
    rule_id,dimension,field_path,tenant_id,
    source_system,business_date,input_snapshot_id,
    output_snapshot_id,lineage_version,policy_version,
    evaluation_id,measurement_state,outcome,
    expected_keys,observed_keys,evidence_ref,detected_at
) VALUES
 ('alert-bank-09',
  'bank-keyset:A:2026-12-09:BANK-SNAP-09',
  'norm-bank','BANK_KEYSET_COMPLETE',
  'COMPLETENESS','bank_operation_id','A',
  'BANK_SETTLEMENT',DATE '2026-12-09',
  'BANK-SNAP-09','BANK-NORMALIZED-09',
  'L-v3','DQ-POLICY-v3','EVAL-09-02',
  'COMPLETE','FAIL',
  1000,880,'secure-ref:alert/bank-09',
  TIMESTAMPTZ '2026-12-10T01:10:00Z');
~~~

Lưu ý nguồn alert nằm ở `norm-bank`, có `field_path='bank_operation_id'`. Để phát hiện loss propagation qua một transform dùng `bank_match_status`, cần mapping có thể thay đổi **field category** (event IDs → bank match metric), không chỉ so bằng string của field paths. Truy vấn table-level tiếp theo chủ đích **bảo thủ**: lấy candidate paths, rồi kiểm semantic impact ở bước riêng.

## 15. PostgreSQL: tìm upstream và downstream paths an toàn

### 15.1. Downstream traversal có chặn chu trình

Mục tiêu: từ `alert-bank-09` tại node `norm-bank`, tìm các consumers **có đường phụ thuộc** trong graph version `L-v3`. Chỉ nhận edge có tenant/source/environment phù hợp, có hiệu lực tại **thời điểm evaluation/detected_at** của alert và giới hạn số hops để bảo vệ tài nguyên.

~~~sql
WITH RECURSIVE
selected_alert AS (
    SELECT a.*
    FROM dq_alerts AS a
    WHERE a.alert_id = 'alert-bank-09'
),
eligible_edges AS (
    SELECT e.*
    FROM dq_edges AS e
    CROSS JOIN selected_alert AS a
    WHERE e.lineage_version = a.lineage_version
      AND e.environment = 'prod'
      AND e.valid_from <= a.detected_at
      AND (
            e.valid_to IS NULL
            OR a.detected_at < e.valid_to
          )
      AND (
            e.tenant_scope IS NULL
            OR e.tenant_scope = a.tenant_id
          )
      AND (
            e.source_scope IS NULL
            OR e.source_scope = a.source_system
          )
),
walk AS (
    SELECT
        a.asset_node_id AS node_id,
        ARRAY[a.asset_node_id]::TEXT[] AS path,
        0 AS depth,
        NULL::TEXT AS via_edge
    FROM selected_alert AS a

    UNION ALL

    SELECT
        e.downstream_node_id AS node_id,
        w.path || e.downstream_node_id AS path,
        w.depth + 1 AS depth,
        e.edge_id AS via_edge
    FROM walk AS w
    JOIN eligible_edges AS e
      ON e.upstream_node_id = w.node_id
    WHERE w.depth < 12
      AND NOT (
          e.downstream_node_id = ANY(w.path)
      )
)
SELECT
    c.consumer_node_id,
    n.logical_name AS consumer_name,
    c.intended_usage,
    c.criticality,
    c.owner_team,
    c.active_input_snapshot_id,
    c.usage_evidence_level,
    w.depth AS path_hops,
    w.path AS dependency_path
FROM walk AS w
JOIN dq_consumers AS c
  ON c.consumer_node_id = w.node_id
JOIN dq_nodes AS n
  ON n.node_id = w.node_id
ORDER BY c.criticality, c.consumer_node_id, w.depth;
~~~

Kết quả dự kiến có các đường:

~~~text
norm-bank -> settlement -> finance-report
norm-bank -> settlement -> risk-feature -> risk-model
~~~

Không có `payment-api` trong **đồ thị hiện được khai báo**, vì API chỉ nối từ `norm-gw`. **Điều này chưa chứng minh tuyệt đối không ảnh hưởng** nếu graph còn thiếu hoặc API có access path chưa đăng ký. Đặc biệt, `finance-report` đọc `net_amount_minor`, còn bank alert trên bank operation coverage; cần semantic field propagation và data accuracy check để kết luận amount có ảnh hưởng hay không.

**Tính chất của truy vấn:**

- `ARRAY[path]` phát hiện node đã đi qua; không vòng lặp vô hạn khi graph có cycle.
- `w.depth<12` giới hạn traversal. Nếu chạm giới hạn mà còn descendants chưa thăm, trạng thái **PARTIAL_TRAVERSAL**, không phải “không có consumer khác”.
- Một consumer có thể xuất hiện **nhiều rows** qua các đường độc lập; đếm `DISTINCT consumer_node_id` khi tính số consumers.
- `eligible_edges` lọc bằng tenant/source từ alert; quy tắc này **bảo thủ theo metadata** nhưng không thể mô hình hết joins multi-source. Nếu edge không khai báo source scope hoặc metadata chưa verified, phải gắn uncertainty chứ không coi là bảo đảm.
- `environment='prod'` là giả định của fixture; production nên truyền environment/graph-as-of từ trusted evaluation context, không hard-code rồi vô tình trộn staging.

### 15.2. Lấy upstream ancestors từ cùng alert

~~~sql
WITH RECURSIVE
selected_alert AS (
    SELECT *
    FROM dq_alerts
    WHERE alert_id = 'alert-bank-09'
),
eligible_edges AS (
    SELECT e.*
    FROM dq_edges AS e
    CROSS JOIN selected_alert AS a
    WHERE e.lineage_version = a.lineage_version
      AND e.environment = 'prod'
      AND e.valid_from <= a.detected_at
      AND (
          e.valid_to IS NULL
          OR a.detected_at < e.valid_to
      )
      AND (
          e.tenant_scope IS NULL
          OR e.tenant_scope = a.tenant_id
      )
      AND (
          e.source_scope IS NULL
          OR e.source_scope = a.source_system
      )
),
ancestors AS (
    SELECT a.asset_node_id AS node_id,
           ARRAY[a.asset_node_id]::TEXT[] AS path,
           0 AS depth
    FROM selected_alert AS a
    UNION ALL
    SELECT
        e.upstream_node_id,
        w.path || e.upstream_node_id,
        w.depth + 1
    FROM ancestors AS w
    JOIN eligible_edges AS e
      ON e.downstream_node_id = w.node_id
    WHERE w.depth < 12
      AND NOT (e.upstream_node_id = ANY(w.path))
)
SELECT
    a.node_id, n.node_kind, n.owner_team,
    a.depth, a.path AS reverse_dependency_path
FROM ancestors AS a
JOIN dq_nodes AS n
  ON n.node_id = a.node_id
ORDER BY a.depth, a.node_id;
~~~

Kỳ vọng `norm-bank`, `raw-bank`, `src-bank`. Đây là **upstream dependency path**; không tự khẳng định `src-bank` là root cause. Muốn chốt nguồn lỗi, phải kiểm source manifest, file/offset evidence, raw keysets và mỗi hop normalization.

### 15.3. Gắn mức xác minh và freshness vào từng path

Độ tin cậy của một path không thể vượt độ tin cậy thấp nhất của các cạnh tạo nên nó. Với các cạnh `VERIFIED_RUNTIME` và `DISCOVERED` trộn lẫn, không nên hiển thị toàn path là verified chỉ vì có một cạnh verified. Có thể trả:

~~~text
path_nodes
path_edge_ids
weakest_edge_evidence_level
oldest_edge_verified_at
graph_version
graph_traversal_complete
consumer_registration_complete
exposure_verification_state
~~~

Trong production, nên lưu `edge IDs` cùng node path; mỗi bước có thể có nhiều edge type/field mapping giữa cùng hai nodes. Query 15.1 chỉ giữ node path để dễ đọc nên chưa đủ truy nguyên *mỗi* field transformation.

## 16. PostgreSQL: xác nhận consumer đã đọc snapshot lỗi chưa

### 16.1. So actual read logs với affected snapshot

Giả sử `settlement candidate S2` chưa được publish; `risk feature candidate R2` cũng đang chờ. Việc có consumer dependency không đủ để nói đã exposed.

~~~sql
WITH affected_inputs(
    consumer_node_id, affected_snapshot_id
) AS (
    VALUES
      ('finance-report','SETTLEMENT-S2'),
      ('risk-model','RISK-FEATURE-S2')
),
usage_evidence AS (
    SELECT
        a.consumer_node_id,
        a.affected_snapshot_id,
        c.active_input_snapshot_id,
        c.usage_evidence_level,
        COUNT(r.read_id) FILTER (
            WHERE r.verified
        ) AS verified_reads_of_affected_snapshot,
        MAX(r.read_at) FILTER (
            WHERE r.verified
        ) AS last_verified_affected_read
    FROM affected_inputs AS a
    JOIN dq_consumers AS c
      ON c.consumer_node_id = a.consumer_node_id
    LEFT JOIN dq_consumer_reads AS r
      ON r.consumer_node_id = a.consumer_node_id
     AND r.input_snapshot_id = a.affected_snapshot_id
    GROUP BY
        a.consumer_node_id, a.affected_snapshot_id,
        c.active_input_snapshot_id,
        c.usage_evidence_level
)
SELECT *,
    CASE
      WHEN verified_reads_of_affected_snapshot > 0
        THEN 'EXPOSURE_CONFIRMED'
      WHEN active_input_snapshot_id = affected_snapshot_id
        THEN 'ACTIVE_POINTER_NEEDS_READ_CONFIRMATION'
      ELSE 'EXPOSURE_NOT_CONFIRMED'
    END AS preliminary_exposure_state
FROM usage_evidence;
~~~

Kỳ vọng cả finance-report và risk-model đều **chưa có read được xác nhận** từ candidates S2/R2. **Không gán `NOT_IMPACTED`** chỉ vì query không tìm được read log; logs có thể mất hoặc consumer query ngoài hệ thống quan sát. Để kết luận `BLOCKED_BEFORE_USE` cần verified publish gate/pointer history và coverage của access logs.

### 16.2. Đánh giá field overlap chỉ khi mappings đã rõ

Một check đơn giản:

~~~sql
SELECT
    consumer_node_id, intended_usage,
    registered_fields,
    'bank_match_ratio' = ANY(registered_fields)
        AS directly_uses_bank_match_ratio
FROM dq_consumers;
~~~

Theo fixture, risk-model dùng `bank_match_ratio`; finance-report dùng `net_amount_minor`; payment-api dùng `payment_status`. Nhưng bank alert ở field `bank_operation_id`. Để suy propagated field impact, cần **mapping qua từng transform**:

~~~text
bank_operation_id
  -> settlement.bank_match_status
  -> risk_feature_daily.bank_match_ratio
  -> risk_model.risk_feature_bank_ratio
~~~

Trong `dq_consumers`, `registered_fields` chỉ là field **đầu vào trực tiếp** của consumer, chưa phải complete transitive field lineage. Kiểm `= ANY` chỉ hỗ trợ triage, không thể tự loại finance-report khỏi impacted candidates.

### 16.3. Consumer không có read logs

Với `risk-model` có `usage_evidence_level=REGISTERED_ONLY`:

~~~text
dependency path = verified contract path
actual consumption = unknown
active input metadata = RISK-FEATURE-S1
affected candidate = RISK-FEATURE-S2
exposure = not confirmed
deadline risk = possible
~~~

Nên gửi thông báo **“candidate S2 bị chặn; model refresh có nguy cơ trễ”**, chứ không khẳng định `risk_model` đã nhận feature sai.

## 17. PostgreSQL: xác minh graph coverage và metadata stale

### 17.1. Các cạnh chưa verified hoặc quá hạn

~~~sql
SELECT
    e.edge_id, e.upstream_node_id,
    e.downstream_node_id,
    e.evidence_level,
    e.verified_at,
    CASE
      WHEN e.verified_at IS NULL
        THEN 'VERIFICATION_MISSING'
      WHEN e.evidence_level NOT IN (
          'VERIFIED_RUNTIME','VERIFIED_CONTRACT'
      ) THEN 'NOT_VERIFIED'
      WHEN e.verified_at <
           TIMESTAMPTZ '2026-12-10T08:00:00+07'
           - INTERVAL '14 days'
        THEN 'STALE_EDGE_EVIDENCE'
      ELSE 'RECENT_VERIFIED_EVIDENCE'
    END AS metadata_state
FROM dq_edges AS e
WHERE e.lineage_version = 'L-v3'
ORDER BY e.edge_id;
~~~

Mốc 14 ngày chỉ minh họa. Runtime edges của streaming job có thể cần cập nhật thường xuyên; manual contracts có thể có SLA dài hơn nhưng phải có version/effective date. **Không dùng một ngưỡng chung cho mọi loại metadata** nếu chưa có policy.

### 17.2. Nguồn hoặc consumer bị bỏ khỏi graph inventory

~~~sql
WITH expected_inventory(
    node_id, expected_kind
) AS (
    VALUES
      ('src-bank','SOURCE'),
      ('src-gw','SOURCE'),
      ('finance-report','CONSUMER'),
      ('risk-model','CONSUMER'),
      ('payment-api','CONSUMER'),
      ('unregistered-extract','CONSUMER')
)
SELECT
    i.node_id, i.expected_kind,
    n.node_kind AS observed_kind,
    CASE
      WHEN n.node_id IS NULL
        THEN 'MISSING_CATALOG_NODE'
      WHEN n.node_kind <> i.expected_kind
        THEN 'NODE_KIND_MISMATCH'
      ELSE 'REGISTERED'
    END AS inventory_state
FROM expected_inventory AS i
LEFT JOIN dq_nodes AS n
  ON n.node_id = i.node_id
ORDER BY i.node_id;
~~~

Kỳ vọng `unregistered-extract` báo **MISSING_CATALOG_NODE**. Đây là **metadata coverage failure**, không phải bằng chứng extract có/không nhận dữ liệu lỗi. Không được tính “consumer affected = 0” khi consumer inventory chưa đầy đủ.

### 17.3. Phát hiện chu trình trong graph

~~~sql
WITH RECURSIVE paths AS (
    SELECT
        e.upstream_node_id AS start_node,
        e.downstream_node_id AS node_id,
        ARRAY[
            e.upstream_node_id,
            e.downstream_node_id
        ]::TEXT[] AS path,
        e.upstream_node_id = e.downstream_node_id
            AS has_cycle,
        1 AS depth
    FROM dq_edges AS e
    WHERE e.lineage_version = 'L-v3'
      AND e.environment = 'prod'

    UNION ALL

    SELECT
        p.start_node,
        e.downstream_node_id,
        p.path || e.downstream_node_id,
        e.downstream_node_id = ANY(p.path),
        p.depth + 1
    FROM paths AS p
    JOIN dq_edges AS e
      ON e.upstream_node_id = p.node_id
    WHERE NOT p.has_cycle
      AND p.depth < 20
      AND e.lineage_version = 'L-v3'
      AND e.environment = 'prod'
)
SELECT DISTINCT
    start_node, node_id, path AS cycle_path
FROM paths
WHERE has_cycle;
~~~

Fixture dự kiến không có cycles. Nếu phát hiện chu trình, xác định đó là **runtime feedback loop hợp lệ** hay metadata sai; traversal phải có cycle guard. Giới hạn 20 hops khiến kết quả **không bao phủ cycles sâu hơn 20**; không gọi 0 rows là bằng chứng tuyệt đối graph không cycle khi chưa đánh giá depth/coverage.

## 18. Tương quan alert, dedup và chống bão thông báo

### 18.1. Một sự cố upstream thường sinh nhiều downstream findings

Ví dụ một bank source thiếu data:

~~~text
ALERT-1: raw_bank expected 1000, observed 880
ALERT-2: normalized_bank expected 1000, observed 880
ALERT-3: settlement bank-match-count lower than expected
ALERT-4: risk_feature bank_match_ratio anomalous
ALERT-5: risk_model input not refreshed by deadline
~~~

Có thể cùng incident, nhưng mỗi finding có **dimension, root key, output scope và evidence khác**. Điều phối cảnh báo nên:

1. Dùng **fingerprint** idempotent để một evaluation retry không tạo page trùng.
2. Giữ từng **rule result** bất biến.
3. Tạo **candidate incident group** dựa source, period, graph paths, incident time và symptom pattern.
4. Chỉ hợp nhất thành một confirmed incident khi có evidence/human approval hoặc correlation policy đủ mạnh.
5. Gửi **một thông báo tổng hợp** cho on-call khi sự kiện rõ ràng, nhưng cho xem tất cả alerts đã nhóm.
6. Không suppress **new critical symptom** chỉ vì có một warning upstream đang mở.

### 18.2. Khóa nhóm hợp lý

Một fingerprint nên bao gồm:

~~~text
fingerprint_version
environment / tenant
rule_id / rule_version
asset_id / affected_field
business_period / source_scope
input_snapshot / policy_version
optional rule_instance_key
~~~

Nếu fingerprint có `evaluation_id`, mỗi retry sinh một alert “mới”; nếu bỏ `tenant`, hai khách hàng độc lập có thể bị trộn. Nếu bỏ `source_snapshot`, một correction/version mới không có measurement riêng; cần phân biệt **dedup key** và **incident grouping key**.

### 18.3. Query thống kê số lần cùng fingerprint được đo lại

~~~sql
SELECT
    alert_fingerprint,
    COUNT(*) AS evaluation_count,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS confirmed_fail_evaluations,
    COUNT(*) FILTER (
        WHERE measurement_state = 'CHECK_ERROR'
    ) AS checker_errors,
    MIN(detected_at) AS first_seen_at,
    MAX(detected_at) AS last_seen_at
FROM dq_alerts
GROUP BY alert_fingerprint
ORDER BY last_seen_at DESC;
~~~

Fixture hiện chỉ có một evaluation. Nếu cùng fingerprint có ba evaluations sau retry, chúng là **ba measurements**, không phải ba distinct business incidents. Cần source/consumer scope và correction version trước khi group. `COUNT(*)` của alert table không phải `invalid_business_events`.

### 18.4. Suy luận correlation qua graph không được xóa alerts

Một rule kiểm consumer API latency FAIL có thể xảy ra cùng lúc bank source outage, nhưng **không chắc do bank** nếu API chỉ đọc gateway status. Graph cho biết API không reachable từ bank trong fixture; tương quan thời gian không đủ để tự gộp. Đừng để correlation engine chọn “nearest common upstream” rồi đóng mọi child incident mà không có evidence.

### 18.5. Alert fatigue và signal fidelity

| Chiến lược | Lợi ích | Rủi ro |
| --- | --- | --- |
| Dedup retry theo fingerprint/evaluation. | Không page trùng do checker chạy lại. | Nuốt correction mới nếu fingerprint thiếu snapshot. |
| Group related downstream alerts. | Giảm notification flood. | Che critical error độc lập. |
| Suppress downstream duplicate *pages*. | Một on-call đầu mối. | Consumer owner không biết SLA của họ đã trễ. |
| Rate limit notifications. | Bảo vệ hệ thống thông báo. | Nếu không có critical bypass có thể bỏ lỡ incident nghiêm trọng. |
| Severity downgrade có policy. | Không page mọi drift nhỏ. | Không được downgrade confirmed hard gate. |
| Alert expiry có owner. | Chặn alert zombie. | Không xóa lịch sử evaluation/finding. |

Mỗi suppression cần `reason, scope, approver, expires_at`. Khi correlation engine không sẵn sàng, hệ thống nên **fail safely**: vẫn giữ mandatory incident evidence và ít nhất một kênh escalation, thay vì im lặng.

## 19. Chỉ số vận hành của alert–lineage–consumer

### 19.1. Không gộp coverage thành một số

Ít nhất cần ba mẫu số độc lập:

1. **Expected source scopes:** mọi source/tenant/business period mà product chờ, kể cả nguồn không gửi bản ghi.
2. **Expected mandatory rule instances:** mọi rule/scope/path bắt buộc phải đo, kể cả checker không chạy.
3. **Expected consumer dependencies:** tập consumers/dependency edges mà catalogue/contract inventory chờ phải đăng ký, kể cả nơi chưa có graph node.

Nếu thiếu một trong ba, dashboard vẫn có thể trông **100% xanh** nhờ chỉ đếm các dòng đã quan sát.

### 19.2. Bảng metrics và SLI

| Metric | Công thức/đơn vị | Cảnh báo thiết kế |
| --- | --- | --- |
| `source_scope_coverage` | Verified source scopes / expected source scopes. | Source im lặng phải nằm ở denominator. |
| `logical_keyset_coverage` | Observed distinct expected keys / expected keys, khi manifest đủ. | Retries không tăng coverage. |
| `mandatory_eval_coverage` | Completed rule instances / expected instances. | CHECK_ERROR/PENDING không tính complete. |
| `confirmed_invalid_event_count` | Distinct business keys có confirmed FAIL. | Rule failures ≠ event failures. |
| `technical_checker_error_count` | Rule/checker executions CHECK_ERROR. | Không gọi số này data invalid. |
| `alert_to_lineage_link_rate` | Alerts có asset+version mapping verified / alerts applicable. | Source missing alert có thể không biết asset? Cần state. |
| `lineage_edge_verified_coverage` | Verified required edges / expected edges. | Không dùng “all discovered edges” làm denominator. |
| `lineage_metadata_age_p95` | Tuổi xác minh edge theo loại. | P95 thấp không loại edge critical quá cũ. |
| `consumer_registration_coverage` | Registered expected consumers / expected inventory. | Unknown consumers có thể đọc dữ liệu. |
| `consumer_usage_capture_coverage` | Consumers có read/refresh evidence / expected monitored consumers. | Không có read log ≠ chưa đọc. |
| `potentially_impacted_consumers` | Distinct reachable consumers theo scope. | Reachable ≠ exposed. |
| `confirmed_exposed_consumers` | Distinct consumers có verified reads affected snapshot. | Có thể sai nếu logs thiếu; báo coverage. |
| `business_effect_confirmed` | Confirmed wrong decisions/side effects. | Phải có ledger/decision evidence. |
| `alert_to_ack_latency` | ACK time − first notification time. | Ghi timezone và on-call schedule. |
| `alert_to_impact_map_latency` | Impact map ready − detected time. | Graph gap kéo dài phải hiện riêng. |
| `consumer_notify_latency` | Consumer notified − exposure confirmed/impact triage. | Không báo SLA đúng giả khi notification fail. |
| `repair_to_revalidation_latency` | DQ verified − fix deployed/source corrected. | Fix code chưa đủ evidence. |
| `last_known_good_age` | Current time − published good snapshot time. | Giữ data cũ quá lâu cũng là issue. |
| `historical_on_time_rate` | On-time at original deadline / expected events. | Backfill không xóa breach. |
| `quarantine_backlog_p95_age` | P95 tuổi các cases còn mở. | Một event có nhiều rule findings. |

### 19.3. Hai loại dashboard

**Bảng cho data platform/on-call:** rule error, root-cause candidates, source manifests, graph path coverage, stale edges, checker status, owner route và retry.

**Bảng cho business/consumer:** những data products nào chưa verified, snapshot active vs candidate, ảnh hưởng correctness/timeliness, tính dùng được theo mục đích, expected recovery decision, owner và source evidence đã được phép chia sẻ.

Không đẩy source event IDs mang PII vào metric labels. Dùng aggregate counts và **opaque incident/evidence refs** để tránh cardinality explosion và rò rỉ dữ liệu.

### 19.4. Một alert không được báo “đã giải quyết” chỉ vì không phát lại

Nếu checker hết timeout hoặc alert router hết quota, **không thấy alert mới** có thể do hệ thống giám sát mù. Cần:

~~~text
expected_checker_runs
completed_checker_runs
last_successful_evaluation_at
alert_router_health
notification_delivery_acks
lineage_graph_refresh_at
consumer_monitoring_coverage
~~~

**Giám sát hệ thống giám sát** là một nhóm DQ control riêng. Nếu không có mandatory result, trạng thái `MISSING_RESULT/CHECK_ERROR` chứ không phải PASS.

## 20. Java 17+: duyệt lineage có giới hạn, không bịa kết luận

Trong ứng dụng Java, có thể duyệt graph từ node alert qua các edges được cung cấp bởi một catalog service. Mã sau mô tả **candidate impact traversal**, không trực tiếp kết luận root cause hoặc exposure. Nó được viết như hàm thuần để unit/property test dễ tái lập và không gửi alert thật.

### 20.1. Định nghĩa input, path và report

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class LineageImpactTraversal {
    private LineageImpactTraversal() {}

    public enum EvidenceLevel {
        VERIFIED_RUNTIME,
        VERIFIED_CONTRACT,
        DISCOVERED,
        INFERRED
    }

    public record Edge(
            String edgeId,
            String upstreamNode,
            String downstreamNode,
            String environment,
            String tenantScope,
            String sourceScope,
            Instant validFrom,
            Instant validTo,
            EvidenceLevel evidenceLevel,
            Instant verifiedAt,
            boolean scopeVerified) {}

    public record Request(
            String alertNode,
            String environment,
            String tenantId,
            String sourceSystem,
            Instant graphAsOf,
            int maxHops,
            int maxExpandedStates,
            boolean consumerInventoryComplete) {}

    public record EvidencePath(
            List<String> nodes,
            List<String> edges,
            boolean allEdgesVerified) {}

    public record Report(
            Map<String, List<EvidencePath>> candidateConsumers,
            boolean traversalComplete,
            boolean consumerInventoryComplete,
            List<String> warnings) {}

    private record WalkState(
            String node,
            List<String> nodes,
            List<String> edges,
            boolean verified,
            int hops) {}

    private static boolean filled(String text) {
        return text != null && !text.isBlank();
    }

    private static boolean withinScope(
            Edge edge, Request req) {
        if (!req.environment().equals(edge.environment())) {
            return false;
        }
        if (edge.tenantScope() != null
                && !edge.tenantScope().equals(req.tenantId())) {
            return false;
        }
        if (edge.sourceScope() != null
                && !edge.sourceScope().equals(
                    req.sourceSystem())) {
            return false;
        }
        if (edge.validFrom().isAfter(req.graphAsOf())) {
            return false;
        }
        return edge.validTo() == null
            || req.graphAsOf().isBefore(edge.validTo());
    }

    private static boolean trustworthy(
            Edge edge, Request req) {
        boolean provenance = edge.evidenceLevel()
                == EvidenceLevel.VERIFIED_RUNTIME
            || edge.evidenceLevel()
                == EvidenceLevel.VERIFIED_CONTRACT;
        // 30 ngày chỉ là ví dụ freshness policy cho lab.
        boolean fresh = edge.verifiedAt() != null
            && !edge.verifiedAt().isAfter(req.graphAsOf())
            && !edge.verifiedAt().isBefore(
                req.graphAsOf().minus(Duration.ofDays(30)));
        return provenance && fresh && edge.scopeVerified();
    }

    private static <T> List<T> append(
            List<T> list, T item) {
        List<T> result = new ArrayList<>(list);
        result.add(item);
        return List.copyOf(result);
    }

    public static Report findCandidateConsumers(
            Request req,
            List<Edge> edges,
            Set<String> registeredConsumerNodes) {

        Objects.requireNonNull(req);
        Objects.requireNonNull(edges);
        Objects.requireNonNull(registeredConsumerNodes);
        if (!filled(req.alertNode())
                || !filled(req.environment())
                || !filled(req.tenantId())
                || !filled(req.sourceSystem())
                || req.graphAsOf() == null
                || req.maxHops() < 1
                || req.maxExpandedStates() < 1) {
            throw new IllegalArgumentException(
                "Incomplete alert scope or traversal limits");
        }

        Map<String, List<Edge>> outgoing = new HashMap<>();
        for (Edge edge : edges) {
            if (edge == null
                    || !filled(edge.edgeId())
                    || !filled(edge.upstreamNode())
                    || !filled(edge.downstreamNode())
                    || !filled(edge.environment())
                    || edge.validFrom() == null
                    || edge.evidenceLevel() == null) {
                throw new IllegalArgumentException(
                    "Invalid edge metadata");
            }
            if (edge.validTo() != null
                    && !edge.validTo().isAfter(
                        edge.validFrom())) {
                throw new IllegalArgumentException(
                    "Invalid half-open edge validity");
            }
            if (withinScope(edge, req)) {
                outgoing.computeIfAbsent(
                    edge.upstreamNode(), ignored ->
                        new ArrayList<>()).add(edge);
            }
        }

        Map<String, List<EvidencePath>> matches =
                new HashMap<>();
        List<String> warnings = new ArrayList<>();
        ArrayDeque<WalkState> queue = new ArrayDeque<>();
        queue.add(new WalkState(
                req.alertNode(),
                List.of(req.alertNode()),
                List.of(),
                true, 0));

        boolean complete = true;
        int expanded = 0;
        while (!queue.isEmpty()) {
            if (expanded >= req.maxExpandedStates()) {
                complete = false;
                warnings.add("MAX_EXPANDED_STATES_REACHED");
                break;
            }
            WalkState current = queue.removeFirst();
            expanded++;

            if (registeredConsumerNodes.contains(
                    current.node())
                    && current.hops() > 0) {
                matches.computeIfAbsent(
                    current.node(), ignored ->
                        new ArrayList<>()
                ).add(new EvidencePath(
                    current.nodes(), current.edges(),
                    current.verified()));
            }

            List<Edge> next = outgoing.getOrDefault(
                    current.node(), List.of());
            if (current.hops() >= req.maxHops()) {
                if (!next.isEmpty()) {
                    complete = false;
                    warnings.add("MAX_HOPS_REACHED_AT:"
                            + current.node());
                }
                continue;
            }

            for (Edge edge : next) {
                if (current.nodes().contains(
                        edge.downstreamNode())) {
                    warnings.add(
                        "CYCLE_EDGE_SKIPPED:" + edge.edgeId());
                    continue;
                }
                queue.addLast(new WalkState(
                    edge.downstreamNode(),
                    append(
                        current.nodes(), edge.downstreamNode()),
                    append(current.edges(), edge.edgeId()),
                    current.verified()
                        && trustworthy(edge, req),
                    current.hops() + 1));
            }
        }

        if (!req.consumerInventoryComplete()) {
            warnings.add("UNKNOWN_CONSUMER_INVENTORY");
        }
        if (matches.isEmpty()) {
            warnings.add(
                "NO_REGISTERED_CONSUMER_PATH_NOT_PROOF_OF_SAFETY");
        }

        Map<String, List<EvidencePath>> result =
                new HashMap<>();
        for (var entry : matches.entrySet()) {
            result.put(
                entry.getKey(),
                List.copyOf(entry.getValue()));
        }
        return new Report(
            Map.copyOf(result),
            complete,
            req.consumerInventoryComplete(),
            List.copyOf(warnings));
    }
}
~~~

### 20.2. Những tính chất cần hiểu trong code

**1. Graph direction:** `upstreamNode → downstreamNode`. Truy vấn này **chỉ đi downstream**. Root-cause discovery cần một traversal ngược riêng và per-hop evidence.

**2. Thời gian hiệu lực:** `[validFrom,validTo)`; nếu edge chưa tồn tại ở `graphAsOf`, không dùng edge đó để phân tích lịch sử.

**3. Scope:** nếu edge khai tenant/source cụ thể thì scope không khớp bị loại; nếu thiếu scope và vẫn đi qua, `scopeVerified=false` khiến đường không được coi “all edges verified”. Cần metadata resolver xác nhận NULL thực sự là wildcard hay unknown, không tự biến null thành quyền truy cập mọi tenant.

**4. Mức tin cậy:** một `DISCOVERED/INFERRED` edge hoặc edge quá hạn khiến `allEdgesVerified=false`. Đây là **cờ evidence**, không phải xác suất.

**5. Giới hạn:** khi đến max hops/states, `traversalComplete=false`. Consumer không thấy có thể do bị cắt, không phải không phụ thuộc.

**6. Chu trình:** không đi lại cùng node trên path, có warning; bảo vệ khỏi vòng lặp, nhưng graph feedback loop có thể mang semantics hợp lệ cần kiểm riêng.

**7. Coverage:** `consumerInventoryComplete` là bằng chứng từ hệ thống catalogue/contract độc lập. Một tập registered consumers không đủ nếu expected inventory chưa verified.

**8. Exposure:** code chỉ trả candidate paths; **không** đọc `dq_consumer_reads` hoặc active snapshot nên **không bao giờ** tự kết luận đã bị phơi nhiễm.

**9. Cardinality:** nếu một consumer có nhiều đường, list sẽ chứa nhiều evidence paths; báo `distinct consumer count` tránh nhân blast radius.

**10. Memory/time:** thuật toán duyệt theo **path** để giữ bằng chứng nên có thể tăng mạnh trên graph nhiều nhánh; production cần max depth/state/path budgets, indexes, paging và trả `PARTIAL` có cảnh báo.

### 20.3. Thử một graph nhỏ

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Set;

public final class LineageImpactTraversalDemo {
    private LineageImpactTraversalDemo() {}

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Instant since = Instant.parse("2026-12-01T00:00:00Z");
        Instant verified = Instant.parse("2026-12-09T00:00:00Z");
        var evidence =
            LineageImpactTraversal.EvidenceLevel
                .VERIFIED_RUNTIME;
        var edges = List.of(
            new LineageImpactTraversal.Edge(
                "e-bank-settlement",
                "norm-bank","settlement","prod",
                "A","BANK_SETTLEMENT",
                since,null,evidence,verified,true),
            new LineageImpactTraversal.Edge(
                "e-settlement-finance",
                "settlement","finance-report","prod",
                "A","BANK_SETTLEMENT",
                since,null,evidence,verified,true),
            new LineageImpactTraversal.Edge(
                "e-settlement-risk",
                "settlement","risk-feature","prod",
                "A","BANK_SETTLEMENT",
                since,null,evidence,verified,true),
            new LineageImpactTraversal.Edge(
                "e-risk-model",
                "risk-feature","risk-model","prod",
                "A","BANK_SETTLEMENT",
                since,null,evidence,verified,true),
            new LineageImpactTraversal.Edge(
                "e-gateway-api",
                "norm-gw","payment-api","prod",
                "A","PAYMENT_GATEWAY_A",
                since,null,evidence,verified,true)
        );

        var request = new LineageImpactTraversal.Request(
            "norm-bank", "prod",
            "A", "BANK_SETTLEMENT",
            Instant.parse("2026-12-10T01:10:00Z"),
            10, 100, true);

        var report =
            LineageImpactTraversal.findCandidateConsumers(
                request, edges,
                Set.of(
                    "finance-report",
                    "risk-model",
                    "payment-api"));

        check(report.traversalComplete(),
                "Unexpected partial traversal");
        check(report.candidateConsumers()
                .containsKey("finance-report"),
                "Finance dependency not found");
        check(report.candidateConsumers()
                .containsKey("risk-model"),
                "Risk dependency not found");
        check(!report.candidateConsumers()
                .containsKey("payment-api"),
                "Unrelated gateway API falsely traversed");

        var insufficient = new LineageImpactTraversal.Request(
            "norm-bank","prod","A","BANK_SETTLEMENT",
            request.graphAsOf(),
            1,100,false);
        var partial =
            LineageImpactTraversal.findCandidateConsumers(
                insufficient,edges,Set.of("risk-model"));
        check(!partial.traversalComplete(),
                "Depth-limit must not imply complete reachability");
        check(!partial.consumerInventoryComplete(),
                "Unknown consumer inventory was hidden");

        System.out.println("Lineage traversal checks passed");
    }
}
~~~

**Kỳ vọng:** finance-report và risk-model xuất hiện trong **candidate impact paths**; payment-api không có đường trong fixture. Test không chứng minh chúng đã xem snapshot lỗi. Khi maxHops=1, traversal bị cắt vì còn downstream edges; kết quả `partial` phải báo `traversalComplete=false`, không được in “risk-model an toàn”.

### 20.4. Unit/property tests nên thêm

- Đảo thứ tự edges vẫn ra cùng **candidate set**, trừ thứ tự path list hiển thị.
- Duplicate identical edge không làm **distinct consumer count** tăng, dù có thêm evidence path; nên dedup edge IDs ở dữ liệu nguồn.
- Cạnh source khác tenant không xuất hiện; thiếu source/tenant scope làm `allEdgesVerified=false`.
- Cạnh chỉ hiệu lực sau as-of không làm xuất hiện consumer của quá khứ.
- Cạnh `valid_to=as_of` không còn hiệu lực vì half-open interval.
- Chu trình `A→B→C→A` không lặp vô hạn, ghi warning.
- Depth/maxStates cutoff báo `traversalComplete=false`.
- Một consumer chưa có trong expected inventory làm `consumerInventoryComplete=false`; không kết luận no impact.
- Cạnh có `DISCOVERED` làm path evidence không fully verified.
- Consumer có hai đường lineage được đếm **một** khi báo distinct impacted consumers.
- Alert ở staging không traverse edges production khi environment khác.
- Một candidate path không tự được nâng thành `EXPOSURE_CONFIRMED`; cần verified read/refresh evidence riêng.

## 21. Runbook: từ cảnh báo đầu tiên đến phục hồi consumer

### 21.1. Bước 1 — Xác minh phép đo có đủ căn cứ

Trước khi báo root cause, kiểm:

~~~text
alert_id / fingerprint / rule_id / rule_version
asset/node and environment
tenant/source / business period
input/output/source/reference snapshot IDs
expected numerator/denominator and business grain
source registry + manifest state
measurement_state and outcome
evaluation coverage / checker error
raw/evidence access permissions
~~~

Nếu `measurement_state=CHECK_ERROR`, đừng thông báo “nguồn có 120 records sai” khi checker không đo được. Đối với mandatory rules, đặt `HOLD/RELEASE_BLOCKED_CHECK_ERROR` và điều phối platform/checker owner. Nếu đã có một confirmed missing key, có thể `FAIL` ngay nhưng full scan partial phải được ghi rõ.

### 21.2. Bước 2 — Khóa graph, source và data snapshots

Để tái lập:

~~~text
source_manifest_id
source_snapshot_id
reference_snapshot_id
transformation_build_digest
rule_policy_version
lineage_graph_version
output_candidate_snapshot_id
consumer_active_snapshot_at_detected
consumer_read/refresh evidence window
verification_as_of
~~~

Nếu source đã bổ sung 120 keys giữa lúc điều tra, snapshot mới có thể đúng nhưng không được overwrite “ban đầu thiếu 120” khỏi incident. Một lần revalidation phải có `evaluation_id` mới và source snapshot/correction version riêng.

### 21.3. Bước 3 — Phân tích theo hops để kiểm nguyên nhân

Với `BANK_KEYSET_COMPLETE`:

1. Đối chiếu bank manifest expected keyset với **raw bank** đã ingest.
2. Nếu raw thiếu, kiểm delivered files, offsets, checksums, manifest completeness, quarantine, producer vs ingestor logs.
3. Nếu raw đủ, kiểm **normalized bank**: parsing, null/type, filter predicate, canonicalization, dedup/merge, revision policy.
4. Nếu normalized đủ, kiểm **settlement join**: reference snapshot, tenant/source keys, valid time, join fanout/orphan policy.
5. Nếu settlement candidate đúng nhưng consumer sai, kiểm **publish pointer, materialized view, refresh và consumer SQL/query**.
6. Đánh dấu `first_confirmed_bad_hop` cùng input/output keyset evidence; giữ các **hypotheses chưa loại bỏ**.

Trong một phép hợp lệ có quarantine, `raw 1.000 → accepted 880` có thể đúng nếu 120 records là invalid theo rule. Bởi vậy phải có **decision partition coverage**, không dùng số dòng giảm làm bằng chứng tự động transform sai.

### 21.4. Bước 4 — Tạo consumer impact matrix

| Consumer | Potential dependency? | Verified use of affected snapshot? | Business action |
| --- | --- | --- | --- |
| Finance report | Có table-level path. | Không: read evidence chỉ S1. | Giữ S1, xác minh deadline/freshness. |
| Risk model | Có field/feature path. | Unknown: chưa đủ read evidence. | Hold feature refresh/train, owner xác minh input version. |
| Payment API | Không có path trong graph hiện tại. | Cần kiểm graph inventory độc lập. | Không page như confirmed affected; theo dõi metadata gap. |
| Unregistered extract | Unknown: inventory có nhưng graph node thiếu. | Unknown. | Catalog owner điều tra, không khẳng định an toàn. |

**Không** gửi cùng thông điệp “dữ liệu của bạn sai” tới cả bốn. Phân biệt `POTENTIAL, EXPOSED, BLOCKED, UNKNOWN` với action tương ứng.

### 21.5. Bước 5 — Giữ an toàn khi sửa

Nếu candidate chưa publish:

- Giữ **last-known-good snapshot**; không thúc ép publish sai để kịp dashboard.
- Quarantine/hold invalid records và preserve raw/evidence theo privacy policy.
- Sửa source ingestion, transformation hoặc reference; chỉ trên scope được phép.
- Chạy lại source completeness, keyset, per-key, join, totals, sáu DQ dimensions, expected mandatory rules.
- Phát hành candidate **mới** có attestation cùng versions, không sửa một snapshot đã được coi bất biến.

Nếu candidate đã publish:

- Ghi **first exposure** và impacted consumer reads đã xác minh.
- Dừng/giới hạn phân phối dữ liệu sai; chọn data pointer rollback/restatement hoặc business correction theo usage.
- Thông báo consumer owners; yêu cầu cache invalidation/refresh/model retraining nếu có bằng chứng cần.
- Nếu external money/email operations đã xảy ra, data rollback không tự hoàn tác; đối soát provider/operation ledger và phê duyệt compensation.

### 21.6. Bước 6 — Kiểm kết quả phục hồi tại downstream

Đừng đóng incident chỉ vì source keyset đã đủ. Cần:

~~~text
source corrected and authoritative manifest COMPLETE
raw -> normalized -> curated per-hop checks verified
all mandatory rule executions completed and PASS/approved NA
candidate output snapshot published under governance gate
consumer refresh/read confirmed if required
no stale bad cache/feature/model remains
business report restated/annotated if necessary
historical timeliness breach retained if late
notification/acknowledgment and audit complete
~~~

Một model đã huấn luyện trên feature lỗi có thể cần đánh giá/retraining; việc sửa feature table hôm nay **không tự sửa model artifact cũ**. Tương tự, báo cáo tài chính đã xuất PDF hoặc gửi qua email có thể cần restatement thông báo rõ phiên bản; chỉ đổi view table không đủ.

### 21.7. Chốt incident có nhiều loại kết quả

~~~text
technical_remediation = COMPLETED
data_quality_revalidation = PASS
consumer_exposure = NOT_CONFIRMED / CONFIRMED
consumer_recovery = COMPLETED / PENDING
business_impact = UNKNOWN / CONFIRMED / NONE_WITH_EVIDENCE
historical_SLA_breach = TRUE/FALSE
privacy_review = CLEARED / HOLD
final_incident_state = ...
~~~

Không gọi `CLOSED` khi mandatory consumer recovery còn pending hoặc dữ liệu bị suppression chưa xử lý. Cần một **owner có thẩm quyền** chấp nhận remaining risk, nếu policy cho phép.

## 22. Quản lý source corrections, replay và phiên bản lịch sử

### 22.1. Source correction thay đổi alert impact theo thời điểm

Giả sử ngày 10/12 bank bổ sung missing 120 IDs:

~~~text
EVAL-1, source S1:
  expected 1000, observed 880
  COMPLETE / FAIL
  candidate settlement S2 blocked

EVAL-2, corrected source S2:
  expected 1000, observed 1000
  COMPLETE / PASS
  candidate settlement S3 under revalidation
~~~

Không xóa `EVAL-1`. Nó là sự thật tại source snapshot S1; alert có thể chuyển `RESOLVED_AFTER_REVALIDATION`, nhưng consumer impact at deadline phải được xem riêng.

### 22.2. Replay cần idempotency theo event và business operation

Một Kafka receipt có thể replay vì offset chưa commit:

~~~text
physical receipt key: topic/partition/offset
logical data event: tenant/source/event_id/revision
business operation: tenant/operation_type/operation_id
DQ case identity: event version + rule/policy/scope
alert evaluation: asset/rule/scope/snapshot/evaluation_id
~~~

Không dùng alert ID làm payment provider idempotency key và không dùng event ID làm bằng chứng duy nhất không double-charge khi nhiều events có thể cùng một operation. Cần inbox/outbox, unique constraints, stable operation token, side-effect ledger và provider reconciliation.

### 22.3. Phân biệt rollback code với rollback data và consumer

| Tác vụ | Phạm vi | Những thứ không tự thay đổi |
| --- | --- | --- |
| Rollback transform code | Pipeline build. | Serving snapshot đã publish; materialized caches. |
| Rollback active data pointer | Data product active snapshot. | External API/payment effects, emailed reports. |
| Recompute/restate dataset | New corrected output version. | Historical SLA và audit timeline cũ. |
| Refresh consumer dashboard | Dashboard/cache. | Model đã train hoặc export PDF trước đó. |
| Retrain/re-evaluate model | Model artifact mới. | Quyết định/score đã phát hành trước đó. |

Một alert–lineage system hữu ích phải ghi **which downstream artifacts require remediation**, không chỉ đưa list consumer IDs.

### 22.4. Timeliness as-of và “đã hết ảnh hưởng” không giống nhau

Nếu 120 bank IDs đến lúc 10:00 nhưng settlement deadline 08:00:

- Current keyset có thể trở thành 100% sau backfill.
- Historical `on_time_at_08:00` vẫn FAIL.
- Finance report có thể đã bỏ lỡ cutoff; cần owner đánh giá restatement.
- Risk model training có thể chạy muộn; cần biết feature as-of.
- Alert có thể được đánh dấu **source recovered**, nhưng **consumer timeliness incident** còn mở.

Không suy “alert đã xanh” đồng nghĩa mọi consumer đã được sửa.

## 23. Bảo mật, quyền dữ liệu và disclosure

### 23.1. Lineage là metadata nhạy cảm

Graph có thể cho biết hệ thống nào xử lý dữ liệu sức khỏe, thanh toán, danh tính hoặc khách hàng; chỉ riêng tên bảng/field và đường phụ thuộc có thể là thông tin nội bộ nhạy cảm. Vì vậy:

- Giới hạn quyền xem graph/alert theo tenant, asset, intended usage và need-to-know.
- Không cho một user xem source tenant B chỉ vì có thể duyệt từ shared dataset của tenant A.
- Redact/hash IDs theo chính sách; hash key dễ đoán cũng có nguy cơ bị dò.
- Ký/giám sát quyền thay đổi cạnh lineage và consumer registration; không để developer sửa graph để lẩn tránh incident route.
- Alert đến bên ngoài chỉ chứa thông tin cần để xử lý, không phơi nguồn nội bộ/PII.
- Có audit ai xem evidence, ai thay đổi consumer impact state và ai chấp thuận release.

### 23.2. Không làm lộ record lỗi khi gửi notification

Thông báo mẫu an toàn:

~~~text
Severity: HIGH
Finding: 120/1000 expected bank operation IDs missing
Asset: settlement_daily
Scope: tenant A, business date 2026-12-09
Data status: candidate blocked, active S1 retained
Potential consumers: finance_report, risk_model
Exposure: not confirmed / under investigation
Evidence: secure-ref:incident/INC-09
Action: verify source delivery and consumer deadline
~~~

**Không** gửi raw bank operation IDs, account details, settlement payload, customer email hoặc tokens tới Slack/email chung. Khi finance owner cần kiểm từng operation, cung cấp restricted evidence query theo ACL.

### 23.3. Governance có thể thay đổi hợp lệ đường consumer impact

Nếu privacy erasure/suppression có hiệu lực trước một replay, expected output **phải thay đổi theo quyền**, ngay cả khi transform pure business logic có thể tạo cùng rows. Không bắt “replay bitwise identical” rồi vô tình tái xuất dữ liệu bị cấm.

Nếu consumer không còn được phép sử dụng field, dependency graph có thể vẫn giữ **historical record** để audit nhưng active usage edge phải đóng thời gian hiệu lực. Phân biệt **historical lineage** và **permitted active dependency**.

### 23.4. Trường hợp critical

Một alert `DUPLICATE_PAYMENT_EFFECT` có evidence từ provider ledger cần route tới finance/security/incident owner có quyền, nhưng **không tự động hủy/hoàn tiền bằng một graph traversal**. Đó là business action cần protocol và approval. Graph giúp xác định ảnh hưởng, không thay nguyên tắc phân quyền hành động.

## 24. Giám sát lineage cho batch và streaming

### 24.1. Batch: manifest, cutoff và trạng thái nguồn

Với batch, expected-source registry cần bao gồm:

~~~text
required_source:
  tenant = A
  source = BANK_SETTLEMENT
  business_period = 2026-12-09
  expected_manifest_id = manifest-bank-09
  deadline = 2026-12-10 08:00 +07
  required_for_usage = financial_settlement

observed:
  manifest_state = COMPLETE
  expected_keys = 1000
  observed_distinct_keys = 880
  checker_state = COMPLETE
  data_outcome = FAIL
~~~

Nếu không có manifest và không có records, đó là **MISSING_MANIFEST/UNKNOWN**; không gọi complete-zero, cũng không tự gán số expected=0. Nếu manifest `COMPLETE` xác nhận 0 keys với quyền và scope hợp lệ, output rỗng có thể là **COMPLETE_ZERO**, còn tỷ lệ 0/0 là N/A.

### 24.2. SQL: expected source grid bắt nguồn im lặng

~~~sql
WITH required_sources(
    tenant_id, source_system, business_date,
    required_for_usage
) AS (
    VALUES
      ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
       'financial_settlement'),
      ('A','BANK_SETTLEMENT',DATE '2026-12-09',
       'financial_settlement')
),
manifest_status(
    tenant_id, source_system, business_date,
    manifest_state, expected_key_count
) AS (
    VALUES
      ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
       'COMPLETE',1000::BIGINT),
      ('A','BANK_SETTLEMENT',DATE '2026-12-09',
       'COMPLETE',1000::BIGINT)
),
observed_keys(
    tenant_id, source_system, business_date,
    observed_distinct_keys
) AS (
    VALUES
      ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
       1000::BIGINT),
      ('A','BANK_SETTLEMENT',DATE '2026-12-09',
       880::BIGINT)
)
SELECT
    r.source_system,
    m.manifest_state,
    m.expected_key_count,
    o.observed_distinct_keys,
    CASE
      WHEN m.source_system IS NULL
        THEN 'MISSING_MANIFEST'
      WHEN m.manifest_state <> 'COMPLETE'
        THEN 'MANIFEST_NOT_FINAL'
      WHEN m.expected_key_count IS NULL
        THEN 'UNKNOWN_EXPECTED'
      WHEN o.source_system IS NULL
        THEN 'NOT_OBSERVED_NEEDS_CHECK'
      WHEN m.expected_key_count = 0
       AND o.observed_distinct_keys = 0
        THEN 'COMPLETE_ZERO_WITH_MANIFEST'
      WHEN o.observed_distinct_keys
           <> m.expected_key_count
        THEN 'COUNT_MISMATCH'
      ELSE 'COUNTS_MATCH_KEYSET_NOT_YET_PROVEN'
    END AS source_measurement_hint
FROM required_sources AS r
LEFT JOIN manifest_status AS m
  ON m.tenant_id = r.tenant_id
 AND m.source_system = r.source_system
 AND m.business_date = r.business_date
LEFT JOIN observed_keys AS o
  ON o.tenant_id = r.tenant_id
 AND o.source_system = r.source_system
 AND o.business_date = r.business_date
ORDER BY r.source_system;
~~~

**Kỳ vọng:** bank = `COUNT_MISMATCH`, gateway = `COUNTS_MATCH_KEYSET_NOT_YET_PROVEN`. Query chưa thể chứng minh các IDs thực sự khớp; cần **expected keyset/checksum** và kiểm canonical business identity. Khi source absent hoàn toàn, `LEFT JOIN` giữ expected row; `INNER JOIN` thường làm source mất khỏi báo cáo.

### 24.3. Streaming: offsets và watermark không thay business completeness

Streaming dùng:

~~~text
topic/partition/offset + physical receipt identity
event_id/source_revision + logical business identity
event_time / processing_time / ingestion_time
watermark / allowed lateness
reference snapshot/as-of
consumer checkpoint, last read snapshot
window finality + retractions/restatement
~~~

`Kafka consumer lag=0` nghĩa là consumer bắt kịp broker offsets theo phạm vi đo, **không chứng minh** bank producer đã gửi đầy đủ business events hoặc join parent đã tới. Một source missing hoàn toàn có thể tạo **0 consumed events, lag=0**, nhưng business contract vẫn có expected heartbeat/manifest.

### 24.4. Event-time window và downstream notification

Nếu risk feature cửa sổ 10 phút:

~~~text
window event_time: [09:00,09:10)
allowed lateness: 5 minutes
watermark currently: 09:12
expected window finality: after 09:15
parent bank source: still PENDING
~~~

Tại 09:12, missing parent có thể là `PENDING`; không page consumer rằng dữ liệu chắc chắn sai. Sau finality/manifest authoritative mà vẫn thiếu, rule có thể `COMPLETE/FAIL`. Khi late correction đến 09:20, tạo new evaluation/revision và đánh giá model feature refresh, không sửa lại lịch sử readiness.

### 24.5. Nhiều hình thức “đã dùng dữ liệu”

Consumer exposure có thể xảy ra qua:

- Truy vấn API trực tiếp vào published snapshot.
- Dashboard auto-refresh hoặc user mở cache cũ.
- Export CSV/PDF/BI extract đã sao chép dữ liệu.
- Model training run hoặc batch feature materialization.
- Reverse ETL/webhook đẩy dữ liệu ra hệ thống đối tác.
- Alerts/rules downstream ra quyết định tự động.

Một query log từ warehouse không thể nhìn toàn bộ **exports đã chuyển ra ngoài**; cần owner/asset inventory và access/event tracking đa hệ thống, có policy bảo mật và retention rõ.

## 25. SQL: kiểm expected mandatory DQ rules và liên kết consumer

### 25.1. Quy tắc không chạy phải hiện như một gap

~~~sql
WITH expected_rules(
    asset_id, rule_id, policy_version, mandatory
) AS (
    VALUES
      ('normalized_bank','SOURCE_MANIFEST',
       'DQ-POLICY-v3',TRUE),
      ('normalized_bank','BANK_KEYSET_COMPLETE',
       'DQ-POLICY-v3',TRUE),
      ('normalized_bank','AMOUNT_RECONCILIATION',
       'DQ-POLICY-v3',TRUE),
      ('normalized_bank','OPTIONAL_DESCRIPTION',
       'DQ-POLICY-v3',FALSE)
),
rule_results(
    asset_id, rule_id, policy_version,
    measurement_state, outcome
) AS (
    VALUES
      ('normalized_bank','SOURCE_MANIFEST',
       'DQ-POLICY-v3','COMPLETE','PASS'),
      ('normalized_bank','BANK_KEYSET_COMPLETE',
       'DQ-POLICY-v3','COMPLETE','FAIL'),
      ('normalized_bank','AMOUNT_RECONCILIATION',
       'DQ-POLICY-v3','CHECK_ERROR','UNKNOWN')
)
SELECT
    e.rule_id,
    COALESCE(r.measurement_state,'MISSING_RESULT')
      AS measurement_state,
    COALESCE(r.outcome,'UNKNOWN') AS outcome,
    CASE
      WHEN r.rule_id IS NULL
        THEN 'MISSING_RESULT'
      WHEN r.measurement_state <> 'COMPLETE'
        THEN 'INCOMPLETE_VERIFICATION'
      WHEN r.outcome = 'PASS'
        THEN 'VERIFIED_PASS'
      ELSE 'NON_PASS'
    END AS gate_state
FROM expected_rules AS e
LEFT JOIN rule_results AS r
  ON r.asset_id = e.asset_id
 AND r.rule_id = e.rule_id
 AND r.policy_version = e.policy_version
WHERE e.mandatory
ORDER BY e.rule_id;
~~~

Trong ví dụ, `SOURCE_MANIFEST=PASS`, `BANK_KEYSET_COMPLETE=FAIL` và `AMOUNT_RECONCILIATION=CHECK_ERROR/UNKNOWN`. Không gộp confirmed keyset FAIL với checker technical error thành số data-invalid. Cũng không để nguồn hoặc rule biến mất khỏi dashboard chỉ vì không có result.

### 25.2. Kết nối alert đến owner route có điều kiện

~~~sql
SELECT
    c.consumer_node_id,
    n.logical_name,
    c.criticality,
    c.owner_team,
    c.oncall_route,
    c.active_input_snapshot_id,
    c.contract_deadline,
    c.usage_evidence_level
FROM dq_consumers AS c
JOIN dq_nodes AS n
  ON n.node_id = c.consumer_node_id
WHERE c.consumer_node_id IN (
    'finance-report', 'risk-model'
)
ORDER BY
    CASE c.criticality
      WHEN 'CRITICAL' THEN 1
      WHEN 'HIGH' THEN 2
      WHEN 'MEDIUM' THEN 3
      ELSE 4
    END, c.consumer_node_id;
~~~

Query trả tuyến liên hệ của **hai potential consumers** đã được xác định từ traversal, không tự suy họ đã exposed. Ở production, danh sách `IN (...)` phải đến từ **verified impact traversal cùng alert scope**, được phân quyền; không truyền IDs tùy ý từ payload thiếu xác thực.

### 25.3. Coverage của graph và rule phải đặt cạnh kết quả DQ

Một dashboard row gợi ý:

~~~text
asset: normalized_bank
business_date: 2026-12-09
DQ measurement: COMPLETE/FAIL
expected_keys: 1000
observed_keys: 880
expected_rules: 3
completed_rules: 2
technical_check_errors: 1
lineage graph: L-v3
graph_traversal: COMPLETE (within registered graph)
consumer_inventory: INCOMPLETE (one expected consumer absent)
potentially_impacted_consumers: 2 registered
confirmed_exposed_consumers: UNKNOWN / needs read evidence
release: BLOCKED
~~~

Không đặt `consumer_count=2` bên cạnh “2 hệ thống bị sai” nếu chỉ có hai dependency paths. Cần phân biệt `potentially_impacted` và `confirmed_exposed` bằng nhãn rõ.

### 25.4. SQL: chỉ báo thiếu/extra keys và thay đổi trên từng hop

Mô hình quy chiếu expected IDs từ một manifest đã kiểm, so với IDs đầu ra normalized:

~~~sql
WITH expected_bank_ids(
    tenant_id, bank_operation_id
) AS (
    VALUES
      ('A','B001'),
      ('A','B002'),
      ('A','B003'),
      ('A','B004')
),
normalized_bank_ids(
    tenant_id, bank_operation_id
) AS (
    VALUES
      ('A','B001'),
      ('A','B002'),
      ('A','B004'),
      ('A','X999')
),
missing AS (
    SELECT * FROM expected_bank_ids
    EXCEPT SELECT * FROM normalized_bank_ids
),
extra AS (
    SELECT * FROM normalized_bank_ids
    EXCEPT SELECT * FROM expected_bank_ids
)
SELECT 'MISSING' AS state, * FROM missing
UNION ALL
SELECT 'EXTRA' AS state, * FROM extra;
~~~

Kỳ vọng `MISSING B003` và `EXTRA X999`. Cùng count 4 vẫn có keyset sai. Dùng `EXCEPT` bỏ multiplicity; nếu bản ghi có nhiều occurrences hợp lệ thì phải kiểm bag/`EXCEPT ALL` hoặc GROUP counts theo grain. Để tìm **first bad hop**, chạy tương tự trên raw và normalized cùng source snapshot/authorized exclusions, sau đó đối chiếu results.

### 25.5. SQL: chốt một đường đọc được xác minh

~~~sql
SELECT
    c.consumer_node_id,
    c.active_input_snapshot_id,
    r.input_snapshot_id AS actually_read_snapshot,
    r.read_at,
    r.field_paths,
    r.evidence_ref
FROM dq_consumers AS c
JOIN dq_consumer_reads AS r
  ON r.consumer_node_id = c.consumer_node_id
WHERE c.consumer_node_id = 'finance-report'
  AND r.verified
ORDER BY r.read_at DESC;
~~~

Fixture cho finance-report đã đọc `SETTLEMENT-S1`. Nếu affected candidate là `SETTLEMENT-S2`, query **không xác nhận S2 đã bị đọc**. Tuy vậy, cần biết **logging coverage**, query caches và exports; không có read S2 trong test table không tự là proof chưa từng có S2 ở ngoài hệ thống kiểm toán.

## 26. Lỗi thiết kế alert–lineage–consumer thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cảnh báo chỉ có tên rule và số record. | Không biết source, snapshot, grain, owner, impact. | Alert envelope có scope, version, expected/observed và evidence. |
| Dùng `COUNT(*)` vật lý làm business keyset completeness. | Retry che missing IDs. | Distinct logical IDs và manifest/expected keyset. |
| Chỉ quét những nguồn đã có record. | Source im lặng biến mất khỏi dashboard. | Expected-source registry và left join. |
| Dữ liệu không có alert nên suy là tốt. | Checker có thể chưa chạy. | Expected mandatory rule instances, CHECK_ERROR/MISSING_RESULT. |
| Xem CHECK_ERROR là confirmed invalid. | Báo số lỗi giả, route sai owner. | Measurement state và data outcome riêng. |
| Xem checker timeout là PASS vì không có violations. | Release sai. | HOLD/BLOCK đối với mandatory checks. |
| Chỉ có table-level lineage và loại consumer dựa field. | False negative impact. | Field-level verified mappings hoặc UNKNOWN_FIELD_COVERAGE. |
| Cạnh graph tồn tại nên kết luận source gây lỗi. | Root-cause sai. | Per-hop reconciliation và first confirmed bad hop. |
| Graph “mới nhất” áp cho snapshot lịch sử. | False path, owner sai. | Lineage version/as-of và deployment digest. |
| Bỏ tenant/source/environment khi traverse. | Cross-tenant impact/metadata leak. | Scope binding và ACL. |
| Metadata edge NULL scope được xem như “mọi tenant verified”. | False confidence. | Explicit wildcard vs unknown, verification level. |
| Graph chỉ có các assets đã đăng ký. | Unregistered consumer vô hình. | Expected consumer inventory và coverage. |
| Graph có cycle và traversal không giới hạn. | Loop, CPU/memory exhaustion. | Cycle guard, hop/state/path budgets. |
| Truncated traversal được báo “không ảnh hưởng”. | False negative nghiêm trọng. | PARTIAL_TRAVERSAL, alert metadata gap. |
| Dùng số paths làm số impacted consumers. | Nhân blast radius. | Distinct consumer IDs cùng state. |
| Dùng lineage reachability làm proof exposure. | Gửi thông báo “đã sai” vô căn cứ. | Verified consumer read/refresh snapshot. |
| Không có read log là đã không đọc. | Che exports/caches/off-platform accesses. | Coverage của access logs + inventory, UNKNOWN khi thiếu. |
| Candidate bị block nhưng không báo consumer SLA. | Consumer dùng last-known-good quá cũ. | Song song correctness và timeliness impact. |
| Có một consumer read S1 nhưng alert S2, gọi EXPOSED. | Sai snapshot context. | Join actual consumed snapshot IDs. |
| Đặt impact=NONE khi dataset đã quarantine nhưng chưa đo output. | Không biết sanitized data đã đúng chưa. | Verify transformation/quarantine decisions. |
| Mọi alert upstream đều page toàn downstream. | Alert fatigue, người nhận sai. | Candidate impact + usage/severity/owner routing. |
| Chỉ page source owner, không báo financial consumer. | Business deadlines bị bỏ lỡ. | Multi-workstream incident routing. |
| Correlate alerts theo thời gian gần nhau. | Gộp lỗi độc lập, bỏ child incidents. | Source/scope/path evidence; hypotheses vs confirmation. |
| Fingerprint thiếu tenant/period. | Gộp incidents khác khách hàng. | Versioned, scope-aware fingerprint. |
| Fingerprint có evaluation ID. | Retry spam hàng chục alerts. | Tách fingerprint và evaluation attempts. |
| Dedupe bằng cách xóa rule evaluations. | Mất kiểm toán, metrics giả. | Immutable evaluations, group pages riêng. |
| Không version alert rule/policy. | Khó giải thích quality drift. | Rule/policy version và effective time. |
| Chuyển source correction PASS thành overwrite old FAIL. | Xóa sự thật lịch sử. | New evaluation/snapshot và resolved timeline. |
| Backfill sửa historical ready_at. | Timeliness/SLA giả. | Giữ deadline-as-of và restatement events. |
| Chỉ rollback code khi data sai. | Serving data/exports/model cũ vẫn lỗi. | Data promotion, consumer recovery tách riêng. |
| Rollback data pointer rồi tin external payment effects đã undo. | Double-charge/side-effect tồn tại. | Provider ledger, stable operation identity. |
| Dùng cùng source event ID để suy business effect unique. | Events khác nhau có thể cùng operation. | Business operation key theo contract. |
| Alert bot gửi raw identifiers và payloads. | Rò PII/secrets qua notifications. | Opaque evidence refs, ACL và redaction. |
| Coi lineage metadata là công khai. | Rò cấu trúc dữ liệu nhạy cảm. | Metadata access controls/audit. |
| Dùng critical severity chỉ vì có nhiều paths. | Đánh giá business risk sai. | Usage, confirmed exposure và hard-gate policy. |
| Một confirmed duplicate capture bị bù bởi điểm quality cao. | Release nguy hiểm. | Independent critical hard gate. |
| Incident đóng ngay khi source data PASS. | Consumer còn cache/model/report lỗi. | End-to-end consumer recovery verification. |
| Quarantine không có owner/SLA. | Lỗi tồn đọng và không ai xử lý. | Case lifecycle, escalation và evidence. |
| Không kiểm health alert router/lineage collector. | Monitoring mù nhưng dashboard xanh. | Monitoring-of-monitoring. |
| Metadata stale không làm state thay đổi. | Sai route và false negative impact. | Verified-at SLA theo edge/consumer type. |
| Không kiểm privacy erasure khi replay. | Dữ liệu bị cấm tái xuất. | Governance gate trước reprocess/publish. |

## 27. Bộ ca kiểm thử ranh giới

Mỗi test cần ghi rõ **precondition, input snapshot/graph version, expected measurement state và evidence**. Các ca sau bao gồm cả **negative tests** (cố ý gây lỗi), **chaos tests** (mất checker/metadata/transport), và **consumer-impact checks**. Không thực thi mutations có thể tạo giao dịch tài chính thật trên production.

### 27.1. Nhóm A — Đo chất lượng và nguồn dữ liệu (T01–T15)

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T01** | Bank manifest expected 1.000 IDs, normalized chỉ có 880. | COMPLETE/FAIL, missing=120, coverage=88%. |
| **T02** | Gateway 1.000 logical IDs nhưng 1.020 receipts do retry. | Logical coverage 100%; không gọi 102% completeness. |
| **T03** | Required bank source không có rows và không manifest. | MISSING_MANIFEST/UNKNOWN; không complete-zero. |
| **T04** | Manifest COMPLETE expected0, output0 có authority. | COMPLETE_ZERO; 0/0 record rate là N/A. |
| **T05** | Expected {B001,B002,B003}, observed {B001,B002,X999}. | Missing B003 và extra X999 dù counts bằng. |
| **T06** | Source raw đủ IDs, normalized mất 120 khi lọc. | First confirmed bad hop raw→normalized nếu không có exclusions hợp lệ. |
| **T07** | Raw880 và manifest expected1000. | Investigate producer/transport/ingestion, không tự quy source owner. |
| **T08** | Raw1000, accepted880, quarantine120 hợp lệ. | Không gọi mất record; verify decision partition và usable coverage. |
| **T09** | Rule amount checker timeout. | CHECK_ERROR/UNKNOWN, không confirmed amount-invalid. |
| **T10** | Mandatory DQ rule không có result. | MISSING_RESULT, release HOLD, báo coverage gap. |
| **T11** | Profile dừng sau thấy một missing key. | Confirmed FAIL + partial scan; không báo total missing=1. |
| **T12** | Source manifest PENDING trước deadline. | PENDING/UNKNOWN; không page confirmed completeness failure. |
| **T13** | Per-key E100 amount −100, E102 +100. | Aggregate khớp nhưng per-key accuracy FAIL. |
| **T14** | Two current rows same logical ID sau retry. | Uniqueness FAIL tại current grain. |
| **T15** | Bank source bank_operation_id và payment event_id khác grain. | Không so bằng IDs/số receipts trực tiếp; cần mapping. |

### 27.2. Nhóm B — Đồ thị và consumer impact (T16–T30)

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T16** | Alert ở `norm-bank`, graph đúng theo fixture. | Candidate paths tới finance-report và risk-model. |
| **T17** | `payment-api` chỉ đọc `norm-gw`. | Không reachable từ bank graph; vẫn kiểm inventory completeness. |
| **T18** | Cạnh source tenant B nhưng alert tenant A. | Không traverse cross-tenant edge. |
| **T19** | Cạnh `valid_from` sau alert as-of. | Không dùng cạnh tương lai để đánh giá lịch sử. |
| **T20** | Cạnh `valid_to = alert_as_of`. | Không còn hiệu lực trong half-open interval. |
| **T21** | Graph có chu trình A→B→C→A. | Traversal chặn loop, log cycle warning. |
| **T22** | Max hops=1 nhưng consumer sâu 3 hops. | PARTIAL_TRAVERSAL; không nói consumer an toàn. |
| **T23** | Graph có 10.000 paths, max states=100. | Giới hạn tài nguyên, báo partial và coverage gap. |
| **T24** | Một consumer có ba paths từ một alert. | Đếm một distinct consumer, giữ ba evidence paths. |
| **T25** | Field chỉ `payment_status`, alert bank-match. | Không kết luận impact nếu field lineage chưa đủ; kiểm verified mapping. |
| **T26** | Cạnh `INFERRED` giữa source và consumer. | Candidate path có, `allEdgesVerified=false`. |
| **T27** | Edge verified 60 ngày, freshness policy14 ngày. | STALE_EDGE_EVIDENCE, cần reverify. |
| **T28** | Expected consumer `unregistered-extract` thiếu node. | MISSING_CATALOG_NODE, không báo “0 consumer”. |
| **T29** | Consumer đang đọc S1; lỗi ở candidate S2. | Không confirmed S2 exposure; xét timeliness. |
| **T30** | Consumer read log xác nhận đúng S2 + affected fields. | EXPOSED candidate nếu S2 lỗi đã được publish/đọc; escalation. |

### 27.3. Nhóm C — Cảnh báo, owner và điều phối (T31–T45)

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T31** | Cùng alert fingerprint/evaluation retry ba lần. | Không page trùng; giữ attempt evidence. |
| **T32** | Cùng rule và ngày nhưng tenant khác. | Không gộp incident theo key thiếu tenant. |
| **T33** | Source correction tạo snapshot mới. | New evaluation, giữ previous FAIL audit. |
| **T34** | 4 downstream alerts cùng symptom/verified cause. | Có thể group incident, nhưng không xóa child results. |
| **T35** | API alert xuất hiện cùng lúc bank outage nhưng graph không liên quan. | Không auto group chỉ vì timestamps gần. |
| **T36** | Critical duplicate capture phát hiện khi có bank missing warning. | Critical incident riêng hoặc escalated finding, không suppress. |
| **T37** | Source owner không có on-call route. | OWNER_ROUTE_GAP và fallback/escalation. |
| **T38** | Finance consumer deadline sắp tới, candidate bị HOLD. | Thông báo freshness risk dù chưa exposed bad values. |
| **T39** | Risk model chỉ đăng ký dependency, chưa có read evidence. | POTENTIAL/UNKNOWN, không EXPOSED. |
| **T40** | Finance report verified đã refresh affected S2. | Exposure confirmed, consumer owner notified. |
| **T41** | Model đã train trên feature lỗi. | Remediation model artifact/decisions riêng sau data fix. |
| **T42** | Notification delivery failed nhưng incident created. | Delivery pending/escalation, không ghi acknowledged. |
| **T43** | Alert suppression hết hạn. | Restore alert route theo policy; giữ audit waiver. |
| **T44** | Rule policy changed mid-incident. | Re-evaluate with versions, không gọi policy drift là data fix. |
| **T45** | Incident correlation service down. | Không nuốt hard-gate incidents; route fallback và báo CHECK_ERROR. |

### 27.4. Nhóm D — Khôi phục, bảo mật và lịch sử (T46–T60)

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T46** | Bank backfill 120 IDs sau deadline. | Current complete có thể PASS; historical on-time vẫn FAIL. |
| **T47** | Source sửa, candidate revalidate PASS, consumer cache vẫn S2 lỗi. | Incident consumer recovery còn mở. |
| **T48** | Rollback active pointer về S1 sau payment effect lặp. | Data pointer không hoàn tác provider effect; reconciliation. |
| **T49** | Outbox sent xong, crash trước ACK, broker redelivery. | Stable event/operation ID, không nhân effects. |
| **T50** | Provider timeout sau có thể capture. | UNKNOWN_EFFECT; không dùng new token để retry. |
| **T51** | Consumer deadline trễ vì giữ last-known-good S1. | Timeliness incident dù correctness exposure chưa confirmed. |
| **T52** | Alert bot gửi raw bank IDs và PII vào chat chung. | Privacy/security violation, redact và kiểm access. |
| **T53** | Tenant A user duyệt graph tenant B. | Access blocked/audited, không leak metadata. |
| **T54** | Erasure có hiệu lực trước replay. | Suppress dữ liệu bị cấm dù old snapshot hợp lệ lúc trước. |
| **T55** | Graph updated sau incident, lịch sử không giữ. | LINEAGE_VERSION_GAP, không dùng current graph thay historical. |
| **T56** | Quarantine case không có owner và SLA. | Lifecycle/ownership gap, escalation. |
| **T57** | Dashboard invalid count = 0 vì checker không chạy. | CHECK_ERROR/mandatory coverage gap, không green. |
| **T58** | Có 1 confirmed critical wrong business effect trong 1M events. | Hard gate và incident dù rate rất nhỏ. |
| **T59** | DQ source PASS nhưng exported PDF sai chưa thu hồi. | Consumer remediation/restatement pending. |
| **T60** | Source fixed, all checks PASS, nhưng consent withdrawn. | Privacy governance vẫn BLOCK; không release. |

### 27.5. Những phép thử meta quan trọng

Các test trên nên có thêm **mutation checks**: xóa một edge, thay `tenant_scope`, sửa một read snapshot ID, chặn checker, thêm một duplicate consumer path, làm policy version cũ, thay manifest expected count. Bộ kiểm đủ mạnh phải thay đổi outcome/uncertainty đúng khi mutation tác động tới evidence.

Một test chỉ assert số reachable nodes không đổi là quá yếu: chỉ cần sửa field mapping hay consumer snapshot mà cùng số nodes, đánh giá impact có thể sai hoàn toàn. Kiểm **đường path, scope, evidence level, as-of, read version và owner route** theo từng ca.

## 28. Bài tập thực hành

### Bài tập A — Cảnh báo keyset thiếu và tìm bước đầu tiên sai

Một bank source có manifest `COMPLETE` cho 1.000 operation IDs trong tenant A, business date 09/12. Bộ đánh giá `BANK_KEYSET_COMPLETE` trên `normalized_bank` chỉ thấy 880 IDs. Hai giả thuyết:

~~~text
Case H1:
  manifest expected IDs: 1000
  raw_bank IDs:          1000
  normalized_bank IDs:    880
  quarantine IDs:           0

Case H2:
  manifest expected IDs: 1000
  raw_bank IDs:           880
  normalized_bank IDs:    880
  quarantine IDs:           0
~~~

**Yêu cầu:**

1. Tính số keys thiếu và keyset coverage ở normalized.
2. Trong H1, hop nào là **first confirmed bad hop** nếu mapping raw→normalized được duyệt là 1:1 không filter?
3. Trong H2, có thể khẳng định bank producer làm thiếu data không? Cần thêm evidence gì?
4. Nếu H1 có 120 quarantine cases hợp lệ, kết luận “120 records bị mất” còn đúng không?
5. Source manifest missing hoàn toàn thì measurement state/outcome là gì?
6. Xác định ba owner cần tham gia và trách nhiệm riêng.
7. Gợi ý các trường evidence buộc có cho incident.
8. Nếu correction sau deadline giúp raw và normalized đủ 1.000, historical SLA được cập nhật thế nào?

### Bài tập B — Đồ thị lineage và consumer impact

Cho đồ thị:

~~~text
bank_source -> raw_bank -> normalized_bank
                                  |
                                  v
                            settlement_daily
                             /         \
                            v           v
                       finance_report  risk_features
                                           |
                                           v
                                       risk_model

payment_source -> normalized_payments -> payment_api
                                  |
                                  +----> settlement_daily
~~~

Alert ở `normalized_bank`, tenant A, snapshot S2 chưa publish; finance report đã đọc settlement S1; risk model mới có registered dependency.

**Yêu cầu:**

1. Liệt kê **candidate consumers** reachable từ alert trong graph.
2. Vì sao `payment_api` không nằm trong reachability của graph ví dụ, nhưng vẫn cần kiểm expected consumer inventory?
3. Finance-report có được gọi `EXPOSURE_CONFIRMED` không? Vì sao?
4. Risk-model có được gọi confirmed affected không?
5. Nếu graph chỉ table-level mà finance report đọc `net_amount`, còn lỗi ở `bank_match_status`, có được loại finance khỏi danh sách ngay không?
6. Nếu graph có thêm cạnh hợp lệ `risk_features→normalized_bank` tạo cycle, cần bảo vệ traversal thế nào?
7. Nếu truy vấn bị cắt ở maxHops=2 trong khi risk_model cách 3 hops, kết quả nào phải được gắn?
8. Xác định consumer có thể chịu **timeliness impact** dù không đọc snapshot lỗi.

### Bài tập C — SQL và Java bảo vệ graph metadata

Đội platform có PostgreSQL catalog với `dq_nodes`, `dq_edges`, `dq_consumers` và `dq_consumer_reads`. Một job traversal không filter tenant, trả consumer tenant B khi alert của tenant A. Ngoài ra một edge `DISCOVERED` 40 ngày tuổi vẫn được coi VERIFIED; inventory không khai báo một consumer external extract.

**Yêu cầu:**

1. Chỉ ra ba lỗi thiết kế độc lập.
2. Viết điều kiện SQL để lọc tenant, environment, lineage version và time-effective edge.
3. Giải thích vì sao edge `NULL source_scope` không thể tự được coi là verified mọi source.
4. Viết kiểm tra danh sách expected consumers so với registered nodes bằng `LEFT JOIN`.
5. Sửa Java traversal để trả `traversalComplete=false` khi bị maxHops hoặc maxStates chặn.
6. Nếu `consumerInventoryComplete=false`, có thể đưa `NOT_IMPACTED` cho mọi consumer không thấy không?
7. Nêu cách lưu graph history/as-of.
8. Đề xuất hai mutations cho unit tests phát hiện false negative blast radius.

### Bài tập D — Correlation, owner và notification

Một incident tạo:

~~~text
A1 raw_bank missing 120/1000
A2 normalized_bank missing 120/1000
A3 settlement bank-match incomplete
A4 risk_model feature stale
A5 payment_api latency high at same timestamp
~~~

Giả sử A1–A4 có path/evidence cùng bank source, còn A5 chỉ đọc gateway status. Có ba teams: bank-source, data-ingestion, risk-ml, và một finance-reporting team cần latest settlement trước 08:00.

**Yêu cầu:**

1. Alerts nào có thể được nhóm tạm vào cùng incident? Điều kiện gì để confirmed grouping?
2. Vì sao A5 không nên tự gộp chỉ vì cùng thời điểm?
3. Thiết kế fingerprint để retry A2 không page lại nhưng alert tenant B không bị gộp vào tenant A.
4. Nêu kỹ thuật routing phù hợp cho source owner, pipeline owner, consumer owners.
5. Viết thông báo ngắn cho finance report owner khi candidate v2 bị chặn, họ mới đọc v1.
6. Nếu A4 là feature stale trước deadline của model, loại ảnh hưởng nào cần báo?
7. Nếu correlation service ngừng hoạt động, hệ thống giữ được gì?
8. Cần lưu những acknowledgment/audit fields nào?

### Bài tập E — Stream window, source im lặng và SLA

Một pipeline window theo event time `[09:00,09:10)`, allowed lateness 5 phút. Tại 09:12, bank source chưa đến và không có heartbeat; tại 09:16 vẫn không có manifest, một checker timeout; lúc 09:20 source đưa correction. Consumer risk_model phải refresh lúc 09:18.

**Yêu cầu:**

1. Tại 09:12 có nên confirmed FAIL parent missing không? Vì sao?
2. Tại 09:16 thiếu manifest có thể được phân loại ra sao?
3. Checker timeout có phải “0 invalid” không?
4. Kafka lag=0 có chứng minh source đủ không?
5. Correction lúc 09:20 ảnh hưởng current completeness và historical on-time thế nào?
6. Risk_model không đọc feature lỗi nhưng refresh deadline 09:18 bị trễ: phân loại impact gì?
7. Graph cần edge/snapshot window metadata gì để tránh gửi nhầm alert?
8. Phác thảo dashboard với expected vs observed source/rule/consumer refresh.

### Bài tập F — Replay, export và privacy

Một báo cáo tài chính đã export PDF từ `SETTLEMENT-S2` trước khi phát hiện amount discrepancy. Data platform đã sửa source và publish `SETTLEMENT-S3`, nhưng PDF đã được gửi cho đối tác. Một outbox event đã gửi rồi crash trước ACK; provider payment trả timeout. Sau đó khách hàng yêu cầu suppression/erasure.

**Yêu cầu:**

1. Khi S3 đúng, có thể đóng incident về finance report ngay không?
2. Cần xác định những downstream artifacts nào?
3. Dữ liệu đã export ngoài warehouse có tự cập nhật khi đổi active snapshot không?
4. Để tránh double effect, cần dùng những identity keys và ledger nào?
5. Provider timeout nên có state gì, vì sao không dùng token mới?
6. Suppression/erasure có thể khiến output replay khác original dù business input giống không?
7. Alert/evidence phải lưu thế nào để vừa audit được vừa không lộ PII?
8. Ai nên tham gia quyết định restatement/compensation/notification?

### Bài tập G — Thiết kế hệ thống giám sát đầy đủ

Một nền tảng dữ liệu có 50 sources, 200 datasets, 800 consumers, hàng nghìn rule instances và cả batch/stream jobs. Hiện tại:

~~~text
expected mandatory DQ rule instances: 2000
completed mandatory evaluations:       1960
confirmed failed instances:               12
CHECK_ERROR:                               20
PENDING:                                   10
MISSING_RESULT:                            10

expected consumer registrations:         800
registered consumers:                    760
consumers with verified read coverage:   600

alert lineage traversal:
  registered reachable consumers:         35
  confirmed reads of affected snapshot:    4
  traversal reached maxStates cap:       true
~~~

**Yêu cầu:**

1. Tính mandatory evaluation completion coverage.
2. Tính registered consumer coverage và verified read coverage theo expected 800.
3. Có thể công bố `35 impacted consumers` như confirmed business failure không?
4. Đánh giá `traversalComplete` và rủi ro không tìm được consumers.
5. Phân biệt confirmed failed rule instances, checker errors, pending, missing results.
6. Thiết kế impact states và routing policy phù hợp.
7. Đề xuất schema data model cùng ít nhất 10 metrics/SLIs và evidence versioning.
8. Đưa ra kế hoạch kiểm thử 3 cấp: unit graph traversal, integration source/consumer inventory, chaos incident/replay.
9. Chọn hai critical gates không được bù bằng weighted quality score.
10. Nêu cách đo hiệu quả vận hành mà không tối ưu đơn thuần “số alert càng ít càng tốt”.

## 29. Gợi ý đáp án và cách đối chiếu

### Đáp án A — Nguồn gốc và first bad hop

1. `1000−880=120 IDs` thiếu; normalized keyset coverage = `880/1000=88%`, **nếu** expected set/observed identity là cùng business grain và manifest authoritative. Count alone chưa chứng minh exact keyset, nhưng thiếu ít nhất 120 nếu observed unique keys nằm trong expected; nếu có extra keys, cần so hai hướng.
2. Trong H1, khi **raw keyset thực sự trùng expected keyset** và transformation 1:1/no-filter, raw→normalized là hop đầu tiên confirmed không bảo toàn keyset. Nếu chỉ biết raw `COUNT(DISTINCT)=1000` mà không kiểm IDs, chưa chứng minh raw đúng hoàn toàn; phải so `EXCEPT` hai hướng trước.
3. **Không.** Có thể bank producer thiếu, broker/file delivery thiếu, connector ingestion mất partitions, parser drop events hoặc snapshot chưa final. Kiểm source delivery manifests/checksums, raw file references/offsets, intake errors, source heartbeat và raw-vs-manifest IDs.
4. Nếu 120 current events được **quarantine hợp lệ** với reason/evidence và policy cho loại, dữ liệu có thể không bị **silent drop**. Khi đó accepted coverage có thể 88% và **usable completeness dưới ngưỡng**, nhưng decision partition 1.000/1.000 vẫn đúng; kiểm quarantine IDs, không cộng quarantine với missing.
5. Không có source manifest: `MISSING_MANIFEST` và outcome `UNKNOWN/INCOMPLETE_EXPECTATION`. Có thể `PENDING` trước deadline hoặc `CHECK_ERROR` nếu checker/source registry lỗi; không tự gọi FAIL/COMPLETE_ZERO khi chưa có evidence.
6. **Bank source owner** xác minh delivery; **ingestion/transform owner** kiểm first bad hop; **data quality/settlement steward** xác định policy/quarantine và business release. Consumer owner tham gia nếu có deadline/impact.
7. `tenant,source,business_date,source_manifest_id,expected_keyset_ref,input/output_snapshot_id,transform_version,policy_version,rule_id,evaluation_id,measurement_state,outcome,missing/extra_count,first_bad_hop_evidence_ref,owner,detected_at,decision,consumer_impact_state`.
8. Tạo `EVAL-2` trên corrected source snapshot, current completeness có thể PASS; giữ historical `on_time_at_deadline=FAIL` nếu đến sau cutoff. Incident consumer recovery cần xác minh refresh/restatement riêng.

### Đáp án B — Reachability và phơi nhiễm

1. Candidate consumers: **finance_report** và **risk_model** từ `normalized_bank→settlement_daily`. Nếu `risk_features` là data asset, nó là downstream intermediate, chưa phải business consumer. Có thể có một hoặc nhiều paths; đếm consumers distinct.
2. `payment_api` chỉ nối từ gateway branch trong graph hiện tại nên không reachable từ bank branch. Tuy nhiên expected inventory có thể thiếu edge/consumer; phải xác minh completeness/metadata version trước kết luận `NOT_IMPACTED_VERIFIED`.
3. **Không.** Read evidence của finance là settlement S1; bank alert ảnh hưởng candidate S2 chưa publish. Trạng thái hợp lý là `POTENTIAL_DEPENDENCY`/`BLOCKED_BEFORE_USE` khi publish gate đã verified, đồng thời đánh giá **freshness deadline**.
4. **Không.** Registered dependency của risk_model chưa là verified read/refresh affected snapshot, nên `POTENTIAL/UNKNOWN_EXPOSURE`. Có thể bị trễ training.
5. **Không.** Table-level path chưa đủ để chứng minh lỗi bank-match không ảnh hưởng net_amount. Cần field transformation mapping, join semantics và per-key output accuracy evidence; cho đến đó giữ uncertainty.
6. Dùng path set/array để không revisit node, giới hạn depth/states và log cycle. Feedback loop có thể đúng nghiệp vụ nhưng phải kiểm graph/version semantics riêng, không lặp vô hạn.
7. `PARTIAL_TRAVERSAL` hoặc `traversalComplete=false`; thiếu risk_model trong result không chứng minh không có dependency.
8. Finance_report có thể bị trễ dữ liệu kỳ mới khi S2 bị HOLD; risk_model cũng có thể bị trễ feature refresh dù chưa nhận dữ liệu sai.

### Đáp án C — Metadata scopes và traversal

1. Lỗi thứ nhất **cross-tenant traversal** do thiếu scope; thứ hai **tin discovered/stale edge là verified**, thứ ba **consumer inventory incomplete** tạo false negative blast radius.
2. Ví dụ điều kiện cho một alert đã chọn:

   ~~~sql
   SELECT e.*
   FROM dq_edges AS e
   JOIN dq_alerts AS a
     ON a.alert_id = 'alert-bank-09'
   WHERE e.lineage_version = a.lineage_version
     AND e.environment = 'prod'
     AND e.valid_from <= a.detected_at
     AND (
       e.valid_to IS NULL
       OR a.detected_at < e.valid_to
     )
     AND (
       e.tenant_scope IS NULL
       OR e.tenant_scope = a.tenant_id
     )
     AND (
       e.source_scope IS NULL
       OR e.source_scope = a.source_system
     );
   ~~~

   **Lưu ý:** NULL scope trong ví dụ nghĩa là edge **chưa bị loại**, chứ **không** là permission/lineage proof cho mọi scope. Production cần xác nhận NULL=explicit wildcard hay unknown và ACL riêng.
3. NULL có thể do thiếu mapping, không phải wildcard đã được phê duyệt. Đi qua một edge unknown để tạo candidate nhưng gắn `scopeVerified=false`, escalate metadata gap và không gọi path fully verified.
4. Dùng expected inventory độc lập:

   ~~~sql
   WITH expected_consumer(node_id) AS (
     VALUES ('finance-report'),
            ('risk-model'),
            ('unregistered-extract')
   )
   SELECT x.node_id,
          CASE
            WHEN n.node_id IS NULL
              THEN 'MISSING_REGISTRATION'
            ELSE 'REGISTERED'
          END AS state
   FROM expected_consumer AS x
   LEFT JOIN dq_nodes AS n
     ON n.node_id = x.node_id
    AND n.node_kind = 'CONSUMER';
   ~~~

5. Nếu phát hiện có outgoing edges nhưng `maxHops` đã đạt, đặt `traversalComplete=false`; nếu queue chưa hết nhưng state budget hết, cũng false. Trả reason `MAX_HOPS/MAX_STATES` và tiếp tục điều tra khi rủi ro cao.
6. **Không.** Để `UNKNOWN_LINEAGE_COVERAGE` hoặc `POTENTIAL` tùy scope. `NOT_IMPACTED_VERIFIED` cần đủ graph, edges và field/snapshot evidence loại trừ hợp lệ.
7. Version edges/nodes có hiệu lực half-open intervals, deployment/code digest, graph version, metadata verified/observed timestamps, source/output snapshot IDs và immutable historical graph manifest.
8. Mutation 1 xóa edge `norm-bank→settlement`, expected: traversal không còn paths nhưng **inventory coverage check** phải báo gap. Mutation 2 đổi tenant A→B hoặc validFrom sau alert, expected: không traverse; nếu graph thiếu coverage phải còn uncertainty. Thêm mutation thứ ba đổi read snapshot S1→S2, chỉ **exposure** mới đổi.

### Đáp án D — Nhóm alerts và người nhận

1. A1–A4 có thể là **candidate incident group** cùng bank source/period nếu paths liên quan và evidence symptoms phù hợp. Chốt confirmed grouping sau per-hop reconciliation/source evidence, không chỉ vì cả bốn đều đỏ.
2. A5 chỉ từ gateway status, latency có thể do API riêng; graph và business symptoms không chứng minh bank cause. Correlation chỉ theo timestamp là false causal inference.
3. Fingerprint gồm version, environment, tenant, rule ID, asset, business period, source, snapshot/policy và optional rule instance; không cho `evaluation_id` vào dedup key. Tenant B có fingerprint khác tenant A.
4. Bank source owner nhận trách nhiệm manifest/delivery; ingestion owner kiểm raw/normalized transformations; risk-ml nhận feature refresh/consumer SLA; finance-reporting nhận thông báo deadline/correctness, release owner giữ candidate. Một incident commander điều phối criticals.
5. Ví dụ: “Kỳ 09/12 của tenant A: bank keyset 880/1000, candidate settlement S2 đang bị chặn; báo cáo hiện vẫn dùng S1, chưa xác nhận đọc dữ liệu sai nhưng có nguy cơ không kịp deadline 08:00. Không sử dụng S2; nhóm settlement đang revalidate theo evidence secure-ref:INC-09.”
6. **Timeliness/availability impact** có thể confirmed khi deadline thực sự bị vượt; chưa được gọi wrong-feature exposure nếu không có read evidence.
7. Giữ immutable rule evaluations, incident evidence, fallback pager cho critical hard gates và cảnh báo `CORRELATOR_CHECK_ERROR`. Không tự suppress mọi alerts vì nhóm không tạo được.
8. `alert_id,incident_id,group_key,owner_route,notification_id,delivery_attempt,status,delivered_at,acknowledged_at,ack_actor,scope/version,evidence_ref,suppression_reason/expiry,escalation_level`.

### Đáp án E — Window và deadline

1. 09:12 chưa hết allowed lateness 5 phút sau 09:10; thiếu parent có thể `PENDING`, không confirmed orphan khi source chưa final.
2. 09:16 đã qua giả định finality time 09:15, nhưng **không có manifest**: ghi `SOURCE_NOT_READY/MISSING_MANIFEST` và source SLA violation nếu policy coi đến hạn. Chưa thể khẳng định số exact missing business IDs nếu không có authoritative expected set.
3. Timeout là `CHECK_ERROR/UNKNOWN`, không là `0 invalid` hay dữ liệu confirmed FAIL.
4. Không. Kafka lag=0 chỉ nói đã đọc broker messages đang hiện hữu; không chứng minh producer đã tạo/gửi đủ operations.
5. Correction 09:20 có thể làm **current completeness** đạt, nhưng **historical on-time at 09:18 model refresh deadline** hoặc window 09:15 không được sửa thành PASS. Lưu EVAL cũ và mới.
6. Risk_model có **timeliness breach** dù chưa confirmed wrong-value exposure. Consumer owner cần biết delayed feature and fallback policy.
7. `event_time/window_start/end, watermark, allowed_lateness, source/reference snapshot, graph version, tenant, producer delivery state, consumer feature as-of, last refresh/read`.
8. Dashboard có expected source scopes vs actual, manifest/watermark, keyset results, mandatory checker completion/errors, graph freshness, candidate vs active snapshot, consumer read/refresh status và SLA deadline.

### Đáp án F — Export, side effects và quyền

1. **Không.** Source/data repair PASS không sửa PDF đã export hoặc quyết định bên ngoài dùng số tiền sai; incident consumer recovery còn cần kiểm.
2. PDF exports, BI caches, API responses, email attachments, reverse ETL deliveries, model features/artifacts, business decisions; đánh giá những thứ thực có read evidence.
3. Không. Đổi warehouse active snapshot không tự xóa hay thay thế bản copy đã gửi. Cần owner/recipient notification, restatement/versioned correction theo quy trình.
4. Dùng transport receipt identity, stable event/version ID, stable outbox message ID, **business operation key** và provider idempotency/reconciliation ledger. Không tạo payment operation mới chỉ để tránh redelivery trùng.
5. `UNKNOWN_EFFECT` khi timeout sau khả năng provider đã thực hiện lệnh; tra provider/ledger theo stable token trước retry. Token mới có thể double-charge.
6. Có. Suppression/erasure có thể yêu cầu output hiện tại không còn dữ liệu cũ; property “replay bitwise identical” phải có permission-as-of precondition và governance override.
7. Dùng opaque refs, redacted reason/snapshot IDs, scope-limited ACL, versioned audit, retention và access logs. Không gửi raw PII trong alert/pager.
8. Finance/reporting owner, data product/release owner, source steward, privacy/security owner, và payment operations/provider owner tùy tính chất; compensation có thể cần phê duyệt tài chính/pháp lý.

### Đáp án G — Kết quả đo và coverage

1. `mandatory_evaluation_coverage=1960/2000=98%`. Có 40 instances **chưa complete**: 20 CHECK_ERROR + 10 PENDING + 10 MISSING_RESULT. `12 confirmed fails` là một phần của **1960 completed**, không cộng vào 40.
2. `consumer_registration_coverage=760/800=95%`; `verified_read_coverage=600/800=75%` theo expected inventory; nếu 600 đều nằm trong 760 registered, coverage trong registered=`600/760≈78,95%`.
3. **Không.** 35 là **registered reachable candidate consumers** qua graph có giới hạn; bốn verified reads chỉ chứng minh sử dụng affected snapshot ở 4 consumers (cần field/context và business effect check). Không được báo 35 confirmed wrong-business decisions.
4. `traversalComplete=false` do đạt `maxStates`. Có thể bỏ sót consumers sâu/nhánh khác; kết hợp 40 unregistered consumers và thiếu read logs thì `UNKNOWN_COVERAGE` nghiêm trọng.
5. `12 confirmed FAIL` là những rule instances có evidence vi phạm; 20 CHECK_ERROR không đo được; 10 PENDING chờ điều kiện; 10 MISSING_RESULT không có evaluation. Không cộng cả bốn loại thành “52 invalid records”.
6. Impact states `POTENTIAL_DEPENDENCY, BLOCKED_BEFORE_USE, EXPOSED_CONFIRMED, UNKNOWN_LINEAGE_COVERAGE, NOT_IMPACTED_VERIFIED`; tuyến điều tra technical theo source/transform owner, tuyến business theo critical consumer, tuyến metadata theo catalog owner. Critical source/payment effects có hard gate/incident commander.
7. Schema cần `nodes,edges,graph_versions,asset_snapshots,source_manifests,expected_rules,rule_results,alerts,incidents,consumer_contracts,consumer_reads,impact_assessments,notifications`. Metrics: required-source coverage, keyset coverage, rule completion, CHECK_ERROR, missing results, verified-edge coverage, consumer registration/read coverage, candidate/exposed consumers, lineage traversal partial rate, alert-to-ACK, alert-to-impact-map, consumer notification delay, last-known-good age, historical SLA, quarantine backlog.
8. **Unit:** Java graph traversal scope/cycle/cap tests. **Integration:** PostgreSQL fixtures, source/consumer expected registries, read/snapshot evidence, alert routing. **Chaos:** checker/catalog outage, missing source, delayed event, Kafka redelivery, outbox ACK loss, simultaneous publish/corrective replay.
9. Hai critical gates: **confirmed duplicate payment effect** và **unapproved privacy/erasure disclosure**. Trong financial settlement còn có source completeness/amount reconciliation hard gates. Weighted score không được bù critical violation.
10. Đo time-to-detect, time-to-impact-map, notification ACK, coverage của nguồn/rules/lineage/consumers, false positives đã điều tra, missed critical incidents, recovery time và historical deadline breaches; không chỉ tối thiểu hóa số thông báo vì im lặng do monitoring hỏng là thất bại.

## 30. Checklist triển khai cảnh báo có lineage và consumer impact

### 30.1. Dữ liệu nguồn và phép đo

- [ ] Có **expected-source registry** theo tenant/source/business period/intended usage, không chỉ bảng nguồn đã có rows.
- [ ] Có manifest/checksum/expected keyset hoặc expected count có authority; phân biệt count-level và keyset-level coverage.
- [ ] Mỗi DQ rule có dimension, grain, numerator/denominator, threshold, policy version, owner và applicability.
- [ ] Gắn input/source/reference/output snapshot IDs và verification-as-of vào measurement.
- [ ] Phân biệt **physical receipts, event revisions, current logical keys, business operations và quarantine cases**.
- [ ] Không dùng số retry/transport records để tăng business keyset coverage.
- [ ] Ghi đầy đủ measurement state: `COMPLETE, PENDING, CHECK_ERROR, PARTIAL_WITH_CONFIRMED_FAIL`.
- [ ] Không biến `CHECK_ERROR/MISSING_RESULT` thành `PASS` hay confirmed data-invalid.
- [ ] Có expected mandatory rule instances độc lập với các results đã chạy.
- [ ] Bảo tồn evidence về vi phạm đã được xác nhận dù scan partial, không bịa tổng count.
- [ ] Có guard khi source vắng hoàn toàn, và `COMPLETE_ZERO` chỉ khi manifest xác nhận.

### 30.2. Graph lineage/provenance

- [ ] Node identities tách logical asset, physical environment, snapshot/version và consumer.
- [ ] Edge direction upstream→downstream được định nghĩa thống nhất.
- [ ] Có edge type, field paths, transform/code/reference version và evidence refs.
- [ ] Có thời gian hiệu lực `[valid_from,valid_to)`, graph version và metadata verified-at.
- [ ] Tenant/source/environment scope được kiểm, không cross-tenant traversal.
- [ ] Unknown/wildcard scope có ngữ nghĩa riêng, không tự coi NULL là verified all.
- [ ] Có verified-runtime/contract/discovered/inferred evidence levels; không áp nhãn verified sai.
- [ ] Độ bao phủ expected nodes/edges/consumers đo theo inventory độc lập.
- [ ] Có metadata freshness/SLA theo loại edge và catalog owner.
- [ ] Graph traversal có cycle guard, maxHops/maxStates và `PARTIAL_TRAVERSAL`.
- [ ] Một consumer qua nhiều paths được đếm một khi tính distinct consumers.
- [ ] Lưu path/evidence IDs để truy lại mỗi hop, không chỉ số hops.
- [ ] Có bản historical graph/edge snapshot để phân tích incidents cũ.

### 30.3. Consumer contracts và ảnh hưởng

- [ ] Consumer registration có type, owner, on-call, intended usage, criticality và deadline.
- [ ] Có field/metric dependency cho các usages quan trọng hoặc báo rõ table-level uncertainty.
- [ ] Có active input snapshot và verified read/refresh logs khi cần kết luận exposure.
- [ ] Có coverage của read logs/exports/caches/off-platform dependencies.
- [ ] Reachability được gắn `POTENTIAL`, không biến thành `EXPOSURE_CONFIRMED` không chứng cứ.
- [ ] Consumer chưa đọc candidate nhưng mất SLA được đánh giá **timeliness impact** riêng.
- [ ] Business effect confirmed cần decision/operation evidence ngoài graph.
- [ ] Unknown consumer/path coverage không được chuyển thành `NOT_IMPACTED`.
- [ ] Có mapping consumer artifacts cần sửa: report/cache/export/model/API/feature.
- [ ] Có owner sign-off khi restatement, retraining hoặc thông báo đối tác.

### 30.4. Alert correlation và incident routing

- [ ] Alert fingerprint có tenant/source/asset/rule/policy/snapshot/window và version.
- [ ] Evaluation retry không spam page; mỗi evaluation vẫn có immutable history.
- [ ] Group key và incident ID tách khỏi fingerprint.
- [ ] Correlation không chỉ dựa timestamps; có lineage/symptom/source evidence.
- [ ] Critical finding độc lập không bị suppress vì đã có một upstream warning.
- [ ] Owner routes có primary/backup/on-call SLA và escalation khi vắng owner.
- [ ] Có tuyến technical investigation, business impact và metadata uncertainty.
- [ ] Thông báo chỉ nêu điều đã xác minh, consumer impact state và action cụ thể.
- [ ] Notification delivery/ACK được theo dõi, không gọi “đã nhận” khi gửi thất bại.
- [ ] Suppressions/waivers có scope, người duyệt, lý do và ngày hết hạn.
- [ ] Có fallback khi alert router/correlation/catalog bị outage.

### 30.5. Phục hồi, release và dữ liệu nhạy cảm

- [ ] Candidate bị FAIL/CHECK_ERROR mandatory không được promote; last-known-good giữ lại.
- [ ] Sửa source/transform rồi **revalidate theo từng hop**, không chỉ nhìn output rows.
- [ ] Backfill tạo source/output/evaluation versions mới, không overwrite lịch sử.
- [ ] Historical deadline và `ready_at` cũ được giữ, không sửa giả SLA.
- [ ] Nếu consumer đã exposed, kiểm refresh/restate/caches/exports/model artifacts.
- [ ] Rollback data pointer không được coi như undo external money/email side effects.
- [ ] Retry/replay có stable logical and business operation identities, inbox/outbox/ledger reconciliation.
- [ ] Privacy suppression/erasure kiểm trước replay và publish.
- [ ] Lineage/alert/evidence metadata có ACL theo tenant/intended usage.
- [ ] Notifications không mang raw PII, credentials hoặc complete payloads.
- [ ] Có audit người truy cập, thay đổi impact verdict và phê duyệt release.
- [ ] Incident chỉ đóng khi cả data revalidation và consumer recovery đã được xử lý theo policy.

### 30.6. Quan sát hệ thống giám sát

- [ ] Có SLI cho **expected source coverage**, **mandatory evaluation coverage** và **consumer inventory coverage**.
- [ ] Có tỷ lệ graph/edge verified, tuổi metadata và traversal partial count.
- [ ] Theo dõi candidate vs exposed consumers có **distinct IDs**, không đếm paths như consumers.
- [ ] Theo dõi alert-to-ack và alert-to-impact-map latency theo severity.
- [ ] Theo dõi notification delivery success, owner escalation và unresolved consumer recovery.
- [ ] Theo dõi last-known-good age, data ready lag và historical SLA breaches.
- [ ] Có alert cho checker/lineage collector/router outage, không để “không có alert” thành “mọi thứ tốt”.
- [ ] Có regression/mutation/chaos tests sau mỗi incident nghiêm trọng.

## 31. Mini-project: dựng hệ thống alert–lineage–consumer trên dữ liệu giả

### 31.1. Đầu vào và phạm vi

Sử dụng các `TEMP TABLE` PostgreSQL ở mục 13–14 trong môi trường test; dùng Java 17+ ở mục 20. Dự án không yêu cầu kết nối dữ liệu thật hay gửi tin nhắn cho on-call thật.

### 31.2. Các bước thực hành

1. Chạy fixtures cho các sources, datasets, consumers và alert bank keyset 880/1000.
2. Thực thi truy vấn upstream/downstream, lưu `dependency_path` cho từng consumer có thể chịu ảnh hưởng.
3. Cố tình thêm một edge `risk-model→norm-bank` tạo cycle; xác minh traversal dừng, ghi warning, không treo.
4. Đổi edge `tenant_scope` từ A sang B; xác minh graph alert tenant A không còn traverse qua edge ấy.
5. Đặt `valid_to` trước detected_at; kiểm historical traversal loại edge đúng.
6. Tạo consumer read cho `SETTLEMENT-S2` và kiểm `EXPOSURE_CONFIRMED` chỉ khi `verified=true`, field/snapshot scope liên quan.
7. Xóa registration của một expected consumer **trong fixture mô phỏng**; query inventory phải báo missing, không kết luận blast radius giảm an toàn.
8. Mô phỏng checker amount `CHECK_ERROR` và source bank `MISSING_MANIFEST`; release gate giữ HOLD, không tạo data-invalid count giả.
9. Mô phỏng bank correction S3 khôi phục 1.000 keys; tạo evaluation mới, giữ old FAIL, xác minh consumer data/timeliness recovery riêng.
10. Xuất một báo cáo incident chỉ chứa aggregate counts, evidence refs, owner routes và impact states; không chứa raw bank operation IDs/PII.

### 31.3. Tiêu chí đạt

Một mini-project tốt phải chứng minh:

~~~text
1. 120 missing bank keys -> COMPLETE/FAIL (when manifest verified).
2. Upstream path finds bank dependencies but does NOT claim root cause.
3. Downstream paths identify potential finance/risk consumers.
4. Candidate S2 not published -> no automatic confirmed exposure.
5. Missing graph/consumer metadata -> UNKNOWN_COVERAGE, not SAFE.
6. Technical CHECK_ERROR != confirmed invalid data.
7. One consumer reached by two paths counted once.
8. Owner routing includes technical and business responsibilities.
9. Correction has new version; historic FAIL/SLA retained.
10. No PII exposed; no real financial side effects executed.
~~~

## 32. Tổng kết quan hệ nguồn – cảnh báo – consumer

Một hệ thống giám sát dữ liệu đáng tin cần **chuỗi chứng cứ**:

\[
\text{Expected source + scope}
\rightarrow \text{DQ measurement}
\rightarrow \text{Lineage candidates}
\rightarrow \text{Consumer usage evidence}
\rightarrow \text{Impact decision + action}.
\]

Các mũi tên là các bước **xác minh**, không phải suy luận nguyên nhân tự động. Nếu thiếu một đoạn, phải ghi uncertainty và route tới owner phù hợp.

**Những điều cần nhớ:**

- **Một cảnh báo có giá trị khi liên kết được nguồn, biến đổi, snapshot và consumer.** Rule ID/số lỗi đơn lẻ không đủ điều tra.
- **Lineage dependency không phải causality.** Upstream traversal tạo hypotheses; per-hop reconciliation mới xác minh first bad hop.
- **Reachable consumer không đồng nghĩa exposed consumer.** Cần active/read/refresh/export evidence và field/scope/window matching.
- **Metadata thiếu không chứng minh an toàn.** Có expected asset/consumer inventories, freshness và traversal-completeness states.
- **Alert có thể FAIL khi candidate chưa publish.** Khi đó correctness exposure có thể chưa xảy ra, nhưng timeliness của consumer vẫn có thể bị ảnh hưởng.
- **Source missing, technical checker outage và data violation là ba vấn đề khác nhau.** `CHECK_ERROR/MISSING_RESULT` không phải PASS hoặc confirmed invalid.
- **Root/correlation grouping phải giữ các rule evaluations.** Không xóa alert độc lập hoặc critical finding để giảm notification volume.
- **Tuyến xử lý có nhiều owner:** producer, ingestion, steward, consumer, release và security/privacy. Mỗi owner làm phần mình có thẩm quyền.
- **Sửa nguồn chưa đủ để đóng incident.** Cần xác minh datasets, exports, dashboards, models và external business effects đã hồi phục hoặc có restatement.
- **Lưu snapshot/policy/graph versions và historical SLA.** Backfill hiện tại không sửa sự thật dữ liệu đã đến trễ ở deadline cũ.
- Với `DATA_QUALITY`, giám sát phải bao phủ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** trong cả pipeline **và** hệ thống tiêu thụ, dựa trên bằng chứng có thể kiểm toán, quyền dữ liệu và quyết định phát hành minh bạch.
