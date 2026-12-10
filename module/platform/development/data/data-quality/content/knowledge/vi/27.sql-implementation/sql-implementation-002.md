# Đo tỷ lệ đạt bằng biểu thức điều kiện và phép tổng hợp

## Mục tiêu bài học

Trong module **DATA_QUALITY**, đánh giá một cột “đúng kiểu dữ liệu” chưa đủ để biết dữ liệu có **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** hay không. Sau khi xác định một quy tắc chất lượng, công việc cốt lõi của SQL là: **đếm đúng đối tượng đủ điều kiện**, **phân loại PASS/FAIL/UNKNOWN/NOT_APPLICABLE**, rồi tổng hợp thành **số lượng, tỷ lệ, quality gate và bằng chứng có thể kiểm toán**. Một phép chia tưởng đơn giản có thể sai nếu bỏ sót NULL, nhân bản các dòng sau JOIN hoặc chọn mẫu số không đúng.

Bài thuộc chương **Triển khai với SQL**, chủ đề **“Đo tỷ lệ đạt bằng biểu thức điều kiện và phép tổng hợp”**. Nội dung sử dụng **PostgreSQL 14+** để thực hành `CASE`, `COUNT`, `SUM`, `AVG`, `FILTER`, `COUNT(DISTINCT)`, `NULLIF`, `GROUP BY`, `GROUPING SETS` và **window functions** trên cùng một bộ dữ liệu. Sau đó, ta đối chiếu bằng một chương trình **Java 17** không phụ thuộc framework và thiết kế cách đưa metric vào quality gate trong pipeline.

Sau bài học, người học có thể:

1. Định nghĩa đúng **population**, **eligible**, **PASS**, **FAIL**, **UNKNOWN**, **NOT_APPLICABLE** và bản ghi không được đánh giá.
2. Giải thích được SQL **ba giá trị logic**: TRUE, FALSE, UNKNOWN từ NULL; tránh biến UNKNOWN thành PASS.
3. So sánh các cách viết conditional aggregate bằng `CASE WHEN`, `COUNT(*) FILTER (WHERE...)` và `AVG`, biết giới hạn của từng cách.
4. Tính **tỷ lệ đạt** với mẫu số hợp lệ, xử lý **mẫu số bằng 0** và kiểm soát phép chia số nguyên.
5. Tính đồng thời **pass rate theo từng rule**, **tỷ lệ record có ít nhất một lỗi**, **source completeness** và các tỷ lệ theo tenant/window.
6. Phát hiện sai số do **JOIN fanout**, duplicate business keys, missing source rows, retry và thay đổi version chính sách.
7. Tạo báo cáo có **rule ID/version, grain, evidence as-of, manifest, owner, threshold và trạng thái quyết định**.
8. Dùng SQL kiểm cả sáu chiều chất lượng, với các rule có điều kiện áp dụng khác nhau.
9. Kiểm tra độc lập bộ dữ liệu **24 events × 7 rules = 168 verdicts** bằng Java 17 và các assertions.
10. Thiết kế quality gate không tự công bố dữ liệu khi thiếu bằng chứng hoặc một hard rule đã có lỗi.

**Giới hạn:** Các số liệu, mã khách hàng, thời điểm, ngưỡng và nguồn đối soát trong bài là **fixture minh họa**, không phải dữ liệu thật hoặc chính sách chung. Bài có thể chạy SQL trong một PostgreSQL session; chưa khẳng định đã thực thi trên hệ thống production. SQL là công cụ đo; **đúng ngữ nghĩa nghiệp vụ** cần hợp đồng và nguồn kiểm chứng có thẩm quyền.

---

## 1. Bắt đầu bằng định nghĩa tỷ lệ, không bắt đầu bằng câu lệnh SQL

### 1.1. Một tỷ lệ đạt chỉ có nghĩa khi xác định được đơn vị và mẫu số

Giả sử muốn đo quy tắc **“đơn hàng đã thanh toán phải có mã khách hàng”**. Trước hết phải trả lời:

- **Grain:** một logical order event, hay một dòng nhận từ message broker?
- **Phạm vi:** tenant A/B, hai kỳ W1/W2, chỉ đơn `SETTLED` hay mọi trạng thái?
- **Eligible:** những đơn thật sự **bắt buộc** có customer_id.
- **FAIL:** customer_id `NULL` hoặc blank sau chuẩn hóa được duyệt.
- **PASS:** eligible và ID hiện diện, không đồng nghĩa reference/accuracy đã đúng.
- **UNKNOWN:** chưa thể xác minh vì thiếu snapshot/rule evidence.
- **NOT_APPLICABLE:** đơn hủy được hợp đồng cho phép không có customer_id.
- **Denominator:** số **logical eligible events** theo nguồn đã xác nhận, không tự động là `COUNT(*)` của một bảng tùy ý.
- **As-of:** source window/rule/reference versions tại thời điểm đánh giá.
- **Action:** cảnh báo, quarantine hay hard block theo hợp đồng nghiệp vụ.

Nếu mọi eligible unit được đánh giá và không có UNKNOWN:

\[
\text{Pass rate}
=\frac{N_{\mathrm{PASS}}}{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}}\times100\%.
\]

Nếu có UNKNOWN, cần **tách trạng thái**. Một tỷ lệ trên **đã phân loại được** là:

\[
\text{Observed pass rate}
=\frac{N_{\mathrm{PASS}}}{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}}\times100\%
\]

nhưng **không** thể gọi là tỷ lệ đạt đã chứng nhận trên toàn tập eligible. Tỷ phần PASS xác minh trên eligible là:

\[
\text{Verified PASS share}
=\frac{N_{\mathrm{PASS}}}{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}+N_{\mathrm{UNKNOWN}}}\times100\%.
\]

Đây là **tỷ phần đã xác minh PASS**, **không** phải ước lượng true quality khi UNKNOWN nhiều. Có thể thiết kế gate trả `HOLD_EVIDENCE` nếu tồn tại UNKNOWN ở critical scope thay vì báo phần trăm đánh lừa.

### 1.2. Bốn số đếm không thể gộp tùy tiện

| Trạng thái | Ý nghĩa | Có vào eligible? | Có vào pass numerator? |
| --- | --- | --- | --- |
| **PASS** | Được kiểm và đúng rule | Có | Có |
| **FAIL** | Được kiểm và vi phạm rule | Có | Không |
| **UNKNOWN** | Thuộc scope nhưng thiếu evidence để kết luận | Có | Không |
| **NOT_APPLICABLE** | Không thuộc scope rule | Không | Không |

Ngoài ra còn trạng thái **NOT_EVALUATED**: đáng lẽ phải có một kết quả cho rule/window, nhưng job không chạy hoặc không sinh record đánh giá. Nó **không phải** NOT_APPLICABLE. Khi thiếu nguyên cả event/partition, không thể nhìn vào bảng verdict để đếm; cần **nguồn manifest độc lập và rule execution coverage**.

**Một rule PASS không chứng minh bản ghi “tốt” trên mọi chiều.** Đơn có customer_id hiện diện có thể vẫn tham chiếu mã không tồn tại, âm tiền hoặc đến muộn.

### 1.3. Phân biệt ba tỷ lệ thường gặp

| Tỷ lệ | Tử số / mẫu số | Trả lời |
| --- | --- | --- |
| **Rule pass rate** | Số eligible unit PASS một rule / eligible unit của chính rule | Rule này đạt đến mức nào? |
| **Record all-rules-pass rate** | Số business records không có FAIL/UNKNOWN ở **mọi required rule áp dụng** / số records thuộc phạm vi công bố | Bao nhiêu record đủ sạch theo bộ kiểm đã cam kết? |
| **Source completeness rate** | Số unique expected IDs nhận và xử lý đúng / số expected IDs trong manifest authority | Nguồn đã gửi đủ đối tượng kỳ vọng chưa? |

Mẫu số ba tỷ lệ **có thể khác nhau**. Đừng lấy số trung bình của bảy tỷ lệ rule rồi tuyên bố “bao nhiêu phần trăm orders sạch”, vì một order có thể thất bại nhiều rules và reference rule có điều kiện áp dụng khác.

---

## 2. SQL với NULL và ba giá trị logic

### 2.1. `NULL` không bằng TRUE và cũng không bằng FALSE

Trong PostgreSQL:

~~~sql
SELECT
    (NULL::text = 'C001') AS equal_test,
    (NULL::text <> 'C001') AS not_equal_test,
    (NULL::text IN ('C001','C002')) AS in_test,
    (NULL::text IS NULL) AS is_null_test,
    (NULL::text IS DISTINCT FROM 'C001') AS null_safe_diff;
~~~

Ba biểu thức đầu trả **NULL/UNKNOWN**. `IS NULL` trả TRUE và `IS DISTINCT FROM` có ngữ nghĩa **NULL-safe**.

Sai lầm phổ biến:

~~~sql
-- Không bắt được NULL như mong đợi:
WHERE customer_id <> 'C001';

-- Không bắt được giá trị NULL bằng IN/NOT IN:
WHERE customer_id NOT IN ('C001','C002');

-- Không đủ để kiểm thiếu ID:
WHERE customer_id = '';
~~~

Cách kiểm đúng khi hợp đồng xem NULL hoặc chuỗi chỉ có khoảng trắng là thiếu:

~~~sql
WHERE customer_id IS NULL
   OR BTRIM(customer_id)='';
~~~

**Cần thống nhất normalization policy.** `BTRIM` trong PostgreSQL mặc định xử lý dấu cách thường, không tự giống mọi quy tắc Unicode whitespace. Nếu dữ liệu có non-breaking spaces, zero-width, chuẩn hóa đa ngôn ngữ hay mã định danh phân biệt hoa/thường, rule phải mô tả chính xác biến đổi và đối chiếu giữa SQL/Java.

### 2.2. Bẫy `COUNT(expr)` và `COUNT(boolean_expression)`

~~~sql
WITH examples AS (
    SELECT 1 AS id,TRUE AS passed
    UNION ALL
    SELECT 2,FALSE
    UNION ALL
    SELECT 3,NULL::boolean
)
SELECT
    COUNT(*) AS all_rows,
    COUNT(passed) AS nonnull_values,
    COUNT(passed = TRUE) AS nonnull_boolean_comparisons,
    COUNT(*) FILTER (WHERE passed IS TRUE) AS true_rows,
    COUNT(*) FILTER (WHERE passed IS FALSE) AS false_rows,
    COUNT(*) FILTER (WHERE passed IS NULL) AS unknown_rows
FROM examples;
~~~

Kết quả:

| all_rows | nonnull_values | nonnull_boolean_comparisons | true_rows | false_rows | unknown_rows |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **3** | **2** | **2** | **1** | **1** | **1** |

**Lý do:** `COUNT(expr)` đếm mọi giá trị **khác NULL**; FALSE cũng được đếm. Vì vậy, `COUNT(passed)` hoặc `COUNT(amount > 0)` **không** phải số lượng PASS nếu biểu thức có thể FALSE.

### 2.3. `CASE` không có `ELSE` tự tạo NULL

~~~sql
WITH examples AS (
    SELECT 1 AS id,'PASS'::text AS verdict
    UNION ALL SELECT 2,'FAIL'
    UNION ALL SELECT 3,'UNKNOWN'
    UNION ALL SELECT 4,'NOT_APPLICABLE'
)
SELECT
    SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)
        AS passes_sum_case,
    COUNT(CASE WHEN verdict='PASS' THEN 1 END)
        AS passes_count_case,
    COUNT(*) FILTER (WHERE verdict='PASS')
        AS passes_filter,
    AVG(CASE
        WHEN verdict='PASS' THEN 1.0
        WHEN verdict='FAIL' THEN 0.0
        ELSE NULL
    END) AS observed_pass_fraction
FROM examples;
~~~

Ba cách đếm PASS đều trả **1**; `observed_pass_fraction=0.5` vì AVG bỏ qua UNKNOWN và NOT_APPLICABLE. **Không** được gọi 0.5 là tỷ lệ đạt của bốn records ban đầu hoặc toàn bộ eligible có UNKNOWN.

Một lựa chọn vô tình nguy hiểm:

~~~sql
AVG(CASE WHEN verdict='PASS' THEN 1.0 ELSE 0.0 END)
~~~

Biểu thức này gán cả UNKNOWN và NOT_APPLICABLE thành 0, tức **đổi ngữ nghĩa của rule**. Ngược lại, dùng `WHEN verdict='FAIL' THEN 0 ELSE 1` sẽ biến UNKNOWN/N/A thành PASS. Hai cách đều sai nếu không phải hợp đồng đã xác định rõ.

### 2.4. So sánh bốn cách conditional aggregate

| Cách | Ví dụ | Điểm cần nhớ |
| --- | --- | --- |
| **FILTER** | `COUNT(*) FILTER (WHERE verdict='PASS')` | Rõ nhất trong PostgreSQL, không tự nhân NULL. |
| **SUM CASE** | `SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)` | Phổ biến nhiều hệ SQL; với tập rỗng `SUM` có thể NULL. |
| **COUNT CASE** | `COUNT(CASE WHEN verdict='PASS' THEN 1 END)` | Chỉ đếm nhánh trả non-NULL; nhánh ELSE NULL ngầm định. |
| **AVG CASE** | `AVG(CASE WHEN verdict='PASS' THEN 1.0 WHEN verdict='FAIL' THEN 0.0 END)` | Tính phần trăm trên nhóm có verdict xác minh, **bỏ UNKNOWN/N/A**. |

`FILTER` là cú pháp PostgreSQL thuận tiện; một số hệ quản trị SQL khác chỉ có `SUM(CASE...)`. Khi chuyển dialect cần kiểm sự khác biệt của boolean, integer division, `BTRIM`, timestamp và các hàm aggregate.

---

## 3. Bộ dữ liệu xuyên suốt: 24 đơn hàng, 2 kỳ, 2 tenant

### 3.1. Grain và nguồn dữ liệu giả định

Mỗi dòng là **một logical event** có `event_id` không trùng. Hai kỳ:

- **W1:** ngày 09/12/2026, event_time 09:00 theo UTC+07.
- **W2:** ngày 10/12/2026, event_time 09:00 theo UTC+07.

Hai tenant **A/B**, mỗi tenant có **6 logical events trong mỗi kỳ**. Toàn bộ **24** events chia đều:

| Window | Tenant | n trong fixture | Source expected | SETTLED eligible |
| --- | --- | --- | ---: | ---: |
| W1 | A | 1–6 | **6** | **5** |
| W1 | B | 7–12 | **6** | **6** |
| W2 | A | 13–18 | **6** | **5** |
| W2 | B | 19–24 | **6** | **6** |
| **Tổng** | | 1–24 | **24** | **22** |

Hai events `E006` và `E018` có `order_status=CANCELLED`. Theo hợp đồng minh họa, **bảy rule nghiệp vụ dưới đây chỉ áp dụng cho SETTLED**. Vì vậy mọi verdict của chúng trên E006/E018 là NOT_APPLICABLE. Trong production, canceled records vẫn có thể chịu những controls khác (identity/audit/timeliness); đừng suy chúng “miễn kiểm tra chất lượng” ở mọi trường hợp.

### 3.2. Bảy rule thuộc sáu chiều chất lượng

| Rule ID | Chiều | Điều kiện áp dụng | FAIL khi nào? | Hard block? |
| --- | --- | --- | --- | --- |
| `R_CUSTOMER_REQUIRED` | Completeness | SETTLED | customer_id NULL/blank | Không |
| `R_AMOUNT_POSITIVE` | Validity | SETTLED | amount NULL hoặc ≤0 | **Có** |
| `R_CURRENCY_ALLOWED` | Validity | SETTLED | currency NULL hoặc không thuộc VND/USD | Không |
| `R_LEDGER_MATCH` | Accuracy | SETTLED, ledger authority final | amount khác ledger_amount | **Có** |
| `R_CUSTOMER_REFERENCE` | Consistency | SETTLED và customer_id hiện diện | ID không tồn tại/không có hiệu lực ở master cùng tenant, đúng business time | Không |
| `R_ORDER_KEY_UNIQUE` | Uniqueness | SETTLED | business_order_key trùng trong cùng tenant/window | Không |
| `R_RECEIVED_WITHIN_SLA` | Timeliness | SETTLED, timestamps đủ | received_at muộn hơn event_time **10 phút** | Không |

