# Lindorm và lưu trữ dữ liệu nhiều mô hình trên Alibaba Cloud

## 1. Bối cảnh, mục tiêu và bài toán cần giải quyết

Một nền tảng thương mại điện tử triển khai trên **Alibaba Cloud** có nhiều dạng dữ liệu: RDS giữ đơn hàng và thanh toán, Redis giữ session/cache, thiết bị kho gửi số đo nhiệt độ mỗi vài giây, ứng dụng lưu lịch sử hành vi, tìm kiếm hàng hóa theo từ khóa, còn nhóm dữ liệu cần truy vấn thống kê và làm báo cáo. Nếu gom mọi thứ vào một database quan hệ, bảng sự kiện tăng nhanh, chỉ mục khó bảo trì và workload OLTP cạnh tranh với phân tích. Nếu dùng nhiều kho riêng biệt, nhóm vận hành lại phải xây nhiều pipeline đồng bộ, quản lý bảo mật và tối ưu chi phí từng hệ thống.

**Alibaba Cloud Lindorm** là dịch vụ cơ sở dữ liệu cloud-native **multi-model**, cung cấp các engine chuyên biệt để lưu và truy vấn nhiều kiểu dữ liệu trên một kiến trúc chung: **wide table, time series, full-text/search, spatial, object/file, streaming, vector và columnar** tùy dòng sản phẩm và khả năng đã kích hoạt. Lindorm phù hợp những hệ thống có **khối lượng dữ liệu lớn, tốc độ ghi cao, truy vấn đa chiều hoặc lịch sử dài**, nhưng không có nghĩa nó thay thế mọi dịch vụ RDS, Redis, OSS hoặc công cụ analytics.

Bài học **“Lindorm và lưu trữ dữ liệu nhiều mô hình”** thuộc chương **Cache và cơ sở dữ liệu NoSQL**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Nội dung kết hợp kiến thức từ các phần khác của mô-đun: RAM, VPC, ECS/ACK, Object Storage Service, cơ sở dữ liệu quan hệ, container, serverless và quan sát chi phí. Trọng tâm là **chọn đúng mô hình dữ liệu và thiết kế cách các engine phối hợp**, không chỉ làm theo các bước tạo instance.

**Sau bài này, bạn có thể:**

1. Giải thích kiến trúc **LindormDFS, engine tách biệt compute/storage, Lindorm Tunnel Service (LTS)** và lợi ích/ràng buộc của multi-model.
2. Phân biệt **LindormTable (wide table)**, **LindormTSDB**, **LindormSearch**, **LDPS/compute**, **Lindorm Stream**, **vector/columnar/AI engines** và các giao diện tương thích.
3. Chọn giữa Lindorm và **ApsaraDB RDS, Tair/Redis, OSS, MongoDB**, hoặc hệ thống search/data warehouse cho một workload cụ thể.
4. Thiết kế **primary key/shard key, time-series tags/fields/time, TTL, hot–cold tiering và search indexes** theo mẫu truy vấn.
5. Viết ví dụ SQL **CREATE TABLE/UPSERT/SELECT** cho wide table và time series, hiểu điều kiện phiên bản và tính nhất quán.
6. Mô tả tích hợp ứng dụng Java/Spring Boot hoặc ACK qua **JDBC, HBase API, OpenTSDB, Solr/Elasticsearch, Kafka, Spark** khi khả dụng.
7. Xây dựng đường ingest/sync dữ liệu qua **LTS**, xử lý **eventual consistency, backfill, retry, idempotency**.
8. Lập checklist **VPC/whitelist, tài khoản, encryption, backup/DR, monitoring, quota và billing**.
9. Thiết kế lab có dữ liệu giả, tiêu chí đúng/sai và cleanup không ảnh hưởng hệ thống production.

## 2. Multi-model nghĩa là gì, và không nghĩa là gì?

**Multi-model** là khả năng lưu trữ và xử lý nhiều mô hình dữ liệu qua các engine/giao diện phù hợp trong một hệ sinh thái. Một đối tượng **thiết bị giao hàng** chẳng hạn có:

- Metadata ít biến động: **device_id, loại cảm biến, chủ sở hữu, vùng** → wide table.
- Số đo mỗi 5 giây: **temperature, humidity, battery, time** → time series.
- Nội dung log/cảnh báo: **message, severity, labels** → full-text/search.
- Tọa độ GPS: **latitude, longitude, timestamp** → spatial/trajectory.
- Vector embeddings của mô tả sự kiện: **vector số thực** → vector search nếu engine/version hỗ trợ.
- Báo cáo tổng hợp 90 ngày: **OLAP/Spark/columnar compute** khi cần.
- Events đến theo dòng thời gian: **stream/Kafka-compatible** và LTS tùy loại instance.

Lindorm có thể quản lý các khối này trong cùng hệ sinh thái, tránh phải tự vận hành từng database mã nguồn mở riêng. Tuy nhiên, **mỗi engine vẫn có mô hình dữ liệu, tài nguyên, chỉ mục, giao thức và giới hạn riêng**. Việc dữ liệu ở cùng một Lindorm instance không tự đem đến **ACID transaction xuyên các engine** hoặc join liên engine luôn nhanh như một phép JOIN trên RDS.

### 2.1. Multi-model khác multi-tenant

- **Multi-model:** hỗ trợ nhiều cấu trúc/truy vấn như wide row, series, search index và vector.
- **Multi-tenant:** cách cô lập nhiều nhóm/khách hàng bằng database, namespace, permissions và quotas.
- **Multi-region:** triển khai/sao chép giữa các vùng; phải cấu hình DR/replication riêng.
- **Multi-master:** topology nhiều đầu ghi, không tự phát sinh vì dùng multi-model.

Một ứng dụng có nhiều tenants vẫn phải thiết kế **tenant_id** trong khóa và kiểm tra truy cập từng tenant. Một instance có search engine không có nghĩa mỗi truy vấn search đã tách biệt quyền theo tenant.

## 3. Kiến trúc tổng thể Lindorm

~~~mermaid
flowchart TB
    subgraph APPS["Ứng dụng và pipeline"]
        ECS["Spring Boot trên ECS/ACK"]
        IOT["IoT gateway / Log collectors"]
        JOB["Spark / Flink / Data pipeline"]
    end
    ECS --> API["SQL / HBase / CQL / JDBC"]
    IOT --> TS["OpenTSDB / TSDB SQL"]
    IOT --> STREAM["Kafka-compatible stream"]
    JOB --> COMP["Compute: LDPS / Spark"]
    subgraph ENGINES["Lindorm engines - bật theo instance/series"]
        API --> WT["Wide table: LindormTable"]
        TS --> TSE["Time series: LindormTSDB"]
        STREAM --> SE["Streaming Engine"]
        WT --> SEARCH["SearchIndex / LindormSearch"]
        TSE --> SEARCH
        COMP --> WT
        COMP --> TSE
        WT --> VEC["Vector/Columnar nếu có"]
    end
    ENGINES --> DFS["LindormDFS: shared distributed storage"]
    LTS["Lindorm Tunnel Service: migration,\nCDC/index sync/backup"] -.-> WT
    LTS -.-> SEARCH
    LTS -.-> DFS
    DFS --> HOT["Hot storage"]
    DFS --> COLD["Capacity / cold storage"]
~~~

**LindormDFS** là tầng distributed storage chung; các engine phía trên có thể có **compute resources riêng**, cho phép tăng tài nguyên của engine đang nghẽn mà không nhất thiết nâng toàn bộ cùng tỉ lệ. **LTS** đảm nhiệm đường dịch chuyển/sao chép dữ liệu, backfill, change subscription và một số thao tác backup/restore.

### 3.1. Vai trò các lớp

| Lớp | Mục đích | Câu hỏi vận hành |
|---|---|---|
| **LindormTable** | Truy vấn điểm, wide row, semi-structured metadata, primary key | Có hotspot, thiếu primary-key filter hay không? |
| **LindormTSDB** | Dòng điểm đo theo thời gian, tags, rollup/aggregate | Cardinality và retention của series ra sao? |
| **LindormSearch** | Full-text, lọc đa chiều, aggregation, inverted indexes | Index lag, shard count, search memory? |
| **Vector engine** | Embeddings nearest-neighbor, retrieval | Version/vector dimension/recall có đáp ứng? |
| **Columnar engine** | OLAP/column-oriented analytics khi gói hỗ trợ | Aggregation, scan throughput, freshness? |
| **Compute/LDPS** | SQL/Spark jobs, ETL, analytical computing | Resource group, concurrency, autoscale chi phí? |
| **Streaming** | Ingestion và xử lý nhẹ event/Kafka-compatible | Lag, ordering, duplication, throughput? |
| **LindormDFS** | Tầng lưu trữ dùng chung, tiering và nén | Storage type, backup, space/capacity? |
| **LTS** | Migration, full+incremental sync, search index pipeline | Backfill status, retry, data lag? |

Khả năng **hợp nhất truy vấn SQL** trên nhiều mô hình phụ thuộc engine/phiên bản/gói đang sử dụng; không giả định mọi engine hỗ trợ một SQL dialect duy nhất hoặc có thể JOIN toàn bộ dữ liệu phân tán ở mức latency thấp.

### 3.2. Tách workload không đồng nghĩa không có ảnh hưởng lẫn nhau

Tăng CPU cho LindormSearch có thể giảm latency search, nhưng nếu SearchIndex phải ingest nhiều thay đổi từ wide table thì **LTS lag, storage I/O và tốc độ ghi nguồn** vẫn có thể là bottleneck. Khi một engine chưa được bật, không thể “gọi API search” rồi tự có search index. Phải kích hoạt, cấp capacity, tạo index và chờ sync đúng quy trình.

## 4. Các engine Lindorm được cung cấp và sự khác biệt theo dòng sản phẩm

Tài liệu Alibaba Cloud tháng 9/2026 mô tả nhiều loại **engine**; trang **Series** cập nhật tháng 4/2026 còn phân biệt các dòng triển khai, nên **không coi toàn bộ tính năng đều sẵn trên một instance bất kỳ**.

| Engine/tính năng | Mô hình dữ liệu | API/thao tác thường gặp | Tình huống |
|---|---|---|---|
| **LindormTable** | Wide table / sparse columns | Lindorm SQL/JDBC, HBase API, CQL, S3-compatible theo tính năng | User metadata, feed, log index, device registry |
| **LindormTSDB** | Measurements theo thời gian | SQL/JDBC, OpenTSDB, HTTP TSDB API, PromQL theo phiên bản | IoT telemetry, monitoring metrics |
| **LindormSearch** | Text/search index | SQL, Solr API, Elasticsearch-compatible ở một số đường truy cập | Full-text log/tài liệu, multi-dimensional filtering |
| **LDPS Compute** | Distributed compute/OLAP/ETL | Spark API, Spark SQL, OLAP SQL resource group | Phân tích dữ liệu, ETL, feature computation |
| **Streaming Engine** | Append-oriented event stream | SQL, Kafka API theo tính năng | Event ingestion, streaming processing |
| **Vector Engine** | Numeric embeddings + ANN search | Vector index và SQL distance functions | RAG, recommendation, semantic search |
| **Columnar Engine (L-Column)** | Column-oriented OLAP | Column store/compute engine interfaces | Dashboard thống kê, báo cáo đọc nhiều cột |
| **AI Engine** | Model inference trên dữ liệu Lindorm | Model management/inference SQL theo tính năng | AI enrichment/ranking trong hệ sinh thái |
| **LindormDFS/File interface** | File/object underlying | HDFS, FUSE, file operations; S3 giao diện cụ thể | Big data file access, object-like workloads |
| **LTS** | Data movement and replication | UI/tasks, schema mapping/CDC | HBase migration, search index sync, backup |

### 4.1. Product series / edition

| Dòng sản phẩm | Đặc trưng | Lưu ý |
|---|---|---|
| **Lindorm V1 / legacy** | Dòng sản phẩm cũ được Console phân biệt | Không tự suy tính năng của New Edition |
| **Lindorm (standard)** | Cluster tương đối lớn, các engine có nodes chuyên biệt, nhiều loại storage | Dành cho production quy mô vừa/lớn |
| **Lindorm New Edition** | Specs linh hoạt hơn, có loại **Production** và **Test** | Test không có SLA; Production có điều kiện số node tối thiểu |
| **Lindorm AIGC Trial Edition** | Thử nghiệm AI theo tính năng | Không phải lựa chọn thay production DB |
| **Lindorm Tunnel Service** | Dịch vụ dữ liệu phục vụ migration/sync | Không phải full database multi-model riêng |

