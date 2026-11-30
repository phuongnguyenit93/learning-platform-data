# Hologres cho phân tích tương tác trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong chương **Nền tảng dữ liệu và phân tích** của module **CLOUD_PROVIDERS_ALIBABA**, hệ thống ứng dụng có thể sử dụng ECS/ACK để chạy dịch vụ, ApsaraDB RDS/PolarDB/OceanBase làm nguồn giao dịch, OSS để giữ dữ liệu thô và MaxCompute để xử lý dữ liệu quy mô lớn. Khi bộ phận kinh doanh muốn lọc doanh thu theo giờ, khu vực, kênh bán và nhóm sản phẩm với phản hồi nhanh, chạy lại các batch SQL nhiều phút trên data warehouse có thể không phù hợp.

**Hologres** là dịch vụ **real-time data warehouse / interactive analytics** của Alibaba Cloud, tương thích nhiều phần của giao thức và cú pháp **PostgreSQL**, dùng để tiếp nhận dữ liệu cập nhật liên tục, phân tích SQL với độ trễ thấp và phục vụ nhiều truy vấn đồng thời. Nó tích hợp với **Realtime Compute for Apache Flink, MaxCompute, DataWorks, OSS/DLF và các công cụ BI**. Tuy nhiên, tính tương thích PostgreSQL không đồng nghĩa mọi extension và ngữ nghĩa giao dịch đều giống PostgreSQL thuần.

Bài **“Hologres cho phân tích tương tác”** hướng tới các năng lực:

1. Hiểu interactive analytics, dữ liệu mới đến liên tục và SLO của dashboard.
2. Biết vị trí Hologres giữa nguồn giao dịch, Flink streaming, MaxCompute batch, data lake và BI.
3. Chọn **column-oriented, row-oriented hoặc hybrid** theo truy vấn và chi phí.
4. Thiết kế bảng fact/dimension, primary key, **distribution key, clustering key, event-time/segment key, bitmap index** và partition.
5. Thực hành SQL PostgreSQL-compatible để lọc, group, join, top-N và point lookup.
6. Phân tích **targeted shard**, data skew, distributed shuffle và execution plan.
7. Phân biệt Flink CDC, batch ingestion, MaxCompute foreign tables và khả năng dữ liệu bị trễ/trùng.
8. Kết nối **JDBC/psql/Quick BI** từ ứng dụng và công cụ phân tích qua VPC.
9. Nhận diện điểm cực kỳ quan trọng: **Hologres không cung cấp rollback cho DML đã ghi theo cách PostgreSQL OLTP thường làm**.
10. Thiết kế truy vấn nhanh với EXPLAIN, Fixed Plan, materialized views/dynamic tables khi được hỗ trợ.
11. Ước tính CU, storage, ingestion load, concurrency, bảo mật và khả năng phục hồi.
12. Xây dựng sandbox lab, kế hoạch đo p95/p99, xử lý lỗi và checklist production.

**Phạm vi phiên bản:** Thời điểm biên soạn **29/11/2026**, tài liệu chính thức mô tả nhiều tính năng ở Hologres **V2.1+, V3.0+ và V3.1+**. Ví dụ DDL dùng dạng **WITH (property = 'value')** được tài liệu hỗ trợ từ **V2.1**; nếu instance cũ hơn phải dùng **CALL set_table_property** trong transaction tạo bảng. Các đoạn SQL, endpoint, số CU, latency và chi phí đều là ví dụ cho môi trường **sandbox**; kiểm tra version/SKU/region trước khi triển khai.

## 2. Phân tích tương tác là gì?

**Interactive analytics** là khả năng người dùng thay bộ lọc, sắp xếp, drill-down hoặc khám phá một lát cắt dữ liệu và nhận kết quả đủ nhanh để tương tác liên tục. Đây không chỉ là tổng hợp báo cáo một lần mỗi đêm.

Ví dụ dashboard thương mại điện tử:
- Chọn hôm nay so với hôm qua.
- Lọc merchant, tỉnh/thành, nhóm sản phẩm, trạng thái đơn.
- Từ doanh thu theo giờ drill-down xuống SKU.
- Thay biểu đồ tương tác trong thời gian ngắn.
- Có nhiều người dùng cùng mở báo cáo hoặc API dashboard.

### 2.1. Ba độ trễ khác nhau

Một dashboard “thời gian thực” cần xét ít nhất ba khái niệm:

| Độ trễ | Câu hỏi | Nguồn cần quan sát |
| --- | --- | --- |
| **Data freshness / ingest lag** | Sự kiện mới mất bao lâu để xuất hiện trong Hologres? | Source offset, Flink watermark/checkpoint, sink visibility |
| **Query latency** | Sau khi chạy SQL, máy chủ trả kết quả mất bao lâu? | Query execution p50/p95/p99 |
| **End-to-end dashboard latency** | Người dùng thay filter đến khi nhìn thấy biểu đồ mất bao lâu? | BI query queue, transfer, rendering và network |

Có thể có SQL trả trong 100 ms nhưng dữ liệu đã chậm 20 phút; hệ thống đó **không đáp ứng yêu cầu dữ liệu mới**. Ngược lại, stream cập nhật từng giây nhưng dashboard 10 giây mới render thì trải nghiệm tương tác vẫn kém.

### 2.2. Một bộ SLO minh họa

Cho một dashboard kinh doanh (không phải SLA Alibaba Cloud):

| Thành phần | Mục tiêu thiết kế giả định |
| --- | --- |
| 95% sự kiện được nhìn thấy sau khi phát sinh | Dưới 15 giây |
| API truy vấn drill-down p95 | Dưới 500 ms |
| Dashboard filter-to-render p95 | Dưới 2 giây |
| SQL error rate | Dưới 0,2% |
| Peak đồng thời | 200 phiên BI/API |
| Tính đúng đắn | Doanh thu không double-count, định nghĩa metric nhất quán |

**Không suy ra Hologres mặc định đạt tất cả mục tiêu trên.** Phải đo theo dataset, join patterns, concurrency, CU, network và BI client thực tế.

## 3. Hologres nằm ở đâu trong kiến trúc dữ liệu?

~~~mermaid
flowchart TD
    subgraph SOURCES["Nguồn dữ liệu"]
      RDS["RDS / PolarDB: giao dịch"]
      APP["ECS / ACK apps: sự kiện"]
      OSS["OSS: dữ liệu thô và file"]
    end
    RDS --> CDC["CDC / stream ingestion"]
    APP --> BUS["Message/Event stream"]
    CDC --> FLINK["Realtime Compute for Apache Flink"]
    BUS --> FLINK
    OSS --> BATCH["DataWorks / MaxCompute batch"]
    FLINK --> HOLO["Hologres internal tables"]
    BATCH --> HOLO
    BATCH -. "Foreign table / federated query" .-> HOLO
    HOLO --> BI["Quick BI / Grafana / Tableau"]
    HOLO --> API["Interactive API qua JDBC"]
    API --> WEB["Dashboard / app"]
~~~

Trong thiết kế này:
- **Nguồn giao dịch** chịu trách nhiệm tính đúng đắn của giao dịch nghiệp vụ.
- **CDC / Flink** lọc, chuẩn hóa và cập nhật các bảng phục vụ phân tích.
- **MaxCompute** xử lý dữ liệu lớn, lịch sử, batch ETL, feature pipelines.
- **Hologres** cung cấp các internal tables có thể truy vấn tương tác; có thể liên kết dữ liệu MaxCompute/OSS khi tính năng hỗ trợ.
- **BI/API** thực hiện các câu SELECT có kiểm soát, theo quyền truy cập.

### 3.1. Đừng biến Hologres thành payment database mặc định

Hologres hỗ trợ các truy vấn point lookup và cập nhật dữ liệu, nhưng **nó không thay thế trực tiếp PostgreSQL OLTP có giao dịch rollback chuẩn**. Nếu nghiệp vụ chuyển tiền cần một transaction gồm nhiều câu INSERT/UPDATE/DELETE có thể hủy toàn bộ khi lỗi, phải chọn database giao dịch thích hợp và đẩy bản sao/mô hình phân tích sang Hologres.

### 3.2. Mô hình luồng và mô hình đích

Dữ liệu trên source không nhất thiết tương ứng một-một với bảng Hologres:
- OLTP orders và payments có thể tạo fact events.
- Flink chuẩn hóa, enrich và gộp theo window.
- Hologres có bảng fact raw chi tiết, dimension lookup và bảng aggregate.
- Quick BI chỉ đọc những view/tables đã review và cấp quyền.

Bằng cách tách **operational schema** và **analytical serving schema**, đội ứng dụng có thể thay hệ thống giao dịch mà không buộc mọi BI SQL phụ thuộc trực tiếp vào schema nguồn.

## 4. So sánh Hologres với các lựa chọn khác

| Công cụ | Vai trò nổi bật | Khi phù hợp | Điều không nên nhầm |
| --- | --- | --- | --- |
| **Hologres** | Interactive SQL analytics, real-time serving, hybrid row/column | BI nhiều chiều, dữ liệu mới, query concurrency | Không mặc định hỗ trợ PostgreSQL OLTP rollback |
| **MaxCompute** | Batch/large-scale SQL processing và warehouse | ETL nặng, lịch sử lớn, scans theo lô | Không đặt mọi dashboard high-QPS trực tiếp vào batch engine |
| **Flink** | Stateful streaming, CDC processing, window aggregation | Chuyển đổi và tính toán stream liên tục | Không phải kho SQL serving cuối mặc định |
| **OSS + DLF/data lake** | Lưu file/thô, quản trị lake metadata | Chi phí lưu trữ, open formats, historical datasets | Không thay hoàn toàn cơ chế low-latency serving |
| **RDS/PolarDB/OceanBase** | Giao dịch và tính nhất quán database nghiệp vụ | CRUD/ACID transactional source of truth | OLAP joins/scans có thể làm ảnh hưởng OLTP |
| **Tair/Redis** | Cache key-value/in-memory | Hot keys/session/rate limiting | Không thay hệ thống aggregate SQL phức tạp |
| **OpenSearch/Elasticsearch** | Search/index/document exploration | Full-text/search relevance | Không mặc định là OLAP warehouse với SQL semantics tương đương |
| **Quick BI** | Trình bày, lọc, chia sẻ dashboard | Người dùng tự phân tích | BI không làm source data sạch hoặc SQL đúng tự động |

**Quy tắc:** Một nền tảng dữ liệu thường gồm nhiều lớp; không cần ép một sản phẩm xử lý mọi kiểu workload. Hologres đặc biệt hữu ích ở lớp **serving SQL tương tác**, nơi truy vấn cần vừa nhanh vừa linh hoạt.

## 5. Đặc điểm kiến trúc Hologres cần hiểu

