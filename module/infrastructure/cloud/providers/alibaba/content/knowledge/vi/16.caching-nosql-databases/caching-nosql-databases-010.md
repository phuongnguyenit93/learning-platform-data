# Alibaba Cloud Elasticsearch và thiết kế chỉ mục tìm kiếm

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud: quản trị tài khoản/RAM, VPC, ECS và OSS, cơ sở dữ liệu, container, serverless, tích hợp sự kiện, theo dõi hiệu năng, bảo mật và chi phí. Bài thuộc chương **Cache và cơ sở dữ liệu NoSQL** này giới thiệu **Alibaba Cloud Elasticsearch (ES)** như một **search and analytics engine được quản lý**, nhấn mạnh kỹ năng **thiết kế chỉ mục tìm kiếm (search index design)** chứ không chỉ biết gõ câu truy vấn.

Bài toán xuyên suốt: một nền tảng học trực tuyến lưu **khóa học, giảng viên, giá, trạng thái xuất bản và đăng ký học** trong **ApsaraDB RDS**. Người học muốn tìm “lập trình Java”, lọc danh mục, sắp xếp theo ngày/rating, autocomplete và xem số khóa học theo từng cấp độ. Nếu dùng `LIKE '%java%'` trên nhiều bảng SQL với hàng triệu bản ghi, truy vấn có thể tốn I/O và khó xếp hạng độ liên quan. Elasticsearch sử dụng **inverted index** cho tìm kiếm toàn văn, kết hợp **keyword/numeric/date/geo fields**, filter và aggregation để phục vụ những yêu cầu đó.

**Quy tắc trọng tâm:** RDS vẫn là **nguồn sự thật cho giao dịch**, còn Elasticsearch thường là **bản chiếu (search projection) có thể tái xây dựng**. Dữ liệu được đồng bộ qua DTS/CDC hoặc một pipeline đáng tin cậy; search index có thể trễ so với transaction vừa commit. Thiết kế đúng mapping/analyzer/shard/alias và vòng đời dữ liệu sẽ tác động trực tiếp đến **tính đúng của kết quả, độ trễ p95, khả năng mở rộng và chi phí**.

> **Phạm vi:** các ví dụ REST DSL bên dưới sử dụng những API phổ biến ở Elasticsearch **7.x/8.x** trên Alibaba Cloud. Tài liệu sản phẩm cập nhật **2026** phân biệt Standard Edition, các Enhanced Editions và AI Engine Edition; **không mặc định** mọi plugin, analyzer, ILM API hay vector feature có ở tất cả phiên bản/edition/Region. Trước khi áp dụng, kiểm tra phiên bản **thực sự được Console cung cấp** và tính tương thích của REST client/SDK.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Elasticsearch, RDS, Redis/Tair, OpenSearch và OSS**, giải thích vì sao ES không phải primary transactional database.
2. Mô tả quan hệ **cluster → node → index → primary shard/replica → document → field/mapping/analyzer**.
3. Chọn **Alibaba Cloud Elasticsearch edition/version**, Region/VPC, data nodes, Kibana access và security theo workload.
4. Thiết kế **mapping** với `text`, `keyword`, numeric, `date`, `geo_point`, `object`, `nested`; kiểm soát **dynamic mapping explosion**.
5. Thiết lập **analysis chain** gồm character filter, tokenizer và token filters; phân biệt index-time và search-time analyzer, nhất là với tiếng Việt.
6. Viết Search DSL: `match`/`multi_match`/`term`, `bool.filter/must/should`, `range`, `sort`, `aggregations` và phân trang `search_after`.
7. Tính **primary shards, replica count, dung lượng/indexing overhead**, biết khi nào nên đặt 1 shard và khi nào cần nhiều shards.
8. Sử dụng **index template, aliases, reindex, rollover/ILM** theo edition có hỗ trợ để thay mapping và quản lý retention.
9. Thiết kế ingest từ **RDS MySQL → DTS/CDC → ES** với stable document ID, upsert/delete, ordering, backfill và reconciliation.
10. Vận hành quyền **RAM + X-Pack RBAC**, whitelist, private endpoint, TLS, snapshot và alert cho `green/yellow/red`.
11. Thực hành tạo index, nạp tài liệu mẫu, tìm kiếm, aggregation, so sánh analyzer, quan sát shard/health và xóa tài nguyên lab an toàn.
12. Giải thích đánh đổi giữa độ liên quan, chính xác lọc tenant, tốc độ index/search, khả năng chịu lỗi và tổng chi phí cluster.

## 2. Elasticsearch giải quyết vấn đề gì trong hệ sinh thái Alibaba Cloud?

### 2.1. Tìm kiếm khác giao dịch và cache

| Dịch vụ | Mô hình dữ liệu và mục tiêu | Ví dụ trên nền tảng học tập | Điều **không nên** kỳ vọng |
| --- | --- | --- | --- |
| **ApsaraDB RDS** | SQL, giao dịch ACID, quan hệ và dữ liệu gốc | Ghi danh, thanh toán, thay đổi giá/khóa học | Ranking full-text đa trường phức tạp là mục tiêu chính |
| **Alibaba Cloud Elasticsearch** | Tìm kiếm toàn văn/structured filter, aggregations, relevance | Tìm khóa học và gợi ý theo chủ đề, lọc rating/category | Thay thế RDS cho tất cả transaction và tính nhất quán ngay lập tức |
| **Tair/Redis-compatible cache** | Key-value, latency thấp, TTL, ephemeral cache | Cache kết quả/API, rate-limit counters | Full-text inverted-index search như ES |
| **OSS** | Object storage cho ảnh, video, tệp lớn | Lưu thumbnail, video bài giảng và tài liệu | Truy vấn full-text theo nội dung object mà không có pipeline index |
| **OpenSearch** | Nền tảng tìm kiếm/đề xuất khác của Alibaba Cloud | Các use case search/ranking riêng | Không phải cùng API/đơn giá/behavior với Elasticsearch |
| **Simple Log Service (SLS)** | Thu thập, lưu và truy vấn log/observability | Log truy cập API và audit | Mọi loại search application đều nên tự chuyển sang SLS |

**Elasticsearch không phải cache thay thế Redis/Tair**: ES lưu index bền hơn một ephemeral cache thông thường, nhưng kết quả search có **near-real-time visibility**, replication, refresh và shard consistency riêng. Ngược lại, Redis/Tair không tự biết tokenize văn bản và ranking BM25.

### 2.2. Kiến trúc tham chiếu: RDS giữ dữ liệu, ES phục vụ search

~~~mermaid
flowchart LR
  U["Web / Mobile"] --> API["Spring Boot API trên ECS/ACK"]
  API -->|"Giao dịch"| RDS["ApsaraDB RDS: source of truth"]
  API -->|"Tìm kiếm HTTP/REST"| ES["Alibaba Cloud Elasticsearch"]
  RDS -->|"DTS CDC / outbox / pipeline"| SYNC["Indexer + transform + dedupe"]
  SYNC --> ES
  ES --> RESULT["IDs + score + facets"]
  RESULT --> API
  API -->|"Authorize tenant, enrich nếu cần"| U
  API --> OSS["OSS: media và thumbnail"]
  MON["CloudMonitor / ES monitoring"] -.-> ES
  MON -.-> SYNC
~~~

**Không cho trình duyệt gọi trực tiếp ES bằng tài khoản `elastic`.** API chịu trách nhiệm xác thực user, xác định `tenant_id` đã được cấp quyền, bổ sung filter và giới hạn query. Search document chứa **dữ liệu công khai/được cho phép**, không tự động nhân bản toàn bộ thông tin nhạy cảm trong RDS.

### 2.3. Luồng thay đổi dữ liệu và độ trễ

Một giảng viên đổi tên khóa học:

1. Backend cập nhật hàng RDS và commit transaction.
2. DTS/CDC hoặc outbox chuyển event; indexer biến row thành search document.
3. Indexer gọi `PUT /index/_doc/{id}` hoặc `_update`.
4. Elasticsearch ghi vào engine và sau **refresh** document mới trở nên searchable.
5. Search API trả kết quả mới khi quá trình đồng bộ + refresh đã hoàn tất.

**Độ trễ nhìn thấy trên search** xấp xỉ:

\[
T_{\text{visibility}} =
T_{\text{CDC/pipeline}}+
T_{\text{indexing}}+
T_{\text{refresh}}+
T_{\text{query propagation}}.
\]

Đây là mô hình tư duy, không phải SLA số học cố định. Truy vấn ngay sau khi RDS commit có thể thấy **tên cũ** trong ES; nếu cần read-after-write tuyệt đối cho màn hình chỉnh sửa, đọc lại từ **RDS** hoặc dùng cơ chế wait/ack được thiết kế. `refresh=wait_for` chỉ đợi một refresh cho **lệnh ghi vào ES**, **không** đảm bảo CDC đã chuyển toàn bộ transaction từ RDS.

## 3. Alibaba Cloud Elasticsearch: edition, version và hạ tầng cluster

### 3.1. Chọn edition/version theo mục tiêu

Theo **Features by Version** của Alibaba Cloud Elasticsearch cập nhật tháng 8/2026, catalog có các nhóm **Standard Edition** và **self-developed Enhanced Editions**; Enhanced bao gồm **Vector Enhanced** và **Kernel-enhanced**, với tập version và chức năng khác nhau. Ngoài ra có tài liệu riêng của **AI Engine Edition** với mô hình chỉ mục/vòng đời riêng.

| Hướng lựa chọn | Khi phù hợp | Điều phải kiểm chứng |
| --- | --- | --- |
| **Standard Edition** | Cần hành vi API Elasticsearch thông thường, X-Pack và hệ sinh thái plugin phù hợp | Elasticsearch major/minor, control architecture, feature/plugin compatibility |
| **Kernel-enhanced Edition** | Search/log workloads cần các tối ưu kernel chuyên biệt | Version được bán ở Region, các API/tính năng hỗ trợ |
| **Vector Enhanced Edition** | Full-text + vector/hybrid/AI search nếu workload thực sự cần | Vector dimensions, kNN API, quantization/feature limits, billing |
| **AI Engine Edition** | Kiến trúc AI/search engine chuyên dụng của sản phẩm riêng | Không mặc định có `_ilm/*`, hot/warm/cold tiers theo ES truyền thống |

Thông tin hướng dẫn sản phẩm năm 2026 nêu **Vector Enhanced 8.17/8.15** và **Kernel-enhanced 7.16/7.10/6.7** như những lựa chọn tại thời điểm tài liệu; đây **không phải** lời hứa mọi version có ở mọi tài khoản/Region. Hãy kiểm tra Console tại thời điểm mua. Trong bài lab ưu tiên **một Standard/compatible Elasticsearch 8.x** có hỗ trợ các REST DSL đã dùng.

**Quan trọng:** Tài liệu **AI Engine Edition** nêu rõ các API **`_ilm/*`, `index.lifecycle.*` và hot/warm/cold/frozen data-tier truyền thống không được hỗ trợ**. Nếu chọn AI Engine Edition, dùng **Data Stream Lifecycle hoặc external scheduler** theo khả năng sản phẩm, không copy ILM policy trong bài vào rồi giả định sẽ chạy.

### 3.2. Những thành phần của cluster

