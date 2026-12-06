# Thanos, Mimir hoặc hệ thống tương thích trong kiến trúc lưu trữ dài hạn

## 1. Vì sao một Prometheus đơn lẻ chưa giải quyết hết lưu trữ dài hạn?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, người học đã đi từ scrape, service discovery, relabeling, thiết kế metrics và labels, PromQL, recording/alerting rules đến TSDB, Grafana và xử lý hiệu năng/cardinality. Tất cả vẫn có thể hoạt động tốt trên **một Prometheus server** nếu khối lượng và yêu cầu sẵn sàng ở mức phù hợp. Tuy nhiên, một tổ chức có nhiều vùng hoặc hàng nghìn dịch vụ thường đặt thêm các mục tiêu:

- Giữ metrics **90 ngày, 1 năm hoặc lâu hơn** mà không phải duy trì mọi block trên một disk Prometheus.
- Truy vấn được dữ liệu của **nhiều Prometheus** thông qua một Prometheus-compatible Query API.
- Chịu lỗi một Prometheus/host/zone mà dashboard và cảnh báo quan trọng không biến mất hoàn toàn.
- Tách **ingestion throughput, query concurrency, retention, compaction và object-store bandwidth** thành các miền mở rộng độc lập.
- Hỗ trợ nhiều nhóm/tenant có quota và phạm vi dữ liệu rõ.
- Giảm chi phí truy vấn lịch sử bằng caching, compaction và đôi khi downsampling; object storage có mô hình chi phí khác local disk.
- Bảo toàn semantics của Counter, histogram, staleness, label identity, recording/alerting rules và PromQL trong môi trường phân tán.

**Thanos, Grafana Mimir hoặc một backend tương thích Prometheus** là các cách giải bài toán này. Chúng **không phải lựa chọn đồng nhất** và không tự tạo HA khi chỉ chạy một container cạnh Prometheus. Mỗi hệ thống có data path, query path, object-storage contract, cách dedup/replication và giới hạn vận hành riêng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **Prometheus TSDB local + retention** khác **distributed long-term metrics backend**.
2. Phân biệt **Thanos Sidecar/Receive/Store Gateway/Querier/Query Frontend/Compactor/Ruler**.
3. Hiểu **Mimir distributor, ingester, store-gateway, compactor, query-frontend, querier, ruler, tenant** và hai kiểu kiến trúc Mimir 3.x.
4. Nhận diện **VictoriaMetrics** và các hệ thống hỗ trợ Prometheus remote-write/Query API mà **không giả định chúng cùng storage format**.
5. Thiết kế remote-write **WAL → queue → receiver** và Thanos **Prometheus blocks → Sidecar → object store → Store Gateway**.
6. Phân biệt **ingest replication**, **HA scraping/dedup**, **query availability**, **object-store durability** và **disaster recovery**.
7. Chọn labels `cluster`, `replica`, `tenant` và quy tắc query để tránh collisions hoặc double counting.
8. Đánh giá retention, downsampling, histogram, cardinality, capacity/cost và quyền truy cập.
9. Làm lab có **Prometheus + Thanos Sidecar + Thanos Querier + MinIO + Store Gateway**, kiểm chứng đường truy vấn recent và điều kiện xuất blocks lịch sử.
10. Xây runbook cho sự cố ingest/query/compaction, một checklist migration và câu hỏi luyện tập có đáp án.

## 2. Ba đường dữ liệu khác nhau: không dùng thay thế lẫn nhau

```mermaid
flowchart LR
  X["Exporters /metrics"] --> S["Prometheus scrape"]
  S --> L["Local TSDB: head + WAL + blocks"]
  L --> W["remote_write WAL queue"]
  W --> R["Remote-write receiver / backend"]
  L --> SC["Thanos Sidecar"]
  SC -->|"Upload completed TSDB blocks"| O[("Object storage")]
  O --> SG["Thanos Store Gateway"]
  SC --> Q["Thanos Query / StoreAPI"]
  SG --> Q
  Q --> G["Grafana / PromQL API"]
  R --> B["Backend-native Query API"]
  B --> G
```

Trong sơ đồ trên có **hai mô hình ingest dài hạn** khác nhau:

1. **Remote-write path:** Prometheus đọc WAL và gửi các mẫu đã ingest qua một hàng đợi bất đồng bộ đến receiver có khả năng nhận protocol.
2. **Thanos Sidecar block shipping:** Prometheus tạo các TSDB blocks; Sidecar upload những **completed/uncompacted blocks** sang object store; Store Gateway đọc historical blocks và Querier phối hợp data.

Một hệ thống có thể dùng một trong hai hoặc kết hợp có kiểm soát. **Không được suy rằng Sidecar upload từng sample ngay khi scrape**, cũng không coi `remote_write` là upload đầy đủ các TSDB index/chunk blocks. Hai đường có latency, recovery và retention khác nhau.

### Một chiều thứ ba: read/query

- **Prometheus Query API**: `/api/v1/query` và `/api/v1/query_range` trả PromQL results.
- **Thanos Querier**: tổng hợp StoreAPI data từ Sidecar/Store Gateway/Receive và thực thi PromQL, cung cấp API tương thích.
- **Mimir query-frontend/querier**: nhận yêu cầu PromQL và tìm dữ liệu recent/historical ở các thành phần có thẩm quyền.
- **Remote read**: một khả năng cho Prometheus query lấy raw samples/chunks từ remote endpoint; không phải remote-write receiver.

Một backend có thể hỗ trợ remote-write mà **không** hỗ trợ Prometheus remote-read protocol, hoặc hỗ trợ Query API theo profile/version riêng. Cần kiểm tra từng giao diện, không chỉ vì URL có `/api/v1/...`.

## 3. HA và scalability là bốn bài toán, không phải một checkbox

| Mục tiêu | Câu hỏi phải trả lời | Tính năng có thể tham gia |
| --- | --- | --- |
| **HA scraping** | Một scraper chết thì targets còn được scrape không? | Prometheus replicas, scraper sharding/HA |
| **HA ingestion** | Một receiver/zone lỗi thì sample đã nhận còn bền không? | Replication, Kafka/ingester quorum, durable WAL |
| **HA querying** | Một query node/store node lỗi, dashboards còn truy vấn được không? | Querier/frontends replicas, StoreAPI redundancy |
| **Long-term durability** | Data đã đủ tuổi rời local disk có còn ở object storage không? | Object-store replication, retention, compactor, backup |
| **Horizontal ingest scale** | Mỗi giây ingest hàng triệu samples bằng cách nào? | Distributor, sharding, Receive hash-rings, vminsert |
| **Horizontal query scale** | Long-range PromQL và nhiều users chạy song song ra sao? | Query frontend/scheduler/cache, store-gateway sharding |
| **Operational recovery** | Khi outage kéo dài, dữ liệu nào có thể phục hồi? | WAL buffer, replay, object-store consistency, runbooks |

Ví dụ, thêm hai **Prometheus replicas** có thể cải thiện HA scraping nhưng nếu cả hai gửi cùng samples vào backend **không có dedup**, throughput graph có thể bị đếm đôi. Ngược lại, một **object store có replication** giúp độ bền lịch sử nhưng không cứu dashboard **recent data** nếu query path hoặc ingestion path đang down.

### Các failure domain nên tách

- **Exporter/target**: ứng dụng không expose metric.
- **Scraper**: Prometheus không reach/export scrape.
- **WAL/queue**: sample đã được ingest local nhưng chưa đến receiver.
- **Receiver/ingester/Kafka**: remote writes bị từ chối hoặc treo.
- **Object store/block shipper**: historical blocks chưa upload hoặc gateway chưa thấy.
- **Compactor**: blocks cũ không được compact/downsample/retire đúng hạn.
- **Query frontend/querier/store gateway**: query chậm, trả lỗi hoặc partial.
- **Ruler/Alertmanager**: queries có data nhưng alerts/rules không evaluate/route.

Chẩn đoán đúng đòi hỏi xác định **đường lỗi** trước khi chỉnh các tham số timeout, shards hoặc retention.

## 4. Kiến trúc tổng quát Thanos: mở rộng Prometheus bằng các thành phần rời

```mermaid
flowchart TB
  subgraph C1["Cluster North"]
    P1["Prometheus A/B"] --> SC1["Thanos Sidecar(s)"]
  end
  subgraph C2["Cluster South"]
    P2["Prometheus A/B"] --> SC2["Thanos Sidecar(s)"]
  end
  SC1 -->|"Blocks"| S3[("S3 / GCS / Azure / compatible object store")]
  SC2 -->|"Blocks"| S3
  S3 --> ST["Store Gateway(s)"]
  S3 --> CO["Compactor: compact / downsample / retention"]
  SC1 --> TQ["Thanos Query"]
  SC2 --> TQ
  ST --> TQ
  TQ --> QF["Query Frontend"]
  QF --> GA["Grafana / PromQL clients"]
  TQ --> RU["Thanos Ruler (optional)"]
  RU --> AM["Alertmanager"]
```

### Các thành phần và hợp đồng chính

| Thành phần | Vai trò | Ghi chú |
| --- | --- | --- |
| **Prometheus** | Scrape, TSDB local, có thể local rules | Vẫn cần disk bền nếu muốn tránh mất khoảng head data |
| **Sidecar** | Bridge StoreAPI tới Prometheus recent; tùy chọn upload blocks | Cùng lifecycle với Prometheus; có external labels |
| **Receive** | Nhận Prometheus remote write và lưu TSDB; có thể upload blocks | Không cần Sidecar cho những series được ingest qua Receive |
| **Store Gateway** | Phục vụ historical blocks từ object store qua StoreAPI | Caches/index headers giúp query hiệu quả |
| **Compactor** | Compact/downsample/retention trên bucket | Phải được vận hành với ownership bucket/compaction groups đúng |
| **Querier / Query** | PromQL và fan-out StoreAPI; dedup theo replica labels | Không thay đổi nguồn ingest |
| **Query Frontend** | Split/cache/schedule request theo cấu hình | Tăng hiệu năng query, không phải nơi giữ TSDB |
| **Ruler** | Evaluate recording/alerting rules với Thanos data | Phải thiết kế dependencies/freshness/Alertmanager |

Mỗi thành phần có phiên bản, HTTP/gRPC ports và flags riêng; không suy rằng chúng dùng cùng một `prometheus.yml`. Xem tài liệu Thanos component/CLI đúng image version khi triển khai.

## 5. Thanos Sidecar: cầu nối recent data và lịch sử blocks

Sidecar có **hai nhiệm vụ có thể triển khai độc lập**:

1. **StoreAPI cho recent data**: Querier có thể gọi Sidecar để lấy samples từ Prometheus source, bao gồm phần còn ở head/chunks cục bộ, mà không cần đợi block upload.
2. **Block uploader**: nếu được cấu hình object storage, Sidecar upload các **completed, uncompacted Prometheus TSDB blocks** khi chúng được tạo. Một vòng tạo block phổ biến là khoảng **2 giờ** trong cấu hình chuẩn, không phải upload từng scrape.

### Khác biệt giữa hai thời gian

```text
12:00 sample scrape thành công
12:00+ query Thanos có thể thấy recent sample qua Sidecar StoreAPI
~14:00 block đủ điều kiện tạo/upload theo lifecycle TSDB
Sau upload Store Gateway discover block và query historical data
```

Các mốc chỉ minh họa; nguồn và thời gian flush/ship thực tế phụ thuộc Prometheus version, block duration, volume, lifecycle, object storage và Store Gateway synchronization. Không có cam kết một block upload chính xác ở mốc đồng hồ tròn 2 giờ.

### Vì sao cần Prometheus local persistent disk?

Sidecar **không** thay Prometheus WAL durability. Nếu Pod/VM source mất ephemeral disk trước khi data được tạo thành block và upload, bạn có thể mất phần **recent head/WAL**. Khi triển khai production, cân nhắc PVC/replica/AZ layout, local retention đủ cho shipper recovery, **không** chạy Prometheus stateless chỉ vì “đã có S3”.

### Khi Sidecar được dùng để upload blocks

Thanos documentation khuyến nghị đặt:

```text
--storage.tsdb.min-block-duration=2h
--storage.tsdb.max-block-duration=2h
```

trên Prometheus, để ngăn compaction các local blocks đã được upload gây xung đột với Thanos Compactor. Đây là thiết lập **chuyên cho sidecar block shipping**, không cần trong mọi server dùng Sidecar chỉ phục vụ StoreAPI. Với flags và TSDB format mới, luôn đối chiếu hướng dẫn tương thích của Thanos/Prometheus phiên bản đang triển khai.

### Retention local và bucket khác nhau

Prometheus local retention (ví dụ `24h`) quyết định raw samples giữ trên node. Thanos object-store retention do **Compactor/retention policy**, không tự kéo dài chỉ bằng việc có bucket. Nếu Sidecar không upload được quá lâu và local retention xóa blocks, historical data ở bucket có thể có khoảng trống không phục hồi tự động.

## 6. Thanos Receive: con đường remote write thay cho block shipping

Thanos Receive nhận samples từ các Prometheus/Agent thông qua **Prometheus Remote Write protocol**:

```mermaid
flowchart LR
  S["Prometheus / Agent"] -->|"remote_write WAL queues"| RI["Thanos Receive ingress"]
  RI --> R["Receive TSDB + WAL"]
  R -->|"Completed blocks"| O[("Object storage")]
  RI -->|"Replication / routing nếu cấu hình"| RR["Receive peers"]
  R --> Q["Thanos Query StoreAPI"]
  O --> G["Store Gateway"]
  G --> Q
```

### Khi nào Receive đáng cân nhắc?

- Scraping collectors chạy gần targets, dùng **remote_write** ra một trung tâm.
- Không muốn/thể chạy Sidecar cùng mỗi Prometheus instance.
- Cần đưa nhiều Prometheus Agent/server đến một ingest plane tập trung.
- Có thiết kế **hashring, replication, tenant ownership và failure recovery** ở Receive.

**Không coi một container Receive đơn lẻ là HA storage.** Nó có thể lưu dữ liệu nhưng vẫn là điểm lỗi, thiếu replication/retention/compactor, và có nguy cơ mất data khi WAL/disk/receiver lỗi. Receive replication, sharding, 2-phase write behavior và quota cần được thiết kế theo Thanos version.

### Thanos Sidecar và Receive có dùng chung metrics được không?

