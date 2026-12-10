# Tách lỗi cấp bản ghi khỏi lỗi làm dừng cả tập dữ liệu

## Mục tiêu học tập

Trong chương **Xử lý dữ liệu lỗi** của module **DATA_QUALITY**, pipeline không nhất thiết phải dừng cả lô vì một dòng chứa chuỗi số tiền "N/A". Nhưng cũng không được âm thầm bỏ các dòng không hợp lệ rồi tuyên bố rằng toàn tập dữ liệu đã đạt chuẩn. Có lỗi tác động tới **một bản ghi**, lỗi làm **cả lô mất độ tin cậy**, và tình huống **chưa đủ bằng chứng** nên phải giữ chờ thay vì kết luận đúng/sai.

Bài này đặt việc xử lý lỗi trong đánh giá chất lượng dữ liệu theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học thực hành **data profiling, quy tắc/chỉ số, phát hiện bất thường, phân loại bản ghi lỗi, giám sát pipeline bằng SQL/PostgreSQL và Java 17**.

Sau bài học, người học có thể:

1. Phân biệt **row-level FAIL**, **quarantine**, **UNKNOWN/PENDING**, **batch-level failure** và **lỗi hạ tầng có thể retry**.
2. Xác định ranh giới tác động và điều kiện **cô lập lỗi một dòng** hay **dừng file, partition, batch hoặc pipeline**.
3. Thiết kế policy theo **data contract, mức nghiêm trọng, ngưỡng lỗi, reconciliation, atomicity và consumer**.
4. Xây luồng **raw staging → row validation → clean candidates/quarantine → batch gate → publish**.
5. Đánh giá bộ dữ liệu 12 sự kiện có **8 PASS, 3 FAIL, 1 UNKNOWN**, nhưng **batch không được phát hành** vì không đạt ngưỡng.
6. Sử dụng **PostgreSQL** parse có kiểm soát, giữ raw, ghi reason code, kiểm manifest, uniqueness và batch gating.
7. Viết **Java 17** để tái hiện cùng policy, dùng BigDecimal và tách lỗi parse khỏi lỗi phụ thuộc nguồn tham chiếu.
8. Quản lý **dead-letter/quarantine, review, retry, replay idempotent, audit và revision** khi sửa dữ liệu.

> **Nguyên tắc:** Tách lỗi cấp bản ghi giúp giảm phạm vi ảnh hưởng; **chỉ cổng kiểm tra cấp tập dữ liệu mới quyết định dữ liệu có được công bố hay không**. Không đánh đồng “tám dòng hợp lệ” với “batch hợp lệ”.

## 1. Vì sao một lỗi có thể dừng nhiều hay ít dữ liệu?

Giả sử một lô có 12 sự kiện đơn hàng:

- Một dòng có số tiền **"N/A"**: nếu ranh giới dòng và event_id còn đáng tin, có thể ghi **FAIL_AMOUNT_PARSE**, giữ riêng dòng, tiếp tục kiểm tra các dòng độc lập khác.
- Một dòng có amount **−10** nhưng contract chỉ cho số tiền không âm: **FAIL_NEGATIVE_AMOUNT**, cách ly dòng và kiểm tổng nghiệp vụ.
- Một dòng dùng **customer_id đang chờ đối soát**: chưa thể khẳng định sai; dùng **UNKNOWN_CUSTOMER_REFERENCE**.
- File **thiếu cột event_id**: không có danh tính bản ghi đáng tin để dedupe/replay; đây là **FATAL_SCHEMA cấp file/batch**.
- Manifest khai **12 dòng nhưng nhận 11**: thiếu nguồn hoặc tải chưa hoàn tất; dù 11 dòng đúng định dạng, cả batch **không đạt completeness**.
- Chính sách chỉ cho phép **10% dòng bị giữ**, nhưng 4/12 bị giữ: dữ liệu sạch được tạo trong staging, **không được publish**.

**Phạm vi lỗi không nhất thiết bằng số dòng hiện ra trong log lỗi.** Một row sai trong báo cáo tài chính phải cân đối tổng nguồn có thể ngăn toàn batch công bố, vì chỉ sửa hay loại row đó có thể làm sai số tiền.

### 1.1. Bốn câu hỏi quyết định

1. **Xác định được bản ghi sai chưa?** Nếu file hỏng quoting/framing khiến không xác định được ranh giới dòng, phải dừng file thay vì đoán.
2. **Bản ghi khác có độc lập về nghiệp vụ không?** Một điểm telemetry có thể xử lý riêng; một bút toán mất có thể phá bất biến của toàn sổ.
3. **Có đủ bằng chứng đúng/sai chưa?** External reference chưa trả lời khác với đã xác nhận khách hàng không tồn tại.
4. **Phần còn lại có đủ điều kiện phát hành không?** Cần mẫu số kỳ vọng, source coverage, tỷ lệ dòng bị giữ, business reconciliation và cutoff.

Nếu thiếu câu trả lời ở một cổng trọng yếu, không tự biến lỗi thành PASS hoặc xóa nó khỏi mẫu số.

## 2. Taxonomy của lỗi và mức tác động

| Mức lỗi | Ví dụ | Hành động mặc định | Điều cần lưu ý |
|---|---|---|---|
| **Row-format** | Chuỗi tiền "N/A", ngày không parse được | Quarantine đúng row | Phải còn row identity và raw |
| **Row-domain** | Số tiền âm, currency sai hợp đồng | FAIL + reason code | Có thể kích hoạt batch threshold |
| **Row-UNKNOWN** | Customer registry còn PENDING | Pending/review, không publish row | Không coi là sai đã xác minh |
| **Key/group** | Hai dòng có cùng event_id, payload khác nhau | Quarantine nhóm hoặc chặn batch | Không chọn dòng thắng tùy ý |
| **Partition** | Thiếu toàn ngày hoặc một source | Chặn partition và downstream liên quan | Phải có expected registry |
| **Batch/file** | Checksum fail, thiếu header, sai schema | FATAL_BATCH | Không thể tin tập dữ liệu nhận |
| **Dataset invariant** | Tổng tiền không khớp ledger | FAIL_RECONCILIATION | Row PASS không đủ |
| **Infrastructure/transient** | Timeout database, reference API down | Retry có giới hạn/backoff | Không gọi tất cả row invalid |
| **Systemic drift** | 80% row parse fail sau deploy | Circuit breaker, rollback | Nguyên nhân chung dù lỗi ở nhiều row |

### 2.1. Deterministic, transient và UNKNOWN là ba cách giải thích khác nhau

**Deterministic data error**: cùng raw và rule version cho cùng kết quả FAIL; retry đơn giản không giúp nếu không sửa dữ liệu. Ví dụ số tiền "N/A".

**Transient failure**: lỗi kết nối, timeout hoặc resource; dữ liệu chưa được đánh giá. Cần retry có timeout, exponential backoff và số lần tối đa, không gán dữ liệu hỏng.

**UNKNOWN_EXTERNAL_REFERENCE**: customer ID chưa được xác minh vì nguồn chưa chốt hoặc chưa có quyền truy cập. Tùy phạm vi, có thể giữ từng row, hoặc dừng cả batch nếu dịch vụ tham chiếu ngừng hoàn toàn.

Lưu tối thiểu **error_class, severity, scope, retryable, source và owner**. Một chuỗi error_message không đủ làm dữ liệu kiểm toán.

### 2.2. Fail-fast, fail-soft, quarantine và fail-closed

| Chiến lược | Ý nghĩa | Ví dụ |
|---|---|---|
| **Fail-fast** | Dừng ngay khi không thể tiếp tục an toàn | File không xác định được ranh giới record |
| **Fail-soft** | Tiếp tục kiểm tra những dòng độc lập | Data profiling 12 dòng |
| **Quarantine** | Lưu raw row sai cùng reason, không đưa vào clean | R009 âm, R010 parse fail |
| **Pending/review** | Giữ row chưa có chứng cứ | R012 customer C99 chưa xác minh |
| **Fail-closed publish** | Đánh giá xong nhưng chặn dữ liệu phục vụ | Batch không đạt ngưỡng hoặc balance |
| **Partial release** | Xuất một phần cùng coverage, theo contract được phê duyệt | Telemetry cho phép bỏ một số mẫu |
| **Retry** | Chưa kết luận sai, thử lại sau phụ thuộc | Database timeout |

**Fail-soft khi kiểm tra và fail-closed khi công bố có thể cùng tồn tại**. Đây là thiết kế được ưu tiên khi cần nhìn toàn bộ lỗi nhưng không được để dữ liệu thiếu lọt tới consumer.

## 3. Data contract quyết định mức dừng và ngưỡng lỗi

### 3.1. Không có ngưỡng chấp nhận chung cho mọi dataset

Một số sản phẩm telemetry có thể chấp nhận thiếu một phần nhỏ điểm đo nếu dashboard công bố **coverage thực tế**. Nhưng bảng số dư kế toán cần cân đối tới đơn vị tiền nhỏ nhất có thể yêu cầu **100% completeness** và không cho partial release.

Các quyết định thuộc **consumer, data owner, risk, regulatory requirements** và business SLA; không lấy 5% hoặc 10% làm chuẩn mọi ngành.

