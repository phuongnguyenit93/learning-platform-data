# Cấu hình đích remote_write, external_labels và xác thực trong Prometheus

## 1. Bài toán: dữ liệu đã rời Prometheus nhưng có truy vấn được không?

Một hệ thống có Prometheus tại hai cụm Kubernetes `prod-east` và `prod-west`. Mỗi Prometheus chỉ giữ dữ liệu cục bộ 15 ngày, trong khi nhóm vận hành muốn giữ metrics 90 ngày và truy vấn tổng hợp từ một backend lưu trữ từ xa. Họ thêm cấu hình `remote_write`, sau đó thấy local Grafana vẫn chỉ có 15 ngày dữ liệu. Đồng thời, một số series của hai cụm bị trộn vào nhau; logs gửi remote báo HTTP 401.

Ba vấn đề tưởng giống nhau nhưng thực ra thuộc **ba lớp khác biệt**:

1. **Đích gửi:** `remote_write.url` phải trỏ chính xác tới endpoint **nhận giao thức Prometheus Remote Write**, không phải URL giao diện Grafana, query endpoint hay trang chủ backend.
2. **Định danh:** `global.external_labels` nên gắn các nhãn ổn định như `cluster`, `environment`, `replica` khi cần phân biệt nguồn và tránh va chạm giữa các Prometheus servers.
3. **Xác thực:** Prometheus phải được cấp credential hợp lệ, kết nối TLS an toàn và đúng tenant/authorization policy của phía receiver.

Một điểm quan trọng thứ tư: **remote write là hành động gửi dữ liệu, không tự bổ sung truy vấn remote-read vào local Prometheus**. Grafana phải sử dụng datasource/query layer thích hợp để xem lịch sử tại remote storage.

Bài thuộc chương **Lưu trữ từ xa** của module `OBSERVABILITY_METRICS_PROMETHEUS`; trọng tâm trực tiếp theo `menuLevel2` là **“Cấu hình đích remote_write, external_labels và xác thực”**. Nội dung gắn với toàn bộ luồng thu thập metrics, service discovery, relabeling, TSDB, PromQL, recording/alerting rules, Grafana, hiệu năng và cardinality.

### Mục tiêu học tập

Sau bài, bạn có thể:

- Mô tả đường đi **scrape → local TSDB/WAL → remote-write queue → endpoint nhận**.
- Viết cấu hình `remote_write` hợp lệ và phân biệt endpoint ingest, endpoint query và Grafana.
- Đặt `external_labels` để nhận diện cluster, region, environment, replica mà không tạo cardinality động.
- Hiểu quy tắc **external labels không ghi đè nhãn đã tồn tại** và thứ tự áp dụng `write_relabel_configs`.
- Cấu hình xác thực `basic_auth`, Bearer token, TLS/mTLS, OAuth2 hoặc provider signing theo chính sách.
- Bảo vệ credentials bằng secret mounts, files, network policy và TLS, tránh ghi token trong YAML/Git/log.
- Giải thích sự khác nhau giữa Remote Write 1.0 và 2.0 về protocol/message, metadata, native histograms và compatibility.
- Đọc self-metrics về pending samples, lag, retries/failures, shards và resource usage để chẩn đoán.
- Thiết kế lab sender/receiver **cô lập**, chứng minh series thực sự tới remote và đọc được.
- Xử lý HTTP 401/403, 404, 400, 429, 5xx, TLS/DNS, out-of-order, duplicate series và mất dữ liệu khi outage kéo dài.
- Phân biệt local retention, remote retention, HA, backup, remote read và multi-tenant ingestion.

## 2. Kiến trúc remote write: ai gửi, ai nhận, ai query?

```mermaid
flowchart LR
    EXP["Ứng dụng / Node Exporter"] -->|"scrape"| PROM["Prometheus sender"]
    PROM -->|"local ingest"| TSDB["Local TSDB + WAL"]
    TSDB --> RW["Remote write manager<br/>shards + queues + retries"]
    RW -->|"HTTP POST, Protobuf + Snappy"| GATE["Ingress / auth / tenant gateway"]
    GATE --> BACK["Remote-write receiver<br/>remote metrics backend"]
    BACK --> STORE["Long-term storage"]
    GRAF["Grafana / query client"] -->|"PromQL/query API riêng"| QUERY["Remote query layer"]
    QUERY --> STORE
```

Trong thiết kế phổ biến:

- **Sender:** Prometheus thu thập/ghi local TSDB, sau đó đọc các samples mới thông qua WAL để đẩy đến remote destination.
- **Receiver:** backend hoặc gateway hỗ trợ Prometheus Remote Write protocol; nó xác thực, validate, xử lý và lưu samples.
- **Query layer:** API dùng để truy vấn dữ liệu đã lưu. Một backend có thể cung cấp cả ingest và query endpoint, nhưng chúng **không nhất thiết cùng URL**.

### 2.1. Không nhầm các endpoint

| Đối tượng | URL minh họa | Được dùng cho |
| --- | --- | --- |
| Remote write ingest | `https://metrics.example.net/api/v1/write` | `remote_write.url` khi backend công bố endpoint này |
| Remote PromQL query API | `https://query.example.net/api/v1/query` | Grafana Prometheus-compatible datasource/query client |
| Remote query range | `https://query.example.net/api/v1/query_range` | Đồ thị lịch sử |
| Grafana giao diện | `https://grafana.example.net` | Người xem dashboard |
| Prometheus local API | `http://prometheus:9090/api/v1/query` | Truy vấn local TSDB, trừ khi có remote read config |
| Alertmanager API | `https://alertmanager.example.net/api/v2/alerts` | Alert lifecycle, **không** dùng làm remote-write ingest |

Tất cả hostname `example.net` là **placeholder minh họa**, không phải endpoint production. URL thực tế phụ thuộc nhà cung cấp và phiên bản sản phẩm. Có backend dùng path khác `/api/v1/write`: **không đoán endpoint từ ví dụ**.

### 2.2. Remote write không tự xóa dữ liệu local

Khi bật `remote_write`:

- Prometheus tiếp tục giữ dữ liệu local theo `--storage.tsdb.retention.time` hoặc `--storage.tsdb.retention.size`.
- Remote backend áp dụng **retention riêng**.
- Dữ liệu local không tự trở thành một cache cho backend remote.
- Một query gửi tới local Prometheus thông thường vẫn truy vấn local TSDB; cần cấu hình query layer/remote read nếu muốn kết hợp nguồn khác.
- Recording rules local vẫn chạy trên dữ liệu local; remote write có thể gửi cả kết quả recording rules khi chúng nằm trong WAL và không bị lọc.

### 2.3. Remote write không phải push trực tiếp từ ứng dụng

Ứng dụng thường vẫn expose `/metrics` để Prometheus scrape. Prometheus biến samples thành dữ liệu trong WAL và gửi remote.

`remote_write` **không** yêu cầu ứng dụng thay đổi exporter sang một client HTTP tự POST remote write. Nếu ứng dụng cần push metrics theo kiến trúc khác, đó là quyết định về collector/OTLP/Pushgateway, không phải cấu hình `remote_write` của Prometheus.

## 3. Các quyết định thiết kế trước khi viết YAML

Trước khi bật remote write, xác định:

1. **Dữ liệu cần gửi:** tất cả scraped series hay chỉ một subset? Có được gửi nhãn/metrics nhạy cảm ra ngoài không?
2. **Backend nào nhận:** có hỗ trợ Remote Write, message 1.0 hay 2.0, classic/native histogram, exemplars và metadata không?
3. **Endpoint:** URL scheme/host/path và có reverse proxy/tenant gateway không?
4. **Xác thực:** Bearer, Basic, OAuth2, mTLS, SigV4 hoặc provider-specific identity.
5. **Nhãn nguồn:** `cluster`, `environment`, `replica` nào phải duy nhất/ổn định?
6. **Retention/cost:** remote retention, bytes/day, active series, histogram buckets và cardinality.
7. **Backpressure:** outbound throughput, shards, queue capacity, outage tolerance, WAL window.
8. **Giám sát độc lập:** ai cảnh báo khi data không đến remote dù local Prometheus vẫn up?
9. **Khả năng kiểm chứng:** remote query endpoint và canary series nào dùng để xác nhận ingest?
10. **Cách rollback:** bỏ remote write có để lại duplicate hoặc gap? Có cần thay query/data source không?

### 3.1. Ví dụ yêu cầu triển khai

| Điều kiện | Giá trị giả định | Hệ quả |
| --- | --- | --- |
| Prometheus source | prod-east / replica-a | Gắn labels nguồn rõ ràng |
| Scrape interval | 15s | Tốc độ samples không nhỏ; cần đo throughput |
| Local retention | 15d | Truy vấn local chỉ có lịch sử tương ứng |
| Remote retention | 90d | Backend có policy riêng |
| Endpoint | HTTPS remote ingest | Cần TLS và xác thực |
| Số series | 200.000 active | Dự báo queue, traffic và cardinality |
| Yêu cầu mất dữ liệu | Giới hạn theo hợp đồng vận hành | Cần theo dõi lag, retries và remote durability |
| Disaster recovery | Restore/query độc lập | Remote write không mặc định là TSDB backup |

Các số chỉ minh họa. Không có một `queue_config` phù hợp mọi workload.

## 4. Cấu hình remote_write tối thiểu

Trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

remote_write:
  - name: metrics-longterm-primary
    url: "https://metrics.example.net/api/v1/write"
```

Ý nghĩa:

- `remote_write` là **danh sách**, có thể chứa nhiều destination.
- `name` là tên cấu hình giúp phân biệt trong self-metrics/logs; nên duy nhất trong các cấu hình remote write.
- `url` là **đích nhận** Remote Write protocol, không phải URL Grafana.
- Khi chưa cấu hình auth, mẫu này chỉ hoạt động nếu receiver đã cho phép đúng cách. **Production nên có TLS và phương thức xác thực phù hợp.**

### 4.1. “HTTP 200 từ URL” chưa chứng minh endpoint nhận đúng

Remote Write là một giao thức POST với Protobuf + Snappy và headers phù hợp. Gọi:

```bash
curl -I https://metrics.example.net/api/v1/write
```

có thể trả `405 Method Not Allowed` dù endpoint đang phục vụ POST đúng. Ngược lại, một `GET /` trả 200 chỉ chứng minh web server còn sống, không chứng minh nó là remote-write receiver.

Kiểm chứng đúng nên dựa trên:

- Prometheus remote-write sender self-metrics.
- Receiver ingest logs/metrics.
- Một canary time series thực sự query được **từ remote backend**.
- Không có lỗi transport/auth/protocol trong quá trình gửi.

### 4.2. Một hay nhiều đích?

```yaml
remote_write:
  - name: primary-metrics
    url: "https://primary.example.net/api/v1/write"
  - name: secondary-metrics
    url: "https://secondary.example.net/api/v1/write"
