# Đánh giá khả năng truy vấn, lưu giữ và khử trùng lặp của hệ thống nhận

## 1. Bài toán: endpoint remote write hoạt động chưa đủ để nghiệm thu

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics dạng chuỗi thời gian qua scrape, service discovery và relabeling, lưu vào TSDB và phục vụ PromQL, recording/alerting rules, Grafana. Khi dữ liệu cần được lưu lâu hơn, tập trung từ nhiều cluster hoặc được khai thác qua một dịch vụ chung, hệ thống thường sử dụng **remote write** gửi samples tới một hệ thống nhận (*receiver*).

Hãy xét kiến trúc có hai Prometheus ở production:

```text
prometheus-a ──remote_write──┐
                             ├──> metrics receiver / long-term backend
prometheus-b ──remote_write──┘
                                      │
                                      └──> Query API ──> Grafana / rules / clients
```

Cả hai sender báo remote write thành công. Nhưng điều đó **chưa trả lời được** ba câu hỏi cốt lõi:

1. **Truy vấn (*queryability*):** dữ liệu nhận có đọc được bằng PromQL, qua giao diện nào, có đầy đủ labels, timestamps, metric types và phân phối độ trễ không? Query mới và query lịch sử có cùng độ chính xác?
2. **Lưu giữ (*retention/durability*):** dữ liệu còn đọc được trong bao lâu, ở lớp hot và long-term storage nào? Khi sender dừng, receiver restart, object store gián đoạn hoặc compactor lỗi, dữ liệu có tồn tại đúng chính sách không?
3. **Khử trùng lặp (*deduplication*):** hai Prometheus **cùng scrape một workload** có bị tính thành hai lần traffic? Nếu một replica chết, đường query có tiếp nối chính xác mà không bỏ sót hoặc nối sai series không?

Một receiver có thể **nhận được bytes nhưng không cung cấp PromQL query API**; một query layer có thể hiển thị dữ liệu nhưng không có retention đáp ứng 90 ngày; một hệ thống có retention tốt lại trả **QPS gấp đôi** vì chưa cấu hình replica dedup. Ba khía cạnh phải được kiểm thử riêng, không đánh giá bằng duy nhất HTTP 2xx của remote write.

### 1.1. Kết quả học tập

Sau bài thuộc chương **Lưu trữ từ xa**, người học có thể:

- Phân biệt **sender**, **receiver**, **ingestion**, **query frontend/querier**, **TSDB/blocks/object storage**, **compactor**, **HA replica** và **tenant**.
- Xác minh remote write từ WAL/queue qua network tới backend, nhưng **không nhầm ACK với khả năng query hoặc lưu giữ**.
- Xây test PromQL thực tế cho **instant/range queries, metric labels, counters, classic/native histograms, exemplars, staleness, downsampling** tùy nhu cầu.
- Phân biệt **HA ingestion dedup** (chọn một sender) với **query-time dedup** (gộp các series từ nhiều replicas khi đọc).
- Kiểm tra retention local và long-term, hiệu lực compaction, bucket/object lifecycle, khôi phục và phạm vi bản sao.
- Đọc các chỉ số lag/failed samples/retries, lập runbook khi dữ liệu thiếu, lệch, nhân đôi hoặc già đi.
- Viết biên bản nghiệm thu có **bằng chứng, pass/fail, SLO, giới hạn và điều kiện sản phẩm**.

**Ranh giới:** đây là bài đánh giá hệ thống nhận remote storage, không giả định mọi sản phẩm có cùng API hoặc flags. Các lệnh dùng URL và tenant giả lập; không gửi remote write, xóa dữ liệu, thay retention hay bật chức năng HA trên production khi chưa được cấp quyền.

## 2. Mô hình kiến trúc: nhận, lưu, truy vấn là các đường khác nhau

```mermaid
flowchart LR
    S1["Prometheus A<br/>scrape + WAL"] --> Q1["remote_write<br/>queue/shards"]
    S2["Prometheus B<br/>scrape + WAL"] --> Q2["remote_write<br/>queue/shards"]
    Q1 --> W["Receiver / Distributor<br/>validate, rate limit, tenant"]
    Q2 --> W
    W --> I["Ingesters / local TSDB<br/>hot data"]
    I --> C["Block upload / compactor"]
    C --> O["Object storage<br/>long-term blocks"]
    I --> R["Query service<br/>querier/frontend"]
    O --> R
    R --> G["Grafana, API clients<br/>recording/alerting"]
    D["HA dedup policy"] -.-> W
    D -.-> R
    T["Retention policy"] -.-> I
    T -.-> O
```

Đây là **sơ đồ chức năng**, không mô tả một sản phẩm cụ thể. Ví dụ Grafana Mimir có distributor, ingester, query-frontend, querier, store-gateway và compactor; Thanos Receive kết hợp receiver với hashring/object storage, còn Thanos Querier làm nhiệm vụ truy vấn nhiều StoreAPI. **Không suy rằng mọi receiver đều có các thành phần hoặc đường giao tiếp giống sơ đồ**.

### 2.1. Các thuật ngữ dễ nhầm

| Thuật ngữ | Chức năng | Điều không được suy ra |
| --- | --- | --- |
| **Sender** | Prometheus hoặc agent gửi remote write | Sender không quyết định retention của backend nhận |
| **Receiver/ingest API** | Nhận, xác thực, kiểm tra và lưu/đẩy tiếp dữ liệu | Endpoint nhận dữ liệu không nhất thiết có PromQL read API |
| **HTTP ACK** | Receiver trả HTTP success cho request | Không tự đảm bảo dữ liệu đã tới object store hay tồn tại vĩnh viễn |
| **Query frontend/querier** | Nhận PromQL, tìm nguồn dữ liệu, thực thi hoặc điều phối query | Không mặc định tất cả blocks đều query được nếu StoreAPI/lớp metadata lỗi |
| **Hot storage/ingester** | Dữ liệu gần hiện tại, thường truy vấn nhanh | Không tự đảm bảo dữ liệu 90 ngày trước |
| **Object storage** | Lưu blocks dài hạn | Object còn trong bucket chưa chắc đã được query layer phát hiện |
| **Compactor** | Hợp nhất blocks, xử lý retention, có thể downsample | Compaction không đồng nghĩa khử trùng lặp hai sender HA |
| **HA replicas** | Hai hoặc nhiều Prometheus scrape cùng targets để dự phòng | Nhân đôi samples có thể làm sai tổng nếu dedup thiếu |
| **Tenant** | Ranh giới định danh/quyền/hạn mức dữ liệu | Nhãn `tenant` thông thường không nhất thiết thay thế authentication/tenant identity |

### 2.2. Ba tuyến cần kiểm chứng

**Tuyến ghi:**

```text
scrape → Prometheus WAL → remote-write shards → HTTPS → receiver → ACK
```

**Tuyến đọc:**

```text
Grafana/PromQL → query API → recent ingesters / historical blocks → result
```

**Tuyến quản trị lịch sử:**

```text
block creation/upload → compaction/downsampling → retention → deletion
```

Tắc nghẽn hoặc lỗi trên một tuyến không nhất thiết gây lỗi giống hệt ở tuyến còn lại. Chẳng hạn exporter vẫn được sender scrape, local Prometheus vẫn có data, nhưng receiver lag 20 phút. Hoặc receiver đã ACK nhiều tuần nhưng compactor chưa hoạt động nên lịch sử không được duy trì đúng policy.

### 2.3. Câu hỏi nên hỏi trước khi chọn sản phẩm

Một bộ câu hỏi kiểm tra nhà cung cấp/backend:

1. Ingest **Prometheus Remote Write v1, v2** nào? Hỗ trợ float, classic/native histograms, exemplars, metric metadata, created timestamps ra sao?
2. Expose **Prometheus-compatible HTTP query API** trực tiếp hay phải dùng querier/read gateway riêng?
3. Query gần hiện tại có **read-after-write lag** bao lâu và có bảo đảm consistency nào?
4. Retention local/hot và object storage đặt ở đâu? Compactor có thực thi được và có giám sát lỗi?
5. Dedup ở **lúc ghi** hay **lúc truy vấn**? Dùng những labels nào để phân biệt HA replicas?
6. Có ràng buộc cluster/tenant, partial responses, data residency, encryption và backup?
7. Có cung cấp metrics/logs để đối chiếu samples gửi/nhận/trả về, lỗi 4xx/429/5xx, queue lag và chi phí?

Nếu nhà cung cấp chỉ chứng minh một endpoint `/api/v1/write` trả 2xx, **chưa đủ điều kiện nghiệm thu**.

## 3. Khung đánh giá: một bảng năng lực và ba cổng nghiệm thu

Định nghĩa ba cổng:

| Cổng | Điều kiện tối thiểu | Bằng chứng |
| --- | --- | --- |
| **Q — Queryable** | Truy vấn được dữ liệu canary theo đúng scope/nhãn/timestamp, bằng API và biểu thức cần dùng | PromQL responses, HTTP status, so local với remote |
| **R — Retained** | Đáp ứng thời hạn lưu giữ và độ phân giải cho recent/historical data; có quy trình xử lý hỏng block/restore | Query ở các tuổi dữ liệu, cấu hình retention, compactor/storage metrics, test phục hồi |
| **D — Deduplicated** | HA replicas không làm double count; failover không tạo gaps ngoài ngân sách chấp nhận | Query dedup on/off khi khả dụng, label checks, controlled replica failover |

**Chỉ đánh dấu đạt toàn bộ khi Q, R và D đều PASS theo yêu cầu hệ thống.** Nếu một backend không cần HA dedup vì mỗi sender thu thập **dữ liệu khác nhau**, cổng D có thể là **N/A có giải thích** chứ không tự gán PASS.

### 3.1. Chia độ ưu tiên yêu cầu

| Mức | Nhóm yêu cầu | Ví dụ |
| --- | --- | --- |
| **P0 — bắt buộc** | Không mất/sai dữ liệu, tenant isolation, correct counters, retention hợp đồng, không double count HA | Production SLO dashboards và alerts |
| **P1 — quan trọng** | p95 query latency, read-after-write lag, native hist/exemplar nếu ứng dụng dùng | Điều tra sự cố, capacity planning |
| **P2 — tùy chọn** | Downsampling nhiều resolution, advanced APIs, dashboard tiện dụng | Lịch sử nhiều năm và exploratory analysis |

Không hợp lý khi backend trượt P0 “HA QPS không được nhân đôi” nhưng vẫn được chọn chỉ vì panel load nhanh. Cũng không hợp lý ép một hệ thống chỉ cần 7 ngày metrics float phải hỗ trợ mọi tính năng dài hạn ở mức bắt buộc.

### 3.2. Thước đo có thể dùng trong nghiệm thu

- **Freshness lag**: chênh lệch giữa timestamp mới nhất đã ghi ở nguồn và timestamp mới nhất query được từ receiver.
- **Read availability**: tỷ lệ queries hợp lệ trả thành công trên tập tình huống và thời gian được định nghĩa.
- **Query correctness**: label sets, giá trị counters, rates, histograms và tổng theo service có khớp baseline trong sai số cho phép?
- **Retention coverage**: mốc lịch sử lâu nhất còn query được, phân biệt raw và downsampled.
- **HA dedup factor**: tổng số liệu sau dedup so với một nguồn baseline/counter mong đợi.
- **Failure recovery**: mất bao lâu để dữ liệu xuất hiện lại sau sender/receiver restart hoặc một replica failover?
- **Cost & capacity**: số active series, bytes stored, read/write QPS, query p95, network egress, cardinality limits.

Các ngưỡng số cụ thể phải lấy từ SLO và yêu cầu doanh nghiệp, không mặc định một con số áp dụng cho mọi backend.

## 4. Đối chiếu các kiểu hệ thống nhận phổ biến

Không nên xếp hạng “remote write receiver” bằng tên sản phẩm mà không biết **kiến trúc triển khai**. Một sản phẩm có thể có đủ khả năng khi chạy đủ thành phần, nhưng endpoint ingest riêng lẻ không trả được query.

| Kiểu triển khai | Nhận remote write | Đường query | Retention | HA dedup cần kiểm tra |
| --- | --- | --- | --- | --- |
| **Prometheus server bật remote-write receiver** | Có, khi bật cấu hình/cờ phù hợp | Chính HTTP API của Prometheus | Local TSDB retention | Không được tự giả định có HA dedup giữa hai senders |
| **Thanos Receive + Thanos Query/Store** | Thanos Receive xử lý ingest, có thể dùng hashring | Thanos Querier truy cập Receive/Store/Sidecar theo StoreAPI | Local Receive TSDB và long-term bucket qua Compactor | Thanos Querier gộp replicas theo nhãn được cấu hình; kiểm tra có bật đúng |
| **Grafana Mimir đầy đủ các components** | Distributors/ingest path nhận write | Query-frontend/querier và các nguồn ingester/store-gateway | Object store; compactor quản retention | HA tracker ở distributor khi được bật và thiết lập đúng cluster/replica labels |
| **Remote-write-compatible managed/backend khác** | Theo hợp đồng ingest của dịch vụ | Theo tài liệu query API/adapter | Theo gói, tenant, chính sách lưu giữ | Theo cơ chế và cấu hình của provider, cần tự kiểm chứng |

### 4.1. Prometheus làm receiver: trường hợp đặc biệt

Prometheus có endpoint remote-write receiver khi được cấu hình đúng, nhưng tài liệu chính thức nêu rằng đây **không phải cách ingest hiệu quả cho dữ liệu khối lượng lớn**; chỉ nên sử dụng thận trọng trong trường hợp phù hợp. Việc gửi samples vào một Prometheus khác **không tự biến nó thành hệ thống long-term, multi-tenant, HA-deduplicating**.

Đừng sử dụng Prometheus receiver làm bằng chứng rằng mọi backend nói “Prometheus-compatible write API” sẽ cung cấp full PromQL, retention hay dedup giống Prometheus.

### 4.2. Thanos Receive: ghi và đọc là hai vai trò tách biệt

Thanos Receive nhận dữ liệu, có thể phân phối qua hashring và lưu vào local TSDB trước khi xuất blocks lên object storage. Thanos Query/Querier phục vụ Prometheus-compatible query API trên tập StoreAPIs được cấu hình.

