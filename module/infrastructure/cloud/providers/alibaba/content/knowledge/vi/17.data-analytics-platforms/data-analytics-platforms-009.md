# Phân vùng, định dạng tệp và tối ưu truy vấn dữ liệu lớn

Một kho phân tích bán hàng lưu **8 TiB đơn hàng và clickstream** trên Alibaba Cloud. Mỗi sáng, bộ phận kinh doanh chỉ cần doanh thu theo vùng trong **bảy ngày gần nhất**, nhưng job lại đọc toàn bộ dữ liệu của nhiều năm, kéo dài hàng chục phút và tiêu tốn tài nguyên. Trên một hệ khác, dữ liệu đã chia theo ngày và ghi bằng **Parquet**, nhưng mỗi ngày có hàng trăm nghìn file cỡ vài kilobyte nên Spark/MaxCompute vẫn tốn thời gian liệt kê object, mở file và khởi tạo tác vụ. Cả hai đều cho thấy: **có phân vùng** và **chọn định dạng cột** chưa đủ để bảo đảm truy vấn nhanh.

Ba đòn bẩy cốt lõi trong xử lý dữ liệu lớn là:

1. **Partitioning:** tổ chức data thành những phần có thể **bỏ qua** khi query.
2. **File/storage format:** ghi dữ liệu để engine **đọc đúng cột, block và row group**, tận dụng nén, statistics và predicate pushdown.
3. **Query/physical layout optimization:** thiết kế SQL, JOIN, distribution, sort, file sizing, compaction, caching, concurrency và thống kê để **tối thiểu hóa I/O, shuffle và tail latency** trong phạm vi ngân sách.

Bài thuộc chương **Nền tảng dữ liệu và phân tích** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn xây dựng/vận hành ứng dụng Alibaba Cloud từ tài khoản, RAM/VPC, ECS/OSS/RDS đến container, serverless, tích hợp sự kiện và dữ liệu; người học tập trung kiến trúc an toàn, có khả năng mở rộng, được giám sát và kiểm soát chi phí. Ví dụ xuyên suốt là pipeline **RDS/MySQL + OSS event logs → DataWorks/EMR Spark → OSS data lake / MaxCompute warehouse → dashboard BI**, với bảng `fact_orders` và `fact_events`.

> **Phạm vi 29/11/2026:** tài liệu liên quan **MaxCompute**, **E-MapReduce (EMR)**, **Object Storage Service (OSS)**, **Data Lake Formation (DLF 2.0)** và các table formats **Parquet/ORC/Iceberg/Paimon**. Cú pháp/guarantee phụ thuộc engine, phiên bản, edition, region và table type. Không coi OSS data files giống MaxCompute internal storage; không áp các giới hạn MaxCompute cho Spark/OSS nói chung. Mọi bucket, project, dataset, giá, benchmark đều minh họa; các lệnh tạo/sửa bảng chỉ chạy trên môi trường **lab được phê duyệt**, không chạy trên production.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Giải thích partition pruning, column pruning, predicate pushdown, row-group/stripe skipping và scan bytes.
2. So sánh partition theo ngày/giờ/tháng, theo region/tenant và multi-level partition theo workload.
3. Xác định cardinality, partition skew, small partitions, metadata pressure và giới hạn **MaxCompute 2026**.
4. Phân biệt các định dạng **CSV/JSON/Avro, Parquet, ORC** và table formats **Iceberg, Paimon**.
5. Chọn nén **Snappy, ZSTD, GZIP** theo CPU/scan/compatibility và cấu hình thực tế.
6. Nhận biết **small-file problem**, nhiều file quá lớn, compaction và tối ưu snapshot/manifest metadata.
7. Thiết kế **MaxCompute partitioned table** và đường dữ liệu **OSS Hive-style** mà không lẫn dialect.
8. Dùng `EXPLAIN`, Logview/engine UI và statistics để kiểm chứng pruning, join plan, shuffle/skew.
9. Tối ưu JOIN, GROUP BY, filter pushdown, projection, table statistics và data skew.
10. Tính toán **scan reduction, file count, job latency và TCO**, đồng thời bảo vệ security/governance và data correctness.
11. Làm bài lab với dataset giả lập, có baseline và bằng chứng trước/sau, không làm thay đổi tài nguyên production.

## 2. Toàn cảnh hệ sinh thái Alibaba Cloud

~~~mermaid
flowchart LR
  SRC["RDS / OSS logs / MQ"] --> ING["DataWorks / DTS / Flink / EMR ETL"]
  ING --> RAW["OSS: Bronze raw CSV/JSON/Avro"]
  RAW --> CLEAN["EMR Spark / Flink transform"]
  CLEAN --> LAKE["OSS: Silver Parquet/ORC + Iceberg/Paimon"]
  CLEAN --> WH["MaxCompute: Internal partitioned tables"]
  LAKE --> DLF["DLF: Catalog, policies, metadata"]
  DLF --> EMR["EMR Spark SQL / engines"]
  DLF --> MC["MaxCompute external tables (khi hỗ trợ)"]
  WH --> BI["BI / Ad-hoc / Reports"]
  EMR --> BI
  MC --> BI
  LAKE --> MON["OSS + DLF maintenance metrics"]
  WH --> MON
  EMR --> MON
~~~

### 2.1. Tầng lưu trữ và tầng compute

| Thành phần | Nhiệm vụ chính | Điểm tối ưu liên quan |
|---|---|---|
| **OSS** | Object storage chứa file raw/curated, snapshots | Prefix layout, file/object count, requests, lifecycle |
| **MaxCompute internal tables** | Kho dữ liệu phân tán với SQL/optimizer/storage nội bộ | Partition pruning, column pruning, SQL rewrite, statistics, resource |
| **MaxCompute external tables** | Metadata ánh xạ tới file trong OSS/nguồn ngoài | Format + schema + partition paths, scan trên OSS |
| **EMR Spark/Hive/Trino** | Compute đọc OSS/OSS-HDFS và data lake formats | Pushdown, shuffle, broadcast join, executors, compaction |
| **DLF 2.0** | Catalog và quản lý metadata/table formats, tối ưu lake | Iceberg/Paimon catalog, compaction, snapshot expiry, permissions |
| **DataWorks** | Orchestration, quality checks, lineage, development pipeline | Tham số ngày, scheduler, partition readiness, SLA |
| **Hologres/SelectDB** | Serving/ad-hoc analytics và các truy vấn low-latency theo loại workload | Index, distribution, partition pruning và real-time materialization |

**Không có một cú pháp chung cho mọi dịch vụ.** MaxCompute SQL, Hive SQL, Spark SQL, Iceberg SQL và Hologres PostgreSQL-compatible SQL có khác biệt ở DDL, kiểu dữ liệu, partition transforms, optimizer hints và maintenance commands. Khi đưa ví dụ, bài luôn ghi **engine**.

### 2.2. Nội bộ MaxCompute khác data lake trên OSS

**MaxCompute internal table** do MaxCompute quản lý layout và lưu trữ. Người dùng thao tác table/partition trong SQL; **không trực tiếp quản lý file Parquet trên OSS** cho bảng internal chỉ vì table có partition.

**OSS external table** cho phép MaxCompute đọc file như Parquet, ORC, CSV, JSON nếu format, SerDe, schema, region và quyền phù hợp. Tài liệu OSS external table cập nhật 10/2026 có lưu ý **một file external tối đa 2 GB** trong phạm vi integration được mô tả, **bucket OSS và MaxCompute project cần cùng region**, dùng OSS **internal endpoint**/RAM role. Đây **không phải hạn mức file Parquet hoặc OSS chung cho mọi engine**.

**Iceberg/Paimon** là **table format**: có metadata/snapshots/manifests/log/compaction và file data. Không đồng nhất “một thư mục chứa Parquet” với “một Iceberg table”: thiếu metadata và commit protocol thì không có snapshot isolation/evolution tương ứng.

## 3. Phân biệt ba loại cắt bỏ dữ liệu

~~~mermaid
flowchart TD
  Q["SELECT amount WHERE ds='20261129' AND amount>100"]
  Q --> P["Partition pruning: chỉ ds=20261129"]
  P --> COL["Column pruning: chỉ amount, các cột cần thiết"]
  COL --> RG["Row-group/stripe/page skipping: dùng statistics"]
  RG --> SCAN["Đọc blocks còn lại; giải nén và filter"]
  SCAN --> AGG["Aggregate / output"]
~~~

| Thuật ngữ | Đơn vị bị bỏ qua | Điều kiện |
|---|---|---|
| **Partition pruning** | Partition hoặc partition directory | Predicate có thể suy ra giá trị/range partition key |
| **Column pruning / projection** | Cột dữ liệu không dùng | SQL chỉ chọn cột cần thiết; columnar engine/format hỗ trợ |
| **Predicate pushdown** | Đẩy filter gần data source hoặc format reader | Expression hỗ trợ, optimizer và connector phù hợp |
| **Row-group/stripe skipping** | Block/row group/stripe không thể chứa giá trị hợp lệ | Min/max statistics, bloom/index và sort layout tương thích |
| **Partition/index pruning của table format** | File/manifests/data files không liên quan | Metadata và partition transforms của Iceberg/Paimon |
| **Runtime/dynamic pruning** | Các partitions hoặc rows bị loại trong khi chạy JOIN | Optimizer feature và runtime filter hỗ trợ |

**Cắt bớt partition không tự bảo đảm cắt bớt bytes trong một partition.** Nếu 1 ngày vẫn có 200 GiB, query một khách hàng phải đọc nhiều file trừ khi **sort/clustering, index hoặc statistics** giúp giảm scan. Ngược lại, một bảng không partition theo customer có thể vẫn truy vấn nhanh nếu engine có index/cluster layout tốt.

## 4. Partitioning: chọn theo đường query, không theo mọi cột có thể nghĩ ra

### 4.1. Cấu trúc Hive-style trên OSS

Một data lake phục vụ doanh thu theo ngày/region có thể có:

~~~text
oss://commerce-lake-curated/orders/
  ds=20261127/region=VN/part-00001.parquet
  ds=20261127/region=SG/part-00001.parquet
  ds=20261128/region=VN/part-00001.parquet
  ds=20261128/region=SG/part-00001.parquet
  ds=20261129/region=VN/part-00001.parquet
  ds=20261129/region=SG/part-00001.parquet
~~~

Đây là **sơ đồ path minh họa**, không phải bucket có thật. Partition values nằm trong prefix names, data files có schema riêng. Một catalog như DLF/Hive Metastore hoặc external table mapping cho phép optimizer biết **`ds`** và **`region`** thuộc partition nào. Chỉ đặt tên directory mà không đăng ký/đồng bộ metadata **không bảo đảm query engine đã prune**.

**Ưu điểm:** query doanh thu một ngày chỉ đọc tập con file và thuận tiện lifecycle. **Nhược điểm:** nếu có 100.000 tenant IDs × 365 ngày và mỗi cặp là một partition riêng, số partitions tăng tới **36,5 triệu**, metadata/listing/scheduling rất tốn kém hoặc vượt limits.

### 4.2. Chọn grain (độ hạt) phù hợp

