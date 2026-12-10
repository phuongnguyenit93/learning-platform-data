# Lập hồ sơ sự cố và biện pháp ngăn tái diễn

**Chương:** Điều tra nguyên nhân  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt

Một batch đối soát thanh toán bị thiếu 20 giao dịch. Nhóm vận hành sửa câu lệnh `JOIN`, chạy lại batch và thấy đủ bản ghi. Nếu sự cố được đóng bằng câu “đã sửa SQL” thì còn ít nhất sáu câu hỏi chưa được trả lời: **tại sao 20 khóa mất, tại sao rule chất lượng không chặn, dữ liệu nào đã phát hành sai, consumer nào đã dùng, hành động nào ngăn lỗi tái diễn, và bằng chứng nào chứng minh các hành động ấy thực sự hiệu quả?**

**Root Cause Analysis (RCA)** trong chất lượng dữ liệu không chỉ là tìm một dòng code lỗi. Một hồ sơ sự cố tốt phải tái tạo được **diễn biến, trạng thái dữ liệu, chuỗi bằng chứng, các cơ chế gây lỗi, các hàng rào kiểm soát thất bại, phạm vi ảnh hưởng và quyết định phục hồi**. Từ hồ sơ đó, nhóm thiết kế **CAPA — Corrective and Preventive Actions**: xử lý hậu quả hiện tại, loại bỏ cơ chế gây lỗi đã xác nhận, cải thiện khả năng phòng ngừa và phát hiện sớm, sau đó **kiểm chứng hiệu lực** bằng test, metrics và giám sát.

Bài học đặt trong bối cảnh `DATA_QUALITY`: đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; kết hợp data profiling, quy tắc nghiệp vụ, SQL, Java 17+, pipeline batch/stream, quarantine, giám sát và kiểm soát phát hành. Các giá trị, tên asset, ngày giờ và chính sách dưới đây là **giả lập để học tập**, không đại diện dữ liệu hay quy trình vận hành thực tế.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **incident**, **symptom**, **trigger**, **proximate cause**, **systemic/root cause**, **contributing factor**, **failed control** và **unknown**.
2. Lập hồ sơ có cấu trúc từ alert tới timeline, snapshots, expected/observed measurements, evidence, giả thuyết và impact.
3. Tách **triage/containment** khỏi **điều tra nguyên nhân**, **sửa dữ liệu**, **sửa cơ chế** và **ngăn tái diễn**.
4. Sử dụng **5 Whys có phân nhánh**, Ishikawa/fishbone, fault-tree và đối chiếu theo từng hop mà không suy đoán nguyên nhân từ tương quan.
5. Thiết kế **evidence ledger** có nguồn, phiên bản, thời gian, quyền truy cập, mức xác minh và khả năng tái lập.
6. Phân biệt trạng thái `COMPLETE/FAIL`, `PENDING/UNKNOWN`, `CHECK_ERROR/UNKNOWN`, `PARTIAL_WITH_CONFIRMED_FAIL` và `MISSING_RESULT`.
7. Dùng PostgreSQL so expected keyset, raw, normalized, quarantine, accepted output và consumer snapshot, để tìm **bước đầu tiên mất dữ liệu**.
8. Dùng Java kiểm tính đầy đủ của RCA/CAPA, chặn kết luận `CLOSED/VERIFIED_EFFECTIVE` khi thiếu owner, bằng chứng hoặc kiểm tra sau sửa.
9. Viết **corrective, preventive, detective, mitigating** actions có owner, hạn, acceptance criteria, evidence và expiry/risk review.
10. Định nghĩa **verification of implementation** khác **verification of effectiveness**, với hồi quy, mutation/chaos tests và observation window.
11. Giữ historical SLA, snapshot provenance và consumer impact khi backfill/rollback/replay; không xóa sự thật cũ.
12. Lập runbook và báo cáo hậu kiểm không đổ lỗi cá nhân, không lộ PII và có trách nhiệm rõ ràng.

## 1. RCA khác xử lý ticket như thế nào?

### 1.1. Năm loại thông tin không được trộn

| Khái niệm | Câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| **Symptom** | Điều gì bị quan sát là sai? | Normalized bank thiếu 20/1.000 operation IDs. |
| **Trigger** | Sự kiện nào kích hoạt? | Deploy transformation v2 lúc 07:20. |
| **Direct/proximate cause** | Cơ chế nào trực tiếp tạo sai lệch? | `INNER JOIN` loại 20 rows không có merchant reference. |
| **Systemic/control cause** | Vì sao sai lệch có thể thoát kiểm soát? | Thiếu test keyset; checker `CHECK_ERROR` bị mapped thành PASS. |
| **Impact** | Ai/sản phẩm nào chịu hậu quả? | Một report đã đọc snapshot S2 thiếu operations; SLA bị trễ khi restate. |

**Trigger không tự là nguyên nhân.** Deploy v2 xảy ra trước incident không chứng minh v2 gây lỗi; phải có phép so **cùng input/source/reference, khác code** hoặc per-hop evidence. Tương tự, 20 keys thiếu không tự có nghĩa “20 khách hàng bị tính sai”: bank operation grain có thể khác payment/customer grain.

### 1.2. Khắc phục tức thời không tương đương ngăn tái diễn

| Hoạt động | Mục đích | Ví dụ |
| --- | --- | --- |
| **Containment** | Hạn chế ảnh hưởng ngay. | Dừng promotion, giữ last-known-good, thông báo consumer. |
| **Correction** | Sửa dữ liệu/bản ghi đã sai. | Reprocess 20 operations, publish corrected snapshot S3. |
| **Corrective action** | Loại bỏ cơ chế gây lỗi đã xảy ra. | Sửa join semantics, bảo vệ missing reference bằng HOLD/quarantine. |
| **Preventive action** | Ngăn lỗi cùng lớp xuất hiện nơi khác. | Contract/keyset tests trong CI, schema/lineage review cho mọi join quan trọng. |
| **Detective control** | Phát hiện nếu lỗi vẫn xảy ra. | Source→normalized keyset reconciliation, mandatory rule coverage. |
| **Mitigation/recovery** | Giảm hậu quả nếu kiểm soát vẫn thất bại. | Atomic snapshot gate, last-known-good, restatement runbook. |
| **Effectiveness verification** | Chứng minh kiểm soát hoạt động. | Mutation test làm drop 1 key và gate thật sự chặn publish. |

Một hành động có thể thuộc nhiều nhóm nhưng hồ sơ phải ghi **mục tiêu, cơ chế và tiêu chí kiểm** thay vì chỉ gắn nhãn.

### 1.3. RCA tập trung vào hệ thống, không đi tìm cá nhân để đổ lỗi

Văn bản kém hữu ích: “Lập trình viên bất cẩn làm sai `JOIN`.”

Văn bản có thể kiểm chứng: “Transformation v2 dùng `INNER JOIN` đối với reference merchant có thể thiếu theo hợp đồng; test suite không có case missing parent; release policy không bắt buộc per-hop keyset reconciliation; checker outcome `CHECK_ERROR` bị chuyển thành `PASS` trong adapter.”

Hành vi cá nhân có thể là một phần investigation khi có bằng chứng, nhưng **“đào tạo lại nhân viên”** một mình thường không loại bỏ lỗ hổng kỹ thuật. Cần **test có thể fail, quy định release có thể chặn, owner chịu trách nhiệm và evidence độc lập**.

## 2. Vòng đời hồ sơ sự cố

~~~mermaid
flowchart TD
    A[Alert / business report / audit finding] --> B[Register incident + scope/evidence]
    B --> C{Urgent impact or safety risk?}
    C -->|Yes| D[Contain: hold release, restrict usage, preserve evidence]
    C -->|No| E[Classify and prioritize]
    D --> E
    E --> F[Reconstruct timeline and versioned data context]
    F --> G[Competing hypotheses + per-hop tests]
    G --> H{Cause evidence sufficient?}
    H -->|No| I[UNKNOWN cause + bounded investigations]
    I --> G
    H -->|Yes| J[Confirmed mechanisms and failed controls]
    J --> K[CAPA with owners and acceptance criteria]
    K --> L[Implement + independently verify]
    L --> M[Revalidate snapshots and downstream consumers]
    M --> N{Effectiveness observed?}
    N -->|No| O[Reopen action and revise control]
    O --> K
    N -->|Yes| P[Approved closure + retained audit trail]
~~~

Một incident **có thể** cần đóng gói sự thật tạm thời để ra quyết định nhanh trước khi RCA hoàn chỉnh; không nhất thiết chờ tìm xong root cause mới chặn dữ liệu bị nghi sai. Ngược lại, đóng ticket vận hành lúc service chạy lại **không phải** đã xác nhận CAPA hiệu quả qua observation window.

### 2.1. Những cổng quyết định riêng

~~~text
IMMEDIATE SAFETY:
  Is current data safe to publish/use?

CAUSE VALIDATION:
  Do independent observations support the proposed mechanism?

DATA RESTORATION:
  Are corrected keys and values verified in a new snapshot?

CONSUMER RECOVERY:
  Have exposed downstream artifacts been addressed?

CAPA EFFECTIVENESS:
  Will the same failure be prevented/detected/contained?

CLOSURE:
  Are owners, approvers, evidence and residual risks complete?
~~~

Không dùng duy nhất một trường `status=DONE` cho tất cả sáu cổng.

## 3. Hồ sơ sự cố: các trường bắt buộc và giới hạn khẳng định

### 3.1. Incident header

~~~text
incident_id / incident_schema_version
service_name = DATA_QUALITY
asset_id / business_owner / technical_owner
detected_at / first_seen_at / last_observed_at
severity / business_criticality / priority
tenant/source/field/business period
intended_usage / affected_grain
source/input/reference/output snapshot IDs
transformation_build_digest / policy_version
trigger_candidate / confirmed_cause_state
release_state / active_snapshot_at_detection
status / incident_commander / escalation_route
evidence_index_ref / retention_classification
~~~

**Vấn đề version:** `asset_id` nhận diện một data product logic; `snapshot_id` nhận diện dữ liệu cụ thể. Một alert tại snapshot S2 không thể được tuyên đã khắc phục chỉ vì source S3 PASS mà chưa tạo và kiểm output mới tương ứng.

### 3.2. Measurement record

Một record đo phải có:

~~~text
rule_id / dimension / rule_version / policy_version
measurement_state / outcome
numerator / denominator / units
expected_keyset_reference / observed_keyset_reference
business_identity_grain / eligibility predicate
sampling_coverage / full_scan_complete
evaluation_id / executed_by / checker_version
data_snapshot_id / reference_snapshot_id
verified_at / evidence_ref
~~~

Nếu query dừng sau phát hiện một key thiếu, có **confirmed failure** nhưng `missing_total` phải là **UNKNOWN**, không ghi 1 làm tổng. Nếu checker không chạy do lỗi kết nối, không dùng `invalid_count=0` hoặc `completeness=100%`.

### 3.3. Timeline có nhiều đồng hồ

| Thời gian | Ý nghĩa | Nguy cơ suy sai |
| --- | --- | --- |
| `event_time` | Lúc sự kiện nghiệp vụ xảy ra. | Không phải thời điểm ingestion nhận. |
| `source_published_at` | Nguồn xác nhận đã phát hành manifest/dữ liệu. | Có thể khác thời điểm nhận đủ. |
| `ingested_at` | Hệ thống nhận receipt. | Retry có thể đến muộn. |
| `transformed_at` | Snapshot được tính. | Không chứng minh dữ liệu đã published. |
| `published_at` | Active data pointer được promote. | Không chứng minh mọi consumer đã đọc. |
| `detected_at` | Bộ giám sát thấy finding. | Có thể lâu sau khi sai lệch bắt đầu. |
| `notified_at/ack_at` | Người nhận cảnh báo đã được thông báo/xác nhận. | Delivery ACK khác human ACK. |
| `corrected_at` | Correction/candidate mới đã có. | Chưa chắc data revalidated. |
| `verified_at` | Kiểm soát/quality rule được đánh giá. | Phải gắn snapshot/versions. |
| `consumer_restated_at` | Báo cáo/model/cache downstream đã sửa. | Không phải historical SLA được xóa. |

Lưu timestamp có timezone/UTC chuẩn, đồng thời lưu **business calendar/timezone** và deadline rule. Các event đến lệch thứ tự vẫn được xếp timeline theo **cả event time và observation time**, không sửa timestamps cho đẹp.

### 3.4. Tách facts, hypotheses và decisions

| Trường | Ý nghĩa |
| --- | --- |
| `FACT_CONFIRMED` | Có bằng chứng trực tiếp, query hoặc manifest có thể tái lập. |
| `HYPOTHESIS_OPEN` | Một cơ chế có thể giải thích dữ liệu; chưa có kiểm chứng. |
| `HYPOTHESIS_REJECTED` | Test có preconditions đầy đủ bác bỏ. |
| `CAUSE_SUPPORTED` | Có bằng chứng mạnh nhưng còn biến chưa loại trừ. |
| `CAUSE_CONFIRMED` | Causal test/chain đủ theo tiêu chí review và owner chấp thuận. |
| `UNKNOWN/NOT_MEASURED` | Không đủ dữ liệu; phải ghi rõ giới hạn. |
| `DECISION_APPROVED` | Lệnh HOLD/rollback/release đã được người có quyền duyệt. |

Đừng dùng từ “đã xác nhận” trong văn bản nếu evidence chỉ là correlation theo thời gian hoặc edge lineage. Cũng đừng dùng “chưa thể chứng minh nguồn lỗi” để tránh containment khi có **critical data integrity risk**.

## 4. Ca xuyên suốt: 20 bank operation IDs bị lọc trước khi phát hành

### 4.1. Bối cảnh và hợp đồng dữ liệu

Một data product giả lập:

~~~text
asset: settlement_daily
tenant: A
business_date: 2026-12-09
intended_usage: financial_settlement
deadline: 2026-12-10T08:00:00+07:00

source: BANK_SETTLEMENT
source_manifest: BANK-MANIFEST-09 (authoritative COMPLETE)
expected distinct (tenant,bank_operation_id): 1000
raw physical receipts: 1012
raw distinct operation IDs: 1000
exact duplicate receipts: 12

normalized_bank v2:
  distinct operation IDs: 980
  quarantine cases: 0
  missing vs raw: 20

candidate settlement snapshot: SETTLEMENT-S2
previous verified snapshot: SETTLEMENT-S1
~~~

**Điều kiện nghiệp vụ được giả định cho bài học:** tại ranh giới raw→normalized, mọi bank operation trong manifest `COMPLETE` phải có **một decision**: accepted, quarantine hoặc hold/reject có lý do; không được silently drop. Trong trường hợp này, 20 IDs không nằm trong normalized cũng không có quarantine/hold cases. Mối quan hệ bank operation ↔ payment/customer có thể khác cardinality, nên không tự gán “20 khách hàng mất tiền”.

### 4.2. Biến đổi gây lỗi

Code v2 thay đổi cách làm giàu merchant:

~~~sql
-- PHẢN VÍ DỤ: INNER JOIN làm mất bank ops
-- chưa có merchant reference tại as-of.
SELECT b.tenant_id, b.bank_operation_id,
       b.amount_minor, b.currency, m.segment
FROM raw_bank AS b
JOIN merchant_dim AS m
  ON m.tenant_id = b.tenant_id
 AND m.merchant_id = b.merchant_id
 AND b.business_date >= m.valid_from
 AND b.business_date < m.valid_to;
~~~

Nếu 20 bank operations chưa có matching merchant dim, `INNER JOIN` làm chúng biến mất. Nhưng điều này chỉ là **giả thuyết ban đầu** cho tới khi so raw, reference, normalized, source manifest và code versions.

Không sửa bằng `LEFT JOIN` một cách mù quáng: nếu field merchant bắt buộc, bản ghi thiếu reference cần đi vào **HOLD/quarantine**; nếu merchant không bắt buộc cho nghiệp vụ này, có thể giữ normalized record với status `UNRESOLVED_REFERENCE` và chặn downstream rule phụ thuộc. Phải có **decision coverage**, không coi thay đổi join type là đã đúng nghiệp vụ.

### 4.3. Lỗ hổng thứ hai: kiểm tra không chặn publish

Trong ví dụ, một checker dùng authoritative ledger bị timeout. Adapter của release gate làm:

~~~text
checker measurement = CHECK_ERROR
checker outcome     = UNKNOWN

INCORRECT release adapter:
  if returned_violation_rows == 0: PASS

because checker never returned rows:
  reported gate state = PASS (false)
~~~

Đây là **lỗi kiểm soát độc lập**: ngay cả nếu transformation có lỗi, mandatory DQ gate đúng phải `HOLD/BLOCK` và giữ previous snapshot; một checker outage không được biến thành data quality PASS.

### 4.4. Một timeline có chứng cứ giả lập

| Mốc (UTC+07:00) | Sự kiện | Evidence |
| --- | --- | --- |
| 07:15 | Code v2 được deploy vào pipeline staging/serving. | Build digest/migration log. |
| 07:22 | Raw source manifest xác nhận 1.000 distinct IDs. | Manifest + keyset digest. |
| 07:35 | v2 tạo normalized output có 980 IDs; 20 keys không có decision. | Snapshot + anti-join evidence. |
| 07:42 | Mandatory ledger checker trả `CHECK_ERROR`. | Checker execution ID, timeout trace. |
| 07:45 | Release adapter sai chuyển no-result thành PASS. | Policy adapter version/log. |
| 07:57 | `SETTLEMENT-S2` được publish. | Atomic pointer/history. |
| 08:00 | Hết SLA data ready. | Contract deadline. |
| 08:05 | `finance_report` đọc S2 và sinh báo cáo. | Verified refresh/read log. |
| 08:12 | Source-to-output keyset monitor phát hiện 20 IDs thiếu. | Evaluation + expected registry. |
| 08:20 | Data owner dừng promotion, đánh dấu S2 không tin cậy. | Incident decision log. |
| 09:30 | Code và reference handling sửa; S3 qua full mandatory DQ. | New artifact/evaluation. |
| 10:00 | Finance report được restate từ S3; export cũ được đánh dấu phải xử lý. | Consumer recovery evidence. |

**Kết luận chỉ theo giả định/evidence của ca:** finance_report **đã đọc** affected S2; tác động correctness cần so báo cáo S2/S3 và authoritative ledger, không suy chỉ từ việc “read S2”. SLA original deadline 08:00 có thể đã được đáp ứng về mặt xuất file nhưng **không đạt chất lượng**; khi dữ liệu đúng đến 09:30, **usable-data readiness** bị trễ 90 phút theo contract minh họa.

### 4.5. Hai chuỗi nguyên nhân cần xử lý song song

~~~mermaid
flowchart TD
    X[Merchant reference thiếu 20 keys ở as-of] --> J[INNER JOIN loại 20 raw bank ops]
    J --> Y[Normalized output thiếu 20 keys]
    T[Test suite không có missing-parent case] --> J
    Y --> Z[Candidate settlement S2 sai/thiếu]
    C[Ledger checker timeout] --> A[CHECK_ERROR]
    P[Adapter coi không có violation rows là PASS] --> G[Gate không chặn]
    A --> G
    Z --> B{Có được publish không?}
    G --> B
    B -->|Sai policy: yes| E[S2 được publish]
    E --> R[Finance report đọc S2]
    R --> I[Đánh giá confirmed business impact]
~~~

Đây là **sơ đồ nguyên nhân giả lập để thử nghiệm**, không là đồ thị tự chứng minh. Để xác minh từng mũi tên, cần kiểm changeset SQL, reference snapshot, transformation fixture, checker result và log publish/consumer thực tế.

## 5. Tạo evidence ledger và bảo đảm khả năng tái lập

### 5.1. Bằng chứng không chỉ là ảnh chụp dashboard

Dashboard có thể đã dùng dữ liệu aggregation, sampling hoặc cache. Một evidence item cần chỉ ra **đối tượng gốc, người/tiến trình ghi nhận và phương thức xác minh**:

~~~text
evidence_id
incident_id / evidence_type
source_system / collector_identity
asset/snapshot/evaluation/build/policy/reference IDs
captured_at / data_as_of / business_period
evidence_integrity_digest / format_version
query_or_test_definition_digest
result_summary / units / exactness
access_classification / opaque_storage_ref
verification_status / reviewer
superseded_by / redaction_status / retention_until
~~~

**Không** đặt mọi raw payload vào hồ sơ incident. Với dữ liệu tài chính, cá nhân hoặc bị hạn chế, incident có thể lưu **aggregate counts + keyset digest + restricted reference**; quyền xem raw evidence cần được audit riêng.

### 5.2. Bốn mức evidence

| Mức | Ví dụ | Cách dùng trong RCA |
| --- | --- | --- |
| **Direct/authoritative** | Source manifest có chữ ký/quyền; verified keyset; DB transaction/publish log. | Xác nhận facts trong scope. |
| **Reproducible measurement** | SQL anti-join trên pinned snapshots, query version và expected fixtures độc lập. | Kiểm mechanism với preconditions. |
| **Corroborating** | Job logs, traces, metrics, related alerts. | Củng cố timeline/hypothesis; có thể thiếu phạm vi. |
| **Anecdotal/inferred** | “Từ deploy này hệ thống chậm”, đoán theo tên table. | Hình thành hypothesis, không chốt nguyên nhân. |

Không tự xem logs “không có lỗi” là bằng chứng pipeline không drop record: silent data loss thường không tạo exception. Ngược lại, một SQL query với source/reference không cùng snapshot có thể là **sai bối cảnh kiểm** chứ không chứng minh data wrong.

### 5.3. Dấu vết version

Ví dụ tối thiểu:

~~~text
incident: INC-DQ-20261210-01
source_manifest: BANK-MANIFEST-09
source_snapshot: RAW-BANK-09-S1
reference_snapshot: MERCHANT-DIM-R7
code_build_before: sha256:illustrative-v1
code_build_after: sha256:illustrative-v2
output_snapshot_bad: SETTLEMENT-S2
output_snapshot_corrected: SETTLEMENT-S3
rule_registry: DQ-POLICY-v3
quality_evaluation_bad: EVAL-S2
quality_evaluation_corrected: EVAL-S3
consumer_read: FINANCE-READ-S2-0805
~~~