| Thành phần | Chức năng | Cần quan sát |
| --- | --- | --- |
| **Cluster manager/master-eligible node** | Quản lý metadata, mappings, shard allocation và cluster state | Election, cluster-state heap/latency, quorum |
| **Data node** | Lưu Lucene indices, indexing và xử lý search | CPU, JVM heap, disk, I/O, shard count |
| **Coordinating node** | Nhận request, phân phối search, gom kết quả | Search fan-out, heap, latency |
| **Kibana** | Dev Tools, dashboard, quản trị qua giao diện | Access whitelist, auth, UI version |
| **Primary shard** | Phân vùng chính của một index | Write routing và số bản chính |
| **Replica shard** | Bản sao của primary trên node khác | Read throughput và chịu lỗi node; tốn thêm storage |
| **Snapshot repository** | Bản backup và công cụ restore | Retention, backup success, cross-cluster restore |

Không phải mọi instance type có node role tách riêng. Với **production**, cần xem kiến trúc HA/nhiều data nodes, dedicated master nếu workload yêu cầu và khả năng triển khai Multi-Zone theo product matrix. Một cluster 1 data node dù đặt `number_of_replicas:1` cũng **không thể đặt replica trên cùng node chứa primary**.

### 3.3. Region, VPC, vSwitch và Kibana access

Alibaba Cloud Elasticsearch được tạo trong **VPC**. Theo tài liệu tạo cluster năm 2026, network type hỗ trợ là **VPC**; nên đặt ECS/ACK/indexer cùng Region/VPC khi cần kết nối private và có đường mạng phù hợp.

- **Region**: vị trí dữ liệu, giá, latency, edition/version inventory và compliance.
- **Zone/vSwitch**: subnet có IP/dung lượng cho cluster; Multi-Zone cần thiết kế theo khả năng sản phẩm.
- **Data-node type/storage**: CPU/RAM/JVM, SSD/ESSD/cloud disk và hiệu năng theo instance.
- **Kibana**: một số cluster dùng control architecture **v2** hoặc **v3**, phương thức login và endpoint/port khác nhau; không hardcode URL/port từ bài cũ.
- **Private endpoint**: ứng dụng trong VPC kết nối internal Elasticsearch endpoint; không public cluster chỉ để tiện test.
- **Whitelist + X-Pack auth/RBAC**: kiểm soát độc lập network và quyền Elasticsearch.
- **Billing**: subscription ổn định dài hạn, pay-as-you-go phù hợp lab/tạm thời; không giả định cluster không còn request thì ngừng tính phí.

### 3.4. Kiến trúc production khác lab một node

| Môi trường | Thiết kế | Hạn chế |
| --- | --- | --- |
| **Lab** | Cluster nhỏ, index 1 primary / 0 replica để quan sát | Không chịu lỗi data node, không dùng dữ liệu thật |
| **Staging** | Tối thiểu đủ data nodes để có replica, network/auth gần production | Benchmark còn phụ thuộc data distribution |
| **Production** | Nhiều data nodes, replica, cấu hình AZ/fault tolerance, backup/snapshot | Chi phí cao hơn và phải kiểm thử failover/throttle |
| **Log/time-series lớn** | Time-based indices + rollover + retention và tiers theo hỗ trợ | Cần quản lý số shards và lifecycle |
| **Hybrid/vector search** | Kiểm chứng edition hỗ trợ vector/kNN + filter | Tốn CPU/RAM/storage, recall/latency cần đo |

## 4. Index, document, shard, replica và dung lượng

### 4.1. Các khái niệm không thể hoán đổi

- **Index**: tập document có cùng mapping/settings; gần với "bảng tìm kiếm", nhưng **không** có transaction và JOIN kiểu RDS.
- **Document**: JSON object có `_id`, `_source` và các fields được mapping.
- **Field**: dữ liệu typed như `keyword`, `text`, `long`, `date`.
- **Mapping**: schema search/index của fields, analyzer và nested relation.
- **Primary shard**: một phân vùng Lucene của index, quyết định số phân vùng write.
- **Replica shard**: bản sao primary trên node khác, giúp phục hồi node/đọc song song nhưng không thay backup.
- **Segment**: cấu trúc Lucene nội bộ được tạo/merge theo indexing lifecycle; việc xóa document có thể để lại tombstones cho tới lúc merge.
- **Refresh**: làm những thay đổi đã index trở nên searchable; **không** tương đương fsync/backup.
- **Alias**: tên logic trỏ tới một hoặc nhiều index; giúp đổi index phía sau mà không đổi URL search của app.

~~~mermaid
flowchart TB
  ALIAS["Alias courses-read"] --> IDX["Index courses-v1"]
  IDX --> P0["Primary shard 0"]
  IDX --> P1["Primary shard 1"]
  P0 --> R0["Replica shard 0 — khác data node"]
  P1 --> R1["Replica shard 1 — khác data node"]
  P0 --> L0["Lucene segments/documents"]
  P1 --> L1["Lucene segments/documents"]
~~~

### 4.2. Ước tính số primary shards

Tài liệu sizing Alibaba Cloud ES (2026) khuyến nghị **tham khảo** kích thước mỗi shard **không quá khoảng 30 GiB**, trường hợp đặc biệt có thể **50 GiB**, và log/index rất lớn có hướng dẫn riêng đến **100 GiB**. Đó là **điểm bắt đầu thiết kế**, không phải quota cứng hoặc chỉ tiêu tối ưu cho mọi workload. Còn phải xét số data nodes, heap, search fan-out, ingestion TPS và retention.

Công thức ước tính ban đầu:

\[
P_{\text{base}} =
\left\lceil \frac{D_{\text{primary}}}{S_{\text{target/shard}}} \right\rceil,
\qquad
D_{\text{total}} \approx D_{\text{primary}}(1+R),
\]

với:

- `P`: số primary shards.
- `D_primary`: tổng lượng **đã index trên primary**, **không nhất thiết bằng JSON gốc**.
- `S_target/shard`: mục tiêu kích thước shard, ví dụ 25–30 GiB để thử.
- `R`: số replica trên mỗi primary.
- `D_total`: storage cho shard copies, **chưa** bao gồm merge/temp, logs, filesystem và headroom.

**Ví dụ giả định:** dữ liệu primary sau indexing là **120 GiB**, mục tiêu **30 GiB/shard**, nên `ceil(120/30)=4 primary shards`. Nếu đặt **1 replica**, tổng shard copies = **4 × (1+1) = 8**, logical bytes dữ liệu khoảng **240 GiB** trước overhead. Không phải ES chắc chắn xếp đều 8 shards trên 4 node, và cũng không thể chọn 4 chỉ vì đang có 4 nodes; cần kiểm chứng shard allocation theo từng node và AZ.

Nếu toàn bộ index chỉ **8 GiB**, chọn **1 primary** thường hợp lý hơn 8 primary shards nhỏ. Quá nhiều shards tạo overhead metadata, file descriptors, heap, search coordination, khiến cluster có nhiều index nhỏ mất ổn định.

### 4.3. Primary count và replica count khác nhau khi thay đổi

| Thuộc tính | Khi nào chọn | Có thể đổi thế nào |
| --- | --- | --- |
| `index.number_of_shards` | Chủ yếu khi **tạo index** | Không đổi trực tiếp trên open index; dùng reindex hoặc split/shrink theo điều kiện |
| `index.number_of_replicas` | Khi tạo, có thể điều chỉnh | Thường cập nhật online; tăng replicas cần data nodes khác để allocation |
| `index.refresh_interval` | Khi thiết kế write vs search visibility | Có thể update; refresh quá thường xuyên tăng indexing overhead |
| `index.mapping` | Chủ yếu xác định trước khi ingest | Có thể thêm fields hoặc đổi một số settings; **đổi kiểu field đã index thường cần reindex** |
| `analysis.analyzer` dùng ở field | Thiết kế trước khi index document | Thay analyzer hiện tại thường yêu cầu index mới và reindex |

**Đừng tăng primary shards từ 1 lên 10 bằng cách `PUT settings` rồi chờ ES tự chia dữ liệu.** Với index đang có, dùng `_reindex` sang index mới hoặc `_split` có preconditions, và alias cutover.

### 4.4. Replica, HA và backup là ba câu chuyện khác nhau

- Một replica bảo vệ khả năng phục vụ khi **một data node** hỏng, nếu replica nằm trên node khác và quorum/cluster state còn ổn.
- Replicas **không chống xóa nhầm index hoặc document**: thao tác xóa được replicate.
- Replicas cũng không tự bảo vệ khỏi **lỗi logic, ransomware credentials hoặc mất toàn Region**.
- **Snapshot** cần có lịch, retention và restore test; snapshot tự động của Alibaba Cloud có các giới hạn riêng và **không đồng nghĩa DR cross-Region**.
- Với Lab 1 node, `number_of_replicas:0` giúp cluster index có thể green, nhưng **đó là sự đánh đổi cố ý để học**, tuyệt đối không dùng như production HA.

### 4.5. Số shards tác động đến search như thế nào?

Một truy vấn search có thể được fan-out đến nhiều shards rồi gom top-k/aggregations:

\[
T_{\text{search}} \approx T_{\text{coordinator}}
+ T_{\text{slowest shard}}
+ T_{\text{merge/network}}.
\]

Đây là mô hình khái niệm, không phải công thức benchmark. Nhiều shards vừa đủ có thể tăng song song và phân tải; **quá nhiều** tạo overhead coordinator/thread pools và tăng tail latency. Quá ít shards khiến một shard quá lớn hoặc write hotspot, khó mở rộng. Cần **load test với corpus và query mix thực**.

## 5. Thiết kế mapping: schema tìm kiếm theo use case

### 5.1. Tách search document khỏi mô hình quan hệ

RDS có các bảng `courses`, `instructors`, `categories`, `sessions`; ES thường lưu một **search document đã denormalize** để query ít lần và xếp hạng tốt:

~~~json
{
  "course_id": "course-1001",
  "tenant_id": "tenant-42",
  "title": "Lập trình Java từ cơ bản",
  "description": "Học Java, Spring Boot và API thực hành",
  "category": "programming",
  "tags": ["java", "spring-boot"],
  "price": 1299000.0,
  "rating": 4.7,
  "enrollment_count": 825,
  "status": "published",
  "published_at": "2026-11-20T08:30:00Z",
  "instructor": {"id": "teacher-7", "name": "Giảng viên A"},
  "sessions": [
    {"language": "vi", "level": "beginner"},
    {"language": "en", "level": "intermediate"}
  ]
}
~~~

Không copy toàn bộ customer PII, thẻ thanh toán hoặc secret từ RDS sang Elasticsearch. Denormalization làm search nhanh hơn JOIN, nhưng khi tên giảng viên đổi phải cập nhật các document đã lặp tên.

### 5.2. Chọn field types từ câu hỏi truy vấn

| Dữ liệu | Mapping type | Query pattern | Lưu ý |
| --- | --- | --- | --- |
| `title`, `description` | `text` | Full-text `match`, phrase và BM25 | Analyzer ảnh hưởng tokens |
| `tenant_id`, `course_id` | `keyword` | Exact `term`, sort/facet | Không tokenize ID |
| `status`, `category`, `tags` | `keyword` | Filter, aggregation | Array string dùng type keyword, không cần array type |
| `published_at` | `date` | Range, sort, time histogram | Lưu ISO 8601 UTC |
| `price` | `scaled_float` hoặc số nguyên đơn vị tiền nhỏ | Range/sort, hiển thị | ES không thay ledger RDS |
| `rating` | `float` | Sort/range/scoring | Kiểm tra nguồn cập nhật |
| `enrollment_count` | `integer/long` | Popularity và sort | Đồng bộ state version |
| `instructor` | `object` | Những thuộc tính một đối tượng | Không phải SQL JOIN |
| `sessions` | `nested` | Match nhiều điều kiện trong **cùng item** | Tốn hidden docs/queries hơn object |
| `location` | `geo_point` | Geo distance | Phải chuẩn hóa kinh/vĩ độ |
| `embedding` | `dense_vector` (nếu hỗ trợ) | kNN/hybrid search | Dimension và index settings theo edition |

