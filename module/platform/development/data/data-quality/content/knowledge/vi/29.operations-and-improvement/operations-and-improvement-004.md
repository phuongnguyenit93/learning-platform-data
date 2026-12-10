# Phân biệt lỗi dữ liệu với lỗi hạ tầng thực thi kiểm tra

## 1. Tại sao một phép kiểm tra thất bại chưa chắc dữ liệu đã sai?

Trong **DATA_QUALITY**, ta đo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu bằng data profiling, quy tắc SQL/Java, kiểm soát pipeline và xử lý bản ghi lỗi. Nhưng chính **hệ thống kiểm tra chất lượng** cũng có thể hỏng: cơ sở dữ liệu mất kết nối, Java worker hết bộ nhớ, truy vấn hết thời gian, quyền đọc bảng tham chiếu bị từ chối, hoặc scheduler không khởi chạy job.

Nếu giao diện chỉ hiện một trường `success=false`, đội vận hành dễ rơi vào hai sai lầm đối lập:

1. **False red:** SQL timeout được báo là “100% đơn hàng sai định dạng”; người phụ trách dữ liệu bị yêu cầu sửa các records có thể hoàn toàn hợp lệ.
2. **False green:** query lỗi nhưng framework bắt exception, thay kết quả bằng `0 violations`, rồi báo dữ liệu **PASS** dù thực tế **chưa được đánh giá**.

Giữa hai trường hợp đó còn có trạng thái **nguồn chưa đầy đủ** hoặc **reference chưa sẵn sàng**: evaluator có thể hoạt động bình thường, nhưng phạm vi dữ liệu không đủ để chứng minh một rule đạt. Chính vì vậy, **lỗi dữ liệu**, **lỗi thực thi**, **thiếu phụ thuộc**, **thiếu nguồn**, **chưa đến thời điểm đánh giá** và **không áp dụng** là các trạng thái cần được phân biệt.

### 1.1. Hai câu hỏi độc lập

Trước khi công bố kết quả, hỏi:

- **Câu hỏi thực thi:** Quy tắc có được khởi chạy trên đúng snapshot, với đúng quyền, dependency, kế hoạch và phạm vi dữ liệu; có thực hiện đủ và tạo bằng chứng đáng tin không?
- **Câu hỏi chất lượng:** Trên population **đã thực sự được đánh giá**, có bản ghi hay số đo nào vi phạm predicate kinh doanh không?

Một rule chỉ được kết luận **PASS cho toàn scope** khi có evidence cho cả hai câu. Nhưng một record lỗi đã được xác minh có thể đủ để kết luận **FAIL đối với rule zero-tolerance**, ngay cả khi còn records chưa kiểm; chỉ không được nói rằng mọi record đã được đánh giá.

### 1.2. Ví dụ khởi đầu

Giả sử điều kiện:

```sql
SELECT COUNT(*) AS violation_count
FROM order_events
WHERE amount <= 0;
```

Có ba khả năng hoàn toàn khác nhau:

| Điều quan sát được | Ý nghĩa đúng | Điều **không** được làm |
|---|---|---|
Query chạy xong, quét đủ10/10 expected logical events, tìm một `amount=-5`. | **DATA_FAIL**: có bằng chứng vi phạm rule. | Không đổi thành lỗi SQL chỉ vì job exit nonzero theo quality gate. |
Query bị hủy vì timeout/`SQLSTATE 57014` trước khi trả count đáng tin. | **NOT_EVALUATED_INFRA** hoặc `EXECUTION_ERROR`; chưa biết kết quả rule. | Không đặt violation count bằng0 hoặc1 rồi tuyên bố PASS/FAIL. |
Query chạy xong trên8 events nhưng manifest xác nhận phải có10. | Có thể chứng minh FAIL nếu một lỗi đã thấy; nếu 0 lỗi, chỉ **PARTIAL_UNPROVEN** cho toàn10. | Không công bố `PASS 0/8` như thể đã kiểm đủ10. |

**Đích của bài:** phân loại chính xác **lỗi của dữ liệu** và **lỗi của cơ chế kiểm tra**, làm quality gate **fail-closed về quyết định phát hành** nhưng vẫn chẩn đoán đúng căn nguyên thay vì gọi mọi sự cố là lỗi dữ liệu.

### 1.3. Kết quả học tập

Sau bài học, người học có thể:

1. Xây taxonomy `DATA_FAIL`, `PASS`, `PARTIAL_UNPROVEN`, `NOT_EVALUATED_INFRA`, `NOT_EVALUATED_DEPENDENCY`, `NOT_APPLICABLE` và `SOURCE_INCOMPLETE`.
2. Phân biệt **job status**, **rule execution status**, **quality verdict**, **evidence coverage** và **publication decision**.
3. Phân tích lỗi SQL, Java, HTTP, CDC/manifest và scheduler theo bằng chứng; không suy đoán lỗi dữ liệu từ thông báo runtime.
4. Thiết kế **watchdog độc lập** cho các job không khởi chạy hoặc không xuất kết quả.
5. Thực hành với fixture **20 expected IDs, 18 canonical events, 20 physical receipts, 14 rule evaluations** và đúng năm nhóm trạng thái.
6. Sử dụng PostgreSQL để tính **expected-vs-observed coverage**, tìm vi phạm dữ liệu thực và phân loại rule reports.
7. Xây Java 17 **typed result** không cho exception tự đổi thành PASS/FAIL; giữ count, sample IDs, snapshot, reason và retry metadata.
8. Thiết kế retries/backoff/circuit breaker, idempotent findings, escalation, DLQ và replay không làm thay đổi lịch sử.
9. Vận hành quality gates khi có cả **DATA_FAIL** và **INFRA/DEPENDENCY errors**, với owners, SLOs và incident runbook riêng.
10. Xây post-incident review nhằm cải tiến khả năng quan sát, phục hồi và hạn chế false green/false red.

## 2. Bản đồ lỗi: sai ở đâu, do ai và có thể kết luận gì?

### 2.1. Các tầng từ nguồn đến cổng phát hành

```mermaid
flowchart TD
    A["Nguồn và producer manifest"]
    B["Transport / ingestion / CDC"]
    C["Snapshot & canonicalization"]
    D["Reference & rule configuration"]
    E["SQL/Java rule execution"]
    F["Rule evidence + evaluation state"]
    G["DQ quality verdict"]
    H["Release / quarantine / HOLD"]
    A --> B --> C --> D --> E --> F --> G --> H
    I["Watchdog: expected jobs, heartbeat, outputs"]
    I -. kiểm soát .-> E
    I -. kiểm soát .-> F
```

Một sự cố ở bất kỳ tầng nào có thể khiến bước sau không đủ evidence. Không vì dữ liệu đầu ra thiếu mà tự khẳng định producer hỏng: có thể ingestion parser đã bỏ rows hoặc Java job không chạy. Mỗi layer phải có **telemetry và lineage**.

### 2.2. Bảng phân loại nguyên nhân

| Nhóm | Dấu hiệu và ví dụ | State / owner điển hình |
|---|---|---|
| **Lỗi nội dung dữ liệu** | `customer_id=NULL`, `amount<=0`, key trùng, ref sai khi reference đã sẵn sàng. | `DATA_FAIL`; data producer/steward. |
| **Lỗi sự hiện diện dữ liệu nguồn** | Manifest đáng tin expected10, canonical observed8, thiếu IDs. | `DATA_FAIL_SOURCE_INCOMPLETE` cho source-presence control; producer/ingest. |
| **Lỗi thời gian từ nguồn** | Có hợp đồng cập nhật, latest visible valid event quá SLA. | `DATA_FAIL_TIMELINESS` nếu snapshot/schedule đáng tin; source/ingest. |
| **Hạ tầng chạy SQL/Java** | Timeout, DB unavailable, OOM, worker terminated, pod evicted. | `NOT_EVALUATED_INFRA`; platform/on-call. |
| **Lỗi cấu hình/mã kiểm** | SQL syntax error, rule version sai, thiếu cột do deployment mismatch. | `NOT_EVALUATED_RULE_CONFIG`; DQ engineering. |
| **Quyền hoặc secret** | SQLSTATE42501, token expired, auth denied. | `NOT_EVALUATED_ACCESS`; platform/security/owner. |
| **Dependency dữ liệu chưa final** | Reference snapshot chưa công bố, target control report chưa có. | `NOT_EVALUATED_DEPENDENCY`; upstream data owner/orchestration. |
| **Scheduler/evaluator không chạy** | Không có expected evaluation output, heartbeat mất. | `NOT_EVALUATED_JOB_MISSING`; orchestrator/platform. |
| **Ngoài phạm vi hợp lệ** | Calendar xác nhận nguồn nghỉ, rule không áp dụng cho một data product. | `NOT_APPLICABLE` có approval/evidence. |
| **Chưa đến hạn kiểm** | Window watermark chưa final hoặc due time trong tương lai. | `PENDING_NOT_DUE`; không báo FAIL. |

**Đừng dựa vào một thông báo lỗi duy nhất.** SQLSTATE, exception type, retry history, correlation ID, snapshot status và committed evidence đều cần được liên kết với một `evaluation_run_id`.

### 2.3. Phân biệt nguyên nhân gốc và triệu chứng downstream

Ví dụ SQL `SELECT COUNT(*)` trên bảng source trả8 thay vì10:

- Nếu producer manifest thật chứng minh expected10 và DB snapshot chỉ có8, đó là **source/ingestion completeness failure** cần xác minh nguyên nhân.
- Nếu query bị giới hạn quyền tenant khiến chỉ nhìn thấy8, đó là **access/scope configuration error**; không đủ chứng cứ để nói nguồn thiếu.
- Nếu query bị timeout rồi framework nhận được partial cursor8 rows, đó là **execution failure**, không phải count8 đáng tin.
- Nếu source calendar nói kỳ này **expected8**, không có lỗi source; manifest10 cũ có thể bị sai phiên bản.

**Đo đúng không chỉ là chạy query; phải chứng minh kết quả tương ứng với population và cutoff mà rule tuyên bố.**

### 2.4. Những câu hỏi điều tra trước khi gắn nhãn

1. Có **expected rule invocation** trong registry/orchestrator không?
2. Có `run_id`, `attempt_id`, source snapshot và rule version không?
3. Bước đọc source có commit, count và checksum/evidence đầy đủ không?
4. Query đã **hoàn thành thành công** hay bị hủy/timeout và chỉ trả partial output?
5. Reference, manifest, watermark và schema có sẵn đúng `as_of` không?
6. Những violations nào có **event IDs, values, reason codes** đáng tin?
7. Một lần retry có dùng **cùng input snapshot** hay đọc dữ liệu mới?
8. Nếu không có bản ghi lỗi, đó là do **0 violations thực** hay do evaluator không tạo output?
9. Khi tất cả prerequisites tốt, dữ liệu có thỏa predicate đúng business grain không?
10. Có cần **HOLD phát hành** cho dù chưa đủ căn cứ nói dữ liệu sai không?

## 3. Tách ba trục trạng thái: execution, quality và publication

### 3.1. Không dùng duy nhất `is_success`

Một result contract tối thiểu nên chứa:

```text
execution_state:
  SUCCEEDED | FAILED | NOT_STARTED | CANCELLED

quality_outcome:
  PASS | DATA_FAIL | PARTIAL_UNPROVEN |
  NOT_EVALUATED | NOT_APPLICABLE

root_cause_category:
  DATA | SOURCE_DATA | INFRA | DEPENDENCY |
  ACCESS | RULE_CONFIG | SCHEDULER | NONE | UNKNOWN

publication_state:
  RELEASE | HOLD | QUARANTINE | APPROVED_EXCEPTION
```

**Không phải mọi combination đều hợp lệ.** Ví dụ:

- `execution=SUCCEEDED, quality=DATA_FAIL` là bình thường: rule chạy đúng và **phát hiện lỗi thật**.
- `execution=FAILED, quality=PASS` là bất thường nếu không có một result đã commit/verified từ một attempt khác.
- `execution=SUCCEEDED, quality=PARTIAL_UNPROVEN` là bình thường khi query thành công nhưng expected manifest cho biết source còn thiếu.
- `execution=NOT_STARTED, quality=NOT_EVALUATED` cần watchdog phát hiện.

Một rule level result không được ghi `violation_count=0` khi execution bị lỗi. Sử dụng `NULL/UNKNOWN` có giải thích, không điền default.

### 3.2. Evidence và phạm vi là trục thứ tư

Chỉ có outcome không đủ. Một result cần:

- `expected_n`: số logical records/slots/partitions **đáng lẽ phải có**, nếu xác định được.
- `observed_n`: số logical records có trong snapshot, đã canonicalize.
- `assessed_n`: số records mà rule **thực sự hoàn thành đánh giá**.
- `violation_n`: số violations **đã xác nhận**, có thể không biết nếu job lỗi.
- `not_assessed_n`: các records chưa đánh giá hoặc source-expected chưa tới; không nhập nhằng với `NOT_APPLICABLE`.
- `coverage_source` và `coverage_evaluation` (định nghĩa mẫu số rõ).
- `snapshot_id,as_of,rule_version,attempt_id`.

Một check phát hiện lỗi trên subset có thể **chứng minh FAIL** với rule zero-tolerance nhưng không cho phép báo chính xác **tỷ lệ lỗi toàn population**. Ngược lại, một subset không có lỗi **chỉ chứng minh** “0 lỗi trong phần đã kiểm”.

### 3.3. Vì sao fail-closed không có nghĩa gán DATA_FAIL?

**Fail-closed publication** nghĩa là **không phát hành** khi required checks chưa xác minh, ngay cả khi chưa có lỗi dữ liệu. Điều đó **không có nghĩa** phải gắn dữ liệu là sai.

| Tình huống | Data quality verdict | Release gate |
|---|---|---|
 C01 chạy xong đủ10 rows, thấy2 NULL. | DATA_FAIL | HOLD (nếu CRITICAL). |
 Query timeout, không có committed result. | NOT_EVALUATED_INFRA | HOLD. |
 Reference snapshot chưa sẵn, source event đủ. | NOT_EVALUATED_DEPENDENCY | HOLD nếu required. |
 Đã đánh giá đủ và0 violation, manifest verified. | PASS | Có thể RELEASE nếu mọi gate khác PASS. |
 Rule không áp dụng, exclusion được ký duyệt. | NOT_APPLICABLE | Có thể cho qua theo policy; không biến thành PASS. |
 No job invocation dù lịch yêu cầu. | NOT_EVALUATED_JOB_MISSING | HOLD và alert độc lập. |

### 3.4. Thứ tự chẩn đoán quan trọng

```mermaid
flowchart TD
    A["Expected evaluation registered?"]
    B{"Worker/job started?"}
    C["NOT_EVALUATED_JOB_MISSING"]
    D{"Inputs, access, dependencies ready?"}
    E["NOT_EVALUATED_* + reason"]
    F{"Execution finished and evidence committed?"}
    G["NOT_EVALUATED_INFRA / RULE_CONFIG"]
    H{"Verified violation observed?"}
    I["DATA_FAIL + exact record evidence"]
    J{"Expected population fully assessed?"}
    K["PASS"]
    L["PARTIAL_UNPROVEN"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"Yes"| I
    H -->|"No"| J
    J -->|"Yes"| K
    J -->|"No"| L
```

Sơ đồ là flow mặc định; những **violations đã commit từ phần kiểm trước** vẫn có thể là evidence DATA_FAIL dù một lần retry sau hỏng. Hệ thống phải chọn **quy tắc gắn evidence với attempt/snapshot** và không trộn kết quả của các attempts khác snapshots thành một evaluation giả.

### 3.5. Khi “không có dữ liệu” có thể là ba việc khác nhau

| Nguồn/trạng thái | Kết luận |
|---|---|
 Manifest có thẩm quyền nói `expected=0` cho kỳ hoạt động rỗng. | `NOT_APPLICABLE_EXPECTED_EMPTY` hoặc một PASS riêng cho source-manifest check. |
 Query trả0 nhưng manifest chưa có. | `UNKNOWN_EXPECTED/NOT_EVALUATED`, không suy pass. |
 Manifest expected10, observed0 và full snapshot đã final. | **DATA_FAIL_SOURCE_INCOMPLETE** cho kiểm đủ nguồn; checks phụ thuộc chưa có records để đánh giá. |

Đặc biệt, `COUNT(*)=0` tự nó **không** cho biết nên dùng trạng thái nào.

### 3.6. Trạng thái ở cấp record khác cấp rule và cấp run

Một bản ghi có thể `FAIL_REQUIRED_CUSTOMER` trong khi check job `SUCCEEDED`; toàn run có thể `HOLD` vì vừa có violations, vừa có một reference check `NOT_EVALUATED`. Không được ghi:

```text
run status=FAILED ⇒ all rows are bad
```

Đúng hơn:

```text
run status=COMPLETED_WITH_FINDINGS_AND_BLOCKERS
  rule CUSTOMER_REQUIRED: DATA_FAIL,2 violations
  rule AMOUNT_POSITIVE: PASS,0 violations
  rule CUSTOMER_REFERENCE: NOT_EVALUATED_INFRA
  publication: HOLD
```

Một “run completed” cũng cần định nghĩa rõ: scheduler kết thúc có thể khác việc tất cả **expected rule outputs** đã commit.

## 4. Golden dataset: 20 IDs dự kiến, 14 checks và năm nhóm kết quả

Ta tạo **fixture tổng hợp**, không liên quan dữ liệu thật, để mọi con số trong PostgreSQL, Java, bài tập và đáp án cùng một oracle độc lập. Hai tenants `A` và `B` thuộc source `SYN_ORDERS`, grain **logical order event**. Cả hai dự kiến 10 events trong window một giờ và có producer manifest đáng tin.

```text
source_system       = SYN_ORDERS
business_window     = [2026-12-09T09:00:00Z,
                       2026-12-09T10:00:00Z)
evaluation_as_of    = 2026-12-09T10:10:00Z
source_snapshot     = SYN-SNAPSHOT-20261209-1010
expected_manifest   = SYN-20-EVENTS-FINAL
tenant scopes       = A, B
expected event IDs  = A01..A10, B01..B10
source count        = 2
expected IDs each   = 10
physical receipts   = 20 (18 original + 2 verified retries)
canonical observed  = 18 (A10 + B8)
missing expected    = 2  (B09,B10)
check rules each    = 7
scheduled checks    = 14
freshness max age   = 30 minutes since latest visible valid event
```

**Manifest final** ở đây là giả định đã được xác minh **độc lập** từ nguồn điều phối: A và B mỗi tenant kỳ vọng 10 IDs ở snapshot này. Điều đó **không** bảo đảm pipeline đã nhận đủ; chính việc so manifest với observed chỉ ra B thiếu B09/B10. Không tự làm manifest bằng `SELECT COUNT(*) FROM observed`.

### 4.1. Các bản ghi nguồn hợp lệ/vi phạm

20 IDs **dự kiến**, nhưng chỉ 18 logical events **đã đến**:

| Tenant | Event IDs đã quan sát | Bằng chứng nội dung |
|---|---|---|
| A | A01,A02,A03,A04,A05,A06,A07,A08,A09,A10 | `customer_id=NULL` ở **A03,A08**; `order_no=AO-006` ở **A06,A07**, gây một duplicate group; tất cả `amount>0`. |
| B | B01,B02,B03,B04,B05,B06,B07,B08 | `amount=-5` ở **B04**; các records quan sát đều có `customer_id` và `order_no` phân biệt. |
| B | **B09,B10 không nhận** | Manifest xác nhận expected, nhưng không có canonical receipt tại snapshot. |

Hai verified exact transport redeliveries:

```text
receipt orig|A02 and retry|A02
  → one canonical logical event A02.

receipt orig|B03 and retry|B03
  → one canonical logical event B03.
```

Raw receipts =18 originals+2 verified retries=**20**, không đồng nghĩa 20 business events. Trong snapshot này không có payload conflict; nếu có phải báo `IDENTITY_CONFLICT` và không tự chọn một bản. Tất cả expected event IDs có source/tenant scope rõ và không lấy physical duplicate làm business duplicate.

### 4.2. Event-time và freshness của hai tenants

```text
A latest valid observed event_ts = 09:55
B latest valid observed event_ts = 09:30
as_of                            = 10:10

A event freshness age = 15 minutes → PASS ≤30m
B event freshness age = 40 minutes → DATA_FAIL >30m
```

Rule freshness đo **thời gian kể từ sự kiện hợp lệ mới nhất đã thực sự đến kho**, tức **visible-data liveness**. Không khẳng định rằng event mới nhất **thực sự tồn tại ở producer** cũng là09:30 nếu source còn thiếu events; source manifest cho thấy B09/B10 đang không hiện diện. Một sự kiện có ingestion gần đây nhưng event-time cũ vẫn có thể thất bại freshness.

### 4.3. Bảy checks cho mỗi tenant

