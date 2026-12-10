# So sánh dữ liệu trước và sau phép nối để phát hiện nhân dòng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **grain của bảng fact** và grain **kỳ vọng sau JOIN**, thay vì coi tăng số hàng luôn là sai hoặc coi `COUNT(DISTINCT id)` là đủ chứng minh JOIN đúng.
2. Giải thích các trường hợp làm tăng số dòng: khóa bảng phải không duy nhất, lịch sử SCD2 không có điều kiện thời gian, JOIN nhiều bảng con 1:N, JOIN nhiều-nhiều, khóa NULL và điều kiện JOIN thiếu cột.
3. Đo **số hàng, số khóa phân biệt, số lần nhân trên mỗi khóa, tổng tiền/số lượng, tỷ lệ không khớp và provenance** trước và sau phép nối.
4. Viết **PostgreSQL** tái tạo bộ dữ liệu có 9 orders, 11 customer versions, 11 payments; phát hiện phép JOIN không giới hạn tạo 12 hàng và JOIN thêm payments tạo 17 hàng.
5. Đánh giá đúng điều kiện thời gian **nửa mở [valid_from,valid_to)** cho dimension SCD2, phân biệt bản cũ hợp lệ, bản hiệu lực hiện tại và **overlap bất hợp lệ**.
6. Thiết kế cơ chế **fail closed** nếu một order có nhiều hơn một customer version đúng thời điểm, thay vì chọn `ROW_NUMBER()=1` hay `MIN(segment)` một cách không có thẩm quyền.
7. Sử dụng **tiền tổng hợp bảng con theo đúng khóa**, `EXISTS`/semi-join, `LATERAL` kiểm cardinality, uniqueness constraints và evidence để không nhân giá trị fact.
8. Phân biệt `COUNT(*)` với `COUNT(d.reference_key)` trong LEFT JOIN, hiệu ứng lọc ở `WHERE`/`ON`, SQL NULL và missing reference.
9. Tạo **golden tests/reconciliation gates** trên tổng trước/sau, theo source/order, và theo từng rule; đối chiếu kết quả Java 17 với SQL fixtures.
10. Phân tích tác động đến sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, cùng cách ghi error ledger, incident, SLA và chất lượng pipeline.
11. Hiểu cách phân tích `EXPLAIN`, join estimates, skew, index, memory spill và vận hành kiểm tra trên datasets lớn mà không che lỗi bằng `DISTINCT`.
12. Ứng dụng trong dịch vụ **DATA_QUALITY** thông qua profiling, quy tắc/metric, truy vấn SQL/Java, xử lý anomalies và giám sát pipeline.

## 1. Bản chất lỗi nhân dòng: đúng cú pháp SQL chưa chắc đúng grain

Một JOIN không sai chỉ vì trả nhiều dòng hơn nguồn. **Nhân dòng** trở thành vấn đề chất lượng khi output có **nhiều dòng hơn grain/hợp đồng kỳ vọng**, hoặc khi một phép tổng hợp đo trên fact bị lặp theo các bản ghi ở phía phải.

Ví dụ nghiệp vụ:
- `orders`: một hàng cho mỗi `order_id`; `order_amount` là số tiền của **cả đơn**.
- `customer_versions`: một khách hàng có thể có nhiều version theo thời gian; một đơn tại một thời điểm cụ thể nên có **tối đa một version có hiệu lực**.
- `payments`: một đơn có thể có nhiều lần thanh toán; mỗi lần có `payment_id` riêng. **Hai payments cho một đơn là hợp lệ** ở grain payment.

Nếu nối orders với cả customer versions và payments, phép nhân số dòng có thể xảy ra:

\[
\text{rows}_{o}=
\max(1,m_{\text{customer}}(o))\times
\max(1,m_{\text{payment}}(o))
\]

đối với hai LEFT JOIN độc lập theo order, khi các phía phải không có điều kiện phụ làm giảm cặp kết hợp. Đó là **cross-product bên trong mỗi order**, không phải JOIN sai cú pháp.

### 1.1. Ba cấp độ cần phân biệt

| Cấp độ | Câu hỏi | Ví dụ |
|---|---|---|
| **Grain/source contract** | Mỗi hàng đại diện điều gì? | Orders: 1 row/order_id |
| **Cardinality/relationship** | Mỗi order được phép khớp bao nhiêu hàng? | Customer version as-of: 0..1; payments: 0..N |
| **Consumer/output contract** | Kết quả mong muốn ở grain nào? | Order summary: đúng 1 row/order_id |

Một LEFT JOIN payments tạo hai hàng cho một order **không phải lỗi payments** nếu output dự định là transaction-level. Nó là lỗi thiết kế khi sau đó SUM(order_amount) trên grain payment mà không loại bỏ việc lặp fact amount.

### 1.2. Vì sao việc giảm số hàng không tự chứng minh dữ liệu đúng?

- `SELECT DISTINCT` có thể giữ **tổng sai** khi những hàng trùng nhau mang giá trị đã được tính trước; nó cũng có thể mất những bản ghi khác nhau thật sự.
- `COUNT(DISTINCT order_id)` trước và sau vẫn bằng 9, **ngay cả khi số dòng tăng từ 9 lên17**.
- `SUM(DISTINCT order_amount)` không phải biện pháp chung: hai orders khác nhau có thể cùng tiền, nhưng `SUM(DISTINCT)` chỉ cộng một giá trị.
- `ROW_NUMBER() OVER (...) =1` chọn một customer version **không có bằng chứng thẩm quyền** nếu dữ liệu as-of có hai bản đồng thời.
- Một output trở lại 9 hàng sau group/dedup **chưa chứng minh** attribute, reference match, tiền, số lượng và lineage đã được giữ đúng.

Cần so sánh **tại đúng grain**, phân loại trường hợp nhân dòng **expected** và **unexpected**, và giữ bằng chứng nguồn.

## 2. Ba dạng phép nối thường tạo nhân dòng

### 2.1. One-to-one kỳ vọng nhưng phía reference không duy nhất

Ví dụ một bảng `customer_current` đáng lẽ chứa một hàng/C03 nhưng lại có hai hàng cùng khóa. Query:

~~~sql
SELECT *
FROM orders AS o
LEFT JOIN customer_current AS c
  ON o.customer_id = c.customer_id;
~~~

sẽ tạo hai hàng cho order có customer C03. Không có lỗi SQL engine; dữ liệu phía reference vi phạm functional dependency `customer_id -> current_customer_row`.

### 2.2. One-to-many hợp lệ nhưng dùng sai grain tổng hợp

Một order có thể thanh toán thành hai lần. JOIN orders–payments trả hai hàng để biểu diễn **hai payment facts**. Nếu báo cáo dự kiến một hàng/order, hãy:
- Group payments theo order_id trước khi JOIN;
- hoặc trả riêng order fact và payment summary;
- hoặc tính metric trên đúng base table, không cộng `order_amount` ở bảng joined payment grain.

Không xóa các payments hợp lệ để giảm số dòng.

### 2.3. Many-to-many do nối hai bảng child

Order O1003 có hai phiên bản customer phù hợp với JOIN thiếu thời gian, lại có hai payments. JOIN cả hai tạo **4 hàng**, không chỉ 2+2. Nếu hai bảng con đều 1:N, số hàng có thể nhân **m×n** theo khóa.

Một query có filter phù hợp vẫn có thể bị nhân nếu mỗi bảng con còn hơn một hàng cho grain mục tiêu. Khi có nhiều bảng con, **pre-aggregate từng bảng theo đúng fact key** trước khi JOIN là kỹ thuật quan trọng.

## 3. Ba phép đo nền tảng trước và sau JOIN

### 3.1. Bảo toàn số dòng theo grain

Với output kỳ vọng một hàng mỗi order:

\[
N_{\text{output}}\stackrel{?}{=}N_{\text{orders}}
\]

và kiểm per-order:

\[
m(o)=\mathrm{COUNT}(\text{output rows for }o).
\]

Một kết quả tốt cho output one-row-per-order có `m(o)=1` cho mọi expected order, không chỉ total row count đúng. Tổng bằng nhau có thể che việc một order bị mất và một order khác bị nhân đôi.

### 3.2. Bảo toàn khóa và tham chiếu

- Số lượng **distinct primary keys** còn đủ không?
- Có order ID nguồn không xuất hiện trong output không?
- Có order ID output không thuộc nguồn không?
- Một order xuất hiện bao nhiêu lần?
- Có reference match **0/1/>1** tại đúng thời điểm không?
- Có `NULL join key` không? Business policy coi NULL là missing, not applicable hay lỗi validity?
- Reference có những keys không được fact nào sử dụng? Có cần kiểm orphan/right-side excess không?

### 3.3. Bảo toàn đại lượng additive

Với `order_amount` chỉ xuất hiện một lần/order, baseline:

\[
A_{\text{source}}=\sum_{o\in orders}amount(o).
\]

Nếu sau JOIN tại **order grain** có sum cao hơn, đó là tín hiệu nhân dòng. Cần đo:

\[
\Delta A = A_{\text{joined}}-A_{\text{source}}
\]

và chênh từng order để giải thích rõ **đơn nào bị tính hai/bốn lần**. Với `payment_amount`, phải so với **payment source grain** và group đúng theo payment_id/order_id, không giả rằng tổng thanh toán luôn bằng tổng giá trị orders (có thể còn unpaid, partial, refund).

### 3.4. Bảng quy tắc kiểm tra tối thiểu

| SLI/kiểm | Grain | Nếu không đạt |
|---|---|---|
| Base rows vs post-join rows | Dataset/run | Investigate possible fanout |
| Output rows per order_id | Order | Detect m>1 or m=0 |
| Distinct order IDs | Run/partition | Detect missing IDs (nhưng không đủ một mình) |
| Sum order amount before/after | Currency/run/cohort | Monetary fanout |
| Reference matches per order at booked_at | Order | 0=missing, >1=ambiguous |
| Payment rows/count/total per order | Order | Expected 0..N, not necessarily violation |
| LEFT unmatched and null keys | Order/field | Reference completeness/applicability |
| Join selectivity and skew | Source/cohort | Performance + hotspot |
| Evidence FINAL and source snapshots | Window/run | UNKNOWN vs proven PASS |
| Implementation/contract version | Run | Comparable diagnostics |

## 4. Bộ dữ liệu giả lập: facts, SCD2 và payments

### 4.1. Hợp đồng dataset

Bộ dữ liệu **synthetic**, không liên quan production của bất kỳ doanh nghiệp nào.

- **9 orders** có khóa duy nhất; tổng order_amount **1.220 VND** (đơn vị nhỏ có chủ ý để dễ tính).
- **11 customer dimension rows**, với `customer_version_id` là khóa kỹ thuật duy nhất. `customer_id` không unique toàn thời gian.
- **11 payment rows**, mỗi payment ID duy nhất; tổng tiền thanh toán nguồn **1.100 VND**.
- Các orders có `booked_at = 2026-12-09 12:00:00 UTC`.
- Khoảng hiệu lực dimension là **[valid_from, valid_to)**; `valid_to=NULL` nghĩa là open-ended, **không** có nghĩa version bị NULL/không hợp lệ.
- `C02` có **hai phiên bản không chồng** theo thời gian; JOIN không có as-of vẫn nhân dòng, JOIN có as-of chọn đúng một.
- `C03` và `C07` có **hai phiên bản cùng hiệu lực** tại booked_at, là bất thường cardinality cần nghiệp vụ/source owner xác minh.
- `C05` không có reference; một order có customer_id NULL; `C09` là dimension key chưa được order nào tham chiếu.
- `O1001, O1003, O1008` có hai payments thật; việc có hai payment rows **không mặc nhiên** là duplicate/vi phạm.
- Mọi amount/counter ở bài dùng **PostgreSQL NUMERIC** hoặc Java `BigDecimal` khi cần; không dùng `double` để quyết định reconciliation tiền.

### 4.2. Orders ban đầu

| Order | Customer | Amount | Số dimension rows (không lọc thời gian) | Số version đúng as-of | Payments |
|---|---|---:|---:|---:|---:|
| O1001 | C01 | 100 | 1 | 1 | 2 |
| O1002 | C02 | 200 | 2 | 1 | 1 |
| O1003 | C03 | 150 | 2 | 2 | 2 |
| O1004 | C04 | 300 | 1 | 1 | 1 |
| O1005 | C05 | 120 | 0 | 0 | 0 |
| O1006 | C06 | 80 | 1 | 1 | 1 |
| O1007 | NULL | 70 | 0 | 0 | 1 |
| O1008 | C07 | 90 | 2 | 2 | 2 |
| O1009 | C08 | 110 | 1 | 1 | 1 |
| **Tổng** | | **1.220** | **10 matched raw** | **9 matched as-of** | **11 payment rows** |

Trong cột “matched raw/as-of”, đếm **các dòng reference khớp** (có thể hơn một dòng cho một order), không đếm số khách hàng phân biệt. Hai orders O1005 và O1007 không có reference match trong LEFT JOIN.

### 4.3. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart TD
    A["orders: 9 rows / 1,220 VND"] --> B["Baseline metrics by order_id"]
    A --> C["LEFT JOIN customer_versions by customer_id only"]
    D["customer_versions: 11 rows / SCD2"] --> C
    C --> E["12 joined rows / 1,660 VND if SUM(order_amount)"]
    E --> F["LEFT JOIN payments by order_id"]
    P["payments: 11 rows / 1,100 VND"] --> F
    F --> G["17 joined rows / 2,240 VND erroneous SUM(order_amount)"]
    A --> H["As-of reference cardinality per order"]
    D --> H
    H --> I["Status 0 / 1 / greater than 1"]
    P --> J["Preaggregate payments by order_id"]
    A --> K["Protected one-row-per-order result"]
    I --> K
    J --> K
    K --> L["9 rows / 1,220 VND retained; ambiguity flagged"]
    L --> M["Reconciliation, quality gate, ledger"]
~~~

Không được hiểu mũi tên sang 9-row output là dữ liệu reference đã được sửa. Bài chỉ **giữ grain fact và gắn trạng thái**; hai customer keys C03/C07 vẫn cần điều tra trước khi công bố segment tương ứng.

## 5. PostgreSQL: tạo các bảng tạm có thể tái lập

### 5.1. Cách dùng

Các truy vấn dưới hướng tới **PostgreSQL 14+**. Chạy theo thứ tự trong **một database session** vì dùng `TEMP TABLE` và `TEMP VIEW`. Không dùng schema hoặc dữ liệu thật của người học. Không chỉnh dữ liệu trong nguồn production.

### 5.2. Tạo fact orders

~~~sql
CREATE TEMP TABLE dqj_orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT,
    order_amount NUMERIC(12,2) NOT NULL
        CHECK (order_amount>=0),
    booked_at TIMESTAMPTZ NOT NULL,
    CHECK (customer_id IS NULL OR customer_id<>'')
);