Lưu `manifest_id` và `snapshot_id` **không đủ** nếu chúng chỉ là tên có thể ghi đè. Cần immutable digest, commit protocol hoặc verified version reference theo hệ thống tương ứng. `sha256:illustrative-v2` chỉ là placeholder minh họa, **không phải SHA-256 thực tế**; sản phẩm thật phải ghi hash hợp lệ.

### 5.4. Evidence bất biến, correction có version

Nếu reviewer xác định một kết luận trước đó sai:

~~~text
E1: "20 bank operations missing in normalized" [confirmed]
E2: "Bank producer did not deliver 20" [hypothesis]
E3: "Raw has all 1000 keys" [confirmed]
E4: E2 rejected based on E3 + source manifests
E5: "Inner join removed 20 unmatched merchant IDs"
    [confirmed after controlled reproduction]
~~~

Không xóa E2 để incident “trông đúng từ đầu”. Giữ hypothesis progression và ai phê duyệt thay đổi; phù hợp **blameless review** và học tập tổ chức.

### 5.5. Phân biệt correlation và causal evidence

Một deployment v2 diễn ra gần thời gian phát hiện missing keys tạo tương quan. Causal test mạnh hơn:

~~~text
Source snapshot fixed: RAW-BANK-09-S1
Reference snapshot fixed: MERCHANT-DIM-R7
Business period and tenant fixed

transform_v1(input, reference) -> 1000 covered decisions
transform_v2(input, reference) -> 980 covered decisions

v2 with missing-parent fix -> 1000 covered decisions
mutation: remove one merchant reference
  expected: hold/quarantine that bank operation,
  not silently drop it
~~~

**Phải kiểm output semantics, không chỉ COUNT.** Nếu v1 tạo 1.000 records bằng cách nhân đôi 20 keys khác, count bằng 1.000 vẫn không chứng minh đúng. So expected/observed business keysets, decision partitions và amount/currency theo key.

## 6. Các phương pháp xác định nguyên nhân: dùng đúng mục đích

### 6.1. 5 Whys có phân nhánh

Một nhánh về **mất dữ liệu**:

| Why | Câu trả lời có thể kiểm | Evidence cần |
| --- | --- | --- |
| 1. Vì sao settlement thiếu 20 operations? | Normalized bank đã thiếu 20 keys. | Source→normalized anti-join. |
| 2. Vì sao normalized thiếu? | `INNER JOIN` không có matching merchant dim cho 20 keys. | SQL plan, joined/unmatched keysets. |
| 3. Vì sao join dùng loại bỏ? | v2 thay `LEFT JOIN`/hold path bằng `JOIN` khi refactor. | Code diff, change ticket, tests. |
| 4. Vì sao CI không phát hiện? | Không có fixture missing reference và invariant input=accepted+quarantine+hold. | Test catalog/coverage, mutation test. |
| 5. Vì sao invariant chưa bắt buộc? | Rule ownership/contract chưa quy định source-to-output decision coverage. | Policy review/approval history. |

Một nhánh **escape control** khác:

| Why | Câu trả lời có thể kiểm | Evidence cần |
| --- | --- | --- |
| 1. Vì sao S2 lỗi được publish? | Release gate báo PASS. | Publish decision/evaluation logs. |
| 2. Vì sao gate PASS dù checker lỗi? | Adapter xem no rows là zero violations. | Adapter code/unit tests. |
| 3. Vì sao adapter cho phép tình trạng này? | Contract checker thiếu typed measurement state. | API schema/migration. |
| 4. Vì sao code review không phát hiện? | Test thiếu `CHECK_ERROR→HOLD`, job success kiểm exit 0. | CI tests/branch protection. |
| 5. Vì sao quy tắc fail-closed không được enforce? | Mandatory expected rules chưa được đối chiếu với actual executions. | Rule registry, release policy. |

**Không** ép số lần “Why” phải đúng năm. Dừng khi có cơ chế, bằng chứng và CAPA kiểm chứng được; nhiều nhánh nguyên nhân có thể đồng thời đúng. Hỏi tiếp “vì sao con người sơ suất” không hữu ích nếu không làm rõ control/environment.

### 6.2. Ishikawa (fishbone) làm checklist hypotheses

| Nhánh | Câu hỏi |
| --- | --- |
| **Data/source** | Manifest đầy đủ chưa, keyset được chuẩn hóa ra sao, source có revision muộn? |
| **Method/algorithm** | Filter/join/dedup/aggregation có giữ đúng grain và semantics? |
| **Machine/infrastructure** | Checker timeout, DB outages, resource caps, schema migration? |
| **Measurement/control** | Expected rules có đủ, checker state có được ghi, gate có fail-closed? |
| **People/ownership** | Ai duyệt contract, ai nhận incident, ai có quyền release? |
| **Process/governance** | Change review, canary, rollback, mandatory CAPA, privacy approval? |
| **Environment/time** | Business deadline, reference as-of, tenant scope, deployment window? |

Fishbone giúp **không bỏ sót giả thuyết**, không tự chứng minh nhánh nào là root cause. Mỗi hypothesis cần owner, test/evidence và trạng thái.

### 6.3. Fault tree: vì sao dữ liệu sai tới consumer?

Top event:

\[
T=\text{consumer sử dụng một snapshot có dữ liệu sai}.
\]

Trong ca, có thể mô hình:

\[
T = D \land P \land R
\]

với:

- \(D\): candidate snapshot có confirmed data defect.
- \(P\): candidate lỗi **được publish** qua release gate.
- \(R\): consumer **đã đọc/sử dụng** snapshot ấy.

Đây là mô hình logic cho điều kiện cần trong ca, **không phải xác suất**. Mỗi sự kiện cần bằng chứng độc lập. Ví dụ `D=true, P=false` thì không có **wrong-value exposure** qua đường publication, nhưng **consumer timeliness impact** vẫn có thể tồn tại.

Đối với rủi ro **duplicate external payment effect**, cần fault tree khác vì Kafka event delivery, DB outbox và provider effect có transaction boundaries riêng; không dùng cùng T cho mọi incident.

### 6.4. Causal graph và kiểm giả thuyết đối nghịch

Đừng chỉ ghi “RCA: SQL JOIN error”. Nêu **counterfactual test**:

- Nếu giữ nguyên source/reference, thay code v2 bằng bản sửa, 20 keys có còn bị silent drop không?
- Nếu reference đầy đủ, code v2 có còn fail không?
- Nếu checker timeout nhưng adapter fix, candidate S2 có được publish không?
- Nếu gate chặn S2 nhưng finance report deadline đến, tình trạng timeliness được hiển thị ra sao?

Các câu hỏi trên phân tách **data creation defect**, **detection failure**, **release bypass** và **consumer exposure**. Sửa một nhánh chưa chắc đã làm hệ thống đáng tin ở nhánh còn lại.

### 6.5. Kiểm định bác bỏ (falsification)

Mỗi hypothesis nên có điều kiện làm nó **không còn đúng**:

~~~text
H1: BANK producer thiếu 20 IDs.
  Falsify: source manifest + raw keyset show all 1000
  at the same authoritative snapshot, with verified intake.

H2: INNER JOIN làm mất 20 IDs.
  Falsify: unmatched-merchant input IDs do not overlap
  with the exact normalized-missing keyset.

H3: Gate adapter mapped CHECK_ERROR to PASS.
  Falsify: signed release attestation proves mandatory
  checker COMPLETE/PASS on exact S2 and policy version.

H4: Finance report used S2.
  Falsify or refine: verified read/audit logs show only S1;
  require read-logging coverage before asserting no exposure.
~~~

Một hypothesis bị bác bỏ không làm hypothesis còn lại tự đúng. Cần có **evidence state** riêng và ghi mức phủ của observation.

## 7. Xác định phạm vi ảnh hưởng trước khi “sửa cho xong”

### 7.1. Impact matrix có ba trục

**Data impact:** dòng/khóa/giá trị theo source, field, tenant, business period, source snapshot.

**Consumer exposure:** downstream dependency path, active/consumed snapshot, refresh/export/model artifact, usage criticality.

**Operational and business impact:** deadline, quality gates, delayed settlement, wrong report, external side effects, privacy/permission.

Không suy “20 keys thiếu = 20 refunds sai” nếu chưa đối soát mapping operation→payment→report line. Cũng không suy consumer đã sai chỉ vì graph cho thấy có đường phụ thuộc.

### 7.2. Bảng tác động trong ca

| Hệ thống | Dựa vào data nào? | Evidence hiện có | Kết luận |
| --- | --- | --- | --- |
| `finance_report` | `settlement_daily`. | Verified read S2 lúc 08:05. | **EXPOSURE_CONFIRMED**, cần đối soát report S2/S3. |
| `risk_feature_daily` | Feature bank-match theo settlement. | Candidate feature job bị hold, chưa có read. | **POTENTIAL/BLOCKED_BEFORE_USE** tùy metadata. |
| `payment_status_api` | Gateway normalized status, không dùng bank. | Field-level lineage được kiểm, đọc snapshot khác. | Có thể `NOT_IMPACTED_VERIFIED` nếu graph/usage coverage đủ. |
| `exported_finance_pdf` | Report output ngoài serving. | Chưa kiểm export log. | **UNKNOWN_EXPORT_EXPOSURE** cho tới khi xác minh. |
| `merchant_settlement_processor` | Có thể dùng confirmed bank ops. | Chưa rõ business operation linkage. | **UNKNOWN_BUSINESS_EFFECT**, không bịa. |

Một consumer **chưa dùng dữ liệu sai** vẫn có thể chịu ảnh hưởng **tính kịp thời** nếu phải dùng bản sửa trước deadline.

### 7.3. Bốn loại “mức xác nhận” impact

~~~text
POTENTIAL_DEPENDENCY:
  graph path may carry affected field/scope

BLOCKED_BEFORE_USE:
  candidate is contained; no verified use via covered channels

EXPOSURE_CONFIRMED:
  consumer actually read/processed the affected snapshot

BUSINESS_EFFECT_CONFIRMED:
  wrong report/decision/external effect demonstrated
  from independent business records
~~~

Khi graph, read logs hoặc export inventory thiếu, dùng `UNKNOWN_COVERAGE`, **không** gắn `NOT_IMPACTED`. Nếu exposure đã được xác nhận, nó vẫn không tự chứng minh số tiền thực bị hạch toán sai; cần per-key authoritative reconciliation.

### 7.4. Historical SLA và as-of

Giả sử bản dùng được đầu tiên sau sửa là S3 lúc 09:30, deadline là 08:00:

\[
\text{usable-data lateness}=90\ \text{phút}.
\]

S3 có thể đạt **đầy đủ/đúng** ở thời điểm phục hồi, nhưng **kịp thời tại deadline gốc** đã FAIL. Không đổi `ready_at` của S3 thành `event_time` nguồn để làm đẹp lịch sử. Ghi thời điểm phát hành dữ liệu sai 07:57, consumer đọc 08:05 và report được restate 10:00 là ba việc khác nhau.

### 7.5. Quarantine và reject không phải “biến mất”

Ở mỗi stage cần reconciliation:

\[
\begin{aligned}
\text{ExpectedEligibleKeys}
&=\text{AcceptedKeys}\;\dot\cup\;
\text{QuarantineKeys}\;\dot\cup\\
&\quad\text{HoldKeys}\;\dot\cup\;\text{RejectedKeys}
\end{aligned}
\]

trong một **snapshot/policy/scope đã chốt**, nếu contract yêu cầu mỗi current key có đúng một decision. `\dot\cup` biểu diễn union rời nhau. Các bản ghi có nhiều lỗi rule-level **không** được đếm nhiều thành một business key. Nếu nguồn có repeated physical receipts, phải dedupe theo logical ID/revision **trước** khi tính decision coverage.

Nếu 20 unmatched merchant keys được chuyển vào HOLD, **silent loss đã được giải quyết**, nhưng snapshot serving vẫn có thể thiếu 20 accepted operations theo nghiệp vụ và không được publish. CAPA phải kiểm cả **decision coverage** và **usable coverage**, không chỉ số row được ghi đâu đó.

## 8. Phương pháp điều tra theo sáu chiều chất lượng

Không phải mọi incident đều có cùng cơ chế. Trong hồ sơ, liên kết **dimension → possible failure modes → evidence → controls**:

| Chiều | Ví dụ triệu chứng | Kiểm “first bad hop” | CAPA thường cần |
| --- | --- | --- | --- |
| **Đầy đủ** | Thiếu file/key/field từ source, join drop. | Manifest vs raw, raw vs normalized, decision coverage. | Expected source/keyset registry, anti-join gate, no silent drop. |
| **Hợp lệ** | Amount sai type/enum, JSON thiếu nested field. | Raw parse→validated state, path-level errors. | Schema evolution tests, typed reject/hold/quarantine, coverage. |
| **Chính xác** | Số tiền sai so ledger có thẩm quyền. | Per-key amount/currency/reference comparison. | Independent ledger oracle, money units/rounding contract. |
| **Nhất quán** | Orphan parent, wrong tenant, SCD overlap. | Reference snapshot, temporal join cardinality. | Tenant/source join contract, valid-time tests, orphan policy. |
| **Duy nhất** | Current logical duplicate, double business effect. | Receipt→dedup→operation ledger reconciliation. | Stable identities, unique keys, idempotent inbox/outbox. |
| **Kịp thời** | Source hoặc consumer refresh trễ. | Deadline→source ready→output publish→consumer read. | Heartbeats, watermark finality, alert/SLA ownership. |

### 8.1. Một incident có thể chạm nhiều chiều

Ví dụ `INNER JOIN` loại 20 bank operations:

- **Completeness:** normalized thiếu 20 expected keys, confirmed nếu manifest/keyset đúng.
- **Consistency:** có 20 merchant references chưa resolved, nhưng bản thân “chưa match reference” cần xác định **orphan/late/pending** theo contract as-of; chưa chắc lỗi source.
- **Accuracy:** settlement total có thể sai nếu 20 operations phải được cộng, nhưng cần authoritative per-operation amounts; không tự xác nhận chỉ từ row count.
- **Timeliness:** corrected usable snapshot đến muộn so deadline.
- **Uniqueness:** 12 exact retries không phải 12 extra business ops; đừng gộp vào missing20.
- **Validity:** merchant reference missing có thể là violation theo conditional rule; phải biết field/eligibility contract.

Khi nhiều rules FAIL trên cùng 20 keys, không đếm thành `20 × số rules` “records lỗi”. Nên lưu **rule findings** và **distinct affected business identities** riêng.

### 8.2. Đúng mẫu số và trạng thái chưa đo được

Với source 1.000 expected business IDs, raw có 1.012 receipts và 1.000 distinct IDs:

\[
\operatorname{RawKeyCoverage}=1000/1000=100\%.
\]

\[
\operatorname{NormalizedKeyCoverage}=980/1000=98\%.
\]

\[
\operatorname{ExactRetryReceipts}=1012-1000=12.
\]

Nếu 12 excess receipts đều thực sự là **exact same-key/same-revision duplicates** thì mới gắn nhãn exact retries; phép trừ đơn thuần **không chứng minh** all retries exact. Nếu có phiên bản correction hoặc key/payload conflict, cần tách `source event versions`, `current logical IDs` và `physical receipts`.

### 8.3. Lỗi đo khác lỗi data

| Measurement state | Outcome | RCA interpretation |
| --- | --- | --- |
| `COMPLETE` | `PASS` | Phép đo đủ scope và đạt rule; không thay được kiểm các rule khác. |
| `COMPLETE` | `FAIL` | Có vi phạm được đo đủ theo scope; điều tra mechanism và impact. |
| `PENDING` | `UNKNOWN` | Chờ manifest/window/source; chưa biết value correctness. |
| `CHECK_ERROR` | `UNKNOWN` | Checker/db/reference/parser lỗi; đây là **control/observability incident**. |
| `MISSING_RESULT` | `UNKNOWN` | Expected rule không có execution; là missing coverage/control failure. |
| `PARTIAL_WITH_CONFIRMED_FAIL` | `FAIL` | Đã thấy violation, full count còn UNKNOWN. |
| `NOT_APPLICABLE` | `N/A` | Chỉ hợp lệ nếu applicability precondition được chứng minh. |

Một RCA có thể có **data failure** và **checker failure** cùng lúc; các nhóm owner/action cần khác nhau. Một rule result bị mất không được xem như 0 violations.

## 9. PostgreSQL lab: tạo dữ liệu nhỏ tái hiện lỗi JOIN

Các đoạn dưới đây dùng **PostgreSQL 14+**, bảng `TEMP`, cùng một session kết nối trong một database **test cô lập**. Không chạy chúng trên production và không trộn các snapshot/reference versions thật. Fixture sáu operations này là **bản thu nhỏ** của tình huống 1.000/980 để học cơ chế; không gọi 2/6 là tỷ lệ production.

### 9.1. Source manifest/keyset oracle độc lập

~~~sql
CREATE TEMP TABLE rca_expected_bank_keys (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    bank_operation_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    manifest_id TEXT NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system,
        bank_operation_id, business_date
    )
);

-- Golden expected keys do source manifest có thẩm quyền
-- quy định cho fixture; KHÔNG sinh tự động từ actual.
INSERT INTO rca_expected_bank_keys VALUES
 ('A','BANK_SETTLEMENT','B101',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B102',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B103',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B104',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B105',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B106',DATE '2026-12-09','M09');
~~~

**Precondition:** source manifest `M09` là `COMPLETE`, tập IDs là **authoritative** cho scope `A/BANK_SETTLEMENT/2026-12-09`. Không lấy `COUNT(*)` từ bảng kết quả làm expected count, vì nếu toàn bộ source vắng, expected sẽ mất theo.

### 9.2. Raw receipts gồm một exact retry

~~~sql
CREATE TEMP TABLE rca_raw_bank (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    bank_operation_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL,
    merchant_id TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency TEXT NOT NULL,
    business_date DATE NOT NULL,
    canonical_fingerprint TEXT NOT NULL
);

INSERT INTO rca_raw_bank VALUES
 ('r1','A','BANK_SETTLEMENT','B101',1,'M1',
  10000,'VND',DATE '2026-12-09','FP101'),
 ('r2','A','BANK_SETTLEMENT','B102',1,'M2',
   5000,'VND',DATE '2026-12-09','FP102'),
 ('r3','A','BANK_SETTLEMENT','B103',1,'M3',
   2000,'VND',DATE '2026-12-09','FP103'),
 ('r4','A','BANK_SETTLEMENT','B104',1,'M4',
   4000,'VND',DATE '2026-12-09','FP104'),
 ('r5','A','BANK_SETTLEMENT','B105',1,'M5',
   7000,'VND',DATE '2026-12-09','FP105'),
 ('r6','A','BANK_SETTLEMENT','B106',1,'M6',
   8000,'VND',DATE '2026-12-09','FP106'),
 ('r7','A','BANK_SETTLEMENT','B101',1,'M1',
  10000,'VND',DATE '2026-12-09','FP101');

SELECT
  COUNT(*) AS physical_receipts,
  COUNT(DISTINCT (
    tenant_id,source_system,bank_operation_id
  )) AS distinct_logical_operation_ids,
  COUNT(DISTINCT (
    tenant_id,source_system,
    bank_operation_id,source_revision
  )) AS distinct_operation_versions
FROM rca_raw_bank;
~~~

Kỳ vọng **7 physical receipts, 6 distinct logical operation IDs, 6 source versions**. `r7` là exact retry của B101/rev1. Đừng dùng `SELECT DISTINCT bank_operation_id` để che two different canonical fingerprints nếu có payload conflict.

### 9.3. Tạo merchant reference thiếu hai IDs

~~~sql
CREATE TEMP TABLE rca_merchant_dim (
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    segment TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE NOT NULL,
    PRIMARY KEY (
        tenant_id, merchant_id, valid_from
    ),
    CHECK (valid_to > valid_from)
);

INSERT INTO rca_merchant_dim VALUES
 ('A','M1','RETAIL', DATE '2026-01-01',DATE '2027-01-01'),
 ('A','M2','RETAIL', DATE '2026-01-01',DATE '2027-01-01'),
 ('A','M3','FOOD',   DATE '2026-01-01',DATE '2027-01-01'),
 ('A','M4','TRAVEL', DATE '2026-01-01',DATE '2027-01-01');

-- M5 và M6 cố tình chưa có reference hợp lệ tại
-- business date 2026-12-09.
~~~

**Đây là một `reference snapshot` cố định**, không phải lời khẳng định M5/M6 là merchant giả. Trong hệ thống production, parent reference có thể **đến muộn**; cần một `PENDING_REFERENCE`/HOLD state nếu source chưa final, trước khi kết luận orphan vĩnh viễn.

### 9.4. Tái hiện transformation v2 bị lỗi

~~~sql
CREATE TEMP TABLE rca_current_raw AS
SELECT DISTINCT ON (
    tenant_id, source_system, bank_operation_id
)
    tenant_id, source_system, bank_operation_id,
    source_revision, merchant_id,
    amount_minor, currency, business_date
FROM rca_raw_bank
ORDER BY tenant_id, source_system,
         bank_operation_id, source_revision DESC,
         receipt_id ASC;

-- Chỉ minh họa current selection sau khi kiểm fingerprint.
-- Với same-key/same-revision payload conflict, không chọn
-- "winner" tùy tiện bằng receipt_id.
ALTER TABLE rca_current_raw ADD PRIMARY KEY (
    tenant_id, source_system, bank_operation_id
);

CREATE TEMP TABLE rca_normalized_bad AS
SELECT b.tenant_id,b.source_system,b.bank_operation_id,
       b.amount_minor,b.currency,b.business_date,
       m.segment
FROM rca_current_raw AS b
JOIN rca_merchant_dim AS m
  ON m.tenant_id = b.tenant_id
 AND m.merchant_id = b.merchant_id
 AND b.business_date >= m.valid_from
 AND b.business_date < m.valid_to;

SELECT COUNT(*) AS normalized_rows
FROM rca_normalized_bad;
~~~

Kỳ vọng `4 normalized rows`, vì B105 và B106 thiếu merchant matches. **Nếu** merchant dimension có overlapping valid windows, join còn có thể **nhân dòng**; phải có test cardinality, không chỉ missing keys.

### 9.5. Anti-join theo từng hop: tìm first bad hop

~~~sql
WITH expected AS (
    SELECT tenant_id,source_system,bank_operation_id
    FROM rca_expected_bank_keys
),
raw_keys AS (
    SELECT DISTINCT tenant_id,source_system,bank_operation_id
    FROM rca_current_raw
),
normalized_keys AS (
    SELECT DISTINCT tenant_id,source_system,bank_operation_id
    FROM rca_normalized_bad
),
missing_in_raw AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM raw_keys
),
missing_in_normalized AS (
    SELECT * FROM raw_keys
    EXCEPT SELECT * FROM normalized_keys
)
SELECT 'EXPECTED_TO_RAW_MISSING' AS hop_state, *
FROM missing_in_raw
UNION ALL
SELECT 'RAW_TO_NORMALIZED_MISSING' AS hop_state, *
FROM missing_in_normalized
ORDER BY hop_state,bank_operation_id;
~~~