```

Mỗi destination thường có remote-write queue, state và tài nguyên riêng. Việc nhân đôi đích có thể:

- Tăng outbound traffic/CPU/RAM.
- Tạo chi phí lưu trữ tại hai backend.
- Làm troubleshooting phức tạp (đích A thành công, B lỗi).
- Cần policy dữ liệu/tuân thủ phù hợp cho **cả hai** nơi.

Đây là *fan-out tới hai hệ thống*, không tự là HA của một backend. Nếu cả hai URL cùng đưa dữ liệu vào một tenant/cluster lưu trữ, cần kiểm tra hành vi duplicate ingest/dedup của provider.

## 5. external_labels: định danh nguồn trên đường ra ngoài

`global.external_labels` thêm nhãn khi Prometheus giao tiếp với hệ thống bên ngoài như remote storage, federation và Alertmanager.

Ví dụ:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east
    environment: production
    replica: prometheus-a
```

Một series local:

```text
http_requests_total{job="checkout",instance="10.0.1.20:8080",status="200"}
```

khi remote write có thể trở thành:

```text
http_requests_total{
  job="checkout",
  instance="10.0.1.20:8080",
  status="200",
  cluster="prod-east",
  environment="production",
  replica="prometheus-a"
}
```

Tuy nhiên **đừng mặc định nhãn này luôn được bổ sung nếu cùng tên đã tồn tại**.

### 5.1. Quy tắc xung đột labels

Giả sử scrape series đã có:

```text
up{job="node",instance="10.0.1.21:9100",cluster="edge-lab"}
```

và global config có:

```yaml
global:
  external_labels:
    cluster: prod-east
```

Khi gửi ra ngoài, Prometheus **chỉ thêm external label khi series chưa có label cùng tên**. Series này giữ `cluster="edge-lab"`, không bị ghi đè thành `prod-east`. Đây là quy tắc quan trọng của cấu hình Prometheus chính thức.

Vì vậy khi `cluster` trên metrics bị source instrumentation hoặc target relabeling đặt sai, **thêm external_labels không tự sửa sai**. Phải xử lý nguồn/nhãn chuẩn ở đúng pipeline.

### 5.2. external_labels không được lưu tự động vào local TSDB

Một instant query local:

```promql
up{cluster="prod-east"}
```

có thể trả **rỗng** nếu nhãn `cluster` chỉ tồn tại trong `global.external_labels`, không có trong series local.

Để kiểm tra external labels hiệu lực, đối chiếu:

- `/api/v1/status/config` trên Prometheus (quyền đọc phù hợp).
- Payload/series labels tại remote query backend.
- Nhãn của alert gửi ra Alertmanager.
- Mapping/source labels và remote write relabeling.

Không thay đổi recording rules local chỉ vì dashboard remote có nhãn bổ sung mà không xem khác biệt giữa local/remote.

### 5.3. Nên chọn labels nào?

| Nhãn | Giá trị ví dụ | Mục tiêu |
| --- | --- | --- |
| `cluster` | `prod-east` | Phân biệt Kubernetes/compute clusters |
| `environment` | `production` | Phân biệt prod/staging |
| `region` | `ap-southeast-1` | Hỗ trợ topology/DR |
| `replica` | `prometheus-a` | Phân biệt HA Prometheus replicas |
| `prometheus` | `observability/metrics` | Nhận diện Prometheus deployment theo quy ước |
| `tenant` | `team-payments` | Chỉ là dữ liệu metadata, **không thay auth tenancy** |

Chỉ gắn những nhãn ổn định và có ý nghĩa. Không dùng `request_id`, `user_id`, build timestamp, Pod UID thay đổi liên tục, hoặc snapshot UUID làm external label. Các giá trị ấy có thể tạo **series identity churn và remote cardinality**.

### 5.4. external_labels và Alertmanager

External labels có thể được thêm vào alerts khi gửi cho Alertmanager, giúp nhận diện nguồn. Nhưng HA alerting thường cần nhất quán labels để Alertmanager deduplicate hợp lý. Nếu dùng `replica` để phân biệt nguồn remote write, thiết kế **alert_relabel_configs** có thể loại replica label trước khi gửi alert theo chính sách HA, nhằm tránh notifications trùng.

Không tự xóa `replica` khỏi remote write chỉ để dedup alert: đây là **hai đường dữ liệu khác nhau**.

## 6. Chiến lược labels với nhiều clusters và HA replicas

### 6.1. Hai clusters, cùng job/instance

Giả sử cả hai clusters cùng có `job="node"`, `instance="node-exporter:9100"` vì DNS nội bộ được tái sử dụng. Không có cluster label, backend remote có thể coi chúng là cùng một series identity hoặc gặp sample collisions/out-of-order.

Đúng:

```text
up{job="node",instance="node-exporter:9100",cluster="prod-east"}
up{job="node",instance="node-exporter:9100",cluster="prod-west"}
```

### 6.2. Hai Prometheus replicas scrape cùng targets

```yaml
# Prometheus A
global:
  external_labels:
    cluster: prod-east
    replica: "a"
```

```yaml
# Prometheus B
global:
  external_labels:
    cluster: prod-east
    replica: "b"
```

Hai Prometheus có thể thu thập cùng targets ở timestamps hơi khác. Nếu **không có replica label**, backend có thể gặp dữ liệu cùng labelset từ hai senders và yêu cầu cơ chế dedup/out-of-order phù hợp.

Nếu **có replica label**, backend lưu hai series phân biệt; query layer phải được cấu hình biết rằng `replica` là nhãn HA để deduplicate khi cần. Hãy kiểm tra chính sách của backend: nó có thể cần HA tracker, leader election, exemplar duplication rules hoặc lớp query dedup.

**Không giả định** thêm `replica` tự động làm dữ liệu remote được deduplicate; nó chỉ tạo định danh khác biệt.

### 6.3. Khi nào cluster label ở target và ở external labels?

Có hai mô hình:

1. **Cluster label trong từng scrape target**: local PromQL có thể lọc theo cluster, remote giữ nguyên.
2. **Cluster label chỉ trong external_labels**: tiện cho một Prometheus chuyên một cluster; remote query có nhãn, local TSDB không tự có.

Một tổ chức nên chọn quy tắc nhất quán. Nếu Prometheus scrape targets từ **nhiều clusters**, một `external_labels.cluster` tĩnh không thể mô tả đúng tất cả targets; cần labels theo target/series ở nguồn.

### 6.4. Thay đổi external labels giữa chừng

Nếu đổi từ `cluster=prod-east` sang `cluster=production-e1`, remote backend sẽ nhìn thấy **labelset mới**, tức series mới. Dashboard, alert dedup, retention/cardinality và query selectors có thể bị ảnh hưởng.

Hãy lập migration plan, cập nhật Grafana queries, phân biệt old/new history và đánh giá duplicate counting trong giai đoạn song song.

## 7. write_relabel_configs: lọc/biến đổi mẫu riêng cho đích remote

`write_relabel_configs` áp dụng lên các samples **trước khi gửi tới remote endpoint**, **sau bước bổ sung external labels**. Nó không giống `relabel_configs` trước scrape hay `metric_relabel_configs` sau scrape trước ingest.

```mermaid
flowchart LR
    SD["Discovered targets"] --> TR["relabel_configs"]
    TR --> SCR["Scrape exporter"]
    SCR --> MR["metric_relabel_configs"]
    MR --> TS["Local TSDB / WAL"]
    TS --> EL["global.external_labels<br/>if label absent"]
    EL --> WR["remote_write.write_relabel_configs"]
    WR --> SEND["Remote-write queue / POST"]
```

### 7.1. Lọc chỉ metrics cần gửi

Ví dụ chỉ gửi `up`, `http_requests_total` và các classic HTTP histogram components:

```yaml
remote_write:
  - name: service-sli-subset
    url: "https://metrics.example.net/api/v1/write"
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "up|http_requests_total|http_request_duration_seconds_(bucket|sum|count)"
        action: keep
```

**Hệ quả:** metrics khác vẫn có thể tồn tại trong local TSDB nhưng không được gửi tới đích remote này. Alert, recording rules và dashboards tại remote backend sẽ không thấy dữ liệu bị filter; đừng nhầm với scrape bị lỗi.

Cẩn trọng: nếu dịch vụ thực dùng tên `http_server_requests_seconds_count` hoặc native histogram, bộ lọc trên sẽ loại dữ liệu bạn muốn giữ. Đối chiếu exposition thực và kiểm thử canary.

### 7.2. Chỉ gửi production theo external label

```yaml
global:
  external_labels:
    environment: production

remote_write:
  - name: prod-only
    url: "https://metrics.example.net/api/v1/write"
    write_relabel_configs:
      - source_labels: [environment]
        regex: "production"
        action: keep
```

Vì `write_relabel_configs` chạy sau external labels, rule có thể dùng `environment` được bổ sung. **Nhưng** nếu một series local đã có `environment=staging`, external label sẽ không ghi đè; sample bị drop bởi `keep`. Điều này thường là đúng nếu dataset trộn môi trường.

### 7.3. Mẫu sai: xóa cluster bằng labeldrop bừa bãi

```yaml
write_relabel_configs:
  - regex: "cluster|replica"
    action: labeldrop
```

Nếu hai senders có cùng `job,instance,...`, xóa `cluster` hoặc `replica` có thể khiến series remote va chạm, duplicate hoặc out-of-order. Đừng “giảm cardinality” bằng cách loại những nhãn dùng để phân biệt nguồn.

### 7.4. Lọc nhãn nhạy cảm

Một tổ chức có thể áp dụng `labeldrop` để loại một số nhãn bị cấm gửi ra ngoài. Nhưng cần kiểm tra:

- Nhãn đó có làm hai series khác nhau **trở nên giống nhau** không?
- Các samples đã chứa giá trị nhạy cảm trong **tên metric/nhãn khác** không?
- Receiver có yêu cầu nhãn đó để định tuyến tenancy không?
- Việc loại nhãn chỉ ở remote có đáp ứng đúng chính sách dữ liệu không?

Tốt nhất **không instrument PII vào metrics ngay từ nguồn**. `write_relabel_configs` không phải phép làm sạch dữ liệu nhạy cảm hoàn chỉnh.

### 7.5. Mỗi đích có thể có bộ lọc riêng

```yaml
remote_write:
  - name: long-term-all
    url: "https://archive.example.net/api/v1/write"

  - name: business-sli
    url: "https://sli.example.net/api/v1/write"
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "http_requests_total|http_request_duration_seconds_.*"
        action: keep
```

Backend A nhận rộng, backend B chỉ nhận SLI subset. Vì vậy chi phí, retention, dashboard và alerting ở hai nơi khác nhau. Phải ghi rõ data contract cho từng remote destination.

## 8. Basic authentication: tên người dùng và password file

Khi receiver/gateway yêu cầu Basic Auth:

```yaml
remote_write:
  - name: longterm-basic
    url: "https://metrics.example.net/api/v1/write"
    basic_auth:
      username: "prometheus-prod-east"
      password_file: "/etc/prometheus/secrets/remote-write-password"
```

