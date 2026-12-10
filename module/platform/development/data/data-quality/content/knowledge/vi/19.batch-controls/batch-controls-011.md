# Lưu bằng chứng chất lượng cho từng phiên thực thi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **kết quả PASS/FAIL hoặc điểm chất lượng trên dashboard không đủ** để chứng minh dữ liệu đã được kiểm tra đúng, đủ và có thể truy vết.
2. Phân biệt **batch nghiệp vụ**, **data snapshot**, **phiên đánh giá logic (evaluation run)**, **lần thử thực thi (execution attempt)**, **kết quả từng rule**, **bằng chứng**, **quyết định phát hành** và **lần phát hành thực sự**.
3. Thiết kế **run evidence envelope** có định danh, thời gian, nguồn, phiên bản policy/rule/parser/SQL/Java/reference, phạm vi dữ liệu, kết quả và trạng thái kiểm tra.
4. Lưu **danh mục phép kiểm kỳ vọng độc lập với các phép kiểm đã chạy**; phát hiện rule thiếu kết quả, lỗi thực thi, nguồn tham chiếu chưa chốt, kiểm tra thiếu số bản ghi và bằng chứng không thể truy hồi.
5. Tính và diễn giải các metric cho sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, bao gồm mẫu số, grain, scope, rule version, phương pháp lấy mẫu và độ bất định khi cần.
6. Tách **bằng chứng cấp run, file/partition, rule, record/group và decision**, giữ raw/lineage khi sửa, retry, backfill hoặc thay phiên bản chính sách.
7. Thực hành **PostgreSQL** thiết kế bảng và truy vấn để truy hồi nguồn–rule–artifact, xác minh coverage, tổng hợp trạng thái, so sánh hai runs và tính quyết định chặn phát hành.
8. Thực hành **Java 17+** tạo và xác minh kết quả kiểm có cấu trúc, dấu vết run/attempt, digest artifact và một bộ kết luận không coi phép kiểm vắng mặt là PASS.
9. Xây dựng **quy trình hoàn tất run, append-only audit, phân quyền, retention, replay, giám sát và kiểm thử** để bằng chứng có giá trị sử dụng khi điều tra sự cố.

**Bối cảnh:** Đây là một bài tự chứa thuộc chương **Kiểm soát theo lô** của module **DATA_QUALITY**. Module đánh giá chất lượng dựa trên độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời — không chỉ kiểm định dạng. Người học thực hành data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát bằng **SQL/Java**. Trọng tâm ở đây là **lưu bằng chứng chất lượng cho mỗi phiên thực thi** để người dùng có thể kiểm chứng quyết định của pipeline, thay vì chỉ xem một dòng `quality_score=98`.

> **Nguyên tắc xuyên suốt:** Một kết luận chất lượng chỉ đáng tin khi xác định được **đã kiểm dữ liệu nào, lúc nào, theo quy tắc và chính sách phiên bản nào, bằng phương pháp nào, trên bao nhiêu đơn vị dữ liệu, kết quả quan sát là gì và bằng chứng ở đâu**. Thiếu một mắt xích quan trọng thì kết luận phải thể hiện trạng thái **chưa đủ căn cứ**, không tự điền PASS.

## 1. Tình huống: batch đã chạy xong, nhưng bằng chứng ở đâu?

Một pipeline nhận đơn hàng từ ba nguồn trong ngày nghiệp vụ `2026-12-09`:

| Nguồn | File/partition kỳ vọng | Logical records kỳ vọng |
| --- | --- | ---: |
| WEB | `orders-web-20261209` | 6.000 |
| POS | `orders-pos-20261209` | 4.000 |
| PARTNER | `orders-partner-20261209` | 2.000 |
| **Tổng** | **3 nguồn** | **12.000** |

Manifest của nguồn đã được chốt tại cutoff `2026-12-10T00:00:00Z` (tương đương 07:00 tại Việt Nam). Engine báo:

```text
pipeline_job_status = SUCCESS
records_processed   = 12000
quality_score       = 99.7
```

Người kiểm toán hoặc data owner hỏi:

- `SUCCESS` là job không bị crash, hay **tất cả phép kiểm bắt buộc đã có kết quả**?
- `12.000` là records theo manifest, rows có mặt trong staging, số dòng parser đọc, hay tổng số processing attempts?
- `99,7` là tỷ lệ PASS của field nào, có bao gồm 2.000 record PARTNER không, tính theo rule set nào?
- Nếu `ledger_reference` chưa đóng sổ, kết quả `0` chênh lệch lấy từ đâu?
- Có thể lấy đúng file/record raw đã dùng khi chạy, hoặc đường dẫn `latest` đã trỏ sang dữ liệu mới?
- Có record nào bị loại khỏi mẫu số để làm số liệu đẹp hơn không?

Hệ thống chỉ giữ ba trường trên **không trả lời được**.

### 1.1. Một phiên đánh giá đầy đủ hơn

Giả sử run `dq-orders-20261210-r1` chứa:

| Rule bắt buộc | Kết quả | Bằng chứng chính |
| --- | --- | --- |
| `CRITICAL_CUSTOMER_PRESENT` | **FAIL** | 2/12.000 records thiếu mã khách hàng |
| `CURRENCY_CODE_APPROVED` | PASS | 0/12.000 codes không hợp lệ |
| `ACTIVE_ORDER_KEY_UNIQUE` | PASS | 0 duplicate groups trên 12.000 records |
| `LEDGER_RECONCILED` | **REFERENCE_NOT_READY** | Ledger kỳ đó chưa FINALIZED; chưa có giá trị chênh lệch |

Đồng thời, cả ba tệp nguồn đã được nhận đúng version, có manifest và số bản ghi đủ. **Tập nguồn đủ không có nghĩa mọi rule chất lượng đều đạt.**

Kết luận của run là **`BLOCKED_MANDATORY`** vì đã có một hard gate FAIL; tình trạng `REFERENCE_NOT_READY` cũng phải nằm trong kết quả để không bị quên. `pipeline_job_status=SUCCESS` có thể vẫn đúng ở mức hạ tầng **đã hoàn tất thu thập các kết quả đang có**, nhưng `release_allowed=false` mới phản ánh quyền phát hành.

Một ngày sau, đối tác sửa 2 bản ghi và ledger được chốt. Hệ thống tạo **source/correction version và evaluation run mới**, chứ không đổi kết quả cũ từ FAIL thành PASS:

```text
Run R1 -> source snapshot S1 -> rule set V3 -> BLOCKED
Run R2 -> source snapshot S2 -> rule set V3 -> possibly ELIGIBLE
               |
               +-> supersedes R1, keeps comparison evidence
```

Mỗi run phải có **bằng chứng riêng**. Nếu chỉ giữ giá trị trạng thái mới nhất, ta không còn biết **vì sao dashboard ngày hôm trước bị chặn**.

## 2. Các thực thể không được đánh đồng

| Thực thể | Khóa / ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Business batch** | `orders/2026-12-09` | Tập dữ liệu nghiệp vụ theo kỳ |
| **Source manifest** | `orders-manifest-v5` | Danh sách nguồn, partition, counts, versions kỳ vọng |
| **Source snapshot** | `orders-source-snapshot-s1` | Tập raw/file/record versions cố định |
| **Evaluation run** | `dq-orders-20261210-r1` | Một lần đánh giá logic với policy, rules, scope và as-of cố định |
| **Execution attempt** | `r1-attempt-2` | Một lần thực thi/retry của run đó; có thể timeout |
| **Expected check** | `run + rule_id + rule_version + scope` | Phép kiểm được policy yêu cầu |
| **Rule evaluation** | `run + expected check` | Kết quả đã đo, chưa đo, lỗi hạ tầng hoặc đang chờ |
| **Finding** | `run + record_version + rule + field` | Bằng chứng một lỗi cụ thể; một record có nhiều findings |
| **Evidence artifact** | `run + artifact_id` | SQL result, manifest, error list, digest, log đã sanitize |
| **Quality metric** | `dimension + grain + numerator/denominator` | Số đo có định nghĩa và nguồn |
| **Release decision** | `run + policy_version` | BLOCKED, INDETERMINATE, ELIGIBLE... |
| **Publication** | `data_product_version` | Thao tác phân phối thật cho downstream có approval |

**Evaluation run khác execution attempt:** Run là định danh logic được dùng để trả lời câu hỏi “policy này đánh giá snapshot này ra sao?”. Attempt chỉ là một lần worker thử thực hiện các phép tính của run. Một attempt SQL timeout không làm dữ liệu nguồn sai; retry cùng run không được **nhân đôi số bản ghi lỗi**.

### 2.1. Hai dạng “thành công”

```text
Infrastructure success:
  worker completed and persisted all planned results/evidence

Data-quality success:
  each applicable required rule has trustworthy evidence;
  thresholds and release policy met
```

Trường hợp `RULE FAIL` **có thể là một lần thực thi engine thành công**: engine đã tìm thấy lỗi và lưu đủ bằng chứng. Không ghi `run_state=FAILED` chỉ vì dữ liệu không đạt rule; nên phân biệt **`run_state=FINALIZED`** với **`quality_decision=BLOCKED`**.

Ngược lại, một run bị timeout chưa chốt dù chưa tìm thấy lỗi: `run_state=FAILED/INCOMPLETE`, **không** phải `quality_decision=PASS`.

### 2.2. Định danh phải ổn định theo đúng phạm vi

Không chỉ dùng `batch_date` để nhận dạng run. Cùng ngày có:

- Run lúc 07:00 trên snapshot `S1`.
- Run lúc 08:00 sau khi PARTNER backfill thành `S2`.
- Run `shadow` cùng `S1` nhưng rule set `V4` thay vì `V3`.
- Run kiểm một tenant thay vì toàn bộ business date.

Một run cần định danh và metadata ít nhất gồm `run_id`, `batch_id`, `dataset_snapshot_id`, `scope`, `source_manifest_id`, `policy_version`, `rule_set_version`, `as_of`, `started_at` và `finalized_at`.

**Không dùng tên bảng `latest_orders` làm bằng chứng snapshot**, vì bảng đó có thể đã thay đổi. Cần artifact/file version, transaction snapshot hoặc data version cố định, kèm controls xác minh identity.

## 3. Vì sao cần bằng chứng chứ không chỉ giữ số đo?

Một số `missing_customer_n=2` có thể đúng nhưng **thiếu khả năng kiểm tra lại**:

| Câu hỏi | Nếu chỉ lưu số 2 | Khi có evidence |
| --- | --- | --- |
| Hai record nào? | Không biết | Restricted record-version refs |
| Có phải cùng một record bị retry hai lần? | Không biết | Source locator + dedup identity |
| Đã quét bao nhiêu record? | Không biết | `expected_units=12000, scanned_units=12000` |
| Khóa khách hàng có bắt buộc ở mọi source không? | Không biết | Rule applicability/version/scope |
| Nguyên nhân phát sinh ở producer hay parser? | Không biết | Raw + transform + evaluator refs |
| Rule thay đổi từ phiên trước? | Không biết | Code/rule/policy fingerprints |
| Bằng chứng có còn truy hồi được? | Không biết | Artifact metadata, retention và access status |
| Nguồn là bản đã chốt? | Không biết | Source manifest/reference snapshot và cutoff |

### 3.1. Bằng chứng là một chuỗi liên kết

```mermaid
flowchart LR
    A["Approved policy + expected checks"] --> B["Evaluation run envelope"]
    C["Source manifests + immutable snapshots"] --> B
    D["Code/build/parser/reference versions"] --> B
    B --> E["Execution attempts"]
    B --> F["Rule outcomes + metrics"]
    E --> G["Execution diagnostics"]
    F --> H["Evidence artifacts + record refs"]
    G --> I["Run finalization/decision"]
    H --> I
    I --> J["Release approval / publication"]
    J --> K["Downstream lineage + audit"]
```

Đường đi cần hỗ trợ cả **chiều xuôi** (nguồn→kết quả) và **chiều ngược** (quyết định→rule→source). Mỗi liên kết phải chỉ đúng **phiên bản đã dùng tại cutoff**, không tự trỏ đến resource mới nhất.

### 3.2. Ba phẩm chất riêng của evidence

1. **Traceable (truy vết):** Có thể từ rule result tìm ra batch/source/artifact/record và ngược lại.
2. **Verifiable (kiểm chứng):** Có method, units, denominator, digest và nguồn kỳ vọng có căn cứ để kiểm lại kết luận.
3. **Reproducible when retained (tái hiện có điều kiện):** Khi raw/reference/code/policy versions còn hợp lệ và được giữ theo retention, có thể chạy lại hoặc giải thích khác biệt.

**Không nhầm “SHA-256 match” với “dữ liệu đúng nghiệp vụ”.** Hash chỉ chứng minh bytes trùng với expected digest theo contract, không tự xác nhận producer có quyền, nội dung chính xác hay kết quả DQ có đủ mẫu số.

## 4. Những tầng bằng chứng cần lưu

| Tầng | Ví dụ thông tin | Tình huống sử dụng |
| --- | --- | --- |
| **Run envelope** | ID, policy, rule set, snapshot, source manifests, cutoff | Xác định run đã đánh giá cái gì |
| **Source/partition evidence** | Object version, checksum, expected/actual files/rows, watermark | Phát hiện thiếu nguồn/nhầm phiên bản |
| **Attempt evidence** | Attempt ID, worker build, start/end, execution state, sanitized error | Phân biệt timeout với dữ liệu lỗi |
| **Rule-level result** | Rule ID/version, threshold, scope, numerator/denominator, outcome | Vì sao PASS/FAIL |
| **Record/group findings** | Record version refs, field paths, duplicate group, reason code | Sửa lỗi, quarantine, điều tra |
| **Metric snapshot** | DQ dimensions, weighted score, sample scope, uncertainty | Đánh giá và so xu hướng |
| **Artifact evidence** | Evidence ref, type, digest, size, sensitivity, retention | Xác minh dữ liệu hỗ trợ kết luận |
| **Decision evidence** | Expected/actual checks coverage, blocking/unknown rules, policy | Giải thích quyền phát hành |
| **Lifecycle/approval audit** | Actor, transition, remediation, supersession, release ID | Kiểm toán quyết định và sửa đổi |

### 4.1. Bằng chứng cho tệp và batch

Ví dụ `PARTNER`:

```json
{
  "batch_id": "orders-20261209",
  "source": "PARTNER",
  "source_manifest_id": "orders-manifest-v5",
  "file_key": "orders-partner-20261209",
  "object_version": "partner-object-v7",
  "raw_ref": "restricted:source/partner/orders-v7",
  "digest_algorithm": "SHA-256",
  "digest_ref": "restricted:digest/partner-v7",
  "expected_logical_rows": 2000,
  "parsed_logical_rows": 2000,
  "parser_version": "csv-parser-v3",
  "completion_evidence_ref": "restricted:partner-success-marker-v5",
  "as_of": "2026-12-10T00:00:00Z"
}
```

Các giá trị ID và refs trên là **minh họa**, không phải tệp thực hoặc digest được tính thật. Tên nguồn và đường dẫn không thay thế kiểm quyền; raw có thể chứa thông tin nhạy cảm.

### 4.2. Bằng chứng cho rule cấp record

```json
{
  "run_id": "dq-orders-20261210-r1",
  "rule_id": "DQ.ORDER.CRITICAL_CUSTOMER_PRESENT",
  "rule_version": "3.0.0",
  "scope": "all_finalized_orders",
  "grain": "source_record_version",
  "evaluation_mode": "FULL_CENSUS",
  "expected_units": 12000,
  "scanned_units": 12000,
  "metric_name": "missing_customer_count",
  "metric_unit": "RECORDS",
  "comparator": "EQ",
  "threshold": "0",
  "observed_value": "2",
  "outcome": "FAIL",
  "reason_code": "MISSING_REQUIRED_CUSTOMER",
  "finding_artifact_ref": "restricted:findings/run-r1/customer",
  "source_snapshot_id": "orders-source-s1",
  "evaluator_build": "dq-sql-build-v6",
  "evaluated_at": "2026-12-10T00:02:20Z"
}
```

**Đếm 2 records bị ảnh hưởng khác 2 lần attempt FAIL hoặc 2 findings field-level.** Nếu một record vi phạm nhiều rule, cần `COUNT(DISTINCT record_version_id)` cho tỷ lệ bản ghi lỗi và `COUNT(findings)` cho số vi phạm. Không bỏ record đã quarantine khỏi **expected_units** nếu hợp đồng rule yêu cầu toàn tập nguồn.

### 4.3. Bằng chứng cho quy tắc chưa thể kiểm

```json
{
  "run_id": "dq-orders-20261210-r1",
  "rule_id": "DQ.ORDER.LEDGER_RECONCILED",
  "rule_version": "1.2.0",
  "required": true,
  "evaluation_state": "REFERENCE_NOT_READY",
  "observed_value": null,
  "reference_snapshot_id": null,
  "reason_code": "LEDGER_NOT_FINALIZED",
  "diagnostic_artifact_ref": "restricted:diagnostics/r1/ledger",
  "publication_allowed": false
}
```

**`observed_value=null` không phải 0.** Nếu ledger kỳ đó chưa chốt, không so `0` chênh lệch trên danh mục trống rồi báo PASS. Bằng chứng cần ghi **lý do và dependency nào đang thiếu** để lần xử lý sau dùng đúng reference snapshot.

## 5. Taxonomy trạng thái để tránh kết luận sai

Một hệ thống tốt không dùng chung `status='SUCCESS'` cho mọi thứ.

### 5.1. Trạng thái của một attempt

| State | Ý nghĩa |
| --- | --- |
| `STARTED` | Worker đã nhận và bắt đầu thực hiện |
| `SUCCEEDED` | Attempt thực thi xong, sản xuất kết quả/evidence như contract |
| `FAILED_RETRYABLE` | Timeout, I/O/transient; có thể retry |
| `FAILED_PERMANENT` | Lỗi cấu hình/parser không khắc phục bằng retry nguyên trạng |
| `CANCELLED` | Dừng có căn cứ; phải lưu actor/reason |

Attempt `SUCCEEDED` **có thể phát hiện một rule FAIL**, không mâu thuẫn. Outcome dữ liệu nằm ở **tầng rule/release**, không nằm ở execution state.

### 5.2. Trạng thái của rule evaluation