**Lưu ý tài liệu 2026:** Lindorm New Edition hỗ trợ các engine **vector, columnar** bên cạnh wide table/time-series/search và thành phần khác khi được cấp; gói Lindorm tiêu chuẩn có danh sách hỗ trợ khác. Những chức năng như **file engine/streaming/AI** có thể được nêu ở trang tổng quan nhưng chưa có sẵn ở region, series hoặc account cụ thể.

Với dự án production, xem **Lindorm Console → Commodity Type/Instance Type/Engines/Region** và bảng version support trước khi lập kiến trúc; loại Test chỉ dùng lab, không hứa SLA production.

## 5. Khi nào dùng Lindorm thay RDS, Tair/Redis, OSS hoặc MongoDB?

Lindorm là database NoSQL multi-model, **không phải tên khác của cache Redis**. Chọn dữ liệu theo chức năng:

| Dạng dữ liệu | Giải pháp thường phù hợp | Khi Lindorm đáng cân nhắc |
|---|---|---|
| Giao dịch đơn hàng, payment, FK/ACID multi-table | **ApsaraDB RDS/PolarDB** | Bổ sung read model/lịch sử lớn, không thay core transaction nếu thiếu semantics |
| Session, token TTL ngắn, counters hot | **Tair/Redis** | Không thường là lựa chọn đầu tiên cho latency/cache in-memory |
| Hồ sơ thiết bị/hành vi nhiều tỷ rows | **LindormTable** | Primary-key lookup lớn, wide/sparse, TTL và nhiều version |
| Dòng nhiệt độ/CPU/network mỗi vài giây | **LindormTSDB** | Ingest cao, lọc theo tags/time, rollup |
| Full-text nội dung/log có metadata | **LindormSearch** hoặc OpenSearch | Khi đã dùng LindormTable/TSDB và cần tích hợp index |
| Object/ảnh/video dung lượng lớn | **OSS** | Lindorm file/object model cho workload có đặc điểm riêng; cần benchmark |
| Document JSON dạng MongoDB, update nested | **MongoDB** | Khi access patterns thực sự wide-table/multi-model hỗ trợ được |
| Search semantic RAG/embeddings | **Lindorm Vector** hoặc vector DB chuyên biệt | Khi cần kết hợp dữ liệu Lindorm với tìm kiếm vector |
| Event-stream / message queue nghiệp vụ | **RocketMQ/Kafka managed** | Khi streaming engine phù hợp về retention/API; không mặc định có MQ semantics như managed RocketMQ |
| BI/analytics nặng | **MaxCompute, Hologres, AnalyticDB** | LDPS/columnar nếu muốn compute gần dữ liệu Lindorm |

### 5.1. Có thể dùng nhiều dịch vụ cùng lúc

Ví dụ **RDS là nguồn chuẩn của đơn hàng**; ứng dụng tạo sự kiện thay đổi, đưa metadata/nhật ký dài hạn vào Lindorm để truy vấn nhanh; **Tair/Redis** cache sản phẩm hay session; **OSS** lưu file ảnh. Điều quan trọng là biết hệ thống nào **source of truth**, dữ liệu nào chỉ là **materialized read model**, và làm sao backfill/retry khi đồng bộ chậm.

Không xây kiến trúc với niềm tin “đưa vào một Lindorm instance là không cần transaction, queue, backup hoặc đồng bộ nữa”.
## 6. LindormTable: thiết kế primary key, wide rows và truy vấn điểm

**LindormTable** phù hợp một tập dữ liệu lớn có nhiều hàng, cột có thể thay đổi và truy vấn theo khóa hoặc chỉ mục phụ. Hãy thiết kế **từ những câu hỏi cần trả lời**, không chuyển nguyên schema quan hệ sang NoSQL rồi kỳ vọng JOIN và transaction vẫn tương đương.

### 6.1. Ví dụ bảng hồ sơ thiết bị

Hệ thống cần tra cứu một thiết bị theo **tenant_id + device_id**, lấy metadata vùng/firmware/trạng thái, cập nhật trạng thái cuối, và có thể tìm các thiết bị OFFLINE bằng chỉ mục khi cần.

~~~sql
-- Chạy trên LindormTable SQL (lindorm-cli/JDBC).
CREATE TABLE IF NOT EXISTS device_profile (
  tenant_id   VARCHAR NOT NULL,
  device_id   VARCHAR NOT NULL,
  region      VARCHAR,
  firmware    VARCHAR,
  status      VARCHAR,
  updated_at  TIMESTAMP,
  PRIMARY KEY (tenant_id, device_id)
) WITH (COMPRESSION='ZSTD');

UPSERT INTO device_profile
  (tenant_id, device_id, region, firmware, status, updated_at)
VALUES
  ('shop-lab','dev-001','ap-southeast','2.3.1','ONLINE',
   '2026-11-29 09:00:00'),
  ('shop-lab','dev-002','ap-southeast','2.3.1','OFFLINE',
   '2026-11-29 09:00:05');

SELECT tenant_id, device_id, firmware, status
FROM device_profile
WHERE tenant_id='shop-lab' AND device_id='dev-001';
~~~

- **PRIMARY KEY (tenant_id, device_id)** xác định định danh của một hàng. Query cung cấp đầy đủ key thường dễ tối ưu hơn scan nhiều partition.
- **UPSERT** ghi mới hoặc ghi lại row đã tồn tại. Nó hữu ích cho ingestion idempotent, nhưng event đến muộn có thể ghi đè trạng thái mới nếu ứng dụng không so version/timestamp.
- **COMPRESSION='ZSTD'** là ví dụ thuộc tính LindormTable hỗ trợ theo version; cần đo CPU/I/O và storage thực tế.
- Một kiểu SQL tương đồng không đồng nghĩa toàn bộ semantics của LindormSQL giống MySQL (transaction nhiều bảng, JOIN, constraint, isolation).

### 6.2. Chọn partition/primary key theo access pattern

| Thiết kế | Thuận lợi | Rủi ro |
|---|---|---|
| tenant_id + device_id | Lookup rõ boundary tenant | Tenant cực lớn có thể tạo hotspot nếu partitioning không hợp |
| device_id toàn cục | Lookup theo ID trực tiếp | Phải kiểm soát tenant authorization ngoài key |
| region + device_id | Query theo vùng thuận lợi | Region thay đổi có thể buộc rewrite identity |
| event_time tăng dần | Dễ scan mốc thời gian | Key tuần tự gây hotspot, lookup theo device khó |
| hash(device_id) + time | Ghi phân phối hơn | Filter/range theo tenant không còn tự nhiên |

**Khóa không phải chỉ là thứ tự cột trong câu CREATE TABLE**. Cần kiểm chứng partitioning/sharding của engine version, số shards, độ phân phối requests và tốc độ growing data. Không lấy vài record lab để kết luận tải 100.000 records/giây sẽ phân đều.

### 6.3. UPSERT với trùng khóa

Theo tài liệu LindormSQL năm 2026:

- **LindormTable**: có thể lưu nhiều phiên bản của một cell/hàng theo versioning; SELECT mặc định đọc phiên bản mới nhất.
- **LindormTSDB**: ghi lại một primary key/timestamp có thể thay dữ liệu cũ và **không tự giữ lịch sử phiên bản** như wide table.
- Mệnh đề **ON DUPLICATE KEY IGNORE/UPDATE/ERROR** có điều kiện **CONSISTENCY=strong** và tùy version LindormTable; riêng ERROR cần bản tối thiểu được tài liệu nêu.
- Không bê nguyên ngữ nghĩa khóa duy nhất/ON DUPLICATE của MySQL vào Lindorm mà không kiểm tra tài liệu.

Để chặn event 09:00 đến trễ ghi đè trạng thái cập nhật 09:05, có thể dùng **conditional update** khi được engine/consistency hỗ trợ, hoặc thiết kế ingest pipeline giải quyết ordering. Nếu dữ liệu cần lịch sử không thể thay đổi, ghi sự kiện theo khóa riêng **device_id + event_time + event_id**, rồi dùng bảng trạng thái hiện hành là read model.

### 6.4. Sparse/dynamic columns, versions và secondary index

LindormTable có **dynamic columns** theo cấu hình và **TTL, nhiều versions**. Nhưng:

- Đừng tạo số lượng cột động không giới hạn theo từng request hoặc user.
- **VERSIONS** không tương đương audit log bất biến; cần kiểm tra TTL, backup và delete semantics.
- **Secondary index** tăng tốc truy vấn lọc ngoài khóa nhưng tốn storage/write amplification.
- **SearchIndex** phục vụ truy vấn phức tạp, full-text và multi-dimensional filters qua engine riêng, có thể có lag.
- Scan toàn bảng trực tiếp trên API online thường khó đạt p95 latency ổn định.

## 7. LindormTSDB: time series, tags, fields và thời gian

Time series phù hợp dữ liệu liên tục theo thời gian: nhiệt độ kho, công suất xe, CPU metrics, mạng, sensor readings. Thay vì dùng một bảng quan hệ với index khổng lồ cho nhiều tỷ điểm đo, dùng **LindormTSDB** để tối ưu ingestion, nén, partition và aggregation.

### 7.1. Mô hình đo lường

| Loại cột | Ví dụ | Vai trò |
|---|---|---|
| **Tag** | region, device_id, sensor_type | Nhận diện/group series, filter và index |
| **Timestamp** | time | Thời điểm quan sát, time pruning |
| **Field** | temperature, humidity, voltage | Số đo, thường không được index giống tags |

**Cardinality** là rủi ro lớn: một tag là UUID mới trên mỗi datapoint làm index bùng nổ. Các tags nên mô tả series có ý nghĩa ổn định, ví dụ location hoặc device ID theo cách partitioning đã chọn. Với hệ thống hàng chục triệu devices cần benchmark cả primary-key distribution, tag diversity và memory của inverted index.

### 7.2. Tạo database với TTL và hot/cold boundary

~~~sql
-- LindormTSDB: TTL/cold_boundary/partition_interval tính theo NGÀY.
CREATE DATABASE sensor_lab
WITH (ttl=60, cold_boundary=30, partition_interval=7);

-- Chọn database sensor_lab trong client/kết nối, sau đó:
CREATE TABLE sensor (
  device_id VARCHAR TAG,
  region VARCHAR TAG,
  time TIMESTAMP,
  temperature DOUBLE,
  humidity DOUBLE,
  PRIMARY KEY(device_id)
);

UPSERT INTO sensor
  (device_id, region, time, temperature, humidity)
VALUES
  ('dev-001','ap-southeast','2026-11-29 09:00:00',27.1,61.0),
  ('dev-001','ap-southeast','2026-11-29 09:00:05',27.4,60.7),
  ('dev-002','ap-southeast','2026-11-29 09:00:00',29.1,55.2);

SELECT device_id, region, time, temperature
FROM sensor
WHERE device_id='dev-001'
  AND time >= '2026-11-29 09:00:00'
  AND time <  '2026-11-29 09:01:00';
~~~

**Điều kiện:** Cú pháp CREATE TABLE SQL chuẩn của LindormTSDB yêu cầu phiên bản hỗ trợ (tài liệu nêu từ **3.4.32+**); một số single-node/test instance có giới hạn primary key. Hãy xác minh engine version, database context, time encoding và kiểu client trước khi chạy.

**Đơn vị khác nhau giữa các engine:** TSDB database thuộc tính **ttl/cold_boundary** tính theo **ngày**; wide table thuộc tính **TTL='2592000'** ở ví dụ docs tính **theo giây**. Nhầm đơn vị có thể xóa dữ liệu quá sớm hoặc khiến dữ liệu không bao giờ được dọn.

### 7.3. Partitioning và query patterns

Tài liệu TSDB nêu partition interval mặc định thường **30 ngày**, tùy volume có thể cân nhắc **7 ngày**. Query có time range giúp bỏ qua partitions ngoài phạm vi:

- Dashboard 5 phút gần nhất → lọc tags/time để trả dữ liệu nhanh.
- Báo cáo 2 năm thô mỗi 5 giây → chi phí scan lớn, nên **downsample/rollup**.
- Ghi 100.000 series mới/ngày → memory/index tăng, cần giảm tag cardinality.
- Thay đổi partition interval → có thể chỉ tác động **partitions mới**, không tự tái sắp dữ liệu đã có.
- Event cũ đến muộn → cần chính sách late arrivals, deduplication và khả năng còn lưu partition.

### 7.4. Timestamp và timezone

Một số tài liệu LindormTSDB ghi nhận **TIMESTAMP** được diễn giải theo **China Standard Time (UTC+8)** trong một số đường xử lý. Hệ thống ở Việt Nam (UTC+7) dễ lệch 1 giờ nếu gửi chuỗi timestamp không có offset. Thiết kế an toàn:

1. Chuẩn hóa event time ở nguồn theo **UTC** hoặc epoch milliseconds qua API có mô tả đơn vị rõ.
2. Khai báo timezone cho JDBC/client và truy vấn.
3. Phân biệt **event_time** (sensor đo) với **ingest_time** (server nhận).
4. Thử dữ liệu qua ranh giới ngày và out-of-order events.
5. Định nghĩa rõ hai bản ghi cùng thiết bị và cùng timestamp: overwrite hay giữ cả hai?

### 7.5. Downsampling và retention

Ví dụ: giữ điểm đo **5 giây** trong 14 ngày, kết quả tổng hợp **1 phút** trong 180 ngày, và daily aggregate trong 3 năm. Cần sử dụng **continuous query/downsampling hoặc ETL** theo khả năng engine và chính sách. Không đổi time series raw thành những bảng vĩnh viễn chỉ vì lưu trữ có vẻ rẻ: retention và mục đích kinh doanh phải có chủ sở hữu.

## 8. LindormSearch và SearchIndex: đọc dữ liệu theo nhiều chiều

LindormSearch dùng **inverted indexes** và cấu trúc tối ưu cho text/search. **SearchIndex** giúp dữ liệu wide table được index và query theo những cột ngoài primary key mà không scan toàn table.

### 8.1. Dòng đồng bộ

~~~mermaid
sequenceDiagram
    participant APP as Application
    participant WT as LindormTable
    participant WAL as Change WAL
    participant LTS as LTS
    participant IDX as LindormSearch
    participant USER as Search client
    APP->>WT: UPSERT row
    WT-->>APP: Ack
    WT->>WAL: Record mutation
    WAL-->>LTS: Incremental changes
    LTS->>IDX: Update search index
    USER->>IDX: Search by field/text
    IDX-->>USER: Documents (index freshness applies)
~~~

Với **eventual consistency**, search index có thể trả kết quả **chưa bao gồm write vừa thành công**. Tài liệu cũng mô tả một số hình thức **strong consistency index** ghi đồng bộ khi kích hoạt; cần kiểm tra version/index options và latency của cách này. Không đánh đồng tính nhất quán của search index với read-after-write bằng primary key.

### 8.2. Các bước dùng SearchIndex

1. Kích hoạt **LindormTable**, **LindormSearch** và **LTS** phù hợp version/series.
2. Thiết kế table từ khóa chính và các trường cần search.
3. Chọn/khai báo mapping cho keyword, text analyzer, số, thời gian; không index toàn bộ cột theo mặc định.
4. Tạo search index qua LindormSQL/Shell hoặc Console theo tài liệu đúng version.
5. **Backfill**: nếu bảng đã có dữ liệu trước khi index tạo, khởi chạy full index build; đồng bộ incremental không thay thế backfill.
6. Kiểm tra LTS task status, lag, retry/error và số documents ở index.
7. Query thử với bộ dữ liệu có expected results, so khớp LindormTable source.
8. Đặt cảnh báo khi index freshness vượt ngưỡng SLO.

Ví dụ query (chỉ đúng khi index/optimizer hỗ trợ):

~~~sql
SELECT device_id, region, status
FROM device_profile
WHERE tenant_id='shop-lab'
  AND region='ap-southeast'
  AND status='OFFLINE'
LIMIT 100;
~~~

**Không suy luận câu query đã dùng SearchIndex chỉ vì SQL chạy được.** Kiểm tra execution plan/hints và index mapping; truy vấn thiếu primary-key filter có thể trở thành expensive scan nếu index chưa được chọn.

### 8.3. Tại sao không index tất cả?

Mỗi index tạo thêm yêu cầu storage/shards/compaction và lưu lượng đồng bộ. Nếu cột thay đổi nhiều lần mỗi giây, chi phí write amplification có thể vượt lợi ích. Với text, phải thiết kế **analyzer, từ đồng nghĩa, tiếng Việt, punctuation, case folding, pagination, query timeout** và đo relevance/recall thực. Với trường chứa PII, search index cũng trở thành **bản sao dữ liệu nhạy cảm** cần quyền truy cập riêng.
## 9. Vector, columnar, spatial, streaming và compute trong Lindorm

Các mô hình mở rộng giúp Lindorm kết hợp lưu trữ với tìm kiếm/phân tích, nhưng phải phân biệt **engine capability** và **instance entitlement**.

### 9.1. Vector retrieval

Một hệ thống hỗ trợ khách hàng có tập tài liệu hướng dẫn sử dụng sản phẩm, muốn tìm đoạn văn liên quan với câu hỏi ngôn ngữ tự nhiên. Pipeline sinh **embeddings** từ tài liệu; Lindorm vector engine lưu, index và thực hiện nearest-neighbor search trên embeddings này.

Tài liệu vector 2026 mô tả điều kiện thường có: **LindormTable 2.7.0+**, **LindormSearch 3.9.22.3+**, bật **vector engine và SearchIndex**, IP client nằm trong whitelist. Index có thể sử dụng **HNSW, FLAT, IVFPQ** với distance **L2/IP/COSINE** theo version.

~~~sql
-- Chỉ là truy vấn minh họa sau khi đã tạo vector index thật.
-- vector_column trong bảng knowledge_chunks phải có index dims=4.
SELECT chunk_id, title
FROM knowledge_chunks
ORDER BY vector_distance(vector_column, '[0.1,0.2,0.3,0.4]')
LIMIT 5;
~~~

**Không chạy nếu chưa có schema/index phù hợp**. Vector dimension phải nhất quán với model embedding và index (ví dụ 768, 1024 hoặc 1536); search quality phụ thuộc metric, recall@k, index algorithm, chunking, filters, latency và memory. Search semantically similar không tự đảm bảo câu trả lời chính xác hay an toàn; RAG còn cần source verification và access control theo tenant.

### 9.2. Columnar/OLAP

**Columnar engine** thích hợp truy vấn tổng hợp trên số lượng lớn bản ghi khi chỉ cần một vài cột, ví dụ dashboard doanh số theo vùng/khung giờ. So sánh:

- **Wide table**: key lookup và ingest metadata.
- **Time series**: điểm đo theo timestamp, tags/fields, aggregation theo cửa sổ.
- **Columnar**: scan/aggregate theo cột, partition pruning.
- **Compute/LDPS**: ETL, batch SQL/Spark hoặc OLAP resource groups.

Mua thêm engine không khiến SQL dạng SELECT không có filter trên wide table tự biến thành OLAP nhanh; dữ liệu phải được mô hình hóa/index/partition đúng và engine cần tài nguyên.

### 9.3. Spatial và quỹ đạo

**GanosBase** tích hợp trong LindormTable hỗ trợ các truy vấn không-thời gian như tìm xe trong một polygon, lịch sử vị trí hoặc xác định xe vào geofence theo thời điểm. Thiết kế cần chuẩn hóa:

1. Coordinate system, latitude/longitude và thứ tự trục.
2. Độ chính xác GPS, sự kiện out-of-order, timestamp/timezone.
3. Spatial/spatio-temporal index, độ rộng query window.
4. Quyền truy cập lịch sử vị trí; retention và masking PII.
5. Kết quả geofence có thể đến trễ, cần xét duplicate alerts/idempotency.

Đừng lưu tọa độ trong một cột text rồi dùng LIKE để thay thế spatial indexing ở quy mô lớn.

### 9.4. Streaming engine và message broker

**Lindorm Stream** cung cấp SQL hoặc giao diện Kafka-compatible trong điều kiện series/version. **LTS** là dịch vụ migration/CDC/index sync. **RocketMQ/Kafka managed** là hệ thống message/event độc lập. Khi yêu cầu của doanh nghiệp có **DLQ, consumer groups, ordering, exactly-once processing, retention dài**, phải kiểm tra cụ thể semantics; không suy luận “Kafka-compatible” nghĩa mọi tính năng Kafka đều tồn tại.

### 9.5. Lindorm Compute (LDPS)

**LDPS** dùng Spark API và các resource groups (ví dụ OLAP với SQL tương thích MySQL, ETL với Spark SQL) theo edition hiện hành. Use cases:

- Tổng hợp hàng tỷ records thành bảng thống kê.
- Tạo feature phục vụ ML/AI từ time series và metadata.
- Chuyển đổi dữ liệu giữa các engine hoặc đẩy sang data warehouse.
- Truy vấn analytics tương tác khi cột/partition/compute setup đúng.

Resource groups/elastic compute có thể **phát sinh phí riêng theo giờ sử dụng**. Cần giới hạn concurrency, max resources, thời gian chạy, data scan và benchmark cost per completed query.

## 10. Tích hợp Spring Boot, ECS/ACK và các giao diện kết nối

Lindorm hỗ trợ nhiều giao thức tương thích nhưng **không phải tất cả được cung cấp bởi cùng một endpoint**. Hostname/port/credentials khác nhau giữa wide table, time series, search, compute và file access. **Sao chép endpoint chính xác từ Console**; không tự lắp hostname hoặc giả định cổng MySQL 3306 dùng được cho mọi engine.

### 10.1. Bảng giao thức

| Dịch vụ | Phương án kết nối | Điều kiện |
|---|---|---|
| LindormTable | Lindorm SQL via JDBC/Go database/sql/Python DB-API | Driver và endpoint SQL đúng |
| LindormTable | HBase API hoặc HBase Shell | HBase compatibility theo version |
| LindormTable | Cassandra CQL/CQL Driver | CQL engine/interface đã bật |
| LindormTable object-like | S3-compatible API | Giao diện S3 của Lindorm, không phải bucket OSS tự động |
| LindormTSDB | JDBC/Lindorm-cli | Port, driver và schema được hỗ trợ |
| LindormTSDB | HTTP POST SQL API | Endpoint TSDB SQL, auth, TLS policy |
| LindormTSDB | OpenTSDB-compatible API | Kiểu metric/tag, retention |
| LindormSearch | SQL/Solr/Elasticsearch-compatible paths | Index và search engine đã kích hoạt |
| LDPS | Spark SQL, JDBC/compute resource groups | Resource group/compute billing |
| LindormDFS | HDFS clients/FUSE | File engine, permission và endpoint |
| Stream engine | Kafka-compatible client hoặc SQL | Stream engine activation và API constraints |

### 10.2. Java/JDBC minh họa kết nối LindormTSDB

Ví dụ mã sử dụng Java JDBC; driver cụ thể phải cài qua Maven artifact/version được Lindorm hướng dẫn:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public final class SensorReader {
    public static void main(String[] args) throws Exception {
        // Không hardcode endpoint thật hoặc password trong source.
        String url = System.getenv("LINDORM_TSDB_JDBC_URL");
        String user = System.getenv("LINDORM_USER");
        String password = System.getenv("LINDORM_PASSWORD");

        if (url == null || user == null || password == null) {
            throw new IllegalStateException("Missing Lindorm connection config");
        }
        String sql =
            "SELECT device_id, time, temperature FROM sensor " +
            "WHERE device_id = ? AND time >= ? AND time < ?";

        try (Connection conn = DriverManager.getConnection(url, user, password);
             PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setString(1, "dev-001");
            stmt.setString(2, "2026-11-29 09:00:00");
            stmt.setString(3, "2026-11-29 09:05:00");

            try (ResultSet rs = stmt.executeQuery()) {
                while (rs.next()) {
                    System.out.println(
                        rs.getString("device_id") + " " +
                        rs.getString("time") + " " +
                        rs.getDouble("temperature"));
                }
            }
        }
    }
}
~~~