Hologres là dịch vụ cloud-native với **compute và storage quản lý riêng ở cấp dịch vụ**, sử dụng các thành phần phân tán cho SQL processing và dữ liệu. Người học thường thao tác qua **instance, database, schema, table và SQL endpoint**.

~~~mermaid
flowchart TD
    BI["Quick BI / psql / JDBC"] --> FE["SQL frontend / planner - PostgreSQL protocol"]
    FE --> QE["Hologres distributed query engine"]
    QE --> S1["Shard/compute workers A"]
    QE --> S2["Shard/compute workers B"]
    QE --> S3["Shard/compute workers C"]
    S1 --> STORE["Managed storage row / column"]
    S2 --> STORE
    S3 --> STORE
    EXT["MaxCompute / lake external data"] -. "Foreign read theo quyền/capability" .-> QE
~~~

Sơ đồ **khái niệm**, không phải sơ đồ đầy đủ của FE/QE/storage physical architecture. Không suy từ hình vẽ rằng mỗi instance có đúng ba shards hay ba computing nodes.

### 5.1. Instance, database và schema

- **Instance** gắn tài nguyên compute, storage billing, network và quyền quản trị.
- **Database** chứa schemas, tables, views và các quyền SQL phù hợp.
- **Schema** tổ chức nhiều nhóm bảng như raw, dimension, marts.
- **Internal table** lưu dữ liệu do Hologres quản lý.
- **Foreign table / external database** cho phép truy vấn data source ngoài mà không nhất thiết nhập toàn bộ vào internal storage.
- **HoloWeb** hỗ trợ SQL development và query diagnostics theo quyền.
- **Quick BI** kết nối vào data warehouse để trình bày dữ liệu.

### 5.2. Interactive không có nghĩa mỗi câu SQL là O(1)

Một câu SQL có thể quét hàng tỷ rows, join sai khóa hoặc đụng dữ liệu cold/lake; Hologres không thể trả 20 ms trong mọi trường hợp. Tối ưu dựa vào **storage orientation, shard distribution, filter pruning, indexes, SQL plan, preaggregation và đủ CU**.

## 6. Ba chế độ lưu trữ: row, column, hybrid

Theo tài liệu Hologres cập nhật **26/03/2026**, bảng có ba lựa chọn **row-oriented**, **column-oriented** và **row-column hybrid**. Mặc định là **column-oriented**.

| Thuộc tính | Column | Row | Hybrid |
| --- | --- | --- | --- |
| Giá trị orientation | 'column' | 'row' | 'row,column' |
| Thích hợp | Scan/aggregate/join OLAP | Primary-key point lookup high QPS | Cùng bảng vừa point lookup vừa OLAP |
| Cách sắp dữ liệu | Theo cột | Theo bản ghi | Giữ hai dạng |
| Lợi thế | Chỉ đọc cột cần, nén tốt | Lấy cả row theo PK nhanh | Cân bằng hai kiểu truy vấn |
| Chi phí lưu trữ | Thường hiệu quả | Tối ưu key-value | **Cao hơn** vì hai bản biểu diễn |
| Chi phí ghi | Phụ thuộc indexes | Phù hợp nhiều updates/PK | Ghi/cập nhật nhiều cấu trúc |
| Thay sau khi tạo? | Cần recreate/migrate table theo docs | Tương tự | Tương tự |

### 6.1. Column-oriented: warehouse fact table

Ví dụ:
- 200 triệu order lines.
- Dashboard chỉ đọc **region, category, amount_minor, created_at**.
- Bảng gốc có 40 cột.

Column store không phải đọc mọi cột nếu query chỉ dùng bốn cột, giúp giảm I/O. Cơ chế nén/index và execution plan làm tổng chi phí thấp hơn trong nhiều OLAP workloads.

### 6.2. Row-oriented: dimension lookup

Ví dụ:
- Tra thông tin merchant theo merchant_id.
- 100.000 lookups/s trong phép enrich/serving (đây chỉ là tình huống giả định, không phải benchmark).
- Lấy name, tier, segment, timezone của một merchant.

Row store với primary/distribution/clustering key phù hợp có thể route tới đúng shard rồi đọc một row. Nó không phù hợp bằng column store cho mọi GROUP BY toàn bảng.

### 6.3. Hybrid: hai kiểu truy vấn cùng quan trọng

Bảng shipment có thể phải:
- Lookup status từng orderId cực nhanh.
- Aggregate shipment delays theo region/time window.

Hybrid giữ row + column representations và tự chọn đường truy vấn phù hợp; đổi lại có **storage/write overhead**. Đừng chọn hybrid cho toàn bộ data warehouse chỉ vì “có cả hai”.

### 6.4. Ví dụ DDL Hologres V2.1+

~~~sql
-- Sandbox đã có schema public và quyền CREATE.
CREATE TABLE public.dim_merchant (
    merchant_id BIGINT NOT NULL PRIMARY KEY,
    merchant_name TEXT NOT NULL,
    merchant_tier TEXT,
    region_code TEXT,
    updated_at TIMESTAMPTZ
) WITH (
    orientation = 'row',
    distribution_key = 'merchant_id'
);

CREATE TABLE public.fact_order_line (
    order_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    merchant_id BIGINT NOT NULL,
    category_id INT,
    event_time TIMESTAMPTZ NOT NULL,
    amount_minor BIGINT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (order_id, line_no)
) WITH (
    orientation = 'column',
    distribution_key = 'order_id',
    clustering_key = 'merchant_id',
    event_time_column = 'event_time',
    bitmap_columns = 'status'
);
~~~

Các giá trị property cần xác minh trên **Hologres version thực**. Chọn **order_id** làm distribution key giúp các dòng của cùng order ở cùng shard và đồng nhất với primary-key prefix theo DDL; nếu truy vấn thực tế chủ yếu group/join theo merchant_id, có thể chọn schema/distribution khác để tránh shuffle. Không khẳng định DDL này là tối ưu cho mọi workload.

### 6.5. Compatibility trước V2.1

Hologres phiên bản trước V2.1 thường cấu hình properties bằng **CALL set_table_property** trong cùng transaction CREATE TABLE:

~~~sql
BEGIN;
CREATE TABLE public.dim_simple (
    id BIGINT NOT NULL PRIMARY KEY,
    label TEXT
);
CALL set_table_property('public.dim_simple', 'orientation', 'row');
COMMIT;
~~~

**Đây là transaction DDL**, không phải minh họa rằng mọi transaction DML trong Hologres đều rollback được. Không trộn INSERT/UPDATE/DELETE với DDL trong transaction như PostgreSQL thường dùng.

## 7. Những thuộc tính quyết định tốc độ truy vấn

Hologres không chỉ dựa vào việc “đã có index”. Một số **table properties phải chọn khi tạo bảng** và thay đổi sau này có thể đòi tạo bảng mới/migrate dữ liệu.

| Thuộc tính | Vai trò | Pattern phù hợp |
| --- | --- | --- |
| **primary key** | Định danh row cho update/upsert và lookup | Event ID, order ID, merchant ID |
| **distribution_key** | Quyết định shard placement; cùng key cùng shard | Local GROUP BY/JOIN và point lookup |
| **clustering_key** | Sắp xếp dữ liệu trong storage shard/file | Equality/range scans |
| **event_time_column / segment key** | Bố trí dữ liệu vào segments theo thời gian | Time-window filtering và time-correlated writes |
| **bitmap_columns** | Index giá trị của các cột phù hợp | Low-/medium-cardinality filters |
| **dictionary_encoding_columns** | Mã hóa dictionary/compress columnar data | TEXT có nhiều giá trị lặp |
| **orientation** | Chọn row/column/hybrid | Phụ thuộc query mix |
| **partitioning** | Bỏ qua các partitions không liên quan | Time-based retention, large fact tables |
| **TTL / storage tier** | Retention và hot/cold lifecycle | Cost và dữ liệu lịch sử |

### 7.1. Distribution key

Nếu hai bảng lớn thường JOIN theo **merchant_id**, chọn cùng distribution key có thể giảm distributed shuffle vì cùng key value được đặt cùng shard **khi điều kiện table group/shard layout/collocation phù hợp**. Một key quá lệch, chẳng hạn merchant VIP có 60% đơn, tạo **hot shard**.

~~~sql
-- Ví dụ đọc dữ liệu; business predicate là merchant_id.
SELECT m.merchant_tier,
       COUNT(*) AS line_count,
       SUM(f.amount_minor) AS total_minor
FROM public.fact_order_line f
JOIN public.dim_merchant m
  ON f.merchant_id = m.merchant_id
WHERE f.event_time >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
GROUP BY m.merchant_tier;
~~~

Nếu fact phân phối theo order_id còn dimension theo merchant_id, JOIN có thể cần data exchange. Nhiều câu JOIN trên cùng dimension đôi khi đáng để chọn merchant_id làm distribution key ở fact, nhưng phải cân nhắc skew và primary key constraints. Đừng chỉ đổi một property mà bỏ qua query workload khác.

### 7.2. Clustering key

Clustering key giúp lọc dữ liệu theo khóa phù hợp nhanh hơn. Với bảng fact, nếu phần lớn truy vấn lọc merchant_id, key đó có thể hỗ trợ; nhưng nếu phần lớn lọc category/time, cần đánh giá thay đổi. Row store dùng PK làm clustering key thường tối ưu hơn cho nhiều writes; đặt clustering khác PK có thể tăng số lần index lookup.

### 7.3. Event-time / segment key

Nếu sự kiện thường đến theo thời gian, **event_time_column** phù hợp có thể hạn chế file scans cho các truy vấn theo ngày/giờ. Nhưng sự kiện late/out-of-order quá nhiều hoặc key không liên quan thời gian ghi có thể tăng write amplification. **Event time** trong Flink và **ingest time** tại sink có thể khác nhau; cần giữ cả hai nếu business freshness/late events quan trọng.

### 7.4. Bitmap index và dictionary encoding

Bitmap phù hợp filter giá trị có cardinality tương đối thấp như status, category hoặc region. Với một cột UUID rất nhiều giá trị khác nhau, xây bitmap có thể làm tăng storage và overhead mà ít ích lợi. Dictionary encoding thường hiệu quả khi TEXT có nhiều chuỗi lặp. Hãy đo compression ratio, write throughput và p95 thực tế.

### 7.5. Bảng tạo sai properties khó sửa trực tiếp

Một số properties như orientation, distribution/clustering strategy gắn với physical organization và **không thay bằng ALTER đơn giản**. Trước khi áp dụng lên bảng production:
1. Tạo bảng mới với cấu hình đúng.
2. Backfill từ source/foreign/internal table.
3. Dual-write/CDC nếu cần.
4. So counts/aggregates/checksums và query plans.
5. Cutover views/BI datasource sau gate.
6. Giữ rollback path và dọn bảng cũ theo retention.