| Grain | Khi hợp lý | Nguy cơ |
|---|---|---|
| **Năm** | Dữ liệu lịch sử ít truy vấn, archive | Query 1 ngày vẫn đọc nhiều |
| **Tháng** | Monthly reporting; mỗi tháng không quá lớn | Daily dashboards scan dư |
| **Ngày** | Daily/weekly reporting, CDC batch ngày | Quá nhiều file nhỏ nếu lượng dữ liệu thấp |
| **Giờ** | Logs/IoT massive ingestion, báo cáo thời gian gần thực | 24× partition/day, overhead metadata |
| **Phút** | Chỉ một số workload quy mô rất lớn, đặc thù | Partition explosion, tiny files |
| **Region + ngày** | Read thường lọc cả region và ngày | Nhân số partitions, skew giữa regions |
| **Tenant + ngày** | Tenant rất ít/cân bằng và isolation rõ | Hot/long-tail tenant, hàng triệu partitions |

**Heuristic:** chọn partition key xuất hiện thường xuyên trong `WHERE` và có **granularity đủ lớn để mỗi partition chứa lượng dữ liệu hữu ích**. Đừng partition theo `order_id` hoặc `user_id` cardinality cực cao chỉ để một query point lookup chạy nhanh; giải pháp phù hợp có thể là Hologres/RDS/Tablestore hoặc lookup index, không phải tạo hàng tỷ partitions.

### 4.3. Event time và ingestion time

Hai timestamps cần phân biệt:

- **Event time:** thời điểm giao dịch/click thực sự xảy ra, có thể đến trễ (late-arriving events).
- **Ingestion time:** thời điểm data đi vào lake/warehouse.

Partition `ds` theo event time rất tốt cho báo cáo theo ngày nghiệp vụ, nhưng cần cơ chế **backfill/reprocess partitions cũ** khi dữ liệu đến muộn. Partition theo ingestion time dễ vận hành append nhưng query tháng của đơn hàng phải map sang event time và có thể đọc nhiều partitions khác.

**Quy tắc thực hành:** lưu **event_timestamp_utc**, **ingest_timestamp_utc**, **business_date** (timezone nghiệp vụ) và định nghĩa rõ `ds` đại diện cho cái gì. Không dùng `CURRENT_DATE` theo timezone worker để gán ngày cho mọi sự kiện nếu log đến từ nhiều múi giờ.

### 4.4. Partition skew và cardinality

Nếu `region=VN` chứa 90% doanh thu và `region=SG` chỉ 2%, chia partition theo region không phân tải đều. Partition grain và file sizes cần dựa phân bố thực, không chỉ số lượng distinct. Với 5.000 merchants, long-tail merchants có thể chứa dưới 100 rows/partition khiến metadata overhead vượt data size.

### 4.5. Giới hạn MaxCompute 2026 (chỉ internal partitioned tables)

Theo **MaxCompute Overview of partitioned tables**, cập nhật 26/03/2026:

| Giới hạn/khuyến nghị MaxCompute | Giá trị công bố |
|---|---:|
| Partition levels/table | **Tối đa 6** |
| Partitions/table | **Tối đa 60.000** |
| Partitions được scan/query | **Tối đa 10.000** |
| Rows/partition | **Khuyến nghị ít nhất 10.000**, không phải hard limit |
| Partition key data types | Khác theo V1/V2; **STRING** là lựa chọn giảm ambiguity |
| DATE/TIMESTAMP partition key trực tiếp | **Không hỗ trợ** theo cách định nghĩa partition column chuẩn; auto partition có transform thời gian |

Đây là giới hạn của **MaxCompute**, không phải hạn mức partitions của OSS, Spark, Hologres hoặc Iceberg. MaxCompute V2 hỗ trợ một số integer-like partition column types nhưng **lưu nội bộ dưới dạng STRING** theo mô hình được công bố; implicit cast có thể làm mất pruning hoặc so sánh sai. Với đơn giản, dùng `ds STRING` theo `yyyyMMdd` hoặc `yyyy-MM-dd` thống nhất trong schema.

**Ví dụ giới hạn:** `ds` (365 ngày) × `region` (100 vùng) = **36.500 partitions**, dưới 60.000 nhưng rất nhiều. Thêm một chiều `channel` 5 giá trị tạo **182.500 partitions** về mặt kết hợp nếu đều tồn tại, vượt giới hạn. Phải tính số **actual partitions**, không chỉ đếm cấp phân vùng.

## 5. MaxCompute SQL: partition pruning có hiệu quả khi nào?

### 5.1. Tạo bảng minh họa trong dự án lab

~~~sql
-- MaxCompute SQL: Chỉ chạy trên project LAB được phê duyệt.
-- Phân vùng ds và region, tránh partition theo order_id.
CREATE TABLE IF NOT EXISTS fact_orders_lab
(
  order_id       BIGINT,
  customer_id    BIGINT,
  amount         DECIMAL(18,2),
  status         STRING,
  event_time_utc DATETIME
)
PARTITIONED BY
(
  ds     STRING,
  region STRING
);
~~~

DDL này **tạo tài nguyên**; trong học tập chỉ đọc hiểu nếu không có project lab. Với bảng có data thật, cần đánh giá ingestion, retention và schema evolution, không tự chạy `DROP PARTITION` hoặc `INSERT OVERWRITE`.

### 5.2. Viết query trực tiếp trên partition columns

~~~sql
-- MaxCompute SQL: chỉ đọc, dùng tên bảng LAB ví dụ.
EXPLAIN
SELECT region, SUM(amount) AS revenue
FROM fact_orders_lab
WHERE ds BETWEEN '20261123' AND '20261129'
  AND region IN ('VN','SG')
  AND status = 'PAID'
GROUP BY region;
~~~

Trong `EXPLAIN`/Logview, kiểm tra **Data source / partition predicates và số partitions được đọc**. Nếu bảng có 365 ngày × 20 regions nhưng query chỉ bảy ngày × hai regions, tối đa khoảng **14 partitions** tương ứng khi đủ combinations; không nên đọc toàn bộ **7.300 partitions**.

### 5.3. Các anti-pattern làm hỏng pruning

~~~sql
-- BAD: đặt function trên partition column; optimizer không luôn suy ra range.
SELECT order_id
FROM fact_orders_lab
WHERE SUBSTR(ds,1,6) = '202611';

-- BETTER: dựa trực tiếp vào khóa ds định dạng yyyyMMdd.
SELECT order_id
FROM fact_orders_lab
WHERE ds BETWEEN '20261101' AND '20261130';

-- BAD: implicit numeric conversion có thể phá pruning/sai semantics.
SELECT order_id
FROM fact_orders_lab
WHERE ds = 20261129;

-- BETTER: đúng data type STRING.
SELECT order_id
FROM fact_orders_lab
WHERE ds = '20261129';
~~~

**Không nói mọi built-in function đều luôn làm pruning thất bại**: MaxCompute cập nhật 2026 có hỗ trợ một số deterministic UDF và dynamic pruning; phải **đo `EXPLAIN`** chứ không chỉ phán đoán. Đặc biệt điều kiện **JOIN ON** với outer joins có thể prune một phía nhưng không phải cả hai; tài liệu `Evaluate partition pruning effectiveness` giải thích từng trường hợp LEFT/RIGHT/FULL OUTER JOIN.

### 5.4. Cẩn trọng filter trong JOIN

~~~sql
-- MaxCompute: lập hai nguồn đã filter trước khi join.
WITH orders_7d AS (
  SELECT order_id, customer_id, amount
  FROM fact_orders_lab
  WHERE ds BETWEEN '20261123' AND '20261129'
),
customers_vn AS (
  SELECT customer_id, segment
  FROM dim_customers_lab
  WHERE ds = '20261129'
)
SELECT c.segment, SUM(o.amount)
FROM orders_7d o
JOIN customers_vn c
  ON o.customer_id = c.customer_id
GROUP BY c.segment;
~~~

Với các join engines, `CTE` có thể được **inline** thay vì materialize; không được suy ra cứ có CTE là scan được giảm. Quan trọng là filter nằm ở predicate optimizer có thể push xuống source/partition. Nếu là **LEFT JOIN**, đẩy điều kiện của right table sang WHERE có thể **biến LEFT JOIN thành INNER JOIN**; giữ nguyên semantics, so row counts sau rewrite.

### 5.5. Dynamic partition pruning

Trong Spark/MaxCompute, **dynamic partition pruning (DPP)** có thể dùng keys từ dimension nhỏ để loại partitions của fact table trong lúc chạy. Không phải engine/version/plan nào cũng bật hay hiệu quả. Nếu SQL dùng subquery, nondeterministic UDF hoặc biểu thức phức tạp, kiểm tra physical plan trước/sau và số input splits thực tế.

**MaxCompute full scan safeguard:** có tham số `odps.sql.allow.fullscan` theo docs, nhưng đừng đổi project-wide setting để “chặn toàn bộ data scans” khi chưa đánh giá các ETL hợp lệ có scan lớn. Với lab nên ưu tiên **query filter + EXPLAIN + read-only project permissions**, không tùy tiện thay project settings.

## 6. Spark SQL và OSS lake: path pruning

Với Spark trên **EMR** có connector OSS phù hợp, layout Hive-style cho phép đọc chỉ ngày cần thiết:

~~~python
# PySpark trên EMR LAB: đường dẫn minh họa, KHÔNG chạy nếu chưa có quyền/chi phí.
# Endpoint, connector, credentials, OSS region phải được cấu hình đúng.
base = "oss://commerce-lake-curated/orders"
df = spark.read.parquet(base)

one_week = (
    df.where("ds >= '20261123' AND ds <= '20261129'")
      .where("region IN ('VN', 'SG')")
      .select("order_id", "region", "amount")
)
one_week.explain(mode="formatted")
~~~

**Điều cần xác minh:** physical plan có partition filters, pushed filters và read schema chỉ còn cột cần. Nếu Spark không nhận partition keys vì đường dẫn không đúng Hive-style/metadata không có, nó có thể vẫn list/read nhiều prefixes. Với Iceberg/Paimon, nên đọc **bằng catalog table API** thay vì thao tác trực tiếp vào data files bỏ qua snapshots/metadata.

### 6.1. Khi partition key nằm trong đường dẫn nhưng predicate không nhận

Ví dụ chương trình đọc trực tiếp một prefix `ds=20261129/region=VN` thay vì parent path có thể không suy ra partition columns nếu không cấu hình `basePath`. Kiểm tra schema của DataFrame, partition filters và dùng **đường dẫn/cấu hình phù hợp Spark version**.

### 6.2. CSV/JSON input và schema inference

Các file JSON/CSV từ event stream thường có schema evolution và nhiều file nhỏ. Gọi `spark.read.json(...)` mà không schema có thể cần **đọc một phần/tất cả files để suy schema**, gây overhead. Trong production ETL, nên **định nghĩa schema rõ, validate/quarantine malformed records**, chỉ convert sang curated Parquet/ORC sau khi chất lượng dữ liệu đạt.

## 7. Row-oriented vs columnar formats: vì sao Parquet/ORC được ưa dùng?

### 7.1. Row layout và column layout

