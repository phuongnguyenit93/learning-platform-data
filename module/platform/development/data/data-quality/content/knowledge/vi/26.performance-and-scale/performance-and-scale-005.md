# Tận dụng phân vùng, chỉ mục và điều kiện lọc

**Chương:** Hiệu năng và quy mô  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt

Một pipeline kiểm soát chất lượng có thể đúng với 100.000 bản ghi nhưng trở nên quá chậm khi bảng raw tích lũy hàng tỷ lượt nhận dữ liệu, hàng trăm tenant và nhiều năm lịch sử. Một phép kiểm độ đầy đủ cho ngày hôm qua có thể quét cả ba năm; kiểm trùng lặp có thể sắp xếp hàng trăm triệu rows; phép kiểm tham chiếu có thể bỏ qua index vì biến đổi cột ngay trong điều kiện. Khi đó, đội vận hành có thể bị cám dỗ giảm mẫu số, chỉ kiểm một mẫu nhỏ hoặc tắt rule, khiến dashboard xanh giả.

Trong `DATA_QUALITY`, hiệu năng luôn đi cùng **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Mục tiêu không phải làm truy vấn nhanh bằng mọi giá, mà là **giảm công việc vật lý không liên quan mà vẫn kiểm đủ tập bản ghi logic cần kiểm**, giữ đúng source manifest và không đánh đồng checker outage với PASS.

Bài học tập trung vào ba công cụ kết hợp:

1. **Phân vùng (*partitioning*):** chia bảng theo khóa để loại những vùng dữ liệu không thuộc phạm vi phép đo.
2. **Chỉ mục (*indexing*):** tìm và nối records trong partitions cần đọc với ít I/O hơn; cân bằng read speed, insert cost, storage và maintenance.
3. **Điều kiện lọc (*predicate design*):** biểu diễn `WHERE`/`JOIN`/thời gian đúng nghiệp vụ, có khả năng pushdown, sử dụng index và partition pruning khi phù hợp.

Ví dụ sử dụng **PostgreSQL 14+** và **Java 17+**, dữ liệu hoàn toàn synthetic. Các numbers/SLA/biểu diễn plan là ví dụ; không tuyên bố hiệu năng thực nếu chưa đo với `EXPLAIN (ANALYZE, BUFFERS)` và môi trường cụ thể. Không chạy truy vấn benchmark nặng trên production khi chưa đánh giá tải.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **evaluation scope** (tập dữ liệu cần đo) với **physical scan scope** (tập pages/partitions máy đọc).
2. Chọn range/list/hash partition theo business date, event time, ingestion time, tenant/source với trade-off late arrivals, retention và skew.
3. Viết điều kiện thời gian **nửa mở**, tránh biến đổi hàm trên cột làm giảm cơ hội sử dụng index/partition pruning.
4. Thiết kế chỉ mục **B-tree nhiều cột, unique, partial, expression, covering INCLUDE và BRIN**; biết khi nào sequential scan là đúng.
5. Đọc execution plan thực tế, phát hiện đọc thừa partitions, sai cardinality estimates, large sorts, hash spills và join fanout.
6. Tối ưu profiling, completeness, validity, accuracy, consistency, uniqueness, timeliness bằng query patterns giữ nguyên ngữ nghĩa.
7. Không bỏ sót expected source/tenant vắng dữ liệu, partition mặc định, dữ liệu đến muộn, bản sửa lịch sử và quarantine/hold.
8. Áp dụng incremental checks, batch/stream windows, Java JDBC prepared statements, keyset pagination và cursor/fetch size có kiểm soát.
9. Đo latency, CPU/I/O, buffer reads, temporary spills, write amplification, index maintenance và rule measurement coverage.
10. Chứng minh kết quả trước/sau tối ưu **tương đương theo keyset, findings, outcomes, denominator, snapshot và policy**, không chỉ bằng row count.

## 1. Nguyên tắc: tối ưu công việc, không thay đổi sự thật

### 1.1. Quét ít không có nghĩa kiểm thiếu

Giả sử bảng `raw_payment_events` có 600 triệu physical receipts trong ba năm, 120 tenants và nhiều source. Một evaluation yêu cầu:

~~~text
tenant=A
source=CHECKOUT
business_date=2026-12-09
expected distinct logical business IDs=1,000,000
data_snapshot=RAW-S1
rule_policy=DATA_QUALITY-v4
~~~

Partition/index có thể chỉ đọc dữ liệu đúng tenant/source/date. Nhưng nếu authoritative manifest xác nhận 1.000.000 IDs và observed chỉ 980.000, việc chạy nhanh trên 980.000 rows **không cho phép báo completeness 100%**. Mẫu số phải từ một source registry/manifest độc lập; truy vấn trên actual không thể tự phát hiện những nguồn hoàn toàn im lặng.

### 1.2. Evaluation scope đầy đủ

~~~text
evaluation_id / asset_id
tenant/source/business_date or event window
expected_source_registry_version / manifest_id/state
source_snapshot_id / reference_snapshot_id
rule_id / rule_version / policy_version
processing_cutoff / watermark / allowed lateness
business_identity_grain / eligibility predicate
measurement_state / outcome / evidence_ref
~~~

Nếu chuyển điều kiện từ `business_date` sang `ingested_at` chỉ để nhanh hơn, có thể làm mất records phát sinh hôm qua nhưng đến hôm nay. **Đây là đổi nghĩa phép đo**, không phải tối ưu tương đương.

### 1.3. Kiểm tương đương logic

Khi so hai kế hoạch `old` và `new` trên cùng frozen snapshots/policy, cần bảo đảm:

\[
\mathrm{ExpectedKeys}_{new}=\mathrm{ExpectedKeys}_{old},
\quad \mathrm{EligibleKeys}_{new}=\mathrm{EligibleKeys}_{old},
\]

\[
\mathrm{Findings}_{new}=\mathrm{Findings}_{old},
\quad \mathrm{Decisions}_{new}=\mathrm{Decisions}_{old}.
\]

So theo **business identity + rule + outcome/reason + phiên bản**, đồng thời so numeric metrics/amount/currency, source coverage và trạng thái checker. `COUNT` bằng nhau chưa chứng minh hai tập khóa hay số tiền từng khóa bằng nhau.

### 1.4. Các tối ưu giả

- `LIMIT 1000` rồi báo toàn tập PASS dù chưa đo hết.
- Chỉ `GROUP BY` nguồn có dữ liệu và quên expected sources vắng.
- Đếm physical retries như distinct business operations.
- Bỏ quarantine/hold/reject khỏi denominator không có lý do.
- Chỉ quét partition ingest hôm nay dù business_date thuộc hôm qua.
- Tắt mandatory checker để giảm runtime, rồi map `CHECK_ERROR` hoặc missing result thành zero violations.
- Dùng stale PASS từ snapshot cũ để publish candidate mới.

**Correctness gates là ranh giới không được đánh đổi lấy tốc độ.**

## 2. Workload Data Quality cần tối ưu

| Chiều | Query điển hình | Vấn đề ở quy mô lớn |
| --- | --- | --- |
| **Đầy đủ** | Manifest/keyset expected vs observed, null checks. | Missing rows không có trong actual; nhiều source vắng. |
| **Hợp lệ** | Format, type, range, enum rule. | Hàm/cast trên cột, regex full scans. |
| **Chính xác** | Per-key reconciliation với ledger. | Large joins, amount/currency, version context. |
| **Nhất quán** | Referential/temporal join. | SCD range overlaps, skew, tenant join thiếu. |
| **Duy nhất** | Group/ROW_NUMBER on logical keys. | Large Sort/HashAggregate, cross-partition keys. |
| **Kịp thời** | Source ready, deadline, event/ingest/publish times. | Late arrivals, watermark, multiple clocks. |
| **Profiling** | Null/distinct distributions, top-N, histogram. | Full scan, expensive exact distinct, privacy. |
| **Monitoring** | Metrics per rule/window/scope. | High-cardinality labels, missing expected executions. |

Không có index nào tối ưu mọi rule. Nếu kiểm 95% rows của một partition nhỏ, sequential scan có thể rẻ hơn hàng trăm nghìn random index lookups.

## 3. Chi phí thực thi và lựa chọn vật lý

\[
T_{\text{query}}\approx
T_{\text{planning}}+
T_{\text{I/O}}+
T_{\text{CPU}}+
T_{\text{spill/wait}}+
T_{\text{network}}.
\]

Đây là mô hình tư duy chứ không phải công thức dự báo cứng; các giai đoạn có thể chồng lấp do parallel/pipelining. Ghi:

~~~text
estimated vs actual rows
buffers shared hit/read and temp read/written
Rows Removed by Filter
Sort Method and disk spill
join method and input/output cardinalities
planning vs execution time
partition count scanned vs expected
index size, write overhead and vacuum
CPU, I/O, concurrency and memory
~~~

### 3.1. Quy trình lập kế hoạch

~~~mermaid
flowchart TD
    A[Rule + authoritative expected scope] --> B[Pin snapshots / tenant / period]
    B --> C{Predicate on partition key?}
    C -->|Yes| D[Candidate partition pruning]
    C -->|No| E[Broader scan; check need]
    D --> F[Planner chooses scan/join/index]
    E --> F
    G[Statistics and indexes] --> F
    F --> H[Complete required DQ measurement]
    H --> I[Reconcile expected/actual and rule registry]
    I --> J{Measurement complete?}
    J -->|No| K[PENDING / CHECK_ERROR / HOLD]
    J -->|Yes| L[PASS or FAIL with evidence]
    K --> M[Capture plan and latency]
    L --> M
~~~

## 4. Phân vùng: phù hợp workload nào?

### 4.1. Range partition và partition pruning

Giả sử phân vùng theo `business_date`:

~~~text
parent: raw_payment_events
  p_20261208: [2026-12-08, 2026-12-09)
  p_20261209: [2026-12-09, 2026-12-10)
  p_20261210: [2026-12-10, 2026-12-11)
  p_default : dates not covered (if configured)
~~~

Với filter theo đúng `business_date`, PostgreSQL có thể loại những partitions không liên quan. `Partition pruning` giảm số child relations và I/O cần đọc, **không tự tạo chỉ mục** và không tự giảm số rows trong partition còn lại.

### 4.2. Các lựa chọn khóa phân vùng

| Khóa | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| `business_date` | DQ batches, reconciliation, business SLA. | Late ingestion; phải ghi về ngày nghiệp vụ. |
| `event_time` | Event-time streaming/windowed rules. | Watermark/finality/timezone. |
| `ingested_at` | Dữ liệu lưu theo thời điểm nhận, retention. | Không tương đương ngày phát sinh sự kiện. |
| `tenant_id` | Số tenant hữu hạn/lớn, dữ liệu thật sự tách tenant. | Nhiều partitions nhỏ, tenant skew. |
| `source_system` | Ít nguồn lớn, rules theo source. | Nguồn mới, joins cross-source. |
| Stable-key HASH | Lookup/reconciliation phân phối đều. | Retention theo thời gian và time pruning khó. |

Thông thường, **time partitions + composite tenant/source indexes** là baseline tốt hơn một partition riêng cho từng tenant nhỏ, nhưng chọn bằng số liệu, không theo khẩu hiệu.

### 4.3. Độ hạt partition và retention

Daily, weekly và monthly partitions có trade-off:

- Daily giảm scan scope cho rule theo ngày, nhưng nhiều partitions làm tăng metadata/planning/maintenance.
- Monthly giảm số relations nhưng daily full scan có thể vẫn đọc nhiều rows nếu không có index chọn lọc.
- Partitioning có thể hỗ trợ archive/drop theo kỳ, nhưng phải tuân retention, legal hold và late correction policy.
- Index/ANALYZE/maintenance cần kiểm cả partitions mới, partitions cũ được backfill và những partitions ít dùng.
- Số rows/bytes và skew theo ngày cao điểm quan trọng hơn số partitions “đẹp” trên giấy.

**Bẫy uniqueness:** Primary/unique constraints trên partitioned table PostgreSQL cần bao gồm các cột khóa partition, nên `UNIQUE (business_date,tenant_id,event_id)` **không bảo đảm** `event_id` unique xuyên ngày; business identity phải được định nghĩa theo contract và có thể cần global operation ledger nếu phạm vi duy nhất xuyên partitions.

### 4.4. Không có partition thì sao?

Một bảng có 2 triệu rows, cần kiểm toàn bảng mỗi ngày, có thể chạy nhanh hơn với sequential scan/index thích hợp mà không cần partitioning. Tạo hàng nghìn child tables từ đầu có thể làm DDL, statistics và metadata nặng. **Partitioning là chiến lược quản lý phạm vi**, không là lời hứa cải thiện mọi truy vấn.

## 5. Lab PostgreSQL: tạo hai partitions và dữ liệu synthetic

Ví dụ dùng PostgreSQL 14+ với `TEMP TABLE` trong **cùng một session thử nghiệm**. Đoạn này không phải migration production; nếu triển khai thật, cần partition lifecycle, quyền, VACUUM/ANALYZE và chính sách source finality.

### 5.1. Tạo raw event receipts

~~~sql
CREATE TEMP TABLE dq_raw_events (
    business_date DATE NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL,
    receipt_id TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (business_date,receipt_id)
) PARTITION BY RANGE (business_date);

CREATE TEMP TABLE dq_raw_20261209
  PARTITION OF dq_raw_events
  FOR VALUES FROM (DATE '2026-12-09')
               TO (DATE '2026-12-10');

CREATE TEMP TABLE dq_raw_20261210
  PARTITION OF dq_raw_events
  FOR VALUES FROM (DATE '2026-12-10')
               TO (DATE '2026-12-11');
~~~

Một partition nhận rows theo **business_date**, không phải tự động theo `ingested_at`. `PRIMARY KEY (business_date,receipt_id)` bảo đảm uniqueness receipts với partition key; không được gọi đó là bảo đảm uniqueness của business operations.

### 5.2. Chèn synthetic events, gồm exact retry và late arrival

~~~sql
INSERT INTO dq_raw_events VALUES
 (DATE '2026-12-09','A','CHECKOUT','E101',1,'r101',
  10000,'VND','PAID','fp-101',
  TIMESTAMPTZ '2026-12-09 09:00:00+07',
  TIMESTAMPTZ '2026-12-09 09:00:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E102',1,'r102',
  20000,'VND','PAID','fp-102',
  TIMESTAMPTZ '2026-12-09 09:01:00+07',
  TIMESTAMPTZ '2026-12-09 09:01:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E103',1,'r103',
  -500,'VND','PAID','fp-103',
  TIMESTAMPTZ '2026-12-09 09:02:00+07',
  TIMESTAMPTZ '2026-12-09 09:02:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E104',1,'r104',
  40000,'VND','REFUNDED','fp-104',
  TIMESTAMPTZ '2026-12-09 09:03:00+07',
  TIMESTAMPTZ '2026-12-09 09:03:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E105',1,'r105',
  50000,'VND','PAID','fp-105',
  TIMESTAMPTZ '2026-12-09 09:04:00+07',
  TIMESTAMPTZ '2026-12-09 09:04:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E106',1,'r106',
  60000,'VND','PAID','fp-106',
  TIMESTAMPTZ '2026-12-09 09:05:00+07',
  TIMESTAMPTZ '2026-12-10 00:10:00+07'),
 (DATE '2026-12-09','A','CHECKOUT','E101',1,'r107',
  10000,'VND','PAID','fp-101',
  TIMESTAMPTZ '2026-12-09 09:00:00+07',
  TIMESTAMPTZ '2026-12-09 09:06:00+07'),
 (DATE '2026-12-10','A','CHECKOUT','E201',1,'r201',
  70000,'VND','PAID','fp-201',
  TIMESTAMPTZ '2026-12-10 10:00:00+07',
  TIMESTAMPTZ '2026-12-10 10:00:05+07'),
 (DATE '2026-12-10','B','CHECKOUT','E301',1,'r301',
  80000,'VND','PAID','fp-301',
  TIMESTAMPTZ '2026-12-10 11:00:00+07',
  TIMESTAMPTZ '2026-12-10 11:00:05+07');
~~~

**Fixture:** tenant A, CHECKOUT, business date 09/12 có **7 physical receipts, 6 distinct logical event IDs**. `E101` gửi lặp y hệt cùng revision/fingerprint, còn `E106` đến sau nửa đêm theo `ingested_at`. `E103` có amount âm; nếu contract yêu cầu `PAID.amount_minor >= 0` thì đây là violation. `E104=REFUNDED` có validation semantics riêng.