## 8. Thiết kế fact và dimension cho dashboard

Xét các nguồn:
- **orders:** order_id, merchant_id, placed_at, order_status.
- **order_items:** order_id, line_no, sku_id, quantity, price_minor.
- **merchants:** merchant_id, region, merchant_tier.
- **payments:** order_id, paid_at, amount_minor, status.

Một dashboard cần:
- Doanh thu **đã thanh toán** theo ngày/merchant/region.
- Số đơn hoàn thành.
- Average order value.
- Top SKUs và tỷ lệ hoàn hàng.

### 8.1. Grain quan trọng hơn SQL đẹp

**Grain** là ý nghĩa của **một dòng** trong fact table. Chọn:
- Một dòng cho mỗi order.
- Một dòng cho mỗi order line.
- Một dòng cho mỗi payment event.
- Một dòng cho mỗi aggregate merchant×hour.

Nếu join fact order lines trực tiếp với multiple payment records và refunds, SUM amount có thể **bị nhân bản**. Trước khi thiết kế query Hologres phải chuẩn hóa grain và chống double counting.

### 8.2. Mẫu lược đồ

~~~mermaid
flowchart LR
    MER["dim_merchant: 1 row / merchant"] -->|"merchant_id"| LINE["fact_order_line: 1 row / order line"]
    ORDER["fact_order: 1 row / order"] -->|"order_id"| LINE
    ORDER -->|"order_id"| PAY["fact_payment_event: 1 row / payment event"]
    LINE --> MART["mart_sales_hourly"]
    MER --> MART
~~~

Nếu một payment có nhiều attempts/captures/refunds, không nên lấy một row payment event bất kỳ để coi là doanh thu cuối. Tốt hơn tạo một **payment status canonical** hoặc aggregate theo quy tắc nghiệp vụ trước khi phục vụ dashboard.

### 8.3. Primary key và upsert từ CDC

Fact có thể giữ primary key nguồn **(order_id, line_no)** để cho phép sửa trạng thái/giá tiền qua upsert. Nhưng khi có hai nguồn cùng update row, phải xác định:
- Event ordering và latest version timestamp.
- Delete/tombstone semantics.
- Retry có idempotent không?
- Out-of-order events có làm bản ghi cũ ghi đè bản mới?
- Cột nào là current state và cột nào là audit history?

Không coi một upsert syntax là đủ để giải quyết mọi vấn đề event ordering.

## 9. Viết SQL phân tích tương tác

Ví dụ bảng **fact_order_line** có amount_minor ở đơn vị nhỏ nhất của tiền, không dùng FLOAT cho số tiền. Các query bên dưới minh họa ý tưởng OLAP trên Hologres.

### 9.1. Tổng doanh thu theo ngày và nhóm

~~~sql
SELECT date_trunc('day', event_time) AS order_day,
       category_id,
       SUM(amount_minor) AS revenue_minor,
       COUNT(*) AS line_items
FROM public.fact_order_line
WHERE status = 'PAID'
  AND event_time >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND event_time <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY 1, 2
ORDER BY 1, 2;
~~~

Hãy xác nhận **PAID ở dòng order line** có đúng nghĩa doanh thu đã thanh toán không. Một payment có thể hoàn/partially paid, vì vậy metric thực nên dựa vào grain và business model đã chấp thuận.

### 9.2. Top merchants theo revenue

~~~sql
SELECT merchant_id,
       SUM(amount_minor) AS gross_revenue_minor
FROM public.fact_order_line
WHERE status = 'PAID'
  AND event_time >= now() - INTERVAL '7 days'
GROUP BY merchant_id
ORDER BY gross_revenue_minor DESC
LIMIT 20;
~~~

### 9.3. Drill-down theo merchant và giờ

~~~sql
SELECT date_trunc('hour', event_time) AS hour_bucket,
       COUNT(DISTINCT order_id) AS orders_seen,
       SUM(amount_minor) AS revenue_minor
FROM public.fact_order_line
WHERE merchant_id = 90123
  AND status = 'PAID'
  AND event_time >= TIMESTAMPTZ '2026-11-20 00:00:00+00'
GROUP BY 1
ORDER BY 1;
~~~

COUNT DISTINCT và large GROUP BY có thể tiêu tốn memory/shuffle; không hứa mọi query trả dưới 100 ms ở dataset nhiều tỷ dòng. Cân nhắc preaggregation hoặc dynamic tables nếu dashboard gửi câu này hàng nghìn lần/giây.

### 9.4. Tránh SELECT * cho dashboard

Một dashboard thường chỉ cần vài trường. SELECT * trên bảng rộng có thể tăng:
- Bytes đọc và transfer.
- CPU serialization và network.
- Số cột kéo vào BI memory.
- Rủi ro lộ dữ liệu không cần xem.

Nên SELECT đúng các field đã định nghĩa trong semantic model.

## 10. Query locality và data skew

Phân tán dữ liệu cho phép song song, nhưng nếu distribution key lệch tải:
- Một worker/shard bận 100%, các shard khác nhàn.
- Join phải shuffle dữ liệu lớn.
- p99 tăng dù CPU toàn instance trung bình thấp.
- Một dimension nhỏ bị broadcast lặp lại không tối ưu.
- Update nhiều rows cùng key gây hot-shard contention.

### 10.1. Ví dụ key phân phối

| Distribution key | Lợi thế | Rủi ro |
| --- | --- | --- |
| order_id | Trải đều nếu ID đa dạng | JOIN theo merchant_id có thể shuffle |
| merchant_id | Group/JOIN merchant locality | Merchant VIP hot |
| region | Query region có thể cục bộ | Cardinality rất thấp, skew |
| tenant_id + order_id | Cân nhắc tenant-scoped operations | Quy tắc key, collocation/optimizer cần đo |
| event_time | Giúp một số window patterns | Monotonic writes tạo hotspots nếu dùng không đúng |

### 10.2. Hình minh họa độ lệch

Giả sử 4 shards có lần lượt **10%, 12%, 18%, 60%** lưu lượng ghi. Một phép tính chỉ để nhìn skew:

\[
SkewRatio = \frac{\text{max shard load}}{\text{average shard load}}
=\frac{60}{(10+12+18+60)/4}=2,4
\]

Dù tổng compute còn headroom, một shard chịu 60% writes có thể trở thành bottleneck. Không giải quyết bằng cách tăng kích thước cluster mà không xem lại distribution key và keys hot.

### 10.3. Tối ưu local joins

Khi hai bảng lớn thường join theo **merchant_id**, muốn giảm cross-shard data exchange cần xem:
1. Key distribution của hai bảng.
2. Cùng table group/shard topology và có thực sự collocated không.
3. Join predicate có chứa khóa đó không.
4. Số lượng rows/bytes sau filter.
5. Query plan có exchange/broadcast/shuffle hay không.

Đặt tên cột giống nhau không tự bảo đảm physical collocation; phải quan sát plan.

## 11. Point lookup và online serving

Hologres cũng hỗ trợ high-QPS point queries bằng **row store** và kế hoạch thực thi tối ưu. Một bảng mapping ID nhỏ:

~~~sql
CREATE TABLE public.dim_identity_map (
    external_id TEXT NOT NULL PRIMARY KEY,
    internal_user_id BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
) WITH (
    orientation = 'row',
    distribution_key = 'external_id'
);

SELECT internal_user_id
FROM public.dim_identity_map
WHERE external_id = 'user-sandbox-01';
~~~

Row-oriented table có PK để route/index theo đúng key. Khi dùng Spring Boot/ACK làm interactive API:
- Giữ connection pool hợp lý và reuse JDBC connections.
- Dùng parameterized SQL.
- Không dùng Hologres làm kho session/token nhạy cảm chỉ vì point queries nhanh.
- Đo p95 **bao gồm network/application layer**, không chỉ server-side SQL.
- Dữ liệu Hologres có thể đến từ Flink/CDC chậm vài giây, không đảm bảo read-your-write của DB nguồn.

### 11.1. Ưu tiên thiết kế read model thay vì truy vấn OLTP schema tùy ý

Một BI widget chỉ cần **merchant_id, hour, revenue** có thể dùng bảng aggregate. Một client dùng Hologres trực tiếp hỏi 20 joins động sẽ khó kiểm soát SLO hơn. Tạo semantic marts/views chuẩn và giới hạn query concurrency để tránh dashboard của một team làm ảnh hưởng toàn instance.

## 12. Ghi và cập nhật dữ liệu: hiểu UPSERT và semantics

Hologres hỗ trợ INSERT và **INSERT ... ON CONFLICT** dựa trên primary key, phù hợp việc đồng bộ bản ghi từ stream hoặc phục vụ điểm đọc. Ví dụ:

~~~sql
INSERT INTO public.dim_identity_map (
    external_id, internal_user_id, updated_at
) VALUES (
    'user-sandbox-01', 90001, TIMESTAMPTZ '2026-11-29 00:00:00+00'
)
ON CONFLICT (external_id)
DO UPDATE SET
    internal_user_id = EXCLUDED.internal_user_id,
    updated_at = EXCLUDED.updated_at;
~~~

### 12.1. Ba chế độ conflict handling

| Chế độ | Hành vi | Rủi ro |
| --- | --- | --- |
| **DO NOTHING** | Giữ row cũ khi PK trùng | Update mới có thể bị bỏ qua |
| **DO UPDATE** | Chỉ update fields chọn | Event cũ đến muộn có thể ghi đè mới |
| **Replace all fields** theo connector/policy | Thay nhiều fields, có thể đặt thiếu thành NULL | Dễ làm mất dữ liệu không gửi trong event |

Không áp dụng một write conflict policy cho mọi dataset; event fact append-only và dimension current-state thường cần chính sách khác nhau.

### 12.2. Khi dữ liệu đến sai thứ tự

Ví dụ:
- Lúc 12:01 đến event status DELIVERED version 12.
- Lúc 12:02 replay event cũ status SHIPPED version 11.
- UPSERT last-arrival-wins có thể làm trạng thái **thoái lui**.

Muốn chống, mang **source version / sequence number / event timestamp** và dùng điều kiện cập nhật hoặc dedup trong Flink theo semantics được hỗ trợ. Không đồng nhất *ingest timestamp* với *business event version*.

### 12.3. Hologres không phải PostgreSQL OLTP transaction engine

Theo **Hologres JDBC documentation** (cập nhật tháng 8/2026):
- Tránh trộn **DDL và write DML** trong cùng transaction.
- **Ghi DML không thể rollback** như nhiều người mong đợi từ PostgreSQL.
- DML đã thực thi có hiệu lực ngay và có thể được connection khác nhìn thấy trước commit.
- JDBC sample khuyến nghị **autoCommit=true**.
- **Connection.rollback() hoặc SQL ROLLBACK không đảo một INSERT/UPDATE/DELETE đã chạy**.

