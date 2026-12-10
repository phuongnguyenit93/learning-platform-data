# Xây dựng bộ quy tắc cho các chiều chất lượng chính

## Mục tiêu bài thực hành tích hợp

Trong module **DATA_QUALITY**, một bộ quy tắc tốt không chỉ xác nhận cú pháp của từng cột. Nó phải trả lời đồng thời: **dữ liệu đã nhận đủ chưa, giá trị có hợp lệ không, có đúng sự thật nghiệp vụ không, có nhất quán với các nguồn khác không, có trùng khóa hay không và có đến kịp thời không?** Kết quả cần đo được theo đúng mẫu số, truy ngược về nguồn, xử lý được sự kiện lỗi và có khả năng ngăn xuất bản khi còn rủi ro.

Bài thuộc chương **Thực hành tổng hợp**, có tên **“Xây dựng bộ quy tắc cho các chiều chất lượng chính”**. Bạn sẽ đóng vai **data quality engineer**, thực hiện toàn bộ vòng đời một bộ rule trên bảng đơn hàng:

1. Xác định business scope, **logical key**, nguồn chân lý và danh mục dữ liệu cần profiling.
2. Viết **rule contract** cho sáu chiều: *completeness, validity, accuracy, consistency, uniqueness, timeliness*.
3. Phân biệt `PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE` và **rule đáng lẽ phải chạy nhưng chưa sinh kết quả**.
4. Xây dựng fixture có **16 logical orders trong hai snapshots**, bốn nhóm tenant–window, bản ghi hủy và các trường hợp nhiều lỗi trên một event.
5. Khai báo source manifest độc lập, kiểm **missing / unexpected / duplicate deliveries** trước khi kết luận dữ liệu đủ.
6. Đánh giá bằng **PostgreSQL 14+**: source profiling, kiểm thời gian, nguồn customer/ledger, duplicate group, verdict ledger, findings và metrics.
7. Xây dựng bộ kiểm tương đương với **Java 17**, tránh state tăng không kiểm soát khi grouping và kiểm tra tính tái lập.
8. Đối chiếu hai lần chạy, xác định những lỗi đã sửa, những lỗi SLA còn tồn tại và hậu quả cho consumer.
9. Thiết kế **quality gate**, quarantine, audit, cảnh báo và quy trình cải tiến bộ rule.
10. Tự kiểm tra bằng golden cases, tình huống sai lệch và các bài tập có đáp án.

**Môi trường giả định:** PostgreSQL 14+ và Java 17, SQL sử dụng TEMP TABLE/VIEW trong **một session**. Tất cả ngày giờ, tiền VND, đơn hàng, người mua và chính sách trong bài đều là **dữ liệu giả lập**. Không có quyền truy cập nguồn truth thật, không thực thi giao dịch tài chính hay đánh dấu bảng này có thể đưa thẳng vào production. Phạm vi học thuật tập trung vào sáu chiều chất lượng dữ liệu và vòng đời quy tắc từ thiết kế, đo lường đến vận hành.

---

## 1. Đề bài nghiệp vụ: bảng đơn hàng phục vụ báo cáo quyết toán

### 1.1. Consumer cần điều gì?

Bộ phận quyết toán muốn nhận các đơn hàng hợp lệ từ hai tenant **A/B** trong hai ngày sự kiện **W1/W2**, nhưng phải có trạng thái với đơn bị hủy, sự kiện đến muộn và đơn không đạt quality gate. Một báo cáo “16 rows đã qua pipeline” là không đủ:

- Đơn **SETTLED** phải có customer ID và số tiền dương; đơn **CANCELLED** được theo dõi ở scope nguồn nhưng không nằm trong mẫu số các quy tắc thanh toán của fixture.
- Transaction currency được phép **VND hoặc USD**; trường `amount_vnd` đã là số tiền **normalized VND** từ nguồn đối soát có thẩm quyền, khác với nhãn currency khai báo. Trong sản phẩm thực, không được tự quy đổi từ nhãn tiền tệ sai hoặc thiếu.
- Giá trị `amount_vnd` phải khớp `ledger_amount_vnd` đã finalized; nếu ledger chưa chốt, kết luận accuracy phải là `UNKNOWN` chứ không phải PASS.
- Customer tồn tại trong **đúng tenant**, **đúng khoảng hiệu lực** của master; master chưa final thì giữ UNKNOWN.
- Một business order key không được xuất hiện ở hai đơn SETTLED trong cùng namespace **(run snapshot, window, tenant)**.
- Khoảng từ event time đến received time tối đa **10 phút**; chính xác 10 phút vẫn **PASS** (quy tắc dùng `>`, không dùng `>=`).
- Một event có thể vi phạm nhiều rules; quality metrics phải giữ **finding count** và **distinct affected event count** riêng.
- Nguồn khai báo 16 event IDs; pipeline phải chứng minh đã nhận đủ **exact IDs**, không chỉ đếm rows.
- Kết quả phải lưu version của nguồn, policy và rule evaluation; sửa dữ liệu phải **tạo run mới**, không xóa finding lịch sử.

### 1.2. Bốn loại “độ đúng” độc lập

| Đối tượng | Câu hỏi | Bằng chứng cần có |
| --- | --- | --- |
| **Source coverage** | Có đủ tất cả expected logical IDs không? | Manifest final, exact key set, partition/offset. |
| **Rule execution** | Mọi required rule có được chạy trên mọi event thuộc scope không? | Expected event×rule assignments và persisted verdicts. |
| **Data quality** | Dữ liệu có đáp ứng điều kiện nghiệp vụ không? | PASS/FAIL/UNKNOWN/N/A với reason/evidence version. |
| **Publication readiness** | Có thể phát hành phiên bản nào cho consumer? | Source/rule coverage + hard/soft policy + approval/ACK. |

Một run có thể tính đúng **19 findings** nhưng raw ingestion thiếu E12. Ngược lại, R2 nhận đủ 16 IDs nhưng vẫn còn **hai SLA breaches lịch sử**. Hai tình huống này phải được báo cáo trên **hai trục**, không gộp thành một điểm trung bình.

### 1.3. Grain, mẫu số và danh tính

Grain dữ liệu nguồn là:

`(run_id, window_id, tenant_id, event_id)`

Grain một verdict là:

`(run_id, window_id, tenant_id, event_id, rule_id, rule_version)`

Grain một delivery là:

`(run_id, delivery_id)`

Một logical event có thể có nhiều deliveries do retry. Một delivery có thể không thuộc source manifest. `event_id` không phải mặc nhiên unique trên mọi tenant/source; fixture dùng E01–E16 không trùng toàn cục để dễ đối chiếu, nhưng SQL luôn join bằng khóa composite.

**Mẫu số phải ghi kèm:**

- `source_expected` = tổng expected business events trong manifest.
- `source_observed_unique` = số expected IDs đã có raw delivery, không tính retry nhiều lần.
- `rule_expected` = số event×rule assignments mà policy yêu cầu.
- `eligible_rule_observations` = PASS+FAIL+UNKNOWN; N/A không tham gia tỷ lệ.
- `affected_events` = distinct logical IDs có ít nhất một FAIL.
- `clean_settled_events` = số SETTLED có **đủ required outcomes**, không FAIL/UNKNOWN.
- `sampled_findings` = số findings được chọn xem trước, **không** thay tổng full findings.

Nếu có một event chưa được đánh giá rule, đơn vị đó là **NOT_EVALUATED** — tình trạng thiếu một row — chứ không được mặc định là PASS hoặc N/A.

---

## 2. Thiết kế catalog quy tắc cho sáu chiều chất lượng

### 2.1. Mẫu đặc tả một quy tắc

Trước khi viết SQL hoặc Java, mỗi rule tối thiểu cần:

| Nhóm thông tin | Nội dung |
| --- | --- |
| **Identity** | `rule_id`, semantic version, owner, effective interval. |
| **Scope** | dataset, tenant/window, trạng thái đơn hàng, rule eligibility. |
| **Business assertion** | Predicate PASS/FAIL, field mapping, normalization. |
| **Authority** | Source manifest, customer master, ledger, event-time clock và finality. |
| **Grain** | Field, event, group, relationship hoặc pipeline. |
| **Evidence** | Reason code, source revision, reference version và opaque evidence ref. |
| **Failure policy** | Hard-block/soft-review, quarantine, threshold, exception expiry. |
| **Unknown policy** | Thiếu truth, timeout, source gap, reference chưa chốt. |
| **Aggregation** | Tử số, mẫu số, N/A, rule coverage, distinct affected. |
| **Tests** | PASS/FAIL/N/A/UNKNOWN/boundary, version drift và replay. |
| **Operation** | Alert owner, SLA, correction procedure, consumer notification. |

Một tên rule mơ hồ như `notNullCheck` không đủ để biết khi nào nó phải chạy. Hãy ưu tiên `CUSTOMER_REQUIRED_FOR_SETTLED_v1` với điều kiện rõ ràng. Trong bài dùng `rule_id` ổn định và `rule_version='DQ-v1'` để ngắn hơn.

### 2.2. Bảy rules thực hành, phủ sáu chiều

| Rule ID | Chiều | Áp dụng | Khi nào FAIL? | Mức trong fixture |
| --- | --- | --- | --- | --- |
| `CUSTOMER_REQUIRED` | **Completeness** | SETTLED | Customer NULL/blank | **HARD** |
| `AMOUNT_POSITIVE` | **Validity** | SETTLED | Amount NULL hoặc ≤0 | **HARD** |
| `CURRENCY_ALLOWED` | **Validity** | SETTLED | Currency NULL hoặc ngoài VND/USD | **HARD** |
| `LEDGER_MATCH` | **Accuracy** | SETTLED và ledger final | Amount khác ledger truth | **HARD** |
| `CUSTOMER_FK` | **Consistency** | SETTLED có customer ID; master final | Không thấy parent hiệu lực cùng tenant | **HARD** |
| `BUSINESS_KEY_UNIQUE` | **Uniqueness** | SETTLED trong window/tenant | Group có hơn một event cùng business key | **SOFT REVIEW** |
| `RECEIVED_ON_TIME` | **Timeliness** | SETTLED có time evidence | received_at > event_time+10 phút | **SOFT REVIEW** |

Chính sách **SOFT cho uniqueness là giả định học thuật** nhằm thực hành quyết định theo mức độ; với ledger hoặc quyết toán thực, duplicate order key có thể phải là **HARD P0**. Không sao chép mức độ của fixture vào production mà chưa có owner chấp thuận.

Hai quy tắc validity là **hai assertions khác nhau**; một event sai amount và ledger cùng lúc có thể phát **hai findings**, không “gom” thành một lỗi duy nhất.

### 2.3. Applicability và trạng thái đánh giá

| Tình trạng | CUSTOMER_REQUIRED | CUSTOMER_FK | LEDGER_MATCH |
| --- | --- | --- | --- |
| CANCELLED | N/A | N/A | N/A |
| SETTLED thiếu customer ID | FAIL | **N/A** | Vẫn đánh giá nếu ledger final |
| SETTLED có customer, master không final | PASS | **UNKNOWN** | Đánh giá độc lập |
| SETTLED amount sai, ledger final | Theo customer | Theo customer | **FAIL** |
| SETTLED ledger truth chưa có | Theo customer | Theo master | **UNKNOWN** |
| Job không hề thực hiện rule | **NOT_EVALUATED** | **NOT_EVALUATED** | **NOT_EVALUATED** |

**N/A không phải PASS**: không có customer ID để kiểm khóa ngoại, nhưng required rule vẫn phải FAIL. **UNKNOWN không phải FAIL đã chứng minh**: thiếu authority dẫn đến HOLD chứ không được tùy tiện kết luận giá trị đúng/sai. **NOT_EVALUATED không có row** và phải được phát hiện bởi một expected assignment matrix độc lập.

### 2.4. Công thức metric cần công bố

Với một tập event×rule units đã xác minh:

\[
N_{\text{verdict}}=N_{\text{PASS}}+N_{\text{FAIL}}+
N_{\text{UNKNOWN}}+N_{\text{NA}}.
\]

\[
N_{\text{eligible}}=N_{\text{PASS}}+N_{\text{FAIL}}+
N_{\text{UNKNOWN}}.
\]

\[
\text{Verified rule pass share}
=100\%\times\frac{N_{\text{PASS}}}{N_{\text{eligible}}}.
\]

Nếu `eligible=0`, trả **NULL/NO_ELIGIBLE**, không trả 100%. Phép trên không thể là quality gate nếu expected verdict rows bị thiếu. `COUNT(DISTINCT event_id)` trên findings khác `COUNT(*)` khi một event vi phạm nhiều rules.

Các nhóm nhỏ có mẫu số khác nhau: **global ratio = SUM(PASS)/SUM(eligible)**. `AVG(tenant_ratio)` là macro average có trọng số mỗi tenant bằng nhau, **không phải** tỷ lệ trên mọi rule observations.

---

## 3. Câu chuyện dữ liệu: hai lần đánh giá S1 và S2

### 3.1. Nhóm và trạng thái nghiệp vụ

Nguồn có **16 logical orders E01–E16** trong mỗi snapshot S1/R1 và S2/R2. W1 là ngày **09/12/2026**, W2 là **10/12/2026**. Mỗi scope (window,tenant) có bốn IDs.

| Scope | Event IDs | SETTLED | CANCELLED |
| --- | --- | --- | --- |
| W1/A | E01–E04 | E01, E02, E03 | E04 |
| W1/B | E05–E08 | E05, E06, E07 | E08 |
| W2/A | E09–E12 | E09, E10, E11 | E12 |
| W2/B | E13–E16 | E13, E14, E15 | E16 |
| **Mỗi run** | **16 IDs** | **12 SETTLED** | **4 CANCELLED** |

Trong fixture, các rule **7/7** đều trả N/A cho CANCELLED. Một hệ thật có thể áp các controls riêng cho cancellation, source identity hoặc lifecycle; điều kiện N/A này chỉ đúng với bảy rule đã đặc tả.

### 3.2. S1/R1 cố ý có lỗi ở nhiều chiều

| Chiều / vấn đề | Event IDs S1 | Rule findings |
| --- | --- | ---: |
| Customer thiếu | E02, E10 | **2** |
| Amount ≤0 | E03 (-300.000 VND), E14 (0 VND) | **2** |
| Currency không hợp lệ | E06 (XXX), E15 (EUR) | **2** |
| Amount khác ledger | E03, E07 (650.000 thay 700.000), E14 | **3** |
| Customer FK orphan | E09 (A999), E13 (B999) | **2** |
| Business key trùng theo scope | E01/E03, E05/E07, E13/E15 | **6** |
| Nhận quá SLA 10 phút | E06 (18 phút), E11 (24 phút) | **2** |
| **Tổng R1** | | **19 FAIL observations** |

**E03 có ba findings** (invalid amount, mismatch ledger, duplicate key); **E06 có hai findings** (currency, late). Chỉ có **12 distinct SETTLED events bị ảnh hưởng**, không phải 19. E08 là CANCELLED và đến lúc 09:30 nhưng **N/A theo policy fixture**; E14 nhận đúng 09:10 nên **on-time PASS ở biên**.

### 3.3. S2/R2 sửa các lỗi nghiệp vụ có thẩm quyền

Ở S2, đúng **chín event IDs** có source revision2 (các IDs khác giữ revision1):

| Event | Correction được duyệt |
| --- | --- |
| E02 | Bổ sung customer `A01`. |
| E03 | Amount -300.000 → 300.000; đổi duplicate business key thành `ORD-E03`. |
| E06 | Currency `XXX` → `VND`, giữ **original 18-minute arrival delay**. |
| E07 | Amount 650.000 → 700.000; đổi business key thành `ORD-E07`. |
| E09 | Customer `A999` → `A01`. |
| E10 | Bổ sung customer `A01`. |
| E13 | Customer `B999` → `B01`. |
| E14 | Amount 0 → 1.400.000. |
| E15 | Currency `EUR` → `VND`, đổi business key thành `ORD-E15`. |

**Correction không xóa lịch sử:** E06 và E11 vẫn đến sau deadline ở cả R1 và R2. Sau correction, bảy rules trả **2 soft FAIL** về timeliness, không còn hard findings hay duplicate key findings. Không ghi đè verdict của R1; R2 là run mới với source snapshot/revisions mới.

### 3.4. Bẫy nguồn nhận dữ liệu độc lập với quality rules

Ở R1, raw ingestion có:

- **E12 missing** (CANCELLED nhưng vẫn là expected source ID).
- **E05 được giao hai lần** do retry.
- **E99 unexpected** (không thuộc source manifest).

Do đó R1 có **17 raw deliveries**, **16 distinct delivered IDs** (gồm E99), nhưng chỉ **15/16 expected IDs** đã thực nhận. Nguồn S1 vẫn chứa **đủ 16 canonical source records** để diễn tập rule evaluation, nhưng **đích raw delivery chưa đầy đủ** và **không được phát hành**.

Ở R2, pipeline nhận đúng **16 raw deliveries = 16 expected IDs**, không còn E99, retry hay missing. Đây là lý do cần phân biệt **“chấm chất lượng nguồn”** với **“đối soát pipeline đã nhận nguồn”**.

### 3.5. Bộ số golden để tự kiểm chứng

| Chỉ số | R1/S1 | R2/S2 |
| --- | ---: | ---: |
| Source logical orders | **16** | **16** |
| SETTLED / CANCELLED | **12 / 4** | **12 / 4** |
| Rule families | **7** | **7** |
| Expected verdict rows | **112** | **112** |
| PASS | **63** | **82** |
| FAIL | **19** | **2** |
| UNKNOWN | **0** | **0** |
| NOT_APPLICABLE | **30** | **28** |
| Eligible rule observations | **82** | **84** |
| Verified PASS share | **76,83%** | **97,62%** |
| Distinct SETTLED IDs có FAIL | **12** | **2** |
| Clean SETTLED IDs | **0** | **10** |
| Hard findings | **11** | **0** |
| Soft findings | **8** | **2** |
| Raw delivered physical rows | **17** | **16** |
| Expected IDs thực nhận | **15/16** | **16/16** |
| Source amount_vnd (minh họa) | **11.550.000** | **13.600.000** |
| Independent ledger total_vnd | **13.600.000** | **13.600.000** |

