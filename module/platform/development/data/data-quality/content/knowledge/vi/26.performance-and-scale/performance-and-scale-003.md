# Đẩy phép kiểm tra xuống nơi lưu trữ dữ liệu

## 1. Vấn đề: kiểm tra đúng nhưng đọc quá nhiều dữ liệu

Một pipeline **DATA_QUALITY** cần kiểm tra độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời. Một cách cài đặt đơn giản là **đọc tất cả** các bản ghi từ kho lưu trữ về ứng dụng Java, rồi mới chọn ngày, tenant, xác định trùng lặp và chạy các quy tắc. Logic có thể đúng trên bộ dữ liệu nhỏ nhưng khi nguồn tăng tới hàng trăm triệu bản ghi, chi phí **I/O, truyền dữ liệu, CPU, bộ nhớ và thời gian hoàn tất** có thể tăng rất nhanh.

Ví dụ nhóm vận hành chỉ cần kiểm dữ liệu ngày **2026-12-09** của **tenant A**:

```text
Không tối ưu:
  đọc toàn bộ 3 ngày + mọi tenant
  → chuyển các rows về ứng dụng
  → lọc ngày/tenant
  → xác định logical events
  → tính null rate, validity, reconciliations

Có pushdown:
  ghi rõ source snapshot và ngày/tenant cần kiểm
  → storage bỏ qua partitions/row groups không liên quan
  → xử lý số rows còn lại với nguyên tắc dedupe an toàn
  → chỉ chuyển metrics/invalid evidence cần thiết
  → đối chiếu coverage/manifest độc lập
```

**Predicate pushdown** là việc chuyển điều kiện lọc đủ điều kiện xuống tầng thực sự quét dữ liệu, thay vì sau khi đã đọc toàn bộ về ứng dụng. **Projection pushdown** chỉ đọc các cột cần thiết. **Partial aggregation pushdown** tính các tổng trung gian gần dữ liệu. **Partition pruning** bỏ qua các partitions không thể thỏa điều kiện; các cơ chế này bổ sung nhau nhưng **không đồng nghĩa**.

**Quy tắc quan trọng:** tối ưu chỉ thành công nếu **kết quả DATA_QUALITY không đổi** theo cùng snapshot, phạm vi, mẫu số, rule version và ngữ nghĩa xử lý. Việc quét ít hơn nhưng bỏ mất lỗi, làm sai denominator hoặc bỏ qua source coverage là **thất bại**, không phải tăng hiệu năng.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **lọc trước khi đọc (pushdown)** với lọc sau khi đã vật lý đọc dữ liệu; nhận diện partition pruning, data skipping, projection và partial aggregates.
2. Xác định phép kiểm nào nên chạy gần kho dữ liệu bằng SQL, phép nào vẫn cần Java/domain services/reference snapshots.
3. Viết truy vấn có bộ lọc **SARGable**, dùng đúng thời gian, tenant, partition, null semantics và mẫu số.
4. Phân tích ảnh hưởng của dedup, late corrections, join cardinality và filter order đến tính đúng của rule.
5. Tính các số kiểm soát trên bộ dữ liệu cố định **14 physical receipts / 12 logical events**, gồm hai receipts gửi lại, ba partitions ngày và hai tenants.
6. So sánh đường quét **14→6 physical rows** khi prune một ngày, rồi **6→4 matching physical rows** khi lọc tenant A, cuối cùng **3 logical evaluations**; không đánh đồng số rows match với bytes thực sự đọc.
7. Thực hành PostgreSQL `VALUES`/`GROUP BY FILTER` và Java 17 để bảo toàn cùng một kết quả giữa baseline và plan tối ưu.
8. Đọc `EXPLAIN (ANALYZE, BUFFERS)`, thiết kế benchmark công bằng, giám sát source/evaluation coverage và ngăn các tối ưu gây sai dữ liệu.

### 1.2. Chỉ số hiệu năng khác chỉ số chất lượng

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| **Hiệu năng** | Physical bytes/rows read, partitions scanned, elapsed time, CPU, network traffic | Cần bao nhiêu tài nguyên để thực hiện kiểm tra? |
| **Kết quả rule** | `invalid_n,assessed_n,pass_n,fail_n`, reason codes | Dữ liệu có đáp ứng rule hay không? |
| **Độ bao phủ** | Expected/observed/evaluated logical records và windows | Có bỏ sót dữ liệu hoặc rule chưa chạy không? |
| **Định danh** | Verified duplicate receipts, identity conflicts, event revisions | Những delivery nào là cùng logical event? |
| **Tính tái lập** | Snapshot, rule/code version, reference cutoff, query plan version | Hai lần benchmark có đang đo cùng bài toán? |

Nếu bytes scanned giảm 80% nhưng `assessed_n` giảm vì bộ lọc vô ý bỏ các rows không hợp lệ, **không** được tuyên bố quy tắc hiệu quả hơn về tổng thể. Cần hai bộ kiểm chứng: **performance counters** và **quality equivalence oracle**.

## 2. Đẩy kiểm tra xuống storage là gì?

### 2.1. Bốn tầng thường gặp

```mermaid
flowchart LR
    A["Source manifest + snapshot"]
    B["Storage: partitions, indexes, row groups"]
    C["Query engine: filters, joins, aggregates"]
    D["Rule engine: SQL/Java semantics"]
    E["DQ ledger: outcomes, coverage, evidence"]
    A --> B
    B --> C
    C --> D
    D --> E
    A --> E
```

**Đẩy được một điều kiện xuống** không có nghĩa quy tắc chạy hoàn toàn trong storage. Một số engines có thể đẩy predicates hoặc aggregate tới connector, nhưng phải kiểm **physical plan** xem điều đó có xảy ra và có an toàn với schema/semantics hay không.

### 2.2. Partition pruning

Một kho chia dữ liệu theo `business_day`:

```text
orders/business_day=2026-12-08/part-...
orders/business_day=2026-12-09/part-...
orders/business_day=2026-12-10/part-...
```

Nếu query có `WHERE business_day=DATE '2026-12-09'` và engine biết partition metadata, có thể chỉ mở partition ngày 09. Nếu query **không có** điều kiện partition, engine có thể phải xét mọi ngày; nếu dùng một hàm trên cột (ví dụ `DATE(event_ts)`) thì khả năng prune phụ thuộc engine, partition expression và tối ưu hóa.

**Giới hạn:** partition pruning chỉ bỏ qua partitions không phù hợp theo metadata. Việc trong một partition vẫn phải đọc nhiều row groups hay không là câu chuyện **data skipping/index/projection** khác.

### 2.3. Predicate pushdown, index và row-group skipping

Điều kiện `tenant_id='A'` có thể được áp:

1. **Sau khi đọc** cả partition ngày09 (lọc trong ứng dụng): vẫn đọc sáu physical receipts của ngày đó.
2. **Trong query engine sau storage read:** giảm rows chuyển qua operator tiếp theo, nhưng physical I/O có thể vẫn là sáu.
3. **Tại storage connector/index/row group:** nếu metadata, ordering, indexes hoặc clustering đủ phân biệt tenant A/B, có thể bỏ qua bytes/blocks chỉ chứa tenant B.

Không được kết luận “WHERE tenant A chỉ có bốn receipts nên storage chỉ đọc bốn receipts” nếu không có bằng chứng của physical plan. Một Parquet row group chứa cả A/B có thể vẫn cần đọc page/block cho một số cột; một SQL B-tree có thể giúp tìm key, nhưng optimizer không luôn chọn index scan.

### 2.4. Projection pushdown

Rule cần `event_id,tenant_id,business_day,customer_id,quantity,unit_price,declared_total` không nên tải toàn bộ payload lớn chứa address, notes, attachments hay raw PII.

```sql
SELECT
  event_id,tenant_id,business_day,
  customer_id,quantity,unit_price,declared_total
FROM dq_raw_order_receipts
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A';
```

Khi lưu trữ dạng cột và connector hỗ trợ, engine có thể chỉ đọc các cột cần. Tuy nhiên, một row-store vẫn có thể đọc pages chứa cả row; **số cột trong SELECT không bằng bytes tiết kiệm thực**. Kiểm physical metrics thay vì suy đoán.

### 2.5. Partial aggregation pushdown

Một kho phân tán có thể tính trên từng shard:

```text
shard 1: assessed_n=100, invalid_n=9
shard 2: assessed_n=200, invalid_n=31
combined: assessed_n=300, invalid_n=40
invalid_rate=40/300=13.33...%
```

**Đúng:** gộp hai **count** rồi chia. **Sai:** lấy trung bình đơn giản hai tỷ lệ `9%` và `15.5%` thành `12.25%` vì bỏ qua mẫu số. Cũng không được cộng local `COUNT(DISTINCT business_key)` giữa shards nếu cùng key xuất hiện ở nhiều shards; cần một thuật toán distinct toàn cục hoặc contract partition key không giao nhau.

### 2.6. Data-skipping metadata không thay được rule evaluation

Object storage có thể lưu **min/max, null count, row count, dictionary/bloom filter** cho từng row group hoặc file. Những thống kê này hữu ích để **bỏ qua vùng không liên quan**, nhưng không phải lúc nào cũng đủ để chứng minh:

- Referential integrity với external customer catalog ở đúng snapshot/as-of.
- Accuracy so với một nguồn sự thật có version.
- Uniqueness toàn dataset khi key có thể xuất hiện ở nhiều partitions.
- Completeness so với expected manifest độc lập (đặc biệt source mất toàn bộ).
- Các biểu thức Java UDF, regex/collation và nested field có ngữ nghĩa khác SQL.

Nếu statistics thiếu, cũ, lossy hoặc áp dụng trên dữ liệu đã delete/updated mà chưa phản ánh đúng snapshot, phải fallback scan/verification. Dùng **approximate distinct count hoặc sampling** cho cảnh báo xu hướng được phép theo contract, nhưng không tự thay **exact critical release gate**.

## 3. Điều kiện an toàn khi đưa một phép kiểm xuống gần dữ liệu

### 3.1. Lọc theo phạm vi và lọc theo kết quả rule là hai việc khác nhau

Với câu hỏi “tỷ lệ customer ID thiếu trong tenant A ngày09”, các bộ lọc:

```sql
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A'
```

định nghĩa **population cần kiểm**. Chúng thường có thể pushdown nếu là các thuộc tính **ổn định, thuộc identity và đã được xác minh**.

Ngược lại:

```sql
WHERE customer_id IS NOT NULL
```

**không được** áp trước khi tính missing-customer rate, vì nó **loại chính các records bị lỗi**. Nếu chỉ kiểm trên tập đã lọc “valid” thì denominator bị thu nhỏ và false green. Cần giữ `assessed_n` của toàn bộ eligible records, rồi tính `invalid_n` có điều kiện.

### 3.2. Những phép kiểm thường phù hợp cho SQL pushdown

| Loại kiểm | Ví dụ thực thi gần storage | Điều kiện cần |
|---|---|---|
| Completeness | `COUNT(*) FILTER (WHERE customer_id IS NULL)` | Population/coverage đã được định nghĩa. |
| Validity | `COUNT(*) FILTER (WHERE quantity<=0)` | Numeric type, null policy và units rõ. |
| Cross-field consistency | `quantity*unit_price IS DISTINCT FROM declared_total` | Decimal precision và business rule có version. |
| Uniqueness | `GROUP BY tenant_id,order_id HAVING COUNT(*)>1` | Đã dedupe transport receipts; phạm vi và event revisions rõ. |
| Timeliness | `received_at-event_time > SLA` | Time zone, watermark, source completeness và clock semantics. |
| Source coverage | Anti-join expected manifest vs observed events | Expected source độc lập, cùng cutoff. |
| Aggregate reconciliation | `SUM(amount)` với expected control total | Cùng grain, currency, snapshot và inclusion policy. |

**Không phải mọi cái “được viết bằng SQL” đều tự được pushdown tới storage.** SQL có thể chạy ở application database hoặc distributed engine, connector vẫn phải fetch nhiều rows. Muốn kết luận đã đẩy xuống, cần xem explain/scan metrics.

### 3.3. Các phép kiểm thường cần xử lý hai tầng

| Rule | Pushdown phần nào? | Phần còn lại |
|---|---|---|
| Lookup customer reference | Lọc ngày/tenant, chọn keys/cột, có thể equi-join cùng DB. | Reference authority, as-of, completeness, temporal validity. |
| Entity matching mờ | Pre-filter candidate pairs bằng blocking keys/range. | Scoring, dedup cluster semantics và human adjudication. |
| Accuracy đối soát ngoài nguồn | Aggregate/count ở từng source, pushdown projection. | So sánh across systems, snapshot consistency. |
| Streaming lateness | Time-range scans, watermark indexes, local metrics. | Event-time finality, out-of-order correction/retraction. |
| Complex Java validation | SQL preflight type/required checks, pruned row selection. | Domain Java UDF khi semantics không thể chuyển tương đương. |
| Missing source partition | Đọc manifest/metadata trước scan. | Missing partition không thể phát hiện chỉ từ rows đã tồn tại. |

Đừng cố “tối ưu” bằng cách dịch một Java validation sang regex SQL **khác nghĩa** rồi tuyên bố kết quả tương đương. Cần fixtures ở các biên: NULL, chuỗi rỗng, Unicode, timezone, rounding, nested arrays, duplicate keys, schema evolution.

### 3.4. Một quy tắc có thể gồm nhiều phần phải chạy ở vị trí khác nhau

```mermaid
flowchart TB
    A["Expected manifest / snapshot contract"]
    B["Storage pruning: date, tenant, needed columns"]
    C["Canonical event identity & revision"]
    D["SQL aggregate: assessed, missing, invalid, sum"]
    E["Java/Domain check: specialized semantics"]
    F{"Quality gate + coverage"}
    G["PASS / FAIL / NOT_EVALUATED + evidence"]
    A --> F
    B --> C --> D --> F
    C --> E --> F
    F --> G
```

**Hệ thống không được dùng việc đã chạy SQL thành công để đánh dấu PASS khi expected source manifest chưa tới hoặc reference snapshot không sẵn.** Phép tối ưu kiểm tra thường là **hybrid plan**, không phải mang toàn bộ logic xuống một câu `WHERE`.

## 4. Bộ dữ liệu kiểm chứng: 14 receipts, 12 logical events, ba ngày và hai tenants

Để so baseline với pushdown, dùng một bộ dữ liệu **hoàn toàn giả**, không có thông tin người dùng hay tiền giao dịch thật. Mỗi logical event biểu diễn một record order cho một ngày; `event_id` ổn định và `event_version='v1'` cho tất cả records. `business_day` là business date đã chuẩn hóa theo contract (không phải tùy tiện `DATE(ingested_at)`).

### 4.1. Mười hai sự kiện logic gốc

| Event | Business day | Tenant | Order ID | Customer | Qty | Unit price | Declared total | Phát hiện dữ liệu |
|---|---|---|---|---|---:|---:|---:|---|
| E01 | 2026-12-08 | A | O-101 | C-01 | 2 | 50 | 100 | Hợp lệ. |
| E02 | 2026-12-08 | A | O-102 | **NULL** | 1 | 80 | 80 | Missing customer. |
| E03 | 2026-12-08 | B | O-201 | C-07 | 1 | 20 | 20 | Hợp lệ. |
| E04 | 2026-12-08 | A | O-103 | C-03 | **0** | 90 | 0 | Non-positive quantity. |
| E05 | **2026-12-09** | **A** | O-104 | C-04 | 2 | 50 | 100 | Hợp lệ. |
| E06 | **2026-12-09** | **A** | O-105 | **NULL** | 1 | 70 | 70 | Missing customer. |
| E07 | **2026-12-09** | **A** | O-106 | C-06 | 3 | 40 | 120 | Hợp lệ. |
| E08 | 2026-12-09 | B | O-202 | C-08 | 2 | 60 | 120 | Hợp lệ, tenant khác. |
| E09 | 2026-12-10 | A | O-107 | C-07 | 1 | 150 | 150 | Hợp lệ. |
| E10 | 2026-12-10 | A | O-108 | C-08 | 1 | 100 | **90** | Declared amount mismatch (expected100). |
| E11 | 2026-12-10 | B | O-203 | **NULL** | 1 | 35 | 35 | Missing customer. |
| E12 | 2026-12-10 | B | O-204 | C-09 | 1 | 65 | 65 | Hợp lệ. |