**Hệ quả quan trọng:** Không triển khai nghiệp vụ cần atomic multi-statement rollback trên Hologres bằng cách sao chép nguyên đoạn Spring @Transactional dành cho PostgreSQL RDS. Hãy giữ transaction nguồn ở OLTP DB, rồi làm dữ liệu phân tích **idempotent, versioned và reconcilable** khi đồng bộ.

### 12.4. Ví dụ sai và cách thay

Không đúng giả định:

~~~text
BEGIN;
INSERT fact A;
UPDATE balance B;
ROLLBACK;  -- KHÔNG giả định A/B được hoàn tác trên Hologres
~~~

Thay vào đó:
1. Commit giao dịch nghiệp vụ trên database OLTP có ngữ nghĩa phù hợp.
2. Phát CDC/outbox với business transaction ID.
3. Flink chuyển đổi và sink vào Hologres theo PK/version.
4. Dedup/reconcile và tạo bảng phục vụ BI.
5. Nếu sink sai, sửa qua compensation/backfill hoặc rebuild derived data có kiểm chứng.

## 13. Kết nối dòng dữ liệu thời gian thực qua Flink

Một pipeline phổ biến:

~~~mermaid
flowchart LR
    SRC["RDS / PolarDB CDC"] --> FLINK["Flink stream / CDC transform"]
    EVENTS["Application events / message stream"] --> FLINK
    FLINK --> STATE["Checkpoint, dedup, enrich"]
    STATE --> SINK["Hologres sink connector"]
    SINK --> TABLE["Fact / dimension / aggregate tables"]
    TABLE --> BI["Quick BI / interactive API"]
~~~

Theo tài liệu Realtime Compute for Apache Flink cập nhật 09/2026, Hologres connector hỗ trợ các vai trò **source, dimension, sink**, batch/stream, một số cơ chế CDC/binlog và partial updates. Tính năng cụ thể phụ thuộc **Flink runtime/VVR, connector version và Hologres version**.

### 13.1. CDC khác việc gửi SQL thô sang warehouse

1. Chụp snapshot dữ liệu nguồn khi cần.
2. Đọc incremental changes qua CDC/binlog.
3. Chuẩn hóa dữ liệu, timezone, kiểu số và schema.
4. Gắn business ID, source transaction sequence và version.
5. Dedup, kiểm tra thứ tự thay đổi, xử lý event đến muộn.
6. Ghi Hologres qua append hoặc primary-key upsert phù hợp.
7. Theo dõi source lag, checkpoints, sink retries và data freshness.

### 13.2. Chọn sink đúng mục tiêu

| Data stream | Bảng Hologres | Cách ghi |
| --- | --- | --- |
| Merchant master records | Row-oriented dimension có PK | UPSERT theo merchant_id |
| Latest order state | Column/hybrid có PK | UPSERT, giữ source_version |
| Order event history | Column append-only | Chống duplicate event ID |
| Hourly sales | Serving aggregate | Flink window/refresh process |
| Enrichment dimension | Row store | High-QPS point lookup |

~~~sql
-- PSEUDO FLINK SQL MÔ TẢ TRANSFORM, KHÔNG PHẢI JOB CHẠY NGAY.
-- Job thật cần CREATE TABLE source/sink với connector options,
-- credentials, types, PK, checkpoint, parallelism và error handling.
INSERT INTO hologres_order_current
SELECT order_id, merchant_id, event_time,
       status, amount_minor, source_version
FROM normalized_order_changes;
~~~

### 13.3. Exactly-once và out-of-order không tự được giải quyết

Nếu source version 12 ghi DELIVERED rồi event version 11 được replay báo SHIPPED, UPSERT last-arrival-wins có thể làm dữ liệu thụt lùi. Phải dùng **source version/sequence**, Flink state/dedup hoặc conditional update được engine hỗ trợ.

Dù connector cung cấp một delivery guarantee nào đó:
- Source có thể phát duplicate business events.
- Flink restart có thể replay.
- Nhiều bảng Hologres không trở thành một OLTP transaction rollback.
- Sink policy Ignore/Update/Replace mang semantics khác nhau.

**Tính đúng đắn cần kiểm chứng bằng idempotency, business invariants và reconciliation**, không chỉ bằng chữ exactly-once trên dashboard.

### 13.4. Giới hạn runtime

Connector docs 2026 nêu các giới hạn theo VVR, kiểu timestamp (đặc biệt TIMESTAMPTZ cho một số luồng real-time), binlog consumption và foreign tables. Trước khi copy cấu hình:
- Kiểm tra chính xác runtime, Hologres version và connector version.
- Tính parallelism theo shards và throughput.
- Kiểm tra source/sink lag và retries.
- Không hard-code AccessKey trong Flink SQL/logs.

## 14. Tích hợp MaxCompute cho dữ liệu lịch sử

MaxCompute phù hợp batch ETL và historical warehouse; Hologres internal tables thích hợp phục vụ tương tác. Không nhất thiết nhập mọi dữ liệu MaxCompute vào Hologres.

| Phương án | Khi nên dùng | Điểm phải cân nhắc |
| --- | --- | --- |
| Import subset vào internal table | BI thường truy vấn, cần latency thấp | Thêm storage và đồng bộ |
| Foreign table đọc MaxCompute | Historical ad hoc và dữ liệu ít được xem | External scan, network và quyền nguồn |
| External database V3.0+ | Federated queries / metadata chung | Version, DLF/MaxCompute permissions |
| Preaggregate trước khi nhập | Widget dashboard đọc lặp | Tốn compute khi tạo và quản lý refresh |

### 14.1. Foreign table tới MaxCompute

~~~sql
-- Mẫu cần thay project/table bằng tài nguyên sandbox thật và cấp quyền.
CREATE FOREIGN TABLE public.ext_mc_orders (
    order_id BIGINT,
    merchant_id BIGINT,
    dt TEXT,
    amount_minor BIGINT
)
SERVER odps_server
OPTIONS (
    project_name 'sandbox_mc_project',
    table_name 'historical_orders'
);

SELECT merchant_id, SUM(amount_minor) AS total_minor
FROM public.ext_mc_orders
WHERE dt BETWEEN '20261101' AND '20261107'
GROUP BY merchant_id;
~~~

Theo tài liệu Hologres, foreign server **odps_server** được cấu hình sẵn cho MaxCompute. Không tự giả định query này đọc được nếu chưa cấp MaxCompute project privileges, type mapping và network phù hợp.

### 14.2. Import và backfill an toàn

1. Tạo batch snapshot ở MaxCompute/DataWorks.
2. Dùng staging/versioned table trong Hologres.
3. Import tập dữ liệu cần thiết.
4. So counts, totals, keys và schema.
5. Chỉ chuyển BI/view sang bảng mới sau data quality gate.
6. Giữ rollback path và xử lý bảng cũ theo retention.

Vì Hologres có giới hạn rollback DML, tránh xóa bảng đang phục vụ trước khi xác minh staging.

## 15. External databases, DLF và OSS lake

Từ **Hologres V3.0**, external databases cho phép truy vấn MaxCompute/DLF sources, có thể tham chiếu bảng dạng **external_db.external_schema.external_table** mà không copy data vào internal Hologres storage.

~~~mermaid
flowchart LR
    Q["SQL / dashboard"] --> H["Hologres query engine"]
    H --> INT["Hot Hologres internal tables"]
    H --> EXT["External database metadata"]
    EXT --> MC["MaxCompute"]
    EXT --> DLF["Data Lake Formation"]
    DLF --> OSS["OSS lake files theo format được hỗ trợ"]
~~~

Điều cần hiểu:
- Dữ liệu vẫn nằm ở source; Hologres lưu/đọc metadata theo tính năng.
- Query cost/latency phụ thuộc nguồn và plan pushdown.
- Quyền truy cập nằm ở **source project/catalog** cộng danh tính được Hologres chuyển tiếp.
- Một người được SELECT internal Hologres table **không tự có** quyền xem toàn bộ MaxCompute/OSS.
- Với query lặp high-QPS, nhập subset vào internal table thường phù hợp hơn.

## 16. DataWorks và các tầng dữ liệu

Một cách tổ chức schemas/bảng:

| Tầng | Tên ví dụ | Mục đích |
| --- | --- | --- |
| ODS | ods_order_changes | Dữ liệu gần nguồn và metadata |
| DWD | dwd_order_current | Trạng thái hiện tại chuẩn hóa |
| DWS | dws_merchant_hourly | Aggregate theo merchant×hour |
| ADS | ads_sales_dashboard | Bảng phục vụ BI/API |

Đây là **quy ước kiến trúc**, không phải yêu cầu cứng của Hologres. Mỗi bảng cần owner, grain, PK, source, retention, schema version và kiểm tra chất lượng.

### 16.1. Backfill không được ghi đè dữ liệu mới

Nếu Flink sink đang ghi order version 12, một job batch nạp lại version 8 không được làm trạng thái thụt lùi. Cần đối chiếu source version, chọn upsert đúng policy và staging, không dựa vào thời điểm job chạy để quyết định dữ liệu nào mới hơn.

## 17. Quick BI và dashboard tương tác

Hologres có kết nối PostgreSQL/JDBC/ODBC và được hỗ trợ bởi **Quick BI, Tableau, Superset, Grafana, Metabase** cùng các công cụ khác theo phiên bản. Quick BI native Hologres connector có điều kiện edition và network.

### 17.1. Quy trình cấu hình

1. Xác minh Hologres instance, region, database, schema, VPC endpoint/port.
2. Cấp danh tính BI chỉ có SELECT trên các serving tables/views đã review.
3. Thêm datasource Hologres hoặc PostgreSQL trong Quick BI theo edition được hỗ trợ.
4. Cấu hình network, authentication và TLS đúng môi trường.
5. Test connection và sample SQL.
6. Tạo semantic dataset với định nghĩa metrics rõ.
7. Tạo dashboard/filter/drill-down.
8. Chạy load test thực tế và đo filter-to-render p95/p99.
9. Quản lý cache, refresh rate, access control và export.
10. Thiết lập cảnh báo data freshness và SQL failures.

### 17.2. Tránh query storm

Nếu một dashboard có 12 widgets và 100 người dùng mở cùng lúc, có thể phát sinh 1.200 queries trong một burst. Auto-refresh quá nhanh làm BI và Hologres đều chịu tải lớn. Dùng preaggregation, cache, giới hạn concurrency, refresh interval và quyền chỉ đọc.

### 17.3. Metric phải đúng trước khi nhanh