Nếu cả Sidecar block-ship và remote-write sang Receive **cùng logical series**, query có thể thấy hai đường lưu trữ trùng. Query dedup không được mặc định xử lý một cách đúng trong mọi trường hợp. Phải chọn **một authoritative ingest path cho một metric stream** hoặc có contract dedup/labels đã được kiểm chứng.

## 7. Thanos Store Gateway, Compactor và Query Frontend

### Store Gateway

Store Gateway đọc metadata/index/chunks từ object storage và phục vụ qua **Thanos StoreAPI**. Nó không phải một Prometheus remote-read endpoint đơn giản và không đồng nghĩa dữ liệu cũ được “download về Prometheus local”. Nó có index-header cache và các caching/tuning options để giảm số object-store calls.

### Compactor

Compactor chịu trách nhiệm trên object store:

- Compact các blocks cùng compaction group/label identity khi hợp lệ.
- Có thể tạo các **downsampled blocks** để query khoảng thời gian dài tiết kiệm chi phí, theo retention/resolution policy.
- Áp dụng retention policy cho block resolutions được hỗ trợ.
- Tổ chức việc dọn các block/delete markers theo lifecycle.

**Không chạy hai compactors cùng xử lý một compaction group/bucket mà thiếu cơ chế phối hợp được hỗ trợ**. Trong topology cơ bản, chạy **một Compactor owner** cho bucket. Object-store deletion/retention là hành động phá hủy dữ liệu lịch sử, phải có backup/recovery và change review.

### Thanos Query và Query Frontend

Thanos Query là PromQL query engine **fan-out tới nhiều StoreAPI endpoints** (Sidecar, Store Gateway, Receive, Ruler...) và xử lý replica labels/dedup theo cấu hình. Query Frontend nằm phía trước để cache/split, giúp người dùng và Grafana dùng **một Prometheus-compatible HTTP API**.

**Partial response** là quyết định vận hành quan trọng: nếu một store lỗi, trả partial có thể giúp dashboard còn data nhưng che thiếu cluster; nếu abort, query lỗi rõ thay vì lặng lẽ thiếu dữ liệu. Chọn policy khác nhau cho dashboards exploratory và alerts/SLO reporting, kết hợp data-completeness monitoring.

## 8. Grafana Mimir: backend metrics phân tán, không phải Thanos đổi tên

Grafana Mimir là hệ thống metrics đa tenant có **Prometheus-compatible ingestion và query interfaces**. Mimir thường nhận dữ liệu từ Prometheus/Agent/Grafana Alloy qua **remote write**, rồi phân phối samples vào một hệ thống lưu trữ được mở rộng theo thành phần.

```mermaid
flowchart LR
  P["Prometheus / Agent / Alloy"] -->|"remote_write"| D["Mimir Distributor(s)"]
  D --> K{"Mimir architecture"}
  K -->|"Ingest storage"| KA["Kafka / Kafka-compatible log"]
  K -->|"Classic"| I["Stateful ingester ring"]
  KA --> IC["Read-path ingesters"]
  I --> O[("Object store: TSDB blocks")]
  IC --> O
  O --> SG["Store Gateway"]
  I --> Q["Querier"]
  IC --> Q
  SG --> Q
  Q --> F["Query Frontend / Scheduler"]
  F --> G["Grafana / PromQL"]
```

Sơ đồ thể hiện **hai lựa chọn kiến trúc khác nhau**; một deployment không chạy cả hai write paths như thể đó là cùng một pipeline. Cách triển khai/phiên bản của từng component cần tuân theo kiến trúc đã chọn.

### Hai kiến trúc Mimir từ 3.0

| Khía cạnh | **Ingest storage architecture** (ưu tiên từ Mimir 3.0) | **Classic architecture** |
| --- | --- | --- |
| Write path | Distributor → Kafka log | Distributor → ingesters theo ring/quorum |
| Điểm nhận ACK ghi | Khi Kafka commit theo cấu hình durability | Khi đạt quorum ingester replicas |
| Vai trò ingester | Consume Kafka, phục vụ recent query, tạo blocks | Nhận writes trực tiếp, lưu WAL/head, phục vụ queries |
| Decouple reads/writes | Tốt hơn nhờ Kafka bridge | Query load có thể ảnh hưởng ingester write path |
| Recovery sau ingester downtime | Có thể catch up từ Kafka nếu offsets/log còn | Phụ thuộc WAL local/replication và giới hạn dữ liệu bỏ lỡ |
| Điều kiện vận hành | Kafka-compatible infrastructure và topology phù hợp | Stateful ingester replication/rings |

**Lưu ý lịch sử:** các tài liệu/bài viết Mimir 2.x thường mô tả *classic distributor → ingester quorum* như kiến trúc duy nhất. Với Mimir 3.x, ingest storage qua Kafka là **preferred/stable**, còn classic có vòng đời hỗ trợ/deprecation cần theo dõi. Không dùng một sơ đồ cũ để viết chính sách durability/ACK cho cluster Mimir mới. Xem https://grafana.com/docs/mimir/latest/get-started/about-grafana-mimir-architecture/ .

## 9. Mimir write path: distributor, Kafka/ingesters và giới hạn tenant

### Distributor là ingestion entry point

Mimir Distributor tiếp nhận remote-write requests, xác minh series/labels/timestamps theo các rules phiên bản, **enforce per-tenant limits** và chuyển samples theo cơ chế sharding/replication tương ứng kiến trúc. Nó thường chạy nhiều replicas, sau **HTTP load balancer hoặc gateway** có thể phân phối request đều.

Một mẫu Prometheus remote-write cấu hình:

```yaml
remote_write:
  - name: mimir-central
    url: https://metrics.example.invalid/api/v1/push
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /run/secrets/metrics-write-token
```

Đây là **endpoint minh họa sau gateway**, không phải URL chuẩn của mọi Mimir deployments. Một số Mimir setups dùng `/api/v1/push`, nhưng gateway/ingress prefix và authentication có thể khác; phải dùng endpoint do platform cung cấp. `example.invalid` cố ý không phải máy chủ thật, nên không dùng kết quả curl tới URL này để chẩn đoán.

### Trong classic architecture

```text
Prometheus remote_write
  → Mimir Distributor
  → sharding theo series hash / ingester ring
  → replication factor (thường 3 trong cấu hình tham khảo)
  → ingest quorum ACK
  → in-memory TSDB + WAL + blocks trên ingesters
  → upload blocks lên object store
```

Nếu RF=3, quorum phổ biến yêu cầu **2/3 ingesters** thành công để ghi được ACK. **Không** kết luận rằng mọi cluster dùng RF=3 hoặc mọi ACK đều là object-store durable: những semantics này phụ thuộc cấu hình, write-path architecture và failure domain.

### Trong ingest storage architecture (Mimir 3.x)

```text
Prometheus remote_write
  → Distributor
  → Kafka partition(s)
  → ACK khi Kafka commit theo cấu hình persistence/replication
  → ingester(s) consume Kafka
  → recent data phục vụ query
  → TSDB blocks → object store
```

Đường ghi **kết thúc tại Kafka**. Sự cố các read-path ingesters không nhất thiết dừng write throughput nếu Kafka/distributors còn hoạt động, nhưng recent queries có thể bị trễ cho đến khi ingesters catch up. Read-after-write không mặc định mạnh tuyệt đối: phải đánh giá freshness và chính sách consistency theo phiên bản/Query API.

### Backpressure không biến mất

Khi remote backend không nhận writes:

- Prometheus sender có **remote_write queues đọc WAL**, số samples pending/retried/failed tăng theo semantics.
- Gateway có thể trả **429**, **5xx**, timeout hoặc lỗi khác.
- Mimir có thể có **limits per tenant** như ingestion rate, active series, label count, query cost, retention.
- Nếu outage dài và sender WAL bị truncate khi chưa chuyển samples, một phần dữ liệu remote có thể **mất vĩnh viễn**, dù sender đã từng scrape thành công.

Tăng `max_shards` vô hạn ở Prometheus **không giải quyết được** quota tenant hoặc Kafka/object-store capacity; có thể làm backend bị quá tải hơn.

## 10. Mimir read path: recent, object-store historical và query frontend

Thực thi một câu:

```promql
sum by (cluster, service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

có thể phải lấy:

- **Recent samples** từ ingesters đang phục vụ queries.
- **Older samples** từ object-storage blocks qua Store Gateways.
- Metadata/index phù hợp với matchers, timeout và tenant scope.

Query Frontend nhận PromQL request, có thể **split range queries, cache results, quản lý queue/limits**. Querier thực thi PromQL trên tập series từ các stores. Query Scheduler là thành phần tùy chọn giúp phân phối truy vấn và quản lý queue theo topology.

### Khi data đã gửi thành công nhưng query chưa thấy

Đối với ingest storage qua Kafka, một remote-write ACK có thể đến **trước** khi ingester consume và làm samples queryable. Trong điều kiện bình thường độ trễ có thể ngắn, nhưng khi Kafka/ingester lag tăng thì Grafana query recent có thể phản ánh dữ liệu cũ hơn.

Mimir có cơ chế **strong read consistency** trong một số modes/versions với header như:

```text
X-Read-Consistency: strong
```

cho những trường hợp cần bảo đảm query nhìn thấy writes đã được commit trước yêu cầu; điều đó có thể **tăng query latency** và chịu timeout nếu ingesters không catch up. Không thêm header này bừa bãi cho mọi dashboard hoặc mô tả nó hoạt động giống nhau trên classic/ingest storage và mọi gateway.

### Query fan-out và cache không sửa dữ liệu sai

Frontend cache có thể làm query nhanh hơn, nhưng không khắc phục:

- Labels `cluster/replica/tenant` trùng danh tính.
- Hai HA scrapers cùng góp data bị double count.
- Counter reset bị aggregate sai thứ tự.
- Mất remote-write samples trước khi receiver nhận.
- Retention xóa data hoặc missing series do quota.

Chất lượng data pipeline vẫn là trách nhiệm end-to-end.

## 11. Mimir multi-tenancy: làn ranh bảo mật và vận hành

Mimir tổ chức data theo **tenant**. Trong triển khai có multi-tenancy enabled, một request thường cần tenant identifier qua:

```text
X-Scope-OrgID: team-observability
```

Gateway/auth proxy phải **xác thực người dùng và ánh xạ tenant được phép**, không tin một header client tự khai báo nếu deployment có nhiều khách hàng. Mimir mặc định không thay một identity provider hay proxy authorization đầy đủ.

### Hai cấu hình không được đánh đồng

**Trên Prometheus sender** có thể dùng:

```yaml
remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/push
    headers:
      X-Scope-OrgID: team-observability
```

Đây chỉ là **ví dụ kỹ thuật về header ở trusted internal lab**; trong production, để bảo mật multi-tenant, không cho user tự đặt tenant ID tùy tiện mà không qua authorization layer. Mimir server có các modes/flags để bật hoặc tắt multitenancy trong môi trường tin cậy; config exact theo version.

### Tenant không bằng Prometheus label

`tenant="team-a"` trong series labels **không phải** cơ chế quyền truy cập tương đương header/identity của backend. Nếu hai nhóm cùng được phép ghi một tenant, có thể tạo label collisions và chia sẻ quota; nếu tách tenant nhưng cùng metric names, query clients cần query đúng tenant scope. Phân tách dữ liệu **là thiết kế security & operations**, không phải đơn thuần thêm một dimension cho PromQL.

### Bộ điều khiển chi phí theo tenant

- Ingestion samples/s và burst.
- Active series/cardinality.
- Series label count/length, exemplar/native histogram policy.
- Query lookback/time range, max series/chunks fetched.
- Concurrent queries/queue.
- Retention window và object-storage usage.
- Ruler/Alertmanager resources, nếu được bật.

Các limit names/threshold thay đổi theo version và deployment mode; chỉ dùng một giá trị “chung cho mọi tenant” khi dữ liệu thực chứng minh đủ.

## 12. Các thành phần Mimir: trách nhiệm riêng, không phải dịch vụ thay thế được nhau

| Thành phần | Đường dữ liệu | Vấn đề vận hành |
| --- | --- | --- |
| **Distributor** | Writes ingress, validation, per-tenant limits, sharding | HTTP load balance, rate limits, rejects |
| **Kafka/ingest storage** | Durable write bridge trong kiến trúc ưu tiên | Broker/partition capacity, lag, retention/replication |
| **Ingester** | Recent query data, WAL/blocks, upload | Memory, active series, WAL, consume lag, replication |
| **Store-gateway** | Historical blocks query | Index cache, bucket listing, sharding, I/O |
| **Compactor** | Compact blocks, retention/deletion | Disk scratch, delete delay, tenant compaction |
| **Querier** | Fetch raw series và thực thi PromQL | Memory/chunk scans, timeout, cardinality |
| **Query-frontend** | Split/cache/queue query | Frontend cache correctness, fairness, fan-out |
| **Query-scheduler** | Optional scheduling/fairness | Scheduler capacity, workers connectivity |
| **Ruler** | Recording/alert rules ở backend | Rule dependencies, evaluation lag, missed iterations |
| **Alertmanager** | Alert grouping/routing/silencing | Routing secrets, tenant isolation, HA notifications |
| **Gateway/auth proxy** | HTTP ingress, auth, tenant mapping | TLS, rate limit, audit logs |

Mimir một binary có thể chạy **monolithic** để học/thử, hoặc **microservices/distributed** để sản xuất. Một container monolithic không tự biến thành hệ thống HA; dù nó nhận Remote Write và trả PromQL, sự cố process/host vẫn ảnh hưởng cả read/write path.

## 13. VictoriaMetrics và những backend “tương thích” khác

VictoriaMetrics cung cấp remote-storage integration với Prometheus và Prometheus-compatible query APIs, nhưng **không triển khai Thanos Sidecar block format/StoreAPI như một bản sao của Thanos**. Nó có kiến trúc **single-node** và **cluster** với các thành phần `vminsert`, `vmstorage`, `vmselect`; ngoài ra hệ sinh thái có `vmagent`, `vmalert`.

Một remote-write fragment ví dụ cho VictoriaMetrics **single-node**:

```yaml
remote_write:
  - name: vm-single
    url: http://victoriametrics:8428/api/v1/write
