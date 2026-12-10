# Xây dựng báo cáo chất lượng kèm bằng chứng truy vết

## 1. Từ một bảng tỷ lệ chất lượng đến báo cáo có thể kiểm toán

Trong hệ thống **DATA_QUALITY**, việc ghi `quality_score=92%` hoặc `checks_failed=7` vào dashboard mới chỉ là bước đầu. Đội vận hành, data steward, chủ sở hữu dữ liệu, nhóm tài chính và người tiêu thụ dữ liệu cần biết **tại sao** một quy tắc đạt hay không đạt, **đã chấm trên dữ liệu nào**, **ai đã phê duyệt cách chấm**, **bản ghi nào liên quan**, và **có thể kiểm lại cùng kết quả hay không**.

Giả sử một báo cáo viết:

> “Độ đầy đủ 87,5%; dữ liệu không đủ điều kiện phát hành.”

Một người kiểm toán có quyền hỏi:

1. 87,5% là `14/16` **đơn hàng logic**, `14/17` **lượt nhận từ broker**, hay 14 trường hợp lệ trên 16 dữ liệu đầu vào?
2. Mười sáu đơn dự kiến được xác định bằng **producer manifest nào**, đã final vào lúc nào?
3. Hai đơn bị thiếu có **source order UID** nào, hay chỉ là chênh lệch số lượng không thể định vị?
4. Kết quả phản ánh **snapshot as-of** nào; một bản ghi đến muộn có thay đổi bản báo cáo cũ không?
5. SQL/Java nào, phiên bản rule/normalization nào, quyền đọc reference nào đã tạo kết quả?
6. Ai quyết định HOLD, exception có hạn hay cho phát hành sau sửa?

Nếu hệ thống không trả lời được, tỷ lệ có thể đúng về mặt số học nhưng **không thể được dùng làm bằng chứng quản trị hoặc cơ sở điều tra**.

### 1.1. Mục tiêu của bài thực hành

Bài thuộc chương **Thực hành tổng hợp** của **DATA_QUALITY**. Người học nối các kỹ năng **data profiling, rules và metrics, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline, SQL/Java** thành một **bộ báo cáo có khả năng truy vết đầy đủ**. Các chiều chất lượng gồm **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; trong từng chiều phải tách bằng chứng quan sát, nguồn có thẩm quyền và mức độ chắc chắn.

Sau bài, người học có thể:

1. Xác định **business grain, source identity, business key, revision và transport receipt** trước khi đo.
2. Dựng **independent expected manifest**, source snapshot, reference snapshot và payment snapshot đáng tin.
3. Xây **rule execution result**, **quality verdict**, **coverage** và **publication decision** thành các trường tách biệt.
4. Tính **numerator/denominator**, mức vi phạm và trạng thái **PASS/DATA_FAIL/PARTIAL_UNPROVEN/NOT_EVALUATED** đúng ngữ nghĩa.
5. Ghi **evidence ở cấp bản ghi và cấp nguồn** với path tới field, source UID, revision, raw receipt hoặc expected manifest entry.
6. Liên kết **derived metric → rule findings → canonical entities → raw event/reference/manifest → source commit** bằng evidence references và lineage graph.
7. Tạo **bảng tổng hợp, bộ chi tiết lỗi, snapshot/audit manifest, báo cáo người quản lý và machine-readable JSON** trên cùng một hợp đồng.
8. Dựng báo cáo mẫu bằng **PostgreSQL** và bằng **Java 17** với exact oracle độc lập.
9. Bảo vệ **tính toàn vẹn, phân quyền, idempotency, historical as-of và retention**, không phơi dữ liệu nhạy cảm.
10. Thực hành incident triage, correction/replay, so sánh hai lần báo cáo và giải thích thay đổi bằng chứng.

### 1.2. Báo cáo có bằng chứng không chỉ là danh sách lỗi

Một **bộ báo cáo chất lượng** cần tối thiểu bốn lớp:

| Lớp | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| **Scope và lineage** | Đang nói về population và snapshot nào? | `dataset=SYN_ORDERS,as_of=10:10,manifest=MAN-R1`. |
| **Rule và metric** | Predicate nào, đúng bao nhiêu trên bao nhiêu, ngưỡng nào? | `CUSTOMER_REQUIRED=13/14`, mục tiêu100%. |
| **Evidence và exceptions** | Cái gì chứng minh số này? | `X06.customer_id=NULL` ở source receipt `r07`. |
| **Quyết định và trách nhiệm** | Hậu quả, owner, trạng thái xử lý là gì? | `DATA_FAIL→HOLD`, owner order data steward. |

Một bằng chứng tốt vừa **có thể truy tới source**, vừa **có thể tái tạo phép tính**. Không có reason code, chỉ có `error=true`, không đủ. Ngược lại, log toàn raw payload mà không có phiên bản rule, denominator và snapshot cũng **không đủ**; hơn nữa có thể vi phạm yêu cầu bảo mật.

### 1.3. Luồng dữ liệu để tạo report

```mermaid
flowchart LR
    A["Source manifest<br/>expected identities"]
    B["Raw receipts<br/>transport attempts"]
    C["Canonical versions<br/>current logical orders"]
    D["Reference/customer<br/>payment snapshots"]
    E["DQ rules SQL/Java<br/>typed outcomes"]
    F["Witness/evidence records<br/>source & lineage refs"]
    G["Aggregated metrics<br/>numerator/denominator"]
    H["Versioned report artifact<br/>JSON + human summary"]
    I{"Publication gate"}
    J["HOLD + owner<br/>incident / correction"]
    K["RELEASE with<br/>decision & provenance"]
    A --> E
    B --> C --> E
    D --> E
    E --> F --> G --> H --> I
    I -->|"not verified"| J
    I -->|"verified"| K
```

**Một báo cáo chưa đủ nguồn không được biến thành PASS vì không tìm thấy lỗi trong phần đã quét.** Ngược lại, nếu đã tìm thấy một vi phạm có witness, nó là lỗi đã được chứng minh, dù còn source records chưa tới.

### 1.4. Cách đọc bài

Các phần 2–5 xây hợp đồng và **golden fixture** để người học tính tay. Các phần 6–8 thiết kế evidence và tạo report bằng SQL/Java. Các phần 9–12 trình bày phát hành, bảo mật, replay và runbook. Phần 13 nêu anti-patterns, phần 14 là bài tập, phần 15 có lời giải, phần 16 là checklist và bản report chốt.

**Mọi ví dụ và mã định danh ở đây đều là dữ liệu giả lập.** Các ngưỡng chỉ phục vụ luyện tập; khi áp vào doanh nghiệp thật phải được domain owner phê duyệt.

## 2. Thiết kế hợp đồng báo cáo trước khi viết SQL

### 2.1. Báo cáo có ba loại khóa khác nhau

| Loại identity | Mục đích | Ví dụ |
|---|---|---|
| **Physical receipt ID** | Một lần nhận message; dùng retry/idempotency/transport evidence. | `r16` gửi lại X02/v1. |
| **Logical source order ID** | Một source order hiện hành theo tenant, không phụ thuộc revision. | `(X,X02)`. |
| **Source event-version ID** | Một version của logical source order; dùng change history. | `(X,X05,v2)`. |
| **Business key** | Số đơn nghiệp vụ, unique theo hợp đồng scope. | `(X,ORD-003)`. |
| **Payment identity** | Một capture theo provider+merchant+payment ID. | `(GATE,M-Y,G-Y105)`. |
| **Evaluation identity** | Một lần chấm rule trên immutable input scope/version. | `RPT-R1/Y/AMT/ORD-S1/v1`. |
| **Evidence identity** | Một finding hoặc một quan sát được chứng minh. | `E-R1-AMT-Y03`. |
| **Report artifact identity** | Bản báo cáo đã commit, gắn bộ evidence và policy. | `RPT-R1`. |

Không dùng `receipt_id` làm key business order. Nếu X02 được gửi lại và có receipt mới, business order count không tăng. Ngược lại, nếu X03 và X04 có **hai source UIDs** nhưng một `BusinessKey`, đó là collision cần report **cả hai members**, không được tự xóa một.

### 2.2. Grain của các bảng liên quan

| Table/data product | Grain | Kết quả truy vết cần giữ |
|---|---|---|
| `expected_order_identity` | Một expected source UID theo tenant/window/manifest. | Manifest ID, expected key, status present/missing. |
| `order_raw_receipt` | Một physical source message. | Receipt ID, arrival/commit, payload digest, envelope. |
| `order_version` | Một tenant+UID+revision. | Authoritative source version, raw receipt refs, payload equivalence. |
| `order_current` | Một tenant+UID ở snapshot. | Current revision, canonical BusinessKey và source lineage. |
| `customer_reference` | Tenant+customer ID+reference effective time. | Reference snapshot/finality và lookup result. |
| `payment_capture` | Provider+merchant+payment ID. | Capture UID, amount, currency, linked source order. |
| `dq_rule_evaluation` | Một rule×scope×input snapshots×rule version. | Execution, quality, measures, outcomes. |
| `dq_evidence` | Một witness/missing expected identity/source-level finding. | Source path/member IDs, values, provenance. |
| `dq_report` | Một report run+scope+snapshot+rule catalog. | Quality summary, report manifest/digest, gate decision. |

**Một source-level freshness violation không được báo như “một record sai” nếu nó chỉ là một threshold breach.** Và một missing expected UID không có raw receipt để chỉ đường dẫn JSON tới trường lỗi; evidence của nó phải chỉ vào **manifest entry và sự vắng mặt có chứng minh**.

### 2.3. Các định danh giúp tái chạy không nhân kết quả

```text
evaluation_key:
  data_product | tenant/scope | rule_id | rule_version
  source_snapshot | reference_snapshot | payment_snapshot
  as_of | window

attempt_key:
  evaluation_key | retry_ordinal | worker_attempt_uuid

finding_key:
  evaluation_key | reason_code | source_identity_or_group
  | field_path_or_scope

report_key:
  data_product | window | as_of | snapshot_bundle
  | rule_catalog_version | report_format_version
```

Định danh nên được lưu **tường minh** bằng các trường typed và/hoặc hashed canonical serialization, không dựa vào chuỗi ghép không có độ dài/escape (vì `a|bc` và `ab|c` có thể va chạm khi encode kém). Nếu report bị chạy lại với **cùng** immutable input/rules, việc tạo artifact/result cần idempotent; nếu source snapshot đổi, phải sinh **report revision/new evaluation** thay vì ghi đè lịch sử.

### 2.4. Cần tách trạng thái thực thi khỏi chất lượng

```text
execution_state:
  SUCCEEDED | FAILED | NOT_STARTED | CANCELLED

quality_outcome:
  PASS | DATA_FAIL | PARTIAL_UNPROVEN |
  NOT_EVALUATED | NOT_APPLICABLE

root_cause_category:
  DATA | SOURCE_INCOMPLETE | INFRA |
  DEPENDENCY | ACCESS | RULE_CONFIG |
  SCHEDULER | NONE | UNKNOWN

publication_state:
  RELEASE | HOLD | QUARANTINE | APPROVED_EXCEPTION
```

**SQL timeout không chứng minh dữ liệu vi phạm.** Khi rule job lỗi và không có committed evidence, `violation_n` phải là **unknown/NULL**, không dùng0 để giả PASS và không dùng1 để bịa DATA_FAIL. Ngược lại, một rule chạy thành công, tìm Y03 amount0, có thể báo **execution SUCCEEDED + quality DATA_FAIL**.

### 2.5. Điều kiện một report có thể được “đóng băng”

Một report chuẩn phải chốt:

1. **Business window** và timezone/cutoff, kể cả exclusive end.
2. **Source snapshot** và producer manifest final/authority.
3. **Reference/customer snapshot** và payment settlement snapshot tương thích.
4. **Entity grain/tenant scopes** và nguồn business-key authority.
5. **Rule catalog version**, normalization/predicate hash, severity và threshold.
6. **As-of** dùng cho event-time freshness và source/revision visibility.
7. **Evaluation coverage** gồm expected checks/attempts/committed results.
8. **Result/evidence manifest** có IDs, counts, digest, error states và access controls.
9. **Publication decision** và incident/exception approvals.
10. **Provenance** cho việc tạo artifact: code/build, execution environment, generated/committed timestamps, owner.

Nếu thiếu manifest final hoặc reference snapshot, report có thể tồn tại dưới dạng **INCOMPLETE/HOLD** có lý do; không được tuyên đủ evidence rồi release. Đây là điểm phân biệt giữa **khả năng tạo file báo cáo** và **khả năng tin cậy vào kết luận của báo cáo**.

## 3. Golden fixture: một báo cáo có thể kiểm đến từng source event

### 3.1. Source và thời điểm

Một cửa hàng giả lập `SYN_ORDERS` có hai tenants `X` và `Y`:

```text
business_window     = [2026-12-09T09:00:00Z,10:00:00Z)
as_of               = 2026-12-09T10:10:00Z
source_manifest     = MAN-R1 (FINAL)
orders_snapshot     = ORD-S1 (FINAL)
reference_snapshot  = CUST-S1 (FINAL)
payment_snapshot    = PAY-S1 (FINAL)
key_policy          = ORDER_KEY_V1
report_rule_catalog = DQ-RULES-V1
expected order IDs  = X01..X08 and Y01..Y08 (16)
observed current    = X01..X08 and Y01..Y06 (14)
missing expected    = Y07,Y08 (2)
physical order deliveries  = 17
versioned event rows       = 15
verified exact retries    = 2
superseded source revisions = 1 (X05/v1)
```

Producer manifest **độc lập với observed data** xác nhận mỗi tenant cần có8 source order UIDs. Không lấy `COUNT(*) FROM observed` làm expected population. Trong case không có cross-source identities và không có source payload conflicts.

### 3.2. Các source order headers hiện hành

| Tenant | Source UID | Order no | Customer | Amount VND giả | Status | Event UTC | Bằng chứng đáng chú ý |
|---|---|---|---|---:|---|---|---|
| X | X01 | ORD-001 | C01 | 120 | PAID | 09:01 | Hợp lệ. |
| X | X02 | ORD-002 | C02 | 200 | PAID | 09:05 | Có một transport retry. |
| X | X03 | **ORD-003** | C03 | 180 | NEW | 09:08 | Trùng business key với X04. |
| X | X04 | **ORD-003** | C04 | 210 | PAID | 09:12 | **Business-key collision** với X03. |
| X | X05/v2 | ORD-005 | C05 | **90** | NEW | 09:15 | Revision v1 amount70 → v2 amount90. |
| X | X06 | ORD-006 | **NULL** | 60 | NEW | 09:20 | **Required customer missing**. |
| X | X07 | ORD-007 | C07 | 250 | NEW | 09:40 | Hợp lệ. |
| X | X08 | ORD-008 | C08 | 140 | NEW | **09:58** | Latest X. |
| Y | Y01 | ORD-001 | C01 | 150 | PAID | 09:03 | Khác tenant với X/ORD-001. |
| Y | Y02 | ORD-002 | C02 | 230 | PAID | 09:06 | Hợp lệ. |
| Y | Y03 | ORD-003 | C03 | **0** | NEW | 09:10 | **Non-positive amount**. |
| Y | Y04 | ORD-004 | C04 | 300 | NEW | 09:15 | Hợp lệ. |
| Y | Y05 | ORD-005 | **C99** | 330 | PAID | 09:20 | **Customer ref missing, payment diff10**. |
| Y | Y06 | ORD-006 | C06 | 410 | NEW | **09:25** | Latest Y. |
| Y | **Y07,Y08** | — | — | — | — | — | **Manifest expected nhưng không có payload**. |

Mỗi current row có **một source UID**; X05/v1 và X05/v2 là **một logical order qua hai revisions**, không phải hai đơn. Y07/Y08 chỉ có trong **manifest**: không được bịa ra customer, amount, event timestamp hoặc raw field path cho các IDs chưa tới.

### 3.3. Toàn bộ 17 physical order receipts

| Receipt ID | Source version | Amount | Bản chất |
|---|---|---:|---|
| r01 | X01/v1 | 120 | Original. |
| r02 | X02/v1 | 200 | Original. |
| r03 | X03/v1 | 180 | Original. |
| r04 | X04/v1 | 210 | Original. |
| r05 | X05/v1 | 70 | Historical version. |
| r06 | X05/v2 | 90 | Current authorized revision. |
| r07 | X06/v1 | 60 | Customer NULL. |
| r08 | X07/v1 | 250 | Original. |
| r09 | X08/v1 | 140 | Original. |
| r10 | Y01/v1 | 150 | Original. |
| r11 | Y02/v1 | 230 | Original. |
| r12 | Y03/v1 | 0 | Amount violation. |
| r13 | Y04/v1 | 300 | Original. |
| r14 | Y05/v1 | 330 | Reference/payment discrepancy. |
| r15 | Y06/v1 | 410 | Original. |
| r16 | X02/v1 | 200 | **Verified exact retry** of r02. |
| r17 | Y05/v1 | 330 | **Verified exact retry** of r14. |

Counts:

\[
\begin{aligned}
17\ \text{physical receipts}
&=15\ \text{distinct version rows}+2\ \text{retries},\\
15\ \text{version rows}
&=14\ \text{current logical orders}+1\ \text{superseded X05/v1},\\
16\ \text{expected source identities}
&=14\ \text{observed current}+2\ \text{missing Y07/Y08}.
\end{aligned}
\]

Nếu dashboard báo “17 records đã đến, expected16 nên completeness 106,25%”, đó là **sai grain**: physical receipts không so được với logical source IDs. Để tìm missing phải so **expected identity set với canonical current identity set**, không chỉ so hai `COUNT(*)`.

### 3.4. Customer reference và payment evidence

`CUST-S1` giả định FINAL: mỗi tenant có khách hàng `C01…C08`. Chỉ **Y05 có C99 không tồn tại**; **X06 customer NULL** được báo ở required-field rule, không ép thành một customer-reference miss nếu metric reference chỉ áp dụng trên non-NULL IDs.

Payment snapshot `PAY-S1` có **sáu canonical captures** — đúng một capture cho mỗi current order `PAID`, không partial/refunds/fees và cùng currency VND trong case:

| Payment UID | Tenant / source order | Captured | Order amount | Result |
|---|---|---:|---:|---|
| P-X01 | X/X01 | 120 | 120 | MATCH. |
| P-X02 | X/X02 | 200 | 200 | MATCH. |
| P-X04 | X/X04 | 210 | 210 | MATCH. |
| P-Y01 | Y/Y01 | 150 | 150 | MATCH. |
| P-Y02 | Y/Y02 | 230 | 230 | MATCH. |
| P-Y05 | Y/Y05 | **320** | **330** | **MISMATCH +10**. |

Payment có **bảy physical receipts** vì `P-Y05` được giao lại nguyên vẹn một lần; canonical capture count vẫn6.

\[
\begin{aligned}
\mathrm{PaidOrderAmount}
&=120+200+210+150+230+330=\boxed{1240},\\
\mathrm{CapturedAmount}
&=120+200+210+150+230+320=\boxed{1230},\\
\mathrm{PaidMinusCaptured}
&=\boxed{10}.
\end{aligned}
\]

Không join captures bằng `order_no`: X03 và X04 cùng `ORD-003` nhưng là **hai source UIDs độc lập**. Payment phải link bằng `(tenant,source_order_uid)` hoặc approved stable global order ID.

### 3.5. Tổng số tiền ở các grain

\[
\begin{aligned}
\mathrm{CurrentX}
&=120+200+180+210+90+60+250+140=\boxed{1250},\\
\mathrm{CurrentY}
&=150+230+0+300+330+410=\boxed{1420},\\
\mathrm{CurrentAll}
&=1250+1420=\boxed{2670},\\
\mathrm{RawOrderReceiptsAmount}
&=2670+70+200+330=\boxed{3270}.
\end{aligned}
\]

`Raw−Current=600` gồm **70 từ historical revision X05/v1** và **530 từ hai exact retries X02/Y05**. Chênh lệch này không phải `business duplicated amount`: X03/X04 vẫn là hai current source orders dù cùng business key.

### 3.6. Expected source freshness

As-of là **10:10 UTC**. X có latest visible event `X08 at09:58`, age **12 phút**. Y có latest `Y06 at09:25`, age **45 phút**. Rule `VISIBLE_EVENT_FRESHNESS<=30m`:

```text
tenant X: 12 minutes  → PASS
tenant Y: 45 minutes  → DATA_FAIL
```

Freshness theo **event time** không được thay bằng `MAX(ingested_at)` của retry. Một physical retry lúc gần10:10 có thể làm receiver trông mới nhưng **không chứng minh producer có một business event mới**.

### 3.7. Golden numeric oracle

| Phép đo | Tử số/mẫu số hoặc phép tính | Expected |
|---|---|---|
| Source presence | 14 observed current /16 expected | **87,5%**; missing Y07,Y08. |
| Source coverage X | 8/8 | **100%**. |
| Source coverage Y | 6/8 | **75%**. |
| Customer required | 13 non-null /14 current | **92,86%**; X06 NULL. |
| Positive amount | 13 positive /14 current | **92,86%**; Y03 amount0. |
| Customer reference match | 12 matched /13 non-null | **92,31%**; Y05/C99. |
| Distinct scoped order business keys | 13 keys /14 current orders | **13** distinct. |
| Duplicate groups | X/ORD-003: X03,X04 | **1 group;2 affected;1 extra**. |
| PAID capture presence | 6 captures linked /6 observed PAID | **100% observed scope**. |
| PAID amount match | 5 exact /6 observed PAID | **83,33%**; Y05 delta10. |
| Payment IDs | 7 physical /6 canonical | **1 verified payment retry**. |
| Source/event identity | 17 physical /15 versions /14 current | **2 retries,1 superseded revision,0 conflicts**. |
| Freshness X/Y | 12m /45m | X PASS, Y FAIL. |
| Amount totals | Raw3270 / current2670 | **600 difference from retry+history**. |
| Paid vs captured | 1240 /1230 | **10 difference**. |

Đây là **oracle tính tay** để kiểm SQL và Java ở các mục sau. Không lấy đầu ra implementation đang thử làm “expected” rồi sửa bảng số liệu cho khớp. Một report đúng count nhưng **sai witness IDs** vẫn không đáng tin.

## 4. Thiết kế rule catalog và metrics cùng evidence unit

### 4.1. Một rule phải có hợp đồng có thể kiểm tra

```text
rule_id,rule_version,dimension
data_product,entity_grain,tenant_scope
source_snapshot_id,reference_snapshot_id,payment_snapshot_id
manifest_id,as_of,window_start,window_end
predicate,normalization_version
numerator_definition,denominator_definition
violation_unit,expected_population_unit
threshold,severity,owner
evidence_fields,source_locator_strategy
not_applicable_policy,unknown_policy
release_effect,exception_policy
```

Một con số `violation_n=1` chỉ có nghĩa khi `violation_unit` rõ: **một record**, **một duplicate group**, **một extra occurrence**, **một missing source identity** hoặc **một freshness SLA breach**.

### 4.2. Mười một report cards trong case

| Card | Rule / dimension | Grain, target | Golden outcome và witness |
|---|---|---|---|
| **R01** | SOURCE_PRESENCE / completeness | Expected source IDs, **100%**. | **DATA_FAIL** 14/16; missing Y07,Y08. |
| **R02** | CUSTOMER_REQUIRED / completeness | Current observed orders, **100%**. | **DATA_FAIL** 13/14; X06. |
| **R03** | AMOUNT_POSITIVE / validity | Current observed orders, **100%**. | **DATA_FAIL** 13/14; Y03 amount0. |
| **R04** | CUSTOMER_REFERENCE / consistency | Non-null IDs against final customer ref, **100%**. | **DATA_FAIL** 12/13; Y05/C99. |
| **R05** | BUSINESS_ORDER_UNIQUE / uniqueness | Current scoped business keys, **0 duplicate groups**. | **DATA_FAIL** group X/ORD-003 [X03,X04]. |
| **R06** | PAID_CAPTURE_PRESENT / completeness | Observed current PAID source UIDs, **100%**. | **PASS** 6/6 *trong observed scope*. |
| **R07** | PAID_AMOUNT_MATCH / consistency/accuracy support | Observed current PAID orders, **100%**. | **DATA_FAIL** 5/6; Y05 delta10. |
| **R08** | FRESHNESS_X / timeliness | Latest visible event, max age30m. | **PASS** age12m. |
| **R09** | FRESHNESS_Y / timeliness | Latest visible event, max age30m. | **DATA_FAIL** age45m. |
| **R10** | SOURCE_IDENTITY_INTEGRITY / validity | Current/versions/retries, **0 conflicts**. | **PASS**;17 physical→15 versions→14 current. |
| **R11** | PAYMENT_IDENTITY_INTEGRITY / validity/uniqueness | Provider payment keys, **0 conflicts**. | **PASS**;7 physical→6 canonical payments. |

Tổng hợp **11 cards = 4 PASS trên phạm vi được định nghĩa +7 DATA_FAIL**. Trong đó **R06 PASS chỉ nói về 6 PAID orders đã quan sát**; không tuyên rằng Y07/Y08 (chưa có payload/status) chắc chắn không phải PAID. Full-source release **HOLD** do R01 thất bại và nhiều proven violations.

### 4.3. Tại sao chưa được gọi tất cả các card PASS là toàn nguồn PASS?

Một card có thể được đánh giá đủ **trên phạm vi áp dụng** nhưng không đủ cho một câu phát biểu rộng hơn.

```text
R06:
  assessed population = 6 observed current PAID orders
  captured orders     = 6
  metric outcome      = PASS for that scope
  full source present = false (Y07,Y08 unknown)
  global release gate = HOLD
```

Nếu doanh nghiệp yêu cầu R06 PASS **trên toàn expected source population**, trạng thái của mệnh đề rộng đó là `PARTIAL_UNPROVEN` khi thiếu Y07/Y08. Lưu scope vào result để không bị diễn giải sai.

### 4.4. Hai loại “không có lỗi” cần tách