**Đây là ví dụ khái niệm:** chưa bao gồm connection pooling, retry, mTLS, timeout, trace propagation hoặc timezone mapping đúng cho mọi driver. Trong Spring Boot nên dùng DataSource/client pool tương ứng với driver mà sản phẩm hỗ trợ, có **max connections, connect/query timeout và backoff**. Không dùng Spring Data JPA/Hibernate rồi giả định mọi entity mapping/SQL join của MySQL chạy giống trong Lindorm.

### 10.3. HTTP SQL API cho TSDB

Theo tài liệu 2026, **LindormTSDB HTTP SQL API** nhận **POST** tới đường **/api/v2/sql**, cổng ví dụ **8242** theo endpoint được cấp. Dùng SQL như request body, response JSON; có thể yêu cầu Basic Auth. Ví dụ sau sử dụng placeholder:

~~~bash
# Chỉ sử dụng endpoint do Console cung cấp, qua network hợp lệ.
# Đặt URL là https://... nếu instance/proxy thực hỗ trợ TLS.
# Không ghi password vào lệnh hoặc logs.
curl --fail-with-body --connect-timeout 5 --max-time 20 \
  -X POST "$LINDORM_TSDB_HTTP_URL/api/v2/sql?database=sensor_lab" \
  -H "Content-Type: text/plain" \
  --data-binary "SELECT device_id, time, temperature FROM sensor LIMIT 5"
~~~

Nếu instance bật authentication, hãy dùng cơ chế cấp credential đã được platform team duyệt. **Không khuyên dùng public HTTP endpoint không mã hóa** để gửi tài khoản/dữ liệu thật. Tài liệu lưu ý **single-node Lindorm instances không hỗ trợ HTTP SQL API**; dùng JDBC/CLI khi phù hợp.

### 10.4. Kết nối qua ECS/ACK không giống kết nối từ laptop

- Client ECS/ACK trong **cùng VPC/region** và thuộc whitelist có thể dùng **private endpoint**, giảm nhu cầu public network.
- Laptop ngoài VPC cần VPN/CEN/network gateway được duyệt hoặc public endpoint có ACL/TLS; đừng mở rộng whitelist.
- Kubernetes Pod IP, ENI, SNAT egress IP có thể khác IP của node; phải xác minh **địa chỉ nguồn thực** theo mạng đang dùng.
- RDS/OSS/MSE/ACR dùng **đường kết nối/quyền riêng**; việc Pod kết nối Lindorm không chứng minh các dịch vụ khác đã có quyền.
- Tạo connection pool hợp lý: HPA scale 10→500 Pods mà mỗi Pod mở 100 connections có thể quá khả năng proxy/engine.

## 11. Ingestion và đồng bộ đa mô hình với LTS

**Lindorm Tunnel Service (LTS)** là thành phần data ecosystem dùng cho **full migration, incremental synchronization, CDC, data lake archiving, cross-cluster replication, backup/restore** theo khả năng phiên bản.

### 11.1. Dòng dữ liệu tham chiếu

~~~mermaid
flowchart LR
    RDS["RDS/MySQL\nsource of truth"] --> OUT["Outbox / CDC / event bus"]
    OUT --> ING["Ingestion workers\nvalidate, dedupe"]
    ING --> WT["LindormTable\nentity metadata"]
    ING --> TS["LindormTSDB\ntelemetry"]
    WT -->|"WAL + LTS"| IDX["LindormSearch\nsearch index"]
    WT -->|"LTS/compute"| OLAP["LDPS/columnar\nanalytics"]
    TS -->|"downsample/ETL"| OLAP
    WT --> BAK["Backup / external storage"]
    OBS["Lag, DLQ, validation metrics"] -.-> ING
    OBS -.-> IDX
~~~

**Không nhất thiết dùng LTS cho mọi mũi tên.** RDS→Lindorm phải dùng pipeline/connector được hỗ trợ hoặc viết ingestion service; LindormTable→LindormSearch thường dùng LTS/SearchIndex; time series ingestion có thể dùng JDBC/TSDB SDK. Cần thiết kế data contracts cho từng đường.

### 11.2. Full sync + incremental sync

Đối với migration từ HBase hoặc các nguồn khác:

1. Chọn source/destination và tài nguyên network.
2. Kiểm tra schema compatibility, character encoding, primary keys và version semantics.
3. Chạy **full backfill** dữ liệu lịch sử.
4. Chạy **incremental CDC** cho thay đổi khi backfill đang diễn ra.
5. Xác minh **watermark/lag**, idempotency, row counts hoặc checksum theo sampling.
6. Đóng vùng sai khác và thử read-only queries ở đích.
7. Cutover một phần traffic; giữ rollback window.
8. Sau khi xác nhận ổn định mới dừng source/job cũ theo phê duyệt.

**Quan trọng:** job báo Completed không chứng minh số record đầy đủ nếu còn late events, skipped rows hoặc mapper lỗi. Cần **data validation** ở cấp business key, time ranges và aggregation, không chỉ so tổng GB.

### 11.3. Exactly-once không tự xuất hiện

Đường RDS→outbox→queue→Lindorm thường có thể **giao event ít nhất một lần**; retry sẽ tạo duplicate nếu không kiểm soát. Thiết kế:

- Event mang **event_id, source_version, tenant_id, occurred_at**.
- Idempotent write dựa trên khóa ổn định.
- Thứ tự theo entity/partition key khi cần.
- Dedupe/idempotency window đủ dài cho retry/backfill.
- **Dead-letter/quarantine** cho event không hợp schema, sai timestamp, vi phạm security.
- Monitoring về **lag, failed events, retry count, target row mismatches**.

Nếu một record cập nhật nhiều lần trong một giây, dùng event version/sequence thay vì chỉ timestamp độ phân giải giây để giải quyết thứ tự.
## 12. Hot–cold separation, TTL và chính sách vòng đời dữ liệu

Một ưu thế của Lindorm là tách dữ liệu **hot** (được đọc/ghi thường xuyên) khỏi **cold** (lịch sử ít truy cập) và nén theo engine. Tuy nhiên **tiering không đồng nghĩa xóa dữ liệu**, và TTL không đồng nghĩa lưu vào cold storage.

| Cơ chế | Tác động | Dùng khi |
|---|---|---|
| **TTL** | Dữ liệu hết tuổi sẽ không còn được duy trì/được dọn theo chính sách | Chỉ cần giữ dữ liệu 30/90 ngày |
| **Hot–cold boundary** | Dữ liệu quá cũ được đưa về storage tier rẻ hơn nhưng vẫn có thể query | Giữ 2 năm nhưng chỉ 30 ngày gần nhất cần latency thấp |
| **COMPRESSION** | Nén data làm giảm storage và network I/O | Dữ liệu lớn, có pattern nén tốt |
| **Partition interval** | Chia dữ liệu thành partitions phục vụ pruning/lifecycle | Time-series ghi liên tục |
| **VERSIONS** | Giữ nhiều bản một cell/row theo semantics wide-table | Cần một số revision của metadata |
| **Downsampling** | Chuyển số liệu chi tiết thành số liệu tổng hợp | Metrics dài hạn không cần từng điểm |
| **Backup/Archive** | Bản sao phục hồi khi có xóa nhầm/sự cố | Disaster recovery/compliance |

### 12.1. Hot/cold của LindormTable

Ví dụ theo tài liệu LindormTable SQL, một bảng có thể dùng thuộc tính **CHS** để xác định boundary theo **giây**; **CHS_L2** chọn tier COLD:

~~~sql
-- Chỉ dùng khi instance đã bật cold/capacity storage.
CREATE TABLE telemetry_archive (
  tenant_id VARCHAR NOT NULL,
  event_id VARCHAR NOT NULL,
  created_at TIMESTAMP,
  payload VARCHAR,
  PRIMARY KEY (tenant_id, event_id)
) WITH (
  COMPRESSION='ZSTD',
  CHS='2592000',
  CHS_L2='storagetype=COLD'
);
~~~

Ví dụ minh họa dùng boundary 30 ngày (2.592.000 giây). Khi dùng **timestamp ghi của row**, bản ghi được phân tier theo thời điểm row write/update; nếu muốn theo **business event_time** thay vì write time, phải dùng thuộc tính **CHS_COLUMN** ở version hỗ trợ và cột thời gian nằm đúng vị trí/kiểu trong primary key.

**Bối cảnh áp dụng:** tính năng hot/cold dựa trên timestamp và custom time column có điều kiện version và storage type; với SQL custom time cần **LindormTable 2.4.3+**, cột thuộc primary key nhưng không phải cột đầu, kiểu BIGINT hoặc TIMESTAMP theo tài liệu.

### 12.2. Di chuyển không diễn ra ngay tại ranh giới

Dữ liệu thường được ghi vào hot tier trước; **compaction** di chuyển rows đủ già vào cold tier **bất đồng bộ**. Nếu vừa đổi boundary, có thể cần chờ compaction và metric storage thay đổi sau đó. Lệnh major compaction thủ công có thể tăng I/O và ảnh hưởng latency; **không chạy hàng loạt trên production chỉ để nhìn thấy chi phí giảm ngay**.

**LindormTSDB** còn có chính sách cold data archiving theo database; trong tài liệu có cảnh báo dữ liệu đã chuyển sang cold storage **không thể tự đưa trở lại hot** theo cách của engine này. Ngược lại, một số quy trình LindormTable có thể chuyển cold→hot qua thay policy và compaction. **Không áp dụng nhầm hành vi giữa hai engines**.

### 12.3. Cold storage không phải kho lưu không giới hạn hiệu năng

Cold/capacity storage có giá thấp hơn nhưng **random reads và range scans** có thể chậm hơn hot tier rõ rệt. Khi người dùng mở dashboard 2 năm lịch sử thô:

- Nếu phần lớn dữ liệu ở cold, query p95 có thể tăng.
- Nếu không giới hạn time range, index/compute có thể phải scan nhiều.
- Khi backfill dữ liệu cũ, storage movement và compaction có thể cạnh tranh I/O.
- Một update vào cold row có thể tạo phiên bản mới nằm lại hot.
- **TTL hết hạn vẫn là xóa dữ liệu**, không phải tự động archive; backup là lớp khác.

**Thiết kế ví dụ:** số liệu sensor thô 14 ngày hot, 180 ngày cold, aggregate 1 phút 2 năm; cần xác định **lưu aggregate trong engine nào**, cơ chế downsample và đối soát đúng retention/compliance.

## 13. Tính nhất quán và giới hạn transaction của đa mô hình

Trong RDS/MySQL, ứng dụng thường dựa vào transactions để cập nhật orders, payment, inventory cùng một cách nhất quán. Với Lindorm, **đừng giả định một distributed transaction xuyên LindormTable, TSDB, SearchIndex và vector engine** được cung cấp chỉ vì chúng nằm trong một instance.

### 13.1. Những ranh giới cần kiểm tra

| Ranh giới | Vấn đề | Cách ứng dụng xử lý |
|---|---|---|
| App → LindormTable | UPSERT timeout nhưng ghi có thể đã thành công | Retry idempotent, xác minh sau timeout |
| LindormTable → SearchIndex | Index lag / eventual consistency | Read-after-write bằng primary key hoặc consistency option đã verify |
| RDS → event → Lindorm | Hành vi ít nhất một lần, có trễ | Outbox/CDC, dedupe, watermark |
| TSDB → rollup | Downsample chưa cập nhật | Gắn as-of timestamp/freshness vào dashboard |
| Lindorm → OSS backup | Backup point/sync lag | RPO/RTO đo bằng restore drill |
| Multi-zone/cross-region | Failover/replication lag | Kiểm tra data consistency contract |

**Không gọi một UPSERT đã ack là cả hệ thống đã đồng bộ**: một index/materialized view có thể chưa nhìn thấy event mới. API hiển thị dữ liệu theo user phải chọn contract:

- **Strong read cho profile hiện tại** → direct lookup bằng khóa chính.
- **Search khám phá** → chấp nhận index lag trong một SLO cụ thể.
- **Báo cáo dashboard** → công bố snapshot timestamp và freshness.
- **Giao dịch đặt hàng** → xác nhận trong RDS/PolarDB trước, sau đó publish/read model async.

### 13.2. Mô hình consistency theo dữ liệu

~~~mermaid
flowchart TB
    TX["RDS order transaction\ncommit"] --> OUT["Outbox event"]
    OUT --> QUEUE["Event bus / queue"]
    QUEUE --> PROJ["Projector: idempotent"]
    PROJ --> WT["LindormTable read model"]
    WT --> LTS["LTS incremental indexing"]
    LTS --> IDX["LindormSearch"]
    API["Customer API"] -->|"Order confirmed"| TX
    QUERY["History/search API"] -->|"Eventually consistent"| IDX
    QUERY -->|"Specific ID read"| WT
~~~

Cần thiết kế lỗi sau commit RDS nhưng trước publish event bằng outbox, retries hoặc CDC. Nếu read model trễ, hiển thị trạng thái pending/cập nhật chậm; không được tự tạo một giao dịch mua hàng mới vì query index chưa thấy đơn.

## 14. Tạo instance: region, network, engines, storage và quyền

### 14.1. Checklist trước khi tạo

| Thành phần | Quyết định | Nếu sai |
|---|---|---|
| Account/billing | Pay-as-you-go hoặc subscription, budget owner | Phát sinh phí tài nguyên ngay sau tạo |
| Region/zone | Đặt gần ECS/ACK và RDS/OSS | Trễ mạng, cross-region traffic, unsupported engine |
| Product series | Lindorm, Lindorm New Edition, trial/legacy | Không có engine hoặc SLA mong muốn |
| Type | **Production** hay **Test** | Test không bảo đảm SLA |
| Engines | Table, TSDB, Search, LTS, Compute, Vector | Thiếu feature; mua thừa engines không dùng |
| Nodes/instance specs | CPU/RAM per engine, số nodes, quota | P99 cao, OOM/throttling hoặc phí quá lớn |
| Storage | Standard/Performance/Capacity/ESSD theo series | Giá/latency không phù hợp |
| VPC/vSwitch | Cùng vùng và network ECS/ACK, available IP | App không kết nối private endpoint |
| Whitelist | Chỉ client CIDRs/IPs cần thiết | Connection timeout/403 hoặc mở quá rộng |
| TLS/TDE | Encryption in transit/at rest được hỗ trợ | Rủi ro lộ dữ liệu |
| Identity | RAM role quản cloud, user DB/engine cho app | Quyền quá rộng hoặc không đăng nhập được |
| Observability | Metrics/logs/alerts, backup policy | Không phát hiện lag/disk/capacity |
| DR | Multi-zone, backup/restore, cross-region nếu cần | Mất dữ liệu khi sự cố |
| Cleanup | Ai có quyền release/test resources | Instance còn tính phí sau lab |

### 14.2. Các bước Console ở mức khái quát

1. Vào **Alibaba Cloud Lindorm Console → Instances → Create**.
2. Chọn **region/zone, product series/instance type, billing**, đồng thời đọc tính năng tương ứng.
3. Chọn **VPC và vSwitch**; nếu ECS/ACK cùng VPC, ưu tiên nội bộ để giảm public exposure.
4. Chọn **engine(s)** thật sự cần, số nodes và sizing thử nghiệm theo capacity.
5. Chọn storage type và capacity; không mặc định có thể chuyển type không gián đoạn.
6. Đọc giá/giới hạn, xác nhận người sở hữu ngân sách trước khi tạo.
7. Chờ trạng thái Running; xem **Cluster Management/Endpoints** và địa chỉ SQL/TSDB/Search thực được cung cấp.
8. Tạo tài khoản/whitelist, kiểm tra network và connect bằng client phù hợp.
9. Tạo table demo, ingest dữ liệu giả, xác minh metrics và permission.
10. Thiết lập backup/DR/alerts trước khi dùng production; theo dõi bill và resource utilization.

**Không dùng hướng dẫn có endpoint mẫu làm bằng chứng hostname thực.** Endpoint khác nhau giữa engine/gói/vùng, và có thể có private/public proxy riêng.

### 14.3. Whitelist và VPC

Tài liệu Lindorm 2026 nêu instance chặn truy cập ngoài theo mặc định và cần **client IP whitelist** trước khi kết nối. Trong môi trường ECS cùng VPC, chọn IP nguồn nội bộ; trong ACK có ENI/Pod networking cần xác minh nguồn theo chế độ. Không đặt **0.0.0.0/0** để chữa lỗi kết nối, vì whitelist quá rộng có thể cho phép truy cập từ nơi không mong muốn nếu network public được bật.

Kiểm tra từng lớp:

- **VPC/route:** client tới Lindorm endpoint đúng region/network.
- **Whitelist:** egress source IP/CIDR thực đã được allow.
- **Security Group/ACL:** outbound/inbound theo thiết kế.
- **Engine endpoint/port:** đúng LindormTable SQL hay TSDB HTTP/SQL.
- **Authentication:** username/password và quyền DB/table.
- **TLS/CA:** client trust store, hostname validation và policy.
- **Latency/timeout:** NAT/VPN/CEN, DNS và connection pool.

## 15. Bảo mật và quản lý identity

### 15.1. Ba lớp quyền độc lập

1. **RAM/IAM cloud administration:** tạo/sửa/release Lindorm instance, mua storage/nodes, quản whitelist/billing.
2. **Database/engine permissions:** thực thi SQL, đọc/ghi bảng/index/namespace đúng phạm vi; quyền READ/WRITE/ADMIN/TRASH theo LindormSQL tương ứng.
3. **Workload identity và secret management:** Spring Boot/ACK hoặc ETL job nhận credentials của mình qua secret manager/STS tích hợp khi hỗ trợ; không được thừa hưởng quyền admin cloud chỉ để query bảng.

Một RAM role có quyền xem Lindorm instance **không đương nhiên là tài khoản SQL đọc được mọi bảng**. Ngược lại user DB có quyền SELECT không được tự release cloud instance.

### 15.2. Mạng và encryption

- Bật **SSL/TLS** cho kết nối khi engine/proxy hỗ trợ; cài CA và kiểm tra hostname.
- Lindorm có **TDE** (một số tính năng được tài liệu đánh dấu beta); kiểm tra engine, edition, quy trình KMS key lifecycle và chi phí.
- Nếu backup dữ liệu sang **OSS**, bucket phải private, bật encryption/retention/audit phù hợp; không cấp public-read.
- Không ghi AccessKey, password, database token, vector data nhạy cảm vào source, Dockerfile, image layer hoặc logs.
- Search index, vector index và backups **đều là bản sao dữ liệu**: áp dụng policy xóa/retention/privacy tương ứng.
- Dùng logs/audit/ActionTrail theo khả năng, định nghĩa owner và quy trình rotate credentials.

### 15.3. Tenant isolation và dữ liệu nhạy cảm

Một API cho nhiều khách hàng phải luôn đưa **tenant_id** vào mọi truy vấn/permission boundary. Không tin query do user gửi nguyên văn rồi nối vào SQL/search expression. Trong Spring Boot:

- Validate tenant từ auth context, không lấy tenant_id tùy ý từ request body.
- Dùng prepared statement hoặc safe query builder với tham số được phép.
- Giới hạn page size, time ranges, query complexity và regex/full-text queries.
- Gắn rate limit, quota và log audit theo tenant.
- Không hiển thị stack trace/DB endpoint/internal tenant keys ra Internet.

**Vector search không phải ngoại lệ:** nếu dữ liệu của tenant A và B dùng một index, truy vấn similarity phải áp **tenant filter** theo đúng index strategy; nếu không có isolation, search có thể trả chunks của tenant khác.

## 16. Backup, HA, multi-zone và DR

Lindorm dùng shared distributed storage và có thể triển khai **multi-zone** theo điều kiện sản phẩm. Nhưng HA (chịu lỗi node/zone) không thay thế backup (khôi phục sau DELETE nhầm, thao tác phá hủy hoặc corruption logic).

### 16.1. Những thứ cần bảo vệ

| Rủi ro | Cơ chế cần cân nhắc | Kiểm tra |
|---|---|---|
| Hỏng một node | Engine replication/HA | Recovery và p95 latency |
| Mất một zone | Multi-zone deployment nếu khả dụng | Replica placement, switch/failover |
| Xóa nhầm bảng | Backup/restore | Có bản restore được trước DELETE |
| Bản ghi sai do app bug | Point-in-time hoặc selective recover theo capability | Có event/audit để xác định target |
| Search index hỏng | Rebuild/backfill từ primary data | LTS lag, index completeness |
| Dữ liệu đa engine không đồng nhất | Consistent snapshot/watermarks theo từng pipeline | Check business invariants |
| Mất region | Cross-region replication/backup & app DR | RPO/RTO diễn tập |
| Credential bị chiếm | Least privilege, audit, backup isolation | Xem quyền xóa và khả năng phục hồi |

### 16.2. LTS backup và restore qua OSS

Tài liệu Lindorm nêu hỗ trợ backup/restore cho **LindormTable**, có thể lưu backup vào **Alibaba Cloud OSS** qua dịch vụ data ecosystem/LTS và có full backup định kỳ + incremental synchronization theo cấu hình. Nhưng:

- Không coi bật backup cho **LindormTable** là **backup tự động tất cả TSDB, Search, Vector, Stream và LDPS**; xem scope engine/task.
- Backup mới tạo chưa đồng nghĩa restore đã kiểm thử.
- Data/log retention và RPO thực phụ thuộc frequency/incremental lag và store hợp lệ.
- OSS bucket/key/permission/region cần bảo mật và tương thích.
- Một số index có thể rebuild từ source; không dùng index như backup primary data.
- Nếu cần khôi phục xuyên vùng, phải kiểm tra khả năng restore destination và những thành phần cần tái tạo.

### 16.3. Mô hình DR đa engine

~~~mermaid
flowchart LR
    APP["ACK/ECS application Region A"] --> WT["LindormTable primary"]
    APP --> TS["LindormTSDB primary"]
    WT --> LTS["LTS backup/sync"]
    TS --> POLICY["Backup/replication policy theo engine"]
    LTS --> OSS["OSS/private backup storage"]
    POLICY --> OSS
    OSS --> REC["Restore Region B có điều kiện"]
    REC --> VERIFY["Business validation"]
    VERIFY --> CUT["Controlled app cutover"]
~~~

**Không giả định đồng thời toàn bộ dữ liệu wide table và TSDB được snapshot chính xác ở cùng một timestamp**. Hệ thống nghiệp vụ có thể cần **event watermark hoặc source transaction ID** để tái đồng bộ sau DR; các read models có thể được xây dựng lại khi source of truth vẫn tồn tại.

### 16.4. Runbook restore an toàn

1. Phân loại sự cố (mất index, xóa bảng, mất instance, region down).
2. Chọn backup set/replication point thuộc phạm vi engine cần cứu.
3. Tạo môi trường **isolated restore** có budget/permissions.
4. Kiểm tra schema, row count, sampled checksums, time-series windows, tenant boundaries.
5. Rebuild index/compute outputs nếu cần.
6. Đối soát events/writes đã xảy ra sau thời điểm restore; không trỏ traffic ngay.
7. Đo RTO/RPO từ diễn tập, xác minh application SLO và dependency.
8. Sau approval mới chuyển endpoint/traffic; giữ rollback target và cleanup có kiểm soát.
## 17. Tính phí Lindorm: node, storage, compute và dịch vụ cộng thêm

Lindorm **không có giá bằng 0 chỉ vì một engine đang idle**. Tùy series/edition và billing method, chi phí có thể gồm **fixed fee, node type, node memory, storage, compute resource groups, LTS, backups và data transfer**. Giá/đơn vị cụ thể phải lấy từ **Lindorm Console/Billing Management** của region/account hiện hành.

### 17.1. Các hạng mục theo tài liệu Billing 2026

