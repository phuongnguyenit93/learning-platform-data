# Lựa chọn cache, document store, wide-column và search engine trên Alibaba Cloud

Một nền tảng thương mại điện tử thường có bốn kiểu truy cập dữ liệu khác nhau: đọc giá sản phẩm theo ID hàng nghìn lần mỗi giây, lưu đặc điểm sản phẩm có cấu trúc linh hoạt, ghi hàng tỷ sự kiện thiết bị, và tìm kiếm sản phẩm bằng từ khóa có xếp hạng. Dùng một cơ sở dữ liệu cho mọi nhu cầu có thể làm tăng độ trễ, chi phí, độ phức tạp lập chỉ mục và rủi ro vận hành.

Trên Alibaba Cloud, các lựa chọn tiêu biểu gồm **Tair (Redis OSS-compatible)** cho cache/key-value, **ApsaraDB for MongoDB** cho document BSON, **Tablestore Wide Column** hoặc **LindormTable** cho dữ liệu rộng theo khóa, cùng **Alibaba Cloud Elasticsearch** và **Alibaba Cloud OpenSearch** cho search/indexing. Những dịch vụ này có thể bổ sung nhau; không phải mọi hệ thống cần dùng cả sáu, và **RDS vẫn phù hợp làm nguồn dữ liệu giao dịch quan hệ**.

Bài thuộc chương **Cache và cơ sở dữ liệu NoSQL** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Nội dung liên hệ các ứng dụng Spring Boot trên ECS/ACK/Function Compute, VPC, RAM, RDS, OSS, tích hợp sự kiện, bảo mật, scaling, observability và kiểm soát chi phí.

> **Phạm vi:** tham chiếu tài liệu chính thức Alibaba Cloud công bố đến 11/2026. Region, edition, phiên bản engine, quota, backup và giá phải được kiểm tra lại trước production. Các hostname, UID, tài khoản, dung lượng và giá trong ví dụ là giả định, không phải cấu hình cấp thật. Lab chỉ thực hiện trên môi trường được ủy quyền.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **cache/key-value**, **document store**, **wide-column/wide-table** và **search engine** bằng data model và access pattern.
2. Ánh xạ từng mô hình tới **Tair, MongoDB, Tablestore, Lindorm, Elasticsearch, OpenSearch** và nhận diện trường hợp RDS vẫn là lựa chọn tốt hơn.
3. Viết workload profile gồm **read/write QPS, payload, p95/p99, consistency, TTL, data growth, availability, RPO/RTO, query shape và cost**.
4. Thiết kế **cache-aside, TTL, invalidation, chống stampede/hot key** và đo hiệu quả Tair.
5. Thiết kế document/index MongoDB, phân biệt **replica set, shard key, sharded cluster, transactions và change streams**.
6. Chọn partition/primary key/index cho wide-column, phân biệt **local/global secondary index** và search index có độ trễ.
7. Chọn search solution theo **full-text/tokenization, fuzzy, relevance, facets, log analytics** và giải thích index lag.
8. Thiết kế **canonical store + derived read models**, đồng bộ thay đổi, bảo mật, kiểm thử failure và tính TCO.

## 2. Bắt đầu từ workload, không bắt đầu từ tên sản phẩm

| Đặc điểm | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| Access pattern | Lookup key, query nested field, range scan hay full-text? | GET product ID, tìm áo màu xanh |
| Latency | p95/p99 response và deadline? | p99 dưới 20 ms |
| Dung lượng | Tổng GB/TB, record size, tốc độ tăng? | 3 TB, tăng 100 GB/tháng |
| Throughput | Reads/writes per second và burst? | 80.000 reads/s, 5.000 writes/s |
| Consistency | Có bắt buộc read-after-write hoặc multi-record transaction? | Số dư tài khoản phải đúng |
| Query flexibility | Query mới có thường xuất hiện? | Filter nhiều thuộc tính, xếp hạng |
| Data retention | TTL, multi-version, backup, xóa theo chính sách? | Telemetry giữ 90 ngày |
| Security | Private endpoint, RAM/ACL, DB user, TLS, audit? | Đơn hàng chứa PII |
| Cost | Giữ node nóng, read/write bill, storage/index copies? | Cost/1 triệu requests |

**Quan trọng:** một dữ liệu có thể xuất hiện ở nhiều kho nhưng phải xác định đâu là **source of truth**, đâu là cache, projection hoặc search index có thể tái dựng.

~~~mermaid
flowchart TB
  API["orders-api chạy ECS / ACK / FC"] --> RDS["RDS: giao dịch gốc"]
  API --> MONGO["MongoDB: catalog documents"]
  API --> TAIR["Tair: cache nóng có TTL"]
  API --> WIDE["Tablestore / Lindorm: event hoặc feed theo key"]
  RDS --> CDC["Outbox / CDC / MQ"]
  MONGO --> CHANGE["Change streams / event pipeline"]
  CDC --> SEARCH["Elasticsearch / OpenSearch"]
  CHANGE --> SEARCH
  API --> SEARCH
~~~

Hình là **một kiến trúc tham chiếu**, không phải chỉ dẫn phải mua tất cả các sản phẩm. Một ứng dụng CRUD nhỏ có thể chỉ cần RDS; thêm kho NoSQL đồng nghĩa thêm **sync lag, drift, IAM, logs, backup, on-call và chi phí**.

## 3. Ma trận so sánh bốn mô hình

| Thuộc tính | Cache/key-value | Document store | Wide-column/wide-table | Search/index engine |
| --- | --- | --- | --- | --- |
| Sản phẩm | Tair Redis OSS-compatible | ApsaraDB for MongoDB | Tablestore Wide Column, LindormTable | Alibaba Cloud Elasticsearch, Alibaba Cloud OpenSearch |
| Data model | Key → value / Redis String, Hash, List, Set, ZSet | BSON documents, embedded fields/arrays | Ordered row/partition keys, sparse attributes, time versions | Inverted index, text analyzers, columnar/vector tùy sản phẩm |
| Mẫu đọc chính | GET/SET và các cấu trúc Redis | Document ID, filter field, aggregation | GetRow/GetRange, key prefix, secondary indexes | Search words/relevance, aggregations/facets |
| Thế mạnh | Latency cực thấp, làm nhẹ database | Schema linh hoạt và query document | Dữ liệu cực lớn, high-ingest/key-oriented access | Search relevance, fuzzy, tokenize, log exploration |
| Điểm phải cân nhắc | Expire/evict, hot key, consistency | Shard key, index cost, document size | Partition skew, index coverage, consistency | Index lag, heap/shard tuning, chi phí giữ index |
| Nguồn dữ liệu gốc? | Thường không khi chỉ dùng cache | Có thể | Có thể | Thường là **read model dẫn xuất** |

**Không đồng nhất NoSQL với “không có SQL” hoặc “không có transaction”.** Tablestore và Lindorm có những giao diện SQL/index nhất định; MongoDB có atomicity cấp document và hỗ trợ transactions khi phù hợp. Nhưng chúng không mặc nhiên cung cấp đầy đủ JOIN/foreign key/ACID transaction của RDBMS.

### 3.1 Cây lựa chọn ngắn

~~~mermaid
flowchart TD
  START["Workload có đặc điểm gì?"] --> TRANS{"Giao dịch nhiều bảng, FK, ACID làm yêu cầu cốt lõi?"}
  TRANS -->|Có| RDB["RDS / PolarDB trước"]
  TRANS -->|Không| FT{"Từ khóa, relevance, fuzzy, facets là chính?"}
  FT -->|Có| ES["Elasticsearch / OpenSearch"]
  FT -->|Không| KEY{"Lookup theo key cực nhanh, dữ liệu tái tạo được?"}
  KEY -->|Có| CACHE["Tair cache"]
  KEY -->|Không| LARGE{"Rất nhiều rows, key/range/TTL và ingest lớn?"}
  LARGE -->|Có| WIDE["Tablestore / LindormTable"]
  LARGE -->|Không| DOC{"Document schema linh hoạt và nested query?"}
  DOC -->|Có| MONGO["MongoDB"]
  DOC -->|Không| TEST["PoC RDS + index rồi đo"]
~~~

Cây này chỉ chọn **ứng viên đầu tiên**. Với một sản phẩm cần nhiều access patterns, có thể dùng RDS hoặc MongoDB làm canonical và xây thêm cache/search read model. Lựa chọn cuối cần **benchmark, failure test, security review và cost model**.

## 4. Tair (Redis OSS-compatible): cache và dữ liệu nóng

**Tair (Redis OSS-compatible)** là managed service tương thích Redis protocol; có **Redis Open-Source Edition** và **Tair Enterprise Edition**. Các cấu trúc phổ biến gồm String, Hash, List, Set, Sorted Set, Stream; Enterprise có các extension tùy series. Không mặc định mọi series/version hỗ trợ mọi command hoặc data structure mở rộng.

### 4.1 Những workload thường phù hợp

| Nghiệp vụ | Key/data structure | Lưu ý |
| --- | --- | --- |
| Product detail theo ID | String hoặc Hash, product:{id} | TTL + invalidate khi cập nhật |
| Session | String/Hash với expiry | Bảo vệ token/PII và revoke |
| Rate limiting | INCR/EXPIRE hoặc Lua atomic script | Định nghĩa window và failure mode |
| Leaderboard | Sorted Set | Hot key, memory, ZSET cardinality |
| Feature flags | String/Hash | Có default khi cache không sẵn sàng |
| Queue/Stream nhẹ | Redis Stream | Durability, backlog, consumer semantics; cân nhắc MQ |

**Không mặc định dùng Tair cache làm nơi duy nhất lưu đơn hàng đã thanh toán.** Khi cache bị evict/expire/failover, phải có canonical source hoặc yêu cầu durability đặc biệt được thiết kế và kiểm thử.

### 4.2 Chọn edition theo storage media và mục tiêu

| Nhóm | Đặc điểm chung | Phù hợp |
| --- | --- | --- |
| Redis Open-Source Edition | Redis semantics chuẩn phổ biến | Ứng dụng Redis hiện có, không cần extension |
| Tair Enterprise DRAM | Tối ưu độ trễ, data structures nâng cao | Hot data, throughput cao |
| Enterprise persistent memory | Cân bằng memory/capacity, một số command giới hạn | Dữ liệu lớn hơn, tương thích đã xác minh |
| Enterprise ESSD/SSD | Tối ưu dung lượng/giá, không phải mọi truy cập đều latency giống DRAM | Warm/cold-like workloads |