CDE về số tiền và độ chính xác được xem là **P0 hard controls trong fixture**. Điều đó chỉ là một **policy minh họa** để giải thích publication gate, không có nghĩa mọi đơn hàng thực trên thế giới phải có cùng luật. Khi ledger evidence chưa final, `R_LEDGER_MATCH` cần **UNKNOWN**, không tự coi missing authority là FAIL hoặc PASS.

### 3.3. Những lỗi được cài có chủ đích

| Event IDs | Vi phạm |
| --- | --- |
| `E002`, `E015`, `E021` | Thiếu mã khách hàng. |
| `E004`, `E012`, `E016`, `E024` | Amount ≤0; đồng thời khác ledger đã xác minh. |
| `E007`, `E017` | Amount >0 nhưng khác ledger. |
| `E005`, `E011`, `E019` | Currency không hợp lệ; E011 là NULL. |
| `E010`, `E014` | Customer ID chưa có trong reference master của tenant. |
| `E008`/`E009`, `E022`/`E023` | Hai cặp trùng business_order_key trong namespace đúng. |
| `E003`, `E020`, `E023` | Nhận muộn hơn SLA 10 phút. |

**Đếm không được nhầm:** Bốn events âm/0 tiền mỗi event có **hai rule failures** (validity + accuracy), và E023 có **hai failures** (uniqueness + timeliness). Vì vậy tổng số **finding occurrences** lớn hơn số **unique affected events**.

### 3.4. Kết quả dự kiến cần tự kiểm tra

| Metric | Kết quả |
| --- | ---: |
| Source logical events | **24** |
| SETTLED events | **22** |
| Canceled / ngoài phạm vi 7 rules | **2** |
| Rules cho mỗi event | **7** |
| Tổng verdict rows | **24 × 7 = 168** |
| Eligible verdicts trên cả bảy rules | **151** |
| NOT_APPLICABLE verdicts | **17** |
| UNKNOWN verdicts | **0** |
| PASS verdicts | **126** |
| FAIL verdicts | **25** |
| Unique SETTLED events có ≥1 FAIL | **20** |
| SETTLED events đạt tất cả rules | **2** |

Với rule observations trên eligible:

\[
\text{Overall rule-observation pass share}
=\frac{126}{151}\times100\%\approx83{,}44\%.
\]

Nhưng chỉ **2/22≈9,09%** SETTLED events đạt **tất cả** rules (trên fixture có đầy đủ evidence). Đây là hai chỉ số khác nhau. Chỉ số 83,44% là kết quả tổng hợp các **lần đánh giá rule**, **không phải** phần trăm đơn hàng sạch; nếu sử dụng cần đặt tên và ghi denominator rõ.

---

## 4. PostgreSQL: chuẩn bị bảng nguồn và manifest

Mọi bảng/view trong các ví dụ bên dưới là **TEMP**. Chạy từ đầu đến cuối trong **một PostgreSQL 14+ session**; không copy sang production rồi tạo bảng cùng tên mà không kiểm tra schema, role và dữ liệu thật.

### 4.1. Bảng source manifest độc lập

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_unique integer NOT NULL
        CHECK (expected_unique>=0),
    source_snapshot_id text NOT NULL,
    finalized_at timestamptz NOT NULL,
    assessment_as_of timestamptz NOT NULL,
    PRIMARY KEY (window_id,tenant_id)
);

INSERT INTO dq_source_manifest VALUES
    ('W1','A',6,'SRC-W1-A-V1',
     TIMESTAMPTZ '2026-12-09 09:12:00+07',
     TIMESTAMPTZ '2026-12-09 09:25:00+07'),
    ('W1','B',6,'SRC-W1-B-V1',
     TIMESTAMPTZ '2026-12-09 09:12:00+07',
     TIMESTAMPTZ '2026-12-09 09:25:00+07'),
    ('W2','A',6,'SRC-W2-A-V1',
     TIMESTAMPTZ '2026-12-10 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:25:00+07'),
    ('W2','B',6,'SRC-W2-B-V1',
     TIMESTAMPTZ '2026-12-10 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:25:00+07');
~~~

`expected_unique` là **giả định nguồn đã xác minh độc lập**, không được suy bằng `COUNT(*)` từ target vừa được kiểm. Trong production, còn cần expected ID set/checksum, source partitions, CDC offsets, revision/lineage và việc manifest đã thực sự finalized. Hai tập ID khác nhau có thể cùng count=6 nên count equality **chưa đủ xác nhận source completeness**.

### 4.2. Sinh 24 logical events

~~~sql
CREATE TEMP TABLE dq_orders AS
WITH grid AS (
    SELECT
        n,
        CASE
            WHEN n<=12 THEN 'W1'
            ELSE 'W2'
        END AS window_id,
        CASE
            WHEN n BETWEEN 1 AND 6
              OR n BETWEEN 13 AND 18 THEN 'A'
            ELSE 'B'
        END AS tenant_id,
        CASE
            WHEN n<=12 THEN DATE '2026-12-09'
            ELSE DATE '2026-12-10'
        END AS event_date
    FROM generate_series(1,24) AS x(n)
)
SELECT
    g.n,
    'E' || LPAD(g.n::text,3,'0') AS event_id,
    g.window_id,
    g.tenant_id,
    CASE WHEN g.n IN (6,18)
         THEN 'CANCELLED'
         ELSE 'SETTLED'
    END AS order_status,
    CASE
        WHEN g.n IN (2,6,15,18,21) THEN NULL::text
        WHEN g.n=10 THEN 'CB99'
        WHEN g.n=14 THEN 'CA99'
        WHEN g.tenant_id='A' THEN 'CA01'
        ELSE 'CB01'
    END AS customer_id,
    CASE
        WHEN g.n IN (6,18) THEN NULL::numeric
        WHEN g.n=4 THEN -50::numeric
        WHEN g.n IN (12,24) THEN 0::numeric
        WHEN g.n=16 THEN -10::numeric
        WHEN g.n=7 THEN 80::numeric
        WHEN g.n=17 THEN 120::numeric
        ELSE 100::numeric
    END AS amount,
    CASE WHEN g.n IN (6,18)
         THEN NULL::numeric
         ELSE 100::numeric
    END AS ledger_amount,
    CASE
        WHEN g.n IN (6,18,11) THEN NULL::text
        WHEN g.n=5 THEN 'XXX'
        WHEN g.n=19 THEN 'EUR'
        ELSE 'VND'
    END AS currency,
    CASE
        WHEN g.n IN (8,9) THEN 'ORD-B-W1-DUP'
        WHEN g.n IN (22,23) THEN 'ORD-B-W2-DUP'
        ELSE 'ORD-' || LPAD(g.n::text,3,'0')
    END AS business_order_key,
    (g.event_date::text || ' 09:00:00+07')
        ::timestamptz AS event_time,
    CASE
        WHEN g.n=3 THEN
            TIMESTAMPTZ '2026-12-09 09:18:00+07'
        WHEN g.n=20 THEN
            TIMESTAMPTZ '2026-12-10 09:17:00+07'
        WHEN g.n=23 THEN
            TIMESTAMPTZ '2026-12-10 09:15:00+07'
        ELSE
            (g.event_date::text || ' 09:08:00+07')
                ::timestamptz
    END AS received_at
FROM grid g;
~~~

Kỳ vọng `dq_orders` có 24 events với `event_id` không trùng, bốn nhóm `window_id×tenant_id` mỗi nhóm 6 records. `business_order_key` có hai **duplicate groups** trong tenant B ở hai kỳ khác nhau. Không phải cứ order key giống nhau giữa hai tenant hoặc hai kỳ là duplicate: cần ghi rõ **business namespace**.

### 4.3. Kiểm nguồn và grain trước khi tính tỷ lệ

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS received_rows,
    COUNT(DISTINCT event_id) AS unique_events,
    COUNT(*) FILTER (
        WHERE order_status='SETTLED'
    ) AS eligible_business_orders
FROM dq_orders
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;

SELECT
    m.window_id,m.tenant_id,m.expected_unique,
    COUNT(o.event_id) AS observed_rows,
    COUNT(DISTINCT o.event_id) AS observed_unique,
    CASE
        WHEN m.finalized_at>m.assessment_as_of
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN COUNT(o.event_id)<>m.expected_unique
          OR COUNT(DISTINCT o.event_id)<>m.expected_unique
            THEN 'BLOCK_SOURCE_COUNT'
        ELSE 'SOURCE_COUNT_RECONCILED'
    END AS source_coverage_state
FROM dq_source_manifest m
LEFT JOIN dq_orders o
  ON o.window_id=m.window_id
 AND o.tenant_id=m.tenant_id
GROUP BY
    m.window_id,m.tenant_id,m.expected_unique,
    m.finalized_at,m.assessment_as_of
ORDER BY m.window_id,m.tenant_id;
~~~

Kỳ vọng bốn nhóm đều `received_rows=unique_events=6`; `eligible_business_orders` lần lượt **5, 6, 5, 6**. Bốn kết quả source coverage đều `SOURCE_COUNT_RECONCILED`. Vì dùng `LEFT JOIN` từ manifest, trường hợp một tenant/window hoàn toàn không có target rows **vẫn xuất hiện** trong báo cáo.

**Cảnh báo:** Một phép `LEFT JOIN` tạo **một dòng có phía phải NULL** dù không có record khớp. `COUNT(*)` sẽ đếm cả dòng placeholder đó. Phải `COUNT(o.event_id)` hoặc một khóa không NULL phía target. Nếu manifest không có expected row, cần phát hiện thiếu manifest từ ma trận expected source scopes, không chỉ JOIN các manifest vốn đã có.

---

## 5. PostgreSQL: nguồn tham chiếu có thẩm quyền và rule catalog

### 5.1. Lookup đúng tenant và event-time

~~~sql
CREATE TEMP TABLE dq_customer_reference (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    is_active boolean NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,customer_id),
    CHECK (valid_from<valid_to)
);