| Outcome | Ý nghĩa | Có thể dùng làm PASS để publish? |
| --- | --- | --- |
| `PASS` | Đã đo đủ phạm vi/evidence và đạt threshold | Có đối với rule đó |
| `FAIL` | Đã đo đủ và vi phạm threshold | **Không** nếu là mandatory gate |
| `NOT_EVALUATED` | Chưa có measurement có hiệu lực | **Không** |
| `EVALUATION_ERROR` | Engine không hoàn tất tin cậy | **Không** |
| `REFERENCE_NOT_READY` | Dependency/reference chưa có bản chốt | **Không** |
| `INCOMPLETE_EVIDENCE` | Có số đo nhưng thiếu coverage/refs/version | **Không** |
| `REVIEW_REQUIRED` | Bất thường cần xác minh | Theo policy, thường chưa đủ quyết định |
| `NOT_APPLICABLE` | Đã chứng minh không thuộc scope theo policy | Chỉ khi có applicability evidence |

**`NOT_APPLICABLE` khác `NOT_EVALUATED`.** Một rule kiểm thanh toán tiền mặt có thể N/A với dataset chỉ có chuyển khoản khi có hợp đồng/chứng cứ. Nhưng job timeout không bao giờ là lý do tự N/A.

### 5.3. Trạng thái của run và release

```text
run_state:   CREATED -> RUNNING -> FINALIZED | FAILED | REVOKED
quality_decision: BLOCKED | INDETERMINATE | BELOW_SCORE_FLOOR
                  | ELIGIBLE_TO_PUBLISH
publication_state: NOT_PUBLISHED | APPROVAL_PENDING | PUBLISHED
                   | SUPERSEDED | REVOKED
```

Chúng **không phải một cột thay thế nhau**. `run_state=FINALIZED` chỉ có nghĩa kết quả logic của phiên đã đóng. Nếu run có `quality_decision=BLOCKED`, nó **không được phát hành**.

### 5.4. Thứ tự ưu tiên khi tổng hợp

Một policy điển hình:

1. **Có gate bắt buộc FAIL có bằng chứng:** `BLOCKED_MANDATORY`, giữ thêm danh sách những gate chưa đánh giá.
2. **Không FAIL nhưng thiếu expected rule hoặc thiếu evidence / reference / run context:** `INDETERMINATE`.
3. **Mọi applicable hard gate PASS nhưng quality score invalid/missing:** `INDETERMINATE`.
4. **Mọi gate PASS, score hợp lệ dưới floor:** `BELOW_SCORE_FLOOR` nếu policy có score floor.
5. **Mọi điều kiện đạt:** `ELIGIBLE_TO_PUBLISH`, vẫn cần approval/publication riêng.

Kết luận **FAIL ưu tiên UNKNOWN** là chính sách để chặn rõ ràng khi đã có vi phạm xác minh, nhưng bản ghi quyết định phải bao gồm **cả số gate FAIL và gate UNKNOWN**. Không được làm mất thông tin “reference chưa chốt” chỉ vì đã có lỗi khác.

## 6. Các khóa và phiên bản cần đóng băng

Một run tối thiểu phải ràng buộc:

| Trường | Lý do |
| --- | --- |
| `run_id` | Định danh logic bất biến |
| `batch_id / data_product_id` | Đúng kỳ và đúng sản phẩm |
| `data_snapshot_id` | Không vô tình dùng bảng latest |
| `source_manifest_id + manifest_version` | Danh sách nguồn kỳ vọng |
| `policy_id + policy_version` | Hard gates và score floors/weights đã phê duyệt |
| `rule_set_version` | Tập phép kiểm và dependencies |
| `rule_id + rule_version` | Semantics từng check |
| `evaluator_build / SQL artifact digest` | Biết code/SQL đã chạy |
| `parser / schema version` | Biết raw được giải mã thế nào |
| `reference_snapshot_id` | Đúng nguồn chuẩn tại as-of |
| `as_of + source timezone` | Phạm vi thời gian và kỳ |
| `scope / grain / partition set` | Mẫu số và đối tượng đánh giá |
| `attempt_id` | Retry/lỗi thực thi, không phải data version |
| `evidence_schema_version` | Đọc được artifact sau khi schema kết quả thay đổi |
| `parent_run_id / supersedes_run_id` | So sánh, sửa, backfill |

**Nguồn tham chiếu có thể chưa sẵn sàng.** Không bịa `reference_snapshot_id`; để `NULL` kèm `REFERENCE_NOT_READY`, lý do và dependency cần chờ. Nếu có policy cho phép run không có reference khi rule không áp dụng, phải lưu **applicability evidence**.

### 6.1. Một hash “run fingerprint” giúp gì?

Có thể tính digest trên một representation **chuẩn hóa, có version và thứ tự xác định** của:

```text
data_product_id, data_snapshot_id, manifest IDs/versions,
policy/version, rule set/version, evaluator build,
scope/as_of, reference snapshots, execution contract
```

Fingerprint giúp **phát hiện khác biệt context**, hỗ trợ idempotency hoặc so runs. Nhưng nó **không tự chứng minh** rằng manifest chính xác hoặc ai có quyền phát hành. Một signature/attestation cần **key, owner, quyền phê duyệt và trust policy** riêng; một SHA-256 tự tính không tạo ra sự tin cậy nguồn.

### 6.2. Dùng as-of đúng ý nghĩa

```text
business_event_at = thời điểm sự kiện
source_received_at = khi ingest nhận source
source_snapshot_as_of = cutoff nguồn được xét
evaluated_at = lúc engine chạy rule
recorded_at = lúc ghi bằng chứng
published_at = lúc data product được công bố
```

Không dùng `evaluated_at` thay cho cutoff business data. Một run chạy ngày 11/12 có thể đánh giá chính snapshot của ngày 09/12. Nếu source đến muộn rồi được bổ sung, tạo `S2/R2`; không sửa evidence `S1/R1` để xóa lịch sử SLA.

## 7. Hợp đồng chứng cứ cho từng rule

Để kết luận được kiểm chứng, rule evidence cần ít nhất:

| Trường | Câu hỏi |
| --- | --- |
| `rule_id + rule_version` | Quy tắc nào, định nghĩa nào? |
| `run_id + scope/grain` | Áp dụng cho tập nào? |
| `measurement_method` | FULL_CENSUS, deterministic constraint, sample? |
| `expected_units` | Đáng lẽ phải kiểm bao nhiêu? |
| `scanned_units` | Thực tế đã kiểm bao nhiêu? |
| `numerator/denominator` | Metric tỷ lệ đo như thế nào? |
| `observed_value + metric_unit` | Giá trị đo và đơn vị gì? |
| `comparator + threshold` | Điều kiện đạt cụ thể? |
| `rule_outcome` | PASS/FAIL/PENDING... |
| `evidence_ref + digest + schema_version` | Truy hồi và đọc evidence nào? |
| `reference/source snapshot` | Nguồn có hiệu lực nào được dùng? |
| `evaluator_build + evaluated_at` | Mã nào và lúc nào? |
| `applicability_evidence` | Vì sao rule có hoặc không có hiệu lực? |

Ví dụ:

```text
critical_missing_n = 2
expected_units = 12000
scanned_units = 12000
threshold = EQ 0
outcome = FAIL
evidence_ref = restricted:findings/r1/missing-customer
```

**`scanned_units=expected_units` chỉ kiểm số lượng, chưa chứng minh identity coverage** khi source có duplicate/missing bù trừ. Cần manifest/snapshot hash, partition/key/record identity reconciliation ở tầng nguồn. Những rule tuyệt đối `0 lỗi` không được kết luận PASS từ việc **không thấy lỗi trong mẫu nhỏ**.

### 7.1. Metric theo tỷ lệ và mẫu số

Ví dụ completeness:

\[
\mathrm{CriticalCustomerCompleteness}
=\frac{12\,000-2}{12\,000}\times100
\approx99{,}9833\%.
\]

Score có thể rất cao nhưng gate `missing_customer_n=0` vẫn FAIL. **Một tỷ lệ tổng thể đẹp không bù được một bản ghi trọng yếu** nếu hợp đồng cấm thiếu.

### 7.2. Bằng chứng của dữ liệu được lấy mẫu

Nếu accuracy chỉ được đo trên **200 đơn hàng SRS** từ 12.000 dòng, evidence phải ghi:

- `sampling_frame_snapshot_id`, tổng population đủ điều kiện.
- `sample_size`, `selection_method=SRS`, seed/algorithm/version.
- Rule kiểm accuracy/reference snapshot và số lỗi quan sát.
- Estimate, confidence interval hoặc bound nếu policy dùng.
- Các strata/clusters/weights nếu không phải SRS.

**Không ghi `accuracy_pass=200/200` thành `accuracy_full_population=100%`.** Muốn dùng kết quả mẫu làm mandatory gate, chính sách cần định nghĩa **bất định thống kê và ngưỡng chấp nhận**, không lấy 0 lỗi quan sát làm bằng chứng 0 lỗi trên mọi record.

### 7.3. Bằng chứng theo sáu chiều chất lượng

| Chiều | Ví dụ metric | Evidence cần giữ |
| --- | --- | --- |
| **Completeness** | Số critical fields missing / expected field checks | Null semantics, eligible frame và record refs |
| **Validity** | Số currency codes ngoài miền | Dictionary/schema version và bad value refs |
| **Accuracy** | Chênh giá trị với nguồn có thẩm quyền | Reference snapshot, temporal join, tolerance |
| **Consistency** | Chênh tổng chi tiết–header hoặc debit–credit | Grain, currency minor units, reconciliation refs |
| **Uniqueness** | Số duplicate key groups | Namespace, active-version grain và group member refs |
| **Timeliness** | Số kỳ trễ/missing, source freshness lag | Expected calendar, timezone, deadline, arrival/as-of |

Một score tổng hợp nên có **đúng từng dimension score và weights có version**, không lấy phép tính tổng làm toàn bộ bằng chứng. Với dimension thiếu data, `NOT_EVALUATED` không được tự chuẩn hóa trọng số rồi tính trên các chiều còn lại nếu policy yêu cầu đủ sáu chiều.

## 8. Bằng chứng lỗi phải tách khỏi lỗi của hệ thống kiểm tra

Một số run có thể chứa:

```text
Attempt A1: SQL_TIMEOUT at validation stage
Attempt A2: successful evaluation, found 2 bad customer IDs
Attempt A3: duplicate retry of A2 after checkpoint failure
```

Hệ thống nên lưu:

- **3 attempt records** với execution states riêng.
- **1 logical rule result `FAIL`** trong run R1 cho rule customer, không phải 3 record findings độc lập.
- **2 distinct affected source record versions** nếu source và policy xác định như vậy.
- Nếu A2 và A3 cho **cùng logical key nhưng evidence khác**, lưu `CONFLICTING_RESULT`, mở incident; không âm thầm chọn attempt báo ít lỗi nhất.

### 8.1. Một code taxonomy nên ổn định

| Nhóm | Reason code | Đối tượng chịu trách nhiệm |
| --- | --- | --- |
| Data failure | `MISSING_REQUIRED_CUSTOMER` | Producer/data steward sau điều tra |
| Data failure | `DUPLICATE_ACTIVE_ORDER_KEY` | Nguồn/ingest/idempotency theo bằng chứng |
| File/manifest | `MISSING_EXPECTED_PARTITION` | Source/ingestion scheduling |
| Reference | `LEDGER_NOT_FINALIZED` | Reference owner |
| Execution | `SQL_TIMEOUT` | Pipeline/platform |
| Evidence | `EVIDENCE_REF_UNAVAILABLE` | Storage/retention/access owner |
| Policy | `UNAPPROVED_RULE_VERSION` | Quality policy owner |
| Conflict | `INCONSISTENT_RETRY_RESULT` | Evaluator/data integrity incident |

**Reason code của rule không phải root cause đã được xác minh.** Một `DUPLICATE_ACTIVE_ORDER_KEY` có thể do đối tác phát sự kiện trùng hoặc do ingestion ghi lại hai lần; cần truy raw và attempts để tìm nguyên nhân gốc.

### 8.2. Không có evidence không có nghĩa không có lỗi

Sai:

```text
if failed_findings.isEmpty():
    result = PASS
```

Đúng về logic:

```text
resolve approved expected rules for run
join expected rule set to outcomes
if a required rule is not evaluated or evidence incomplete:
    mark it INDETERMINATE
if measured results violate a mandatory threshold:
    record FAIL and block release
only mark eligible when all required checks and score/policy
conditions are satisfied and necessary approvals are in place
```

**Tập rule kỳ vọng phải được tạo từ policy có quyền**, không lấy chính danh sách kết quả thành công làm expected manifest.

## 9. Mô hình lưu trữ: run → expected checks → results → artifacts

Một mô hình có thể chia thành các bảng:

```mermaid
erDiagram
    EVIDENCE_RUN ||--o{ RUN_SOURCE_PARTITION : references
    EVIDENCE_RUN ||--o{ EXECUTION_ATTEMPT : tracks
    EVIDENCE_RUN ||--o{ EXPECTED_CHECK : requires
    EXPECTED_CHECK ||--o| RULE_RESULT : evaluated_as
    EVIDENCE_RUN ||--o{ EVIDENCE_ARTIFACT : owns
    EVIDENCE_ARTIFACT ||--o{ RULE_RESULT : supports
    RULE_RESULT ||--o{ RECORD_FINDING : explains
    EVIDENCE_RUN ||--o| RELEASE_DECISION : concludes
```

Các mối quan hệ trên cho thấy **một run có nhiều expected checks**, nhưng mỗi check chỉ có **một logical settled result** tại phiên bản run được chốt. Các attempts và kết quả trung gian phải lưu history riêng; run/result cuối không ghi đè dữ liệu đã chốt. Một artifact có thể chứa nhiều record findings và một record có thể gặp nhiều rules.

### 9.1. Bản ghi nào cần bất biến?

| Loại bản ghi | Chính sách lưu |
| --- | --- |
| Raw/source snapshot refs | Không ghi đè; dùng version hoặc snapshot mới |
| Run envelope sau FINALIZED | Bất biến; revision qua run mới, `supersedes_run_id` |
| Manifest expected rules đã phê duyệt | Freeze/signed hash theo run |
| Rule result đã finalized | Không sửa đè; cần append-only revisions/attempt evidence |
| Evidence artifact | Content-addressed/versioned, digest và access control |
| Case/remediation status | Trạng thái hiện hành có thể cập nhật có kiểm soát; audit events append-only |
| Release decision | Quyết định mới có ID/run mới khi thay chính sách hoặc dữ liệu |

**Khóa chính không tự làm bảng bất biến.** Production phải cấm `UPDATE/DELETE` trái phép, quản lý transactions và quyền trên storage. Kết quả từ SQL sample không thể tự chứng minh dữ liệu trong các bảng được ký/xác thực đúng quyền.

### 9.2. Có nên lưu toàn bộ payload trong bảng kết quả?

Không nên mặc định. Một artifact có thể rất lớn và chứa PII:

- **Trong bảng quan hệ:** metadata, reason code, numerator/denominator, scope, references, digest, retention, owner.
- **Trong kho có phân quyền:** raw bytes, danh sách record-version IDs bị lỗi, traces hoặc snapshot chi tiết.
- **Trong log vận hành:** sanitized code, run ID, attempt ID, duration và counts; tránh payload.

Khi cần truy hồi, dùng evidence service xác thực role/attribute và audit access. Không coi một object-storage URL có chữ `restricted` trong ví dụ là một hệ thống phân quyền thật.

## 10. PostgreSQL: schema cho run, nguồn và attempts

Các đoạn dưới sử dụng PostgreSQL, thiết kế như một **bài thực hành độc lập**. Ví dụ dùng những chuỗi giả lập cho digest/ref; **không** dùng chúng làm bằng chứng mật mã thật. Production cần migration, constraints bổ sung, index/partition, RBAC, retention, kiểm tra chữ ký manifest và giao dịch chốt kết quả.

### 10.1. Run envelope

```sql
CREATE TABLE dq_evidence_runs (
    run_id               TEXT PRIMARY KEY,
    batch_id             TEXT NOT NULL,
    data_product_id      TEXT NOT NULL,
    dataset_snapshot_id  TEXT NOT NULL,
    source_manifest_id   TEXT NOT NULL,
    source_manifest_state TEXT NOT NULL
        CHECK (source_manifest_state IN (
            'DRAFT', 'FINALIZED', 'REVOKED'
        )),
    policy_version       TEXT NOT NULL,
    policy_state         TEXT NOT NULL
        CHECK (policy_state IN (
            'APPROVED', 'DRAFT', 'REVOKED'
        )),
    rule_set_version     TEXT NOT NULL,
    expected_rule_manifest_state TEXT NOT NULL
        CHECK (expected_rule_manifest_state IN (
            'DRAFT', 'FINALIZED', 'REVOKED'
        )),
    evaluator_build      TEXT NOT NULL,
    evaluation_scope     TEXT NOT NULL,
    evaluation_as_of     TIMESTAMPTZ NOT NULL,
    started_at           TIMESTAMPTZ NOT NULL,
    finalized_at         TIMESTAMPTZ,
    run_state            TEXT NOT NULL
        CHECK (run_state IN (
            'CREATED', 'RUNNING', 'FINALIZED',
            'FAILED', 'REVOKED'
        )),
    supersedes_run_id    TEXT REFERENCES dq_evidence_runs(run_id),
    CHECK (
        run_state <> 'FINALIZED'
        OR finalized_at IS NOT NULL
    )
);
```

Ở đây **`run_state=FINALIZED` không có nghĩa mọi rule đã PASS**. Nó chỉ nói kết quả đánh giá của phiên được đóng theo workflow. Một phiên có thể finalized với `BLOCKED`, thậm chí có rule `REFERENCE_NOT_READY` đã được ghi tường minh. Quyết định phát hành do query/policy riêng tính.

### 10.2. Các nguồn nằm trong manifest của run

```sql
CREATE TABLE dq_run_source_partitions (
    run_id              TEXT NOT NULL
        REFERENCES dq_evidence_runs(run_id),
    source_id           TEXT NOT NULL,
    source_snapshot_id  TEXT NOT NULL,
    source_ref          TEXT NOT NULL,
    source_state        TEXT NOT NULL
        CHECK (source_state IN (
            'FINALIZED', 'NOT_READY', 'MISSING', 'REVOKED'
        )),
    expected_records    BIGINT NOT NULL
        CHECK (expected_records >= 0),
    captured_records    BIGINT
        CHECK (
            captured_records IS NULL
            OR captured_records >= 0
        ),
    manifest_evidence_ref TEXT NOT NULL,
    PRIMARY KEY (run_id, source_id)
);
```

**Điểm cần kiểm:** Bảng này nên được tạo từ **danh mục nguồn/partition kỳ vọng đã phê duyệt**; một expected source bị bỏ khỏi manifest sẽ không thể được phát hiện chỉ bằng phép tính trên bảng này. Production cần đối soát với **source registry/calendar** và version/chữ ký của source manifest. `captured_records=NULL` nghĩa chưa biết, **không** tương đương 0.

