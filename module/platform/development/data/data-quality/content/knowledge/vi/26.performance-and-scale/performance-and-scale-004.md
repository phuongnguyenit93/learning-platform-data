# Kết hợp nhiều chỉ số trong cùng một lượt quét

> **Chương:** Hiệu năng và quy mô  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Tính nhiều chỉ số data profiling và chất lượng dữ liệu trong một lượt xử lý logic bằng SQL/PostgreSQL và Java 17; hiểu cách dùng `FILTER`, `CASE`, conditional aggregation và `GROUPING SETS`; giữ đúng grain, mẫu số, phạm vi và trạng thái P/F/U/N/A/MISSING; kiểm ranh giới giữa một lượt tổng hợp logic và số lần đọc vật lý thực tế; đo chi phí CPU/I/O/bộ nhớ, kiểm tính đúng sau dedup/replay và áp dụng cho batch/stream ở quy mô lớn.

## 1. Vì sao cần kết hợp nhiều chỉ số trong cùng một lượt quét?

Trong một pipeline DATA_QUALITY, cùng một tập orders thường phải trả lời hàng loạt câu hỏi:

- Có bao nhiêu sự kiện đã nhận so với **expected logical events**?
- Trường `customer_id` bị SQL NULL, chuỗi trống hoặc chỉ có dấu cách bao nhiêu lần?
- `status` có thuộc miền mã hợp lệ không?
- Với những giao dịch `PAID`, `amount_vnd` có dương đúng quy tắc không?
- Có bao nhiêu sự kiện đến trễ hơn ngưỡng nghiệp vụ?
- Bao nhiêu **logical records có ít nhất một lỗi**, khác với tổng số lần vi phạm của nhiều rule?
- Tổng tiền của các events đã đến và của riêng nhóm `PAID` là bao nhiêu?
- Có bao nhiêu transport deliveries bị lặp? Có source records nào hoàn toàn **không đến**?
- Những kiểm tra nào trả P/F, chưa đủ dữ liệu (U), không áp dụng (N/A), hoặc **không có kết quả thực thi**?

Một cách làm đơn giản là gửi nhiều truy vấn:

```sql
SELECT COUNT(*) FROM dq_perf.orders_canonical;
SELECT COUNT(*) FROM dq_perf.orders_canonical
WHERE customer_id IS NULL;
SELECT COUNT(*) FROM dq_perf.orders_canonical
WHERE BTRIM(customer_id) = '';
SELECT COUNT(*) FROM dq_perf.orders_canonical
WHERE status NOT IN ('PAID','PENDING','CANCELLED','REFUNDED');
-- ... thêm nhiều câu COUNT/SUM/AVG khác
```

Nếu mỗi query phải quét một tập dữ liệu lớn, tổng I/O, CPU, khởi tạo job và snapshot inconsistency có thể tăng. Một cách khác là **đọc từng logical record một lần trong cùng tầng aggregate** và cập nhật nhiều bộ đếm/cộng dồn trên chính bản ghi đó:

```sql
SELECT
    COUNT(*) AS logical_rows,
    COUNT(*) FILTER (WHERE customer_id IS NULL) AS null_customers,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)=''
    ) AS blank_nonnull_customers,
    COUNT(*) FILTER (
        WHERE status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        ) OR status IS NULL
    ) AS invalid_statuses,
    SUM(amount_vnd) AS observed_amount_vnd
FROM dq_perf.orders_canonical;
```

Đây là **một phép tổng hợp logic trên cùng tập rows**. Nhưng không được khẳng định “chỉ có một disk scan” khi chưa xem execution plan: `DISTINCT`, `JOIN`, `GROUPING SETS`, CTE, sort, parallel workers và spill có thể khiến PostgreSQL đọc dữ liệu hoặc trung gian nhiều lần. Mục tiêu là **giảm số lượt truy vấn/đọc dư thừa và dùng cùng một scope nhất quán**, sau đó chứng minh lợi ích bằng `EXPLAIN (ANALYZE, BUFFERS)` và kết quả đối soát.

### 1.1. Một bài toán xuyên suốt

Nguồn `POS_A` của tenant `T1` có batch `B-2026-12-10`, gồm hai partition `p0` và `p1`. Source manifest đã **sealed và verified**, kỳ vọng đúng **12 logical events**:

| Partition | Expected keys |
| --- | --- |
| `p0` | O01–O06 |
| `p1` | O07–O12 |

Raw transport có **12 deliveries** nhưng chỉ **11 logical events** đến: O04 được gửi lại một lần; O12 hoàn toàn không tới. Canonical hiện tại sau khi kiểm duplicate/source revision có 11 logical records.

| Event | Partition | Customer | Amount VND | Status | Delay |
| --- | --- | --- | ---: | --- | ---: |
| O01 | p0 | C01 | 100 | PAID | 3 phút |
| O02 | p0 | C02 | 200 | PAID | 3 phút |
| O03 | p0 | `""` | 150 | PAID | 3 phút |
| O04 | p0 | C04 | 80 | PAID | 3 phút; 2 deliveries |
| O05 | p0 | C05 | -20 | PAID | 3 phút |
| O06 | p0 | C06 | -30 | REFUNDED | 3 phút |
| O07 | p1 | C07 | 70 | CANCELLED | 3 phút |
| O08 | p1 | C08 | 90 | PENDING | 3 phút |
| O09 | p1 | C09 | 50 | PAID | **21 phút** |
| O10 | p1 | SQL NULL | 60 | PENDING | **35 phút** |
| O11 | p1 | C11 | 120 | UNKNOWN_CODE | 3 phút |
| O12 | p1 | **Không đến** | — | — | Chưa có arrival |

**Quy tắc bài tập:**

1. Mọi SALE phải có `customer_id` sử dụng được: không NULL, không rỗng sau khi cắt space thông thường.
2. `status` nằm trong `PAID, PENDING, CANCELLED, REFUNDED`.
3. Quy tắc `PAID_AMOUNT_POSITIVE` chỉ áp dụng nếu status hợp lệ và bằng PAID; với status hợp lệ khác PAID trả N/A; status chưa nhận diện trả U về khả năng áp dụng, **không tự N/A**.
4. Timeliness được tính theo `first_ingested_at - event_at <= 15 phút` trên một canonical logical event; một event chưa đến được báo thiếu nguồn riêng.
5. Source arrival coverage được tính bằng **số logical keys đến / 12 keys expected**, không lấy số raw deliveries.
6. Tổng tiền các events đã đến được dùng để minh họa SUM, **không** tự coi là doanh thu đã được accuracy-verified; điều đó cần nguồn chứng từ độc lập.

### 1.2. Các kết quả phải tái hiện được

| Metric | p0 | p1 | Toàn batch |
| --- | ---: | ---: | ---: |
| Expected logical events | 6 | 6 | 12 |
| Raw deliveries | 7 | 5 | 12 |
| Canonical logical events | 6 | 5 | 11 |
| Missing expected events | 0 | 1 | 1 |
| Duplicate delivery thừa | 1 | 0 | 1 |
| Customer missing (NULL hoặc blank) | 1 | 1 | 2 |
| Invalid status | 0 | 1 | 1 |
| PAID amount FAIL | 1 | 0 | 1 |
| Timeliness FAIL trên arrived | 0 | 2 | 2 |
| Logical events có ≥1 rule FAIL | 2 | 3 | 5 |
| Tổng số lần FAIL của 4 rules | 2 | 4 | 6 |
| Amount của canonical records (VND) | 480 | 390 | 870 |
| Amount nhóm PAID (VND) | 510 | 50 | 560 |

Hai dòng cuối cần kiểm:

\[
100+200+150+80-20-30+70+90+50+60+120=870.
\]

\[
100+200+150+80-20+50=560\quad\text{(chỉ nhóm PAID)}.
\]

Sự khác biệt **5 records có lỗi** và **6 lần vi phạm** là do O10 vừa thiếu customer vừa đến trễ. **Không cộng counts FAIL của từng rule** rồi gọi đó là số bản ghi lỗi duy nhất.

### 1.3. Mục tiêu hiệu năng không được đánh đổi độ đúng

Tăng tốc mà làm mất O12 (vì không có row), nhân đôi O04 (vì retry), chuyển U thành PASS hoặc dùng mẫu số 12 deliveries thay vì 12 expected logical events là **sai về chất lượng dữ liệu**. Đầu tiên xác định:

```text
business grain
source / tenant / batch / partition scope
expected manifest and seal status
source revision / canonicalization policy
rule versions / applicability / business as-of
snapshot / watermark / report cutoff
metric numerator, denominator and unit
evidence state and consumer exposure
```

Sau đó mới tối ưu số lượt đọc, thời gian và bộ nhớ.

## 2. Kết hợp chỉ số là vấn đề thiết kế phép đo trước khi viết SQL

### 2.1. Phân biệt ba mẫu số thường gặp

| Mẫu số | Khi dùng | Giá trị mẫu |
| --- | --- | ---: |
| Expected logical events | Source completeness/timeliness theo manifest. | 12 |
| Arrived canonical logical events | Required field, validity, profiling trên records đã nhận. | 11 |
| Applicable rule instances | Ví dụ `PAID_AMOUNT_POSITIVE` chỉ trên PAID hợp lệ. | 6 |

Ví dụ:

\[
\mathrm{source\_arrival\_coverage}=\frac{11}{12}\approx91{,}67\%.
\]

\[
\mathrm{customer\_required\_pass\_rate}
=\frac{9}{11}\approx81{,}82\%.
\]

\[
\mathrm{paid\_amount\_pass\_rate}
=\frac{5}{6}\approx83{,}33\%.
\]

Không dùng số 11 làm mẫu số cho source arrival coverage, hoặc 12 làm mẫu số cho PAID amount validity. Nếu applicable denominator bằng 0 thì tỷ lệ phải là `NOT_ESTIMABLE`/NULL kèm count, không tự 100% hoặc 0%.

### 2.2. Tách “chưa thể đánh giá” và “không áp dụng”

Trong fixture, `PAID_AMOUNT_POSITIVE`:

- PASS: O01,O02,O03,O04,O09 → **5**.
- FAIL: O05 → **1**.
- Verified N/A: O06 REFUNDED, O07 CANCELLED, O08 và O10 PENDING → **4**.
- U (status UNKNOWN_CODE nên chưa xác định applicability đúng theo catalog): O11 → **1**.

Tổng `5+1+4+1=11` canonical records. Tỷ lệ đạt là `5/6` trên **6 applicable**, không phải `5/11`. Status validity FAIL của O11 vẫn đếm riêng; không biến status không hợp lệ thành miễn trừ amount rule.

### 2.3. Không đánh nhầm measurement outage thành data FAIL

Một rule worker timeout khi xử lý partition p1 có thể không tạo result nào. Nếu aggregate chỉ đọc actual result rows thì `COUNT(FAIL)=0`, dù **expected rule instances không được đánh giá**. Hệ vận hành cần:

1. Danh mục expected rule instances do rule catalog/scope tạo trước.
2. Số actual quyết định đáng tin có `rule_id/version,source revision,input snapshot,evaluated_at`.
3. LEFT JOIN expected → actual để đếm `MISSING_RESULT`, stale hoặc timeout.
4. Phân loại execution/collection health **riêng** với P/F/U/N/A.
5. Publish gate hoặc SLO dựa vào evidence coverage, không chỉ tỷ lệ P/F trên received results.

Một lượt quét data content không thể “tự nhìn thấy” một partition **không có trong input**. Muốn tổng hợp đầy đủ cần hợp nhất với expected manifest/window inventory, dù nguồn đó được đọc ở một tầng riêng.

### 2.4. Điều kiện chung giúp các chỉ số đối chiếu được

Nếu metric A đọc snapshot S12 lúc 10:00, metric B đọc S13 sau correction lúc 10:01, một dashboard gộp A và B có thể tự mâu thuẫn. Một aggregate statement trên một snapshot PostgreSQL giúp nhất quán hơn, nhưng chỉ trong phạm vi MVCC của statement; không chứng minh external source manifest, registry, warehouse consumer đều cùng thời điểm. Phải **pin external inputs** hoặc có as-of version/manifest joins.

### 2.5. Chiều chất lượng nào không suy ra từ chỉ số tổng hợp đơn giản?

- **Accuracy** không được chứng minh chỉ từ format/amount positivity; cần independent truth và reconciliation.
- **Referential consistency** cần reference snapshot đúng as-of và readiness, không chỉ NOT NULL.
- **Uniqueness** của business events khác với duplicate transport deliveries; phải định nghĩa stable key/version.
- **Timeliness** cần event time, first arrival, deadline và expected missing population, không chỉ job duration.
- **Drift/anomaly** có thể được phát hiện từ distributions, nhưng không tự là data defect.
- **P/F/U/N/A/M** cần context/rule applicability; một boolean `valid` không thay được.

## 3. Cách tư duy “một lượt duyệt, nhiều accumulator”

### 3.1. Từ K truy vấn sang K trạng thái cộng dồn

Giả sử có `N` canonical records và `K` metrics:

```text
Naive repeated scan:
  for metric in metrics:
      scan N rows
      compute metric

Combined row processing:
  for row in canonical input:
      compute shared normalized fields once
      compute rule outcomes
      update K aggregate states
```

Mô hình thứ hai có thể giảm chi phí đọc lại `N` rows, nhưng CPU đánh giá từng metric vẫn tồn tại, gần `O(N×K)` khi các rule độc lập. Không tuyên bố `O(N)` hoàn toàn không phụ thuộc `K`. Với nhiều grouping levels, states, joins, distinct sets và regex nặng, bottleneck có thể chuyển từ I/O sang CPU hoặc memory.

### 3.2. Các phép aggregate cơ bản

| Phép | Ý nghĩa | Trạng thái duy trì |
| --- | --- | --- |
| `COUNT(*)` | Số rows trong scope. | Counter. |
| `COUNT(*) FILTER (WHERE predicate)` | Đếm theo điều kiện. | Counter per predicate. |
| `SUM(value) FILTER (...)` | Tổng theo subset. | Sum, currency/overflow policy. |
| `MIN/MAX` | Cực trị. | Current min/max. |
| `AVG(value)` | Trung bình. | Sum + count (không average-of-averages). |
| `BOOL_OR/BOOL_AND` | Có ít nhất một/đều đạt. | Boolean state, chú ý NULL. |
| `COUNT(DISTINCT key)` | Cardinality chính xác. | Hash/sort set hoặc equivalent, có thể tốn bộ nhớ. |
| `GROUPING SETS` | Tạo nhiều grain kết quả. | Aggregate states cho nhiều groups. |
| `approximate distinct` | Cardinality ước lượng. | Sketch, không thay exact control. |

### 3.3. Dùng cùng biểu thức chuẩn hóa

```sql
WITH normalized AS (
    SELECT
        tenant_id, source_system, batch_id, partition_key,
        event_id, amount_vnd, status, event_at, ingested_at,
        NULLIF(BTRIM(customer_id), '') AS normalized_customer
    FROM dq_perf.orders_canonical
)
SELECT
    COUNT(*) AS logical_rows,
    COUNT(*) FILTER (
        WHERE normalized_customer IS NULL
    ) AS missing_customer_rows,
    COUNT(*) FILTER (
        WHERE status = 'PAID'
    ) AS paid_rows,
    SUM(amount_vnd) FILTER (
        WHERE status = 'PAID'
    ) AS paid_amount_vnd
FROM normalized;
```

`NULLIF(BTRIM(...),'')` thống nhất cách hiểu blank trong cùng phép xử lý. Tuy nhiên **normalized_customer NULL** không phân biệt SQL NULL gốc và non-null blank; nếu cần data profiling, giữ cả `customer_id IS NULL` và `BTRIM(customer_id)=''` theo nhóm. `BTRIM` mặc định xử lý space thường; để xử lý Unicode/zero-width cần normalization policy có version và conformance tests SQL/Java.

### 3.4. Bẫy SQL ba giá trị khi viết predicate

Trong SQL:

```sql
customer_id = ''      -- UNKNOWN when customer_id IS NULL
status NOT IN (...)   -- UNKNOWN when status IS NULL
SUM(CASE WHEN cond THEN 1 END) -- may return NULL
```

Đối với condition muốn bắt NULL, phải kiểm `IS NULL` rõ:

```sql
COUNT(*) FILTER (
    WHERE customer_id IS NULL
       OR BTRIM(customer_id)=''
) AS missing_customer_count
```

`COUNT(*) FILTER` trả 0 khi không có rows thỏa, còn `SUM(...)` có thể trả NULL nếu không có input values khác NULL. Chọn `COALESCE` sau khi xác nhận trạng thái empty group đúng nghĩa; **không** biến “không có expected data” thành “quality pass=0” mà thiếu denominator.

### 3.5. Một lượt aggregate logic không bắt buộc một mức dữ liệu duy nhất

Thường cần **hai tầng**:

1. Xác định canonical logical event (dedup, source version/conflict guard).
2. Tổng hợp đồng thời nhiều rule/metric trên canonical rows.

Tầng (1) có thể cần sort/hash/scan, tầng (2) có aggregate. Đây vẫn là **một lượt xử lý metrics đồng nhất**, không phải cam kết một `Seq Scan` duy nhất. Đối với expected manifest, required rule catalog và reference readiness, đọc inputs độc lập là cần thiết để có đúng population.

## 4. PostgreSQL: thiết kế lược đồ có raw, expected và canonical