| ID | Tên quy tắc | Predicate / prerequisite |
|---|---|---|
| **COV** | `SOURCE_EXPECTED_COVERAGE` | Tất cả expected event IDs có canonical observations ở `as_of`. |
| **REQ** | `CUSTOMER_REQUIRED` | `customer_id IS NOT NULL` trên current observed; cần full source coverage để tuyên bố toàn bộ PASS. |
| **AMT** | `AMOUNT_POSITIVE` | `amount>0`; một event `amount<=0` đủ chứng minh FAIL nếu zero tolerance. |
| **UNIQ** | `ORDER_NUMBER_UNIQUE` | Không có hai independent canonical events cùng `(tenant,order_no)`; để PASS phải đủ expected source. |
| **REF** | `CUSTOMER_REFERENCE_EXISTS` | Reference customer snapshot đã final và lookup thực thi thành công. |
| **FRESH** | `VISIBLE_EVENT_FRESHNESS` | `as_of−MAX(valid event_ts)<=30m` theo policy source liveness. |
| **RECON** | `RECONCILE_CONTROL_TOTAL` | Target control manifest/snapshot sẵn, query đối soát chạy thành công, số liệu khớp. |

Hai checks **AMT** và **REQ** đều có thể tìm lỗi record thật; nhưng khi source chưa đầy đủ, **0 violation ở observed subset** không chứng minh PASS toàn population. Hai checks **REF** và **RECON** cố ý có các lỗi prerequisite/infra để mô phỏng vận hành thực.

### 4.4. External control-plane evidence (không giả là lỗi dữ liệu)

| Tenant / Rule | External evidence | Chẩn đoán |
|---|---|---|
| A / REF | Lookup service trả **HTTP 503**; chưa có reference-join output hợp lệ. | **NOT_EVALUATED_INFRA**, cần platform/reference service investigation. |
| A / RECON | Target control manifest chưa công bố/final tại cutoff. | **NOT_EVALUATED_DEPENDENCY**, chờ target owner; không thể kết luận amount reconciliation FAIL. |
| B / REF | Customer reference snapshot cho tenant B chưa final; chưa bắt đầu lookup. | **NOT_EVALUATED_DEPENDENCY**. |
| B / RECON | SQL check đã khởi chạy nhưng bị statement timeout (**SQLSTATE 57014**) trước commit result. | **NOT_EVALUATED_INFRA**, không dùng partial result. |

Đây là **giả định đầu vào** của fixture, không phải network calls thật. Trong production HTTP 503 còn có thể là một triệu chứng của autoscaling/dependency incidents; phải dùng request IDs/headers/service logs để làm RCA. “Snapshot chưa final” không giống service HTTP503: một bên là **data-readiness dependency**, một bên là **khả năng thực thi lookup**.

### 4.5. Ma trận 14 expected rule evaluations

| Tenant | Rule | Execution | Quality outcome | Bằng chứng |
|---|---|---|---|---|
| A | COV | SUCCEEDED | **PASS** | 10/10 expected IDs present. |
| A | REQ | SUCCEEDED | **DATA_FAIL** | A03,A08 thiếu customer; **2/10**. |
| A | AMT | SUCCEEDED | **PASS** | 0 invalid amount /10. |
| A | UNIQ | SUCCEEDED | **DATA_FAIL** | AO-006 có A06,A07: **1 group,2 affected,1 extra**. |
| A | REF | FAILED | **NOT_EVALUATED_INFRA** | Reference lookup HTTP503. |
| A | FRESH | SUCCEEDED | **PASS** | Latest 09:55, age15m≤30m. |
| A | RECON | NOT_STARTED | **NOT_EVALUATED_DEPENDENCY** | Target manifest not final. |
| B | COV | SUCCEEDED | **DATA_FAIL** | Missing **B09,B10**, presence8/10. |
| B | REQ | SUCCEEDED | **PARTIAL_UNPROVEN** | 0 NULL trong **8 observed**, 2 expected unobserved. |
| B | AMT | SUCCEEDED | **DATA_FAIL** | **B04 amount−5**, 1 confirmed failure /8 observed. |
| B | UNIQ | SUCCEEDED | **PARTIAL_UNPROVEN** | 8 observed order numbers unique, nhưng B09/B10 unknown. |
| B | REF | NOT_STARTED | **NOT_EVALUATED_DEPENDENCY** | Reference snapshot chưa final. |
| B | FRESH | SUCCEEDED | **DATA_FAIL** | Latest visible 09:30; age40m>30m. |
| B | RECON | FAILED | **NOT_EVALUATED_INFRA** | SQLSTATE57014 statement timeout. |

**Hai điểm cần giữ rõ:** B/AMT vẫn **DATA_FAIL** vì B04 là lỗi đã được chứng minh; chưa cần full source để chứng minh rule zero-tolerance bị vi phạm. B/REQ và B/UNIQ chỉ **PARTIAL_UNPROVEN**, vì chưa thấy lỗi trong 8 records không chứng minh 2 records còn thiếu đều hợp lệ và không trùng.

### 4.6. Tổng hợp chính xác theo hai trục

```text
EXPECTED_CHECKS                         = 14
SUCCEEDED_WITH_EVIDENCE                = 10
FAILED_TO_EXECUTE_INFRA                 =  2
BLOCKED_BY_UNREADY_DEPENDENCY           =  2

QUALITY_PASS                            =  3
QUALITY_DATA_FAIL                       =  5
QUALITY_PARTIAL_UNPROVEN                =  2
QUALITY_NOT_EVALUATED_INFRA             =  2
QUALITY_NOT_EVALUATED_DEPENDENCY        =  2

EXPECTED_LOGICAL_EVENT_IDS             = 20
OBSERVED_CANONICAL_LOGICAL_EVENTS      = 18
MISSING_SOURCE_EVENT_IDS               =  2
PHYSICAL_RECEIPTS                      = 20
VERIFIED_EXACT_TRANSPORT_REDELIVERIES  =  2
SOURCE_PRESENCE_COVERAGE               = 18/20 = 90%
RULE_EXECUTION_SUCCESS                 = 10/14 ≈ 71.43%
RULE_PROVEN_PASS_OR_FAIL               =  8/14 ≈ 57.14%
FULL_RULE_PASS                         =  3/14 ≈ 21.43%
```

Các tỷ lệ này có **nghĩa khác nhau**. `10/14` là số checks thực thi xong và tạo evidence, nhưng chỉ8 có outcome PASS hoặc FAIL đối với rule đã xác minh (3 PASS+5 FAIL), còn2 **PARTIAL_UNPROVEN**. `3/14` **không** được gọi “quality score 21,43%” nếu chưa có score policy; đó chỉ là **số check PASS trên số expected checks**.

\[
\begin{aligned}
14 &= 3+5+2+2+2,\\
14 &= 10+2+2,\\
20 &= 18+2
\quad\text{(expected = canonical observed + missing)},\\
20 &= 18+2
\quad\text{(physical receipts = canonical + verified retries)}.
\end{aligned}
\]

**Hai phép `20=18+2` tình cờ có cùng số nhưng hai grain khác nhau**: một “2” là **missing expected B09/B10**, một “2” là **extra transport receipts A02/B03**. Không dùng phép cân bằng raw count20 để tuyên bố expected source20 đã đến đầy đủ.

### 4.7. Quality gate của toàn run

Policy ví dụ:

```text
source manifest and snapshot must be trustworthy
all seven rules per tenant are required and CRITICAL
DATA_FAIL in any rule ⇒ HOLD
PARTIAL_UNPROVEN ⇒ HOLD
NOT_EVALUATED_* ⇒ HOLD
only all verified PASS or approved scoped NOT_APPLICABLE
  ⇒ eligible for RELEASE
```

Golden result **HOLD** bởi:

- **5 proven DATA_FAIL** findings ở các rule runs.
- **2 PARTIAL_UNPROVEN** do B thiếu source events.
- **2 NOT_EVALUATED_INFRA**.
- **2 NOT_EVALUATED_DEPENDENCY**.

Không gọi 4 rules không chạy/không thể chạy là “4 checks dữ liệu sai”. Cần một **data-quality incident** cho lỗi đã chứng minh và **platform/dependency incidents** cho evaluation gaps, gắn cùng run và upstream causal context. Không được tạo 14 alerts trùng chỉ vì runner retry.

### 4.8. Độc lập oracle và các tình huống dễ nhầm

| Câu kiểm | Expected |
|---|---|
| `OR-01` | A có10 expected,10 observed; B10 expected,8 observed. |
| `OR-02` | B missing IDs chính xác **B09,B10**; source coverage90%. |
| `OR-03` | A có **2 required-customer violations** A03,A08. |
| `OR-04` | B có **1 amount violation** B04=−5. |
| `OR-05` | A có **1 duplicate group** AO-006 với A06,A07; không lẫn retry. |
| `OR-06` | A event freshness **15m**, B **40m** tại10:10. |
| `OR-07` | Two HTTP/SQL execution failures: A/REF và B/RECON. |
| `OR-08` | Two data dependency blockers: A/RECON và B/REF. |
| `OR-09` | Two partial/unproven checks: B/REQ và B/UNIQ. |
| `OR-10` | Exactly3 PASS,5 DATA_FAIL,2 PARTIAL,2 INFRA,2 DEP; RELEASE=HOLD. |

**Không lấy output implementation đang được kiểm làm expected.** Khi thay code, chạy assertions theo **tenant+rule+outcome+event IDs/reason codes**. Một hệ thống có thể vẫn báo5 DATA_FAIL nhưng phân sai B/RECON timeout thành DATA_FAIL và bỏ mất B/AMT violation; chỉ kiểm tổng số là chưa đủ.

## 5. PostgreSQL: tách kết quả kiểm dữ liệu khỏi trạng thái thực thi

### 5.1. Hai loại evidence không thể tạo từ một `COUNT(*)`

**Data-plane evidence** gồm source manifest, canonical event IDs, values và timestamp để kiểm rule. **Control-plane evidence** gồm scheduler attempts, HTTP/database errors, dependency readiness, quyền, query plans, retries và job health. Một SQL statement hoàn thành có thể sinh data-plane metrics; nếu chính nó bị timeout và rollback, nó **không thể tự trả một hàng `NOT_EVALUATED_INFRA` từ giữa statement đó**. Scheduler/Java wrapper phải bắt exception và lưu **attempt result** ở kênh bền khác, rồi một bước kết hợp evidence tạo quality verdict.

Trong truy vấn học tập dưới đây:

1. `expected_ids` mô phỏng một source manifest **độc lập** với raw receipts.
2. `originals` cố ý không sinh B09,B10 và cố ý tạo data violations.
3. `raw_receipts` thêm hai exact retries.
4. `identity_profile` và `canonical` phân biệt 20 physical receipts với 18 logical events.
5. `source_stats`, `record_stats`, `duplicate_stats` tính các facts có thể xác minh.
6. `control_evidence` là **dòng sự kiện vận hành giả được cung cấp từ bên ngoài**, không phải lỗi thực sự xảy ra trong PostgreSQL đang chạy.
7. `classified` áp policy để xuất **14 rows**, mỗi row đủ execution + quality + evidence.

Trong production, không giả lập lỗi HTTP/SQL bằng `VALUES`; thay `control_evidence` bằng bảng **signed evaluation attempt logs/control-plane outcomes** có tính toàn vẹn.

### 5.2. Truy vấn PostgreSQL tự chứa

Truy vấn dùng PostgreSQL hỗ trợ `generate_series`, `DISTINCT ON`, `FILTER`, `STRING_AGG` và kiểu `timestamptz`. Nó chỉ dùng CTE/VALUES và SELECT, **không tạo/sửa bảng production**.

```sql
WITH
params AS (
    SELECT
        TIMESTAMPTZ '2026-12-09 09:00:00+00'
            AS window_start,
        TIMESTAMPTZ '2026-12-09 10:00:00+00'
            AS window_end_exclusive,
        TIMESTAMPTZ '2026-12-09 10:10:00+00'
            AS as_of,
        INTERVAL '30 minutes' AS freshness_sla
),
tenant_manifest(tenant_id,expected_n,manifest_state) AS (
    VALUES
      ('A'::text,10,'FINAL'::text),
      ('B'::text,10,'FINAL'::text)
),
expected_ids AS (
    SELECT
      t.tenant_id,
      t.tenant_id||LPAD(seq.n::text,2,'0') AS event_id,
      seq.n AS ordinal_n
    FROM tenant_manifest AS t
    CROSS JOIN LATERAL generate_series(
      1,t.expected_n
    ) AS seq(n)
),
originals AS (
    SELECT
      x.tenant_id,x.event_id,
      'v1'::text AS event_version,
      CASE
        WHEN x.tenant_id='A' AND x.ordinal_n=10
          THEN TIMESTAMPTZ '2026-12-09 09:55:00+00'
        WHEN x.tenant_id='B' AND x.ordinal_n=8
          THEN TIMESTAMPTZ '2026-12-09 09:30:00+00'
        WHEN x.tenant_id='A'
          THEN p.window_start+
               x.ordinal_n*INTERVAL '5 minutes'
        ELSE p.window_start+
             x.ordinal_n*INTERVAL '3 minutes'
      END AS event_ts,
      CASE
        WHEN x.tenant_id='A'
         AND x.ordinal_n IN (3,8)
        THEN NULL::text
        ELSE x.tenant_id||'C-'||
             LPAD(x.ordinal_n::text,2,'0')
      END AS customer_id,
      CASE
        WHEN x.tenant_id='A'
         AND x.ordinal_n IN (6,7)
        THEN 'AO-006'
        ELSE x.tenant_id||'O-'||
             LPAD(x.ordinal_n::text,2,'0')
      END AS order_no,
      CASE
        WHEN x.tenant_id='B'
         AND x.ordinal_n=4
        THEN -5::numeric
        ELSE (100+10*x.ordinal_n)::numeric
      END AS amount
    FROM expected_ids AS x
    CROSS JOIN params AS p
    WHERE x.tenant_id='A'
       OR (x.tenant_id='B' AND x.ordinal_n<=8)
),
receipts_base AS (
    SELECT
      'orig|'||o.event_id AS receipt_id,
      o.tenant_id,o.event_id,o.event_version,
      o.event_ts,o.customer_id,o.order_no,o.amount,
      o.event_ts+INTERVAL '2 minutes' AS ingested_at
    FROM originals AS o
),
raw_receipts AS (
    SELECT * FROM receipts_base
    UNION ALL
    SELECT
      'retry|'||r.event_id,
      r.tenant_id,r.event_id,r.event_version,
      r.event_ts,r.customer_id,r.order_no,r.amount,
      r.ingested_at+INTERVAL '1 minute'
    FROM receipts_base AS r
    WHERE r.event_id IN ('A02','B03')
),
visible_receipts AS (
    SELECT r.*
    FROM raw_receipts AS r
    CROSS JOIN params AS p
    WHERE r.ingested_at<=p.as_of
),
identity_profile AS (
    SELECT
      tenant_id,event_id,event_version,
      COUNT(*)::bigint AS physical_n,
      COUNT(DISTINCT ROW(
        event_ts,customer_id,order_no,amount
      ))::bigint AS payload_variants
    FROM visible_receipts
    GROUP BY tenant_id,event_id,event_version
),
canonical AS (
    SELECT DISTINCT ON (
      r.tenant_id,r.event_id,r.event_version
    )
      r.*
    FROM visible_receipts AS r
    JOIN identity_profile AS i
      ON i.tenant_id=r.tenant_id
     AND i.event_id=r.event_id
     AND i.event_version=r.event_version
    WHERE i.payload_variants=1
    ORDER BY
      r.tenant_id,r.event_id,r.event_version,
      r.ingested_at,r.receipt_id
),
source_stats AS (
    SELECT
      m.tenant_id,m.expected_n,
      COUNT(c.event_id)::bigint AS observed_n,
      STRING_AGG(
        e.event_id,',' ORDER BY e.event_id
      ) FILTER (WHERE c.event_id IS NULL)
        AS missing_event_ids
    FROM tenant_manifest AS m
    JOIN expected_ids AS e
      ON e.tenant_id=m.tenant_id
    LEFT JOIN canonical AS c
      ON c.tenant_id=e.tenant_id
     AND c.event_id=e.event_id
    GROUP BY m.tenant_id,m.expected_n
),
record_stats AS (
    SELECT
      tenant_id,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS required_fail_n,
      STRING_AGG(
        event_id,',' ORDER BY event_id
      ) FILTER (WHERE customer_id IS NULL)
        AS required_fail_ids,
      COUNT(*) FILTER (
        WHERE amount<=0 OR amount IS NULL
      )::bigint AS amount_fail_n,
      STRING_AGG(
        event_id,',' ORDER BY event_id
      ) FILTER (WHERE amount<=0 OR amount IS NULL)
        AS amount_fail_ids,
      MAX(event_ts) AS latest_event_ts
    FROM canonical
    GROUP BY tenant_id
),
key_groups AS (
    SELECT
      tenant_id,order_no,
      COUNT(*)::bigint AS member_n,
      STRING_AGG(
        event_id,',' ORDER BY event_id
      ) AS member_ids
    FROM canonical
    GROUP BY tenant_id,order_no
),
duplicate_stats AS (
    SELECT
      tenant_id,
      COUNT(*) FILTER (
        WHERE member_n>1
      )::bigint AS duplicate_groups_n,
      COALESCE(SUM(member_n-1) FILTER (
        WHERE member_n>1
      ),0::numeric) AS extra_occurrences_n,
      STRING_AGG(
        order_no||'['||member_ids||']',
        ';' ORDER BY order_no
      ) FILTER (WHERE member_n>1) AS duplicate_members
    FROM key_groups
    GROUP BY tenant_id
),
data_facts AS (
    SELECT
      s.tenant_id,s.expected_n,s.observed_n,
      s.missing_event_ids,
      s.expected_n-s.observed_n AS missing_n,
      COALESCE(r.required_fail_n,0) AS required_fail_n,
      r.required_fail_ids,
      COALESCE(r.amount_fail_n,0) AS amount_fail_n,
      r.amount_fail_ids,
      COALESCE(d.duplicate_groups_n,0)
        AS duplicate_groups_n,
      COALESCE(d.extra_occurrences_n,0)
        AS extra_occurrences_n,
      d.duplicate_members,
      r.latest_event_ts,
      p.as_of-r.latest_event_ts AS event_age
    FROM source_stats AS s
    CROSS JOIN params AS p
    LEFT JOIN record_stats AS r
      ON r.tenant_id=s.tenant_id
    LEFT JOIN duplicate_stats AS d
      ON d.tenant_id=s.tenant_id
),
rule_catalog(rule_id) AS (
    VALUES
      ('COV'::text),('REQ'),('AMT'),('UNIQ'),
      ('REF'),('FRESH'),('RECON')
),
control_evidence(
    tenant_id,rule_id,control_state,reason_code
) AS (
    VALUES
      ('A'::text,'REF'::text,
       'EXECUTION_FAILURE'::text,'HTTP_503'::text),
      ('A','RECON',
       'DEPENDENCY_NOT_READY','TARGET_MANIFEST_NOT_FINAL'),
      ('B','REF',
       'DEPENDENCY_NOT_READY','CUSTOMER_REFERENCE_NOT_FINAL'),
      ('B','RECON',
       'EXECUTION_FAILURE','SQLSTATE_57014_TIMEOUT')
),
scheduled_checks AS (
    SELECT
      f.*,c.rule_id,
      ext.control_state,ext.reason_code
    FROM data_facts AS f
    CROSS JOIN rule_catalog AS c
    LEFT JOIN control_evidence AS ext
      ON ext.tenant_id=f.tenant_id
     AND ext.rule_id=c.rule_id
),
classified AS (
    SELECT
      q.*,
      CASE
        WHEN q.control_state='EXECUTION_FAILURE'
          THEN 'NOT_EVALUATED_INFRA'
        WHEN q.control_state='DEPENDENCY_NOT_READY'
          THEN 'NOT_EVALUATED_DEPENDENCY'
        WHEN q.rule_id='COV' THEN
          CASE WHEN q.missing_n>0
            THEN 'DATA_FAIL' ELSE 'PASS' END
        WHEN q.rule_id='REQ' THEN
          CASE WHEN q.required_fail_n>0
            THEN 'DATA_FAIL'
            WHEN q.missing_n>0
            THEN 'PARTIAL_UNPROVEN'
            ELSE 'PASS' END
        WHEN q.rule_id='AMT' THEN
          CASE WHEN q.amount_fail_n>0
            THEN 'DATA_FAIL'
            WHEN q.missing_n>0
            THEN 'PARTIAL_UNPROVEN'
            ELSE 'PASS' END
        WHEN q.rule_id='UNIQ' THEN
          CASE WHEN q.duplicate_groups_n>0
            THEN 'DATA_FAIL'
            WHEN q.missing_n>0
            THEN 'PARTIAL_UNPROVEN'
            ELSE 'PASS' END
        WHEN q.rule_id='FRESH' THEN
          CASE
            WHEN q.latest_event_ts IS NULL
              THEN 'DATA_FAIL'
            WHEN q.event_age>p.freshness_sla
              THEN 'DATA_FAIL'
            ELSE 'PASS' END
        ELSE 'NOT_EVALUATED_RULE_CONFIG'
      END AS quality_outcome
    FROM scheduled_checks AS q
    CROSS JOIN params AS p
)
SELECT
    tenant_id,rule_id,
    CASE
      WHEN quality_outcome='NOT_EVALUATED_INFRA'
        THEN 'FAILED'
      WHEN quality_outcome='NOT_EVALUATED_DEPENDENCY'
        THEN 'NOT_STARTED'
      ELSE 'SUCCEEDED'
    END AS execution_state,
    quality_outcome,
    expected_n,observed_n,missing_n,
    CASE rule_id
      WHEN 'COV' THEN missing_n
      WHEN 'REQ' THEN required_fail_n
      WHEN 'AMT' THEN amount_fail_n
      WHEN 'UNIQ' THEN extra_occurrences_n
      WHEN 'FRESH' THEN
        CASE WHEN quality_outcome='DATA_FAIL'
          THEN 1 ELSE 0 END
      ELSE NULL::numeric
    END AS confirmed_violations,
    CASE rule_id
      WHEN 'COV' THEN missing_event_ids
      WHEN 'REQ' THEN required_fail_ids
      WHEN 'AMT' THEN amount_fail_ids
      WHEN 'UNIQ' THEN duplicate_members
      WHEN 'FRESH' THEN
        latest_event_ts::text
      ELSE reason_code
    END AS evidence_or_reason,
    event_age
FROM classified
ORDER BY tenant_id,
  CASE rule_id
    WHEN 'COV' THEN 1
    WHEN 'REQ' THEN 2
    WHEN 'AMT' THEN 3
    WHEN 'UNIQ' THEN 4
    WHEN 'REF' THEN 5
    WHEN 'FRESH' THEN 6
    WHEN 'RECON' THEN 7
  END;
```