Theo hướng dẫn lựa chọn Tair cập nhật tháng 8/2026, phải so sánh **latency, persistence và tổng chi phí**, không chỉ giá/GiB. **Redis 4.0-compatible đã kết thúc dịch vụ ngày 25/09/2026**, không chọn làm phiên bản mới.

### 4.3 Cache-aside và invalidation

~~~mermaid
sequenceDiagram
  actor Client
  participant API as Spring Boot
  participant T as Tair
  participant DB as RDS
  Client->>API: GET /products/123
  API->>T: GET product:123
  alt Hit
    T-->>API: Cached data
  else Miss
    API->>DB: SELECT by ID
    DB-->>API: Canonical document
    API->>T: SET key with TTL + jitter
  end
  API-->>Client: Product data
~~~

Khi UPDATE sản phẩm, một cách phổ biến là **commit RDS trước, sau đó DEL cache key**. Tuy nhiên xóa cache **không nguyên tử** với DB commit; request đọc đồng thời có thể ghi lại phiên bản cũ. Với yêu cầu consistency cao, dùng version/updated_at hoặc outbox invalidation và quy định khoảng staleness chấp nhận được. Đừng dùng cache để xác nhận số dư/tồn kho cuối cùng nếu transaction bắt buộc chính xác.

~~~redis
# Chỉ chạy trong instance Tair lab được ủy quyền.
SETEX product:demo:123 120 "{\"id\":\"123\",\"price\":199000}"
GET product:demo:123
TTL product:demo:123
DEL product:demo:123
~~~

### 4.4 Các sự cố cache đặc trưng

| Hiện tượng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Cache penetration | Request key không tồn tại → luôn miss | Negative cache TTL ngắn, validate input, Bloom filter |
| Cache stampede/breakdown | Hot key hết hạn, nhiều request đổ vào DB | Singleflight/lock, stale-while-revalidate |
| Cache avalanche | Nhiều keys hết hạn cùng lúc, backend quá tải | TTL jitter, staggered warmup, backpressure |
| Hot key | Một shard/key nhận QPS rất lớn | Local cache, hot-key analysis, phân bố requests |
| Big key | Một value/hash/list quá lớn | Chia object, giới hạn cardinality, tránh lệnh nặng |
| Eviction | Hết memory, keys bị đẩy ra | Sizing, eviction policy, alerts |
| Stale value | Cache chưa được invalidate | TTL, version, CDC/outbox invalidation |

### 4.5 Vận hành và đo đạc

HA replicas, failover, sharding và backup phụ thuộc kiến trúc instance. Replica giúp phục hồi lỗi nhưng **không thay backup**; shard tăng capacity nhưng một hot slot vẫn có thể nghẽn. Redis Cluster multi-key/Lua operations có thể yêu cầu keys cùng hash slot.

Chỉ truy cập qua **VPC/private endpoint**, whitelist/credentials/TLS phù hợp với instance; không để mật khẩu trong Git. Theo dõi **cache hit rate, latency p95/p99, used memory, evictions, expire distribution, connected clients, slow commands, replication events**, và quan trọng nhất **RDS QPS khi cache outage**. Hit rate cao không đủ nếu cache trả dữ liệu giá sai hoặc p99 rất xấu.

## 5. ApsaraDB for MongoDB: document store linh hoạt

**ApsaraDB for MongoDB** hỗ trợ giao thức MongoDB để lưu tài liệu **BSON**, gồm các object lồng nhau, array và các thuộc tính khác nhau theo từng document. Sản phẩm phù hợp cho catalog, hồ sơ người dùng, nội dung CMS, metadata, cấu hình ứng dụng hoặc một nghiệp vụ có aggregate tự nhiên theo document.

### 5.1 Ví dụ model sản phẩm

~~~json
{
  "_id": "p-123",
  "category": "clothing",
  "name": "T-shirt",
  "price": 199000,
  "currency": "VND",
  "variants": [
    {"sku": "red-m", "color": "red", "size": "M"},
    {"sku": "blue-l", "color": "blue", "size": "L"}
  ],
  "attributes": {
    "fabric": "cotton",
    "fit": "regular"
  },
  "updatedAt": "2026-11-29T08:00:00Z"
}
~~~

Với **electronics**, attributes có thể chứa CPU/RAM/warranty thay vì fabric/fit. MongoDB không yêu cầu mọi document có bộ field giống nhau, nhưng điều đó **không có nghĩa miễn schema governance**. Cần version field, validation, mandatory business constraints, index và quy tắc chuyển đổi version.

### 5.2 Embed hay reference?

| Tình huống | Cân nhắc embed | Cân nhắc reference |
| --- | --- | --- |
| Product có vài variants luôn đọc cùng | Tốt, lấy một lần | Không bắt buộc |
| User có vài số liên hệ | Có thể phù hợp | Tách nếu ownership/PII khác nhau |
| Order có hàng triệu audit events | **Không** nhét tất cả vào order document | Collection log riêng theo orderId/time |
| Seller được nhiều product chia sẻ | Snapshot vài field cần ổn định | sellerId reference để tránh data duplication quá nhiều |
| Giao dịch xuyên aggregates | Không giải quyết chỉ bằng embed nếu nhiều nguồn | Transaction phù hợp hoặc RDS làm canonical |

Embed giảm round-trip đọc aggregate nhưng document quá lớn gây **large update, write amplification và giới hạn BSON document size**. Reference tách vòng đời nhưng tăng số queries và rủi ro ứng dụng cần tự join/enrich.

### 5.3 Truy vấn MongoDB theo index

~~~javascript
// Chỉ chạy trên MongoDB lab. Giá trị và collection là giả định.
db.products.insertOne({
  _id: "p-123",
  category: "clothing",
  name: "T-shirt",
  price: 199000,
  variants: [{sku: "red-m", color: "red", size: "M"}],
  updatedAt: new Date()
});

// Query thường thấy: equality category + range price.
db.products.createIndex({category: 1, price: 1});
db.products.find(
  {category: "clothing", price: {$gte: 100000, $lte: 300000}},
  {_id: 1, name: 1, price: 1}
).limit(20);

// Kiểm tra query planner và scanned documents.
db.products.find({category: "clothing"}).explain("executionStats");
~~~

Index (category, price) hữu ích cho query có category equality rồi price range, nhưng **không tự tối ưu mọi truy vấn**. Nhiều indexes làm tăng storage và chi phí write. Kiểm tra **IXSCAN/COLLSCAN, totalDocsExamined, p95, disk IOPS**, không chỉ nhìn câu SQL-like query chạy được.

### 5.4 Các kiến trúc MongoDB

| Kiểu | Thành phần | Khi chọn |
| --- | --- | --- |
| Standalone | Một node | Lab, development hoặc dữ liệu non-critical; không HA |
| Replica set | Primary, secondaries và failover | Production chưa cần dữ liệu chia nhiều shards |
| Sharded cluster | mongos routers, config servers và shards (thường mỗi shard là replica set) | Dung lượng/write/read throughput vượt một replica set |

Tài liệu MongoDB Alibaba Cloud cập nhật **09/2026** phân biệt rõ ba topology. Với sharding, **mongos** định tuyến queries; cần shard key đủ cardinality và phân phối writes tốt. Nếu dùng shard key tuần tự tăng hoặc một tenant chiếm quá lớn tải, một shard/partition có thể thành hotspot; thêm shard nodes không tự sửa model.

### 5.5 Consistency, transactions và durability

- Các thao tác cập nhật trên **một document** có atomicity hữu ích khi gom đúng aggregate.
- MongoDB hỗ trợ **multi-document transactions** trên các topology/versions thích hợp, nhưng cross-shard transaction tăng overhead; kiểm tra transaction limits và performance.
- **Read concern, write concern, read preference** thay đổi read visibility và durability/failover trade-offs. Không coi mọi secondary read là mới nhất.
- Replica set **không thay backup**: accidental DELETE vẫn có thể replicate; lên lịch backup, retention/PITR theo edition và diễn tập restore.
- **Change streams** (theo điều kiện topology/version) cho phép subscribe insert/update/delete phục vụ sync cache/search; cần resume token, checkpoint, duplicate handling và full rebuild khi oplog window không đủ.

### 5.6 Khi nào không nên dùng MongoDB?

Nếu nghiệp vụ chính là nhiều **JOIN, foreign key, transaction nhiều bảng, báo cáo SQL và ràng buộc quan hệ**, RDS/PolarDB có thể đơn giản hơn. Nếu chỉ cần cache key-value dễ tái tạo, Tair thường phù hợp hơn. Nếu tìm kiếm dạng **relevance + tokenizer/fuzzy nhiều field**, nên đánh giá search engine chuyên dụng thay vì cố đẩy mọi trường hợp vào document index.

## 6. Tablestore Wide Column: truy cập theo khóa ở quy mô lớn

**Tablestore Wide Column** là mô hình wide-column/Bigtable-like, lưu table theo **row key gồm 1–4 primary key columns** và các attribute columns linh hoạt. **Primary key column đầu tiên là partition key**; các hàng có thể mang số lượng và loại attribute khác nhau. Mô hình hỗ trợ multi-version, TTL, query theo key và nhiều loại index.

### 6.1 Ví dụ bảng sự kiện theo tenant/device

~~~text
Logical table: device_events

Primary key columns (có thứ tự):
  tenant_id   (partition key)
  device_id
  event_time_desc

Attribute columns (sparse):
  temperature, battery_pct, geolocation, firmware, payload_ref

Sample rows:
  tenantA | device007 | 2026-11-29T10:01:00 | temp=35.4
  tenantA | device007 | 2026-11-29T09:59:00 | temp=35.0, battery=91
  tenantB | device032 | 2026-11-29T09:50:00 | geolocation=..., firmware=2.1
~~~

**Đây là mô hình logic**, không phải định nghĩa table API chạy nguyên xi. Kiểu cột primary key thực tế của Tablestore hỗ trợ các kiểu phù hợp (như Integer/String/Binary); nếu muốn sort thời gian giảm dần, cần thiết kế encoding/key (ví dụ reverse timestamp integer) chứ không giả định string _desc làm dữ liệu tự đảo chiều.