~~~mermaid
flowchart TB
  IN["3 rows: id, region, amount, comment"]
  IN --> ROW["Row-oriented: mỗi row chứa đủ fields"]
  IN --> COL["Columnar: id[] / region[] / amount[] / comment[]"]
  ROW --> R["Đọc một row đầy đủ thuận tiện"]
  COL --> Q["SELECT SUM(amount) WHERE region='VN'"]
  Q --> OUT["Ít columns + compressed blocks hơn"]
~~~

| Định dạng | Kiểu chính | Ưu điểm | Hạn chế/điểm lưu ý |
|---|---|---|---|
| **CSV/TSV** | Text rows | Dễ trao đổi, xem bằng mắt, tương thích rộng | Không có type schema chuẩn, quoting/escaping, scan text nhiều |
| **JSON/JSONL** | Text rows/objects | Nested fields, logging/event flexibility | Lớn, parsing tốn CPU, schema drift |
| **Avro** | Binary row-oriented với schema | Data exchange/stream, schema evolution | Analytics chỉ đọc vài cột có thể đọc dư |
| **Parquet** | Columnar, row groups/pages | Column projection, encoding, compression, min/max stats | Không tối ưu cho cập nhật row đơn lẻ trực tiếp lên file |
| **ORC** | Columnar, stripes/indexes | Hive-oriented workloads, compression, predicate pushdown | Tính tương thích qua engines cần thử |
| **Iceberg** | **Table format** quản trị data files + snapshots | Schema/partition evolution, atomic metadata commits, snapshot reads | Metadata/manifest maintenance, catalog support |
| **Paimon** | **Table format** hỗ trợ lake streaming/upsert | Streaming changelog, primary-key table, compaction | Bucket/merge/compaction tuning, engine compatibility |

**Parquet/ORC là file format**, trong khi **Iceberg/Paimon** thường dùng Parquet/ORC/Avro hoặc data structures riêng bên dưới tùy mode. Không hỏi “chọn Parquet hay Iceberg?” như hai lựa chọn cùng tầng: có thể chọn **Iceberg table với Parquet data files**.

### 7.2. Column pruning làm giảm bytes

Một file Parquet chứa **40 cột**, query chỉ dùng `region`, `amount` và `ds`. Engine có thể tránh đọc các cột còn lại, nên scan bytes nhỏ hơn rất nhiều so với `SELECT *`. Tuy nhiên tỷ lệ không nhất thiết là `3/40`: các cột có kích thước/nén khác nhau và footer/index/partition metadata cũng phải đọc.

### 7.3. Row groups/stripes và statistics

Parquet chia thành **row groups**, mỗi group chứa column chunks và page metadata; ORC dùng **stripes** cùng indexes/stats. Nếu file **sorted/clustering theo amount hoặc customer_id**, min/max của row group có thể loại bỏ nhiều blocks khi predicate selective.

~~~text
Parquet file (minh họa)
  Footer + row group metadata
  Row group 1: customer_id [1..1000], amount [...]
  Row group 2: customer_id [1001..2000], amount [...]
  Row group 3: customer_id [2001..3000], amount [...]

WHERE customer_id BETWEEN 1001 AND 1300
  -> nếu statistics đáng tin & predicate được push xuống:
     skip group 1 và 3, đọc group 2.
~~~

Min/max không giúp nhiều nếu mỗi row group chứa các customer IDs phân tán khắp toàn bộ domain. **Sort/cluster giúp data skipping**, nhưng cần chi phí shuffle/sort khi ghi. Bloom filters/dictionaries có thể tăng khả năng loại trừ ở một số readers; support khác nhau theo format/engine/version.

### 7.4. Compression codec: tốc độ vs kích thước

| Codec | Nén/giải nén điển hình | Hướng dùng |
|---|---|---|
| **Snappy** | Thường nhanh, tỉ lệ nén trung bình | Interactive scans, Spark/Parquet phổ biến |
| **ZSTD** | Tỉ lệ nén tốt hơn ở nhiều dataset, CPU phụ thuộc mức nén | Storage/scan bytes hạn chế, cần benchmark decode CPU |
| **GZIP** | Nén tốt nhưng tính splittability phụ thuộc text/container/engine | Raw logs, interchange; không mặc định tối ưu distributed scan |
| **ZLIB** | Có trong một số ORC configurations | Chọn khi engine support/CPU chấp nhận |
| **Uncompressed** | Không tốn decode, network/storage lớn | Debug/test, rất hiếm là tối ưu TCO production |

**Đừng so chỉ kích thước file nén.** Tối ưu thực tế là tổng **CPU compress/decompress + network/storage I/O + scan time + money**. Parquet với ZSTD có thể nhỏ hơn nhưng query CPU-bound sẽ chậm hơn Snappy trong một số trường hợp.

### 7.5. Định dạng file không tự tạo partition pruning

Một thư mục chứa Parquet nhưng **không partition** vẫn phải liệt kê/đọc các row groups có liên quan. Partitioned CSV vẫn có thể bỏ qua ngày khác dù cần parse text trong partitions đã chọn. **Partition prune** và **columnar prune** là hai lớp bổ sung cho nhau.

## 8. OSS external tables trong MaxCompute: đúng vùng, quyền và định dạng

Tài liệu **MaxCompute OSS external tables 29/10/2026** ghi nhận các format như **CSV/TSV, Parquet, ORC, JSON, Avro**; với Parquet hỗ trợ các codec được công bố như **ZSTD, SNAPPY, GZIP** trong integration cụ thể. OSS bucket và MaxCompute project cần cùng region, nên dùng endpoint OSS internal và cấp role đúng phạm vi.

### 8.1. Ví dụ DDL external Parquet (môi trường lab)

~~~sql
-- MaxCompute SQL. DDL chỉ được chạy trên LAB được cấp quyền.
-- Format/location cần tuân thủ docs và cấu hình RAM role khi sử dụng.
CREATE EXTERNAL TABLE IF NOT EXISTS ext_orders_parquet_lab
(
  order_id BIGINT,
  amount   DECIMAL(18,2),
  status   STRING
)
PARTITIONED BY (ds STRING, region STRING)
STORED AS PARQUET
LOCATION 'oss://oss-ap-southeast-1-internal.aliyuncs.com/commerce-lake-lab/orders/';
~~~

**Không có bucket hoặc endpoint thật được xác nhận**; ví dụ chủ yếu mô tả cú pháp, không bảo đảm tên endpoint/region được cấp cho bạn. Trong production **RAM role/STS** cho OSS external table cần cấu hình theo hướng dẫn hiện hành và scope prefix, không nhúng **AccessKey ID/Secret** trong `LOCATION` như các ví dụ legacy.

**External table chỉ chứa metadata ánh xạ.** Xóa một external table **không mặc nhiên xóa các OSS data files** theo tài liệu. Ngược lại, xóa object OSS có thể làm query external table lỗi dù metadata vẫn còn.

### 8.2. External vs internal: lúc nào chuyển dữ liệu vào MaxCompute?

| Phương án | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| Query OSS in place bằng external table | Ít nhân bản dữ liệu, data lake dùng chung | Read/list requests, connector overhead, không tối ưu như internal ở một số workload |
| Import vào MaxCompute internal table | Tận dụng storage/optimizer nội bộ và recurring SQL | Chi phí lưu trữ kép, ETL/refresh, lifecycle |
| DLF Iceberg/Paimon managed lake | Snapshot/metadata/open table interoperability | Compaction/snapshot/manifest maintenance, support matrix |
| Serving layer Hologres/SelectDB | Low-latency repeated query với indexes/projections | Data sync, serving storage và compute fees |

Nếu cùng một dashboard quét bộ 50 GiB **20 lần/ngày**, đầu tư vào internal warehouse/mart có thể giảm job latency so với việc mỗi lần lại đọc external OSS, nhưng phải đo thực tế. Nếu dữ liệu chỉ được dùng một lần mỗi quý, **compute in place** có thể hợp lý hơn copy và duy trì bảng thứ hai.

## 9. Small-file problem: nhiều file nhỏ có thể làm query chậm hơn

### 9.1. Small files phát sinh từ đâu?

- Ingestion micro-batches ghi file theo từng phút/partition.
- Kafka/Flink sinks commit file theo checkpoint interval ngắn.
- Spark dùng quá nhiều output tasks/partitions.
- Có quá nhiều `ds×region×tenant` combinations; mỗi group có vài row.
- CDC upserts tạo nhiều files/metadata changes.
- Kết quả mỗi job ghi file mới mà không compact.

**Ví dụ giả lập:** 1 TiB Parquet được lưu thành **1.048.576 file ~1 MiB** thay vì **4.096 file ~256 MiB**. Tổng bytes gần như nhau nhưng open/list/footer overhead, metadata processing, task scheduling và request count có thể tăng cực lớn.

### 9.2. Ứng dụng tính số file theo target size

\[
N_{\mathrm{files}}\approx \left\lceil \frac{S_{\mathrm{partition}}}{F_{\mathrm{target}}}\right\rceil
\]

Với một partition có 100 GiB và file mục tiêu 256 MiB:

\[
N\approx \frac{100\times1024}{256}=400\ \text{files}
\]

**256 MiB là điểm bắt đầu benchmark, không phải chuẩn bắt buộc toàn Alibaba Cloud.** Với Parquet/Spark/OSS thường thử **128–512 MiB/file** tùy engine và concurrency; một table nhỏ <128 MiB có thể nên chỉ có 1 file. **OSS Tables (Iceberg)** năm 2026 có **auto-compaction target mặc định 512 MB** theo tài liệu OSS Tables riêng, không áp đó thành default của mọi Spark hoặc MaxCompute internal tables.

### 9.3. Quá nhiều file lớn cũng có nhược điểm

Một file cực lớn có thể:

- Giảm parallelism khi engine không split được đủ hiệu quả.
- Tạo straggler task nếu data skew.
- Gặp **limit external table** của MaxCompute cho 1 file.
- Gây write retry lớn hơn vì phải rewrite nhiều bytes.
- Không cân bằng task distribution theo partitions/row groups.

Giải pháp là **file size phù hợp partition size + row group/stripe + engine split size**. Không hợp nhất tất cả dữ liệu trong 1 file duy nhất.

### 9.4. Target file size và row group size khác nhau

- **Target file size**: kích thước một OSS object/data file sau compact.
- **Row group/stripe size**: chia block bên trong Parquet/ORC; ảnh hưởng parallelism/statistics.
- **Spark shuffle partitions**: số logical partitions/task khi shuffle, không đồng nghĩa số output files luôn bằng giá trị đó trong mọi setup.
- **Iceberg/Paimon buckets**: đơn vị phân phối data của table format, liên quan đến file writers/compaction.

Thay đổi một tham số không bảo đảm file sizes phù hợp nếu **skew data** và dữ liệu nhỏ/partition quá mịn.

## 10. Compaction, sort, Z-order và maintenance table format

### 10.1. Compaction không phải chỉ là ghép bytes

Compaction **đọc data files nhỏ → rewrite thành file lớn hơn → commit metadata/snapshot mới**. Với Iceberg/Paimon, phải dùng **writer/maintenance API hỗ trợ transactional commit**. Tự tải files về, xóa object và upload file mới dưới cùng prefix có thể **phá snapshot, manifest, CDC và reader consistency**.