INSERT INTO dqj_orders (
    order_id,customer_id,order_amount,booked_at
) VALUES
 ('O1001', 'C01', 100, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1002', 'C02', 200, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1003', 'C03', 150, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1004', 'C04', 300, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1005', 'C05', 120, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1006', 'C06', 80, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1007', NULL, 70, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1008', 'C07', 90, TIMESTAMPTZ '2026-12-09 12:00:00+00'),
 ('O1009', 'C08', 110, TIMESTAMPTZ '2026-12-09 12:00:00+00');
~~~

### 5.3. Tạo dimension SCD2

~~~sql
CREATE TEMP TABLE dqj_customer_versions (
    customer_version_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    segment TEXT NOT NULL,
    source_system TEXT NOT NULL,
    CHECK (valid_to IS NULL OR valid_to>valid_from)
);

INSERT INTO dqj_customer_versions (
    customer_version_id,customer_id,valid_from,valid_to,
    segment,source_system
) VALUES
 ('DV01', 'C01', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV02', 'C02', TIMESTAMPTZ '2026-01-01 00:00:00+00', TIMESTAMPTZ '2026-07-01 00:00:00+00', 'SMB', 'crm'),
 ('DV03', 'C02', TIMESTAMPTZ '2026-07-01 00:00:00+00', NULL, 'ENTERPRISE', 'crm'),
 ('DV04', 'C03', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV05', 'C03', TIMESTAMPTZ '2026-11-01 00:00:00+00', NULL, 'VIP', 'migration'),
 ('DV06', 'C04', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV07', 'C06', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV08', 'C07', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'RETAIL', 'crm'),
 ('DV09', 'C07', TIMESTAMPTZ '2026-10-01 00:00:00+00', NULL, 'LOYAL', 'migration'),
 ('DV10', 'C08', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'SMB', 'crm'),
 ('DV11', 'C09', TIMESTAMPTZ '2026-01-01 00:00:00+00', NULL, 'ORPHAN', 'crm');
~~~

Primary key trên `customer_version_id` **không đảm bảo** một customer chỉ có một version tại cùng thời điểm. Unique trên `customer_id` lại không phù hợp với SCD2. Cần **no-overlap constraint** hoặc validation theo hiệu lực khi triển khai thật.

### 5.4. Tạo payments 1:N

~~~sql
CREATE TEMP TABLE dqj_payments (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES dqj_orders(order_id),
    paid_amount NUMERIC(12,2) NOT NULL
       CHECK (paid_amount>=0),
    paid_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dqj_payments (
    payment_id,order_id,paid_amount,paid_at
) VALUES
 ('P01', 'O1001', 20, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P02', 'O1001', 80, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P03', 'O1002', 200, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P04', 'O1003', 100, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P05', 'O1003', 50, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P06', 'O1004', 300, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P07', 'O1006', 80, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P08', 'O1007', 70, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P09', 'O1008', 40, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P10', 'O1008', 50, TIMESTAMPTZ '2026-12-09 12:05:00+00'),
 ('P11', 'O1009', 110, TIMESTAMPTZ '2026-12-09 12:05:00+00');
~~~

FK tới order là phép bảo vệ child row không mồ côi **trong fixture**. Nó không buộc một order có tối đa một payment; các payments O1001/O1003/O1008 là dữ liệu 1:N hợp lệ.

### 5.5. Đo baseline trước khi có bất kỳ JOIN nào

~~~sql
CREATE TEMP VIEW dqj_baseline AS
SELECT
    COUNT(*) AS source_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS source_order_amount
FROM dqj_orders;

SELECT * FROM dqj_baseline;
~~~

Kỳ vọng:

~~~text
source_rows=9
distinct_orders=9
source_order_amount=1220.00
~~~

Đối chiếu source:
- 11 customer versions, trong đó một row C09 không được orders tham chiếu.
- 11 payments với tổng **1.100 VND**.
- Tất cả order_id uniqueness được bảng nguồn bảo vệ bằng PRIMARY KEY; nhưng output JOIN vẫn có thể nhân nhiều hàng/order.

## 6. JOIN thiếu điều kiện thời gian: nhân dòng lần đầu

### 6.1. Truy vấn nguy hiểm nhưng rất thường gặp

~~~sql
CREATE TEMP VIEW dqj_join_customers_raw AS
SELECT
    o.order_id,o.customer_id,
    o.order_amount,o.booked_at,
    d.customer_version_id,d.segment
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
    ON d.customer_id=o.customer_id;

SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS repeated_order_amount
FROM dqj_join_customers_raw;
~~~

Kỳ vọng:

~~~text
joined_rows=12
distinct_orders=9
repeated_order_amount=1660.00
~~~

Hai order unmatched vẫn có **một** LEFT JOIN output row (với d.* NULL). Các orders có 2 reference versions (C02,C03,C07) tạo thêm mỗi order một hàng.

### 6.2. Tại sao total là 12 thay vì 10?

Số reference rows thực sự khớp orders theo customer ID (không lọc thời gian) là **10**; LEFT JOIN giữ thêm **2 orders không có reference**:

\[
N_{\mathrm{left}}=10+2=12.
\]

Nhưng base có9 rows, nên **3 hàng dư**. Không thể lấy `COUNT(*)` sau LEFT JOIN làm “số reference matches”: nó vẫn đếm row NULL của O1005/O1007.

Dùng:

~~~sql
SELECT
    COUNT(*) AS left_join_output_rows,
    COUNT(customer_version_id) AS matched_reference_rows,
    COUNT(*)-COUNT(customer_version_id) AS no_match_output_rows
FROM dqj_join_customers_raw;
~~~

Kỳ vọng `12,10,2`. Dạng `COUNT(d.customer_version_id)` chỉ đúng vì version ID của phía phải là NOT NULL/PRIMARY KEY. Nếu đếm một cột d có thể NULL thực, sẽ đánh dấu thiếu giả.

### 6.3. Tổng tiền bị nhân ở đâu?

~~~sql
SELECT
    order_id,
    COUNT(*) AS output_rows_for_order,
    SUM(order_amount) AS sum_after_join,
    MAX(order_amount) AS base_amount,
    SUM(order_amount)-MAX(order_amount) AS excess_amount
FROM dqj_join_customers_raw
GROUP BY order_id
HAVING COUNT(*)>1
ORDER BY order_id;
~~~

Kỳ vọng:

| Order | Rows sau JOIN | Base amount | Sum sau JOIN | Dư |
|---|---:|---:|---:|---:|
| O1002 | 2 | 200 | 400 | 200 |
| O1003 | 2 | 150 | 300 | 150 |
| O1008 | 2 | 90 | 180 | 90 |
| **Tổng dư** | **3 rows** | | | **440** |

Vì vậy \(\Delta A=1660-1220=440\). **MAX(order_amount)** chỉ minh họa vì source orders có đúng một amount/order; không phải phép “sửa” số tiền đúng cho một fact bị thiếu hoặc mâu thuẫn nội bộ.

### 6.4. Tính multiplicity per order thay vì chỉ đếm tổng

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    COUNT(d.customer_version_id)
      AS raw_dimension_matches,
    GREATEST(
      1,COUNT(d.customer_version_id)
    ) AS expected_left_rows_given_matches
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
GROUP BY o.order_id,o.customer_id
ORDER BY o.order_id;
~~~

Kết quả này giúp thấy O1002 có **hai phiên bản lịch sử** (có thể hợp lệ theo SCD2), còn O1003/O1008 cũng có hai phiên bản nhưng **phải đánh giá overlap ở thời điểm đặt hàng**. Không gắn mọi lần khớp hai version là lỗi source; lỗi có thể do SQL thiếu as-of.

## 7. JOIN thêm payments: nhiều bảng con nhân chéo

### 7.1. Hai LEFT JOIN độc lập

~~~sql
CREATE TEMP VIEW dqj_join_customers_payments_raw AS
SELECT
    o.order_id,o.customer_id,
    o.order_amount,
    d.customer_version_id,
    p.payment_id,p.paid_amount
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
LEFT JOIN dqj_payments AS p
  ON p.order_id=o.order_id;

SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS repeated_order_amount,
    COUNT(payment_id) AS payment_row_occurrences,
    COUNT(DISTINCT payment_id) AS distinct_payment_ids,
    SUM(paid_amount) AS repeated_payment_amount
FROM dqj_join_customers_payments_raw;
~~~

Kỳ vọng:

~~~text
joined_rows=17
distinct_orders=9
repeated_order_amount=2240.00
payment_row_occurrences=16
distinct_payment_ids=11
repeated_payment_amount=1540.00
~~~

`SUM(paid_amount)` bỏ qua NULL của O1005; trong ví dụ này, 16 row occurrences tính đúng sau nhân chéo. Không được cộng order_amount sau JOIN như thể output còn order grain.

### 7.2. Phân tích từng order

| Order | Customer versions khớp (raw) | Payments | Output LEFT JOIN rows | Order amount tính lặp |
|---|---:|---:|---:|---:|
| O1001 | 1 | 2 | 2 | 200 |
| O1002 | 2 | 1 | 2 | 400 |
| O1003 | 2 | 2 | **4** | **600** |
| O1004 | 1 | 1 | 1 | 300 |
| O1005 | 0 | 0 | 1 | 120 |
| O1006 | 1 | 1 | 1 | 80 |
| O1007 | 0 | 1 | 1 | 70 |
| O1008 | 2 | 2 | **4** | **360** |
| O1009 | 1 | 1 | 1 | 110 |
| **Tổng** | | | **17** | **2.240** |

O1003 và O1008 có 2×2=4; nếu áp đặt DISTINCT lên toàn bộ SELECT, bốn rows vẫn có thể khác do version/payment IDs. Nếu chọn DISTINCT chỉ order_id/amount, ta mất chi tiết khách hàng và payments, không giải quyết root cause.

### 7.3. Công thức phân tích trần fanout

Với hai joins con 0..N và LEFT semantics:

\[
m_{\mathrm{left-both}}(o)=
\max(1,c(o))\cdot\max(1,p(o)).
\]

Vì vậy:

\[
\Delta N=\sum_o(m(o)-1)=17-9=8.
\]

\[
\Delta A=\sum_o amount(o)\cdot(m(o)-1)
=2240-1220=1020.
\]

Giới hạn công thức: hai joins phải độc lập như trong truy vấn demo. Nếu điều kiện JOIN giữa bảng con hoặc bộ lọc thay đổi, cần đo thực tế chứ không áp công thức nhân một cách máy móc.

### 7.4. Tại sao SUM(paid_amount) cũng có thể sai?

Payment source có **11 payments, tổng 1.100**. JOIN raw vào customer versions nhân payment rows của O1002, O1003 và O1008:

\[
A_{\text{payment joined}}=1540,\quad
A_{\text{payment source}}=1100,\quad
\Delta=440.
\]

Đây là phép nhân **payment amount** do customer dimension fanout, khác việc order_amount bị nhân bởi cả payment và dimension. Không suy “orders=1.220, payments=1.100 chênh120 nên accuracy sai” khi dữ liệu có order O1005 chưa có payment và chưa có hợp đồng yêu cầu thanh toán đủ ngay.

## 8. As-of JOIN: sửa thiếu điều kiện thời gian nhưng chưa đủ

### 8.1. Nửa mở theo booked_at của order

~~~sql
CREATE TEMP VIEW dqj_join_customers_asof AS
SELECT
    o.order_id,o.customer_id,
    o.order_amount,o.booked_at,
    d.customer_version_id,d.segment
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
 AND o.booked_at>=d.valid_from
 AND (
      d.valid_to IS NULL
      OR o.booked_at<d.valid_to
 );

SELECT
    COUNT(*) AS output_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS repeated_order_amount
FROM dqj_join_customers_asof;
~~~

Kỳ vọng:

~~~text
output_rows=11
distinct_orders=9
repeated_order_amount=1460.00
~~~

Điều kiện thời gian loại bản lịch sử C02 không hiệu lực: O1002 về một reference row. Nhưng C03 và C07 **có overlap tại booked_at**, nên output vẫn nhân O1003/O1008.

### 8.2. Cách nhận diện overlap as-of

~~~sql
SELECT
    order_id,
    COUNT(customer_version_id) AS active_version_count,
    STRING_AGG(
      customer_version_id,',' ORDER BY customer_version_id
    ) AS matched_version_ids
FROM dqj_join_customers_asof
GROUP BY order_id
HAVING COUNT(customer_version_id)>1
ORDER BY order_id;
~~~

Kỳ vọng:
- O1003 → 2 active versions (DV04,DV05).
- O1008 → 2 active versions (DV08,DV09).

**Kết luận phải phân biệt:**
- C02 có hai historical versions nhưng **không có overlap as-of**, lỗi ở JOIN query thiếu điều kiện.
- C03/C07 có hai valid versions tại cùng booked_at, **cần source/steward xác minh**.

### 8.3. Điều kiện temporal JOIN đặt ở ON, không ở WHERE

Đây là anti-pattern:

~~~sql
-- Sai cho mục đích giữ mọi orders (LEFT semantics):
SELECT *
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
WHERE o.booked_at>=d.valid_from
  AND (
      d.valid_to IS NULL OR o.booked_at<d.valid_to
  );
~~~

`WHERE o.booked_at>=d.valid_from` là UNKNOWN khi d NULL và loại O1005/O1007. Thực chất output không còn giữ đủ 9 orders, dù người viết vẫn dùng từ khóa LEFT JOIN. Điều kiện hạn chế phía phải thuộc `ON` nếu mục tiêu là giữ unmatched orders.

## 9. Kiểm cardinality trước khi đưa attribute vào fact

### 9.1. Đếm matches bằng LATERAL scalar aggregate

Thay vì ghép tất cả reference rows rồi cố lấy DISTINCT, hãy **đếm cardinality theo từng order**:

~~~sql
CREATE TEMP VIEW dqj_customer_match_status AS
SELECT
    o.order_id,
    o.customer_id,
    o.order_amount,
    o.booked_at,
    m.active_versions,
    CASE
      WHEN o.customer_id IS NULL THEN 'NULL_KEY'
      WHEN m.active_versions=0 THEN 'NO_REFERENCE'
      WHEN m.active_versions=1 THEN 'MATCHED_UNIQUE'
      ELSE 'AMBIGUOUS'
    END AS reference_status,
    CASE WHEN m.active_versions=1
         THEN m.sole_version_id END AS selected_version_id,
    CASE WHEN m.active_versions=1
         THEN m.sole_segment END AS selected_segment
FROM dqj_orders AS o
LEFT JOIN LATERAL (
    SELECT
       COUNT(*) AS active_versions,
       MIN(d.customer_version_id) AS sole_version_id,
       MIN(d.segment) AS sole_segment
    FROM dqj_customer_versions AS d
    WHERE d.customer_id=o.customer_id
      AND o.booked_at>=d.valid_from
      AND (
          d.valid_to IS NULL
          OR o.booked_at<d.valid_to
      )
) AS m ON TRUE;
~~~

Vì subquery dùng aggregate **không GROUP BY**, mỗi order cho ra đúng một hàng m kể cả khi COUNT=0. `MIN(...)` ở đây chỉ được hiển thị khi active_versions=1; với >1, output attribute NULL và status AMBIGUOUS. **Không** dùng MIN để tùy tiện chọn một trong hai phiên bản hợp lệ cùng lúc.

### 9.2. Kết quả phân loại vàng

| Order | active_versions | reference_status | selected_segment |
|---|---:|---|---|
| O1001 | 1 | MATCHED_UNIQUE | RETAIL |
| O1002 | 1 | MATCHED_UNIQUE | ENTERPRISE |
| O1003 | 2 | **AMBIGUOUS** | NULL |
| O1004 | 1 | MATCHED_UNIQUE | RETAIL |
| O1005 | 0 | **NO_REFERENCE** | NULL |
| O1006 | 1 | MATCHED_UNIQUE | RETAIL |
| O1007 | 0 | **NULL_KEY** | NULL |
| O1008 | 2 | **AMBIGUOUS** | NULL |
| O1009 | 1 | MATCHED_UNIQUE | SMB |

Có **5 orders MATCHED_UNIQUE**, **2 AMBIGUOUS**, **1 NO_REFERENCE**, **1 NULL_KEY**. Tổng order amounts:
- Matched unique: **790 VND**.
- Ambiguous: **240 VND** (150+90).
- No reference: **120 VND**.
- Null key: **70 VND**.

Tổng bốn nhóm = **1.220 VND**. Không coi 790 là “tổng doanh thu toàn kỳ” vì đã loại các orders bị vấn đề reference.

### 9.3. Kiểm tổng output sau phân loại

~~~sql
SELECT
    reference_status,
    COUNT(*) AS orders,
    SUM(order_amount) AS amount_at_order_grain
FROM dqj_customer_match_status
GROUP BY reference_status
ORDER BY reference_status;
~~~

Bảng trên phải có 4 nhóm và tổng counts=9, amount=1.220. Nếu tổ chức yêu cầu hard gate với `AMBIGUOUS` hoặc `NO_REFERENCE`, publication có thể BLOCKED; **việc giữ 9 hàng fact để đánh giá không đồng nghĩa đã cho phép xuất bản**.

## 10. Tiền tổng hợp bảng con để trả về đúng một hàng mỗi order

### 10.1. Payment có grain khác order

Payments là fact ở grain `payment_id`. Một order có thể trả nhiều lần, nên điều đúng ở grain order là:

\[
payment\_count(o)=\#\{payment\_id\mid order\_id=o\}
\]

\[
payment\_total(o)=\sum_{\text{payments of }o}paid\_amount
\]

Không JOIN các payment rows thô vào bảng order-level rồi tính `SUM(order_amount)`.

### 10.2. Pre-aggregate trước JOIN

~~~sql
CREATE TEMP VIEW dqj_payment_totals AS
SELECT
    order_id,
    COUNT(*) AS payment_count,
    SUM(paid_amount) AS payment_total
FROM dqj_payments
GROUP BY order_id;

SELECT
    COUNT(*) AS orders_with_payments,
    SUM(payment_count) AS original_payment_rows,
    SUM(payment_total) AS total_paid_amount
FROM dqj_payment_totals;
~~~

Kỳ vọng:

~~~text
orders_with_payments=8
original_payment_rows=11
total_paid_amount=1100.00
~~~

O1005 không có khoản thanh toán, nhưng không nên biến order đó thành “không tồn tại”. Nếu nghiệp vụ có **payment refunds, reversals, captures, currencies** thì cần một định nghĩa metric khác và xử lý dấu, trạng thái, currency; fixture này chỉ dùng amounts dương, một currency giả lập.

### 10.3. Protected one-row-per-order result

~~~sql
CREATE TEMP VIEW dqj_protected_orders AS
SELECT
    m.order_id,
    m.customer_id,
    m.booked_at,
    m.order_amount,
    m.active_versions,
    m.reference_status,
    m.selected_version_id,
    m.selected_segment,
    COALESCE(p.payment_count,0)
      AS payment_count,
    COALESCE(p.payment_total,0::NUMERIC)
      AS payment_total
FROM dqj_customer_match_status AS m
LEFT JOIN dqj_payment_totals AS p
  ON p.order_id=m.order_id;

SELECT
    COUNT(*) AS output_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS order_amount_unmultiplied,
    SUM(payment_count) AS payment_rows_reconciled,
    SUM(payment_total) AS payment_amount_reconciled
FROM dqj_protected_orders;
~~~

Kỳ vọng:

~~~text
output_rows=9
distinct_orders=9
order_amount_unmultiplied=1220.00
payment_rows_reconciled=11
payment_amount_reconciled=1100.00
~~~

**Đây là view bảo vệ grain, không phải bản dữ liệu đã hoàn toàn đạt chất lượng.** Hai ambiguity C03/C07 và missing reference C05 vẫn được gắn nhãn. Cột `payment_total=0` do `COALESCE` chỉ có ý nghĩa khi **bảng payments đã được chứng minh đầy đủ ở cutoff**; nếu nguồn payment chưa FINAL, phải giữ NULL/UNKNOWN và trạng thái coverage, không mặc định “chưa thấy tiền = đã thanh toán 0”.

### 10.4. Sửa phần nhân tiền không đồng nghĩa sửa reference

Một kiến trúc có thể có:
- Bảng **order metrics** luôn từ `dqj_orders` hoặc `dqj_protected_orders` để bảo toàn amount.
- **Reference quality state** riêng: 5 unique, 2 ambiguous, 1 not found, 1 null key.
- **Payment metrics** từ `dqj_payment_totals`, giữ payment grain.
- **Publication gating** có quyền chặn hoặc tách partition tùy criticality và use case.

Chỉ dùng output 9-row của protected join để ghi một quyết định **“đã sửa hết lỗi dữ liệu”** là sai. Phải sửa root cause C03/C07 hoặc có business-approved resolution, và phải xem xét O1005/O1007 theo hợp đồng completeness/validity.

## 11. Đối chiếu từng bước: từ 9 → 12 → 11 → 17 → 9

### 11.1. Tạo bảng so sánh các stages

~~~sql
CREATE TEMP VIEW dqj_stage_comparison AS
SELECT
    1 AS stage_no,
    'BASE_ORDERS'::TEXT AS stage,
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    SUM(order_amount) AS amount
FROM dqj_orders
UNION ALL
SELECT
    2,'JOIN_CUSTOMER_RAW',
    COUNT(*),COUNT(DISTINCT order_id),
    SUM(order_amount)
FROM dqj_join_customers_raw
UNION ALL
SELECT
    3,'JOIN_CUSTOMER_ASOF',
    COUNT(*),COUNT(DISTINCT order_id),
    SUM(order_amount)
FROM dqj_join_customers_asof
UNION ALL
SELECT
    4,'JOIN_CUSTOMER_PLUS_PAYMENTS_RAW',
    COUNT(*),COUNT(DISTINCT order_id),
    SUM(order_amount)
FROM dqj_join_customers_payments_raw
UNION ALL
SELECT
    5,'PROTECTED_ONE_ROW_PER_ORDER',
    COUNT(*),COUNT(DISTINCT order_id),
    SUM(order_amount)
FROM dqj_protected_orders;

SELECT
    stage,
    row_count,
    distinct_order_ids,
    amount,
    row_count-FIRST_VALUE(row_count)
       OVER (ORDER BY stage_no) AS delta_rows_from_base,
    amount-FIRST_VALUE(amount)
       OVER (ORDER BY stage_no) AS delta_amount_from_base
FROM dqj_stage_comparison
ORDER BY stage_no;
~~~

Kỳ vọng:

| Stage | Rows | Distinct orders | Sum(order_amount) | Dư tiền so base |
|---|---:|---:|---:|---:|
| BASE_ORDERS | 9 | 9 | 1.220 | 0 |
| JOIN_CUSTOMER_RAW | **12** | 9 | **1.660** | **+440** |
| JOIN_CUSTOMER_ASOF | **11** | 9 | **1.460** | **+240** |
| JOIN_CUSTOMER_PLUS_PAYMENTS_RAW | **17** | 9 | **2.240** | **+1.020** |
| PROTECTED_ONE_ROW_PER_ORDER | **9** | 9 | **1.220** | **0** |

Stage 3 và stage 4 là **hai kiểu phép nối khác nhau xuất phát từ order nguồn**, không phải chuỗi pipeline stage3→stage4. Nếu vẽ lineage, phải ghi rõ stage4 dùng unscoped customer joins, không suy từ stage3 bằng phép nối thêm payment.

### 11.2. Stage counts giống nhau chưa đủ

Khi một JOIN inner bỏ O1005 và một JOIN khác tạo bản copy của O1003, tổng rows có thể vẫn bằng 9. Vì vậy hãy kiểm **bộ khóa và multiplicity theo order**, không chỉ so COUNT(*).

Đặt invariant cho order-level output:

\[
\forall o \in \mathrm{source},\
\mathrm{count}_{\mathrm{output}}(o)=1.
\]

Và khóa ngoài nguồn:

\[
\forall x\in \mathrm{output},\
x.order\_id\in \mathrm{source}.
\]

### 11.3. Phép đối chiếu per-key giữa base và output

~~~sql
WITH expected AS (
  SELECT order_id,order_amount
  FROM dqj_orders
), actual AS (
  SELECT
      order_id,
      COUNT(*) AS actual_rows,
      SUM(order_amount) AS actual_amount
  FROM dqj_protected_orders
  GROUP BY order_id
)
SELECT
    e.order_id,
    e.order_amount AS source_amount,
    COALESCE(a.actual_rows,0) AS actual_rows,
    a.actual_amount
FROM expected AS e
LEFT JOIN actual AS a USING (order_id)
WHERE a.order_id IS NULL
   OR a.actual_rows<>1
   OR a.actual_amount IS DISTINCT FROM e.order_amount
ORDER BY e.order_id;
~~~

Kỳ vọng **0 rows**. Đối chiếu này **không tự chứng minh** `selected_segment` đúng; cần thêm gate reference cardinality.

### 11.4. Kiểm extra keys từ output

~~~sql
SELECT p.order_id
FROM dqj_protected_orders AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM dqj_orders AS o
    WHERE o.order_id=p.order_id
);
~~~

Kỳ vọng **0 rows**. Không dùng `NOT IN` một cách bất cẩn khi subquery có thể có NULL keys: SQL three-valued logic có thể khiến kết quả bất ngờ.

## 12. Fanout theo khóa: tìm nguồn chứ không chỉ nhìn tổng

### 12.1. Dự đoán multiplicity khi các JOIN độc lập

~~~sql
WITH raw_customer AS (
  SELECT
      o.order_id,
      COUNT(d.customer_version_id) AS customer_matches
  FROM dqj_orders AS o
  LEFT JOIN dqj_customer_versions AS d
    ON d.customer_id=o.customer_id
  GROUP BY o.order_id
), payment_counts AS (
  SELECT
      o.order_id,
      COUNT(p.payment_id) AS payment_matches
  FROM dqj_orders AS o
  LEFT JOIN dqj_payments AS p
    ON p.order_id=o.order_id
  GROUP BY o.order_id
), predicted AS (
  SELECT
      c.order_id,
      c.customer_matches,
      p.payment_matches,
      GREATEST(1,c.customer_matches)
        *GREATEST(1,p.payment_matches)
          AS expected_left_join_rows
  FROM raw_customer AS c
  JOIN payment_counts AS p USING (order_id)
), actual AS (
  SELECT
      order_id,
      COUNT(*) AS actual_rows
  FROM dqj_join_customers_payments_raw
  GROUP BY order_id
)
SELECT
    p.*,
    a.actual_rows,
    p.expected_left_join_rows-a.actual_rows
       AS prediction_minus_actual
FROM predicted AS p
JOIN actual AS a USING (order_id)
ORDER BY order_id;
~~~

Kỳ vọng `prediction_minus_actual=0` cho cả 9 orders. Nếu phát hiện mismatch ở production, có thể do join giữa bảng con, điều kiện loại bớt rows, filter, hoặc source input thay đổi giữa các snapshot. **Không áp công thức nhân** cho mọi SQL không có điều kiện.

### 12.2. Đo fanout factor và phân phối

\[
fanout\_factor =
\frac{N_{\mathrm{output}}}{N_{\mathrm{source}}},
\]

khi base population có ít nhất một row. Trong fixture:
- Customer raw: \(12/9\approx1.333\).
- Customer as-of: \(11/9\approx1.222\).
- Customer + payments: \(17/9\approx1.889\).
- Protected: \(9/9=1\).

Tỷ lệ tổng hữu ích để cảnh báo nhưng **có thể che skew**: O1003/O1008 đều bị nhân4, trong khi nhiều orders vẫn nhân1. Nên đo p50/p95/max per-key multiplicity, count of keys m>1 và top offenders (giới hạn sample, không đưa raw PII lên dashboard).

### 12.3. Đếm theo chính customer key có vấn đề

~~~sql
SELECT
    customer_id,
    COUNT(*) AS total_versions,
    COUNT(*) FILTER (
      WHERE valid_from<=TIMESTAMPTZ '2026-12-09 12:00:00+00'
        AND (
          valid_to IS NULL
          OR TIMESTAMPTZ '2026-12-09 12:00:00+00'<valid_to
        )
    ) AS active_asof_demo
FROM dqj_customer_versions
GROUP BY customer_id
HAVING COUNT(*)>1
ORDER BY customer_id;
~~~

Kỳ vọng:
- C02 total2, active1 (không overlap tại cutoff).
- C03 total2, active2 (overlap).
- C07 total2, active2 (overlap).

**Không suy** từ điều kiện `COUNT(*)>1` của lịch sử rằng SCD2 sai: phải kiểm khoảng hiệu lực thực sự.

## 13. Phát hiện overlap SCD2 và khóa reference không khớp

### 13.1. Query kiểm giao hai effective intervals

~~~sql
SELECT
    a.customer_id,
    a.customer_version_id AS version_a,
    b.customer_version_id AS version_b,
    GREATEST(a.valid_from,b.valid_from)
       AS overlap_start,
    LEAST(
        COALESCE(a.valid_to,'infinity'::TIMESTAMPTZ),
        COALESCE(b.valid_to,'infinity'::TIMESTAMPTZ)
    ) AS overlap_end
FROM dqj_customer_versions AS a
JOIN dqj_customer_versions AS b
  ON a.customer_id=b.customer_id
 AND a.customer_version_id<b.customer_version_id
WHERE a.valid_from<
      COALESCE(b.valid_to,'infinity'::TIMESTAMPTZ)
  AND b.valid_from<
      COALESCE(a.valid_to,'infinity'::TIMESTAMPTZ)
ORDER BY a.customer_id,version_a,version_b;
~~~

Kỳ vọng hai overlaps:
- C03 giữa DV04 và DV05 từ **2026-11-01** đến infinity.
- C07 giữa DV08 và DV09 từ **2026-10-01** đến infinity.

C02 có DV02 kết thúc đúng lúc DV03 bắt đầu (nửa mở), **không phải overlap**.

### 13.2. Tại sao không sửa overlap bằng ROW_NUMBER?

Nếu C03 có hai phiên bản cùng hiệu lực, một code như:

~~~sql
-- KHÔNG được tự coi là sửa nguồn:
SELECT *
FROM (
  SELECT
      d.*,
      ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY valid_from DESC
      ) AS rn
  FROM dqj_customer_versions AS d
) AS x
WHERE rn=1;
~~~

tạo một bản “được chọn” theo valid_from mới nhất, nhưng **không có căn cứ** rằng bản mới hơn được nghiệp vụ chấp thuận; có thể đó là bug migrate. Nó cũng làm mất lịch sử nếu triển khai không theo as-of. Cần source owner/steward xác nhận quyền ưu tiên, correction và cập nhật constraint, đồng thời giữ lineage/versions cũ.

### 13.3. Kiểm C05 thiếu reference và C09 orphan dimension

~~~sql
-- Orders có nonnull customer_id nhưng không có bản
-- customer nào trong reference catalog.
SELECT o.order_id,o.customer_id
FROM dqj_orders AS o
WHERE o.customer_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM dqj_customer_versions AS d
    WHERE d.customer_id=o.customer_id
  );

-- Dimension customer IDs không được orders dùng.
SELECT DISTINCT d.customer_id
FROM dqj_customer_versions AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM dqj_orders AS o
    WHERE o.customer_id=d.customer_id
)
ORDER BY d.customer_id;
~~~

Kỳ vọng:
- Order thiếu reference: **O1005/C05**.
- Dimension orphan/unreferenced key: **C09**.

**C09 không tự là dữ liệu lỗi.** Dimension có thể hợp lệ dù chưa được đơn hàng nào sử dụng. Phải có hợp đồng coverage/active population nếu muốn gắn rule orphan.

### 13.4. Kiểm NULL join keys

~~~sql
SELECT
    COUNT(*) AS orders_with_null_customer_key
FROM dqj_orders
WHERE customer_id IS NULL;
~~~

Kỳ vọng **1: O1007**. Với `=` thông thường, NULL không khớp NULL. Không tự thay bằng `COALESCE(customer_id,'UNKNOWN')` để làm khớp nhiều bản khác nhau: nếu phía reference cũng dùng 'UNKNOWN', điều đó có thể tạo nhiều-to-many giả. Dùng `IS NOT DISTINCT FROM` chỉ khi semantics thực sự coi cả hai NULL là một khóa có thể đối chiếu (hiếm cho business identity).

## 14. EXISTS/semi-join khi chỉ cần biết có tham chiếu hay không

### 14.1. EXISTS không nhân fact rows

Nếu câu hỏi chỉ là “khách hàng có tồn tại reference row hợp lệ tại booked_at?”:

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    EXISTS (
      SELECT 1
      FROM dqj_customer_versions AS d
      WHERE d.customer_id=o.customer_id
        AND o.booked_at>=d.valid_from
        AND (
           d.valid_to IS NULL
           OR o.booked_at<d.valid_to
        )
    ) AS has_customer_asof
FROM dqj_orders AS o
ORDER BY o.order_id;
~~~

Truy vấn tạo đúng 9 rows vì `EXISTS` chỉ trả true/false theo order. Nhưng **EXISTS không phát hiện >1 matches**. Nó trả TRUE cả C03/C07 đang ambiguous, nên nếu hợp đồng cần 0..1 thì phải dùng cardinality count riêng.

### 14.2. NOT EXISTS tìm thiếu tham chiếu đúng grain

~~~sql
SELECT
    o.order_id,o.customer_id
FROM dqj_orders AS o
WHERE o.customer_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM dqj_customer_versions AS d
    WHERE d.customer_id=o.customer_id
      AND o.booked_at>=d.valid_from
      AND (
         d.valid_to IS NULL
         OR o.booked_at<d.valid_to
      )
)
ORDER BY o.order_id;
~~~