### 10.3. History của các lần thực thi

```sql
CREATE TABLE dq_run_attempts (
    run_id          TEXT NOT NULL
        REFERENCES dq_evidence_runs(run_id),
    attempt_id      TEXT NOT NULL,
    attempt_number  INTEGER NOT NULL
        CHECK (attempt_number > 0),
    worker_build    TEXT NOT NULL,
    execution_state TEXT NOT NULL
        CHECK (execution_state IN (
            'STARTED', 'SUCCEEDED',
            'FAILED_RETRYABLE', 'FAILED_PERMANENT',
            'CANCELLED'
        )),
    started_at      TIMESTAMPTZ NOT NULL,
    ended_at        TIMESTAMPTZ,
    error_code      TEXT,
    diagnostics_ref TEXT,
    PRIMARY KEY (run_id, attempt_id),
    UNIQUE (run_id, attempt_number)
);
```

Một logical run có thể có 3 attempts. Không dùng `COUNT(*) FROM dq_run_attempts` làm `failed_record_count`. Nếu cùng run/attempt ID bị ghi lại với payload khác, đấy là **conflict**, không tạo thêm “attempt trùng” hoặc tự bỏ qua.

## 11. PostgreSQL: expected checks và evidence artifacts

### 11.1. Danh mục kiểm kỳ vọng độc lập

```sql
CREATE TABLE dq_run_expected_checks (
    run_id              TEXT NOT NULL
        REFERENCES dq_evidence_runs(run_id),
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    required            BOOLEAN NOT NULL DEFAULT TRUE,
    applicability_state TEXT NOT NULL
        CHECK (applicability_state IN (
            'APPLIES', 'NOT_APPLICABLE', 'UNKNOWN'
        )),
    applicability_evidence_ref TEXT,
    scope_grain         TEXT NOT NULL,
    evaluation_mode     TEXT NOT NULL
        CHECK (evaluation_mode IN (
            'FULL_CENSUS', 'SAMPLE', 'OTHER_APPROVED'
        )),
    metric_name         TEXT NOT NULL,
    metric_unit         TEXT NOT NULL,
    comparator          TEXT NOT NULL
        CHECK (comparator IN ('EQ', 'LE', 'LT', 'GE', 'GT')),
    threshold_value     NUMERIC(28,8) NOT NULL,
    expected_units      BIGINT NOT NULL
        CHECK (expected_units >= 0),
    PRIMARY KEY (run_id, rule_id)
);
```

**Một rule ở nhiều scope:** Nếu cùng `rule_id` chạy theo merchant/country/partition và phải có nhiều kết quả, thêm `scope_key` vào khóa chính/các FK. Schema này minh họa **mỗi rule_id trong một run ứng với một rule đã aggregate trên một scope**. Không áp khóa quá hẹp trong production nếu ngữ nghĩa không tương ứng.

Với `evaluation_mode=SAMPLE`, `expected_units` phải được hiểu theo hợp đồng của **khung chọn mẫu**; không tự so sample size với full population. Query sau chỉ dùng các hard gates `FULL_CENSUS` cho quyết định demo để tránh nhầm bằng chứng mẫu với full scan.

### 11.2. Bảng artifact và trạng thái truy hồi

```sql
CREATE TABLE dq_evidence_artifacts (
    run_id             TEXT NOT NULL
        REFERENCES dq_evidence_runs(run_id),
    artifact_id        TEXT NOT NULL,
    artifact_kind      TEXT NOT NULL,
    storage_ref        TEXT NOT NULL,
    sha256_hex         TEXT NOT NULL
        CHECK (sha256_hex ~ '^[0-9a-fA-F]{64}$'),
    byte_size          BIGINT NOT NULL
        CHECK (byte_size >= 0),
    artifact_schema_version TEXT NOT NULL,
    sensitivity_class  TEXT NOT NULL
        CHECK (sensitivity_class IN (
            'PUBLIC_METADATA', 'INTERNAL', 'RESTRICTED'
        )),
    evidence_state     TEXT NOT NULL
        CHECK (evidence_state IN (
            'AVAILABLE', 'UNAVAILABLE', 'EXPIRED', 'REDACTED'
        )),
    produced_at        TIMESTAMPTZ NOT NULL,
    retention_until    TIMESTAMPTZ,
    PRIMARY KEY (run_id, artifact_id)
);
```

**Hai mức chứng minh khác nhau:**

- `evidence_state='AVAILABLE'` trong CSDL là **metadata khẳng định** artifact tồn tại.
- Muốn xác nhận thực sự, dịch vụ phải **đọc đúng object version dưới quyền cho phép, tính digest từ bytes, so SHA-256 và xác nhận schema/identity**. Không tự xem một chuỗi `sha256_hex` lưu trong bảng là bằng chứng đã được kiểm thật.

Một artifact có thể chứa danh sách 2 records lỗi, một partition manifest, query result đã sanitize hoặc diagnostic của reference chưa chốt. Tùy kích thước và bảo mật, có thể lưu danh sách record refs tách khỏi artifact binary; không sao chép PII vào mọi bảng và log.

### 11.3. Kết quả logic của rule và khóa artifact

```sql
CREATE TABLE dq_run_rule_results (
    run_id              TEXT NOT NULL,
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    evaluation_state    TEXT NOT NULL
        CHECK (evaluation_state IN (
            'MEASURED', 'NOT_EVALUATED', 'EVALUATION_ERROR',
            'REFERENCE_NOT_READY', 'REVIEW_REQUIRED'
        )),
    observed_value      NUMERIC(28,8),
    scanned_units       BIGINT
        CHECK (scanned_units IS NULL OR scanned_units >= 0),
    evidence_artifact_id TEXT,
    evaluator_build     TEXT NOT NULL,
    evaluation_attempt_id TEXT,
    evaluated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, rule_id),
    FOREIGN KEY (run_id, rule_id)
        REFERENCES dq_run_expected_checks(run_id, rule_id),
    FOREIGN KEY (run_id, evidence_artifact_id)
        REFERENCES dq_evidence_artifacts(run_id, artifact_id),
    FOREIGN KEY (run_id, evaluation_attempt_id)
        REFERENCES dq_run_attempts(run_id, attempt_id)
);
```

`evaluation_state='MEASURED'` có nghĩa **có số đo**, chưa nói PASS hay FAIL. Quyết định phải so `observed_value` với threshold của **expected rule manifest đã duyệt**. Bảng cho phép `observed_value=NULL` để ghi reference not ready nhưng truy vấn phải đánh INDETERMINATE thay vì `COALESCE(NULL,0)`.

Một run có thể phát sinh rule diagnostics trong attempt thất bại rồi kết quả cuối ở attempt thành công. Schema này lưu **một logical settled result**; attempt-level diagnostics giữ trong `dq_run_attempts` và artifacts. Khi evidence từ cùng khóa bị thay đổi, mở conflict/version mới, không sửa đè result đã finalized.

### 11.4. Record findings và quyết định cuối

```sql
CREATE TABLE dq_run_record_findings (
    run_id                TEXT NOT NULL,
    finding_id            TEXT NOT NULL,
    rule_id               TEXT NOT NULL,
    source_record_version_id TEXT NOT NULL,
    field_path            TEXT,
    reason_code           TEXT NOT NULL,
    evidence_artifact_id  TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, finding_id),
    FOREIGN KEY (run_id, rule_id)
        REFERENCES dq_run_expected_checks(run_id, rule_id),
    FOREIGN KEY (run_id, evidence_artifact_id)
        REFERENCES dq_evidence_artifacts(run_id, artifact_id)
);

CREATE TABLE dq_run_release_decisions (
    run_id              TEXT PRIMARY KEY
        REFERENCES dq_evidence_runs(run_id),
    decision            TEXT NOT NULL
        CHECK (decision IN (
            'BLOCKED_MANDATORY', 'INDETERMINATE',
            'BELOW_SCORE_FLOOR', 'ELIGIBLE_TO_PUBLISH'
        )),
    failed_required_n   INTEGER NOT NULL
        CHECK (failed_required_n >= 0),
    unknown_required_n  INTEGER NOT NULL
        CHECK (unknown_required_n >= 0),
    score_pct           NUMERIC(8,4)
        CHECK (score_pct IS NULL OR score_pct BETWEEN 0 AND 100),
    decided_at          TIMESTAMPTZ NOT NULL,
    decision_evidence_artifact_id TEXT NOT NULL,
    approval_state      TEXT NOT NULL,
    publication_allowed BOOLEAN NOT NULL,
    FOREIGN KEY (run_id, decision_evidence_artifact_id)
        REFERENCES dq_evidence_artifacts(run_id, artifact_id)
);
```

**Cột `publication_allowed` không nên được caller tự gán**. Nó phải do decision service kiểm được policy/source/expected rules/score và approval trước khi lưu, sau đó publish service kiểm lại decision tại thời điểm commit. Ví dụ `ELIGIBLE_TO_PUBLISH` chưa đồng nghĩa `PUBLISHED`.

**Giới hạn schema:** Chưa có constraint bảo vệ aggregate `SUM(weights)=1`, manifest hash signature, time validity, rule applicability scope theo từng row, semantic checksum giữa artifacts và raw storage, hay trạng thái decision đã phê duyệt. Đây là trách nhiệm của lớp policy/evidence governance ngoài DDL mẫu.

## 12. PostgreSQL: bộ dữ liệu minh họa có một FAIL và một UNKNOWN

Fixture sau tạo một run `R1`, ba nguồn finalized, bốn rule required, một attempt timeout và một attempt hoàn tất, cộng artifacts cho ba rule đo được và diagnostic ledger. Tất cả refs, digests và IDs đều **giả lập** để kiểm logic CSDL.

### 12.1. Run và source partitions

```sql
INSERT INTO dq_evidence_runs (
    run_id, batch_id, data_product_id, dataset_snapshot_id,
    source_manifest_id, source_manifest_state,
    policy_version, policy_state, rule_set_version,
    expected_rule_manifest_state, evaluator_build,
    evaluation_scope, evaluation_as_of,
    started_at, finalized_at, run_state, supersedes_run_id
) VALUES (
    'R1', 'orders-20261209', 'daily_orders',
    'orders-source-s1',
    'orders-manifest-v5', 'FINALIZED',
    'ORDERS_RELEASE_POLICY_V3', 'APPROVED',
    'orders-rules-v3', 'FINALIZED', 'dq-sql-build-v6',
    'ALL_THREE_SOURCES_FULL_BATCH',
    TIMESTAMPTZ '2026-12-10 00:00:00+00',
    TIMESTAMPTZ '2026-12-10 00:01:00+00',
    TIMESTAMPTZ '2026-12-10 00:04:00+00',
    'FINALIZED', NULL
);

INSERT INTO dq_run_source_partitions (
    run_id, source_id, source_snapshot_id, source_ref,
    source_state, expected_records, captured_records,
    manifest_evidence_ref
) VALUES
('R1', 'WEB', 'source-web-v3', 'restricted:raw/web-v3',
 'FINALIZED', 6000, 6000, 'restricted:manifest/web-v5'),
('R1', 'POS', 'source-pos-v6', 'restricted:raw/pos-v6',
 'FINALIZED', 4000, 4000, 'restricted:manifest/pos-v5'),
('R1', 'PARTNER', 'source-partner-v7',
 'restricted:raw/partner-v7',
 'FINALIZED', 2000, 2000, 'restricted:manifest/partner-v5');

INSERT INTO dq_run_attempts (
    run_id, attempt_id, attempt_number,
    worker_build, execution_state, started_at, ended_at,
    error_code, diagnostics_ref
) VALUES
('R1','R1-A1',1,'dq-sql-build-v6','FAILED_RETRYABLE',
 TIMESTAMPTZ '2026-12-10 00:01:00+00',
 TIMESTAMPTZ '2026-12-10 00:01:30+00',
 'SQL_TIMEOUT','restricted:attempts/R1-A1'),
('R1','R1-A2',2,'dq-sql-build-v6','SUCCEEDED',
 TIMESTAMPTZ '2026-12-10 00:01:40+00',
 TIMESTAMPTZ '2026-12-10 00:03:30+00',
 NULL,'restricted:attempts/R1-A2');
```

**Không suy từ `attempts=2` rằng có hai data quality runs.** R1 là một logical run; A1 lỗi kỹ thuật, A2 hoàn thành thu thập kết quả theo hợp đồng.

### 12.2. Danh mục bốn rule bắt buộc

```sql
INSERT INTO dq_run_expected_checks (
    run_id, rule_id, rule_version,
    required, applicability_state, applicability_evidence_ref,
    scope_grain, evaluation_mode, metric_name,
    metric_unit, comparator, threshold_value, expected_units
) VALUES
('R1','CRITICAL_CUSTOMER_PRESENT','3.0.0',
 TRUE,'APPLIES','restricted:scope/customer-r1',
 'SOURCE_RECORD_VERSION','FULL_CENSUS',
 'missing_customer_count','RECORDS','EQ',0,12000),
('R1','CURRENCY_CODE_APPROVED','2.0.0',
 TRUE,'APPLIES','restricted:scope/currency-r1',
 'SOURCE_RECORD_VERSION','FULL_CENSUS',
 'invalid_currency_count','RECORDS','EQ',0,12000),
('R1','ACTIVE_ORDER_KEY_UNIQUE','2.3.0',
 TRUE,'APPLIES','restricted:scope/uniqueness-r1',
 'SOURCE_RECORD_VERSION','FULL_CENSUS',
 'duplicate_group_count','GROUPS','EQ',0,12000),
('R1','LEDGER_RECONCILED','1.2.0',
 TRUE,'APPLIES','restricted:scope/ledger-r1',
 'SOURCE_RECORD_VERSION','FULL_CENSUS',
 'absolute_delta_minor','MINOR_UNITS','EQ',0,12000);
```

**Giải thích grain:** `ACTIVE_ORDER_KEY_UNIQUE` đo **số nhóm key trùng**, nhưng `expected_units=12000` nghĩa số **records được scan**. Metric `observed_value=0 GROUPS` phải được tạo từ phép `GROUP BY` đúng namespace/active versions. `LEDGER_RECONCILED` có thể đo theo currency partitions trong hệ thật; ở đây giả định evaluator trả một scalar đã chứng minh kiểm đủ các partition, và trong R1 rule đang pending nên không có scalar.

### 12.3. Evidence artifacts và logical rule results

```sql
INSERT INTO dq_evidence_artifacts (
    run_id, artifact_id, artifact_kind, storage_ref,
    sha256_hex, byte_size, artifact_schema_version,
    sensitivity_class, evidence_state,
    produced_at, retention_until
) VALUES
('R1','customer-list','RECORD_FINDINGS',
 'restricted:evidence/r1/customer',
 repeat('a',64),1024,'finding-v1','RESTRICTED',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:03:00+00',NULL),
('R1','currency-metric','AGGREGATE_METRIC',
 'restricted:evidence/r1/currency',
 repeat('b',64),256,'metric-v1','INTERNAL',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:03:00+00',NULL),
('R1','uniqueness-metric','AGGREGATE_METRIC',
 'restricted:evidence/r1/uniqueness',
 repeat('c',64),256,'metric-v1','INTERNAL',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:03:00+00',NULL),
('R1','ledger-pending','DEPENDENCY_DIAGNOSTIC',
 'restricted:evidence/r1/ledger-pending',
 repeat('d',64),512,'diagnostic-v1','INTERNAL',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:03:00+00',NULL),
('R1','decision-proof','RELEASE_DECISION',
 'restricted:evidence/r1/decision',
 repeat('e',64),512,'decision-v1','INTERNAL',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:04:00+00',NULL);

INSERT INTO dq_run_rule_results (
    run_id, rule_id, rule_version, evaluation_state,
    observed_value, scanned_units, evidence_artifact_id,
    evaluator_build, evaluation_attempt_id, evaluated_at
) VALUES
('R1','CRITICAL_CUSTOMER_PRESENT','3.0.0',
 'MEASURED',2,12000,'customer-list',
 'dq-sql-build-v6','R1-A2',
 TIMESTAMPTZ '2026-12-10 00:02:20+00'),
('R1','CURRENCY_CODE_APPROVED','2.0.0',
 'MEASURED',0,12000,'currency-metric',
 'dq-sql-build-v6','R1-A2',
 TIMESTAMPTZ '2026-12-10 00:02:30+00'),
('R1','ACTIVE_ORDER_KEY_UNIQUE','2.3.0',
 'MEASURED',0,12000,'uniqueness-metric',
 'dq-sql-build-v6','R1-A2',
 TIMESTAMPTZ '2026-12-10 00:02:40+00'),
('R1','LEDGER_RECONCILED','1.2.0',
 'REFERENCE_NOT_READY',NULL,NULL,'ledger-pending',
 'dq-sql-build-v6','R1-A2',
 TIMESTAMPTZ '2026-12-10 00:02:50+00');

INSERT INTO dq_run_record_findings (
    run_id, finding_id, rule_id,
    source_record_version_id, field_path,
    reason_code, evidence_artifact_id, created_at
) VALUES
('R1','F-C-001','CRITICAL_CUSTOMER_PRESENT',
 'restricted:raw-record/order-1001-v1','$.customer_id',
 'MISSING_REQUIRED_CUSTOMER','customer-list',
 TIMESTAMPTZ '2026-12-10 00:02:20+00'),
('R1','F-C-002','CRITICAL_CUSTOMER_PRESENT',
 'restricted:raw-record/order-1002-v1','$.customer_id',
 'MISSING_REQUIRED_CUSTOMER','customer-list',
 TIMESTAMPTZ '2026-12-10 00:02:20+00');
```

**Lưu ý dữ liệu mẫu:** `repeat('a',64)`, `repeat('b',64)`,... là **chuỗi hợp cú pháp hex**, không phải SHA-256 được tính trên artifact thật. `evidence_state='AVAILABLE'` cũng là giả định của fixture. Không dùng những hàng này để chứng minh bằng chứng mật mã ngoài đời.

### 12.4. Decision record của R1

```sql
INSERT INTO dq_run_release_decisions (
    run_id, decision, failed_required_n, unknown_required_n,
    score_pct, decided_at, decision_evidence_artifact_id,
    approval_state, publication_allowed
) VALUES (
    'R1','BLOCKED_MANDATORY',1,1,
    NULL,TIMESTAMPTZ '2026-12-10 00:04:00+00',
    'decision-proof','NOT_REQUESTED',FALSE
);
```

`score_pct=NULL` ở đây vì bài tập chưa khai báo **manifest điểm sáu chiều có đủ nguồn và trọng số**; không tự bịa score. Việc chưa có score không làm mất bằng chứng **gate FAIL** đã đủ chặn. Nếu muốn có score, cần thêm dimension score/evidence và chính sách như mô tả mục 7.