### 6.2 Thiết kế partition key là quyết định lớn nhất

Nếu tenantA có 90% traffic, đặt **tenant_id** làm partition key duy nhất ở hàng đầu có thể khiến tải tập trung, dù Tablestore tự chia tài nguyên. Một chiến lược có thể là dùng **hash bucket** hoặc phân tách tenant/device phù hợp:

~~~text
Partition key concept: bucket = hash(tenant_id + device_id) mod N
Row key concept:        bucket, tenant_id, device_id, reverse_timestamp

Read device history:
  client tính bucket,
  GetRange theo prefix bucket + tenant_id + device_id.

Trade-off:
  Query toàn tenant phải fan-out qua N buckets.
~~~

**Không chọn N hoặc partitioning bằng cảm tính**. Đo histogram keys/hot partitions, read/write QPS theo tenant, kích thước row và khả năng range scan; kiểm tra các giới hạn primary-key và scan trong tài liệu sản phẩm. Nếu workload chủ yếu tra cứu **một thiết bị theo thời gian**, thiết kế key khác với workload “xem mọi sự kiện của tenant trong một khoảng giờ”.

### 6.3 Primary index, secondary index và search index

| Cơ chế | Query | Consistency và chi phí |
| --- | --- | --- |
| Primary key | GetRow/GetRange theo key/prefix/range | Tối ưu access định sẵn; chọn read consistency theo API |
| **Local secondary index** | Thêm chiều lookup trong cùng partition key | Index đồng bộ và hỗ trợ **strong consistency** theo docs |
| **Global secondary index** | Lookup theo field khác, có thể đổi partition key | **Asynchronous propagation**, eventual consistency |
| **Search index** | Text/fuzzy/multidimensional/geo/aggregations | Inverted index, **eventual consistency**, lưu/index/storage/requests |
| SQL mapping trên data table | SQL-like query với optimizer/index selection | Không phải SQL transaction/full JOIN của RDBMS |

Theo tài liệu **Tablestore index selection** năm 2026, global secondary indexes cập nhật bất đồng bộ, local indexes đồng bộ. Search index dùng **eventual consistency**; query mapping có chế độ **strong** nhằm tránh dùng search index khi cần latest values. Do đó một query “chạy được bằng SQL” không chứng minh **strong consistency cho mọi execution plan**.

### 6.4 Tablestore có thể thay riêng một search engine không?

**Có thể**, nếu bảng nguồn là Tablestore và mục tiêu là filter nhiều thuộc tính, prefix, geo hoặc full-text cơ bản, không cần **relevance ranking/advanced analyzers** như một search product chuyên dụng. Nếu cần TF-IDF/BM25-like relevance tuning, autocomplete phức tạp, language-specific analyzer, search UI ranking hoặc log search ecosystem, hãy thử Elasticsearch/OpenSearch trước.

### 6.5 TTL, multi-version và giới hạn SQL

TTL giúp xóa/cho hết hạn dữ liệu cũ theo chính sách; **không phải backup, retention legal hold hoặc bằng chứng xóa tức thời**. Multi-version giữ nhiều phiên bản cell theo cấu hình; số phiên bản lớn tăng storage/read complexity. Tablestore SQL query **không hỗ trợ transaction semantics của RDBMS** và phải có mapping/index phù hợp; không dùng chỉ vì developer quen câu SELECT.

### 6.6 Quyền và chi phí

Tablestore hỗ trợ **RAM identity policies, Resource Directory Control Policies, Network ACLs và Instance Policies**, phù hợp để giới hạn API/instance/table. Chi phí thay đổi theo instance type, storage, read/write operations, index/search usage, traffic và các dịch vụ liên quan. Trước production cần đo **read/write units, index storage, query scan fan-out, TTL cleanup và cross-region requests** trên workload thật.

## 7. LindormTable: wide-table trong nền tảng đa mô hình

**Lindorm** là cloud-native multi-model database có **wide table engine (LindormTable)**, time-series, search, streaming và các engine khác. Tài liệu 2026 mô tả khả năng tương thích **HBase API, Cassandra Query Language (CQL), SQL**, cùng những khả năng multi-model/hot-cold tiering tùy cấu hình.

| Nhu cầu | Tablestore Wide Column | LindormTable |
| --- | --- | --- |
| Key-value/range dữ liệu cực lớn | Phù hợp với API managed và billing theo usage | Phù hợp với wide-table engine và capacity được cấp |
| HBase/Cassandra ecosystem | Model Bigtable-like; không mặc định thay trực tiếp mọi HBase client | Tương thích HBase/CQL phù hợp cho migration/integration |
| Nhiều mô hình chung nền tảng | Wide Column + search index/time-series model riêng | Wide-table/time series/search/stream engine cùng Lindorm |
| Chi phí | Theo model/request/storage/index | Cần tính resources/engines/capacity/storage riêng |
| Index và consistency | Local/global/search index theo docs | Global secondary/multi-dimensional indexes, consistency mode |
| Dùng khi | Ứng dụng cần NoSQL managed key access, không muốn gánh cluster capacity | Workload lớn cần ecosystem HBase/Cassandra hoặc nhiều engines phối hợp |

**Không gọi hai sản phẩm là tương đương 100%.** Tablestore và Lindorm có API, quota, data model, consistency và billing khác nhau. Đặc biệt một workload HBase đã dùng **coprocessor, Phoenix SQL, TTL cell, filter scan** phải chạy compatibility test trước migration sang Lindorm, còn chuyển sang Tablestore có thể cần thiết kế lại client/data access.

### 7.1 Hot/cold tiering và query model

LindormTable dùng kiến trúc tách compute/storage, hỗ trợ dynamic columns, TTL, secondary indexes và multi-engine query trong điều kiện dịch vụ. Dữ liệu telemetry/feed nhiều tỷ hàng có thể hưởng lợi từ tiering, nhưng:

- **Hot data** phải định nghĩa theo access frequency/latency SLO.
- **Cold data** có thể đổi latency và phí khi đọc lại; kiểm tra storage policy.
- Cross-engine/federated query không phải transaction cross-engine.
- HBase/CQL compatibility cần kiểm thử data types, consistency, batch operations và client retry.
- Phân bố row key vẫn quan trọng; một tenant/hot prefix có thể gây skew.

### 7.2 Khi nào ưu tiên Tablestore thay Lindorm?

Nếu quy mô vừa/large nhưng access pattern đơn giản GetRow/GetRange, muốn **API managed và ít quyết định engine capacity**, Tablestore thường là ứng viên dễ PoC. Nếu dự án có hệ sinh thái **HBase/Cassandra, time-series + wide-table/search** và cần phối hợp nhiều engine, Lindorm đáng đưa vào shortlist. Quyết định cần so **cùng throughput, storage retention, maintenance, API migration cost và bill thực tế**, không chỉ nhìn nhãn “wide-column”.

## 8. Search engine: Alibaba Cloud Elasticsearch và OpenSearch

**Search engine** tối ưu việc tìm tài liệu theo **từ/cụm từ**, độ liên quan, tokenization, fuzzy matching, autocomplete, filtering và aggregation. Khác với một key-value GET, truy vấn search có thể cần quét logic hàng triệu documents đã được lập **inverted index**, xếp hạng theo mức phù hợp, phân trang và thống kê facets.

Alibaba Cloud có hai lựa chọn liên quan nhưng **không cùng sản phẩm**:

1. **Alibaba Cloud Elasticsearch**: dịch vụ managed dựa trên Elasticsearch/Lucene ecosystem, dùng Elasticsearch REST APIs, Kibana, Logstash/Beats theo edition/version. Phù hợp ứng dụng muốn hệ sinh thái Elasticsearch, log analytics, quan sát, search tự tùy biến.
2. **Alibaba Cloud OpenSearch**: **nền tảng tìm kiếm thương mại riêng của Alibaba Cloud**, gồm các edition cho industry algorithm/search, high-performance retrieval, vector retrieval, retrieval engine và conversational search. **Không nhầm Alibaba Cloud OpenSearch với dự án mã nguồn mở OpenSearch** và không mặc định REST APIs, analyzers hay query DSL tương thích Elasticsearch.

### 8.1 Khi nào cần search engine?

| Query/feature | RDS/Mongo/Tablestore index thường | Elasticsearch/OpenSearch |
| --- | --- | --- |
| GET theo ID đã biết | Rất phù hợp | Thường không cần search engine |
| Exact match status/category | Index thông thường có thể đủ | Phù hợp nhưng có thể là overkill |
| Tìm “ao khoac chong nuoc” ra sản phẩm có dấu tiếng Việt | Phải xây text search/tokenizer phù hợp | Analyzer/search pipeline là trọng tâm |
| Typo, synonym, ngram, autocomplete | Không tự có đủ ở mọi database | Tập trung hỗ trợ nhiều cơ chế tùy edition |
| Relevance ranking theo trường và điểm | Cần custom logic | Có scoring/ranking features theo engine |
| Facet: brand/price/color/category | Có thể query/aggregate | Inverted indexes và aggregations phù hợp |
| Log search và time histogram | DB có thể chịu tải lớn | Elasticsearch + Kibana/Elastic Stack phù hợp |
| Vector/hybrid semantic search | Cần extension/tính năng riêng | OpenSearch Vector Search hoặc ES edition hỗ trợ |

**Search thường là read model được xây từ dữ liệu gốc**. Không dùng search index làm cơ sở duy nhất kết luận một đơn hàng đã thanh toán hay một giao dịch ngân hàng đã commit, vì **refresh/ingestion lag** và tính nhất quán có thể khác dữ liệu nguồn.

### 8.2 Khái niệm inverted index

~~~text
Documents:
  product-1: "Áo khoác chống nước"
  product-2: "Giày chạy bộ"
  product-3: "Áo thun thể thao"

Inverted index (khái niệm):
  "áo"     -> [product-1, product-3]
  "khoác"  -> [product-1]
  "chạy"   -> [product-2]

Query "áo khoác":
  Analyze query → tokens
  Lookup postings + score + filter
  Rank product-1 cao hơn product-3 (tùy analyzer/ranking)
~~~

Kết quả thực tế phụ thuộc **language analyzer, tokenization, stemming, synonyms, diacritics, boosting và relevance configuration**. Không mặc định analyzer built-in đã tối ưu tiếng Việt; cần PoC với các tập truy vấn tiếng Việt không dấu/có dấu, tên thương hiệu và các lỗi chính tả phổ biến.