Kỳ vọng: **không có expected→raw missing**; có **hai raw→normalized missing: B105, B106**. Đây là một bước xác minh mạnh rằng sai lệch xuất hiện ở ranh giới transformation dưới preconditions đã chốt.

**Chưa đủ kết luận root cause:** phải chứng minh B105/B106 thực sự bị `INNER JOIN` loại do merchant reference, không phải output table bị overwrite hoặc dedup chọn sai. Kiểm query tiếp theo.

### 9.6. Liên hệ missing keys với merchant reference

~~~sql
WITH missing AS (
    SELECT b.*
    FROM rca_current_raw AS b
    LEFT JOIN rca_normalized_bad AS o
      ON o.tenant_id = b.tenant_id
     AND o.source_system = b.source_system
     AND o.bank_operation_id = b.bank_operation_id
    WHERE o.bank_operation_id IS NULL
)
SELECT
    x.bank_operation_id,x.merchant_id,
    COUNT(m.merchant_id) AS merchant_matches
FROM missing AS x
LEFT JOIN rca_merchant_dim AS m
  ON m.tenant_id = x.tenant_id
 AND m.merchant_id = x.merchant_id
 AND x.business_date >= m.valid_from
 AND x.business_date < m.valid_to
GROUP BY x.bank_operation_id,x.merchant_id
ORDER BY x.bank_operation_id;
~~~

Kỳ vọng **B105/M5 có 0 matches**, **B106/M6 có 0 matches**. Để xác nhận causality, chạy controlled v1/v2 comparison với cùng input/reference và test variant không silently drop.

### 9.7. Kiểm extra keys và multiplicity, không chỉ missing

~~~sql
WITH raw_keys AS (
    SELECT tenant_id,source_system,bank_operation_id
    FROM rca_current_raw
),
normalized_keys AS (
    SELECT DISTINCT tenant_id,source_system,bank_operation_id
    FROM rca_normalized_bad
),
extra AS (
    SELECT * FROM normalized_keys
    EXCEPT SELECT * FROM raw_keys
)
SELECT * FROM extra;

SELECT tenant_id,source_system,bank_operation_id,
       COUNT(*) AS normalized_rows
FROM rca_normalized_bad
GROUP BY tenant_id,source_system,bank_operation_id
HAVING COUNT(*) <> 1;
~~~

Kỳ vọng cả hai queries **0 rows** cho fixture hiện tại. Nếu reference M1 có hai bản hiệu lực chồng nhau, normalized có thể chứa duplicate B101. Một anti-join set có thể vẫn trả 0 extra/missing, nhưng **multiplicity query sẽ FAIL**.

### 9.8. Assert SQL làm test runner trả lỗi thật

~~~sql
DO $$
DECLARE
    expected_count BIGINT;
    accounted_count BIGINT;
BEGIN
    SELECT COUNT(*) INTO expected_count
    FROM rca_expected_bank_keys;

    SELECT COUNT(DISTINCT (
        tenant_id,source_system,bank_operation_id
    )) INTO accounted_count
    FROM rca_normalized_bad;

    IF accounted_count <> expected_count THEN
        RAISE EXCEPTION
            'DQ decision/keyset coverage FAIL: % of %',
            accounted_count, expected_count;
    END IF;
END
$$;
~~~

Với fixture, block trên **cố ý RAISE EXCEPTION**, vì 4 ≠ 6. Chạy bằng `psql -X -v ON_ERROR_STOP=1` để nhận **nonzero exit**; một `SELECT violation rows` không tự làm CI đỏ. Nhưng block chỉ so **counts** nên **chưa đủ** làm hard gate production: cần expected keyset hai hướng, multiplicity, accepted/quarantine/hold route và snapshot matching. Mục tiêu là cho người học thấy cơ chế propagation của assertion.

## 10. SQL: mô hình hóa cách sửa đúng bằng decision partition

### 10.1. Mục đích: không để missing reference biến record thành vô hình

Thay vì cố chèn mọi operation vào `normalized`, ta tạo **một decision cho mỗi current logical key**:

~~~text
MATCHED_REFERENCE:
    accepted with verified merchant/segment

UNRESOLVED_REFERENCE:
    hold/quarantine with reason and evidence

REFERENCE_CHECK_ERROR:
    measurement/checker unknown; block release

KEY_PAYLOAD_CONFLICT:
    hold conflicting same-key revision records
~~~

Quy trình thật phải phân biệt **reference pending** (chưa quá finality) với **orphan confirmed** (đã đủ nguồn/reference evidence). Trong fixture đơn giản, thiếu merchant sẽ vào HOLD, không tự gắn FAIL về merchant data quality khi chưa biết source reference complete.

### 10.2. Tạo output quyết định, kiểm đúng một status mỗi key

~~~sql
CREATE TEMP TABLE rca_decision_fixed AS
SELECT
    b.tenant_id,b.source_system,b.bank_operation_id,
    b.amount_minor,b.currency,b.business_date,
    CASE
      WHEN COUNT(m.merchant_id) = 1
        THEN 'ACCEPT'
      WHEN COUNT(m.merchant_id) = 0
        THEN 'HOLD'
      ELSE 'HOLD'
    END AS decision,
    CASE
      WHEN COUNT(m.merchant_id) = 0
        THEN 'MISSING_MERCHANT_REFERENCE'
      WHEN COUNT(m.merchant_id) > 1
        THEN 'AMBIGUOUS_MERCHANT_REFERENCE'
      ELSE NULL
    END AS reason_code
FROM rca_current_raw AS b
LEFT JOIN rca_merchant_dim AS m
  ON m.tenant_id = b.tenant_id
 AND m.merchant_id = b.merchant_id
 AND b.business_date >= m.valid_from
 AND b.business_date < m.valid_to
GROUP BY
    b.tenant_id,b.source_system,b.bank_operation_id,
    b.amount_minor,b.currency,b.business_date;

SELECT decision,reason_code,COUNT(*) AS operations
FROM rca_decision_fixed
GROUP BY decision,reason_code
ORDER BY decision,reason_code;
~~~

Kỳ vọng **4 ACCEPT**, **2 HOLD/MISSING_MERCHANT_REFERENCE**. Không có silent drop: **6/6 expected current IDs đã được phân loại**. Nhưng business `settlement_daily` yêu cầu đủ usable bank operations có thể **chưa được publish**: HOLD khác ACCEPT.

### 10.3. Kiểm keyset của decision theo hai hướng

~~~sql
WITH expected AS (
    SELECT tenant_id,source_system,bank_operation_id
    FROM rca_expected_bank_keys
),
actual AS (
    SELECT tenant_id,source_system,bank_operation_id
    FROM rca_decision_fixed
),
missing AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
),
extra AS (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
),
duplicates AS (
    SELECT tenant_id,source_system,bank_operation_id,
           COUNT(*) AS decision_count
    FROM rca_decision_fixed
    GROUP BY tenant_id,source_system,bank_operation_id
    HAVING COUNT(*) <> 1
)
SELECT 'MISSING' AS problem,*
FROM missing
UNION ALL
SELECT 'EXTRA' AS problem,*
FROM extra;

-- Chạy riêng: không thể UNION với duplicates vì
-- duplicates có thêm cột decision_count.
SELECT * FROM duplicates;
~~~

Kỳ vọng **0 missing, 0 extra, 0 duplicate decisions**. Nếu `raw` có các keys không nằm trong manifest, cần xác minh đó là genuine extra source operation hay manifest outdated; không tự loại khỏi output vì “không nằm trong expected”.

### 10.4. Có thể publish dù không silent-drop nữa không?

Với policy tài chính giả lập yêu cầu `100% accepted bank operations` và `merchant reference resolved`:

~~~text
source manifest complete    = true
decision coverage           = 6 / 6 = 100%
usable accepted coverage    = 4 / 6 = 66.67%
hold cases                  = 2
critical reference gate     = FAIL / not ready
release decision            = HOLD
~~~

Đây là **hai tỷ lệ khác nhau**. Không trình bày decision coverage 100% để che usable coverage 66,67%. Trong một product cho phân tích thăm dò, có thể công bố partial data có đánh dấu rõ nếu policy cho phép; **không suy chính sách ấy dùng được với settlement**.

### 10.5. Kiểm amount accuracy và các đơn vị

~~~sql
WITH expected_amounts(
    tenant_id,bank_operation_id,
    expected_amount_minor,expected_currency
) AS (
    VALUES
      ('A','B101',10000::BIGINT,'VND'),
      ('A','B102', 5000::BIGINT,'VND'),
      ('A','B103', 2000::BIGINT,'VND'),
      ('A','B104', 4000::BIGINT,'VND'),
      ('A','B105', 7000::BIGINT,'VND'),
      ('A','B106', 8000::BIGINT,'VND')
)
SELECT
    e.bank_operation_id,e.expected_amount_minor,
    d.amount_minor,e.expected_currency,d.currency,
    d.decision
FROM expected_amounts AS e
LEFT JOIN rca_decision_fixed AS d
  ON d.tenant_id = e.tenant_id
 AND d.bank_operation_id = e.bank_operation_id
WHERE d.bank_operation_id IS NULL
   OR e.expected_amount_minor
      IS DISTINCT FROM d.amount_minor
   OR e.expected_currency
      IS DISTINCT FROM d.currency;
~~~

Kỳ vọng 0 rows về amount/currency trên **all decisions**; nhưng điều đó không có nghĩa tất cả có thể dùng để tính settlement nếu HOLD. Nếu v2 chỉ tính 4 ACCEPT, tổng VND là 21.000 minor units, trong khi cả 6 operations là 36.000; **chênh 15.000 minor units** trong fixture. Một product tài chính có thể có other adjustments; chỉ gọi `understated by 15.000` khi **hợp đồng tổng tiền** xác định toàn bộ 6 operations phải tính và không có other entries. Không cộng số tiền qua currencies nếu input hỗn hợp.

## 11. Hồ sơ RCA có cấu trúc trong PostgreSQL

Một RCA chuyên nghiệp nên cho phép truy vấn được: incident nào chưa có verified cause, CAPA quá hạn, action đã triển khai nhưng effectiveness chưa đo, consumer exposure đã xác nhận nhưng chưa restate. Cấu trúc dưới đây là **mẫu tối giản**, không phải database schema áp dụng nguyên trạng trên production.

### 11.1. Bảng incident và evidence

~~~sql
CREATE TEMP TABLE rca_incidents (
    incident_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    severity TEXT NOT NULL CHECK (
        severity IN ('CRITICAL','HIGH','MEDIUM','LOW')
    ),
    status TEXT NOT NULL CHECK (
        status IN (
            'OPEN','TRIAGE','CONTAINED',
            'INVESTIGATING','REMEDIATING',
            'VALIDATING','CLOSED'
        )
    ),
    data_snapshot_bad TEXT NOT NULL,
    active_snapshot_at_detection TEXT,
    policy_version TEXT NOT NULL,
    build_digest TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL,
    business_deadline TIMESTAMPTZ,
    incident_owner TEXT NOT NULL,
    decision_ref TEXT
);

CREATE TEMP TABLE rca_evidence (
    evidence_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL
        REFERENCES rca_incidents(incident_id),
    evidence_kind TEXT NOT NULL,
    evidence_state TEXT NOT NULL CHECK (
        evidence_state IN (
            'DIRECT_VERIFIED','REPRODUCIBLE',
            'CORROBORATING','INFERRED',
            'INVALIDATED'
        )
    ),
    source_snapshot_id TEXT,
    output_snapshot_id TEXT,
    evidence_ref TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    query_or_method_digest TEXT,
    validated_by TEXT,
    supersedes_evidence_id TEXT
        REFERENCES rca_evidence(evidence_id)
);

INSERT INTO rca_incidents VALUES
 ('INC-DQ-20261210-01',
  'settlement_daily','A',DATE '2026-12-09',
  'HIGH','INVESTIGATING','SETTLEMENT-S2',
  'SETTLEMENT-S1','DQ-POLICY-v3',
  'build-v2-illustrative',
  TIMESTAMPTZ '2026-12-10T08:12:00+07',
  TIMESTAMPTZ '2026-12-10T08:00:00+07',
  'settlement-data',
  'secure-ref:decision/hold-INC-01');

INSERT INTO rca_evidence VALUES
 ('E-RAW-KEYS','INC-DQ-20261210-01',
  'SOURCE_KEYSET','DIRECT_VERIFIED',
  'RAW-BANK-09-S1',NULL,
  'secure-ref:keyset/raw-bank-09',
  TIMESTAMPTZ '2026-12-10T08:14:00+07',
  'sql-sha256:illustrative', 'bank-data', NULL),
 ('E-MISSING-20','INC-DQ-20261210-01',
  'NORMALIZED_KEYSET','REPRODUCIBLE',
  'RAW-BANK-09-S1','NORMALIZED-S2',
  'secure-ref:keyset/normalized-gap-20',
  TIMESTAMPTZ '2026-12-10T08:16:00+07',
  'sql-sha256:illustrative', 'dq-steward', NULL);
~~~

**Giải thích:** timestamp `detected_at=08:12` có thể muộn hơn `business_deadline=08:00`; bản ghi incident không tự chứa `root cause confirmed`. Tính integrity thật cần immutable evidence storage, access controls, event history, hash thực tế, retention và approval. Các chuỗi `illustrative` ở ví dụ là ký hiệu, không phải hashes đáng tin.

### 11.2. Timeline có nguồn bằng chứng

~~~sql
CREATE TEMP TABLE rca_events (
    event_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL
        REFERENCES rca_incidents(incident_id),
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ,
    observed_at TIMESTAMPTZ NOT NULL,
    actor_or_system TEXT NOT NULL,
    snapshot_id TEXT,
    evidence_id TEXT
        REFERENCES rca_evidence(evidence_id),
    note TEXT NOT NULL
);

INSERT INTO rca_events VALUES
 ('EV-TRANSFORM','INC-DQ-20261210-01',
  'DATA_TRANSFORM',
  TIMESTAMPTZ '2026-12-10T07:35:00+07',
  TIMESTAMPTZ '2026-12-10T08:14:00+07',
  'bank-normalization','NORMALIZED-S2',
  'E-MISSING-20',
  'Raw had 1000 distinct keys; normalized 980'),
 ('EV-ALERT','INC-DQ-20261210-01',
  'DQ_ALERT',
  TIMESTAMPTZ '2026-12-10T08:12:00+07',
  TIMESTAMPTZ '2026-12-10T08:12:00+07',
  'dq-monitor','SETTLEMENT-S2',
  NULL,
  'BANK_KEYSET_COMPLETE reported FAIL');

SELECT
    event_id,event_type,occurred_at,observed_at,
    EXTRACT(EPOCH FROM observed_at - occurred_at)
        AS observation_delay_seconds
FROM rca_events
ORDER BY occurred_at NULLS LAST,observed_at;
~~~

Khi `occurred_at` chưa biết, giữ NULL; không gán `detected_at` thay thế để timeline “đủ dữ liệu”. `observed_at−occurred_at` có thể âm nếu clocks skew hay event timestamp sai; cần ghi clock source/synchronization, không tự sửa phút giây cho tiện.

### 11.3. Giả thuyết và kiểm chứng tách riêng

~~~sql
CREATE TEMP TABLE rca_hypotheses (
    hypothesis_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL
        REFERENCES rca_incidents(incident_id),
    hypothesis_text TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'OPEN','SUPPORTED','REJECTED','CONFIRMED'
        )
    ),
    expected_disconfirming_test TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    tested_at TIMESTAMPTZ,
    supporting_evidence_id TEXT
        REFERENCES rca_evidence(evidence_id),
    independent_reviewed_by TEXT
);

INSERT INTO rca_hypotheses VALUES
 ('H-SOURCE','INC-DQ-20261210-01',
  'Bank producer did not deliver 20 IDs',
  'REJECTED',
  'Manifest + raw keyset match all expected IDs',
  'bank-source',
  TIMESTAMPTZ '2026-12-10T08:25:00+07',
  'E-RAW-KEYS','dq-steward'),
 ('H-JOIN','INC-DQ-20261210-01',
  'Inner join removed 20 unmatched merchant ops',
  'SUPPORTED',
  'Same input/reference under alternative transform should retain decisions',
  'bank-normalization',
  TIMESTAMPTZ '2026-12-10T08:30:00+07',
  'E-MISSING-20',NULL);
~~~

H-JOIN chỉ `SUPPORTED`: evidence missing-key alone **chưa đủ** khẳng định cause, cần reproduction/counterfactual. Review độc lập là một cổng chất lượng, không nên chỉ tự tick verified.

### 11.4. Truy vấn tìm hypotheses chưa được kết luận

~~~sql
SELECT
    h.incident_id,h.hypothesis_id,h.status,
    h.owner_team,h.expected_disconfirming_test,
    h.supporting_evidence_id,h.independent_reviewed_by
FROM rca_hypotheses AS h
WHERE h.status IN ('OPEN','SUPPORTED')
ORDER BY h.incident_id,h.hypothesis_id;
~~~

Với ví dụ, H-JOIN còn cần kiểm; không nên đóng RCA chỉ vì incident đã gắn một hypothesis đủ hợp lý.

## 12. Định nghĩa CAPA có thể kiểm chứng

### 12.1. Một action phải có cơ chế và tiêu chí thành công

~~~text
action_id / incident_id / cause_or_control_id
action_type (CORRECTION, CORRECTIVE,
             PREVENTIVE, DETECTIVE, MITIGATING)
specific_failure_mode_addressed
owner / approver / due_date / priority
scope / affected systems / dependencies
implementation_change_ref
acceptance_test_definition
expected_failure_injection
implementation_evidence_ref
effectiveness_metric / baseline / target
observation_window / independent_verifier
status / verified_at / residual_risk / next_review_date
~~~

**“Tăng cường giám sát”** không là CAPA đủ cụ thể. Một action tốt:

> Thêm mandatory rule `RAW_TO_NORMALIZED_DECISION_KEYSET_EQUALITY` cho settlement tenant/source/date scope; expected IDs từ signed manifest; nếu key missing, duplicate, checker error hoặc result absent thì release gate HOLD/BLOCK; viết mutation test bỏ đúng một operation và xác nhận gate không promote candidate.

### 12.2. Năm action điển hình trong ca

| ID | Loại | Cơ chế sửa | Acceptance criterion |
| --- | --- | --- | --- |
| **A1** | Corrective | Sửa join sang route HOLD cho unmatched merchant và chặn fanout. | 100% current expected IDs có đúng một decision; no silent drop. |
| **A2** | Detective | Mandatory raw→normalized keyset, per-key amount/currency. | Mutation drop/alter 1 key làm DQ FAIL; no silent exceptions. |
| **A3** | Preventive | Data contract/PR fixture missing parent, SCD overlap, multi-tenant. | CI của build có 0 bypass; đủ case negative và required checks. |
| **A4** | Corrective/control | Adapter dùng typed `COMPLETE/PASS/FAIL/PENDING/CHECK_ERROR` và registry expected mandatory rules. | Checker timeout/missing result làm publish HOLD. |
| **A5** | Mitigating | Atomic publish, last-known-good, consumer restatement runbook. | Bad candidate không được expose khi gate FAIL; recovery evidence đầy đủ. |

Một action “thêm cảnh báo Slack” **không đủ** thay A2/A4, vì alert có thể bị delay và dữ liệu đã publish. Cần rào chặn **trước publication** khi usage critical.

### 12.3. Prevention khác detection

Một contract test giúp phát hiện lỗi tại CI trước khi deploy là **preventive/detective** tùy quan điểm lifecycle. Một raw→normalized runtime check giúp detect data missing thực tế. Một publish gate dùng kết quả check để HOLD là **mitigating**; còn sửa join/representation chặn silent drop là **corrective**. Quan trọng là **mô tả cơ chế**, không tranh cãi nhãn hành chính.

### 12.4. Mỗi CAPA cần dấu hiệu không thành công

Ví dụ:

~~~text
Action A2:
  owner = data-quality-platform
  condition = required settlement bank source scope
  test = remove one expected key after transform
  expected = FAIL / release BLOCKED
  failure signs:
    test job skipped
    check returns 0 after connection error
    result missing from release registry
    gate uses previous snapshot's PASS
    alert routed but release already promoted
~~~

Nếu chỉ kiểm dashboard có thêm metric mới, chưa biết **rào chắn hoạt động**.

### 12.5. Ưu tiên CAPA theo nguyên tắc phòng thủ nhiều lớp

1. **Ngăn tạo lỗi**: correct transform, constraints, typed records.
2. **Phát hiện trước phát hành**: CI fixtures, snapshot-level reconciliation.
3. **Chặn truyền lỗi**: mandatory gate fail-closed, atomic candidate publish.
4. **Phát hiện sau phát hành**: monitoring, lineage, downstream consumer checks.
5. **Phục hồi/tác động**: rollback data pointer, restatement, compensation có quyền.