```

Đây là path của single-node theo tài liệu VictoriaMetrics; **cluster ingest endpoint khác** (phụ thuộc tenant/path của `vminsert`). Không đổi host sang `vminsert` rồi giữ nguyên path mà mong hoạt động.

### Compatibility phải kiểm tra từng mặt

| Hợp đồng | Câu hỏi cần xác minh |
| --- | --- |
| **Remote write** | V1/v2 protobuf, native histograms, exemplars, metadata, time ordering? |
| **Query API** | PromQL/MetricsQL semantics và các hàm, query_range/series/labels APIs? |
| **Authentication/tenant** | Header, token, gateway, tenant paths? |
| **Retention** | Đặt theo thời gian/kích thước, per tenant hay per cluster? |
| **High availability** | Replication/dedup/failover semantics thực tế? |
| **Storage format** | Có đọc Thanos object-storage blocks hay dùng native format riêng? |
| **Operational scale** | CPU/RAM/disk, partitioning, backup, upgrades? |

**“Prometheus-compatible” không có nghĩa tương thích từng byte mọi block format/remote-read API hoặc every PromQL edge case.** Với hệ thống có native histograms/UTF-8 metric names/OOO samples và các feature mới, bắt buộc kiểm thử end-to-end trên đúng versions.

## 14. Bảng quyết định Thanos, Mimir và VictoriaMetrics

| Nhu cầu/đặc tính | Thanos | Mimir | VictoriaMetrics |
| --- | --- | --- | --- |
| Giữ các Prometheus servers hiện hữu và mở rộng query | **Mạnh** qua Sidecar + Query | Có thể ingest qua remote write | Qua remote write / query API |
| Block shipping từ Prometheus TSDB local | Sidecar hỗ trợ | Không phải path kiến trúc Mimir mặc định | Không phải path native |
| Centralized remote-write ingress | Thanos Receive | Mimir Distributor | VictoriaMetrics/vminsert |
| Long-term object-storage blocks | Thành phần trung tâm | Thành phần trung tâm | Không giả định format/semantics giống Thanos/Mimir |
| Horizontal scale | Query/store/receive topology theo thiết kế | Microservices with ingest/query separation | Cluster components vminsert/vmstorage/vmselect |
| Multi-tenancy | Có thể qua Receive/Store/compaction/labels/gateway, phải thiết kế | Tích hợp tenant model rõ | Tùy single-node/cluster/tenant path |
| HA query dedup | Thanos Query có dedup replica labels | HA tracker ở Distributor và topology | Cơ chế riêng, cần xem docs |
| Downsampling | Thanos Compactor hỗ trợ | Không suy giống Thanos; cache/query features riêng | Theo engine riêng |
| Ruler/alerts | Thanos Rule | Mimir Ruler, optional Alertmanager | vmalert/vm ecosystem |
| Độ phức tạp | Nhiều thành phần nhỏ, cần bucket/label discipline | Nhiều services, Kafka/tenant/cache/HA nếu scale lớn | Tùy single-node vs cluster |

**Đây là bảng định hướng kiến trúc, không phải xếp hạng hiệu năng hoặc tổng chi phí.** Hai phiên bản và workload khác nhau có thể đảo chiều trade-off; cần thử nghiệm với sample ingestion, series churn, query concurrency, SLO latency và failure injection thật.

## 15. Chọn kiến trúc dựa trên yêu cầu cụ thể

### Phương án A — “Đang có Prometheus servers, muốn lịch sử dài và global query”

Thanos Sidecar + object storage + Store Gateway + Querier thường là điểm khởi đầu tự nhiên vì ít phải thay pipeline scrape hiện có. Chú ý block shipping và HA replica labels.

### Phương án B — “Rất nhiều agents remote-write về trung tâm”

Thanos Receive hoặc Mimir hoặc backend remote-write-compatible phù hợp. Cần tenant isolation, receiver scaling/replication, WAL retry limits, object-store durability và query frontend.

### Phương án C — “Multi-tenant metrics as a platform”

Mimir hoặc hệ backend được thiết kế multi-tenant có thể phù hợp hơn khi cần per-tenant quota, query fairness, distributed rule evaluation và access governance. Mimir 3.x ingest storage yêu cầu đánh giá Kafka **như một thành phần production-critical**.

### Phương án D — “Một ứng dụng nhỏ, 30 ngày data”

Một Prometheus server với disk/retention đúng có thể đơn giản và đáng tin hơn một distributed stack nhiều thành phần. **Không tăng độ phức tạp chỉ vì muốn dùng sản phẩm có tên HA**.

### Phương án E — “Historical SLO và alerts phải đúng khi mất một vùng”

Kết hợp backend phù hợp với **data completeness semantics, multi-region failover, dedup, rule evaluation và alerts**. Không chọn sản phẩm chỉ từ query latency benchmark khi yêu cầu chính là **không che mất vùng**.

## 16. Object storage là nơi giữ blocks, nhưng “rẻ” không có nghĩa miễn phí

Thanos/Mimir thường dùng object store cho long-term TSDB blocks. Một block có metadata, index, chunks và có thể thêm metadata về labels/thời gian/resolution. **Object store không phục vụ PromQL trực tiếp**; cần Store Gateway/Query/read services để tìm, tải và xử lý series.

### Cấu trúc chi phí

\[
\text{Tổng chi phí} \approx
\text{Object bytes}
+\text{API requests}
+\text{egress}
+\text{cache/disk}
+\text{CPU/RAM query}
+\text{compaction}
+\text{replication}.
\]

Khi có hàng triệu series, **index và metadata churn** có thể tốn không kém sample bytes. Query 1 năm với matchers rất rộng có thể làm nhiều Store Gateway workers quét indexes, tải chunk ranges và gây egress lớn.

### Compaction, downsampling, retention

- **Compaction** gom những blocks hợp lệ để giảm số block/index thao tác và tăng hiệu quả query.
- **Downsampling** giảm resolution đối với dữ liệu cũ nếu product hỗ trợ, cải thiện long-range query nhưng có thể thay đổi độ chính xác/kết quả khi dùng step nhỏ.
- **Retention** xóa data vượt chính sách; không phải chỉ TTL trên Prometheus local.
- **Object-store lifecycle rules** độc lập có thể xóa objects mà TSDB backend chưa kịp compact/query, gây data loss. Không đặt bucket TTL mù quáng bên ngoài cơ chế Compactor mà chưa hiểu interplay.

### Không nhầm downsampling và “dữ liệu gốc còn nguyên”

Nếu giữ raw resolution ngắn hơn downsampled resolution, một truy vấn p99 ngắn window trên dữ liệu một năm trước có thể không đạt độ phân giải như dữ liệu mới. Đánh giá **resolution, steps, lookback và downsample policy** cho từng báo cáo SLO và compliance.

## 17. Hợp đồng nhãn `cluster`, `replica` và external labels

Một service `checkout` ở hai clusters có thể xuất:

```text
http_requests_total{job="checkout",instance="10.0.0.5:8080",code="200"}
```

Nếu đưa cả hai vào backend với cùng metric name/labels, receiver có thể hiểu chúng là một series, dẫn đến collisions/out-of-order hoặc query tổng sai. Prometheus `global.external_labels` thường thêm các dimensions mô tả **nguồn metric stream** cho đường integration:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-north
    replica: prometheus-a
```

### Local query khác global query

Tại Prometheus local, raw scraped series **không tự mang external labels** chỉ vì có `external_labels`. Nhưng khi dữ liệu được remote-written hoặc Thanos Sidecar bổ sung block metadata, các nhãn đó giúp phân biệt sources. Nếu một metric đã có label `cluster` do instrumentation, external label cùng tên **không phải lời hứa ghi đè**. Kiểm chứng labelset cuối tại Querier/backend.

### Phân biệt cluster với replica

| Nhãn | Ý nghĩa mong muốn | Được bỏ trong dedup? |
| --- | --- | --- |
| `cluster` | Cụm/site logical khác nhau | **Không**, trừ khi chúng thật sự là một logical source |
| `environment` | Production/staging/dev | Không để gộp hai môi trường |
| `replica` | Bản sao scraper cùng logical targets | Có thể dùng làm Thanos Query dedup label khi topology chuẩn |
| `job`/`instance` | Target identity | Không drop tùy tiện |
| `service`/`namespace` | Business/workload dimensions | Tùy query, không phải dedup identity |
| `tenant` | Phạm vi khách hàng/quyền truy cập | Không thay thế backend auth/tenant header |

### HA replicas trong Thanos Query

Ví dụ North có hai Prometheus replicas, cùng scrape tập targets:

```yaml
# Prometheus A
global:
  external_labels:
    cluster: prod-north
    replica: a
```

```yaml
# Prometheus B
global:
  external_labels:
    cluster: prod-north
    replica: b
```

Thanos Query có thể được cấu hình với **`--query.replica-label=replica`** để dedup logical streams khi chúng được phát từ các nguồn tương đương. Điều này không phải phép cộng/ghi đè từng byte bất kể timestamp; implementation sử dụng các heuristics/semantics tùy version để chọn mẫu từ replicas khi failover. Không dùng dedup label để trộn **hai clusters khác nhau** hoặc hai nguồn ghi số liệu khác nhau.

### Mimir HA tracker

Mimir Distributor có cơ chế **HA tracker** có thể deduplicate writes từ Prometheus HA pairs dựa trên labels và config được chấp nhận, trong khi Thanos thường cho phép **query-time dedup** ở Querier. Đây là hai điểm can thiệp khác nhau:

- **Ingest dedup**: hạn chế số replica samples được lưu khi receiver xử lý writes.
- **Query dedup**: backend có thể lưu replicas riêng, rồi hợp nhất trong query path.

Không giả định cùng mức chi phí lưu trữ hoặc failure behavior. Thử nghiệm cho từng topology, đặc biệt lúc failover và mất một replica.

## 18. Partial responses, data completeness và alerting

Giả sử North có 10 req/s, South có 6 req/s:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Khi Store Gateway của South lỗi, một Query layer cho phép **partial response** có thể trả **10 req/s** mà người xem tưởng toàn hệ thống traffic giảm từ 16 xuống 10. Đây không phải sai cú pháp PromQL; input thiếu.

### Hai chính sách thường gặp

1. **Partial allowed**: dashboard tiếp tục trả dữ liệu còn sẵn; nên hiển thị warning/annotation từ query API và trạng thái store endpoints.
2. **Partial rejected/abort**: query lỗi rõ thay vì báo KPI thiếu; phù hợp hơn cho một số SLO/alerts đòi input đầy đủ.

Không thể coi chính sách nào đúng cho mọi tình huống. NOC exploratory dashboard có thể ưu tiên availability; SLO compliance report thường cần cảnh báo thiếu dữ liệu hoặc coi kết quả là unknown.

### Checklist data completeness

- Danh sách **expected clusters/tenants/stores** được duy trì độc lập với danh sách endpoints hiện còn discover được.
- Query frontend/querier có metrics và logs về store failures, partial responses, request timeouts.
- Alerts cho missing metrics hoặc pipeline heartbeat không bị thay bằng `or vector(0)` vô điều kiện.
- HA dedup không vô tình hợp nhất hai logical sources vốn cần góp số liệu riêng.
- Ruler/alert evaluation được monitor riêng và có dependency về data freshness.

### Vì sao `up=1` chưa đủ

`up{job="prometheus"}=1` chỉ cho thấy một scrape target phản hồi; nó không chứng minh TSDB blocks đã upload S3, Store Gateway đã discover blocks, query có đầy đủ cluster labels, hay tenant routing đúng. Mỗi đường cần **bằng chứng ở đúng tầng**.

## 19. Tính dung lượng theo sample rate và retention

Một mô hình lập kế hoạch đơn giản:

- `S` = số active series.
- `I` = scrape interval tính bằng giây.
- `D` = retention days.
- `B` = bytes/sample hiệu dụng sau compression/index overhead, là **giả định đo được** theo workload.

Số samples:

\[
N = S\times\frac{86400D}{I}.
\]

Dung lượng ước lượng:

\[
\mathrm{StorageBytes} \approx N\times B.
\]

Giả sử **2.000.000 active series**, interval **30 giây**, retention **90 ngày**, và **2 bytes/sample** *chỉ dành cho một mô hình compression giả định*:

\[
N=2{,}000{,}000\times(90\times86400/30)
 = 518{,}400{,}000{,}000\ \text{samples}.
\]

\[
N\times2\ \mathrm{B} \approx 1.0368\ \mathrm{TB}.
\]

Đây là kích thước **sample payload ở mức ước lượng**, chưa bao gồm index/labels, WAL, overlapping blocks trong compaction, replication, downsampling, cache, multipart upload, object-store API costs, query scratch/egress hoặc tăng trưởng series. **Không lấy 2 bytes/sample làm định mức Prometheus bắt buộc**, phải benchmark với dữ liệu và retention thật.

### Nếu ingestion có nhiều replica sources?

Với HA replicas và **không ingest dedup**, object-store footprint có thể tăng gần tương ứng số bản sao trước khi compaction/downsampling, tùy backend. Query dedup **không đồng nghĩa không trả phí lưu các replica samples**.

### Network và queue capacity

Từ `S=2,000,000` và `I=30s`:

\[
\mathrm{IngestionRate}\approx66{,}667\ \mathrm{samples/s}.
\]

Nếu receiver down 20 phút:

\[
66{,}667\times1200\approx80{,}000{,}000\ \mathrm{samples}.
\]

Remote-write queue/WAL recovery không có không gian vô hạn; người vận hành phải đo remote-write backlog age, timeout/retry, throughput phục hồi và khả năng receiver drain backlog. Đối với **Sidecar upload**, lại cần đánh giá độ dài local retention và thời điểm blocks đủ điều kiện upload.

## 20. Kiến trúc sản xuất nhiều vùng: đừng đặt mọi thành phần ở một AZ

```mermaid
flowchart TB
  subgraph NA["Region North"]
    N1["Prometheus A"] --> NS1["Sidecar A"]
    N2["Prometheus B"] --> NS2["Sidecar B"]
  end
  subgraph SA["Region South"]
    S1["Prometheus A"] --> SS1["Sidecar A"]
    S2["Prometheus B"] --> SS2["Sidecar B"]
  end
  NS1 --> O[("Object storage - durable lifecycle")]
  NS2 --> O
  SS1 --> O
  SS2 --> O
  O --> SG1["Store Gateway A"]
  O --> SG2["Store Gateway B"]
  NS1 --> Q1["Querier A"]
  NS2 --> Q1
  SS1 --> Q2["Querier B"]
  SS2 --> Q2
  SG1 --> Q1
  SG2 --> Q2
  Q1 --> F["Query Frontend / LB"]
  Q2 --> F
  F --> G["Grafana/Ruler"]
```