Đây là cấu hình minh họa; file password **phải tồn tại trong filesystem của tiến trình Prometheus** và có quyền đọc tương ứng.

### 8.1. Không ghi password thẳng vào Git

Tránh:

```yaml
basic_auth:
  username: "prometheus"
  password: "super-secret-value"
```

Dù Prometheus có thể parse cấu hình dạng inline, plaintext trong repository, CI logs, manifests hoặc ticket là rủi ro rò rỉ. Dùng secret manager, Kubernetes Secret volume hoặc file mount với permissions phù hợp.

### 8.2. Quy tắc mutual exclusion

Trong `basic_auth`:

- `username` và `username_file` loại trừ nhau.
- `password` và `password_file` loại trừ nhau.

Không cấu hình đồng thời cả hai cách cho cùng một giá trị.

### 8.3. Basic Auth bắt buộc đi cùng transport an toàn

Mật khẩu Basic Auth là credential được mã hóa theo cách biểu diễn HTTP Basic, **không phải encryption**. Nếu dùng HTTP plaintext, token có thể bị lộ trên mạng.

Dùng HTTPS/TLS hợp lệ; tránh `insecure_skip_verify: true` để “chữa lỗi” certificate trong production.

## 9. Bearer token: authorization.credentials_file

Nhiều backend nhận token qua `Authorization: Bearer <token>`.

```yaml
remote_write:
  - name: longterm-bearer
    url: "https://metrics.example.net/api/v1/write"
    authorization:
      type: Bearer
      credentials_file: "/etc/prometheus/secrets/remote-write-token"
```

`type` mặc định là Bearer, nhưng ghi rõ giúp đọc config dễ hơn. File chỉ chứa token thực, **không** tự ghép chữ `Bearer ` vào nội dung nếu hệ thống và cú pháp đang mong nhận chuỗi credentials thuần.

### 9.1. Lỗi thường gặp

- File token không mount vào container Prometheus.
- File mount sai permissions; tiến trình không thể đọc.
- Token hết hạn/được rotate nhưng sender chưa áp dụng lại credential mới theo version/transport.
- Token thuộc tenant khác, hoặc có quyền query mà không có quyền write.
- Gateway nhận header khác với backend, hoặc proxy xóa Authorization.
- Clock skew làm một số token ngắn hạn hết hạn sớm.

### 9.2. Quy tắc bảo mật với token

- Tạo token chuyên dụng chỉ có quyền **ingest/write** theo đúng tenant.
- Không dùng admin token có quyền xóa/đọc toàn bộ tenants.
- Không nhúng token vào URL `?token=...`, logs, screenshot, dashboard annotations.
- Hạn chế quyền đọc file ở container/host.
- Quản lý vòng đời/rotation, thời hạn token và cảnh báo trước expiry.
- Khi cần test, không đưa nguyên token vào câu lệnh bị shell history lưu; sử dụng cơ chế secret được cấp phép.

### 9.3. Không mix nhiều auth methods cùng một remote

Trong cùng một `remote_write` entry, các cơ chế `basic_auth`, `authorization`, `oauth2` và một số auth provider như `sigv4`/`azuread` thường **loại trừ lẫn nhau**. Hãy chọn **một** phương thức khớp gateway/backend thay vì chồng chúng để “tăng bảo mật”.

## 10. TLS và mTLS: xác minh đúng máy chủ đích

Một remote receiver chạy TLS công khai hợp lệ có thể không cần khai báo `tls_config` bổ sung, vì client dùng trust store phù hợp.

Khi dùng CA nội bộ:

```yaml
remote_write:
  - name: private-longterm
    url: "https://metrics.internal.example.net/api/v1/write"
    authorization:
      credentials_file: "/etc/prometheus/secrets/remote-write-token"
    tls_config:
      ca_file: "/etc/prometheus/pki/internal-ca.pem"
      server_name: "metrics.internal.example.net"
```

### 10.1. mTLS ví dụ

```yaml
remote_write:
  - name: mtls-longterm
    url: "https://metrics.internal.example.net/api/v1/write"
    tls_config:
      ca_file: "/etc/prometheus/pki/internal-ca.pem"
      cert_file: "/etc/prometheus/pki/client.crt"
      key_file: "/etc/prometheus/pki/client.key"
```

Đây là **client certificate authentication**; gateway cần được cấu hình trust client certificate, xác thực identity và ủy quyền tenant. Chỉ có certificate hợp lệ không bảo đảm quyền write nếu policy riêng chặn.

### 10.2. Server name và TLS SAN

Nếu URL là `https://10.0.0.20:443` nhưng certificate chỉ có DNS SAN `metrics.internal.example.net`, TLS verify có thể fail. Nên dùng DNS có trong certificate hoặc cấu hình `server_name` đúng theo thiết kế TLS; **không** tắt kiểm tra certificate để workaround lâu dài.

### 10.3. Khi nào dùng insecure_skip_verify?

`tls_config.insecure_skip_verify: true` vô hiệu một phần xác minh TLS quan trọng, khiến kết nối dễ bị man-in-the-middle. Không sử dụng trong production như cách mặc định để “tạm cho chạy”; cần phát hành certificate/SAN/CA đúng, đặc biệt vì remote write mang dữ liệu hệ thống và credential.

## 11. OAuth2 client credentials cho remote_write

Nếu gateway hỗ trợ OAuth2 client credentials, Prometheus có thể tự lấy access token từ token endpoint.

Ví dụ:

```yaml
remote_write:
  - name: oauth2-longterm
    url: "https://metrics.example.net/api/v1/write"
    oauth2:
      client_id: "prometheus-prod-east"
      client_secret_file: "/etc/prometheus/secrets/oauth-client-secret"
      token_url: "https://auth.example.net/oauth2/token"
      scopes:
        - "metrics.write"
```

**Giả định:** identity provider cho phép client credentials với `client_id`, `client_secret_file`, `token_url` và scope tương ứng. Tên `metrics.write` chỉ là ví dụ do tổ chức/provider cấp, không phải scope bắt buộc của Prometheus.

### 11.1. Các điểm cần kiểm tra

- Token endpoint reachable và TLS certificate hợp lệ.
- `client_id` và secret mount đúng.
- Scope/audience hoặc resource claim đúng yêu cầu provider.
- Clock/time sync hợp lệ; token cache/renewal hoạt động.
- Firewall/proxy cho phép Prometheus gọi **cả token endpoint và metrics receiver**.
- Refresh token fail có thể biểu hiện HTTP 401/403 hoặc error lấy token, cần đọc logs theo bí mật được bảo vệ.

### 11.2. Không dùng OAuth2 và Bearer config chồng nhau

`oauth2` là một cách quản lý Bearer credentials tự động. Không đặt đồng thời `authorization.credentials_file` trong cùng entry để gửi hai Authorization headers và hy vọng receiver tự chọn.

## 12. Các cơ chế xác thực theo cloud provider

### 12.1. AWS SigV4 (ví dụ về ý tưởng)

Một số remote metrics services yêu cầu AWS Signature Version 4, thay vì Bearer token tĩnh:

```yaml
remote_write:
  - name: managed-metrics-aws
    url: "https://example-managed-workspace.example.net/api/v1/remote_write"
    sigv4:
      region: "ap-southeast-1"
```

**URL là placeholder**, không phải endpoint AWS thật; path/host phải lấy từ tài liệu workspace của provider. Khi `sigv4` không khai báo keys, SDK credential chain có thể lấy identity từ IAM role/web identity/service account theo môi trường.

- Gán quyền **remote-write ingest tối thiểu** cho workload identity.
- Tránh lưu AWS access key/secret key trong Prometheus YAML.
- Kiểm tra region, service signing name và IAM role trust policy.
- Sai region/signature/time thường gây HTTP 403 với thông điệp cụ thể.
- Không bật thêm `basic_auth`/`authorization` cùng `sigv4` nếu schema của version đang dùng cấm kết hợp.

### 12.2. Azure identity

Prometheus hỗ trợ `azuread` trong remote-write config ở những version tương ứng, với các lựa chọn như Managed Identity, Workload Identity, OAuth/certificate tùy provider và phiên bản. Ví dụ nguyên tắc:

```yaml
remote_write:
  - name: managed-metrics-azure
    url: "https://example-azure-ingest.example.net/api/v1/write"
    azuread:
      managed_identity: {}
```

Đây là **mẫu khái niệm**, không khẳng định mọi backend Azure dùng endpoint hoặc `managed_identity: {}` như trên. Cần kiểm tra docs provider về URL, scope, tenant, resource, version Prometheus và được phép dùng Managed Identity trên workload thật.

### 12.3. Cloud integrations không đồng nghĩa “bất kỳ remote storage nào”

Một số nhà cung cấp dùng header tenant, BasicAuth hoặc token riêng và **không** hỗ trợ tất cả các block provider-specific. Luôn bắt đầu từ hợp đồng nhận dữ liệu của backend. Với một option mới, dùng `promtool check config` trên **binary/version đích** để phát hiện field không được hỗ trợ.

## 13. Multi-tenancy: xác thực và nhãn là hai chuyện khác nhau

Một remote backend multi-tenant thường phân biệt:

- **Authentication:** sender là ai?
- **Authorization:** sender được ghi vào tenant/workspace nào?
- **Routing header/path:** gateway định tuyến request đến tenant nào?
- **Time series labels:** `team,cluster,environment` trong dữ liệu dùng để query/group.

**Gắn `external_labels.tenant=payments` không tự cấp quyền viết vào tenant payments.** Provider có thể xác định tenant từ token, mTLS identity, IAM principal hoặc request header.

### 13.1. Header tenant theo hợp đồng provider

Một backend có thể yêu cầu header tương tự:

```yaml
remote_write:
  - name: multi-tenant-example
    url: "https://metrics-gateway.example.net/api/v1/write"
    headers:
      X-Scope-OrgID: "team-payments"
    authorization:
      credentials_file: "/etc/prometheus/secrets/remote-write-token"
```

Đây là **ví dụ về một giao thức gateway cụ thể**; header `X-Scope-OrgID` không phải chuẩn bảo mật áp dụng chung cho mọi Prometheus remote-write receiver. Nếu một backend không dùng header này, thêm nó không giúp xác thực.

Nếu gateway tin hoàn toàn vào header do bất kỳ client nào tự đặt mà không ràng buộc với identity, có thể xảy ra **cross-tenant ingestion**. Phía server phải thực thi authorization độc lập.

### 13.2. HTTP headers không dùng để giấu token tùy tiện

`remote_write.headers` có thể thêm custom headers, nhưng những headers do Prometheus tự quản lý (ví dụ protocol/auth) có thể bị cấm override. Khi gửi secret, dùng cấu hình auth chính thức hoặc cơ chế secret-aware, không hard-code token vào `headers` trong file được commit.

## 14. Remote Write 1.0 và 2.0: tương thích message phải kiểm tra trước

Remote Write dùng HTTP POST với dữ liệu Protocol Buffers được nén bằng Snappy; đây không phải JSON API. Trong các phiên bản Prometheus gần đây, `remote_write.protobuf_message` có thể chọn:

- `prometheus.WriteRequest`: định dạng tương thích Remote Write 1.0, là mặc định trong cấu hình được đối chiếu.
- `io.prometheus.write.v2.Request`: message của Remote Write 2.0 với khả năng cải tiến về hiệu suất, metadata, start/created timestamps, native histograms và exemplars.

### 14.1. Giữ mặc định khi receiver chỉ nhận 1.0

```yaml
remote_write:
  - name: legacy-receiver
    url: "https://metrics.example.net/api/v1/write"
    protobuf_message: prometheus.WriteRequest
```

### 14.2. Chỉ chọn v2 khi backend chứng minh hỗ trợ

```yaml
remote_write:
  - name: v2-compatible-receiver
    url: "https://metrics.example.net/api/v1/write"
    protobuf_message: io.prometheus.write.v2.Request
```

**Không bật v2 chỉ vì client hỗ trợ.** Một receiver 1.x có thể không hiểu payload v2; trong trường hợp triển khai lỗi, nó thậm chí có thể trả thành công trong khi không ingest các samples như mong đợi. Cần kiểm tra protocol negotiation/response headers theo Remote Write 2.0 spec và query canary end-to-end.

### 14.3. Native histograms, exemplars và metadata

Với message 1.0, các options như `send_exemplars` và `send_native_histograms` quyết định dữ liệu bổ sung được gửi, và receiver phải thực sự hỗ trợ.

Với message v2, các tính năng như metadata và native histograms có cơ chế mặc định khác; `send_native_histograms` không còn là công tắc kiểm soát như với v1. Không coi đổi message là một cập nhật “không ảnh hưởng hành vi”.

### 14.4. Đừng thử protocol bằng GET thông thường

`curl -I` hoặc `curl -X POST` với body trống/JSON không đại diện Remote Write protocol. Chúng có thể bị từ chối 400/415 là bình thường. Test end-to-end nên để Prometheus gửi samples thực; sau đó xem metrics/logs và query receiver.

## 15. Kiểm tra cấu hình trước khi nạp và triển khai an toàn

Một file `prometheus.yml` hợp lệ về YAML chưa chắc hợp lệ với schema Prometheus đang chạy.

```bash
promtool check config ./prometheus.yml
```

Lệnh sẽ phát hiện nhiều lỗi cấu hình, nhưng **không** xác minh:

- Endpoint remote có reachable và receiver chấp nhận protocol không.
- Token thực có quyền write/tenant đúng không.
- Certificate mTLS đã được phía server trust không.
- Receiver có lưu samples bền vững hay không.
- Giá trị external_labels có đụng labels trong data không.
- Đích remote có khả năng chịu tải/retention đã cam kết không.

### 15.1. Đừng lưu secrets trong câu lệnh test

Tránh:

```bash
curl -H "Authorization: Bearer my-real-token" ...
```

vì command history, process arguments hoặc logs có thể lộ token. Nếu cần probe trên môi trường được cấp phép, dùng cơ chế credential bảo mật và công cụ theo policy.

### 15.2. Kiểm tra config hiệu lực sau reload

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

Prometheus API có thể hiển thị effective config và những trường sensitive có thể được redacted. Dù vậy **đừng chia sẻ nguyên response cấu hình** ra ticket công khai; path/tên endpoints/tenant vẫn có thể nhạy cảm.

### 15.3. Cẩn trọng với thời điểm bật remote write

Khi cấu hình đích mới, WAL và sender queue có thể bắt đầu gửi dữ liệu theo phạm vi khả dụng, nhưng **đừng kỳ vọng tự động backfill toàn bộ 15 ngày blocks local**: remote write bình thường hoạt động qua WAL, không quét lại mọi historical TSDB blocks để bổ sung kho mới.

Nếu cần backfill lịch sử, dùng một quy trình migration/import được backend hỗ trợ và test riêng, tránh duplicates/out-of-order.

### 15.4. Rollout theo một nguồn trước

Đối với nhiều Prometheus replicas/clusters:

1. Check config và schema/protobuf version.
2. Review labels, credential, quyền tenant.
3. Bật ở một sender/test tenant trước.
4. Kiểm tra pending/lag, 4xx/5xx, memory/CPU.
5. Query canary tại remote.
6. Sau khi ổn định mới mở rộng sang các sources còn lại.
7. Có kế hoạch rollback và cảnh báo về data gap nếu chuyển cấu hình.

## 16. Queue, WAL và tình huống receiver chậm

Prometheus remote-write sender đọc samples từ WAL, phân vào queues/shards, gửi batches tới receiver. Mỗi destination có trạng thái hàng đợi riêng.

```mermaid
flowchart LR
    W["Local WAL"] --> SH["Sharding manager"]
    SH --> A["Shard 1 queue"]
    SH --> B["Shard 2 queue"]
    SH --> C["Shard N queue"]
    A --> R["Remote receiver"]
    B --> R
    C --> R
    R -->|429 / 5xx / timeout| RET["Backoff / retry policy"]
```

### 16.1. Các tham số queue_config

| Field | Ý nghĩa | Tác động cần cân nhắc |
| --- | --- | --- |
| `min_shards` | Số shards tối thiểu | Parallelism ban đầu |
| `max_shards` | Giới hạn số shards | Memory/connections/tải remote |
| `capacity` | Số samples chờ trong queue mỗi shard | Buffer ngắn hạn trước backpressure |
| `max_samples_per_send` | Batch tối đa mỗi request | Throughput và request size |
| `batch_send_deadline` | Thời gian chờ tối đa trước khi gửi batch chưa đủ | Độ trễ và hiệu quả batching |
| `min_backoff` / `max_backoff` | Khoảng retry tăng dần khi lỗi | Tránh retry storm |
| `retry_on_http_429` | Có retry khi receiver trả rate limit 429 không | Tùy version/cấu hình, có thể experimental |
| `sample_age_limit` | Bỏ samples quá cũ trước khi gửi khi được đặt | Có thể **chủ động tạo data loss** |

### 16.2. Ví dụ giới hạn shards để tránh quá tải receiver

```yaml
remote_write:
  - name: remote-prod-primary
    url: "https://metrics.example.net/api/v1/write"
    authorization:
      credentials_file: "/etc/prometheus/secrets/remote-write-token"
    queue_config:
      min_shards: 1
      max_shards: 8
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
```

Đây là **mẫu giới hạn thận trọng**, không phải tuning tối ưu universal. Tăng shards có thể giúp throughput nếu receiver/network còn năng lực, nhưng cũng tăng RAM, số kết nối và có thể làm receiver quá tải hơn.

### 16.3. Vì sao không tăng capacity vô hạn?

Mức sử dụng bộ nhớ queues gần tỷ lệ với:

```text
number_of_shards × (capacity + max_samples_per_send)
```

Ngoài queues còn có series cache và overhead riêng. Nếu có 50 shards với capacity rất lớn, Prometheus có thể chịu memory pressure/OOM trước khi remote hồi phục.

Tài liệu tuning gợi ý `capacity` thường khoảng 3–10 lần `max_samples_per_send` khi cần chỉnh, nhưng vẫn phải đo throughput, memory và receiver limits.

### 16.4. Outage dài và giới hạn bởi WAL

Khi remote chậm, queues có thể đầy; WAL reader tắc và samples pending tăng. Prometheus **không có bảo đảm buffer vô hạn**. Tài liệu remote-write tuning mô tả WAL compaction có thể làm mất samples chưa gửi khi remote outage kéo dài khoảng hơn 2 giờ trong mô hình được tài liệu mô tả.

Đừng biến “2 giờ” thành SLA tuyệt đối cho mọi version/deployment. Thời gian thực tế chịu ảnh hưởng WAL retention/compaction, ingest rate, cấu hình sender và restart. Nếu yêu cầu RPO nghiêm ngặt, cần biện pháp DR/receiver HA/quy trình bổ sung, không chỉ tăng `capacity`.

### 16.5. 429 khác 5xx

- **429**: receiver rate-limit/overload; tùy client config `retry_on_http_429` và protocol, có thể retry hoặc bỏ batch.
- **5xx**: thường lỗi server tạm thời, sender retry/backoff.
- **400**: thường invalid samples/protocol/tenant labels, retry vô hạn không giúp.
- **401/403**: credential/quyền; cần sửa auth thay vì chỉ tăng shards.

Không xếp mọi HTTP non-2xx vào “network timeout”.

## 17. Giám sát sức khỏe remote write trên chính Prometheus

**Cấu hình đã nạp không chứng minh dữ liệu đã tới backend.** Sender cần self-scrape các metrics `prometheus_remote_storage_*` và logs để đánh giá queue/lag/retries/drops.

Những tên dưới đây xuất hiện trong các phiên bản Prometheus/remote-write implementations được tài liệu hoặc mã nguồn ghi nhận. **Trước khi dùng, kiểm tra `/metrics` trên binary đang vận hành**: một số metrics có tên cũ/mới khác nhau, hoặc bị thay đổi theo protocol version.

| Metric tham khảo | Ý nghĩa | Cách đọc |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Samples đang chờ gửi | Tăng kéo dài gợi ý backlog |
| `prometheus_remote_storage_samples_total` | Samples đã gửi | `rate` cho throughput |
| `prometheus_remote_storage_samples_failed_total` | Samples gửi thất bại không recover được | Đáng báo động khi tăng |
| `prometheus_remote_storage_samples_retried_total` | Samples gặp lỗi recoverable và được retry | Retry rate tăng gợi ý receiver/network chậm |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Timestamp của sample mới nhất đã gửi thành công qua queue | So với timestamp đầu vào để đo lag |
| `prometheus_remote_storage_shards` | Số shards đang chạy | Theo mức song song |
| `prometheus_remote_storage_shards_desired` | Số shards manager muốn có | Nếu sát/trên giới hạn có thể quá tải |
| `prometheus_remote_storage_shards_max` | Giới hạn shards | Không nên tăng mù quáng |
| `prometheus_remote_storage_bytes_total` | Bytes gửi đã nén | Thông lượng mạng, chi phí |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Thời gian gửi batch theo histogram/summary của bản tương ứng | Latency receiver |

**Tên phiên bản:** một số release/integration sử dụng `prometheus_remote_storage_failed_samples_total` hoặc `prometheus_remote_storage_retried_samples_total` thay vì `...samples_failed_total`, `...samples_retried_total`. Dựa vào tên thực trong `/metrics`/HELP trước khi viết recording/alerting rule; không tạo alert bằng tên không tồn tại rồi kết luận mọi thứ khỏe.

### 17.1. Query pending samples

```promql
prometheus_remote_storage_samples_pending
```

Nếu có nhiều remote destinations, giữ nhãn nhận diện URL/name theo metric thực:

```promql
sum by(remote_name) (
  prometheus_remote_storage_samples_pending
)
```

**Lưu ý:** không phải mọi Prometheus version dùng nhãn `remote_name`; có version phân biệt qua `url`, `remote_name` hoặc field khác. Trước khi `sum by`, mở raw metric và kiểm tra labels. Một query `sum by(remote_name)` có thể gộp mọi queue sai nếu metric không có nhãn này.