INSERT INTO dq_customer_reference VALUES
    ('A','CA01',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('A','CA02',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('B','CB01',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('B','CB02',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07');

CREATE TEMP TABLE dq_reference_snapshots (
    window_id text PRIMARY KEY,
    reference_snapshot_id text NOT NULL,
    finalized boolean NOT NULL,
    finalized_at timestamptz NOT NULL
);

INSERT INTO dq_reference_snapshots VALUES
    ('W1','REF-W1-V1',TRUE,
     TIMESTAMPTZ '2026-12-09 09:11:00+07'),
    ('W2','REF-W2-V1',TRUE,
     TIMESTAMPTZ '2026-12-10 09:11:00+07');
~~~

Trạng thái `finalized=TRUE` là **giả định của fixture**. Trong production, hệ master có thể cập nhật trễ, có effective-dated parent, CDC corrections hoặc nhiều phiên bản recorded-at. Một reference lookup trả `NULL` khi snapshot chưa hoàn chỉnh **không đủ bằng chứng để kết luận source key sai**: hãy đánh dấu `UNKNOWN_REFERENCE` và HOLD cho scope liên quan.

### 5.2. Danh mục 7 rules độc lập với kết quả chạy

~~~sql
CREATE TEMP TABLE dq_rule_catalog (
    rule_id text PRIMARY KEY,
    dimension text NOT NULL CHECK (
        dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS'
        )
    ),
    rule_version text NOT NULL,
    hard_block boolean NOT NULL,
    rule_owner text NOT NULL,
    effective_from timestamptz NOT NULL
);

INSERT INTO dq_rule_catalog VALUES
    ('R_CUSTOMER_REQUIRED','COMPLETENESS','rule-v1',
     FALSE,'identity-steward',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_AMOUNT_POSITIVE','VALIDITY','rule-v1',
     TRUE,'payments-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_CURRENCY_ALLOWED','VALIDITY','rule-v1',
     FALSE,'commerce-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_LEDGER_MATCH','ACCURACY','rule-v1',
     TRUE,'payments-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_CUSTOMER_REFERENCE','CONSISTENCY','rule-v1',
     FALSE,'identity-steward',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_ORDER_KEY_UNIQUE','UNIQUENESS','rule-v1',
     FALSE,'orders-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_RECEIVED_WITHIN_SLA','TIMELINESS','rule-v1',
     FALSE,'pipeline-oncall',
     TIMESTAMPTZ '2026-12-01 00:00:00+07');
~~~

Không suy quy tắc “đã được duyệt” chỉ vì có trong SQL. Ví dụ đã giả định `rule-v1` được owner phê duyệt. Hệ thống thật cần **approval record, eligibility version, source/ref version, effective interval, scope và test evidence**. Khi đổi luật, **giữ version cũ**, không cập nhật predicate rồi dùng cùng `rule_version` cho dữ liệu lịch sử.

### 5.3. Tại sao chỉ kết quả JOIN chưa đủ?

Giả sử bảng `dq_customer_reference` có **hai records active trùng khóa** (nếu production thiết kế composite effective-time không bảo đảm non-overlap), JOIN có thể **nhân hai lần event**, làm `COUNT(*)`, `SUM(amount)` và số findings tăng ảo. Cần:

- Kiểm uniqueness/temporal overlap của parent ở đúng `(tenant_id,customer_id,business_valid_time)`.
- Kiểm `COUNT(DISTINCT event_id)` khi cần biết affected business keys.
- Dùng semi-join `EXISTS` khi chỉ hỏi “có parent hợp lệ không?”, thay vì JOIN lấy mọi parent rows.
- Có trạng thái `AMBIGUOUS_REFERENCE` nếu nhiều parent candidates làm mất tính đúng đắn, không lấy `DISTINCT` để che bất thường.
- Không JOIN chỉ theo customer_id rồi bỏ tenant hoặc dùng latest reference cho event quá khứ.

---

## 6. PostgreSQL: tạo **168 verdicts** có trạng thái tường minh

### 6.1. Tính feature về duplicate group ở đúng grain

~~~sql
CREATE TEMP VIEW dq_order_features AS
SELECT
    o.*,
    COUNT(*) FILTER (
        WHERE o.order_status='SETTLED'
    ) OVER (
        PARTITION BY
            o.window_id,o.tenant_id,o.business_order_key
    ) AS settled_key_group_size
FROM dq_orders o;
~~~

Ở nhóm `tenant B / W1 / ORD-B-W1-DUP` có **2 SETTLED rows** (E008/E009); tương tự E022/E023 ở W2. Mỗi member trong nhóm trùng đều được đánh `FAIL` ở rule uniqueness, nên **4 failed records** chứ không phải chỉ **2 groups**. Nếu muốn số **extra duplicates** thay vì số violated records, metric khác phải được định nghĩa rõ (ví dụ nhóm size2 có 1 extra record).

### 6.2. Tính từng verdict một lần rồi trải thành dạng dài

~~~sql
CREATE TEMP VIEW dq_rule_verdicts AS
WITH base AS (
    SELECT
        o.*,
        rs.reference_snapshot_id,
        rs.finalized AS reference_finalized,
        m.source_snapshot_id,
        m.assessment_as_of,
        ref.customer_id AS matched_customer_id,
        ref.is_active AS matched_customer_active
    FROM dq_order_features o
    JOIN dq_source_manifest m
      ON m.window_id=o.window_id
     AND m.tenant_id=o.tenant_id
    LEFT JOIN dq_reference_snapshots rs
      ON rs.window_id=o.window_id
    LEFT JOIN dq_customer_reference ref
      ON ref.tenant_id=o.tenant_id
     AND ref.customer_id=o.customer_id
     AND o.event_time>=ref.valid_from
     AND o.event_time<ref.valid_to
)
SELECT
    b.window_id,b.tenant_id,b.event_id,
    b.order_status,b.source_snapshot_id,
    b.reference_snapshot_id,b.assessment_as_of,
    r.rule_id,r.dimension,r.rule_version,
    r.hard_block,r.rule_owner,
    v.verdict
FROM base b
CROSS JOIN LATERAL (
    VALUES
    (
        'R_CUSTOMER_REQUIRED',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.customer_id IS NULL
              OR BTRIM(b.customer_id)=''
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_AMOUNT_POSITIVE',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.amount IS NULL OR b.amount<=0
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_CURRENCY_ALLOWED',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.currency IS NULL
              OR b.currency NOT IN ('VND','USD')
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_LEDGER_MATCH',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.ledger_amount IS NULL
                THEN 'UNKNOWN'
            WHEN b.amount IS DISTINCT FROM b.ledger_amount
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_CUSTOMER_REFERENCE',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.customer_id IS NULL
              OR BTRIM(b.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN b.reference_finalized IS DISTINCT FROM TRUE
                THEN 'UNKNOWN'
            WHEN b.matched_customer_id IS NULL
              OR b.matched_customer_active IS DISTINCT FROM TRUE
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_ORDER_KEY_UNIQUE',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.business_order_key IS NULL
                THEN 'FAIL'
            WHEN b.settled_key_group_size>1
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_RECEIVED_WITHIN_SLA',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.event_time IS NULL
              OR b.received_at IS NULL
                THEN 'UNKNOWN'
            WHEN b.received_at >
                  b.event_time + INTERVAL '10 minutes'
                THEN 'FAIL'
            ELSE 'PASS'
        END
    )
) AS v(rule_id,verdict)
JOIN dq_rule_catalog r
  ON r.rule_id=v.rule_id
 AND r.effective_from<=b.event_time;
~~~

**Cấu trúc này tách ba giai đoạn:**

1. **Features**: xác định nhóm khóa, nguồn manifest, reference đúng tenant/effective time.
2. **Rule predicates**: mỗi rule trả đúng một trong `PASS/FAIL/UNKNOWN/NOT_APPLICABLE` với applicability rõ.
3. **Aggregate/report**: chỉ tổng hợp sau khi rule outcomes đã minh bạch.

Ở đây `JOIN dq_rule_catalog` tương đương một **rule version đã được duyệt** trong fixture. Trong production, không được dùng JOIN ấy để silently bỏ các rules đáng lẽ phải chạy: cần **expected rule × scope/window coverage query**, kiểm đúng version effective, và chặn khi rule thiếu hoặc bị suspend.

### 6.3. Kiểm đủ 24 × 7 dòng và từng trạng thái

~~~sql
SELECT
    verdict,
    COUNT(*) AS verdict_rows
FROM dq_rule_verdicts
GROUP BY verdict
ORDER BY verdict;

SELECT
    COUNT(*) AS total_verdicts,
    COUNT(DISTINCT event_id) AS distinct_events,
    COUNT(DISTINCT rule_id) AS rule_count
FROM dq_rule_verdicts;

-- Không được có nhiều dòng cho cùng event/rule.
SELECT window_id,tenant_id,event_id,rule_id,
       COUNT(*) AS duplicates
FROM dq_rule_verdicts
GROUP BY window_id,tenant_id,event_id,rule_id
HAVING COUNT(*)<>1;
~~~

Kết quả dự kiến:

| Verdict | Số dòng |
| --- | ---: |
| **PASS** | **126** |
| **FAIL** | **25** |
| **UNKNOWN** | **0** |
| **NOT_APPLICABLE** | **17** |
| **Tổng** | **168** |

Truy vấn duplicate phải trả **0 dòng**. Nếu tổng thấp hơn 168, có thể do source mất event, rule registry thiếu row, join/effective-time loại dữ liệu hoặc job chưa chạy. Nếu cao hơn, cần điều tra duplicate source, fanout reference hoặc nhân version rule.

### 6.4. Kiểm rõ tất cả tên rule và dimension

~~~sql
SELECT
    rule_id,dimension,rule_version,
    COUNT(*) FILTER (WHERE verdict='PASS') AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS fail_count,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable_count
FROM dq_rule_verdicts
GROUP BY rule_id,dimension,rule_version
ORDER BY rule_id;
~~~

Kỳ vọng:

| Rule ID | PASS | FAIL | UNKNOWN | N/A | Eligible |
| --- | ---: | ---: | ---: | ---: | ---: |
| R_CUSTOMER_REQUIRED | **19** | **3** | 0 | 2 | 22 |
| R_AMOUNT_POSITIVE | **18** | **4** | 0 | 2 | 22 |
| R_CURRENCY_ALLOWED | **19** | **3** | 0 | 2 | 22 |
| R_LEDGER_MATCH | **16** | **6** | 0 | 2 | 22 |
| R_CUSTOMER_REFERENCE | **17** | **2** | 0 | **5** | **19** |
| R_ORDER_KEY_UNIQUE | **18** | **4** | 0 | 2 | 22 |
| R_RECEIVED_WITHIN_SLA | **19** | **3** | 0 | 2 | 22 |
| **Tổng** | **126** | **25** | **0** | **17** | **151** |

**Giải thích mẫu số FK:** 2 đơn CANCELLED và 3 đơn SETTLED thiếu customer_id là **N/A đối với phép kiểm tồn tại parent**; không tự gọi chúng là “FK PASS”, cũng không đếm chúng thêm lần nữa thành “orphan”. Customer required rule giữ riêng 3 lỗi thiếu khóa.

## 7. Đo tỷ lệ đạt với `FILTER`, `SUM(CASE)` và `AVG`

### 7.1. `FILTER`: cách rõ ràng trong PostgreSQL

~~~sql
SELECT
    rule_id,dimension,
    COUNT(*) FILTER (WHERE verdict='PASS') AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS fail_count,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable_count,
    COUNT(*) FILTER (
        WHERE verdict IN ('PASS','FAIL','UNKNOWN')
    ) AS eligible_count,
    ROUND(
        100.0*COUNT(*) FILTER (WHERE verdict='PASS')
        /NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('PASS','FAIL','UNKNOWN')
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_rule_verdicts
GROUP BY rule_id,dimension
ORDER BY rule_id;
~~~

Khi UNKNOWN=0, `verified_pass_share_pct` là tỷ lệ đạt của rule trên eligible. Nếu UNKNOWN>0, đây chỉ là **tỷ phần đã xác minh PASS** trên toàn eligible, không phải ước lượng true quality cho những bản ghi chưa thể xác minh.

| Rule | PASS / Eligible | Tỷ lệ |
| --- | --- | ---: |
| R_CUSTOMER_REQUIRED | 19/22 | **86,36%** |
| R_AMOUNT_POSITIVE | 18/22 | **81,82%** |
| R_CURRENCY_ALLOWED | 19/22 | **86,36%** |
| R_LEDGER_MATCH | 16/22 | **72,73%** |
| R_CUSTOMER_REFERENCE | 17/19 | **89,47%** |
| R_ORDER_KEY_UNIQUE | 18/22 | **81,82%** |
| R_RECEIVED_WITHIN_SLA | 19/22 | **86,36%** |

Không được dùng “Validity 81,82%” để đại diện cả chiều Validity: `R_AMOUNT_POSITIVE` và `R_CURRENCY_ALLOWED` là **hai rule khác nhau**, có thể cùng FAIL một record. Muốn dimension score phải định nghĩa rõ grain, overlap, version, weight và hard veto.

### 7.2. Cách tương đương bằng `SUM(CASE WHEN...)`

~~~sql
SELECT
    rule_id,
    SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)
        AS pass_count,
    SUM(CASE WHEN verdict='FAIL' THEN 1 ELSE 0 END)
        AS fail_count,
    SUM(CASE WHEN verdict='UNKNOWN' THEN 1 ELSE 0 END)
        AS unknown_count,
    SUM(CASE
        WHEN verdict IN ('PASS','FAIL','UNKNOWN')
            THEN 1 ELSE 0
    END) AS eligible_count,
    ROUND(
        100.0*
        SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)
        /NULLIF(
            SUM(CASE
                WHEN verdict IN ('PASS','FAIL','UNKNOWN')
                    THEN 1 ELSE 0
            END),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_rule_verdicts
GROUP BY rule_id
ORDER BY rule_id;
~~~

Kết quả phải khớp `FILTER`. `CASE` phù hợp khi cần chuyển sang SQL dialect chưa hỗ trợ `FILTER`. Tránh `SUM(CASE WHEN ... THEN 1 END)` mà không kiểm `NULL` trên tập rỗng, và tránh `WHERE verdict='PASS'` trước GROUP BY vì đã tự loại mẫu số FAIL/UNKNOWN.

### 7.3. `AVG` gọn nhưng chỉ tính trên các dòng đã phân loại

~~~sql
SELECT
    rule_id,
    ROUND(
        100.0*AVG(CASE
            WHEN verdict='PASS' THEN 1.0
            WHEN verdict='FAIL' THEN 0.0
            ELSE NULL
        END),2
    ) AS observed_pass_pct,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown_count
FROM dq_rule_verdicts
GROUP BY rule_id;
~~~

Trong fixture, `observed_pass_pct` bằng tỷ lệ `FILTER` vì UNKNOWN=0. Nhưng `AVG` **bỏ qua** UNKNOWN/N/A; nếu evidence mất, phần trăm có thể tăng dù chất lượng thực chưa cải thiện. Luôn kèm `unknown_count`, `evaluated_count` và quality gate. PostgreSQL không nhận trực tiếp `AVG(boolean)`; `COUNT(verdict='PASS')` cũng không đúng vì nó đếm FALSE như một giá trị non-NULL.

### 7.4. Mẫu số 0 là một trạng thái riêng

~~~sql
WITH only_na AS (
    SELECT 'NOT_APPLICABLE'::text AS verdict
)
SELECT
    COUNT(*) FILTER (
        WHERE verdict IN ('PASS','FAIL','UNKNOWN')
    ) AS eligible,
    ROUND(
        100.0*COUNT(*) FILTER (WHERE verdict='PASS')
        /NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('PASS','FAIL','UNKNOWN')
            ),0
        ),2
    ) AS verified_pass_share_pct,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE verdict IN ('PASS','FAIL','UNKNOWN')
        )=0 THEN 'NO_ELIGIBLE'
        ELSE 'HAS_ELIGIBLE'
    END AS state
FROM only_na;
~~~

Kết quả `eligible=0`, tỷ lệ **NULL**, trạng thái **NO_ELIGIBLE**. `NULLIF(denominator,0)` tránh lỗi chia cho 0 nhưng **chưa đủ**; pipeline phải lưu trạng thái, không tự `COALESCE(NULL,100)` để báo quality tốt. Khi source chưa final hoặc job không chạy, `NO_ELIGIBLE` cũng không được tự suy từ bảng empty.

---

## 8. Tạo metric có mẫu số, UNKNOWN và trạng thái kiểm soát

### 8.1. Đếm trước, tính tỷ lệ sau

~~~sql
CREATE TEMP VIEW dq_rule_counts AS
SELECT
    window_id,tenant_id,rule_id,
    dimension,rule_version,
    BOOL_OR(hard_block) AS hard_block,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (WHERE verdict='PASS') AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS fail_count,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable_count
FROM dq_rule_verdicts
GROUP BY
    window_id,tenant_id,rule_id,
    dimension,rule_version;

CREATE TEMP VIEW dq_rule_metrics AS
SELECT
    c.*,
    (c.pass_count+c.fail_count+c.unknown_count)
        AS eligible_count,
    (c.pass_count+c.fail_count)
        AS classified_count,
    ROUND(
        100.0*c.pass_count
        /NULLIF(
            c.pass_count+c.fail_count+c.unknown_count,0
        ),2
    ) AS verified_pass_share_pct,
    ROUND(
        100.0*c.pass_count
        /NULLIF(c.pass_count+c.fail_count,0),2
    ) AS observed_pass_pct,
    CASE
        WHEN c.verdict_rows<>(
            c.pass_count+c.fail_count
            +c.unknown_count+c.not_applicable_count
        ) THEN 'BLOCK_COUNT_INVARIANT'
        WHEN c.pass_count+c.fail_count+c.unknown_count=0
            THEN 'NO_ELIGIBLE'
        WHEN c.unknown_count>0
            THEN 'HOLD_EVIDENCE'
        WHEN c.fail_count=0
            THEN 'PASS'
        WHEN c.hard_block
            THEN 'BLOCK'
        ELSE 'REVIEW'
    END AS rule_decision
FROM dq_rule_counts c;
~~~

**Phân biệt:**

- `verified_pass_share_pct` dùng cả UNKNOWN trong eligible, là **tỷ phần chắc chắn PASS**.
- `observed_pass_pct` chỉ có PASS/FAIL đã xác minh, nên **không đủ để chứng nhận overall quality** nếu UNKNOWN>0.
- `NO_ELIGIBLE` khác `PASS` và khác `NOT_EVALUATED`.
- `rule_decision='REVIEW'` cho soft rule có FAIL là policy minh họa. Production có thể có min count, threshold và phê duyệt riêng mà không xóa finding gốc.
- `hard_block` từ rule catalog/risk, không suy dựa trên phần trăm.

### 8.2. Tính 28 metric rows theo scope

~~~sql
SELECT
    window_id,tenant_id,rule_id,rule_version,
    pass_count,fail_count,unknown_count,
    not_applicable_count,eligible_count,
    verified_pass_share_pct,observed_pass_pct,
    rule_decision
FROM dq_rule_metrics
ORDER BY window_id,tenant_id,rule_id;

SELECT
    COUNT(*) AS metric_rows,
    SUM(pass_count) AS pass_total,
    SUM(fail_count) AS fail_total,
    SUM(unknown_count) AS unknown_total,
    SUM(not_applicable_count) AS na_total,
    SUM(eligible_count) AS eligible_total
FROM dq_rule_metrics;
~~~

Kỳ vọng: **4 scopes × 7 rules = 28 metric rows**; totals **PASS126, FAIL25, UNKNOWN0, N/A17, eligible151**. Nếu SUM các count components không bằng tổng verdict rows, đã có lỗi metric logic hoặc status ngoài tập mong đợi.

~~~sql
SELECT
    window_id,tenant_id,rule_id
FROM dq_rule_metrics
WHERE verdict_rows<>pass_count+fail_count
                    +unknown_count+not_applicable_count;
~~~

Kết quả kỳ vọng **0 dòng**. Kiểm bảo toàn này cần đi kèm rule-execution coverage; nếu nguyên một rule không chạy, các metric rows còn lại vẫn có thể có count conservation hoàn hảo.

---

## 9. Tỷ lệ theo window/tenant và tỷ lệ tổng phải đúng trọng số

### 9.1. Tính tỷ lệ từ tử số và mẫu số cộng được

~~~sql
SELECT
    window_id,tenant_id,
    SUM(pass_count) AS passes,
    SUM(fail_count) AS failures,
    SUM(unknown_count) AS unknown,
    SUM(eligible_count) AS eligible_rule_observations,
    ROUND(
        100.0*SUM(pass_count)
        /NULLIF(SUM(eligible_count),0),2
    ) AS rule_observation_pass_pct
FROM dq_rule_metrics
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;
~~~

| Window | Tenant | PASS | FAIL | Eligible rule observations | PASS % |
| --- | --- | ---: | ---: | ---: | ---: |
| W1 | A | **29** | **5** | **34** | **85,29%** |
| W1 | B | **35** | **7** | **42** | **83,33%** |
| W2 | A | **29** | **5** | **34** | **85,29%** |
| W2 | B | **33** | **8** | **41** | **80,49%** |
| **Tổng** | | **126** | **25** | **151** | **83,44%** |

`R_CUSTOMER_REFERENCE` có N/A khi customer ID thiếu, nên W2/B có **41** eligible rule observations, không phải 42. `SUM(pass_count) / SUM(eligible_count)` là tỷ lệ trên các **lần đánh giá rule**; không phải tỷ lệ đơn hàng sạch.

### 9.2. `GROUPING SETS`: báo theo kỳ và tổng

~~~sql
SELECT
    CASE WHEN GROUPING(window_id)=1
         THEN '(ALL_WINDOWS)'
         ELSE window_id
    END AS window_scope,
    CASE WHEN GROUPING(tenant_id)=1
         THEN '(ALL_TENANTS)'
         ELSE tenant_id
    END AS tenant_scope,
    SUM(pass_count) AS passes,
    SUM(fail_count) AS failures,
    SUM(eligible_count) AS eligible,
    ROUND(
        100.0*SUM(pass_count)
        /NULLIF(SUM(eligible_count),0),2
    ) AS verified_pass_share_pct
FROM dq_rule_metrics
GROUP BY GROUPING SETS (
    (window_id,tenant_id),
    (window_id),
    ()
)
ORDER BY window_scope,tenant_scope;
~~~

Tổng W1: **64/76=84,21%**; W2: **62/75=82,67%**; toàn bộ: **126/151=83,44%**. Đây là **bảy dòng**: bốn tenant/window, hai window subtotal, một grand total. `GROUPING(...)` phân biệt subtotal với dữ liệu gốc NULL, tránh gán “ALL” sai.

### 9.3. Ví dụ vì sao `AVG(pct)` không phải global pass rate

~~~sql
WITH groups AS (
    SELECT 'A'::text AS label,99 AS passed,100 AS eligible
    UNION ALL
    SELECT 'B',1,10
)
SELECT
    ROUND(AVG(100.0*passed/eligible),2)
        AS unweighted_macro_pct,
    ROUND(
        100.0*SUM(passed)/NULLIF(SUM(eligible),0),2
    ) AS population_weighted_pct
FROM groups;
~~~

Kết quả: **54,50%** nếu trung bình hai tỷ lệ không trọng số, nhưng **90,91%** trên toàn population (100 PASS/110 eligible). Macro-average có thể hợp lệ để mỗi tenant có trọng số bằng nhau, **nhưng phải gọi đúng tên**. Nếu mục tiêu là tỷ lệ PASS trên toàn bộ eligible units, hãy tính tổng tử/tổng mẫu; đừng trung bình các tỷ lệ đã làm tròn.

## 10. Tỷ lệ bản ghi sạch khác tỷ lệ đạt theo rule

### 10.1. Đếm FAIL findings và distinct affected IDs

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS rule_finding_occurrences,
    COUNT(DISTINCT event_id) AS unique_affected_events
FROM dq_rule_verdicts
WHERE verdict='FAIL'
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;

SELECT
    COUNT(*) FILTER (WHERE verdict='FAIL')
        AS rule_findings,
    COUNT(DISTINCT event_id) FILTER (
        WHERE verdict='FAIL'
    ) AS unique_affected_events
FROM dq_rule_verdicts;
~~~

Kết quả:

| Window | Tenant | FAIL findings | Distinct affected IDs |
| --- | --- | ---: | ---: |
| W1 | A | **5** | **4** |
| W1 | B | **7** | **6** |
| W2 | A | **5** | **4** |
| W2 | B | **8** | **6** |
| **Tổng** | | **25** | **20** |

Bốn events sai amount đồng thời sai ledger; E023 vừa trùng khóa vừa đến muộn. Vì vậy **25 lần vi phạm rule trên 20 logical events**, không phải 25 đơn hàng sai. Với dữ liệu production, `event_id` có thể chỉ unique bên trong tenant/source; khi ấy distinct business grain phải là **composite identity** có version rõ, không gộp hai khách hàng khác tenant cùng mã.

### 10.2. Đếm SETTLED orders đạt toàn bộ required rules

~~~sql
CREATE TEMP VIEW dq_event_quality AS
SELECT
    window_id,tenant_id,event_id,
    COUNT(*) AS rule_evaluations,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS passed_rules,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS failed_rules,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown_rules,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable_rules
FROM dq_rule_verdicts
GROUP BY window_id,tenant_id,event_id;

SELECT
    COUNT(*) FILTER (
        WHERE o.order_status='SETTLED'
    ) AS eligible_orders,
    COUNT(*) FILTER (
        WHERE o.order_status='SETTLED'
          AND q.rule_evaluations=7
          AND q.failed_rules=0
          AND q.unknown_rules=0
    ) AS all_rules_clean_orders,
    COUNT(*) FILTER (
        WHERE o.order_status='SETTLED'
          AND q.failed_rules>0
    ) AS affected_orders,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE o.order_status='SETTLED'
              AND q.rule_evaluations=7
              AND q.failed_rules=0
              AND q.unknown_rules=0
        ) /NULLIF(
            COUNT(*) FILTER (
                WHERE o.order_status='SETTLED'
            ),0
        ),2
    ) AS all_rules_clean_pct
