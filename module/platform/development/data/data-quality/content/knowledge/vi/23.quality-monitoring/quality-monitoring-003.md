# Thiết kế bảng theo dõi theo tập dữ liệu và người chịu trách nhiệm

## Mục tiêu học tập

Hoàn thành bài học này, người học có thể:

1. Thiết kế bảng theo dõi chất lượng dữ liệu theo **tập dữ liệu, thời điểm đo, nguồn dữ liệu, quy tắc, chiều chất lượng và chủ thể chịu trách nhiệm**, không chỉ gom một con số “chất lượng chung”.
2. Phân biệt **dataset owner, data steward, technical custodian, pipeline on-call, business approver và người phối hợp**, xây dựng trách nhiệm chính/phụ và quy tắc chuyển giao.
3. Xác định **grain, population, numerator, denominator, evaluation cutoff, rule version và nguồn chứng cứ** cho các chỉ số đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.
4. Thiết kế **SLO, critical hard gates, trạng thái HEALTHY/AT_RISK/BLOCKED, UNKNOWN/ERROR, triage owner và escalation** theo mức tác động nghiệp vụ.
5. Tổ chức giao diện tổng quan, bảng theo dataset, lọc theo owner, xu hướng, phân vùng, rule drill-down, danh sách bản ghi lỗi và incident ledger mà không làm mất quan hệ truy vết.
6. Hiểu vì sao **không được xem 0 record đánh giá là 100% chất lượng**, cộng sai các mẫu số, dùng AVG không trọng số của nhiều tập dữ liệu, hoặc lấy manifest/source-of-truth từ chính dữ liệu đang được kiểm tra.
7. Thực hành **PostgreSQL** trên bộ dữ liệu giả lập gồm **3 dataset × 2 ngày = 6 ảnh chụp**, với **lịch sử thay đổi owner**, KPI theo sáu chiều và ba trạng thái dashboard ngày mới nhất.
8. Triển khai mô phỏng tương đương bằng **Java 17**, sử dụng số chính xác và điều kiện phân loại được kiểm tra bằng golden vectors.
9. Viết truy vấn phân tuyến incident, theo dõi người chịu trách nhiệm, backlog, aging, acknowledgment, hiệu lực owner theo thời gian và thông báo tránh trùng lặp.
10. Chuẩn bị tiêu chí nghiệm thu, bài tập có lời giải và checklist vận hành nhằm kiểm soát chất lượng bằng SQL/Java trong phạm vi dịch vụ **DATA_QUALITY**.

## 1. Vì sao dashboard chất lượng phải gắn với tập dữ liệu và người chịu trách nhiệm?

Một trang biểu đồ chỉ ghi “Data quality = 97,8%” không trả lời được:

- Tập dữ liệu nào đã mất bản ghi?
- Cửa sổ đo nào, nguồn nào, phân vùng nào và thời điểm chốt nào bị ảnh hưởng?
- Giá trị 97,8% được tính bằng mẫu số nào và có đủ bằng chứng không?
- Có vi phạm **critical data element (CDE)** hay chỉ giảm nhẹ một chỉ số ít quan trọng?
- Ai **chịu trách nhiệm chính** điều tra và sửa nguồn? Ai thay thế khi người ấy vắng mặt?
- Vấn đề đã được nhận xử lý, còn quá SLA, hay đã có correction và cần restatement?
- Báo cáo được phép công bố hay phải tạm dừng dù điểm tổng nhìn vẫn đẹp?

Ví dụ một tập **payments_settlement** có tỷ lệ hợp lệ 98% nhưng tồn tại **1 khoản tiền đối chiếu sai** và chỉ có **80% bằng chứng nguồn chuẩn**. Nếu đây là dữ liệu đối soát tài chính, điểm 98% không thể bù cho lỗi trọng yếu. Dashboard nên hiển thị **BLOCKED**, số bản ảnh hưởng, rule và nhóm xử lý, không trình bày 98% như kết luận an toàn.

Trong khi đó một tập **customer_profiles** đã đạt ngưỡng về độ đầy đủ, hợp lệ, nhất quán và duy nhất, nhưng tỷ lệ đúng hạn dưới SLO; nếu không có hard gate khác bị vi phạm, trạng thái phù hợp có thể là **AT_RISK** và điều hướng tới đội vận hành độ trễ.

**Thiết kế tốt trả lời đồng thời ba câu hỏi:** *Dữ liệu nào? Rủi ro gì? Ai chịu trách nhiệm đến khi có chứng cứ khép sự cố?*

### 1.1. Liên hệ sáu chiều DATA_QUALITY

| Chiều | Câu hỏi dashboard phải trả lời | Ví dụ bản ghi drill-down |
|---|---|---|
| **Completeness** | Đã nhận đủ population kỳ vọng chưa? | IDs trong manifest nhưng không thấy ở source |
| **Validity** | Trường/record có đúng schema, miền và rule không? | `$.amount_vnd` là chuỗi thay vì number |
| **Accuracy** | Giá trị có khớp nguồn chuẩn độc lập không? | Amount 990 khác ledger 900 |
| **Consistency** | Trường, quan hệ, phép tính và các nguồn có mâu thuẫn không? | `CANCELLED` nhưng settled amount dương |
| **Uniqueness** | Một identity hợp lệ xuất hiện hơn một lần không? | Cùng source event/business key hai lần |
| **Timeliness** | Dữ liệu có đến và sẵn sàng trước deadline không? | Event nhận sau cutoff hoặc pipeline lag |

Không nên mặc định sáu chiều có cùng grain hoặc mẫu số. Mỗi chỉ số cần contract riêng; cùng một ảnh chụp có thể có nhiều rule instances, nhưng vẫn có **một quyết định ở grain dataset × snapshot**.

## 2. Những người dùng bảng theo dõi và câu hỏi vận hành

| Vai trò | Mục tiêu | Cần thấy | Quyền hành động |
|---|---|---|---|
| **Business/data product owner** | Quyết định mức rủi ro dùng dữ liệu | Dataset, CDE, hard gate, sự cố, ảnh hưởng | Phê duyệt/giữ publication, ưu tiên xử lý |
| **Data steward** | Đảm bảo định nghĩa, tính hợp lệ của chứng cứ | Rule version, glossary, nguồn chuẩn, mẫu số | Xác minh rule, phối hợp remediation |
| **Pipeline custodian / on-call** | Khôi phục vận hành | Job run, offset, lỗi evaluator, lag, retry | Chẩn đoán và sửa pipeline |
| **Source system owner** | Sửa nguyên nhân upstream | Source IDs, reason/path, producer version | Phát source correction được kiểm soát |
| **Analytics consumer** | Biết số nào có thể sử dụng | Approved/provisional/blocked, version, freshness | Tránh dùng bản chưa duyệt |
| **Governance/audit** | Tái lập mọi quyết định | Metadata lịch sử, owner tại thời điểm, evidence, approvals | Kiểm tra tuân thủ và truy vết |

Một người có thể kiêm nhiều vai trò, nhưng **quyền sở hữu chịu trách nhiệm cuối cùng** không được biến thành “mọi người đều chịu trách nhiệm”.

### 2.1. Khác biệt giữa owner và người tạo dashboard

- **Dataset owner** chịu trách nhiệm về chất lượng phù hợp mục đích sử dụng và điều phối giải quyết rủi ro; không có nghĩa tự sửa từng dữ liệu thô.
- **Source owner** sửa payload/contract tại hệ thống phát sinh.
- **Technical custodian** sửa hạ tầng, scheduler, parser, connector, checkpoint, permissions.
- **Data steward** đánh giá nghĩa dữ liệu, version rule, source-of-truth, exception policy.
- **Business approver** quyết định công bố hoặc miễn trừ có thời hạn với dữ liệu nhạy cảm.
- **Dashboard developer** xây công cụ đo/hiển thị, không tự có quyền chấp nhận một sai lệch nghiệp vụ.

Trên bảng theo dõi nên hiển thị **owner chính + người thay thế + data steward + thời điểm owner có hiệu lực**, và liên kết được tới kênh xử lý sự cố. Không để chỉ một địa chỉ email cá nhân trong code làm nguồn sở hữu duy nhất.

## 3. Xác định grain trước khi thiết kế bảng dữ liệu

### 3.1. Các grain không thể thay thế cho nhau

| Bảng logic | Grain/khóa tự nhiên | Ý nghĩa |
|---|---|---|
| `dataset_catalog` | `dataset_id` | Nhận dạng, domain, CDE, criticality |
| `owner_history` | `dataset_id × effective interval` | Owner có hiệu lực theo thời gian |
| `quality_policy` | `dataset_id × rule_version/effective time` | SLO, hard gates và applicability |
| `quality_snapshot` | `dataset_id × snapshot_date × snapshot_id` | Đo một kỳ/cutoff cố định |
| `rule_result` | `snapshot_id × rule_id × scope_key` | PASS/FAIL/UNKNOWN/ERROR của quy tắc |
| `exception_record` | `snapshot_id × record_id × reason_id` | Bản ghi bị ảnh hưởng |
| `incident` | `incident_id`, liên kết snapshot/rule | Vòng đời sự cố và người xử lý |
| `publication_version` | `data_product × period × revision` | Kết quả người dùng được phép dùng |

**Không** tính `COUNT(*)` từ bảng rule_result rồi gọi là số bản ghi lỗi: một record có thể vi phạm nhiều rules. **Không** dùng `COUNT(incident)` làm số giao dịch sai: một incident có thể ảnh hưởng hàng nghìn records hoặc chỉ là outage chưa thể đo.

### 3.2. Khóa snapshot và reproducibility

Một ảnh chụp nên lưu:

~~~yaml
dataset_id: payments_settlement
snapshot_id: payments_2026-12-09_daily_v1
snapshot_date_utc: "2026-12-09"
evaluation_cutoff_utc: "2026-12-09T23:59:00Z"
source_snapshot_id: source-pay-20261209-v1
manifest_snapshot_id: manifest-pay-20261209-v1
reference_snapshot_id: ledger-20261209-v1
rule_version: dq-pay-v1
ownership_version: ownership-effective-20261209
evaluation_state: OK
publication_state: BLOCKED
~~~

Giá trị trên chỉ là **hợp đồng minh họa**, không phải metadata của nguồn thật. Nếu dữ liệu đến muộn hoặc được correction, nên tạo **snapshot/revision có phiên bản mới**, giữ “as-was-known” và “restated”; không thay số của snapshot cũ mà không lưu vết.

### 3.3. Các khóa phải có quan hệ rõ

Một dashboard có thể chọn ngày 09/12/2026, nhưng data sản xuất có thể được chia theo hàng chục partition và hàng nghìn rule scopes. Luồng tổng hợp cần đảm bảo:

~~~mermaid
flowchart TD
    A["Raw + source manifest + reference"] --> B["Profiling và rule evaluation"]
    B --> C["Rule results + record exceptions"]
    C --> D["Snapshot aggregation theo dataset/cutoff"]
    E["Policy version + SLO/hard gates"] --> F["Health decision"]
    G["Owner history + RACI"] --> F
    D --> F
    F --> H["Dataset dashboard / owner worklist"]
    H --> I["Incident triage / acknowledgment"]
    I --> J["Source correction / re-evaluation"]
    J --> K["Versioned approval / restatement"]
    K --> H
~~~

Người xem phải có thể **drill down từ trạng thái màu xuống rule/record/source evidence** nhưng không để dashboard trung tâm hiển thị trực tiếp thông tin định danh cá nhân hoặc raw nhạy cảm.

## 4. Mô hình trách nhiệm, RACI và lịch sử owner

### 4.1. Một dataset có một owner chính tại một thời điểm

Hợp đồng minh họa:

| Dataset | Tính chất | Owner ngày 08/12 | Owner từ 09/12 | Deputy | Steward |
|---|---|---|---|---|---|
| `orders_core` | Dữ liệu đơn hàng vận hành | `team_orders` | `team_orders` | `team_data_ops` | `team_dq_stewards` |
| `payments_settlement` | Đối soát tiền, CDE | `team_finance_ops` | `team_finance_ops` | `team_payments_sre` | `team_finance_stewards` |
| `customer_profiles` | Hồ sơ khách hàng tổng hợp | `team_customer_data` | **`team_crm_platform`** | `team_data_ops` | `team_privacy_stewards` |

Việc thay đổi owner customer_profiles vào ngày 09/12 **không làm thay owner của ảnh chụp ngày 08/12**. Dashboard cần phân biệt:

- **Owner as-of snapshot:** nhóm phụ trách theo hiệu lực lúc ảnh chụp được đánh giá.
- **Current responder:** nhóm trực hiện tại nhận một incident đang mở; có thể được chuyển giao sau đổi tổ chức.
- **Original owner:** vẫn được giữ trong audit và trách nhiệm phát sinh sự cố.

Không gán các sự cố quá khứ cho đội mới một cách thầm lặng; chuyển trách nhiệm cần **acknowledgment/handover event**.

### 4.2. RACI mẫu cho một sự cố tiền đối chiếu sai

| Hoạt động | Finance owner | Source owner | SRE/on-call | Data steward | Business approver |
|---|---|---|---|---|---|
| Nhận cảnh báo, ghi incident | A | C | R | C | I |
| Điều tra payload/ledger | A | R | C | R | I |
| Sửa lỗi producer | A | R | C | C | I |
| Khôi phục reference/query outage | A | C | R | C | I |
| Xác minh quy tắc và đối soát | A | C | C | R | I |
| Phê duyệt công bố/restatement | R | C | I | C | **A** |
| Cập nhật runbook và golden test | A | R | R | R | I |

R = Responsible thực hiện; A = Accountable quyết định/nhận trách nhiệm cuối; C = Consulted; I = Informed. Bảng ví dụ có **một A trên mỗi hoạt động**; production phải thống nhất với cấu trúc quản trị riêng.

### 4.3. Quản lý owner hiệu lực thời gian

Mỗi hàng owner có khoảng nửa mở **[valid_from, valid_to)**. Không được có:

- **Gap:** snapshot không có owner chính tại ngày nó thuộc.
- **Overlap:** một snapshot khớp hai owner chính khác nhau.
- **Orphan:** dataset trong dữ liệu đánh giá không có catalog/owner.
- **Owner cá nhân hết quyền nhưng không có deputy:** sự cố không thể phân tuyến.
- **Chuyển đội nhưng incident chưa có handover:** sự cố “mồ côi” dù bảng owner mới hợp lệ.

Quy tắc **chính xác một owner theo snapshot** nên là hard gate của dashboard. Điều kiện “team hiện tại” được xử lý riêng bằng routing runtime; lịch sử owner không được ghi đè.

## 5. Hợp đồng chỉ số theo sáu chiều chất lượng

Ta chọn mỗi ảnh chụp theo **dataset × ngày UTC**, với các trường do source-evidence/validator cấp. Một số lượng ở đây là **số record vật lý**, số khác là **số key nghiệp vụ**, nên phải khai báo rõ.

### 5.1. Định nghĩa các bộ đếm

| Trường | Grain | Ý nghĩa |
|---|---|---|
| `expected_keys` | Expected unique keys từ manifest | Số khóa **nguồn kỳ vọng** độc lập |
| `matched_expected_keys` | Unique expected keys | Số khóa đã thấy, có trong manifest |
| `physical_rows` | Physical deliveries | Số bản thực nhận, gồm replay/duplicate |
| `distinct_business_keys` | Unique observed keys | Số khóa phân biệt trong physical rows |
| `valid_rows` | Physical rows | Bản đạt kiểm tra schema/miền áp dụng |
| `consistent_rows` | Physical rows | Bản đạt kiểm tra consistency định nghĩa |
| `timely_rows` | Physical rows | Bản đáp ứng event-time/commit deadline |
| `reference_assessed_keys` | Unique expected keys | Số key có bằng chứng accuracy độc lập |
| `reference_pass_keys` | Unique assessed keys | Số key khớp nguồn chuẩn |

Trong dữ liệu mẫu bên dưới, mọi key quan sát được đều thuộc tập kỳ vọng; nếu production có **unexpected keys**, phải đo chúng riêng, không dùng `distinct_business_keys=matched_expected_keys` làm chân lý phổ quát.

### 5.2. Định nghĩa tỷ lệ và mẫu số

Với \(E>0\) là expected keys, \(P>0\) là physical rows, \(R\) là số key được đối chiếu nguồn chuẩn:

\[
\mathrm{completeness}=\frac{\mathrm{matchedExpectedKeys}}{E}.
\]

\[
\mathrm{validity}=\frac{\mathrm{validRows}}{P}.
\]

\[
\mathrm{accuracy}=
\begin{cases}
\mathrm{referencePassKeys}/R,&R>0,\\
\mathrm{UNKNOWN},&R=0.
\end{cases}
\]

\[
\mathrm{referenceCoverage}=\frac{R}{E}.
\]

\[
\mathrm{consistency}=\frac{\mathrm{consistentRows}}{P},\quad
\mathrm{uniqueness}=\frac{\mathrm{distinctBusinessKeys}}{P},\quad
\mathrm{timeliness}=\frac{\mathrm{timelyRows}}{P}.
\]