Không có một lớp riêng lẻ nào đủ cho mọi source outages, schema change hoặc external side effects. Trong hồ sơ, thể hiện **which barrier failed**, CAPA nào xây lại barrier, và **how to observe barrier effectiveness**.

## 13. SQL: đăng ký CAPA, chứng cứ hoàn tất và hiệu lực

### 13.1. Bảng actions có owner, đích kiểm và trạng thái

~~~sql
CREATE TEMP TABLE rca_actions (
    action_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL
        REFERENCES rca_incidents(incident_id),
    hypothesis_id TEXT
        REFERENCES rca_hypotheses(hypothesis_id),
    action_type TEXT NOT NULL CHECK (
        action_type IN (
            'CORRECTION','CORRECTIVE','PREVENTIVE',
            'DETECTIVE','MITIGATING'
        )
    ),
    failure_mode TEXT NOT NULL,
    description TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    approver TEXT NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    acceptance_test TEXT NOT NULL,
    expected_negative_test TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'PLANNED','IN_PROGRESS',
            'IMPLEMENTED','VERIFICATION_FAILED',
            'VERIFIED_IMPLEMENTED','OBSERVING',
            'VERIFIED_EFFECTIVE','CANCELLED'
        )
    ),
    implementation_ref TEXT,
    effectiveness_ref TEXT,
    independent_verified_by TEXT,
    verified_at TIMESTAMPTZ,
    residual_risk TEXT
);

INSERT INTO rca_actions VALUES
 ('A2-KEYSET','INC-DQ-20261210-01',
  NULL,'DETECTIVE',
  'Silent loss between raw and normalized',
  'Mandatory keyset/decision coverage before promotion',
  'dq-platform','settlement-owner',
  TIMESTAMPTZ '2026-12-12T17:00:00+07',
  'Every expected current key has exactly one decision',
  'Drop B105 from normalized; gate must BLOCK',
  'IN_PROGRESS',NULL,NULL,NULL,NULL,
  'Until gate deployed, release requires manual hold');
~~~

**Ràng buộc SQL mới chỉ chặn giá trị trạng thái sai**, không đảm bảo evidence/approval đầy đủ. Không cho client tự `UPDATE status='VERIFIED_EFFECTIVE'` khi chưa có independent verification và observation window. Cần database API/procedure/permissions hoặc Java domain service có **transition guards**.

### 13.2. Tracking verification events, không overwrite state

~~~sql
CREATE TEMP TABLE rca_action_verifications (
    verification_id TEXT PRIMARY KEY,
    action_id TEXT NOT NULL
        REFERENCES rca_actions(action_id),
    verification_type TEXT NOT NULL CHECK (
        verification_type IN (
            'IMPLEMENTATION','EFFECTIVENESS'
        )
    ),
    test_name TEXT NOT NULL,
    test_run_id TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL','CHECK_ERROR',
            'PENDING','NOT_APPLICABLE'
        )
    ),
    tested_artifact_digest TEXT NOT NULL,
    tested_data_snapshot_id TEXT,
    tested_policy_version TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    verified_by TEXT NOT NULL,
    verified_at TIMESTAMPTZ NOT NULL
);

INSERT INTO rca_action_verifications VALUES
 ('V-A2-NEG-01','A2-KEYSET',
  'IMPLEMENTATION',
  'drop-one-operation-mutation','RUN-A2-001',
  'PASS',
  'build-v3-illustrative','QA-FIXTURE-S1',
  'DQ-POLICY-v3',
  'secure-ref:test/A2-drop-one-key',
  'dq-reviewer',
  TIMESTAMPTZ '2026-12-10T14:00:00+07');
~~~

**Ý nghĩa PASS trong bảng này:** test mutation **đạt mục tiêu phát hiện lỗi**; nghĩa là gate có hành vi BLOCK khi dữ liệu cố ý sai. Không hiểu `PASS` là “dữ liệu mutated hợp lệ”! Đối với hiệu lực production, còn phải kiểm thực tế `source snapshot/policy/tenant` tương ứng và observation window.

### 13.3. Truy vấn action quá hạn hoặc chưa có independent evidence

~~~sql
WITH verification_summary AS (
    SELECT
        action_id,
        COUNT(*) FILTER (
          WHERE verification_type='IMPLEMENTATION'
            AND outcome='PASS'
        ) AS implementation_passes,
        COUNT(*) FILTER (
          WHERE verification_type='EFFECTIVENESS'
            AND outcome='PASS'
        ) AS effectiveness_passes
    FROM rca_action_verifications
    GROUP BY action_id
)
SELECT
    a.action_id,a.owner_team,a.status,a.due_at,
    COALESCE(v.implementation_passes,0)
        AS implementation_passes,
    COALESCE(v.effectiveness_passes,0)
        AS effectiveness_passes,
    CASE
      WHEN a.due_at <
           TIMESTAMPTZ '2026-12-13T00:00:00+07'
        AND a.status NOT IN (
            'VERIFIED_EFFECTIVE','CANCELLED'
        ) THEN 'OVERDUE'
      WHEN a.status = 'VERIFIED_EFFECTIVE'
       AND COALESCE(v.effectiveness_passes,0) = 0
        THEN 'INVALID_EFFECTIVENESS_CLAIM'
      WHEN a.status IN (
            'VERIFIED_IMPLEMENTED','OBSERVING'
        )
       AND COALESCE(v.implementation_passes,0) = 0
        THEN 'MISSING_IMPLEMENTATION_EVIDENCE'
      ELSE 'REVIEW'
    END AS compliance_hint
FROM rca_actions AS a
LEFT JOIN verification_summary AS v
  ON v.action_id = a.action_id
ORDER BY a.due_at,a.action_id;
~~~

Một **PASS từ test cũ** không đủ nếu tested artifact/policy khác version đang publish. Production query phải join **approved action acceptance manifest** với required tests, environment, source and time scope, rather than merely count any PASS.

### 13.4. Các invalid action states khác phải phát hiện

~~~text
IMPLEMENTED but no implementation change digest
VERIFIED_IMPLEMENTED but required negative test absent
OBSERVING but observation window not defined
VERIFIED_EFFECTIVE without independent reviewer
effectiveness PASS on different artifact/policy/snapshot
action CANCELLED without reason and approver
action owner no longer exists / overdue without escalation
incident CLOSED while critical CAPA still open
~~~

Nếu một action bị hủy hợp lệ do rủi ro chuyển đổi/thay đổi thiết kế, phải có **replacement action, approved residual risk hoặc chính sách waiver**; không đếm hủy là đã hoàn thành kiểm soát.

## 14. Hai giai đoạn xác minh CAPA

### 14.1. Verification of implementation

Kiểm hành động **đã được triển khai đúng artifact/config/policy**:

~~~text
CAPA A2: Mandatory keyset rule

Artifact SHA changed as approved?
Rule appears in expected mandatory registry?
Rule executes on target tenant/source/snapshot?
SQL assertion fails when key intentionally dropped?
CHECK_ERROR and missing result block release?
Evidence stored with run, policy and artifact digest?
Branch protection/CD release gate uses this check?
~~~

Một ảnh chụp dashboard “rule enabled” **không đủ** để kết luận release gate hoạt động. Cần negative test chứng minh rào chắn **chặn đúng sự cố**.

### 14.2. Verification of effectiveness

Kiểm kiểm soát **hoạt động trong điều kiện tương tự nguyên nhân gốc**:

~~~text
Observation window: 14 business days (illustrative)
Source scopes monitored: all approved settlement sources

Expected:
  mandatory evaluations coverage = 100%
  any confirmed missing key => release BLOCKED
  any CHECK_ERROR/MISSING_RESULT => release HOLD
  no silent-drop in raw->normalized reconciliation
  consumer corrections/restatement traceable
  no critical bypass without valid approval
~~~

**14 ngày chỉ là ví dụ**; risk-based policy có thể chọn dài hơn, hoặc cần đủ số batch/edge-case/peak events, không chỉ chờ thời gian trôi. Với tần suất ít và failure hiếm, **không xuất hiện incident mới** trong 14 ngày là bằng chứng rất yếu; phải bổ sung injection/mutation và số lần control thực sự chạy.

### 14.3. Không nhầm “không có lỗi” với “không có quan sát”

Giả sử sau sửa:

~~~text
expected production mandatory runs = 140
completed mandatory runs           = 130
checker errors                     =  10
confirmed DQ failures              =   0
~~~

Không được kết luận 100% CAPA effectiveness chỉ vì confirmed failures=0. **Mandatory measurement coverage=130/140≈92,86%**. Nếu 10 checker errors là những instances cần chạy để kiểm silent drop, reliability chưa đạt; gate vẫn phải HOLD chúng.

Ngược lại, nếu một mutation test cố ý drop key và gate chặn, đó là **PASS của kiểm soát**, mặc dù dataset mutated FAIL. Viết report sao cho không nhầm hai lớp.

### 14.4. Các metric hiệu lực cần mẫu số

| Metric | Mẫu số | Mục tiêu minh họa |
| --- | --- | --- |
| `mandatory_eval_coverage` | Expected mandatory rule instances. | 100% complete hoặc approved N/A. |
| `missing_raw_to_normalized_keys` | Expected source current keyset. | 0 silent drops; valid quarantine/hold có evidence. |
| `decision_partition_coverage` | Eligible distinct current business IDs. | 100% có đúng một final/hold decision. |
| `verified_source_manifest_coverage` | Expected source/period scopes. | 100% verified hoặc gate HOLD. |
| `critical_gate_bypass_count` | Attempted critical candidate publishes. | 0 unauthorized bypass. |
| `mutation_sensitivity` | Required injected faults. | 100% detected/blocked. |
| `reconciliation_latency` | Window starts to verified complete. | Theo business SLA. |
| `alert_to_ack` | Critical alerts delivered to on-call. | Theo severity policy. |
| `consumer_restated_coverage` | Confirmed affected consumer artifacts. | 100% addressed/approved plan. |
| `reopen_rate` | Closed CAPA checked in review period. | Theo policy; không tối ưu mù. |
| `last_known_good_age` | Time since active verified snapshot. | Bên dưới tolerated freshness window. |

**Thresholds không được tự đặt để hợp thức hóa dữ liệu sai**; với financial/critical hard gates, một confirmed duplicate effect vẫn có thể BLOCK dù tổng score cao.

### 14.5. Kiểm effectiveness bằng hồi quy và mutation

Những lỗi nên được tiêm trong môi trường test được kiểm soát:

1. Xóa đúng một expected current key khỏi normalized.
2. Thêm một extra output key ngoài manifest.
3. Tạo hai dòng output cho cùng business key.
4. Bỏ một merchant reference trong SCD as-of.
5. Tạo two overlapping SCD intervals khiến `JOIN` nhân dòng.
6. Gây checker timeout và quan sát typed `CHECK_ERROR`.
7. Xóa result của mandatory rule khỏi report.
8. Cho phép test runner chạy 0 tests.
9. Cho release gate dùng PASS của output snapshot khác.
10. Replay same logical operation sau DB commit/offset crash.
11. Giả lập privacy suppression trước backfill.
12. Tạo consumer export đã dùng S2 rồi sửa S3, xác minh restatement workflow.

Nếu một mutation khiến gate vẫn `READY`, CAPA chưa chứng minh hiệu lực. **Không thực hiện các mutation có side effect thật** trên payment provider production; dùng mock/stub/ephemeral test DB.

## 15. Versioned RCA report và phê duyệt kết luận

### 15.1. Phân biệt draft và final report

Một báo cáo có thể được phát hành theo các mốc:

~~~text
INITIAL FACT SHEET:
  What is known, containment, owners,
  what is not yet known, next checks.

PRELIMINARY RCA:
  Hypotheses, current evidence, first bad hop,
  impact matrix, proposed CAPA.

VERIFIED RCA:
  Confirmed mechanisms, independent review,
  rejected hypotheses, control failures, residual risks.

CAPA EFFECTIVENESS ADDENDUM:
  Implementation evidence, observation window,
  negative tests, outcome, closure approval.
~~~

Không phát hành một bản `FINAL` như thể mọi nguyên nhân đã được chứng minh nếu log/source snapshot đã hết hạn lưu hoặc chưa thể kiểm. Nêu rõ **unknowns, limitations, risk owner** và next steps.

### 15.2. Cơ chế approval

Các vai trò nên có:

- **Incident owner:** đảm bảo timeline, containment, status nhất quán.
- **Data/system owner:** xác nhận fix mechanism và source contract.
- **Business consumer owner:** xác nhận business impact, deadlines và restatement.
- **Quality/reliability reviewer:** độc lập kiểm evidence/test acceptance.
- **Security/privacy reviewer:** khi có quyền dữ liệu, consent, PII hoặc breach.
- **Release approver:** quyết định cho publish theo policy; không tự đổi historical measurement.

Không một cá nhân tự làm toàn bộ **viết code → tạo evidence → tự phê duyệt hiệu lực** đối với critical financial dataset khi chính sách đòi independence.

### 15.3. Mẫu executive summary đúng mức chứng cứ

~~~text
Incident:
  INC-DQ-20261210-01

Confirmed symptom:
  20/1000 expected bank operation IDs absent
  from normalized/settlement S2.

Confirmed first bad hop:
  Raw -> normalized under pinned source/reference snapshot.

Root-cause mechanism (after controlled reproduction):
  INNER JOIN omitted operations lacking merchant reference;
  no quarantine/hold decision captured for these keys.

Escape/control failure:
  Mandatory checker CHECK_ERROR was misinterpreted
  as PASS by release adapter.

Verified exposure:
  Finance report read S2 at 08:05.

Business effect:
  Pending/confirmed only after per-key report/ledger
  comparison; do not infer monetary impact from counts.

Containment:
  S2 marked unreliable, publication halted,
  corrected S3 published after mandatory revalidation.

CAPA:
  Join route fix; raw-to-decision keyset gate;
  typed checker outcomes; negative CI tests;
  consumer restatement runbook.

Effectiveness:
  To be independently verified over approved test suite
  and observation window.
~~~

Trong ca giả lập, thay `root-cause mechanism` thành confirmed **chỉ sau** khi thực thi causal reproduction và reviewer chấp thuận. Mẫu này thể hiện định dạng *sau khi xác minh*, không phải tự gắn kết luận sớm.

### 15.4. Phần limitations nên viết thế nào?

Ví dụ hợp lệ:

> Các phép so được thực hiện trên RAW-BANK-09-S1, MERCHANT-DIM-R7 và transformation v1/v2. Đã xác nhận 20 current bank operation keys không tồn tại trong normalized S2 và có 0 merchant matches. Còn thiếu read logs của một downstream export; vì vậy consumer exposure ngoài finance_report được phân loại UNKNOWN, không kết luận không ảnh hưởng. Không có đầy đủ evidence từ payment provider; không công bố số lượng external money effects cho tới khi đối soát xong.

Hồ sơ càng ghi rõ **giới hạn đo được**, quyết định của người đọc càng an toàn; không cần bịa câu trả lời để bản báo cáo trông “hoàn chỉnh”.

## 16. Java 17+: không đóng CAPA khi bằng chứng chưa đủ

Một lỗ hổng phổ biến của hệ thống ticket là cho phép chọn `DONE` ngay khi developer merge PR. Để giảm rủi ro, hồ sơ CAPA nên có domain policy/validator kiểm **bằng chứng triển khai và hiệu lực**, không chỉ dựa vào trạng thái người dùng tự khai.

### 16.1. Model và policy kiểm closure

Ví dụ Java 17+ dưới đây là logic thuần, tự chứa; các cờ `causeVerified`, `consumerRecoveryVerified` và metadata `verifiedByIndependentReviewer` phải được **hệ thống quyền/trusted evidence service** xác minh trước khi truyền vào. Một client ngoài không được tự khai những cờ này.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class RcaClosurePolicy {
    private RcaClosurePolicy() {}

    public enum ActionStatus {
        PLANNED,
        IMPLEMENTED,
        VERIFIED_IMPLEMENTED,
        OBSERVING,
        VERIFIED_EFFECTIVE,
        CANCELLED
    }

    public enum EvidenceType {
        IMPLEMENTATION,
        EFFECTIVENESS
    }

    public enum TestOutcome {
        PASS,
        FAIL,
        CHECK_ERROR,
        PENDING
    }

    public enum ClosureDecision {
        READY_FOR_APPROVAL,
        NOT_READY
    }

    public record CapaAction(
            String actionId,
            String ownerTeam,
            boolean mandatoryForClosure,
            ActionStatus status,
            String approvedArtifactDigest,
            String approvedPolicyVersion) {}

    public record VerifiedTest(
            String verificationId,
            String actionId,
            EvidenceType type,
            TestOutcome outcome,
            String testedArtifactDigest,
            String testedPolicyVersion,
            String evidenceRef,
            boolean independentlyVerified,
            Instant verifiedAt) {}

    public record IncidentContext(
            String incidentId,
            boolean containmentReviewed,
            boolean causeEvidenceVerified,
            boolean sourceAndDataRevalidated,
            boolean allMandatoryDqRulesComplete,
            boolean consumerRecoveryReviewed,
            boolean privacyAndPermissionsReviewed,
            boolean residualRiskApproved) {}

    public record ClosureReport(
            ClosureDecision decision,
            List<String> blockers,
            int mandatoryActionCount,
            int evidenceVerifiedActionCount) {}

    private static boolean filled(String value) {
        return value != null && !value.isBlank();
    }

    private static boolean matchesApprovedVersion(
            CapaAction action,
            VerifiedTest evidence) {
        return action.approvedArtifactDigest().equals(
                    evidence.testedArtifactDigest())
            && action.approvedPolicyVersion().equals(
                    evidence.testedPolicyVersion());
    }

    public static ClosureReport evaluate(
            IncidentContext incident,
            List<CapaAction> actions,
            List<VerifiedTest> tests) {

        if (incident == null || actions == null
                || tests == null
                || !filled(incident.incidentId())) {
            throw new IllegalArgumentException(
                    "Missing incident/actions/test evidence");
        }

        List<String> blockers = new ArrayList<>();
        if (!incident.containmentReviewed()) {
            blockers.add("CONTAINMENT_NOT_REVIEWED");
        }
        if (!incident.causeEvidenceVerified()) {
            blockers.add("ROOT_CAUSE_NOT_VERIFIED");
        }
        if (!incident.sourceAndDataRevalidated()) {
            blockers.add("CORRECTED_DATA_NOT_REVALIDATED");
        }
        if (!incident.allMandatoryDqRulesComplete()) {
            blockers.add("MANDATORY_DQ_RESULTS_INCOMPLETE");
        }
        if (!incident.consumerRecoveryReviewed()) {
            blockers.add("CONSUMER_RECOVERY_UNREVIEWED");
        }
        if (!incident.privacyAndPermissionsReviewed()) {
            blockers.add("PRIVACY_PERMISSION_REVIEW_MISSING");
        }
        if (!incident.residualRiskApproved()) {
            blockers.add("RESIDUAL_RISK_NOT_APPROVED");
        }

        Map<String, CapaAction> expected = new HashMap<>();
        int mandatory = 0;
        for (CapaAction action : actions) {
            if (action == null
                    || !filled(action.actionId())
                    || !filled(action.ownerTeam())
                    || action.status() == null
                    || !filled(action.approvedArtifactDigest())
                    || !filled(action.approvedPolicyVersion())
                    || expected.putIfAbsent(
                         action.actionId(), action) != null) {
                throw new IllegalArgumentException(
                    "Duplicate/invalid action registry");
            }
            if (action.mandatoryForClosure()) {
                mandatory++;
            }
        }

        if (mandatory == 0) {
            blockers.add("NO_MANDATORY_CAPA_ACTIONS");
        }

        Map<String, List<VerifiedTest>> byAction =
                new HashMap<>();
        Set<String> verificationIds = new HashSet<>();
        for (VerifiedTest evidence : tests) {
            if (evidence == null
                    || !filled(evidence.verificationId())
                    || !verificationIds.add(
                         evidence.verificationId())
                    || !expected.containsKey(
                         evidence.actionId())
                    || evidence.type() == null
                    || evidence.outcome() == null
                    || !filled(evidence.testedArtifactDigest())
                    || !filled(evidence.testedPolicyVersion())
                    || !filled(evidence.evidenceRef())
                    || evidence.verifiedAt() == null) {
                throw new IllegalArgumentException(
                    "Duplicate/invalid test evidence");
            }
            byAction.computeIfAbsent(
                evidence.actionId(),
                ignored -> new ArrayList<>()).add(evidence);
        }

        int verifiedActions = 0;
        for (CapaAction action : actions) {
            if (!action.mandatoryForClosure()) {
                continue;
            }
            if (action.status()
                    != ActionStatus.VERIFIED_EFFECTIVE) {
                blockers.add(
                    action.actionId() + ":NOT_VERIFIED_EFFECTIVE");
                continue;
            }

            List<VerifiedTest> candidates =
                byAction.getOrDefault(
                    action.actionId(), List.of());
            boolean implementationPassed = false;
            boolean effectivenessPassed = false;

            for (VerifiedTest test : candidates) {
                if (test.outcome() != TestOutcome.PASS
                        || !test.independentlyVerified()
                        || !matchesApprovedVersion(
                            action, test)) {
                    continue;
                }
                if (test.type()
                        == EvidenceType.IMPLEMENTATION) {
                    implementationPassed = true;
                }
                if (test.type()
                        == EvidenceType.EFFECTIVENESS) {
                    effectivenessPassed = true;
                }
            }

            if (!implementationPassed) {
                blockers.add(
                    action.actionId()
                    + ":IMPLEMENTATION_EVIDENCE_MISSING");
            }
            if (!effectivenessPassed) {
                blockers.add(
                    action.actionId()
                    + ":EFFECTIVENESS_EVIDENCE_MISSING");
            }
            if (implementationPassed && effectivenessPassed) {
                verifiedActions++;
            }
        }

        blockers.sort(String::compareTo);
        ClosureDecision decision = blockers.isEmpty()
            ? ClosureDecision.READY_FOR_APPROVAL
            : ClosureDecision.NOT_READY;
        return new ClosureReport(
            decision,
            List.copyOf(blockers),
            mandatory,
            verifiedActions);
    }
}
~~~