- **Receiver replication/hashring** nhằm phân phối và tăng khả năng chịu lỗi ghi, không đồng nghĩa HA **scrape** dedup của hai Prometheus.
- **Query dedup** cần xác định đúng nhãn replica và bật cơ chế phù hợp của Thanos Querier.
- **Thanos Compactor retention** trên bucket là chính sách riêng, không tự đồng nhất với local retention của Thanos Receive.
- Query từ Receive nóng và từ object store lịch sử có thể khác độ trễ, đường đi và độ phân giải.

### 4.3. Grafana Mimir: HA tracker là một chính sách có điều kiện

Grafana Mimir hỗ trợ HA dedup tại **distributor** qua HA tracker, dựa trên cặp **cluster label + replica label** và cơ chế chọn leader. Khi chức năng được bật:

- Mỗi cặp HA trong tenant cần nhãn cluster **giống nhau**, replica **khác nhau**.
- Replica đang được bầu làm leader được ingest; dữ liệu từ replica không được bầu có thể bị bỏ qua một cách có chủ đích.
- Khi leader không còn gửi trong thời gian failover, Mimir có thể chọn replica khác.
- Nhãn replica được bỏ ở ingest theo cơ chế HA tracker; cluster label được giữ.
- Nếu thiếu nhãn HA hoặc cấu hình không đúng, đừng mặc định backend sẽ khử trùng lặp.

**Đáng chú ý:** tài liệu Mimir mô tả HTTP `202 Accepted` với thông báo replica không được chọn là một hành vi **dedup có chủ đích**, không nhất thiết là lỗi mất dữ liệu. Vì thế không đếm “mọi request remote write 2xx” là “mọi sample đã được lưu” khi HA dedup bật.

### 4.4. Bảng quyết định sơ bộ

| Nhu cầu | Điểm bắt buộc cần thử |
| --- | --- |
| Một lab khối lượng thấp | Prometheus receiver có thể đủ nếu query/retention đáp ứng, không giả định scale lớn |
| HA scrape hai replicas | Cấu hình HA tracker hoặc query-time dedup đúng với backend |
| Multi-tenant production | Authentication, tenant routing, quotas, isolation trong cả write/read paths |
| Lưu 6–24 tháng | Bucket/object storage, compactor retention, query lịch sử và cost |
| Query 30 ngày trên hàng triệu series | Query frontend/caching/split/shard khi kiến trúc hỗ trợ; đánh giá p95 và partial responses |
| Native histogram/metadata | Negotiation remote write v2/v1 và kiểm chứng query/exposition thực tế |

Kết luận ở mục này là **các kịch bản cần kiểm tra**, không phải khẳng định sản phẩm A luôn tốt hơn sản phẩm B.

## 5. Kiểm tra hợp đồng remote write trước khi nói về truy vấn

Prometheus sender đọc samples từ WAL, chuyển qua remote-write queues/shards, rồi gửi HTTP tới URL được cấu hình. Remote write là **đường đẩy dữ liệu** và có hợp đồng encoding riêng; không phải PromQL API.

### 5.1. Cấu hình sender minh họa

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east
    replica: a

remote_write:
  - url: https://metrics-receiver.example.org/api/v1/push
    remote_timeout: 30s
    queue_config:
      min_shards: 1
      max_shards: 10
      capacity: 10000
      max_samples_per_send: 2000
```

Đây là **cấu hình minh họa**, không phải endpoint thật hay mặc định đúng cho mọi receiver. Đường URL nhận phụ thuộc sản phẩm; một backend có thể dùng `/api/v1/push`, backend khác dùng `/api/v1/write` hoặc đường riêng. Phải đối chiếu **tài liệu provider và đúng phiên bản**.

Mẫu trên chưa bao gồm TLS, authorization, proxy, tenant header và credentials; bản production phải có chính sách xác thực, secret management và quyền tương ứng. Không copy URL mẫu rồi đưa dữ liệu nội bộ tới domain không được phép.

### 5.2. External labels ảnh hưởng dữ liệu gửi đi

Trong Prometheus, `global.external_labels` được dùng khi giao tiếp với hệ thống ngoài như remote write, giúp phân biệt cluster và replica. Vì vậy:

```text
Sender A: cluster="prod-east", replica="a"
Sender B: cluster="prod-east", replica="b"
```

có thể tạo hai label sets khác nhau cho cùng workload. Một query từ **local Prometheus** có thể không hiển thị external labels theo cách bạn kỳ vọng ở dữ liệu local, trong khi dữ liệu remote có; phải xem **label set ở receiver**, không chỉ ở sender local.

**Không được loại bỏ bừa nhãn `cluster`**: nếu hai clusters cùng có `job/instance`, khử trùng lặp theo tên replica có thể làm chúng bị nhập thành một. Khi cần HA dedup, giữ nhãn định danh cluster/tenant và chỉ coi **replica label** là dimension cần bỏ/gộp theo chính sách.

### 5.3. Write relabeling nằm trước receiver

Prometheus cấu hình `write_relabel_configs` trên remote-write destination **sau khi external labels được thêm**. Ví dụ giới hạn chỉ gửi job checkout:

```yaml
remote_write:
  - url: https://metrics-receiver.example.org/api/v1/push
    write_relabel_configs:
      - source_labels: [job]
        regex: checkout
        action: keep
```

Khi đó:

- Local Prometheus vẫn có thể chứa jobs khác.
- Receiver **không thể query những jobs bị loại**, vì chúng chưa từng được remote write gửi tới.
- Một query remote rỗng không nhất thiết là receiver làm rơi dữ liệu; có thể là **policy ở sender**.

Đừng so tổng series/samples local và remote theo tỷ lệ 1:1 nếu đã áp dụng write relabeling, HA dedup, ingestion limits hoặc chính sách dropping khác.

### 5.4. Remote Write 1.0 và 2.0

| Tiêu chí | Remote Write 1.0 | Remote Write 2.0 |
| --- | --- | --- |
| Mục tiêu | Gửi samples qua HTTP/protobuf/Snappy | Hợp đồng mới cải thiện biểu diễn và hiệu quả |
| Message cơ bản | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Float samples | Có | Có |
| Native histogram | Phụ thuộc hỗ trợ và mở rộng của sender/receiver | Có biểu diễn được định nghĩa trong giao thức |
| Metadata, created timestamp, exemplars | Không được bảo đảm đầy đủ trong spec v1 | Được thiết kế để gửi nhất quán cùng time series khi có |
| Tương thích nhận | Rộng nhưng vẫn phải test producer/receiver | Cần xác nhận receiver hiểu message v2; không tự suy từ v1 |

**Quan trọng về phiên bản:** trong tài liệu Prometheus được đối chiếu, Remote Write 2.0 vẫn có nhãn **experimental** trong specification; trạng thái và defaults có thể thay đổi giữa releases. Không tự chuyển `protobuf_message` sang v2 trên production nếu receiver chưa được xác nhận hỗ trợ.

Một receiver có thể báo 2xx nhưng **không cung cấp đầy đủ các tính năng đọc** như native histogram PromQL hoặc exemplars; giao thức ghi có thông tin là một điều, read path bảo toàn và trả dữ liệu đó là điều khác.

### 5.5. Không nhầm status 2xx với “mọi sample được lưu”

Với remote write:

- HTTP 2xx thường báo request được xử lý theo hợp đồng backend; mức durability cụ thể phụ thuộc commit/replication policy.
- Một backend HA dedup có thể chủ động **bỏ samples của non-leader replica** và vẫn trả status thành công.
- Một số backend có chính sách **partial ingestion** hoặc giới hạn series; cần đọc protocol headers/response/metrics.
- HTTP 400 có thể chỉ ra request không hợp lệ, credentials/tenant/labels không phù hợp; retry vô hạn không giúp.
- HTTP 429/5xx cần xử lý theo **quy tắc retry, backoff và cấu hình sender**, không đơn giản đánh dấu toàn bộ dữ liệu đã mất.

Theo Remote Write 2.0, response có thể bao gồm các headers đếm samples/histograms/exemplars được ghi, giúp client đối chiếu số nhận thực tế. Việc có và diễn giải headers phải theo **phiên bản giao thức và backend**, không mặc định v1 cũng cung cấp chúng.

## 6. Độ bền đường ghi: WAL, hàng đợi và sự cố receiver

Prometheus đọc dữ liệu từ **WAL** cho remote-write queue, chia thành shards để gửi. Receiver có thể chậm hoặc gián đoạn, khiến backlog xuất hiện.

```mermaid
flowchart LR
    W["Prometheus WAL"] --> Q["Remote-write queues<br/>shards + retry"]
    Q -->|HTTP requests| R["Receiver"]
    R -->|ACK / errors| Q
    R --> S["Ingest / durable storage"]
    L["Queue lag / pending"] -.-> Q
    X["Outage dài hơn<br/>khả năng replay WAL"] -.-> W
```

### 6.1. Backpressure và rủi ro mất dữ liệu

Tài liệu remote-write tuning của Prometheus mô tả: khi queue shard đầy, tiến trình đọc WAL để gửi remote có thể bị chặn; khi receiver phục hồi, sender retry và bắt kịp. Tuy nhiên WAL không được giữ vô hạn chỉ để phục vụ remote write.

Tài liệu ghi nhận với vận hành điển hình, nếu remote endpoint ngừng hoạt động **quá khoảng hai giờ**, WAL có thể bị compact/truncate khiến những samples chưa kịp gửi không còn khả dụng để replay. Đây **không phải cam kết cứng “2h luôn an toàn”**. Window thực tế phụ thuộc sender, tốc độ ingest, WAL, cấu hình và tình trạng hệ thống.

Khi đánh giá retention, phải tách:

1. **Local sender retention** — dữ liệu local trong Prometheus TSDB.
2. **Remote-write replay window** — khoảng samples còn có thể gửi lại từ WAL.
3. **Receiver storage retention** — thời hạn dữ liệu đã nhận còn lưu.

Ba khoảng này **không thay thế cho nhau**.

### 6.2. Những metrics nên kiểm tra tại sender

Prometheus remote write cung cấp các metrics để quan sát. Trong một bản cụ thể, tên có thể khác theo release; hãy xác minh qua `/metrics`. Những metric thường gặp:

```promql
prometheus_remote_storage_samples_pending
```

Cho biết số samples đang chờ gửi ở remote-write queue. Tăng liên tục là một tín hiệu backlog; không phải bằng chứng duy nhất về mất dữ liệu.

```promql
prometheus_remote_storage_samples_failed_total
```

Theo dõi samples gửi thất bại; cần đọc cùng `retried_samples_total`/logs và phân biệt lỗi cuối cùng với những lần retry, theo metric semantics thực tế.

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
```

hoặc các series timestamp tương ứng đang được exporter phiên bản đó công bố, để ước lượng freshness. **Không hard-code một metric timestamp chưa xác minh**: tên/labels có thể đổi; cần kiểm tra `/metrics` và docs phiên bản.

### 6.3. Freshness lag: đo điều gì?

Một mô hình đơn giản:

```text
sender newest sample timestamp = Ts
receiver newest queryable sample timestamp = Tr

observable freshness lag ≈ Ts - Tr
```

Nếu hai bên query qua API không đồng bộ, cần ghi đúng **thời điểm lấy mẫu**, tránh tạo “lag âm” do race hoặc clock skew. Chênh lệch timestamp không bao gồm toàn bộ độ trễ hiển thị ở Grafana nếu query cache hoặc dashboard refresh chậm.

**Ví dụ mô phỏng:** sender có mẫu lúc 10:03:00, receiver chỉ query được tới 10:01:30, thì `lag≈90s`. Khi tăng queue lag, điều tra queue, network, receiver ingest capacity và query visibility. Một receiver HTTP ACK chậm có thể làm sender queues tăng mà local Prometheus vẫn tiếp tục hiển thị dữ liệu mới.

### 6.4. Giới hạn cửa sổ mất kết nối khi nghiệm thu

Một kế hoạch test cần nêu:

| Mốc | Kịch bản | Bằng chứng |
| --- | --- | --- |
| T0 | Sender/receiver bình thường | Lag baseline, failed/retried, query correctness |
| T1 | Mạng receiver chậm/gián đoạn có kiểm soát trong **lab** | Queue pending tăng, errors/retries xuất hiện |
| T2 | Receiver phục hồi | Pending giảm, query mẫu mới và khoảng gap |
| T3 | So dữ liệu với baseline sau catch-up | Không mất samples ngoài điều kiện đã công bố |

Không thực hiện tắt mạng production để hoàn thành bài. Trường hợp kiểm thử outage kéo dài vượt giới hạn replay phải chạy **trên hệ thống thử nghiệm có thể mất dữ liệu**, đồng thời đo khả năng khôi phục từ local TSDB/backup hoặc backfill được provider hỗ trợ.

## 7. Nghiệm thu khả năng truy vấn: từ một sample đến PromQL thực tế

Để đánh giá receiver, không chỉ kiểm tra “Grafana đã có line”. Phải xem **query API của read path** và tính đúng của dữ liệu được trả.

### 7.1. Xác định endpoint truy vấn đúng

Trong các backend tương thích Prometheus HTTP API, các endpoints cơ bản:

```http
GET /api/v1/query
GET /api/v1/query_range
GET /api/v1/labels
GET /api/v1/label/<label_name>/values
GET /api/v1/series
```

Có thể nằm ở **query frontend** hoặc **querier**, không nhất thiết trên cùng host/port với receiver nhận remote write. Nhiều backend có đường dẫn và tenant/auth headers riêng; không suy rằng cứ ghi vào `/api/v1/push` sẽ query ở `/api/v1/push/api/v1/query`.

**Bước đầu tiên:** lấy từ nhà cung cấp hai URL độc lập:

```text
write_endpoint = https://write.example.org/api/v1/push
read_endpoint  = https://query.example.org
```

Đây là tên miền minh họa, **không phải máy chủ hoạt động thật**. Với Mimir, read API thường đi qua query-frontend hoặc gateway; với Thanos, read qua Thanos Querier; với Prometheus receiver thì có thể dùng HTTP query API của Prometheus ấy.

### 7.2. Test 1 — Instant query với canary có phạm vi

Giả sử test fixture có gauge:

```text
remote_receiver_canary{
  test_id="rw012-lab",
  cluster="test-east",
  service="checkout",
  instance="checkout-a:8080"
}
```

Kết quả chỉ tồn tại khi một exporter/test sender **thực sự** tạo metric này và remote write đã gửi tới backend. Không coi metric trên là metric chuẩn được mọi Prometheus tự cung cấp.

Ví dụ read-only:

```bash
curl -fsS -G \
  'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}' \
  | jq '{status: .status, resultType: .data.resultType, result: .data.result}'
```

Khi có backend thật, phải bổ sung TLS, authentication và tenant headers qua cơ chế được phê duyệt; không nhúng bearer token vào URL/tài liệu.

Kiểm tra:

1. `status="success"` nhưng `result=[]` có nghĩa **không có series tại thời điểm đánh giá**, chưa chứng minh receiver lỗi.
2. `value` của một gauge phải có cấu trúc timestamp/value phù hợp, không nhầm nó với query trả scalar.
3. Label `cluster/service/instance/test_id` có giữ đúng không?
4. Có label `replica` hay backend đã loại bỏ theo HA policy?
5. Sample timestamp có hợp lý so clock của sender và scrape interval không?

**Lưu ý:** instant query sử dụng lookback/staleness. Một sample 2 phút trước có thể được chọn khi đánh giá hiện tại nếu vẫn nằm trong lookback, nên một dòng được trả **không chứng minh freshness tức thời**. Cần kiểm tra sample timestamp.

### 7.3. Test 2 — Range query và độ phủ samples

```bash
curl -fsS -G \
  'https://query.example.org/api/v1/query_range' \
  --data-urlencode 'query=remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  --data-urlencode 'step=60s' \
  | jq '{status: .status, resultType: .data.resultType, series: (.data.result|length)}'
```

Thời gian trong ví dụ phải được **thay bằng khoảng có dữ liệu test thực sự**. Với range 1 giờ, step 60 giây, có `floor(3600/60)+1=61` mốc đánh giá lý thuyết; số điểm thực tế có thể ít hơn vì gaps/staleness.

Nếu muốn đo samples tồn tại **thật sự trong một khoảng**, đừng chỉ đếm các điểm interpolated/lookback từ instant selector ở từng step. Dùng range functions hoặc đọc timestamps raw samples, chẳng hạn:

```promql
count_over_time(
  remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}[10m]
)
```

Tại thời điểm t, biểu thức này đếm các samples trong 10 phút trước t; vector có thể rỗng khi không có samples, không nhất thiết bằng 0.

### 7.4. Test 3 — Query counter và tính toán rates

Một counter thử nghiệm:

```text
receiver_test_requests_total{
  test_id="rw012-lab",
  cluster="test-east",
  service="checkout",
  instance="checkout-a:8080"
}
```

Trên sender và read backend, so cùng biểu thức/timestamp:

```promql
sum by (cluster, service) (
  rate(receiver_test_requests_total{
    test_id="rw012-lab",
    cluster="test-east"
  }[5m])
)
```

Khác biệt có thể xuất hiện do:

- Hai replicas gửi cùng metric nhưng remote chưa dedup, làm tổng tăng gần 2 lần.
- Sender local có/không có `external_labels` khi query, dẫn đến khác selector.
- Scrape timestamps không trùng hoàn toàn hoặc có missed scrapes.
- Sender và receiver có freshness lag, khiến cửa sổ 5 phút chứa những mẫu khác nhau.
- Receiver hỗ trợ out-of-order/duplicate samples khác theo config.

**So tại cùng evaluation timestamp, cùng range và quy tắc dedup**; đừng so một local query lúc 10:00 và remote query lúc 10:05 rồi quy mọi khác biệt cho receiver.

### 7.5. Test 4 — Metadata, metric type và series labels

Những endpoints metadata giúp xác định:

```bash
curl -fsS -G 'https://query.example.org/api/v1/series' \
  --data-urlencode 'match[]=receiver_test_requests_total{test_id="rw012-lab"}' \
  | jq '.data'
```

Một backend có thể cung cấp `/series`/`/labels` nhưng không có đầy đủ `/metadata`; hoặc Remote Write v1 không chuyển metric metadata như sender mong đợi. Vì vậy **không đồng nhất truy vấn sample với khả năng phục hồi TYPE/HELP/UNIT**.

Nếu ứng dụng cần hiển thị metadata, thí nghiệm phải yêu cầu riêng: tên metric, type, help, unit, created timestamps, exemplars, tương thích Remote Write v1/v2. Không “tự chữa” missing metadata bằng cách giả định mọi metric đuôi `_total` chắc chắn có đúng type hoặc mô tả.

### 7.6. Test 5 — Classic histogram và native histogram

Với classic histogram có buckets đồng nhất:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster="test-east",
      service="checkout"
    }[5m])
  )
)
```

Xác minh:

- Series `_bucket{le=...}`, `_sum`, `_count` đều được nhận nếu exporter gửi classic histogram.
- Nhãn `le` không bị write relabeling/receiver loại bỏ.
- Các buckets tương thích và được tổng hợp **trước khi tính p95**.
- Nếu có hai HA replicas chưa dedup, tổng bucket counts có thể bị nhân đôi; p95 có thể vẫn xấp xỉ giống nhưng **request volume/SLO count sai**.

Với **native histogram**, query thường dùng histogram sample trực tiếp:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service) (
    rate(http_request_duration_seconds{
      cluster="test-east",
      service="checkout"
    }[5m])
  )
)
```

Chỉ thử khi exporter, sender, giao thức remote write, receiver, TSDB và query engine **đều hỗ trợ native histogram**. Không coi câu query native luôn có metric ở mọi môi trường. Ngoài ra, cần chú ý các hành vi riêng khi mix float/histogram samples, schema/aggregation và warnings.

### 7.7. Test 6 — Staleness, restart, out-of-order và duplicate samples

Một receiver không chỉ cần đọc mẫu trong tình huống lý tưởng:

- Khi một target rời discovery, series không nên bị hiểu là “còn khỏe” mãi mãi.
- Khi sender restart, dữ liệu từ WAL replay có thể đến muộn; receiver cần xử lý theo chính sách out-of-order/duplicate timestamps đã công bố.
- Một số backend cho phép **out-of-order ingestion** trong cửa sổ định trước, số khác từ chối. Không đưa ra bảo đảm không mất dữ liệu nếu chưa thử.
- Với hai HA replicas, timestamp không hoàn toàn trùng là bình thường; dedup cần dựa vào nhãn/cơ chế đúng, không dựa vào giả định mọi sample có timestamp bằng nhau.
- Metric counter reset cần được tính toán đúng sau failover; kiểm tra `rate()`/`increase()` bằng tập dữ liệu có reset có kiểm soát.

**Tiêu chí cổng Q:** receiver phải phục vụ **đúng những API/types/semantics cần thiết**, có bằng chứng query trên dữ liệu mới/lịch sử, và không có phép gộp sai scope.

## 8. Query latency, consistency và partial responses

### 8.1. Query latency là thuộc tính của toàn read path

Với long-term metrics, một truy vấn có thể đi qua:

```text
Grafana → query frontend/querier → ingesters (dữ liệu mới)
                               → store gateways/object store (dữ liệu cũ)
                               → merge/aggregate → JSON response
```

Một receiver ingest nhanh không nhất thiết query lịch sử nhanh. Cần test:

| Loại truy vấn | Khoảng | Mục tiêu |
| --- | --- | --- |
| Instant `up`/canary | 1 thời điểm gần hiện tại | Freshness và latency cơ bản |
| Rate service | 5m hoặc 1h | Kiểm tra nhiều series và counter resets |
| p95 histogram | 5m–1h | Khả năng đọc bucket/native histogram |
| Trend 7d | Step đủ thưa | Đọc nhiều blocks và tính toán PromQL |
| Trend 90d/180d | Step theo resolution đã chọn | Store gateways, compaction, downsampling, retention |
| Hẹp theo tenant/cluster | Số series ít | Isolation/scope và query planner |
| Rộng trên nhiều services | Số series nhiều nhưng giới hạn trong lab | Query limits, sharding/caching, warnings |

Ghi cùng query/time range/step cho mọi lần đo, so **p50, p95, timeout, error rate, queue time, response completeness**. Đừng tối ưu bằng cách tự giảm step đến mức bỏ sót outage quan trọng.

### 8.2. Read-after-write không luôn là read-your-writes tức thời

Một receiver có thể trả ACK sau khi ghi vào ingester/hàng đợi nhưng read path có cache, ingestion buffers, replication hoặc metadata discovery trễ. Kiểm tra:

1. Sample có xuất hiện trong query sau ACK bao lâu?
2. Query qua ingress/API gateway có cùng tenant/headers với write không?
3. Query gần hiện tại có đọc từ ingesters hay chỉ object store?
4. Có cache trả kết quả cũ? Có cơ chế consistency tùy backend/phiên bản không?
5. Nếu recorder/alert rule cần dữ liệu ngay, độ trễ này có ảnh hưởng tới SLO không?

Một số phiên bản/backend có cơ chế consistency mạnh hơn cho read path; **không mặc định tất cả remote storages cung cấp linearizable reads** chỉ vì hỗ trợ Prometheus HTTP API.

### 8.3. Partial response: availability đánh đổi completeness

Với Thanos Querier, khi một StoreAPI không sẵn sàng hoặc chậm, một số cấu hình có thể trả **partial response** kèm warnings thay vì fail toàn query. Khi đó:

```text
HTTP 200 + JSON result + warnings
```

có thể **chỉ là dữ liệu từ những stores còn trả lời**, không phải toàn bộ quần thể.

Trong những dashboard tổng quan/alerting quan trọng, một kết quả thiếu cluster nhưng vẫn có giá trị có thể nguy hiểm hơn một query báo lỗi. Cần xác định policy:

- Với dữ liệu phục vụ quyết định bắt buộc đầy đủ, ưu tiên **fail/abort thay vì partial** khi backend hỗ trợ.
- Với exploratory dashboard, partial có thể được chấp nhận nếu cảnh báo rõ.
- Thực nghiệm một StoreAPI down trong **lab** và xem HTTP status, `warnings`, completeness/cluster list.
- Không coi `status="success"` một mình là chứng cứ dữ liệu đầy đủ.

Grafana Mimir có chính sách consistency và các cơ chế fail query khi thiếu expected blocks; hành vi cụ thể theo kiến trúc/phiên bản. **Không đồng nhất cách xử lý partial result giữa Thanos và Mimir**.

### 8.4. Query step và downsampling có thể làm sai cách diễn giải

Thanos long-term storage có thể có dữ liệu raw, 5m và 1h downsampled. Query engine có thể chọn nguồn resolution khác tùy cấu hình/parameter. Một đồ thị 180 ngày với step 1h có thể mượt, nhưng:

- Không thể kết luận một outage kéo dài 1 phút **không xảy ra** chỉ vì đồ thị 1h không hiển thị rõ.
- Quantile được tái dựng từ aggregates/downsampled data có thể khác chi tiết raw.
- So local raw 15s với remote downsampled 1h bằng cách so từng điểm là phép so thiếu công bằng.
- Nếu raw data đã hết retention, thao tác zoom-in xuống 15s trong quá khứ có thể không khả thi.

**Trong nghiệm thu, ghi resolution thực tế dùng để query**, không chỉ tên metric và time range.

### 8.5. Chi phí truy vấn không chỉ là CPU của querier

Ở mô hình object storage, query dài còn tốn:

- Object store requests và egress.
- Thời gian tải index/chunks từ store gateway.
- Cache và memory của query frontend/querier.
- Tenant-wide query limits và concurrency.
- Compaction/index consistency.

Một backend đáp ứng retention 365 ngày nhưng p95 query 30 ngày vượt timeout Grafana thì **chưa đạt năng lực truy vấn lịch sử theo yêu cầu**, dù bucket còn đủ objects.

## 9. Nghiệm thu lưu giữ: thời gian, độ phân giải và khả năng phục hồi

“Lưu 180 ngày” là một yêu cầu chưa đủ chặt. Cần hỏi **lưu gì, ở độ phân giải nào, thuộc tenant nào, truy vấn được qua đâu và khi xảy ra lỗi sẽ phục hồi thế nào**.

### 9.1. Ba tầng retention không được trộn lẫn

| Tầng | Chủ thể thiết lập | Ý nghĩa |
| --- | --- | --- |
| **Sender local retention** | Prometheus sender | Bao lâu samples còn trong TSDB local sender |
| **Receiver hot/local retention** | Receiver/ingester hoặc TSDB local | Bao lâu dữ liệu mới có thể được đọc từ lớp nóng |
| **Long-term retention** | Compactor/object store/managed service | Bao lâu blocks được giữ và query được ở lịch sử |

Ví dụ (giả định):

```text
Sender local = 15d
Receiver hot = 7d
Object store = 180d
```

Hệ thống có thể vẫn query được dữ liệu 60 ngày nếu long-term read path hoạt động, dù sender đã xóa dữ liệu ở ngày thứ 15. Ngược lại, nếu sender còn 15 ngày nhưng receiver chưa upload được blocks lên object store, một query 60 ngày có thể rỗng. **Một cấu hình retention không tự bảo đảm chuỗi dữ liệu đầu–cuối**.

### 9.2. Thanos: local Receive retention khác bucket retention

Theo tài liệu Thanos:

- Thanos Receive có local TSDB retention (ví dụ cờ `--tsdb.retention`).
- Compactor điều phối retention trong object store bằng các cờ theo độ phân giải: `--retention.resolution-raw`, `--retention.resolution-5m`, `--retention.resolution-1h`.
- Nếu không cấu hình retention bucket, Thanos có thể **giữ dữ liệu dài hạn không giới hạn theo chính sách mặc định**. Đây không phải gợi ý để bỏ qua quản lý chi phí và compliance.
- Retention gắn với vòng compaction/downsampling; nếu compactor lỗi, việc hết hạn và xóa blocks có thể **không diễn ra đúng lịch**.

Ví dụ **tham số minh họa**, không phải câu lệnh triển khai:

```text
thanos compact ...
  --retention.resolution-raw=30d
  --retention.resolution-5m=180d
  --retention.resolution-1h=365d
```