Phần này dùng **PostgreSQL** và schema `dq_perf` dành riêng cho thực hành. Dữ liệu đều là synthetic; không chạy các INSERT trên dữ liệu thực. SQL của toàn bài giả định đọc trong một snapshot phù hợp, source manifest đã được xác minh và rule policy `dq-rules-v1` như mục 1.

### 4.1. Bảng expected logical keys độc lập với raw

```sql
CREATE SCHEMA IF NOT EXISTS dq_perf;

CREATE TABLE dq_perf.expected_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    partition_key text NOT NULL,
    event_id text NOT NULL,
    source_manifest_id text NOT NULL,
    manifest_verified boolean NOT NULL,
    due_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, batch_id, event_id
    )
);
```

Khóa đúng grain giúp:

- Tính expected count kể cả khi partition hoàn toàn không đến.
- Phân biệt cùng `event_id` nhưng thuộc tenant/source khác.
- Truy ngược source manifest/keyspace, due time, mức độ tin cậy.
- Phát hiện **unexpected keys** trong raw bằng anti-join chiều ngược.

Trong production, một manifest có thể chỉ công bố count hoặc sequence ranges chứ không liệt kê mọi key. Khi đó cần mô hình riêng cho count-level completeness; **không tự sinh event IDs giả để làm phép đối soát row-level**.

### 4.2. Raw deliveries không phải canonical business events

```sql
CREATE TABLE dq_perf.raw_deliveries (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    partition_key text NOT NULL,
    delivery_id text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    event_type text NOT NULL,
    customer_id text,
    status text,
    amount_vnd numeric(20,0),
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, batch_id, delivery_id
    )
);

CREATE INDEX raw_logical_key_idx
ON dq_perf.raw_deliveries (
    tenant_id, source_system, batch_id,
    event_id, source_revision DESC, ingested_at
);
```

Lưu `delivery_id` cho phép quan sát at-least-once retries. Nếu D04 và D12 thuộc cùng logical event O04, cùng payload/source revision, raw audit vẫn phải giữ cả hai; canonical hiện tại chỉ chọn một authoritative event. **Không xóa raw delivery lịch sử** chỉ để tránh double count.

### 4.3. View canonical cho bài tập

```sql
CREATE VIEW dq_perf.orders_canonical AS
SELECT DISTINCT ON (
    tenant_id, source_system, batch_id, event_id
)
    tenant_id, source_system, batch_id,
    partition_key, delivery_id, event_id,
    source_revision, event_type, customer_id,
    status, amount_vnd, event_at, ingested_at,
    payload_hash
FROM dq_perf.raw_deliveries
ORDER BY
    tenant_id, source_system, batch_id, event_id,
    source_revision DESC,
    ingested_at ASC,
    delivery_id ASC;
```

View trên là **mô hình huấn luyện có dữ liệu dễ kiểm**; nó không bảo đảm an toàn cho source corrections/concurrent CDC. Với cùng `event_id,source_revision` mà payload hashes khác, **phải phát hiện và quarantine conflict** trước khi tin view. Với revision tăng, chọn latest authoritative revision dựa trên source sequence/cutoff và tính toán thay thế/bù trừ, không chỉ `DISTINCT ON` rồi tự động cộng SUM như event mới.

### 4.4. Kiểm conflict cùng revision trước aggregate

```sql
SELECT
    tenant_id, source_system, batch_id,
    event_id, source_revision,
    COUNT(*) AS transport_deliveries,
    COUNT(DISTINCT payload_hash) AS payload_variants
FROM dq_perf.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
GROUP BY
    tenant_id, source_system, batch_id,
    event_id, source_revision
HAVING COUNT(DISTINCT payload_hash) > 1;
```

Kết quả fixture kỳ vọng **0 hàng**. Query chỉ kiểm số biến thể hash đã được lưu; production cần hash từ canonical payload bytes có kiểm chứng, schema/canonicalization policy và source revision contract. Nếu có conflict, không chọn “hàng đến trước” thành truth khi chưa điều tra.

### 4.5. Ràng buộc domain có ý nghĩa hơn một kiểu dữ liệu

`amount_vnd numeric(20,0)` cho phép giá trị âm: REFUNDED có thể mang amount âm hợp lệ, nhưng `PAID` của bài phải dương. `customer_id text` có thể chứa chuỗi trống, và `status text` có thể parse thành công dù ngoài domain. DQ rule áp **business contract có điều kiện**, không thể thay bằng kiểm cú pháp định dạng.

## 5. Nạp dữ liệu mẫu có thể tái hiện chính xác

### 5.1. Manifest kỳ vọng 12 keys, chia hai partition

```sql
INSERT INTO dq_perf.expected_events (
    tenant_id,source_system,batch_id,partition_key,
    event_id,source_manifest_id,manifest_verified,due_at
)
SELECT
    'T1','POS_A','B-2026-12-10',
    CASE WHEN n <= 6 THEN 'p0' ELSE 'p1' END,
    'O' || LPAD(n::text,2,'0'),
    'MANIFEST-2026-12-10-S1',true,
    '2026-12-10 09:00:00+07'::timestamptz
FROM generate_series(1,12) AS g(n);
```

Manifest đã verified trong fixture, due time 09:00; tất cả arrivals trong ví dụ đều có `ingested_at` trước 09:00. **O12** không có raw delivery. Vì manifest đã chốt, O12 là **confirmed missing source** tại cutoff sau 09:00; nếu manifest còn provisional, không được kết luận ngay.

### 5.2. Nạp 11 distinct raw logical events

```sql
WITH orders(
    event_number, customer_id, amount_vnd,
    status, lag_minutes
) AS (
    VALUES
      ( 1,'C01'::text, 100::numeric,'PAID'::text,3),
      ( 2,'C02'::text, 200::numeric,'PAID'::text,3),
      ( 3,''::text,    150::numeric,'PAID'::text,3),
      ( 4,'C04'::text,  80::numeric,'PAID'::text,3),
      ( 5,'C05'::text, -20::numeric,'PAID'::text,3),
      ( 6,'C06'::text, -30::numeric,'REFUNDED'::text,3),
      ( 7,'C07'::text,  70::numeric,'CANCELLED'::text,3),
      ( 8,'C08'::text,  90::numeric,'PENDING'::text,3),
      ( 9,'C09'::text,  50::numeric,'PAID'::text,21),
      (10,NULL::text,   60::numeric,'PENDING'::text,35),
      (11,'C11'::text, 120::numeric,'UNKNOWN_CODE'::text,3)
)
INSERT INTO dq_perf.raw_deliveries (
    tenant_id,source_system,batch_id,partition_key,
    delivery_id,event_id,source_revision,event_type,
    customer_id,status,amount_vnd,event_at,
    ingested_at,payload_hash
)
SELECT
    'T1','POS_A','B-2026-12-10',
    CASE WHEN event_number <= 6 THEN 'p0' ELSE 'p1' END,
    'D' || LPAD(event_number::text,2,'0'),
    'O' || LPAD(event_number::text,2,'0'),
    1,'SALE',
    customer_id,status,amount_vnd,
    '2026-12-10 08:00:00+07'::timestamptz
       + event_number * INTERVAL '1 minute',
    '2026-12-10 08:00:00+07'::timestamptz
       + event_number * INTERVAL '1 minute'
       + lag_minutes * INTERVAL '1 minute',
    'fixture-hash-O' || LPAD(event_number::text,2,'0')
FROM orders;
```

`fixture-hash-Oxx` là **nhãn giả**, không phải hash mật mã thực. Dữ liệu luyện tập cho phép xác định O04 retry giống nhau; với dữ liệu thật phải verify payload bytes/provenance.

### 5.3. Nạp delivery D12 lặp O04

```sql
INSERT INTO dq_perf.raw_deliveries (
    tenant_id,source_system,batch_id,partition_key,
    delivery_id,event_id,source_revision,event_type,
    customer_id,status,amount_vnd,event_at,
    ingested_at,payload_hash
)
SELECT
    tenant_id,source_system,batch_id,partition_key,
    'D12',event_id,source_revision,event_type,
    customer_id,status,amount_vnd,event_at,
    '2026-12-10 08:45:00+07'::timestamptz,
    payload_hash
FROM dq_perf.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
  AND delivery_id='D04';
```

Nó là **transport replay** của cùng O04, không phải một SALE mới. `orders_canonical` chọn bản D04 có `ingested_at` sớm hơn, nên lateness của O04 vẫn **3 phút**, không biến thành 41 phút vì D12 đến muộn. Nếu business contract đo last delivery freshness thì đó là một SLI **khác**, phải đổi tên và denominator.

### 5.4. Kiểm đếm đầu vào trước khi so metrics

```sql
SELECT
    COUNT(*) AS raw_deliveries,
    COUNT(DISTINCT (
        tenant_id,source_system,batch_id,event_id
    )) AS raw_distinct_logical_events
FROM dq_perf.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10';
```

Kỳ vọng: **12 raw deliveries, 11 distinct logical events**. Tuy nhiên `COUNT(DISTINCT (...))` trong bảng raw có thể tiêu tốn hash/sort memory và scan; ở production cần chiến lược canonicalization tốt và provenance. Không áp “distinct transport IDs” để suy uniqueness của business events.

### 5.5. Kiểm canonical event set hai chiều

```sql
-- Expected but not arrived.
SELECT
    e.partition_key,e.event_id
FROM dq_perf.expected_events AS e
LEFT JOIN dq_perf.orders_canonical AS c
  ON c.tenant_id=e.tenant_id
 AND c.source_system=e.source_system
 AND c.batch_id=e.batch_id
 AND c.event_id=e.event_id
WHERE e.tenant_id='T1'
  AND e.source_system='POS_A'
  AND e.batch_id='B-2026-12-10'
  AND e.manifest_verified
  AND c.event_id IS NULL
ORDER BY e.event_id;
```

Kết quả là **O12/p1**. Chiều ngược:

```sql
-- Arrived but not listed in the manifest.
SELECT
    c.partition_key,c.event_id
FROM dq_perf.orders_canonical AS c
WHERE c.tenant_id='T1'
  AND c.source_system='POS_A'
  AND c.batch_id='B-2026-12-10'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_perf.expected_events AS e
      WHERE e.tenant_id=c.tenant_id
        AND e.source_system=c.source_system
        AND e.batch_id=c.batch_id
        AND e.event_id=c.event_id
  );
```

Kết quả fixture **0 hàng**. Trong production, phát hiện unexpected event có thể do manifest sai, late arrival, cross-batch event hoặc invalid injection; **không xóa mặc định**. Nếu canonical row có partition khác manifest dù key giống, cần check partition/source window consistency riêng.

### 5.6. Cách tổ chức thực hành không làm hỏng fixture

Các INSERT trong mục 5 dành cho **một lần nạp trên schema trống**. Nếu chạy hai lần, primary key sẽ báo trùng; đó là hành vi tốt, không có nghĩa được bỏ `ON CONFLICT DO NOTHING` để che dữ liệu khác. Để so hiệu năng, dùng snapshots/dữ liệu đã seed cố định và report cutoff như nhau; không chạy nhiều phiên bản benchmark trên các source rows đã thay đổi mà kết luận query nào nhanh hơn.

## 6. PostgreSQL: xác định rule flags một lần rồi tổng hợp đồng thời

### 6.1. Tầng đánh giá: chuẩn hóa các điều kiện chung

Thay vì viết lại `BTRIM(customer_id)` và membership list ở nhiều query, ta tạo một CTE với các flags theo canonical record:

```sql
WITH evaluated AS (
    SELECT
        c.tenant_id,c.source_system,c.batch_id,
        c.partition_key,c.event_id,
        c.customer_id,c.status,c.amount_vnd,
        c.event_at,c.ingested_at,
        (c.customer_id IS NULL) AS customer_sql_null,
        (
            c.customer_id IS NOT NULL
            AND BTRIM(c.customer_id)=''
        ) AS customer_blank_nonnull,
        (
            c.customer_id IS NULL
            OR BTRIM(c.customer_id)=''
        ) AS customer_required_fail,
        (
            c.status IS NULL
            OR c.status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            )
        ) AS status_validity_fail,
        CASE
          WHEN c.status IS NULL
            OR c.status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            )
            THEN 'U'
          WHEN c.status<>'PAID' THEN 'N'
          WHEN c.amount_vnd>0 THEN 'P'
          ELSE 'F'
        END AS paid_amount_outcome,
        (
            c.ingested_at > c.event_at
                           + INTERVAL '15 minutes'
        ) AS timeliness_fail,
        EXTRACT(
            EPOCH FROM (c.ingested_at-c.event_at)
        ) / 60.0 AS arrival_lag_minutes
    FROM dq_perf.orders_canonical AS c
    WHERE c.tenant_id='T1'
      AND c.source_system='POS_A'
      AND c.batch_id='B-2026-12-10'
)
SELECT *
FROM evaluated
ORDER BY partition_key,event_id;
```

Tầng này còn **chưa aggregate**: nó giúp kiểm từng record và phân biệt lỗi rule. Trong thực hành, dữ liệu ở `evaluated` là logical canonical rows **một bản per event**, không phải raw deliveries.

### 6.2. Chú ý amount NULL và timeliness timestamps không hợp lệ

`amount_vnd > 0` trả UNKNOWN nếu amount NULL. CASE hiện tại rơi vào FAIL (ELSE) đối với PAID amount NULL; đó là chính sách **required positive amount** trong ví dụ. Với production cần tách `MISSING_AMOUNT` khỏi `NON_POSITIVE_AMOUNT` nếu báo nguyên nhân. `event_at` và `ingested_at` được DDL đặt NOT NULL, nhưng duration âm do clock skew/late corrections có thể xuất hiện; nó **không** được làm “timeliness PASS” chỉ vì `-10 <= 15`. Nên thêm phép kiểm timestamp integrity và đánh U/INVALID_MEASUREMENT riêng trước khi phát hành metric.

### 6.3. Các flags dùng chung phải có contract phiên bản hóa

Để tránh cùng tên metric nhưng kết quả thay đổi âm thầm, lưu:

```yaml
metric_definition_version: "dq-perf-metrics-v1"
rule_set_version: "dq-rules-v1"
grain: "tenant,source,batch,event_id"
customer_blank_policy: "SQL NULL or BTRIM(value) = empty"
status_domain: ["PAID","PENDING","CANCELLED","REFUNDED"]
positive_amount_applicability: "valid PAID only"
timeliness_threshold_minutes: 15
timeliness_basis: "first_ingested_at minus event_at"
manifest_policy: "sealed verified expected logical keys"
denominators:
  source_arrival: "expected logical keys"
  row_rules: "canonical arrived logical events"
  paid_amount_rate: "P+F applicable rule instances"
```

Nếu sau này quy tắc cho PAID amount=0 hợp lệ hoặc bổ sung mã status, phải đổi definition/rule version và đánh giá ảnh hưởng tới trend. Không “tối ưu” bằng cách sửa predicate trong code mà giữ nguyên contract công bố.

## 7. PostgreSQL: cùng một tầng aggregate tính hơn mười chỉ số

### 7.1. View đánh giá rule theo grain một logical event

Tạo một view nhằm giảm lặp biểu thức trong các truy vấn huấn luyện:

```sql
CREATE VIEW dq_perf.order_rule_evaluations AS
SELECT
    c.tenant_id, c.source_system, c.batch_id,
    c.partition_key, c.event_id,
    c.customer_id, c.status, c.amount_vnd,
    c.event_at, c.ingested_at,
    (c.customer_id IS NULL)
        AS customer_sql_null,
    (
        c.customer_id IS NOT NULL
        AND BTRIM(c.customer_id)=''
    ) AS customer_blank_nonnull,
    (
        c.customer_id IS NULL
        OR BTRIM(c.customer_id)=''
    ) AS customer_required_fail,
    (
        c.status IS NULL
        OR c.status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        )
    ) AS status_validity_fail,
    CASE
      WHEN c.status IS NULL
        OR c.status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        ) THEN 'U'
      WHEN c.status <> 'PAID'
        THEN 'N'
      WHEN c.amount_vnd > 0
        THEN 'P'
      ELSE 'F'
    END AS paid_amount_outcome,
    (
        c.ingested_at >
            c.event_at + INTERVAL '15 minutes'
    ) AS timeliness_fail,
    EXTRACT(
        EPOCH FROM (c.ingested_at-c.event_at)
    ) / 60.0 AS arrival_lag_minutes
FROM dq_perf.orders_canonical AS c;
```

View không lưu sẵn data; PostgreSQL có thể mở rộng view vào query. **Không nhầm view là đảm bảo tái sử dụng một lần tính predicate giữa nhiều statements**. Nếu cần snapshot shared giữa nhiều jobs thì dùng materialization/metric ledger có version, refresh policy và đúng watermark.

### 7.2. Tính tất cả row metrics theo partition trong một SELECT