### 5.3. Mapping lab rõ ràng, không để dynamic type tùy ý

Khối lệnh này dành cho **Kibana Dev Tools** (method + path + JSON). Nó dùng **1 primary, 0 replica chỉ cho lab 1 node**. Production cần tính số shards và replica theo fault domains, throughput và storage.

~~~http
PUT /learning-courses-lab-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "1s",
    "analysis": {
      "analyzer": {
        "vi_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "course_id": {"type": "keyword"},
      "tenant_id": {"type": "keyword"},
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "folded": {"type": "text", "analyzer": "vi_folded"},
          "raw": {"type": "keyword", "ignore_above": 256}
        }
      },
      "description": {"type": "text", "analyzer": "standard"},
      "category": {"type": "keyword"},
      "tags": {"type": "keyword"},
      "price": {"type": "scaled_float", "scaling_factor": 100},
      "rating": {"type": "float"},
      "enrollment_count": {"type": "integer"},
      "status": {"type": "keyword"},
      "published_at": {"type": "date"},
      "instructor": {
        "properties": {
          "id": {"type": "keyword"},
          "name": {"type": "text", "fields": {"raw": {"type": "keyword"}}}
        }
      },
      "sessions": {
        "type": "nested",
        "properties": {
          "language": {"type": "keyword"},
          "level": {"type": "keyword"}
        }
      }
    }
  }
}
~~~

`dynamic: strict` trả lỗi khi ingest field không có trong mapping, giúp phát hiện schema drift trước khi index phình ra. Indexer phải tạo đúng các fields được phép. Nếu muốn giữ metadata phụ nhưng **không index**, cân nhắc `dynamic: false` hoặc trường object riêng. Đừng nâng `index.mapping.total_fields.limit` mà không xử lý nguyên nhân field explosion.

### 5.4. `text`, `keyword` và multi-fields

Với cùng title:

- `title`: text cho `match`, `match_phrase` và relevance.
- `title.folded`: text phân tích theo analyzer bỏ dấu, giúp người dùng nhập không dấu.
- `title.raw`: keyword nguyên giá trị, dùng exact match, sort/aggregation khi phù hợp.

`term` query trên `title` dạng `text` tìm **token chính xác**, không tự tokenize literal; dùng `match` cho ngôn ngữ tự nhiên. Không bật `fielddata=true` để sort/aggregation text đại trà vì có nguy cơ dùng nhiều JVM heap; ưu tiên `keyword` subfield. Với `ignore_above:256`, title dài có thể không xuất hiện trong `title.raw` dù vẫn có ở `_source`.

### 5.5. `object` và `nested`: false positive của mảng object

Từ tài liệu:

~~~json
{"sessions":[
  {"language":"vi","level":"beginner"},
  {"language":"en","level":"intermediate"}
]}
~~~

Nếu `sessions` là `object` thường, query đồng thời `language=vi`, `level=intermediate` có thể match **qua hai item khác nhau** do flatten. Với `nested`, cả hai điều kiện phải nằm trên **cùng một session**:

~~~http
GET /learning-courses-lab-v1/_search
{
  "query": {
    "nested": {
      "path": "sessions",
      "query": {
        "bool": {
          "filter": [
            {"term": {"sessions.language": "vi"}},
            {"term": {"sessions.level": "beginner"}}
          ]
        }
      }
    }
  }
}
~~~

Không dùng nested cho mọi object: nó tạo hidden Lucene docs và tốn search/indexing hơn. Single object như `instructor` có thể là object bình thường.

### 5.6. Schema evolution và reindex

Đổi field từ `keyword` sang `text`, đổi index-time analyzer, hoặc chia field mới thường **không thể cập nhật dữ liệu đã index tại chỗ**. Cần:

1. Version schema trong Git/release manifest.
2. Tạo `learning-courses-v2` với mapping mới.
3. Backfill từ RDS hoặc `_reindex` theo điều kiện engine.
4. Bắt kịp CDC, kiểm tra document counts, data correctness và latency.
5. Chuyển read/write aliases có kiểm soát, giữ đường rollback.
6. Chỉ xóa v1 sau khi hết cửa sổ rollback.

Lệnh `PUT /index/_mapping` có thể thêm fields mới trong nhiều trường hợp, nhưng **không có nghĩa sửa bất kỳ type/analyzer đã tồn tại mà không reindex**.

## 6. Analyzer và chất lượng tìm kiếm tiếng Việt

### 6.1. Analyzer pipeline

~~~mermaid
flowchart LR
  RAW["'Lập trình Java từ cơ bản'"] --> CHAR["Character filters nếu cần"]
  CHAR --> TOKEN["Tokenizer: standard / plugin"]
  TOKEN --> FILTER["Token filters: lowercase / asciifolding / synonym"]
  FILTER --> INV["Inverted index: token -> document IDs"]
  Q["Query text của người học"] --> QA["Search analyzer"]
  QA --> MATCH["Token matching + BM25 scoring"]
  INV --> MATCH
~~~

- **Character filter** tiền xử lý input (ví dụ chuẩn hóa ký tự/HTML).
- **Tokenizer** chia input thành token.
- **Token filter** lowercase, asciifolding, stemming, stop words, synonym, n-gram…
- **Index-time analyzer** quyết định token lưu; **search-time analyzer** tạo token từ query. Hai bên không tương thích có thể không match.

### 6.2. "Bỏ dấu" không đồng nghĩa "tách từ tiếng Việt"

`standard` tokenizer dùng quy tắc Unicode chung, không hiểu toàn bộ các từ ghép tiếng Việt như `công nghệ thông tin` hoặc `học máy`. `asciifolding` giúp biến thể có/không dấu nhưng **không tự xử lý từ ghép hay nghĩa câu**. Những test cần có:

| Query | Ý định | Kiểm tra |
| --- | --- | --- |
| `lap trinh java` | Nhập không dấu | `title.folded` có match văn bản có dấu không |
| `Lập trình Java` | Đúng cụm | `match_phrase` vs `match` |
| `học máy` | Từ ghép | Analyzer giữ relevance tốt hay trả sai? |
| `C++`, `C#` | Tên ngôn ngữ | Tokenizer có bỏ dấu +/# làm sai nghĩa không |
| `JS` và `JavaScript` | Tên viết tắt | Synonym có false positives không |
| `SQL cơ bản` | Không dấu/viết hoa hỗn hợp | Lowercase, exact tags và boosts |
| `cơ sở dữ liệu` | Search nhiều âm tiết | Precision/recall và phrase boost |

Production có thể đánh giá **plugin phân đoạn tiếng Việt** nhưng chỉ nếu **edition/version/Region** có plugin phù hợp và được cho phép; hoặc pre-segment text tại indexer vào field phụ. Không bịa tên plugin chắc chắn có sẵn.

### 6.3. Dùng API _analyze để quan sát token thật

~~~http
POST /learning-courses-lab-v1/_analyze
{
  "analyzer": "vi_folded",
  "text": [
    "Lập trình Java từ cơ bản",
    "Cơ sở dữ liệu và hệ thống phân tán"
  ]
}
~~~

So sánh:

~~~http
POST /learning-courses-lab-v1/_analyze
{
  "analyzer": "standard",
  "text": "Lập trình Java từ cơ bản"
}
~~~

Ghi lại **`tokens[].token` thực** và so search behavior; đừng giả định Unicode/tokenization cho mọi version cho ra danh sách giống hệt. Với `title.folded`, index và search sử dụng analyzer folded khi không override `search_analyzer`, nên query không dấu có thể match text có dấu.

### 6.4. Synonym, n-gram và fuzziness

- **Synonyms ở index-time** thay tokens đã lưu; đổi quy tắc thường phải reindex.
- **Search-time synonyms** thuận tiện sửa hơn khi engine hỗ trợ reload/version phù hợp.
- **edge_ngram** có thể phục vụ autocomplete theo prefix nhưng tăng index size; dùng completion suggester/search-as-you-type khi phù hợp.
- **Fuzziness** tăng khả năng sửa typo nhưng tốn CPU và có thể match sai tên sản phẩm; không đặt `AUTO` cho mọi query một cách máy móc.
- **Vietnamese stop words** phải test vì loại bỏ "không" có thể đảo nghĩa. Giữ tên riêng và tên kỹ thuật `C++`/`C#` bằng tags keyword khi cần.

### 6.5. Đánh giá relevance bằng dữ liệu có nhãn

| Chỉ số | Diễn giải |
| --- | --- |
| Precision@10 | 10 kết quả đầu có bao nhiêu phù hợp |
| Recall@k | Trong top k có thu hồi đủ kết quả quan trọng? |
| MRR/NDCG@k | Tầm quan trọng của thứ hạng |
| Zero-result rate | Tỷ lệ query không kết quả |
| p95 latency | Độ trễ tail của search |
| Freshness lag | Từ RDS commit tới lúc ES searchable |
| Click/enroll conversion | Người dùng có tìm được bài phù hợp không |

BM25 mặc định chỉ là một phần ranking. Có thể boost `title` cao hơn `description`, dùng business features như rating/enrollment nhưng tránh thiên lệch khóa học nổi tiếng mãi đứng đầu. **Authorization/tenant filter phải bắt buộc, không phụ thuộc điểm BM25**.

## 7. Search DSL: toàn văn, filter, facets, sort và phân trang

### 7.1. Chọn query type cho đúng field

| Query | Dùng cho | Lưu ý |
| --- | --- | --- |
| `match` | `text` title/description | Phân tích query thành tokens theo analyzer |
| `multi_match` | Search qua nhiều text fields | Có thể boost fields |
| `match_phrase` | Cụm từ có thứ tự | Phụ thuộc tokens và khoảng cách |
| `term` / `terms` | `keyword` chính xác: tenant/status/category | Không tự tokenize như `match` |
| `range` | `date`, numeric giá/rating | Dùng type mapping thực |
| `bool.filter` | Tenant, trạng thái, giá | Giới hạn kết quả, không tham gia scoring |
| `bool.must` | Query text bắt buộc | Tham gia scoring |
| `bool.should` | Tín hiệu ưu tiên | Xem `minimum_should_match` |
| `nested` | Nhiều thuộc tính trên cùng nested object | Tránh false positive của object arrays |

**Quyền truy cập không được quyết định từ điểm score.** `tenant_id` bắt buộc lấy từ identity **server-side**, filter exact và xem xét X-Pack DLS/RBAC theo nhu cầu. Đừng để client gửi một tenant tùy ý rồi tin rằng nó đã được kiểm tra.

### 7.2. Ví dụ tìm khóa học xuất bản theo tenant

~~~http
GET /learning-courses-lab-v1/_search
{
  "track_total_hits": true,
  "size": 10,
  "_source": ["course_id", "title", "category", "rating", "price", "published_at"],
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenant_id": "tenant-42"}},
        {"term": {"status": "published"}},
        {"range": {"price": {"lte": 1500000}}}
      ],
      "must": [
        {
          "multi_match": {
            "query": "lap trinh java",
            "fields": ["title^4", "title.folded^3", "description"],
            "type": "best_fields"
          }
        }
      ]
    }
  },
  "sort": [
    {"_score": "desc"},
    {"published_at": "desc"},
    {"course_id": "asc"}
  ]
}
~~~