Hai transport retries có **same ID/version/payload**:

```text
receipt-13 = verified redelivery of E05/v1
receipt-14 = verified redelivery of E08/v1
```

Vậy:

\[
\begin{aligned}
\mathrm{PhysicalReceipts}&=12+2=14,\\
\mathrm{DistinctLogicalEvents}&=12,\\
\mathrm{VerifiedRedeliverySurplus}&=2,\\
\mathrm{IdentityConflicts}&=0.
\end{aligned}
\]

**Các receipts gửi lại không phải hai orders mới.** Cùng `event_id/version` nhưng payload khác là **identity conflict**, không phải exact retry được phép bỏ. Trong production, event identity phải scope theo source/tenant/version; `event_id` đơn thuần là duy nhất toàn fixture nhờ giả định chủ động của ví dụ.

### 4.2. Ba partitions và số physical receipts

| Partition `business_day` | Distinct logical events | Original receipts | Retry receipts | Physical receipts |
|---|---:|---:|---:|---:|
| 2026-12-08 | 4 | 4 | 0 | **4** |
| **2026-12-09** | **4** | 4 | 2 | **6** |
| 2026-12-10 | 4 | 4 | 0 | **4** |
| **Toàn bộ** | **12** | **12** | **2** | **14** |

Phạm vi cần kiểm trong bài là:

```text
environment=training
business_day=2026-12-09
tenant_id=A
source=synthetic-order-events
rule_version=v1
manifest=final for all required logical events at cutoff
```

Trong phạm vi này:

| Tầng | Số rows | Giải thích |
|---|---:|---|
| Physical receipts toàn bộ storage | **14** | Ba ngày, hai tenants. |
| Physical receipts còn phải đọc nếu prune theo ngày | **6** | Partition ngày09, gồm E05–E08 và hai retries. |
| Receipts **match tenant A** trong ngày09 | **4** | E05,E06,E07 và retry E05. |
| Canonical logical evaluations cần chấm | **3** | E05,E06,E07 sau verified dedup. |
| Missing customer logical evaluations | **1** | E06. |
| Valid customer logical evaluations | **2** | E05,E07. |
| Quantity invalid / amount mismatch trong scope | **0 / 0** | Không bị lẫn E04/E10 ngoài ngày. |
| SUM declared amount của scope | **290** | 100+70+120, không nhân retry E05. |

**Mẫu số missing-customer rate là 3**, nên:

\[
\mathrm{MissingCustomerRate}
=\frac{1}{3}=33{,}33\ldots\%.
\]

Nếu lọc `customer_id IS NOT NULL` **trước** khi chấm, chỉ còn hai rows và có thể báo **0/2=0%**: đó là **kết luận sai**, không phải pushdown an toàn. Nếu cộng raw receipts trước khi dedupe, `SUM=390` do E05=100 bị tính thêm lần nữa.

### 4.3. Những số chưa được phép diễn giải quá mức

Để minh họa chi phí, giả định **mỗi physical receipt chiếm đúng 1 KiB phải đọc ở storage** trong một layout không nén, không cache, không có metadata overhead:

```text
Baseline scan all three partitions: 14 KiB
Partition-pruned day09 scan:         6 KiB
Physical scan reduction:            8 KiB = 57.142...%
Scan ratio optimized/baseline:      6/14 = 42.857...%
```

Đây là **giả định toán học của mô hình**, không phải số benchmark thực tế. Với row-group compression, indexes, data pages và caching, bytes thực có thể khác nhiều. Tenant filter làm **6→4 matching receipts** nhưng **không chắc giảm physical bytes từ6 KiB xuống4 KiB**; cần index/clustering/page-skipping thật để nói như vậy.

Tất cả các cửa sổ trong bộ dữ liệu chính được giả định có expected manifest đầy đủ và cùng snapshot. Nếu manifest còn mong event E13 mà storage chưa có, cả baseline và pushdown có thể cùng bỏ sót; **parity giữa hai query không chứng minh source completeness**.

## 5. PostgreSQL: baseline và phiên bản pushdown cho cùng một rule

### 5.1. Phân biệt phép thử tính đúng với benchmark I/O

SQL đầu tiên sau đây là **fixture tự chứa**, có dữ liệu giả trong `VALUES` và thực hiện hai đường tính trên cùng input:

- **Baseline:** canonicalize cả 14 receipts rồi mới chọn ngày09/tenant A.
- **Scoped plan:** chỉ lấy receipts của ngày09/tenant A trước khi canonicalize trong phạm vi ấy, với điều kiện đầu vào có **partition/tenant bất biến cho mỗi logical event/version**.

Kết quả phải bằng nhau về **tập event IDs, denominator, số lỗi và tổng tiền**. Tuy nhiên PostgreSQL optimizer có thể **rewrite hoặc inline các CTE**, nên hai đường này **không phải một phép đo physical scan đáng tin** khi chạy trên `VALUES`. Mục 8 sẽ hướng dẫn kiểm physical plan của **bảng có partition/index thực**.

### 5.2. Truy vấn kiểm chéo đầy đủ trên golden fixture

```sql
WITH
raw_events(
    event_id,business_day,tenant_id,order_id,
    customer_id,quantity,unit_price,declared_total,event_version
) AS (
    VALUES
      ('E01'::text,DATE '2026-12-08','A'::text,
       'O-101'::text,'C-01'::text,2::integer,
       50::numeric,100::numeric,'v1'::text),
      ('E02',DATE '2026-12-08','A',
       'O-102',NULL::text,1,80,80,'v1'),
      ('E03',DATE '2026-12-08','B',
       'O-201','C-07',1,20,20,'v1'),
      ('E04',DATE '2026-12-08','A',
       'O-103','C-03',0,90,0,'v1'),
      ('E05',DATE '2026-12-09','A',
       'O-104','C-04',2,50,100,'v1'),
      ('E06',DATE '2026-12-09','A',
       'O-105',NULL,1,70,70,'v1'),
      ('E07',DATE '2026-12-09','A',
       'O-106','C-06',3,40,120,'v1'),
      ('E08',DATE '2026-12-09','B',
       'O-202','C-08',2,60,120,'v1'),
      ('E09',DATE '2026-12-10','A',
       'O-107','C-07',1,150,150,'v1'),
      ('E10',DATE '2026-12-10','A',
       'O-108','C-08',1,100,90,'v1'),
      ('E11',DATE '2026-12-10','B',
       'O-203',NULL,1,35,35,'v1'),
      ('E12',DATE '2026-12-10','B',
       'O-204','C-09',1,65,65,'v1')
),
raw_receipts AS (
    SELECT
      'original-' || event_id AS receipt_id,
      e.*
    FROM raw_events AS e
    UNION ALL
    SELECT
      'redelivery-' || event_id AS receipt_id,
      e.*
    FROM raw_events AS e
    WHERE event_id IN ('E05','E08')
),
all_identity AS (
    SELECT
      event_id,
      COUNT(*) AS physical_receipts,
      COUNT(DISTINCT ROW(
        business_day,tenant_id,order_id,
        customer_id,quantity,unit_price,
        declared_total,event_version
      )) AS payload_variants
    FROM raw_receipts
    GROUP BY event_id
),
all_canonical AS (
    SELECT DISTINCT ON (r.event_id) r.*
    FROM raw_receipts AS r
    JOIN all_identity AS p USING(event_id)
    WHERE p.payload_variants=1
    ORDER BY r.event_id,r.receipt_id
),
baseline_scoped AS (
    SELECT *
    FROM all_canonical
    WHERE business_day=DATE '2026-12-09'
      AND tenant_id='A'
),
day_receipts AS (
    SELECT *
    FROM raw_receipts
    WHERE business_day=DATE '2026-12-09'
),
tenant_receipts AS (
    SELECT *
    FROM day_receipts
    WHERE tenant_id='A'
),
scope_identity AS (
    SELECT
      event_id,
      COUNT(DISTINCT ROW(
        business_day,tenant_id,order_id,
        customer_id,quantity,unit_price,
        declared_total,event_version
      )) AS payload_variants
    FROM tenant_receipts
    GROUP BY event_id
),
pushed_scoped AS (
    SELECT DISTINCT ON (r.event_id) r.*
    FROM tenant_receipts AS r
    JOIN scope_identity AS p USING(event_id)
    WHERE p.payload_variants=1
    ORDER BY r.event_id,r.receipt_id
),
baseline_metrics AS (
    SELECT
      COUNT(*)::bigint AS assessed_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS missing_customer_n,
      COUNT(*) FILTER (
        WHERE quantity IS NULL OR quantity<=0
      )::bigint AS invalid_quantity_n,
      COUNT(*) FILTER (
        WHERE declared_total IS DISTINCT FROM
              quantity::numeric*unit_price
      )::bigint AS amount_mismatch_n,
      COALESCE(SUM(declared_total),0::numeric)
        AS declared_total_sum,
      STRING_AGG(event_id,',' ORDER BY event_id)
        AS event_ids
    FROM baseline_scoped
),
pushed_metrics AS (
    SELECT
      COUNT(*)::bigint AS assessed_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS missing_customer_n,
      COUNT(*) FILTER (
        WHERE quantity IS NULL OR quantity<=0
      )::bigint AS invalid_quantity_n,
      COUNT(*) FILTER (
        WHERE declared_total IS DISTINCT FROM
              quantity::numeric*unit_price
      )::bigint AS amount_mismatch_n,
      COALESCE(SUM(declared_total),0::numeric)
        AS declared_total_sum,
      STRING_AGG(event_id,',' ORDER BY event_id)
        AS event_ids
    FROM pushed_scoped
)
SELECT
    (SELECT COUNT(*) FROM raw_receipts)
      AS all_physical_receipts,
    (SELECT COUNT(*) FROM day_receipts)
      AS day_physical_receipts,
    (SELECT COUNT(*) FROM tenant_receipts)
      AS scoped_physical_receipts,
    (SELECT COUNT(*) FROM all_canonical)
      AS all_canonical_events,
    (SELECT COALESCE(SUM(physical_receipts-1)
            FILTER (WHERE payload_variants=1),0::numeric)
     FROM all_identity) AS verified_retry_surplus,
    (SELECT COUNT(*) FROM all_identity
     WHERE payload_variants>1) AS identity_conflict_ids,
    b.assessed_n AS baseline_assessed,
    p.assessed_n AS pushed_assessed,
    b.missing_customer_n AS baseline_missing,
    p.missing_customer_n AS pushed_missing,
    b.invalid_quantity_n AS baseline_bad_qty,
    p.invalid_quantity_n AS pushed_bad_qty,
    b.amount_mismatch_n AS baseline_bad_amount,
    p.amount_mismatch_n AS pushed_bad_amount,
    b.declared_total_sum AS baseline_sum,
    p.declared_total_sum AS pushed_sum,
    b.event_ids AS baseline_ids,
    p.event_ids AS pushed_ids,
    (
      ROW(
        b.assessed_n,b.missing_customer_n,
        b.invalid_quantity_n,b.amount_mismatch_n,
        b.declared_total_sum,b.event_ids
      ) =
      ROW(
        p.assessed_n,p.missing_customer_n,
        p.invalid_quantity_n,p.amount_mismatch_n,
        p.declared_total_sum,p.event_ids
      )
    ) AS same_results
FROM baseline_metrics AS b
CROSS JOIN pushed_metrics AS p;
```

### 5.3. Kết quả mong đợi

Truy vấn trả **một dòng**:

```text
all_physical_receipts=14
day_physical_receipts=6
scoped_physical_receipts=4
all_canonical_events=12
verified_retry_surplus=2
identity_conflict_ids=0

baseline_assessed=3
pushed_assessed=3
baseline_missing=1
pushed_missing=1
baseline_bad_qty=0
pushed_bad_qty=0
baseline_bad_amount=0
pushed_bad_amount=0
baseline_sum=290
pushed_sum=290
baseline_ids=E05,E06,E07
pushed_ids=E05,E06,E07
same_results=true
```

**`same_results=true` chỉ chứng minh bộ cột metrics so sánh giống nhau trên fixture và snapshot này.** Nó không chứng minh hai phương pháp đều đúng với mọi inputs, cũng không chứng minh plan đã đọc 6 thay vì14 physical receipts trên một storage thật.

### 5.4. Vì sao check identity phải thận trọng khi lọc sớm?

Trong fixture, mỗi logical event/version thuộc **một tenant và business_day bất biến**. Do đó scope theo ngày/tenant trước khi verified-dedup không làm biến mất một conflict mà source có thể tạo ở scope khác.

Nhưng giả sử cùng `E05/v1` có:

```text
receipt-A: tenant=A, business_day=2026-12-09, amount=100
receipt-B: tenant=B, business_day=2026-12-09, amount=999
```

Nếu source **khẳng định E05/v1 là global ID duy nhất**, đây là **identity payload conflict**. Lọc `tenant=A` trước khi đối chiếu các receipts có thể giữ bản A và che conflict. Nếu nguồn cho phép event IDs trùng giữa tenants thì **identity key phải gồm tenant/source**, và hai rows có thể là hai sự kiện hợp lệ — không dùng event ID toàn cục giả.

**Thiết kế an toàn:** xác định **canonical identity contract** trước khi tối ưu; lưu global/source-scoped conflict ledger và scope-invariant metadata; khi partition key bản thân có thể bị correction, dùng committed canonical revision/mapping trước khi scan pruned partitions hoặc đọc thêm các vùng affected. Đừng cho filter quyết định luôn “record có thật hay không”.

### 5.5. Đặt filter điều kiện nguồn ở đâu?

Nếu mỗi event identity đã canonicalize và có metadata partition đáng tin:

```sql
-- Trên bảng giả định có một row trên mỗi canonical event/version.
SELECT
  COUNT(*) AS assessed_n,
  COUNT(*) FILTER (
    WHERE customer_id IS NULL
  ) AS missing_customer_n,
  COUNT(*) FILTER (
    WHERE quantity IS NULL OR quantity<=0
  ) AS invalid_quantity_n
FROM dq_canonical_orders
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A'
  AND canonical_snapshot_id=:snapshot_id;
```

Trong dữ liệu thật, điều kiện snapshot có thể được thực hiện ở **catalog/table version/transaction** thay vì cột `canonical_snapshot_id`. Dù ở đâu, cần cùng committed snapshot và tenant access policy. Query ví dụ **không tạo bảng** `dq_canonical_orders`; nó là hợp đồng cho storage đã chuẩn bị.

### 5.6. Kiểm tra “tối ưu sai” bằng SQL

Sai:

```sql
SELECT
  COUNT(*) AS assessed_n,
  COUNT(*) FILTER (WHERE customer_id IS NULL)
    AS missing_customer_n
FROM dq_canonical_orders
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A'
  AND customer_id IS NOT NULL;
-- Kết quả logic trên fixture: assessed=2, missing=0 (SAI cho rule).
```

Đúng:

```sql
SELECT
  COUNT(*) AS assessed_n,
  COUNT(*) FILTER (
    WHERE customer_id IS NULL
  ) AS missing_customer_n
FROM dq_canonical_orders
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A';
-- Canonical fixture: assessed=3, missing=1.
```

Không lấy `COUNT(customer_id)` làm `assessed_n` cho null check: nó **đếm chỉ các giá trị không NULL**, tức2, đúng ra phải dùng `COUNT(*)` trên eligible canonical rows. `SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END)` tương đương với filtered count trong tập nonempty phù hợp, nhưng empty-set handling của `SUM` có thể là NULL; phải có zero-denominator semantics rõ.

## 6. Ngữ nghĩa SQL làm thay đổi kết quả kiểm tra nếu pushdown bất cẩn

### 6.1. SQL three-valued logic và NULL

Với `quantity=NULL`:

| Predicate | Result trong SQL | Hành vi `WHERE` |
|---|---|---|
| `quantity > 0` | UNKNOWN | Row không được chọn. |
| `quantity <= 0` | UNKNOWN | Row không được chọn. |
| `quantity IS NULL` | TRUE | Row được chọn. |
| `quantity IS NULL OR quantity<=0` | TRUE | Row được chọn. |

Nếu rule validity yêu cầu quantity bắt buộc và dương, chỉ kiểm `WHERE quantity<=0` sẽ **bỏ qua NULL**. Mẫu đúng cần phân biệt:

```sql
CASE
  WHEN quantity IS NULL THEN 'MISSING_QUANTITY'
  WHEN quantity<=0 THEN 'NON_POSITIVE_QUANTITY'
  ELSE 'OK'
END
```

Trên fixture, `E04.quantity=0` invalid; các rows còn lại có quantity>0. Trong production, nếu quantity thiếu do parser không chạy, phải phân biệt **invalid field** với **NOT_EVALUATED** khi cả payload chưa đọc hoặc schema parse fail.

### 6.2. `IS DISTINCT FROM` và so sánh số tiền

Một phép kiểm consistency:

```sql
declared_total IS DISTINCT FROM quantity * unit_price
```

Trong PostgreSQL, `IS DISTINCT FROM` đưa ra kết quả Boolean ngay cả khi một vế NULL, không giống `<>` trả UNKNOWN. Nhưng **chính sách DQ** có thể cần tách missing inputs thành `NOT_EVALUATED_DEPENDENCY_MISSING` thay vì đánh ngay mismatch. Vì vậy SQL chỉ nên coi predicate ở trên là **một ví dụ rule với missing treated as mismatch** khi contract quy định. Để tách:

```sql
CASE
  WHEN quantity IS NULL OR unit_price IS NULL
       OR declared_total IS NULL
    THEN 'NOT_EVALUATED_MISSING_INPUT'
  WHEN quantity::numeric*unit_price <> declared_total
    THEN 'AMOUNT_MISMATCH'
  ELSE 'OK'
END
```

Đối với tiền, dùng `numeric/DECIMAL` và scale/rounding policy. Java dùng `BigDecimal`. Một so sánh `double` hoặc quy đổi tiền tệ không nêu FX snapshot có thể tạo sai lệch ngay khi “tối ưu” chuyển logic từ Java sang SQL.

### 6.3. Text collation, Unicode và normalized strings

`customer_id='abc'` và `customer_id='ABC'` có bằng nhau hay không tùy:

- Case sensitivity/collation.
- Unicode normalization (NFC/NFD).
- Trim/whitespace và đường dữ liệu bị thay đổi bởi UDF.
- Loại trường và domain-specific canonicalization.

Nếu Java đã áp Unicode normalization trước khi so customer ID, còn SQL pushdown chỉ `LOWER(customer_id)`, hai kết quả **chưa chắc tương đương**. Dùng test fixtures có ký tự đặc biệt/biên và version hóa canonicalization. Không cho việc di chuyển phép kiểm xuống storage tự thay business rule.

### 6.4. Timezone và SARGability

Hai biểu thức dưới đây có thể không tương đương nếu `event_ts` lưu timezone khác business timezone:

```sql
WHERE event_ts::date=DATE '2026-12-09'
```

và:

```sql
WHERE event_ts >= TIMESTAMPTZ '2026-12-09 00:00:00+00'
  AND event_ts < TIMESTAMPTZ '2026-12-10 00:00:00+00'
```

Biểu thức thứ nhất phụ thuộc cách cast `timestamptz` thành date theo **session time zone**. Biểu thức thứ hai là một khoảng **UTC cố định**, dùng predicate range thường thuận lợi hơn cho B-tree index và min/max skipping khi dữ liệu được phân vùng theo event timestamp. Nếu business day theo timezone khác UTC, hãy **chuyển ranh giới ngày business thành đúng UTC instants**, xử lý DST theo zone ID và version được thỏa thuận.

**Không** dùng `DATE(received_at)` thay `business_day` nếu rule tính theo ngày phát sinh. Late events có thể đến hôm sau và bị lọc khỏi đúng ngày cần kiểm.

### 6.5. Chính sách empty population

Nếu `expected_n=0` và manifest xác nhận ngày đó **thực sự không có sự kiện**:

- Tỷ lệ `invalid_n/assessed_n` có mẫu số0 nên là **N/A/NOT_APPLICABLE** theo contract, không tự 0%.
- Empty expected window có thể coi coverage hoàn tất nếu source manifest hợp lệ, nhưng không tự nói chất lượng dữ liệu “100%”.
- Nếu manifest chưa tới thì source coverage là **UNKNOWN**, không được gán expected_n=0 vì query trả0 rows.

Trong PostgreSQL, dùng `NULLIF(assessed_n,0)` khi tính tỷ lệ, cùng status column:

```sql
CASE WHEN assessed_n=0 THEN NULL::numeric
     ELSE invalid_n::numeric/assessed_n
END AS invalid_rate
```

Với streaming, expected window grid và watermark phải được kiểm trước; **không có rows để quét không phải bằng chứng rằng không có data lỗi**.

## 7. Java 17: so baseline với partition-pruned scan mà không đổi rule

### 7.1. Mục đích của đoạn mã

Ví dụ Java chạy với **JDK 17 thuần**, không có database hay network. Nó mô phỏng một kho có `Map<LocalDate,List<Receipt>>` chia theo ngày:

- **Baseline:** đọc cả 14 receipts, canonicalize toàn bộ, rồi lọc scope ngày09/tenant A.
- **Pruned:** mở duy nhất partition ngày09 chứa sáu receipts, lọc tenant A còn bốn matching receipts, canonicalize thành ba events, rồi chấm cùng rule.
- Một manifest giả độc lập xác nhận expected IDs của scope là `E05,E06,E07`.
- Cả hai đường phải trả cùng **exact set of event IDs, counts, invalid reasons và total**; chỉ `physicalRead` khác.
- Mô phỏng một tối ưu **sai** là loại null customer trước khi tính rate, để thấy output `assessed2,missing0` không khớp oracle.

Đoạn mã **không** chứng minh một Parquet/SQL connector đã làm physical pushdown; `physicalRead` là **bộ đếm mô phỏng số receipt được lấy từ partition store**. Benchmark storage thật cần `EXPLAIN`/I/O counters.

### 7.2. Toàn bộ `QualityPushdownDemo.java`

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class QualityPushdownDemo {
    static final LocalDate TARGET_DAY =
        LocalDate.parse("2026-12-09");
    static final String TARGET_TENANT = "A";
    static final Set<String> EXPECTED_SCOPE_IDS =
        Set.of("E05","E06","E07");

    record OrderEvent(
        String eventId,
        LocalDate businessDay,
        String tenant,
        String orderId,
        String customerId,
        Integer quantity,
        BigDecimal unitPrice,
        BigDecimal declaredTotal,
        String eventVersion
    ) {}

    record Receipt(String receiptId, OrderEvent event) {}

    record Canonical(
        Map<String,OrderEvent> events,
        int verifiedRedeliveries
    ) {}

    record Metrics(
        long assessedN,
        long missingCustomerN,
        long invalidQuantityN,
        long amountMismatchN,
        long amountNotEvaluatedN,
        BigDecimal declaredSum,
        Set<String> eventIds
    ) {}

    record ScanResult(
        int physicalRead,
        int matchingPhysicalReceipts,
        int canonicalEventsInRead,
        int verifiedRedeliveriesInRead,
        Metrics scopedMetrics
    ) {}

    private QualityPushdownDemo() {}

    static BigDecimal amount(String s) {
        return new BigDecimal(s);
    }

    static OrderEvent order(
        String id,String day,String tenant,String orderId,
        String customer,Integer quantity,
        String price,String declared
    ) {
        return new OrderEvent(
            id,LocalDate.parse(day),tenant,orderId,customer,
            quantity,amount(price),amount(declared),"v1");
    }

    static List<Receipt> goldenReceipts() {
        List<OrderEvent> originals = List.of(
            order("E01","2026-12-08","A","O-101",
                  "C-01",2,"50","100"),
            order("E02","2026-12-08","A","O-102",
                  null,1,"80","80"),
            order("E03","2026-12-08","B","O-201",
                  "C-07",1,"20","20"),
            order("E04","2026-12-08","A","O-103",
                  "C-03",0,"90","0"),
            order("E05","2026-12-09","A","O-104",
                  "C-04",2,"50","100"),
            order("E06","2026-12-09","A","O-105",
                  null,1,"70","70"),
            order("E07","2026-12-09","A","O-106",
                  "C-06",3,"40","120"),
            order("E08","2026-12-09","B","O-202",
                  "C-08",2,"60","120"),
            order("E09","2026-12-10","A","O-107",
                  "C-07",1,"150","150"),
            order("E10","2026-12-10","A","O-108",
                  "C-08",1,"100","90"),
            order("E11","2026-12-10","B","O-203",
                  null,1,"35","35"),
            order("E12","2026-12-10","B","O-204",
                  "C-09",1,"65","65")
        );
        Map<String,OrderEvent> byId = new HashMap<>();
        List<Receipt> all = new ArrayList<>();
        for (OrderEvent e : originals) {
            byId.put(e.eventId(),e);
            all.add(new Receipt("original-"+e.eventId(),e));
        }
        for (String retryId : List.of("E05","E08")) {
            all.add(new Receipt(
                "redelivery-"+retryId,byId.get(retryId)));
        }
        return List.copyOf(all);
    }

    static Canonical canonicalize(List<Receipt> receipts) {
        Map<String,OrderEvent> result = new LinkedHashMap<>();
        Set<String> receiptIds = new HashSet<>();
        int retries = 0;
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            if (!receiptIds.add(receipt.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_RECEIPT_ID");
            }
            OrderEvent e = Objects.requireNonNull(receipt.event());
            Objects.requireNonNull(e.eventId());
            Objects.requireNonNull(e.eventVersion());
            Objects.requireNonNull(e.businessDay());
            Objects.requireNonNull(e.tenant());
            Objects.requireNonNull(e.unitPrice());
            Objects.requireNonNull(e.declaredTotal());
            OrderEvent prior = result.putIfAbsent(e.eventId(),e);
            if (prior!=null) {
                if (!prior.equals(e)) {
                    throw new IllegalStateException(
                        "IDENTITY_PAYLOAD_CONFLICT: " + e.eventId());
                }
                retries++;
            }
        }
        return new Canonical(Map.copyOf(result),retries);
    }

    static boolean inScope(OrderEvent e) {
        return TARGET_DAY.equals(e.businessDay())
            && TARGET_TENANT.equals(e.tenant());
    }

    static Metrics evaluate(
        Iterable<OrderEvent> events,
        boolean incorrectlyDropMissingCustomer
    ) {
        long assessed=0,missing=0,badQty=0,badAmount=0;
        long unknownAmount=0;
        BigDecimal total=BigDecimal.ZERO;
        Set<String> ids=new TreeSet<>();
        for (OrderEvent e : events) {
            if (!inScope(e)) continue;
            if (incorrectlyDropMissingCustomer
                && e.customerId()==null) continue;
            assessed++;
            if (e.customerId()==null) missing++;
            if (e.quantity()==null || e.quantity()<=0) {
                badQty++;
            }
            if (e.quantity()==null ||
                e.unitPrice()==null ||
                e.declaredTotal()==null) {
                unknownAmount++;
            } else {
                BigDecimal expected =
                    e.unitPrice().multiply(
                        BigDecimal.valueOf(e.quantity()));
                if (expected.compareTo(e.declaredTotal())!=0) {
                    badAmount++;
                }
            }
            if (e.declaredTotal()!=null) {
                total=total.add(e.declaredTotal());
            }
            ids.add(e.eventId());
        }
        return new Metrics(
            assessed,missing,badQty,badAmount,
            unknownAmount,total,Set.copyOf(ids));
    }

    static ScanResult baseline(List<Receipt> all) {
        Canonical globallyCanonical=canonicalize(all);
        long scopedPhysical=all.stream()
            .map(Receipt::event).filter(
                QualityPushdownDemo::inScope).count();
        return new ScanResult(
            all.size(),Math.toIntExact(scopedPhysical),
            globallyCanonical.events().size(),
            globallyCanonical.verifiedRedeliveries(),
            evaluate(globallyCanonical.events().values(),false));
    }

    static Map<LocalDate,List<Receipt>> byDay(
        List<Receipt> all
    ) {
        Map<LocalDate,List<Receipt>> buckets=new HashMap<>();
        for (Receipt receipt : all) {
            buckets.computeIfAbsent(
                receipt.event().businessDay(),
                ignored -> new ArrayList<>()).add(receipt);
        }
        return buckets;
    }

    static ScanResult partitionPruned(List<Receipt> all) {
        Map<LocalDate,List<Receipt>> storage=byDay(all);
        // Chỉ mô phỏng mở bucket target day: không duyệt
        // các receipts ở buckets khác để lọc tenant.
        List<Receipt> read=storage.getOrDefault(
            TARGET_DAY,List.of());
        List<Receipt> matching=new ArrayList<>();
        for (Receipt receipt : read) {
            if (inScope(receipt.event())) {
                matching.add(receipt);
            }
        }
        Canonical scope=canonicalize(matching);
        return new ScanResult(
            read.size(),matching.size(),
            scope.events().size(),
            scope.verifiedRedeliveries(),
            evaluate(scope.events().values(),false));
    }

    static void check(boolean condition,String label) {
        if (!condition) throw new IllegalStateException(label);
    }

    static void checkAmount(BigDecimal actual,String expected) {
        check(
            actual.compareTo(amount(expected))==0,
            "EXPECTED_AMOUNT_"+expected);
    }

    public static void main(String[] args) {
        List<Receipt> receipts=goldenReceipts();
        ScanResult base=baseline(receipts);
        ScanResult pushed=partitionPruned(receipts);

        check(base.physicalRead()==14,"BASELINE_READ");
        check(base.matchingPhysicalReceipts()==4,
            "BASELINE_RAW_MATCHES");
        check(base.canonicalEventsInRead()==12,
            "BASELINE_ALL_LOGICAL");
        check(base.verifiedRedeliveriesInRead()==2,
            "BASELINE_VERIFIED_RETRIES");

        check(pushed.physicalRead()==6,"PRUNED_READ");
        check(pushed.matchingPhysicalReceipts()==4,
            "PRUNED_RAW_MATCHES");
        check(pushed.canonicalEventsInRead()==3,
            "PRUNED_LOGICAL");
        check(pushed.verifiedRedeliveriesInRead()==1,
            "PRUNED_VERIFIED_RETRY");

        Metrics expected=new Metrics(
            3,1,0,0,0,amount("290"),EXPECTED_SCOPE_IDS);
        check(base.scopedMetrics().equals(expected),
            "BASELINE_ORACLE_MISMATCH");
        check(pushed.scopedMetrics().equals(expected),
            "PUSHDOWN_ORACLE_MISMATCH");
        check(base.scopedMetrics().equals(pushed.scopedMetrics()),
            "BASELINE_PUSHDOWN_DIVERGENCE");
        checkAmount(
            pushed.scopedMetrics().declaredSum(),"290");

        // Regression: lọc NULL trước khi chấm làm sai mẫu số.
        Canonical canonical=canonicalize(receipts);
        Metrics wrong=evaluate(
            canonical.events().values(),true);
        check(wrong.assessedN()==2
            && wrong.missingCustomerN()==0,
            "WRONG_FILTER_DEMONSTRATION");
        check(!wrong.equals(expected),
            "NEGATIVE_TEST_SHOULD_DIFFER");

        // Retried E05=100 bị cộng lần nữa nếu chưa dedup.
        BigDecimal wrongRawTotal=BigDecimal.ZERO;
        for (Receipt receipt : receipts) {
            if (inScope(receipt.event())) {
                wrongRawTotal=wrongRawTotal.add(
                    receipt.event().declaredTotal());
            }
        }
        checkAmount(wrongRawTotal,"390");

        System.out.println(
            "BASELINE physical_read=14 raw_matches=4"
            + " all_logical=12 retries=2");
        System.out.println(
            "PRUNED physical_read=6 raw_matches=4"
            + " scoped_logical=3 scoped_retry=1");
        System.out.println(
            "DQ assessed=3 missing=1 invalid_qty=0"
            + " bad_amount=0 declared_sum=290");
        System.out.println(
            "WRONG_FILTER assessed=2 missing=0");
        System.out.println(
            "WRONG_RAW_SUM=390");
        System.out.println(
            "PASS: exact baseline/pushdown parity, fixed manifest,"
            + " no critical rule result lost");
    }
}
```

### 7.3. Cách chạy và kết quả dự kiến

Lưu mã thành `QualityPushdownDemo.java`, dùng JDK 17:

```text
javac QualityPushdownDemo.java
java QualityPushdownDemo
```

Kết quả **dự kiến từ logic của chương trình**, không phải xác nhận đã thực thi tại thời điểm soạn bài:

```text
BASELINE physical_read=14 raw_matches=4 all_logical=12 retries=2
PRUNED physical_read=6 raw_matches=4 scoped_logical=3 scoped_retry=1
DQ assessed=3 missing=1 invalid_qty=0 bad_amount=0 declared_sum=290
WRONG_FILTER assessed=2 missing=0
WRONG_RAW_SUM=390
PASS: exact baseline/pushdown parity, fixed manifest, no critical rule result lost
```

Trong bản mô phỏng, `byDay` **đã tổ chức receipts thành buckets ở bộ nhớ** từ trước. Nếu tính cả **chi phí xây index/partition buckets**, hai hướng sẽ có thêm công việc. Benchmark thực phải phân biệt:

- **Storage layout/ingestion cost** (xây partition/index/cache) và
- **Repeated query evaluation cost** (đọc một subset mỗi lần kiểm).

Không gọi tốc độ của `Map.get(day)` là hiệu năng của một warehouse thật.

### 7.4. Điều gì được chứng minh bằng chương trình?

| Kết luận | Có thể khẳng định trên fixture? | Vì sao |
|---|---|---|
| Cùng 3 logical scoped events. | **Có.** | Oracle exact IDs `E05,E06,E07`. |
| Cùng null-rate numerator/denominator. | **Có.** | Metrics là `missing1,assessed3`. |
| Loại retry trước SUM là cần thiết. | **Có.** | SUM raw390 khác canonical290. |
| Tenant filter tự làm storage đọc 4 receipts. | **Không.** | Java pruned vẫn “đọc” 6 rồi mới kiểm tenant. |
| Partition prune giảm physical read từ14 xuống6. | **Có trong mô hình buckets.** | Hàm chỉ lấy một bucket. |
| Database thật luôn giảm bytes 57,14%. | **Không.** | Layout, compression, indexes, caches và planner khác. |
| Nguồn thực tế đầy đủ. | **Không.** | Expected IDs là một manifest giả cố định trong unit test. |
| Source event identity an toàn toàn hệ thống. | **Chưa.** | Fixture ID globally unique; production cần source/tenant/version và correction handling. |

**Điểm đáng nhớ:** một tối ưu hóa tốt phải có **correctness oracle** trên cùng snapshot và **physical performance evidence** từ hệ thống triển khai. Chỉ một trong hai là chưa đủ.

### 7.5. Các bài kiểm bổ sung cho Java

1. Đảo thứ tự receipts: kết quả metrics phải không đổi.
2. Thêm exact retry của E06: physical reads tăng, logical events và null rate không đổi.
3. Thêm retry E05 nhưng thay declared total thành999 cùng event/version: `IDENTITY_PAYLOAD_CONFLICT`, không tùy tiện lấy bản mới.
4. Loại E06 khỏi partition ngày09 trong khi expected manifest vẫn đòi E06: parity giữa hai đường có thể vẫn đạt nhưng **source presence gate phải FAIL**.
5. Thay `TARGET_TENANT` thành B trên ngày09: có E08, một logical event, zero missing, SUM120; physical reads pruned vẫn6.
6. Thay target day thành08/12, tenant A: E01,E02,E04, quantity invalid1 và customer missing1, SUM180.
7. Thay target day thành10/12, tenant A: E09,E10, amount mismatch1, SUM240.
8. Thêm một event ID giống E05 nhưng `business_day` khác: phải xác định xem source event ID global hay scoped, **không để prune sớm che conflict**.
9. Thử value quantity=null: phân biệt missing quantity và `amountNotEvaluatedN`, không tự cho PASS.

## 8. Kiểm physical plan trong PostgreSQL và các kho dạng cột

### 8.1. SQL đọc ít hơn không đồng nghĩa engine đã pushdown

Việc viết:

```sql
SELECT COUNT(*) FROM some_table
WHERE business_day=DATE '2026-12-09';
```

không tự chứng minh planner bỏ qua các partitions. Nếu bảng không partition/index hoặc statistics không tốt, engine vẫn có thể **Sequential Scan** toàn bộ. Nếu có B-tree và điều kiện chọn lọc phù hợp, có thể dùng **Index Scan/Bitmap Index Scan**; nếu partitioned, kế hoạch có thể prune các partition khác. Nếu dữ liệu quá nhỏ, sequential scan có thể là **lựa chọn đúng về chi phí**, không tự là một bug.

### 8.2. Mẫu lệnh `EXPLAIN`

Với một bảng thực đã được tổ chức hợp lý:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
  COUNT(*) AS assessed_n,
  COUNT(*) FILTER (
    WHERE customer_id IS NULL
  ) AS missing_customer_n,
  SUM(declared_total) AS declared_total_sum
FROM dq_canonical_orders
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A'
  AND canonical_snapshot_id=:snapshot_id;
```