```sql
SELECT
    partition_key,
    COUNT(*) AS canonical_rows,
    COUNT(*) FILTER (
        WHERE customer_sql_null
    ) AS customer_sql_null_rows,
    COUNT(*) FILTER (
        WHERE customer_blank_nonnull
    ) AS customer_blank_nonnull_rows,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS customer_required_fail_rows,
    COUNT(*) FILTER (
        WHERE NOT customer_required_fail
    ) AS customer_required_pass_rows,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS status_invalid_rows,
    COUNT(*) FILTER (
        WHERE NOT status_validity_fail
    ) AS status_valid_rows,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='P'
    ) AS paid_amount_pass,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='F'
    ) AS paid_amount_fail,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='N'
    ) AS paid_amount_na,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='U'
    ) AS paid_amount_unknown,
    COUNT(*) FILTER (
        WHERE timeliness_fail
    ) AS late_arrived,
    COUNT(*) FILTER (
        WHERE NOT timeliness_fail
    ) AS on_time_arrived,
    COUNT(*) FILTER (
        WHERE customer_required_fail
           OR status_validity_fail
           OR paid_amount_outcome='F'
           OR timeliness_fail
    ) AS rows_with_at_least_one_fail,
    SUM(
        customer_required_fail::integer
      + status_validity_fail::integer
      + (paid_amount_outcome='F')::integer
      + timeliness_fail::integer
    ) AS rule_fail_instances,
    SUM(amount_vnd) AS observed_amount_vnd,
    SUM(amount_vnd) FILTER (
        WHERE status='PAID'
    ) AS paid_amount_vnd,
    ROUND(AVG(arrival_lag_minutes),2)
        AS avg_lag_minutes,
    MAX(arrival_lag_minutes) AS max_lag_minutes
FROM dq_perf.order_rule_evaluations
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
GROUP BY partition_key
ORDER BY partition_key;
```

Truy vấn trả một hàng cho p0, một hàng cho p1; các bộ đếm và tổng được tính trên **cùng input canonical đã chuẩn hóa**, tránh đọc lại bảng cho từng metric. `rule_fail_instances` chỉ cộng các kiểm FAIL của bốn rule trong contract; không tính U/N/A như FAIL, và không tính delivery lặp là “một rule FAIL”.

### 7.3. Kết quả dự kiến và kiểm bằng số học

| Metric | p0 | p1 |
| --- | ---: | ---: |
| Canonical rows | 6 | 5 |
| Customer SQL NULL | 0 | 1 |
| Customer blank non-NULL | 1 | 0 |
| Customer required FAIL | 1 | 1 |
| Customer required PASS | 5 | 4 |
| Status invalid / valid | 0 / 6 | 1 / 4 |
| PAID amount P / F / N / U | 4 / 1 / 1 / 0 | 1 / 0 / 3 / 1 |
| Late / on-time arrived | 0 / 6 | 2 / 3 |
| Rows with ≥1 FAIL | 2 | 3 |
| Total rule FAIL instances | 2 | 4 |
| Observed amount VND | 480 | 390 |
| PAID amount VND | 510 | 50 |
| Average first-arrival lag (phút) | 3.00 | 13.00 |
| Maximum first-arrival lag (phút) | 3 | 35 |

Giải thích `p1 rule_fail_instances=4`: O09 đến trễ, O10 vừa thiếu customer vừa đến trễ, O11 invalid status → tổng 1+2+1=4 lần FAIL trên ba logical records.

Kiểm mean lag: `p1 = (3+3+21+35+3)/5 = 65/5 = 13`; toàn batch `(6×3+65)/11 = 83/11 ≈ 7,5455 phút`. Không lấy trung bình không trọng số của 3 phút (p0) và 13 phút (p1) làm batch mean: `(3+13)/2=8` là sai vì nhóm có kích cỡ khác nhau.

### 7.4. Tính tỷ lệ bằng đúng denominator trong cùng aggregate

```sql
WITH metrics AS (
    SELECT
        COUNT(*) AS arrived,
        COUNT(*) FILTER (
            WHERE NOT customer_required_fail
        ) AS customer_pass,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='P'
        ) AS paid_pass,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='F'
        ) AS paid_fail,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='U'
        ) AS paid_unknown,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='N'
        ) AS paid_na,
        COUNT(*) FILTER (
            WHERE NOT timeliness_fail
        ) AS on_time
    FROM dq_perf.order_rule_evaluations
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
)
SELECT
    arrived, customer_pass,
    ROUND(
        customer_pass::numeric
        / NULLIF(arrived,0),4
    ) AS customer_pass_share,
    paid_pass, paid_fail, paid_na, paid_unknown,
    ROUND(
        paid_pass::numeric
        / NULLIF(paid_pass+paid_fail,0),4
    ) AS paid_amount_pass_share_on_applicable,
    on_time,
    ROUND(
        on_time::numeric
        / NULLIF(arrived,0),4
    ) AS on_time_share_among_arrived
FROM metrics;
```

Kết quả: `customer=9/11≈0,8182`; `PAID amount=5/6≈0,8333`; `on_time_arrived=9/11≈0,8182`. **Chưa tính O12** vào tỷ lệ on-time trong câu này; muốn end-to-end punctuality trên expected scope phải dùng `9/12=0,75` và external manifest đã verified.

### 7.5. Vì sao dùng `FILTER` thay nhiều câu lệnh `WHERE`?

`COUNT(*) FILTER (WHERE p)` cho phép các counters thuộc cùng nhóm scope, còn `WHERE p` ở ngoài SELECT sẽ **loại toàn bộ rows trước khi tính các metrics khác**. Ví dụ:

```sql
-- Wrong for an all-record quality dashboard:
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS null_customers
FROM dq_perf.orders_canonical
WHERE status='PAID';
```

Câu này đo đúng **trong riêng nhóm PAID**, nhưng không được đặt nhãn `total_rows_for_all_statuses`. Với nhiều predicates khác nhau, đưa điều kiện dùng chung (source/tenant/batch/snapshot) vào `WHERE`, điều kiện riêng từng metric vào `FILTER` hoặc `CASE`.

### 7.6. `COUNT(*) FILTER` và `SUM(CASE...)` không luôn giống nhau

```sql
SELECT
    COUNT(*) FILTER (
        WHERE status='PAID'
    ) AS paid_count,
    SUM(
        CASE WHEN status='PAID' THEN 1 ELSE 0 END
    ) AS paid_count_via_case
FROM dq_perf.orders_canonical;
```

Trên input có rows, hai giá trị thường bằng nhau. Trên input rỗng, `COUNT(*)` trả 0 còn `SUM(...)` trả NULL; nếu muốn 0 hãy `COALESCE(SUM(...),0)`. Cần ghi rõ **empty population** so với **no known applicable population**: phép đếm 0 không tự có nghĩa “100% đạt”.

### 7.7. `COUNT(*)` không trả lời bao nhiêu keys nguồn bị thiếu

Canonical hiện có 11 rows, nhưng điều đó chỉ chứng minh 11 **đã nhận**, không biết expected bao nhiêu. Một truy vấn thuần:

```sql
SELECT COUNT(*) FROM dq_perf.orders_canonical
WHERE batch_id='B-2026-12-10';
```

không thể nhìn thấy O12. Phải join `expected_events` và xác minh manifest, hoặc dùng expected count contract. Việc kết hợp metrics không nên đánh đổi **tính đầy đủ của population**.

## 8. PostgreSQL: một bảng metrics theo partition **và** toàn batch

### 8.1. `GROUPING SETS` thay cho nhiều truy vấn tổng hợp gần giống nhau

```sql
SELECT
    CASE
      WHEN GROUPING(partition_key)=1 THEN 'ALL_PARTITIONS'
      ELSE partition_key
    END AS partition_level,
    GROUPING(partition_key) AS is_batch_total,
    COUNT(*) AS arrived_logical_events,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS customer_missing,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS status_invalid,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='F'
    ) AS paid_amount_fail,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='U'
    ) AS paid_amount_unknown,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='N'
    ) AS paid_amount_na,
    COUNT(*) FILTER (
        WHERE timeliness_fail
    ) AS late_arrived,
    COUNT(*) FILTER (
        WHERE customer_required_fail
           OR status_validity_fail
           OR paid_amount_outcome='F'
           OR timeliness_fail
    ) AS distinct_bad_logical_rows,
    SUM(amount_vnd) AS observed_amount_vnd,
    SUM(amount_vnd) FILTER (
        WHERE status='PAID'
    ) AS paid_amount_vnd
FROM dq_perf.order_rule_evaluations
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
GROUP BY GROUPING SETS (
    (partition_key),
    ()
)
ORDER BY is_batch_total,partition_level;
```

Kết quả:

| Level | Arrived | Missing cust | Invalid status | PAID fail | PAID U | PAID N/A | Late | Bad rows | Amount |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| p0 | 6 | 1 | 0 | 1 | 0 | 1 | 0 | 2 | 480 |
| p1 | 5 | 1 | 1 | 0 | 1 | 3 | 2 | 3 | 390 |
| ALL_PARTITIONS | 11 | 2 | 1 | 1 | 1 | 4 | 2 | 5 | 870 |

`GROUPING(partition_key)=1` phân biệt **grand total** với một nhóm có `partition_key IS NULL` thật. View hiện có `partition_key NOT NULL` từ raw DDL, nhưng pattern này quan trọng khi dùng bảng nullable. Với GROUPING SETS nhiều levels, PostgreSQL có thể dùng `MixedAggregate`/`HashAggregate`/sort và memory lớn hơn; cần đo thực tế.

### 8.2. Không tính trung bình từ các nhóm mà quên trọng số

Ví dụ hai partitions có `p0: AVG lag=3,count=6`; `p1: AVG lag=13,count=5`. Muốn batch mean:

\[
\bar{x}_{batch}=\frac{6\times3+5\times13}{6+5}
=\frac{83}{11}\approx7{,}5455.
\]

Với streaming accumulator, hãy gộp **SUM(lag) và COUNT(lag)** rồi chia ở cuối, không gộp các `AVG` bằng cách cộng/trừ thẳng. Tương tự, để hợp nhất ratios giữa partitions dùng **tử số và mẫu số**, không lấy mean các percentages nhóm.

### 8.3. Distinct ở nhiều grain khác nhau

Đừng dùng `GROUPING SETS` cộng những gì không cộng được:

- `COUNT(*)` của các partition không giao nhau → có thể cộng.
- `SUM(amount)` của cùng currency và events không giao nhau → có thể cộng.
- `COUNT(DISTINCT customer_id)` trên mỗi partition → **không thể cộng** nếu một customer xuất hiện ở nhiều partitions.
- `p95(lag)` của mỗi partition → **không thể lấy `AVG(p95)`** để ra p95 toàn batch.
- Đếm distinct source events → chỉ cộng giữa partitions nếu key/partition contract đảm bảo disjoint sets.

Khi dùng approximate sketches, có thể merge sketches **nếu thuật toán/hyperparameters tương thích**, nhưng sai số vẫn phải công bố và không dùng approximation thay exact uniqueness gate.

### 8.4. Giảm số nhóm lưu trong bộ nhớ

Với `tenant,source,batch,partition,status,region,customer_id`, cardinality các tổ hợp có thể rất cao. Ví dụ 100 tenants × 100 sources × 24 giờ × 200 partitions × 5 statuses tạo rất nhiều groups. Hãy:

- Chỉ group theo grain thực sự cần cho dashboard.
- Tổng hợp theo bounded partition/window rồi merge additive states.
- Tách **high-cardinality drill-down** khỏi low-cardinality metrics.
- Tránh đưa `event_id,customer_id,payload_hash,trace_id` vào GROUP BY của dashboard quy mô lớn.
- Giữ exact source/record key ledger có truy cập hạn chế để điều tra, không đưa raw IDs vào time-series labels.

### 8.5. Chọn kiểu xuất metrics giúp audit

Thay vì chỉ `metric_value=81.82`, kết quả:

```json
{
  "metric_id": "dq.customer_required_pass_share",
  "definition_version": "dq-perf-metrics-v1",
  "rule_version": "dq-rules-v1",
  "scope": {
    "tenant": "T1",
    "source": "POS_A",
    "batch": "B-2026-12-10",
    "partition": "ALL_PARTITIONS"
  },
  "as_of_cutoff": "2026-12-10T10:00:00+07:00",
  "numerator": 9,
  "denominator": 11,
  "value": 0.8181818182,
  "unit": "ratio",
  "expected_source_records": 12,
  "observed_canonical_records": 11,
  "source_manifest_verified": true,
  "evaluation_state": "COMPLETE_FOR_ARRIVED_SCOPE",
  "evidence_ref": "restricted-dq-perf-run1",
  "metric_revision": 1
}
```

`COMPLETE_FOR_ARRIVED_SCOPE` không nói source đã hoàn toàn đủ; O12 vẫn thiếu. Metric payload phải thể hiện riêng arrival coverage và expected controls. `evidence_ref` là locator tổng hợp minh họa, không phải đã có artifact ngoài fixture.

## 9. Kết hợp chỉ số nguồn và chỉ số row bằng manifest-driven aggregation

### 9.1. Khi nào phải lấy expected manifest làm tập gốc?

Muốn vừa biết **12 expected**, vừa tính các lỗi trên **11 arrived**, hãy bắt đầu từ `expected_events` rồi `LEFT JOIN` canonical. Nhờ đó O12 không mất khỏi population:

```mermaid
flowchart LR
    E["Expected manifest: 12 logical keys"] --> J["LEFT JOIN canonical by source logical key"]
    R["Raw deliveries: 12 receipts"] --> D["Canonicalize / revision guard: 11 keys"]
    D --> J
    J --> F["Per-key flags: arrived / missing / DQ rules"]
    F --> A["Single grouped aggregation"]
    A --> P["p0 metrics"]
    A --> Q["p1 metrics"]
    A --> T["Batch total"]
    A --> H["Evidence + denominator + cutoff"]
```

**Manifest-driven one-pass** nghĩa một lượt cộng dồn trên **tập joined keys sau khi nguồn và bản canonical đã được chuẩn bị**. Không đồng nghĩa một lần đọc vật lý tất cả bảng: expected manifest, raw deliveries/canonicalization và joins đều có chi phí.

### 9.2. Query kết hợp manifest, row quality và timeliness

```sql
WITH expected_scoped AS (
    SELECT
        tenant_id,source_system,batch_id,
        partition_key,event_id
    FROM dq_perf.expected_events
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
      AND manifest_verified
),
joined AS (
    SELECT
        e.partition_key,
        e.event_id AS expected_event_id,
        v.event_id AS arrived_event_id,
        v.amount_vnd,
        v.status,
        v.customer_required_fail,
        v.status_validity_fail,
        v.paid_amount_outcome,
        v.timeliness_fail,
        v.arrival_lag_minutes
    FROM expected_scoped AS e
    LEFT JOIN dq_perf.order_rule_evaluations AS v
      ON v.tenant_id=e.tenant_id
     AND v.source_system=e.source_system
     AND v.batch_id=e.batch_id
     AND v.event_id=e.event_id
),
aggregated AS (
    SELECT
        CASE
          WHEN GROUPING(partition_key)=1
            THEN 'ALL_PARTITIONS'
          ELSE partition_key
        END AS scope_partition,
        GROUPING(partition_key) AS total_level,
        COUNT(*) AS expected_logical_events,
        COUNT(arrived_event_id) AS arrived_logical_events,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NULL
        ) AS missing_source_events,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND customer_required_fail
        ) AS customer_required_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND status_validity_fail
        ) AS status_validity_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='P'
        ) AS paid_amount_pass,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='F'
        ) AS paid_amount_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='N'
        ) AS paid_amount_na,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='U'
        ) AS paid_amount_unknown,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND NOT timeliness_fail
        ) AS arrived_on_time,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND timeliness_fail
        ) AS arrived_late,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND (
                  customer_required_fail
                  OR status_validity_fail
                  OR paid_amount_outcome='F'
                  OR timeliness_fail
              )
        ) AS bad_logical_rows,
        SUM(amount_vnd) AS observed_amount_vnd,
        SUM(amount_vnd) FILTER (
            WHERE status='PAID'
        ) AS paid_amount_vnd,
        SUM(arrival_lag_minutes) AS lag_minutes_sum,
        COUNT(arrival_lag_minutes) AS lag_samples
    FROM joined
    GROUP BY GROUPING SETS (
        (partition_key),
        ()
    )
)
SELECT
    scope_partition,total_level,
    expected_logical_events,arrived_logical_events,
    missing_source_events,customer_required_fail,
    status_validity_fail,paid_amount_pass,
    paid_amount_fail,paid_amount_na,
    paid_amount_unknown,arrived_on_time,
    arrived_late,bad_logical_rows,
    observed_amount_vnd,paid_amount_vnd,
    ROUND(
        arrived_logical_events::numeric
        / NULLIF(expected_logical_events,0),4
    ) AS arrival_coverage,
    ROUND(
        arrived_on_time::numeric
        / NULLIF(expected_logical_events,0),4
    ) AS on_time_over_expected,
    ROUND(
        paid_amount_pass::numeric
        / NULLIF(paid_amount_pass+paid_amount_fail,0),4
    ) AS paid_amount_pass_share,
    ROUND(
        lag_minutes_sum
        / NULLIF(lag_samples,0),2
    ) AS mean_arrival_lag_minutes
FROM aggregated
ORDER BY total_level,scope_partition;
```

Expected trên toàn batch:

```text
scope                p0        p1        ALL
expected              6         6         12
arrived               6         5         11
missing_source        0         1          1
customer_fail         1         1          2
status_fail           0         1          1
paid_P                4         1          5
paid_F                1         0          1
paid_N                1         3          4
paid_U                0         1          1
on_time_arrived       6         3          9
late_arrived          0         2          2
bad_logical_rows      2         3          5
amount_vnd          480       390        870
paid_amount_vnd     510        50        560
arrival_coverage 1.0000    0.8333     0.9167
on_time_expected  1.0000    0.5000     0.7500
mean_lag_minutes   3.00     13.00       7.55
```