| Hạng mục | Cơ sở tính phí/thứ cần hỏi | Cách kiểm soát |
|---|---|---|
| **Fixed fee** | Quản lý master/control node | Xem từng series |
| **Node type fee** | Loại instance và số nodes của engine | Right-size, tách workload, benchmark |
| **Node memory fee** | GiB RAM theo loại node/engine | Theo dõi cache, GC, memory use |
| **Storage fee** | Loại storage, dung lượng được cấu hình hoặc sử dụng theo model | Hot/cold/TTL/compression đúng nhu cầu |
| **Compute engine elasticity** | Tài nguyên LDPS/OLAP/ETL thực dùng, có thể theo giờ | Resource group quota, timeout/max spend |
| **LTS** | Số nodes/spec/engine được bật, sync tasks | Chỉ bật pipeline cần thiết |
| **LTS backup storage** | Dung lượng backup theo series | Retention/backup lifecycle |
| **Capacity/cold storage** | Tier rẻ hơn hot, nhưng có tradeoff latency | Chọn boundary theo truy vấn |
| **Public/network egress** | Truy cập ngoài region/VPC, data movement | Đặt gần app, dùng private network |
| **Monitoring/SLS/OSS** | Giám sát/log/backup ngoài Lindorm | Retention, sampling, quota |
| **Resource phụ thuộc** | ACK/ECS/ALB/NAT/OSS/queues để ingest hoặc query | Tách cost-center |

**Pay-as-you-go** thường phù hợp lab hoặc tải chưa ổn định, trong khi **subscription** phù hợp cluster production chạy lâu khi có chính sách chiết khấu. Đừng kỳ vọng tắt ứng dụng ECS/ACK sẽ ngừng Lindorm instance billing; tài nguyên Lindorm vẫn tồn tại.

### 17.2. Mô hình chi phí tham chiếu

\[
C_{\mathrm{total}} =
C_{\mathrm{fixed}} +
C_{\mathrm{nodes}} +
C_{\mathrm{storage}} +
C_{\mathrm{compute}} +
C_{\mathrm{LTS/backup}} +
C_{\mathrm{network/observability}}
\]

**Không phải công thức đơn giá chính thức**: mỗi thành phần cần nhân đơn giá theo region, series, storage type, billing period và entitlement thực tế.

Để so sánh **RDS + Redis + Elasticsearch + TSDB** với **Lindorm**, lập bảng TCO bao gồm **phí cloud**, **chi phí đồng bộ dữ liệu**, **nhân sự vận hành**, **hệ quả sự cố**, **tiêu chí latency/correctness**. Multi-model chỉ đáng nếu tổng lợi ích lớn hơn mức phức tạp mới và khả năng lock-in.

### 17.3. Ví dụ định lượng giả định

Giả sử 10 TB telemetry/năm trong đó 10% dữ liệu nằm hot (1 TB) và 90% cold (9 TB), không tính nén và overhead index:

- Đơn giá hot giả định **0,10 USD/GB-tháng**.
- Đơn giá cold giả định **0,025 USD/GB-tháng**.
- Sử dụng quy ước 1 TB = 1.000 GB trong ví dụ.

| Phương án | Phí lưu trữ minh họa |
|---|---:|
| Toàn bộ hot: 10.000 × 0,10 | **1.000 USD/tháng** |
| Phân tầng: 1.000 × 0,10 + 9.000 × 0,025 | **325 USD/tháng** |
| Chênh lệch lý thuyết | **675 USD/tháng** |

Đây là **bài toán giả định**, không phải báo giá Lindorm. Thực tế cần cộng node fees, index/WAL, file replication, compression, backup, query cold/compute và retention. Nếu toàn bộ dashboard thường xuyên đọc 9 TB cold, latency và compute có thể tốn hơn phần storage tiết kiệm.

### 17.4. Đặt guardrail

- Budget alerts cho **engine nodes, compute groups, LTS tasks, storage và OSS backups**.
- Quota hoặc giới hạn job/song song/scan size cho ETL.
- Dự báo storage theo ingest/day, compression, TTL và growth.
- Dùng query templates có LIMIT/time range để tránh scan vô hạn từ API.
- Tách testing khỏi production theo product series và budget owner.
- Sau lab, **release instance pay-as-you-go của lab** nếu được phép; kiểm tra backup/OSS/LTS còn phí.

## 18. Capacity planning và benchmark đa engine

### 18.1. Tập metrics tối thiểu

| Engine | Chỉ số cần đo | Rủi ro thường gặp |
|---|---|---|
| LindormTable | p50/p95/p99 read/write latency, QPS, scan bytes, hotspots, shard size | Khóa lệch, scan, compaction |
| LindormTSDB | Samples/sec, active series, tag cardinality, query range, compression | Index bloat, unbounded time scan |
| LindormSearch | Search p95, index QPS, shard count, heap, index lag | Search quá tải hoặc stale data |
| LTS | Full backfill progress, incremental lag, retry/error, sync throughput | Backfill không kịp, duplicates |
| Vector | Query recall@k, topK, QPS, index memory/build, update freshness | Recall thấp hoặc index quá lớn |
| Columnar/LDPS | CPU/memory resource groups, scan bytes, query duration, failed tasks | ETL tranh resources, phí cao |
| LindormDFS | Hot/cold bytes, disk usage, IOPS, tier movement, compaction | Cold queries chậm, thiếu storage |
| Network | TCP connect latency, retransmits, DNS, whitelist | Timeout dù app healthy |
| Business | Success rate, dashboard freshness, orders/telemetry matching | Dữ liệu khác nhau giữa sources |

Không dùng một lần query SELECT với 10 rows để quyết định production capacity. Cần workload generator với quy mô và **distribution thực** (hot keys, query fan-out, event time, number of tags), sau đó đo trước/sau thay cấu hình.

### 18.2. Benchmark phải tách ingest và read workloads

Một bài thử nên có các pha:

1. **Baseline:** ghi 100.000 rows giả theo 1.000 devices; đo write p95 và engine utilization.
2. **Key lookup:** đọc 10.000 IDs thực tế, so p99 và cache hit.
3. **Time-range query:** lọc 5 phút/1 giờ/7 ngày, so CPU/I/O.
4. **Concurrent search:** chạy filter/text khi LTS đang ingest để đo index lag.
5. **Backfill:** nạp 1 triệu records cũ, kiểm tra chênh lệch query latency.
6. **Compaction/tiering:** theo dõi ảnh hưởng khi dữ liệu chuyển từ hot sang cold trong window dài hạn.
7. **Scale one engine:** tăng nodes của engine đang nghẽn nếu budget cho phép; so kết quả.
8. **Failure test sandbox:** mô phỏng timeout/stop một ingest worker, đo khả năng retry và reconciliation.

Chỉ thực hiện các phép thử có quota/safety trong **sandbox**, không cố tình stress production.

### 18.3. Capacity theo truy vấn, không chỉ số bytes

Hai dataset 10 TB có chi phí khác nhau:

- 10 TB có các truy vấn theo key, cold 90%, retention rõ → khá phù hợp tiering.
- 10 TB với 1 triệu search requests/phút trên toàn bộ lịch sử → cần search/compute/index resources lớn.
- 10 TB với 100 triệu unique tags → TSDB index có thể là bottleneck.
- 10 TB gồm binary objects lớn → cân nhắc OSS thay vì ép mọi object thành row value.

Do đó sizing bắt đầu từ **truy vấn, throughput, latency, cardinality, retention, data freshness và DR**, sau mới chọn engine capacity.

## 19. Quan sát, cảnh báo và xử lý sự cố

### 19.1. Dashboard vận hành

Hệ thống cần theo dõi Lindorm engine metrics và cả **ứng dụng nhận kết quả**:

- **Service health:** instance Running, engine nodes healthy, error/restart rates.
- **Latency:** p50/p95/p99 của SQL GET/UPSERT/TSDB query/search.
- **Storage:** hot/cold bytes, growth rate, compaction queue, quota.
- **Data movement:** LTS lag, full-sync task failures, index document count.
- **Availability:** connection errors, whitelist/SSL failures, DNS, VPC.
- **Business integrity:** số event đúng, latest timestamp, tỷ lệ mismatch với RDS, tenant isolation.
- **Cost:** node/compute/backup bills, CPU idle nhưng instance vẫn billed.

### 19.2. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Không kết nối được engine | Client IP ngoài whitelist/VPC sai | VPC route, egress IP, whitelist |
| Connection refused/timeout | Sai endpoint/port, network/SG, engine chưa bật | Console endpoints và engine status |
| Authentication failed | Sai username/password hoặc database permissions | User roles, secret rotation |
| SQL syntax error | Dùng SQL MySQL không hỗ trợ, engine version cũ | Lindorm SQL/TSDB syntax + version |
| CREATE TABLE TSDB lỗi primary key | Single-node instance limitation | Instance type/version, schema |
| Rows bị ghi đè bất ngờ | UPSERT cùng khóa, event đến muộn | Key và version policy, idempotency |
| Search không thấy row vừa ghi | LTS index lag/eventual consistency | LTS metrics, direct primary-key read |
| Search mất dữ liệu lịch sử | Index chưa full backfill hoặc mapper sai | Build task, counts/checksum |
| Query RPS giảm mạnh | Scan không filter, hotspot, compaction | Execution plan, shard distribution |
| TSDB memory tăng | Tags quá high-cardinality | Series cardinality, tag design |
| Dữ liệu biến mất sau vài ngày | TTL cấu hình nhầm đơn vị | Database TTL/row TTL và retention |
| Cold query rất chậm | Time-range quá rộng, cold tier I/O | Query window/partition/compute |
| Vector search chất lượng kém | Sai dimension/index/metric hoặc embeddings | Index schema, recall@k |
| Java app query chậm | Pool vượt capacity, no timeouts, retries storm | Connections, saturation, traces |
| Instance bị tính phí dù không query | Nodes/storage vẫn tồn tại | Billing và instance inventory |
| Rebuild index thất bại | LTS không bật/không đủ quota hoặc mapping lỗi | Task logs, engine capacity |
| DR restore thiếu dữ liệu | Backup chưa bao trùm tất cả engines | Backup scope, watermark, RPO |

### 19.3. Thứ tự điều tra hiệu quả

1. Xác nhận **instance ID, region, series, engine, version và endpoint**.
2. Kiểm tra tình trạng engine/nodes, VPC/DNS/whitelist/auth.
3. Xem **query pattern, key, filter/time range**, execution plan và kết quả.
4. Nếu search stale, kiểm tra source wide table trước, rồi LTS lag/index backfill.
5. Nếu TSDB sai thời gian, kiểm tra **timezone, timestamp unit, partition, TTL**.
6. Nếu latency tăng, xem engine CPU/memory, cache, compaction, storage tier và concurrency.
7. Nếu phí cao, tách **node/storage/LTS/compute/backup** để xác định nguồn.
8. Sửa một lớp tại một thời điểm, benchmark lại và ghi change record.

**Không mở rộng toàn bộ whitelist, tắt TLS, xóa index hoặc tăng toàn bộ node count** như phản xạ đầu tiên khi gặp timeout. Những cách này có thể làm lộ dữ liệu hoặc tăng phí mà không chữa đúng nguyên nhân.

## 20. Migration, backup dữ liệu nguồn và khả năng rollback

### 20.1. Nguồn dữ liệu và phương án

| Nguồn | Hướng chuyển đổi | Rủi ro cần xét |
|---|---|---|
| HBase cluster tự quản | LTS full + incremental migration tới LindormTable | Version/column family, timestamp/version semantics |
| OpenTSDB/TSDB metrics | API/batch ingestion vào LindormTSDB | Tag cardinality, timezone, downsampling |
| RDS/MySQL | CDC/event projection hoặc ETL vào Lindorm | Transactional truth vs read model, no cross-db atomicity |
| Elasticsearch/Solr index | Reindex từ source dữ liệu chuẩn | Analyzer/schema/score khác nhau |
| HDFS/large files | HDFS-compatible interface/LTS/compute theo hỗ trợ | File semantics, permissions, consistency |
| Time-series từ Kafka | Streaming ingestion/consumer code | Duplicate, ordering, late events |
| Embeddings/vector store | Re-embed/reindex hoặc migrate vectors theo format | Model version/dimension, recall, index build |

### 20.2. Runbook cutover