~~~mermaid
flowchart LR
  BEFORE["1 partition: 2000 files × 1 MiB"] --> COMPACT["Maintenance job: rewrite + commit"]
  COMPACT --> AFTER["Ví dụ: 8 files × 250 MiB"]
  AFTER --> PRUNE["Ít file opens/tasks, có thể đọc nhanh hơn"]
  COMPACT --> SNAP["Snapshot/manifest history"]
  SNAP --> CLEAN["Expire snapshots / orphan cleanup (theo retention)"]
~~~

**Compaction bản thân cũng tốn I/O, compute, object PUT/DELETE và có thể làm write amplification.** Chỉ chạy sau khi có **threshold/file count, cost estimate, engine support, backup/retention và concurrency checks**. Với Paimon trên DLF, docs 07/2026 mô tả **adaptive compaction**, snapshot cleanup, partition lifecycle và orphan file cleanup; phải cẩn thận với retention của streaming readers và time travel.

### 10.2. Iceberg, Paimon, và không trộn maintenance commands

| Table format | Quản trị | Điểm cần vận hành |
|---|---|---|
| **Iceberg** | Snapshots, manifests, partition specs, schema evolution, rewrite data files | Cần bảo vệ snapshots/branch, concurrent readers và orphan file cleanup |
| **Paimon** | Changelog, primary-key buckets, compaction, snapshots | Bucket alignment, compaction backlog, snapshot retention |
| **Hive external Parquet** | Partition metadata/file layout do operator/engine giữ | Không có snapshot transaction tự nhiên chỉ vì files Parquet |
| **MaxCompute internal** | Storage internals của MaxCompute | Không thao tác Parquet object compaction như OSS table |

**OSS Tables Iceberg** có cơ chế auto-compaction và strategy **binpack/sort/Z-order** theo tính năng; không giả định DLF Paimon sử dụng giống một lệnh Iceberg `rewrite_data_files`. Dùng đúng version, API và catalog của table.

### 10.3. Sorting / clustering / Z-order

- **Sort by customer_id:** row groups có min/max hẹp hơn cho point/range lookup, nhưng write có shuffle/sort cost.
- **Cluster data:** gom các rows liên quan để giảm file scan cho query phổ biến.
- **Z-order:** sắp xếp theo nhiều chiều trong engine/format có hỗ trợ để cải thiện data skipping, nhưng effectiveness tùy distribution và predicate.
- **Bucket/hash distribution:** giảm skew/match join co-location khi engine planner hỗ trợ; không đồng nghĩa partitioning theo đường dẫn.

Không áp Z-order cho mọi data lake. Nếu workload là dashboard toàn bộ tháng không filter customer/region, sort có thể tốn compute mà ít cải thiện pruning.

## 11. Spark write tuning: số file được quyết định như thế nào?

Khi ghi một DataFrame, số files thường phụ thuộc số Spark tasks/output partitions, số partition values, partitioner, format writer và policy `maxRecordsPerFile`. Không có định luật “DataFrame 100 partitions = đúng 100 files” trong mọi job nếu mỗi task ghi tới nhiều partition paths hoặc dữ liệu quá nhỏ.

### 11.1. Minh họa phân vùng Spark trên EMR

~~~python
# PySpark trên EMR LAB, không chạy lên bucket production.
# spark, cleaned_df, connector OSS và quyền IAM được giả định đã có.
# Tùy pipeline, áp dụng schema/quality validation trước khi ghi.
from pyspark.sql import functions as F

curated = (
    cleaned_df
    .select("order_id", "amount", "status", "event_time_utc", "ds", "region")
    .filter(F.col("ds").between("20261123", "20261129"))
    .filter(F.col("region").isin("VN", "SG"))
)

# Bước repartition giúp phân phối theo partition keys nhưng vẫn có skew.
# Tham số 24 là ví dụ để benchmark; không phải mặc định tối ưu.
balanced = curated.repartition(24, "ds", "region")

# Chỉ ghi khi đích LAB là path mới/được phép tạo.
# errorifexists để tránh overwrite dữ liệu hiện có.
(
    balanced.write
    .mode("errorifexists")
    .option("compression", "snappy")
    .partitionBy("ds", "region")
    .parquet("oss://commerce-lake-lab/output/orders/")
)
~~~

**Cảnh báo quan trọng:** `repartition(24, "ds", "region")` hash theo **cặp partition keys**, nên **một ngày/region nóng có thể dồn vào một task**, gây file lớn/straggler. Trong production cần chọn partitioning theo workload, có thể bổ sung salting hoặc phân phối trong partition, đo output files và tránh tạo quá nhiều tasks. `coalesce(1)` để “có một file” là anti-pattern với dữ liệu lớn vì dồn vào một executor.

### 11.2. `maxRecordsPerFile` không phải kích thước MiB

Spark có option giới hạn số **records/file**, nhưng record width và compression ratio biến động. 1 triệu events chứa JSON payload lớn khác 1 triệu rows chỉ có 3 cột integer. Để giữ file sizes gần **128–512 MiB** khi thích hợp, cần:

- Đo **bytes/row sau nén** của từng dataset.
- Kiểm tra file size distribution sau ghi.
- Benchmark số tasks/shuffle partitions.
- Chạy compaction có snapshot-safe procedure nếu table format hỗ trợ.
- Phát hiện partition có 10 KiB dữ liệu: **không thể ép thành file 256 MiB** mà không thay grain hoặc tích lũy thêm dữ liệu.

### 11.3. Adaptive Query Execution (AQE)

Spark AQE có thể gộp shuffle partitions nhỏ, xử lý skew joins và đổi join strategy dựa trên runtime statistics trong phiên bản được hỗ trợ. Không tự động tối ưu mọi file output hoặc loại bỏ hoàn toàn small files. Kiểm tra **AQE config, final physical plan và Spark UI**; một job có AQE bật vẫn có thể ghi hàng nghìn objects do partition fan-out.

## 12. SQL rewrite: filter sớm, chỉ lấy cột cần và giảm shuffle

### 12.1. Tránh `SELECT *`

~~~sql
-- BAD: trả toàn bộ payload lớn trong fact table.
SELECT *
FROM fact_events_lab
WHERE ds = '20261129';

-- BETTER: chỉ đọc cột phục vụ báo cáo.
SELECT event_type, COUNT(*) AS total
FROM fact_events_lab
WHERE ds = '20261129'
  AND region = 'VN'
GROUP BY event_type;
~~~

**Column pruning** hiệu quả với MaxCompute storage nội bộ hoặc Parquet/ORC readers có hỗ trợ. Với JSON text lớn, parser vẫn có thể phải scan từng record để đọc field cần, nên chuyển raw data thành curated columnar giúp giảm I/O.

### 12.2. Filter trước JOIN và tổng hợp khi hợp lệ

~~~sql
-- Query báo cáo: chỉ lấy đơn paid trong ngày và khách hàng active.
WITH paid_orders AS (
  SELECT customer_id, amount
  FROM fact_orders_lab
  WHERE ds = '20261129'
    AND region = 'VN'
    AND status = 'PAID'
),
active_customers AS (
  SELECT customer_id, segment
  FROM dim_customers_lab
  WHERE ds = '20261129'
    AND is_active = TRUE
)
SELECT c.segment,
       SUM(o.amount) AS revenue
FROM paid_orders o
JOIN active_customers c
  ON o.customer_id = c.customer_id
GROUP BY c.segment;
~~~

Đây là **cú pháp SQL minh họa** cho một engine hỗ trợ các bảng/kiểu này. `is_active` của dimension là boolean; cần đổi literal theo schema/MaxCompute type system thực. Tối ưu muốn kiểm tra ở plan: scan chỉ partition mục tiêu, projection ít cột, số input rows vào JOIN thấp.

**Pre-aggregation** có thể giảm dữ liệu shuffle nếu business semantics cho phép. Nhưng nếu aggregate orders theo customer trước rồi join vào một bảng dimension có **1:n rows/customer**, SUM có thể bị nhân đôi. Đừng “tối ưu” làm sai doanh thu.

### 12.3. Đổi kiểu/DATE function trên filter

Nếu table partition `ds STRING` dạng `yyyyMMdd`:

~~~sql
-- Dễ làm optimizer không dùng hiệu quả partition key:
SELECT SUM(amount)
FROM fact_orders_lab
WHERE TO_DATE(ds, 'yyyymmdd') >= DATE '2026-11-23';

-- Nên dùng filter trực tiếp trên ds đã được chuẩn hóa:
SELECT SUM(amount)
FROM fact_orders_lab
WHERE ds >= '20261123' AND ds <= '20261129';
~~~

`TO_DATE`/`DATE` syntax trong ví dụ đầu là **minh họa rủi ro**, không phải portable SQL đã được xác nhận cho mọi MaxCompute/EMR versions. **Điểm cốt lõi** là predicate trên partition key phải đủ đơn giản/deterministic; kiểm tra `EXPLAIN` trước khi kết luận.

### 12.4. JOIN order và broadcast

Với Spark SQL:

- **Broadcast hash join** cho dimension nhỏ có thể tránh shuffle fact table.
- **Sort-merge join** thích hợp khi hai bên lớn hoặc broadcast không đủ memory.
- Dynamic filters/bloom filters giúp giảm rows đi qua joins trong một số engines.
- Shuffle partitions quá ít làm mỗi task nặng; quá nhiều tạo scheduling overhead.

**Không dùng broadcast hint cho dimension vài chục GiB** trừ khi đã xác minh tài nguyên; OOM ở executors làm job thất bại. Không tự gán một ngưỡng broadcast cố định cho tất cả EMR/Spark versions.

### 12.5. GROUP BY, DISTINCT và window functions

- `COUNT(DISTINCT user_id)` trên hàng tỷ rows có thể shuffle lớn; cân nhắc pre-aggregate theo ngày/region hoặc approximate distinct **nếu business cho phép sai số**.
- `ORDER BY` toàn cục có thể cần global sort, tăng shuffle/latency.
- `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY event_time)` có thể gây skew nếu một customer có hàng triệu events.
- `JOIN` thiếu điều kiện gây Cartesian product và job cực đắt.

**Metric performance không được thay đổi chỉ số nghiệp vụ**. Nếu chuyển exact COUNT DISTINCT sang approximate thì cần công bố **error bound/algorithm và yêu cầu chấp nhận**; không thay âm thầm để giảm giá.

## 13. Skew: tối ưu phân phối dữ liệu quan trọng không kém định dạng

### 13.1. Ví dụ một key quá nóng

Một báo cáo `GROUP BY merchant_id` có 500 triệu events; merchant A chiếm 45% rows, 10.000 merchants khác chia 55%. Dù Spark có 200 tasks, nhóm của merchant A có thể làm **một reducer** chậm gấp nhiều lần còn tasks khác đã xong.

~~~mermaid
flowchart TB
  SRC["500M rows"] --> SH["Shuffle by merchant_id"]
  SH --> A["Reducer A: 225M rows"]
  SH --> O["Các reducers khác: chia 275M rows"]
  A --> WAIT["Job chờ straggler"]
  O --> WAIT
  WAIT --> SOL["Pre-aggregate, salting/2-stage aggregation, AQE skew"]
~~~