### 5.3. Các điểm SQL cần đọc kỹ

**Nguồn expected là CTE riêng:** `expected_ids` tạo 10 IDs/tenant theo manifest. `originals` cố ý không sinh B09/B10; nếu tạo expected từ `originals`, không còn cách nào phát hiện hai IDs thiếu.

**Physical vs canonical:** `raw_receipts` tạo 20 physical rows. `identity_profile` thấy hai source event versions có `physical_n=2`, payload identical; `canonical` giữ 18 event rows. `ingested_at` khác nhau nhưng không nằm trong typed payload equality, vì receipt delivery time **không** phải event content.

**SQL chống missing:** `source_stats` dùng `LEFT JOIN expected_ids→canonical`, nên B09/B10 vẫn nằm trong output missing IDs. Nếu dùng inner join, những rows chưa đến biến mất và B có thể bị coi là đủ.

**Khi query abort:** Query này chỉ thực thi thành công vì `control_evidence` được **seed như dữ liệu**. Trong hệ thống thật, chính SQL statement bị cancel không tự hoàn thành CTE để trả `quality_outcome`. Hãy ghi error event ở **separate durable controller transaction**, rồi classify thông qua registry/attempt logs.

**B/AMT vẫn DATA_FAIL dù source thiếu:** đã có B04 amount−5, đủ chứng minh zero-tolerance predicate sai. Nhưng không nói “tổng thể đúng1 lỗi /10” vì B09/B10 có thể chứa thêm lỗi.

**B/REQ và B/UNIQ PARTIAL:** cả hai queries chạy thành công, 0 observed violations/8 records, nhưng **không được nâng thành PASS** khi source manifest expected10.

**Missing keys, invalid event time và identity conflict:** fixture không có, nhưng production cần kiểm trước. Nếu `event_id` hay `event_ts` không đáng tin, source coverage và freshness có thể phải ghi `NOT_EVALUATED_IDENTITY_OR_TIME`; không âm thầm bỏ rows khỏi join.

### 5.4. Expected output của 14 checks

| Tenant | Rule | Execution | Outcome | `confirmed_violations` | Evidence/Reason |
|---|---|---|---|---:|---|
| A | COV | SUCCEEDED | PASS | 0 | Missing IDs NULL. |
| A | REQ | SUCCEEDED | DATA_FAIL | 2 | A03,A08. |
| A | AMT | SUCCEEDED | PASS | 0 | None. |
| A | UNIQ | SUCCEEDED | DATA_FAIL | 1 | AO-006[A06,A07]. |
| A | REF | FAILED | NOT_EVALUATED_INFRA | **NULL** | HTTP_503. |
| A | FRESH | SUCCEEDED | PASS | 0 | 09:55, age15m. |
| A | RECON | NOT_STARTED | NOT_EVALUATED_DEPENDENCY | **NULL** | TARGET_MANIFEST_NOT_FINAL. |
| B | COV | SUCCEEDED | DATA_FAIL | 2 | B09,B10. |
| B | REQ | SUCCEEDED | PARTIAL_UNPROVEN | 0 observed | None in B01–B08. |
| B | AMT | SUCCEEDED | DATA_FAIL | 1 | B04. |
| B | UNIQ | SUCCEEDED | PARTIAL_UNPROVEN | 0 observed | None in B01–B08. |
| B | REF | NOT_STARTED | NOT_EVALUATED_DEPENDENCY | **NULL** | CUSTOMER_REFERENCE_NOT_FINAL. |
| B | FRESH | SUCCEEDED | DATA_FAIL | 1 threshold breach | 09:30, age40m. |
| B | RECON | FAILED | NOT_EVALUATED_INFRA | **NULL** | SQLSTATE_57014_TIMEOUT. |

`confirmed_violations=1` cho B/FRESH là **một metric-threshold breach**, không một row-count violation. Cần giữ `violation_unit` (event count, key-group extra, source missing IDs, metric threshold) để không cộng một cách vô nghĩa `2+1+1` thành “4 records sai”.

### 5.5. Tại sao không cộng tất cả lỗi thành một con số?

Trong 5 DATA_FAIL rule outcomes:

- A/REQ: **2 records** thiếu customer.
- A/UNIQ: **1 extra occurrence**, **2 affected records**.
- B/COV: **2 missing expected event IDs**.
- B/AMT: **1 record** có amount sai.
- B/FRESH: **1 source-level freshness threshold breach**.

Các đại lượng thuộc **grain khác nhau**. Không cộng thành “7 bad records” vì một bản ghi có thể cùng lúc vi phạm nhiều rules và freshness thuộc cấp source. Nếu cần **distinct bad event IDs**, phải có link tới per-record evidence; missing source IDs và source-level failures là loại evidence riêng.

### 5.6. SQLSTATE không đồng nghĩa root cause đã chắc chắn

Ví dụ:

| Evidence | Phân loại sơ bộ | Cần xác minh |
|---|---|---|
| SQLSTATE `57014` | Query canceled, **có thể** do statement timeout. | Message, driver/app timeout/cancel, server logs, query ID. |
| SQLSTATE `08006` | Connection failure. | Network, failover, DB instance, DNS/TLS. |
| SQLSTATE `42501` | Insufficient privilege. | Role/tenant grants, policy, secret, deployment. |
| SQLSTATE `42P01` | Undefined table. | Wrong schema/search_path, migration/version drift. |
| SQLSTATE `23505` | Unique-constraint violation on write. | Có business duplicate thật, race/idempotency bug, hay constraint scope sai? |
| HTTP `503` | Service unavailable. | Service logs, gateway, rate limits, upstream dependencies. |
| HTTP `401/403` | Authentication/authorization issue. | Secret/token expiry, ACL, identity scopes. |
| Java `OutOfMemoryError` | Runtime resource failure. | Heap, leaked state, batch size, JVM/node limits. |

Một `23505` có thể là **bằng chứng business-key conflict**, nhưng **không tự chứng minh** toàn source invalid: cần kiểm key schema, transaction, competing writes và identity. Không gán mọi SQL error thành DATA_FAIL hay mọi exception thành INFRA.

### 5.7. Khi `NULL` có hai ý nghĩa khác nhau

- `customer_id IS NULL` trên một **bản ghi đã kiểm** → **data violation** cho `CUSTOMER_REQUIRED`.
- `violation_count IS NULL` trong **result metadata** vì query chưa chạy/timeout → **unknown outcome**, không phải 0 hay 1 violation.

Một schema tốt **không dùng cùng một cột nullable và giải nghĩa bằng suy đoán**: outcome/reason và denominator phải explicit. Ví dụ:

```sql
-- Thiết kế output contract, không phải kiểm trực tiếp:
SELECT
    'B'::text AS tenant_id,
    'RECON'::text AS rule_id,
    'FAILED'::text AS execution_state,
    'NOT_EVALUATED_INFRA'::text AS quality_outcome,
    NULL::bigint AS violation_n,
    'SQLSTATE_57014_TIMEOUT'::text AS reason_code;
```

`NULL` ở `violation_n` là “chưa biết số lỗi”, **không** là “không có lỗi”.

## 6. Java 17: typed result và chặn việc exception biến thành quality PASS

### 6.1. Nguyên tắc viết evaluator

Java cần biểu diễn **bằng kiểu dữ liệu** những trạng thái không thể nhập nhằng:

```text
execution_state:
  SUCCEEDED / FAILED / NOT_STARTED

quality_outcome:
  PASS / DATA_FAIL / PARTIAL_UNPROVEN /
  NOT_EVALUATED_INFRA / NOT_EVALUATED_DEPENDENCY

confirmed_violations:
  integer >=0, only when evaluated
  NULL when execution failed/not started
```

Đừng dùng:

```java
// SAI: timeout làm dữ liệu trông sạch.
int bad = 0;
try {
    bad = runQualityQuery();
} catch (Exception ignored) {
    // bad vẫn là 0
}
return bad == 0; // false green!
```

Một checked exception hay `Error` nói về **khả năng thực thi**, không phải business predicate; result object phải có reason code/evidence. `try/catch` không nên bắt quá rộng rồi im lặng thay số đo.

### 6.2. Java fixture và các kiểu bất biến

Mã dưới đây là chương trình **thuần JDK 17** trong một tệp `DataVsInfraQualityDemo.java`. Không có network/file/database. Bốn external control-plane outcomes được mô phỏng bằng `ProbeEvidence` do harness cung cấp, không giả là Java đã nhận HTTP 503/SQL exception thật.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class DataVsInfraQualityDemo {
    static final Instant START =
        Instant.parse("2026-12-09T09:00:00Z");
    static final Instant AS_OF =
        Instant.parse("2026-12-09T10:10:00Z");
    static final Duration FRESHNESS_SLA =
        Duration.ofMinutes(30);

    enum Rule {
        COV,REQ,AMT,UNIQ,REF,FRESH,RECON
    }

    enum Execution {
        SUCCEEDED,FAILED,NOT_STARTED
    }

    enum Outcome {
        PASS,
        DATA_FAIL,
        PARTIAL_UNPROVEN,
        NOT_EVALUATED_INFRA,
        NOT_EVALUATED_DEPENDENCY
    }

    record Identity(String tenant,String eventId) {}

    record Event(
        String tenant,String eventId,String version,
        String orderNo,String customerId,long amount,
        Instant eventTs
    ) {
        Identity identity() {
            return new Identity(tenant,eventId);
        }
    }

    record Receipt(
        String receiptId,Event event,Instant ingestedAt
    ) {}

    record Manifest(
        String tenant,List<String> expectedIds,
        boolean finalised
    ) {}

    record Canonical(
        Map<Identity,Event> events,
        int visiblePhysicalReceipts,
        int verifiedRetries
    ) {}

    record Facts(
        String tenant,int expectedN,int observedN,
        List<String> missingIds,
        List<String> customerMissingIds,
        List<String> amountFailIds,
        List<String> duplicateGroupEvidence,
        int duplicateExtraN,Instant latestEventTs
    ) {
        int missingN() { return missingIds.size(); }
    }

    record ProbeEvidence(
        String tenant,Rule rule,Execution execution,
        Outcome outcome,String reasonCode
    ) {}

    record CheckResult(
        String tenant,Rule rule,Execution execution,
        Outcome outcome,Integer confirmedViolations,
        String evidenceOrReason,int expectedN,int observedN
    ) {
        String key() { return tenant+"/"+rule; }
    }

    record RunReport(
        List<CheckResult> checks,
        int physicalReceipts,int canonicalEvents,
        int verifiedRetries
    ) {}

    private DataVsInfraQualityDemo() {}

    static String id(String tenant,int ordinal) {
        return tenant+
          String.format(Locale.ROOT,"%02d",ordinal);
    }

    static void require(boolean condition,String reason) {
        if (!condition) throw new IllegalStateException(reason);
    }

    static List<Manifest> manifests() {
        List<Manifest> result=new ArrayList<>();
        for (String tenant : List.of("A","B")) {
            List<String> expected=new ArrayList<>();
            for (int i=1;i<=10;i++) {
                expected.add(id(tenant,i));
            }
            result.add(new Manifest(
                tenant,List.copyOf(expected),true));
        }
        return List.copyOf(result);
    }

    static List<Receipt> receipts() {
        List<Receipt> result=new ArrayList<>();
        for (String tenant : List.of("A","B")) {
            int max=tenant.equals("A")?10:8;
            for (int i=1;i<=max;i++) {
                String eventId=id(tenant,i);
                Instant eventTs;
                if (tenant.equals("A") && i==10) {
                    eventTs=Instant.parse(
                        "2026-12-09T09:55:00Z");
                } else if (tenant.equals("B") && i==8) {
                    eventTs=Instant.parse(
                        "2026-12-09T09:30:00Z");
                } else {
                    eventTs=START.plus(
                        Duration.ofMinutes(
                            (tenant.equals("A")?5L:3L)*i));
                }
                String orderNo=
                    tenant.equals("A") && (i==6 || i==7)
                      ? "AO-006"
                      : tenant+"O-"+
                        String.format(Locale.ROOT,"%02d",i);
                String customerId=
                    tenant.equals("A") && (i==3 || i==8)
                      ? null
                      : tenant+"C-"+
                        String.format(Locale.ROOT,"%02d",i);
                long amount=tenant.equals("B") && i==4
                    ? -5 : 100+10L*i;
                Event event=new Event(
                    tenant,eventId,"v1",orderNo,
                    customerId,amount,eventTs);
                Instant ingestedAt=eventTs.plusSeconds(120);
                result.add(new Receipt(
                    "orig|"+eventId,event,ingestedAt));
                if (eventId.equals("A02")
                    || eventId.equals("B03")) {
                    result.add(new Receipt(
                        "retry|"+eventId,event,
                        ingestedAt.plusSeconds(60)));
                }
            }
        }
        return List.copyOf(result);
    }

    static Canonical canonicalize(List<Receipt> receipts) {
        Map<Identity,Receipt> accepted=new HashMap<>();
        Set<String> receiptIds=new HashSet<>();
        int visible=0,retries=0;
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            Objects.requireNonNull(receipt.event());
            Objects.requireNonNull(receipt.ingestedAt());
            if (receipt.ingestedAt().isAfter(AS_OF)) {
                continue; // not in this snapshot
            }
            visible++;
            require(receiptIds.add(receipt.receiptId()),
                "DUPLICATE_PHYSICAL_RECEIPT_ID");
            Event event=receipt.event();
            require(event.tenant()!=null
                    && event.eventId()!=null
                    && event.version()!=null
                    && event.eventTs()!=null,
                "INVALID_EVENT_ENVELOPE");
            require(!event.eventTs().isAfter(AS_OF),
                "FUTURE_EVENT_TIMESTAMP");
            Receipt previous=accepted.putIfAbsent(
                event.identity(),receipt);
            if (previous!=null) {
                // Fixture has one authoritative version per event.
                // Production needs source revision/LSN handling.
                require(previous.event().equals(event),
                    "EVENT_IDENTITY_OR_VERSION_CONFLICT");
                retries++;
                if (receipt.ingestedAt().isBefore(
                        previous.ingestedAt())) {
                    accepted.put(event.identity(),receipt);
                }
            }
        }
        Map<Identity,Event> canonical=new HashMap<>();
        for (Map.Entry<Identity,Receipt> entry
                : accepted.entrySet()) {
            canonical.put(
                entry.getKey(),entry.getValue().event());
        }
        return new Canonical(
            Map.copyOf(canonical),visible,retries);
    }

    static Map<String,Facts> analyze(
        List<Manifest> manifests,Canonical canonical
    ) {
        Map<String,Facts> result=new LinkedHashMap<>();

        for (Manifest manifest : manifests) {
            require(manifest.finalised(),
                "SOURCE_MANIFEST_NOT_FINAL");
            String tenant=manifest.tenant();
            Set<String> expected=new HashSet<>(
                manifest.expectedIds());
            require(expected.size()==manifest.expectedIds().size(),
                "DUPLICATE_EXPECTED_ID");
            List<Event> observed=new ArrayList<>();
            for (Event event : canonical.events().values()) {
                if (!event.tenant().equals(tenant)) continue;
                require(expected.contains(event.eventId()),
                    "UNEXPECTED_SOURCE_EVENT_ID");
                observed.add(event);
            }
            Set<String> found=new HashSet<>();
            for (Event e : observed) {
                require(found.add(e.eventId()),
                    "CANONICAL_EVENT_ID_DUPLICATED");
            }
            List<String> missing=new ArrayList<>(expected);
            missing.removeAll(found);
            missing.sort(Comparator.naturalOrder());

            List<String> requiredFailures=new ArrayList<>();
            List<String> amountFailures=new ArrayList<>();
            Map<String,List<String>> byOrder=new HashMap<>();
            Instant latest=null;
            for (Event event : observed) {
                if (event.customerId()==null) {
                    requiredFailures.add(event.eventId());
                }
                if (event.amount()<=0) {
                    amountFailures.add(event.eventId());
                }
                byOrder.computeIfAbsent(
                    event.orderNo(),
                    unused->new ArrayList<>()
                ).add(event.eventId());
                if (latest==null
                    || event.eventTs().isAfter(latest)) {
                    latest=event.eventTs();
                }
            }
            requiredFailures.sort(Comparator.naturalOrder());
            amountFailures.sort(Comparator.naturalOrder());
            List<String> duplicateEvidence=new ArrayList<>();
            int duplicateExtra=0;
            for (Map.Entry<String,List<String>> e
                    : byOrder.entrySet()) {
                if (e.getValue().size()>1) {
                    duplicateExtra+=e.getValue().size()-1;
                    e.getValue().sort(Comparator.naturalOrder());
                    duplicateEvidence.add(
                        e.getKey()+"["+
                        String.join(",",e.getValue())+"]");
                }
            }
            duplicateEvidence.sort(
                Comparator.naturalOrder());
            result.put(tenant,new Facts(
                tenant,expected.size(),observed.size(),
                List.copyOf(missing),
                List.copyOf(requiredFailures),
                List.copyOf(amountFailures),
                List.copyOf(duplicateEvidence),
                duplicateExtra,latest));
        }
        return Map.copyOf(result);
    }
```

### 6.3. Java phần tiếp theo: hợp đồng control-plane và hàm phân loại

Để chạy, **ghép phần code dưới đây ngay sau `analyze`, vẫn bên trong class trên**; sau đó ghép phần 6.4 có `main` và dấu đóng class. Chúng là **ba phần của một chương trình**, không phải ba tệp độc lập.

```java
    static List<ProbeEvidence> controlEvidence() {
        // Seeded by test harness. Real production must use
        // authenticated controller/attempt logs.
        return List.of(
            new ProbeEvidence(
                "A",Rule.REF,Execution.FAILED,
                Outcome.NOT_EVALUATED_INFRA,"HTTP_503"),
            new ProbeEvidence(
                "A",Rule.RECON,Execution.NOT_STARTED,
                Outcome.NOT_EVALUATED_DEPENDENCY,
                "TARGET_MANIFEST_NOT_FINAL"),
            new ProbeEvidence(
                "B",Rule.REF,Execution.NOT_STARTED,
                Outcome.NOT_EVALUATED_DEPENDENCY,
                "CUSTOMER_REFERENCE_NOT_FINAL"),
            new ProbeEvidence(
                "B",Rule.RECON,Execution.FAILED,
                Outcome.NOT_EVALUATED_INFRA,
                "SQLSTATE_57014_TIMEOUT")
        );
    }

    static CheckResult checked(
        Facts facts,Rule rule,Outcome outcome,
        int violations,String evidence
    ) {
        require(violations>=0,"NEGATIVE_VIOLATION_COUNT");
        require(outcome==Outcome.DATA_FAIL
                || outcome==Outcome.PASS
                || outcome==Outcome.PARTIAL_UNPROVEN,
            "INVALID_EVALUATED_OUTCOME");
        require(
            !(outcome==Outcome.PASS && violations!=0),
            "PASS_WITH_VIOLATIONS");
        return new CheckResult(
            facts.tenant(),rule,Execution.SUCCEEDED,
            outcome,violations,evidence,
            facts.expectedN(),facts.observedN());
    }

    static CheckResult blocked(
        Facts facts,Rule rule,ProbeEvidence probe
    ) {
        require(probe.tenant().equals(facts.tenant())
                && probe.rule()==rule,
            "WRONG_PROBE_SCOPE");
        require(
            (probe.execution()==Execution.FAILED
             && probe.outcome()==Outcome.NOT_EVALUATED_INFRA)
            || (probe.execution()==Execution.NOT_STARTED
             && probe.outcome()==Outcome.NOT_EVALUATED_DEPENDENCY),
            "INVALID_CONTROL_PLANE_EVIDENCE");
        return new CheckResult(
            facts.tenant(),rule,
            probe.execution(),probe.outcome(),
            null,probe.reasonCode(),
            facts.expectedN(),facts.observedN());
    }

    static CheckResult classify(
        Facts facts,Rule rule,
        Map<String,ProbeEvidence> probes
    ) {
        String id=facts.tenant()+"/"+rule;
        ProbeEvidence probe=probes.get(id);
        if (probe!=null) return blocked(facts,rule,probe);

        return switch (rule) {
            case COV -> checked(
                facts,rule,
                facts.missingN()>0
                  ? Outcome.DATA_FAIL:Outcome.PASS,
                facts.missingN(),
                String.join(",",facts.missingIds()));

            case REQ -> checked(
                facts,rule,
                !facts.customerMissingIds().isEmpty()
                  ? Outcome.DATA_FAIL
                  : facts.missingN()>0
                    ? Outcome.PARTIAL_UNPROVEN
                    : Outcome.PASS,
                facts.customerMissingIds().size(),
                String.join(
                    ",",facts.customerMissingIds()));

            case AMT -> checked(
                facts,rule,
                !facts.amountFailIds().isEmpty()
                  ? Outcome.DATA_FAIL
                  : facts.missingN()>0
                    ? Outcome.PARTIAL_UNPROVEN
                    : Outcome.PASS,
                facts.amountFailIds().size(),
                String.join(",",facts.amountFailIds()));

            case UNIQ -> checked(
                facts,rule,
                facts.duplicateExtraN()>0
                  ? Outcome.DATA_FAIL
                  : facts.missingN()>0
                    ? Outcome.PARTIAL_UNPROVEN
                    : Outcome.PASS,
                facts.duplicateExtraN(),
                String.join(
                    ";",facts.duplicateGroupEvidence()));

            case FRESH -> {
                Instant latest=facts.latestEventTs();
                boolean stale=latest==null
                    || Duration.between(latest,AS_OF)
                               .compareTo(FRESHNESS_SLA)>0;
                // '1' below is one source-level SLA breach,
                // not one invalid business event.
                yield checked(
                    facts,rule,
                    stale?Outcome.DATA_FAIL:Outcome.PASS,
                    stale?1:0,
                    latest==null
                      ? "NO_VISIBLE_VALID_EVENT"
                      : latest.toString());
            }

            case REF,RECON ->
                throw new IllegalStateException(
                    "MISSING_CONTROL_PLANE_EVIDENCE: "+id);
        };
    }

    static RunReport run(
        List<Receipt> physical,
        List<Manifest> manifest,
        List<ProbeEvidence> controls
    ) {
        Canonical canon=canonicalize(physical);
        Map<String,Facts> facts=analyze(manifest,canon);
        Map<String,ProbeEvidence> probeIndex=new HashMap<>();
        for (ProbeEvidence evidence : controls) {
            String key=evidence.tenant()+"/"+evidence.rule();
            require(probeIndex.putIfAbsent(key,evidence)==null,
                "DUPLICATE_CONTROL_EVENT");
        }
        List<CheckResult> checks=new ArrayList<>();
        for (String tenant : List.of("A","B")) {
            Facts f=Objects.requireNonNull(
                facts.get(tenant),"missing tenant facts");
            for (Rule rule : Rule.values()) {
                checks.add(classify(f,rule,probeIndex));
            }
        }
        return new RunReport(
            List.copyOf(checks),
            canon.visiblePhysicalReceipts(),
            canon.events().size(),
            canon.verifiedRetries());
    }
