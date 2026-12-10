# Thống kê số dòng, số giá trị khác nhau và tỷ lệ thiếu

## Mục tiêu học tập

Trong **DATA_QUALITY**, khảo sát dữ liệu (*data profiling*) là bước thu thập bằng chứng để thiết kế kiểm soát chất lượng, không chỉ là chạy `COUNT(*)` hoặc xem một vài bản ghi ngẫu nhiên. Ba nhóm chỉ số cơ bản — **số dòng, số giá trị khác nhau và tỷ lệ thiếu** — tưởng đơn giản nhưng có thể gây sai lệch lớn nếu không làm rõ **grain, phạm vi, cách định nghĩa “thiếu”, mẫu số và tính đầy đủ của nguồn**.

Bài **“Thống kê số dòng, số giá trị khác nhau và tỷ lệ thiếu”** thuộc chương **Khảo sát dữ liệu**. Sau khi hoàn thành, người học có thể:

1. Phân biệt số **dòng vật lý**, số **business records**, số **định danh duy nhất**, số **bản giao**, số **bản ghi hợp lệ** và số **bản ghi mong đợi**.
2. Dùng đúng `COUNT(*)`, `COUNT(column)`, `COUNT(DISTINCT column)`, `GROUP BY` và `FILTER` trong PostgreSQL.
3. Định nghĩa thiếu theo **NULL, chuỗi rỗng, chuỗi toàn khoảng trắng, placeholder/sentinel và điều kiện bắt buộc theo nghiệp vụ**.
4. Tính **missing count, nonmissing count, missing rate** với tử số/mẫu số nhất quán; xử lý population rỗng bằng trạng thái **NO_POPULATION** thay vì tự ghi 0% hoặc 100%.
5. Kiểm soát số distinct **trước/sau chuẩn hóa**, theo scope, theo partition và giữa các thời điểm; phân biệt **cardinality** với tính duy nhất của business key.
6. Dùng **source manifest độc lập** để kiểm tra thiếu dữ liệu **ở cấp tập bản ghi**, không nhầm với thiếu giá trị trong một cột.
7. So sánh **raw ingestion** với **source logical population** khi có retry, mất record, record lạ hoặc late-arriving data.
8. Tạo bảng metric theo **tenant/ngày/trạng thái** với số lượng, mẫu số, source version và lý do cảnh báo có thể truy vết.
9. Thực hành bằng SQL/PostgreSQL 14+ và Java 17 trên cùng fixture; đối chiếu các mốc số một cách độc lập.
10. Chuyển những phát hiện trong profiling thành rule, quality gate, runbook và kế hoạch giám sát không gây bùng nổ bộ nhớ/metric labels.

**Phạm vi:** Tài liệu độc lập, sử dụng dữ liệu mô phỏng của một pipeline đơn hàng; không chứa dữ liệu cá nhân thật. PostgreSQL 14+ có các bảng `TEMP` được tạo trong **cùng một session**. Java 17 sử dụng thư viện chuẩn. Các ngưỡng, đơn vị tiền, trạng thái và nghiệp vụ là **giả định để học**, cần được chủ sở hữu dữ liệu phê duyệt khi triển khai thật.

---

## 1. Ba câu hỏi mà một báo cáo profiling phải trả lời

### 1.1. “Có bao nhiêu dòng?” còn phụ thuộc định nghĩa dòng

Giả sử pipeline nhận bảng đơn hàng với một ID `E05` hai lần do retry. Nếu lưu mỗi lần giao thành một physical row, `COUNT(*)` tăng **2** cho E05, nhưng **đơn hàng E05 vẫn là một logical business record**. Nếu một ID expected `E08` không đến và đồng thời ID lạ `E99` xuất hiện, số **distinct delivered IDs** có thể trông đủ ngay cả khi source coverage thiếu.

Cần ghi rõ:

| Đơn vị đếm | Grain | Ví dụ áp dụng |
| --- | --- | --- |
| **Physical row / delivery** | Một lần ghi/nhận payload, gồm retry. | Đo tải ingestion, dedup và lưu evidence. |
| **Logical record** | `(source,tenant,business_day,order_id)` hoặc identity theo contract. | Đếm đơn nghiệp vụ thực. |
| **Expected source ID** | Manifest được nguồn xác nhận. | Đo source-to-target coverage. |
| **Current canonical record** | Một version hợp lệ đại diện mỗi logical key. | Consumer accepted projection. |
| **Quarantine record** | Logical record bị giữ với reason/evidence. | Đếm lỗi định tuyến. |
| **Rule observation** | Một record × một rule/version có applicability. | Đo PASS/FAIL/UNKNOWN/N/A. |
| **Distinct customer ID** | Giá trị định danh khách hàng sau chuẩn hóa. | Phân bố, entropy/cardinality, không phải số đơn. |

**Không được thay tên cột `row_count` thành `customer_count`** nếu một khách hàng có thể đặt nhiều đơn. Tương tự, `COUNT(DISTINCT order_id)` không tự đảm bảo business key đúng nếu ID chỉ unique **bên trong tenant** hoặc bị tái sử dụng theo thời gian.

### 1.2. “Bao nhiêu giá trị khác nhau?” phải nói rõ cách so

Giá trị `NULL` khác với chuỗi rỗng `''`; chuỗi ba dấu cách `'   '` có thể khác cả hai. `'UNKNOWN'` có thể là **giá trị hợp lệ trong một cột** nhưng là **placeholder thiếu** trong cột định danh khách hàng theo hợp đồng cụ thể.

Trước chuẩn hóa:

~~~text
customer_id values:
'A01', 'A02', NULL, 'A02', '', 'A02'

COUNT(*)                      = 6
COUNT(customer_id)            = 5
COUNT(DISTINCT customer_id)   = 3    -- A01, A02, ''
MISSING with NULL/blank rule   = 2    -- NULL and ''
DISTINCT meaningful customers = 2    -- A01 and A02
~~~

`COUNT(DISTINCT customer_id)` **không đếm NULL** nhưng **có đếm chuỗi rỗng** nếu nó tồn tại. Cần biết business semantics trước khi coi raw distinct count là sự đa dạng có ý nghĩa.

### 1.3. “Tỷ lệ thiếu là bao nhiêu?” phải chọn mẫu số

Một công thức cho **tỷ lệ thiếu trường `f` trong population `P`**:

\[
\operatorname{MissingRate}(f,P)
=\frac{\#\{r\in P:\operatorname{isMissing}_f(r)\}}
{\#\{r\in P\}}\times100\%.
\]

Trong đó:
- `P` là **tập bản ghi eligible** ở đúng grain/period/tenant/status.
- `isMissing_f` là **định nghĩa thiếu của trường f** được version hóa.
- Nếu `|P|=0`: kết quả là **NO_POPULATION**; không chia 0 hay tự coi 100% PASS.

Ví dụ: 7 customer IDs thiếu trong **24 source orders** ⇒ **7/24≈29,17%**. Nếu customer chỉ bắt buộc ở **20 SETTLED orders** và cả 7 lỗi đều nằm trong SETTLED ⇒ **7/20=35,00%**. Cùng tử số, hai mẫu số khác nhau mang **ý nghĩa nghiệp vụ khác nhau**.

### 1.4. Đơn vị quan sát của metric là một phần của tên metric

Đề xuất đặt tên:

- `source_logical_row_count` và `raw_delivery_row_count` thay vì một `row_count` mơ hồ.
- `customer_missing_count_all_source` và `customer_required_missing_count_settled`.
- `customer_raw_distinct_count` và `customer_meaningful_distinct_count`.
- `source_manifest_expected_count` và `source_manifest_received_distinct_count`.
- `profiling_snapshot_id,run_id,tenant_id,business_date,field_name,rule_version` là metadata *có cardinality kiểm soát* trong kho report; không đẩy mỗi source ID thành label metrics thời gian thực.

Metric có thể chính xác về toán học nhưng **vô nghĩa hoặc nguy hiểm** nếu được tính trên sai tập bản ghi.

---

## 2. Phân loại số đếm trong SQL

### 2.1. `COUNT(*)`, `COUNT(1)` và `COUNT(column)`

Trong PostgreSQL:

~~~sql
-- Đếm mọi row thỏa WHERE; kể cả row có trường NULL.
SELECT COUNT(*) AS all_rows
FROM orders;

-- Với literal khác NULL như 1, cũng đếm mọi row.
SELECT COUNT(1) AS all_rows_too
FROM orders;

-- Chỉ đếm rows mà customer_id IS NOT NULL.
SELECT COUNT(customer_id) AS non_null_customer_cells
FROM orders;
~~~

`COUNT(*)` và `COUNT(1)` cùng ngữ nghĩa ở ví dụ này; không nên mặc định `COUNT(1)` luôn nhanh hơn. `COUNT(customer_id)` đếm cả `''`, `'   '` và `'UNKNOWN'` vì chúng **không phải SQL NULL**.

Đẳng thức hữu ích:

\[
N_{\mathrm{NULL}}(f)=\operatorname{COUNT(*)}-\operatorname{COUNT}(f).
\]

Nhưng đó là **NULL count**, không nhất thiết là **missing count** theo nghiệp vụ.

### 2.2. `COUNT(DISTINCT column)` là số giá trị khác nhau, không phải số record unique

~~~sql
SELECT
    COUNT(*) AS n_rows,
    COUNT(customer_id) AS nonnull_customer,
    COUNT(DISTINCT customer_id) AS raw_distinct_customers
FROM orders;
~~~

Trong PostgreSQL, `COUNT(DISTINCT customer_id)` bỏ qua NULL. Điều này khác với câu `SELECT DISTINCT customer_id FROM orders`, có thể hiển thị **một dòng NULL** như một nhóm phân biệt. Cả hai không chứng minh một khách hàng chỉ có một đơn.

Nếu muốn đếm các **nhóm composite key**, dùng đúng bộ khóa và tránh lẫn null semantics:

~~~sql
SELECT COUNT(*) AS business_key_groups
FROM (
    SELECT tenant_id,business_date,order_id
    FROM orders
    GROUP BY tenant_id,business_date,order_id
) groups;
~~~

Với business ID null, cần thêm rule bắt buộc và treatment NULL riêng; nhóm NULL ở đây **không** chứng minh một identity hợp lệ.

### 2.3. Tỷ lệ thiếu với `FILTER` và `NULLIF`

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS customer_nulls,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
           OR BTRIM(customer_id)=''
    ) AS customer_null_or_blank,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_id IS NULL
               OR BTRIM(customer_id)=''
        )/NULLIF(COUNT(*),0),
        2
    ) AS missing_pct
FROM orders;
~~~

`NULLIF(COUNT(*),0)` tránh chia 0 nếu tập `WHERE` không có rows. Khi không có population, kết quả tỷ lệ là `NULL` — phải hiển thị thành **NO_POPULATION** hoặc lý do tương đương, không im lặng thay bằng 0%.

### 2.4. NULL, empty, whitespace, placeholder và invalid có thể khác nhau

| Giá trị customer_id | `COUNT(customer_id)` | Missing theo `NULL/blank/UNKNOWN` | Lý do |
| --- | --- | --- | --- |
| `NULL` | Không | **Có** | Không được nguồn cung cấp. |
| `''` | Có | **Có** | Empty string. |
| `'   '` | Có | **Có** | Chỉ khoảng trắng ASCII. |
| `'UNKNOWN'` | Có | **Có trong fixture** | Placeholder do contract quy định. |
| `'A01'` | Có | Không | ID có nội dung. |
| `'unknown'` | Có | **Có sau UPPER/TRIM** | Chuẩn hóa theo contract. |
| `'0'` | Có | **Tùy contract**, không mặc nhiên | Có thể là business ID thật. |

Không áp dụng whitelist “UNKNOWN” máy móc lên mọi cột: trong cột trạng thái ticket, `UNKNOWN` có thể là một trạng thái thật; trong cột customer_id bài này được định nghĩa là thiếu.

`BTRIM` của PostgreSQL mặc định xử lý dấu cách phổ biến, **không đồng nghĩa nhận diện mọi Unicode whitespace**; Java `String.strip()`/`isBlank()` cũng khác `trim()` ở một số ký tự. Khi đa ngôn ngữ/Unicode, hãy version hóa normalization và có golden test SQL–Java.

### 2.5. Thiếu không đồng nghĩa không hợp lệ

- `amount_vnd IS NULL`: **missing**.
- `amount_vnd=0`: **có dữ liệu**, nhưng nếu đơn SETTLED phải dương thì **validity FAIL**.
- `amount_vnd=-50000`: **có dữ liệu**, nhưng **validity FAIL**.
- `contact_email='not-an-email'`: **không thiếu**, nhưng có thể **format validity FAIL**.
- `customer_id='A01'`: **không thiếu**, nhưng vẫn có thể FK invalid nếu parent không tồn tại.
- Một record **không hề được giao đến pipeline**: **population coverage gap**, không thể tìm bằng `IS NULL` trên những rows đã có.

---

## 3. Thiết kế fixture có thể tái lập

Bài dùng **24 logical orders E01–E24** thuộc **hai ngày** 09/12/2026 và 10/12/2026, **hai tenant A/B**, mỗi `(business_date,tenant_id)` có sáu logical orders. Mỗi scope có **5 SETTLED và 1 CANCELLED**. Có trường thiếu, trường sai định dạng, giá trị lặp hợp lệ, retry, source gap và unexpected ID.

### 3.1. Source manifest

| Business date | Tenant | Expected logical IDs | Expected source rows |
| --- | --- | --- | ---: |
| **2026-12-09** | A | E01–E06 | **6** |
| **2026-12-09** | B | E07–E12 | **6** |
| **2026-12-10** | A | E13–E18 | **6** |
| **2026-12-10** | B | E19–E24 | **6** |
| **Tổng** | | **24 source IDs** | **24** |

`E06, E12, E18, E24` là CANCELLED. Các metrics khảo sát **mọi source rows** bao gồm CANCELLED, nhưng một số **required-field rules** chỉ áp dụng cho SETTLED.

### 3.2. Trường customer và email được cố ý tạo tình huống biên

**Customer ID:**

- SQL NULL: **E03, E14, E22** — **3 rows**.
- Empty string: **E05, E19** — **2 rows**.
- Whitespace-only: **E09** — **1 row**.
- Sentinel `UNKNOWN`: **E17** — **1 row**.
- Customer meaningful còn lại thuộc **A01, A02, B01, B02**.

Vậy **7/24≈29,17%** source customer IDs thiếu theo contract; **4 meaningful distinct customers** trên toàn nguồn. Nhưng SQL `COUNT(customer_id)=21` và `COUNT(DISTINCT customer_id)=7` trước chuẩn hóa.

**Email:**

- NULL: **E02, E08, E16, E23** — **4 rows**.
- Empty/whitespace: **E06, E20** — **2 rows**.
- Có giá trị nhưng sai định dạng: **E11 = not-an-email** — **1 row**.

Vậy **6/24=25,00%** email thiếu; thêm **1 email không thiếu nhưng sai format**. Không cộng email invalid vào missing count nếu business contract không coi invalid là missing.

### 3.3. Amount có lỗi khác với thiếu

