# Thiết kế miền lỗi, dữ liệu bị thiếu và khả năng truy vấn khi một thành phần hỏng

## 1. Tình huống: Grafana vẫn xanh nhưng một vùng dữ liệu đã biến mất

Một tổ chức có các dịch vụ `checkout`, `payment` và `inventory` ở hai availability zones (AZ). Mỗi Prometheus thu thập metrics, ghi WAL/TSDB cục bộ và gửi remote write đến backend lưu trữ dài hạn. Grafana truy vấn backend tập trung để hiển thị request rate, error ratio, p95 latency, còn Alertmanager nhận cảnh báo từ các rule evaluators.

Trong một sự cố:

- Node chứa Prometheus A bị hỏng, nhưng Prometheus B còn chạy.
- Một StoreAPI/Store Gateway không truy cập được, mặc dù một phần lịch sử còn ở backend khác.
- Bảng điều khiển Grafana vẫn trả HTTP 200 với những đường dữ liệu còn lại.
- Một truy vấn `sum(rate(http_requests_total[5m]))` đột ngột giảm, trông như traffic giảm một nửa.
- Người trực vận hành không biết hệ thống thật sự ít request hơn hay **một miền dữ liệu đã biến mất khỏi câu trả lời**.

Đây không đơn thuần là lỗi ở exporter hoặc PromQL. Nó là vấn đề **thiết kế miền lỗi (failure domains)**, **dữ liệu bị thiếu (missing/incomplete data)** và **khả năng truy vấn khi một thành phần hỏng (query availability)**.

Bài học thuộc chương **HA và mở rộng** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nội dung gắn trực tiếp kiến thức scrape, service discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana, cardinality và remote storage.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định các miền lỗi process, node, disk, AZ, region, network, control plane, receiver và object storage.
2. Phân biệt **availability của scrape**, **độ đầy đủ của samples**, **freshness**, **query availability** và **notification delivery**.
3. Thiết kế cặp Prometheus scrape cùng targets, TSDB độc lập, replica labels nhất quán và giám sát ngoài cặp.
4. Hiểu khi nào load balancer, Thanos Query, Mimir hoặc Alertmanager thực sự dự phòng được một thành phần hỏng.
5. Phân biệt **partial response** trả data chưa đủ với **query error** báo không thể đảm bảo completeness.
6. Đọc đúng `up=0`, series vắng mặt, stale series, sample chưa tới remote và backend query lỗi.
7. Dùng PromQL phát hiện missing targets/series, đồng thời tránh biến "No data" thành số 0 giả.
8. Phân tích HA dedup/failover, gaps khi replica switch và nguy cơ double counting.
9. Dự phòng capacity, WAL retention, queue backlog và query concurrency trong tình huống chỉ còn một replica.
10. Xây ma trận sự cố, runbook, bài kiểm thử và tiêu chí nghiệm thu dựa trên RPO/RTO/SLO thực tế.

## 2. Phân biệt năm khái niệm thường bị gọi chung là "Prometheus đang sống"

| Khái niệm | Câu hỏi đúng | Có thể khỏe khi điều còn lại lỗi? |
| --- | --- | --- |
| **Scrape availability** | Có tiến trình còn gửi HTTP scrape đến tất cả targets bắt buộc? | Có; query frontend có thể down |
| **Ingestion durability** | Samples đã scrape có được ghi bền vững local/remote? | Có; Grafana có thể không truy cập được |
| **Completeness** | Tất cả service/shard/replica cần thiết có đóng góp đúng dữ liệu? | Không chắc; query 200 có thể chỉ là partial |
| **Freshness** | Mẫu mới nhất đã đến điểm truy vấn cách hiện tại bao lâu? | Có thể trễ dù lịch sử vẫn đủ |
| **Query availability** | API PromQL có trả response trong SLO? | Có thể trả thiếu series hoặc trả lỗi |
| **Notification availability** | Alert quan trọng được đánh giá và đến người trực? | Có thể lỗi độc lập với PromQL dashboard |

Do đó một kiểm tra kiểu:

~~~text
GET /-/ready -> HTTP 200
~~~

chỉ chứng minh **một endpoint báo sẵn sàng theo semantics riêng**. Nó không thay thế kiểm tra scrape coverage, samples end-to-end, completeness, remote freshness hoặc Alertmanager delivery.

### 2.1. Ví dụ phân biệt missing và latency

~~~text
10:00  Checkout tạo 10.000 requests/phút
10:01  Prometheus A scrape và ghi đủ
10:01  Prometheus B vẫn scrape nhưng remote receiver lỗi
10:02  Remote backend chưa ingest B
10:02  Query qua A thấy dữ liệu, query qua remote có thể chậm hoặc thiếu
10:04  Receiver hồi phục; B gửi bù samples nếu WAL còn
~~~

**Trễ truyền** có thể tạo khoảng trống tạm thời trong remote query; sau catch-up, samples lịch sử xuất hiện lại tại đúng timestamps. **Mất dữ liệu thật** xảy ra nếu samples chưa bao giờ được scrape, WAL/queue không còn replay được hoặc bị drop/permanent failure.

### 2.2. Kết quả đúng quan trọng hơn status code

Một query API có thể:

- Trả `200` với dữ liệu đủ.
- Trả `200` với **một phần dữ liệu** kèm trường `warnings` tùy backend/chính sách.
- Trả lỗi/timeout khi không thể bảo đảm đọc đầy đủ.
- Trả vector rỗng hợp lệ khi metric thật sự không hiện diện.
- Trả dữ liệu **cũ** trong khi ingestion lag.

Không coi "HTTP 200 + JSON hợp lệ" là định nghĩa duy nhất của thành công. Với SLO tính error budget, dữ liệu thiếu có thể nguy hiểm hơn một lỗi truy vấn rõ ràng.

## 3. Sơ đồ kiến trúc: tách write path, read path và alert path

~~~mermaid
flowchart TB
    subgraph AZ1["AZ 1"]
      PA["Prometheus A<br/>Scrape + Local TSDB A"]
      PCA["Sidecar / remote sender A"]
      PA --> PCA
    end
    subgraph AZ2["AZ 2"]
      PB["Prometheus B<br/>Scrape + Local TSDB B"]
      PCB["Sidecar / remote sender B"]
      PB --> PCB
    end
    T["Exporters / Targets chung"] -->|"Scrape độc lập"| PA
    T -->|"Scrape độc lập"| PB
    PCA --> R["Remote receiver / Thanos StoreAPI"]
    PCB --> R
    R --> S["Ingester / Object storage<br/>Long-term TSDB"]
    PA --> AM["Alertmanager HA peers"]
    PB --> AM
    R --> Q["Query API / Frontend<br/>Thanos Query hoặc Mimir"]
    S --> Q
    Q --> G["Grafana / Consumers"]
    O["Giám sát độc lập"] --> PA
    O --> PB
    O --> R
    O --> Q
    O --> AM
~~~

Sơ đồ cố ý đặt các thành phần ở **đường đi logic**, không khẳng định Thanos Sidecar và Mimir remote_write cùng tồn tại trong một deployment. Có thể chọn kiến trúc Thanos hoặc Mimir với ingestion/query paths khác nhau; cần đối chiếu sản phẩm thực tế.

### 3.1. Write path: mục tiêu bảo toàn mẫu

~~~text
Exporter -> Prometheus scrape -> local WAL/TSDB
         -> remote_write / Sidecar
         -> receiver/ingester
         -> blocks/object storage (tùy backend)
~~~

Các thành phần có thể lỗi độc lập:

- Target vẫn khỏe nhưng Prometheus không scrape.
- Prometheus scrape tốt nhưng local disk đầy.
- Local TSDB còn samples nhưng remote write backlog.
- Remote receiver nhận dữ liệu nhưng object storage gặp lỗi.
- Ingest healthy nhưng query frontend không trả được data.

### 3.2. Read path: mục tiêu trả đủ dữ liệu đúng thời gian

~~~text
Grafana/PromQL
    -> Load balancer / query frontend
    -> Query engine / Querier
    -> Recent ingesters và/hoặc StoreAPI/Store Gateway
    -> TSDB chunks/blocks/object storage
~~~

Query chỉ khả dụng khi các dependencies **cần cho khoảng thời gian đang hỏi** có thể cung cấp data. Ví dụ query thời gian gần hiện tại có thể cần ingester/sidecar; query một tuần trước có thể cần object storage + Store Gateway.

### 3.3. Alert path: không đồng nhất với Grafana

~~~text
Rule evaluator(s) -> Alerts -> Alertmanager HA -> Notification receiver
~~~

Một Grafana dashboard không truy vấn được không nhất thiết làm Prometheus local ngừng đánh giá alerts. Ngược lại, query chạy tốt không chứng minh Alertmanager, webhook, email/SMS hoặc paging provider đang sẵn sàng.

Với Agent Mode, **Agent không tự đánh giá alerting/recording rules**; cần rule evaluator ở nơi khác. Đây là một miền lỗi cần tính nếu chọn Agent để thu thập ở edge.

## 4. Vẽ miền lỗi thay vì chỉ đếm số Pod

Một miền lỗi là tập thành phần có thể **cùng hỏng bởi một nguyên nhân**. Hai bản sao không tạo HA đáng kể nếu chúng có cùng miền lỗi chủ chốt.

### 4.1. Thứ bậc miền lỗi

~~~mermaid
flowchart TD
    REG["Region"] --> AZA["AZ A"]
    REG --> AZB["AZ B"]
    AZA --> NA["Node A"]
    AZA --> NX["Node X"]
    AZB --> NB["Node B"]
    AZB --> NY["Node Y"]
    NA --> PA["Prometheus A + PV A"]
    NB --> PB["Prometheus B + PV B"]
    PA --> CL["Shared dependencies:<br/>Kubernetes API, DNS, Network egress,<br/>Credentials, query backend, object storage"]
    PB --> CL
~~~

Chỉ tách Pods sang hai nodes không loại bỏ những shared dependencies ở phía dưới.

| Miền lỗi | Ví dụ nguyên nhân chung | Biện pháp thiết kế |
| --- | --- | --- |
| Process | Bug, OOM, crash, bad flag | Hai tiến trình độc lập; readiness, rollout |
| Node/VM | Kernel panic, disk controller, host networking | Replicas khác node, resource requests/limits |
| Persistent disk/PV | I/O error, volume detach, corruption | TSDB volumes riêng, backups/snapshot |
| AZ/rack | Power/network failure | Replicas khác AZ nếu target reachability phù hợp |
| Region | Regional outage | Multi-region collectors/query/receiver theo RPO |
| Network gateway/egress | NAT, DNS, firewall, proxy down | Đường mạng độc lập hoặc failover |
| Control plane/discovery | Kubernetes API, Consul, file_sd source lỗi | Cache/retry, monitoring target inventory |
| Credential/identity | Token/cert hết hạn ở cả replicas | Stagger rotation, expiry monitoring |
| Software/config | Cùng rule/relabel sai phát ra cả hai | Canary, schema tests, staged rollout |
| Remote receiver | Ingestion quota, 429/503, ingester crash | Replicated backend, capacity, buffering |
| Read frontend | Query gateway/Querier down | Nhiều replicas, LB health/readiness |
| Object storage | Bucket unavailable, permission, consistency | HA/object storage SLO, retry, backup/recovery |
| Alertmanager/paging | Gossip partition, downstream notifier outage | HA peers, external notification checks |