Doanh thu có thể được định nghĩa là gross order, amount paid hoặc net after refund; các định nghĩa khác nhau dẫn tới kết quả khác dù SQL chạy trong 100 ms. Ghi rõ **grain, timezone, currency, refund, dedup và late events**.

## 18. Kết nối Java/Spring Boot qua JDBC

Hologres tương thích PostgreSQL wire protocol, dùng PostgreSQL JDBC driver. Tài liệu Alibaba Cloud 2026 khuyên **JDBC 42.3.2+**, tránh bản cũ có lỗ hổng đã được sửa.

### 18.1. URI

~~~text
jdbc:postgresql://<hologres-vpc-endpoint>:<port>/<database>?sslmode=verify-full
~~~

Lấy endpoint/port từ **Console → Instance Details → Network Information**. sslmode verify-full cần CA/certificate/hostname được cấu hình phù hợp; xác minh dịch vụ hỗ trợ đúng chế độ TLS trước khi đặt trên production. Không ghi AccessKey Secret trong URL được commit hoặc logs.

### 18.2. Spring Boot DataSource

~~~yaml
# Cấu hình minh họa, không chứa credentials thật.
spring:
  datasource:
    url: "JDBC_URL_FROM_APPROVED_SECRET_SOURCE"
    driver-class-name: org.postgresql.Driver
    hikari:
      maximum-pool-size: 8
      minimum-idle: 1
      connection-timeout: 3000
      validation-timeout: 2000
~~~

Với deployment thật, cung cấp **SPRING_DATASOURCE_URL**, username/password qua Kubernetes Secret/Secret Manager, không lưu trong manifest public. Pool size phải tính theo số Pods và Hologres connection/concurrency limits.

### 18.3. JDBC prepared SQL

~~~java
// Java 15+; DataSource đã cấu hình trước. Chỉ đọc dữ liệu đã cấp quyền.
String sql = """
    SELECT merchant_id, SUM(amount_minor) AS total_minor
    FROM public.fact_order_line
    WHERE merchant_id = ?
      AND event_time >= ?
    GROUP BY merchant_id
    """;
try (var conn = dataSource.getConnection();
     var ps = conn.prepareStatement(sql)) {
    ps.setLong(1, merchantId);
    ps.setObject(2, java.time.OffsetDateTime.now().minusDays(7));
    ps.setQueryTimeout(10);
    try (var rs = ps.executeQuery()) {
        while (rs.next()) {
            long total = rs.getLong("total_minor");
            // Đưa vào DTO, không log PII.
        }
    }
}
~~~

Dùng parameter binding để tránh SQL injection cho values. Nếu tên bảng/cột do client chọn, phải dùng **allowlist** chứ không ghép string SQL tùy ý.

### 18.4. Không dùng @Transactional như với RDS

Theo Hologres JDBC docs, các DML đã thực thi không được rollback như PostgreSQL OLTP. Business transaction vẫn ở RDS/OceanBase/transactional DB phù hợp; Hologres nhận dữ liệu đồng bộ/CDC với idempotent upsert và reconciliation.

## 19. Tối ưu truy vấn bằng EXPLAIN và EXPLAIN ANALYZE

Hologres hỗ trợ **EXPLAIN** và **EXPLAIN ANALYZE** theo cú pháp PostgreSQL-like. Công cụ đầu tiên cho biết query plan; công cụ thứ hai **thực thi truy vấn**, có chi phí CPU/I/O thật.

~~~sql
EXPLAIN
SELECT merchant_id, SUM(amount_minor) AS total_minor
FROM public.fact_order_line
WHERE event_time >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
GROUP BY merchant_id;

-- Chỉ trên dữ liệu sandbox/đã duyệt, vì ANALYZE thực thi SELECT:
EXPLAIN ANALYZE
SELECT merchant_id, COUNT(*)
FROM public.fact_order_line
WHERE status = 'PAID'
GROUP BY merchant_id;
~~~

### 19.1. Nhận diện lỗi từ kế hoạch

| Hiện tượng | Nguyên nhân hay gặp | Hành động |
| --- | --- | --- |
| Full scan nhiều bytes | Thiếu pruning/index/segment key | Sửa query/filter và table properties |
| Shuffle dữ liệu lớn giữa shards | JOIN/GROUP BY không đồng vị trí | Distribution key, preaggregation |
| Một worker quá tải | Data skew/hot key | Đo shard distribution |
| Aggregation tốn memory | Cardinality rất cao | Rollup/mart hoặc thêm CU |
| Dùng nhiều columns không cần | SELECT * | SELECT đúng fields |
| Foreign scan chậm | MaxCompute/OSS read overhead | Import dữ liệu hot |
| p99 tăng cùng lúc BI peak | Concurrency/queueing | Limit refresh, isolate workloads |

### 19.2. Phân biệt server latency và dashboard latency

\[
T_{\text{dashboard}}\approx T_{\text{queue}}+T_{\text{query}}+
T_{\text{transfer}}+T_{\text{render}}
\]

Một SQL hoàn tất trong 200 ms nhưng trả hàng triệu rows vẫn khiến BI render chậm. Tài liệu slow-query logs của Hologres cũng phân biệt thời gian thực thi SQL phía server với quá trình fetching phía client. Cần đo cả hai.

## 20. Fixed Plan và tối ưu thao tác theo PK

**Fixed Plan** là đường thực thi tối ưu của Hologres cho các dạng point query và INSERT/UPSERT/UPDATE phù hợp, giảm overhead. Nhưng không phải mọi SQL có PK đều dùng Fixed Plan.

### 20.1. Trường hợp thường được hưởng lợi

- SELECT một row theo PK/distribution key.
- INSERT hoặc ON CONFLICT theo biểu thức được hỗ trợ.
- UPDATE theo PK.
- Một số conditional/partial updates theo phiên bản.
- Dimension lookup cao QPS.

### 20.2. Giới hạn của SQL

Tài liệu Fixed Plan 2026 cho biết cú pháp ON CONFLICT, cách SET từ EXCLUDED, multi-row form và WHERE conditions có thể quyết định query đi vào Fixed Plan hay đi qua Query Engine thường. **Không suy rằng statement đã chạy thành công thì Fixed Plan đã được sử dụng.** Dùng metrics **FixedQE DML RPS** so với **QE DML RPS**, query logs và plan để kiểm tra.

Nếu source events đến sai thứ tự, cần source_version/idempotency; Fixed Plan chỉ là tối ưu kỹ thuật, không thay logic bảo đảm dữ liệu đúng.

## 21. Materialized view, Dynamic Table và preaggregation

Nếu một dashboard mỗi vài giây tính SUM trên 500 triệu rows, nên xem xét bảng tổng hợp trước:

| Công nghệ | Cách cập nhật | Trade-off |
| --- | --- | --- |
| Flink aggregation | Stream/window sang serving table | Quản lý checkpoint/late events |
| Hologres materialized view | Tính sẵn kết quả theo loại MV hỗ trợ | Giới hạn query forms và base table updates |
| Hologres Dynamic Table | Refresh tự động theo freshness policy | Refresh lag, compute/storage cost |

### 21.1. Materialized view không nhận mọi SQL

Một số real-time MV của Hologres chỉ hỗ trợ **một base table**, một tập aggregate và GROUP BY đơn giản, có yêu cầu base table append-only và hạn chế UPDATE/DELETE. Phải kiểm tra theo version; không giả định mọi JOIN phức tạp đều auto-maintained.

### 21.2. Dynamic Table ở V3.1+

Tài liệu tháng 10/2026 nêu Dynamic Table V3.1+ dùng cú pháp mới, có **freshness**, **auto_refresh_mode**, loại compute resource và các giới hạn incremental/full refresh. Ví dụ khái niệm dưới đây phải kiểm tra điều kiện hỗ trợ của query ở instance thực:

~~~sql
-- Chỉ chạy trên sandbox Hologres V3.1+ nếu query được hỗ trợ.
CREATE DYNAMIC TABLE public.ads_merchant_total
WITH (
    freshness = '5 minutes',
    auto_refresh_mode = 'auto',
    orientation = 'column'
) AS
SELECT merchant_id,
       SUM(amount_minor) AS total_minor
FROM public.fact_order_line
WHERE status = 'PAID'
GROUP BY merchant_id;
~~~

**Freshness 5 phút là mục tiêu refresh**, không chứng minh mỗi event mới sẽ xuất hiện sau 5 giây. Dynamic Table có thể tiêu thụ compute serverless/local tùy policy.

### 21.3. Lợi ích và giới hạn của aggregate

Giả sử fact có 50 triệu rows/ngày, aggregate theo 2.000 merchants×24 giờ chỉ có khoảng **48.000 rows/ngày**. Dashboard có thể scan ít hơn nhiều nhưng cần tính toán refresh, backfill, late events và bảo đảm không double-count. Preaggregation **chuyển chi phí từ read time sang write/refresh time**.

## 22. Concurrency, nguồn lực và workload isolation

Interactive analytics có thể vừa chịu queries từ BI, vừa tiếp nhận Flink data, vừa chạy backfill từ MaxCompute.

### 22.1. Ước lượng concurrent queries

Với 400 queries/s và thời gian query trung bình 0,25 giây:

\[
Concurrency_{\text{avg}}\approx400\times0,25=100
\]

Đây là concurrency trung bình trong điều kiện ổn định, không phải maximum hay phép tính CU chuẩn. Query có nhiều JOIN, tail latency dài và bursts có thể tạo queue lớn.

### 22.2. Cách hạn chế tác động lẫn nhau

- Dùng marts/views và dashboard cache.
- Hạn chế refresh cadence, trả các tập kết quả vừa đủ.
- Giới hạn statement timeout và concurrency của clients.
- Định danh nguồn query bằng application_name khi kết nối JDBC.
- Đo Query Engine memory/CPU, queue, p95/p99 và Flink sink lag.
- Chạy backfill ngoài giờ cao điểm hoặc cô lập compute khi SKU hỗ trợ.
- Chỉ cấp quyền SELECT cho BI users.

### 22.3. Compute models cần xác minh

Tài liệu billing 2026 có các khái niệm **general-purpose instances, read replicas, virtual warehouse/compute group, reserved/elastic CU và serverless resources**. Không phải mọi SKU/region hỗ trợ toàn bộ. Mỗi cách cô lập query có thể phát sinh phí gateway, reserved hoặc elastic compute.

## 23. Bảo mật Hologres: RAM, SQL permissions và network

### 23.1. Nhiều lớp quyền