### 8.3 Elasticsearch mapping và match query (minh họa)

Ví dụ thao tác qua **Kibana Dev Tools** trên **Elasticsearch lab** được ủy quyền, với version cung cấp REST API tương thích:

~~~http
PUT /products_lab
{
  "mappings": {
    "properties": {
      "name": {"type": "text"},
      "category": {"type": "keyword"},
      "price": {"type": "integer"},
      "updated_at": {"type": "date"}
    }
  }
}

PUT /products_lab/_doc/p-123
{
  "name": "Ao khoac chong nuoc",
  "category": "clothing",
  "price": 299000,
  "updated_at": "2026-11-29T08:00:00Z"
}

GET /products_lab/_search
{
  "query": {
    "bool": {
      "must": [{"match": {"name": "ao khoac"}}],
      "filter": [{"term": {"category": "clothing"}}]
    }
  }
}
~~~

Đây là ví dụ **cú pháp Elasticsearch thông dụng**, không phải Alibaba Cloud OpenSearch API. **text** phù hợp phân tích từ khóa; **keyword** phù hợp exact filtering/aggregations. Không tự động dùng field text cho high-cardinality aggregation nếu chưa hiểu mapping. Search index có thể chưa hiển thị document mới ngay do **refresh interval**; cần kiểm thử mức **indexing lag**.

### 8.4 Các thành phần ES cần sizing

| Thành phần | Vai trò | Điều kiện phải đo |
| --- | --- | --- |
| Data nodes | Lưu shards và phục vụ search/index | CPU, heap, storage, IOPS, search/index latency |
| Master-eligible nodes | Điều phối cluster state/shard metadata | Availability/quorum, sizing và dedicated master khi production |
| Shards và replicas | Chia dữ liệu và chịu lỗi | Shard size/count, rebalancing, replica cost |
| Kibana | UI quản trị và phân tích | Auth/RBAC, private access, chi phí nodes |
| Logstash/Beats | Ingest/transform/log pipelines | Backpressure, mapping, retry, version compatibility |
| Lifecycle/retention | Xóa/rollover hot/warm indexes theo policy | Storage growth, snapshot/restore và compliance |

Tài liệu Alibaba Cloud Elasticsearch **09/2026** đề xuất cluster production có kiến trúc HA/zone phù hợp; cấu hình lab **2 data nodes, không dedicated master** chỉ nhằm thử nghiệm và có rủi ro split-brain/availability. **Không sao chép topology rẻ nhất của tutorial sang production** mà không phân tích SLO.

### 8.5 Alibaba Cloud OpenSearch: khi nào nên ưu tiên?

**Alibaba Cloud OpenSearch** hướng tới dịch vụ tìm kiếm hoàn chỉnh hơn, có thể cung cấp **industry algorithm, retrieval, vector/hybrid retrieval, search guidance và tuning** tùy edition. Hệ thống product search có nhu cầu **gợi ý truy vấn, hiểu từ khóa ngành, ranking/merchandising** nên thử OpenSearch song song với Elasticsearch.

- Với **Elasticsearch**, đội ngũ thường tự chịu nhiều trách nhiệm mapping, analyzers, index pipeline và relevance tuning, đổi lại có quyền tùy chỉnh sâu theo engine.
- Với **OpenSearch**, một số edition cung cấp năng lực search theo kịch bản, phù hợp khi muốn giảm công tự xây ranking/search service; cần hiểu API và pricing của edition.
- Nếu đang dùng Elastic Stack để phân tích logs và làm anomaly exploration, **Elasticsearch** thường phù hợp hơn việc đưa logs vào OpenSearch thương mại mà không kiểm tra use case.
- Nếu muốn **vector retrieval/RAG**, cả hai nhóm có các sản phẩm/edition liên quan, nhưng phải so **embedding model, vector dimensions, hybrid ranking, update latency, filter expression, scale và giá** bằng PoC.

**Không dùng giá quảng cáo, tên “real-time” hay demo chỉ có vài trăm tài liệu làm bằng chứng SLO 100 triệu documents.**

## 9. Tablestore Search Index hay Elasticsearch/OpenSearch?

Tablestore Wide Column có **Search Index** dựa trên inverted indexes và columnar storage, hỗ trợ multi-condition, fuzzy, full-text, geo, aggregation và một số tính năng nâng cao tùy edition. Đây có thể là giải pháp **ít thành phần hơn** khi canonical store đã là Tablestore và không cần engine search chuyên biệt.

| Tiêu chí | Tablestore Search Index | Elasticsearch | Alibaba Cloud OpenSearch |
| --- | --- | --- | --- |
| Dữ liệu gốc | Tablestore table | Index được ingest từ DB/log/stream | Documents đồng bộ/upload theo API/data source |
| Loại truy vấn chủ đạo | Multi-dimensional/keyword/full-text, geo, aggregation | Search + analytics, custom scoring/analyzer | Industry/product search, retrieval, relevance theo edition |
| Read-after-write | Search index **eventually consistent** | Refresh/index lag | Theo pipeline/edition, cần đo |
| Ranking chuyên sâu | Có giới hạn so với search engine tùy workload | Tùy chỉnh sâu hơn với analyzer/score/query DSL | Các edition có search/ranking capabilities theo ngành |
| Kỹ năng vận hành | Tablestore API/index schema | ES mappings, shards, heap, Kibana | OpenSearch edition/schema/API/ranking setup |
| Trả tiền | Data table + search index + reads/writes/storage | Cluster compute/storage + ingest/ops | Theo edition/resources/requests tương ứng |
| Di trú dữ liệu | Có thể ít pipeline nếu table đang ở Tablestore | Cần ingest/CDC/rebuild | Cần data source sync/connector/rebuild |

**Quy tắc:** nếu truy vấn **theo key hoặc filter** đã đủ thì không thêm search engine; nếu cần full-text/fuzzy nhưng table gốc là Tablestore, PoC Search Index trước; nếu cần **relevance ranking mạnh, language analyzer phức tạp hoặc log analytics**, thử Elasticsearch/OpenSearch chuyên dụng.

### 9.1 Một rủi ro quan trọng: số liệu tổng hợp từ index

Tablestore có những chế độ SQL mapping mà optimizer **chọn search index khi coverage đủ**; index này có eventual consistency, và một số aggregate có thể là **approximate**. Khi cần số liệu kế toán chính xác tại thời điểm vừa ghi, phải đặt consistency/accuracy theo tài liệu và chọn query path có semantics phù hợp; không khẳng định mọi COUNT/SUM từ search index là authoritative.

Tương tự, Elasticsearch/OpenSearch thường không phải nguồn số liệu tài chính canonical. Báo cáo doanh thu “chốt sổ” nên dựa trên RDS/warehouse có định nghĩa consistency rõ ràng; search có thể phục vụ dashboard gần thời gian thực với **lag indicator**.

## 10. Kiến trúc chọn nhiều datastore mà không làm mất kiểm soát

Ví dụ một dịch vụ bán hàng:

~~~mermaid
flowchart LR
  WEB["Web / Mobile"] --> API["Spring Boot API trên ACK"]
  API --> DB["RDS: orders/payments source of truth"]
  API --> DOC["MongoDB: product catalog source"]
  API --> CACHE["Tair: product detail TTL cache"]
  API --> SEARCH["OpenSearch/Elasticsearch: catalog search projection"]
  API --> FEED["Tablestore: audit/feed/telemetry"]
  DB --> OUT["Transactional Outbox"]
  OUT --> MQ["MQ / EventBridge / CDC"]
  DOC --> MCHANGE["Mongo change streams"]
  MCHANGE --> MQ
  MQ --> UPDATE["Projection workers"]
  UPDATE --> SEARCH
  UPDATE --> CACHE
~~~

**Luồng đọc:** tìm sản phẩm bằng search engine để lấy danh sách IDs, sau đó có thể đọc MongoDB/Tair để lấy **giá/stock authoritative hoặc gần-authoritative** theo yêu cầu. **Luồng ghi:** cập nhật canonical, phát outbox/change event, cập nhật read model bất đồng bộ; không đặt hy vọng “gọi đồng thời ba databases chắc chắn commit hết”.

### 10.1 Tránh dual write không có transaction chung

Một kiến trúc lỗi:

~~~text
1. API ghi RDS thành công
2. API ghi Elasticsearch lỗi
3. API trả 500 và client retry
4. RDS phát sinh thêm side effect, search vẫn thiếu document
~~~

Cách tốt hơn:

~~~text
1. Begin transaction trên canonical database
2. Update record + INSERT outbox event cùng transaction
3. Commit transaction thành công
4. Worker/MQ đọc outbox, publish/sync index
5. Consumer UPSERT search với document ID ổn định và version
6. Acknowledge/checkpoint sau khi projection ghi thành công
7. Background reconciliation phát hiện drift và rebuild khi cần
~~~

Nếu canonical là MongoDB, đánh giá **change streams và resume tokens**; nếu RDS, đánh giá **transactional outbox** hoặc **DTS/CDC** theo loại source/destination được hỗ trợ. **DTS không hỗ trợ mặc định mọi cặp database và region**; kiểm tra compatibility matrix, failure mode và billing trước khi quyết định.

### 10.2 At-least-once và idempotent projection

Event có thể được gửi lại sau retry/restart. Consumer cần:

- **Document ID ổn định:** ví dụ product_id, không tạo ID mới mỗi retry.
- **Monotonic version hoặc updated_at được chuẩn hóa:** bỏ qua event cũ đến sau event mới.
- **UPSERT/replace theo version:** không ghép string dễ tạo duplicates.
- **Dead-letter/failure destination:** lưu event lỗi schema/permission; có người xử lý replay.
- **Backfill/reindex procedure:** tạo index mới từ canonical, so count/sample và chuyển alias theo change plan.
- **Lưu sync lag:** timestamp change mới nhất tại canonical và timestamp đã apply vào search.

Không đưa toàn bộ thông tin cá nhân vào search index nếu search không cần; chỉ index các field được phép, xác định quy tắc **delete propagation** và quản lý retention.

### 10.3 Chọn mức nhất quán cho từng yêu cầu