### 3.2. Những bất biến cấp lô cần kiểm tra

1. **Schema/encoding/framing:** required fields, type version, file integrity, checksum/signature theo hợp đồng.
2. **Manifest completeness:** số dòng/source/partition kỳ vọng so với số thực nhận, kể cả những dòng không parse được.
3. **Identity/uniqueness:** event_id không trùng bất hợp lệ; replay và conflicting updates phải có version.
4. **Domain/semantics:** code mới phải được review; không âm thầm gán OTHER khi hợp đồng cấm.
5. **Business reconciliation:** tổng tiền, số giao dịch hoặc debit/credit cân bằng nếu bắt buộc.
6. **Error budget:** số FAIL + UNKNOWN được giữ không vượt ngưỡng, có quy tắc riêng cho lỗi trọng yếu.
7. **Timeliness:** cutoff, watermark, trạng thái FINAL/PROVISIONAL rõ ràng.
8. **Audit/reproducibility:** raw snapshot, rule version, batch ID và số liệu có thể tái hiện.
9. **Atomic publication:** consumer không thấy half batch trước khi quality gate hoàn tất.

Đặc biệt, một batch có tất cả dòng đúng định dạng nhưng thiếu 30% nguồn vẫn **FAIL completeness**.

### 3.3. Ma trận chính sách tham khảo

| Lỗi | Cấp nhận diện | Cấp tác động khả dĩ | Chính sách |
|---|---|---|---|
| Trường tùy chọn sai kiểu | Row | Row | Quarantine trường/dòng theo consumer |
| Amount âm với contract ≥0 | Row | Row hoặc batch | FAIL_ROW; kiểm reconciliation/error budget |
| Customer ref chưa chốt | Row | UNKNOWN hoặc batch | Defer/refetch/review |
| Thiếu event_id trong schema | File | Batch | FATAL_SCHEMA, không publish |
| Checksum không khớp | File | Batch | FATAL_INTEGRITY |
| Manifest 12, observed 11 | Batch | Batch | FAIL_MANIFEST_COUNT |
| Duplicate event_id payload mâu thuẫn | Key group | Group hoặc batch | Quarantine nhóm, ngăn merge tùy ý |
| Tổng nguồn và đích khác | Dataset | Batch | FAIL_RECONCILIATION |
| Timeout reference service toàn lô | Dependency | Batch | UNKNOWN_DEPENDENCY; retry có kiểm soát |
| Hàng loạt row lỗi sau deploy | Nhiều row | Pipeline | Dừng/circuit breaker, kiểm version |

## 4. Kiến trúc hai tầng: row validation và batch publication gate

~~~mermaid
flowchart TD
    A["Nhận file/event + manifest"] --> B{"Schema và framing có đáng tin?"}
    B -->|Không| X["FATAL_BATCH: giữ raw, không publish"]
    B -->|Có| C["Raw staging bất biến"]
    C --> D["Kiểm tra từng row và group keys"]
    D --> E{"PASS / FAIL / UNKNOWN"}
    E -->|PASS| F["Clean candidate staging"]
    E -->|FAIL| G["Quarantine + reason code"]
    E -->|UNKNOWN| H["Pending + retry/review"]
    F --> I["Batch-level gate"]
    G --> I
    H --> I
    I --> J{"Manifest, uniqueness, error budget, reconciliation đạt?"}
    J -->|Không hoặc chưa rõ| K["HOLD_BATCH: không công bố"]
    J -->|Có| L["Atomic publish + coverage"]
    K --> M["Correction + idempotent replay + revision"]
    M --> C
~~~

**Raw staging**, **clean candidate** và **published data** là ba trạng thái khác nhau. Tám dòng đã pass ở staging không được tự động hiện ra trong báo cáo cuối trước khi cổng cấp lô chấp nhận.

### 4.1. Vì sao không parse vào numeric ngay khi nhận file?

Nếu CSV chứa "N/A" và được COPY trực tiếp vào cột NUMERIC, cả câu lệnh có thể lỗi trước khi hệ thống biết chính xác những dòng không phù hợp. Khi framing nguồn còn đáng tin:

1. Đọc raw vào cột TEXT cùng source_file, batch_id và line_number.
2. Kiểm tra sơ bộ **schema/required columns/expected count**.
3. Safe parse từng row trong staging; không làm hỏng cả query chỉ vì một giá trị không parse.
4. Giữ **verdict và reason codes** cho mọi row.
5. Tạo clean candidate từ PASS; giữ FAIL và UNKNOWN ngoài bảng công bố.
6. Chạy batch gate trước khi cập nhật transaction/published snapshot.

Nếu quoting CSV bị hỏng khiến line boundary mất tin cậy, phải **dừng file**, không được giả định một dòng vật lý tương đương một record.

### 4.2. Quarantine không phải xóa và UNKNOWN không phải FAIL

Quarantine phải lưu tối thiểu:

~~~text
batch_id / source_system / file_id / partition
row_number / event_id nếu có
raw_payload_pointer hoặc payload với quyền truy cập
rule_id / rule_version / evaluated_at
verdict: FAIL hoặc UNKNOWN
reason_codes: tập tất cả vi phạm quan trọng
severity / retryable / owner / next_retry_at
resolution_state / reviewer / evidence
correction_reference / replay_run_id / supersedes
~~~

Cần **retention policy, masking/PII access, cảnh báo backlog, SLA xử lý và audit**. Không cho dead-letter queue trở thành nơi giữ bí mật/PII vô thời hạn.

Một row FAIL_AMOUNT_PARSE có thể cần **sửa nguồn**, không retry payload y hệt vô hạn. Một row UNKNOWN_REFERENCE có thể đợi registry, nhưng phải có timeout và escalations; không gán PASS chỉ vì hết thời gian chờ.


## 5. Ví dụ xuyên suốt: 12 sự kiện và hai cấp verdict

### 5.1. Hợp đồng dữ liệu minh họa

Giả sử nguồn gửi batch **B-20261115-A** gồm đúng **12 bản ghi**, đã được ghi raw và có ranh giới record đáng tin.

- Một **order event** là một row, có **event_id** bắt buộc định dạng EVT-xxx; không có duplicate hợp lệ trong batch mẫu.
- **raw_amount** có dạng thập phân chữ số, tối đa **10 chữ số phần nguyên và 2 chữ số phần lẻ**; cho phép dấu để phân biệt giá trị âm.
- **amount_usd** sau parse phải ≥ 0 và nằm trong NUMERIC(12,2).
- Chỉ currency **USD** được chấp nhận; EUR không tự chuyển đổi vì chưa có hợp đồng rate.
- **customer_id** cần được registry thẩm quyền xác minh. C01–C07 có trạng thái VERIFIED; C99 là PENDING.
- **Raw payload bất biến**; mọi kết quả phải truy lại được bản ghi gốc và phiên bản rule.
- Cổng cấp lô yêu cầu **đủ 12 dòng**, không trùng event_id, đã FINAL và tỷ lệ **FAIL + UNKNOWN ≤ 10%**. **10% chỉ là policy ví dụ**, không phải chuẩn chung.
- Data product minh họa là **báo cáo đã kiểm toán**: khi gate không đạt thì **không publish partial snapshot**.

### 5.2. Bộ dữ liệu raw

| Row | event_id | customer_id | raw_amount | currency | Kết luận |
|---:|---|---|---:|---|---|
| 1 | EVT-001 | C01 | "12.50" | USD | PASS |
| 2 | EVT-002 | C02 | "24.00" | USD | PASS |
| 3 | EVT-003 | C03 | "8.75" | USD | PASS |
| 4 | EVT-004 | C01 | "55.10" | USD | PASS |
| 5 | EVT-005 | C04 | "33.00" | USD | PASS |
| 6 | EVT-006 | C05 | "10.00" | USD | PASS |
| 7 | EVT-007 | C06 | "49.99" | USD | PASS |
| 8 | EVT-008 | C07 | "75.00" | USD | PASS |
| **9** | EVT-009 | C02 | **"-10.00"** | USD | **FAIL_NEGATIVE_AMOUNT** |
| **10** | EVT-010 | C03 | **"N/A"** | USD | **FAIL_AMOUNT_PARSE** |
| **11** | EVT-011 | C04 | **"50.00"** | **EUR** | **FAIL_UNSUPPORTED_CURRENCY** |
| **12** | EVT-012 | **C99** | "15.00" | USD | **UNKNOWN_CUSTOMER_REFERENCE** |

C99 là **chưa được xác minh**, không phải đã được registry xác nhận là khách hàng không tồn tại. Nếu registry hoàn tất và xác nhận C99 không hợp lệ, policy có thể thay thành FAIL_UNKNOWN_CUSTOMER với bằng chứng, nhưng không suy diễn trong lúc còn PENDING.

### 5.3. Kết quả cấp bản ghi và phép tính

~~~text
PASS:
    EVT-001 ... EVT-008                   = 8

FAIL:
    EVT-009 negative amount               = 1
    EVT-010 unparsable amount             = 1
    EVT-011 unsupported currency          = 1

UNKNOWN:
    EVT-012 customer reference pending    = 1