### 4.2. Shared dependency có thể vô hiệu hóa HA

Ví dụ A và B ở hai nodes nhưng:

~~~text
A -> cùng một NAT gateway -> exporters/remote receiver
B -> cùng một NAT gateway -> exporters/remote receiver
~~~

Nếu gateway chết, cả hai có thể ngừng scrape hoặc remote write. Cần xác định **đường lưu lượng thật**: Pod-to-Pod, cross-AZ ingress, service mesh sidecar, NetworkPolicy, DNS resolver, load balancer.

Hai máy không cùng node nhưng **cùng credentials hết hạn** cũng có thể bị từ chối tất cả target hoặc receiver cùng lúc.

### 4.3. "Khác AZ" không đủ nếu targets chỉ reachable từ một AZ

Prometheus B ở AZ2 phải tiếp cận được **đúng tập targets** như A ở AZ1, hoặc cần một cách thu thập/dedup phù hợp vùng. Nếu network policy không cho B scrape target AZ1, B không là bản sao HA của A.

Thiết kế lý tưởng tùy SLO:

- **Cross-AZ replicated scrape:** mỗi replica tiếp cận mọi target.
- **Local per-AZ scrape + replication per AZ:** thích hợp khi network failure cần giới hạn, nhưng phải cẩn thận global query/sharding.
- **Regional independence:** vùng khác có receiver/query riêng khi yêu cầu chịu region outage.

Không có một topology duy nhất tối ưu cho mọi hệ thống; điều quan trọng là **giữ rõ coverage, labels, RPO và failure domains**.

## 5. Định nghĩa SLO khi một thành phần hỏng

### 5.1. RPO, RTO và completeness

- **RPO (Recovery Point Objective):** lượng dữ liệu hoặc khoảng thời gian lịch sử tối đa chấp nhận mất khi phục hồi.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để phục hồi chức năng.
- **Query availability SLO:** tỷ lệ truy vấn cần thiết trả kết quả đúng chính sách trong thời hạn.
- **Freshness SLO:** độ tuổi lớn nhất của dữ liệu mới nhất khi hệ thống vẫn thu thập.
- **Completeness SLO:** tỷ lệ data sources/shards/time ranges bắt buộc có đủ trong kết quả.
- **Notification SLO:** cảnh báo nghiêm trọng phải đến người trực trong thời hạn.

Không đo RPO bằng `up{job="prometheus"}`. Một Prometheus healthy có thể không nhận samples từ vài targets hoặc remote receiver không lưu đủ.

### 5.2. Bảng mục tiêu minh họa

| Nhu cầu | Mục tiêu giả định | Cần đo gì? |
| --- | --- | --- |
| Phát hiện một scraper chết | Trong 60 giây | Monitor độc lập scrape cả replicas |
| Duy trì thu thập khi A chết | B vẫn scrape mỗi 15 giây | Target coverage và `up` của B |
| Query SLI hiện tại | Kết quả đủ trong 10 giây | Query API latency + completeness |
| Dữ liệu mới tới backend | Trễ không quá 2 phút | Last-sent/ingested sample timestamp |
| Dữ liệu thiếu khi failover | Không quá một scrape interval (nếu kiến trúc đáp ứng) | Query raw per replica và dedup |
| Alert production | Page trong 3 phút | End-to-end synthetic alert/pager checks |
| Backend lỗi một store | Query lỗi rõ ràng hoặc partial có cảnh báo | Partial-response policy và warnings |

**Tất cả ngưỡng ở bảng là ví dụ**, không phải defaults hay bảo đảm của Prometheus, Thanos hoặc Mimir. Chọn ngưỡng theo business risk, latency thực và khả năng của hệ thống.

### 5.3. Không được gộp query SLO thành "API 200 rate"

Nếu query trả 200 nhưng bỏ mất 20% instances mà không ai thấy cảnh báo, nó đạt HTTP availability nhưng thất bại **semantic completeness**.

Ngược lại query báo 503 rõ ràng có thể phù hợp chính sách "fail closed" cho báo cáo tài chính hoặc error-budget, vì kết quả thiếu có thể khiến quyết định sai nghiêm trọng. Trong trang dashboard điều tra incident, **partial với cảnh báo rõ** có thể hữu ích hơn màn hình rỗng. Chính sách phải do người sở hữu sử dụng dữ liệu lựa chọn.

## 6. Hai Prometheus cùng scrape: dự phòng bộ thu thập, không dự phòng mọi thứ

### 6.1. Không leader/follower, không chia đôi targets

Một HA pair đúng nghĩa replicated scraping:

~~~text
Exporter a,b,c  --> Prometheus A (TSDB A)
Exporter a,b,c  --> Prometheus B (TSDB B)
~~~

Cả hai scrape **độc lập, đồng thời theo lịch riêng**. Khi A chết, B **không cần lệnh takeover**, vì B đã có chuỗi samples trước đó.

Ngược lại:

~~~text
Exporter a,b --> A
Exporter c,d --> B
~~~

là **sharding**, không phải HA của bốn targets. Muốn HA với hai shards cần hai replicas **cho mỗi shard**.

### 6.2. Một TSDB cho mỗi Prometheus

Cặp replicas tuyệt đối không được chia sẻ writable `--storage.tsdb.path`. Mỗi tiến trình có local WAL, Head, chunks và blocks riêng:

~~~text
prom-a: /var/lib/prometheus -> Disk/PVC A
prom-b: /var/lib/prometheus -> Disk/PVC B
~~~

Cùng chuỗi path trong hai Pods/VM là hợp lệ **nếu backing volumes khác nhau**. Không dùng chung NFS/EFS hoặc RWX shared directory để cho hai processes cùng ghi. TSDB local là single-writer, không phải distributed shared database.

### 6.3. External labels và replica identity

Ví dụ **Thanos**:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-a
    replica: prom-a
~~~

Máy B chỉ đổi `replica: prom-b`, giữ `cluster: production-a`. External labels được gắn khi giao tiếp ra bên ngoài (remote write, federation, Alertmanager), **không tự trở thành labels của mọi sample khi query trực tiếp local TSDB**.

Với **Mimir HA tracker**, nhãn replica mặc định là `__replica__` và cluster mặc định là `cluster`, có thể đổi trên backend. Ví dụ Mimir:

~~~yaml
global:
  external_labels:
    cluster: production-a
    __replica__: prom-b
~~~

Phải đồng bộ tên/giá trị nhãn với backend; không copy đồng thời hai cấu hình mẫu rồi tạo label conflict.

### 6.4. Hai cặp vẫn có thể cùng sai

Dù A/B healthy, nếu cùng một `relabel_configs` drop nhầm namespace hoặc cùng rule dùng sai metric name, cả hai **cùng mất tín hiệu**. Vì thế HA còn cần:

- Cấu hình sinh từ một nguồn có kiểm soát nhưng rollout theo canary.
- Kiểm tra config/rules và target inventory.
- Monitoring `prometheus_config_last_reload_successful` trên cả A/B.
- So target identities, không chỉ so `count(up)`.
- Phát hiện metric families biến mất sau instrumentation release.

### 6.5. Khi một replica down, query tới bản còn lại phải được thiết kế

Một load balancer trước A/B có thể chọn B khi A down, nhưng nó **không ghép lịch sử A/B**. Thanos Query và remote backend có HA dedup phù hợp mới có thể hợp nhất hai nguồn theo replica semantics.

Bản sao local không tự copy các blocks còn thiếu từ B về A sau khi A restart. Khi muốn xem toàn bộ giai đoạn A down, cần query qua B hoặc tầng HA query/remote storage đã giữ dữ liệu B.

## 7. Khi một component hỏng, query đi theo đường nào?

### 7.1. Grafana truy vấn trực tiếp một Prometheus

~~~text
Grafana -> Prometheus A -> local TSDB A
~~~

Ưu điểm: đơn giản, dễ kiểm tra. Nhược điểm: A down thì datasource mất, mặc dù Prometheus B vẫn scrape. Để dùng B cần thay datasource hoặc một HA endpoint/query layer.

### 7.2. Load balancer chọn một trong hai Prometheus

~~~text
Grafana -> Load balancer -> Prometheus A hoặc B
~~~

LB có thể chuyển HTTP queries tới instance còn sống, nhưng:

- Một request chỉ đọc **một TSDB**.
- Nó không ghép samples của A/B để lấp những gaps trong lịch sử.
- Panel có thể hiển thị khác đôi chút khi các HTTP requests tới hai máy có lịch scrape lệch nhau.
- LB cũng cần HA và health checks để không thành điểm lỗi duy nhất.

Đây là dự phòng **endpoint**, không phải phép **HA data merging**.

### 7.3. Thanos Query hợp nhất các StoreAPI

~~~mermaid
flowchart LR
    G["Grafana"] --> Q["Thanos Querier"]
    Q --> SA["Sidecar A / TSDB A"]
    Q --> SB["Sidecar B / TSDB B"]
    Q --> SG["Store Gateway"]
    SG --> OS["Object storage"]
~~~

Thanos Querier gọi các StoreAPI endpoints để lấy samples cần cho PromQL. Khi Sidecar A lỗi, Query có thể dùng Sidecar B nếu B có dữ liệu và query/timeout/replica dedup cho phép.

Khi một Store Gateway lỗi, dữ liệu **lịch sử** nằm trong những blocks cần qua gateway đó có thể không được đọc, dù phần dữ liệu recent qua sidecars vẫn còn. Do đó phải theo dõi cả **availability của StoreAPI** và **completeness theo time range**.

### 7.4. Grafana Mimir có read path khác

~~~mermaid
flowchart LR
    PA["Prometheus replicas"] --> D["Distributors / HA tracker"]
    D --> I["Ingesters / recent samples"]
    I --> OBJ["Object storage blocks"]
    OBJ --> SG["Store Gateways"]
    I --> Q["Querier"]
    SG --> Q
    G["Grafana"] --> F["Query Frontend"]
    F --> QS["Query Scheduler"]
    QS --> Q
    Q --> F
~~~

Vai trò:

- **Distributor/Ingester:** ghi dữ liệu mới và cung cấp recent samples.
- **Store Gateway:** đọc persisted blocks từ object storage.
- **Querier:** lấy recent/historical samples rồi chạy PromQL.
- **Query Frontend/Scheduler:** tiếp nhận, phân chia và điều phối query requests theo deployment.

Lỗi Store Gateway có thể làm query **lịch sử** thất bại trong khi query vài phút gần đây vẫn chạy qua ingester. Nếu ingester/ring gặp lỗi, recent data/query hoặc ingestion có thể bị ảnh hưởng, tùy replication factor và trạng thái backend.