~~~mermaid
flowchart TD
    INV["Inventory schema, query, IAM,\nRPO/RTO & source of truth"] --> DESIGN["Design key, TTL,\nindex and engine specs"]
    DESIGN --> BACK["Full migration / backfill"]
    BACK --> INC["Incremental sync\nwith lag monitoring"]
    INC --> VALID{"Counts, checksums,\nqueries, SLO đạt?"}
    VALID -->|Không| FIX["Repair mapping / retry\nno production cutover"]
    FIX --> INC
    VALID -->|Có| CAN["Canary read traffic"]
    CAN --> CHK{"Error, latency,\ndata freshness đạt?"}
    CHK -->|Không| BACKOUT["Rollback client reads\nto existing source"]
    CHK -->|Có| MOVE["Progressive cutover"]
    MOVE --> AUD["Monitor and retain rollback window"]
~~~

**Trình tự cần tránh:** xóa source khi LTS báo completed nhưng không chạy validation, hoặc định tuyến toàn bộ production sang index chưa backfill. Khi cần thay nguồn ghi, phải chốt chính sách **write ownership, dual-write conflicts, data reconciliation** và thời điểm chấm dứt đường sync cũ.

### 20.3. Lock-in và tính tương thích API

Lindorm hỗ trợ một số APIs HBase, CQL, S3, OpenTSDB, Solr, Kafka, Spark. **Compatible không có nghĩa binary/behavioral parity 100%**: version-specific functions, search analyzers, streaming semantics, error codes, transaction isolation và performance vẫn có thể khác. Phải có integration tests/contract tests cho các truy vấn quan trọng trước migration.

Nếu muốn giảm chi phí chuyển đổi tương lai:

- Đặt storage/engine adapter ở ứng dụng.
- Tách business data contracts khỏi Lindorm-specific SQL hints.
- Lưu schema, event format và index definition dưới version control.
- Duy trì export/backup độc lập theo yêu cầu.
- Theo dõi phiên bản engine/SDK và test khi upgrade.
- Định nghĩa rollback/exit strategy trong architecture decision record.
## 21. Bài thực hành: LindormTable + LindormTSDB cho cảm biến kho hàng

**Mục tiêu:** dùng dữ liệu giả để tạo bảng metadata trên wide table, tạo dữ liệu số đo trên TSDB, so kết quả truy vấn, thử cập nhật trùng khóa và giải thích khi nào cần SearchIndex. Không bắt buộc bật Search/Vector/Compute vì các engine này có thể phát sinh phí riêng.

### 21.1. Điều kiện an toàn và phạm vi

- Chỉ dùng **Alibaba Cloud sandbox** được phép tạo Lindorm instance hoặc instance **test** đã được cấp; không chạm production.
- Kiểm tra **product series, region, version, VPC, nodes/storage và budget**. Loại **Test** không có SLA production.
- Chuẩn bị **ECS/ACK/laptop có network hợp lệ**, whitelist IP của client, account SQL giới hạn quyền.
- Chỉ dùng ID giả **shop-lab/dev-001/dev-002**, không gửi dữ liệu khách hàng hoặc GPS thật.
- Có **lindorm-cli/JDBC client** tương thích. Nếu không có quyền mua tài nguyên, thực hiện lab trên giấy với expected results.
- Không mở **public endpoint/0.0.0.0/0** để hoàn thành bài.
- Không bật Vector/Search/LTS/Compute thêm chỉ để làm phần bắt buộc; các bước optional cần phép và dự toán riêng.

### Phần A — Thiết kế

1. Phác sơ đồ **Spring Boot trên ACK → LindormTable/TSDB**; nếu API có RDS, giữ RDS làm nguồn chuẩn của giao dịch.
2. Liệt kê query patterns: tìm một device, lấy series 60 giây, tìm tất cả devices OFFLINE.
3. Đề xuất primary key wide table và tags/fields time series; giải thích index cần thiết.
4. Định nghĩa TTL của telemetry 60 ngày, cold boundary 30 ngày theo **ngày** và policy raw/rollup của production.
5. Chọn tiêu chí hoàn thành: source có 2 devices, TSDB có 3 points, lookup và time range đúng, không lộ credentials.
6. Ghi tài nguyên và budget: số node của Table/TSDB, type, storage, backup, monitoring.

**Sản phẩm:** một sơ đồ dataflow, bảng schema, query-to-index map và cost checklist.

### Phần B — Tạo wide table trong database lab

Sau khi đúng LindormTable endpoint/engine/version và quyền:

~~~sql
-- Thực thi chỉ trong không gian/schema lab được duyệt.
CREATE TABLE IF NOT EXISTS device_profile_lab (
  tenant_id VARCHAR NOT NULL,
  device_id VARCHAR NOT NULL,
  region VARCHAR,
  firmware VARCHAR,
  status VARCHAR,
  PRIMARY KEY(tenant_id, device_id)
);

UPSERT INTO device_profile_lab
  (tenant_id, device_id, region, firmware, status)
VALUES
  ('shop-lab', 'dev-001', 'ap-southeast', '2.3.1', 'ONLINE'),
  ('shop-lab', 'dev-002', 'ap-southeast', '2.3.1', 'OFFLINE');

SELECT tenant_id, device_id, status
FROM device_profile_lab
WHERE tenant_id='shop-lab' AND device_id='dev-001';
~~~

**Expected:** một row cho dev-001, trạng thái ONLINE. Nếu câu CREATE TABLE khác về cú pháp theo engine version, đọc **CREATE TABLE reference** của instance, không thử các DDL nguy hiểm trên shared database.

### Phần C — Thử UPSERT trùng khóa

~~~sql
-- Chỉ cập nhật một row lab.
UPSERT INTO device_profile_lab
  (tenant_id, device_id, region, firmware, status)
VALUES
  ('shop-lab', 'dev-001', 'ap-southeast', '2.3.2', 'MAINTENANCE');

SELECT device_id, firmware, status
FROM device_profile_lab
WHERE tenant_id='shop-lab' AND device_id='dev-001';
~~~

**Expected:** đọc phiên bản mới nhất thấy firmware 2.3.2 và MAINTENANCE. Thảo luận: vì sao event cũ đến muộn có thể ghi đè, vì sao cần **source_version** và conditional updates trong hệ thống thật. Không suy ra dữ liệu cũ đã bị xóa khỏi mọi version nếu wide table có lưu VERSIONS.

### Phần D — Tạo database và time-series table

Chỉ chạy trong context LindormTSDB:

~~~sql
-- TTL=60 ngày, cold_boundary=30 ngày, partition_interval=7 ngày.
CREATE DATABASE sensor_lab_009
WITH (ttl=60, cold_boundary=30, partition_interval=7);

-- Chọn sensor_lab_009 trên client, rồi:
CREATE TABLE sensor_009 (
  device_id VARCHAR TAG,
  region VARCHAR TAG,
  time TIMESTAMP,
  temperature DOUBLE,
  humidity DOUBLE,
  PRIMARY KEY(device_id)
);

INSERT INTO sensor_009
  (device_id, region, time, temperature, humidity)
VALUES
  ('dev-001','ap-southeast','2026-11-29 09:00:00',27.1,61.0),
  ('dev-001','ap-southeast','2026-11-29 09:00:05',27.4,60.7),
  ('dev-002','ap-southeast','2026-11-29 09:00:00',29.1,55.2);

SELECT device_id, time, temperature
FROM sensor_009
WHERE device_id='dev-001'
  AND time >= '2026-11-29 09:00:00'
  AND time <  '2026-11-29 09:01:00';
~~~

**Expected:** hai điểm đo của dev-001. Timestamps của ví dụ cần đối chiếu timezone được trình điều khiển hiển thị. Nếu engine single-node không hỗ trợ primary key/HTTP SQL API, dùng khả năng thực có của instance hoặc làm trên giấy; không đổi lab thành production instance có phí chỉ vì thiếu feature.

### Phần E — Kiểm tra tìm kiếm đa chiều (tùy chọn)

Nếu sandbox đã có **LindormSearch + LTS + SearchIndex** được cấp:

1. Xem index mapping hiện có và xác nhận không chứa dữ liệu nhạy cảm.
2. Tạo chỉ mục cho các cột **region/status** của bảng lab theo tài liệu phiên bản.
3. Với bảng đã có dữ liệu, chạy **full index build** trước, theo dõi LTS task/lag.
4. Query các thiết bị có status OFFLINE và so với nguồn LindormTable.
5. UPSERT dev-002 thành ONLINE rồi quan sát **độ trễ biến mất khỏi search result** nếu eventual consistency.
6. Ghi expected/observed freshness; xác định cách ứng dụng làm fallback key read.

Nếu không bật SearchIndex, **không làm scan bảng khổng lồ để thay thế**: chỉ phân tích query plan trên dữ liệu lab và giải thích index cần thiết.

### Phần F — Kiểm thử âm tính an toàn

| Tình huống giả lập | Điều học được | Hành động an toàn |
|---|---|---|
| Không whitelist client IP | Connection timeout/refused | Đọc cấu hình, bổ sung IP tối thiểu khi được duyệt |
| Sai TSDB endpoint | Lỗi protocol/port | Đọc Console, không đoán hostname |
| Query TSDB thiếu time range | Rủi ro scan nhiều partitions | Thêm time window, LIMIT |
| Đưa trace ID ngẫu nhiên làm tag | Tag cardinality tăng | Thay bằng field/event index phù hợp |
| Ghi cùng key với event cũ | Latest value có thể sai | Thêm version/ordering control |
| Query search ngay sau UPSERT | Eventual consistency chưa cập nhật | Đo LTS lag, key read fallback |
| Dùng TTL 60 như 60 giây | Dữ liệu có nguy cơ bị dọn sai | Kiểm tra unit trước khi apply |
| Cold boundary nhỏ hơn nhu cầu hot | Dashboard chậm | So time range/storage tier |
| Query vector sai dims | Index/query bị từ chối hoặc kết quả sai | Xác nhận model/index dimension |

Không cố tình **xóa dữ liệu chung, dừng node hoặc thay policies của production** trong bài thực hành.

### Phần G — Cleanup và đối soát phí

1. Lưu kết quả truy vấn đã ẩn thông tin account/endpoint/password, metric p95 và schema.
2. Dừng ingest/test clients, xác nhận không ai đang sử dụng tài nguyên lab.
3. Xóa **chỉ bảng/database lab được phép sở hữu** sau khi hoàn thành audit/retention (chú ý DELETE/DROP là phá hủy dữ liệu).
4. Nếu đã tạo SearchIndex/LTS riêng cho lab, dừng job và gỡ index theo quy trình, không động vào shared tasks.
5. Nếu tạo **Lindorm instance pay-as-you-go riêng**, xác minh owner/quota rồi release theo quyền được giao.
6. Kiểm tra các chi phí còn lại: OSS backups, LTS, public networking, metrics/logs, unattached resources.
7. Ghi bill thực và các nguyên nhân chênh lệch so với dự toán.

**Tiêu chí đạt:** 2 device profiles đọc đúng, 3 sensor points được ghi và query đúng theo time window, giải thích được UPSERT/idempotency, biết lựa chọn index khi cần, kiểm tra VPC/permissions và có cleanup không làm ảnh hưởng hệ thống khác.

## 22. Tình huống kiến trúc thực tế

### 22.1. IoT kho lạnh và giao hàng

**Bối cảnh:** 100.000 cảm biến mỗi 10 giây gửi nhiệt độ/humidity; dashboard cần xem 1 giờ gần nhất, đội chất lượng cần tra cứu vi phạm nhiệt độ trong 18 tháng.

- LindormTSDB lưu raw readings và aggregate; thiết kế series/tags/cardinality.
- LindormTable giữ **device metadata, firmware, owner, threshold config**.
- Search/Index giúp tìm **các thiết bị theo region/status** nếu có truy vấn nhiều chiều.
- LDPS/analytics xử lý báo cáo lịch sử; raw cold tier theo retention.
- RDS vẫn giữ **đơn hàng, hợp đồng, thanh toán**.
- Sự kiện cảnh báo gửi qua queue/Function Compute hoặc worker theo thiết kế, có idempotency để tránh thông báo trùng.