**Vì sao N/A giảm từ 30 xuống 28?** Bốn CANCELLED tạo 4×7=28 N/A mỗi run; ở R1 hai SETTLED thiếu customer IDs làm `CUSTOMER_FK` N/A thêm 2. R2 sửa hai ID đó ⇒ FK chuyển từ N/A sang PASS, do đó eligible tăng từ 82 lên 84. **Không được so PASS share qua hai kỳ mà không nêu denominator và applicability.**

Nguồn `amount_vnd` và `ledger_amount_vnd` là giá trị normalized VND **do fixture authority giả định cung cấp**, còn `currency` là nhãn khai báo. Khi currency invalid, số normalized VND chỉ có thể dùng đối chiếu nếu authority độc lập thực sự chứng nhận; production không được tự suy tỷ giá hoặc cộng tiền khác đơn vị. R1 raw source total 11,55m lệch ledger total 13,6m vì ba amount mismatches; không nhầm `ledger_amount_vnd` với expected manifest amount raw đã xác minh.

### 3.6. So findings trước và sau theo cùng rule policy

Vì nguồn S2 sửa cùng business IDs, policy `DQ-v1` và authority definition không đổi:

- **RESOLVED = 17** event–rule findings.
- **STILL_FAILING = 2** (E06 và E11, đều `RECEIVED_ON_TIME`).
- **NEW = 0**.
- Hard findings **11 → 0**.
- Distinct affected SETTLED **12 → 2**.
- Source deliveries thiếu/extra/duplicate từ tình trạng R1 chuyển sang **reconciled** ở R2.

Đừng gọi 17 resolved findings là 17 corrected records: **chín source events** được sửa, nhưng sửa một thành viên duplicate pair có thể làm **thành viên còn lại PASS** mà bản ghi kia không đổi revision.

---

## 4. Quy trình thực hành và tiêu chí nộp bài

**Bản giao học viên** phải có các minh chứng sau:

1. **Rule catalog** có ID, dimension, owner, version, scope, predicate, authority, status policy và severity.
2. **Source profiling**: nulls, ranges, currency distributions, event counts, duplicate groups, outliers/late arrivals và chênh lệch nguồn/ledger.
3. **Source/manifest verification**: exact expected key sets, missing, unexpected, retry multiplicity và source finality.
4. **Persisted verdict/finding model**: mỗi expected event×rule một verdict, reason và provenance; giữ lịch sử R1.
5. **SQL report**: outcomes theo run, theo rule, theo scope, distinct affected, hard/soft findings và publish gate.
6. **Java 17 oracle** tính độc lập, có assertions cho source/readiness, eligibility, rule totals và correction transitions.
7. **Correction run**: R2 source revisions, before/after comparison, không xóa findings R1.
8. **Runbook**: quarantine, evidence access, SLA giữ lịch sử, quality gate, consumer ACK.
9. **Testing evidence**: expected vs actual counts ở fixture và các fault injection bắt được lỗi.
10. **Decision memo**: nếu được phát hành, phát hành **scope/version nào**, theo approval nào và loại trừ những ID nào.

Không nộp một dashboard chỉ hiển thị “quality 98%” làm kết quả duy nhất. Một metric không chỉ ra **mẫu số, điều kiện áp dụng, source finality và quality gate** có thể gây quyết định sai.

---

## 5. PostgreSQL: khai báo snapshot, source và rule catalog

Các câu lệnh sử dụng **PostgreSQL 14+** và các bảng TEMP có tên `dq_`. Chạy theo thứ tự trong **cùng một session**. Nếu chạy lại toàn bộ từ đầu, tạo session mới hoặc quản lý việc dọn các TEMP tables trong môi trường thử nghiệm; không đổi dữ liệu production.

### 5.1. Hai lần đánh giá cố định source và policy

~~~sql
CREATE TEMP TABLE dq_runs (
    run_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL UNIQUE,
    rule_policy_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    assessment_as_of timestamptz NOT NULL
);

INSERT INTO dq_runs VALUES
    ('R1','S1','DQ-v1','CUSTOMER-v1',
     TIMESTAMPTZ '2026-12-10 10:00:00+07'),
    ('R2','S2','DQ-v1','CUSTOMER-v1',
     TIMESTAMPTZ '2026-12-10 11:00:00+07');
~~~

**R1 không có nghĩa “data valid”**: đó chỉ là định danh một lần chạy trên snapshot S1. S2 có chín source corrections; R2 đánh giá lại cùng rule policy. `assessment_as_of` là thời gian cố định trong fixture, không được tùy ý backdate completion timestamp của job thật.

### 5.2. Sinh dữ liệu đơn hàng với logic có thể tái lập

~~~sql
CREATE TEMP TABLE dq_source_orders (
    run_id text NOT NULL REFERENCES dq_runs(run_id),
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    business_status text NOT NULL CHECK (
        business_status IN ('SETTLED','CANCELLED')
    ),
    source_revision integer NOT NULL CHECK (
        source_revision>=1
    ),
    business_order_key text NOT NULL,
    customer_id text,
    amount_vnd numeric(16,0) NOT NULL,
    ledger_amount_vnd numeric(16,0) NOT NULL,
    currency text,
    event_time timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (
        run_id,window_id,tenant_id,event_id
    )
);

WITH source_numbered AS (
    SELECT
        i,
        'E'||LPAD(i::text,2,'0') AS event_id,
        CASE WHEN i<=8 THEN 'W1' ELSE 'W2' END
            AS window_id,
        CASE WHEN i BETWEEN 1 AND 4
               OR i BETWEEN 9 AND 12
            THEN 'A' ELSE 'B'
        END AS tenant_id,
        CASE WHEN i<=8
            THEN DATE '2026-12-09'
            ELSE DATE '2026-12-10'
        END AS business_date
    FROM GENERATE_SERIES(1,16) AS n(i)
),
seed AS (
    SELECT
        r.run_id,s.*,
        CASE
            WHEN r.run_id='R2'
             AND s.i IN (2,3,6,7,9,10,13,14,15)
                THEN 2
            ELSE 1
        END AS source_revision
    FROM dq_runs r
    CROSS JOIN source_numbered s
)
INSERT INTO dq_source_orders (
    run_id,window_id,tenant_id,event_id,
    business_status,source_revision,
    business_order_key,customer_id,
    amount_vnd,ledger_amount_vnd,currency,
    event_time,received_at,source_record_ref
)
SELECT
    s.run_id,s.window_id,s.tenant_id,s.event_id,
    CASE WHEN s.i IN (4,8,12,16)
         THEN 'CANCELLED' ELSE 'SETTLED' END,
    s.source_revision,
    CASE
        WHEN s.run_id='R2'
         AND s.i IN (3,7,15)
            THEN 'ORD-'||s.event_id
        WHEN s.i IN (1,3) THEN 'DUP-W1-A'
        WHEN s.i IN (5,7) THEN 'DUP-W1-B'
        WHEN s.i IN (13,15) THEN 'DUP-W2-B'
        ELSE 'ORD-'||s.event_id
    END,
    CASE
        WHEN s.run_id='R1'
         AND s.i IN (2,10) THEN NULL::text
        WHEN s.run_id='R1'
         AND s.i=9 THEN 'A999'
        WHEN s.run_id='R1'
         AND s.i=13 THEN 'B999'
        WHEN s.tenant_id='A' THEN 'A01'
        ELSE 'B01'
    END,
    CASE
        WHEN s.run_id='R1'
         AND s.i=3 THEN -300000::numeric
        WHEN s.run_id='R1'
         AND s.i=7 THEN 650000::numeric
        WHEN s.run_id='R1'
         AND s.i=14 THEN 0::numeric
        ELSE (s.i*100000)::numeric
    END,
    (s.i*100000)::numeric,
    CASE
        WHEN s.run_id='R1'
         AND s.i=6 THEN 'XXX'
        WHEN s.run_id='R1'
         AND s.i=15 THEN 'EUR'
        ELSE 'VND'
    END,
    (s.business_date::text||' 09:00:00+07')
        ::timestamptz,
    CASE
        WHEN s.i=6 THEN
            (s.business_date::text||' 09:18:00+07')
                ::timestamptz
        WHEN s.i=11 THEN
            (s.business_date::text||' 09:24:00+07')
                ::timestamptz
        WHEN s.i=8 THEN
            (s.business_date::text||' 09:30:00+07')
                ::timestamptz
        WHEN s.i=14 THEN
            (s.business_date::text||' 09:10:00+07')
                ::timestamptz
        ELSE
            (s.business_date::text||' 09:05:00+07')
                ::timestamptz
    END,
    'source:'||s.run_id||':'||s.event_id||
        ':rev'||s.source_revision
FROM seed s;
~~~

Kết quả **32 rows vật lý trong bảng source** = 16 logical orders cho R1 + 16 cho R2. Đây là **hai snapshots của cùng business identities**, không phải 32 đơn hàng khác nhau. R1 có 12 SETTLED/4 CANCELLED và R2 cũng vậy.

**Số tiền:** `ledger_amount_vnd` = `i×100.000 VND` theo nguồn đối soát fixture. `amount_vnd` là giá trị normalized trong mỗi source snapshot, không có nghĩa transaction currency của E06/E15 đã hợp lệ. **S1 source amount sum 11.550.000**, **S2 source amount sum 13.600.000** và ledger truth sum cả hai là **13.600.000** mỗi run.

### 5.3. Master customer có khoảng hiệu lực và authority state

~~~sql
CREATE TEMP TABLE dq_customer_master (
    reference_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz NOT NULL,
    PRIMARY KEY (
        reference_snapshot_id,tenant_id,customer_id
    ),
    CHECK (valid_from<valid_to)
);

INSERT INTO dq_customer_master VALUES
    ('CUSTOMER-v1','A','A01',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('CUSTOMER-v1','B','B01',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07');

CREATE TEMP TABLE dq_authority_state (
    run_id text PRIMARY KEY REFERENCES dq_runs(run_id),
    master_final boolean NOT NULL,
    ledger_final boolean NOT NULL,
    finalized_at timestamptz NOT NULL
);

INSERT INTO dq_authority_state VALUES
    ('R1',TRUE,TRUE,
     TIMESTAMPTZ '2026-12-10 09:40:00+07'),
    ('R2',TRUE,TRUE,
     TIMESTAMPTZ '2026-12-10 09:40:00+07');
~~~

Authority state trong fixture là **giả định đã được nguồn chân lý xác nhận**; trong hệ thật không nên tạo nó từ bảng đã kiểm. Khi master/ledger chưa final, verdict tương ứng phải là **UNKNOWN** cho các event đủ điều kiện, không dùng zero/NULL để suy PASS. Với reference hiệu lực theo thời gian, cần phát hiện **overlapping intervals** và ambiguous parents; ví dụ trên chỉ có một parent/tenant.

### 5.4. Rule catalog phiên bản hóa

~~~sql
CREATE TEMP TABLE dq_rule_catalog (
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    hard_block boolean NOT NULL,
    rule_owner text NOT NULL,
    PRIMARY KEY (rule_id,rule_version)
);

INSERT INTO dq_rule_catalog VALUES
    ('CUSTOMER_REQUIRED','DQ-v1',
     'COMPLETENESS',TRUE,'identity-steward'),
    ('AMOUNT_POSITIVE','DQ-v1',
     'VALIDITY',TRUE,'payment-owner'),
    ('CURRENCY_ALLOWED','DQ-v1',
     'VALIDITY',TRUE,'commerce-owner'),
    ('LEDGER_MATCH','DQ-v1',
     'ACCURACY',TRUE,'finance-owner'),
    ('CUSTOMER_FK','DQ-v1',
     'CONSISTENCY',TRUE,'identity-steward'),
    ('BUSINESS_KEY_UNIQUE','DQ-v1',
     'UNIQUENESS',FALSE,'orders-owner'),
    ('RECEIVED_ON_TIME','DQ-v1',
     'TIMELINESS',FALSE,'pipeline-oncall');
~~~

Một production catalog nên còn lưu expression DSL, field version, null/normalization policy, source/reference dependency, severity, thresholds, effective dates, rollout/canary và exceptions có expiry. `hard_block` là business decision **đã phiên bản hóa**; không tự thay đổi khi thử lại dữ liệu lỗi để có điểm đẹp hơn.

### 5.5. Manifest exact IDs, tách khỏi delivery

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    run_id text NOT NULL REFERENCES dq_runs(run_id),
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_event_ids text[] NOT NULL,
    expected_count integer NOT NULL,
    expected_ledger_total_vnd numeric(16,0) NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (run_id,window_id,tenant_id),
    CHECK (
        expected_count=CARDINALITY(expected_event_ids)
    )
);

INSERT INTO dq_source_manifest (
    run_id,window_id,tenant_id,
    expected_event_ids,expected_count,
    expected_ledger_total_vnd,finalized_at
)
SELECT
    r.run_id,m.window_id,m.tenant_id,
    m.expected_event_ids,m.expected_count,
    m.expected_ledger_total_vnd,m.finalized_at
FROM dq_runs r
CROSS JOIN (
    VALUES
        ('W1'::text,'A'::text,
         ARRAY['E01','E02','E03','E04']::text[],
         4,1000000::numeric,
         TIMESTAMPTZ '2026-12-09 09:40:00+07'),
        ('W1','B',
         ARRAY['E05','E06','E07','E08'],
         4,2600000::numeric,
         TIMESTAMPTZ '2026-12-09 09:40:00+07'),
        ('W2','A',
         ARRAY['E09','E10','E11','E12'],
         4,4200000::numeric,
         TIMESTAMPTZ '2026-12-10 09:40:00+07'),
        ('W2','B',
         ARRAY['E13','E14','E15','E16'],
         4,5800000::numeric,
         TIMESTAMPTZ '2026-12-10 09:40:00+07')
) AS m(
    window_id,tenant_id,expected_event_ids,
    expected_count,expected_ledger_total_vnd,finalized_at
);
~~~

Manifest là **tuyên bố độc lập của nguồn**. Sự giống nhau giữa `COUNT(source)` và `COUNT(target)` không thể thay thế exact key-set matching. Các mảng nhỏ trong bài giúp dễ kiểm; với hàng triệu IDs phải dùng manifest partitions, external key store, source offsets và chứng thực phù hợp. Kiểm duplicate IDs **trong manifest**, vì `CARDINALITY` không chứng minh các phần tử là duy nhất.

---

## 6. Mô phỏng tuyến nhận dữ liệu và profiling

### 6.1. Raw delivery ledger có retry, missing và unexpected

~~~sql
CREATE TEMP TABLE dq_raw_deliveries (
    run_id text NOT NULL REFERENCES dq_runs(run_id),
    delivery_id text NOT NULL,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    delivery_type text NOT NULL,
    source_revision integer NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (run_id,delivery_id)
);

-- R1 missing E12; R2 receives its whole expected snapshot.
INSERT INTO dq_raw_deliveries
SELECT
    s.run_id,'raw-'||s.event_id,
    s.window_id,s.tenant_id,s.event_id,
    'ORIGINAL',s.source_revision,s.source_record_ref
FROM dq_source_orders s
WHERE NOT (
    s.run_id='R1' AND s.event_id='E12'
);

-- R1 E05 delivered twice, same business event.
INSERT INTO dq_raw_deliveries
SELECT
    'R1','retry-E05',
    window_id,tenant_id,event_id,
    'RETRY',source_revision,source_record_ref
FROM dq_source_orders
WHERE run_id='R1' AND event_id='E05';

-- R1 unexpected E99 is not an expected source ID.
INSERT INTO dq_raw_deliveries VALUES
    ('R1','raw-E99','W2','B','E99',
     'UNEXPECTED',1,'untrusted:unknown:E99');
~~~

Kỳ vọng R1 **17 physical deliveries**, distinct delivered IDs **16**, bao gồm **E99 ngoài nguồn**. R2 **16 physical deliveries** và 16 distinct expected IDs. **Không dùng bảng raw này làm authority để chấm field-level rules**; nguồn S1/S2 đã đóng băng nằm ở `dq_source_orders`.

### 6.2. Profiling trước khi áp quy tắc

~~~sql
SELECT
    run_id,window_id,tenant_id,
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
    ) AS settled_rows,
    COUNT(*) FILTER (
        WHERE business_status='CANCELLED'
    ) AS cancelled_rows,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND (
              customer_id IS NULL
              OR BTRIM(customer_id)=''
          )
    ) AS missing_customer,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND amount_vnd<=0
    ) AS nonpositive_amount,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND (
              currency IS NULL
              OR currency NOT IN ('VND','USD')
          )
    ) AS invalid_currency,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND received_at >
              event_time+INTERVAL '10 minutes'
    ) AS late_settled,
    SUM(amount_vnd) AS source_amount_vnd,
    SUM(ledger_amount_vnd) AS ledger_amount_vnd
FROM dq_source_orders
GROUP BY run_id,window_id,tenant_id
ORDER BY run_id,window_id,tenant_id;
~~~

Đây là **data profiling**, không thay rule evidence: một cột NULL có thể thuộc CANCELLED, một raw amount âm có thể chưa được source truth xác nhận và một parent lookup cần phiên bản master. Profiling giúp thấy bất thường, quy tắc quyết định PASS/FAIL/N/A/UNKNOWN trong đúng phạm vi.

### 6.3. Kiểm duplicate business key theo scope

~~~sql
SELECT
    run_id,window_id,tenant_id,business_order_key,
    COUNT(*) AS duplicate_members,
    ARRAY_AGG(event_id ORDER BY event_id) AS event_ids
FROM dq_source_orders
WHERE business_status='SETTLED'
GROUP BY
    run_id,window_id,tenant_id,business_order_key
HAVING COUNT(*)>1
ORDER BY run_id,window_id,tenant_id;
~~~

Kỳ vọng chỉ R1 có **ba groups**: W1/A E01–E03, W1/B E05–E07, W2/B E13–E15. Mỗi group có **2 affected records**, nên `BUSINESS_KEY_UNIQUE` sẽ có **6 FAIL observations**, không phải 3. Ở R2, E03/E07/E15 đổi business key thành unique, nên cả sáu members đều PASS. **Không thể kết luận uniqueness từ bộ đếm tổng của một tenant**, phải biết các thành viên của cùng business key.