Mô hình chỉ minh họa separation và redundancy; nó **không tự cung cấp dedup hoặc highly available object store**. Cần cấu hình replica labels, service discovery, query endpoints, StoreAPI TLS/auth, object-store backend replication, compaction ownership và deployment topology thực tế.

### Phân chia tài nguyên theo workload

- **Scrapers** gần targets, có local TSDB/WAL và network path tương thích.
- **Sidecar/Receive** gần source/ingest plane; không expose StoreAPI gRPC ra Internet không có auth.
- **Object-store buckets** có lifecycle/retention/replication policy và access roles tách biệt.
- **Store Gateway** có cache và giới hạn I/O để tránh object-store request storms.
- **Querier/Frontend** scale theo concurrent query load, memory/chunk scans, cache hit ratio.
- **Compactor** có disk scratch/CPU/bucket access, được run như singleton/compaction groups theo docs.
- **Ruler** đánh giá rules theo schedule và có monitoring failures/lag; Alertmanager routing được bảo vệ.

### Failure injection phải có ranh giới

Thử stop một Query replica, một Sidecar, một Store Gateway hoặc ngắt object store **trong lab/staging** rồi quan sát kết quả. Không thử stop/query flood hoặc xóa blocks trên production chỉ để chứng minh HA.

## 21. Backup, disaster recovery và retention không phải cùng khái niệm

**Retention** trả lời “giữ dữ liệu bao lâu”. **High availability** trả lời “khi một thành phần hỏng, dịch vụ còn hoạt động không”. **Backup/restore** trả lời “có phục hồi được dữ liệu sau lỗi con người, corruption, xóa nhầm, ransomware hoặc mất vùng lưu trữ không”.

### Object store là nơi bền, chưa chắc là backup

Một bucket có replication có thể sao chép **cả thao tác xóa nhầm hoặc cấu hình retention sai**. Nếu compliance yêu cầu khôi phục point-in-time, cần versioning/immutability, cross-region backup, IAM guardrails hoặc chiến lược snapshot phù hợp với object store/backends được hỗ trợ.

### Block lifecycle do compactor quản lý

Không trực tiếp xóa một vài `ULID` blocks trong object store khi query lỗi mà chưa hiểu index metadata, overlap, deletion marks và compactor expectations. “Xóa rồi upload lại” có thể tạo **mất dữ liệu hoặc query inconsistency**.

### RPO/RTO phải tính theo từng tầng

| Tầng | RPO/RTO câu hỏi |
| --- | --- |
| Prometheus local WAL/head | Mất node và disk trước block upload thì mất bao nhiêu recent data? |
| Remote write sender WAL | Receiver down lâu có vượt recovery window? |
| Mimir Kafka/classic ingester | ACK durability ở điểm nào? Có khả năng replay/replication? |
| Object-store blocks | Block upload đã xác minh complete? Bucket replication/backup? |
| Query layer | Query availability khi một store/Gateway/AZ lỗi? |
| Ruler/alerts | Khi query data partial, alerts có đúng/đủ không? |

Một SLA “99,9% Prometheus UP” không thể thay thế RPO/RTO cho lịch sử metrics.

## 22. SLO của hệ metrics: ingest, freshness, query và completeness

Đề xuất bốn nhóm mục tiêu riêng:

| Nhóm SLO | Ví dụ chỉ báo | Lưu ý |
| --- | --- | --- |
| **Ingest** | Tỷ lệ writes accepted/rejected, samples received | Không tính all HTTP 2xx là lịch sử durable tuyệt đối |
| **Freshness** | Age của latest expected sample ở backend | Phải xử lý missing series, clock skew |
| **Query** | Latency p95, error rate, timeout, partial responses | Phân biệt query API UP với query result complete |
| **Historical availability** | Tỷ lệ expected time ranges/blocks queryable | Kiểm tra object store/Store Gateway/retention |

### Một test freshness đơn giản

Với service luôn phát một Gauge ổn định:

```promql
time() - timestamp(
  demo_temperature_celsius{cluster="course-lab"}
)
```

Metric này đo **tuổi sample được instant selector chọn**, không chỉ network lag. Nếu source metric biến mất, query có thể trả vector rỗng, không tự tạo age vô hạn. Dùng expected inventory hoặc `absent` để phát hiện missing series, và đo receiver/ingester/querier lag theo metrics chuyên dụng.

### Phân biệt data plane và control plane

Một Query Frontend vẫn healthy nhưng Store Gateway mất index cache có thể làm historical queries rất chậm. Một Distributor khỏe nhưng Kafka down có thể làm writes bị từ chối. Một Compactor bị lỗi trong vài giờ có thể không lập tức phá query, nhưng lâu dài làm tăng blocks/cost và retention backlog. Đặt alert đúng mức độ ảnh hưởng và time horizon cho từng thành phần.

## 23. Lab tổng thể: Prometheus + Sidecar + MinIO + Store Gateway + Thanos Query

Lab này chủ động chọn **Thanos Sidecar path** thay vì dựng một Mimir production cluster nhiều thành phần. Lý do: người học có thể quan sát rõ ba miền dữ liệu **Prometheus local**, **object storage** và **query layer** mà không phải triển khai Kafka/tenant gateway. Các nguyên tắc về HA/durability/labels áp dụng sang Mimir nhưng **lệnh vận hành không thể đổi tên tương đương**.

```mermaid
flowchart LR
  E["Python demo exporter :8000"] --> P["Prometheus :9090\nTSDB local on prom-data"]
  P --> S["Thanos Sidecar\nStoreAPI :10901"]
  S -->|"Completed blocks"| M[("MinIO bucket thanos")]
  M --> SG["Thanos Store Gateway\nStoreAPI :10901"]
  S --> Q["Thanos Querier\nPromQL :9090"]
  SG --> Q
  Q --> G["curl / Grafana / browser"]
  M --> C["Thanos Compactor\nSingleton in lab"]
```

### Điều gì được kiểm chứng trong một phiên lab ngắn?

1. Prometheus scrape exporter và có `demo_longterm_requests_total` trong **local TSDB**.
2. Sidecar kết nối tới Prometheus, quảng bá **StoreAPI**.
3. Thanos Querier query ngay **recent samples qua Sidecar** dù bucket chưa có TSDB block.
4. MinIO cung cấp **một object-store bucket riêng**, có config S3-compatible, khác với Prometheus TSDB volume.
5. Store Gateway đọc blocks từ bucket khi có blocks được upload.
6. Compactor có thể vận hành trên bucket với **một owner** duy nhất, sau khi dữ liệu blocks đủ điều kiện.

### Giới hạn thời gian thực hành

**Trong vài phút sau khi start, bucket có thể hoàn toàn trống.** Prometheus thường tạo các TSDB blocks theo khoảng **2 giờ** (mặc định/min=max=2h trong lab). Sidecar chỉ upload **completed blocks**, không upload từng sample ngay lúc scrape. Vì vậy:

- **Bài test recent query ngay lập tức** có thể PASS qua Sidecar.
- **Bài test historical query qua Store Gateway** chỉ thực sự test được sau khi bucket có completed blocks.
- Không tuyên bố Store Gateway đã phục vụ historical data chỉ vì Thanos Query đang trả dữ liệu mới.
- Không chỉnh block duration xuống vài giây, xóa WAL hoặc cưỡng ép TSDB compaction production để có block “nhanh”.

Trong một buổi học không có đủ lịch sử, có thể kiểm tra Store Gateway health/empty bucket và ghi lại **đường data sẽ hoạt động khi block ship**. Muốn thử hành vi historical, hãy dùng **bộ dữ liệu có blocks hợp lệ đã được tạo theo quy trình riêng** hoặc quan sát một deployment lab duy trì lâu hơn, không đổi semantics của Prometheus một cách nguy hiểm.

### Các giới hạn an toàn

Lab **không** có production-grade TLS, authentication, HA, IAM isolation, tenant quotas, bucket versioning hoặc backup. Tất cả published host ports bind `127.0.0.1`. **Không dùng credential lab trên môi trường thật**, không để các API quản trị/StoreAPI gRPC mở Internet.

## 24. Tạo thư mục lab và cấu trúc files

Trên Linux/macOS hoặc terminal POSIX có Docker Compose V2:

```bash
mkdir -p prometheus-thanos-longterm-lab/config
mkdir -p prometheus-thanos-longterm-lab/exporter
cd prometheus-thanos-longterm-lab
```

Cấu trúc tệp sẽ tạo:

```text
prometheus-thanos-longterm-lab/
├── compose.yaml
├── config/
│   ├── prometheus.yml
│   └── bucket.yml
└── exporter/
    └── exporter.py
```

Trên Windows PowerShell dùng `New-Item -ItemType Directory` hoặc File Explorer để tạo cấu trúc tương đương. Các lệnh `docker compose` phía dưới không đòi Python trên host vì exporter chạy trong container.

### Versions dùng để minh họa

| Image | Vai trò | Ghi chú |
| --- | --- | --- |
| `prom/prometheus:v3.5.0` | Local Prometheus TSDB | Image tag cố định cho demo |
| `quay.io/thanos/thanos:v0.42.4` | Sidecar, Query, Store, Compactor | Release tag được Thanos công bố năm 2026 |
| `quay.io/minio/minio:RELEASE.2025-09-06T17-38-46Z` | S3-compatible lab object store | Không phải managed S3 production |
| `minio/mc:latest` | Chỉ tạo bucket lần đầu | **Không được pin**, khi cần tái lập hãy pin image digest đã kiểm thử |
| `python:3.12-alpine` | Demo exporter | Không cài thêm thư viện |

Không giả định những tags này luôn an toàn hoặc phù hợp kiến trúc CPU. Trước production hãy kiểm tra registry, release notes, tương thích TSDB format (kể cả XOR/XOR2, histograms), image digests và chính sách security patch.

### Ports và storage

| Service | Host port | Container port | Storage |
| --- | --- | --- | --- |
| Thanos Query | `127.0.0.1:9090` | `thanos-query:9090` | Stateless query |
| Prometheus | `127.0.0.1:9091` | `prometheus:9090` | `prom-data` |
| MinIO S3 API | `127.0.0.1:9000` | `minio:9000` | `minio-data` |
| MinIO Console | `127.0.0.1:9001` | `minio:9001` | Cùng MinIO volume |
| Sidecar | Không publish | `thanos-sidecar:10901` gRPC | Mount `prom-data` để đọc blocks và ghi shipper metadata |
| Store Gateway | Không publish | `thanos-store:10901` gRPC | `store-cache` |
| Compactor | Không publish | HTTP diagnostics trong network | `compact-data` |

**Mỗi service có một vai trò**. Đặc biệt, MinIO object store không phải là `--storage.tsdb.path` và không chứa các live WAL/head files theo đường Sidecar upload.

## 25. Python exporter tạo Counter và Gauge ổn định

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()