- `amount_vnd IS NULL` ở **E04, E17** ⇒ **2/24≈8,33%** thiếu.
- E10 có `amount_vnd=0` ⇒ **present nhưng non-positive**.
- E21 có `amount_vnd=-50000` ⇒ **present nhưng non-positive**.
- Những order khác có amount `n×100000` với `n=1..24`.
- `SUM(amount_vnd)=24.750.000 VND` trên 24 source rows trong fixture. SQL `SUM` bỏ qua NULL; tổng này **không đại diện doanh thu accepted** vì gồm CANCELLED và bản ghi số tiền sai.

Các số tiền trong bài đã được định danh là VND giả lập, không có conversion từ ngoại tệ. Production phải phân nhóm theo currency/unit và đảm bảo authority của normalized amount.

### 3.4. Raw deliveries được tạo khác nguồn logical

Pipeline cố ý nhận:
- **Thiếu E08 và E22** so với source manifest.
- **Giao E05 và E14 thêm một lần** (hai retry physical rows).
- **Nhận E99 ngoài manifest** ở tenant B ngày 10/12, amount **990.000 VND**.

Vì vậy:

\[
N_{\text{raw}}=24-2+2+1=\boxed{25}.
\]

Raw có **25 physical rows** và **23 distinct delivered IDs**; chỉ **22/24 expected source IDs** xuất hiện. Hai bản giao trùng và một ID lạ không thể “bù” cho hai source IDs bị mất.

**Tổng tiền raw physical** là **24.640.000 VND**, gần với **24.750.000 VND** của nguồn dù ID sets sai. Đây là ví dụ tại sao count/sum “gần đúng” không thay thế exact manifest reconciliation.

### 3.5. Golden summary ban đầu

| Metric | Authoritative source | Raw deliveries |
| --- | ---: | ---: |
| Physical rows | **24** | **25** |
| Distinct order IDs | **24** | **23** (gồm E99) |
| Expected IDs đã nhận | **24/24** (chính nguồn) | **22/24** |
| Source-missing IDs | 0 | **E08, E22** |
| Unexpected IDs | 0 | **E99** |
| Physical duplicate groups | 0 | **E05, E14** |
| Customer missing theo contract | **7** | **8** |
| Customer missing share | **29,17%** | **32,00%** |
| Email missing | **6** | **5** |
| Amount missing | **2** | **2** |
| Amount sum (illustrative VND) | **24.750.000** | **24.640.000** |

Không dùng raw 32% để nói “tỷ lệ thiếu khách hàng trong source tăng lên 32%”: nguồn source thực tế vẫn **7/24**, nhưng raw vừa bỏ một customer-missing ID (E22), vừa nhận hai retries của E05/E14 đều thiếu customer, và thêm E99 có customer. **Hai tập populations khác nhau.**

---

## 4. PostgreSQL: dựng dữ liệu nguồn và bảng delivery

### 4.1. Khởi tạo source snapshot có khóa logic rõ ràng

Chạy toàn bộ SQL trong **một session PostgreSQL 14+ thử nghiệm**. Mỗi `CREATE TEMP` chỉ cần chạy một lần; nếu muốn thử từ đầu, dùng session mới. Không tạo/sửa bất kỳ bảng nghiệp vụ thật nào.

~~~sql
CREATE TEMP TABLE dq_source_orders (
    source_snapshot_id text NOT NULL,
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    business_status text NOT NULL
        CHECK (business_status IN ('SETTLED','CANCELLED')),
    customer_id text,
    contact_email text,
    amount_vnd numeric(16,0),
    PRIMARY KEY (
        source_snapshot_id,business_date,tenant_id,order_id
    )
);

WITH numbered AS (
    SELECT
        n,
        'E'||LPAD(n::text,2,'0') AS order_id,
        CASE WHEN n<=12 THEN DATE '2026-12-09'
             ELSE DATE '2026-12-10'
        END AS business_date,
        CASE WHEN n BETWEEN 1 AND 6
               OR n BETWEEN 13 AND 18
            THEN 'A'
            ELSE 'B'
        END AS tenant_id
    FROM GENERATE_SERIES(1,24) AS g(n)
)
INSERT INTO dq_source_orders (
    source_snapshot_id,business_date,tenant_id,order_id,
    business_status,customer_id,contact_email,amount_vnd
)
SELECT
    'SRC-PROFILE-v1',
    business_date,tenant_id,order_id,
    CASE WHEN n IN (6,12,18,24)
        THEN 'CANCELLED'
        ELSE 'SETTLED'
    END,
    CASE
        WHEN n IN (3,14,22) THEN NULL::text
        WHEN n IN (5,19) THEN ''
        WHEN n=9 THEN '   '
        WHEN n=17 THEN 'UNKNOWN'
        WHEN tenant_id='A' THEN
            CASE WHEN n%2=0 THEN 'A02' ELSE 'A01' END
        ELSE
            CASE WHEN n%2=0 THEN 'B02' ELSE 'B01' END
    END,
    CASE
        WHEN n IN (2,8,16,23) THEN NULL::text
        WHEN n=6 THEN ''
        WHEN n=20 THEN '   '
        WHEN n=11 THEN 'not-an-email'
        ELSE 'user'||n::text||'@example.test'
    END,
    CASE
        WHEN n IN (4,17) THEN NULL::numeric
        WHEN n=10 THEN 0::numeric
        WHEN n=21 THEN -50000::numeric
        ELSE (n*100000)::numeric
    END
FROM numbered;

SELECT COUNT(*) AS source_rows
FROM dq_source_orders;
~~~

Kỳ vọng **24 source rows**; khóa chính bảo vệ một logical order trên một snapshot/ngày/tenant. Việc có PK trong source **không chứng minh** raw deliveries đã đầy đủ hoặc không duplicate.

### 4.2. Manifest do nguồn có thẩm quyền cung cấp

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    source_snapshot_id text NOT NULL,
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    expected_order_ids text[] NOT NULL,
    expected_count integer NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (
        source_snapshot_id,business_date,tenant_id
    ),
    CHECK (
        expected_count=CARDINALITY(expected_order_ids)
    )
);

INSERT INTO dq_source_manifest VALUES
    (
        'SRC-PROFILE-v1',DATE '2026-12-09','A',
        ARRAY['E01','E02','E03','E04','E05','E06'],
        6,TIMESTAMPTZ '2026-12-09 10:00:00+07'
    ),
    (
        'SRC-PROFILE-v1',DATE '2026-12-09','B',
        ARRAY['E07','E08','E09','E10','E11','E12'],
        6,TIMESTAMPTZ '2026-12-09 10:00:00+07'
    ),
    (
        'SRC-PROFILE-v1',DATE '2026-12-10','A',
        ARRAY['E13','E14','E15','E16','E17','E18'],
        6,TIMESTAMPTZ '2026-12-10 10:00:00+07'
    ),
    (
        'SRC-PROFILE-v1',DATE '2026-12-10','B',
        ARRAY['E19','E20','E21','E22','E23','E24'],
        6,TIMESTAMPTZ '2026-12-10 10:00:00+07'
    );
~~~

Manifest là **đầu vào độc lập**, được tuyên bố theo authoritative source, không phải `SELECT DISTINCT` từ bảng đích rồi gọi là expected. Trong thực tế phải bổ sung source offsets/checksums, source identity, source finality, partition version, timezone và quyền xác nhận. Mảng ID phù hợp với bài nhỏ; không lưu một mảng khổng lồ cho hàng trăm triệu IDs.

### 4.3. Tạo raw deliveries có retry và thiếu nguồn

~~~sql
CREATE TEMP TABLE dq_raw_deliveries (
    delivery_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    business_status text NOT NULL,
    customer_id text,
    contact_email text,
    amount_vnd numeric(16,0)
);

-- Giao tất cả trừ E08 và E22.
INSERT INTO dq_raw_deliveries
SELECT
    'raw-'||s.order_id,
    s.source_snapshot_id,s.business_date,
    s.tenant_id,s.order_id,s.business_status,
    s.customer_id,s.contact_email,s.amount_vnd
FROM dq_source_orders s
WHERE s.order_id NOT IN ('E08','E22');

-- Retry E05 và E14: thêm physical deliveries,
-- KHÔNG tạo thêm business orders.
INSERT INTO dq_raw_deliveries
SELECT
    'retry-'||s.order_id,
    s.source_snapshot_id,s.business_date,
    s.tenant_id,s.order_id,s.business_status,
    s.customer_id,s.contact_email,s.amount_vnd
FROM dq_source_orders s
WHERE s.order_id IN ('E05','E14');

-- Một delivery ID ngoài manifest/source.
INSERT INTO dq_raw_deliveries VALUES (
    'raw-E99','SRC-PROFILE-v1',
    DATE '2026-12-10','B',
    'E99','SETTLED','B01','user99@example.test',990000
);

SELECT
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT order_id) AS delivered_distinct_ids,
    SUM(amount_vnd) AS physical_amount_vnd
FROM dq_raw_deliveries;
~~~

Kỳ vọng **25 physical deliveries**, **23 distinct order IDs** và **24.640.000 VND** trên raw physical rows. Đây **không phải** doanh thu hay reconciled business total vì retry được đếm hai lần, có E99 ngoài nguồn và hai source IDs chưa đến.

### 4.4. Kiểm đối chiếu source và raw độc lập ngay từ đầu

~~~sql
SELECT
    business_date,tenant_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids
FROM dq_raw_deliveries
GROUP BY business_date,tenant_id
ORDER BY business_date,tenant_id;
~~~

| Ngày | Tenant | Raw physical | Raw distinct | Expected source |
| --- | --- | ---: | ---: | ---: |
| 09/12 | A | **7** | **6** | 6 |
| 09/12 | B | **5** | **5** | 6 |
| 10/12 | A | **7** | **6** | 6 |
| 10/12 | B | **6** | **6** (gồm E99) | 6 |
| **Tổng** | | **25** | **23** | **24** |

**Cảnh báo:** W2/B có raw distinct **6**, khớp expected count **6**, nhưng vẫn **thiếu E22** và có **E99**. Đây là ví dụ về **compensating differences**: so đếm đơn thuần không phát hiện chính xác sự sai lệch nguồn.

---

## 5. Chuẩn hóa đúng để đo thiếu và số distinct

### 5.1. Cùng một normalization policy cho source và raw

Để so “mức thiếu của nguồn” với “mức thiếu của những gì hệ thống nhận được” công bằng, trước tiên thống nhất cách xác định missing. Bài dùng một view kết hợp nhưng ghi rõ `population` để **không trộn hai tập mẫu số**:

~~~sql
CREATE TEMP VIEW dq_profile_input AS
SELECT
    'SOURCE'::text AS population,
    NULL::text AS delivery_id,
    s.source_snapshot_id,s.business_date,
    s.tenant_id,s.order_id,s.business_status,
    s.customer_id,s.contact_email,s.amount_vnd
FROM dq_source_orders s
UNION ALL
SELECT
    'RAW_DELIVERY',
    d.delivery_id,
    d.source_snapshot_id,d.business_date,
    d.tenant_id,d.order_id,d.business_status,
    d.customer_id,d.contact_email,d.amount_vnd
FROM dq_raw_deliveries d;

CREATE TEMP VIEW dq_profile_normalized AS
SELECT
    p.*,
    CASE
        WHEN p.customer_id IS NULL
          OR BTRIM(p.customer_id)=''
          OR UPPER(BTRIM(p.customer_id))='UNKNOWN'
            THEN NULL::text
        ELSE UPPER(BTRIM(p.customer_id))
    END AS customer_clean,
    CASE
        WHEN p.contact_email IS NULL
          OR BTRIM(p.contact_email)=''
            THEN NULL::text
        ELSE LOWER(BTRIM(p.contact_email))
    END AS email_clean,
    (
        p.customer_id IS NULL
        OR BTRIM(p.customer_id)=''
        OR UPPER(BTRIM(p.customer_id))='UNKNOWN'
    ) AS customer_is_missing,
    (
        p.contact_email IS NULL
        OR BTRIM(p.contact_email)=''
    ) AS email_is_missing,
    (p.amount_vnd IS NULL) AS amount_is_missing
FROM dq_profile_input p;
~~~

Các Boolean `customer_is_missing`, `email_is_missing` và `amount_is_missing` là cột **phát sinh trong profiling**, không tự gắn `FAIL` nếu field không bắt buộc theo status. Bảng nguồn bất biến trong buổi thực hành.

### 5.2. Xem rõ normalized values của từng dòng lỗi

~~~sql
SELECT
    population,order_id,
    customer_id,customer_clean,customer_is_missing,
    contact_email,email_clean,email_is_missing,
    amount_vnd,amount_is_missing
FROM dq_profile_normalized
WHERE population='SOURCE'
  AND (
        customer_is_missing
     OR email_is_missing
     OR amount_is_missing
  )
ORDER BY order_id;
~~~

Danh sách source missing customer là **E03, E05, E09, E14, E17, E19, E22**. Email missing **E02, E06, E08, E16, E20, E23**; amount missing **E04, E17**. E17 nằm trong hai nhóm (customer placeholder và amount NULL), nên không được cộng số trường thiếu rồi gọi là số **distinct records affected**.

### 5.3. Phân biệt raw distinct và meaningful distinct

~~~sql
SELECT
    population,
    COUNT(*) AS physical_rows,
    COUNT(customer_id) AS customer_non_null_cells,
    COUNT(DISTINCT customer_id)
        AS customer_raw_distinct,
    COUNT(customer_clean)
        AS customer_meaningful_cells,
    COUNT(DISTINCT customer_clean)
        AS customer_meaningful_distinct,
    COUNT(DISTINCT order_id)
        AS distinct_order_ids
FROM dq_profile_normalized
GROUP BY population
ORDER BY population;
~~~

Kỳ vọng với **SOURCE**:
- `physical_rows=24`.
- `customer_non_null_cells=21`.
- `customer_raw_distinct=7` gồm `A01,A02,B01,B02,'','   ','UNKNOWN'`.
- `customer_meaningful_cells=17` = 24−7.
- `customer_meaningful_distinct=4`.
- `distinct_order_ids=24`.

Với **RAW_DELIVERY**, `customer_meaningful_distinct` vẫn **4** nhưng các trường khác thay đổi. **Distinct4 không nói raw đã đủ** và không nói tỷ lệ thiếu thấp: 4 customer IDs có thể lặp trên hàng triệu orders.

### 5.4. Lý do cần chuẩn hóa trước nhưng vẫn lưu giá trị gốc

Không nên UPDATE dữ liệu gốc và thay mọi blank thành NULL trước khi lưu evidence. Cần giữ:
- `raw_value` để điều tra lỗi producer/ingestion.
- `normalized_value` và `normalization_version` để tính metric tái lập.
- `missing_reason`: `SQL_NULL`, `EMPTY`, `WHITESPACE`, `SENTINEL`, nếu được yêu cầu.
- `rule_applicability` và `source_snapshot_id` để biết khi nào thực sự vi phạm completeness.
- Source lineage/ACL; không đưa thông tin nhạy cảm vào metrics labels.