Tài liệu Mimir hiện hành mô tả Querier kiểm tra **những blocks kỳ vọng** đã được fetch đầy đủ từ Store Gateways; sau retries nếu vẫn thiếu block, **truy vấn thất bại** để bảo vệ tính chính xác. Không mặc định Mimir có cùng hành vi partial response với Thanos.

### 7.5. Ma trận read-path

| Thành phần hỏng | Điều có thể vẫn hoạt động | Rủi ro cho query |
| --- | --- | --- |
| Prometheus A | Local B, Sidecar B, remote data | Client chỉ trỏ A có thể fail |
| LB node | A/B vẫn scrape | Query ingress không truy cập được |
| Thanos Querier duy nhất | Sidecars/Store Gateway vẫn khỏe | API query down |
| Thanos Sidecar A | Sidecar B | Có thể dùng data B nếu HA dedup và query policy đúng |
| Thanos Store Gateway | Recent sidecars, stores khác | Historical query thiếu hoặc error |
| Mimir Query Frontend | Ingest/write path có thể khỏe | Query requests thất bại nếu không có frontend HA |
| Mimir Store Gateway shard | Recent query có thể khỏe | Historical consistency check có thể fail |
| Mimir Ingester | Historical blocks có thể còn | Ingest/recent query tùy ring và replication |
| Object storage | Recent samples có thể còn ở ingester/sidecar | Query blocks cũ, compaction và upload lỗi |
| Tenant/auth shared component | Local TSDB còn | Remote query/write có thể lỗi toàn bộ |

Mọi chữ **có thể** đều phụ thuộc routing, replica counts, timeouts, storage state và phiên bản. Không có cơ chế nào bảo đảm mọi query vẫn đúng khi bất kỳ thành phần nào hỏng.

## 8. Partial response và sai lệch kết quả khi thiếu một Store

### 8.1. Một query trả số có thể đang thiếu một vùng

Giả sử expression:

~~~promql
sum(
  rate(http_requests_total{job=~"checkout|payment|inventory"}[5m])
)
~~~

đang lấy dữ liệu từ ba Stores:

~~~text
Store A: checkout -> 1.000 requests/s
Store B: payment  -> timeout
Store C: inventory -> 500 requests/s
~~~

Nếu query bỏ qua Store B, nó có thể trả **1.500 requests/s** mặc dù lưu lượng thật có thể là **2.200 requests/s**. Một biểu đồ traffic tụt mạnh nhưng xanh không đủ chứng minh ứng dụng mất khách hàng; có thể hệ thống observability vừa mất một miền dữ liệu.

### 8.2. Thanos có chính sách partial response

Tài liệu Thanos Query định nghĩa chiến lược:

- **abort:** coi lỗi Stores bắt buộc là lỗi query, không trả một kết quả có khả năng thiếu dữ liệu.
- **warn:** trả phần có thể truy vấn kèm cảnh báo; ưu tiên khả dụng hơn bảo đảm đầy đủ.

API Thanos cũng có các tùy chọn như:

~~~text
partial_response=true
partial_response=false
~~~

và `PartialResponseStrategy` ở StoreAPI/QueryAPI. Tên flags và defaults có thể thay đổi giữa các phiên bản; kiểm tra startup flags/request parameters thật.

Đây là **tradeoff correctness vs availability**, không phải tùy chọn hiển thị giao diện. Với báo cáo error budget, KPI doanh thu hoặc billing, trả error có thể an toàn hơn một con số thiếu mà trông hợp lệ.

### 8.3. Ví dụ phản hồi partial

Một JSON **minh họa, không phải literal warning chuẩn**:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  },
  "warnings": [
    "A StoreAPI timeout occurred; results may be incomplete"
  ]
}
~~~

Trong chế độ cho phép partial, backend có thể trả HTTP 200 kèm `warnings`. Tuy nhiên **không phải mọi warning đều đồng nghĩa thiếu data**; một Store lỗi có thể không chứa series liên quan đến query.

Điều cần làm:

1. Kiểm tra `warnings` và backend status.
2. Xem StoreAPI health, endpoints, time ranges.
3. Tìm đúng Store/shard/region không phản hồi.
4. Không hiển thị kết quả partial như một phép đo SLO hoàn chỉnh.
5. Có đường kiểm tra raw/backup khi số liệu sai lệch đáng kể.

### 8.4. Mimir ưu tiên kiểm tra đủ blocks cho historical queries

Theo tài liệu Mimir Querier, các requests tới Store Gateways gồm danh sách block IDs cần đọc; response xác định blocks thực sự đã đọc. Nếu còn missing blocks sau retries, query **fails** thay vì silently trả thiếu.

Lưu ý điều này **không** có nghĩa mọi lỗi ở mọi lớp Mimir luôn được phát hiện theo một công thức. Cần giám sát ingestion delays, missing live targets và tenant misconfiguration ngoài block completeness.

### 8.5. Chọn chiến lược theo người dùng

| Consumer | Ưu tiên xem xét | Vì sao? |
| --- | --- | --- |
| Dashboard điều tra sự cố | Có thể partial nhưng cảnh báo phải thấy rõ | Vẫn xem được một phần khi một Store lỗi |
| SLO/error-budget chính thức | Fail closed hoặc bắt buộc completeness guard | Không ghi nhận số giả là đủ |
| Billing / reconciliation | Error rõ khi thiếu nguồn bắt buộc | Số nhỏ hơn thực tế có hậu quả tài chính |
| Tỷ lệ lỗi / latency alert toàn cụm | Đủ shards và labels bắt buộc | Missing inputs làm false negative/positive |
| Debug theo một dịch vụ | Partial có thể chấp nhận nếu chứng minh service đó đầy đủ | Một Store lỗi có thể không liên quan |

**Không dùng một chính sách cho mọi mục tiêu.** Phải ghi rõ ngữ nghĩa "query thành công" trong SLO của hệ thống giám sát.

### 8.6. Zero-fill có thể che lỗi read path

Ví dụ:

~~~promql
sum(rate(http_requests_total[5m])) or vector(0)
~~~

khi không có series sẽ tạo 0. Nếu nguyên nhân không có series là **tất cả Stores unreachable**, người dùng thấy 0 request/s và có thể hiểu sai hoàn toàn.

Chỉ dùng fallback zero khi metric được định nghĩa rõ “vắng mặt nghĩa là zero”, có kiểm chứng nguồn dữ liệu, và không che no-data/error/warning.

## 9. HA dedup khác nhau ở Thanos và Mimir

### 9.1. Hai scrapers không cùng timestamps

Ví dụ:

~~~text
Prometheus A: 10:00:00, 10:00:15, 10:00:30
Prometheus B: 10:00:06, 10:00:21, 10:00:36
~~~

Cả hai scrape cùng target nhưng không cần cùng mili-giây. Khi A chết 10:00:31, B vẫn có mẫu 10:00:36, miễn B tiếp cận được target.

### 9.2. Thanos Query dedup lúc đọc

Một cặp series:

~~~text
http_requests_total{cluster="prod",replica="a",instance="checkout-a"}
http_requests_total{cluster="prod",replica="b",instance="checkout-a"}
~~~

có thể được coi là **một logical series** khi Thanos Querier được cấu hình `--query.replica-label=replica` và dedup bật.

Không dùng:

~~~promql
sum without(replica) (rate(http_requests_total[5m]))
~~~

trên hai raw replica streams rồi gọi là dedup: nó **cộng hai lần** traffic. Việc hợp nhất samples cần dedup engine hiểu replica semantics.

Thanos còn có các thuật toán dedup như `penalty` và `chain`; cách xử lý gaps có tradeoff khác nhau và không bảo đảm every-sample perfect reconstruction.

### 9.3. Mimir HA tracker có thể chọn một replica để ingest

Khi HA tracker bật đúng tenant và nhận labels `cluster` cùng `__replica__` mặc định, Mimir chọn một elected replica; samples từ replica còn lại được nhận diện là duplicate và **không được ingest như luồng độc lập** theo HA policy.

Nếu elected replica không gửi nữa, tracker chuyển sang replica khác sau timeout. Tài liệu Mimir hiện hành nêu **30 giây mặc định**, và với scrape interval 15 giây có thể bỏ lỡ một scrape khi failover. Khuyến nghị `rate()` range tối thiểu **4 × scrape interval** giúp chịu thiếu một mẫu quanh chuyển đổi (ví dụ 1 phút với 15 giây).

Đây là hướng dẫn Mimir, không phải bảo đảm zero data loss. Phải đo thực tế elected leader switch, remote lag và SLI continuity.

### 9.4. Hai kiểu dedup không hoán đổi cho nhau

| Khía cạnh | Thanos Query | Mimir HA tracker |
| --- | --- | --- |
| Giai đoạn | Query/read-time | Remote ingestion-time |
| Hai bản sao gốc | Có thể đều nằm ở Stores khác nhau | Backend chọn một elected replica |
| Replica labels | Query flag xác định `replica` | Mặc định `cluster` và `__replica__` |
| Một replica down | Query có thể dùng bản còn lại | Tracker có failover delay |
| Local scrape/TSDB | Hai bản sao vẫn thu thập/ghi | Hai bản sao vẫn thu thập/ghi |
| Nguy cơ | Query partial, Store timeout, label drift | Gap khi leader switch, HA configuration drift |
| Kiểm thử | Query `dedup=false/true` và so raw Stores | HA tracker metrics/leader và remote continuity |

Backend khác có thiết kế khác. Không suy từ “Prometheus HA pair” rằng mọi managed storage tự dedup.

### 9.5. Label drift phá hỏng khái niệm replica

Nếu A thấy:

~~~text
up{job="checkout",instance="checkout-a:8080",cluster="prod",replica="a"}
~~~

nhưng B thấy:

~~~text
up{job="checkout",instance="10.1.2.3:8080",cluster="prod",replica="b"}
~~~

thì hai streams **không giống nhau ngoài replica label**. Query dedup có thể không hợp nhất được và một lúc sau xuất hiện series mới thay vì nối chuỗi cũ.

Cần đồng bộ scrape, discovery/relabeling, labels mapping và metric names. **Target count bằng nhau chưa chứng minh cùng bộ targets.**

### 9.6. Dedup không tạo samples chưa được scrape

Nếu A/B đều không truy cập được exporter vì shared network outage hoặc exporter down, không có samples tốt từ hai phía. Query layer không thể dự đoán giá trị metric chưa được thu thập.

HA là tăng xác suất ít nhất một bản sao có dữ liệu, không phải một cách dựng lại mọi lịch sử từ số không.

## 10. Missing, zero, stale, delayed và error là năm trạng thái khác nhau

### 10.1. Phân biệt ngữ nghĩa