Tổ hợp này có ý nghĩa lưu raw ngắn hơn dữ liệu downsampled, **nhưng không phù hợp nếu yêu cầu nghiệp vụ phải zoom xuống raw 15s sau 90 ngày**. Ngoài ra, retention quá ngắn trước khi block kịp được downsample có thể gây mất dữ liệu ở resolution cao hơn. Phải kiểm tra lifecycle thực tế, không chỉ đọc flags.

### 9.3. Mimir: retention được compactor thực thi

Theo tài liệu Grafana Mimir, long-term metrics ở object storage có thể giữ **vô thời hạn nếu chưa cấu hình retention**. Cơ chế có thể đặt:

```yaml
limits:
  compactor_blocks_retention_period: 180d
```

Đây là **ví dụ retention**, không tự áp dụng với mọi version/deployment. Mimir còn hỗ trợ override theo tenant nếu được quản trị đúng cách.

**Điểm phải ghi trong thiết kế:** Mimir hiện có tài liệu nêu **không hỗ trợ per-series deletion/retention theo cách Prometheus Delete Series API**. Không dùng việc backend hỗ trợ retention 180d để suy nó có thể xóa riêng một series nhạy cảm theo yêu cầu. Với compliance, cần xem chính sách xóa tenant/bucket và công cụ vendor cụ thể; không hứa khả năng không có trong sản phẩm.

### 9.4. Tombstone/soft delete khác object thực sự bị xóa

Một số hệ thống dùng **soft-delete marker** trong bucket để báo blocks cũ đã bị thay thế và chờ xóa vật lý. Với Mimir compactor, block deletion có thể qua hai bước: đánh dấu xóa rồi đợi khoảng cấu hình trước khi hard delete.

Vì vậy:

- Khi retention đạt hạn, object không nhất thiết biến mất đúng từng giây.
- Query layer có thể ngừng dùng block trước khi object được xóa vật lý.
- Một object store lifecycle policy không được phối hợp với compactor có thể xóa dữ liệu cần thiết quá sớm.
- Snapshot/backup hoặc replication ở object store có thể giữ bản sao ngoài chính sách của query API.

Phân biệt **logical expiry**, **query visibility**, **physical object deletion** và **backup retention** khi viết báo cáo compliance/dung lượng.

### 9.5. Kiểm thử độ phủ retention theo các mốc tuổi

Thay vì chỉ query “hôm qua”, lập ma trận:

| Tuổi dữ liệu | Cần còn? | Resolution yêu cầu | Kiểm thử |
| --- | --- | --- | --- |
| 5 phút | Có | Raw/scrape cadence | Instant/range query, freshness |
| 24 giờ | Có | Raw | So timestamps, rates |
| 7 ngày | Có | Raw hoặc theo yêu cầu | Query qua recent/historical boundary |
| 30 ngày | Theo SLO | Raw hoặc 5m | So coverage và gaps |
| 90 ngày | Theo hợp đồng | 5m/1h hoặc raw | Query latency, accuracy |
| 180 ngày | Theo hợp đồng | Resolution được phê duyệt | Chứng minh có dữ liệu và xuất được |
| Ngoài retention | Không còn theo chính sách | N/A | Xác minh query và object lifecycle |

**Lưu ý:** muốn test mốc 90/180 ngày phải có **dataset đủ tuổi** được phép truy cập hoặc môi trường kiểm thử retention/restore có thiết kế phù hợp. Không giả tạo một bài lab 10 phút rồi khẳng định đã chứng minh retention 180 ngày.

### 9.6. Retention phải đi kèm khả năng query và khôi phục

Một tiêu chí lưu giữ có ý nghĩa gồm:

1. **Durability:** receiver ACK theo điều kiện gì? Có replication/ingest WAL hoặc object store không? Mất một node có mất samples chưa upload không?
2. **Integrity:** blocks/index có còn query được sau compaction và restore?
3. **Availability:** object storage lỗi ngắn hạn ảnh hưởng read/write thế nào?
4. **Accessibility:** có thể query đúng tenant bằng PromQL hoặc API theo thời gian yêu cầu không?
5. **Retention enforcement:** dữ liệu **nên còn** thực sự còn; dữ liệu **hết hạn** được dọn đúng chính sách.
6. **Cost:** raw/downsampled resolutions, block count, queries và bucket lifecycle có chi phí phù hợp?

**Điều kiện cổng R:** bằng chứng nhiều thời điểm và các thành phần quản trị thực tế, không chỉ một dòng cấu hình retention.

## 10. HA replica deduplication: khử trùng lặp cái gì, ở đâu?

Hai Prometheus chạy HA thường cùng scrape một tập targets để dự phòng. Nếu cả hai đều remote write toàn bộ samples và không có cơ chế dedup phù hợp, backend có thể lưu **hai copies logic** của cùng nguồn metric, khác nhau ở nhãn `replica`.

### 10.1. Bộ nhãn của hai replicas

```text
prometheus-a:
http_requests_total{
  cluster="prod-east", replica="a",
  job="checkout", instance="checkout-a:8080"
}

prometheus-b:
http_requests_total{
  cluster="prod-east", replica="b",
  job="checkout", instance="checkout-a:8080"
}
```

Hai series có label sets **khác nhau** vì `replica` khác nhau. Chúng không phải duplicates theo định nghĩa time series của Prometheus, nhưng có thể biểu diễn **cùng một nguồn sự kiện** được scrape hai lần.

Đừng nhầm với:

- Hai instances `checkout-a:8080` và `checkout-b:8080` **phục vụ traffic riêng** — chúng không phải HA duplicates.
- Hai regions `prod-east` và `prod-west` có traffic riêng — không được dedup chúng chỉ vì metric/instance names giống.
- Hai exporters được cấu hình scrape cùng target nhưng là **nguồn đo khác nhau** — cần phân tích semantics thay vì drop tùy tiện.

### 10.2. Vì sao SUM có thể sai?

Giả sử service thật xử lý **100 requests/s**, được hai Prometheus HA scrape giống nhau. Nếu cả hai series tồn tại và query:

```promql
sum(
  rate(http_requests_total{
    cluster="prod-east",job="checkout"
  }[5m])
)
```

thì trong điều kiện lý tưởng chưa dedup, kết quả có thể xấp xỉ **200 requests/s**. Đây là **double count**, không phải request thật tăng.

Không “sửa” bằng cách chia tổng cho 2 một cách cứng:

```promql
sum(rate(http_requests_total{job="checkout"}[5m])) / 2
```

Vì khi một replica mất, tổng còn khoảng 100 requests/s và phép chia sẽ trả 50 requests/s — tạo **undercount**. Khi mở rộng 3 replicas, sai số còn lớn hơn. Cần áp dụng **dedup đúng tầng** theo label identity và failover policy, không chia một hằng số.

### 10.3. Hai chiến lược dedup phổ biến

**A. Khử trùng lặp tại ingest (ví dụ Mimir HA tracker)**

```text
Replica A ──┐
            ├─> Distributor / HA tracker ──> chỉ nhận leader ──> storage
Replica B ──┘
```

Ưu điểm:

- Giảm số samples cần lưu từ HA duplicates.
- Query thấy series logic ổn định khi nhãn replica bị loại theo chính sách.
- Khi leader lỗi, backend có thể bầu replica khác.

Đánh đổi:

- Nếu cấu hình sai cluster/replica labels, có thể **không dedup hoặc drop nhầm** dữ liệu.
- Có thể xuất hiện **khoảng trống ngắn** lúc failover; mức độ phụ thuộc scrape interval, timeout và policy.
- Receiver-side status 2xx không chứng minh từng replica đều được ingest.

**B. Khử trùng lặp tại query (ví dụ Thanos Querier)**

```text
Replica A ──> Store A ──┐
                       ├─> Querier dedup by replica label ──> query result
Replica B ──> Store B ──┘
```

Ưu điểm:

- Có thể giữ dữ liệu từng replica để kiểm tra lỗi nguồn khi được phép.
- Query có thể chọn chế độ dedup để trình bày một service-level series.
- Query layer có thể ghép mẫu từ replicas khi một nguồn bị gián đoạn.

Đánh đổi:

- Lưu nhiều copies có thể tốn dung lượng/chi phí.
- Sai cấu hình nhãn hoặc querier khiến query ra hai series hoặc gộp nhầm clusters.
- Cần kiểm tra thuật toán dedup và những cảnh báo/gaps thực tế, nhất là rate/counters.

**Không có một chiến lược nào tự động áp dụng cho mọi backend**. Cần biết chính xác dedup chạy trước ingestion hay trước PromQL evaluation ở query layer.

### 10.4. Cấu hình labels cho Mimir HA tracker

Tài liệu Grafana Mimir dùng mặc định các labels:

```text
cluster      = định danh nhóm Prometheus HA
__replica__  = định danh từng replica trong nhóm
```

Ví dụ sender A:

```yaml
global:
  external_labels:
    cluster: prom-prod-east
    __replica__: replica-a
```

Sender B:

```yaml
global:
  external_labels:
    cluster: prom-prod-east
    __replica__: replica-b
```

**Không mặc định nhãn `replica` là nhãn Mimir nhận diện** nếu operator chưa đổi cấu hình: mặc định Mimir HA tracker dùng `__replica__`. Tên labels có thể override theo tenant/config; vì vậy phải đối chiếu **cả hai đầu**.

Nếu bật HA tracker nhưng mẫu chỉ có một trong hai labels hoặc thiếu cả hai, Mimir có thể chấp nhận mà **không khử trùng lặp** theo cơ chế được tài liệu mô tả. Kiểm tra **actual ingested labels và dedup metrics**, không chỉ xem `enable=true` trong file.

### 10.5. Cấu hình labels cho Thanos query-time dedup

Thanos Querier cho phép chỉ định một hoặc nhiều nhãn để coi là replica indicator (ví dụ `--query.replica-label=replica`). Nếu không có nhãn phù hợp, bật `dedup=true` có thể **không có tác dụng**.

Các APIs của Thanos Querier có thể cho phép:

```text
dedup=true
dedup=false
```

để so kết quả có/không dedup khi read API phiên bản đó hỗ trợ. Cần bảo đảm:

- Hai replicas **chỉ khác nhau ở nhãn replica**, những labels định danh workload khác giữ thống nhất.
- Không đưa nhãn `cluster` hoặc `tenant` vào danh sách replica labels nếu chúng phân biệt dữ liệu thật.
- Không nhầm hashring/receiver replication factor với dedup của hai Prometheus scrape HA.
- Query API và Grafana sử dụng đúng Thanos Querier đã cấu hình.

### 10.6. Không thể dedup đúng nếu mất ranh giới dữ liệu

Giả sử:

```text
Cluster A: instance="10.0.0.1:8080", job="app"
Cluster B: instance="10.0.0.1:8080", job="app"
```

Nếu external label `cluster` bị loại và querier chỉ còn `job/instance` trùng nhau, hệ thống có thể không phân biệt hai nguồn hợp lệ. Một policy dedup khi đó có nguy cơ **gộp sai dữ liệu khác nhau** (*false dedup*).

**Nguyên tắc:** chỉ xóa/đánh dấu một **dimension được chứng minh là bản sao dư thừa**, giữ những nhãn phân vùng về tenant, cluster, environment, job và instance cần thiết.

## 11. Thiết kế bài thử khử trùng lặp có đối chứng

Thử dedup phải có **mẫu chuẩn có thể đo độc lập** và cả trạng thái đủ hai replicas, mất một replica rồi phục hồi. Không xác định bằng việc Grafana “chỉ có một đường” vì `sum(...)` có thể che đi số series mà vẫn cộng đôi.

### 11.1. Kiểm tra danh tính sender trước

Yêu cầu xác minh trên mỗi Prometheus:

```text
Sender A:
  cluster = prod-east
  replica = a
  same targets = checkout-a, checkout-b

Sender B:
  cluster = prod-east
  replica = b
  same targets = checkout-a, checkout-b
```

Hai sender cần cùng scrape targets thật sự, không khác nhau ở `instance` theo một cách làm hệ thống tưởng chúng là dữ liệu độc lập. Nếu một replica chỉ scrape một tập workload khác thì **không được bật HA dedup trên tập ấy**.

Với Mimir, dùng chính tên HA labels đã cấu hình (có thể là `cluster` và `__replica__`). Với Thanos, xác minh query replica label (ví dụ `replica`) ở StoreAPI/Querier.

### 11.2. Dùng canary counter đơn vị nghiệp vụ rõ ràng

Giả sử fixture phát:

```text
receiver_test_requests_total{service="checkout",cluster="test-east"}
```

tăng **100 requests mỗi giây** trên ứng dụng, và cả hai Prometheus scrape **cùng một exporter**. Nếu dữ liệu chưa dedup:

```promql
sum(
  rate(receiver_test_requests_total{
    service="checkout",cluster="test-east"
  }[5m])
)
```

có thể trả khoảng 200/s ở giai đoạn ổn định; sau dedup đúng, gần 100/s, nếu test fixture và sample coverage như giả định.

**Đây là số liệu giả lập.** Trong bài test thật, cần lấy baseline từ một nguồn hoặc một metric request volume độc lập; có thể có sai số do scrape jitter, window và startup/reset. Không chọn ngưỡng “gần 100” tùy tiện nếu test traffic không được kiểm soát.

### 11.3. Test trên Thanos Querier

Khi hệ thống hỗ trợ query parameter `dedup`:

```bash
# Query Thanos-compatible endpoint trong lab.
curl -fsS -G 'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=receiver_test_requests_total{cluster="test-east"}' \
  --data-urlencode 'dedup=false' \
  | jq '.data.result | map(.metric)'
```

So với:

```bash
curl -fsS -G 'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=receiver_test_requests_total{cluster="test-east"}' \
  --data-urlencode 'dedup=true' \
  | jq '.data.result | map(.metric)'
```

Khi `dedup=false`, các series khác nhau theo replica label có thể xuất hiện riêng; khi `dedup=true` và nhãn đúng, output là tập series logic đã hợp nhất theo cơ chế Thanos.

**Không áp dụng `dedup=false` như một Prometheus API option phổ quát.** Một Mimir read API không nhất thiết có cùng parameter/hành vi, và Mimir có thể đã loại replica từ lúc ingest nên không còn hai copies để query ra.

### 11.4. Test trên Mimir HA tracker