Tổng row kỳ vọng = 8 + 3 + 1 = 12
~~~

\[
\text{Strict PASS}=\frac{8}{12}=\mathbf{66,67\%}
\]

\[
\text{FAIL được xác nhận}=\frac{3}{12}=\mathbf{25,00\%}
\]

\[
\text{UNKNOWN}=\frac{1}{12}=\mathbf{8,33\%}
\]

\[
\text{Held rate}=\frac{FAIL+UNKNOWN}{D}
=\frac{4}{12}=\mathbf{33,33\%}
\]

Nếu báo riêng tỷ lệ trên các row đã có kết luận PASS/FAIL, **verified-only PASS = 8/11 ≈ 72,73%**; nhưng dòng UNKNOWN vẫn phải xuất hiện trong coverage và mẫu số tổng.

Tổng số tiền của **tám clean candidates**:

\[
12.50+24.00+8.75+55.10+33.00+10.00+49.99+75.00
=\mathbf{268.34\ USD}
\]

Số 268,34 USD là tổng trên **tập PASS staging**, không phải tổng doanh thu đáng tin của cả batch. Nó không được dùng thay thế tổng đã đối soát khi batch chưa đạt gate.

### 5.4. Verdict cấp batch

~~~text
Expected rows             = 12
Observed rows             = 12
PASS                      = 8
FAIL                      = 3
UNKNOWN                   = 1
Held rows                 = 4
Held rate                 = 33.33%
Allowed held rate         = 10.00%
Manifest count gate       = PASS
Finalization gate         = PASS
Unique event_id gate      = PASS

Batch verdict             = FAIL_HOLD_THRESHOLD
Publish                   = BLOCKED
Clean candidate rows      = 8 (staging only)
Rows released to consumer = 0
~~~

**Đây là cách tách hai quyết định độc lập:** từng dòng có thể được đánh giá và quarantine chính xác; cả lô vẫn phải **dừng phát hành** vì tỷ lệ bị giữ vượt policy.

Nếu một consumer chỉ cần báo cáo best-effort cho một phần dữ liệu, phải có **hợp đồng sản phẩm riêng** quy định mẫu số, coverage, độ trễ và quyền xuất partial. Không đổi âm thầm nghĩa của bảng “báo cáo đã kiểm toán”.

### 5.5. Cùng dữ liệu, nhưng các lỗi batch khác

**Tình huống A — thiếu một row theo manifest:**

~~~text
Manifest: expected = 12
Actual raw rows = 11

=> FAIL_MANIFEST_COUNT
=> Chặn publish dù 11 row còn lại đều PASS
~~~

**Tình huống B — mất required header event_id:**

~~~text
Không còn danh tính sự kiện để chống duplicate/replay.
=> FATAL_SCHEMA
=> Dừng file trước bước safe parse; không tự tạo event_id.
~~~

**Tình huống C — reference service timeout toàn batch:**

~~~text
Hệ thống không thể kết luận customer_id nào hợp lệ.
=> UNKNOWN_REFERENCE_DEPENDENCY / RETRY
=> Không biến mọi dòng thành FAIL_CUSTOMER.
~~~

**Tình huống D — lỗi reconciliation:**

~~~text
Ledger nguồn bắt buộc tổng số tiền A.
Tổng tập đã xác minh ở đích không bằng A.
=> FAIL_RECONCILIATION
=> Chặn kết quả tài chính liên quan, dù vài row PASS.
~~~

Những tình huống này nhấn mạnh: **có một tập clean candidates không đủ để nói toàn batch đủ điều kiện xuất bản**.

## 6. Thực hành PostgreSQL: raw, audit, quarantine và batch gate

Ví dụ dùng **PostgreSQL** với bảng/view tạm; không sửa dữ liệu sản xuất. Không thực hiện COPY vào cột NUMERIC từ đầu để tránh một raw value "N/A" làm hỏng phép nạp trước khi phân loại được dòng.

### 6.1. Nạp raw staging không làm mất chứng cứ

~~~sql
CREATE TEMP TABLE raw_order_batch (
    row_no        integer PRIMARY KEY,
    batch_id      text NOT NULL,
    event_id      text,
    customer_id   text,
    raw_amount    text,
    currency_code text
);

INSERT INTO raw_order_batch
    (row_no, batch_id, event_id, customer_id,
     raw_amount, currency_code)
VALUES
    ( 1, 'B-20261115-A', 'EVT-001', 'C01', '12.50',  'USD'),
    ( 2, 'B-20261115-A', 'EVT-002', 'C02', '24.00',  'USD'),
    ( 3, 'B-20261115-A', 'EVT-003', 'C03', '8.75',   'USD'),
    ( 4, 'B-20261115-A', 'EVT-004', 'C01', '55.10',  'USD'),
    ( 5, 'B-20261115-A', 'EVT-005', 'C04', '33.00',  'USD'),
    ( 6, 'B-20261115-A', 'EVT-006', 'C05', '10.00',  'USD'),
    ( 7, 'B-20261115-A', 'EVT-007', 'C06', '49.99',  'USD'),
    ( 8, 'B-20261115-A', 'EVT-008', 'C07', '75.00',  'USD'),
    ( 9, 'B-20261115-A', 'EVT-009', 'C02', '-10.00', 'USD'),
    (10, 'B-20261115-A', 'EVT-010', 'C03', 'N/A',    'USD'),
    (11, 'B-20261115-A', 'EVT-011', 'C04', '50.00',  'EUR'),
    (12, 'B-20261115-A', 'EVT-012', 'C99', '15.00',  'USD');

CREATE TEMP TABLE batch_manifest (
    batch_id       text PRIMARY KEY,
    expected_rows  integer NOT NULL CHECK (expected_rows >= 0),
    is_final       boolean NOT NULL,
    schema_version text NOT NULL
);

INSERT INTO batch_manifest VALUES
    ('B-20261115-A', 12, true, 'orders-raw-v1');
~~~

Trong hệ thống thật, bảng raw cần thêm **file_id/source_system/line_number/checksum/received_at/snapshot_id và quyền truy cập**. Metadata manifest phải đến **độc lập từ nguồn**, không xây bằng SELECT count trên chính bảng raw rồi coi là kiểm chứng completeness.

### 6.2. Reference store có trạng thái khác nhau

~~~sql
CREATE TEMP TABLE customer_reference (
    customer_id text PRIMARY KEY,
    ref_state   text NOT NULL CHECK (
        ref_state IN ('VERIFIED', 'PENDING', 'REJECTED')
    )
);

INSERT INTO customer_reference VALUES
    ('C01', 'VERIFIED'),
    ('C02', 'VERIFIED'),
    ('C03', 'VERIFIED'),
    ('C04', 'VERIFIED'),
    ('C05', 'VERIFIED'),
    ('C06', 'VERIFIED'),
    ('C07', 'VERIFIED'),
    ('C99', 'PENDING');
~~~

Một dòng không có ID trong bảng tham chiếu **không tự được xem là FAIL** nếu chưa có bằng chứng registry hoàn chỉnh. Bài dùng C99 ở trạng thái PENDING rõ ràng để tránh nhầm NULL do JOIN với khách hàng đã xác minh là không tồn tại.

### 6.3. Safe parse để không làm chết cả truy vấn

Quy tắc parse amount cho phép dấu cộng/trừ, tối đa mười chữ số phần nguyên và tối đa hai chữ số phần lẻ:

~~~sql
SELECT
    row_no,
    raw_amount,
    CASE
        WHEN btrim(raw_amount) ~
             '^[+-]?[0-9]{1,10}(\.[0-9]{1,2})?$'
        THEN btrim(raw_amount)::numeric(12,2)
        ELSE NULL
    END AS parsed_amount
FROM raw_order_batch
ORDER BY row_no;
~~~

- **"N/A"** không đạt regex, tạo NULL thay vì exception cast.
- **"-10.00"** parse thành −10.00, rồi được đánh giá **FAIL_NEGATIVE_AMOUNT** ở rule tiếp theo.
- **"50.00" EUR** parse số thành công nhưng vi phạm **currency contract**; parse success không đồng nghĩa row hợp lệ.
- NULL raw_amount cũng không match regex; chỉ một rule parse được kiểm tra tiếp, không tự thành zero.

Regex giới hạn phần nguyên tối đa 10 chữ số để cast vào NUMERIC(12,2) trong ví dụ. Hệ thống thật cần kiểm soát thêm **locale, scientific notation, Unicode digits, dấu phân cách, precision/scale, overflow và currency semantics** theo contract.

### 6.4. Tạo audit view với row verdict và primary reason