### 5.3. Expected registry và manifest độc lập

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    manifest_id TEXT NOT NULL,
    manifest_state TEXT NOT NULL CHECK (
      manifest_state IN (
        'PENDING','COMPLETE','CHECK_ERROR'
      )
    ),
    expected_distinct_keys BIGINT,
    PRIMARY KEY (
      tenant_id,source_system,business_date
    )
);

INSERT INTO dq_source_manifest VALUES
 ('A','CHECKOUT',DATE '2026-12-09',
  'MANIFEST-A-09','COMPLETE',6),
 ('A','CHECKOUT',DATE '2026-12-10',
  'MANIFEST-A-10','COMPLETE',1),
 ('B','CHECKOUT',DATE '2026-12-10',
  'MANIFEST-B-10','COMPLETE',1),
 ('C','CHECKOUT',DATE '2026-12-09',
  'MANIFEST-C-09','PENDING',NULL);

CREATE TEMP TABLE dq_expected_keys (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    logical_event_id TEXT NOT NULL,
    manifest_id TEXT NOT NULL,
    PRIMARY KEY (
      tenant_id,source_system,business_date,logical_event_id
    )
);

INSERT INTO dq_expected_keys VALUES
 ('A','CHECKOUT',DATE '2026-12-09','E101','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E102','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E103','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E104','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E105','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E106','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-10','E201','MANIFEST-A-10'),
 ('B','CHECKOUT',DATE '2026-12-10','E301','MANIFEST-B-10');
~~~

`dq_source_manifest` là oracle độc lập trong fixture, **không được sinh từ `SELECT COUNT(*) FROM dq_raw_events`**. Còn cần expected source grid bên ngoài để biết cả các source **không có manifest row**. Tenant C ngày 09/12 là `PENDING/UNKNOWN`; không báo completeness 100% vì observed=0.

### 5.4. Baseline kiểm physical và logical grain

~~~sql
SELECT
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT logical_event_id)
       AS distinct_logical_event_ids
FROM dq_raw_events
WHERE business_date >= DATE '2026-12-09'
  AND business_date < DATE '2026-12-10'
  AND tenant_id='A'
  AND source_system='CHECKOUT';
~~~

Kỳ vọng `7` và `6`. Khi báo cáo nhiều tenant/source/date, phải dùng full identity `(tenant,source,business_date,logical_event_id)`. Dữ liệu có multiple source revisions cần current-selection/duplicate-conflict policy riêng; `DISTINCT` một cột không đủ xác minh unique business effects.

## 6. Điều kiện lọc để PostgreSQL loại partitions

### 6.1. Equality hoặc range nửa mở trên partition key

~~~sql
-- Dễ diễn giải; business_date là DATE.
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date = DATE '2026-12-09'
  AND tenant_id='A'
  AND source_system='CHECKOUT';

-- Tương đương phạm vi ngày khi bound cùng DATE.
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date >= DATE '2026-12-09'
  AND business_date < DATE '2026-12-10'
  AND tenant_id='A'
  AND source_system='CHECKOUT';
~~~

Với lab có hai partitions, cả hai queries có thể chỉ truy `dq_raw_20261209`; xác minh bằng `EXPLAIN` thay vì tin giả định. Dùng parameter typed `DATE` khi gọi từ JDBC; không ép server tính lại thời gian dựa vào timezone hiện hành một cách ngầm định.

### 6.2. SARGability là gì?

Một predicate được gọi **SARGable** theo nghĩa thực hành khi hệ quản trị có thể dùng access path phù hợp để tìm tập rows từ một điều kiện. Ví dụ:

~~~sql
-- Thường thuận lợi cho B-tree trên ingested_at.
SELECT receipt_id
FROM dq_raw_events
WHERE business_date = DATE '2026-12-09'
  AND ingested_at >=
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND ingested_at <
      TIMESTAMPTZ '2026-12-10 00:00:00+07';
~~~

Nhưng **query này không kiểm toàn bộ business date 09/12** vì `E106` ingested_at ngày 10/12. Predicate tuy “nhanh” nhưng **sai phạm vi DQ completeness** nếu contract yêu cầu mọi operations business_date=09. Dùng `ingested_at` chỉ cho bài toán ingestion latency hoặc cutoff as-of được định nghĩa rõ.

### 6.3. Không đặt hàm lên cột thời gian khi muốn index/pruning thông thường

~~~sql
-- Dễ mất khả năng sử dụng ordinary index trên occurred_at.
-- Với TIMESTAMPTZ, DATE conversion còn phụ thuộc session TZ.
SELECT COUNT(*)
FROM dq_raw_events
WHERE occurred_at::DATE = DATE '2026-12-09';

-- Cho measurement theo ngày UTC+07, dùng instant bounds.
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date = DATE '2026-12-09'
  AND occurred_at >=
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND occurred_at <
      TIMESTAMPTZ '2026-12-10 00:00:00+07';
~~~

**Đừng tự thêm `business_date=...` nếu source contract không chứng minh ngày nghiệp vụ tương ứng với ngày `occurred_at`.** Ví dụ một sự kiện có business calendar settlement khác event timestamp: thêm predicate sẽ làm mất dữ liệu hợp lệ. Để tối ưu chính xác cần biết semantics, không chỉ hình thức query.

### 6.4. Khoảng thời gian nửa mở tránh mất mili-/microseconds

Sai:

~~~sql
-- Không bao phủ mọi fractional seconds cuối ngày.
SELECT *
FROM dq_raw_events
WHERE ingested_at BETWEEN
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND TIMESTAMPTZ '2026-12-09 23:59:59+07';
~~~

Đúng cho **ingest-day window**:

~~~sql
SELECT *
FROM dq_raw_events
WHERE ingested_at >=
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND ingested_at <
      TIMESTAMPTZ '2026-12-10 00:00:00+07';
~~~

Đối với event time ở múi giờ có daylight-saving changes, khoảng local-day có thể **23 hoặc 25 giờ**. Chuyển **local calendar start/end** thành đúng UTC instants theo timezone được phiên bản hóa, không tự cộng 24 giờ cho mọi ngày. Việt Nam hiện không có DST, nhưng một nền tảng đa vùng cần xử lý vùng khác.

### 6.5. Predicate ở nơi có thể push xuống source scan

~~~sql
-- Có scope rõ trước khi aggregate.
SELECT tenant_id,source_system,
       COUNT(DISTINCT logical_event_id) AS current_keys
FROM dq_raw_events
WHERE business_date = DATE '2026-12-09'
  AND tenant_id='A'
  AND source_system='CHECKOUT'
GROUP BY tenant_id,source_system;
~~~

SQL planner thường có thể push nhiều predicates qua subquery/CTE, nhưng **không bảo đảm mọi trường hợp**: volatile functions, window semantics, security barriers, outer join correctness và CTE `MATERIALIZED` có thể chặn/restrict. Không dời filter qua một stage nếu làm thay đổi thứ tự logic của `ROW_NUMBER` hoặc denominator.

### 6.6. Lọc trước hay sau `ROW_NUMBER`?

Giả sử một entity có revisions nhiều ngày, câu hỏi là **“current revision trên toàn lịch sử”**, không phải “last revision trong một ngày”. Lọc ngày trước window:

~~~sql
SELECT *
FROM (
  SELECT r.*,
         ROW_NUMBER() OVER (
           PARTITION BY tenant_id,source_system,logical_event_id
           ORDER BY source_revision DESC,ingested_at DESC
         ) AS rn
  FROM dq_raw_events AS r
  WHERE business_date = DATE '2026-12-09'
) AS ranked
WHERE rn=1;
~~~

sẽ chọn revision cuối **trong ngày 09/12**, có thể khác current revision cross-day. Đó không phải optimization được phép tự ý. Nếu business identity **bao gồm business_date**, query có thể đúng; cần explicit grain/contract trước khi đặt filter vào trong window.

### 6.7. `OR` và optional predicates

~~~sql
-- Dễ làm query rộng hơn dự kiến, và có thể
-- tạo generic plan kém chọn lọc.
WHERE (tenant_id=:tenant OR :tenant IS NULL)
  AND (business_date=:day OR :day IS NULL)
~~~

Đối với job DQ per-tenant/per-day, **không cho null tenant/day** nếu hợp đồng bắt buộc. Một optional tenant filter còn có thể vô tình quét dữ liệu tenant khác, gây privacy/access risk. Nếu có giao diện đa bộ lọc, dùng query builder với **allowlisted fields/operators** và parameter binding; tách SQL templates cho các patterns phổ biến khi cần benchmark.

### 6.8. Cẩn thận `WHERE` với `LEFT JOIN`

~~~sql
-- Sai cho tìm rows thiếu parent: filter ở WHERE
-- biến left join thành tác động giống inner join.
SELECT c.logical_event_id
FROM dq_raw_events AS c
LEFT JOIN dq_expected_keys AS p
  ON p.tenant_id=c.tenant_id
 AND p.source_system=c.source_system
 AND p.business_date=c.business_date
 AND p.logical_event_id=c.logical_event_id
WHERE c.business_date=DATE '2026-12-09'
  AND c.tenant_id='A'
  AND p.logical_event_id='E101';
~~~

Nếu mục tiêu tìm **extra actual keys** không có expected parent, dùng:

~~~sql
SELECT DISTINCT c.logical_event_id
FROM dq_raw_events AS c
LEFT JOIN dq_expected_keys AS e
  ON e.tenant_id=c.tenant_id
 AND e.source_system=c.source_system
 AND e.business_date=c.business_date
 AND e.logical_event_id=c.logical_event_id
WHERE c.business_date=DATE '2026-12-09'
  AND c.tenant_id='A'
  AND c.source_system='CHECKOUT'
  AND e.logical_event_id IS NULL;
~~~

Không đẩy filter `e.logical_event_id='E101'` xuống `WHERE` khi mục tiêu là giữ missing side; điều kiện parent **chọn matched rows** nên đặt trong `ON`/CTE theo ngữ nghĩa. Cho completeness, bắt đầu từ **expected set** rồi `LEFT JOIN actual` hoặc `NOT EXISTS` để biết missing keys; đừng bắt đầu từ actual set và hy vọng tìm được missing.

## 7. Chỉ mục B-tree: thứ tự khóa và selectivity

### 7.1. B-tree hỗ trợ equality, range và order

~~~sql
CREATE INDEX dq_raw_scope_event_idx
ON dq_raw_events (
  tenant_id,
  source_system,
  business_date,
  logical_event_id,
  source_revision DESC
);
~~~

Index trên partitioned parent được biểu diễn thành các indexes tương ứng ở child partitions trong PostgreSQL. Khi triển khai vào hệ thống thật, tạo index trên parent có thể cần lock/DDL choreography; một số cách tạo index concurrently trên parent partitioned có hạn chế, phải kiểm version/operational procedure.

Query:

~~~sql
SELECT logical_event_id,source_revision
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY logical_event_id,source_revision DESC;
~~~

có equality trên leading columns và ordering phù hợp với phần cuối index; planner **có thể** chọn index scan tùy cardinality/table size/cost. Việc index tồn tại không ép PostgreSQL dùng index.

### 7.2. Composite index theo *workload*, không phải số trường càng nhiều càng tốt

| Workload | Index candidate | Lý do |
| --- | --- | --- |
| Lookup một logical event trong tenant/day | `(tenant_id,source_system,business_date,logical_event_id)` | Equality predicates. |
| Quality report tất cả tenants trong một day | `(business_date,tenant_id,source_system)` hoặc partition seq scan | Ngày làm leading key; thứ tự index khác. |
| Check late arrivals theo ingestion instant | `(business_date,ingested_at)` hoặc BRIN tùy tương quan | Scope business_date + time range. |
| Latest revision within business identity | `(...,logical_event_id,source_revision DESC)` | Giảm sort khi pattern phù hợp. |
| Referential lookup by external parent key | `(tenant_id,parent_id,valid_from)` trên dimension | Hỗ trợ equality và temporal range. |

Một index có leading `tenant_id` có thể không phù hợp với query **chỉ theo ngày** trên tất cả tenants. Do partitioning ngày, query có thể vẫn nhanh nhờ pruning + seq scan. Index cần được đo theo **top expensive DQ queries**, không tạo một index cho mỗi SQL.

### 7.3. B-tree không làm mọi aggregation trở thành O(1)

`COUNT(*)`, `COUNT(DISTINCT)`, percentile hoặc group-by trên hàng triệu keys thường vẫn cần đọc nhiều index entries/heap pages. Một index không có sẵn “count exact theo tenant/day luôn cập nhật” trừ khi dùng **summary/aggregate state** được quản trị nhất quán. Chỉ mục giảm truy cập thừa, không tự miễn chi phí kiểm mọi record cần kiểm.

### 7.4. Tác dụng phụ với ingestion

Mỗi record insert/update phải duy trì các indexes tương ứng; indexes rộng/đụng nhiều cột tăng storage, WAL/I/O, vacuum và autovacuum pressure. DQ rule có thể nhanh hơn, nhưng ingestion SLA lại trễ. Luôn đo **end-to-end pipeline**, không benchmark riêng query SELECT.

## 8. Partial, expression, covering và BRIN indexes

### 8.1. Partial index cho tập lỗi hiếm

Nếu rule `PAID amount_minor < 0` áp dụng thường xuyên, row lỗi rất hiếm:

~~~sql
CREATE INDEX dq_negative_paid_idx
ON dq_raw_events (
  tenant_id,source_system,business_date,logical_event_id
)
WHERE event_type='PAID' AND amount_minor < 0;

SELECT logical_event_id,amount_minor
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND event_type='PAID'
  AND amount_minor < 0;
~~~

Index chứa chỉ các rows phù hợp predicate; trên nguồn có violation hiếm, access có thể rẻ. **Nhưng nếu cần đo denominator toàn bộ eligible PAID events**, chỉ index lỗi **không đủ** để tính eligible count; phải có phép đo độc lập/scan hoặc summary đáng tin. Partial index còn tăng write maintenance khi rows chuyển trạng thái.

### 8.2. Partial index phải có predicate PostgreSQL suy ra được

~~~sql
-- Index dành cho event_type='PAID' và amount_minor<0
-- KHÔNG chắc được dùng cho:
SELECT logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND event_type=$$PAID$$
  AND amount_minor < 10;
~~~

Điều kiện `amount_minor < 10` **không hàm ý** `amount_minor < 0`, nên index partial không thể tự bao phủ mọi records cần thiết. Tương tự, generic plan với parameter `amount_minor < ?` có thể không suy ra partial-index predicate tại planning time. Cần so `EXPLAIN` dưới parameter/workload thực, không bật ép index tùy tiện.

### 8.3. Expression index và canonicalization

Nếu business contract thật sự dùng lowercase email chuẩn hóa:

~~~sql
CREATE INDEX dq_lower_event_type_idx
ON dq_raw_events (
  tenant_id,source_system,business_date,
  lower(event_type)
);

SELECT COUNT(*)
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND lower(event_type)='paid';
~~~

Đây chỉ là ví dụ kỹ thuật về expression index. Với data quality validity, nếu contract quy định enum **case-sensitive** `PAID`, tự lower để tính PASS có thể che bản ghi sai `paid`. Expression index phải phục vụ **canonicalization policy được phê duyệt**, không tự đổi định nghĩa “hợp lệ”.

### 8.4. Covering index với INCLUDE

~~~sql
CREATE INDEX dq_scope_amount_include_idx
ON dq_raw_events (
  tenant_id,source_system,business_date,logical_event_id
)
INCLUDE (amount_minor,currency);
~~~

Một `Index Only Scan` có thể tránh heap fetch cho query chỉ cần các cột đã nằm trong index, **nếu visibility map hỗ trợ**. Dữ liệu mới ingest/update mạnh thường chưa all-visible; `Heap Fetches` vẫn có thể lớn. INCLUDE tăng kích thước index và chi phí writes; có thể không phù hợp amount/currency nhạy cảm nếu index có quyền/copy rộng.

### 8.5. BRIN cho cột vật lý tương quan với thứ tự lưu

~~~sql
CREATE INDEX dq_raw_ingested_brin_idx
ON dq_raw_events
USING BRIN (ingested_at);
~~~

BRIN nhỏ gọn khi `ingested_at` tăng gần theo thứ tự vật lý trong từng partition lớn, hỗ trợ bỏ qua page ranges. Nhưng với nhiều backfill, late data, updates, hoặc records xen kẽ, correlation giảm và BRIN có thể đọc thừa. BRIN có thể lossy và recheck rows; không phù hợp mọi selective lookup by logical ID. Test `BUFFERS`/`Rows Removed by Index Recheck` và trạng thái summarization.