`title^4` và `title.folded^3` là **boost lab**, không phải giá trị chuẩn. `track_total_hits: true` có thể làm query tốn công hơn để đếm chính xác ở corpus lớn. `course_id` là keyword tie-breaker; đừng dùng sort theo `_id` như một field có doc_values sẵn để scale deep pagination.

### 7.3. Facets/Aggregations theo category và giá

~~~http
GET /learning-courses-lab-v1/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenant_id": "tenant-42"}},
        {"term": {"status": "published"}}
      ]
    }
  },
  "aggs": {
    "by_category": {"terms": {"field": "category", "size": 10}},
    "avg_rating": {"avg": {"field": "rating"}},
    "price_ranges": {
      "range": {
        "field": "price",
        "ranges": [
          {"to": 500000},
          {"from": 500000, "to": 1500000},
          {"from": 1500000}
        ]
      }
    }
  }
}
~~~

Aggregations trên `keyword` và numeric fields phù hợp cho filter UI. `terms` aggregation phân tán có thể trả doc-count approximation/bounds theo shards và size; nếu yêu cầu số liệu tài chính **chính xác tuyệt đối**, tính ở RDS/analytics nguồn và đối soát, không lấy facet count làm sổ cái.

### 7.4. Filter-only search và sort

~~~http
GET /learning-courses-lab-v1/_search
{
  "query": {
    "bool": {"filter": [
      {"term": {"tenant_id": "tenant-42"}},
      {"term": {"category": "programming"}},
      {"range": {"rating": {"gte": 4.0}}}
    ]}
  },
  "sort": [{"published_at": "desc"}, {"course_id": "asc"}],
  "size": 20
}
~~~

Khi không cần độ liên quan text, sort theo fields nghiệp vụ. Filter context có thể giúp caching, nhưng **không bảo đảm query cache luôn hit**: index refresh, query patterns và node memory ảnh hưởng.

### 7.5. Pagination sâu bằng `search_after` và PIT

`from:100000,size:20` có thể yêu cầu ES giữ/sắp xếp khoảng 100.020 hits qua shards, và có thể vượt `index.max_result_window` (mặc định thường 10.000). Với cuộn nhiều trang liên tiếp, dùng `search_after`, kết hợp **Point In Time (PIT)** khi engine/version hỗ trợ:

~~~http
POST /learning-courses-lab-v1/_pit?keep_alive=1m
~~~

Lấy `id` PIT trả về, gửi request không kèm index name khi dùng PIT:

~~~http
POST /_search
{
  "size": 20,
  "pit": {"id": "REPLACE_WITH_PIT_ID", "keep_alive": "1m"},
  "query": {
    "bool": {"filter": [
      {"term": {"tenant_id": "tenant-42"}},
      {"term": {"status": "published"}}
    ]}
  },
  "sort": [
    {"published_at": "desc"},
    {"course_id": "asc"}
  ]
}
~~~

Trang sau thêm `search_after` chứa **tất cả giá trị từ `hits.hits[-1].sort`**, không tự loại tie-breaker (PIT có thể thêm `_shard_doc`). Dùng PIT ID cập nhật nếu response trả và đóng PIT sau khi xong theo tài liệu version; PIT giữ segment contexts, có resource cost. **PIT không cho search biết ngay commit mới trong RDS**.

### 7.6. Ranking và query cost

- Query text `must` để tăng relevance, tenant/status filters phải ở `filter`.
- `function_score`, recency/popularity boost có thể cải thiện kết quả nhưng tiêu thụ thêm CPU.
- Không dùng `fuzziness: AUTO` hay leading wildcard cho mọi query, tránh false positive và search explosion.
- Đo **Precision@k, NDCG@k, zero-result rate, p95 latency** trên cùng corpus, không chỉ nhìn một query đẹp.

## 8. Ingest từ RDS sang ES: versioning, retry và reconciliation

### 8.1. Các lựa chọn ingest

| Cách | Phù hợp | Rủi ro cần giải quyết |
| --- | --- | --- |
| **DTS (Data Transmission Service)** từ RDS MySQL → ES | Full + incremental sync theo tài liệu Alibaba Cloud | Version/edition, table mapping, delete, lag, failure monitoring |
| **Transactional outbox + SMQ/EventBridge worker** | Ứng dụng cần control transform, idempotency | Queue delivery at-least-once, retries, DLQ, backfill |
| **Batch/DataWorks ETL** | Index theo lịch hoặc rebuild | Có freshness lag |
| **Bulk API từ indexer** | Nạp dữ liệu lớn/định kỳ | Batch/partial errors, throttle |
| **Application dual-write trực tiếp** | Chỉ khi có protocol repair rõ | RDS và ES không atomic, dễ mất một write |

Alibaba Cloud có hướng dẫn **DTS RDS MySQL → Elasticsearch**, nhưng không có nghĩa mọi field/transform/update/delete sẽ mặc nhiên hoạt động đúng theo search schema: phải kiểm tra **mapping, primary key, replica lag, engine/Region matrix** và test xóa/đổi trạng thái.

### 8.2. Kiến trúc đồng bộ an toàn

~~~mermaid
sequenceDiagram
  participant App as Spring Boot
  participant RDS as RDS source of truth
  participant CDC as DTS/CDC or outbox
  participant W as Search indexer
  participant ES as Elasticsearch
  participant Rec as Reconciliation
  App->>RDS: UPDATE course revision=43; COMMIT
  RDS->>CDC: Change event
  CDC->>W: Upsert course-1001 rev 43
  W->>ES: Index _id stable, guard revision
  ES-->>W: Success or version conflict
  W->>CDC: Ack after durable processing
  Rec->>RDS: Scan changed/stale records
  Rec->>ES: Repair missing or stale documents
~~~

Nguyên tắc:

1. **`_id` ổn định**, ví dụ `tenant-42:course-1001`; không auto-generate ID khi replay cùng course.
2. **Per-record revision đơn điệu** hoặc checkpoint thứ tự đáng tin; `updated_at` trùng mili-giây chưa chắc đủ.
3. Retry/duplicate phải idempotent; version cũ đến sau version mới không được ghi đè.
4. Trạng thái `draft/deleted` phải làm document biến mất khỏi public search; nếu delete event mất, reconciliation tìm và sửa orphan.
5. Indexer **đọc từ RDS** khi cần chuẩn hóa, không lấy nội dung event chưa xác thực làm sự thật.
6. Khi giảng viên đổi tên, rebuild những khóa học đã denormalize theo đúng scope.
7. Khi pipeline down lâu, phải có **backfill/reconciliation** và alert latency/failure.

### 8.3. External versioning cần hiểu đúng

Một indexer có revision tăng từ 42 lên 43 có thể dùng **external version** nếu API/version hỗ trợ:

~~~http
PUT /learning-courses-lab-v1/_doc/tenant-42:course-1001?version=43&version_type=external
{
  "course_id": "course-1001",
  "tenant_id": "tenant-42",
  "title": "Java nâng cao",
  "description": "Bài giảng cập nhật",
  "category": "programming",
  "tags": ["java"],
  "price": 1499000.0,
  "rating": 4.8,
  "enrollment_count": 830,
  "status": "published",
  "published_at": "2026-11-20T08:30:00Z",
  "instructor": {"id": "teacher-7", "name": "Giảng viên A"},
  "sessions": [{"language": "vi", "level": "advanced"}]
}
~~~

`version_type=external` từ chối update cùng hoặc thấp hơn version đã có (**409 conflict**). Với duplicate cùng revision, phải kiểm tra idempotency/integrity chứ không tự coi mọi 409 là thành công. `external_gte` cho phép version bằng nhau nhưng cần bảo đảm **same version → same payload**; nếu không có thể ghi sai. **Delete tombstone không giữ external version vô hạn**; với long replay cần tombstone/revision lưu bền vững trong RDS/ledger và reconciliation.

### 8.4. Bulk API và lỗi từng item

Kibana Dev Tools hỗ trợ **NDJSON** trong `_bulk`, mỗi action line và document line là hai dòng JSON; payload phải có **newline cuối**:

~~~http
POST /_bulk?refresh=wait_for
{"index":{"_index":"learning-courses-lab-v1","_id":"tenant-42:course-1001"}}
{"course_id":"course-1001","tenant_id":"tenant-42","title":"Lập trình Java từ cơ bản","description":"Học Java và Spring Boot","category":"programming","tags":["java","spring-boot"],"price":1299000.0,"rating":4.7,"enrollment_count":825,"status":"published","published_at":"2026-11-20T08:30:00Z","instructor":{"id":"teacher-7","name":"Giảng viên A"},"sessions":[{"language":"vi","level":"beginner"}]}
{"index":{"_index":"learning-courses-lab-v1","_id":"tenant-42:course-1002"}}
{"course_id":"course-1002","tenant_id":"tenant-42","title":"Cơ sở dữ liệu PostgreSQL","description":"SQL và tối ưu chỉ mục","category":"database","tags":["postgresql","sql"],"price":890000.0,"rating":4.5,"enrollment_count":431,"status":"published","published_at":"2026-11-22T04:00:00Z","instructor":{"id":"teacher-9","name":"Giảng viên B"},"sessions":[{"language":"vi","level":"intermediate"}]}
{"index":{"_index":"learning-courses-lab-v1","_id":"tenant-99:course-3001"}}
{"course_id":"course-3001","tenant_id":"tenant-99","title":"JavaScript cơ bản","description":"Web frontend","category":"programming","tags":["javascript"],"price":490000.0,"rating":4.0,"enrollment_count":150,"status":"published","published_at":"2026-11-18T10:00:00Z","instructor":{"id":"teacher-6","name":"Giảng viên C"},"sessions":[{"language":"en","level":"beginner"}]}
~~~

**HTTP 200 của Bulk không có nghĩa mọi item thành công**. Kiểm tra `errors` và `items[].index.status/error`. Trên production, dùng batch phù hợp và backoff/jitter cho 429/503, quản lý retry budget + DLQ. `refresh=wait_for` tiện cho lab nhưng **không bật cho mỗi event** trên production vì indexing throughput cost. Nếu dùng curl, giữ NDJSON chính xác bằng `--data-binary` và `Content-Type: application/x-ndjson`.

### 8.5. Reconciliation sau sự cố

~~~text
For changed rows in RDS after durable checkpoint:
  derive document _id from tenant + course ID
  get authoritative revision/status from RDS
  compare ES document version and searchable state
  upsert/delete if stale or missing using guarded writes
  checkpoint only after successful and verified processing

Periodically:
  compare per-tenant counts / hashes / sampled document fields
  repair missing rows and orphaned ES documents
  alert on CDC lag, DLQ growth, persistent version conflicts
~~~

Mã giả này không bảo đảm transaction atomic giữa RDS và ES; phải thiết kế checkpoint/ordering. **Rebuild toàn bộ search index phải khả thi** mà không làm thay đổi dữ liệu giao dịch trong RDS.

## 9. Aliases, index templates, reindex và vòng đời dữ liệu

### 9.1. Vì sao ứng dụng nên truy cập qua alias?

`learning-courses-read` là tên logic để API search, còn `learning-courses-write` là alias cho indexer. Trước tiên trỏ chúng đến index v1:

~~~http
POST /_aliases
{
  "actions": [
    {"add": {"index": "learning-courses-lab-v1", "alias": "learning-courses-read"}},
    {"add": {"index": "learning-courses-lab-v1", "alias": "learning-courses-write", "is_write_index": true}}
  ]
}
~~~

Khi mapping/analyzer cần thay, tạo index v2 và backfill/CDC, sau đó **đổi aliases trong một API call**:

~~~http
POST /_aliases
{
  "actions": [
    {"remove": {"index": "learning-courses-lab-v1", "alias": "learning-courses-read"}},
    {"remove": {"index": "learning-courses-lab-v1", "alias": "learning-courses-write"}},
    {"add": {"index": "learning-courses-lab-v2", "alias": "learning-courses-read"}},
    {"add": {"index": "learning-courses-lab-v2", "alias": "learning-courses-write", "is_write_index": true}}
  ]
}
~~~

**Alias switch atomic không biến CDC thành transaction atomic.** Nếu có write vào RDS giữa lúc reindex và lúc alias chuyển, phải có **high-watermark/checkpoint và catch-up** hoặc protocol tạm dừng writer/dual-write đúng; nếu không v2 có thể thiếu bản cập nhật. Giữ v1 cho rollback trong thời hạn, nhưng rollback read alias có thể thiếu các updates chỉ tồn tại ở v2.

### 9.2. Index templates khi tạo nhiều index tương tự

Template đảm bảo các index mới có mapping/settings theo pattern nhất quán:

~~~http
PUT /_index_template/course-events-template
{
  "index_patterns": ["course-events-*"],
  "priority": 100,
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 1
    },
    "mappings": {
      "properties": {
        "@timestamp": {"type": "date"},
        "tenant_id": {"type": "keyword"},
        "event_type": {"type": "keyword"},
        "course_id": {"type": "keyword"}
      }
    }
  }
}
~~~

Đây là template **môi trường có nhiều nodes**, không phải index 0-replica của lab. Template áp dụng cho **index mới**, không tự rewrite existing mappings. Cần kiểm tra priority/overlap và mô phỏng kết quả trước khi áp cho pattern lớn; không dùng `*` khiến index hệ thống bị ảnh hưởng.

### 9.3. ILM cho log/time-series, không phải catalog còn sử dụng

Catalog khóa học không tự xóa theo tuổi 30 ngày. Ngược lại, logs/search events có thời gian lưu. Với **Standard/compatible Elasticsearch có ILM**:

~~~http
PUT /_ilm/policy/course-events-30d
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "25gb",
            "max_age": "7d"
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {"delete": {}}
      }
    }
  }
}
~~~

**Chỉ tạo policy chưa đủ để tự rollover**. Phải cấu hình `index.lifecycle.name`, `index.lifecycle.rollover_alias` trong template và bootstrap write alias/index `course-events-000001` với `is_write_index:true`, hoặc dùng data stream và cơ chế lifecycle tương ứng. Kiểm tra phase semantics và xác nhận index mới được tạo thật.

**AI Engine Edition** có hạn chế: tài liệu phiên bản nêu rõ không hỗ trợ `_ilm/*`/`index.lifecycle.*` truyền thống. Khi chọn AI Engine, dùng Data Stream Lifecycle hoặc external scheduler theo product capabilities; không sao chép policy ILM từ bản ES thông thường.

### 9.4. Lifecycle APIs và điều kiện

| API | Mục tiêu | Rủi ro |
| --- | --- | --- |
| `_reindex` | Copy documents sang index mới/mapping mới | CPU/I/O, không theo dõi CDC updates đồng thời |
| `_split` | Tăng primary shards khi hợp điều kiện | Read-only/routing/multiplier preconditions |
| `_shrink` | Giảm primary shards | Allocation/disk/readonly preconditions |
| `_rollover` | Tạo write index mới theo age/size/docs | Cần alias hoặc data stream |
| `_forcemerge` | Gộp segments index đã read-only | Tốn I/O, tránh chạy liên tục trên write-hot index |
| `_close`/`_open` | Đóng/mở index khi bảo trì | Closed index không phục vụ search |
| `DELETE /index` | Xóa index theo retention/approval | Replicas cũng bị xóa, cần snapshot/restore |

Không thể đổi `number_of_shards` trực tiếp trên open index tùy ý. Reindex/alias là chiến lược triển khai schema rõ ràng cho ứng dụng đang hoạt động.

## 10. Bảo mật Elasticsearch trên Alibaba Cloud

### 10.1. Ba lớp bảo vệ: mạng, xác thực và phân quyền

Theo tài liệu **Access control methods for Elasticsearch clusters** cập nhật năm 2026, một Alibaba Cloud ES cluster có các lớp bảo vệ:

| Lớp | Công cụ | Cần thực hiện |
| --- | --- | --- |
| **Network** | VPC, private endpoint, IP whitelist, security settings | Chỉ cho ECS/ACK/indexer và nơi quản trị được phép kết nối |
| **Authentication** | Tài khoản `elastic`/custom user trong Elasticsearch | Xác thực bằng mật khẩu/cơ chế phù hợp, không hardcode credentials |
| **Authorization** | X-Pack RBAC: roles, index privileges, field/document-level security nếu hỗ trợ | Quyền read-only search riêng, indexer write riêng, operator admin riêng |
| **Cloud control plane** | RAM policy, resource group, ActionTrail | Quyền tạo/sửa/xóa ES instance khác quyền chạy query trong cluster |
| **Data security** | TLS, encryption/keys, snapshot policy, data minimization | Không lưu PII không cần thiết, bảo vệ backup và logs |

**RAM control-plane role ≠ Elasticsearch data-plane role.** Một RAM user có quyền xem instance qua Console chưa chắc có quyền `indices:data/read/search` trên một index; ngược lại, user ES được phép search không cần quyền mua/xóa cluster trong Alibaba Cloud.

### 10.2. Endpoint và whitelist

- **Elasticsearch cluster public network access** mặc định thường bị tắt; nếu cần dùng tạm, bật với **IP whitelist tối thiểu**, sau lab tắt lại.
- **Private VPC access** là lựa chọn ưu tiên cho Spring Boot/ECS/ACK và CDC worker; giới hạn private whitelist đúng nguồn.
- **Kibana** có quản lý truy cập riêng. Ở một số kiến trúc v2/v3, public endpoint có thể bật sẵn nhưng whitelist loopback `127.0.0.1,::1` sẽ **ngăn tất cả máy bên ngoài**; điều này không đồng nghĩa Kibana công khai cho toàn Internet.
- **Kibana v2/v3** khác endpoint/port và phương thức auth. Theo tài liệu 2026, v3 có thể dùng PrivateLink cho private Kibana access. Đọc **Basic Information/Control Architecture Type** của cluster, không đoán mọi cluster Kibana chạy `:5601`.
- Không đặt `0.0.0.0/0` vào whitelist. Không cấp quyền superuser `elastic` cho ứng dụng production.
- Không cho mobile/web frontend mang credential ES để query trực tiếp. API backend phải thực thi user/tenant authorization trước khi xây DSL, đồng thời dùng X-Pack roles phù hợp.

### 10.3. Multi-tenancy: một index hay nhiều indices?

| Chiến lược | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Shared index + `tenant_id` keyword** | Ít shards, dễ search nhiều tenants và quản lý schema | Một query thiếu filter có thể rò dữ liệu; tenant lớn gây skew |
| **Index per tenant** | Phân tách logical index và mapping/retention riêng | Nhiều tenants nhỏ tạo **quá nhiều shards**, heap/cluster state tăng |
| **Một vài index theo tenant tiers** | Cân bằng shards/isolations cho small vs enterprise tenants | Routing phức tạp, cần version/schema migration |
| **Cluster per tenant** | Cô lập tài nguyên và lỗi tốt | Chi phí/tác vụ vận hành lớn |

**Khuyến nghị khởi đầu cho ứng dụng nhiều tenants nhỏ:** shared index, `tenant_id` exact filter được backend enforce và X-Pack index/DLS privileges nếu cần. Với một tenant lớn chiếm đa số dữ liệu, cân nhắc tách index riêng để tránh hotspot; không lạm dụng routing theo tenant khiến một shard quá nóng.

**Security invariant:** frontend không gửi toàn bộ Elasticsearch DSL tùy ý rồi backend proxy thẳng tới cluster. Dùng search endpoint có allowlist filter/sort/size, server bổ sung tenant/authorization, giới hạn clause count/deep pagination/query complexity.

### 10.4. Bí mật, dữ liệu cá nhân và audit

- Dùng **Secrets Manager/KMS** hoặc secret injection đã phê duyệt cho Elasticsearch credentials; không viết vào Git/YAML/Docker image.
- Giới hạn các fields trong `_source` và document mapping; tránh index dữ liệu thanh toán, email nhạy cảm, token.
- Nếu dùng `_source` filtering để hiển thị, đó là **giới hạn presentation**, không phải quyền đọc dữ liệu mạnh; user có quyền query cluster có thể đọc các fields khác nếu RBAC không giới hạn.
- Logs/slow logs có thể chứa query literals, user IDs và search terms; đặt retention/export access theo policy.
- Áp dụng TLS/HTTPS theo endpoint/certificate của cluster, validate host/certificate thay vì bỏ verification khi production.
- Rotate credentials và rà soát người có quyền tạo roles, sửa alias, delete index hoặc restore snapshot.

## 11. Vận hành cluster: health, shards, JVM và snapshot

### 11.1. Health và tính sẵn sàng

Elasticsearch có health states:

| `status` | Ý nghĩa phổ biến | Hành động |
| --- | --- | --- |
| **green** | Tất cả primary và replica shards đã allocated | Tiếp tục giám sát CPU/heap/disk và p95 |
| **yellow** | Primary shards allocated nhưng có replica chưa allocated | Search có thể chạy; **mất mức dự phòng** cho shard liên quan |
| **red** | Một hoặc nhiều primary shards chưa allocated | Có index/data không phục vụ đầy đủ; xử lý khẩn cấp |

Một cluster **lab một node** với `number_of_replicas:1` sẽ thường `yellow` vì ES không đặt replica cùng node chứa primary. Đặt **0 replica** cho lab có thể green nhưng **không phải HA**. Trong production, không giải quyết yellow bằng cách luôn giảm replicas xuống 0; kiểm tra data nodes, node failures, disk watermarks, shard allocation và AZ.

### 11.2. Các API quan sát cơ bản

Trong Kibana Dev Tools với user chỉ đọc/được phép:

~~~http
GET /_cluster/health
GET /_cat/indices?v&bytes=gb
GET /_cat/shards?v
GET /_cat/nodes?v
GET /_nodes/stats/jvm,fs,indices,thread_pool
GET /learning-courses-lab-v1/_stats
~~~

**`_cat/*` dành cho người vận hành, không phải luôn nên parse trong application**; khi cần machine-readable, ưu tiên JSON APIs hoặc `format=json` theo API hỗ trợ. `_nodes/stats` có thể trả nhiều dữ liệu; tránh polling quá thường xuyên ở cluster lớn.

Giám sát:

| Tín hiệu | Mục đích |
| --- | --- |
| Cluster health, unassigned shards | Mất replica/primary |
| Data-node disk %, high/flood watermarks | Thiếu disk gây relocation hoặc read-only block |
| JVM heap %, GC pauses, circuit breakers | Memory pressure, query aggregation quá lớn |
| CPU, search/query latency p95/p99 | Query bottleneck |
| Search/index thread-pool queue và rejected count | Query/ingest overload, 429 |
| Indexing rate, refresh/merge time | Write throughput và segment churn |
| Shard size/count/node | Shard skew, quá nhiều shard nhỏ |
| Snapshot success/last successful backup | Có thể restore thực không |
| DTS/CDC lag, bulk errors/DLQ | Search data stale hoặc thiếu |
| Search zero-results, NDCG/CTR | Chất lượng search nghiệp vụ |
| Auth failures / role/whitelist changes | Truy cập trái phép hoặc config drift |