Kỳ vọng **O1005**. O1007 có NULL được phân loại riêng; đây là yêu cầu validity/completeness của join key, không giả làm “no reference” theo cùng đường xử lý.

### 14.3. COUNT và EXISTS làm những bài toán khác nhau

| SQL idiom | Mục đích | Có xác minh uniqueness? |
|---|---|---|
| `EXISTS (...)` | Kiểm reference có ít nhất một row | **Không** |
| `NOT EXISTS (...)` | Phát hiện nonnull key không có match | Không cần uniqueness để tìm missing |
| `COUNT(*)` trong correlated aggregate | Số candidate reference rows | **Có thể** nhận 0/1/>1 |
| `LEFT JOIN...COUNT(d.pk)` | Số matches, vẫn giữ fact | Có nếu group đúng grain |
| `LEFT JOIN...COUNT(*)` | Số rows sau LEFT JOIN | **Không** đo riêng matches |
| `INNER JOIN` | Chỉ giữ matched combinations | Có thể mất base rows và nhân rows |
| `DISTINCT` | Loại rows giống hệt trên projection | Không sửa nguyên nhân fanout |

## 15. SUM(DISTINCT amount) không phải phép chống nhân dòng

Nếu hai orders thật có cùng amount 100, thì:

~~~sql
WITH orders_demo(order_id,amount) AS (
  VALUES
    ('A'::TEXT,100::NUMERIC),
    ('B'::TEXT,100::NUMERIC)
)
SELECT
    SUM(amount) AS correct_sum,
    SUM(DISTINCT amount) AS incorrect_dedup_sum