| Nghiệp vụ | Có thể chấp nhận lag? | Nguồn nên dùng |
| --- | --- | --- |
| Chi tiết sản phẩm có TTL 30 giây | Có thể, tùy thông tin | Tair cache + Mongo/RDS canonical |
| Giá cuối cùng tại bước thanh toán | Thường **không** chấp nhận cache stale | Canonical DB transaction/check |
| Kết quả search sản phẩm vừa đăng | Có thể lag vài giây nếu UX chấp nhận | Search index + trạng thái indexing |
| Số dư, điểm thưởng đã tiêu | Phải có invariants và transaction | RDS/engine có consistency đáp ứng |
| Device telemetry lịch sử | Eventual/range theo timestamp có thể hợp lý | Tablestore/Lindorm với retention |
| Audit pháp lý/khôi phục mất dữ liệu | Cần độ bền/retention cụ thể | Canonical audit store + immutable backup policy |

Không áp một nhãn **strong** hoặc **eventual** cho toàn bộ một sản phẩm. Cần ghi rõ **operation, index/path, read/write concern, replica topology và cache path**.

## 11. HA, consistency và khả năng phục hồi theo sản phẩm

Mỗi datastore có cách chịu lỗi, giữ dữ liệu và cho phép đọc bản sao khác nhau. “Managed”, “replica” và “multi-zone” **không đồng nghĩa dữ liệu chắc chắn không mất** khi ứng dụng xóa nhầm hay logic ghi sai.

| Sản phẩm | Đơn vị phục hồi chính | Cần kiểm tra | Rủi ro cần test |
| --- | --- | --- | --- |
| Tair | Primary/replica, cluster shards, backup theo edition | Persistence policy, replication lag, failover, cache warm-up | Lost/evicted keys, cold-miss storm |
| MongoDB | Replica set, shards/config servers, backup/PITR | Write concern, read concern, oplog, shard availability | Failed transaction, stale secondary reads, rebalancing |
| Tablestore | Managed partitions/replication, version/TTL | API consistency, index sync, backup/export | Hot partition, scan fan-out, stale index |
| Lindorm | Wide-table shards/replicas, engine-specific DR | Engine consistency mode, hot/cold policy, backup | Data skew, cross-engine delays |
| Elasticsearch | Shards/replicas và snapshots, cluster state | Shard allocation, zone distribution, disk watermark, snapshot | Red/yellow health, index lost/rebuild |
| OpenSearch | Edition-specific managed replicas/index retention | Sync lag, data source, rebuild, quotas | Search unavailable, ranking drift |

### 11.1 RPO/RTO và cấp độ dữ liệu gốc

- **RPO (Recovery Point Objective):** mức dữ liệu tối đa có thể mất theo thời gian; ví dụ RPO 5 phút.
- **RTO (Recovery Time Objective):** thời gian mục tiêu phục hồi; ví dụ 30 phút.
- **Backup snapshot** chỉ hữu ích nếu có recovery procedure và restore test, không phải vì lịch backup đang xanh.
- **Replica** tăng khả dụng nhưng có thể nhân bản xóa nhầm; search replica không thay snapshot hoặc canonical source.
- **Index có thể tái dựng** vẫn cần RTO đo được; tái index hàng trăm triệu documents có thể mất thời gian dài và tăng chi phí read từ nguồn gốc.

### 11.2 Dữ liệu nóng và dữ liệu lạnh

Tair phù hợp dữ liệu nóng cần độ trễ thấp nhưng storage media của Enterprise có đánh đổi khác nhau. Tablestore/Lindorm có TTL/tiering cho lịch sử lớn. Elasticsearch có lifecycle hot/warm/cold theo edition/version; không nên giữ logs vĩnh viễn trên data nodes nóng. Một kiến trúc thường dùng **OSS làm lưu trữ dữ liệu/backup lâu hạn**, cộng index phục vụ phần dữ liệu còn cần tìm kiếm nhanh.

## 12. Bảo mật: VPC, RAM, database users và quyền ứng dụng

### 12.1 Không phải mọi sản phẩm xác thực bằng cùng một cơ chế

| Hệ thống | Kiểm soát cloud | Kiểm soát request dữ liệu |
| --- | --- | --- |
| Tair | RAM để quản lý instance, VPC/whitelist | Redis protocol password/ACL hoặc cơ chế auth được series hỗ trợ |
| MongoDB | RAM để quản lý RDS-like instance, network whitelist | MongoDB database users/roles và TLS |
| Tablestore | RAM/STS, Control Policy, Instance Policy, Network ACL | Signed requests theo RAM policy và instance/table scope |
| Lindorm | RAM quản trị + network | Engine-specific usernames/roles hoặc auth theo endpoint |
| Elasticsearch | RAM quản trị cluster, VPC/whitelist | Elasticsearch/X-Pack users và index/field RBAC |
| Alibaba Cloud OpenSearch | RAM và access settings của edition | API credentials/permissions theo edition |

**RAM FullAccess trên control plane không phải database superuser chung**, và cấp database password không tự mở private network. Với Tablestore, **RAM có thể là cơ chế data-plane authorization chính**; với MongoDB/Tair/ES thường cần **cơ chế user/password/role của engine** riêng. Đọc đúng tài liệu từng sản phẩm trước khi cấp quyền.

### 12.2 Mẫu kiến trúc an toàn

~~~mermaid
flowchart TB
  CLIENT["Client HTTPS"] --> ALB["ALB / API gateway"]
  ALB --> APP["Spring Boot trên ACK/ECS"]
  APP --> ROLE["RAM role / RRSA / STS cho cloud APIs"]
  ROLE --> OTS["Tablestore API qua chính sách hẹp"]
  APP --> SECRET["KMS / Secrets Manager"]
  SECRET --> CREDS["DB/Redis/Search credentials tạm quản lý"]
  CREDS --> MONGO["MongoDB private VPC"]
  CREDS --> TAIR["Tair private VPC"]
  CREDS --> ES["Elasticsearch private VPC"]
  APP --> AUDIT["Logs / ActionTrail / CloudMonitor"]
~~~

**Không lưu secrets trong Dockerfile, Git, CI logs hoặc URL public.** Dùng IAM/STS cho cloud APIs khi hỗ trợ; cấp database account có quyền đúng database/collection/index. Tách accounts production/staging. Với ACK, kiểm soát **ServiceAccount, RBAC, RRSA** và secret mount; không cho mọi Pod đọc toàn bộ Redis credentials.

### 12.3 Checklist network và encryption

1. Chọn **region và VPC/vSwitch** đúng với ECS/ACK/FC; ưu tiên **private endpoints**.
2. Giới hạn **security group, IP whitelist, network ACL** đúng source CIDR và target port.
3. Không dùng **0.0.0.0/0** hoặc public endpoint cho dữ liệu nhạy cảm chỉ để xử lý lỗi kết nối.
4. Bật **TLS** và xác minh CA/hostname theo dịch vụ/client; không tắt verify để “chạy được”.
5. Chọn **encryption at rest/KMS** và backup theo phân loại dữ liệu; kiểm tra hỗ trợ engine/edition.
6. Cấp quyền read-only/reporting và write/admin tách biệt; audit thay đổi policy/index/role.
7. Có **secret rotation**, định kỳ rà soát access, thử login/authorization từ nguồn không được phép.

### 12.4 Search có thể làm lộ dữ liệu qua index

Search index thường chứa bản sao thông tin từ DB. Một field không hiển thị trên UI vẫn có thể tồn tại trong **_source/search API** hoặc logs. Vì vậy phải:

- Xác định **field-level indexing/return policy** và PII data minimization.
- Không đưa email, token, số thẻ, địa chỉ nhạy cảm vào search nếu không cần.
- Thiết kế **authorization filters theo tenant/owner ở backend**, không chỉ filter theo biến client gửi.
- Xóa hoặc ẩn dữ liệu khi người dùng yêu cầu; cập nhật cả index, cache, snapshots/retention theo policy.
- Có ES X-Pack RBAC/custom users; tránh dùng **elastic superuser** cho ứng dụng runtime.

## 13. Sizing: đo số lượng truy vấn thay vì nhìn GB

### 13.1 Cache hit ratio và tải lên database

Giả sử API nhận **2.000 reads/s**, trong đó phần lớn là product lookup:

~~~text
Nếu Tair hit ratio = 90%:
  Cache hits = 2.000 × 0,90 = 1.800/s
  DB fallbacks = 2.000 × 0,10 = 200/s

Nếu Tair outage:
  DB fallbacks có thể tăng gần 2.000/s (10× tải miss bình thường)
~~~

**Rủi ro:** DB và connection pool có thể không chịu nổi load gấp 10. Phải tính **throttling, fallback policy, stale cache, rate limit và warmup**. Nếu cache miss có RDS SELECT tốn nhiều I/O, tỷ lệ hit 90% có thể vẫn chưa đạt mục tiêu.

### 13.2 Wide-column: tính raw ingest trước index/replication

Giả sử IoT có **10.000 events/giây** và mỗi event trung bình **500 byte payload**:

~~~text
Raw ingest = 10.000 × 500 = 5.000.000 B/s ≈ 5 MB/s
Mỗi ngày = 5 MB/s × 86.400 s = 432.000 MB ≈ 432 GB/ngày
30 ngày ≈ 12,96 TB raw payload
~~~

Đây là **cận raw payload**, chưa cộng primary keys, attribute encoding, replica, multi-versions, indexes, metadata, backup, compression và operation charges. Nếu retention 90 ngày thì khối raw gần **38,9 TB**, trước các overhead hoặc compression. Cần chọn TTL, phân bố partition key và tính khả năng query trong vùng peak.

### 13.3 MongoDB: index và shard key

Một collection 200 GB với 8 secondary indexes có thể dùng nhiều dung lượng hơn rất nhiều so với data-only size, đồng thời tăng write amplification. Không ước lượng bằng một tỷ lệ cố định nếu chưa có **indexStats và mẫu dữ liệu thật**.

Đo:

- Read/write QPS theo query shape và p95/p99.
- Index hit và documents examined.
- Primary CPU, IOPS, disk latency, memory working set.
- Replica lag, write concern failures và failover duration.
- Distribution theo shard key, chunk moves và hot shards.
- Kích thước trung bình/max của BSON documents và sự tăng trưởng arrays.

### 13.4 Search engine: dữ liệu index khác kích thước nguồn