Với HA tracker, cần kiểm tra:

1. Hai sender remote write cùng cluster identity, khác replica identity.
2. HA tracker được **bật cho tenant thử nghiệm**, chọn KV store/coordination phù hợp.
3. Hai replica labels thật sự có trên các samples nhận.
4. Query metric từ receiver chỉ phản ánh **leader**, không cộng hai copies.
5. Có metrics/logs xác nhận non-leader writes bị loại theo policy.
6. Khi leader dừng trong test có kiểm soát, replica còn lại được bầu và queries vẫn đúng.

Trong Mimir, response HTTP `202` cho non-leader là tín hiệu chính sách **drop duplicate** trong trường hợp được tài liệu mô tả. Nếu chỉ nhìn số lượng requests có status 2xx, bạn có thể hiểu sai là cả hai replicas đã được lưu.

### 11.5. Ma trận trạng thái HA cần thử

| Kịch bản | Sender A | Sender B | Kết quả đúng kỳ vọng |
| --- | --- | --- | --- |
| Hai replicas khỏe | Gửi | Gửi | Một nguồn logic sau dedup; không double count |
| Replica A dừng | Dừng | Gửi | Query tiếp tục từ B trong độ trễ failover đã chấp nhận |
| A phục hồi | Gửi | Gửi | Không đếm đôi trở lại |
| Mạng từ A chập chờn | Không ổn định | Gửi | Không tạo chuỗi chuyển nguồn khiến QPS biến động quá mức SLO |
| B bị clock skew | Gửi | Timestamps lệch | Quan sát gaps/timestamp/counter resets đúng policy |
| Hai clusters có trùng `instance` | Gửi từ cluster X | Gửi từ cluster Y | **Không được dedup** hai nguồn khác cluster |
| Mất nhãn replica | Gửi | Gửi | Phát hiện lỗi cấu hình, không silently coi là PASS |

Mỗi trường hợp phải được đánh giá **trên môi trường lab** có thể điều khiển nguồn. Không chủ động dừng Prometheus production để tạo một bài tập.

### 11.6. Tính toán ảnh hưởng của failover

Giả sử:

```text
Scrape interval = 15s
HA failover threshold = 30s (ví dụ cấu hình)
Traffic baseline = 100 requests/s
```

Mimir tài liệu mô tả nếu leader mất và dùng các defaults tương ứng, hệ thống có thể mất một lần scrape trong failover. Điều này **không phải lời hứa zero-gap**; thời gian/ảnh hưởng phụ thuộc cách cấu hình tracker, thời điểm scrape, network và dữ liệu gửi.

Khi kiểm tra `rate()`, dùng cửa sổ đủ mẫu (ví dụ 1–5 phút nếu scrape 15 giây) và ghi lỗi/độ trễ chấp nhận được. Không so một rate 15 giây trên một replica sau failover rồi kết luận dữ liệu đã mất toàn bộ.

### 11.7. Dedup không chỉ dành cho QPS

Cần thử ít nhất:

- **Counters:** `rate()`/`increase()` không bị nhân đôi.
- **Gauges:** không tạo hai đường giống nhau nếu dashboard mong một; kiểm tra nhãn cluster/instance.
- **Classic histograms:** bucket counts không bị nhân đôi trước khi tính tỷ lệ SLO.
- **Native histograms:** số sample/aggregation được xử lý đúng nếu pipeline hỗ trợ.
- **Recording/alerting rules:** không chạy hai bản ghi cùng label set mà va chạm hoặc tạo double alerts ngoài mục đích.
- **Metadata:** các query `/series` trả danh tính phù hợp với chiến lược lưu HA; lưu hai copies ở query-time dedup khác hoàn toàn ingest-time drop.

**Không suy rằng p95 gần như không đổi nghĩa là dedup đúng.** Nhân đôi mọi bucket có thể để lại tỷ lệ phân phối tương tự, trong khi request counts và storage cost tăng gấp đôi.

## 12. Những trường hợp đặc biệt có thể làm đánh giá sai

### 12.1. Ingest replication không phải HA scrape dedup

Nếu backend lưu 3 replicas của cùng block/series để bền vững, đó là **replication factor của storage layer**. Query path có thể vẫn trả một series logic dù lưu ba copies vật lý.

Ngược lại, hai Prometheus scrape cùng target tạo hai **bộ samples riêng** ở data plane. Storage replication factor=3 không tự loại trùng của hai senders.

### 12.2. Hai senders cùng tên nhưng dữ liệu khác

Không áp dụng dedup theo `replica` nếu sender A scrape frontend và sender B scrape worker rồi tình cờ có job/instance giống tên. Khi đó một policy “giữ một replica” có thể làm mất **dữ liệu hợp lệ**. Cần có inventory/target overlap check và external labels định danh workload trước khi xem chúng là HA pair.

### 12.3. Thay đổi external labels gây đứt chuỗi

Nếu cluster từng dùng `cluster="prod1"` rồi đổi thành `cluster="production"`, receiver có thể xem chúng là **hai series identities khác nhau**; queries lịch sử qua giai đoạn chuyển đổi có thể rời rạc.

Tương tự, đổi tên replica label `replica` sang `__replica__` mà chưa cập nhật dedup policy có thể làm hai copies xuất hiện trở lại hoặc dữ liệu bị bỏ nhầm. Thay đổi nhãn định danh cần kế hoạch migration, kiểm chứng trước/sau và thông báo cho dashboards/rules.

### 12.4. Out-of-order và duplicate timestamps

Remote-write queues có retries; trong một số hoàn cảnh, samples cùng timestamp có thể được gửi lại. Một số hệ thống nhận có thể idempotent với sample giống nhau; một số cấu hình có thể từ chối sample cùng timestamp khác giá trị hoặc samples ngoài thứ tự.

**Không hứa “exactly once” chỉ vì sender retry và receiver HTTP ACK**. Cần thử:

- Gửi lại cùng sample hợp lệ và xem response/series count.
- Gửi sample với timestamp cũ theo cửa sổ out-of-order được công bố.
- Kiểm tra hai replicas có cùng timestamp nhưng giá trị lệch.
- Xác nhận retention/compaction không tạo duplicate chunks hoặc sai query.

Những test có tác động ingest phải dùng **fixture/lab tenant**, không tự bắn samples trực tiếp vào production.

### 12.5. Write relabeling có thể làm biến mất nhãn HA

Nếu sender có:

```yaml
write_relabel_configs:
  - action: labeldrop
    regex: replica
```

thì receiver có thể không phân biệt được hai replicas theo chính sách kỳ vọng, hoặc hai series mang label sets trùng nhau sẽ gây tình huống duplicate/out-of-order trong backend. **Đừng drop replica label trước khi hiểu backend dedup ở tầng nào**.

Với Mimir, label thực cần kiểm tra có thể là `__replica__`, không nhất thiết là `replica` trong ví dụ trên.

### 12.6. Remote read không phải bản sao của remote write

Prometheus có một **remote read interface**, nhưng không được giả định receiver remote write đều implement remote read. Trong nhiều triển khai, Grafana dùng Prometheus-compatible **HTTP query API qua query frontend**; việc kiểm tra `remote_read` không thay thế kiểm tra `/api/v1/query_range` nếu đó mới là con đường người dùng thực tế.

### 12.7. Dữ liệu cùng tên nhưng metric semantics khác

Hai exporters có metric `http_requests_total` nhưng một đo incoming requests, một đo requests **sau retry**. Receiver có thể ingest cả hai mà không lỗi. Nếu dashboard `sum(...)` chung thì số liệu sai do **metric semantics không thống nhất**, không phải lỗi dedup kỹ thuật.

Trong nghiệm thu nên kiểm tra **metric contract**, không chỉ tên metric và nhãn. Quan sát HELP/TYPE/UNIT khi pipeline hỗ trợ; không lấy metadata vắng mặt làm bằng chứng rằng số liệu cùng tên là an toàn để cộng.

## 13. Bảo mật và cô lập tenant là điều kiện tiên quyết

Remote storage thường tập trung metrics từ nhiều team, cluster hoặc khách hàng. Một lỗi routing có thể khiến dữ liệu tenant A hiện ra khi tenant B query. Các **labels** không thay thế các kiểm soát truy cập ở backend.

### 13.1. Mỗi tuyến có thể cần xác thực riêng

```text
Sender ──TLS / auth / tenant header──> write gateway
Client ──TLS / auth / tenant header──> query gateway
                                     │
                                     └─ backend permissions & quotas
```

Kiểm tra:

- TLS server certificate và các secrets được quản lý, không nhúng trong Markdown/PromQL.
- Token/mTLS/service account của **write endpoint** chỉ có quyền cần thiết.
- Quyền **read endpoint** theo tenant/org/environment và audit.
- Reverse proxy không cho client tùy ý ghi đè tenant header nếu điều đó vượt quyền.
- URL hiển thị trong Grafana, query logs và dashboards không lộ token hoặc dữ liệu nhạy cảm.
- Các endpoint điều khiển retention/delete/compactor **không** được công khai như query API thông thường.

### 13.2. Không dùng metric label làm tenant identity duy nhất

Một series:

```text
http_requests_total{tenant="team-a",service="checkout"}
```

có nhãn `tenant="team-a"` chỉ chứng minh **nhãn này nằm trong dữ liệu**, không chứng minh người gửi được phép ghi cho team-a hay người đọc bị chặn khỏi team-b. Nếu backend có multi-tenancy riêng, tenant có thể được xác định qua auth/header, độc lập với metric labels.

Một bài test P0 cần chứng minh tenant B **không thể query** dữ liệu canary chỉ thuộc tenant A qua query API, và sender B không được ghi giả sang namespace của A ngoài quyền được cấp. Các test phân quyền phải được phép và không thử vượt quyền trên hệ thống thật.

### 13.3. Retention và data residency theo tenant

Một hợp đồng lưu 180 ngày có thể chỉ áp dụng tenant production, còn staging giữ 7 ngày. Nếu retention mặc định là vô hạn, chi phí và yêu cầu xóa có thể không đạt chính sách. Cần ghi:

```text
tenant → retention policy → storage region → key management
       → backup lifetime → deletion workflow
```

Không tuyên bố remote retention đã tuân thủ chỉ vì object chính bị xóa, trong khi backup, replication, snapshots hoặc các bản dữ liệu export còn sống.

### 13.4. Cardinality quotas và ingest abuse

Một nhãn như `user_id` hoặc raw URL trong metrics có thể tạo hàng triệu series, làm tăng chi phí:

- Memory trên ingesters và caches.
- Index, WAL và object storage.
- Query cost và thời gian compaction.
- Rủi ro một tenant làm ảnh hưởng các tenants khác.

Kiểm tra giới hạn số active series, số samples/giây, label names/values, request size và query concurrency theo cơ chế backend hỗ trợ. Không tự dùng việc drop một nhãn phân biệt series để giảm cardinality: hai series khác nhau có thể trùng label sets và gây lỗi ingest.

## 14. Telemetry cần có để giám sát khả năng nhận và truy vấn

Một receiver production phải có monitoring cho **đường ghi**, **đường đọc**, **lưu trữ** và **HA dedup**, không chỉ có dashboard CPU của receiver pods.

### 14.1. Theo dõi sender remote write

Các metrics trong bảng là tên thường gặp ở Prometheus; xem trực tiếp `/metrics` để xác nhận phiên bản đang dùng:

| Metric | Thể hiện | Khi bất thường |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Samples đang chờ remote write | Backlog tăng lâu, sender không theo kịp |
| `prometheus_remote_storage_samples_failed_total` | Samples send thất bại | Kiểm tra mã lỗi, network, auth, receiver |
| `prometheus_remote_storage_samples_retried_total` | Samples phải retry | Receiver/network không ổn định, retries kéo dài |
| `prometheus_remote_storage_samples_dropped_total` | Samples bị drop theo điều kiện sender | Cần xác định lý do, đánh giá mất dữ liệu |
| `prometheus_remote_storage_shards` | Số shards đang hoạt động | Concurrency tăng tới giới hạn hoặc quá ít |
| `prometheus_remote_storage_shards_desired` | Số shards sender muốn dùng | Tăng cao nhưng không bắt kịp |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Timestamp cao nhất đã gửi thành công tới remote endpoint | Lag so với WAL mới nhất |
| `prometheus_remote_storage_highest_timestamp_in_seconds` | Timestamp mới nhất nhận vào WAL từ samples | So với highest sent để ước lượng backlog |

Ví dụ đo chênh lệch timestamp sender đã nhận so với đã gửi:

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Chỉ dùng phép trừ này khi labels ghép được **đúng cùng remote-write queue/destination**; nếu metric labels khác nhau, PromQL vector matching có thể cho kết quả rỗng hoặc sai. Với nhiều senders/endpoints, cần aggregate/match có kiểm soát và kiểm tra các timestamp metrics hiện có.

**Quan trọng:** “highest sent timestamp” không tự chứng minh receiver đã lưu bền vững hoặc query được timestamp đó. Nó đo tiến trình gửi theo sender; cần canary query ở read path để xác minh end-to-end.

### 14.2. Theo dõi receiver ingestion

Tùy backend, các chỉ số cần có:

- Requests đến per tenant/source, HTTP 2xx/4xx/429/5xx.
- Samples, native histograms và exemplars **accepted/received/rejected/deduplicated**.
- Active series và ingest sample rate.
- Ingest WAL/replication/quorum commit latency, khi kiến trúc có.
- Network/CPU/RAM, OOM/GC, batch size và rate limit violations.
- Series conflicts/out-of-order/duplicate timestamp errors.
- Độ trễ giữa receiver ACK và query visibility.

**Không lấy tên metric cụ thể của Mimir và gắn sang Thanos Receiver**. Khi triển khai, dùng monitoring dashboards và metrics reference **đúng version**. Các counter có thể gọi `cortex_*`, `thanos_*`, hoặc tên khác, với nhãn/đơn vị khác nhau.

### 14.3. Theo dõi query frontend và StoreAPI

- Query request rate, p50/p95/p99 latency, error rate, timeout.
- Query queue length và concurrency theo tenant.
- Cache hits/misses, index/chunks fetched, object store request latency.
- Partial response warnings hoặc query failures do missing blocks.
- Freshness lag đọc so với ingest.
- Query result completeness, series count và bytes response.