**Điểm khác biệt quan trọng:** `accuracy=39/40=97,5%` không tiết lộ rằng chỉ **40/50=80%** expected keys có bằng chứng. Dashboard phải trình bày **accuracy và coverage cạnh nhau**; không gán 100% accuracy cho phần chưa đánh giá.

### 5.3. Điều kiện tiên quyết khi công bố các phép chia

- Nếu `expected_keys=0`, completeness/coverage cần báo **N/A hoặc UNKNOWN**, không tự 100%.
- Nếu `physical_rows=0`, validity/consistency/uniqueness/timeliness **không có mẫu số**; tùy policy cần BLOCKED/UNKNOWN.
- Nếu `reference_assessed_keys=0`, accuracy là **UNKNOWN**; coverage 0 nếu expected>0.
- Mọi numerator phải nằm đúng miền và là **tập con của denominator**: `0≤matched≤expected`, `0≤valid,consistent,timely,distinct≤physical`, `0≤pass≤assessed≤expected`.
- Một metric về **đếm keys** không được cộng trực tiếp với metric về **đếm physical rows**.
- Một record có thể vừa invalid vừa late; các failure counts không nhất thiết cộng thành số records lỗi.
- Tất cả kết quả gắn rule version, cutoff, manifest/reference versions, nguồn, owner và trạng thái evaluator.

### 5.4. Ví dụ vấn đề mẫu số

Nếu một nguồn có 100 expected keys, 99 được quan sát, nhưng nhận 101 physical rows do 2 duplicates/extra deliveries, phép chia `physical/expected=101%` **không đo completeness**. Cần set/key-aware matching cho completeness và phép đo uniqueness riêng.

Trong ví dụ chính sẽ có ngày `orders_core` nhận **101 physical rows**, tương ứng **100 distinct keys khớp manifest**; completeness là **100/100=100%**, uniqueness là **100/101≈99,01%**, không phải 101% completeness.

## 6. SLO, hard gate và trạng thái dashboard

### 6.1. SLO khác hard gate

- **SLO:** mức mục tiêu thông thường trên một chỉ số, có thể sinh cảnh báo và backlog nếu vi phạm.
- **Critical hard gate:** điều kiện bắt buộc để dữ liệu được dùng/công bố cho mục đích nhạy cảm; vi phạm phải BLOCKED.
- **Signal health:** quy tắc có được đánh giá với đầy đủ chứng cứ hay không.
- **Incident state:** đã nhận/đang sửa/chờ duyệt/đã đóng, không đồng nghĩa trực tiếp với quality status.
- **Publication state:** APPROVED/PROVISIONAL/BLOCKED là quyết định ở bước sau, không tự suy từ tổng điểm.

Ví dụ: thanh toán có accuracy 97,5% (dưới SLO 99,5%) nhưng còn có **1 amount mismatch** và **1 business key duplicate**. Khi chính sách settlement yêu cầu **0 mismatch, 0 duplicate**, trạng thái không phải đơn thuần AT_RISK mà là **BLOCKED**.

### 6.2. Quy tắc xếp trạng thái theo độ ưu tiên

1. **BLOCKED:** evaluator ERROR/không đủ bằng chứng, owner history không đúng một nhóm, denominator không có, thiếu reference coverage hard gate, thiếu expected keys dưới hard gate, hoặc critical business rule bị vi phạm.
2. **AT_RISK:** có đủ bằng chứng và không vướng hard gate, nhưng ít nhất một trong sáu tỷ lệ thấp hơn SLO của dataset.
3. **HEALTHY:** đủ evidence, các hard gates PASS và cả sáu chiều đạt SLO.

**Không mặc định:** khi không đo được accuracy hoặc reference timeout, không xếp HEALTHY chỉ vì `AVG` bỏ qua NULL. Chính sách ứng dụng có thể có trạng thái riêng `UNKNOWN_EVIDENCE`/`ERROR_EVALUATING`, nhưng **publication phải fail closed** với các dữ liệu critical.

### 6.3. Chính sách SLO của ba dataset trong ví dụ

Các ngưỡng dưới là **giả định giảng dạy**, không phải chuẩn ngành:

| Dataset | C | V | A | K | U | T | Min ref coverage | Hard min C | CDE gate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `orders_core` | 99% | 99% | 99% | 99% | 99% | 98% | **95%** | **95%** | Không zero-defect settlement |
| `payments_settlement` | 99% | 99% | 99,5% | 99% | **100%** | 95% | **95%** | **99%** | **0 duplicate và 0 reference mismatch** |
| `customer_profiles` | 99% | 98% | 99% | 98% | 99% | **95%** | **80%** | **95%** | Không zero-defect settlement |

C = completeness, V = validity, A = accuracy, K = consistency, U = uniqueness, T = timeliness. **Min ref coverage** và **Hard min C** là các gates riêng, không phải số thay thế SLO.

### 6.4. Tránh score trung bình che lỗi

Giả sử năm chiều đạt 100%, nhưng accuracy missing reference hoàn toàn. Công thức tính trung bình trên năm chiều có số liệu có thể cho 100%. Đây là **false confidence**.

Cần hiển thị:
- 6 chiều riêng biệt, không che UNKNOWN.
- Reference/manifest evidence coverage.
- Critical violations / source incidents.
- Dataset-level trạng thái theo policy.
- Nhóm owner và thời hạn hành động.

Nếu muốn composite score cho xu hướng, trọng số, coverage và hard gates phải **version hóa**; score không thay trạng thái chặn công bố.

## 7. Bộ dữ liệu thực hành: ba dataset qua hai ngày

### 7.1. Phạm vi synthetic data

Ta dùng **đúng một ảnh chụp cho mỗi dataset trong mỗi ngày**, tức **3 dataset × 2 ngày = 6 ảnh chụp tất cả**, trong hai ngày UTC **08/12/2026** và **09/12/2026**.

Tất cả source manifests, ledger và các số đếm đều **giả lập**. Mục tiêu là tự tính metric, điều kiện hard gate, owner hiệu lực và status, **không kết luận về hệ thống sản xuất**.

### 7.2. Các bộ đếm đã chốt

| Date | Dataset | Expected E | Matched M | Physical P | Distinct D | Valid V | Consistent K | Timely T | Assessed R | Ref pass A |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 08/12 | orders_core | 100 | 99 | 100 | 99 | 98 | 98 | 95 | 95 | 94 |
| 08/12 | payments_settlement | 50 | 50 | 50 | 50 | 50 | 50 | 49 | 50 | 50 |
| 08/12 | customer_profiles | 200 | 198 | 198 | 198 | 195 | 194 | 190 | 40 | 39 |
| 09/12 | orders_core | 100 | 100 | **101** | 100 | 100 | 100 | 99 | 100 | 99 |
| 09/12 | payments_settlement | 50 | **49** | 50 | **49** | 49 | 48 | 45 | **40** | **39** |
| 09/12 | customer_profiles | 200 | 200 | **201** | 200 | 198 | 199 | **190** | **170** | **169** |

Định nghĩa:
- `P−D` mô tả phần deliveries dư do business keys trùng trong demo; **không** tự suy đó luôn là duplicate trong mọi source với nhiều lifecycle events.
- `R−A` là số key có reference nhưng **đối chiếu không đạt**, trên population đã được đánh giá.
- `E−M` là số expected keys **chưa quan sát**, không được coi là không tồn tại nghiệp vụ.
- `P−T` là số physical rows **không đáp ứng timeliness rule** theo cutoff, không nhất thiết các bản này cũng invalid.
- Bộ dữ liệu được chốt với một `evaluation_cutoff`/snapshot version, không cập nhật row theo dòng sự kiện tức thời mà không phiên bản.

### 7.3. Các giá trị tính tay ngày 09/12

| Dimension | orders_core | payments_settlement | customer_profiles |
|---|---:|---:|---:|
| Completeness | 100/100 = **100%** | 49/50 = **98%** | 200/200 = **100%** |
| Validity | 100/101 ≈ **99,01%** | 49/50 = **98%** | 198/201 ≈ **98,51%** |
| Accuracy | 99/100 = **99%** | 39/40 = **97,50%** | 169/170 ≈ **99,41%** |
| Consistency | 100/101 ≈ **99,01%** | 48/50 = **96%** | 199/201 ≈ **99,00%** |
| Uniqueness | 100/101 ≈ **99,01%** | 49/50 = **98%** | 200/201 ≈ **99,50%** |
| Timeliness | 99/101 ≈ **98,02%** | 45/50 = **90%** | 190/201 ≈ **94,53%** |
| Reference coverage | 100/100 = **100%** | 40/50 = **80%** | 170/200 = **85%** |

### 7.4. Golden status ngày 09/12

| Dataset | Owner tại snapshot | Trạng thái | Lý do |
|---|---|---|---|
| `orders_core` | team_orders | **HEALTHY** | Đủ evidence; sáu chiều và hard gates đều đạt |
| `payments_settlement` | team_finance_ops | **BLOCKED** | Coverage 80% <95%, completeness 98% < hard 99%, **1 mismatch**, **1 duplicate** |
| `customer_profiles` | team_crm_platform | **AT_RISK** | Coverage 85% ≥80%; chỉ timeliness 94,53% thấp hơn SLO 95% |

Tổng thẻ ngày mới nhất: **1 HEALTHY, 1 AT_RISK, 1 BLOCKED**. Tất cả ba dataset có **owner chính rõ ràng**. Dữ liệu ngày trước dùng để xem trend, không được cộng hai ngày và dùng làm “số hôm nay”.

### 7.5. Lịch sử và chuyển owner

Ngày 08/12:
- `orders_core` **AT_RISK** (validity, accuracy, consistency và timeliness dưới SLO).
- `payments_settlement` **HEALTHY** (mọi ngưỡng và hard gate đạt).
- `customer_profiles` **BLOCKED** (reference coverage 40/200=20%, dưới hard min80%).

Ngày 09/12:
- Orders đã **cải thiện** lên HEALTHY.
- Payments từ HEALTHY xuống BLOCKED, cần ưu tiên financial incident.
- Customer từ BLOCKED sang AT_RISK sau cải thiện reference coverage, nhưng cần khắc phục timeliness; đồng thời **owner đã đổi đội từ ngày 09/12**.

**Lưu ý:** người xem phải biết *vì sao status đổi*. Không chỉ vẽ mũi tên tốt/xấu mà thiếu reason, cutoff, rule version và thay đổi owner.

## 8. Thiết kế màn hình: tổng quan, danh sách, chi tiết và công việc theo owner

### 8.1. Phân cấp thông tin cho người dùng

~~~text
DATA QUALITY MONITORING / UTC date 2026-12-09
Filters: domain | dataset | owner | severity | status | period
        source | rule version | snapshot cut-off | criticality

Summary:
  datasets with evidence: 3 / 3
  HEALTHY 1 | AT_RISK 1 | BLOCKED 1
  financial CDE blocked: 1
  unresolved incidents: 4 (synthetic example below)

Table:
  Dataset             Owner            Status     C   V   A   K   U   T  Ref cov
  orders_core         team_orders      HEALTHY   100  99  99  99  99  98    100
  payments_settlement team_finance_ops BLOCKED    98  98  98  96  98  90     80
  customer_profiles   team_crm_platform AT_RISK  100  99  99  99 100  95     85

Drill-down:
  snapshot -> dimension -> rule -> affected keys -> evidence/owner
  incident backlog -> acknowledgment -> corrective action -> audit
~~~

Các số trong mock-up đã **làm tròn về 0–100% để dễ minh họa giao diện**; khi quyết định gate, cần dùng tỷ lệ **chưa làm tròn** (ví dụ `190/201≈94,53%` dưới 95%, dù màn hình cột T có thể hiển thị 95 nếu làm tròn 0 chữ số). Production nên hiển thị **ít nhất hai chữ số thập phân** và tooltip/mẫu số.

### 8.2. Cột bắt buộc trên bảng theo dataset

| Cột/nhóm | Nội dung tối thiểu | Không nên |
|---|---|---|
| Identity | Dataset, domain, criticality, source | Dùng tên hiển thị làm unique key |
| Temporal | Snapshot date, evaluation cutoff, freshness | Lẫn ngày business và processing time |
| Responsibility | Primary owner, deputy, steward, current assignee | Một email cá nhân hardcoded |
| Quality | Sáu chiều với numerator/denominator; coverage | Mỗi ô chỉ một màu không có mẫu số |
| Decision | HEALTHY/AT_RISK/BLOCKED và primary reason | Dùng score trung bình thay gate |
| Action | Incident count, oldest OPEN age, due_at, ACK state | Trạng thái “red” nhưng không có đường xử lý |
| Evidence | Manifest, reference, run/rule version | Kết luận accuracy thiếu source |
| Trend | So snapshot tương đương và policy version | So hai kỳ khác definition |

### 8.3. Drill-down theo owner

Khi chọn `team_finance_ops`, người xem phải thấy:

1. Những dataset team này sở hữu **ở thời điểm đang chọn**.
2. Các dataset hiện bị BLOCKED/AT_RISK và lý do cụ thể.
3. Những incident team đang được **giao xử lý hiện tại**, kể cả incident từ owner cũ sau handover hợp lệ.
4. Hạn xử lý, ACK, escalation, impact estimate và link runbook.
5. Những bản ghi/cột/rule bị ảnh hưởng, qua quyền truy cập thích hợp.
6. Bằng chứng correction/reconciliation và lịch sử quyết định.

**Owner-as-of** và **current assignee** không phải cùng một trường. Hai bảng lọc phải ghi nhãn rõ để tránh dashboard xóa mất trách nhiệm lịch sử khi có tái cơ cấu.

### 8.4. Hiển thị rủi ro có cân nhắc màu sắc và accessibility

Không truyền thông trạng thái chỉ bằng màu đỏ/vàng/xanh: có **nhãn chữ, biểu tượng hoặc pattern, giải thích nguyên nhân, thời điểm cập nhật**. Sắp xếp ưu tiên theo *criticality → BLOCKED → tuổi sự cố → impact*, không chỉ theo tên dataset.

Màn hình nên phân biệt **data-quality state** với **monitoring-evaluator health**. Nếu job đo bị lỗi, hiển thị `ERROR_EVALUATING / NO_FRESH_MEASUREMENT`; không giữ một thẻ xanh của hôm qua mà không ghi tuổi của nó.

## 9. Quy tắc báo động theo owner và vòng đời sự cố

### 9.1. Phân tuyến báo động

- **P1 BLOCKED**: financial/CDE hard gate; notify primary owner và on-call, escalation khi quá SLA.
- **P2 AT_RISK**: có SLO breach nhưng không vướng hard gate; gửi queue cho owner và deputy, tránh làm nhiễu alerting.
- **P3 WATCH**: xu hướng xấu nhẹ hoặc giảm evidence có độ trễ chấp nhận được; ghi ticket/triage thay vì pager nếu chưa vượt ngưỡng.
- **MONITORING_ERROR**: evaluator/query/manifest không đánh giá được; gửi đội vận hành monitor và owner, không tự đổi thành dữ liệu đạt.

Chính sách thực tế phải phân biệt **severity của dữ liệu** và **severity vận hành**, đồng thời tránh suppression làm mất alert critical.

### 9.2. Lifecycle incident

~~~text
DETECTED
  -> ROUTED
  -> ACKNOWLEDGED
  -> INVESTIGATING
  -> MITIGATING / WAITING_SOURCE
  -> VALIDATED_CORRECTION
  -> AWAITING_APPROVAL
  -> RESOLVED / RESTATED
  -> CLOSED
~~~

Mỗi state transition cần `actor, timestamp, reason, evidence, policy_version`. Không cho người dùng chọn `RESOLVED` chỉ bằng đóng ticket nếu rule vẫn FAIL hoặc reference chưa sẵn sàng.

### 9.3. Tránh phát lại cảnh báo trùng

Fingerprint một sự cố có thể dùng:

~~~text
dataset_id
+ rule_id
+ affected_scope (partition/market)
+ policy_version
+ source_incident_signature
~~~

Window/time là một trường cần cân nhắc theo incident policy: mỗi snapshot mới có thể là **sự lặp lại của cùng nguyên nhân gốc**, không nhất thiết tạo một incident P1 mới mỗi ngày. Giữ riêng **evaluation events** và **incident lifecycle**.

Một record có ba rules FAIL không tự tạo ba pages cùng lúc; có thể gộp theo root cause, nhưng các failure reasons vẫn phải được lưu riêng phục vụ kiểm toán.

## 10. PostgreSQL: bảng catalog, chính sách, owner và dữ liệu snapshot

### 10.1. Chuẩn bị và phạm vi

Các ví dụ dưới sử dụng cú pháp PostgreSQL (`TEMP TABLE`, `LATERAL`, `FILTER`, `NUMERIC`). Hãy chạy **theo thứ tự trong cùng một SQL session** vì bảng tạm và view tồn tại trong session đó. Các dữ liệu đều là giả lập: không sửa bất kỳ hệ thống production hay bảng bên ngoài nào.

Các quy tắc chính:
- Owner theo thời gian được lưu riêng, **không hardcode trong snapshot metric**.
- SLO được lưu dạng **phân số từ 0 đến 1**, không phải string “99%”.
- Metrics lưu **numerator và denominator gốc**, không chỉ lưu tỷ lệ đã làm tròn.
- Một snapshot có ID, dataset, ngày, cutoff, manifest, reference và rule version.
- Mỗi trường đếm được kiểm tra miền để ngăn số vô lý đi vào dashboard.