Search disk phụ thuộc mapping, analyzer, token count, doc_values, stored fields, shards/replicas và compression. Tính toán:

~~~text
Total usable indexed data ≈ Primary index bytes × (1 + replica_count)
                          + cluster metadata / translogs / snapshots / headroom

Không dùng raw JSON size làm đúng bằng index disk bytes.
Không chạy data nodes quá sát đầy disk watermark.
~~~

Số **shards quá nhiều** tiêu tốn heap/cluster state; shards quá lớn làm rebalancing/recovery chậm. Phải benchmark **query concurrency, indexing throughput, p95/p99, memory, disk**, không chỉ một truy vấn search đẹp trong demo.

## 14. Chi phí: Total Cost of Ownership (TCO)

| Sản phẩm | Billable dimension quan trọng | Khoản dễ bỏ sót |
| --- | --- | --- |
| Tair | Instance capacity/type, edition/storage media, backup/traffic tùy gói | Warm idle memory, shard/replica overhead, persistence |
| MongoDB | Instance/node class, replica/shards, disk, backup và transfer | Extra secondary indexes, change stream consumers, PITR |
| Tablestore | Instance/storage, read/write, secondary/search index usage | Fan-out scans, index writes, storage nhiều versions |
| Lindorm | Compute/storage/engine capacity, tiered storage, data transfer | Multi-engine resources, cross-region replication |
| Elasticsearch | Data/master/Kibana nodes, disk, snapshots, traffic | Replicas, Logstash, high heap/storage overhead |
| OpenSearch | Edition/instance/compute-storage/query hoặc QPS quota tùy sản phẩm | Data sync, ranking features, vector indices |
| Multi-store pipeline | MQ/DTS/EventBridge/FC/OSS/logging | Duplicate storage, reindex, incident/on-call và reconciliation |

### 14.1 Một công thức so sánh

~~~text
TCO_month =
    Compute_and_reserved_capacity
  + Primary_storage_and_replica_bytes
  + Index_and_snapshot_storage
  + Read_write_search_requests
  + Network_transfer_and_private_connectivity
  + CDC_MQ_DTS_EventBridge_processing
  + Backup_DR_and_logging
  + Operations_incident_and_migration_cost
~~~

**Đừng so bảng giá một node Tair với bảng giá một node MongoDB** khi workload thực sự đòi ba replica, search index và CDC. Chỉ so **cùng workload, region, SLO, retention, HA, throughput và thời gian đo**. Với tài nguyên cluster tính giờ, ngừng gửi requests **không đồng nghĩa dừng hóa đơn**; Tablestore/những dịch vụ tính usage vẫn có thể có phí instance/storage/index.

### 14.2 Unit economics

- **Cache:** USD/1 triệu cache hits và mức DB reads tránh được; thêm chi phí khi cache miss storm.
- **Document:** USD/1 triệu document queries + writes ở cùng index coverage, kèm backup.
- **Wide-column:** USD/1 triệu writes + range reads + TB-month retention, gồm index.
- **Search:** USD/1 triệu searches ở p95 SLO với cùng index size và freshness; gồm indexing, replicas, snapshots.
- **Pipeline:** USD/1 triệu events được đồng bộ **thành công**, không chỉ được tiếp nhận.

Đo các đơn vị này bằng bills và usage metrics thật; **không gán mức giá giả cho Alibaba Cloud mà không có điều kiện sản phẩm**.

## 15. Quy trình lựa chọn có tiêu chí và bằng chứng

### Bước 1 — Viết workload profile

~~~yaml
# Phiếu đánh giá nội bộ, KHÔNG phải payload của Alibaba Cloud API.
workload: product-catalog-search
region: ap-southeast-1
source_of_truth: mongodb
data_classification: internal
traffic:
  reads_per_second_peak: 6000
  writes_per_second_peak: 100
  p95_search_latency_ms: 150
  max_search_index_lag_seconds: 5
data:
  documents_millions: 12
  average_document_bytes: 1200
  growth_percent_per_month: 8
queries:
  - exact_product_id
  - category_price_filters
  - full_text_with_typo_tolerance
  - brand_facets
recovery:
  search_rto_minutes: 30
  canonical_rpo_minutes: 5
security:
  private_vpc: true
  audit_required: true
~~~

Các chỉ số trong phiếu là **giả định của doanh nghiệp**, không phải SLA nhà cung cấp. Trước production phải xác nhận business stakeholders chấp nhận mức lag và RPO/RTO này.

### Bước 2 — Loại lựa chọn không đạt yêu cầu cứng

Một ứng viên chỉ được tiếp tục khi:

- Hỗ trợ trong **region/account/edition** dự kiến.
- Đáp ứng **consistency và data protection** của thao tác nghiệp vụ.
- Có access pattern/query thích hợp, không bắt buộc full scan ở tải cao.
- Có private access/least privilege, backup/restore và metrics đáp ứng yêu cầu.
- Có plan xử lý hot key, hot partition, shard/index lag và khả năng mở rộng.

Với profile ví dụ: **MongoDB** có thể giữ catalog, **Tair** cache GET theo ID, **Elasticsearch/OpenSearch** phục vụ search UX; **Tablestore Search Index** đáng thử nếu cân nhắc thay canonical model sang Tablestore. Chưa có lý do để mua Lindorm chỉ vì số document lớn.

### Bước 3 — Chấm điểm sau PoC

| Tiêu chí | Trọng số minh họa | Điểm 1 | Điểm 5 |
| --- | --- | --- | --- |
| Fit của access pattern | 30% | Scan nhiều/custom query nặng | Query trực tiếp và ổn định |
| Consistency/recovery | 20% | Không đạt RPO, restore chưa được thử | Có backup/restore drill đạt |
| Latency/peak throughput | 20% | SLO FAIL | Đạt SLO cả khi burst |
| Security/operations | 15% | Phải mở public/quyền quá rộng | VPC, IAM, logs, alert đầy đủ |
| Total cost | 15% | Vượt ngân sách | Cost per operation tốt và dự đoán được |

Điểm số là công cụ hỗ trợ quyết định, **không được dùng để che điều kiện cứng FAIL** như sai số dư tài khoản, quyền public trái phép hoặc thiếu phương án restore.

### Bước 4 — So sánh bằng workload thực tế

1. Nạp mẫu dữ liệu đại diện: kích thước trung bình/p99, phân phối tenant/hot keys, tiếng Việt có dấu và không dấu.
2. Chạy steady load, burst và peak 5–10 lần; đo request success, p95/p99 và timeout.
3. Cố ý gây lỗi có kiểm soát ở lab: cache outage, Mongo failover, Tablestore index lag, search shard failure.
4. Đo **evictions, hot partitions, query scanned rows, shard skew, sync lag, relevance**.
5. Thử backup/restore, reindex, RBAC và access từ client không được whitelist.
6. Lấy bill/usage, tính cost per million successful requests và phác họa risk register.

### Bước 5 — Điều kiện chuyển production

~~~text
GO khi:
  SLO latency/throughput được đo ở steady + peak
  Không có public endpoint hoặc quyền dư thừa chưa được duyệt
  Business freshness và consistency đáp ứng ngưỡng
  Backup/rebuild + recovery drill có chứng cứ
  Sync lag, errors, hot key/partition, disk alerts đã hoạt động
  TCO và on-call owner được phê duyệt
~~~

## 16. Runbook: phân tầng lỗi cache, document, wide-column và search

| Triệu chứng | Lớp nghi ngờ | Cần kiểm tra |
| --- | --- | --- |
| Tair hit ratio tụt mạnh | TTL batch, cache key change, eviction | TTL histogram, used memory, releases |
| RDS quá tải khi cache lỗi | Cache stampede/cold misses | DB fallback QPS, timeout, rate limiter |
| Tair báo ERR illegal address | Source IP whitelist sai | ECS/ACK actual source IP, VPC, whitelist |
| Tair connect TCP được nhưng AUTH lỗi | Redis credentials/TLS | Auth mode, user/password, certificate |
| Redis CLUSTER CROSSSLOT | Multi-key operation khác slots | Hash tags, CLUSTER KEYSLOT, proxy capabilities |
| Mongo query chậm | Thiếu index hoặc document quá lớn | explain, scanned docs, latency/IOPS |
| Mongo sharded cluster vẫn hotspot | Shard key/tenant skew | Shard key distribution, mongos routing |
| Mongo đọc dữ liệu cũ | Secondary read/replica lag | Read preference/concern, replication metrics |
| Tablestore read costs tăng | Query scan fan-out/thiếu index | Row-key design, operation count, index |
| Tablestore vừa ghi nhưng search chưa thấy | Search index eventual consistency | Index sync/lag, query path |
| Lindorm wide-table hotspot | Row-key partition skew | Partition metrics, key distribution |
| Elasticsearch cluster yellow/red | Unassigned shards, primary mất | Cluster health, disk, shard allocation |
| ES disk watermark | Too many indices/replicas, storage growth | Shard sizes, lifecycle, disk alarms |
| Search không thấy product mới | CDC pipeline/index refresh lag | Outbox offsets, document ID/version |
| Tìm kiếm tiếng Việt sai | Analyzer/synonym/normalizer | Analyze API, query dataset và expected results |
| OpenSearch API 403 hoặc 429 | Auth/edition/quota | IAM, endpoint, rate limits, SDK |
| Bill tăng dù không có traffic | Warm instances, search nodes, index/snapshot storage | Billing detail, retention, resource cleanup |

### 16.1 Thứ tự chẩn đoán

~~~text
Account + region + product + instance + edition + version
  ↓
Network: VPC, DNS, whitelist, endpoint, TLS
  ↓
Authentication/authorization: RAM hay database user/index role?
  ↓
Workload: query shape, key, p95/p99, QPS, error rate?
  ↓
Engine: memory, CPU, heap, shards, partitions, replica/index lag?
  ↓
Correctness: source of truth, cache/index version, checkpoint?
  ↓
Recovery: bounded retry, fallback, restore, reindex, rollback?
~~~

**Không sửa bằng cách mở 0.0.0.0/0, cấp database superuser cho mọi ứng dụng, tắt TLS hoặc xóa index production không có backup.**

### 16.2 Đặc điểm whitelist và TLS của Tair