Nếu system trả HTTP 200 nhưng kèm warnings về thiếu StoreAPI, một dashboard chỉ theo dõi HTTP errors có thể **không nhận ra sự cố completeness**.

### 14.4. Theo dõi retention và compaction

- Compactor leader/active status, duration, failures/retries.
- Block upload age, backlog và bucket discovery lag.
- Last successful compaction/retention run.
- Count/bytes blocks theo tuổi, tenant và resolution khi có metric.
- Object storage failures, permission/access lỗi và số object đang pending deletion.
- Disk scratch space của compactor, vì rewrite blocks có thể cần dung lượng tạm.

**Retention cấu hình 180 ngày nhưng compactor chết suốt một tuần** có thể làm data hết tuổi chưa được xóa, gây vi phạm chi phí/chính sách. Ngược lại compactor hoặc object lifecycle xóa quá sớm khiến query lịch sử thất bại.

### 14.5. Theo dõi HA dedup

- Replica leader và thời gian kể từ sample gần nhất của leader.
- Number of HA clusters/replicas by tenant.
- Samples intentionally dropped do non-elected replica.
- HA tracker KV coordination health/leader changes.
- Query-time dedup on/off và số series trước/sau khi có thể quan sát.
- Failover duration, missed scrapes, jumps in QPS và counter reset artifacts.

Không biến mọi “samples dropped” do non-leader thành cảnh báo mất dữ liệu. Cần phân biệt **drop do dedup đúng** với **drop do rate-limit/invalid/out-of-order**.

## 15. Runbook khi hệ thống nhận có dấu hiệu bất thường

```mermaid
flowchart TD
    A["Grafana thiếu/chậm/double count metrics"] --> B{"Local sender có samples đúng?"}
    B -->|Không| C["Kiểm tra scrape, discovery,<br/>metric relabeling và exporter"]
    B -->|Có| D{"Remote-write queue có lag/lỗi?"}
    D -->|Có| E["Kiểm tra WAL lag, pending,<br/>auth/429/5xx, shard/backoff"]
    D -->|Không| F{"Receiver đã accept đúng tenant?"}
    F -->|Không| G["Xem write relabeling, headers,<br/>rate limits, invalid samples"]
    F -->|Có| H{"Query từ đúng read endpoint?"}
    H -->|Không| I["Kiểm tra frontend/querier,<br/>tenant, TLS, datasource"]
    H -->|Có| J{"Samples query đúng time/labels?"}
    J -->|Không| K["So native/classic types,<br/>staleness, out-of-order, block visibility"]
    J -->|Có| L{"Số liệu nhân đôi hoặc lịch sử thiếu?"}
    L -->|Nhân đôi| M["Kiểm tra HA label và<br/>ingest/query dedup"]
    L -->|Lịch sử thiếu| N["Kiểm tra retention, compaction,<br/>StoreAPI/object store/partial"]
```

### 15.1. Case A — Local có dữ liệu, remote rỗng

Kiểm tra lần lượt:

1. Target `up` và metric thật có sample ở local sender.
2. `remote_write` destination URL/credentials/tenant có đúng không?
3. `write_relabel_configs` có drop metric/nhãn cần thiết không?
4. Queue pending, failed/dropped/retried, highest sent timestamp.
5. Receiver logs: 4xx validation, 429 rate limit, 5xx, auth/tenant mismatch.
6. Query đúng read endpoint, đúng tenant và cùng time range.
7. Receiver đã index/query-visible chưa, object store có cần không?

Đừng chuyển sang tăng retention khi samples **chưa từng đến receiver**.

### 15.2. Case B — Remote data chậm 10 phút

Phân biệt:

- **Sender lag:** queue pending cao, highest sent timestamp lùi xa WAL mới nhất.
- **Receiver ingest lag:** sender sent/ACK nhưng receiver chưa commit/index dữ liệu.
- **Read lag:** receiver nhận dữ liệu nhưng query frontend/cache/StoreAPI chưa đọc thấy.
- **Grafana lag:** dashboard refresh/time range/step và cache có thể làm người xem thấy số cũ.

Đo canary timestamp ở từng tầng. Nếu chỉ biết Grafana chậm, chưa đủ cơ sở tăng sender shard count.

### 15.3. Case C — Query QPS tăng gấp đôi sau khi bật HA

Đặt câu hỏi:

1. Hai Prometheus có **cùng scrape target** không?
2. Label `cluster`/`replica` hoặc `__replica__` đã gắn đúng và gửi đi chưa?
3. Backend đang dedup **lúc ingest** hay **lúc query**?
4. Mimir HA tracker có enabled cho đúng tenant không?
5. Thanos Querier có khai báo replica label và query dùng dedup đúng không?
6. Dashboard có vô tình `sum without(replica)` hai copies thay vì khử trùng lặp không?

Đừng chia kết quả cho 2 như bản sửa production lâu dài. Nó sẽ làm sai dữ liệu khi một replica ngừng.

### 15.4. Case D — Data 90 ngày trước rỗng

Kiểm tra:

- Long-term retention có thực sự bao phủ 90 ngày, hay chỉ 30 ngày?
- Raw 15s đã hết hạn nhưng 5m/1h có còn không?
- Compactor đã upload/downsample và duy trì các blocks chưa?
- Query frontend/StoreAPI có đọc object store không? Có warnings/partial responses?
- Tenant có override retention ngắn hơn mặc định không?
- Bucket policy có xóa sớm hơn compactor không?
- Dữ liệu 90 ngày trước **đã từng được remote-write gửi thành công** chưa?

Một truy vấn rỗng không phân biệt tự động “đã xóa theo retention” với “chưa từng ingest” hoặc “query không thấy block”.

### 15.5. Case E — Replica failover tạo gaps

Kiểm tra leader election timeout, scrape interval, timestamp skew, rate windows, backend dedup, queue backlog và sender restart. Nếu Mimir HA tracker đổi leader sau một ngưỡng trễ, có thể có một số samples thiếu trong cửa sổ chuyển đổi. Đánh giá **trên timeline** và SLO; không phán đoán chỉ từ một điểm `rate()`.

### 15.6. Case F — HTTP 2xx nhưng vẫn mất samples

Có thể do:

- Dedup drop có chủ đích (non-leader).
- Partial ingestion/limits do backend (theo protocol/headers).
- Receiver ACK trước khi dữ liệu trở thành query-visible.
- Data bị reject qua label validation hoặc tới tenant khác.
- Sender write relabeling không bao giờ gửi metric đang tìm.

Hãy đối chiếu **sent/accepted/rejected/deduplicated counters, canary query và time range**. Status 2xx một mình không nói đủ.

### 15.7. Case G — Query đúng số nhưng dashboard sai

Nếu query API trả đúng dữ liệu canary nhưng dashboard hiển thị sai:

- Kiểm tra Grafana data source trỏ đúng query endpoint/tenant.
- Xem biến environment/service/instance sau nội suy.
- Xem `sum by(...)` có giữ cluster/service không.
- Kiểm tra `$__rate_interval`, step, query time range và cảnh báo partial.
- Xem panel có dùng downsampled data trong quá khứ.

Đừng quy mọi lỗi dashboard cho remote write.

## 16. Bài lab nghiệm thu có đối chứng, không làm gián đoạn production

**Mục tiêu:** dùng một test tenant và Prometheus remote-write sender đã được cấu hình **từ trước** để xác định Q/R/D bằng queries đọc, số liệu sender và những kịch bản HA được điều phối trên lab. Bài lab **không yêu cầu tạo payload Protobuf thủ công, xóa dữ liệu hoặc dừng production receiver**.

### 16.1. Điều kiện đầu vào

Giả định có:

```text
Sender A: prometheus-a (HA replica a)
Sender B: prometheus-b (HA replica b)
Receiver: backend hỗ trợ remote write theo provider
Read API: https://query.example.org
Tenant test: rw012-lab
Cluster test: test-east
Service: checkout
Test fixture: remote_receiver_canary và receiver_test_requests_total
```

Tên dịch vụ/tenant/metric/URL trong ví dụ là **placeholder**. Để thực hành thật:

1. Có **test tenant** được phép ghi/đọc.
2. Đã biết endpoint write và endpoint query của **cùng hệ thống**.
3. Có canary metrics thật được exporter/test fixture công bố, không tự giả định metrics mẫu tồn tại.
4. Hai sender HA cùng scrape một fixture nếu muốn test dedup.
5. Đã xác định **tenant auth/header** thật từ provider.
6. Có retention config/SLO và historical dataset nếu muốn kiểm chứng 30/90/180 ngày.
7. Có quyền xem dashboards/metrics của receiver, compactor và query path.
8. Không dùng credentials production hoặc đưa chúng vào file bài học.

Nếu chưa có sender/fixture, có thể làm phần **phân tích read-only và tính toán**, đánh dấu những phép đo chưa có dữ liệu là **NOT TESTED**, không tự báo PASS.

### 16.2. Bước 1 — Ghi lại baseline, policy và identity

Lập bảng:

| Mục | Giá trị cần ghi |
| --- | --- |
| Sender versions | Prometheus A/B versions |
| Backend product/version | Thanos, Mimir hoặc loại khác |
| Remote Write version | v1/v2 và các tính năng thực bật |
| Query API | Host/path, tenant, auth mechanism |
| External labels | Cluster, replica, environment, tenant |
| Dedup policy | Ingest-time/Query-time/None, labels |
| Retention | Local sender, hot receiver, long-term |
| Expected data | Float counter/gauge, histograms, exemplars |
| Read requirements | Freshness, p95 latency, query availability |
| Risk controls | Test tenant, dữ liệu được phép xóa, rollback |

**Không điền giá trị mặc định lấy từ blog cũ** nếu chưa xem thực tế. Những thông tin này quyết định cách diễn giải kết quả lab.

### 16.3. Bước 2 — Xác định samples ở local sender

Trên Prometheus A/B:

```promql
remote_receiver_canary{test_id="rw012-lab"}
```

và:

```promql
rate(receiver_test_requests_total{test_id="rw012-lab"}[5m])
```

Nếu metric có trên A nhưng không có trên B, chưa đạt điều kiện “cả hai scrape cùng workload” để test HA dedup. Nếu không có trên cả hai, chưa thể kết luận về receiver; kiểm tra exporter, service discovery, scrape và fixture.

Ghi lại **label set và sample timestamp**, không chỉ screenshot panel.

### 16.4. Bước 3 — Kiểm tra sender queue trước khi query remote

Trên sender, xem:

```promql
prometheus_remote_storage_samples_pending
```

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_failed_total[5m])
```

Kiểm tra có hàng đợi tăng, lỗi/retries hoặc queue backlog timestamp không. Nếu metrics có nhãn remote endpoint, lọc đúng destination để tránh cộng các queues gửi tới hệ thống khác.

**Đừng coi `pending=0` là bằng chứng mọi samples đã được lưu lâu dài**; nó chỉ là một tín hiệu trong sender queue.

### 16.5. Bước 4 — Truy vấn receiver bằng read API thật

Ví dụ:

```bash
curl -fsS -G 'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}' \
  | jq '{status: .status, resultType: .data.resultType, result: .data.result, warnings: .warnings}'
```

Trong backend có multi-tenancy, thực tế có thể phải thêm header/cert/auth; lệnh chỉ là template an toàn để đọc, không thể chạy nguyên văn vào URL giả.

Tiêu chí Q1:

- HTTP query thành công và JSON result type phù hợp.
- Có canary sample với nhãn đúng.
- Không có unexpected series từ tenant/cluster khác.
- Timestamp đủ mới theo SLO đã chọn.
- Nếu có warnings, đánh giá completeness trước khi PASS.

### 16.6. Bước 5 — So local và remote tại cùng thời điểm

Chọn một evaluation time UTC đã có samples ở cả hai bên, ví dụ:

```bash
curl -fsS -G 'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=receiver_test_requests_total{test_id="rw012-lab",cluster="test-east"}' \
  --data-urlencode 'time=2026-12-06T02:30:00Z'
```

Thay timestamp thành thời điểm có dữ liệu lab. So local A, local B và remote read path bằng cùng thời điểm; ghi rõ local có thể không có external labels trong instant query, trong khi remote có.

Không đòi giá trị phải **bằng tuyệt đối tại mọi thời điểm** nếu các replicas scrape lệch thời gian hoặc remote lag. Cần xác định độ lệch chấp nhận, kiểm tra samples timestamp và so các biểu thức đã chọn trên dữ liệu ổn định.

### 16.7. Bước 6 — Range query và cửa sổ có dữ liệu

```bash
curl -fsS -G 'https://query.example.org/api/v1/query_range' \
  --data-urlencode 'query=remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  --data-urlencode 'step=1m' \
  | jq '{status: .status, result: .data.result, warnings: .warnings}'