Nếu chuẩn hóa bằng `TRIM/UPPER` nhưng không ghi version, hai kỳ có thể có **cardinality khác nhau chỉ do thay đổi code**, không phải nguồn thay đổi.

---

## 6. Tính số dòng, distinct và missing trên toàn nguồn

### 6.1. Query tổng hợp chuẩn có numerator và denominator

~~~sql
SELECT
    population,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(customer_id) AS customer_nonnull_sql,
    COUNT(DISTINCT customer_id)
        AS customer_raw_distinct,
    COUNT(DISTINCT customer_clean)
        AS meaningful_customer_distinct,
    COUNT(*) FILTER (
        WHERE customer_is_missing
    ) AS customer_missing,
    COUNT(*) FILTER (
        WHERE email_is_missing
    ) AS email_missing,
    COUNT(*) FILTER (
        WHERE amount_is_missing
    ) AS amount_missing,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS customer_missing_pct,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE email_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS email_missing_pct,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE amount_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS amount_missing_pct
FROM dq_profile_normalized
GROUP BY population
ORDER BY population;
~~~

Kỳ vọng:

| Metric | SOURCE | RAW_DELIVERY |
| --- | ---: | ---: |
| `COUNT(*)` | **24** | **25** |
| `COUNT(DISTINCT order_id)` | **24** | **23** |
| SQL non-NULL customer cells | **21** | **22** |
| Raw distinct customer values | **7** | **7** |
| Meaningful distinct customers | **4** | **4** |
| Customer missing count | **7** | **8** |
| Customer missing rate | **29,17%** | **32,00%** |
| Email missing count | **6** | **5** |
| Email missing rate | **25,00%** | **20,00%** |
| Amount missing count | **2** | **2** |
| Amount missing rate | **8,33%** | **8,00%** |

**Kết luận không được phép:** “Chất lượng email đã cải thiện 25%→20%” khi chỉ thay **population** từ canonical source sang raw deliveries, không phải cùng một tập đơn theo thời gian. E08 có email NULL nhưng bị rớt trong raw, nên metric raw có thể **đẹp giả**.

### 6.2. Đếm riêng NULL, blank và placeholder

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS sql_null,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)=''
    ) AS blank_or_whitespace,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)<>''
          AND UPPER(BTRIM(customer_id))='UNKNOWN'
    ) AS unknown_sentinel,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)<>''
          AND UPPER(BTRIM(customer_id))<>'UNKNOWN'
    ) AS meaningful_present
FROM dq_source_orders;
~~~

Kỳ vọng **24 = 3 NULL + 3 blank/whitespace + 1 sentinel + 17 meaningful**. Từng trường hợp cần **mutually exclusive**; nếu cùng một record vừa được đếm NULL vừa đếm blank thì tổng sẽ vượt population.

### 6.3. Format validity không phải missingness

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE NOT email_is_missing
    ) AS email_present,
    COUNT(*) FILTER (
        WHERE NOT email_is_missing
          AND email_clean !~*
              '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
    ) AS present_but_bad_format,
    COUNT(*) FILTER (
        WHERE NOT email_is_missing
          AND email_clean ~*
              '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
    ) AS present_and_format_ok
FROM dq_profile_normalized
WHERE population='SOURCE';
~~~

Kỳ vọng **18 email present**, **1 present-but-bad-format (E11)** và **17 present-and-format-ok**. Regex trên là **minh họa kỹ thuật giới hạn**, không phải một trình xác nhận email RFC đầy đủ hoặc nguồn sự thật rằng địa chỉ thực sự tồn tại.

### 6.4. Phân biệt missing amount và non-positive amount

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NULL
    ) AS amount_missing,
    COUNT(*) FILTER (
        WHERE amount_vnd=0
    ) AS amount_zero_present,
    COUNT(*) FILTER (
        WHERE amount_vnd<0
    ) AS amount_negative_present,
    COUNT(amount_vnd) AS amount_nonnull,
    SUM(amount_vnd) AS raw_amount_sum_vnd
FROM dq_source_orders;
~~~

Kỳ vọng **2 missing** (E04, E17), **1 zero** (E10), **1 negative** (E21), **22 non-NULL amount cells**, tổng raw **24.750.000 VND**. Trong contract đơn SETTLED phải có amount dương, E10/E21 là **validity FAIL**, không phải missing.

---

## 7. Profiling theo ngày, tenant và trạng thái nghiệp vụ

### 7.1. Không chỉ báo global averages

Một mức thiếu toàn nguồn có thể che lỗi chỉ xảy ra ở tenant cụ thể. Giữ nguyên **numerator và denominator theo scope**:

~~~sql
SELECT
    population,business_date,tenant_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
    ) AS settled_rows,
    COUNT(*) FILTER (
        WHERE business_status='CANCELLED'
    ) AS cancelled_rows,
    COUNT(*) FILTER (
        WHERE customer_is_missing
    ) AS missing_customer,
    COUNT(*) FILTER (
        WHERE email_is_missing
    ) AS missing_email,
    COUNT(*) FILTER (
        WHERE amount_is_missing
    ) AS missing_amount,
    COUNT(DISTINCT customer_clean)
        AS meaningful_customer_distinct,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS missing_customer_pct
FROM dq_profile_normalized
GROUP BY population,business_date,tenant_id
ORDER BY population,business_date,tenant_id;
~~~

**Authoritative source (mỗi scope có 6 rows):**

| Ngày | Tenant | SETTLED / CANCELLED | Customer missing | Email missing | Amount missing | Customer missing % | Clean distinct customers |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 09/12 | A | 5 / 1 | **2** | **2** | **1** | **33,33%** | 2 |
| 09/12 | B | 5 / 1 | **1** | **1** | **0** | **16,67%** | 2 |
| 10/12 | A | 5 / 1 | **2** | **1** | **1** | **33,33%** | 2 |
| 10/12 | B | 5 / 1 | **2** | **2** | **0** | **33,33%** | 2 |
| **Tổng** | | **20 / 4** | **7** | **6** | **2** | **29,17%** | **4 toàn nguồn** |

Mỗi scope có đúng **2 distinct meaningful customers**, nhưng tổng toàn nguồn là **4** chứ không phải `2+2+2+2=8`, vì A01/A02 lặp qua hai ngày và B01/B02 cũng vậy. **Distinct count không phải metric có thể SUM theo partitions** nếu tập giá trị giữa partitions có giao nhau.

**Raw delivered populations** khác mẫu số:

| Ngày | Tenant | Raw physical | Customer missing | Missing % | Email missing |
| --- | --- | ---: | ---: | ---: | ---: |
| 09/12 | A | **7** | **3** | **42,86%** | 2 |
| 09/12 | B | **5** | **1** | **20,00%** | 0 |
| 10/12 | A | **7** | **3** | **42,86%** | 1 |
| 10/12 | B | **6** | **1** | **16,67%** | 2 |
| **Tổng** | | **25** | **8** | **32,00%** | 5 |

Những tỷ lệ này chỉ mô tả **raw deliveries**, không được gọi là chất lượng population logic nguồn. Riêng ngày 10/12 tenant B nhận **E99 (không thiếu customer)** thay cho **E22 (thiếu customer)**, nên tỷ lệ thiếu nhìn trên raw thấp giả.

### 7.2. Phân tích theo ngày: biến động hay thay đổi population?

~~~sql
SELECT
    business_date,
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE customer_is_missing
    ) AS missing_customer,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS missing_customer_pct,
    COUNT(*) FILTER (
        WHERE email_is_missing
    ) AS missing_email
FROM dq_profile_normalized
WHERE population='SOURCE'
GROUP BY business_date
ORDER BY business_date;
~~~

Kỳ vọng:

- **09/12:** 12 source rows, 3 missing customer, **25,00%**; 3 missing email.
- **10/12:** 12 source rows, 4 missing customer, **33,33%**; 3 missing email.
- Missing customer rate tăng **8,33 điểm phần trăm**, không phải tăng “8,33% tương đối”. Nếu tính thay đổi tương đối so với mức 25%, mức tăng khoảng **33,33%**.
- Dù population mỗi ngày cùng 12 và tenant mix cùng 6 A/6 B, chỉ có hai ngày của fixture, **không đủ** kết luận một xu hướng dài hạn hay nguyên nhân lỗi.

Tính chênh lệch cần ghi rõ metric version, denominator và tính final của nguồn. Trong production, một ngày chỉ mới nhận một nửa batch không thể so trực tiếp với một ngày đã final.

### 7.3. Điều kiện bắt buộc theo status: không gộp N/A vào FAIL

Giả sử rule **CUSTOMER_REQUIRED_FOR_SETTLED** chỉ yêu cầu customer khi `business_status='SETTLED'`:

~~~sql
SELECT
    population,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
    ) AS eligible_settled,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND customer_is_missing
    ) AS required_missing,
    COUNT(*) FILTER (
        WHERE business_status='CANCELLED'
    ) AS not_applicable_cancelled,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE business_status='SETTLED'
              AND customer_is_missing
        )/NULLIF(
            COUNT(*) FILTER (
                WHERE business_status='SETTLED'
            ),0
        ),2
    ) AS required_customer_missing_pct
FROM dq_profile_normalized
WHERE population='SOURCE'
GROUP BY population;
~~~

Kỳ vọng **20 eligible SETTLED**, **7 required missing**, **4 CANCELLED N/A**, tỷ lệ vi phạm **35,00%**. Đây là **rule failure rate** cho trường bắt buộc, khác **profiling missing rate 29,17% trên toàn 24 source rows**. Ở fixture, không có CANCELLED nào thiếu customer, nên tử số trùng; đó là **ngẫu nhiên của dữ liệu mẫu**, không phải định luật.

### 7.4. Missing trong nhiều cột không cộng thành “số đơn lỗi”

Một source order có thể thiếu nhiều trường. Ví dụ E17 có customer sentinel `UNKNOWN` **và** amount NULL. Muốn đếm số distinct orders có **ít nhất một** field missing:

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE customer_is_missing
           OR email_is_missing
           OR amount_is_missing
    ) AS rows_with_any_missing,
    COUNT(*) FILTER (
        WHERE (
            customer_is_missing::integer
          + email_is_missing::integer
          + amount_is_missing::integer
        )>=2
    ) AS rows_with_two_or_more_missing,
    SUM(
        customer_is_missing::integer
      + email_is_missing::integer
      + amount_is_missing::integer
    ) AS missing_cells
FROM dq_profile_normalized
WHERE population='SOURCE';
~~~

**Kỳ vọng**:
- Customer missing **7 cells**, email missing **6 cells**, amount missing **2 cells** ⇒ tổng **15 missing cells**.
- E17 có hai trường thiếu ⇒ **14 distinct source orders có ít nhất một missing field**; **1 order có từ hai missing fields**.
- Cẩn thận: Boolean cast sang integer là cú pháp PostgreSQL; các predicate ở view luôn trả TRUE/FALSE vì đã bao gồm `IS NULL`, không phát sinh UNKNOWN ở phép cộng này.

Tỷ lệ **14/24≈58,33% records có ít nhất một field missing** không đồng nghĩa tỷ lệ thiếu customer 29,17% hoặc số ô thiếu 15. Đây là ba mẫu số/đơn vị quan sát khác nhau.

### 7.5. Distinctness ratio cần ngữ cảnh

Có thể định nghĩa một chỉ số khảo sát, **không phải quality score mặc định**:

\[
\operatorname{DistinctnessRatio}(f,P)=
\frac{\#\text{distinct meaningful values}}
{\#\text{nonmissing eligible field observations}}.
\]

Với customer ID toàn source: **4/17≈23,53%**. Tỷ lệ thấp **không** chứng minh lỗi trùng khách hàng: một khách hàng được phép xuất hiện trong nhiều đơn. Với `order_id` nếu contract yêu cầu unique theo đúng namespace, distinctness ratio có thể là một cảnh báo nhưng **không thay exact duplicate group check**.

**Đừng dùng tỷ lệ “cao là tốt” cho mọi trường**: country code ít distinct có thể hoàn toàn bình thường; record UUID nhiều distinct gần số row cũng có thể do duplicate order thật bị cấp UUID mới.

---

## 8. Tính đúng khi population rỗng hoặc chưa hoàn tất

### 8.1. Zero rows khác zero missing

~~~sql
-- Tập không có rows: COUNT=0 nhưng tỷ lệ phải là NULL.
SELECT
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE customer_is_missing
    ) AS missing_count,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS missing_pct
FROM dq_profile_normalized
WHERE population='SOURCE'
  AND tenant_id='TENANT_NOT_IN_FIXTURE';
~~~

Kết quả `row_count=0`, `missing_count=0`, `missing_pct=NULL`. Không diễn giải `missing_count=0` thành dữ liệu **100% đầy đủ** nếu **nguồn không có bản ghi nào** hoặc do lỗi nạp thiếu toàn partition.

### 8.2. Trạng thái định lượng của một báo cáo

Một `quality_metric` nên có thêm:

- `population_state`: `FINAL` / `PROVISIONAL` / `INCOMPLETE_SOURCE` / `EMPTY_EXPECTED` / `NOT_EVALUATED`.
- `source_snapshot_id`, `source_manifest_id` và `as_of`.
- `logical_grain`, `population_filter`, `field/rule_version`.
- `expected_rows`, `observed_rows`, `missing_count`, `nonmissing_count` và `distinct_count`.
- `missing_pct` có thể NULL và `pct_status` có reason `NO_POPULATION`.
- `quality_gate`: PASS/WARN/BLOCK/HOLD dựa trên expected coverage và business threshold.
- `readback_hash`/result revision nếu yêu cầu audit; không dùng hash làm thay exact equality trong nơi cần bằng chứng tuyệt đối.

Phải giữ **nguyên tử số và mẫu số**, không chỉ lưu phần trăm làm tròn, để có thể tổng hợp lại một cách đúng đắn.

### 8.3. Chỉ so kỳ đã final dưới cùng định nghĩa

Một pipeline incremental có thể nhận 10/24 source IDs trước 10:00 và đủ 24 sau 10:00. Missing rate được tính trên **10 rows đã đến** có thể thấp vì các đơn thiếu trường chưa được giao. Điều này không chứng minh nguồn tốt. Hãy ghi:
- Manifest source đã finalized? Bao nhiêu partition/source IDs còn thiếu?
- Snapshot/cutoff nào? Có late arrivals/retractions?
- Denominator logical hay physical? Dedup đã xong chưa?
- Normalization/rule version có đổi?
- Nếu đồng nhất state và policy giữa hai kỳ, mới tính biến động thực.

---

## 9. Đối soát số lượng nguồn mong đợi với số đã nhận

### 9.1. Source manifest và source snapshot: so exact key set

~~~sql
WITH expected AS (
    SELECT
        m.source_snapshot_id,m.business_date,
        m.tenant_id,x.order_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_order_ids) AS x(order_id)
),
source_keys AS (
    SELECT
        source_snapshot_id,business_date,
        tenant_id,order_id
    FROM dq_source_orders
)
SELECT 'SOURCE_MISSING' AS issue,* FROM (
    SELECT * FROM expected
    EXCEPT SELECT * FROM source_keys
) missing
UNION ALL
SELECT 'SOURCE_UNEXPECTED',* FROM (
    SELECT * FROM source_keys
    EXCEPT SELECT * FROM expected
) unexpected;
~~~