**Rủi ro:** GPS/timestamp sai, tag cardinality, write spikes, xóa nhầm sensor dữ liệu và SLA cảnh báo khi queue lag.

### 22.2. Catalog và full-text sản phẩm

**Bối cảnh:** e-commerce quản 200 triệu sản phẩm/sự kiện metadata, cần key lookup và search theo nhãn/vùng, sau đó semantic search theo embeddings.

- LindormTable giữ dữ liệu product metadata/read model theo key.
- LindormSearch cho filter/full-text; chỉ index fields cần thiết.
- Vector engine tùy edition cho embedding-based retrieval khi đã được cấp.
- Nguồn chuẩn sản phẩm/giá vẫn là RDS hoặc hệ thống master catalog được quy định.
- Với cập nhật giá, cần chấp nhận/kiểm soát search lag; checkout đọc giá từ source of truth, không dùng index chưa đồng bộ để tính thanh toán.

**Rủi ro:** lỗi đồng bộ tạo kết quả cũ, embeddings khác model, vector tenant filters, chi phí index tăng theo số SKU.

### 22.3. Nhật ký an ninh lưu dài hạn

**Bối cảnh:** hàng tỷ application/security events, rất ít truy vấn cũ nhưng cần tra cứu forensic sau vài tháng.

- LindormTable hoặc Search engine lưu/index theo use case, TTL/compliance rõ.
- Hot 7–30 ngày cho truy vấn thường; cold tier nhiều tháng nếu được policy.
- Dùng LTS/LDPS cho ETL/archival; audit quyền xem dữ liệu.
- Với forensic evidence, cần **bảo vệ bất biến/lưu trữ theo quy định**, không xem Lindorm TTL/index là hệ thống WORM tự động.

**Rủi ro:** lưu plaintext credentials trong logs, search index chứa PII, query full-scan cold quá tốn.

### 22.4. Khi nào nên không chọn Lindorm?

Một startup chỉ có vài nghìn người dùng, RDS MySQL đã đáp ứng OLTP và Redis có hit rate cao, không có time-series/search khối lớn, thường **chưa cần** thêm cluster Lindorm. Mua một multi-model database có nhiều engines sẽ tăng chi phí và vận hành. Chỉ đưa Lindorm vào shortlist khi có **truy vấn/throughput/retention rõ ràng mà giải pháp hiện tại khó đáp ứng**, rồi benchmark trên dữ liệu đại diện.

## 23. Câu hỏi tự đánh giá

1. Lindorm là cache in-memory tương đương Redis hay NoSQL multi-model?
2. Vì sao multi-model không tự tạo distributed ACID transaction giữa RDS, LindormTable và SearchIndex?
3. LindormDFS làm gì trong kiến trúc?
4. Lindorm Tunnel Service khác Streaming Engine ở nhiệm vụ nào?
5. Khi nào chọn LindormTable thay vì LindormTSDB?
6. Tại sao thiết kế primary key quan trọng với query latency và hotspot?
7. UPSERT trên LindormTable có ý nghĩa gì khi primary key đã tồn tại?
8. Versioning của wide table có tương đương immutable audit log không?
9. Theo tài liệu 2026, điều kiện của ON DUPLICATE KEY trên LindormTable là gì?
10. Tag và field trong LindormTSDB khác nhau về index thế nào?
11. Vì sao một UUID mới cho mỗi điểm đo không nên là tag?
12. TTL của database TSDB và TTL thuộc tính wide table có cùng đơn vị không?
13. cold_boundary khác TTL thế nào?
14. Vì sao dữ liệu đủ cũ không nhất thiết được chuyển cold ngay lập tức?
15. Cold storage có phù hợp query scan liên tục với p99 thấp không?
16. Tại sao SearchIndex có thể không tìm thấy một row vừa UPSERT?
17. Muốn index dữ liệu đã tồn tại trước khi tạo index thì cần thêm bước nào?
18. Một query có WHERE region/status chạy được có chắc đã dùng SearchIndex không?
19. Khi nào cần Vector Engine và vì sao dimension phải phù hợp embedding model?
20. Tại sao một số engine chỉ khả dụng trên Lindorm New Edition hoặc version nhất định?
21. RDS nên giữ vai trò gì khi hệ thống vừa có giao dịch đơn hàng vừa có lịch sử sensor?
22. Khi Spring Boot chạy trong ACK, tại sao phải kiểm tra VPC, whitelist và secret riêng?
23. Các bước backup/DR cần phân biệt giữa LindormTable và TSDB/Search như thế nào?
24. LTS báo Completed có đủ chứng minh dữ liệu đã di chuyển hoàn chỉnh không?
25. Những phí nào tồn tại khi Lindorm instance vẫn Running nhưng traffic bằng 0?
26. Tại sao dùng multi-model không mặc định giảm tổng chi phí hệ thống?
27. Cần ghi metric nào để đo consistency/freshness của search index?
28. Một instance loại Test không có SLA production có nên dùng cho checkout production không?
29. Nếu một event 09:00 đến sau event 09:05, ứng dụng cần xử lý gì?
30. Trước khi release Lindorm instance lab, cần kiểm tra điều gì?

**Gợi ý:** (1) database NoSQL multi-model; (2) engine có consistency/pipeline riêng; (3) tầng distributed storage; (4) LTS migration/CDC/sync, stream xử lý dòng events; (5) metadata/wide rows so với measurements theo time; (6) shard/routing/hotspots; (7) ghi mới/cập nhật version theo semantics; (8) không; (9) strong consistency và version hỗ trợ; (10) tag index, field thường không; (11) index cardinality bùng nổ; (12) không, ngày vs giây; (13) di chuyển tier vs hết hạn/xóa; (14) compaction async; (15) phải benchmark, thường chậm hơn hot; (16) LTS lag/eventual consistency; (17) full backfill/index build; (18) chưa, phải xem plan; (19) similarity/RAG, dims phải khớp; (20) series/entitlement/compatibility; (21) source of truth OLTP; (22) network/engine SQL credentials độc lập; (23) không mặc định backup một engine bảo vệ mọi engine; (24) cần validation/watermark; (25) node/storage/fixed/LTS/backup; (26) index/compute/ops vẫn tính phí; (27) lag, indexed count, mismatches; (28) không; (29) version/conditional update/idempotency; (30) ownership, backup/retention, jobs, chi phí và consumers.

## 24. Tài liệu chính thức Alibaba Cloud

Những nguồn dưới đây được dùng để xây dựng ví dụ và kiểm tra chức năng. Chúng phản ánh sản phẩm **năm 2026**; **API, giá, region, engine version, product series và Console có thể đổi**, nên cần xác minh trong môi trường trước khi triển khai thật.

### 24.1. Tổng quan và series

- [What is Lindorm?](https://www.alibabacloud.com/help/en/lindorm/product-overview/product-introduction-overview) — định nghĩa multi-model, LindormDFS, các engine và kiến trúc.
- [Choose Lindorm engines](https://www.alibabacloud.com/help/en/lindorm/product-overview/select-data-engines) — wide table, time series, search, compute và streaming.
- [Lindorm product series](https://www.alibabacloud.com/help/en/lindorm/product-overview/series) — Lindorm standard, New Edition Production/Test, các engine.
- [Connect to Lindorm instance](https://www.alibabacloud.com/help/en/lindorm/getting-started/connect-to-an-instance) — giao thức, client và endpoint theo engine.
- [Create a Lindorm instance](https://www.alibabacloud.com/help/en/lindorm/getting-started/create-an-instance) — region, engine, VPC, storage và tài khoản.

### 24.2. Wide table và TSDB

- [Lindorm CREATE TABLE](https://www.alibabacloud.com/help/en/lindorm/developer-reference/the-create-table) — schema, PK, TTL, compression và version requirements.
- [Lindorm UPSERT](https://www.alibabacloud.com/help/en/lindorm/developer-reference/upsert) — trùng khóa, ghi đè và versioning.
- [LindormTable SQL drivers](https://www.alibabacloud.com/help/en/lindorm/user-guide/introduction-to-supported-sdks-in-sql) — Java JDBC, Go và Python DB-API.
- [LindormTSDB data modeling](https://www.alibabacloud.com/help/en/lindorm/user-guide/data-modeling) — tags, fields, time partition, TTL, cold boundary.
- [LindormTSDB time-series modeling](https://www.alibabacloud.com/help/en/lindorm/user-guide/time-series-data-modeling) — key/tag cardinality, SQL examples.
- [LindormTSDB JDBC](https://www.alibabacloud.com/help/en/lindorm/user-guide/use-the-jdbc-driver-for-lindorm-to-connect-to-and-use-lindormtsdb) — Java driver và kết nối.
- [TSDB HTTP SQL API](https://www.alibabacloud.com/help/en/lindorm/user-guide/http-sql-api-user-guide) — POST SQL endpoint/port và giới hạn instance.

### 24.3. Search, vector, tiering và LTS

- [Enable SearchIndex](https://www.alibabacloud.com/help/en/lindorm/user-guide/enable-the-search-index-feature) — yêu cầu LindormSearch và LTS.
- [SearchIndex properties and consistency](https://www.alibabacloud.com/help/en/lindorm/user-guide/deep-parsing-lindorm-search-index-searchindex-properties) — WAL, index sync và consistency.
- [Build full data indexes](https://www.alibabacloud.com/help/en/lindorm/user-guide/build-indexes-to-complete-full-data-synchronization) — backfill dữ liệu cũ.
- [Vector retrieval](https://www.alibabacloud.com/help/en/lindorm/user-guide/vector-search) — điều kiện engine, HNSW/IVFPQ, vector_distance.
- [Hot/cold data separation](https://www.alibabacloud.com/help/en/lindorm/user-guide/set-hot-and-cold-separation) — các engine và cơ chế tiering.
- [LindormTable timestamp-based tiering](https://www.alibabacloud.com/help/en/lindorm/user-guide/timestamp-cold-separation) — CHS, CHS_L2, compaction và latency.
- [Custom-time-column tiering](https://www.alibabacloud.com/help/en/lindorm/user-guide/use-self-defined-time-column-to-separate-data) — CHS_COLUMN và version requirements.
- [Hot/cold separation FAQ](https://www.alibabacloud.com/help/en/lindorm/user-guide/common-issues) — thời gian compaction và chuyển đổi tier.
- [Lindorm Tunnel Service overview](https://www.alibabacloud.com/help/en/lindorm/user-guide/bds-introduction) — full/incremental migration, CDC, backup/restore.

### 24.4. Bảo mật, giá và data lifecycle

- [Lindorm whitelist](https://www.alibabacloud.com/help/en/lindorm/user-guide/set-up-a-whitelist) — IP source, VPC và nguyên tắc đóng truy cập mặc định.
- [Lindorm data security](https://www.alibabacloud.com/help/en/lindorm/security-and-compliance/data-security-of-lindorm) — SSL, TDE, backup/restore và multi-zone.
- [Lindorm billing overview](https://www.alibabacloud.com/help/en/lindorm/product-overview/billing-information) — fixed/node/storage/compute/LTS fees.
- [Lindorm create/release](https://www.alibabacloud.com/help/en/lindorm/user-guide/create-and-release-instances) — IAM, VPC và thu hồi instance.
- [Lindorm capacity storage](https://www.alibabacloud.com/help/en/lindorm/user-guide/introduction-to-capacity-cloud-storage) — cold tier và tradeoff hiệu năng.

**Kết luận:** Lindorm phù hợp khi doanh nghiệp có **dữ liệu đa dạng, khối lượng lớn hoặc nhu cầu truy vấn chuyên biệt** và muốn kết hợp wide-table, time-series, search, vector/compute trong cùng hệ sinh thái. Thành công không đến từ việc bật càng nhiều engine càng tốt, mà từ **chọn engine theo truy vấn, primary key/tags đúng, index freshness có SLO, tiering/TTL rõ ràng, VPC/RAM an toàn, backup được diễn tập và tổng chi phí có kiểm soát**. Với giao dịch tài chính hoặc đơn hàng cần ràng buộc quan hệ chặt chẽ, RDS vẫn thường là nguồn chuẩn; Lindorm có thể cung cấp các mô hình đọc/lịch sử/phân tích chuyên biệt bên cạnh nguồn đó.