### 8.6. Unique index khác DQ uniqueness

Đặt `UNIQUE (business_date,tenant_id,source_system,logical_event_id)` trên **raw receipts** là sai nếu source được phép gửi exact retries hoặc revisions; nó chặn dữ liệu cần được quan sát/đối soát. Có thể đặt unique constraint trên bảng **current accepted decisions** với grain được phê duyệt; raw append-only giữ bản gốc/receipt và DQ uniqueness đánh giá duplicate business effects riêng.

## 9. Đọc execution plan đúng cách

### 9.1. EXPLAIN và EXPLAIN ANALYZE

~~~sql
-- Chỉ ước lượng, không thực thi SELECT.
EXPLAIN (VERBOSE, COSTS, SETTINGS)
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date=DATE '2026-12-09'
  AND tenant_id='A'
  AND source_system='CHECKOUT';

-- Thực sự chạy SELECT, chỉ trong lab/đã đánh giá tải.
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date=DATE '2026-12-09'
  AND tenant_id='A'
  AND source_system='CHECKOUT';
~~~

`EXPLAIN ANALYZE` **thực thi câu SQL**; với `INSERT/UPDATE/DELETE` cũng có side effects trừ khi bảo vệ bằng transaction rồi rollback. Không chạy trên production như thể đó là dry run.

### 9.2. Các nodes nên hiểu

| Node/thuộc tính | Ý nghĩa và cảnh báo |
| --- | --- |
| `Seq Scan` | Đọc tuần tự pages, thường tốt nếu tỷ lệ đọc cao. |
| `Index Scan` | Dùng index, có thể cần heap fetch. |
| `Index Only Scan` | Có thể tránh heap nhờ visibility map; xem `Heap Fetches`. |
| `Bitmap Index/Heap Scan` | Gom kết quả index rồi đọc heap theo page. |
| `Append` / `Parallel Append` | Kết hợp scans partitions; xem partitions thực đọc. |
| `Subplans Removed` | Runtime-startup pruning với một số tham số. |
| `Hash Join` | Có hash table, cần theo dõi memory/batches/spills. |
| `Merge Join` | Hữu ích với sorted inputs, có thể phát sinh Sort. |
| `Nested Loop` | Tốt với outer nhỏ/index lookup, tệ nếu inner scan lặp nhiều. |
| `HashAggregate` | Tổng hợp nhóm bằng hash, có thể spill. |
| `GroupAggregate` | Nhóm trên dữ liệu sorted/index-order. |
| `Sort Method: external merge` | Phải sort trên đĩa, có thể tốn I/O. |
| `Rows Removed by Filter` | Rows bị đọc rồi mới lọc; có thể scan thừa. |
| `Buffers: shared hit/read` | Pages trong cache/đĩa, không đồng nhất số disk reads vật lý. |
| `estimated vs actual rows` | Chênh lệch lớn cho thấy stats/skew/correlation vấn đề. |

Trong fixture 7 rows, `Seq Scan` trên một child partition có thể nhanh hơn index. **Chỉ có index không đồng nghĩa planner phải dùng index**; không ép plan để lấy một hình ảnh giải thích đẹp.

### 9.3. Xác minh pruning

1. Ghi child relations trong plan, không chỉ tên parent.
2. Với filter `business_date=2026-12-09`, kiểm chỉ `dq_raw_20261209` được đọc.
3. So query chỉ lọc `ingested_at` mà không lọc partition key: pruning có thể không giúp.
4. Kiểm parameter types và custom/generic plan, startup/runtime pruning.
5. Theo dõi default partition, late data và partitions không có bounds.
6. So planning/execution time và buffer reads trên cùng frozen snapshot.

### 9.4. Cardinality estimates và stale statistics

Planner ước lượng 100 rows nhưng thực tế 10 triệu rows ngày sale peak có thể chọn nested loop quá đắt. Cần:

- `ANALYZE` partitions mới/backfill và các bảng dimension.
- Theo dõi stats freshness, skew và correlated predicates.
- Cân nhắc extended statistics theo tenant/source/date khi phù hợp.
- Kiểm input/output cardinality từng join, nhất là tenant join bị thiếu.
- Không tăng `work_mem` đại trà để che scan scope sai.

### 9.5. Ví dụ đo trên fixture

~~~sql
ANALYZE dq_raw_events;
ANALYZE dq_source_manifest;
ANALYZE dq_expected_keys;

EXPLAIN (ANALYZE, BUFFERS)
SELECT logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND event_type='PAID'
  AND amount_minor < 0;
~~~

Kỳ vọng tìm `E103`. Không gán benchmark tốc độ trên fixture vài rows; cần dữ liệu synthetic đủ lớn và workload representative, bao gồm cache lạnh/ấm và concurrency.

## 10. Completeness: tối ưu phải bắt đầu từ expected

### 10.1. Anti-join phát hiện missing business keys

~~~sql
WITH expected AS (
  SELECT tenant_id,source_system,business_date,logical_event_id
  FROM dq_expected_keys
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
),
actual AS (
  SELECT DISTINCT
    tenant_id,source_system,business_date,logical_event_id
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
)
SELECT e.logical_event_id
FROM expected AS e
WHERE NOT EXISTS (
  SELECT 1
  FROM actual AS a
  WHERE a.tenant_id=e.tenant_id
    AND a.source_system=e.source_system
    AND a.business_date=e.business_date
    AND a.logical_event_id=e.logical_event_id
)
ORDER BY e.logical_event_id;
~~~

Kỳ vọng **0 missing keys**. Scan actual có date predicate hỗ trợ pruning; index expected unique key và raw scope index có thể giúp lookup. Quan trọng: **expected keys độc lập** với raw data; query không mất đối tượng nguồn im lặng.

### 10.2. Extra keys cũng là sai khác

~~~sql
WITH expected AS (
  SELECT tenant_id,source_system,business_date,logical_event_id
  FROM dq_expected_keys
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
),
actual AS (
  SELECT DISTINCT
    tenant_id,source_system,business_date,logical_event_id
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
),
missing AS (
  SELECT * FROM expected
  EXCEPT SELECT * FROM actual
),
extra AS (
  SELECT * FROM actual
  EXCEPT SELECT * FROM expected
)
SELECT 'MISSING' AS problem,*
FROM missing
UNION ALL
SELECT 'EXTRA' AS problem,*
FROM extra
ORDER BY problem,logical_event_id;
~~~

Kỳ vọng 0 rows. Chỉ đếm `expected=6,actual=6` có thể che một missing và một extra bù nhau. `COUNT(DISTINCT)` giúp số lượng logical IDs, **không tự chứng minh keyset equality**.

### 10.3. Không có rows vẫn phải được giám sát

Nếu `GROUP BY tenant,source,date` trực tiếp từ raw, tenant C không có rows nên biến mất. Thêm **expected scope grid**:

~~~sql
CREATE TEMP TABLE dq_expected_scopes (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY (tenant_id,source_system,business_date)
);

INSERT INTO dq_expected_scopes VALUES
 ('A','CHECKOUT',DATE '2026-12-09',TRUE),
 ('A','CHECKOUT',DATE '2026-12-10',TRUE),
 ('B','CHECKOUT',DATE '2026-12-10',TRUE),
 ('C','CHECKOUT',DATE '2026-12-09',TRUE),
 ('D','CHECKOUT',DATE '2026-12-09',TRUE);

WITH observed AS (
  SELECT tenant_id,source_system,business_date,
         COUNT(DISTINCT logical_event_id) AS observed_keys
  FROM dq_raw_events
  WHERE business_date >= DATE '2026-12-09'
    AND business_date < DATE '2026-12-11'
  GROUP BY tenant_id,source_system,business_date
)
SELECT s.tenant_id,s.source_system,s.business_date,
       COALESCE(o.observed_keys,0) AS observed_keys,
       m.manifest_state,m.expected_distinct_keys,
       CASE
         WHEN m.manifest_id IS NULL
           THEN 'MISSING_MANIFEST'
         WHEN m.manifest_state <> 'COMPLETE'
           THEN 'PENDING_OR_CHECK_ERROR'
         WHEN m.expected_distinct_keys IS NULL
           THEN 'UNKNOWN_EXPECTED_COUNT'
         WHEN m.expected_distinct_keys=0
           THEN 'COMPLETE_ZERO_REVIEW'
         WHEN COALESCE(o.observed_keys,0)
              =m.expected_distinct_keys
           THEN 'COUNT_MATCH_NEED_KEYSET_CHECK'
         ELSE 'COUNT_MISMATCH'
       END AS scope_state
FROM dq_expected_scopes AS s
LEFT JOIN dq_source_manifest AS m
  ON m.tenant_id=s.tenant_id
 AND m.source_system=s.source_system
 AND m.business_date=s.business_date
LEFT JOIN observed AS o
  ON o.tenant_id=s.tenant_id
 AND o.source_system=s.source_system
 AND o.business_date=s.business_date
WHERE s.required
ORDER BY s.business_date,s.tenant_id;
~~~

Kỳ vọng `C/09=PENDING_OR_CHECK_ERROR` và `D/09=MISSING_MANIFEST`. Cả hai có 0 observed rows nhưng **không** được hiểu là 100% completeness. `COUNT_MATCH` là bước sàng lọc, không nâng thành `PASS` khi chưa kiểm keysets, snapshots và manifest validity.

### 10.4. Measurement states phải được giữ

| Trạng thái | Ý nghĩa và hành động |
| --- | --- |
| `COMPLETE/PASS` | Mọi required scope đã đo đầy đủ và đạt rule. |
| `COMPLETE/FAIL` | Violation được đo đủ theo scope. |
| `PARTIAL_WITH_CONFIRMED_FAIL/FAIL` | Có lỗi chắc chắn nhưng total count chưa biết. |
| `PENDING/UNKNOWN` | Chờ source/window/manifest finality. |
| `CHECK_ERROR/UNKNOWN` | Checker, DB, permission hoặc reference unavailable. |
| `MISSING_RESULT/UNKNOWN` | Mandatory rule expected nhưng không có execution. |
| `COMPLETE_ZERO` | Authoritative manifest expected0, actual0; tỷ lệ 0/0 N/A. |

Một phép kiểm sampled/profiling có thể cho `PROVISIONAL` result, **không** mặc nhiên `COMPLETE`. Shortcut dừng sau violation đầu tiên có thể xác nhận FAIL, nhưng **không được** báo tổng 1 nếu chưa quét hết.

### 10.5. Incremental completeness

Nếu source snapshots bất biến, policy không đổi và chỉ một số partitions nhận corrections, có thể re-evaluate các partitions ấy, không quét toàn bộ lịch sử. Cần:

~~~text
manifest/expected source grids complete
immutable source and reference snapshot references
change log identifies every affected business period
late events and backfill covered
policy/reference changes invalidate dependent results
historical evaluated-as-of and SLA preserved
~~~

**Không** chỉ đo partition ingested hôm nay nếu late corrections ảnh hưởng business_date cũ. Nếu reference thay đổi liên quan nhiều periods, dependency-based invalidation phải mở rộng affected set.

## 11. Validity: index cho vi phạm hiếm, scan cho denominator

### 11.1. Error lookup và eligible count là hai phép đo khác nhau

Rule giả lập: **chỉ các events `event_type='PAID'` mới bắt buộc `amount_minor >= 0`**. Trong fixture có 5 distinct PAID IDs và E103 âm.

~~~sql
WITH scoped AS (
  SELECT logical_event_id,event_type,amount_minor
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
),
eligible AS (
  SELECT COUNT(DISTINCT logical_event_id) AS eligible_count
  FROM scoped WHERE event_type='PAID'
),
invalid AS (
  SELECT COUNT(DISTINCT logical_event_id) AS invalid_count
  FROM scoped
  WHERE event_type='PAID' AND amount_minor < 0
)
SELECT e.eligible_count,i.invalid_count,
       ROUND(
         100.0*i.invalid_count
         / NULLIF(e.eligible_count,0),2
       ) AS invalid_pct
FROM eligible AS e CROSS JOIN invalid AS i;
~~~

Kỳ vọng **5 eligible logical IDs, 1 invalid, 20%**. `E101` xuất hiện hai physical receipts nhưng không thành hai eligible business events. Trong production với multiple revisions, phải chọn/kiểm current event revisions và conflicts **trước** khi tính eligible/invalid, không tùy tiện `DISTINCT` để giấu contradictory records.

### 11.2. Khi partial index phù hợp

Index `dq_negative_paid_idx` mục 8 có thể hỗ trợ truy **tập lỗi âm hiếm** để triage/hold. Nhưng query tính **eligible denominator** vẫn cần xem các PAID keys trong scope; một index chỉ chứa violations không thể xác định tổng eligible keys. Không gọi `invalid_count=0` nếu scanning checker chết giữa chừng.

### 11.3. Regex, parse/cast và computed values

~~~sql
-- Ví dụ: một parse rule viết bất cẩn có thể ném exception
-- và dừng cả query thay vì trả finding từng row.
SELECT amount_minor::NUMERIC
FROM dq_raw_events
WHERE business_date=DATE '2026-12-09';
~~~

Với dữ liệu văn bản raw, `CAST(raw_amount AS NUMERIC)` có thể fail khi text không hợp lệ. Cần **safe parsing** hoặc conditional validation theo SQL/Java, ghi typed error codes và `CHECK_ERROR` cho infrastructure failures; không dùng `WHERE raw_amount ~ 'regex'` rồi bỏ những records không match khỏi denominator. Một expression index trên canonicalized field chỉ hợp lệ nếu canonicalization được business contract chấp thuận.

### 11.4. Predicate pushdown với nullable fields

Quy tắc `field NOT NULL` cần so **null_count / all eligible keys**, không chỉ quét `WHERE field IS NOT NULL` và tuyên dữ liệu đạt. Đặt predicates sao cho:

~~~text
Step 1: determine eligible population from business contract
Step 2: count/verify missing and invalid among eligible keys
Step 3: store outcome and coverage
Step 4: optionally expose sampled invalid case refs
~~~

Index null-only (partial) có thể tăng tốc finding retrieval, nhưng không thay nguyên tắc trên.

## 12. Uniqueness: tránh đánh đồng receipt retries với business duplicates

### 12.1. Đếm exact retries theo revision/fingerprint

~~~sql
SELECT tenant_id,source_system,business_date,
       logical_event_id,source_revision,
       payload_fingerprint,
       COUNT(*) AS physical_receipts
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,business_date,
         logical_event_id,source_revision,
         payload_fingerprint
HAVING COUNT(*)>1;
~~~

Kỳ vọng E101/revision1/fingerprint fp-101 có 2 physical receipts. Có thể là **idempotent retry**, không tự là duplicate payment/billing effect. Cần business operation ledger hoặc provider evidence để xác nhận side effect trùng.

### 12.2. Conflicting same-revision payload

~~~sql
SELECT tenant_id,source_system,business_date,
       logical_event_id,source_revision,
       COUNT(DISTINCT payload_fingerprint)
         AS distinct_payload_versions
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,business_date,
         logical_event_id,source_revision
HAVING COUNT(DISTINCT payload_fingerprint)>1;
~~~

Kỳ vọng 0 rows. Nếu hai receipts cùng key/revision có fingerprint khác, **không chọn tùy tiện “last receipt wins”**; HOLD/quarantine conflict và ghi evidence. Index có thể hỗ trợ grouping/sorting, nhưng không thay business decision.

### 12.3. Chọn current revision khi đã xác minh không có conflicts

~~~sql
WITH scoped AS (
  SELECT *
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
)
SELECT DISTINCT ON (
  tenant_id,source_system,business_date,logical_event_id
)
  tenant_id,source_system,business_date,
  logical_event_id,source_revision,
  amount_minor,currency,event_type
FROM scoped
ORDER BY tenant_id,source_system,business_date,
         logical_event_id,source_revision DESC,
         ingested_at DESC,receipt_id DESC;
~~~

Kỳ vọng 6 current IDs. Việc chọn `receipt_id` khi cùng revision/fingerprint giúp deterministic fixture, **không cho phép** che conflicting same-revision payload. Nếu business grain là global event ID xuyên ngày, query đã lọc ngày này không xác định *global current*.

### 12.4. Across-partition uniqueness và business side effects