Kỳ vọng **0 rows**: source table S1 ở bài có đúng authoritative IDs. Đừng dùng `COUNT(source)=COUNT(expected)` thay cho exact sets; hai ID bị đổi tên nhưng cùng count vẫn sai.

### 9.2. Đối soát raw: phát hiện missing E08/E22 và extra E99

~~~sql
CREATE TEMP VIEW dq_expected_keys AS
SELECT
    m.source_snapshot_id,m.business_date,
    m.tenant_id,x.order_id
FROM dq_source_manifest m
CROSS JOIN LATERAL
    UNNEST(m.expected_order_ids) AS x(order_id);

CREATE TEMP VIEW dq_delivered_keys AS
SELECT DISTINCT
    source_snapshot_id,business_date,
    tenant_id,order_id
FROM dq_raw_deliveries;

WITH missing AS (
    SELECT * FROM dq_expected_keys
    EXCEPT SELECT * FROM dq_delivered_keys
),
unexpected AS (
    SELECT * FROM dq_delivered_keys
    EXCEPT SELECT * FROM dq_expected_keys
)
SELECT 'MISSING_EXPECTED' AS issue,* FROM missing
UNION ALL
SELECT 'UNEXPECTED_RAW',* FROM unexpected
ORDER BY issue,business_date,tenant_id,order_id;
~~~

Kỳ vọng:
- `MISSING_EXPECTED`: **2026-12-09/B/E08**, **2026-12-10/B/E22**.
- `UNEXPECTED_RAW`: **2026-12-10/B/E99**.

**Raw 23 distinct delivered IDs nhưng chỉ 22 expected IDs đã đến**; raw có extra E99. Nếu một nhóm có số distinct trùng expected count, exact set checks vẫn phải được ưu tiên.

### 9.3. Phát hiện hai duplicate physical deliveries

~~~sql
SELECT
    source_snapshot_id,business_date,tenant_id,order_id,
    COUNT(*) AS deliveries,
    ARRAY_AGG(delivery_id ORDER BY delivery_id) AS IDs
FROM dq_raw_deliveries
GROUP BY
    source_snapshot_id,business_date,tenant_id,order_id
HAVING COUNT(*)>1
ORDER BY business_date,tenant_id,order_id;
~~~

Kỳ vọng **hai nhóm**: **E05** và **E14**, mỗi nhóm có hai deliveries. Raw PK là `delivery_id`, do đó hai deliveries cùng `order_id` đều được lưu audit hợp lệ nhưng không được nhân business record trong current projection.

### 9.4. Bảng expected/received/physical theo scope

~~~sql
WITH expected AS (
    SELECT
        source_snapshot_id,business_date,tenant_id,
        COUNT(*) AS expected_rows
    FROM dq_expected_keys
    GROUP BY source_snapshot_id,business_date,tenant_id
),
received AS (
    SELECT
        e.source_snapshot_id,e.business_date,e.tenant_id,
        COUNT(*) AS received_expected_rows
    FROM dq_expected_keys e
    JOIN dq_delivered_keys d
      ON d.source_snapshot_id=e.source_snapshot_id
     AND d.business_date=e.business_date
     AND d.tenant_id=e.tenant_id
     AND d.order_id=e.order_id
    GROUP BY
        e.source_snapshot_id,e.business_date,e.tenant_id
),
raw AS (
    SELECT
        source_snapshot_id,business_date,tenant_id,
        COUNT(*) AS physical_deliveries,
        COUNT(DISTINCT order_id) AS raw_distinct_orders
    FROM dq_raw_deliveries
    GROUP BY
        source_snapshot_id,business_date,tenant_id
)
SELECT
    e.business_date,e.tenant_id,
    e.expected_rows,
    COALESCE(r.received_expected_rows,0)
        AS received_expected_rows,
    e.expected_rows
      -COALESCE(r.received_expected_rows,0)
        AS missing_source_rows,
    COALESCE(raw.physical_deliveries,0)
        AS raw_physical_deliveries,
    COALESCE(raw.raw_distinct_orders,0)
        AS raw_distinct_orders,
    ROUND(
        100.0*COALESCE(r.received_expected_rows,0)
        /NULLIF(e.expected_rows,0),2
    ) AS source_coverage_pct
FROM expected e
LEFT JOIN received r
  ON r.source_snapshot_id=e.source_snapshot_id
 AND r.business_date=e.business_date
 AND r.tenant_id=e.tenant_id
LEFT JOIN raw
  ON raw.source_snapshot_id=e.source_snapshot_id
 AND raw.business_date=e.business_date
 AND raw.tenant_id=e.tenant_id
ORDER BY e.business_date,e.tenant_id;
~~~

| Scope | Expected | Received expected | Missing | Raw physical | Raw distinct | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 09/12 A | 6 | **6** | 0 | 7 | 6 | **100%** |
| 09/12 B | 6 | **5** | **1** | 5 | 5 | **83,33%** |
| 10/12 A | 6 | **6** | 0 | 7 | 6 | **100%** |
| 10/12 B | 6 | **5** | **1** | 6 | 6 | **83,33%** |
| **Tổng** | **24** | **22** | **2** | **25** | **23** | **91,67%** |

**Không nhầm `coverage=22/24` với `completeness=17/24`**. Coverage hỏi **expected rows đã đến chưa**; completeness hỏi **giá trị customer trong những rows được chọn có thiếu không**. Cả hai đều cần nhưng là hai metrics khác grain và denominator.

### 9.5. Manifest cũng có thể bị sai: phải kiểm uniqueness/finality

~~~sql
-- Không cho phép lặp expected ID bên trong cùng scope.
SELECT
    m.source_snapshot_id,m.business_date,
    m.tenant_id,x.order_id,COUNT(*) AS occurrences
FROM dq_source_manifest m
CROSS JOIN LATERAL
    UNNEST(m.expected_order_ids) AS x(order_id)
GROUP BY
    m.source_snapshot_id,m.business_date,m.tenant_id,
    x.order_id
HAVING COUNT(*)>1;

-- As-of thời điểm minh họa sau khi mọi manifest final.
SELECT
    source_snapshot_id,business_date,tenant_id,
    finalized_at
FROM dq_source_manifest
WHERE finalized_at >
    TIMESTAMPTZ '2026-12-10 12:00:00+07';
~~~

Hai truy vấn kỳ vọng **0 rows**. Với dữ liệu thật, cần kiểm source manifest có chữ ký/version/offset hoặc bằng chứng bất biến phù hợp, không chỉ tính finality từ một timestamp tự sinh. `CARDINALITY(expected_order_ids)=expected_count` không tự chứng minh IDs không trùng.

### 9.6. Vì sao một con số tổng không có tính kết luận?

Ở W2/B, `expected_rows=6` và `raw_distinct_orders=6` nhưng vẫn **thiếu E22, có E99**. Toàn nguồn raw amount `24.640.000` và source amount `24.750.000 VND` chỉ chênh `110.000 VND` trong khi source IDs sai, có retry và amount missing. Một trường hợp khác có thể được thiết kế để tổng **trùng chính xác** dù IDs khác: hai lỗi bù nhau. **Metric aggregate là tín hiệu, exact key/content reconciliation mới là bằng chứng đóng gate.**

---

## 10. Đưa metric profiling thành quy tắc và quality gate

### 10.1. Không có một threshold cho mọi trường

| Rule hoặc tín hiệu | Population / mẫu số | Policy minh họa | Kết quả fixture |
| --- | --- | --- | --- |
| `SOURCE_MANIFEST_COVERAGE` | 24 exact source IDs | Cần 100% và 0 unexpected | **22/24 = 91,67%**, HOLD. |
| `RAW_DELIVERY_UNIQUENESS` | Composite logical key của deliveries | 0 duplicate ở current projection | E05/E14 retry, cần dedup. |
| `CUSTOMER_REQUIRED_FOR_SETTLED` | 20 SETTLED source orders | 0 missing: hard | **7/20 = 35,00%**, BLOCK. |
| `CONTACT_EMAIL_MISSING` | 24 source orders | Warn nếu >20% | **6/24 = 25,00%**, WARN. |
| `EMAIL_FORMAT_VALID` | 18 nonmissing email | Warn nếu invalid >0 | **1/18≈5,56%**, E11. |
| `AMOUNT_REQUIRED_FOR_SETTLED` | 20 SETTLED orders | 0 missing: hard | **2/20 = 10,00%**, BLOCK. |
| `AMOUNT_POSITIVE_FOR_SETTLED` | 18 nonmissing SETTLED amounts | 0 nonpositive | **E10/E21**, validity FAIL. |
| `MEANINGFUL_CUSTOMER_CARDINALITY` | Source normalized values | Không có ngưỡng “càng cao càng tốt” | **4/17 distinct/present**. |

Các thresholds là **giả định của lớp học**. Phải có source/consumer owner duyệt trước khi đưa vào hệ thống thật. Chỉ số missing thuộc completeness; invalid email/amount thuộc validity; có customer ID nhưng sai FK vẫn là consistency issue, không tự xem completeness đạt đồng nghĩa data quality tốt.

### 10.2. Hai quality gates độc lập

~~~sql
WITH missing_expected AS (
    SELECT * FROM dq_expected_keys
    EXCEPT SELECT * FROM dq_delivered_keys
),
unexpected_raw AS (
    SELECT * FROM dq_delivered_keys
    EXCEPT SELECT * FROM dq_expected_keys
),
duplicate_raw AS (
    SELECT
        source_snapshot_id,business_date,tenant_id,order_id
    FROM dq_raw_deliveries
    GROUP BY
        source_snapshot_id,business_date,tenant_id,order_id
    HAVING COUNT(*)>1
),
quality AS (
    SELECT
        COUNT(*) FILTER (
            WHERE business_status='SETTLED'
        ) AS eligible_settled,
        COUNT(*) FILTER (
            WHERE business_status='SETTLED'
              AND customer_is_missing
        ) AS required_customer_missing,
        COUNT(*) FILTER (
            WHERE business_status='SETTLED'
              AND amount_is_missing
        ) AS required_amount_missing
    FROM dq_profile_normalized
    WHERE population='SOURCE'
)
SELECT
    (SELECT COUNT(*) FROM missing_expected)
        AS missing_source_ids,
    (SELECT COUNT(*) FROM unexpected_raw)
        AS unexpected_raw_ids,
    (SELECT COUNT(*) FROM duplicate_raw)
        AS duplicate_key_groups,
    quality.*,
    CASE
        WHEN EXISTS (SELECT 1 FROM missing_expected)
          OR EXISTS (SELECT 1 FROM unexpected_raw)
          OR EXISTS (SELECT 1 FROM duplicate_raw)
            THEN 'HOLD_RECONCILIATION'
        ELSE 'RECONCILED'
    END AS delivery_gate,
    CASE
        WHEN eligible_settled=0
            THEN 'NO_ELIGIBLE'
        WHEN required_customer_missing>0
          OR required_amount_missing>0
            THEN 'BLOCK_REQUIRED_FIELD'
        ELSE 'PASS_REQUIRED_FIELDS'
    END AS field_gate
FROM quality;
~~~

Kỳ vọng **2 missing source IDs**, **1 unexpected ID**, **2 duplicate groups**, **20 eligible**, **7 missing customer**, **2 missing amount**. Kết quả **`delivery_gate=HOLD_RECONCILIATION`** và **`field_gate=BLOCK_REQUIRED_FIELD`**.

Một gate chỉ dựa trên phần trăm missing mà bỏ qua source coverage có thể cho PASS giả khi record lỗi hoàn toàn **không được nhận**. Ngược lại, một nguồn nhận đủ 24 IDs nhưng có 7 customer IDs thiếu vẫn không được coi là clean theo hard contract.

### 10.3. Mỗi lỗi có cách xử lý riêng

- **E08/E22 không đến raw**: replay theo đúng source offset/version, kiểm idempotency và manifest parity; không tạo record giả để đủ count.
- **E99 ngoài manifest**: cô lập khỏi current projection, giữ raw evidence, truy ngược producer/CDC.
- **E05/E14 retry**: loại bản giao dư khỏi current logical projection, không xóa audit delivery.
- **7 customer IDs thiếu**: yêu cầu source owner điều tra và sửa theo nguồn có thẩm quyền; không tự điền A01/B01 theo tenant.
- **E04/E17 amount NULL**: missing rule FAIL khi SETTLED; không điền 0/AVG, chuyển quarantine/HOLD theo policy.
- **E10/E21 amount nonpositive**: validity FAIL, không tính missing.
- **E11 email sai định dạng**: format issue riêng, không coi là NULL.
- **Không có population hoặc chưa final manifest**: trả `NO_POPULATION/HOLD_EVIDENCE`, không gắn `0% missing = PASS`.

Riêng **E22 vừa có customer NULL trong nguồn, vừa không đến raw**: nếu chỉ profiling raw, toàn bộ bản ghi này **biến mất khỏi cả tử số lẫn mẫu số**. Vì vậy cần source manifest độc lập trước mọi quyết định publish.

### 10.4. Report cần giữ metadata kiểm toán

~~~text
DATA_QUALITY / DATA_PROFILING
dataset=orders_fixture
source_snapshot=SRC-PROFILE-v1
assessment_as_of=2026-12-10T12:00:00+07:00
logical_grain=business_date,tenant_id,order_id
normalization_policy=PROFILE-CUSTOMER-v1
source_expected_rows=24
source_logical_rows=24
raw_physical_deliveries=25
raw_distinct_order_ids=23
received_expected_source_ids=22
source_coverage_pct=91.67
missing_source_ids=2
unexpected_raw_ids=1
duplicate_raw_key_groups=2
source_customer_nonnull_sql=21
source_customer_raw_distinct=7
source_customer_meaningful_distinct=4
source_customer_missing=7
source_customer_missing_pct=29.17
source_email_missing=6
source_amount_missing=2
settled_eligible=20
settled_required_customer_missing=7
delivery_gate=HOLD_RECONCILIATION
field_gate=BLOCK_REQUIRED_FIELD
consumer_publish_approval=PENDING
~~~

Đây là **báo cáo minh họa**; không phải chữ ký nguồn hoặc xác nhận đã chạy production. Lưu raw numerator/denominator, source snapshot và normalization version. Không đưa customer/email thật vào metric labels; evidence chi tiết nằm trong kho có ACL, encryption và retention.

---

## 11. Số distinct chính xác và xấp xỉ khi dữ liệu lớn

### 11.1. Exact distinct có chi phí phụ thuộc cardinality

`COUNT(DISTINCT field)` thường cần sort/hash hoặc cơ chế tương đương, phụ thuộc **số giá trị distinct, bộ nhớ và cấu hình engine**. `COUNT(*)` có ngữ nghĩa/chi phí khác, không có bảo đảm `COUNT(1)` luôn nhanh hơn `COUNT(*)`. Khi cần kiểm, đo trên dữ liệu và quyền phù hợp bằng `EXPLAIN (ANALYZE, BUFFERS)` trong môi trường kiểm thử; tránh chạy truy vấn nặng tùy ý trên production.