### 16.2. Vì sao logic này fail-closed?

- Không có mandatory CAPA → `NOT_READY`; không “mọi action đều DONE” khi danh sách rỗng.
- Status `IMPLEMENTED`, `OBSERVING` hoặc `CANCELLED` không được xem là verified effectiveness.
- Phải có **cả** `IMPLEMENTATION` và `EFFECTIVENESS` PASS.
- Evidence phải có independent verification, matching approved artifact/policy version.
- `CHECK_ERROR`, `PENDING` hoặc `FAIL` không được count là PASS.
- Root cause, source revalidation, mandatory DQ, consumer recovery, privacy và residual risk đều là gates riêng.
- Duplicate action/evidence IDs là **lỗi configuration**, không chọn last-writer-wins.
- `READY_FOR_APPROVAL` chỉ là kết quả xét điều kiện trước khi người có quyền quyết định **CLOSED**; không tự sửa incident.

**Giới hạn cố ý:** Một action có thể cần nhiều required tests và số lần chạy trong observation window; ở đây code chỉ yêu cầu ít nhất một implementation PASS và một effectiveness PASS đúng version. Production phải có **expected verification test registry** cho từng action, expiry, scope/tenant, đủ batch count, observation window, evidence signatures và temporal ordering để tránh chọn một PASS bất kỳ. `approvedArtifactDigest` nên là digest thật đã được tin cậy; mã này chỉ so chuỗi.

### 16.3. Demo negative và positive cases

~~~java
import java.time.Instant;
import java.util.List;

public final class RcaClosurePolicyDemo {
    private RcaClosurePolicyDemo() {}

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        var action = new RcaClosurePolicy.CapaAction(
            "A2-KEYSET",
            "dq-platform",
            true,
            RcaClosurePolicy.ActionStatus.VERIFIED_EFFECTIVE,
            "build-v3",
            "DQ-POLICY-v3");

        var context = new RcaClosurePolicy.IncidentContext(
            "INC-DQ-20261210-01",
            true,  // containment reviewed
            true,  // cause evidence independently verified
            true,  // corrected source and output verified
            true,  // all mandatory DQ checks complete
            true,  // exposed consumers reviewed
            true,  // privacy/permissions reviewed
            true); // residual risk approved

        Instant now = Instant.parse(
            "2026-12-12T12:00:00Z");

        var implementation = new RcaClosurePolicy.VerifiedTest(
            "V-IMPLEMENT",
            "A2-KEYSET",
            RcaClosurePolicy.EvidenceType.IMPLEMENTATION,
            RcaClosurePolicy.TestOutcome.PASS,
            "build-v3","DQ-POLICY-v3",
            "secure-ref:A2/implementation",
            true,now);

        var checkerError = new RcaClosurePolicy.VerifiedTest(
            "V-EFFECTIVENESS",
            "A2-KEYSET",
            RcaClosurePolicy.EvidenceType.EFFECTIVENESS,
            RcaClosurePolicy.TestOutcome.CHECK_ERROR,
            "build-v3","DQ-POLICY-v3",
            "secure-ref:A2/validator-error",
            true,now);

        var blocked = RcaClosurePolicy.evaluate(
            context,
            List.of(action),
            List.of(implementation, checkerError));
        require(
            blocked.decision()
                == RcaClosurePolicy.ClosureDecision.NOT_READY,
            "CHECK_ERROR must not allow CAPA closure");
        require(
            blocked.blockers().contains(
                "A2-KEYSET:EFFECTIVENESS_EVIDENCE_MISSING"),
            "Missing effectiveness finding was hidden");

        var effective = new RcaClosurePolicy.VerifiedTest(
            "V-EFFECTIVENESS-2",
            "A2-KEYSET",
            RcaClosurePolicy.EvidenceType.EFFECTIVENESS,
            RcaClosurePolicy.TestOutcome.PASS,
            "build-v3","DQ-POLICY-v3",
            "secure-ref:A2/observed-control-working",
            true,now);

        var ready = RcaClosurePolicy.evaluate(
            context,
            List.of(action),
            List.of(implementation,effective));
        require(
            ready.decision()
                == RcaClosurePolicy.ClosureDecision
                   .READY_FOR_APPROVAL,
            "Verified fixture should be ready for approval");

        var noConsumerRecovery =
            new RcaClosurePolicy.IncidentContext(
                context.incidentId(),
                true,true,true,true,false,true,true);
        var stillBlocked = RcaClosurePolicy.evaluate(
            noConsumerRecovery,
            List.of(action),
            List.of(implementation,effective));
        require(
            stillBlocked.decision()
                == RcaClosurePolicy.ClosureDecision.NOT_READY,
            "Consumer recovery review cannot be skipped");

        System.out.println(
            "RCA closure policy fixture checks passed");
    }
}
~~~

Ví dụ đặt hai lớp Java trong cùng package; `Demo.main` có assertions nhưng **chưa tự chạy trong Maven CI** trừ khi build thực thi `main` hoặc chuyển thành JUnit/TestNG test class. Bài học không biên dịch/chạy những đoạn mã này trên máy người học; khi áp dụng phải kiểm Java version/dependencies và **số test đã được runner phát hiện**.

### 16.4. JUnit 5: bắt hành vi fail-closed trong CI

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

public final class RcaClosurePolicyTest {
    @Test
    void missingRequiredEffectivenessMustBlock() {
        var incident = new RcaClosurePolicy.IncidentContext(
            "I1",true,true,true,true,true,true,true);
        var action = new RcaClosurePolicy.CapaAction(
            "A1","dq-platform",true,
            RcaClosurePolicy.ActionStatus.VERIFIED_EFFECTIVE,
            "build-1","policy-1");
        var implementation = new RcaClosurePolicy.VerifiedTest(
            "V1","A1",
            RcaClosurePolicy.EvidenceType.IMPLEMENTATION,
            RcaClosurePolicy.TestOutcome.PASS,
            "build-1","policy-1","secure-ref:test",
            true, Instant.parse("2026-12-12T00:00:00Z"));

        var report = RcaClosurePolicy.evaluate(
            incident,List.of(action),List.of(implementation));
        assertEquals(
            RcaClosurePolicy.ClosureDecision.NOT_READY,
            report.decision());
        assertTrue(report.blockers().contains(
            "A1:EFFECTIVENESS_EVIDENCE_MISSING"));
    }
}
~~~

Để chạy test này qua Maven, cần JUnit Jupiter và Maven Surefire cấu hình version tương thích, `failIfNoTests` theo policy, và required CI job kiểm test count. **Zero tests executed không có nghĩa tests PASS**.

## 17. CI/CD và release gate như một CAPA của hệ thống

### 17.1. Test ở PR, kiểm ở runtime và publish là ba giai đoạn

| Stage | Cái được xác minh | Nếu fail |
| --- | --- | --- |
| PR/CI | Unit/golden fixtures cho join, SCD, missing parent, registry, checker states. | Không merge. |
| Build | Immutable image/artifact digest, migration compatibility, security checks. | Không tạo candidate đáng tin. |
| Staging shadow | v1/v2 cùng pinned source/reference; compare keyset, decisions, values. | Không promote. |
| Prepublish runtime | Manifest đầy đủ; expected mandatory rules có result; no critical FAIL/UNKNOWN. | HOLD/BLOCK snapshot. |
| Publish | Trusted attestation đúng artifact/output snapshot/policy và quyền release; atomic pointer. | Giữ last-known-good. |
| Postpublish | Source/consumer freshness, data drift, wrong effects, alert/lineage health. | Incident, rollback/restatement theo policy. |

**CI xanh của một commit không chứng minh source dữ liệu production hôm nay đầy đủ.** Runtime keyset/manifest verification không thể thay bằng SQL golden fixture. Đồng thời, một runtime checker timeout phải chặn publication, **không** tự chứng minh source invalid.

### 17.2. Bẫy `0 rows` trong SQL test

**Sai:**

~~~sql
-- Query này trả 2 rows nhưng psql có thể exit=0.
SELECT b.bank_operation_id
FROM rca_current_raw AS b
LEFT JOIN rca_normalized_bad AS n
  ON n.tenant_id = b.tenant_id
 AND n.source_system = b.source_system
 AND n.bank_operation_id = b.bank_operation_id
WHERE n.bank_operation_id IS NULL;
~~~

**Đúng về cơ chế:** assert expected discrepancy count bằng 0 bằng `RAISE EXCEPTION` trong một SQL test script hoặc test framework có mapping query failures→nonzero process exit. Khi chạy qua shell/CI, dùng `psql -X -v ON_ERROR_STOP=1`; không thêm `|| true` hoặc `continue-on-error` cho mandatory gate.

### 17.3. Tránh stale attestation

Không được dùng:

~~~text
code-v3 tests on input snapshot S1
reconciles S1 successfully
runtime candidate built from source S2
release reads old S1 PASS
~~~

Để kiểm:

~~~text
build_artifact_digest
input/source/reference snapshot IDs
candidate_output_snapshot_id
policy/rule registry digest
evaluation_id and expected_rule_instances
verified_at / permission_as_of
release_authorization / active_snapshot predecessor
~~~

Nếu một yếu tố bất đồng, **revalidate**; không “mượn” PASS từ snapshot cũ. Nếu CAS active pointer ảnh hưởng 0 rows vì một release khác đã tới trước, phải recheck/rerun theo protocol, không báo publish success giả.

### 17.4. Hai sự cố có thể bị bỏ sót khi chỉ kiểm build

- **Nguồn im lặng hoàn toàn:** SQL fixture vẫn PASS, runtime không có bank data; nếu không có expected source registry, query `GROUP BY source` trả 0 rows và dashboard có thể xanh giả.
- **Validator outage:** DQ source có thể đầy đủ nhưng checker không trả kết quả; bộ chuyển đổi `CHECK_ERROR→PASS` làm release sai. CAPA phải bắt cả tình huống không có measurement result.

### 17.5. Canary và rollback cần giả lập external effects

Nếu transformation gây capture/refund/email:

- Shadow-run dùng **no-op/mock sink**; không gọi provider thật cho cả v1 và v2.
- Business operation IDs ổn định qua retry; provider timeout sau khả năng đã thực hiện operation là `UNKNOWN_EFFECT`.
- Kafka transactions không tự bao phủ DB/third-party payment; dùng inbox/outbox, reconciliation và provider-specific idempotency.
- Rollback data snapshot pointer không undo external business effects; cần approved compensation/reconciliation.

RCA có thể chỉ rõ code/data defects đã sửa nhưng **consumer reports/external operations** vẫn phải được xử lý ở một workstream khác.

## 18. Quy trình phản ứng sự cố khi nguyên nhân chưa rõ

### 18.1. Triage và containment theo mức rủi ro

Khi quality alert xuất hiện:

1. **Xác thực alert:** rule/version, expected/observed, measurement state, scope, denominator và evidence. Không tự gắn `FAIL` cho checker không đo được.
2. **Kiểm publish boundary:** candidate chưa publish, đã publish hay có consumer đã đọc? Nếu chưa, hold theo policy; nếu đã, đánh giá exposure.
3. **Bảo toàn evidence:** pin source/reference/output snapshots, code/policy digests, alert/test logs, graph as-of, consumer read/export events.
4. **Đánh giá severity:** critical business effect/privacy/data loss; notify incident commander theo policy.
5. **Phân công investigation streams:** source/intake, transform, checker/release, consumers và governance.
6. **Thiết lập rollback/recovery:** giữ last-known-good nếu được phép; không tự xóa bad candidate khi cần forensic evidence.
7. **Cập nhật trạng thái UNKNOWN:** nói rõ các nhánh chưa chứng minh; đặt bounded next checks và owner.

Không phải lúc nào cũng nên tắt toàn bộ pipeline: với source outage, có thể vẫn ingest vào staging, retry và giữ dữ liệu chưa xác minh khỏi serving. **Fail-closed ở release boundary** không nhất thiết tương đương kill all ingestion.

### 18.2. Sự khác nhau giữa “nguồn chưa đủ” và “nguồn bị lỗi”

Một nguồn không gửi file nào:

~~~text
expected_source_registry: bank required
observed_records: 0
manifest: not received
checker: no authoritative expected keyset

measurement: PENDING/UNKNOWN or CHECK_ERROR/UNKNOWN
not: COMPLETE_ZERO
release: HOLD
~~~

Nếu manifest có thẩm quyền `COMPLETE` và expected keys=0, đó có thể là `COMPLETE_ZERO` hợp lệ. Đối với mẫu số 0/0, reported completeness rate phải **N/A**, không tự 100%. Trong RCA, đo sai trạng thái source có thể là **monitoring root cause** độc lập với data processing bug.

### 18.3. Mốc thời gian cập nhật stakeholders

Một thông báo nên phân biệt:

~~~text
What is confirmed:
  bank normalized S2 missing 20 expected operation IDs.

What is uncertain:
  monetary impact and exports not fully reconciled.

What we have contained:
  further S2 publication and dependent batch refresh.

What is being investigated:
  first bad hop, checker/release bypass and consumers.

Next checkpoints:
  evidence review, business report comparison,
  corrected snapshot and independent verification.

Owner/escalation:
  settlement-data incident lead, finance-reporting owner.
~~~

Không đưa raw bank IDs, account numbers, PAN, authentication tokens hoặc customer PII vào thông báo chung. Dùng `secure-ref` và quyền truy cập phù hợp.

### 18.4. Bàn giao giữa ca trực

RCA không được phụ thuộc người trực còn nhớ:

~~~text
current release state
last-known-good snapshot and age
affected candidate snapshot(s)
completed and pending verification steps
open hypotheses and disconfirming tests
critical risk / customer impact
source/consumer owners + contacts
next safe operational action
what NOT to do (e.g., do not replay external capture)
rollback/restatement decision authority
~~~

Một runbook tốt ghi **đúng hành động có quyền và phạm vi**, tránh câu “chạy lại job” mà không xác định idempotency/operation boundary.

## 19. RCA cho batch, streaming và side effects

### 19.1. Batch: input manifests và file completeness

Nếu một daily job có bốn source files nhưng chỉ nhận ba:

~~~text
expected files: 4 from source registry/manifest
received files: 3
job status: SUCCESS
curated rows: 980
validator run: missing
~~~

**Không** kết luận code parser sai chỉ vì curated count thấp. Cần kiểm:

- Source manifest/finality: files nào expected?
- Delivery/checksum và byte/record counts.
- Ingest/quarantine/reject/hold reconciliation.
- Transformation output keysets và partitions.
- Business calendar/deadline.
- Checker execution/error, release gate and consumer snapshots.

Nếu thiếu file do upstream delivery, **source/transport cause** có thể confirmed sau chứng cứ; nếu file đã có nhưng ingest skip, **pipeline cause** khác. Preventive actions cho hai tình huống không giống nhau.

### 19.2. Streaming: watermark không chứng minh parent hoàn chỉnh

Ví dụ:

~~~text
event_time window: [09:00,09:10)
allowed_lateness: 5 minutes
watermark_at_09:12: 09:12
source parent manifest: PENDING
required consumer feature ready: 09:18
~~~

Tại 09:12, orphan/missing parent có thể `PENDING`. Sau source finality đã kiểm mà parent vẫn missing, có thể `COMPLETE/FAIL` theo contract. Consumer lag=0 chỉ chứng minh nó bắt kịp broker offsets **đã nhận**; producer im lặng có thể tạo lag=0 nhưng data business vẫn thiếu.

RCA cần ghim:

~~~text
topic / partition / offset / checkpoint
logical event ID and source revision
event_time / processing_time / emitted_at
watermark / grace / finality policy
parent/reference snapshot as-of
source heartbeat or manifest state
consumer feature/run ID
~~~

### 19.3. Retry và exactly-once theo phạm vi

Nếu Kafka message được gửi lại sau crash, một business operation có thể có nhiều physical receipts. Kafka transaction trong phạm vi broker không tự tạo transaction atomic giữa Kafka, PostgreSQL, object store và provider payment.

Cần:

- **Inbox** nhận event theo stable logical key, dedupe có policy.
- **Outbox** phát event sau commit dữ liệu, giữ event ID qua retry.
- **Business operation ledger** theo `(tenant,operation_type,operation_id)`.
- **Provider idempotency token** ổn định trong cùng business operation.
- **UNKNOWN_EFFECT** khi provider timeout sau khả năng đã thực hiện lệnh.
- **Reconciliation**, không tạo operation ID/token mới tùy tiện.

Trong RCA của duplicate charge, **physical duplicate event** không tự là confirmed duplicate business effect; cần evidence từ provider/ledger. Một compensation có thể ảnh hưởng tiền thật, phải có người phê duyệt có thẩm quyền.

### 19.4. Replay và privacy erasure

Nếu khách hàng có valid erasure/suppression request sau snapshot S2, replay dữ liệu lịch sử phải tôn trọng **quyền hiện hành**, kể cả khi business logic thuần tạo ra bản ghi giống hệt ban đầu. Không yêu cầu bitwise replay identical rồi tái xuất PII bị cấm.

Với dữ liệu nhạy cảm, forensic evidence cần retention/access policy và opaque refs; không giữ raw payload vô thời hạn “để phục vụ RCA”. Privacy/legal/security review có thể là hard gate riêng trước remediation.

## 20. Giám sát các CAPA và kiểm soát hậu sự cố

### 20.1. Dashboard không chỉ hiển thị số incident đã đóng

| Metric | Mẫu số/đơn vị | Điều cần tránh |
| --- | --- | --- |
| `open_critical_incidents` | Incidents, distinct ID. | Group events từ cùng incident thành nhiều incidents. |
| `incident_age_p95` | Thời gian kể từ detected. | Đóng ticket giả để giảm tuổi. |
| `time_to_contain` | From detected→containment effective. | Chỉ ghi “đã nhận” không chứng minh containment. |
| `first_bad_hop_verified_rate` | Incidents cần per-hop analysis. | Chốt cause từ graph dependency alone. |
| `cause_hypotheses_unverified` | Hypotheses OPEN/SUPPORTED. | Xóa unsupported để đẹp dashboard. |
| `capa_owner_coverage` | Expected mandatory actions có owner. | Action không owner không nằm denominator. |
| `capa_overdue_count` | Approved due dates và current status. | Gia hạn không phê duyệt. |
| `implementation_verified_rate` | Required actions có implementation evidence. | Đếm merge PR như verified. |
| `effectiveness_verified_rate` | Required actions qua expected tests/window. | Một test PASS bất kỳ đủ mọi scope. |
| `mutation_detection_rate` | Injected fault cases trong approved suite. | Bỏ case FAIL khỏi mẫu số. |
| `mandatory_rule_coverage` | Expected instances per production scope. | Checker outage biến thành 0% invalid. |
| `source_manifest_coverage` | Expected source scopes. | Nguồn vắng mất khỏi report. |
| `consumer_recovery_coverage` | Exposed/at-risk artifacts cần xử lý. | Data corrected nhưng export/model cũ tồn tại. |
| `recurrence_rate_by_failure_mode` | Production periods/asset scopes trong observation window. | So giữa policy versions khác nhau. |
| `historical_on_time_rate` | Expected periods/events đúng calendar. | Backfill chỉnh ready_at lịch sử. |
| `last_known_good_age` | Thời gian từ snapshot verified đang active. | Data cũ kéo dài nhưng job vẫn xanh. |

### 20.2. Không đánh giá CAPA bằng “0 incidents” đơn độc

Ví dụ trước sửa có 100 daily runs, trong đó 5 release bypass; sau sửa mới có 2 daily runs và chưa thấy bypass. Gọi recurrence rate “giảm từ 5% xuống 0%” mà không nói sample size/observation window rất dễ đánh lừa.

Nên kết hợp:

~~~text
population/eligible runs
expected source + rule coverage
observed real incidents
negative mutation test results
release attempts vs blocked attempts
data and policy versions
sampling/statistical uncertainty
seasonality/source mix
~~~

Một control thật sự mạnh nên **chặn lỗi tiêm có kiểm soát**, xử lý đúng lỗi đo và có evidence ở production scopes; không chỉ vì số dashboard alerts giảm.

### 20.3. Kiểm hiệu quả kiểm soát theo cohort

Tránh Simpson’s paradox:

~~~text
before:
  tenant A: 90 good / 100
  tenant B: 10 good / 10

after:
  tenant A: 10 good / 10
  tenant B: 90 good / 100
~~~

Aggregate good rate trước=100/110≈90,91% và sau=100/110≈90,91%, dù tenant A cải thiện và tenant B giảm. Khi CAPA áp cho tenant A, phải theo dõi tenant/source/policy/version cohort thay vì chỉ tổng portfolio.

**Mẫu số cũng có thể thay đổi** khi nguồn im lặng hoặc checker lỗi. Ghi expected vs observed scopes và statistical support.

### 20.4. Lịch review và expiry

CAPA không có điểm kết thúc tự động cho mọi trường hợp. Một số rủi ro cần:

- Review sau mỗi kỳ batch quan trọng.
- Kiểm lại khi schema/source/merchant reference semantics đổi.
- Re-open khi có recurrence cùng failure-mode signature.
- Kiểm owner và alert route khi nhóm tổ chức thay đổi.
- Rerun mutation suite sau nâng PostgreSQL/Java/pipeline framework.
- Review waiver/exception trước khi hết hạn.
- Kiểm privacy/legal policy trước backfill hoặc tái hiện dữ liệu nhạy cảm.

Ghi `next_review_at` và owner. Không âm thầm hết hạn giám sát ngay sau khi incident được đóng.

## 21. Mẫu hồ sơ RCA có thể tái sử dụng

Một hồ sơ nên có **bản tóm tắt cho business** và **phụ lục kỹ thuật có thể tái lập**. Các mục sau là khung tham khảo, không thay biểu mẫu/luồng phê duyệt của tổ chức.