```

### 6.4. Java phần cuối: oracle độc lập và kiểm thử âm tính

```java
    static void goldenOracle(RunReport report) {
        require(report.physicalReceipts()==20,
            "PHYSICAL_RECEIPTS_20");
        require(report.canonicalEvents()==18,
            "CANONICAL_EVENTS_18");
        require(report.verifiedRetries()==2,
            "VERIFIED_RETRIES_2");
        require(report.checks().size()==14,
            "EXPECTED_14_CHECKS");

        Map<String,Outcome> expected=Map.ofEntries(
            Map.entry("A/COV",Outcome.PASS),
            Map.entry("A/REQ",Outcome.DATA_FAIL),
            Map.entry("A/AMT",Outcome.PASS),
            Map.entry("A/UNIQ",Outcome.DATA_FAIL),
            Map.entry("A/REF",Outcome.NOT_EVALUATED_INFRA),
            Map.entry("A/FRESH",Outcome.PASS),
            Map.entry("A/RECON",
                Outcome.NOT_EVALUATED_DEPENDENCY),
            Map.entry("B/COV",Outcome.DATA_FAIL),
            Map.entry("B/REQ",Outcome.PARTIAL_UNPROVEN),
            Map.entry("B/AMT",Outcome.DATA_FAIL),
            Map.entry("B/UNIQ",Outcome.PARTIAL_UNPROVEN),
            Map.entry("B/REF",
                Outcome.NOT_EVALUATED_DEPENDENCY),
            Map.entry("B/FRESH",Outcome.DATA_FAIL),
            Map.entry("B/RECON",Outcome.NOT_EVALUATED_INFRA)
        );

        EnumMap<Outcome,Integer> counts=
            new EnumMap<>(Outcome.class);
        Set<String> seen=new HashSet<>();
        for (CheckResult c : report.checks()) {
            require(seen.add(c.key()),
                "DUPLICATE_RULE_RESULT");
            require(c.outcome()==expected.get(c.key()),
                "WRONG_RULE_OUTCOME: "+c.key());
            counts.merge(c.outcome(),1,Integer::sum);
            if (c.execution()!=Execution.SUCCEEDED) {
                require(c.confirmedViolations()==null,
                    "FAILED_EXECUTION_MUST_NOT_HAVE_ZERO");
            } else {
                require(c.confirmedViolations()!=null,
                    "SUCCEEDED_MISSING_RESULT");
            }
            if (c.tenant().equals("A")) {
                require(c.expectedN()==10 && c.observedN()==10,
                    "A_SOURCE_COUNTS");
            } else {
                require(c.expectedN()==10 && c.observedN()==8,
                    "B_SOURCE_COUNTS");
            }
        }
        require(seen.equals(expected.keySet()),
            "EXPECTED_RULE_KEYS_MISMATCH");
        require(counts.getOrDefault(Outcome.PASS,0)==3,
            "PASS_3");
        require(counts.getOrDefault(Outcome.DATA_FAIL,0)==5,
            "DATA_FAIL_5");
        require(counts.getOrDefault(
            Outcome.PARTIAL_UNPROVEN,0)==2,"PARTIAL_2");
        require(counts.getOrDefault(
            Outcome.NOT_EVALUATED_INFRA,0)==2,"INFRA_2");
        require(counts.getOrDefault(
            Outcome.NOT_EVALUATED_DEPENDENCY,0)==2,"DEP_2");

        Map<String,CheckResult> index=new HashMap<>();
        for (CheckResult check : report.checks()) {
            index.put(check.key(),check);
        }
        require(index.get("A/REQ").confirmedViolations()==2
            && index.get("A/REQ").evidenceOrReason()
                .equals("A03,A08"),"CUSTOMER_WITNESS");
        require(index.get("A/UNIQ").confirmedViolations()==1
            && index.get("A/UNIQ").evidenceOrReason()
                .equals("AO-006[A06,A07]"),
            "DUPLICATE_MEMBER_WITNESS");
        require(index.get("B/COV").confirmedViolations()==2
            && index.get("B/COV").evidenceOrReason()
                .equals("B09,B10"),"MISSING_SOURCE_IDS");
        require(index.get("B/AMT").confirmedViolations()==1
            && index.get("B/AMT").evidenceOrReason()
                .equals("B04"),"AMOUNT_WITNESS");
        require(index.get("A/FRESH").confirmedViolations()==0
            && index.get("A/FRESH").evidenceOrReason()
                .equals("2026-12-09T09:55:00Z"),
            "A_FRESH_15_MINUTES");
        require(index.get("B/FRESH").confirmedViolations()==1
            && index.get("B/FRESH").evidenceOrReason()
                .equals("2026-12-09T09:30:00Z"),
            "B_STALE_40_MINUTES");
        require(index.get("A/REF").execution()==
                    Execution.FAILED
            && index.get("A/REF").evidenceOrReason()
                .equals("HTTP_503"),
            "A_REF_INFRA_WITNESS");
        require(index.get("B/RECON").execution()==
                    Execution.FAILED
            && index.get("B/RECON").evidenceOrReason()
                .equals("SQLSTATE_57014_TIMEOUT"),
            "B_RECON_INFRA_WITNESS");
    }

    static void conflictNegativeTest(
        List<Receipt> original
    ) {
        List<Receipt> corrupt=new ArrayList<>(original);
        Event changed=new Event(
            "A","A02","v1","AO-02",
            "AC-02",999,
            START.plus(Duration.ofMinutes(10)));
        corrupt.add(new Receipt(
            "conflict|A02",changed,
            AS_OF.minus(Duration.ofSeconds(10))));
        boolean caught=false;
        try {
            canonicalize(corrupt);
        } catch (IllegalStateException ex) {
            caught="EVENT_IDENTITY_OR_VERSION_CONFLICT"
                .equals(ex.getMessage());
        }
        require(caught,
            "PAYLOAD_CONFLICT_MUST_NOT_BE_RETRY");
    }

    static void missingProbeNegativeTest(
        List<Receipt> physical,List<Manifest> manifest
    ) {
        boolean caught=false;
        try {
            // A/REF, A/RECON, B/REF, B/RECON are
            // required. Missing control reports cannot PASS.
            run(physical,manifest,List.of());
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "MISSING_CONTROL_PLANE_EVIDENCE");
        }
        require(caught,"MISSING_PROBE_MUST_NOT_PASS");
    }

    public static void main(String[] args) {
        List<Receipt> physical=receipts();
        List<Manifest> manifest=manifests();
        RunReport report=run(
            physical,manifest,controlEvidence());
        goldenOracle(report);
        conflictNegativeTest(physical);
        missingProbeNegativeTest(physical,manifest);

        for (CheckResult check : report.checks()) {
            System.out.printf(
                Locale.ROOT,
                "%s/%s execution=%s outcome=%s"+
                " observed=%d/%d violations=%s reason=%s%n",
                check.tenant(),check.rule(),
                check.execution(),check.outcome(),
                check.observedN(),check.expectedN(),
                check.confirmedViolations(),
                check.evidenceOrReason());
        }
        System.out.println(
            "CHECKS=14 PASS=3 DATA_FAIL=5 PARTIAL=2"+
            " INFRA=2 DEPENDENCY=2");
        System.out.println(
            "SOURCE expected=20 canonical=18"+
            " physical=20 verified_retries=2");
        System.out.println("PUBLICATION=HOLD");
        System.out.println(
            "PASS: per-rule state, witnesses, coverage"+
            " and conflict/control-negative oracles");
    }
}
```

### 6.5. Chạy Java và đọc expected output

Để chạy bên ngoài quy trình soạn kiến thức, ghép **ba khối Java** ở ``6.2–6.4 thành một source file, không lặp các imports hay thêm dấu đóng class giữa chúng:

```text
javac DataVsInfraQualityDemo.java
java DataVsInfraQualityDemo
```

Các dòng tổng kết **kỳ vọng từ oracle**, không phải tuyên bố đã compile hoặc chạy khi viết bài:

```text
CHECKS=14 PASS=3 DATA_FAIL=5 PARTIAL=2 INFRA=2 DEPENDENCY=2
SOURCE expected=20 canonical=18 physical=20 verified_retries=2
PUBLICATION=HOLD
PASS: per-rule state, witnesses, coverage and conflict/control-negative oracles
```

Trước các dòng này chương trình in **14 lines theo A/B và thứ tự COV,REQ,AMT,UNIQ,REF,FRESH,RECON**, gồm cùng outcomes trong bảng 4.5. Các trường `violations=null` chỉ xuất hiện khi REF/RECON chưa được đánh giá, **không** có nghĩa0 violations.

### 6.6. Phân tích tính đúng đắn của mô hình

1. `Manifest` tạo danh sách expected IDs **độc lập** với dữ liệu nhận. B09/B10 vắng mặt vẫn tồn tại trong expected và được báo.
2. `Canonical` không bỏ một payload conflict cùng event ID mà ném `EVENT_IDENTITY_OR_VERSION_CONFLICT`; transport retry chỉ gộp khi cùng content.
3. `Facts` lưu **event IDs được chứng minh**, không chỉ số đếm. `B/REQ` 0 observed fails nhưng missing2 ⇒ PARTIAL.
4. `ProbeEvidence` đại diện bản ghi external **đáng tin**. Bản thực phải lấy từ attempt/audit store, có authentication/run/snapshot matching.
5. `blocked` bắt buộc violation count là `null`, đồng thời kiểm execution/outcome compatibility.
6. `checked` chặn `PASS` với `violations>0`; trong production còn phải chặn `PASS` khi source incomplete, identity invalid hoặc rule coverage thiếu.
7. `goldenOracle` so **14 tenant/rule states** và witness IDs; không phụ thuộc chỉ một total count.
8. `missingProbeNegativeTest` minh họa **lỗi watchdog/control plane** không được tự coi là pass.
9. `FRESH` là một **source-level threshold result**; `violations=1` là số threshold breaches, không phải một order record.
10. Java demo cố ý chưa mô hình hóa retries qua service thật, SQL error catching hoặc source revisions; production cần protocol và evidence bền như các mục tiếp theo.

### 6.7. Cách bắt SQL exception trong Java thực tế

Trong JDBC, `SQLState`/vendor code cần được ghi kèm `query_id,attempt_id` và exception chain. Đoạn minh họa sau dùng API JDK, **không được hiểu là áp dụng lại golden fixture hay giao tiếp DB thật**:

```java
import java.sql.SQLException;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

// Pseudocode-style wrapper: kết nối/câu SQL và
// recordAttemptDurably(...) là các dependencies
// do ứng dụng production cung cấp.
try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setQueryTimeout(30);
    try (ResultSet rs = stmt.executeQuery()) {
        if (!rs.next()) {
            throw new IllegalStateException(
                "MISSING_EXPECTED_RESULT_ROW");
        }
        long bad=rs.getLong("violation_count");
        if (rs.wasNull()) {
            throw new IllegalStateException(
                "NULL_VIOLATION_COUNT");
        }
        // Commit result/evidence with a verified input snapshot;
        // zero is allowed only on successful, complete execution.
        recordAttemptDurably("SUCCEEDED",bad,null);
    }
} catch (SQLException e) {
    // SQLSTATE 57014 can mean cancellation; inspect details
    // to distinguish timeout from manual cancel.
    recordAttemptDurably(
        "FAILED",null,"SQLSTATE_"+e.getSQLState());
    throw e; // do not silently emit PASS
}
```

Trong code thực, transaction/result writer cần dùng **một kênh độc lập hoặc transaction bền phù hợp**, vì một statement abort có thể làm transaction lỗi và chính attempt logger trong transaction đó cũng rollback. Không thể bảo đảm audit nếu chỉ viết log bên trong transaction đã bị hủy.

### 6.8. Vì sao không catch `Throwable` để thay bằng DATA_FAIL?

`OutOfMemoryError`, thread interruption/cancellation và connection failure có những cơ chế phục hồi khác data violation. Một catch-all trả `qualityStatus=FAIL` sẽ đổ lỗi sai cho dữ liệu và có thể cản watchdog. Nên:

- Giữ type/reason của lỗi thực thi.
- Propagate cancellation/interruption đúng lifecycle.
- Ghi attempt failure bằng đường vận hành đủ bền.
- Không xuất quality PASS/FAIL nếu không có committed rule evidence.
- Retry có kiểm soát dựa **error category/idempotency**, không retry vô hạn mọi exception.

**Một exception có thể gây HOLD mà không chứng minh dữ liệu đã hỏng.** Đó là trạng thái fail-closed an toàn và công bằng với cả data owner lẫn platform owner.

## 7. Control plane đáng tin: làm sao phát hiện cả job không chạy?

### 7.1. “Không có kết quả” cũng là một kết quả vận hành

Nếu dashboard chỉ query bảng `rule_results`, một rule không bao giờ khởi chạy **không có row nào để xuất lỗi**. Tình huống:

```text
09:59 schedule says run 14 required checks at 10:10.
10:10 scheduler is down.
10:15 SELECT COUNT(*) FROM rule_results WHERE outcome='DATA_FAIL'
       returns 0 rows.
Dashboard incorrectly displays "0 failures / all green".
```

Cách xử lý là có **expected invocation registry độc lập** được scheduler/control plane quản lý, rồi so **expected evaluation IDs** với các kết quả đã commit. Nó tương đương tư duy **expected-vs-observed** của data-quality completeness, nhưng áp dụng cho **chính hệ thống kiểm tra**.

### 7.2. Bốn bảng/đối tượng cần phân biệt

| Đối tượng | Grain | Vai trò |
|---|---|---|
| `dq_expected_evaluation` | Một `run×tenant×rule×source_snapshot` phải được chấm. | Kỳ vọng độc lập, deadline, owner, criticality. |
| `dq_execution_attempt` | Một lần worker thực thi check, có `attempt_id` riêng. | Bắt đầu/kết thúc, exception, SQLSTATE, host, retry, exit code. |
| `dq_rule_result` | Một kết quả **đã xác minh và commit** cho evaluation version. | Outcome, coverage, violation count nếu có, evidence. |
| `dq_publication_decision` | Một quyết định gate cho data product/snapshot. | RELEASE/HOLD/quarantine, rule snapshot và approver. |

Không lấy `attempt.status=FAILED` làm `rule_result.quality=DATA_FAIL`. Một attempt `SUCCEEDED` chỉ có ý nghĩa khi result đủ assertions và đã được commit với đúng snapshot. Một expected evaluation có thể có nhiều attempts, nhưng không nên có **hai current verified outcomes trái nhau** dưới cùng immutable input/rule version mà không mở incident.

### 7.3. DDL minh họa có kiểm soát schema

Khung PostgreSQL bên dưới để hiểu hợp đồng dữ liệu, **không chạy trong bước biên soạn**:

```sql
CREATE TABLE dq_expected_evaluation (
    evaluation_id text PRIMARY KEY,
    run_id text NOT NULL,
    data_product text NOT NULL,
    tenant_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    expected_manifest_ref text NOT NULL,
    due_at timestamptz NOT NULL,
    criticality text NOT NULL,
    owner_team text NOT NULL,
    UNIQUE (
      run_id,tenant_id,rule_id,
      rule_version,source_snapshot_id
    )
);

CREATE TABLE dq_execution_attempt (
    attempt_id text PRIMARY KEY,
    evaluation_id text NOT NULL
      REFERENCES dq_expected_evaluation(evaluation_id),
    started_at timestamptz,
    finished_at timestamptz,
    execution_state text NOT NULL,
    error_class text,
    error_code text,
    retry_ordinal integer NOT NULL,
    worker_instance text,
    query_digest text,
    log_evidence_ref text,
    CHECK (retry_ordinal>=0)
);

CREATE TABLE dq_rule_result (
    evaluation_id text PRIMARY KEY
      REFERENCES dq_expected_evaluation(evaluation_id),
    committed_attempt_id text NOT NULL
      REFERENCES dq_execution_attempt(attempt_id),
    quality_outcome text NOT NULL,
    source_expected_n bigint,
    source_observed_n bigint,
    rule_assessed_n bigint,
    violation_n bigint,
    violation_unit text,
    reason_code text,
    evidence_ref text,
    committed_at timestamptz NOT NULL,
    CHECK (violation_n IS NULL OR violation_n>=0)
);

CREATE TABLE dq_publication_decision (
    publication_id text PRIMARY KEY,
    run_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    decision text NOT NULL,
    decided_at timestamptz NOT NULL,
    rule_evidence_manifest_ref text NOT NULL,
    approved_exception_ref text
);
```

**Lưu ý DDL là mô hình rút gọn:** production cần CHECK/enum để ràng buộc valid transitions, source/tenant partitioning, immutable versioned result history thay vì chỉ một result/current, actor permissions, unique idempotency keys và transactional audit. Một kho ghi nhận failures ở database **cùng instance đang outage** có thể không ghi được attempt failure; cần controller/outbox/durable secondary telemetry hoặc reliable queue, rồi reconcile khi DB phục hồi.

### 7.4. Watchdog SQL: anti-join expected↔committed

```sql
SELECT
    e.evaluation_id,e.run_id,e.tenant_id,e.rule_id,
    e.source_snapshot_id,e.due_at,e.owner_team
FROM dq_expected_evaluation AS e
LEFT JOIN dq_rule_result AS r
  ON r.evaluation_id=e.evaluation_id
WHERE e.run_id=:run_id
  AND e.due_at<=:watchdog_as_of
  AND r.evaluation_id IS NULL