Alibaba Cloud cung cấp **ES Monitoring and Alerts**, logs và tài liệu **Query Logs** cho slow indexing/search. Slow logs mặc định có threshold cao ở một số sản phẩm; **không có slow log không có nghĩa p95 search tốt**. Có thể cần thiết lập log level/threshold theo khả năng và chi phí dữ liệu.

### 11.3. Snapshot và khôi phục

Theo tài liệu **Automatic backup and restoration** của Alibaba Cloud ES cập nhật 09/2026:

- Automatic snapshot **cần được bật/cấu hình**; không mặc định mọi instance đã có backup phù hợp RPO.
- Chính sách automatic snapshots được tài liệu mô tả giữ **các bản trong 7 ngày gần nhất**; muốn lâu hơn cần export/manual backup hoặc chính sách khác theo sản phẩm.
- Automatic snapshot được hướng dẫn **restore vào cluster gốc**; muốn restore sang cluster khác cần **manual backup/restoration** tương ứng.
- Snapshot **không chứa mọi thứ** như logs, plugins, toàn bộ cấu hình runtime/audit; phải backup **mapping templates/roles/configuration** bằng IaC và quy trình riêng.
- Tạo snapshot (nhất là first/full) tốn I/O/CPU, nên chọn giờ thấp điểm, giám sát success/partial/failed.
- Replica **không thay snapshot**: lệnh xóa nhầm index có thể xóa cả primary và replica.

**Rebuild từ RDS** là chiến lược phục hồi search catalog, nhưng với index có dữ liệu chỉ tồn tại ở ES (ví dụ search interaction events chưa lưu chỗ khác), snapshot/retention càng quan trọng. Định kỳ diễn tập restore vào môi trường riêng theo tính năng hỗ trợ và đo RTO.

### 11.4. Cảnh báo và runbook khi cluster bị `yellow/red`

1. Xác định đúng Region, Instance ID và thời điểm cluster đổi trạng thái.
2. `GET /_cluster/health`, `_cat/shards` để tìm index/shard unassigned.
3. Kiểm tra node health, disk watermarks, JVM, thread pools và sự kiện nâng cấp/scale.
4. Kiểm tra allocation explain API nếu edition hỗ trợ, xác định thiếu node khác hay bị chặn bởi filter/tier.
5. Nếu disk cao, cân nhắc dọn **index có retention hợp lệ**, tăng storage/nodes, giảm logs hoặc ILM; không xóa index đang phục vụ tùy tiện.
6. Nếu heap cao, kiểm tra quá nhiều shards/fields, expensive aggregations, deep pagination/fuzzy/wildcard queries.
7. Với index hot, kiểm tra skew theo tenant/routing, phân phối shard và query patterns.
8. Nếu `red` do mất primary, kiểm tra snapshot và khả năng phục hồi trước khi làm bất kỳ thao tác gây mất dữ liệu nào.
9. Sau recovery, đối soát CDC lag/doc count, search relevance và API p95; không chỉ chờ health chuyển green.
10. Lưu postmortem: root cause, RTO, data correctness, cost và phòng tránh.

**Không áp dụng `allocate_stale_primary` hoặc force allocation như mẹo mặc định** vì có thể chấp nhận mất dữ liệu. Những thao tác này chỉ dùng theo runbook DBA/SRE có đánh giá hậu quả.

## 12. Sizing và chi phí: search performance không miễn phí

### 12.1. Từ JSON nguồn tới dung lượng thực

Dung lượng index không chỉ là tổng bytes RDS JSON. Phải tính:

\[
D_{\text{cluster plan}} \approx
D_{\text{primary indexed}} (1+R)
+ D_{\text{merge/temp}}
+ D_{\text{cluster logs/metadata}}
+ D_{\text{free headroom}}.
\]

Tài liệu Alibaba Cloud sizing (2026) đưa **mô hình dự trù khoảng 3,4 lần dữ liệu nguồn** cho trường hợp **1 replica**, với giả định indexing overhead và reserved space của tài liệu. Đây là **một phương pháp ước lượng theo mô hình của họ**, không phải giá trị cố định cho mọi schema/analyzer/vector data. Với catalog chứa nhiều text/analyzers/nested/embeddings, **chỉ có đo index thực** mới phản ánh storage đúng.

Ví dụ giả định data primary indexed **90 GiB**, 1 replica → shard copies khoảng **180 GiB** trước overhead. Nếu chọn 30 GiB/shard, `P=ceil(90/30)=3` primary; tổng copies **3 × (1+1)=6**. Cần đo xem 3 primary có cân tải search/index tốt trên node topology thực không, không lấy số 3 làm quota chính thức.

### 12.2. Những khoản phí cần tính

| Khoản | Tác động |
| --- | --- |
| Data/master/Kibana/coordinating nodes theo instance topology | Compute và thời gian sử dụng cluster |
| Storage size/type, replica count | Disk và storage performance |
| Cluster Multi-Zone và baseline HA | Nhiều nodes/replicas, AZ/cross-zone traffic |
| Search ingestion và DTS/DataWorks/SMQ | Công cụ sync, network/processing |
| Snapshot/OSS/manual backup | Retention và restore data transfer theo sản phẩm |
| Monitoring, log export và alert | Logs, CloudMonitor/SLS nếu có phí |
| Public network/PrivateLink/NAT | Network services nếu dùng |
| Advanced enhanced features/vector | Phí feature hoặc tài nguyên thêm khi bật |
| Engineering time | Mapping migration, reindex, relevance tuning, incident response |

**Subscription** phù hợp workload chạy ổn định lâu dài; **pay-as-you-go** phù hợp lab/dev khi có cleanup. Cluster provisioned vẫn có thể tiếp tục tính phí khi ít request. Không dùng giá hoặc quota giả định của Region khác; kiểm tra Alibaba Cloud ES Pricing/Cost Center theo SKU/edition/Region thực.

### 12.3. Những cách tối ưu thường có hiệu quả

1. **Chỉ index fields cần search/filter/sort**, giảm nested/duplicate text lớn không cần thiết.
2. Giữ shard size hợp lý, tránh thousands of tiny shards và index per tenant không có lý do.
3. Tách **hot event logs** khỏi catalog; dùng retention/rollover đúng edition.
4. Đặt replica đủ SLO/HA, không dùng replicas dư chỉ vì có nhiều nodes.
5. Tối ưu analyzer/token count, không tạo n-grams trên mọi fields.
6. Giới hạn search size/deep pagination, wildcards, aggregations trên field cardinality cực cao.
7. Dùng bulk batching và backoff, giảm refresh thrashing.
8. Theo dõi index bytes/day, heap, disk watermarks, p95 latency và cost per 1.000 searches.
9. Dự trù **capacity headroom** cho shard relocations/rolling upgrades.
10. Kiểm soát feature costs và bandwidth liên AZ theo kiến trúc thực.

## 13. Thực hành: xây dựng công cụ tìm kiếm khóa học trên ES lab

### 13.1. Mục tiêu và điều kiện an toàn

Thực hành trên **Alibaba Cloud Elasticsearch cluster lab được ủy quyền**, **không đụng production**. Học viên phải chứng minh có thể tạo index với mapping rõ, nạp tài liệu, search có filter tenant, thống kê facet, phân tích tokens, đọc cluster/shards, đổi alias và cleanup.

| Hạng mục | Giá trị mẫu |
| --- | --- |
| Region | Ví dụ `ap-southeast-1` nếu edition và SKU hỗ trợ |
| Cluster | `learning-es-lab`, pay-as-you-go khi chính sách cho phép |
| Version | Một **Standard/compatible ES 8.x** hỗ trợ APIs của lab |
| Network | VPC/vSwitch riêng được phê duyệt, private ES endpoint |
| Kibana | Dev Tools, whitelist IP/VPC và auth theo control architecture |
| Index | `learning-courses-lab-v1`, một primary, zero replicas **chỉ lab** |
| Data | Ba khóa học **giả**, không PII |
| Accounts | User RBAC riêng cho ingest/search, không dùng `elastic` trong code |
| Metrics | Index docs/count/size, shard health, search p95, bulk errors |
| Cleanup | Xóa đúng alias/index/cluster **riêng của lab** sau approval |

**Tạo cluster ES phát sinh chi phí theo node/storage và thời gian giữ cluster**, kể cả khi không gửi query. Đặt billing alert và kế hoạch xóa resource trước khi tạo.

### 13.2. Bước 1 — Tạo cluster và cấu hình truy cập

Trong **Alibaba Cloud Elasticsearch Console → Elasticsearch Clusters → Create**:

1. Chọn Region/Zone theo nơi đặt ECS/ACK và các engine versions hiển thị thực tế.
2. Chọn **Standard Edition** hoặc edition tương thích với APIs của bài, pay-as-you-go cho lab nếu có.
3. Chọn VPC, vSwitch, data-node count/type/storage tối thiểu được Console hỗ trợ; xác nhận phí dự kiến.
4. Cài mật khẩu admin ES an toàn trong secret manager, không ghi vào Markdown/notebook công khai.
5. Đợi cluster ở trạng thái Running/Healthy theo Console.
6. Kiểm tra **control architecture v2/v3** và cấu hình Kibana public/private access đúng đường mạng; whitelist chỉ IP người quản trị được duyệt.
7. Khi vào Dev Tools, xác nhận user/roles phù hợp, không chuyển user `elastic` cho ứng dụng chạy thật.

Nếu cluster lab có **1 data node**, dùng `number_of_replicas:0` trong index ví dụ; nếu chọn 1 replica, shard replica có thể unassigned/yellow. Đó là bài học về **HA**, không phải lý do xóa replica khỏi production.

### 13.3. Bước 2 — Kiểm tra cluster trước khi tạo index

Trong Kibana Dev Tools:

~~~http
GET /
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices?v
~~~

Ghi phiên bản thực, Region/cluster ID, health, data nodes và current indices. Không chạy `DELETE /*` hoặc thao tác wildcard khác để “dọn mặc định”.

### 13.4. Bước 3 — Tạo mapping và xác minh

Chạy **PUT /learning-courses-lab-v1** ở Mục 5.3, sau đó:

~~~http
GET /learning-courses-lab-v1/_mapping
GET /learning-courses-lab-v1/_settings
GET /_cat/shards/learning-courses-lab-v1?v
~~~

**PASS:** fields `tenant_id/status/category` là keyword, `title` là text có multi-fields, `sessions` nested, `price` scaled_float, `dynamic` strict, 1 primary/0 replicas nếu lab một node.

### 13.5. Bước 4 — Ingest ba tài liệu mẫu bằng Bulk API

Dùng NDJSON ở Mục 8.4. Mặc định mong đợi:

| Document _id | Tenant | Khóa học | Trạng thái |
| --- | --- | --- | --- |
| `tenant-42:course-1001` | tenant-42 | Lập trình Java từ cơ bản | published |
| `tenant-42:course-1002` | tenant-42 | Cơ sở dữ liệu PostgreSQL | published |
| `tenant-99:course-3001` | tenant-99 | JavaScript cơ bản | published |

Kiểm tra:

~~~http
GET /learning-courses-lab-v1/_count
GET /learning-courses-lab-v1/_doc/tenant-42:course-1001
GET /learning-courses-lab-v1/_stats
~~~

**PASS:** count = 3 nếu trước đó index trống; Bulk response `errors=false`, ba documents đủ mapping và source. Nếu chạy lại cùng `_id` bằng `index` action, count thường vẫn là 3; source có thể được ghi lại và version tăng, không có duplicate IDs. Không dùng biến này làm production change-data versioning; dùng revision/ordering như Mục 8.