Tài liệu Tair cập nhật **24/08/2026** cho biết mặc định không cho phép các IP chưa được cấp; có thể dùng whitelist hoặc liên kết ECS security group tùy cấu hình. **Gỡ IP khỏi whitelist có thể chỉ ảnh hưởng các kết nối mới**, trong khi persistent sessions cũ vẫn còn hoạt động đến lúc ngắt. Trong sự cố mất quyền truy cập phải xử lý **cả credential, connection pool và sessions**, không chỉ chỉnh whitelist.

Tair hỗ trợ **password-only, username/password và VPC password-free** theo mode; password-free có ràng buộc riêng và phải được bảo mật xem xét. Cấu hình **TLS** tùy edition/topology, có thể cần thay endpoint và **restart instance gây gián đoạn ngắn**. Xác minh tài liệu TLS của đúng edition, CA và client behavior trước khi bật trên production.

## 17. Bài thực hành: đánh giá bốn workload

**Môi trường:** nhóm phát triển Spring Boot trên ACK tại Singapore. Có RDS cho đơn hàng, OSS cho ảnh, tài nguyên cache/document/search ở **lab**, các nguồn dữ liệu hoàn toàn giả. Không tạo clusters production hoặc mua gói dài hạn chỉ để làm bài tập.

### Lab A — Tair để tăng tốc product detail

1. Định nghĩa workload **1.000 GET/s**, **30 UPDATE/s**, p95 dưới 50 ms; canonical data nằm trong RDS/MongoDB.
2. Chọn Tair edition phù hợp, cấu hình **VPC/private endpoint, whitelist và auth/TLS** theo instance.
3. Thực hiện GET cache miss rồi SETEX key 60 giây; đo hai lần truy cập và TTL.
4. Cập nhật canonical record rồi DEL cache key, kiểm tra request tiếp theo đọc đúng bản mới.
5. Kiểm thử có giới hạn 100 đồng thời request cùng key vừa hết hạn, quan sát miss storm.
6. Thêm **singleflight/TTL jitter**, so p95/p99 và DB fallback QPS.
7. Mô phỏng cache outage: có fallback bounded và circuit breaker hay backend bị ngập?

**Kết quả cần nộp:** hit rate, DB reads avoided, stale-read window, memory use, lỗi khi Tair mất kết nối và estimate cost.

### Lab B — MongoDB documents cho catalog

1. Tạo **products** collection với categories clothing/electronics khác nhau về thuộc tính.
2. Chọn embedded variants nhỏ và reference cho reviews/events lớn.
3. Tạo compound index (category, price), chạy query có/không index rồi dùng **explain executionStats**.
4. Quan sát response time và documents examined ở dataset có phân phối không đều.
5. Thử trường hợp secondary read có độ trễ và mô tả read concern/write concern cần thiết.
6. Với workload scale-out giả định, đề xuất shard key và giải thích cách đo skew.
7. Thiết kế change stream consumer cập nhật search, checkpoint resume token và replay idempotent.

**Kết quả:** document schema, index rationale, query plan, topology lựa chọn, rollback/backup và dữ liệu nào không nên embed.

### Lab C — Telemetry trên Tablestore hoặc Lindorm

1. Giả định **1.000 thiết bị**, mỗi thiết bị phát **1 event/giây**, giữ **30 ngày**.
2. Thiết kế primary key cho truy vấn lịch sử **theo device trong 24 giờ**, có time ordering.
3. Phân tích hot partition khi một tenant chiếm 80% lượng events và cách chia bucket.
4. Giải thích query theo primary key khác query theo attribute chưa có index.
5. Với Tablestore, so local/global/search index về consistency và cost; với Lindorm, giải thích vì sao chọn wide-table engine thay time-series engine.
6. Tính raw ingest nếu mỗi event 250 byte:

~~~text
1.000 events/s × 250 bytes × 86.400 seconds
= 21.600.000.000 bytes ≈ 21,6 GB/ngày
30 ngày ≈ 648 GB raw payload, chưa tính indexes, versions, replicas và compression.
~~~

**Kết quả:** key design, read/write capacity, TTL/retention, index strategy và ước lượng chi phí với các overhead phải đo.

### Lab D — Product search trên Elasticsearch/OpenSearch

1. Tạo dataset **10.000 sản phẩm giả**, có tiếng Việt có dấu/không dấu, synonyms, tên thương hiệu và lỗi chính tả.
2. Định nghĩa queries **exact category, full-text name, price range, brand facet** và expected results.
3. Trên Elasticsearch lab, kiểm thử **text vs keyword mapping** và analyzer phù hợp.
4. Với OpenSearch thương mại, dùng **API/edition riêng**, không gửi nguyên Elasticsearch DSL mà chưa xác minh compatibility.
5. Đồng bộ insert/update/delete từ canonical store, đo **index freshness**.
6. Test search engine outage: API giảm chức năng search có kiểm soát nhưng vẫn phục vụ checkout từ canonical DB?
7. Đánh giá **precision@k, recall@k, click relevance** bên cạnh p95 search latency.

**Kết quả:** lựa chọn sản phẩm/edition, tài liệu index schema, query relevance, sync pipeline, TCO và reindex rollback plan.

### 17.1 Tiêu chí đánh giá bài thực hành

| Tiêu chí | Chưa đạt | Đạt |
| --- | --- | --- |
| Lý do chọn sản phẩm | Chỉ nói nhanh/rẻ | Có access pattern, consistency và SLO |
| Data model/index | Không giải thích key/schema | Có query plan hoặc key distribution |
| HA/recovery | Chỉ nói managed | Có failover, backup/rebuild và RPO/RTO |
| Bảo mật | Public hoặc quyền admin | Private VPC, least privilege, TLS |
| Độ đúng | Không xét stale/duplicate | Có idempotency, versions, reconciliation |
| Chi phí | Chỉ so unit price | Có usage model, TCO, monitoring |

## 18. Bài tập tình huống và đáp án định hướng

### A. Website thương mại điện tử có 20.000 reads/giây

Danh mục sản phẩm nằm trong MongoDB, mỗi giây có **20.000 requests** chi tiết product. Có 50 updates/giây; search text không phải phần của endpoint này.

1. Chọn Tair, MongoDB hay search engine cho tầng tăng tốc và giải thích.
2. Nếu hit rate 95%, còn bao nhiêu DB reads/giây?
3. Nếu Tair outage, DB cần chịu bao nhiêu reads/giây trước backpressure?
4. Thiết kế invalidation khi giá thay đổi, tránh bán sai giá khi checkout.
5. Đề xuất key TTL, jitter và alert.

**Gợi ý:** 20.000 × 5% = **1.000 DB reads/s**; khi cache mất có thể gần **20.000/s**. Dữ liệu giá cuối tại checkout cần kiểm tra canonical source; cached product detail chỉ là đọc nhanh.

### B. Catalog có 100 loại sản phẩm và thuộc tính khác nhau

Một category có size/color/material, một category có CPU/RAM/battery, mỗi product có vài variants. Ứng dụng cần filter category + range price, đọc chi tiết theo product ID và sau này thêm full-text typo search.

1. Nêu lợi thế của MongoDB document model so với bảng có nhiều cột nullable.
2. Khi nào embed variants, khi nào tách reviews?
3. Thiết kế index cho category/price và search layer.
4. Có cần Elasticsearch ngay trong giai đoạn đầu nếu chỉ có 5.000 sản phẩm không?
5. Nếu chuyển sang sharded cluster, cần kiểm chứng shard key bằng metrics nào?

**Gợi ý:** schema linh hoạt giúp biểu diễn attributes; index theo query shape, PoC RDS/Mongo text capability trước khi thêm search service nếu workload nhỏ. Tách reviews khi growth không giới hạn.

### C. IoT 10.000 events/s và giữ dữ liệu 90 ngày

Một hệ thống sensor ghi mỗi event 500 byte, truy vấn theo device/time-range, ít query text.

1. Chọn Tablestore, Lindorm, MongoDB hoặc Elasticsearch làm nguồn gốc chính.
2. Tính raw bytes/ngày và 90 ngày.
3. Nêu nguy cơ hot partition và cách thiết kế key.
4. Nếu cần query theo location/temperature, phải bổ sung gì?
5. Có nên tạo full-text engine chỉ vì cần lookup theo device ID?

**Gợi ý:** 10.000 × 500 × 86.400 = **432 GB/ngày raw**; 90 ngày ≈ **38,88 TB raw**. Wide-column/time-series storage là ứng viên, search nếu có query yêu cầu; phân vùng và TTL quan trọng.

### D. Search chưa thấy sản phẩm vừa tạo

MongoDB đã ghi product mới, API chi tiết có thể GET theo ID, nhưng search chưa hiển thị trong 3 giây đầu.

1. Vì sao không kết luận MongoDB bị mất dữ liệu?
2. Phân biệt change stream lag, MQ backlog và Elasticsearch refresh lag.
3. UX nào phù hợp khi sản phẩm vừa tạo mà search chưa có?
4. Làm sao tránh event update cũ ghi đè document mới?
5. Đề xuất reconciliation và reindex procedure.

**Gợi ý:** search index là projection eventual, dùng stable ID/version, theo dõi lag và cho API chi tiết đọc canonical. Có fallback/status “đang lập chỉ mục” nếu business chấp nhận.

### E. Tablestore search index trả COUNT khác bảng gốc

Một báo cáo sử dụng SQL mapping tối ưu qua search index. Sau batch update lớn, COUNT thấp hơn dữ liệu gốc.

1. Giải thích eventual consistency và index lag.
2. Khi nào dùng strong-consistency data-table query?
3. Vì sao query plan/accuracy flags ảnh hưởng kết quả?
4. Có nên dùng COUNT này để chốt tiền phải trả của khách hàng?

**Gợi ý:** không dùng index eventual để chốt giao dịch tài chính; query canonical path với consistency đáp ứng yêu cầu, hoặc dùng warehouse/reporting job đã có snapshot/epoch rõ.

### F. Cache và search cùng lỗi mạng

Một deployment mới làm sai whitelist Tair và ES RBAC. Ứng dụng trả 500 cho cả trang catalog và checkout dù RDS còn khỏe.

1. Tại sao security exceptions không nên bị nuốt hoặc khắc phục bằng cách mở public?
2. Thiết kế fallback: product details về canonical DB có giới hạn; search trả 503 có thông báo hợp lý.
3. Cần circuit breaker/rate limit thế nào để tránh DB quá tải?
4. Những metrics nào phân biệt lỗi auth, network, query và dependency outage?