FROM orders_demo;
~~~

Kỳ vọng `correct_sum=200`, `incorrect_dedup_sum=100`. Trong fixture chính, các amount cố ý khác nhau để dễ nhìn fanout; **không vì vậy mà SUM(DISTINCT amount) trở thành giải pháp hợp lệ**.

Một phép dedup ở grain `order_id` có thể đưa sum về đúng nếu nguồn order có một amount bất biến, nhưng **phải chứng minh identity, version/revision authority, và không làm mất child facts**. Cách dễ kiểm toán hơn là tính order total từ source order grain hoặc protected one-row-per-order view.

## 16. Không che lỗi với GROUP BY không đúng grain

Ví dụ:

~~~sql
-- Kết quả này thường gây hiểu sai:
SELECT
    o.customer_id,
    SUM(o.order_amount) AS revenue
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
GROUP BY o.customer_id;
~~~

Ở C02/C03/C07, order_amount được cộng lại cho mỗi version dù group output chỉ một hàng/customer. Kết quả **số dòng báo cáo nhỏ** không có nghĩa revenue đúng.

Tương tự, group theo `segment` sau JOIN có thể đưa cùng một order vào **hai segments** khi dimension bị overlap. Nếu dùng segment làm chiều báo cáo:
- Chỉ group **MATCHED_UNIQUE** với segment được xác minh;
- ghi AMBIGUOUS/UNKNOWN riêng;
- hoặc HOLD publication đến khi source correction;
- lưu excluded/held counts và amount rõ ràng, không tuyên bố subtotal đã bằng tổng toàn tập.

## 17. Quy tắc reconciliation và dữ liệu trọng yếu

### 17.1. Ba gates riêng

1. **Fact grain preservation:** order count và amount sau xử lý có bảo toàn không?
2. **Reference cardinality:** mỗi order yêu cầu customer reference có đúng một bản hiệu lực không?
3. **Financial/payment reconciliation:** payment facts có đúng theo status, source coverage, currency và business policy không?

Cả ba là kiểm soát độc lập. Nếu gate1 PASS mà gate2 FAIL, **không công bố segment breakdown là chính xác**.

### 17.2. Query status ba mức rõ

~~~sql
WITH base AS (
   SELECT COUNT(*) AS n,SUM(order_amount) AS amt
   FROM dqj_orders
), protected AS (
   SELECT COUNT(*) AS n,SUM(order_amount) AS amt
   FROM dqj_protected_orders
), reference AS (
   SELECT
       COUNT(*) FILTER (
         WHERE reference_status='MATCHED_UNIQUE'
       ) AS unique_matched,
       COUNT(*) FILTER (
         WHERE reference_status='AMBIGUOUS'
       ) AS ambiguous,
       COUNT(*) FILTER (
         WHERE reference_status='NO_REFERENCE'
       ) AS missing_reference,
       COUNT(*) FILTER (
         WHERE reference_status='NULL_KEY'
       ) AS null_key
   FROM dqj_protected_orders
)
SELECT
    CASE WHEN b.n=p.n AND b.amt=p.amt
      THEN 'PASS' ELSE 'FAIL' END AS fact_grain_check,
    CASE WHEN r.ambiguous=0
       AND r.missing_reference=0
       AND r.null_key=0
      THEN 'PASS' ELSE 'FAIL' END AS reference_quality_check,
    r.*
FROM base AS b
CROSS JOIN protected AS p
CROSS JOIN reference AS r;
~~~

Kỳ vọng:
- `fact_grain_check=PASS`.
- `reference_quality_check=FAIL`.
- `unique_matched=5, ambiguous=2, missing_reference=1, null_key=1`.

Một CDE financial publication có thể dùng hard gate và chặn toàn bộ output; một báo cáo vận hành có thể cho phép ghi “under review” nếu có chính sách chấp nhận rủi ro/owner/TTL, nhưng **không sửa quality metric** thành PASS.

### 17.3. Vì sao COUNT(DISTINCT order_id) không đủ cho gate1?

Ở raw double join có:
- `COUNT(DISTINCT order_id)=9`, giống nguồn.
- `COUNT(*)=17`, khác nguồn.
- `SUM(order_amount)=2240`, khác 1220.

Muốn gate1 đáng tin, phải so:
- Bộ khóa nguồn và output;
- multiplicity theo từng order;
- additive measures;
- source snapshot/version;
- denominators sau lọc eligibility.

Một tập có 9 rows/9 unique IDs **vẫn** có thể sai tiền hoặc sai segment dù không còn fanout.

## 18. Chiều chất lượng dữ liệu bị ảnh hưởng bởi JOIN

| Chiều DATA_QUALITY | Vấn đề JOIN điển hình | Bằng chứng/rule |
|---|---|---|
| **Completeness** | INNER JOIN làm rơi orders không có reference; LEFT JOIN bị filter WHERE biến thành inner | Input vs output key coverage, missing IDs |
| **Validity** | Join key NULL, malformed, sai type/format; SCD effective range sai | NULL rate, type/contract check |
| **Accuracy** | SUM order/payment tăng vì nhân dòng; lựa chọn sai customer version | Baseline monetary reconciliation và reference source |
| **Consistency** | Customer segment có hai giá trị đồng thời; state/history mâu thuẫn | Active-version count, cross-source invariants |
| **Uniqueness** | Một order_id xuất hiện nhiều lần ở output grain | Multiplicity per order >1 |
| **Timeliness** | JOIN đợi reference chưa đến, snapshot chưa FINAL hoặc as-of sai clock | Event/ingest/availability lag, watermark/cutoff |

**Không đánh đồng:** output có duplicate order rows không chứng minh bảng order gốc có business-key duplicate; nguyên nhân có thể ở bảng reference, SQL thiếu điều kiện hoặc JOIN thêm payments hợp lệ.

### 18.1. Manifest và cutoff là thành phần của bài toán

Nếu `customer_versions` mới nhận được một phần khi query chạy, C05 có thể tạm không tìm thấy nhưng sẽ có sau watermark; phải phân biệt:
- **Confirmed NOT_FOUND** sau source manifest FINAL;
- **REFERENCE_UNAVAILABLE/NOT_FINAL** khi chưa có đủ nguồn;
- **AMBIGUOUS** vì thực sự hai active versions;
- **NULL_KEY** do fact source thiếu customer ID theo contract.

Một dashboard không nên gọi mọi LEFT JOIN NULL là “customer không tồn tại” khi evidence chưa đủ.

### 18.2. Đối chiếu tiền theo currency và revision

Trong production, money totals cần:
- Cùng currency/unit; không SUM VND và USD tùy tiện;
- Cùng event/source/correction revision, tránh duplicate event replay;
- Cùng trạng thái giao dịch và rule inclusion/exclusion;
- Đồng bộ as-of source/reference snapshots;
- Không để segment ambig tạo doanh thu nhân đôi;
- Tách expected net sales, captured payments, refunds, chargebacks;
- Dùng `NUMERIC/DECIMAL` hay `BigDecimal`, không so floating-point bằng equality tùy tiện.

## 19. Nhật ký bằng chứng và xử lý lỗi JOIN

### 19.1. Những fields cần lưu theo run

Một incident về fanout nên ghi:

~~~yaml
incident_id: DQ-JOIN-ORDERS-20261209
dataset_id: orders_core
source_snapshot_id: synthetic-orders-v1
customer_snapshot_id: synthetic-customer-versions-v1
payment_snapshot_id: synthetic-payments-v1
rule_version: dq-join-v1
expected_output_grain: order_id
source_rows: 9
raw_customer_join_rows: 12
asof_customer_join_rows: 11
raw_double_join_rows: 17
protected_rows: 9
source_order_amount: "1220.00"
raw_customer_join_amount: "1660.00"
raw_double_join_amount: "2240.00"
protected_order_amount: "1220.00"
reference_status:
  matched_unique: 5
  ambiguous: 2
  no_reference: 1
  null_key: 1
affected_orders:
  - O1002
  - O1003
  - O1008
evidence:
  synthetic_data: true
  source_overlap_keys: [C03, C07]
  historical_but_not_active_duplicate: [C02]
publication_decision: REQUIRES_REFERENCE_REVIEW
~~~

Đây là **mẫu giả lập**. Không dùng `affected_orders` của raw fanout để thay toàn bộ affected keys của reference-quality incident: O1005/O1007 có missing/null reference nhưng không tạo fanout.

### 19.2. Reason codes đề xuất

- `JOIN_FANOUT_UNEXPECTED`: output multiplicity > expected max theo grain.
- `JOIN_FANOUT_EXPECTED_DETAIL_GRAIN`: fanout hợp lệ nhưng phải sử dụng đúng grain.
- `REFERENCE_VERSION_OVERLAP`: >1 versions match as-of.
- `REFERENCE_NOT_FOUND_FINAL`: 0 match sau source FINAL.
- `JOIN_KEY_NULL`: fact key NULL theo hợp đồng.
- `JOIN_PREDICATE_INCOMPLETE`: thiếu key/temporal/source constraints.
- `MEASURE_DOUBLE_COUNT_RISK`: additive fact measure lặp theo joins.
- `REFERENCE_PENDING`: chưa đủ evidence/cutoff.
- `JOIN_EVALUATOR_ERROR`: SQL job timeout/OOM, không suy source PASS.
- `JOIN_REPLAY_CONFLICT`: same event identity với payload khác.

### 19.3. Tách lỗi SQL khỏi lỗi reference

Không phải mọi hiện tượng join nhân là do “bảng khách hàng lỗi”:
- O1002: **source lịch sử hợp lệ**, query thiếu as-of.
- O1003/O1008: **reference đang có overlap** (cần xác minh/correct).
- O1001: hai payments thật, **1:N expected**, nhưng báo cáo order-level cộng sai.
- O1005: thiếu reference theo key C05, không liên quan multiplicity.
- O1007: customer_id NULL, cần xác định applicability và input validity.