### 10.2. Dataset catalog

~~~sql
CREATE TEMP TABLE dq_dataset_catalog (
    dataset_id TEXT PRIMARY KEY,
    business_domain TEXT NOT NULL,
    criticality TEXT NOT NULL CHECK (
        criticality IN ('STANDARD','CDE_FINANCIAL','CDE_PRIVACY')
    )
);

INSERT INTO dq_dataset_catalog VALUES
 ('orders_core','order_operations','STANDARD'),
 ('payments_settlement','financial_settlement','CDE_FINANCIAL'),
 ('customer_profiles','customer_domain','CDE_PRIVACY');
~~~

`CDE_PRIVACY` biểu thị tính nhạy cảm và yêu cầu phân quyền, **không tự đồng nghĩa** với một zero-defect settlement gate cho mọi rule. Chính sách chất lượng và quyền dùng dữ liệu phải tách bạch.

### 10.3. Lịch sử owner hiệu lực theo ngày

~~~sql
CREATE TEMP TABLE dq_owner_history (
    dataset_id TEXT NOT NULL
        REFERENCES dq_dataset_catalog(dataset_id),
    valid_from DATE NOT NULL,
    valid_to DATE,
    primary_owner TEXT NOT NULL,
    deputy_owner TEXT NOT NULL,
    steward_team TEXT NOT NULL,
    PRIMARY KEY (dataset_id,valid_from),
    CHECK (valid_to IS NULL OR valid_to>valid_from)
);

INSERT INTO dq_owner_history VALUES
 ('orders_core','2026-01-01',NULL,
  'team_orders','team_data_ops','team_dq_stewards'),
 ('payments_settlement','2026-01-01',NULL,
  'team_finance_ops','team_payments_sre',
  'team_finance_stewards'),
 ('customer_profiles','2026-01-01','2026-12-09',
  'team_customer_data','team_data_ops',
  'team_privacy_stewards'),
 ('customer_profiles','2026-12-09',NULL,
  'team_crm_platform','team_data_ops',
  'team_privacy_stewards');
~~~

Mốc valid_to là **exclusive**. Vì thế ảnh chụp customer_profiles ngày 08/12 chọn team_customer_data; ngày 09/12 chọn team_crm_platform, không chọn cả hai.

Primary key trên `(dataset_id,valid_from)` **chưa tự ngăn tất cả khoảng giao nhau**; bên dưới có kiểm tra số owner khớp mỗi snapshot. Production cần exclusion constraint theo daterange, giao dịch phê duyệt thay đổi owner và kiểm tra coverage cho **mọi ngày có hiệu lực**, không chỉ ngày sample.

### 10.4. SLO và hard-gate policy

~~~sql
CREATE TEMP TABLE dq_monitor_policy (
    dataset_id TEXT PRIMARY KEY
        REFERENCES dq_dataset_catalog(dataset_id),
    min_completeness NUMERIC NOT NULL,
    min_validity NUMERIC NOT NULL,
    min_accuracy NUMERIC NOT NULL,
    min_consistency NUMERIC NOT NULL,
    min_uniqueness NUMERIC NOT NULL,
    min_timeliness NUMERIC NOT NULL,
    min_reference_coverage NUMERIC NOT NULL,
    hard_min_completeness NUMERIC NOT NULL,
    financial_zero_defect BOOLEAN NOT NULL,
    CHECK (
      min_completeness BETWEEN 0 AND 1
      AND min_validity BETWEEN 0 AND 1
      AND min_accuracy BETWEEN 0 AND 1
      AND min_consistency BETWEEN 0 AND 1
      AND min_uniqueness BETWEEN 0 AND 1
      AND min_timeliness BETWEEN 0 AND 1
      AND min_reference_coverage BETWEEN 0 AND 1
      AND hard_min_completeness BETWEEN 0 AND 1
    )
);

INSERT INTO dq_monitor_policy VALUES
 ('orders_core',
  0.99,0.99,0.99,0.99,0.99,0.98,
  0.95,0.95,FALSE),
 ('payments_settlement',
  0.99,0.99,0.995,0.99,1.00,0.95,
  0.95,0.99,TRUE),
 ('customer_profiles',
  0.99,0.98,0.99,0.98,0.99,0.95,
  0.80,0.95,FALSE);
~~~

Trong demo, chính sách được giả định không đổi trong hai ngày. **Hệ thống thật cần policy version/effective interval**, vì so tỷ lệ qua hai kỳ với định nghĩa khác nhau có thể làm trend giả.

### 10.5. Bảng nguồn metric snapshot

~~~sql
CREATE TEMP TABLE dq_monitor_snapshot (
    snapshot_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL
        REFERENCES dq_dataset_catalog(dataset_id),
    snapshot_date DATE NOT NULL,
    evaluation_cutoff TIMESTAMPTZ NOT NULL,
    source_manifest_id TEXT NOT NULL,
    reference_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    evaluation_state TEXT NOT NULL
      CHECK (evaluation_state IN (
        'OK','PENDING','ERROR_EVALUATING'
      )),
    expected_keys INTEGER NOT NULL,
    matched_expected_keys INTEGER NOT NULL,
    physical_rows INTEGER NOT NULL,
    distinct_business_keys INTEGER NOT NULL,
    valid_rows INTEGER NOT NULL,
    consistent_rows INTEGER NOT NULL,
    timely_rows INTEGER NOT NULL,
    reference_assessed_keys INTEGER NOT NULL,
    reference_pass_keys INTEGER NOT NULL,
    UNIQUE(dataset_id,snapshot_date),
    CHECK (
      expected_keys>0
      AND physical_rows>=0
      AND matched_expected_keys BETWEEN 0 AND expected_keys
      AND distinct_business_keys BETWEEN 0 AND physical_rows
      AND valid_rows BETWEEN 0 AND physical_rows
      AND consistent_rows BETWEEN 0 AND physical_rows
      AND timely_rows BETWEEN 0 AND physical_rows
      AND reference_assessed_keys BETWEEN 0 AND expected_keys
      AND reference_pass_keys BETWEEN 0 AND reference_assessed_keys
    )
);

INSERT INTO dq_monitor_snapshot VALUES
 ('orders_20261208','orders_core','2026-12-08',
  '2026-12-08 23:59:00+00','manifest-orders-08',
  'ref-orders-08','dq-orders-v1','OK',
  100,99,100,99,98,98,95,95,94),
 ('payments_20261208','payments_settlement','2026-12-08',
  '2026-12-08 23:59:00+00','manifest-pay-08',
  'ref-pay-08','dq-pay-v1','OK',
  50,50,50,50,50,50,49,50,50),
 ('customers_20261208','customer_profiles','2026-12-08',
  '2026-12-08 23:59:00+00','manifest-customer-08',
  'ref-customer-08','dq-customer-v1','OK',
  200,198,198,198,195,194,190,40,39),
 ('orders_20261209','orders_core','2026-12-09',
  '2026-12-09 23:59:00+00','manifest-orders-09',
  'ref-orders-09','dq-orders-v1','OK',
  100,100,101,100,100,100,99,100,99),
 ('payments_20261209','payments_settlement','2026-12-09',
  '2026-12-09 23:59:00+00','manifest-pay-09',
  'ref-pay-09','dq-pay-v1','OK',
  50,49,50,49,49,48,45,40,39),
 ('customers_20261209','customer_profiles','2026-12-09',
  '2026-12-09 23:59:00+00','manifest-customer-09',
  'ref-customer-09','dq-customer-v1','OK',
  200,200,201,200,198,199,190,170,169);
~~~

**Giới hạn của cấu trúc demo:** constraint UNIQUE dataset×date thể hiện một ảnh chụp canonical mỗi ngày. Production nên hỗ trợ `snapshot_revision` hoặc `supersedes_snapshot_id`, không overwrite nếu dữ liệu được đối soát/bù muộn; view latest phải xác định quy tắc chọn một phiên bản có hiệu lực.

### 10.6. Kiểm tra thô và số bản theo ngày

~~~sql
SELECT
    snapshot_date,
    COUNT(*) AS datasets_measured,
    SUM(expected_keys) AS expected_key_counts_across_datasets,
    SUM(physical_rows) AS physical_rows_across_datasets
FROM dq_monitor_snapshot
GROUP BY snapshot_date
ORDER BY snapshot_date;
~~~

Kỳ vọng **3 datasets trên mỗi ngày**. Tổng expected/physical trong truy vấn chỉ dùng để xem **volume**, không gọi đó là mẫu số chung của một tỷ lệ accuracy/uniqueness toàn doanh nghiệp nếu population/trọng số/định nghĩa giữa dataset khác nhau.

## 11. PostgreSQL: tính sáu tỷ lệ và nối owner theo thời điểm

### 11.1. Một view có numerator/denominator và policy

~~~sql
CREATE TEMP VIEW dq_monitor_scored AS
SELECT
    s.*,
    c.business_domain,
    c.criticality,
    p.min_completeness,
    p.min_validity,
    p.min_accuracy,
    p.min_consistency,
    p.min_uniqueness,
    p.min_timeliness,
    p.min_reference_coverage,
    p.hard_min_completeness,
    p.financial_zero_defect,
    owner_state.owner_matches,
    CASE
      WHEN owner_state.owner_matches=1
        THEN owner_state.primary_owner
    END AS owner_team,
    CASE
      WHEN owner_state.owner_matches=1
        THEN owner_state.deputy_owner
    END AS deputy_team,
    CASE
      WHEN owner_state.owner_matches=1
        THEN owner_state.steward_team
    END AS steward_team,

    s.matched_expected_keys::NUMERIC
      / NULLIF(s.expected_keys,0)
      AS completeness_ratio,
    s.valid_rows::NUMERIC
      / NULLIF(s.physical_rows,0)
      AS validity_ratio,
    s.reference_pass_keys::NUMERIC
      / NULLIF(s.reference_assessed_keys,0)
      AS accuracy_ratio,
    s.consistent_rows::NUMERIC
      / NULLIF(s.physical_rows,0)
      AS consistency_ratio,
    s.distinct_business_keys::NUMERIC
      / NULLIF(s.physical_rows,0)
      AS uniqueness_ratio,
    s.timely_rows::NUMERIC
      / NULLIF(s.physical_rows,0)
      AS timeliness_ratio,
    s.reference_assessed_keys::NUMERIC
      / NULLIF(s.expected_keys,0)
      AS reference_coverage_ratio
FROM dq_monitor_snapshot AS s
JOIN dq_dataset_catalog AS c
  ON c.dataset_id=s.dataset_id
JOIN dq_monitor_policy AS p
  ON p.dataset_id=s.dataset_id
LEFT JOIN LATERAL (
    SELECT
        COUNT(*) AS owner_matches,
        MIN(h.primary_owner) AS primary_owner,
        MIN(h.deputy_owner) AS deputy_owner,
        MIN(h.steward_team) AS steward_team
    FROM dq_owner_history AS h
    WHERE h.dataset_id=s.dataset_id
      AND s.snapshot_date>=h.valid_from
      AND (
        h.valid_to IS NULL
        OR s.snapshot_date<h.valid_to
      )
) AS owner_state ON TRUE;
~~~

Vì `COUNT(*)` trong subquery owner không có GROUP BY, nó trả **một hàng kể cả khi không tìm thấy owner**, với `owner_matches=0`. Không bao giờ “chọn đại MIN(owner_team)” nếu số owner khớp lớn hơn một; view chỉ hiển thị owner khi **đúng một**.

### 11.2. Xem tỷ lệ chưa làm tròn và dạng hiển thị

~~~sql
SELECT
    snapshot_date,
    dataset_id,
    owner_team,
    owner_matches,
    ROUND(100*completeness_ratio,2)
      AS completeness_pct,
    ROUND(100*validity_ratio,2)
      AS validity_pct,
    ROUND(100*accuracy_ratio,2)
      AS accuracy_pct,
    ROUND(100*consistency_ratio,2)
      AS consistency_pct,
    ROUND(100*uniqueness_ratio,2)
      AS uniqueness_pct,
    ROUND(100*timeliness_ratio,2)
      AS timeliness_pct,
    ROUND(100*reference_coverage_ratio,2)
      AS reference_coverage_pct
FROM dq_monitor_scored
ORDER BY snapshot_date,dataset_id;
~~~

**Chỉ ROUND khi trình bày.** So ngưỡng dưới đây phải dùng các cột `*_ratio` ở độ chính xác NUMERIC gốc, vì `94,53%` nếu làm tròn phần trăm nguyên sẽ hiển thị 95% nhưng thực tế **thấp hơn SLO 95%**.

### 11.3. Kiểm chứng owner duy nhất tại mỗi snapshot

~~~sql
SELECT
    snapshot_id,
    dataset_id,
    snapshot_date,
    owner_matches
FROM dq_monitor_scored
WHERE owner_matches<>1
ORDER BY snapshot_date,dataset_id;
~~~

Kết quả demo: **0 hàng**. Nếu có 0 hoặc 2 owner, dashboard phải **BLOCKED** hoặc hiển thị riêng trạng thái governance error, đồng thời mở ticket cho đội metadata governance.

### 11.4. Xem lịch sử owner đúng hiệu lực

~~~sql
SELECT
    snapshot_date,
    dataset_id,
    owner_team,
    deputy_team,
    steward_team
FROM dq_monitor_scored
WHERE dataset_id='customer_profiles'
ORDER BY snapshot_date;
~~~

Kỳ vọng:

~~~text
2026-12-08 customer_profiles team_customer_data
2026-12-09 customer_profiles team_crm_platform
~~~

Nếu sử dụng bảng catalog có “current owner” để JOIN mọi snapshot, kết quả ngày 08 sẽ bị **ghi lại lịch sử**, làm phân tích trách nhiệm trước/sau handover sai.

## 12. PostgreSQL: tính trạng thái HEALTHY, AT_RISK và BLOCKED

### 12.1. Liệt kê từng SLO và hard gate bị vi phạm

Các flags sau sử dụng tỷ lệ **chưa ROUND** và các cột trong `dq_monitor_scored`:

~~~sql
CREATE TEMP VIEW dq_monitor_decisions AS
SELECT
    s.*,
    ARRAY_REMOVE(ARRAY[
      CASE WHEN s.completeness_ratio
           <s.min_completeness
        THEN 'COMPLETENESS' END,
      CASE WHEN s.validity_ratio
           <s.min_validity
        THEN 'VALIDITY' END,
      CASE WHEN s.accuracy_ratio
           <s.min_accuracy
        THEN 'ACCURACY' END,
      CASE WHEN s.consistency_ratio
           <s.min_consistency
        THEN 'CONSISTENCY' END,
      CASE WHEN s.uniqueness_ratio
           <s.min_uniqueness
        THEN 'UNIQUENESS' END,
      CASE WHEN s.timeliness_ratio
           <s.min_timeliness
        THEN 'TIMELINESS' END
    ]::TEXT[], NULL::TEXT) AS violated_slos,

    ARRAY_REMOVE(ARRAY[
      CASE WHEN s.evaluation_state<>'OK'
        THEN 'EVALUATOR_NOT_OK' END,
      CASE WHEN s.owner_matches<>1
        THEN 'OWNER_ASSIGNMENT_INVALID' END,
      CASE WHEN s.expected_keys=0
             OR s.physical_rows=0
             OR s.reference_assessed_keys=0
        THEN 'MISSING_DENOMINATOR_OR_EVIDENCE' END,
      CASE WHEN s.reference_coverage_ratio
           <s.min_reference_coverage
        THEN 'REFERENCE_COVERAGE' END,
      CASE WHEN s.completeness_ratio
           <s.hard_min_completeness
        THEN 'HARD_COMPLETENESS' END,
      CASE WHEN s.financial_zero_defect
             AND s.physical_rows>s.distinct_business_keys
        THEN 'FINANCIAL_DUPLICATE_KEY' END,
      CASE WHEN s.financial_zero_defect
             AND s.reference_assessed_keys
                 >s.reference_pass_keys
        THEN 'FINANCIAL_REFERENCE_MISMATCH' END
    ]::TEXT[], NULL::TEXT) AS violated_hard_gates,

    CASE
      WHEN s.evaluation_state<>'OK'
        THEN 'BLOCKED'
      WHEN s.owner_matches<>1
        THEN 'BLOCKED'
      WHEN s.expected_keys=0
        OR s.physical_rows=0
        OR s.reference_assessed_keys=0
        THEN 'BLOCKED'
      WHEN s.financial_zero_defect
       AND (
        s.physical_rows>s.distinct_business_keys
        OR s.reference_assessed_keys>s.reference_pass_keys
       )
        THEN 'BLOCKED'
      WHEN s.reference_coverage_ratio
         <s.min_reference_coverage
        THEN 'BLOCKED'
      WHEN s.completeness_ratio
         <s.hard_min_completeness
        THEN 'BLOCKED'
      WHEN s.completeness_ratio<s.min_completeness
        OR s.validity_ratio<s.min_validity
        OR s.accuracy_ratio<s.min_accuracy
        OR s.consistency_ratio<s.min_consistency
        OR s.uniqueness_ratio<s.min_uniqueness
        OR s.timeliness_ratio<s.min_timeliness
        THEN 'AT_RISK'
      ELSE 'HEALTHY'
    END AS quality_status,

    CASE
      WHEN s.evaluation_state<>'OK'
        THEN 'EVALUATOR_NOT_OK'
      WHEN s.owner_matches<>1
        THEN 'OWNER_ASSIGNMENT_INVALID'
      WHEN s.expected_keys=0
        OR s.physical_rows=0
        OR s.reference_assessed_keys=0
        THEN 'MISSING_DENOMINATOR_OR_EVIDENCE'
      WHEN s.financial_zero_defect
       AND (
        s.physical_rows>s.distinct_business_keys
        OR s.reference_assessed_keys>s.reference_pass_keys
       )
        THEN 'FINANCIAL_ZERO_DEFECT_GATE'
      WHEN s.reference_coverage_ratio
         <s.min_reference_coverage
        THEN 'REFERENCE_COVERAGE_BELOW_GATE'
      WHEN s.completeness_ratio
         <s.hard_min_completeness
        THEN 'COMPLETENESS_BELOW_HARD_GATE'
      WHEN s.completeness_ratio<s.min_completeness
        OR s.validity_ratio<s.min_validity
        OR s.accuracy_ratio<s.min_accuracy
        OR s.consistency_ratio<s.min_consistency
        OR s.uniqueness_ratio<s.min_uniqueness
        OR s.timeliness_ratio<s.min_timeliness
        THEN 'SLO_BREACH'
      ELSE 'ALL_APPLICABLE_GATES_PASS'
    END AS primary_reason