**Tách partition theo merchant_id trên storage** có thể còn làm nổ partition count. Nếu workload là hot merchant, vấn đề nằm ở **hash distribution/shuffle skew**, cần chiến lược khác.

### 13.2. Các cách xử lý skew

1. Đo **per-task input bytes, processing time, spill, max/min row count** trong Spark UI hoặc Logview.
2. Chuyển aggregate thành **hai tầng** khi phép tổng hợp có tính kết hợp (SUM/COUNT), xử lý hot key bằng salting nếu phù hợp.
3. Dùng `broadcast` đối với bảng dimension nhỏ để giảm shuffle.
4. Bật và kiểm tra **AQE skew join** theo version.
5. Chia hot key thành **buckets** rồi gộp lần cuối, nếu nghiệp vụ có thể làm mà không nhân đôi số liệu.
6. Đánh giá **distribution/clustering** của Hologres/SelectDB nếu serving queries theo hot key.

**Không áp salting một cách mù quáng cho `COUNT DISTINCT` hoặc transaction semantics**; phải bảo toàn correctness qua bước merge và bảo đảm không nhân duplicates.

## 14. Query optimizer và statistics: tại sao cùng SQL có plan khác nhau?

MaxCompute là **cost-based optimizer (CBO)**. Nó dùng **metadata** như row counts, column statistics, cardinality và độ rộng chuỗi để ước lượng join order, data distribution và resource cost. Tài liệu 08/2026 mô tả **Analyze asynchronous collection** và **Freeride/synchronous statistics collection** theo engine/config.

| Metadata | Tác dụng |
|---|---|
| Row count/table size | Ước lượng scan và chọn join strategy |
| NDV (number of distinct values) | Ước lượng độ chọn lọc filter và join cardinality |
| Min/max/histogram | Data skipping/selectivity khi hỗ trợ |
| Column length/null fraction | Size estimate, memory và shuffle |
| Partition/file stats | Dự toán partitions và file reads |
| Runtime feedback | AQE/dynamic filters thay đổi plan khi chạy |

### 14.1. Sau backfill/compaction nên làm gì?

Nếu một partition tăng từ 2 GiB lên 200 GiB mà stats vẫn cũ, optimizer có thể chọn broadcast hoặc parallelism không phù hợp. Cần:

- Xem statistics freshness.
- Thu thập statistics bằng **cơ chế chính thức của engine**, có quyền/chi phí hợp lệ.
- So `EXPLAIN` trước/sau.
- Benchmark trong time window đã duyệt.
- Theo dõi metadata collection lag và cost.

**Đừng chạy `ANALYZE TABLE` hoặc tác vụ stats/update trên production chỉ để kiểm tra trong bài học.** “Read-only explain” thường an toàn hơn, còn statistics collection có thể đọc dữ liệu quy mô lớn, tốn tài nguyên và thay optimizer behavior.

### 14.2. Giám sát plan regressions

Lưu cùng một tập thông tin trước/sau mỗi thay đổi:

~~~text
Query fingerprint:
Engine/version:
Catalog + table format:
Snapshot/partition count:
Input rows and bytes scanned:
Number of files opened:
Partitions pruned / total:
Join strategy:
Shuffle read/write + spill:
Skew: max/median task runtime:
Wall time p50/p95:
Resources and billed consumption:
Date/owner/change ticket:
~~~

Số lượng files giảm mà query latency tăng có thể xảy ra khi file size quá lớn làm giảm parallelism hoặc codec mới làm CPU bottleneck. **Đo nhiều biến**, không đánh giá từ một chỉ số.

## 15. Index, partition và materialized views: ba thứ không thay thế nhau

| Cơ chế | Trường hợp tốt | Không làm được mặc định |
|---|---|---|
| Partition theo ngày | Query giới hạn ngày | Point lookup order_id trong ngày có hàng tỷ rows |
| Sort/clustering theo customer | Row-group skipping, locality | Tìm record theo arbitrary column không được sort |
| Secondary index/serving index | Truy vấn lặp lại trên dimension cụ thể | Đảm bảo giá thấp khi có nhiều indexes |
| Materialized aggregate | Dashboard SUM/COUNT theo ngày/region | Trả chi tiết từng event nếu chỉ lưu aggregate |
| Cache query result | Lặp query giống nhau, dữ liệu không đổi | Tự giải quyết invalidation/freshness |
| Parquet/ORC columnar | Column projection, compression | Tự prune time partitions khi layout không hỗ trợ |
| Iceberg/Paimon metadata | Snapshot, schema/partition evolution | Tự compact miễn phí, schema migration luôn thành công |

**Thử giảm dữ liệu phải đọc bằng partition và projection trước**, sau đó mới xem tăng compute. Đẩy compute từ 16 lên 64 workers có thể chỉ khiến 64 workers cùng quét dữ liệu không cần thiết.

## 16. Table formats: Iceberg, Paimon và schema evolution

### 16.1. Iceberg metadata khác Hive paths

**Apache Iceberg** lưu snapshot, manifests, data files và partition spec trong metadata. Partition có thể dùng **hidden transforms** như day(timestamp), bucket(id), truncate(string), tùy engine implementation. Query có thể prune dựa metadata dù directory name **không** chứa `ds=...` theo kiểu Hive.

**Đừng tự sửa hoặc xóa file ở OSS path đang được Iceberg table quản lý.** Snapshot có thể còn tham chiếu file cũ cho time-travel/readers; xóa ngoài commit protocol dẫn tới truy vấn lỗi hoặc dữ liệu thiếu.

### 16.2. Paimon cho streaming và upsert

**Apache Paimon** thích hợp workflow stream/batch, primary-key tables, changelogs và compaction khi đúng engine/version. Table data format và bucket count ảnh hưởng write parallelism; quá nhiều buckets với ít data tạo **small files** và resource pressure, quá ít gây hotspot.

DLF 2.0 năm 2026 hỗ trợ **automatic storage optimization** cho Paimon gồm compaction, snapshot expiration, partition lifecycle và orphan cleanup. Tài liệu DLF có cảnh báo **partitioning quá mịn** làm số active partitions lớn và tăng resource requests/CU-hours cho maintenance.

### 16.3. Schema evolution là hợp đồng, không chỉ thay cột

| Thay đổi | Khả năng compatibility | Kiểm tra |
|---|---|---|
| Thêm nullable column | Thường dễ hơn | Readers cũ, default/null semantics |
| Rename column | Tùy table format field IDs/catalog | Older readers và batch jobs |
| Widen INT→BIGINT | Có thể hỗ trợ | Cast, schema registry, decimal precision |
| STRING→INT | Có thể fail khi có dữ liệu sai | Quarantine/backfill |
| Drop column | Rủi ro với consumers và audit | Lineage, retention, rollback |
| Partition spec evolution | Iceberg có support theo API | Query pruning, backfill và metadata |
| Change timezone type | Rất nhạy | UTC/offset, week/day boundaries |

**Parquet metadata schema không tự giải quyết việc app cũ đọc cột mới**. Dùng data contract và versioning, kiểm thử batch/report trước khi đổi production.

### 16.4. Snapshot retention và GDPR

Quản trị snapshots cần cân bằng:

- **Giữ dài** để hỗ trợ time travel, replay, rollback khi data pipeline sai.
- **Dọn snapshots cũ** để tránh storage/metadata costs tăng không giới hạn.
- **Xóa PII** phải xét dữ liệu còn nằm trong snapshots/backup/object versions, không chỉ current table view.
- **Streaming readers** có thể cần snapshots/checkpoints còn tồn tại; expire sớm làm recovery lỗi.

Không dùng orphan file cleanup khi chưa xác minh **minimum age, concurrent writers, active readers, backup/restore và retention policy**. Đây là thao tác destructive nếu chọn sai threshold.

## 17. Ingestion, late data và chiến lược backfill

### 17.1. Thiết kế các tầng data

| Lớp | Mục tiêu | Ví dụ định dạng |
|---|---|---|
| **Bronze/raw** | Giữ events gốc để replay, audit | JSON/Avro trên OSS, append-only |
| **Silver/clean** | Schema sạch, timezone chuẩn, dedup | Parquet/ORC hoặc Paimon/Iceberg table |
| **Gold/serving** | Metrics/aggregates cho BI/API | MaxCompute mart, Hologres/SelectDB |

Một `fact_orders` có thể **partition theo business_date** ở Silver/Gold, trong khi Bronze giữ **ingestion_date** để truy vết arrival. Khi đến late events, hệ phải biết partition nào cần tính lại và khi nào dashboard coi partition “final”.

### 17.2. Backfill có điều kiện

Giả sử ngày 2026-11-28 bị thiếu 10% events do nguồn gửi muộn. Cần:

1. Xác định **scope** từ watermarks/source offsets.
2. Xây lại chỉ partition `ds=20261128` và các aggregates liên quan.
3. Dedup theo **event_id/order_id và version**; tránh double count.
4. Chạy phép so row count/business totals/hash trước/sau trên staging.
5. Commit atomic snapshot hoặc dùng thao tác partition-specific được hỗ trợ; không `INSERT OVERWRITE` toàn table.
6. Publish “partition ready” cho downstream DataWorks/job dependencies.
7. Ghi audit manifest, rollback strategy và expiry của intermediate files.

**Cảnh báo:** với Hive-style data lake không có transaction manager, một overwrite có thể khiến readers thấy data chưa hoàn tất. Với Iceberg/Paimon, sử dụng **transactional table writes** và quản lý snapshot; không tự bảo đảm ACID cho toàn bộ workflow bao gồm BI và cache.

### 17.3. DataWorks scheduling và partition readiness

Job chạy 00:05 mỗi ngày không có nghĩa partition ngày trước đã đủ dữ liệu. Phải có **upstream success marker, watermark, quality gates và backfill orchestration**. Nếu downstream chỉ dựa vào `MAX(ds)`, nó có thể xem partition vừa tạo nhưng chưa ingest xong là dữ liệu hoàn chỉnh.

**Availability của partition là một data contract:** gồm version, row count, freshness timestamp, quality status và expected SLA; không chỉ là “OSS prefix tồn tại”.

### 17.4. RPO/RTO cho dữ liệu phân tích

**RPO (Recovery Point Objective)** của pipeline là lượng dữ liệu có thể mất hoặc phải phát lại tối đa nếu job/storage/metadata lỗi; **RTO (Recovery Time Objective)** là thời gian tối đa cần để khôi phục bảng/query phục vụ báo cáo. Với raw events còn trên OSS và Kafka/SMQ offsets đủ retention, một bảng Silver bị ghi sai có thể được dựng lại, nhưng **thời gian reprocess 8 TiB** có thể vượt RTO nếu chỉ có một cụm compute nhỏ. Cần giữ **source manifest, CDC offsets, table snapshots và mã pipeline versioned** trong retention được duyệt, kiểm chứng restore/replay trên lab. Replication/copy dữ liệu không tự thay thế backup hay bảo đảm snapshot đúng; khi có sự cố nên ưu tiên **snapshot rollback/restore được table format hỗ trợ** thay vì xóa object files trực tiếp.

## 18. Data quality: query nhanh mà sai vẫn là thất bại

Đo kết quả trước và sau chuyển CSV→Parquet, repartition/compaction và SQL rewrite:

| Kiểm tra | Ví dụ |
|---|---|
| **Row count** | Count của từng `ds, region` giữ nguyên |
| **PK uniqueness** | `COUNT(*)` và `COUNT(DISTINCT order_id)` hợp lệ theo semantics |
| **Financial totals** | SUM amount theo loại tiền, tax và refunded states |
| **Null/default handling** | Missing JSON field không biến thành 0 sai |
| **Timestamp boundaries** | UTC midnight và timezone kinh doanh |
| **Decimal precision** | DECIMAL(18,2) không biến thành float |
| **Encoding** | Unicode/tiếng Việt và ký tự đặc biệt |
| **Duplicates** | CDC retries không nhân đôi orders |
| **Schema evolution** | New nullable columns không làm đọc bản cũ lỗi |
| **Cross-engine semantics** | MaxCompute/Spark/Hologres SQL xử lý null/round khác nhau |
| **Partition completeness** | Không sót late events hoặc ngày giao nhau |
| **Security** | PII masked, quyền table/column/row được áp đúng |

**Đừng so chỉ row counts**: cùng số rows vẫn có thể sai amount, status, customer_id hoặc currency. Với datasets cực lớn, dùng **per-partition aggregates, checksums, sampling và invariants** theo khung kiểm tra đã được duyệt; full scans tốn tài nguyên phải có ngân sách.

## 19. Sizing: tính thử scan reduction và file count

### 19.1. Bài toán 8 TiB dữ liệu

Giả sử một bảng dữ liệu **8 TiB được phân bố đều** theo **365 ngày** và **4 regions** (số giả lập). Dashboard chỉ đọc **7 ngày ở 1 region**. Nếu partition pruning làm việc hoàn hảo:

\[
f_{\mathrm{partitions}}=
\frac{7}{365}\times\frac{1}{4}
\approx0.004795
\]

Từ tổng 8 TiB, lượng dữ liệu logic nằm trong các partitions được chọn:

\[
S_{\mathrm{partitioned}}\approx 8\times0.004795
=0.03836\ \mathrm{TiB}
\approx39.3\ \mathrm{GiB}
\]

**Không khẳng định “query billing giảm đúng 99,52%”**: đó là tỉ lệ phân hoạch logic dưới giả định **uniform**; optimizer vẫn có metadata scan, shuffle, joins, caching và billing theo tài nguyên/meter riêng. Nếu region VN chứa 70% data, phép tính theo một phần tư là sai.

### 19.2. File size planning

Giả sử 39,3 GiB dữ liệu được chọn, target **256 MiB compressed/file**:

\[
N_{\mathrm{files}}\approx\frac{39.3\times1024}{256}\approx157
\]

Nếu chọn file ~16 MiB thì cần khoảng **2.515 files**. Tuy nhiên một query có thể đọc **chỉ các cột cần thiết** từ Parquet và bỏ qua row groups; số bytes thực đọc còn tùy data layout. Không dựa vào file count duy nhất để suy ra latency.

### 19.3. Ước lượng cost theo usage

Đối với dữ liệu scan-based hoặc compute-based:

\[
C_{\mathrm{job}}\approx
C_{\mathrm{compute}}+
C_{\mathrm{storage\ I/O}}+
C_{\mathrm{OSS\ requests}}+
C_{\mathrm{network}}+
C_{\mathrm{maintenance}}
\]

Nếu một hệ trả phí theo **CU-hours** hoặc slot-hours, lượng bytes giảm không nhất thiết giảm giá tuyến tính khi resource reservation vẫn giữ nguyên. Nếu đơn giá tính theo bytes processed, pruning có thể tác động trực tiếp hơn; **hãy đọc billing mode thật của MaxCompute/EMR/OSS/DLF**, không gộp tất cả thành một $/TiB scan.

## 20. Chi phí thực tế của các phương án

| Hạng mục | Khi bị tăng | Cách kiểm soát |
|---|---|---|
| **MaxCompute SQL compute** | Full scans, JOIN shuffle lớn, query retry | Partition/column pruning, CBO stats, query plan, quotas |
| **EMR compute** | Executors chạy lâu, shuffle spill, large cluster idle | Autoscaling với limit, AQE, timeouts, right-size cluster |
| **OSS storage** | Dữ liệu raw+curated trùng, snapshots cũ | Lifecycle, compression, data retention rõ |
| **OSS API requests** | Millions of tiny files, repeated HEAD/GET/LIST | Compaction, target file size, caching |
| **OSS traffic** | Cross-region/Internet data movement | Same-region architecture, nội bộ đúng endpoint |
| **DLF metadata/maintenance** | Nhiều tables/partitions, compaction/cu-hours | Adaptive policies, compact thresholds, lifecycle |
| **Indexes/materialized outputs** | GSI/search/index files, repeated copy | Index selection và cost attribution |
| **DataWorks tasks** | Quá nhiều schedules/retries/backfills | Workflow dependencies, SLA và retry budget |
| **SLS/ARMS/CloudMonitor** | Log volume/retention quá lớn | Sampling, structured logs, index/retention policies |
| **Ops & incidents** | Failed jobs, late partitions, data corruption | Quality gates, lineage, automated rollback |

### 20.1. FinOps guardrails

- Gắn resource tags: `owner`, `project`, `environment`, `cost-center`, `data-classification`.
- Ghi **billed resource time/scan bytes/job ID** cùng business metric (ngày, số orders).
- Xác định **max daily job cost, max concurrent backfills và allowed window**.
- Cảnh báo partition scan count, unexpected fullscan, query duration, retries và billing spikes.
- Không giữ EMR test cluster hoặc DLF compaction job chạy vô hạn.
- Dọn object test, snapshots/backup và metadata **qua quy trình duyệt**, không dùng xóa hàng loạt prefix.
- Bật dữ liệu chi phí theo account/region và kiểm tra OSS access fees/cross-region transfer riêng.

## 21. Bảo mật và quản trị dữ liệu

### 21.1. Quyền trên nhiều tầng

| Lớp | Nội dung kiểm soát |
|---|---|
| **RAM/STS** | Người/ứng dụng nào được gọi API MaxCompute/OSS/DLF/EMR |
| **MaxCompute projects/table permissions** | Query/read/write/DDL ở đúng table/partition |
| **OSS bucket & prefix policy** | `GetObject`/`PutObject` theo prefix, encryption/KMS |
| **DLF catalog governance** | Metadata/lineage/table policies, nếu edition hỗ trợ |
| **EMR runtime role** | Cluster/node/job credentials, không nhúng AccessKey |
| **Data masking / column access** | PII được mask/deny theo business role |
| **Network** | VPC, internal OSS endpoint, cross-region egress policy |
| **Audit** | ActionTrail/control plane, data access logs theo dịch vụ |
| **Retention** | Lifecycle, snapshots, backups, privacy deletion |

**Một path giống `oss://.../orders` không thể là permission boundary duy nhất.** Tài liệu và IAM cần quy định chính xác principal, prefix và allowed actions. Không đưa long-lived AccessKey/Secret vào **SQL `LOCATION`, Spark config, Git, notebook logs**. Dùng RAM role + STS, KMS và network isolation phù hợp.

### 21.2. Partitioning không thay row-level security

Nếu lưu `tenant_id` trong partition path, một user được quyền List/Get toàn bucket có thể đọc tenants khác dù query logic chỉ filter tenant của họ. **Partition pruning là tối ưu hiệu năng, không phải cơ chế authorization**. Áp table/column/row-level policies nếu sản phẩm hỗ trợ, đồng thời IAM/bucket prefix isolation ở data lake.

### 21.3. Xóa partition và dữ liệu nhạy cảm

Xóa `ds=20260101` khỏi metadata không luôn xóa OSS objects, snapshots, object versions, replicas hoặc backups. Data privacy deletion phải được kiểm tra ở **mọi bản sao**: raw, curated, snapshots, exports, BI cache và SLS. Không xóa table/partition production trong lab, kể cả muốn dọn data cũ; yêu cầu owner, retention policy và restore plan.

## 22. Observability và điều tra truy vấn chậm

### 22.1. Dashboard gợi ý

| Metric | Vì sao quan trọng |
|---|---|
| **Selected partitions / total** | Phát hiện pruning không hoạt động |
| **Input scan bytes / rows** | Chứng minh tiết kiệm I/O |
| **Column read set** | Phát hiện `SELECT *` hoặc đọc payload thừa |
| **File count / avg / p95 file size** | Phát hiện small-file/large-file skew |
| **Object GET/HEAD/LIST count** | OSS request overhead |
| **Task count / queue wait / max task time** | Parallelism và stragglers |
| **Shuffle bytes / spill** | JOIN/GROUP BY tốn memory/network |
| **CPU/Memory/GC/IO** | Giải nén, OOM, node saturation |
| **Partition freshness/lag** | Late data và job dependencies |
| **DLF compaction backlog/snapshot count** | Maintenance debt |
| **Job p50/p95 duration và failures** | SLA của pipeline |
| **Compute CU-hours / scan billed amount** | FinOps và cost regression |

### 22.2. Công cụ Alibaba Cloud

- **MaxCompute Logview / Explain:** nhìn stages, data source, partitions, resource consumption và slow operators.
- **DataWorks task logs/scheduling:** biết dependency nào block pipeline và các partition “ready” hay chưa.
- **EMR Spark UI / History Server:** quan sát executor/task skew, shuffle spill, job/SQL physical plans.
- **OSS monitoring / request logs:** GET/LIST/HEAD, 4xx/5xx, bandwidth và request spikes.
- **DLF Catalog/Storage Optimization:** compaction, snapshot lifecycle, CU-hours/resource usage.
- **CloudMonitor/SLS/ARMS** theo integration: infra metrics, logs, traces và cảnh báo.

### 22.3. Trình tự điều tra

~~~mermaid
flowchart TD
  S["Query chậm hoặc đắt"] --> A{"Selected partitions hợp lý?"}
  A -->|"Không"| P["Sửa WHERE / partition design"]
  A -->|"Có"| B{"Quá nhiều files hoặc input bytes?"}
  B -->|"Có"| F["Column pruning / format / compaction"]
  B -->|"Không"| C{"Shuffle/spill/skew cao?"}
  C -->|"Có"| J["Rewrite JOIN/GROUP BY / AQE / stats"]
  C -->|"Không"| D{"CPU/network/queueing cao?"}
  D -->|"Có"| R["Right-size resources / check OSS endpoints"]
  D -->|"Không"| Q["Trace data quality / caches / external dependencies"]
  P --> V["EXPLAIN + load-test + correctness verify"]
  F --> V
  J --> V
  R --> V
  Q --> V
~~~

**Một lần chạy chậm không đủ kết luận file format sai.** Cần so cùng data snapshot, partition count, query parameters, cluster size, concurrency, cache warm state và nguồn network.

## 23. Lab 1 — Tính pruning và chọn partition key

**Mục tiêu:** hoàn thành thiết kế mà không tạo tài nguyên cloud.

### 23.1. Bối cảnh

Một nền tảng bán hàng có **8 TiB** events, retention 365 ngày, bốn vùng kinh doanh có load gần cân bằng. Dashboard thường lọc:

- `ds`: 7 ngày gần nhất.
- `region`: một trong bốn vùng.
- `event_type`: 10% rows, ít chọn lọc khác nhau giữa vùng.
- Group theo `product_category`.

**Yêu cầu:** dưới 50 GiB logic bytes sau partition pruning (không tính compression/statistics), không quá 60.000 partitions MaxCompute, metadata overhead chấp nhận được.

### 23.2. Thiết kế A/B/C

| Phương án | Partition keys | Số partitions giả định | Đánh giá |
|---|---|---:|---|
| **A** | `ds` | 365 | Ít partitions, nhưng region vẫn đọc dư |
| **B** | `ds,region` | 365×4 = 1.460 | Hợp lý khi query luôn lọc cả hai |
| **C** | `ds,region,user_id` | 365×4×500.000 | Vượt giới hạn nghiêm trọng |

Với B, scan logic ~39,3 GiB nếu phân bố đều, thỏa ngưỡng giả định. Với A, đọc 7 ngày cả bốn regions khoảng **157 GiB**, chưa thỏa target. Dù `event_type` chỉ 10%, nó có thể được lọc bằng predicate pushdown/row group skipping nếu data layout giúp, **không nhất thiết tạo thêm cấp partition**.

### 23.3. Thực hành EXPLAIN (chỉ đọc khi được cấp lab)

~~~sql
-- Chỉ sử dụng trong MaxCompute project được cấp quyền.
EXPLAIN
SELECT region, product_category, COUNT(*) AS events
FROM fact_events_lab
WHERE ds BETWEEN '20261123' AND '20261129'
  AND region = 'VN'
  AND event_type = 'view'
GROUP BY region, product_category;
~~~

Ghi số **selected partitions**, operators, scan bytes estimated. Nếu `EXPLAIN` chỉ ra fullscan, kiểm tra schema, loại literal, filter pushdown và data catalog. Không thay đổi project setting, DDL hoặc chạy query fullscan ngoài ngân sách.

## 24. Lab 2 — Chọn CSV, Parquet, ORC và sizing files

### 24.1. Dataset giả lập

Một nguồn clickstream gửi **400 GiB/ngày** dữ liệu raw CSV, gồm **32 cột**. Query báo cáo dùng **5 cột**: `ds`, `region`, `event_type`, `product_id` và `amount`. Sau chuyển sang Parquet Snappy, dung lượng curated giả định **120 GiB/ngày** (số học tập; không phải tỷ lệ nén sản phẩm cam kết).

| Phương án | Dung lượng/day | Files/day | Giả định |
|---|---:|---:|---|
| Raw CSV | 400 GiB | 409.600 | Mỗi file ~1 MiB |
| Parquet Snappy, chưa compact | 120 GiB | 122.880 | Mỗi file ~1 MiB |
| Parquet Snappy, compact 256 MiB | 120 GiB | ~480 | File mục tiêu 256 MiB |
| ORC ZLIB, compact | Chưa đo | Chưa đo | Không được bịa compression ratio |

**Bài yêu cầu:** tính file count, nêu tác động OSS GET/LIST và file open overhead, giải thích vì sao Parquet có thể giảm scan bytes khi chỉ đọc 5 cột, và xác định thời điểm nên benchmark ORC/ZSTD.

### 24.2. Kỳ vọng

- Parquet columnar + nén làm giảm lưu trữ/column reads, nhưng **CPU decode** cần đo.
- Compaction giảm file count từ hàng trăm nghìn xuống hàng trăm, nhưng có **compute và snapshot costs**.
- Không giả định query 5/32 cột đọc chính xác 15,625% bytes; cột rộng hẹp khác nhau.
- Nếu query dùng UDF parse toàn bộ JSON payload, column projection có thể ít lợi ích.
- Khi dữ liệu được ghi liên tục, cần **scheduled/automatic compaction và watermark**, không compact trong lúc writer commit mà thiếu protocol.

## 25. Lab 3 — Tối ưu một truy vấn doanh thu

### 25.1. Query baseline có vấn đề

~~~sql
-- SQL minh họa, chỉ đọc bảng LAB.
SELECT *
FROM fact_orders_lab o
JOIN dim_customers_lab c
ON o.customer_id = c.customer_id
WHERE o.ds = '20261129';
~~~

Tình huống có vấn đề:

- `SELECT *` đọc quá nhiều columns/payload.
- Không filter partition `ds` của dimension nếu bảng dimension có snapshot theo ngày.
- Join có thể tạo duplicate rows nếu dimension không unique theo `customer_id`.
- Không aggregate theo mục tiêu dashboard, trả quá nhiều rows qua network.

### 25.2. Phiên bản tối ưu có kiểm soát

~~~sql
-- SQL cho mục đích học, giả định dim_customers_lab
-- có đúng 1 record/customer trong ds='20261129'.
WITH today_orders AS (
  SELECT customer_id, amount
  FROM fact_orders_lab
  WHERE ds = '20261129'
    AND region = 'VN'
    AND status = 'PAID'
),
today_customers AS (
  SELECT customer_id, segment
  FROM dim_customers_lab
  WHERE ds = '20261129'
)
SELECT c.segment, SUM(o.amount) AS revenue
FROM today_orders o
JOIN today_customers c
  ON o.customer_id = c.customer_id
GROUP BY c.segment;
~~~

### 25.3. Verification checklist

| Điểm kiểm chứng | Bằng chứng cần nộp |
|---|---|
| Partition prune ở cả hai bảng | `EXPLAIN` / Logview sources |
| Chỉ đọc cột cần thiết | Projection/read schema |
| Join key unique ở dimension | COUNT/NDV/unique invariant |
| Row count và doanh thu đúng | Aggregates matched với baseline có semantics tương đương |
| Ít scan/shuffle hơn | Input bytes và shuffle metrics |
| p95 runtime thấp hơn | Nhiều lần chạy cùng setup |
| Không tăng phí vì tuning jobs | Cost-per-run / resource usage |
| Không xử lý sai refunds/duplicates | Business logic review |

**Lưu ý:** hai query nêu trên **không tương đương semantics** (query baseline trả rows thô, query thứ hai aggregate). Để đo *before/after optimization* một cách công bằng, phải xây một baseline **cùng SELECT/GROUP BY/filter business**, chỉ thay execution/layout; bảng trên là bước phân tích thiết kế, không thể lấy thời gian của hai SQL này đối chiếu trực tiếp để kết luận mức cải thiện.

## 26. Lab 4 — Tabletop sự cố dữ liệu chậm và backfill

### 26.1. Tình huống

Pipeline DataWorks 00:05 chạy bảng `fact_orders` của ngày 28/11, nhưng source CDC có **late events đến 00:40**. Dashboard hoàn thành lúc 00:20, hiển thị doanh thu thiếu 3%. Một operator đề xuất chạy `INSERT OVERWRITE` tất cả dữ liệu fact và xóa thư mục OSS cũ.

**Yêu cầu:** nêu vì sao phương án nguy hiểm, xây quy trình có watermark, partition overwrite đúng scope, data verification và snapshot-safe commit.

### 26.2. Runbook đề xuất

1. Xác định source offsets, affected events/orders, mốc UTC và partition bị ảnh hưởng.
2. Đánh dấu downstream dataset **STALE** và thông báo BI owners.
3. Quarantine dữ liệu lỗi, dedup theo business key.
4. Chạy incremental rebuild/partition overwrite **trên lab hoặc theo change approval**.
5. Nếu là Iceberg/Paimon, dùng atomic transaction và giữ snapshot đủ cho rollback.
6. Kiểm tra order count, revenue, currency, refund amount theo partition.
7. Đợi nguồn ổn định/watermark trước publish `READY`.
8. Recompute affected gold aggregates, refresh materialized views/cache.
9. Ghi lineage, job versions, input manifest và kết quả QA.
10. Dọn snapshots/orphan files **sau retention window**, không xóa sớm.

### 26.3. Bài học

Phân vùng không chỉ giảm scan mà còn giúp **khoanh vùng sửa dữ liệu**. Tuy nhiên việc overwrite vẫn có thể ảnh hưởng transaction/snapshot và consumer; **đúng dữ liệu** phải luôn đứng trước **tối ưu tốc độ**.

## 27. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
|---|---|---|
| EXPLAIN vẫn scan toàn MaxCompute table | WHERE không dùng partition key, implicit cast, nondeterministic UDF | Query predicate, type, Logview |
| Query dùng ds nhưng scan nhiều partitions | Outer JOIN/OR, metadata sai, predicate không pushdown | EXPLAIN từng source |
| OSS external table đọc dữ liệu rất chậm | Nhiều tiny files, network/endpoint, schema parse | OSS object counts, path, connector |
| Parquet chỉ vài cột nhưng scan lớn | SELECT *, UDF, không pushdown, nested fields | Physical plan/read schema |
| ORC báo incompatible encoding | Engine/SerDe/codec không tương thích | Format/version matrix |
| File compaction xong reader lỗi | Xóa files trước commit/snapshot retention sai | DLF snapshot/manifest history |
| Iceberg snapshots tăng | Expire policy chưa có, streaming reader giữ lâu | Snapshot age, readers, retention |
| Paimon compaction CU-hours tăng mạnh | Quá nhiều active partitions/buckets | DLF resource overview, table properties |
| Hàng nghìn Spark tasks ngắn, job chậm | Small files, quá nhiều partitions/splits | Spark UI task duration, files count |
| Một Spark task kéo dài bất thường | Hot key/skew, file size quá lớn | Shuffle metrics, data distribution |
| JOIN OOM | Broadcast bảng lớn, stats sai | Query plan, memory, stats |
| GROUP BY kết quả doanh thu tăng bất thường | JOIN nhân rows, dedup/keys sai | Unique constraints, aggregates |
| Dashboard thiếu ngày mới nhất | Late events, partition not-ready | Watermark, DataWorks dependencies |
| Ngày trước bị đếm đôi sau backfill | Retry/non-idempotent append | Event IDs, partition version |
| Query nhanh nhưng bill không giảm | Billing reserved CU, cluster idle, extra compaction | Billing SKU/resource usage |
| OSS có hàng triệu GET/HEAD | Small files hoặc repeated reads | OSS access logs, compaction |
| Khách không có quyền đọc table dù thấy path | RAM/MaxCompute/DLF grants khác nhau | Role policy, table ACL |
| Xóa partition nhưng OSS vẫn đầy | External table metadata vs physical objects | OSS lifecycle, snapshots, backup |
| Data privacy delete không có hiệu lực hoàn toàn | Snapshots/versions/raw exports còn giữ | Retention manifest, compliance review |
| Cross-region query bị chậm/đắt | Endpoint/public egress/routing | VPC, OSS region và network charges |

**Luồng điều tra chung:** (1) confirm cùng data snapshot và query semantics → (2) inspect partition selection → (3) inspect format/schema/columns/files → (4) inspect shuffles/skew/stats → (5) inspect runtime/network → (6) verify business results → (7) compare billed cost. Không bắt đầu bằng việc tăng worker count hoặc xóa files.