**Đây là truy vấn tham khảo trên bảng chưa tạo trong bài**, không chạy nếu hệ thống không có bảng/parameter. Trên môi trường production, `EXPLAIN ANALYZE` **thực sự chạy** câu lệnh và có thể làm phát sinh read load; dùng quyền hạn/khung giờ phù hợp và thử trước trên staging/replica.

Các trường/đặc điểm cần đọc:

- `Seq Scan`, `Index Scan`, `Index Only Scan`, `Bitmap Heap Scan`, `Append/Partitioned Append` tùy physical plan.
- `Filter` vs `Index Cond`: điều kiện có được dùng cho index access hay chỉ lọc sau khi lấy tuples?
- `Subplans Removed` / partitions bị prune hoặc những scan nodes thực sự có trong plan.
- `Rows Removed by Filter`, số rows trả về ở scan và các operator downstream.
- `Buffers: shared hit/read`: cache hit và physical read khác nhau; đừng suy bytes network từ số buffers một cách tùy tiện.
- `Planning Time`, `Execution Time`, actual rows/loops so với estimates; chênh lệch estimates có thể làm chọn plan khác.

**Một plan có ít rows output nhưng nhiều buffers read vẫn có thể đang quét nặng.** Đừng đo scan cost bằng số row của kết quả `SELECT COUNT(*)` (luôn chỉ một row).

### 8.3. Thiết kế storage cho predicate đúng grain

Một thiết kế PostgreSQL có thể partition `dq_canonical_orders` theo `business_day`, index thêm `(tenant_id,event_id)` trong partition tùy nhu cầu query. Ví dụ DDL **minh họa**, không chạy:

```sql
CREATE TABLE dq_canonical_orders (
    business_day date NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    event_version text NOT NULL,
    order_id text NOT NULL,
    customer_id text,
    quantity integer,
    unit_price numeric(18,2),
    declared_total numeric(18,2),
    canonical_snapshot_id text NOT NULL,
    PRIMARY KEY (
      business_day,tenant_id,event_id,
      event_version,canonical_snapshot_id
    )
) PARTITION BY RANGE (business_day);

CREATE TABLE dq_canonical_orders_20261209
PARTITION OF dq_canonical_orders
FOR VALUES FROM ('2026-12-09') TO ('2026-12-10');

CREATE INDEX dq_orders_day09_tenant_event_idx
ON dq_canonical_orders_20261209(tenant_id,event_id);
```

**Lưu ý:** khóa chính gồm partition key nên uniqueness **theo khóa đã khai báo**, không tự bảo đảm một `event_id/version` không trùng xuyên ngày/tenant. Contract source identity/revision cần kiểm độc lập. Index là một **candidate** để benchmark, không phải lựa chọn tối ưu cho mọi workload. Quá nhiều partitions/indexes tăng overhead ghi, planning, storage và maintenance.

### 8.4. File formats dạng cột và predicate pushdown

Với dữ liệu dạng cột (ví dụ Parquet), engine có thể tận dụng:

| Cơ chế | Cần điều kiện gì? | Rủi ro khi hiểu nhầm |
|---|---|---|
| **Partition pruning** | Partition fields và query filter tương ứng. | Dùng sai business-day derivation dẫn tới bỏ ngày cần kiểm. |
| **Row-group min/max skipping** | Stats đáng tin, predicate thích hợp, min/max đủ chọn lọc. | Row group trộn A/B có thể không skip. |
| **Bloom/dictionary filtering** | File/connector hỗ trợ, key representation phù hợp. | Bloom false positive có thể làm **đọc thêm**, không được gây **bỏ sót true match** nếu filter đúng thiết kế. |
| **Projection pruning** | Chọn ít cột, columnar reader hỗ trợ. | Tính `SELECT *` ở tầng trên có thể buộc đọc mọi cột. |
| **Vectorized decoding** | Reader và data type hỗ trợ. | Tăng CPU throughput, không phải phép đảm bảo giảm bytes. |
| **Partial aggregate** | Aggregate có thể tách và gộp chính xác. | AVG, COUNT DISTINCT, percentiles không thể gộp như SUM tùy tiện. |

Không phải mọi connector đều hỗ trợ mọi cơ chế trong mọi phiên bản. Cần kiểm **execution plan/counters của môi trường cụ thể**, nhất là nested fields, UDFs, non-deterministic expressions, deletes/updates, encryption và row-level security.

### 8.5. Cost model minh họa

Đặt:

\[
T_{\text{scan}}\approx T_{\text{startup}}
+\frac{B_{\text{read}}}{\mathrm{effectiveIOBandwidth}}
+T_{\text{decode}}+T_{\text{filter}}+T_{\text{network}}.
\]

Đây là mô hình định tính, **không phải phương trình dự báo chính xác** trên mọi engine vì CPU/I/O/network có thể chồng lấn, cache và song song hóa thay đổi. Prune từ14 xuống6 receipts trong giả định 1 KiB/receipt cho:

\[
\mathrm{ReadReduction}=1-\frac{6}{14}
=\frac{8}{14}\approx57{,}14\%.
\]

Không suy `LatencyReduction=57,14%`. Nếu startup, planning, remote calls, join với reference hoặc commit DQ ledger chiếm phần lớn latency, tổng thời gian có thể giảm ít. Cũng có trường hợp storage index seeks làm **tăng** latency khi query chạm phần lớn bảng.

### 8.6. Nguồn tải xuống và quyền truy cập

Trong hệ thống lưu trữ có tenant isolation hoặc row-level security:

- Filters cần được thực hiện sau/đồng thời với **policy enforcement** của storage; không chuyển dữ liệu tenant B về application trái quyền chỉ để “lọc sau”.
- Rule cần truy cập cross-tenant aggregate phải có quyền rõ và báo cáo chỉ công bố output được phép; không bỏ tenant dimension của quality evidence.
- Nếu storage đẩy filter qua một connector có semantics không đáng tin, cần verify đúng scope/authorization ở boundary.
- Projection nên tránh kéo PII không cần thiết về Java logs, snapshots và alert payloads.

**Tối ưu hiệu năng không vượt quyền truy cập.** Một plan quét ít dữ liệu hơn nhưng mở rộng quyền hoặc làm lộ raw evidence là không hợp lệ.

## 9. Những tối ưu làm sai quy tắc nếu chuyển toán tử không đúng thứ tự

### 9.1. Đổi thứ tự các phép toán không luôn giữ kết quả

Một query plan có thể biểu diễn bằng các toán tử:

```text
Scan → Filter(scope) → Canonicalize → Evaluate → Aggregate
```

Đôi khi optimizer chuyển `Filter(scope)` xuống trước `Scan`/`Canonicalize`. Điều này chỉ an toàn khi:

1. Scope thuộc **identity fields bất biến** và được định nghĩa theo cùng source snapshot.
2. Filter không bỏ một phần của **dedup/correction equivalence class**.
3. Filter không chọn theo chính **kết quả rule đang được đo**.
4. Cách đánh giá NULL, timezone, collation, numeric và UDF **tương đương** giữa các tầng.
5. Expected manifests/ref snapshots/identity conflict ledger vẫn được kiểm độc lập.

Về mặt đại số, không thể tự áp:

\[
\mathrm{Evaluate}(\mathrm{FilterValid}(D))
=\mathrm{FilterValid}(\mathrm{Evaluate}(D))
\]

với rule tính **tỷ lệ bản ghi invalid**: vì `FilterValid` đã làm biến mất chính các violations và có thể đổi mẫu số. Hãy xác định **phép toán nào có thể hoán đổi** dựa trên semantics, không chỉ do optimizer có khả năng đẩy.

### 9.2. Dedupe phải theo đúng identity và revision

Trên golden fixture:

```text
Physical receipts in scoped day09/tenant A:
  E05, E06, E07, E05 retry   → 4

Canonical logical evaluations:
  E05, E06, E07              → 3
```

Nếu `COUNT(*)` trên receipts thì assessed_n4 thay vì3. Nếu `SUM(declared_total)` trên receipts thì390 thay vì290. Nếu `COUNT(DISTINCT order_id)` trên toàn nguồn, có thể làm rơi hợp lệ các **business updates/revisions** trong một hệ thống có CDC; phải xác định event-grain trước.

Khi một rule **uniqueness** cần kiểm duplicate business order key, việc dedupe transport receipts trước là đúng, nhưng không được loại luôn **hai logical source events khác nhau có cùng business key** — đó chính là evidence của duplicate nghiệp vụ.

### 9.3. Dedupe trên từng partition rồi cộng lại có thể sai

Ví dụ một `order_id=O-777` có hai logical events ở hai ngày do source phát trùng. Nếu business rule yêu cầu `unique_order_id` trên **toàn tenant trong 30 ngày**, tính `COUNT(DISTINCT order_id)` riêng mỗi ngày rồi **cộng kết quả** có thể đếm O-777 hai lần. Muốn kiểm uniqueness toàn cửa sổ:

- Cần keys được định danh và nhóm across all relevant partitions; hoặc
- Có data layout partition theo đúng **uniqueness key** và contract chứng minh các nhóm không giao nhau; hoặc
- Dùng một state/index toàn cục có version và replay semantics.

Partial aggregation chỉ an toàn cho các **mergeable summaries** với phép gộp phù hợp. `SUM`/`COUNT` trên các tập **rời nhau** có thể cộng; `AVG` phải gộp numerator/denominator; `COUNT(DISTINCT)` cần distinct union hoặc thuật toán phù hợp. Approximate sketches có sai số và không thể tự thay exact release decisions.

### 9.4. Filter và join: đẩy sai phía có thể đổi kết quả

Giả sử muốn **giữ mọi orders**, kể cả customer không match reference. Đúng:

```sql
SELECT o.event_id,o.customer_id,r.customer_id AS ref_customer
FROM dq_canonical_orders AS o
LEFT JOIN dq_customer_reference AS r
  ON r.customer_id=o.customer_id
 AND r.snapshot_id=:reference_snapshot
WHERE o.business_day=DATE '2026-12-09'
  AND o.tenant_id='A';
```

Nếu thêm:

```sql
WHERE r.customer_id IS NOT NULL
```

thì thực tế chỉ giữ matched rows, làm mất các no-match rows cần kiểm referential consistency. Một bộ lọc đặt vào `ON` của outer join **không tương đương trong mọi trường hợp** với đặt vào `WHERE`. Đặc biệt, đẩy filter qua outer join phải bảo vệ null-extended rows.

**Điều kiện quan trọng:** reference phải có uniqueness/cardinality đúng scope/as-of. Nếu có hai reference rows match một order, join có thể nhân bản output và làm tăng SUM dù bộ lọc ngày/tenant đúng.

### 9.5. Rủi ro khi filter trước khi biết full population