`COUNT(DISTINCT customer_id)` qua hai partition không thể cộng cơ học: tenant A có A01/A02 lặp giữa hai ngày, tenant B có B01/B02 lặp giữa hai ngày. Nếu cộng bốn scope `2+2+2+2=8` sẽ **gấp đôi** distinct customers toàn nguồn (**4**).

### 11.2. Khi nào được approximate distinct?

Thuật toán phác họa như **HyperLogLog** có thể ước lượng số distinct bằng state giới hạn, tùy extension/library mà hệ thống đã cài. Tuy nhiên:

1. Ghi rõ kết quả là **estimate**, kèm sai số/precision và khả năng merge sketch đúng cách.
2. Chỉ áp dụng khi consumer/monitor chấp nhận xấp xỉ; không dùng approximate count làm bằng chứng **không có một duplicate business key nào**.
3. Không cộng các estimates của partitions khi các keys giao nhau; dùng sketch merge theo thuật toán tương ứng.
4. Sai số sketch/sampling phải được tính trong threshold và drift analysis.
5. Sketch không phát hiện missing source IDs mà không có manifest độc lập.

Bài này dùng `COUNT(DISTINCT ...)` của PostgreSQL và `HashSet` Java để tính **exact trên fixture nhỏ**.

### 11.3. Cardinality cao/thấp không tự là quality tốt/xấu

| Trường | Quan sát | Kết luận phù hợp |
| --- | --- | --- |
| `customer_id` | 4 distinct trên 24 đơn | Có thể hợp lệ vì một khách hàng đặt nhiều đơn. |
| `order_id` | 24 distinct trên 24 source rows | Hợp đồng identity của fixture được đáp ứng. |
| `delivery_id` | 25 distinct trên 25 raw deliveries | Chưa chứng minh không retry cùng order ID. |
| `UNKNOWN` | Raw được tính thành một distinct value | Có thể là placeholder missing theo contract. |
| `email` | 18 nonmissing, 6 missing | Cardinality email không thay completeness. |
| `country_code` | Ít distinct trên nhiều rows | Bình thường nếu hoạt động ít quốc gia. |
| `UUID` | Rất nhiều distinct | Không chứng minh không có duplicate business object. |

### 11.4. Java memory và parallel aggregation

Với `N` rows, `G` scope keys và `K` distinct values:

- `Map<GroupKey,Counters>` giữ O(G) group state, thay vì `groupingBy(...,toList())` giữ O(N) source records khi chỉ cần counts.
- `HashSet` exact distinct có thể cần O(K) state; nếu K≈N, cần external key index/sort hoặc bounded partitioning.
- `PriorityQueue(topK)` chỉ giới hạn **sample điều tra**, không thay việc persist toàn bộ critical findings.
- Raw numerator/denominator có thể merge bằng phép cộng **chỉ khi phân vùng records không chồng lặp**. Distinct counts cần union sets/sketch đúng nghĩa, không cộng.
- Retry cần identity dedup; late UPDATE/DELETE cần retract old contributions trước khi add version mới.
- Không gắn source `email/customer/order_id` vào mọi time-series label: high cardinality có thể gây OOM và rò dữ liệu.
- Khi vượt state/memory budget: spill, backpressure hoặc HOLD; **không silently drop records** để dashboard vẫn xanh.

---

## 12. Java 17: tự tính số dòng, distinct và missing

Chương trình Java tạo 24 source orders, dựng raw 25 physical deliveries, normalize các trường theo policy của fixture rồi tính **row counts, distinct sets, missing counts, percentages và exact source coverage**. Nó dùng tập hợp `HashSet` để exact cardinality vì fixture nhỏ; **không** đại diện cho thiết kế RAM tối ưu ở quy mô lớn.

Khi thực hành, lưu vào `RowDistinctMissingProfile.java` và chạy với **Java 17** trong môi trường thử nghiệm:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public class RowDistinctMissingProfile {

    record Order(
        LocalDate day, String tenant, String id,
        String status, String customer, String email,
        BigDecimal amount
    ) {}

    record Delivery(String deliveryId, Order order) {}

    record Scope(LocalDate day, String tenant) {}

    record LogicalKey(
        LocalDate day, String tenant, String orderId
    ) {}

    record Coverage(
        int physicalRows, int distinctDelivered,
        int expectedRows, int receivedExpected,
        Set<LogicalKey> missing,
        Set<LogicalKey> unexpected,
        Set<LogicalKey> duplicated
    ) {}

    static final Pattern EMAIL_FORMAT = Pattern.compile(
        "^[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}$",
        Pattern.CASE_INSENSITIVE
    );

    static void expect(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static BigDecimal vnd(long value) {
        return BigDecimal.valueOf(value);
    }

    static String id(int n) {
        return String.format(Locale.ROOT, "E%02d", n);
    }

    static Scope scope(Order o) {
        return new Scope(o.day(), o.tenant());
    }

    static LogicalKey key(Order o) {
        return new LogicalKey(
            o.day(), o.tenant(), o.id()
        );
    }

    static Order sourceOrder(int n) {
        LocalDate day = LocalDate.parse(
            n <= 12 ? "2026-12-09" : "2026-12-10"
        );

        String tenant =
            (n <= 6 || (n >= 13 && n <= 18))
            ? "A" : "B";

        String status =
            Set.of(6,12,18,24).contains(n)
            ? "CANCELLED" : "SETTLED";

        String customer;
        if (Set.of(3,14,22).contains(n)) {
            customer = null;
        } else if (Set.of(5,19).contains(n)) {
            customer = "";
        } else if (n == 9) {
            customer = "   ";
        } else if (n == 17) {
            customer = "UNKNOWN";
        } else {
            customer = tenant +
                (n % 2 == 0 ? "02" : "01");
        }

        String email;
        if (Set.of(2,8,16,23).contains(n)) {
            email = null;
        } else if (n == 6) {
            email = "";
        } else if (n == 20) {
            email = "   ";
        } else if (n == 11) {
            email = "not-an-email";
        } else {
            email = "user" + n + "@example.test";
        }

        BigDecimal amount;
        if (Set.of(4,17).contains(n)) {
            amount = null;
        } else if (n == 10) {
            amount = vnd(0);
        } else if (n == 21) {
            amount = vnd(-50000);
        } else {
            amount = vnd(n * 100000L);
        }

        return new Order(
            day, tenant, id(n), status,
            customer, email, amount
        );
    }

    static List<Order> sourceSnapshot() {
        List<Order> source = new ArrayList<>();
        for (int n = 1; n <= 24; n++) {
            source.add(sourceOrder(n));
        }
        return List.copyOf(source);
    }

    static List<Delivery> rawDeliveries(
        List<Order> source
    ) {
        List<Delivery> result = new ArrayList<>();

        for (Order order : source) {
            if (Set.of("E08","E22")
                    .contains(order.id())) continue;
            result.add(
                new Delivery("raw-" + order.id(), order)
            );
        }

        for (String retryId : List.of("E05","E14")) {
            Order original = source.stream()
                .filter(o -> o.id().equals(retryId))
                .findFirst().orElseThrow();

            result.add(
                new Delivery("retry-" + retryId, original)
            );
        }

        Order extra = new Order(
            LocalDate.parse("2026-12-10"),
            "B","E99","SETTLED","B01",
            "user99@example.test",vnd(990000)
        );

        result.add(new Delivery("raw-E99",extra));
        return List.copyOf(result);
    }

    // Source manifest independently declared from raw.
    static Map<Scope,Set<String>> manifest() {
        Map<Scope,Set<String>> result = new HashMap<>();

        result.put(
            new Scope(LocalDate.parse("2026-12-09"),"A"),
            Set.of("E01","E02","E03","E04","E05","E06")
        );
        result.put(
            new Scope(LocalDate.parse("2026-12-09"),"B"),
            Set.of("E07","E08","E09","E10","E11","E12")
        );
        result.put(
            new Scope(LocalDate.parse("2026-12-10"),"A"),
            Set.of("E13","E14","E15","E16","E17","E18")
        );
        result.put(
            new Scope(LocalDate.parse("2026-12-10"),"B"),
            Set.of("E19","E20","E21","E22","E23","E24")
        );
        return Map.copyOf(result);
    }

    static String customerMissingReason(String raw) {
        if (raw == null) return "SQL_NULL";

        String trimmed = raw.strip();
        if (trimmed.isEmpty()) {
            return raw.isEmpty()
                ? "EMPTY" : "WHITESPACE";
        }

        if (trimmed.equalsIgnoreCase("UNKNOWN")) {
            return "SENTINEL";
        }
        return "PRESENT";
    }

    static String cleanCustomer(String raw) {
        if (!customerMissingReason(raw)
                .equals("PRESENT")) return null;

        return raw.strip().toUpperCase(Locale.ROOT);
    }

    static boolean emailMissing(String email) {
        return email == null || email.strip().isEmpty();
    }

    static String cleanEmail(String email) {
        if (emailMissing(email)) return null;
        return email.strip().toLowerCase(Locale.ROOT);
    }

    static final class Profile {
        long rows;
        long settled;
        long cancelled;

        long customerSqlNonNull;
        long customerNull;
        long customerBlankOrWhitespace;
        long customerSentinel;
        long customerMissing;
        long customerPresent;

        long emailNull;
        long emailMissingCount;
        long emailPresent;
        long emailFormatValid;
        long emailFormatInvalid;

        long amountNonNull;
        long amountMissing;
        long amountZero;
        long amountNegative;

        long rowsAnyMissing;
        long rowsTwoOrMoreMissing;
        long missingCells;

        long settledCustomerMissing;
        long settledEmailMissing;
        long settledAmountMissing;

        BigDecimal amountSum = BigDecimal.ZERO;

        final Set<String> rawDistinctCustomers =
            new HashSet<>();
        final Set<String> meaningfulCustomers =
            new HashSet<>();
        final Set<String> rawDistinctEmails =
            new HashSet<>();
        final Set<String> meaningfulEmails =
            new HashSet<>();
        final Set<LogicalKey> distinctOrders =
            new HashSet<>();

        void add(Order order) {
            rows = Math.addExact(rows,1L);

            if (order.status().equals("SETTLED")) {
                settled = Math.addExact(settled,1L);
            } else {
                cancelled = Math.addExact(cancelled,1L);
            }

            distinctOrders.add(key(order));

            String customer = order.customer();
            String customerReason =
                customerMissingReason(customer);
            boolean missCustomer =
                !customerReason.equals("PRESENT");

            if (customer == null) {
                customerNull++;
            } else {
                customerSqlNonNull++;
                rawDistinctCustomers.add(customer);
            }

            if (customerReason.equals("EMPTY")
                || customerReason.equals("WHITESPACE")) {
                customerBlankOrWhitespace++;
            }
            if (customerReason.equals("SENTINEL")) {
                customerSentinel++;
            }

            if (missCustomer) {
                customerMissing++;
            } else {
                customerPresent++;
                meaningfulCustomers.add(
                    cleanCustomer(customer)
                );
            }

            String email = order.email();
            if (email == null) {
                emailNull++;
            } else {
                rawDistinctEmails.add(email);
            }

            boolean missEmail = emailMissing(email);
            if (missEmail) {
                emailMissingCount++;
            } else {
                emailPresent++;
                String norm = cleanEmail(email);
                meaningfulEmails.add(norm);
                if (EMAIL_FORMAT.matcher(norm).matches()) {
                    emailFormatValid++;
                } else {
                    emailFormatInvalid++;
                }
            }

            boolean missAmount = order.amount() == null;
            if (missAmount) {
                amountMissing++;
            } else {
                amountNonNull++;
                amountSum = amountSum.add(order.amount());
                if (order.amount().signum() == 0) {
                    amountZero++;
                } else if (order.amount().signum() < 0) {
                    amountNegative++;
                }
            }

            int missed =
                (missCustomer ? 1 : 0)
                + (missEmail ? 1 : 0)
                + (missAmount ? 1 : 0);

            missingCells += missed;
            if (missed >= 1) rowsAnyMissing++;
            if (missed >= 2) rowsTwoOrMoreMissing++;

            if (order.status().equals("SETTLED")) {
                if (missCustomer) settledCustomerMissing++;
                if (missEmail) settledEmailMissing++;
                if (missAmount) settledAmountMissing++;
            }
        }
    }

    static Profile profileOrders(List<Order> orders) {
        Profile out = new Profile();
        for (Order order : orders) {
            out.add(order);
        }
        return out;
    }

    static Profile profileDeliveries(
        List<Delivery> deliveries
    ) {
        Profile out = new Profile();
        for (Delivery delivery : deliveries) {
            out.add(delivery.order());
        }
        return out;
    }

    static Map<Scope,Profile> profilesByScope(
        List<Order> orders
    ) {
        Map<Scope,Profile> result = new HashMap<>();
        for (Order o : orders) {
            result.computeIfAbsent(
                scope(o),unused -> new Profile()
            ).add(o);
        }
        return result;
    }

    static void verifySourceManifest(
        List<Order> source,
        Map<Scope,Set<String>> expected
    ) {
        Map<Scope,Set<String>> unmatched = new HashMap<>();
        for (var entry : expected.entrySet()) {
            unmatched.put(
                entry.getKey(),
                new HashSet<>(entry.getValue())
            );
        }

        for (Order order : source) {
            Set<String> scopeExpected =
                unmatched.get(scope(order));
            expect(
                scopeExpected != null
                    && scopeExpected.remove(order.id()),
                "SOURCE_MISSING_EXTRA_OR_DUPLICATE"
            );
        }

        for (Set<String> remaining : unmatched.values()) {
            expect(
                remaining.isEmpty(),
                "SOURCE_MANIFEST_GAP"
            );
        }
    }

    static Coverage verifyDeliveryCoverage(
        List<Delivery> deliveries,
        Map<Scope,Set<String>> manifest
    ) {
        Set<LogicalKey> expected = new HashSet<>();
        for (var entry : manifest.entrySet()) {
            Scope scope = entry.getKey();
            for (String id : entry.getValue()) {
                expected.add(new LogicalKey(
                    scope.day(),scope.tenant(),id
                ));
            }
        }

        Map<LogicalKey,Integer> seen = new HashMap<>();
        Set<String> deliveryIdentity = new HashSet<>();
        for (Delivery delivery : deliveries) {
            expect(
                deliveryIdentity.add(delivery.deliveryId()),
                "DUPLICATE_PHYSICAL_DELIVERY_ID"
            );
            seen.merge(
                key(delivery.order()),
                1,Math::addExact
            );
        }

        Set<LogicalKey> received =
            new HashSet<>(seen.keySet());

        Set<LogicalKey> missing = new HashSet<>(expected);
        missing.removeAll(received);

        Set<LogicalKey> unexpected = new HashSet<>(received);
        unexpected.removeAll(expected);

        Set<LogicalKey> duplicated = new HashSet<>();
        for (var entry : seen.entrySet()) {
            if (entry.getValue() > 1) {
                duplicated.add(entry.getKey());
            }
        }

        return new Coverage(
            deliveries.size(),received.size(),
            expected.size(),expected.size()-missing.size(),
            Set.copyOf(missing),
            Set.copyOf(unexpected),
            Set.copyOf(duplicated)
        );
    }

    static String percent(long numerator,long denominator) {
        if (denominator==0) return "NO_POPULATION";
        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    static void verifyScope(
        Map<Scope,Profile> scopes,
        String day,String tenant,
        long expectedRows,long missingCustomer,
        long missingEmail,long missingAmount
    ) {
        Profile p = scopes.get(
            new Scope(LocalDate.parse(day),tenant)
        );
        expect(p!=null,"SCOPE_NOT_FOUND");
        expect(
            p.rows==expectedRows
                && p.customerMissing==missingCustomer
                && p.emailMissingCount==missingEmail
                && p.amountMissing==missingAmount
                && p.meaningfulCustomers.size()==2,
            "SCOPE_GOLDEN_"+day+"_"+tenant
        );
    }

    public static void main(String[] args) {
        List<Order> source = sourceSnapshot();
        List<Delivery> raw = rawDeliveries(source);

        Map<Scope,Set<String>> expected = manifest();
        verifySourceManifest(source,expected);

        Profile s = profileOrders(source);
        Profile r = profileDeliveries(raw);

        expect(
            s.rows==24 && s.settled==20
                && s.cancelled==4
                && s.distinctOrders.size()==24,
            "SOURCE_ROW_GRAIN"
        );

        expect(
            s.customerNull==3
                && s.customerBlankOrWhitespace==3
                && s.customerSentinel==1
                && s.customerMissing==7
                && s.customerSqlNonNull==21
                && s.customerPresent==17
                && s.rawDistinctCustomers.size()==7
                && s.meaningfulCustomers.size()==4,
            "SOURCE_CUSTOMER_COUNTS"
        );

        expect(
            s.emailNull==4
                && s.emailMissingCount==6
                && s.emailPresent==18
                && s.emailFormatValid==17
                && s.emailFormatInvalid==1
                && s.rawDistinctEmails.size()==20,
            "SOURCE_EMAIL_COUNTS"
        );

        expect(
            s.amountMissing==2
                && s.amountNonNull==22
                && s.amountZero==1
                && s.amountNegative==1
                && s.amountSum.compareTo(
                    vnd(24750000)
                )==0,
            "SOURCE_AMOUNT_COUNTS"
        );

        expect(
            s.rowsAnyMissing==14
                && s.rowsTwoOrMoreMissing==1
                && s.missingCells==15
                && s.settledCustomerMissing==7
                && s.settledEmailMissing==5
                && s.settledAmountMissing==2,
            "SOURCE_MISSING_UNITS"
        );

        expect(
            r.rows==25
                && r.distinctOrders.size()==23
                && r.customerSqlNonNull==22
                && r.customerMissing==8
                && r.rawDistinctCustomers.size()==7
                && r.meaningfulCustomers.size()==4
                && r.emailMissingCount==5
                && r.amountMissing==2
                && r.amountSum.compareTo(
                    vnd(24640000)
                )==0,
            "RAW_PHYSICAL_PROFILE"
        );

        var sourceScopes = profilesByScope(source);
        verifyScope(
            sourceScopes,"2026-12-09","A",6,2,2,1
        );
        verifyScope(
            sourceScopes,"2026-12-09","B",6,1,1,0
        );
        verifyScope(
            sourceScopes,"2026-12-10","A",6,2,1,1
        );
        verifyScope(
            sourceScopes,"2026-12-10","B",6,2,2,0
        );

        Coverage coverage =
            verifyDeliveryCoverage(raw,expected);

        expect(
            coverage.physicalRows()==25
                && coverage.distinctDelivered()==23
                && coverage.expectedRows()==24
                && coverage.receivedExpected()==22
                && coverage.missing().size()==2
                && coverage.unexpected().size()==1
                && coverage.duplicated().size()==2,
            "SOURCE_DELIVERY_RECONCILIATION"
        );

        expect(
            coverage.missing().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-09"),"B","E08"
                )
            ) && coverage.missing().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-10"),"B","E22"
                )
            ) && coverage.unexpected().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-10"),"B","E99"
                )
            ) && coverage.duplicated().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-09"),"A","E05"
                )
            ) && coverage.duplicated().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-10"),"A","E14"
                )
            ),
            "EXACT_SOURCE_ID_SETS"
        );

        expect(
            percent(s.customerMissing,s.rows)
                .equals("29.17%")
                && percent(r.customerMissing,r.rows)
                    .equals("32.00%")
                && percent(
                    s.settledCustomerMissing,s.settled
                ).equals("35.00%")
                && percent(0,0).equals("NO_POPULATION"),
            "PERCENTAGE_DENOMINATOR"
        );

        System.out.printf(
            Locale.ROOT,
            "SOURCE ROWS=%d SETTLED=%d CANCELLED=%d "
            +"DISTINCT_ORDER_IDS=%d%n",
            s.rows,s.settled,s.cancelled,
            s.distinctOrders.size()
        );

        System.out.printf(
            Locale.ROOT,
            "SOURCE CUSTOMER SQL_NONNULL=%d RAW_DISTINCT=%d "
            +"CLEAN_DISTINCT=%d MISSING=%d RATE=%s%n",
            s.customerSqlNonNull,
            s.rawDistinctCustomers.size(),
            s.meaningfulCustomers.size(),
            s.customerMissing,
            percent(s.customerMissing,s.rows)
        );

        System.out.printf(
            Locale.ROOT,
            "SOURCE EMAIL MISSING=%d FORMAT_VALID=%d "
            +"BAD_FORMAT=%d AMOUNT_MISSING=%d "
            +"AMOUNT_SUM_VND=%s%n",
            s.emailMissingCount,
            s.emailFormatValid,s.emailFormatInvalid,
            s.amountMissing,s.amountSum.toPlainString()
        );

        System.out.printf(
            Locale.ROOT,
            "RAW PHYSICAL=%d DISTINCT_DELIVERED=%d "
            +"RECEIVED_EXPECTED=%d/%d MISSING=%d "
            +"EXTRA=%d DUP_GROUPS=%d%n",
            coverage.physicalRows(),
            coverage.distinctDelivered(),
            coverage.receivedExpected(),
            coverage.expectedRows(),
            coverage.missing().size(),
            coverage.unexpected().size(),
            coverage.duplicated().size()
        );

        System.out.printf(
            Locale.ROOT,
            "RAW CUSTOMER_MISSING=%d RATE=%s "
            +"EMAIL_MISSING=%d AMOUNT_SUM_VND=%s%n",
            r.customerMissing,
            percent(r.customerMissing,r.rows),
            r.emailMissingCount,r.amountSum.toPlainString()
        );

        System.out.printf(
            Locale.ROOT,
            "SETTLED CUSTOMER_REQUIRED_MISSING=%d/%d RATE=%s%n",
            s.settledCustomerMissing,s.settled,
            percent(s.settledCustomerMissing,s.settled)
        );

        System.out.println("ALL_PROFILING_ASSERTIONS_PASS");
    }
}
~~~