| Trạng thái | Ví dụ | Điều cần tránh |
| --- | --- | --- |
| **Zero** | Metric hợp lệ có giá trị 0 | Không coi là thiếu dữ liệu |
| **Missing series** | Target bị loại khỏi discovery, metric không xuất | Không tự thay bằng 0 |
| **Stale** | Prometheus đánh dấu series không còn hiện diện | Không dùng sample cũ làm sự thật hiện tại |
| **Delayed** | Samples còn chờ remote write | Không kết luận mất vĩnh viễn |
| **Query error** | Querier, StoreAPI, tenant hoặc object storage lỗi | Không diễn giải là traffic không có |
| **Partial data** | Chỉ một tập Stores trả response | Không kết luận aggregate đầy đủ |

Một panel trống có thể do sáu nguyên nhân trên và còn do query/syntax/label khác. Cần xem **cả write path và read path**, không chỉ PromQL return vector.

### 10.2. Staleness và lookback

Prometheus instant vector selector lấy sample gần nhất trong khoảng lookback, **mặc định 5 phút**, trừ khi đổi `--query.lookback-delta` hoặc tham số query.

Khi target/series ngừng xuất, Prometheus có thể đánh dấu **stale**, làm series không còn được trả trong instant query sau marker, dù chưa qua đủ năm phút. Exporter có timestamps tự tạo có thể có semantics khác khi metric biến mất.

Ví dụ:

~~~text
10:00:00 metric{instance="a"} = 100
10:00:15 metric{instance="a"} = 102
10:00:30 stale marker
10:01:00 instant query metric{instance="a"} -> rỗng
~~~

Không thể áp quy tắc “Prometheus luôn giữ giá trị cuối đủ 5 phút” cho mọi trường hợp. Ngược lại, **range selector** có thể vẫn chứa samples trước marker và những hàm range còn đánh giá được một thời gian; phải chú ý cửa sổ.

### 10.3. `up=0` không phát hiện target đã biến mất

~~~promql
up{job="checkout"} == 0
~~~

chỉ phát hiện những targets **còn đang được Prometheus scrape** mà lần scrape thất bại.

Nếu `relabel_configs` drop target hoặc discovery không còn thấy nó, Prometheus có thể **không tạo** `up` cho target ấy nữa. Một rule `up==0` có thể rỗng và không firing, trong khi target vừa rời danh sách giám sát.

### 10.4. `absent()` phát hiện toàn bộ selector biến mất

~~~promql
absent(up{job="checkout"})
~~~

có kết quả khi **không còn bất kỳ** series `up{job="checkout"}` nào tại evaluation time.

Nhưng nếu job có 30 instances và chỉ một instance biến mất, expression không báo gì vì 29 instances vẫn còn. Muốn phát hiện thiếu **một** target cần expected inventory riêng hoặc selector cho target cụ thể.

### 10.5. `absent_over_time()` và cửa sổ scrape

~~~promql
absent_over_time(
  up{job="checkout",instance="checkout-a:8080"}[5m]
)
~~~

có kết quả khi không có samples của selector trong khoảng 5 phút. Nó **không** báo target scrape lỗi nếu `up=0` vẫn được ghi mỗi lần scrape.

Nếu scrape interval là 60 giây, cửa sổ 30 giây sẽ tạo false positive theo lịch. Chọn window theo interval, jitter, timeout và SLO latency.

### 10.6. Expected-target inventory: cách phát hiện thiếu một instance

Giả sử một hệ thống độc lập phát metric:

~~~text
expected_scrape_target{job="checkout",instance="checkout-a:8080"} 1
expected_scrape_target{job="checkout",instance="checkout-b:8080"} 1
~~~

Đây là **metric tự định nghĩa trong ví dụ**, không phải Prometheus builtin. Nếu metric được thu qua đường monitoring có độ tin cậy phù hợp, có thể tìm targets mong đợi nhưng vắng:

~~~promql
expected_scrape_target{job="checkout"}
unless on(job,instance)
up{job="checkout"}
~~~

Ý nghĩa: giữ các series expected không tìm thấy bộ nhãn `job,instance` tương ứng ở `up`.

Để phân biệt target vẫn có nhưng scrape lỗi:

~~~promql
up{job="checkout"} == 0
~~~

Và để xem đủ expected targets hay không:

~~~promql
count by(job) (expected_scrape_target)
~~~

~~~promql
count by(job) (up)
~~~

So counts chỉ là tín hiệu sơ bộ; **hai danh sách khác nhau vẫn có thể có cùng count**. Expression `unless` dựa trên identity labels mới xác định đúng instance vắng.

### 10.7. Không lấy zero-fill làm cách chữa tất cả No data

Ví dụ:

~~~promql
sum(rate(payment_errors_total[5m])) or vector(0)
~~~

cho 0 khi expression bên trái rỗng. Nhưng rỗng có thể vì metric chưa được tạo, tất cả targets down, receiver chưa ingest, label filter sai hoặc query đang partial.

Chỉ dùng fallback 0 khi có **ngữ nghĩa nghiệp vụ rõ** “không có series nghĩa là 0”, kèm coverage guard hoặc bộ chỉ số tổng request cho biết quá trình thu thập còn hoạt động. Với SLO/error-budget, ưu tiên biểu diễn **Unknown/No data** đúng nghĩa.

### 10.8. Chỉ đếm replica streams khi backend chưa dedup

Trong query backend còn giữ raw A/B:

~~~promql
count without(replica) (up{job="checkout"})
~~~

có thể trả 2 cho mỗi logical target nếu hai replica streams đều hiện diện và chỉ khác `replica`. Nhưng trên **Mimir đã HA-dedup**, backend có thể chỉ giữ một luồng, nên count=1 là bình thường. Trên Thanos Query đã dedup, count cũng có thể trả 1.

Muốn đo HA **replica liveness**, tốt hơn dùng một Prometheus monitor độc lập scrape trực tiếp A/B hoặc một backend raw có dedup tắt trong phạm vi debug.

### 10.9. Tính aggregate từ số liệu thiếu có thể sai nghiêm trọng

Giả sử ba dịch vụ có request rates:

~~~text
checkout  = 700 req/s
payment   = 200 req/s
inventory = 100 req/s
Total thật = 1.000 req/s
~~~

Nếu Store chứa `payment` mất, một query partial trả 800 req/s. Nếu dùng tổng requests để tính error ratio:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

việc thiếu series có thể làm tử và mẫu giảm **khác tỷ lệ**, khiến error ratio tăng/giảm không liên quan thực tế.

Không chữa bằng phép `sum`/`avg` khác; cần xác minh completeness của các series đầu vào, backup data hoặc fail closed.

## 11. Ma trận lỗi: đường thu thập, query, alert và tác động mất mẫu

| Sự cố | Scrape local | Query recent | Query historical | Alerts | Khả năng thiếu dữ liệu |
| --- | --- | --- | --- | --- | --- |
| Prometheus A down, B khỏe | B tiếp tục | Qua B/HA query có thể đủ | B/remote tùy retention | B vẫn evaluate | A local có gap; global có thể dùng B |
| Cả A và B down | Ngừng scrape | Thiếu samples mới | Các blocks cũ có thể vẫn đọc | Không có rule evaluator tại cặp | **Có**, không tạo samples trong outage |
| Một target down | Hai scraper `up=0` | Query vẫn chạy | Lịch sử vẫn đọc | Target-down alerts có thể firing | Metric ứng dụng từ target thiếu |
| Discovery chung drop target | Hai scraper mất target | Query có thể trả rỗng | Lịch sử cũ còn | `up==0` không thấy target đã biến mất | **Có**, target không được scrape |
| TSDB disk A đầy | B vẫn scrape | B có samples | A có thể lỗi, B còn | B vẫn chạy rules | A không ingest, B có thể bù global |
| Remote receiver 503 | A/B local vẫn scrape | Local query được; remote trễ | Remote data phụ thuộc backend | Local rules vẫn có thể gửi | Có thể mất nếu WAL hết khả năng replay |
| Sidecar A lỗi | A local vẫn lưu | Thanos có thể đọc B | Tùy Stores | Local rules vẫn chạy | Query có thể thiếu nếu không tới B |
| Store Gateway lỗi | Scrape không đổi | Recent có thể còn | Một phần history lỗi/thiếu | Tùy nơi rules chạy | Query partial hoặc error |
| Query frontend lỗi | Scrape có thể bình thường | Không truy vấn được từ client | Không truy vấn được từ client | Local rules vẫn có thể chạy | Dữ liệu có thể còn nguyên |
| Object storage lỗi | Local còn | Ingester/sidecar có thể còn | Historical queries bị ảnh hưởng | Tùy kiến trúc | Chưa chắc mất; có thể chỉ unavailable |
| Alertmanager cluster partition | Scrape không đổi | Query không đổi | Query không đổi | Có thể gửi trùng notifications | Không đồng nghĩa mất samples |
| DNS/credentials lỗi chung | A/B có thể cùng mất reachability | Cả hai bị ảnh hưởng | Remote có thể lỗi | Downstream phụ thuộc | Có thể tạo shared failure |

Không dùng bảng làm lời hứa tuyệt đối. Các hàng là **kịch bản điển hình**; replication factor, query topology, RPO, network routes và state retention thực tế quyết định kết quả.

### 11.1. Sự cố A down khác một AZ down

Nếu Prometheus A hỏng nhưng A và B đều scrape targets ở hai AZ, B có thể duy trì coverage. Nếu **AZ A** down và các ứng dụng ở đó cũng mất, B không tạo ra request metrics của những ứng dụng đã ngừng hoạt động. Khi đó:

- Số targets kỳ vọng có thể thay đổi vì workload rescheduling.
- Một target không còn thì `up` có thể vắng, không nhất thiết bằng 0.
- Các global SLI aggregates cần xét service routing và traffic shifts.
- Query data trước outage phải còn trong remote/history để điều tra.

### 11.2. Region outage cần nhiều hơn hai Pods

Hai Prometheus ở AZ khác nhau **cùng region** có thể bị ảnh hưởng bởi region-wide outage, cùng object storage bucket, tenant/key management hoặc gateway.

Nếu tổ chức yêu cầu chịu mất một region, cần thiết kế **independent regions** cho các phần tương ứng: scrape, remote ingest, query, storage, alerting và DNS failover. Đừng chỉ nói “Prometheus có hai replicas” rồi coi là multi-region HA.

## 12. Remote write outage: local data còn nhưng remote query thiếu

### 12.1. WAL-based remote write không là backlog vô hạn

Prometheus server remote write thường đọc local WAL và đưa samples qua shards/queues. Khi receiver chậm:

1. HTTP requests retry với backoff nếu lỗi recoverable.
2. Pending queues tăng tới capacity.
3. Reader có thể ngừng đọc WAL vào các shards vì queue đầy.
4. Local TSDB vẫn có thể ingest nếu CPU/disk còn đủ.
5. Backlog trong WAL tiếp tục lớn hơn phần pending memory queue.
6. Khi WAL bị compact/truncate, những samples chưa gửi quá cũ **có thể mất khả năng tự gửi bù**.