FROM dq_monitor_scored AS s;
~~~

**Lưu cả hai mảng** `violated_slos` và `violated_hard_gates` để thấy mọi vi phạm, không chỉ `primary_reason`. Lý do chính được chọn theo policy priority, không phải tự `MIN(reason_code)` theo bảng chữ cái.

### 12.2. Đối chiếu kết quả của cả sáu snapshots

~~~sql
SELECT
    snapshot_date,
    dataset_id,
    owner_team,
    quality_status,
    primary_reason,
    violated_slos,
    violated_hard_gates
FROM dq_monitor_decisions
ORDER BY snapshot_date,dataset_id;
~~~

Kỳ vọng:

| Date | Dataset | Status | Primary reason |
|---|---|---|---|
| 08/12 | customer_profiles | **BLOCKED** | REFERENCE_COVERAGE_BELOW_GATE |
| 08/12 | orders_core | **AT_RISK** | SLO_BREACH |
| 08/12 | payments_settlement | **HEALTHY** | ALL_APPLICABLE_GATES_PASS |
| 09/12 | customer_profiles | **AT_RISK** | SLO_BREACH |
| 09/12 | orders_core | **HEALTHY** | ALL_APPLICABLE_GATES_PASS |
| 09/12 | payments_settlement | **BLOCKED** | FINANCIAL_ZERO_DEFECT_GATE |

Khả năng hiển thị nhiều lý do là cần thiết: payments ngày 09 có **4 lý do hard gate** ở góc nhìn tổng hợp? Cụ thể **REFERENCE_COVERAGE, HARD_COMPLETENESS, FINANCIAL_DUPLICATE_KEY và FINANCIAL_REFERENCE_MISMATCH**, tổng **4 hard-gate flags**. Đây là **4 loại vi phạm**, không mặc định 4 bản ghi lỗi khác nhau.

### 12.3. Lấy ảnh chụp mới nhất của mỗi dataset

~~~sql
CREATE TEMP VIEW dq_latest_dashboard AS
WITH ranked AS (
    SELECT
        d.*,
        ROW_NUMBER() OVER (
            PARTITION BY dataset_id
            ORDER BY
                snapshot_date DESC,
                evaluation_cutoff DESC,
                snapshot_id DESC
        ) AS version_rank
    FROM dq_monitor_decisions AS d
)
SELECT *
FROM ranked
WHERE version_rank=1;
~~~

### 12.4. Dashboard chi tiết theo dataset mới nhất

~~~sql
SELECT
    dataset_id,
    snapshot_date,
    owner_team,
    deputy_team,
    criticality,
    quality_status,
    primary_reason,
    ROUND(100*completeness_ratio,2)
      AS completeness_pct,
    ROUND(100*validity_ratio,2)
      AS validity_pct,
    ROUND(100*accuracy_ratio,2)
      AS accuracy_pct,
    ROUND(100*consistency_ratio,2)
      AS consistency_pct,
    ROUND(100*uniqueness_ratio,2)
      AS uniqueness_pct,
    ROUND(100*timeliness_ratio,2)
      AS timeliness_pct,
    ROUND(100*reference_coverage_ratio,2)
      AS coverage_pct,
    violated_hard_gates,
    violated_slos
FROM dq_latest_dashboard
ORDER BY
    CASE quality_status
      WHEN 'BLOCKED' THEN 1
      WHEN 'AT_RISK' THEN 2
      ELSE 3
    END,
    dataset_id;
~~~

Kỳ vọng đúng **ba dòng**: payments BLOCKED, customer AT_RISK, orders HEALTHY. Cột `coverage_pct=80.00` ở payments phải rõ ràng ngay cạnh `accuracy_pct=97.50`.

### 12.5. Ba thẻ tổng quan

~~~sql
SELECT
    COUNT(*) AS total_datasets,
    COUNT(*) FILTER (
      WHERE quality_status='HEALTHY'
    ) AS healthy_count,
    COUNT(*) FILTER (
      WHERE quality_status='AT_RISK'
    ) AS at_risk_count,
    COUNT(*) FILTER (
      WHERE quality_status='BLOCKED'
    ) AS blocked_count,
    COUNT(*) FILTER (
      WHERE quality_status='BLOCKED'
        AND criticality='CDE_FINANCIAL'
    ) AS financial_cde_blocked
FROM dq_latest_dashboard;
~~~

Kỳ vọng:

~~~text
total_datasets=3
healthy_count=1
at_risk_count=1
blocked_count=1
financial_cde_blocked=1
~~~

**Không** hiển thị snapshot hôm qua như hôm nay mà không đánh dấu dữ liệu stale. Trong sản xuất cần thêm `latest_cutoff_age` và hợp đồng freshness; nếu không có snapshot mới đúng thời hạn, bảng monitoring phải có trạng thái **MONITORING_STALE** riêng.

## 13. PostgreSQL: incident ledger, routing và hàng đợi công việc của owner

### 13.1. Tách đánh giá chất lượng khỏi vòng đời incident

Một dataset có thể có **nhiều lỗi rule** nhưng chỉ một incident root cause; hoặc một incident vẫn mở sau khi snapshot mới đã qua rule vì đang chờ business approval. Do đó:

- Bảng `dq_monitor_decisions` mô tả chất lượng theo snapshot và policy.
- Bảng `dq_monitor_incident` mô tả người phụ trách, thời hạn, ACK và correction.
- Incident tham chiếu snapshot/rule và source evidence, nhưng **incident status không thay dataset quality status**.
- Owner as-of và assignee hiện tại có thể khác nhau sau handover; cả hai phải giữ.

### 13.2. Tạo bảng sự cố giả lập

~~~sql
CREATE TEMP TABLE dq_monitor_incident (
    incident_id TEXT PRIMARY KEY,
    snapshot_id TEXT NOT NULL
        REFERENCES dq_monitor_snapshot(snapshot_id),
    rule_id TEXT NOT NULL,
    severity TEXT NOT NULL
        CHECK (severity IN ('P1','P2','P3')),
    affected_records INTEGER NOT NULL
        CHECK (affected_records>=0),
    incident_status TEXT NOT NULL
        CHECK (incident_status IN (
          'OPEN','ACKNOWLEDGED','INVESTIGATING',
          'RESOLVED','CLOSED'
        )),
    original_owner TEXT NOT NULL,
    current_assignee TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    acknowledged_at TIMESTAMPTZ,
    resolved_at TIMESTAMPTZ,
    CHECK (due_at>=detected_at),
    CHECK (
      acknowledged_at IS NULL
      OR acknowledged_at>=detected_at
    ),
    CHECK (
      resolved_at IS NULL
      OR resolved_at>=detected_at
    )
);

INSERT INTO dq_monitor_incident VALUES
 ('PAY-001','payments_20261209',
  'accuracy_reference_mismatch','P1',1,
  'OPEN','team_finance_ops','team_finance_ops',
  '2026-12-10 00:00:00+00',
  '2026-12-10 02:00:00+00',
  NULL,NULL),

 ('PAY-002','payments_20261209',
  'reference_coverage','P1',10,
  'ACKNOWLEDGED','team_finance_ops','team_finance_ops',
  '2026-12-10 00:00:00+00',
  '2026-12-10 06:00:00+00',
  '2026-12-10 00:10:00+00',NULL),

 ('PAY-003','payments_20261209',
  'duplicate_business_key','P1',1,
  'OPEN','team_finance_ops','team_finance_ops',
  '2026-12-10 00:00:00+00',
  '2026-12-10 08:00:00+00',
  NULL,NULL),

 ('CRM-001','customers_20261209',
  'timeliness_slo_breach','P2',11,
  'ACKNOWLEDGED','team_crm_platform','team_crm_platform',
  '2026-12-10 00:00:00+00',
  '2026-12-10 12:00:00+00',
  '2026-12-10 01:00:00+00',NULL),

 ('CRM-000','customers_20261208',
  'reference_coverage','P1',160,
  'RESOLVED','team_customer_data','team_customer_data',
  '2026-12-09 00:00:00+00',
  '2026-12-09 08:00:00+00',
  '2026-12-09 01:00:00+00',
  '2026-12-09 06:00:00+00');
~~~

Số `affected_records` là **số ảnh hưởng theo rule**, không mặc nhiên các tập key rời nhau. PAY-002 có 10 expected keys chưa được kiểm chứng reference (50−40); PAY-001 có một assessed mismatch; PAY-003 có một duplicate delivery. **Không cộng 10+1+1 để khẳng định có 12 key khác nhau bị lỗi.**

CRM-001 có `201−190=11` deliveries không đúng hạn. CRM-000 là sự cố coverage ngày 08 đã RESOLVED; nó vẫn lưu audit với owner cũ, không bị xóa khi đổi sang team_crm_platform.

### 13.3. Danh sách sự cố chưa đóng tại thời điểm cố định

Để truy vấn tái lập, dùng `as_of=2026-12-10 04:00 UTC`, không phụ thuộc đồng hồ của máy học:

~~~sql
SELECT
    i.incident_id,
    s.dataset_id,
    s.snapshot_date,
    i.rule_id,
    i.severity,
    i.affected_records,
    i.incident_status,
    i.original_owner,
    i.current_assignee,
    i.acknowledged_at,
    i.due_at,
    (
      i.due_at <
       TIMESTAMPTZ '2026-12-10 04:00:00+00'
    ) AS overdue_at_cutoff,
    (
      TIMESTAMPTZ '2026-12-10 04:00:00+00'
        - i.detected_at
    ) AS incident_age
FROM dq_monitor_incident AS i
JOIN dq_monitor_snapshot AS s
  ON s.snapshot_id=i.snapshot_id
WHERE i.incident_status NOT IN ('RESOLVED','CLOSED')
ORDER BY i.severity,i.due_at,i.incident_id;
~~~

Kỳ vọng **4 incident chưa đóng**: PAY-001, PAY-002, PAY-003, CRM-001. Trong đó **PAY-001 đã quá hạn** lúc 04:00 UTC; các incident còn lại chưa tới due_at theo ví dụ.

**Overdue theo due_at** không đồng nghĩa đã quá hạn ACK; nên có deadlines riêng cho acknowledgment và resolution.

### 13.4. Worklist theo assignee hiện tại

~~~sql
SELECT
    current_assignee,
    COUNT(*) AS unresolved_incidents,
    COUNT(*) FILTER (
      WHERE severity='P1'
    ) AS p1_incidents,
    COUNT(*) FILTER (
      WHERE incident_status='OPEN'
    ) AS unacknowledged_open_incidents,
    COUNT(*) FILTER (
      WHERE due_at
        < TIMESTAMPTZ '2026-12-10 04:00:00+00'
    ) AS overdue_incidents
FROM dq_monitor_incident
WHERE incident_status NOT IN ('RESOLVED','CLOSED')
GROUP BY current_assignee
ORDER BY p1_incidents DESC,current_assignee;
~~~

Kỳ vọng:

| Assignee | Unresolved | P1 | OPEN (chưa ACK) | Overdue |
|---|---:|---:|---:|---:|
| `team_finance_ops` | 3 | 3 | 2 | 1 |
| `team_crm_platform` | 1 | 0 | 0 | 0 |

Lọc theo **current_assignee** cho công việc đang xử lý; lọc theo **owner_team as-of snapshot** cho trách nhiệm lúc đo. Hai nhóm không nhất thiết trùng nhau sau handover.

### 13.5. Gắn số sự cố vào bảng dataset mới nhất

~~~sql
SELECT
    d.dataset_id,
    d.owner_team,
    d.quality_status,
    COUNT(i.incident_id) FILTER (
      WHERE i.incident_status NOT IN (
        'RESOLVED','CLOSED'
      )
    ) AS unresolved_for_latest_snapshot
FROM dq_latest_dashboard AS d
LEFT JOIN dq_monitor_incident AS i
  ON i.snapshot_id=d.snapshot_id
GROUP BY
    d.dataset_id,d.owner_team,d.quality_status
ORDER BY d.dataset_id;
~~~

Kỳ vọng: **orders=0, payments=3, customers=1**. Một incident từ snapshot cũ có thể vẫn chưa đóng; truy vấn này **cố ý chỉ đếm incident của snapshot mới nhất**. Nếu mục tiêu là backlog mọi kỳ, JOIN incidents theo dataset qua bảng snapshot và không giới hạn latest snapshot_id.

### 13.6. Cảnh báo chưa nhận xử lý

~~~sql
SELECT
    incident_id,
    current_assignee,
    severity,
    detected_at
FROM dq_monitor_incident
WHERE incident_status='OPEN'
  AND acknowledged_at IS NULL
ORDER BY severity,detected_at;
~~~

Trong sample trả PAY-001 và PAY-003. Nếu cần alert “chưa ACK quá 15 phút”, dùng `ack_due_at` hoặc SLO riêng chứ không chỉ kiểm tra `acknowledged_at IS NULL`.

## 14. PostgreSQL: xu hướng theo dataset và owner

### 14.1. So trạng thái hai ngày

~~~sql
SELECT
    dataset_id,
    snapshot_date,
    owner_team,
    quality_status,
    LAG(quality_status) OVER (
      PARTITION BY dataset_id
      ORDER BY snapshot_date
    ) AS previous_status,
    ROUND(100*completeness_ratio,2)
      AS completeness_pct,
    ROUND(100*timeliness_ratio,2)
      AS timeliness_pct,
    ROUND(100*reference_coverage_ratio,2)
      AS evidence_coverage_pct
FROM dq_monitor_decisions
ORDER BY dataset_id,snapshot_date;
~~~

- **orders_core:** AT_RISK → HEALTHY.
- **payments_settlement:** HEALTHY → BLOCKED, do hard gates và nhiều SLO.
- **customer_profiles:** BLOCKED → AT_RISK; **owner cũng đổi** vào ngày 09.

Người xem cần phân biệt **health transition** và **ownership handover**. Không suy một người mới nhận ownership là nguyên nhân dữ liệu cải thiện.

### 14.2. Bảng trách nhiệm theo owner hiện tại của snapshot mới nhất

~~~sql
SELECT
    owner_team,
    COUNT(*) AS owned_datasets,
    COUNT(*) FILTER (
      WHERE quality_status='HEALTHY'
    ) AS healthy,
    COUNT(*) FILTER (
      WHERE quality_status='AT_RISK'
    ) AS at_risk,
    COUNT(*) FILTER (
      WHERE quality_status='BLOCKED'
    ) AS blocked
FROM dq_latest_dashboard
GROUP BY owner_team
ORDER BY blocked DESC,at_risk DESC,owner_team;
~~~

Đây là **phân bố số dataset**, không phải số bản ghi sai và không có trọng số criticality. Owner của mười dataset nhỏ chưa chắc có rủi ro lớn hơn owner của một settlement dataset.

### 14.3. Drill-down số chiều bị vi phạm

~~~sql
SELECT
    d.dataset_id,
    d.quality_status,
    u.dimension
FROM dq_latest_dashboard AS d
CROSS JOIN LATERAL UNNEST(
    d.violated_slos
) AS u(dimension)
ORDER BY d.dataset_id,u.dimension;
~~~

Ngày 09:
- Orders không có SLO breach.
- Payments vi phạm cả **sáu** SLO trong ví dụ.
- Customer chỉ vi phạm **TIMELINESS**.

Một dataset có thể có nhiều chiều bị vi phạm, nhưng `6 SLO breaches` của payments **không** phải sáu incidents độc lập hay sáu records lỗi. Nếu muốn đếm số dataset, dùng `COUNT(DISTINCT dataset_id)`.

### 14.4. So thay đổi evidence coverage theo điểm phần trăm