Điều tra phải có evidence đủ để route đúng owner: SQL pipeline owner, customer source/steward, payment owner hoặc business approver.

## 20. Java 17: độc lập tính multiplicity để đối chiếu SQL

### 20.1. Mục đích

Bài tập Java dùng **đúng 9 orders, 11 customer versions, 11 payments** trích từ các `INSERT` PostgreSQL. Một chương trình thuần Java 17 tính:

- Số reference matches của mỗi order theo khóa thô và as-of.
- Số output LEFT JOIN rows giả lập cho từng phép JOIN.
- Tổng `order_amount` sau khi bị nhân.
- Tổng `paid_amount` bị nhân và tổng thanh toán thật.
- Reference statuses `MATCHED_UNIQUE/AMBIGUOUS/NO_REFERENCE/NULL_KEY`.
- Các assertions: 9 →12 →11 →17 →9; 1220 →1660/1460/2240/1220; payment1100 vs1540.
- Negative tests cho DISTINCT amount, SCD2 overlap, payment legit 1:N và NULL key.

Mã không kết nối database để tránh nhầm **đối chiếu thuật toán trên fixture** với kiểm chứng hệ thống production. Dữ liệu Java và SQL dùng chung danh tính, timestamps, thứ tự và số tiền, không sử dụng floating-point cho amounts.