Một `UNIQUE (business_date,tenant,event_id)` không chặn cùng event ID ở hai ngày. Nếu operation ID phải unique toàn doanh nghiệp, cần **global idempotency/operation ledger** với durable unique constraint theo `(tenant,operation_type,operation_id)`, hoặc kiểm chéo toàn bộ relevant partitions theo retention/contract. Không thể khẳng định “exactly once” cho provider external payment chỉ bằng PostgreSQL/Kafka dedup nếu transaction boundaries không cùng một atomic commit.

### 12.5. Memory và nhóm dữ liệu

Khi grouping hàng trăm triệu rows:

- Giới hạn tenant/source/date khi business contract cho phép.
- Index phù hợp `GROUP BY`/`ORDER BY` có thể giảm sort, nhưng không miễn đọc cần thiết.
- Nếu dedup toàn bộ across partitions, không được tính distinct từng partition rồi cộng khi IDs có thể xuất hiện ở nhiều partitions.
- Khi có large hash aggregate/spill, đo `temp read/written`, memory và cardinality.
- Với exact business duplicate checks, approximate distinct estimate thường **không đủ** để làm critical hard gate.

## 13. Accuracy: đối soát trên cùng key và monetary context

### 13.1. Authoritative reference độc lập

~~~sql
CREATE TEMP TABLE dq_amount_ledger (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  logical_event_id TEXT NOT NULL,
  expected_amount_minor BIGINT NOT NULL,
  expected_currency TEXT NOT NULL,
  ledger_snapshot_id TEXT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,logical_event_id
  )
);

INSERT INTO dq_amount_ledger VALUES
 ('A','CHECKOUT',DATE '2026-12-09','E101',10000,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E102',20000,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E103',-500,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E104',40000,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E105',49000,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E106',60000,'VND','LEDGER-R1');
~~~

Ledger cho E105 là 49.000 minor units, trong khi source có 50.000; đây là **fixture accuracy mismatch**, không phải sự cố thanh toán thật.

### 13.2. Per-key accuracy, không dựa vào tổng tiền

~~~sql
WITH current_raw AS (
  SELECT DISTINCT ON (
    tenant_id,source_system,business_date,logical_event_id
  )
    tenant_id,source_system,business_date,
    logical_event_id,amount_minor,currency
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
  ORDER BY tenant_id,source_system,business_date,
           logical_event_id,source_revision DESC,
           ingested_at DESC,receipt_id DESC
),
ledger AS (
  SELECT *
  FROM dq_amount_ledger
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
    AND ledger_snapshot_id='LEDGER-R1'
)
SELECT COALESCE(c.logical_event_id,l.logical_event_id)
         AS logical_event_id,
       c.amount_minor,l.expected_amount_minor,
       c.currency,l.expected_currency,
       CASE
         WHEN c.logical_event_id IS NULL THEN 'MISSING_SOURCE'
         WHEN l.logical_event_id IS NULL THEN 'EXTRA_SOURCE'
         ELSE 'AMOUNT_OR_CURRENCY_MISMATCH'
       END AS discrepancy
FROM current_raw AS c
FULL OUTER JOIN ledger AS l
  ON l.tenant_id=c.tenant_id
 AND l.source_system=c.source_system
 AND l.business_date=c.business_date
 AND l.logical_event_id=c.logical_event_id
WHERE c.logical_event_id IS NULL
   OR l.logical_event_id IS NULL
   OR c.amount_minor IS DISTINCT FROM l.expected_amount_minor
   OR c.currency IS DISTINCT FROM l.expected_currency;
~~~

Kỳ vọng chỉ E105 mismatch. `FULL OUTER JOIN` giữ missing và extra; lọc trước theo scope **ở cả hai input CTE**, không đặt `WHERE c.business_date=...` bên ngoài vì sẽ vô tình loại rows chỉ có ở ledger.

### 13.3. Vì sao index không cứu join sai?

Một index tốt trên ledger `(tenant,source,date,event_id)` sẽ giúp join, nhưng nếu quên `tenant_id` trong `ON`, có thể match dữ liệu tenant khác, nhân rows hoặc gây lộ chéo tenant. Nếu so amount của USD và VND bằng một scalar aggregate, kết quả cũng sai dù scan nhanh. **Currency, units, revision, effective date và source/reference snapshot** là một phần khóa semantic của phép kiểm.

## 14. Consistency: temporal join và parent lookup

### 14.1. Bảng reference hiệu lực theo thời gian

~~~sql
CREATE TEMP TABLE dq_event_customer_link (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  logical_event_id TEXT NOT NULL,
  customer_ref TEXT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,logical_event_id
  )
);

INSERT INTO dq_event_customer_link VALUES
 ('A','CHECKOUT',DATE '2026-12-09','E101','C1'),
 ('A','CHECKOUT',DATE '2026-12-09','E102','C2'),
 ('A','CHECKOUT',DATE '2026-12-09','E103','C3'),
 ('A','CHECKOUT',DATE '2026-12-09','E104','C4'),
 ('A','CHECKOUT',DATE '2026-12-09','E105','C5'),
 ('A','CHECKOUT',DATE '2026-12-09','E106','C6');

CREATE TEMP TABLE dq_customer_dim (
  tenant_id TEXT NOT NULL,
  customer_ref TEXT NOT NULL,
  valid_from DATE NOT NULL,
  valid_to DATE NOT NULL,
  segment TEXT NOT NULL,
  PRIMARY KEY (tenant_id,customer_ref,valid_from),
  CHECK (valid_to > valid_from)
);

INSERT INTO dq_customer_dim VALUES
 ('A','C1',DATE '2026-01-01',DATE '2027-01-01','RETAIL'),
 ('A','C2',DATE '2026-01-01',DATE '2027-01-01','RETAIL'),
 ('A','C3',DATE '2026-01-01',DATE '2027-01-01','RETAIL'),
 ('A','C4',DATE '2026-01-01',DATE '2027-01-01','BUSINESS'),
 ('A','C5',DATE '2026-01-01',DATE '2027-01-01','RETAIL');

CREATE INDEX dq_dim_tenant_customer_valid_idx
ON dq_customer_dim (tenant_id,customer_ref,valid_from);
~~~

Customer C6 vắng mặt có chủ đích. Mục tiêu là xác định parent `MISSING/PENDING` theo reference snapshot finality; không mặc định C6 là customer không tồn tại thực tế.

### 14.2. Temporal join giữ missing parent

~~~sql
WITH current_keys AS (
  SELECT DISTINCT
    tenant_id,source_system,business_date,logical_event_id
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
)
SELECT e.logical_event_id,l.customer_ref,
       COUNT(d.customer_ref) AS matched_parent_versions,
       CASE
         WHEN COUNT(d.customer_ref)=0
           THEN 'UNRESOLVED_PARENT'
         WHEN COUNT(d.customer_ref)=1
           THEN 'MATCHED'
         ELSE 'AMBIGUOUS_PARENT_OVERLAP'
       END AS result
FROM current_keys AS e
LEFT JOIN dq_event_customer_link AS l
  ON l.tenant_id=e.tenant_id
 AND l.source_system=e.source_system
 AND l.business_date=e.business_date
 AND l.logical_event_id=e.logical_event_id
LEFT JOIN dq_customer_dim AS d
  ON d.tenant_id=l.tenant_id
 AND d.customer_ref=l.customer_ref
 AND e.business_date>=d.valid_from
 AND e.business_date<d.valid_to
GROUP BY e.logical_event_id,l.customer_ref
ORDER BY e.logical_event_id;
~~~

Kỳ vọng E101–E105 `MATCHED`, E106 `UNRESOLVED_PARENT`. Nếu reference C1 có two overlapping validity intervals, count >1 và result `AMBIGUOUS_PARENT_OVERLAP`. Không “tối ưu” bằng `INNER JOIN` khiến E106 biến mất; khi đó query chạy ít rows hơn nhưng bỏ sót chính vi phạm cần đo.

### 14.3. Chọn index cho reference join

Khi join theo `tenant_id, customer_ref` equality và `valid_from <= business_date < valid_to`, B-tree `(tenant_id,customer_ref,valid_from)` hỗ trợ lookup prefix/range; `valid_to` thường được kiểm như residual predicate. Với temporal ranges lớn/overlap checks, range type + GiST có thể phù hợp nếu schema và extension/ops đã được review. Không tạo GiST index chỉ vì có temporal data: benchmark actual join pattern và maintenance cost trước.

### 14.4. Tách pending reference khỏi confirmed orphan

Nếu customer dimension chưa đạt source finality, E106 chỉ là `PENDING_REFERENCE`. Sau finality được xác nhận và customer vẫn vắng theo contract, mới có thể `CONSISTENCY_FAIL`. Index và pruning nhanh **không cấp quyền kết luận source đã complete**; manifest/heartbeat/allowed lateness là evidence độc lập.

## 15. Timeliness: hai cột thời gian không hoán đổi được

### 15.1. Event time, ingestion time, business date và deadline

~~~text
occurred_at         thời điểm nghiệp vụ phát sinh
ingested_at         thời điểm hệ thống nhận receipt
business_date       lịch nghiệp vụ dùng cho đánh giá
source_published_at nguồn công bố snapshot/manifest
evaluated_at        phép kiểm hoàn thành
published_at        snapshot được đưa vào serving
business_deadline   thời điểm consumer cần usable data
~~~

Một rule timeliness có thể chọn `ingested_at - occurred_at` để đo transport lag, nhưng completeness theo `business_date` lại dựa vào toàn bộ expected current keys. Không đổi hai phép đo vì index một cột sẵn có.

### 15.2. Tìm late arrivals trong đúng business partition

~~~sql
SELECT logical_event_id,
       occurred_at,ingested_at,
       EXTRACT(
         EPOCH FROM (ingested_at - occurred_at)
       ) AS ingestion_lag_seconds
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND ingested_at > occurred_at + INTERVAL '10 minutes'
ORDER BY ingested_at;
~~~

Kỳ vọng E106 là late arrival (khoảng **15 giờ 5 phút**). Một exact retry E101 đến sau 6 phút không thành 2 distinct late business operations. Rule cần xác định đo **first successful arrival**, **last retry** hay **current revision arrival** để chọn dòng tương ứng.

### 15.3. Những nguồn hoàn toàn im lặng

Consumer lag=0 trên Kafka không chứng minh producer đã gửi đủ sự kiện; nó chỉ nói consumer bắt kịp offsets đã có. Tương tự, last ingestion timestamp gần hiện tại không chứng minh tất cả source partitions ready. Cần expected source heartbeat/manifest registry và **window finality**.

### 15.4. Historical SLA khi backfill

Giả sử deadline usable data cho ngày 09 là 08:00 ngày 10. Job tạo corrected snapshot lúc 09:30 và kiểm đạt tất cả DQ rules. **Current correctness** có thể PASS, nhưng **on-time at original deadline** vẫn FAIL/trễ 90 phút. Không sửa `published_at` hay `ready_at` lịch sử thành `occurred_at` chỉ để dashboard đẹp.

### 15.5. Index theo một đồng hồ không tự phục vụ đồng hồ khác

BRIN `ingested_at` có thể tốt cho nhận event mới nhất; index B-tree/partition `business_date` tốt cho backfill theo kỳ. Khi query tính lateness trên mọi periods, có thể cần quét nhiều partitions hoặc dùng **precomputed approved DQ metrics**, nhưng điều đó cần sự nhất quán khi late/correction events xuất hiện.

## 16. Data profiling, statistics và chi phí aggregate

### 16.1. Full scan có khi là bắt buộc

Nếu mục tiêu là xác định **chính xác số distinct customer IDs** trong cả partition, `COUNT(DISTINCT)` hoặc một cơ chế exact tương đương phải xử lý đủ population. Index có thể giảm chi phí sorting/heap fetch, nhưng không cung cấp một con số exact tự động với giá O(1).

~~~sql
SELECT
    event_type,currency,
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT logical_event_id) AS logical_ids,
    COUNT(*) FILTER (WHERE amount_minor < 0)
      AS physical_negative_rows
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY event_type,currency
ORDER BY event_type,currency;
~~~

**Các counts khác grain không thể thay nhau**: physical-negative=1 ở fixture; logical invalid may also=1, nhưng trong dữ liệu có retries một negative operation lặp có thể tạo physical-negative>distinct-invalid. Một group theo currency/event_type vẫn có nguy cơ phân mảnh privacy hoặc bị lệch nếu same logical ID có conflicting revisions.

### 16.2. Approximate metrics chỉ khi policy cho phép

Sampling, approximate distinct và sketch-based metrics có ích cho **exploratory profiling/drift** trên dữ liệu lớn. Nhưng:

- Báo rõ `estimate`, sampling method, error bound/assumptions, population coverage và version.
- Không đưa approximate metrics vào critical **must-have-exact** uniqueness/payment gates mà không có chính sách riêng.
- Nếu source scope không hoàn chỉnh hoặc sampler lỗi, `UNKNOWN` vẫn phải được ghi.
- Không tự cộng distinct counts của partitions nếu logical IDs có thể xuất hiện ở nhiều partitions.
- Sampled error cases không phải mẫu số toàn bộ violations.

### 16.3. Statistics để planner chọn đường đi, không làm rule thành đúng

`ANALYZE` cập nhật thống kê cho planner. Nó **không xác nhận data quality** và không thay thế authoritative source manifest. `pg_stats` cho các ước lượng phân bố/correlation, không phải evidence exact distinct business effects. Kiểm stats sau bulk insert, backfill hoặc skew changes; tránh giả định một query chạy nhanh hôm qua sẽ chạy nhanh trong ngày peak.

### 16.4. Privacy cũng là một phần performance design

Một index chứa email/phone/account, một `INCLUDE` trên raw PII hoặc top-N profiling values tạo thêm bản sao dữ liệu nhạy cảm trong storage/backups. Chỉ xây index trên fields cần và được phép, có retention, ACL, encryption và deletion workflows phù hợp. Không log EXPLAIN SQL literals hay raw parameters của các record nhạy cảm vào shared diagnostics.

## 17. Java 17+: truy vấn DQ an toàn với PreparedStatement

### 17.1. Bind giá trị, không ghép SQL từ input

**Sai:**

~~~java
// SAI: SQL injection, optional tenant scope nguy hiểm.
String sql = "SELECT * FROM dq_raw_events WHERE tenant_id='"
    + userTenant + "' AND business_date='"
    + day + "'";
~~~

Một repository nhỏ có typed `Scope`, parameterized predicates và tách physical/logical counts:

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.Objects;

public final class DqScopeRepository {
    private DqScopeRepository() {}

    public record Scope(
            String tenantId,
            String sourceSystem,
            LocalDate businessDate) {
        public Scope {
            if (tenantId == null || tenantId.isBlank()
                    || sourceSystem == null
                    || sourceSystem.isBlank()
                    || businessDate == null) {
                throw new IllegalArgumentException(
                    "DQ scope requires tenant, source, date");
            }
        }
    }

    public record ScopeCounts(
            long physicalReceipts,
            long distinctLogicalIds) {
        public ScopeCounts {
            if (physicalReceipts < 0 || distinctLogicalIds < 0
                    || distinctLogicalIds > physicalReceipts) {
                throw new IllegalArgumentException(
                    "Impossible scope counts");
            }
        }
    }

    public static ScopeCounts measureObserved(
            Connection connection, Scope scope)
            throws SQLException {
        Objects.requireNonNull(connection);
        Objects.requireNonNull(scope);

        final String sql = """
            SELECT COUNT(*) AS physical_receipts,
                   COUNT(DISTINCT logical_event_id)
                       AS distinct_logical_ids
            FROM dq_raw_events
            WHERE tenant_id = ?
              AND source_system = ?
              AND business_date = ?
            """;
        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setString(1, scope.tenantId());
            statement.setString(2, scope.sourceSystem());
            statement.setDate(
                3, Date.valueOf(scope.businessDate()));
            statement.setQueryTimeout(30);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                        "Count query returned no result");
                }
                return new ScopeCounts(
                    rs.getLong("physical_receipts"),
                    rs.getLong("distinct_logical_ids"));
            }
        }
    }
}
~~~

**Quan trọng:** `measureObserved` chỉ đo **observed rows**. Nó **không được trả PASS chỉ vì observed=expected count**; caller phải xác minh manifest, exact keyset, required rules, pinned snapshots và source finality. Nếu `SQLException`, ghi `CHECK_ERROR/UNKNOWN`, **không** trả zero. Tenant scope phải được kiểm bằng trusted authorization context, không chỉ chuỗi do client cung cấp.

### 17.2. Parameter binding không tự bảo đảm plan tốt