### 13.6. Bước 5 — Tìm kiếm, filter và facets

Chạy DSL ở Mục 7.2, thay query nếu cần. Với query `lap trinh java` trong `tenant-42`, kỳ vọng khóa học Java có match (do `title.folded`) và khóa học tenant-99 **không xuất hiện**.

Test negative tenant isolation:

~~~http
GET /learning-courses-lab-v1/_search
{
  "query": {"bool": {"filter": [
    {"term": {"tenant_id": "tenant-99"}},
    {"term": {"status": "published"}}
  ]}},
  "_source": ["tenant_id", "course_id", "title"],
  "size": 10
}
~~~

Kết quả cho tenant-99 chỉ được chứa `tenant-99:course-3001` trong dữ liệu lab. Nhưng **đây chỉ là bằng chứng query filter hoạt động**, chưa chứng minh hệ thống auth an toàn nếu frontend có thể tự yêu cầu tenant khác. Backend phải cưỡng bức tenant filter từ token/quyền và các ràng buộc RBAC.

Chạy query `size:0` với `terms aggregation` để xem hai category của tenant-42: `programming` và `database`, kiểm tra counts thật thay vì giả điền số.

### 13.7. Bước 6 — Kiểm tra analyzer và mapping strict

Test `POST /_analyze` ở Mục 6.3, ghi tokens. Thử document có field không được định nghĩa **chỉ trong lab**:

~~~http
PUT /learning-courses-lab-v1/_doc/lab-invalid-field
{
  "course_id": "lab-invalid",
  "tenant_id": "tenant-42",
  "title": "Kiểm thử mapping",
  "description": "Dữ liệu thử",
  "category": "testing",
  "tags": [],
  "price": 0,
  "rating": 0,
  "enrollment_count": 0,
  "status": "draft",
  "published_at": "2026-11-29T00:00:00Z",
  "instructor": {"id": "test", "name": "Lab"},
  "sessions": [],
  "unknown_flag_from_user": true
}
~~~

**Kỳ vọng có lỗi mapping strict**, document không được thêm. Không sửa mapping bằng cách đặt `dynamic:true` một cách phản xạ; kiểm tra schema/indexer. Đây là test intentional failure, không phải lab fail.

### 13.8. Bước 7 — Nested query và partial update

Chạy query nested của Mục 5.5 để lọc session `vi + beginner`, kỳ vọng khóa Java có session phù hợp; khóa PostgreSQL `vi + intermediate` không match. Test thay đổi rating qua update:

~~~http
POST /learning-courses-lab-v1/_update/tenant-42:course-1001?refresh=wait_for
{
  "doc": {"rating": 4.9}
}
~~~

Query lại `GET /.../_doc/...` để thấy rating mới. Trong production, rating phải xuất phát từ **RDS/materialized authoritative event**, không cho một user không có quyền cập nhật index trực tiếp.

### 13.9. Bước 8 — Quan sát kích thước và replica behavior

~~~http
GET /_cat/indices/learning-courses-lab-v1?v&bytes=kb
GET /_cat/shards/learning-courses-lab-v1?v
GET /_cluster/health
~~~

Bảng cần ghi:

| Metric | Giá trị đo thực |
| --- | --- |
| Index doc count | ... |
| Store size primary | ... |
| Number of primary shards | ... |
| Number of replica shards | ... |
| Assigned/unassigned shards | ... |
| Search latency với corpus 3 docs | ... |
| Analyzer tokens | ... |
| Mapping strict negative test | ... |
| Error rate/HTTP status | ... |

Corpus 3 docs chỉ kiểm thử **tính đúng API**, không thể kết luận p95/cost của hàng triệu docs. Để benchmark production, cần corpus lớn đại diện và replay query traffic được phê duyệt, không tạo synthetic load vô hạn.

### 13.10. Bước 9 — Thử alias và kế hoạch v2

Tạo **read alias** theo Mục 9 và query:

~~~http
GET /learning-courses-read/_search
{
  "query": {"term": {"tenant_id": "tenant-42"}},
  "_source": ["course_id", "title"]
}
~~~

Vẽ kế hoạch nâng cấp `learning-courses-lab-v2` nếu cần đổi analyzer. **Không cần thực hiện alias cutover thật** trên lab nếu chưa có index v2/backfill; có thể mô phỏng các điều kiện và kiểm tra API bằng một bản copy riêng. Ghi rõ ai sở hữu CDC checkpoint và điều kiện được phép xóa v1.

### 13.11. Bước 10 — Cleanup

1. Lưu kết quả lab và số liệu **không nhạy cảm**, xác nhận không service nào khác dùng index/aliases.
2. Kiểm tra `GET /_alias/learning-courses-read` và list index names.
3. Xóa **aliases chỉ của lab** nếu được phép, hoặc xóa index lab sau khi bảo đảm không có tài nguyên dùng chung.
4. Chỉ khi đã được cấp quyền và xác nhận index là duy nhất của lab:

~~~http
DELETE /learning-courses-lab-v1
~~~

5. Xác nhận không còn index lab, tránh xóa index khác qua wildcard.
6. Trong Console, giải phóng **cluster pay-as-you-go riêng của lab** nếu được duyệt; rà soát snapshot/OSS, DTS tasks, logs, PrivateLink/NAT và các tài nguyên còn phát sinh phí.
7. Không xóa VPC/vSwitch, RAM role hay Kibana endpoint dùng chung chỉ để dọn một bài.

**Không thực hiện `DELETE /_all` hoặc xóa cluster production**. Nếu lab chạy trên cluster dùng chung được phê duyệt, chỉ dọn đúng alias/index riêng của mình.

## 14. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra và khắc phục |
| --- | --- | --- |
| Kibana không vào được | Sai public/private whitelist, endpoint v2/v3, login | Check control architecture, đúng port và IP thật, auth |
| ECS/ACK không kết nối ES | VPC/Region/whitelist/security group/route | Private endpoint, DNS, port, source IP |
| `401` | Sai credential/expired secret | Kiểm tra user auth, rotate theo policy |
| `403` | X-Pack role thiếu quyền index/search | Kiểm tra roles, index privileges |
| Index `yellow` | Replica unassigned vì thiếu node/zone/space | `_cat/shards`, allocation; không tự hạ replicas production |
| Cluster `red` | Primary shard mất/unassigned | Node/disk/snapshot, SRE runbook, tránh stale primary force |
| Disk vượt flood-stage | Dung lượng thấp, write block | Scale storage, dọn index hết retention, xem watermarks |
| Search chậm khi nhiều index | Quá nhiều shard nhỏ, fan-out | `_cat/indices`, shard sizing, consolidation |
| Heap/GC cao | Mapping explosion, aggregations, many shards | Field count, cardinality, heap, query profile |
| `all shards failed` | Mapping/query lỗi hoặc node/shards unhealthy | Error response, index name, shard health |
| `search_phase_execution_exception` | Query/mapping/shard failure | Shard failures list, wrong sort/field type |
| `fielddata is disabled on text fields` | Sort/aggregate trực tiếp `text` | Dùng `keyword` multi-field, không bật fielddata tùy tiện |
| `strict_dynamic_mapping_exception` | Indexer gửi field lạ vào `dynamic:strict` | Validate schema, mapping migration |
| Query `match` không thấy từ không dấu | Analyzer mismatch/Unicode | `_analyze`, `title.folded`, index-time tokens |
| `term` trên title không match | `text` đã tokenize | Dùng `match` hoặc `title.raw` cho exact |
| Nested filter kết quả sai | Mapping `object` thay vì `nested` | Kiểm tra `_mapping` và reindex đúng |
| Facet counts thiếu | Dùng text/non-keyword hoặc size/shard error | `keyword` field, terms error bounds |
| Deep pagination lỗi | Vượt `index.max_result_window` | `search_after` + PIT, limit size |
| Query không ổn định giữa trang | Sort không có tie-breaker, index thay đổi | Sort unique keyword, PIT |
| Bulk HTTP 200 nhưng thiếu docs | `errors=true` trong items | Retry từng item lỗi, fix mapping/version |
| Bulk trả 429 | Write/search queue overloaded, ingest quá nhanh | Batch/backoff/jitter, nâng capacity đúng bottleneck |
| Search chậm dù index đã write | CDC lag/refresh, đọc index cũ | Check refresh/pipeline checkpoint/aliases |
| Alias vẫn trỏ v1 | Sai cutover hoặc index v2 chưa có | `GET /_alias/...`, kiểm tra atomic actions |
| Event cũ ghi đè event mới | Thiếu revision/versioning, ordering | External version hoặc guarded update + reconciliation |
| Unpublish rồi vẫn tìm được | Delete event mất, filter status thiếu, stale index | Backend status filter, reconcile tombstone |
| ILM policy bị `unknown API` | AI Engine Edition không hỗ trợ ILM | Đọc edition guide, Data Stream Lifecycle/external scheduler |
| Snapshot tự động không restore sang cluster khác | Auto snapshots giới hạn cluster gốc | Manual snapshot/restore procedure |
| Có index nhưng storage tăng mãi | Refresh/merge/tombstones, index lifecycle thiếu | ILM/retention, force merge chỉ trên read-only và có approval |
| Bật replica xong phí/disk tăng | Replica sao chép đầy đủ dữ liệu | Capacity plan, right-size theo SLO |
| Query `nested` chậm | Nested docs nhiều, query phức tạp | Giảm nested fields/docs, projection, precompute |
| RDS đúng nhưng ES khác | DTS lag, mapping transform, event loss | Source-of-truth reconciliation và alerts |

**Runbook tối thiểu:** xác nhận **Region/Instance ID/edition/version** → network/auth → `_cluster/health` và shard allocation → mapping/analyzer → query DSL/profile/slow logs → ingest/CDC lag → alias/version → snapshot/restore/billing. Không tăng node count hoặc cấp quyền admin khi nguyên nhân là sai field mapping.

### 14.1. Cảnh báo nên có trước production

- Cluster `red` hoặc `yellow` kéo dài hơn ngưỡng SLO.
- JVM heap, GC, rejected search/bulk requests, high disk watermarks.
- Search p95/p99 vượt mục tiêu, no-result rate tăng đột biến.
- CDC lag/indexer error budget hoặc DLQ phát sinh liên tục.
- Shard count/size lệch, unassigned shards, replica lag/relocation.
- Snapshot failed hoặc last successful backup quá cũ.
- Cost anomalies khi node/storage/replicas tăng ngoài dự báo.
- Auth failures hoặc thay đổi whitelist, role, alias, template trái phép.

## 15. Tình huống tổng hợp: tìm kiếm khóa học đa tenant ở quy mô lớn

### 15.1. Bối cảnh

Một nền tảng đào tạo trên ACK/ECS sử dụng RDS MySQL lưu **2 triệu khóa học và dữ liệu đăng ký**, OSS lưu media và Elasticsearch cung cấp thanh tìm kiếm. Dữ liệu **sau indexing** ước khoảng **90 GiB primary**, tăng 5 GiB/tháng; tốc độ tìm kiếm cao trong kỳ tuyển sinh, nhiều query nhập **tiếng Việt không dấu**. Có **500 tenants**, trong đó tenant lớn nhất có 35% documents. Một luồng DTS/CDC đồng bộ RDS → ES, trễ thường dưới vài giây nhưng có thể tăng khi RDS/ES quá tải. Dịch vụ cần HA khi một data node lỗi, backup và bảo vệ dữ liệu tenant.

### 15.2. Yêu cầu thiết kế