- **Zero confirmed violations sau khi đánh giá đủ:** có thể là PASS nếu source/reference đủ, rule execution hoàn tất và predicate được kiểm đúng.
- **Zero findings rows khi job không chạy:** là **NOT_EVALUATED**, không phải PASS.

Khi reference `CUST-S1` không final, việc Y05/C99 có thật sự orphan hay không chưa được xác minh. Khi payment service timeout, không được thay `captured_amount=NULL` bằng0 rồi bịa mismatch330. Report phải có trạng thái phụ thuộc/runtime riêng.

### 4.5. Các rate về missing/duplicate không thay nhau

\[
\begin{aligned}
\mathrm{SourcePresenceRate}&=14/16=87{,}5\%,\\
\mathrm{CustomerRequiredRate}&=13/14\approx92{,}86\%,\\
\mathrm{ReferenceMatchRate}&=12/13\approx92{,}31\%,\\
\mathrm{ExtraOccurrenceRate}&=1/14\approx7{,}14\%,\\
\mathrm{AffectedCurrentRate}&=2/14\approx14{,}29\%,\\
\mathrm{DuplicateGroupShare}&=1/13\approx7{,}69\%.
\end{aligned}
\]

Ba tỷ lệ cuối **đều nói về uniqueness** nhưng mẫu số và ý nghĩa khác nhau. `duplicate_groups=1` không có nghĩa “chỉ một đơn bị ảnh hưởng”: có **hai current source orders** X03/X04 trong group, và **một extra occurrence** nếu chỉ xét tối thiểu phải xử lý để còn một member cho key (chưa được phép chọn member nào).

### 4.6. Report card contract

Một card cần cả:

```text
rule_id,version,dimension
execution_state,quality_outcome,reason_codes
scope_type,tenant_scope,entity_grain
expected_n,observed_n,assessed_n,eligible_n
passed_n,confirmed_violation_n,violation_unit
target,actual_ratio_or_metric_value
population_complete,evaluation_complete
evidence_count,evidence_manifest_ref
source_snapshot_id,reference_snapshot_id
evaluation_started_at,evaluation_committed_at
owner,severity,release_effect
```

Không tất cả fields đều có nghĩa cho mọi rule. `FRESHNESS_Y` có metric value45 phút và violation unit `source_sla_breach`; không lấy source count14 làm denominator “records stale”. `R05` cần group counts và member IDs, không chỉ `passed_n=13` mà bỏ qua collision.

## 5. Thiết kế evidence catalog: truy vết từ metric về nguồn

### 5.1. Những lớp bằng chứng phải phân biệt

Một report **đủ bằng chứng** không có nghĩa mọi check đều cần một raw JSON path. Với fixture có ít nhất sáu loại:

| Loại evidence | Vật chứng và source locator | Ví dụ |
|---|---|---|
| **RECORD_FIELD** | Canonical source UID/version + raw receipt + field path. | `X06/v1,r07,/customer_id`, raw value NULL. |
| **EXPECTED_NOT_OBSERVED** | Producer manifest entry + attempted presence check + snapshot. | Y07/Y08 có ở `MAN-R1` nhưng không ở `ORD-S1`. |
| **BUSINESS_KEY_GROUP** | Group key + mọi independent current source members. | `X/ORD-003→X03,X04`, raw r03/r04. |
| **REFERENCE_LOOKUP** | Source row/path + reference key/snapshot/effective-time + lookup decision. | `Y05.customer_id=C99` không trong `CUST-S1` tenant Y. |
| **CROSS_SOURCE_COMPARISON** | Hai nguồn/paths, amounts/currencies/cutoffs + join identity. | Order Y05=330 vs capture P-Y05=320. |
| **SOURCE_METRIC** | Source scope, aggregate inputs, timestamp policy, threshold. | Y latest Y06=09:25, as-of10:10, age45m. |
| **CONTROL_PLANE** | Attempt ID, SQLSTATE/HTTP status, scheduler/dependency readiness. | Một query chưa chạy không có bản ghi lỗi nghiệp vụ. |

**Không được bịa raw receipt cho Y07/Y08.** Bằng chứng “vắng mặt” là **một cặp thông tin**: expected identity được nguồn xác nhận + canonical snapshot đáng tin không tìm thấy identity đó, không phải một `raw_field=NULL` của record tưởng tượng.

### 5.2. Evidence ID, witness granularity và bản ghi chi tiết

Một evidence record có thể có:

```text
evidence_id                    immutable within evaluation version
evaluation_id                  exact rule×scope×input snapshot
evidence_type                  RECORD_FIELD / EXPECTED_NOT_OBSERVED / ...
reason_code                    typed, versioned
observation_unit               order / group / expected_uid / SLA breach
tenant_id,source_system
source_uid,source_revision
raw_receipt_ref,raw_payload_digest
canonical_snapshot_id,canonical_entity_ref
field_path,location_kind       existing / null / missing / derived
expected_value_or_predicate    e.g., amount>0, source ID present
observed_value_ref             raw / redacted / restricted
reference_snapshot_id,lookup_ref
payment_capture_id,secondary_locator
business_key,group_member_refs
source_commit_id,event_time,as_of
reported_at,evidence_digest,access_class
```

Tránh lưu một trường `evidence_blob` khổng lồ không có schema, không thể kiểm luật định vị lỗi. Có thể giữ chứng cứ thô ở restricted object store nhưng report index cần **typed fields** để lọc, thống kê và so với report revision tiếp theo.

### 5.3. JSON Pointer để định vị field lỗi

Khi source payload là JSON, `field_path` có thể dùng **JSON Pointer (RFC 6901)**:

```json
{
  "source_order_uid": "X06",
  "customer_id": null,
  "amount": 60,
  "event_ts": "2026-12-09T09:20:00Z"
}
```

Đường dẫn tới giá trị NULL hiện hữu là `/customer_id`, `location_kind=EXPLICIT_NULL`. Nếu field hoàn toàn không có trong JSON, không thể nói pointer đã resolve tới một value: ghi `location_kind=MISSING_PROPERTY`, `parent_path=""` và `missing_property="customer_id"`. Trong JSON Pointer:

- `""` là document root.
- `"/"` là property có tên rỗng, không phải root.
- Token escape `~` thành `~0` và `/` thành `~1` theo đúng thứ tự.
- Array index tính từ **0**, nhưng cần gắn source snapshot vì thứ tự array có thể thay khi transform.
- `$.customer_id` là dạng JSONPath, **không** phải JSON Pointer; chọn một chuẩn cho contract.

Trong fixture dùng pointer `/customer_id` và `/amount`. Với actual source data nhiều tầng, lưu cả **raw path** và **canonical path** nếu transform schema, cùng `transformation_version/path_mapping`; không dùng pointer từ bản canonical rồi giả nó trực tiếp resolve trong raw payload khác cấu trúc.

### 5.4. Mẫu evidence register của golden

| Evidence ID | Rule | Loại và witness | Source/secondary refs | Lý do |
|---|---|---|---|---|
| `E01-Y07` | R01 | EXPECTED_NOT_OBSERVED Y07. | MAN-R1 expected entry14; ORD-S1 absent. | `MISSING_EXPECTED_SOURCE_UID`. |
| `E01-Y08` | R01 | EXPECTED_NOT_OBSERVED Y08. | MAN-R1 expected entry15; ORD-S1 absent. | `MISSING_EXPECTED_SOURCE_UID`. |
| `E02-X06` | R02 | RECORD_FIELD X06, NULL `/customer_id`. | X06/v1, r07. | `REQUIRED_CUSTOMER_NULL`. |
| `E03-Y03` | R03 | RECORD_FIELD Y03, `/amount=0`. | Y03/v1, r12. | `AMOUNT_NOT_POSITIVE`. |
| `E04-Y05` | R04 | REFERENCE_LOOKUP Y05/C99. | Y05/v1,r14; CUST-S1 tenant Y/C99 absent. | `CUSTOMER_REFERENCE_UNMATCHED`. |
| `E05-X03-X04` | R05 | BUSINESS_KEY_GROUP X/ORD-003, members X03,X04. | r03/r04 `/order_no`, current revisions v1. | `SCOPED_BUSINESS_KEY_COLLISION`. |
| `E07-Y05` | R07 | CROSS_SOURCE_COMPARISON Y05. | order r14 amount330 vs payment p-r06 amount320. | `PAID_CAPTURE_AMOUNT_MISMATCH`. |
| `E09-Y` | R09 | SOURCE_METRIC tenant Y latest Y06=09:25. | Y06/v1,r15 `/event_ts`, as-of10:10. | `FRESHNESS_SLA_BREACH`. |

Chỉ có **8 violation evidence objects** trong bảng trên nếu **mỗi missing UID là một evidence**, và mỗi duplicate group hoặc reconciliation/freshness issue một evidence. Nhưng report có **7 DATA_FAIL rule cards**. Hai con số này khác nhau vì **R01 có hai missing identities** trong khi các failed rules còn lại mỗi rule một witness/group/breach.

**Không cộng 8 evidence objects thành 8 bad source records.** Hai source UIDs còn chưa có raw payload; một source-level freshness breach không phải một row invalid; một group duplicate chứa hai orders; Y05 có thể được đề cập bởi hai rules nhưng vẫn là một source order.

### 5.5. Bằng chứng PASS và những khẳng định phủ định

Một **PASS** thường khó chứng minh hơn một FAIL. Với `R10 SOURCE_IDENTITY_INTEGRITY PASS`, việc không có finding riêng là chưa đủ. Cần:

```text
raw physical receipt inventory = 17
distinct (tenant,source_uid,revision) = 15
two repeated deliveries were verified identical
no conflicting payload for same source/version
current source identities = 14
one authoritative superseded revision X05/v1
all expected identity checks accounted for
rule query executed and committed successfully
```

Với `R06 PAID_CAPTURE_PRESENT PASS` phải có **sáu order→capture links** theo stable source UID, snapshot `PAY-S1` final, unique provider identities, và evidence coverage 6/6 observed PAID. Không chỉ lưu một row `violation_n=0`.

### 5.6. Evidence completeness khác dữ liệu completeness

Giả sử `R03` phát hiện Y03 amount0:

```text
source_expected_n         = 16
source_current_observed_n = 14
rule_assessed_n           = 14
confirmed_bad_order_n     = 1
quality_outcome           = DATA_FAIL
evaluated_observed_scope  = true
fully_assessed_expected   = false
```

Rule **đã chứng minh FAIL** dù nguồn còn thiếu Y07/Y08. Nhưng không được báo exact invalid-amount rate toàn source là `1/16`. Nếu mỗi missing UID có thể hợp lệ hoặc sai amount:

\[
1\le\mathrm{fullBadAmountN}\le3,\qquad
6{,}25\%\le\mathrm{fullBadAmountRate}\le18{,}75\%.
\]

Đây là **deterministic bound** do hai records chưa quan sát, không phải khoảng tin cậy thống kê. `1/14≈7,14%` mới là observed-subset bad-amount rate. Hai tỷ lệ nói về hai populations khác nhau.

### 5.7. Mô hình provenance: “từ kết luận về đến nguồn”

Mỗi path truy vết có thể thể hiện thành một DAG:

```mermaid
flowchart TD
    R["RPT-R1: overall HOLD"]
    C["R07: 5/6 amount matched"]
    F["E07-Y05 mismatch +10"]
    O["ORD-S1:Y05 current v1"]
    P["PAY-S1:P-Y05 capture"]
    OR["Raw r14 /amount=330"]
    PR["Payment p-r06 /captured_amount=320"]
    R --> C --> F
    F --> O --> OR
    F --> P --> PR
```

Với source missing:

```text
RPT-R1
  R01 SOURCE_PRESENCE 14/16 FAIL
    E01-Y07 (MAN-R1 expects Y07)
      ORD-S1 verified snapshot: Y07 not present
    E01-Y08 (MAN-R1 expects Y08)
      ORD-S1 verified snapshot: Y08 not present
```

Một pointer chỉ có `raw_ref` mà không có `source_snapshot_id` có thể dẫn tới nội dung đã bị overwrite sau CDC update. Do đó **locator và source version phải đi cùng nhau**.

### 5.8. Tính toàn vẹn của evidence không phải “hash là sự thật”

Một digest SHA-256 trên **bytes cụ thể** giúp phát hiện artifact bị đổi; nó **không** chứng minh producer ghi dữ liệu đúng hay reference đã final. Cần phân biệt:

- **Raw payload digest:** hash bytes đã nhận, gắn source transport ledger.
- **Canonical entity digest:** hash serialization chuẩn hóa **theo schema/version**; không tự so với raw digest nếu bytes khác.
- **Evidence bundle digest:** hash manifest danh sách evidence IDs/digests theo **thứ tự ổn định**.
- **Report artifact digest:** hash final canonical bytes (JSON/Parquet/PDF tùy contract) và format version.
- **Signature/attestation:** chứng minh principal được cấp quyền đã phê duyệt/ghi nhận manifest; quản lý khóa ký riêng.

Nếu khác serializer, thứ tự key trong JSON hay encoding làm bytes khác, SHA-256 cũng khác dù dữ liệu logic tương đương. Phải định nghĩa **canonical encoding** trước khi so digests và lưu `hash_algorithm,canonicalization_version`. Không ký một object chứa chính digest của nó theo cách vòng lặp; xác định payload/bundle được ký và signature envelope riêng.

### 5.9. Quyền xem evidence và báo cáo

Report cấp quản lý có thể hiển thị:

```text
Rule R07 FAIL: 1/6 paid orders mismatched
Tenant Y, case ID E07-Y05
Detailed evidence: restricted link, not raw payment payload
```

Data steward có quyền mới xem source UID, customer linkage, currency, captured amount và commit refs. Mọi truy cập evidence cần `viewer_identity,purpose,scope,access_time` khi tổ chức yêu cầu. Dùng **row-level security/tenant ACL, masked previews, encrypted storage và signed short-lived access links**; đừng đưa raw URLs có token bí mật vào báo cáo phát tán rộng. Nếu cần xóa theo retention/privacy policy, giữ **audit metadata tối thiểu được phép giữ**, không cố giữ raw PII vĩnh viễn chỉ vì cần “truy vết”.

## 6. Chuẩn hóa cấu trúc báo cáo và các bảng dữ liệu

### 6.1. Hai bản trình bày từ một nguồn sự thật

**Human report** cần:

1. Mục tiêu/cửa sổ/snapshot.
2. Tổng quan các dimension + số check đạt/không đạt/chưa đánh giá.
3. Các findings quan trọng, business impact, owners và next actions.
4. Report coverage và caveats.
5. Link/tài liệu evidence manifest, lịch sử corrections/approvals.

**Machine-readable report** cần cùng những facts nhưng ở các trường typed:

```text
report_run
  report_id,format_version,as_of,scope,snapshot_bundle
  rule_catalog_version,created_at,committed_at
  digest,decision,decision_owner

rule_results[]
  rule_id,dimension,severity,execution,quality
  numerator,denominator,metric_value,violation_unit
  coverage,threshold,evidence_ids,owner

evidence_manifest[]
  evidence_id,evidence_type,reason_code
  source/ref/payment locators and digests

audit_events[]
  actor,action,at,source_commit,result
```

**Không để hai phiên bản nhân bản logic:** dashboard/PDF/CSV/JSON đều nên được dựng từ cùng một **versioned canonical report dataset** để tránh lệch tổng số giữa giao diện và API. Nếu render PDF/HTML có làm tròn, số gốc và mẫu số vẫn giữ ở machine report.

### 6.2. Đề xuất PostgreSQL schema tối thiểu

Đây là **DDL tham khảo, không chạy khi biên soạn**. Tùy chính sách, cần partitioning, RLS, retention, immutability triggers, authorization, index và migrations riêng.

```sql
CREATE TABLE dq_report_run (
    report_id text PRIMARY KEY,
    data_product text NOT NULL,
    source_manifest_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    customer_reference_snapshot_id text NOT NULL,
    payment_snapshot_id text NOT NULL,
    business_window_start timestamptz NOT NULL,
    business_window_end timestamptz NOT NULL,
    evaluation_as_of timestamptz NOT NULL,
    rule_catalog_version text NOT NULL,
    report_format_version text NOT NULL,
    report_state text NOT NULL,
    publication_decision text NOT NULL,
    evidence_manifest_ref text,
    artifact_digest text,
    committed_at timestamptz,
    CHECK (business_window_end>business_window_start)
);

CREATE TABLE dq_rule_evaluation (
    evaluation_id text PRIMARY KEY,
    report_id text NOT NULL
      REFERENCES dq_report_run(report_id),
    tenant_scope text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    entity_grain text NOT NULL,
    execution_state text NOT NULL,
    quality_outcome text NOT NULL,
    source_expected_n bigint,
    source_observed_n bigint,
    assessed_n bigint,
    passed_n bigint,
    confirmed_violation_n bigint,
    violation_unit text,
    metric_value numeric,
    threshold_text text,
    population_complete boolean,
    evidence_manifest_ref text,
    CHECK (
      confirmed_violation_n IS NULL
      OR confirmed_violation_n>=0
    ),
    UNIQUE (report_id,tenant_scope,rule_id,rule_version)
);

CREATE TABLE dq_evidence (
    evidence_id text PRIMARY KEY,
    evaluation_id text NOT NULL
      REFERENCES dq_rule_evaluation(evaluation_id),
    evidence_type text NOT NULL,
    reason_code text NOT NULL,
    tenant_id text,
    source_uid text,
    source_revision bigint,
    field_path text,
    location_kind text,
    raw_receipt_ref text,
    raw_payload_digest text,
    canonical_entity_ref text,
    secondary_source_ref text,
    reference_snapshot_id text,
    evidence_digest text NOT NULL,
    restricted_detail_ref text,
    created_at timestamptz NOT NULL
);

CREATE TABLE dq_report_decision_event (
    decision_event_id text PRIMARY KEY,
    report_id text NOT NULL
      REFERENCES dq_report_run(report_id),
    decision text NOT NULL,
    reason_code text NOT NULL,
    actor_id text NOT NULL,
    recorded_at timestamptz NOT NULL,
    approval_ref text,
    previous_decision_event_id text
);
```

Trong production nên có **attempt ledger** tách `dq_rule_evaluation`: một evaluation có thể có nhiều attempts/timeout, nhưng một canonical committed result phải gắn đúng snapshot. Vì bốn bảng trên đơn giản hóa, không suy schema là đã đầy đủ kiểm soát bảo mật, report signing hay immutable historical revisions.

### 6.3. Không gộp evidence vào một chuỗi mô tả

```text
SAI:
  "Rule 5 sai: X03, X04; có gì đó trùng, cần sửa."

ĐÚNG (typed):
  rule_id=R05
  quality_outcome=DATA_FAIL
  violation_unit=duplicate_business_key_group
  key_scope=tenant
  business_key=X/ORD-003
  members=[X03/v1,X04/v1]
  raw_receipt_refs=[r03,r04]
  reason=SCOPED_BUSINESS_KEY_COLLISION
  reference_snapshot=ORD-S1
```

Một text note tốt giúp con người, nhưng typed evidence giúp query/report automation, test chính xác và audit.

### 6.4. Nguyên tắc ràng buộc dữ liệu và “unknown”

Một rule `NOT_EVALUATED_INFRA` **không có** `confirmed_violation_n=0`; value là **NULL/UNKNOWN**. Một rule `PASS` phải có evidence rằng checker chạy xong, applicable population đủ và đúng rule scope. Một rule `PARTIAL_UNPROVEN` có thể có `confirmed_violation_n=0` trên phần đã quét nhưng không chứng minh toàn nguồn PASS. Các combinations nên được kiểm ở service layer hoặc schema constraints/versioned state machine.

Không đưa mọi `NULL` vào cùng một nhánh: `source.customer_id=NULL` là **data value**, còn `result.violation_count=NULL` là **không biết count** vì evaluation chưa xảy ra.

### 6.5. Report manifest cho phép người khác kiểm lại

Ví dụ nội dung cấp manifest:

```yaml
report_id: RPT-R1
report_format_version: report-v1
data_product: SYN_ORDERS
window_start_utc: "2026-12-09T09:00:00Z"
window_end_exclusive_utc: "2026-12-09T10:00:00Z"
evaluation_as_of_utc: "2026-12-09T10:10:00Z"
source_manifest_id: MAN-R1
source_snapshot_id: ORD-S1
reference_snapshot_id: CUST-S1
payment_snapshot_id: PAY-S1
rule_catalog_version: DQ-RULES-V1
normalization_version: ORDER_KEY_V1
expected_rule_cards: 11
committed_rule_cards: 11
execution_failures: 0
pass_scope_cards: 4
data_fail_cards: 7
source_expected_id_count: 16
source_current_id_count: 14
missing_expected_source_ids: [Y07, Y08]
publication_decision: HOLD
evidence_count_of_failing_rules: 8
evidence_manifest_ref: "restricted://synthetic/RPT-R1/evidence-manifest"
hash_algorithm: SHA-256
artifact_digest: "<computed-by-a-real-artifact-pipeline>"
```

`artifact_digest` ở đây là **placeholder được đánh dấu rõ**, không phải digest đã tính, và YAML là **ví dụ trong bài** chứ không phải một tệp hoặc chứng cứ chữ ký thật. Trong triển khai thực, report chỉ được ký/commit sau khi bằng chứng được lưu bền, digest được tính trên đúng bytes theo canonicalization version và mọi counts/refs đối soát khớp.

### 6.6. Một evidence bundle có thể bị lỗi ngay cả khi rule verdict đúng

Ví dụ R03 trả `Y03 amount0` chính xác nhưng liên kết nhầm raw receipt `r13` của Y04:

- Metric `13/14` có thể vẫn đúng.
- Evidence lại **không thể truy về Y03**.
- Báo cáo phải bị đánh dấu `EVIDENCE_INTEGRITY_FAILED/HOLD` dù rule business predicate tìm ra lỗi thật.

Vì vậy có một **evidence quality gate** riêng: consistency of `tenant,source_uid,revision,receipt_id,field_path,source_snapshot`; link resolver phải trả ra đúng raw/canonical bytes và digests. Không thể lấy “data metrics đúng” bù cho provenance sai.

## 7. PostgreSQL: sinh chỉ số và định vị witness từ cùng snapshot

### 7.1. Nguyên tắc SQL evidence-first

Một báo cáo đúng phải đi qua:

```text
independent manifest → expected source identity set
raw receipts → per-event/version payload conflict check
              → verified retry collapse
              → authoritative current revision
current entities + versioned references + payments
              → rule predicates + witness sets
witness sets + source expected/assessed population
              → metrics and quality verdicts
              → report/evidence manifests
```

Nếu `SELECT DISTINCT order_no` trước khi kiểm uniqueness, X03/X04 bị che. Nếu dùng `COUNT(*)` từ raw receipts làm current orders, 17 physical rows sẽ bị so sai với16 expected. Nếu customer reference query timeout, SQL không thể tự biến việc không có kết quả thành `0 mismatches` để báo PASS.

### 7.2. Truy vấn PostgreSQL tự chứa: một hàng tổng hợp có evidence refs

Query sau mô phỏng toàn bộ raw order receipts và payment receipts bằng `VALUES` trên một nguồn giả lập, không tạo bảng. Nó giả định `MAN-R1,ORD-S1,CUST-S1,PAY-S1` đã FINAL và cùng as-of business contract. `identity_profiles` cần **0 payload variants conflict** để các phép aggregate downstream được tin cậy; nếu có conflict, phải HOLD hoặc quarantine thay vì coi excluded rows là đầy đủ.