```

Một range query trả các giá trị tại những **bước đánh giá**, không đảm bảo mỗi điểm tương ứng đúng một scrape sample trong khoảng. Để đếm samples thực tế dùng `count_over_time(...)` hoặc timestamp analysis phù hợp.

Ghi nhận gaps, số series, wrong labels, stale behavior và query latency.

### 16.8. Bước 7 — Đánh giá nguồn có HA dedup

Với Mimir:

- Xác minh HA tracker đã bật cho test tenant và nhận đúng cặp labels.
- Xem leader election, samples dropped do non-leader và query QPS.
- So service-level QPS với **fixture baseline**, không dựa vào số HTTP 2xx.

Với Thanos:

- Query qua Thanos Querier đã khai báo đúng replica label.
- Nếu được hỗ trợ, so `dedup=false`/`dedup=true` trên cùng query và timestamp.
- Xác minh cả các queries dashboard quan trọng dùng đúng chế độ dedup.

**Kỳ vọng:** không double count trong trạng thái hai replicas khỏe, không false dedup hai clusters riêng.

### 16.9. Bước 8 — Failover có điều phối (chỉ môi trường lab)

Nếu test environment và owner cho phép:

1. Ghi baseline hai replicas khỏe trong 10–15 phút.
2. Dừng **chỉ test sender A** hoặc chặn test sender A theo kịch bản được duyệt.
3. Quan sát query QPS/counter/rate, leader election và timestamp gaps.
4. Khởi động lại A, kiểm tra khi A quay lại có tạo double count không.
5. Lặp đối xứng với B nếu cần và có đủ thời gian/bảo vệ dữ liệu.

Nếu không có quyền tác động network/process, chỉ dùng **dữ liệu failover lịch sử có thật**; không tự tuyên bố PASS. Không tạo ngắt quãng trên sender production chỉ để làm bài tập.

### 16.10. Bước 9 — Đánh giá retention với dữ liệu đủ tuổi

Ghi các mức age:

```text
recent: 5m, 1h
short:  1d, 7d
long:   30d, 90d, 180d (nếu retention/SLO yêu cầu)
```

Với mỗi mốc, xác minh:

- Có **historical dataset thật** đã được gửi tại mốc tuổi đó.
- Query API trả đầy đủ canary/business series có scope.
- Resolution là raw hay downsampled.
- Đường đọc sử dụng đúng querier/store gateway và object storage.
- Latency/partial warnings có trong giới hạn đã định.

Nếu test tenant mới tạo hôm nay, **không thể kiểm chứng retention 180 ngày bằng cách query rỗng rồi nói rằng backend không lưu đủ**. Cần chờ dữ liệu đủ tuổi, dùng một tenant lịch sử được phép hoặc một bài test retention/restore riêng đã có bằng chứng.

### 16.11. Bước 10 — Kiểm tra khả năng đọc khi component lỗi (lab)

Những case chỉ được thực hiện trên hạ tầng thử nghiệm hoặc bằng sự cố lịch sử đã ghi nhận:

- Một query worker/StoreAPI không phản hồi: query fail hay partial 200?
- Object storage có sự cố ngắn: dữ liệu hot và historical ảnh hưởng thế nào?
- Compactor trì hoãn: retention/downsampling xử lý ra sao?
- Sender remote write queue backlog: data lag và catch-up thế nào?
- Receiver/ingester restart: samples đã ACK có thể query lại không?

Các case này phải được đánh giá theo **runbook của sản phẩm**; không đưa một câu lệnh xóa pod/service vô điều kiện vào môi trường đang phục vụ người dùng.

### 16.12. Bước 11 — Kiểm tra bảo mật và tenant isolation

Với quyền test được cấp, xác minh:

- Query vào tenant test chỉ trả dữ liệu của test.
- Role chỉ đọc không thể thay đổi retention/ingest configuration.
- Read/write endpoints sử dụng TLS/auth theo chính sách.
- Tenant identity không thể bị thay bằng một metric label do sender tự gán.
- Query logs không lộ tokens/sensitive labels, và data residency đúng yêu cầu.

Kết quả security FAIL là lý do **không nghiệm thu production**, bất kể query p95 nhanh.

### 16.13. Bước 12 — Báo cáo bằng chứng

Biên bản nên có:

```text
Test ID: RW012
Backend/version: ...
Tenant / cluster / query endpoint: ...
Remote write protocol: ...
HA labels and dedup strategy: ...
Retention policies (hot/raw/5m/1h): ...

Q: PASS / FAIL / NOT TESTED
  - query cases and timestamps
  - freshness and latency
  - warnings, labels, native histogram support

R: PASS / FAIL / NOT TESTED
  - tested ages and resolutions
  - compactor / bucket evidence
  - recovery and deletion scope

D: PASS / FAIL / NOT TESTED / N/A
  - replica label identity
  - leader/dedup on/off tests
  - failover gap and double-count check

Blockers and deviations: ...
Owner/reviewer/sign-off: ...
```

Đây là **mẫu biểu**, không phải báo cáo đã đo trong môi trường thật. Không đánh dấu PASS cho một kịch bản chưa có evidence.

## 17. Bảng chấm điểm và quyết định lựa chọn receiver

Khi so hai backend, dùng cùng workload và tiêu chí. Một ví dụ rubric có trọng số:

| Hạng mục | Trọng số minh họa | Điểm 0 | Điểm 3 | Điểm 5 |
| --- | ---: | --- | --- | --- |
| Q1 — PromQL correctness | 20% | Không query được | Core metrics đúng, chưa đủ edge cases | Đúng cả hist/labels/gaps theo yêu cầu |
| Q2 — Read latency & availability | 10% | Thường timeout | Đạt trong normal load | Đạt SLO ở peak và lỗi thành phần |
| R1 — Data retention & resolution | 20% | Không đảm bảo giữ | Có retention, chưa chứng minh lịch sử | Thử được tất cả tuổi/resolution bắt buộc |
| R2 — Durability/recovery | 10% | Mất data khi lỗi cơ bản | Phục hồi thủ công được | Recovery theo RPO/RTO cam kết |
| D1 — HA correctness | 20% | Double count hoặc false dedup | Hai replicas bình thường ổn, failover chưa thử | Đúng cả failover/rejoin/cluster isolation |
| Security/tenant isolation | 10% | Lộ dữ liệu/không kiểm soát | Có auth/TLS, thiếu kiểm thử vài quyền | Tenant isolation được xác minh |
| Operations/cost visibility | 10% | Không có telemetry | Có dashboard, thiếu SLO | Monitoring, runbooks và cost có bằng chứng |

**Cách chấm minh họa:**

```text
Weighted score = sum(weight_i × score_i / 5)
```

Ví dụ score Q1=5, Q2=4, R1=5, R2=3, D1=5, Security=5, Operations=4:

```text
20%×5/5 + 10%×4/5 + 20%×5/5 +
10%×3/5 + 20%×5/5 + 10%×5/5 + 10%×4/5
= 0.92 = 92%
```

Các trọng số và số điểm **chỉ là ví dụ**. Một tổ chức có thể ưu tiên retention hơn HA hoặc ngược lại. Tuy nhiên **P0 gate phải đứng trên điểm trung bình**: backend đạt 92% mà lỗi tenant isolation hoặc double count HA **vẫn không được nghiệm thu**.

### 17.1. Quy tắc PASS/FAIL/N/A

- **PASS:** đã chạy test, có timestamps, selectors, API output và metric evidence phù hợp SLO.
- **FAIL:** đã kiểm tra và có bằng chứng vi phạm điều kiện bắt buộc.
- **NOT TESTED:** chưa có test data/hạ tầng/quyền đủ để kết luận.
- **N/A:** yêu cầu không áp dụng theo thiết kế đã được phê duyệt, ví dụ hệ thống chỉ có một sender không có HA.

Không dùng N/A để che một yêu cầu khó kiểm tra như retention 365 ngày.

### 17.2. Ngưỡng SLO và sự khác nhau giữa ví dụ và cam kết

Một bảng **giả lập**:

| KPI | Ngưỡng ví dụ | Cách đo |
| --- | --- | --- |
| Freshness p95 | dưới 2 phút | Canary timestamp source vs receiver query |
| Query p95 gần hiện tại | dưới 3 giây | Instant/range queries có cùng workload |
| Query p95 30 ngày | dưới 15 giây | Long-range test set với step đã định |
| Retention | ít nhất 180 ngày | Query dữ liệu thật đủ tuổi, storage evidence |
| HA double-count deviation | dưới 2% so baseline | Fixture request counter/rate, điều kiện ổn định |
| HA failover gap | dưới 60 giây | Controlled replica stop/rejoin trong lab |

Mọi số ở đây là **ngưỡng học tập**, không phải default của Thanos, Mimir hoặc Prometheus. Để nghiệm thu thực tế, các đội phải thống nhất traffic profile, scrape interval, cardinality, error budget, query type và tenant policy.

## 18. Bài tập vận dụng có đáp án

### Bài 1 — HTTP 2xx có đủ để nghiệm thu receiver?

Sender nhận HTTP 200/204 khi remote write. Nhóm vận hành đánh dấu receiver “đã hoàn chỉnh”.

**Đáp án:** **Chưa đủ.** HTTP success xác nhận một bước trong write path, không bảo đảm query API, retention, HA dedup hoặc durability toàn hệ thống. Cần test ít nhất Q/R/D theo policy và có evidence từ read API, storage/compactor, HA scenario.

### Bài 2 — Endpoint nhận không trả PromQL

Một backend có `https://write.example.org/api/v1/push` trả success, nhưng GET `/api/v1/query` trên host đó trả 404. Backend hỏng không?

**Đáp án:** Không nhất thiết. Ingest endpoint và query frontend/querier có thể là **hai dịch vụ khác nhau**. Phải tìm read endpoint đúng trong tài liệu provider và xác minh auth/tenant. Chỉ báo không đáp ứng Q nếu backend **không có read path phù hợp yêu cầu** hoặc read path được công bố vẫn lỗi.

### Bài 3 — Chênh lệch giữa mẫu gửi và mẫu query

Sender có sample timestamp 10:03:00, receiver query mới nhất 10:01:30.

**Đáp án:** Freshness lag quan sát xấp xỉ `90 giây`. Cần kiểm tra sender queue lag, ingest visibility và query cache, đồng thời đồng bộ cách đo timestamp. Nếu SLO p95 dưới 2 phút, một lần đo 90 giây **không đủ chứng minh cả p95 đã đạt**.

### Bài 4 — Tính số điểm của range query

Query range 2 giờ, step 30 giây, có 20 series liên tục.

**Đáp án:**

```text
K = floor((2×3600)/30)+1 = 241
Returned points ≈ 20×241 = 4.820
```

Đây là output ước lượng, không phải chi phí samples engine đã đọc hoặc số samples receiver lưu.

### Bài 5 — Vì sao local có data mà remote rỗng?

Local Prometheus A có `up{job="node"}`, remote không có. `write_relabel_configs` chỉ giữ `job="checkout"`.

**Đáp án:** Node metrics **không được gửi tới receiver**, nên remote query rỗng là đúng với policy của sender. Không phải lỗi retention hoặc query frontend. Cần xem lại mục tiêu thu thập hoặc điều chỉnh write relabeling theo quy trình được phê duyệt.

### Bài 6 — Cửa sổ WAL có bảo đảm mất mạng 2 giờ không?

Một nhóm nói “Remote write có WAL nên mất mạng 2 giờ là chắc chắn không mất samples”.

**Đáp án:** **Không thể bảo đảm cứng.** Tài liệu tuning nêu rủi ro mất samples khi outage vượt khoảng WAL replay điển hình (khoảng hai giờ), nhưng window thực phụ thuộc compaction, WAL, tốc độ ingest và sender version. Cần có test, SLO và cơ chế replay/backfill/backup nếu cần RPO mạnh hơn.

### Bài 7 — Cùng metric, hai replicas, QPS nhân đôi

Một exporter xử lý 100 req/s, cả Prometheus A và B cùng scrape. Query remote `sum(rate(http_requests_total[5m]))` trả xấp xỉ 200 req/s.

**Đáp án:** Có thể backend đang giữ cả hai HA copies mà query không dedup. Kiểm tra `cluster/replica` labels, Mimir HA tracker hoặc Thanos Querier dedup. Không chia tổng cho 2 như sửa lỗi lâu dài vì khi một replica chết kết quả lại thấp hơn thật.

### Bài 8 — Mimir có thể trả HTTP 202 cho non-leader vì sao?

Mimir HA tracker đã bật, sender B không phải leader, remote write từ B có response HTTP 202.

**Đáp án:** Theo tài liệu Mimir, đây có thể là **dedup drop có chủ đích** cho non-elected replica, không nhất thiết là lỗi. Cần xem message/metrics HA tracker, đối chiếu query từ leader và trạng thái failover; không cộng tất cả 2xx thành số samples đã lưu.

### Bài 9 — Thiếu nhãn replica

Hai Prometheus cùng gửi samples với `cluster="test-east"` nhưng chỉ A có `__replica__`; B không có. Mimir HA tracker được bật.

**Đáp án:** Không thể coi dedup đã đạt; tài liệu Mimir nêu trường hợp thiếu cluster/replica labels có thể được nhận mà **không khử trùng lặp**. Phải sửa external labels/policy và kiểm tra metric data gửi thực sự, không tự gán PASS chỉ vì enable HA tracker.

### Bài 10 — Thanos Querier có hai lines khi `dedup=false`

Hai series giống nhau trừ label `replica` xuất hiện khi truy vấn với `dedup=false`, chỉ còn một series logic khi `dedup=true`.

**Đáp án:** Đây là hành vi phù hợp với **query-time dedup** khi Querier khai báo đúng replica labels và các nguồn khác biệt chỉ ở replica dimension. Phải tiếp tục kiểm tra failover, counter rates và cluster separation; không suy tất cả metrics tự động dedup đúng chỉ từ một phép đo.

### Bài 11 — Có thể drop `cluster` để giảm cardinality?

Hai clusters `prod-east` và `prod-west` có cùng hostname/port và cùng tên metric. Một đề xuất xóa nhãn `cluster` để dedup.

**Đáp án:** **Không**. Đây là **hai nguồn dữ liệu thật**, không phải bản sao HA. Bỏ cluster có thể gây collisions hoặc false dedup, làm mất dữ liệu và sai scope. Giữ tenant/cluster identity; chỉ xem replica label là dimension dư thừa khi đã xác minh topology.

### Bài 12 — Ingest replication factor 3 có loại HA duplicates không?

Backend lưu ba copies vật lý vì reliability, trong khi hai sender HA cùng scrape target.

**Đáp án:** **Không tự động.** Storage replication bảo vệ khi node/zone mất; HA scrape dedup là bài toán dữ liệu logic của hai senders. Cần test hai lớp riêng, không lấy replication factor làm bằng chứng D PASS.

### Bài 13 — Thanos retention raw 30d, 1h 365d

Một nhóm muốn zoom vào outage 1 phút xảy ra 90 ngày trước.

**Đáp án:** Khi raw 15s chỉ giữ 30 ngày, dữ liệu 90 ngày có thể chỉ còn 5m/1h downsampled. Không thể hứa độ chính xác raw phút ở 90 ngày. Phải đổi retention/resolution policy nếu đây là yêu cầu P0, cân nhắc chi phí object store.

### Bài 14 — Mimir có retention nhưng không có per-series delete

Mimir giữ toàn bộ metrics 180 ngày, team cần xóa riêng series mang email khách hàng ngay lập tức.