Lưu ý `on_time_over_expected=9/12=75%` khác `on_time_among_arrived=9/11≈81,82%`. Đây là hai SLIs: một chỉ kiểm tốc độ các arrivals đã tồn tại; một tính cả **sự kiện hoàn toàn thiếu** là không đến đúng hạn (với manifest đã chốt và deadline hợp lệ).

### 9.3. Hai bước an toàn bắt buộc trước phép JOIN

1. **Canonical event phải duy nhất theo join key.** Nếu còn raw duplicates, mỗi expected key có thể join nhiều rows, khiến `COUNT(*)` của manifest bị nhân thành 13, mất ý nghĩa expected.
2. **Phân loại source unexpected và partition mismatch.** Truy vấn LEFT JOIN manifest sẽ **không nhìn thấy** raw events ngoài manifest; cần query anti-join chiều ngược và kiểm canonical partition vs expected partition.

```sql
SELECT
    e.event_id,
    e.partition_key AS expected_partition,
    c.partition_key AS arrived_partition
FROM dq_perf.expected_events AS e
JOIN dq_perf.orders_canonical AS c
  ON c.tenant_id=e.tenant_id
 AND c.source_system=e.source_system
 AND c.batch_id=e.batch_id
 AND c.event_id=e.event_id
WHERE e.tenant_id='T1'
  AND e.source_system='POS_A'
  AND e.batch_id='B-2026-12-10'
  AND c.partition_key IS DISTINCT FROM e.partition_key;
```

Fixture trả 0 hàng. Nếu có mismatch, không mặc định cộng source event vào partition mà raw tự khai; phải kiểm source window/manifest/version và phân loại consistency.

### 9.4. Khi source manifest chỉ có số đếm, không có keys

Có thể lấy expected count từ bảng manifest per partition:

```text
(source,tenant,batch,partition,expected_count,sealed,verified)
```

Sau đó join với `COUNT(DISTINCT logical_key)` của canonical theo partition, nhưng:

- `expected_count - observed_count` không chứng minh đúng **những keys nào** thiếu.
- Nếu observed có một key bất ngờ và thiếu một key expected, counts có thể bằng nhau nhưng **set sai**.
- Nếu source manifest chưa chốt, missing count chỉ là provisional.
- Muốn row-level correction/replay phải tìm authoritative key inventory hoặc sequence evidence.

Trong mô hình count-only, metric có thể đánh `COVERAGE_COUNT_MATCHED` chứ không `ALL_EXPECTED_KEYS_MATCHED` nếu không có key-level proof.

### 9.5. Vì sao `COALESCE(SUM(amount),0)` cần điều kiện?

Với p1 canonical=5, có amount values, `SUM=390` là chính xác trong fixture. Với một expected partition không có arrival, `SUM(amount)` trả NULL. Nếu ép 0, có thể khiến người dùng tưởng revenue thực bằng 0, trong khi **chưa đủ dữ liệu**. Một payload đúng phải gồm:

```text
observed_amount_sum = null or 0 with explicit observed_count
expected_count > 0
source_arrival_state = MISSING_OR_INCOMPLETE
financial_truth_reconciliation = UNKNOWN
```

Chỉ khi business source có **verified zero-volume manifest** và contract cho phép zero revenue mới được nói total chính thức là 0.

## 10. Đo chi phí thực: số lần đọc, CPU, RAM và thời gian

### 10.1. Mô hình chi phí đơn giản

Giả sử đọc `N` rows, kích thước trung bình `W` bytes/row, có `K` phép kiểm và `G` grouping keys:

```text
Repeated scans:
  row fetch / decompression cost ~ K * N * W
  plus K query startup/planning/execution costs

Combined aggregate:
  row fetch / decompression cost ~ N * W
  predicate CPU cost ~ N * K
  aggregate-state cost ~ G * number_of_metrics
  plus sorting/hash/dedup/joins/materialization costs
```

Đây là **mô hình khái niệm**, không phải định luật tổng quát. Trong columnar engines, nhiều truy vấn có thể chỉ đọc ít cột; trong PostgreSQL buffer cache, lần quét sau có thể đọc từ memory; với parallel workers và engine optimizer, hai lựa chọn có performance khác kỳ vọng. Phải benchmark trên đúng workload và plan.

### 10.2. Đặt baseline đo được

Thử một batch snapshot cố định với:

1. **Baseline:** các query COUNT/SUM riêng, cùng predicate/snapshot.
2. **Combined:** các `FILTER`/`GROUPING SETS` cùng scope.
3. **Manifest-driven:** LEFT JOIN expected + canonical + grouped metrics.
4. **Precomputed canonical:** nếu dedup nguồn tốn nhiều thời gian, so bảng current/materialized snapshot có version.

Để so công bằng, giữ workload, database statistics, cache regime và concurrency. Không so một query trên dataset 100 rows với query khác trên 10 triệu rows rồi kết luận về SQL syntax.

### 10.3. Dùng `EXPLAIN (ANALYZE, BUFFERS)`

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT
    partition_key,
    COUNT(*) AS n,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS missing_customer,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS invalid_status,
    SUM(amount_vnd) AS observed_amount
FROM dq_perf.order_rule_evaluations
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
GROUP BY partition_key;
```

Quan sát `Execution Time`, actual rows, `Buffers: shared hit/read`, `temp read/written`, sort/hash memory và parallel workers. Với dữ liệu fixture rất nhỏ, execution time có thể bị chi phối bởi startup/measurement noise; **không dùng vài millisecond đó làm kết luận cho billion-row scale**.

### 10.4. Những node execution plan nên đọc

| Node hoặc tín hiệu | Diễn giải có điều kiện |
| --- | --- |
| `Seq Scan` | Có thể hiệu quả với phạm vi lớn; không tự là “query chậm”. |
| `Index Scan/Index Only Scan` | Có lợi khi filter đủ chọn lọc; index-only còn phụ thuộc visibility map. |
| `HashAggregate/GroupAggregate` | Mô hình grouping khác nhau, có chi phí CPU/memory/sort. |
| `Sort/Unique` | Có thể phát sinh từ `DISTINCT ON`/dedup. |
| `Hash Join/Merge Join/Nested Loop` | Chi phí manifest/canonical/reference joins; chú ý cardinality estimates. |
| `Materialize/CTE Scan` | Có thể tái sử dụng hoặc tạo chi phí lưu trung gian. |
| `Buffers shared read/hit` | Phân biệt đọc storage và cache, không là toàn bộ I/O. |
| `temp read/written` | Dấu hiệu spill hoặc large intermediate state. |
| `Parallel Seq Scan/Gather` | Có thể tận dụng CPU nhưng tăng overhead và thay plan. |

Một SQL statement có **một SELECT aggregate** vẫn có thể chứa `Seq Scan raw`, `Sort`, `Unique` rồi `Hash Join` expected và `HashAggregate`. Hãy báo **số lượt xử lý logic và execution plan thật** thay vì quảng cáo “1 pass physical” không có chứng cứ.

### 10.5. Tránh benchmark sai vì cache và kế hoạch khác nhau

Thứ tự chạy baseline/combined có thể làm query thứ hai hưởng cache nóng. Cách thí nghiệm:

- Warm-up hai phương án nếu muốn đo warm-cache, hoặc báo cold-cache và warm-cache riêng theo chính sách môi trường.
- Lặp đủ nhiều lần, đổi thứ tự, ghi median/p95 và độ phân tán.
- Kiểm kết quả **đúng tuyệt đối** cùng metrics scope trước khi so thời gian.
- Đọc `BUFFERS` và rows scanned, không chỉ wall-clock.
- Ghi DB version, hardware, active concurrency, table sizes, planner settings và indexes.
- Không chạy `EXPLAIN ANALYZE` với writes không được kiểm soát trên production; ví dụ bài chỉ SELECT.
- Xem chi phí của **data snapshot/dedup và materialization refresh**, không loại chúng khỏi tổng cost.

### 10.6. CTE `MATERIALIZED`: chia sẻ tính toán hay rào cản tối ưu hóa?

Trong PostgreSQL hiện đại, CTE có thể được inlined khi phù hợp. `MATERIALIZED` có thể hữu ích khi một phép tiền xử lý đắt được nhiều nhánh dùng lại, nhưng cũng có thể ngăn predicate pushdown và tạo temp spill:

```sql
WITH expensive_input AS MATERIALIZED (
    SELECT *
    FROM dq_perf.order_rule_evaluations
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
)
SELECT
    COUNT(*) AS rows_read,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS missing_customer,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS invalid_status
FROM expensive_input;
```

Đây là cú pháp minh họa, **không khuyến nghị thêm MATERIALIZED mọi lúc**. Với một reference, planner có thể tối ưu tốt hơn nếu không materialize. Khi cần chia sẻ nhiều metric reports qua nhiều jobs, cân nhắc **bảng snapshot có version hoặc incremental aggregate** với lineage/refresh protocol thay vì kỳ vọng một CTE được dùng chung qua statements độc lập.

### 10.7. Chỉ số throughput và chi phí tính trên dữ liệu đã verified

Một benchmark vận hành nên có:

```text
input_canonical_rows_per_second
expected_logical_keys_per_second
cpu_seconds_per_million_records
read_bytes_per_million_records
temporary_spill_bytes
peak_group_state_memory
metric_snapshot_publish_latency
source_to_metric_as_of_lag
percent_expected_rules_accounted
metric_correctness_reconciliation_rate
```

Nếu throughput tăng 5× nhưng expected rule coverage giảm từ 100% xuống 90%, đó **không** là tối ưu chất lượng thành công. Báo riêng unknown/missing results và gates, không dùng speed để hợp thức hóa thiếu dữ liệu.

## 11. Java 17: bộ cộng dồn nhiều chỉ số trong một lượt duyệt canonical records

Đoạn mã sau chỉ dùng **Java 17 chuẩn**, không phụ thuộc thư viện ngoài. Nó nhận manifest đã verified, rồi duyệt **11 canonical logical events đúng một lần** và cập nhật nhiều metrics song song theo partition/toàn batch. Mô hình không xử lý raw delivery D12 trực tiếp: dedup/revision guard là **bước tiền xử lý có bằng chứng**, tránh tính D12 thành một sale mới.

### 11.1. Chiến lược triển khai

```text
verified expected manifest:
  seed expected counts per partition + ALL

canonical input stream:
  for each unique logical event:
      verify source/partition/key against manifest
      classify customer/status/amount/timeliness
      update partition metrics
      update global metrics

end at verified batch cutoff:
  missing = expected - arrived
  divide by correct denominators
  compare totals with independent SQL/manifest evidence
```

Mỗi `Metrics.add(record)` cập nhật nhiều counters, nhưng vẫn tiêu tốn CPU cho mỗi predicate; bộ nhớ metric states gần `O(partitions × metrics)`. Bộ **Set expected keys/seen keys** trong demo chiếm `O(expected records)`; ở quy mô lớn, key inventory và exact dedup cần external state/partitioned indexes hoặc signed sequence/manifest controls.

### 11.2. Chương trình Java 17 có assertions cho toàn bộ fixture

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public final class SinglePassDqProfiler {

    record Key(
        String tenant, String source,
        String batch, String eventId
    ) {}

    record Event(
        Key key,
        String partition,
        String customerId,
        String status,
        BigDecimal amountVnd,
        Instant eventAt,
        Instant firstIngestedAt
    ) {}

    // This fixture treats only ordinary ASCII space as
    // removable whitespace, matching default SQL BTRIM.
    static boolean missingCustomer(String value) {
        if (value == null) return true;
        for (int i=0; i<value.length(); i++) {
            if (value.charAt(i) != ' ') return false;
        }
        return true;
    }

    static boolean validStatus(String status) {
        return "PAID".equals(status)
            || "PENDING".equals(status)
            || "CANCELLED".equals(status)
            || "REFUNDED".equals(status);
    }

    static final class Metrics {
        long expected;
        long arrived;
        long customerNull;
        long customerBlankNonNull;
        long customerFail;
        long statusFail;
        long amountP;
        long amountF;
        long amountN;
        long amountU;
        long onTime;
        long late;
        long badRows;
        long failInstances;
        long lagSecondsSum;
        long maxLagSeconds;
        BigDecimal observedAmount = BigDecimal.ZERO;
        BigDecimal paidAmount = BigDecimal.ZERO;

        void expectedKey() {
            expected++;
        }

        void add(Event e) {
            if (e.eventAt() == null
                || e.firstIngestedAt() == null) {
                throw new IllegalArgumentException(
                    "Missing event/ingest timestamp"
                );
            }
            Duration lag = Duration.between(
                e.eventAt(),e.firstIngestedAt()
            );
            if (lag.isNegative()) {
                throw new IllegalArgumentException(
                    "Negative duration; check clocks and evidence"
                );
            }

            boolean customerMissing =
                missingCustomer(e.customerId());
            boolean statusInvalid =
                !validStatus(e.status());
            boolean amountFailed = false;
            boolean delayed =
                lag.compareTo(Duration.ofMinutes(15)) > 0;

            arrived++;
            if (e.customerId() == null) {
                customerNull++;
            } else if (customerMissing) {
                customerBlankNonNull++;
            }
            if (customerMissing) customerFail++;
            if (statusInvalid) statusFail++;

            if (statusInvalid) {
                amountU++;
            } else if (!"PAID".equals(e.status())) {
                amountN++;
            } else if (e.amountVnd() != null
                && e.amountVnd().signum() > 0) {
                amountP++;
            } else {
                amountF++;
                amountFailed = true;
            }

            if (delayed) late++;
            else onTime++;

            long failures =
                (customerMissing ? 1 : 0)
              + (statusInvalid ? 1 : 0)
              + (amountFailed ? 1 : 0)
              + (delayed ? 1 : 0);
            failInstances += failures;
            if (failures > 0) badRows++;

            // Fixture timestamps are whole seconds.
            // Production can preserve nanos or choose a
            // documented metric-precision policy.
            long lagSeconds = lag.getSeconds();
            lagSecondsSum = Math.addExact(
                lagSecondsSum, lagSeconds
            );
            maxLagSeconds = Math.max(
                maxLagSeconds, lagSeconds
            );

            if (e.amountVnd() != null) {
                observedAmount = observedAmount.add(
                    e.amountVnd()
                );
                if ("PAID".equals(e.status())) {
                    paidAmount = paidAmount.add(
                        e.amountVnd()
                    );
                }
            }
        }

        long missingExpected() {
            return expected-arrived;
        }

        BigDecimal avgLagMinutes() {
            if (arrived == 0) return null;
            return BigDecimal.valueOf(lagSecondsSum)
                .divide(
                    BigDecimal.valueOf(60L*arrived),
                    MathContext.DECIMAL64
                );
        }

        BigDecimal arrivalCoverage() {
            if (expected == 0) return null;
            return BigDecimal.valueOf(arrived)
                .divide(
                    BigDecimal.valueOf(expected),
                    MathContext.DECIMAL64
                );
        }

        BigDecimal onTimeAmongExpected() {
            if (expected == 0) return null;
            return BigDecimal.valueOf(onTime)
                .divide(
                    BigDecimal.valueOf(expected),
                    MathContext.DECIMAL64
                );
        }

        BigDecimal paidAmountPassShare() {
            long applicable = amountP+amountF;
            if (applicable == 0) return null;
            return BigDecimal.valueOf(amountP)
                .divide(
                    BigDecimal.valueOf(applicable),
                    MathContext.DECIMAL64
                );
        }
    }

    static final class Collector {
        private final Set<Key> expectedKeys;
        private final Map<Key,String> expectedPartitions;
        private final Set<Key> seen = new HashSet<>();
        private final Metrics all = new Metrics();
        private final Map<String,Metrics> byPartition =
            new HashMap<>();

        Collector(Map<Key,String> verifiedManifest) {
            if (verifiedManifest == null) {
                throw new IllegalArgumentException(
                    "Expected manifest is required"
                );
            }
            expectedPartitions = Map.copyOf(
                verifiedManifest
            );
            expectedKeys = Set.copyOf(
                expectedPartitions.keySet()
            );

            for (Map.Entry<Key,String> entry
                    : expectedPartitions.entrySet()) {
                String partition = entry.getValue();
                if (partition == null) {
                    throw new IllegalArgumentException(
                        "Missing expected partition"
                    );
                }
                all.expectedKey();
                byPartition
                    .computeIfAbsent(
                        partition, ignored -> new Metrics()
                    ).expectedKey();
            }
        }

        void acceptCanonical(Event e) {
            if (e == null || e.key() == null
                || e.partition() == null) {
                throw new IllegalArgumentException(
                    "Invalid canonical event"
                );
            }
            if (!expectedKeys.contains(e.key())) {
                throw new IllegalArgumentException(
                    "Unexpected event, investigate manifest"
                );
            }
            if (!expectedPartitions
                    .get(e.key()).equals(e.partition())) {
                throw new IllegalArgumentException(
                    "Partition mismatch against manifest"
                );
            }
            if (!seen.add(e.key())) {
                throw new IllegalArgumentException(
                    "Duplicate canonical logical event"
                );
            }
            all.add(e);
            byPartition.get(e.partition()).add(e);
        }

        Metrics all() {
            return all;
        }

        Metrics partition(String id) {
            return byPartition.get(id);
        }
    }

    static void require(
        boolean condition,String message
    ) {
        if (!condition) throw new AssertionError(message);
    }

    static void assertMetric(
        Metrics m,
        long expected,long arrived,long missingCustomer,
        long badRows,long failInstances,
        long statusInvalid,long amountP,long amountF,
        long amountN,long amountU,
        long late,long onTime,
        long amount,long paidAmount
    ) {
        require(m.expected == expected, "Expected count");
        require(m.arrived == arrived, "Arrived count");
        require(m.missingExpected() == expected-arrived,
            "Missing count");
        require(m.customerFail == missingCustomer,
            "Customer count");
        require(m.badRows == badRows, "Bad rows");
        require(m.failInstances == failInstances,
            "Rule failures");
        require(m.statusFail == statusInvalid,
            "Invalid status");
        require(m.amountP == amountP
            && m.amountF == amountF
            && m.amountN == amountN
            && m.amountU == amountU,
            "Amount P/F/N/U");
        require(m.late == late && m.onTime == onTime,
            "Timeliness");
        require(m.observedAmount.compareTo(
            BigDecimal.valueOf(amount)
        ) == 0,"Observed sum");
        require(m.paidAmount.compareTo(
            BigDecimal.valueOf(paidAmount)
        ) == 0,"PAID sum");
    }

    public static void main(String[] args) {
        final String tenant = "T1";
        final String source = "POS_A";
        final String batch = "B-2026-12-10";

        Map<Key,String> manifest = new HashMap<>();
        for (int n=1; n<=12; n++) {
            String eventId = String.format("O%02d",n);
            manifest.put(
                new Key(tenant,source,batch,eventId),
                n<=6 ? "p0" : "p1"
            );
        }

        Collector collector = new Collector(manifest);
        int[] amounts = {
            100,200,150,80,-20,-30,70,90,50,60,120
        };
        String[] statuses = {
            "PAID","PAID","PAID","PAID","PAID",
            "REFUNDED","CANCELLED","PENDING",
            "PAID","PENDING","UNKNOWN_CODE"
        };
        Instant base = OffsetDateTime.parse(
            "2026-12-10T08:00:00+07:00"
        ).toInstant();

        for (int n=1; n<=11; n++) {
            String eventId = String.format("O%02d",n);
            String customer = n==3 ? ""
                : (n==10 ? null
                    : String.format("C%02d",n));
            Instant occurredAt = base.plus(
                Duration.ofMinutes(n)
            );
            int lagMinutes = n==9 ? 21
                : (n==10 ? 35 : 3);
            Instant firstArrival = occurredAt.plus(
                Duration.ofMinutes(lagMinutes)
            );

            collector.acceptCanonical(new Event(
                new Key(tenant,source,batch,eventId),
                n<=6 ? "p0" : "p1",
                customer, statuses[n-1],
                BigDecimal.valueOf(amounts[n-1]),
                occurredAt,firstArrival
            ));
        }

        Metrics p0 = collector.partition("p0");
        Metrics p1 = collector.partition("p1");
        Metrics all = collector.all();

        assertMetric(
            p0,6,6,1,2,2,0,
            4,1,1,0,0,6,480,510
        );
        assertMetric(
            p1,6,5,1,3,4,1,
            1,0,3,1,2,3,390,50
        );
        assertMetric(
            all,12,11,2,5,6,1,
            5,1,4,1,2,9,870,560
        );
        require(
            all.customerNull==1
            && all.customerBlankNonNull==1,
            "NULL and blank distinction"
        );
        require(
            all.lagSecondsSum==83L*60L,
            "83 total arrival lag minutes"
        );
        require(
            all.maxLagSeconds==35L*60L,
            "35 max lag minutes"
        );

        System.out.println(
            "expected=" + all.expected
            + ", arrived=" + all.arrived
            + ", missing=" + all.missingExpected()
            + ", badRows=" + all.badRows
            + ", failInstances=" + all.failInstances
        );
        System.out.println(
            "observedAmount=" + all.observedAmount
            + ", paidAmount=" + all.paidAmount
            + ", arrivalCoverage=" + all.arrivalCoverage()
            + ", onTimeExpected=" + all.onTimeAmongExpected()
            + ", avgLagMinutes=" + all.avgLagMinutes()
        );
    }
}
```