| Lớp | Mục đích |
| --- | --- |
| **RAM** | Quản lý instance, billing, cloud resource actions |
| **Hologres instance membership** | Danh tính phát triển và truy cập instance |
| **SQL privileges** | SELECT/INSERT/UPDATE/CREATE trong DB/schema/table |
| **MaxCompute/DLF permissions** | Quyền nguồn external data |
| **Quick BI** | Workspace/dataset/view/export |
| **VPC/whitelist/TLS** | Điều kiện mạng và bảo vệ đường truyền |
| **Secrets/STS** | Credential và rotation |

Có quyền Hologres Console không tự có quyền đọc mọi table; có SELECT internal table không đồng nghĩa được đọc external MaxCompute data.

### 23.2. BI role chỉ đọc

~~~sql
-- Chỉ áp dụng nếu bi_reader tồn tại và principal có GRANT permission.
GRANT USAGE ON SCHEMA public TO bi_reader;
GRANT SELECT ON public.dim_merchant TO bi_reader;
GRANT SELECT ON public.fact_order_line TO bi_reader;
~~~

Hologres có simple permission và expert PostgreSQL-like authorization model; cách quản lý role có thể khác nhau. Không chạy GRANT trên production khi chưa review. Không dùng superuser cho mọi dashboard.

### 23.3. Quản lý AccessKey và STS

Tài liệu Hologres 2026 hỗ trợ đăng nhập theo cloud account/RAM user và các trường hợp RAM role/STS temporary credentials. Dùng credentials tạm để giảm rủi ro nhưng phải kiểm tra JWT/STS expiry và JDBC/BI connector refresh behavior. Không đưa AccessKey secret vào SQL logs, Git hoặc cấu hình public.

### 23.4. VPC và TLS

1. Lấy endpoint/port từ Hologres Console.
2. Dùng VPC endpoint cho ứng dụng ECS/ACK cùng mạng khi có thể.
3. Kiểm tra DNS, SG/route, IP whitelist và source IP thật.
4. Bật TLS với CA/hostname validation theo hướng dẫn sản phẩm.
5. Tách production/sandbox roles và credentials.
6. Không mở public CIDR vô hạn chỉ để sửa connection timeout.

**Network và authorization là hai ranh giới khác nhau.** Mở port không cấp SELECT, cấp superuser không sửa lỗi route.

### 23.5. Dữ liệu nhạy cảm và tenants

- Không mở raw PII cho toàn BI.
- Dùng safe views/row-level policies nếu tính năng hỗ trợ.
- Áp dụng merchant/tenant authorization tại API.
- Mask fields cần che, hạn chế export và audit người truy cập.
- Không log password/signed URL/payment payload đầy đủ.
- Với foreign database, quyền nguồn cần được cấu hình riêng.

## 24. Data freshness và chất lượng dữ liệu

Một câu SQL nhanh nhưng số liệu cũ hoặc sai vẫn là thất bại.

### 24.1. Các timestamp cần phân biệt

| Cột | Ý nghĩa |
| --- | --- |
| event_time | Thời điểm nghiệp vụ xảy ra |
| source_version/commit_time | Thứ tự và thời điểm nguồn ghi |
| ingest_time | Thời điểm data tới Hologres |
| aggregate_refreshed_at | Khi mart phục vụ được cập nhật |

\[
FreshnessLag=T_{\text{visible at serving}}-T_{\text{source commit}}
\]

Cần đo p50/p95/p99 và kiểm tra skew theo source partitions/tenants. Một average lag 5 giây có thể che một merchant bị trễ 30 phút.

### 24.2. Late arrivals

Một order event 10:00 tới Flink lúc 10:12 có thể đến sau khi window 10:00 đóng. Phải thiết kế late update/retraction/correction hoặc hiển thị incomplete. Không silent drop event quan trọng.

### 24.3. Data quality gates

- Counts và key uniqueness giữa source/sink.
- SUM revenue đối chiếu theo timezone/currency/refund.
- Null/invalid field và schema drift.
- CDC lag, duplicate events, missing partitions.
- Source version monotonicity.
- Orphan dimension keys sau JOIN.
- Bảng aggregate so với raw facts trên sampled windows.
- Security/PII masking và export policy.

### 24.4. Minh bạch với người xem

Dashboard quan trọng nên hiển thị timestamp cập nhật gần nhất hoặc tình trạng “data delayed”. Đây là thiết kế dựa trên telemetry thật; không trình bày một biểu đồ thiếu 20 phút sự kiện như thể đó là giá trị hiện tại.

## 25. Sizing và chi phí Hologres

Tài liệu Hologres billing cập nhật **23/07/2026** mô tả **Compute Units (CU)** và các mục tính phí compute, storage, backup snapshot, resource elasticity theo instance type. Trong cách định nghĩa của tài liệu, **1 CU tương đương 1 CPU core và 4 GB RAM** đối với mô hình được nêu. Đơn giá thay đổi theo **region, billing method, storage class, SKU và thời điểm**.

### 25.1. Các hạng mục cần dự toán

| Hạng mục | Yếu tố chi phí | Khi tăng |
| --- | --- | --- |
| Reserved/instance compute | CU-hours hoặc subscription | Chạy warehouse liên tục, tăng instance size |
| Elastic compute | CU-hours theo tính năng | Scale khi peak hoặc job nặng |
| Serverless compute | CU-hours cho tác vụ hỗ trợ | Dynamic Table refresh/batch theo policy |
| Standard storage | Dung lượng dữ liệu/metadata được lưu | Tăng rows, indexes, retention |
| Infrequent Access storage | Dữ liệu lạnh | Lịch sử cần giữ ít truy cập |
| Backup snapshot storage | Dung lượng và retention | Sao lưu nhiều phiên bản |
| Read replica/compute groups | Theo mô hình SKU | Workload isolation và HA/serving |
| Query clients, Flink và nguồn ngoài | Phí của sản phẩm liên quan | Flink slots, MaxCompute jobs, OSS, networking |

**Đừng tự mặc định Hologres ngừng tính phí mọi thứ khi pause instance.** Tài liệu pay-as-you-go nêu compute có thể dừng tính phí theo điều kiện pause, nhưng storage vẫn có thể tiếp tục được tính.

### 25.2. Công thức compute đơn giản

Giả sử một instance được cấp **64 CU** và chạy **24 giờ/ngày trong 30 ngày**:

\[
ComputeHours=64\times24\times30=46.080\ \text{CU-hours}
\]

Ước lượng chi phí:

\[
Cost_{\text{compute}} =
ComputeHours\times Rate_{\text{region/SKU}}
\]

**Chưa tính** storage, backup, elastic/serverless CU, gateway, discounts hoặc cross-product data transfer. Không đưa đơn giá USD cố định trong bài như thể mọi region có giá giống nhau.

### 25.3. Giảm chi phí mà không phá SLO

1. Xác định top queries tiêu tốn nhiều CPU/scan bytes.
2. Tối ưu distribution/clustering/event-time/bitmap đúng pattern.
3. Giảm SELECT *, query fan-out và transfer kết quả lớn.
4. Dùng preaggregation hoặc import subset của foreign data được truy vấn nhiều.
5. Tách cold archive sang MaxCompute/OSS khi lợi ích vượt chi phí query chậm.
6. Điều chỉnh BI cache/refresh interval và hạn chế query storms.
7. Scale theo quan sát p95/p99, không theo một số CU “chuẩn”.
8. Kiểm tra tiering, backup retention và snapshot usage theo chính sách.
9. Giám sát Flink retries/late-data backfills gây compute tăng.
10. Đo cost per correct dashboard query hoặc cost per million successful analytical requests.

### 25.4. Khi nào không nên thêm CU ngay?

Nếu một query luôn scatter vì distribution key sai, thêm CU có thể không làm mất chi phí shuffle. Nếu warehouse chậm vì Flink source lag thì thêm query CU không sửa freshness. **Xác định đúng bottleneck trước khi scale.**

## 26. Monitoring, alerting và runbook vận hành

### 26.1. Bốn dashboard cần có

**Query serving:**
- QPS, active/queued queries, p50/p95/p99 SQL duration.
- Failed/timeout/canceled queries.
- Top SQL fingerprints và ứng dụng gửi query.
- Query bytes scanned, shuffle, cache/index efficiency.
- BI filter-to-render latency.

**Ingestion:**
- Flink source offset/lag, checkpoint failures, retries.
- Sink records/s, batch flush delay, rejected/invalid rows.
- Source event version/order và duplicate events.
- End-to-end freshness p95/p99.

**Compute/storage:**
- CPU, memory, worker/shard skew, I/O.
- CU/elastic resources consumption.
- Table/partition storage, TTL, bitmap/index overhead.
- Cold/IA accesses và snapshot storage.
- Billing anomalies.

**Security/correctness:**
- Unauthorized SQL access, privileges/role changes.
- Cross-tenant query attempts và data exports.
- Data quality reconciliation failures.
- Schema drift và external source permission failures.
- Secret/token expiry và network changes.

### 26.2. SQL diagnosis và query logs

Tài liệu Hologres năm 2026 mô tả **SQL Diagnosis**, **Query Insight** và bảng **hologres.hg_query_log** với các ngưỡng và retention **khác nhau theo version/config**. Không kết luận “không có slow query” chỉ vì một view logs trống: có thể các câu SQL không vượt ngưỡng ghi log hoặc user không đủ quyền.

Dùng SQL diagnosis/HoloWeb để:
- Xác định những queries tiêu tốn resources.
- So trước/sau một bản release.
- Xem failed statements, planning và execution.
- Phân biệt query engine vs client fetching.
- Theo dõi SQL fingerprints thay vì lưu toàn bộ values có PII.

### 26.3. Một ngưỡng cảnh báo minh họa

| Cảnh báo | Điều kiện giả định | Phản ứng |
| --- | --- | --- |
| Dashboard p95 tăng | Trên 2 s liên tục 10 phút | Kiểm tra queue, SQL plan, CU |
| Freshness vượt SLO | p95 ingest lag trên 30 s | Xem Flink source/checkpoints/sink |
| Flink sink errors | Error tăng đột biến | Xem auth, schema, upsert policy |
| BI query storm | Concurrency trên ngưỡng đã đo | Throttle, cache, limit widgets |
| Data quality mismatch | Revenue totals lệch ngưỡng | Dừng publish numbers, reconcile |
| Storage tăng bất thường | Daily GB growth cao | Indexes, TTL, snapshots, backfill |
| External read lỗi | MaxCompute/DLF denied/timeout | IAM/role, source health, region |

Các ngưỡng đều **ví dụ**. Một dashboard thanh toán có SLO nghiêm ngặt hơn một dashboard internal marketing.

## 27. Backup, phục hồi và tính sẵn sàng

Hologres là dịch vụ managed, nhưng việc có multiple replicas/managed storage không bảo vệ khỏi mọi lỗi nghiệp vụ hoặc sự cố xóa dữ liệu.

### 27.1. Phân biệt các mục tiêu