~~~sql
WITH evidence AS (
    SELECT
        dataset_id,
        snapshot_date,
        reference_coverage_ratio,
        LAG(reference_coverage_ratio) OVER (
            PARTITION BY dataset_id
            ORDER BY snapshot_date
        ) AS previous_coverage
    FROM dq_monitor_decisions
)
SELECT
    dataset_id,
    snapshot_date,
    ROUND(100*reference_coverage_ratio,2)
        AS coverage_pct,
    ROUND(100*previous_coverage,2)
        AS previous_coverage_pct,
    ROUND(
      100*(reference_coverage_ratio-previous_coverage),2
    ) AS change_percentage_points
FROM evidence
ORDER BY dataset_id,snapshot_date;
~~~

Từ ngày 08 đến 09:
- Orders: 95%→100%, **+5 điểm phần trăm**.
- Payments: 100%→80%, **−20 điểm phần trăm**.
- Customers: 20%→85%, **+65 điểm phần trăm**.

Không gọi `+65 điểm phần trăm` là “tăng 65% tương đối”. Có hai đơn vị đo khác nhau: thay đổi **percentage points** và thay đổi tương đối so với baseline.

### 14.5. Chỉ số gộp dễ che rủi ro cục bộ

~~~sql
SELECT
    SUM(reference_pass_keys)::NUMERIC
      / NULLIF(SUM(reference_assessed_keys),0)
      AS pooled_accuracy_on_assessed_keys
FROM dq_latest_dashboard;
~~~

Phép này có ý nghĩa **chỉ khi định nghĩa accuracy và các population tương thích**. Nó không được thay hard gate của payments; một mismatch tài chính có thể bị nhiều dòng của dataset khác làm “loãng”.

Một cách gộp khác `AVG(accuracy_ratio)` lại gán trọng số bằng nhau cho dataset dù volume khác nhau. Cần giải thích đơn vị, trọng số, mục tiêu sử dụng và rủi ro false confidence, không coi có một điểm “chất lượng toàn công ty” luôn đúng.

## 15. Nguồn chứng cứ, freshness và giới hạn dashboard

### 15.1. Completeness cần expected universe độc lập

Nếu job nhìn thấy 49 keys của payments, nó **không thể biết thiếu 1 key** nếu không có manifest độc lập xác nhận expected=50. Quy trình:

1. Nhận manifest có owner, version, cutoff, partition coverage và finality.
2. So expected keys với observed distinct keys đúng grain, ghi missing, unexpected và duplicate riêng.
3. Đánh giá validity/consistency/timeliness trên raw/eligible population đã khai báo, không tự lọc lỗi khỏi mẫu số.
4. Khi manifest unavailable, trả `UNKNOWN_EVIDENCE` hoặc `ERROR_EVALUATING`; không tự báo observed/observed=100%.

### 15.2. Accuracy luôn cần coverage

Payments ngày 09 có **50 expected**, **40 reference-assessed**, **39 matched**, một mismatch. Accuracy assessed=**97,50%**, evidence coverage=**80%**, 10 expected keys chưa có chứng cứ accuracy. Không khẳng định 10 keys ấy đúng hoặc sai; cần phân biệt reference missing, pending cutoff và service timeout.

Một accuracy 100% trên coverage 1% không đủ để tự phê duyệt báo cáo tài chính. **Reference rate và coverage phải xuất hiện cạnh nhau** trong giao diện.

### 15.3. Snapshot stale: không biến “xanh hôm qua” thành hiện tại

Mỗi widget nên biết:

~~~text
last_successful_evaluation_cutoff
last_evaluation_attempt
monitoring_job_state
source_manifest_ready
reference_snapshot_ready
owner_registry_ready
snapshot_revision
freshness_slo
~~~

Khi không có phép đo đúng hạn:

- Hiển thị **AS OF 2026-12-09 23:59 UTC** hoặc cutoff thực.
- Phân biệt `last_known_quality_state` và `current_monitoring_state`.
- Hiển thị `MONITORING_STALE`/`ERROR_EVALUATING` và route tới technical custodian/on-call.
- Quyền công bố theo CDE policy phải fail closed nếu thiếu evidence critical.
- Không tự kết luận nguồn sai chỉ vì hệ thống giám sát gặp lỗi.

Ngày 09/12 ở đây là **timestamp ví dụ**, không đại diện trạng thái hệ thống thật vào ngày người học mở bài.

### 15.4. Version hóa policy, ownership và quyền công bố

Nếu ngưỡng timeliness customer đổi từ95 lên99%, cùng tỷ lệ190/201 sẽ có phân loại khác mà **không có bằng chứng nguồn thay đổi**. Nếu owner đổi đội từ ngày 09, các incident trước đó vẫn giữ original owner và yêu cầu handover.

Metadata khuyến nghị:

~~~yaml
dataset_id: customer_profiles
rule_version: dq-customer-v1
policy_version: monitor-customer-v1
ownership_effective_from: "2026-12-09"
snapshot_date_utc: "2026-12-09"
evaluation_cutoff_utc: "2026-12-09T23:59:00Z"
source_manifest_version: manifest-customer-09
reference_version: ref-customer-09
data_grain: unique expected customer key / physical row
display_precision: 2_decimal_places
hard_gate_priority:
  - evaluator_and_owner
  - financial_zero_defect
  - reference_coverage
  - completeness
~~~

Trong production cần `change_actor, approval, effective_date, policy_diff, rollback_plan`. Bài dùng chính sách cố định qua hai ngày để minh họa.

### 15.5. Quyền truy cập khi drill down

- Dashboard mặc định hiển thị aggregate, không lộ PII/định danh cá nhân.
- Raw exception/evidence pointer phải áp RBAC/ABAC, audit truy cập, masking và retention.
- Một nhóm owner chịu trách nhiệm vận hành **không tự có quyền đọc toàn bộ raw customer profiles**.
- Không dùng `order_id` hoặc `customer_id` làm metric label có cardinality cao.
- Nếu tổ nhỏ, hạn chế khả năng suy đoán cá nhân từ drill-down aggregate.
- Owner có thể khác data access administrator; cần ghi rõ quyền hành động và phê duyệt.

## 16. Java 17: tính dashboard theo dataset và owner hiệu lực

### 16.1. Vì sao làm thêm ví dụ Java?

SQL phù hợp với aggregation và drill-down; Java thường nằm trong pipeline service nhận evaluation results, phân loại incident và xuất API/dashboard. Hai phía phải thống nhất:

- Cùng **snapshot grain** và số đếm đã được chốt.
- Cùng ngưỡng SLO, hard gates và thứ tự ưu tiên.
- Cùng owner history với khoảng hiệu lực nửa mở.
- Cùng number semantics **chính xác**, không dùng `double` để so thresholds.
- Cùng golden outcome và sự tách biệt giữa quality state và publication approval.

Lớp Java 17 dưới đây dùng **đúng sáu bộ đếm được trích từ INSERT SQL ở mục 10**, không lấy dữ liệu từ hệ thống bên ngoài. Nó dùng thư viện chuẩn Java, không cần thêm dependency.

### 16.2. Lớp Java 17 hoàn chỉnh

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class DatasetOwnerQualityDashboard {
    private static final MathContext MC =
        MathContext.DECIMAL128;
    private static final BigDecimal HUNDRED =
        new BigDecimal("100");

    record Policy(
        String datasetId,
        BigDecimal minCompleteness,
        BigDecimal minValidity,
        BigDecimal minAccuracy,
        BigDecimal minConsistency,
        BigDecimal minUniqueness,
        BigDecimal minTimeliness,
        BigDecimal minReferenceCoverage,
        BigDecimal hardMinCompleteness,
        boolean financialZeroDefect
    ) {}

    record OwnerRange(
        String datasetId,
        LocalDate from,
        LocalDate toExclusive,
        String primaryOwner,
        String deputyOwner,
        String stewardTeam
    ) {
        boolean active(String dataset, LocalDate day) {
            return datasetId.equals(dataset)
                && !day.isBefore(from)
                && (toExclusive == null
                    || day.isBefore(toExclusive));
        }
    }

    record Snapshot(
        String snapshotId,
        String datasetId,
        LocalDate day,
        int expected,
        int matched,
        int physical,
        int distinct,
        int valid,
        int consistent,
        int timely,
        int assessed,
        int referencePass,
        String evaluatorState
    ) {}

    record Decision(
        Snapshot snapshot,
        String owner,
        int ownerMatches,
        Map<String,BigDecimal> ratios,
        List<String> sloBreaches,
        List<String> hardGateFailures,
        String status,
        String primaryReason
    ) {}

    static BigDecimal dec(String input) {
        return new BigDecimal(input);
    }

    static Policy policy(
        String id,
        String c, String v, String a,
        String k, String u, String t,
        String coverage, String hardC, boolean financial
    ) {
        return new Policy(
            id,dec(c),dec(v),dec(a),
            dec(k),dec(u),dec(t),
            dec(coverage),dec(hardC),financial
        );
    }

    static Map<String,Policy> policies() {
        Policy orders = policy(
            "orders_core",
            "0.99","0.99","0.99",
            "0.99","0.99","0.98",
            "0.95","0.95",false);
        Policy payments = policy(
            "payments_settlement",
            "0.99","0.99","0.995",
            "0.99","1.00","0.95",
            "0.95","0.99",true);
        Policy customers = policy(
            "customer_profiles",
            "0.99","0.98","0.99",
            "0.98","0.99","0.95",
            "0.80","0.95",false);
        return Map.of(
            orders.datasetId(),orders,
            payments.datasetId(),payments,
            customers.datasetId(),customers
        );
    }

    static LocalDate day(String input) {
        return LocalDate.parse(input);
    }

    static OwnerRange owner(
        String id, String from, String until,
        String primary, String deputy, String steward
    ) {
        return new OwnerRange(
            id, day(from),
            until==null?null:day(until),
            primary,deputy,steward
        );
    }

    static List<OwnerRange> ownershipHistory() {
        return List.of(
            owner("orders_core","2026-01-01",null,
                  "team_orders","team_data_ops",
                  "team_dq_stewards"),
            owner("payments_settlement","2026-01-01",null,
                  "team_finance_ops","team_payments_sre",
                  "team_finance_stewards"),
            owner("customer_profiles",
                  "2026-01-01","2026-12-09",
                  "team_customer_data","team_data_ops",
                  "team_privacy_stewards"),
            owner("customer_profiles","2026-12-09",null,
                  "team_crm_platform","team_data_ops",
                  "team_privacy_stewards")
        );
    }

    static Snapshot s(
        String id, String dataset, String date,
        int expected, int matched, int physical,
        int distinct, int valid, int consistent,
        int timely, int assessed, int referencePass,
        String evaluator
    ) {
        return new Snapshot(
            id,dataset,day(date),
            expected,matched,physical,distinct,
            valid,consistent,timely,
            assessed,referencePass,evaluator
        );
    }

    static List<Snapshot> snapshots() {
        return List.of(
            s("orders_20261208","orders_core","2026-12-08",
              100,99,100,99,98,98,95,95,94,"OK"),
            s("payments_20261208","payments_settlement","2026-12-08",
              50,50,50,50,50,50,49,50,50,"OK"),
            s("customers_20261208","customer_profiles","2026-12-08",
              200,198,198,198,195,194,190,40,39,"OK"),
            s("orders_20261209","orders_core","2026-12-09",
              100,100,101,100,100,100,99,100,99,"OK"),
            s("payments_20261209","payments_settlement","2026-12-09",
              50,49,50,49,49,48,45,40,39,"OK"),
            s("customers_20261209","customer_profiles","2026-12-09",
              200,200,201,200,198,199,190,170,169,"OK")
        );
    }

    static BigDecimal ratio(int numerator,int denominator) {
        if (denominator==0) return null;
        return BigDecimal.valueOf(numerator)
            .divide(BigDecimal.valueOf(denominator),MC);
    }

    static String pct(BigDecimal ratio) {
        if (ratio==null) return "UNKNOWN";
        return ratio.multiply(HUNDRED)
            .setScale(2,RoundingMode.HALF_UP)
            .toPlainString()+"%";
    }

    static boolean below(
        BigDecimal ratio, BigDecimal threshold
    ) {
        return ratio != null
            && ratio.compareTo(threshold)<0;
    }

    static void verifyCounters(Snapshot s) {
        if (s.expected()<=0
            || s.physical()<0
            || s.matched()<0
            || s.matched()>s.expected()
            || s.distinct()<0
            || s.distinct()>s.physical()
            || s.valid()<0
            || s.valid()>s.physical()
            || s.consistent()<0
            || s.consistent()>s.physical()
            || s.timely()<0
            || s.timely()>s.physical()
            || s.assessed()<0
            || s.assessed()>s.expected()
            || s.referencePass()<0
            || s.referencePass()>s.assessed()) {
            throw new IllegalStateException(
                "Invalid metric numerator/denominator: "
                +s.snapshotId());
        }
    }

    static Decision evaluate(
        Snapshot s, Policy p, List<OwnerRange> history
    ) {
        verifyCounters(s);

        List<OwnerRange> activeOwners=history.stream()
            .filter(o -> o.active(s.datasetId(),s.day()))
            .toList();
        int ownerMatches=activeOwners.size();
        String owner=ownerMatches==1
            ? activeOwners.get(0).primaryOwner():null;

        BigDecimal c=ratio(s.matched(),s.expected());
        BigDecimal v=ratio(s.valid(),s.physical());
        BigDecimal a=ratio(s.referencePass(),s.assessed());
        BigDecimal k=ratio(s.consistent(),s.physical());
        BigDecimal u=ratio(s.distinct(),s.physical());
        BigDecimal t=ratio(s.timely(),s.physical());
        BigDecimal coverage=ratio(
            s.assessed(),s.expected());

        Map<String,BigDecimal> rates=
            new LinkedHashMap<>();
        rates.put("COMPLETENESS",c);
        rates.put("VALIDITY",v);
        rates.put("ACCURACY",a);
        rates.put("CONSISTENCY",k);
        rates.put("UNIQUENESS",u);
        rates.put("TIMELINESS",t);
        rates.put("REFERENCE_COVERAGE",coverage);

        List<String> slo=new ArrayList<>();
        if (below(c,p.minCompleteness()))
            slo.add("COMPLETENESS");
        if (below(v,p.minValidity()))
            slo.add("VALIDITY");
        if (below(a,p.minAccuracy()))
            slo.add("ACCURACY");
        if (below(k,p.minConsistency()))
            slo.add("CONSISTENCY");
        if (below(u,p.minUniqueness()))
            slo.add("UNIQUENESS");
        if (below(t,p.minTimeliness()))
            slo.add("TIMELINESS");

        boolean noEvidence =
            s.expected()==0
            || s.physical()==0
            || s.assessed()==0;
        boolean financialFail =
            p.financialZeroDefect()
            && (s.physical()>s.distinct()
                || s.assessed()>s.referencePass());

        List<String> gates=new ArrayList<>();
        if (!"OK".equals(s.evaluatorState()))
            gates.add("EVALUATOR_NOT_OK");
        if (ownerMatches!=1)
            gates.add("OWNER_ASSIGNMENT_INVALID");
        if (noEvidence)
            gates.add("MISSING_DENOMINATOR_OR_EVIDENCE");
        if (below(coverage,p.minReferenceCoverage()))
            gates.add("REFERENCE_COVERAGE");
        if (below(c,p.hardMinCompleteness()))
            gates.add("HARD_COMPLETENESS");
        if (p.financialZeroDefect()
            && s.physical()>s.distinct()) {
            gates.add("FINANCIAL_DUPLICATE_KEY");
        }
        if (p.financialZeroDefect()
            && s.assessed()>s.referencePass()) {
            gates.add("FINANCIAL_REFERENCE_MISMATCH");
        }

        String status;
        String reason;
        if (!"OK".equals(s.evaluatorState())) {
            status="BLOCKED";
            reason="EVALUATOR_NOT_OK";
        } else if (ownerMatches!=1) {
            status="BLOCKED";
            reason="OWNER_ASSIGNMENT_INVALID";
        } else if (noEvidence) {
            status="BLOCKED";
            reason="MISSING_DENOMINATOR_OR_EVIDENCE";
        } else if (financialFail) {
            status="BLOCKED";
            reason="FINANCIAL_ZERO_DEFECT_GATE";
        } else if (below(
            coverage,p.minReferenceCoverage())) {
            status="BLOCKED";
            reason="REFERENCE_COVERAGE_BELOW_GATE";
        } else if (below(c,p.hardMinCompleteness())) {
            status="BLOCKED";
            reason="COMPLETENESS_BELOW_HARD_GATE";
        } else if (!slo.isEmpty()) {
            status="AT_RISK";
            reason="SLO_BREACH";
        } else {
            status="HEALTHY";
            reason="ALL_APPLICABLE_GATES_PASS";
        }

        return new Decision(
            s,owner,ownerMatches,
            Collections.unmodifiableMap(
                new LinkedHashMap<>(rates)),
            List.copyOf(slo),
            List.copyOf(gates),
            status,reason);
    }

    static void checkGolden(
        List<Decision> decisions,
        Map<String,Decision> latest
    ) {
        Map<String,String> expected=Map.of(
            "orders_20261208","AT_RISK",
            "payments_20261208","HEALTHY",
            "customers_20261208","BLOCKED",
            "orders_20261209","HEALTHY",
            "payments_20261209","BLOCKED",
            "customers_20261209","AT_RISK"
        );

        if (decisions.size()!=6 || latest.size()!=3) {
            throw new IllegalStateException(
                "Snapshot count mismatch");
        }
        for (Decision d : decisions) {
            String status=expected.get(
                d.snapshot().snapshotId());
            if (status==null || !status.equals(d.status())) {
                throw new IllegalStateException(
                    "Golden status mismatch: "
                    +d.snapshot().snapshotId()
                    +" => "+d.status());
            }
            if (d.ownerMatches()!=1) {
                throw new IllegalStateException(
                    "Owner assignment not unique");
            }
        }

        Decision orders=latest.get("orders_core");
        Decision payments=latest.get("payments_settlement");
        Decision customer=latest.get("customer_profiles");

        if (!"HEALTHY".equals(orders.status())
            || !"team_orders".equals(orders.owner())
            || !"BLOCKED".equals(payments.status())
            || !"team_finance_ops".equals(payments.owner())
            || !"AT_RISK".equals(customer.status())
            || !"team_crm_platform".equals(customer.owner())) {
            throw new IllegalStateException(
                "Latest dashboard gold mismatch");
        }

        if (payments.hardGateFailures().size()!=4
            || customer.sloBreaches().size()!=1
            || !customer.sloBreaches()
                .contains("TIMELINESS")
            || orders.sloBreaches().size()!=0) {
            throw new IllegalStateException(
                "Rule breach vector mismatch");
        }

        if (payments.ratios().get("ACCURACY")
                .compareTo(dec("0.975"))!=0
            || payments.ratios()
                .get("REFERENCE_COVERAGE")
                .compareTo(dec("0.8"))!=0
            || customer.ratios()
                .get("TIMELINESS")
                .compareTo(dec("0.95"))>=0) {
            throw new IllegalStateException(
                "Expected ratios/rounding mismatch");
        }
    }

    public static void main(String[] args) {
        Map<String,Policy> policies=policies();
        List<OwnerRange> owners=ownershipHistory();
        List<Decision> results=new ArrayList<>();
        Map<String,Decision> latest=new TreeMap<>();

        for (Snapshot s : snapshots()) {
            Policy p=policies.get(s.datasetId());
            if (p==null) {
                throw new IllegalStateException(
                    "Missing policy: "+s.datasetId());
            }
            Decision d=evaluate(s,p,owners);
            results.add(d);

            Decision previous=latest.get(s.datasetId());
            if (previous==null
                || s.day().isAfter(
                    previous.snapshot().day())) {
                latest.put(s.datasetId(),d);
            }

            System.out.printf(
                Locale.ROOT,
                "%s %s owner=%s status=%s reason=%s"
                +" coverage=%s timely=%s%n",
                s.day(),s.datasetId(),d.owner(),
                d.status(),d.primaryReason(),
                pct(d.ratios().get("REFERENCE_COVERAGE")),
                pct(d.ratios().get("TIMELINESS"))
            );
        }

        checkGolden(results,latest);

        int healthy=0;
        int risk=0;
        int blocked=0;
        for (Decision d : latest.values()) {
            switch (d.status()) {
                case "HEALTHY" -> healthy++;
                case "AT_RISK" -> risk++;
                case "BLOCKED" -> blocked++;
                default -> throw new IllegalStateException(
                    "Unknown quality status");
            }
        }
        if (healthy!=1 || risk!=1 || blocked!=1) {
            throw new IllegalStateException(
                "Summary counts changed");
        }

        // Negative governance test: overlapping owner interval.
        List<OwnerRange> invalidHistory=
            new ArrayList<>(owners);
        invalidHistory.add(
            owner("customer_profiles",
                  "2026-12-09",null,
                  "team_wrong","team_data_ops",
                  "team_privacy_stewards")
        );
        Snapshot currentCustomer=
            latest.get("customer_profiles").snapshot();
        Decision ownerCollision=evaluate(
            currentCustomer,
            policies.get("customer_profiles"),
            invalidHistory
        );
        if (!"BLOCKED".equals(ownerCollision.status())
            || !"OWNER_ASSIGNMENT_INVALID".equals(
                ownerCollision.primaryReason())) {
            throw new IllegalStateException(
                "Overlapping ownership not blocked");
        }

        System.out.printf(
            Locale.ROOT,
            "LATEST datasets=%d HEALTHY=%d AT_RISK=%d"
            +" BLOCKED=%d%n",
            latest.size(),healthy,risk,blocked
        );
        System.out.println("Golden tests PASS");
    }
}
~~~