### 11.3. Kết quả dự kiến của chương trình

```text
expected=12, arrived=11, missing=1,
badRows=5, failInstances=6

observedAmount=870
paidAmount=560
arrivalCoverage≈0.9166666667
onTimeExpected=0.75
avgLagMinutes≈7.545454545

p0: expected=6, arrived=6, badRows=2, failInstances=2
p1: expected=6, arrived=5, badRows=3, failInstances=4
```

Mã chỉ in hai dòng từ `main`, còn phần p0/p1 ở trên là các **asserted metrics**. Tất cả monetary sums dùng `BigDecimal`. `MathContext.DECIMAL64` là chính sách hiển thị ratio/average của ví dụ, không thay currency-scale/rounding policy trong hệ tài chính thực.

### 11.4. Vì sao không đặt toàn bộ các rule vào một `boolean isValid`?

Nếu chỉ có một boolean per record, không thể tách:

- O10: thiếu customer **và** late.
- O11: status invalid và amount-rule applicability U, không được xem amount-rule N/A.
- O12: không có event nên không thể gán row-level FAIL/PASS từ canonical stream.
- Reference chưa sẵn: entity-existence U không đồng nghĩa missing customer field FAIL.
- Worker timeout: MISSING_RESULT không phải dữ liệu FAIL.

Mô hình nhiều counters/outcomes giúp giữ **cả tốc độ lẫn khả năng chẩn đoán**. Trong production, dùng rule catalog/version và dynamic metrics states thay vì hardcode tất cả rules, nhưng vẫn cần kiểm cardinality/CPU/memory.

### 11.5. Đoạn code này chưa phải streaming engine

Java demo bỏ qua:

1. Raw delivery D12 đã được canonicalization upstream; nếu gửi duplicate vào `acceptCanonical` nó **reject**, không tự bỏ qua.
2. Source revision n+1 hoặc retraction cần delta/recompute; demo từ chối xử lý như event mới.
3. Manifest đủ keys trong memory; có thể không chịu được tỷ sự kiện.
4. Không đọc actual rule decisions, reference snapshots hoặc worker execution ledger, nên chưa đánh giá được measurement coverage thật.
5. Không xử lý out-of-order lateness/watermark, persisted state, checkpoint, atomic commit và rollback.
6. Không có source payload hash/proof verification, business calendar hay ACL/PII controls.
7. Không có retry-safe writing của metric snapshots và consumer recovery.

Để dùng production, cần thêm adapter đến authoritative data/manifest, phiên bản rules/source, state store và giao thức cập nhật idempotent theo batch/window/revision.

### 11.6. Kiểm nguồn trước khi tối ưu Java

Tối ưu hot loop có thể gây hại nếu thay `BigDecimal` bằng `double` cho tiền, dùng `String.trim()` khác policy SQL `BTRIM` mà không kiểm conformance, dùng `Set.contains(null)` với immutable Set khiến `NullPointerException`, hoặc cộng `lag` âm thành “on time”. Trong production phải có property-based tests so cùng fixture giữa SQL/Java và source truth, kể cả trường hợp NULL, Unicode, clock skew, replay/correction và status unknown.

## 12. Kết hợp metrics trong batch và stream không hoàn toàn giống nhau

### 12.1. Batch: snapshot chốt rồi aggregate

Batch đã sealed/verified cho phép:

```text
expected manifest S1
  -> raw delivery snapshot R1
  -> source revision canonicalization
  -> rule/reference snapshots pinned
  -> combined aggregate
  -> evidence/reconciliation
  -> immutable metric snapshot revision 1
```

Với batch, có thể thực thi nhiều metrics trên cùng canonical dataset rồi publish **một version kết quả** khi completeness/evaluation coverage đạt policy. Nếu một partition thiếu O12, output được ghi là **partial data / incomplete source**, không gọi toàn bộ batch `PASS`. Người dùng vẫn có thể xem số liệu tạm với nhãn `PROVISIONAL` nếu governance cho phép.

### 12.2. Stream: phải quản lý window, watermark và late data

Trong stream, “một lượt quét” thường là cập nhật bộ nhớ trạng thái mỗi khi event đến:

```mermaid
flowchart TD
    A["Event / correction / replay delivery"] --> B["Validate identity and source revision"]
    B --> C{"New logical effect?"}
    C -->|Same event/revision| D["Idempotent: no duplicate aggregate effect"]
    C -->|New authoritative revision| E["Retract old contribution + add new"]
    C -->|Version conflict| F["Quarantine + evidence"]
    E --> G["Windowed metric states"]
    D --> G
    G --> H{"Manifest & watermark finalized?"}
    H -->|No| I["Provisional version"]
    H -->|Yes| J["Verified metric snapshot"]
    J --> K["Late correction -> new revision, keep old audit"]
```

**Watermark không chứng minh expected keys đều đến.** Watermark chỉ là chính sách tiến triển event-time/late arrivals; với completeness cần source manifest/sequence/key inventory độc lập và readiness proof.

### 12.3. Vì sao incremental updates cần retraction?

Giả sử O05 ban đầu có `amount=-20,PAID`, sau correction đúng thành `amount=20,PAID`:

```text
before correction:
  observed amount contribution = -20
  PAID_AMOUNT_POSITIVE = FAIL

after authoritative correction:
  observed amount contribution = +20
  PAID_AMOUNT_POSITIVE = PASS

required delta:
  observed_amount: +40
  paid_amount: +40
  amount_fail_count: -1
  amount_pass_count: +1
  affected_logical_event_count: unchanged
```

Nếu consumer metrics chỉ **add** record mới mà không **retract** contribution cũ, sum sẽ thành `-20+20=0` cho một logical event thay vì current amount 20. Với cùng event ID có revision n+1, cần old-state lookup/compensation và monotonic version guard. Không thể xử lý correction như một source event mới rồi báo uniqueness pass.

### 12.4. Phép gộp nào có thể cập nhật delta?

| Metric | Có cộng/hoàn tác trực tiếp? | Lưu ý |
| --- | --- | --- |
| COUNT / SUM | Có, với signed delta và source key ledger. | Phải bảo đảm một authoritative revision, không overflow. |
| AVG | Có nếu lưu SUM + COUNT. | Không lấy AVG của averages không trọng số. |
| Conditional counts | Có, retract old P/F/U/N/A rồi add new. | Khi rule/reference version đổi, có thể cần full re-evaluation. |
| MIN/MAX | Không luôn có inverse đơn giản. | Nếu xóa current minimum, cần multiset/heap hoặc rebuild. |
| Exact DISTINCT | Cần membership/reference counts. | Một value có thể có nhiều rows, xóa một row chưa giảm distinct. |
| Median/p95 exact | Cần phân bố/order-statistic state hoặc recompute. | Không cộng p95 của partitions. |
| Approximate sketches | Một số merge được, không phải sketch nào hỗ trợ deletion. | Không dùng cho hard exact gate nếu sai số không chấp nhận. |
| Referential accuracy | Phụ thuộc reference snapshot/as-of. | Reference correction có thể làm đổi nhiều quyết định đã lưu. |

**Cập nhật metric đúng sau correction** là vấn đề data consistency/versioning, không chỉ tốc độ.

### 12.5. Chọn window key ổn định

Ví dụ:

```text
(tenant_id, source_system, business_window,
 partition_key, rule_set_version, metric_definition_version)
```

Event-time window khác processing-time window. Nếu event O09 thuộc business window 08:00 nhưng đến 08:30, không tự chuyển nó sang “window 08:30” chỉ vì arrival muộn. Quy tắc late acceptance và retention phải được version hóa để reproducible.

### 12.6. Snapshot state không phải exact-once message delivery

Một metric worker có thể:

1. Xử lý batch B.
2. Ghi metric snapshots.
3. Bị timeout trước ACK.
4. Retry cùng batch.

Nếu lần retry `INSERT` một row mới mà không idempotency, dashboard nhân đôi counts. Dùng **idempotency key** đủ phạm vi:

```text
tenant + source + batch/window + partition/grain
  + metric_definition_version + source_snapshot_version
  + rule/reference snapshot version + revision
```

Ghi metric snapshot và outbox atomically khi có DB, dùng consumer inbox/dedup/compare-and-swap để đạt **exactly-once effect** trong trạng thái nghiệp vụ. Không hứa network exactly-once delivery.

### 12.7. Late source/referential data làm đổi denominator

Trước cutoff: manifest expected 12, arrived 11, O12 missing. Sau khi O12 đến muộn:

```text
arrival_coverage: 11/12 -> 12/12
arrival_late_over_expected:
  remains a historical breach for O12 if arrived after due
row-level rule denominators:
  canonical arrived 11 -> 12 after re-evaluation
published batch metric:
  revision 1 (as-of cutoff) preserved
  revision 2 (after backfill) may replace current view
```

Không sửa ngược lịch sử để biến timeliness FAIL thành PASS. Nếu window chưa sealed, số expected có thể điều chỉnh theo manifest version; đó là **metric restatement** và cần quy tắc kiểm soát thay đổi.

## 13. Tối ưu thêm: filter pushdown, projection và partition pruning

### 13.1. Lọc phạm vi sớm nhưng không làm mất denominator

Đưa điều kiện chung `tenant/source/batch` vào base scan giúp giảm rows phải canonicalize. Tuy nhiên, chỉ lọc `status='PAID'` ngay ở nguồn sẽ làm mất toàn bộ rows để đo status invalid, customer missing và source completeness. Phân biệt:

- **Scope filter:** `tenant_id,source_system,batch_id,source_window`.
- **Metric condition:** `status='PAID'`, `customer_id IS NULL`, lateness.

Pushdown metric condition quá sớm có thể khiến kết quả tổng hợp **đúng trên subset sai**, nguy hiểm hơn chỉ chậm.

### 13.2. Projection: đừng đọc cột không dùng

Một bảng raw chứa payload JSON lớn và các cột PII; metrics chỉ cần `event_id,customer_id,status,amount_vnd,event_at,ingested_at`. Ưu tiên trích **canonical typed columns**/projection để tránh parse lặp JSON blob hàng triệu lần. Nếu doanh nghiệp cần raw evidence, giữ locator/hash ở vùng riêng; không truyền mọi payload vào metric engine hay telemetry.

### 13.3. Index cho access path phổ biến, không “index mọi rule”

Chỉ mục raw `(tenant,source,batch,event_id,source_revision,ingested_at)` trong ví dụ phục vụ truy cập logical/version key. Ở hệ thật cần đo:

- Rows đọc cho mỗi source/window.
- Tỷ lệ query chỉ lấy 1 batch hay quét nhiều ngày.
- Duplicate density, source revision distribution.
- Index storage/write amplification.
- Tiềm năng index-only vs visibility map.

Tạo nhiều indexes riêng cho `customer_id IS NULL`, `status IN (...)`, lateness expression có thể **làm write path chậm** và không giúp khi query scan toàn bộ batch để tính nhiều metrics. Với full-batch aggregation, `Seq Scan` hoặc partition scan có thể tối ưu.

### 13.4. Phân vùng vật lý khác partition nghiệp vụ

`partition_key=p0/p1` của fixture là business partition. Ở production, PostgreSQL có thể partition theo `event_at`/batch day/source tenant; đó là quyết định lưu trữ. Không nhầm:

```text
business partition = expected source scope and quality grouping
physical partition = storage layout and pruning strategy
stream partition = broker lane/order guarantee
```

Một event có thể đến muộn sang ngày ingest khác nhưng vẫn thuộc business window cũ. Dựa physical ingest partition để kết luận completeness/timeliness có thể sai nếu không map qua event-time/manifest.

### 13.5. Predicate theo time range và pruning

Khi bảng được partition theo thời gian, viết điều kiện range rõ:

```sql
SELECT
    COUNT(*) AS observed_events,
    SUM(amount_vnd) AS observed_amount
FROM dq_perf.orders_canonical
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND event_at >= '2026-12-10 08:00:00+07'::timestamptz
  AND event_at <  '2026-12-10 09:00:00+07'::timestamptz;
```

Nếu cần source batch matching, vẫn phải join manifest/batch key; time range **không tự chứng minh** tất cả expected keys thuộc phạm vi. Tránh function trên cột partition key trong `WHERE` khi có thể dùng literal range; ví dụ ép `DATE(event_at)=...` có thể hạn chế pruning/index access tùy thiết kế.

### 13.6. Cardinality lớn và skew làm một nhóm chiếm hết RAM

Một source có 99% events vào một partition trong khi các partition khác nhỏ sẽ gây skew. Nếu mọi metrics đều group theo tenant+source+partition, có thể bị một key lớn làm chậm worker. Cân nhắc:

- Phân chia input lớn thành shards, sau đó merge additive states.
- Hash-based partial aggregates cho counters/sums và global merge đúng.
- Per-partition resource quota và spill-safe aggregation.
- Tách các phép exact distinct/high-cardinality khỏi low-cardinality aggregate.
- Không để một nhóm thiếu evidence mà im lặng; emit `PARTIAL/ERROR` khi tài nguyên cạn.

### 13.7. Tối ưu một cột tính toán đắt dùng chung

Ví dụ parse timestamp, chuẩn hóa customer string, tính `lag_seconds` chỉ một lần per row ở tầng flags, rồi cập nhật các counters. Nhưng đừng cache normalize result nếu version của normalization rule có thể đổi không kèm invalidation. Khi một source correction thay raw value, cached flags cũ cần được invalidate/re-evaluate trên authoritative source snapshot.