```sql
WITH
params AS (
  SELECT
    TIMESTAMPTZ '2026-12-09 10:10:00+00'
      AS as_of,
    INTERVAL '30 minutes' AS freshness_limit
),
tenant_manifest(tenant_id,expected_n) AS (
  VALUES ('X'::text,8),('Y'::text,8)
),
expected_orders AS (
  SELECT
    t.tenant_id,
    t.tenant_id||LPAD(n::text,2,'0') AS source_uid
  FROM tenant_manifest AS t
  CROSS JOIN LATERAL
    generate_series(1,t.expected_n) AS g(n)
),
original_version_receipts(
  receipt_id,tenant_id,source_uid,revision,
  order_no,customer_id,amount,status,event_ts
) AS (
  VALUES
    ('r01'::text,'X'::text,'X01'::text,1,
     'ORD-001'::text,'C01'::text,120::numeric,'PAID'::text,
     TIMESTAMPTZ '2026-12-09 09:01:00+00'),
    ('r02','X','X02',1,'ORD-002','C02',200,'PAID',
     TIMESTAMPTZ '2026-12-09 09:05:00+00'),
    ('r03','X','X03',1,'ORD-003','C03',180,'NEW',
     TIMESTAMPTZ '2026-12-09 09:08:00+00'),
    ('r04','X','X04',1,'ORD-003','C04',210,'PAID',
     TIMESTAMPTZ '2026-12-09 09:12:00+00'),
    ('r05','X','X05',1,'ORD-005','C05',70,'NEW',
     TIMESTAMPTZ '2026-12-09 09:15:00+00'),
    ('r06','X','X05',2,'ORD-005','C05',90,'NEW',
     TIMESTAMPTZ '2026-12-09 09:15:00+00'),
    ('r07','X','X06',1,'ORD-006',NULL::text,60,'NEW',
     TIMESTAMPTZ '2026-12-09 09:20:00+00'),
    ('r08','X','X07',1,'ORD-007','C07',250,'NEW',
     TIMESTAMPTZ '2026-12-09 09:40:00+00'),
    ('r09','X','X08',1,'ORD-008','C08',140,'NEW',
     TIMESTAMPTZ '2026-12-09 09:58:00+00'),
    ('r10','Y','Y01',1,'ORD-001','C01',150,'PAID',
     TIMESTAMPTZ '2026-12-09 09:03:00+00'),
    ('r11','Y','Y02',1,'ORD-002','C02',230,'PAID',
     TIMESTAMPTZ '2026-12-09 09:06:00+00'),
    ('r12','Y','Y03',1,'ORD-003','C03',0,'NEW',
     TIMESTAMPTZ '2026-12-09 09:10:00+00'),
    ('r13','Y','Y04',1,'ORD-004','C04',300,'NEW',
     TIMESTAMPTZ '2026-12-09 09:15:00+00'),
    ('r14','Y','Y05',1,'ORD-005','C99',330,'PAID',
     TIMESTAMPTZ '2026-12-09 09:20:00+00'),
    ('r15','Y','Y06',1,'ORD-006','C06',410,'NEW',
     TIMESTAMPTZ '2026-12-09 09:25:00+00')
),
order_receipts AS (
  SELECT o.*,
    o.event_ts+INTERVAL '1 minute' AS ingested_at
  FROM original_version_receipts AS o
  UNION ALL
  SELECT
    CASE WHEN o.source_uid='X02'
      THEN 'r16' ELSE 'r17' END AS receipt_id,
    o.tenant_id,o.source_uid,o.revision,
    o.order_no,o.customer_id,o.amount,
    o.status,o.event_ts,
    o.event_ts+INTERVAL '3 minutes' AS ingested_at
  FROM original_version_receipts AS o
  WHERE o.source_uid IN ('X02','Y05')
),
visible_order_receipts AS (
  SELECT o.*
  FROM order_receipts AS o
  CROSS JOIN params AS p
  WHERE o.ingested_at<=p.as_of
),
identity_profiles AS (
  SELECT
    tenant_id,source_uid,revision,
    COUNT(*) AS physical_n,
    COUNT(DISTINCT ROW(
      order_no,customer_id,amount,status,event_ts
    )) AS payload_variants
  FROM visible_order_receipts
  GROUP BY tenant_id,source_uid,revision
),
canonical_versions AS (
  SELECT DISTINCT ON (
    r.tenant_id,r.source_uid,r.revision
  ) r.*
  FROM visible_order_receipts AS r
  JOIN identity_profiles AS i
    ON i.tenant_id=r.tenant_id
   AND i.source_uid=r.source_uid
   AND i.revision=r.revision
  WHERE i.payload_variants=1
  ORDER BY r.tenant_id,r.source_uid,r.revision,
           r.ingested_at,r.receipt_id
),
immutable_key_checks AS (
  SELECT
    tenant_id,source_uid,
    COUNT(DISTINCT UPPER(BTRIM(order_no))) AS key_versions_n
  FROM canonical_versions
  GROUP BY tenant_id,source_uid
),
current_orders AS (
  SELECT DISTINCT ON (tenant_id,source_uid)
    *
  FROM canonical_versions
  ORDER BY tenant_id,source_uid,
           revision DESC,ingested_at,receipt_id
),
customer_reference AS (
  SELECT
    t.tenant_id,
    'C'||LPAD(n::text,2,'0') AS customer_id
  FROM tenant_manifest AS t
  CROSS JOIN generate_series(1,8) AS g(n)
),
validated_orders AS (
  SELECT
    o.*,
    UPPER(BTRIM(o.order_no)) AS canonical_order_no,
    c.customer_id IS NOT NULL AS customer_ref_match
  FROM current_orders AS o
  LEFT JOIN customer_reference AS c
    ON c.tenant_id=o.tenant_id
   AND c.customer_id=o.customer_id
),
expected_presence AS (
  SELECT
    e.tenant_id,e.source_uid,
    o.source_uid IS NOT NULL AS present
  FROM expected_orders AS e
  LEFT JOIN current_orders AS o
    ON o.tenant_id=e.tenant_id
   AND o.source_uid=e.source_uid
),
business_key_groups AS (
  SELECT
    tenant_id,canonical_order_no,
    COUNT(*)::bigint AS members_n,
    STRING_AGG(source_uid,',' ORDER BY source_uid)
      AS source_members
  FROM validated_orders
  GROUP BY tenant_id,canonical_order_no
),
payment_receipts(
  receipt_id,provider,merchant_account,payment_id,
  tenant_id,source_uid,captured_amount,currency
) AS (
  VALUES
    ('p-r01'::text,'GATE'::text,'M-X'::text,
     'G-X101'::text,'X'::text,'X01'::text,
     120::numeric,'VND'::text),
    ('p-r02','GATE','M-X','G-X102','X','X02',200,'VND'),
    ('p-r03','GATE','M-X','G-X104','X','X04',210,'VND'),
    ('p-r04','GATE','M-Y','G-Y101','Y','Y01',150,'VND'),
    ('p-r05','GATE','M-Y','G-Y102','Y','Y02',230,'VND'),
    ('p-r06','GATE','M-Y','G-Y105','Y','Y05',320,'VND'),
    ('p-r07','GATE','M-Y','G-Y105','Y','Y05',320,'VND')
),
payment_profiles AS (
  SELECT
    provider,merchant_account,payment_id,
    COUNT(*) AS physical_n,
    COUNT(DISTINCT ROW(
      tenant_id,source_uid,captured_amount,currency
    )) AS payload_variants
  FROM payment_receipts
  GROUP BY provider,merchant_account,payment_id
),
canonical_payments AS (
  SELECT DISTINCT ON (
    p.provider,p.merchant_account,p.payment_id
  ) p.*
  FROM payment_receipts AS p
  JOIN payment_profiles AS i
    ON i.provider=p.provider
   AND i.merchant_account=p.merchant_account
   AND i.payment_id=p.payment_id
  WHERE i.payload_variants=1
  ORDER BY p.provider,p.merchant_account,
           p.payment_id,p.receipt_id
),
paid_links AS (
  SELECT
    o.tenant_id,o.source_uid,o.amount AS order_amount,
    p.captured_amount,p.payment_id,p.currency,
    p.receipt_id AS payment_receipt,
    p.receipt_id IS NOT NULL AS capture_present,
    p.captured_amount=o.amount AND p.currency='VND'
      AS amount_matches
  FROM current_orders AS o
  LEFT JOIN canonical_payments AS p
    ON p.tenant_id=o.tenant_id
   AND p.source_uid=o.source_uid
  WHERE o.status='PAID'
),
metric_summary AS (
  SELECT
    (SELECT COUNT(*) FROM expected_orders) AS expected_n,
    (SELECT COUNT(*) FROM current_orders) AS current_n,
    (SELECT COUNT(*) FROM visible_order_receipts)
      AS order_receipts_n,
    (SELECT COUNT(*) FROM canonical_versions)
      AS version_rows_n,
    (SELECT COUNT(*) FROM identity_profiles
      WHERE payload_variants>1) AS identity_conflicts_n,
    (SELECT COUNT(*) FROM immutable_key_checks
      WHERE key_versions_n>1) AS rekey_conflicts_n,
    (SELECT COUNT(*) FROM expected_presence
      WHERE NOT present) AS missing_expected_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM expected_presence WHERE NOT present)
      AS missing_expected_uids,
    (SELECT COUNT(*) FROM validated_orders
      WHERE customer_id IS NOT NULL) AS customer_present_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM validated_orders WHERE customer_id IS NULL)
      AS customer_null_uids,
    (SELECT COUNT(*) FROM validated_orders
      WHERE amount>0) AS amount_positive_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM validated_orders WHERE amount<=0 OR amount IS NULL)
      AS invalid_amount_uids,
    (SELECT COUNT(*) FROM validated_orders
      WHERE customer_id IS NOT NULL
        AND customer_ref_match) AS reference_match_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM validated_orders
      WHERE customer_id IS NOT NULL
        AND NOT customer_ref_match) AS ref_mismatch_uids,
    (SELECT COUNT(*) FROM business_key_groups)
      AS distinct_business_keys_n,
    (SELECT COUNT(*) FROM business_key_groups
      WHERE members_n>1) AS duplicate_groups_n,
    (SELECT COALESCE(SUM(members_n-1),0)
      FROM business_key_groups
      WHERE members_n>1) AS extra_occurrences_n,
    (SELECT COALESCE(SUM(members_n),0)
      FROM business_key_groups
      WHERE members_n>1) AS affected_orders_n,
    (SELECT STRING_AGG(
        tenant_id||'/'||canonical_order_no||
        '['||source_members||']',';' ORDER BY tenant_id)
      FROM business_key_groups
      WHERE members_n>1) AS duplicate_members,
    (SELECT COUNT(*) FROM paid_links) AS paid_orders_n,
    (SELECT COUNT(*) FROM paid_links
      WHERE capture_present) AS captures_present_n,
    (SELECT COUNT(*) FROM paid_links
      WHERE amount_matches) AS paid_matches_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM paid_links
      WHERE NOT COALESCE(amount_matches,false))
      AS paid_mismatch_uids,
    (SELECT COUNT(*) FROM payment_receipts)
      AS payment_receipts_n,
    (SELECT COUNT(*) FROM canonical_payments)
      AS canonical_payments_n,
    (SELECT COUNT(*) FROM payment_profiles
      WHERE payload_variants>1) AS payment_conflicts_n,
    (SELECT SUM(amount) FROM visible_order_receipts)
      AS raw_order_amount,
    (SELECT SUM(amount) FROM current_orders)
      AS current_order_amount,
    (SELECT SUM(order_amount) FROM paid_links)
      AS paid_order_amount,
    (SELECT SUM(captured_amount) FROM paid_links)
      AS captured_amount,
    (SELECT EXTRACT(EPOCH FROM (
        p.as_of-(SELECT MAX(event_ts)
          FROM current_orders WHERE tenant_id='X')
      ))/60 FROM params AS p) AS freshness_x_minutes,
    (SELECT EXTRACT(EPOCH FROM (
        p.as_of-(SELECT MAX(event_ts)
          FROM current_orders WHERE tenant_id='Y')
      ))/60 FROM params AS p) AS freshness_y_minutes
)
SELECT
  m.*,
  m.order_receipts_n-m.version_rows_n AS order_retries_n,
  m.version_rows_n-m.current_n AS superseded_versions_n,
  m.payment_receipts_n-m.canonical_payments_n
    AS payment_retries_n,
  m.paid_order_amount-m.captured_amount
    AS paid_minus_captured,
  ROUND(m.current_n::numeric/NULLIF(m.expected_n,0),4)
    AS source_presence_ratio,
  ROUND(m.customer_present_n::numeric/
        NULLIF(m.current_n,0),4) AS customer_required_ratio,
  ROUND(m.amount_positive_n::numeric/
        NULLIF(m.current_n,0),4) AS amount_positive_ratio,
  ROUND(m.reference_match_n::numeric/
        NULLIF(m.customer_present_n,0),4)
    AS reference_match_ratio,
  ROUND(m.paid_matches_n::numeric/
        NULLIF(m.paid_orders_n,0),4) AS paid_match_ratio
FROM metric_summary AS m;
```

### 7.3. Expected SQL result

| Cột | Giá trị |
|---|---|
| `expected_n,current_n,missing_expected_n` | **16,14,2**. |
| `missing_expected_uids` | **Y07,Y08**. |
| `order_receipts_n,version_rows_n,order_retries_n` | **17,15,2**. |
| `superseded_versions_n,identity_conflicts_n,rekey_conflicts_n` | **1,0,0**. |
| `customer_present_n,customer_null_uids` | **13,X06**. |
| `amount_positive_n,invalid_amount_uids` | **13,Y03**. |
| `reference_match_n,ref_mismatch_uids` | **12,Y05**. |
| `distinct_business_keys_n,duplicate_groups_n` | **13,1**. |
| `extra_occurrences_n,affected_orders_n` | **1,2**. |
| `duplicate_members` | **X/ORD-003[X03,X04]**. |
| `paid_orders_n,captures_present_n,paid_matches_n` | **6,6,5**. |
| `paid_mismatch_uids` | **Y05**. |
| `payment_receipts_n,canonical_payments_n,payment_retries_n` | **7,6,1**. |
| `payment_conflicts_n` | **0**. |
| `raw_order_amount,current_order_amount` | **3270,2670**. |
| `paid_order_amount,captured_amount,paid_minus_captured` | **1240,1230,10**. |
| `freshness_x_minutes,freshness_y_minutes` | **12,45**. |
| `source_presence_ratio` | **0.8750**. |
| `customer_required_ratio,amount_positive_ratio` | **0.9286,0.9286**. |
| `reference_match_ratio` | **0.9231**. |
| `paid_match_ratio` | **0.8333**. |

Một SQL run đúng phải kiểm **cả counts và witness strings**. Nếu có một group duplicate khác nhưng vẫn tổng nhóm bằng1, nó chưa đạt oracle. Nếu runtime gặp `payload_variants>1`, các số aggregate có thể thiếu những source versions bị loại; report phải **HOLD và gắn identity conflict state**, không coi `current_n` là đầy đủ.

### 7.4. Tránh làm tròn trước khi quyết định gate

Trong query `ROUND(...,4)` chỉ để hiển thị. Để so ngưỡng `>=99.5%`, dùng numerator/denominator chính xác hoặc phép nhân chéo thích hợp:

```sql
-- Ví dụ kiểm >= 99,5% khi mẫu số >0:
SELECT
  14::numeric / 16 AS source_presence_exact,
  (14::numeric * 1000 >= 16::numeric * 995)
    AS meets_99_5_percent;
```

Expected `source_presence_exact=0.875` và Boolean `false`. Khi denominator bằng0, quyết định phụ thuộc **manifest expected-empty policy**: không mặc định `NULLIF(...,0)` tạo PASS.

### 7.5. Cần chứng minh payment/source snapshots đã đồng bộ

Query trên **giả định** one capture per observed PAID order và `PAY-S1` final. Khi production có refunds/partial captures/multi-currency, join theo order UID và `p.captured_amount=o.amount` **không còn là rule đúng**; phải dùng approved net settlement semantics và source commit snapshots. Không dùng một bài SQL được chạy thành công trên snapshot sai làm bằng chứng customer reference hoặc payment accuracy.

### 7.6. Lỗi SQL và missing report outputs là control-plane evidence

Nếu chính query ở 7.2 timeout, sẽ **không tự hoàn tất `metric_summary` để viết dòng `NOT_EVALUATED_INFRA`**. Controller/Java wrapper phải ghi `attempt_id,query_digest,SQLSTATE,started_at,finished_at,source_snapshot_id` ở kênh bền có thể sống sót sau rollback. Sau đó report builder so **expected evaluations** với **committed results**; không cho phép `COUNT(*) FROM findings=0` trở thành PASS khi evaluator không chạy.

### 7.7. Truy vấn lấy evidence details từ CTE nguồn của 7.2

Để tạo danh sách chứng cứ, **giữ nguyên toàn bộ khối `WITH ...` của truy vấn 7.2 từ `params` đến hết `metric_summary`**, rồi **thay câu `SELECT m.* ... FROM metric_summary m` cuối cùng** bằng query sau. Đây là **hai lựa chọn output của cùng một CTE source**, không phải đoạn SQL chạy riêng nếu thiếu CTE. Việc giữ cùng CTE giúp details và metrics có cùng source snapshots/rule logic.

```sql
SELECT
  'E01-'||p.source_uid AS evidence_id,
  'R01'::text AS rule_id,
  'EXPECTED_NOT_OBSERVED'::text AS evidence_type,
  p.tenant_id,
  p.source_uid,
  NULL::text AS source_receipt_id,
  NULL::text AS raw_field_path,
  'MAN-R1/expected/'||p.source_uid AS primary_ref,
  'ORD-S1/no-current-entity'::text AS secondary_ref,
  'MISSING_EXPECTED_SOURCE_UID'::text AS reason_code
FROM expected_presence AS p
WHERE NOT p.present

UNION ALL
SELECT
  'E02-'||o.source_uid,'R02','RECORD_FIELD',
  o.tenant_id,o.source_uid,o.receipt_id,
  '/customer_id','ORD-S1/'||o.source_uid||'/v'||o.revision,
  'raw/'||o.receipt_id,'REQUIRED_CUSTOMER_NULL'
FROM validated_orders AS o
WHERE o.customer_id IS NULL

UNION ALL
SELECT
  'E03-'||o.source_uid,'R03','RECORD_FIELD',
  o.tenant_id,o.source_uid,o.receipt_id,
  '/amount','ORD-S1/'||o.source_uid||'/v'||o.revision,
  'raw/'||o.receipt_id,'AMOUNT_NOT_POSITIVE'
FROM validated_orders AS o
WHERE o.amount<=0 OR o.amount IS NULL

UNION ALL
SELECT
  'E04-'||o.source_uid,'R04','REFERENCE_LOOKUP',
  o.tenant_id,o.source_uid,o.receipt_id,
  '/customer_id','ORD-S1/'||o.source_uid||'/v'||o.revision,
  'CUST-S1/'||o.tenant_id||'/'||o.customer_id,
  'CUSTOMER_REFERENCE_UNMATCHED'
FROM validated_orders AS o
WHERE o.customer_id IS NOT NULL
  AND NOT o.customer_ref_match

UNION ALL
SELECT
  'E05-'||g.tenant_id||'-'||g.canonical_order_no,
  'R05','BUSINESS_KEY_GROUP',g.tenant_id,
  g.source_members,NULL::text,'/order_no',
  'ORD-S1/group/'||g.tenant_id||'/'||g.canonical_order_no,
  'members:'||g.source_members,
  'SCOPED_BUSINESS_KEY_COLLISION'
FROM business_key_groups AS g
WHERE g.members_n>1

UNION ALL
SELECT
  'E07-'||p.source_uid,'R07','CROSS_SOURCE_COMPARISON',
  p.tenant_id,p.source_uid,NULL::text,'/amount',
  'ORD-S1/'||p.source_uid,
  'PAY-S1/'||COALESCE(p.payment_receipt,'MISSING_CAPTURE'),
  'PAID_CAPTURE_AMOUNT_MISMATCH'
FROM paid_links AS p
WHERE NOT COALESCE(p.amount_matches,false)

UNION ALL
SELECT
  'E09-'||o.tenant_id,'R09','SOURCE_METRIC',
  o.tenant_id,o.source_uid,o.receipt_id,'/event_ts',
  'ORD-S1/latest-visible/'||o.tenant_id,
  'as_of=2026-12-09T10:10:00Z',
  'FRESHNESS_SLA_BREACH'
FROM current_orders AS o
CROSS JOIN params AS p
WHERE o.tenant_id='Y'
  AND o.event_ts=(
    SELECT MAX(q.event_ts)
    FROM current_orders AS q
    WHERE q.tenant_id=o.tenant_id
  )
  AND p.as_of-o.event_ts>p.freshness_limit

ORDER BY evidence_id;
```

Expected **8 rows** với IDs:

```text
E01-Y07
E01-Y08
E02-X06
E03-Y03
E04-Y05
E05-X-ORD-003
E07-Y05
E09-Y
```

R05 `source_uid` trong output này chứa **group member list `X03,X04`**, không một source UID đơn lẻ. Đây là một **schema simplification trong demo**; production nên lưu `group_key` và `group_member_refs[]` ở các typed columns/tables riêng, không lạm dụng `source_uid` làm CSV.

Tương tự, ở R07 cột `source_receipt_id` được để NULL trong ví dụ vì phần `paid_links` chứa cả source UID và payment receipt nhưng chưa đính raw order receipt; report builder phải truy ngược `current_orders` để thêm **r14** và source revision Y05/v1 trước khi **ký evidence bundle**. Nếu không có liên kết này, R07 mới là **đánh giá business đúng nhưng provenance chưa hoàn chỉnh**.

### 7.8. Truy vấn đối chiếu numerator với witness counts

Một validation job có thể so numbers ở summary với detail rows:

```text
R01 source missing count            = 2 witness rows
R02 customer missing count          = 1 witness row
R03 amount invalid count            = 1 witness row
R04 reference mismatch count        = 1 witness row
R05 duplicate key groups count      = 1 group evidence
R07 paid amount mismatch count      = 1 comparison evidence
R09 source freshness threshold fail = 1 source metric evidence

total evidence objects = 2+1+1+1+1+1+1 = 8
```

Đừng so `R05 affected_orders=2` với `R05 evidence_objects=1` rồi báo mismatch: **violation unit khác nhau**. Để kiểm đúng, cần `R05.members_count=2` và exact list X03,X04, trong khi `R05.duplicate_group_count=1`.

Khi source evidence lưu ở hệ khác, đối chiếu theo **immutable evidence manifest** gồm IDs/digests/counts, không nhất thiết phải join vào một bảng lớn để chấm mọi lần. Nhưng bất kỳ thay đổi không giải thích được giữa summary/detail/manifest đều phải kích hoạt **EVIDENCE_INTEGRITY_FAILED/HOLD**.

### 7.9. Dựng report overview mà không giả các trạng thái bị thiếu

Nếu control plane cung cấp **11 expected evaluations** và có đúng **11 committed rule results** ở golden:

```text
expected_rule_cards = 11
committed_rule_cards = 11
execution_successful = 11
PASS on defined scope = 4
DATA_FAIL = 7
PARTIAL_UNPROVEN = 0
NOT_EVALUATED = 0
report_decision = HOLD
```

Đó là **kết quả dữ liệu**, không phải lỗi evaluator. Nếu một future run có `R07` SQL timeout, bảng results có thể thiếu row. Một query `COUNT(*) FILTER(WHERE quality_outcome='DATA_FAIL')` trên rows còn lại sẽ có thể thấp đi, **không** làm data quality tốt lên. Phải anti-join expected evaluations→results và ghi `NOT_EVALUATED_INFRA` kèm attempt evidence.

### 7.10. Tính ổn định của thứ tự/kiểu dữ liệu khi xuất JSON

Khi chuyển query results thành JSON:

- Sort card keys theo `rule_id,tenant_scope`, evidence theo `evidence_id` trước khi hash hoặc so parity.
- Số lượng IDs và tiền dùng integer/decimal exact; đừng chuyển tiền VND sang floating point rồi cộng.
- Timestamps UTC ở format có offset, source time và result commit time tách biệt.
- `NULL` có nghĩa unknown/absent theo field contract; không tùy tiện viết `0`.
- Percent hiển thị có thể làm tròn2 chữ số, còn machine report giữ integer numerator/denominator.
- Source locator là **reference có quyền truy cập**, không là public URL chứa raw customer/payment data.

Trong production, JSON serialization phải có versioned canonical format để artifact digest ổn định. Một array thứ tự khác hoặc thêm metadata không nằm trong signed bytes phải được quản lý qua schema/report format version.

## 8. Java 17: tạo report cards, evidence và kiểm tra integrity trước khi xuất

### 8.1. Triết lý triển khai

Ở phía Java, báo cáo không nên là một chuỗi HTML/PDF viết trực tiếp trong validator. Hãy chia:

1. **Input evidence:** immutable source/manifest/reference/payment snapshots.
2. **Canonicalization:** verified transport retries, source revisions và payment IDs.
3. **Rule evaluation:** typed outcomes, measures, witness records.
4. **Evidence integrity validation:** mỗi source locator resolve tới đúng field/version, các counts khớp evidence.
5. **Report serialization:** stable sorted cards/evidence, machine report và human summary.
6. **Commit/publish:** chỉ ký/đưa report vào registry khi validations và access policy đã đạt.