- **Availability:** query service còn nhận request không?
- **Durability:** dữ liệu đã ghi có được giữ theo semantics sản phẩm không?
- **Backup:** có bản sao lịch sử phục hồi khi xóa nhầm không?
- **DR:** mất AZ/region có đường phục hồi hay không?
- **Rebuild:** các derived tables có thể tái tạo từ source data/CDC không?
- **Data correctness:** aggregate sau rebuild có tương đương nguồn không?

### 27.2. Một chiến lược recovery phù hợp warehouse

1. OLTP source giữ transaction history/backup theo chính sách.
2. Stream có retention/checkpoint và khả năng replay.
3. MaxCompute/OSS lưu dữ liệu raw/lịch sử đủ để backfill.
4. Hologres managed snapshots/backup theo SKU và retention được xác minh.
5. Có scripts/queries kiểm chứng row counts, totals, source versions.
6. Có staged restore/rebuild sang dataset mới trước khi cutover dashboard.
7. Có runbook cho lỗi VPC, region, RAM permissions và BI datasource.

**Replication không thay backup, và backup không thay khả năng tái tạo dữ liệu đúng từ source.**

### 27.3. RPO/RTO và freshness không giống nhau

| Chỉ số | Câu hỏi |
| --- | --- |
| RPO | Mất tối đa bao nhiêu dữ liệu sau recovery? |
| RTO | Sau bao lâu dashboard/API phục vụ lại? |
| Freshness SLO | Dữ liệu nguồn mới mất bao lâu để hiện trong hệ thống đang khỏe? |
| Recovery correctness | Dữ liệu sau restore có đối chiếu khớp business invariants? |

Một Hologres instance được restore nhanh nhưng chỉ có dữ liệu hôm trước có thể vi phạm freshness ngay sau recovery. Cần replay CDC/backfill trong recovery plan.

### 27.4. Không thử xóa production để diễn tập

Restore drill nên:
- Chọn sandbox hoặc data snapshot không nhạy cảm.
- Phục hồi vào instance/database/schema test khác.
- Đo thời gian và chi phí thật.
- Kiểm tra network, BI connection, SQL permissions.
- Đối chiếu aggregates và source versions.
- Cleanup tài nguyên thử đúng quy trình.

## 28. Troubleshooting theo lớp

| Triệu chứng | Nguyên nhân hay gặp | Cách kiểm tra |
| --- | --- | --- |
| JDBC connection timeout | VPC/DNS/SG/whitelist/port | Endpoint đúng, test TCP/TLS |
| Authentication failed | AccessKey/STS/role sai hoặc hết hạn | Credential lifecycle, instance membership |
| Permission denied | Thiếu database/schema/table GRANT | SQL privileges và RAM role source |
| CREATE TABLE property error | Version thấp hoặc property không hợp lệ | Hologres engine version, DDL docs |
| BI query rất chậm | SELECT *, shuffle, fan-out, query storm | EXPLAIN, SQL diagnosis, BI concurrency |
| Point lookup chậm | Column store hoặc PK/distribution key không phù hợp | Orientation, row store và Fixed Plan |
| Flink sink không ghi | Connector/version/schema/credential | Sink logs, retries, error code |
| Data mới chưa hiển thị | CDC lag, checkpoint hoặc refresh lag | Source offset, sink visibility, mart refresh |
| Dashboard sum bị gấp đôi | Join fact khác grain hoặc duplicate CDC | Business keys, dedup, source checks |
| Source status mới bị lùi | Event out-of-order | Version-aware upsert |
| SQL rollback không hoàn tác | Hologres DML semantics | Reconcile/rebuild, không dùng OLTP transaction |
| Foreign table denied | MaxCompute/DLF source quyền thiếu | Source grants, role mapping |
| Hologres storage tăng quá nhanh | Hybrid copies, indexes, TTL, snapshots | Table storage and lifecycle |
| CU tăng nhưng p99 không giảm | Hot shard, query shape, network, BI rendering | Plan, skew, load test |
| Dynamic Table stale | Refresh job lỗi, compute hoặc unsupported query | Refresh status, resource/limits |
| MaxCompute external query chậm | Remote scan, pushdown/partition pruning | Query plan, import hot data |
| Billing cao khi ít queries | Instance CU-hours, storage vẫn tính | Billing breakdown, pause/scale rules |

### 28.1. Sơ đồ xử lý

~~~mermaid
flowchart TD
    A["Dashboard sai hoặc chậm"] --> B{"Số liệu sai/cũ?"}
    B -->|Có| C["CDC lag, dedup, schema, semantic definitions"]
    B -->|Không| D{"SQL server chậm?"}
    D -->|Có| E["EXPLAIN, skew, storage layout, concurrency"]
    D -->|Không| F["BI render, network, client fetching"]
    C --> G["Source reconcile và sửa pipeline"]
    E --> H["Tối ưu query/table hoặc scale đúng tài nguyên"]
    F --> I["Giảm transfer, cache, widget cadence"]
    G --> J["Đo lại accuracy, freshness và SLO"]
    H --> J
    I --> J
~~~

Không chỉnh nhiều yếu tố cùng lúc. Nếu bạn vừa tăng CU, đổi key distribution, đổi Flink sink và tắt cache, khó xác định nguyên nhân nào thật sự cải thiện hệ thống.

## 29. Bài thực hành A: tạo bảng, nhập dữ liệu và so SQL

**Môi trường:** Hologres instance **sandbox** đã được cấp quyền, ở region/VPC phù hợp. Nếu chưa có instance, thực hiện phần thiết kế/giải thích SQL và ghi rõ chưa đo thật.

### 29.1. Chuẩn bị

1. Xác minh engine version (V2.1+ cho dạng WITH).
2. Tạo database/schema/test role được phép.
3. Xác minh endpoint VPC, SSL/TLS và SQL client HoloWeb hoặc psql.
4. Giới hạn CU, thời gian test và ngân sách.
5. Tạo bảng **dim_merchant** (row) và **fact_order_line** (column) từ các ví dụ.
6. Tạo data giả, không dùng PII/real orders.
7. Không dùng production SQL identity hoặc database root.

### 29.2. Dữ liệu mẫu

~~~sql
-- Chỉ dành cho sandbox, insert vào bảng đã tạo.
INSERT INTO public.dim_merchant
    (merchant_id, merchant_name, merchant_tier, region_code, updated_at)
VALUES
    (90123, 'Sandbox Shop A', 'GOLD', 'HCM', now()),
    (90124, 'Sandbox Shop B', 'STANDARD', 'HN', now());

INSERT INTO public.fact_order_line
    (order_id, line_no, merchant_id, category_id, event_time,
     amount_minor, status)
VALUES
    (700001, 1, 90123, 10, TIMESTAMPTZ '2026-11-28 08:00:00+07',
     150000, 'PAID'),
    (700001, 2, 90123, 11, TIMESTAMPTZ '2026-11-28 08:00:00+07',
     85000, 'PAID'),
    (700002, 1, 90124, 10, TIMESTAMPTZ '2026-11-28 09:00:00+07',
     99000, 'PAID');
~~~

### 29.3. Các câu cần thực hiện

- SELECT theo PK merchant_id ở row table.
- GROUP BY merchant_id, status theo column fact.
- JOIN fact và dimension theo merchant_id.
- Chạy EXPLAIN các câu đó.
- So plan giữa một query có time predicate và không có.
- Đánh giá distribution key đang là order_id có gây shuffle ở JOIN merchant_id không.
- Đề xuất bản thiết kế table thứ hai (không tự sửa bảng đang dùng).
- Ghi time-to-first-row và end-to-end p95 với data test đủ lớn theo ngân sách.

### 29.4. Bảng báo cáo

| Test | Orientation | Filter/JOIN | Scan/shuffle | p95 thực đo | Nhận xét |
| --- | --- | --- | --- | --- | --- |
| Merchant lookup | row | PK | ... | ... | ... |
| Revenue group | column | time/status | ... | ... | ... |
| Merchant join | column + row | merchant_id | ... | ... | ... |

**Không bịa số đo.** Dataset ba dòng chỉ kiểm tra cú pháp/logic, không có ý nghĩa để kết luận hiệu năng.

## 30. Bài thực hành B: pipeline và độ mới dữ liệu

### 30.1. Mục tiêu

Mô phỏng nguồn order changes và Hologres current-state/analytics, sau đó đo:
- Source-to-sink lag.
- Duplicate rate.
- Out-of-order handling.
- Dashboard/query latency.
- Khả năng hồi phục sau Flink restart.

### 30.2. Quy trình

1. Tạo source events giả trong môi trường sandbox.
2. Dùng Flink CDC hoặc stream source/connector được hỗ trợ.
3. Khai báo sink Hologres với PK/order version.
4. Insert event status CREATED version 1.
5. Update status PAID version 2.
6. Replay version 1 sau version 2.
7. Kiểm chứng current state không bị lùi; nếu có, sửa logic hợp nhất.
8. Tạm dừng job và khởi chạy lại để quan sát checkpoint/replay.
9. Đo freshness p50/p95/p99 qua event timestamps.
10. Đối chiếu tổng doanh thu trong Hologres với source truth.

### 30.3. Các câu hỏi đánh giá

- Vì sao write mới trong RDS chưa xuất hiện ngay ở Hologres?
- Connector có bảo đảm semantics gì khi retry?
- Khi event không có source version, có thể dedup chính xác không?
- Nếu dashboard refresh mỗi 2 giây nhưng data lag 30 giây, tăng CU có giải quyết không?
- Nếu một batch backfill cũ chạy, làm sao bảo vệ current state?

## 31. Bài thực hành C: MaxCompute foreign table và Quick BI

**Điều kiện:** Có MaxCompute sandbox project/table và Hologres/Quick BI account được phép; nếu không, vẽ kiến trúc và ghi các bước thiết kế chứ không tự tạo tài nguyên thanh toán.

1. Tạo bảng lịch sử không nhạy cảm trong MaxCompute.
2. Cấp quyền nguồn đúng account/role.
3. Tạo foreign table trong Hologres.
4. Query lịch sử bằng SQL, đo remote query latency.
5. Import một subset nhỏ vào internal table để so kết quả/plan.
6. Tạo serving aggregate table cho 7 ngày gần nhất.
7. Kết nối Quick BI vào schema chỉ đọc.
8. Tạo dashboard có filter merchant, time window và category.
9. Đo khi một người dùng so với nhiều người dùng đồng thời.
10. Kiểm tra metric accuracy, external table permissions, BI export controls.
11. Lập dự toán CU/storage/refresh cost.
12. Dọn sandbox resources đúng quyền/chi phí.

## 32. Case study: dashboard bán hàng thời gian thực

### 32.1. Bối cảnh giả định