**Đáp án:** Theo tài liệu Mimir, không hỗ trợ Prometheus Delete Series API hoặc per-series retention theo cách đó. Phải xử lý nhãn email tại nguồn, kiểm kê tenant/backup/remote copies và làm việc với cơ chế xóa được sản phẩm/hạ tầng hỗ trợ; không chạy một HTTP endpoint suy đoán.

### Bài 15 — Có 180 ngày retention nhưng 90 ngày query rỗng

Compactor đang lỗi, store gateways không thấy blocks và sender bắt đầu remote write mới tuần trước.

**Đáp án:** Retention setting không chứng minh dữ liệu đã từng có hoặc query được. Cần xác định có dataset 90 ngày không, blocks đã upload/compact chưa, object store có data không, query layer/tenant đúng không. Nếu chưa từng gửi dữ liệu 90 ngày thì query rỗng không phải lỗi retention.

### Bài 16 — HTTP 200 có warnings của Thanos

Thanos Querier trả HTTP 200 và chuỗi values nhưng có warnings vì một StoreAPI không phản hồi.

**Đáp án:** Đây có thể là **partial response**. Nếu dashboard dùng để tính SLO/toàn cluster, kết quả thiếu một phần là không đáng tin dù HTTP thành công. Cần policy abort/fail cho các queries bắt buộc đầy đủ và hiển thị warnings rõ cho exploratory workloads.

### Bài 17 — p95 không đổi có nghĩa dedup đúng?

Khi bật hai replicas, tổng request count tăng gấp đôi nhưng p95 latency gần như giống cũ.

**Đáp án:** **Không.** Nhân đôi mọi bucket trong cùng phân phối có thể không đổi p95 ước lượng, nhưng request volume, số lỗi và chi phí lưu trữ bị nhân đôi. Cần test QPS/counts/HA labels riêng, không chỉ so p95.

### Bài 18 — Query frontend trả stale cache

Receiver ACK canary mới nhưng query từ frontend chưa thấy sample; query từ ingester debug thấy đã nhận.

**Đáp án:** Cần xác định độ trễ **read visibility** do cache/consistency/query path, không tự quy cho remote-write queue. Kiểm tra cache TTL, tenant và read-after-write policy của backend. Nếu có SLO freshness, đo end-to-end từ sample timestamp tới query-visible qua endpoint mà người dùng thật sử dụng.

### Bài 19 — Bài toán điểm nghiệm thu

Trọng số Q1=20%, Q2=10%, R1=20%, R2=10%, D1=20%, Security=10%, Operations=10%. Điểm lần lượt 5,4,5,3,5,5,4 trên thang 5.

**Đáp án:**

```text
0,20×5/5 + 0,10×4/5 + 0,20×5/5 +
0,10×3/5 + 0,20×5/5 + 0,10×5/5 + 0,10×4/5
= 0,92 = 92%
```

Tuy nhiên nếu Security hoặc HA correctness là P0 nhưng FAIL, **không nghiệm thu** dù điểm tổng cao.

### Bài 20 — Dừng replica A rồi dịch vụ vẫn UP có đủ không?

Trong lab, dừng Prometheus A, query từ backend vẫn có `up` của checkout. Team báo HA dedup failover PASS.

**Đáp án:** Chưa đủ. Series có thể được giữ từ sample cũ theo lookback; kiểm tra **timestamp của sample mới, độ dài gap, leader election, QPS/counts, labels** và trạng thái sau khi A quay lại. Một instant `up=1` không chứng minh data mới liên tục hoặc không double count khi rejoin.

### Bài 21 — Xóa local Prometheus có xóa long-term backend không?

Người vận hành gọi `delete_series` trên local Prometheus và nghĩ metrics ở remote long-term storage cũng bị xóa.

**Đáp án:** **Không tự động.** Local TSDB deletion/tombstones không tương đương lệnh xóa dữ liệu remote write đã gửi. Retention/deletion ở backend/backup là quy trình riêng, phải đối chiếu khả năng của từng sản phẩm.

### Bài 22 — Retention hết hạn nhưng object bytes vẫn còn

Data quá 180 ngày không query được, nhưng bucket vẫn có objects cũ hoặc snapshot.

**Đáp án:** Có thể có soft-delete delay, compactor/lifecycle chưa hard delete, object versioning, backup hoặc replica storage. Phải đo **query visibility, logical retention và physical deletion** tách biệt. Nếu là yêu cầu compliance, phải xử lý mọi bản sao theo chính sách.

### Bài 23 — Remote Write v2 hỗ trợ metadata thì đọc metadata chắc chắn đúng?

Sender bật protobuf message v2 và receiver ACK, nhưng HTTP `/metadata` trên query frontend không trả HELP/TYPE.

**Đáp án:** Protocol v2 có cơ chế mang metadata cùng time series, nhưng receiver/query layer có thể không lưu, không expose hoặc không tương thích đầy đủ theo version. Phải kiểm tra end-to-end metadata API; ACK không đủ chứng minh Q pass cho tính năng này.

### Bài 24 — Một worker/query node chậm có phải bật partial luôn?

Một team muốn cấu hình Thanos Querier bỏ qua mọi StoreAPI chậm để dashboard nhanh.

**Đáp án:** Chỉ phù hợp với use case chấp nhận dữ liệu thiếu và có warnings hiển thị. Với SLO, billing hoặc alerting quan trọng, partial response có thể tạo **tổng sai nhưng trông hợp lệ**. Ưu tiên tính đúng/completeness và quản lý timeout phù hợp.

## 19. Checklist vận hành và nghiệm thu production

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| **Kiến trúc write/read rõ?** | Có sơ đồ sender → receiver → ingester/object store → query frontend/querier |
| Endpoint write đúng? | Đường URL, auth, TLS, tenant và HTTP status được xác minh |
| Endpoint read đúng? | Grafana/API clients trỏ tới querier/frontend được cấp quyền, không nhầm write endpoint |
| Protocol phù hợp? | Remote Write v1/v2, protobuf message và version receiver được kiểm chứng |
| Sample types được thử? | Float counter/gauge, classic/native histograms, exemplars theo nhu cầu |
| Metadata bảo toàn? | TYPE/HELP/UNIT/created timestamp nếu yêu cầu có test độc lập |
| External labels đúng? | Cluster/environment/replica được thêm đúng ở sender và thấy ở remote |
| Write relabeling được review? | Không drop metric/label cần thiết trước remote write |
| Tenant identity an toàn? | Không nhầm nhãn metric với tenant auth/header/permissions |
| Query canary hiện tại? | Có sample mới đúng nhãn, timestamp và SLO freshness |
| Query range đúng? | Đủ samples/thời điểm yêu cầu, không có gaps bất thường |
| Rate/counter chính xác? | Cùng evaluation time, có xử lý reset và dedup |
| Histogram p95 đúng? | Classic buckets/native sample được hỗ trợ và tổng hợp đúng |
| Staleness được thử? | Target mất scrape không bị hiểu là healthy mãi mãi |
| Query partial response rõ? | Warnings không bị bỏ qua; SLO queries có chính sách completeness |
| Query latency đáp ứng? | Có p50/p95 và error budget cho recent/long history |
| Query frontend/cache được hiểu? | Có policy consistency và read-after-write freshness |
| Local retention rõ? | Sender TSDB và receiver hot retention được định nghĩa |
| Long-term retention rõ? | Bucket/compactor và per-tenant overrides theo chính sách |
| Độ phân giải rõ? | Raw, 5m, 1h và thời điểm chuyển mức theo yêu cầu |
| Historical evidence có thật? | Query dữ liệu đủ tuổi, không giả định retention chỉ từ config |
| Compactor hoạt động? | Có metrics last success/failure, bucket discovery, deletion và backlog |
| Dữ liệu hết hạn được dọn? | Query visibility và physical object/backup lifecycle đều được xét |
| HA topology có xác minh? | Hai replicas thực sự scrape cùng target, khác replica label |
| Cấu hình dedup đúng backend? | Mimir HA tracker hoặc Thanos Querier theo policy/version |
| Không double count? | Request rate/count đối chứng trong trạng thái cả hai khỏe |
| Không false dedup? | Hai clusters/tenants độc lập không bị gộp nhầm |
| Failover/rejoin đúng? | Có timeline gaps/leader changes và số liệu sau recovery |
| Ingest replication phân biệt HA? | Storage copies không bị coi là dedup của senders |
| Sender backlog giám sát? | Pending, retries, failed, dropped, WAL lag và sent timestamps |
| Receiver ingest giám sát? | Accepted/rejected/deduplicated, limits và resource health |
| Data-loss window được hiểu? | WAL replay window, outage RPO và backfill policy có bằng chứng |
| Quota/cardinality phù hợp? | Active series, samples/s, label dimensions không gây bất ổn |
| Auth/TLS được bảo vệ? | Không lộ token, có RBAC và audit |
| Data residency/compliance rõ? | Storage region, backups, privacy và delete policy đã review |
| Không chạy mutation production để test? | Load/failover/retention test chỉ ở lab hoặc qua historical evidence |
| Kết quả có phân loại? | Mỗi Q/R/D = PASS/FAIL/NOT TESTED/N/A có lý do |
| Điều kiện P0 không bị che bởi điểm số? | Mọi P0 được xác nhận, không lấy weighted score thay thế |
| Đã có owner/rollback? | Sign-off, runbook, alert thresholds, test evidence và phiên bản cấu hình |

## 20. Tóm tắt: phương pháp ra quyết định có thể kiểm chứng

Khi đánh giá một **hệ thống nhận dữ liệu remote write**, nên hỏi theo đúng thứ tự:

```text
1. Dữ liệu có đến receiver đúng tenant/labels không?
            |
            v
2. Dữ liệu đó có query được qua read API thật không?
            |
            v
3. Nó có được lưu đủ lâu, đúng resolution và khôi phục được không?
            |
            v
4. Nếu có HA replicas, kết quả có còn là một nguồn logic không?
            |
            v
5. Khi lỗi mạng/node/compactor/query store, kết quả và cảnh báo ra sao?
            |
            v
6. Có bằng chứng PASS/FAIL, SLO và quy trình vận hành chưa?
```

### 20.1. Năm nguyên tắc quan trọng nhất

1. **Nhận thành công ≠ truy vấn được.** Remote-write HTTP ACK là một trạng thái của write path. Read path, data visibility, API compatibility và PromQL correctness cần test riêng.
2. **Retention config ≠ retention đã được chứng minh.** Phải có dữ liệu thật đủ tuổi, kiểm tra raw/downsampled resolutions, object storage, compactor và chính sách backup/xóa.
3. **HA replication ≠ HA dedup.** Hai Prometheus cùng scrape một workload cần cơ chế khử trùng lặp **theo ngữ nghĩa bản sao**, không chỉ storage replication factor; không cộng đôi cũng không gộp nhầm clusters.
4. **Dedup tại ingest khác dedup tại query.** Mimir HA tracker có thể loại samples non-leader khi nhận; Thanos Querier có thể gộp các replica series lúc đọc. Mỗi cách có rủi ro, telemetry và quy trình failover riêng.
5. **Đánh giá bằng bằng chứng end-to-end.** Dùng canary timestamp, local/remote PromQL đối chứng, HA failover, historical queries, backend metrics, warnings, tenant permissions và kết quả có phân loại; không điền PASS từ một ảnh dashboard.

### 20.2. Khi nào có thể chấp nhận một hệ thống nhận?

Một receiver có thể được nghiệm thu cho workload cụ thể khi:

- **Q:** PromQL/API và dữ liệu mới/lịch sử đáp ứng nhu cầu người dùng, không báo kết quả sai do missing labels, partial responses hoặc sample-type incompatibility.
- **R:** retention và khôi phục có bằng chứng theo SLO, không chỉ lời hứa “đã đưa lên object storage”.
- **D:** HA dedup được chứng minh đúng hoặc được ghi N/A hợp lệ; không double count/false dedup trong tình huống yêu cầu.
- **Bảo vệ:** authentication, tenant isolation, query/ingest limits và data deletion/backups đáp ứng quy định.
- **Vận hành:** biết giám sát queue lag, ingest/drop, compactor, StoreAPI, query latency và failover, có runbook/owner/rollback.

Một receiver đạt đầy đủ trên lab 7 ngày nhưng chưa có dữ liệu lịch sử 180 ngày **chỉ được ghi PASS cho những tiêu chí đã thật sự kiểm thử**. Sự minh bạch về khoảng trống bằng chứng quan trọng hơn một điểm số tổng đẹp.

### Tài liệu tham khảo chính thức

- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL, queue shards, memory/backpressure và rủi ro mất dữ liệu khi đích remote write gián đoạn lâu.
- [Prometheus — Configuration: remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write): `external_labels`, `queue_config`, `write_relabel_configs` và lựa chọn protobuf message.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): phạm vi giao thức gửi samples cơ bản.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): kiểu message mới, metadata/exemplars/native histograms và các quy tắc receiver/retries; xem trạng thái hỗ trợ theo phiên bản.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query/query_range, series/labels, timestamps, status/warnings và yêu cầu đối chiếu với query API thực.
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/): điều kiện tính năng histogram tại scrape, remote write và query.
- [Thanos — Receive](https://thanos.io/tip/components/receive.md/): kiến trúc Receive, hashring, local retention, tenant và ingestion limits.
- [Thanos — Query](https://thanos.io/tip/components/query.md/): Query API, replica labels, `dedup` và partial response strategies.
- [Thanos — Compactor](https://thanos.io/tip/components/compact.md/): long-term object store, compaction, raw/5m/1h retention và downsampling.
- [Grafana Mimir — Configure HA deduplication](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/): cluster/replica labels, HA tracker, leader selection và non-leader handling.
- [Grafana Mimir — Configure metrics storage retention](https://grafana.com/docs/mimir/latest/configure/configure-metrics-storage-retention/): compactor retention, per-tenant overrides, giới hạn per-series deletion.
- [Grafana Mimir — Query frontend](https://grafana.com/docs/mimir/latest/references/architecture/components/query-frontend/): read path, caching, splitting và sharding.
- [Grafana Mimir — Compactor](https://grafana.com/docs/mimir/latest/references/architecture/components/compactor/): soft/hard block deletion, compaction và storage retention.
- [Grafana Mimir — Runbooks](https://grafana.com/docs/mimir/latest/manage/mimir-runbooks/): query consistency, ingest/read health và quy trình xử lý lỗi.