Một completeness rule muốn tìm records **không tồn tại** không thể chỉ quét những rows đang có. Với expected manifest:

```text
expected IDs: E05,E06,E07,E13
observed canonical IDs: E05,E06,E07
```

Một query `COUNT(*) FROM observed WHERE day09/tenantA` vẫn trả3 ở cả baseline/pushdown, nhưng **source presence=3/4=75%**. Dù null rate trong observed là1/3, dữ liệu **chưa đủ để chấm quality của toàn expected population**. Cần anti-join expected↔observed, cutoff và `NOT_EVALUATED/MISSING_SOURCE` hoặc chính sách tính trên observed có cảnh báo coverage riêng.

### 9.6. Late arrivals và lọc sai theo ingestion time

Event E06 thuộc ngày09 nhưng được nhận lúc 00:03 ngày10. Nếu pushdown:

```sql
WHERE DATE(received_at)=DATE '2026-12-09'
```

để kiểm **business_day=09**, E06 sẽ bị bỏ dù nó thuộc population đúng. Source event time, ingestion time và business day có thể khác. Hãy:

- Định nghĩa temporal grain bằng event time hoặc business date chuẩn hóa.
- Dùng thời điểm cutoff/watermark để chờ/sửa late arrivals.
- Chọn storage partitioning phù hợp với workload và correction semantics.
- Khi một event được cập nhật business day, bảo vệ cross-partition move và old/new revisions.
- Đối soát expected IDs theo business day, không lấy scan results làm expected manifest.

### 9.7. Non-deterministic UDF và biến đổi không thuần

Một Java rule gọi external API để xác thực dữ liệu tại “thời điểm hiện tại” không có cùng kết quả nếu SQL rewrite gọi vào thời điểm khác. Tương tự:

```text
value accepted if current_time < expiry_time
reference lookup using latest snapshot
random sample without fixed seed
locale-sensitive normalization using current locale
```

Chỉ có thể pushdown **an toàn** khi đóng băng `as_of`, reference snapshot, timezone/locale, canonicalization version và input population. Nếu UDF có side effects, thay số lần gọi khi optimizer reorder có thể đổi hành vi; cần tách **pure validation** khỏi side-effecting operations.

### 9.8. Sampling và min/max không thay exact gate

Giả sử một dataset có một lỗi amount rất hiếm, nằm ngoài 1% sample. Một phép lấy mẫu có thể nhanh nhưng **bỏ sót lỗi critical**. Không được tuyên bố “amount consistency PASS” cho toàn tập chỉ từ sample nếu contract đòi kiểm chính xác mọi record.

Có thể dùng:

- **Profiling nhanh** với sampling có seed/sampling frame rõ.
- **Anomaly detection** dùng sketches và confidence bounds.
- **Full/exact validation** cho critical release gates hoặc population được yêu cầu.

Khi áp dụng mẫu, luôn lưu `sample_n,population_n,sampling_method,seed,selection_bias` và có mức uncertainty. Một sample 0 lỗi không có nghĩa population 0 lỗi.

### 9.9. Pushdown không được thay đổi reason-code taxonomy

Trong DATA_QUALITY, một record có thể là:

```text
MISSING_CUSTOMER
INVALID_QUANTITY
AMOUNT_MISMATCH
NOT_EVALUATED_REFERENCE_UNAVAILABLE
SOURCE_NOT_PRESENT
```

Nếu dịch logic Java thành SQL nhưng gom tất cả thành `INVALID` hoặc tự chuyển `NOT_EVALUATED` thành `PASS`, dashboard và routing/quality gates có thể sai. Tối ưu đúng cần so **per-record reason codes và assessed/unknown counts**, không chỉ một số `fail_n`.

## 10. Kiến trúc dữ liệu đáng tin khi kiểm ở quy mô lớn

### 10.1. Luồng xử lý đề xuất

```mermaid
flowchart LR
    M["Independent expected manifest / version"]
    S["Canonical source snapshots"]
    P["Storage prune: date/tenant/columns"]
    D["Identity & revision verification"]
    Q["Pushdown SQL: counts, nulls, invariants"]
    J["External reference / Java domain checks"]
    R["DQ results: PASS/FAIL/NOT_EVALUATED"]
    G["Quality/release gate + audit"]
    M --> G
    M --> D
    S --> P --> D
    D --> Q --> R --> G
    D --> J --> R
```

Chú ý thứ tự **manifest/snapshot trước quyết định release**. Một query chạy nhanh trên subset không giúp phân biệt “source thật sự rỗng” với “partition chưa tới” nếu không có expected evidence.

### 10.2. Giữ source snapshot, evaluation và rule version nhất quán

Một kết quả chất lượng có thể lưu:

```text
evaluation_run_id
environment,tenant,source,dataset
business_day,window_start,window_end
source_snapshot_id,source_manifest_ref
canonicalization_version,identity_conflict_count
rule_id,rule_version,code_build_digest
reference_snapshot_id,reference_as_of
expected_n,observed_n,eligible_n,assessed_n
invalid_n,not_evaluated_n,excluded_n
reason_counts,decision_status
storage_scan_metrics_ref,query_plan_digest
evaluated_at,committed_at,owner
```

Nếu benchmark baseline đọc snapshot S1 và pushdown đọc S2 sau correction, khác biệt có thể do **data thay đổi**, không phải optimizer. Query plan digest cũng có thể đổi do statistics/index/engine version; ghi điều kiện để tái lập.

### 10.3. Source manifest phải độc lập với query observed

Một source có thể cung cấp:

- Expected event IDs hoặc expected logical count theo partition/day.
- Producer sequence ranges / Kafka offsets đã commit theo cutoffs.
- Object manifest với checksums và partition completion marker.
- Source snapshot ID và watermark policy.

Manifest nên được xác nhận từ nguồn tin cậy **không chỉ là `COUNT(*)` của cùng bảng observed**. Nếu một partition không được tạo, việc `SELECT COUNT(*)` trả0 không chứng minh `expected_n=0`; phải có expected-partition grid/manifest.

### 10.4. Partial aggregation theo shards

Đối với một rule null-rate, trên từng shard \(i\):

\[
n_i=\mathrm{eligibleCanonicalCount}_i,\qquad
m_i=\mathrm{nullCount}_i.
\]

Chỉ khi các shard **rời nhau theo logical event identity/version** và coverage hoàn tất:

\[
\mathrm{MissingRate}
=\frac{\sum_i m_i}{\sum_i n_i}.
\]

Nếu source retry E05 nằm ở hai shards, `n_i` có thể đếm trùng, cần dedupe **trước** gộp hoặc một canonical-global state. Nếu một shard chưa xong, không được cộng các shards đã xong rồi tuyên bố đó là rate cuối của toàn population. Khi một shard empty expected, phải biết đó là expected-zero hay missing-shard.

### 10.5. Materialized quality metrics và incremental maintenance

Chạy lại `COUNT(*)` trên nhiều tỷ events mỗi năm có thể tốn kém. Một hệ thống có thể lưu **metrics per partition/window/run** rồi tổng hợp incremental:

```text
(tenant,business_day,rule_version,snapshot_revision)
→ assessed_n, invalid_n, evaluated_n
→ checksum, watermark, lineage/source manifest
```

Khi source correction/CDC delete một event, state phải **retract old contribution** rồi add new hoặc recompute partition. Không tự append cả metric cũ và metric mới rồi SUM. Đối với `COUNT DISTINCT` hoặc quantiles, incremental change support cần thuật toán và state riêng; không dùng phép trừ một cách tùy tiện nếu không có invertible summary.

Ví dụ E06 missing customer được sửa từ NULL→C-05:

```text
Old current metrics for day09 tenant A:
  assessed=3, missing=1

New current metrics after authorized correction:
  assessed=3, missing=0

Correct adjustment:
  remove old E06 missing contribution (-1)
  insert corrected E06 nonmissing contribution (+0)
  keep assessed=3
```

Nếu app cộng thêm một event mới thay vì update logical identity, sẽ báo `assessed=4` và sai quality rate. Duy trì `source_event_version/evaluation_revision` và stable identity là điều kiện cho incremental optimization.

### 10.6. Multi-tenant isolation và chi phí tài nguyên

Một query được pushdown có thể tạo load lớn lên storage shared:

- Tenant A chạy full-scan đột xuất có thể ảnh hưởng tenant B.
- Một `GROUP BY` cardinality rất cao có thể làm spill memory/disk.
- Một join quality rule với reference khổng lồ có thể làm phát sinh shuffle.
- Cùng rule chạy lặp 20 lần vì retries gây load nhiều hơn dù từng lần đã prune.

Do đó production cần **resource groups/quotas, concurrency limits, cancellation, retry backoff, caching/incremental state**, cùng security boundary. Một plan nhanh khi chạy đơn lẻ chưa chắc đáp ứng SLA khi nhiều tenants cùng chạy.

### 10.7. Không giảm chất lượng audit để giảm chi phí

Có thể chỉ chuyển về ứng dụng:

```text
assessed_n=3
missing_customer_n=1
invalid_quantity_n=0
amount_mismatch_n=0
declared_sum=290
source_snapshot=SYN-S1
scoped_event_ids_digest=...
evidence_ref=restricted://dq-results/...
```

Thay vì chuyển toàn bộ raw payload, hệ thống giữ **error evidence** ở kho có ACL, chỉ gửi các IDs/digests đã được cho phép. Nhưng phải bảo đảm có khả năng **truy xuất từng record lỗi** khi điều tra; một count `missing=1` không đủ nếu không biết record E06 và input snapshot tạo ra kết quả.

## 11. Thiết kế benchmark, so sánh chi phí và kiểm sự công bằng

### 11.1. Hai baseline phải có cùng bài toán

Một benchmark có ý nghĩa cần cố định:

```text
same source + canonical snapshot
same expected manifest and cutoff
same tenant/date/rule scope
same rule/predicate/reference version
same result materialization options
same security policy / available columns
same concurrency class and resource limits
comparable cache state (cold/warm recorded)
known engine/storage versions
```

**Không so** “baseline trả toàn bộ raw rows qua network” với “pushdown chỉ trả một count” rồi tuyên bố khác biệt hoàn toàn nhờ predicate pushdown. Cần tách lợi ích **partition prune**, **projection**, **aggregation**, **network reduction** và **caching** trong nhiều biến thể.

### 11.2. Bốn kế hoạch kiểm thử

| Plan | Thiết kế | Cần đo |
|---|---|---|
| **P0 — full scan** | Đọc toàn bộ source snapshot, lọc/chấm downstream. | All physical bytes/rows, network, CPU, latency. |
| **P1 — partition prune** | Chỉ partitions thuộc business_day được phép. | Skipped partitions, scanned bytes, full correctness parity. |
| **P2 — prune + tenant index/row-group filter** | Thêm tenant predicate ở storage access nếu hỗ trợ. | Bytes/pages thực còn đọc, query plan và parity. |
| **P3 — prune + projection + partial aggregation** | Chỉ chọn cột, tính counts/sums gần dữ liệu. | Network bytes, aggregate correctness, evidence accessibility. |

Trên fixture:

- P0 logical cost model: **14 physical receipts**.
- P1 logical partition read: **6 physical receipts**.
- P2 **có thể** xuống gần **4** chỉ nếu storage thực sự skip được phần tenant B; nếu không, physical read vẫn6 và output matched4.
- P3 trả **một metric row** thay vì bốn physical rows hoặc ba canonical rows, nhưng cần **evidence path** cho record lỗi E06.

### 11.3. Tính chi phí minh họa

Với giả định **mỗi physical receipt = 1 KiB** và chỉ tính bytes quét:

| Plan | Physical bytes assumed | Tiết kiệm so P0 |
|---|---:|---:|
| P0 | 14 KiB | 0% |
| P1 | 6 KiB | \(8/14\approx57{,}14\%\) |
| P2 *nếu index/row group skip thật* | 4 KiB | \(10/14\approx71{,}43\%\) |
| P3 | Chưa xác định | Phụ thuộc encoding, projection và partial aggregation. |

**Không suy P3 đọc 1 KiB** chỉ vì trả một metric row; storage vẫn phải xét dữ liệu cần đếm. Với P2, 4 KiB chỉ là **conditional best-case trong mô hình đồng nhất**, không phải lời hứa của mọi engine.

### 11.4. Kiểm tốc độ không che sai lệch

Trước khi dùng `latency_ms` hoặc `bytes_read` để chọn plan tốt, kiểm:

```text
actual_event_ids == expected_event_ids
assessed_n == 3
missing_customer_n == 1
invalid_quantity_n == 0
amount_mismatch_n == 0
declared_total_sum == 290
identity_conflicts == 0
source_manifest_coverage == 100% (fixture)
NOT_EVALUATED handling == expected policy
```

Nếu P2 nhanh nhưng báo `assessed=2,missing=0`, **loại P2 khỏi benchmark thành công**. Nếu P3 đúng summary nhưng mất hoàn toàn error evidence và gây khó RCA, cần thêm chi phí/evidence retention gate, không chỉ chọn plan nhanh nhất.

### 11.5. Đo latency và resource dưới tải thật

Một protocol benchmark:

1. Chạy warmup phù hợp, ghi physical layout, query plan và statistics.
2. Chạy nhiều lần cho P0..P3 trên **cùng snapshot**, hoán đổi thứ tự để giảm thiên lệch cache.
3. Thu `p50,p95,p99` latency, CPU time, memory peak/spills, physical bytes, rows, partitions scanned, network bytes, cache hit ratio.
4. Ghi concurrency, query queue time, throttling, retries và index maintenance overhead.
5. So exact correctness oracle trước khi tóm tắt latency.
6. Kiểm dữ liệu có skew: nhiều tenants, nhiều ngày, high-null, large JSON payload, sparse/cold partitions.
7. Thử failure/correction/replay để biết tối ưu vẫn đúng khi dữ liệu thay đổi.
8. Triển khai canary, đặt stop criteria, giữ rollback và quan sát production scan metrics.

Không dùng một lần chạy nhanh làm bằng chứng SLA đạt; đặc biệt p95/p99 trong môi trường shared load có thể khác hẳn p50 trên máy thử.

### 11.6. Một cải thiện scan chưa chắc cải thiện end-to-end

Nếu P0 dùng 40 ms scan + 200 ms chờ reference API, còn P1 dùng 15 ms scan + 200 ms reference:

```text
P0 overall latency = 240 ms
P1 overall latency = 215 ms
scan improvement = (40-15)/40 = 62.5%
overall improvement = (240-215)/240 ≈ 10.42%
```

Đây là **số giả lập để phân biệt bottleneck**, không là benchmark production. Bài học: tối ưu scan quan trọng khi scan chiếm chi phí đáng kể. Nếu reference API, network roundtrip, query planning hay output materialization đang chi phối, cần tối ưu **toàn pipeline** theo profiling.

## 12. Runbook: tối ưu rule mà vẫn giữ data quality gates

### 12.1. Khi một rule chậm và quét quá nhiều partitions

1. **Chốt phạm vi yêu cầu:** source, tenant, business day/window, quality dimension, rule version, input snapshot và expected manifest.
2. **Đọc physical plan:** số partitions, scan nodes, `Filter`/`Index Cond`, column projection, remote data read, actual loops, buffers.
3. **Xác minh partition key:** có phải business day theo hợp đồng không, có time zone/late-event/correction case không?
4. **Tìm điều kiện SARGable:** chuyển filter ngày thành range có UTC boundaries phù hợp, tránh cast/function trên partition/index column khi không được tối ưu.
5. **Đảm bảo identity scope:** event retries, canonicalization, corrections và tenant isolation trước khi reorder.
6. **Thử P1 partition pruning:** compare exact event IDs, counts, reason codes, aggregates và manifest coverage với P0.
7. **Thử P2 index/row-group filtering:** đo physical bytes, đừng chỉ nhìn rows matched.
8. **Thử P3 projection/aggregation:** giữ error evidence/audit và không đổi denominator.
9. **Benchmark công bằng:** cùng snapshot, quyền, cache/concurrency, số runs; xem p50/p95 và I/O.
10. **Rollout có rollback:** canary, watchdog và regression tests cho late data, duplicate/NULL/empty partitions.