def exposition():
    seconds = max(0, int(monotonic() - START))
    total_get = 7 * seconds
    total_post = 2 * seconds
    lines = [
        "# HELP demo_longterm_requests_total Synthetic completed requests.",
        "# TYPE demo_longterm_requests_total counter",
        (
            'demo_longterm_requests_total{service="checkout",method="GET"} '
            + str(total_get)
        ),
        (
            'demo_longterm_requests_total{service="checkout",method="POST"} '
            + str(total_post)
        ),
        "# HELP demo_longterm_queue_depth Synthetic queue depth.",
        "# TYPE demo_longterm_queue_depth gauge",
        'demo_longterm_queue_depth{service="checkout"} 5',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        payload = exposition()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Metric names và labels là **demo data**, không dùng user IDs/raw URLs, cardinality thấp. Counter tăng theo uptime process nên khi restart sẽ reset; `rate` của Prometheus có xử lý resets theo series, miễn đủ raw samples.

### Kiểm tra ngữ nghĩa

- `demo_longterm_requests_total` là **Counter**, không trực tiếp sum instant raw values giữa replicas để đo QPS.
- `demo_longterm_queue_depth` là **Gauge**, có giá trị 5, không áp `rate` như Counter.
- Khi Prometheus scrape thêm labels `job="demo-exporter"`, `instance="demo-exporter:8000"`, các series vẫn là cùng data model.
- External labels của Prometheus (ví dụ `cluster`, `replica`) được dùng cho Thanos StoreAPI/block identity, không tự xuất hiện trên local raw scrape TSDB.

## 26. Cấu hình Prometheus: TSDB local và external labels

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s
  external_labels:
    cluster: course-lab
    replica: prometheus-a

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-exporter
    scrape_interval: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-exporter:8000"]
```

### Tại sao phải có `external_labels`?

Sidecar sử dụng external labels để **định danh nguồn/owner của TSDB blocks** trong object storage và StoreAPI. Không được dùng cùng bộ labels `cluster/replica` cho hai Prometheus khác dữ liệu để “đỡ phải sửa config”; có thể gây block overlaps/collisions hoặc dedup sai.

Trong lab chỉ có **một** Prometheus scraper; label `replica=prometheus-a` minh họa convention, **không có HA thật**. Thanos Query có thể được cấu hình biết tên label replica nhưng khi chỉ có một source thì không có hai series để dedup.

### Vì sao không có remote_write?

Lab này dùng **Thanos Sidecar block shipping** để cho thấy sự khác biệt với remote-write ingestion. Nếu đồng thời bật remote-write cùng samples tới Thanos Receive/Mimir, bạn đã thêm một đường ingest khác; lab sẽ khó xác định nguồn dữ liệu và có thể tạo double counting/overlap. Trong production, kết hợp hai đường chỉ khi có data ownership và dedup policy rõ.

## 27. Cấu hình MinIO bucket cho Thanos

Tạo `config/bucket.yml`:

```yaml
type: S3
config:
  bucket: thanos
  endpoint: minio:9000
  access_key: lab-access-key
  secret_key: lab-secret-key-change-before-production
  insecure: true
```

Đây là config **S3-compatible MinIO chạy HTTP trong mạng Docker Compose**, không dùng cho Internet, staging chung hoặc production. Trong production:

- Dùng TLS và xác thực phù hợp; `insecure: true` chỉ dành cho lab kín.
- Không đặt secret key thật trong Git; dùng IAM/workload identity/secrets manager nếu có.
- Cấu hình encryption, least-privilege bucket access, audit/versioning/replication.
- Tách buckets/permissions theo environment hoặc tenant khi cần.

### Tại sao `endpoint: minio:9000`?

Các Thanos containers gọi MinIO qua **Docker service DNS**. `127.0.0.1:9000` trong Thanos container là loopback của **chính Thanos container**, không phải MinIO. Host port `9000` được publish chỉ để người học truy cập API/console trong lab.

### Ai được phép tạo/xóa bucket?

Lab dùng tài khoản root MinIO đơn giản để khởi tạo, **không phải mô hình IAM production**. Một job `minio-init` sẽ tạo bucket theo kiểu idempotent. Sidecar/Store/Compactor có quyền trong lab, nhưng production nên phân quyền đọc/ghi/xóa tách biệt theo vai trò và chính sách retention.

## 28. Docker Compose: các thành phần Thanos có vai trò tách biệt

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prom-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --storage.tsdb.min-block-duration=2h
      - --storage.tsdb.max-block-duration=2h
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

  minio:
    image: quay.io/minio/minio:RELEASE.2025-09-06T17-38-46Z
    restart: unless-stopped
    environment:
      MINIO_ROOT_USER: lab-access-key
      MINIO_ROOT_PASSWORD: lab-secret-key-change-before-production
    command: server /data --console-address ":9001"
    ports:
      - "127.0.0.1:9000:9000"
      - "127.0.0.1:9001:9001"
    volumes:
      - minio-data:/data

  minio-init:
    image: minio/mc:latest
    entrypoint: ["/bin/sh", "-c"]
    command: >
      until mc alias set lab http://minio:9000
      lab-access-key lab-secret-key-change-before-production;
      do sleep 2; done;
      mc mb --ignore-existing lab/thanos
    depends_on:
      - minio
    restart: "no"

  thanos-sidecar:
    image: quay.io/thanos/thanos:v0.42.4
    restart: unless-stopped
    volumes:
      - prom-data:/prometheus
      - ./config/bucket.yml:/etc/thanos/bucket.yml:ro
    command:
      - sidecar
      - --tsdb.path=/prometheus
      - --prometheus.url=http://prometheus:9090
      - --objstore.config-file=/etc/thanos/bucket.yml
      - --grpc-address=0.0.0.0:10901
      - --http-address=0.0.0.0:10902
    depends_on:
      prometheus:
        condition: service_started
      minio-init:
        condition: service_completed_successfully

  thanos-store:
    image: quay.io/thanos/thanos:v0.42.4
    restart: unless-stopped
    volumes:
      - ./config/bucket.yml:/etc/thanos/bucket.yml:ro
      - store-cache:/var/thanos/store
    command:
      - store
      - --data-dir=/var/thanos/store
      - --objstore.config-file=/etc/thanos/bucket.yml
      - --grpc-address=0.0.0.0:10901
      - --http-address=0.0.0.0:10902
    depends_on:
      minio-init:
        condition: service_completed_successfully

  thanos-query:
    image: quay.io/thanos/thanos:v0.42.4
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    command:
      - query
      - --http-address=0.0.0.0:9090
      - --grpc-address=0.0.0.0:10901
      - --endpoint=thanos-sidecar:10901
      - --endpoint=thanos-store:10901
      - --query.replica-label=replica
    depends_on:
      - thanos-sidecar
      - thanos-store

  thanos-compact:
    image: quay.io/thanos/thanos:v0.42.4
    profiles: ["historical"]
    restart: unless-stopped
    volumes:
      - ./config/bucket.yml:/etc/thanos/bucket.yml:ro
      - compact-data:/var/thanos/compact
    command:
      - compact
      - --data-dir=/var/thanos/compact
      - --objstore.config-file=/etc/thanos/bucket.yml
      - --http-address=0.0.0.0:10902
      - --wait
      - --wait-interval=5m
    depends_on:
      minio-init:
        condition: service_completed_successfully

volumes:
  prom-data:
  minio-data:
  store-cache:
  compact-data:
```

### Vì sao có `profiles: ["historical"]` cho Compactor?

Compactor không cần thiết để kiểm chứng **recent query qua Sidecar**. Nó là thành phần dài hạn, có thể khởi chạy sau khi người học đã hiểu bucket/blocks. Bằng cách đặt dưới profile, lệnh `docker compose up -d` mặc định **không chạy compactor**; với lab đã có blocks:

```bash
docker compose --profile historical up -d thanos-compact
```

Ở production, cần giám sát compaction/retention liên tục và có ownership đúng; việc bật/tắt Compactor trong lab **không** mô phỏng toàn bộ tính sẵn sàng của production.

### Tại sao Sidecar mount `prom-data` theo kiểu writable?

Sidecar đọc TSDB blocks và có thể ghi **shipper metadata** tại storage path, chẳng hạn trạng thái blocks đã upload. Điều đó **không** có nghĩa chạy hai Prometheus TSDB writers trên một volume: chỉ Prometheus là TSDB writer, Sidecar có nhiệm vụ riêng với metadata shipper. Không tùy ý mount volume chung cho hai Prometheus processes.

### Điều kiện hoàn thành của `minio-init`

Job này chờ MinIO API chấp nhận credentials rồi tạo bucket `thanos`; tùy phiên bản `minio/mc`, cờ `--ignore-existing` cần được xác minh (và pin image digest) để đảm bảo thao tác idempotent. Trong lab, nếu bước init failed, **đừng bỏ qua** hoặc cho rằng Sidecar đã có bucket: xem logs và kiểm tra bucket tồn tại trước khi tiếp tục.

```bash
docker compose logs minio-init
```

### Không suy ra production HA từ Compose

- Một MinIO container với một named volume **không phải S3 production**.
- Một Prometheus + một Sidecar + một Query + một Store Gateway **không phải HA quorum**.
- Compactor profile không chạy mặc định nên bài test mới start không xác nhận long-term retention/compaction.
- Không có TLS/auth trên ports trong Docker network. Host binds chỉ loopback; không dùng cấu hình này trên Internet.
- `depends_on` không kiểm tra mọi service readiness hoặc data correctness. Pipeline phải được kiểm tra bằng API/logs/samples sau startup.

## 29. Validate và khởi động lab theo từng lớp

Trong `prometheus-thanos-longterm-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

Nếu muốn kiểm tra Thanos flags chính xác của image:

```bash
docker compose run --rm --no-deps \
  --entrypoint=/bin/thanos thanos-query \
  query --help
```

**Đường dẫn binary `/bin/thanos` có thể phụ thuộc image/build**, nên nếu lệnh trả lỗi “file not found”, thay bằng `--entrypoint=thanos` hoặc đọc tài liệu của image. Lệnh này **chỉ kiểm tra CLI**, không thay cho runtime test. Không sao chép flags từ một Thanos release sang release khác mà không kiểm tra.

### Khởi động các dịch vụ cơ bản

```bash
docker compose up -d
docker compose ps
```

Sau đó xem logs khi cần:

```bash
docker compose logs --tail=80 prometheus
docker compose logs --tail=80 thanos-sidecar
docker compose logs --tail=80 thanos-store
docker compose logs --tail=80 thanos-query
docker compose logs --tail=80 minio-init
```

### Readiness và health

```bash
curl -fsS 'http://127.0.0.1:9091/-/ready'
curl -fsS 'http://127.0.0.1:9090/-/ready'
```

Prometheus `/-/ready` cho biết local server ready; Thanos Query `/-/ready` cho biết querier sẵn sàng theo tiêu chí của nó. **Không** có endpoint nào tự chứng nhận bucket đã chứa blocks lịch sử. Cần xem Store Gateway, Sidecar shipper metrics, object-store contents và truy vấn thời gian thực.

### MinIO Console

Mở `http://127.0.0.1:9001` bằng browser trên host, dùng **credentials lab** từ `compose.yaml`. Xem bucket `thanos` đã tồn tại. Bucket trống ngay sau startup là **bình thường**.

Nếu MinIO/Sidecar lỗi xác thực, kiểm tra `bucket.yml` có đúng bucket name/endpoint/credentials và `minio-init` đã chạy thành công; không tắt mọi kiểm tra TLS trong production.

## 30. Thí nghiệm 1: local Prometheus có data, Querier đọc ngay qua Sidecar

### Kiểm tra SOURCE local TSDB

```bash
curl -fsSG \
  --data-urlencode 'query=demo_longterm_queue_depth{job="demo-exporter"}' \
  'http://127.0.0.1:9091/api/v1/query'
```

Kỳ vọng Gauge value **5**, nhãn `job="demo-exporter"`, `instance="demo-exporter:8000"` và `service="checkout"`.

Query Counter rate:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by(method)(rate(demo_longterm_requests_total[1m]))' \
  'http://127.0.0.1:9091/api/v1/query'
```

Sau khi đủ raw samples, expected GET ≈7 requests/s, POST ≈2 requests/s.

### Kiểm tra Thanos Query API

```bash
curl -fsSG \
  --data-urlencode 'query=demo_longterm_queue_depth{cluster="course-lab"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng value **5** qua Thanos Querier, có thể có external labels `cluster="course-lab"`; nhãn `replica` bị ẩn khỏi query result nếu dedup theo `--query.replica-label=replica` đang bật. Source local query có thể **không có `cluster`** vì external labels chỉ được thêm trong integration/StoreAPI.

Query Counter rate trên Thanos:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by(method)(rate(demo_longterm_requests_total{cluster="course-lab"}[1m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

Nếu kết quả rỗng ngay sau startup, kiểm tra Prometheus scrape target, Sidecar healthy, Querier endpoints; không đòi có 2h blocks trước khi recent data có thể query được.

### Giải thích bằng sơ đồ

```text
demo-exporter → Prometheus head/WAL → Sidecar StoreAPI → Querier
                                              ↑
                                không cần block trong MinIO
```

**Thành công ở bước này không chứng minh dữ liệu lịch sử đã upload.** Nó chỉ chứng minh Querier giao tiếp được với nguồn recent data qua Sidecar.

### Nhãn `replica` và một nguồn duy nhất

Trong lab chỉ có một Prometheus. Bật `--query.replica-label=replica` không thực sự thử dedup hai bản sao. Muốn kiểm thử HA dedup cần **hai Prometheus scrape tương đương** với external labels giống nhau trừ `replica`, hai Sidecar StoreAPIs và query cả `dedup=true/false` theo policy. Không tạo thêm source bí mật bằng cách nhân đôi samples trong một exporter.

## 31. Thí nghiệm 2: phân biệt recent Sidecar và historical Store Gateway

### A. Ngay sau startup: bucket trống không phải lỗi

Kiểm tra `minio-init` và bucket `thanos` trên MinIO Console. Khi Prometheus chỉ chạy vài phút, thường **chưa có completed TSDB block** đủ điều kiện ship; vì vậy bucket trống là bình thường.

### B. Quan sát Sidecar, Store Gateway và Query

```bash
docker compose logs --tail=80 thanos-sidecar
docker compose logs --tail=80 thanos-store
docker compose logs --tail=80 thanos-query
```

Trong Thanos Query UI, kiểm tra **Stores**/StoreAPI endpoint statuses (đường dẫn UI phụ thuộc release). Sidecar healthy, Store Gateway healthy nhưng chưa có historical blocks chỉ nghĩa là **read path tồn tại nhưng bucket chưa có blocks**.

Xem `/metrics` của Sidecar/Store Gateway để tìm metrics shipper upload, block metadata sync và StoreAPI reads. Xác minh **metric names/labels trên version đang chạy**, không tự đoán một metric trong alert production.

### C. Khi completed blocks được ship

Sau khi Prometheus vận hành đủ để có block với `min/max block-duration=2h`:

1. Prometheus tạo completed/uncompacted TSDB block trong `prom-data`.
2. Sidecar nhận block đủ điều kiện, upload các objects và metadata sang bucket `thanos`.
3. MinIO Console hiển thị block objects/metadata.
4. Store Gateway cập nhật block metadata và có thể phục vụ historical samples qua StoreAPI.
5. Querier có thể truy vấn data đã ship khi Source local retention sau đó không còn giữ khoảng đó.

**Không copy thủ công một thư mục WAL/head đang được ghi sang bucket** và mong đó là TSDB block hợp lệ. Sidecar và Compactor phụ thuộc block metadata/index/chunks và lifecycle chuẩn.

### D. Kiểm chứng nguồn historical

Chọn query range **nằm trong block đã upload** và xem Store Gateway request metrics/logs. Nếu Prometheus local vẫn còn cùng khoảng data, Sidecar cũng có thể trả data; **chỉ thấy Querier trả vector không đủ chứng minh Store Gateway đã được dùng**.

Trong lab cô lập và **sau khi có blocks hợp lệ**, có thể tạm loại Sidecar khỏi Query endpoints rồi query range lịch sử qua Store Gateway. Không áp dụng cách thử này cho production hay bucket đang trống.

### E. Bản đồ storage

| Thành phần | Dữ liệu/role | Khi thành phần down |
| --- | --- | --- |
| Prometheus `prom-data` | Head/WAL/local blocks | Durability theo TSDB/PVC |
| Sidecar | StoreAPI recent và shipper metadata | Query recent qua Sidecar mất, upload trễ |
| MinIO `minio-data` | Historical block objects | Historical query/ship phụ thuộc bucket |
| Store Gateway `store-cache` | Index/cache metadata | Restart có thể refill cache, query chậm |
| Query | Stateless PromQL fan-out | Một Query duy nhất down gây API outage |
| Compactor `compact-data` | Scratch/compaction state | Compaction/retention trễ |

## 32. Thí nghiệm 3: downsampling và retention không diễn ra tức thì

### Query range đúng thời gian dữ liệu có thật

```bash
curl -fsSG \
  --data-urlencode 'query=sum by(service)(rate(demo_longterm_requests_total{cluster="course-lab"}[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Các mốc thời gian trên **chỉ minh họa cú pháp**; hãy thay bằng thời điểm đã thực sự chạy lab. `query_range` trả các **evaluation points** của PromQL theo `step`, không phải mẫu mới được ingest cho từng point.

### `max_source_resolution`

Thanos Query hỗ trợ `max_source_resolution` (ví dụ `0` chỉ raw, `5m`, `1h` hoặc `auto` theo release). Khi chưa có downsampled blocks, đặt `5m` trong phút đầu **không chứng minh** đã test downsampling.

### Downsampling có thể tăng storage footprint

Thanos downsampling chủ yếu giảm chi phí **đọc/query range dài**. Nếu giữ đồng thời raw, 5m và 1h resolution blocks, tổng object-store bytes có thể **tăng**; chỉ tiết kiệm storage khi policy retention xóa raw resolution cũ và chấp nhận mất khả năng zoom chi tiết. Thanos docs mô tả raw blocks đủ cũ (khoảng 40 giờ) mới có thể chuyển thành 5m; 5m đủ cũ (khoảng 10 ngày) mới tạo 1h, theo version.

### Thanos Compactor retention

```text
--retention.resolution-raw
--retention.resolution-5m
--retention.resolution-1h
```

Không đặt hoặc đặt zero có thể có nghĩa **giữ dữ liệu mãi**, không phải auto-delete sau 15 ngày Prometheus local. Mọi policy có xóa historical blocks phải được thử trên bucket riêng có backup/versioning, không thay trực tiếp production trong một bài thực hành.

## 33. Thí nghiệm 4: lỗi Sidecar, Store Gateway và MinIO

**Chỉ trên lab riêng, không thử dừng components production.** Ghi lại query result, target/store status và logs trước/sau mỗi lỗi.

### A. Sidecar down

```bash
docker compose stop thanos-sidecar
```

Prometheus vẫn có thể scrape exporter và query **local :9091** nếu TSDB/source khỏe. Nhưng Querier mất StoreAPI phục vụ recent samples. Nếu bucket chưa có block, Thanos Query có thể trả partial/error/rỗng tùy query policy; đừng gọi đây là exporter down.

```bash
docker compose start thanos-sidecar
```

Sau phục hồi, xác minh StoreAPI endpoint ở Querier và query raw Gauge.

### B. Store Gateway down

```bash
docker compose stop thanos-store
```

Khi chưa có historical blocks, recent Query qua Sidecar có thể không đổi. Khi historical blocks chỉ còn ở bucket, Querier có thể mất nguồn đọc lịch sử. Cần quan sát **partial-response warnings/errors**, không chỉ HTTP status.

```bash
docker compose start thanos-store
```

### C. MinIO down

```bash
docker compose stop minio
```

Sidecar có thể không upload blocks; Store Gateway không fetch đầy đủ historical data ngoài cache. Recent Query qua Sidecar có thể vẫn hoạt động nhưng **không chứng minh durability của historical data**. Khôi phục:

```bash
docker compose start minio
```

Kiểm tra bucket readiness, shipper retries, Store Gateway metadata sync, data gaps và object-store errors. Nếu outage vượt source local retention, một số blocks chưa ship có thể đã bị xóa; không mặc định mọi historical sample tự phục hồi.

### D. Những điều lab không chứng minh

- Không có HA scrapers/receivers hoặc Kafka/object-store replication.
- Không chứng minh khả năng chịu lỗi AZ/region.
- Không chứng minh compaction đang chạy nếu profile `historical` chưa bật.
- Không chứng minh RPO bằng 0, durability exactly-once hoặc Query API hoàn toàn tương thích mọi feature PromQL.
- Không được xóa TSDB/WAL/bucket để “làm lại” trong production.

## 34. Thí nghiệm 5: HA query dedup cần hai logical replicas thật

Lab mặc định có **một Prometheus source**. Để thử HA, phải mở rộng thành:

```text
                ┌─ Prometheus A + Sidecar A (cluster=lab, replica=a) ─┐
Exporter -------┤                                                     ├─ Thanos Query
                └─ Prometheus B + Sidecar B (cluster=lab, replica=b) ─┘
```

### Điều kiện kiểm thử

1. A/B scrape **cùng logical target set**, cùng label contract và đủ metric coverage.
2. External label `cluster` giống nhau, còn `replica` có giá trị **khác nhau, ổn định**.
3. Query cấu hình `--query.replica-label=replica` và nhận cả hai Sidecar StoreAPIs.
4. So sánh Query API `dedup=true`/`dedup=false` theo version/API.
5. Tắt một replica trong lab rồi kiểm tra logical series không mất liên tục ngoài khoảng tolerable theo semantics.
6. Kiểm tra min/max labels và chunk overlaps trong object storage nếu hai replicas cùng ship blocks.

### Khi dedup không đúng

Một target thật có **9 requests/s**, hai Prometheus replicas scrape cùng data. Nếu Query thấy hai series ~9/s và dashboard cộng trực tiếp, throughput thành **~18/s**, là double counting.

Thanos query-time dedup giúp hợp nhất **logical HA replicas** theo nhãn `replica`, nhưng không đồng nghĩa thuật toán chọn mọi sample giống hệt source. Các thuật toán dedup như `penalty`/`chain` có hành vi khác nhau theo version/source topology; cần kiểm thử failover, gaps và counter reset detection.

**Không dùng `replica` để trộn North/South khác workloads**. Một label `cluster/region` độc lập phải giữ chúng thành những logical sources riêng; nếu không, dedup sẽ xóa dữ liệu thật.

### Dedupe ở Mimir thì khác

Mimir HA tracker có thể loại bỏ redundant writes **tại Distributor** theo HA conventions, do đó ảnh hưởng ingest/storage volume. Thanos Query dedup thường diễn ra **lúc query**, còn object store có thể vẫn lưu blocks từ cả replicas. Không giả định hai đường có cùng storage cost hay failure trade-offs.

## 35. Kế hoạch migration từ Prometheus local sang backend dài hạn

### Phase 1 — Inventory và yêu cầu

- Liệt kê `scrape_configs`, active series, scrape interval, ingest samples/s, TSDB size, retention, recording/alerting rules.
- Xác định SLO: remote ingest acceptance, freshness, query latency/error rate, history retention, RPO/RTO.
- Chuẩn hóa `cluster`, `replica`, `environment`, `tenant` và identity of time series.
- Đánh giá native histogram/exemplar/OOO sample/UTF-8 metric support và PromQL compatibility.
- Kiểm tra networking, IAM, TLS, reverse proxy, object-store replication và storage budget.

### Phase 2 — Chọn ingestion path

**Thanos Sidecar:** giữ Prometheus server/scrape và query local; thêm Sidecar + object store + Store Gateway/Querier; cần PVC, correct external labels và min/max block duration.

**Thanos Receive, Mimir, VictoriaMetrics:** dùng remote_write từ Prometheus/Agent; cần receiver ingress limits, WAL retry, HA dedup/replication, tenant policy và compatible Query API.

Không bật cả Sidecar upload lẫn remote-write cùng stream vào hai nguồn Thanos Query không có ownership/dedup contract; có thể tạo duplicate/overlap.

### Phase 3 — Canary và so số liệu

1. Chọn subset targets/tenant nhỏ, không chuyển mọi cluster trong một lần.
2. Kiểm tra raw sample parity, expected labelsets và Counter reset semantics.
3. Kiểm tra new data trên backend; sau đó kiểm tra historical blocks/query **ngoài local retention**.
4. So `rate`, error ratio, histogram p95/mean giữa Prometheus và backend.
5. Kiểm thử loss of query node, Sidecar/receiver, object store **trong staging**.
6. Xác minh data-quality alerts, partial response handling, rule ownership.
7. Đo object-store bytes/requests, query memory, p95 latency, concurrency và cost.

### Phase 4 — Grafana và rule cutover

Đổi Grafana datasource sang **Thanos Query / Mimir Query API** khi backend có đủ series/time coverage và labels tương thích. Một dashboard 15 phút gần đây hoạt động không chứng minh historical blocks đã sẵn sàng. Rules local không tự được chuyển sang Thanos Ruler/Mimir Ruler; cần kiểm thử dependencies, absent data, `for` và Alertmanager routing.

### Phase 5 — Rollback và data lịch sử

Không xóa local Prometheus TSDB ngay khi cutover. Remote_write **không tự backfill toàn bộ blocks trước khi bật**. Sidecar block shipping cũng cần kiểm tra lịch sử trước khi triển khai uploader và cách migrate blocks đã compact. Dùng quy trình official backfill/import/backup với proof of correctness, tránh tự copy WAL/head live sang bucket.

### Mimir classic → ingest storage architecture

Mimir 3.x có migration workflow riêng, có thể chạy hai clusters song song và **duplicate writes tạm thời**. Điều đó tăng chi phí ingest/storage trong giai đoạn migration, và cutover cần chứng minh Kafka durability, rule evaluation, freshness/query parity. Không bật `ingest-storage.enabled=true` trên cluster classic rồi giả định dữ liệu tự chuyển sang kiến trúc mới.

## 36. Một kịch bản triển khai Mimir: từ Remote Write đến Query API

Bài lab chính đã minh họa **Thanos Sidecar block shipping**. Với **Mimir**, đường chính thường bắt đầu từ **Prometheus remote_write**. Bạn có thể thiết kế proof-of-concept riêng với deployment Mimir monolithic hoặc microservices, nhưng không nên lấy Compose Thanos rồi đổi tên thành Mimir.

### Bước 1 — Prometheus sender cấu hình remote write

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-north
    replica: prometheus-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8080"]

remote_write:
  - name: mimir-central
    url: https://mimir-gateway.example.invalid/api/v1/push
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /run/secrets/mimir-remote-write-token
```

Đây là **fragment minh họa, không có receiver chạy sẵn**. Gateway phải thật sự expose write endpoint và ánh xạ credentials sang tenant đúng policy. `example.invalid` là placeholder.

### Bước 2 — Tenant và auth

Một Mimir installation đa tenant thường dùng `X-Scope-OrgID` để định danh tenant nội bộ sau auth proxy. Không cho clients chưa xác thực tùy ý tự chọn tenant bằng header mà không có RBAC/permission checks. Trong mô hình single-tenant/dev có thể dùng config khác theo version; không suy từ việc public demo dùng no-auth mà triển khai Internet-facing.

### Bước 3 — Chọn kiến trúc Mimir thật

**Mimir 3.x Ingest Storage**:
- Distributor nhận HTTP remote-write.
- Kafka-compatible log nhận writes, bảo đảm persistence/replication theo cấu hình.
- Read-path ingesters consume từ Kafka.
- Store gateways phục vụ historical object-store blocks.
- Query frontend/querier xử lý PromQL; ruler/Alertmanager được triển khai khi cần.

**Mimir Classic**:
- Distributor route writes vào ingesters qua ring/quorum.
- Ingesters giữ WAL/head và upload blocks.
- Query frontend/querier đọc recent data từ ingesters và historical blocks từ store gateways.

Hai paths không có **cùng ý nghĩa của một HTTP 2xx write ACK**. Cần đọc tài liệu đúng architecture/version để xác định durability, retry và freshness SLO.

### Bước 4 — Monitoring và ngưỡng chấp nhận

| Điểm quan sát | Câu hỏi |
| --- | --- |
| Sender `remote_write` queue | Có pending/retries/failures không? |
| Distributor | Requests rejected 4xx/429/5xx? Tenant đúng? |
| Kafka hoặc ingester ring | Write ACK đạt durability/quorum? |
| Ingester | Recent data queryable? Có consume lag/WAL pressure? |
| Store Gateway | Historical blocks được discover? Query path còn đủ? |
| Object store | Uploaded blocks, API errors, capacity và retention? |
| Query Frontend/Querier | Query duration/partial/errors, concurrency/queue? |
| Ruler/Alertmanager | Evaluation thành công? Alerts routed đúng? |

### Bước 5 — Kiểm chứng số liệu

Trên Query API **được gateway công bố**, so các biểu thức:

```promql
count by (cluster, job) (
  up{job="checkout"}
)
```

```promql
sum by (cluster) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Sau đó kiểm tra historical time ranges thực sự đã nằm trong object-storage blocks, data completeness per cluster và HA dedup. Truy vấn `/api/v1/query` ở Mimir/backend **khác** với gửi data vào `/api/v1/push`; không dùng một URL cho cả hai.

### Khi nào không nên dùng lab Mimir monolithic làm thiết kế production?

Một binary Mimir monolithic giúp học protocol và config nhưng không có **nhiều distributor/querier/ingester replicas, Kafka cluster, object-store multi-AZ, tenant gateway và backup**. Đừng gọi nó là production HA chỉ vì nó hỗ trợ PromQL và remote write.

## 37. Runbook: lỗi ingest, object-store và query ở backend dài hạn

| Triệu chứng | Miền lỗi nghi ngờ | Xác minh trước |
| --- | --- | --- |
| Prometheus target DOWN | Exporter/scrape/network | `up` local, scrape URL/errors |
| Local Prometheus có data, Mimir remote rỗng | Remote-write queue/receiver/auth | Pending/retried/failed, HTTP status |
| Remote write 401/403 | Credentials, tenant gateway | Auth proxy, secret mounts, RBAC |
| Remote write 429 | Ingest quota/rate limit | Per-tenant limits và saturation |
| Remote write 400 | Invalid label/timestamp/duplicate | Receiver logs và sample contract |
| Remote write 413 | Body/batch size limit | Proxy, max samples per send |
| Remote write 5xx/timeout | Receiver/Kafka/network/ingester | Endpoint health, retry/backoff |
| Pending remote-write tăng | Remote down/slow | WAL retention, send concurrency, backend capacity |
| Sender WAL đã truncate khi receiver outage | Unsent sample loss risk | Timestamps/range gaps, recovery policy |
| Thanos Query thấy recent nhưng MinIO trống | Sidecar đang phục vụ recent; block chưa tạo | Local block age, shipper metrics |
| Bucket có blocks nhưng Store Gateway rỗng | Bucket config/access/sync/index | Bucket name, endpoint, access policy |
| Sidecar upload fail | Credentials, object store, block lifecycle | Shipper logs, min/max block flags, disk |
| Query 404 | Sai Query URL/path hoặc không đúng service | Query API versus StoreAPI/proxy |
| Query trả partial mà HTTP thành công | Một/một số StoreAPI endpoints lỗi | Warnings và partial-response policy |
| Query tăng từ 2s lên 60s | Store Gateway cache/cold starts | Query stats, bucket API, indexes |
| Querier OOM trên histogram query | Broad matchers/cardinality | Chunk/series limits, schema, cache |
| Queries chỉ thấy một cluster | External labels/query filter/dedup | `cluster`/`replica` final labels |
| Throughput bị đếm đôi | HA replicas không dedup | Thanos replica label/Mimir HA tracker |
| Trong Query thiếu `replica` | Thanos Query dedup đang bật | Expected, không mặc định data loss |
| Historical retention không xóa | Compactor không chạy/retention zero | Compactor health + resolution flags |
| Historical data biến mất sớm | Object-store lifecycle hoặc retention sai | Bucket versioning, delete marks, configs |
| Compactor báo block overlap | Shipper duplicate/metadata conflict | External labels, source block flags |
| Mimir Kafka healthy nhưng Query stale | Ingester consume lag | Partition ownership/offsets/read consistency |
| Mimir query healthy nhưng writes bị reject | Distributor/tenant/quota | Ingest path độc lập read path |
| Grafana hoạt động, critical alerts mất | Ruler evaluation/Alertmanager routing | Rules API, evaluation failures, delivery |
| Native histograms query khác Prometheus | Protocol/feature compatibility | Sender/receiver schema và versions |
| Query quá chậm với 1 năm dữ liệu | Object-store scans/resolution/cache | Query frontend, downsampling, step |

### Bước 1 — Xác nhận đường dữ liệu đang dùng

Trước khi chỉnh config, vẽ đường đúng:

```text
Thanos Sidecar: scrape -> Prom TSDB blocks -> Sidecar -> bucket -> Store -> Query
Thanos Receive: scrape -> remote_write WAL -> Receive -> bucket -> Store -> Query
Mimir classic: scrape -> remote_write -> Distributor -> Ingester -> bucket -> Query
Mimir ingest storage: scrape -> remote_write -> Distributor -> Kafka -> Ingester -> bucket -> Query
```

Mỗi đường có **điểm ACK/durability khác**. Không yêu cầu “kiểm tra Sidecar shipper” trên cluster chỉ sử dụng Mimir.

### Bước 2 — Xác minh source series/labels

Ở Prometheus source, query raw metrics và kiểm tra `job/instance`. Khi gửi ra ngoài, xác minh external labels và tenant mapping. Nếu `metric_relabel_configs` đã drop sample, không có sample để remote-write hoặc ship (trừ những recorded metrics độc lập).

### Bước 3 — Kiểm tra ingest or ship

Remote write:
```promql
prometheus_remote_storage_samples_pending
```

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_failed_total[5m])
```

Tên metric có thể thay đổi theo version; kiểm tra raw self metrics trước khi ghi production alerts. Pending/retry không tự bằng data loss, nhưng outage kéo dài có nguy cơ vượt WAL recovery.

Sidecar:
- Kiểm tra Prometheus TSDB min/max block duration và volume.
- Xem Sidecar shipper logs/metrics và object-store access.
- Xem completed block directories và bucket objects qua giao diện chính thức.
- Không tự sửa `meta.json`, upload dở dang hoặc xóa WAL của source.

### Bước 4 — Kiểm tra historical path

Store Gateway có discover blocks và read requests không? Object-store bucket quyền đọc/metadata/index có đúng không? Compactor đang xử lý trong cùng bucket/compaction group, có delete marks hoặc retention policy tác động không?

### Bước 5 — Kiểm tra query/dedup/partial

Trên backend Query API chạy:

```promql
demo_longterm_queue_depth{cluster="course-lab"}
```

So `dedup=true/false` khi thật sự có HA replicas. Đọc warnings/partial policy và xác định missing cluster. Nếu Grafana dùng cached results, kiểm tra freshness/TTL và query parameters.

### Bước 6 — Kiểm tra alerting và data completeness

Ruler có evaluate đúng ở nơi có data? Query/Store outages có làm alert condition biến mất không? Có data-quality alerts cho missing clusters/stale samples không? Nếu chỉ một vùng còn data, không hiển thị global error rate như kết quả đầy đủ.

### Bước 7 — Theo dõi hồi phục

Sau khi sửa:
- Backlog sender drain và latest timestamps tiến lên.
- Backend nhận đúng metric families/labels/tenant.
- Recent Query API và historical Query API đều hoạt động.
- Store Gateway/Compactor không phát sinh errors.
- HA dedup không đếm đôi/collision.
- Grafana/rules giữ đúng semantics.
- Ghi rõ **đã mất samples hay chỉ trễ**, cùng thời gian/cluster bị ảnh hưởng.

### Bước 8 — Regression tests

Thêm test tương ứng cho việc đổi external labels, thêm cluster, thay retention, upgrade Prometheus/Thanos/Mimir, đổi Kafka partitioning, bucket IAM policy và histogram formats. Đặc biệt, kiểm tra khi một component biến mất, query **không âm thầm báo số liệu toàn cục “đẹp” hơn** do partial input.

## 38. Bài tập thực hành và đáp án

### Bài 1 — Long-term storage khác local TSDB thế nào?

Một Prometheus giữ 15 ngày local disk. Có thể coi nó đã có durable long-term storage multi-region chưa?

**Đáp án:** **chưa**. Local TSDB có retention 15 ngày, chịu failure domain của node/disk. Long-term/multi-region cần backend/object-store durability, query layer, HA/backup/retention và vận hành rõ ràng.

### Bài 2 — Sidecar upload khi nào?

Exporter vừa được scrape cách đây 10 giây, liệu Sidecar đã upload sample đó vào MinIO dưới dạng historical block chưa?

**Đáp án:** **không mặc định**. Sidecar upload **completed Prometheus TSDB blocks** sau khi chúng được tạo, thường trong chu kỳ khoảng 2 giờ, không từng sample ngay sau scrape.

### Bài 3 — Querier đọc recent data từ đâu?

Trong 10 phút đầu khi bucket trống, Thanos Query vẫn thấy `demo_longterm_queue_depth`. Vì sao?

**Đáp án:** Querier nhận recent samples qua **Sidecar StoreAPI**, kết nối đến Prometheus head/local TSDB; chưa chứng minh Store Gateway đã phục vụ data.

### Bài 4 — Store Gateway làm gì?

Store Gateway có phải một Prometheus đang scrape exporters không?

**Đáp án:** **không**. Nó phục vụ historical blocks từ object store qua **Thanos StoreAPI**, sử dụng metadata/index cache. Prometheus/Agent/Receive mới là ingest sources.

### Bài 5 — Compactor làm gì?

Kể ba trách nhiệm của Thanos Compactor.

**Đáp án:** **compact blocks**, tạo **downsampled resolutions** khi được hỗ trợ và thực hiện **retention/deletion** trên object-store data.

### Bài 6 — Compactor và nhiều replicas

Có nên chạy hai Compactors cùng quản lý một bucket/compaction group mà không có coordination?

**Đáp án:** **không**. Cần singleton ownership hoặc cơ chế sharding/locking được chính version hỗ trợ; chạy chồng có thể tạo conflict/data corruption risk.

### Bài 7 — Sidecar data path và remote write

Cùng một sample được chuyển bởi hai cơ chế này ở định dạng giống nhau?

**Đáp án:** **không**. Sidecar ship **TSDB blocks**, còn remote_write gửi time-series samples qua binary protocol/WAL queue tới receiver. Timing và persistence khác nhau.

### Bài 8 — Receive thay Sidecar khi nào?

Một hệ thống có nhiều edge Agents không có full Prometheus TSDB blocks để sidecar upload. Thành phần Thanos nào là lựa chọn ingest hợp lý?

**Đáp án:** **Thanos Receive** qua remote write (hoặc một backend remote-write-compatible khác), với hashring/replication/object-store design phù hợp.

### Bài 9 — External labels

Vì sao hai Prometheus HA replicas cần `cluster` giống nhau nhưng `replica` khác nhau?

**Đáp án:** `cluster` định danh logical workload, `replica` định danh collector instance để query/ingest dedup. Nếu không đủ identity, có thể collision hoặc double count.

### Bài 10 — Dedup có phải ingest replication?

Thanos Query được bật `--query.replica-label=replica`. Điều đó có bảo đảm cả hai replicas được ghi bền vào object store không?

**Đáp án:** **không**. Query-time dedup tác động kết quả truy vấn, không phải replication/durability của ingest/storage.

### Bài 11 — Đếm đôi throughput

Một workload có 100 req/s được hai HA Prometheus replicas scrape. Query không dedup và sum hai replica rates sẽ là bao nhiêu?

**Đáp án:** có thể **200 req/s** dù traffic thật là **100 req/s**. Cần đúng HA contract/dedup hoặc query scope.

### Bài 12 — Dedup có thể trộn hai clusters độc lập?

North và South có traffic khác nhau. Có được đặt cùng `cluster` rồi coi chúng là hai replicas để Thanos Query dedup không?

**Đáp án:** **không**. Đó là hai logical sources khác nhau, phải giữ distinct `cluster/region`. Dedup sai làm mất data thật.

### Bài 13 — Mimir write path classic

Trong Mimir classic, Distributor chuyển writes đến đâu trước ACK?

**Đáp án:** đến **stateful ingesters theo sharding/replication ring**, rồi đợi quorum theo config. ACK **không mặc định đồng nghĩa objects đã upload lên S3**.

### Bài 14 — Mimir 3 ingest storage

Trong kiến trúc Mimir 3.x được ưu tiên, đường ghi kết thúc ở thành phần nào?

**Đáp án:** **Kafka/Kafka-compatible ingest storage** sau Distributor; ACK phụ thuộc Kafka commit durability. Ingesters consume để phục vụ query và tạo blocks.

### Bài 15 — Read-after-write

Vì sao remote-write ACK thành công trên Mimir ingest storage nhưng recent query chưa có sample?

**Đáp án:** Ingesters consume Kafka **bất đồng bộ**; có consume lag. Cần đánh giá query consistency, freshness, và tùy mode có thể sử dụng cơ chế strong read consistency với chi phí latency.

### Bài 16 — Tenant header

`X-Scope-OrgID` từ client có phải authorization bảo mật hoàn chỉnh khi Mimir đa tenant?

**Đáp án:** **không**. Gateway/auth proxy phải xác thực và map tenant hợp lệ; không tin một header client có thể tự giả mạo.

### Bài 17 — VictoriaMetrics có đọc Thanos blocks không?

Backend hỗ trợ Prometheus remote write/Query API có tự đọc Thanos StoreAPI object-store block format không?

**Đáp án:** **không thể suy như vậy**. Phải kiểm tra storage/protocol compatibility; VictoriaMetrics có format/architecture riêng.

### Bài 18 — Query long-range

Vì sao Query Frontend split/cache có thể giúp truy vấn 90 ngày?

**Đáp án:** chia time ranges và tái sử dụng kết quả cache khi hợp lệ, giảm tải Querier/Store Gateway và tăng khả năng phân phối concurrent queries; không sửa input thiếu hoặc label identity sai.

### Bài 19 — Downsampling lưu trữ

Khi Thanos giữ cùng lúc raw, 5m và 1h blocks, có bảo đảm object storage rẻ hơn nhờ downsampling không?

**Đáp án:** **không**. Có thể tốn thêm storage vì giữ nhiều resolutions; lợi ích chủ yếu là query dài nhanh hơn. Giảm storage cần retention policy riêng và chấp nhận mất raw detail cũ.

### Bài 20 — Retention của Compactor

Không cấu hình `--retention.resolution-raw` có thể hiểu rằng Thanos tự xóa raw blocks sau local Prometheus retention 15 ngày không?

**Đáp án:** **không**. Object-store retention độc lập, mặc định không có retention có thể giữ mãi theo docs/version; cần chính sách cụ thể.

### Bài 21 — Tính sample count

Có 2 triệu active series, scrape 30s, giữ 90 ngày. Tổng samples xấp xỉ?

**Đáp án:** `2,000,000×90×86,400/30=518,400,000,000`, khoảng **518,4 tỷ samples**. Chưa phải số bytes có index/replication.

### Bài 22 — Tính ingress rate

Với 2 triệu series và scrape interval 30s, ingestion samples/second xấp xỉ?

**Đáp án:** `2,000,000/30≈66,667 samples/s` trong mô hình đều đặn.

### Bài 23 — Outage backlog

Sender ingest 66.667 samples/s, receiver unavailable 20 phút. Samples phát sinh khoảng bao nhiêu?

**Đáp án:** `66,667×1,200≈80 triệu samples`. Không khẳng định tất cả có thể retry vô hạn; WAL/queue recovery hữu hạn.

### Bài 24 — Partial Query

Thanos Query trả 200 với số liệu chỉ của North khi South StoreAPI down. Có thể kết luận hệ thống giảm traffic không?

**Đáp án:** **không**. Đây có thể là **partial response**. Kiểm tra warnings/store health và expected clusters, không xem partial global sum là full business KPI.

### Bài 25 — Backup vs replication

Object storage đã bật replication giữa vùng. Có cần backup/immutability cho dữ liệu quan trọng không?

**Đáp án:** tùy RPO/compliance, **có thể vẫn cần**. Replication có thể sao chép cả delete/corruption/misconfiguration, không mặc định cung cấp point-in-time restore.

### Bài 26 — Query lag và ingest lag

Một service có Prometheus source `up=1` nhưng data ở backend trễ 10 phút. Cần kiểm tra gì?

**Đáp án:** sender remote-write pending/retries hoặc Sidecar shipper, receiver/Kafka ingest lag, Store Gateway availability, data freshness, series labels và query time range. Chọn đúng ingestion path trước khi chỉnh.

### Bài 27 — Lab Query có Gauge 5

Thanos Query trả Gauge 5 có `cluster="course-lab"` ngay sau 1 phút chạy. Có chứng minh MinIO chứa historical blocks không?

**Đáp án:** **không**; recent Query qua Sidecar có thể đủ. Phải quan sát bucket blocks và historical Store Gateway path riêng.

### Bài 28 — Compactor profile

Với `docker compose up -d` bình thường, `thanos-compact` có chạy trong lab không?

**Đáp án:** **không**, vì service nằm trong profile `historical`. Muốn chạy cần explicit profile/lệnh, sau khi hiểu dữ liệu/bucket ownership.

### Bài 29 — Cần full long-term SLO

Một doanh nghiệp cần metrics giữ 365 ngày, query p95 thấp và không bỏ qua data của bất kỳ cluster nào. Các tiêu chí nào cần kiểm chứng?

**Đáp án:** retention/backup, source labels, ingest durability, query availability, partial-response policy, data freshness, Store Gateway/compactor status, HA dedup, tenant auth, query concurrency/cost, historical completeness ngoài local retention và failure injection theo RPO/RTO.

### Bài 30 — Quyết định kiến trúc

Chỉ có một ứng dụng với vài trăm series và yêu cầu giữ 30 ngày. Có nên bắt buộc triển khai cả Mimir Kafka, Thanos Compactor và nhiều Store Gateways không?

**Đáp án:** **không**. Một Prometheus server với disk/retention/backup phù hợp có thể đáng tin và đơn giản hơn. Kiến trúc phân tán nên giải quyết **yêu cầu rõ ràng**, không phải tạo độ phức tạp chỉ vì sản phẩm phổ biến.

## 39. Checklist thiết kế, triển khai và vận hành backend dài hạn

### A. Yêu cầu và kiến trúc

- [ ] Xác định lý do thật sự cần long-term backend thay vì chỉ tăng local retention.
- [ ] Tách **HA scraping**, **HA ingestion**, **HA querying**, **long-term durability** và **backup/DR**.
- [ ] Đã chọn đúng ingestion path: **Sidecar block shipping** hay **remote_write receiver**.
- [ ] Không tự chạy hai đường ingest cùng logical metric stream nếu không có data ownership/dedup contract.
- [ ] Biết Thanos Sidecar gần nguồn, còn Mimir/Receive là backend receiver với semantics khác.
- [ ] Đã quyết định Query API/Grafana datasource nào là authoritative.
- [ ] Có bản đồ failure domains giữa scraper, WAN, receiver/Kafka, bucket, query, ruler, Alertmanager.
- [ ] Biết backend query compatibility không tự bảo đảm backend lưu **cùng TSDB block format**.
- [ ] Có mục tiêu RPO, RTO, retention và legal deletion phù hợp dữ liệu metrics.
- [ ] Với Mimir 3.x, xác minh rõ **ingest storage hay classic** trước khi triển khai hoặc mô tả ACK.
- [ ] Với VictoriaMetrics hoặc sản phẩm khác, đã test protocol, tenant paths, PromQL/MetricsQL semantics riêng.

### B. Prometheus source và data labels

- [ ] Scrape targets UP và raw samples hợp lệ tại source Prometheus.
- [ ] Metric names/units/Counter/Gauge/Histogram contracts nhất quán theo cluster.
- [ ] `cluster` định danh logical source; `replica` định danh HA scraper, không gộp hai clusters độc lập.
- [ ] `external_labels` đã được xác minh trên output/backend, không suy từ local query.
- [ ] Không dùng labels `user_id,request_id`, raw URL query hoặc values không giới hạn.
- [ ] Đã kiểm tra limits: active series, sample rate, label count/length, histograms/exemplars và OOO samples.
- [ ] Đã kiểm tra native histogram, UTF-8 labels/names và protocol compatibility trên hai đầu.
- [ ] HA replicas có dedup policy thực sự, không chỉ khai báo cùng cluster.
- [ ] Không drop `instance/replica` tùy tiện để tránh double count; phải kiểm tra collision risk.
- [ ] Recording/alerting rule ownership và evaluation intervals được xác định.

### C. Thanos Sidecar và object storage

- [ ] Prometheus local TSDB dùng persistent volume phù hợp failure domain.
- [ ] Sidecar có Prometheus URL và StoreAPI gRPC endpoint reachable.
- [ ] Nếu upload blocks, đã cấu hình `--objstore.config-file` đúng bucket/backend.
- [ ] `--storage.tsdb.min-block-duration` và `max-block-duration` được chọn theo khuyến nghị Thanos cho block shipping.
- [ ] Local retention đủ vượt outage của shipper/object store cho phép block upload backlog.
- [ ] Sidecar có quyền đọc TSDB blocks và ghi shipper metadata cần thiết, nhưng không chạy Prometheus writer thứ hai trên volume.
- [ ] Có metrics/logs cảnh báo block upload delay và object-store errors.
- [ ] Bucket objects/metadata được xác minh có completed blocks hợp lệ.
- [ ] Store Gateway discover blocks và có index/cache/disk budget phù hợp.
- [ ] Compactor owner/compaction group không bị nhiều jobs tranh chấp.
- [ ] Có retention policy riêng cho raw/5m/1h resolutions, không nhầm local TSDB retention.
- [ ] Biết downsampling có thể **tăng bucket bytes**, mục tiêu chính là query dài nhanh hơn.
- [ ] Không tự xóa blocks/delete marks hoặc sửa `meta.json` khi lỗi mà chưa có recovery plan.

### D. Remote write, Receive và Mimir

- [ ] Sender `remote_write` endpoint/path/HTTP protocol được backend xác nhận.
- [ ] Có TLS/auth/tenant mapping và secrets handling an toàn.
- [ ] Nếu dùng Mimir multi-tenant, `X-Scope-OrgID` được xác thực/áp đặt bởi trusted gateway.
- [ ] Theo dõi pending/retried/failed/succeeded remote-write samples và send freshness.
- [ ] Hiểu retry không tự đồng nghĩa loss, nhưng outage quá WAL recovery gây nguy cơ mất unsent samples.
- [ ] Receiver/Distributor quotas, shard capacity, network, storage và HTTP 4xx/5xx được monitor.
- [ ] Mimir classic có RF/quorum/ingester WAL durability phù hợp.
- [ ] Mimir ingest storage có Kafka partitioning/replication/retention và consumer lag monitoring.
- [ ] Biết ingest storage ACK không tự tương đương recent samples đã queryable ngay.
- [ ] Có đường kiểm chứng recent/older data qua ingesters và Store Gateway.
- [ ] Nếu dùng Receive replication/hashring, đã test node failure, tenant assignment và write durability.
- [ ] Migration classic→ingest storage có rollout plan riêng, không đổi mode trực tiếp khi chưa so parity.

### E. Query, alerting và chất lượng dữ liệu

- [ ] Querier/Query Frontend có concurrency, timeout, cache và max series limits phù hợp.
- [ ] Có policy rõ cho **partial responses**; dashboard/alert không âm thầm báo KPI full khi thiếu store.
- [ ] StoreAPI statuses, query warnings, historical availability và query error rate được giám sát.
- [ ] HA dedup tại query/ingest được xác minh bằng hai replica sources thật và query parity.
- [ ] Không nhầm query-time dedup với block/ingest replication hoặc exactly-once delivery.
- [ ] Queries áp dụng `rate` từng Counter trước khi sum; không average regional p95 hoặc percentages sai trọng số.
- [ ] Có data freshness signals và expected inventory cho clusters/tenants/services quan trọng.
- [ ] Missing series không được mặc định chuyển thành zero khi dữ liệu có thể đang thiếu.
- [ ] Ruler/Alertmanager nằm đúng nơi, evaluation failures và missed iterations được monitor.
- [ ] Có drill-down từ global dashboard tới regional/raw source khi cần điều tra.
- [ ] Query long-range ngoài local Prometheus retention đã được test trên historical blocks thật.
- [ ] Downsampled versus raw resolutions được kiểm chứng về ý nghĩa của SLO/quantiles.

### F. Bảo mật, chi phí, dữ liệu lịch sử

- [ ] Không public Prometheus admin/Thanos StoreAPI gRPC/MinIO S3 endpoints không có authentication.
- [ ] TLS/mTLS/gateway auth và IAM least-privilege ở object store/read/write path.
- [ ] Credentials ở secrets manager/workload identity, không commit password/token vào Git.
- [ ] Object-store versioning/replication/backup và bucket lifecycle rules tương thích Compactor retention.
- [ ] Có budget cho object-store bytes, API requests, egress, caches, scratch disks và replication.
- [ ] Không nhầm “bucket có data” với “có point-in-time backup đã thử restore”.
- [ ] Upgrade/compatibility test cho Prometheus TSDB chunk formats và Thanos/Mimir versions.
- [ ] Có capacity planning theo series × scrape interval × retention và headroom cho burst/churn.
- [ ] Có canary rollout, query cutover/rollback plan và lịch sử migration/backfill khi cần.
- [ ] Không thử delete/rewrite bucket hoặc WAL production để xác minh một bài lab.

### G. Lab đạt yêu cầu

- [ ] `docker compose config` và `promtool check config` PASS trên môi trường người học.
- [ ] Demo exporter được Prometheus local scrape UP.
- [ ] Prometheus local Query API có Counter và Gauge.
- [ ] Thanos Query có recent samples qua Sidecar StoreAPI.
- [ ] Bucket `thanos` được tạo đúng và credentials MinIO chỉ dành cho local lab.
- [ ] MinIO chưa có completed block trong phút đầu được hiểu là **bình thường**.
- [ ] Khi block đủ điều kiện ship, đã kiểm tra objects, shipper metrics và Store Gateway metadata.
- [ ] Compactor chỉ chạy khi bật profile `historical` trong lab.
- [ ] Sidecar down và Store Gateway down gây ảnh hưởng **khác nhau** cho recent/historical query.
- [ ] HA dedup không được tuyên bố đã test vì lab mặc định chỉ có một scraper.
- [ ] Mọi host published ports bind loopback, volumes riêng và không xóa dữ liệu thật.
- [ ] Ghi lại các kết quả đo/caveats nếu lab chưa có đủ thời gian sinh historical blocks.

## 40. Tài liệu chính thức, kết thúc lab và nguyên tắc cần nhớ

### Tài liệu Thanos

- **Thanos — Getting Started / Components:** https://thanos.io/tip/thanos/getting-started.md/
- **Thanos — Sidecar:** https://thanos.io/tip/components/sidecar.md/
- **Thanos — Receive:** https://thanos.io/tip/components/receive.md/
- **Thanos — Store Gateway:** https://thanos.io/tip/components/store.md/
- **Thanos — Query (Querier, dedup, partial-response):** https://thanos.io/tip/components/query.md/
- **Thanos — Compactor/retention/downsampling:** https://thanos.io/tip/components/compact.md/
- **Thanos — Query Frontend:** https://thanos.io/tip/components/query-frontend.md/
- **Thanos — Object Storage & Data Format:** https://thanos.io/tip/thanos/storage.md/
- **Thanos — Design and architecture:** https://thanos.io/tip/thanos/design.md/

### Tài liệu Grafana Mimir

- **Grafana Mimir architecture / supported modes:** https://grafana.com/docs/mimir/latest/get-started/about-grafana-mimir-architecture/
- **Mimir ingest storage architecture:** https://grafana.com/docs/mimir/latest/get-started/about-grafana-mimir-architecture/about-ingest-storage-architecture/
- **Mimir classic architecture:** https://grafana.com/docs/mimir/latest/get-started/about-grafana-mimir-architecture/about-classic-architecture/
- **Mimir Distributor:** https://grafana.com/docs/mimir/latest/references/architecture/components/distributor/
- **Mimir Ingester:** https://grafana.com/docs/mimir/latest/references/architecture/components/ingester/
- **Mimir Kafka backend:** https://grafana.com/docs/mimir/latest/configure/configure-kafka-backend/
- **Mimir configuration parameters:** https://grafana.com/docs/mimir/latest/configure/configuration-parameters/
- **Mimir migration classic → ingest storage:** https://grafana.com/docs/mimir/latest/set-up/migrate/migrate-ingest-storage/

### Tài liệu Prometheus và backend tương thích

- **Prometheus storage/TSDB:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus remote write configuration:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus remote write tuning:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus Remote Write 1.0 spec:** https://prometheus.io/docs/specs/prw/remote_write_spec/
- **Prometheus Remote Write 2.0 spec:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **PromQL functions/histograms:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **VictoriaMetrics Prometheus integration:** https://docs.victoriametrics.com/victoriametrics/integrations/prometheus/

### Vì sao cần đọc tài liệu theo version?

Thanos release có thể thay đổi CLI flags, chunk encodings, dedup algorithms và backend compatibility. Mimir từ 3.0 có kiến trúc ingest storage dựa trên Kafka và điều kiện vận hành khác classic. VictoriaMetrics có endpoint/tenant path riêng. Vì thế **không copy một Compose hoặc config snippet từ version cũ vào cluster mới mà không xác minh schema, images, migrations và feature support**.

### Dừng lab nhưng giữ volumes

Trong thư mục `prometheus-thanos-longterm-lab`:

```bash
docker compose down
```

Lệnh dừng/xóa containers/network nhưng mặc định **không xóa named volumes**. Prometheus raw TSDB, MinIO objects và caches có thể còn dữ liệu khi start lại. Muốn học lại từ đầu, dùng một **Compose project/volumes mới** hoặc cleanup **chỉ volumes của lab đã xác minh ownership**; không dùng `docker compose down --volumes` trong production hoặc dự án có dữ liệu chưa được phép xóa.

### Tóm tắt 10 nguyên tắc

1. **Một Prometheus khỏe không đồng nghĩa long-term storage đã HA/durable.**
2. **Thanos Sidecar đọc recent data từ Prometheus và upload completed TSDB blocks**; không upload từng sample ngay lúc scrape.
3. **Thanos Receive/Mimir remote-write** là pipeline ingest khác, có queue/WAL/quorum/Kafka semantics riêng.
4. **Store Gateway đọc historical object-store blocks; Querier thực thi PromQL và có thể dedup logical HA replicas.**
5. **Object-store compaction/retention và local Prometheus retention là hai policies độc lập.**
6. **Mimir 3.x ingest storage dùng Kafka** để tách đường write và read; classic khác về ACK/quorum.
7. **“Prometheus-compatible” không bảo đảm cùng TSDB format, remote-read protocol hoặc mọi edge case PromQL.**
8. **External labels, tenant authentication và HA dedup phải là hợp đồng được kiểm chứng.**
9. **Partial responses có thể cho dashboard còn data nhưng sai ý nghĩa global nếu thiếu một store/cluster.**
10. **Historical completeness, freshness, query correctness và disaster recovery phải được test bằng bằng chứng thực, không chỉ readiness endpoints.**

**Kết luận:** **Thanos, Grafana Mimir và các hệ thống tương thích Prometheus** giúp xây kiến trúc metrics dài hạn/mở rộng vượt phạm vi một TSDB local, nhưng mỗi hệ thống đánh đổi theo một cách. Thanos có đường **Sidecar → object storage → Store Gateway/Querier**, đồng thời cung cấp Receive cho remote-write ingest; Mimir có distributed ingestion, per-tenant limits, query frontend và từ 3.0 ưu tiên Kafka-based ingest storage, trong khi VictoriaMetrics có storage/query architecture riêng. **Lưu trữ dài hạn không tự giải quyết HA scraping, dedup, multi-tenancy, RPO/RTO hoặc data completeness.** Thiết kế đáng tin cậy bắt đầu từ **source labels và metrics semantics**, chọn **một đường ingest authoritative**, đo pending/backlog/upload lag, bảo vệ object storage, giám sát Compactor/Store Gateway/Querier và kiểm thử **recent lẫn historical queries**. Khi một thành phần hoặc vùng biến mất, hệ thống phải **thể hiện rõ dữ liệu không đầy đủ** thay vì biến sự cố observability thành chỉ số vận hành đẹp giả.