## 13. PostgreSQL: kiểm expected checks bằng LEFT JOIN

Truy vấn quan trọng nhất bắt đầu từ **`dq_run_expected_checks`**, không phải bảng kết quả. Nếu một rule timeout và không ghi row, expected check vẫn phải xuất hiện với outcome **INDETERMINATE**.

### 13.1. View kiểm đủ số đo, phiên bản, phương pháp và artifact

```sql
CREATE VIEW dq_required_rule_evidence_audit AS
SELECT
    r.run_id,
    r.batch_id,
    r.dataset_snapshot_id,
    r.policy_version,
    r.rule_set_version,
    r.run_state,
    e.rule_id,
    e.rule_version AS expected_rule_version,
    e.required,
    e.applicability_state,
    e.evaluation_mode,
    e.scope_grain,
    e.metric_name,
    e.metric_unit,
    e.comparator,
    e.threshold_value,
    e.expected_units,
    m.evaluation_state,
    m.rule_version AS measured_rule_version,
    m.observed_value,
    m.scanned_units,
    m.evidence_artifact_id,
    a.evidence_state,
    a.storage_ref AS evidence_storage_ref,
    a.sha256_hex AS evidence_digest,
    CASE
        WHEN e.applicability_state = 'NOT_APPLICABLE'
         AND NULLIF(BTRIM(e.applicability_evidence_ref),'')
             IS NOT NULL
         AND m.rule_id IS NULL
            THEN 'NOT_APPLICABLE'
        WHEN e.applicability_state <> 'APPLIES'
          OR NULLIF(BTRIM(e.applicability_evidence_ref),'')
             IS NULL
            THEN 'INDETERMINATE'
        WHEN e.evaluation_mode <> 'FULL_CENSUS'
            THEN 'INDETERMINATE'
        WHEN m.rule_id IS NULL
            THEN 'INDETERMINATE'
        WHEN m.evaluation_state IS DISTINCT FROM 'MEASURED'
            THEN 'INDETERMINATE'
        WHEN m.rule_version IS DISTINCT FROM e.rule_version
          OR m.evaluator_build IS DISTINCT FROM r.evaluator_build
            THEN 'INDETERMINATE'
        WHEN m.observed_value IS NULL
          OR m.scanned_units IS NULL
          OR e.expected_units <= 0
          OR m.scanned_units <> e.expected_units
            THEN 'INDETERMINATE'
        WHEN a.artifact_id IS NULL
          OR a.evidence_state <> 'AVAILABLE'
          OR NULLIF(BTRIM(a.storage_ref),'') IS NULL
            THEN 'INDETERMINATE'
        WHEN
            (e.comparator = 'EQ'
                AND m.observed_value = e.threshold_value)
         OR (e.comparator = 'LE'
                AND m.observed_value <= e.threshold_value)
         OR (e.comparator = 'LT'
                AND m.observed_value < e.threshold_value)
         OR (e.comparator = 'GE'
                AND m.observed_value >= e.threshold_value)
         OR (e.comparator = 'GT'
                AND m.observed_value > e.threshold_value)
            THEN 'PASS'
        ELSE 'FAIL'
    END AS derived_outcome
FROM dq_evidence_runs AS r
JOIN dq_run_expected_checks AS e
  ON e.run_id = r.run_id
LEFT JOIN dq_run_rule_results AS m
  ON m.run_id = e.run_id
 AND m.rule_id = e.rule_id
LEFT JOIN dq_evidence_artifacts AS a
  ON a.run_id = m.run_id
 AND a.artifact_id = m.evidence_artifact_id
WHERE e.required;
```

**Kết quả chẩn đoán chỉ đáng tin khi expected manifest được sinh từ chính sách có thẩm quyền.** View không xác minh chữ ký policy/source manifest, kiểm bytes của artifact ngoài storage, hoặc record identity coverage — đây là những dependency của lớp evidence service. `evidence_state='AVAILABLE'` chỉ là metadata, không thay thế digest verification.

**Vì sao kiểm `FULL_CENSUS`?** Fixture dùng các rule tuyệt đối đòi đánh giá toàn tập. Một rule accuracy theo mẫu cần hợp đồng riêng về sampling design, interval/uncertainty và phương pháp suy luận. View thận trọng coi sample là INDETERMINATE cho **hard gates trong bài thực hành**, không có nghĩa mọi kết quả lấy mẫu đều vô giá trị.

### 13.2. Chạy view trên R1

```sql
SELECT
    rule_id,
    expected_units,
    scanned_units,
    observed_value,
    threshold_value,
    evaluation_state,
    evidence_artifact_id,
    derived_outcome
FROM dq_required_rule_evidence_audit
WHERE run_id = 'R1'
ORDER BY rule_id;
```

Kết quả kỳ vọng:

| Rule | Scanned | Observed | Evidence | Outcome |
| --- | ---: | ---: | --- | --- |
| `ACTIVE_ORDER_KEY_UNIQUE` | 12.000 | 0 nhóm trùng | `uniqueness-metric` | PASS |
| `CRITICAL_CUSTOMER_PRESENT` | 12.000 | 2 record thiếu | `customer-list` | **FAIL** |
| `CURRENCY_CODE_APPROVED` | 12.000 | 0 code sai | `currency-metric` | PASS |
| `LEDGER_RECONCILED` | Chưa đo | `NULL` | `ledger-pending` diagnostic | **INDETERMINATE** |

Truy vấn trả **4 hàng expected**, không chỉ 3 hàng có số đo. Diagnostic ledger giúp biết tại sao chưa thể đánh giá, nhưng **không biến reference pending thành PASS**.

### 13.3. Phát hiện expected checks hoàn toàn chưa có result

```sql
SELECT
    e.run_id, e.rule_id, e.rule_version,
    e.scope_grain, e.expected_units
FROM dq_run_expected_checks AS e
LEFT JOIN dq_run_rule_results AS m
  ON m.run_id = e.run_id
 AND m.rule_id = e.rule_id
WHERE e.run_id = 'R1'
  AND e.required
  AND m.rule_id IS NULL
ORDER BY e.rule_id;
```

**Dữ liệu fixture:** không có hàng vì bốn rule đã ghi logical result (một kết quả REFERENCE_NOT_READY). Hãy tạo **một run thử mới** không có kết quả cho một rule: query phải trả về rule bị thiếu, thay vì làm mẫu số giảm.

**Lưu ý:** `m.rule_id IS NULL` chỉ phát hiện **result row missing**. Các trường hợp measurement tồn tại nhưng thiếu artifact, sai rule version hoặc quét thiếu chỉ được phát hiện bởi **view kiểm toàn bộ evidence**.

### 13.4. Tìm rule đã đo nhưng evidence không đầy đủ

```sql
SELECT
    run_id, rule_id, evaluation_state,
    expected_units, scanned_units,
    evidence_artifact_id, evidence_state,
    derived_outcome
FROM dq_required_rule_evidence_audit
WHERE run_id = 'R1'
  AND derived_outcome = 'INDETERMINATE'
ORDER BY rule_id;
```

**Kỳ vọng:** `LEDGER_RECONCILED`. Nếu artifact hết hạn và `evidence_state='EXPIRED'`, kiểm toán hiện tại sẽ thấy vấn đề **bằng chứng không còn truy hồi**; việc này **không tự viết lại** quyết định lịch sử tại thời điểm artifact còn hiệu lực. Cần lưu sự kiện retention/expiry và báo mức khả năng tái hiện theo thời gian.

## 14. PostgreSQL: tổng hợp gate outcome và đối soát nguồn

### 14.1. Đếm expected, PASS, FAIL, unknown và N/A

```sql
SELECT
    run_id,
    COUNT(*) AS expected_required_n,
    COUNT(*) FILTER (
        WHERE derived_outcome = 'PASS'
    ) AS passed_n,
    COUNT(*) FILTER (
        WHERE derived_outcome = 'FAIL'
    ) AS failed_n,
    COUNT(*) FILTER (
        WHERE derived_outcome = 'INDETERMINATE'
    ) AS unknown_n,
    COUNT(*) FILTER (
        WHERE derived_outcome = 'NOT_APPLICABLE'
    ) AS not_applicable_n
FROM dq_required_rule_evidence_audit
WHERE run_id = 'R1'
GROUP BY run_id;
```

**Kỳ vọng R1:** `expected_required_n=4`, `passed_n=2`, `failed_n=1`, `unknown_n=1`, `not_applicable_n=0`.

**Quan trọng:** Một count `failed_n=0` không đủ kết luận đủ chất lượng khi `unknown_n>0` hoặc `expected_required_n=0` do manifest trống. Đếm **trên expected checks**, không đếm findings; có thể một rule FAIL tạo nhiều record findings nhưng chỉ là một gate thất bại.

### 14.2. Đối soát số lượng nguồn theo run

```sql
SELECT
    run_id,
    COUNT(*) AS source_partition_n,
    SUM(expected_records) AS expected_records,
    SUM(captured_records) AS captured_records,
    COUNT(*) FILTER (
        WHERE source_state <> 'FINALIZED'
           OR captured_records IS NULL
           OR captured_records <> expected_records
           OR NULLIF(BTRIM(manifest_evidence_ref),'') IS NULL
    ) AS unready_source_partition_n,
    CASE
        WHEN COUNT(*) = 0 THEN 'NO_SOURCE_MANIFEST'
        WHEN COUNT(*) FILTER (
            WHERE source_state <> 'FINALIZED'
               OR captured_records IS NULL
               OR captured_records <> expected_records
               OR NULLIF(BTRIM(manifest_evidence_ref),'') IS NULL
        ) > 0 THEN 'SOURCE_NOT_RECONCILED'
        ELSE 'SOURCE_RECORD_COUNTS_MATCH'
    END AS source_count_state
FROM dq_run_source_partitions
WHERE run_id = 'R1'
GROUP BY run_id;
```

**Kỳ vọng:** 3 partitions, expected `12.000`, captured `12.000`, unready=0. Điều này chỉ chứng minh **counts match theo metadata được cung cấp**, chưa chứng minh không có **missing+duplicate bù nhau**. Identity coverage, manifest validity và nguồn có thẩm quyền là kiểm tra khác.

### 14.3. Quyết định run theo thứ tự FAIL → UNKNOWN → readiness

Truy vấn sau độc lập với `dq_run_release_decisions` để kiểm chéo **decision đã ghi có phản ánh dữ liệu evidence** hay không:

```sql
WITH target_run AS (
    SELECT *
    FROM dq_evidence_runs
    WHERE run_id = 'R1'
),
rule_counts AS (
    SELECT
        COUNT(*) AS expected_required_n,
        COUNT(*) FILTER (
            WHERE derived_outcome = 'FAIL'
        ) AS failed_n,
        COUNT(*) FILTER (
            WHERE derived_outcome = 'INDETERMINATE'
        ) AS unknown_n
    FROM dq_required_rule_evidence_audit
    WHERE run_id = 'R1'
),
sources AS (
    SELECT
        COUNT(*) AS source_n,
        COUNT(*) FILTER (
            WHERE source_state <> 'FINALIZED'
               OR captured_records IS NULL
               OR captured_records <> expected_records
        ) AS unready_source_n
    FROM dq_run_source_partitions
    WHERE run_id = 'R1'
)
SELECT
    r.run_id, r.dataset_snapshot_id,
    r.policy_version, r.run_state,
    c.expected_required_n, c.failed_n, c.unknown_n,
    s.source_n, s.unready_source_n,
    d.decision AS recorded_decision,
    CASE
        WHEN c.failed_n > 0
            THEN 'BLOCKED_MANDATORY'
        WHEN r.run_state <> 'FINALIZED'
          OR r.source_manifest_state <> 'FINALIZED'
          OR r.policy_state <> 'APPROVED'
          OR r.expected_rule_manifest_state <> 'FINALIZED'
          OR c.expected_required_n = 0
          OR c.unknown_n > 0
          OR s.source_n = 0
          OR s.unready_source_n > 0
            THEN 'INDETERMINATE'
        ELSE 'REQUIRED_GATES_PASSED_PENDING_SCORE_AND_APPROVAL'
    END AS recomputed_gate_decision
FROM target_run AS r
CROSS JOIN rule_counts AS c
CROSS JOIN sources AS s
LEFT JOIN dq_run_release_decisions AS d
  ON d.run_id = r.run_id;
```

**Kỳ vọng R1:** `failed_n=1`, `unknown_n=1`, recorded và recomputed gate decision cùng là `BLOCKED_MANDATORY`.

**Chú ý scope:** Query chỉ đánh giá **rule gates có trong danh mục kỳ vọng, metadata nguồn và policy state**. Nó không tự xác nhận source registry độc lập, chữ ký manifest, toàn bộ dimension score, approval hoặc công bố. Vì vậy nhánh tất cả gates pass cố ý trả **`REQUIRED_GATES_PASSED_PENDING_SCORE_AND_APPROVAL`** chứ **không** trả `ELIGIBLE_TO_PUBLISH`.

### 14.4. Truy vấn phát hiện quyết định không nhất quán

```sql
SELECT
    d.run_id,
    d.decision,
    d.publication_allowed,
    d.failed_required_n,
    d.unknown_required_n
FROM dq_run_release_decisions AS d
WHERE d.run_id = 'R1'
  AND (
      (d.failed_required_n > 0
          AND d.decision <> 'BLOCKED_MANDATORY')
      OR (d.decision <> 'ELIGIBLE_TO_PUBLISH'
          AND d.publication_allowed)
  );
```

**Kỳ vọng fixture:** không có hàng. Query này chỉ phát hiện **một số tự mâu thuẫn trong decision row**, không so được với actual evidence mới nhất; production cần join với recomputed results như mục 14.3, kiểm approvals và đảm bảo decision được ghi **sau khi run, expected manifest và artifacts đã chốt**.

## 15. PostgreSQL: truy vết record lỗi và phân biệt số findings

### 15.1. Từ một rule FAIL tới source record refs

```sql
SELECT
    r.run_id,
    r.batch_id,
    r.dataset_snapshot_id,
    r.source_manifest_id,
    f.finding_id,
    f.rule_id,
    e.rule_version,
    f.source_record_version_id,
    f.field_path,
    f.reason_code,
    a.storage_ref,
    a.sha256_hex AS metadata_digest,
    a.sensitivity_class
FROM dq_evidence_runs AS r
JOIN dq_run_record_findings AS f
  ON f.run_id = r.run_id
JOIN dq_run_expected_checks AS e
  ON e.run_id = f.run_id
 AND e.rule_id = f.rule_id
JOIN dq_evidence_artifacts AS a
  ON a.run_id = f.run_id
 AND a.artifact_id = f.evidence_artifact_id
WHERE r.run_id = 'R1'
  AND f.rule_id = 'CRITICAL_CUSTOMER_PRESENT'
ORDER BY f.finding_id;
```

**Kỳ vọng:** hai dòng `F-C-001`, `F-C-002`, cùng rule nhưng khác `source_record_version_id`. Chỉ trả **restricted refs**, không đưa customer IDs bị lỗi hoặc raw plaintext vào dashboard không phân quyền. Khi cần xác định file/offset của record, phải join qua **raw record envelope/lineage registry** dùng cùng snapshot ID; schema mẫu không giả tạo một source locator không có thật.

### 15.2. Đếm đúng số records bị ảnh hưởng

```sql
SELECT
    run_id,
    rule_id,
    COUNT(*) AS finding_n,
    COUNT(DISTINCT source_record_version_id)
        AS distinct_affected_record_n
FROM dq_run_record_findings
WHERE run_id = 'R1'
GROUP BY run_id, rule_id
ORDER BY rule_id;
```

**Kỳ vọng:** `finding_n=2` và `distinct_affected_record_n=2` với rule customer. Nếu cùng một record thiếu nhiều field và tạo nhiều findings, hai con số sẽ khác. Nếu evaluation attempt A1 timeout, **không tính attempt lỗi vào số record dữ liệu không hợp lệ**.

### 15.3. Các artifact bị mất hoặc không truy hồi theo metadata

```sql
SELECT
    a.run_id,
    a.artifact_id,
    a.artifact_kind,
    a.evidence_state,
    a.retention_until,
    a.storage_ref
FROM dq_evidence_artifacts AS a
WHERE a.run_id = 'R1'
  AND (
      a.evidence_state <> 'AVAILABLE'
      OR a.storage_ref IS NULL
      OR BTRIM(a.storage_ref) = ''
  )
ORDER BY a.artifact_id;
```

**Kỳ vọng fixture:** không có hàng. Nhưng truy vấn này chỉ xem **CSDL metadata**. Để kiểm artifact thật, cần evidence service dưới quyền cho phép **FETCH + digest verify + schema parse + object version verify**, rồi lưu outcome/attestation có audit. Artifact quá hạn retention có thể không còn bytes; không tự coi nó là “đang available” chỉ vì metadata còn.

### 15.4. Phân biệt lỗi source với số attempts

```sql
SELECT
    r.run_id,
    COUNT(*) AS execution_attempt_n,
    COUNT(*) FILTER (
        WHERE a.execution_state = 'SUCCEEDED'
    ) AS succeeded_attempt_n,
    COUNT(*) FILTER (
        WHERE a.execution_state = 'FAILED_RETRYABLE'
    ) AS retryable_failed_attempt_n
FROM dq_evidence_runs AS r
JOIN dq_run_attempts AS a
  ON a.run_id = r.run_id
WHERE r.run_id = 'R1'
GROUP BY r.run_id;
```

**Kỳ vọng:** 2 attempts, 1 success, 1 retryable failed. Rule customer vẫn là **một logical rule FAIL**, với **2 record findings**. Không dùng số attempts làm numerator của bất kỳ chiều chất lượng dữ liệu nguồn nào.

## 16. So sánh hai run: thay dữ liệu khác thay policy

Khi R2 xuất hiện sau khi PARTNER gửi correction và ledger finalized, cần trả lời:

| Yếu tố | R1 | R2 | Ý nghĩa |
| --- | --- | --- | --- |
| Data snapshot | `S1` | `S2` | Source content/versions có thay |
| Rule set | `V3` | `V3` | Phương pháp đánh giá giữ nguyên |
| Policy | `P3` | `P3` | Ngưỡng/điều kiện không đổi |
| Reference snapshot | Ledger pending | Ledger finalized | Dependency khác |
| Customer missing | 2 | 0 | Có thể do correction hợp lệ |
| Ledger outcome | NOT_READY | PASS nếu đầy đủ | Không suy PASS trước khi đo |
| Release decision | BLOCKED | Chỉ ELIGIBLE nếu mọi gate/score/approval đạt | Run mới có audit riêng |