### 21.1. Đầu mục cho báo cáo chính

~~~text
1. Incident identification and classification
2. Business/data product context and intended usage
3. Detection: rule, source, metric, measurement state
4. Immediate containment, current release state
5. What happened: precise timeline with timezones
6. Expected vs observed: units/grains/snapshots
7. Impact: affected keys, data values, consumers,
   business decisions, historical SLA, unknowns
8. Investigation method and hypothesis register
9. Verified causal mechanisms and failed controls
10. Alternative hypotheses rejected or still open
11. Recovery: source, output, downstream artifacts
12. CAPA: action, owner, due, dependencies, gates
13. Verification of implementation and effectiveness
14. Residual risks, exceptions, approvals, revisit date
15. Evidence manifest, references, retention/access
~~~

### 21.2. JSON dossier minh họa, không chứa raw financial payload

~~~json
{
  "incidentId": "INC-DQ-20261210-01",
  "schemaVersion": "rca-v1",
  "assetId": "settlement_daily",
  "intendedUsage": "financial_settlement",
  "tenantScope": "A",
  "businessPeriod": "2026-12-09",
  "severity": "HIGH",
  "status": "INVESTIGATING",
  "detectedAt": "2026-12-10T01:12:00Z",
  "businessDeadline": "2026-12-10T01:00:00Z",
  "sourceManifestId": "BANK-MANIFEST-09",
  "sourceSnapshotId": "RAW-BANK-09-S1",
  "referenceSnapshotId": "MERCHANT-DIM-R7",
  "badOutputSnapshotId": "SETTLEMENT-S2",
  "correctedOutputSnapshotId": "SETTLEMENT-S3",
  "policyVersion": "DQ-POLICY-v3",
  "ruleId": "RAW_TO_NORMALIZED_KEYSET",
  "measurementState": "COMPLETE",
  "dataOutcome": "FAIL",
  "businessKeyGrain": "(tenant,bank_operation_id)",
  "expectedDistinctKeys": 1000,
  "observedDistinctKeys": 980,
  "missingDistinctKeys": 20,
  "dataCauseState": "SUPPORTED_PENDING_REPRODUCTION",
  "escapeControlState": "SUPPORTED_PENDING_REVIEW",
  "exposedConsumerEvidence": [
    "secure-ref:finance/read-S2-0805"
  ],
  "unknownImpact": [
    "external exports",
    "monetary delta before ledger reconciliation"
  ],
  "containmentRef": "secure-ref:incident/S2-hold",
  "capaActionIds": [
    "A1-JOIN", "A2-KEYSET", "A3-CI",
    "A4-ADAPTER", "A5-RECOVERY"
  ],
  "evidenceManifestRef": "secure-ref:incident/evidence-index",
  "ownerTeam": "settlement-data",
  "approvedForClosure": false
}
~~~

**Trạng thái `SUPPORTED_PENDING_REPRODUCTION` và `SUPPORTED_PENDING_REVIEW` không đồng nghĩa `CAUSE_CONFIRMED`.** Một bản final phải bổ sung test/reviewer evidence. Thời gian UTC ở JSON: 08:12 UTC+7 = 01:12 UTC và 08:00 UTC+7 = 01:00 UTC.

### 21.3. Bảng CAPA hành động liên hệ trực tiếp với cause

| Cause/control finding | Action | Owner | Verification | Ngày/mốc |
| --- | --- | --- | --- | --- |
| Reference missing bị silent drop | A1: route HOLD/resolve theo contract; không nhân rows. | Bank-normalization. | Inject missing M5, M6 → one decision/key. | Approved milestone. |
| Thiếu source-to-normalized invariant | A2: mandatory keyset/decision rule. | DQ platform. | Inject dropped/extra key → gate BLOCK. | Trước release tiếp. |
| Fixtures thiếu missing-parent/SCD overlap | A3: CI regression/mutation suite. | Data engineering. | Required tests >0; mutation sensitivity. | Trước merge. |
| CHECK_ERROR được mapped PASS | A4: typed checker contract và fail-closed gate. | Release platform. | Checker outage → HOLD, stale PASS rejected. | Trước publish. |
| Finance consumer dùng S2 | A5: restatement/export tracing và notification. | Finance reporting. | Verified S3 refresh, export inventory/owner sign-off. | Theo business deadline. |

Mọi action cần **due_at, owner và approver thật** khi nhập hệ thống. “Approved milestone” ở bảng này là placeholder của tài liệu học, không phải ngày hẹn đã được phê duyệt.

### 21.4. Câu kết luận mẫu vừa đủ chứng cứ

> Trên source snapshot và reference snapshot đã được cố định, normalized v2 thiếu hai current bank operation IDs trong fixture tái hiện. Hai IDs không có merchant match tại as-of và phép `INNER JOIN` đã loại chúng; không có decision HOLD/quarantine. Một đường kiểm soát khác cho thấy release adapter có thể coi checker `CHECK_ERROR` là PASS, nên cần khắc phục riêng. Việc finance_report đọc S2 đã được xác minh, nhưng giá trị tiền và ảnh hưởng tới các export ngoài hệ thống còn cần đối soát. Chưa đóng CAPA trước khi các negative tests, production coverage và consumer recovery được independent review.

Không khẳng định từ fixture 2/6 rằng production nhất định thiếu đúng 20/1000; production figures phải dựa trên **production snapshots/evidence** được xác minh riêng.

## 22. Phê duyệt thay đổi và rủi ro còn lại

### 22.1. Một quyết định release cần nhiều cổng

RCA có thể dẫn đến một remediation release:

~~~text
code_build_digest VERIFIED
source_manifest COMPLETE and authorized
all expected mandatory DQ rules accounted for
no confirmed critical data integrity failure
no unresolved CHECK_ERROR/PENDING mandatory
privacy/permission governance APPROVED
consumer/contract compatibility reviewed
atomic promotion with expected predecessor
rollback/restatement strategy recorded
~~~

Nếu một control thiếu, release gate phải **HOLD/BLOCK** theo policy, không nới weighted score để bù. Với một data product exploration ít rủi ro, policy có thể cho partial publish có gắn warnings; với financial settlement, missing mandatory bank operations thường là hard stop.

### 22.2. Waiver có phạm vi, thời hạn và approval

Với một **noncritical optional rule**, có thể chấp thuận ngoại lệ:

~~~text
exception_id / rule_id / tenant/source/usage scope
requested_by / reason / business impact
mitigation / data limitations disclosed
approved_by / approved_at / expires_at
evidence_ref / review schedule
~~~

Không tự cho phép waiver với **privacy/legal/security hard gate** hoặc confirmed duplicate business effects nếu policy cấm. Incident RCA không phải giấy phép vượt quyền nhằm kịp release.

### 22.3. Residual risk cần nói thành điều kiện quan sát

Ví dụ:

~~~text
Residual risk:
  merchant reference may arrive late after bank source finality

Mitigation:
  HOLD unresolved operations; last-known-good active;
  no silent drop; alert steward after agreed grace.

Risk accepted by:
  named business owner under approved policy version.

Re-evaluate when:
  merchant source SLA breached,
  unresolved backlog threshold exceeded,
  schema/reference version changes.
~~~

“Rủi ro còn lại thấp” mà không có owner, scope, dấu hiệu theo dõi và lịch review là kết luận không thể kiểm chứng.

### 22.4. Khả năng rollback không luôn là rollback code

Ba tình huống:

1. **Code mới gây sai và chưa publish data:** không promote, sửa hoặc rollback code; giữ candidate/evidence.
2. **Data sai đã publish nhưng code hiện tại khỏe:** quay active pointer về last-known-good nếu tương thích và được phép, sau đó restatement.
3. **Schema migration không backward-compatible:** rollback code cũ có thể làm dữ liệu hỏng; cần expand–migrate–contract, forward-fix hoặc restore plan.

Với external side effects (money/email/API), data pointer rollback không tự undo hoạt động bên ngoài; cần **business ledger và compensation protocol**.

## 23. Những câu hỏi kiểm tra độ sâu của RCA

Một reviewer có thể dùng bảng này trước khi chấp thuận report:

| Câu hỏi | Chỉ dấu hồ sơ đạt |
| --- | --- |
| **Rule đang đo đúng grain chưa?** | Có identity, eligibility, denominator, snapshot. |
| **Nguồn có thật sự đủ?** | Verified expected registry + manifest, không chỉ observed rows. |
| **Sai lệch xuất hiện ở hop nào?** | Anti-join và value comparison per-hop có cùng as-of. |
| **Có phép biến đổi hợp lệ làm count giảm?** | Quarantine/hold/exclusions được đối soát, không silent drop. |
| **Root cause có counterfactual test?** | Chỉ đổi code/config gây outcome thay đổi theo dự kiến. |
| **Có hypothesis bị bác bỏ?** | Ghi evidence và lý do, không xóa lịch sử. |
| **Các control nào thất bại?** | Test, checker, expected-rule registry, release gate, monitoring. |
| **Checker state được hiểu đúng?** | CHECK_ERROR/PENDING/MISSING_RESULT không PASS. |
| **Đã xác minh consumer exposure?** | Verified read/publish snapshot, graph/field usage. |
| **Có hậu quả tài chính xác nhận?** | Ledger/per-key amounts, không suy từ row count. |
| **Historical SLA giữ nguyên?** | Deadline-as-of và corrected ready-at riêng. |
| **CAPA có owner và negative tests?** | Action records với acceptance/effectiveness evidence. |
| **Kiểm hiệu lực vượt một test PASS?** | Observation window, population, expected tests và coverage. |
| **Có rủi ro pháp lý/bảo mật?** | Privacy/access review, redacted evidence, approvals. |
| **Có thể tái lập sau sáu tháng?** | Immutable snapshots/digests/policy/evidence ledger và retention. |

Không cần tất cả sự cố đều có hàng trăm trang bằng chứng. **Mức chi tiết theo rủi ro**, nhưng không cắt mất những dữ liệu tối thiểu để quyết định đúng.

## 24. Các sai lầm thường gặp khi lập hồ sơ và CAPA

| Sai lầm | Hậu quả | Thực hành thay thế |
| --- | --- | --- |
| Ghi “nguyên nhân: dữ liệu sai”. | Lặp lại symptom, không chỉ ra mechanism. | First bad hop, transform/counterfactual. |
| Coi deploy xảy ra trước là root cause. | Correlation bị nhầm causality. | Pin source/reference, compare v1/v2. |
| Dùng 5 Whys để đi đến lỗi cá nhân. | Bỏ lọt kiểm soát hệ thống. | Multi-branch causes, blameless evidence. |
| Chốt một root cause bắt buộc. | Bỏ escape-control/consumer paths khác. | Separate cause/control/impact chains. |
| Dùng `COUNT(*)` receipts làm business count. | Retry che missing keys. | Distinct logical/current keys, source manifest. |
| Chỉ kiểm raw và output COUNT bằng nhau. | Missing/extra keys bù nhau. | Anti-join hai hướng, multiplicity/per-key values. |
| Gọi record bị HOLD là accepted. | Usable coverage giả. | Decision vs accepted coverage riêng. |
| Đếm nhiều rule findings thành nhiều events. | Phóng đại invalid count. | Distinct business keys và rule instances riêng. |
| Checker timeout → `0 invalid`. | Gate xanh giả. | `CHECK_ERROR/UNKNOWN`, mandatory coverage. |
| Mandatory rule không chạy nên tự PASS. | Không biết quality hiện tại. | Expected rule registry, MISSING_RESULT. |
| SQL query in violation rows nhưng exit=0. | CI không chặn lỗi. | SQL assertion/RAISE EXCEPTION, ON_ERROR_STOP. |
| Test expected sinh từ cùng implementation. | Circular oracle. | Independent golden/authoritative sources. |
| Không lưu source/reference snapshot version. | Không tái lập, false regression. | Pinned context, immutable lineage/evidence. |
| Dùng edge lineage để chứng minh root cause. | Quy trách sai nguồn. | Per-hop measurement và competing hypotheses. |
| Dùng reachable consumer để gọi đã sai. | Báo impact quá mức. | Actual read/refresh evidence và field usage. |
| Không có read log → không ảnh hưởng. | Che exports/off-platform effects. | UNKNOWN_COVERAGE và consumer inventory. |
| Source correction PASS → đóng incident. | Export/model/report cũ vẫn sai. | Consumer recovery và restatement. |
| Sửa dữ liệu nhưng không sửa mechanism. | Lỗi tái diễn. | Corrective action + tests. |
| Sửa mechanism nhưng không thêm gate. | Lỗi lớp khác vẫn lọt. | Prevention/detection/mitigation layers. |
| CAPA chỉ ghi “monitor thêm”. | Không có acceptance criterion. | Failure injection làm gate FAIL. |
| Merge PR ⇒ action VERIFIED_EFFECTIVE. | Chưa biết control thật chạy. | Implementation vs effectiveness stages. |
| Test không chạy được nhưng báo `PASS`. | CAPA đóng giả. | CHECK_ERROR và expected test registry. |
| Observation window không có mẫu số. | 0 incidents không có ý nghĩa. | Eligible runs, coverage, severity/cohort. |
| Chỉ xem aggregate score. | Critical fail bị bù bởi metrics khác. | Hard gates độc lập. |
| Đổi policy threshold để hết alarm. | Che data issue. | Approved exception/version/impact review. |
| Ghi đè old incident sau backfill. | Mất timeline và historical SLA. | New evaluation/snapshot, immutable history. |
| Không phân biệt UTC và business timezone. | Sai thứ tự timeline và deadline. | Offset-aware timestamps + calendar. |
| Retry provider bằng token mới sau timeout. | Có thể double effect. | Stable operation ID, UNKNOWN_EFFECT, reconcile. |
| Gửi raw bank records trong postmortem public. | Rò PII/secrets. | Redacted summaries + secure evidence refs. |
| RCA chỉ có một người duyệt mọi thứ. | Thiếu independent review ở critical context. | Named verifier/approver và access controls. |
| Action không có owner hoặc deadline. | Không ai theo dõi. | CAPA registry + overdue alerts. |
| Đóng ticket để đạt chỉ tiêu MTTR. | Che unresolved risk. | Closure gates, consumer recovery, CAPA status riêng. |

## 25. Bộ ca kiểm thử ranh giới cho RCA và CAPA

Các ca bên dưới dùng để đánh giá tính chắc chắn của **hồ sơ sự cố, chuỗi chứng cứ, cơ chế khắc phục và kiểm soát tái diễn**. Mỗi ca cần các trường: `test_id, preconditions, fixture/snapshot/policy, action, expected measurement/decision, evidence, owner`. Không chạy chaos/mutation gây giao dịch tài chính hoặc lộ PII trên hệ thống thật.

### 25.1. Nhóm A: source, measurement, snapshot và timeline (T01–T15)

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T01** | 1.012 receipts, 12 exact retries, 1.000 current bank operation IDs. | Raw logical count 1.000, không 1.012 operations. |
| **T02** | Manifest 1.000, raw 1.000, normalized 980. | First gap raw→normalized; missing 20 confirmed sau keyset equality. |
| **T03** | Bank required nhưng không gửi receipts/manifest. | MISSING_MANIFEST/UNKNOWN, không `COMPLETE_ZERO`. |
| **T04** | Authoritative manifest COMPLETE expected0; actual0. | COMPLETE_ZERO với evidence; tỷ lệ 0/0 N/A. |
| **T05** | Expected keys={A,B,C}, observed={A,B,X} count=3. | Missing C và extra X, count-only test không đủ. |
| **T06** | Full scan dừng ngay sau phát hiện một missing key. | FAIL confirmed, tổng missing UNKNOWN/partial. |
| **T07** | Checker timeout, không có rows vi phạm trả về. | CHECK_ERROR/UNKNOWN, publish HOLD. |
| **T08** | Mandatory rule không xuất hiện trong execution log. | MISSING_RESULT, không được xem PASS. |
| **T09** | Event same key/revision nhưng canonical fingerprint khác. | KEY_PAYLOAD_CONFLICT, không chọn arbitrary winner. |
| **T10** | Revision cũ được replay sau revision mới. | Current chọn source authority/revision, không ingest-order. |
| **T11** | Reference snapshot thay đổi giữa hai phép đo. | CONTEXT_MISMATCH; không quy regression cho code v2 ngay. |
| **T12** | Business deadline 08:00, corrected data ready 09:30. | Usable-data lateness 90 phút, giữ SLA lịch sử. |
| **T13** | Manifest expected 1.000 nhưng raw snapshot chưa FINAL. | PENDING/UNKNOWN hoặc thiếu readiness; không confirmed missing count. |
| **T14** | SQL `SELECT violations` trả 20 rows, `psql` exit0. | Bổ sung assertion và required CI exit propagation. |
| **T15** | Incident facts nằm trên S2 nhưng báo cáo so S3. | Không trộn versions; giữ EVAL-S2 và EVAL-S3 riêng. |

### 25.2. Nhóm B: causal hypotheses và first bad hop (T16–T30)

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T16** | Raw1000, normalized980, merchant unmatched20. | H-JOIN supported; kiểm controlled reproduction mới confirm. |
| **T17** | Raw1000, normalized980, quarantine20 hợp lệ. | Decision coverage có thể 100%; phân biệt usable coverage. |
| **T18** | Thay `INNER JOIN` bằng `LEFT JOIN` nhưng không kiểm SCD fanout. | Mutation overlapping intervals phát hiện duplicate. |
| **T19** | Merchant M5 đến sau reference finality nhưng current snapshot dùng reference cũ. | Kiểm valid-time/source finality, không quy source sai tùy tiện. |
| **T20** | v1 và v2 so trên input snapshots khác nhau. | Invalid causal comparison; pin cùng input/reference. |
| **T21** | v1 vs v2 khác code nhưng cùng keyset/count, per-key amount khác. | Accuracy regression vẫn FAIL. |
| **T22** | Source raw thiếu key và transport logs có gap. | Điều tra producer/delivery/ingestor, chưa auto blame. |
| **T23** | Source manifest + raw keyset xác nhận đủ, giả thuyết producer missing. | H-SOURCE rejected, giữ evidence. |
| **T24** | Root cause được viết “do developer bất cẩn”. | RCA review yêu cầu mechanism và control evidence. |
| **T25** | Cùng một incident có data bug và gate bypass. | Hai causal streams/corrective actions độc lập. |
| **T26** | Causal graph có time correlation nhưng không counterfactual. | Giữ hypothesis OPEN/SUPPORTED, chưa CONFIRMED. |
| **T27** | `DISTINCT` bỏ duplicates trước khi kiểm same-revision conflict. | Mutation fingerprint conflict phát hiện data loss. |
| **T28** | Raw→normalized count vẫn1000 do 20 missing +20 extras. | Anti-join hai hướng phát hiện. |
| **T29** | JOIN thiếu tenant làm match cross-tenant merchant. | Referential/consistency and privacy checks FAIL. |
| **T30** | Reference two overlapping SCD records làm nhân output. | Cardinality check FAIL dù no missing keys. |

### 25.3. Nhóm C: CAPA, release controls và effectiveness (T31–T45)

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T31** | CAPA chỉ ghi “tăng cường giám sát” không test/owner. | Action spec incomplete, không nghiệm thu. |
| **T32** | Action trạng thái IMPLEMENTED nhưng chưa có tests. | Chưa VERIFIED_IMPLEMENTED/VERIFIED_EFFECTIVE. |
| **T33** | Implementation test PASS, effectiveness CHECK_ERROR. | Không đóng CAPA; giữ observation gap. |
| **T34** | Effectiveness test PASS nhưng khác build digest. | Reject stale/version-mismatched evidence. |
| **T35** | Tester cũng là approver khi policy đòi independent review. | Không xác minh độc lập; action NOT_READY. |
| **T36** | Không có mandatory CAPA actions. | Closure policy invalid/NOT_READY, không vacuous PASS. |
| **T37** | Hai actions có cùng action ID nhưng owners khác. | Duplicate configuration error; không last-writer-wins. |
| **T38** | CAPA A2 inject drop1 key nhưng release vẫn READY. | Mutation FAIL; không VERIFIED_EFFECTIVE. |
| **T39** | CAPA A4 checker timeout nhưng adapter trả PASS. | Critical gate bypass, action chưa đạt. |
| **T40** | Checker timeout dẫn đến raw invalid count=0. | Violation count UNKNOWN, mandatory coverage incomplete. |
| **T41** | Rule executed0 tests nhưng CI job exit0. | Fail-on-zero-tests policy, không merge. |
| **T42** | SQL violation được in ra nhưng không RAISE EXCEPTION. | Runner không đỏ; CAPA test FAIL. |
| **T43** | Signed attestation của snapshot S1 dùng publish S2. | Release BLOCK/HOLD wrong-snapshot evidence. |
| **T44** | Policy changed v3→v4, reuses v3 effectiveness PASS. | Revalidate action/test scope and version. |
| **T45** | Action hết hạn chưa done, owner đổi nhóm. | Overdue escalation, owner reassignment có audit. |

### 25.4. Nhóm D: consumer recovery, privacy và incident closure (T46–T60)

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T46** | S2 sai đã publish, finance_report read S2 verified. | EXPOSURE_CONFIRMED, đánh giá business effect riêng. |
| **T47** | Consumer graph có path nhưng read log chỉ S1. | Không khẳng định S2 exposure; xem timeliness. |
| **T48** | Export PDF S2 tồn tại sau khi S3 đúng. | Consumer recovery pending/restatement; không đóng sớm. |
| **T49** | Model train trên feature S2, feature table đã sửa S3. | Model artifact còn cần review/retrain. |
| **T50** | Rollback data pointer nhưng external capture đã thực hiện. | Provider/operation ledger reconciliation bắt buộc. |
| **T51** | Kafka outbox sent, crash trước ACK, replay cùng event. | Stable message/operation keys, no duplicate effect. |
| **T52** | Provider timeout, trạng thái charge chưa xác minh. | UNKNOWN_EFFECT, không tự tạo retry token mới. |
| **T53** | Privacy suppression có hiệu lực trước reprocess. | Governance gate chặn dữ liệu bị cấm. |
| **T54** | Postmortem gửi raw operation IDs/PII trong channel chung. | Privacy/security violation, redact/ACL. |
| **T55** | Incident ticket CLOSED nhưng consumer recovery chưa reviewed. | RcaClosurePolicy NOT_READY. |
| **T56** | Root cause chỉ SUPPORTED, chưa confirmed/tested. | RCA closure gate blocked hoặc approved unknown-risk policy. |
| **T57** | Source sửa đủ keys nhưng on-time deadline cũ đã trễ. | Historical timeliness FAIL giữ nguyên. |
| **T58** | Một confirmed duplicate payment trong một triệu events. | Critical hard gate, không dùng weighted score bù. |
| **T59** | No incidents hai ngày sau CAPA, nhưng 10/140 checker runs lỗi. | Effectiveness chưa đủ, coverage≈92,86%. |
| **T60** | All DQ rules PASS, nhưng quyền data use không được duyệt. | Privacy/governance BLOCK, không publish/đóng. |