## 28. Ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| “Có partition ds là query nào cũng tự nhanh.” | Query phải filter ds và planner phải prune. |
| “Partition theo user_id giúp tất cả queries nhanh.” | High cardinality có thể gây millions of partitions. |
| “Partition nhiều cấp chắc luôn tốt hơn.” | Cross-product partitions, metadata và small files tăng. |
| “MaxCompute giới hạn 60.000 partitions nghĩa OSS cũng chỉ được 60.000 prefixes.” | Đó là MaxCompute table limit, không phải OSS limit chung. |
| “Parquet tự động prune partition paths.” | Đường path/catalog và predicate quyết định partition pruning. |
| “Parquet nén tốt nên scan không cần column pruning.” | SELECT * vẫn có thể đọc mọi column chunks. |
| “ORC luôn nhanh hơn Parquet.” | Phụ thuộc engine, codec, dataset, predicate và row groups. |
| “ZSTD luôn tốt hơn Snappy.” | Storage savings có thể đổi bằng CPU decode/latency. |
| “Mọi file Parquet đều phải 256 MiB.” | Chỉ benchmark heuristic, tùy size/parallelism/engine limits. |
| “Coalesce(1) là cách tốt nhất xử lý small files.” | Dễ tạo bottleneck và file quá lớn. |
| “Iceberg là loại file như Parquet.” | Iceberg là table format với snapshots/metadata, thường dùng Parquet data. |
| “Xóa data file cũ ở OSS sẽ không ảnh hưởng Iceberg/Paimon.” | Có thể phá snapshot/reader consistency. |
| “Compaction miễn phí và luôn tăng hiệu năng.” | Compaction tiêu tốn resource; nhiều trường hợp làm mất parallelism. |
| “Spark AQE bật là hết skew.” | Cần kiểm tra query plan và hot keys/task distribution. |
| “Stats lúc tạo bảng đủ dùng mãi.” | Backfill/late data làm planner estimates cũ. |
| “JOIN đúng syntax chắc chắn đúng doanh thu.” | N:1 vs N:N join có thể nhân metrics. |
| “EXPLAIN cho biết dữ liệu đã đúng.” | EXPLAIN chỉ cho plan, không kiểm chứng business correctness. |
| “Query giảm 90% scan thì chắc giảm 90% hóa đơn.” | Billing có reserved compute, scheduler, networking, maintenance. |
| “Một partition có path trên OSS nghĩa đã READY.” | Source có thể còn late events/watermark chưa đủ. |
| “Drop external table đồng nghĩa xóa file OSS.” | Metadata và physical data lifecycle là hai lớp khác nhau. |
| “Partition key là cơ chế phân quyền tenant.” | Cần IAM/table/column/row policies, không chỉ WHERE. |
| “Xóa snapshot sau một giờ luôn an toàn.” | Streaming readers/rollback/compliance có thể cần lâu hơn. |
| “Optimized query chỉ cần SQL chạy nhanh một lần.” | Cần đo p95, business correctness, cost và ổn định dưới tải. |

## 29. Câu hỏi tự đánh giá

1. Partition pruning khác column pruning và predicate pushdown thế nào?
2. Khi nào row-group/stripe statistics giúp bỏ qua blocks?
3. Vì sao `SUBSTR(ds,1,6)` hoặc implicit type cast có thể làm MaxCompute scan dư?
4. Làm sao xác nhận MaxCompute pruning thật sự hoạt động?
5. MaxCompute có bao nhiêu partition levels/table, tổng partitions và partitions/query theo docs 2026?
6. Vì sao partition theo `user_id` thường là anti-pattern trong kho log?
7. Event time và ingestion time khác nhau như thế nào đối với late events?
8. MaxCompute internal table và external OSS table khác nhau ở đâu?
9. Vì sao Parquet/ORC phù hợp cho analytic scans chỉ dùng một số cột?
10. CSV/JSON/Avro khác Parquet/ORC về schema, compression và query read patterns?
11. Phân biệt Parquet file, Iceberg table và Paimon table.
12. Vì sao file Parquet sorted theo customer_id có thể skip nhiều row groups hơn unsorted?
13. Snappy và ZSTD trade-off giữa CPU và disk I/O thế nào?
14. Nếu một partition có 100 GiB và target 256 MiB/file, cần khoảng bao nhiêu files?
15. Vì sao 1 TiB dưới dạng một triệu files 1 MiB lại có thể chậm dù byte count tương đương?
16. Vì sao `maxRecordsPerFile` không đặt chính xác số MiB/file?
17. Tác dụng và rủi ro của `repartition` vs `coalesce(1)` khi ghi Spark output?
18. Vì sao query `SELECT *` trên Parquet lãng phí scan?
19. CBO statistics ảnh hưởng join order và resource allocation như thế nào?
20. Tại sao COUNT DISTINCT hoặc global ORDER BY có thể shuffle lớn?
21. Với một merchant chiếm 45% events, vì sao tăng cluster gấp đôi có thể không giảm straggler?
22. AQE và skew join cần những loại metrics nào để xác nhận hiệu quả?
23. Iceberg snapshot/manifest tại sao không được xóa trực tiếp như file tạm?
24. DLF Paimon auto-compaction có các chi phí và retention risks nào?
25. Tại sao retention snapshots phải xét streaming readers và privacy deletion?
26. Theo mô hình 8 TiB/365 ngày/4 regions, truy vấn 7 ngày một region chứa bao nhiêu GiB logic?
27. Nếu query chỉ đọc 5/32 cột, có được coi nó luôn scan đúng 15,625% data không?
28. Vì sao MaxCompute external table phải kiểm tra cùng region/OSS internal endpoint?
29. Khi nào nên import dữ liệu vào internal MaxCompute thay vì đọc OSS in place?
30. Partition `ds=20261128` tồn tại nhưng CDC đến trễ, dashboard có tin được không?
31. Làm sao backfill một partition mà không phá readers hoặc nhân đôi doanh thu?
32. Vì sao tối ưu SQL có thể cho kết quả sai nếu JOIN dimension không unique?
33. Một query chạy nhanh nhưng đọc dữ liệu tenant khác có phải thành công không?
34. Liệt kê ít nhất sáu chi phí phụ trợ ngoài bytes scanned.
35. Những bằng chứng nào cần có trong báo cáo trước/sau optimization?

## 30. Tài liệu Alibaba Cloud chính thức

Các nguồn sau được đối chiếu tới **cuối 11/2026**. Trước triển khai, kiểm tra **version/region/edition/engine** và công thức billing/quota mới nhất của account. Các links tập trung vào nền tảng thực tế; định nghĩa Parquet, ORC, Iceberg và Paimon còn cần đối chiếu specification/engine release notes tương ứng khi triển khai.

1. [MaxCompute — Partition](https://www.alibabacloud.com/help/en/maxcompute/user-guide/partition): partition pruning và cấu trúc đa cấp, cập nhật 09/2026.
2. [MaxCompute — Overview of partitioned tables](https://www.alibabacloud.com/help/en/maxcompute/user-guide/partition-table-overview): mức 6 levels, 60.000 partitions/table, 10.000/query, khuyến nghị grain; 03/2026.
3. [MaxCompute — Evaluate partition pruning effectiveness](https://www.alibabacloud.com/help/en/maxcompute/user-guide/check-whether-partition-pruning-is-effective): `EXPLAIN`, UDF, JOIN/outer JOIN, cập nhật 08/2026.
4. [MaxCompute — Optimize computing costs](https://www.alibabacloud.com/help/en/maxcompute/user-guide/optimize-computing-costs): column/partition pruning, avoid fullscan, SQL costs.
5. [MaxCompute — Optimize SQL statements](https://www.alibabacloud.com/help/en/maxcompute/user-guide/optimize-sql-statements): join, sort, mapper split, skew, 2026.
6. [MaxCompute — Collect optimizer metadata](https://www.alibabacloud.com/help/en/maxcompute/collect-information-for-the-optimizer-of-maxcompute/): Analyze/Freeride và column statistics, 08/2026.
7. [MaxCompute — Dynamic filters and partition pruning](https://www.alibabacloud.com/help/en/maxcompute/dynamic-filtering-1): DPP và runtime Bloom filter.
8. [MaxCompute — Partition lifecycle](https://www.alibabacloud.com/help/en/maxcompute/user-guide/optimize-storage-costs): partition retention và storage governance.
9. [MaxCompute — Automatic time partitions](https://www.alibabacloud.com/help/en/maxcompute/user-guide/automatic-partition-table-based-on-time-computing-function): auto partition với time transforms.
10. [MaxCompute — Ingestion-time partitions](https://www.alibabacloud.com/help/en/maxcompute/user-guide/automatic-partition-table-based-on-data-writing-time): `_partitiontime`, ingestion time pruning.
11. [MaxCompute — OSS external tables](https://www.alibabacloud.com/help/en/maxcompute/access-external-tables/): Parquet/ORC/CSV/Avro, IAM, partition paths, same region, file limit 2 GB; 10/2026.
12. [MaxCompute — External tables overview](https://www.alibabacloud.com/help/en/maxcompute/overview-11): compute in place vs import internal tables; 09/2026.
13. [MaxCompute — UNLOAD to OSS](https://www.alibabacloud.com/help/en/maxcompute/unload-export): xuất ORC/Parquet qua connector.
14. [MaxCompute — LOAD from external storage](https://www.alibabacloud.com/help/en/maxcompute/load-1): import data và external file formats.
15. [OSS — Table bucket data maintenance](https://www.alibabacloud.com/help/en/oss/user-guide/data-maintenance): Iceberg auto-compaction, mặc định 512 MB, binpack/sort/Z-order; 2026.
16. [DLF 2.0 — Paimon automatic storage optimization](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/storage-optimization-usage-guide): compaction, snapshots, orphan file cleanup, active partitions và CU-hours; 07/2026.
17. [DLF 2.0 — Manage Iceberg tables](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/manage-iceberg-tables): Iceberg REST Catalog và table metadata; 08/2026.
18. [MaxCompute — Project-space operations](https://www.alibabacloud.com/help/en/maxcompute/project-space-operations): project settings và external format native reader flags; 2026.
19. [ApsaraDB for SelectDB — Partition pruning](https://www.alibabacloud.com/help/en/selectdb/partition-pruning): range predicates, `EXPLAIN` và anti-patterns, 07/2026.
20. [MaxCompute — Why 60.000 partition limit](https://www.alibabacloud.com/help/en/maxcompute/user-guide/reasons-for-and-usage-of-the-60-000-partition-limit-per-maxcompute-table): metadata overhead, skew và giải pháp, 06/2026.

**Kết luận:** tối ưu dữ liệu lớn không phải chỉ **“thêm CPU”** hoặc **“đổi CSV sang Parquet”**. Hãy bắt đầu bằng **truy vấn thật và data contract**, thiết kế partition key/grain phù hợp, dùng **columnar format và codec được engine hỗ trợ**, compact file bằng transactional table maintenance, xem `EXPLAIN`/physical plan để xác minh pruning, sửa **JOIN/shuffle/skew/statistics**, rồi đo lại **bytes/files/tasks/p95/business totals và chi phí**. Trên Alibaba Cloud, cần phân biệt rõ **MaxCompute internal SQL**, **OSS external data**, **EMR Spark** và **DLF Iceberg/Paimon**; chỉ chuyển thiết kế lên production sau khi kiểm thử tính đúng dữ liệu, IAM, retention, recovery và ngân sách.