**Gợi ý:** cô lập phụ thuộc tùy nghiệp vụ, đặt allowlist cụ thể, phục hồi credentials/role theo pipeline; checkout nên ưu tiên tính đúng và sẵn sàng theo SLO.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Điều đúng hơn |
| --- | --- |
| “NoSQL luôn nhanh hơn SQL.” | Tốc độ phụ thuộc **access pattern, indexes, workload, partitioning và hardware** |
| “Redis/Tair có replica nên cache không bao giờ mất dữ liệu.” | Eviction, TTL, failover và sai logic vẫn có thể làm mất hoặc lỗi dữ liệu |
| “Cache-aside tự nhất quán với RDS.” | Invalidation không nguyên tử với DB commit, phải định nghĩa stale window |
| “MongoDB không có schema nên không cần validation.” | Cần data contract, indexes, schema version và migration |
| “MongoDB không hỗ trợ transaction.” | Có transactions ở topology/versions phù hợp, nhưng có chi phí và giới hạn |
| “Thêm shard sẽ sửa mọi truy vấn MongoDB chậm.” | Shard key/index/query plan vẫn là yếu tố then chốt |
| “Wide-column nghĩa là một JSON blob khổng lồ.” | Data model là primary key, sparse attributes, version/TTL và range access |
| “Tablestore SQL có đầy đủ ACID/JOIN như RDS.” | Có SQL query interface nhưng giới hạn và consistency theo access path |
| “Global secondary index và local index luôn cùng consistency.” | Tablestore local đồng bộ/strong, global asynchronous/eventual theo docs |
| “Search index trả ngay bản ghi vừa ghi.” | Index pipeline có lag/refresh, phải đo freshness |
| “Elasticsearch và Alibaba Cloud OpenSearch là cùng một engine.” | Hai sản phẩm khác nhau; cũng đừng nhầm OpenSearch thương mại với dự án mã nguồn mở cùng tên |
| “Search index có thể làm nguồn duy nhất cho thanh toán.” | Nên dùng database canonical đáp ứng transaction/invariants |
| “Một cache key TTL 60 giây có nghĩa mọi người luôn thấy dữ liệu mới trong 60 giây.” | TTL chỉ giới hạn thời gian tồn tại của một entry; concurrent fills/invalidation có thể làm stale và cần kiểm chứng |
| “Bật replica là đã có disaster recovery.” | Replicas không thay backup/PITR/restore test và đa region |
| “Private endpoint nghĩa là không cần auth.” | VPC, whitelist, database user/role, TLS và audit là các lớp riêng |
| “Serverless database luôn không mất phí khi idle.” | Storage, reserved capacity, indexes, snapshots và resources có thể vẫn tính phí |
| “Tìm được một sản phẩm trong demo là đủ để đánh giá search.” | Phải đo relevance trên tập queries, typo, tiếng Việt, latency và cost |

## 20. Checklist vận hành trước khi chọn production

- [ ] Đã viết **workload profile** với queries, QPS peak, p95/p99, data volume/growth, retention.
- [ ] Đã nêu rõ **canonical source of truth** và các cache/read models có thể xây lại.
- [ ] Đã xác định yêu cầu **consistency cho từng operation/index**, không chỉ cho sản phẩm.
- [ ] Đã PoC RDS/index cơ bản trước khi thêm nhiều NoSQL services.
- [ ] Tair có TTL, eviction policy, hot-key handling, cache-miss protection và monitoring.
- [ ] Với Tair, auth/whitelist/private VPC/TLS đúng edition, đã kiểm thử reconnect và incident revocation.
- [ ] MongoDB có document boundaries, validation, index theo query, replica/shard key review.
- [ ] MongoDB backup/restore, read/write concerns, transaction limits và change stream resume đã được xét.
- [ ] Tablestore/Lindorm key distribution/partitioning được kiểm chứng bằng dữ liệu thực; không có hot partition nghiêm trọng.
- [ ] Tablestore local/global/search indexes được chọn theo consistency/freshness, không dùng eventual COUNT cho nghiệp vụ yêu cầu chính xác tức thời.
- [ ] Lindorm engine/API compatibility, scaling và storage tier đã được PoC nếu di trú HBase/Cassandra.
- [ ] Search engine có mapping/analyzer, ranking metrics, aliases/reindex rollback và lifecycle retention.
- [ ] Đã phân biệt chính xác Elasticsearch với Alibaba Cloud OpenSearch và API của từng edition.
- [ ] Search index có ingestion/CDC pipeline, stable document ID, version check, retry và reconciliation.
- [ ] Search chỉ chứa các dữ liệu cần cho truy vấn và có **tenant/field-level authorization** phù hợp.
- [ ] Tất cả data planes dùng VPC, least privilege, secret management, TLS và audit; không mở public chỉ để sửa timeout.
- [ ] RPO/RTO được phê duyệt và đã **thử backup/restore/reindex**, không chỉ có replication.
- [ ] Có dashboards và alerts cho cache miss storms, Mongo slow queries, wide-table hotspots, shard health, indexing lag.
- [ ] Có bounded retry, circuit breaker, timeout, backpressure và degradation khi một datastore lỗi.
- [ ] Đã đối chiếu **cost/1 triệu transactions**, replication/index copies, network, CDC, logging và retention.
- [ ] Tài nguyên lab/PoC không cần thiết đã được dọn đúng quy trình, có owner và budget alert.

## 21. Tài liệu chính thức tham khảo

Các nguồn Alibaba Cloud dưới đây được đối chiếu theo thông tin đến tháng **11/2026**. Kiểm tra lại **region, edition, version, compatibility, limits và pricing** trong tài khoản trước khi cấu hình production.

### Tair và Redis-compatible cache

- [Tair — What is Tair (Redis OSS-compatible)?](https://www.alibabacloud.com/help/en/redis/product-overview/what-is-apsaradb-for-redis) — Redis compatibility và editions.
- [Tair — Product selection guide](https://www.alibabacloud.com/help/en/redis/product-overview/select-an-apsaradb-for-redis-instance/) — DRAM, NVM, ESSD, HA và cost trade-offs.
- [Tair — Configure IP whitelist](https://www.alibabacloud.com/help/en/redis/user-guide/configure-whitelists) — default deny, source IP và SG association.
- [Tair — Enable TLS encryption](https://www.alibabacloud.com/help/en/redis/user-guide/enable-tls-encryption) — edition/version support, certificate và restart caveat.
- [Tair — Authentication methods](https://www.alibabacloud.com/help/en/redis/user-guide/logon-methods) — password-only, username/password và VPC password-free.
- [Tair — Redis 4.0 EOS](https://www.alibabacloud.com/help/en/redis/product-overview/end-of-full-support-for-redis-4-0) — kết thúc dịch vụ 25/09/2026.

### MongoDB document store

- [ApsaraDB for MongoDB — Features and capabilities](https://www.alibabacloud.com/help/en/mongodb/product-overview/functions-and-features) — standalone, replica set, sharding, HA và security.
- [ApsaraDB for MongoDB — Sharded cluster instances](https://www.alibabacloud.com/help/en/mongodb/product-overview/sharded-cluster-instances) — mongos, shards, config server.
- [ApsaraDB for MongoDB — Product architecture](https://www.alibabacloud.com/help/en/mongodb/product-overview/architecture/) — backup/HA/monitoring services.
- [ApsaraDB for MongoDB — Change streams best practices](https://www.alibabacloud.com/help/en/mongodb/use-cases/change-stream-introduction-and-best-practices) — CDC và resume mechanism.

### Tablestore và Lindorm wide-column

- [Tablestore — Wide Column Model](https://www.alibabacloud.com/help/en/tablestore/overview-of-widecolumn/) — row/column/time, primary keys, TTL.
- [Tablestore — Secondary and search index selection](https://www.alibabacloud.com/help/en/tablestore/use-cases/index-selection-best-practices) — local/global consistency và query coverage.
- [Tablestore — Search Index overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/search-index-introduction-of-tablestore/) — inverted index, query/aggregation/geo.
- [Tablestore — Choose SQL query method](https://www.alibabacloud.com/help/en/tablestore/select-a-query-method-when-i-use-sql-to-query-data) — strong/eventual mapping và index routing.
- [Tablestore — Authorization management](https://www.alibabacloud.com/help/en/tablestore/table-store-service/access-control-of-tablestore/) — RAM, Control Policy, Network ACL, Instance Policy.
- [Lindorm — What is Lindorm?](https://www.alibabacloud.com/help/en/lindorm/product-overview/product-introduction-overview) — multi-model architecture, compatible APIs.
- [Lindorm — Engines and selection](https://www.alibabacloud.com/help/en/lindorm/product-overview/select-data-engines) — wide-table, time-series, search, streaming.
- [Lindorm — Architecture](https://www.alibabacloud.com/help/en/lindorm/product-overview/architecture) — LindormTable partitioning, replicas và storage.

### Tìm kiếm, dữ liệu dẫn xuất và khôi phục

- [Alibaba Cloud Elasticsearch — Product overview](https://www.alibabacloud.com/help/en/es/product-overview/what-is-alibaba-cloud-elasticsearch) — Lucene/Elastic Stack và use cases.
- [Alibaba Cloud Elasticsearch — High availability](https://www.alibabacloud.com/help/en/es/product-overview/high-availability) — replication, zones, backup.
- [Alibaba Cloud Elasticsearch — Access control](https://www.alibabacloud.com/help/en/es/security-and-compliance/access-control-methods-for-elasticsearch-clusters) — VPC/whitelist, authentication, X-Pack RBAC.
- [Alibaba Cloud Elasticsearch — Snapshot backup and restore](https://www.alibabacloud.com/help/en/es/user-guide/create-automatic-snapshots-and-restore-data-from-automatic-snapshots) — giới hạn backup/retention.
- [Alibaba Cloud OpenSearch — Product introduction](https://www.alibabacloud.com/help/en/open-search/what-is-opensearch-2) — industry search, retrieval, vector/AI editions.
- [Data Transmission Service — Supported databases](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/) — danh sách cặp source/destination được hỗ trợ.
- [Data Transmission Service — Synchronization scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/data-synchronization-scenarios) — full + incremental sync, migration và CDC.