Nếu không xác nhận được **kết quả logic tương đương**, dừng rollout tối ưu dù p95 tốt hơn nhiều.

### 12.2. Khi query nhanh hơn nhưng tỷ lệ lỗi giảm bất thường

Ví dụ baseline:

```text
assessed_n=3
missing_customer_n=1
missing_rate=1/3=33.33...%
```

Sau tối ưu:

```text
assessed_n=2
missing_customer_n=0
missing_rate=0/2=0%
```

Cần kiểm:

1. Có `WHERE customer_id IS NOT NULL` trước aggregation không?
2. Có một `JOIN`/`WHERE ref...` làm rơi rows unmatched không?
3. Có đổi `COUNT(*)` thành `COUNT(customer_id)` không?
4. Có bỏ một partition/day/tenant do sai business-time predicate không?
5. Dedupe có đang gộp hai logical events khác nhau không?
6. Input snapshot/effective rule version có đổi giữa hai lần chạy không?
7. Source presence/evaluation coverage có thấp hơn mặc dù query trả nhanh không?

**Không** đánh dấu “chất lượng dữ liệu cải thiện” chỉ vì sau tối ưu ít rows FAIL hơn.

### 12.3. Khi thêm tenant filter nhưng bytes read không giảm

Trong fixture, ngày09 có sáu receipts, tenant A match bốn. Nếu physical scan vẫn đọc sáu:

- Có thể tenant A/B cùng row group/page; data skipping không loại được B.
- Partition chỉ theo ngày, không có index hoặc statistics chọn lọc theo tenant.
- Query optimizer chọn sequential scan vì partition đủ nhỏ.
- Filter được đẩy tới **query engine operator** nhưng không xuống **storage access method**.
- Column statistics cũ khiến estimates không tốt.

Đối chiếu `EXPLAIN` và actual I/O. Có thể thử clustering, thêm index, thay partition scheme **nếu workload đủ lặp và cost ingestion/maintenance phù hợp**. Không ép index scan cho một workload nhỏ chỉ vì muốn thấy “có dùng index”.

### 12.4. Khi một partition không tồn tại và mọi rule báo PASS

Giả sử manifest expected cho ngày09 tenant A là **4 logical IDs**, nhưng chỉ thấy E05,E06,E07:

```text
expected_n=4
observed_distinct_n=3
source_presence=3/4=75%
rule_assessed_n=3
missing_customer_n=1
rule_result=PARTIAL_OR_UNKNOWN_FOR_EXPECTED_POPULATION
```

Tỷ lệ null trên observed vẫn `1/3` nhưng **không đại diện toàn expected set**; kết quả finality phải tùy rule contract và source cutoff. Không báo PASS chỉ vì `COUNT(FAIL)` trên nguồn còn lại bằng0.

Một truy vấn SQL **độc lập** để xác định missing IDs:

```sql
WITH
expected(event_id) AS (
    VALUES
      ('E05'::text),('E06'),('E07'),('E13')
),
observed(event_id) AS (
    VALUES
      ('E05'::text),('E06'),('E07')
),
missing AS (
    SELECT e.event_id
    FROM expected AS e
    LEFT JOIN observed AS o USING(event_id)
    WHERE o.event_id IS NULL
)
SELECT
    (SELECT COUNT(*) FROM expected) AS expected_n,
    (SELECT COUNT(*) FROM observed) AS observed_n,
    (SELECT COUNT(*) FROM missing) AS missing_n,
    (SELECT STRING_AGG(event_id,',' ORDER BY event_id)
     FROM missing) AS missing_event_ids;
-- expected=4, observed=3, missing=1, missing_event_ids=E13
```

**Đây là một tình huống mở rộng độc lập**, không thay golden fixture 12 logical events. Trong production expected IDs phải lấy từ manifest đáng tin, observed phải canonicalize đúng version và scope; nếu source còn chưa final, ghi `UNKNOWN_PENDING_MANIFEST` thay vì quy lỗi thiếu event ngay.

### 12.5. Khi `COUNT(DISTINCT)` bị sai sau parallelization

Giả sử hai partitions đều chứa business order key O-777 (hai logical events khác nhau). Mỗi partition tính distinct1, rồi gộp bằng SUM→2. Nhưng toàn bộ union có **một distinct business key**.

```text
partition P1 distinct(order_id)=1 {O-777}
partition P2 distinct(order_id)=1 {O-777}
sum local distinct counts=2     (SAI)
global distinct keys={O-777}     (đúng distinct count=1)
```

Nếu rule cần phát hiện duplicate business orders, có **2 logical events với same key**, phải đánh giá số repeats theo contract thay vì chỉ xuất ra distinct count1. Tối ưu an toàn: canonical event stream → global grouping/hash partition by **business key** → `COUNT(*)>1`; hoặc bảo đảm partitioning theo key và không có cross-shard duplicates bằng source contract.

### 12.6. Khi source correction khiến kết quả incremental sai

Một correction E06 đổi `customer_id=NULL→C-05`. Nếu materialized DQ counts chỉ được **cộng thêm**:

```text
old: assessed=3, missing=1
append new revised E06: assessed=4, missing=1
```

Đó là sai. Cần version-aware update/retract theo logical identity:

```text
remove E06/v1 contribution: assessed-1, missing-1
add E06/v2 contribution:    assessed+1, missing+0
new current: assessed=3, missing=0
```

Giữ historical evaluations v1/v2 cho audit nhưng materialized **current** chỉ đếm authoritative revision. Khi correction đổi business day/tenant partition, phải reconcile cả partition cũ và mới, không chỉ partition đang scan.

### 12.7. Khi rule dùng external reference và pushdown bị giới hạn

Ví dụ một amount accuracy rule cần tỷ giá tham chiếu:

- Đẩy **source scope filters/needed columns** xuống storage.
- Có thể preaggregate theo `currency,day` nếu công thức cho phép.
- Join reference theo đúng `FX_snapshot_id,effective_time`.
- Kiểm reference availability/uniqueness và missing rates.
- Dùng Java/SQL để so expected amount với quy tắc rounding cụ thể.

Nếu reference chưa tải xong, trả **NOT_EVALUATED_REFERENCE_UNAVAILABLE**, không cho `null exchange rate` tự biến thành0 rồi PASS. Không gọi một query nhanh nhưng join sai as-of là tối ưu hợp lệ.

### 12.8. Khi một tối ưu làm lộ dữ liệu tenant khác

Một phương án scan tất cả tenants rồi lọc trong ứng dụng có thể sai quyền truy cập ngay cả khi output chỉ có tenant A. Khi xem plan:

1. Kiểm storage authorization và row-level security.
2. Kiểm query/user/service account chỉ được đọc scope cần thiết.
3. Kiểm raw evidence/log/EXPLAIN traces không chứa PII hoặc IDs của tenant khác.
4. Kiểm caching và temporary files không chia sẻ trái quyền.
5. Kiểm audit access và rule/snapshot identity.

**Hiệu năng không phải lý do để phá ranh giới tenant.** Nếu thiếu quyền cần thiết, xử lý theo quy trình cấp quyền/aggregate bảo mật, không bypass bằng full-scan service account không kiểm soát.

### 12.9. Khi nào được kết luận đã tối ưu thành công?

Một thay đổi được coi thành công khi:

```text
Correctness:
  same canonical event/record set or approved equivalent scope
  same rule outcomes/invalid reasons on same snapshot
  same denominators and source coverage expectations
  same quality release/NOT_EVALUATED decisions

Performance:
  physical bytes/pages/partitions measurably reduced,
  or end-to-end latency/resource cost improved under target workload
  no unacceptable write/index/build overhead

Safety:
  no cross-tenant exposure
  no hidden missing/late/revised events
  error evidence and audit remain reproducible
  rollback and runtime monitoring in place
```

Giảm **CPU** dù physical bytes không đổi cũng có thể là cải thiện hợp lệ (vectorization, expression pushdown); nhưng phải báo đúng loại hiệu năng được cải thiện thay vì tự gọi là giảm I/O.

## 13. Bài thực hành

Mỗi câu dùng golden fixture ở mục 4 (12 logical events, 14 receipts, hai retries E05/E08), trừ khi nêu **một biến thể độc lập**. Không tích lũy mutations từ câu này sang câu khác. Trả lời cần phân biệt **physical receipts, canonical events, matching population, quality metric và source completeness**, cũng như không hứa physical bytes khi không có plan xác minh.

### Bài 1 — Tầng pushdown

1. Phân biệt partition pruning, predicate pushdown, projection pushdown, index filtering, row-group skipping và partial aggregation.
2. `WHERE business_day=DATE '2026-12-09'` có thể tiết kiệm bước nào?
3. Vì sao `WHERE tenant_id='A'` không chứng minh storage đọc bốn thay vì sáu receipts?
4. `SELECT COUNT(*)` trả một row; có nghĩa storage chỉ đọc một row không?
5. Với Parquet row groups trộn A/B, điều gì xảy ra khi dùng min/max tenant?
6. Khi nào sequential scan tốt hơn index scan?
7. Tại sao partial AVG phải gộp count và sum?
8. Có thể dùng approximate distinct count thay exact critical uniqueness gate không?

### Bài 2 — Golden dataset và mẫu số

1. Tính physical receipts, logical events và verified retries toàn fixture.
2. Tính physical receipts ở từng ngày.
3. Trong ngày09 tenant A, liệt kê receipts matching và canonical event IDs.
4. Tính assessed_n, missing_customer_n, invalid_qty_n, amount_mismatch_n và declared sum.
5. Tính missing-customer rate với mẫu số đúng.
6. Nếu lọc `customer_id IS NOT NULL` trước rule, tỷ lệ sai là bao nhiêu?
7. Nếu SUM trên bốn raw scoped receipts chưa dedupe, tổng sai là bao nhiêu?
8. Tenant B ngày09 có bao nhiêu physical/logical records và amount sum là bao nhiêu?
9. Vì sao physical receipts all14 không là số business orders14?

### Bài 3 — SQL và identity

1. Chạy truy vấn `WITH raw_events/raw_receipts` và đối chiếu `same_results`.
2. Giải thích nhiệm vụ của `all_identity` và `scope_identity`.
3. Vì sao trong golden fixture lọc day/tenant trước canonicalize vẫn đúng?
4. Khi nào lọc tenant trước identity verification có thể che một payload conflict?
5. Vì sao `COUNT(DISTINCT order_id)` không thể tự thay `canonical events` cho mọi domain?
6. Nếu E05 retry mang amount999 nhưng cùng event_id/version, hệ thống nên xử lý thế nào?
7. Vì sao `COUNT(customer_id)` không là `assessed_n` cho completeness rule?
8. Nếu `quantity=NULL`, sự khác nhau giữa `quantity<=0` và `quantity IS NULL OR quantity<=0` là gì?
9. Trong SQL mẫu, vì sao `same_results=true` chưa chứng minh query thực chỉ đọc sáu physical rows?

### Bài 4 — Java và scan counters

1. Chạy `QualityPushdownDemo` và giải thích từng dòng expected output.
2. Vì sao baseline đọc14 nhưng chỉ assessed3?
3. Vì sao pruned physicalRead6, matchingPhysical4, canonicalEvents3?
4. Java có chứng minh row group/index của một DB cụ thể hoạt động không?
5. Nếu đổi ngày08 tenant A, expected IDs và invalid reasons/sum là gì?
6. Nếu đổi ngày10 tenant A, expected amount mismatch count/sum là gì?
7. Nếu đảo thứ tự physical receipts, logic metrics có đổi không?
8. Nếu duplicate receipt có cùng ID/version nhưng payload khác, Java phản hồi gì?
9. Vì sao `Map<LocalDate,List<Receipt>>` trong RAM không thay evidence storage benchmark thật?

### Bài 5 — Correctness của phép đẩy filter

1. Phân biệt `Filter(scope)` và `Filter(valid rows)` trong một rule thống kê lỗi.
2. Một `LEFT JOIN` customer reference bị thêm `WHERE r.customer_id IS NOT NULL` sẽ làm gì?
3. Hai partitions đều có O-777; cộng local distinct counts có đúng global distinct không?
4. Nếu quantity NULL nhưng rule yêu cầu dương và có mặt, predicate nào nhận ra lỗi?
5. Vì sao `IS DISTINCT FROM` có thể thay đổi semantics so với `<>`?
6. Nếu Java dùng Unicode normalization mà SQL chỉ lower-case, có chắc hai rule tương đương không?
7. Vì sao pushdown `DATE(received_at)` có thể làm mất event của đúng business day?
8. Một query dùng current reference snapshot để kiểm records cũ có thể gây lỗi gì?
9. Những điều kiện nào cần trước khi đẩy filter qua dedup/outer join?

### Bài 6 — Manifest, empty windows và source coverage

1. Nếu expected IDs là E05,E06,E07,E13 nhưng observed chỉ có E05,E06,E07, source presence là bao nhiêu?
2. Có thể nói null rate trên toàn expected population là1/3 không?
3. Nếu query trả0 rows và chưa có manifest, có thể kết luận expected_n=0 không?
4. Khi expected_n=0 đã xác nhận, tỷ lệ lỗi `0/0` nên báo thế nào?
5. Có thể dùng watermark một mình chứng minh đã nhận mọi expected IDs không?
6. Nếu partition ngày09 bị thiếu hoàn toàn, bộ lọc pushdown có tự phát hiện không?
7. Làm sao thiết kế watchdog để phát hiện source/evaluator outage?
8. Nếu baseline và pushdown cùng bỏ E13 vì nguồn chưa tới, parity có chứng minh completeness không?

### Bài 7 — Benchmark và EXPLAIN

1. Nêu bốn kế hoạch P0..P3 và điểm khác nhau.
2. Theo giả định 1 KiB/receipt, tính bytes P0, P1 và scan reduction.
3. Nếu tenant index thật sự skip tenant B, P2 có thể đọc tối thiểu bao nhiêu KiB? Điều kiện?
4. P3 trả một metric row; có được suy bytes đọc là1 KiB không?
5. Vì sao `EXPLAIN ANALYZE` cần thận trọng trên production?
6. Giải thích `Index Cond` vs `Filter`, `Rows Removed by Filter` và `Buffers read/hit`.
7. Nếu scan latency giảm62.5% nhưng overall latency chỉ giảm10.42%, tại sao?
8. Vì sao benchmark hai plans trên snapshots khác nhau không công bằng?
9. Một query nhanh hơn có thể là sai nếu oracle mismatch ở trường nào?

### Bài 8 — Incremental, CDC và corrections

1. E06 sửa customer NULL→C-05: current assessed/missing nên là bao nhiêu?
2. Nếu append E06/v2 như một event mới không retract E06/v1, kết quả sai là gì?
3. Khi correction đổi business_day, cần reconcile những partitions nào?
4. Một tombstone xóa event hợp lệ, khi incremental `COUNT/SUM` cần làm gì?
5. Vì sao partial `COUNT(DISTINCT)` không thể cộng giản đơn across shards?
6. Khi source event ID trùng giữa tenants, định danh canonical cần thay đổi ra sao?
7. Vì sao identity conflict không được chọn winner bằng latest ingestion time?
8. Những khóa/version/metadata nào cần lưu để replay có thể kiểm toán?

### Bài 9 — Runbook và bảo mật

1. Khi bytes read không giảm dù WHERE tenant chọn lọc, điều tra gì?
2. Khi invalid rate giảm sau pushdown, nên kiểm những trường nào trước?
3. Khi một source/reference unavailable, rule nên trả PASS/FAIL/NOT_EVALUATED thế nào?
4. Khi một query cross-tenant nhưng chỉ trả aggregate cho A, cần xác minh gì về quyền truy cập?
5. Đề xuất một bộ metrics theo dõi cả performance và data quality trên một dashboard.
6. Một canary có p95 tốt hơn nhưng mất error evidence: có thể release không?
7. Nếu CPU tốt hơn nhưng physical bytes không giảm, có phải tối ưu thất bại không?
8. Khi ngày09 có late arrivals, có được đóng cửa sổ chỉ dựa `COUNT(*)` của rows đã đến không?

### Bài 10 — Thiết kế giải pháp production