~~~sql
CREATE TEMP VIEW audited_order_rows AS
WITH parsed AS (
    SELECT
        r.*,
        c.ref_state,
        CASE
            WHEN btrim(r.raw_amount) ~
                 '^[+-]?[0-9]{1,10}(\.[0-9]{1,2})?$'
            THEN btrim(r.raw_amount)::numeric(12,2)
            ELSE NULL
        END AS amount_value
    FROM raw_order_batch AS r
    LEFT JOIN customer_reference AS c
      ON c.customer_id = r.customer_id
),
classified AS (
    SELECT
        *,
        CASE
            WHEN event_id IS NULL
              OR event_id !~ '^EVT-[0-9]{3}$'
                THEN 'FAIL_EVENT_ID'
            WHEN currency_code IS DISTINCT FROM 'USD'
                THEN 'FAIL_UNSUPPORTED_CURRENCY'
            WHEN amount_value IS NULL
                THEN 'FAIL_AMOUNT_PARSE'
            WHEN amount_value < 0
                THEN 'FAIL_NEGATIVE_AMOUNT'
            WHEN ref_state = 'REJECTED'
                THEN 'FAIL_CUSTOMER_REJECTED'
            WHEN ref_state IS DISTINCT FROM 'VERIFIED'
                THEN 'UNKNOWN_CUSTOMER_REFERENCE'
            ELSE 'PASS'
        END AS reason_code
    FROM parsed
)
SELECT
    row_no, batch_id, event_id, customer_id,
    raw_amount, currency_code, amount_value,
    ref_state, reason_code,
    CASE
        WHEN reason_code = 'PASS' THEN 'PASS'
        WHEN left(reason_code, 8) = 'UNKNOWN_' THEN 'UNKNOWN'
        ELSE 'FAIL'
    END AS row_verdict
FROM classified;
~~~

**Ưu tiên rule** ở ví dụ: nhận diện event, currency, amount parse, amount domain rồi mới customer reference. Nó cho ra một **primary reason** duy nhất để tính tay. **Trong production, một row có thể vi phạm nhiều rule**; nên lưu danh sách toàn bộ reason codes (ví dụ array/child table) rồi định nghĩa severity và primary label để tổng hợp. Không dừng audit ở lỗi đầu mà che các lỗi khác cần sửa.

~~~sql
SELECT
    row_no,
    event_id,
    raw_amount,
    currency_code,
    amount_value,
    ref_state,
    row_verdict,
    reason_code
FROM audited_order_rows
ORDER BY row_no;
~~~

Kỳ vọng:

~~~text
row 1-8    PASS
row 9      FAIL / FAIL_NEGATIVE_AMOUNT
row 10     FAIL / FAIL_AMOUNT_PARSE
row 11     FAIL / FAIL_UNSUPPORTED_CURRENCY
row 12     UNKNOWN / UNKNOWN_CUSTOMER_REFERENCE
~~~

### 6.5. Hồ sơ lỗi và khả năng giữ dòng

~~~sql
SELECT
    reason_code,
    row_verdict,
    count(*) AS row_count
FROM audited_order_rows
GROUP BY reason_code, row_verdict
ORDER BY row_verdict, reason_code;
~~~

Kỳ vọng **8 PASS**, ba nhóm FAIL mỗi nhóm một dòng, một UNKNOWN.

Tách hai đầu ra **chỉ trong staging**:

~~~sql
CREATE TEMP VIEW clean_order_candidates AS
SELECT
    batch_id,
    event_id,
    customer_id,
    amount_value AS amount_usd
FROM audited_order_rows
WHERE row_verdict = 'PASS';

CREATE TEMP VIEW held_order_rows AS
SELECT
    row_no,
    batch_id,
    event_id,
    customer_id,
    raw_amount,
    currency_code,
    row_verdict,
    reason_code
FROM audited_order_rows
WHERE row_verdict IN ('FAIL', 'UNKNOWN');
~~~

Không thêm các view này vào bảng consumer như một bước tự động. **Clean candidate** cần qua gate toàn batch; **held rows** cần retention/audit và quy trình resolution.

### 6.6. Đếm P/F/UNKNOWN và số tiền staging

~~~sql
SELECT
    count(*) AS observed_rows,
    count(*) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS passed_rows,
    count(*) FILTER (
        WHERE row_verdict = 'FAIL'
    ) AS failed_rows,
    count(*) FILTER (
        WHERE row_verdict = 'UNKNOWN'
    ) AS unknown_rows,
    count(*) FILTER (
        WHERE row_verdict <> 'PASS'
    ) AS held_rows,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict <> 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS held_pct,
    sum(amount_value) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS clean_candidate_amount_usd
FROM audited_order_rows;
~~~

Kết quả:

~~~text
observed_rows             = 12
passed_rows               = 8
failed_rows               = 3
unknown_rows              = 1
held_rows                 = 4
strict_pass_pct           = 66.67
held_pct                  = 33.33
clean_candidate_amount_usd= 268.34
~~~

Kiểm toán bất biến **PASS + FAIL + UNKNOWN = raw observed rows**; nếu các số không khớp, có thể audit bị thiếu hoặc JOIN tham chiếu đã nhân bản dòng.

### 6.7. Kiểm tra event_id trùng trước khi publish

~~~sql
SELECT
    batch_id,
    event_id,
    count(*) AS duplicate_rows
FROM raw_order_batch
GROUP BY batch_id, event_id
HAVING count(*) > 1
ORDER BY batch_id, event_id;
~~~

Kỳ vọng **0 dòng** trong bộ mẫu. Trong production, cần phân biệt:
- Bản replay có **payload và version giống hệt**, có thể dedupe theo policy;
- Hai bản có cùng event_id nhưng **amount/status khác nhau**, cần source revision hoặc điều tra;
- Dữ liệu trùng do JOIN một-nhiều, có thể gây **duplicate dataset** dù staging không trùng khóa.

Không dùng **DISTINCT** để âm thầm xóa trường hợp mâu thuẫn.

### 6.8. Batch gate có thứ tự ưu tiên

Batch gate đọc **manifest độc lập**, status FINAL và kết quả audit. Để kiểm soát được nhiều batch trong cùng một schema, nên group theo **batch_id** trước khi so manifest.

~~~sql
CREATE TEMP VIEW batch_release_gate AS
WITH audit_counts AS (
    SELECT
        batch_id,
        count(*) AS observed_rows,
        count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) AS passed_rows,
        count(*) FILTER (
            WHERE row_verdict = 'FAIL'
        ) AS failed_rows,
        count(*) FILTER (
            WHERE row_verdict = 'UNKNOWN'
        ) AS unknown_rows
    FROM audited_order_rows
    GROUP BY batch_id
),
duplicate_groups AS (
    SELECT
        batch_id,
        count(*) AS duplicate_key_groups
    FROM (
        SELECT batch_id, event_id
        FROM raw_order_batch
        GROUP BY batch_id, event_id
        HAVING count(*) > 1
    ) AS duplicated
    GROUP BY batch_id
)
SELECT
    m.batch_id,
    m.expected_rows,
    coalesce(a.observed_rows, 0) AS observed_rows,
    coalesce(a.passed_rows, 0) AS passed_rows,
    coalesce(a.failed_rows, 0) AS failed_rows,
    coalesce(a.unknown_rows, 0) AS unknown_rows,
    coalesce(d.duplicate_key_groups, 0)
        AS duplicate_key_groups,
    round(
        100.0 * (
            coalesce(a.failed_rows, 0)
            + coalesce(a.unknown_rows, 0)
        ) / nullif(m.expected_rows, 0), 2
    ) AS held_pct_of_expected,
    CASE
        WHEN coalesce(a.observed_rows, 0) <> m.expected_rows
            THEN 'FAIL_MANIFEST_COUNT'
        WHEN m.is_final IS NOT TRUE
            THEN 'UNKNOWN_NOT_FINAL'
        WHEN coalesce(d.duplicate_key_groups, 0) > 0
            THEN 'FAIL_DUPLICATE_EVENT_ID'
        WHEN m.expected_rows = 0
            THEN 'UNKNOWN_EMPTY_BATCH'
        WHEN (
            coalesce(a.failed_rows, 0)
            + coalesce(a.unknown_rows, 0)
        )::numeric / m.expected_rows > 0.10
            THEN 'FAIL_HOLD_THRESHOLD'
        WHEN coalesce(a.unknown_rows, 0) > 0
            THEN 'UNKNOWN_PENDING_REFERENCE'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM batch_manifest AS m
LEFT JOIN audit_counts AS a
  ON a.batch_id = m.batch_id
LEFT JOIN duplicate_groups AS d
  ON d.batch_id = m.batch_id;
~~~

Dòng **UNKNOWN_PENDING_REFERENCE** là gate bổ sung của ví dụ: ngay cả khi held rate thấp hơn 10%, vẫn **không tự publish toàn batch** khi còn reference chưa xác minh và contract yêu cầu đầy đủ danh tính. Một data product cho partial release có thể có policy khác, nhưng phải được duyệt độc lập.

~~~sql
SELECT
    batch_id, expected_rows, observed_rows,
    passed_rows, failed_rows, unknown_rows,
    duplicate_key_groups,
    held_pct_of_expected, batch_verdict
FROM batch_release_gate;
~~~

Kết quả:

~~~text
batch_id              B-20261115-A
expected_rows         12
observed_rows         12
passed_rows           8
failed_rows           3
unknown_rows          1
duplicate_key_groups  0
held_pct_of_expected  33.33
batch_verdict         FAIL_HOLD_THRESHOLD
~~~

**Cổng kỹ thuật trước khi SQL chạy** vẫn phải kiểm tra schema, checksum và framing. Một tệp thiếu cột **event_id** có thể không vào được raw staging đúng schema; không được suy rằng SQL batch gate đã bao phủ lỗi file-level này.