### 16.3. Kết quả Java cần khớp SQL

~~~text
2026-12-08 orders_core owner=team_orders
  status=AT_RISK reason=SLO_BREACH
2026-12-08 payments_settlement owner=team_finance_ops
  status=HEALTHY reason=ALL_APPLICABLE_GATES_PASS
2026-12-08 customer_profiles owner=team_customer_data
  status=BLOCKED reason=REFERENCE_COVERAGE_BELOW_GATE

2026-12-09 orders_core owner=team_orders
  status=HEALTHY reason=ALL_APPLICABLE_GATES_PASS
2026-12-09 payments_settlement owner=team_finance_ops
  status=BLOCKED reason=FINANCIAL_ZERO_DEFECT_GATE
2026-12-09 customer_profiles owner=team_crm_platform
  status=AT_RISK reason=SLO_BREACH

LATEST datasets=3 HEALTHY=1 AT_RISK=1 BLOCKED=1
Golden tests PASS
~~~

Chương trình in thêm coverage và timeliness cho từng snapshot; các dòng ở trên chỉ nhấn mạnh **trạng thái và owner**.

### 16.4. Những điều chương trình không được phép ngầm khẳng định

- Chỉ minh họa classification từ **counters đã đánh giá**; nó không thực sự chạy data profiling hay so source manifest/reference.
- Không triển khai HTTP, Kafka, scheduler, checkpoint, durable incident ledger hoặc phân quyền người dùng.
- Dùng `BigDecimal / MathContext.DECIMAL128` để so ngưỡng, không so các tỷ lệ đã làm tròn trên màn hình.
- Không hỗ trợ snapshot revisions trong một ngày; production cần versioned event records và quy tắc lựa chọn canonical revision.
- Owner collision là hard gate: không lấy một owner bất kỳ rồi âm thầm phân tuyến.
- Accuracy NULL khi không có reference-assessed records; policy phải fail closed cho critical datasets.
- Golden assertions bảo vệ **status, hard-gate vector, owner hiệu lực, coverage và mức rounding**, nhưng không chứng minh mọi đường đi đã được kiểm thử.
- Quyền publication của financial/business data vẫn là một lớp phê duyệt ngoài việc xuất `HEALTHY`.

## 17. Kiểm thử sự đúng đắn của chính bảng theo dõi

### 17.1. Bảng monitoring cũng là data product cần DQ tests

Một dashboard báo sai owner hoặc “HEALTHY” dù evidence thiếu có thể gây hậu quả tương tự số liệu nguồn sai. Cần kiểm thử:

- **Identity integrity:** mọi dataset có catalog, policy và đúng owner theo hiệu lực.
- **Temporal integrity:** cutoff, quy tắc chọn snapshot latest, lịch sử owner không bị thay bằng current owner.
- **Metric arithmetic:** numerator/denominator đúng; không chia 0 hay nhân đôi do JOIN.
- **Gate semantics:** hard gate chặn trước SLO, không lấy điểm chung che lỗi CDE.
- **Incident routing:** assignee, ACK, escalation và handover rõ ràng.
- **Presentation:** làm tròn không đảo quyết định; UNKNOWN/stale hiển thị riêng.
- **Security/accessibility:** vai trò không có quyền không đọc raw; màu luôn có nhãn chữ.

### 17.2. Golden assertions trên cả sáu snapshot

~~~sql
WITH expected (
    snapshot_id,expected_status,expected_owner
) AS (
  VALUES
   ('orders_20261208','AT_RISK','team_orders'),
   ('payments_20261208','HEALTHY','team_finance_ops'),
   ('customers_20261208','BLOCKED','team_customer_data'),
   ('orders_20261209','HEALTHY','team_orders'),
   ('payments_20261209','BLOCKED','team_finance_ops'),
   ('customers_20261209','AT_RISK','team_crm_platform')
)
SELECT
    e.snapshot_id,
    e.expected_status,
    a.quality_status AS actual_status,
    e.expected_owner,
    a.owner_team AS actual_owner
FROM expected AS e
LEFT JOIN dq_monitor_decisions AS a
  ON a.snapshot_id=e.snapshot_id
WHERE a.snapshot_id IS NULL
   OR e.expected_status
      IS DISTINCT FROM a.quality_status
   OR e.expected_owner
      IS DISTINCT FROM a.owner_team
ORDER BY e.snapshot_id;
~~~

Kỳ vọng **0 hàng**. Nếu có lệch, điều tra số đếm, owner interval, policy version và code; không tự đổi expected theo output.

### 17.3. Phát hiện owner intervals chồng nhau

~~~sql
SELECT
    a.dataset_id,
    a.valid_from AS first_start,
    a.valid_to AS first_end,
    b.valid_from AS second_start,
    b.valid_to AS second_end
FROM dq_owner_history AS a
JOIN dq_owner_history AS b
  ON a.dataset_id=b.dataset_id
 AND a.valid_from<b.valid_from
 AND (
     a.valid_to IS NULL
     OR a.valid_to>b.valid_from
 )
ORDER BY a.dataset_id,a.valid_from,b.valid_from;
~~~

Kết quả demo: **0 hàng**. Điều kiện này chỉ phát hiện **overlap** theo thứ tự interval start; **không** phát hiện gap. Cần kiểm tra mỗi snapshot có `owner_matches=1`, và production còn cần constraint/registry coverage cho mọi kỳ có hiệu lực.

### 17.4. Negative test cho owner collision

Trong một database test transaction sẽ rollback hoặc bản sao fixture, thêm một owner mới có `valid_from=2026-12-09` cho customer_profiles, song song với owner hiện hành. Golden expected:

~~~text
Input: 2 active owner rows for customer_profiles on 2026-12-09
owner_matches=2
quality_status=BLOCKED
primary_reason=OWNER_ASSIGNMENT_INVALID
routing=METADATA_GOVERNANCE_TRIAGE
~~~

Không chọn `MIN(owner_team)` hoặc last-write-wins để dashboard vẫn có tên owner; đó là **governance hard-gate failure**.

### 17.5. Làm tròn không được đảo kết luận

~~~sql
SELECT
    dataset_id,
    timeliness_ratio,
    min_timeliness,
    ROUND(100*timeliness_ratio,0)
      AS rounded_for_bad_ui,
    timeliness_ratio<min_timeliness
      AS actually_below_slo
FROM dq_latest_dashboard
WHERE dataset_id='customer_profiles';
~~~

Kết quả customer ngày 09: `190/201≈94,53%`, làm tròn phần trăm nguyên thành **95**, nhưng `actually_below_slo=TRUE`. So ngưỡng bằng tỷ lệ chính xác, không so chuỗi/giá trị đã trình bày.

### 17.6. Negative tests cho evaluator và denominator

| Thử nghiệm | Expected |
|---|---|
| `expected_keys=0` | Reject input hoặc BLOCKED/UNKNOWN, không completeness100% |
| `physical_rows=0`, expected>0 | Các chiều raw-row không có denominator, hard gate |
| `reference_assessed_keys=0` | Accuracy UNKNOWN, coverage0, không HEALTHY |
| `reference_pass_keys>assessed_keys` | Reject invalid metric input |
| `matched_expected_keys>expected_keys` | Reject invalid metric input |
| `distinct_business_keys>physical_rows` | Reject invalid uniqueness input |
| `evaluation_state=ERROR_EVALUATING` | BLOCKED/ERROR, không dùng old accuracy để PASS |
| Owner 0 hoặc 2 nhóm active | BLOCKED, không chọn đại |
| Latest snapshot quá hạn | MONITORING_STALE, ghi age và last-known status |
| Financial có một duplicate | BLOCKED nếu gate zero-defect |
| Financial có một reference mismatch | BLOCKED dù accuracy trông cao |
| Policy v2 cùng snapshot | Tách version, không so trend như cùng định nghĩa |
| Rerun cùng source/rule/reference | Cùng metrics/decisions, idempotency |
| Correction được duyệt | Snapshot revision mới, không xóa as-was-known |

Đây là **test nghiệm thu thêm**, không cộng vào sáu snapshots vàng của ví dụ.

## 18. Bố cục giao diện, API và cơ chế báo động

### 18.1. Cấu trúc màn hình bốn vùng

1. **Header/context:** domain, ngày UTC, as-of cutoff, last successful run, manifest/reference/owner readiness, version.
2. **Summary:** dataset count theo trạng thái, CDE BLOCKED, incident chưa đóng/đã quá hạn.
3. **Dataset table:** owner, criticality, sáu chiều, coverage, hard-gate reason, trend, link drill-down.
4. **Owner worklist:** current assignee, P1/P2, ACK, due_at, affected records theo đúng grain, trạng thái sửa/chờ duyệt.

Filter owner phải ghi rõ `owner_at_snapshot`, `current_assignee` hay `data_steward`. Không dùng current owner sửa lại lịch sử trách nhiệm.

### 18.2. API response cho dataset card

~~~json
{
  "dataset_id": "payments_settlement",
  "snapshot_id": "payments_20261209",
  "snapshot_date_utc": "2026-12-09",
  "owner_as_of_snapshot": "team_finance_ops",
  "deputy_team": "team_payments_sre",
  "quality_status": "BLOCKED",
  "primary_reason": "FINANCIAL_ZERO_DEFECT_GATE",
  "completeness": {
    "numerator": 49, "denominator": 50
  },
  "accuracy": {
    "numerator": 39, "denominator": 40,
    "coverage_numerator": 40,
    "coverage_denominator": 50
  },
  "uniqueness": {
    "numerator": 49, "denominator": 50
  },
  "violated_hard_gates": [
    "REFERENCE_COVERAGE",
    "HARD_COMPLETENESS",
    "FINANCIAL_DUPLICATE_KEY",
    "FINANCIAL_REFERENCE_MISMATCH"
  ],
  "publication_state": "BLOCKED"
}
~~~

Schema có thể bổ sung bốn dimension còn lại, cutoff, rule/manifest/reference versions và incident links. Dù API cho rate đã tính sẵn, nên giữ **numerator/denominator** để người xem hiểu coverage và sample size. Không tự định nghĩa precision bằng formatting client khác với engine quyết định.

### 18.3. Ví dụ payload thông báo có phân tuyến

~~~text
severity=P1
dataset=payments_settlement
snapshot=payments_20261209
owner_at_snapshot=team_finance_ops
current_assignee=team_finance_ops
status=BLOCKED
top_reason=FINANCIAL_ZERO_DEFECT_GATE
hard_gate_types=4
reference_coverage=40/50
accuracy=39/40
duplicate_deliveries=1
incident_ids=PAY-001,PAY-002,PAY-003
due_at_utc=per incident
runbook_link=approved owned reference
~~~

Tạo alert fingerprint từ dataset, rule, scope, policy version và source incident signature. Quy tắc dedup/escalation phải version hóa; không suppress một financial mismatch mới chỉ vì cùng dataset đang có incident khác.

### 18.4. Biểu đồ nhiều kỳ có annotation

Nên có:
- Daily cutoff và ký hiệu khi thiếu snapshot.
- Changes of policy/rule version, tránh so sai definition.
- Owner handover markers.
- Evidence coverage series ngay cạnh accuracy.
- Source/partition coverage và sample count.
- UNKNOWN/ERROR là **khoảng không có dữ liệu đáng tin**, không nối line như khoảng có dữ liệu đủ.
- Chế độ xem **as-measured** và **restated** theo cùng policy nếu cần so sánh.

Không trình bày biểu đồ “điểm đã tăng” mà bỏ qua việc đội data steward vừa nới ngưỡng hoặc đổi cách chọn denominator.

## 19. Runbook: điều tra và khép sự cố theo owner

### 19.1. Trình tự triage tối thiểu