FROM dq_orders o
LEFT JOIN dq_event_quality q
  ON q.window_id=o.window_id
 AND q.tenant_id=o.tenant_id
 AND q.event_id=o.event_id;
~~~

Kết quả: **22 eligible orders**, **20 affected**, **2 all-rules-clean** là **E001 và E013**, tỷ lệ **2/22≈9,09%**. Đừng nhầm với 126/151≈83,44% tỷ lệ đạt tính trên từng lần đánh giá rule.

Phép `q.rule_evaluations=7` giúp không coi một event chỉ có kết quả của **một** rule PASS thành “đạt toàn bộ”. Trong production, phải lấy `expected_rules` từ **approved rule assignments theo scope/version/effective time**, không hardcode 7.

### 10.3. `BOOL_AND` và bẫy rule chưa chạy

~~~sql
SELECT
    event_id,
    BOOL_AND(
        verdict IN ('PASS','NOT_APPLICABLE')
    ) AS no_fail_or_unknown_in_observed_rows
FROM dq_rule_verdicts
GROUP BY event_id;
~~~

`BOOL_AND` ở đây chỉ cho biết **những verdict rows đang tồn tại** đều đạt/không áp dụng. Nếu 6/7 rules không chạy và một rule PASS, nó vẫn TRUE. Muốn xác nhận all-rules clean phải so **source manifest, expected rule set, rule execution coverage và UNKNOWN count**, không chỉ `BOOL_AND`.

### 10.4. Đừng quên record bị CANCELLED và record không đến

Hai CANCELLED events E006/E018 có bảy N/A verdict mỗi event, không thuộc mẫu số 22 SETTLED. Nếu dùng `BOOL_AND` trên trạng thái `PASS hoặc NOT_APPLICABLE`, cả hai có thể được xem “không có FAIL”; chúng **không nên được gán vào tử số SETTLED sạch**. Tương tự một logical event mất từ source target sẽ **không có dòng verdict**, cần được phát hiện bằng manifest độc lập.

---

## 11. Kiểm soát JOIN fanout, missing rule và thiếu source

### 11.1. Một JOIN sai có thể nhân số dòng

~~~sql
WITH fake_reference_versions AS (
    SELECT 'CA01'::text AS customer_id,
           'r1'::text AS version
    UNION ALL
    SELECT 'CA01','r2'
),
joined AS (
    SELECT
        o.event_id,o.customer_id,
        f.version
    FROM dq_orders o
    JOIN fake_reference_versions f
      ON f.customer_id=o.customer_id
    WHERE o.event_id='E001'
)
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT event_id) AS distinct_orders
FROM joined;
~~~

Kết quả: **2 joined rows**, nhưng **1 distinct order**. `SUM(o.amount)` sau JOIN cũng có thể bị nhân đôi. Trong production cần kiểm:

- Business grain và JOIN keys có đúng `tenant_id`, source/version và event_time không?
- Reference master có duplicate rows hoặc overlapping validity intervals không?
- Khi chỉ cần biết parent tồn tại, có thể dùng `EXISTS` (semi-join) thay vì JOIN lấy mọi candidates?
- Nếu parent có nhiều candidates, có cần trạng thái `AMBIGUOUS_REFERENCE` và HOLD không?
- Có thể áp unique constraint ở reference effective-date scope không?

`COUNT(DISTINCT ...)` là công cụ chống double-count trong **một metric**, nhưng không chữa được tất cả các JOIN sai, `SUM(amount)` sai hoặc việc quyết định business identity không rõ.

### 11.2. Dựng ma trận các rule bắt buộc phải chạy

~~~sql
WITH expected AS (
    SELECT
        m.window_id,m.tenant_id,r.rule_id
    FROM dq_source_manifest m
    CROSS JOIN dq_rule_catalog r
    WHERE r.effective_from<=
        CASE WHEN m.window_id='W1'
            THEN TIMESTAMPTZ '2026-12-09 09:00:00+07'
            ELSE TIMESTAMPTZ '2026-12-10 09:00:00+07'
        END
)
SELECT
    e.window_id,e.tenant_id,e.rule_id,
    'MISSING_RULE_MEASUREMENT' AS issue
FROM expected e
LEFT JOIN dq_rule_metrics x
  ON x.window_id=e.window_id
 AND x.tenant_id=e.tenant_id
 AND x.rule_id=e.rule_id
WHERE x.rule_id IS NULL
ORDER BY e.window_id,e.tenant_id,e.rule_id;
~~~

Kỳ vọng **0 dòng thiếu**. Có **4 scope × 7 rules = 28 expected measurements**. Ở production, ma trận này cần rule assignment theo tenant, dataset, business use case, applicability và rule version; không được sinh expected **từ chính bảng measurement** đã mất rule.

### 11.3. Nối manifest và kết quả theo scope mà không nhân mẫu số

~~~sql
CREATE TEMP VIEW dq_scope_coverage AS
WITH observed AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) AS source_rows,
        COUNT(DISTINCT event_id) AS source_unique_ids
    FROM dq_orders
    GROUP BY window_id,tenant_id
),
evaluated AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) AS verdict_rows,
        COUNT(DISTINCT event_id) AS events_with_verdicts
    FROM dq_rule_verdicts
    GROUP BY window_id,tenant_id
),
expected_rules AS (
    SELECT COUNT(*) AS required_rule_count
    FROM dq_rule_catalog
    WHERE rule_version='rule-v1'
)
SELECT
    m.window_id,m.tenant_id,
    m.source_snapshot_id,m.expected_unique,
    COALESCE(o.source_rows,0) AS source_rows,
    COALESCE(o.source_unique_ids,0)
        AS source_unique_ids,
    COALESCE(v.verdict_rows,0) AS verdict_rows,
    COALESCE(v.events_with_verdicts,0)
        AS events_with_verdicts,
    r.required_rule_count,
    CASE
        WHEN m.finalized_at>m.assessment_as_of
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN COALESCE(o.source_rows,0)<>m.expected_unique
          OR COALESCE(o.source_unique_ids,0)<>m.expected_unique
            THEN 'BLOCK_SOURCE_COVERAGE'
        WHEN COALESCE(v.events_with_verdicts,0)
                 <>m.expected_unique
          OR COALESCE(v.verdict_rows,0)
                 <>m.expected_unique*r.required_rule_count
            THEN 'HOLD_RULE_EXECUTION_COVERAGE'
        ELSE 'COVERED'
    END AS coverage_state
FROM dq_source_manifest m
LEFT JOIN observed o
  ON o.window_id=m.window_id
 AND o.tenant_id=m.tenant_id
LEFT JOIN evaluated v
  ON v.window_id=m.window_id
 AND v.tenant_id=m.tenant_id
CROSS JOIN expected_rules r;

SELECT *
FROM dq_scope_coverage
ORDER BY window_id,tenant_id;
~~~

Kết quả: bốn scopes đều **COVERED**. Mỗi scope có **6 received rows, 6 unique events, 42 verdicts, 7 required rules**. Cần chạy thêm phép kiểm **một verdict cho một (event_id,rule_id)** ở phần 6.3; chỉ có 42 dòng là chưa đủ nếu một rule bị mất, một rule khác bị nhân đôi.

`LEFT JOIN` từ manifest giữ được các scope có expected source nhưng hoàn toàn thiếu target records. Nếu manifest **cũng mất một scope**, phải kiểm từ một danh sách **expected tenants/partitions** bên ngoài manifest hiện có.

### 11.4. Cách xử lý sai lệch coverage

Nếu coverage không phải `COVERED`:

1. Xác nhận manifest và source event ID set/offsets là độc lập và đã final.
2. Kiểm missing/duplicate business IDs, raw retries và CDC revisions.
3. Kiểm rule coverage theo assignment/version; rule timeout có thể không tạo row.
4. Kiểm reference JOIN có nhân event/rule hay không.
5. Kiểm status UNKNOWN và quorum evidence, không điền giả 0 FAIL.
6. Chặn publish scope chịu ảnh hưởng theo risk.
7. Sửa missing evidence hoặc reprocess có idempotency.
8. Đối soát trước/sau từ cùng source version và giữ audit.

**Đừng dùng `COALESCE(missing_metric,0)` như bằng chứng “không có lỗi”.** COALESCE số dòng quan sát để hiển thị có thể hợp lệ; trạng thái quyết định phải là **thiếu rule/source evidence**.

---

## 12. Kết hợp tỷ lệ đạt với quality gate

### 12.1. Hard veto và soft triage là hai quyết định khác nhau

Nếu dữ liệu thuộc một CDE trọng yếu P0, một **verified hard-rule violation** có thể làm `BLOCK_PUBLISH` dù tỷ lệ đạt ở scope rất cao. Từ góc nhìn giám sát, soft rules có thể `WATCH/REVIEW` theo tỷ lệ/số lượng để quản lý notification; điều đó không có nghĩa records lỗi được phép xuất như dữ liệu sạch.

Một gate cần xét riêng:

- **Source coverage** theo manifest.
- **Required rule execution coverage** và version có hiệu lực.
- **UNKNOWN evidence**, bao gồm ledger/reference/timestamps.
- **Verified hard-rule failures** trên CDE quan trọng.
- **Soft failures** và yêu cầu quarantine/correction.
- **Consumer approval** nếu partial publish.
- Audit của original/corrected snapshot và SLA breaches.

### 12.2. SQL gate theo scope

~~~sql
CREATE TEMP VIEW dq_scope_quality_gate AS
WITH findings AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
        ) AS all_failures,
        COUNT(DISTINCT event_id) FILTER (
            WHERE verdict='FAIL'
        ) AS affected_events,
        COUNT(*) FILTER (
            WHERE verdict='UNKNOWN'
        ) AS unknown_evaluations,
        COUNT(*) FILTER (
            WHERE hard_block AND verdict='FAIL'
        ) AS hard_failures
    FROM dq_rule_verdicts
    GROUP BY window_id,tenant_id
)
SELECT
    c.window_id,c.tenant_id,c.coverage_state,
    f.all_failures,f.affected_events,
    f.unknown_evaluations,f.hard_failures,
    CASE
        WHEN COALESCE(f.hard_failures,0)>0
            THEN 'BLOCK_PUBLISH'
        WHEN c.coverage_state<>'COVERED'
          OR COALESCE(f.unknown_evaluations,0)>0
            THEN 'HOLD_EVIDENCE'
        WHEN COALESCE(f.all_failures,0)>0
            THEN 'HOLD_RECORD_QUARANTINE'
        ELSE 'PASS_FULL'
    END AS publication_gate
FROM dq_scope_coverage c
LEFT JOIN findings f
  ON f.window_id=c.window_id
 AND f.tenant_id=c.tenant_id;

SELECT *
FROM dq_scope_quality_gate
ORDER BY window_id,tenant_id;
~~~

Kỳ vọng:

| Window | Tenant | FAIL findings | Affected IDs | Hard findings | Publication gate |
| --- | --- | ---: | ---: | ---: | --- |
| W1 | A | **5** | **4** | **2** | **BLOCK_PUBLISH** |
| W1 | B | **7** | **6** | **3** | **BLOCK_PUBLISH** |
| W2 | A | **5** | **4** | **3** | **BLOCK_PUBLISH** |
| W2 | B | **8** | **6** | **2** | **BLOCK_PUBLISH** |