### 6.9. Mô phỏng thiếu một dòng theo manifest

Không cần xóa dữ liệu thật để minh họa:

~~~sql
WITH hypothetical AS (
    SELECT
        12 AS expected_rows,
        11 AS observed_rows,
        11 AS passed_rows
)
SELECT
    *,
    CASE
        WHEN observed_rows <> expected_rows
            THEN 'FAIL_MANIFEST_COUNT'
        ELSE 'CONTINUE_OTHER_GATES'
    END AS verdict
FROM hypothetical;
~~~

Kết quả **FAIL_MANIFEST_COUNT** dù 11 dòng có thể đều PASS. Mẫu số phải lấy từ manifest **được nguồn xác nhận**, không tự gán observed_rows thành expected_rows.


## 7. Thực hành Java 17: kiểm tra dòng trước, gate cấp lô sau

Chương trình này có thể đặt trong một tệp Java 17 để minh họa policy; không yêu cầu framework ngoài. Nó sử dụng **BigDecimal** cho số tiền và **regex kiểm soát** trước khi parse, tránh một ngoại lệ NumberFormatException làm hỏng cả vòng lặp kiểm tra các row độc lập.

**Chú ý:** Code chỉ mô phỏng **quyết định phát hành**, không ghi dữ liệu thật vào consumer. Trong production, việc publish phải nằm trong một transaction hoặc cơ chế snapshot/atomic pointer switch phù hợp.

### 7.1. Chương trình hoàn chỉnh

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class RecordVsBatchErrorInspector {
    enum Verdict { PASS, FAIL, UNKNOWN }

    enum RefState { VERIFIED, PENDING, REJECTED }

    enum BatchVerdict {
        PASS_RELEASE,
        FAIL_MANIFEST_COUNT,
        UNKNOWN_NOT_FINAL,
        FAIL_DUPLICATE_EVENT_ID,
        UNKNOWN_EMPTY_BATCH,
        FAIL_HOLD_THRESHOLD,
        UNKNOWN_PENDING_REFERENCE
    }

    record Row(
        int rowNo,
        String batchId,
        String eventId,
        String customerId,
        String rawAmount,
        String currency
    ) {}

    record Audit(
        Row raw,
        BigDecimal amountUsd,
        Verdict verdict,
        String reasonCode
    ) {}

    record Manifest(
        String batchId,
        int expectedRows,
        boolean isFinal,
        String schemaVersion
    ) {}

    record Summary(
        int observed,
        int passed,
        int failed,
        int unknown,
        int duplicateGroups,
        BigDecimal cleanCandidateTotalUsd
    ) {
        int held() {
            return failed + unknown;
        }
    }

    private static final Pattern EVENT_PATTERN =
        Pattern.compile("^EVT-[0-9]{3}$");

    // Java literal có hai backslash để regex nhận dấu chấm.
    private static final Pattern AMOUNT_PATTERN =
        Pattern.compile(
            "^[+-]?[0-9]{1,10}(\\.[0-9]{1,2})?$"
        );

    // Trùng quy tắc SQL btrim: chỉ bỏ SPACE U+0020 ở hai đầu.
    static String trimAsciiSpaces(String s) {
        if (s == null) return null;
        int begin = 0;
        int end = s.length();
        while (begin < end && s.charAt(begin) == ' ') {
            begin++;
        }
        while (end > begin && s.charAt(end - 1) == ' ') {
            end--;
        }
        return s.substring(begin, end);
    }

    static Audit fail(Row row, BigDecimal amount, String reason) {
        return new Audit(row, amount, Verdict.FAIL, reason);
    }

    static Audit inspect(
            Row row,
            Map<String, RefState> reference) {

        if (row.eventId() == null
                || !EVENT_PATTERN.matcher(row.eventId()).matches()) {
            return fail(row, null, "FAIL_EVENT_ID");
        }

        if (!"USD".equals(row.currency())) {
            return fail(row, null, "FAIL_UNSUPPORTED_CURRENCY");
        }

        String amountText = trimAsciiSpaces(row.rawAmount());
        if (amountText == null
                || !AMOUNT_PATTERN.matcher(amountText).matches()) {
            return fail(row, null, "FAIL_AMOUNT_PARSE");
        }

        // Regex giới hạn số chữ số và scale; BigDecimal tránh lỗi
        // số học nhị phân khi tính tiền.
        BigDecimal amount = new BigDecimal(amountText);
        if (amount.signum() < 0) {
            return fail(row, amount, "FAIL_NEGATIVE_AMOUNT");
        }

        RefState customerState = row.customerId() == null
            ? null : reference.get(row.customerId());
        if (customerState == RefState.REJECTED) {
            return fail(row, amount, "FAIL_CUSTOMER_REJECTED");
        }
        if (customerState != RefState.VERIFIED) {
            return new Audit(
                row, amount, Verdict.UNKNOWN,
                "UNKNOWN_CUSTOMER_REFERENCE"
            );
        }

        return new Audit(row, amount, Verdict.PASS, "PASS");
    }

    static int countDuplicateEventGroups(List<Row> rows) {
        Map<String, Integer> counts = new HashMap<>();
        for (Row row : rows) {
            // Trong hệ thống thực: (batchId,eventId) là khóa
            // và cần phân biệt replay payload-identical với
            // conflicting payload hoặc version khác.
            String key = row.batchId() + "|" + row.eventId();
            counts.merge(key, 1, Integer::sum);
        }
        int duplicateGroups = 0;
        for (int count : counts.values()) {
            if (count > 1) duplicateGroups++;
        }
        return duplicateGroups;
    }

    static Summary summarize(
            List<Audit> audits, int duplicateGroups) {
        int passed = 0, failed = 0, unknown = 0;
        BigDecimal total = BigDecimal.ZERO;

        for (Audit audit : audits) {
            switch (audit.verdict()) {
                case PASS -> {
                    passed++;
                    total = total.add(audit.amountUsd());
                }
                case FAIL -> failed++;
                case UNKNOWN -> unknown++;
            }
        }

        return new Summary(
            audits.size(), passed, failed, unknown,
            duplicateGroups, total
        );
    }

    static BatchVerdict decideBatch(
            Manifest manifest, Summary summary) {
        // Manifest độc lập với raw rows. Không sinh expectedRows
        // từ observed để tự chứng minh completeness.
        if (summary.observed() != manifest.expectedRows()) {
            return BatchVerdict.FAIL_MANIFEST_COUNT;
        }

        if (!manifest.isFinal()) {
            return BatchVerdict.UNKNOWN_NOT_FINAL;
        }

        if (summary.duplicateGroups() > 0) {
            return BatchVerdict.FAIL_DUPLICATE_EVENT_ID;
        }

        if (manifest.expectedRows() == 0) {
            return BatchVerdict.UNKNOWN_EMPTY_BATCH;
        }

        // HELD / EXPECTED > 10% tương đương
        // HELD * 10 > EXPECTED, không lỗi rounding.
        if ((long) summary.held() * 10L
                > manifest.expectedRows()) {
            return BatchVerdict.FAIL_HOLD_THRESHOLD;
        }

        if (summary.unknown() > 0) {
            return BatchVerdict.UNKNOWN_PENDING_REFERENCE;
        }

        return BatchVerdict.PASS_RELEASE;
    }

    static String percent(int numerator, int denominator) {
        if (denominator == 0) return "N/A";
        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2, RoundingMode.HALF_UP)
            .toPlainString() + "%";
    }

    static List<Row> sample(String batch) {
        return List.of(
            new Row( 1, batch, "EVT-001", "C01", "12.50", "USD"),
            new Row( 2, batch, "EVT-002", "C02", "24.00", "USD"),
            new Row( 3, batch, "EVT-003", "C03", "8.75",  "USD"),
            new Row( 4, batch, "EVT-004", "C01", "55.10", "USD"),
            new Row( 5, batch, "EVT-005", "C04", "33.00", "USD"),
            new Row( 6, batch, "EVT-006", "C05", "10.00", "USD"),
            new Row( 7, batch, "EVT-007", "C06", "49.99", "USD"),
            new Row( 8, batch, "EVT-008", "C07", "75.00", "USD"),
            new Row( 9, batch, "EVT-009", "C02", "-10.00","USD"),
            new Row(10, batch, "EVT-010", "C03", "N/A",   "USD"),
            new Row(11, batch, "EVT-011", "C04", "50.00", "EUR"),
            new Row(12, batch, "EVT-012", "C99", "15.00", "USD")
        );
    }

    public static void main(String[] args) {
        String batchId = "B-20261115-A";
        Manifest manifest =
            new Manifest(batchId, 12, true, "orders-raw-v1");

        Map<String, RefState> reference = Map.of(
            "C01", RefState.VERIFIED,
            "C02", RefState.VERIFIED,
            "C03", RefState.VERIFIED,
            "C04", RefState.VERIFIED,
            "C05", RefState.VERIFIED,
            "C06", RefState.VERIFIED,
            "C07", RefState.VERIFIED,
            "C99", RefState.PENDING
        );

        List<Row> raw = sample(batchId);
        List<Audit> auditResults = new ArrayList<>();
        for (Row row : raw) {
            Audit audit = inspect(row, reference);
            auditResults.add(audit);
            System.out.printf(
                "%d %s %s %s%n",
                row.rowNo(),
                row.eventId(),
                audit.verdict(),
                audit.reasonCode()
            );
        }

        Summary summary = summarize(
            auditResults, countDuplicateEventGroups(raw));
        BatchVerdict batchVerdict = decideBatch(manifest, summary);

        if (summary.observed() != 12
                || summary.passed() != 8
                || summary.failed() != 3
                || summary.unknown() != 1
                || summary.held() != 4
                || summary.duplicateGroups() != 0
                || summary.cleanCandidateTotalUsd().compareTo(
                    new BigDecimal("268.34")) != 0
                || batchVerdict !=
                    BatchVerdict.FAIL_HOLD_THRESHOLD) {
            throw new AssertionError("Sai expected counts/verdict");
        }

        // Kiểm tra tính phân tách lỗi cấp batch độc lập.
        Manifest missingRowManifest =
            new Manifest(batchId, 13, true, "orders-raw-v1");
        if (decideBatch(missingRowManifest, summary)
                != BatchVerdict.FAIL_MANIFEST_COUNT) {
            throw new AssertionError("Manifest gate broken");
        }

        // Giữ tám PASS trong clean candidate nhưng không viết
        // vào bảng published khi batch chưa đạt gate.
        System.out.println("P/F/UNKNOWN="
            + summary.passed() + "/"
            + summary.failed() + "/"
            + summary.unknown());

        System.out.println("Strict PASS="
            + percent(summary.passed(), manifest.expectedRows()));
        System.out.println("Held="
            + percent(summary.held(), manifest.expectedRows()));
        System.out.println("Candidate sum USD="
            + summary.cleanCandidateTotalUsd().toPlainString());

        System.out.println("Batch verdict=" + batchVerdict);
        System.out.println(
            batchVerdict == BatchVerdict.PASS_RELEASE
                ? "PUBLISH_ALLOWED_BY_DEMO_GATE"
                : "PUBLISH_BLOCKED"
        );
    }
}
~~~