### 13.8. Materialized snapshot, incremental table hay query trực tiếp?

| Chiến lược | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- |
| Query trực tiếp vào canonical view | Luôn dùng current data theo statement snapshot. | Lặp sort/dedup khi nhiều dashboards/jobs. |
| Materialized canonical snapshot | Nhiều aggregate tái sử dụng; giảm repeat canonicalization. | Refresh, versioning, staleness và concurrency. |
| Preaggregated metrics per partition | Dashboard nhanh, ít rows. | Corrections/retractions, missing evidence, version skew. |
| Stream state accumulator | Cập nhật sớm, latency thấp. | Watermark/replay/idempotency/late data và memory state. |
| Hybrid batch reconciliation | So stream estimates với authoritative batch. | Tăng vận hành nhưng tăng khả năng phát hiện drift. |

Không chọn chỉ theo “nhanh nhất trong benchmark 1 lần”; cần chi phí vận hành tổng, correctness sau replay, source/consumer SLAs và khả năng audit.

## 14. Kết hợp nhiều phép kiểm nhưng không đánh tráo các trạng thái chất lượng

### 14.1. Sáu chiều DATA_QUALITY ở cùng batch

| Chiều | Metric có thể tính trong một lượt | Điều vẫn cần nguồn độc lập |
| --- | --- | --- |
| Completeness | Blank/null required fields, expected-vs-arrived sau join. | Verified manifest/keyspace và applicability. |
| Validity | Code domain, conditional amount, datatype/range. | Rule version, catalog hiệu lực và business exceptions. |
| Accuracy | Row-to-truth mismatch flags nếu truth joined trước. | Independent truth source đúng as-of và đầy đủ. |
| Consistency | Cross-source mismatches sau pinned joins. | Versioned reference/consumer checkpoints. |
| Uniqueness | Duplicate business key/effect flags sau canonical/ledger. | Grain, revision/CDC semantics, idempotency. |
| Timeliness | Lag per event, late counts, punctuality expected. | Event time, source deadline, manifest và clock health. |

Một grouped query không nên nhận “6 dimensions scored PASS” nếu thiếu truth/reference/evidence. Có thể tính nhiều metrics một lần nhưng **mỗi dimension vẫn có đủ điều kiện áp dụng riêng**.

### 14.2. Accuracy là điều kiện đối chiếu, không chỉ dữ liệu “nhìn hợp lý”

`amount_vnd > 0` cho PAID chỉ chứng minh rule validity của amount theo contract mẫu. Nó **không** chứng minh 100 VND của O01 đúng hóa đơn. Muốn accuracy:

```sql
-- Schematic: independent verified truth is required.
SELECT
    COUNT(*) FILTER (
        WHERE truth_verified
          AND source_amount IS DISTINCT FROM truth_amount
    ) AS confirmed_amount_mismatch,
    COUNT(*) FILTER (
        WHERE NOT truth_verified
    ) AS amount_truth_unknown
FROM verified_joined_orders;
```

Đây là **mẫu truy vấn khái niệm**, bảng `verified_joined_orders` không được tạo bởi fixture vì bài không có authoritative invoice truth. Không được chạy đoạn này như một SQL fixture độc lập hoặc suy total accuracy từ `SUM(amount)=870`.

### 14.3. Referential rule khi reference chưa sẵn

Giả sử customer registry cho p0 đã sealed, cho p1 chưa sealed. Với rule `CUSTOMER_EXISTS`:

- p0: 5 rows có nonblank customer, có thể kiểm existence theo verified snapshot; O03 thiếu required field, không đánh “customer orphan” chỉ từ blank.
- p1: 4 rows có nonblank customer nhưng reference chưa chốt; không JOIN thấy customer **không chứng minh** mã vô hiệu.
- O10 thiếu customer ngay ở raw; required-field FAIL được biết, reference-existence rule không có key hợp lệ để evaluate.

Có thể trả `INSUFFICIENT_DATA/BLOCKED_BY_REQUIRED_FIELD` cho missing ID và `INSUFFICIENT_DATA/REFERENCE_NOT_READY` cho valid-looking IDs khi reference chưa đủ. Nếu chính sách có N/A dựa applicability thật, phải lưu proof; đừng dùng N/A cho mọi lookup thất bại.

### 14.4. Expected rule instances và collection status

Một rule mandatory trên 11 canonical records dự kiến **11 outcomes**. Worker xử lý 9 thành công, 2 timeout:

```text
expected_checks = 11
trusted_results = 9
missing_or_untrusted = 2
P/F/U/N among trusted = separately counted
decision_coverage = 9/11 ≈ 81.82%
```

Nếu chỉ aggregate 9 actual rows, `COUNT(FAIL)=0` không nói gì về hai missing decisions. Bộ metrics chất lượng phải có một **hàng rào kiểm soát chính phép đo**. Trong ví dụ nguồn chính, `order_rule_evaluations` là view tính toán predicates (không phải decision ledger), vì vậy **nó chưa chứng minh evaluator runtime đã tạo trusted results**.

### 14.5. Nhiều chỉ số nhưng không phải mọi metric đều có thể phát hành cùng trạng thái

Một batch có thể:

```text
customer_field_completeness = COMPUTED_ON_11_ARRIVED
source_arrival_completeness = FAIL_1_OF_12_EXPECTED
status_validity = COMPUTED_ON_11_ARRIVED
paid_amount_applicability = P5/F1/N4/U1
reference_accuracy = INSUFFICIENT_DATA
external_billing_accuracy = NOT_MEASURED
consumer_recovery = NOT_EVALUATED
```

Không đặt một nhãn `PASS` cho cả batch chỉ vì computed metrics có giá trị số. Dashboard phải tách **đã tính được metric** khỏi **dữ liệu đạt threshold** và **kết quả được chứng thực**.

## 15. Lưu metric snapshots và phát hành một bộ kết quả nhất quán

### 15.1. Tại sao không ghi mỗi con số lên dashboard?

Giả sử pipeline tính `source_arrival_coverage=0,9167` lúc 10:00, sau đó O12 được backfill lúc 11:00 và dashboard cập nhật thành 1,0. Nếu bỏ mất lần tính trước, nhóm vận hành sẽ không biết batch từng **vi phạm thời hạn** hoặc nguồn từng thiếu dữ liệu. Kết quả cần metadata:

```text
tenant/source/batch/partition/grain
source_manifest_id + verified/sealed state
canonical_source_revision / snapshot_id
rule/reference/metric-definition versions
as_of_cutoff and produced_at
numerator / denominator / unit
quality_outcome and measurement_state
evidence_ref / digest / revision
```

Một số metrics có thể hoàn chỉnh trên arrived scope nhưng vẫn **không đủ source coverage**. Hãy lưu cả trạng thái **phép đo** và **đánh giá chất lượng**.

### 15.2. PostgreSQL: lược đồ snapshot có version

```sql
CREATE TABLE dq_perf.metric_snapshots (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    scope_partition text NOT NULL,
    metric_id text NOT NULL,
    metric_definition_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    rule_set_version text NOT NULL,
    manifest_id text NOT NULL,
    as_of_cutoff timestamptz NOT NULL,
    metric_revision bigint NOT NULL CHECK (
        metric_revision >= 1
    ),
    numerator numeric(24,6),
    denominator numeric(24,6),
    value numeric(24,10),
    unit text NOT NULL,
    measurement_state text NOT NULL CHECK (
        measurement_state IN (
            'COMPLETE','PROVISIONAL',
            'INSUFFICIENT_DATA','ERROR'
        )
    ),
    dq_outcome text NOT NULL CHECK (
        dq_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE','NOT_EVALUATED'
        )
    ),
    evidence_ref text NOT NULL,
    produced_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        scope_partition,metric_id,
        metric_definition_version,source_snapshot_id,
        as_of_cutoff,metric_revision
    ),
    CHECK (
        denominator IS NULL OR denominator >= 0
    )
);
```

Một `dq_outcome` phải đến từ **ngưỡng chất lượng được duyệt**; trong bài chỉ có định nghĩa phép đo, chưa có production thresholds cho mọi metric. Không tự đặt `PASS` chỉ vì query trả số. `measurement_state='COMPLETE'` nghĩa đã thu đủ evidence cho **scope metric**, không đồng nghĩa data product không còn lỗi. `NUMERIC(24,10)` có giới hạn precision/scale; production chọn types phù hợp large counts/financial units.

### 15.3. Một metric record minh họa có cả tử và mẫu

```sql
INSERT INTO dq_perf.metric_snapshots (
    tenant_id,source_system,batch_id,scope_partition,
    metric_id,metric_definition_version,source_snapshot_id,
    rule_set_version,manifest_id,as_of_cutoff,
    metric_revision,numerator,denominator,value,unit,
    measurement_state,dq_outcome,evidence_ref,produced_at
) VALUES (
    'T1','POS_A','B-2026-12-10','ALL_PARTITIONS',
    'source.arrival_coverage','dq-perf-metrics-v1',
    'CANONICAL-S1','dq-rules-v1',
    'MANIFEST-2026-12-10-S1',
    '2026-12-10 10:00+07',
    1,11,12,0.9166666667,'ratio',
    'COMPLETE','FAIL',
    'restricted-manifest-reconciliation-run1',
    '2026-12-10 10:01+07'
);
```

Ở đây `FAIL` minh họa policy **100% expected keys phải đến trước due**; source manifest đã chốt, O12 chưa đến. Nếu business policy cho phép threshold thấp hơn, outcome có thể khác; không sửa metric `11/12` để phù hợp mong muốn. Evidence locator `restricted-*` chỉ là nhãn tổng hợp.

### 15.4. Atomic publish và version của cả bộ chỉ số

Khi một batch xuất 25 metrics, consumer không nên đọc 10 chỉ số revision mới và 15 chỉ số revision cũ rồi kết luận chúng thuộc cùng một snapshot. Có thể tạo **metric run manifest** chứa:

```yaml
metric_run_id: "dq-perf-run1"
source_snapshot: "CANONICAL-S1"
source_manifest: "MANIFEST-2026-12-10-S1"
rule_set: "dq-rules-v1"
metric_definition: "dq-perf-metrics-v1"
as_of_cutoff: "2026-12-10T10:00:00+07:00"
expected_metric_groups: 3
expected_metric_ids_per_group: 25
expected_metric_records: 75
metric_records_written: 75
seal_status: "VERIFIED"
evidence_ref: "restricted-metric-run1"
```

Lúc này `75=3 groups×25 metrics` chỉ là ví dụ minh họa về publication contract; không khẳng định truy vấn SQL ở mục 9 đã xuất chính xác 25 metric IDs. Trong production, expected inventory được tạo từ rule/metric catalog chứ không lấy `COUNT(actual metrics)` làm số expected.

### 15.5. Tránh nửa batch được đánh dấu COMPLETE

Một pattern:

1. Ghi tất cả metric rows với `metric_run_id`, idempotency key và revision phù hợp.
2. Kiểm expected metric inventory, source/manifest evidence và các invariants.
3. Trong một transaction hoặc commit protocol tương đương, chuyển run manifest từ `BUILDING` sang `VERIFIED`/`PUBLISHED`.
4. Consumer chỉ dùng runs có seal/coverage hợp lệ; versions cũ vẫn truy xuất để audit.
5. Phát thông báo qua transactional outbox nếu hệ dùng network.
6. Nếu retry sau commit trước ACK, dedup theo run/revision/metric key; không phát hai effects.

Không dùng “đã INSERT được 70/75 rows” làm thành công toàn bộ run. Nếu business cần partial metrics, công bố **PROVISIONAL** với scope/count đúng, không giả complete.

### 15.6. Những thay đổi làm cần metric revision mới

- O12 tới muộn và arrival coverage đổi 11/12→12/12.
- Source correction O05 amount từ -20 sang 20.
- Reference snapshot đã sealed, rule U được re-evaluate P/F.
- Rule definition đổi status/amount applicability.
- Source manifest được corrigendum với expected keys mới.
- Incident/truth review chứng minh data inaccuracy trước đó không thấy.
- Old metric run thiếu trusted results hoặc evidence hash không khớp.

Giữ `as_of_cutoff` và `produced_at` riêng; correction tại 11:00 có thể tính lại một window business 08:00, nhưng **không tự đổi historical SLA deadline**. Nếu restatement cho cùng cutoff, ghi revision mới cùng reason và giữ revision cũ.

## 16. Kiểm đúng sau tối ưu: invariants, property tests và đối soát

### 16.1. Bất biến tổng số theo canonical grain

Với fixture sau dedup và expected manifest verified:

\[
\begin{aligned}
\mathrm{expected}&=12 \\
\mathrm{arrived}&=11 \\
\mathrm{missing\_source}&=1 \\
\mathrm{raw\_deliveries}&=12 \\
\mathrm{extra\_delivery}&=1.
\end{aligned}
\]

Tuy nhiên `expected=arrived+missing` chỉ hợp lệ khi **không có unexpected keys và join không nhân rows**. Nếu có unexpected keys, phải kiểm set equality hai chiều và báo separate extras; phép cộng raw counts không còn là bằng chứng đủ.

### 16.2. Bất biến phân hoạch trạng thái rule

Trên 11 arrived canonical rows:

```text
customer_pass + customer_fail
  = 9 + 2 = 11

status_valid + status_invalid
  = 10 + 1 = 11

paid_amount_P + F + N + U
  = 5 + 1 + 4 + 1 = 11

timeliness_on_time + late
  = 9 + 2 = 11

bad_logical_rows = 5
rule_fail_instances = 6
bad_logical_rows <= rule_fail_instances
```

Trong hệ thật, có thể có **MISSING_RESULT** nên P/F/U/N không phủ toàn bộ expected instances nếu chỉ đọc actual decisions. Khi đó phải thêm MISSING/STALE collection states vào accounting hoặc giữ riêng expected-vs-actual. Không tuyên bố invariant `P+F+U+N=expected` khi hệ chưa thu đủ trusted outcomes.

### 16.3. Bất biến về amount và source replays

```text
sum(canonical logical amounts) = 870
sum(all raw delivery amounts)    = 950
duplicate D12 amount             = 80

raw amount - canonical amount    = 80
```

Chênh lệch 80 chỉ là **dấu hiệu transport duplication trong fixture**; không được gọi “doanh thu overcount 80” nếu downstream idempotent. Nếu canonical amount bị source correction hoặc raw deliveries có khác payload, phép trừ đơn giản không còn đủ; dùng keyed effect/revision ledger.

### 16.4. Đối chiếu SQL và Java trên cùng input

| Check | PostgreSQL | Java 17 |
| --- | --- | --- |
| Expected | Manifest-driven `COUNT(*)` | `Metrics.expected` |
| Arrived | Canonical JOIN / `COUNT(event_id)` | `Metrics.arrived` |
| Customer NULL/blank | `IS NULL` / `BTRIM=''` | `missingCustomer` (space-only) |
| Status invalid | `NOT IN + IS NULL` | `validStatus` |
| PAID applicability | `CASE P/F/N/U` | P/F/N/U branch |
| Timeliness | Interval compare | `Duration.compareTo` |
| Distinct bad rows | `COUNT FILTER(OR flags)` | `failures > 0` |
| Rule fail instances | Sum boolean casts | Sum four boolean indicators |
| Average lag | `SUM(lag)/COUNT(lag)` | `lagSecondsSum/(60×arrived)` |
| Exact VND sum | `NUMERIC` | `BigDecimal` |

Hãy kiểm với same event-time/ingest/source/version, cùng normalization và round policies. Đừng chỉ so rounded ratios: 0,9167 có thể xuất phát từ một scope khác nhưng tình cờ trùng số. So cả tử/mẫu/record keys và snapshot metadata.

### 16.5. Các property-based tests nên có

**Property 1 — Delivery replay invariance:** thêm D12 giống O04, canonical metrics **không đổi**, raw delivery count tăng 1.

**Property 2 — Partition permutation invariance:** đảo thứ tự đọc 11 canonical records, các COUNT/SUM/kết quả cuối giống nhau; max/avg của cùng set không đổi.

**Property 3 — Metric composition:** gộp additive state của p0/p1 thu đúng global counters/sums. **Không** khẳng định p95/COUNT DISTINCT global bằng tổng subgroup.

**Property 4 — Missing source visibility:** bỏ toàn bộ raw p1, manifest còn p1 expected=6; source missing=6, không biến p1 thành 0 expected.

**Property 5 — Shared failure overlap:** O10 có hai FAIL nên distinct bad rows=5, fail instances=6; nếu cộng từng rule để đếm unique, test phải fail.

**Property 6 — Unknown applicability:** O11 invalid status, PAID amount outcome U; không tự N/A hoặc amount FAIL.

**Property 7 — Correction safety:** revision n+1 thay amount/flags hiện tại, không tăng arrived distinct count; counter deltas và aggregate totals đúng.

**Property 8 — Clock integrity:** ingest trước event-time bất thường phải trigger integrity review, không âm thầm tính PASS.

**Property 9 — Empty denominator:** no applicable PAID → paid_pass_rate NULL/NOT_ESTIMABLE, không 100%.

**Property 10 — Snapshot coherence:** một metric run chỉ được PUBLISHED khi expected records/evidence/versions đầy đủ.

### 16.6. Một query kiểm kết quả số học