Khi so **R1/S1/V3** với **R3/S1/V4** (dữ liệu giống, rule khác), thay đổi số FAIL có thể do **rule logic mới**, không phải nguồn bị tệ hơn. Nên chạy **shadow evaluation** và lưu cả hai versions.

### 16.1. Query so outcomes giữa hai runs

Truy vấn có thể dùng khi **R2 đã được thêm** theo schema ở mục 10–11:

```sql
SELECT
    COALESCE(a.rule_id, b.rule_id) AS rule_id,
    a.derived_outcome AS r1_outcome,
    a.observed_value AS r1_observed,
    b.derived_outcome AS r2_outcome,
    b.observed_value AS r2_observed,
    a.expected_rule_version AS r1_rule_version,
    b.expected_rule_version AS r2_rule_version
FROM (
    SELECT *
    FROM dq_required_rule_evidence_audit
    WHERE run_id = 'R1'
) AS a
FULL JOIN (
    SELECT *
    FROM dq_required_rule_evidence_audit
    WHERE run_id = 'R2'
) AS b
  ON a.rule_id = b.rule_id
ORDER BY rule_id;
```

**Với fixture hiện tại chỉ có R1**, query trả bốn rule của R1 và các trường R2 là `NULL`; nó **không** chứng minh R2 thiếu rule hay thất bại nếu R2 chưa được khởi tạo. Cần kiểm **sự tồn tại và finalization của R2** trước khi so. Trong so sánh thật, nên join cả `scope_key,policy_version,reference snapshots` để tránh đối chiếu hai metric không cùng nghĩa.

### 16.2. Khi evidence đã hết retention

Nếu raw snapshot S1 đã được xóa đúng quy định nhưng còn aggregate metrics và redacted findings, có thể giải thích **quyết định lịch sử ở mức còn căn cứ**, nhưng không thể hứa **replay bytes chính xác**. Lưu `replay_capability=LIMITED` hoặc trạng thái tương đương, không tự khôi phục từ backups hoặc DLQ trái chính sách.

## 17. Java 17+: kiểm chứng run, rule và artifact có cấu trúc

Ví dụ Java 17 sau minh họa **logic kết luận độc lập với cơ sở dữ liệu**. Nó:

- Nhận **run context**, tập `expectedRules`, từng logical `RuleResult`, artifacts và lịch sử attempts.
- So `observedValue` bằng `BigDecimal`, không dùng `double` cho ranh giới threshold.
- Từ chối xem rule thiếu result/thiếu evidence/sai version/quét thiếu là PASS.
- Kiểm một digest SHA-256 trên **nội dung artifact demo trong bộ nhớ**.
- Tách **execution attempts** khỏi **rule outcomes**; A1 timeout không khiến record dữ liệu trở thành invalid.
- Trả **BLOCKED** khi có gate FAIL, đồng thời giữ danh sách pending.
- Nếu tất cả rule PASS, chỉ trả `GATES_PASSED_PENDING_SCORE_AND_APPROVAL`, **không tự publish**.

**Ranh giới:** Đoạn code có dữ liệu artifacts **giả lập trong RAM** để độc giả có thể chạy mà không cần object store. Trong sản phẩm thật, artifact phải nằm trong kho immutable/versioned có phân quyền; expected digest đến từ hệ thống đáng tin, không tự tạo digest từ cùng bytes rồi tuyên bố authenticity.

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RunEvidenceVerifier {
    enum Applicability {
        APPLIES, NOT_APPLICABLE, UNKNOWN
    }

    enum EvaluationState {
        MEASURED, NOT_EVALUATED, EVALUATION_ERROR,
        REFERENCE_NOT_READY, REVIEW_REQUIRED
    }

    enum Comparator {
        EQ, LE, LT, GE, GT
    }

    enum GateOutcome {
        PASS, FAIL, INDETERMINATE, NOT_APPLICABLE
    }

    record RunContext(
        String runId,
        String datasetSnapshotId,
        String policyVersion,
        String evaluatorBuild,
        Instant asOf,
        boolean runFinalized,
        boolean sourceManifestFinalized,
        boolean ruleManifestFinalized,
        boolean policyApproved,
        long expectedSourceRecords,
        long capturedSourceRecords
    ) {}

    record ExpectedRule(
        String ruleId,
        String ruleVersion,
        boolean required,
        Applicability applicability,
        String applicabilityEvidenceRef,
        String evaluationMode,
        String metricUnit,
        Comparator comparator,
        BigDecimal threshold,
        long expectedUnits
    ) {}

    record RuleResult(
        String ruleId,
        String ruleVersion,
        String evaluatorBuild,
        EvaluationState state,
        BigDecimal observed,
        Long scannedUnits,
        String artifactId,
        String attemptId
    ) {}

    record Attempt(
        String attemptId,
        String executionState
    ) {}

    record EvidenceArtifact(
        String artifactId,
        String storageRef,
        String digestFromTrustedManifest,
        byte[] demoBytes
    ) {
        EvidenceArtifact {
            Objects.requireNonNull(artifactId);
            Objects.requireNonNull(storageRef);
            Objects.requireNonNull(digestFromTrustedManifest);
            Objects.requireNonNull(demoBytes);
            demoBytes = demoBytes.clone();
        }

        @Override
        public byte[] demoBytes() {
            return demoBytes.clone();
        }
    }

    record CheckOutcome(
        String ruleId,
        GateOutcome outcome,
        String reasonCode
    ) {}

    record RunDecision(
        String status,
        int expectedRequiredRules,
        List<String> failedRules,
        List<String> unknownReasons,
        List<String> notApplicableRules,
        List<CheckOutcome> perRule
    ) {}

    static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    static String sha256Hex(byte[] bytes) {
        try {
            MessageDigest digest =
                MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(
                digest.digest(bytes)
            );
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "SHA-256 unavailable", e
            );
        }
    }

    static boolean artifactVerified(
        EvidenceArtifact artifact
    ) {
        if (artifact == null
                || !hasText(artifact.artifactId())
                || !hasText(artifact.storageRef())
                || !artifact.digestFromTrustedManifest().matches(
                    "[0-9a-fA-F]{64}"
                )) {
            return false;
        }
        String recomputed = sha256Hex(
            artifact.demoBytes()
        );
        return recomputed.equalsIgnoreCase(
            artifact.digestFromTrustedManifest()
        );
    }

    static boolean passes(
        BigDecimal observed,
        BigDecimal threshold,
        Comparator comparison
    ) {
        int relation = observed.compareTo(threshold);
        return switch (comparison) {
            case EQ -> relation == 0;
            case LE -> relation <= 0;
            case LT -> relation < 0;
            case GE -> relation >= 0;
            case GT -> relation > 0;
        };
    }

    static CheckOutcome evaluateRule(
        ExpectedRule spec,
        RuleResult result,
        RunContext context,
        Map<String, EvidenceArtifact> artifacts,
        Set<String> successfulAttemptIds
    ) {
        String ruleId = spec.ruleId();
        if (spec.applicability()
                == Applicability.NOT_APPLICABLE) {
            // N/A không phải shortcut khi evaluator timeout.
            boolean validNonApplication =
                hasText(spec.applicabilityEvidenceRef())
                && result == null;
            return validNonApplication
                ? new CheckOutcome(
                    ruleId, GateOutcome.NOT_APPLICABLE,
                    "APPLICABILITY_DOCUMENTED"
                )
                : new CheckOutcome(
                    ruleId, GateOutcome.INDETERMINATE,
                    "INVALID_NOT_APPLICABLE"
                );
        }
        if (spec.applicability() != Applicability.APPLIES
                || !hasText(spec.applicabilityEvidenceRef())
                || !"FULL_CENSUS".equals(spec.evaluationMode())
                || spec.expectedUnits() <= 0
                || spec.threshold() == null
                || spec.comparator() == null
                || !hasText(spec.metricUnit())) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "INVALID_RULE_SCOPE_OR_POLICY"
            );
        }
        if (result == null) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "MISSING_EXPECTED_RULE_RESULT"
            );
        }
        if (result.state() != EvaluationState.MEASURED) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "UNREADY_" + String.valueOf(result.state())
            );
        }
        if (!Objects.equals(
                result.ruleId(), spec.ruleId()
            )
                || !Objects.equals(
                    result.ruleVersion(), spec.ruleVersion()
                )
                || !Objects.equals(
                    result.evaluatorBuild(),
                    context.evaluatorBuild()
                )
                || !successfulAttemptIds.contains(
                    result.attemptId()
                )) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "RESULT_VERSION_OR_ATTEMPT_CONFLICT"
            );
        }
        if (result.observed() == null
                || result.scannedUnits() == null
                || result.scannedUnits() != spec.expectedUnits()
                || !hasText(result.artifactId())
                || !artifactVerified(
                    artifacts.get(result.artifactId())
                )) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "MISSING_COUNT_OR_ARTIFACT_EVIDENCE"
            );
        }
        return passes(
            result.observed(),
            spec.threshold(),
            spec.comparator()
        ) ? new CheckOutcome(
            ruleId, GateOutcome.PASS, "THRESHOLD_MET"
        ) : new CheckOutcome(
            ruleId, GateOutcome.FAIL, "THRESHOLD_VIOLATED"
        );
    }

    static RunDecision evaluateRun(
        RunContext context,
        List<ExpectedRule> expectedRules,
        Map<String, RuleResult> ruleResults,
        Map<String, EvidenceArtifact> artifacts,
        List<Attempt> attempts
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(expectedRules);
        Objects.requireNonNull(ruleResults);
        Objects.requireNonNull(artifacts);
        Objects.requireNonNull(attempts);

        Set<String> successfulAttempts = new HashSet<>();
        Set<String> seenAttemptIds = new HashSet<>();
        List<String> unknown = new ArrayList<>();
        for (Attempt attempt : attempts) {
            if (attempt == null
                    || !hasText(attempt.attemptId())
                    || !seenAttemptIds.add(attempt.attemptId())) {
                unknown.add("INVALID_OR_DUPLICATE_ATTEMPT");
                continue;
            }
            if ("SUCCEEDED".equals(attempt.executionState())) {
                successfulAttempts.add(attempt.attemptId());
            }
        }

        List<String> failed = new ArrayList<>();
        List<String> notApplicable = new ArrayList<>();
        List<CheckOutcome> checks = new ArrayList<>();
        Set<String> expectedIds = new HashSet<>();
        int expectedRequired = 0;

        for (ExpectedRule spec : expectedRules) {
            if (spec == null
                    || !hasText(spec.ruleId())
                    || !expectedIds.add(spec.ruleId())) {
                unknown.add("INVALID_EXPECTED_RULE_MANIFEST");
                continue;
            }
            if (!spec.required()) {
                // Optional warnings được báo ở hệ thống riêng.
                continue;
            }
            expectedRequired++;
            CheckOutcome check = evaluateRule(
                spec, ruleResults.get(spec.ruleId()),
                context, artifacts, successfulAttempts
            );
            checks.add(check);
            switch (check.outcome()) {
                case FAIL -> failed.add(spec.ruleId());
                case INDETERMINATE -> unknown.add(
                    spec.ruleId() + ":" + check.reasonCode()
                );
                case NOT_APPLICABLE ->
                    notApplicable.add(spec.ruleId());
                case PASS -> { /* evidence hợp lệ */ }
            }
        }

        if (expectedRequired == 0) {
            unknown.add("NO_REQUIRED_RULES_IN_MANIFEST");
        }
        for (String resultRule : ruleResults.keySet()) {
            if (!expectedIds.contains(resultRule)) {
                unknown.add(
                    "UNEXPECTED_RESULT:" + resultRule
                );
            }
        }
        if (!context.runFinalized()
                || !context.sourceManifestFinalized()
                || !context.ruleManifestFinalized()
                || !context.policyApproved()
                || !hasText(context.runId())
                || !hasText(context.datasetSnapshotId())
                || !hasText(context.policyVersion())
                || !hasText(context.evaluatorBuild())
                || context.asOf() == null
                || context.expectedSourceRecords() <= 0
                || context.capturedSourceRecords()
                   != context.expectedSourceRecords()) {
            unknown.add("RUN_OR_SOURCE_CONTEXT_NOT_READY");
        }

        // FAIL có quyền ưu tiên về release nhưng vẫn giữ pending.
        String outcome;
        if (!failed.isEmpty()) {
            outcome = "BLOCKED_MANDATORY";
        } else if (!unknown.isEmpty()) {
            outcome = "INDETERMINATE";
        } else {
            outcome =
                "GATES_PASSED_PENDING_SCORE_AND_APPROVAL";
        }

        return new RunDecision(
            outcome, expectedRequired,
            List.copyOf(failed),
            List.copyOf(unknown),
            List.copyOf(notApplicable),
            List.copyOf(checks)
        );
    }

    static EvidenceArtifact demoArtifact(
        String artifactId, String content
    ) {
        byte[] bytes = content.getBytes(
            StandardCharsets.UTF_8
        );
        // Chỉ trong fixture: digest được tính trên payload demo.
        // Production lấy digest kỳ vọng từ manifest đáng tin.
        return new EvidenceArtifact(
            artifactId,
            "restricted:evidence/r1/" + artifactId,
            sha256Hex(bytes),
            bytes
        );
    }

    public static void main(String[] args) {
        RunContext context = new RunContext(
            "R1", "orders-source-s1",
            "ORDERS_RELEASE_POLICY_V3",
            "dq-sql-build-v6",
            Instant.parse("2026-12-10T00:00:00Z"),
            true, true, true, true,
            12000, 12000
        );

        List<ExpectedRule> specs = List.of(
            new ExpectedRule(
                "CRITICAL_CUSTOMER_PRESENT","3.0.0",true,
                Applicability.APPLIES,"restricted:scope/customer",
                "FULL_CENSUS","RECORDS",Comparator.EQ,
                BigDecimal.ZERO,12000
            ),
            new ExpectedRule(
                "CURRENCY_CODE_APPROVED","2.0.0",true,
                Applicability.APPLIES,"restricted:scope/currency",
                "FULL_CENSUS","RECORDS",Comparator.EQ,
                BigDecimal.ZERO,12000
            ),
            new ExpectedRule(
                "ACTIVE_ORDER_KEY_UNIQUE","2.3.0",true,
                Applicability.APPLIES,"restricted:scope/unique",
                "FULL_CENSUS","GROUPS",Comparator.EQ,
                BigDecimal.ZERO,12000
            ),
            new ExpectedRule(
                "LEDGER_RECONCILED","1.2.0",true,
                Applicability.APPLIES,"restricted:scope/ledger",
                "FULL_CENSUS","MINOR_UNITS",Comparator.EQ,
                BigDecimal.ZERO,12000
            )
        );

        Map<String, RuleResult> results = Map.of(
            "CRITICAL_CUSTOMER_PRESENT",
                new RuleResult(
                    "CRITICAL_CUSTOMER_PRESENT","3.0.0",
                    "dq-sql-build-v6",EvaluationState.MEASURED,
                    new BigDecimal("2"),12000L,
                    "customer-list","R1-A2"
                ),
            "CURRENCY_CODE_APPROVED",
                new RuleResult(
                    "CURRENCY_CODE_APPROVED","2.0.0",
                    "dq-sql-build-v6",EvaluationState.MEASURED,
                    BigDecimal.ZERO,12000L,
                    "currency-metric","R1-A2"
                ),
            "ACTIVE_ORDER_KEY_UNIQUE",
                new RuleResult(
                    "ACTIVE_ORDER_KEY_UNIQUE","2.3.0",
                    "dq-sql-build-v6",EvaluationState.MEASURED,
                    BigDecimal.ZERO,12000L,
                    "uniqueness-metric","R1-A2"
                ),
            "LEDGER_RECONCILED",
                new RuleResult(
                    "LEDGER_RECONCILED","1.2.0",
                    "dq-sql-build-v6",
                    EvaluationState.REFERENCE_NOT_READY,
                    null,null,"ledger-pending","R1-A2"
                )
        );

        Map<String, EvidenceArtifact> artifacts = Map.of(
            "customer-list",
                demoArtifact(
                    "customer-list",
                    "2 source record version refs (redacted)"
                ),
            "currency-metric",
                demoArtifact(
                    "currency-metric", "invalid=0,scanned=12000"
                ),
            "uniqueness-metric",
                demoArtifact(
                    "uniqueness-metric", "groups=0,scanned=12000"
                ),
            "ledger-pending",
                demoArtifact(
                    "ledger-pending","LEDGER_NOT_FINALIZED"
                )
        );

        List<Attempt> attempts = List.of(
            new Attempt("R1-A1","FAILED_RETRYABLE"),
            new Attempt("R1-A2","SUCCEEDED")
        );
        RunDecision decision = evaluateRun(
            context, specs, results, artifacts, attempts
        );
        System.out.println(decision.status());
        // BLOCKED_MANDATORY
        System.out.println(decision.failedRules());
        // [CRITICAL_CUSTOMER_PRESENT]
        System.out.println(decision.unknownReasons());
        // [LEDGER_RECONCILED:UNREADY_REFERENCE_NOT_READY]
        System.out.println(
            "required=" + decision.expectedRequiredRules()
        ); // required=4
    }
}
```

### 17.1. Các bất biến Java cố ý bảo vệ

1. **Không có rule result:** `ruleResults.get(ruleId)=null` ⇒ INDETERMINATE.
2. **Sai version/build:** Kết quả không thuộc evaluator đã chốt ⇒ INDETERMINATE.
3. **Result từ attempt thất bại:** Không tự tin kết quả đã hoàn tất ⇒ INDETERMINATE.
4. **Thiếu artifact hoặc digest không khớp:** Không đủ evidence ⇒ INDETERMINATE.
5. **Quét thiếu:** `scannedUnits != expectedUnits` ⇒ không chấp nhận số 0 như PASS.
6. **Một rule FAIL:** Run bị BLOCKED dù có nhiều rule PASS và một rule pending.
7. **N/A không có applicability evidence:** Không biến rule thành không áp dụng.
8. **Rule manifest trống:** Không kết luận “0 failed ⇒ all passed”.
9. **Attempt lỗi không phải source-invalid:** Không cộng attempts vào `failedRules`.
10. **Không tự publish:** Tất cả rules PASS chỉ mới qua lớp gate; còn score/policy/approval và release transaction.

### 17.2. Ranh giới của ví dụ

- `RunContext.expectedSourceRecords=12000` là **metadata đầu vào**, chưa chứng minh 3 nguồn/kỳ đã được ghi đủ; phải đối soát với manifest và record identities ngoài lớp Java.
- `EvidenceArtifact.demoBytes` chứa dữ liệu giả trong bộ nhớ. Production dùng **immutable storage, stream hash bytes, access policy, artifact size/schema/version và expiration**.
- `digestFromTrustedManifest` trong fixture được tính ngay trên payload, nên chỉ chứng minh code SHA-256 hoạt động, **không kiểm chứng provenance/authenticity**. Không tái sử dụng kỹ thuật “self-hash rồi self-verify” làm trust control.
- `RuleResult` mẫu chưa có measurement unit; nó được giả định theo `ExpectedRule.metricUnit`. Production phải ghi unit vào measurement/evidence và kiểm tương thích.
- Không áp dụng sampling uncertainty hay multi-currency ledger reconciliation đầy đủ; những rule đó cần **hợp đồng riêng**.
- Java toy dùng các cấu trúc Map/List trong bộ nhớ, không đồng bộ nhiều worker; production cần database transaction, unique keys, append-only attempts, compare-on-conflict và deterministic serialization.

## 18. Đóng run an toàn và bảo toàn evidence

Một run **không được tự chuyển FINALIZED** ngay khi worker trả exit code 0. Cần một quy trình:

```mermaid
flowchart TD
    A["Freeze source snapshot + approved policy"] --> B["Persist expected checks manifest"]
    B --> C["Create run + attempt IDs"]
    C --> D["Execute rule evaluators"]
    D --> E["Persist artifacts to protected immutable storage"]
    E --> F["Verify bytes, digests, object versions and ACL"]
    F --> G["Persist logical rule results and finding refs"]
    G --> H["LEFT JOIN expected checks with results"]
    H --> I{"Missing/invalid evidence?"}
    I -->|"Có"| J["Record INDETERMINATE reasons"]
    I -->|"Không"| K["Compute PASS/FAIL per rule"]
    J --> L["Compute policy decision with failed + unknown"]
    K --> L
    L --> M["Atomic finalization + audit + outbox"]
    M --> N["Separate approval/publication"]