ORDER BY e.due_at,e.tenant_id,e.rule_id;
```

Query này phát hiện **không có committed rule result** đã đến deadline. Tuy nhiên hai trường hợp cần phân biệt:

- **Expected row có attempt failure/blocked record**: classify `NOT_EVALUATED_INFRA/DEPENDENCY`, owner đúng nhóm.
- **Expected row hoàn toàn không có attempt hoặc terminal blocked state**: `NOT_EVALUATED_JOB_MISSING`/orchestrator incident.

Không gán ngay mọi missing result thành lỗi nguồn: trước tiên join execution attempts, dependency readiness và scheduler heartbeat. Nếu chính DB chứa `dq_expected_evaluation` không sẵn sàng, watchdog đọc từ store đó cũng sẽ hỏng; cần kiểm soát **out-of-band** như orchestrator heartbeat/metric ở hệ thống quan sát độc lập.

### 7.5. Lựa chọn attempt thành công có bằng chứng

Một evaluation có thể retry:

```text
evaluation_id = RUN9/B/RECON/SNAPSHOT1/rule-v1
attempt 1     = QUERY_TIMEOUT (FAILED), no quality result
attempt 2     = SUCCEEDED, committed evidence against SNAPSHOT1
```

Chỉ sau khi attempt2 **commit result thành công và đầy đủ** mới được đánh giá quality predicate. Không kết hợp `assessed_n` của attempt1 với `violation_n` của attempt2, cũng không dùng một nguồn snapshot mới rồi gắn vào evaluation ID cũ.

Nếu attempt2 thành công nhưng tìm vi phạm, đây là **DATA_FAIL** và attempt1 vẫn là một **operational incident/failed attempt** trong historical records. Nếu attempt2 trả PASS với full source, quality outcome của evaluation mới có thể PASS, nhưng phải giữ metric **attempt failure rate** riêng để SLO hạ tầng không bị che.

### 7.6. Chống ghi `PASS` khi result thiếu bằng chứng

Một result writer nên kiểm:

```text
execution_state == SUCCEEDED?
input snapshot/version matches expected evaluation?
rule scope and grain verified?
expected manifest final or approved exception?
source coverage sufficient for this rule's PASS semantics?
assessed_n is credible and required outcomes committed?
violation_n == 0 with unit and all applicable records assessed?
evidence checksum/sample pointers and commit transaction verified?
```

Nếu thiếu một điều kiện bắt buộc, **không** insert `quality_outcome=PASS`. Ghi `PARTIAL_UNPROVEN` hoặc `NOT_EVALUATED_*` với reason. Với rule zero-tolerance, đã có violation được xác minh có thể chốt **FAIL** ngay; nhưng vẫn phải công bố source/evaluation coverage thực tế để không tạo full-population rate giả.

### 7.7. Bitemporal và lịch sử attempts

Một check fail lúc10:10 có thể được sửa và chạy lại lúc11:00 trên snapshot mới. Phải giữ:

```text
business/data as_of
source snapshot and reference snapshot IDs
rule version and config hash
executed_at / attempt_started_at / finished_at
result_committed_at
published_at / consumer_acknowledged_at
```

Không overwrite lịch sử lỗi bởi kết quả tốt mới nếu audit/compliance cần biết **consumer đã thấy data nào tại thời điểm nào**. Các phép đo runtime `duration/CPU/memory` cũng theo attempt; một rule chạy lại 3 lần không đồng nghĩa ba business data failures.

## 8. Retry và recovery: thất bại tạm thời hay lỗi có tính quyết định?

### 8.1. Retry chỉ khi có căn cứ và trong budget

| Loại lỗi | Có thể retry? | Điều kiện trước khi retry |
|---|---|---|
| Connection reset / temporary DB unavailable | Có, **bounded backoff**. | Snapshot pinning, idempotency, connection pool health. |
| HTTP 503 từ reference lookup | Thường có, nếu service policy cho phép. | Respect `Retry-After`, circuit breaker, max attempts. |
| SQL statement timeout | Có thể sau khi tối ưu query/resource hoặc tăng budget được duyệt. | Đừng lặp nguyên query quá nặng vô hạn; confirm SQLSTATE reason. |
| SQL syntax/schema mismatch | **Không** auto-retry mã cũ mãi. | Sửa rule/config và test; deployment rollback nếu cần. |
| Permission denied / expired credential | Retry **sau** khi xác minh/fix auth. | Không spam 403/42501; tuân security incident policy. |
| Source/reference manifest not final | **Scheduled re-evaluation** khi dependency ready. | Chờ signal/watermark đúng, không gọi “infra failure” và retry nóng. |
| Verified data violations | **Không** retry chỉ để chờ lỗi tự mất. | Sửa source/correction/exception rồi rerun trên snapshot có lineage. |
| Event identity conflict | **Không** tự bỏ payload khác để retry xanh. | Quarantine, source authority và repair workflow. |

**Một check DATA_FAIL thành PASS sau khi chạy lại trên dữ liệu mới không phải bằng chứng check ban đầu là false alarm.** Đây là hai evaluations với hai source snapshots khác nhau.

### 8.2. Backoff với jitter

Một retry policy ví dụ:

```text
max_attempts = 3
initial_backoff = 2 seconds
max_backoff = 30 seconds
retryable_codes = connection reset, HTTP 503,
                  verified transient statement timeout
non_retryable = syntax error, invalid rule config,
                proven data fail
overall_evaluation_deadline = business-gate deadline
```

Full jitter có thể chọn thời gian chờ ngẫu nhiên trong `[0,min(cap,base×2^attempt)]`; điều này hạn chế nhiều workers cùng đồng loạt retry. Nhưng **giới hạn retry** phải tôn trọng consumer SLA: nếu dữ liệu phải chốt trong5 phút, không để mỗi query timeout5 phút rồi retry vô hạn.

### 8.3. Idempotency: một lỗi không tạo nhiều findings giả

Phân biệt:

```text
evaluation_id:
  (data_product,tenant,rule_id,rule_version,
   source_snapshot_id,as_of)

attempt_id:
  (evaluation_id,retry_ordinal,worker_attempt_uuid)

data_finding_id:
  (evaluation_id,reason_code,canonical_event_id)

incident_id:
  (root_cause_signature,scope,first_detection_window)
```

Một event B04 `amount=-5` vẫn là **một data finding** dù Java evaluator chạy lại ba lần trên cùng snapshot. Một outage reference service có thể ảnh hưởng nhiều checks/tenants; monitor có thể gộp thành một **platform incident** nhưng vẫn giữ **từng expected evaluation status** để audit.

### 8.4. Circuit breaker và bulkheads

Nếu customer reference service liên tục HTTP503:

1. Breaker mở sau một ngưỡng lỗi được duyệt.
2. New lookups **không thử mãi**; ghi `NOT_EVALUATED_INFRA_CIRCUIT_OPEN` với attempt/control evidence.
3. Các rules **không phụ thuộc reference** (COV,REQ,AMT,UNIQ,FRESH) vẫn có thể chạy.
4. Scheduled half-open probe xác minh service phục hồi trước khi khôi phục lưu lượng.
5. Rule phụ thuộc được re-evaluate trên **same pinned snapshot** khi có thể; nếu snapshot đã đổi, tạo evaluation mới.

**Bulkhead isolation** tránh một dependency outage kéo sập toàn bộ DQ jobs. Tuy nhiên nếu REF là required CRITICAL rule, dữ liệu vẫn **HOLD** đến khi có quality evidence hoặc scoped risk exception hợp lệ.

### 8.5. Khi retry có thể làm tình hình xấu hơn

- SQL query nặng đang timeout do warehouse contention; 100 clients retry cùng lúc làm backlog tăng.
- Cập nhật checkpoint trong transaction thất bại nhưng broker ACK, mất event và expected coverage.
- Runner ghi data findings trước rồi crash, retry tạo lại findings nếu không idempotent.
- Source snapshot thay đổi sau retry; kết quả `0 violations` của snapshot mới bị gắn nhầm vào run cũ.
- Credential/permission issue bị retry liên tục, tạo security noise.
- Reference snapshot chưa final nhưng checker vòng lặp liên tục thay vì chờ readiness event.

Retry là **cơ chế khôi phục**, không phải cách sửa lỗi nội dung dữ liệu và không thay snapshot/source authority.

### 8.6. DLQ và terminal failure không đồng nghĩa dữ liệu đã hỏng

Một message/job đưa vào DLQ có thể vì:

```text
BAD_DATA: invalid schema/identity in source payload
INFRA: transient DB failure exhausted retry budget
RULE_CONFIG: unknown rule version
DEPENDENCY: required snapshot not final by evaluation deadline
SECURITY: access denied
```

DLQ cần **failure category, original event/envelope ref, source snapshot, attempt history, reason code, owner, replay eligibility**. Không lấy “DLQ count” làm số record data-quality FAIL nếu nó chứa cả infrastructure incidents.

## 9. Chấm quality gates trong môi trường có cả dữ liệu xấu và evaluator hỏng

### 9.1. Chính sách gate dùng logic nhiều trạng thái

Một cách định nghĩa an toàn cho required checks:

```text
verified DATA_FAIL:
  release = HOLD or QUARANTINE according to criticality

no DATA_FAIL, but any PARTIAL_UNPROVEN:
  release = HOLD (unless approved partial-release policy)

any required NOT_EVALUATED_*:
  release = HOLD; open platform/dependency incident

all required PASS or approved NOT_APPLICABLE:
  release = eligible for RELEASE

approved scoped exception:
  release according to documented risk acceptance,
  do not rewrite quality outcome
```

Đừng dùng `if (anyFail) return FAIL; else return PASS` nếu `anyFail` chỉ đếm các check đã chạy. Nó biến **không có rows** thành all-green.

### 9.2. Ma trận kết hợp lỗi

| DATA_FAIL đã chứng minh? | Missing/unknown rule outputs? | Gate mặc định | Báo cáo |
|---|---|---|---|
| Không | Không, tất cả PASS | RELEASE eligible | Verified PASS. |
| Có | Không | HOLD | DATA_FAIL và affected evidence. |
| Không | Có | HOLD | NOT_EVALUATED/PARTIAL và owner. |
| Có | Có | HOLD | **Cả DATA_FAIL lẫn NOT_EVALUATED**, không bỏ một phía. |
| Không | Chỉ NOT_APPLICABLE đã phê duyệt | Có thể RELEASE | Ghi exemption scope/authority; không gọi PASS. |

Golden thuộc **hàng thứ tư**: có dữ liệu sai **và** có các kiểm tra chưa hoàn tất. Một dashboard chỉ hiện “HOLD” không đủ hỗ trợ RCA; nó phải giữ **reason list phân tầng**.

### 9.3. Có được mở gate dựa trên bằng chứng FAIL sớm không?

Với rule zero-tolerance, thấy B04 amount−5 đủ **kết luận FAIL**, dù B thiếu B09/B10. Nhưng **FAIL sớm** và **hoàn thành đánh giá toàn bộ population** là hai cột khác nhau:

```text
rule = AMOUNT_POSITIVE
scope = B, expected=10, observed=8
confirmed_violation_ids = [B04]
quality_outcome = DATA_FAIL
coverage_source = 80%
fully_assessed_population = false
publication = HOLD
```

Không báo exact violation rate `1/10=10%` như thể đã kiểm đủ10. Có thể nói **ít nhất1 violation trong10 expected** nếu manifest và B04 được xác minh; tổng lỗi thực có thể1–3. Với observed subset, có **1/8=12,5%** số events đã nhận vi phạm AMT; đó là một **observed-subset rate**, không phải full-population rate.

### 9.4. Khi có một số check PASS, có thể phát hành phần lành?

Nếu product policy cho phép **partial releases**:

- Xác định chính xác affected tenant/partition/rule và downstream consumers.
- Chỉ phát hành scope có **source completeness và rule coverage** đủ.
- Giữ source snapshot, rule version và evidence riêng cho từng published subset.
- Nếu một required global control (đối soát cross-tenant) chưa chạy, không tự suy global consistency từ local PASS.
- Ghi data contract và approved exception; consumer phải biết đó là **partial**.

Trong golden, A có source coverage100%, nhưng A/REQ và A/UNIQ **DATA_FAIL**, A/REF infra và A/RECON dependency, nên **không tự mở A**. B càng không đủ vì thiếu IDs và có violations.

### 9.5. Phân biệt rollback chất lượng với rollback pipeline

**Rollback pipeline code** khi phiên bản evaluator mới làm mất checks, sai phân loại hoặc crash. **Quarantine dữ liệu** khi có business violations đã xác nhận. **Chờ dependency** khi reference chưa final. Một “rollback tất cả” không chữa mọi loại lỗi.

Ví dụ:

```text
A/REQ = DATA_FAIL(A03,A08) → producer/data steward fix
A/REF = HTTP503 → service restore/route recovery
A/RECON = target report not final → data dependency ready
B/RECON = SQL statement timeout → optimize/resource/retry
```

Mỗi action có owner/target SLO khác nhau. Quality gate có thể HOLD tất cả, nhưng **nguyên nhân không được trộn**.

## 10. Giám sát cả dữ liệu lẫn bộ kiểm tra: SLIs, SLOs và cảnh báo

### 10.1. Hai hệ thống quan sát độc lập

Hệ thống DATA_QUALITY cần:

1. **Data-quality monitoring:** ratios/completeness/invalid/duplicate/drift/freshness theo source, tenant, rule version và snapshot.
2. **Quality-evaluator monitoring:** scheduled invocations, job heartbeat, success/timeout/cancellation rates, dependency readiness, coverage, resource usage, age of last committed result, backlogs và publication-gate latency.

Một pipeline có thể có **100% healthy infra** nhưng nhiều records data FAIL. Ngược lại, nguồn thật có thể sạch nhưng **0/14 checks hoàn tất** do scheduler chết. Không dùng cùng một đèn trạng thái để nói cả hai.

### 10.2. SLIs ở từng tầng

| SLI | Công thức/góc nhìn | Golden value |
|---|---|---|
| Source presence coverage | Canonical observed / independently expected. | **18/20=90%**. |
| Expected evaluations | Count từ registry/rule schedule, kể cả không có attempts. | **14**. |
| Rule execution completion | SUCCEEDED / expected evaluations. | **10/14≈71,43%**. |
| Rule execution failure fraction | FAILED infra / expected evaluations. | **2/14≈14,29%**. |
| Dependency-not-ready fraction | BLOCKED / expected evaluations. | **2/14≈14,29%**. |
| Proven rule verdict coverage | PASS+DATA_FAIL / expected evaluations. | **8/14≈57,14%**. |
| Partial/unproven fraction | PARTIAL_UNPROVEN / expected evaluations. | **2/14≈14,29%**. |
| Data failed check fraction | DATA_FAIL / expected evaluations. | **5/14≈35,71%**. |
| Fully passed check fraction | PASS / expected evaluations. | **3/14≈21,43%**. |
| Critical gate completeness | Required rule outputs verified and eligible for decision / required. | **0 fully releasable product scopes**. |

**Không gọi `5/14` là tỷ lệ bản ghi dữ liệu sai.** Nó là tỷ lệ **check runs** cho outcome DATA_FAIL; bản thân các checks có grain khác nhau, nên không phản ánh record-level error rate.

### 10.3. SLO ví dụ và cách tránh tối ưu sai

Một tổ chức có thể đặt SLO *minh họa*:

```text
Evaluation platform availability:
  >=99.9% of expected required evaluations
  commit valid result or explicit terminal blocker
  by evaluation deadline.

Rule execution health:
  >=99% of attempted evaluations finish successfully
  within their per-rule runtime budget.

Source manifest readiness:
  >=99.5% of expected source snapshots final by due time.

Data-quality timeliness:
  required critical gate decision available within
  10 minutes after source cutoff (except approved holds).
```

SLO **phải định nghĩa mẫu số và phân biệt successful evaluation khỏi explicit blocker**. Nếu SLO platform chỉ cần ghi `NOT_EVALUATED_INFRA` là “thành công” thì hệ thống có thể đáp ứng99,9% dù không thực thi rule nào. Nên có **hai SLI**: **control-plane reporting completeness** và **rule execution success**. Mục đích là đo cả độ quan sát và khả năng thực sự kiểm dữ liệu.

### 10.4. Các loại thời gian phải lưu

```text
source_event_time
source_snapshot_finalized_at
evaluation_due_at
attempt_started_at
attempt_finished_at
result_committed_at
decision_published_at
consumer_acknowledged_at
as_of / reference_as_of
```

Từ đó tính:

\[
\begin{aligned}
\mathrm{RunLatency}&=\mathrm{finishedAt}-\mathrm{startedAt},\\
\mathrm{ResultLag}&=\mathrm{committedAt}-\mathrm{dueAt},\\
\mathrm{DecisionLag}&=\mathrm{publishedAt}-\mathrm{sourceCutoff},\\
\mathrm{SourceAge}&=\mathrm{asOf}-\max(\mathrm{eventTime}).
\end{aligned}
\]

Một check chạy nhanh nhưng bắt đầu trễ hàng giờ vẫn không đáp ứng consumer SLA. Ngược lại, source chậm không đồng nghĩa evaluator chạy lỗi.

### 10.5. Alert routing theo fault domain

| Finding | Người nhận đầu tiên | Ví dụ runbook |
|---|---|---|
| `DATA_FAIL_REQUIRED_CUSTOMER` | Producer/data steward | Sửa upstream field, backfill, validate A03/A08. |
| `DATA_FAIL_SOURCE_INCOMPLETE` | Producer + ingestion owner | Manifest B09/B10, offsets/parse logs. |
| `DATA_FAIL_AMOUNT` | Business domain owner | Kiểm transaction B04 và source authority. |
| `DATA_FAIL_UNIQUE` | Data owner/entity-resolution | Kiểm A06/A07 cùng order no. |
| `DATA_FAIL_FRESHNESS` | Source liveness/on-call | B latest event age40m. |
| `NOT_EVALUATED_INFRA_HTTP_503` | Reference service/platform | Service health, retry/circuit breaker. |
| `NOT_EVALUATED_INFRA_TIMEOUT` | DQ engine/warehouse | Query plan/resource/locks, budget. |
| `NOT_EVALUATED_DEPENDENCY` | Reference/target data owner | Snapshot readiness, finality/cutoff. |
| `NOT_EVALUATED_JOB_MISSING` | Orchestrator/on-call | Scheduler/watchdog/worker heartbeat. |

On-call ACK **không** biến một quality finding thành PASS. Các incidents có lifecycle riêng: `OPEN,ACKNOWLEDGED,MITIGATING,RECOVERED,VERIFIED_CLOSED`. Đóng incident đòi bằng chứng kiểm lại và consumer impact assessment, không chỉ service dashboard xanh.

### 10.6. Tránh alert storm và double-count

Một outage reference HTTP503 có thể ảnh hưởng 500 tenant/rule checks. Nên:

- Giữ **500 expected check states** để audit và đúng denominator.
- Nhóm operations alert theo `dependency_service+error_signature+first_seen_window`.
- Throttling/paging theo severity, không tạo 500 pager alerts giống nhau.
- Liên kết các affected evaluation IDs vào **một parent incident**.
- Khi service hồi phục, re-evaluate từng required rule đúng snapshot; không tự cho tất cả PASS.

Một DATA_FAIL record A03 lặp lại qua ba retries trên **cùng immutable snapshot** là **một finding** với nhiều attempts, không ba bản ghi mới bị lỗi.

### 10.7. Dashboard tối thiểu

Một dashboard tốt có ít nhất ba vùng **thông tin**, không cần một “score” tổng duy nhất:

```text
DATA QUALITY
  proven FAIL checks: 5
  source manifest coverage: 18/20
  confirmed bad event IDs: A03,A08,B04
  missing source IDs: B09,B10
  duplicate member IDs: A06,A07
  freshness: A15m PASS, B40m FAIL

EVALUATION HEALTH
  expected checks: 14
  completed with evidence: 10
  not evaluated due infra: 2
  not evaluated due dependency: 2
  partial/unproven: 2
  last success & job/watchdog heartbeat

PUBLICATION / INCIDENTS
  decision: HOLD
  critical blockers: data + infra + dependency
  affected source snapshots & consumers
  owner and incident links