### 17.2. Throughput samples gửi

```promql
sum(
  rate(prometheus_remote_storage_samples_total[5m])
)
```

So với ingest sample rate ở source để xem remote có theo kịp không, nhưng cần lưu ý `write_relabel_configs` có thể chủ ý bỏ một phần data: gửi 30.000 samples/s trong khi ingest 50.000 samples/s không tự là thất bại nếu filter đã loại 40%.

### 17.3. Failed samples/s

```promql
sum(
  rate(prometheus_remote_storage_samples_failed_total[5m])
)
```

Nếu metric này không có ở version, tìm tương đương trong `/metrics`; không dùng `or vector(0)` để che metric vắng mặt mà chưa xác minh source.

### 17.4. Retry rate

```promql
sum(
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
```

Retries tăng cho thấy backend/network gặp lỗi có thể hồi phục; **không đồng nghĩa** mọi retry đã mất data. Cần xem pending, lag, error types và cuối cùng remote query có đầy đủ data không.

### 17.5. Lag theo timestamp

Một chỉ số gần đúng về độ trễ so với wall clock:

```promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Đơn vị giây; nhưng nó cũng tăng khi **không có samples mới phát sinh**. Đối với hệ thống có nhiều metrics được ingest liên tục, mức chênh lớn có ý nghĩa hơn. Để xác định queue thực sự tụt lại so với source, đối chiếu với metric “highest timestamp” của WAL/remote ingest nếu bản Prometheus có:

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Hai metrics có thể có labels khác nhau; trong một hệ thống nhiều queues, cần ghép/aggregate theo đúng remote queue và Prometheus instance. **Đừng mặc định phép trừ ghép được nếu labelsets khác nhau**. Đầu tiên xem raw series, sau đó dùng `on(...)`/`ignoring(...)` hoặc recording rules có scope rõ.

### 17.6. Một dashboard remote-write nên có gì?

- Pending samples theo mỗi remote destination.
- Samples sent/s, retries/s, failed/s và dropped samples/s.
- Time lag đã kiểm tra semantics.
- Actual vs desired vs max shards.
- Send batch latency p50/p95.
- Sender CPU/memory, WAL IO/segments, network egress.
- Receiver error rate, ingest accepted/rejected, tenant rate limits.
- End-to-end canary delay từ source tới remote query endpoint.

Đừng chỉ dùng một panel “HTTP requests 200 OK” để tuyên bố pipeline đủ tốt.

## 18. Giới hạn của kết quả “sent successfully”

Một sender có thể đã ghi nhận HTTP 2xx nhưng:

- Backend đã chấp nhận request ở gateway nhưng phần lưu durable còn async (tùy hợp đồng provider).
- Có chính sách downsampling/retention làm khác dữ liệu về sau.
- Query layer chưa index xong hoặc latency ingest-to-query khác với write ACK.
- Query dùng sai tenant/cluster labels hoặc datasource.
- Remote Write 2.0 receiver bị triển khai sai, trả 2xx nhưng không nhận payload như dự kiến.

Cần **end-to-end canary**:

1. Sender scrape một metric ổn định ở mốc mới.
2. Remote-write gửi thành công.
3. Remote query client truy vấn chính metric/labels tại timestamp đó.
4. So expected sample/labelset và độ trễ.
5. Theo dõi tuổi canary mới nhất có mặt trong remote.

**Chỉ backend xác thực quyền read và hệ thống query thích hợp mới kiểm chứng được dữ liệu từ remote**, không phải Prometheus sender local.

## 19. Lab sender → receiver hoàn toàn cô lập bằng hai Prometheus

Lab này minh họa một Prometheus gửi remote write cho Prometheus thứ hai đang bật **Remote Write Receiver API**. Nó không phải mẫu kiến trúc ingestion khuyến nghị cho khối lượng lớn.

Prometheus docs nêu receiver tích hợp **không hiệu quả để biến Prometheus thành hệ push-based ingest quy mô cao**; sử dụng nó để học protocol, kiểm tra labels và đường gửi ở **lưu lượng thấp**.

### 19.1. Điều kiện và an toàn

- Một môi trường thử nghiệm với `prometheus` và `promtool`.
- Hai cổng localhost `19090` (sender) và `19091` (receiver).
- Thư mục dữ liệu mới, tách biệt. Không trỏ vào production TSDB.
- Không có cấu hình Alertmanager/remote external khác.
- Cả hai servers chỉ bind loopback và không chứa dữ liệu nhạy cảm.
- Không chạy lab trên host nơi hai cổng hoặc data paths đã được sử dụng.

### 19.2. Tạo thư mục lab mới

```bash
LAB="/tmp/prometheus-remote-write-lab"

test ! -e "$LAB" || {
  echo "Lab path exists; choose a fresh directory" >&2
  exit 1
}

mkdir -p "$LAB/sender-data" "$LAB/receiver-data"
```

Không dùng lệnh xóa toàn bộ data dir để reset lab nếu chưa tự xác minh đường dẫn.

### 19.3. Cấu hình receiver không scrape

Tạo `$LAB/receiver.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs: []
```

Chạy receiver:

```bash
promtool check config "$LAB/receiver.yml"

prometheus \
  --config.file="$LAB/receiver.yml" \
  --storage.tsdb.path="$LAB/receiver-data" \
  --web.listen-address=127.0.0.1:19091 \
  --web.enable-remote-write-receiver
```

**Quan trọng:** đây là receiver phục vụ lab, nhận qua `POST /api/v1/write` khi flag được bật. Không phải `--web.enable-admin-api`, không được mặc định bật khi cài đặt bình thường.

### 19.4. Cấu hình sender self-scrape và remote write

Tạo `$LAB/sender.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: lab-east
    environment: lab
    replica: sender-a

scrape_configs:
  - job_name: sender-self
    static_configs:
      - targets: ["127.0.0.1:19090"]

remote_write:
  - name: loopback-test
    url: "http://127.0.0.1:19091/api/v1/write"
    protobuf_message: prometheus.WriteRequest
    queue_config:
      max_shards: 2
      capacity: 2000
      max_samples_per_send: 500
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "up|prometheus_build_info"
        action: keep
```

Trong lab:

- `http://127.0.0.1` chỉ dành cho **loopback test**, không phải cấu hình production an toàn.
- Sender chỉ gửi `up` và `prometheus_build_info` nhờ write relabel; local TSDB có thể chứa nhiều metrics hơn.
- `global.external_labels` được thêm trên đường gửi ra remote khi chưa có label cùng tên.
- `protobuf_message: prometheus.WriteRequest` chọn định dạng tương thích rộng để receiver lab dễ thử.
- Giảm shards/capacity để lab nhẹ; đây không phải tuning cho production.

### 19.5. Khởi chạy sender

Trong terminal khác:

```bash
promtool check config "$LAB/sender.yml"

prometheus \
  --config.file="$LAB/sender.yml" \
  --storage.tsdb.path="$LAB/sender-data" \
  --web.listen-address=127.0.0.1:19090
```

Nếu cổng 19090/19091 bận, chọn hai cổng khác **và cập nhật cả self-scrape target lẫn remote-write URL**. Một địa chỉ localhost trong container không trỏ sang container khác nếu network namespace tách biệt; lab này giả định chạy trên cùng host/network namespace.

### 19.6. Kiểm tra target self-scrape của sender

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self"}'
```

Kỳ vọng có sample 1 sau lần scrape thành công. Nếu sender local không có `up`, remote cũng không thể có series đó từ sender.

### 19.7. Kiểm tra remote receiver đã có series

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self",cluster="lab-east",replica="sender-a"}'
```

Kỳ vọng receiver có sample `1` và labels:

```text
job="sender-self"
instance="127.0.0.1:19090"
cluster="lab-east"
environment="lab"
replica="sender-a"
```

Điều kiện: receiver đã nhận các batches; có thể cần chờ vài lần scrape/send. Một response rỗng ngay sau startup không đủ chứng minh cấu hình sai.

### 19.8. So local và remote labels

Trên sender:

```promql
up{job="sender-self",cluster="lab-east"}
```

có thể không có series nếu `cluster` chỉ nằm trong `external_labels`.

Trên receiver:

```promql
up{job="sender-self",cluster="lab-east"}
```

có series vì external label đã được bổ sung khi gửi. Đây là một thí nghiệm rõ ràng nhất để thấy **external labels chỉ nằm trên đường giao tiếp bên ngoài khi local chưa có nhãn tương ứng**.

### 19.9. Kiểm tra filter không thay đổi local TSDB

Trên sender:

```promql
prometheus_tsdb_head_series
```

có thể xuất hiện. Trên receiver, metric này **không** được gửi vì `write_relabel_configs.keep` chỉ cho `up` và `prometheus_build_info`. Không dùng việc receiver thiếu metric để kết luận sender không có metric local.

### 19.10. Dừng lab an toàn

- Dừng receiver/sender qua terminal của chính tiến trình test.
- Không xóa `$LAB` trong lúc một server vẫn chạy trên data directories đó.
- Không copy cấu hình không TLS/auth của lab sang production.
- Nếu cần dọn thư mục, thực hiện chỉ sau khi đã xác minh đó đúng là thư mục lab và các tiến trình đã dừng.

## 20. Lab mở rộng: phân biệt lỗi URL, auth và TLS

Không cần cố tình gửi credentials thật hoặc làm hỏng production receiver. Có thể tạo **các trường hợp test có kiểm soát** trên reverse proxy lab.

### 20.1. URL sai path

Đổi từ `/api/v1/write` thành một path không tồn tại trên receiver lab.

Kỳ vọng:

- Sender ghi log HTTP 404/không thành công.
- `samples_pending`/failure metrics phản ánh vấn đề theo cách version xử lý.
- Local `up` vẫn có thể được thu thập.
- Remote `up` tại timestamp mới không tiếp tục cập nhật.

Sửa lại URL đúng và xác minh dữ liệu có tiếp tục được gửi trước khi WAL mất khả năng replay các samples chưa gửi.

### 20.2. Token sai

Nếu lab có gateway Basic/Bearer auth, cố tình dùng token thử nghiệm không hợp lệ.

Kỳ vọng HTTP 401/403. Không debug bằng cách in token thật ra stdout/logs; kiểm tra tồn tại file, quyền, expiry, tenant và receiver logs đã redact.

### 20.3. TLS certificate không được trust

Trên proxy lab dùng CA không có trong trust store, client có thể báo x509 certificate error.

Sửa bằng `tls_config.ca_file` hợp lệ hoặc cấp certificate đúng SAN, **không** áp `insecure_skip_verify: true` lên production.

### 20.4. Rate limit 429

Một test backend có thể trả 429 khi bị giới hạn quota. Cần quan sát `retry_on_http_429`, backoff, pending samples và hành vi receiver. Không tạo tải lớn vô hạn chỉ để kích hoạt 429 ở provider thật.

## 21. Xác thực trên Kubernetes với Secret volume

