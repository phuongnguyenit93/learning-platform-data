# AnalyticDB và lựa chọn hệ thống truy vấn phân tích trên Alibaba Cloud

> **Chương:** Nền tảng dữ liệu và phân tích
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh:** Tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Người học thực hành thiết kế hạ tầng an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí.

Một hệ thống học trực tuyến chạy Spring Boot trên ECS hoặc ACK, lưu đơn hàng/đăng ký trong ApsaraDB RDS, media trên OSS, event clickstream trong Simple Log Service (SLS) hoặc Kafka. Ban quản trị muốn xem doanh thu theo giờ, tỷ lệ hoàn thành khóa học theo cohort, phân bổ người học theo vùng và phân tích hành vi truy cập nhiều tháng. Nếu thực hiện tất cả `JOIN`, `COUNT(DISTINCT)` và `GROUP BY` nặng trên RDS giao dịch, ứng dụng OLTP có thể bị chậm trong giờ cao điểm.

Một giải pháp thường dùng là **tách nguồn giao dịch (OLTP) khỏi nền tảng phân tích (OLAP)**: giữ RDS làm *source of truth*, chuyển hoặc truy vấn dữ liệu qua một hệ thống phù hợp như **AnalyticDB for MySQL**, **AnalyticDB for PostgreSQL**, **Hologres**, **MaxCompute** hoặc **ApsaraDB for ClickHouse**. Không có hệ thống nào tối ưu mọi loại truy vấn, mọi độ mới dữ liệu và mọi mức ngân sách.

Bài này tập trung **AnalyticDB và cách lựa chọn hệ thống truy vấn phân tích**, từ kiến trúc MPP, kho dữ liệu/lakehouse, dữ liệu đồng bộ bằng DTS/DataWorks/Flink, thiết kế bảng, SQL, khả năng cập nhật, isolation, bảo mật, vận hành và TCO. Sản phẩm, Edition, Region, quota và chính sách billing thay đổi theo thời điểm; các số QPS, kích thước, chi phí trong bài là **giả định lab**, không phải benchmark hoặc báo giá của Alibaba Cloud.

**Lưu ý cập nhật 29/11/2026:** AnalyticDB for MySQL có **Enterprise Edition** và **Basic Edition** mới. Các tài liệu cũ vẫn mô tả Data Warehouse Edition (reserved/elastic) và Data Lakehouse Edition; hướng dẫn chính thức 2026 nêu **Data Lakehouse Edition không còn được mở mua mới**. Phải phân biệt tính năng của cluster hiện có với Edition người dùng mới có thể chọn trong console.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt workload **OLTP**, **OLAP**, **HTAP**, batch, near-real-time và interactive serving.
2. Giải thích tại sao **MPP**, columnar storage, vectorized execution, distribution keys và partition pruning phù hợp truy vấn phân tích lớn.
3. Phân biệt **AnalyticDB for MySQL** với **AnalyticDB for PostgreSQL** về engine/protocol, SQL compatibility, kiến trúc, editions và hướng ứng dụng.
4. Mô tả vai trò riêng của **MaxCompute, Hologres, ApsaraDB for ClickHouse, OSS data lake** và công cụ ETL/CDC khi cần chọn thay thế hoặc kết hợp AnalyticDB.
5. Xác định KPI **data freshness, p95/p99 query latency, concurrency, scanned bytes, data size, update/delete semantics, cost per successful query** để lập shortlist.
6. Thiết kế luồng dữ liệu RDS → DTS/DataWorks → AnalyticDB và luồng OSS/SLS/Kafka → lakehouse/analytics, biết giới hạn CDC, schema drift và duplicate events.
7. Xây mô hình **fact/dimension**, khai báo grain, thiết kế distribution/partition keys để giảm skew, data shuffle, full scan và phí.
8. Chạy SQL aggregation, cohort/funnel và reconciliation trên dataset lab; phân biệt logic SQL phổ quát và DDL đặc thù từng engine.
9. Kết nối ứng dụng/BI tới endpoint phân tích private qua JDBC đúng engine, phân quyền database và RAM tách biệt, bảo vệ PII.
10. Lập kế hoạch benchmark, HA/DR, monitoring, query isolation, budget và runbook xử lý truy vấn chậm hoặc dữ liệu báo cáo chậm cập nhật.

## 2. Khởi đầu từ workload: OLTP khác OLAP ra sao?

| Khía cạnh | OLTP: phục vụ nghiệp vụ | OLAP: phục vụ phân tích |
|---|---|---|
| Ví dụ | `POST /enrollments`, ghi thanh toán | Doanh thu theo tuần, retention theo cohort, phân tích funnel |
| Query điển hình | Tra theo PK, update một vài dòng, transaction ngắn | Scan nhiều dòng, aggregate, join, window functions |
| Yêu cầu cốt lõi | Đúng giao dịch, unique constraints, latency thấp | Throughput quét/aggregate, latency phân tích, query concurrency |
| Mô hình lưu trữ | B-tree/row-oriented hữu ích cho point lookups | Columnar/MPP hữu ích khi đọc ít cột trên rất nhiều dòng |
| Data freshness | Cần thấy ghi ngay theo transaction semantics | Tùy trường hợp: từ mili-giây/giây đến giờ/ngày |
| Đổi schema | Tối ưu tính đúng đắn CRUD | Có thể denormalize, partition, aggregate/materialized view |
| Người dùng | Web/mobile API, service nội bộ | Analyst, BI, dashboard, ML feature pipeline |
| Ví dụ sản phẩm | RDS, PolarDB (tùy mode) | AnalyticDB, Hologres, MaxCompute, ClickHouse |

**Một truy vấn SELECT không tự động là OLAP.** Đọc một course row theo primary key là OLTP dù chỉ có SELECT; đọc hàng tỷ enrollment events để phân tích cohort là OLAP dù cũng chỉ dùng SELECT. Phân loại theo **data access pattern, lượng dữ liệu quét và độ trễ/độ đồng thời**, không theo từ khóa SQL.

### 2.1. Vì sao không nên để báo cáo chiếm tài nguyên RDS?

Giả sử RDS phục vụ ứng dụng học viên; một báo cáo chạy:

```sql
-- SQL minh họa dùng trên lớp phân tích, không chạy không giới hạn trên RDS prod
SELECT course_id, COUNT(*) AS enrollments
FROM enrollments
WHERE created_at >= '2026-11-01'
GROUP BY course_id
ORDER BY enrollments DESC
LIMIT 20;
```

Với vài chục nghìn dòng và index tốt, RDS có thể xử lý nhanh. Nhưng nếu thêm hàng trăm triệu dòng, nhiều JOIN, nhiều người dùng BI chạy đồng thời, full table scan/sort/temporary data có thể tiêu tốn CPU/RAM/IOPS của RDS, ảnh hưởng query ghi giao dịch. Dùng read replica có thể là phương án trung gian, nhưng replica không tự biến row-store thành một engine MPP tối ưu cho quét dữ liệu lớn.

### 2.2. Độ mới dữ liệu và độ trễ truy vấn là hai SLO khác nhau

- **Data freshness / freshness lag:** thời gian từ khi một transaction hoàn tất ở nguồn đến khi báo cáo nhìn thấy nó.
- **Query latency:** thời gian chạy SQL khi dữ liệu đã có trong hệ phân tích.
- **End-to-end dashboard latency:** ingestion lag + scheduling/refresh + query execution + network/rendering.
- **Read-after-write correctness:** nếu dashboard hiển thị “đã thanh toán”, phải hiểu nguồn dữ liệu được coi là authoritative nào.

Một engine trả SQL trong 100 ms không đồng nghĩa dashboard chứa sự kiện mới nhất 100 ms trước. Nếu DTS còn lag 8 phút, câu query nhanh vẫn trả dữ liệu cũ.

## 3. Cơ chế kỹ thuật của hệ thống truy vấn phân tích

### 3.1. MPP — Massively Parallel Processing

Trong MPP, dữ liệu được chia lên nhiều workers/segments; coordinator lập kế hoạch truy vấn và phân công workers chạy scan/filter/join/aggregate song song.

```mermaid
flowchart LR
    BI["BI / Spring Boot reporting API"] --> CO["Query coordinator / optimizer"]
    CO --> W1["Worker / Segment 1\nScan + partial aggregation"]
    CO --> W2["Worker / Segment 2\nScan + partial aggregation"]
    CO --> W3["Worker / Segment 3\nScan + partial aggregation"]
    W1 --> R["Shuffle/merge + final aggregate"]
    W2 --> R
    W3 --> R
    R --> BI
```

MPP có thể tăng throughput với dữ liệu lớn, nhưng không phải phép màu: nếu một worker chứa 90% dữ liệu (**data skew**) hoặc mọi JOIN phải shuffle dữ liệu qua mạng, bottleneck vẫn xảy ra. Benchmark phải xem **skew, network shuffle, spill, memory, scan bytes**, không chỉ số cores.

### 3.2. Columnar storage và vectorized execution

Row-store lưu các thuộc tính của một row gần nhau; column-store gom các giá trị của cùng một column, có lợi khi:

- Query chỉ đọc 3 cột trong bảng 80 cột.
- Dữ liệu cùng kiểu nén tốt, giảm network/disk I/O.
- CPU xử lý nhiều giá trị theo batch (vectorized), giảm overhead per-row.
- Aggregate `SUM`, `COUNT`, `GROUP BY` và filter trên hàng triệu/billions rows.

**Column-store không luôn tốt hơn row-store:** nếu cần cập nhật một row liên tục, point updates/transactions ngắn, row-store và index thích hợp có thể có lợi. AnalyticDB for PostgreSQL hỗ trợ row/column/hybrid layouts theo version/mode; Hologres có nhiều storage layouts. Chọn theo workload.

### 3.3. Distribution key, partition key và materialized view

| Khái niệm | Tác dụng | Chọn sai gây gì? |
|---|---|---|
| **Distribution/sharding key** | Phân phối rows đều lên workers; co-locate các JOIN keys | Skew, hot worker, network shuffle lớn |
| **Partition key** | Tổ chức dữ liệu theo thời gian/nhóm, loại partitions không cần quét | Full scan, quá nhiều partitions, retention khó |
| **Clustering/sort/index** | Tăng filter pruning và giảm random I/O | Index quá tốn memory, write overhead |
| **Materialized view/aggregate table** | Lưu kết quả tổng hợp đã tính để query nhanh | Refresh lag, consistency phức tạp, storage/compute thêm |
| **Resource group/compute isolation** | Chia khả năng tính toán cho ETL, BI và serving | Query batch làm chiếm hết tài nguyên của API |
| **Workload management** | Timeout, memory/concurrency quota, priority | Một người chạy query lớn làm nghẽn cả cluster |

Ví dụ: bảng enrollment có hàng trăm triệu dòng; `student_id` có cardinality cao có thể là distribution key tốt nếu thường join theo student, nhưng nếu truy vấn chính theo `course_id`, nên kiểm các phương án khác qua EXPLAIN/benchmark. Dùng ngày như distribution key thường gây skew theo khung thời gian truy cập; ngày phù hợp hơn cho **partition/pruning**.

## 4. AnalyticDB for MySQL: kho dữ liệu MPP tương thích MySQL

**AnalyticDB for MySQL** là hệ thống OLAP managed, hỗ trợ SQL/MySQL protocol, ingest dữ liệu từ RDS, PolarDB, OSS, Kafka, SLS và các nguồn khác. Người dùng có thể truy vấn từ BI tools/MySQL JDBC hoặc chạy SQL qua console, kết hợp **XIHE analytical engine** và Spark/lakehouse theo Edition.

### 4.1. Các Edition và vòng đời sản phẩm năm 2026