### 6.4. Exact source manifest parity

~~~sql
WITH expected AS (
    SELECT
        m.run_id,m.window_id,m.tenant_id,e.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
),
actual AS (
    SELECT run_id,window_id,tenant_id,event_id
    FROM dq_source_orders
)
SELECT 'SOURCE_MISSING' AS issue,* FROM (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
) a
UNION ALL
SELECT 'SOURCE_UNEXPECTED',* FROM (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
) b;
~~~

Kỳ vọng **0 dòng**: bảng source của cả R1/R2 có đủ nguồn authority. Cần kiểm riêng uniqueness của source rows (PK đã bảo vệ) và manifest IDs. `EXCEPT` có set semantics, **không** bắt duplicate raw deliveries.

### 6.5. Expected IDs chưa đến được pipeline

~~~sql
WITH expected AS (
    SELECT m.run_id,m.window_id,m.tenant_id,
           e.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
),
delivered AS (
    SELECT DISTINCT
        run_id,window_id,tenant_id,event_id
    FROM dq_raw_deliveries
)
SELECT 'DELIVERY_MISSING' AS issue,* FROM (
    SELECT * FROM expected
    EXCEPT SELECT * FROM delivered
) a
UNION ALL
SELECT 'DELIVERY_UNEXPECTED',* FROM (
    SELECT * FROM delivered
    EXCEPT SELECT * FROM expected
) b
ORDER BY run_id,issue,event_id;
~~~

Kỳ vọng đúng **hai dòng ở R1**:

- `DELIVERY_MISSING R1/W2/A/E12`.
- `DELIVERY_UNEXPECTED R1/W2/B/E99`.

R2 không có dòng nào. Nếu chỉ so `COUNT(DISTINCT event_id)=16`, R1 có thể bị báo nhầm “đã nhận đủ” vì E99 bù số lượng của E12.

### 6.6. Bản giao vật lý trùng (khác duplicate business key)

~~~sql
SELECT
    run_id,window_id,tenant_id,event_id,
    COUNT(*) AS delivery_occurrences,
    ARRAY_AGG(delivery_id ORDER BY delivery_id)
        AS physical_delivery_ids
FROM dq_raw_deliveries
GROUP BY run_id,window_id,tenant_id,event_id
HAVING COUNT(*)>1;
~~~

Kỳ vọng **một dòng R1/E05/2 deliveries**, R2 không có. Đây là **ingestion retry**, không phải source business-key duplication: ở R1 `BUSINESS_KEY_UNIQUE` phát hiện E05 cùng key với **E07**, không phải hai deliveries của E05. Cần hai rule families có evidence và correction path riêng.

### 6.7. Kiểm manifest đã final trước assessment

~~~sql
SELECT
    r.run_id,m.window_id,m.tenant_id,
    m.finalized_at,r.assessment_as_of
FROM dq_source_manifest m
JOIN dq_runs r ON r.run_id=m.run_id
WHERE m.finalized_at>r.assessment_as_of;

SELECT
    run_id,window_id,tenant_id,event_id,
    COUNT(*) AS manifest_occurrences
FROM dq_source_manifest m
CROSS JOIN LATERAL
    UNNEST(m.expected_event_ids) AS e(event_id)
GROUP BY run_id,window_id,tenant_id,event_id
HAVING COUNT(*)>1;
~~~

Cả hai query kỳ vọng **0 dòng**. Manifest final và full source authority **không tự chứng minh raw delivery đủ**, nên phải dùng đồng thời phần 6.5–6.6. Nếu nguồn reference chưa finalized, giữ UNKNOWN/HOLD; không ép rule PASS vì job cần hoàn tất kịp giờ.

---

## 7. PostgreSQL: chuyển rule contract thành verdict ledger

### 7.1. Tạo feature layer ổn định theo event và authority

~~~sql
CREATE TEMP VIEW dq_event_features AS
SELECT
    s.*,
    a.master_final,a.ledger_final,
    COUNT(*) FILTER (
        WHERE s.business_status='SETTLED'
    ) OVER (
        PARTITION BY
            s.run_id,s.window_id,s.tenant_id,
            s.business_order_key
    ) AS settled_business_key_members,
    EXISTS (
        SELECT 1
        FROM dq_customer_master m
        WHERE m.reference_snapshot_id=r.reference_snapshot_id
          AND m.tenant_id=s.tenant_id
          AND m.customer_id=s.customer_id
          AND s.event_time>=m.valid_from
          AND s.event_time<m.valid_to
    ) AS has_parent_at_event_time
FROM dq_source_orders s
JOIN dq_runs r
  ON r.run_id=s.run_id
JOIN dq_authority_state a
  ON a.run_id=s.run_id;
~~~

Feature layer chỉ dùng bản nguồn **đã đóng băng** của mỗi run, không query một customer master `current` đang thay đổi. Nếu master có hai parent rows cùng hiệu lực, cần xác minh uniqueness/ambiguous reference trước khi tính `has_parent_at_event_time`. Câu `EXISTS` không làm tăng số bản ghi như join fanout nhưng cũng **không báo ambiguity**; production cần kiểm master riêng.

### 7.2. Phát một kết quả cho mỗi event × rule

~~~sql
CREATE TEMP VIEW dq_calculated_verdicts AS
SELECT
    s.run_id,s.window_id,s.tenant_id,s.event_id,
    c.rule_id,c.rule_version,c.dimension,
    c.hard_block,
    v.verdict,v.reason_code,
    s.source_revision,s.source_record_ref
FROM dq_event_features s
CROSS JOIN LATERAL (
    VALUES
    (
        'CUSTOMER_REQUIRED'::text,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'CUSTOMER_MISSING'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'AMOUNT_POSITIVE',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.amount_vnd IS NULL
              OR s.amount_vnd<=0
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.amount_vnd IS NULL
              OR s.amount_vnd<=0
                THEN 'AMOUNT_NOT_POSITIVE'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'CURRENCY_ALLOWED',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.currency IS NULL
              OR s.currency NOT IN ('VND','USD')
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.currency IS NULL
              OR s.currency NOT IN ('VND','USD')
                THEN 'CURRENCY_NOT_ALLOWED'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'LEDGER_MATCH',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN NOT s.ledger_final
              OR s.ledger_amount_vnd IS NULL
                THEN 'UNKNOWN'
            WHEN s.amount_vnd
                IS DISTINCT FROM s.ledger_amount_vnd
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN NOT s.ledger_final
              OR s.ledger_amount_vnd IS NULL
                THEN 'LEDGER_NOT_FINAL'
            WHEN s.amount_vnd
                IS DISTINCT FROM s.ledger_amount_vnd
                THEN 'AMOUNT_LEDGER_MISMATCH'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'CUSTOMER_FK',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN NOT s.master_final
                THEN 'UNKNOWN'
            WHEN NOT s.has_parent_at_event_time
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NO_PARENT_KEY'
            WHEN NOT s.master_final
                THEN 'MASTER_NOT_FINAL'
            WHEN NOT s.has_parent_at_event_time
                THEN 'PARENT_NOT_FOUND'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'BUSINESS_KEY_UNIQUE',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.settled_business_key_members>1
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.settled_business_key_members>1
                THEN 'DUPLICATE_BUSINESS_KEY'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'RECEIVED_ON_TIME',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.event_time IS NULL
              OR s.received_at IS NULL
                THEN 'UNKNOWN'
            WHEN s.received_at >
                s.event_time+INTERVAL '10 minutes'
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.event_time IS NULL
              OR s.received_at IS NULL
                THEN 'TIME_EVIDENCE_MISSING'
            WHEN s.received_at >
                s.event_time+INTERVAL '10 minutes'
                THEN 'SLA_LATE_ARRIVAL'
            ELSE 'CHECK_OK'
        END
    )
) AS v(rule_id,verdict,reason_code)
JOIN dq_rule_catalog c
  ON c.rule_id=v.rule_id
 AND c.rule_version='DQ-v1';
~~~

**Thứ tự điều kiện quan trọng:** kiểm `business_status='CANCELLED'` trước để N/A đúng phạm vi; kiểm customer thiếu trước `master_final` cho FK để không gắn UNKNOWN vào rule vốn không có key. Accuracy chỉ PASS/FAIL khi ledger authority final. `CURRENCY_ALLOWED` xử lý NULL tường minh vì trong SQL `NULL NOT IN (...)` không phải TRUE.

### 7.3. Lưu verdicts theo grain cố định, không dùng số đếm làm ledger

~~~sql
CREATE TEMP TABLE dq_rule_results (
    run_id text NOT NULL,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    hard_block boolean NOT NULL,
    verdict text NOT NULL CHECK (
        verdict IN (
            'PASS','FAIL','UNKNOWN','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    source_revision integer NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (
        run_id,window_id,tenant_id,event_id,
        rule_id,rule_version
    )
);

INSERT INTO dq_rule_results
SELECT
    run_id,window_id,tenant_id,event_id,
    rule_id,rule_version,dimension,hard_block,
    verdict,reason_code,
    source_revision,source_record_ref
FROM dq_calculated_verdicts;
~~~

Kỳ vọng **224 verdict rows tổng cộng**, mỗi run **112 rows**. `PRIMARY KEY` chống duplicate outcomes trong bảng demo, **không** làm bảng tự trở thành immutable. Production cần append-only permissions/revisions, đầy đủ audit và protected source references; **không UPDATE verdict R1 thành PASS** sau khi S2 sửa dữ liệu.

### 7.4. Materialize full findings, không nhầm samples

~~~sql
CREATE TEMP TABLE dq_findings AS
SELECT
    run_id,window_id,tenant_id,event_id,
    rule_id,rule_version,dimension,hard_block,
    reason_code,source_revision,source_record_ref
FROM dq_rule_results
WHERE verdict='FAIL';

ALTER TABLE dq_findings
ADD PRIMARY KEY (
    run_id,window_id,tenant_id,event_id,
    rule_id,rule_version
);

SELECT
    run_id,COUNT(*) AS findings,
    COUNT(DISTINCT event_id) AS distinct_affected,
    COUNT(*) FILTER (WHERE hard_block)
        AS hard_findings,
    COUNT(*) FILTER (WHERE NOT hard_block)
        AS soft_findings
FROM dq_findings
GROUP BY run_id
ORDER BY run_id;
~~~

Kỳ vọng: R1 **19 findings / 12 distinct affected / 11 hard / 8 soft**; R2 **2 findings / 2 affected / 0 hard / 2 soft**.

Trong hệ dữ liệu lớn, có thể sinh **triage sample** theo hard severity và frequency nhưng **full finding ledger phải tồn tại ngoài sample**, có khóa, version, reason và source evidence. Không dùng top-K sample để suy `failure_rate` của toàn population khi selection không ngẫu nhiên.

---

## 8. Đối soát mẫu số, nhóm và quality outcomes

### 8.1. Theo từng rule: cùng một predicate, hai snapshots

~~~sql
SELECT
    run_id,rule_id,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (WHERE verdict='PASS')
        AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL')
        AS fail_count,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN')
        AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS na_count
FROM dq_rule_results
GROUP BY run_id,rule_id
ORDER BY run_id,rule_id;
~~~

| Rule | R1 PASS / FAIL / N/A | R2 PASS / FAIL / N/A |
| --- | --- | --- |
| CUSTOMER_REQUIRED | **10 / 2 / 4** | **12 / 0 / 4** |
| AMOUNT_POSITIVE | **10 / 2 / 4** | **12 / 0 / 4** |
| CURRENCY_ALLOWED | **10 / 2 / 4** | **12 / 0 / 4** |
| LEDGER_MATCH | **9 / 3 / 4** | **12 / 0 / 4** |
| CUSTOMER_FK | **8 / 2 / 6** | **12 / 0 / 4** |
| BUSINESS_KEY_UNIQUE | **6 / 6 / 4** | **12 / 0 / 4** |
| RECEIVED_ON_TIME | **10 / 2 / 4** | **10 / 2 / 4** |
| **Tổng** | **63 / 19 / 30** | **82 / 2 / 28** |

`UNKNOWN=0` cho cả hai trong **fixture đã finalized**; điều này không có nghĩa UNKNOWN có thể bỏ khỏi schema hoặc metric. Khi reference mất, UNKNOWN phải tăng và gate phải HOLD.

### 8.2. Tổng hợp theo window × tenant

~~~sql
SELECT
    run_id,window_id,tenant_id,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS passes,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS failures,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(DISTINCT event_id) FILTER (
        WHERE verdict='FAIL'
    ) AS affected_events,
    COUNT(*) FILTER (
        WHERE verdict='FAIL' AND hard_block
    ) AS hard_findings,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE verdict='PASS'
        )/NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN (
                    'PASS','FAIL','UNKNOWN'
                )
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_rule_results
GROUP BY run_id,window_id,tenant_id
ORDER BY run_id,window_id,tenant_id;
~~~

| Run / scope | PASS | FAIL | N/A | Eligible | Affected | Hard |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **R1 W1/A** | 15 | 5 | 8 | 20 | 3 | 3 |
| **R1 W1/B** | 16 | 5 | 7 | 21 | 3 | 2 |
| **R1 W2/A** | 17 | 3 | 8 | 20 | 3 | 2 |
| **R1 W2/B** | 15 | 6 | 7 | 21 | 3 | 4 |
| **R2 W1/A** | 21 | 0 | 7 | 21 | 0 | 0 |
| **R2 W1/B** | 20 | 1 | 7 | 21 | 1 | 0 |
| **R2 W2/A** | 20 | 1 | 7 | 21 | 1 | 0 |
| **R2 W2/B** | 21 | 0 | 7 | 21 | 0 | 0 |

Mỗi scope có **4 source events ×7=28 verdict rows**. R1 W1/A và W2/A có **8 N/A** do CANCELLED7 + thiếu customer FK1. R1 W1/B, W2/B có **7 N/A**. R2 mọi scope có **7 N/A** từ CANCELLED.

### 8.3. Tổng hợp report theo run không thể lấy trung bình scope rates

~~~sql
SELECT
    run_id,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS failed,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS na,
    COUNT(*) FILTER (
        WHERE verdict IN ('PASS','FAIL','UNKNOWN')
    ) AS eligible,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE verdict='PASS'
        )/NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('PASS','FAIL','UNKNOWN')
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_rule_results
GROUP BY run_id
ORDER BY run_id;
~~~

Kỳ vọng **R1=63/82≈76,83%**, **R2=82/84≈97,62%**. Vì R1 có hai FK N/A thêm, **mẫu số không giống R2**. Khi đánh giá xu hướng cần ghi rõ **bộ rule version, applicability và source composition**; nếu thay version hoặc scope phải làm fixed-policy replay/bridge trước khi kết luận cải thiện.

### 8.4. Clean business records phải tính từ event-level results

~~~sql
WITH per_event AS (
    SELECT
        s.run_id,s.window_id,s.tenant_id,s.event_id,
        s.business_status,
        COUNT(r.rule_id) AS evaluated_rules,
        COUNT(*) FILTER (
            WHERE r.verdict='FAIL'
        ) AS failed_rules,
        COUNT(*) FILTER (
            WHERE r.verdict='UNKNOWN'
        ) AS unknown_rules
    FROM dq_source_orders s
    LEFT JOIN dq_rule_results r
      ON r.run_id=s.run_id
     AND r.window_id=s.window_id
     AND r.tenant_id=s.tenant_id
     AND r.event_id=s.event_id
    GROUP BY
        s.run_id,s.window_id,s.tenant_id,
        s.event_id,s.business_status
)
SELECT
    run_id,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
    ) AS settled_events,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND evaluated_rules=7
          AND failed_rules=0 AND unknown_rules=0
    ) AS clean_settled,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND failed_rules>0
    ) AS affected_settled
FROM per_event
GROUP BY run_id
ORDER BY run_id;
~~~

Kỳ vọng: **R1 12 SETTLED/0 clean/12 affected**, **R2 12 SETTLED/10 clean/2 affected**. Điều kiện `evaluated_rules=7` trong fixture chứng minh count rule rows; production phải so **exact required rule IDs/version/eligibility**, không chỉ count. Một rule bị thay bằng một rule khác vẫn có thể cho cùng số 7.

### 8.5. Truy nguyên nhiều findings trên một record

~~~sql
SELECT
    run_id,window_id,tenant_id,event_id,
    COUNT(*) AS failing_rules,
    ARRAY_AGG(
        rule_id||':'||reason_code
        ORDER BY rule_id
    ) AS findings
FROM dq_findings
GROUP BY run_id,window_id,tenant_id,event_id
HAVING COUNT(*)>=2
ORDER BY run_id,window_id,tenant_id,event_id;
~~~

R1 có các event nhiều findings như **E03 (3), E06 (2), E07 (2), E13 (2), E14 (2), E15 (2)**. Một bản ghi có thể góp nhiều rule violations nhưng chỉ một affected identity. R2 không có event nào đồng thời FAIL hai rules.

### 8.6. Tổng tiền chỉ là thêm một tín hiệu, không thay exact record equality

~~~sql
SELECT
    run_id,
    COUNT(*) AS logical_events,
    SUM(amount_vnd) AS source_amount_vnd,
    SUM(ledger_amount_vnd) AS ledger_amount_vnd,
    SUM(amount_vnd-ledger_amount_vnd)
        AS amount_delta_vnd
FROM dq_source_orders
GROUP BY run_id
ORDER BY run_id;
~~~

Kỳ vọng:

| Run | Source amount_vnd | Ledger amount_vnd | Delta |
| --- | ---: | ---: | ---: |
| R1 | **11.550.000** | **13.600.000** | **-2.050.000** |
| R2 | **13.600.000** | **13.600.000** | **0** |

R1 E03/E07/E14 gây chênh lệch; nhưng **0 total delta cũng không chứng minh không có errors** vì over/under có thể triệt tiêu. Kết luận accuracy phải theo **exact event/ledger evidence**, không chỉ `SUM`. Nếu currency không có normalized value đáng tin, báo tổng UNKNOWN và không công bố số tiền quy đổi không có thẩm quyền.

---

## 9. Source coverage, execution coverage và hai trục quality gate