### 7.2. Kết quả kỳ vọng

~~~text
1 EVT-001 PASS PASS
2 EVT-002 PASS PASS
3 EVT-003 PASS PASS
4 EVT-004 PASS PASS
5 EVT-005 PASS PASS
6 EVT-006 PASS PASS
7 EVT-007 PASS PASS
8 EVT-008 PASS PASS
9 EVT-009 FAIL FAIL_NEGATIVE_AMOUNT
10 EVT-010 FAIL FAIL_AMOUNT_PARSE
11 EVT-011 FAIL FAIL_UNSUPPORTED_CURRENCY
12 EVT-012 UNKNOWN UNKNOWN_CUSTOMER_REFERENCE

P/F/UNKNOWN=8/3/1
Strict PASS=66.67%
Held=33.33%
Candidate sum USD=268.34
Batch verdict=FAIL_HOLD_THRESHOLD
PUBLISH_BLOCKED
~~~

### 7.3. Vì sao mã không bắt mọi exception rồi bỏ qua dòng?

Nếu chương trình dùng một khối:

~~~java
try {
    processOneRow(row);
} catch (Exception e) {
    // Nuốt mọi lỗi và bỏ dòng tiếp theo.
}
~~~

thì **lỗi lập trình, hỏng kết nối, OOM, schema contract sai hoặc lỗi quyền** cũng có thể bị che thành “row không hợp lệ”. Đây không phải error isolation an toàn.

Thay vào đó:

- Validation có **kết quả có kiểu** PASS/FAIL/UNKNOWN và reason code.
- Những phép parse được thiết kế để **không throw** với đầu vào sai thông thường.
- Lỗi hạ tầng được bắt tại **ranh giới dependency**, phân loại RETRYABLE/UNKNOWN và có hạn retry.
- Lỗi không xác định/không an toàn phải **fail-closed**, có log/alert và không publish.
- Cổng batch chạy **sau** khi đã gom đầy đủ verdict, nhưng vẫn trước side effect công bố.

### 7.4. Những giới hạn quan trọng của ví dụ Java

- **Java BigDecimal** và SQL NUMERIC được dùng cho tiền. Không tính tiền bằng double.
- Regex của ví dụ dùng dấu chấm và ASCII digits, không tự nhận số phân tách locale như "1.200,50". Nếu nguồn thực có locale, cần data contract/parsing có version.
- Java **trimAsciiSpaces** khớp cách **btrim** của SQL trong phạm vi bài. Không để Java tự strip Unicode và SQL chỉ trim ASCII nếu muốn hai kết quả tương đồng.
- Với một số tiền cực lớn đã đạt pattern nhưng vượt phạm vi khi ép vào NUMERIC(12,2), SQL có thể lỗi; regex giới hạn **mười chữ số nguyên và hai chữ số lẻ** để tránh overflow trong ví dụ. Production vẫn cần test giới hạn loại dữ liệu và all code paths.
- **UNKNOWN_REFERENCE** được quyết định khi customer registry trả PENDING hoặc thiếu bằng chứng; code không tự khẳng định dữ liệu sai.
- **Map.copyOf/records** hoặc collections trong ví dụ là cấu trúc runtime, không thay cho raw store bất biến và audit log của hệ thống.
- Gate Java chưa thực hiện **schema parsing, checksum, total-source reconciliation, SLA**; chúng là tầng độc lập phải bổ sung trong production.
- Chính sách **10% bị giữ** được minh họa bằng phép nhân nguyên để không lệ thuộc rounding; nếu sản phẩm có ngưỡng theo severity/category, phải có cấu hình rule version.
- Chương trình chỉ in **PUBLISH_BLOCKED**, không có quyền hay code thực hiện transaction thật. Khi triển khai, quyết định phải được áp trong transaction/snapshot switch có khóa idempotency.
- Cả SQL và Java nên dùng **conformance fixtures** chung gồm dòng hợp lệ, âm, parse fail, unsupported currency, customer pending, duplicate key và missing manifest.


## 8. Quy trình vận hành: lỗi hàng loạt và lỗi riêng lẻ

### 8.1. Thứ tự kiểm soát đề xuất

~~~text
GATE 0 — ENVELOPE:
  Schema, encoding, framing, checksum, source contract.
  FATAL => dừng file trước khi quyết định row.

GATE 1 — POPULATION:
  Manifest, expected partitions và source coverage.
  Missing => FAIL/UNKNOWN_BATCH, không tuyên bố đủ.

GATE 2 — ROW VALIDATION:
  Parse/domain/reference. Ghi P/F/UNKNOWN cho mọi row.
  PASS vào clean candidate, FAIL/UNKNOWN vào held.

GATE 3 — KEY/GROUP:
  Event identity, duplicate conflicts, referential links.
  Có thể hold cả nhóm khóa hoặc cả batch.

GATE 4 — BATCH QUALITY:
  Error budget, business reconciliation, FINAL/cutoff.
  Fail => giữ clean candidate, KHÔNG publish.

GATE 5 — PUBLICATION:
  Chỉ khi gates bắt buộc PASS, commit nguyên tử.
~~~

Đây là **thứ tự quyết định**, không buộc các phép profiling độc lập chạy nối tiếp. Có thể chạy tính thống kê và validation song song, nhưng **không thể commit trước khi batch gate xác nhận**.

### 8.2. Vì sao nhiều row FAIL có thể nâng thành lỗi hệ thống?

Một lỗi row-level sẽ trở thành **sự cố cấp pipeline** khi:

- Tỷ lệ cùng reason code tăng đột ngột sau deploy.
- Nguồn thêm một schema/version mới chưa được phê duyệt.
- Toàn bộ một partition trọng yếu bị reject dù tỷ lệ toàn batch nhỏ.
- Một bảng tham chiếu trọng yếu ngừng sẵn sàng, khiến mọi row thành UNKNOWN.
- Dữ liệu có tính nguyên tử nghiệp vụ, ví dụ bảng kế toán cân bằng.
- Batch có quá nhiều dòng held, vượt error budget.

Ví dụ 50.000 row đều lỗi currency do exporter đổi USD thành US_DOLLAR không nên tạo 50.000 ticket độc lập. Phải gộp thành **incident parser/contract drift**, chặn phần liên quan và sửa nguồn theo version.

### 8.3. Retryability không đồng nghĩa severity

| Reason | Retry với raw cũ? | Owner | Hành động |
|---|---|---|---|
| FAIL_AMOUNT_PARSE | Thường không | Source owner | Cung cấp correction |
| FAIL_NEGATIVE_AMOUNT | Không nếu quy tắc không đổi | Business owner | Kiểm tra refund/credit riêng |
| FAIL_UNSUPPORTED_CURRENCY | Không nếu contract USD còn hiệu lực | Data contract owner | Xác minh đơn vị và rule |
| UNKNOWN_CUSTOMER_REFERENCE | Có điều kiện | Identity/reference owner | Chờ xác minh, retry giới hạn |
| FAIL_MANIFEST_COUNT | Có sau khi tải đủ nguồn | Ingestion owner | Re-request file/partition |
| FATAL_SCHEMA | Không với cùng schema sai | Upstream exporter | Phát lại đúng contract |
| UNKNOWN_REFERENCE_DEPENDENCY | Có | Platform owner | Backoff, circuit breaker |
| FAIL_RECONCILIATION | Sau correction có chứng cứ | Finance/data owner | Đối soát ledger |