`PreparedStatement` có thể dùng custom/generic plans tùy driver/server, config và tần suất execute. Với tenant skew hoặc partial-index predicates, generic plan có thể khác custom plan. Benchmark bằng đúng JDBC driver, bind types và representative tenant sizes. **Không** thay parameter binding bằng string interpolation chỉ để “đạt index”.

### 17.3. Bẫy N+1 queries

Một loop qua một triệu logical events và chạy `SELECT parent` mỗi event tạo một triệu database round trips. Có thể thay bằng:

- Một set-based `LEFT JOIN`/`NOT EXISTS` theo full business scope.
- Batching lookups có giới hạn và bind parameters.
- Pinned reference snapshots và indexes theo tenant/as-of.
- Kiểm join cardinality và snapshot consistency sau khi rewrite.

Set-based query nhanh hơn nhưng nếu quên tenant trong `ON` thì vẫn gây cross-tenant fanout hoặc rò dữ liệu.

## 18. Java: keyset pagination, cursor và giới hạn bộ nhớ

### 18.1. OFFSET lớn có thể phải bỏ qua rất nhiều rows

~~~sql
SELECT logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY logical_event_id
OFFSET 1000000 LIMIT 500;
~~~

Khi cần xử lý theo pages, **keyset pagination** thường có lợi:

~~~sql
-- Cursor "E103" là ví dụ synthetic.
SELECT DISTINCT logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND logical_event_id > 'E103'
ORDER BY logical_event_id
LIMIT 500;
~~~

Đây chỉ là retrieval một page, **không phải** toàn bộ DQ measurement. Nếu source thay đổi giữa pages, có thể gặp gaps/duplicates; dùng frozen snapshot hoặc transaction isolation phù hợp. Nếu identity là composite, cursor phải chứa **tất cả order keys**.

### 18.2. Java 17: truy xuất keyset bằng hai SQL templates cố định

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class DqKeysetPages {
    private DqKeysetPages() {}

    public static List<String> readPage(
            Connection connection,
            DqScopeRepository.Scope scope,
            String afterId,
            int pageSize) throws SQLException {
        if (pageSize < 1 || pageSize > 1000) {
            throw new IllegalArgumentException(
                "pageSize must be in [1,1000]");
        }
        if (afterId != null && afterId.isBlank()) {
            throw new IllegalArgumentException(
                "Cursor cannot be blank");
        }

        final String base = """
            SELECT DISTINCT logical_event_id
            FROM dq_raw_events
            WHERE tenant_id=?
              AND source_system=?
              AND business_date=?
            """;
        final String sql = base
            + (afterId == null
                ? " ORDER BY logical_event_id LIMIT ?"
                : " AND logical_event_id > ?"
                  + " ORDER BY logical_event_id LIMIT ?");

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {
            ps.setString(1, scope.tenantId());
            ps.setString(2, scope.sourceSystem());
            ps.setDate(3, Date.valueOf(scope.businessDate()));
            int i = 4;
            if (afterId != null) {
                ps.setString(i++, afterId);
            }
            ps.setInt(i,pageSize);
            ps.setQueryTimeout(30);

            List<String> result = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    result.add(rs.getString(1));
                }
            }
            return List.copyOf(result);
        }
    }
}
~~~

`scope` phải được authorize. Business IDs có thể nhạy cảm, không tự log/export. Dùng collation/order ổn định và snapshot cố định khi ghép pages; kiểm đủ số pages. Với exact DQ reconciliation, **set-based anti-join trong database** thường tốt hơn chuyển toàn bộ IDs về JVM.

### 18.3. JDBC fetch size và cursor

`PreparedStatement.setFetchSize(500)` có thể hỗ trợ server-side cursor trong pgJDBC **khi các điều kiện driver được đáp ứng**, ví dụ auto-commit off và forward-only ResultSet. Cân bằng:

~~~text
fetch size vs JVM heap and network round trips
read-only transaction vs consistent snapshot
long transaction vs vacuum bloat and connection pool
query timeout/cancel vs reliable CHECK_ERROR reporting
logging progress without exposing raw business IDs
~~~

Query timeout/connection error phải tạo `CHECK_ERROR/UNKNOWN`, không được xem rows đã stream là PASS toàn tập. Không giữ read transaction quá lâu chỉ vì muốn streaming; cân nhắc query set-based hoặc summaries trước.

### 18.4. Không dùng user input làm SQL identifiers

Prepared statements bind **values**, không bind tên table/column. Khi cần chọn asset, trusted catalog map approved IDs thành fixed SQL templates và kiểm tenant/role/purpose; không nối schema/table/partition names từ HTTP string. Thông thường truy vấn **partitioned parent** và để PostgreSQL tự prune.

## 19. Batch, streaming và revalidation khi dữ liệu thay đổi

### 19.1. Batch theo business date

~~~text
1. Load expected required source/day scopes
2. Verify source manifest and finality
3. Pin raw/reference/policy snapshot versions
4. Evaluate scoped DQ rules (partitioned scans)
5. Reconcile expected->accepted/quarantine/hold
6. Verify mandatory execution registry
7. Promote candidate atomically or HOLD
8. Publish safe metrics with audit evidence
~~~

Nếu một partition/source không gửi data, các jobs khác vẫn có thể exit 0. Không dùng `status=SUCCESS` của những tasks đã chạy để suy toàn batch PASS khi expected inventory chưa đầy đủ.

### 19.2. Streaming event-time window

Với window `[09:00,09:10)`, allowed lateness 5 phút:

~~~text
event_time=09:09, ingested_at=09:12
source manifest/finality still=PENDING
window quality measurement=PENDING/UNKNOWN

after independently verified finality:
  unresolved missing required parent -> FAIL/HOLD
  correction -> new versioned evaluation
~~~

Consumer lag=0 chỉ chứng minh bắt kịp offsets đã nhận, không chứng minh producer gửi đủ events. Watermark không tự là authoritative source manifest.

### 19.3. Corrections thuộc partition cũ

`E106` business date09 nhưng ingest ngày10. Nếu E103 được sửa vào ngày12 vẫn thuộc business_date09, hệ thống phải:

- Route correction về đúng business partition/revision policy.
- Ghi change log và affected partitions.
- Re-evaluate validity/accuracy/uniqueness và downstream products.
- Giữ original deadline `on_time_at_original_deadline` không bị backfill xóa.
- Không dùng stale PASS của old snapshot cho new candidate.

Không chỉ kiểm partition ingested mới nhất vì “đó là dữ liệu hôm nay”.

### 19.4. Materialized metrics và invalidation

Một summary table có grain:

~~~text
tenant/source/business_date/rule_id/rule_version
input_snapshot_id/reference_snapshot_id/policy_version
eligible_count/invalid_count/measurement_state
evaluated_at/checked_as_of/evidence_ref
~~~

giúp dashboard tra cứu nhanh mà không re-scan full raw. Nhưng source/reference/policy đổi phải tạo **new evaluation version**, invalidate hoặc supersede result cũ có audit. Không cộng hai evaluations của cùng một period như hai sự kiện khác nhau. Nếu summary pipeline lỗi, hiển thị `STALE/CHECK_ERROR` thay vì giữ “0 violation”.

### 19.5. Partition maintenance là workload thật

Partition pruning chỉ hữu ích khi quy trình vận hành giữ:

~~~text
future partition creation before next event arrival
default partition monitoring and migration
index creation/attachment and statistics per child
retention/archive process with required legal holds
late-correction and revalidation routing
partition size/skew and row count checks
~~~

Nếu thiếu child partition, insert có thể fail; nếu có default partition, rows không mất nhưng DQ query và pruning có thể diễn biến khác. **Không** xóa default partition/rows vì “không thuộc ngày hiện tại”: cần phân loại và điều tra source contract.

## 20. Benchmark công bằng: correctness trước, tốc độ sau

### 20.1. Tập điều kiện so sánh

Hai queries chỉ được so hiệu năng sau khi chứng minh chúng trả **cùng DQ findings/metrics**, cùng context:

~~~text
workload_id / SQL revision
rule_id / rule_version / policy_version
business identity grain / eligibility
tenant/source/business period
source/reference/expected snapshots
actual data volume and distribution
index/partition layout and statistics age
PostgreSQL/driver versions and settings
concurrent workloads / pool size
cache warmup policy / run count
~~~

Không benchmark query cũ kiểm mọi tenants với query mới chỉ kiểm tenant A; hay query cũ đếm distinct IDs, query mới đếm physical receipts. Đó là **hai phép đo khác nhau**.

### 20.2. Metrics quan trọng

| Metric | Ý nghĩa | Ghi kèm |
| --- | --- | --- |
| `latency_p50/p95/p99` | Phân bố thời gian. | Runs, cache, concurrency. |
| `planning_time` | Chi phí optimizer. | Số partitions, complexity. |
| `execution_time` | Thực thi SQL. | Frozen scope, index/stats. |
| `shared_hit/read_buffers` | Cache/page reads. | Plans và cache assumptions. |
| `temp_read/written` | Sort/hash spill. | Work_mem/workers. |
| `estimated vs actual rows` | Estimate quality. | Stats freshness, skew. |
| `partitions_scanned` | Pruning hiệu quả. | Expected partition set. |
| `CPU/I/O pressure` | Tải toàn hệ thống. | Concurrent workload. |
| `insert throughput` | Chi phí duy trì indexes. | WAL/storage/vacuum. |
| `index/storage growth` | Chi phí dài hạn. | Retention/maintenance. |
| `mandatory_eval_coverage` | Correctness guard. | Expected instances. |
| `source/readiness lateness` | Timeliness sản phẩm. | Original deadline. |

Query giảm từ 20 phút còn 2 phút nhưng khiến ingest trễ 30 phút có thể làm **end-to-end timeliness** tệ hơn. Phải đo từ source expected tới verified usable data, không chỉ SELECT.

### 20.3. Bảng số liệu giả lập để luyện phân tích

**Tất cả giá trị là giả định, chưa đo trên hệ thống:**

| Chỉ số | Thiết kế A | Thiết kế B |
| --- | ---: | ---: |
| Eligible logical IDs | 1.000.000 | 1.000.000 |
| Expected distinct IDs | 1.000.000 | 1.000.000 |
| DQ finding IDs | 1.250 | 1.250 |
| Execution latency p95 | 48 s | 11 s |
| Shared read buffers | 80.000 | 18.000 |
| Ingest throughput | 50k/s | 42k/s |
| Mandatory evaluation coverage | 100% | 100% |

Không chỉ dùng query p95 để kết luận B ưu việt nếu ingest/index cost/replication lag vượt SLO; cần so **exact finding identities/reasons, snapshots và counts**.

### 20.4. Vì sao plan thay đổi giữa tenants?

- Tenant A rất lớn, tenant B rất nhỏ.
- Sale peak làm skew `event_type`, amount, source.
- Corrections dồn vào partitions lịch sử.
- Stats chưa ANALYZE sau bulk ingest.
- JDBC prepared statement chọn generic/custom plan.
- Cold/warm cache và concurrent DDL/autovacuum.
- Work_mem, parallel workers và connection count.
- SCD reference có nhiều validity versions.

Không dùng một tenant nhỏ làm đại diện mọi tenants. Benchmark cohorts theo size, period, corrections và concurrency.

### 20.5. Kiểm exact findings trước benchmark

~~~sql
-- Fixture giả lập hai đầu ra cùng policy/snapshot.
WITH old_findings(event_id,rule_id,error_code) AS (
  VALUES ('E103','PAID_NONNEGATIVE','NEGATIVE_AMOUNT'),
         ('E105','LEDGER_AMOUNT_MATCH','AMOUNT_MISMATCH')
),
new_findings(event_id,rule_id,error_code) AS (
  VALUES ('E103','PAID_NONNEGATIVE','NEGATIVE_AMOUNT'),
         ('E105','LEDGER_AMOUNT_MATCH','AMOUNT_MISMATCH')
),
old_minus_new AS (
  SELECT * FROM old_findings
  EXCEPT SELECT * FROM new_findings
),
new_minus_old AS (
  SELECT * FROM new_findings
  EXCEPT SELECT * FROM old_findings
)
SELECT 'OLD_ONLY' AS side,*
FROM old_minus_new
UNION ALL
SELECT 'NEW_ONLY' AS side,*
FROM new_minus_old;
~~~

Kỳ vọng 0 rows. Production phải so full tenant/source/date/business key/rule version/reason/severity/decision, numeric metrics và measurement coverage. `EXCEPT` là phép so set nên không thấy duplicate multiplicity; cần kiểm counts theo business keys khi duplicates quan trọng.

## 21. Tối ưu nâng cao và những giới hạn phải hiểu

### 21.1. Partition-wise join và aggregate

PostgreSQL có thể tối ưu một số operations theo partitions khi partition keys/cấu trúc tương thích, tùy version/planner settings. Luôn xem `EXPLAIN` để biết có thật sự partition-wise processing. Nếu `DISTINCT` cần uniqueness **global** nhưng ID có thể lặp giữa partitions, `SUM(COUNT(DISTINCT ...))` trên từng partition sẽ double-count. Không thêm date equality giữa hai sources dùng calendars khác nhau chỉ để ép partition-wise join.

### 21.2. Planner pruning khác row-level filtering

Partition pruning loại child relations trước hoặc trong thực thi. Index scan tìm tuples có khả năng match trong child. `Filter` ở executor có thể loại rows **sau khi đã đọc**. Đừng gọi mọi predicate là pruning: xem plan nodes, `Subplans Removed`, children executed và `Rows Removed by Filter`.

### 21.3. Rollups và materialized views

Summary table theo tenant/source/date/rule giúp dashboard nhanh hơn nhưng cần:

- One active evaluated version per scope; snapshot/policy IDs rõ.
- Late correction và reference change làm invalidation.
- Aggregate merge logic đúng với distinct keys/revisions.
- Expected source và rule coverage trong summary.
- `PENDING/CHECK_ERROR/MISSING_RESULT` không bị biến thành 0.
- Access control cho sensitive cohorts/rule names.

### 21.4. Expression/index casts

Một implicit cast có thể làm giảm index efficiency hoặc đổi semantics (text vs date, local timezone vs UTC). Bind đúng types và chuẩn hóa contract. Chỉ tạo expression index khi biểu thức phản ánh business canonicalization được duyệt; đừng lower-case một enum mà valid rule là case-sensitive để làm query “nhanh”.

### 21.5. Parallelism và memory

Parallel scan/aggregate có thể giảm elapsed time trên large partitions, nhưng:

- Work_mem áp cho từng sort/hash operation/worker chứ không phải memory cap chung.
- Tenant skew có thể dồn nhiều rows vào một worker.
- Concurrent queries tranh I/O/CPU với ingest.
- Thêm workers có thể làm throughput tổng giảm.
- Replica lag/primary WAL pressure vẫn ảnh hưởng timeliness.

Cần test concurrency thực tế và budget tài nguyên, không chỉ fastest single query.

### 21.6. Replica lag và snapshot matching

Một `PASS` trên replica ở source snapshot S1 không chứng minh candidate xây từ S2 đạt chất lượng. Evidence phải gắn:

~~~text
source_snapshot_id
reference_snapshot_id
replica_replay_position / lag
manifest_id / checked_at
candidate_output_snapshot_id
rule_policy_version
~~~

Chỉ công nhận evaluation khi replica thật sự có snapshots cần thiết; unknown replay state phải `PENDING/CHECK_ERROR`, không PASS.

## 22. Governance và vận hành hiệu năng DQ

### 22.1. Budget theo loại rule

~~~text
critical prepublish gates:
  exact and mandatory
  HOLD when coverage/measurement uncertain

exploratory profiling:
  approved samples/estimates
  labeled PROVISIONAL with error bounds

postpublish monitoring:
  incremental metrics and summaries
  must preserve freshness/coverage evidence
~~~

Không cắt critical full-scan rule thành sampling rồi giữ `COMPLETE/PASS`. Khi timeout, ghi `CHECK_ERROR`, áp policy HOLD/retry/last-known-good. Không “fail open vì vượt thời gian”.

### 22.2. Change review khi thêm index/partition

Index mới có thể tăng storage/backups, insert WAL, autovacuum cost, replication lag, đổi plans của workload khác, và tạo thêm copies của fields nhạy cảm. Cần ghi:

~~~text
change ID and owner
affected tables/partitions/rules
before/after EXPLAIN and measured workload
index/DDL deployment and lock strategy
write throughput and maintenance cost
rollback plan and regression tests
post-deploy observation window
~~~