1. **Chọn product edition và version:** so sánh Standard với Kernel/Vector Enhanced, chỉ chọn tính năng vector nếu đã có yêu cầu ngữ nghĩa đo được. Kiểm tra catalog ở Region.
2. **Chọn Zone/node topology:** đề xuất cluster nhiều data nodes và nhiều AZ theo support matrix; giải thích vì sao 1-node + 0 replica không đạt HA.
3. **Tính shard plan:** với 90 GiB primary và target 30 GiB/shard, `ceil(90/30)=3` primary. Khi 1 replica có **6 shard copies** và dung lượng **180 GiB trước headroom/index overhead**; kiểm tra đủ nodes và relocation capacity.
4. **Thiết kế mapping:** title text + folded/raw, tenant/category/status keyword, price numeric, date, sessions nested chỉ khi cần.
5. **Đề xuất analyzer tiếng Việt:** đo `standard` vs `vi_folded`; với `C++`, `C#` giữ keyword/tags chuyên biệt; dùng relevance evaluation thay vì đoán.
6. **Viết Search DSL:** bắt buộc server-side tenant filter, status published, full-text ranking, price filter và category facets; giới hạn size/query complexity.
7. **Pagination:** so sánh `from/size` với `search_after + PIT` khi người học cuộn hàng trăm trang.
8. **Đồng bộ dữ liệu:** chọn DTS hoặc transactional outbox; quy định stable `_id`, revision, retry/DLQ, delete/unpublish và reconciliation.
9. **Out-of-order test:** event revision 101 đến trước 100, bảo đảm index vẫn hiển thị revision 101.
10. **Thay analyzer:** mô tả tạo index v2, backfill, high-watermark CDC, alias switch và rollback khi ranking regress.
11. **Đảm bảo bảo mật tenant:** kết hợp application authorization, `tenant_id` exact filters, X-Pack roles/DLS nếu hỗ trợ và audit.
12. **Đặt SLO:** p95 search (ví dụ 150 ms ở tải đại diện), zero-result rate, NDCG@10, freshness lag p95 và bulk error budget.
13. **Bảo trì:** data-node disk watermarks, JVM heap/GC, shard imbalance, snapshot success và restore drill.
14. **Tính chi phí:** data nodes/replicas, disk, master/Kibana topology, DTS, OSS snapshot, network và logs; so pay-as-you-go/subscription.
15. **ILM:** giải thích vì sao catalog không được delete theo tuổi 30 ngày; logs/search events cần rollover/retention theo edition.
16. **Kế hoạch DR:** snapshot/manual restore hoặc rebuild từ RDS nếu mất cluster, nêu RTO cho search và tác động tới API khi search unavailable.

### 15.3. Ma trận tiêu chí đánh giá

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Kiến trúc | RDS source of truth, ES projection có thể rebuild |
| Engine edition | Kiểm chứng version/feature/Region, không giả định ILM/vector |
| Mapping | Fields đúng type, strict/dynamic policy, nested khi cần |
| Analyzer | Test token có/không dấu và query set thực tế |
| Query DSL | Filter tenant exact, relevance và facets đúng |
| Shard sizing | Có công thức primary/replica, headroom và load test |
| HA | Data nodes đủ để đặt replica trên node khác, có backup |
| Ingestion | Stable ID, revision, retry/DLQ, reconciliation |
| Schema migration | v2 index + catch-up + atomic alias switch có checkpoint |
| Bảo mật | Private network, whitelist/RBAC, không lộ `elastic` |
| Hiệu năng | p95, rejected requests, heap, shard stats |
| Chi phí | Node/storage/replicas/DTS/logs/snapshot được tính |
| Lab | API mapping, bulk, search, facets, nested, strict error và cleanup |

### 15.4. Câu hỏi tự kiểm tra

1. Elasticsearch khác RDS và Redis/Tair về dữ liệu và mục tiêu phục vụ như thế nào?
2. Vì sao không dùng ES làm nguồn sự thật duy nhất cho thanh toán?
3. Index, document, primary shard và replica shard khác nhau ở đâu?
4. Có thể đặt primary và replica cùng một data node để bảo vệ lỗi node không?
5. Một index 90 GiB primary với mục tiêu 30 GiB/shard cần bao nhiêu primary shards theo ước lượng ban đầu?
6. Khi số replica từ 0 lên 1, storage index copies thay đổi ra sao?
7. `text` và `keyword` phù hợp những loại query nào?
8. Vì sao `term` trên `title` đã analyze thường không cho kết quả giống `match`?
9. `title.folded` giúp điều gì; nó có tách từ tiếng Việt hoàn chỉnh không?
10. Khi nào `nested` cần thiết thay vì `object`?
11. Vì sao dynamic mapping không kiểm soát có thể làm cluster state quá lớn?
12. Tại sao không nên dùng fielddata cho `text` chỉ để sort một title?
13. `bool.filter` có tham gia tính relevance score không?
14. PIT và `search_after` giải quyết vấn đề nào của `from/size`?
15. Tại sao `_bulk` trả HTTP 200 nhưng vẫn cần kiểm tra `items[].error`?
16. RDS commit xong, search ES có nhất thiết thấy document ngay không?
17. Nếu event cũ đến sau event mới, làm sao tránh ghi đè?
18. Khi delete event mất, cần kiểm tra gì để tránh orphaned search document?
19. Atomic alias switch có tự bảo vệ khỏi mất CDC updates giữa backfill và cutover không?
20. ILM tạo policy có tự bật rollover nếu chưa cấu hình write alias/data stream không?
21. Vì sao AI Engine Edition không thể được giả định có `_ilm/*`?
22. `yellow` và `red` cluster health khác nhau thế nào?
23. Replica có thay thế được snapshot/restore không?
24. Public Kibana endpoint “Enabled” có đồng nghĩa ai cũng đăng nhập được không nếu whitelist chỉ loopback?
25. Chọn shard count cao hơn luôn làm search p95 nhanh hơn không?
26. Với nhiều tenants nhỏ, index per tenant có rủi ro gì?
27. Vì sao các tài liệu đào tạo không nên chứa credential `elastic` hoặc email/PII thật?
28. Những nhóm chi phí Alibaba Cloud ES nào còn phát sinh khi cluster ít request?

**Định hướng đáp án:** (1) full-text/search projection vs SQL transaction vs key-value cache; (2) ES NRT/eventual, không thay ACID; (3) index tập docs, primary phân vùng, replica là bản sao; (4) không; (5) 3; (6) gần gấp đôi shard bytes trước overhead; (7) full-text vs exact; (8) `term` không analyze input; (9) bỏ dấu, không tách từ chuẩn; (10) cần cùng item array thỏa nhiều điều kiện; (11) field explosion; (12) dùng keyword multi-field; (13) không; (14) deep pagination và view ổn định; (15) item-level partial failure; (16) không; (17) revision + guarded write; (18) reconciliation từ RDS; (19) không; (20) không; (21) edition-specific API; (22) replica thiếu vs primary thiếu; (23) không; (24) không, IP và auth vẫn chặn; (25) không, shard overhead; (26) tiny shards/heap; (27) bảo mật; (28) compute/data nodes, storage, snapshot/logs/DTS và network theo cấu hình.

## 16. Tổng kết và tài liệu tham khảo

### 16.1. Những kết luận phải nhớ

**Một hệ thống tìm kiếm tốt bắt đầu bằng search schema và đường đồng bộ dữ liệu, không bắt đầu bằng tăng số data nodes.** Trên Alibaba Cloud:

- RDS giữ giao dịch/quan hệ; Elasticsearch phục vụ full-text, structured filtering, facets và relevance.
- Mapping đúng (`text`/`keyword`/`nested`/numeric/date) và analyzer phù hợp tiếng Việt quyết định cả **tính đúng lẫn chất lượng tìm kiếm**.
- Shards/replicas là đơn vị scale và HA; quá nhiều shard tạo overhead, replicas không thay snapshot.
- `bool.filter` bắt buộc với tenant/status; score BM25 không thay quyền truy cập.
- Sync từ RDS phải có **stable ID, revision, retry, delete reconciliation**; search có độ trễ near-real-time.
- Alias/index templates/reindex phục vụ version hóa schema; **ILM chỉ áp khi edition/version hỗ trợ**, và không nên dùng retention log cho catalog khóa học.
- Vận hành cần private VPC, X-Pack RBAC, snapshots, monitoring JVM/disk/shards, đo p95 relevance/cost và review billing.

**Ghi chú cập nhật:** trang **Create an Alibaba Cloud Elasticsearch cluster**, cập nhật **27/10/2026**, đã liệt kê các phiên bản **9.x** cùng 8.x/7.x ở các edition phù hợp. Không coi các version liệt kê trong bảng 8.17/7.10 ở Mục 3 là **toàn bộ catalog đang được bán**. Tại thời điểm tạo cluster, **Region/Zone, Cluster Type và Version options trên Console mới là quyết định cuối**; ví dụ API bài này ưu tiên ES 8.x để dễ thực hành.

### 16.2. Tài liệu chính thức Alibaba Cloud

- [Alibaba Cloud Elasticsearch — Create cluster, version, Zone, VPC, billing](https://www.alibabacloud.com/help/en/es/user-guide/create-an-alibaba-cloud-elasticsearch-cluster)
- [Elasticsearch — Features by version and editions](https://www.alibabacloud.com/help/en/es/product-overview/overview-6)
- [Elasticsearch — Evaluate specifications, shard count and storage](https://www.alibabacloud.com/help/en/es/user-guide/evaluate-specifications-and-storage-capacity)
- [Elasticsearch — Access control, IP whitelists, X-Pack RBAC](https://www.alibabacloud.com/help/en/es/security-and-compliance/access-control-methods-for-elasticsearch-clusters)
- [Elasticsearch — Configure Kibana public/private access for v2/v3](https://www.alibabacloud.com/help/en/es/user-guide/configure-kibana-public-network-or-private-network)
- [Elasticsearch — Connect through Java, Python and Go clients](https://www.alibabacloud.com/help/en/es/user-guide/connecting-to-a-cluster-through-a-client)
- [Elasticsearch — DTS sync from RDS MySQL](https://www.alibabacloud.com/help/en/es/use-cases/use-dts-to-dynamically-synchronize-mysql-data-to-an-alibaba-cloud-elasticsearch-cluster)
- [Elasticsearch — Separate hot and cold data with ILM](https://www.alibabacloud.com/help/en/es/user-guide/use-ilm-to-separate-hot-data-and-cold-data)
- [Elasticsearch — Heartbeat ILM/rollover example](https://www.alibabacloud.com/help/en/es/user-guide/use-ilm-to-manage-heartbeat-indexes)
- [Elasticsearch — Automatic snapshots and restoration limitations](https://www.alibabacloud.com/help/en/es/user-guide/create-automatic-snapshots-and-restore-data-from-automatic-snapshots)
- [Elasticsearch — Cluster logs and slow logs](https://www.alibabacloud.com/help/en/es/user-guide/query-logs)
- [Elasticsearch — AI Engine Edition API/support differences](https://www.alibabacloud.com/help/en/es/ai-engine-edition-user-guide)

### 16.3. Elasticsearch engine references

- [Elastic — Text field and multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text)
- [Elastic — Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword)
- [Elastic — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested)
- [Elastic — Bool query DSL](https://www.elastic.co/guide/en/elasticsearch/reference/current/query-dsl-bool-query.html)
- [Elastic — Paginate search results using search_after and PIT](https://www.elastic.co/guide/en/elasticsearch/reference/current/paginate-search-results.html)
- [Elastic — Reindex API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-reindex.html)
- [Elastic — Index Lifecycle Management overview](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html)