Tài liệu Prometheus Remote Write Tuning cảnh báo receiver down **hơn khoảng hai giờ** có thể làm mất khả năng tự replay những samples chưa gửi. Đây không phải SLA chính xác từng phút và không áp nguyên xi cho mọi sender/Agent/version.

### 12.2. Local retention 15 ngày không đồng nghĩa remote backfill 15 ngày

Một Prometheus server có thể giữ TSDB blocks local nhiều ngày nhưng sender **không tự quét mọi historical blocks** để gửi lại khi WAL dữ liệu cũ đã bị dọn.

Muốn backfill cần quy trình có backend support, kiểm tra duplicates, out-of-order timestamps, label identity, tenant và quotas. Đừng tự xóa WAL hoặc copy TSDB blocks giữa các sản phẩm để chữa gap.

### 12.3. Ba loại gap trong remote query

| Loại | Nguyên nhân | Khi backend hồi phục |
| --- | --- | --- |
| **Chưa scrape** | Tất cả collectors down | Không có samples để tự gửi bù |
| **Đã scrape, còn WAL** | Remote 503 ngắn và backlog còn replay được | Có thể gửi bù với timestamp gốc |
| **Đã scrape, WAL không còn** | Outage dài/truncation/permanent failure | Không tự bù; cần backfill riêng |
| **Backend có data, read path lỗi** | Querier/Store Gateway/query frontend lỗi | Có thể query lại sau khi read path hồi phục |
| **Từ chối theo policy** | `write_relabel_configs` hoặc `sample_age_limit` | Không tự phục hồi data đã bị drop |

### 12.4. Tính tốc độ catch-up

Đặt:

~~~text
R_in  = samples mới/s cần gửi
R_out = samples/s gửi thành công khi receiver khỏe
B     = backlog samples chưa được receiver nhận
~~~

Nếu outage T giây làm receiver ngừng nhận:

~~~text
B ≈ R_in × T
~~~

Sau khi hồi phục:

~~~text
T_catch_up ≈ B / (R_out - R_in), nếu R_out > R_in
~~~

Ví dụ:

~~~text
R_in = 8.000 samples/s
Outage 20 phút -> B ≈ 8.000 × 1.200 = 9.600.000
R_out = 12.000 samples/s
Throughput dư = 4.000 samples/s
Catch-up ≈ 9.600.000 / 4.000 = 2.400s = 40 phút
~~~

Receiver 200 OK trở lại **không đồng nghĩa remote query đã bắt kịp ngay**. Nếu `R_out <= R_in`, backlog không giảm về 0. Đây là mô hình ước lượng, bỏ qua retries, metadata, histograms, timeouts và WAL expiry.

### 12.5. Theo dõi pending và sent lag

Khi metrics có trong bản Prometheus:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Tên/labels phụ thuộc version. Timestamp lag phải được xem cùng incoming sample rate; nếu không có samples mới, mốc last-sent có thể đứng yên dù receiver healthy.

**Pending chỉ đếm các samples đã enqueue**, có thể đạt trần khi WAL reader bị block trong khi tổng backlog vẫn tăng.

### 12.6. Hai HA replicas có hai WAL/backlog riêng

Nếu cả A/B remote write cùng endpoint:

- A và B có **remote queues độc lập**.
- A có thể catch-up nhanh hơn B.
- Một bản có 401/auth issue, bản kia vẫn 2xx, dù local cả hai đều scrape tốt.
- Mimir HA tracker có thể chọn leader replica; sự khác biệt queue lag có thể ảnh hưởng thời điểm leader switch.
- Sender mới hồi phục có thể gửi mẫu cũ; receiver có thể có out-of-order/HA policy riêng.

Vì vậy phải đo per-replica, per-endpoint, per-tenant; không cộng mọi `pending` vào một đồ thị rồi kết luận global freshness.

## 13. Alerting khi một thành phần hỏng

### 13.1. Hai Prometheus vẫn nên cùng đánh giá rules

Nếu A/B có cùng alerting rules, khi A hỏng B vẫn evaluate và gửi alerts tới Alertmanager. Khi target thật down, hai máy có thể đồng thời tạo cùng logical alert.

External label `replica` có thể khiến alerts khác nhau ngoài ý muốn. Có thể cấu hình:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
            - am-3:9093
~~~

Ví dụ giả định nhãn HA replica là `replica`; nếu dùng `__replica__` hoặc tên khác, sửa regex. Alert relabeling diễn ra **sau external labels, trước khi gửi Alertmanager**. Chỉ xóa nhãn chỉ bản Prometheus, không xóa nhãn `cluster/service/instance/severity` định danh sự cố.

### 13.2. Alertmanager HA có thể gửi trùng khi partition

Alertmanager HA dùng gossip chia sẻ silences và notification state. Tài liệu Alertmanager nói rõ thiết kế **fail open** khi network partition: ưu tiên gửi trùng hơn bỏ lỡ cảnh báo quan trọng.

Cấu hình mỗi Prometheus gửi tới **tất cả Alertmanager peers**, không qua một load balancer lựa chọn ngẫu nhiên một peer. Điều này giúp redundancy notifications; không có cam kết exactly-once dưới mọi partition.

### 13.3. Local alerting có thể còn khi global query chết

Prometheus server A/B evaluate alerts trên **local TSDB** nên không cần Thanos Querier để kiểm tra `up{job="checkout"}` nếu rule dùng local metrics. Nếu toàn bộ Grafana/Thanos Query down, các alerts local có thể vẫn hoạt động.

Tuy nhiên global alert dùng dữ liệu từ nhiều shards/regions và chạy ở central Ruler/Querier sẽ phụ thuộc chính read path đó. Khi query partial hoặc missing inputs, SLO alert có thể sai hoặc không chạy.

**Không gộp local target availability alert với global service SLO** nếu failure domains và data completeness khác nhau.

### 13.4. External monitor phát hiện Prometheus chết

Một Prometheus không thể tự báo khi tiến trình của nó đã chết. Cần một third-party monitor hoặc Prometheus khác scrape HTTP `/metrics` của A/B:

~~~yaml
scrape_configs:
  - job_name: prometheus-ha
    scrape_interval: 15s
    static_configs:
      - targets: [prom-a:9090, prom-b:9090]
        labels:
          ha_group: production-a
~~~

Và:

~~~promql
up{job="prometheus-ha"} == 0
~~~

Nếu dựa vào remote backend đang down để giám sát cặp scraper, self-monitoring metrics cũng có thể mất đúng lúc cần; cần đường kiểm tra độc lập.

## 14. Giám sát HA bằng nhiều góc nhìn

### 14.1. Không để hệ thống lỗi tự làm nguồn sự thật duy nhất

Nếu Grafana chỉ query Thanos Querier A, một lỗi Querier A khiến dashboard toàn bộ No data — kể cả khi mọi Prometheus và TSDB còn khỏe. Nếu health metrics của Querier cũng chỉ được thu vào cùng read path hỏng, người trực không có tín hiệu chẩn đoán.

Thiết kế nên có ít nhất hai mức:

- **Self-monitoring:** mỗi Prometheus/Querier/Store/Alertmanager xuất `/metrics` và logs.
- **Independent vantage:** một nguồn quan sát ngoài hoặc monitoring cluster khác kiểm tra readiness, query canary, expected targets và notification flow.

Đường dự phòng không nhất thiết lưu toàn bộ metrics, nhưng phải cho phép phân biệt “app down” với “observability query path down”.

### 14.2. Cấp 1: health của từng Prometheus

Ví dụ một monitor độc lập scrape các Prometheus replicas:

~~~promql
up{job="prometheus-ha"} == 0
~~~

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(process_cpu_seconds_total[5m])
~~~

~~~promql
process_resident_memory_bytes
~~~

Tùy phiên bản, một số self-metrics có tên/labels khác; kiểm tra endpoint `/metrics` thực tế. Điều quan trọng là **xem A và B riêng**, tránh HA dedup che một instance đang bệnh.

### 14.3. Cấp 2: expected target coverage

Trên từng Prometheus, dùng:

~~~promql
count by(job) (up{job=~"checkout|payment|inventory"})
~~~

và:

~~~promql
sum by(job) (up{job=~"checkout|payment|inventory"})
~~~

`count` đếm targets còn hiện diện; `sum(up)` đếm những targets có scrape thành công. Nhưng hai tập targets khác nhau có thể cùng count; cần **so bộ nhãn** `job/instance/namespace/service` và inventory thực từ discovery.

Ví dụ A thấy `checkout-a,b,c`, B thấy `checkout-a,b,x`. Cả hai `count=3` nhưng coverage chưa đúng.

### 14.4. Cấp 3: sent/received timestamps và remote backlog

Trên từng sender:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Ở receiver, xem ingest rate, rejected samples, HA tracker leader, quota, WAL/ring và time ranges đã được nhận theo backend. Nếu receiver khỏe mà một sender đứng yên, chưa chắc global query thiếu — backend có thể đang dùng replica còn lại. Nhưng HA redundancy đã giảm, cần báo cảnh báo **degraded**.

### 14.5. Cấp 4: synthetic query canary

Một query đơn giản như:

~~~promql
vector(1)
~~~

có thể kiểm tra PromQL API path/query engine đáp ứng, nhưng **không chứng minh StoreAPI có dữ liệu**. Nó không cần đọc time series.

Canary tốt hơn có một metric test được tạo đều, ở mỗi vùng/tenant/shard, ví dụ:

~~~text
observability_canary_timestamp_seconds{
  cluster="production-a",
  source_zone="zone-a"
} 1760000000
~~~

Giá trị ở đây **minh họa**, không phải một hiện tại được cập nhật. Metric thực nên xuất Unix seconds của lần ghi hoặc heartbeat từ source đáng tin.

Ở backend có thể kiểm tra freshness:

~~~promql
time() - observability_canary_timestamp_seconds
~~~

Nhưng đây là **giá trị do nguồn xuất**, nên cần bảo đảm exporter cập nhật liên tục, đồng hồ đồng bộ và giá trị không tự bị cache sai. Nếu metric biến mất, phép trừ cũng rỗng — cần thêm `absent()`/inventory.

### 14.6. Cấp 5: query completeness trên danh sách đã biết

Nếu tổ chức có ba expected clusters:

~~~text
production-a
production-b
production-c
~~~

chỉ số:

~~~promql
count(count by(cluster) (
  observability_canary_timestamp_seconds
))
~~~

trả số clusters có canary hiện diện ở thời điểm query. Kỳ vọng bằng 3 **chỉ khi** canary được thiết kế một hoặc nhiều series theo mỗi cluster và đều phải có.

Không chỉ dùng `count=3` nếu danh sách expected clusters có thể thay đổi; một cluster thiếu và một cluster mới có thể vẫn tạo count=3. Dùng inventory riêng so exact cluster names.

### 14.7. Monitor partial warnings và query failures

Ngoài API 5xx/timeouts, thu thập:

- Thanos Query warnings/partial response counts (nếu backend export).
- StoreAPI endpoint health/unavailable Stores.
- Mimir Querier failed block consistency requests, query frontend errors.
- Query latency percentiles và concurrent query saturation.
- Object storage errors/timeouts và bucket index latency.
- Tỷ lệ query có đủ expected sources/series trên canary.
- Cache behavior khi backends mới hồi phục (cache có thể làm biểu đồ chưa cập nhật tức thì).

Tên self-metrics cụ thể tùy Thanos/Mimir version nên không copy một tên metric không được xác minh và gọi là chuẩn cho mọi triển khai.

## 15. Bảo toàn khả năng truy vấn: capacity, topology và security

### 15.1. Khi chỉ còn một scraper

Với replicated scraping, A và B **đều scrape toàn bộ targets**. Khi A hỏng, B không tự nhận thêm targets nên scrape load của B gần như giữ nguyên. Tuy nhiên B có thể phải gánh:

- Toàn bộ dashboard/API queries nếu load balancer failover sang B.
- Những ad-hoc queries nặng trước đây chia giữa A và B.
- Rule evaluation và remote write vốn B đã làm từ trước.
- Nhiều incident/debug traffic khi hệ thống có sự cố.

Do đó sizing B phải đủ **toàn bộ scrape workload** và **query surge dự kiến khi chỉ một replica phục vụ query**. Nếu global queries qua Thanos/Mimir, query pool cần HA riêng chứ không nhất thiết dồn trực tiếp vào B.

### 15.2. Query frontend cũng cần nhiều replicas

Thêm hai Prometheus không giúp khi chỉ có **một Querier** hoặc **một Query Frontend**. Đường API cần HA ở các lớp thật sự có trạng thái:

~~~text
Grafana -> HA ingress/LB -> Query Frontend replicas
                        -> Query Scheduler/Querier pool
                        -> StoreAPIs/Ingester/Gateway replicas
                        -> Storage
~~~

Khi dùng Grafana Mimir, tài liệu Query Frontend khuyến nghị **ít nhất hai query-frontends** để tăng khả dụng; readiness báo OK khi đã kết nối ít nhất một scheduler theo semantics của component. Nó không chứng minh toàn bộ historical blocks reachable.

Tùy query SLO, cần kiểm thử **một query frontend chết**, **một querier chết**, **một Store Gateway shard chết** và **một object storage read lỗi** riêng biệt.

### 15.3. HA cho object storage khác HA cho Prometheus

Local Prometheus WAL giúp chịu restart, nhưng long-term storage/query phụ thuộc object storage bucket và access. Một bucket lỗi IAM/policy có thể làm cả Store Gateways/Compactors không đọc/ghi được, dù chúng ở nhiều AZ.

Cần kiểm tra:

- Bucket/object storage availability SLO.
- IAM/service account và rotation.
- Prefix/tenant permissions và encryption keys.
- Upload block failures, compaction/downsampling backlog.
- Object storage consistency và caching theo backend.
- Disaster recovery/backup nếu bucket mất hoặc bị xóa.
- Network egress route từ từng AZ/region tới storage.

Không gọi số lượng Store Gateways là số lượng **bản sao dữ liệu**; mỗi gateway có thể chỉ làm cache/đọc cùng bucket và vẫn chung failure domain.

### 15.4. Sharding tăng capacity, HA replicas tăng redundancy

~~~text
Replicated HA:
  Target set X -> prom-a + prom-b

Sharding không HA:
  X1 -> prom-0
  X2 -> prom-1

Sharding + HA:
  X1 -> prom-0a + prom-0b
  X2 -> prom-1a + prom-1b
~~~

Muốn dùng hai shards có HA, cần **4 Prometheus** theo mô hình trên. Với Mimir HA tracker, phải có **HA group ID khác nhau cho mỗi shard**, vì hai shards không phải bản sao tương đương. Nếu đặt chung cluster HA ID, receiver có thể coi shard khác là replica để drop samples không trùng.

### 15.5. Cardinality là một failure mode chung

Nếu app thêm nhãn động `order_id` hoặc `trace_id`, cả A/B ingest bùng nổ series cùng lúc. Điều này có thể:

- Làm cả hai OOM hoặc local TSDB disk đầy.
- Làm remote write queues/backlog tăng.
- Tăng query fan-out và Store Gateway CPU/cache.
- Khi receiver áp quota, cả hai sender bị 429.
- Làm recovery sau outage chậm hơn vì throughput dư giảm.

HA không giải quyết unbounded labels. Phải sửa instrumentation, chọn label sets có cardinality hữu hạn, tắt collectors không cần và thiết kế histogram buckets theo SLO.

### 15.6. Security/tenant failures là những lỗi hệ thống

Một cấu hình `remote_write` dùng chung credential hết hạn có thể khiến A/B cùng bị 401/403. Một lỗi tenant routing có thể khiến samples đi vào tenant khác và query cũ trống.

Kiểm tra:

- Hạn token/secret rotation và cách rollback.
- TLS CA/mTLS, proxy, DNS và network policy.
- Tenant ID/headers trong remote write và query frontend.
- external_labels cluster/replica và các collision với labels ứng dụng.
- Access controls của StoreAPI/Query API.
- Không đưa secrets hoặc IDs nhạy cảm vào metric labels và logs công khai.

Một query trả vector rỗng do **sai tenant** không được coi là các ứng dụng không tạo traffic.

## 16. Runbook: Query trả thấp bất thường hoặc thiếu một vùng dữ liệu

### Giai đoạn 1 — Xác định triệu chứng có phải dữ liệu thiếu

Ghi lại:

~~~text
Time of incident:
Query expression:
Query interval/start/end/step:
Datasource URL / tenant:
Query response status:
Warnings / partial-response policy:
Expected services/clusters/shards:
Present services/clusters/shards:
Latest sample timestamp per source:
Business SLO affected:
~~~

Đừng sửa query bằng `or vector(0)` trước khi biết nguyên nhân. Đánh dấu panel là **degraded/unknown** nếu kết quả chưa đủ.

### Giai đoạn 2 — Khoanh write path hay read path

Kiểm tra theo thứ tự:

1. Trực tiếp query **Prometheus A** và **Prometheus B** cho targets nghi mất.
2. Xem `up`, `scrape_samples_scraped`, target discovery và last scrape error.
3. Nếu local có dữ liệu nhưng remote không có, kiểm tra remote write queue/lag/failures, HA tracker và receiver.
4. Nếu receiver báo đã nhận nhưng query remote thiếu, kiểm tra querier/store gateway/object storage, tenant/labels và partial warnings.
5. Nếu local cũng thiếu ở cả A/B, kiểm tra exporter, shared network, discovery policy và target availability.

**Kết luận bằng chứng:** “A/B scrape vẫn đủ, only global Query partial” khác với “target không được scrape” và dẫn tới hành động khắc phục khác.

### Giai đoạn 3 — Tìm failure domain chung

Kiểm tra liệu các instances đang lỗi có chung:

- Node/AZ/region.
- LB/proxy/ingress.
- Kubernetes API/Service Discovery.
- Token, certificate hoặc role.
- Remote write receiver/tenant.
- Store Gateway shard/bucket.
- Query frontend/Querier.
- Alertmanager peers.

Nếu hai replicas cùng mất data, ưu tiên tìm shared dependency thay vì restart lần lượt từng Prometheus một cách mù quáng.

### Giai đoạn 4 — Khôi phục theo nguyên nhân

| Bằng chứng | Hành động phù hợp |
| --- | --- |
| A crash, B healthy | Giữ B hoạt động, failover query, sửa A riêng |
| Target bị drop khỏi discovery | Khôi phục selector/RBAC/relabeling, kiểm tra inventory |
| HTTP scrape timeout cả A/B | Kiểm tra exporter CPU, network và endpoint |
| Remote write 503 | Khôi phục receiver, đo backlog/catch-up |
| Remote write 401/403 | Sửa credential/tenant, điều tra permanent failures |
| StoreAPI timeout | Khôi phục StoreAPI/Store Gateway/route, xử lý partial policy |
| Mimir block completeness fail | Khôi phục Store Gateway/ring/object storage, không ép query partial giả |
| Query Frontend duy nhất down | Failover sang frontend khác; bổ sung HA |
| Object storage read error | Kiểm tra IAM, bucket/network và storage provider |
| Alertmanager gossip partition | Kiểm tra peers/network; chấp nhận duplicate notifications fail-open |

Không xóa WAL/TSDB blocks hoặc đổi labels HA để che một gap. Các thao tác recovery có thể ảnh hưởng dữ liệu phải có backup và quy trình phê duyệt.

### Giai đoạn 5 — Đối soát dữ liệu sau khôi phục

Đối chiếu cùng expression, time range, tenant, cluster labels:

~~~promql
sum by(service) (
  rate(http_requests_total[5m])
)
~~~

Chạy trên local A, local B và query backend khi có thể. Nếu local A thiếu trong downtime nhưng B có data, global query đã dedup đúng có thể vẫn liền mạch. Nếu A/B đều thiếu, phải ghi rõ **scrape gap** không thể tự replay.

Với remote backlog, chờ sent lag giảm và so remote historical timestamps sau khi receiver hồi phục. Nếu WAL đã mất cửa sổ, **không tự khẳng định sẽ backfill**. Cần quy trình backend hỗ trợ hoặc ghi nhận RPO violation.

### Giai đoạn 6 — Đóng incident dựa trên SLO

Chỉ đánh dấu phục hồi khi:

- Cả A/B hoặc HA capacity cần thiết đã healthy.
- Expected target coverage đúng và labels ổn định.
- Query frontends/Querier/Stores có đủ phạm vi dữ liệu theo SLO.
- Không còn partial warnings ngoài chính sách chấp nhận được.
- Query canary đầy đủ các vùng/tenant/shards cần thiết.
- Remote write lag/failures trong ngưỡng, hoặc gaps đã được khai báo.
- Local/global alerts và Notification delivery được xác minh.
- Các báo cáo đã tạo từ dữ liệu partial được xác định có cần tính lại không.

## 17. Thiết kế thử nghiệm failure injection an toàn

**Chỉ thực hiện trong lab hoặc staging có quyền và rollback.** Không gây outage production để chứng minh một bài học.

### 17.1. Ma trận thử nghiệm có kiểm soát