Không tạo mọi index trên production theo bài lab; migration phải có quyền và kế hoạch vận hành riêng.

### 22.3. Monitoring không chỉ latency

Những SLI liên quan:

| SLI | Mẫu số/điều kiện |
| --- | --- |
| `dq_gate_latency_p95` | Completed mandatory evaluations đúng scope. |
| `mandatory_rule_coverage` | Expected mandatory instances. |
| `manifest_coverage` | Expected required source/day scopes. |
| `partition_pruning_ratio` | Planned/relevant partitions vs actually scanned, theo workload. |
| `index_hit/read_profile` | Buffer access trong representative queries. |
| `query_timeout_count` | DQ executions lỗi, không phải data FAIL count. |
| `late_partition_recheck_lag` | Corrections→verified re-evaluation. |
| `source_to_usable_lag` | Original business deadline và available verified snapshot. |
| `index_write_amplification` | Write throughput/cost across measured workloads. |
| `plan_regression_rate` | Tested query plans vượt approved budget. |
| `default_partition_backlog` | Rows/scope chưa định tuyến/đã phân loại. |
| `replica_snapshot_lag` | Required snapshot vs replica replay. |

Một truy vấn dưới 200ms vì **không chạy mandatory checker** không phải thành công. Phải hiển thị coverage ngay cạnh latency.

### 22.4. Tránh rò dữ liệu trong kế hoạch và benchmark

EXPLAIN SQL literals, log bind values, APM spans, screenshots và index có thể chứa tài khoản, email, token hoặc sensitive business keys. Dùng synthetic data/opaque IDs và aggregate plan metrics khi chia sẻ; áp least privilege, retention và quyền tenant cho query diagnostics.

## 23. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Thực hành đúng |
| --- | --- | --- |
| Có partition nên mặc định mọi query đều prune. | Broad scans/planning overhead. | Xem actual child scans trong EXPLAIN. |
| Lọc `ingested_at` cho quality theo `business_date`. | Late events bị bỏ. | Giữ business scope, dùng ingest cho latency. |
| Dùng `DATE(ts)` tùy timezone. | Miss partitions/incorrect day. | Typed half-open instants đúng calendar. |
| `BETWEEN ...23:59:59` cho timestamp. | Mất fractional seconds. | `>=start AND <next_start`. |
| Bỏ tenant/source khỏi predicate. | Quét rộng và có thể lộ dữ liệu. | Mandatory scope, trusted auth. |
| Đặt parent filter sai trong `WHERE` sau LEFT JOIN. | Missing children biến mất. | Đặt đúng điều kiện trong `ON` và expected-left. |
| Chọn index theo số cột nhiều nhất. | Tốn write/storage, không được dùng. | Query workload và key order. |
| Cho partial index thay toàn bộ denominator. | Rate sai. | Tính eligible độc lập. |
| `LIMIT 1` để đếm tổng violations. | Partial fail thành “1 error”. | Ghi partial/unknown total. |
| `COUNT(*)` raw như business operation count. | Retry bị tính nhiều. | Stable logical identities và revisions. |
| `UNIQUE` raw table chặn retries hợp lệ. | Mất evidence/source receipts. | DQ dedup/operation ledger riêng. |
| Tính distinct mỗi partition rồi SUM. | Duplicate cross-partition bị bỏ. | Global grain/merge đúng. |
| Thêm index nhưng không ANALYZE/skew review. | Planner chọn plan xấu. | Stats và representative benchmarks. |
| Ép Index Scan cho query chọn nhiều rows. | Random I/O tệ hơn sequential scan. | So actual buffers/time. |
| Dùng stale PASS trên snapshot khác. | Publish dữ liệu chưa kiểm. | Bind rule evaluation to exact snapshot. |
| Tắt checker để đạt SLA. | Monitoring xanh giả. | CHECK_ERROR/HOLD và resource optimization. |
| Chỉ đo SELECT latency. | Ingest/maintenance/SLA tệ hơn. | End-to-end workload benchmark. |
| Read replica lag vẫn coi result current. | Không thấy latest rows. | Snapshot/replay attestation. |
| Không kiểm default partition/backfill. | Dữ liệu kẹt hoặc mất khỏi scope. | Partition lifecycle + metrics. |
| Chạy CI query tìm lỗi nhưng exit0. | Mandatory gate không chặn. | Assertion và propagated nonzero result. |
| Dynamic SQL nối identifier/raw values. | Injection/tenant bypass. | Allowlists và bind values. |
| Shared EXPLAIN chứa raw identifiers. | Privacy leakage. | Redact/opaque refs và policy. |

## 24. Sáu mươi ca kiểm thử ranh giới

Mỗi ca có `test_id, source/reference/policy snapshot, expected scope, data fixture, expected findings/measurement_state, expected plan behavior, evidence`. Thử nghiệm performance cần kết hợp **logic equivalence** và **resource budget**; một test plan đẹp nhưng thiếu business keys phải FAIL.

### 24.1. Nhóm A — Partition, time predicates và pruning (T01–T15)

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T01** | `business_date=09`, có 09/10 child partitions. | Đúng 09 rows, plan prune partition10 nếu khả thi. |
| **T02** | `E106` event/business date09 nhưng ingested_at ngày10. | Check business date09 vẫn tính E106. |
| **T03** | Filter ingest-day09 thay business-date09. | Equivalence FAIL; không gọi performance optimization. |
| **T04** | Khoảng `BETWEEN 00:00 AND 23:59:59`. | Fractional seconds cuối ngày lộ missing; dùng half-open bounds. |
| **T05** | Local date ở vùng DST, cộng cứng 24 giờ. | Không đúng cho ngày 23/25 giờ; convert timezone boundaries. |
| **T06** | Filter `occurred_at::DATE` và session timezone thay đổi. | Có thể đổi scope; require explicit timezone/calendar. |
| **T07** | Partition 2026-12-11 chưa tạo, insert event mới. | Insert failure hoặc default route có alert, không silent drop. |
| **T08** | Default partition có rows out-of-range. | Inventory/backlog/triage, không xóa để làm dashboard đẹp. |
| **T09** | 1.000 daily partitions, rule một ngày. | Verify planning overhead và partition pruning bằng plan. |
| **T10** | Daily rule chạy trên monthly partition. | Có thể đọc nhiều rows; cân nhắc index/độ hạt với benchmark. |
| **T11** | Corrrection ngày09 tới vào ngày12. | Recheck partition ngày09, không chỉ latest ingest partition. |
| **T12** | Cùng event ID xuất hiện trong hai business days. | Không suy global uniqueness từ per-day unique constraint. |
| **T13** | Generic prepared plan không prune như custom plan. | Benchmark plan execution/parameters, không nối SQL literal. |
| **T14** | Query không có partition key, chỉ `tenant_id`. | Có thể scan nhiều partitions; inspect actual plan. |
| **T15** | Partition attach/index maintenance bị thiếu. | Detect missing index/stats/maintenance, gate theo policy. |

### 24.2. Nhóm B — Chỉ mục, optimizer và memory (T16–T30)

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T16** | Composite index tenant/source/date/event; query đủ equality. | Verify planner có candidate index path, đúng output. |
| **T17** | Query chỉ filter date, leading index tenant. | Planner có thể seq scan; đo thay vì ép index. |
| **T18** | Partial index `PAID amount<0`, violations hiếm. | Tăng tốc finding retrieval, denominator vẫn full eligible. |
| **T19** | Query `amount<10` dùng index predicate `amount<0`. | Partial index không bao phủ scope; planner không được giả đủ. |
| **T20** | `INCLUDE(amount,currency)` và visibility map chưa all-visible. | Index Only Scan vẫn có heap fetch; đo thật. |
| **T21** | BRIN ingested_at nhưng heavy backfill random order. | Correlation giảm, recheck nhiều; benchmark B-tree/seq. |
| **T22** | 95% rows của một partition đều eligible. | Seq Scan có thể nhanh hơn index; không đánh giá bằng tên node. |
| **T23** | Stats chưa cập nhật sau 10x growth. | Estimates sai, ANALYZE và rebenchmark. |
| **T24** | Tenant nhỏ benchmark tốt, tenant lớn quá chậm. | Cohort-specific performance and plan checks. |
| **T25** | Sort/HashAggregate spill. | Temp buffers/disk usage cao; kiểm scope/index/memory. |
| **T26** | Thêm 8 indexes làm ingest rate giảm. | Đo end-to-end freshness/write amplification. |
| **T27** | Duplicate SCD parent khiến join nhân output. | Row fanout FAIL, không chỉ benchmark latency. |
| **T28** | `Index Only Scan` báo many Heap Fetches. | Không giả index covers physical I/O. |
| **T29** | Planner chọn Nested Loop 10M outer rows. | Kiểm estimates/index/statistics, không chỉ work_mem. |
| **T30** | Nhiều workers tăng latency hệ thống do concurrency. | Đo throughput/p95 under load, không chỉ single-run minimum. |

### 24.3. Nhóm C — Semantics của sáu chiều DQ (T31–T45)

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T31** | 7 receipts, 6 logical IDs, manifest expected6. | Completeness 6/6, không 7/6. |
| **T32** | 6 actual keys nhưng một missing + một extra. | Exact keyset comparison FAIL dù COUNT bằng. |
| **T33** | Required source C `PENDING`, observed=0. | PENDING/UNKNOWN, không PASS. |
| **T34** | Required source D không có manifest row. | MISSING_MANIFEST/UNKNOWN, alert expected scope. |
| **T35** | Complete manifest expected0 và observed0. | COMPLETE_ZERO, rate 0/0 N/A. |
| **T36** | Checker timeout sau khi chưa kiểm hết. | CHECK_ERROR/UNKNOWN, không zero-invalid. |
| **T37** | Partial scan thấy một confirmed critical violation. | FAIL known, total invalid UNKNOWN; release BLOCK theo policy. |
| **T38** | `LIMIT 100` để kiểm 1M IDs. | Không thể báo COMPLETE/PASS. |
| **T39** | E103 PAID amount âm. | Validity FAIL theo eligible PAID contract. |
| **T40** | E104 REFUNDED amount dương, PAID-only rule. | Excluded đúng eligibility; không đo sai denominator. |
| **T41** | E101 physical retry cùng revision/fingerprint. | Retry count tăng, business duplicate effect chưa confirmed. |
| **T42** | Same key/revision có payload fingerprints khác. | Conflict HOLD, không last-writer-wins. |
| **T43** | E105 amount khác authoritative ledger. | Accuracy mismatch per key; không dựa totals chung. |
| **T44** | Parent C6 chưa có valid snapshot. | PENDING_REFERENCE/UNKNOWN cho tới finality; không silently inner-join drop. |
| **T45** | Corrected data ready 09:30 sau deadline 08:00. | Historical on-time FAIL/late90m dù current accuracy PASS. |

### 24.4. Nhóm D — JDBC, vận hành và an toàn (T46–T60)

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T46** | Tenant filter null qua optional OR. | Deny/bound query theo auth; không full-tenant bypass. |
| **T47** | Client gửi SQL table name tùy ý. | Identifier allowlist; không string concatenate. |
| **T48** | JDBC timeout mid-scan. | CHECK_ERROR và partial count UNKNOWN, không PASS. |
| **T49** | Keyset pages đọc trong snapshots thay đổi. | Detect/avoid inconsistent pages; pinned snapshot. |
| **T50** | OFFSET một triệu với LIMIT500. | Benchmark keyset pagination, verify exact result. |
| **T51** | Cursor chỉ event ID nhưng ordering composite. | Reject/repair cursor to full deterministic order. |
| **T52** | Server cursor giữ transaction quá lâu. | Review pool/vacuum/timeout resource cost. |
| **T53** | DQ pass trên replica S1, candidate source S2. | Snapshot mismatch; cannot publish S2. |
| **T54** | Rollup summary chưa invalidated sau correction. | STALE/REVALIDATE, không dùng old PASS. |
| **T55** | Mandatory rule result missing. | MISSING_RESULT/UNKNOWN; prepublish HOLD. |
| **T56** | SQL finds violation nhưng process exit0. | Assertion/CI propagation mới block release. |
| **T57** | Benchmark mới nhanh hơn do bỏ 1.000 invalid keys. | Logical equivalence FAIL, optimization rejected. |
| **T58** | Index INCLUDE chứa raw account/email data. | Security/privacy/storage review, least privilege. |
| **T59** | Query tối ưu SELECT nhanh nhưng ingest trễ SLA. | End-to-end performance regression; review design. |
| **T60** | Critical DQ FAIL nhưng weighted score vẫn 99,9%. | Independent hard gate BLOCK, không score bù. |

### 24.5. Năm mutation drills được đề xuất

**Drill A — One missing key**

~~~text
input: manifest E101..E106
mutate: remove E106 from a normalized candidate
expected:
  missing-key anti-join detects E106
  completeness FAIL despite fast runtime
  release gate BLOCK if critical
~~~

**Drill B — Ingestion vs business date**

~~~text
input: E106 has business_date=09, ingested_at=10
mutate: change filter from business_date to ingest date
expected:
  exact keyset comparison shows changed population
  optimization rejected as semantically invalid
~~~

**Drill C — Parent fanout**

~~~text
input: one customer has two overlapping SCD versions
expected:
  consistency duplicate-parent finding
  candidate not silently accepts multiplied facts
  join/cardinality checks fail independent of latency
~~~

**Drill D — Checker outage**

~~~text
input: mandatory completeness checker times out
expected:
  CHECK_ERROR/UNKNOWN, no reported zero violations
  expected rule execution coverage incomplete
  release HOLD
~~~

**Drill E — Stale snapshot**

~~~text
input:
  data source updated from S1 to S2
  cached summary and replica still on S1
expected:
  evaluation snapshot IDs mismatch
  stale PASS rejected; revalidate S2
  old historical evaluation retained for audit
~~~

Chạy mutation/chaos trong môi trường cô lập với synthetic data. Một drill không được thực thi do test runner lỗi không phải PASS; ghi `CHECK_ERROR` và số tests thực chạy.

## 25. Bài tập thực hành

### Bài tập A — Partition pruning và semantics của ngày

Trên fixture mục 5:

~~~text
business_date=2026-12-09, tenant A, source CHECKOUT
physical receipts: 7
distinct logical IDs: 6
E106 business_date=09, ingested_at=10
business_date=2026-12-10 contains E201(A), E301(B)
~~~

**Yêu cầu:**

1. Viết filter tối ưu cho DQ completeness ngày 09 của tenant A.
2. Viết filter theo `ingested_at` ngày 09 và giải thích nó bỏ sót gì.
3. Cho biết partitions nào dự kiến được prune khi dùng date predicate.
4. Vì sao cần kiểm `EXPLAIN` thay vì khẳng định chắc chắn planner dùng index?
5. So tác động khi chuyển daily→monthly partition.
6. Phân biệt `DATE` partition key với `TIMESTAMPTZ` half-open window.
7. Nếu có correction cho ngày 09 đến vào ngày 12, cần re-evaluate ra sao?
8. Vì sao `UNIQUE (business_date,receipt_id)` không bảo đảm global business uniqueness?

### Bài tập B — Thiết kế chỉ mục và đọc execution plan

Một data product giả lập có:

~~~text
500 million raw receipts, 24 months
80 tenants, 3 source types
top rule 1: per-tenant/per-day exact keyset match
top rule 2: detect PAID amount_minor<0
top rule 3: lookup current operation revision
top rule 4: per-day aggregate across all tenants
~~~

**Yêu cầu:**

1. Đề xuất partition key và độ hạt cần benchmark.
2. Đề xuất hai candidate composite indexes và thứ tự khóa.
3. Đề xuất một partial index cho rare invalid rows.
4. Giải thích vì sao index partial không thay eligible denominator.
5. Nêu khi nào BRIN trên `ingested_at` có lợi và khi nào không.
6. Nếu `Index Only Scan` có nhiều Heap Fetches thì sao?
7. Nêu 6 thuộc tính execution plan cần so.
8. Khi số partitions tăng và planning time lớn, có lựa chọn nào?
9. Vì sao thêm nhiều indexes có thể làm end-to-end SLA tệ hơn?
10. Một Seq Scan trên daily partition có phải regression không?

### Bài tập C — Viết SQL kiểm sáu chiều đúng scope

Trên fixture:

~~~text
manifest A/CHECKOUT/09 COMPLETE expected6
raw receipts7; distinct current IDs6
PAID eligible logical IDs5
E103 PAID amount_minor=-500
authoritative ledger E105 expected=49,000 vs raw=50,000
customer parent C6 unresolved
E106 late arrival ingested next day
~~~