### 12.1. Đầu ra Java kỳ vọng

~~~text
SOURCE ROWS=24 SETTLED=20 CANCELLED=4 DISTINCT_ORDER_IDS=24
SOURCE CUSTOMER SQL_NONNULL=21 RAW_DISTINCT=7 CLEAN_DISTINCT=4 MISSING=7 RATE=29.17%
SOURCE EMAIL MISSING=6 FORMAT_VALID=17 BAD_FORMAT=1 AMOUNT_MISSING=2 AMOUNT_SUM_VND=24750000
RAW PHYSICAL=25 DISTINCT_DELIVERED=23 RECEIVED_EXPECTED=22/24 MISSING=2 EXTRA=1 DUP_GROUPS=2
RAW CUSTOMER_MISSING=8 RATE=32.00% EMAIL_MISSING=5 AMOUNT_SUM_VND=24640000
SETTLED CUSTOMER_REQUIRED_MISSING=7/20 RATE=35.00%
ALL_PROFILING_ASSERTIONS_PASS
~~~

Có thể biên dịch/chạy trong môi trường Java 17 thử nghiệm bằng:

~~~text
javac -encoding UTF-8 RowDistinctMissingProfile.java
java RowDistinctMissingProfile
~~~

**Ý nghĩa kiểm tra:** Java tái tạo fixture và đối chiếu các mốc kỳ vọng bằng assertions, chứ không kết nối nguồn thật hoặc chạy SQL. Các số khớp trong hai implementation là **cross-check logic của bài học**, không tự chứng minh đã có business truth hay tài liệu đã qua QA chuyên môn.

### 12.2. Những điểm SQL và Java phải thống nhất

| Chủ đề | PostgreSQL | Java 17 | Điều kiện sử dụng |
| --- | --- | --- | --- |
| SQL NULL | `IS NULL` | `==null` | Không nhầm với empty. |
| Blank | `BTRIM(x)=''` | `strip().isEmpty()` | Định nghĩa Unicode cần golden tests. |
| Placeholder | `UPPER(BTRIM(x))='UNKNOWN'` | `equalsIgnoreCase("UNKNOWN")` | Chỉ áp dụng khi được owner duyệt. |
| Exact distinct | `COUNT(DISTINCT x)` | `HashSet<String>` | Loại NULL khi thích hợp. |
| Distinct key namespace | GROUP BY composite key | `LogicalKey` record | Giữ tenant/ngày/source identity. |
| Tỷ lệ phần trăm | `ROUND(...,2)` | `BigDecimal` half-up | Lưu tử số và mẫu số. |
| SQL numeric amount | `numeric(16,0)` | `BigDecimal` | Không dùng floating point cho tiền. |
| Missing count | `COUNT(*) FILTER` | Counter với predicate | Cùng population/applicability. |
| Missing source ID | `EXCEPT` exact key sets | Set difference | Không suy từ NULL fields. |
| Duplicate deliveries | `GROUP BY logical key` | `Map<LogicalKey,Integer>` | Không cộng retry vào logical rows. |

Trong fixture, email/domain là dữ liệu giả và normalization chỉ thử trên ASCII. Với Unicode whitespace/Unicode case folding, `BTRIM` và `String.strip()` có thể không tương đương; hệ thật cần test song ngữ/Unicode cụ thể và version hóa chuẩn hóa.

---

## 13. SQL assertions và golden test cho fixture

### 13.1. Assertion không chỉ kiểm báo cáo “trông hợp lý”

Sau khi chạy đủ các khối SQL, kiểm một lần trên **các bảng TEMP và view đã tạo**:

~~~sql
DO $$
DECLARE
    src RECORD;
    raw RECORD;
    missing_expected bigint;
    unexpected_raw bigint;
    duplicated_raw bigint;
BEGIN
    SELECT
        COUNT(*) AS n_rows,
        COUNT(DISTINCT order_id) AS n_distinct_orders,
        COUNT(customer_id) AS customer_sql_nonnull,
        COUNT(DISTINCT customer_id) AS customer_raw_distinct,
        COUNT(DISTINCT customer_clean)
            AS customer_clean_distinct,
        COUNT(*) FILTER (
            WHERE customer_is_missing
        ) AS customer_missing,
        COUNT(*) FILTER (
            WHERE email_is_missing
        ) AS email_missing,
        COUNT(*) FILTER (
            WHERE amount_is_missing
        ) AS amount_missing,
        COALESCE(SUM(amount_vnd),0) AS amount_total
    INTO src
    FROM dq_profile_normalized
    WHERE population='SOURCE';

    SELECT
        COUNT(*) AS n_rows,
        COUNT(DISTINCT order_id) AS n_distinct_orders,
        COUNT(*) FILTER (
            WHERE customer_is_missing
        ) AS customer_missing,
        COUNT(*) FILTER (
            WHERE email_is_missing
        ) AS email_missing,
        COALESCE(SUM(amount_vnd),0) AS amount_total
    INTO raw
    FROM dq_profile_normalized
    WHERE population='RAW_DELIVERY';

    SELECT COUNT(*)
    INTO missing_expected
    FROM (
        SELECT * FROM dq_expected_keys
        EXCEPT SELECT * FROM dq_delivered_keys
    ) keys;

    SELECT COUNT(*)
    INTO unexpected_raw
    FROM (
        SELECT * FROM dq_delivered_keys
        EXCEPT SELECT * FROM dq_expected_keys
    ) keys;

    SELECT COUNT(*)
    INTO duplicated_raw
    FROM (
        SELECT
            source_snapshot_id,business_date,
            tenant_id,order_id
        FROM dq_raw_deliveries
        GROUP BY
            source_snapshot_id,business_date,
            tenant_id,order_id
        HAVING COUNT(*)>1
    ) duplicate_groups;

    IF src.n_rows<>24
       OR src.n_distinct_orders<>24
       OR src.customer_sql_nonnull<>21
       OR src.customer_raw_distinct<>7
       OR src.customer_clean_distinct<>4
       OR src.customer_missing<>7
       OR src.email_missing<>6
       OR src.amount_missing<>2
       OR src.amount_total<>24750000 THEN
        RAISE EXCEPTION
            'SOURCE profiling fixture invariant failed';
    END IF;

    IF raw.n_rows<>25
       OR raw.n_distinct_orders<>23
       OR raw.customer_missing<>8
       OR raw.email_missing<>5
       OR raw.amount_total<>24640000
       OR missing_expected<>2
       OR unexpected_raw<>1
       OR duplicated_raw<>2 THEN
        RAISE EXCEPTION
            'RAW delivery/manifest fixture invariant failed';
    END IF;

    RAISE NOTICE
        'ALL_PROFILING_SQL_FIXTURE_ASSERTIONS_PASS';
END $$;
~~~

**Không hardcode các con số này vào production gate.** Các assertions trên xác nhận mô hình **fixture giả lập**, không thay source manifest/offset attestation, chính sách version, độc lập của business truth hay consumer approvals trong hệ thống thực.

### 13.2. Golden cases bắt buộc