| Test | Tác động giả lập | Điều cần xác minh |
| --- | --- | --- |
| A process restart | Dừng A, B giữ nguyên | B scrape/rules/alerts; query vẫn dùng B |
| B process restart | Dừng B, A giữ nguyên | Đối xứng HA thật sự |
| A mất target reachability | Chặn scrape A trong lab | B giữ target coverage; query dedup đúng |
| Cả A/B mất discovery source | Giả lập RBAC/discovery lỗi trong lab | Coverage guard phát hiện missing |
| Remote receiver 503 | Dừng receiver test | Local vẫn scrape, lag tăng, có retry |
| Receiver hồi phục | Khôi phục receiver | Sent throughput vượt input cho catch-up |
| Thanos Sidecar A mất | Ngắt sidecar test | Querier dùng B, warning/error đúng policy |
| Thanos Store Gateway lỗi | Ngắt một gateway test | Historical query có partial/error đúng |
| Query Frontend lỗi | Dừng một frontend test | LB chuyển frontend khác, query có đủ data |
| Mimir ingester lỗi | Dừng một ingester test được phép | Replication/ring đáp ứng mức SLO dự kiến |
| Mimir HA leader mất | Dừng elected sender test | Tracker chuyển sang replica, đo gap |
| Object storage lỗi đọc | Fault injection test bucket/proxy | Old data query fail/partial có cảnh báo |
| Alertmanager peer partition | Chia network lab | Notifications vẫn có thể gửi, có thể trùng |
| Wrong tenant token | Cấu hình test token sai | 401/403 được phát hiện; không báo 0 traffic |

### 17.2. Bài lab A — Replicated scraping khi một máy down

1. Khởi tạo hai Prometheus trên **hai data directories riêng**.
2. Cấu hình cùng targets và rules, external labels khác replica ID.
3. Xem `up{job="checkout"}` tại A/B.
4. Dừng A có kiểm soát trong lab.
5. Query B qua ít nhất hai chu kỳ scrape.
6. Nếu có Thanos Query, kiểm tra global query vẫn có logical series.
7. Khôi phục A; kiểm tra label identity và dedup.
8. Ghi số mẫu thiếu trong local A nhưng không thiếu ở B.

**Tiêu chí đạt:** B scrape liên tục không cần takeover; người dùng query đúng backend vẫn xem được data theo SLO.

### 17.3. Bài lab B — Partial response không được che bằng số 0

1. Tạo hai StoreAPI sources trong lab, mỗi Store có metric riêng.
2. Chạy query global `sum(rate(...[5m]))` khi cả hai Stores healthy.
3. Gây timeout một StoreAPI lab.
4. Query với policy cho phép partial, kiểm tra `warnings` và giá trị thiếu.
5. Chạy với policy không cho phép partial, kiểm tra lỗi được trả đúng.
6. Khôi phục Store và so kết quả trước/sau.
7. Kiểm tra dashboard có làm lộ cảnh báo partial hay không.

**Tiêu chí đạt:** kết quả thiếu không bị hiển thị như một KPI chắc chắn đúng.

### 17.4. Bài lab C — Distinguish missing vs zero

Trong lab, tạo các tình huống:

- Exporter trả sample value 0 thật.
- Exporter tạm mất kết nối nhưng target còn trong discovery, `up=0`.
- Target bị loại khỏi discovery, `up` mất.
- Remote receiver chậm, local data còn nhưng remote query thiếu.
- Query StoreAPI timeout, API trả error/partial.

Với mỗi tình huống, ghi PromQL result, HTTP response status và health metrics. Thử `absent()`, `absent_over_time()`, expected inventory và query canary để thấy điểm mạnh/giới hạn của từng tín hiệu.

### 17.5. Bài lab D — Kiểm tra rollback/readiness

Trong staging:

1. Chạy `promtool check config` cho từng Prometheus.
2. Thử đưa một query frontend ra khỏi pool và đo thời gian failover.
3. Thử làm hỏng kết nối StoreAPI để kiểm tra timeout/partial policy.
4. Kiểm tra readiness, nhưng đánh giá **thêm query data completeness**.
5. Khôi phục, đo latencies/remote lag, xác nhận không còn gap ngoài dự kiến.
6. Ghi kết quả thành runbook và checklist rollout.

Không xóa WAL/TSDB hoặc reset metrics trong lab một cách không cần thiết; mục tiêu là quan sát failure behavior, không phá dữ liệu thật.




## 18. Bài tập tình huống có đáp án

### Câu 1 — Hai replicas cùng node

Hai Prometheus chạy thành hai Pods nhưng cùng một node. Node chết thì điều gì xảy ra?

**Đáp án:** Cả hai có thể chết đồng thời vì cùng failure domain. Cần tách node/AZ theo SLO, kiểm tra PV và đường mạng thật.

### Câu 2 — Hai máy có cần leader election?

A/B đều scrape cùng 30 targets. A hỏng, B có cần nhận lệnh takeover trước khi scrape tiếp không?

**Đáp án:** Không. B luôn thu thập độc lập, đã có samples trước đó.

### Câu 3 — Sharding hay HA?

A scrape targets `a,b,c`; B scrape `d,e,f`. Đây có phải HA replicated scraping không?

**Đáp án:** Không. Đó là sharding. Nếu một máy chết, các targets chỉ nó scrape mất dữ liệu.

### Câu 4 — TSDB dùng chung

Hai processes cùng ghi một RWX shared PVC. Có giúp đỡ phải mua hai volumes không?

**Đáp án:** Không an toàn. TSDB Prometheus là single-writer; cần data path/volume độc lập cho từng replica.

### Câu 5 — LB và query data

Grafana có LB chọn A hoặc B. Nếu A thiếu dữ liệu hôm qua mà B đủ, LB có tự gộp không?

**Đáp án:** Không. LB chỉ chuyển HTTP requests. Phải dùng query/remote backend hỗ trợ HA dedup/merge mới có thể hợp nhất.


### Câu 6 — Query trả HTTP 200

Một query Thanos trả HTTP 200 nhưng kèm warning do một StoreAPI không phản hồi. Có thể tuyên bố tổng lưu lượng đủ không?

**Đáp án:** Không. Có thể đó là partial response; cần xác minh Store bị lỗi có chứa dữ liệu liên quan không và policy có cho partial hay không.

### Câu 7 — Query không đủ blocks trên Mimir

Mimir Querier không fetch được một historical block sau retries và trả lỗi. Có thể kết luận block đã bị xóa không?

**Đáp án:** Không. Nó có thể còn nguyên trên object storage, chỉ Store Gateway/read path không khả dụng. Cần xem backend consistency, gateway và bucket.

### Câu 8 — Thanos dedup

Hai replicas gửi cùng logical series khác nhãn `replica`. `sum without(replica)` có phải HA dedup?

**Đáp án:** Không. Phép `sum` cộng hai streams, có thể đếm đôi; phải dùng backend dedup hiểu replica semantics.

### Câu 9 — Mimir HA tracker

Mimir chuyển elected replica khi máy A ngừng gửi. Có thể có một scrape gap không?

**Đáp án:** Có. Với defaults được mô tả trong tài liệu, failover timeout khoảng 30 giây và scrape interval 15 giây có thể thiếu một lần scrape; cần xác minh settings thực tế.

### Câu 10 — Hai label names không khớp

Thanos Query cấu hình `--query.replica-label=replica`, nhưng Prometheus gửi `__replica__`. Dedup hoạt động đúng không?

**Đáp án:** Không nếu label names không khớp. Phải cấu hình replica label theo dữ liệu thật và đúng backend.

### Câu 11 — Missing target

Một target biến mất khỏi discovery. Rule `up{job="checkout"} == 0` có phát hiện không?

**Đáp án:** Không chắc. Khi target bị drop trước scrape, series `up` của nó có thể vắng hẳn. Dùng expected-target inventory để phát hiện missing.

### Câu 12 — absent toàn job

Job checkout có 10 targets, một target mất, chín targets còn. `absent(up{job="checkout"})` có firing không?

**Đáp án:** Không. `absent()` chỉ trả sample khi không còn series nào khớp selector.

### Câu 13 — absent_over_time

`up=0` được ghi đều sau scrape failures; `absent_over_time(up{job="checkout"}[5m])` có phát hiện scrape failures không?

**Đáp án:** Không. Vẫn có samples `up=0` trong cửa sổ. Cần kiểm tra giá trị `up==0` riêng.

### Câu 14 — Zero khác missing

Có sample `requests_per_second=0` hợp lệ và một query vector rỗng. Hai trạng thái có tương đương?

**Đáp án:** Không. Giá trị 0 là quan sát hợp lệ; vector rỗng có thể do missing, stale, chưa ingest hoặc query/label issues.

### Câu 15 — Staleness

Có sample 10:00 rồi stale marker 10:00:30. Instant query 10:01 chắc chắn giữ sample 10:00 nhờ lookback 5 phút không?

**Đáp án:** Không. Stale marker có thể làm series biến mất dù chưa hết lookback window.

### Câu 16 — Zero fallback

Receiver down làm không còn input series. `sum(rate(requests_total[5m])) or vector(0)` trả 0. Có thể báo không có traffic?

**Đáp án:** Không. Fallback có thể che mất dữ liệu; cần completeness guards và phân biệt Unknown với zero.

### Câu 17 — Count bằng nhau, targets khác nhau

A thấy `a,b,c`, B thấy `a,b,x`. `count(up)=3` ở cả hai. Cặp HA có đảm bảo cùng coverage?

**Đáp án:** Chưa. Phải so target identity/labels, không chỉ count.

### Câu 18 — Monitor chính Prometheus

A down hoàn toàn. Nó còn tự tạo `up=0` cho process A để cảnh báo không?

**Đáp án:** Không. Cần một hệ thống khác scrape/kiểm tra A, hoặc hệ thống monitor từ bên ngoài.

### Câu 19 — Remote write lag

Receiver trả 503 trong 10 phút, local TSDB có đủ samples và WAL chưa dọn. Sau hồi phục, data remote có thể xuất hiện bù tại timestamps cũ không?

**Đáp án:** Có thể nếu retry/catch-up thành công và chưa bị drop/truncate. Cần đối soát receiver query thay vì chỉ thấy sender healthy.

### Câu 20 — WAL bị truncate

Local Prometheus giữ 15 ngày TSDB nhưng WAL samples remote cần gửi đã bị truncate. Tự backfill 15 ngày không?

**Đáp án:** Không. WAL-based remote write không tự quét persisted blocks để resend; cần backfill có backend support.

### Câu 21 — Catch-up math

Nguồn tạo 8.000 samples/s, receiver down 20 phút, sau đó gửi 12.000 samples/s. Bỏ qua loss, bao lâu để xả backlog?

**Đáp án:** Backlog = 8.000 × 1.200 = 9.600.000; throughput dư = 4.000/s; catch-up ≈ **2.400 giây, 40 phút**.

### Câu 22 — Receiver không đủ capacity

Nguồn tạo 8.000 samples/s, receiver chỉ nhận bền vững 7.000. Tăng query frontends có giải quyết backlog?

**Đáp án:** Không. Đây là bottleneck ingest/receiver; query frontends chỉ giúp read path. Cần sửa capacity/quota hoặc giảm input có kiểm soát.

### Câu 23 — Historical query

Một Store Gateway down, query recent 5 phút qua ingester còn khỏe. Query 30 ngày trước có chắc cũng khỏe không?

**Đáp án:** Không. Historical query có thể cần blocks chỉ Store Gateway cung cấp; phải kiểm tra block availability/consistency.

### Câu 24 — Alertmanager split brain

Alertmanager peers bị network partition. Có thể nhận hai notifications về một sự cố không?