**Yêu cầu:**

1. Tính completeness raw keyset và cảnh báo vì sao 7/6 sai.
2. Tính validity invalid-rate của PAID amount.
3. Phân biệt E101 retry với confirmed duplicate business effect.
4. Diễn giải SQL tìm E105 accuracy mismatch.
5. Giải thích E106 consistency state và source finality.
6. Tính ingestion delay xấp xỉ của E106.
7. Nếu rule xử lý E103 xong thì timeout, count=1 có phải tổng không?
8. Thiết kế anti-join hai hướng và multiplicity checks.
9. Nêu nơi tenant/date predicate phải đặt để không làm sai LEFT JOIN.
10. Chỉ ra 3 phép đo không thể thay bằng `SELECT COUNT(*)`.

### Bài tập D — Tối ưu không làm thay đổi kết quả

Team đổi phép kiểm:

~~~sql
-- Old: full scoped population.
SELECT COUNT(DISTINCT logical_event_id)
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09';

-- New: giới hạn 100 rows để chạy nhanh.
SELECT COUNT(DISTINCT logical_event_id)
FROM (
  SELECT logical_event_id
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
  LIMIT 100
) AS sample;
~~~

**Yêu cầu:**

1. Với fixture 7 rows, hai queries có thể cho cùng kết quả không? Vì sao chưa chứng minh tương đương?
2. Với 1 triệu rows, query mới có thể kết luận `COMPLETE/PASS` không?
3. Đề xuất một chiến lược partition/index không bỏ dữ liệu.
4. Viết cách kiểm equivalence theo keysets/findings.
5. Nếu dừng sau confirmed violation đầu tiên, ghi measurement state và total count thế nào?
6. Khi checker timeout, release gate quyết định gì?
7. Nêu ít nhất 6 metrics benchmark cần đo.
8. Nếu new query nhanh hơn nhưng ingest chậm hơn, đánh giá thế nào?

### Bài tập E — Java/JDBC và snapshot consistency

Một ứng dụng Java 17 dùng `PreparedStatement` để đọc theo page:

~~~text
pageSize=500
ORDER BY logical_event_id
afterId=last key from previous page
transaction isolation=READ COMMITTED
source table receives new/updated rows concurrently
SQL exception on page 4
~~~

**Yêu cầu:**

1. Những trường hợp nào tạo gaps/duplicates giữa pages?
2. Có thể lấy 3 pages đầu rồi báo full completeness PASS không?
3. Vì sao cursor phải cùng kiểu và order/collation?
4. Dùng immutable snapshot/transaction phù hợp thế nào, tránh long-running read?
5. Tại page4 SQLException, DQ state là gì?
6. Vì sao không ghép tenant/table name từ HTTP string?
7. So lợi ích keyset vs OFFSET và set-based anti-join.
8. Nếu key có ý nghĩa cá nhân, cần kiểm soát logging ra sao?

### Bài tập F — Streaming, late correction và reference snapshot

Một hệ thống có:

~~~text
event-time window [09:00,09:10)
allowed lateness 5 minutes
source parent manifest PENDING at 09:12
consumer deadline 09:18
correction arrives at 09:20
read replica at source snapshot S1
candidate output depends on source S2
~~~

**Yêu cầu:**

1. Tại 09:12 missing parent đã chắc chắn FAIL chưa?
2. Khi source manifest COMPLETE, validation nào cần chạy lại?
3. Nếu data usable lúc 09:30, historical timeliness ra sao?
4. Có thể dùng replica S1 PASS để publish candidate S2 không?
5. Kể 5 trường thông tin cần trong DQ evidence.
6. Những partitions nào có thể cần recheck khi correction tới?
7. Phân biệt ingestion lag, consumer lag và data completeness.
8. Vì sao timestamp DATE conversion phụ thuộc timezone là rủi ro?

### Bài tập G — Thiết kế tối ưu DQ platform end-to-end

Giả lập môi trường production với:

~~~text
required source/day scopes = 100
verified authoritative manifests = 96
mandatory DQ check instances = 2000
completed mandatory instances = 1920
CHECK_ERROR=50; MISSING_RESULT=30
daily raw volume = 100 million physical receipts
distinct business operations = 98 million
query latency p95 before index = 60 seconds
query latency p95 after index = 12 seconds
ingest throughput before = 100k receipts/s
ingest throughput after = 70k receipts/s
late corrections affect 3 older business partitions
~~~

**Yêu cầu:**

1. Tính expected source manifest coverage và mandatory check coverage.
2. Có thể công bố 100% completeness hoặc PASS toàn batch không?
3. Phân biệt 100M physical receipts với 98M business operations.
4. Đề xuất partition key/granularity và hai indexes cần benchmark.
5. Nêu kế hoạch tái kiểm 3 partitions bị corrections.
6. Tính cải thiện p95 SELECT và suy giảm ingest throughput.
7. Với chất lượng dữ liệu đúng nhưng timeliness trễ, báo metrics thế nào?
8. Thiết kế tối thiểu 8 SLI/SLO và 4 critical gates.
9. Đề xuất kế hoạch benchmark bảo đảm tương đương logic, ít nhất 8 test cases.
10. Viết executive summary evidence-based, không tuyên “đã tối ưu xong” khi coverage thiếu.

## 26. Đáp án gợi ý và lý do

### Đáp án A — Partition và ngày nghiệp vụ

1. Dùng `WHERE tenant_id='A' AND source_system='CHECKOUT' AND business_date=DATE '2026-12-09'`; để đủ completeness phải đối chiếu manifest/keyset expected trên cùng scope, không chỉ đếm raw rows.
2. Filter `ingested_at >= TIMESTAMPTZ '2026-12-09 00:00+07' AND ingested_at < TIMESTAMPTZ '2026-12-10 00:00+07'` trong fixture chỉ thấy **6 physical receipts và 5 distinct logical IDs** ngày09; nó bỏ E106 (ingest 00:10 ngày10) mặc dù E106 business_date09. Nó có thể còn bao gồm events của business_date khác nếu chỉ lọc ingest.
3. Với partition key business_date equality, planner có thể quét chỉ `dq_raw_20261209`, prune `dq_raw_20261210`. Kết luận phải xác nhận bằng plan runtime, không mặc định.
4. Planner dựa vào costs/stats/cache/cardinality; trên 7 rows sequential scan thường tốt. Index có thể chưa được chọn; `EXPLAIN` cho biết actual plan, pruning và buffers.
5. Monthly giảm số partitions/metadata nhưng per-day rule có thể đọc thêm rows hoặc cần index selective; daily giảm phạm vi nhưng tăng DDL/stats/maintenance. Benchmark workload, retention và planning.
6. `business_date` là date đã chuẩn hóa theo business contract; `TIMESTAMPTZ` là instant cần bounds theo timezone/calendar, dùng `>=start AND <next_start` để không mất fractional seconds.
7. Correction ngày12 nhưng business date09 phải ghi affected partition09, revalidate đúng data/reference/policy snapshot mới và downstream consumers, giữ historical SLA.
8. Unique receipt ID per day không bảo đảm event/business operation ID unique xuyên partitions; retry/revision cũng có thể tạo nhiều receipts cho một business ID. Nếu business key global cần ledger/global uniqueness contract riêng.

### Đáp án B — Index và planner

1. Baseline range partition theo `business_date`; thử daily vs weekly/monthly dựa rows per period, retention và query scope. Nếu ingest time và business date khác nhau, không chuyển partition key chỉ để đơn giản.
2. Index candidate `(tenant_id,source_system,business_date,logical_event_id,source_revision DESC)` cho tenant/day lookup/current revision, và `(business_date,tenant_id,source_system)` cho nhiều tenants theo ngày. Vì partition key đã là business_date, phương án thứ hai có thể không hơn partition seq scan; đo cost.
3. `CREATE INDEX ... ON dq_raw_events (tenant_id,source_system,business_date,logical_event_id) WHERE event_type='PAID' AND amount_minor<0`. Áp các giá trị thực từ fixture nhưng không yêu cầu index thực sự được dùng trên table nhỏ.
4. Partial index chỉ chứa lỗi âm/PAID; không có tất cả eligible PAID rows nên không thể tính denominator/rate đúng từ đó.
5. BRIN phù hợp khi `ingested_at` tương quan với thứ tự vật lý và range scans; kém hơn nếu random backfill làm mất correlation hoặc queries lookup ID rất chọn lọc.
6. Visibility map chưa all-visible dẫn tới heap fetch, tăng I/O; đo `BUFFERS/Heap Fetches`, không đoán index-only luôn không đọc heap.
7. Partition children scanned, actual/estimated rows, buffers, rows removed by filter, Sort temp spills, plan/execution time, join method, worker count (nêu bất kỳ sáu và interpretation).
8. Giảm over-partitioning (daily→weekly/monthly khi phù hợp), đảm bảo pruning, review schema/statistics, tạo views/rollups có version, đo planner overhead.
9. Mỗi insert duy trì indexes, tăng WAL, storage, vacuum, replicated bytes, có thể giảm ingest throughput/source freshness.
10. Không nhất thiết; nếu partition hẹp và query đọc phần lớn rows, sequential scan hợp lý. So exact output/buffers/p95 với workload representative.

### Đáp án C — Sáu chiều và tính đúng logic

1. `RawKeyCoverage=6/6=100%` trên exact verified keys. `7/6≈116,67%` là tỷ số physical receipts/expected logical IDs, **khác grain**; một receipt là exact retry E101.
2. PAID eligible IDs = E101,E102,E103,E105,E106 =5. Invalid PAID amount âm E103=1. `InvalidRate=1/5=20%`. Refund E104 không eligible theo rule minh họa.
3. E101 có hai physical receipts cùng ID/revision/fingerprint; đó là **exact retry candidate**. Để xác nhận duplicate business charge cần per-operation/provider ledger evidence, không suy từ Kafka/message deliveries.
4. Pin raw current selection và ledger R1, join per `tenant/source/business_date/logical_event_id`, so `amount_minor IS DISTINCT FROM expected_amount_minor` và `currency`; chỉ E105 khác 50.000 vs 49.000 minor VND.
5. Link E106 tới customer C6 không có SCD parent match. Nếu reference finality chưa confirmed thì `PENDING_REFERENCE`; nếu parent complete theo as-of mà vẫn missing thì `CONSISTENCY_FAIL`. Không inner join rồi bỏ E106.
6. E106 09/12 09:05 đến 10/12 00:10, tức khoảng **15 giờ 05 phút**. Cần xác định first receipt/current revision nếu có retries.
7. Không. Có `PARTIAL_WITH_CONFIRMED_FAIL/FAIL` và `invalid_total=UNKNOWN` nếu scan chưa đủ. Nếu timeout hẳn ở check infrastructure, ghi thêm `CHECK_ERROR` execution metadata, không coi 1 là tổng.
8. `expected EXCEPT actual` cho missing, `actual EXCEPT expected` cho extra; `GROUP BY full business key HAVING COUNT(*)<>1` trên current decisions để tìm multiplicity, kiểm source same-revision fingerprints trước dedup.
9. Lọc tenant/date cho child/parent scoped CTE hoặc cột preserved side; đặt validity/matching predicates của optional parent trong `ON`. Không đặt `parent.some_col='value'` ở outer `WHERE` khi cần giữ unmatched rows.
10. Examples: exact source→raw keyset coverage (cần expected), financial accuracy per key/currency (cần ledger), business duplicate effect (cần operation ledger), source readiness (cần manifest), event timeliness (cần multiple timestamps), rule execution coverage (cần expected check registry).

### Đáp án D — Không đánh tráo completeness thành sampling

1. Fixture có 7 rows, `LIMIT 100` lấy hết nên count có thể cùng bằng 6. Nhưng trên large data, `LIMIT 100` dừng trước các keys khác; một ví dụ tình cờ bằng không chứng minh equivalence.
2. Không. `LIMIT 100` chỉ tạo sampled/partial population, không thể `COMPLETE/PASS` cho full 1M IDs.
3. Dùng partition pruning theo business_date, composite index tenant/source/date/key, correct anti-join/aggregation, analyze/benchmark. Không bỏ dữ liệu khỏi denominator.
4. Trên cùng frozen snapshot, so `old EXCEPT new` và `new EXCEPT old` theo full business key, rule ID/version, outcome/reason và numeric measurements; kiểm duplicate multiplicity/expected rule coverage.
5. Nếu đã thấy violation chắc chắn, outcome `FAIL` trong scope đã kiểm, nhưng full count còn UNKNOWN; phân biệt early stop với complete measurement.
6. `CHECK_ERROR/UNKNOWN`; retry hoặc giữ last-known-good/HOLD theo mandatory gate, không coi 0 invalid.
7. p50/p95/p99 latency, planning/execution time, shared hit/read buffers, temp spills, rows examined/filtered, index size, ingest throughput, mandatory coverage, rep lag, resource utilization.
8. Tính latency sản phẩm từ source→verified usable output. Nếu index tăng write amplification và làm ingest trễ SLA, tối ưu mới chưa chắc tốt; review index width/number hoặc query rewrite trước.

### Đáp án E — Java/JDBC, pages và kiểm đúng snapshot

1. Ở `READ COMMITTED`, mỗi page có thể thấy một committed snapshot mới. Nếu key được thêm/xóa/đổi thứ tự hoặc revision được cập nhật, các pages có thể tạo duplicates/gaps so với tập business keys tại một as-of. OFFSET còn dễ lệch hơn khi inserts xuất hiện ở đầu danh sách.
2. Không. Đọc ba pages đầu là **partial scan**; cần xác minh toàn bộ exact keys theo frozen snapshot và manifest trước khi kết luận full completeness.
3. Cursor phải dùng cùng data type/collation, deterministic `ORDER BY` và tie-breaker. Với composite identity, chỉ dùng last event ID có thể skip đồng khóa khác tenant/source hoặc rows cùng key.
4. Ưu tiên immutable source snapshot/run ID hoặc một bounded read-only consistent transaction; tránh giữ transaction lâu gây vacuum/connection pool pressure. Nếu dữ liệu quá lớn, cân nhắc server-side set comparison hoặc checkpointed versioned chunks.
5. Page4 `SQLException` → `CHECK_ERROR/UNKNOWN` cho incomplete measurement, không PASS hay invalid_count=0. Nếu đã thấy confirmed violation, lưu partial finding evidence nhưng không bịa full count.
6. Values phải bind; authorization tenant phải đến từ trusted context, identifiers chọn từ allowlisted templates. Nối raw table/tenant string gây injection và cross-tenant leakage.
7. Keyset pagination thường không phải bỏ qua hàng triệu rows như OFFSET, nhưng vẫn yêu cầu ordering/consistent snapshot. Set-based anti-join trong database thường hiệu quả hơn kéo mọi event key về JVM cho exact DQ.
8. Không log/export raw business IDs nếu nhạy cảm; dùng aggregate counts, safe correlation IDs, restricted evidence vault và retention/access policy.

### Đáp án F — Streaming và reference snapshots

1. Chưa chắc: tại 09:12 có thể chưa hết grace/finality cho window kết thúc 09:10; cần source manifest/parent finality trước khi xác nhận orphan FAIL. Watermark đơn độc không đủ.
2. Khi source hoàn tất, kiểm lại expected keyset, parent/reference as-of consistency, validity, uniqueness/revisions, accuracy và timeliness cho affected window và dependencies.
3. Nếu data usable lúc 09:30 so consumer deadline09:18, **usable-data lateness=12 phút**. Current completeness/accuracy có thể PASS nhưng historical on-time FAIL, giữ hai metrics riêng.
4. Không. Replica S1 PASS không xác nhận source S2; phải chờ replica có S2 hoặc chạy checker nơi đủ snapshots và bind attestation đúng S2.
5. `source_manifest_id/state, source_snapshot_id, reference_snapshot_id, policy/rule_version, tenant/source/window, watermark/grace, evaluated_at, measurement_state, consumer deadline, evidence_ref`; chọn ít nhất năm.
6. Recheck partitions theo business/event dates thực tế trong change log, không chỉ ngày correction đến. Reference change còn có thể ảnh hưởng nhiều past periods.
7. Ingestion lag là khoảng event→receipt; consumer lag là khoảng broker offset đã đến→consumer progress; completeness là expected business keys/sources→observed/accepted set theo manifest. Cả ba độc lập.
8. `occurred_at::DATE` có thể được diễn giải theo session timezone, làm chuyển business bucket; ngày DST có độ dài khác 24h. Dùng explicit calendar/half-open instants và contract.