Tổng **10 hard findings trên 6 unique payment events** (E004, E007, E012, E016, E017, E024). Mỗi scope có hard errors, nên cả bốn gate là BLOCK bất kể tỷ lệ pass. Nếu vừa có verified hard fail vừa có UNKNOWN khác, gate chính vẫn BLOCK nhưng phải **giữ cờ UNKNOWN**, không giả là mọi thứ đã đủ evidence.

**Policy minh họa:** ở đây hard veto ưu tiên trước HOLD_EVIDENCE để không che lỗi nghiêm trọng đã xác nhận. Các tổ chức có thể định nghĩa mã trạng thái khác nhưng **không cho phép publish thiếu bằng chứng**.

### 12.3. Một rule PASS không đồng nghĩa dataset PASS

Ví dụ `R_CUSTOMER_REFERENCE` ở W2/B có **5 PASS/5 eligible**, E021 thiếu ID là **N/A đối với FK** (và FAIL ở customer-required). Dù rule này đạt **100% trên eligible**, scope W2/B vẫn BLOCK vì E024 sai amount/ledger. Không sử dụng status của một rule để phê duyệt cả pipeline.

### 12.4. Lưu provenance trong metric output

~~~text
DATA_QUALITY / CONDITIONAL_AGGREGATE_METRIC
dataset=orders_fixture
scope=W2/tenant_B
source_snapshot_id=SRC-W2-B-V1
rule_id=R_CUSTOMER_REFERENCE
rule_version=rule-v1
quality_dimension=CONSISTENCY
grain=logical_order_event
eligibility=SETTLED_WITH_CUSTOMER_ID
reference_snapshot_id=REF-W2-V1
reference_finalized=TRUE
assessment_as_of=2026-12-10T09:25:00+07:00
source_expected_unique=6
population=6
eligible=5
pass=5
fail=0
unknown=0
not_applicable=1
verified_pass_share_pct=100.00
rule_decision=PASS
scope_publication_gate=BLOCK_PUBLISH
gate_reason=R_AMOUNT_POSITIVE_AND_R_LEDGER_MATCH_FAILURES
~~~

Bản ghi metric cần chứa `source_ref/rule_ref/owner/as_of` và các số đếm để người khác có thể tính lại. Không đưa payload chứa PII, thẻ thanh toán hoặc account secrets vào telemetry công khai; evidence chi tiết nên dùng opaque reference và ACL. Khi rule/policy đổi, ghi **version mới** và giữ lịch sử metrics, tránh làm dashboard “cải thiện” do thay định nghĩa.

## 13. Java 17: tính lại toàn bộ metric từ dữ liệu đầu vào

Đoạn Java dưới đây không đọc kết quả từ SQL. Nó **tự tạo 24 events theo cùng casebook**, tự xác định duplicate groups và tự đánh giá bảy rules với đúng eligibility, rồi so với **oracle expected counts đã được khai báo**. Điều này giúp bắt các lỗi như **đếm FALSE bằng COUNT**, **quên NULL**, **đếm một event nhiều lần**, **bỏ N/A của FK** hoặc **đổi phạm vi tenant/window**.

**Giới hạn:** Đây là chương trình Java 17 thuần minh họa logic, chưa phải triển khai streaming/batch production. Nó không kết nối nguồn authority thật, không quản lý thời gian hiệu lực nhiều bản reference, transaction checkpoint, role approval hay thẩm định business truth. SQL/Java đồng ý không đủ để chứng minh yêu cầu nghiệp vụ đã đúng; vẫn cần owner review và golden cases độc lập.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public class ConditionalAggregateDataQuality {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    record Rule(
        String id, String dimension, boolean hardBlock
    ) {}

    record Order(
        int n, String id, String window, String tenant,
        String status, String customerId,
        BigDecimal amount, BigDecimal ledgerAmount,
        String currency, String businessKey,
        Instant eventTime, Instant receivedAt
    ) {}

    static final List<Rule> RULES = List.of(
        new Rule("R_CUSTOMER_REQUIRED","COMPLETENESS",false),
        new Rule("R_AMOUNT_POSITIVE","VALIDITY",true),
        new Rule("R_CURRENCY_ALLOWED","VALIDITY",false),
        new Rule("R_LEDGER_MATCH","ACCURACY",true),
        new Rule("R_CUSTOMER_REFERENCE","CONSISTENCY",false),
        new Rule("R_ORDER_KEY_UNIQUE","UNIQUENESS",false),
        new Rule("R_RECEIVED_WITHIN_SLA","TIMELINESS",false)
    );

    static class Counts {
        int pass, fail, unknown, na;
        void add(Verdict v) {
            switch (v) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case UNKNOWN -> unknown++;
                case NOT_APPLICABLE -> na++;
            }
        }
        int eligible() {
            return pass + fail + unknown;
        }
        int total() {
            return eligible() + na;
        }
        int[] asArray() {
            return new int[]{pass,fail,unknown,na};
        }
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static BigDecimal n(String value) {
        return new BigDecimal(value);
    }

    static String eventId(int n) {
        return String.format(Locale.ROOT,"E%03d",n);
    }

    static Order event(int i) {
        String w = i<=12 ? "W1" : "W2";
        String tenant = (i>=1 && i<=6)
                      || (i>=13 && i<=18)
            ? "A" : "B";
        String day = w.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        String status = (i==6 || i==18)
            ? "CANCELLED" : "SETTLED";

        String customer;
        if (Set.of(2,6,15,18,21).contains(i))
            customer = null;
        else if (i==10)
            customer = "CB99";
        else if (i==14)
            customer = "CA99";
        else
            customer = tenant.equals("A")
                ? "CA01" : "CB01";

        BigDecimal amount;
        BigDecimal ledger;
        if (status.equals("CANCELLED")) {
            amount = null;
            ledger = null;
        } else {
            ledger = n("100");
            if (i==4) amount = n("-50");
            else if (i==12 || i==24)
                amount = n("0");
            else if (i==16) amount = n("-10");
            else if (i==7) amount = n("80");
            else if (i==17) amount = n("120");
            else amount = n("100");
        }

        String currency = (i==6 || i==18 || i==11)
            ? null : (i==5 ? "XXX"
                : i==19 ? "EUR" : "VND");

        String orderKey;
        if (i==8 || i==9)
            orderKey = "ORD-B-W1-DUP";
        else if (i==22 || i==23)
            orderKey = "ORD-B-W2-DUP";
        else
            orderKey = eventId(i).replace("E","ORD-");

        String receiveClock = i==3 ? "02:18:00Z"
            : i==20 ? "02:17:00Z"
            : i==23 ? "02:15:00Z"
            : "02:08:00Z";

        return new Order(
            i,eventId(i),w,tenant,status,
            customer,amount,ledger,currency,orderKey,
            Instant.parse(day+"T02:00:00Z"),
            Instant.parse(day+"T"+receiveClock)
        );
    }

    static List<Order> sourceEvents() {
        return java.util.stream.IntStream
            .rangeClosed(1,24)
            .mapToObj(
                ConditionalAggregateDataQuality::event
            )
            .toList();
    }

    static Map<String,Integer> duplicateGroupSizes(
        List<Order> source
    ) {
        Map<String,Integer> result = new HashMap<>();
        for (Order e : source) {
            if (!"SETTLED".equals(e.status())) continue;
            String key = e.window()+"|"+e.tenant()
                       +"|"+e.businessKey();
            result.merge(key,1,Integer::sum);
        }
        return result;
    }

    static Verdict eval(
        Order e,Rule r,
        Map<String,Integer> groups,
        boolean referenceFinalized
    ) {
        if (!"SETTLED".equals(e.status()))
            return Verdict.NOT_APPLICABLE;

        return switch (r.id()) {
            case "R_CUSTOMER_REQUIRED" ->
                e.customerId()==null
                || e.customerId().trim().isEmpty()
                    ? Verdict.FAIL : Verdict.PASS;

            case "R_AMOUNT_POSITIVE" ->
                e.amount()==null
                || e.amount().signum()<=0
                    ? Verdict.FAIL : Verdict.PASS;

            case "R_CURRENCY_ALLOWED" ->
                e.currency()==null
                || !Set.of("VND","USD")
                    .contains(e.currency())
                    ? Verdict.FAIL : Verdict.PASS;

            case "R_LEDGER_MATCH" ->
                e.ledgerAmount()==null
                    ? Verdict.UNKNOWN
                    : e.amount()==null
                        || e.amount().compareTo(
                            e.ledgerAmount()
                        )!=0
                        ? Verdict.FAIL : Verdict.PASS;

            case "R_CUSTOMER_REFERENCE" -> {
                if (e.customerId()==null
                     || e.customerId().trim().isEmpty())
                    yield Verdict.NOT_APPLICABLE;
                if (!referenceFinalized)
                    yield Verdict.UNKNOWN;
                boolean exists = (e.tenant().equals("A")
                    && Set.of("CA01","CA02")
                        .contains(e.customerId()))
                    || (e.tenant().equals("B")
                    && Set.of("CB01","CB02")
                        .contains(e.customerId()));
                yield exists ? Verdict.PASS : Verdict.FAIL;
            }

            case "R_ORDER_KEY_UNIQUE" -> {
                if (e.businessKey()==null)
                    yield Verdict.FAIL;
                String key = e.window()+"|"+e.tenant()
                           +"|"+e.businessKey();
                yield groups.getOrDefault(key,0)>1
                    ? Verdict.FAIL : Verdict.PASS;
            }

            case "R_RECEIVED_WITHIN_SLA" ->
                e.eventTime()==null || e.receivedAt()==null
                    ? Verdict.UNKNOWN
                    : e.receivedAt().isAfter(
                        e.eventTime().plus(
                            Duration.ofMinutes(10)
                        )
                    )
                        ? Verdict.FAIL : Verdict.PASS;

            default -> throw new IllegalArgumentException(
                "UNKNOWN_RULE_"+r.id()
            );
        };
    }

    static String rate(int pass,int eligible) {
        if (eligible==0) return "N/A";
        return String.format(
            Locale.ROOT,"%.2f%%",
            100.0*pass/eligible
        );
    }

    public static void main(String[] args) {
        List<Order> rows = sourceEvents();
        Map<String,Integer> duplicateGroups =
            duplicateGroupSizes(rows);

        require(rows.size()==24,"SOURCE_NOT_24");
        require(RULES.size()==7,"RULES_NOT_7");

        Map<String,Integer> sourceCounts = new TreeMap<>();
        Map<String,Counts> scopeCounts = new TreeMap<>();
        Map<String,Counts> ruleCounts = new TreeMap<>();
        Map<String,Counts> scopeRuleCounts = new TreeMap<>();
        Map<String,Integer> failedById = new HashMap<>();
        Map<String,Integer> evaluatedById = new HashMap<>();
        Map<String,Integer> hardByScope = new HashMap<>();

        Counts all = new Counts();
        int settled=0;
        for (Order o : rows) {
            String scope = o.window()+"|"+o.tenant();
            sourceCounts.merge(scope,1,Integer::sum);
            if ("SETTLED".equals(o.status())) settled++;

            for (Rule r : RULES) {
                Verdict v = eval(o,r,duplicateGroups,true);
                all.add(v);
                ruleCounts.computeIfAbsent(
                    r.id(),k->new Counts()
                ).add(v);
                scopeCounts.computeIfAbsent(
                    scope,k->new Counts()
                ).add(v);
                scopeRuleCounts.computeIfAbsent(
                    scope+"|"+r.id(),k->new Counts()
                ).add(v);
                evaluatedById.merge(o.id(),1,Integer::sum);
                if (v==Verdict.FAIL) {
                    failedById.merge(o.id(),1,Integer::sum);
                    if (r.hardBlock())
                        hardByScope.merge(
                            scope,1,Integer::sum
                        );
                }
            }
        }

        require(settled==22,"SETTLED_NOT_22");
        require(sourceCounts.size()==4,"SOURCE_SCOPES");
        for (int count : sourceCounts.values())
            require(count==6,"SOURCE_MANIFEST_EXPECTED_6");

        require(
            all.pass==126 && all.fail==25
            && all.unknown==0 && all.na==17
            && all.eligible()==151
            && all.total()==168,
            "GLOBAL_METRIC_MISMATCH"
        );

        // Golden oracle cho 7 rules: PASS, FAIL, UNKNOWN, N/A.
        Map<String,int[]> expectedRule = Map.of(
            "R_CUSTOMER_REQUIRED",new int[]{19,3,0,2},
            "R_AMOUNT_POSITIVE",new int[]{18,4,0,2},
            "R_CURRENCY_ALLOWED",new int[]{19,3,0,2},
            "R_LEDGER_MATCH",new int[]{16,6,0,2},
            "R_CUSTOMER_REFERENCE",new int[]{17,2,0,5},
            "R_ORDER_KEY_UNIQUE",new int[]{18,4,0,2},
            "R_RECEIVED_WITHIN_SLA",new int[]{19,3,0,2}
        );
        for (Rule r : RULES) {
            Counts actual = ruleCounts.get(r.id());
            require(
                Arrays.equals(
                    actual.asArray(),expectedRule.get(r.id())
                ),
                "RULE_MISMATCH_"+r.id()
            );
            System.out.printf(
                Locale.ROOT,
                "%s PASS=%d FAIL=%d UNKNOWN=%d N_A=%d "
                +"ELIGIBLE=%d PASS_PCT=%s%n",
                r.id(),actual.pass,actual.fail,
                actual.unknown,actual.na,
                actual.eligible(),
                rate(actual.pass,actual.eligible())
            );
        }

        // Oracle bốn scope: PASS/FAIL/eligible, số hard fails.
        Map<String,int[]> expectedScope = Map.of(
            "W1|A",new int[]{29,5,34,2},
            "W1|B",new int[]{35,7,42,3},
            "W2|A",new int[]{29,5,34,3},
            "W2|B",new int[]{33,8,41,2}
        );
        for (Map.Entry<String,int[]> entry :
                expectedScope.entrySet()) {
            Counts actual=scopeCounts.get(entry.getKey());
            int[] target=entry.getValue();
            require(
                actual.pass==target[0]
                && actual.fail==target[1]
                && actual.eligible()==target[2]
                && hardByScope.getOrDefault(
                    entry.getKey(),0
                )==target[3],
                "SCOPE_MISMATCH_"+entry.getKey()
            );
            System.out.printf(
                Locale.ROOT,
                "%s PASS=%d FAIL=%d ELIGIBLE=%d "
                +"HARD=%d GATE=BLOCK_PUBLISH%n",
                entry.getKey(),actual.pass,actual.fail,
                actual.eligible(),target[3]
            );
        }

        require(
            scopeRuleCounts.size()==28,
            "EXPECTED_28_METRICS"
        );
        require(
            evaluatedById.size()==24
            && evaluatedById.values().stream()
                .allMatch(n->n==7),
            "RULE_COVERAGE_INCOMPLETE"
        );
        require(
            failedById.size()==20,
            "DISTINCT_AFFECTED_NOT_20"
        );

        Set<String> cleanIds = new HashSet<>();
        for (Order o : rows) {
            if ("SETTLED".equals(o.status())
                    && !failedById.containsKey(o.id()))
                cleanIds.add(o.id());
        }
        require(
            cleanIds.equals(Set.of("E001","E013")),
            "CLEAN_ID_SET_MISMATCH"
        );

        // UNKNOWN không được biến thành PASS.
        Order withMissingLedger = new Order(
            1,"E001","W1","A","SETTLED",
            "CA01",n("100"),null,"VND","ORD-001",
            Instant.parse("2026-12-09T02:00:00Z"),
            Instant.parse("2026-12-09T02:08:00Z")
        );
        Rule ledgerRule = RULES.stream().filter(
            r->r.id().equals("R_LEDGER_MATCH")
        ).findFirst().orElseThrow();
        require(
            eval(withMissingLedger,ledgerRule,
                duplicateGroups,true)==Verdict.UNKNOWN,
            "MISSING_TRUTH_NOT_UNKNOWN"
        );

        Rule fkRule=RULES.stream().filter(
            r->r.id().equals("R_CUSTOMER_REFERENCE")
        ).findFirst().orElseThrow();
        require(
            eval(rows.get(0),fkRule,duplicateGroups,false)
                ==Verdict.UNKNOWN,
            "UNFINALIZED_REFERENCE_NOT_UNKNOWN"
        );
        require(
            eval(rows.get(1),fkRule,duplicateGroups,true)
                ==Verdict.NOT_APPLICABLE,
            "MISSING_ID_FK_SHOULD_BE_NA"
        );

        // Không thể dùng quality rate thay cho hard veto.
        require(
            hardByScope.values().stream()
                .allMatch(n->n>0),
            "HARD_GATE_NOT_BLOCKED"
        );

        System.out.println(
            "SOURCE=24 SETTLED=22 CANCELLED=2"
        );
        System.out.printf(
            Locale.ROOT,
            "VERDICTS=%d PASS=%d FAIL=%d UNKNOWN=%d "
            +"NA=%d RULE_PASS_SHARE=%s%n",
            all.total(),all.pass,all.fail,
            all.unknown,all.na,
            rate(all.pass,all.eligible())
        );
        System.out.println(
            "DISTINCT_AFFECTED=20 CLEAN_SETTLED=2 "
            +"CLEAN_RATE="+rate(2,22)
        );
        System.out.println("ALL_FIXTURE_ASSERTIONS_PASS");
    }
}
~~~