```sql
WITH metric AS (
    SELECT
        COUNT(*) AS n,
        COUNT(*) FILTER (
            WHERE customer_required_fail
        ) AS customer_f,
        COUNT(*) FILTER (
            WHERE NOT customer_required_fail
        ) AS customer_p,
        COUNT(*) FILTER (
            WHERE status_validity_fail
        ) AS status_f,
        COUNT(*) FILTER (
            WHERE NOT status_validity_fail
        ) AS status_p,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='P'
        ) AS amount_p,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='F'
        ) AS amount_f,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='N'
        ) AS amount_n,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='U'
        ) AS amount_u,
        COUNT(*) FILTER (
            WHERE timeliness_fail
        ) AS late,
        COUNT(*) FILTER (
            WHERE NOT timeliness_fail
        ) AS on_time
    FROM dq_perf.order_rule_evaluations
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
)
SELECT
    n,
    customer_p+customer_f=n AS customer_partition_ok,
    status_p+status_f=n AS status_partition_ok,
    amount_p+amount_f+amount_n+amount_u=n
        AS paid_rule_partition_ok,
    on_time+late=n AS timeliness_partition_ok
FROM metric;
```

Kỳ vọng `n=11` và bốn booleans **true**. Đây là **necessary arithmetic checks**, không phải proof nội dung từng row đúng business truth. Một bộ rule sai nhưng tự nhất quán số học vẫn có thể pass; cần negative fixtures và independent truth/manifest đối soát.

### 16.7. Kiểm một query tối ưu không bỏ các vấn đề ít gặp

Thêm vào synthetic fixtures:

| Input | Cần kiểm |
| --- | --- |
| `customer_id=''` và SQL NULL | Đếm riêng blank/non-null và SQL NULL; cùng FAIL required. |
| `status=NULL` / unknown code | Invalid status; amount applicability U nếu chưa có contract. |
| PAID amount NULL/0/negative | Fail required-positive, có reason code. |
| REFUNDED amount âm | Không FAIL quy tắc PAID-only; rule REFUNDED có thể riêng. |
| Event ingest sau due nhưng source manifest chốt | Historical timeliness breach, ngay cả sau replay. |
| Duplicated delivery cùng payload | Canonical one logical effect, raw count tăng. |
| Same source revision, different payload hash | Conflict/quarantine, không tùy tiện chọn một. |
| New source revision correction | Update/retract theo source truth; snapshot version mới. |
| Entire expected partition missing | Vẫn có expected group và source missing metric. |
| Reference CDC not ready | U, không tạo orphan FAIL giả. |
| Rule worker timeout | MISSING_RESULT, không đưa 0 FAIL thành PASS. |
| Two tenants with same event_id | Không dedup xuyên tenants. |
| One customer across partitions | DISTINCT(customer) global không bằng sum distinct per partition. |

Những trường hợp phản ví dụ này phải được giữ trong automated regression suite; nếu tối ưu query mà chỉ kiểm output trên “happy path” thì có thể làm giảm chất lượng metric mà không thấy.

## 17. Runbook triển khai và theo dõi nhiều metrics ở quy mô lớn

### 17.1. Bước A — Chốt hợp đồng phép đo trước khi tối ưu

1. Xác định source, tenant, business window/batch, physical partition, grain và key/version.
2. Xác nhận source manifest/keyspace đã sealed/verified, expected count và due times.
3. Liệt kê rule IDs, điều kiện applicability, P/F/U/N/A và MISSING/STALE handling.
4. Ghi metric numerator, denominator, units, thresholds và business exclusions.
5. Xác định external truth/reference snapshot, readiness, as-of và consumer context cần thiết.
6. Chọn `metric_definition_version` và `rule_set_version` để báo kết quả.
7. Chuẩn bị negative fixtures chứng minh các lỗi hay bị che: missing source, duplicate replay, status unknown, null, late và overlap failures.

**Đầu ra:** metric contract versioned có thể được review bởi data owner, không phải code SQL chưa giải thích.

### 17.2. Bước B — Chuẩn bị canonical input an toàn

1. Thu nhận raw deliveries trên đúng tenant/source/batch.
2. Phát hiện cùng logical key/revision nhưng nhiều payload variants.
3. Phân biệt retries và legitimate source corrections, giữ raw audit.
4. Chọn authoritative revision theo policy; không chọn bất kỳ `MIN/MAX` amount để giải quyết conflict.
5. Kiểm canonical current key uniqueness.
6. Join expected manifest hai chiều để phát hiện missing/unexpected/partition mismatch.
7. Xác nhận source/reference/window readiness, không gán PASS khi context chưa đủ.

**Đầu ra:** canonical snapshot có provenance, expected population rõ và không còn duplicate business events.

### 17.3. Bước C — Gom nhiều metrics trên cùng row

1. Tính các trường chuẩn hóa dùng chung: blank flags, status applicability, amount outcome, arrival lag.
2. Dùng `FILTER` cho counts/sums theo điều kiện, `CASE` cho nhiều kết quả loại trừ nhau.
3. Tính **row OR** cho số unique bad logical records và **SUM flags** cho số rule FAIL instances.
4. Dùng `GROUPING SETS` cho scope theo partition/batch nếu mang lại lợi ích so với query riêng.
5. Với expected population, dùng manifest LEFT JOIN canonical; expected groups không được biến mất.
6. Giữ SUM+COUNT để gộp AVG; không trung bình các averages/ratios khác mẫu số.
7. Phát hành cả numerator/denominator, sample counts, U/N/A/M và measurement state.

**Đầu ra:** một metric run snapshot có thể đối soát với independent source controls.

### 17.4. Bước D — Benchmark an toàn

Chạy trên môi trường được phê duyệt với cùng snapshots và quy mô tiêu biểu:

```text
Baseline: separate scans, same snapshot and metrics
Combined: conditional FILTER aggregates
Combined + grouping sets: partition and batch totals
Manifest-driven: expected-vs-arrived one joined aggregate
Optional: precomputed canonical snapshot
```

Ghi `EXPLAIN (ANALYZE, BUFFERS)`, CPU, I/O, temp spill, peak memory, rows processed và accuracy differences. Cần đo ở nhiều kích thước, source skew, concurrency và repeated runs. Không tuyên bố một phương án “nhanh hơn 10×” nếu chưa có số đo từ cùng điều kiện.

### 17.5. Bước E — Đóng gói kết quả và chặn publish nếu cần

1. Kiểm arithmetic invariants và source manifest coverage.
2. Đối soát external truth/reference, actual result inventory và evidence signatures.
3. Kiểm metric run expected groups/metric IDs đầy đủ.
4. Nếu P/F/U/N/A/M không đáp ứng gate, phát `PROVISIONAL/INSUFFICIENT_DATA` hoặc HOLD theo policy, không phát PASS giả.
5. Ghi immutable metric snapshots/revision và run manifest; commit atomically.
6. Phát outbox event và xác nhận dashboard/consumer applied version.
7. Giữ source/metric lineage để có thể replay/restatement sau corrections.

**Đầu ra:** consumers thấy một snapshot cùng phiên bản, không trộn chỉ số từ nhiều revisions.

### 17.6. Bước F — Giám sát chính bộ đo

Các cảnh báo cần có:

- `expected_source_windows_not_accounted` — manifest/partition không được nhận.
- `expected_rule_instances_missing` — evaluator worker hoặc collector không tạo trusted results.
- `metric_run_not_sealed_by_deadline` — partial publication.
- `metric_run_age_seconds` — dashboard stale.
- `canonical_revision_conflicts` — same key/revision payload variants.
- `unexpected_source_keys` — ngoài manifest.
- `metric_reconciliation_mismatches` — SQL/Java/source totals không đồng nhất.
- `aggregate_temp_spill_bytes` / memory pressure — dấu hiệu không mở rộng tốt.
- `worker_retry_duplicate_effects` — idempotency bị thủng.
- `backfill_revision_backlog` — historical corrections chưa tái tính.

**Independent heartbeat/expected windows** rất quan trọng: một bộ đo chết có thể ngừng phát cả lỗi và heartbeat của chính nó. Hãy dùng scheduler/inventory độc lập để phát hiện metric run vắng hẳn.

### 17.7. Bước G — Thực hiện correction và revalidation

Khi O05 được sửa hoặc O12 đến muộn:

1. Không xóa old metric snapshot.
2. Pin corrected source revision/manifest và window.
3. Re-run canonicalization; xác minh conflicts/replay.
4. Apply delta/retract hoặc rebuild metrics với cùng contract version.
5. Kiểm expected and applicable denominators mới, source/history timeliness.
6. Phát `metric_revision+1` với evidence và reason.
7. Consumer applied version/reconciliation; ghi lại lỗi SLA quá khứ.
8. Monitor source/consumer regressions và issue reopen nếu fix không bền.

### 17.8. Bước H — Báo cáo hiệu năng đi kèm chất lượng

Một báo cáo tốt gồm:

```text
Input shape:
  source/tenant/partition/window counts,
  expected source keys, canonical rows, delivery retries

Correctness:
  invariant checks, missing/U/N/A/M states,
  source truth and consumer reconciliation,
  aggregate error budget, metric revisions

Performance:
  rows/sec, CPU, reads, temp spill,
  p50/p95 execution, memory peak,
  concurrency, cache regime, indexes

Operational risk:
  missing metric runs, overdue windows,
  source/reference readiness, replay conflicts,
  root-cause action owners and SLA
```

Không trình bày một tốc độ kỷ lục trong khi job đã bỏ qua rule khó hoặc nguồn không đến. **Chất lượng của phép đo** là điều kiện để tin vào lợi ích tối ưu.

## 18. Anti-pattern và tình huống phản ví dụ

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Chạy K `COUNT(*)` độc lập nhưng không đo hiệu năng. | Có thể đọc lại batch nhiều lần. | Kết hợp conditional aggregates, benchmark cùng input. |
| Tuyên bố `GROUPING SETS` luôn chỉ một disk scan. | Planner có sort/hash/temp/materialization. | Xem actual execution plan/BUFFERS. |
| Đưa `status='PAID'` vào base WHERE cho dashboard tất cả rules. | Bỏ statuses khác và denominator. | Base WHERE theo source scope; per-metric FILTER. |
| Aggregate trực tiếp raw deliveries. | D12 làm nhân business count/amount. | Dedup và source revision guard trước. |
| Xóa delivery D12 khỏi raw để hết trùng. | Mất forensic transport evidence. | Giữ raw, canonical current riêng. |
| Dùng raw COUNT làm expected count. | O12 vắng hẳn không được nhận ra. | Independent verified manifest. |
| Tính on-time chỉ trên arrived rồi nói toàn bộ source đúng hạn. | Missing và late source không vào mẫu. | On-time/expected và on-time/arrived riêng. |
| `status NOT IN (...)` không kiểm NULL. | SQL UNKNOWN làm lọt NULL. | Kết hợp `IS NULL`. |
| Chỉ dùng `BTRIM` mà không ghi Unicode policy. | SQL/Java có thể cho khác kết quả. | Versioned normalization/conformance tests. |
| `SUM(CASE WHEN p THEN 1 END)` trên empty scope. | Trả NULL, khác `COUNT FILTER`. | Quản lý empty population rõ. |
| Chia PASS cho total rows thay applicable. | N/A/U làm tỷ lệ sai. | P/(P+F), báo N/A/U/M riêng. |
| Cho status invalid O11 là PAID amount N/A. | Không đủ proof applicability. | U và status validity FAIL riêng. |
| Gộp 6 rule FAIL thành 6 bad records. | O10 trùng hai lỗi. | OR per row trước khi COUNT. |
| Cộng COUNT DISTINCT(customer) của p0 và p1. | Customer có thể trùng giữa partitions. | Global exact distinct hoặc mergeable sketch có sai số. |
| Lấy mean hai partition means. | Trọng số sample size khác nhau. | Gộp SUM/COUNT rồi chia. |
| Chỉ kiểm `SUM(amount)` mà kết luận accuracy. | Không có independent truth, sai lệch có thể triệt tiêu. | Row-level truth and currency/version reconciliation. |
| Vẽ pass rate 100% từ results worker sống sót. | Rule MISSING/STALE bị che. | Expected rule inventory/collection health. |
| Group theo `event_id/customer_id` lên time-series metrics. | Cardinality/PII leak. | Bounded labels, restricted drill-down ledger. |
| `COALESCE(SUM,0)` cho source hoàn toàn vắng. | Gọi unknown source value bằng 0. | Giữ measurement/source state và denominator. |
| Materialize mọi CTE vì nghĩ sẽ nhanh hơn. | Ngăn pushdown, tăng temp I/O. | Kiểm actual plan và reuse. |
| Index mọi predicate. | Tăng write amplification/storage. | Benchmark access paths theo workload. |
| Chỉ đo query time, bỏ dedup/refresh. | Không biết tổng cost pipeline. | End-to-end cost và source→metric lag. |
| Stream cứ cộng events mới, không retract corrections. | Current metrics sai, amount overcount. | Version-aware delta/compensation/rebuild. |
| Dùng watermark thay expected manifest. | Nguồn không phát gì không có signal. | Source readiness/keyspace độc lập. |
| Snapshot writer retry làm nhân metrics. | Counts gấp đôi dù source không đổi. | Idempotency key/transactional publication. |
| Overwrite old snapshot sau late data. | Che historical SLA breach. | Append metric revision, audit. |
| Dùng approximate DISTINCT cho hard uniqueness gate. | False negatives/uncertainty không được duyệt. | Exact rule trên target subset; sketch chỉ gợi ý. |
| Đặt tất cả metrics là PASS khi query hoàn tất. | Computed ≠ quality meets contract. | Measurement state và DQ outcome riêng. |
| So benchmark trên snapshots khác nhau. | Chênh lệch số liệu lẫn tốc độ vô nghĩa. | Pin input source/rule/reference versions. |

### 18.1. Khi một phép quét có thể làm chậm hơn nhiều query?

Nếu mỗi metric chỉ cần **một cột rất chọn lọc** và storage index/columnar layout tối ưu, một query đọc cả nhiều cột có thể tốn I/O/CPU hơn các phép đo nhỏ có precomputed index. Nếu một số rules dùng regex hoặc join reference cực đắt, ép tất cả vào một query có thể làm mất parallelism và kéo dài critical path. Khi đó:

1. Gom **low-cost additive metrics** thành một pass chung.
2. Tách **expensive semantic/reference checks** thành stage có version và caching phù hợp.
3. Giữ shared snapshot/manifest để các kết quả có thể đối soát.
4. Dùng incremental materialization nếu có nhiều downstream consumers.
5. Benchmark cả throughput/latency/accuracy và resource contention.

**“Cùng một lượt quét” là phương án thiết kế cần đo**, không phải đích tuyệt đối bất kể workload.

### 18.2. Khi metric approximate vẫn hữu ích

Approximate cardinality/quantiles có thể giảm bộ nhớ/chi phí cho profiling hàng tỷ rows, nếu báo:

```text
algorithm and parameters
error/confidence assumptions
sample or sketch merge policy
scope / as-of / version
whether metric is exploratory or hard control
```

Ví dụ dùng sketch để phát hiện *số customer distinct biến động*, sau đó chạy exact check trên partition nghi vấn. Không dùng ước lượng “không thấy duplicate” thay verified uniqueness khi quy tắc bắt buộc.

### 18.3. Khi “một lần đọc” vẫn thiếu nguồn dữ liệu

Một pipeline có raw rows và rule flags nhưng **không có expected manifest, truth source hoặc consumer checkpoint** không thể kết luận completeness/accuracy/end-to-end recovery. Cách xử lý không phải “viết thêm `COUNT(*)`”, mà thiết kế luồng evidence bổ sung và trạng thái `INSUFFICIENT_DATA`. Bài học quan trọng của performance ở DATA_QUALITY là **tối ưu trên population đúng**, không chỉ SQL nhanh.

## 19. Bài thực hành có đáp án

### Bài 1 — Ba mẫu số khác nhau

Manifest kỳ vọng 12 logical events; canonical nhận 11. Trong 11 records, có 6 PAID hợp lệ về applicability, 5 PAID amount PASS.

**Yêu cầu:** tính arrival coverage, customer required PASS rate (9 PASS), và PAID amount pass rate.

**Đáp án:**

```text
source arrival = 11/12 ≈ 91.67%
customer required = 9/11 ≈ 81.82%
PAID amount among applicable = 5/6 ≈ 83.33%
```

Không dùng 12 raw deliveries làm denominator; một duplicate delivery không phải logical event mới. N/A/U không ở mẫu số của PAID amount P/(P+F).

### Bài 2 — Đếm raw, canonical và missing source

Raw có D01..D11 và D12 trùng O04; manifest có O01..O12, raw không có O12.

**Đáp án:** raw deliveries=12, canonical logical events=11, extra delivery=1, expected source records=12, missing expected=1 (O12). `12 raw deliveries=12 expected` **không** chứng minh đủ source, vì một duplicate bù số missing.

### Bài 3 — NULL khác blank

O03 có `customer_id=''`, O10 SQL NULL, chín events còn lại có ID.

**Đáp án:** SQL NULL count=1, blank non-NULL count=1, total required customer FAIL=2, PASS=9. Dùng:

```sql
SELECT
  COUNT(*) FILTER (WHERE customer_id IS NULL) AS sql_null,
  COUNT(*) FILTER (
      WHERE customer_id IS NOT NULL
        AND BTRIM(customer_id)=''
  ) AS blank_nonnull,
  COUNT(*) FILTER (
      WHERE customer_id IS NULL
         OR BTRIM(customer_id)=''
  ) AS missing_customer
FROM dq_perf.orders_canonical
WHERE batch_id='B-2026-12-10';
```