1. **Xác định thẻ bị ảnh hưởng:** dataset ID, snapshot ID, UTC date/cutoff, rule version, evaluation state và data criticality.
2. **Kiểm tra monitoring có đo được không:** pipeline evaluation hoàn thành, source manifest và reference có sẵn, metadata owner đúng một nhóm không?
3. **Xác nhận ownership:** primary owner as-of, deputy, current assignee, data steward và lịch sử handover.
4. **Đọc mọi hard-gate flags trước:** không bắt đầu bằng average score hay phần trăm đẹp.
5. **Kiểm tra từng dimension ratio kèm numerator/denominator:** số key, số physical rows, số reference assessed.
6. **Đối chiếu source evidence:** expected universe/manifest version, reference snapshot, source event IDs, parser/rule errors.
7. **Phân biệt root cause:** lỗi producer, độ trễ pipeline, duplicate, reference outage, metadata policy, bản thiếu hoặc rule regression.
8. **Kiểm tra ảnh hưởng:** CDE, settlement, downstream consumers, kỳ báo cáo đã/chuẩn bị công bố.
9. **Phân tuyến:** source owner sửa payload, SRE sửa pipeline, steward xác minh nghĩa và business owner quyết định publication.
10. **Tạo/ghép incident:** fingerprint và scope đúng, không phát pager trùng do nhiều rule cùng nguyên nhân.
11. **Ghi ACK và kế hoạch:** assignee, SLA/due, deputy/escalation và chứng cứ xử lý.
12. **Đưa bản lỗi vào durable quarantine khi cần:** không xóa raw, không mất source offset sau lỗi monitor.
13. **Nhận correction/version mới:** không tự sửa đè bản gốc để “làm xanh” dashboard.
14. **Chạy re-evaluation:** cùng hoặc version policy mới có phê duyệt; kiểm tra source/reference readiness.
15. **Đối soát trước/sau:** affected keys, dimension ratios, hard gates, publication delta và historical snapshots.
16. **Phê duyệt:** business/CDE approver quyết định publish, hold hoặc restatement, có actor/time/evidence.
17. **Đóng incident có kiểm chứng:** owner xác nhận, rule PASS/exception approved, downstream notified.
18. **Bổ sung golden test:** từ root cause, thêm case ngăn lỗi tái diễn; cập nhật runbook và monitor SLI.

### 19.2. Incident A — payments_settlement BLOCKED

Ngày 09:
- Expected keys **50**, matched **49** → completeness **98%** (< hard99%).
- Physical rows50, distinct keys49 → **một duplicate delivery**.
- Reference assessed40, pass39 → **một mismatch**, accuracy **97,5%**, coverage **80%** (< hard95%).
- Validity **98%**, consistency **96%**, timeliness **90%**, đều dưới SLO của payments.

**Người chịu trách nhiệm chính:** `team_finance_ops`; deputy `team_payments_sre`; steward `team_finance_stewards`.

Hành động đúng:

1. Giữ publication settlement ở **BLOCKED**, nêu affected period và consumers.
2. Lấy manifest xác nhận key thiếu và source offset/correction để xác định có data loss không.
3. So ledger/financial reference snapshot độc lập trên 40 assessed keys; xác định mismatch nào có bằng chứng sai thật.
4. Kiểm tra duplicate là identical retry hay hai lifecycle events hợp lệ; không xóa theo `DISTINCT` bừa bãi.
5. Xác minh vì sao 10 keys chưa có reference: missing/pending/service unavailable là ba loại khác.
6. Đối chiếu timeliness, source lag và pipeline; tránh đổi deadline chỉ để giảm fail rate.
7. Ghi 3 incidents ví dụ với ACK/due và người xử lý.
8. Re-evaluate sau source correction và manifest/reference verified; giữ version cũ.
9. Xin business approval nếu cần restatement; không tự chuyển P1 sang RESOLVED chỉ vì dashboard có một ngày mới màu xanh.

### 19.3. Incident B — customer_profiles AT_RISK sau đổi owner

Ngày 09: `timely=190/201≈94,53%`, dưới SLO95%; nhưng coverage=85% vượt hard80% và các chiều khác đủ ngưỡng.

**Owner có hiệu lực ngày 09:** `team_crm_platform`. Sự cố ngày 08 của `team_customer_data` đã RESOLVED nhưng lịch sử vẫn giữ nguyên.

Hành động:
- Xác nhận 11 physical rows late thật hay clock/timezone/pipeline lag tính sai.
- Phân tích theo source partition, loại event, batch run, dependency, out-of-order/late policy.
- Rà SLO và consumer deadline, không tăng ngưỡng kịp thời bằng cách đổi cutoff tự tiện.
- Giao CRM-001 cho team_crm_platform, giữ ACK và SLA, phân biệt P2 với financial P1.
- Theo dõi trend ở ngày sau bằng **cùng rule/policy version**.
- Nếu incident từ ngày 08 còn mở, thực hiện handover có ACK sang đội mới mà vẫn giữ original owner.

### 19.4. Incident C — monitoring ERROR, dữ liệu nguồn chưa chắc sai

Reference lookup timeout hoặc owner registry không truy cập được.

- Nếu không có reference, accuracy cần `UNKNOWN/ERROR_EVALUATING`, không tự 0% hoặc 100%.
- Bảng hiển thị **MONITORING_ERROR**, last successful cutoff và affected datasets.
- Technical custodian/on-call xử lý hạ tầng; owner được thông báo risk sử dụng dữ liệu.
- Nếu CDE cần evidence, publication **fail closed**.
- Sau recovery, chạy backfill evaluation với source/reference/version đúng.
- Không đổ lỗi producer bằng `REFERENCE_NOT_FOUND` khi truy vấn **chưa thành công**.

### 19.5. Incident D — owner history có gap hoặc overlap

Một lần chuyển đội sai khiến snapshot không tìm được owner hoặc có hai owner active.

- Đọc `dq_owner_history` và kiểm tra khoảng [valid_from,valid_to).
- Không chọn MIN/last-owner để che lỗi metadata.
- Tạo `OWNER_ASSIGNMENT_INVALID` và route metadata governance.
- Xác nhận owner nguyên gốc, effective date, deputy và handover/ticket assignee.
- Phê duyệt metadata correction với audit, re-evaluate owner association.
- Không ghi đè owner as-of của mọi snapshot cũ bằng tên đội mới.

### 19.6. Incident E — snapshot mới nhất bị stale

Giả sử dashboard được mở sau deadline đo ngày 10 nhưng latest vẫn là ngày 09. Một status HEALTHY của orders ngày 09 **không cho phép kết luận ngày 10 HEALTHY**.

- Hiển thị last known state riêng với monitoring freshness state.
- Kiểm job run/offset/manifest/reference readiness.
- Có cảnh báo riêng nếu source unavailable và nếu evaluator không chạy.
- Không tái sử dụng số đếm ngày 09 làm ngày 10.
- Khôi phục và lưu version snapshot mới với audit cutoff; cảnh báo consumer nếu dùng số stale.

## 20. SLI/SLO của quy trình giám sát và công việc chịu trách nhiệm

### 20.1. Chỉ số đo chất lượng và chỉ số đo monitoring không phải một

| Chỉ số | Grain/định nghĩa | Mục đích |
|---|---|---|
| `measured_dataset_coverage` | Dataset có snapshot hợp lệ / dataset expected cần giám sát | Dashboard completeness |
| `owner_assignment_coverage` | Snapshots có đúng một owner / eligible snapshots | Tránh incident mồ côi |
| `owner_handover_sla_rate` | Handover có ACK đúng hạn / required handovers | Trách nhiệm xuyên tổ chức |
| `monitoring_success_rate` | Evaluations OK / attempts trong cửa sổ | Độ ổn định evaluator |
| `monitoring_freshness_p95` | P95 (evaluation completed−data cutoff) | Chậm đo |
| `manifest_readiness_rate` | Final manifests available / expected manifests | Evidence completeness |
| `reference_readiness_rate` | Reference snapshots accessible+final / expected | Accuracy evidence |
| `hard_gate_detection_delay` | Alert created−first measurable violation | Tốc độ phát hiện |
| `incident_ack_p95` | ACK time−detected time | Phản hồi |
| `incident_resolution_p95` | Resolved time−detected time | Khắc phục |
| `overdue_open_incident_count` | Incident chưa đóng có due_at<as_of | Backlog quá SLA |
| `critical_unowned_incidents` | P1 chưa có valid assignee | Ownership failure |
| `duplicate_page_rate` | Alert pages bị dedup/total alert pages theo policy | Alert noise |
| `false_positive_alert_rate` | Alerts bị xác minh không có lỗi / reviewed alerts | Chất lượng rule |
| `false_negative_findings` | Lỗi critical qua publication mà monitor không bắt | Kiểm soát coverage |
| `data_correction_restated_rate` | Period có restatement / published periods | Ổn định report |
| `DQ_rule_validity_rate` | PASS eligible rule checks / evaluated eligible checks | Rule-level DQ |
| `source_expected_coverage` | Expected source keys có disposition / manifest expected | Source completeness |

Khi không có sample hoặc evaluator ERROR, không tự báo 0% hay 100%; hiển thị N/A/UNKNOWN/ERROR và sample count. Các metrics còn phải có rule/policy version, source, cutoff, severity và owner.

### 20.2. Ví dụ mục tiêu vận hành

Tùy mức rủi ro, một organization có thể đặt:

- **100% CDE datasets** có owner/deputy/steward và business approver được xác minh.
- **0 P1 incident không có assignee hợp lệ** quá thời hạn ACK.
- **100% financial hard-gate violations** chặn publication trước settlement/consumer use.
- **100% snapshot failures** có monitor run ID và nơi lưu evidence.
- **100% critical UNKNOWN/ERROR** giữ trạng thái thiếu bằng chứng, không fail-open.
- **P95 ACK P1 dưới 15 phút** và **P95 recovery** theo SLA do owner phê duyệt.
- **99% monitoring jobs** hoàn thành đúng thời hạn đo.
- **100% các lần đổi owner** có effective interval, handover và lịch sử.
- **100% critical corrections** có source ID, rule/reference versions và as-was-known/restatement audit.

Các số chỉ là **SLO minh họa**; cần hiệu chỉnh theo thỏa thuận và không khuyến khích “đạt KPI” bằng cách giảm mức kiểm soát hoặc không tạo ticket.

### 20.3. Đừng gộp severity với volume

Một incident đối soát tiền của 1 payment có thể nặng hơn 11 customer rows đến trễ trong dashboard nội bộ. Vì thế worklist nên ưu tiên:
1. Criticality/CDE và hard-gate impact.
2. Publication blocked và affected consumer.
3. Severity P1/P2/P3.
4. Overdue/ACK age và SLA.
5. Volume/amount ảnh hưởng khi có chứng cứ.
6. Thời gian phát hiện, owner/deputy.

Trọng số hoặc thứ tự ưu tiên phải **thống nhất governance**, không hardcode theo sở thích của người làm dashboard.

## 21. Sai lầm thường gặp khi làm dashboard theo dataset và owner

| Anti-pattern | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ vẽ một `overall quality score` | Che mất dataset CDE BLOCKED | Sáu chiều + coverage + hard gates theo dataset |
| Coi “không có lỗi ghi nhận” là HEALTHY | Evaluator không chạy vẫn xanh | Tách monitoring health và data health |
| Gán UNKNOWN accuracy bằng 100% | Thiếu evidence thành PASS | NULL/UNKNOWN, evidence coverage, hard gate |
| Coi 0 physical rows là validity100% | Mẫu số bằng0 bị che | N/A/UNKNOWN/blocked theo policy |
| Tính completeness=physical/expected | Duplicate tạo completeness>100% | Matched distinct expected keys / expected |
| AVG sáu chiều và bỏ qua NULL | False confidence với chiều chưa đo | Hiển thị từng chiều và gate |
| AVG tỷ lệ dataset không nêu trọng số | Trộn populations | Xác định weights/grain/business purpose |
| Tính reference match mà bỏ coverage | 39/40 che 10 keys chưa kiểm | Show 39/40 **và** 40/50 |
| Dùng ratio đã ROUND để so SLO | 94,53% thành95% và sai decision | So NUMERIC gốc |
| Dùng count issue rows làm count bad records | Một record nhiều rule bị đếm lặp | COUNT DISTINCT đúng grain |
| Coi số incident = affected records | Một incident có nhiều keys | Scope và affected counts riêng |
| Cộng affected counts của incidents | Chồng tập keys bị đếm hai lần | Set-based reconciliation |
| Lấy owner hiện tại cho toàn bộ history | Trách nhiệm lịch sử bị viết lại | Effective-dated owner join |
| Chọn MIN owner khi hai owner active | Metadata conflict bị che | OWNER_ASSIGNMENT_INVALID hard gate |
| Không có deputy khi owner vắng | Incident mắc kẹt | Primary + deputy + escalation |
| Đổi owner mà không handover incident | Ticket còn với đội cũ, không người nhận | Handover event + current assignee |
| Gán owner theo tên hiển thị dataset | Rename làm mất JOIN | Stable dataset_id |
| Chỉ phân tuyến tới dashboard developer | Không ai sửa nguồn/ledger | RACI theo source, steward, SRE, business |
| Coi SLO miss và hard gate như nhau | Critical financial mismatch chỉ AT_RISK | BLOCKED precedence |
| Dùng status incident quyết định quality status | RESOLVED ticket làm nguồn thành HEALTHY giả | Re-evaluate rule/evidence độc lập |
| Tự chuyển CLOSED khi ACK | Không có correction/approval | Distinct incident lifecycle states |
| Phát mỗi snapshot một pager P1 mới | Alert storm do lặp nguyên nhân | Fingerprint và dedup có scope |
| Suppress toàn dataset sau P1 cũ | Bỏ lỡ vi phạm mới nghiêm trọng | Rule/partition/source-aware policy |
| Không ghi cutoff/timezone | So dữ liệu khác kỳ | UTC cutoff và window contract |
| Không ghi manifest/reference version | Không thể tái lập số | Immutable evidence IDs |
| Bảng xanh cũ không có stale state | Consumer tin dữ liệu cũ là mới | Last-known vs monitoring health |
| Coi reference 503 là key không tồn tại | Lỗi kỹ thuật thành lỗi nguồn | ERROR_EVALUATING riêng |
| Lấy source-of-truth từ chính raw | Accuracy vòng tròn | Evidence độc lập và nguồn chủ sở hữu |
| Tự lọc bad rows khỏi denominator | Chất lượng đẹp giả | Raw/eligible/accepted populations minh bạch |
| Đổi rule mà không version | Trend tưởng nguồn cải thiện | Policy effective time + diff |
| Đọc raw PII trên public dashboard | Lộ thông tin nhạy cảm | Aggregate/masking/RBAC/audit |
| Dùng IDs động làm time-series labels | Cardinality bùng nổ | Group metric theo source/rule/owner |
| Thống kê theo ngày nhưng quên revision | Backfill thay lịch sử thầm lặng | As-was-known và restated versions |
| KPI ưu tiên theo incident COUNT | Xem nhẹ một lỗi CDE lớn | Criticality, due, amount, consumer impact |
| Chỉ ghi CDE status, không có action | Cảnh báo không có chủ xử lý | Owner worklist, ACK, due, runbook |
| Không test ownership interval overlap | Dashboard gắn nhầm owner | Interval tests + owner_matches=1 |
| SQL JOIN nhân bản dataset row | Counts bị lặp | Key/grouping/cardinality assertions |
| Không kiểm tra data quality của monitor | Dashboard sai mà không có alert | Golden tests và monitoring SLO |

## 22. Bài tập thực hành có lời giải

### Bài tập A — Chọn grain đúng

Một dataset có 100 records, mỗi record bị tối đa ba rule FAIL. Có thể dùng COUNT từ rule failures làm số record bị lỗi không?

**Lời giải:** **Không**; một record có thể phát nhiều rule-result rows. Cần `COUNT(DISTINCT source_record_id)` trong scope một snapshot, hoặc bảng record dispositions riêng. Grain rule_result khác grain record.

### Bài tập B — Completeness của orders ngày 09

Orders có expected100, matched100, physical101, distinct100. Completeness là gì?

**Lời giải:** **100/100=100%** vì đủ 100 expected keys. `101/100=101%` là phép đo sai do dùng physical deliveries thay matched expected keys.

### Bài tập C — Uniqueness của orders ngày 09

Physical101, distinct business keys100.

**Lời giải:** **100/101≈99,01%**, đạt SLO99%. Có một physical delivery dư theo identity contract; “đạt SLO” không đồng nghĩa hoàn toàn không có duplicate.

### Bài tập D — Timeliness của orders ngày 09

Timely99 trên physical101, SLO98%.

**Lời giải:** `99/101≈98,0198%`, **đạt** ngưỡng98% khi so số gốc. Làm tròn hai chữ số thành98,02% để hiển thị.

### Bài tập E — Accuracy và coverage của payments

Reference assessed40, passed39, expected50.

**Lời giải:** Accuracy assessed **39/40=97,5%**, coverage **40/50=80%**. Có một mismatch có evidence; 10 expected keys chưa đánh giá, không tự gọi chúng PASS.

### Bài tập F — Vì sao payments phải BLOCKED?

Ngày 09 payments có C98%, U98%, một ref mismatch, coverage80%; hard min C99%, coverage95%, zero financial duplicate/mismatch.

**Lời giải:** Vi phạm **bốn hard-gate types**: `HARD_COMPLETENESS`, `REFERENCE_COVERAGE`, `FINANCIAL_DUPLICATE_KEY`, `FINANCIAL_REFERENCE_MISMATCH`. Dù chỉ một loại bị vi phạm đã đủ BLOCKED, nên không lấy average để hạ xuống AT_RISK.

### Bài tập G — Accuracy cao có đủ không?

Một dataset khớp reference 1/1, nhưng expected100.

**Lời giải:** Accuracy assessed100%, **coverage1%**. Nếu hard coverage>=80/95%, phải BLOCKED hoặc HOLD_EVIDENCE; không đủ chứng cứ cho độ chính xác toàn nguồn.

### Bài tập H — Timeliness của customer ngày 09

Customer timely190, physical201 và SLO95%.