### 13.1. Kết quả Java kỳ vọng

~~~text
R_CUSTOMER_REQUIRED PASS=19 FAIL=3 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=86.36%
R_AMOUNT_POSITIVE PASS=18 FAIL=4 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=81.82%
R_CURRENCY_ALLOWED PASS=19 FAIL=3 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=86.36%
R_LEDGER_MATCH PASS=16 FAIL=6 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=72.73%
R_CUSTOMER_REFERENCE PASS=17 FAIL=2 UNKNOWN=0 N_A=5 ELIGIBLE=19 PASS_PCT=89.47%
R_ORDER_KEY_UNIQUE PASS=18 FAIL=4 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=81.82%
R_RECEIVED_WITHIN_SLA PASS=19 FAIL=3 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=86.36%
SOURCE=24 SETTLED=22 CANCELLED=2
VERDICTS=168 PASS=126 FAIL=25 UNKNOWN=0 NA=17 RULE_PASS_SHARE=83.44%
DISTINCT_AFFECTED=20 CLEAN_SETTLED=2 CLEAN_RATE=9.09%
ALL_FIXTURE_ASSERTIONS_PASS
~~~

Bốn dòng scope trước các dòng tổng có thứ tự không cố định do `Map.of`; chương trình xác minh nội dung của cả bốn scope:

| Scope | PASS | FAIL | Eligible | Hard finding count |
| --- | ---: | ---: | ---: | ---: |
| W1/A | 29 | 5 | 34 | 2 |
| W1/B | 35 | 7 | 42 | 3 |
| W2/A | 29 | 5 | 34 | 3 |
| W2/B | 33 | 8 | 41 | 2 |

**Không dùng Java để tự tạo expected output từ chính actual output.** Các mảng `expectedRule` và `expectedScope` phải được review với business contract độc lập. Khi SQL/Java cùng hiểu sai định nghĩa “SETTLED” hay effective-dated reference, kết quả có thể khớp mà dữ liệu vẫn bị phân loại sai. Điều cần bổ sung là golden inputs/outputs đã được owner phê duyệt và dữ liệu thực có truth provenance.

### 13.2. Kiểm tra tương đương không chỉ ở tổng số

Khi chạy song song PostgreSQL và Java trên môi trường thử nghiệm, cần so:

1. **Input IDs và source snapshots**: 24 logical events, 6 mỗi scope, canceled 2.
2. **Exact event×rule verdict set**: không chỉ tổng 168, vì hai sai sót có thể bù nhau.
3. **Customer FK applicability**: n2/n15/n21 N/A đối với reference, FAIL ở required.
4. **Uniqueness groups**: E008/E009 và E022/E023, đúng tenant/window namespace.
5. **Ledger mismatch**: 6 FAIL, gồm cả 4 amount-invalid; không suy accuracy từ validity.
6. **Timeliness**: timestamp có offset, dấu `>` đúng tại biên 10 phút.
7. **NULL/UNKNOWN**: missing truth và unfinalized reference phải HOLD.
8. **Per-rule denominator** và scope aggregate đúng tử/mẫu.
9. **Distinct affected event IDs**: 20, sạch 2 SETTLED.
10. **Hard gates**: 4 scopes BLOCK do verified amount/ledger failures.
11. **Policy/reference version**: không so hai lần đánh giá khác effective definition mà gọi như nhau.
12. **Lineage** từ metric tới source/mapping/rule/owner và quyền consumer.

**Ghi chú SQL/Java:** `String.trim()` và PostgreSQL `BTRIM` không hoàn toàn giống nhau với Unicode whitespace. BigDecimal dùng `compareTo` thay vì `equals` để so giá trị tiền không phụ thuộc scale 100 vs 100.00; production phải có định nghĩa currency units, precision và rounding rõ.

## 14. Thử tình huống dữ liệu không đủ bằng chứng mà không sửa fixture chính

### 14.1. Reference snapshot W2 chưa finalized

Một thử nghiệm an toàn là tạo **shadow verdict** ngay trong query để mô phỏng reference W2 không đủ evidence, thay vì UPDATE bảng authority đang dùng cho bài.

~~~sql
WITH shadow AS (
    SELECT
        rule_id,window_id,event_id,
        CASE
            WHEN window_id='W2'
             AND rule_id='R_CUSTOMER_REFERENCE'
             AND verdict IN ('PASS','FAIL')
                THEN 'UNKNOWN'
            ELSE verdict
        END AS shadow_verdict
    FROM dq_rule_verdicts
)
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE shadow_verdict='PASS'
    ) AS confirmed_pass,
    COUNT(*) FILTER (
        WHERE shadow_verdict='FAIL'
    ) AS confirmed_fail,
    COUNT(*) FILTER (
        WHERE shadow_verdict='UNKNOWN'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE shadow_verdict='NOT_APPLICABLE'
    ) AS na,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE shadow_verdict='PASS'
        ) /NULLIF(
            COUNT(*) FILTER (
                WHERE shadow_verdict IN ('PASS','FAIL')
            ),0
        ),2
    ) AS observed_pass_pct,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE shadow_verdict='PASS'
        ) /NULLIF(
            COUNT(*) FILTER (
                WHERE shadow_verdict IN (
                    'PASS','FAIL','UNKNOWN'
                )
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM shadow
WHERE rule_id='R_CUSTOMER_REFERENCE'
GROUP BY rule_id;
~~~

Kỳ vọng giả lập:

| Rule | PASS | FAIL | UNKNOWN | N/A | Observed PASS % | Verified PASS share % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R_CUSTOMER_REFERENCE | **9** | **1** | **9** | **5** | **90,00%** | **47,37%** |

Trước giả lập, FK reference rule là **17 PASS / 2 FAIL / 0 UNKNOWN**, tỷ lệ PASS **89,47%**. Sau khi evidence W2 mất, số confirmed PASS còn 9; **observed pass rate 90%** dường như tăng nhẹ, nhưng tỷ phần đã chứng minh PASS trên mọi eligible chỉ **9/19≈47,37%**. **Không** tuyên bố quality được cải thiện. Quyết định phải là **HOLD_EVIDENCE** cho phần phụ thuộc W2 reference chưa finalized (hoặc BLOCK nếu có hard fail độc lập đã được xác minh).

**Điểm quan trọng:** UNKNOWN không đồng nghĩa FAIL, nhưng cũng không đồng nghĩa PASS. Nếu reference authority không đủ, đừng tự gắn `REFERENCE_NOT_FOUND` cho các keys chưa thể xác minh.

### 14.2. Một source event mất hoàn toàn: rule metrics không thể thấy

Giả sử target đánh rơi `E024` trước khi tính rule verdicts. Nếu chỉ quét phần còn lại, các hard failures của E024 biến mất khỏi dashboard; đây là lý do cần manifest độc lập.

~~~sql
WITH simulated_target AS (
    SELECT *
    FROM dq_orders
    WHERE event_id<>'E024'
),
observed AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) AS target_rows,
        COUNT(DISTINCT event_id) AS unique_ids
    FROM simulated_target
    GROUP BY window_id,tenant_id
)
SELECT
    m.window_id,m.tenant_id,
    m.expected_unique,
    COALESCE(o.target_rows,0) AS target_rows,
    COALESCE(o.unique_ids,0) AS target_unique,
    CASE
        WHEN COALESCE(o.unique_ids,0)<m.expected_unique
            THEN 'BLOCK_SOURCE_MISSING'
        WHEN COALESCE(o.target_rows,0)<>m.expected_unique
            THEN 'BLOCK_SOURCE_COUNT'
        ELSE 'SOURCE_COUNT_MATCH'
    END AS simulated_coverage
FROM dq_source_manifest m
LEFT JOIN observed o
  ON o.window_id=m.window_id
 AND o.tenant_id=m.tenant_id
ORDER BY m.window_id,m.tenant_id;
~~~

Kỳ vọng chỉ **W2/B** có `expected_unique=6`, `target_rows=5`, `target_unique=5` và `BLOCK_SOURCE_MISSING`; ba nhóm còn lại khớp. **Không** thay dữ liệu chính: đây là CTE shadow để học cách phát hiện gap.

Lưu ý: source count bằng expected vẫn chưa đủ. Có thể vừa thiếu một ID kỳ vọng vừa có một ID không thuộc manifest, nên cần **đối chiếu exact ID sets/checksum và window/source partition** trong production.

### 14.3. Accuracy phụ thuộc vào nguồn truth độc lập

Trong fixture, `ledger_amount` được giả định có thẩm quyền. Nếu ledger chưa finalized hoặc có mismatch do currency conversion chưa được ghi nhận:

- Không nên coi `amount=ledger_amount` là bằng chứng accuracy đạt nếu cả hai cùng được tính từ một pipeline sai.
- Không nên coi `amount IS DISTINCT FROM ledger_amount` là **sai nguồn order** nếu lỗi thực ra nằm ở ledger/reference.
- Cần báo `UNKNOWN_EVIDENCE` và phối hợp với owner của nguồn authority.
- Với tiền, cần ghi **currency, unit, scale, rounding policy, business valid time và ledger version**.
- Đối soát tổng `SUM(amount)` còn cần grouping đúng currency/tenant/period, không cộng các đơn vị tiền khác nhau.

**Sai lầm thiết kế:** cố tăng accuracy pass rate bằng cách thay `ledger_amount` bằng chính `amount` của source đang kiểm. Phép đối soát sẽ “PASS 100%” nhưng mất tính độc lập.

---

## 15. Theo dõi xu hướng và thay đổi rule/denominator theo thời gian

### 15.1. Window functions để so giữa W1 và W2 trên một rule

~~~sql
WITH per_window AS (
    SELECT
        window_id,rule_id,
        SUM(pass_count) AS passed,
        SUM(fail_count) AS failed,
        SUM(unknown_count) AS unknown,
        SUM(eligible_count) AS eligible
    FROM dq_rule_metrics
    GROUP BY window_id,rule_id
),
rates AS (
    SELECT
        *,
        ROUND(
            100.0*passed/NULLIF(eligible,0),2
        ) AS verified_pass_pct
    FROM per_window
)
SELECT
    window_id,rule_id,passed,failed,unknown,eligible,
    verified_pass_pct,
    LAG(verified_pass_pct) OVER (
        PARTITION BY rule_id ORDER BY window_id
    ) AS previous_pass_pct,
    verified_pass_pct
       -LAG(verified_pass_pct) OVER (
            PARTITION BY rule_id ORDER BY window_id
        ) AS change_percentage_points
FROM rates
ORDER BY rule_id,window_id;
~~~

Một vài số liệu kỳ vọng:

| Rule | W1 PASS / Eligible | W2 PASS / Eligible | Diễn giải |
| --- | --- | --- | --- |
| CUSTOMER_REQUIRED | **10/11=90,91%** | **9/11=81,82%** | W2 có thêm một FAIL trên cùng eligible. |
| CURRENCY_ALLOWED | **9/11=81,82%** | **10/11=90,91%** | W2 ít currency violations hơn. |
| LEDGER_MATCH | **8/11=72,73%** | **8/11=72,73%** | Tỷ lệ bằng nhau, không chứng minh cùng IDs bị lỗi. |
| CUSTOMER_REFERENCE | **9/10=90,00%** | **8/9=88,89%** | Denominator thay vì missing IDs; không bỏ qua điều đó. |
| RECEIVED_WITHIN_SLA | **10/11=90,91%** | **9/11=81,82%** | Một late event thêm trong W2. |

Vì rule/source/ref versions của fixture được giữ cố định, tỷ lệ có thể so về mặt kỹ thuật. Production cần kiểm **composition shift, tenant/source mix, traffic volume, eligibility drift, late data và change log** trước khi gán chênh lệch cho nguyên nhân.

### 15.2. Định nghĩa cảnh báo tách khỏi bản ghi lỗi

Ví dụ policy mềm cho `R_CURRENCY_ALLOWED`: gửi REVIEW khi **có ít nhất 2 FAIL** và **tỷ lệ FAIL ≥10% eligible** trên một window. Mọi FAIL vẫn được lưu, kể cả dưới ngưỡng.

~~~sql
WITH per_window AS (
    SELECT
        window_id,
        SUM(fail_count) AS fail_count,
        SUM(eligible_count) AS eligible_count
    FROM dq_rule_metrics
    WHERE rule_id='R_CURRENCY_ALLOWED'
    GROUP BY window_id
)
SELECT
    window_id,fail_count,eligible_count,
    ROUND(
        100.0*fail_count
        /NULLIF(eligible_count,0),2
    ) AS fail_pct,
    CASE
        WHEN eligible_count=0
            THEN 'NO_ELIGIBLE'
        WHEN fail_count=0
            THEN 'PASS'
        WHEN fail_count>=2
         AND fail_count::numeric*100
                >= eligible_count::numeric*10
            THEN 'REVIEW'
        ELSE 'WATCH'
    END AS alert_state
FROM per_window
ORDER BY window_id;
~~~

Kỳ vọng W1 `2/11≈18,18%` ⇒ **REVIEW**; W2 `1/11≈9,09%` ⇒ **WATCH**. Việc W2 dưới ngưỡng notification **không tự cho phép publish** record E019 có currency sai. Nếu công bố partial, phải xác định excluded records, consumer acceptance và correction path.

**Lưu ý phép so tại ngưỡng:** sử dụng **số nguyên/numeric chưa làm tròn** để so threshold. Một tỷ lệ hiển thị 9,995% có thể làm tròn thành 10,00%, nhưng không có nghĩa đã vượt ngưỡng 10%. Chỉ làm tròn sau khi tính quyết định.

### 15.3. Khi rule version đổi, fixed-policy replay là cần thiết

Giả sử whitelist currency thay từ `VND/USD` sang `VND/USD/EUR`. E019 sẽ đổi `FAIL→PASS` chỉ vì **policy mới**, không phải source sửa dữ liệu. Cần:

1. Lưu `R_CURRENCY_ALLOWED:v1` và `:v2` với effective intervals.
2. So **cùng source snapshot và cùng eligible set** dưới hai rule versions.
3. Lưu `policy_version, authoritative approval, event-time/as-of` trong metric.
4. Không overwrite các verdict v1 để lịch sử tự “đẹp lên”.
5. Phân biệt thay đổi **quality thực của source** và thay đổi **definition/scope**.
6. Kiểm downstream consumers có hợp đồng chấp nhận EUR không.
7. Chạy shadow v2/canary; chỉ áp production khi được duyệt.