Khi nhiều sources/tenants cùng tên batch, nên bổ sung tenant/source filter như các truy vấn chính của bài.

### Bài 4 — Rule conditional status/amount

Status valid gồm PAID, PENDING, CANCELLED, REFUNDED; O11 có UNKNOWN_CODE. O05 PAID amount -20.

**Đáp án:** status validity P=10,F=1; PAID amount P=5,F=1,N/A=4,U=1. O11 phải U về applicability, không tự N/A; O05 FAIL theo positive amount; O06 REFUNDED -30 không thuộc **PAID-only** rule.

### Bài 5 — Một record trượt hai rules

O10 có SQL NULL customer và arrival lag 35 phút. Các lỗi khác: O03 customer missing, O05 PAID amount negative, O09 late, O11 invalid status.

**Đáp án:** 5 distinct logical bad records, nhưng 6 rule FAIL instances. Đếm unique bằng `COUNT(*) FILTER (WHERE rule1_fail OR ... OR rule4_fail)`; đếm instances bằng tổng boolean flags/counters. Không tự bỏ mất một rule FAIL của O10 khi tạo RCA metrics.

### Bài 6 — Tính SUM canonical và SUM raw deliveries

Canonical amounts: `100,200,150,80,-20,-30,70,90,50,60,120`; raw thêm D12 là 80.

**Đáp án:** canonical sum=**870 VND**, raw delivery sum=**950 VND**. Chênh 80 đến từ retry fixture; **không** kết luận mart overcount 80 nếu downstream chưa có consumer effects/proof. SUM canonical chỉ là observed source amount, không là verified financial accuracy.

### Bài 7 — Tính PAID amount SUM

PAID events O01,O02,O03,O04,O05,O09 lần lượt 100,200,150,80,-20,50.

**Đáp án:** `100+200+150+80−20+50=560 VND`. `SUM(amount_vnd) FILTER (WHERE status='PAID')` tính bao gồm O05 sai rule dương; **không tự loại FAIL khỏi observed metric**. Nếu business muốn “accepted PAID revenue”, cần gate/rule applicability và một metric khác, không đổi tên observed PAID amount.

### Bài 8 — Average lag theo partition và toàn batch

p0 có 6 records lag 3 phút; p1 có 5 records lag `3,3,21,35,3`.

**Đáp án:** p0 mean=3; p1 mean=13; toàn batch `(6×3+5×13)/11=83/11≈7,5455 phút`. Trung bình đơn giản `(3+13)/2=8` là sai vì sample sizes khác. Gộp `SUM(lag)` và `COUNT(lag)`.

### Bài 9 — On-time trong hai mẫu số

Trong 11 arrivals, 9 on-time, 2 late >15 phút. Manifest expected 12, O12 không có arrival tại cutoff.

**Đáp án:** `on_time_among_arrived=9/11≈81,82%`, còn `on_time_among_expected=9/12=75%` nếu source manifest và deadline đã chốt. Đó là hai SLI khác nhau; không dùng kết quả 81,82% để tuyên bố toàn bộ expected source đủ nhanh.

### Bài 10 — Quy tắc nguồn không đến

Một batch mới expected p0=6, p1=6, nhưng raw hoàn toàn không có p1.

**Đáp án:** query chỉ quét raw sẽ **không có nhóm p1**; manifest-driven LEFT JOIN vẫn có p1 expected=6, arrived=0, missing=6. Đánh giá fail/late tùy manifest verified/cutoff; không gán sáu row-level validity FAIL khi **không có rows để chạy rule**.

### Bài 11 — Thử phát hiện raw hash conflict

Một delivery mới cho O04/source_revision=1 có payload hash khác D04; canonical view `DISTINCT ON` vẫn chọn một row.

**Đáp án:** trước khi tin metrics phải query `GROUP BY tenant,source,batch,event_id,source_revision HAVING COUNT(DISTINCT payload_hash)>1`, đánh `SOURCE_VERSION_CONFLICT` và quarantine/review. Không để `DISTINCT ON` “giải quyết” conflict bằng cách chọn first arrival. Nếu revision mới hợp lệ, xử lý theo version guard và correction protocol.

### Bài 12 — Khi `SUM(CASE)` khác `COUNT FILTER`

Scope có 0 arrived rows. So:

```sql
COUNT(*) FILTER (WHERE status='PAID')
SUM(CASE WHEN status='PAID' THEN 1 ELSE 0 END)
```

**Đáp án:** expression đầu trả **0**, expression thứ hai **NULL** trên aggregate không có input rows. Có thể `COALESCE(SUM(...),0)` cho count, nhưng metric pass **rate** vẫn NULL/NOT_ESTIMABLE khi applicable denominator=0. Đừng gán 100% PASS.

### Bài 13 — Thiết kế SQL kết hợp chỉ số

Cần đếm số events, customer missing, invalid status, late, SUM observed amount trong một query trên canonical view.

**Đáp án gợi ý:**

```sql
SELECT
    COUNT(*) AS n,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS customer_fail,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS status_fail,
    COUNT(*) FILTER (
        WHERE timeliness_fail
    ) AS late,
    SUM(amount_vnd) AS observed_amount
FROM dq_perf.order_rule_evaluations
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10';
```

Expected `n=11, customer_fail=2, status_fail=1, late=2, observed_amount=870`. Không khẳng định một disk scan nếu chưa chạy `EXPLAIN`; view canonical có dedup/sort.

### Bài 14 — `GROUPING SETS` và grain

Cần vừa p0/p1 metrics vừa tổng batch mà không gửi ba câu lệnh `SELECT` riêng.

**Đáp án:** `GROUP BY GROUPING SETS ((partition_key),())` và dùng `GROUPING(partition_key)` phân biệt total group. Với counts/sums additive, tổng batch là 11 arrived, customer fail 2, status invalid 1, observed amount 870. Không dùng AVG(p0,p1) không trọng số, không cộng DISTINCT customer across partitions.

### Bài 15 — Vì sao tăng index chưa chắc tăng tốc?

Một batch query phải đọc hầu hết canonical records để tính 25 metrics. Engineer tạo 25 index, mỗi index nhắm một predicate.

**Đáp án:** có thể làm ingest/update chậm, tốn storage/cache và không giảm chi phí nếu full-batch scan vẫn tối ưu. Cần baseline execution plan, row selectivity, index maintenance cost, partition pruning và memory spill. Tập trung common scope indexes/canonical materialization hợp lý theo workload, không “mỗi metric một index” mặc định.

### Bài 16 — Correction từ âm sang dương

O05 `PAID amount -20` sửa authoritative thành +20; các events khác giữ nguyên.

**Đáp án:** amount toàn batch 870→**910**; PAID sum 560→**600**. PAID amount FAIL giảm 1→0, PASS tăng 5→6; distinct canonical records vẫn 11, customer/status/late metrics không đổi, bad records 5→4, fail instances 6→5. Cần retract old contribution và add new; thêm +20 như event mới mà không trừ -20 sẽ sai current sum. Metric snapshot revision mới giữ old audit.

### Bài 17 — Đo hiệu năng nhưng chất lượng phép đo giảm

Job A xử lý 10 triệu canonical rows trong 20 giây, expected checks đầy đủ; job B xử lý 10 triệu rows trong 8 giây nhưng bỏ 8% mandatory rule instances do timeout.

**Đáp án:** không kết luận B “tốt hơn” chỉ từ 8 giây. B có metric coverage thiếu 8%, có thể phải HOLD publication và mở measurement issue; cần so full CPU/I/O/spill/cost, expected rule inventory, P/F/U/N/A/M, source coverage, valid metric outputs, same snapshot và retries. Performance phải được đánh giá **cùng correctness/evidence SLO**, không chỉ runtime.

### Bài 18 — Thiết kế đa chỉ số cho hệ batch/stream lớn

Một hệ có 200 sources, hàng tỷ source events/ngày, expected manifests, CDC corrections, at-least-once broker, source/reference snapshots, PostgreSQL warehouse và stream consumers. Hãy thiết kế cách kết hợp nhiều data quality metrics mà không bỏ sót lỗi hoặc làm metrics inconsistent.

**Đáp án gợi ý có kiểm chứng:**

1. **Catalog:** versioned rules, dimensions, applicable populations, metric numerator/denominator/units, source/tenant/window grain.
2. **Expected inventory:** signed manifest/sequence/keyspace independent of arrived rows, cutoff/watermark/correctable policy.
3. **Canonical ingestion:** raw audit + logical key/source revision, same-revision conflict detection, idempotent current projection.
4. **Shared flags:** parse/normalize fields một lần per canonical row, nhận diện P/F/U/N/A, collect MISSING/STALE ở tầng ledger riêng.
5. **Combined aggregate:** SQL FILTER/CASE, conditional counts, SUM/COUNT, GROUPING SETS theo bounded dimensions; Java state accumulator nếu stream.
6. **Correct denominator:** expected source, arrived canonical và applicable rule instances khác nhau; unknown/no-applicable đều giữ status.
7. **Reference/truth:** pinned as-of snapshots, readiness proof; accuracy không suy từ format/aggregate source alone.
8. **State:** counters/sums additive, exact distinct/quantile có strategy riêng; late/retraction/CDC version transitions.
9. **Performance:** partition pruning, projection, index strategy, batch/stream key skew, memory/spill, EXPLAIN/BUFFERS và fair benchmark.
10. **Output:** atomic metric run manifest, expected metric inventory, idempotency key, revision, evidence/ACL/retention, partial vs verified publication.
11. **Reconciliation:** row-key set checks, source counts, P/F/U/N/A/M accounting, SQL-vs-Java/property test invariants.
12. **Monitoring:** independent heartbeat, missing source/check/result, stale metrics, duplicate effects, late correction backlog, consumer applied-version lag.
13. **Governance:** business owner signoff, completeness/accuracy SLOs, containment, incident/RCA linkage và historical SLA preservation.
14. **Safety:** không log PII vào metric labels, không dùng approximate sketches cho hard exact control nếu chưa được duyệt.

**Thông điệp:** tối ưu có giá trị khi **nhiều chỉ số được cập nhật từ cùng dữ liệu đáng tin, đúng mẫu số và phiên bản**, không phải khi các truy vấn chạy nhanh nhưng thiếu nguồn, nhân replay hoặc gộp những trạng thái chưa đủ bằng chứng thành PASS.

## 20. Checklist triển khai và tóm tắt

### 20.1. Đúng phạm vi, grain và mẫu số

- [ ] Đã xác định tenant/source/batch/window/partition/source revision và business grain.
- [ ] Expected source keys hoặc verified count/sequence manifest độc lập với observed data.
- [ ] Raw transport deliveries khác canonical logical events và consumer business effects.
- [ ] Same-revision payload conflicts được phát hiện/quarantine, không chọn ngẫu nhiên first row.
- [ ] Canonical event key có namespace tenant/source, không dedup nhầm cross-tenant.
- [ ] Source arrival completeness dùng expected logical records, không dùng raw deliveries làm mẫu số.
- [ ] Required-field validity dùng canonical arrived/applicable records.
- [ ] Conditional rule PASS rate chỉ dùng `P/(P+F)` trên applicable, không gộp U/N/A.
- [ ] Phân biệt source missing với record-level F và measurement MISSING_RESULT.
- [ ] Có source/reference/rule/metric definition versions, business as-of và report cutoff.
- [ ] Không bỏ expected partition không có raw rows.
- [ ] Có anti-join hai chiều tìm missing/unexpected keys và mismatch partition.

### 20.2. Kết hợp metrics không làm sai kết quả

- [ ] Common source filters đặt ở `WHERE`, per-metric predicates dùng `FILTER/CASE`.
- [ ] Dùng `IS NULL` rõ khi `NOT IN`/comparison có SQL UNKNOWN.
- [ ] Customer NULL và non-null blank được phân biệt khi profiling.
- [ ] Normalization policy SQL/Java nhất quán, có conformance tests cho Unicode nếu cần.
- [ ] Status unknown khiến dependent conditional rule U khi chưa biết applicability, không N/A giả.
- [ ] Row with any FAIL được đếm bằng OR per record; rule FAIL instances được đếm riêng.
- [ ] SUM/COUNT/AVG xử lý empty input và denominator 0 có trạng thái NOT_ESTIMABLE.
- [ ] Monetary sum dùng NUMERIC/BigDecimal và currency/unit/rounding version.
- [ ] Không dùng observed sum để tuyên bố accuracy khi chưa có independent truth.
- [ ] GROUPING SETS có level metadata, không nhầm total group với NULL thật.
- [ ] Không cộng exact DISTINCT across overlapping partitions hoặc lấy trung bình AVG/p95 nhóm tùy tiện.
- [ ] Với expected source, LEFT JOIN manifest trước khi tổng hợp; không để join multiply canonical rows.
- [ ] Báo sample size/tử số/mẫu số cho các rates, không chỉ giá trị cuối.
- [ ] P/F/U/N/A/M được accounting theo expected rule instance inventory khi đánh giá kết quả DQ thực.

### 20.3. Hiệu năng đo được và thiết kế mở rộng

- [ ] Có baseline separate queries và combined query trên cùng snapshot/workload.
- [ ] Đã đọc `EXPLAIN (ANALYZE, BUFFERS)`, actual rows, CPU, memory, temp spill, joins và scan paths.
- [ ] Không khẳng định một SELECT aggregate chắc chắn tương đương một physical scan.
- [ ] Có projection chỉ những cột cần; raw JSON/PII lớn ở evidence store riêng.
- [ ] Scope predicates đủ để partition pruning/index access khi phù hợp.
- [ ] Không tự index tất cả rule conditions khi full scan vẫn hợp lý.
- [ ] CTE MATERIALIZED vs inlining được thử thực nghiệm, không dùng mặc định.
- [ ] Bounded group cardinality; tránh high-cardinality customer/event IDs trong dashboard dimensions.
- [ ] Có phương án large-key skew, concurrent workers, resource limits và spill-safe aggregation.
- [ ] COUNT DISTINCT/quantiles có exact hoặc approximate policy rõ theo use case.
- [ ] Nếu dùng approximation, lưu error bounds/sketch compatibility và không dùng trái hard control.
- [ ] Benchmark nhiều runs, cache regimes và representative source distributions.
- [ ] Tổng chi phí gồm raw dedup, canonical refresh, metric aggregation, persistence và consumer delivery.
- [ ] Cải thiện latency/throughput không làm expected source/rule coverage giảm.

### 20.4. Batch, stream, correction và metric publication

- [ ] Batch expected manifest/watermark đã verified; chưa đủ thì PROVISIONAL/U theo policy.
- [ ] Stream có stable key, source version, window/watermark và late acceptance policy.
- [ ] Retries cùng logical effect idempotent; không cộng trùng amounts/counters.
- [ ] Correction n+1 retract old contribution hoặc rebuild từ authoritative source, không cộng hai revisions.
- [ ] MIN/MAX, exact DISTINCT và quantiles có state/recompute strategy cho retractions.
- [ ] Metric snapshots có run ID, definition/rule/source/ref versions, cutoff và revision.
- [ ] Metric writer kiểm expected metric IDs/groups trước khi seal run.
- [ ] Một metric run publish atomic hoặc theo protocol tránh partial invisible/mixed revisions.
- [ ] Outbox/consumer inbox hoặc tương đương đạt exactly-once **effect**, không hứa exactly-once network delivery.
- [ ] Historical source/timeliness breaches không bị xóa khi late backfill hoàn tất.
- [ ] Consumer có applied metric generation/version và consistency check.
- [ ] Metric absence/staleness được phát hiện bởi independent heartbeat/expected windows.
- [ ] Evidence locator/hash, permissions, retention và audit access đúng policy; không log PII làm metric labels.

### 20.5. Bảy nguyên tắc quan trọng

1. **Tối ưu sau khi định nghĩa population.** Expected source keys, canonical rows và applicable checks là các mẫu số khác nhau, không thể thay qua lại.
2. **Một lượt aggregate logic có thể tính nhiều chỉ số, nhưng không phải luôn một lượt đọc đĩa.** Quan sát execution plan, sort/hash, joins, memory và I/O trước khi tuyên bố cải thiện.
3. **Chuẩn hóa và phân loại theo record rồi mới cộng dồn.** `FILTER/CASE` giúp tránh nhiều lần scan, đồng thời giữ số lần vi phạm và số logical records có lỗi khác nhau.
4. **Missing data không có row để quét.** Cần manifest/rule inventory độc lập để thấy O12 missing hoặc expected rule MISSING_RESULT; không cho source im lặng trở thành “100% PASS”.
5. **Gộp phải đúng phép toán.** COUNT/SUM/SUM+COUNT cho AVG dễ merge; exact DISTINCT, MIN/MAX sau deletion, p95 và reference accuracy cần chiến lược khác.
6. **Batch và stream phải quản lý phiên bản.** Retry, source corrections, late data và consumer ACK có thể làm metric đổi; giữ idempotency, retractions, revisions và historical evidence.
7. Với **DATA_QUALITY**, kết hợp data profiling, kiểm tra **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, SQL/PostgreSQL, Java 17, expected manifests và metric/evidence ledger để đo **nhanh hơn mà vẫn đúng, có thể đối soát và có trách nhiệm giải trình**.