| Case | Điều kiểm | Kỳ vọng |
| --- | --- | --- |
| G01 | Authoritative logical rows | **24** |
| G02 | Source distinct logical order IDs | **24** |
| G03 | Source mỗi ngày/tenant | **6** |
| G04 | SETTLED / CANCELLED | **20 / 4** |
| G05 | Source SQL `COUNT(customer_id)` | **21** |
| G06 | Source `COUNT(DISTINCT customer_id)` raw | **7** |
| G07 | Distinct meaningful customer IDs | **4** |
| G08 | SQL NULL customer IDs | **3** |
| G09 | Blank/whitespace customer IDs | **3** |
| G10 | Sentinel customer IDs | **1** |
| G11 | Total customer missing | **7** |
| G12 | Customer meaningful present | **17** |
| G13 | Customer missing share all source | **7/24=29,17%** |
| G14 | Customer required missing SETTLED | **7/20=35,00%** |
| G15 | Source email NULL | **4** |
| G16 | Email missing including blank | **6** |
| G17 | Email present | **18** |
| G18 | Email format valid among present | **17** |
| G19 | Nonmissing email invalid format | **1 (E11)** |
| G20 | Amount NULL | **2 (E04/E17)** |
| G21 | Amount 0 present | **1 (E10)** |
| G22 | Amount negative present | **1 (E21)** |
| G23 | Source `SUM(amount_vnd)` | **24.750.000 VND** |
| G24 | Source W1/A customer missing | **2/6** |
| G25 | Source W1/B customer missing | **1/6** |
| G26 | Source W2/A customer missing | **2/6** |
| G27 | Source W2/B customer missing | **2/6** |
| G28 | Missing customer 09/12 | **3/12=25,00%** |
| G29 | Missing customer 10/12 | **4/12=33,33%** |
| G30 | Source rows with any missing among 3 fields | **14** |
| G31 | Source rows with ≥2 missing fields | **1 (E17)** |
| G32 | Total missing cells among 3 fields | **15** |
| G33 | Raw deliveries physical count | **25** |
| G34 | Raw distinct order IDs | **23** |
| G35 | Raw meaningful distinct customers | **4** |
| G36 | Raw customer missing | **8/25=32,00%** |
| G37 | Raw email missing | **5/25=20,00%** |
| G38 | Raw `SUM(amount_vnd)` | **24.640.000 VND** |
| G39 | Expected source IDs received in raw | **22/24** |
| G40 | Source missing IDs in raw | **E08, E22** |
| G41 | Unexpected raw ID | **E99** |
| G42 | Duplicate delivery groups | **E05, E14** |
| G43 | W2/B raw distinct vs expected | **6=6 nhưng missing E22 và extra E99** |
| G44 | Empty population | Count0, rate **NULL/NO_POPULATION** |
| G45 | Wrong sentinel mapping | Phải bị phát hiện bởi normalization-version test |
| G46 | Incomplete manifest | Không được cấp PASS chỉ từ 0 missing cells |
| G47 | Retry raw E05 | Không được nhân logical business count |
| G48 | Missing customer in unseen E22 | Raw-only profiling không thấy; source/manifest phát hiện |
| G49 | Customer distinct across two days | Không SUM per-scope distinct2+2+2+2 thành8 |
| G50 | Source/quality gate | **HOLD_RECONCILIATION + BLOCK_REQUIRED_FIELD** |

G01–G44 có expected trực tiếp từ fixture; G45–G50 yêu cầu test semantics/fault injection và owner contract trong môi trường phù hợp. Bảng expected **không** là bằng chứng đã compile/chạy SQL/Java hoặc đã kiểm QA học thuật chính thức.

### 13.3. Property tests và metamorphic tests

- **Permutation invariant:** đổi thứ tự nguồn không làm đổi source row/distinct/missing counts.
- **Duplicate delivery:** replay cùng E05 thêm một lần làm raw physical tăng 1, logical expected source vẫn 24, số duplicate physical tăng theo multiplicity.
- **Missing source field vs missing source ID:** sửa E22 customer NULL→B02 ở **nguồn có thẩm quyền** làm customer missing giảm 1 nhưng **không** tự khiến raw nhận E22.
- **Normalization test:** thay `'A01'` bằng `' a01 '` dưới policy TRIM+UPPER không đổi meaningful distinct, nhưng raw distinct có thể đổi.
- **Sentinel test:** đổi policy không coi `UNKNOWN` là missing khiến tử số và denominator đổi; bắt buộc version/policy bridge.
- **Zero-population test:** lọc tenant không tồn tại ⇒ 0 rows và rate NULL, không chia 0.
- **Scope key test:** source order E01 trong tenant khác không tự là duplicate nếu namespace gồm tenant.
- **Partition merge test:** cộng source row counts được nếu partitions disjoint; cộng distinct customer counts **không bảo toàn** khi A01 lặp.
- **NULL value semantics:** đổi email NULL thành `''` làm `COUNT(email)` tăng 1 nhưng missing theo policy **không đổi**.
- **Invalid ≠ missing:** đổi E11 `not-an-email` thành email đúng định dạng không làm missing count giảm, vì nó vốn không missing.
- **Amount zero ≠ NULL:** đổi E10 từ 0 thành NULL làm missing amount tăng 1 và nonpositive-present giảm 1.
- **Manifest gap:** bỏ toàn partition raw có thể làm missing percentage raw “đẹp lên”; source coverage phải HOLD.
- **Raw extra swap:** thay E22 bằng E99 giữ raw distinct count trong W2/B; exact ID sets vẫn phát hiện.
- **Late corrections:** tạo snapshot mới, không ghi đè profiling report của snapshot cũ; so cùng normalization/rule policy.
- **Multiple missing fields:** E17 góp hai missing cells nhưng một affected source row.

### 13.4. Mutation tests phải bị bắt

1. Thay `COUNT(*)` bằng `COUNT(customer_id)` và gọi là row count.
2. Thay normalized missing bằng `customer_id IS NULL` duy nhất.
3. Quên `BTRIM` khiến E09 bị coi present.
4. Quên sentinel khiến E17 bị coi present.
5. Coi `''` là SQL NULL và đếm sai `COUNT(customer_id)`.
6. Coi `COUNT(DISTINCT customer_id)=7` là bảy khách hàng hợp lệ.
7. Cộng distinct2+2+2+2 thành8 toàn nguồn.
8. Chia customer missing7 cho raw25 nhưng gọi là source missing rate.
9. Bỏ filter SETTLED rồi gọi7/24 là required customer failure rate.
10. Tự coi rate0% khi WHERE không có bản ghi.
11. Bỏ E08/E22 khỏi denominator vì raw không thấy.
12. Dùng E99 để “bù” E22 khi raw distinct W2/B bằng6.
13. Tính retry E05/E14 như business orders mới.
14. Đếm E17 hai lần trong affected source row count.
15. Gắn email invalid E11 vào missing count không có policy.
16. Đếm E10 amount0 là missing thay vì present-invalid.
17. Lấy `SUM(amount)` làm bằng chứng tất cả expected IDs đúng.
18. Bỏ tenant/business day khỏi key khi so source manifest.
19. Lấy `AVG(scope percent)` làm global rate khi populations khác cỡ.
20. Gắn customer ID/email thật vào time-series metric labels.
21. Dùng approximate distinct để chứng minh không có duplicate hard rule.
22. Đổi normalization policy mà không tạo report version mới.
23. So source ngày chưa final với ngày đã final và kết luận xu hướng.
24. Với Java, `groupingBy(...,toList())` trên 100 triệu rows nhưng gọi RAM bounded.
25. Khi memory budget vượt, silently drop keys để metric còn đẹp.
26. Sau retry/crash, merge một source partition hai lần và double count.

---

## 14. Runbook khi chỉ số profiling có vẻ mâu thuẫn

### 14.1. Incident A — Số raw distinct “đủ”, nhưng consumer thiếu E22

**Dấu hiệu:** tenant B/ngày10 có raw distinct=6 và manifest expected=6.

1. Xác minh source snapshot, manifest final và tenant/date timezone.
2. So exact `(business_date,tenant_id,order_id)` sets; có **E22 missing, E99 unexpected**.
3. Kiểm source E22 có customer NULL; raw-only profile sẽ không thể thấy giá trị thiếu ấy.
4. Không tăng expected count thêm E99, không tự tạo record E22.
5. HOLD publication, điều tra source offset và consumer impact.
6. Replay E22 theo authoritative revision, cô lập E99, giữ raw audit.
7. Dựng lại logical projection, đối soát IDs, values và customer missing count.
8. Duy trì metric source coverage và field completeness riêng.
9. Ghi sự cố, owner, corrected revision và consumer ACK.
10. Chỉ mở gate khi source/quality requirements đều thỏa.

### 14.2. Incident B — Email missing “giảm” từ25% xuống20%

**Dấu hiệu:** dashboard chuyển từ source `6/24` sang raw `5/25` nhưng không ghi population.

1. Đọc metadata `population`: SOURCE hay RAW_DELIVERY?
2. Xác minh grain: 24 canonical vs 25 physical deliveries.
3. E08 có email NULL nhưng chưa đến raw; hai retries làm mẫu số raw thay đổi.
4. Không báo “cải thiện chất lượng” khi chỉ đổi tập quan sát.
5. Chốt source snapshot và normalization version.
6. Dùng same-grain/same-population metrics để so đúng kỳ.
7. Nếu nguồn vẫn có 6 missing, giữ cảnh báo.
8. Sửa dashboard labels/mẫu số; kiểm SLA cho missing source.
9. Thêm golden test “raw missing nhỏ hơn source missing không có nghĩa cải thiện”.
10. Sau correction thực sự, lưu source/report revision mới.

### 14.3. Incident C — Cardinality customer tăng gấp đôi sau deploy

**Dấu hiệu:** raw distinct từ4 lên7 hoặc nhiều hơn.

1. Kiểm cột được dùng: `customer_id` raw hay `customer_clean`?
2. Kiểm NULL/empty/whitespace/sentinel được xử lý không.
3. So normalization policy version, case/Unicode rules.
4. Kiểm producer mới gửi `' a01 '` hoặc alias.
5. Tách **giá trị thật mới** khỏi lỗi biểu diễn.
6. Chạy fixed-policy replay trên hai snapshot nếu so drift.
7. Nếu cardinality cao làm đầy RAM, xem exact set vs sketch/external state.
8. Không tự xóa raw evidence, không xóa giá trị hợp lệ chỉ để giảm distinct.
9. Giao owner xác nhận code list/sentinel.
10. Report raw và normalized distinct song song, có version.
### 14.4. Incident D — Profiling job chạy thành công nhưng không có rows

1. Kiểm source manifest `expected_count`: có thực sự bằng0 không?
2. Nếu expected>0 mà observed0, đây là **source gap** (HOLD), không phải 0% missing.
3. Kiểm partition/day, timezone, tenant filter, source cursor, CDC offsets.
4. Kiểm table permissions hoặc query timeout có làm query trả rỗng giả không.
5. Kiểm `COUNT(*)=0` và `missing_pct=NULL`, không coalesce thành0.
6. Nếu thật sự expected0 được owner xác nhận, ghi `EMPTY_EXPECTED`, không gọi chất lượng 100%.
7. Khi dữ liệu đến lại, re-run profiling với source version đúng.
8. Kiểm producer/customer completeness và duplicate.
9. Thông báo consumer nếu cutoff bị trễ.
10. Giữ incident timeline và audit.

### 14.5. Incident E — SQL và Java trả missing khác nhau

1. Kiểm có chạy cùng source snapshot/tenant/date không.
2. Kiểm cả hai cùng dùng `NULL/empty/whitespace/UNKNOWN`.
3. So `BTRIM` của PostgreSQL với `String.strip()` Java khi có Unicode.
4. So `COUNT(column)` bỏ NULL và Java nonnull counter.
5. So distinct set Java có loại NULL trước khi add không.
6. So normalization `UPPER` và Locale; Unicode case folding có thể khác.
7. So denominator eligible và status CANCELLED.
8. So source refs/record IDs bị thiếu/extra.
9. Tạo golden rows ở các ranh giới và có kết quả owner xác nhận.
10. Dừng publication nếu rule parity materially sai.

---

## 15. Giám sát lâu dài: metric, cảnh báo và xu hướng

### 15.1. Không báo cáo chỉ một con số phần trăm

Một dashboard vận hành nên cho phép drill down từ global xuống **source snapshot → ngày → tenant → trạng thái → field**:

| Layer | Metric quan trọng | Mục đích |
| --- | --- | --- |
| **Manifest** | Expected source IDs, finalized partitions | Biết denominator có đáng tin. |
| **Ingestion** | Raw physical deliveries, distinct delivered keys | Phát hiện retries và missing/extra keys. |
| **Coverage** | Exact expected received, missing/extra IDs | Không nhầm row count với source completeness. |
| **Field profiling** | Missing NULL/blank/sentinel, meaningful nonmissing, distinct | Định lượng dữ liệu thiếu và phân bố. |
| **Validity** | Nonpositive amount, invalid email syntax, invalid domain | Không coi mọi nonmissing đều hợp lệ. |
| **Rule eligibility** | SETTLED / CANCELLED và required denominator | Phân biệt N/A với FAIL. |
| **Trends** | Missing share theo kỳ/scope, source state, policy version | Phát hiện drift thật. |
| **Remediation** | Quarantine/open issues/recheck coverage | Kiểm soát dữ liệu lỗi. |
| **Consumers** | Publish revision, ACK, rollback pointer | Không đóng incident trước khi downstream đúng. |
| **Resources** | Cardinality groups, memory, spill, runtime, late queue | Giữ hệ thống ổn định khi scale. |

Một heatmap missing theo field×tenant có thể hữu ích, nhưng phải hiển thị số **eligible rows**: 50% trên 2 records không có cùng độ tin cậy với 50% trên 2 triệu records.

### 15.2. Chọn ngưỡng khi biết mẫu số

Ví dụ một cảnh báo `customer_missing_share>20%`:
- Ngày 09/12 có **3/12=25%** ⇒ cảnh báo trên source.
- Ngày 10/12 có **4/12=33,33%** ⇒ cảnh báo trên source.
- Nếu ngày mới chỉ có **2/12 expected IDs** đến raw, không so trực tiếp với ngày final: cần `HOLD_INCOMPLETE` trước.
- Nếu scope trống nhưng manifest expected0 và đã final, báo `EMPTY_EXPECTED`, không coi quality 100%.
- Nếu business thay rule `UNKNOWN` có phải missing không, metric version phải đổi; không ghép chuỗi trend khác semantics.

Alert tốt không chỉ phát thông báo mà phải kèm **scope, numerator, denominator, source snapshot, policy version, severity, owner và evidence ref**.

### 15.3. Kiểm soát thay đổi trong source và schema

Một producer có thể đổi từ `NULL` sang chuỗi `'N/A'`; `COUNT(customer_id)` sẽ tăng nhưng completeness thật không cải thiện. Quản trị một thay đổi như vậy bằng:

1. Source contract/schema change có version.
2. Semantic review về `N/A` là placeholder hay giá trị hợp lệ.
3. Golden samples cho SQL/Java normalizer.
4. Preview impact trên missing numerator/denominator và distinct counts.
5. Rule/policy version mới nếu semantics thay đổi.
6. Replay so hai phiên bản trên cùng snapshot để không ngụy tạo xu hướng.
7. Owner approval cho quality gate và consumer contract.
8. Triển khai canary, monitor và rollback pointer.
9. Giữ kết quả profiling lịch sử immutable.
10. Cập nhật runbook và alert thresholds nếu được duyệt.

### 15.4. Không để cardinality làm nổ telemetry

**Không sử dụng `customer_id,contact_email,order_id,raw_payload`** làm metric labels trực tiếp. Chúng có thể mang PII và gây hàng triệu time-series. Thay vào đó, giới hạn labels theo **dataset, bounded tenant group, business_date bucket, field_name, rule_version, status**; nếu tenant count quá lớn, sử dụng drilldown có phân quyền thay vì tạo mọi tenant label trong hệ giám sát. Bằng chứng bản ghi riêng dùng opaque IDs và ACL.

---

## 16. Bài tập thực hành