### 9.1. Tập rule assignments phải được sinh từ approved catalog

~~~sql
CREATE TEMP VIEW dq_expected_assignments AS
SELECT
    s.run_id,s.window_id,s.tenant_id,s.event_id,
    c.rule_id,c.rule_version
FROM dq_source_orders s
JOIN dq_runs r
  ON r.run_id=s.run_id
JOIN dq_rule_catalog c
  ON c.rule_version=r.rule_policy_version;

CREATE TEMP VIEW dq_rule_execution_gaps AS
WITH expected AS (
    SELECT * FROM dq_expected_assignments
),
actual AS (
    SELECT
        run_id,window_id,tenant_id,event_id,
        rule_id,rule_version
    FROM dq_rule_results
)
SELECT 'MISSING_VERDICT' AS issue,* FROM (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
) x
UNION ALL
SELECT 'UNEXPECTED_VERDICT',* FROM (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
) y;
~~~

~~~sql
SELECT issue,COUNT(*) AS issue_count
FROM dq_rule_execution_gaps
GROUP BY issue;

SELECT
    run_id,COUNT(*) AS expected_rule_assignments
FROM dq_expected_assignments
GROUP BY run_id
ORDER BY run_id;
~~~

Kỳ vọng **0 gaps** và **112 expected assignments cho mỗi run**. `COUNT(verdicts)=112` chỉ là điều kiện cần: hai rules bị đánh tráo có thể giữ count nhưng sai identity. Phải so exact key set, version và applicability. Nếu catalog thiếu hẳn rule nhưng metadata báo policy `DQ-v1` vẫn vậy, cả expected và actual có thể cùng thiếu; production cần **signed/frozen rule-catalog version** độc lập với executor.

### 9.2. Đối soát tuyến raw delivery theo exact key

~~~sql
CREATE TEMP VIEW dq_delivery_coverage AS
WITH expected AS (
    SELECT
        m.run_id,m.window_id,m.tenant_id,e.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
),
actual AS (
    SELECT DISTINCT
        run_id,window_id,tenant_id,event_id
    FROM dq_raw_deliveries
),
expected_counts AS (
    SELECT
        e.run_id,
        COUNT(*) AS expected_source_ids,
        COUNT(*) FILTER (
            WHERE EXISTS (
                SELECT 1 FROM actual a
                WHERE a.run_id=e.run_id
                  AND a.window_id=e.window_id
                  AND a.tenant_id=e.tenant_id
                  AND a.event_id=e.event_id
            )
        ) AS received_expected_ids
    FROM expected e
    GROUP BY e.run_id
),
unexpected AS (
    SELECT
        a.run_id,COUNT(*) AS unexpected_ids
    FROM actual a
    LEFT JOIN expected e
      ON e.run_id=a.run_id
     AND e.window_id=a.window_id
     AND e.tenant_id=a.tenant_id
     AND e.event_id=a.event_id
    WHERE e.event_id IS NULL
    GROUP BY a.run_id
),
duplicate_keys AS (
    SELECT run_id,COUNT(*) AS duplicated_delivery_keys
    FROM (
        SELECT
            run_id,window_id,tenant_id,event_id
        FROM dq_raw_deliveries
        GROUP BY run_id,window_id,tenant_id,event_id
        HAVING COUNT(*)>1
    ) duplicates
    GROUP BY run_id
),
physical AS (
    SELECT run_id,COUNT(*) AS raw_deliveries
    FROM dq_raw_deliveries
    GROUP BY run_id
)
SELECT
    r.run_id,
    COALESCE(c.expected_source_ids,0)
        AS expected_source_ids,
    COALESCE(c.received_expected_ids,0)
        AS received_expected_ids,
    COALESCE(c.expected_source_ids,0)
      -COALESCE(c.received_expected_ids,0)
        AS missing_source_ids,
    COALESCE(u.unexpected_ids,0)
        AS unexpected_source_ids,
    COALESCE(d.duplicated_delivery_keys,0)
        AS duplicated_delivery_keys,
    COALESCE(p.raw_deliveries,0)
        AS raw_deliveries
FROM dq_runs r
LEFT JOIN expected_counts c ON c.run_id=r.run_id
LEFT JOIN unexpected u ON u.run_id=r.run_id
LEFT JOIN duplicate_keys d ON d.run_id=r.run_id
LEFT JOIN physical p ON p.run_id=r.run_id;
~~~

~~~sql
SELECT * FROM dq_delivery_coverage ORDER BY run_id;
~~~

| Run | Expected | Received expected | Missing | Unexpected | Duplicate delivery keys | Raw |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **R1** | **16** | **15** | **1** | **1** | **1** | **17** |
| **R2** | **16** | **16** | **0** | **0** | **0** | **16** |

**R1 không thể RECONCILED dù source rule ledger đủ 112 rows.** Tập source records S1 là nguồn authority cho việc chấm; trạng thái pipeline raw `15/16 + extra E99 + retry E05` là issue khác. Trong hệ thật cần thêm partition/offset gap, checksum và source manifest finality; view trên là minh họa exact key của fixture.

### 9.3. Tạo hai trạng thái độc lập: execution state và quality decision

~~~sql
CREATE TEMP VIEW dq_run_quality_report AS
WITH outcomes AS (
    SELECT
        run_id,
        COUNT(*) AS verdict_rows,
        COUNT(*) FILTER (
            WHERE verdict='PASS'
        ) AS pass_count,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
        ) AS fail_count,
        COUNT(*) FILTER (
            WHERE verdict='UNKNOWN'
        ) AS unknown_count,
        COUNT(*) FILTER (
            WHERE verdict='NOT_APPLICABLE'
        ) AS na_count,
        COUNT(*) FILTER (
            WHERE verdict='FAIL' AND hard_block
        ) AS hard_findings,
        COUNT(*) FILTER (
            WHERE verdict='FAIL' AND NOT hard_block
        ) AS soft_findings
    FROM dq_rule_results
    GROUP BY run_id
),
expected AS (
    SELECT run_id,COUNT(*) AS expected_rules
    FROM dq_expected_assignments
    GROUP BY run_id
),
gaps AS (
    SELECT
        run_id,COUNT(*) AS rule_gap_count
    FROM dq_rule_execution_gaps
    GROUP BY run_id
),
finality AS (
    SELECT
        m.run_id,
        BOOL_AND(
            m.finalized_at<=r.assessment_as_of
        ) AS source_manifest_final
    FROM dq_source_manifest m
    JOIN dq_runs r ON r.run_id=m.run_id
    GROUP BY m.run_id
)
SELECT
    r.run_id,r.source_snapshot_id,
    d.expected_source_ids,
    d.received_expected_ids,
    d.missing_source_ids,d.unexpected_source_ids,
    d.duplicated_delivery_keys,
    COALESCE(e.expected_rules,0) AS expected_rules,
    COALESCE(o.verdict_rows,0) AS verdict_rows,
    COALESCE(g.rule_gap_count,0) AS rule_gap_count,
    COALESCE(o.pass_count,0) AS pass_count,
    COALESCE(o.fail_count,0) AS fail_count,
    COALESCE(o.unknown_count,0) AS unknown_count,
    COALESCE(o.na_count,0) AS na_count,
    COALESCE(o.hard_findings,0) AS hard_findings,
    COALESCE(o.soft_findings,0) AS soft_findings,
    CASE
        WHEN COALESCE(f.source_manifest_final,FALSE)=FALSE
          OR d.expected_source_ids=0
          OR d.missing_source_ids>0
          OR d.unexpected_source_ids>0
          OR d.duplicated_delivery_keys>0
          OR COALESCE(e.expected_rules,0)=0
          OR COALESCE(g.rule_gap_count,0)>0
          OR COALESCE(o.verdict_rows,0)
                <>COALESCE(e.expected_rules,0)
          OR a.master_final=FALSE
          OR a.ledger_final=FALSE
            THEN 'HOLD_RECONCILIATION'
        ELSE 'RECONCILED'
    END AS execution_state,
    CASE
        WHEN COALESCE(o.hard_findings,0)>0
            THEN 'BLOCK_PUBLISH'
        WHEN COALESCE(o.unknown_count,0)>0
          OR COALESCE(g.rule_gap_count,0)>0
            THEN 'HOLD_EVIDENCE'
        WHEN COALESCE(o.soft_findings,0)>0
            THEN 'HOLD_SOFT_REVIEW'
        ELSE 'PASS_FULL'
    END AS outcome_only_quality_gate
FROM dq_runs r
JOIN dq_delivery_coverage d ON d.run_id=r.run_id
JOIN dq_authority_state a ON a.run_id=r.run_id
LEFT JOIN expected e ON e.run_id=r.run_id
LEFT JOIN outcomes o ON o.run_id=r.run_id
LEFT JOIN gaps g ON g.run_id=r.run_id
LEFT JOIN finality f ON f.run_id=r.run_id;
~~~

~~~sql
SELECT
    run_id,execution_state,outcome_only_quality_gate,
    expected_source_ids,received_expected_ids,
    expected_rules,verdict_rows,
    hard_findings,soft_findings
FROM dq_run_quality_report
ORDER BY run_id;
~~~

| Run | Execution / delivery | Quality gate từ outcomes | Diễn giải |
| --- | --- | --- | --- |
| **R1** | **HOLD_RECONCILIATION** | **BLOCK_PUBLISH** | Raw thiếu E12/thừa E99/trùng E05, đồng thời có 11 hard findings trên source S1. |
| **R2** | **RECONCILED** | **HOLD_SOFT_REVIEW** | Coverage và hard rules đạt, còn hai SLA findings của E06/E11 cần xử lý theo consumer contract. |

**Không xuất bản chỉ dựa vào `outcome_only_quality_gate`.** Phải kết hợp nó với `execution_state`, quarantine/exclusion policy, owner approvals, consumer acceptance và finality của các nguồn. Một R2 có soft SLA findings **không mặc nhiên phải quarantine**; policy có thể cho phép `PASS_WITH_WARNINGS` sau phê duyệt, vẫn giữ nguyên breach và evidence. Bài để `HOLD_SOFT_REVIEW` nhằm tránh tự phát hành.

### 9.4. Hard failure không được bị điểm trung bình che

Ở R1, pass share **63/82≈76,83%**, nhưng vẫn có **11 hard findings**; đánh giá trung bình không thể “bù” cho một lỗi hard. Ở R2, pass share **82/84≈97,62%**, hard findings0 và full delivery coverage, nhưng **E06/E11 còn SLA breach** và consumer vẫn cần biết. Trọng tâm không phải lấy một ngưỡng phần trăm chung để thay thế mọi rule severity.

**Lưu ý quan trọng về coverage:** view ở phần 9.3 đủ cho fixture vì bảng manifest, source key set và rule assignments đã được kiểm riêng. Production cần đưa **exact manifest parity, rule-catalog integrity và artifact digest** vào gate bất biến, không chỉ so tổng rows hoặc boolean finality.

### 9.5. SQL assertions: kiểm các mốc quan trọng trong một lệnh

Sau khi chạy hết các khối SQL ở phần 5–9, dùng assertion trên **persisted TEMP results** để thất bại thành tín hiệu rõ thay vì chỉ in báo cáo đẹp:

~~~sql
DO $$
DECLARE
    r1 RECORD;
    r2 RECORD;
    rule_gaps bigint;
    finding_r1 bigint;
    finding_r2 bigint;
BEGIN
    SELECT * INTO r1
    FROM dq_run_quality_report WHERE run_id='R1';

    SELECT * INTO r2
    FROM dq_run_quality_report WHERE run_id='R2';

    SELECT COUNT(*) INTO rule_gaps
    FROM dq_rule_execution_gaps;

    SELECT COUNT(*) INTO finding_r1
    FROM dq_findings WHERE run_id='R1';

    SELECT COUNT(*) INTO finding_r2
    FROM dq_findings WHERE run_id='R2';

    IF r1.run_id IS NULL OR r2.run_id IS NULL
        THEN RAISE EXCEPTION 'Expected runs are missing';
    END IF;

    IF rule_gaps<>0 THEN
        RAISE EXCEPTION 'Missing or unexpected rule IDs';
    END IF;

    IF r1.expected_source_ids<>16
       OR r1.received_expected_ids<>15
       OR r1.missing_source_ids<>1
       OR r1.unexpected_source_ids<>1
       OR r1.duplicated_delivery_keys<>1
       OR r1.expected_rules<>112
       OR r1.verdict_rows<>112
       OR r1.pass_count<>63
       OR r1.fail_count<>19
       OR r1.na_count<>30
       OR r1.hard_findings<>11
       OR r1.execution_state<>'HOLD_RECONCILIATION'
       OR r1.outcome_only_quality_gate<>'BLOCK_PUBLISH'
       OR finding_r1<>19 THEN
        RAISE EXCEPTION 'R1 golden assertions failed';
    END IF;

    IF r2.expected_source_ids<>16
       OR r2.received_expected_ids<>16
       OR r2.missing_source_ids<>0
       OR r2.unexpected_source_ids<>0
       OR r2.duplicated_delivery_keys<>0
       OR r2.expected_rules<>112
       OR r2.verdict_rows<>112
       OR r2.pass_count<>82
       OR r2.fail_count<>2
       OR r2.na_count<>28
       OR r2.hard_findings<>0
       OR r2.execution_state<>'RECONCILED'
       OR r2.outcome_only_quality_gate<>'HOLD_SOFT_REVIEW'
       OR finding_r2<>2 THEN
        RAISE EXCEPTION 'R2 golden assertions failed';
    END IF;

    RAISE NOTICE
        'Rule and delivery fixture passes the golden assertions';
END $$;
~~~

Các assertions này bảo vệ **mốc fixture**, không thay exact ID-set parity và source/ref/rule-catalog integrity đã kiểm riêng. Production phải sử dụng source attestation, reproducible snapshots, rule assignment signatures và audit controls, không hardcode kết quả được đo trên target làm điều kiện “đúng”. Khi nguồn hoặc policy cố ý đổi, cần tạo bộ golden mới được owner phê duyệt, không tắt assertions để job chuyển xanh.

---

## 10. So sánh lần đánh giá và giữ lịch sử sửa chữa

### 10.1. Chuyển trạng thái lỗi theo đúng event–rule key

~~~sql
WITH before AS (
    SELECT
        window_id,tenant_id,event_id,
        rule_id,rule_version
    FROM dq_findings WHERE run_id='R1'
),
after AS (
    SELECT
        window_id,tenant_id,event_id,
        rule_id,rule_version
    FROM dq_findings WHERE run_id='R2'
),
transitions AS (
    SELECT
        COALESCE(b.window_id,a.window_id)
            AS window_id,
        COALESCE(b.tenant_id,a.tenant_id)
            AS tenant_id,
        COALESCE(b.event_id,a.event_id)
            AS event_id,
        COALESCE(b.rule_id,a.rule_id)
            AS rule_id,
        CASE
            WHEN b.rule_id IS NOT NULL
             AND a.rule_id IS NULL THEN 'RESOLVED'
            WHEN b.rule_id IS NULL
             AND a.rule_id IS NOT NULL THEN 'NEW'
            ELSE 'STILL_FAILING'
        END AS transition_state
    FROM before b
    FULL OUTER JOIN after a
      ON a.window_id=b.window_id
     AND a.tenant_id=b.tenant_id
     AND a.event_id=b.event_id
     AND a.rule_id=b.rule_id
     AND a.rule_version=b.rule_version
)
SELECT
    transition_state,
    COUNT(*) AS findings
FROM transitions
GROUP BY transition_state
ORDER BY transition_state;
~~~

Kỳ vọng:

| Transition | Số event–rule findings |
| --- | ---: |
| **RESOLVED** | **17** |
| **STILL_FAILING** | **2** |
| **NEW** | **0** |

**E06/RECEIVED_ON_TIME** và **E11/RECEIVED_ON_TIME** vẫn FAIL dù quality khác đã sửa. Đây là tính kịp thời trong **lịch sử gốc**, không phải lỗi pipeline tạo lại mới. Nếu rule version thay đổi, không được gọi việc mất finding là “đã sửa nguồn” khi thực ra đã nới rule.

### 10.2. Danh sách source revisions đã sửa

~~~sql
SELECT
    a.window_id,a.tenant_id,a.event_id,
    a.source_revision AS before_revision,
    b.source_revision AS after_revision,
    a.source_record_ref AS before_ref,
    b.source_record_ref AS after_ref
FROM dq_source_orders a
JOIN dq_source_orders b
  ON b.window_id=a.window_id
 AND b.tenant_id=a.tenant_id
 AND b.event_id=a.event_id
WHERE a.run_id='R1'
  AND b.run_id='R2'
  AND a.source_revision<>b.source_revision
ORDER BY a.event_id;
~~~

Kỳ vọng đúng **9 IDs:** E02, E03, E06, E07, E09, E10, E13, E14, E15. **17 resolved findings không phải 17 source records đã sửa.** E01/E05 là những members duplicate còn lại: thay key của E03/E07 khiến các members ấy chuyển PASS dù bản thân E01/E05 không tăng revision.

### 10.3. Giữ hai loại lịch sử, tránh “chỉ còn bản đúng”

- **Historical rule verdicts:** lưu R1 FAIL và R2 PASS/FAIL với `rule_version/source_revision/evidence_ref`.
- **Incident remediation:** issue OPEN → CORRECTION_APPLIED → RECHECKED → VERIFIED → CLOSED khi đủ consumer acknowledgements; không UPDATE verdict R1.
- **Historical SLA:** received_at E06/E11 bất biến; backfill không đổi thành on-time.
- **Consumer restatement:** nếu S1 từng phát hành, cần chỉ rõ bản S2 thay thế fields/rules nào và phiên bản consumer đã ACK.
- **Exceptions:** nếu owner chấp nhận soft SLA, exception có scope, lý do và expiry, không xóa source finding.

Một run **đã hoàn tất tính toán** có thể phát hiện dữ liệu xấu; một run **đã nhận đủ nguồn** có thể vẫn có cảnh báo SLA. Dùng audit records và policy version để người khác tái lập kết luận.

---

## 11. Java 17: bộ kiểm quy tắc và nguồn độc lập