**Đáp án:** Có. Alertmanager HA thiết kế fail open, có thể thông báo trùng để tránh bỏ lỡ alert.

### Câu 25 — Synthetic query

`vector(1)` trả trong 5ms. Có chứng minh đủ data trong các Stores và các clusters không?

**Đáp án:** Không. Query này không cần đọc time series; cần canary series có nguồn/labels đủ theo expected inventory.

### Câu 26 — HA tracker nhận nhầm shards

Có hai shards, mỗi shard hai replicas, nhưng tất cả dùng một `cluster="prod"` làm HA group cho Mimir. Rủi ro?

**Đáp án:** Receiver có thể coi streams của hai shards khác nhau là replicas rồi drop dữ liệu hợp lệ. Dùng HA group ID riêng cho từng shard.

### Câu 27 — Degraded nhưng query còn khỏe

Prometheus A down, B vẫn scrape đủ và Grafana hiển thị dữ liệu. Hệ thống đã hoàn toàn healthy chưa?

**Đáp án:** Chưa. Redundancy đang mất; một lỗi B nữa có thể gây outage. Cần cảnh báo degraded và phục hồi A theo SLO.

### Câu 28 — Object storage outage

Object storage lỗi đọc nhưng ingesters còn giữ recent samples. Có phải tất cả queries và toàn bộ dữ liệu đã bị xóa?

**Đáp án:** Không. Recent queries có thể còn khỏe, historical queries có thể lỗi. Read unavailability không đồng nghĩa permanent data loss.

### Câu 29 — AZ mất

Exporter ở AZ1 down cùng AZ1; Prometheus B ở AZ2 còn sống. Có thể dựng lại samples ứng dụng AZ1 chưa từng xuất?

**Đáp án:** Không. Replicated scrapers không tạo ra metrics của workload đã ngừng hoạt động; cần phân biệt app outage với collector outage.

### Câu 30 — Tenant sai

Query remote trả vector rỗng do request dùng sai tenant header. Có thể kết luận service không có traffic?

**Đáp án:** Không. Sai tenant/permissions là read-path identity problem. Cần kiểm tra tenant, auth, labels và backend query logs.

### Câu 31 — So một triệu samples còn thiếu

Hai sources cùng phải đóng góp query nhưng một Store timeout. Có nên vẫn tính error budget trong lúc partial?

**Đáp án:** Nên từ chối coi kết quả partial là đầy đủ hoặc đánh dấu Unknown; có thể tính lại khi mọi nguồn phục hồi theo policy đã định nghĩa.

### Câu 32 — Khi nào incident được đóng?

Store Gateway vừa phục hồi, Grafana trả HTTP 200. Còn cần kiểm tra gì?

**Đáp án:** Xác minh không còn partial warnings ngoài chính sách, expected time ranges/blocks và canaries có đủ, remote lag được xử lý, alerts hoạt động, và reports tạo trong outage đã được đối soát.


## 19. Checklist thiết kế và nghiệm thu failure domains

### Kiến trúc và quyền sở hữu

- [ ] Có sơ đồ scrape path, local WAL/TSDB, remote write, receiver, query và alert path.
- [ ] Đã vẽ miền lỗi process, node, disk, AZ, region, network và shared dependencies.
- [ ] Hai Prometheus trong một HA group scrape **cùng expected target set** độc lập.
- [ ] Không nhầm sharding với replicated scraping.
- [ ] Mỗi Prometheus có TSDB/WAL writable path riêng, không multi-writer.
- [ ] Hai replicas nằm trên các nodes/failure domains phù hợp SLO.
- [ ] Mỗi replica có network reachability tới mọi target cần dự phòng.
- [ ] Xác định DNS, NAT, proxy, ingress, API discovery, secrets chung.
- [ ] Có owner cho các thành phần scrape, receiver, query và notification.
- [ ] Có chính sách rollout config/rules theo canary để tránh common-mode failure.
- [ ] Nếu sharding, mỗi shard có ít nhất hai replicas nếu cần HA.
- [ ] Mỗi shard HA có group ID riêng trên receiver cần HA tracker.

### Data semantics và completeness

- [ ] Phân biệt zero, missing, stale, delayed, query error và partial response.
- [ ] Hiểu `up==0` không tự phát hiện target đã bị drop khỏi discovery.
- [ ] Có inventory đáng tin để biết chính xác expected targets/services/clusters.
- [ ] So target identities/labels chứ không chỉ đếm số targets.
- [ ] Dùng `absent()` và `absent_over_time()` đúng selector và interval.
- [ ] Đã xét staleness markers và lookback window trong instant query.
- [ ] Không zero-fill một No data có thể do observability outage.
- [ ] Metrics quan trọng có completeness guard hoặc synthetic canary độc lập.
- [ ] Các global aggregates được tính từ đầy đủ shards/series bắt buộc.
- [ ] Có quy tắc xử lý Unknown/partial trong báo cáo SLO/error budget.
- [ ] Có khả năng đối soát cùng labels và time ranges trên local A/B/backend.

### HA data/query

- [ ] Cặp external labels chung cluster/group và khác replica ID.
- [ ] Không kỳ vọng external labels xuất hiện trong mọi local TSDB samples.
- [ ] Thanos/Mimir/backend được cấu hình đúng tên replica labels.
- [ ] Không dùng `sum without(replica)` làm HA dedup.
- [ ] Dùng load balancer với hiểu biết rằng nó không merge local TSDB histories.
- [ ] Có HA cho Querier/Query Frontend nếu read-path SLO yêu cầu.
- [ ] Theo dõi StoreAPI/Store Gateway reachability và object storage health.
- [ ] Biết queries nào cần recent ingesters/sidecars, queries nào cần historical blocks.
- [ ] Chính sách partial response của Thanos được định nghĩa rõ theo consumer.
- [ ] Backend/client có khả năng hiện/giám sát warnings và query errors.
- [ ] Mimir block consistency failures không bị biến thành số 0 giả.
- [ ] Synthetic query canary thực sự đọc data của các nguồn bắt buộc.
- [ ] Không coi `vector(1)` là kiểm chứng end-to-end storage completeness.
- [ ] Với Mimir HA tracker, hiểu elected replica và khoảng failover.
- [ ] Query range window phù hợp scrape interval và gaps khi failover.
- [ ] Có metric query freshness/latency/completeness ngoài tỷ lệ HTTP 200.
- [ ] Có RPO/RTO/SLO theo các miền lỗi khác nhau.

### Remote write và retention

- [ ] Theo dõi pending/retried/failed/dropped samples **theo sender/endpoint**.
- [ ] Biết pending shard queue không bằng tổng backlog WAL.
- [ ] Biết outage remote có thể cần catch-up lâu hơn outage duration.
- [ ] Có khả năng đo throughput dư `R_out-R_in`.
- [ ] Hiểu giới hạn WAL replay của sender/version đang dùng.
- [ ] Không coi local TSDB retention là lịch sử tự backfill remote.
- [ ] Có phương án backfill thực tế nếu RPO yêu cầu, không copy raw files tùy tiện.
- [ ] Receiver có ingest quota/capacity đủ cho burst và backlog catch-up.
- [ ] Credential/tenant/TLS của các remote streams được theo dõi và rotate an toàn.
- [ ] Object storage permissions, availability và recovery plan được kiểm tra.

### Alerting và vận hành

- [ ] A/B cùng đánh giá alerting rules tương đương khi là Prometheus server.
- [ ] Alert replica labels được normalize ở `alert_relabel_configs` nếu cần.
- [ ] Không xóa cluster/instance/severity labels cần định danh sự cố.
- [ ] Alertmanager HA peers nhận alerts từ Prometheus theo tài liệu.
- [ ] Chấp nhận khả năng duplicate notifications khi Alertmanager bị partition.
- [ ] Có monitor độc lập cho scraper liveness và coverage.
- [ ] Có monitors cho query frontend, Querier, StoreAPI, Gateway và object storage.
- [ ] Có cảnh báo khi mất một replica dù logical query vẫn khỏe (degraded HA).
- [ ] Mỗi replica đủ CPU/RAM/disk để scrape toàn bộ workload.
- [ ] Có headroom query concurrency khi traffic chuyển qua replica còn lại.
- [ ] Cardinality và scrape payload được kiểm soát từ ứng dụng/exporter.
- [ ] Đã kiểm thử failover A->B và B->A, không chỉ một chiều.
- [ ] Đã test receiver 503, StoreAPI timeout, query frontend failure trong lab.
- [ ] Đã test partial vs abort semantics và khả năng hiển thị warnings.
- [ ] Có runbook khoanh vùng write-path vs read-path vs notification-path.
- [ ] Không sửa/xóa WAL, chunks hay blocks đang chạy để chữa query gap.
- [ ] Sau incident, đối soát dữ liệu thiếu, trễ, mất thật và báo cáo đã bị ảnh hưởng.
- [ ] Chỉ đóng incident khi kết quả truy vấn **đúng và đủ** theo SLO chứ không chỉ HTTP 200.

**Ghi nhớ:** HA không chỉ là **hai Prometheus Pods hoặc một endpoint có load balancer**. Cần thiết kế sao cho một sự cố trong miền xác định không làm mất khả năng **thu thập, lưu, truy vấn hoặc gửi cảnh báo**. Dữ liệu bị thiếu khác số 0; query HTTP 200 khác query đầy đủ; còn một replica không có nghĩa HA đã khôi phục. Một giải pháp vận hành tốt phải có **bản đồ miền lỗi, replica identities đúng, dedup đúng tầng, giới hạn partial response, giám sát độc lập và diễn tập kèm RPO/RTO/SLO rõ ràng**.

## Tài liệu tham khảo

- [Prometheus — Querying basics: staleness, lookback và selectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL functions: absent, absent_over_time, timestamp](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL operators: vector matching, unless, aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Configuration: scrape, relabel, external_labels, alert_relabel](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Storage: TSDB/WAL và retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote write tuning: backpressure, shards và WAL](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Alertmanager: routing, grouping, deduplication](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus — Alertmanager High Availability: fail-open và gossip](https://prometheus.io/docs/alerting/latest/high_availability/)
- [Thanos — Query: StoreAPI, deduplication, partial response và timeouts](https://thanos.io/tip/components/query.md/)
- [Thanos — Store Gateway và dữ liệu block](https://thanos.io/tip/components/store.md/)
- [Grafana Mimir — Configure HA deduplication](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/)
- [Grafana Mimir — Querier: block consistency checking](https://grafana.com/docs/mimir/latest/references/architecture/components/querier/)
- [Grafana Mimir — Query Frontend: HA và scheduler](https://grafana.com/docs/mimir/latest/references/architecture/components/query-frontend/)
- [Grafana Mimir — Ingester: recent data/WAL và blocks](https://grafana.com/docs/mimir/latest/references/architecture/components/ingester/)
- [Kubernetes — Pod topology spread constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — StatefulSet và per-replica persistent storage](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