Một nền tảng bán hàng trên Alibaba Cloud:
- Spring Boot APIs trên ACK, dữ liệu giao dịch ở RDS.
- 5 triệu order events/ngày; peak 10.000 events/giây.
- Historical orders trên MaxCompute/OSS.
- 400 nhân viên quản trị và đối tác xem dashboards theo merchant/region.
- Cần drill-down p95 dưới 800 ms, freshness p95 dưới 20 giây.
- Có refunds, duplicate CDC events và late events.

Các thông số trên là **đầu bài** cần kiểm thử, không phải benchmark đã đo.

### 32.2. Kiến trúc đề xuất

~~~mermaid
flowchart TD
    APP["ACK / ECS Spring Boot"] --> RDS["RDS OLTP"]
    RDS --> CDC["Flink CDC"]
    CDC --> STREAM["Normalize + dedup + source version"]
    STREAM --> HOLO["Hologres current fact / dimension"]
    RDS --> BATCH["DataWorks / MaxCompute history"]
    BATCH -. "Foreign / batch import" .-> HOLO
    HOLO --> MART["Hour / merchant aggregates"]
    MART --> BI["Quick BI"]
    HOLO --> API["Read-only analytics API"]
    API --> PORTAL["Merchant portal"]
    BATCH --> OSS["OSS historical lake"]
~~~

### 32.3. Quyết định thiết kế

1. Giao dịch thanh toán **commit tại RDS**, không tại Hologres.
2. Flink CDC giữ PK và source_version để xử lý replay.
3. Dùng column fact cho doanh thu và row dimension merchant lookup.
4. Tách bảng append-only event history khỏi current-state upsert.
5. Chọn distribution key theo query thực tế; tránh merchant VIP tạo hot shard.
6. Tạo aggregate merchant×hour để giảm BI scans.
7. Giữ dữ liệu raw lịch sử ở MaxCompute/OSS, import hot subset.
8. Cấp BI SELECT trên views/marts, không truy cập PII.
9. Dashboard hiển thị data freshness và source-time watermark.
10. Chạy workload test với BI concurrency, Flink peak và batch backfill cùng lúc.

### 32.4. Cách xử lý lỗi

- Nếu Flink lag: kiểm tra CDC source, checkpoint, backpressure, sink; không chỉ tăng Hologres CU.
- Nếu revenue bị nhân đôi: kiểm tra grain của fact, CDC replay và payment/refund semantics.
- Nếu dashboard p99 tăng: xem query storm, scan/shuffle, distribution và BI rendering.
- Nếu role bị thu hồi: kiểm tra SQL privilege, RAM/STS và MaxCompute external source separately.
- Nếu mất serving table: restore/rebuild từ raw/CDC và xác minh business totals trước cutover.

## 33. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Hologres là PostgreSQL managed đầy đủ” | Tương thích protocol/SQL ở mức được hỗ trợ; DML rollback khác OLTP |
| “Có SQL thì query nào cũng nhanh” | Cần storage layout, pruning, distribution, CU và plan |
| “Data đến warehouse tức thời” | CDC/Flink/checkpoint/sink có lag |
| “Column store tốt cho mọi query” | Row store phù hợp PK lookups, hybrid có trade-off |
| “Hybrid miễn phí vì vừa row vừa column” | Tăng storage/write overhead |
| “Dùng cùng distribution key chắc chắn local JOIN” | Cần shard layout/table group và plan |
| “UPSERT tự chống dữ liệu đến sai thứ tự” | Cần source version và merge policy |
| “Flink exactly-once nghĩa không double-count” | Cần end-to-end idempotency/business validation |
| “Foreign table đã copy dữ liệu vào Hologres” | Foreign đọc từ MaxCompute/DLF theo quyền nguồn |
| “Quick BI là nguồn dữ liệu” | BI chỉ query/present; semantics nằm ở data model |
| “Dynamic Table freshness là từng event realtime” | Refresh policy có lag và eligibility |
| “Thêm CU tự giải quyết lỗi doanh thu” | Lỗi correctness cần reconciliation |
| “Dùng @Transactional có thể rollback Hologres INSERT” | Không như PostgreSQL OLTP theo JDBC docs |
| “RAM Console permission là đủ đọc mọi bảng” | Cần instance/SQL permissions |
| “Tắt compute không còn storage fees” | Storage có thể tiếp tục tính phí |
| “Backup là đủ, không cần replay” | Warehouse derived data cần kiểm tra completeness/late events |

## 34. Checklist production và tài liệu tham khảo

### 34.1. Checklist triển khai

- [ ] Đã phân biệt Hologres interactive serving với OLTP transaction source.
- [ ] Có mục tiêu query latency, freshness, concurrency và correctness rõ ràng.
- [ ] Đã xác minh instance version, SKU, region, VPC endpoint và CU.
- [ ] Có kiến trúc Flink/CDC/MaxCompute và dữ liệu lịch sử OSS phù hợp.
- [ ] Bảng có grain/primary key/partition strategy được phê duyệt.
- [ ] Row/column/hybrid được chọn theo query pattern và cost.
- [ ] Distribution, clustering, event-time, bitmap và dictionary properties đã review.
- [ ] Đã chạy EXPLAIN cho hot queries và kiểm tra skew/shuffle.
- [ ] Có source_version/idempotent upsert/reconciliation cho streaming.
- [ ] Không dùng DML Hologres với kỳ vọng multi-statement rollback.
- [ ] Đã tách append-only event history và current state khi cần.
- [ ] Bảng aggregate/MV/Dynamic Table có refresh semantics và test late events.
- [ ] MaxCompute foreign tables/external databases có source permissions chính xác.
- [ ] Quick BI users chỉ có quyền được phép đọc views/datasets.
- [ ] VPC/whitelist/TLS/SQL roles/STS credentials có rotation và audit.
- [ ] Có monitoring riêng query latency, ingest lag, BI render, SQL failures.
- [ ] Đã tính concurrency/query storm, batch backfill và isolation.
- [ ] Có backup/rebuild/replay và data quality checks theo RPO/RTO.
- [ ] Đã kiểm tra billing compute CU, storage, IA, snapshots, elastic/serverless.
- [ ] Có benchmark sandbox, không copy benchmark marketing làm SLA.
- [ ] Có owner/runbook, bảng điều khiển freshness và quy trình incident.

### 34.2. Tài liệu chính thức Alibaba Cloud (đối chiếu 2026)

1. [What is Hologres?](https://www.alibabacloud.com/help/en/hologres/product-overview/what-is-hologres) — mục đích interactive analytics và integrations.
2. [Set up data orientation](https://www.alibabacloud.com/help/en/hologres/user-guide/storage-models-of-tables) — row/column/hybrid, giới hạn và chi phí.
3. [CREATE TABLE](https://www.alibabacloud.com/help/en/hologres/developer-reference/create-tables) — syntax/properties V2.1+.
4. [Table property best practices](https://www.alibabacloud.com/help/en/hologres/user-guide/guide-on-scenario-specific-table-creation-and-tuning) — distribution, clustering, pruning và query patterns.
5. [Distribution key](https://www.alibabacloud.com/help/en/hologres/user-guide/distribution-key) — sharding, join và skew.
6. [Primary key](https://www.alibabacloud.com/help/en/hologres/user-guide/primary-key) — key và table properties.
7. [INSERT ON CONFLICT](https://www.alibabacloud.com/help/en/hologres/developer-reference/insert-on-conflict) — upsert semantics.
8. [JDBC](https://www.alibabacloud.com/help/en/hologres/user-guide/use-jdbc-to-connect-to-hologres) — PostgreSQL driver, DML rollback caveat.
9. [Hologres SQL connector for Flink](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/hologres-connector/) — sink/source, CDC, limitations.
10. [CREATE FOREIGN TABLE](https://www.alibabacloud.com/help/en/hologres/developer-reference/create-foreign-table) — MaxCompute foreign tables.
11. [External databases](https://www.alibabacloud.com/help/en/hologres/user-guide/accelerate-queries-on-maxcompute-data-by-using-external-databases) — V3.0+ MaxCompute/DLF.
12. [Accelerate MaxCompute queries](https://www.alibabacloud.com/help/en/hologres/user-guide/optimize-the-performance-of-querying-maxcompute-tables-in-hologres) — import vs foreign.
13. [Quick BI](https://www.alibabacloud.com/help/en/hologres/user-guide/quick-bi) — BI connection theo edition.
14. [EXPLAIN ANALYZE](https://www.alibabacloud.com/help/en/hologres/developer-reference/explain-and-explain-analyze) — query plans.
15. [SQL diagnosis](https://www.alibabacloud.com/help/en/hologres/user-guide/sql-diagnosis) — slow/failed query diagnostics.
16. [Fixed Plan](https://www.alibabacloud.com/help/en/hologres/developer-reference/accelerate-the-execution-of-sql-statements-by-using-fixed-plans) — optimized point/write patterns.
17. [Materialized view](https://www.alibabacloud.com/help/en/hologres/developer-reference/materialized-view) — precomputation.
18. [Dynamic Table](https://www.alibabacloud.com/help/en/hologres/user-guide/create-dynamic-table) — freshness/refresh V3.1+.
19. [Permission management](https://www.alibabacloud.com/help/en/hologres/security-and-compliance/permission-management-overview) — RAM và SQL permissions.
20. [Hologres billing](https://www.alibabacloud.com/help/en/hologres/product-overview/billing-overview) — CU, compute/storage/snapshots.

**Lưu ý phiên bản:** Không đồng nhất tính năng V2.1, V3.0, V3.1 và V4/V5. Hình thức CREATE TABLE WITH, foreign databases và Dynamic Tables có giới hạn khác nhau; kiểm tra engine version và docs hiện hành trước khi chạy SQL. Các URI, tên dự án, tài khoản và SLO trong bài là ví dụ, không phải tài nguyên có thật.

**Kết luận:** **Hologres** phù hợp cho lớp phân tích tương tác và phục vụ SQL trên dữ liệu cập nhật thường xuyên, khi được kết hợp đúng với **Flink cho streaming**, **MaxCompute/OSS cho dữ liệu lịch sử** và **Quick BI cho báo cáo**. Giá trị thực đến từ lựa chọn **row/column/hybrid**, distribution/clustering keys, semantic models, query plans, data quality và kiểm soát concurrency. Người vận hành phải đặc biệt nhớ **Hologres không có DML rollback như PostgreSQL OLTP**, vì vậy nghiệp vụ giao dịch vẫn cần cơ sở dữ liệu nguồn phù hợp và pipeline phân tích có idempotency/reconciliation. Khi đo đồng thời **freshness, latency, correctness, availability và cost**, Hologres mới trở thành một nền tảng phân tích đáng tin cậy trên Alibaba Cloud.