Khi Prometheus chạy trong Kubernetes, một cách phổ biến là mount secret vào container rồi trỏ `authorization.credentials_file` tới đường dẫn mount.

Ví dụ ý tưởng:

```yaml
# Trích Pod spec minh họa, không phải manifest đầy đủ.
volumes:
  - name: remote-write-credentials
    secret:
      secretName: prom-remote-write-token

containers:
  - name: prometheus
    volumeMounts:
      - name: remote-write-credentials
        mountPath: /etc/prometheus/secrets
        readOnly: true
```

Trong `prometheus.yml`:

```yaml
remote_write:
  - name: longterm
    url: "https://metrics.example.net/api/v1/write"
    authorization:
      credentials_file: "/etc/prometheus/secrets/token"
```

Kubernetes Secret cần có key `token` để file `/etc/prometheus/secrets/token` tồn tại. Manifest minh họa chỉ thể hiện cấu trúc mounts, không có metadata selector/volumes đầy đủ; nếu dùng Prometheus Operator, phải áp dụng qua resource/spec được Operator hỗ trợ thay vì tự sửa Pod được controller quản lý.

### 21.1. Quy trình rotation

1. Tạo credential mới với quyền ingest tối thiểu.
2. Cập nhật secret store/Kubernetes Secret theo quy trình.
3. Xác nhận file mount của Prometheus đã chứa credential mới.
4. Xác minh version/client có tự đọc lại token file hoặc cần reload/restart theo hướng dẫn.
5. Theo dõi sender errors và canary remote.
6. Thu hồi token cũ **sau khi** đường gửi với token mới được xác nhận.
7. Ghi audit và thời gian rotation.

Đừng giả định mọi phương thức auth đều tự reload credential cùng một cách. Cần kiểm tra version/secret volume semantics và thực nghiệm canary.

### 21.2. Không dùng Kubernetes Secret làm giải pháp bảo mật duy nhất

Secret base64 trong Kubernetes không phải encryption theo mặc định. Cần:

- RBAC hạn chế quyền đọc Secret.
- KMS/encryption at rest của etcd theo policy.
- Network policy và workload identity.
- Giới hạn access của container và filesystem permissions.
- Không đưa secret vào ConfigMap hoặc Docker image.
- Audit truy cập/rotation.

## 22. Remote query: tại sao remote_write thành công nhưng Grafana không thấy history?

Một thiết kế phổ biến:

```text
Prometheus (local 15d) --remote_write--> Backend (90d)
         |                                  |
         +-- local query API                +-- remote query API
```

Nếu Grafana datasource vẫn trỏ `http://prometheus:9090`, nó thường chỉ query local TSDB 15 ngày. Việc backend có 90 ngày dữ liệu **không tự làm local query API thấy 90 ngày**.

Các lựa chọn kiến trúc:

- Grafana dùng Prometheus-compatible query endpoint của remote backend.
- Một query frontend hỗ trợ tổng hợp nhiều remote/local storages (tùy hệ thống).
- Cấu hình `remote_read` khi có yêu cầu và backend hỗ trợ protocol riêng (cần kiểm tra tính ổn định, performance và external label semantics).

**Không tự cấu hình `remote_read` chỉ để “đọc lại những gì vừa gửi”** mà chưa hiểu latency, duplicates, remote query consistency và giới hạn của API.

### 22.1. Test đúng backend/tenant

Một query trên local sender:

```promql
up{job="checkout"}
```

không chứng minh backend remote có data. Phải chạy cùng query qua **remote query API** và có thể cần thêm `cluster`, `tenant` hoặc `replica` theo cách backend lưu labels.

### 22.2. Remote write không tự backfill lịch sử

Giả sử bạn bật `remote_write` hôm nay, local Prometheus có 15 ngày data. Receiver không tự có 15 ngày history chỉ vì remote write được thêm vào YAML. Sender hoạt động từ WAL window khả dụng, **không tự quét toàn bộ blocks lịch sử** để backfill. Cần quy trình import/backfill chính thức của backend nếu thực sự phải chuyển toàn bộ lịch sử.

### 22.3. Remote storage và disaster recovery

Backend có thể giúp lưu lịch sử độc lập với local TSDB, nhưng cần hỏi:

- Data được ack khi đã durable hay chỉ nhận ở gateway?
- Có replication/retention/backup của backend không?
- Khi backend down kéo dài, sender còn đủ WAL data để replay không?
- Có khả năng query/rebuild khi local TSDB bị mất không?
- Quyền tenant và khóa giải mã có được backup/diễn tập khôi phục không?

Remote write là một **đường lưu dữ liệu bổ sung**, không tự là chứng chỉ RPO/RTO.

## 23. Ước lượng throughput và chi phí

Giả sử có 200.000 active series, mỗi series một sample mỗi 15 giây, không có samples bị filter.

Tốc độ xấp xỉ:

```text
200,000 series / 15 seconds ≈ 13,333 samples/second
13,333 × 86,400 ≈ 1.152 tỷ samples/ngày
```

Con số này chưa tính metadata, exemplars, histogram size, series churn, compression và retries. Receiver/backend còn phụ phí index/active series và retention.

### 23.1. Công thức gần đúng

```text
samples_per_second ≈ Σ(number_of_series_in_job / effective_scrape_interval)

network_bytes_per_day ≈ samples_per_day × average_wire_bytes_per_sample
                     + metadata/exemplar/histogram overhead
                     + retry traffic
```

Đừng dùng một hằng số `bytes/sample` áp dụng cho mọi backend: Snappy ratio, label churn, batch size, native histograms, encryption và protocol v2 có thể làm chi phí khác nhau.

### 23.2. Cardinality ảnh hưởng cả RAM sender và backend

Với `user_id` hoặc raw URL làm label, active series tăng theo dữ liệu động. Remote-write sender phải cache series ID/labels, receiver phải index thêm series, query/backend storage chi phí tăng. Giới hạn cardinality từ instrumentation/source relabeling thường quan trọng hơn chỉ tối ưu `queue_config`.

### 23.3. Sizing queue có kiểm soát

Nếu số shards 10, `capacity=10,000` và `max_samples_per_send=2,000`:

```text
10 × (10,000 + 2,000) = 120,000 sample slots (xấp xỉ)
```

Đây chỉ là **số vị trí sample trong buffer**, không thể quy thẳng thành một số MB chính xác vì còn series cache, structures và Go heap. Đo memory thực, không chỉ tính bằng công thức lý thuyết.

### 23.4. Một endpoint bị chậm có thể tăng memory source

Nếu remote chậm kéo dài, pending queue tăng, shards có thể scale, series cache vẫn giữ và WAL reader lag. Cần giới hạn memory của Prometheus/container phù hợp với remote write, tránh OOM làm mất cả local observability.

## 24. Mô hình mất dữ liệu và tính toàn vẹn end-to-end

Một pipeline remote write có nhiều điểm có thể mất dữ liệu:

| Vị trí | Tình huống | Biện pháp |
| --- | --- | --- |
| Scrape | Target Down, timeout, metric relabel drop | Target health, `up`, scrape metrics |
| Local WAL | Crash/disk full/corruption | Disk capacity, TSDB health, backup |
| Write relabel | Lọc nhầm metric/labels | Unit test config + canary query |
| Sender queues | Backpressure và lag | Pending/lag/shards metrics |
| Sender retry | 4xx không recover, 429/5xx, timeout | HTTP-class troubleshooting, backoff |
| Remote gateway | Auth/tenant/rate limits | Token/TLS/tenant mapping, logs |
| Receiver ingest | Out-of-order, invalid labels, quota | Server reject metrics/logs |
| Remote storage | Durability/retention/capacity | Backend SLO, replication/backup |
| Query layer | Sai datasource/tenant/labels/ingest lag | Query canary qua remote API |

Một chỉ báo “sender up” không thay thế kiểm tra receiver đã lưu đúng series. Một canary query thành công cũng không chứng minh **tất cả** metrics được gửi khi `write_relabel_configs` chủ động lọc.

### 24.1. Không coi remote_write là exactly-once không thể trùng

Trong mạng phân tán, sender có thể không biết request đã thành công nếu response bị mất. Khi retry, receiver có thể nhìn thấy cùng samples. Backend/protocol phải xử lý idempotency/duplicate phù hợp; không tự thiết kế phép tính count dựa trên số HTTP batches nhận được.

### 24.2. Out-of-order và duplicate samples

Khi hai Prometheus senders gửi cùng labelset cho cùng metric, timestamp và value có thể khác. Receiver có thể reject out-of-order/duplicate hoặc áp cơ chế HA dedup tùy hệ thống.

Nguyên nhân thường gặp:

- Thiếu `external_labels.cluster/replica` hoặc chúng trùng nhau.
- Một migration gửi dữ liệu đồng thời qua hai pipelines vào cùng tenant.
- Relabeling vô tình xóa nhãn phân biệt nguồn.
- Recording rule/agent khác ghi trùng metric name + labels.
- Receiver không hỗ trợ out-of-order window theo data contract.

Chẩn đoán bằng **labelset thực ở remote**, external labels hiệu lực và topology senders. Không tăng queue capacity để chữa out-of-order.

## 25. Runbook xử lý 401/403

Triệu chứng:

```text
remote write failed: server returned HTTP status 401 Unauthorized
```

Bước kiểm tra:

1. Xác nhận remote `url` đúng host/path và phương thức auth đúng.
2. Xem bearer/basic/oauth2/sigv4 có bị mix trong cùng entry không.
3. Kiểm tra secret file tồn tại và tiến trình Prometheus đọc được (không in nội dung ra logs).
4. Kiểm tra token expiry, audience/scope, tenant/workspace và quyền ingest.
5. Kiểm tra reverse proxy có chuyển Authorization/TLS client certificate tới đúng backend không.
6. Xem gateway/server logs đã redact để biết auth hay authorization fail.
7. Thử credential **trên môi trường được cấp phép** và xác nhận remote canary sau khi sửa.
8. Theo dõi `samples_pending`, lag, rejected samples và mức mất data có thể đã xảy ra.

### 25.1. 401 khác 403

- **401** thường cần xác thực hợp lệ hoặc credential thiếu/sai.
- **403** thường identity đã được nhận biết nhưng không đủ quyền, hoặc policy chặn theo tenant/region/ingress.
- Một số gateways trả mã khác để giảm lộ thông tin; logs server và policy thật là nguồn quyết định.

**Không tắt xác thực hoặc chuyển URL sang HTTP** để làm lỗi biến mất trong production.

## 26. Runbook xử lý TLS/DNS/proxy

Triệu chứng có thể là:

```text
x509: certificate signed by unknown authority
no such host
i/o timeout
tls: failed to verify certificate
proxyconnect tcp: ...
```

### 26.1. DNS/Network

- Prometheus container/Pod resolve tên endpoint không?
- NetworkPolicy/firewall/NAT cho phép outbound tới đúng host/port?
- HTTPS proxy/no_proxy có áp dụng theo config không?
- PrivateLink/VPC endpoint có yêu cầu DNS/scheme riêng?
- Route giữa cluster và provider có ổn định?
- Có rate limit connection hoặc idle timeout ở proxy không?