Retry phải có **deadline, attempt_count, dedup key và escalation**; không chạy vô hạn một sự kiện luôn sai.

## 9. Quarantine, dead-letter và phục hồi

### 9.1. Vòng đời bản ghi được giữ

~~~text
NEW
  -> TRIAGED
  -> WAITING_SOURCE / WAITING_REFERENCE
  -> CORRECTED
  -> REVALIDATED
  -> VERIFIED
  -> CLOSED

Các kết thúc đặc biệt:
  EXEMPTION_APPROVED (có scope/time limit)
  PERMANENT_REJECT (theo retention/audit policy)
~~~

Một dead-letter queue không nên là nơi “bỏ qua mãi mãi”. Cần **raw pointer, reason codes, owner, SLA, retry state, incident ID, quyền truy cập và retention**. Dữ liệu đơn hàng và thông tin khách hàng phải được bảo vệ, không đưa payload nhạy cảm nguyên vẹn vào log cảnh báo.

### 9.2. Sửa dữ liệu mà không phá lineage

1. **Xác minh nguồn:** không dùng median/giá trị gần nhất để tự sửa tiền.
2. **Tạo correction version:** giữ raw gốc, bản sửa và bằng chứng.
3. **Revalidate:** cùng một tập quy tắc có version hoặc version mới được phê duyệt.
4. **Kiểm group/batch:** uniqueness, manifest count, customer reference, business sum.
5. **Đánh giá lại gate:** dòng đã PASS nhưng batch vẫn có thể bị hold vì lỗi khác.
6. **Công bố revision:** chỉ sau khi thỏa gate, lưu run mới và liên kết supersedes.
7. **Thông báo consumer:** nếu output trước đó đã được dùng để ra quyết định.

Chẳng hạn EVT-011 EUR **không được tự chuyển thành 50 USD**. Nếu cần chuyển đổi, phải xác định số tiền nguồn, thời điểm tỷ giá, precision, cơ quan phê duyệt và thay đổi data contract.

### 9.3. Replay và tính duy nhất end-to-end

Một job có thể parse một row theo cách lũy đẳng nhưng **không replay-safe** nếu retry khiến INSERT một dòng mới mỗi lần. Cần:

- Định nghĩa idempotency key theo **source_system + batch_id + event_id**, có policy cho revision.
- Unique constraint, upsert/transaction phù hợp với nghiệp vụ.
- Giữ version và checksum để phân biệt retry giống hệt với source correction.
- Tách **retry validation** khỏi **retry side effects/publish**.
- Dùng atomic transaction hoặc atomic snapshot switch để tránh consumer thấy partial output.
- Kiểm tra duplicate ở cả staging và bảng publish.

Exactly-once của một hàm không tự bảo đảm exactly-once của toàn bộ chuỗi queue → DB → consumer.

### 9.4. Khi nào được partial release?

Chỉ khi **data product contract cho phép** và người sử dụng hiểu phần nào đang thiếu. Cần công bố **PARTIAL/PROVISIONAL**, expected/accepted/held/unknown counts, các source/partition thiếu, SLA correction và revision. Không dùng một partial total như báo cáo tài chính đã cân đối.

Trong bộ mẫu, data product yêu cầu bản đã kiểm toán nên **không partial release**. Tám clean candidates chỉ là dữ liệu staging, không thể được trình bày như bản phát hành hoàn chỉnh.

## 10. Định nghĩa chỉ số và giám sát

### 10.1. Các metric độc lập

| Metric | Tử số/mẫu số | Ý nghĩa |
|---|---|---|
| **ROW_STRICT_PASS_RATE** | PASS / raw rows thuộc scope | Chất lượng cấp dòng |
| **CONFIRMED_ROW_FAIL_RATE** | FAIL / raw rows | Lỗi đã xác minh |
| **UNKNOWN_ROW_RATE** | UNKNOWN / raw rows | Chưa đủ bằng chứng |
| **HELD_ROW_RATE** | (FAIL+UNKNOWN) / raw rows | Phần chưa thể xuất |
| **MANIFEST_COVERAGE** | Observed / expected raw rows | Đầy đủ đầu vào |
| **BATCH_RELEASE_RATE** | Batches PASS_RELEASE / batches đủ điều kiện | Kết quả cấp lô |
| **BATCH_BLOCK_RATE** | Batches BLOCKED / expected batches | Tác động rộng |
| **QUARANTINE_BACKLOG** | Số held rows chưa resolved | Nhu cầu xử lý |
| **QUARANTINE_AGE_P95** | P95 tuổi của held rows | SLA xử lý |
| **RECONCILIATION_DIFF** | Chênh tổng nguồn và đích | Độ chính xác |
| **RETRY_SUCCESS_RATE** | Retry thành công / retry kết thúc | Hiệu quả phục hồi |
| **REPLAY_DUPLICATE_COUNT** | Số event trùng ở đích | Tính duy nhất |

Nếu mẫu số bằng 0, trả **N/A** và kiểm tra đây là batch rỗng hợp lệ hay lỗi nguồn; không tự ghi 100%.

### 10.2. Báo mẫu số không gây hiểu lầm

~~~text
Expected/observed = 12/12
PASS/FAIL/UNKNOWN = 8/3/1
Held              = 4/12 = 33.33%
Verified-only PASS = 8/11 ≈ 72.73%
Published batches  = 0/1
Published rows     = 0
Candidate amount   = 268.34 USD (not published)
~~~

Nếu manifest khai 12 mà nhận 11, cần báo **11/12 completeness** dù 11 dòng tới được có thể đều đúng format. Không tự đổi mẫu số kỳ vọng thành 11.

### 10.3. Lưu lịch sử run

~~~text
evaluation_run_id
source_batch_id / source_snapshot_id
schema_version / rule_version / metric_version
expected_rows / observed_rows
pass_rows / fail_rows / unknown_rows
reason_code_counts / severity_counts
duplicate_key_groups / reference_state
manifest_gate / reconciliation_gate / batch_verdict
publication_state / published_at
evaluated_at / cutoff / owner / incident_id
revision / supersedes_evaluation_run_id
~~~

Sau khi source correction, tạo **run/revision mới**, không sửa âm thầm kết quả gốc. Nếu một phiên bản rule thay đổi định nghĩa FAIL, phải giữ phiên bản trong từng điểm lịch sử để có thể giải thích chênh lệch.

### 10.4. Alerting theo nguyên nhân

Nên đo lỗi theo **source, partition, schema_version, rule_id, reason_code, severity, age và consumer**. Các cảnh báo quan trọng:

- Tăng đột ngột FAIL_AMOUNT_PARSE sau deploy.
- UNKNOWN_REFERENCE tồn đọng và lookup SLA vượt ngưỡng.
- Batch bị FAIL_MANIFEST_COUNT hoặc FAIL_RECONCILIATION.
- Nhiều batch bị chặn dù tỷ lệ PASS của row cao.
- Quarantine backlog/age tăng, retry lặp vô ích.
- Source freshness thấp, expected partitions không đến.
- Duplicate do replay và consumer đã nhận snapshot chưa FINAL.

Hàng nghìn lỗi có cùng root cause nên được **group incident**, không tự mở một ticket cho từng row.


## 11. Bài tập tình huống

### Bài 1 — Chọn scope của lỗi

Một batch có 1.000 dòng. Một dòng có giá trị số tiền "không rõ", nhưng source_file, row_number và event_id vẫn xác định được. Lỗi này là **row-level** hay **batch-level** ở bước validation? Điều gì có thể khiến cuối cùng batch vẫn bị chặn publish?

### Bài 2 — Có thể bỏ qua một bút toán không?

Một sổ thanh toán gồm 200 bút toán, một dòng không parse được amount. Những dòng còn lại đạt regex và có event_id duy nhất. Có được coi tổng của 199 dòng còn lại là tổng toàn sổ không? Cần kiểm tra bất biến nào?

### Bài 3 — Tính P/F/UNKNOWN

Từ bộ 12 dòng trong bài, tính **strict row pass**, **confirmed fail**, **unknown**, **held rate** và **verified-only pass**. Vì sao 8/11 không được trình bày như 8/12?

### Bài 4 — Lỗi cấp lô dù từng dòng đúng

Manifest khai 12 dòng nhưng chỉ nhận 11 dòng; tất cả 11 dòng nhận được đều PASS. Bộ dữ liệu phải có verdict gì? Vì sao không điều chỉnh expected_rows thành 11?

### Bài 5 — Dữ liệu sạch nhưng không được phát hành

Tám bản ghi PASS có tổng amount **268,34 USD**. Policy yêu cầu held ≤10% nhưng held thực tế =4/12. Data product là báo cáo đã kiểm toán. Có được publish tám dòng hay tổng 268,34 USD không?

### Bài 6 — FAIL khác UNKNOWN