Một pipeline có PostgreSQL lưu event metadata, object storage dạng cột, Java domain validators, CDC corrections, nhiều tenants và một customer reference snapshot. Hãy:

1. Chọn các storage/data-layout keys theo query workload và source identity.
2. Đề xuất query pushdown kiểm completeness, validity và amount consistency.
3. Chỉ ra phép nào không nên pushdown nếu reference snapshot chưa có.
4. Thiết kế source manifest, expected-window grid và NOT_EVALUATED statuses.
5. Thiết kế canonicalization/revision và idempotent partial aggregation.
6. Đề xuất SQL/Java exact oracle để so v1/v2 plan trên cùng snapshot.
7. Thiết kế benchmark có warm/cold cache, p50/p95, I/O, CPU và concurrency.
8. Nêu cách tránh cross-tenant data leak và bảo vệ error evidence.
9. Đặt stop/rollback criteria cho production canary.
10. Ghi tối thiểu 15 trường audit metadata cho một optimized DQ evaluation.

## 14. Đáp án và hướng dẫn giải

### 14.1. Bài 1 — Các tầng pushdown

1. **Partition pruning** bỏ toàn bộ partitions ngoài scope trước khi quét; **predicate pushdown** đẩy điều kiện đến scan/connector; **projection pushdown** giảm cột đọc; **index filtering** tìm row locations qua access path; **row-group skipping** dùng min/max/dictionary/bloom/stats để bỏ vùng; **partial aggregation** tính summary gần nguồn rồi gộp.
2. `business_day=09` có thể bỏ hai partitions ngày08/10 nếu metadata/index đúng; trong fixture physical scan từ14 xuống6 receipts. Nhưng nếu bảng không partition theo ngày, query có thể vẫn đọc nhiều pages.
3. Tenant A chỉ có4 **matching receipts**, còn partition ngày09 có6. Nếu storage không index/clustering/row-group skip, engine vẫn phải đọc6 rồi lọc A/B downstream. Số rows matching **không chứng minh bytes read**.
4. Không. `COUNT(*)` trả một **aggregate row** sau khi engine đã đếm cả population cần thiết. Physical input rows có thể rất lớn; metadata optimization có thể giúp một số trường hợp nhưng phải xem plan/correctness.
5. Khi A/B cùng row group, min/max từ A đến B có thể **không đủ để loại group**; storage phải đọc relevant pages. Dictionary/bloom có thể giúp nếu connector/layout hỗ trợ; false positives chỉ làm đọc thừa, không được loại true matches.
6. Sequential scan có thể nhanh hơn khi bảng nhỏ hoặc query cần phần lớn dữ liệu, index overhead cao hay locality tốt. Đừng đo hiệu quả bằng “có dùng index” mà bằng actual cost/latency đúng scope.
7. AVG toàn cục là `SUM(sums)/SUM(counts)`, không trung bình ngang các AVG của shards trừ khi counts bằng nhau và semantics giống nhau. Ví dụ9/100 và31/200 cho40/300, không phải average của9% và15.5%.
8. Không tự thay exact uniqueness critical gate bằng approximate sketch có sai số. Có thể dùng approximate cho profiling/trends nếu policy công bố bounds và không dùng nó làm final enforcement quyết định.

### 14.2. Bài 2 — Golden results

```text
all physical receipts          = 14
all canonical logical events   = 12
verified redeliveries          = 2 (E05 and E08)
identity conflicts             = 0

day08 physical receipts        = 4
day09 physical receipts        = 6
day10 physical receipts        = 4

day09 tenant A raw receipts:
  original-E05
  original-E06
  original-E07
  redelivery-E05

day09 tenant A canonical IDs:
  E05,E06,E07

assessed_n                     = 3
missing_customer_n             = 1 (E06)
invalid_quantity_n             = 0
amount_mismatch_n              = 0
declared_total_sum             = 100+70+120 = 290
```

\[
\mathrm{MissingCustomerRate}
=\frac{1}{3}=33{,}33\ldots\%.
\]

Sai khi áp `customer_id IS NOT NULL` quá sớm: E06 bị bỏ, nên assessed2 và missing0 ⇒ **0/2=0%**, một tỷ lệ không còn đo population gốc. Sai khi SUM trên raw receipts: `100+70+120+100=390` do E05 gửi lại.

Ngày09 tenant B có **E08** (1 logical event) nhưng **hai physical receipts** (original E08 và retry E08); canonical declared sum **120**, missing customer0. Nếu cộng raw là240, đó là lỗi duplicate.

14 là số **deliveries vào storage**, không phải orders14. Hai retries không tạo logical events/order IDs mới; phải phân biệt transport delivery và business/entity grain.

### 14.3. Bài 3 — SQL và identity semantics

1. `same_results=true` với `assessed3,missing1,badQty0,badAmount0,sum290,IDs=E05,E06,E07`, và counters `allPhysical14,dayPhysical6,scopedPhysical4,allCanonical12,retrySurplus2,conflicts0`.
2. `all_identity` kiểm payload variants trên **toàn fixture** theo event ID trước khi chọn canonical representative; `scope_identity` kiểm trên tập đã lọc day/tenant. Hai đường hợp lệ bằng nhau vì fixture có scope bất biến và không có conflict.
3. Mọi retry của E05/E08 giữ **cùng day,tenant,version và payload**. Do đó filter không chia tách một equivalence class của logical event; E05 là A ngày09 và E08 là B ngày09 ở mọi delivery.
4. Nếu cùng E05/v1 có hai payload khác tenant hoặc business day nhưng event ID được hứa unique toàn source, lọc A trước có thể che bản B conflict. Phải xác thực canonical identity globally/source-scoped hoặc dựa vào committed identity index. Nếu ID thực tế chỉ unique trong tenant thì identity key phải chứa tenant.
5. `order_id` là business key, có thể xuất hiện trong updates, CDC revisions hoặc duplicate business events. `DISTINCT order_id` có thể triệt cả evidence lẫn phiên bản hợp lệ; canonical event identity và business uniqueness là **hai kiểm khác nhau**.
6. Same E05/event-version với amount999 thay100 là **IDENTITY_PAYLOAD_CONFLICT**; quarantine/audit, không chọn latest receipt theo ingestion timestamp. Một correction hợp lệ phải có source revision/LSN và policy.
7. `COUNT(customer_id)` chỉ đếm nonnull (2). `assessed_n` là3 **eligible canonical events**, phải dùng `COUNT(*)`; missing là `COUNT(*) FILTER (WHERE customer_id IS NULL)`.
8. `quantity<=0` với NULL cho UNKNOWN/không chọn trong WHERE; `quantity IS NULL OR quantity<=0` chọn missing và nonpositive. Rule có thể cần tách hai reason codes, không tự ước tính NULL là zero.
9. Với CTE `VALUES`, optimizer có thể rewrite query. `same_results` là **functional comparison** trên fixture, không phải physical I/O evidence. Muốn đo scan cần storage table và `EXPLAIN (ANALYZE, BUFFERS)`/connector counters.

### 14.4. Bài 4 — Java scan simulator

Chương trình dự kiến in:

```text
BASELINE physical_read=14 raw_matches=4 all_logical=12 retries=2
PRUNED physical_read=6 raw_matches=4 scoped_logical=3 scoped_retry=1
DQ assessed=3 missing=1 invalid_qty=0 bad_amount=0 declared_sum=290
WRONG_FILTER assessed=2 missing=0
WRONG_RAW_SUM=390
PASS: exact baseline/pushdown parity, fixed manifest, no critical rule result lost
```

- Baseline đọc14 receipts vì `baseline` canonicalize cả nguồn. Scope filter sau canonicalization vẫn chỉ chấm3 canonical events.
- Pruned lấy bucket ngày09 có6 receipts, sau tenant A filter còn4 raw matches, rồi dedupe E05 retry thành3 canonical events. **PhysicalRead6** không bằng matched4.
- Java **không** đo file-system bytes, row groups hay database indexes; nó mô phỏng một partition map đã có sẵn. Storage benchmark phải xem actual physical plan.
- Nếu đổi sang **ngày08 tenant A**, IDs `E01,E02,E04`, assessed3, missing1 (E02), invalidQty1 (E04), badAmount0, declared sum `100+80+0=180`.
- Nếu đổi sang **ngày10 tenant A**, IDs `E09,E10`, assessed2, missing0, invalidQty0, amountMismatch1 (E10 expected100 vs declared90), declared sum `150+90=240`.
- Đảo thứ tự receipts không đổi logical metrics vì canonicalization dựa event identity và result chỉ dùng một representative exact-match. Nếu same ID/version nhưng payload khác, Java throw `IDENTITY_PAYLOAD_CONFLICT`.
- `Map<LocalDate,List<Receipt>>` là **mô hình đã partition** trong bộ nhớ; xây buckets cũng có chi phí. Nó không nói có bao nhiêu bytes thực được đọc từ PostgreSQL/Parquet hoặc caching.

### 14.5. Bài 5 — Filter reorder và semantics

1. `Filter(scope)` chọn **eligible population** như ngày/tenant; `Filter(valid)` chọn dựa trên một điều kiện mà chính rule đang kiểm. Đẩy `Filter(valid)` vào trước đánh giá invalid-rate sẽ xóa violations/thu nhỏ denominator.
2. `LEFT JOIN` + `WHERE r.customer_id IS NOT NULL` biến hiệu ứng gần inner-join và bỏ rows unmatched cần kiểm. Nếu muốn phân loại no-match, giữ left-join rows và dùng `CASE/IS NULL` trong metric logic.
3. Hai partitions có O-777: local distinct=1+1=2 nhưng global distinct union=1. Global uniqueness muốn thấy hai logical source events cùng key; không cộng local distinct counts.
4. `quantity IS NULL OR quantity<=0` bắt cả missing và nonpositive. Nếu cần reason codes riêng, dùng CASE phân loại NULL trước, nonpositive sau.
5. `IS DISTINCT FROM` coi NULL khác nonNULL là TRUE và NULL/NULL là FALSE, còn `<>` với NULL là UNKNOWN. Điều này có thể thay outcome nếu DQ contract quy định missing inputs phải NOT_EVALUATED thay vì FAIL.
6. Không chắc tương đương vì Unicode normalization, locale, collation/casefold khác nhau. Cần test fixtures, canonicalization version và xác định business semantics.
7. Late event của ngày09 có thể `received_at` ở ngày10. Filter theo received date sẽ bỏ đúng eligible event business day09; phải dùng event-time/business-day contract.
8. Latest reference snapshot có thể khác reference as-of của execution cũ, làm rule cho ra false mismatch/false PASS. Cần reference version/as-of và tính đầy đủ độc lập.
9. Chỉ reorder khi scope stable theo canonical identity/revision, join type và null-preserving behavior được giữ, time/currency/collation tương đương, source completeness/reference cutoff không bị bỏ và exact oracle vẫn khớp.

### 14.6. Bài 6 — Manifest và completeness

Expected IDs `E05,E06,E07,E13`, observed `E05,E06,E07`:

\[
\mathrm{SourcePresence}
=\frac{3}{4}=75\%,\quad
\mathrm{MissingExpectedEvents}=1.
\]

`E13` chưa được quan sát nên ta **không biết** customer ID của E13 null hay không. Tỷ lệ `1/3` chỉ đo missing customer **trong observed canonical events**, không phải đầy đủ trên expected population4. Quality gate có thể đánh dấu `PARTIAL/NOT_EVALUATED` theo contract và mở một source coverage incident.

Nếu query trả0 rows mà manifest chưa đến, không thể suy `expected_n=0`. Một source outage có thể trông giống expected-empty. Khi manifest xác nhận expected0, tỷ lệ invalid là **0/0 không xác định**, nên báo `N/A/NOT_APPLICABLE` hoặc status được duyệt, không tự 0% hay 100%.

Watermark nói về **tiến độ event-time theo contract**, không tự chứng minh producer đã gửi mọi expected IDs. Nếu toàn bộ partition không tồn tại, predicate pushdown không thể tự thấy record vắng mặt; cần expected-partition grid/manifest, heartbeat, source ingestion lag và evaluator output watchdog.

Parity baseline/pushdown cùng bỏ E13 vẫn có thể là `same_results=true` nhưng **cả hai cùng không đầy đủ**. Source completeness phải được chứng minh **độc lập với observed scan results**.

### 14.7. Bài 7 — Benchmark, physical plan và chi phí

P0 full scan toàn nguồn; P1 prune partitions theo business day; P2 thêm index/row-group skipping tenant nếu storage hỗ trợ; P3 thêm projection và partial aggregation để bớt decode/network/CPU. Tất cả phải so exact results trước.

Theo giả định mỗi physical receipt chiếm1 KiB:

\[
B_0=14\ \mathrm{KiB},\qquad
B_1=6\ \mathrm{KiB}.
\]

\[
\mathrm{ScanReduction}
=\frac{14-6}{14}
=\frac{8}{14}\approx57{,}14\%.
\]

Nếu tenant A/B có physical separation/index hiệu quả, P2 có thể đọc **4 KiB** trong mô hình đó, tức giảm `10/14≈71.43%`; nếu không, P2 vẫn đọc6 KiB rồi lọc4 matching receipts. P3 trả một metric row **không** có nghĩa chỉ đọc1 KiB.

`EXPLAIN ANALYZE` **thực thi query**, có thể ảnh hưởng production I/O/cache/concurrency; cần quyền, môi trường và load budget phù hợp. `Index Cond` là điều kiện dùng tại index access, `Filter` có thể là điều kiện được áp sau fetch, `Rows Removed by Filter` cho thấy số rows bị loại ở operator tương ứng. `Buffers shared hit` là page tìm trong cache, `shared read` thể hiện page được nạp từ tầng lưu trữ theo counters, không tự bằng “bytes disk thực” nếu còn OS cache/các tầng khác.

Với ví dụ scan40→15 ms nhưng reference luôn200 ms:

\[
\mathrm{ScanImprovement}
=\frac{40-15}{40}=62{,}5\%,\qquad
\mathrm{OverallImprovement}
=\frac{240-215}{240}\approx10{,}42\%.
\]

Benchmark snapshots khác nhau không công bằng vì record count, input versions, duplicates, cache và rule outcomes có thể khác. Oracle bắt sai khi `event ID set,assessed_n,invalid reasons,sum,source coverage,identity conflicts,NOT_EVALUATED semantics` khác. Một `COUNT(FAIL)` bằng0 trong plan nhanh không đủ.

### 14.8. Bài 8 — CDC và incremental DQ

E06 correction NULL→C-05:

```text
old current: assessed=3, missing=1
new current: assessed=3, missing=0
```

Nếu append E06/v2 không retract/replace E06/v1, có thể thành `assessed4,missing1`, làm rate thành25% thay vì **0/3=0%** cho snapshot mới. Correction phải sửa authoritative logical event state, không làm tăng logical order count.

Khi event đổi business day, cần **reconcile old and new partitions** và expected manifests tương ứng; đừng chỉ thêm vào ngày mới mà quên retract ở ngày cũ. Tombstone cần cập nhật current `COUNT/SUM` theo chính sách delete/retract và giữ history có audit. Cùng key ở nhiều shards khiến local distinct counts không additive; phải gộp key sets hoặc phân vùng đúng key.

Canonical identity production thường có `source_system,tenant_id,event_id,event_version` hoặc một domain identity khác được xác minh. Nếu event ID có thể trùng giữa tenants, `Map<event_id,...>` sẽ làm rơi hợp lệ; phải thêm scope. Same ID/version nhưng payload khác là **conflict**, không chọn “newest ingestion” như correction vì chưa có authoritative revision semantics.

Replay metadata tối thiểu:

```text
source_system,tenant_id,event_id,event_version
payload_digest,source_partition,source_offset_or_LSN
business_day,event_time,received_at
source_snapshot_id,manifest_ref,cutoff
canonicalization_version,rule_id,rule_version
reference_snapshot_id,code_build_digest
materialization_revision,writer_epoch,checkpoint_id
evaluation_run_id,reason_codes,assessed/evaluated counts
```

### 14.9. Bài 9 — Runbook và dữ liệu nhạy cảm