### Đáp án G — Đánh giá lựa chọn index dưới tải

1. Source manifest coverage `96/100=96%`; mandatory DQ completed coverage `1920/2000=96%`. Có 80 required checks chưa complete: 50 `CHECK_ERROR` và 30 `MISSING_RESULT`.
2. Không. Có bốn expected scopes chưa verified và 80 mandatory checks incomplete. DQ release theo critical policy phải HOLD, không thể tuyên 100% completeness/PASS chỉ từ dữ liệu đã thấy.
3. 100M là physical receipts; 98M là distinct logical business operations. Chênh 2M receipts có thể gồm retries, corrections, conflicting versions; **không tự khẳng định** tất cả 2M là exact duplicates.
4. Baseline partition `business_date` theo daily/weekly/monthly benchmark; index `(tenant,source,business_date,event_id,revision DESC)` cho scoped reconciliation/current selection và partial `WHERE event_type='PAID' AND amount_minor<0` cho rare invalid retrieval. Không quên denominator scan và source registry.
5. Từ change log xác định 3 affected business partitions, pin new source/reference snapshots, xác định dependent rules/consumers và re-evaluate; giữ prior evaluations và historical SLAs; invalidate stale summary/cached PASS.
6. Query p95 60→12 s: **giảm 48 s, tương đương giảm 80% hoặc nhanh gấp 5 lần theo elapsed query**. Ingest 100k→70k receipts/s: **giảm 30% throughput**. Với giả định throughput ổn định, 100M receipts cần khoảng **1.000 s** so **1.429 s**, tăng khoảng **429 s (7 phút 09 giây)** thời gian ingest lý tưởng; còn overhead/parallel effects chưa tính.
7. Report riêng DQ correctness/current snapshot PASS (nếu thật sự đủ evidence), `on_time_at_original_deadline=FAIL`, time-to-usable theo contract, late-correction lag, last-known-good age và affected consumer readiness.
8. SLI ví dụ manifest coverage, mandatory completion coverage, critical FAIL count, query p95, full check p95, partition pruning, buffer reads/temp spills, index write amplification, ingest throughput, late recheck lag, replica snapshot lag, source-to-usable lateness. Gates: source manifest required complete, mandatory rules complete, no critical confirmed violation, privacy/access approved, snapshot attestation matches, external side-effects safety.
9. Test suite tối thiểu: missing one key, extra one key, same-count missing+extra, same-revision fingerprint conflict, late event E106, parent SCD overlap, checker timeout, missing mandatory result, snapshot mismatch, cross-partition duplicate, default partition item, query results old/new exact equality. Benchmark same policy/snapshots/tenant cohorts và count of tests >0.
10. Tóm tắt mẫu:

   > Thiết kế mới cho thấy latency p95 truy vấn trong số liệu thử nghiệm giảm từ 60 xuống 12 giây, nhưng throughput ingest cũng giảm từ 100.000 xuống 70.000 receipts/s. Trong cùng kỳ, hệ thống mới xác nhận manifest cho 96/100 source scopes và hoàn thành 1.920/2.000 mandatory DQ instances; 80 checks còn CHECK_ERROR hoặc MISSING_RESULT. Vì vậy chưa đủ chứng cứ để công bố data readiness PASS toàn bộ. Nhóm sẽ kiểm exact keyset/findings trước-sau, khảo sát write-side SLA dưới tải, tái kiểm ba partitions có correction và hoàn thiện nguồn/rule coverage trước khi chấp thuận release.

Không gọi thành công hoàn chỉnh khi chỉ một thành phần `SELECT latency` tốt hơn mà full data quality coverage còn thiếu.

## 27. Kết nối performance với release gate thật

### 27.1. Query tìm vi phạm chưa tự làm CI đỏ

Một `SELECT violation rows` trả 1 hàng thường vẫn cho client exit code 0, vì SQL thực thi thành công. Nếu rule là mandatory hard gate, cần một **assertion có hiệu lực** hoặc test framework biến finding thành process failure.

~~~sql
-- Synthetic invalid candidate: intentional silent loss E106.
CREATE TEMP TABLE dq_normalized_bad AS
SELECT DISTINCT
  tenant_id,source_system,business_date,logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND logical_event_id <> 'E106';

-- This block intentionally raises an exception in the lab.
DO $$
DECLARE
  missing_keys BIGINT;
BEGIN
  SELECT COUNT(*) INTO missing_keys
  FROM dq_expected_keys AS e
  WHERE e.tenant_id='A'
    AND e.source_system='CHECKOUT'
    AND e.business_date=DATE '2026-12-09'
    AND NOT EXISTS (
      SELECT 1 FROM dq_normalized_bad AS a
      WHERE a.tenant_id=e.tenant_id
        AND a.source_system=e.source_system
        AND a.business_date=e.business_date
        AND a.logical_event_id=e.logical_event_id
    );

  IF missing_keys > 0 THEN
    RAISE EXCEPTION
      'DQ keyset FAIL: % expected keys missing',
      missing_keys;
  END IF;
END
$$;
~~~

Kỳ vọng có **1 missing logical ID: E106** và `RAISE EXCEPTION`. Trong CI sử dụng client chuyển SQL error thành nonzero process exit (ví dụ `psql -X -v ON_ERROR_STOP=1`) và không dùng `continue-on-error` cho mandatory gate. Script ở đây **cố ý FAIL** để kiểm khả năng chặn, không phải đoạn “dự kiến tất cả SQL statements đều PASS”.

**Giới hạn:** assertion trên chỉ xét missing keys từ expected; hard gate hoàn chỉnh còn phải đối chiếu **extra keys, multiplicity, accepted/quarantine/hold decisions, validity/accuracy, checker completion, source manifest state, reference snapshots và privacy governance** theo contract. Mỗi rule có evidence và state riêng; một constraint duy nhất không thể thay mọi phép đo.

### 27.2. Release verdict không phụ thuộc vào tốc độ

~~~text
candidate snapshot S2 built from source S2
expected manifest verified COMPLETE
keyset checker COMPLETE / FAIL (E106 missing)
latency = 120 milliseconds

release verdict = BLOCKED
not "PASS because fast"
~~~

Nếu optimized query timeout:

~~~text
checker = CHECK_ERROR / UNKNOWN
invalid_count = UNKNOWN
mandatory gate = HOLD
next action = investigate query/DB/resource issue
~~~

Nếu sample query đã tìm thấy violation nhưng stop sớm:

~~~text
checker = PARTIAL_WITH_CONFIRMED_FAIL
outcome = FAIL
invalid_total = UNKNOWN
critical release verdict = BLOCKED
~~~

Ba trạng thái trên có tác động khác nhau tới điều tra, nhưng **không trạng thái nào được map thành `COMPLETE/PASS`**.

## 28. Checklist triển khai phân vùng, chỉ mục và predicates

### 28.1. Scope và chính xác nghiệp vụ

- [ ] Có expected source/tenant/day registry độc lập, cả nguồn chưa gửi data.
- [ ] Source manifest/finality state được ghi rõ `COMPLETE/PENDING/CHECK_ERROR`.
- [ ] Có business identity grain, revision và eligibility predicate đã được duyệt.
- [ ] Phân biệt physical receipts, distinct logical IDs, current decisions, duplicate effects.
- [ ] Source/input/reference snapshots và rule/policy version được pin.
- [ ] Không thay `business_date` bằng `ingested_at` mà chưa chứng minh tương đương.
- [ ] Timeliness có event/ingest/ready/deadline timestamps đúng calendar.
- [ ] Reconciliation xét missing/extra keys hai hướng, multiplicity và per-key values.
- [ ] Không bỏ quarantine/hold/reject cases ra khỏi scope một cách im lặng.
- [ ] Thay đổi query phải có exact result equivalence, không chỉ COUNT equality.

### 28.2. Partition design và pruning

- [ ] Partition key/interval phù hợp top DQ workloads, retention và late arrivals.
- [ ] Bounds nửa mở, timezone/business calendar chính xác.
- [ ] Future partitions được tạo trước theo vận hành đã duyệt.
- [ ] Default partition có owner, backlog metrics và quy trình chuyển records.
- [ ] Cross-partition business uniqueness có cơ chế riêng khi cần.
- [ ] Correction/replay trên lịch sử được route/revalidated.
- [ ] Plan thực sự loại child partitions không liên quan.
- [ ] Planning overhead khi nhiều partitions được đo.
- [ ] Per-partition indexes/stats/maintenance đầy đủ.
- [ ] Archive/drop partitions tuân retention/legal hold và recovery policy.

### 28.3. Indexing và query patterns

- [ ] Composite index bắt đầu từ predicates/ordering thực tế, không theo cảm tính.
- [ ] B-tree/partial/expression/BRIN/INCLUDE được chọn theo access pattern.
- [ ] Partial-index predicate phản ánh đúng rule/eligibility.
- [ ] Eligible denominator có phép đo độc lập; index lỗi hiếm chỉ hỗ trợ finding retrieval.
- [ ] Index expression không thay đổi business canonicalization/validity.
- [ ] Index-only scan được kiểm `Heap Fetches` và visibility behavior.
- [ ] BRIN được benchmark với physical ordering/backfill correlation.
- [ ] Cột nhạy cảm thêm vào index được security/privacy review.
- [ ] Predicate pushdown không thay window/outer join semantics.
- [ ] Có plan/cardinality/statistics checks sau bulk ingest/skew changes.

### 28.4. Benchmark, Java và vận hành

- [ ] `EXPLAIN (ANALYZE, BUFFERS)` dùng trên workload an toàn/đã đánh giá tải.
- [ ] Cùng scope, snapshots, rules, policy và dataset trước/sau.
- [ ] Đo p50/p95, buffers, spills, CPU/I/O, ingest throughput và concurrency.
- [ ] Có cold/warm cache và representative large/small tenants.
- [ ] JDBC values được bind, tenant/purpose được authorize.
- [ ] Pagination có deterministic keys và consistent snapshot, không suy full PASS từ một page.
- [ ] SQL errors/timeout tạo CHECK_ERROR, không fake zero-invalid.
- [ ] Read replica attestation matching candidate source snapshot.
- [ ] Summary/rollups invalidated khi source/reference/policy đổi.
- [ ] Mandatory rule registry có completed/missing/error coverage.
- [ ] DQ hard gates độc lập với weighted quality score và performance budget.
- [ ] Alert/benchmark logs không chứa PII/secrets/raw business IDs.
- [ ] End-to-end consumer usable-data SLA được giám sát.

## 29. Mini-project: tối ưu nhưng giữ nguyên tập kết quả DQ

### 29.1. Đề bài tổng hợp

Dùng SQL synthetic fixtures mục 5, 10–15 và Java 17+ mục 17–18, xây một lab có ba phiên bản **logical-equivalent** của các phép kiểm trong môi trường PostgreSQL cô lập:

1. Tạo partitioned raw table có hai ngày; chèn E101–E106, một exact retry và E106 late-arrival.
2. Tạo authoritative expected source manifests/keysets, bao gồm tenant C `PENDING` và tenant D thiếu manifest.
3. So `COUNT(*)` physical vs `COUNT(DISTINCT business ID)` và exact-keyset anti-join hai hướng.
4. Dùng `EXPLAIN` xác minh date filter có pruning; so với ingest-time filter và chứng minh hai scopes không tương đương.
5. Tạo B-tree composite, partial index negative-paid, BRIN ingest time; ghi plan selections trên fixture và giải thích vì sao dataset nhỏ không thể chứng minh speedup.
6. Tạo synthetic dataset quy mô lớn hơn có kiểm soát, gồm tenant skew và late/backfill distributions; benchmark đầy đủ reads/writes/concurrency.
7. Kiểm PAID amount validity, one physical retry E101, amount accuracy mismatch E105, missing parent E106 và ingestion delay E106.
8. Viết Java `PreparedStatement` theo exact tenant/source/date scope; xác minh JDBC error không được biến thành PASS.
9. So truy vấn full vs keyset-pagination, kiểm consistent snapshot và không phát hành raw keys qua logs.
10. Cố ý làm mất E106 từ normalized candidate; dùng SQL assertion phát hiện missing và làm test runner thất bại.
11. Tạo source correction cho E103 trên business_date cũ và kiểm lại affected partition/downstream summary.
12. Xây một quality evaluation record gồm expected mandatory rules, `measurement_state`, outcome, evidence refs, snapshot IDs.
13. Lập bảng benchmark trước/sau: query p95, buffer reads, temp spill, index size, ingest throughput và last-known-good age.
14. So exact findings/decisions; chỉ công nhận improvement khi logic equivalence và required rule coverage đều đạt.
15. Viết báo cáo kỹ thuật: index chọn vì sao, pruning thực tế, phí vận hành, remaining risks, release verdict.

### 29.2. Kết quả kiểm tra tối thiểu

~~~text
fixture A/CHECKOUT/09 physical receipts = 7
fixture distinct logical IDs           = 6
expected manifest distinct IDs         = 6
raw missing/extra keys                 = 0/0
PAID eligible logical IDs              = 5
PAID negative amount invalid IDs       = 1 (E103)
accuracy mismatch IDs                  = 1 (E105)
unresolved customer parent             = E106
late ingested logical event            = E106
intentional normalized gap             = E106

source C/09 measurement                = PENDING/UNKNOWN
source D/09 measurement                = MISSING_MANIFEST
checker timeout                        = CHECK_ERROR/UNKNOWN
optimized query skips E106             = REJECT_EQUIVALENCE
SQL assertion on missing E106          = FAIL as expected
critical candidate with confirmed gap  = BLOCKED
~~~

### 29.3. Rubric gợi ý

| Tiêu chí | Điểm |
| --- | ---: |
| Scope, manifest, đúng mẫu số và typed states | 20 |
| Partition key/pruning và interval đúng | 15 |
| Index patterns, cost và plan interpretation | 15 |
| SQL cho sáu chiều DQ và exact equivalence | 20 |
| Java JDBC, snapshot và permission correctness | 10 |
| Benchmark end-to-end và maintenance impacts | 10 |
| Mutations, fail-closed gates và báo cáo | 10 |
| **Tổng** | **100** |

Điểm chỉ là rubric học tập; **critical data integrity failure không thể được bù bởi điểm performance cao**. Một implementation đạt 95/100 nhưng bỏ một expected bank/payment operation vẫn không được chấp thuận cho critical release.

## 30. Tổng kết

- **Partitioning giúp giảm phạm vi vật lý** khi filter đúng partition key, không tự làm dữ liệu đầy đủ.
- **Index giúp tìm nhanh những rows cần thiết**, nhưng thiết kế theo workload, có chi phí WAL/storage/insert/vacuum và không phải lúc nào được planner chọn.
- **Predicate phải đúng business semantics.** Ngày nhận khác ngày phát sinh; half-open time ranges và timezone có ý nghĩa với correctness, không chỉ speed.
- **Expected registry và manifest độc lập là nền tảng completeness.** Nguồn hoàn toàn im lặng không được biến mất khỏi dashboard chỉ vì không có row trong raw table.
- **Physical receipt khác logical business key.** Exact retries, revisions, conflicts, global uniqueness và external side effects cần đối soát riêng.
- **Không thay phép đo bằng mẫu nhỏ mà vẫn báo PASS.** Một violation được phát hiện sớm có thể làm hard gate FAIL, nhưng tổng số vi phạm vẫn UNKNOWN khi scan partial.
- **Đọc actual execution plan:** pruned partitions, row estimates, index/seq scans, heap fetches, spills và concurrency; không đoán hiệu năng từ tên index.
- **Tối ưu chỉ được công nhận khi kết quả logic bất biến:** same source/reference snapshots, eligibility, missing/extra keys, findings, decisions, denominators và measurement coverage.
- **Batch/stream cần revalidation versioned:** late arrivals, corrections và policy/reference changes có thể tác động partition lịch sử; backfill không xóa historical SLA FAIL.
- **JDBC phải bind values và kiểm quyền; lỗi SQL là CHECK_ERROR.** Pagination cần consistent snapshot, không biến một page thành phép kiểm toàn bộ.
- **Performance là end-to-end:** query nhanh nhưng ingest/read replica/consumer readiness chậm hơn có thể làm chất lượng vận hành tệ đi.
- Trong `DATA_QUALITY`, sử dụng **phân vùng, chỉ mục và điều kiện lọc** đúng là giảm I/O và CPU **trong khi vẫn bảo vệ sáu chiều đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** — đó là một tối ưu được chứng minh, không phải shortcut che lỗi.