```

### 18.1. Quy trình đề xuất

1. **Freeze inputs**: source manifest phiên bản đã chốt, object/partition versions, expected record frame, rule/policy/schema/reference versions, cutoff và quyền.
2. **Persist expected check manifest** trước khi chạy, ký hoặc đóng băng theo quản trị. Nếu rule có applicability theo phân vùng, resolve scope có bằng chứng.
3. **Start attempt** theo `run_id+attempt_id`; lỗi kỹ thuật ghi `FAILED_RETRYABLE/PERMANENT` với reason code đã sanitize.
4. **Materialize artifact** vào vùng tạm an toàn, xác nhận content version và digest, hạn chế truy cập PII. Chỉ công bố artifact ref sau khi storage durable.
5. **Insert logical rule result** dùng khóa `(run_id,rule_id,scope_key)`. Nếu retry thấy cùng key, so content fingerprint; nếu khác, mở conflict, không `DO NOTHING` rồi coi thành công.
6. **Reconcile expected vs actual**: missing results, version mismatch, scan coverage, artifact states, N/A evidence, source coverage và batch gates.
7. **Compute decision** theo policy (FAIL/UNKNOWN/score) và tạo decision artifact có reason refs.
8. **Finalize atomically** (cùng DB transaction với decision/outbox nơi có thể) và ghi state/audit; nếu dùng nhiều storage cần outbox/saga/reconciliation.
9. **Publish riêng** chỉ khi đủ approval, release manifest và điều kiện downstream; ghi publication ID/time và lineage.

### 18.2. Không tạo “bằng chứng ma”

Một sự cố:

```text
Artifact upload to object storage: FAIL
SQL metric row: committed
Worker returns SUCCESS
```

Nếu `dq_run_rule_results.evidence_artifact_id` trỏ tới artifact chưa durable, dashboard có thể hiển thị PASS nhưng không còn bằng chứng. Để tránh:

- Materialize artifact **trước** khi ghi pointer kết luận.
- Kiểm object version và digest sau upload; dùng transaction/outbox để liên kết trạng thái.
- Nếu artifact tạm thời không truy hồi, trả `INCOMPLETE_EVIDENCE` và chặn publish, không làm `COALESCE(evidence_ref,'')` rồi bỏ qua.
- Giám sát orphan artifacts và rule results có link nhưng không có object.

### 18.3. Retry và tính nhất quán

```text
Same logical run + same raw/rule/version + same evidence digest
    -> idempotent replay is acceptable.

Same logical key + different observed/evidence payload
    -> CONFLICTING_RESULT: stop, review, new revision/run.

Same data snapshot + new rule/policy version
    -> new evaluation run, not overwrite old evidence.

Corrected source record version / late-arriving partition
    -> new source snapshot and new evaluation run.
```

**Không hứa exactly-once end-to-end nếu chỉ có Kafka offset và PostgreSQL row.** Một mô hình khả thi là **at-least-once processing + idempotent keys + transactional outbox + reconciliation**, với bằng chứng điều gì đã được ghi durable trước khi checkpoint được commit.

### 18.4. Event history cho run và decision

Ngoài status hiện hành, có thể lưu các event:

```json
{
  "run_id": "R1",
  "sequence": 6,
  "event_type": "RUN_FINALIZED",
  "previous_state": "RUNNING",
  "new_state": "FINALIZED",
  "actor_ref": "restricted:service/dq-engine",
  "reason_code": "ALL_EXPECTED_CHECKS_ACCOUNTED_FOR",
  "policy_version": "ORDERS_RELEASE_POLICY_V3",
  "decision": "BLOCKED_MANDATORY",
  "decision_artifact_id": "decision-proof",
  "recorded_at": "2026-12-10T00:04:00Z"
}
```

Ở đây `ALL_EXPECTED_CHECKS_ACCOUNTED_FOR` có nghĩa **mọi rule có một outcome được ghi, kể cả REFERENCE_NOT_READY**, chứ không phải mọi rule PASS. Nếu run còn rule **không có outcome**, finalization policy có thể cấm FINALIZED hoặc cho FINALIZED với `INDETERMINATE` rõ ràng; phải có **hợp đồng trạng thái** nhất quán.

## 19. Bảo mật, quyền truy cập và vòng đời của bằng chứng

### 19.1. Vì sao artifact của record lỗi dễ rò rỉ?

Một artifact có thể chứa dữ liệu **đã bị reject**, thậm chí có tính nhạy cảm cao hơn dữ liệu đã phát hành:

- Mã khách hàng, email, số điện thoại hoặc định danh thanh toán sai chuẩn.
- Các giá trị bất thường chứa token, script, URL nội bộ hoặc payload chưa sanitize.
- Raw event/CSV line làm lộ thông tin không cần thiết cho dashboard.
- Các bản ghi trùng mà việc ghép nhầm có thể để lộ hai hồ sơ riêng biệt.
- Query diagnostics chứa connection strings, SQL parameters hoặc path nội bộ.

**Không sử dụng**:

```text
logger.error("Bad record = " + fullRawPayload);
send_email("DQ FAIL " + fullCustomerEmail);
public_dashboard.attach(rawRejectionList);
```

Thay bằng **mã nguyên nhân và con trỏ có kiểm quyền**:

```json
{
  "run_id": "R1",
  "rule_id": "CRITICAL_CUSTOMER_PRESENT",
  "reason_code": "MISSING_REQUIRED_CUSTOMER",
  "affected_records": 2,
  "evidence_ref": "restricted:evidence/r1/customer",
  "sensitivity": "RESTRICTED",
  "approved_view": "AGGREGATE_ONLY"
}
```

### 19.2. Vai trò và quyền phải tách

| Vai trò | Có thể xem | Không nên mặc định được phép |
| --- | --- | --- |
| Dashboard consumer | Metric tổng, reason code, trạng thái, độ bao phủ | Truy raw PII |
| Data steward | Findings, source lineage, case evidence theo phạm vi | Sửa policy hoặc xóa historical run |
| Producer owner | Bằng chứng lỗi thuộc nguồn mình phụ trách | Truy nguồn của tenant khác |
| Platform operator | Attempt diagnostics đã sanitize, logs kỹ thuật | Đọc raw nhạy cảm nếu không cần |
| Policy approver | Rule/policy versions, scope, risk và quyết định | Tự sửa run metrics sau khi chốt |
| Auditor có thẩm quyền | Evidence/attestation phù hợp mục đích audit | Vượt retention hoặc quyền pháp lý |

Thiết kế evidence service cần **RBAC/ABAC**, audit access, expiring URLs theo quyền, encryption at rest/in transit, phân tách audit duties và tránh export raw vào các hệ thống không có retention tương đương.

### 19.3. Một hash không tự biến dữ liệu thành “ẩn danh”

Hash của email/số căn cước có thể bị đoán lại từ không gian giá trị nhỏ. Nếu cần liên kết record errors giữa runs:

- Ưu tiên **qualified internal record version reference** thuộc vùng giới hạn.
- Nếu cần token hóa, dùng dịch vụ quản lý khóa và quyền phù hợp.
- Không đưa deterministic hash ID nhạy cảm vào dashboard rộng rồi khẳng định đã ẩn danh.

Tương tự, `SHA-256(artifact bytes)` chỉ kiểm tính toàn vẹn bytes so với digest, **không tự chứng minh identity người tạo, thẩm quyền của manifest hay tính chính xác dữ liệu**.

### 19.4. Bằng chứng và retention

| Loại dữ liệu | Có thể cần giữ | Khi hết thời hạn hợp lệ |
| --- | --- | --- |
| Raw/file versions | Để re-evaluate và điều tra | Xóa/ẩn theo retention; không replay từ bytes đã hết |
| Findings có PII | Khi case chưa kết thúc hoặc luật/hợp đồng yêu cầu | Redact/delete theo policy và quyền |
| Metric aggregates không định danh | Báo cáo xu hướng DQ | Giữ theo retention riêng có căn cứ |
| Decision metadata/audit | Chứng minh phiên bản policy và quyết định | Có thể giữ bản redacted theo yêu cầu |
| Attempts/logs | Điều tra hạ tầng, idempotency | Có TTL; sanitize và giới hạn quyền |
| Object-store snapshots/backups/DLQ | Phục hồi trong thời gian được phép | Phải được đưa vào kế hoạch xóa/retention |

**Replay có điều kiện:** Khi artifact raw/reference đã hết hạn hợp lệ, kết quả lịch sử vẫn có thể được giải thích ở mức metadata còn lại, nhưng **không thể xác minh lại mọi bytes**. Cần state `EXPIRED` hoặc `REPLAY_UNAVAILABLE`, không tạo lời hứa replay bất tận.

### 19.5. Chữ ký, digest và chuỗi bằng chứng

Đối với yêu cầu chứng cứ mạnh hơn, có thể ghi:

```text
artifact bytes/version -> SHA-256 digest
artifact metadata + digest -> canonical evidence manifest
manifest digest -> signed attestation by authorized service
run decision -> evidence manifest ID + signing key identity
```

**Bốn lưu ý:**

1. Representation phải **có version và canonicalization**; thứ tự JSON keys, line endings, encoding, compressed/uncompressed bytes có thể làm hash khác.
2. Một chữ ký phải đi cùng **trust store, quyền cấp key, rotation/revocation** và policy ký, không chỉ một chuỗi `signature=...`.
3. Digest đúng của artifact A không chứng minh artifact A được tạo bởi rule B trên snapshot C; cần **liên kết manifest và nguồn**.
4. Không lưu private signing key trong bản ghi evidence hoặc Markdown. Hướng dẫn ở đây mô tả mô hình, không cung cấp khóa thật.

## 20. Chỉ số giám sát chất lượng của hệ thống lưu evidence

Ngoài sáu chiều dữ liệu, chính **hệ thống kiểm tra và lưu bằng chứng** cũng có các chỉ số kiểm soát. Không gộp “độ tin cậy phép kiểm” với “độ tốt của dữ liệu nguồn”.

### 20.1. Các metric đề xuất

| Metric | Công thức/định nghĩa | Diễn giải |
| --- | --- | --- |
| `expected_required_rule_n` | Số rule required trong manifest có hiệu lực | Mẫu số kiểm tra |
| `required_rule_outcome_coverage` | Rules có outcome row / expected required rules | Ghi đủ kết quả, **không** có nghĩa đã kết luận |
| `conclusive_rule_coverage` | PASS+FAIL trên applicable / applicable required | Tỷ lệ có kết luận tin cậy |
| `unready_rule_n` | NOT_EVALUATED, ERROR, REFERENCE_NOT_READY, thiếu evidence | Các lý do chưa đủ căn cứ |
| `failed_mandatory_rule_n` | Số gate required đã FAIL | Bất kỳ fail nào có thể BLOCK |
| `evidence_artifact_metadata_coverage` | Rule results có artifact metadata / measured rules | Không thay bytes verification |
| `artifact_digest_verification_rate` | Artifacts được xác minh digest thật / artifacts phải xác minh | Kiểm chứng nội dung kho |
| `record_finding_locator_coverage` | Findings có source record ref hợp lệ / findings phải truy vết | Khả năng điều tra |
| `source_manifest_reconciliation` | Expected vs captured và source identity coverage | Phát hiện thiếu nguồn |
| `attempt_retry_rate` | Retryable failed attempts / total attempts | Chất lượng vận hành engine |
| `logical_result_conflict_n` | Same logical result key, different content fingerprints | Nondeterminism/idempotency issue |
| `run_finalization_lag` | Finalized_at − started_at | SLA vận hành |
| `evidence_upload_lag` | Artifact durable_at − check completed_at | Phát hiện evidence sink chậm |
| `evidence_ref_unavailable_n` | Refs không truy hồi được theo quyền/retention | Khả năng kiểm toán |
| `policy_version_distribution` | Số runs theo approved policy/rules versions | Tránh so các score khác định nghĩa |
| `backfill_supersession_n` | Runs đã bị thay bởi revision có lý do | Giám sát thay đổi lịch sử |
| `high_score_blocked_run_n` | Điểm cao nhưng hard gate FAIL | Chống nhầm score với release |
| `publication_without_approved_decision_n` | Releases thiếu decision/approval | Sự cố nghiêm trọng |

### 20.2. Một số chỉ số cho R1

```text
Expected required rules: 4
Has logical result row: 4
PASS: 2
FAIL: 1
INDETERMINATE: 1
NOT_APPLICABLE: 0
Execution attempts: 2
Retryable failed attempts: 1
Affected customer source record versions: 2
```

\[
\mathrm{OutcomeRowCoverage}=\frac{4}{4}=100\%,
\quad
\mathrm{ConclusiveRuleCoverage}=\frac{2+1}{4}=75\%.
\]

**Không kết luận batch có “100% chất lượng”** vì outcome coverage 100%. Đây chỉ là **100% rule đã được ghi một kết quả trạng thái**, trong đó có một gate FAIL và một gate không đủ bằng chứng. Decision **BLOCKED**; tỷ lệ **75% conclusive** thể hiện còn dependency.

### 20.3. SQL: giám sát các rule chưa kết luận theo policy/version

```sql
SELECT
    run_id,
    policy_version,
    rule_id,
    expected_rule_version,
    evaluation_state,
    expected_units,
    scanned_units,
    derived_outcome,
    evidence_artifact_id
FROM dq_required_rule_evidence_audit
WHERE derived_outcome = 'INDETERMINATE'
ORDER BY run_id, rule_id;
```

Trên fixture, sẽ có `R1/LEDGER_RECONCILED`. Trong production, lọc theo `run_state`, source owner, deadline và risk tier để không trộn runs đang RUNNING với runs đã chốt.

### 20.4. SQL: kiểm consistency giữa metric quan sát và findings

Với rule được hợp đồng định nghĩa `missing_customer_count` là **số distinct record versions**:

```sql
SELECT
    m.run_id,
    m.rule_id,
    m.observed_value,
    COUNT(DISTINCT f.source_record_version_id)
        AS distinct_record_findings,
    CASE
        WHEN m.observed_value =
             COUNT(DISTINCT f.source_record_version_id)
            THEN 'COUNT_RECONCILED'
        ELSE 'COUNT_EVIDENCE_MISMATCH'
    END AS evidence_count_check
FROM dq_run_rule_results AS m
LEFT JOIN dq_run_record_findings AS f
  ON f.run_id = m.run_id
 AND f.rule_id = m.rule_id
WHERE m.run_id = 'R1'
  AND m.rule_id = 'CRITICAL_CUSTOMER_PRESENT'
GROUP BY
    m.run_id, m.rule_id, m.observed_value;
```

**Kỳ vọng:** `observed_value=2`, `distinct_record_findings=2`, `COUNT_RECONCILED`. Không áp phép kiểm này máy móc lên mọi metric: `duplicate_group_count` đếm **nhóm khóa**, không phải distinct record versions; `absolute_delta_minor` là giá trị tiền tệ, không thể so với số finding rows.

### 20.5. Alert có thể hành động

| Tín hiệu | Người cần xử lý |
| --- | --- |
| Expected rule không có result khi run chốt | DQ orchestrator/policy owner |
| Artifacts thiếu/không xác minh digest được | Evidence storage owner |
| Reference chưa final quá SLA | Reference/source owner |
| Same logical key xuất hiện hai outcomes khác | Evaluator/platform incident |
| Rule version không khớp policy manifest | DQ governance/CI deployment owner |
| Full-census rule quét 11.999/12.000 records | Ingestion/validation, không cho PASS |
| Score cao nhưng critical rule FAIL | Data steward; block publish |
| Evidence chứa PII xuất ra hệ dashboard rộng | Security/privacy incident |
| Policy version bị revoke vẫn đang chạy | Policy owner, kiểm hiệu lực |
| Run FINALIZED nhưng decision artifact thiếu | Run finalizer/transaction owner |
| Nhiều retries sau deploy mới | Platform/release engineering |
| Một nguồn mất cả kỳ nhưng run vẫn PASS | Source manifest integrity incident |

Alert có thể nhóm theo `run_id,rule_id,reason_code,source,cutoff`, nhưng phải giữ mapping tới artifacts/record refs. **Không dùng grouped alert để thay thế bằng chứng chi tiết** khi điều tra.

## 21. Runbook: điều tra một quyết định chất lượng

### 21.1. Bắt đầu từ quyết định, không từ điểm số

Người trực nhận thông báo `R1 BLOCKED_MANDATORY`:

1. Lấy `run_id, decision, policy_version, decision_evidence_artifact_id`.
2. Xác nhận `run_state` và `source_manifest/rule_manifest` đã chốt đúng phiên bản.
3. Truy vấn `dq_required_rule_evidence_audit` để lấy **tất cả rules** chứ không chỉ rules FAIL.
4. Xem `CRITICAL_CUSTOMER_PRESENT FAIL`: threshold 0, observed 2, scanned 12.000, artifact `customer-list`.
5. Truy `dq_run_record_findings` để lấy hai restricted record refs, rồi kiểm raw/source lineage dưới quyền.
6. Xem `LEDGER_RECONCILED REFERENCE_NOT_READY`: dependency/reference version nào chưa available?
7. Kiểm attempts để phân biệt A1 timeout với A2 đánh giá thành công.
8. Quyết định liệu cần **source correction**, **sửa rule**, **đợi reference** hay **xử lý lỗi engine**. Không tự thay outcome để release.

### 21.2. R1 có thể bị chặn bởi nhiều nguyên nhân

```text
Confirmed data defect:
  CRITICAL_CUSTOMER_PRESENT = FAIL
  observed=2, scanned=12000