1. Bytes read không giảm dù tenant filter chọn lọc: kiểm physical layout, partitioning, index/row-group metadata, query planner/estimate, `Index Cond` vs `Filter`, cache và actual physical scan. Không suy thiếu tối ưu chỉ từ số rows output.
2. Invalid rate giảm: kiểm `assessed_n` và `invalid_n` cùng snapshot, filter valid-only, null semantics, join row loss, dedup key, time partition, reference version, event revision và source coverage.
3. Khi reference unavailable, rule phụ thuộc tham chiếu cần `NOT_EVALUATED_REFERENCE_UNAVAILABLE` hoặc equivalent reason, không giả FAIL/PASS. Source manifest chưa đủ cũng cần status riêng; rule không phụ thuộc reference vẫn có thể được đánh giá theo contract.
4. Cross-tenant query phải xác minh **authorization at storage/row level**, service-account privilege, cache isolation, temporary files/logging và output evidence ACL; không chấp nhận quét raw tenant B trái quyền dù cuối cùng chỉ trả summary A.
5. Dashboard nên có `physical_bytes_read,partitions_scanned,query_cpu,network,p95_latency` cùng `expected_n,observed_n,assessed_n,invalid_n,unknown_n,identity_conflicts,rule_version,snapshot_id` để thấy một plan nhanh nhưng bỏ dữ liệu.
6. Không nên release một canary mất error evidence nếu audit/RCA là yêu cầu bắt buộc. Cần lưu restricted evidence refs và exact impacted record IDs/reason codes với quyền phù hợp, rồi mới so latency.
7. CPU cải thiện dù bytes không giảm vẫn là **tối ưu CPU có thể hợp lệ** (vectorization, code generation). Không được báo là “đã giảm I/O” nếu I/O không thay đổi.
8. Late arrivals đòi event-time watermark/manifest/cutoff và correction policy. Chỉ `COUNT(*)` của observed rows không chứng minh nguồn đã hoàn tất; nếu chưa đủ, giữ `PARTIAL/NOT_EVALUATED` hoặc status theo rule.

### 14.10. Bài 10 — Thiết kế production hoàn chỉnh

**(1) Layout:** nếu thường kiểm theo `business_day,tenant_id`, cân nhắc day partition (với số partition hợp lý) và clustering/index theo tenant/event identity. Không tạo partition cho từng key có cardinality cực cao mà bỏ qua metadata/maintenance overhead. Giữ raw immutable object manifest, canonical source snapshots và source/version identity index riêng.

**(2) Query checks:** scope filter `business_day=... AND tenant_id=...` ở storage; tính:

```sql
COUNT(*) AS assessed_n,
COUNT(*) FILTER (
  WHERE customer_id IS NULL
) AS missing_customer_n,
COUNT(*) FILTER (
  WHERE quantity IS NULL OR quantity<=0
) AS invalid_qty_n,
COUNT(*) FILTER (
  WHERE declared_total IS DISTINCT FROM
        quantity::numeric*unit_price
) AS amount_mismatch_n
```

Đặt trên **canonical logical events trong committed snapshot**. Nếu missing inputs có nghĩa NOT_EVALUATED thay vì mismatch, thay predicate bằng CASE versioned policy.

**(3) Không pushdown mù:** external customer/FX reference chưa ready, semantic accuracy cần source of truth, fuzzy matching, UDF có side effects hoặc phiên bản locale/timezone chưa đồng nhất; chỉ đẩy scope/projection/preflight an toàn, giữ semantic decision ở engine/Java khi cần.

**(4) Manifest và finality:** source phát expected IDs/count/partitions cùng snapshot và cutoff; rule ledger lưu expected/observed/evaluated/invalid/missing/NOT_EVALUATED. Nếu thiếu partition hoặc reference, watchdog/HOLD; không biến zero result thành PASS.

**(5) Canonicalization và incremental:** event key source/tenant/version với payload verification, CDC LSN/revisions; logical current snapshot chỉ có một authoritative version; partial metrics dùng stable keys và retract/replace hoặc recompute khi corrections/deletes. Distinct/global uniqueness không gộp bằng SUM local distinct counts.

**(6) Exact parity:** PostgreSQL fixture và Java17 cùng golden set E05,E06,E07, counts3/1/0/0, sum290, expected presence, reason codes; mutations phải bắt sai null filter, duplicate SUM, date/collation/reference mismatch và missing event.

**(7) Benchmark:** đo P0..P3 cùng snapshot và policy, cả cold/warm cache, p50/p95/p99, physical bytes/pages, partitions, network, CPU, memory spills, source read quota, concurrency và write/index overhead. Không suy latency reduction từ scan reduction.

**(8) Security:** đẩy tenant scope vào authorized storage boundary, tránh full-scan raw cross-tenant, bảo vệ temp/cache, dùng field projection và restricted error evidence, audit access theo role/tenant. Không gửi raw PII trong dashboard.

**(9) Stop/rollback criteria:** có mismatch exact oracle, giảm eligible/evaluated coverage ngoài scope, lỗi identity conflict bị che, critical amount/uniqueness failures mất, unauthorized tenant read, runtime resource/quota vượt SLO, missing evidence hoặc new reference mismatch thì STOP/HOLD, rollback phiên bản có audit, không silently đổi rule threshold.

**(10) Audit metadata ít nhất 15 trường:**

```text
evaluation_run_id,environment,source_system,tenant_id
dataset_id,business_day,window_start,window_end
rule_id,rule_version,code_build_digest
canonical_snapshot_id,source_manifest_ref
event_identity_contract_version,source_event_version
reference_snapshot_id,reference_as_of
expected_n,observed_n,eligible_n,assessed_n
invalid_n,not_evaluated_n,identity_conflicts
reason_codes,invalid_record_evidence_ref
query_plan_digest,partitions_scanned,physical_bytes_read
cpu_ms,execution_ms,p95_latency_metric_ref
storage_connector_version,policy_version
evaluated_at,committed_at,owner_team
```

Nếu một field không áp dụng (như reference snapshot cho rule thuần NULL), ghi explicit N/A theo schema; đừng giả một snapshot reference có thật. Values và metadata được phân quyền/retained theo policy.

## 15. Checklist triển khai pushdown trong DATA_QUALITY

### 15.1. Trước khi đổi query plan

1. **Phạm vi rõ:** dataset, source, tenant, record grain, business day/window và đúng rule/version.
2. **Source snapshot cố định:** source event/canonical versions, manifests và cutoff đã được xác nhận.
3. **Expected population độc lập:** không lấy `COUNT(*)` của observed làm expected manifest.
4. **Identity contract:** phân biệt transport receipts, logical events, business keys, CDC revisions và source scope.
5. **Dedupe semantics:** exact retry chỉ bị loại khi event ID/version/payload equivalence được kiểm.
6. **Correction semantics:** source updates/tombstones có revision/retraction, không append làm tăng counts.
7. **Owner của rule và quality gate:** ai xác nhận semantic equivalence và rollback?
8. **Rule denominator:** eligible, assessed, unknown, excluded được định nghĩa trước tối ưu.
9. **Zero-denominator:** expected-empty verified khác source missing hoặc reference unavailable.
10. **Privacy/tenant isolation:** query không đọc trái quyền chỉ để tiết kiệm công lập trình.

### 15.2. Khi quyết định phép toán nào được đẩy

11. **Scope filter là stable:** ngày/tenant/source/partition attributes không bị thay do correction mà không có reconciliation.
12. **Filter không phải rule verdict:** không loại `customer_id IS NULL` trước khi tính missing rate.
13. **SQL NULL logic khớp Java:** missing/nonpositive/UNKNOWN khác nhau đúng contract.
14. **SARGability:** dùng range/key predicates phù hợp partition/index, kiểm timezone và type casts.
15. **Column projection:** chỉ đọc fields cần, không vô tình mất source/event identity hay error evidence.
16. **Aggregate mergeable:** SUM/COUNT trên disjoint canonical sets; AVG gộp counts; distinct có global semantics.
17. **Join correctness:** LEFT/INNER, filter in ON/WHERE, reference as-of và join cardinality giữ nguyên.
18. **Text/numeric semantics:** collation, Unicode normalization, decimal scale/rounding không thay khi chuyển engine.
19. **UDF deterministic:** freeze current-time/reference/locale; không push side-effecting calls một cách tùy tiện.
20. **Metadata skipping đáng tin:** statistics đủ/new snapshot, fallback scan khi không thể chắc.

### 15.3. Khi đo hiệu năng

21. **Plan physical được ghi:** `EXPLAIN`/scan nodes, partition pruning, pushed predicates và filters.
22. **Bytes/pages read là actual counter:** không thay bằng matching row count.
23. **Các lớp tiết kiệm tách riêng:** partition, predicate, projection, aggregation, network và cache.
24. **Same-snapshot benchmark:** P0/P1/P2/P3 cùng data/rule/policy/security.
25. **Cold/warm cache rõ:** thứ tự runs và concurrency/quotas được ghi.
26. **End-to-end latency:** p50/p95/p99, CPU, memory/spills, network, queue time và reference calls.
27. **Write/maintenance cost:** index/partition build, compaction, manifest capture và incremental maintenance.
28. **Workload skew:** tenant lớn/nhỏ, ngày rỗng, ngày nhiều dữ liệu, row-group mixing, high duplicate rate.
29. **Stop criteria:** query nhanh nhưng logic lệch oracle, coverage mất hoặc privacy fail phải rollback.
30. **Khả năng hồi phục:** source restart, late CDC, partial partitions, stale reference và retries được test.

### 15.4. Khi chấp nhận kết quả DATA_QUALITY

31. **Correctness oracle exact:** ID set, invalid reasons, counts, denominator và aggregates.
32. **Verified redeliveries không tăng logical metrics:** trong fixture 14 receipts→12 logical events.
33. **Golden scoped oracle:** ngày09 tenant A có E05/E06/E07, `assessed3,missing1,sum290`.
34. **Không false-green:** filter không được biến `1/3 missing` thành `0/2`.
35. **Không double-sum:** receipt E05 lặp không được làm SUM290 thành390.
36. **Source coverage gate độc lập:** nếu E13 expected nhưng missing, phải báo75% coverage chứ không giả PASS.
37. **NOT_EVALUATED được bảo toàn:** reference/source/window chưa đủ không chuyển thành PASS/FAIL ngầm.
38. **Historical results versioned:** candidate optimization, input snapshots, rule/engine versions truy lại được.
39. **Audit evidence accessible:** error record E06 có restricted reference; không chỉ có một count.
40. **Owner acceptance và canary:** regression, physical benefit và privacy/SLO đều đạt rồi mới triển khai.

## 16. Tổng kết: đúng về dữ liệu trước, nhanh về tài nguyên sau

### 16.1. Bốn nguyên tắc có thể tái sử dụng

**Nguyên tắc 1 — Lọc phạm vi, đừng lọc bỏ lỗi.** `business_day` và `tenant_id` là điều kiện chọn population để chấm; `customer_id IS NOT NULL` lại làm mất records vi phạm completeness nếu áp quá sớm.

**Nguyên tắc 2 — Đo đúng grain.** Physical receipts, logical canonical events, business orders, source expected IDs và evaluated records là **các số đếm khác nhau**. Một delivery retry không làm tăng số đơn; một source correction không tự tạo sự kiện current thứ hai.

**Nguyên tắc 3 — Đo I/O thực, không suy từ SQL output.** Trong ví dụ, từ 14 receipts toàn nguồn còn6 receipts của partition ngày09, nhưng tenant A chỉ match4 không có nghĩa storage chắc chắn đọc4. `COUNT(*)` trả một row cũng không có nghĩa storage chỉ quét một row.

**Nguyên tắc 4 — Cả dữ liệu lẫn phép kiểm cần evidence độc lập.** Hai query có thể bằng nhau và cùng bỏ sót nguồn khi manifest thiếu. Source coverage, rule version, as-of, identity conflicts, consumer impact và error evidence vẫn phải được kiểm khi tối ưu.

### 16.2. Bảng tóm tắt kết quả golden fixture

| Câu hỏi | Kết quả |
|---|---|
| Có bao nhiêu physical deliveries? | **14**. |
| Có bao nhiêu logical source events? | **12**. |
| Số verified redeliveries? | **2** — E05 và E08. |
| Có bao nhiêu partitions ngày? | **3** — ngày08,09,10. |
| Ngày09 gồm bao nhiêu physical receipts? | **6**. |
| Ngày09/tenant A có bao nhiêu matching physical receipts? | **4**. |
| Ngày09/tenant A có bao nhiêu canonical events? | **3** — E05,E06,E07. |
| Missing customer trong scope? | **1/3 = 33,33…%** — E06. |
| Invalid quantity và amount mismatch trong scope? | **0 và 0**. |
| SUM declared amount sau dedup? | **290**. |
| SUM sai nếu tính raw scoped receipts? | **390**. |
| Tỷ lệ sai nếu lọc NULL trước khi đánh giá? | **0/2 = 0%**, false-green. |
| Tiết kiệm scan theo giả định 1 KiB/receipt từ14→6? | **57,14% bytes trong mô hình**, không phải latency thực. |
| Có thể tuyên bố source đầy đủ từ parity P0/P1? | **Không**; cần expected manifest. |

### 16.3. Năm câu hỏi kiểm tra cuối bài

**Câu 1.** Nếu engine chỉ đọc partition ngày09, nó tự động đọc bốn receipts của tenant A thay vì sáu receipts trong partition không?

**Đáp án:** **Không mặc định.** Tenant filter có thể chỉ áp sau khi physical scan sáu receipts; index/clustering/row-group skipping mới có thể làm giảm bytes thực khi phù hợp. Cần `EXPLAIN` và physical I/O counters.

**Câu 2.** Vì sao `WHERE customer_id IS NOT NULL` không phải tối ưu an toàn khi tính null rate?

**Đáp án:** Nó loại **E06** là bản ghi cần phát hiện và thu nhỏ mẫu số từ3 xuống2, biến tỷ lệ từ **1/3** thành **0/2**. Cần giữ toàn bộ eligible population và dùng aggregate filtered count trên NULL.

**Câu 3.** Vì sao raw SUM của tenant A/ngày09 là390 còn canonical SUM là290?

**Đáp án:** Receipt gửi lại **E05=100** được tính hai lần nếu không dedupe theo source event ID/version/payload. Canonical set chỉ có E05,E06,E07 với amount100+70+120=290.

**Câu 4.** Baseline và pushdown đều trả assessed3,missing1. Nếu manifest expected4 sự kiện, có thể công bố rule PASS trên toàn tập không?

**Đáp án:** **Không.** Cả hai đang chỉ đánh giá 3/4 expected events (coverage75%). Cần xác định event còn thiếu và finality/cutoff; với quy tắc yêu cầu full coverage, phải giữ partial/NOT_EVALUATED/HOLD đúng policy.

**Câu 5.** Giảm physical scan từ14 KiB xuống6 KiB theo mô hình có nghĩa end-to-end latency giảm57,14% không?

**Đáp án:** **Không.** Startup, cache, CPU decode, joins/reference calls, network, queueing và output commits cũng ảnh hưởng latency; cần đo thực dưới workload tương ứng.

**Ghi nhớ:** **Đẩy phép kiểm tra xuống nơi lưu trữ dữ liệu là cách giảm dữ liệu cần đọc và chuyển qua các tầng, không phải cách “lọc đi” bản ghi xấu.** Trong **DATA_QUALITY**, pushdown chỉ đúng khi bảo toàn **identity và revision, expected population, mẫu số, NULL/temporal semantics, source completeness, reference authority và error evidence**. Với bộ dữ liệu minh họa, một ngày/tenant cần kiểm chỉ có **3 logical events** từ **14 physical receipts** toàn nguồn: partition pruning giúp mô hình đọc **6 thay vì14**, còn rule vẫn phải phát hiện **1 customer ID thiếu** và tính SUM đúng **290**. Kết hợp **PostgreSQL, Java 17, storage plans, incremental reconciliation, audit và benchmark có oracle** giúp pipeline tăng quy mô mà không đánh đổi độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất hay tính kịp thời.