Dùng các bảng `dq_source_orders, dq_source_manifest, dq_raw_deliveries, dq_profile_normalized, dq_expected_keys, dq_delivered_keys` và lớp Java `RowDistinctMissingProfile`. Với bài mutation, hãy thao tác trên **bản sao thử nghiệm hoặc CTE** rồi khôi phục fixture trước khi so golden outputs. Không yêu cầu dùng dữ liệu thật.

### 16.1. Phân biệt đơn vị đếm và distinct

1. **Khái niệm:** phân biệt physical delivery, logical order, customer distinct và expected source ID.
2. **SQL:** `COUNT(*)` khác `COUNT(customer_id)` khi nào?
3. **NULL:** vì sao `COUNT(DISTINCT customer_id)` không đếm NULL?
4. **Empty:** vì sao `''` vẫn góp vào `COUNT(customer_id)`?
5. **Whitespace:** vì sao `'   '` không tự được SQL coi là NULL?
6. **Sentinel:** tại sao `'UNKNOWN'` chỉ được coi là missing khi business contract quy định?
7. **Raw distinct:** đếm distinct raw customer values trên nguồn.
8. **Meaningful distinct:** đếm distinct khách sau normalization.
9. **Distinct by scope:** vì sao không lấy 2+2+2+2=8 khách toàn nguồn?
10. **Grain:** vì sao `COUNT(DISTINCT order_id)` trong raw chưa đảm bảo không có retry?
11. **Identity:** nếu order_id tái sử dụng giữa hai tenant, khóa đúng là gì?
12. **Metrics:** `COUNT(1)` có luôn nhanh hơn `COUNT(*)` không?

### 16.2. Định nghĩa missing và phạm vi

13. **Missing customer:** liệt kê đầy đủ bảy IDs và các loại missing reason.
14. **Missing email:** liệt kê sáu IDs và phân biệt E11.
15. **Missing amount:** những ID nào NULL? E10 và E21 khác gì?
16. **Formula:** tính missing customer share trên toàn nguồn.
17. **Formula:** tính missing customer share trên SETTLED.
18. **Eligible:** vì sao CANCELLED không nằm trong required customer denominator?
19. **Null count:** từ `COUNT(*)` và `COUNT(customer_id)` tính bao nhiêu SQL NULL.
20. **Normalization:** viết CASE tạo customer_clean và nêu cách version hóa.
21. **Multiple fields:** vì sao 15 missing cells không phải 15 affected orders?
22. **Zero population:** WHERE tenant không tồn tại cần trả rate gì?
23. **Email format:** E11 có là missing không? Nó thuộc nhóm validation nào?
24. **Unicode:** vì sao `BTRIM` và `strip()` cần parity tests?

### 16.3. Tính và đối chiếu số liệu thực tế

25. **Source count:** có bao nhiêu logical source orders và SETTLED/CANCELLED?
26. **Scope:** mỗi ngày/tenant có bao nhiêu source rows?
27. **Day trend:** tỷ lệ thiếu customer của hai ngày là bao nhiêu?
28. **Source distinct:** `COUNT(DISTINCT order_id)` bằng mấy?
29. **Source email:** có bao nhiêu email nonmissing và format-valid?
30. **Source amount:** số NULL, zero, negative và tổng amount theo fixture?
31. **Raw count:** tại sao raw có 25 physical rows?
32. **Raw distinct:** tại sao raw chỉ có 23 distinct order IDs?
33. **Missing source:** source IDs nào chưa có raw delivery?
34. **Unexpected:** ID nào có trong raw nhưng không có manifest?
35. **Retry:** delivery keys nào có multiplicity >1?
36. **Source coverage:** tính 22/24 và kết luận về pipeline.
37. **W2/B trap:** tại sao raw distinct=expected=6 vẫn sai?
38. **Raw missing:** tính tỷ lệ customer missing trong raw.
39. **Raw email:** tại sao missing email ít hơn source?
40. **Amount comparison:** tính chênh giữa raw và source totals, và giải thích vì sao tổng gần khớp không chứng minh đúng.

### 16.4. Hệ thống, kiểm thử và quality gate

41. **Java:** chương trình dùng cấu trúc gì để đếm exact distinct?
42. **Memory:** nếu `K≈N`, dùng `HashSet` cho hàng trăm triệu IDs có rủi ro gì?
43. **Approximation:** khi nào có thể sử dụng HLL, khi nào không?
44. **Gate:** kết quả `delivery_gate` và `field_gate` của fixture?
45. **Counter:** vì sao `COUNT(DISTINCT customer_id)=4` không phải quality PASS?
46. **Correction:** nếu E22 được nhận lại raw nhưng customer vẫn NULL, metric nào thay đổi?
47. **Retry fault:** nếu E05 retry thêm lần nữa, số physical và logical tăng thế nào?
48. **Policy change:** nếu `'UNKNOWN'` trở thành giá trị customer ID hợp lệ, cần làm gì với trend?
49. **Operations:** đề xuất cảnh báo phù hợp cho nhóm W2/B thiếu E22.
50. **Capstone:** thiết kế một pipeline profiling cho 20 triệu records/ngày, nhiều tenants, source manifest độc lập, SQL/Java parity, bounded memory, PII security, retry, data corrections, per-field missing rates, exact/approx distinct và quality gate; chỉ rõ khi nào HOLD.

---

## 17. Đáp án đối chiếu và nguyên tắc giải

### 17.1. Số liệu tổng hợp có thể tính bằng tay

| Chỉ số | Nguồn authoritative | Raw deliveries |
| --- | ---: | ---: |
| Rows | **24** | **25** |
| Distinct order IDs | **24** | **23** |
| Customer SQL non-NULL | **21** | **22** |
| Raw distinct customer values | **7** | **7** |
| Meaningful distinct customers | **4** | **4** |
| Customer missing | **7** | **8** |
| Customer missing rate | **29,17%** | **32,00%** |
| Email missing | **6** | **5** |
| Email missing rate | **25,00%** | **20,00%** |
| Amount missing | **2** | **2** |
| Amount sum (VND) | **24.750.000** | **24.640.000** |

**Nguồn có 24 rows / 20 SETTLED / 4 CANCELLED.** Customer missing source là **E03, E05, E09, E14, E17, E19, E22**: 3 SQL NULL (E03/E14/E22), 2 empty (E05/E19), 1 whitespace (E09), 1 sentinel (E17). `COUNT(customer_id)=21` chỉ loại ba NULL, trong khi normalized meaningful present=17.

**Email missing:** E02/E06/E08/E16/E20/E23. Có 18 email nonmissing, 17 match regex minh họa, E11 không missing nhưng không hợp lệ về syntax. **Amount NULL:** E04/E17; **amount0:** E10; **amount âm:** E21. Đây là tính đầy đủ khác tính hợp lệ.

### 17.2. Theo scope và theo ngày

| Scope | Source rows | Customer missing | Email missing | Amount missing |
| --- | ---: | ---: | ---: | ---: |
| 09/12 A | **6** | 2 | 2 | 1 |
| 09/12 B | **6** | 1 | 1 | 0 |
| 10/12 A | **6** | 2 | 1 | 1 |
| 10/12 B | **6** | 2 | 2 | 0 |
| **Tổng** | **24** | **7** | **6** | **2** |

Ngày 09/12 có **3/12=25,00%** customer missing; ngày 10/12 có **4/12=33,33%**. Độ tăng **8,33 điểm phần trăm** chứ không phải “tăng 8,33% tương đối”. Ngày nào cũng có 12 source rows với tỷ trọng tenant 6/6 trong fixture.

**Số ô thiếu** customer7 + email6 + amount2 = **15**, nhưng **14 distinct source orders** có ít nhất một missing field vì E17 góp hai ô. **Customer chỉ bắt buộc với SETTLED** thì tỷ lệ cần xử lý là **7/20=35,00%**, có 4 CANCELLED không thuộc rule.

### 17.3. Source manifest và deliveries

- Expected source IDs **24**; raw physical **25** vì bỏ E08/E22 (−2), thêm retry E05/E14 (+2) và E99 (+1).
- Raw distinct **23** = **22 expected IDs received** + **E99 unexpected**.
- Missing expected: **E08 (09/12 B)** và **E22 (10/12 B)**.
- Duplicate physical keys: **E05 (09/12 A)** và **E14 (10/12 A)**.
- Overall source coverage: **22/24=91,67%**; theo scope W1/A100%, W1/B83,33%, W2/A100%, W2/B83,33%.
- W2/B có **6 raw distinct** gồm E19/E20/E21/E23/E24/E99, nhưng manifest cần E19–E24; thiếu E22 nên count bằng nhau vẫn sai.
- Raw sum **24.640.000** và source sum **24.750.000 VND** chỉ chênh **110.000**; retries, unexpected key và missing records chưa được sửa.

### 17.4. Các câu hỏi có đáp án theo chính sách

**Câu 21:** Missing cells đếm ở grain *(record,field)*; affected records đếm distinct business keys có ít nhất một missing. E17 có hai trường thiếu nhưng chỉ một affected record.

**Câu 22:** `COUNT(*)=0`, `missing_count=0` nhưng `missing_pct=NULL`, báo `NO_POPULATION`. Nếu manifest expected>0 thì **HOLD_SOURCE_GAP**.

**Câu 37:** W2/B nhận 6 IDs khác nhau nhưng một ID không phải expected, vì thế kiểm exact ID set quan trọng hơn so counts.

**Câu 42–43:** Exact `HashSet`/hash state có thể O(K) và K≈N; external key state/sort hoặc sketches nếu monitoring chấp nhận error. Không approximate các hard uniqueness constraints.

**Câu 44:** `delivery_gate=HOLD_RECONCILIATION` vì 2 missing, 1 unexpected, 2 duplicate groups; `field_gate=BLOCK_REQUIRED_FIELD` vì 7 customer missing và 2 amount missing ở 20 SETTLED.

**Câu 46:** Khi E22 được replay đúng vào raw, coverage tăng từ22/24 lên23/24 và missing source IDs giảm còn một (E08), nhưng **source customer missing vẫn7** và **customer ID E22 vẫn cần source correction**; raw missing numerator tăng vì một record thiếu được nhận lại. Replay không đồng nghĩa sửa source truth.

**Câu 47:** Retry E05 thêm một lần ⇒ raw physical từ25→26, nhưng distinct delivered IDs vẫn23 và source logical rows vẫn24; E05 multiplicity tăng từ2→3, số duplicate **groups** vẫn2. Không gọi `+1 physical` là `+1 logical order`.

**Câu 48:** Tạo normalization policy version mới, xác minh thật sự business semantics thay đổi, chạy fixed-policy bridge trên cùng snapshot và giữ báo cáo lịch sử. Nếu `UNKNOWN` giờ là ID hợp lệ, customer missing giảm một ở source (7→6) nhưng đó là **đổi định nghĩa**, không tự là correction nguồn.

**Câu 49:** Alert theo `(date=10/12,tenant=B)`: expected6, received expected5, missing E22, unexpected E99; consumer gate phải HOLD, không dùng raw distinct6 để vượt kiểm.

**Câu 50:** Một thiết kế đủ an toàn phải có source manifest/version, keyspace/offset exact reconciliation, bounded batch/state, approved normalization semantics, preserved raw evidence, distinct strategy phù hợp exact/approx mục tiêu, hard gate, quarantine, audit, consumer correction/ACK và privacy controls.

---

## 18. Bản tóm tắt thực hành và checklist bàn giao

### 18.1. Checklist trước khi tin một kết quả profiling

- [ ] Đã xác định **population**: SOURCE, RAW_DELIVERY, CURRENT_ACCEPTED hay QUARANTINE?
- [ ] Đã xác định **grain**, namespace của business key và snapshot/cutoff?
- [ ] Manifest/source có **finality và exact expected IDs** độc lập?
- [ ] `COUNT(*)` có bao gồm retries/extra IDs không?
- [ ] `COUNT(column)` chỉ đếm non-NULL, có bị hiểu nhầm là nonmissing không?
- [ ] `COUNT(DISTINCT column)` tính trên raw hay normalized value?
- [ ] Có xử lý NULL/empty/whitespace/sentinel theo **field contract**?
- [ ] Mẫu số của `missing rate` là all source hay eligible SETTLED?
- [ ] Trường hợp population rỗng đã thành `NO_POPULATION`, không tự 0%?
- [ ] Missing source record và missing field value đã được báo riêng?
- [ ] Distinct counts giữa partitions có bị SUM sai không?
- [ ] Có phân biệt missing với invalid/incorrect/inconsistent data?
- [ ] Source/normalization/rule versions và as-of đã được lưu?
- [ ] Metric được tính từ canonical source hay raw deliveries? Có sai lệch retry/late?
- [ ] Đã kiểm exact source ID sets ngoài các aggregate counts/sums?
- [ ] Có evidence, owner, quality gate, remediation, audit và consumer approval?
- [ ] Cardinality/resource budgets và PII-safe labels đã được kiểm?
- [ ] SQL/Java parity, golden tests và fault scenarios đã được thiết kế?

### 18.2. Minh họa báo cáo kết thúc buổi thực hành

~~~text
DATA_QUALITY / DATA_PROFILING_LESSON
source_snapshot=SRC-PROFILE-v1
source_population=24
source_settled=20
source_cancelled=4
source_customer_raw_distinct=7
source_customer_meaningful_distinct=4
source_customer_missing=7
source_customer_missing_share=29.17%
source_settled_customer_required_missing=7/20
source_email_missing=6
source_amount_missing=2
source_rows_with_any_missing=14
raw_physical_deliveries=25
raw_distinct_delivered_ids=23
raw_expected_source_ids_received=22/24
raw_missing_source_ids=E08,E22
raw_unexpected_order_ids=E99
raw_duplicate_keys=E05,E14
delivery_gate=HOLD_RECONCILIATION
required_field_gate=BLOCK_REQUIRED_FIELD
release_approval=NOT_GRANTED
~~~

Báo cáo này chỉ mô tả **fixture thực hành**. Không sử dụng làm bằng chứng hệ thống production đang đáp ứng SLA hoặc đã được publish. Các bước kiểm QA học thuật, triển khai thật, xác nhận owner và chạy integration tests cần được thực hiện riêng.

## Ghi nhớ

**Đếm dòng, đếm giá trị khác nhau và tính tỷ lệ thiếu là nền tảng của data profiling, nhưng chỉ có nghĩa khi đúng grain và đúng mẫu số.** `COUNT(*)` đếm các dòng quan sát, `COUNT(column)` bỏ qua SQL NULL, còn `COUNT(DISTINCT column)` đếm giá trị không NULL khác nhau — **không tự loại chuỗi rỗng, khoảng trắng hay placeholder theo nghiệp vụ**. Muốn đo missing phải định nghĩa rõ quy tắc normalization và điều kiện áp dụng, giữ **tử số/mẫu số/version** và phân biệt NULL/blank/sentinel với invalid value. **Missing field trong một record không phải missing record trong pipeline**: cần manifest nguồn độc lập và exact ID-set reconciliation để phát hiện retries, extra keys và partitions bị mất. Với **DATA_QUALITY**, những thống kê cơ bản phải dẫn đến rule có thể kiểm toán, quality gate và xử lý nguồn lỗi, không chỉ một dashboard đẹp.