### 25.5. Regression/chaos tests quan trọng

**Drill 1 — Silent drop**

~~~text
setup:
  source manifest contains B105
  normalized output is intentionally missing B105
expected:
  keyset discrepancy found
  source/decision coverage incomplete
  mandatory gate BLOCKED
  incident evidence contains exact test scope
~~~

**Drill 2 — Checker outage**

~~~text
setup:
  authoritative ledger checker returns timeout
expected:
  CHECK_ERROR/UNKNOWN
  mandatory rule counted as incomplete
  release HOLD
  no "0 invalid records" PASS
  checker owner alerted
~~~

**Drill 3 — Parallel release**

~~~text
setup:
  active data snapshot S1
  release A proposes verified S2
  release B proposes S3 based on stale predecessor S1
expected:
  only authorized compare-and-swap succeeds
  losing release rechecks candidate/predecessor
  no fake publication success
  preserve both attempts and audit
~~~

**Drill 4 — External side effect**

~~~text
setup:
  DB outbox commit succeeds
  provider API may have completed operation
  caller times out before recording acknowledgment
expected:
  stable business operation ID
  UNKNOWN_EFFECT until provider/ledger reconciliation
  retries do not create a distinct financial effect
  not resolved by data pointer rollback alone
~~~

**Drill 5 — Incident closure**

~~~text
setup:
  corrected S3 fully verified
  A2 implementation PASS
  A2 effectiveness CHECK_ERROR
  finance export S2 not yet addressed
expected:
  data restoration may be recorded COMPLETE
  CAPA effectiveness NOT_VERIFIED
  consumer recovery PENDING
  incident closure NOT_READY
~~~

Các drills ở đây dùng mocks/fixtures, không gây tác động thực. Mỗi drill phải có `injected_failure, expected gate, observed gate, evidence, result/owner`; nếu test runner không chạy, đó là **CHECK_ERROR**, không phải PASS.

## 26. Bài tập thực hành

### Bài tập A — Dựng timeline và xác định dữ kiện

Một incident có:

~~~text
source manifest COMPLETE / expected 1000 bank operation IDs
raw physical receipts           = 1012
raw distinct current IDs        = 1000
normalized current IDs          =  980
quarantine/hold current IDs     =    0

07:15 transform v2 deployed
07:35 normalized S2 computed
07:42 ledger validator CHECK_ERROR
07:57 S2 published
08:00 required usable-data deadline
08:05 finance report read S2
08:12 DQ keyset alert detected
09:30 corrected S3 verified and available
10:00 finance report S3 restated
~~~

**Yêu cầu:**

1. Tính raw và normalized business keyset coverage.
2. 1.012 physical receipts có nghĩa nguồn “101,2% complete” không?
3. Tính số keys không có decision giữa raw và normalized.
4. Nêu 5 timestamp cần ghi trong RCA và ý nghĩa từng mốc.
5. Phân biệt error của data với error của ledger checker.
6. Tại 07:45, release gate đúng nên có verdict nào?
7. Tại 08:05, có thể xác nhận sự kiện nào về consumer?
8. Tính độ trễ usable-data so deadline.
9. Có thể tự khẳng định report sai chính xác bao nhiêu tiền không?
10. Viết một incident header có ít nhất 12 trường và hai unknowns.

### Bài tập B — Phân biệt symptom, trigger và nguyên nhân

Một bản điều tra ban đầu:

~~~text
Finding:
  normalized bank missing B105 and B106

Hypothesis H1:
  source did not send B105/B106

Hypothesis H2:
  INNER JOIN dropped them because reference M5/M6 missing

Hypothesis H3:
  query dedup accidentally removed them

Hypothesis H4:
  release gate treated CHECK_ERROR as PASS
~~~

**Yêu cầu:**

1. Viết factual symptom, trigger candidate, direct cause candidate và escape-control candidate.
2. Với fixture raw đã có B105/B106, H1 bị bác bỏ trong scope nào?
3. Thiết kế test bác bỏ hoặc ủng hộ H2/H3.
4. Vì sao H4 không là nguyên nhân trực tiếp khiến normalized thiếu keys nhưng vẫn quan trọng?
5. Vẽ logic fault tree: khi nào wrong snapshot tới consumer?
6. Nêu ít nhất hai nhánh 5 Whys tách biệt.
7. Điều kiện gì đủ để chuyển `H2=SUPPORTED` thành `CONFIRMED`?
8. Viết hai việc **không được làm** khi RCA chưa hoàn thành.

### Bài tập C — Thực hành SQL trên fixture

Fixture ở mục 9 có 6 expected logical operations, 7 physical receipts, 4 merchant reference matches, normalized bad 4 operations.

**Yêu cầu:**

1. Tính physical, distinct versions, distinct current IDs, normalized IDs.
2. Viết truy vấn `EXCEPT` tìm missing keys theo hai hops expected→raw và raw→normalized.
3. Giải thích vì sao `SELECT COUNT(*)` của expected và actual chưa đủ.
4. Nếu merchant M1 có thêm một SCD interval trùng, có thể xuất hiện lỗi gì?
5. Làm thế nào phát hiện same-key/revision payload conflict trước `DISTINCT ON`?
6. Với 4 ACCEPT và 2 HOLD, tính decision coverage và usable accepted coverage.
7. Vì sao HOLD hợp lệ không tự đủ điều kiện publish settlement?
8. Viết SQL assertion có `RAISE EXCEPTION` để làm CI đỏ khi keyset thiếu.
9. Tính tổng amount của 6 expected và 4 accepted trong fixture.
10. Nêu cách áp dụng independent oracle và protection khi expected/source snapshot đổi.

### Bài tập D — Thiết kế CAPA làm thay đổi hành vi hệ thống

Nhóm sửa `INNER JOIN` và thêm một cảnh báo Slack. Test CI chỉ có happy-path data, validator timeout được log nhưng adapter vẫn trả `success=true`. Owner đề xuất đóng incident ngay sau deploy.

**Yêu cầu:**

1. Vì sao giải pháp trên chưa chứng minh ngăn tái diễn?
2. Liệt kê ít nhất 5 CAPA actions theo corrective, preventive, detective, mitigating.
3. Viết một action spec đầy đủ cho `RAW_TO_NORMALIZED_KEYSET`.
4. Chọn một negative mutation test cho mỗi A1–A4.
5. Phân biệt verification of implementation với effectiveness của A2.
6. Nếu 10/140 checker runs lỗi, tính mandatory evaluation coverage.
7. Làm sao biết CAPA đã hoạt động trong production nếu không có incident mới?
8. Ai phải phê duyệt exceptions/residual risk?
9. Những CAPA nào là hard gate khi nghiệp vụ là financial settlement?
10. Viết ba điều kiện khiến RCA phải được mở lại.

### Bài tập E — Java closure policy và evidence ledger

Một incident có:

~~~text
source corrected + S3 DQ verified             = true
cause evidence reviewed                       = true
consumer recovery reviewed                    = false
privacy review                                = true
mandatory DQ evaluations complete             = true
residual risk approved                        = false

A1 corrective: IMPLEMENTED only
A2 detective: VERIFIED_EFFECTIVE
  implementation test PASS build-v3 policy-v3
  effectiveness test CHECK_ERROR build-v3 policy-v3
A3 CI preventive: test PASS on build-v2 policy-v2
  current approved version build-v3 policy-v3
~~~

**Yêu cầu:**

1. Incident có được đóng không? Nêu các lý do độc lập.
2. Phân biệt A1/A2/A3 thiếu loại bằng chứng nào.
3. `CHECK_ERROR` thuộc data invalid hay test/effectiveness gap?
4. Nếu retry effectiveness test PASS v3, incident đã đủ đóng chưa?
5. Vì sao PASS của build-v2 không xác nhận build-v3?
6. Nêu thêm required registry nào để tránh một PASS bất kỳ đại diện toàn suite.
7. Viết một bộ ba state fields tránh dùng `status=DONE` chung.
8. Nêu test cần làm cho trường hợp duplicate evidence IDs.

### Bài tập F — Consumer impact, streaming và external side effects

Một dòng chảy sự kiện:

~~~text
bank source parent manifest PENDING at 09:12
event window [09:00,09:10), allowed lateness 5 minutes
model feature deadline 09:18
source corrects events at 09:20
finance PDF already exported from wrong S2
payment provider timeout after possible capture
Kafka outbox retries after missing ACK
privacy erasure request becomes active
~~~

**Yêu cầu:**

1. Tại 09:12 có xác nhận orphan FAIL được chưa?
2. Tại 09:20 current completeness có thể thay đổi thế nào?
3. Deadline model 09:18 đã bị ảnh hưởng loại gì?
4. Data snapshot rollback có tự thu hồi PDF không?
5. Vì sao Kafka offset commit không đảm bảo exactly-once external payment?
6. Provider timeout cần trạng thái gì và trước retry phải làm gì?
7. Erasure/suppression thay đổi replay semantics ra sao?
8. Liệt kê các actor phải tham gia consumer recovery.
9. Phân biệt confirmed exposure và confirmed business effect.
10. Có thể giữ bao nhiêu raw evidence trong postmortem? Trả lời theo nguyên tắc, không bịa retention policy.

### Bài tập G — Viết hồ sơ hoàn chỉnh cho một sự cố mới

Một data product `orders_revenue_daily` nhận đơn hàng từ hai nguồn (app/web), nhưng sau release mới doanh thu dashboard giảm 8%. Hệ thống có 20.000 physical receipts, một số source revisions, `JOIN` với customer SCD, và một batch check `CHECK_ERROR`. Chưa có authoritative source manifest hoặc danh sách consumer export.

**Yêu cầu:**

1. Có thể ghi ngay “8% revenue lost due to JOIN” là confirmed cause không?
2. Tạo ít nhất 4 competing hypotheses và test bác bỏ chúng.
3. Định nghĩa grain, business period và amount/currency units trước khi đo.
4. Thiết kế expected source registry để không bỏ qua nguồn app/web im lặng.
5. Xác định các phép kiểm đủ sáu chiều DQ phù hợp.
6. Mô tả containment và release decision khi checker CHECK_ERROR.
7. Tạo consumer impact matrix với trạng thái UNKNOWN khi chưa có export inventory.
8. Viết ít nhất 5 CAPA actions có owner/acceptance tests.
9. Đề xuất 8 metrics quan sát hiệu lực và ngưỡng rủi ro/hard gates.
10. Soạn một executive summary chỉ phân biệt facts/hypotheses/unknowns, không đổ lỗi.

## 27. Gợi ý đáp án và giải thích

### Đáp án A — Fact sheet, timestamps và trạng thái kiểm chứng

1. `RawKeyCoverage=1000/1000=100%`. `NormalizedKeyCoverage=980/1000=98%`, trên cùng keyset scope và manifest có thẩm quyền.
2. Không. 1.012 là **physical receipts** gồm 12 exact retries. `1012/1000=101,2%` là phép chia khác grain; không phải business completeness.
3. `1000−980=20` distinct current IDs thiếu normalized và không có decision nếu đã xác minh exact raw→normalized keyset. Nếu có extra IDs ngoài expected thì phải dùng anti-join hai hướng, không chỉ hiệu số counts.
4. Ví dụ: 07:15 **deploy** (trigger candidate), 07:35 **materialization** (S2 được tính), 07:42 **checker error** (control gap), 07:57 **publish** (release happened), 08:05 **consumer read** (exposure), 08:12 **detected** (alert), 09:30 **corrected ready** (usable-data restoration), 10:00 **restatement** (consumer recovery). Mỗi mốc có evidence/timezone; chọn ≥5 tùy yêu cầu.
5. Data defect là raw→normalized thiếu 20 keys (confirmed nếu manifest/keys verified). Ledger validator `CHECK_ERROR/UNKNOWN` là **technical measurement failure**, không chứng minh amount sai; có thể đồng tồn tại.
6. **HOLD/BLOCK**; mandatory checker chưa có `COMPLETE/PASS` nên không được publish S2. Nếu keyset rule đã đo FAIL, đó là lý do chặn bổ sung.
7. Có bằng chứng finance_report **đọc S2**, thuộc `EXPOSURE_CONFIRMED`. Chưa tự xác nhận chính xác số tiền/mức tác động ngoài hệ thống.
8. `09:30−08:00=90 phút` usable-data lateness.
9. Không. Cần authoritative amount/currency per-operation, mapping ledger/report, FX/rounding policy và evidence không có other adjustments.
10. Header gồm incident_id, asset_id, tenant/source, business_date, intended_usage, severity, detected_at, business_deadline, source_manifest, input/reference/output snapshot, build/policy, expected/observed, measurement/outcome, owners, active snapshot, evidence_refs, consumer impact, containment. Unknowns ví dụ **monetary delta** và **external PDF exports**.

### Đáp án B — Competing hypotheses

1. Symptom: normalized thiếu B105/B106. Trigger candidate: code v2 deployment. Direct cause candidate: join lọc unmatched merchant reference. Escape control: checker error bị gate coi PASS.
2. Trong **fixture pinned raw/source snapshot** có B105/B106 và verified manifest, giả thuyết “producer không gửi hai operations này” bị bác bỏ **cho fixture/snapshot đó**. Không suy sang production 1.000/980 nếu chưa có source evidence thật.
3. Với H2, so exact missing keys với unmatched parent keys, chạy v1/v2 trên **cùng input/reference** và variant sửa no-silent-drop. Với H3, kiểm current selection/source revisions và raw→current keyset; nếu 6 current IDs vẫn ở `rca_current_raw`, dedup không giải thích mất hai IDs ở normalized.
4. H4 là **lỗ hổng kiểm soát thoát lỗi**, không tạo ra missing rows. Nó quyết định wrong candidate có thể được publish, nên phải có **corrective action riêng**.
5. Trong ca: \(T=D \land P \land R\), data defect tồn tại, snapshot được publish, consumer đã dùng; nếu gate chặn, wrong-value exposure không xảy ra qua publication dù SLA có thể trễ.
6. Hai nhánh: **data-loss** (join → missing reference → fixture/contract gap) và **escape** (checker outage → adapter no rows PASS → typed state/expected-rule gap).
7. Controlled reproduction đúng input/reference, same-key mapping và version, evidence query as-of, review độc lập, loại trừ alternate mechanism, có `first_bad_hop` xác nhận.
8. Không deploy/hủy source evidence để “tránh phiền”; không kết luận “source team gây lỗi” khi mới thấy edge lineage/timestamp. Tùy severity, **contain** trước dù cause chưa biết.

### Đáp án C — SQL và decision coverage

1. `7 physical`, `6 distinct source versions`, `6 logical current IDs`, `4 normalized bad`.
2. Dùng:

   ~~~sql
   WITH expected AS (
       SELECT tenant_id,source_system,bank_operation_id
       FROM rca_expected_bank_keys
   ), raw_keys AS (
       SELECT tenant_id,source_system,bank_operation_id
       FROM rca_current_raw
   ), norm_keys AS (
       SELECT DISTINCT
           tenant_id,source_system,bank_operation_id
       FROM rca_normalized_bad
   )
   SELECT 'EXPECTED_TO_RAW' AS hop, *
   FROM (
       SELECT * FROM expected EXCEPT SELECT * FROM raw_keys
   ) AS missing_raw
   UNION ALL
   SELECT 'RAW_TO_NORMALIZED' AS hop, *
   FROM (
       SELECT * FROM raw_keys EXCEPT SELECT * FROM norm_keys
   ) AS missing_norm;
   ~~~

   Fixture cho **2 missing normalized: B105, B106**. Để kiểm *extra output* thêm anti-join đảo chiều và multiplicity.
3. Hai tập khác nhau có cùng số elements; duplicates/extra keys bù missing; aggregate amounts cũng có thể bù sai nhau. Cần exact keyset và per-key values.
4. Duplicate output **fanout** tại `JOIN`, nhất là M1 trùng effective date; kiểm `COUNT(matched_parent)=1` trên mỗi business key và SCD validity.
5. `GROUP BY tenant,source,bank_operation_id,source_revision HAVING COUNT(DISTINCT canonical_fingerprint)>1`; kiểm canonicalization/fingerprint version.
6. `decision_coverage=6/6=100%`, `accepted_usable_coverage=4/6≈66,67%`; hai HOLD không đồng nghĩa accepted.
7. Financial settlement policy có thể yêu cầu tất cả operations reference-resolved; HOLD còn pending, nên publish phải HOLD dù không mất silently.
8. Ví dụ:

   ~~~sql
   DO $$
   BEGIN
     IF EXISTS (
       SELECT 1
       FROM rca_expected_bank_keys AS e
       LEFT JOIN rca_decision_fixed AS d
         ON d.tenant_id = e.tenant_id
        AND d.source_system = e.source_system
        AND d.bank_operation_id = e.bank_operation_id
       WHERE d.bank_operation_id IS NULL
     ) THEN
       RAISE EXCEPTION
         'DQ missing current bank decisions';
     END IF;
   END
   $$;
   ~~~

   Để làm hard gate hoàn chỉnh, kiểm **extra/duplicates, accepted vs HOLD, checker states, source/policy snapshots** cùng `psql -v ON_ERROR_STOP=1`. Với fixture `rca_decision_fixed` có 6 decisions nên assertion này PASS; áp với `rca_normalized_bad` thay thế nó sẽ FAIL.
9. Expected all six = `10.000+5.000+2.000+4.000+7.000+8.000=36.000` minor VND; normalized bad four = `21.000`; difference `15.000` minor VND. Không tự gọi đó là finance loss thực nếu có legitimate adjustments.
10. Expected IDs từ source manifest **được phê duyệt độc lập**, không sinh từ actual; pin source/reference/output snapshot IDs, signed manifests và policy version; thay input/reference cần evaluation mới.

### Đáp án D — CAPA có thể kiểm

1. Sửa join chưa chắc giải quyết reference completeness, fanout và escape control; Slack chỉ báo có thể đến sau publish; happy-path tests không bắt missing parent; adapter vẫn fail-open.
2. Ví dụ A1 corrective route HOLD/parent logic; A2 detective source-to-decision keyset gate; A3 preventive CI missing parent/SCD/multi-tenant fixtures; A4 corrective typed checker state fail-closed; A5 mitigating atomic publish/restatement. Thêm owner source manifest nếu cần.
3. Action A2: `action_id, failure_mode, scope, owner, approver, due_at, rule/policy_version, expected_manifest, input/output snapshot, mandatory=true, exactly-one decision test, timeout/missing-result block, mutation drop/extra key, implementation evidence, independent effectiveness reviewer, observation window, residual risk`.
4. A1: remove merchant M5; expected B105 HOLD not vanish. A2: delete B105 decision; gate BLOCK. A3: add duplicate SCD validity with same key; CI FAIL. A4: ledger checker timeout/missing expected result; gate HOLD, never PASS.
5. Implementation: rule appears/enforced on correct artifact and injected defect detected in CI. Effectiveness: rule consistently runs and holds production candidate for real/injected faults across approved period/scopes; measurement coverage known.
6. `130/140≈92,86%` mandatory checks complete nếu 10 CHECK_ERROR. Zero confirmed DQ failures does not establish 100% effectiveness.
7. Mutation/chaos tests, expected rule coverage, release attempts and actual blocking, sufficient production runs, relevant cohorts, no bypass and consumer recovery evidence.
8. Business/release owner với quality reviewer, và security/privacy approver nếu policy yêu cầu. Không cho developer tự waiver critical hard gate.
9. Missing required bank keyset, per-key financial accuracy, confirmed duplicate effect và CHECK_ERROR/MISSING mandatory state; hard gates theo financial policy, không weighted score.
10. Reopen khi mutation không bị bắt, checker bypass tái diễn, thiếu coverage/snapshot mismatch, wrong consumer export tái xuất hoặc schema/reference changes phá cơ chế đã sửa.

### Đáp án E — Điều kiện đóng RCA/CAPA

1. **Không.** Ít nhất: consumer recovery chưa reviewed, residual risk chưa approved, A1 mới IMPLEMENTED, A2 không có effectiveness PASS, A3 evidence khác build/policy. Các blocker độc lập phải được giữ trong closure report.
2. A1 thiếu implementation/effectiveness verification và action chưa VERIFIED_EFFECTIVE. A2 thiếu **effectiveness PASS** vì kết quả CHECK_ERROR. A3 có PASS nhưng không đúng approved `build-v3/policy-v3`, cần rerun trên version thật và independent review.
3. `CHECK_ERROR` là **lỗi đo/test infrastructure hoặc validator**, không phải confirmed data invalid; cũng không được tính effectiveness PASS.
4. Chưa. Cần A1/A3 và consumer recovery, residual risk approval, required expected test instances/observation window đều đạt.
5. Code, policy, source/reference và semantics có thể đổi; test PASS trên v2 không xác minh candidate v3. CAPA attestation phải bind approved build/policy/scope.
6. Expected verification registry per `action_id/required_test_id/tenant/source/policy/build/evaluation window`, independent verifier, N/A condition và minimum trials; không chỉ `COUNT(PASS)>0`.
7. Ví dụ `data_recovery_state`, `capa_effectiveness_state`, `consumer_recovery_state`; thêm `cause_review_state, residual_risk_approval_state` nếu critical.
8. Hai evidence items cùng `verification_id` hoặc same evidence ref với conflicting outcomes phải được từ chối/cảnh báo, không chọn last result. Java validator ví dụ throw configuration exception.