Unresolved dependency:
  LEDGER_RECONCILED = REFERENCE_NOT_READY
  observed=NULL

Historical execution issue:
  R1-A1 = FAILED_RETRYABLE / SQL_TIMEOUT
  R1-A2 = SUCCEEDED
```

Ba dòng trên không được gộp thành `"pipeline failed"`. Lỗi dữ liệu, dependency và hạ tầng có **owner, SLA, cách khắc phục và ảnh hưởng KPI khác nhau**.

### 21.3. Khi producer sửa hai record

1. Capture **source record versions mới** và link với hai record versions cũ; không overwrite raw S1.
2. Xây **source snapshot S2** đã chốt, kiểm source manifest/partition/count và lineage.
3. Chạy rule set theo approved policy trên **S2** trong **R2**; tạo expected rules manifest R2.
4. Đánh giá lại **tất cả rules có liên quan**, không chỉ customer check. Correction có thể tác động uniqueness, amount và referential integrity.
5. Đợi ledger reference finalized và ghi đúng `reference_snapshot_id`.
6. Đối chiếu R1/R2: source versions, rule versions, metrics, findings và decisions.
7. Nếu đủ mọi gate/score/approval, phát hành **data product version mới**, thông báo downstream nào đã dùng dữ liệu cũ.

**R1 không đổi.** Audit lịch sử vẫn phải nói R1 từng có hai record thiếu customer và ledger chưa sẵn sàng.

### 21.4. Khi rule ban đầu sai, không phải producer

Một rule có thể áp dụng nhầm country/tenant hoặc default parser khác contract. Khi phát hiện:

```text
R1: rule V3 on S1 -> FAIL
R3: corrected rule V4 on S1 -> PASS or different outcome
```

Lưu `R3` mới với `rule_version=V4`, implementation fingerprint và phê duyệt sửa rule. Không sửa `R1` thành PASS hoặc kết luận producer đã sai chỉ vì rule V3 FAIL.

### 21.5. Khi bằng chứng bị xóa đúng retention

Một artifact có thể không còn bytes sau thời hạn lưu hợp lệ. Runbook:

- Xác định `retention policy` và trạng thái `EXPIRED/REDACTED`; không coi lỗi truy cập là bằng chứng hiện tại không tồn tại nếu chỉ thiếu quyền.
- Xác định metadata và aggregate evidence nào còn hợp lệ.
- Báo hạn chế **`REPLAY_UNAVAILABLE/LIMITED`** khi không có raw/reference phiên bản cũ.
- Không phục hồi thông tin đã phải xóa từ backup/DLQ trái chính sách.
- Nếu quyết định còn cần audit sâu, trao đổi với owner/legal/privacy phù hợp mà không tự gia hạn giữ dữ liệu.

## 22. Các sai lầm thường gặp khi lưu bằng chứng theo run

| Sai lầm | Hệ quả | Thiết kế tốt hơn |
| --- | --- | --- |
| Chỉ lưu `run_status=SUCCESS` | Không biết dữ liệu đã đạt hay engine chỉ chạy xong | Tách run state, rule outcome, quality decision, publication |
| Chỉ lưu một `quality_score` | Điểm cao che gate quan trọng hoặc mẫu số thiếu | Metric dimensions + expected rule gates + evidence |
| Dùng `latest` làm data snapshot | Replay có thể dùng nguồn đã thay | Immutable source/file/record versions |
| Không có `source_manifest_id` | Không biết batch phải có bao nhiêu nguồn | Manifest version có thẩm quyền |
| Expected rules lấy từ rows actual | Rule chưa chạy biến mất | Approved expected checks manifest độc lập |
| Không có result ⇒ PASS | Timeout/skip bị coi dữ liệu tốt | INDETERMINATE và alert |
| `COALESCE(NULL,0)` cho count chưa đo | Từ chưa biết thành “0 lỗi” | Phân biệt missing metric và giá trị 0 có chứng cứ |
| Result `MEASURED` ⇒ PASS | Quên so threshold | Dùng comparator/threshold đúng policy |
| So kết quả nhưng không xét `rule_version` | Kết quả từ logic cũ được coi hợp lệ | Policy/rule/evaluator fingerprints |
| `scanned=expected` ⇒ chứng minh đủ nguồn | Missing+duplicate có thể bù nhau | Identity/partition/manifest reconciliation |
| Ghi `sample_errors=0` thành `full_errors=0` | Quá mức khẳng định thống kê | Sampling design + uncertainty hoặc census |
| Một customer có 2 field lỗi ⇒ 2 invalid records | Tỷ lệ lỗi theo record bị thổi phồng | Distinct source record version vs findings |
| Một retry timeout ⇒ một source FAIL | Hạ tầng bị đổ cho producer | Attempt diagnostics riêng |
| Retry lưu lại rule result như phiên mới | Nhân số lỗi và méo KPI | Logical key + compare-on-conflict |
| `ON CONFLICT DO NOTHING` khi evidence khác | Nondeterminism/vi phạm lineage bị che | Ghi conflict, mở incident, tạo revision |
| Bỏ rule `REFERENCE_NOT_READY` khỏi kết luận | Thiếu nguồn chuẩn nhưng vẫn publish | Explicit dependency outcome |
| Đánh `NOT_APPLICABLE` khi job không chạy | Bypass mandatory gate | N/A có scope/version/evidence |
| Hash của payload tự tính và tự so | Không chứng minh integrity so nguồn đã tin | Expected digest từ authenticated source |
| Chỉ giữ object URL | Tệp bị overwrite hoặc xóa, khó kiểm | Immutable version + digest + retention state |
| Digest không nói hash bytes nén hay giải nén | Recheck cho kết quả khác | Artifact representation/schema version |
| Artifact upload thất bại nhưng metric row đã PASS | Không còn chứng cứ xác minh | Durable object + transaction/outbox |
| Log raw payload để dễ debug | Rò PII/tokens | Sanitized reason codes, restricted refs |
| Gộp PASS và N/A thành `OK` | Mất dấu rule không áp dụng | Outcome riêng và applicability evidence |
| Run FINALIZED ⇒ tự PUBLISHED | Bỏ qua policy/approval | Release decision và publication transaction riêng |
| Ghi đè run cũ sau sửa lỗi | Không giải thích được incident lịch sử | Run mới + supersedes + audit |
| Rerun chỉ rule đã FAIL | Sửa nguồn có thể phá rule khác | Re-evaluate affected dependency set/full policy |
| So score runs có weights khác nhau | Nhầm biến động chính sách thành dữ liệu | Version-aware/shadow comparisons |
| Xem metadata `AVAILABLE` như bytes đã được verified | Artifact thực có thể đã mất/thay | Evidence service digest verify |
| Coi hash của PII là ẩn danh | Có thể suy ngược | Access controls, controlled tokenization |
| Giữ raw vô hạn để “có audit” | Không tuân thủ retention, tăng rủi ro | Retention có căn cứ + replay limitation |
| Dashboard tính 100% coverage khi expected 0 | Chia 0 hoặc ngầm bỏ source | N/A/UNKNOWN có chính sách |
| Không giữ trạng thái tại cutoff cũ | Backfill che lỗi timeliness lịch sử | Immutable as-of runs |
| Kết luận từ số row mà không xem grain | Đếm attempts hoặc duplicates thành records | Định danh grain và reconciliation |
| Report `count=0` khi result row không tồn tại | Không phân biệt chưa kiểm và không lỗi | LEFT JOIN expected→actual, preserve NULL |

## 23. Bộ kiểm thử của hệ thống run evidence

Hệ kiểm tra cần bảo vệ **độ đầy đủ của evidence** chứ không chỉ correctness của một phép so threshold.

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | R1 có 4 expected rules, 3 MEASURED và 1 REFERENCE_NOT_READY | 2 PASS, 1 FAIL, 1 INDETERMINATE, decision BLOCKED |
| T02 | Một rule bị bỏ hẳn khỏi bảng results | Expected LEFT JOIN vẫn có rule, outcome INDETERMINATE |
| T03 | Rule thiếu `evidence_artifact_id` | Không thể PASS dù observed=0 |
| T04 | Artifact ref có metadata nhưng object không truy hồi được | Evidence unavailable/INDETERMINATE theo policy |
| T05 | Artifact digest sai khi đọc bytes | Integrity incident, không dùng artifact làm chứng cứ PASS |
| T06 | Artifact `evidence_state=EXPIRED` | Báo replay limitation, không giả vờ vẫn có bytes |
| T07 | Cùng rule có result sai `rule_version` | INDETERMINATE, cảnh báo mismatch |
| T08 | Result có evaluator build khác run | INDETERMINATE hoặc conflict cần điều tra |
| T09 | Rule full census expected 12.000, scanned 11.999 | Không PASS dù observed=0 |
| T10 | Expected 12.000, scanned 12.000 nhưng nguồn có missing+duplicate | Source identity reconciliation bắt lỗi riêng |
| T11 | `observed_value=NULL`, comparator EQ 0 | INDETERMINATE; không dùng COALESCE |
| T12 | `observed=0` có artifact hợp lệ, đúng scope/version/census | PASS cho gate EQ 0, chưa đủ cho toàn run |
| T13 | `observed=2`, threshold EQ 0 | FAIL và chặn mandatory gate |
| T14 | Một FAIL và một rule không chạy | BLOCKED, vẫn giữ pending reasons |
| T15 | Run có 2 attempts, A1 timeout, A2 success | 2 execution attempts, 1 logical result/rule |
| T16 | Same logical key và cùng artifact fingerprint retry | Idempotent, không nhân findings |
| T17 | Same key, observed từ 2 thành 0 trong cùng run đã chốt | CONFLICT, không ghi đè |
| T18 | A2 tự nhận SUCCEEDED nhưng result gắn A1 failed | Không tin result; INDETERMINATE |
| T19 | Run context thiếu snapshot ID | Không kết luận đủ evidence |
| T20 | Source manifest `DRAFT` nhưng rules PASS | INDETERMINATE/NOT_READY |
| T21 | Policy version chưa phê duyệt | Không publish dù score cao |
| T22 | Rule set manifest bị xóa sạch | Không dùng 0 FAIL để kết luận PASS |
| T23 | Rule N/A có scope evidence hợp lệ | Chỉ loại khỏi applicable checks đúng policy |
| T24 | Rule N/A không có applicability evidence | INDETERMINATE |
| T25 | Một file nguồn không có trong manifest do manifest sai | Cross-check source registry phát hiện gap |
| T26 | Source record missing nhưng input/accepted counters trông vẫn khớp | Expected source manifest frame phát hiện thiếu |
| T27 | Một record có nhiều findings | Distinct record count và finding count độc lập |
| T28 | Rule accuracy SRS 200/12.000 có 0 lỗi | Không khẳng định 0 lỗi toàn population |
| T29 | Timeliness kỳ thiếu đã backfill sau deadline | Run cũ giữ late/missing; run mới kiểm lại |
| T30 | Source correction mới cùng business key | New raw record version và run R2 |
| T31 | Rule bug sửa từ V3 sang V4 trên cùng S1 | New run; không sửa R1 |
| T32 | SQL và Java dùng threshold đã làm tròn khác nhau | Test numeric boundary và policy semantics |
| T33 | Score 99,9 nhưng mandatory rule FAIL | BLOCKED_MANDATORY |
| T34 | Gates đều PASS nhưng score dimension thiếu | INDETERMINATE_SCORE theo policy |
| T35 | Gates và score đạt, approval chưa có | Chưa PUBLISHED |
| T36 | Evidence upload thành công nhưng DB insert fail | Orphan artifact reconciliation, retry idempotent |
| T37 | DB result commit nhưng artifact upload fail | Không final/publish với missing artifact |
| T38 | Raw chứa PII và malicious payload | Không log plaintext; evidence service enforce access |
| T39 | Artifact ngoài retention, audit request vẫn đến | Báo hạn chế, không khôi phục trái policy |
| T40 | Có hai conflicting results do parallel workers | Freeze/suppress release, incident, revision mới |
| T41 | Run đã FINALIZED, cố sửa result bằng UPDATE | Quyền/trigger/workflow phải từ chối |
| T42 | Hai policy versions đánh giá cùng snapshot khác outcome | So shadow diff, không kết luận source đột nhiên đổi |
| T43 | `expected_units=0`, source manifest chưa chốt | INDETERMINATE; không tự PASS_EMPTY |
| T44 | Một approved empty batch có 0 expected rows | Quy tắc N/A/empty riêng có evidence |
| T45 | Digest của bytes nén đem so với digest bytes giải nén | Phát hiện representation mismatch |
| T46 | Object version đúng tên nhưng bytes đã đổi | Digest/version control phát hiện integrity issue |
| T47 | Latest state PASS nhưng yêu cầu xem tại cutoff cũ | As-of run R1, không thay bằng run mới |
| T48 | Một rule có nhiều currencies nhưng chỉ kiểm VND | Currency-partition coverage fail/unknown |

### 23.1. Bộ invariant nên kiểm tự động

```text
if mandatory_fail_count > 0:
    release_decision = BLOCKED_MANDATORY

if mandatory_fail_count = 0 and required_rule_unknown_count > 0:
    release_decision = INDETERMINATE

if rule_result_missing and rule_expected:
    result = NOT_EVALUATED / INDETERMINATE

if result_state = MEASURED and no verified evidence:
    result cannot be accepted as PASS

if source_expected_frame is not finalized:
    quality_release cannot be declared complete

if same logical result key and content fingerprints differ:
    raise CONFLICTING_RESULT

if run_id is finalized:
    do not overwrite its raw/rule/decision history

if publication = PUBLISHED:
    require eligible decision, valid approval and recorded lineage