| Edition/mode | Cơ chế/định hướng | Phù hợp | Cảnh báo |
|---|---|---|---|
| **Enterprise Edition** (mới) | Kết hợp reserved+elastic compute, multi-replica storage, có HA | Workloads production, high concurrency và tiered storage | Kiểm Region, capacity, HA topology, billing theo cluster |
| **Basic Edition** (mới) | Single-replica storage, tính năng SQL tương tự nhưng **không HA** | Lab/dev/test, phân tích không yêu cầu availability cao | Không dùng làm nền production quan trọng chỉ vì rẻ |
| **Data Warehouse Edition reserved mode** (legacy) | Compute/storage coupled, shared-nothing | Workload ổn định, reserved throughput | Scale có thể cần data movement; không lấy tính năng của edition khác |
| **Data Warehouse Edition elastic mode** (legacy) | Compute/storage decoupled, resource groups | Workload giờ cao điểm theo lịch, isolation | Phụ thuộc cấu hình/version hiện có |
| **Data Lakehouse Edition (V3)** (legacy) | Serverless/lakehouse, XIHE + Spark, external data | Lakehouse/ETL, data lake query | **Không còn mở mua mới** theo hướng dẫn chính thức năm 2026 |

**Không nói Enterprise và Basic chỉ là đổi tên reserved/elastic:** đây là dòng hợp nhất nhiều năng lực cũ, với billing model và HA khác nhau. Các trang mô tả Data Warehouse reserved/elastic vẫn hữu ích cho **cluster đã tồn tại** hoặc khi phân tích kiến trúc, nhưng khi mua mới phải kiểm **edition khả dụng trong console**.