### 26.2. TLS

- Certificate còn hạn, SAN khớp tên host?
- CA chain đầy đủ?
- `tls_config.ca_file` path chính xác và đọc được?
- Nếu mTLS, client cert/key có hợp lệ và được server trust?
- Server time/clock skew có làm xác thực token/cert sai?
- Proxy termination có thay đổi Host/SNI mà backend cần không?

### 26.3. Timeout và kích thước request

`remote_timeout` là thời gian timeout gửi request, không sửa được DNS/network outage bằng cách tăng vô hạn. Nếu receiver xử lý chậm, kiểm tra batch size, queue duration, network throughput và limits của server trước khi chỉ kéo dài timeout.

## 27. Runbook xử lý 400, 404, 415, 429, 5xx

| HTTP | Ý nghĩa khả dĩ | Hướng xử lý |
| --- | --- | --- |
| **400** | Payload invalid, sample out-of-order, tenant/labels sai | Receiver errors, external labels, protocol, rejected metrics |
| **401** | Thiếu/sai auth credentials | Secret, expiry, token endpoint |
| **403** | Không được phép/tenant mismatch | IAM/scope/tenant/authorization policy |
| **404** | URL remote write path sai | Xác minh endpoint chính thức của backend |
| **405** | Dùng sai HTTP method khi tự probe | Remote write dùng POST, không phải GET |
| **413** | Payload quá lớn đối với proxy/receiver | Batch size, gateway request limit |
| **415** | Receiver không hỗ trợ Content-Type/protobuf message | Kiểm tra Remote Write v1/v2 compatibility |
| **429** | Rate limit hoặc overload | Quota, retry policy, backoff, giảm throughput |
| **500/502/503/504** | Server/gateway lỗi tạm thời | Receiver health, retries, network, buffer lag |
| Timeout | Network/receiver chậm/handshake | DNS, TLS, proxy, send latency |

### 27.1. Không dùng một cách sửa cho mọi HTTP code

Tăng `max_shards` khi receiver trả 429 có thể khiến tình trạng tệ hơn. Tăng `capacity` khi 401 không làm token trở nên hợp lệ. Đổi `protobuf_message` khi 404 thường không giúp vì URL sai.

Bắt đầu từ **error class**, kiểm tra server/client logs đã redact và chỉ sau đó tuning throughput.

### 27.2. 2xx không luôn bảo đảm Receiver v2 đúng semantics

Remote Write 2.0 sử dụng message `io.prometheus.write.v2.Request`, content type và response headers `X-Prometheus-Remote-Write-*-Written` để xác nhận lượng dữ liệu thực nhận. Receiver cũ triển khai sai có thể báo 2xx nhưng không xử lý v2 đúng. Đừng chỉ dựa HTTP 200; cần query canary remote và kiểm tra header/protocol compliance.

## 28. Trong HA: dedup, high availability và remote labels

Giả sử Prometheus A và B cùng scrape service `checkout`:

```yaml
# Sender A
global:
  external_labels:
    cluster: prod-east
    replica: "a"
```

```yaml
# Sender B
global:
  external_labels:
    cluster: prod-east
    replica: "b"
```

Tại remote backend:

```promql
sum by(cluster, replica) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Query này có thể cho hai series A/B của cùng traffic. Nếu cộng tất cả replicas:

```promql
sum(
  rate(http_requests_total{service="checkout",cluster="prod-east"}[5m])
)
```

bạn có thể **đếm kép** khi backend không dedup. Cần dùng query layer HA dedup theo nhãn replica hoặc chọn một nguồn theo kiến trúc, không sửa thành `sum(...)/2`: nếu một replica thiếu series, phép chia 2 sẽ làm sai.

### 28.1. Cấu hình dedup tùy backend

Thanos, Cortex, Mimir và các backend khác có cơ chế HA/replica labels khác nhau. Không có một YAML Prometheus `external_labels` duy nhất khiến mọi backend hiểu giống nhau.

Cần xác minh:

- Backend có HA tracker/dedup không?
- Tên replica label mà backend kỳ vọng là gì?
- Có cần source cluster label trên cả hai replicas không?
- Dedupe áp dụng khi ingest hay khi query?
- Các series có cùng samples/labels sau relabel không?
- Nếu một replica out-of-sync, query layer xử lý gap ra sao?

### 28.2. Đừng bỏ replica label ở remote bằng write relabel khi không hiểu dedup

Nếu backend yêu cầu nhãn replica để xác định nguồn, `labeldrop(replica)` trước khi gửi sẽ làm mất khả năng phân biệt. Đây có thể là nguyên nhân gốc của out-of-order conflicts hoặc dữ liệu trùng.

## 29. Chính sách bảo mật và tuân thủ

Remote write là một đường **data egress**. Mỗi sample có thể tiết lộ service names, topology, cluster IDs và metadata vận hành; labels từ ứng dụng có thể vô tình chứa PII.

Các yêu cầu tối thiểu:

1. HTTPS/TLS xác minh certificate và hostname.
2. Credentials trong secret store hoặc file mount bảo vệ.
3. Ít quyền nhất: write-only theo tenant/workspace.
4. Network policies và egress firewall đúng endpoint.
5. Không lưu secrets trong Git, ConfigMap, file chia sẻ, dashboard hoặc shell history.
6. Tenant authorization ở server, không chỉ tin custom header.
7. Review labels/metrics được phép rời cluster.
8. Retention và vùng dữ liệu phù hợp chính sách pháp lý.
9. Rate limits, resource quotas và cảnh báo lạm dụng.
10. Audit credential rotation, auth failures và những thay đổi external labels.
11. Không đặt `insecure_skip_verify: true` thành cấu hình mặc định.
12. Không bật remote-write receiver công khai chỉ để test protocol.

### 29.1. Bí mật trong status config

Prometheus có thể redact một số trường secrets trong effective config API, nhưng vẫn có thể để lộ endpoint/tenant/secret file paths. Đừng gửi nguyên response cho một kênh công khai hoặc lưu vào log vô hạn.

### 29.2. Lưu trữ có giới hạn địa lý

Nếu tổ chức yêu cầu dữ liệu không ra khỏi khu vực cụ thể, remote write phải được review region endpoint, object store, backup region, failover path và nhà cung cấp. `external_labels.region` **không** ép dữ liệu ở lại region đó — nó chỉ là metadata.

## 30. Triển khai theo giai đoạn và rollback

### 30.1. Giai đoạn chuẩn bị

- Chốt endpoint & tenant với owner backend.
- Xác minh auth/TLS/provider protocol version.
- Thiết kế `cluster`/`replica`/`environment` ổn định.
- Review high-cardinality labels và compliance.
- Dự báo ingest samples/s, egress bandwidth và receiver quotas.
- Thiết lập self-monitoring và end-to-end canary query.
- Viết rollback plan trước khi deploy.

### 30.2. Giai đoạn canary

- Bật remote write ở một Prometheus lab/staging.
- Dùng bộ metrics có thể dự đoán, bắt đầu subset nếu phù hợp.
- Đọc `/metrics` của sender để xác minh queue names.
- So sender/receiver labels và timestamp.
- Test auth rotation trên credentials thử nghiệm.
- Đo latency từ source sample đến remote query.

### 30.3. Giai đoạn production giới hạn

- Bật một cluster hoặc một replica theo kế hoạch.
- Theo dõi 4xx/5xx, failed/retried samples, pending/lag.
- So receiver ingest throughput và số series.
- Kiểm tra dashboard remote có đúng labels.
- Chưa đổi toàn bộ Grafana datasource nếu lịch sử remote chưa đủ/retention chưa có.
- Chỉ mở rộng khi canary data và SLO đạt.

### 30.4. Rollback không có nghĩa phục hồi các samples đã mất

Khi gặp lỗi:

1. Xác định có cần ngắt remote write để giảm tải hoặc sửa config không.
2. Giữ bản config tốt trước đó để có thể rollback.
3. Không cố đẩy lại các samples đã bị WAL compaction bỏ qua bằng cách tăng queue; cần quy trình backfill riêng nếu backend cho phép.
4. Đánh giá có gap trong remote history không.
5. Nếu đổi external labels, quan tâm series identities cũ/mới khi quay lại.
6. Cập nhật incident postmortem về RPO/lag/tenant credentials.

## 31. Bài tập suy luận và quan sát

### Tình huống A — Hai clusters ghi đè series

Prometheus từ `prod-east` và `prod-west` đều gửi:

```text
up{job="api",instance="node1:9100"} 1
```

không có cluster label. Receiver báo out-of-order/duplicate samples.

**Hỏi:** sửa ở đâu?

*Đáp án:* Chuẩn hóa labels nguồn hoặc `global.external_labels.cluster` duy nhất cho mỗi Prometheus chỉ scrape một cluster. Xác minh receiver series identity, rồi đánh giá HA replica label/dedup. Không chữa bằng tăng shards.

### Tình huống B — Token hết hạn

Lúc 14:00 remote write bắt đầu 401, sender local vẫn trả `up=1` cho exporters.

**Hỏi:** dữ liệu local và remote ra sao?

*Đáp án:* Local TSDB vẫn có thể ingest tốt; remote bị ngắt vì auth. Sửa token/quyền, theo dõi backlog/lag và đánh giá khả năng data loss nếu outage kéo dài vượt WAL window. Không giả định đã backfill toàn bộ local TSDB.

### Tình huống C — Đổi protobuf_message

Backend chỉ hỗ trợ Remote Write 1.0 nhưng sender đổi sang `io.prometheus.write.v2.Request`.

**Hỏi:** dấu hiệu?

*Đáp án:* Có thể lỗi 400/415 hoặc hành vi receiver không đúng; cần đối chiếu protocol/header/receiver capability và remote canary. Rollback về `prometheus.WriteRequest` nếu provider chưa hỗ trợ v2.

### Tình huống D — Multi/All filter

Một rule `write_relabel_configs` chỉ `keep` metrics có tên `up`, rồi nhóm vận hành hỏi vì sao histogram biến mất ở remote.

*Đáp án:* Vì filter chủ ý không gửi histogram; local có thể còn. Cần sửa allowlist và test đúng metric names.

### Tình huống E — 429 liên tục

Backend áp rate limit 10000 samples/s, sender muốn tăng `max_shards` từ 8 lên 50.

*Đáp án:* Tăng song song có thể làm rate limit tệ hơn. Kiểm tra quota, batching, `retry_on_http_429`, backoff, data contract/filter và khả năng mở quota. Theo dõi pending/lag.

### Tình huống F — Grafana chỉ có 15 ngày history

Remote backend đã có 90 ngày data nhưng dashboard Grafana dùng datasource local Prometheus.

*Đáp án:* Chuyển/thiết kế query datasource tới remote backend/query layer phù hợp; remote write không tự làm local query hiển thị 90 ngày.

## 32. Bảng quyết định xử lý sự cố nhanh

| Triệu chứng | Kiểm tra đầu tiên | Nguyên nhân ưu tiên |
| --- | --- | --- |
| `promtool check config` FAIL | Key/yaml + phiên bản | Sai schema/indent, dùng field chưa hỗ trợ |
| Local targets up, remote không có series | Queue/error metrics & remote query | URL/auth/filter/receiver |
| Sender nhận 401 | Credentials file/token expiration | Auth |
| Sender nhận 403 | IAM/tenant/scope | Authorization |
| Sender nhận 404 | Path remote write của backend | URL |
| Sender nhận 415 | Protocol/content type | Remote Write 1.0/2.0 incompatibility |
| Sender nhận 429 | Quota/receiver capacity | Rate limit |
| Pending tăng, retries tăng | Network/receiver errors | Outage/overload |
| Pending tăng, shards gần max, receiver vẫn OK | Throughput, CPU, batch size | Sender saturation |
| Failed samples tăng | 4xx/invalid series/labels | Irrecoverable rejection |
| Receiver có data nhưng thiếu histogram | write relabel + protobuf flags | Filter/protocol support |
| Remote series trùng từ hai replicas | External labels + HA dedup | Replica identity |
| `cluster` không thay theo external label | Label đã có trong source | External labels không overwrite |
| Local query không thấy `cluster` | External label chỉ ở đường external | Không tự tồn tại local TSDB |
| Remote query trống dù sent metric tăng | Sai tenant/datasource/time range | Query/ingest gap |
| Sender OOM sau bật RW | Queue/shards/series churn | RAM/cardinality |
| Dữ liệu mất sau outage dài | WAL data aged out | Không buffer vô hạn |
| Admin chỉ nhìn 2xx nên nghĩ đủ dữ liệu | Backend query chưa verify | Cần end-to-end canary |
| Token rotate nhưng vẫn 401 | File mount/reload chưa áp dụng | Credential lifecycle |
| TLS lỗi CA | CA chain/hostname | Không tắt verify |
| Metadata không thấy ở receiver | Message version/metadata config | Giao thức và khả năng backend |

## 33. Checklist nghiệm thu cấu hình remote_write

- [ ] `remote_write.url` lấy từ tài liệu backend, đúng ingest endpoint/path/tenant.
- [ ] Mỗi destination có `name` nhận diện để đọc metrics/logs.
- [ ] Các `external_labels` như `cluster,environment,replica` ổn định, không trùng/sai source labels.
- [ ] Đã kiểm tra quy tắc **external labels chỉ bổ sung nếu thiếu key**.
- [ ] Không dùng dynamic/high-cardinality values làm external labels.
- [ ] `write_relabel_configs` đặt đúng sau external labels, có test keep/drop.
- [ ] Không labeldrop những nhãn phân biệt cluster/replica một cách tùy tiện.
- [ ] Kiểm tra v1/v2 protobuf và khả năng metadata/native histograms/exemplars của receiver.
- [ ] Có lựa chọn một cơ chế auth phù hợp (Basic/Bearer/OAuth2/mTLS/SigV4/provider).
- [ ] Credentials được mount từ secret store, không hard-code trong Git/logs.
- [ ] TLS CA/SAN/client certificate được kiểm tra đúng; không bypass verify.
- [ ] Workload identity/tenant permissions có quyền **write tối thiểu**.
- [ ] `promtool check config` PASS trên Prometheus binary triển khai.
- [ ] Sender đã reload/nhận config mới thành công.
- [ ] Sender `/metrics` có remote storage metrics cho đúng destination.
- [ ] Pending/retries/failed/dropped/lag/shards có ngưỡng giám sát.
- [ ] Receiver đã thực sự nhận một canary series với labels và timestamp đúng.
- [ ] Remote query API được kiểm tra riêng, không chỉ local Prometheus `/api/v1/query`.
- [ ] Dashboard Grafana trỏ đúng remote datasource nếu cần lịch sử remote.
- [ ] Có kiểm tra 401/403/404/415/429/5xx trong lab hoặc staging.
- [ ] Có đánh giá outage > WAL window và chính sách mất dữ liệu.
- [ ] Có capacity forecast, egress costs, backend retention/replication policy.
- [ ] Có rollback plan nếu auth/labels/protocol migration gây lỗi.
- [ ] Không mở receiver lab hoặc management API không xác thực trên mạng công khai.

## 34. Câu hỏi ôn tập

**Câu 1.** `remote_write.url` có phải Grafana URL không?

*Đáp án:* Không. Nó phải trỏ tới endpoint nhận Prometheus Remote Write protocol do backend công bố.

**Câu 2.** `global.external_labels` có tự ghi vào TSDB local không?

*Đáp án:* Không tự động. Chúng được bổ sung khi giao tiếp với hệ thống ngoài, bao gồm remote write, nếu chưa có key tương ứng trong series.

**Câu 3.** Nếu series đã có `cluster=staging`, external label `cluster=prod` có ghi đè không?

*Đáp án:* Không. Label hiện hữu của series được giữ.

**Câu 4.** `write_relabel_configs` chạy trước hay sau external labels?

*Đáp án:* Sau external labels, ngay trước đường gửi remote theo pipeline.

**Câu 5.** `write_relabel_configs` drop một sample thì local TSDB có bị xóa sample đó không?

*Đáp án:* Không; filter áp cho đích remote tương ứng, không thay raw dữ liệu đã ingest local.

**Câu 6.** Vì sao không dùng `user_id` làm external label?

*Đáp án:* Nhãn động/cardinality lớn làm series identity churn, tăng RAM sender và chi phí backend.

**Câu 7.** Bearer token nên cấu hình ở đâu?

*Đáp án:* `authorization.credentials_file` trỏ tới file từ secret mount, kết hợp HTTPS và quyền write tối thiểu.

**Câu 8.** Basic Auth an toàn khi gửi HTTP plaintext không?

*Đáp án:* Không. Basic chỉ biểu diễn credentials; cần TLS.

**Câu 9.** Có thể dùng `basic_auth` và `oauth2` cùng một remote_write entry không?

*Đáp án:* Không theo các quy tắc mutual exclusion của cấu hình.

**Câu 10.** `protobuf_message=io.prometheus.write.v2.Request` có luôn tốt hơn không?

*Đáp án:* Chỉ khi receiver hỗ trợ v2 và đã kiểm chứng compatibility/headers/query canary.

**Câu 11.** `samples_pending` tăng liên tục gợi ý gì?

*Đáp án:* Sender/receiver không theo kịp hoặc đang lỗi; kiểm tra lag, retries, shards, network và backend capacity.

**Câu 12.** Tăng `max_shards` có luôn giải quyết 429 không?

*Đáp án:* Không; thường làm quá tải/quota nghiêm trọng hơn.

**Câu 13.** Remote write có buffer vô hạn khi receiver down không?

*Đáp án:* Không. Sender dựa WAL hữu hạn; outage dài có thể làm mất samples chưa gửi.

**Câu 14.** Hai HA Prometheus replicas gửi cùng metrics có tự dedup không?

*Đáp án:* Không mặc định. Cần replica labels đúng và cơ chế HA/dedup của backend.

**Câu 15.** Remote write từ hôm nay có tự gửi lại toàn bộ blocks 15 ngày cũ không?

*Đáp án:* Không. Không coi remote write bình thường là công cụ backfill historical TSDB.

**Câu 16.** HTTP 2xx từ receiver đủ chứng minh dashboard remote hoàn chỉnh không?

*Đáp án:* Không. Cần query canary qua remote backend để xác nhận ingest/labels/timestamp.

**Câu 17.** Vì sao remote query có thể trống dù sender gửi samples thành công?

*Đáp án:* Sai tenant/datasource/time range/labels, receiver query lag hoặc filter/protocol/ingest issue.

**Câu 18.** Tenant label có thay permission không?

*Đáp án:* Không. Tenant authorization cần được server kiểm tra dựa trên identity/policy.

**Câu 19.** Những thành phần nào cần cùng được backup để khôi phục monitoring?

*Đáp án:* Ngoài remote storage, cần TSDB/config/rules/secrets/Alertmanager/Grafana theo scope DR đã định nghĩa.

**Câu 20.** Điều kiện nghiệm thu cuối cùng của một migration remote write?

*Đáp án:* Bản cấu hình hợp lệ, xác thực an toàn, labels không va chạm, sender không lag/drop bất thường, và **series được query ở remote đúng timestamp/tenant**.

## 35. Tổng kết

- `remote_write` là **đường gửi** dữ liệu từ Prometheus WAL/queues đến backend nhận Prometheus Remote Write protocol; URL ingest khác query endpoint và Grafana URL.
- `global.external_labels` gắn identity nguồn trên đường giao tiếp bên ngoài, **không ghi đè labels đã có**, không tự làm local TSDB có nhãn đó.
- `write_relabel_configs` chạy **sau external labels**, giúp filter per-destination nhưng không làm mất raw samples local; cần kiểm thử để không lọc nhầm metric.
- `basic_auth`, `authorization.credentials_file`, `oauth2`, `tls_config`/mTLS và provider signing cần chọn đúng backend, không chồng các cơ chế loại trừ nhau.
- Secrets phải ở secret store/file mounts với TLS và least privilege; không để plaintext token trong Git, logs hoặc URL.
- Remote Write 1.0/2.0 dùng Protobuf messages khác nhau; đổi `protobuf_message` chỉ sau khi receiver thực sự hỗ trợ và canary được truy vấn ở remote.
- Queue/shards/retry chỉ là cơ chế chịu biến động ngắn; **không có WAL buffer vô hạn**. Theo dõi pending, lag, failed/retried, shards và throughput.
- HA replicas cần labels và dedup policy được **backend hiểu rõ**; gắn replica không tự loại duplicate.
- Remote retention/remote query khác local retention. Muốn xem lịch sử dài ở Grafana, dùng query layer/datasource thích hợp.
- Kiểm thử end-to-end bằng một **canary series** và receiver query, không chỉ bằng HTTP 200 hoặc status cấu hình.
- Mỗi triển khai cần checklist protocol/auth/labels/cardinality, kế hoạch rollback, bảo mật egress và kịch bản outage dài.

### Tài liệu tham khảo chính thức

- [Prometheus — Configuration: remote_write, external_labels, HTTP auth, TLS](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): schema, `write_relabel_configs`, provider auth, queue và protobuf.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, sharding, pending, queue memory, retry và outage.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): payload, HTTP POST, Protobuf và Snappy.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): `io.prometheus.write.v2.Request`, metadata, native histograms, headers và response semantics.
- [Prometheus — HTTP API: Remote Write Receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver): `--web.enable-remote-write-receiver`, `/api/v1/write` và giới hạn của receiver.
- [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): quy tắc external labels và cảnh báo tính ổn định.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): bảo vệ endpoints và credentials.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB retention/WAL, phân biệt local và remote.
- [Prometheus — Command line: prometheus](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): receiver flag và storage/runtime parameters.
- [Prometheus — Command line: promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config`.