```

**Hiển thị số và nhãn**, không thể hiện một ô xanh “quality 100%” khi system runner không chạy. Dashboard cũng phải phân quyền tenant/source, không lộ PII trong raw witness IDs hoặc incident payload.

### 10.8. Synthetic canaries và kiểm thử evaluator

Có thể dùng **canary dataset cố định** riêng (không dùng production PII) gồm:

- Một record thiếu field yêu cầu.
- Một record amount≤0.
- Một cặp business-key duplicate.
- Một record hợp lệ.
- Một manifest expected ID cố ý không xuất hiện.
- Một dependency mock trả `503`.
- Một reference snapshot `NOT_FINAL`.
- Một SQL handler tạo timeout có giới hạn kiểm thử.

Canary phải xác nhận:

```text
DATA_FAIL is detected with exact reason/witness.
PASS requires completed coverage.
INFRA failure never becomes violation_count=0.
DEPENDENCY not ready never becomes data violation.
JOB_NOT_STARTED is caught by independent watchdog.
```

**Tối ưu hệ thống kiểm tra mà không chạy canary/negative tests có thể khiến pipeline nhanh hơn nhưng bỏ qua lỗi thật.**

### 10.9. Phân biệt precision của error rates

Ví dụ B/AMT:

```text
observed canonical events  = 8
confirmed invalid amount  = 1
observed-subset fail rate   = 1/8 = 12.5%
expected source events     = 10
unknown unobserved events  = 2
```

Nếu mỗi expected event có một kết quả nhị phân amount-invalid (và manifest/source identity đáng tin), tỷ lệ full population nằm trong khoảng **[1/10,3/10]=[10%,30%]** khi chưa kiểm B09/B10. Đây là **deterministic partial-identification bound**, không phải 95% CI. Dữ liệu hiện có đủ chứng minh **FAIL zero-tolerance** nhưng chưa cho biết exact total invalid count.

Với B/REQ, 0 confirmed NULL trong8 records, full rate có thể ở **[0%,20%]**. Không tự công bố **0%** lỗi toàn nguồn.

### 10.10. Phần trăm availability và quality không nên gộp

Giả sử `quality_pass_checks=3`, `execution_success_checks=10`. Một dashboard hiển thị “30% quality pass among executed” có thể tính **3/10=30%**, nhưng nó lẫn:

- 5 checks DATA_FAIL.
- 2 checks PARTIAL_UNPROVEN.
- 4 checks không được thực thi thành công.

Không lấy `3/10` làm benchmark với một hệ thống khác có mix checks khác nhau. Muốn so sánh, cần chuẩn hóa **rule criticality, source scope, expected counts, deadlines, excluded states và severity weights**, đồng thời công bố SLI riêng.

## 11. Runbook tình huống: điều gì cần sửa trước?

### 11.1. A/REQ: check chạy xong và thấy hai bản ghi NULL

Evidence:

```text
tenant=A
expected=10,observed=10,assessed=10
rule=CUSTOMER_REQUIRED
execution=SUCCEEDED
quality=DATA_FAIL
violations=[A03,A08]
```

Runbook:

1. Đóng băng source snapshot/rule version và lấy evidence refs của A03/A08.
2. Kiểm `NULL` là field missing thật, không phải transformation mapping hoặc consumer role che field.
3. Kiểm source serializer/producer schema và recent deployment; xác định two true defective events.
4. Mở source data issue cho owner, không gán lỗi cho warehouse vì query đã hoàn thành.
5. Repair bằng source-authoritative correction/replay, không sửa số đếm trong DQ result.
6. Re-run trên updated snapshot; giữ historical failing run và consumer impact.

Nếu một record đã sửa ở snapshot mới, **A/REQ phiên bản run cũ vẫn DATA_FAIL tại as-of cũ**. Không thay evidence để hợp thức hóa lần phát hành trước.

### 11.2. A/REF: HTTP 503 từ dịch vụ tham chiếu

Evidence:

```text
source events A10/10 are visible
rule=CUSTOMER_REFERENCE_EXISTS
lookup service HTTP503
no trustworthy reference join output committed
```

Runbook:

1. Xác minh status503, request ID, service endpoint/version và scope tenant A.
2. Kiểm dependency health, connection pool, gateway, rate limit và recent deploy.
3. Không tạo `invalid_reference_count=10` chỉ vì 10 lookups không thành công.
4. Ghi `NOT_EVALUATED_INFRA`, violation count **NULL**, HOLD required gate.
5. Retry có giới hạn/jitter/circuit breaker, giữ source and reference snapshot IDs.
6. Khi service trả kết quả đáng tin, re-evaluate; **chỉ lúc đó** mới quyết định records nào reference invalid.

**HTTP 503 có thể xuất phát từ ứng dụng tham chiếu, gateway hoặc resource saturation**; không khẳng định root cause trước khi có traces.

### 11.3. A/RECON: target manifest chưa final

Đây **không phải timeout** và không thể dựa vào `target_amount=0` mặc định.

1. Kiểm target data product readiness, `manifest_id,expected_partitions,watermark,as_of`.
2. Nếu target chưa final, ghi `NOT_EVALUATED_DEPENDENCY`, `execution=NOT_STARTED`.
3. Chờ signed readiness signal hoặc deadline; tránh polling/retry nóng.
4. Nếu quá deadline, mở dependency SLA incident, vẫn không tự gọi “amount mismatch”.
5. Khi target final, đối soát trên compatible snapshots và control totals.

Nếu source sum1550 và target **không có báo cáo**, không thể nói diff1550. “Không có target” khác “target hợp lệ có amount0”.

### 11.4. B/COV: manifest expected10 nhưng received8

Evidence:

```text
expected B01..B10 (final manifest)
canonical observed B01..B08
missing B09,B10
presence coverage = 8/10 = 80%
```

Runbook:

1. Verify manifest signer/version, canonical event identity, cutoff và scope B.
2. Kiểm producer đã tạo B09/B10 hay bị transport/parse/quarantine/drop.
3. Kiểm liệu source transaction hoặc commit visibility có bị trễ sau as-of.
4. Ghi `DATA_FAIL_SOURCE_INCOMPLETE` cho source-presence control khi manifest đúng.
5. Đồng thời giữ `PARTIAL_UNPROVEN` cho B/REQ và B/UNIQ vì 0 lỗi trong8 không chứng minh10.
6. Backfill/replay với idempotent receipt IDs; re-evaluate dependents trên **snapshot mới**.

**Không** gán ngay producer làm root cause: có thể ingestion dropped two events. Nhưng **dữ liệu đến consumer thiếu** được chứng minh theo expected manifest.

### 11.5. B/AMT: một lỗi thật dù source chưa đủ

`B04 amount=-5` là witness. Với zero tolerance:

- Quality verdict **DATA_FAIL**, không phải NOT_EVALUATED.
- `observed_n=8,expected_n=10,confirmed_invalid_n=1`.
- Observed-subset rate=12,5%; full population invalid count chưa biết.
- Không gán thêm hai missing events là amount-invalid mà không có payload.
- Dùng nguồn/transaction authority để sửa B04, đồng thời xử lý missing B09/B10 trước full-pass.

Một DATA_FAIL **có thể sống cùng trạng thái source partial**; data validity và source completeness không được ép vào một enum “một lý do duy nhất” ở cấp run.

### 11.6. B/UNIQ: zero observed duplicates chưa phải PASS

Nếu B01..B08 đều có order numbers khác nhau nhưng B09/B10 chưa nhận, chúng có thể trùng với một key đã thấy. Vì vậy:

```text
observed duplicate groups=0
eligible observed events=8
expected source IDs=10
full uniqueness state=PARTIAL_UNPROVEN
```

Không cho một sketch/sampling estimate hoặc `COUNT(DISTINCT)` trên8 events thay thế bằng chứng full source. Khi B09/B10 được backfill, re-group all current logical events; có thể lúc đó PASS hoặc DATA_FAIL.

### 11.7. B/FRESH: sự kiện mới nhất trong kho đã quá SLA

Rule kiểm **latest valid visible event timestamp**:

```text
as_of=10:10, latest visible event B08=09:30
age=40 minutes
max allowed age=30 minutes
```

Đây là **DATA_FAIL của source liveness/timeliness contract**; không tự suy “mọi business events ở producer đều cũ”. Kiểm event-time vs ingestion-time, producer heartbeat, watermark và missing B09/B10. Nếu system of record chứng minh đã gửi event mới nhưng ingest bị drop, căn nguyên nằm ở transport/ingest; **consumer visible freshness** vẫn chưa đạt.

### 11.8. B/RECON: SQLSTATE 57014 timeout

Evidence:

```text
rule=RECONCILE_CONTROL_TOTAL
attempt started; no committed compare result
SQLSTATE=57014, message indicates statement timeout
execution=FAILED
quality=NOT_EVALUATED_INFRA
confirmed_violations=NULL
```

Runbook:

1. Xác minh app/query/warehouse logs có thật sự là **statement timeout** (57014 cũng có thể do cancel).
2. Gắn `attempt_id,query_digest,plan,source_snapshot,resource metrics`.
3. Kiểm indexes/partitions, query plan, skew, locks, concurrency và resource limits.
4. Không nói control total mismatch khi **chưa có compare result**.
5. Optimize hoặc retry bounded theo policy, giữ same source and target snapshots.
6. Nếu vượt evaluation deadline, gate HOLD và incident platform; nếu sau đó chạy thành công trên snapshot khác, ghi evaluation mới.

### 11.9. Khi scheduler hoàn toàn không chạy

Nếu không có cả `dq_execution_attempt` và `dq_rule_result`:

- Watchdog độc lập phát hiện `expected_evaluation.due_at<=watchdog_as_of`.
- Xem scheduler/control-plane heartbeat, lease, queue backlog và IAM.
- Ghi `NOT_EVALUATED_JOB_MISSING`, **không** để rule biến mất khỏi mẫu số.
- HOLD required release, báo orchestrator owner.
- Khi phục hồi, re-run với pinned source snapshot nếu còn sẵn; không đổi historical as-of result.

Không dựa vào “dashboard không thấy exception” để kết luận platform ổn khi **worker chưa từng chạy**.

### 11.10. Khi một retry sau đó PASS

Giả sử sau timeout, B/RECON attempt2 chạy xong và đối soát đúng trên **SYN-SNAPSHOT-20261209-1010**:

```text
attempt1: FAILED, NOT_EVALUATED_INFRA
attempt2: SUCCEEDED, PASS, same pinned snapshots
evaluation current outcome after verified commit: PASS
historical attempts include one timeout
```

Nếu B/AMT vẫn DATA_FAIL và B/COV vẫn missing, **publication toàn run vẫn HOLD**. Đừng báo “pipeline recovered” rồi tự thay các data failures. Nếu retry dùng một source snapshot mới, tạo/link một **evaluation version khác**, không điền PASS lùi vào run cũ.

### 11.11. Post-incident review có ích

RCA cần trả lời:

```text
which data product/tenant/window was affected?
which expected checks were missing, blocked, or failed?
which DATA_FAIL witnesses are independently verified?
what was source / reference / rule / attempt snapshot?
when was first detection vs actual incident onset?
which consumer datasets had been published?
was any false PASS issued when runner was down?
was retry idempotent, bounded and using pinned snapshots?
how long was time-to-detect/time-to-recover?
what code/runbook/monitoring change prevents recurrence?
who approved corrective/exception actions?
```

**Không đóng RCA chỉ vì query cuối cùng đã chạy xanh**. Nếu dữ liệu sai đã được phát hành, cần lineage và consumer correction/reconciliation để khôi phục tính đúng đắn đầu-cuối.

## 12. Những anti-patterns khiến lỗi hạ tầng bị gọi nhầm là lỗi dữ liệu

### 12.1. `catch(Exception) { return 0; }`

```java
// SAI: query lỗi được trình bày như 0 violations.
int countBadRows() {
    try {
        return queryBadRows();
    } catch (Exception e) {
        return 0;
    }
}
```

Hệ quả: HTTP503, timeout hoặc truy vấn sai schema làm dữ liệu “100% sạch”. Cách đúng là trả result có `execution_state=FAILED`, `quality_outcome=NOT_EVALUATED_*`, `violation_n=NULL`, lưu error code và để gate HOLD theo criticality.

### 12.2. `catch(Exception) { return 1; }`

Cách này tránh false green nhưng tạo **false data accusation**. SQL syntax error chưa chứng minh có một record nào sai. Nếu mục tiêu là chặn phát hành, **HOLD vì chưa đánh giá** đã đủ; không cần bịa ra một violation count1.

### 12.3. Dùng exit code của quality-check command làm dữ liệu verdict

Một chương trình có thể exit nonzero vì:

- Rule chạy xong tìm DATA_FAIL và chủ động exit để block CI.
- Runtime crash trước khi chạy rule.
- Syntax/permission/connection error.
- Orchestrator killed job sau timeout.

Không thể chỉ dùng `exit_code !=0` để phân loại lỗi dữ liệu. Cần **structured rule result và attempted execution evidence**.

### 12.4. `COUNT(*)=0` trên bảng findings được coi là PASS

Nếu DQ job không chạy, bảng findings trống. Lấy `COUNT(*)=0` rồi báo quality tốt là **absence-of-evidence fallacy**. Phải anti-join **expected checks→committed results** với độc lập schedule, và verify run completion.

### 12.5. Dùng một `null` cho mọi mục đích

Một `customer_id=NULL` là **data value failure**. Một `violation_count=NULL` khi chưa chạy là **unknown count**. Một `reference_id=NULL` sau lookup có thể là business mismatch **nếu reference snapshot verified** hoặc **NOT_EVALUATED** nếu reference unavailable. Không trộn các ý nghĩa chỉ vì SQL đều có ba giá trị.

### 12.6. Mọi HTTP 404/503 đều được coi là “customer không tồn tại”

`404` có thể là lookup key absent (data FAIL) hoặc endpoint/schema route sai (infra/config), tùy hợp đồng API. `503` thường biểu thị dịch vụ unavailable, không là chứng cứ customer missing. Cần `lookup_request_id,response_semantics,service_version,reference_snapshot` và source authority trước khi phân loại.

### 12.7. SQLSTATE `23505` luôn là bằng chứng business duplicate

Unique violation có thể xuất phát từ:

- Source ghi hai business entities cùng key.
- Broker retry và write không idempotent.
- Unique constraint sai tenant/grain.
- Concurrent writes cùng business key.

Phải điều tra exact key/transaction/source identity và constraint semantics trước khi gắn `DATA_FAIL_UNIQUENESS`. Dù DB bảo vệ integrity, không nên silent discard rejected events.

### 12.8. Dùng partial cursor sau timeout

Một query có thể stream rows rồi lỗi trước khi hoàn tất. Nếu runner lấy các rows đã đọc được và tính `zero violations` hoặc `source_observed_n`, kết quả **không đủ population**. Chỉ commit outcome sau khi:

```text
query finished without error
all required result rows consumed
snapshot and reference versions verified
coverage/conservation invariants checked
evidence committed atomically/with durable contract
```

### 12.9. Retry từ snapshot mới nhưng giữ evaluation ID cũ

R1 chấm lúc10:10 thấy B09/B10 missing. R2 chấm lúc11:00 đã backfill B09/B10. Nếu R2 ghi PASS vào result của R1, mất SLA/history và sai as-of semantics. Cần versioned evaluation, stable source snapshot ID và linkage correction.

### 12.10. Coi dependency not-final là “data mismatch”

A/RECON chưa có target control total. Phép trừ `source_sum−COALESCE(target_sum,0)` sẽ cho chênh lệch giả. Không có target snapshot không có nghĩa target amount0. Phải ghi **NOT_EVALUATED_DEPENDENCY**.

### 12.11. Coi `PARTIAL_UNPROVEN` là PASS có điều kiện

B/REQ không thấy NULL trên8 events nhưng 2 IDs expected vắng. Không thể nói “0% customer-null toàn B”. Có thể công bố **0/8 observed** và full unknown interval, nhưng critical gate vẫn HOLD trừ khi policy có exception rõ.

### 12.12. Nhận source manifest do chính bảng observed tạo

Nếu source missing B09/B10 mà expected list dựng từ observed IDs, “coverage” sẽ thành8/8=100%. Expected source phải độc lập và versioned; một report sai manifest có thể che cả quality failures và runner outages.

### 12.13. Đếm physical retries làm đủ source coverage

20 physical receipts trong fixture **bằng** 20 expected IDs một cách tình cờ, nhưng B vẫn thiếu2 canonical events. Nếu dùng raw COUNT để so expected, bạn sẽ báo source đủ100% sai. Deduplicate verified transport retries và so **identity sets**, không chỉ tổng rows.

### 12.14. Gộp mọi lỗi vào một incident `DATA_BAD`

Golden có5 DATA_FAIL,2 INFRA,2 DEPENDENCY và2 PARTIAL. Nếu chỉ mở một incident “data bad”, platform không sửa timeout/reference503, data steward không biết A03/A08 cần sửa gì, downstream không biết giữ những partitions nào. Dùng **parent run incident + typed child causes/owners**, dedupe theo nguồn gốc.

### 12.15. Coi việc service phục hồi là tất cả checks đã PASS

Sau khi HTTP503 hết, A/REF **cần thực sự chạy lookup** trên reference snapshot phù hợp. Sau khi query B/RECON chạy lại, nó có thể phát hiện data mismatch. Hết lỗi thực thi là điều kiện cần để đánh giá, **không tự cung cấp một quality PASS**.

### 12.16. Bỏ qua bảo mật khi log “lỗi dữ liệu”

Raw values, customer IDs, reference keys và SQL parameters có thể chứa thông tin nhạy cảm. Khi incident infra, đừng in toàn bộ source rows để debug. Lưu **restricted evidence refs, query digest, redacted context, tenant scope, audit access**. Một số lỗi platform có thể là sự cố security/access cần xử lý riêng.

### 12.17. Chỉ đo `quality_fail_count` mà không đo heartbeat

Khi worker chết, `quality_fail_count` có thể giữ0 vì không có output mới. Cần `expected_run_count,started_count,completed_count,heartbeat_age,missing_result_count,last_committed_at` và một watchdog **không phụ thuộc** vào pipeline đang được giám sát.

### 12.18. Nới thời gian timeout để “giấu” lỗi thay vì cải tiến

Tăng timeout vô hạn có thể khiến query không bao giờ trả result trước publication deadline. Trước khi thay `statement_timeout` cần đo query plan, skew, locks, I/O, concurrency và data volume; benchmark hiệu năng đi cùng **correctness parity trên snapshot/cutoff**. Không cho query “chạy lâu hơn” đồng nghĩa kiểm dữ liệu thành công.

### 12.19. SQL và Java dùng rule version khác nhau

Nếu SQL coi `amount>=0` hợp lệ còn Java yêu cầu `amount>0`, hai engines có thể báo khác nhau mà không có lỗi hạ tầng. Đây là **rule semantics/configuration drift**. Ghi `rule_version,predicate_hash,normalization_version,source_snapshot` và chạy shared golden tests.

### 12.20. Một dashboard chỉ còn màu xanh vì `NOT_APPLICABLE` bị loại

Nếu tất cả required checks bị gắn `NOT_APPLICABLE` tự động khi có outage, mẫu số sẽ giảm đến0 và quality 100%. `NOT_APPLICABLE` cần **business policy/explicit schedule exemption có authority**, không là fallback khi query fail. Nếu evaluator không biết áp dụng hay không, dùng `NOT_EVALUATED`.

## 13. Bài thực hành

Các bài 1–9 dùng **golden snapshot mục 4**, trừ khi câu hỏi ghi rõ **biến thể độc lập**. Bài 10 là bài thiết kế. Mọi lời giải cần nêu **grain, expected/observed/assessed, execution, quality outcome, root-cause category, witness và publication decision**. Đừng tự đổi con số golden khi trả lời một tình huống khác.

### Bài 1 — Phân loại đúng lỗi dữ liệu và lỗi kiểm tra

1. SQL chạy xong đủ10 records, tìm `amount=-5`: execution và quality outcome?
2. SQL statement timeout trước khi commit: có được trả `DATA_FAIL` không?
3. HTTP503 từ customer lookup: có chứng minh customer ID không tồn tại không?
4. Reference snapshot chưa final: nên chấm `NOT_EVALUATED_INFRA` hay `NOT_EVALUATED_DEPENDENCY`?
5. Java evaluator không được scheduler khởi chạy: watchdog phát hiện thế nào?
6. Source manifest expected10, observed8: đây là lỗi gì và chưa chứng minh điều gì?
7. Source intentionally empty và signed manifest expected0: có nên chấm mọi rule PASS không?
8. `customer_id=NULL` và `violation_count=NULL` khác nhau thế nào?
9. `SQLSTATE 23505` luôn đồng nghĩa hai business orders là duplicate thật không?
10. Một DQ job exit code1 có đủ để kết luận dữ liệu sai không?

### Bài 2 — Golden fixture, witness IDs và trạng thái chính xác

1. Hai tenants có bao nhiêu expected IDs mỗi tenant và tổng?
2. Có bao nhiêu physical receipts, canonical logical events và verified retries?
3. Liệt kê source IDs bị thiếu và tính source coverage theo scope B và toàn bộ.
4. Liệt kê event IDs có `customer_id=NULL`.
5. Event nào có amount sai? Lỗi cụ thể là gì?
6. Nhóm order_no nào trùng, gồm những event IDs và bao nhiêu affected/extra?
7. Latest visible event timestamp của A và B? Tính ages ở10:10.
8. Liệt kê **chính xác 14 outcomes** theo tenant/rule.
9. Đếm PASS,DATA_FAIL,PARTIAL,INFRA,DEPENDENCY.
10. Golden publication decision là gì và vì sao?

### Bài 3 — Tính metrics và không đổi mẫu số

1. Rule execution success fraction là bao nhiêu?
2. Proven verdict fraction (PASS+DATA_FAIL) là bao nhiêu?
3. Infrastructure-not-evaluated fraction là bao nhiêu?
4. Dependency-not-ready fraction là bao nhiêu?
5. Fully passed check fraction là bao nhiêu? Có nên gọi đó là global quality score?
6. B/REQ có0 lỗi trong8 observed; giới hạn có thể có về số NULL trong10 expected?
7. B/AMT có1 lỗi trong8 observed; giới hạn về số amount-invalid trong10 expected?
8. Tính observed-subset rate của B/AMT và phân biệt với full-population rate.
9. Giải thích vì sao 20 physical receipts **không** chứng minh source coverage100%.
10. Có thể cộng các violation counts của COV,REQ,UNIQ,FRESH thành “số records sai” không?

### Bài 4 — PostgreSQL expected-vs-observed và signal classification

1. Vì sao `expected_ids` được tạo từ `tenant_manifest`, không từ `originals`?
2. `LEFT JOIN` giúp phát hiện missing IDs nào ở B?
3. Vì sao phải canonicalize exact retries trước khi tính `observed_n`?
4. Nếu `identity_profile.payload_variants>1`, được tự chọn one version và PASS không?
5. Vì sao `COUNT(*) FILTER(WHERE amount<=0)` không nên chạy trực tiếp trên raw retries nếu cần logical counts?
6. Tại sao SQL statement bị timeout không thể tự hoàn thành CTE `classified` để ghi failure row?
7. `control_evidence` trong SQL có phải real runtime observations không?
8. Vì sao B/REQ là `PARTIAL_UNPROVEN` thay vì PASS?
9. B/AMT vẫn là DATA_FAIL dù B missing2 IDs — chứng minh bằng rule semantics.
10. Nêu hai cách SQL anti-join sai có thể che missing IDs hoặc gây false results.

### Bài 5 — Java typed results và regression tests

1. Tại sao `CheckResult` cần cả `execution`, `outcome` và `confirmedViolations`?
2. Vì sao `confirmedViolations=null` của B/RECON đúng hơn `0`?
3. Hàm `canonicalize` có trách nhiệm gì đối với same-event retry?
4. Tại sao `Map<Identity,Event>` trong fixture **chưa** là code hoàn chỉnh cho production CDC revisions?
5. `goldenOracle` kiểm những gì ngoài tổng số14?
6. `missingProbeNegativeTest` đang ngăn false green loại nào?
7. `conflictNegativeTest` đưa vào lỗi gì và vì sao không được coi là retry?
8. Nếu worker bắt `SQLException` và trả0, test nào nên FAIL?
9. Nếu Java tính B/UNIQ PASS, thiếu điều kiện gì?
10. Khi Java phát hiện lỗi dữ liệu, có nên ném một exception làm mất witness IDs không?

### Bài 6 — Retry, timeout và idempotency

1. A/REF HTTP503 có thể retry thế nào cho an toàn?
2. Vì sao A/RECON target not-final không nên retry nóng liên tục?
3. B/RECON có SQLSTATE57014: cần kiểm gì để biết chắc statement timeout?
4. Một DATA_FAIL confirmed có cần retry liên tục cho tới khi PASS không?
5. Hai attempts cùng evaluation nhưng hai snapshots khác nhau có thể gộp metrics không?
6. Phân biệt `evaluation_id` và `attempt_id`.
7. Một finding B04 xuất hiện qua ba retries cùng snapshot, số business findings nên là bao nhiêu?
8. Nếu job ACK broker trước khi commit quality result, có thể xảy ra điều gì?
9. Khi circuit breaker mở, những checks nào vẫn chạy độc lập được?
10. Khi retry sau outage thành công, historical attempt failure có được xóa không?

### Bài 7 — Watchdog, SLO và incident response

1. Vì sao bảng findings rỗng không đủ làm bằng chứng quality PASS?
2. Để biết job không chạy, cần join hai kho dữ liệu nào?
3. Expected evaluation có `due_at<=watchdog_as_of` nhưng không có attempt/result; classification?
4. Nếu rule có attempt FAILED nhưng chưa có committed result, watchdog/triage nên làm gì?
5. Viết hai SLIs phân biệt reporting completeness và rule execution health.
6. Trong golden, source presence coverage khác rule execution success thế nào?
7. Khi 500 checks cùng chịu reference HTTP503, nên có bao nhiêu check states và cách gộp alert?
8. Vì sao ACK incident không biến DATA_FAIL thành PASS?
9. Khi một source incident làm dữ liệu thiếu và làm rule partial, owner nào cần phối hợp?
10. Cần đo những timestamp nào để có time-to-detect và deadline lag?

### Bài 8 — Quality gates và quyết định phát hành

1. Nếu mọi required checks PASS và source manifests full, gate có thể quyết định gì?
2. Nếu một required check `NOT_EVALUATED_INFRA` nhưng không có confirmed DATA_FAIL, gate mặc định?
3. Nếu đã có DATA_FAIL đồng thời 4 checks chưa hoàn tất, có nên che các unfinished checks không?
4. B/AMT DATA_FAIL trên observed subset8/10: quality outcome và full coverage state có mâu thuẫn không?
5. A có source coverage100%, có đủ để release A không?
6. Giả sử A/REF service phục hồi nhưng chưa thực hiện lookup: outcome đã là PASS chưa?
7. `NOT_APPLICABLE` khác `NOT_EVALUATED` thế nào về phê duyệt?
8. Khi partial release được phép, những thông tin bắt buộc phải giữ là gì?
9. Có được sửa `DATA_FAIL` thành PASS vì một incident được ACK không?
10. Khi re-run trên snapshot mới được PASS, xử lý result lịch sử thế nào?

### Bài 9 — Anti-patterns, security và canary

1. `catch(Exception){return 0;}` gây false-positive hay false-negative về data quality?
2. `catch(Exception){return 1;}` có giải quyết tận gốc phân loại không?
3. Vì sao `SQLSTATE 42501` nên là access/config issue thay vì business invalid?
4. Một SQL JOIN reference có hai rows match làm `COUNT(*)` nhân đôi, phải kiểm gì?
5. Nếu query trả một vài rows rồi timeout, có thể dùng partial cursor để công bố PASS không?
6. Nếu code thay unready target amount bằng0, nó có thể tạo ra lỗi giả nào?
7. Canary cần có ít nhất bốn trường hợp độc lập nào?
8. Vì sao cần masking, restricted evidence refs và tenant ACL cho logs?
9. Nếu SQL và Java dùng `amount>=0` versus `amount>0`, lỗi thuộc tầng nào?
10. Một optimizer làm query nhanh hơn nhưng bỏ missing B09/B10; chấp nhận deploy không?

### Bài 10 — Thiết kế vận hành và cải tiến DATA_QUALITY end-to-end

Giả sử công ty có batch orders hằng giờ, customer reference từ dịch vụ khác, amount reconciliation hàng ngày và Java validators chạy trên nhiều workers. Hãy:

1. Thiết kế taxonomy states đủ phân biệt proven DATA_FAIL, infra, dependency, partial, not-due và not-applicable.
2. Thiết kế source/tenant/rule/grain manifests và snapshot cutoff contracts.
3. Viết SQL outline cho expected source IDs, canonical observations và missing-key evidence.
4. Đề xuất schemas cho expected evaluations, attempts, committed results và publication.
5. Viết Java interface/result types bảo vệ exception không biến thành PASS.
6. Thiết kế retry/backoff/circuit breaker và idempotency keys.
7. Định nghĩa release gates cho CRITICAL và WARN cùng partial release exception.
8. Đề xuất ít nhất 20 audit fields cho DQ evaluation/incident.
9. Đặt canary, performance/correctness benchmarks, rollback criteria và SLO monitoring.
10. Xây runbook khi cùng lúc source thiếu IDs, customer null, HTTP503 và SQL timeout; chỉ rõ owner, dependencies, evidence và điều kiện đóng incident.

## 14. Đáp án và lời giải chi tiết

### 14.1. Bài 1 — Taxonomy

1. Query thành công, đủ population và tìm `amount=-5` ⇒ `execution=SUCCEEDED`, `quality=DATA_FAIL`, witness ID/amount và rule version phải được lưu.
2. Statement timeout trước commit ⇒ `execution=FAILED`, `quality=NOT_EVALUATED_INFRA`, `violation_n=NULL`. Không có bằng chứng vi phạm cũng không có bằng chứng PASS.
3. HTTP503 cho biết lookup **không sẵn sàng/không hoàn tất**, không chứng minh customer key không tồn tại. Cần service evidence và retry/incident theo policy.
4. Reference snapshot chưa final là **NOT_EVALUATED_DEPENDENCY** (upstream readiness), không tự phân loại SQL/runtime infrastructure failure nếu chưa có attempt thất bại.
5. Independent watchdog có **expected evaluations** từ schedule/registry và anti-join với attempts/results đã commit; một evaluation đến hạn không có output tạo `NOT_EVALUATED_JOB_MISSING`.
6. Nếu manifest verified expected10, observed8, source-presence rule **DATA_FAIL** cho hai IDs thiếu. Các checks không thấy lỗi trên observed8 **chưa** chứng minh quality của hai records chưa đến.
7. Signed expected0 theo lịch có thể là `NOT_APPLICABLE_EXPECTED_EMPTY`; các rules về source manifest/empty-batch health có thể có verdict riêng. Không tự tạo “100% PASS” cho tất cả predicates có mẫu số0.
8. `customer_id=NULL` là value của record đã nhìn thấy và có thể chứng minh `FAIL_REQUIRED`. `violation_count=NULL` là **không biết số lỗi** vì check chưa hoàn tất; không được `COALESCE(...,0)` để mở gate.
9. `SQLSTATE 23505` chỉ nói một unique constraint bị vi phạm tại write; cần kiểm constraint scope, source identity, retries và competing transactions để phân biệt data duplicate với idempotency/config bug.
10. Không. Exit code1 có thể là DATA_FAIL được gửi để block CI, cũng có thể là SQL/Java crash, hết quyền, timeout. Cần structured execution/result/evidence metadata.

### 14.2. Bài 2 — Golden facts và 14 outcomes

```text
source = SYN_ORDERS
expected IDs: A01..A10 + B01..B10 = 20
observed canonical: A01..A10 + B01..B08 = 18
missing source IDs: B09,B10
physical receipts: 20 = 18 originals + 2 verified retries
retry source IDs: A02,B03
A customer missing: A03,A08
B amount invalid: B04 (-5)
A duplicate business key: AO-006 → A06,A07
duplicate groups=1,affected=2,extra=1 (in tenant A)
latest valid visible event A=09:55,age15m
latest valid visible event B=09:30,age40m
as_of=10:10,threshold30m
```

Source coverage: A=10/10=**100%**, B=8/10=**80%**, toàn nguồn=18/20=**90%**.

| Scope | COV | REQ | AMT | UNIQ | REF | FRESH | RECON |
|---|---|---|---|---|---|---|---|
| **A** | PASS | **DATA_FAIL** | PASS | **DATA_FAIL** | **NOT_EVALUATED_INFRA** | PASS | **NOT_EVALUATED_DEPENDENCY** |
| **B** | **DATA_FAIL** | **PARTIAL_UNPROVEN** | **DATA_FAIL** | **PARTIAL_UNPROVEN** | **NOT_EVALUATED_DEPENDENCY** | **DATA_FAIL** | **NOT_EVALUATED_INFRA** |

Tổng **PASS3 + DATA_FAIL5 + PARTIAL2 + INFRA2 + DEPENDENCY2=14**. Publication **HOLD** vì có cả proven data violations và required checks chưa đánh giá/không đủ phạm vi.

### 14.3. Bài 3 — Denominators và bounds

| Câu | Phép tính | Đáp án và cách gọi đúng |
|---|---|---|
| Execution success | 10/14 | **71,43% expected rule checks** thực thi thành công với evidence. |
| Proven PASS/FAIL | 8/14 | **57,14%** checks có verdict chứng minh theo rule. |
| Infra not evaluated | 2/14 | **14,29%** expected checks. |
| Dependency blocked | 2/14 | **14,29%** expected checks. |
| Fully PASS | 3/14 | **21,43%** expected checks; **không** tự gọi global quality score. |

B/REQ: 0 confirmed null trong8 events; missing2 expected, nên full invalid count thuộc **[0,2]**, rate **[0%,20%]** trên expected10 nếu outcomes nhị phân và manifest chính xác.

B/AMT: B04 là một confirmed invalid, missing2, nên full invalid count thuộc **[1,3]**, rate **[10%,30%]**. Trên **observed subset**, rate=1/8=**12,5%**. Không gọi12,5% là full source rate. Những khoảng trên là **deterministic partial-identification bounds**, không phải 95% confidence intervals.

20 physical receipts gồm2 deliveries trùng source events A02/B03; chỉ18 canonical event IDs, nên source presence vẫn **18/20=90%**. Raw count tình cờ bằng expected count không phải evidence của completeness.

Không cộng raw violation counts của các rules làm “bad records”: COV đo **missing IDs**, REQ đo record null, UNIQ đo **key-group extra/affected**, FRESH đo **một threshold breach cấp source**. Cùng record còn có thể vi phạm nhiều rules. Muốn distinct bad record IDs, cần join per-event evidence theo identity và định nghĩa overlap.

### 14.4. Bài 4 — PostgreSQL và evidence

1. `tenant_manifest` cung cấp expected source IDs **độc lập**. Nếu tạo expected từ `originals`, B09/B10 không còn tồn tại trong grid nên missing source bị che.
2. `LEFT JOIN expected_ids→canonical` giữ hai hàng B09/B10 với `c.event_id=NULL`; chúng tạo `missing_n=2` và `missing_event_ids=B09,B10`.
3. Raw receipts có A02/B03 lặp; nếu không canonicalize thì có20 physical rows nhưng chỉ18 independent source event IDs, count và grouping dễ nhân sai.
4. `payload_variants>1` cùng event/version là identity integrity conflict; không được chọn một bản và công bố PASS. Quarantine/reconcile source authority trước.
5. Đếm raw receipts có thể nhân physical retries. Chấm rule AMT trên canonical logical events đúng snapshot và giữ retry metrics riêng.
6. Query bị timeout trước commit **không hoàn tất CTE/classified SELECT**; executor/controller khác phải ghi attempt failure ở kênh bền và tạo `NOT_EVALUATED_INFRA`.
7. Không. `control_evidence` là **test fixture giả lập** bốn external statuses; nó không chứng minh kết nối HTTP/SQL thật đã xảy ra.
8. B/REQ có 0 observed customer-null trên8, nhưng expected10 nên **PARTIAL_UNPROVEN**, không đủ để kết luận mọi event đều có customer.
9. B/AMT có `B04 amount−5`, đủ chứng minh zero-tolerance FAIL. Việc thiếu hai events khác chỉ làm **unknown tổng violation_n của full population**, không làm witness B04 mất giá trị.
10. Hai lỗi: **(a)** `INNER JOIN` expected→observed làm missing rows biến mất; **(b)** `NOT IN` với subquery có `NULL` có thể tạo UNKNOWN do SQL three-valued logic. Dùng validated keys/`NOT EXISTS`/`LEFT JOIN` và kiểm source authority.

### 14.5. Bài 5 — Java typed results

1. `execution` nói rule có chạy và hoàn tất chưa; `outcome` nói predicate có chứng minh PASS/FAIL/partial hay không; `confirmedViolations` là count có nghĩa khi check đã thực thi/commit.
2. B/RECON bị timeout, chưa có trustworthy compare result. `null` đúng là **unknown**, `0` sẽ khẳng định một điều chưa biết và có thể tạo false-green.
3. `canonicalize` xác minh same-event payload equality, giảm hai verified physical retries xuống một logical event mỗi ID, giữ thông tin retry count, reject payload conflicts.
4. Fixture một version `v1` mỗi source event; production có CDC revisions, out-of-order, tombstone, source commit LSN, key changes và durable snapshots. Group đơn giản theo eventId không đủ.
5. `goldenOracle` kiểm **14 exact tenant/rule outcomes**, execution compatibility, source counts A10/B8, witness IDs A03/A08,B04,B09/B10,A06/A07, freshness times và HTTP/SQL reason codes.
6. `missingProbeNegativeTest` buộc thiếu external execution reports của REF/RECON gây **MISSING_CONTROL_PLANE_EVIDENCE**, không tự coi như all checks PASS.
7. `conflictNegativeTest` thêm một A02 cùng event/version nhưng amount khác; phải phát hiện `EVENT_IDENTITY_OR_VERSION_CONFLICT` chứ không coi là exact retry.
8. Một negative test cần giả lập SQL/DB timeout rồi assert `execution=FAILED,quality=NOT_EVALUATED_INFRA,violation=null` và release HOLD; code trả0 sẽ FAIL.
9. B/UNIQ chỉ xem8 observed events, source expected10. Thiếu điều kiện **full manifest coverage**; hai events B09/B10 có thể trùng với keys đã thấy.
10. Lỗi dữ liệu thật cần giữ `event_id,reason_code,observed_value_ref,rule_version` trong data finding; có thể block release bằng structured outcome thay vì ném một exception làm mất provenance.

### 14.6. Bài 6 — Retry, timeout và idempotency

1. A/REF HTTP503: dùng bounded retry, exponential backoff có jitter, circuit breaker và `Retry-After` nếu có; pin source/reference snapshot, ghi tất cả attempt IDs, không tạo invalid-customer findings khi lookup chưa thành công.
2. A/RECON target chưa final là **readiness dependency**, không một transient query failure. Chờ signed manifest/watermark hoặc readiness event, có deadline/SLO; nóng lòng retry không tạo target report nhanh hơn.
3. SQLSTATE57014 nói **query canceled**. Để khẳng định do statement timeout, kiểm server/driver message, configured timeout, application cancellation, request/query ID và logs. Không tự gán root cause chỉ từ mã.
4. DATA_FAIL có witness xác minh **không cần retry vòng lặp** để chuyển PASS; producer phải sửa và tạo source correction/revision, rồi re-evaluate trên snapshot mới. Retry cùng snapshot sẽ vẫn thấy lỗi nếu code đúng.
5. **Không.** `expected_n`/`assessed_n` của attempt1 và `violation_n` của attempt2 khác snapshots không tạo một evaluation hợp lệ. Tạo new evaluation version và linkage.
6. `evaluation_id` định danh yêu cầu kiểm **rule×scope×snapshot×as_of×version**; `attempt_id` định danh **một lần thực thi** (có thể nhiều attempts cho cùng evaluation).
7. B04 được xác minh một record data violation, nên trên cùng immutable snapshot có **một data finding**; ba retries tạo history attempts, không nhân ba bad events.
8. ACK trước durable commit rồi process crash có thể khiến broker không gửi lại nhưng rule result mất. Consumer release có thể dựa vào missing/false-green; commit/outbox có idempotency trước ACK.
9. Circuit breaker REF mở **không** cản các rules chỉ dùng source snapshot như COV,REQ,AMT,UNIQ,FRESH. Nhưng required REF còn blocked nên release gate vẫn HOLD.
10. Không. Attempt failure lịch sử vẫn là **operational evidence** và tính vào failure-rate SLI. Sau retry thành công, evaluation hiện hành có thể có trusted result nếu cùng snapshot; không xóa lần timeout.

### 14.7. Bài 7 — Watchdog, SLI và owner

1. Nếu runner không chạy, không có row findings. `COUNT(*)=0` chứng minh **bảng findings rỗng**, không chứng minh dữ liệu sạch.
2. Join **expected evaluation registry** với **committed rule results**; kiểm thêm execution attempts/heartbeats để phân biệt chưa khởi chạy, đang chạy, timeout và blocked.
3. Đã đến `due_at` nhưng không có attempt/result => `NOT_EVALUATED_JOB_MISSING` hoặc `OVERDUE_UNREPORTED` theo watchdog policy, điều phối platform owner; required gate HOLD.
4. Nếu attempt FAILED, dùng structured error category và reason; không coi missing result là PASS. Tạo `NOT_EVALUATED_INFRA`/CONFIG/ACCESS khi có bằng chứng, retry bounded/escalate.
5. Ví dụ `control_reporting_coverage = expected checks with explicit committed terminal report / expected checks`; `execution_success_rate = fully successful attempts/evaluations / attempted/expected checks` theo hợp đồng. Cần công bố denominator và deadline.
6. Golden source presence **18/20=90%** đo **source data**, còn rule execution success **10/14≈71,43%** đo **DQ engine checks**. Không nhân hoặc so trực tiếp như cùng population.
7. Giữ **500 per-rule blocked states** cho audit và correct denominators; nhóm alert theo service/error signature để tránh 500 pager notifications, liên kết affected evaluation IDs.
8. ACK chỉ có nghĩa incident được tiếp nhận; DATA_FAIL tồn tại tới khi source-corrected and revalidated, không dùng pager action thay thế data evidence.
9. Với B09/B10 mất và B/REQ,B/UNIQ partial, phối hợp producer/ingestion owner để khôi phục source, DQ owner để re-evaluate và consumer owner để reconcile dữ liệu đã dùng.
10. Lưu `source_cutoff,expected_due_at,first_detected_at,attempt_started_at,attempt_finished_at,result_committed_at,incident_ack_at,incident_recovered_at,decision_published_at`. Từ đó tính detect lag, runtime, deadline lag và time-to-recover.

### 14.8. Bài 8 — Gate và phát hành

1. Nếu manifest/snapshot verified, tất cả required rules thật sự evaluated và PASS, gate có thể **RELEASE** sau các điều kiện khác như consumer contract/security/approvals.
2. Một required `NOT_EVALUATED_INFRA` nghĩa chưa có quality evidence ⇒ **HOLD**, không gán dữ liệu sai nếu chưa chứng minh.
3. Không che: report **5 proven DATA_FAIL** và **2 partial +2 infra +2 dependency blockers** cùng run, reason/owner và coverage để xử lý song song.
4. Không mâu thuẫn. B04 chứng minh zero-tolerance DATA_FAIL, nhưng B source chỉ80% presence nên **full-population assessed coverage chưa đạt**. Verdict và coverage là hai trục độc lập.
5. Không. A đã đủ source10/10 nhưng A/REQ và A/UNIQ DATA_FAIL; A/REF chưa được đánh giá do503; A/RECON dependency not-final.
6. Chưa. Service hồi phục chỉ cho phép **chạy lại lookup**; chưa có result thành công thì outcome vẫn NOT_EVALUATED.
7. `NOT_APPLICABLE` là rule không áp dụng theo **policy có thẩm quyền**, cần evidence/scope. `NOT_EVALUATED` là đáng lẽ cần kiểm nhưng không có evidence đáng tin vì runner/source/dependency.
8. Partial release cần có scope tenant/partition, source/reference snapshots, expected/observed/assessed coverage, accepted risks, exception approval/expiry, rule versions, consumer notification, downstream reconciliation.
9. Không. Alert ACK không thay đổi historical quality outcome; cần authoritative correction + re-evaluation.
10. Giữ R1 result/attempt evidence tại snapshot cũ, tạo R2/versioned result theo snapshot mới và liên kết correction provenance/consumer impact. Không ghi đè PASS lên R1 đã DATA_FAIL.

### 14.9. Bài 9 — Anti-patterns và kiểm thử an toàn

1. `catch{return 0;}` dẫn đến **false PASS/false negative data-failure detection**, vì lỗi thực thi làm violation count bằng0.
2. `catch{return 1;}` có thể chặn phát hành nhưng tạo **false DATA_FAIL**, đổ lỗi sai cho dữ liệu; cần structured `NOT_EVALUATED_INFRA` và gate HOLD.
3. SQLSTATE42501 là insufficient privilege trên query/operation, gợi ý **ACCESS/config/security** chứ không chứng minh business value invalid. Kiểm role, grants và tenant policy.
4. Join reference có hai rows match làm nhân `COUNT(*)`; cần reference uniqueness/version/as-of, key cardinality và join scope, tách reference integrity failure khỏi source duplicate. Không tự gọi source events trùng.
5. Không. Partial cursor không chứng minh query đã đọc đủ/commit; trả `NOT_EVALUATED_INFRA` cho failed attempt và bỏ partial metrics khỏi quality verdict hoặc gắn chúng explicit preliminary.
6. `COALESCE(target_amount,0)` khi target manifest chưa ready tạo **false reconciliation mismatch**, vì unknown không là0.
7. Canary tối thiểu: **proven NULL field**, **proven invalid amount**, **same business-key duplicate**, **missing expected source ID**; thêm HTTP503/timeout, dependency-not-final và missing scheduler invocation để kiểm phân loại.
8. Source/customer/order IDs, query literals và logs có thể chứa dữ liệu nhạy cảm. Dùng restricted evidence refs, masking, RLS/tenant ACL, audit access và retention.
9. Nếu SQL cho amount0 PASS còn Java coi amount0 FAIL, đây là **rule/config semantic drift** và cần version/predicate parity, không phải source data tự nhiên thay đổi hoặc lỗi DB.
10. **Không.** Performance improvement mà bỏ B09/B10 làm mất correctness. Block deployment, kiểm partition pruning/manifest join, rollback và rerun exact per-ID oracle trước khi chấp nhận.

### 14.10. Bài 10 — Kiến trúc production tham khảo

**(1) State taxonomy:** dùng cấu trúc:

```text
execution:
  NOT_STARTED|RUNNING|SUCCEEDED|FAILED|CANCELLED