Nguồn tham khảo: [Editions (09/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/editions) và [Getting started Enterprise/Basic (09/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/getting-started/getting-started-with-analyticdb-for-mysql).

### 4.2. Tại sao chọn AnalyticDB for MySQL?

- Ứng dụng/reporting đã ở hệ sinh thái MySQL, cần driver/BI tooling quen thuộc.
- Phân tích tương tác trên dữ liệu được ingest thường xuyên, tách CPU của SQL phân tích khỏi RDS.
- Nhu cầu nhiều truy vấn aggregate, lọc đa chiều, phân tích hành vi và xây wide tables.
- Có thể ingest từ RDS MySQL qua DTS (full + incremental), OSS/DataWorks, pipelines khác.
- Muốn query data warehouse và, với Edition phù hợp, kết nối data lake cùng Spark/XIHE engines.
- Cần linh hoạt theo workload thông qua reserved+elastic compute và resource isolation.

**SQL MySQL-compatible không có nghĩa AnalyticDB có transaction/constraint/optimizer giống RDS MySQL 8.0 từng chi tiết.** Phải kiểm DDL, data types, indexes, `UPDATE/DELETE` semantics, transaction support, stored procedures, SQL modes và JDBC behavior theo engine version.

### 4.3. Một lỗi thiết kế thường gặp

Đừng dùng AnalyticDB làm database giao dịch chính cho checkout chỉ vì hỗ trợ INSERT/UPDATE. RDS cần bảo đảm invariants payment, unique constraints, point reads/writes và transaction isolation; AnalyticDB dành cho **serving aggregate/report**. Có thể có tính năng HTAP nhưng phải xác minh correctness/performance thay vì thay OLTP bằng OLAP vô điều kiện.

## 5. AnalyticDB for PostgreSQL: MPP tương thích PostgreSQL/Greenplum

**AnalyticDB for PostgreSQL** là kho dữ liệu phân tích MPP, sử dụng coordinator và compute segments, có SQL/JDBC/ODBC tương thích hệ sinh thái PostgreSQL và Greenplum, cùng một mức Oracle compatibility theo version. Nó hỗ trợ các phân tích quy mô lớn, PostGIS/geospatial, JSON/JSONB và một số ML/vector features tùy version/edition.

### 5.1. Hai deployment modes cần phân biệt

| Mode | Kiến trúc | Trường hợp nên xét |
|---|---|---|
| **Elastic storage mode** | Shared-nothing MPP trên ECS + ESSD, scale theo compute/storage model của edition | Workload tương đối ổn định, quản lý nhiều SQL analysts |
| **Serverless mode** | Shared-storage, tách compute/storage, local cache + OSS | Query demand biến động, không muốn giữ resource cố định như mode cũ |

Trong tài liệu 2026, AnalyticDB PostgreSQL có các phiên bản 4.3, 6.0 và 7.0; **storage model/partition/replicated table/Beam hybrid** khác nhau theo version. Đừng sao chép `DISTRIBUTED REPLICATED` vào V4.3 (theo tài liệu, chưa hỗ trợ), hay dùng Beam hybrid vào V6.0 (chỉ V7.0 hỗ trợ theo hướng dẫn).

### 5.2. Khi nào nó phù hợp hơn AnalyticDB for MySQL?

- Đội dữ liệu sử dụng SQL PostgreSQL/Greenplum, nhiều phép phân tích phức tạp, spatial/geography với PostGIS hoặc công cụ PG/JDBC.
- Workload cần phân phối bảng và co-location JOIN trên MPP, thiết kế theo distribution keys.
- Có query/window/CTE/JSONB/các extension được **xác minh hỗ trợ** theo edition.
- Chạy BI/ETL xử lý dataset lớn và cần mode HA/compute elasticity cụ thể.
- Muốn khai thác vector/AI/RAG features tích hợp **nếu phiên bản và Region hỗ trợ**.

**Không chọn chỉ vì cùng PostgreSQL wire protocol.** RDS for PostgreSQL là OLTP managed PostgreSQL; AnalyticDB for PostgreSQL là MPP analytics. Migration application OLTP không tự tương thích về stored procedures, constraints, concurrency hay transaction semantics.

Nguồn: [ADB PostgreSQL overview (06/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/product-overview/overview-product-overview), [Architecture and terms](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/product-overview/terms-product-introduction).

## 6. Hệ thống thay thế hoặc phối hợp: chọn theo latency và data platform

### 6.1. Hologres — dữ liệu gần thời gian thực và online serving

**Hologres** là hệ thống real-time data warehouse PostgreSQL-compatible tích hợp Flink, MaxCompute và DataWorks. Điểm mạnh là ingest/updates tốc độ cao, SQL interactive latency thấp và hỗ trợ online high-concurrency serving (dimension lookup, dashboards, audience segmentation) khi được cấu hình đúng.

Chọn Hologres nếu:
- Data từ Flink/Kafka cần hiển thị nhanh (seconds-level hoặc nhanh hơn theo pipeline và workload).
- API/BI cần truy vấn phân tích nhiều chiều với p95 thấp trên dữ liệu liên tục cập nhật.
- Muốn cùng nền tảng phục vụ interactive reporting và point-serving theo storage layout phù hợp.
- Đã có MaxCompute offline tables và muốn tăng tốc truy vấn một phần dữ liệu.

Không gán “Hologres luôn nhanh hơn AnalyticDB”: query performance, concurrency, ingestion, cost và tính năng phụ thuộc schema, Edition/Region và plan; phải POC.

Nguồn: [Hologres product overview (09/2026)](https://www.alibabacloud.com/help/en/hologres/product-overview/what-is-hologres), [Hologres real-time use cases](https://www.alibabacloud.com/help/en/hologres/product-overview/scenarios).

### 6.2. MaxCompute — kho dữ liệu quy mô lớn, batch và near-real-time

**MaxCompute**, tên cũ ODPS, là nền tảng managed/serverless data warehouse dành cho SQL/ETL, batch processing, data science và workload quy mô lớn. **Không nên mô tả MaxCompute năm 2026 là “chỉ chạy batch qua đêm”:** phiên bản hiện hành có Delta tables, incremental processing, short query acceleration **MCQA 2.0**, và các lựa chọn gần thời gian thực theo tính năng/Edition. Tuy nhiên mục tiêu performance/latency cho dashboard concurrent vẫn phải đo; Hologres thường được cân nhắc làm tầng serving tương tác trên MaxCompute.

Chọn MaxCompute nếu:
- Dữ liệu khối lượng rất lớn và nhiều job scheduled/ETL/data science.
- Ưu tiên trả chi phí theo tài nguyên thực dùng, partition retention, governance, nền dữ liệu lịch sử.
- Muốn kết hợp với DataWorks, PAI, Hologres và OSS lake.
- Dashboard có thể nhận dữ liệu batch/near-real-time theo business SLO.

Nguồn: [MaxCompute product overview (10/2026)](https://www.alibabacloud.com/help/en/maxcompute/user-guide/what-is-maxcompute).

### 6.3. ApsaraDB for ClickHouse — OLAP columnar và SQL analytics

**ApsaraDB for ClickHouse** cung cấp ClickHouse managed, có column-oriented storage, vectorized execution và nén cho scan/aggregate nhanh. Cân nhắc cho telemetry/event analytics, user profiling, wide-table aggregation và interactive reports khi ClickHouse SQL/dialect phù hợp.

- Có **Enterprise Edition** và **Community-compatible Edition** theo tài liệu 2026; kiểm khác biệt về khả năng và giá.
- Ingestion/update/delete/merge trees, sampling, materialized views và phân vùng có semantics khác MySQL/PostgreSQL.
- Không dùng ClickHouse như RDS OLTP nếu workload đòi hỏi point updates/transactions chặt mà engine không hỗ trợ theo yêu cầu.
- Quản trị MergeTree ordering/partitions và ingestion batching là yếu tố quan trọng với latency/TCO.

Nguồn: [ApsaraDB for ClickHouse overview](https://www.alibabacloud.com/help/en/clickhouse/product-overview/what-is-apsaradb-for-clickhouse).

### 6.4. OSS data lake, EMR/Spark/Trino và DataWorks

**OSS** là nơi lưu object/files, không phải RDBMS; có thể lưu Parquet, ORC, CSV, JSON, Apache Iceberg/Paimon/Hudi tables theo pipeline/engine hỗ trợ. **DataWorks** là dịch vụ orchestration/integration/development/governance, **không tự nó là database analytical query engine**. **EMR/Spark/Trino/Hive** có thể là engines query dữ liệu trên OSS, cần provisioning/operation và metadata/catalog phù hợp.

Chọn lakehouse/OSS-first nếu:
- Muốn giữ dữ liệu thô dài hạn, chia sẻ với nhiều engines/ML.
- Có nhiều nguồn phi cấu trúc và structured events cần schema-on-read/ELT.
- Query không phải lúc nào cần p95 100 ms, có thể batch/ad hoc theo tài nguyên tính toán.
- Chấp nhận quản lý file sizing, partitions, table formats, catalog, compaction, lake permissions.

Không nói “truy vấn OSS là miễn phí”: object request/scanned bytes/compute/metadata/egress và file nhỏ có thể phát sinh phí và giảm hiệu năng.

## 7. Bảng so sánh lựa chọn hệ phân tích

| Hệ thống | Mục tiêu điển hình | Query/SQL ecosystem | Freshness/serving | Điều phải xác minh |
|---|---|---|---|---|
| **RDS read replica** | Report nhỏ/vừa, muốn ít thay đổi | MySQL/PG/SQL Server | Phụ thuộc replica lag và query size | BI có ảnh hưởng OLTP/replica không? |
| **AnalyticDB for MySQL** | OLAP SQL high-concurrency, BI trên dữ liệu MySQL/các nguồn | MySQL protocol, XIHE/Spark theo Edition | Batch hoặc near-real-time qua ingestion pipeline | Enterprise vs Basic, data distribution, query concurrency |
| **AnalyticDB for PostgreSQL** | MPP SQL, PG/Greenplum ecosystem, spatial/complex joins | PostgreSQL/Greenplum/JDBC/ODBC | Tùy ingestion và instance mode | Version, distribution, storage mode, extension |
| **Hologres** | Real-time dashboard, online analytical serving | PostgreSQL-compatible | Thường được chọn cho realtime/high-concurrency; đo E2E | Flink integration, storage layout, update consistency |
| **MaxCompute** | Large-scale warehouse, offline/near-real-time ETL/data science | MaxCompute SQL + MCQA/Delta theo phiên bản | Scheduled hoặc near-real-time features | Job time, acceleration, scan/cost, serving requirements |
| **ApsaraDB ClickHouse** | Columnar ad hoc/time-series/event aggregates | ClickHouse SQL | Tùy ingestion/merge/query profile | UPDATE/DELETE model, sort key, batch ingest, concurrency |
| **OSS + lake query** | Data lake nhiều loại dữ liệu, open formats | Spark/Trino/XIHE/... | Tùy engine/cache/table format | Catalog, small files, compute/scan/metadata costs |

Bảng là **phân loại định hướng**, không phải SLA hoặc khẳng định hệ thống A luôn nhanh/rẻ hơn B. Một kiến trúc có thể đồng thời có MaxCompute để lưu/làm sạch lịch sử và Hologres/AnalyticDB để phục vụ BI/APIs.

### 7.1. Những câu hỏi không thể bỏ qua khi shortlist

1. Dữ liệu bao nhiêu GiB/TiB/PiB và tăng bao nhiêu mỗi tháng?
2. Có bao nhiêu người dùng BI/API query đồng thời ở peak?
3. p50/p95/p99 query latency cần bao nhiêu, với SQL loại nào?
4. **Data freshness SLO** là 1 giây, 1 phút, 15 phút hay ngày hôm trước?
5. Workload có UPDATE/DELETE/GDPR requests thường xuyên không? CDC connector hỗ trợ chứ?
6. Có phải giữ MySQL/PG/ClickHouse SQL dialect, JDBC drivers, BI tools?
7. Top SQL: filter/joins/time-window/group-by/window functions/vector/geospatial?
8. Có bao nhiêu storage tiers, partitions, retention và data lifecycle?
9. Cần quy định tách PII, region residency, KMS, audit, cross-account access?
10. Chi phí cluster luôn bật, ingest/compute scanned, DTS/DataWorks/BI/OSS và vận hành?
11. RPO/RTO query serving quan trọng đến đâu; chấp nhận reporting bị chậm khi pipelines lỗi?
12. Đội biết quản trị engine nào, phương án migration/rollback và hỗ trợ incident?

## 8. Decision tree: từ nhu cầu đến hệ thống thử nghiệm

```mermaid
flowchart TD
    A["Yêu cầu phân tích dữ liệu"] --> B{"Report nhỏ, ít concurrency,\nđáp ứng trên RDS replica?"}
    B -->|"Có"| R["Thử tối ưu SQL + RDS read replica\n(không ảnh hưởng writer)"]
    B -->|"Không"| C{"Nhu cầu data freshness?"}
    C -->|"Offline/batch, data rất lớn"| M["Shortlist MaxCompute\nvà OSS lake query"]
    C -->|"Seconds-level + online serving"| H["Shortlist Hologres\nvà AnalyticDB appropriate Edition"]
    C -->|"Minutes-level tương tác"| D{"SQL ecosystem hiện tại?"}
    D -->|"MySQL"| MY["AnalyticDB for MySQL\nEnterprise/Basic theo HA"]
    D -->|"PostgreSQL/Greenplum"| PG["AnalyticDB for PostgreSQL"]
    D -->|"ClickHouse SQL/wide-column events"| CH["ApsaraDB for ClickHouse"]
    R --> P["POC cùng dataset,\nquery mix, concurrency, freshness, TCO"]
    M --> P
    H --> P
    MY --> P
    PG --> P
    CH --> P
    P --> Q{"Pass correctness + SLO + budget?"}
    Q -->|"Không"| T["Tune schema/pipeline hoặc chọn kiến trúc khác"]
    Q -->|"Có"| U["Chọn sản phẩm/Edition + DR + governance"]
```

Nếu BI chỉ chạy vài truy vấn trên 200.000 rows/ngày, có thể chưa cần một cluster OLAP riêng; tối ưu SQL/indexes và read replica là lựa chọn thực dụng. Nếu workload lên hàng chục tỷ events và 5.000 dashboard viewers đồng thời, cần POC hệ tương tác cùng giới hạn concurrency và chi phí, không chỉ nâng RDS instance.

## 9. Kiến trúc tham chiếu: OLTP → analytics phục vụ dashboard

```mermaid
flowchart TB
    Web["Web/Mobile học viên"] --> ALB["ALB / API Gateway"]
    ALB --> App["Spring Boot trên ACK/ECS"]
    App --> RDS[("RDS MySQL/PG\nGiao dịch authoritative")]
    App --> OSS[("OSS/CDN\nvideo, files")]
    App --> MQ["Kafka/SLS events\nhành vi người học"]
    RDS --> DTS["DTS full + incremental CDC\nhoặc DataWorks batch"]
    MQ --> Flink["Flink/DataWorks transform\nschema, dedup, events"]
    OSS --> Lake["OSS Parquet/Iceberg\nraw/bronze/silver"]
    DTS --> OLAP[("AnalyticDB MySQL/PG\ncurated analytical tables")]
    Flink --> OLAP
    Lake --> OLAP
    Lake --> MX[("MaxCompute / lake query")]
    Flink --> Holo[("Hologres real-time serving")]
    MX --> Holo
    OLAP --> BI["Quick BI / BI tool\ninternal dashboard"]
    Holo --> BI
    OLAP --> API["Spring Boot Reporting API\nJWT/RBAC & query controls"]
    API --> ALB
```

Đây là **kiến trúc lựa chọn**, không phải yêu cầu mua và vận hành đồng thời tất cả sản phẩm. Một MVP chỉ có RDS → DTS → AnalyticDB → BI là hợp lý. Khi cần near-real-time event analytics, có thể tăng Flink/Hologres. Khi cần lưu lịch sử lâu dài/open table formats, thêm OSS/MaxCompute là một phương án.

### 9.1. Những điểm bảo mật và lỗi data pipeline

- RDS là **nguồn chân lý** cho enrollment/payment. AnalyticDB chỉ sao chép hoặc tổng hợp.
- DTS job yêu cầu account có quyền đọc log/replication/schema theo hướng dẫn; **không** cấp root database cho mọi pipeline.
- Full sync tạo tải đọc lên RDS, có thể ảnh hưởng OLTP; chạy ngoài peak hoặc throttling.
- Incremental CDC có thể lag, duplicate/out-of-order events hoặc không đồng bộ DDL/foreign key semantics.
- Kafka/SLS events cần idempotency, partition ordering và dead-letter queues khi không parse được.
- Report API phải chặn SQL injection và giới hạn truy vấn theo tenant; database read-only account không thay được authorization business.
- Governance phải theo dõi PII từ source tới destination/OSS/BI exports; đừng coi “bản sao analytics” là dữ liệu công khai.
- Dữ liệu OSS media và dữ liệu metadata cần lifecycle riêng, không đưa trực tiếp video binary vào bảng phân tích.

## 10. Ingestion: DTS, DataWorks, Flink và OSS không giống nhau

| Công cụ | Chức năng chính | Ưu tiên cho trường hợp |
|---|---|---|
| **DTS** | Di chuyển/đồng bộ database schema, full data và incremental CDC theo source/destination matrix | RDS MySQL → AnalyticDB MySQL cập nhật gần realtime |
| **DataWorks Data Integration** | ETL/ELT theo task, batch hoặc sync theo connector | Load OSS/CSV/DB, orchestration, quality rules |
| **Realtime Compute for Apache Flink** | Stateful stream processing, event-time/window, continuous SQL | Kafka/SLS events → Hologres/AnalyticDB theo connector |
| **OSS raw lake** | Lưu data files giá trị bền vững; không tự query SQL | Lịch sử logs, snapshots, exports, Parquet/Iceberg/Paimon |
| **MaxCompute** | SQL/scheduled/incremental computation trên warehouse/lake | Data transformation và curated tables quy mô lớn |
| **Application outbox/CDC** | Đảm bảo event từ transaction source được phát có kiểm soát | Chính xác hơn với event phục vụ analytics và audit |

### 10.1. DTS RDS MySQL → AnalyticDB for MySQL: giới hạn thực tế

Tài liệu DTS cập nhật **08/10/2026** xác nhận luồng RDS MySQL → AnalyticDB MySQL. Khi thiết kế cần:

1. **Kiểm bảng nguồn có primary key** hoặc unique constraints theo đúng task specification. Không giả định CDC có thể bảo đảm đúng đắn trên bảng không key.
2. Bật/giữ binlog phù hợp; tài liệu chỉ ra `binlog_row_image=FULL` trong luồng V3 để tránh mất dữ liệu ở một số DDL/UPDATE cases.
3. **Foreign keys** của source không được schema sync sang target trong kịch bản V3 theo tài liệu; không tin ràng buộc target tự giống OLTP.
4. Cascade update/delete có thể tạo **data inconsistency** trong full/incremental sync; kiểm loại nghiệp vụ và đối soát.
5. DTS full load tiêu thụ tài nguyên source và destination; đặt QPS/CPU alert và kế hoạch chạy ngoài giờ peak.
6. Theo dõi incremental lag, task errors, skipped DDL và **data validation** chứ không chỉ nhìn trạng thái “Running”.
7. Không coi “one-way sync” là backup/PITR hoặc phương án failback sang OLTP.
8. Chỉ cấp database/source IAM và network whitelist tối thiểu cho DTS, kiểm quyền resource group/Region.

Nguồn: [DTS RDS MySQL → ADB MySQL (10/2026)](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-instance-to-an-analyticdb-for-mysql-cluster), [DTS RDS MySQL → ADB MySQL V3](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-analyticdb-for-mysql-v3-0-cluster).

### 10.2. DataWorks và OSS

DataWorks hỗ trợ cấu hình nguồn RDS/OSS và target ADB MySQL, chọn source schema/columns, sync task và resource group. Nhưng **không phải** cứ có một DataWorks job là dữ liệu được stream liên tục; xem scheduling period, incremental connector và visibility latency.

Tài liệu [DataWorks import RDS MySQL → ADB (09/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/use-dataworks-to-import-data-4) mô tả đơn giản hóa import nhỏ; [OSS → ADB](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/use-dataworks-to-import-data-5) hướng dẫn nguồn file. Khi dataset tăng lớn, ưu tiên scalable ingestion, batching và file formats thay vì load từng row.

### 10.3. Freshness budget của một dashboard

Giả sử product yêu cầu “số đăng ký cập nhật trong 60 giây”:

```text
Freshness budget = CDC capture lag
                 + transport/queue lag
                 + transformation/window latency
                 + warehouse commit/visibility lag
                 + BI refresh/cache lag

Mục tiêu ví dụ:
Source COMMIT → DTS 15 s → transform 10 s → write 5 s
             → BI refresh 20 s = tổng 50 s (theo P95 đo thật)
```

Đây là **phép tính giả định**, không phải cam kết độ trễ của DTS/Flink/ADB/Hologres. Nếu một mắt xích chậm hơn, end-to-end không đạt SLO dù SQL query rất nhanh. Cần event timestamps và dashboard hiển thị **last updated / data as of** để người dùng hiểu dữ liệu đang ở thời điểm nào.
## 11. Mô hình dữ liệu phân tích: grain, fact, dimension, SCD

### 11.1. Từ OLTP normalized đến star schema

Trong RDS, bảng `students`, `courses`, `enrollments`, `payments` thường được chuẩn hóa phục vụ tính đúng đắn transaction. Ở hệ OLAP, có thể dùng **star schema** gồm fact tables nhiều hàng và dimension tables để tối ưu phân tích đa chiều.

```mermaid
flowchart TB
    FE["fact_enrollment_event\nmột row / event_id"] --> DC["dim_course\ncourse_id, category, instructor"]
    FE --> DS["dim_student\nstudent_id, region, cohort"]
    FE --> DT["dim_date\ncalendar_date, month, quarter"]
    FE --> DN["dim_tenant\ntenant_id, business unit"]
    FP["fact_payment\nmột row / payment transaction"] --> DC
    FP --> DS
    FP --> DT
    FP --> DN
```

- **Fact table:** số lượng đăng ký, số tiền, event học tập, thời điểm.
- **Dimension:** khóa học, danh mục, Region, calendar, business unit.
- **Grain:** một row biểu diễn sự kiện gì; ví dụ **một enrollment event**, không phải “một sinh viên”.
- **Surrogate/business key:** định danh ổn định để dedup, JOIN và theo dõi thay đổi.
- **Slowly Changing Dimension (SCD):** thuộc tính thay đổi theo thời gian. Type 1 ghi đè hiện tại, Type 2 giữ effective_from/effective_to để report dựa trên thuộc tính lúc transaction xảy ra.

**Không JOIN fact tables khác grain rồi SUM trực tiếp:** nếu một enrollment có 3 payment attempts và 5 activity events, JOIN cả ba có thể nhân 15 bản ghi, làm tăng doanh thu giả. Aggregate mỗi bảng về grain thích hợp trước khi JOIN.

### 11.2. Các bảng mẫu

| Bảng | Grain | Khóa nghiệp vụ | Trường phân tích |
|---|---|---|---|
| `fact_enrollment` | Một lần đăng ký khóa học | `enrollment_id` | tenant_id, course_id, student_id, enrolled_at, status |
| `fact_payment` | Một transaction thanh toán | `payment_id` | tenant_id, enrollment_id, amount, currency, paid_at |
| `fact_learning_event` | Một learning event idempotent | `event_id` | student_id, course_id, event_type, duration_ms, occurred_at |
| `dim_course` | Một khóa học theo SCD policy | `course_id` | title, category, instructor, effective_from/to |
| `dim_student` | Một sinh viên/snapshot | `student_id` | region, cohort, joined_at |
| `dim_date` | Một ngày | `calendar_date` | day, month, quarter, year |

**Privacy-by-design:** không copy email, số điện thoại hoặc thông tin payment nhạy cảm vào data mart nếu báo cáo chỉ cần IDs ẩn danh/cohort/amount. Phải có retention, erasure/correction propagation, masking và quyền export.

### 11.3. Event semantics ảnh hưởng trực tiếp COUNT/SUM

- Kafka/SLS delivery có thể **at-least-once**: trùng `event_id` khi retry; cần dedup.
- `PAID`, `REFUNDED`, `CANCELLED` là các trạng thái khác nhau; doanh thu thực không thể SUM mọi row.
- Không cộng VND và USD nếu chưa quy đổi theo tỷ giá/FX date nhất quán.
- Lưu timestamp UTC, derive business calendar date theo múi giờ báo cáo.
- Late-arriving events và sửa/xóa dữ liệu cần watermark, upsert/retraction hoặc rebuild aggregates có chính sách.
- Đối chiếu business invariants với RDS: số đơn đã thanh toán, tổng tiền, số lượng enrollments theo tenant.

## 12. AnalyticDB for MySQL: thiết kế distribution và partition

### 12.1. Phân phối bằng hash key có cardinality cao

Với AnalyticDB for MySQL, `DISTRIBUTED BY HASH(event_id)` dùng hash distribution. Theo tài liệu Alibaba, key nên phân bố đều, có cardinality cao, có ích cho JOIN/filter khi phù hợp. Không chọn `event_day` làm distribution key chỉ vì mọi report có filter ngày: các giao dịch cùng ngày có thể tập trung lên một số workers gây skew.

**Partition key** tổ chức dữ liệu theo thời gian/nhóm để pruning và retention. Theo SQL V3, các clauses `PARTITION BY VALUE (...)` và `LIFECYCLE` tồn tại cho table formats phù hợp, nhưng số lifecycle/retention semantics khác giữa loại bảng/Edition; không sao chép một số giả rồi gọi là “giữ N ngày” trên mọi sản phẩm.

### 12.2. DDL lab AnalyticDB for MySQL V3

**Chỉ chạy trên database lab được cấp phép, theo Edition/version hỗ trợ SQL này.** Mẫu dùng một table đơn giản, không bật retention tự xóa để tránh mất dữ liệu ngoài dự kiến:

```sql
CREATE DATABASE IF NOT EXISTS lms_analytics;

CREATE TABLE IF NOT EXISTS lms_analytics.enrollment_events (
    event_id BIGINT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    event_day DATE NOT NULL,
    amount DECIMAL(12,2),
    PRIMARY KEY (event_id)
)
DISTRIBUTED BY HASH (event_id);

INSERT INTO lms_analytics.enrollment_events
    (event_id, tenant_id, student_id, course_id, event_type, event_day, amount)
VALUES
    (1, 't-13', 1001, 42, 'ENROLLED', '2026-11-27', 0),
    (2, 't-13', 1001, 42, 'PAID', '2026-11-27', 199000),
    (3, 't-13', 1002, 42, 'ENROLLED', '2026-11-28', 0),
    (4, 't-13', 1002, 42, 'PAID', '2026-11-28', 199000),
    (5, 't-28', 3001, 43, 'ENROLLED', '2026-11-28', 0);

SELECT tenant_id, event_day,
       COUNT(*) AS total_events,
       SUM(CASE WHEN event_type='PAID' THEN amount ELSE 0 END) AS paid_amount
FROM lms_analytics.enrollment_events
GROUP BY tenant_id, event_day
ORDER BY tenant_id, event_day;
```

**Giải thích:** `event_id` là unique key của lab, không khẳng định có đủ columns cho business logic thực tế; `tenant_id` phải được enforce ở Reporting API và DB privileges; `event_day` dùng DATE đơn giản hóa timezone. Trong production, lưu timestamp UTC và currency, có model dedup/refund, fact grain và CDC riêng.

### 12.3. Khi nào thêm partition?

Mẫu **chỉ mô tả clause**, cần điều chỉnh theo CREATE TABLE docs của Edition thực:

```sql
-- Chỉ minh họa; kiểm quy tắc data type/retention trước khi dùng:
-- PARTITION BY VALUE (event_day)
-- LIFECYCLE <APPROVED_RETENTION_SETTING>
```

Nếu query chỉ xem 7 ngày gần nhất trong bảng giữ 24 tháng, partition pruning giúp tránh scan nhiều partitions. Nhưng quá nhiều partitions nhỏ hoặc retention sai sẽ tăng metadata costs hoặc xóa dữ liệu còn cần lưu theo pháp lý.

### 12.4. Hash key event_id có lúc không tối ưu JOIN

Query chủ yếu JOIN `course_id` với `dim_course` có thể phải shuffle rows nếu fact phân phối theo `event_id`. Trong POC hãy thử `DISTRIBUTED BY HASH(course_id)`/`student_id` với dataset giả tương đương rồi so:

- Network shuffle bytes, worker skew, p95 latency.
- Insert and update throughput, memory/spill.
- Partition pruning/scan bytes.
- Data redistribution cost khi thay distribution key.

Đừng thay key của bảng hàng tỷ rows trực tiếp trong production. Thường cần tạo bảng mới, backfill + incremental updates, validate checksum, đổi views/consumers và rollback plan.

Nguồn: [ADB MySQL schema design](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/use-cases/schema-design), [ADB MySQL table optimization FAQ](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/support/databases-and-tables).

## 13. AnalyticDB for PostgreSQL: row/column storage và MPP distribution

### 13.1. Mẫu bảng phân tích row-oriented

```sql
-- SQL dành cho AnalyticDB for PostgreSQL, KHÔNG phải RDS MySQL.
CREATE TABLE lms_enrollment_events (
    event_id BIGINT,
    tenant_id TEXT,
    student_id BIGINT,
    course_id BIGINT,
    event_type TEXT,
    event_day DATE,
    amount NUMERIC(12,2)
)
DISTRIBUTED BY (event_id);

INSERT INTO lms_enrollment_events
    (event_id, tenant_id, student_id, course_id, event_type, event_day, amount)
VALUES
    (1, 't-13', 1001, 42, 'ENROLLED', '2026-11-27', 0),
    (2, 't-13', 1001, 42, 'PAID', '2026-11-27', 199000),
    (3, 't-13', 1002, 42, 'ENROLLED', '2026-11-28', 0),
    (4, 't-13', 1002, 42, 'PAID', '2026-11-28', 199000);

SELECT tenant_id, event_day,
       SUM(CASE WHEN event_type='PAID' THEN amount ELSE 0 END) AS revenue
FROM lms_enrollment_events
GROUP BY tenant_id, event_day
ORDER BY tenant_id, event_day;
```

Đây là mẫu row-oriented mặc định theo các deployment modes phù hợp. Một bảng column-oriented append-heavy **chỉ với engine/version hỗ trợ**:

```sql
-- CHỈ dùng nếu edition/version ADB PG hỗ trợ append-only column store.
-- Serverless mode có giới hạn WITH storage_parameter theo tài liệu 2026.
CREATE TABLE lms_events_columnar (
    event_id BIGINT,
    tenant_id TEXT,
    event_day DATE,
    amount NUMERIC(12,2)
)
WITH (appendonly=true, orientation=column)
DISTRIBUTED BY (event_id);
```

**Cảnh báo:** Serverless mode không hỗ trợ một số `WITH storage_parameter`; Beam hybrid row-column chỉ có V7.0; `DISTRIBUTED REPLICATED` được hỗ trợ từ V6.0, không có ở V4.3. Kiểm docs đúng version/Region trước khi copy SQL.

### 13.2. Chiến lược distribution trong ADB PostgreSQL

- **Hash distribution:** `DISTRIBUTED BY(student_id)` khi nhiều joins theo student và data cân đối.
- **Random distribution:** `DISTRIBUTED RANDOMLY` khi không có key phù hợp; JOIN thường phải shuffle.
- **Replicated dimension:** `DISTRIBUTED REPLICATED` cho bảng dimension nhỏ trên **version có hỗ trợ**, tránh duplicate storage cho bảng lớn.
- **Columnar storage:** phù hợp append/batch load + scan ít columns; row-oriented hữu ích cho point updates; hybrid theo version/Edition.

`EXPLAIN` chỉ cho plan; `EXPLAIN ANALYZE` **thực thi query** và có thể tiêu thụ đáng kể compute. Thử trên lab có giới hạn.

Nguồn: [ADB PostgreSQL Manage tables](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/developer-reference/manage-tables), [Table distribution](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/developer-reference/define-table-distribution), [Storage models](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/user-guide/storage-models).

## 14. SQL báo cáo: revenue, cohort và funnel

Các ví dụ SQL dùng để giải thích logic. Function ngày, JSON, identifier quoting và optimizer hints khác giữa MySQL/PG/ClickHouse/MaxCompute; phải chuyển đổi theo dialect/Edition.

### 14.1. Doanh thu theo khóa học

```sql
SELECT tenant_id, course_id,
       COUNT(*) AS paid_events,
       SUM(amount) AS total_revenue
FROM lms_analytics.enrollment_events
WHERE event_type = 'PAID'
  AND event_day >= '2026-11-01'
  AND event_day < '2026-12-01'
GROUP BY tenant_id, course_id
ORDER BY total_revenue DESC
LIMIT 20;
```

Trong production phải dedup `payment_id`, trừ refunds/chargebacks, có currency, timezone và trạng thái transaction authoritative. Nếu một payment có nhiều event retried, `COUNT(*)` không phải số payment thực.

### 14.2. Cohort retention theo tháng

Logic: tháng đăng ký đầu của mỗi student → mỗi tháng còn hoạt động → số người còn giữ lại.

```sql
-- SQL khái quát, yêu cầu ETL tạo các bảng monthly ở dưới.
WITH first_enrollment AS (
    SELECT tenant_id, student_id, MIN(enrolled_month) AS cohort_month
    FROM analytics_enrollment_monthly
    GROUP BY tenant_id, student_id
),
monthly_active AS (
    SELECT DISTINCT tenant_id, student_id, active_month
    FROM analytics_activity_monthly
)
SELECT f.tenant_id, f.cohort_month, a.active_month,
       COUNT(DISTINCT f.student_id) AS retained_students
FROM first_enrollment f
JOIN monthly_active a
  ON a.tenant_id = f.tenant_id
 AND a.student_id = f.student_id
WHERE a.active_month >= f.cohort_month
GROUP BY f.tenant_id, f.cohort_month, a.active_month
ORDER BY f.tenant_id, f.cohort_month, a.active_month;
```

**Hai bảng monthly không được tạo bởi DDL mục 12**; phải xây chúng qua DataWorks/ETL. Tính retention rate còn cần mẫu số cohort size, quy tắc người active, xử lý tháng chưa hoàn tất và late events.

### 14.3. Funnel VIEW → ENROLL → PAID

```sql
SELECT tenant_id, course_id,
       COUNT(DISTINCT CASE WHEN event_type='VIEWED' THEN student_id END) AS viewers,
       COUNT(DISTINCT CASE WHEN event_type='ENROLLED' THEN student_id END) AS enrollers,
       COUNT(DISTINCT CASE WHEN event_type='PAID' THEN student_id END) AS payers
FROM lms_analytics.enrollment_events
GROUP BY tenant_id, course_id;
```

Query chỉ đếm người xuất hiện ở mỗi trạng thái, **chưa bảo đảm đúng thứ tự event-time funnel**. Funnel thực phải kiểm step order, same-session/attribution windows, bot filtering, dedup và event timestamps.

## 15. Tối ưu SQL: EXPLAIN trước khi tăng tài nguyên

### 15.1. Quy trình phân tích query chậm

1. Xác định query fingerprint, sample parameters, dataset size, query time và concurrent queries.
2. Kiểm filter trên partition key: có pruning hay full scan nhiều tháng?
3. Kiểm data distribution/skew: một worker xử lý hầu hết rows?
4. Kiểm JOIN plan: broadcast/repartition shuffle/large fact-fact join?
5. Kiểm statistics/cardinality và query optimizer; refresh stats nếu được hỗ trợ.
6. Kiểm sort/group-by: spills sang disk, memory quota, distinct count.
7. Kiểm số cột đọc: `SELECT *` trên bảng wide columns.
8. Kiểm network/cluster resources và workload management/group throttling.
9. Thử rewrite SQL, pre-aggregation/materialized views hoặc thay distribution/partition trong POC.
10. Benchmark lại với **cùng dataset, concurrency, warm-up, cache state và SLO**.

### 15.2. Anti-patterns

| Anti-pattern | Hệ quả | Hướng xử lý |
|---|---|---|
| `SELECT *` trên fact 80 cột | Quét nhiều bytes | Chọn cột cần |
| Bọc partition key bằng function trong WHERE | Có thể mất partition pruning | Filter typed range trực tiếp |
| JOIN hai fact rất lớn trước aggregate | Shuffle/memory lớn | Aggregate theo grain trước |
| Distribution theo ngày/hot course | Worker skew | Key cardinality/balance cao |
| BI nhiều users cùng chạy SQL dài | Query queue dài | Resource groups, query limits, materialized view |
| Event datetime không thống nhất UTC | Mất/nhân ngày theo timezone | UTC + business date conversion |
| Count clickstream raw | Duplicates làm sai metrics | Dedup event_id và retractions |
| Report quét 24 tháng trên từng page view | Phí và độ trễ | Partition, summaries/cached dashboards |
| Partition mỗi student | Metadata overhead cực lớn | Partition time, hash distribute ID |
| Query timeout rồi retry vô hạn | Retry storm và bill tăng | Deadline/retry budget/cancellation |
| Tăng Edition để “chữa” SQL thiếu filter | Tăng phí, chưa chắc nhanh | EXPLAIN/optimize trước |

### 15.3. Materialized views và freshness

Materialized views/aggregate tables giảm query runtime nhưng có **refresh/maintenance cost** và staleness. ADB for PostgreSQL/Hologres hỗ trợ incremental/real-time materialized views tùy version và query shapes. Phải đo song song **p95 query và result freshness**, không gọi “view luôn realtime” nếu pipeline/refresh lag.

## 16. Bảo mật: RAM, VPC, database SQL grants và BI authorization

### 16.1. Bốn ranh giới bảo mật

| Tầng | Kiểm cái gì? | Sai lầm thường gặp |
|---|---|---|
| **Alibaba Cloud RAM** | Ai tạo/xóa/sửa cluster, KMS, DTS, DataWorks/billing | Cấp cloud FullAccess cho Reporting API |
| **VPC/private endpoint/allowlist** | Process nào kết nối TCP tới DB | Mở public endpoint/0.0.0.0/0 để sửa timeout |
| **Database account/GRANT** | Ai SELECT tables, CREATE DDL, UPDATE/DELETE | BI tool dùng privileged DB account |
| **Application/BI auth** | User thuộc tenant/course nào, được xem report nào | Tin client gửi tenantId và query không kiểm |

Được kết nối qua network hoặc RAM role **không đồng nghĩa** có quyền SQL. Kubernetes RBAC của Pod cũng không tự cấp SQL permission trên AnalyticDB.

### 16.2. Kết nối private và TLS

- Tạo cluster/reporting endpoint ở Region phù hợp, chọn internal endpoint nếu hỗ trợ.
- Allowlist IP/CIDR hoặc security group theo sản phẩm; với ACK phải xác định egress source IP thực, với DataWorks phải xác định resource group network.
- Bật TLS nếu engine/edition hỗ trợ, verify certificate/hostname, quản lý CA/truststore; không tắt validation để “cho chạy” production.
- Không nhúng database password vào image, `application.yml` commit, bash history hay BI dashboard link; dùng secrets manager/RAM/RRSA đúng nhu cầu.
- Với on-premises BI, ưu tiên VPN/private connectivity/controlled bastion hơn public database rộng.
- Kiểm residency/cross-region/cross-account khi dùng warehouse/OSS lake và vendor connectors.

### 16.3. Governance cho dữ liệu analytics

- Phân loại `public/internal/confidential/restricted`; chỉ copy fields được phê duyệt.
- Masking/pseudonymization, row/column access controls hoặc authorized views, không coi dữ liệu analytics là public.
- Audit SQL, export CSV/Excel, quyền tải xuống OSS, thay đổi policy.
- Quản lý retention/lifecycle, data erasure và correction propagation từ OLTP.
- Hạn chế high-cardinality metric labels chứa user IDs hoặc PII; log chỉ các SQL fingerprints đã redacted.
- Database backup/DR và event logs có quy tắc phân quyền độc lập.

### 16.4. Kiểm tính đúng đắn dữ liệu tài chính

AnalyticDB có thể lưu aggregated revenues nhưng **không nên là nguồn duy nhất** cho quyết định thanh toán/chuyển tiền. Khoản refund, duplicate events, multi-currency conversion và late arriving transactions cần reconciliation với RDS authoritative ledger; privacy/financial compliance không biến mất khi sao dữ liệu sang warehouse.
## 17. Spring Boot Reporting API: tách kết nối OLTP và OLAP

### 17.1. Một ứng dụng có hai datasource, hai mục đích

- **OLTP datasource RDS:** phục vụ enrollment, payment, cập nhật hồ sơ/khóa học; yêu cầu ACID và nhất quán.
- **Analytics datasource AnalyticDB/Hologres:** chỉ đọc curated reporting tables; giới hạn concurrency và query time độc lập.
- Không chuyển toàn bộ `@Transactional`/JPA repositories sang AnalyticDB bằng cách thay JDBC URL.
- Khi hệ thống analytics outage, API giao dịch vẫn phục vụ; reporting API có thể trả `503` hoặc kết quả cache hợp lệ đã ghi **data_as_of**.
- BI user chỉ được query tenant đã xác thực, thời gian cho phép và những báo cáo được duyệt.

Ví dụ Spring Boot 3.x skeleton với nguồn giao dịch mặc định và reporting datasource được tạo riêng:

```yaml
spring:
  datasource:
    url: ${OLTP_JDBC_URL}
    username: ${OLTP_DB_USER}
    password: ${OLTP_DB_PASSWORD}

app:
  reporting:
    datasource:
      jdbc-url: ${ANALYTICS_JDBC_URL}
      username: ${ANALYTICS_DB_USER}
      password: ${ANALYTICS_DB_PASSWORD}
      maximum-pool-size: 4
      connection-timeout: 2000
    query-timeout-seconds: 15
    max-report-days: 90
    max-concurrent-queries: 8
```

**Lưu ý:** prefix `app.reporting.datasource` chưa được Spring Boot tự biến thành DataSource. Phải định nghĩa `@ConfigurationProperties` + `@Bean` cho HikariDataSource/`JdbcTemplate` cùng qualifier, đánh dấu `@Primary` cho OLTP nếu có nhiều beans và quản lý transaction manager riêng. Tùy phiên bản Hikari, cấu hình `jdbc-url` khi bind trực tiếp khác `url` của Spring Boot DataSource auto config. Các số là thông số **lab**, phải tuning theo query latency, database concurrency và số Pods.

### 17.2. JDBC connection strings

| Engine | Ví dụ URL cấu trúc | Driver cần |
|---|---|---|
| ADB for MySQL | `jdbc:mysql://<ADB_MYSQL_PRIVATE_ENDPOINT>:3306/lms_analytics` | MySQL JDBC có TLS |
| ADB for PostgreSQL | `jdbc:postgresql://<ADB_PG_PRIVATE_ENDPOINT>:5432/lms_analytics` | PostgreSQL JDBC có TLS |
| Hologres | PostgreSQL-protocol JDBC với endpoint/port thực của instance | PostgreSQL JDBC |
| ClickHouse | ClickHouse JDBC URL theo edition/driver/endpoint được cung cấp | ClickHouse JDBC |
| MaxCompute | MaxCompute JDBC/SDK/SQL gateway theo tài liệu sản phẩm | Driver/SDK MaxCompute |

Port chỉ là **mặc định thường gặp**; không cam kết mọi edition/Region. Đọc endpoint thực trong console, cấu hình trusted CA và account SQL thích hợp. Theo [ADB MySQL JDBC docs (07/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/java), dùng MySQL driver và port mặc định 3306 khi endpoint cấu hình tương ứng.

### 17.3. Parameterized SQL và row-level authorization

Mẫu Java **skeleton** với `JdbcTemplate` (đã inject từ reporting datasource):

```java
public List<CourseRevenueRow> reportRevenue(
        AuthenticatedPrincipal principal,
        LocalDate fromInclusive,
        LocalDate toExclusive) {
    String tenant = principal.authorizedTenantId(); // server-verified
    long days = ChronoUnit.DAYS.between(fromInclusive, toExclusive);

    if (days < 1 || days > 90) {
        throw new IllegalArgumentException("Report date range is not allowed");
    }

    String sql = """
        SELECT course_id, SUM(amount) AS revenue
          FROM lms_analytics.enrollment_events
         WHERE tenant_id = ?
           AND event_type = 'PAID'
           AND event_day >= ?
           AND event_day < ?
         GROUP BY course_id
         ORDER BY revenue DESC
         LIMIT 20
        """;

    return analyticsJdbc.query(sql,
        (rs, n) -> new CourseRevenueRow(
            rs.getLong("course_id"), rs.getBigDecimal("revenue")),
        tenant, Date.valueOf(fromInclusive), Date.valueOf(toExclusive));
}
```

Đây là mã minh họa cấu trúc, **không phải một class Java hoàn chỉnh**: thiếu imports, DI, records, errors và bean config. Java text block yêu cầu Java version hỗ trợ. Không đưa arbitrary SQL từ client vào JDBC. Nếu report cho phép sort/group field, dùng whitelist/enum và SQL builder có parameterized inputs; bind tenant từ authenticated principal thay vì tin `?tenantId=...`.

### 17.4. Bảo vệ database khỏi traffic BI

- Giới hạn số report requests/user/tenant và SQL concurrency/global quota.
- Set statement timeout/budget, memory and result-size limits thích hợp.
- Caching kết quả 15–60 giây có thể giảm queries, nhưng phải kiểm freshness và không cache PII chung nhiều users.
- Với RDS OLTP outage, không dùng số liệu warehouse để xác nhận thanh toán trong giao dịch.
- Ghi `data_as_of` từ pipeline watermark, không dùng timestamp `SELECT NOW()` tại BI rồi khẳng định data mới nhất.
- Theo dõi `query_timeout`, `db_pool_pending`, p95 report API và bytes scanned per request.

## 18. Lab A — AnalyticDB for MySQL để xây dashboard doanh thu

**Mục tiêu:** tạo cluster lab, nhập dữ liệu giả, chạy các SQL aggregate cơ bản, đo thời gian và thiết kế luồng CDC RDS → AnalyticDB.

### 18.1. Điều kiện và an toàn

- Alibaba Cloud account/Region lab đã được ủy quyền, budget, owner, lịch cleanup.
- **Basic Edition** cho lab không cần HA; nếu muốn test HA production, xem Enterprise Edition. Không mở mua mới Data Lakehouse Edition legacy.
- Private endpoint/whitelist đúng nguồn truy cập từ ECS/ACK/BI; tài khoản DDL và reporting reader tách biệt.
- Có thể chạy SQL console hoặc MySQL JDBC; không phải tạo RDS thật nếu không có ngân sách.
- Data chỉ là rows giả, không chứa PII học viên.
- Giới hạn concurrency và query time; không stress tenant/cluster shared.

### 18.2. Quy trình thực hiện

1. Trong **AnalyticDB for MySQL console**, chọn Region/Edition/SKU phù hợp, ghi cluster ID, vSwitch, VPC, node/compute resource và storage.
2. Tạo database account có quyền schema cần thiết để dựng dữ liệu; tạo read-only account dành riêng cho BI.
3. Cấu hình internal endpoint/whitelist/TLS và kiểm kết nối bằng console/MySQL JDBC.
4. Chạy `CREATE DATABASE`/`CREATE TABLE`/`INSERT` ở mục 12, xác nhận số row của bảng lab là 5.
5. Chạy SQL revenue per tenant/day và top course, đọc output đối chiếu thủ công:
   - Tenant `t-13` có hai payment events × 199.000 = 398.000 (đơn vị lab).
   - Tenant `t-28` chưa có `PAID` trong mẫu → paid_amount = 0.
6. Dùng `EXPLAIN` xem plan cơ bản, phân biệt filter/aggregate, distribution.
7. Nếu có workload generator an toàn, thêm một tập events giả nhỏ và đo p50/p95, query memory, bytes scanned.
8. Thử BI/reporting account `SELECT` được và `DROP/DELETE` bị từ chối, **chỉ trong schema lab**.
9. Nếu có RDS MySQL lab: cấu hình DTS full + incremental theo prerequisites; đo full-load impact, CDC lag, data reconciliation, duplicate/cascade pitfalls.
10. Ghi bill theo ngày và dọn cluster/ingestion resources sau lab, xác minh không giữ chargeable nodes/datasets ngoài dự kiến.

**Không kết luận “ADB phục vụ một tỷ rows dưới một giây” từ bảng 5 rows.** SQL lab chứng minh cú pháp và workflow, còn hiệu năng cần POC dataset đại diện.

### 18.3. Chế độ thất bại cần kiểm

- Query BI thiếu tenant filter → **fail security requirement**.
- Source RDS có UPDATE/DELETE nhưng DTS task không hỗ trợ một kiểu thay đổi → target lệch, cần đối soát.
- DTS lag 8 phút nhưng BI hiển thị “real-time” → **fail freshness**.
- Basic Edition gặp instance failure → thiếu HA; không khuyến nghị cho báo cáo production quan trọng.
- Metadata/secret credentials lộ trong CI logs → fail governance; dừng và xử lý incident.

## 19. Lab B — AnalyticDB for PostgreSQL: distribution và column store

**Mục tiêu:** tìm hiểu MPP distribution qua plan, dùng SQL PostgreSQL tương thích và kiểm hiệu quả row/column storage **chỉ trong version hỗ trợ**.

1. Tạo một AnalyticDB for PostgreSQL instance lab có permission/VPC/Region phù hợp.
2. Ghi rõ V4.3/V6.0/V7.0, **elastic storage hoặc serverless mode**.
3. Dựng row-oriented table ở mục 13 và query aggregate.
4. Đọc `EXPLAIN`, xác định worker distribution, data movement.
5. Nếu mode hỗ trợ `WITH (appendonly=true, orientation=column)`, tạo columnar table trên dataset giả; với serverless có giới hạn `WITH` thì bỏ qua.
6. Load dữ liệu với cùng schema/query, kiểm read/aggregation latency, insert throughput và memory/disk.
7. Thử `DISTRIBUTED BY (student_id)` trên bảng clone lab nếu muốn so JOIN co-location.
8. Chỉ thử `DISTRIBUTED REPLICATED` cho small dimension ở **V6.0+** và không so trên bảng khổng lồ.
9. Kết nối với PostgreSQL JDBC read-only/TLS, test failure/timeout.
10. Ghi query plans, dữ liệu đo, cost và cleanup resources theo owner.

Khi so sánh row/column, hãy kiểm warmed caches, dataset size, concurrency và run multiple iterations; một lần chạy query không đủ kết luận. Không gán compatibility của RDS PG native lên AnalyticDB PG mà không kiểm functions/transaction details.

## 20. Lab C — POC lựa chọn MaxCompute, Hologres, ClickHouse

Lab này **không bắt buộc tạo ba cluster khác nhau**. Thực hành là lập POC matrix và thực thi trên các dịch vụ được cấp ngân sách.

### 20.1. Ba hồ sơ workload giả định

| Profile | Workload | Shortlist |
|---|---|---|
| **A — Báo cáo tài chính đêm** | 8 TiB logs, batch SQL 2 giờ/ngày, data trễ 24h chấp nhận | MaxCompute + OSS data lake, hoặc ADB Enterprise lakehouse |
| **B — Dashboard chiến dịch** | 200 GiB/ngày Kafka events, freshness <15 s, 500 concurrent viewers | Hologres + Flink, so với ADB real-time ingest |
| **C — Ad hoc events** | 10 tỷ rows nhiều dimensions và SQL wide-table analytics | ApsaraDB ClickHouse vs AnalyticDB theo actual query mix |

Các số này **không phải sizing/throughput đã chứng minh**. Mỗi lựa chọn phải có POC với SKU cụ thể và số đo.

### 20.2. Cách so công bằng

- Same dataset, schema semantics, timezone, data quality rules và masking.
- Same query suite (revenue, cohort, funnel, multi-dimensional filter).
- Same base/peak concurrency, warm-up và query budgets.
- Same ingestion pattern: batch, streaming, duplicates, upserts, late events, deletes.
- Same freshness objective đo **source-to-query visibility** chứ không chỉ query duration.
- Compare query p50/p95/p99, throughput, queue time, scanned bytes, cost/query.
- Assess driver/BI compatibility, export governance, DR/recovery and Region availability.
- Measure TCO gồm compute/storage, ingestion/DTS/DataWorks/Flink, network/OSS, logs và vận hành.

**Tiêu chí PASS:** đạt data correctness, freshness, interactive SLA và budget đồng thời, không chỉ p50 query nhanh nhất.

## 21. Vận hành HA, backup và recovery cho analytics

### 21.1. HA khác phục hồi dữ liệu

- **HA:** replica/multi-AZ tự phục vụ khi một node lỗi theo SKU/Edition, nhưng application vẫn có thể bị reset connections.
- **Backup/PITR:** khôi phục khi dữ liệu bị xóa nhầm, schema đổi sai hoặc pipeline ghi sai. Availability replica không giúp chống logical corruption được replicate.
- **RPO:** lượng dữ liệu có thể mất khi phục hồi; với warehouse **được rebuild từ source** có thể lựa chọn RPO khác OLTP nhưng vẫn cần retention của source/binlogs.
- **RTO:** mất bao lâu để có báo cáo hợp lệ trở lại, gồm restore, replay CDC, warm cache, validation và BI reconnect.
- **Region DR:** cross-region copies, network/IAM, KMS, endpoint failover, DataWorks/DTS tasks và audit logs đều phải nằm trong DR plan.

### 21.2. Edition tạo khác biệt HA

- ADB MySQL **Enterprise Edition** multi-replica storage, phù hợp production HA theo contract/config; **Basic Edition** single replica, không có HA.
- ADB PostgreSQL availability phụ thuộc instance mode, deployment topology và Region; đừng suy “serverless = mọi lỗi tự phục hồi ngay”.
- Hologres/MaxCompute/ClickHouse có SLA/backup/failover riêng; xem edition/region/DR features cụ thể.
- Cần kết nối JDBC retry có deadline, không retry không giới hạn truy vấn quá nặng khi failover.

### 21.3. Recovery khi pipeline sai dữ liệu

Tình huống: job Flink xử lý duplicate events và làm tổng doanh thu tăng hai lần.

1. **Giữ evidence**: source offsets/CDC positions, job version, query snapshot, audit logs.
2. Ngừng hoặc cô lập writer lỗi, không xóa source data.
3. Xác định phạm vi sai theo tenant/time/partitions.
4. Sửa transform/dedup logic trong staging và kiểm event replay.
5. Rebuild partitions/tables bị ảnh hưởng từ **source authoritative** hoặc validated data lake snapshot.
6. Chạy reconciliation: row counts, distinct event IDs, payment sums và business invariants.
7. Chuyển BI report sang curated table đã kiểm, công bố lại data_as_of.
8. Ghi RTO, quan sát lỗi trở lại và đóng incident.

**Không xóa toàn bộ analytical warehouse làm “rollback” tự động** nếu chưa biết dữ liệu nguồn còn đủ log/retention để rebuild, và không sửa/rollback RDS production chỉ vì bản sao báo cáo sai.

## 22. Giám sát: query latency và freshness phải cùng nằm trên dashboard

| Metric | Nguồn quan sát | Ý nghĩa |
|---|---|---|
| Query p50/p95/p99 | AnalyticDB/Hologres/ClickHouse query metrics, APM | User-facing report latency |
| Query queue wait | Workload/resource group metrics | Concurrency vs capacity |
| Scanned bytes/rows | Query profile/explain | Có pruning hay full scan? |
| CPU/memory/Spill | Worker/segment/resource group metrics | Skew, memory pressure |
| Worker skew | Per-worker/task stats | Distribution key không đều |
| Query timeout/cancellation | Engine/BI API logs | Retry storms và UX errors |
| DTS/CDC lag | DTS task/offsets, DataWorks schedule | Data freshness error |
| End-to-end event age | Event timestamp → warehouse visibility | Freshness SLO thật |
| Reconciliation diff | SQL data quality tasks | Business correctness |
| Storage hot/cold/cache | Engine billing/metrics | Storage cost và pruning |
| OSS scanned/read requests | OSS logs/compute metrics | Lake query expenses |
| BI export/access audit | Quick BI/SQL audit/ActionTrail | Data leakage/unauthorized report |
| Dashboard 4xx/5xx | ALB/API metrics | Authorization/availability |
| Compute/billing spike | Cost Management, Budgets | SQL runaway/scheduled jobs |

### 22.1. Định nghĩa một SLO có thể đo

Ví dụ cho bảng điều khiển đào tạo (giả định):

```text
Dashboard query latency p95:      < 800 ms
Dashboard data freshness p95:      < 60 s
Data correctness reconciliation: >= 99.99% accepted records
Dashboard monthly availability:    99.9% target
Reporting API max concurrency:     40 queries per app group
Query timeout:                     15 s
Worst-case source log replay:      24 h after pipeline outage
```

Các giá trị minh họa, **không đại diện SLA của sản phẩm**. Nếu ứng dụng có 50 Pods và mỗi Pod mở 10 JDBC connections phân tích, hệ thống có thể có 500 connections; cần dự toán scheduler/memory/queue concurrency ở engine. Với p95 freshness, dùng đồng hồ synchronized, event-time/commit-time chính xác, tránh hiểu “timestamp latest row” như freshness toàn dataset.

### 22.2. Alert theo triệu chứng, không chỉ CPU

- **Freshness lag** > SLO trong 5 phút → pipeline/DTS/DataWorks incident.
- **p95 query** tăng trong khi ingest bình thường → scan/skew/concurrency/plan.
- **Row count/checksum divergence** ở fact payment → data quality incident.
- **Bytes scanned per dashboard view** tăng bất thường → query không có partition filter.
- **Storage API/OSS errors** → external table/catalog/connectivity issue.
- **Quota exceeded** → query rejected/queueing, budget/resource group.
- **Unauthorized export** → security incident dù data warehouse query thành công.

## 23. Tổng chi phí sở hữu: đừng chỉ tính phí cluster

### 23.1. TCO model

```text
Monthly analytics TCO =
    OLAP compute (reserved + elastic/serverless/query units)
  + hot/cold/cache/table storage
  + backups/replicas and disaster recovery
  + DTS/DataWorks/Flink/SLS/Kafka ingestion and transformation
  + OSS scans, storage API, network / cross-region egress
  + BI licensing, query APIs and result/export storage
  + KMS, audit logs, monitoring and retention
  + data quality/reconciliation jobs
  + DBA/platform/SRE operations and incident recovery
```

**AnalyticDB MySQL Enterprise/Basic** có dimension compute/storage/API requests/backup; modes cũ có reserved/elastic resource groups. **AnalyticDB PostgreSQL** tính compute/storage theo mode/Edition. **MaxCompute** tính storage và compute/task, **Hologres** compute+storage, **ClickHouse** cluster/storage/billing theo Edition. Phải dùng calculator và invoice thực tại Region/SKU.

### 23.2. Ví dụ TCO thuần giả định

| Hạng mục | Phương án A (USD/tháng giả định) | Phương án B (USD/tháng giả định) |
|---|---:|---:|
| Analytical compute | 650 | 390 |
| Storage + backup | 210 | 330 |
| DTS/DataWorks/Flink | 180 | 260 |
| OSS/network | 65 | 95 |
| BI/monitoring/audit | 120 | 145 |
| **Tổng** | **1.225** | **1.220** |

Đây là phép cộng minh họa, **không phải giá Alibaba Cloud năm 2026**. Phương án B có thể rẻ hơn 5 USD/tháng nhưng p95 latency không đạt yêu cầu; khi đó A mới có giá trị nghiệp vụ. Ngược lại, với workload batch chạy 2 giờ/ngày, engine serverless/auto-suspend có thể kinh tế hơn cluster luôn bật dù tốc độ đỉnh không cao nhất.

### 23.3. Chi phí dễ bị bỏ quên

- DataWorks exclusive resource group, DTS full-load + incremental task và logs.
- Một BI dashboard refresh mỗi 5 giây với 500 viewers có thể tạo nhiều queries; result cache/scheduling giảm phí.
- OSS file nhỏ tăng metadata requests/scan overhead; compaction/partition tuning cần compute.
- Query spill/failed queries và auto retries cũng tiêu thụ tài nguyên.
- Data quality job scan toàn bộ dataset hằng ngày có thể đắt hơn dashboard.
- Cross-region copies, KMS encryption and logging retention.
- Export dataset chứa PII tới OSS hoặc máy BI phát sinh security và data lifecycle risk.
- Tài nguyên lab không được xóa sau POC tiếp tục tính phí.

## 24. Quy trình migration và cutover một reporting workload

### 24.1. Không gọi OLTP-to-OLAP replication là “thay database”

Mục tiêu thường là **thêm tầng phân tích**, giữ RDS authoritative. Cutover chỉ đổi **nguồn trả lời báo cáo**, không phải chuyển transaction writes sang AnalyticDB. Rủi ro chính là BI trả kết quả không khớp, latency không đạt hoặc data freshness không đủ.

```mermaid
flowchart TD
    A["Inventory reports + SQL + SLO"] --> B["Choose analytics engine/edition"]
    B --> C["Schema mapping, grain, CDC + security"]
    C --> D["Create lab, load full source snapshot"]
    D --> E["Incremental CDC / event ingest"]
    E --> F["Parallel BI queries + reconciliation"]
    F --> G{"Freshness, correctness,\nlatency and TCO PASS?"}
    G -->|"No"| H["Tune schema/pipeline, retest"]
    H --> F
    G -->|"Yes"| I["Canary 5% reporting users"]
    I --> J{"SLO stable?"}
    J -->|"No"| K["Route reports back to prior source\nand reconcile gaps"]
    J -->|"Yes"| L["Progressive rollout + audit"]
    L --> M["Retire old report path after retention"]
```

### 24.2. Checklist trước canary

1. Có baseline reports từ RDS/read replica và expected aggregation.
2. Có dataset cùng thời điểm snapshot và CDC vị trí offset/binlog.
3. Validate row counts, distinct key counts và money sums theo tenant/date.
4. Có giới hạn record age/lag; BI hiển thị data-as-of.
5. Có SQL auth/tenant scoping và export governance.
6. Query p95/p99, concurrency queue và cost under load được đo.
7. Có rollback traffic routing, không phá dữ liệu OLTP.
8. Pipeline errors/DDL drift có alert và runbook.
9. Source log retention đủ cho replay trong RTO.
10. Release/BI owner, dashboards và migration ticket được ghi nhận.

### 24.3. Khi rollback báo cáo

- Chỉ quay traffic BI/API về nguồn cũ nếu query semantics còn đúng, không làm full scan RDS writer quá mức.
- Nếu source cũ là RDS read replica, phải kiểm lag và capacity đủ; đặt rate limit để tránh phá OLTP.
- Báo cáo đã export sai cần xác định người nhận và quy trình correction, không chỉ sửa query.
- Giữ analytical data/tables để điều tra, không xóa ngay rồi mất evidence.
- Không reverse-sync tất cả dữ liệu từ warehouse trở lại RDS; OLAP target không phải authoritative source.

## 25. Troubleshooting theo đúng lớp lỗi

| Triệu chứng | Lớp lỗi khả dĩ | Cách điều tra |
|---|---|---|
| JDBC tới ADB MySQL timeout | VPC/whitelist/endpoint/TLS | Kiểm internal endpoint, source IP, routes, port, CA |
| RAM role FullAccess nhưng `SELECT` bị denied | Cloud IAM ≠ SQL grants | Kiểm database account/schema/roles |
| Reporting API đọc được tenant khác | Authorization/key/data policy | Bind tenant từ authenticated principal, authorized views |
| DTS task Running nhưng ADB không có rows | Mapping/full sync/schema permission | Task logs, table selection, failed DDL |
| DTS lag 8 phút, BI ghi “real-time” | CDC/backlog/BI cache | Watermark, event age, refresh interval |
| Foreign keys từ RDS không có ở ADB | DTS schema sync limitations | Data quality rules và reconciliation |
| Revenue nhân đôi | Duplicate events/JOIN grain | Dedup payment_id và pre-aggregation |
| ADB MySQL reject cú pháp SQL dù MySQL driver kết nối được | Dialect/Edition support | Kiểm DDL/UPDATE/INDEX engine docs |
| ADB PostgreSQL V4.3 reject `DISTRIBUTED REPLICATED` | Version limitation | Dùng hash/random hoặc nâng version có kế hoạch |
| ADB PG serverless reject `WITH appendonly` | Storage mode limitation | Chọn syntax mode được hỗ trợ |
| Query p50 tốt nhưng p99 xấu tại peak | Queue/resource group, spill, skew | Query profile, concurrency limit, memory |
| Một worker 100% CPU | Hash distribution skew | Kiểm cardinality và hot partition |
| Fact-to-fact JOIN rất chậm | Network shuffle/grain | Co-location, pre-aggregate, explain |
| Query 7 ngày vẫn scan 24 tháng | Không có pruning | Typed time filter, partition design |
| `COUNT(DISTINCT)` OOM | High-cardinality aggregation | Pre-aggregate hoặc approximate khi cho phép |
| SQL báo cáo sai ngày | Timezone/late events | UTC, business timezone, watermark |
| ADB MySQL Basic outage | Không có HA | Enterprise/recovery plan phù hợp |
| OSS lake scan quá lâu | Small files, partition/catalog | Compaction, columnar formats, pruning |
| DTS full-load làm RDS writer chậm | Source load | Throttle, off-peak window, metrics |
| Hologres dashboard chậm cập nhật | Flink sink/offset/visibility | Job health, source timestamp, watermark |
| MaxCompute job hoàn thành nhưng BI còn số cũ | Downstream refresh/cache | Last materialization, Hologres/BI sync |
| ClickHouse báo cáo update/delete sai | MergeTree/mutation semantics | Data model/dedup/reconciliation |
| BI kết nối đứt sau failover | JDBC socket stale | Retry bounded, pool validation, DNS |
| TCO tăng khi traffic không đổi | Full scans/BI refresh/storage | Billing breakdown/query scans |
| Data Lakehouse Edition không mở mua mới | Product lifecycle | Chọn Enterprise/Basic đang hỗ trợ |

### 25.1. Runbook 10 bước

1. Xác nhận **cluster/Edition/Region, query/report, tenant và SLO** thực tế.
2. Kiểm auth: RAM principal, database account, BI roles, tenant filters.
3. Kiểm network private, whitelist, TLS, JDBC connection pool.
4. Tách latency **source → pipeline → query → BI render** bằng timestamps.
5. Đọc DTS/Flink/DataWorks logs, source offsets, lags và schema drift.
6. Đọc EXPLAIN/profile, dữ liệu quét, workers, skew, spill và query queue.
7. Kiểm đúngness: duplicate/late events, missing deletes, currency/timezone, joins.
8. Kiểm quotas, cost/resource group và concurrent BI sessions.
9. Sửa đúng lớp trong lab, giữ before/after queries và cost bằng chứng.
10. Canary/rollback đường báo cáo với rate limit để bảo vệ RDS; viết incident review.

**Không sửa mọi query chậm bằng cách tăng compute**, cũng không “khắc phục” dữ liệu BI lỗi bằng cách xóa RDS source hoặc cho mọi user SQL admin.

## 26. Ma trận kiểm thử 40 tình huống

| ID | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| T1 | RDS phục vụ checkout và BI scan nhiều bảng | Đánh giá ảnh hưởng OLTP, không dùng writer vô hạn |
| T2 | BI nhỏ trên RDS read replica | Có thể chưa cần warehouse riêng |
| T3 | 10 tỷ events cần aggregate nhiều chiều | POC MPP/columnar và chi phí |
| T4 | ADB MySQL Enterprise Edition | Multi-replica, kiểm HA/SLA theo SKU |
| T5 | ADB MySQL Basic Edition | Single replica, không có HA |
| T6 | Data Lakehouse Edition menu mua mới năm 2026 | Không mặc định còn mua được |
| T7 | DDL mode legacy áp lên Enterprise | Kiểm tương thích syntax/Edition |
| T8 | ADB PG V4.3 tạo replicated distribution | Không được hỗ trợ |
| T9 | ADB PG V7.0 dùng Beam hybrid | Kiểm mode/version và DDL |
| T10 | ADB PG serverless dùng WITH appendonly | Có thể không hỗ trợ storage parameters |
| T11 | MaxCompute bị gọi “chỉ batch qua đêm” | Bỏ sót near-real-time/MCQA 2.0 |
| T12 | Hologres query nhanh nhưng Flink lag | Freshness không đạt |
| T13 | ClickHouse có workload row UPDATE liên tục | Test mutation semantics, không coi là OLTP |
| T14 | Hash distribution theo ngày quá ít distinct | Skew, worker nóng |
| T15 | Partition ngày và query giới hạn 7 ngày | Pruning giảm scanned bytes khi đúng |
| T16 | JOIN fact payment và event khác grain | SUM bị nhân, cần aggregate trước |
| T17 | Event retry tạo trùng payment_id | Dedupe và đối soát doanh thu |
| T18 | SUM doanh thu VND với USD | Cần currency/group/FX policy |
| T19 | Reporting API tin tenantId từ client | Fail authorization |
| T20 | Read-only account thử DELETE ở lab | Denied theo SQL grant |
| T21 | Private endpoint không allowlist source IP | Connection fail, không mở 0.0.0.0/0 |
| T22 | TLS hostname không khớp | Reject connection, không tắt verify |
| T23 | MySQL JDBC URL đưa vào Hologres | Sai wire protocol/driver |
| T24 | DTS RDS nguồn không đáp ứng yêu cầu PK | Task/consistency risk |
| T25 | DTS schema sync không chuyển foreign keys | Không dựa target constraints để giữ OLTP invariants |
| T26 | DTS full load chạy giờ peak | Load RDS tăng; throttle/đổi lịch |
| T27 | DTS Running nhưng incremental lag lớn | Alert freshness và data_as_of |
| T28 | DataWorks job chạy mỗi giờ, SLO 15 giây | Không đạt thiết kế freshness |
| T29 | Kafka events out-of-order/duplicate | Watermark, dedup, idempotent sink |
| T30 | OSS có hàng triệu small files | Compaction/partition/catalog tuning |
| T31 | Query không có time filter trên fact lớn | Full scan, cần query guardrail |
| T32 | 500 viewers chạy report đồng thời | Đo queue/concurrency/cached result |
| T33 | 16 MPP workers, một worker 90% load | Skew/data distribution issue |
| T34 | Analytics outage nhưng RDS khỏe | Reporting degrade, checkout vẫn hoạt động |
| T35 | SQL 100 ms và CDC lag 10 phút | Không gọi số liệu realtime |
| T36 | GDPR/erasure ở nguồn không đến target | Privacy data quality fail |
| T37 | Restore warehouse nhưng chưa replay CDC | Dữ liệu cũ, chưa đạt RPO |
| T38 | BI canary target có SUM khác source | Chặn cutover, reconciliation |
| T39 | 30 Pods, mỗi analytics pool max 4 | 120 max JDBC connections chưa tính BI |
| T40 | Engine rẻ nhưng query SLO/freshness fail | Không chọn dù price/core thấp |

**Các ca failover, xóa dữ liệu, tải cao, kiểm quyền SQL chỉ thực hiện với lab được ủy quyền**, không trên production data hoặc shared cluster.

## 27. Case study lựa chọn nền tảng phân tích

Một công ty đào tạo có 1,5 triệu sinh viên, 80 triệu enrollments và 2 tỷ learning events. RDS MySQL lưu giao dịch 1,2 TiB; OSS lưu logs. Dashboard có 120 analysts/viewers, yêu cầu p95 truy vấn dưới 1 giây và data freshness dưới 60 giây; báo cáo tài chính theo năm chấp nhận batch 1–2 giờ.

| Phương án | Thiết kế | Lợi thế | Rủi ro cần kiểm |
|---|---|---|---|
| A | RDS read replica + BI SQL | Ít sản phẩm, dễ vận hành | Scan lớn/concurrency phá replica, lag |
| B | RDS → DTS → ADB MySQL Enterprise → BI | MySQL SQL, MPP/HA, gần nguồn | CDC, partition, freshness, TCO |
| C | RDS/Kafka → Flink → Hologres và MaxCompute | Real-time serving + historical warehouse | Nhiều components, schema, ops |
| D | OSS+MaxCompute → ClickHouse serving | Open data lake + OLAP columnar | Double storage, ingestion/cost, dialect |

### 27.1. Những gì học viên cần nộp

1. Phân loại report nào OLTP, report nào OLAP và xác định source of truth.
2. Ghi p95/p99 query latency, freshness, concurrency, dataset size, availability và data retention.
3. Shortlist hai kiến trúc, loại những phương án không phù hợp có lý do.
4. Chọn AnalyticDB MySQL **Enterprise/Basic** đúng mục tiêu HA và tình trạng mua mới năm 2026.
5. Thiết kế RDS → DTS full/incremental, tính full-load impact và binlog/foreign-key caveats.
6. Với clickstream, tạo Kafka/SLS → Flink/DataWorks → OLAP, có event dedup/late event strategy.
7. Vẽ schema fact/dimension, grain, SCD, distribution/partition.
8. Viết revenue/cohort/funnel SQL, tách executable lab khỏi conceptual SQL.
9. Đề xuất freshness budget từng hop và timestamp `data_as_of`.
10. Thiết kế VPC/TLS, SQL read-only, BI tenant permissions và privacy.
11. Lập benchmark same dataset/query mix/concurrency và đo TCO query.
12. Đánh giá RPO/RTO, backup, replay CDC và DR Region.
13. Lập canary/rollback route cho BI mà không chuyển OLTP writes.
14. Xây reconciliation alerts cho paid amount/unique users.
15. Thiết kế dashboard vận hành và budget guardrails.

### 27.2. Mẫu Architecture Decision Record

```text
Decision ID / Review date:
Source-of-truth database and engine versions:
Analytics product shortlist + editions:
Source rows, data size, growth rate:
BI report classes and SQL fingerprints:
p50/p95/p99 query SLO:
End-to-end freshness SLO and watermark:
Concurrent users/queries and max queue:
Distribution/partition design and retention:
Full/incremental load tool and limits:
Duplicate/late event policy:
Reconciliation checks and allowed divergence:
RAM / VPC / SQL grants / BI tenant policy:
HA/backup/RPO/RTO/replay plan:
Compute/storage/ingest/network/BI/log TCO:
POC results / blockers / scorecard:
Canary routing and rollback:
Owner and re-evaluation date:
```

## 28. Câu hỏi tự kiểm tra

1. **Mọi SELECT đều là OLAP?** Không, point lookup theo PK thường là OLTP.
2. **MPP là gì?** Chia dữ liệu/compute lên nhiều workers, coordinator merge kết quả.
3. **Columnar phù hợp khi nào?** Quét nhiều rows nhưng chỉ cần một số ít columns.
4. **Distribution key giống partition key?** Không, một cái phân phối workers, một cái pruning/lifecycle.
5. **p95 SQL 100 ms có bảo đảm data freshness 100 ms?** Không.
6. **ADB MySQL Edition mới năm 2026?** Enterprise multi-replica và Basic single-replica.
7. **Data Lakehouse Edition còn mở mua mới?** Không theo Getting Started chính thức.
8. **ADB PostgreSQL V4.3 có replicated table?** Không, tính năng có từ V6.0.
9. **Serverless ADB PG hỗ trợ mọi WITH storage model?** Không.
10. **ADB PostgreSQL giống RDS PostgreSQL?** Không; một bên MPP OLAP, một bên OLTP.
11. **Hologres được dùng cho gì?** Real-time analytics/interactive online serving.
12. **MaxCompute năm 2026 chỉ chạy offline?** Không; có near-real-time/MCQA acceleration.
13. **ClickHouse có mặc định tốt cho OLTP row updates?** Không, cần test mutation semantics.
14. **DataWorks là database query engine?** Không, chủ yếu integration/orchestration.
15. **DTS tự đồng bộ mọi foreign keys/DDL?** Không; có giới hạn theo nguồn/đích.
16. **Vì sao cần key để CDC?** Định danh rows/dedup/cập nhật chính xác.
17. **JOIN fact khác grain dễ sai gì?** Nhân rows dẫn tới COUNT/SUM sai.
18. **Cohort retention cần denominator?** Số người thuộc cohort ban đầu.
19. **Funnel COUNT(DISTINCT) đã đúng thứ tự sự kiện?** Chưa, phải xét event-time.
20. **RAM FullAccess tự cấp SQL SELECT?** Không.
21. **TenantId từ query parameter đã đủ xác thực?** Không.
22. **DTS Running và lag 8 phút thì dashboard realtime?** Không.
23. **Basic Edition thích hợp HA production?** Không nếu cần HA.
24. **ADB analytics thay được RDS thanh toán?** Không mặc định.
25. **Điều gì phải đo trong POC?** Correctness, freshness, p95/p99, concurrency và TCO.
26. **Query thiếu partition filter nên tăng nodes?** Không nên trước khi xem EXPLAIN.
27. **BI exports có thể lộ PII?** Có, cần masking/permissions/audit.
28. **Rollback báo cáo có nghĩa chuyển database writes?** Không.
29. **Restore warehouse xong đã đủ RTO?** Chưa, phải replay/validate/BI reconnect.
30. **Một engine thắng mọi bài toán analytics?** Không.

## 29. Sai lầm thường gặp và cách phòng tránh

- Dùng warehouse làm nguồn chính xác thanh toán chỉ vì SQL aggregate nhanh.
- Gắn nhãn “real-time” mà không đo commit-to-query visibility và watermark.
- Áp bảng giá/mode legacy của AnalyticDB cho instance mua mới năm 2026.
- So marketing QPS khi dataset, concurrency và SKU khác nhau.
- Quên dedup/idempotency, để doanh thu report tăng sai.
- Bỏ filter tenant vì warehouse “chỉ chạy trong VPC”.
- Dùng privileged database account cho BI/dashboard.
- Cho analysts chạy full scans không giới hạn và retries không ngân sách.
- Đổi distribution/partition production khi chưa có backfill/validation/rollback.
- Chạy DTS full load peak khiến OLTP chậm hoặc không khả dụng.
- Coi replica HA là backup cho logical deletion.
- Tính cost/core mà quên scanned bytes, BI refresh, DataWorks/Flink/SLS.
- Không đối soát nguồn/đích sau failed DDL/cascade events.
- Xóa RDS/log nguồn ngay sau canary khi vẫn có thể cần replay.
- Không có runbook phân biệt query latency và data freshness.

## 30. Tài liệu tham khảo chính thức (đối chiếu đến 29/11/2026)

1. [AnalyticDB for MySQL — Product overview](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/what-is-analyticdb-for-mysql): MPP, MySQL protocol, data sources.
2. [AnalyticDB MySQL — Editions (09/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/editions): Enterprise/Basic và editions legacy.
3. [AnalyticDB MySQL — Getting Started Enterprise/Basic](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/getting-started/getting-started-with-analyticdb-for-mysql): Data Lakehouse Edition không mở mua mới.
4. [AnalyticDB MySQL — Compute layer](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/compute-layer): reserved/elastic/serverless models.
5. [AnalyticDB MySQL — Supported data sources](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/supported-data-sources): RDS/OSS/Kafka/SLS, ingestion.
6. [AnalyticDB MySQL — Schema design](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/use-cases/schema-design): distribution and partition.
7. [AnalyticDB MySQL — JDBC](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/java): MySQL JDBC client và default port.
8. [AnalyticDB MySQL — Billing](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/billable-items-of-enterprise-edition): compute/storage/API items.
9. [AnalyticDB for PostgreSQL — Overview](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/product-overview/overview-product-overview): MPP/Serverless, SQL.
10. [ADB PostgreSQL — Execution engine](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/product-overview/execution-engine): vectorized/JIT.
11. [ADB PostgreSQL — Manage tables](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/developer-reference/manage-tables): CREATE TABLE.
12. [ADB PostgreSQL — Table distribution](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/developer-reference/define-table-distribution): hash/random/replicated.
13. [ADB PostgreSQL — Storage models](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/user-guide/storage-models): row/column/hybrid.
14. [DTS RDS MySQL → ADB MySQL (10/2026)](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-instance-to-an-analyticdb-for-mysql-cluster): full/incremental.
15. [DTS RDS MySQL → ADB MySQL V3](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-analyticdb-for-mysql-v3-0-cluster): binlog/foreign key/cascade constraints.
16. [DTS supported databases](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/): support matrix.
17. [DataWorks — Import RDS to ADB](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/use-dataworks-to-import-data-4): sync job.
18. [DataWorks — Import OSS to ADB](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/use-dataworks-to-import-data-5): data lake source.
19. [Hologres — What is Hologres?](https://www.alibabacloud.com/help/en/hologres/product-overview/what-is-hologres): real-time OLAP.
20. [Hologres — Scenarios](https://www.alibabacloud.com/help/en/hologres/product-overview/scenarios): dashboard/Flink/online serving.
21. [MaxCompute — Overview (10/2026)](https://www.alibabacloud.com/help/en/maxcompute/user-guide/what-is-maxcompute): serverless, near-real-time, MCQA.
22. [MaxCompute — Storage overview](https://www.alibabacloud.com/help/en/maxcompute/user-guide/storage-overview): tiers/columnar/data lifecycle.
23. [ApsaraDB for ClickHouse — Product overview](https://www.alibabacloud.com/help/en/clickhouse/product-overview/what-is-apsaradb-for-clickhouse): managed ClickHouse/editions.
24. [ClickHouse — Typical scenarios](https://www.alibabacloud.com/help/en/clickhouse/product-overview/typical-scenarios): wide-table BI/events.
25. [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing): tra giá theo Region/SKU, không thay đo bill thật.

**Ghi nhớ:** **AnalyticDB for MySQL** phù hợp SQL OLAP tương thích MySQL và ingestion đa nguồn; **AnalyticDB for PostgreSQL** mạnh về MPP theo hệ sinh thái PG/Greenplum; **Hologres** cho real-time interactive/online serving; **MaxCompute** cho warehouse quy mô lớn và cả incremental/near-real-time features mới; **ClickHouse** cho columnar event analytics. Chọn bằng **correctness, data freshness, query latency/concurrency, security, operational fit và TCO đo được**, không chỉ tên sản phẩm hay QPS quảng cáo.