```

Những invariant này là **hợp đồng hành vi**, không phải đoạn code tự chạy. Trong production, cần thể hiện bằng database constraints, service logic, state machine và kiểm thử tích hợp với object storage/queue/identity provider.

### 23.2. Kiểm thử SQL–Java parity

Để hai cách triển khai có kết quả tương đương:

1. Cùng `run_id, dataset_snapshot_id, source manifests, policy version, as_of`.
2. Cùng **expected rule manifest** và applicability evidence, không lấy danh mục từ actual.
3. Cùng rule ID/version, evaluator build contract, method FULL_CENSUS/SAMPLE.
4. Cùng threshold/comparator/unit và xử lý `NULL`/`NOT_APPLICABLE`.
5. Cùng expected/scanned record grain và source coverage frame.
6. Cùng artifact ID/version, digest algorithm, bytes representation/schema.
7. Cùng xử lý execution attempts, successful vs retryable failed.
8. Cùng các outcome chi tiết trước khi so **decision tổng**.
9. So `COUNT(DISTINCT affected records)` với số findings và reason codes.
10. Khi mismatch, mở `EVALUATOR_DISAGREEMENT`; không chọn engine báo ít FAIL hơn rồi công bố.

**Không so fingerprint tự sinh từ chính kết quả giả lập rồi tuyên bố đã kiểm bytes.** Cần nguồn độc lập, quyền và object version để kiểm chứng.

## 24. Bài tập thực hành: đọc, thiết kế và kiểm chứng evidence

### 24.1. Tình huống A — bốn rules của R1

Cho run `R1` của batch 12.000 records:

| Rule | Expected scanned | Actual scanned | Giá trị | Trạng thái |
| --- | ---: | ---: | ---: | --- |
| Customer completeness | 12.000 | 12.000 | 2 missing | MEASURED |
| Currency validity | 12.000 | 12.000 | 0 invalid | MEASURED |
| Active key uniqueness | 12.000 | 12.000 | 0 duplicate groups | MEASURED |
| Ledger reconciliation | 12.000 | Chưa đo | `NULL` | REFERENCE_NOT_READY |

Các rule đều bắt buộc; customer, currency, uniqueness, ledger có threshold `EQ 0`. Có hai attempts (A1 timeout, A2 hoàn tất), source manifest FINALIZED và policy APPROVED.

**Câu hỏi 1–8:**

1. Có bao nhiêu expected required rules, PASS, FAIL và INDETERMINATE?
2. Run có được kết luận `ELIGIBLE_TO_PUBLISH` không? Vì sao?
3. Vì A1 timeout, có nên tăng `invalid_record_count` thêm 1?
4. Nếu A2 hoàn tất và lưu các results, `run_state` có thể là `FINALIZED` dù quality decision BLOCKED không?
5. Nếu rule ledger không có row trong `dq_run_rule_results`, truy vấn nào vẫn hiển thị rule ấy?
6. Nếu ledger `observed=NULL`, có được dùng `COALESCE(NULL,0)` rồi PASS không?
7. Nếu customer có 2 record versions lỗi nhưng cả hai cùng source business key, tỷ lệ **raw record version** invalid tính thế nào? Có thể coi đó là 1 distinct business entity không?
8. Nếu actual scanned customer 11.999 nhưng observed missing=0, gate có PASS không?

### 24.2. Tình huống B — thiết kế run envelope và artifacts

Một batch `payments-20261210` lấy từ hai file raw và một reference snapshot. Yêu cầu audit sau 6 tháng trong phạm vi retention được duyệt.

**Câu hỏi 9–16:**

9. Liệt kê ít nhất 12 trường của run envelope để tái hiện đúng nguồn, rule và quyết định.
10. Đề xuất khóa idempotency cho logical result và cho attempt.
11. Định nghĩa metadata artifact gồm content ref, SHA-256, schema/version, sensitivity và retention.
12. Vì sao `sha256Hex(actualBytes)` rồi lưu làm expected digest không tự chứng minh producer cung cấp đúng dữ liệu?
13. Nếu S3-like object ETag bằng `a1b2...`, có thể mặc định đó là MD5 của bytes không?
14. Nếu artifact chứa số tài khoản, reviewer chỉ có quyền xem dashboard phải thấy gì?
15. Nếu raw đã hết retention đúng chính sách, bạn báo khả năng replay như thế nào?
16. Một quyết định từ run `R1` được thay bởi `R2`; quan hệ cần lưu là gì và thông tin R1 nào không được sửa?

### 24.3. Tình huống C — PostgreSQL

**Câu hỏi 17–24:**

17. Viết query xuất tất cả rule required của R1 kể cả những rule **không có result row**.
18. Viết query tìm rule có `evaluation_state=MEASURED` nhưng thiếu artifact có trạng thái AVAILABLE.
19. Viết query đếm số attempts `FAILED_RETRYABLE` và `SUCCEEDED` theo run.
20. Viết query so `observed_value` của rule customer với số distinct record versions trong bảng findings.
21. Nếu expected rules có 5 hàng nhưng actual results chỉ có 4 hàng PASS, vì sao `COUNT(PASS)=4` không chứng minh complete?
22. Viết query kiểm `source_state='FINALIZED'` và `expected_records=captured_records` cho từng source.
23. Nếu result của rule V2 bị dùng trong run yêu cầu V3, trạng thái phù hợp là gì?
24. Khi R2 đã có, viết query so R1/R2 outcome và rule versions, đồng thời nêu tại sao cần so source snapshot/policy nữa.

### 24.4. Tình huống D — Java và đúng thứ tự commit

Một worker chạy 3 attempts cho cùng rule trên cùng snapshot:

```text
A1: timeout, không có logical measurement
A2: measured value=2, evidence artifact A uploaded
A3: retry after checkpoint failure, measured value=2, artifact A
```

**Câu hỏi 25–30:**

25. Hệ thống cần bao nhiêu attempt records và bao nhiêu logical settled rule results?
26. Nếu A3 trả `observed_value=0` nhưng cùng key/run/rule, xử lý thế nào?
27. Vì sao artifact durable và digest verify cần xong trước khi decision tin result?
28. Nếu commit source offset trước khi persist artifact/result và worker crash, hậu quả gì?
29. Vì sao `BigDecimal.compareTo` phù hợp cho threshold tài chính/rate chính xác hơn so với `double` khi ở biên?
30. Khi mọi gate PASS nhưng policy yêu cầu score và approval, nên dùng state nào thay vì PUBLISHED?

### 24.5. Tình huống E — vận hành và giới hạn của chứng cứ

**Câu hỏi 31–36:**

31. Giải thích khác biệt giữa `OutcomeRowCoverage=100%` và `ConclusiveRuleCoverage=75%` ở R1.
32. Có thể kết luận source completeness toàn batch chỉ từ `SUM(captured)=SUM(expected)` không? Nêu một phản ví dụ.
33. Một rule accuracy kiểm mẫu 200/12.000 records không thấy lỗi; cần thêm evidence nào trước khi dùng để suy luận toàn tập?
34. Một run có score 99,8 nhưng hard gate customer FAIL; quyết định phù hợp?
35. Một artifact đã bị xóa đúng retention; dashboard phải phân biệt lỗi mất bằng chứng do vận hành với việc xóa hợp lệ như thế nào?
36. Xây dựng alert nhóm cho 10.000 findings lỗi cùng một rule và source, nhưng vẫn cho phép data steward truy record-level evidence theo quyền.

## 25. Đáp án định hướng và giải thích

### 25.1. Câu 1–8: trạng thái của R1

1. Có **4 expected required rules**, trong đó **2 PASS**, **1 FAIL** ở customer và **1 INDETERMINATE** ở ledger. Tổng expected không được tính bằng những rule có measurement non-null.
2. Không. Run bị **`BLOCKED_MANDATORY`** vì rule customer yêu cầu `EQ 0` nhưng observed=2; ledger còn chưa có reference. Bản ghi decision phải lưu cả failed và unknown.
3. Không. A1 là **execution attempt timeout**, không có bằng chứng record nguồn sai. Nó được tính vào **execution error/retry metrics**, không phải invalid record count.
4. Có thể. `run_state=FINALIZED` nghĩa đã chốt các trạng thái hiện có của bốn rules; quality decision vẫn là BLOCKED và publication bị cấm. Nếu policy chỉ cho finalize khi mọi rule đo được, có thể dùng trạng thái khác, nhưng phải **nhất quán và không gộp job success với data quality PASS**.
5. Bắt đầu từ `dq_run_expected_checks` rồi `LEFT JOIN dq_run_rule_results` bằng `run_id,rule_id`. `m.rule_id IS NULL` chỉ ra rule chưa có result.
6. Không. `NULL` là **chưa có số đo**, không phải số 0. Cần `REFERENCE_NOT_READY` với dependency/diagnostic evidence.
7. Với metric trên source record versions, nếu có **hai distinct raw record versions lỗi** trên 12.000 versions, tỷ lệ là `2/12000≈0,01667%`. Có thể chỉ là một business entity nếu grain/business key được chứng minh, nhưng **không đổi mẫu số/ngữ nghĩa** mà không có hợp đồng.
8. Không. Nếu policy yêu cầu full census 12.000, `scanned=11999` chưa đủ coverage để khẳng định 0 lỗi toàn tập. Outcome là **INDETERMINATE/INCOMPLETE_EVIDENCE**, không PASS.

### 25.2. Câu 9–16: run envelope, lineage, privacy

9. Các trường tối thiểu có thể gồm `run_id, batch_id, data_product_id, dataset_snapshot_id, source_manifest_id/version, source partition refs/versions, policy_id/version, rule_set_version, evaluator_build, parser/schema_version, reference_snapshot_id, evaluation_scope/grain, evaluation_as_of, started_at, finalized_at, run_state, decision_ref` và `supersedes_run_id` khi có.
10. Logical rule result: `(run_id,rule_id,rule_version,scope_key)`. Execution attempt: `(run_id,attempt_id)` hoặc sequence có unique constraint. Source record locator cũng phải có identity độc lập; không dùng retry number làm business key.
11. Artifact metadata: `artifact_id,run_id,kind,storage_ref,object_version,digest_algorithm,sha256_hex,byte_size,schema_version,produced_at,sensitivity_class,evidence_state,retention_until` và identity của service tạo.
12. Vì **tự tạo expected từ chính actual** chỉ nói artifact khớp chính nó. Nó không chứng minh producer/source manifest có thẩm quyền hoặc artifact đại diện đúng raw snapshot và rule. Expected digest cần chuỗi trust/authority riêng.
13. Không. ETag phụ thuộc object store, multipart upload, encryption và semantics của provider. Cần **digest algorithm/byte representation** theo hợp đồng, không giả định ETag=MD5.
14. Dashboard chỉ nên thấy **aggregate count, rule ID/version, reason code, status, masked/tokenized refs**. Truy raw/tài khoản phải qua evidence service có role/attribute access và audit.
15. Hiển thị `EVIDENCE_EXPIRED` hoặc `REPLAY_LIMITED/UNAVAILABLE` tùy khả năng còn lại. Không cam kết tái dựng raw bytes và không tự khôi phục dữ liệu cần xóa từ backup/DLQ.
16. Lưu `R2.supersedes_run_id='R1'`, source snapshot/policy/rule references, reason và actor của revision. **Không sửa R1**: các findings, rule results, attempts, source/as-of và quyết định lịch sử còn nguyên theo retention hợp lệ.

### 25.3. Câu 17–24: truy vấn PostgreSQL

17. Xem mục 13.3:

```sql
SELECT e.run_id, e.rule_id, e.rule_version,
       m.evaluation_state, m.observed_value
FROM dq_run_expected_checks AS e
LEFT JOIN dq_run_rule_results AS m
  ON m.run_id = e.run_id
 AND m.rule_id = e.rule_id
WHERE e.run_id = 'R1' AND e.required;
```

18. Có thể chọn `MEASURED` rồi `LEFT JOIN` artifact:

```sql
SELECT m.run_id, m.rule_id, m.evidence_artifact_id
FROM dq_run_rule_results AS m
LEFT JOIN dq_evidence_artifacts AS a
  ON a.run_id = m.run_id
 AND a.artifact_id = m.evidence_artifact_id
WHERE m.run_id = 'R1'
  AND m.evaluation_state = 'MEASURED'
  AND (
      a.artifact_id IS NULL
      OR a.evidence_state <> 'AVAILABLE'
  );
```

Truy vấn này kiểm **metadata**, không tự xác nhận object/digest ngoài storage.

19. Xem mục 15.4. `COUNT(*) FILTER(WHERE execution_state='FAILED_RETRYABLE')` và `COUNT(*) FILTER(WHERE execution_state='SUCCEEDED')` nhóm theo `run_id`. R1 có lần lượt 1 và 1.
20. Xem mục 20.4. Cần `COUNT(DISTINCT source_record_version_id)` theo đúng `rule_id` và `run_id`, so với observed rule metric chỉ khi rule contract thật sự đếm distinct records.
21. Vì **rule thứ năm có thể chưa chạy**. Nếu expected=5, 4 PASS và 1 missing thì **coverage 4/5**, run chưa đủ kết luận. Không lấy các rows actual làm expected.
22. Dùng mục 14.2 hoặc:

```sql
SELECT run_id, source_id,
       expected_records, captured_records,
       source_state
FROM dq_run_source_partitions
WHERE run_id = 'R1'
  AND (
      source_state <> 'FINALIZED'
      OR captured_records IS DISTINCT FROM expected_records
  );
```

Fixture trả 0 hàng. Phải đối chiếu thêm source registry/identity, không chỉ counts.

23. **INDETERMINATE/RESULT_VERSION_MISMATCH**; không xem metric V2 như kết quả của V3. Nếu V2 được phê duyệt lại, cần policy/run revision chính thức.
24. Xem mục 16.1. So `rule_id/scope_key,rule_version,observed,outcome` giữa R1/R2. Phải so thêm `source_snapshot_id,policy_version,reference versions,evaluation_mode` để không quy khác biệt cách đo thành thay đổi chất lượng nguồn.

### 25.4. Câu 25–30: retry, artifact và Java

25. **3 attempt records**: A1, A2, A3; **1 logical settled rule result** theo `run+rule+scope` nếu A2/A3 đồng nhất. Trạng thái attempts không phải số findings.
26. Nếu cùng logical key nhưng A3 có observed=0 thay vì 2, phải báo **CONFLICTING_RESULT/NONDETERMINISTIC_EVALUATION**, giữ evidence hai attempts, điều tra input/SQL/time/cutoff và tạo revision khi hợp lệ, **không** dùng `ON CONFLICT DO NOTHING` vô điều kiện hoặc chọn kết quả đẹp hơn.
27. Nếu evidence chưa durable hoặc digest chưa xác minh, decision có thể trỏ tới **artifact ma/bytes sai**. Hoàn tất artifact, xác minh và persist metadata đáng tin trước khi finalizing logical result/decision; multi-store dùng outbox/reconciliation.
28. Worker crash sau commit offset nhưng trước khi lưu evidence có thể khiến message/file không được xử lý lại, mất kết quả hoặc mất source lineage. Cần checkpoint sau durable writes và idempotent retry.
29. `BigDecimal.compareTo` giữ ngữ nghĩa decimal chính xác của tiền/tỷ lệ, tránh nhiều sai số biểu diễn nhị phân của `double` ở ngưỡng `0.1` hay decimal currency. Tuy vậy, vẫn phải thống nhất **scale/rounding/currency unit** trong policy.
30. Dùng `GATES_PASSED_PENDING_SCORE_AND_APPROVAL` hoặc `ELIGIBLE_TECHNICALLY/WAITING_APPROVAL` tùy state model. **Không** dùng `PUBLISHED` nếu chưa có approval và thao tác phát hành.

### 25.5. Câu 31–36: coverage, nguồn, sampling và giám sát

31. `OutcomeRowCoverage=4/4=100%` vì cả bốn expected rules có outcome row. `ConclusiveRuleCoverage=3/4=75%` vì chỉ hai PASS và một FAIL được đo chắc chắn, ledger đang `REFERENCE_NOT_READY`. **Không số nào có nghĩa 100% dữ liệu đúng.**
32. Không. Nếu một raw record thiếu nhưng một record khác được nạp trùng, tổng captured vẫn có thể bằng expected; cần **identity/locator/partition set, source manifest signature và dedup**.
33. Cần `sampling frame, sample selection method/seed, sample size, population size, strata/weights nếu có, failures, reference version` và **confidence bound/uncertainty** đúng thiết kế lấy mẫu. 0/200 không chứng minh 0 lỗi trên 12.000.
34. **BLOCKED_MANDATORY**. Điểm cao là phép tổng hợp có tính bù trừ; mandatory gate trên khách hàng trọng yếu không thể được bù bằng chiều khác.
35. `EXPIRED/REDACTED` đúng policy khác `UNAVAILABLE_CORRUPT/MISSING_OBJECT` do lỗi hệ thống. Cần retention decision/actor/timestamp, object status và audit để phân biệt, đồng thời báo replay limitation.
36. Group incident theo `(source_system,batch_id,rule_id,rule_version,reason_code,window)` với `affected_record_count,findings_count,severity,owner,first/last_seen,evidence_manifest_ref`. Record-level refs ở kho có quyền; reviewer truy đúng scope và được audit. Không gửi 10.000 raw payloads vào alerts.

## 26. Checklist triển khai bằng chứng cho mỗi phiên thực thi

- [ ] Định nghĩa **business batch, source snapshot, evaluation run, execution attempt và publication** là những đối tượng khác nhau.
- [ ] Mỗi run có `run_id, batch_id, data_product_id, dataset_snapshot_id, source_manifest_id, policy/rule_set versions, as_of`.
- [ ] Chốt **expected source/partition/frame** từ hợp đồng có thẩm quyền, không suy từ observed.
- [ ] Chốt **expected rule manifest** độc lập với results, kèm required/applicability và rule versions.
- [ ] Lưu parser/schema/SQL/Java evaluator build fingerprint, reference snapshots và time validity khi áp dụng.
- [ ] Phân biệt `event_at, source_received_at, evaluation_as_of, evaluated_at, recorded_at, published_at`.
- [ ] Mỗi rule result có `metric_name,metric_unit,comparator,threshold,observed,expected_units,scanned_units` phù hợp grain.
- [ ] Full-census zero-error rule phải chứng minh **phạm vi kiểm đầy đủ**; sample không tự chứng minh toàn tập 0 lỗi.
- [ ] Chỉ công nhận PASS khi đủ rule version/build, scope/applicability, comparator và evidence.
- [ ] Tách outcomes `PASS/FAIL/NOT_EVALUATED/EVALUATION_ERROR/REFERENCE_NOT_READY/REVIEW_REQUIRED/NOT_APPLICABLE`.
- [ ] N/A chỉ có hiệu lực khi **có bằng chứng không áp dụng**, không phải job chưa chạy.
- [ ] Nếu một expected result bị thiếu, trả **INDETERMINATE**, không tự lấy 0 FAIL.
- [ ] Nếu đã có mandatory FAIL, **BLOCKED** dù score cao; vẫn lưu các unknown rules.
- [ ] Tách run FINALIZED khỏi quality PASS và PUBLISHED.
- [ ] Mỗi artifact có immutable/content-addressed ref hoặc object version, SHA-256, size, schema version, sensitivity, produced/expiry time.
- [ ] Kiểm bytes/digest với **expected value từ nguồn đáng tin**, không chỉ tự hash rồi tự xác nhận.
- [ ] Định nghĩa artifact representation: encoding, canonicalization, nén/giải nén và hash algorithm.
- [ ] Kiểm evidence links truy hồi được với đúng quyền và kiểm soát PII.
- [ ] Ghi **record/group findings** có rule/record version/field path/reason code; tách affected records và finding count.
- [ ] Không nhân findings vì có nhiều attempts/retries; dedup theo logical key và so content khi conflict.
- [ ] Persist artifact durable trước khi chốt rule result/decision; multi-store có outbox/reconciliation.
- [ ] Không commit checkpoint trước khi required writes đã durable theo contract.
- [ ] Chỉ finalize run sau khi đã account được mọi expected checks với kết quả hoặc reason chưa đủ căn cứ.
- [ ] Lưu decision artifact gồm **blocking rules, unknown rules, scope, source/policy refs và approval state**.
- [ ] Không tự coi `ELIGIBLE_TO_PUBLISH` là đã publish; release cần approval, quyền và lineage.
- [ ] Bảo vệ run/results sau FINALIZED khỏi sửa đè; correction/backfill tạo run/snapshot mới có `supersedes`.
- [ ] Đối soát source expected vs captured và identity coverage, tránh missing+duplicate tự bù.
- [ ] Với sáu chiều chất lượng, lưu score/weights/denominators và metric definitions theo version.
- [ ] Khi tính score, không renormalize bỏ chiều thiếu nếu policy yêu cầu đủ.
- [ ] Giám sát expected-outcome coverage, conclusive coverage, gate FAIL, reference pending, artifacts unavailable và retry conflicts riêng.
- [ ] Giám sát **độ tin cậy evidence system** tách khỏi **chất lượng dữ liệu nguồn**.
- [ ] Không xuất raw payload/PII trong log/DLQ/dashboard rộng; dùng refs và evidence service có audit.
- [ ] Áp retention, privacy deletion và legal controls phù hợp, không cam kết replay khi raw đã hết hạn.
- [ ] Lưu lịch sử tại cutoff cũ dù source đến muộn hoặc policy thay đổi.
- [ ] Kiểm thử các ranh giới PASS/FAIL/UNKNOWN, version mismatch, missing artifact, digest mismatch và idempotent retries.
- [ ] So SQL–Java parity trên **cùng source snapshot và policy**, không chỉ so score hiển thị.
- [ ] Chỉ kết luận hoàn thành kỹ thuật sau **full Markdown/readback** hoặc transaction verification theo workflow; QA chuyên môn tổng hợp là bước riêng.

## 27. Ghi nhớ

**Bằng chứng chất lượng theo phiên thực thi là chuỗi có thể truy vết: nguồn/manifest đã chốt → snapshot → run và attempts → expected rules → measurements/findings → artifacts → quyết định → phát hành và lịch sử sửa đổi.** Một status `SUCCESS` không chứng minh toàn bộ dữ liệu đã đạt; một số `0` không có mẫu số và artifact không chứng minh không có lỗi; một score cao không bù được mandatory gate FAIL.

Trong module **DATA_QUALITY**, hãy lưu **đúng phiên bản dữ liệu và chính sách**, phân biệt **lỗi nguồn với lỗi evaluator**, bảo vệ **danh mục kiểm kỳ vọng và bằng chứng bất biến**, dùng **PostgreSQL để đối soát expected–actual** và **Java để kiểm tra kết quả, phiên bản, digest, threshold**. Bằng chứng chỉ thực sự có ích khi **nguồn và phương pháp rõ, artifact truy hồi được theo quyền/retention, lịch sử run không bị ghi đè và quyết định phát hành luôn giải thích được tại đúng cutoff**.