Customer_id C99 có trạng thái PENDING. Một developer muốn tự gán UNKNOWN_CUSTOMER thành FAIL_UNKNOWN_CUSTOMER để dễ đếm. Vì sao sai? Khi nào có thể kết luận FAIL?

### Bài 7 — Timeout có phải lỗi row không?

Database tham chiếu timeout khi lookup khách hàng của 10.000 dòng. Catch(Exception) khiến mọi dòng vào FAIL_CUSTOMER_NOT_FOUND. Hãy chỉ ra lỗi thiết kế và chính sách khôi phục phù hợp.

### Bài 8 — Dấu trừ và safe parse

Giải thích vì sao regex parse nên nhận được "-10.00" ở giai đoạn **syntax**, rồi dùng rule khác để đánh giá amount ≥ 0. Điều gì sai nếu cứ coi mọi dữ liệu có dấu âm là “không parse được”?

### Bài 9 — Duplicate với payload khác

Hai dòng cùng event_id EVT-005 nhưng amount 33.00 và 330.00. Một engineer dùng DISTINCT ON để chọn dòng đầu. Có an toàn không? Nên xử lý theo scope nào?

### Bài 10 — Lỗi file trước khi nạp

Một CSV có dấu nháy không đóng làm toàn bộ phần sau thành một trường, khiến số dòng logic không xác định. Có nên sử dụng một dòng vật lý cho mỗi record và quarantine từng dòng? Vì sao?

### Bài 11 — Phân biệt retry và correction

Một payload cũ có amount="N/A" luôn sai. Broker retry payload này 20 lần. So sánh việc retry nguyên payload và việc nguồn phát một **correction event** có amount="10.50", rule version/identity đáng tin.

### Bài 12 — Partial release

Một data product telemetry cho phép phát hành 99,9% điểm hợp lệ, có thể bỏ 0,1% nhưng phải báo coverage. Một data product ledger lại yêu cầu cân toàn bộ. Có thể dùng cùng publication gate không? Cần định nghĩa gì riêng cho từng consumer?

### Bài 13 — Chỉnh lỗi rồi replay

Nguồn gửi bản sửa cho EVT-009 (giá trị không âm), EVT-010 (chuỗi parse được), EVT-011 (chuyển đổi tiền tệ được phê duyệt) và registry xác nhận C99. Sau sửa, mọi row có thể PASS. Những kiểm tra và bước phát hành nào vẫn phải thực hiện trước khi công bố?

### Bài 14 — Tính chất lượng qua lịch sử

Ngày hôm qua batch có 80% PASS; hôm nay 95% PASS nhưng manifest hôm nay thiếu một partition bắt buộc. Có được kết luận chất lượng hôm nay tốt hơn không? Cần theo dõi các metric nào?

### Bài 15 — Xây runbook

Thiết kế runbook cho ba incident: **FAIL_AMOUNT_PARSE tăng đột ngột sau deploy**, **UNKNOWN_REFERENCE_DEPENDENCY**, **FAIL_MANIFEST_COUNT**. Nêu owner, điều kiện retry/circuit breaker, cách giữ raw, cách chốt tình trạng và điều kiện replay.

### Bài 16 — Transaction bị commit trước gate

Một chương trình INSERT các dòng PASS vào bảng consumer trong khi vẫn xử lý các dòng còn lại; đến cuối batch mới phát hiện FAIL_HOLD_THRESHOLD. Có vấn đề gì? Bạn sẽ thiết kế publication thế nào để không lộ partial snapshot?

### Đáp án và gợi ý

1. **Row-level validation** nếu có thể xác định đúng dòng sai. Batch vẫn bị chặn nếu vượt error budget, thiếu nguồn, không cân business totals hoặc có lỗi khác.
2. **Không.** Tổng 199 dòng là partial; cần đối chiếu số dòng và debit/credit/ledger, giữ cả batch cho tới khi đầy đủ và đúng.
3. Strict PASS **8/12=66,67%**; FAIL **3/12=25%**; UNKNOWN **1/12=8,33%**; held **4/12=33,33%**; verified-only PASS **8/11≈72,73%**. Hai mẫu số đo những tập khác nhau.
4. **FAIL_MANIFEST_COUNT**, vì completeness phải dựa trên manifest độc lập; tự chỉnh số kỳ vọng theo cái đã nhận sẽ che mất bản ghi.
5. **Không.** Chính sách là ≤10%; 33,33% vượt gate. Tám PASS và 268,34 USD chỉ nằm ở clean candidate staging.
6. PENDING nghĩa là **chưa đủ bằng chứng**. Chỉ có thể FAIL khi nguồn thẩm quyền đầy đủ và xác nhận ID không hợp lệ theo policy.
7. Timeout là **lỗi phụ thuộc/hạ tầng**, không chứng minh khách hàng không tồn tại. Dùng retry có backoff/circuit breaker, UNKNOWN_DEPENDENCY và ngăn publish nếu ảnh hưởng rộng.
8. Parse kiểm tra **biểu diễn số hợp lệ**, domain kiểm tra **số được phép**. "-10.00" là cú pháp số đúng nhưng vi phạm điều kiện amount ≥0; reason cần chính xác để sửa đúng.
9. **Không an toàn.** Đây là duplicate group có payload xung đột; cần source version/evidence, quarantine nhóm hoặc chặn batch theo policy, không chọn dòng tùy ý.
10. **Không.** Khi framing bị hỏng, ranh giới record không tin cậy. Dừng file/batch, giữ raw và yêu cầu nguồn phát lại đúng schema/escaping.
11. Retry raw="N/A" deterministic fail không tạo giá trị mới. Correction có identity/version mới, được xác minh và phải revalidate; không ghi đè raw lịch sử.
12. **Không dùng cùng policy**. Telemetry có thể partial với coverage/SLA; ledger yêu cầu reconciliation/atomicity. Định nghĩa rõ scope, threshold, required records, consumer và revision.
13. Revalidate cả bốn correction, kiểm uniqueness, manifest, reconciliation, source snapshot, cutoff, reference state, batch error budget; chỉ publish atomically sau gate PASS, giữ revision.
14. **Không kết luận.** Hôm nay có completeness failure dù các dòng nhận được PASS hơn. Báo PASS/FAIL/UNKNOWN, manifest coverage, source partitions, batch verdict, publish rate và rule version.
15. Parser spike → source/schema owner và rollback parser; reference outage → platform/identity owner, retry có giới hạn; manifest mismatch → ingestion owner, tải lại đủ file. Cả ba cần raw snapshot, incident ID, gate lại trước replay/publish.
16. Đã lộ một kết quả chưa đạt hợp đồng; rollback dữ liệu public có thể khó, consumer đã dùng. Chuyển sang **clean staging + batch gate + atomic transaction/snapshot switch**, phát revision nếu từng publish sai.

## 12. Checklist trước khi phê duyệt chính sách xử lý lỗi

- [ ] Đã xác định **consumer, entity/record grain, batch boundary, source contract**.
- [ ] Có **schema/framing/checksum gate** trước khi xác định row lỗi.
- [ ] Có **manifest/expected population** độc lập với số raw rows đã nhận.
- [ ] Đã phân biệt **row, group, partition, batch và pipeline-level failure**.
- [ ] Đã phân biệt **deterministic FAIL, UNKNOWN reference và transient infrastructure error**.
- [ ] Có safe parse và **reason codes có cấu trúc**, không nuốt mọi exception.
- [ ] Có **PASS/FAIL/UNKNOWN** và giữ toàn bộ row trong mẫu số.
- [ ] Có **raw bất biến, staging sạch, quarantine và pending review** tách biệt.
- [ ] Có rule xử lý **duplicate/replay/conflicting payload**, không dùng DISTINCT tùy ý.
- [ ] Có **manifest, reconciliation, required-record và error-budget gates**.
- [ ] Có chính sách **không publish** nếu batch chưa FINAL hoặc gate không đạt.
- [ ] Partial release chỉ được dùng khi **contract và consumer cho phép**, có coverage rõ.
- [ ] Có **retryable/severity/owner/SLA**, không retry vô hạn lỗi deterministic.
- [ ] Có **dead-letter retention, quyền truy cập, audit, backlog và escalation**.
- [ ] Có **idempotency key và atomic publication**, không lộ half batch.
- [ ] Correction giữ **raw, reason, rule_version, run_id và supersedes**.
- [ ] Có dashboard theo **reason, source, batch, schema version và incident**.
- [ ] Đã kiểm soát đủ các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, không đánh đồng validity của row với chất lượng toàn bộ dataset.

**Kết luận:** Một pipeline DATA_QUALITY an toàn không chọn giữa “dừng ở lỗi đầu tiên” và “bỏ mọi dòng lỗi”. Nó **phân loại nguyên nhân theo phạm vi**, giữ raw, tách FAIL/UNKNOWN ở cấp bản ghi rồi sử dụng **các bất biến và cổng cấp tập dữ liệu** để quyết định phát hành. Với số liệu P/F/UNKNOWN minh bạch, SQL/Java kiểm thử được, quarantine có SLA, replay idempotent và audit revision, hệ thống có thể xử lý lỗi cục bộ mà không biến một tập dữ liệu chưa đầy đủ thành báo cáo được cho là đã đạt chuẩn.