### Đáp án F — Hậu quả downstream và external boundaries

1. Tại 09:12 chưa hết grace sau 09:10 (finality giả định 09:15); thiếu parent có thể `PENDING`. Nếu source contract cho kết luận sớm, cần authoritative finality evidence riêng.
2. `Current completeness` có thể tăng sau correction khi source/reference đầy đủ; tạo snapshot/evaluation mới và so keyset. Lateness lịch sử không được sửa.
3. Risk_model có thể chịu **timeliness/availability impact** vì feature ready sau 09:18, dù không nhận wrong feature snapshot. Cần verified consumer refresh evidence.
4. Không. PDF/export là artifact độc lập phải truy inventory và có corrected restatement/notification.
5. Kafka offset/output transactions không atomic với provider payment; redelivery sau DB/ACK crash có thể gây lặp nếu không có stable business ID/idempotency ledger.
6. `UNKNOWN_EFFECT` khi chưa biết provider đã charge; tra status/provider ledger bằng stable token rồi quyết định retry/compensation có quyền. Không tạo operation ID mới tùy tiện.
7. Current consent/erasure có thể chặn output dù raw history vẫn giữ theo lawful retention; replay bitwise equivalence cần điều kiện permission-as-of. Privacy gate độc lập.
8. Source/ingestion, DQ/release owner, consumer/model/report owner, payment operations/provider owner, security/privacy và incident commander tùy impact.
9. **EXPOSURE_CONFIRMED**: consumer thực sự đọc affected snapshot. **BUSINESS_EFFECT_CONFIRMED**: wrong decision/report/payment effect có independent evidence; một sự kiện không tự kéo theo sự kiện kia.
10. Theo **least privilege, data minimization, valid retention/erasure policy**; lưu aggregate/redacted results, opaque evidence refs, restricted storage và access audit. Không bịa con số ngày giữ dữ liệu.

### Đáp án G — RCA cho doanh thu giảm 8%

1. **Không.** “Revenue −8%” có thể do seasonality, source data delay, missing sources, product behavior, code join issue, currency conversion, report/query logic hoặc monitoring itself. Chưa có manifest/consumer inventory nên không thể chốt cause hoặc impact.
2. H1: app source thiếu operations → đối soát manifest/heartbeat; H2: web source không gửi → expected source grid; H3: SCD join fanout/drop → pin reference snapshot và check cardinality/keyset; H4: refund/currency/unit calculation đổi → per-key authoritative ledger; H5: dashboard dùng snapshot cũ → verified read/refresh. Mỗi hypothesis cần test bác bỏ.
3. Grain ví dụ `(tenant,source,order_id,current_revision)`, business period daily theo timezone/holiday calendar, amountMinor per currency và expected eligible states, returns/refunds/discount/VAT theo contract; không cộng tiền nhiều currency thiếu FX snapshot.
4. Registry liệt kê app/web là required scopes theo tenant/date, manifest state/expected counts/keysets và deadline; `LEFT JOIN` observed sources để source im lặng vẫn hiện. Missing manifest ≠ complete zero.
5. Đầy đủ: manifest→raw→curated keyset; hợp lệ: required fields/type/status; chính xác: amount vs ledger per order/currency; nhất quán: SCD/parent/tenant/time join; duy nhất: logical current orders, duplicate effects; kịp thời: source/window/report ready at deadline.
6. `CHECK_ERROR/UNKNOWN` bắt buộc **HOLD/BLOCK** publication theo critical policy; giữ last-known-good nếu vẫn được dùng, ghi freshness risk và alert checker owner.
7. Candidate dashboards/exports/models qua lineage; phân biệt POTENTIAL_DEPENDENCY, VERIFIED_READ/EXPOSED và UNKNOWN_EXPORT_INVENTORY. Không tuyên bố “mọi dashboard sai” hoặc “không ai ảnh hưởng”.
8. A1 source manifest completeness (source owner), A2 keyset per-hop rule (DQ), A3 SCD join cardinality fixture (engineering), A4 typed checker gate (release), A5 consumer read/export audit (analytics owner), A6 correction/restatement (data product), A7 privacy gate (governance). Mỗi action có acceptance/mutation/independent evidence.
9. Metrics: source coverage, keyset completeness, per-key accuracy, currency totals, SCD fanout/orphans, mandatory checker coverage, gate bypass count, known consumer exposure, last-good age, on-time rate, CAPA verification coverage. Hard gates ví dụ confirmed financial amount integrity failure hoặc privacy disclosure.
10. Mẫu:

   > Quan sát được dashboard doanh thu giảm khoảng 8% sau một đợt release, nhưng nguồn dữ liệu kỳ hiện tại và checker bắt buộc chưa được xác minh đầy đủ. Các giả thuyết đang kiểm gồm source delivery, SCD join, amount/currency semantics và report refresh. Chưa có bằng chứng độc lập xác nhận root cause hay monetary impact; candidate mới đang HOLD theo policy và các consumer quan trọng được thông báo về rủi ro độ mới. Nhóm sẽ pin snapshots, đối soát expected sources và mỗi hop, xác minh read logs, sau đó đề xuất CAPA dựa trên cơ chế đã chứng minh.

Không ghi “đã mất 8% doanh thu thật” chỉ từ dashboard delta; đó có thể là **chênh lệch chỉ số báo cáo**, không phải tiền thất thoát.

## 28. Checklist lập hồ sơ RCA trước khi review

### 28.1. Nhận diện và scope

- [ ] Incident ID duy nhất, severity, intended usage, asset, tenant/source/business period rõ.
- [ ] Có owner, on-call/escalation và người quyết định release/consumer recovery.
- [ ] Tách physical receipt, logical event/revision, current business key, operation và rule finding.
- [ ] Có source/input/reference/output snapshots, code build, policy/rule versions.
- [ ] Có time zone, business calendar, deadline, evaluated-as-of.
- [ ] Có expected source registry/manifest độc lập, cả nguồn không gửi record.
- [ ] Không dùng `status=SUCCESS` của job làm chứng cứ data quality.

### 28.2. Evidence và nguyên nhân

- [ ] Mỗi fact có evidence ID, source, query/test definition, as-of, người xác minh.
- [ ] Phân biệt confirmed fact, hypothesis, rejected hypothesis, unknown và decision.
- [ ] Timeline ghi occurred_at và observed_at, không sửa timestamp để làm đẹp.
- [ ] Có per-hop reconciliation; tìm first bad hop, không suy từ lineage path đơn thuần.
- [ ] Kiểm missing/extra keysets hai hướng, multiplicity và per-key values.
- [ ] Check eligible, HOLD/quarantine/reject partition có đúng một decision mỗi key.
- [ ] Dùng 5 Whys đa nhánh/Ishikawa/fault tree như phương tiện điều tra, không là bằng chứng tự thân.
- [ ] Causal hypotheses có counterfactual/disconfirming tests và preconditions.
- [ ] Có ít nhất một independent review cho critical cause.
- [ ] Không buộc một root cause duy nhất khi có data defect và escape control song song.

### 28.3. Impact và containment

- [ ] Tách source/business key/data metric impact khỏi consumer/business effect.
- [ ] Consumer lineage/field dependencies được kiểm theo version và scope.
- [ ] Có verified read/export/refresh evidence hoặc ghi UNKNOWN_COVERAGE.
- [ ] Nếu candidate bị chặn, theo dõi consumer timeliness dù chưa wrong-value exposure.
- [ ] Có containment decision, người duyệt, active/last-known-good snapshot và release state.
- [ ] Kiểm privacy/security permissions, không đưa PII vào incident public channel.
- [ ] Không tự kết luận tiền/billing effects chỉ từ count hoặc Kafka receipts.
- [ ] Có kế hoạch data snapshot recovery và consumer restatement/exports/models.
- [ ] Historical SLA và sự thật về published bad S2 được giữ.

### 28.4. CAPA và kiểm hiệu lực

- [ ] Mỗi action liên hệ cụ thể đến cause/failure mode/control gap.
- [ ] Owner, approver, due date, priority, dependency và scope không rỗng.
- [ ] Có corrective, detective/preventive, mitigating actions phù hợp risk.
- [ ] Acceptance criteria xác định behavior, không chỉ “đã triển khai”.
- [ ] Có expected negative tests/mutation/chaos cases.
- [ ] Verification of implementation khác verification of effectiveness.
- [ ] Evidence cùng build/policy/source/tenant/version được phê duyệt.
- [ ] CHECK_ERROR/PENDING/MISSING_RESULT không tính PASS.
- [ ] Mandatory expected test registry và observation window đủ population.
- [ ] Có independent verifier và residual-risk owner.
- [ ] Action overdue/cancelled/waived có audit, expiry và escalation.
- [ ] Không đóng CAPA vì 0 incidents nhưng measurement coverage thiếu.

### 28.5. Điều kiện review trước khi đóng

- [ ] Cause/control mechanisms đã xác minh hoặc limits/unknown được phê duyệt minh bạch.
- [ ] Data đã được revalidate trên corrected snapshot với mọi mandatory rules.
- [ ] Source manifest/expected keysets đủ và complete.
- [ ] Corrected version được publish an toàn; rollback/forward-fix có evidence.
- [ ] Exposed consumer artifacts đã restated/recovered hoặc có kế hoạch được phê duyệt.
- [ ] Privacy/governance clearance đầy đủ.
- [ ] CAPA action states và required verification evidence hoàn tất.
- [ ] Time-based/SLA breaches không bị sửa giả.
- [ ] Residual risks/waivers/next_review_at có approver.
- [ ] Incident summary có thể truy lại thông qua versioned evidence manifest.

## 29. SQL hỗ trợ review: đừng để những kết quả thiếu biến mất

### 29.1. Expected mandatory rules phải là một nguồn độc lập

Một bằng chứng chất lượng cho incident cần biết **những rule nào phải chạy**, không chỉ đếm các rows returned PASS:

~~~sql
WITH expected_rules(
    asset_id,rule_id,policy_version,mandatory
) AS (
    VALUES
      ('settlement_daily','SOURCE_MANIFEST',
       'DQ-POLICY-v3',TRUE),
      ('settlement_daily','RAW_TO_NORMALIZED_KEYSET',
       'DQ-POLICY-v3',TRUE),
      ('settlement_daily','PER_KEY_AMOUNT',
       'DQ-POLICY-v3',TRUE),
      ('settlement_daily','DUPLICATE_BUSINESS_EFFECT',
       'DQ-POLICY-v3',TRUE),
      ('settlement_daily','OPTIONAL_TAGS',
       'DQ-POLICY-v3',FALSE)
),
actual_rule_results(
    asset_id,rule_id,policy_version,
    measurement_state,outcome
) AS (
    VALUES
      ('settlement_daily','SOURCE_MANIFEST',
       'DQ-POLICY-v3','COMPLETE','PASS'),
      ('settlement_daily','RAW_TO_NORMALIZED_KEYSET',
       'DQ-POLICY-v3','COMPLETE','FAIL'),
      ('settlement_daily','PER_KEY_AMOUNT',
       'DQ-POLICY-v3','CHECK_ERROR','UNKNOWN'),
      ('settlement_daily','OPTIONAL_TAGS',
       'DQ-POLICY-v3','COMPLETE','PASS')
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
        THEN 'INCOMPLETE_MEASUREMENT'
      WHEN r.outcome = 'PASS'
        THEN 'VERIFIED_PASS'
      ELSE 'DATA_NON_PASS'
    END AS mandatory_gate_state
FROM expected_rules AS e
LEFT JOIN actual_rule_results AS r
  ON r.asset_id = e.asset_id
 AND r.rule_id = e.rule_id
 AND r.policy_version = e.policy_version
WHERE e.mandatory
ORDER BY e.rule_id;
~~~

Kỳ vọng:

~~~text
SOURCE_MANIFEST              COMPLETE PASS
RAW_TO_NORMALIZED_KEYSET      COMPLETE FAIL
PER_KEY_AMOUNT                CHECK_ERROR UNKNOWN
DUPLICATE_BUSINESS_EFFECT     MISSING_RESULT UNKNOWN
~~~

Trong bốn mandatory rules, **hai được đo COMPLETE**, trong đó một PASS và một FAIL; **hai chưa được xác minh đầy đủ**. Kết quả `OPTIONAL_TAGS=PASS` không tăng mandatory coverage. **Không** gọi 1 FAIL + 1 CHECK_ERROR + 1 MISSING_RESULT là “3 giao dịch lỗi”; đó là ba rule-level findings khác nhau.

### 29.2. Một status CLOSE yêu cầu review điều kiện nghiệp vụ

Chạy trên các bảng tạm ở mục 11–13 để tìm incident cần review:

~~~sql
WITH capa_status AS (
    SELECT
        incident_id,
        COUNT(*) FILTER (
          WHERE status <> 'CANCELLED'
        ) AS active_actions,
        COUNT(*) FILTER (
          WHERE status <> 'CANCELLED'
            AND status <> 'VERIFIED_EFFECTIVE'
        ) AS actions_not_effective
    FROM rca_actions
    GROUP BY incident_id
),
cause_status AS (
    SELECT
        incident_id,
        COUNT(*) FILTER (
          WHERE status = 'CONFIRMED'
        ) AS confirmed_causes,
        COUNT(*) FILTER (
          WHERE status IN ('OPEN','SUPPORTED')
        ) AS unresolved_hypotheses
    FROM rca_hypotheses
    GROUP BY incident_id
)
SELECT
    i.incident_id,i.status,
    COALESCE(c.active_actions,0)
        AS active_actions,
    COALESCE(c.actions_not_effective,0)
        AS actions_not_effective,
    COALESCE(h.confirmed_causes,0)
        AS confirmed_causes,
    COALESCE(h.unresolved_hypotheses,0)
        AS unresolved_hypotheses
FROM rca_incidents AS i
LEFT JOIN capa_status AS c
  ON c.incident_id = i.incident_id
LEFT JOIN cause_status AS h
  ON h.incident_id = i.incident_id
WHERE i.status = 'CLOSED'
   OR COALESCE(c.actions_not_effective,0) > 0
   OR COALESCE(h.confirmed_causes,0) = 0;
~~~

**Đây chỉ là dashboard query**, chưa là closure authorization: một action `CANCELLED` có thể cần replacement/approved risk; một confirmed cause chưa đồng nghĩa đủ mọi control causes; các trạng thái consumer recovery, privacy, mandatory DQ, waiver expiry và test evidence không nằm trong query này. **Dùng Java policy/domain service và trusted governance controls** trước khi chuyển `CLOSED`.

### 29.3. Cần thêm kiểm “sai ngữ cảnh” cho evidence

Một query không so `tested_build`/`tested_policy` có thể chọn PASS của version khác. Trước khi công nhận:

~~~text
action.approved_build_digest
       == verification.tested_build_digest

action.approved_policy_version
       == verification.tested_policy_version

verification.evidence_signed_and_accessible == true
verification.independent_review == true
verification.required_test_set_complete == true
verification.observation_population_sufficient == true
~~~

Với practice, dùng Java `RcaClosurePolicy` ở mục 16 cho ranh giới minh họa. Đối với production, mỗi condition cần chính sách xác thực đúng và một audit trail bất biến; không tin booleans do ticket submitter tự đặt.

## 30. Mini-project: báo cáo RCA + CAPA có thể kiểm toán

### 30.1. Đề bài tổng hợp

Từ PostgreSQL fixtures ở mục 9–13 và Java 17+ ở mục 16, tạo một bộ bằng chứng **trong môi trường lab cô lập** cho sự cố silent bank-operation loss:

1. **Bắt đầu từ expected registry:** 6 bank operation IDs trong manifest M09. Không tạo oracle từ output actual.
2. **Tái hiện defect:** raw 7 receipts/6 logical IDs; normalized bad có 4 current IDs.
3. **Định vị first bad hop:** query missing keys giữa manifest/raw/normalized; chứng minh B105/B106 unmatched merchant M5/M6.
4. **Tách nguyên nhân dữ liệu và bypass control:** giữ hai hypotheses/cause pathways riêng, kiểm checker `CHECK_ERROR` không được PASS.
5. **Thiết kế correction:** mỗi current ID có ACCEPT/HOLD/QUARANTINE/REJECT decision theo contract, không silent drop.
6. **Đo usability:** báo decision coverage, accepted coverage và keyset/value correctness; không chỉ một tỷ lệ chung.
7. **Thiết kế 5 CAPA:** join route, keyset gate, CI negative suite, checker adapter, downstream recovery.
8. **Tạo evidence ledger:** source/reference/output snapshots, code/policy versions, test query IDs, approval refs.
9. **Viết test mutation:** xóa một normalized key, tạo merchant dimension overlap, checker timeout và mandatory result missing.
10. **Viết consumer matrix:** finance read S2 confirmed; model/export UNKNOWN nếu chưa có verified read logs.
11. **Lập timeline:** occurred/observed/published/detected/corrected/restated times, giữ SLA deadline.
12. **Thử Java closure policy:** action mới IMPLEMENTED nhưng effectiveness CHECK_ERROR phải NOT_READY.
13. **Mô phỏng revalidation:** S3 corrected có version mới, all mandatory DQ PASS (được giả lập bằng test scope có evidence), consumer recovery reviewed.
14. **Xuất báo cáo:** fact sheet, hypothesis table, incident timeline, evidence refs, CAPA register, verification window, residual risks.

### 30.2. Tiêu chí đạt

~~~text
SOURCE_EXPECTED_KEYS                 = 6
RAW_LOGICAL_KEYS                    = 6
RAW_PHYSICAL_RECEIPTS               = 7
NORMALIZED_BAD_KEYS                 = 4
MISSING_NORMALIZED_KEYS             = B105,B106

CORRECTED_DECISION_COVERAGE         = 6/6
CORRECTED_ACCEPTED_COVERAGE         = 4/6 until
                                     reference resolved
RELEASE_FOR_CRITICAL_SETTLEMENT     = HOLD until
                                     eligible keys verified

CHECKER_TIMEOUT                     = CHECK_ERROR/UNKNOWN
REQUIRED_RESULT_MISSING             = MISSING_RESULT/UNKNOWN
BAD_CANDIDATE_PUBLISHED             = should be BLOCKED
CONSUMER_S2_READ                    = EXPOSED if verified

CAPA_IMPLEMENTED_WITHOUT_EVIDENCE   = NOT_READY
CAPA_EFFECTIVENESS_CHECK_ERROR      = NOT_READY
FULLY_VERIFIED_CAPA                 = READY_FOR_APPROVAL
~~~

Không cần bịa source data production hay transaction effects thật. **Đạt yêu cầu** khi người học có thể chứng minh:

- **Tại sao lỗi xảy ra** bằng per-hop + controlled reproduction, không chỉ timeline correlation.
- **Tại sao lỗi lọt kiểm soát** bằng fail-open checker adapter test.
- **Phạm vi tác động nào đã xác minh** và phần nào còn UNKNOWN.
- **Vì sao biện pháp phòng ngừa có hiệu lực** bằng mutation/negative tests, expected-rule coverage và independent review.
- **Sự cố không bị đóng sớm** khi consumer recovery/approval/effectiveness còn thiếu.

### 30.3. Rút gọn thành ba tầng trưởng thành

| Tầng | Bằng chứng tối thiểu | Bước nâng cấp |
| --- | --- | --- |
| **Cơ bản** | Incident header, timeline, expected/observed keys, hypothesis và owner. | Per-hop SQL, source/reference snapshots. |
| **Có kiểm soát** | Verified root cause, consumer exposure map, CAPA owners/test acceptance. | Negative tests, typed release gates và evidence ledger. |
| **Production-ready** | Immutable evidence, independent CAPA effectiveness, versioned release/consumer restatement, privacy/side-effect controls. | Cohort-based SLI, chaos testing, periodic control review. |

## 31. Ghi nhớ

- **RCA không phải việc đặt tên một lỗi SQL.** Một sự cố dữ liệu thường có ít nhất ba mặt: cơ chế tạo lỗi, lý do kiểm soát không chặn và tác động downstream.
- **Facts, hypotheses và decisions phải tách rõ.** Triệu chứng có thể đã xác nhận, còn nguyên nhân vẫn là hypothesis.
- **Nguồn và mẫu số phải có thẩm quyền.** Độ đầy đủ không thể xác minh bằng cách chỉ đếm những rows đã thấy; retries không tăng logical key coverage.
- **Đối soát theo từng hop, snapshot, policy và business grain.** `COUNT` bằng nhau không chứng minh tập khóa hoặc số tiền từng khóa đúng.
- **CHECK_ERROR/PENDING/MISSING_RESULT không phải PASS.** Không có bằng chứng đo là một khoảng trống kiểm soát, không là số lỗi bằng 0.
- **Sửa dữ liệu là correction; sửa cơ chế là corrective action; ngăn/detect/contain lỗi tái diễn cần CAPA đa lớp.**
- **Hoàn thành code không đồng nghĩa CAPA có hiệu lực.** Cần acceptance/negative tests, verified implementation, observation coverage và reviewer độc lập.
- **Consumer exposure phải có bằng chứng actual read/refresh; business impact còn cần đối soát độc lập.** Restatement/export/model artifacts có thể còn tồn tại sau khi data table được sửa.
- **Không xóa lịch sử khi backfill.** Data current có thể đúng ở S3, nhưng S2 từng sai, có consumer đã dùng và deadline gốc đã bị vượt.
- **Một critical violation không được bù bằng điểm chất lượng trung bình.** Hard gates, privacy approval và financial effect safety độc lập.
- Với `DATA_QUALITY`, hồ sơ có giá trị khi chứng minh được **cái gì sai, vì sao sai, ai bị ảnh hưởng, đã sửa thế nào, và bằng bằng chứng nào tin rằng lỗi sẽ không tái diễn**, trong cả sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