quality:
  PASS|DATA_FAIL|PARTIAL_UNPROVEN|
  NOT_EVALUATED|NOT_APPLICABLE
root_cause:
  DATA|SOURCE_INCOMPLETE|INFRA|DEPENDENCY|
  ACCESS|RULE_CONFIG|SCHEDULER|UNKNOWN
publication:
  RELEASE|HOLD|QUARANTINE|APPROVED_EXCEPTION
```

**(2) Population/manifest contract:** có `source_system,tenant,dataset,window,as_of,grain,event_identity_version,source_snapshot_id,manifest_id,expected_event_ids_or_counts,source_commit_cutoff,reference_snapshot_id,rule_version`; các expected manifests đến từ nguồn độc lập và được xác nhận, không tính từ observed rows.

**(3) SQL outline:** 

```sql
WITH
expected AS (
    SELECT tenant_id,event_id
    FROM authoritative_expected_events
    WHERE manifest_id=:manifest_id
),
canonical AS (
    SELECT tenant_id,event_id,customer_id,amount,order_no
    FROM verified_current_event_snapshot
    WHERE snapshot_id=:source_snapshot_id
),
presence AS (
    SELECT
      e.tenant_id,e.event_id,
      c.event_id AS observed_event_id
    FROM expected AS e
    LEFT JOIN canonical AS c
      ON c.tenant_id=e.tenant_id
     AND c.event_id=e.event_id
)
SELECT tenant_id,event_id
FROM presence
WHERE observed_event_id IS NULL;
```

Đây là **outline trên các bảng giả định**, không chạy độc lập. Production phải kiểm verified canonical IDs, source snapshot, unknown/unauthorized rows và rejected events. Logic rule khác chạy trên canonical subset, nhưng không PASS toàn nguồn nếu presence thiếu.

**(4) Control-plane schema:** expected evaluation registry có deadlines; attempts có `attempt_id,execution/error evidence`; committed rule result có `outcome,numerators,denominators,reason,witnesses`; publication có decision+evidence manifest. Watchdog anti-join expected→result và kiểm attempts/scheduler heartbeat.

**(5) Java interface:** dùng typed `ExecutionResult`/`QualityOutcome`/`Coverage`/`Evidence`; success path mới có valid violation count. SQLException/HTTP failure phải tạo `NOT_EVALUATED_*` và propagate run failure, không return0. Immutable snapshot/version scope kiểm trước khi commit.

**(6) Retry:** bounded exponential backoff+jitter cho transient connection/503/verified timeout, circuit breaker và dependency readiness events; no unlimited retry on proven data violations/syntax/auth. Idempotency ở evaluation,attempt,finding,incident/outbox, commit before ACK.

**(7) Gate:** CRITICAL required PASS hoặc approved NOT_APPLICABLE và full evaluation before RELEASE, else HOLD; proven DATA_FAIL có evidence dù subset vẫn HOLD. WARN rules có thể alert-only theo chính sách. Partial release cần signed exception scoped source/tenant/consumer/expiry.

**(8) Audit fields — hơn 20:**

```text
evaluation_id,run_id,attempt_id,attempt_ordinal
environment,source_system,dataset_id,tenant_id
rule_id,rule_version,rule_predicate_hash
business_window_start,window_end,as_of
source_snapshot_id,source_manifest_ref
expected_event_ids_ref,expected_n,observed_n
canonicalization_version,assessed_n,not_assessed_n
reference_snapshot_id,target_manifest_state
execution_state,quality_outcome,root_cause_category
error_code,SQLSTATE,HTTP_status,worker_instance
query_digest,started_at,finished_at,committed_at
violation_count,violation_unit,witness_event_refs
source_presence_coverage,evaluation_coverage
publication_decision,decision_at,exception_ref
incident_id,owner_team,evidence_ref,replay_run_id
```

**(9) Quality/performance and release:** canaries cho data violations, source missing, rule crash/timeout, dependency-not-final và no-job case; SQL↔Java parity theo per-rule/per-witness oracle; đo latency p50/p95, retry rate, source/evaluator coverage, query resources. **Rollback/STOP** khi missing expected checks biến mất, false PASS on failed execution, incorrect classification, snapshot mixing, tenant leakage hoặc observed data violations bị lọc bỏ.

**(10) End-to-end runbook:** xác minh expected manifests/cutoff, khôi phục B09/B10 với ingestion owner; sửa A03/A08 và B04 bằng source authority, giải quyết A06/A07 duplicate; phục hồi reference HTTP503 và xử lý reference/target readiness; điều tra SQL57014/plan/resource; chạy lại pinned/new snapshots với lineage; kiểm tất cả required gates và consumer data; đóng incident chỉ sau khi signed evidence/reconciliation hoàn tất.

## 15. Checklist trước khi công bố một kết quả DATA_QUALITY đáng tin

### 15.1. Hợp đồng nghiệp vụ và population

1. **Rule identity đầy đủ:** `rule_id,version,predicate_hash,severity,owner` không bị đổi giữa các attempts.
2. **Source và tenant scope đúng:** không gộp dữ liệu A/B hoặc bỏ tenant khỏi join/filter.
3. **Business grain rõ:** logical event/order/partition/window khác physical receipt.
4. **Independent expected manifest:** source IDs/counts có thẩm quyền; không suy từ observed-only table.
5. **Source snapshot/cutoff cố định:** raw/expected/reference dùng cùng logic as-of hoặc có compatibility contract.
6. **Canonicalization đúng:** retries và CDC versions không làm tăng counts sai; identity conflicts có reason code.
7. **Reference và target readiness được xác minh:** unready dependency không thành business mismatch.
8. **Zero expected được chứng minh:** phân biệt approved expected-empty với missing manifest.
9. **Event timestamp và freshness đúng:** source liveness khác ingestion worker heartbeat; future clock skew bị kiểm.
10. **Mẫu số rõ:** expected20, observed18, assessed theo từng rule; không dùng raw receipts20 làm source coverage.

### 15.2. Execution result, exception và quality verdict

11. **Execution và quality là hai trường riêng:** `SUCCEEDED+DATA_FAIL` hoàn toàn hợp lệ.
12. **Zero violations chỉ sau successful complete evaluation:** timeout không được trả0.
13. **Việc chấm partial phải explicit:** B/REQ và B/UNIQ không thể PASS toàn source khi thiếu2 IDs.
14. **Proven FAIL không bị xóa vì source incomplete:** B04 vẫn là witness.
15. **Không cộng nhiều grains:** missing ID, duplicate group, failed event và SLA threshold là loại khác nhau.
16. **SQLSTATE/HTTP code có context:** không suy root cause từ một mã đơn lẻ.
17. **Quy tắc snapshot validity:** không dùng partial cursor hoặc uncommitted results.
18. **Rule config/permissions errors có loại riêng:** không đổ tất cả cho nguồn hoặc “infrastructure chung chung”.
19. **Java exception được propagate:** không catch rộng rồi trả default PASS/FAIL.
20. **Bằng chứng âm tính:** test cùng event/version payload conflict và missing control report.

### 15.3. Watchdog, attempts, retry và điều phối

21. **Expected evaluations tồn tại độc lập:** watchdog vẫn phát hiện job không chạy.
22. **Attempt ledger tách result ledger:** một evaluation nhiều attempts nhưng một verified current outcome phù hợp snapshot.
23. **Deadlines và heartbeats có owner:** missing result, missing worker và missing producer không là một lỗi.
24. **Retry có điều kiện:** chỉ transient errors, bounded exponential backoff+jitter theo SLA.
25. **Dependency readiness chờ đúng signal:** không retry nóng một target chưa final.
26. **Circuit breaker/bulkhead không che affected results:** REF down nhưng các rule độc lập vẫn chạy.
27. **Idempotency đa tầng:** receipt/event/evaluation/attempt/finding/incident/outbox keys được tách.
28. **Commit before ACK:** tránh mất rule evidence khi broker/worker crash.
29. **Retry giữ input snapshot:** nếu đổi source snapshot, tạo/link evaluation version mới.
30. **DLQ phân loại fault domain:** không dùng DLQ count như bad-data count.

### 15.4. Release, quan sát và hậu kiểm

31. **Fail-closed publication:** required NOT_EVALUATED/PARTIAL gây HOLD mà không bịa DATA_FAIL.
32. **Gate logic kiểm đủ expected checks:** không chỉ `NOT EXISTS(DATA_FAIL)` trên bảng results.
33. **Data findings giữ witness IDs:** A03,A08,B04,A06/A07; B09/B10 là missing source IDs.
34. **Hạ tầng cũng có SLI/SLO:** completion, success, timeout, dependency lag, result age.
35. **Metrics nguồn và evaluator tách nhau:** source coverage90% khác execution success71,43%.
36. **Alert grouping không làm mất per-check state:** một outage có thể ảnh hưởng hàng trăm evaluations.
37. **Exceptions có authority và expiry:** approved scope không rewrite historical outcomes.
38. **Performance refactor phải giữ exact parity:** SQL/Java cùng snapshot, member evidence, denominators, reason codes.
39. **Privacy/tenant isolation:** logs, query digests, evidence refs và dashboards tuân quyền.
40. **Incident closure có verification:** source repair, executor recovery, re-evaluation và consumer reconciliation.

### 15.5. JSON result contract cho một check thật sự không chạy

```json
{
  "evaluation_id": "SYN-RUN-1010-B-RECON-v1",
  "tenant_id": "B",
  "rule_id": "RECON",
  "rule_version": "v1",
  "source_snapshot_id": "SYN-SNAPSHOT-20261209-1010",
  "expected_manifest_id": "SYN-20-EVENTS-FINAL",
  "attempt_id": "SYN-RUN-1010-B-RECON-attempt1",
  "execution_state": "FAILED",
  "quality_outcome": "NOT_EVALUATED_INFRA",
  "root_cause_category": "INFRA",
  "error_code": "SQLSTATE_57014_TIMEOUT",
  "confirmed_violation_count": null,
  "violation_unit": null,
  "source_expected_n": 10,
  "source_observed_canonical_n": 8,
  "rule_assessed_n": 0,
  "rule_evidence_committed": false,
  "publication_decision": "HOLD",
  "next_action": "QUERY_PLAN_AND_RESOURCE_TRIAGE",
  "owner_team": "dq-platform",
  "evidence_ref": "restricted://synthetic/run-1010/B/RECON/attempt1"
}
```

Đây là **JSON giả lập**, không là kết quả query đã chạy hoặc file đã được tạo. `rule_assessed_n=0` ở đây chỉ ghi **không có result/reconciliation được commit**, không chứng minh worker đã chạm0 records trước timeout. `error_code` bao gồm thông tin “TIMEOUT” theo giả định kiểm log; trong thực tế SQLSTATE57014 cần thêm message/attempt trace để xác nhận nguyên nhân.

### 15.6. JSON result contract cho vi phạm dữ liệu có bằng chứng

```json
{
  "evaluation_id": "SYN-RUN-1010-B-AMT-v1",
  "tenant_id": "B",
  "rule_id": "AMT",
  "rule_version": "v1",
  "source_snapshot_id": "SYN-SNAPSHOT-20261209-1010",
  "expected_manifest_id": "SYN-20-EVENTS-FINAL",
  "execution_state": "SUCCEEDED",
  "quality_outcome": "DATA_FAIL",
  "root_cause_category": "DATA",
  "source_expected_n": 10,
  "source_observed_canonical_n": 8,
  "rule_assessed_n": 8,
  "confirmed_violation_count": 1,
  "violation_unit": "logical_event",
  "confirmed_event_ids": ["B04"],
  "observed_subset_violation_rate": 0.125,
  "full_population_violation_rate": null,
  "source_presence_coverage": 0.8,
  "fully_assessed_expected_population": false,
  "publication_decision": "HOLD",
  "evidence_ref": "restricted://synthetic/run-1010/B/AMT/B04"
}
```

Ở đây **quality DATA_FAIL là đúng** vì record B04 amount−5 đã được kiểm, dù population B còn2 IDs thiếu; `full_population_violation_rate=null` ngăn việc đoán tỷ lệ lỗi toàn nguồn. Kết quả B/RECON ở 15.5 và B/AMT ở 15.6 đều làm release **HOLD**, nhưng vì **hai lý do khác nhau** và thuộc **hai nhóm chủ sở hữu khác nhau**.

## 16. Tổng kết và bảng nhắc nhanh

### 16.1. Một bảng gộp golden fixture

| Đối tượng | Kết quả | Ý nghĩa |
|---|---|---|
| Source manifest | **20 expected IDs** | A01–A10 và B01–B10. |
| Physical receipts | **20** | Bao gồm2 exact transport retries. |
| Canonical logical events | **18** | A10 và B8. |
| Missing source IDs | **B09,B10** | B source presence8/10, toàn nguồn18/20. |
| A customer violation | **A03,A08** | Proven DATA_FAIL required customer. |
| A duplicate order | **AO-006[A06,A07]** | Proven one duplicate group, one extra. |
| B amount violation | **B04=−5** | Proven DATA_FAIL, despite source partial. |
| A latest visible event age | **15 phút** | FRESH PASS. |
| B latest visible event age | **40 phút** | FRESHNESS DATA_FAIL theo SLA30m. |
| A/REF | **HTTP503** | Execution failed; no data verdict. |
| B/RECON | **SQLSTATE57014 timeout** | Execution failed; no data verdict. |
| A/RECON | **Target manifest not final** | Dependency not ready. |
| B/REF | **Reference snapshot not final** | Dependency not ready. |
| Expected rule checks | **14** | Seven rules per tenant. |
| Successfully executed | **10** | Có evidence; bao gồm2 partial. |
| PASS | **3** | A/COV,A/AMT,A/FRESH. |
| DATA_FAIL | **5** | A/REQ,A/UNIQ,B/COV,B/AMT,B/FRESH. |
| PARTIAL_UNPROVEN | **2** | B/REQ,B/UNIQ. |
| NOT_EVALUATED_INFRA | **2** | A/REF,B/RECON. |
| NOT_EVALUATED_DEPENDENCY | **2** | A/RECON,B/REF. |
| Global publication | **HOLD** | Có cả data failures và unverified checks. |

**Không dùng bảng này như dữ liệu vận hành thật:** tất cả IDs, nguồn, timestamps và service failure scenarios đều là mô phỏng học thuật.

### 16.2. Bốn trạng thái thường bị nhầm nhất

| Quan sát | Kết luận đúng |
|---|---|
| Đã chấm đủ, có vi phạm thật | **DATA_FAIL** và witness evidence. |
| Đã chấm đủ, không có vi phạm, manifests đầy đủ | **PASS**. |
| Query chạy xong trên subset không thấy lỗi | **PARTIAL_UNPROVEN**, không là toàn nguồn PASS. |
| Worker/query/service hỏng, không có committed quality result | **NOT_EVALUATED_INFRA**, violation count unknown. |
| Reference/target chưa final | **NOT_EVALUATED_DEPENDENCY**, chờ readiness. |
| Source manifest final nhưng missing IDs | **DATA_FAIL_SOURCE_INCOMPLETE** cho presence; dependent checks có thể PARTIAL. |

### 16.3. Năm câu hỏi tự kiểm cuối bài

**Câu 1.** SQL timeout, Java trả `badRows=0`. Có được công bố PASS không?

**Đáp án:** **Không.** Số0 là default giả do exception; phải có `execution=FAILED,quality=NOT_EVALUATED_INFRA,confirmed_violations=NULL` và gate HOLD.

**Câu 2.** B/AMT thấy B04 amount−5 nhưng còn thiếu B09/B10. Có được kết luận DATA_FAIL không?

**Đáp án:** **Có.** Với zero-tolerance rule, một violation đã xác minh đủ chứng minh FAIL. Tuy nhiên chỉ biết **ít nhất một** lỗi trong10 expected; observed-subset rate=1/8 và full-population exact rate vẫn chưa biết.

**Câu 3.** B/REQ đã kiểm8 events, không có NULL. Có được kết luận PASS không?

**Đáp án:** **Không.** Manifest expected10, hai IDs chưa đến; chất lượng trên toàn scope **PARTIAL_UNPROVEN**. “0 lỗi trong phần đã kiểm” khác “0 lỗi toàn nguồn”.

**Câu 4.** Service HTTP503 phục hồi và không còn alert infra. A/REF có tự động PASS không?

**Đáp án:** **Không.** Recovery cho phép chạy lookup; chỉ khi reference snapshot đã sẵn, query hoàn thành và result được commit mới được đánh giá `PASS` hoặc `DATA_FAIL`.

**Câu 5.** Có20 physical receipts và manifest expected20; nguồn có phải đầy đủ100% không?

**Đáp án:** **Không.** Có2 verified redeliveries A02/B03, nên chỉ18 canonical logical events; B09/B10 vẫn missing. Source presence đúng là **18/20=90%**.

### 16.4. Một quy tắc vận hành ngắn gọn

```text
1. Determine expected evaluation + expected source population.
2. Verify source, tenant, rule version, snapshot and deadline.
3. Check whether job started and completed with committed evidence.
4. Classify infra/config/access/dependency failures separately.
5. Validate canonical input identity and source presence.
6. If a rule has verified violations, report DATA_FAIL with IDs.
7. If no violations but population incomplete, PARTIAL_UNPROVEN.
8. Only if full required evaluation and zero violations, PASS.
9. If any critical required check is FAIL/unknown/partial, HOLD.
10. Alert the right owner, recover/replay idempotently, retain audit.
```

### 16.5. Kết luận

**Phân biệt lỗi dữ liệu với lỗi hạ tầng thực thi kiểm tra** là kỹ năng vận hành thiết yếu của hệ thống **DATA_QUALITY**. SQL và Java là công cụ để tìm violations, nhưng một câu query đúng không giúp ích nếu **source snapshot sai**, **reference chưa sẵn**, **scheduler không gọi job** hoặc **exception bị nuốt để tạo số0**. Ngược lại, một service failure **không phải bằng chứng** rằng từng bản ghi nguồn vi phạm quy tắc.

Fixture của bài có **20 source event IDs dự kiến**, **18 canonical events**, **20 physical receipts gồm hai retries**, và **14 check outcomes**: **3 PASS, 5 proven DATA_FAIL, 2 PARTIAL_UNPROVEN, 2 NOT_EVALUATED_INFRA, 2 NOT_EVALUATED_DEPENDENCY**. Từ A03/A08, A06/A07, B04, B09/B10 tới HTTP503/SQL57014, mỗi finding có **ngữ nghĩa, bằng chứng, mẫu số và owner** riêng; tất cả cùng dẫn tới **HOLD** trong một policy CRITICAL, nhưng **không bị đổi thành một loại lỗi duy nhất**.

**Ghi nhớ:** **Không có lỗi được báo không đồng nghĩa dữ liệu không có lỗi; một phép kiểm tra chạy lỗi cũng không đồng nghĩa dữ liệu đã sai.** Hãy tách **execution state**, **quality verdict**, **source/evaluation coverage** và **publication decision**; sử dụng **expected manifest và watchdog độc lập**, lưu **typed result + witness + attempt history**, retry có kiểm soát và re-evaluate trên snapshot có lineage. Đó là cách vừa tránh **false green**, vừa tránh **đổ lỗi sai**, đồng thời nâng chất lượng dữ liệu và độ tin cậy của chính hệ thống giám sát theo thời gian.