### 20.2. Mã Java 17 độc lập

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class JoinFanoutReconciliation {
    static final Instant AT =
        Instant.parse("2026-12-09T12:00:00Z");

    record Order(
        String id,String customerId,
        BigDecimal amount,Instant bookedAt
    ) {}

    record Version(
        String id,String customerId,
        Instant validFrom,Instant validTo,
        String segment,String source
    ) {
        boolean effectiveFor(Order o) {
            return customerId.equals(o.customerId())
                && !o.bookedAt().isBefore(validFrom)
                && (validTo==null
                    || o.bookedAt().isBefore(validTo));
        }
    }

    record Payment(
        String id,String orderId,BigDecimal paidAmount
    ) {}

    record Report(
        String orderId,
        String customerId,
        BigDecimal orderAmount,
        int rawMatches,
        int asOfMatches,
        int paymentCount,
        BigDecimal paymentTotal,
        String referenceStatus,
        String selectedSegment
    ) {
        int rawLeftRows() {
            return Math.max(1,rawMatches);
        }

        int asOfLeftRows() {
            return Math.max(1,asOfMatches);
        }

        int paymentLeftRows() {
            return Math.max(1,paymentCount);
        }

        int doubleJoinRows() {
            return rawLeftRows()*paymentLeftRows();
        }
    }

    static Instant u(String isoTime) {
        return isoTime==null
            ?null:Instant.parse(isoTime);
    }

    static BigDecimal amount(long value) {
        return BigDecimal.valueOf(value);
    }

    static void check(boolean pass,String reason) {
        if (!pass) throw new IllegalStateException(reason);
    }

    static void checkMoney(
        BigDecimal actual,long expected,String reason
    ) {
        check(actual.compareTo(amount(expected))==0,
            reason+": "+actual);
    }

    static List<Order> orders() {
        return List.of(
            new Order("O1001","C01",new BigDecimal("100"),AT),
            new Order("O1002","C02",new BigDecimal("200"),AT),
            new Order("O1003","C03",new BigDecimal("150"),AT),
            new Order("O1004","C04",new BigDecimal("300"),AT),
            new Order("O1005","C05",new BigDecimal("120"),AT),
            new Order("O1006","C06",new BigDecimal("80"),AT),
            new Order("O1007",null,new BigDecimal("70"),AT),
            new Order("O1008","C07",new BigDecimal("90"),AT),
            new Order("O1009","C08",new BigDecimal("110"),AT)
        );
    }

    static List<Version> versions() {
        return List.of(
            new Version("DV01","C01",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV02","C02",u("2026-01-01T00:00:00Z"),u("2026-07-01T00:00:00Z"),"SMB","crm"),
            new Version("DV03","C02",u("2026-07-01T00:00:00Z"),null,"ENTERPRISE","crm"),
            new Version("DV04","C03",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV05","C03",u("2026-11-01T00:00:00Z"),null,"VIP","migration"),
            new Version("DV06","C04",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV07","C06",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV08","C07",u("2026-01-01T00:00:00Z"),null,"RETAIL","crm"),
            new Version("DV09","C07",u("2026-10-01T00:00:00Z"),null,"LOYAL","migration"),
            new Version("DV10","C08",u("2026-01-01T00:00:00Z"),null,"SMB","crm"),
            new Version("DV11","C09",u("2026-01-01T00:00:00Z"),null,"ORPHAN","crm")
        );
    }

    static List<Payment> payments() {
        return List.of(
            new Payment("P01","O1001",new BigDecimal("20")),
            new Payment("P02","O1001",new BigDecimal("80")),
            new Payment("P03","O1002",new BigDecimal("200")),
            new Payment("P04","O1003",new BigDecimal("100")),
            new Payment("P05","O1003",new BigDecimal("50")),
            new Payment("P06","O1004",new BigDecimal("300")),
            new Payment("P07","O1006",new BigDecimal("80")),
            new Payment("P08","O1007",new BigDecimal("70")),
            new Payment("P09","O1008",new BigDecimal("40")),
            new Payment("P10","O1008",new BigDecimal("50")),
            new Payment("P11","O1009",new BigDecimal("110"))
        );
    }

    static List<Report> evaluate(
        List<Order> orders,
        List<Version> versions,
        List<Payment> payments
    ) {
        Set<String> uniqueOrderIds=new HashSet<>();
        Set<String> uniqueVersionIds=new HashSet<>();
        Set<String> uniquePaymentIds=new HashSet<>();

        for (Order o:orders) {
            check(uniqueOrderIds.add(o.id()),
                "Duplicate fact PK "+o.id());
            check(o.amount().signum()>=0,
                "Invalid monetary input "+o.id());
        }
        for (Version v:versions) {
            check(uniqueVersionIds.add(v.id()),
                "Duplicate version PK "+v.id());
            check(v.validTo()==null
                || v.validTo().isAfter(v.validFrom()),
                "Invalid SCD interval "+v.id());
        }
        for (Payment p:payments) {
            check(uniquePaymentIds.add(p.id()),
                "Duplicate payment PK "+p.id());
            check(uniqueOrderIds.contains(p.orderId()),
                "Orphan payment "+p.id());
        }

        List<Report> output=new ArrayList<>();
        for (Order o:orders) {
            List<Version> raw=new ArrayList<>();
            List<Version> asOf=new ArrayList<>();
            for (Version v:versions) {
                if (o.customerId()!=null
                    && v.customerId().equals(o.customerId())) {
                    raw.add(v);
                    if (v.effectiveFor(o)) asOf.add(v);
                }
            }

            int nPayments=0;
            BigDecimal totalPaid=BigDecimal.ZERO;
            for (Payment p:payments) {
                if (p.orderId().equals(o.id())) {
                    nPayments++;
                    totalPaid=totalPaid.add(
                        p.paidAmount());
                }
            }

            String status;
            if (o.customerId()==null) {
                status="NULL_KEY";
            } else if (asOf.isEmpty()) {
                status="NO_REFERENCE";
            } else if (asOf.size()==1) {
                status="MATCHED_UNIQUE";
            } else {
                status="AMBIGUOUS";
            }

            String segment=asOf.size()==1
                ?asOf.get(0).segment():null;

            output.add(new Report(
                o.id(),o.customerId(),o.amount(),
                raw.size(),asOf.size(),nPayments,
                totalPaid,status,segment));
        }
        return List.copyOf(output);
    }

    static BigDecimal sumOrders(
        List<Report> reports,
        java.util.function.ToIntFunction<Report> times
    ) {
        BigDecimal sum=BigDecimal.ZERO;
        for (Report r:reports) {
            sum=sum.add(r.orderAmount().multiply(
                amount(times.applyAsInt(r))));
        }
        return sum;
    }

    static BigDecimal sumPayments(
        List<Report> reports,
        java.util.function.ToIntFunction<Report> times
    ) {
        BigDecimal sum=BigDecimal.ZERO;
        for (Report r:reports) {
            sum=sum.add(r.paymentTotal().multiply(
                amount(times.applyAsInt(r))));
        }
        return sum;
    }

    static int countRows(
        List<Report> reports,
        java.util.function.ToIntFunction<Report> times
    ) {
        int n=0;
        for (Report r:reports) {
            n=Math.addExact(n,times.applyAsInt(r));
        }
        return n;
    }

    static Report get(
        List<Report> reports,String orderId
    ) {
        return reports.stream()
            .filter(r -> r.orderId().equals(orderId))
            .findFirst().orElseThrow();
    }

    static void golden(
        List<Order> orders,
        List<Version> versions,
        List<Payment> payments,
        List<Report> rows
    ) {
        check(orders.size()==9,"Need 9 orders");
        check(versions.size()==11,"Need 11 customer versions");
        check(payments.size()==11,"Need 11 payment records");
        check(rows.size()==9,"One report row per order");

        check(countRows(rows,r -> 1)==9,
            "Base rows");
        check(countRows(rows,Report::rawLeftRows)==12,
            "Customer raw join should produce 12");
        check(countRows(rows,Report::asOfLeftRows)==11,
            "Customer as-of should produce 11");
        check(countRows(rows,Report::paymentLeftRows)==12,
            "Payment alone LEFT join should produce 12");
        check(countRows(rows,Report::doubleJoinRows)==17,
            "Raw customer and payments produce 17");

        checkMoney(sumOrders(rows,r -> 1),1220,
            "Order source amount");
        checkMoney(sumOrders(rows,Report::rawLeftRows),
            1660,"Order duplicated by raw customer JOIN");
        checkMoney(sumOrders(rows,Report::asOfLeftRows),
            1460,"Order duplicated by overlapping as-of");
        checkMoney(sumOrders(rows,Report::paymentLeftRows),
            1560,"Order repeated by real payment 1:N");
        checkMoney(sumOrders(rows,Report::doubleJoinRows),
            2240,"Double JOIN amount fanout");

        checkMoney(sumPayments(rows,r -> 1),1100,
            "Payment source total");
        checkMoney(sumPayments(rows,Report::rawLeftRows),
            1540,"Payment duplicated by reference fanout");
        check(countRows(rows,Report::paymentCount)==11,
            "Unique source payment count");
        check(
            countRows(rows,r ->
                r.paymentCount()*r.rawLeftRows())==16,
            "Payment occurrences after double JOIN");

        Map<String,Integer> expectedAsOf=Map.of(
            "O1001",1,"O1002",1,"O1003",2,
            "O1004",1,"O1005",0,"O1006",1,
            "O1007",0,"O1008",2,"O1009",1);
        for (Report r:rows) {
            check(r.asOfMatches()==expectedAsOf.get(
                r.orderId()),"As-of count: "+r.orderId());
        }

        check(get(rows,"O1002").rawMatches()==2
              && get(rows,"O1002").asOfMatches()==1,
              "C02 historical versions not treated correctly");
        check(get(rows,"O1003").asOfMatches()==2
              && get(rows,"O1008").asOfMatches()==2,
              "C03/C07 active overlap lost");
        check(get(rows,"O1003").selectedSegment()==null
              && get(rows,"O1008").selectedSegment()==null,
              "Ambiguous reference must not get chosen segment");
        check(get(rows,"O1002").selectedSegment()
              .equals("ENTERPRISE"),
              "Correct time-scoped C02 segment");

        Map<String,Integer> byStatus=new HashMap<>();
        BigDecimal eligibleAmount=BigDecimal.ZERO;
        for (Report r:rows) {
            byStatus.merge(r.referenceStatus(),1,Integer::sum);
            if (r.referenceStatus().equals("MATCHED_UNIQUE")) {
                eligibleAmount=eligibleAmount.add(
                    r.orderAmount());
            }
        }
        check(byStatus.get("MATCHED_UNIQUE")==5
              && byStatus.get("AMBIGUOUS")==2
              && byStatus.get("NO_REFERENCE")==1
              && byStatus.get("NULL_KEY")==1,
              "Reference statuses mismatch");
        checkMoney(eligibleAmount,790,
            "Unique matched subtotal is not all revenue");

        // DISTINCT monetary value is not DISTINCT source identity.
        BigDecimal twoSameAmounts=amount(100).add(amount(100));
        Set<BigDecimal> onlyValues=Set.of(amount(100));
        BigDecimal wrongDistinctValueSum=
            onlyValues.stream().reduce(
                BigDecimal.ZERO,BigDecimal::add);
        checkMoney(twoSameAmounts,200,"Two real orders");
        checkMoney(wrongDistinctValueSum,100,
            "SUM DISTINCT removes a legitimate equal amount");

        // No version decision should be made on ambiguous keys.
        check(rows.stream().filter(
            r -> r.referenceStatus().equals("AMBIGUOUS")
        ).allMatch(r -> r.selectedSegment()==null),
            "Fail closed on ambiguous SCD2");
    }

    public static void main(String[] args) {
        List<Order> orders=orders();
        List<Version> versions=versions();
        List<Payment> payments=payments();
        List<Report> result=evaluate(
            orders,versions,payments);
        golden(orders,versions,payments,result);

        System.out.println(
            "base=9 raw_customer=12 asof_customer=11 "
            +"raw_customer_payment=17 protected=9");
        System.out.println(
            "order_amount: base=1220 raw=1660 "
            +"asof=1460 both=2240 protected=1220");
        System.out.println(
            "payment_amount: source=1100 "
            +"raw_join=1540");
        System.out.println(
            "reference: unique=5 ambiguous=2 "
            +"no_reference=1 null_key=1");
        System.out.println("Golden checks PASS");
    }
}
~~~

### 20.3. Expected output

~~~text
base=9 raw_customer=12 asof_customer=11 raw_customer_payment=17 protected=9
order_amount: base=1220 raw=1660 asof=1460 both=2240 protected=1220
payment_amount: source=1100 raw_join=1540
reference: unique=5 ambiguous=2 no_reference=1 null_key=1
Golden checks PASS
~~~

Kết quả là **giá trị kỳ vọng từ fixture**; phần soạn nội dung chưa biên dịch/chạy `javac`, PostgreSQL hoặc thực hiện STEP 6 academic QA. Java kiểm toán học tập chỉ chứng minh cách hiểu cardinality ở dữ liệu mẫu; production cần chạy test thật, đối chiếu snapshot/rule/source/cutoff và xác minh business policy.

### 20.4. Quy tắc Java/SQL phải cùng grain

Java dùng:
- `customerId` và `bookedAt` để tìm **active SCD2 versions**.
- `paymentId` để giữ uniqueness của payment source.
- `orderId` để group/đối chiếu fact.
- `BigDecimal` để cộng tiền.
- `NULL_KEY` khác `NO_REFERENCE`.
- `AMBIGUOUS` không chọn segment.

Không dùng JOIN key là một string sau `trim()` nếu contract chưa cho phép chuẩn hóa; không suy các key khác nhau về cùng customer chỉ vì giống text hiển thị. Việc normalize business key có thể là một dự án quản trị dữ liệu riêng với lineage/approval.

## 21. Hiệu năng của JOIN và chi phí chẩn đoán fanout

### 21.1. SQL optimizer chọn plan theo thống kê, không theo mong muốn grain

Một JOIN nhân dòng có thể khiến:
- Sort/hash aggregate nhận lượng dữ liệu trung gian lớn hơn nhiều so với 9-row output mong muốn.
- TEMP files tăng, `work_mem` mỗi operator/worker bị đẩy cao.
- Network transfer và Java hydration objects tăng.
- Query p95 latency và CPU tăng, downstream warehouse scan tăng.
- Các bảng số liệu tổng hợp sai, dù planner thực hiện cú pháp hoàn toàn chính xác.

Dữ liệu 1:N hợp lệ cũng có thể tăng rows; **performance metric không đủ để gắn DQ FAIL** nếu output grain đã thay đổi theo hợp đồng. Ngược lại, một JOIN đúng cardinality nhưng filter sai có thể giảm rows và gây thiếu dữ liệu.

### 21.2. Xem EXPLAIN trên fixture, rồi test tải đại diện

~~~sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT
    o.order_id,o.order_amount,
    d.customer_version_id,p.payment_id
FROM dqj_orders AS o
LEFT JOIN dqj_customer_versions AS d
  ON d.customer_id=o.customer_id
LEFT JOIN dqj_payments AS p
  ON p.order_id=o.order_id;
~~~

Theo dõi:
- **Estimated rows vs actual rows** ở từng JOIN node.
- Hash Join/Merge Join/Nested Loop và dữ liệu shuffle.
- Sort methods, peak operator memory, hash buckets/batches.
- TEMP disk spill và buffer reads/writes.
- Join key statistics: NDV, null fraction, skew, histogram.
- Cột `customer_id` và khoảng version không ràng buộc uniqueness theo as-of.
- Active partitions, materialization, limit/pushdown semantics.
- Concurrent workers và memory budget, không chỉ một query chạy đơn lẻ.

Với fixture 9 orders, planner có thể không cần spill. **Không suy** từ kết quả nhỏ rằng JOIN production không có rủi ro memory/latency.

### 21.3. Index giúp nhanh, nhưng không tự sửa dữ liệu sai

Ví dụ chỉ phục vụ minh họa:

~~~sql
CREATE INDEX dqj_customer_lookup_idx
  ON dqj_customer_versions(customer_id,valid_from);

CREATE INDEX dqj_payment_order_idx
  ON dqj_payments(order_id);
~~~

Index có thể giảm lookup/sort cost, nhưng:
- Một `customer_id` có hai active versions vẫn trả hai rows.
- 1:N payments vẫn có hai legitimate rows.
- Index trên `customer_id` một mình không chứng minh “one current row/customer”.
- Nếu cần SCD2 no-overlap, cân nhắc exclusion constraint trên range và customer key, cùng transaction authorization. PostgreSQL cần extension/DDL được quản trị phù hợp (ví dụ `btree_gist` cho text equality với GiST).
- Với dữ liệu lớn, pre-aggregating payments đúng grain có thể tiết kiệm nhiều hơn việc tối ưu SELECT DISTINCT sau JOIN.

### 21.4. Tránh phân tích JOIN bằng cách tạo một bảng lỗi khổng lồ trong RAM

Tại quy mô nhiều trăm triệu records:
- Dùng aggregate per-key/partition window có bounded chunk hoặc state store.
- Chỉ lấy **samples top-K** các keys có fanout cao để điều tra, có redaction.
- Dữ liệu numeric reconciliation phải tính trên toàn eligible population, **không** chỉ mẫu.
- Lưu summary/evidence ledger cùng source snapshot/manifest/rule versions.
- Kiểm nếu metric materialization bị timeout/OOM thì ghi **ERROR_EVALUATING**, không tự cho PASS.
- Với cardinality cực lớn, dùng incremental aggregation, external sort/hash spill hay partitioned staging thay vì giữ mọi rows sau JOIN trong application memory.

## 22. Giám sát fanout theo thời gian và định nghĩa alerts

### 22.1. Những chỉ số nên có

| SLI | Grain/định nghĩa | Cách dùng |
|---|---|---|
| `join_input_rows` | Dataset/partition/window | Base denominator |
| `join_output_rows` | Dataset/query-version/window | Output size |
| `join_fanout_factor` | Output/input khi input>0 | Alert tăng bất thường |
| `joined_distinct_fact_keys` | Fact business grain | Detect missing keys |
| `duplicated_fact_key_count` | Keys có multiplicity>1 | Bảo vệ one-row-per-order |
| `max_rows_per_fact_key` | Source/window | Skew/hot keys |
| `order_amount_delta` | Currency/cohort/window | Monetary reconciliation |
| `payment_amount_delta` | Payment source grain | Detect child fact multiplication |
| `asof_multi_match_count` | Orders có >1 active version | SCD overlap |
| `no_reference_count` | Nonnull customer_id với 0 match | Reference completeness |
| `null_join_key_count` | Orders có NULL customer_id | Validity/completeness |
| `reference_snapshot_final_coverage` | Evaluated/expected snapshots | UNKNOWN vs PASS |
| `join_evaluation_error_count` | Run/worker | Failures of DQ monitor |
| `spill_bytes, peak_work_mem` | Query/operator | Resource health |
| `join_rule_version` | Named policy/config | Reproducibility |

Không gắn `order_id, customer_id, raw payload` thành metric labels ở quy mô lớn: high-cardinality explosion và rủi ro PII. Dùng bounded diagnostic samples kèm source pointers có quyền truy cập.

### 22.2. Hard gates và alert thresholds

Ví dụ policy **minh họa**:
- Với table dự kiến one-row-per-order, **bất kỳ** multiplicity>1 là rule FAIL cho output grain.
- Với financial CDE, `SUM(order_amount)` sau protected join phải **bằng** source amount trên cùng snapshot/currency/eligible scope.
- `asof_multi_match_count>0` làm segment breakdown không đạt điều kiện publish.
- Null customer IDs có thể fail nếu field required; nếu optional, cần rule NOT_APPLICABLE đúng contract.
- Join engine/manifest error → **UNKNOWN/ERROR_EVALUATING**, không coi 0 fanout.

Cảnh báo fanout tăng0→5% theo window có thể kích hoạt điều tra; nhưng đừng dùng threshold “5% nhân dòng chấp nhận được” cho money hard gate nếu policy yêu cầu0. Rule SLO, hard gate và business remediation đều phải được phiên bản hóa.

### 22.3. Data product nên hiện hai trạng thái

Một dashboard hiển thị:
- **Fact rows preserved: PASS** (9 rows, amount1220).
- **Reference temporal cardinality: FAIL** (C03/C07 overlap).
- **Reference coverage: NEED_REVIEW** (C05 no ref, O1007 null key).
- **Payment grain reconciliation: PASS** (11 payment IDs, paid amount1100), nếu source payments đã FINAL.
- **Publication: BLOCKED/UNDER_REVIEW** tùy contractual CDE policies.

Không nên hiển thị “DQ 100% vì protected join đúng 9 rows” khi những rule khác còn FAIL/UNKNOWN.

## 23. Runbook điều tra khi JOIN bất ngờ tăng số dòng

### 23.1. Triệu chứng khởi phát

Các chỉ báo thường có:
- Số rows trên bảng stage tăng nhiều hơn upstream source count.
- Total `order_amount`/quantity tăng sau JOIN nhưng number of distinct orders không đổi.
- Metric accuracy/reference có mismatch hoặc một customer xuất hiện nhiều segments.
- Query JOIN chậm đột ngột, hash table/sort spill tăng, memory pressure hoặc DB temp files.
- Báo cáo doanh thu theo segment cộng lên **lớn hơn** tổng doanh thu nguồn.
- Một worker sau retry/backfill có kết quả khác so với lần chạy đầu.

Đừng gắn tất cả vào một nhãn “duplicate data”: hãy xác định **grain** trước rồi tìm **first JOIN node** bắt đầu làm tăng multiplicity không được phép.

### 23.2. Quy trình điều tra 15 bước

1. **Ghi nhận** incident/run ID, affected dataset/consumer, severity và owner phụ trách.
2. **Cố định chứng cứ**: source snapshot/cutoff, rule implementation version, query text/hash, plan và thời gian chạy.
3. **Viết hợp đồng grain:** nguồn là một row/order, detail hay revision? Output mong một row/order hay payment row?
4. **Lấy baseline:** `COUNT(*)`, `COUNT(DISTINCT fact_id)`, sum additive measures **trước JOIN**; kiểm currency, eligibility và NULL.
5. **Đo từng stage JOIN**, không chỉ cuối pipeline; stage nào bắt đầu thay multiplicity?
6. **Phân nhóm per fact key** và phát hiện missing/over-multiplied IDs; không dựa vào overall ratio.
7. **Đếm matches phía phải** theo khóa đầy đủ, bao gồm tenant/source/validity interval.
8. **Tách expected 1:N** khỏi unexpected fanout; payments có thể hợp lệ trong khi customer active versions không được >1.
9. **Kiểm SCD2 as-of và overlap** theo order event/booking time, không chỉ nhìn latest dimension.
10. **Kiểm null key/unmatched** và các filter ở `WHERE` đã làm LEFT JOIN mất dòng chưa.
11. **Kiểm monetary conservation** cho order amount từ order grain và payment amount từ payment grain.
12. **Xây protected output** bằng pre-aggregate child, verified 0/1 reference cardinality và trạng thái lỗi rõ.
13. **Đối chiếu again** per-key, total, SCD ambiguity và publication rule; không tự chọn một version chưa được duyệt.
14. **Khắc phục** join predicate, uniqueness constraint, source overlap, watermark/correction và SQL code với change approval.
15. **Đóng** sau rerun trên source snapshots có version, alerts sạch, owner/steward xác nhận và downstream restatement nếu trước đó đã phát hành sai.

### 23.3. Ai chịu trách nhiệm phần nào?

| Hiện tượng | Owner xử lý chính | Nhóm phối hợp |
|---|---|---|
| JOIN thiếu as-of predicate | SQL/data pipeline owner | Data steward, QA |
| C03/C07 overlap active versions | Customer source owner | Steward/CRM governance |
| SUM order_amount sau JOIN payments | BI/analytics engineer | Finance data owner |
| C05 không có reference | Customer/source catalog owner | Order owner |
| O1007 customer_id NULL | Order producer owner | Business rule owner |
| C09 unreferenced dimension | Reference steward đánh giá applicability | Source/consumer |
| Snapshot/pipeline chưa FINAL | Platform/SRE + manifest owner | DQ evaluator |
| Sửa historical reports | Consumer/finance business owner | Steward, audit |

**C09 không mặc nhiên là issue**: unused reference key có thể hoàn toàn hợp pháp. Cần rule contract trước khi mở incident.

### 23.4. Khi nào nên HOLD publication?

Một ví dụ chính sách:
- Order-level amount không bảo toàn → **BLOCKED** cho financial CDE.
- Reference as-of có >1 active version → **HOLD** segment breakdown, bất kể overall row count đã phục hồi.
- Reference catalog chưa FINAL → **UNKNOWN/HOLD** thay vì gắn NO_REFERENCE đã xác nhận.
- Query evaluator fail/OOM → **ERROR_EVALUATING**, không tự coi fanout=0.
- Consumer dùng bảng detail nhưng ghi tổng order_amount → cần fix metric grain; đừng “dọn” các payment rows hợp lệ để làm đẹp output.
- Missing customer key có thể chấp nhận cho use case nào đó theo policy, nhưng phải tách NOT_APPLICABLE/FAIL rõ và không giả MATCHED_UNIQUE.

## 24. Những lỗi triển khai SQL cần tránh

| Anti-pattern | Vì sao sai | Cách làm đúng |
|---|---|---|
| JOIN customer SCD2 chỉ trên customer_id | Historical versions tạo nhiều matches | As-of half-open interval |
| As-of vẫn có 2 active rows mà tự chọn latest | Che source overlap/ambiguity | Cardinality=0/1/>1 + review |
| Join payments 1:N rồi SUM order_amount | Order amount bị nhân | Pre-aggregate child theo order_id |
| Join hai children không pre-aggregate | m×n per order | Separate child summaries |
| Coi mọi output có nhiều rows là dữ liệu sai | Detail grain hợp lệ | Xác định expected output grain |
| Coi COUNT(DISTINCT order_id) đủ | Không thấy 9 IDs nằm trong17 rows | Per-key multiplicity và sums |
| Coi COUNT(*) sau LEFT JOIN là match count | Unmatched rows vẫn được đếm | COUNT(non-null right PK) |
| Đặt as-of filter phía reference vào WHERE | LEFT biến thành inner | Predicate ở ON |
| SELECT DISTINCT * để “khử trùng” | Có thể giữ nhiều rows hoặc mất detail | Sửa JOIN/policy |
| SUM(DISTINCT order_amount) | Hai orders có cùng tiền bị gộp | SUM tại order grain |
| Group theo customer rồi nghĩ fanout biến mất | Amount đã nhân trước GROUP | Reconcile trước GROUP |
| ROW_NUMBER=1 chọn reference version ngẫu nhiên | Mất bằng chứng xung đột | Fail closed cho >1 valid row |
| MIN(segment) khi count>1 | Lấy chuỗi nhỏ nhất, không có authority | NULL segment + AMBIGUOUS |
| COALESCE(NULL customer_id,'UNKNOWN') | Gộp nhiều business keys không khớp | Rule NULL riêng |
| Dùng IS NOT DISTINCT FROM cho business key chưa xác minh | NULL-NULL thành match giả | Chỉ dùng khi contract cho phép |
| JOIN thiếu tenant_id/source_system | Cross-tenant fanout | Composite business identity |
| JOIN time theo ngày, bỏ timezone | Lệch effective interval | TIMESTAMPTZ + UTC/cutoff |
| Dùng `BETWEEN from AND to` cho SCD2 | Hai biên đều đóng, chồng tại chuyển version | [from,to) |
| Coi valid_to NULL là version lỗi | Mất open-ended valid SCD rows | Open-ended interval đúng |
| Tạo unique index trên customer_id ở SCD2 | Cản historical versions hợp lệ | No-overlap constraint temporal |
| Chỉ thêm index để giảm fanout | Index tăng tốc, không thay cardinality | Data rule và JOIN predicate |
| Khai báo FK rồi tin output one-to-one | FK không giới hạn child 1:N | Explicit uniqueness contract |
| So sum order/payment mà bỏ transaction status | Partial/unpaid hợp lệ bị coi sai | Payment business reconciliation riêng |
| SUM USD và VND cùng metric | Accuracy sai | Currency/unit cohorts |
| Source snapshot thay giữa baseline và JOIN | So hai populations khác nhau | Same MVCC/cutoff/version |
| Chỉ chạy tests trên 9 rows vui vẻ | Không phát hiện skew khi scale | Negative tests + load |
| Dùng raw event ID làm metric label | High cardinality/PII leak | Aggregate low-cardinality |
| Tắt alarm fanout bằng tăng threshold | Che issue CDE | Versioned risk policy |
| Reference timeout coi là NOT_FOUND | Đổ lỗi sai cho dữ liệu | NOT_FINAL/ERROR/UNKNOWN |
| Xóa rows lỗi rồi báo reconciliation PASS | Trốn numerator và affected amount | Hold/quarantine có audit |
| Lấy 5 unique-matched orders làm total revenue | Bỏ 4 orders chưa giải quyết | Nêu scope và excluded totals |
| Correction ghi đè raw/SCD history | Không tái lập quyết định cũ | Revision, restatement, lineage |
| ALTER bảng reference khi chưa có owner xác minh | Thay business truth không thẩm quyền | Steward/source correction |
| Benchmark chỉ xem elapsed time | Fanout có thể nhanh nhưng sai | Correctness + performance gates |

Những anti-patterns này đều liên quan **dữ liệu, câu truy vấn hoặc định nghĩa metric**, không có một phép SQL “chống nhân dòng” duy nhất đúng cho mọi tình huống.

### 24.1. Khi customer_id không đủ định danh

Một hệ thống đa tenant có thể tái sử dụng cùng `customer_id` ở các tenant khác nhau. Đúng nghĩa khóa có thể là:

~~~sql
-- Mẫu minh họa cho schema có tenant_id:
SELECT
    o.order_id,d.customer_version_id
FROM orders_with_tenant AS o
LEFT JOIN customer_versions_with_tenant AS d
  ON d.tenant_id=o.tenant_id
 AND d.customer_id=o.customer_id
 AND o.booked_at>=d.valid_from
 AND (
      d.valid_to IS NULL OR o.booked_at<d.valid_to
 );
~~~

Đây là **snippet mô hình** không chạy trên các `TEMP TABLE` fixture vì fixture cố ý không có tenant_id. Mục đích: dạy rằng không thể suy functional dependency chỉ từ tên cột `customer_id`; business identity là contract, có thể gồm tenant, source, region hoặc namespace.

### 24.2. Check thời gian không dùng BETWEEN đóng cả hai đầu

~~~sql
-- Không dùng khi version B bắt đầu đúng lúc A kết thúc:
-- o.booked_at BETWEEN d.valid_from AND d.valid_to

-- Dùng:
-- o.booked_at >= d.valid_from
-- AND (d.valid_to IS NULL OR o.booked_at < d.valid_to)
~~~

Với C02: DV02 `valid_to=2026-07-01T00:00Z`, DV03 `valid_from=2026-07-01T00:00Z`. Đúng tại ranh giới, điều kiện nửa mở chọn **DV03**, không chọn cả hai.

## 25. Bài tập thực hành có lời giải

### Bài tập A — Nguồn có bao nhiêu orders và tổng tiền?

Fixture `dqj_orders` có 9 hàng, amounts lần lượt100,200,150,300,120,80,70,90,110.

**Lời giải:** Có **9 distinct order_id**, tổng:
\(100+200+150+300+120+80+70+90+110=\mathbf{1.220}\) VND. Baseline phải đo từ fact trước JOIN.

### Bài tập B — JOIN customer thô khớp bao nhiêu reference rows?

O1001..O1009 có raw match counts lần lượt1,2,2,1,0,1,0,2,1.

**Lời giải:** **10 reference match rows**. Hai orders 0 match vẫn xuất hiện dưới LEFT JOIN; tổng rows là10+2=**12**.

### Bài tập C — Nhân dòng của LEFT JOIN customer lần đầu

Source9 rows; output12. Thừa bao nhiêu?

**Lời giải:** **3 rows**, tương ứng O1002, O1003, O1008 mỗi order bị lặp một lần. Fanout factor=12/9≈**1,333**.

### Bài tập D — Tổng amount sau raw customer JOIN

Extra amounts từ O1002=200, O1003=150, O1008=90.

**Lời giải:** Extra=**440**; joined sum=1220+440=**1.660 VND**. Đó là double counting do grain, không chứng minh đơn hàng thực tăng.

### Bài tập E — DISTINCT order_id có phát hiện fanout không?

Raw JOIN output12 rows nhưng mỗi order_id vẫn có mặt.

**Lời giải:** `COUNT(DISTINCT order_id)=9`, giống base. Chỉ kiểm DISTINCT key sẽ **bỏ sót multiplicity**. Cần `COUNT(*)`, per-key rows và money delta.

### Bài tập F — Tại sao C02 không phải source overlap?

C02 có DV02 đến 01/07 và DV03 bắt đầu đúng 01/07, order booking 09/12.

**Lời giải:** Khoảng nửa mở không giao nhau. Tại booking chỉ **DV03/ENTERPRISE** hợp lệ; raw JOIN nhân vì thiếu as-of predicate, **không phải** vì SCD2 C02 vi phạm.

### Bài tập G — C03 có bao nhiêu active versions?

DV04 có từ01/01 không end; DV05 bắt đầu01/11 không end.

**Lời giải:** Tại 09/12 có **2 active versions** (RETAIL và VIP); reference status **AMBIGUOUS**, không tùy tiện chọn `MAX(valid_from)`.

### Bài tập H — C07 có bao nhiêu active versions?

DV08 và DV09 đều có hiệu lực trong tháng12.

**Lời giải:** Có **2 active versions**; O1008=AMBIGUOUS và segment phải được để NULL/held cho đến khi resolution có chứng cứ.

### Bài tập I — Số rows sau JOIN as-of

As-of matches cộng được9 rows, còn2 orders không khớp trong LEFT JOIN.

**Lời giải:** Output **11 rows**, amount=1220+150+90=**1.460 VND**, còn dư240 do C03/C07.

### Bài tập J — Nhiều bảng con có m×n

O1003 có 2 customer versions raw và2 payments.

**Lời giải:** LEFT JOIN cả hai tạo **4 rows** của O1003; `order_amount=150` bị cộng **600**, dư **450** chỉ riêng order đó so với source.

### Bài tập K — Tổng rows sau double JOIN

Các multiplicities per order là2,2,4,1,1,1,1,4,1.

**Lời giải:** Tổng **17 rows** trên9 orders; excess **8 rows** và fanout factor17/9≈**1,889**.

### Bài tập L — Tổng order amount sau double JOIN

Nguồn1220, output naive2240.

**Lời giải:** \(\Delta=\mathbf{+1.020}\) VND. Không kết luận đó là doanh thu tăng; đây là phép đo lặp nhiều lần theo JOIN.

### Bài tập M — Payment source khác order amount

Payment source có11 payments, total1100; order total1220. Đây có luôn là accuracy violation không?

**Lời giải:** **Không.** O1005 chưa có payment120 và business policy có thể cho phép unpaid order. Muốn kết luận accuracy cần payment-status/currency/cutoff/reference contract, không chỉ so hai totals.

### Bài tập N — Tổng payment amount sau raw double JOIN

O1002, O1003 và O1008 có raw customer versions2; payment totals của ba orders là200,150,90.

**Lời giải:** Extra=200+150+90=**440**. Payment sum bị nhân từ**1.100** lên **1.540 VND**. Một số payments được đếm hai lần vì customer dimension.

### Bài tập O — Đếm payment row occurrences

Trong nguồn có11 unique payment IDs. Sau double JOIN có bao nhiêu nonnull payment occurrences?

**Lời giải:** **16 occurrences**, vẫn **11 distinct payment IDs**. `COUNT(payment_id)` phải so với `COUNT(DISTINCT payment_id)` và source grain.

### Bài tập P — LEFT JOIN với WHERE có giữ unmatched orders?

Một query đặt `o.booked_at>=d.valid_from` ở `WHERE`, trên LEFT JOIN orders/customer.

**Lời giải:** **Không.** Với unmatched d.* NULL, predicate là UNKNOWN và WHERE loại rows, khiến O1005/O1007 mất. Điều kiện as-of phía phải nên được đặt ở ON nếu contract giữ mọi order.

### Bài tập Q — NULL join key có phải NO_REFERENCE không?

O1007 có customer_id NULL và vẫn có payment70.

**Lời giải:** Reference status của O1007 là **NULL_KEY**, không tự coi giống C05 (có nonnull C05 nhưng không tìm thấy reference). Payment vẫn hợp lệ ở payment grain theo fixture.

### Bài tập R — C05 nonnull nhưng không có reference

O1005 có customer_id C05; dimension không có C05.

**Lời giải:** **NO_REFERENCE** (nếu dimension snapshot FINAL). LEFT JOIN vẫn giữ O1005 với order_amount120, không làm biến mất nguồn.

### Bài tập S — C09 có phải lỗi hay không?

Customer dimension có C09 nhưng không order nào dùng C09.

**Lời giải:** C09 là **unreferenced reference key**, không tự là error. Tùy hợp đồng dimension coverage; không gắn orphan invalid khi business không yêu cầu mọi customer phải có order.

### Bài tập T — Phân bố reference statuses

Trong 9 orders, active version counts là1,1,2,1,0,1,0,2,1.

**Lời giải:** **5 MATCHED_UNIQUE, 2 AMBIGUOUS, 1 NO_REFERENCE, 1 NULL_KEY**. Cần định nghĩa mục đích sử dụng trước khi gắn publish PASS/FAIL.

### Bài tập U — Tổng tiền unique-matched subset

O1001,O1002,O1004,O1006,O1009 là unique-matched.

**Lời giải:** 100+200+300+80+110=**790 VND**. Đây là **subtotal của năm đơn** có reference chính xác, không phải tổng doanh thu toàn bộ 9 orders.

### Bài tập V — Tổng tiền chưa có reference resolution

O1003 và O1008 ambiguous, O1005 no reference, O1007 null key.

**Lời giải:** Ambiguous=150+90=**240**; no ref=**120**; null key=**70**. Tổng under-review=**430**, 790+430=1.220. Không ghi 430 là nguồn sai tiền; đó là **giá trị facts có reference issue**.

### Bài tập W — Protected join bảo toàn những gì?

Pre-aggregate payments theo order_id; customer matches được đếm bằng LATERAL, status và segment chỉ cấp khi đúng một match.

**Lời giải:** Output có **9 rows, 9 distinct IDs, order amount1.220, payment rows11, payment total1.100**. Tuy nhiên C03/C07 vẫn AMBIGUOUS và không được gắn segment tùy tiện.

### Bài tập X — EXISTS có kiểm uniqueness không?

Với C03, một subquery `EXISTS` as-of trả TRUE.

**Lời giải:** TRUE chỉ chứng minh **có ít nhất một** active version, không chứng minh **có đúng một**. Dùng `COUNT(*)` để phân biệt0/1/>1 khi hợp đồng cần 0..1.

### Bài tập Y — C02 chạm ranh giới thời gian

DV02 kết thúc đúng lúc DV03 bắt đầu. Có được dùng `BETWEEN valid_from AND valid_to` cho cả hai đầu không?

**Lời giải:** **Không**. BETWEEN đóng hai biên, có thể chọn cả DV02 và DV03 ngay thời điểm chuyển giao. Dùng `valid_from<=booked_at AND booked_at<valid_to` (hoặc valid_to IS NULL).

### Bài tập Z — SUM(DISTINCT amount) làm mất tiền thật

Hai orders A và B đều có amount100.

**Lời giải:** Correct source sum=**200**, `SUM(DISTINCT amount)=100`. Giá trị amount không phải identity của order; không dùng DISTINCT amount chống nhân dòng.

### Bài tập AA — As-of customer rồi JOIN payment vẫn cần tiền tổng hợp?

Nếu JOIN as-of customer trực tiếp payments, O1003 và O1008 vẫn có2 active versions và mỗi order2 payments; O1001 có1 version/2 payments.

**Lời giải:** Vẫn bị fanout: 16 rows và `SUM(order_amount)=2.040` ở output. Điều kiện thời gian sửa C02 nhưng **không** sửa overlap C03/C07 hoặc payment 1:N; cần protected as-of status và pre-aggregate payments.

### Bài tập AB — Hai gates khác nhau

Protected output có9 rows và amount1.220; reference status có2 ambiguous,1 missing,1 null.

**Lời giải:** **Fact grain/amount preservation PASS**, nhưng **reference quality FAIL/NEED_REVIEW**. Một decision publish cho segment/revenue breakdown cần xem cả hai, không chỉ row count.

### Bài tập AC — Source dimension snapshot chưa FINAL

C05 không khớp ở snapshot đang ingest thiếu partition. Có được ghi chính thức `REFERENCE_NOT_FOUND_FINAL` không?

**Lời giải:** **Chưa.** Cần manifest/cutoff/reference evidence. Khi chưa FINAL: REFERENCE_PENDING/UNKNOWN; không biến tạm thời thiếu reference thành confirmed missing hay quality PASS.

### Bài tập AD — Khi nào đóng một incident fanout?

Đã sửa JOIN thành preaggregate và as-of; 9 rows/1.220 đúng, nhưng C03/C07 còn hai active versions.

**Lời giải:** Chỉ có thể đóng **một phần** lỗi SQL-grain; phải giữ reference overlap incident mở hoặc có resolution có thẩm quyền, lưu regression tests và xác minh downstream restatement. Không đóng toàn bộ data-quality incident chỉ vì một phép tổng về đúng.

## 26. Golden tests G01–G50: từ chặn nhân dòng tới kiểm reference đúng

### 26.1. Ma trận golden result

| ID | Assertion | Expected |
|---|---|---|
| G01 | `dqj_orders` rows | **9** |
| G02 | Base distinct order_id | **9** |
| G03 | Base SUM(order_amount) | **1.220** |
| G04 | `dqj_customer_versions` rows | **11** |
| G05 | `dqj_payments` rows | **11** |
| G06 | Payment source total | **1.100** |
| G07 | Customer raw matched reference rows | **10** |
| G08 | Customer raw LEFT unmatched output rows | **2** |
| G09 | Customer raw LEFT output rows | **12** |
| G10 | Customer raw extra rows vs base | **3** |
| G11 | Customer raw SUM(order_amount) | **1.660** |
| G12 | Customer raw monetary delta | **+440** |
| G13 | Customer raw distinct order_id | **9**, không phát hiện fanout một mình |
| G14 | Customer as-of matched reference rows | **9** |
| G15 | Customer as-of LEFT output rows | **11** |
| G16 | Customer as-of SUM(order_amount) | **1.460** |
| G17 | Customer as-of monetary delta | **+240** |
| G18 | C02 raw/as-of match counts | **2/1** |
| G19 | C03 as-of count | **2**, AMBIGUOUS |
| G20 | C07 as-of count | **2**, AMBIGUOUS |
| G21 | Raw customer + raw payments LEFT JOIN rows | **17** |
| G22 | Raw double JOIN extra rows | **8** |
| G23 | Raw double JOIN SUM(order_amount) | **2.240** |
| G24 | Raw double JOIN order monetary delta | **+1.020** |
| G25 | Raw double JOIN payment row occurrences | **16** |
| G26 | Raw double JOIN distinct payment IDs | **11** |
| G27 | Raw double JOIN SUM(paid_amount) | **1.540** |
| G28 | Raw double JOIN payment monetary delta | **+440** |
| G29 | Orders LEFT JOIN raw payments alone | **12 rows** |
| G30 | SUM(order_amount) ở payment-only LEFT JOIN | **1.560** |
| G31 | Preaggregated payment rows/orders | **8 order groups** |
| G32 | Protected one-row-per-order result rows | **9** |
| G33 | Protected SUM(order_amount) | **1.220** |
| G34 | Protected SUM(payment_count) | **11** |
| G35 | Protected SUM(payment_total) | **1.100** |
| G36 | MATCHED_UNIQUE orders | **5** |
| G37 | AMBIGUOUS orders | **2** |
| G38 | NO_REFERENCE orders | **1** |
| G39 | NULL_KEY orders | **1** |
| G40 | MATCHED_UNIQUE order amount | **790** |
| G41 | AMBIGUOUS order amount | **240** |
| G42 | NO_REFERENCE order amount | **120** |
| G43 | NULL_KEY order amount | **70** |
| G44 | Unreferenced customer dimension key | **C09**, không tự là lỗi |
| G45 | Raw customer fanout order IDs | **O1002,O1003,O1008** |
| G46 | As-of ambiguous order IDs | **O1003,O1008** |
| G47 | C02 temporal interval overlap | **0**, two adjacent versions |
| G48 | Hai distinct orders cùng amount100 | `SUM=200`, `SUM(DISTINCT)=100` |
| G49 | Protected facts vs reference gate | **PASS** fact, **FAIL** reference |
| G50 | SQL/Java fixture parity | **9 orders, 11 versions, 11 payments**, same amounts/times |

Một golden test không được chỉ hỏi tổng số hàng; test phải xác định **grain, source snapshot, rule version, expected cardinality, money unit và time interval**. Những tests “không tự là lỗi” (ví dụ C09) là về **ngữ nghĩa**, không phải số học.

### 26.2. SQL test 5 stages, trả 0 dòng nếu khớp

~~~sql
WITH expected(
    stage,expected_rows,expected_keys,expected_amount
) AS (
  VALUES
    ('BASE_ORDERS'::TEXT,9,9,1220::NUMERIC),
    ('JOIN_CUSTOMER_RAW',12,9,1660::NUMERIC),
    ('JOIN_CUSTOMER_ASOF',11,9,1460::NUMERIC),
    ('JOIN_CUSTOMER_PLUS_PAYMENTS_RAW',
     17,9,2240::NUMERIC),
    ('PROTECTED_ONE_ROW_PER_ORDER',
     9,9,1220::NUMERIC)
)
SELECT
    e.stage,
    e.expected_rows,s.row_count AS actual_rows,
    e.expected_keys,s.distinct_order_ids,
    e.expected_amount,s.amount
FROM expected AS e
LEFT JOIN dqj_stage_comparison AS s
  ON s.stage=e.stage
WHERE s.stage IS NULL
   OR s.row_count IS DISTINCT FROM e.expected_rows
   OR s.distinct_order_ids
        IS DISTINCT FROM e.expected_keys
   OR s.amount IS DISTINCT FROM e.expected_amount
ORDER BY e.stage;
~~~

Kỳ vọng **0 rows**. Nếu sai, không “sửa golden” theo output: kiểm source fixture, JOIN predicates, grain và cutoff.

### 26.3. SQL test từng order reference status

~~~sql
WITH expected(
    order_id,active_versions,reference_status
) AS (
 VALUES
    ('O1001'::TEXT,1,'MATCHED_UNIQUE'::TEXT),
    ('O1002',1,'MATCHED_UNIQUE'),
    ('O1003',2,'AMBIGUOUS'),
    ('O1004',1,'MATCHED_UNIQUE'),
    ('O1005',0,'NO_REFERENCE'),
    ('O1006',1,'MATCHED_UNIQUE'),
    ('O1007',0,'NULL_KEY'),
    ('O1008',2,'AMBIGUOUS'),
    ('O1009',1,'MATCHED_UNIQUE')
)
SELECT
    e.order_id,
    e.active_versions AS expected_matches,
    s.active_versions AS actual_matches,
    e.reference_status AS expected_status,
    s.reference_status AS actual_status
FROM expected AS e
LEFT JOIN dqj_customer_match_status AS s
  ON s.order_id=e.order_id
WHERE s.order_id IS NULL
   OR s.active_versions
       IS DISTINCT FROM e.active_versions
   OR s.reference_status
       IS DISTINCT FROM e.reference_status
ORDER BY e.order_id;
~~~

Kỳ vọng **0 rows**. Test này bắt được việc lỡ dùng unscoped JOIN với C02 hoặc lỡ chọn một version của C03/C07 rồi gắn MATCHED_UNIQUE.

### 26.4. SQL test không có output fact-key multiplication

~~~sql
SELECT
    order_id,
    COUNT(*) AS rows_per_order
FROM dqj_protected_orders
GROUP BY order_id
HAVING COUNT(*)<>1;
~~~

Kỳ vọng **0 rows**. Kèm với kiểm no missing/extra keys và total money; một output không có duplicate **vẫn có thể thiếu orders**, nên chỉ query này chưa đủ.

### 26.5. SQL assertion tổng và số dư

~~~sql
WITH b AS (
    SELECT
      COUNT(*) AS n,
      SUM(order_amount) AS amount
    FROM dqj_orders
), p AS (
    SELECT
      COUNT(*) AS n,
      SUM(order_amount) AS amount,
      SUM(payment_count) AS payment_count,
      SUM(payment_total) AS payment_total
    FROM dqj_protected_orders
), pay AS (
    SELECT
      COUNT(*) AS source_payment_rows,
      SUM(paid_amount) AS source_paid_amount
    FROM dqj_payments
)
SELECT
    b.n AS source_orders,
    p.n AS protected_orders,
    b.amount AS source_amount,
    p.amount AS protected_amount,
    pay.source_payment_rows,
    p.payment_count,
    pay.source_paid_amount,
    p.payment_total,
    (
       b.n=p.n AND b.amount=p.amount
       AND pay.source_payment_rows=p.payment_count
       AND pay.source_paid_amount=p.payment_total
    ) AS golden_fact_and_payment_pass
FROM b CROSS JOIN p CROSS JOIN pay;
~~~

Kỳ vọng `golden_fact_and_payment_pass=TRUE`. Đây là **grain/amount check**, không cho phép bỏ qua hai AMBIGUOUS references.

### 26.6. Những negative tests cần bổ sung khi chuyển sang production

| Kiểm thử | Expected |
|---|---|
| Customer version intervals chạm nhau ở end/start | Không xem là overlap |
| Customer SCD2 intervals thực sự giao nhau | AMBIGUOUS/fail gate |
| Valid_to NULL | Open-ended validity, không xem là invalid |
| JOIN thiếu tenant_id | Detect fanout hoặc cross-tenant mismatch |
| Nhiều source systems dùng cùng customer_id | Join theo composite identity đúng |
| Order.customer_id NULL | NULL_KEY hoặc NOT_APPLICABLE theo policy, không “unknown customer” giả |
| Fact nonnull key nhưng reference chưa FINAL | REFERENCE_PENDING, không NO_REFERENCE_FINAL |
| LEFT JOIN filter ở WHERE | Detect mất base keys |
| Hai orders khác nhau amount bằng nhau | SUM(DISTINCT) không được làm tổng |
| Fact amount NULL nếu schema cho phép | Không tự COALESCE 0 trước validity check |
| Source order ID duplicate | Source-level uniqueness incident riêng |
| Payment duplicate event ID/replay | Idempotency conflict check |
| Partial/refund payment | Reconcile theo business status/currency |
| Source revision/correction | Versioned restatement, không overwrite |
| Join output 9 rows do mất1+nhân1 | Per-key multiplicity gate FAIL |
| JOIN đúng rows nhưng chọn sai segment | Reference identity/accuracy gate FAIL |
| One-to-many detail grain được cho phép | Không false FAIL nếu contract detail |
| JOIN condition có OR/wildcard | Risk duplicate comparisons được kiểm |
| Query optimizer thay plan | Correctness invariant không đổi |
| Reference lookup timeout | ERROR_EVALUATING, không PASS |
| Monitoring window chưa FINAL | Không gán ratio 0 |
| Many-to-many skew 10.000×10.000 | Memory/latency/volume guard |
| Currency mix không có conversion policy | Monetary reconciliation BLOCK |
| Rule version đổi giữa before/after | Non-comparable, re-evaluate |
| Dashboard chạy trên sample errors | Không suy full population |
| Query DISTINCT che original rows | Golden per-key + lineage ngăn silent loss |

## 27. Checklist nghiệm thu

- [ ] Đã xác định grain gốc của từng bảng: order, customer version, payment.
- [ ] Đã xác định grain output mong đợi trước khi viết JOIN.
- [ ] Join keys có namespace/tenant/source/case/trim semantics rõ.
- [ ] Source PK business identity và technical/revision keys được phân biệt.
- [ ] Có source snapshot/cutoff/manifest/rule versions cho phép so sánh.
- [ ] Trước JOIN đã lưu row count, distinct facts, NULL keys và additive measures.
- [ ] Sau từng JOIN stage đều so count, multiplicity, measures và missing keys.
- [ ] Không dùng COUNT(DISTINCT fact_id) làm phép kiểm duy nhất.
- [ ] Không dùng SELECT DISTINCT để tự “sửa” fanout.
- [ ] Không dùng SUM(DISTINCT measure) chống nhân tiền.
- [ ] LEFT JOIN filter ở ON giữ unmatched facts đúng contract.
- [ ] Temporal JOIN dùng [valid_from,valid_to) và đúng fact event/booking time.
- [ ] SCD2 no-overlap được kiểm, kể cả NULL open-ended và timezone boundary.
- [ ] Khi count active reference>1, giữ AMBIGUOUS và không chọn segment.
- [ ] Với 0 reference matches, phân biệt NO_REFERENCE, NULL_KEY, NOT_FINAL.
- [ ] Reference unused key không tự bị coi invalid nếu không có rule.
- [ ] Payment 1:N được công nhận là grain hợp lệ; không “dedup” payments thật.
- [ ] Child payments đã preaggregate về order_id khi output là order-level.
- [ ] Money/currency/unit/payment state và refund/correction được xử lý đúng.
- [ ] Source base amount không lấy từ bảng joined raw để đối soát chính nó.
- [ ] Kiểm output one-row-per-order theo từng order, không chỉ total rows.
- [ ] Kiểm no missing IDs và no extra IDs hai chiều.
- [ ] Quy tắc hard gate bảo vệ financial CDE và segment breakdown.
- [ ] Accuracy/reference snapshot có đủ evidence hay ghi UNKNOWN riêng.
- [ ] Có evidence ledger cho mỗi fanout offender, overlap interval và source refs.
- [ ] Metrics/alert source, run, rule và time grain rõ.
- [ ] Monitoring cardinality không gắn raw customer/order IDs.
- [ ] SQL EXPLAIN/actual vs estimates được đánh giá ở volume đại diện.
- [ ] Temp disk spill, join skew, hash/sort memory và query p95 được đo.
- [ ] Index có thể tối ưu nhưng không thay uniqueness/temporal semantics.
- [ ] Không dọn lỗi bằng arbitrary ROW_NUMBER/RANK unless policy approved.
- [ ] Incidents được phân owner cho pipeline, customer source và BI/finance.
- [ ] Correction/replay có revision, idempotency và restatement.
- [ ] Golden fixture có 9 orders, 11 customer versions, 11 payments.
- [ ] Golden raw JOIN12 rows, as-of JOIN11 rows, raw double JOIN17 rows.
- [ ] Golden order amounts1220,1660,1460,2240; protected1220.
- [ ] Golden payments source1100, naive double JOIN1540; protected1100.
- [ ] Golden statuses 5 unique,2 ambiguous,1 missing,1 NULL.
- [ ] Gold G01–G50 và 30 bài tập A–AD có đáp án nhất quán.
- [ ] Code PostgreSQL/Java chỉ được coi đã chạy khi có execution evidence thật.
- [ ] Không đánh dấu chất lượng PASS khi protected fact grain PASS nhưng reference gate FAIL.
- [ ] Có owner và SLA khi reference source chưa được khắc phục hoặc evaluator lỗi.

## 28. Ghi nhớ

1. **Một phép JOIN có thể đúng về SQL nhưng sai về grain.** Trong ví dụ, 9 orders được nối với customer versions tạo12 rows; nối thêm payments tạo17 rows vì quan hệ 1:N/temporal chưa được quản lý đúng.
2. **Đối chiếu trước/sau phải gồm keys, rows và additive measures.** `COUNT(DISTINCT order_id)` vẫn9 suốt, nhưng `SUM(order_amount)` tăng1220→1660→2240 nếu tính trên output bị nhân.
3. **SCD2 cần thời điểm phù hợp.** JOIN nửa mở theo `booked_at` loại phiên bản C02 cũ, nhưng không thể tự loại C03/C07 overlap; 11 as-of rows vẫn chứa240 VND lặp.
4. **Payments hợp lệ có thể có nhiều dòng cho một order.** Để giữ order grain, aggregate payments theo order_id trước khi JOIN; đừng xóa/SELECT DISTINCT payments thật.
5. **Một reference có >1 match as-of là tình trạng cần điều tra.** Protected view trả 9 rows/1.220 VND và gắn AMBIGUOUS, không tùy tiện chọn segment. 5 unique references chỉ bao 790 VND.
6. **Null/missing/unknown là các trạng thái khác nhau.** C05 không có reference, O1007 có NULL join key, còn nguồn reference chưa FINAL trong production cần trạng thái PENDING/UNKNOWN độc lập.
7. **Kiểm theo từng khóa và source snapshot.** Tổng rows bằng nhau có thể che một key mất và key khác bị nhân; tổng tiền đúng không tự chứng minh segment/reference đúng.
8. **Chất lượng dữ liệu là nhiều chiều.** Row multiplication tác động trực tiếp tới uniqueness và accuracy, nhưng còn liên quan completeness, validity, consistency và timeliness theo contract.
9. **Correctness là điều kiện trước hiệu năng.** Index/EXPLAIN/preaggregation làm JOIN hiệu quả hơn nhưng không được dùng DISTINCT, filter ngầm hoặc revision overwrite để che source evidence.
10. Bài học “So sánh dữ liệu trước và sau phép nối để phát hiện nhân dòng” giúp biến nghi ngờ tăng số hàng thành **quy tắc có mẫu số rõ, SQL tái lập được, Java đối chiếu và quy trình xử lý có người chịu trách nhiệm** trong dịch vụ DATA_QUALITY.