Chương trình **thuần JDK 17** dưới đây được chia **bốn khối Java liên tiếp** (`8.2–8.5) của **một tệp `TraceableDqReportDemo.java`**. Ghép theo đúng thứ tự trong một class; không thêm dấu đóng class giữa các khối. Không có dữ liệu thật, kết nối DB, network, filesystem hay dependency ngoài JDK. Các digests/signatures production sẽ được bàn riêng; **không tuyên bố các ví dụ đã được biên dịch hoặc chạy ở bước biên soạn này**.

### 8.2. Phần 1 — Domain records, manifest và raw fixtures

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class TraceableDqReportDemo {
    static final Instant AS_OF =
        Instant.parse("2026-12-09T10:10:00Z");
    static final Duration FRESHNESS_MAX =
        Duration.ofMinutes(30);

    enum Quality { PASS, DATA_FAIL }
    enum State { NEW, PAID }

    record SourceKey(String tenant,String uid) {}
    record VersionKey(SourceKey source,int revision) {}
    record BusinessKey(String tenant,String canonicalOrderNo) {}
    record CustomerKey(String tenant,String customerId) {}
    record PaymentKey(
        String provider,String merchant,String paymentId
    ) {}

    record Order(
        String tenant,String uid,int revision,
        String orderNo,String customerId,long amount,
        State state,Instant eventTime
    ) {
        SourceKey sourceKey() {
            return new SourceKey(tenant,uid);
        }
        VersionKey versionKey() {
            return new VersionKey(sourceKey(),revision);
        }
    }

    record OrderReceipt(
        String receiptId,Order order,Instant arrivedAt
    ) {}

    record Payment(
        PaymentKey key,String tenant,String orderUid,
        long capturedAmount,String currency
    ) {}

    record PaymentReceipt(String receiptId,Payment payment) {}

    record Manifest(
        String id,boolean finalised,Set<SourceKey> expected
    ) {}

    record CanonicalOrders(
        Map<SourceKey,Order> current,
        Map<SourceKey,String> currentReceiptRef,
        int physicalN,int versionN,int retryN,
        int supersededN,long rawAmount
    ) {}

    record CanonicalPayments(
        Map<PaymentKey,Payment> current,
        Map<PaymentKey,String> firstReceiptRef,
        int physicalN,int retryN
    ) {}

    record Evidence(
        String evidenceId,String ruleId,String type,
        String tenant,String sourceUid,
        String rawReceiptId,String fieldPath,
        String primaryRef,String secondaryRef,
        String reasonCode,String observedValue
    ) {}

    record RuleCard(
        String ruleId,Quality quality,
        Long numerator,Long denominator,Long metricMinutes,
        long confirmedViolationN,String violationUnit,
        String scope,List<String> evidenceIds
    ) {}

    record Measures(
        int expectedN,int currentN,
        int orderPhysicalN,int versionN,
        int orderRetryN,int supersededN,
        int customerPresentN,int amountPositiveN,
        int referenceMatchN,
        int distinctBusinessKeysN,int duplicateGroupsN,
        int affectedN,int extraN,
        int paidOrderN,int paidCapturePresentN,
        int paidAmountMatchN,
        int paymentPhysicalN,int canonicalPaymentN,
        int paymentRetryN,
        long currentAmount,long rawAmount,
        long paidOrderAmount,long capturedAmount,
        long freshnessXminutes,long freshnessYminutes
    ) {}

    record Report(
        String reportId,Measures measures,
        List<RuleCard> cards,List<Evidence> evidence,
        String publicationDecision
    ) {}

    private TraceableDqReportDemo() {}

    static void require(boolean ok,String why) {
        if (!ok) throw new IllegalStateException(why);
    }

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T"+hhmm+":00Z");
    }

    static String uid(String tenant,int n) {
        return tenant+String.format(Locale.ROOT,"%02d",n);
    }

    static String canonicalOrderNo(String raw) {
        require(raw!=null,"MISSING_ORDER_NUMBER");
        String key=raw.strip().toUpperCase(Locale.ROOT);
        require(key.matches("ORD-[0-9]{3}"),
            "INVALID_ORDER_NUMBER");
        return key;
    }

    static BusinessKey businessKey(Order order) {
        return new BusinessKey(
            order.tenant(),canonicalOrderNo(order.orderNo()));
    }

    static Manifest manifest() {
        Set<SourceKey> expected=new HashSet<>();
        for (String tenant : List.of("X","Y")) {
            for (int i=1;i<=8;i++) {
                expected.add(new SourceKey(tenant,uid(tenant,i)));
            }
        }
        return new Manifest(
            "MAN-R1",true,Set.copyOf(expected));
    }

    static Order order(
        String tenant,String sourceUid,int revision,
        String orderNo,String customer,long amount,
        State state,String hhmm
    ) {
        return new Order(
            tenant,sourceUid,revision,
            orderNo,customer,amount,state,at(hhmm));
    }

    static OrderReceipt raw(
        String receiptId,Order order,int deliverySeconds
    ) {
        return new OrderReceipt(
            receiptId,order,
            order.eventTime().plusSeconds(deliverySeconds));
    }

    static List<OrderReceipt> ordersFixture() {
        Order x01=order("X","X01",1,"ORD-001","C01",
            120,State.PAID,"09:01");
        Order x02=order("X","X02",1,"ORD-002","C02",
            200,State.PAID,"09:05");
        Order x03=order("X","X03",1,"ORD-003","C03",
            180,State.NEW,"09:08");
        Order x04=order("X","X04",1,"ORD-003","C04",
            210,State.PAID,"09:12");
        Order x05v1=order("X","X05",1,"ORD-005","C05",
            70,State.NEW,"09:15");
        Order x05v2=order("X","X05",2,"ORD-005","C05",
            90,State.NEW,"09:15");
        Order x06=order("X","X06",1,"ORD-006",null,
            60,State.NEW,"09:20");
        Order x07=order("X","X07",1,"ORD-007","C07",
            250,State.NEW,"09:40");
        Order x08=order("X","X08",1,"ORD-008","C08",
            140,State.NEW,"09:58");
        Order y01=order("Y","Y01",1,"ORD-001","C01",
            150,State.PAID,"09:03");
        Order y02=order("Y","Y02",1,"ORD-002","C02",
            230,State.PAID,"09:06");
        Order y03=order("Y","Y03",1,"ORD-003","C03",
            0,State.NEW,"09:10");
        Order y04=order("Y","Y04",1,"ORD-004","C04",
            300,State.NEW,"09:15");
        Order y05=order("Y","Y05",1,"ORD-005","C99",
            330,State.PAID,"09:20");
        Order y06=order("Y","Y06",1,"ORD-006","C06",
            410,State.NEW,"09:25");

        return List.of(
            raw("r01",x01,60),
            raw("r02",x02,60),
            raw("r03",x03,60),
            raw("r04",x04,60),
            raw("r05",x05v1,60),
            raw("r06",x05v2,60),
            raw("r07",x06,60),
            raw("r08",x07,60),
            raw("r09",x08,60),
            raw("r10",y01,60),
            raw("r11",y02,60),
            raw("r12",y03,60),
            raw("r13",y04,60),
            raw("r14",y05,60),
            raw("r15",y06,60),
            raw("r16",x02,180),
            raw("r17",y05,180)
        );
    }

    static Set<CustomerKey> customerReference() {
        Set<CustomerKey> customers=new HashSet<>();
        for (String tenant : List.of("X","Y")) {
            for (int i=1;i<=8;i++) {
                customers.add(new CustomerKey(
                    tenant,"C"+
                    String.format(Locale.ROOT,"%02d",i)));
            }
        }
        return Set.copyOf(customers);
    }

    static Payment payment(
        String tenant,String sourceUid,String paymentId,
        long amount
    ) {
        return new Payment(
            new PaymentKey(
                "GATE","M-"+tenant,paymentId),
            tenant,sourceUid,amount,"VND");
    }

    static List<PaymentReceipt> paymentsFixture() {
        Payment x01=payment("X","X01","G-X101",120);
        Payment x02=payment("X","X02","G-X102",200);
        Payment x04=payment("X","X04","G-X104",210);
        Payment y01=payment("Y","Y01","G-Y101",150);
        Payment y02=payment("Y","Y02","G-Y102",230);
        Payment y05=payment("Y","Y05","G-Y105",320);
        return List.of(
            new PaymentReceipt("p-r01",x01),
            new PaymentReceipt("p-r02",x02),
            new PaymentReceipt("p-r03",x04),
            new PaymentReceipt("p-r04",y01),
            new PaymentReceipt("p-r05",y02),
            new PaymentReceipt("p-r06",y05),
            new PaymentReceipt("p-r07",y05)
        );
    }

    // Ghép phần 8.3 ngay bên dưới, trong cùng class.
```

### 8.3. Phần 2 — Xác thực identity, canonicalization và reference

```java
    static CanonicalOrders canonicalizeOrders(
        List<OrderReceipt> input
    ) {
        Map<VersionKey,OrderReceipt> verified=new HashMap<>();
        Set<String> receiptIds=new HashSet<>();
        int physical=0;
        long rawAmount=0;

        for (OrderReceipt receipt : input) {
            Objects.requireNonNull(receipt);
            Order o=Objects.requireNonNull(receipt.order());
            require(receipt.arrivedAt()!=null,
                "MISSING_ARRIVAL_TIME");
            if (receipt.arrivedAt().isAfter(AS_OF)) continue;
            require(receiptIds.add(receipt.receiptId()),
                "PHYSICAL_RECEIPT_ID_REUSED");
            require(o.tenant()!=null
                && o.uid()!=null && o.revision()>0
                && o.eventTime()!=null,
                "INVALID_ORDER_ENVELOPE");
            require(!o.eventTime().isAfter(AS_OF),
                "FUTURE_SOURCE_EVENT_TIME");
            physical++;
            rawAmount+=o.amount();
            OrderReceipt prior=verified.putIfAbsent(
                o.versionKey(),receipt);
            if (prior!=null) {
                require(prior.order().equals(o),
                    "SAME_VERSION_PAYLOAD_CONFLICT");
                // Keep deterministic earliest source receipt.
                if (receipt.arrivedAt().isBefore(
                        prior.arrivedAt())) {
                    verified.put(o.versionKey(),receipt);
                }
            }
        }

        Map<SourceKey,Order> current=new HashMap<>();
        Map<SourceKey,String> receiptRef=new HashMap<>();
        Map<SourceKey,BusinessKey> immutableKeys=
            new HashMap<>();
        for (OrderReceipt version : verified.values()) {
            Order o=version.order();
            BusinessKey key=businessKey(o);
            BusinessKey priorKey=immutableKeys.putIfAbsent(
                o.sourceKey(),key);
            require(priorKey==null || priorKey.equals(key),
                "IMMUTABLE_ORDER_KEY_CHANGED");
            Order prior=current.get(o.sourceKey());
            if (prior==null || o.revision()>prior.revision()) {
                current.put(o.sourceKey(),o);
                receiptRef.put(o.sourceKey(),version.receiptId());
            }
        }
        return new CanonicalOrders(
            Map.copyOf(current),Map.copyOf(receiptRef),
            physical,verified.size(),
            physical-verified.size(),
            verified.size()-current.size(),
            rawAmount);
    }

    static CanonicalPayments canonicalizePayments(
        List<PaymentReceipt> input
    ) {
        Map<PaymentKey,Payment> current=new HashMap<>();
        Map<PaymentKey,String> refs=new HashMap<>();
        Set<String> receiptIds=new HashSet<>();
        for (PaymentReceipt r : input) {
            require(receiptIds.add(r.receiptId()),
                "PAYMENT_RECEIPT_ID_REUSED");
            Payment p=Objects.requireNonNull(r.payment());
            Payment prior=current.putIfAbsent(p.key(),p);
            require(prior==null || prior.equals(p),
                "PAYMENT_KEY_PAYLOAD_CONFLICT");
            if (prior==null) {
                refs.put(p.key(),r.receiptId());
            }
        }
        return new CanonicalPayments(
            Map.copyOf(current),Map.copyOf(refs),
            input.size(),input.size()-current.size());
    }

    static List<Order> sortedCurrent(
        Map<SourceKey,Order> current
    ) {
        List<Order> result=new ArrayList<>(current.values());
        result.sort(Comparator
            .comparing(Order::tenant)
            .thenComparing(Order::uid));
        return result;
    }

    static String receiptFor(
        CanonicalOrders c,Order o
    ) {
        String ref=c.currentReceiptRef().get(o.sourceKey());
        require(ref!=null,"MISSING_CURRENT_RECEIPT_REF");
        return ref;
    }

    static Evidence witness(
        String id,String rule,String type,
        String tenant,String uid,String receipt,
        String path,String primary,String related,
        String reason,String value
    ) {
        return new Evidence(
            id,rule,type,tenant,uid,receipt,path,
            primary,related,reason,value);
    }

    static RuleCard card(
        String rule,Quality outcome,
        Long numerator,Long denominator,Long metricMinutes,
        long failures,String unit,String scope,
        List<Evidence> allEvidence
    ) {
        List<String> refs=new ArrayList<>();
        for (Evidence e : allEvidence) {
            if (e.ruleId().equals(rule)) {
                refs.add(e.evidenceId());
            }
        }
        refs.sort(Comparator.naturalOrder());
        require(
            (outcome==Quality.PASS && failures==0)
            || (outcome==Quality.DATA_FAIL && failures>0),
            "QUALITY_AND_VIOLATION_COUNT_CONFLICT");
        return new RuleCard(
            rule,outcome,numerator,denominator,metricMinutes,
            failures,unit,scope,List.copyOf(refs));
    }

    // Phần 8.4 xây evidence và report cards.
```

### 8.4. Phần 3 — Xây evidence từ source facts rồi mới tính report cards

```java
    static Report buildReport(
        Manifest manifest,
        List<OrderReceipt> rawOrders,
        Set<CustomerKey> customerRef,
        boolean referenceFinal,
        List<PaymentReceipt> rawPayments,
        boolean paymentFinal
    ) {
        require(manifest.finalised()
            && manifest.id().equals("MAN-R1"),
            "EXPECTED_MANIFEST_NOT_FINAL");
        require(referenceFinal,
            "REFERENCE_SNAPSHOT_NOT_FINAL");
        require(paymentFinal,
            "PAYMENT_SNAPSHOT_NOT_FINAL");

        CanonicalOrders canonical=
            canonicalizeOrders(rawOrders);
        CanonicalPayments payments=
            canonicalizePayments(rawPayments);
        List<Order> observed=
            sortedCurrent(canonical.current());
        Set<SourceKey> expected=manifest.expected();
        require(expected.size()==16,
            "GOLDEN_EXPECTED_SCOPE_CHANGED");

        List<SourceKey> missing=new ArrayList<>();
        for (SourceKey key : expected) {
            if (!canonical.current().containsKey(key)) {
                missing.add(key);
            }
        }
        missing.sort(Comparator
            .comparing(SourceKey::tenant)
            .thenComparing(SourceKey::uid));
        for (Order o : observed) {
            require(expected.contains(o.sourceKey()),
                "UNEXPECTED_SOURCE_ID_IN_CANONICAL");
        }

        List<Evidence> evidence=new ArrayList<>();
        for (SourceKey key : missing) {
            evidence.add(witness(
                "E01-"+key.uid(),"R01",
                "EXPECTED_NOT_OBSERVED",key.tenant(),key.uid(),
                null,null,
                "MAN-R1/expected/"+key.uid(),
                "ORD-S1/no-current-entity",
                "MISSING_EXPECTED_SOURCE_UID","ABSENT"));
        }

        int customerPresent=0,amountPositive=0;
        int referenceMatch=0;
        long currentAmount=0;
        Map<String,List<Order>> businessGroups=new TreeMap<>();
        Map<String,Order> latestByTenant=new HashMap<>();

        for (Order o : observed) {
            currentAmount+=o.amount();
            String rawRef=receiptFor(canonical,o);
            String canonicalRef="ORD-S1/"+
                o.tenant()+"/"+o.uid()+"/v"+o.revision();

            if (o.customerId()==null) {
                evidence.add(witness(
                    "E02-"+o.uid(),"R02","RECORD_FIELD",
                    o.tenant(),o.uid(),rawRef,"/customer_id",
                    canonicalRef,"raw/"+rawRef,
                    "REQUIRED_CUSTOMER_NULL","NULL"));
            } else {
                customerPresent++;
                if (customerRef.contains(new CustomerKey(
                        o.tenant(),o.customerId()))) {
                    referenceMatch++;
                } else {
                    evidence.add(witness(
                        "E04-"+o.uid(),"R04",
                        "REFERENCE_LOOKUP",
                        o.tenant(),o.uid(),rawRef,
                        "/customer_id",canonicalRef,
                        "CUST-S1/"+o.tenant()+"/"+o.customerId(),
                        "CUSTOMER_REFERENCE_UNMATCHED",
                        o.customerId()));
                }
            }

            if (o.amount()>0) {
                amountPositive++;
            } else {
                evidence.add(witness(
                    "E03-"+o.uid(),"R03","RECORD_FIELD",
                    o.tenant(),o.uid(),rawRef,"/amount",
                    canonicalRef,"raw/"+rawRef,
                    "AMOUNT_NOT_POSITIVE",
                    Long.toString(o.amount())));
            }

            BusinessKey key=businessKey(o);
            String scopedKey=key.tenant()+"/"+
                key.canonicalOrderNo();
            businessGroups.computeIfAbsent(
                scopedKey,ignored->new ArrayList<>()).add(o);

            Order latest=latestByTenant.get(o.tenant());
            if (latest==null || o.eventTime().isAfter(
                    latest.eventTime())) {
                latestByTenant.put(o.tenant(),o);
            }
        }

        int duplicateGroups=0,affected=0,extra=0;
        for (Map.Entry<String,List<Order>> group :
                businessGroups.entrySet()) {
            List<Order> members=group.getValue();
            if (members.size()<=1) continue;
            members.sort(Comparator.comparing(Order::uid));
            duplicateGroups++;
            affected+=members.size();
            extra+=members.size()-1;
            String ids=members.stream().map(Order::uid)
                .reduce((a,b)->a+","+b).orElse("");
            String receipts=members.stream()
                .map(o->receiptFor(canonical,o))
                .reduce((a,b)->a+","+b).orElse("");
            String scopedKey=group.getKey();
            evidence.add(witness(
                "E05-"+scopedKey.replace('/','-'),
                "R05","BUSINESS_KEY_GROUP",
                members.get(0).tenant(),ids,null,"/order_no",
                "ORD-S1/group/"+scopedKey,
                "raw-members:"+receipts,
                "SCOPED_BUSINESS_KEY_COLLISION",
                "members="+members.size()));
        }

        // Fixture contract: exactly one canonical capture
        // per observed PAID order. Never join by order_no.
        Map<SourceKey,Payment> paymentsByOrder=new HashMap<>();
        for (Payment p : payments.current().values()) {
            SourceKey key=new SourceKey(
                p.tenant(),p.orderUid());
            require(paymentsByOrder.putIfAbsent(key,p)==null,
                "MULTIPLE_CAPTURE_UNDER_SINGLE_CAPTURE_CONTRACT");
            Order order=canonical.current().get(key);
            require(order!=null && order.state()==State.PAID,
                "PAYMENT_ORPHAN_OR_NON_PAID_ORDER");
        }

        int paidN=0,capturePresent=0,paidMatched=0;
        long paidOrderAmount=0,capturedAmount=0;
        for (Order o : observed) {
            if (o.state()!=State.PAID) continue;
            paidN++;
            paidOrderAmount+=o.amount();
            Payment p=paymentsByOrder.get(o.sourceKey());
            if (p!=null) {
                capturePresent++;
                capturedAmount+=p.capturedAmount();
            }
            if (p!=null && o.amount()==p.capturedAmount()
                && "VND".equals(p.currency())) {
                paidMatched++;
            } else if (p!=null) {
                String paymentReceipt=
                    payments.firstReceiptRef().get(p.key());
                evidence.add(witness(
                    "E07-"+o.uid(),"R07",
                    "CROSS_SOURCE_COMPARISON",
                    o.tenant(),o.uid(),
                    receiptFor(canonical,o),"/amount",
                    "ORD-S1/"+o.tenant()+"/"+
                        o.uid()+"/v"+o.revision(),
                    "PAY-S1/"+paymentReceipt+
                        "/captured_amount",
                    "PAID_CAPTURE_AMOUNT_MISMATCH",
                    "order="+o.amount()+
                        ",capture="+p.capturedAmount()));
            } else {
                evidence.add(witness(
                    "E06-"+o.uid(),"R06",
                    "EXPECTED_PAYMENT_NOT_OBSERVED",
                    o.tenant(),o.uid(),
                    receiptFor(canonical,o),"/status",
                    "ORD-S1/"+o.uid(),
                    "PAY-S1/no-capture",
                    "PAID_CAPTURE_MISSING","ABSENT"));
            }
        }

        Order latestX=latestByTenant.get("X");
        Order latestY=latestByTenant.get("Y");
        require(latestX!=null && latestY!=null,
            "FRESHNESS_SOURCE_MISSING");
        long ageX=Duration.between(
            latestX.eventTime(),AS_OF).toMinutes();
        long ageY=Duration.between(
            latestY.eventTime(),AS_OF).toMinutes();
        if (ageX>FRESHNESS_MAX.toMinutes()) {
            evidence.add(witness(
                "E08-X","R08","SOURCE_METRIC",
                "X",latestX.uid(),
                receiptFor(canonical,latestX),"/event_ts",
                "ORD-S1/latest-visible/X",
                "as_of="+AS_OF,
                "FRESHNESS_SLA_BREACH","age_minutes="+ageX));
        }
        if (ageY>FRESHNESS_MAX.toMinutes()) {
            evidence.add(witness(
                "E09-Y","R09","SOURCE_METRIC",
                "Y",latestY.uid(),
                receiptFor(canonical,latestY),"/event_ts",
                "ORD-S1/latest-visible/Y",
                "as_of="+AS_OF,
                "FRESHNESS_SLA_BREACH","age_minutes="+ageY));
        }
        evidence.sort(Comparator.comparing(Evidence::evidenceId));

        Measures m=new Measures(
            expected.size(),observed.size(),
            canonical.physicalN(),canonical.versionN(),
            canonical.retryN(),canonical.supersededN(),
            customerPresent,amountPositive,referenceMatch,
            businessGroups.size(),duplicateGroups,affected,extra,
            paidN,capturePresent,paidMatched,
            payments.physicalN(),payments.current().size(),
            payments.retryN(),
            currentAmount,canonical.rawAmount(),
            paidOrderAmount,capturedAmount,ageX,ageY);

        List<RuleCard> cards=new ArrayList<>();
        cards.add(card("R01",
            m.expectedN()==m.currentN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.currentN(),(long)m.expectedN(),null,
            m.expectedN()-m.currentN(),"expected_source_uid",
            "FULL_EXPECTED_SOURCE",evidence));
        cards.add(card("R02",
            m.customerPresentN()==m.currentN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.customerPresentN(),(long)m.currentN(),null,
            m.currentN()-m.customerPresentN(),
            "current_order","OBSERVED_CURRENT",evidence));
        cards.add(card("R03",
            m.amountPositiveN()==m.currentN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.amountPositiveN(),(long)m.currentN(),null,
            m.currentN()-m.amountPositiveN(),
            "current_order","OBSERVED_CURRENT",evidence));
        cards.add(card("R04",
            m.referenceMatchN()==m.customerPresentN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.referenceMatchN(),
            (long)m.customerPresentN(),null,
            m.customerPresentN()-m.referenceMatchN(),
            "non_null_customer","OBSERVED_CURRENT",evidence));
        cards.add(card("R05",
            m.duplicateGroupsN()==0
                ? Quality.PASS:Quality.DATA_FAIL,
            null,null,null,m.duplicateGroupsN(),
            "duplicate_key_group",
            "SCOPED_CURRENT_BUSINESS_KEYS",evidence));
        cards.add(card("R06",
            m.paidCapturePresentN()==m.paidOrderN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.paidCapturePresentN(),
            (long)m.paidOrderN(),null,
            m.paidOrderN()-m.paidCapturePresentN(),
            "paid_order","OBSERVED_CURRENT_PAID",evidence));
        cards.add(card("R07",
            m.paidAmountMatchN()==m.paidOrderN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.paidAmountMatchN(),
            (long)m.paidOrderN(),null,
            m.paidOrderN()-m.paidAmountMatchN(),
            "paid_order","OBSERVED_CURRENT_PAID",evidence));
        cards.add(card("R08",
            ageX<=FRESHNESS_MAX.toMinutes()
                ? Quality.PASS:Quality.DATA_FAIL,
            null,null,ageX,
            ageX>FRESHNESS_MAX.toMinutes()?1:0,
            "source_sla_breach","TENANT_X_VISIBLE",evidence));
        cards.add(card("R09",
            ageY<=FRESHNESS_MAX.toMinutes()
                ? Quality.PASS:Quality.DATA_FAIL,
            null,null,ageY,
            ageY>FRESHNESS_MAX.toMinutes()?1:0,
            "source_sla_breach","TENANT_Y_VISIBLE",evidence));
        cards.add(card("R10",Quality.PASS,
            (long)m.versionN(),(long)m.versionN(),null,0,
            "source_event_version",
            "VERIFIED_ORDER_RECEIPTS",evidence));
        cards.add(card("R11",Quality.PASS,
            (long)m.canonicalPaymentN(),
            (long)m.canonicalPaymentN(),null,0,
            "payment_capture",
            "VERIFIED_PAYMENT_RECEIPTS",evidence));

        boolean allPass=m.expectedN()==m.currentN()
            && cards.stream().allMatch(
                c->c.quality()==Quality.PASS);
        return new Report(
            "RPT-R1",m,List.copyOf(cards),
            List.copyOf(evidence),
            allPass?"RELEASE":"HOLD");
    }

    // Phần 8.5 kiểm golden result và evidence integrity.
```

### 8.5. Phần 4 — Kiểm chứng raw locators, golden oracle, JSON và negative tests

```java
    static void validateEvidence(
        Report report,Manifest manifest,
        List<OrderReceipt> rawOrders,
        Set<CustomerKey> customerRef,
        List<PaymentReceipt> paymentRaw
    ) {
        CanonicalOrders current=
            canonicalizeOrders(rawOrders);
        CanonicalPayments payments=
            canonicalizePayments(paymentRaw);
        Map<String,OrderReceipt> rawById=new HashMap<>();
        for (OrderReceipt r : rawOrders) {
            require(rawById.putIfAbsent(
                r.receiptId(),r)==null,
                "DUPLICATE_RAW_RECEIPT_ID");
        }
        Set<String> evidenceIds=new HashSet<>();
        for (Evidence e : report.evidence()) {
            require(evidenceIds.add(e.evidenceId()),
                "DUPLICATE_EVIDENCE_ID");
            SourceKey source=new SourceKey(
                e.tenant(),e.sourceUid());

            if (e.type().equals("EXPECTED_NOT_OBSERVED")) {
                require(manifest.expected().contains(source)
                    && !current.current().containsKey(source),
                    "EVIDENCE_MISSING_ID_NOT_PROVEN");
                require(e.rawReceiptId()==null
                    && e.fieldPath()==null,
                    "MISSING_ID_MUST_NOT_INVENT_RAW_PATH");
                continue;
            }

            if (e.type().equals("BUSINESS_KEY_GROUP")) {
                require(e.ruleId().equals("R05"),
                    "GROUP_WRONG_RULE");
                String[] memberUids=e.sourceUid().split(",");
                require(memberUids.length>=2,
                    "GROUP_MUST_HAVE_TWO_MEMBERS");
                BusinessKey common=null;
                List<String> linkedReceipts=new ArrayList<>();
                for (String uid : memberUids) {
                    SourceKey k=new SourceKey(e.tenant(),uid);
                    Order order=current.current().get(k);
                    require(order!=null,
                        "GROUP_MEMBER_UNRESOLVED");
                    BusinessKey key=businessKey(order);
                    require(common==null || common.equals(key),
                        "GROUP_MEMBERS_NOT_SAME_KEY");
                    common=key;
                    linkedReceipts.add(
                        current.currentReceiptRef().get(k));
                }
                require(
                    e.primaryRef().equals(
                        "ORD-S1/group/"+common.tenant()+"/"+
                        common.canonicalOrderNo()),
                    "GROUP_KEY_LOCATOR_MISMATCH");
                require(
                    e.secondaryRef().equals(
                        "raw-members:"+
                        String.join(",",linkedReceipts)),
                    "GROUP_RAW_MEMBER_REFS_MISMATCH");
                continue;
            }

            Order sourceOrder=current.current().get(source);
            require(sourceOrder!=null,
                "EVIDENCE_SOURCE_UID_NOT_IN_CURRENT");
            OrderReceipt raw=rawById.get(e.rawReceiptId());
            require(raw!=null,
                "EVIDENCE_RAW_RECEIPT_NOT_FOUND");
            require(raw.order().equals(sourceOrder),
                "EVIDENCE_RAW_UID_OR_REVISION_MISMATCH");
            require(current.currentReceiptRef().get(source)
                    .equals(e.rawReceiptId()),
                "EVIDENCE_NOT_CANONICAL_RECEIPT");

            switch (e.ruleId()) {
                case "R02" -> {
                    require(e.fieldPath().equals("/customer_id")
                        && sourceOrder.customerId()==null,
                        "CUSTOMER_EVIDENCE_FIELD_MISMATCH");
                }
                case "R03" -> {
                    require(e.fieldPath().equals("/amount")
                        && sourceOrder.amount()<=0
                        && e.observedValue().equals(
                            Long.toString(sourceOrder.amount())),
                        "AMOUNT_EVIDENCE_VALUE_MISMATCH");
                }
                case "R04" -> {
                    require(
                        e.fieldPath().equals("/customer_id")
                        && sourceOrder.customerId()!=null
                        && !customerRef.contains(new CustomerKey(
                            e.tenant(),sourceOrder.customerId())),
                        "REFERENCE_EVIDENCE_NOT_UNMATCHED");
                }
                case "R07" -> {
                    require(e.fieldPath().equals("/amount")
                        && sourceOrder.state()==State.PAID,
                        "PAYMENT_ORDER_LINK_WRONG");
                    Payment found=null;
                    String foundReceipt=null;
                    for (Payment p : payments.current().values()) {
                        if (p.tenant().equals(e.tenant())
                            && p.orderUid().equals(e.sourceUid())) {
                            found=p;
                            foundReceipt=
                                payments.firstReceiptRef()
                                    .get(p.key());
                        }
                    }
                    require(found!=null
                        && found.capturedAmount()
                            !=sourceOrder.amount(),
                        "PAYMENT_EVIDENCE_NO_DIFFERENCE");
                    require(e.secondaryRef().equals(
                        "PAY-S1/"+foundReceipt+
                            "/captured_amount"),
                        "PAYMENT_SECONDARY_REF_MISMATCH");
                }
                case "R08","R09" -> {
                    require(e.fieldPath().equals("/event_ts"),
                        "FRESHNESS_PATH_WRONG");
                    long age=Duration.between(
                        sourceOrder.eventTime(),AS_OF).toMinutes();
                    require(age>FRESHNESS_MAX.toMinutes(),
                        "FRESHNESS_WITNESS_NOT_STALE");
                }
                default -> throw new IllegalStateException(
                    "EVIDENCE_RULE_UNEXPECTED: "+e.ruleId());
            }
        }
        for (RuleCard card : report.cards()) {
            List<String> actual=new ArrayList<>();
            for (Evidence e : report.evidence()) {
                if (e.ruleId().equals(card.ruleId())) {
                    actual.add(e.evidenceId());
                }
            }
            actual.sort(Comparator.naturalOrder());
            require(actual.equals(card.evidenceIds()),
                "CARD_TO_EVIDENCE_MANIFEST_MISMATCH");
            if (card.quality()==Quality.DATA_FAIL) {
                require(!actual.isEmpty(),
                    "DATA_FAIL_WITHOUT_VERIFIED_EVIDENCE");
            } else {
                require(card.confirmedViolationN()==0
                        && actual.isEmpty(),
                    "PASS_WITH_VIOLATION_EVIDENCE");
            }
        }
    }

    static void goldenOracle(
        Report report,Manifest manifest,
        List<OrderReceipt> raw,
        Set<CustomerKey> customerRef,
        List<PaymentReceipt> payments
    ) {
        Measures m=report.measures();
        require(m.expectedN()==16
            && m.currentN()==14,
            "SOURCE_MANIFEST_16_CURRENT_14");
        require(m.orderPhysicalN()==17
            && m.versionN()==15
            && m.orderRetryN()==2
            && m.supersededN()==1,
            "ORDER_CANONICALIZATION_COUNTS");
        require(m.customerPresentN()==13
            && m.amountPositiveN()==13
            && m.referenceMatchN()==12,
            "CDE_NUMERATORS");
        require(m.distinctBusinessKeysN()==13
            && m.duplicateGroupsN()==1
            && m.affectedN()==2
            && m.extraN()==1,
            "BUSINESS_KEY_MEASURES");
        require(m.paidOrderN()==6
            && m.paidCapturePresentN()==6
            && m.paidAmountMatchN()==5
            && m.paymentPhysicalN()==7
            && m.canonicalPaymentN()==6
            && m.paymentRetryN()==1,
            "PAYMENT_METRICS");
        require(m.currentAmount()==2670
            && m.rawAmount()==3270
            && m.paidOrderAmount()==1240
            && m.capturedAmount()==1230,
            "MONEY_TOTALS_AND_DELTA");
        require(m.freshnessXminutes()==12
            && m.freshnessYminutes()==45,
            "SOURCE_FRESHNESS_AGES");
        require(report.cards().size()==11
            && report.evidence().size()==8,
            "REPORT_CARD_AND_EVIDENCE_TOTALS");
        require(report.publicationDecision().equals("HOLD"),
            "GATE_MUST_HOLD");

        List<String> expectedEvidence=List.of(
            "E01-Y07","E01-Y08","E02-X06","E03-Y03",
            "E04-Y05","E05-X-ORD-003","E07-Y05","E09-Y");
        List<String> actualEvidence=report.evidence().stream()
            .map(Evidence::evidenceId).toList();
        require(actualEvidence.equals(expectedEvidence),
            "EXACT_EVIDENCE_IDS_AND_ORDER");
        Map<String,Quality> expectedOutcomes=Map.ofEntries(
            Map.entry("R01",Quality.DATA_FAIL),
            Map.entry("R02",Quality.DATA_FAIL),
            Map.entry("R03",Quality.DATA_FAIL),
            Map.entry("R04",Quality.DATA_FAIL),
            Map.entry("R05",Quality.DATA_FAIL),
            Map.entry("R06",Quality.PASS),
            Map.entry("R07",Quality.DATA_FAIL),
            Map.entry("R08",Quality.PASS),
            Map.entry("R09",Quality.DATA_FAIL),
            Map.entry("R10",Quality.PASS),
            Map.entry("R11",Quality.PASS));
        int passed=0,failed=0;
        for (RuleCard c : report.cards()) {
            require(c.quality()==expectedOutcomes.get(c.ruleId()),
                "WRONG_RULE_OUTCOME: "+c.ruleId());
            if (c.quality()==Quality.PASS) passed++;
            else failed++;
        }
        require(passed==4 && failed==7,
            "FOUR_PASS_SEVEN_DATA_FAIL");
        validateEvidence(
            report,manifest,raw,customerRef,payments);
    }

    static String q(String value) {
        if (value==null) return "null";
        StringBuilder result=new StringBuilder("\"");
        for (int i=0;i<value.length();i++) {
            char c=value.charAt(i);
            switch (c) {
                case '"' -> result.append("\\\"");
                case '\\' -> result.append("\\\\");
                case '\n' -> result.append("\\n");
                case '\r' -> result.append("\\r");
                case '\t' -> result.append("\\t");
                default -> {
                    if (c<0x20) {
                        result.append(String.format(
                            Locale.ROOT,"\\u%04x",(int)c));
                    } else result.append(c);
                }
            }
        }
        return result.append('"').toString();
    }

    static String nullableLong(Long number) {
        return number==null?"null":number.toString();
    }

    static String reportJson(Report report) {
        Measures m=report.measures();
        StringBuilder json=new StringBuilder();
        json.append("{\"report_id\":")
            .append(q(report.reportId()))
            .append(",\"manifest_id\":\"MAN-R1\"")
            .append(",\"source_snapshot_id\":\"ORD-S1\"")
            .append(",\"reference_snapshot_id\":\"CUST-S1\"")
            .append(",\"payment_snapshot_id\":\"PAY-S1\"")
            .append(",\"as_of\":").append(q(AS_OF.toString()))
            .append(",\"expected_source_n\":")
            .append(m.expectedN())
            .append(",\"observed_current_n\":")
            .append(m.currentN())
            .append(",\"payment_delta\":")
            .append(m.paidOrderAmount()-m.capturedAmount())
            .append(",\"publication_decision\":")
            .append(q(report.publicationDecision()))
            .append(",\"rule_cards\":[");
        for (int i=0;i<report.cards().size();i++) {
            RuleCard c=report.cards().get(i);
            if (i>0) json.append(',');
            json.append("{\"rule_id\":")
                .append(q(c.ruleId()))
                .append(",\"quality\":")
                .append(q(c.quality().name()))
                .append(",\"numerator\":")
                .append(nullableLong(c.numerator()))
                .append(",\"denominator\":")
                .append(nullableLong(c.denominator()))
                .append(",\"metric_minutes\":")
                .append(nullableLong(c.metricMinutes()))
                .append(",\"confirmed_violation_n\":")
                .append(c.confirmedViolationN())
                .append(",\"violation_unit\":")
                .append(q(c.violationUnit()))
                .append(",\"scope\":")
                .append(q(c.scope()))
                .append(",\"evidence_ids\":[");
            for (int j=0;j<c.evidenceIds().size();j++) {
                if (j>0) json.append(',');
                json.append(q(c.evidenceIds().get(j)));
            }
            json.append("]}");
        }
        json.append("],\"evidence_manifest\":[");
        for (int i=0;i<report.evidence().size();i++) {
            Evidence e=report.evidence().get(i);
            if (i>0) json.append(',');
            json.append("{\"evidence_id\":")
                .append(q(e.evidenceId()))
                .append(",\"rule_id\":").append(q(e.ruleId()))
                .append(",\"type\":").append(q(e.type()))
                .append(",\"tenant\":").append(q(e.tenant()))
                .append(",\"source_uid\":")
                .append(q(e.sourceUid()))
                .append(",\"raw_receipt_id\":")
                .append(q(e.rawReceiptId()))
                .append(",\"field_path\":")
                .append(q(e.fieldPath()))
                .append(",\"primary_ref\":")
                .append(q(e.primaryRef()))
                .append(",\"secondary_ref\":")
                .append(q(e.secondaryRef()))
                .append(",\"reason_code\":")
                .append(q(e.reasonCode()))
                .append(",\"observed_value\":")
                .append(q(e.observedValue()))
                .append('}');
        }
        return json.append("]}").toString();
    }

    static void negativeTests(
        Report good,Manifest m,
        List<OrderReceipt> orders,
        Set<CustomerKey> reference,
        List<PaymentReceipt> payments
    ) {
        // 1) Same UID/version, different amount is NOT a retry.
        List<OrderReceipt> corrupt=new ArrayList<>(orders);
        corrupt.add(raw("r18",order(
            "X","X02",1,"ORD-002","C02",
            999,State.PAID,"09:05"),240));
        boolean caught=false;
        try {
            canonicalizeOrders(corrupt);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "SAME_VERSION_PAYLOAD_CONFLICT");
        }
        require(caught,"PAYLOAD_CONFLICT_NOT_REJECTED");

        // 2) A revision must not mutate the immutable key.
        corrupt=new ArrayList<>(orders);
        corrupt.add(raw("r19",order(
            "X","X05",3,"ORD-999","C05",
            90,State.NEW,"09:15"),240));
        caught=false;
        try {
            canonicalizeOrders(corrupt);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "IMMUTABLE_ORDER_KEY_CHANGED");
        }
        require(caught,"REKEY_WITHOUT_AUTHORITY_ACCEPTED");

        // 3) Same payment key but a different capture amount.
        List<PaymentReceipt> badPayments=
            new ArrayList<>(payments);
        badPayments.add(new PaymentReceipt(
            "p-r08",payment("Y","Y05","G-Y105",999)));
        caught=false;
        try {
            canonicalizePayments(badPayments);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "PAYMENT_KEY_PAYLOAD_CONFLICT");
        }
        require(caught,"PAYMENT_CONFLICT_NOT_REJECTED");

        // 4) Missing authoritative manifest cannot release.
        caught=false;
        try {
            buildReport(new Manifest(
                "MAN-R1",false,m.expected()),
                orders,reference,true,payments,true);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "EXPECTED_MANIFEST_NOT_FINAL");
        }
        require(caught,"UNFINAL_MANIFEST_ACCEPTED");

        // 5) A tampered raw locator must fail trace validation.
        List<Evidence> badEvidence=
            new ArrayList<>(good.evidence());
        for (int i=0;i<badEvidence.size();i++) {
            Evidence e=badEvidence.get(i);
            if (e.evidenceId().equals("E03-Y03")) {
                badEvidence.set(i,new Evidence(
                    e.evidenceId(),e.ruleId(),e.type(),
                    e.tenant(),e.sourceUid(),
                    "r13", // points to Y04, not Y03
                    e.fieldPath(),e.primaryRef(),e.secondaryRef(),
                    e.reasonCode(),e.observedValue()));
            }
        }
        Report tampered=new Report(
            good.reportId(),good.measures(),
            good.cards(),List.copyOf(badEvidence),
            good.publicationDecision());
        caught=false;
        try {
            validateEvidence(
                tampered,m,orders,reference,payments);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "EVIDENCE_RAW_UID_OR_REVISION_MISMATCH");
        }
        require(caught,"TAMPERED_EVIDENCE_NOT_REJECTED");
    }

    public static void main(String[] args) {
        Manifest manifest=manifest();
        List<OrderReceipt> orders=ordersFixture();
        List<PaymentReceipt> payments=paymentsFixture();
        Set<CustomerKey> reference=customerReference();
        Report report=buildReport(
            manifest,orders,reference,true,payments,true);
        goldenOracle(
            report,manifest,orders,reference,payments);
        negativeTests(
            report,manifest,orders,reference,payments);
        System.out.println(
            "REPORT=RPT-R1 expected=16 current=14"+
            " physical=17 versions=15 retries=2 superseded=1");
        System.out.println(
            "QUALITY cards=11 PASS=4 DATA_FAIL=7 evidence=8");
        System.out.println(
            "WITNESS Y07,Y08 X06 Y03 Y05 X03,X04 Y05 Y");
        System.out.println(
            "PAYMENT paid=1240 captured=1230 delta=10");
        System.out.println(
            "FRESHNESS X=12m PASS Y=45m FAIL");
        System.out.println("PUBLICATION=HOLD");
        System.out.println(
            "PASS: golden counts, witnesses, provenance,"+
            " negative conflict/tamper tests");
        System.out.println(reportJson(report));
    }
}
```

### 8.6. Chạy Java 17 và đọc đầu ra

Ghép **bốn phần Java `8.2–8.5** thành đúng một source file `TraceableDqReportDemo.java` rồi thực hiện trong một môi trường JDK17:

```text
javac TraceableDqReportDemo.java
java TraceableDqReportDemo
```

Các dòng tổng kết kỳ vọng (tính từ fixture và assertions, **chưa phải kết quả thực thi được chứng nhận**):

```text
REPORT=RPT-R1 expected=16 current=14 physical=17 versions=15 retries=2 superseded=1
QUALITY cards=11 PASS=4 DATA_FAIL=7 evidence=8
WITNESS Y07,Y08 X06 Y03 Y05 X03,X04 Y05 Y
PAYMENT paid=1240 captured=1230 delta=10
FRESHNESS X=12m PASS Y=45m FAIL
PUBLICATION=HOLD
PASS: golden counts, witnesses, provenance, negative conflict/tamper tests
```

Sau đó `reportJson` sẽ in **một JSON object** gồm report scope, cards và evidence manifest. Trong demo không có file xuất ra đĩa hay checksum thật; báo cáo production phải dùng **canonical serializer, access controls, transactional commits, digests và signature** theo quy trình `10`.

### 8.7. Hạn chế cần hiểu khi chuyển sang production

| Demo | Bản production phải bổ sung |
|---|---|
| `HashMap` trong một JVM | Durable event state, global key claims và atomic source revision fences. |
| Dữ liệu nguồn cố định | Kafka/CDC identity, offsets, transactional commit visibility, expected source manifests. |
| Revision integer | Authoritative source LSN/version, tombstone/retraction và time travel snapshots. |
| Final reference/payment là Boolean | Independent finality evidence, effective-time joins, retry/timeout error states. |
| Payment một capture/order | Partial captures, fees, refunds, FX/currency minor units và net settlements. |
| Money `long` integer VND giả | Explicit unit/overflow policy, decimal arithmetic khi domain yêu cầu. |
| JSON thủ công trong JDK | Production schema validation, tested canonical JSON serializer, signing pipeline. |
| Evidence stored as synthetic IDs | Restricted immutable blob refs, payload digests, lineage and retention policy. |
| Kết quả không có attempt logs | Expected evaluation registry, success/failure attempts, independent watchdog. |
| Report in-memory | Versioned durable report transaction, outbox, approval, access audit. |

Đừng nhầm **test fixture PASS** với bằng chứng production đã bảo đảm đúng rule/semantics cho mọi trường hợp thực. Mục tiêu demo là **dễ kiểm tra được đường đi của một kết luận**, từ metrics tới đúng raw receipt/snapshot và đúng business owner.

## 9. Xây bản báo cáo cho người quản lý, data steward và máy

### 9.1. Một report phải có phần điều hành và phần kiểm chứng

Người quản lý thường cần biết **có được phát hành không và tổn thất tiềm tàng là gì**; data steward cần **đúng UID/field và quyền sửa**; DQ engineer cần **rule version, commit, lineage và reproducibility**. Vì vậy một report có nhiều **views** nhưng chỉ có một **nguồn facts**.

Một cấu trúc đề nghị:

1. **Report header:** product, window, as-of, source/reference/payment snapshots, rule catalog, report format version và trạng thái.
2. **Executive summary:** release decision, số cards/pass/fail/unknown, rủi ro P0 và bên chịu trách nhiệm.
3. **Source/assessment coverage:** expected/current/assessed và missing IDs, không gộp số physical receipts.
4. **Dimension scorecard:** completeness, validity, uniqueness, consistency/reference, accuracy-supported reconciliation và timeliness.
5. **Top findings:** business impacts, source IDs (mask khi cần), số lượng và evidence links.
6. **Technical annex:** formulas, denominators, signed manifests, source snapshots, query/run IDs và warnings.
7. **Actions:** incident/correction owners, due dates, re-evaluation dependency và consumer notifications.
8. **History:** previous report revision, differences, approvals/waivers và audit events.

**Không phát hành chỉ một hình donut “92% quality”** khi một capture mismatch thuộc P0 và nguồn vẫn thiếu Y07/Y08. Các dimension có tác động rất khác nhau; score tùy ý cộng tỷ lệ vào một bình quân có thể che điều quan trọng nhất.

### 9.2. Executive summary của RPT-R1

**Report RPT-R1 — Synthetic order data, 09:00–10:00 UTC, as-of10:10**

| Điều hành | Thông tin |
|---|---|
| **Publication decision** | **HOLD** — không phát hành data product theo policy critical. |
| Manifest/source | MAN-R1 final; ORD-S1 current14/expected16. |
| Assessment | **11/11 report cards executed/committed**; 4 PASS trong scope và7 DATA_FAIL. |
| Critical proven data problems | Y07/Y08 missing, X06 customer NULL, Y03 amount0, Y05 customer C99 absent, X03/X04 duplicate key, Y05 capture diff10. |
| Timeliness | Tenant X age12m PASS; tenant Y age45m FAIL. |
| Evidence | **8 typed violation objects** có source/manifest/related locators. |
| Immediate action | Chốt source/tenant snapshot, mở data incidents, triage, HOLD finance/consumer release, theo dõi correction. |
| Lý do chưa release dù R06 PASS | R06 chỉ chứng minh capture presence của6 observed PAID orders; thiếu hai expected source UIDs có state chưa biết. |

Một báo cáo cấp điều hành nên diễn giải `7 DATA_FAIL cards` **không** là “7 records hỏng”: R01 có2 source IDs chưa đến, R05 là một group chứa2 members, R09 là một source SLA breach.

### 9.3. Dimension scorecard nhưng không bịa accuracy

| Dimension | Metric/độ bao phủ | Evidence | Kết luận |
|---|---|---|---|
| **Completeness (source)** | 14/16=87,5%. | MAN-R1 Y07,Y08 absent in ORD-S1. | FAIL. |
| **Completeness (field)** | 13/14≈92,86%. | X06 customer_id NULL. | FAIL. |
| **Completeness (payment presence)** | 6/6 observed PAID. | Sáu approved source UID→capture links. | PASS trong observed scope. |
| **Validity** | 13/14 positive amount. | Y03 amount0, source r12. | FAIL. |
| **Uniqueness** | 13 scoped business keys, 1 duplicate group. | X03/X04 same X/ORD-003. | FAIL. |
| **Consistency/reference** | 12/13 customer IDs match. | Y05 C99 absent from CUST-S1. | FAIL. |
| **Consistency/payments** | 5/6 PAID amounts match. | Y05 330 vs320. | FAIL. |
| **Accuracy** | Không đủ nguồn business truth để chọn amount nào đúng. | Mismatch hỗ trợ điều tra, chưa chứng minh bên nào sai. | **NOT_PROVEN_AS_SEPARATE_ACCURACY_CLAIM**. |
| **Timeliness** | X12m, Y45m, max30m. | X08/Y06 event_time + as-of. | X PASS, Y FAIL. |

**Accuracy không thể được thay bằng validity.** Y05 order amount330 và captured320 là **bất đồng được chứng minh**, nhưng quyết định sửa order hay capture cần finance/source authority, settlement state, fees/refunds/currency contract. Báo cáo không nên trình bày “độ chính xác 83,33%” nếu 5/6 thực chất là **agreement rate** giữa hai nguồn chưa được xác định nguồn chân lý.

### 9.4. Khoan sâu (drilldown) từ R07 theo đường truy vết

Một màn hình chi tiết R07 nên có:

```text
REPORT:    RPT-R1
EVALUATION RPT-R1/R07/PAY-S1/ORD-S1
OUTCOME:   DATA_FAIL
METRIC:    5/6 observed PAID amount matches (83.33%)
TARGET:    100%, zero tolerance
WITNESS:   E07-Y05

source_order:
  tenant:        Y
  source_uid:    Y05
  revision:      1
  raw_receipt:   r14
  field:         /amount
  value:         330
  snapshot:      ORD-S1

payment_capture:
  provider_id:   G-Y105
  payment_uid:   P-Y05
  raw_receipt:   p-r06
  field:         /captured_amount
  value:         320
  snapshot:      PAY-S1

comparison:
  currency:      VND (synthetic)
  difference:    +10
  assumption:    one full capture per PAID order
  reference:     approved order and settlement source snapshots

resolution:
  owner:         finance/payments + order domain
  action:        investigate source-of-truth and correct
  publication:   HOLD
```

**Nếu report chỉ chứa `source_uid=Y05` và `diff10`, chưa đủ để biết số320 từ đâu.** Phải chỉ ra capture identity/source snapshot/receipt, rule version và comparison assumptions. Trong production, raw value may be hidden behind restricted evidence ref.

### 9.5. Khoan sâu R01 — một bằng chứng “không có record”

```text
rule_id=R01
source_expected_count=16
source_observed_current_count=14
confirmed_missing_expected_uids=[Y07,Y08]
source_manifest=MAN-R1 FINAL
observed_snapshot=ORD-S1 FINAL
evidence_ids=[E01-Y07,E01-Y08]
field_path=NULL (not applicable: there is no raw event)
raw_receipt_ref=NULL (not an observed record)
reason=MISSING_EXPECTED_SOURCE_UID
```

Không dùng `/customer_id` hoặc `amount=NULL` cho Y07/Y08. Nếu report tự tạo phantom records để “hiển thị đủ dữ liệu”, nó đã biến **source completeness** thành **field completeness** mà không có evidence. Khi nguồn missing, absence phải gắn manifest entry và evidence rằng current snapshot đã được kiểm đủ.

### 9.6. Report card R05 uniqueness: một group không phải một record

```text
business_key = (tenant X, canonical order number ORD-003)
source_uid_members = [X03,X04]
member_receipts = [r03,r04]
member_count = 2
extra_occurrences = 1
affected_current_orders = 2
duplicate_group_count = 1
resolution_state = REVIEW_PENDING
```

Không tự chọn X04 vì amount210 lớn hơn X03 amount180. Không xóa X03 để làm nhóm biến mất: cần kiểm source-of-truth/approval và downstream payment links. Một report có evidence tốt còn chỉ rõ **ai có quyền quyết định cách sửa**.

### 9.7. Các dạng xuất bản nên cùng biểu diễn một truth

| Output | Độc giả | Những thứ không được mất |
|---|---|---|
| Dashboard | Operation managers | Report ID, release decision, actual/target, scope, last updated. |
| CSV/Excel extract | Data stewards | Typed fields, exact numerator/denominator, reason codes, evidence ID, unit. |
| JSON API | Automated consumers | Stable schema, typed outcome, machine-readable evidence manifest. |
| Incident ticket | On-call/owners | Specific affected source UIDs, root-cause hypothesis, source snapshots, next action. |
| Audit package | Auditors/reviewers | Immutable manifests, source/ref/attempt provenance, digests, approvals, version history. |

Không giả rằng export CSV/Excel là bằng chứng độc lập: nếu nó lấy từ một `quality_scores` table đã làm tròn và bỏ missing IDs, audit vẫn thiếu. Các views phải dùng cùng signed/versioned report facts.

### 9.8. Decision status phải rõ thời điểm

Ví dụ:

```text
2026-12-09 10:10  report RPT-R1 input as_of
2026-12-09 10:12  all eleven rule evaluations committed
2026-12-09 10:13  evidence integrity gate verified
2026-12-09 10:14  publication decision HOLD
2026-12-09 10:15  incident owners notified
later                 correction/backfill on new snapshot
```

Các mốc `10:12/10:13/10:14/10:15` trong ví dụ là **timeline giả lập để minh họa**, không phải timestamps thực tế đo được từ tool execution. Trong production, lưu actual event/attempt/commit/decision times, không tự điền sao cho đẹp.

## 10. Bảo quản bằng chứng, phát hành an toàn và so sánh report revisions

### 10.1. Quy trình commit report theo thứ tự

```mermaid
flowchart TD
    A["Expected run registry"]
    B["Check finality of inputs"]
    C["Execute + commit rule outcomes"]
    D["Write typed evidence blobs/refs"]
    E["Validate evidence locators and conservation"]
    F["Build deterministic report manifest"]
    G["Compute digests and sign approved envelope"]
    H["Commit report state + decision + outbox"]
    I["Publish dashboard/API/audit references"]
    J["HOLD, not a signed release report"]
    A --> B --> C --> D --> E
    E -->|"PASS"| F --> G --> H --> I
    B -->|"missing source/ref"| J
    C -->|"infra failure"| J
    E -->|"integrity mismatch"| J
```

**HOLD reports vẫn có thể được lưu và báo cho người phụ trách.** Cụm “not a signed release report” nghĩa là chưa đủ điều kiện ký chứng nhận **được phép phát hành dữ liệu**, không có nghĩa không được đóng dấu integrity lên một **incident report**. Tách **artifact integrity signature** khỏi **business release approval**.

### 10.2. Hai hình thức bất biến

1. **Input immutability:** source/reference/payment snapshots có version rõ và không bị overwrite mù; replay trên cùng input cho phép cùng result logic.
2. **Report/evidence immutability:** historical report R1 không được sửa số liệu sau khi source backfill; thay vào đó tạo report revision R2 và **link supersedes/corrects**.

Không thể bảo đảm truy vết bằng một `report_id` trỏ vào bảng current mà current luôn bị thay đổi theo CDC. Để audit R1, cần as-of snapshot/time-travel hoặc retained raw evidence/ref digests đủ thời hạn.

### 10.3. Report versioning và nguyên tắc “không viết đè lịch sử”

Ví dụ sau correction:

```text
RPT-R1:
  as_of=10:10, source_snapshot=ORD-S1
  missing=[Y07,Y08]
  Y05 capture diff=10
  publication=HOLD

RPT-R2:
  as_of=11:00, source_snapshot=ORD-S2
  expected manifest=MAN-R1 (same business window)
  Y07/Y08 backfilled with verified source commits
  payment Y05 corrected through authorized settlement
  new metrics/evidence computed on ORD-S2/PAY-S2
  historical RPT-R1 remains immutable
```

Không tự tuyên rằng RPT-R2 **RELEASE** chỉ vì hai vấn đề này đã sửa; RPT-R2 vẫn phải kiểm X06 NULL, Y03 amount0, X03/X04 duplicate key và Y source freshness theo as-of mới/contract mới. Mỗi một change có thể làm metric khác biến động, cần re-evaluate all affected rules.

### 10.4. Diff report theo ba cấp

| Cấp diff | Điều phải so | Ví dụ |
|---|---|---|
| **Input diff** | Source/ref/payment snapshots, expected manifest, schema/normalization/rule versions. | ORD-S1→ORD-S2, PAY-S1→PAY-S2. |
| **Metric diff** | Numerator/denominator, true measured values, unknown/coverage. | Source coverage14/16→16/16 khi Y07/Y08 thật sự đến. |
| **Evidence diff** | Added/resolved/new witnesses, source commit/approval lineage. | E01-Y07/Y08 có status resolved, không bị xóa khỏi lịch sử R1. |

Nếu chỉ so `source_coverage_rate` và thấy tăng, chưa biết đó là **đã backfill source** hay **manifest bị giảm expected count**. Phải so từng field input và reason. Một cải thiện “100%” do expected16→14 không phải cùng ý nghĩa với observed14→16.

### 10.5. Hash, signature và tính chống sửa giả

Đề xuất integrity workflow:

1. Viết raw source payload vào immutable/restricted storage, lưu content digest và source commit pointer.
2. Canonicalize theo source schema/encoding version đã phê duyệt.
3. Lưu evidence objects và deterministic IDs; mỗi object có digest của canonical bytes.
4. Xây ordered evidence manifest (sort by evidence ID), chứa mọi evidence ID/digest, counts và source scope.
5. Tính report digest từ canonical report bytes **không bao gồm signature đang được tạo**.
6. Sign một envelope chứa `report_digest,manifest_digest,scope,as_of,signer_id,algorithm_version`.
7. Lưu immutable signatures/keys metadata, verify trước khi publish/audit.
8. Khi data correction làm content khác, tạo new report/evidence manifests; không tái dùng signature cũ.

Không nhận định SHA-256 xác nhận business truth. Nó kiểm **tính toàn vẹn của bytes được ký**, phụ thuộc vào key custody/canonicalization/authority. Hash trên các nguồn chưa final vẫn có thể là hash chính xác của **một dataset không đầy đủ**.

### 10.6. Cảnh báo khi report và evidence lệch nhau

Các tình huống bắt buộc HOLD:

- Card R03 nói Y03 invalid nhưng raw link lại mở Y04.
- Report R05 nói duplicate group1 nhưng evidence group có3 source UIDs không khớp count/members.
- R01 nói missing2 nhưng evidence manifest chỉ có Y07.
- Report snapshot `ORD-S1` trong header nhưng evidence link tới `ORD-S2`.
- Reference CUST-S1 bị thay bằng CUST-S2 mà rule result không được versioned.
- Payment Y05 diff10 nhưng chứng cứ capture source/receipt không resolve.
- Rule card PASS nhưng dependent evaluator chưa hoàn thành, attempt thất bại hoặc source manifest không final.
- Artifact digest không đúng canonical bytes hoặc signature verification không hợp lệ.

**Một report có metrics đẹp nhưng evidence không kiểm được phải bị coi là báo cáo không đáng tin.** Có thể giữ incident draft để điều tra, nhưng không cho consumer sử dụng nó như chứng nhận chất lượng.

### 10.7. Privacy, access control và audit trail

Truy vết đúng không có nghĩa **phơi raw PII**. Các biện pháp:

- Mask/opaque identifiers trong dashboard, còn raw refs trong restricted evidence store.
- Tenant-level row policies và domain role-based approvals.
- Chỉ data steward/finance reviewer có quyền xem source customer/payment details tương ứng.
- Không đưa signed URL có token dài hạn vào chat/ticket ngoài quyền.
- Log report/evidence access nếu chính sách yêu cầu, gồm actor/purpose/time.
- Có retention/classification và secure deletion workflow cho raw sensitive content.
- Không giữ raw payload vô thời hạn chỉ vì một case đã resolved nếu privacy policy yêu cầu xóa.

Một bản audit có thể giữ `evidence_type,reason,source UID ref,metric,numerator,denominator,report_digest` theo quyền/pháp lý, còn sensitive values ở data vault có hạn và được kiểm soát.

### 10.8. Idempotent retries và lỗi hạ tầng

Một report builder có thể bị crash sau khi ghi evidence nhưng trước khi commit report:

```text
attempt1:
  evidence objects persisted
  report manifest transaction not committed
  worker crashes

attempt2:
  same evaluation key and snapshots
  checks evidence digests/identities
  safely reuse or verify idempotent writes
  commits report + outbox exactly once per report key
```

Không sinh hai incidents và nhân `DATA_FAIL` khi worker retry cùng source snapshots. Phân biệt **execution_attempt_n** với **distinct findings_n**, và đảm bảo **ACK broker sau durable commit**. Nếu nguồn thay đổi giữa attempts, **không** ghép report dùng source R1 với payment R2 rồi giữ report key cũ.

### 10.9. Nguyên tắc dual approval cho hành động rủi ro cao

Một owner ACK rằng đã đọc incident **không** chứng minh lỗi đã sửa. Với duplicate business keys hoặc payment mismatch P0, thường cần:

1. Data/finance owner cung cấp source-of-truth và bản sửa authorized.
2. Operations/DQ kiểm source commit/CDC revision, lineage và impacts.
3. Re-evaluate trên versioned snapshot và đối chiếu consumer data.
4. Nếu cần exception, approver có đúng authority, scope và expiry rõ.
5. Lưu `who,what,why,when,which report/evidence` để hậu kiểm.

Không để Java process chọn `MAX(amount)` của X03/X04 làm survivor hay tự sửa capture320→330 chỉ vì rule muốn đạt100%.

## 11. Giám sát và dashboard theo evidence coverage, không chỉ tỷ lệ lỗi

### 11.1. Hai hệ thống đo song song

**Data-quality health**:

```text
source presence: 14/16
required customer: 13/14
amount positive: 13/14
reference matched: 12/13
duplicate business key groups: 1
paid amount match: 5/6
freshness X/Y: 12/45 minutes
```

**Evaluator/reporting health**:

```text
expected evaluations: 11
executed + committed: 11
not_evaluated: 0
rule results with checked witness manifest: 11/11
report artifact integrity state: VERIFIED (hypothetical)
report publication decision: HOLD
source/evidence snapshot age and lineage availability
```

Chữ `VERIFIED` là trạng thái **mong muốn trong thiết kế**, không là bằng chứng cryptographic validation thật đã chạy trong bài. Bản triển khai thực cần test digests/links và lưu attempts.

### 11.2. SLIs với tử số/mẫu số rõ

| SLI | Công thức | Ý nghĩa |
|---|---|---|
| Source presence | 14 observed source identities /16 expected. | Độ đầy đủ nguồn **87,5%**. |
| Rule execution completion | 11 committed/11 expected evaluations. | **100%** kiểm tra đã trả kết quả; không có nghĩa dữ liệu tốt. |
| Proven quality verdict coverage | 11 PASS-or-FAIL/11 expected. | **100%** rule cards có verdict theo scope; R06 là observed PAID. |
| Evidence witness coverage | 8 valid typed witnesses/8 expected violation objects. | **100%** nếu identity/path/digest thực sự kiểm đạt. |
| Source raw lineage coverage | Confirmed error-source findings with correct receipt/source refs / applicable findings. | Tránh R03 link r13 sai. |
| Report freshness | `committed_at−evaluation_due_at` hoặc `now−last_verified_report_at`. | DQ reporting SLA, không phải source event freshness. |
| Payment reconciliation | 5 matching paid source UIDs/6 observed PAID. | **83,33%**, không là accuracy tuyệt đối. |
| Global release readiness | All required P0 verified PASS + full source manifests? | **Không đạt** trong golden. |

**Kết quả 11/11 execution completion không làm 7 DATA_FAIL biến mất.** Tương tự, source dữ liệu có thể rất sạch nhưng evaluator chưa chạy thì `0 reported violations` không thể gọi là quality PASS.

### 11.3. Alert routing theo loại evidence

| Reason | Owner đầu tiên | Việc cần làm |
|---|---|---|
| MISSING_EXPECTED_SOURCE_UID | Producer/ingest owner | Tìm Y07,Y08 theo source commit/partition manifest. |
| REQUIRED_CUSTOMER_NULL | Order domain/data steward | Xác minh X06, schema mapping và correction. |
| AMOUNT_NOT_POSITIVE | Order finance/domain | Điều tra Y03 amount0 và pricing/transaction rules. |
| CUSTOMER_REFERENCE_UNMATCHED | Customer/order domain | Y05 C99, reference snapshot/effective time. |
| SCOPED_BUSINESS_KEY_COLLISION | Order entity-resolution owner | X03/X04, nguồn truth, merge/reissue approvals. |
| PAID_CAPTURE_AMOUNT_MISMATCH | Finance/payments+order | Y05 330/320, settlement source authority. |
| FRESHNESS_SLA_BREACH | Producer SRE/ingest | Y latest09:25 vs as-of10:10; clock/queue/watermark. |
| EVIDENCE_INTEGRITY_FAILED | DQ platform/on-call | Kiểm report builder, source ref/digest và authorization. |
| NOT_EVALUATED_INFRA | DQ platform/DB operations | Retry/optimize evaluator, preserve attempts. |
| NOT_EVALUATED_DEPENDENCY | Upstream ref/payment owner | Chờ finality; không bịa business failures. |

Một parent report incident `RPT-R1 HOLD` có thể liên kết nhiều child cases mà vẫn giữ owner riêng. Dedupe theo `rule+source scope+business identity+snapshot` và root-cause signature; không tạo alert storm mỗi phút re-evaluate cùng snapshot.

### 11.4. Dashboard drilldown có ba chiều thời gian

Không chỉ có một cột `timestamp`. Cần:

```text
business_event_time
raw_receipt_time
source_commit_time
manifest_finalized_at
reference_snapshot_as_of
payment_settlement_as_of
evaluation_as_of
evaluation_attempt_started_at
evaluation_result_committed_at
report_artifact_committed_at
publication_decision_at
consumer_acknowledged_at
```

Ví dụ Y freshness45m là `evaluation_as_of−last_visible_event_time`, **không** tính bằng lúc người xem mở dashboard. R1 sau vài giờ vẫn phải hiển thị kết quả tại10:10 và trạng thái lịch sử, không chạy lại `NOW()` rồi thay nhãn R1 thành một tuổi khác.

### 11.5. Evidence access SLO và link rot

Một report có thể đúng lúc tạo nhưng **mất khả năng truy vết** sau khi storage lifecycle/xóa object không có kế hoạch. Nên đo:

- Tỷ lệ evidence refs resolve được theo retention SLA.
- Tỷ lệ digest matches trên sample/full audit checks.
- Số missing lineage hops từ rule→source.
- Số report/evidence references sai tenant hoặc sai snapshot.
- Tuổi oldest unresolved P0 finding và pending owner approvals.
- Tỷ lệ report revisions có correction lineage đầy đủ.

Nếu luật/privacy yêu cầu xóa raw blobs trước tuổi report, cần **policy có chủ đích**: evidence availability state thay đổi sang `RETAINED_METADATA_ONLY`, ghi rõ giới hạn kiểm toán còn lại. Đừng âm thầm giữ link trả404 nhưng dashboard vẫn ghi “evidence complete”.

## 12. Runbook thực hành: từ evidence đến sửa lỗi, replay và báo cáo R2

### 12.1. Quy trình triage chung

Khi `RPT-R1` được tạo với decision HOLD:

1. **Cố định ngữ cảnh:** `MAN-R1,ORD-S1,CUST-S1,PAY-S1,as_of10:10,ORDER_KEY_V1,DQ-RULES-V1`.
2. **Xác minh evidence integrity:** report manifest có11 cards/8 witnesses, các refs resolve và mỗi metric tương ứng witnesses.
3. **Phân loại proven data errors vs unknown/evaluation errors:** golden có bảy DATA_FAIL cards, không có evaluator outage.
4. **Rà source coverage trước:** Y07/Y08 missing; kiểm original producer manifest có authority.
5. **Tạo tickets theo owner:** data producer, order steward, customer master, finance/payments và source SRE.
6. **Bảo vệ downstream:** HOLD/quarantine các scopes bị ảnh hưởng, thông báo consumers đã nhận dữ liệu.
7. **Kiểm source-of-truth:** không tự sửa record chỉ dựa vào report.
8. **Áp approved correction/backfill/rekey** có source commit/version và actor audit.
9. **Re-evaluate mọi rule liên quan trên new snapshot**, giữ rule semantics/normalization version.
10. **Publish report R2 và diff**; đóng incidents chỉ khi data/evidence/gate/consumer reconciliation cùng đạt.

### 12.2. R01 — Y07/Y08 chỉ có trong manifest

```text
rule: SOURCE_PRESENCE
report: RPT-R1
manifest: MAN-R1 FINAL, expected Y01..Y08
observed: ORD-S1 Y01..Y06
missing: Y07,Y08
evidence: E01-Y07, E01-Y08
```

**Các bước:**

1. Kiểm producer manifest có xác nhận đúng window, source tenant và source commit cutoff không.
2. Tìm transaction IDs/CDC offsets cho Y07/Y08 ở source và broker; có thể producer chưa ghi, transport lag, parse reject hoặc source snapshot chưa áp commit.
3. Không dùng `r16/r17` retries để giả count đủ.
4. Nếu upstream thật chưa phát hành expected manifest final, phải đổi phân loại thành `NOT_EVALUATED_SOURCE_EXPECTED`, không tự kết luận missing.
5. Khi dữ liệu đến đúng UID sau10:10, tạo source snapshot R2, giữ received/committed times thật; không viết lại dữ liệu historical ORD-S1.
6. Kiểm mới customer, amount, key, payment, event-time của Y07/Y08; **không mặc định hợp lệ** khi presence được phục hồi.

**Dữ liệu hiện có chứng minh:** Y07/Y08 không có trong final current snapshot theo manifest; **không chứng minh** hai đơn có customer NULL hay amount0.

### 12.3. R02 — X06 customer NULL

Evidence `E02-X06` có:

```text
source order X06/v1
raw receipt r07
field path /customer_id
value NULL
expected customer_id NOT NULL under current contract
```

**Khắc phục:** đối chiếu source request/serializer, domain guest checkout contract, schema migration và order owner. Nếu guest order được phép, phải thay **rule applicability/business contract** có version và approvals; nếu nguồn sai, sửa customer ID bằng authoritative revision, giữ raw evidence và re-run. Không điền customer mặc định vô căn cứ rồi coi completeness/accuracy đã được sửa.

### 12.4. R03 — Y03 amount0

Evidence `E03-Y03` link `r12,/amount=0`:

- `amount>0` là **validity rule** đối với order header theo giả định.
- Kiểm source order status, zero-price promotion/gift/refund semantics của doanh nghiệp.
- Nếu free order thật sự hợp lệ, owner phải thay contract và rule version, không tự đổi SQL `>0` thành `>=0` chỉ để dashboard xanh.
- Nếu amount sai, áp correction có source version/commit, kiểm downstream payment/accounting.
- Sau khi sửa Y03 amount từ0 thành approved positive value, `current_amount_sum` cũng thay: phải phát báo cáo R2 mới.

Một source value positive mới chỉ làm **validity** đạt, chưa tự chứng minh **accuracy** so với bảng giá hay giao dịch.

### 12.5. R04 — Y05 customer C99 không match

Evidence `E04-Y05` phải có:

```text
source Y05/v1,receipt r14,/customer_id=C99
tenant Y,customer reference CUST-S1 FINAL
lookup key (Y,C99) → NOT_FOUND
```

Kiểm reference effective time, alias/merge, customer creation timing và access filtering. Nếu customer master snapshot chưa final hoặc lookup timeout, evidence `NOT_FOUND` không có giá trị; phân loại `NOT_EVALUATED_DEPENDENCY/INFRA`. Nếu source thật sự trỏ sai customer, cần owner sửa source ID hoặc approved customer mapping, sau đó re-evaluate `R04`. Không dùng record C99 từ tenant khác để cưỡng ép match.

### 12.6. R05 — X03 và X04 trùng số đơn

```text
scoped business key = (X,ORD-003)
member source UID X03,receipt r03,amount180,state NEW
member source UID X04,receipt r04,amount210,state PAID
```

**Hai source UIDs khác nhau** nên đây là business-key collision, **không** phải exact transport retry. R05 evidence phải giữ **cả hai member IDs**. Nếu source system định nghĩa một source order là authoritative, cần tài liệu order management + approval để reissue/merge/cancel/move payment references. Không chọn X04 vì PAID hoặc amount cao hơn, cũng không dùng `DISTINCT ON order_no` rồi làm evidence biến mất.

Nếu giải quyết X03/X04 gây thay đổi số lượng current orders hoặc PAID obligations, report R2 phải tính lại **mọi numerator/denominator** có thể bị ảnh hưởng, không chỉ `duplicate_groups`.

### 12.7. R07 — Y05 payment delta10

Evidence `E07-Y05`:

```text
ORD-S1/Y05/v1 raw r14:
  /amount = 330 VND synthetic

PAY-S1/P-Y05 provider G-Y105 raw p-r06:
  /captured_amount = 320 VND synthetic

difference order − captured = +10
capture presence = true
```

Kiểm provider settlement, money units, refunds, partial capture, fees, retries và order pricing revision. Trong fixture giả định **one full capture per PAID order**, nên mismatch được xác nhận; ở production, một full capture rule có thể sai nếu không xét net refunds/partial settlements. Finance phải xác định bên nào authoritative trước khi sửa, không tự động đổi320→330.

**Một payment retry** `p-r07` không được cộng thêm320 vào captured sum. Capture ID/key phải giữ scope provider+merchant để phân biệt retry và một capture độc lập.

### 12.8. R09 — visible source freshness của Y

`E09-Y` không đại diện cho một “đơn hàng Y06 sai dữ liệu”. Nó là **source SLA breach**:

```text
source tenant Y
latest visible valid source event: Y06,09:25
as_of=10:10
age=45 minutes
freshness contract max=30 minutes
```

Kiểm producer heartbeat, event-time clock, broker backlog, watermark và missing Y07/Y08. Một retry của Y05 đến09:xx không tự làm nguồn có event-time mới. Nếu late-arriving source event thật đã được producer commit trước cutoff nhưng consumer chưa nhìn thấy, căn nguyên có thể ở ingestion, trong khi **visible-data freshness** vẫn không đạt.

### 12.9. Incident do provenance sai dù quality calculation đúng

Giả sử R03 vẫn báo Y03 amount0, card đúng13/14, nhưng `E03-Y03` raw receipt link bị ghi `r13`:

1. Evidence resolver trả Y04, khác source UID Y03.
2. `validateEvidence` trong Java báo `EVIDENCE_RAW_UID_OR_REVISION_MISMATCH`.
3. Report integrity gate **HOLD**, cảnh báo DQ platform owner, không ký/phát hành như một report verified.
4. Kiểm bug mapping/source-ID key/snapshot trong serializer hoặc evidence index.
5. Rebuild evidence đúng version, ghi new artifact digest/revision và điều tra consumers đã tải bản cũ.

**Đây là một lỗi hệ thống báo cáo**, không chứng minh source Y03 hết sai. Cần giữ quality fact và trạng thái evidence integrity ở hai trục riêng.

### 12.10. Khi báo cáo không xuất hiện đúng hạn

Một scheduler outage có thể khiến không có `RPT-R1` hoặc thiếu `R07`:

```text
expected report/run registry says 11 required evaluations
only 10 committed rule outcomes
one missing R07 result
zero R07 findings in database
```

**Không** kết luận R07 PASS do findings count0. Watchdog độc lập anti-join expected evaluation→committed outcome, đọc attempt logs và dependencies. Nếu SQL timeout, phân loại `NOT_EVALUATED_INFRA`, violation count NULL; nếu payment snapshot chưa final, `NOT_EVALUATED_DEPENDENCY`. Global gate HOLD cho đến khi có required evidence hoặc exception hợp lệ.

### 12.11. Khung post-incident review

```text
report_id / evaluation_id / rule version
source/reference/payment snapshot bundle and as_of
manifest finality / expected source IDs
which exact evidence IDs were proven?
what failed: DATA, SOURCE_INCOMPLETE, INFRA or EVIDENCE?
who owned source-of-truth and approved correction?
which consumers were impacted and when?
was an incorrect/unsigned report ever published?
did replay use same or new snapshot?
how did totals and evidence change from R1 to R2?
were tenant isolation/privacy/access controls respected?
what canary/regression rule prevents recurrence?
```

Không đóng incident vì file report mới trông đẹp: cần **đủ dữ liệu, đúng rule, evidence resolve, decision có authority và downstream reconciliation**.

## 13. Những anti-patterns khiến báo cáo không còn giá trị chứng cứ

### 13.1. Chỉ xuất phần trăm, bỏ tử số và mẫu số

`87,5%` có thể là14/16 expected source IDs,7/8 sampled rows hoặc70/80 field values. Mất denominator đồng nghĩa không thể đánh giá scope, tác động hay compare windows. Luôn lưu integer counts và labels; chỉ làm tròn ở UI.

### 13.2. Dùng count physical receipts làm source completeness

17 raw receipts so với16 expected UIDs không phải106,25% completeness. Exact retries X02/Y05 và historical X05/v1 làm tăng raw count nhưng không thêm logical current source identities.

### 13.3. Không giữ source version và event-time cutoff

Một link `/orders/X05` trỏ tới current revision mới thay vì X05/v2 được dùng ở R1 sẽ tạo evidence drift. Lưu `source_snapshot_id,source_revision,commit_lsn,as_of` và retention.

### 13.4. Dùng `NULL` cho cả missing row và missing field

X06 có raw record nhưng `customer_id=NULL`. Y07/Y08 không có raw record, không thể chỉ path `/customer_id`. Phân biệt `RECORD_FIELD` và `EXPECTED_NOT_OBSERVED`, nếu không sẽ gán nhầm owner và false violations.

### 13.5. Đếm uniqueness theo một khóa thiếu tenant

X/ORD-001 và Y/ORD-001 không trùng theo domain. `GROUP BY order_no` không đủ. Cùng tên key nhưng namespace khác nhau phải có business contract.

### 13.6. Xóa duplicate members trước khi report

`Map.put(businessKey,order)` hoặc `DISTINCT ON order_no` có thể làm X03/X04 chỉ còn một row. DQ report không được làm mất evidence trước khi business owner resolution.

### 13.7. Coi retry là lỗi uniqueness

r16/r17 và p-r07 là **physical repeats** cùng identity/payload. Chúng cần idempotency metrics, không được nhân business events/captures và tạo false collision cases.

### 13.8. Coi X05/v1 và v2 là hai orders

X05/v2 amount90 supersede v1 amount70 theo source-authoritative revision. Nếu tính cả hai vào current, sums và duplicate metrics sai. Report cần version history nhưng current evaluation chỉ lấy effective revision.

### 13.9. Định vị JSON Pointer không phù hợp payload

`/customer_id` là field root của raw fixture, nhưng nếu ETL đổi schema thành `customer.id`, pointer cần mapping. Không dùng path canonical làm raw pointer khi transforms khác nhau; giữ `source_schema_version,canonical_schema_version,field_mapping`.

### 13.10. Kết luận accuracy từ amount>0 hoặc payment agreement

Y03 amount0 FAIL validity; một amount positive có thể vẫn sai giá. Y05 order330 vs capture320 chứng minh inconsistency, không tự chứng minh payment là giá trị sai. Accuracy cần source-of-truth context.

### 13.11. Đếm group evidence như số records lỗi

R05 có **1 evidence group** nhưng **2 affected current orders**; R01 có2 evidence cho2 expected IDs chưa có source payload; R09 một source-level breach. Cộng 8 evidence objects thành “8 bad order records” là sai grain.

### 13.12. Không xác nhận source manifest final

Một manifest provisional nói expected16 có thể thay đổi. Chạy anti-join vẫn ra Y07/Y08, nhưng chưa có quyền khẳng định nguồn cuối cùng thiếu nếu manifest chưa finalized. Ghi dependency/expected UNKNOWN và HOLD.

### 13.13. Dùng reference snapshot chưa final làm bằng chứng orphan

Customer C99 có thể chưa đến master vì CDC lag. Nếu `CUST-S1` không final, R04 phải NOT_EVALUATED_DEPENDENCY; không biến lookup timeout hoặc access-denied thành “C99 không tồn tại”.

### 13.14. Lấy `MAX(ingested_at)` làm freshness producer

Một retry cũ có thể tới gần as-of và làm ingestion age nhỏ. Rule ở case dùng `as_of−MAX(valid event_ts)`: X12m PASS, Y45m FAIL. Cần clock skew/time semantics.

### 13.15. Dùng payment raw sum làm settled amount

Payment physical7 có một retry P-Y05. Cộng thô làm captured amount1550 thay vì1230, sai320. Canonical provider key và payment settlement logic là điều kiện trước khi đối soát.

### 13.16. Đổi SQL/Python/Java rule semantics nhưng giữ version cũ

Nếu Java đổi `amount>0` thành `amount>=0`, Y03 amount0 sẽ PASS mà SQL R03 FAIL. Phải version predicate/normalization, chạy shared golden tests, lưu code/build hash. Không so metrics hai phiên bản như thể không đổi business logic.

### 13.17. Ký hash của bản báo cáo nhưng không kiểm evidence links

Một file có đúng SHA digest vẫn có thể chứa link sai r13 cho Y03. Hash đảm bảo bytes không đổi, không bảo đảm bytes **đúng source**. Evidence integrity validator phải đối chiếu locators/IDs/versions/values.

### 13.18. Lưu digest nhưng không ghi canonicalization/algorithm

Hash JSON phụ thuộc serialization. Nếu đổi thứ tự key/whitespace và không version encoding, hai artifacts tương đương logic có digest khác. Lưu `algorithm,serializer_version,canonicalization_version,signer_id`.

### 13.19. Coi `0 findings` khi rule không chạy là PASS

Một job timeout không xuất evidence rows. Không có evidence là chưa chứng minh rule đạt. Expected run registry, attempt ledger và independent watchdog ngăn false green.

### 13.20. Dùng report R2 ghi đè kết quả R1

Y07/Y08 backfill sau as-of không làm R1 tại10:10 tự động PASS. Ghi R2 với source snapshot/cutoff mới, giữ R1 và linked correction/diff.

### 13.21. Không kiểm group/member parity, chỉ kiểm tổng

Một detector có thể vẫn báo1 duplicate group nhưng gộp X/ORD-001 với Y/ORD-001 và bỏ X03/X04. Exact business-key/member oracle phải test `X/ORD-003[X03,X04]`.

### 13.22. Trộn payment/source/reference snapshots khác thời điểm

Rule R07 có thể đối soát Y05 order revision cũ với capture mới rồi kết luận sai lệch giả. Report phải chốt source/ref/payment snapshot bundle và effective-time contract.

### 13.23. Đưa raw customer/payment dữ liệu vào public report

Truy vết tốt không yêu cầu công bố PII. Hiển thị case ID/restricted evidence ref, chỉ có người được cấp quyền mới drilldown raw payload. Audit access/retention phải được duyệt.

### 13.24. Dùng một overall score để tự động release mọi trường hợp

Một P0 payment mismatch có thể bắt buộc HOLD dù10 rule khác PASS. Gate nên dựa severity, rule coverage, proven failures, unknown states và business authority; không chỉ một weighted average không giải thích được.

### 13.25. Mất liên kết giữa report và điều tra sau sửa

Một ticket “fixed” không có `report_id,evidence_id,source_commit,replay_run_id,new_evaluation_id` không chứng minh một lỗi cụ thể đã được sửa và ảnh hưởng consumers được xử lý. Lưu correction lineage và report R1→R2.

## 14. Bài thực hành

Các bài 1–9 dựa trên đúng **golden RPT-R1** tại `as_of=2026-12-09T10:10:00Z`, với `MAN-R1/ORD-S1/CUST-S1/PAY-S1` final. Những thay đổi trong câu hỏi ghi “biến thể” là **độc lập**; không được cộng dồn làm sai golden fixture. Bài 10 dành cho kiến trúc production nhiều nguồn. Mỗi lời giải phải nêu **grain, source locator, numerator/denominator, evidence type, rule outcome và release action** khi phù hợp.

### Bài 1 — Báo cáo và hợp đồng truy vết

1. Một report chỉ ghi `quality_score=92%` còn thiếu năm thông tin nào để có thể kiểm toán?
2. Phân biệt `report_id`, `evaluation_id`, `attempt_id` và `evidence_id`.
3. Một report có thể có `execution=SUCCEEDED` và `quality=DATA_FAIL` không? Cho ví dụ.
4. Nếu source manifest chưa final, có được báo R01 PASS không?
5. Vì sao `source_snapshot_id` và `as_of` không thể bỏ khỏi report?
6. Vì sao một receipt ID mới không đồng nghĩa một source order mới?
7. Điều gì chứng minh một PASS đối với uniqueness nếu không có violation evidence?
8. Một số money totals có thể dùng làm evidence về độ chính xác tuyệt đối không?
9. “Report complete” về mặt file và “data ready for publication” khác nhau ở đâu?
10. Một report có metric đúng nhưng raw field path sai có được ký release không?

### Bài 2 — Expected identities, receipts và source revisions

1. Liệt kê expected order UIDs mỗi tenant và tổng population.
2. Hai expected source UIDs nào không xuất hiện ở ORD-S1?
3. Đếm physical order receipts, event-version tuples, verified retries và superseded revisions.
4. X05/v1 và X05/v2 là một hay hai current source orders?
5. Current source identities của X và Y có bao nhiêu?
6. Tính source presence coverage toàn report, X và Y.
7. Vì sao raw order receipts17 không cho source coverage106,25%?
8. Tính current source order amount ở X, Y và toàn bộ.
9. Tính raw order receipt amount và giải thích chênh lệch với current.
10. Source Y07/Y08 missing nên evidence có raw field path hay manifest reference?

### Bài 3 — Rule cards và metrics chính xác

1. R02 CUSTOMER_REQUIRED tính numerator/denominator như thế nào?
2. R03 AMOUNT_POSITIVE có witness UID và raw receipt nào?
3. R04 CUSTOMER_REFERENCE tính trên population nào, vì sao X06 không nằm trong denominator?
4. R05 có bao nhiêu distinct scoped business keys, duplicate groups, extra occurrences và affected orders?
5. Tính ExtraOccurrenceRate, AffectedCurrentRate và DuplicateGroupShare.
6. R06 capture present và R07 paid amount match khác gì?
7. R08/R09 freshness dựa event timestamps và threshold nào?
8. Báo cáo có bao nhiêu PASS cards, DATA_FAIL cards và evidence objects?
9. Vì sao `8 evidence objects` không có nghĩa tám bản ghi nguồn lỗi?
10. Có thể kết luận “accuracy đạt83,33%” từ R07 không? Vì sao?

### Bài 4 — Evidence registry và locator correctness

1. `E02-X06` cần những locators nào từ report tới raw data?
2. `E01-Y07` có thể link `/customer_id=NULL` không? Giải thích.
3. `E05-X-ORD-003` là một group evidence hay hai record evidence? Member IDs nào?
4. Đường dẫn raw cho amount Y03 là gì? Raw receipt nào?
5. R07 Y05 muốn truy vết đủ cần hai source locators nào?
6. `JSON Pointer ""` và `"/"` khác gì?
7. Với field key `"a/b~c"`, JSON Pointer token phải escape thế nào?
8. Nếu ETL đổi schema, chỉ giữ canonical field path có đủ kiểm raw không?
9. Nếu report summary nói missing2 nhưng evidence chỉ còn E01-Y07, trạng thái integrity?
10. Nếu E03-Y03 trỏ nhầm r13, nên xử lý thế nào dù metric vẫn13/14?

### Bài 5 — PostgreSQL và query audit

1. Vì sao `expected_orders` phải dựa trên tenant manifest, không dựa observed rows?
2. Vì sao query cần `identity_profiles` trước khi `DISTINCT ON` source versions?
3. Nếu chọn X05/v1 làm current, metrics nào bị sai dù current count giữ14?
4. `LEFT JOIN expected→current` giúp giữ missing identities nào?
5. Nếu `GROUP BY order_no` bỏ tenant, false duplicates nào có thể xảy ra?
6. Nếu lấy `SELECT DISTINCT ON(tenant,order_no)` trước khi tính R05, lỗi nào bị che?
7. Payment query tại sao phải canonicalize `G-Y105` retry?
8. `COUNT(DISTINCT ROW(...))` trong fixture phát hiện gì và chưa chứng minh gì?
9. SQLSTATE57014 timeout có thể tự xuất một row DATA_FAIL từ cùng statement bị hủy không?
10. Một query trả đúng tổng nhưng wrong witness member IDs có đạt oracle không?

### Bài 6 — Java report builder và negative tests

1. Vì sao tách `SourceKey`, `VersionKey`, `BusinessKey` và `PaymentKey`?
2. `canonicalizeOrders` phát hiện cùng UID/revision có payload khác bằng cách nào?
3. `buildReport` dùng expected manifest độc lập ra sao để tìm Y07/Y08?
4. Hàm nào ngăn Java phát hành card DATA_FAIL mà không có witness?
5. Vì sao report cards chỉ được tạo sau khi evidence được thu thập?
6. Nếu source X05/v3 đổi ORD-005 sang ORD-999, expect exception nào?
7. Nếu payment `G-Y105` khác captured amount nhưng cùng payment ID, expect gì?
8. Một tampered evidence E03-Y03 đổi raw receipt r12→r13 sẽ bị bắt ở đâu?
9. Vì sao Java dùng `AS_OF` cố định thay vì `Instant.now()`?
10. JSON serialization cần chính sách gì trước khi dùng digest/signature trong production?

### Bài 7 — Control plane, fail-closed và report integrity

1. `11/11 committed rule cards` có nghĩa data product PASS không?
2. Nếu evaluator R07 không chạy, bảng findings có0 rows thì nên phân loại ra sao?
3. Phân biệt `PARTIAL_UNPROVEN` với `NOT_EVALUATED_INFRA`.
4. Manifest thiếu `PAY-S1 FINAL`, có được so missing captures thành mismatch0 không?
5. Báo cáo có `R06 PASS 6/6` trong observed scope nhưng source thiếu2 IDs: global release?
6. Một report artifact có SHA-256 digest đúng, có đủ chứng minh business truth không?
7. Phân biệt integrity signature với business release approval.
8. Nếu có lỗi truy vết mà không có data-quality violation mới, gate nào nên block?
9. Khi report build crash sau khi lưu evidence nhưng trước commit, retry ra sao?
10. Làm thế nào phát hiện một expected evaluation hoàn toàn không tạo attempt?

### Bài 8 — Privacy, retention và report R1/R2

1. Tại sao evidence refs thường không nên là public raw URLs?
2. Phân biệt raw payload digest, canonical entity digest và report digest.
3. Vì sao cần canonical serialization trước khi so SHA-256?
4. Lý do nào khiến một report signed vẫn có thể thiếu customer source truth?
5. R2 backfill Y07/Y08, source coverage có thể đổi thành bao nhiêu?
6. Nếu chỉ sửa Y07/Y08, RPT-R2 có tự chuyển RELEASE không?
7. R1 có được viết lại source coverage100% sau khi backfill không?
8. Nếu chỉ giảm expected manifest từ16→14, có thể diễn giải “quality đã tốt lên” như backfill không?
9. Nếu retention xóa raw evidence theo policy, report nên công bố giới hạn truy vết thế nào?
10. Những sự kiện audit nào cần lưu cho một exception P0 có thời hạn?

### Bài 9 — Incident response và báo cáo điều hành

1. Với R01 missing Y07/Y08, owner nào điều tra trước và cần chứng cứ nào?
2. X06 customer NULL nên phân công ai, và phải tránh cách “sửa” gì?
3. Y03 amount0 có thể chỉ cần đổi predicate `amount>=0` không?
4. Y05 C99 mismatch có thể vì reference snapshot chưa final? Khi đó phân loại gì?
5. X03/X04 collision: vì sao không chọn MAX(amount) làm survivor?
6. Y05 payment mismatch+10 có chứng minh gateway sai không?
7. Tenant Y freshness45m, source Y07/Y08 missing, có nên gộp thành một “record bad” không?
8. Một dashboard có 4 PASS cards và7 DATA_FAIL cards nên trình bày overall decision ra sao?
9. Khi một alert lặp lại trên cùng snapshot, có nên tạo nhiều distinct findings không?
10. Incident closure cần điều kiện gì ngoài việc on-call ACK?

### Bài 10 — Thiết kế hệ thống báo cáo chất lượng có chứng cứ ở production

Một data platform có API orders, Kafka/CDC revisions, nhiều tenants, customer master, payment gateway đa currency, refunds/partial captures, dữ liệu nhạy cảm và data products xuất theo giờ. Hãy:

1. Thiết kế immutable **report/evaluation/attempt/finding IDs** và scope.
2. Định nghĩa **expected source manifest**, snapshot finality, source offsets/LSNs.
3. Thiết kế data model **rule results + typed evidence catalog + lineage DAG**.
4. Đề xuất **11 rule cards** phủ sáu chiều DQ với target, numerator/denominator và violation unit.
5. Viết SQL outline cho source expected-vs-observed, canonical current events và exact group members.
6. Thiết kế Java report builder typed outcomes, evidence integrity validator và negative tests.
7. Thiết kế privacy/access/retention, signed manifests và canonical serialization.
8. Định nghĩa release gates khi DATA_FAIL, PARTIAL, NOT_EVALUATED, EVIDENCE_INTEGRITY_FAILED.
9. Xây report diff R1→R2, replay, incident/audit lineage và consumer reconciliation.
10. Đề xuất SLI/SLO, shadow rollout, stop/rollback triggers và 20+ audit fields.

### 14.11. Gợi ý chấm điểm tổng100

| Tiêu chí | Trọng số | Đạt tối đa khi |
|---|---:|---|
| Source/report scope và đúng grain | **15** | Phân biệt 17 receipts,15 versions,14 current,16 expected. |
| Rule/metric contracts | **20** | Exact numerator/denominator, scope, unit, target, outcome. |
| Evidence witnesses và locators | **25** | 8 evidence IDs đúng nguồn, raw/reference/payment paths, kiểm links. |
| SQL/Java correctness và oracle | **15** | Exact member IDs, sums, conflicts, negative tamper test. |
| Governance, privacy và integrity | **15** | Versioned report, access, canonical digest/signature, approval. |
| Runbook và report history | **10** | HOLD/owner/correction/R1→R2/consumer reconciliation. |
| **Tổng** | **100** | Báo cáo tái tạo được, chứng cứ giải thích được và phát hành an toàn. |

Người học nên giải **không nhìn đáp án mục15** trước; một tổng count đúng nhưng locator sai hoặc đổi denominator bị coi là lỗi correctness nghiêm trọng, đặc biệt trong yêu cầu evidence truy vết.

## 15. Đáp án và lời giải có đối chiếu

### 15.1. Bài 1 — Hợp đồng báo cáo và tính có thể kiểm toán

1. Một `92%` tối thiểu thiếu: **population/grain**, **numerator/denominator**, **rule/threshold/version**, **input manifests/snapshots/as-of**, **witness/lineage refs** và **owner/release decision**. Có thể chọn năm trong các nhóm này, nhưng càng đầy đủ càng giải thích được report.
2. `report_id` định danh bản báo cáo tổng hợp; `evaluation_id` định danh một rule đánh giá trên immutable inputs; `attempt_id` là một lần chạy/retry của evaluation; `evidence_id` là một witness/derived source finding gắn evaluation. Một report có11 evaluations, mỗi evaluation có thể có nhiều attempts và0–n evidence objects.
3. **Có.** R03 SQL/Java chạy thành công và tìm Y03 amount0; `execution=SUCCEEDED,quality=DATA_FAIL`. Một data failure đúng là evidence về rule, không phải sự cố JVM/SQL.
4. **Không.** Manifest chưa final làm expected population chưa đáng tin; R01 `NOT_EVALUATED_SOURCE_EXPECTED` hoặc `PARTIAL_UNPROVEN` tùy readiness policy, và gate HOLD. Không tự lấy observed=expected.
5. `ORD-S1` xác định data contents/versions; `as_of10:10` xác định thời điểm kết luận và source freshness. Nếu chỉ dùng current mutable tables hoặc `NOW()`, R1 sau backfill có thể đổi nội dung dù report ID không đổi.
6. Retry có physical receipt mới nhưng cùng source UID/version/payload. X02 r02/r16 vẫn một current order; không tăng business count hoặc duplicate group.
7. PASS uniqueness cần **full applicable current population**, proof of canonicalization/identity and source manifest completeness, exact grouping theo scoped business key, verified zero collisions và committed rule result. Empty findings table từ job chưa chạy **không** là proof.
8. Không phải **accuracy tuyệt đối**. Current total2670 và raw3270 đúng theo fixture, nhưng raw không là doanh thu; paid amount1240/captured1230 có discrepancy10. Source-of-truth và business accounting contract vẫn cần.
9. File report có thể được tạo dù rule timeout hoặc source thiếu. `REPORT_GENERATED` chỉ là artifact state; `RELEASE` yêu cầu full critical rules, evidence integrity, snapshots và approved policy.
10. **Không.** Một card R03 đúng13/14 nhưng raw ref sai khiến evidence integrity failed; sửa locator, tạo artifact revision và kiểm audit before signing as release evidence.

### 15.2. Bài 2 — Nguồn, retries, revisions và sums

```text
expected X: X01..X08 (8)
expected Y: Y01..Y08 (8)
expected total: 16
current X: X01..X08 (8)
current Y: Y01..Y06 (6)
current total: 14
missing: Y07,Y08
physical order receipts: 17
distinct event/version rows: 15
verified exact retries: r16(X02),r17(Y05) = 2
superseded revision: X05/v1 = 1
current X05 revision: v2,amount90
```

\[
\begin{aligned}
\mathrm{CoverageAll}&=14/16=\boxed{87{,}5\%},\\
\mathrm{CoverageX}&=8/8=\boxed{100\%},\\
\mathrm{CoverageY}&=6/8=\boxed{75\%}.
\end{aligned}
\]

Không dùng17/16 vì 17 là physical receipts (gồm retries và historical source revision), còn16 là expected **logical source order UIDs**. Đó là hai populations khác nhau.

Tổng tiền:

\[
\begin{aligned}
\mathrm{CurrentX}&=\boxed{1250},\\
\mathrm{CurrentY}&=\boxed{1420},\\
\mathrm{CurrentAll}&=\boxed{2670},\\
\mathrm{RawOrderReceiptSum}&=2670+70+200+330=\boxed{3270},\\
\mathrm{Raw−Current}&=\boxed{600}.
\end{aligned}
\]

Chênh lệch600 gồm historical X05/v1 amount70 + retry X02 amount200 + retry Y05 amount330. **Không** coi600 là duplicate business value của X03/X04. 

Y07/Y08 **không có raw JSON paths**; evidence `E01-Y07/E01-Y08` link **MAN-R1 expected UID entries** và xác minh absence trên `ORD-S1`. Ghi `raw_receipt_ref=NULL,field_path=NULL` theo nghĩa **not applicable**, không phải missing `customer_id`.

### 15.3. Bài 3 — Metrics và từng evidence unit

1. R02 `customer_required=13/14≈92,86%`; witness `X06/v1,r07,/customer_id=NULL`.
2. R03 `amount_positive=13/14≈92,86%`; witness `Y03/v1,r12,/amount=0`.
3. R04 trong13 non-null customer IDs có12 matches, `reference_match=12/13≈92,31%`; Y05/C99 absent. X06 không có customer ID để lookup và là lỗi R02, không được gộp vào denominator non-null của R04.
4. R05 `distinct scoped keys=13` trên14 current orders; một duplicate group `X/ORD-003`, members X03/X04, **1 extra,2 affected**.
5. `ExtraOccurrenceRate=1/14≈7,14%`; `AffectedCurrentRate=2/14≈14,29%`; `DuplicateGroupShare=1/13≈7,69%`. Ba tỷ lệ khác nhau, không thay nhau.
6. R06 đo **presence** sáu captures cho sáu observed PAID orders, `6/6 PASS`. R07 đo **equality of amounts under one-full-capture contract**, `5/6≈83,33% FAIL` vì Y05 order330 vs capture320.
7. X latest X08 09:58 và Y latest Y06 09:25; as-of10:10 ⇒ X**12m PASS**, Y**45m FAIL** với max30m.
8. **11 cards: 4 PASS scope,7 DATA_FAIL,8 violation evidence objects**. PASS R06,R08,R10,R11; FAIL R01,R02,R03,R04,R05,R07,R09.
9. R01 có **2 missing manifest identities** (không có raw source rows), R05 có **một group evidence cho hai members**, R09 có **một source-level SLA breach**. Không cộng8 thành “8 bad orders”; Y05 còn là một source order được nêu ở **hai rules**.
10. Không. `5/6` là **payment amount agreement/consistency** trong giả định full capture, chưa chứng minh amount nào đúng theo business truth khi hai nguồn khác nhau.

### 15.4. Bài 4 — Raw locators, field path và chứng cứ

1. `E02-X06` cần `report/evaluation RPT-R1/R02`, current source X06/v1/ORD-S1, raw receipt `r07`, JSON Pointer `/customer_id`, observed NULL, reason `REQUIRED_CUSTOMER_NULL`, rule version/as-of. Một raw ref chỉ là locator, còn phải kiểm content và snapshot.
2. **Không.** Y07 không có source row. Evidence phải là `MAN-R1/expected/Y07` cộng `ORD-S1/no-current-entity`; field path và raw receipt không áp dụng. Gán `/customer_id=NULL` là bịa field value.
3. `E05-X-ORD-003` là **một BUSINESS_KEY_GROUP evidence**, member UIDs X03,X04, source receipts r03,r04, same tenant X/ORD-003. Trong summary count group1 nhưng affected2.
4. Y03 raw receipt **r12**, raw field path **`/amount`**, observed value0, canonical source Y03/v1.
5. Y05 source order `ORD-S1/Y05/v1,r14,/amount=330` và payment capture `PAY-S1/P-Y05,p-r06,/captured_amount=320`, plus key provider G-Y105, currency/cutoff/as-of, so report can recompute diff10.
6. JSON Pointer `""` là **document root**; `"/"` trỏ vào một property có **tên rỗng**. Không tương đương.
7. Field key `a/b~c` phải escape `/→~1`, `~→~0`; pointer **`/a~1b~0c`**.
8. Không. Nếu raw schema khác canonical, cần **raw path, canonical path và transformation/path mapping version** để source pointer resolve đúng payload.
9. **EVIDENCE_INTEGRITY_FAILED/HOLD**: R01 missing_n2 nhưng chỉ một evidence, thiếu link Y08. Phải reconcile trước khi xuất verified report.
10. `E03-Y03` trỏ r13 thực ra raw Y04, khác source UID. Dù metric13/14 đúng, evidence validator phải reject, mở platform-reporting incident, sửa/rebuild manifest và không ký release report có locator sai.

### 15.5. Bài 5 — SQL audit và source lineage

1. `expected_orders` từ `MAN-R1` độc lập; nếu dựng từ observed, Y07/Y08 biến mất khỏi target population và sẽ tạo false completeness.
2. `identity_profiles` kiểm same `tenant+source_uid+revision` receipts có payload tương đương; nếu có conflict, không được `DISTINCT ON` chọn một bản bất kỳ rồi chấm như nguồn đáng tin.
3. X05/v1 amount70 thay vì v2 amount90 khiến current amount giảm20: `2670→2650`, raw vẫn3270. Current count14 và source presence14/16 có thể giữ nguyên, nên phải test **revision authority + current sum**.
4. `LEFT JOIN expected_orders→current_orders` giữ Y07/Y08 với current NULL; `INNER JOIN` sẽ bỏ chúng.
5. Group chỉ `order_no` có thể gộp giả `X/ORD-001` và `Y/ORD-001`, cùng các order numbers khác xuất hiện ở cả tenants. Scoped BusinessKey cần tenant.
6. `DISTINCT ON(tenant,order_no)` bỏ một member X03/X04, khiến R05 không thấy collision hoặc mất evidence.
7. Payment `G-Y105` được giao hai physical receipts p-r06/p-r07 nhưng là **một capture**; nếu cộng raw thì captured amount tăng320 giả, làm reconciliation sai.
8. `COUNT(DISTINCT ROW(order_no,customer_id,amount,status,event_ts))` hỗ trợ phát hiện typed payload variants của same source/version trong fixture; chưa chứng minh raw bytes/unknown fields/schema/hash và source authority tương đương. Production cần content digests/source commit metadata và policy.
9. **Không.** Statement timeout không commit result SQL; control-plane bắt `SQLSTATE57014`, ghi attempt failure bền và kết luận `NOT_EVALUATED_INFRA`, không bịa một data violation.
10. **Không.** Exact member ID oracle là một phần correctness; một implementation có thể báo1 group nhưng ghép nhầm cross-tenant và bỏ X03/X04, làm evidence sai.

### 15.6. Bài 6 — Java report builder và negative tests

1. `SourceKey` định danh một logical source order; `VersionKey` định danh source revision để collapse exact retries; `BusinessKey` là khóa doanh nghiệp có tenant scope; `PaymentKey` gồm provider+merchant+payment ID. Mỗi loại có **grain/equality semantics riêng**.
2. `canonicalizeOrders` nhóm bằng `VersionKey`, kiểm `prior.order().equals(order)`; nếu cùng UID/revision nhưng payload amount/status/customer khác, nó ném **SAME_VERSION_PAYLOAD_CONFLICT**. Chỉ verified identical payload mới là retry.
3. `buildReport` nhận `Manifest(MAN-R1,finalised=true,expected set16)` độc lập với Map current14; loop expected keys không có trong current tạo E01-Y07/E01-Y08. Không tự tạo manifest từ `current.keySet()`.
4. `card(...)` bắt `PASS` khi failures không bằng0, còn `validateEvidence` chặn `DATA_FAIL_WITHOUT_VERIFIED_EVIDENCE` và kiểm exact card→evidence manifest. Cần both contract và locator checks.
5. Tạo witness trước giúp `evidence_ids` của card xuất phát từ chính dữ liệu đã được xác minh; nếu tạo count trước rồi gắn evidence tùy tiện, có thể phát sinh evidence missing/duplicate/wrong member.
6. X05/v3 đổi `ORD-005→ORD-999` sẽ bị **IMMUTABLE_ORDER_KEY_CHANGED**; cần authorized rekey workflow nếu business thật cho phép đổi.
7. Cùng payment provider+merchant+ID `G-Y105` nhưng khác amount sẽ ném **PAYMENT_KEY_PAYLOAD_CONFLICT**, không tự chọn bản đến trước.
8. `validateEvidence` resolve raw receipt qua `rawById` rồi so `raw.order().equals(sourceOrder)` và current receipt ref. `r13` chứa Y04, không phải Y03 ⇒ **EVIDENCE_RAW_UID_OR_REVISION_MISMATCH**.
9. `AS_OF` cố định giúp replay/fixture deterministic (X12m,Y45m), không thay theo thời gian người chạy. Production truyền as-of được khóa trong evaluation key.
10. Cần deterministic order of cards/evidence, canonical JSON formatting/encoding/version, correct escaping/number/time formats, schema validation, stable digests và signed envelope riêng; raw serialization ngẫu nhiên không thích hợp làm audit digest.

### 15.7. Bài 7 — Control plane và integrity gates

1. **Không.** 11/11 committed chỉ chứng minh rule execution/result coverage, vẫn có **7 DATA_FAIL cards**. Platform khỏe có thể báo dữ liệu rất xấu.
2. Zero findings của R07 khi evaluator chưa chạy không phải PASS. Watchdog phải anti-join expected evaluations với committed results/attempts và trả `NOT_EVALUATED_JOB_MISSING/INFRA` tùy nguyên nhân; gate HOLD.
3. `PARTIAL_UNPROVEN`: evaluator chạy được nhưng source/applicable scope chưa đủ để chứng minh PASS (ví dụ không thấy lỗi trong Y01..Y06 khi Y07/Y08 missing). `NOT_EVALUATED_INFRA`: rule không hoàn thành trustworthy execution do timeout/OOM/DB outage; violation count chưa biết.
4. **Không.** Payment source snapshot chưa FINAL ⇒ `NOT_EVALUATED_DEPENDENCY/HOLD`. Unknown capture không phải0 hay missing authorized payment.
5. Global gate **HOLD**. R06 chỉ PASS ở six observed PAID orders, không chứng minh trạng thái payment của missing Y07/Y08, và R01/khác còn fail.
6. SHA digest đúng chỉ chứng minh **bytes dưới cơ chế hash không thay đổi** kể từ lúc ghi/ký, không chứng minh source business truth, manifest finality hay evidence raw refs đúng UID.
7. Integrity signature xác minh artifact/envelope do một principal được cấp quyền ký và bytes/digest phù hợp. Business release approval là **quyết định có thẩm quyền** rằng data product đủ điều kiện dùng; có thể ký một incident report HOLD nhưng không cho RELEASE.
8. **EVIDENCE_INTEGRITY gate** chặn publication độc lập với rule-data failures; report có thể lưu như unverified draft/incident artifact nhưng không được tuyên trustworthy.
9. Retry cùng evaluation/snapshots phải đọc evidence manifest IDs/digests đã commit, idempotent upsert/verify, ghi report+decision+outbox transaction bền, ACK sau commit; không nhân findings/incident. Nếu snapshots đổi, tạo report revision mới.
10. Independent watchdog lấy expected evaluation registry/clock/deadline, anti-join committed outcomes và attempts, kiểm scheduler/worker heartbeat. Không chờ một worker đã chết tự ghi lỗi của chính nó.

### 15.8. Bài 8 — Privacy và lịch sử R1/R2

1. Public raw URLs có thể phơi customer/payment PII, tokens và cross-tenant data. Nên dùng **opaque/restricted evidence refs**, masking, short-lived scoped access và access audits.
2. Raw digest tính trên source bytes cụ thể; canonical digest trên normalized entity serialization/version; report digest trên final report artifact bytes. Chúng phục vụ **ba tầng khác nhau** và thường không giống nhau.
3. JSON object key order, whitespace, number/timestamp encoding có thể làm bytes khác; canonicalization rules và serializer version cần cố định trước khi so digest.
4. Signed report vẫn có thể được ký khi customer reference không final hoặc rule sai business contract. Ký chứng minh artifact/actor, **không thay source-of-truth verification**.
5. Nếu Y07/Y08 được backfill đầy đủ và là hai source UIDs hợp lệ trên new snapshot, source coverage có thể thành **16/16=100%**. Nhưng chỉ khi đúng manifest/window/tenant/as-of policy.
6. **Không.** X06 customer NULL, Y03 amount0, Y05 customer mismatch/payment diff10, X03/X04 business-key collision và Y freshness vẫn cần re-evaluate; global release chưa đủ căn cứ.
7. Không. R1 tại10:10 vẫn missing Y07/Y08; R2 mới chấm snapshot khác. Giữ historical R1 và correction lineage.
8. **Không tương đương.** Giảm expected16→14 là thay denominator/source contract, có thể tạo false-green. Backfill đúng hai IDs làm observed14→16 với manifest16 unchanged. Báo cáo diff cần giải thích cả input và metric changes.
9. Công bố `RETAINED_METADATA_ONLY`/`RAW_EVIDENCE_UNAVAILABLE_AFTER_RETENTION` nếu policy cho phép giữ minimal audit metadata; không để dashboard link404 mà vẫn nói full witness access. Quyền/privacy có thể giới hạn mức kiểm toán về sau, phải ghi rõ.
10. Lưu scope/product/tenant/rule, risk justification, approver authority, decision actor, approval time, expiry, consumer notification, historical outcome, evidence refs và conditions for re-evaluation. Không sửa outcome DATA_FAIL lịch sử thành PASS.

### 15.9. Bài 9 — Runbook và quyết định điều hành

1. Producer/ingest owner kiểm manifest MAN-R1 final, source commit/CDC offsets/partitions/transport for Y07/Y08. DQ engineer giữ absence evidence và run snapshot, không quy producer sai trước khi tìm được root cause.
2. Order data steward/source producer kiểm X06 NULL, schema/guest checkout applicability; không tự điền một customer mặc định làm field có giá trị nhưng sai identity.
3. Không. Y03 amount0 vi phạm contract `amount>0`. Muốn đổi predicate cần business owner, approved rule version mới và regression tests; không sửa SQL tùy tiện để PASS.
4. **Có thể.** Nếu `CUST-S1` chưa final hoặc lookup lỗi, R04 phải `NOT_EVALUATED_DEPENDENCY/INFRA` thay vì confirmed reference mismatch; golden giả định final nên E04-Y05 là data FAIL có bằng chứng.
5. X03 NEW amount180 và X04 PAID amount210 đều có independent source UIDs; MAX amount không cho biết entity nào đúng, có thể làm mất downstream relations. Domain owner phải resolve/rekey bằng source-of-truth.
6. Không chứng minh gateway sai. Order330 vs capture320 là **proven discrepancy**, cần finance/order authoritative settlement/pricing context.
7. Không. Missing Y07/Y08 là source completeness, còn age45m là **source-level freshness breach**. Chúng có thể cùng nguyên nhân ingestion lag nhưng không biến thành một invalid record.
8. Report **HOLD**, kèm 11 cards,7 failures,4 scoped passes,8 witness refs, source coverage và owner actions. Không dùng trung bình score làm cho phép RELEASE.
9. Không. Giữ stable finding ID/evaluation scope, update incident progress, phân biệt **attempts/alert occurrences** với **distinct current data findings**.
10. Cần source-authoritative correction, evidence integrity/lineage, re-evaluation trên versioned snapshots, required gates verified, consumer reconciliation và approval đúng authority; ACK alert chưa chứng minh dữ liệu đã sửa.

### 15.10. Bài 10 — Mẫu kiến trúc production

**(1) Immutable identities:** report key gồm product/window/as-of/snapshot bundle/rule catalog+format version; evaluation key gồm tenant/rule/version/source/reference/payment snapshots; attempt ID riêng cho retries; evidence ID theo evaluation+reason+scope/source identity/path. Dùng typed fields và deterministic encoding, không chuỗi ghép không escape.

**(2) Producer manifest và source snapshot contract:** lưu `source_system,tenant,expected_source_identity_set_ref,expected_count,window,cutoff,source_commit_LSN,partition_offsets,manifest_version,finalized_at,signer`. Reference/payment manifests có `effective_time,commit_visibility,finality`; không tạo expected từ observed-only table.

**(3) Data model:** versioned `report_run`, `rule_evaluation`, `attempt`, `evidence`, `decision_event`, `exception/approval`. Evidence types cho raw fields, missing expected UID, business-key group, reference lookup, cross-source payment comparison và source-level freshness; lineage edges giữ parent/child refs và hashes.

**(4) Eleven rule cards:** R01–R11 ở mục4. Trong production bổ sung full-source coverage policy cho PASS, multi-currency/net capture semantics, entity applicability và accuracy source-of-truth. Mỗi rule có numerator/denominator hoặc metric value, target, unit, severity, owner, source/reference snapshot IDs và result state.

**(5) SQL:** canonicalize same-version receipts sau khi verify payload equality, chọn authoritative current revisions/tombstones, join expected manifest via `LEFT JOIN`, group exact `(tenant,canonical_order_no)` để lấy member IDs, join customer reference với tenant/effective time, aggregate eligible captures/refunds theo stable order UID.

**(6) Java:** typed `SourceKey,VersionKey,BusinessKey,PaymentKey,RuleCard,Evidence`, deterministic report builder và evidence integrity validator. Negative tests: same-version payload conflict, unauthorized rekey, payment key conflict, missing manifest, wrong raw locator, cross-tenant grouping, timeout → NOT_EVALUATED.

**(7) Privacy/integrity:** restricted evidence blob store, masking/RLS/ACL, retention and lawful deletion, audited access, SHA-256 or approved digests over canonical bytes with serializer version, signed report/manifest envelope and separate business approvals.

**(8) Release:** P0 DATA_FAIL ⇒ HOLD with source witnesses; PARTIAL/UNKNOWN expected population ⇒ HOLD; NOT_EVALUATED_INFRA/DEPENDENCY ⇒ HOLD without inventing violations; EVIDENCE_INTEGRITY_FAILED ⇒ block trustworthy report publication regardless of aggregate metric; exceptions require scoped authority+expiry.

**(9) Historical comparison:** R1 immutable, R2 new source/ref/payment snapshot bundle; diff **input changes + metric changes + witness changes**, approval/replay links, consumer corrections and resolution verification. Never overwrite old evidence to make historical SLA appear met.

**(10) Monitoring and rollback:** source coverage SLI, rule execution SLI, evidence locator validity, report artifact digest validity, report freshness, time-to-detect/recover, unresolved P0 cases, ACL violations. Shadow old/new report builders on same pinned data; STOP/rollback on missing source evidence, changed denominator, wrong group members, payment double count, false PASS on exception, broken privacy boundary or digests/paths failing verification.

Một danh sách audit fields đủ dùng:

```text
report_id,report_format_version,run_id
evaluation_id,attempt_id,rule_id,rule_version
normalization_version,predicate_hash,code_build_id
source_system,data_product,tenant_scope,entity_grain
window_start,window_end_exclusive,as_of
manifest_id,manifest_finalized_at,source_commit_cutoff
source_snapshot_id,reference_snapshot_id,payment_snapshot_id
expected_n,observed_n,assessed_n,passed_n,violation_n
violation_unit,quality_outcome,execution_state
evidence_id,evidence_type,reason_code,source_uid
source_revision,raw_receipt_ref,field_path,raw_digest
group_key,group_member_refs,secondary_source_ref
evidence_digest,evidence_manifest_ref,artifact_digest
hash_algorithm,canonicalization_version,signer_id
publication_decision,decision_owner,decision_at
exception_ref,incident_id,replay_run_id
retention_class,privacy_class,access_audit_ref
```

Những fields này phải được điều chỉnh theo data contract và privacy policy thực tế; không phải mọi raw value đều được phép giữ vĩnh viễn chỉ vì audit.

## 16. Checklist, mẫu report kết thúc và ghi nhớ

### 16.1. Checklist chốt scope và nguồn có thẩm quyền

1. **Business grain được ký duyệt:** physical receipt, source event/version, current order, BusinessKey và payment capture khác nhau.
2. **Producer manifest độc lập:** `MAN-R1` có16 source UIDs, không dựng từ observed rows.
3. **Manifest finality:** signer, window/cutoff, tenant/partition inventory và authoritative source commit.
4. **Snapshot bundle cố định:** `ORD-S1,CUST-S1,PAY-S1` cùng as-of/effective-time contract.
5. **Source revision contract:** X05/v2 là current, v1 là historical; không chọn bằng arrival time.
6. **Retry verification:** r16/r17 là exact repeats; payment p-r07 cũng một repeated capture.
7. **Identity conflicts được xử lý:** same version/different payload làm HOLD, không silent dedupe.
8. **Business key scope:** `(tenant,canonical_order_no)`, không bỏ tenant hoặc thêm amount.
9. **Reference tenant/time authority:** customer C99 lookup đúng Y/CUST-S1 final.
10. **Money units và payment model:** one full capture/PAID chỉ là giả định của fixture, production phải version hợp đồng.

### 16.2. Checklist rule cards và metric semantics

11. **Rule catalog có version và owner:** R01–R11 không bị đổi predicate ngầm.
12. **Expected vs observed counts rõ:** 16/14; raw receipts17 không được làm denominator source.
13. **Field required đúng:** 13/14, witness X06.
14. **Amount validity đúng:** 13/14, witness Y03 amount0.
15. **Customer reference đúng mẫu số:** 12/13 non-null, witness Y05/C99.
16. **Duplicate business keys đúng members:** X/ORD-003 [X03,X04],1 group/2 affected/1 extra.
17. **PAID capture presence riêng:** 6/6 observed, PASS đúng scope.
18. **PAID amount match riêng:** 5/6, Y05 diff10.
19. **Freshness đúng event time:** X12m PASS,Y45m FAIL, threshold30m.
20. **Unknown/partial có logic riêng:** chưa có expected/ref/attempt không tự PASS hoặc bịa DATA_FAIL.

### 16.3. Checklist từng chứng cứ truy vết

21. **R01 missing source evidence:** E01-Y07/E01-Y08 chỉ manifest refs, không phantom raw.
22. **R02 field evidence:** E02-X06→X06/v1,r07,/customer_id=NULL.
23. **R03 field evidence:** E03-Y03→Y03/v1,r12,/amount=0.
24. **R04 lookup evidence:** E04-Y05→Y05/v1,r14,CUST-S1 Y/C99 absent.
25. **R05 group evidence:** E05-X-ORD-003→X03/X04 và r03/r04.
26. **R07 cross-source evidence:** E07-Y05→order r14/payment p-r06.
27. **R09 source-metric evidence:** E09-Y→Y06/r15/event_time,age45m/as-of10:10.
28. **Mọi rule card có evidence count tương thích:** 7 FAIL cards nhưng8 witnesses.
29. **Locator/path/version integrity:** mọi raw receipts, JSON Pointer, snapshot IDs resolve đúng source UID/version.
30. **PASS có coverage proof:** zero finding từ job không chạy không được coi là PASS.

### 16.4. Checklist lưu trữ và phát hành

31. **Machine report và human report có một source of facts:** không duy trì hai bản aggregate khác nhau.
32. **Evidence manifest được sắp ổn định:** IDs, refs, counts và per-object digests có version.
33. **Cryptographic checks không thay truth checks:** raw locator parity phải đạt trước khi ký.
34. **Canonical serialization/digest policy:** encoding, hash algorithm và signature envelope tách riêng.
35. **Privacy/tenant ACL:** raw customer/payment details chỉ qua restricted evidence refs và audited access.
36. **Execution attempts tách quality outcomes:** INFRA/DEPENDENCY vs DATA_FAIL/UNKNOWN.
37. **Report immutable theo as-of:** R1 không bị R2 correction/backfill overwrite.
38. **HOLD khi critical fail hoặc evidence sai:** release effect không bị bình quân quality score che.
39. **Incident/approval/audit đầy đủ:** owner, source-of-truth repair, replay, exception scope/expiry.
40. **Consumer reconciliation trước đóng:** sửa dữ liệu, báo cáo và downstream phải nhất quán.

### 16.5. Một báo cáo tổng kết ở dạng người đọc

**BÁO CÁO CHẤT LƯỢNG RPT-R1 — SYN_ORDERS (GIẢ LẬP)**

| Trường | Giá trị |
|---|---|
| Business window | 2026-12-09 09:00–10:00 UTC. |
| Evaluation as-of | 2026-12-09 10:10 UTC. |
| Input snapshots | MAN-R1/ORD-S1/CUST-S1/PAY-S1, giả định FINAL. |
| Source expected/current | **16/14**; thiếu Y07,Y08. |
| Order physical/version/current | **17/15/14**;2 verified retries,1 superseded X05/v1. |
| Customer required | **13/14 PASS values**, X06 NULL ⇒ DATA_FAIL. |
| Positive amount | **13/14 PASS values**, Y03=0 ⇒ DATA_FAIL. |
| Reference match | **12/13**, Y05/C99 ⇒ DATA_FAIL. |
| Business keys | **13 distinct keys,1 collision group** X/ORD-003 [X03,X04]. |
| Paid capture presence | **6/6 PASS** trong observed PAID scope. |
| Paid amount agreement | **5/6**, Y05 order330/capture320 ⇒ DATA_FAIL. |
| Order/capture totals PAID | **1240/1230**, delta10. |
| Raw/current order amount | **3270/2670**, delta600 từ retries/revision history. |
| Event freshness | X **12m PASS**, Y **45m FAIL**. |
| Rule execution | **11/11** verified outcome cards theo giả định fixture. |
| Quality outcomes | **4 PASS scope, 7 DATA_FAIL**. |
| Violation evidence | **8 typed objects**, IDs trong bảng dưới. |
| **Publication** | **HOLD**; giải quyết các P0 và source completeness, giữ audit. |

### 16.6. Danh mục chứng cứ đính kèm report

| Evidence ID | Phân loại | Witness chính | Raw/ref/derived locator |
|---|---|---|---|
| E01-Y07 | Missing source identity | Y07 | MAN-R1 expected entry; absent ORD-S1. |
| E01-Y08 | Missing source identity | Y08 | MAN-R1 expected entry; absent ORD-S1. |
| E02-X06 | Required field | X06 customer NULL | ORD-S1 X06/v1, raw r07 `/customer_id`. |
| E03-Y03 | Invalid amount | Y03 amount0 | ORD-S1 Y03/v1, raw r12 `/amount`. |
| E04-Y05 | Reference mismatch | Y05 customer C99 | Raw r14, CUST-S1 Y/C99 absent. |
| E05-X-ORD-003 | Business-key group | X03,X04 | Raw r03/r04 `/order_no`, scoped key X. |
| E07-Y05 | Payment reconciliation | Y05 delta10 | Order r14 amount330; capture p-r06 amount320. |
| E09-Y | Source timeliness | Y latest Y06 age45m | Raw r15 `/event_ts`, as-of10:10. |

Tất cả IDs và locators trong bảng là **dữ liệu tổng hợp**, được trình bày để học cách kiểm toán một report. Chúng **không** phải đường dẫn tài nguyên sống trong một data store đã được tạo. Trong production, mỗi locator phải có **resolver và access policy thực sự**, source/commit version, integrity digest và retention policy.

### 16.7. Một mẫu máy đọc được rút gọn

```json
{
  "report_id": "RPT-R1",
  "report_format_version": "v1",
  "data_product": "SYN_ORDERS",
  "as_of_utc": "2026-12-09T10:10:00Z",
  "source_manifest_id": "MAN-R1",
  "source_snapshot_id": "ORD-S1",
  "reference_snapshot_id": "CUST-S1",
  "payment_snapshot_id": "PAY-S1",
  "rule_catalog_version": "DQ-RULES-V1",
  "source_expected_n": 16,
  "source_current_n": 14,
  "source_coverage": {
    "numerator": 14,
    "denominator": 16,
    "missing_uids": ["Y07", "Y08"]
  },
  "execution_summary": {
    "expected_rule_cards": 11,
    "committed_rule_cards": 11,
    "pass_scope_cards": 4,
    "data_fail_cards": 7,
    "not_evaluated_cards": 0
  },
  "evidence_summary": {
    "evidence_object_count": 8,
    "evidence_ids": [
      "E01-Y07",
      "E01-Y08",
      "E02-X06",
      "E03-Y03",
      "E04-Y05",
      "E05-X-ORD-003",
      "E07-Y05",
      "E09-Y"
    ],
    "manifest_ref": "restricted://synthetic/RPT-R1/evidence"
  },
  "money_summary": {
    "unit": "synthetic VND integer",
    "paid_order_amount": 1240,
    "captured_amount": 1230,
    "difference": 10
  },
  "publication_decision": "HOLD",
  "publication_reason_codes": [
    "CRITICAL_DATA_RULE_FAILED",
    "SOURCE_PRESENCE_INCOMPLETE"
  ],
  "artifact_digest": null,
  "signature_status": "NOT_SIGNED_IN_EXAMPLE"
}
```

Đây là **JSON minh họa**, không phải report artifact đã được xuất bản. `artifact_digest=null` và `NOT_SIGNED_IN_EXAMPLE` được ghi rõ để không tạo cảm giác một chứng cứ đã thực sự được cryptographically signed. Một report production cần đầy đủ per-card metrics/evidence details theo schema v1, không chỉ summary rút gọn.

### 16.8. Năm câu hỏi tự kiểm sau bài

**Câu 1.** Báo cáo R01 nêu thiếu Y07/Y08 nhưng không có raw receipt. Nó có được gọi là có bằng chứng không?

**Đáp án:** **Có**, nếu manifest có thẩm quyền xác nhận expected Y07/Y08 và snapshot ORD-S1 được kiểm đủ không chứa chúng. Evidence type là **EXPECTED_NOT_OBSERVED**, không phải một raw field NULL được bịa.

**Câu 2.** Báo cáo có bảy DATA_FAIL cards nhưng tám evidence objects. Có mâu thuẫn không?

**Đáp án:** **Không.** R01 có hai source identities thiếu và do đó hai witnesses; sáu rule FAIL khác mỗi rule có một group/record/comparison/source-level evidence. Evidence count và rule card count khác grain.

**Câu 3.** R03 có numerator13/denominator14 đúng nhưng raw link E03-Y03 trỏ Y04. Có được cho report verified không?

**Đáp án:** **Không.** Metrics đúng không bù provenance sai. Validator phải reject raw locator, giữ trạng thái `EVIDENCE_INTEGRITY_FAILED/HOLD` và sửa/ghi report revision thích hợp.

**Câu 4.** Khi backfill Y07/Y08, có thể đổi RPT-R1 từ 87,5% thành100%?

**Đáp án:** **Không.** RPT-R1 gắn ORD-S1 tại10:10. Backfill tạo ORD-S2 và report RPT-R2, có diff source/metric/evidence và giữ history R1.

**Câu 5.** Một SHA-256 report digest được xác minh có đủ chứng minh customer Y05 và payment amount là chính xác không?

**Đáp án:** **Không.** Digest xác minh integrity of signed bytes, còn customer-reference/business/settlement truth đòi authoritative snapshots, domain semantics và valid evidence links. Kết luận accuracy cần thẩm quyền và quy tắc so sánh riêng.

### 16.9. Quy trình 10 bước ghi nhớ

```text
1. Define entity grain, business key and expected source scope.
2. Lock source/ref/payment manifests, snapshots and as_of.
3. Verify raw receipt identities, retries and revisions.
4. Evaluate rules, denominators and typed outcomes.
5. Create record/manifest/group/reference/payment/SLA witnesses.
6. Resolve and cross-check all lineage paths and counts.
7. Build deterministic report cards and evidence manifest.
8. Verify canonical bytes, digests, privacy and approvals.
9. HOLD/RELEASE according to verified policy, retain history.
10. Correct/replay with source authority; publish R2 and diff.
```

### 16.10. Kết luận

**Xây dựng báo cáo chất lượng kèm bằng chứng truy vết** không chỉ là dựng dashboard từ kết quả `COUNT(*)`. Với **DATA_QUALITY**, người học phải biết **con số nào đo trên population nào**, **khóa nguồn/version khác khóa nghiệp vụ ra sao**, **những lỗi nào thật sự đã được chứng minh**, và **mỗi kết luận được nối ngược tới manifest, bản ghi, field, reference hoặc payment nào**.

Golden fixture có **16 expected source orders nhưng chỉ14 current**, dù đã nhận **17 physical receipts**. Một report đáng tin phải vừa nói rõ **hai source identities Y07/Y08 chưa đến**, vừa chỉ ra **X06 thiếu customer, Y03 amount0, Y05 reference và payment discrepancies, X03/X04 trùng business key, Y source stale45 phút**. Đúng số liệu **4 PASS cards,7 DATA_FAIL cards,8 evidence objects** vẫn chưa đủ nếu report dùng sai source locator, thiếu dữ liệu thời gian, hoặc không quản lý source snapshot/replay.

**Ghi nhớ:** **Một tỷ lệ là kết quả; một witness là bằng chứng; một chuỗi lineage cho biết vì sao kết quả có thể tin cậy; và một quyết định phát hành chỉ hợp lệ khi tất cả bằng chứng, rule và quyền phê duyệt cùng được xác minh.** Hãy xây report từ **manifest độc lập → canonical entities → rule outcomes → typed evidence → integrity validation → versioned publication decision**, giữ báo cáo lịch sử bất biến và dùng **SQL/Java 17** đối chiếu theo exact IDs, đúng mẫu số, đúng thời điểm. Đó là nền tảng cho hệ thống **DATA_QUALITY** có thể điều tra, cải tiến và kiểm toán lâu dài.