**Lời giải:** `190/201≈94,527%`, dưới SLO95% dù làm tròn phần trăm nguyên có thể hiển thị95. Đây là **AT_RISK** do các hard gates khác đạt.

### Bài tập I — Owner ngày 08 và ngày 09

Owner history customer: team_customer_data trước 09/12; team_crm_platform từ 09/12.

**Lời giải:** Snapshot 08 thuộc **team_customer_data**; snapshot09 thuộc **team_crm_platform**. Khoảng [valid_from,valid_to) bảo đảm mốc 09 chỉ thuộc owner mới.

### Bài tập J — Owner 0 hoặc 2

Một snapshot không có primary owner; bản khác khớp hai intervals.

**Lời giải:** Cả hai là **OWNER_ASSIGNMENT_INVALID** và không được đưa thành HEALTHY. Route metadata governance, khôi phục owner với audit; không tự chọn một trong hai.

### Bài tập K — Trạng thái ngày 08/12

Hãy phân loại ba dataset ngày 08 theo số liệu.

**Lời giải:** Orders **AT_RISK** (nhiều SLO dưới chuẩn), payments **HEALTHY**, customers **BLOCKED** vì coverage40/200=20% dưới hard80%.

### Bài tập L — Trạng thái ngày 09/12

Hãy phân loại ba dataset mới nhất.

**Lời giải:** Orders **HEALTHY**, payments **BLOCKED**, customers **AT_RISK**. Dashboard summary có **1 cho mỗi trạng thái**.

### Bài tập M — So hai kỳ với owner thay đổi

Customer chuyển từ BLOCKED lên AT_RISK vào cùng ngày thay owner. Có thể nói đội mới “đã sửa xong mọi vấn đề” không?

**Lời giải:** **Không.** Evidence coverage tăng nhưng timeliness vẫn dưới SLO; chỉ biết health state đổi theo các snapshots. Cần audit correction, source evidence và handover để quy trách nhiệm nguyên nhân.

### Bài tập N — Percentage points

Coverage orders từ95%→100%, payments từ100%→80%, customers từ20%→85%.

**Lời giải:** Đổi lần lượt **+5**, **−20**, **+65 điểm phần trăm**. Không gọi +65 điểm phần trăm là tăng65% tương đối.

### Bài tập O — Đếm incident đang mở

Có PAY-001/002/003, CRM-001 đang OPEN/ACK; CRM-000 RESOLVED.

**Lời giải:** **4 incident chưa đóng**, không phải5. Trong đó finance có3, CRM có1.

### Bài tập P — Nhóm finance có bao nhiêu việc?

Finance có PAY-001 OPEN, PAY-002 ACKNOWLEDGED, PAY-003 OPEN, tất cả P1; as_of04:00 UTC, PAY-001 due02:00.

**Lời giải:** **3 unresolved, 3 P1, 2 chưa ACK, 1 quá hạn**. Đây là workload, không phải số key sai.

### Bài tập Q — “1+10+1=12 keys sai” có đúng không?

PAY-001 mismatch1, PAY-002 thiếu evidence10, PAY-003 duplicate1.

**Lời giải:** **Không** nếu chưa chứng minh các affected key sets rời nhau; có thể giao nhau. Cần record-level sets/source identity để tính số distinct affected keys.

### Bài tập R — Incident cũ sau handover

CRM-000 incident ngày08 đã RESOLVED do team_customer_data, owner mới ngày09 là team_crm_platform. Gán lại original_owner không?

**Lời giải:** **Không.** Giữ original_owner lịch sử; current assignee chỉ đổi có handover/ACK khi incident vẫn cần làm. CRM-000 đã RESOLVED nên chỉ xuất hiện trong audit.

### Bài tập S — Rủi ro khi dùng AVG

Ngày09 pooled accuracy trên assessed keys có numerator 99+39+169, denominator100+40+170. Tính kết quả.

**Lời giải:** `307/310≈99,03%`. Con số cao **không** cho phép bỏ hard gates của payments có accuracy97,5% và mismatch tài chính. Gộp metrics chỉ hợp lệ khi population và mục tiêu rõ.

### Bài tập T — Dataset status và incident status

Một incident được chuyển sang RESOLVED nhưng re-evaluation vẫn phát FINANCIAL_REFERENCE_MISMATCH. Dashboard dataset thành HEALTHY không?

**Lời giải:** **Không**. Decision dựa vào rule/evidence trong snapshot, không dựa vào việc ticket đã đóng. Cần kiểm correction và reopen/escalate nếu cần.

### Bài tập U — Missing reference có phải error nguồn không?

Reference API timeout; một số rows không có evidence.

**Lời giải:** **ERROR_EVALUATING/REFERENCE_UNAVAILABLE**, không `REFERENCE_NOT_FOUND`. Chỉ gọi NOT_FOUND khi truy vấn thành công trên snapshot final mà key thật sự vắng.

### Bài tập V — Snapshot bị stale

Ngày10 không có snapshot đúng hạn; last known orders ngày09 HEALTHY.

**Lời giải:** Hiển thị **last known HEALTHY as-of 09/12** và **MONITORING_STALE** cho current availability, không tuyên bố ngày10 HEALTHY. Tùy CDE, tạm chặn publication nếu cần chứng cứ kỳ mới.

### Bài tập W — Denominator bằng 0

Expected50 nhưng physical0, reference assessed0.

**Lời giải:** Completeness có thể đo `matched/expected=0%` nếu manifest final và matched0, nhưng validity/consistency/uniqueness/timeliness không có denominator, accuracy UNKNOWN. Theo hard gate mẫu, **BLOCKED**; không báo sáu chiều=0 hay100 một cách mù quáng.

### Bài tập X — Owner worklist vs snapshot ownership

Một sự cố phát sinh trước đổi owner được chuyển cho đội mới xử lý. Bảng nào nên hiển thị nó?

**Lời giải:** Bảng accountability theo snapshot hiển thị **original owner**; bảng worklist hiển thị **current_assignee mới**. Cả hai cần liên kết cùng incident, lưu handover event.

### Bài tập Y — Financial duplicate được xem nhẹ vì chỉ một bản?

Payments có 49 distinct/50 physical, uniqueness98%; một team cho rằng “98% đủ tốt” dù policy yêu cầu100% và zero duplicate.

**Lời giải:** Phải **BLOCKED** theo critical zero-defect gate. Không giảm ngưỡng hoặc đổi mẫu số để làm xanh, trừ policy change đã được owner/business approver phê duyệt với impact analysis.

### Bài tập Z — Phân quyền dữ liệu khách hàng

Người xem dashboard thuộc team finance muốn xem raw customer IDs trong customer_profiles chỉ vì có quyền xem summary. Có cho phép mặc định không?

**Lời giải:** **Không.** Summary và raw có quyền khác nhau; cần RBAC/ABAC, masking, audit và mục đích xử lý hợp lệ. Việc là owner của một dataset không tự cấp quyền xem raw của dataset khác.

## 23. Golden test matrix và checklist nghiệm thu

### 23.1. Ma trận kiểm thử cho dataset dashboard

| Test | Điều kiện | Expected |
|---|---|---|
| G01 | Có ba dataset trong catalog | Không bỏ sót dataset |
| G02 | 08/12 và 09/12, một snapshot/dataset/ngày | **6 snapshots** |
| G03 | Orders ngày 08 | **AT_RISK**, owner team_orders |
| G04 | Payments ngày 08 | **HEALTHY**, owner team_finance_ops |
| G05 | Customer ngày 08 | **BLOCKED**, owner team_customer_data |
| G06 | Orders ngày 09 | **HEALTHY**, owner team_orders |
| G07 | Payments ngày 09 | **BLOCKED**, owner team_finance_ops |
| G08 | Customer ngày 09 | **AT_RISK**, owner team_crm_platform |
| G09 | Latest one row/dataset | 3 rows |
| G10 | Latest trạng thái tổng | 1 HEALTHY, 1 AT_RISK, 1 BLOCKED |
| G11 | Financial CDE blocked | 1 dataset |
| G12 | Owner change effective 09/12 | Old owner 08, new owner 09 |
| G13 | Owner matches tại mỗi snapshot | Chính xác 1 |
| G14 | Hai owner intervals overlap | Flag governance failure |
| G15 | Missing owner interval | Flag governance failure |
| G16 | SLO thresholds từ policy table | Không hardcode trong SQL/Java view |
| G17 | Orders 09 matched100/expected100 | Completeness **100%** |
| G18 | Orders 09 distinct100/physical101 | Uniqueness ≈ **99,01%** |
| G19 | Orders 09 timely99/physical101 | Timeliness ≈ **98,02%** |
| G20 | Payments 09 matched49/expected50 | Completeness **98%** |
| G21 | Payments 09 ref39/40 | Accuracy **97,50%** |
| G22 | Payments 09 assessed40/expected50 | Coverage **80%** |
| G23 | Payments 09 physical50/distinct49 | Một duplicate delivery |
| G24 | Payments 09 assessed40/pass39 | Một reference mismatch |
| G25 | Payments 09 hard gate vector | **4 flags** |
| G26 | Payments 09 SLO vector | **6 violated dimensions** |
| G27 | Customer 09 ref coverage170/200 | **85%**, đủ hard min80% |
| G28 | Customer 09 timely190/201 | ≈**94,53%**, dưới SLO95% |
| G29 | Customer 09 T làm tròn 0 decimal | Có thể hiện95%, **vẫn AT_RISK** |
| G30 | Accuracy denominator0 | UNKNOWN, không nhận100% |
| G31 | Physical denominator0 | Không tính validity/uniqueness như100% |
| G32 | matched_expected>expected | Reject invalid counters |
| G33 | reference_pass>reference_assessed | Reject invalid counters |
| G34 | No current measurement past SLO | Monitoring STALE riêng |
| G35 | Reference API timeout | ERROR_EVALUATING, không REF_NOT_FOUND |
| G36 | Policy version đổi | Không nối trend mà bỏ marker |
| G37 | Incident rows raw=5 | 4 unresolved, 1 RESOLVED |
| G38 | Unresolved finance incidents | 3 P1, 2 OPEN, 1 overdue tại cutoff |
| G39 | Unresolved CRM incidents | 1 ACKNOWLEDGED |
| G40 | Latest incident count by dataset | Orders0, payments3, customers1 |
| G41 | Incident affected count chồng tập | Không cộng thành distinct errors |
| G42 | Handover từ owner cũ | Original owner giữ, assignee có audit |
| G43 | Dedup alerts | Same fingerprint không bắn pager lặp vô hạn |
| G44 | Correction source đến muộn | Versioned re-evaluation/restatement |
| G45 | CDE với 1 mismatch | BLOCKED bất kể average score |
| G46 | Metadata owner conflict | BLOCKED trước cả số điểm SLO |
| G47 | Data steward thiếu reference | HOLD/UNKNOWN không fail-open |
| G48 | User summary-only yêu cầu raw PII | Deny/mask/audit |
| G49 | Duplicate rule result rows | Không nhân đôi số dataset trong dashboard |
| G50 | Rerun cùng snapshot/policy/owner | Quyết định tái lập được |

Đây là **bộ tiêu chí nghiệm thu/golden vector**, không phải tuyên bố rằng đã chạy PostgreSQL, Java, dashboard UI hay các lỗi giả lập trong hạ tầng thật. Khi người học triển khai, cần ghi actual vs expected và fail build nếu các test critical không đạt.

### 23.2. Câu SQL gọn cho kiểm tra summary một lần nữa

~~~sql
WITH actual AS (
    SELECT
        COUNT(*) AS total,
        COUNT(*) FILTER (
            WHERE quality_status='HEALTHY'
        ) AS healthy,
        COUNT(*) FILTER (
            WHERE quality_status='AT_RISK'
        ) AS at_risk,
        COUNT(*) FILTER (
            WHERE quality_status='BLOCKED'
        ) AS blocked
    FROM dq_latest_dashboard
)
SELECT *,
       (
         total=3 AND healthy=1
         AND at_risk=1 AND blocked=1
       ) AS golden_pass
FROM actual;
~~~

Kỳ vọng `golden_pass=TRUE`. Tuy vậy, summary PASS mà mỗi dataset mang sai owner vẫn không chấp nhận được; phải chạy **cả test G03–G08 về exact status/owner**.

### 23.3. Checklist trước khi cho người dùng sử dụng dashboard

- [ ] Dataset catalog có stable ID, domain, criticality và nguồn dữ liệu.
- [ ] Chỉ rõ grain snapshot, record, rule-result, incident và publication version.
- [ ] Evaluation cutoff/timezone, source manifest/ref IDs và rule version được lưu bền vững.
- [ ] Dữ liệu source/manifest/reference phù hợp cùng kỳ, không nhìn trước tương lai.
- [ ] Cả sáu chiều chất lượng có numerator/denominator đúng scope.
- [ ] Completeness đối chiếu expected keys độc lập, không physical/physical.
- [ ] Accuracy và reference coverage hiển thị cạnh nhau.
- [ ] Missing, null, UNKNOWN, ERROR và NOT_APPLICABLE có chính sách riêng.
- [ ] Không tự tính ratio100% khi denominator0 hoặc reference chưa có.
- [ ] Domain của mọi counter được ràng buộc và kiểm tra.
- [ ] SLO theo dataset có effective policy version, không đổi âm thầm.
- [ ] Critical hard gates chặn trước điểm/chỉ số tổng.
- [ ] Financial zero-defect rule tách khỏi các ngưỡng trung bình.
- [ ] Số hiển thị ROUND nhưng quyết định so NUMERIC chính xác.
- [ ] Mỗi snapshot có đúng một primary owner as-of và một deputy theo registry.
- [ ] Không có owner overlap/gap ở những kỳ cần đánh giá.
- [ ] Lịch sử đổi owner giữ original owner và handover event.
- [ ] Current assignee có thể khác owner as-of nhưng được diễn giải rõ.
- [ ] Data steward/source owner/SRE/business approver có RACI và quyền hạn.
- [ ] Status dashboard có primary reason và all hard/SLO violations.
- [ ] Có đối chiếu trạng thái giữa các kỳ cùng rule/policy version.
- [ ] Dashboard không kéo số hôm qua làm hôm nay nếu monitor stale.
- [ ] Có last-successful cutoff và monitoring-evaluator status.
- [ ] Incident ledger có severity, ACK, due, current assignee, evidence và closure.
- [ ] Có chính sách alert fingerprint/dedup, escalation và suppression có kiểm soát.
- [ ] Một issue có nhiều rules không tự đếm thành nhiều records/incident.
- [ ] Một incident có nhiều affected records không tự đếm thành nhiều incidents.
- [ ] Chỉ dữ liệu đã được business approve mới có publication state APPROVED.
- [ ] Corrections giữ raw immutable, rule/owner/evidence versions và restatement.
- [ ] API trả numerator/denominator, cutoff và explanation, không chỉ màu.
- [ ] Mọi trạng thái màu có nhãn chữ và hỗ trợ accessibility.
- [ ] Raw/PII drill-down áp RBAC/ABAC, masking, retention và audit.
- [ ] Test owner history, gate precedence, nullable ratio, rounding, stale và incident routing.
- [ ] Đã đối chiếu đúng **6 golden snapshots** và **1/1/1 latest status**.
- [ ] Có SLI/SLO cho bản thân hệ thống monitoring và chất lượng xử lý incident.
- [ ] Dữ liệu giám sát hỗ trợ đủ sáu chiều **completeness, validity, accuracy, consistency, uniqueness, timeliness**.

## 24. Tóm tắt và các nguyên tắc cần nhớ

1. **Thiết kế bảng theo dõi phải bắt đầu từ dataset grain, evaluation cutoff và owner có hiệu lực**, không phải từ việc chọn màu hoặc tạo một quality score.
2. **Một tỷ lệ luôn cần numerator, denominator, population và evidence version**. Completeness của keys không thể dùng physical row count; accuracy trên assessed phải đi kèm coverage trên expected.
3. **HEALTHY/AT_RISK/BLOCKED là quyết định theo policy**, không phải suy từ trung bình sáu chiều. Một critical financial mismatch, owner conflict hoặc evidence gate thất bại phải chặn công bố theo hợp đồng.
4. **Owner as-of snapshot và current incident assignee là hai khái niệm khác nhau**. Lưu owner effective intervals, deputy, RACI và handover, không viết lại lịch sử trách nhiệm.
5. **Giao diện cần dẫn từ status đến action**: dataset → rule → affected record/source evidence → incident → owner → correction → approval/restatement.
6. **Dashboard cũng cần giám sát**: evaluator health, snapshot freshness, reference/manifest readiness, golden tests và precision khi làm tròn.
7. Bộ ví dụ **3 dataset × 2 ngày** có kết quả mới nhất **orders_core HEALTHY**, **payments_settlement BLOCKED**, **customer_profiles AT_RISK**; **4 incident chưa đóng** trong ledger. Các số đều giả lập và có thể đối chiếu từ SQL/Java.
8. Hệ thống **DATA_QUALITY** đáng tin phải giữ khả năng giải thích, truy vết và chịu trách nhiệm trên đầy đủ sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, đồng thời kiểm soát việc sử dụng dữ liệu theo rủi ro và bằng chứng.

