Mục tiêu của chương trình Java không phải đọc lại summary SQL rồi in ra cùng con số. Java **tự dựng fixture S1/S2**, đánh giá bảy rules theo đúng rule contract, kiểm source manifest/delivery và so finding sets trước/sau. Đây là **oracle logic độc lập ở mức triển khai**; nếu SQL và Java cùng hiểu sai business contract, chúng vẫn có thể khớp, nên nguồn truth và rule policy phải được chủ sở hữu nghiệp vụ phê duyệt.

Lưu đoạn dưới vào tệp Java thử nghiệm **`IntegratedQualityRulesWorkshop.java`** khi thực hành. Worker chỉ viết Markdown của bài học; mã là ví dụ để học viên sao chép/chạy, **không** phải xác nhận Java đã được compile trong môi trường tạo tài liệu.

### 11.1. Chương trình Java 17 hoàn chỉnh

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class IntegratedQualityRulesWorkshop {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    enum Rule {
        CUSTOMER_REQUIRED("COMPLETENESS",true),
        AMOUNT_POSITIVE("VALIDITY",true),
        CURRENCY_ALLOWED("VALIDITY",true),
        LEDGER_MATCH("ACCURACY",true),
        CUSTOMER_FK("CONSISTENCY",true),
        BUSINESS_KEY_UNIQUE("UNIQUENESS",false),
        RECEIVED_ON_TIME("TIMELINESS",false);

        final String dimension;
        final boolean hard;

        Rule(String dimension,boolean hard) {
            this.dimension=dimension;
            this.hard=hard;
        }
    }

    record Event(
        String run,String window,String tenant,
        String id,int n,String status,
        int sourceRevision,String businessKey,
        String customerId,BigDecimal amount,
        BigDecimal ledger,String currency,
        Instant eventAt,Instant receivedAt,
        String sourceRef
    ) {
        boolean settled() {
            return status.equals("SETTLED");
        }
    }

    record EventKey(
        String run,String window,String tenant,String id
    ) {}

    record BusinessKey(
        String run,String window,String tenant,String key
    ) {}

    record Delivery(
        String run,String deliveryId,
        String window,String tenant,String eventId
    ) {}

    record Result(
        String run,String window,String tenant,
        String eventId,Rule rule,Verdict verdict,
        String reason,int sourceRevision,String sourceRef
    ) {}

    record Outcome(Verdict verdict,String reason) {}

    static class Counter {
        long pass,fail,unknown,na,hard,soft;

        void add(Verdict verdict,boolean hardRule) {
            switch (verdict) {
                case PASS -> pass=Math.addExact(pass,1L);
                case FAIL -> {
                    fail=Math.addExact(fail,1L);
                    if (hardRule) {
                        hard=Math.addExact(hard,1L);
                    } else {
                        soft=Math.addExact(soft,1L);
                    }
                }
                case UNKNOWN ->
                    unknown=Math.addExact(unknown,1L);
                case NOT_APPLICABLE ->
                    na=Math.addExact(na,1L);
            }
        }

        long eligible() {
            return Math.addExact(
                Math.addExact(pass,fail),unknown
            );
        }

        long total() {
            return Math.addExact(eligible(),na);
        }

        void merge(Counter other) {
            pass=Math.addExact(pass,other.pass);
            fail=Math.addExact(fail,other.fail);
            unknown=Math.addExact(unknown,other.unknown);
            na=Math.addExact(na,other.na);
            hard=Math.addExact(hard,other.hard);
            soft=Math.addExact(soft,other.soft);
        }
    }

    record DeliveryCoverage(
        int physical,int expected,int receivedExpected,
        int missing,int unexpected,int duplicateKeys
    ) {}

    static void check(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    static String id(int n) {
        return String.format(Locale.ROOT,"E%02d",n);
    }

    static BigDecimal amount(int vnd) {
        return BigDecimal.valueOf(vnd);
    }

    static Event source(String run,int n) {
        String window=n<=8 ? "W1" : "W2";
        String tenant=(n<=4 || n>=9 && n<=12)
            ? "A" : "B";
        String eventId=id(n);
        boolean corrected=run.equals("R2");
        String date=window.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        int receiveMinute=n==6 ? 18
            : n==11 ? 24
            : n==8 ? 30
            : n==14 ? 10 : 5;

        int revision=corrected
            && Set.of(2,3,6,7,9,10,13,14,15).contains(n)
                ? 2 : 1;

        String customerId=
            !corrected && (n==2 || n==10)
                ? null
            : !corrected && n==9 ? "A999"
            : !corrected && n==13 ? "B999"
            : tenant.equals("A") ? "A01" : "B01";

        BigDecimal amountVnd=
            !corrected && n==3 ? amount(-300000)
            : !corrected && n==7 ? amount(650000)
            : !corrected && n==14 ? amount(0)
            : amount(n*100000);

        String currency=
            !corrected && n==6 ? "XXX"
            : !corrected && n==15 ? "EUR"
            : "VND";

        String businessKey=
            corrected && Set.of(3,7,15).contains(n)
                ? "ORD-"+eventId
            : n==1 || n==3 ? "DUP-W1-A"
            : n==5 || n==7 ? "DUP-W1-B"
            : n==13 || n==15 ? "DUP-W2-B"
            : "ORD-"+eventId;

        String status=Set.of(4,8,12,16).contains(n)
            ? "CANCELLED" : "SETTLED";

        return new Event(
            run,window,tenant,eventId,n,status,
            revision,businessKey,customerId,
            amountVnd,amount(n*100000),currency,
            Instant.parse(date+"T02:00:00Z"),
            Instant.parse(
                date+"T02:"
                +String.format(
                    Locale.ROOT,"%02d",receiveMinute
                )+":00Z"
            ),
            "source:"+run+":"+eventId+":rev"+revision
        );
    }

    static List<Event> sourceSnapshots() {
        List<Event> source=new ArrayList<>();
        for (String run:List.of("R1","R2")) {
            for (int n=1;n<=16;n++) {
                source.add(source(run,n));
            }
        }
        return List.copyOf(source);
    }

    // Independent expected IDs, not computed by counting
    // the deliveries the evaluator happened to receive.
    static Map<String,Set<String>> manifest() {
        Map<String,Set<String>> m=new TreeMap<>();
        for (String run:List.of("R1","R2")) {
            m.put(run+"|W1|A",
                Set.of("E01","E02","E03","E04"));
            m.put(run+"|W1|B",
                Set.of("E05","E06","E07","E08"));
            m.put(run+"|W2|A",
                Set.of("E09","E10","E11","E12"));
            m.put(run+"|W2|B",
                Set.of("E13","E14","E15","E16"));
        }
        return Map.copyOf(m);
    }

    static String scope(String run,String window,
                        String tenant) {
        return run+"|"+window+"|"+tenant;
    }

    static String scope(Event e) {
        return scope(e.run(),e.window(),e.tenant());
    }

    static EventKey eventKey(Event e) {
        return new EventKey(
            e.run(),e.window(),e.tenant(),e.id()
        );
    }

    static Map<BusinessKey,Integer> uniquenessIndex(
        List<Event> source
    ) {
        Map<BusinessKey,Integer> counts=new HashMap<>();
        for (Event e:source) {
            if (!e.settled()) continue;
            BusinessKey key=new BusinessKey(
                e.run(),e.window(),e.tenant(),
                e.businessKey()
            );
            counts.merge(
                key,1,Math::addExact
            );
        }
        return counts;
    }

    static Outcome result(Verdict v,String reason) {
        return new Outcome(v,reason);
    }

    static Outcome evaluate(
        Event e,Rule rule,
        Map<BusinessKey,Integer> groupCounts,
        boolean masterFinal,boolean ledgerFinal
    ) {
        if (!e.settled()) {
            return result(
                Verdict.NOT_APPLICABLE,"OUT_OF_SCOPE"
            );
        }

        return switch (rule) {
            case CUSTOMER_REQUIRED -> {
                boolean missing=e.customerId()==null
                    || e.customerId().isBlank();
                yield missing
                    ? result(Verdict.FAIL,"CUSTOMER_MISSING")
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case AMOUNT_POSITIVE -> {
                boolean bad=e.amount()==null
                    || e.amount().signum()<=0;
                yield bad
                    ? result(Verdict.FAIL,"AMOUNT_NOT_POSITIVE")
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case CURRENCY_ALLOWED -> {
                boolean bad=e.currency()==null
                    || !Set.of("VND","USD")
                        .contains(e.currency());
                yield bad
                    ? result(Verdict.FAIL,"CURRENCY_NOT_ALLOWED")
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case LEDGER_MATCH -> {
                if (!ledgerFinal || e.ledger()==null) {
                    yield result(
                        Verdict.UNKNOWN,"LEDGER_NOT_FINAL"
                    );
                }
                boolean bad=e.amount()==null
                    || e.amount().compareTo(e.ledger())!=0;
                yield bad
                    ? result(
                        Verdict.FAIL,"AMOUNT_LEDGER_MISMATCH"
                    )
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case CUSTOMER_FK -> {
                if (e.customerId()==null
                    || e.customerId().isBlank()) {
                    yield result(
                        Verdict.NOT_APPLICABLE,
                        "NO_PARENT_KEY"
                    );
                }
                if (!masterFinal) {
                    yield result(
                        Verdict.UNKNOWN,"MASTER_NOT_FINAL"
                    );
                }
                boolean parentValid=
                    e.tenant().equals("A")
                        && e.customerId().equals("A01")
                    || e.tenant().equals("B")
                        && e.customerId().equals("B01");
                yield parentValid
                    ? result(Verdict.PASS,"CHECK_OK")
                    : result(Verdict.FAIL,"PARENT_NOT_FOUND");
            }

            case BUSINESS_KEY_UNIQUE -> {
                BusinessKey key=new BusinessKey(
                    e.run(),e.window(),
                    e.tenant(),e.businessKey()
                );
                boolean duplicated=
                    groupCounts.getOrDefault(key,0)>1;
                yield duplicated
                    ? result(
                        Verdict.FAIL,"DUPLICATE_BUSINESS_KEY"
                    )
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case RECEIVED_ON_TIME -> {
                if (e.eventAt()==null
                    || e.receivedAt()==null) {
                    yield result(
                        Verdict.UNKNOWN,"TIME_EVIDENCE_MISSING"
                    );
                }
                boolean late=e.receivedAt().isAfter(
                    e.eventAt().plus(
                        Duration.ofMinutes(10)
                    )
                );
                yield late
                    ? result(Verdict.FAIL,"SLA_LATE_ARRIVAL")
                    : result(Verdict.PASS,"CHECK_OK");
            }
        };
    }

    static List<Result> evaluateAll(List<Event> source) {
        Map<BusinessKey,Integer> grouped=
            uniquenessIndex(source);
        List<Result> rows=new ArrayList<>();

        for (Event e:source) {
            for (Rule rule:Rule.values()) {
                Outcome outcome=evaluate(
                    e,rule,grouped,true,true
                );
                rows.add(new Result(
                    e.run(),e.window(),e.tenant(),e.id(),
                    rule,outcome.verdict(),outcome.reason(),
                    e.sourceRevision(),e.sourceRef()
                ));
            }
        }
        return List.copyOf(rows);
    }

    static void verifySourceManifest(
        List<Event> source,
        Map<String,Set<String>> expected
    ) {
        Map<String,Set<String>> unmatched=new HashMap<>();
        expected.forEach(
            (key,ids)->unmatched.put(
                key,new HashSet<>(ids)
            )
        );

        for (Event e:source) {
            Set<String> current=unmatched.get(scope(e));
            check(
                current!=null && current.remove(e.id()),
                "SOURCE_MISSING_UNEXPECTED_OR_DUPLICATE"
            );
        }
        for (Set<String> remaining:unmatched.values()) {
            check(remaining.isEmpty(),"SOURCE_MANIFEST_GAP");
        }
    }

    static List<Delivery> deliveries(
        List<Event> source
    ) {
        List<Delivery> deliveries=new ArrayList<>();
        for (Event e:source) {
            if (e.run().equals("R1")
                && e.id().equals("E12")) continue;

            deliveries.add(new Delivery(
                e.run(),"raw-"+e.id(),
                e.window(),e.tenant(),e.id()
            ));
        }

        deliveries.add(new Delivery(
            "R1","retry-E05","W1","B","E05"
        ));
        deliveries.add(new Delivery(
            "R1","raw-E99","W2","B","E99"
        ));

        return List.copyOf(deliveries);
    }

    static DeliveryCoverage deliveryCoverage(
        String run,List<Delivery> deliveries,
        Map<String,Set<String>> expected
    ) {
        Map<String,Integer> seen=new HashMap<>();
        int physical=0;
        Set<String> unexpected=new HashSet<>();

        for (Delivery d:deliveries) {
            if (!d.run().equals(run)) continue;
            physical++;

            String scope=scope(
                d.run(),d.window(),d.tenant()
            );
            String key=scope+"|"+d.eventId();
            seen.merge(key,1,Integer::sum);

            if (!expected.getOrDefault(
                    scope,Set.of()).contains(d.eventId())) {
                unexpected.add(key);
            }
        }

        int expectedIds=0;
        int receivedExpected=0;
        int missing=0;

        for (Map.Entry<String,Set<String>> entry:
                expected.entrySet()) {
            if (!entry.getKey().startsWith(run+"|"))
                continue;

            for (String eventId:entry.getValue()) {
                expectedIds++;
                String key=entry.getKey()+"|"+eventId;
                if (seen.containsKey(key)) {
                    receivedExpected++;
                } else {
                    missing++;
                }
            }
        }

        int duplicatedDeliveryKeys=(int)seen.values()
            .stream().filter(n->n>1).count();

        return new DeliveryCoverage(
            physical,expectedIds,receivedExpected,
            missing,unexpected.size(),duplicatedDeliveryKeys
        );
    }

    static Counter count(
        List<Result> rows,String run,Rule rule
    ) {
        Counter c=new Counter();
        for (Result r:rows) {
            if (!r.run().equals(run)) continue;
            if (rule!=null && r.rule()!=rule) continue;
            c.add(r.verdict(),r.rule().hard);
        }
        return c;
    }

    static Counter countScope(
        List<Result> rows,String run,
        String window,String tenant
    ) {
        Counter c=new Counter();
        for (Result r:rows) {
            if (r.run().equals(run)
                && r.window().equals(window)
                && r.tenant().equals(tenant)) {
                c.add(r.verdict(),r.rule().hard);
            }
        }
        return c;
    }

    static void checkScope(
        List<Result> results,
        String run,String window,String tenant,
        long pass,long fail,long na,long hard
    ) {
        Counter c=countScope(results,run,window,tenant);
        check(
            c.total()==28
                && c.pass==pass
                && c.fail==fail
                && c.na==na
                && c.unknown==0
                && c.hard==hard,
            "SCOPE_GOLDEN_"+run+"_"+window+"_"+tenant
        );
    }

    static void checkRule(
        List<Result> results,String run,
        Rule rule,long pass,long fail,long na
    ) {
        Counter c=count(results,run,rule);
        check(
            c.total()==16 && c.pass==pass
                && c.fail==fail && c.na==na
                && c.unknown==0,
            "RULE_GOLDEN_"+run+"_"+rule
        );
    }

    static String businessFindingKey(Result r) {
        return r.window()+"|"+r.tenant()
            +"|"+r.eventId()+"|"+r.rule().name();
    }

    static Set<String> findingSet(
        List<Result> rows,String run
    ) {
        Set<String> result=new TreeSet<>();
        for (Result r:rows) {
            if (r.run().equals(run)
                && r.verdict()==Verdict.FAIL) {
                check(
                    result.add(businessFindingKey(r)),
                    "DUPLICATE_FINDING"
                );
            }
        }
        return result;
    }

    static long amountSum(
        List<Event> events,String run,
        boolean ledger
    ) {
        long value=0;
        for (Event e:events) {
            if (!e.run().equals(run)) continue;
            value=Math.addExact(
                value,
                (ledger ? e.ledger() : e.amount())
                    .longValueExact()
            );
        }
        return value;
    }

    static String rate(long pass,long eligible) {
        if (eligible==0) return "NO_ELIGIBLE";
        return BigDecimal.valueOf(pass)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(eligible),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    static void verifyGoldenRules(
        List<Result> rows
    ) {
        checkRule(
            rows,"R1",Rule.CUSTOMER_REQUIRED,10,2,4
        );
        checkRule(
            rows,"R1",Rule.AMOUNT_POSITIVE,10,2,4
        );
        checkRule(
            rows,"R1",Rule.CURRENCY_ALLOWED,10,2,4
        );
        checkRule(
            rows,"R1",Rule.LEDGER_MATCH,9,3,4
        );
        checkRule(
            rows,"R1",Rule.CUSTOMER_FK,8,2,6
        );
        checkRule(
            rows,"R1",Rule.BUSINESS_KEY_UNIQUE,6,6,4
        );
        checkRule(
            rows,"R1",Rule.RECEIVED_ON_TIME,10,2,4
        );

        checkRule(
            rows,"R2",Rule.CUSTOMER_REQUIRED,12,0,4
        );
        checkRule(
            rows,"R2",Rule.AMOUNT_POSITIVE,12,0,4
        );
        checkRule(
            rows,"R2",Rule.CURRENCY_ALLOWED,12,0,4
        );
        checkRule(
            rows,"R2",Rule.LEDGER_MATCH,12,0,4
        );
        checkRule(
            rows,"R2",Rule.CUSTOMER_FK,12,0,4
        );
        checkRule(
            rows,"R2",Rule.BUSINESS_KEY_UNIQUE,12,0,4
        );
        checkRule(
            rows,"R2",Rule.RECEIVED_ON_TIME,10,2,4
        );

        checkScope(rows,"R1","W1","A",15,5,8,3);
        checkScope(rows,"R1","W1","B",16,5,7,2);
        checkScope(rows,"R1","W2","A",17,3,8,2);
        checkScope(rows,"R1","W2","B",15,6,7,4);

        checkScope(rows,"R2","W1","A",21,0,7,0);
        checkScope(rows,"R2","W1","B",20,1,7,0);
        checkScope(rows,"R2","W2","A",20,1,7,0);
        checkScope(rows,"R2","W2","B",21,0,7,0);
    }

    public static void main(String[] args) {
        List<Event> source=sourceSnapshots();
        Map<String,Set<String>> expected=manifest();

        check(source.size()==32,"TWO_SOURCE_SNAPSHOTS");
        verifySourceManifest(source,expected);

        List<Delivery> raw=deliveries(source);
        DeliveryCoverage r1Delivery=
            deliveryCoverage("R1",raw,expected);
        DeliveryCoverage r2Delivery=
            deliveryCoverage("R2",raw,expected);

        check(
            r1Delivery.physical()==17
                && r1Delivery.expected()==16
                && r1Delivery.receivedExpected()==15
                && r1Delivery.missing()==1
                && r1Delivery.unexpected()==1
                && r1Delivery.duplicateKeys()==1,
            "R1_INCOMPLETE_DELIVERY"
        );
        check(
            r2Delivery.physical()==16
                && r2Delivery.expected()==16
                && r2Delivery.receivedExpected()==16
                && r2Delivery.missing()==0
                && r2Delivery.unexpected()==0
                && r2Delivery.duplicateKeys()==0,
            "R2_RECONCILED_DELIVERY"
        );

        List<Result> evaluated=evaluateAll(source);
        check(evaluated.size()==224,"EXPECTED_VERDICTS");
        Set<String> resultKeys=new HashSet<>();
        for (Result r:evaluated) {
            String key=r.run()+"|"+businessFindingKey(r);
            check(
                resultKeys.add(key),
                "DUPLICATE_RUN_EVENT_RULE_RESULT"
            );
        }

        Counter r1=count(evaluated,"R1",null);
        Counter r2=count(evaluated,"R2",null);

        check(
            r1.total()==112 && r1.pass==63
            && r1.fail==19 && r1.na==30
            && r1.unknown==0 && r1.eligible()==82
            && r1.hard==11 && r1.soft==8,
            "R1_GLOBAL_RULES"
        );
        check(
            r2.total()==112 && r2.pass==82
            && r2.fail==2 && r2.na==28
            && r2.unknown==0 && r2.eligible()==84
            && r2.hard==0 && r2.soft==2,
            "R2_GLOBAL_RULES"
        );

        verifyGoldenRules(evaluated);

        Set<String> f1=findingSet(evaluated,"R1");
        Set<String> f2=findingSet(evaluated,"R2");

        Set<String> resolved=new TreeSet<>(f1);
        resolved.removeAll(f2);

        Set<String> persistent=new TreeSet<>(f1);
        persistent.retainAll(f2);

        Set<String> newFindings=new TreeSet<>(f2);
        newFindings.removeAll(f1);

        check(
            f1.size()==19 && f2.size()==2
            && resolved.size()==17
            && persistent.size()==2
            && newFindings.isEmpty(),
            "FINDING_TRANSITIONS"
        );
        check(
            persistent.equals(Set.of(
                "W1|B|E06|RECEIVED_ON_TIME",
                "W2|A|E11|RECEIVED_ON_TIME"
            )),
            "LATE_HISTORY_RETAINED"
        );

        Set<String> corrected=new TreeSet<>();
        for (int n=1;n<=16;n++) {
            Event before=source("R1",n);
            Event after=source("R2",n);
            if (after.sourceRevision()!=before.sourceRevision()) {
                corrected.add(id(n));
            }
        }
        check(
            corrected.equals(Set.of(
                "E02","E03","E06","E07","E09",
                "E10","E13","E14","E15"
            )),
            "SOURCE_REVISIONS"
        );

        check(
            amountSum(source,"R1",false)==11550000L
            && amountSum(source,"R2",false)==13600000L
            && amountSum(source,"R1",true)==13600000L
            && amountSum(source,"R2",true)==13600000L,
            "SOURCE_LEDGER_AMOUNTS"
        );

        // Fault-injection semantics independent of final fixture.
        Event e01=source("R1",1);
        Map<BusinessKey,Integer> groups=
            uniquenessIndex(source);

        check(
            evaluate(
                e01,Rule.LEDGER_MATCH,groups,true,false
            ).verdict()==Verdict.UNKNOWN,
            "UNFINALIZED_LEDGER_IS_UNKNOWN"
        );
        check(
            evaluate(
                e01,Rule.CUSTOMER_FK,groups,false,true
            ).verdict()==Verdict.UNKNOWN,
            "UNFINALIZED_MASTER_IS_UNKNOWN"
        );

        Event e02=source("R1",2);
        check(
            evaluate(
                e02,Rule.CUSTOMER_FK,groups,true,true
            ).verdict()==Verdict.NOT_APPLICABLE,
            "FK_WITHOUT_CUSTOMER_IS_NA"
        );

        Event e08=source("R1",8);
        check(
            evaluate(
                e08,Rule.RECEIVED_ON_TIME,
                groups,true,true
            ).verdict()==Verdict.NOT_APPLICABLE,
            "CANCELLED_TIMELINESS_IS_NA"
        );

        Event e14=source("R1",14);
        check(
            evaluate(
                e14,Rule.RECEIVED_ON_TIME,
                groups,true,true
            ).verdict()==Verdict.PASS,
            "SLA_BOUNDARY_INCLUSIVE"
        );

        System.out.printf(
            Locale.ROOT,
            "R1 RAW=%d RECEIVED_EXPECTED=%d/%d "
            +"MISSING=%d EXTRA=%d RETRY_KEYS=%d%n",
            r1Delivery.physical(),
            r1Delivery.receivedExpected(),
            r1Delivery.expected(),
            r1Delivery.missing(),
            r1Delivery.unexpected(),
            r1Delivery.duplicateKeys()
        );
        System.out.printf(
            Locale.ROOT,
            "R2 RAW=%d RECEIVED_EXPECTED=%d/%d "
            +"MISSING=%d EXTRA=%d RETRY_KEYS=%d%n",
            r2Delivery.physical(),
            r2Delivery.receivedExpected(),
            r2Delivery.expected(),
            r2Delivery.missing(),
            r2Delivery.unexpected(),
            r2Delivery.duplicateKeys()
        );
        System.out.printf(
            Locale.ROOT,
            "R1 VERDICTS=%d PASS=%d FAIL=%d N_A=%d "
            +"ELIGIBLE=%d HARD=%d RATE=%s%n",
            r1.total(),r1.pass,r1.fail,r1.na,
            r1.eligible(),r1.hard,
            rate(r1.pass,r1.eligible())
        );
        System.out.printf(
            Locale.ROOT,
            "R2 VERDICTS=%d PASS=%d FAIL=%d N_A=%d "
            +"ELIGIBLE=%d HARD=%d RATE=%s%n",
            r2.total(),r2.pass,r2.fail,r2.na,
            r2.eligible(),r2.hard,
            rate(r2.pass,r2.eligible())
        );
        System.out.printf(
            Locale.ROOT,
            "FINDINGS RESOLVED=%d STILL_FAILING=%d "
            +"NEW=%d CORRECTED_SOURCE_IDS=%d%n",
            resolved.size(),persistent.size(),
            newFindings.size(),corrected.size()
        );
        System.out.println(
            "ALL_INTEGRATED_DQ_ASSERTIONS_PASS"
        );
    }
}
~~~

### 11.2. Kết quả kỳ vọng và cách đọc

~~~text
R1 RAW=17 RECEIVED_EXPECTED=15/16 MISSING=1 EXTRA=1 RETRY_KEYS=1
R2 RAW=16 RECEIVED_EXPECTED=16/16 MISSING=0 EXTRA=0 RETRY_KEYS=0
R1 VERDICTS=112 PASS=63 FAIL=19 N_A=30 ELIGIBLE=82 HARD=11 RATE=76.83%
R2 VERDICTS=112 PASS=82 FAIL=2 N_A=28 ELIGIBLE=84 HARD=0 RATE=97.62%
FINDINGS RESOLVED=17 STILL_FAILING=2 NEW=0 CORRECTED_SOURCE_IDS=9
ALL_INTEGRATED_DQ_ASSERTIONS_PASS
~~~

Trong một môi trường Java 17 thử nghiệm, có thể kiểm bằng:

~~~text
javac -encoding UTF-8 IntegratedQualityRulesWorkshop.java
java IntegratedQualityRulesWorkshop
~~~

Java sử dụng nguồn dữ liệu **sinh trong code**, không kết nối PostgreSQL; việc khớp các assertions là kiểm logic của fixture, **không** chứng nhận benchmark, chữ ký nguồn, đầy đủ authority của dữ liệu thật hay quyền phát hành. Các record được giữ trong `List` để tiện đối chiếu bài học; với dữ liệu lớn cần **streaming batches, keyed state có giới hạn, immutable source checkpoints và durable findings store**, không nạp tất cả source vào heap.

### 11.3. So sánh semantics và giới hạn Java/SQL

| Vấn đề | Java 17 | PostgreSQL | Yêu cầu |
| --- | --- | --- | --- |
| Đơn vị tiền | `BigDecimal.compareTo` | `numeric IS DISTINCT FROM` | Cùng normalized currency và authority. |
| Trắng/NULL | `String.isBlank()` | `BTRIM(x)='' OR x IS NULL` | Golden tests Unicode normalization. |
| Timezone | `Instant` UTC | `timestamptz` | So cùng event/received instants. |
| SLA boundary | `isAfter(deadline)` | `received_at > event_time+10m` | Đúng bằng 10 phút = PASS. |
| Business key | `BusinessKey` record | `PARTITION BY run/window/tenant/key` | Same namespace và source revisions. |
| Master FK | Tenant A01/B01 giả lập | Effective-dated master table | Source/reference authority final. |
| Missing master | `UNKNOWN` | `master_final=false ⇒ UNKNOWN` | Không tự PASS/FAIL. |
| Event không applicable | N/A | N/A | Không tính vào eligible denominator. |
| Missing result row | Check expected counts/keys | `dq_rule_execution_gaps` | Không suy 0 FAIL nghĩa là 100% PASS. |
| Error history | Sets R1/R2 | Full outer join findings | Giữ old source/run revisions. |

**Lưu ý:** Java demo kiểm existence parent bằng một whitelist giả định thay vì JOIN effective-dated master, vì vậy không tự chứng nhận semantics temporal FK trong trường hợp master có nhiều hiệu lực/chồng khoảng. Khi triển khai thật cần reference service/table versioned và boundary tests; chỉ được coi hai implementation tương đương trên **fixture đã khai báo**.

### 11.4. Không để tối ưu bộ nhớ làm sai kết quả

- Bộ đếm theo `(run,window,tenant,rule)` có thể là O(G), nhưng `GROUPING_BY(...toList())` giữ mọi records O(N).
- `BUSINESS_KEY_UNIQUE` cần biết **mọi member trong cùng group**; không đánh PASS cho member đầu nếu chưa có global group count.
- Dùng `long` và `Math.addExact` cho số đếm, `BigDecimal` cho tiền; không lấy trung bình phần trăm đã làm tròn.
- Với nhiều workers, ưu tiên **thread-confined counters + merge** và partition theo source identity; không dùng `HashMap` mutable chia sẻ không khóa.
- Retry cần idempotency; cộng partial counters của cùng source partition hai lần là double count.
- Fault-injection với missing source, missing rule, stale reference hoặc late correction phải dẫn đến HOLD/re-evaluation, không để metric có vẻ tốt hơn do bỏ dữ liệu.
- Với identity cardinality lớn, dùng external keyed state/dedup/index, phân vùng/spill và checkpoint; không giữ map `event_id→entire payload` vô hạn.
- Sample top-K chỉ để điều tra; full findings phải lưu trong kho có quyền truy cập và retention.

---

## 12. Điều tra findings và mẫu lỗi có giới hạn

### 12.1. Truy vết từ báo cáo đến một business event

Một kết quả DQ có thể kiểm toán cần đường dẫn:

`run_id → source snapshot → window/tenant/event → rule/version → verdict/reason → source_revision/ref → authority → owner/action`.

Ví dụ R1/E03 có **ba findings**: `AMOUNT_POSITIVE/AMOUNT_NOT_POSITIVE`, `LEDGER_MATCH/AMOUNT_LEDGER_MISMATCH` và `BUSINESS_KEY_UNIQUE/DUPLICATE_BUSINESS_KEY`. R2/E03 PASS cả ba, nhưng **không được cập nhật/xóa bản ghi FAIL lịch sử R1**. E01 cũng chuyển uniqueness FAIL→PASS do E03 đổi business key, dù revision E01 không thay.

### 12.2. Mẫu điều tra chỉ là tập con của full findings

~~~sql
WITH affected AS (
    SELECT
        run_id,window_id,tenant_id,event_id,
        COUNT(*) AS finding_count,
        COUNT(*) FILTER (
            WHERE hard_block
        ) AS hard_finding_count,
        ARRAY_AGG(
            rule_id||':'||reason_code
            ORDER BY rule_id
        ) AS reason_refs
    FROM dq_findings
    GROUP BY run_id,window_id,tenant_id,event_id
),
ranked AS (
    SELECT
        a.*,
        ROW_NUMBER() OVER (
            PARTITION BY run_id,window_id,tenant_id
            ORDER BY
                hard_finding_count DESC,
                finding_count DESC,
                event_id
        ) AS sample_rank
    FROM affected a
)
SELECT
    run_id,window_id,tenant_id,
    sample_rank,event_id,
    finding_count,hard_finding_count,reason_refs
FROM ranked
WHERE sample_rank<=2
ORDER BY run_id,window_id,tenant_id,sample_rank;
~~~

| Run/scope | Sample #1 | Sample #2 | Linked findings |
| --- | --- | --- | ---: |
| R1 W1/A | E03 (3, hard2) | E02 (1, hard1) | **4** |
| R1 W1/B | E06 (2, hard1) | E07 (2, hard1) | **4** |
| R1 W2/A | E09 (1, hard1) | E10 (1, hard1) | **2** |
| R1 W2/B | E14 (2, hard2) | E13 (2, hard1) | **4** |
| R2 W1/B | E06 (late) | — | **1** |
| R2 W2/A | E11 (late) | — | **1** |
| **Tổng** | **10 sampled events** | | **16 linked findings** |

Có **8 samples của R1 liên kết 14/19 findings**, và **2 samples của R2 liên kết cả 2/2 findings**. Các findings còn lại vẫn phải nằm trong full ledger. Top-risk sample có **selection bias**, không được dùng để ước lượng tỷ lệ population hoặc bỏ qua rare hard failures.

### 12.3. Hành động khác nhau theo loại kết quả

| Loại | Bằng chứng | Cách xử lý |
| --- | --- | --- |
| Verified hard FAIL | Rule result + finalized source truth | Quarantine affected records hoặc block scope theo policy. |
| Soft FAIL | Timeliness/uniqueness theo fixture | Giữ warning, review, consumer approval; không tự xóa. |
| UNKNOWN | Ledger/master/time source chưa final | HOLD_EVIDENCE, chờ source truth; không tạo PASS giả. |
| NOT_APPLICABLE | CANCELLED hoặc thiếu FK key | Giữ N/A, kiểm rule khác vẫn chạy. |
| NOT_EVALUATED | Expected event×rule nhưng không có verdict row | HOLD_RULE_EXECUTION, replay/rebuild. |
| Missing raw ID | Manifest ID không thấy trong deliveries | Idempotent backfill, re-reconcile. |
| Unexpected raw ID | E99 ngoài manifest | Isolate, audit, không tăng expected count. |
| Retry physical duplicate | E05 được nhận lại | Dedup current projection; giữ raw arrival evidence. |
| Corrected source | E03 source revision2 | Đánh giá run mới; không update verdict R1. |

Ở R1, dù đã chấm được 112 rule outcomes trên frozen source snapshot, target ingestion vẫn **thiếu E12**. Không thể công bố R1 cho consumer từ dữ liệu raw chưa đủ. Ở R2, coverage đầy đủ nhưng E06/E11 vẫn soft late; release cần policy exception/approval nếu muốn cho phép warnings.

### 12.4. Audit, security và trách nhiệm

Một verdict/finding nên lưu `evaluation_id,source_snapshot_id,manifest_ref,rule_id,rule_version,reference_version,source_revision,source_record_ref,assessment_as_of,actor,decision`. Source refs có thể tiết lộ thông tin nhạy cảm nếu dùng trực tiếp email/customer ID; nên dùng opaque identifiers, tenant-scoped access, encryption và retention phù hợp.

Quyền nên tách: **source owner** chứng nhận manifest/corrections; **rule owner** duyệt predicate và mức HARD/SOFT; **steward** thẩm định findings/quarantine; **on-call** vận hành replay theo plan; **consumer owner** phê duyệt partial release và ACK; **security/privacy** kiểm tenant isolation, PII và deletion. Người chạy job không mặc nhiên có quyền đổi rule severity hoặc xóa findings lịch sử.

---

## 13. Thiết kế vận hành từ bài thực hành

### 13.1. Luồng đánh giá có quality gate

~~~mermaid
flowchart TD
    A["Frozen source snapshot + independent manifest"] --> B["Exact identity, source revision, delivery checks"]
    C["Approved rule catalog + authority snapshots"] --> D["Applicability and rule evaluation"]
    B --> D
    D --> E["Full event-rule verdicts and findings"]
    E --> F["Counters with explicit denominators"]
    E --> G["Bounded triage sample"]
    B --> H["Exact missing, unexpected, duplicate deliveries"]
    F --> I{"Source and rule execution complete?"}
    H --> I
    I -->|No| J["HOLD_RECONCILIATION"]
    I -->|Yes| K{"Any verified hard findings?"}
    K -->|Yes| L["BLOCK_PUBLISH / quarantine"]
    K -->|No| M{"Unknown or soft findings?"}
    M -->|Yes| N["HOLD_EVIDENCE / SOFT_REVIEW"]
    M -->|No| O["PASS_FULL subject to release contract"]
    G --> P["RCA + correction plan + audit"]
    P --> A
~~~

### 13.2. Bảng/contract cần giữ trong triển khai thật

| Entity | Grain | Điểm cần bảo vệ |
| --- | --- | --- |
| `rule_catalog` | rule_id,rule_version | Immutable semantics, effective interval, approved owner. |
| `source_manifest` | snapshot,partition | Source-finalized expected IDs, offsets, checksum. |
| `evaluation_run` | run_id | Source/policy/reference/evaluator versions và assessment time. |
| `rule_result` | run,tenant,window,event,rule,version | Một verdict/unit, status+reason+evidence, append-only. |
| `finding` | run,tenant,window,event,rule,version | Full FAIL occurrences, không chỉ sampled. |
| `group_metric` | run,group_key | Raw pass/fail/unknown/N/A, source coverage, distinct affected. |
| `incident` | issue_id,revision | Correction/verification run, owner/approval/consumer ACK. |
| `outbox` | correction_id,consumer | Versioned notification, retry/idempotency. |

**PRIMARY KEY chỉ chống trùng khóa, không ngăn UPDATE/DELETE**. Audit integrity cần separation of duties, append-only enforcement, protected storage và retention. Raw payload có thể nhạy cảm; không đưa nguyên tài liệu hoặc định danh cá nhân vào metric labels.

### 13.3. Kiểm khác biệt SQL/Java trên các trường hợp biên

| Chủ đề | Golden case |
| --- | --- |
| NULL/blank | `String.isBlank` của Java vs `BTRIM` trong SQL, cần contract Unicode. |
| Decimal | `BigDecimal.compareTo` vs PostgreSQL `numeric`; cùng currency unit. |
| Temporal FK | Parent đúng tenant, hiệu lực tại event time; source master final. |
| Event time | `Instant` và `timestamptz`, không dùng local timezone mặc định. |
| Deadline | E14 đến đúng +10 phút ⇒ PASS; E06/E11 >10 phút ⇒ FAIL. |
| Applicability | CANCELLED/E08 dù nhận +30 phút ⇒ timeliness N/A trong fixture. |
| Missing customer | E02/E10 R1 Required FAIL nhưng FK N/A. |
| Accuracy authority | Ledger chưa final ⇒ UNKNOWN, không PASS. |
| Uniqueness | Cả hai members duplicate group phải FAIL, kể cả member đến trước. |
| Retry | E05 raw delivery×2 không làm thành source event thứ hai. |
| Correction | R1 FAIL ledger giữ nguyên dù R2 corrected. |
| Gate | R1 incomplete+hard, R2 reconciled+soft warnings. |

Cần so **từng event×rule verdict/reason**, không chỉ cùng tổng 19 FAIL. Hai hệ thống có thể cùng tổng nhưng gán sai những IDs khác nhau; business owner phải xác nhận oracle.

### 13.4. Quản lý bộ nhớ và tính nhất quán khi scale

Với `N` events, `G` group keys báo cáo và `K` distinct business keys cần kiểm uniqueness:

- `groupingBy(key,toList())` giữ O(N) event references; nếu chỉ cần tổng, dùng counters `Map<GroupKey,Counter>` O(G).
- `BUSINESS_KEY_UNIQUE` vẫn cần **exact keyed state** O(K) hoặc external sorting/DB index/state store; group counts O(G) không đủ chứng minh non-duplicate.
- `PriorityQueue(K)` có thể giữ mẫu top-K bounded, nhưng **mọi findings** phải được stream ra durable sink.
- Dùng `long`/`Math.addExact` cho counters, `BigDecimal` cho tiền và raw numerator/denominator; không trung bình tỷ lệ đã round.
- Chia workloads thành **disjoint source identity partitions** và merge counters; không double count khi retry hoặc ghi cùng event ở hai workers.
- Nếu source UPDATE/DELETE hoặc late correction, phải retract old verdict contributions, re-evaluate related duplicate/FK groups và tạo report revision mới.
- Có limit group cardinality, bounded batches, backpressure/spill và checkpoint fencing; vượt limit phải HOLD, không silently drop.
- Không evict window trước khi source manifest, correction/replay contract và consumer state cho phép.
- `ConcurrentHashMap`, `LongAdder` hoặc `System.gc()` tự thân không giải quyết source coverage, uniqueness correctness hay memory state explosion.

### 13.5. Khi rule v2 thay đổi

Nếu business quyết định `BUSINESS_KEY_UNIQUE` trở thành HARD, đổi SLA 10→15 phút, cho phép EUR hoặc bắt CANCELLED kiểm một tập rule khác, **tỷ lệ và gate thay đổi** ngay cả khi source không đổi. Hãy tạo **DQ-v2**, giữ DQ-v1 findings, chạy fixed-policy replay/bridge nếu so xu hướng. Không gọi finding biến mất do đổi rule là “nguồn đã sạch” hoặc tự sửa owner approval.

---

## 14. Runbook điều tra khi bộ quy tắc hoặc pipeline báo sai

### 14.1. Sự cố A — R1 hiển thị 16 distinct deliveries, nhưng consumer thiếu E12

**Dấu hiệu:** `COUNT(DISTINCT event_id)=16` trong bảng raw; dashboard không báo thiếu, consumer nói E12 không xuất hiện.

1. Ghim `run_id=R1`, snapshot S1 và source manifest đã final, không query dữ liệu current tùy ý.
2. So **exact composite IDs** từ manifest với deliveries; kết quả missing E12, unexpected E99.
3. Kiểm physical duplicate E05: 17 raw rows gồm một retry.
4. Phân biệt E12 CANCELLED với việc **không cần nhận E12**; N/A quality không xóa nghĩa vụ coverage.
5. HOLD delivery state, không công bố R1.
6. Tạo replay idempotent từ source E12 với revision/offset đúng, không cho E99 bù count.
7. Loại E99 khỏi current projection, giữ raw audit để RCA nguồn contamination.
8. Dedup E05 physical retry nhưng không xóa evidence.
9. So exact 16 expected IDs, 16 delivery keys và source revision/content trước cutover.
10. Phát restatement nếu consumer đã thấy S1, kiểm ACK.

### 14.2. Sự cố B — Rule PASS rate tăng mạnh sau khi master bị mất

**Dấu hiệu:** FK checker timeout, `PARENT_NOT_FOUND` giảm, dashboard tự báo quality improved.

1. Kiểm master snapshot/ref `CUSTOMER-v1` và finality tại as-of.
2. Nếu reference không chốt, các SETTLED có customer ID phải trả **UNKNOWN**, không PASS.
3. Những SETTLED thiếu customer vẫn **CUSTOMER_REQUIRED FAIL** và FK N/A.
4. Kết luận execution HOLD_EVIDENCE khi required outcomes thiếu authority.
5. Kiểm lại denominators: UNKNOWN là eligible, N/A không.
6. Không giảm `hard_block` của FK để né alert.
7. Khi authority final, tạo evaluation run/revision mới.
8. So exact event–rule transitions, không chỉ total PASS.
9. Ghi incident và owner của reference pipeline.
10. Chỉ mở release sau full source/manifest + rule coverage.

### 14.3. Sự cố C — Uniqueness sai sau parallelization

**Dấu hiệu:** phiên bản Java nhiều workers chỉ phát hiện ba lỗi duplicate thay vì sáu.

1. Kiểm định nghĩa business key namespace `(run,window,tenant,key)`.
2. Nếu worker A nhận E01 và worker B nhận E03, mỗi worker có thể lầm tưởng unique.
3. Đòi **global exact group count** hoặc partition mọi members cùng key.
4. Cả hai members của mỗi duplicate pair phải FAIL; không chỉ member thứ hai.
5. Không kết luận bằng `COUNT(DISTINCT business_key)` đơn lẻ.
6. Kiểm retry E05 vật lý không bị xem như source E05 mới.
7. Re-evaluate group E01/E03, E05/E07, E13/E15.
8. So đủ 112 event×rule outcomes và 19 findings R1.
9. Kiểm memory budget của keyed state, chuyển external index nếu cần.
10. Reopen publish gate sau full parity và audit.

### 14.4. Sự cố D — R2 vẫn có hai FAIL dù đã sửa nguồn

**Dấu hiệu:** Product owner hỏi vì sao R2 không đạt 100% rule PASS.

1. Xác minh S2 đã sửa chín source records, không tự thay rule v1.
2. Đọc full findings còn lại: E06/E11 đều `RECEIVED_ON_TIME`.
3. E06 delay18 phút, E11 delay24 phút; SLA10 phút ⇒ cả hai FAIL.
4. Giữ original event/received times, không backdate.
5. Xác minh pipeline deliveries đã reconciled (16/16, không E99/retry).
6. Hard findings0; quality gate `HOLD_SOFT_REVIEW`.
7. Hỏi consumer owner có cho phép `PASS_WITH_WARNINGS` theo contract không.
8. Nếu cho phép, phát bản approved với SLA warnings và lịch sử.
9. Theo dõi downstream ACK và business reporting deadline.
10. Đưa timeliness violation vào RCA nguồn, không xóa findings R1/R2.

### 14.5. Sự cố E — Cập nhật rule version làm “17 findings biến mất”

**Dấu hiệu:** Người vận hành đổi rule từ DQ-v1 sang DQ-v2, sau đó báo “đã sửa 17 lỗi”.

1. So rule semantic hashes, effective intervals, applicability và severity.
2. Nếu source IDs không đổi nhưng rule predicate đổi, **không** gọi là correction.
3. Chạy v1 trên S1/S2 để đo source correction impact cố định.
4. Chạy v2 trên cùng frozen snapshots để đo policy-change impact.
5. Ghi bridge matrix giữa versions; không trộn denominator hoặc gate.
6. Lưu v1 findings immutable, không overwrite.
7. Owner xác nhận thay đổi business contract và consumer impact.
8. Không giảm severity P0 vì áp lực vận hành.
9. Canary/replay trước khi deploy rule v2.
10. Cập nhật catalog, audit, training và SLO metrics.

### 14.6. Sự cố F — 0 findings nhưng không có verdicts

**Dấu hiệu:** Job crash ngay sau ingest, bảng finding rỗng, dashboard báo PASS_FULL.

1. Lấy expected assignments từ manifest và catalog, không từ results.
2. Nếu `dq_rule_results` trống, **112 expected rows chưa được đánh giá** cho một run.
3. `COUNT(FAIL)=0` là 0 observed FAIL, không là chứng minh tất cả PASS.
4. Chuyển trạng thái `HOLD_RULE_EXECUTION`.
5. Kiểm offset/retry/chunk checkpoints và persistent output sink.
6. Bảo đảm verdict ledger và finding materialization ở cùng transaction/outbox contract.
7. Re-run idempotent hoặc rebuild từ immutable snapshot.
8. Kiểm source ID/revision và exact event×rule sets.
9. Kiểm aggregate numerators/denominators được tạo từ full results.
10. Chỉ chốt report khi full output readback và audit hoàn tất.

---

## 15. Golden tests, property tests và mutation tests

### 15.1. Golden test checklist

| Test | Ý nghĩa | Expected |
| --- | --- | --- |
| G01 | S1 logical source count. | **16**. |
| G02 | S2 logical source count. | **16**, cùng business IDs. |
| G03 | W1/W2, A/B source population. | **4 records mỗi scope/run**. |
| G04 | SETTLED/CANCELLED mỗi run. | **12/4**. |
| G05 | Required seven rules. | **7 IDs, sáu dimensions**. |
| G06 | Verdicts mỗi run. | **112**. |
| G07 | R1 verdict conservation. | **63 PASS+19 FAIL+30 N/A=112**. |
| G08 | R2 verdict conservation. | **82 PASS+2 FAIL+28 N/A=112**. |
| G09 | R1 eligible. | **82**. |
| G10 | R2 eligible. | **84**. |
| G11 | R1 hard/soft. | **11 hard/8 soft**. |
| G12 | R2 hard/soft. | **0 hard/2 soft**. |
| G13 | R1 distinct affected settled. | **12**. |
| G14 | R2 distinct affected settled. | **2**. |
| G15 | R2 clean settled. | **10**. |
| G16 | R1 source expected deliveries. | **16**. |
| G17 | R1 physical raw. | **17**. |
| G18 | R1 expected received. | **15/16**. |
| G19 | R1 exact missing. | **E12**. |
| G20 | R1 unexpected. | **E99**. |
| G21 | R1 physical duplicate. | **E05 retry**. |
| G22 | R2 raw coverage. | **16/16**, no extra/retry. |
| G23 | R1 source sum. | **11,55m normalized VND**. |
| G24 | R2 source sum. | **13,6m normalized VND**. |
| G25 | Independent ledger per run. | **13,6m VND**. |
| G26 | R1 amount/ledger delta. | **-2,05m VND**. |
| G27 | Source corrected revisions. | **9 IDs**. |
| G28 | Required customer missing. | **R1 E02/E10**, R2 none. |
| G29 | R1 missing customer FK. | **2 N/A** ngoài CANCELLED. |
| G30 | R1 amount invalid. | **E03/E14**. |
| G31 | R1 invalid currency. | **E06/E15**. |
| G32 | R1 ledger mismatch. | **E03/E07/E14**. |
| G33 | R1 FK orphan. | **E09/E13**. |
| G34 | R1 duplicate business key groups. | **3 groups / 6 failing records**. |
| G35 | R1 late SETTLED. | **E06/E11**. |
| G36 | R2 late SETTLED. | **E06/E11** (không xóa). |
| G37 | E08 CANCELLED +30 phút. | `RECEIVED_ON_TIME=N/A`. |
| G38 | E14 +10 phút. | `RECEIVED_ON_TIME=PASS`. |
| G39 | R1 W1/A scope. | PASS15/FAIL5/N/A8/HARD3. |
| G40 | R1 W1/B scope. | PASS16/FAIL5/N/A7/HARD2. |
| G41 | R1 W2/A scope. | PASS17/FAIL3/N/A8/HARD2. |
| G42 | R1 W2/B scope. | PASS15/FAIL6/N/A7/HARD4. |
| G43 | R2 W1/A scope. | PASS21/FAIL0/N/A7. |
| G44 | R2 W1/B scope. | PASS20/FAIL1/N/A7. |
| G45 | R2 W2/A scope. | PASS20/FAIL1/N/A7. |
| G46 | R2 W2/B scope. | PASS21/FAIL0/N/A7. |
| G47 | R1→R2 transitions. | **17 resolved/2 remaining/0 new**. |
| G48 | Source revisions R2. | E02/E03/E06/E07/E09/E10/E13/E14/E15. |
| G49 | Sample rows R1. | **8 events**, linked14 of full19 findings. |
| G50 | Sample rows R2. | **2 events**, linked2 of full2 findings. |
| G51 | R1 pipeline state. | **HOLD_RECONCILIATION**. |
| G52 | R1 quality state. | **BLOCK_PUBLISH**. |
| G53 | R2 pipeline state. | **RECONCILED**. |
| G54 | R2 quality state. | **HOLD_SOFT_REVIEW**. |
| G55 | Missing ledger authority. | Eligible `LEDGER_MATCH=UNKNOWN`. |
| G56 | Missing master authority. | Eligible `CUSTOMER_FK=UNKNOWN`. |
| G57 | Rule row missing. | `dq_rule_execution_gaps` phát hiện. |
| G58 | Wrong source manifest ID. | Exact set diff phát hiện dù counts bằng nhau. |
| G59 | Retry repeated after crash. | No duplicate business effects. |
| G60 | Consumer had R1 output. | Versioned correction/retraction and ACK required. |

G01–G54 có oracle trực tiếp từ fixture, SQL, Java và bảng expected. G55–G60 là **test scenarios/fault injections** cần chạy trong môi trường tích hợp phù hợp; không tự tuyên bố đã test timeout, DB crash hoặc consumer delivery trên production.

### 15.2. Các bất biến kiểm bằng property tests

- Với mỗi run, **expected source keys = authoritative snapshot source keys**; raw delivery set equality là phép kiểm riêng.
- Với mỗi expected source event, có **đúng một verdict cho mỗi required rule ID/version**; không chỉ có tổng 7 rows.
- `PASS+FAIL+UNKNOWN+N/A=expected verdict units` khi đầy đủ.
- `PASS+FAIL+UNKNOWN=eligible`, N/A không bị tính thành PASS.
- `affected_event_count ≤ distinct eligible events` và **không** bằng fail findings khi multi-rule failures.
- Mỗi finding phải trỏ tới một verdict **FAIL** cùng run/key/rule/version.
- `hard_findings + soft_findings=fail_findings` khi catalog severity được xác minh đầy đủ.
- Khi sửa business key, **mọi members của duplicate group bị tác động** phải được re-evaluate.
- Unknown evidence hoặc missing expected result không thể cho `PASS_FULL`.
- Hai source snapshots khác revisions không làm tăng số logical business IDs trong từng run.
- Khi merge counters, các source partitions phải **disjoint** theo logical event identity.
- Timeliness breach lịch sử không biến thành PASS khi backfill nhận lại muộn.
- Source update/retraction phải có ledger old/new contributions, không chỉ cộng PASS mới.

### 15.3. Mutation tests phải bị bắt

1. Bỏ kiểm `IS NULL` của currency ⇒ sai trường hợp NULL.
2. Chỉ kiểm FK khi customer ID thiếu ⇒ báo PARENT_NOT_FOUND giả thay vì N/A.
3. Gọi missing ledger truth là amount MATCH ⇒ UNKNOWN bị che.
4. Dùng latest customer master thay master snapshot theo event time ⇒ temporal FK sai.
5. Bỏ tenant khỏi FK join ⇒ có thể cross-tenant PASS.
6. Bỏ run/window/tenant khỏi business key namespace ⇒ duplicate giả.
7. Chỉ FAIL member thứ hai của duplicate group ⇒ đếm 3 thay vì 6.
8. Tính source completeness bằng `COUNT(DISTINCT raw IDs)` ⇒ E99 bù E12.
9. Dùng physical retry E05 như source event mới ⇒ source count sai.
10. Dùng findings count làm affected count ⇒ R1 19 thay 12.
11. Dùng `COUNT(*)` sau join master có fanout ⇒ nhân số verdicts.
12. Thay `received_at > deadline` bằng ≥ ⇒ E14 thành FAIL.
13. Kiểm E08 CANCELLED như SETTLED ⇒ N/A sai.
14. Đổi N/A FK R1 sang PASS ⇒ denominator sai và dashboard đẹp giả.
15. Chỉ lưu sample top2, bỏ full findings ⇒ R1 mất 5 findings.
16. Thay verdict R1 E03 thành PASS khi R2 sửa ⇒ xóa lịch sử.
17. Nới SLA10→15 nhưng giữ policy version DQ-v1 ⇒ trend không tái lập.
18. Giảm severity uniqueness mà không business approval ⇒ gate bị vượt.
19. Nhận R1 112 rule results rồi kết luận raw delivery đủ ⇒ sai trục.
20. Không khóa source revision khi replay ⇒ S1 có thể ghi đè S2.
21. `AVG(scope PASS%)` làm tỷ lệ tổng khi mẫu số khác ⇒ sai weighted rate.
22. Coi source amount delta0 R2 là bằng chứng không còn timeliness lỗi.
23. Gán arbitrary event/customer ID làm monitoring label ⇒ PII/cardinality risk.
24. Xóa state window trước late correction deadline ⇒ mất khả năng re-evaluate.
25. `parallelStream` cập nhật chung mutable Map mà không synchronization ⇒ lost counts.
26. Bỏ source manifest exact ID check khi một partition chưa finalized.
27. `ON CONFLICT DO NOTHING` khi retry cùng key nhưng content khác ⇒ che conflict.
28. Không gửi consumer correction ACK khi đã từng phát hành output lỗi.

---

## 16. Bài tập thực hành theo vai trò data quality engineer

Hãy thực hiện trên TEMP tables của bài, không thay production. Khi thử thay đổi một record, dùng **CTE/copy thử nghiệm hoặc run mới**, rồi khôi phục fixture S1/S2 trước khi đối chiếu với số golden. Không dùng một query tự đọc expected từ target rồi gọi đó là source-manifest validation.

### 16.1. Phân tích yêu cầu và thiết kế rule

1. **Business grain:** nêu khóa định danh logical event và event×rule verdict, giải thích vì sao `event_id` đơn lẻ chưa chắc unique ở production.
2. **Rule contract:** viết đầy đủ owner, scope, applicability, authority, predicate, reason và severity cho `CUSTOMER_REQUIRED`.
3. **Sáu chiều:** phân loại bảy rule IDs của bài theo sáu dimensions.
4. **Duplicate vs retry:** vì sao E05/E07 cùng business key khác hẳn hai physical deliveries E05?
5. **Accuracy:** amount positive có chứng minh khớp ledger không? Lấy một event phản ví dụ.
6. **Consistency:** vì sao cần tenant và thời điểm hiệu lực khi tra customer master?
7. **Validity:** `currency='EUR'` ở S1 là FAIL theo fixture, nhưng có phải EUR luôn sai ở mọi hệ không?
8. **Timeliness:** tại sao đến đúng +10 phút phải PASS?
9. **Hard vs soft:** vì sao không nên đổi severity ở production chỉ để giảm BLOCK?
10. **Null semantics:** phân biệt thiếu customer, thiếu master và source CANCELLED.
11. **UNKNOWN:** khi ledger reference chưa final, các kết luận có thể hợp lệ là gì?
12. **NOT_EVALUATED:** nếu một rule không sinh verdict, làm thế nào biết nó đáng lẽ phải chạy?

### 16.2. Profiling và kiểm nguồn

13. **Source partition:** đếm events theo `(run_id,window_id,tenant_id)`.
14. **Status scope:** mỗi run có bao nhiêu SETTLED/CANCELLED?
15. **Currency distribution:** liệt kê các currency values của R1 và R2.
16. **Amount bounds:** tìm R1 records có `amount_vnd<=0`.
17. **Ledger comparison:** liệt kê R1 amount mismatches và delta từng record.
18. **Customer missing:** đếm R1 SETTLED có customer NULL/blank.
19. **FK authority:** liệt kê orphan parent IDs của R1 và giải thích version/effective time.
20. **Duplicate groups:** truy vấn những group business key có hơn một SETTLED member.
21. **SLA late:** tìm SETTLED nhận sau 10 phút, phân biệt received delay và breach.
22. **CANCELLED boundary:** vì sao E08 +30 phút không thành timeliness FAIL?
23. **Source manifest:** so `dq_source_orders` với manifest; expected result?
24. **Manifest duplicates:** viết query tìm expected IDs bị lặp trong mảng manifest.
25. **Raw missing:** tìm exact expected ID chưa nhận R1.
26. **Raw unexpected:** tìm ID nằm ngoài R1 source manifest.
27. **Delivery duplicate:** tìm physical retry keys, tách khỏi business-key duplicate.
28. **Count equality trap:** R1 có 16 distinct delivered IDs; vì sao coverage vẫn 15/16?

### 16.3. Đánh giá rule bằng SQL/Java

29. **Applicability:** vì sao bốn CANCELLED tạo 28 N/A mỗi run?
30. **FK N/A:** tại sao R1 có thêm hai N/A so với R2?
31. **R1 totals:** chứng minh 112 verdicts với 63 PASS, 19 FAIL, 30 N/A.
32. **R2 totals:** chứng minh 112 verdicts với 82 PASS, 2 FAIL, 28 N/A.
33. **Eligible:** tính mẫu số R1 và R2 từ outcomes.
34. **Rate:** tính verified PASS share cho R1 và R2, nêu hạn chế khi so.
35. **Distinct affected:** vì sao R1 19 findings chỉ ảnh hưởng 12 logical events?
36. **Clean records:** R2 có bao nhiêu SETTLED không FAIL/UNKNOWN?
37. **Rule-level:** `BUSINESS_KEY_UNIQUE` ở R1 có bao nhiêu FAIL và mấy duplicate groups?
38. **Scope-level:** R1 W1/A và W2/B có bao nhiêu PASS/FAIL/N/A/hard?
39. **Multi-rule:** liệt kê toàn bộ rule findings của R1 E03.
40. **Time boundary:** kiểm E14 +10 phút là PASS trong SQL và Java.
41. **Reference failure:** mô tả cách biến một FK verdict từ PASS sang UNKNOWN khi master không final.
42. **Accuracy failure:** nếu ledger truth NULL, engine được trả PASS hay FAIL không?
43. **Coverage:** dùng expected event×rule sets để tìm một verdict bị mất.
44. **Java parity:** `IntegratedQualityRulesWorkshop` xác nhận những totals và rule scopes nào?
45. **Memory:** thay `groupingBy(toList())` bằng counters có giải quyết exact uniqueness ở 100 triệu events không?
46. **Parallel:** nếu E01 và E03 vào hai workers, cần làm gì để uniqueness không bị PASS giả?

### 16.4. Khắc phục, vận hành và phản biện

47. **Corrections:** liệt kê chín source IDs có revision mới ở R2.
48. **Finding transitions:** từ R1 sang R2 có bao nhiêu RESOLVED/STILL_FAILING/NEW?
49. **SLA history:** vì sao E06/E11 vẫn FAIL timeliness ở R2?
50. **Run state:** phân biệt R1 HOLD_RECONCILIATION với R1 BLOCK_PUBLISH.
51. **R2 gate:** vì sao R2 RECONCILED nhưng còn HOLD_SOFT_REVIEW?
52. **Partial approval:** có nên tự cho R2 PASS_WITH_WARNINGS không? Ai quyết định?
53. **Investigation sample:** trong R1 W1/A, mẫu top2 gồm những event nào?
54. **Sample bias:** tại sao 8 R1 sampled events không dùng để ước lượng failure rate?
55. **Incident handling:** cách phục hồi E12 missing, E99 extra và E05 retry khác nhau ở đâu?
56. **Retry:** cùng action ID nhưng source payload khác, có được `ON CONFLICT DO NOTHING` rồi tiếp tục không?
57. **Policy change:** nếu SLA nới 10→15 phút, so R1/R2 thế nào cho công bằng?
58. **Security:** vì sao source_record_ref/PII không được gắn vào metric tags công khai?
59. **Monitoring:** đề xuất dashboard tối thiểu gồm coverage, rules, findings, quarantine, soft SLA và consumer ACK.
60. **Capstone:** thiết kế một bộ kiểm DQ cho hệ orders chạy streaming+batch 50 triệu events/ngày, với exact source manifest, authoritative ledger/master, versioned rule catalog, SQL/Java parity, idempotent retries, bounded state, late corrections, quality gate, rollback và incident runbook.

---

## 17. Đáp án và kết quả đối chiếu

### 17.1. Ma trận sự kiện và lỗi theo chiều

**S1/R1** có sáu chiều, bảy rules và **19 FAIL observations**:

| Rule | FAIL event IDs R1 | Số FAIL |
| --- | --- | ---: |
| CUSTOMER_REQUIRED | E02, E10 | **2** |
| AMOUNT_POSITIVE | E03, E14 | **2** |
| CURRENCY_ALLOWED | E06, E15 | **2** |
| LEDGER_MATCH | E03, E07, E14 | **3** |
| CUSTOMER_FK | E09, E13 | **2** |
| BUSINESS_KEY_UNIQUE | E01, E03, E05, E07, E13, E15 | **6** |
| RECEIVED_ON_TIME | E06, E11 | **2** |
| **Tổng** | | **19** |

R1 có **11 hard** findings (năm rules đầu), **8 soft** (uniqueness6+timeliness2), **12 distinct affected SETTLED** và **0 clean SETTLED**. R2 chỉ còn **E06/E11 timeliness FAIL** ⇒ 2 soft, 0 hard, **10/12 clean SETTLED**. Cần tách clean record share khỏi PASS rule observation share.

### 17.2. Nguồn và deliveries

| Chỉ số | R1 | R2 |
| --- | ---: | ---: |
| Source snapshot logical IDs | 16 | 16 |
| Expected manifest IDs | 16 | 16 |
| Physical deliveries | **17** | **16** |
| Distinct delivered IDs | **16** | **16** |
| Received exact expected IDs | **15** | **16** |
| Missing expected | **E12** | Không |
| Unexpected | **E99** | Không |
| Duplicate physical deliveries | **E05** | Không |
| Source normalized amount | **11.550.000 VND** | **13.600.000 VND** |
| Independent ledger total | **13.600.000 VND** | **13.600.000 VND** |

R1 source/manifest exact ID set có đủ 16 trong nguồn authority, nhưng raw received không đủ; **quality rule coverage trên S1 không chứng minh ingestion coverage của target**. R2 nhận đúng toàn bộ nguồn, vẫn phải giữ SLA findings gốc.

### 17.3. Golden outcomes theo rule và scope

**Theo rule**, R1 PASS/FAIL/N/A:

~~~text
CUSTOMER_REQUIRED       10 / 2 / 4
AMOUNT_POSITIVE         10 / 2 / 4
CURRENCY_ALLOWED        10 / 2 / 4
LEDGER_MATCH             9 / 3 / 4
CUSTOMER_FK              8 / 2 / 6
BUSINESS_KEY_UNIQUE      6 / 6 / 4
RECEIVED_ON_TIME        10 / 2 / 4
TOTAL                   63 /19 /30
~~~

R2 có **12/0/4** cho cả sáu rules đầu và **10/2/4** cho RECEIVED_ON_TIME; tổng **82 PASS/2 FAIL/28 N/A**.

**Theo scope:**

| Scope | R1 PASS/FAIL/N/A/HARD | R2 PASS/FAIL/N/A/HARD |
| --- | --- | --- |
| W1/A | **15/5/8/3** | **21/0/7/0** |
| W1/B | **16/5/7/2** | **20/1/7/0** |
| W2/A | **17/3/8/2** | **20/1/7/0** |
| W2/B | **15/6/7/4** | **21/0/7/0** |

Mỗi scope có 4 events×7=28 outcomes. R1 eligible=82, PASS share **63/82=76,83%**. R2 eligible=84, PASS share **82/84=97,62%**. Hai N/A do thiếu customer FK đã chuyển thành PASS sau correction, nên mẫu số tăng. Không so trực tiếp số phần trăm mà bỏ qua applicability.

### 17.4. Correction, bản ghi sạch và nguyên nhân còn tồn tại

- **Chín corrected source IDs:** E02, E03, E06, E07, E09, E10, E13, E14, E15.
- **17 RESOLVED finding keys**, **2 STILL_FAILING** (E06/E11 timeliness), **0 NEW**.
- **Clean SETTLED R2:** E01, E02, E03, E05, E07, E09, E10, E13, E14, E15.
- **Source amount corrected:** R1 lệch ledger **-2.050.000 VND**, R2 delta0; không dùng `SUM` một mình để chứng minh accuracy hoặc source quality.
- **Timeliness:** E06 delay18 phút, vượt SLA **8 phút**; E11 delay24 phút, vượt **14 phút**. E14 delay đúng10 phút **PASS**; E08 CANCELLED dù delay30 phút vẫn **N/A theo policy fixture**.
- **R1 release:** HOLD_RECONCILIATION độc lập với BLOCK_PUBLISH do hard11.
- **R2 release:** RECONCILED nhưng HOLD_SOFT_REVIEW; chỉ có thể `PASS_WITH_WARNINGS` nếu business/consumer owner phê duyệt theo version và vẫn giữ findings lịch sử.

### 17.5. Các đáp án thiết kế không có một con số duy nhất

- **Missing truth:** UNKNOWN/HOLD, không tự PASS hoặc FAIL verified.
- **Rule không chạy:** NOT_EVALUATED/HOLD_RULE_EXECUTION, không lấy 0 findings làm PASS.
- **Manifest độc lập:** xác nhận exact IDs, finality, source snapshot và offsets; không tạo expected bằng đếm target.
- **Uniqueness:** global key-state, external index/sort/partition; không chỉ dùng per-tenant counter.
- **Consumer correction:** versioned release/retraction, excluded manifest nếu partial, ACK và audit.
- **Policy v2:** bridge trên fixed source snapshots rồi so riêng ảnh hưởng của đổi rules với ảnh hưởng của source corrections.
- **Security:** opaque refs và scoped ACL, không đưa PII vào logs/metric labels.
- **Memory:** source identity và business keys có cardinality lớn cần externalized state/spill; thay `groupingBy(toList())` chỉ giải quyết một phần.
- **Production readiness:** full source/rule/result parity, correct authority, incident ownership, idempotent recovery và consumer signoff.

---

## 18. Bài tổng kết: đưa một bộ rule từ ý tưởng đến vận hành

### 18.1. Mẫu biên bản bàn giao giải pháp

Hãy soạn một memo ngắn từ fixture với cấu trúc:

~~~text
DATA_QUALITY / RULESET_HANDOFF
BUSINESS_SCOPE=orders/SETTLED, W1/W2, tenants A/B
SOURCE_GRANULARITY=run/window/tenant/event_id
RULE_POLICY=DQ-v1
RULE_COUNT=7
DIMENSIONS=6
REFERENCE_SNAPSHOT=CUSTOMER-v1
RUN_R1_SNAPSHOT=S1
RUN_R2_SNAPSHOT=S2
R1_SOURCE_EXPECTED=16
R1_DELIVERY_EXPECTED_RECEIVED=15
R1_MISSING=E12
R1_UNEXPECTED=E99
R1_RETRY=E05
R1_RULE_OUTCOMES=112
R1_PASS_FAIL_UNKNOWN_NA=63/19/0/30
R1_HARD_SOFT=11/8
R1_EXECUTION=HOLD_RECONCILIATION
R1_QUALITY=BLOCK_PUBLISH
R2_DELIVERY_EXPECTED_RECEIVED=16
R2_RULE_OUTCOMES=112
R2_PASS_FAIL_UNKNOWN_NA=82/2/0/28
R2_HARD_SOFT=0/2
SOURCE_CORRECTION_IDS=9
FINDING_TRANSITIONS=17_RESOLVED,2_STILL_FAILING,0_NEW
R2_EXECUTION=RECONCILED
R2_QUALITY=HOLD_SOFT_REVIEW
HISTORICAL_SLA_BREACHES=E06,E11
PUBLISH_APPROVAL=PENDING_CONSUMER_OWNER
CONSUMER_ACK=PENDING
~~~

Đây là **mẫu báo cáo**, không phải chứng nhận đã phát hành hoặc kết quả performance benchmark. Trong hệ thật cần manifest/offset attestation, run checksums, audit actor, policy approval và readback từ consumer.

### 18.2. Rubric đánh giá bài nộp

| Tiêu chí | Tỷ trọng gợi ý | Bằng chứng mong đợi |
| --- | ---: | --- |
| Quy tắc sáu chiều và applicability | **20%** | Business contracts rõ, hard/soft, N/A/UNKNOWN. |
| Source coverage và profiling | **15%** | Independent manifest, exact IDs, duplicate/extra/late. |
| SQL correctness và findings | **20%** | Per-rule, per-scope, event identity, full ledger. |
| Java 17 oracle | **15%** | Assertions, exact keys, source corrections, reason parity. |
| Quality gate và remediation | **15%** | Two-axis decisions, quarantine/approval, SLA history. |
| Monitoring, audit, performance, security | **15%** | SLO, memory/state budgets, PII protection, consumer ACK. |
| **Tổng** | **100%** | Không cho tổng điểm đẹp bù lỗ hổng hard gate. |

Một bài được coi **đạt kỹ thuật** khi nộp đầy đủ golden counters và bằng chứng kiểm source–rule–consumer; **không** tự suy rằng production đã PASS hoặc tài liệu đã qua vòng QA học thuật chính thức.

## Ghi nhớ

**Một bộ quy tắc DATA_QUALITY hoàn chỉnh phải kiểm đủ sáu chiều nhưng không bao giờ chỉ là bảy điều kiện `if`.** Hãy xác định **grain, scope, source of truth, rule version, applicability, severity, reason và denominator** trước khi tính toán; kiểm manifest/expected event IDs **độc lập** với raw deliveries; lưu đầy đủ **event–rule verdicts và findings**, rồi mới tổng hợp metrics. Khi sửa dữ liệu, **tạo snapshot/run mới**, so exact finding keys, giữ original SLA và audit. Khi thiếu source, reference hoặc kết quả rule, phải **HOLD** thay vì gắn nhãn PASS. Cuối cùng, **đối soát pipeline đã hoàn tất không đồng nghĩa dữ liệu đủ điều kiện công bố**; quyền phát hành cần hard quality gate, phê duyệt chính sách, bảo vệ bằng chứng và xác nhận của consumer.