Một alert/dashboard dùng `LAST_VALUE` hoặc lọc `MAX(rule_version)` cho toàn lịch sử mà không bridge có thể tạo sai lệch trend. Khi không đủ evidence để replay dưới cùng policy, phải ghi **COMPARABILITY_LIMITED**.

### 15.4. Streaming/batch incremental: đừng chỉ cộng số FAIL mới

Khi CDC cập nhật E004 từ -50 lên 100, cả `R_AMOUNT_POSITIVE` và `R_LEDGER_MATCH` phải chuyển FAIL→PASS. Một pipeline chỉ `SUM(new_failure_flag)` trên các update events sẽ giữ lỗi cũ trong aggregate. Cần **retract old contribution** rồi add new contribution theo `event_id,rule_id,revision` và transactional checkpoint.

Với uniqueness, xóa E008 khỏi duplicate group khiến **E009** đổi verdict dù bản thân không đổi payload. Với FK, thay reference snapshot có thể ảnh hưởng nhiều child records. Nên dùng:

- Current state theo event ID/revision và rule version.
- Dependency invalidation theo key-group/parent.
- Source manifest và checkpoint offsets có thẩm quyền.
- Reconciliations full-vs-incremental định kỳ.
- Idempotent output và dead-letter/error correction.
- Audit original/corrected rates và timeliness breaches.

**Không nên tạo “ngày hôm nay tỷ lệ đạt cao hơn” bằng cách gộp records của hai rule versions khác nhau** mà không ghi scope và policy bridge.

---

## 16. Hiệu năng SQL và độ an toàn khi tăng quy mô

### 16.1. Tính features một lần và tổng hợp nhiều metrics

Thiết kế `dq_rule_verdicts` cho phép sử dụng một tập outcomes **dạng dài** làm nguồn dữ liệu cho nhiều báo cáo. Có thể lựa chọn:

- **Một base scan** chung để tính nhiều trường đã chuẩn hóa.
- **Conditional aggregates** với `FILTER` để tính nhiều counters trong một `GROUP BY`.
- **CTE/materialized intermediate** cho source/reference joins đắt tiền.
- **Partition pruning** theo window/tenant; indexing business keys cho uniqueness.
- **Pre-aggregation** theo rule/version/scope trước khi đưa dashboard.
- **Incremental updates** cho changed records và dependency groups, với checkpoint/retraction đúng.
- **Full audit/rebuild** khi source manifest hoặc state không đáng tin.

Về mặt logic, `SUM(CASE...)` và `FILTER` thường cùng mô tả một phép tổng hợp. **Không có quy tắc chung rằng FILTER luôn nhanh hơn CASE**; planner, predicate selectivity, physical layout và dữ liệu quyết định. Ưu tiên cú pháp đúng, dễ review trước, rồi đo trên workload thật.

### 16.2. Khi nào `COUNT(DISTINCT)` đắt hoặc sai?

`COUNT(DISTINCT event_id)` có thể đòi hash/sort và memory lớn, nhưng không vì tốn tài nguyên mà chuyển thành `COUNT(*)` khi business grain khác nhau. Lựa chọn thay thế:

- Deduplicate theo stable logical key trước khi tính rule.
- Kiểm unique constraints/index ở ingestion boundary.
- Duy trì state/aggregates per key với CDC revisions/retractions.
- Chỉ dùng approximate distinct sketches nếu **mục tiêu cho phép sai số** và công bố error bounds.
- Định kỳ đối soát full exact counts ở scope critical.

Sketch approximate distinct không chứng minh **không có một duplicate P0**. Các chi phí accuracy/alert và publish gate phải được phân loại trước khi tối ưu.

### 16.3. Benchmark PostgreSQL có thể tái lập

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    window_id,tenant_id,rule_id,
    COUNT(*) FILTER (WHERE verdict='PASS') AS passes,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS failures
FROM dq_rule_verdicts
GROUP BY window_id,tenant_id,rule_id;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    window_id,tenant_id,rule_id,
    SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)
        AS passes,
    SUM(CASE WHEN verdict='FAIL' THEN 1 ELSE 0 END)
        AS failures
FROM dq_rule_verdicts
GROUP BY window_id,tenant_id,rule_id;
~~~

`EXPLAIN ANALYZE` **thực thi câu query**; dùng trong môi trường được phép kiểm thử. Fixture 24 events quá nhỏ để kết luận throughput cho hàng triệu rows. Với dữ liệu đại diện hơn, ghi cấu hình, indexes, cache warm/cold, scan bytes, CPU, memory/hash spill, latency p95, concurrent workloads và **kết quả metric parity**. Không tuyên bố chiến lược nào “nhanh gấp x lần” khi chưa đo.

### 16.4. Tách kiểm soát độ đúng khỏi hiệu năng

Một phương án tối ưu chỉ đạt khi:

1. Cùng source snapshot, rules, reference version và as-of.
2. Số source logical events và expected IDs không bị mất.
3. Mỗi required event/rule có verdict đúng grain.
4. Pass/fail/unknown/N/A và distinct affected ID sets khớp oracle.
5. Hard quality gate không bị nới hoặc bỏ chạy.
6. Resource/time được đo trung thực, gồm state/checkpoint/recovery.
7. Có rollback và owner approval khi kết quả thay đổi.

Nếu hash join nhân dòng làm query “nhanh nhưng sai”, đó không phải tối ưu. Nếu đẩy sampling trước FK hard check để giảm IO nhưng che orphan, quality gate đã mất ý nghĩa.

## 17. Kiểm thử điều kiện và tổng hợp trước khi dùng để ra quyết định

### 17.1. Các ca golden test quan trọng

| Case | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| G01 | 24 logical source events, hai canceled. | Source24, SETTLED22, CANCELLED2. |
| G02 | 7 rules được áp lên 24 events. | **168 verdicts**, không mất hoặc nhân event/rule. |
| G03 | E002 có customer_id NULL. | Required FAIL, FK NOT_APPLICABLE. |
| G04 | E006 là CANCELLED. | 7 NOT_APPLICABLE, không vào SETTLED denominator. |
| G05 | E004 amount=-50, ledger100. | Amount FAIL + ledger FAIL, một affected ID. |
| G06 | E007 amount80, ledger100. | Amount PASS, ledger FAIL. |
| G07 | E011 currency=NULL. | Currency FAIL (không UNKNOWN do SQL NOT IN). |
| G08 | E010 customer_id=CB99. | FK FAIL vì ref finalized và mã không tồn tại. |
| G09 | E014 customer_id=CA99. | FK FAIL trong tenant A. |
| G10 | E008 và E009 trùng business key. | Hai failed records, một duplicate group. |
| G11 | E022/E023 trùng key ở W2/B. | Hai failed records; E023 đồng thời late. |
| G12 | E003 nhận lúc 09:18, event09:00. | Timeliness FAIL. |
| G13 | Một record nhận đúng 09:10. | PASS nếu policy là received ≤ event+10m. |
| G14 | Một record nhận 09:10:00.001. | FAIL theo điều kiện strict `>10m`. |
| G15 | Đầy đủ reference snapshot. | R_CUSTOMER_REFERENCE: 17 PASS, 2 FAIL, 5 N/A. |
| G16 | Reference W2 chưa finalized. | 9 UNKNOWN ở W2 cho FK eligible. |
| G17 | Mất E024 từ target. | W2/B source gap: expected6, observed5. |
| G18 | `COUNT(verdict='PASS')`. | Không được trả lời là pass count. |
| G19 | `SUM(CASE WHEN ... THEN 1 END)` trên empty group. | Có thể NULL; xử lý trạng thái rỗng. |
| G20 | `NULLIF(eligible,0)`. | Tỷ lệ NULL, metric NO_ELIGIBLE. |
| G21 | Rule observations. | PASS126, FAIL25, UNKNOWN0, N/A17. |
| G22 | Eligible observations. | 151. |
| G23 | Group W1/A. | PASS29/34, FAIL5. |
| G24 | Group W1/B. | PASS35/42, FAIL7. |
| G25 | Group W2/A. | PASS29/34, FAIL5. |
| G26 | Group W2/B. | PASS33/41, FAIL8. |
| G27 | Window W1. | PASS64/76, FAIL12. |
| G28 | Window W2. | PASS62/75, FAIL13. |
| G29 | Entire fixture. | Rule-observation PASS 126/151≈83,44%. |
| G30 | Unique affected events. | 20 IDs có ≥1 FAIL. |
| G31 | All-rules-clean SETTLED. | Chỉ E001 và E013, 2/22≈9,09%. |
| G32 | Rule×scope coverage. | 28 expected metric rows, không thiếu. |
| G33 | Extra reference JOIN candidate. | COUNT(*)=2, distinct event=1 cho E001. |
| G34 | Hard findings trên 4 scopes. | 2, 3, 3, 2 ⇒ cả bốn BLOCK. |
| G35 | Source manifest W1/B chưa final. | HOLD_SOURCE_NOT_FINAL/HOLD_EVIDENCE. |
| G36 | Ledger truth thiếu ở E001. | R_LEDGER_MATCH UNKNOWN, không PASS. |
| G37 | Metric chỉ có NOT_APPLICABLE. | Eligible0, rate NULL, NO_ELIGIBLE. |
| G38 | Một rule expected nhưng job không chạy. | RULE_NOT_EVALUATED, không full PASS. |
| G39 | Hai event cùng ID khác tenant. | Không gộp nếu business grain là tenant+ID. |
| G40 | Currency policy v2 cho phép EUR. | E019 đổi verdict theo **version**, không source correction. |

### 17.2. SQL assertions cho fixture nguyên vẹn

~~~sql
DO $$
DECLARE
    source_rows integer;
    verdict_rows integer;
    pass_rows integer;
    fail_rows integer;
    unknown_rows integer;
    na_rows integer;
    eligible_rows integer;
    affected_rows integer;
    clean_rows integer;
BEGIN
    SELECT COUNT(*) INTO source_rows
    FROM dq_orders;

    SELECT
        COUNT(*),
        COUNT(*) FILTER (WHERE verdict='PASS'),
        COUNT(*) FILTER (WHERE verdict='FAIL'),
        COUNT(*) FILTER (WHERE verdict='UNKNOWN'),
        COUNT(*) FILTER (WHERE verdict='NOT_APPLICABLE')
    INTO
        verdict_rows,pass_rows,fail_rows,unknown_rows,na_rows
    FROM dq_rule_verdicts;

    SELECT SUM(eligible_count) INTO eligible_rows
    FROM dq_rule_metrics;

    SELECT COUNT(DISTINCT event_id)
    INTO affected_rows
    FROM dq_rule_verdicts
    WHERE verdict='FAIL';

    SELECT COUNT(*)
    INTO clean_rows
    FROM dq_orders o
    JOIN dq_event_quality q
      ON q.window_id=o.window_id
     AND q.tenant_id=o.tenant_id
     AND q.event_id=o.event_id
    WHERE o.order_status='SETTLED'
      AND q.rule_evaluations=7
      AND q.failed_rules=0
      AND q.unknown_rules=0;

    IF source_rows<>24 OR verdict_rows<>168
      OR pass_rows<>126 OR fail_rows<>25
      OR unknown_rows<>0 OR na_rows<>17
      OR eligible_rows<>151
      OR affected_rows<>20 OR clean_rows<>2 THEN
        RAISE EXCEPTION
            'DQ mismatch: src %, verdict %, pass %, fail %, unknown %, na %, eligible %, affected %, clean %',
            source_rows,verdict_rows,pass_rows,fail_rows,
            unknown_rows,na_rows,eligible_rows,
            affected_rows,clean_rows;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM dq_scope_coverage
        WHERE coverage_state<>'COVERED'
    ) THEN
        RAISE EXCEPTION 'Source/rule coverage is incomplete';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM dq_rule_verdicts
        GROUP BY window_id,tenant_id,event_id,rule_id
        HAVING COUNT(*)<>1
    ) THEN
        RAISE EXCEPTION 'Duplicate event-rule verdict';
    END IF;

    RAISE NOTICE
        'DQ fixture verified: 24 source, 168 verdicts, 126 PASS, 25 FAIL, 17 N/A, 20 affected IDs';
END $$;
~~~

Đây là **bộ kiểm tra tự động hóa minh họa** để người học chạy trong PostgreSQL sau khi tạo tất cả bảng/view ở phần trước. Nếu expected fixture thay đổi, hãy cập nhật test cùng với hợp đồng dữ liệu và bằng chứng, **không xóa assertions chỉ để PASS**. Chưa chạy PostgreSQL runtime ở bước soạn bài này.

### 17.3. Mutation tests: cố tình tạo cách đếm sai

Các biến đổi nên làm test FAIL:

- `COUNT(verdict='PASS')` thay cho `COUNT(*) FILTER (...)`: đếm cả FALSE.
- Xóa `IS NULL` trong currency check: E011 có thể bị bỏ qua.
- Đổi `amount IS DISTINCT FROM ledger_amount` sang `amount<>ledger_amount`: sai khi có NULL.
- Đổi `JOIN tenant+customer_id` thành join theo customer_id đơn lẻ: có thể cross-tenant match.
- Dùng `COUNT(*)` sau JOIN reference có duplicate versions.
- Bỏ `NOT_APPLICABLE` ra khỏi metric record, làm mất kiểm conservation.
- Tính `AVG(pass_pct)` trên các tenant và gọi là population pass rate.
- Bỏ `NULLIF` khi denominator bằng 0.
- Mặc định `UNKNOWN` thành PASS.
- Không kiểm expected rules; một rule biến mất nhưng dashboard vẫn đẹp.
- Gộp failed findings thành distinct affected IDs mà không có correct logical key.
- Dùng current reference lookup để đối soát historical events.
- Chỉ dùng source counts từ target thay vì authoritative manifest.
- Nới hard gate để phù hợp một desired dashboard percentage.

**Một test tốt** phát hiện được ít nhất các mutation có thể tạo chất lượng giả; hơn nữa cần có **business golden labels** độc lập để biết predicate đúng với yêu cầu, không chỉ đúng toán đếm.

---

## 18. Runbook xử lý một chỉ số chất lượng bất thường

### 18.1. Trường hợp pass rate giảm từ W1 sang W2

Giả sử `R_CUSTOMER_REQUIRED` từ W1 **90,91%** xuống W2 **81,82%**. Đừng bắt đầu bằng việc nới ngưỡng.

1. Kiểm **cùng rule version**, eligibility và source window finality.
2. Đối chiếu `expected source IDs` với received/accepted/quarantine.
3. Đếm đúng SETTLED=11 ở cả hai kỳ, không trộn CANCELLED.
4. Xem bản ghi cụ thể: E002 ở W1; E015 và E021 ở W2.
5. Phân tầng theo tenant; có thể sự cố chỉ ảnh hưởng một producer/partition.
6. Kiểm thay đổi schema alias, JSON parser, config chuẩn hóa và default.
7. Xác minh missing source thật hay extractor làm mất trường có mặt trong payload.
8. Chạy SQL profiling cho NULL/blank, độ dài, pattern, source versions.
9. Nếu lỗi thật, quarantine/correction theo owner và idempotent replay.
10. Reconcile trước/sau và giữ lịch sử metric version/time, consumer impacts.

### 18.2. Trường hợp tỷ lệ observed tăng nhưng UNKNOWN nhiều

Ví dụ shadow reference phần 14 có observed 90% nhưng verified PASS share 47,37%:

1. **Không** kết luận pipeline tốt lên.
2. Xác định reference snapshot W2 chưa finalized và số eligible **9 UNKNOWN**.
3. Ghi quality outcome `HOLD_EVIDENCE`, không điền 9 records thành PASS.
4. Kiểm source/ref CDC offsets, effective time, tenant và authority.
5. Khi reference final, re-evaluate cùng source IDs, lưu decision version.
6. So confirmed FAIL và consumer impact; không xóa dữ liệu đo trước.
7. Tạo alert về **DQ control execution/evidence availability**, khác alert về source quality.

### 18.3. Trường hợp report tỷ lệ tốt nhưng data consumer vẫn nhận lỗi

Một báo cáo `rule-observation pass≈83,44%` không mâu thuẫn với việc **20/22 SETTLED orders có ≥1 violation**. Hãy kiểm:

- Metric hiển thị là **per-rule observation** hay **all-rules-clean orders**?
- Có rule bị double-count, JOIN fanout hoặc điều kiện áp dụng sai?
- Một record có nhiều fail codes nhưng dashboard hiển thị một “score” mơ hồ?
- Hard veto đã được đưa vào publication decision chưa?
- UNKNOWN, N/A, NOT_EVALUATED có bị trộn với PASS không?
- Source manifest có thiếu records chưa tới?
- Consumer có chấp nhận partial/quarantine không, có excluded-key manifest không?

Chỉ đóng incident khi **đúng business truth, rule coverage, source completeness, corrected delivery và consumer acknowledgement** đều có bằng chứng. Một alert đã được acknowledge không có nghĩa dữ liệu đã được sửa.

---

## 19. Những sai lầm thường gặp

| Sai lầm | Kết quả sai | Cách phòng tránh |
| --- | --- | --- |
| `COUNT(amount>0)` là PASS count. | Đếm cả TRUE và FALSE non-NULL. | `COUNT(*) FILTER` hoặc `SUM(CASE...)`. |
| `WHERE status='PASS'` trước GROUP BY. | Mất FAIL/UNKNOWN trong mẫu số. | Đếm nhiều trạng thái cùng lúc. |
| `AVG(CASE ELSE 1)` với UNKNOWN. | Thiếu evidence thành PASS. | Tách UNKNOWN, N/A rõ ràng. |
| `AVG(CASE ELSE 0)` với N/A. | N/A bị tính FAIL giả. | Chỉ hai nhánh PASS/FAIL với ELSE NULL phù hợp. |
| `COALESCE(eligible_pct,NULL)=100`. | Empty population thành 100% quality. | NULL + NO_ELIGIBLE/HOLD. |
| `COUNT(*)` sau LEFT JOIN manifest. | Đếm dòng placeholder như source row. | `COUNT(o.event_id)`. |
| Chỉ kiểm received, không có expected. | Mất partition mà không biết. | Manifest độc lập và source IDs. |
| `COUNT(*)` sau JOIN reference không unique. | Nhân finding/amount. | Primary key/effective-time và fanout QA. |
| `DISTINCT` che duplicate reference. | Không xử lý root cause dữ liệu tham chiếu. | AMBIGUOUS_REFERENCE + steward. |
| FK NULL là PASS vì không match được. | Giấu missing customer ID. | Required FAIL, FK N/A/UNKNOWN theo scope. |
| FK NULL là orphan FAIL. | Đếm sai hai loại vấn đề. | Separate applicability. |
| `NOT IN` không có `IS NULL`. | Missing currency lọt khỏi FAIL. | Explicit NULL semantics. |
| Dùng phần trăm đã ROUND để so threshold. | Sai ranh giới. | So integer/numeric raw counts. |
| Dùng integer division. | Tỷ lệ 0% giả. | Cast/numeric trước chia. |
| Trung bình phần trăm các nhóm không trọng số. | Sai population pass rate. | SUM(numerator)/SUM(denominator) hoặc macro label. |
| Gọi `SUM(rule fails)` là affected orders. | Double-count event có nhiều failures. | COUNT DISTINCT correct key. |
| Chỉ có một rule PASS ⇒ record clean. | Bỏ required rules chưa chạy. | Expected execution coverage. |
| N/A của CANCELLED được tính PASS SETTLED. | Tỷ lệ sạch tăng giả. | Business scope/filter trước. |
| Current reference dùng cho lịch sử. | Sai temporal consistency. | Effective-dated snapshot. |
| Ledger lấy từ source order đang kiểm. | Tự xác nhận accuracy, không độc lập. | Authoritative truth source. |
| Quality score trung bình vượt P0 gate. | Sai data publish risk. | Hard veto independent. |
| Thay policy nhưng giữ rule_version. | Không tái lập được trend. | Append-only versioned policy. |
| Backfill bỏ timestamps cũ. | Xóa lịch sử timeliness breach. | Original/corrected event/publish time. |
| Tối ưu query mà không so exact keys. | Nhanh nhưng sai kết quả. | Per-event/rule parity tests. |
| Mất reference evidence làm tỷ lệ observed tăng. | Dashboard “đẹp” vì nhiều UNKNOWN. | Báo verified share và HOLD. |

## 20. Bài tập thực hành

Chạy từ các bảng `dq_orders`, `dq_source_manifest`, `dq_customer_reference`, `dq_reference_snapshots`, `dq_rule_catalog` và các view được tạo ở phần 4–12. Đừng dùng tên bảng/view không thuộc fixture. Nếu tự thay dữ liệu để thử edge case, hãy ghi snapshot hoặc khởi tạo lại dữ liệu mẫu trước khi so với đáp án.

1. **Định nghĩa:** phân biệt population, eligible và classified PASS/FAIL trong một quality rule.
2. **Grain:** vì sao một logical order event khác một raw message retry?
3. **UNKNOWN:** khi source/reference chưa hoàn chỉnh, tại sao không tự ghi FAIL=0 và PASS=100%?
4. **N/A:** sự khác nhau giữa khách hàng thiếu ID và kiểm FK không áp dụng trên ID thiếu là gì?
5. **Phép chia:** viết công thức PASS rate có mẫu số 0 được bảo vệ bằng `NULLIF`.
6. **Count basics:** `COUNT(*)` và `COUNT(column)` khác nhau thế nào với NULL?
7. **Boolean:** tại sao `COUNT(amount>0)` không đếm được riêng TRUE?
8. **Null comparison:** `NULL <> 'VND'` trả gì? Vì sao `IS NULL` quan trọng với currency rule?
9. **Conditional SUM:** viết `SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)`.
10. **Conditional COUNT:** viết `COUNT(CASE WHEN verdict='FAIL' THEN 1 END)`.
11. **PostgreSQL FILTER:** viết `COUNT(*) FILTER (WHERE verdict='UNKNOWN')`.
12. **AVG:** viết `AVG(CASE WHEN PASS THEN 1.0 WHEN FAIL THEN 0.0 END)` và giải thích mẫu số.
13. **Data generation:** số records ở W1/A, W1/B, W2/A, W2/B là bao nhiêu?
14. **Eligibility:** có bao nhiêu SETTLED và CANCELLED trong fixture?
15. **Source manifest:** vì sao expected count phải độc lập với target?
16. **Source gap:** nếu mất E024, nhóm nào có expected6 nhưng observed5?
17. **Rule catalog:** liệt kê bảy rule IDs và sáu chiều chất lượng được bao phủ.
18. **Hard policy:** hai rules nào có `hard_block=TRUE` và vì sao?
19. **Missing ID:** nêu ba event IDs bị customer required FAIL.
20. **FK eligibility:** vì sao R_CUSTOMER_REFERENCE có **5 N/A** thay vì **2 N/A**?
21. **FK truth:** E010 và E014 vi phạm reference vì lý do gì? Tenant quan trọng ra sao?
22. **Amount validity:** liệt kê bốn IDs có amount ≤0.
23. **Accuracy:** liệt kê sáu IDs có amount khác ledger.
24. **Currency validity:** E005, E011 và E019 sai theo những kiểu nào?
25. **Uniqueness:** nêu hai duplicate groups và bốn affected event IDs.
26. **Timeliness:** liệt kê ba IDs nhận sau deadline 10 phút.
27. **One-to-many findings:** vì sao E004 có hai finding occurrences nhưng chỉ một affected ID?
28. **Total verdict rows:** vì sao 24×7=168, không phải 22×7?
29. **Status total:** tính PASS, FAIL, UNKNOWN, N/A của cả fixture.
30. **Eligible total:** kiểm `eligible=pass+fail+unknown=151`.
31. **Completeness rate:** tính `R_CUSTOMER_REQUIRED` PASS share từ 19/22.
32. **Validity rate:** tính `R_AMOUNT_POSITIVE` từ 18/22.
33. **Currency rate:** tính `R_CURRENCY_ALLOWED` từ 19/22.
34. **Accuracy rate:** tính `R_LEDGER_MATCH` từ 16/22.
35. **FK rate:** tính `R_CUSTOMER_REFERENCE` từ 17/19.
36. **Uniqueness rate:** tính `R_ORDER_KEY_UNIQUE` từ 18/22.
37. **Timeliness rate:** tính `R_RECEIVED_WITHIN_SLA` từ 19/22.
38. **Scope rates:** tính PASS/eligible cho bốn window×tenant groups.
39. **Rollup:** W1 và W2 có bao nhiêu PASS/FAIL/eligible observations?
40. **Weighted vs macro:** giải thích 54,50% và 90,91% trong ví dụ hai nhóm.
41. **Record affected:** đếm distinct event IDs có ít nhất một FAIL.
42. **Record clean:** vì sao chỉ E001 và E013 đạt tất cả rules SETTLED?
43. **Record clean rate:** so `2/22` với `126/151`. Tại sao không thể đặt cùng nhãn?
44. **Coverage matrix:** có bao nhiêu cặp expected rule×scope? Kiểm thiếu một rule đo như thế nào?
45. **JOIN fanout:** với E001 và hai reference revisions, `COUNT(*)` và distinct order count là bao nhiêu?
46. **Missing event:** viết query dựa trên manifest để phát hiện một source scope có 0 target rows.
47. **Zero eligible:** nếu tất cả verdicts là N/A, có được báo 100% PASS không?
48. **Reference UNKNOWN:** trong shadow W2 chưa finalized, FK có bao nhiêu UNKNOWN?
49. **Observed vs verified:** vì sao shadow FK observed 90% nhưng verified share 47,37%?
50. **Trend:** vì sao `CUSTOMER_REQUIRED` giảm từ W1 90,91% xuống W2 81,82%?
51. **Alert threshold:** với rule currency W1 2/11, W2 1/11 và threshold count2 + rate10%, trạng thái nào?
52. **Rule version:** whitelist thêm EUR làm E019 đổi verdict; điều này có phải sửa source không?
53. **Hard quality gate:** tại sao cả bốn scopes đều BLOCK dù rule-observation PASS share≈83,44%?
54. **Java parity:** chạy `ConditionalAggregateDataQuality`; các assertion nào bảo vệ source, rule, scope và distinct IDs?
55. **Production design:** đề xuất một bảng metric có CDE ID, source snapshots, rule version, grain, per-status counts, denominator, evidence owner, coverage, hard gate và consumer action.
56. **Performance:** so `FILTER` và `CASE` trên dữ liệu đại diện mà không bỏ qua correctness, source manifest và memory/spill metrics.
57. **RCA:** nếu observed pass rate tăng đột ngột còn verified share giảm, bạn điều tra gì trước?
58. **Đề cuối:** viết báo cáo W2/B gồm source expected6, eligibility của từng rule, hard/soft findings, distinct affected events, gate và action để sửa, không chỉ đưa một điểm số tổng.

### Đáp án nhanh để đối chiếu

**Nguồn và phạm vi:** 24 source logical events, bốn groups mỗi group6; SETTLED22 và CANCELLED2. Mỗi event có 7 verdicts ⇒ **168 dòng**. Các canceled events đóng góp **14 N/A**; ba IDs thiếu customer_id tạo thêm **3 N/A ở FK**, tổng **17 N/A**.

**Tổng trạng thái:** **126 PASS, 25 FAIL, 0 UNKNOWN, 17 N/A**, eligible **151**. Số 151 là **22 SETTLED ×6 rules luôn eligible +19 FK eligible =132+19**, không phải 24×7.

**Theo từng rule:**

| Rule | PASS | FAIL | Eligible | PASS share |
| --- | ---: | ---: | ---: | ---: |
| R_CUSTOMER_REQUIRED | 19 | 3 | 22 | 86,36% |
| R_AMOUNT_POSITIVE | 18 | 4 | 22 | 81,82% |
| R_CURRENCY_ALLOWED | 19 | 3 | 22 | 86,36% |
| R_LEDGER_MATCH | 16 | 6 | 22 | 72,73% |
| R_CUSTOMER_REFERENCE | 17 | 2 | 19 | 89,47% |
| R_ORDER_KEY_UNIQUE | 18 | 4 | 22 | 81,82% |
| R_RECEIVED_WITHIN_SLA | 19 | 3 | 22 | 86,36% |

**Theo scope:**

| Window / Tenant | PASS / Eligible | FAIL findings | Distinct affected IDs | Hard failures |
| --- | --- | ---: | ---: | ---: |
| W1/A | 29/34 = 85,29% | 5 | 4 | 2 |
| W1/B | 35/42 = 83,33% | 7 | 6 | 3 |
| W2/A | 29/34 = 85,29% | 5 | 4 | 3 |
| W2/B | 33/41 = 80,49% | 8 | 6 | 2 |

W1 tổng **64/76=84,21%**; W2 tổng **62/75=82,67%**; toàn fixture **126/151≈83,44%**. Đây là **rule-observation pass share**; riêng **all-rules-clean SETTLED rate là 2/22≈9,09%**. Tổng **25 findings trên 20 unique affected IDs**.

**Coverage:** Source manifest expected6 ở mỗi scope, observed6, total24. Có **28 expected rule×scope metric rows**, **42 event×rule verdict rows mỗi scope**. Nếu E024 mất từ target, W2/B observed5 vs expected6 ⇒ BLOCK source gap. `COUNT(*)` sau LEFT JOIN không được thay `COUNT(target_key)`.

**Reference shadow:** Khi mất reference evidence W2, 9 FK verdicts của W2 chuyển thành UNKNOWN. Tổng FK **9 PASS, 1 FAIL, 9 UNKNOWN, 5 N/A**; observed **9/10=90,00%** nhưng verified PASS share **9/19≈47,37%**. Không công bố full quality từ observed rate đó.

**Chính sách:** `R_AMOUNT_POSITIVE` và `R_LEDGER_MATCH` là hard controls trong fixture; mỗi scope có 2 hoặc 3 verified hard finding occurrences ⇒ **cả bốn BLOCK_PUBLISH**. Alert threshold của currency W1 ⇒ REVIEW, W2 ⇒ WATCH, nhưng record sai vẫn phải sửa/quarantine.

**Java:** Bản kiểm chứng độc lập dự kiến in `ALL_FIXTURE_ASSERTIONS_PASS` và giữ per-rule/per-scope counts đúng; không thay thế PostgreSQL execution hay business owner approval.

## Ghi nhớ

**Đo tỷ lệ đạt bằng SQL là bài toán định nghĩa đúng tập được đo trước khi viết phép chia.** `CASE`, `COUNT(*) FILTER`, `SUM`, `AVG` và `GROUP BY` chỉ đúng khi đã xác định **logical grain, source expected population, applicability/eligible, PASS/FAIL/UNKNOWN/N/A, rule version và nguồn truth**. `COUNT(boolean_expression)` không đếm riêng TRUE; NULL có ba giá trị logic; `AVG` có thể bỏ UNKNOWN; `JOIN` có thể nhân bản records; và trung bình phần trăm không trọng số có thể khác tỷ lệ toàn population. **Rule-observation PASS rate không phải tỷ lệ bản ghi sạch, và một điểm số cao không thay được hard quality gate.** Hãy luôn giữ cả **tử số, mẫu số, evidence/coverage, distinct affected IDs, version và quyền công bố** để SQL thật sự phục vụ sáu chiều chất lượng của **DATA_QUALITY**.
