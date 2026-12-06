# Vai trò của remote_write và remote_read đối với TSDB cục bộ

## 1. Bắt đầu từ một câu hỏi vận hành: dữ liệu nằm ở đâu và được truy vấn thế nào?

Trong chương **Lưu trữ từ xa** của module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus được vận hành từ scrape, discovery/relabeling, thiết kế nhãn, TSDB, truy vấn PromQL, recording/alerting rules cho đến tích hợp Grafana. Sau khi nắm TSDB cục bộ và các giới hạn retention, nhu cầu thường gặp là **giữ dữ liệu dài hơn**, tập trung dữ liệu của **nhiều Prometheus**, hoặc **truy vấn một nơi lưu trữ ngoài**.

Prometheus có hai giao diện quan trọng:

- **`remote_write`**: Prometheus **gửi** dữ liệu time series đã ingest tới một hệ thống nhận ở xa, thường qua queue bất đồng bộ đọc từ write-ahead log (**WAL**).
- **`remote_read`**: Prometheus **đọc** dữ liệu time series thô từ remote-read endpoint khi chạy truy vấn; **PromQL vẫn được thực thi bởi Prometheus đang truy vấn** trong mô hình remote read tiêu chuẩn.

Hai tính năng **độc lập**. Bật remote write **không mặc nhiên** bật remote read; bật remote read **không tự đồng bộ/backfill** dữ liệu thành TSDB cục bộ.

Giả sử một công ty có 20 clusters, mỗi cluster có Prometheus scrape metrics của ứng dụng. Mục tiêu gồm: dashboards vài ngày gần nhất vẫn hoạt động tại cluster, nhưng lưu một năm trên backend trung tâm. **`remote_write`** giúp chuyển samples đến backend trung tâm; khi cần truy vấn dữ liệu trung tâm qua một Prometheus truy vấn, **`remote_read`** là một khả năng tích hợp. Tuy nhiên, nhiều backend lớn còn cung cấp **Prometheus-compatible Query API** riêng, Grafana có thể query trực tiếp mà **không** cần `remote_read` trên Prometheus.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối quan hệ giữa scrape, **TSDB head/WAL/blocks**, `remote_write` và `remote_read`.
2. Phân biệt **đường ghi ra ngoài** với **đường đọc từ ngoài**, hiểu cái nào làm thay đổi TSDB local.
3. Cấu hình `remote_write` và `remote_read` đúng schema; không nhầm chúng với `scrape_configs`, `rule_files` hoặc OTLP.
4. Giải thích queue, shards, batching, retry, backpressure, external labels, `write_relabel_configs` và mất dữ liệu khi remote outage kéo dài.
5. Hiểu `read_recent`, remote-read raw series, PromQL evaluation, local/remote overlap và giới hạn quy mô truy vấn.
6. Phân tích retention, HA deduplication, cardinality, native histograms/exemplars và trách nhiệm bảo mật.
7. Dựng lab **source Prometheus → remote receiver Prometheus ← remote reader Prometheus** có TSDB riêng để chứng minh luồng dữ liệu.
8. Vận hành bằng self-monitoring metrics, API, kiểm thử đường hỏng và runbook chẩn đoán.

## 2. Sơ đồ tổng thể: ba chiều không được đánh đồng

```mermaid
flowchart LR
    E["Exporter / target /metrics"] --> S["Prometheus SOURCE: scrape + relabel"]
    S --> L["TSDB local: head / WAL / blocks"]
    L --> W["remote_write WAL reader + queues/shards"]
    W -->|"Remote Write protocol"| R["Remote receiver / long-term TSDB"]
    Q["Prometheus READER: PromQL engine"] -->|"remote_read: raw series request"| R
    R -->|"raw samples/chunks"| Q
    Q --> D["Prometheus HTTP query API / Grafana"]
    L --> LS["Source query API / local Grafana"]
```

Các mũi tên mang ý nghĩa khác nhau:

1. **Exporter → Source:** pull-based scrape để nhận metrics; target cũng có thể là exporter dùng text/OpenMetrics.
2. **Source → Local TSDB:** sample được ingest thành dữ liệu của Prometheus hiện tại; WAL hỗ trợ độ bền trước compaction.
3. **Local WAL → Remote receiver:** remote-write queue chuyển samples **bất đồng bộ** bằng giao thức remote write.
4. **Reader → Remote receiver:** remote-read client gửi selector và time range, nhận **dữ liệu time series thô**.
5. **Reader → Grafana:** Prometheus tính PromQL trên các samples trả về rồi phát kết quả qua query API.

**Không có chiều “remote_write ngược”** trong sơ đồ này: receiver không tự gửi mẫu về source. **Không có đường “remote_read → lưu thành local blocks”**: các dữ liệu đọc là input cho query execution, không phải một tác vụ import TSDB.

### Khi chỉ có một Prometheus

Một Prometheus vừa có thể:

```yaml
remote_write:
  - url: https://metrics.example.invalid/api/v1/write

remote_read:
  - url: https://metrics.example.invalid/api/v1/read
```

Nhưng đây **không phải** mặc định hoặc luôn là cách thiết kế tốt. Nếu cả local và remote đều chứa **cùng series/timestamp**, query có thể phải xử lý dữ liệu chồng lấp, tải về nhiều hơn và đối diện khả năng dữ liệu trùng/khác biệt theo backend. Một reader chuyên biệt hoặc sử dụng Query API của backend có thể đơn giản hơn, tùy mục tiêu.

Địa chỉ `example.invalid` chỉ là **placeholder**, không phải dịch vụ hoạt động; không dùng lệnh mẫu với hostname này và kết luận Prometheus lỗi.

## 3. TSDB cục bộ vẫn là thành phần trung tâm của Prometheus server

Một Prometheus server mode thông thường có:

| Thành phần | Vai trò |
| --- | --- |
| **Head** | Nhận các samples gần đây chưa thành blocks dài hạn |
| **WAL** | Ghi log để phục hồi dữ liệu head sau restart/crash |
| **Chunks / blocks** | Lưu samples đã được gom/nén theo thời gian, có index và metadata |
| **Retention** | Kiểm soát vòng đời dữ liệu local theo thời gian/kích thước |
| **PromQL engine** | Đọc local/remote data (nếu cấu hình) và đánh giá expressions |
| **Rules** | Recording/alerting rules được đánh giá theo lịch, có thể tạo thêm samples local |
| **Remote-write queue** | Đọc WAL và gửi batches tới receiver, tách khỏi query/compaction |

### Có remote write thì còn cần local TSDB không?

**Trong Prometheus server mode thông thường: có.** Bật `remote_write` không biến server thành một HTTP proxy không còn head/WAL. Scrape vẫn ingest local, recording rules vẫn có thể ghi local, query mặc định vẫn dùng local data và retention local vẫn chạy theo cấu hình.

Prometheus còn có **Agent mode** dành cho mô hình ưu tiên scrape rồi gửi từ xa, với khả năng query/rules và lưu trữ khác server mode. Không đánh đồng **server mode có remote_write** với **Agent mode**; chọn mode theo kiến trúc và phiên bản. Bài tập dưới đây dùng **server mode** để so sánh local và remote TSDB dễ quan sát.

### Retention local và remote không liên kết tự động

Ví dụ source giữ 2 ngày, backend trung tâm giữ 180 ngày:

```text
source TSDB local:  --- 2 ngày ---
remote backend:     ---------------------- 180 ngày ---------------------
```

Sau 2 ngày, dữ liệu có thể không còn truy vấn được từ **local TSDB**. Nếu đã được gửi thành công và receiver giữ lâu, nó vẫn có thể được truy vấn từ receiver **bằng giao diện mà receiver hỗ trợ**. Tuy nhiên, việc bật `remote_write` không tự:

- Thay đổi `storage.tsdb.retention` trên source.
- Thay đổi retention của receiver.
- Chuyển tất cả blocks lịch sử từ source sang receiver.
- Đảm bảo mọi mẫu đã được receiver nhận nếu queue bị lỗi.
- Cho phép Grafana tự thấy data mới nếu data source vẫn trỏ source local.

## 4. Remote write: hợp đồng “gửi mẫu ra ngoài”, không phải sao lưu TSDB toàn phần

Khi có `remote_write`, Prometheus theo dõi các mẫu đã append, đọc từ WAL rồi tổ chức **hàng đợi/shards** để gửi qua HTTP tới receiver. Điểm mạnh là decouple scrape với network, hỗ trợ batching/retries và nhiều đích.

```text
scrape + local TSDB append
          |
         WAL
          |
    WAL tailer per destination
          |
       shard queues
          |
  HTTP POST batches (Remote Write protocol)
          |
      remote receiver
```

### “Gửi” khác “được lưu vĩnh viễn”

Một mẫu được local TSDB nhận có thể chưa đến receiver tại cùng thời điểm. Receiver trả phản hồi thành công theo **giao thức và implementation của nó**, nhưng nơi lưu trữ có thể còn các bước replication/compaction hoặc persistence riêng. Đừng coi “Prometheus source scrape UP” hoặc “remote_write đã được bật” là bảo đảm mẫu đã nằm trong long-term storage với mọi đặc tính durability mong muốn.

### Vì sao gọi là bất đồng bộ?

Scrape không cần đợi mọi remote receiver hoàn tất mỗi batch trước khi sample có thể xuất hiện trong local TSDB. Queue đi từ WAL có thể **trễ vài giây hoặc lâu hơn** khi receiver chậm, network lỗi, có backlog hay thay đổi shards. Vì vậy:

```text
local query nhìn thấy sample
    ≠
remote receiver đã nhận sample
    ≠
remote querying chắc chắn nhìn thấy sample ngay
```

### Remote write có phải backup không?

**Không phải một bản backup bit-for-bit của TSDB.** Nó chuyển time series samples (và những loại dữ liệu/metadata bổ sung mà protocol và config hỗ trợ), không phải bản sao chính xác của mọi block, index, tombstone, WAL file, config file, dashboards hoặc Alertmanager state. Nếu yêu cầu disaster recovery, phải xây chiến lược backup/restore, remote storage durability, kiểm chứng missing samples và định kỳ thử restore riêng.

## 5. Remote read: lấy mẫu từ xa để xử lý query, không “đồng bộ ngược”

`remote_read` cung cấp một đường truy vấn dữ liệu ngoài local TSDB. Theo mô hình remote-read chuẩn của Prometheus, phía client gửi:

- **Label matchers/series selectors** để chọn series.
- **Khoảng thời gian** cần mẫu.
- Các khả năng response encoding/streaming phù hợp với phiên bản client và server.

Receiver trả **raw samples/chunks** để Prometheus đang truy vấn thực thi các hàm và toán tử PromQL:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Trong mô hình `remote_read` truyền thống, remote endpoint **không bắt buộc chạy nguyên biểu thức PromQL** ở trên rồi trả kết quả aggregate. Prometheus phải đọc các series phù hợp trong khoảng 5 phút, tính `rate` trên từng Counter rồi `sum`. Do đó truy vấn có cardinality cao hoặc quét nhiều năm **có thể tốn mạng, RAM và CPU tại querying Prometheus**.

### Đọc từ xa có lưu vào local TSDB không?

**Không tự động.** Query trả dữ liệu cho engine, không phải một ingestion stream nhập lại vào local head/blocks. Để sao chép data từ hệ thống này sang hệ thống khác, cần một workflow import/migration/remote write riêng có validation.

### Đọc gần hiện tại và `read_recent`

Trong cấu hình `remote_read`:

```yaml
remote_read:
  - url: https://metrics.example.invalid/api/v1/read
    read_recent: false
```

`read_recent` mặc định **`false`**: Prometheus có thể không đọc remote cho các khoảng mà local storage được kỳ vọng đã có dữ liệu đầy đủ. Điều này tránh tải mạng không cần thiết khi local có các samples gần đây. Trong lab với một Prometheus reader **không scrape metric nguồn**, ta sẽ đặt `read_recent: true` để remote có thể phục vụ cả dữ liệu mới.

**Không nên bật `read_recent: true` bừa bãi** trên một server có local và remote chứa cùng data: có thể làm tăng chi phí query và tạo chồng lấp. Giá trị phù hợp tùy topology, dữ liệu local còn đủ hay không và khả năng dedup/merge của storage/backend.

## 6. Bảng so sánh nhanh `remote_write` và `remote_read`

| Khía cạnh | `remote_write` | `remote_read` |
| --- | --- | --- |
| Hướng truyền | Từ Prometheus source **ra** receiver | Từ querying Prometheus **đến** remote endpoint để lấy data về |
| Trigger | WAL tailing và queue gửi batches | Query execution cần dữ liệu remote |
| Dữ liệu trên wire | Time series samples qua remote-write protocol | Series samples/chunks qua remote-read protocol |
| Có thay đổi local TSDB? | Samples vẫn được ingest local như bình thường | **Không** ghi những samples remote-read về local TSDB |
| Dùng để làm gì? | Centralize, fan-out, giữ dữ liệu ở backend khác | Mở phạm vi đọc/query sang dữ liệu remote |
| Tính tức thời | **Eventually delivered** theo backlog/network | Phụ thuộc request latency/backend |
| Tính bền | Cần đảm bảo queue/WAL và receiver durability | Không tự tạo bản sao dữ liệu |
| Khi endpoint lỗi | Backlog/retry, có rủi ro mất unsent samples sau outage dài | Query có thể lỗi hoặc thiếu phần remote tùy engine/backend |
| Hiệu năng | Network/CPU/memory queues, shards | Network/CPU/RAM khi tải raw series cho PromQL |
| Retention | Không tự đổi local retention | Không tự đổi local hay remote retention |
| Bật cùng lúc? | **Tùy chọn** | **Tùy chọn, độc lập** |

**Chỉ nhớ một câu:** `remote_write` là **đường đi của mẫu sau ingest**, `remote_read` là **một nguồn để truy vấn**; không cái nào tự thay thế mọi chức năng TSDB cục bộ.

## 7. Trường hợp sử dụng và giới hạn kiến trúc

| Bài toán | Lựa chọn thường phù hợp | Điều kiện quan trọng |
| --- | --- | --- |
| Cluster Prometheus giữ ngắn, trung tâm lưu dài | `remote_write` đến backend có retention dài | Receiver durability, cost, per-tenant labels |
| Nhiều clusters tập trung vào cùng hệ thống | Nhiều `remote_write` sources | Labels `cluster` và dedup/HA contract rõ |
| Một Prometheus query muốn thấy dữ liệu xa | `remote_read` khi backend hỗ trợ | Chấp nhận raw-data transfer/query CPU |
| Grafana xem dữ liệu long-term backend | Data source query API của backend **hoặc** remote-read reader | Xem backend có PromQL API riêng hay không |
| Cần đọc số liệu của job nằm ở TSDB khác | Remote read hoặc query layer phù hợp | Tránh duplicate/overlap |
| Cần tải toàn bộ blocks từ TSDB A sang B | Backup/restore/import/block shipping riêng | Remote write không phải copy blocks |
| Cần gửi alerts đến on-call | Alertmanager routing | Không dùng remote write như notification protocol |
| Cần ingest telemetry OTLP | OTLP receiver/collector phù hợp | OTLP không đồng nghĩa remote-write format |
| Cần global PromQL nhanh trên hàng tỷ samples | Distributed query/backend phù hợp | Remote read raw series có giới hạn scaling |

Ví dụ **Thanos, Cortex, Mimir, VictoriaMetrics** và các remote-storage services khác cung cấp nhiều kiến trúc lưu trữ/truy vấn, nhưng không được suy rằng mọi sản phẩm đều có cùng remote-read support, remote-write versions, retention, dedup hoặc APIs. Kiểm tra hợp đồng của chính backend đang sử dụng.

## 8. Cấu hình `remote_write`: URL, queue và bộ lọc mẫu

Trong `prometheus.yml`, `remote_write` là **top-level list**, mỗi entry đại diện một điểm đến. Ví dụ **fragment thiết kế** sau sử dụng URL minh họa; chưa đủ thông tin auth/TLS để chạy production:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-eu
    replica: prometheus-a

remote_write:
  - name: metrics-central
    url: https://metrics.example.invalid/api/v1/write
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      max_shards: 4
      max_samples_per_send: 2000
      batch_send_deadline: 5s
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_requests_total|http_request_duration_seconds_.*'
        action: keep
```

Đây là **cấu hình chọn lọc metrics**; không nên copy trực tiếp vào production vì chỉ chuyển những metric names khớp regex. Đặc biệt, nếu bạn mong đợi recording metrics hay `up` ở remote, chúng **không được gửi** với rule trên.

### Các trường quan trọng

| Trường | Ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| `url` | Endpoint receiver hỗ trợ remote-write protocol | Dùng sai `/api/v1/query` hoặc `/metrics` |
| `name` | Tên định danh remote-write configuration, hỗ trợ phân biệt metrics/logs | Không đặt tên khi có nhiều destinations |
| `remote_timeout` | Timeout HTTP của lệnh gửi | Quá ngắn gây retries khi receiver chậm |
| `queue_config.capacity` | Dung lượng hàng đợi samples trong mỗi shard | Quá lớn dùng nhiều RAM; quá nhỏ dễ block |
| `queue_config.max_shards` | Giới hạn số shards gửi song song | Tăng vô hạn dễ làm quá tải receiver |
| `queue_config.max_samples_per_send` | Kích thước batch mong muốn | Batch lớn gây timeout/payload limit |
| `queue_config.batch_send_deadline` | Giới hạn thời gian đợi để gửi batch | Cấu hình quá nhỏ tăng request overhead |
| `write_relabel_configs` | Giữ/drop/sửa labels và metrics **trước khi chuyển đi** | Lỡ drop telemetry bắt buộc |

Các giá trị minh họa không phải cấu hình tối ưu cho mọi workloads. Bắt đầu bằng defaults phù hợp phiên bản rồi dựa trên **pending samples, send latency, error rate, CPU/RAM, request rate và receiver capacity** để tune.

### Một điểm đến hay nhiều?

```yaml
remote_write:
  - name: primary
    url: https://primary.example.invalid/api/v1/write
  - name: secondary
    url: https://secondary.example.invalid/api/v1/write
```

Prometheus tạo luồng/queue gửi tương ứng cho từng destination. Nếu một nơi lỗi, nơi còn lại có thể tiếp tục hoạt động **trong giới hạn tài nguyên/quản lý queue riêng**; nhưng cả hai gửi cùng metrics (trừ khi có `write_relabel_configs` khác). Đây là **fan-out**, không phải replication protocol bảo đảm atomic commit hoặc tự dedup tại đích.

### Vị trí trong pipeline

```text
target discovery → target relabeling → scrape
      → metric_relabel_configs → local TSDB append/WAL
      → external labels (nếu chưa có trong sample)
      → write_relabel_configs → remote-write queues → receiver
```

Đây là mô hình đọc hiểu quan trọng: `metric_relabel_configs` có thể làm một sample **không được ingest local**, còn `write_relabel_configs` có thể làm một sample **vẫn ở local nhưng không gửi remote**. Không dùng hai loại relabel để giải thích thay cho nhau.

## 9. External labels: định danh cluster/replica khi dữ liệu rời Prometheus

`external_labels` có nhiệm vụ đưa ngữ cảnh bên ngoài vào các đường tích hợp như remote write, federation và alerting. Ví dụ:

```yaml
global:
  external_labels:
    cluster: prod-eu
    environment: production
    replica: prometheus-a
```

Ở một hệ thống nhiều clusters, `http_requests_total{job="checkout",instance="a"}` từ hai clusters có thể trùng bộ nhãn ban đầu. Nếu remote receiver nhận cả hai mà **không có nhãn cluster/tenant**, chúng có nguy cơ bị hiểu là cùng series hoặc tạo trùng dữ liệu khó phân biệt.

### Phân biệt nhãn trong local query và remote write

Giả sử raw metric source:

```text
demo_remote_requests_total{job="demo-exporter",instance="exporter:8000",route="/checkout"}
```

Source có:

```yaml
global:
  external_labels:
    cluster: course-lab
```

Trong **local PromQL trên source**, metric được scrape **không tự có nhãn `cluster`** chỉ vì `external_labels` được cấu hình. Trên remote-write wire, label `cluster="course-lab"` có thể được thêm (nếu sample chưa có `cluster`). Vì vậy:

```promql
# Tại SOURCE local:
demo_remote_requests_total{job="demo-exporter"}
```

và:

```promql
# Tại RECEIVER sau remote write:
demo_remote_requests_total{job="demo-exporter",cluster="course-lab"}
```

có thể trả bộ nhãn **khác nhau ở `cluster`** nhưng đại diện cùng nguồn. Đây là hành vi có chủ ý trong integration path, **không** phải hai lần scrape độc lập.

### External labels không thay nhãn đã có

Nếu sample đã có `cluster="prod-apac"` do instrumentation/scrape, external label `cluster="prod-eu"` không phải chính sách “ghi đè tất cả labels”. Cần xác minh precedence/label conflicts và giữ **một nguồn sự thật** cho mỗi chiều quan trọng. Không dán nhãn production lên samples của staging để làm dashboard gọn hơn.

### HA replicas và nguy cơ nhân đôi traffic

Hai Prometheus replicas cùng scrape một target:

```text
replica="a" → central
replica="b" → central
```

Nếu receiver lưu cả hai như **hai series riêng**, một câu `sum by(cluster,service)(rate(...))` có thể **đếm đôi** throughput. Một backend có HA dedup có thể hỗ trợ gộp logically duplicate replicas, nhưng **không phải chức năng mặc định của remote_write protocol**. Cần quy ước `cluster`, `replica`, cơ chế dedup và nơi Grafana query rõ ràng.

## 10. `write_relabel_configs`: lọc remote khác với lọc local

Giả sử source scrape:

```text
http_requests_total{job="checkout"} 100
process_resident_memory_bytes{job="checkout"} 40000000
go_gc_duration_seconds_sum{job="checkout"} 0.1
```

Muốn chỉ chuyển business metrics:

```yaml
remote_write:
  - url: https://metrics.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_requests_total'
        action: keep
```

Receiver có thể chỉ nhận `http_requests_total`. **Local source vẫn có cả ba metrics** nếu không bị metric relabeling ở scrape path loại bỏ.

### Vì sao phải giữ metric name?

`__name__` là nhãn đặc biệt mang tên metric. Khi `write_relabel_configs` sửa/drop `__name__` hoặc các identity labels, bạn có thể tạo collision giữa series vốn khác nhau. Không dùng các quy tắc loại bỏ labels như `instance`/`cluster` một cách tùy tiện chỉ để giảm cardinality tại receiver.

### Một cách giảm volume đúng hơn

Nếu dashboard/alerts chỉ cần throughput theo service, có thể tạo **recording rules** `service:http_requests:rate5m` với aggregation hợp lệ rồi remote write **recorded metrics** thay vì toàn bộ raw high-cardinality series. Nhưng:

- Remote chỉ có dữ liệu **đã aggregate**, không thể drill down tới instance/route đã bỏ.
- Recording rule là rate estimate, không phải Counter; không áp `rate` lại như Counter raw.
- Phải kiểm tra rule dependencies, evaluation interval, missing data và window.
- Không đặt tên aggregate bằng tên metric raw nếu semantics đã khác.

### Giảm volume bằng relabeling không đồng nghĩa giảm local TSDB footprint

`write_relabel_configs` chỉ lọc **đường gửi remote**. Head series, WAL và retention local vẫn chịu chi phí của metrics đã ingest. Nếu muốn giảm chi phí local, xem instrumentation, scrape limits và `metric_relabel_configs`, cân nhắc tác động dashboard/alerting trước khi bỏ samples tại nguồn.

## 11. Queue và backpressure của remote write

Mỗi remote-write destination duy trì **queue shards**. Chunks of samples được WAL tailer đọc và phân phối vào shards, có batch size/deadline, số shards co giãn theo backlog/throughput trong các implementation hỗ trợ.

```text
WAL tail
  │
  ├── shard 1 → batch → HTTPS → remote
  ├── shard 2 → batch → HTTPS → remote
  ├── shard 3 → batch → HTTPS → remote
  └── shard N → batch → HTTPS → remote
```

### Khi receiver chậm

1. Send latency và hàng đợi **pending samples** tăng.
2. Các shards có thể tăng số lượng gửi đồng thời đến giới hạn cấu hình.
3. Khi một shard đầy, quá trình đọc/phân phối từ WAL có thể bị chặn; queue backlog lan sang những shards khác.
4. CPU/memory của source tăng do queue buffers, series cache và nhiều shard goroutines.
5. Nếu sự cố kéo dài hơn khả năng **WAL retention/truncation và khả năng recovery** của phiên bản, các samples chưa gửi có thể **mất khỏi luồng remote write** dù source từng lưu local.

### Hệ quả bộ nhớ

Một ước lượng thiết kế cho phần bộ nhớ queue có tỉ lệ với:

\[
\text{shards} \times
(\text{capacity} + \text{max\_samples\_per\_send})
\]

Đây chỉ là số **sample slots** liên quan, không phải RAM tổng tính bằng bytes. Còn series labels cache, Go runtime, compression buffers, WAL reader và TSDB head. Khi tăng `capacity` hoặc `max_samples_per_send`, cũng phải xem `max_shards` để tránh tăng đồng thời cả concurrency lẫn memory.

### WAL không phải “hàng đợi vô hạn”

Prometheus remote-write tuning guide mô tả giới hạn recovery trong trường hợp receiver ngừng quá lâu khi WAL bị compact/truncated; tài liệu truyền thống lấy tình huống khoảng **2 giờ** để cảnh báo nguy cơ mất những samples chưa chuyển. **Không biến con số đó thành SLA cố định** trên mọi version, modes hoặc custom configurations. Thực tế phải giám sát backlog age, WAL lifecycle, remote endpoint recovery và thử nghiệm outage có kiểm soát.

### Backoff và retry không tạo khả năng chống lỗi tuyệt đối

Remote write có thể retry lỗi transient theo cấu hình (ví dụ network/5xx). Những lỗi **non-recoverable** như payload invalid, authentication failure hoặc loại request bị receiver từ chối có thể làm samples bị đánh dấu failed/drop tùy HTTP code và version. HTTP 429 có chính sách retry tùy cấu hình/giao thức; đừng giả định mọi 4xx đều retry hoặc mọi 5xx đều không mất dữ liệu.

## 12. Remote write protocol: khác HTTP JSON và Prometheus Query API

`remote_write` gửi request theo **Prometheus Remote Write protocol** đến receiver, thường là **HTTP POST chứa binary protobuf nén Snappy** ở các phiên bản/format phổ biến. Đừng thử:

```bash
# Sai giao thức: remote-write receiver không phải HTTP form/JSON query API.
curl -X POST \
  -H 'Content-Type: application/json' \
  -d '{"metric":"http_requests_total","value":1}' \
  'http://127.0.0.1:9091/api/v1/write'
```

và mong nó tạo sample. Payload phải theo protobuf schema, content encoding, headers, timestamps/labels và các quy tắc của spec; **Prometheus source sẽ tự tạo và gửi đúng** khi `remote_write` được cấu hình.

### Remote Write 1.x và 2.x

| Khía cạnh | Mô hình thường gặp |
| --- | --- |
| Remote-write 1.x | `prometheus.WriteRequest`, nén Snappy, supported rộng |
| Remote-write 2.x | `io.prometheus.write.v2.Request`, bổ sung encoding/metadata/semantics và response contract |
| Receiver support | Tùy phiên bản, phải negotiate/đọc tài liệu |
| Native histograms | Phụ thuộc Prometheus version và khả năng receiver/format |
| Exemplars/metadata | Không mặc định mọi hệ thống giữ đầy đủ; cần config/protocol tương ứng |

Theo tài liệu hiện hành, Remote Write 2.0 có các thay đổi đáng kể và bản spec có thể đang ở trạng thái **experimental/release-candidate**. Không tự chuyển `protobuf_message: io.prometheus.write.v2.Request` trên production khi receiver mới chỉ biết `prometheus.WriteRequest`; có thể dẫn đến lỗi negotiation hoặc thậm chí lỗi tương thích khó phát hiện. Cần test trên phiên bản **thực sự cài đặt** ở cả hai phía.

### Remote read protocol cũng không phải GET query JSON

Một remote-read endpoint thường là `/api/v1/read` và nhận requests theo remote-read protocol dành cho samples/chunks. Người dùng và Grafana thường gọi **`/api/v1/query` hoặc `/api/v1/query_range`** trên **querying Prometheus** (hoặc backend PromQL API), không gửi raw PromQL string thẳng vào `/api/v1/read` rồi kỳ vọng JSON vector.

### Quan hệ với OpenTelemetry

OTLP có mục tiêu và data model rộng hơn, hỗ trợ nhiều tín hiệu quan sát; Prometheus Remote Write chủ yếu là truyền metric time series. Một collector có thể chuyển đổi OTLP metrics sang remote write theo khả năng/exporter cấu hình, nhưng **OTLP receiver ≠ remote-write receiver** về endpoint và payload.

## 13. Cấu hình `remote_read` và chính sách chọn remote source

Một reader muốn lấy dữ liệu từ hệ thống bên ngoài có thể cấu hình:

```yaml
remote_read:
  - name: long-term
    url: https://metrics.example.invalid/api/v1/read
    remote_timeout: 30s
    read_recent: false
```

Đây là **fragment minh họa**; endpoint phải thực sự hỗ trợ remote-read protocol, và hệ thống production cần authentication/TLS. Không nhầm `/api/v1/read` với `/api/v1/query`.

### Các trường chính

| Trường | Tác dụng | Chú ý |
| --- | --- | --- |
| `name` | Phân biệt remote read config trong metrics/logs | Nên đặt khi có nhiều endpoints |
| `url` | Remote read endpoint | Cần đúng path/API protocol |
| `remote_timeout` | Timeout truy vấn về remote | Query lớn dễ quá tải client và backend |
| `read_recent` | Có đọc remote cho khoảng thời gian mà local được kỳ vọng đầy đủ hay không | Default `false`, trong lab sẽ dùng `true` |
| `required_matchers` | Chỉ truy vấn remote khi selector có các equality matchers bắt buộc | Giảm truy vấn quá rộng, có thể làm query rỗng nếu thiếu matcher |
| `filter_external_labels` | Liên quan cách dùng external labels khi gửi selectors sang remote | Xác minh semantics khi có external labels/HA |
| HTTP/TLS/auth settings | Quyền truy cập, proxy, mTLS, bearer token | Không để secrets trong YAML commit công khai |

### `required_matchers` là gì?

Một reader phục vụ nhiều users có thể không muốn gửi mọi query rộng tới storage dài hạn:

```yaml
remote_read:
  - url: https://metrics.example.invalid/api/v1/read
    required_matchers:
      cluster: prod-eu
```

Khi có policy này, một selector như:

```promql
http_requests_total{cluster="prod-eu",service="checkout"}
```

đáp ứng điều kiện equality matcher; trong khi:

```promql
http_requests_total{service="checkout"}
```

có thể **không kích hoạt remote read từ endpoint này**. Nếu local TSDB không có metric, kết quả rỗng không chứng minh storage remote bị mất. Đây là một **rào cản chọn nguồn query**, không thay thế authorization/tenant isolation.

### Truy vấn hiện tại từ remote với `read_recent: true`

Một reader chuyên dùng truy vấn remote, không tự scrape metric của application, có thể:

```yaml
remote_read:
  - url: http://receiver:9090/api/v1/read
    read_recent: true
    remote_timeout: 30s
```

Như vậy Prometheus có thể đi tới remote endpoint ngay cả cho dữ liệu gần hiện tại mà local TSDB riêng của reader không có. Đây là lựa chọn có chủ đích trong lab, **không phải đề xuất mặc định cho mọi production Prometheus**.

## 14. Local + remote trong query: phạm vi, overlap và tính nhất quán

Một Prometheus có `remote_read` không chuyển toàn bộ engine sang storage ngoài. Engine có thể lấy dữ liệu từ local và từ những remote read endpoints được chọn, rồi tính toán PromQL.

### Không coi `remote_read` là “fallback tự động chỉ khi local mất”

Ví dụ source vừa giữ local 15 ngày, vừa remote write sang backend 180 ngày, rồi cấu hình remote_read lại backend:

```text
Ngày -180 ......................... -15 .......... hiện tại
remote:  *************************** **************
local:                                **************
                                          OVERLAP
```

Nếu query đọc 30 ngày, một phần dữ liệu local/remote **chồng lấp**. Không mặc định Prometheus sẽ luôn “tự ưu tiên local, bỏ remote” đúng như ứng dụng kỳ vọng hoặc backend tự dedup hoàn hảo. Kết quả thực tế có thể phụ thuộc time boundaries, sample identity, backend và cách queryable layer kết hợp các series.

### Hai câu hỏi kiểm thử cần đặt

1. **Dữ liệu overlap có trùng labelsets/timestamps hay không?** External labels và replica labels có thể khiến remote series **khác identity** với local series.
2. **Query có được thực thi đúng nghĩa?** Một phép `sum` hoặc `rate` trên các bản sao độc lập có thể double count hoặc làm thay đổi kết quả, tùy selectors và hệ thống dedup.

Khi có nhu cầu dài hạn quy mô lớn, cân nhắc **query layer của backend** vốn hỗ trợ dedup/distributed PromQL và cách đặt nhãn phù hợp, thay vì dựa vào remote_read raw series của một Prometheus nhỏ.

### Chọn khoảng truy vấn chồng lấp để test

Với cùng timestamp trong local và remote:

```promql
http_requests_total{service="checkout"}
```

đọc các labelsets và sample timestamps tại local, receiver và Prometheus query hợp nhất. Sau đó kiểm tra:

```promql
sum by (cluster, service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Nếu source local không có nhãn `cluster` nhưng remote data có, phép tổng theo cluster có thể tạo những kết quả khác với ý định nghiệp vụ. Đây là vấn đề **label contract và query topology**, không phải lỗi toán học của `rate`.

## 15. Remote read không phải “PromQL đẩy xuống backend” theo mặc định

Với remote-read protocol chuẩn, dữ liệu trả về thường là **raw series samples/chunks**. Khi người dùng query:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Prometheus cần lấy những bucket series phù hợp, rồi tính `rate`, `sum`, `histogram_quantile`. Nếu số buckets × instances × routes × clusters rất lớn, một Prometheus query frontend có thể cần tải lượng dữ liệu lớn, tiêu tốn RAM và network bandwidth.

### Những điều cần giám sát khi dùng remote read

- Query latency và timeout từ remote read.
- Số series/samples/chunks phải tải cho mỗi query.
- CPU/RAM của **querying Prometheus**, không chỉ storage backend.
- Retry/connection errors, TLS handshake/auth.
- Cache/query fan-out ở reverse proxy hoặc backend.
- Retention/downsampling/compaction của backend và ảnh hưởng resolution.

### Khi nào nên dùng backend Query API trực tiếp?

Nếu backend hỗ trợ **Prometheus-compatible /api/v1/query(_range)** hoặc có distributed query engine, Grafana có thể sử dụng backend đó làm data source. Cách này có thể phù hợp hơn cho long-range queries vì query được xử lý gần data hơn. Đừng giả định tất cả backends remote-write-capable đều hỗ trợ **remote_read** hay **full PromQL Query API**; hai khả năng là độc lập.

### “Remote read thành công” không chứng minh local TSDB đã có data

Nếu reader có:

```promql
demo_remote_requests_total{cluster="course-lab"}
```

và query trả samples, nguyên nhân có thể đơn giản là remote endpoint trả dữ liệu; reader **chưa hề scrape exporter** và **chưa hề ghi** những samples đó thành local blocks. Tình huống này sẽ được chứng minh trong lab.

## 16. Bảo mật và quyền truy cập remote storage

Remote write thường gửi **labels định danh hạ tầng, service, route, namespace**, đôi khi vô tình có user ID, URL query hoặc nhãn nhạy cảm. Cần xem đây là dữ liệu được gửi tới **một hệ thống ngoài local cluster** và áp dụng chính sách phân quyền/lưu trữ của tổ chức.

### Các yêu cầu tối thiểu

1. Dùng HTTPS/TLS/mTLS khi traffic qua mạng không tin cậy.
2. Cấu hình authorization và tenant isolation trên **receiver/query backend**, không chỉ chặn ở source.
3. Không ghi bearer tokens/passwords trực tiếp vào Git; dùng file secrets, workload identity, Vault hoặc hệ thống quản lý bí mật phù hợp.
4. Không mở remote-write receiver ra Internet không kiểm soát. Endpoint ingest có thể tạo **chi phí tài nguyên và cardinality** lớn, dễ bị lạm dụng.
5. Lọc PII, raw URLs, user IDs ở instrumentation trước khi metrics được scrape/chuyển đi.
6. Giới hạn series/sample rate, request size, max labels và retention theo tenant nếu backend hỗ trợ.
7. Kiểm tra TLS CA, certificates, proxy routing và network policy; không dùng `insecure_skip_verify` chỉ để “cho hết lỗi”.
8. Theo dõi access logs/usage và xóa/retention dữ liệu theo chính sách compliance.

### Fragment auth bằng file secret

```yaml
remote_write:
  - url: https://metrics.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /run/secrets/remote-write-token
    tls_config:
      ca_file: /etc/ssl/certs/ca-certificates.crt
```

File secret và CA phải thực sự tồn tại, được mount đúng với quyền đọc tối thiểu. Đây là **ví dụ thiết kế**, không phải cấu hình sẵn chạy nếu không có secrets. Không nhúng token thật trong markdown, alert annotations, `curl -v` hoặc logs.

### Lab chỉ dùng HTTP trong Docker network

Ở phần thực hành, receiver nhận HTTP trên một Docker Compose network cục bộ và host ports bind `127.0.0.1`. Đây chỉ là mô phỏng để quan sát data flow; không tái sử dụng nguyên trạng làm dịch vụ remote-write công khai trên production.

## 17. Lab kiến trúc: ba Prometheus có ba TSDB riêng

Để chứng minh rõ ràng, lab dùng:

```text
                 GET /metrics
Python exporter --------------> Prometheus SOURCE
                                   │ local TSDB
                                   └── remote_write → Prometheus RECEIVER
                                                       │ receiver TSDB
Prometheus READER ←── remote_read /api/v1/read ────────┘
       │ local TSDB chỉ chứa self-scrape
       └── /api/v1/query → người học / Grafana
```

### Vì sao ba Prometheus thay vì hai?

Nếu source vừa `remote_write` vừa `remote_read` từ đúng receiver vừa nhận các samples nguồn, query có thể đọc cùng dữ liệu từ **local** và **remote**. Điều đó làm lab khó chứng minh “dữ liệu remote-read không tự được ghi local” và tạo rủi ro overlap.

Với **ba servers**:

- **SOURCE** scrape exporter, ghi TSDB local và remote write **chỉ hai demo metrics**.
- **RECEIVER** không scrape exporter; nhận remote write và ghi vào TSDB **riêng**.
- **READER** không scrape exporter; có remote read tới receiver và một local TSDB để lưu **self-monitoring**, không ghi demo metrics qua scrape.

Một metric demo có mặt trên READER qua `/api/v1/query` vì **remote read**, không phải vì reader trở thành replica local của SOURCE/RECEIVER.

### Kiến thức và điều kiện

Lab dành cho Linux/macOS/Windows có Docker Compose, cần ít nhất ba Prometheus containers và một Python container. Mỗi Prometheus instance có volume và config riêng; chỉ dùng dữ liệu giả. Không có authentication/TLS trên Docker network nên **không dùng trên mạng mở**.

### Kết quả dự kiến

| Nơi query | Metric demo có thể thấy? | Nhãn `cluster` | Nguồn |
| --- | --- | --- | --- |
| SOURCE `:9090` | Có, khi scrape UP | Thường **không có** trong local series (chỉ set external label) | TSDB source |
| RECEIVER `:9091` | Có, sau remote-write gửi thành công | **`cluster="course-lab"`** | TSDB receiver |
| READER `:9092` | Có, khi remote-read hoạt động | **`cluster="course-lab"`** | Đọc qua remote-read từ receiver |

Không kỳ vọng receiver/reader nhìn thấy sample mới **ngay cùng mili-giây** với source: remote write là luồng bất đồng bộ, remote read còn phụ thuộc network/receiver query.

## 18. Tạo thư mục lab và Python exporter

Trên Linux/macOS hoặc terminal POSIX có Docker Compose:

```bash
mkdir -p prometheus-remote-storage-lab/config
mkdir -p prometheus-remote-storage-lab/exporter
cd prometheus-remote-storage-lab
```

Cấu trúc file người học sẽ tự tạo:

```text
prometheus-remote-storage-lab/
├── compose.yaml
├── config/
│   ├── source.yml
│   ├── receiver.yml
│   └── reader.yml
└── exporter/
    └── exporter.py
```

Trên PowerShell tạo thư mục tương đương bằng công cụ phù hợp. Các tệp này là **đầu vào lab được mô tả trong bài**, không phải những tệp Worker đang được phép tạo trong module.

### Tạo `exporter/exporter.py`

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()


def expose():
    elapsed = max(0, int(monotonic() - STARTED))
    lines = [
        "# HELP demo_remote_requests_total Simulated HTTP requests.",
        "# TYPE demo_remote_requests_total counter",
        (
            'demo_remote_requests_total{route="/checkout",'
            'method="GET"} ' + str(3 * elapsed)
        ),
        (
            'demo_remote_requests_total{route="/checkout",'
            'method="POST"} ' + str(1 * elapsed)
        ),
        "# HELP demo_remote_queue_depth Simulated queue depth.",
        "# TYPE demo_remote_queue_depth gauge",
        'demo_remote_queue_depth{route="/checkout"} 7',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is supported")
            return

        data = expose()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Dữ liệu kỳ vọng

| Metric | Labels từ exporter | Giá trị/ngữ nghĩa |
| --- | --- | --- |
| `demo_remote_requests_total` | `route="/checkout",method="GET"` | Counter tăng xấp xỉ 3 req/s |
| `demo_remote_requests_total` | `route="/checkout",method="POST"` | Counter tăng xấp xỉ 1 req/s |
| `demo_remote_queue_depth` | `route="/checkout"` | Gauge cố định 7 |

Prometheus source tự thêm `job="demo-exporter"` và `instance="exporter:8000"` ở scrape path. Receiver có thể nhận thêm external labels `cluster` và `replica` trên đường remote write.

### Vì sao dùng Counter và Gauge?

Sự khác nhau giúp bài lab kiểm chứng cả **sample transfer** lẫn **PromQL computation**:

```promql
sum by (method) (
  rate(demo_remote_requests_total[1m])
)
```

ra giá trị xấp xỉ **3** và **1** sau khi đủ samples; còn:

```promql
demo_remote_queue_depth
```

ra một Gauge **7**. Khi reader truy vấn được cả hai, ta biết nó nhận dữ liệu **thô phù hợp** để tự tính PromQL, chứ không chỉ nhận một con số aggregate cố định từ receiver.

## 19. Cấu hình SOURCE: scrape, TSDB local và remote write

Tạo `config/source.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s
  external_labels:
    cluster: course-lab
    replica: writer-a

scrape_configs:
  - job_name: source-self
    static_configs:
      - targets: ["source:9090"]

  - job_name: demo-exporter
    scrape_interval: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ["exporter:8000"]

remote_write:
  - name: receiver-lab
    url: http://receiver:9090/api/v1/write
    remote_timeout: 10s
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_remote_requests_total|demo_remote_queue_depth'
        action: keep
```

### Điều gì sẽ có trong SOURCE local TSDB?

Source scrape cả self-metrics (job `source-self`) và exporter (job `demo-exporter`). Do `write_relabel_configs` chỉ áp dụng **sau local ingest**, source **vẫn giữ** các self-metrics như `up` và `prometheus_tsdb_head_series`.

### Điều gì được gửi đến RECEIVER?

Chỉ những samples có metric name khớp:

```text
demo_remote_requests_total
demo_remote_queue_depth
```

Remote receiver **không** được gửi tự động các metrics `up` hoặc `prometheus_*` của source trong lab, bởi `write_relabel_configs` `keep` đã loại chúng ra khỏi **đường gửi**. Điều này giúp tránh tạo dữ liệu chồng lấp với self-scrape của receiver.

### Tại sao remote URL là `receiver:9090` chứ không phải localhost?

Trong Docker Compose network, tên service `receiver` được resolve tới container tương ứng. Với source container, `localhost:9090` là chính **source** chứ không phải receiver. URL phải là:

```text
http://receiver:9090/api/v1/write
```

Không dùng `http://127.0.0.1:9091` bên trong source container rồi nghĩ rằng 9091 là port receiver của host. Port 9091 được publish **cho trình duyệt/curl ở host**, không cần dùng cho kết nối container-to-container.

## 20. Cấu hình RECEIVER: có TSDB riêng và bật nhận remote write

Tạo `config/receiver.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["receiver:9090"]
```

Receiver này **không có scrape job `demo-exporter`**. Nó sẽ chỉ thấy các demo metrics khi **remote_write từ source** gửi samples thành công.

### Bật endpoint remote-write receiver

Trong Compose bên dưới, receiver được chạy với command line flag:

```text
--web.enable-remote-write-receiver
```

Flag này mở endpoint nhận:

```text
POST /api/v1/write
```

theo Remote Write protocol. **Mặc định receiver endpoint không bật** trên Prometheus server thông thường. Nếu bạn quên flag, source có thể báo 404/không gửi được data. Đừng nhầm với `--web.enable-admin-api` hay `--web.enable-lifecycle` — cả hai không cần cho lab và có rủi ro nếu mở ra mạng công khai.

### Đây có phải backend long-term production được khuyến nghị?

Không. Sử dụng một Prometheus server để **nhận remote write** chỉ là bài tập chứng minh protocol/TSDB. Trong môi trường production, Prometheus remote-write receiver **không mặc định có semantics và khả năng scale/dedup/tenant isolation như một remote-storage hệ phân tán chuyên dụng**. Cần đánh giá storage backend thực với retention, replication, quotas và HA.

## 21. Cấu hình READER: remote read, không scrape application

Tạo `config/reader.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: reader-self
    static_configs:
      - targets: ["reader:9090"]

remote_read:
  - name: receiver-lab
    url: http://receiver:9090/api/v1/read
    remote_timeout: 30s
    read_recent: true
```

### Tại sao reader vẫn có local TSDB?

Reader là một **Prometheus server** với self-scrape job `reader-self`. Nó ingest những metrics của chính mình vào local TSDB, nhưng **không scrape `demo-exporter`**. Do đó việc reader query được `demo_remote_requests_total` chỉ xảy ra nhờ **`remote_read`**, không phải data được copy vào local TSDB qua remote read.

### Tại sao `read_recent: true`?

Lab cần query những samples gần thời điểm vừa scrape/remote-write. Nếu reader giữ mặc định `false`, remote read có thể không được gọi cho các khoảng mà Prometheus kỳ vọng local storage đủ dữ liệu; khi đó query current data từ reader **có thể rỗng** dù receiver đã có samples. `true` làm reader hỏi receiver cho dữ liệu mới.

Trong production, nếu reader vừa ingest application metrics local vừa remote-read dữ liệu đó, bật `true` có thể tăng query cost và overlap. Vì vậy **chỉ dùng `true` khi biết lý do**.

### Endpoint `/api/v1/read` có sẵn không?

Prometheus server phơi bày endpoint remote read `/api/v1/read` theo thiết kế của remote-storage integration. Nó **khác** endpoint remote-write receiver `/api/v1/write` vốn cần flag bật. Đừng thêm flag `--web.enable-remote-write-receiver` vào reader chỉ để dùng `remote_read`; reader không nhận remote-write trong lab này.

## 22. Docker Compose: bốn containers, ba volumes riêng biệt

Tạo `compose.yaml`:

```yaml
services:
  exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  source:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/source.yml:/etc/prometheus/prometheus.yml:ro
      - source-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter
      - receiver

  receiver:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/receiver.yml:/etc/prometheus/prometheus.yml:ro
      - receiver-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-remote-write-receiver

  reader:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9092:9090"
    volumes:
      - ./config/reader.yml:/etc/prometheus/prometheus.yml:ro
      - reader-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - receiver

volumes:
  source-data:
  receiver-data:
  reader-data:
```

### Sơ đồ các port

| Service | Port host | Mục đích |
| --- | --- | --- |
| SOURCE | `127.0.0.1:9090` | Xem local TSDB/scrapes |
| RECEIVER | `127.0.0.1:9091` | Xem samples đã remote-write đến |
| READER | `127.0.0.1:9092` | Query qua remote read |
| Python exporter | Không publish host | Chỉ source scrape qua Compose network |

`depends_on` không kiểm tra receiver đã ready. Source có thể thử gửi trước khi receiver sẵn sàng và phải retry theo remote-write queue. Trong lab, ta quan sát trạng thái sau khi các services ổn định. Cách triển khai production cần health checks/restarts/rolling changes rõ hơn.

### Về image versions

Hai image tags là ví dụ cố định cho môi trường thực hành, **không** khẳng định chúng là latest. Thực tế cần xác minh version và ghim digest/security patches nếu policy yêu cầu. Lab dùng HTTP không có auth trong mạng riêng; port API trên host chỉ bind loopback, không dùng cấu hình này cho internet-facing service.

## 23. Validate và khởi động lab

Đứng trong `prometheus-remote-storage-lab` sau khi tạo đủ bốn files:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool source \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool receiver \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool reader \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
```

### Kiểm tra Prometheus đã sẵn sàng

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
curl -fsS 'http://127.0.0.1:9092/-/ready'
```

Nếu một endpoint chưa ready, kiểm tra Compose logs và cách mount config. Sau đó mở ba UI:

- SOURCE: `http://127.0.0.1:9090`.
- RECEIVER: `http://127.0.0.1:9091`.
- READER: `http://127.0.0.1:9092`.

Trong SOURCE, **Status → Targets** phải hiển thị `job="demo-exporter"` UP khi exporter HTTP sẵn sàng. Trong RECEIVER/READER, bạn **không nên thấy target `demo-exporter` trong danh sách scrape targets**, vì các Prometheus này không scrape exporter.

### Xác minh các cấu hình đang được nạp

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9091/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9092/api/v1/status/config'
```

Trong JSON `data.yaml`, SOURCE phải có `remote_write` và `external_labels`; READER có `remote_read` và `read_recent:true`; RECEIVER chỉ cần self-scrape config (cờ receiver nằm ở **command line**, không phải cấu hình YAML). Không dựa riêng vào file host: kiểm tra **config thực đã được Prometheus nạp**.

### Khi receiver không có data ngay

Remote write là bất đồng bộ, và exporter cần được scrape thành công. Hãy xác nhận lần lượt:

1. SOURCE scrape UP.
2. Raw demo metric có mặt ở SOURCE.
3. SOURCE remote-write queue không báo send failure kéo dài.
4. RECEIVER đã bật remote-write receiver và không báo HTTP 404/405/auth errors.
5. Demo metric xuất hiện tại RECEIVER sau khi một batch được gửi.
6. READER truy vấn được nó thông qua remote read.

Không sửa query bằng cách đoán khi bước (1) vẫn chưa thành công.

## 24. Thí nghiệm 1: cùng metric qua local, receiver và reader

### A — Trên SOURCE, xem metric local

```bash
curl -fsSG \
  --data-urlencode 'query=demo_remote_queue_depth{job="demo-exporter"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng **một Gauge series**, value `7` với labels `job="demo-exporter"`, `instance="exporter:8000"` và `route="/checkout"`. Nhãn `cluster`/`replica` **không nhất thiết** nằm trên local metric vì chúng là `external_labels`.

### B — Trên RECEIVER, xem metric được chuyển tới

```bash
curl -fsSG \
  --data-urlencode 'query=demo_remote_queue_depth{job="demo-exporter",cluster="course-lab",replica="writer-a"}' \
  'http://127.0.0.1:9091/api/v1/query'
```

Kỳ vọng **một Gauge series**, value `7`, có thêm external labels `cluster` và `replica`. Nếu không thấy, cần điều tra remote write từ SOURCE đến RECEIVER; đừng nhầm remote read, vì receiver chưa liên quan reader.

### C — Trên READER, xem metric bằng remote read

```bash
curl -fsSG \
  --data-urlencode 'query=demo_remote_queue_depth{cluster="course-lab",replica="writer-a"}' \
  'http://127.0.0.1:9092/api/v1/query'
```

Kỳ vọng một series value `7`, labels giống receiver. **READER không có job scrape exporter**. Dữ liệu xuất hiện nhờ đường remote read, không phải copy blocks/samples về local TSDB.

### D — Query Counter rates từ cả ba servers

SOURCE:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_remote_requests_total{job="demo-exporter"}[1m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

RECEIVER:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_remote_requests_total{cluster="course-lab"}[1m]))' \
  'http://127.0.0.1:9091/api/v1/query'
```

READER:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_remote_requests_total{cluster="course-lab"}[1m]))' \
  'http://127.0.0.1:9092/api/v1/query'
```

Kỳ vọng sau khi có đủ samples cho `rate`:

| Nhãn `method` | Throughput xấp xỉ |
| --- | ---: |
| GET | 3 requests/s |
| POST | 1 requests/s |

Đây là **ước tính từ Counter**; những lần scrape đầu chưa đủ hai samples có thể khiến vector rỗng, còn queue trễ có thể làm receiver/reader chưa có samples mới nhất. Không đòi ba responses có timestamps/values hoàn toàn bằng nhau khi bạn query ở ba thời điểm khác nhau.

## 25. Thí nghiệm 2: external labels và lọc riêng remote write

SOURCE cấu hình:

```yaml
global:
  external_labels:
    cluster: course-lab
    replica: writer-a

remote_write:
  - url: http://receiver:9090/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_remote_requests_total|demo_remote_queue_depth'
        action: keep
```

### Đối chiếu một self-monitoring metric

Trên SOURCE:

```promql
up{job="source-self"}
```

Kỳ vọng có dữ liệu local. Trên RECEIVER, thử:

```promql
up{job="source-self"}
```

Kỳ vọng **không có series source-self**, vì rule `write_relabel_configs` đã loại metric `up` trên đường chuyển remote. RECEIVER vẫn có thể có `up{job="receiver-self"}` từ self scrape của chính nó; đó là dữ liệu khác.

### Vì sao kiểm thử này quan trọng?

Nếu một operator chỉ nhìn SOURCE query có `up` rồi cho rằng `up` cũng có ở backend trung tâm, dashboard/alerts chạy tại remote có thể im lặng. `write_relabel_configs` cần được review theo **hợp đồng metrics của người dùng downstream**.

### Trường hợp đổi external label sau khi chạy

Nếu `replica: writer-a` đổi thành `replica: writer-b`, receiver có thể ghi **một series mới** vì bộ labels đã khác. Dữ liệu lịch sử của writer-a vẫn tồn tại đến retention; các selectors cứng `replica="writer-a"` không thấy samples mới. Khi đổi label contract, cần plan migration, HA dedup và dashboards theo dõi phù hợp.

## 26. Thí nghiệm 3: nhận biết remote read không lưu về TSDB local

READER có `scrape_configs` chỉ chứa:

```yaml
- job_name: reader-self
  static_configs:
    - targets: ["reader:9090"]
```

và không có `remote_write` hay job `demo-exporter`. Vì vậy:

1. Dữ liệu `demo_remote_*` ở READER có nguồn từ `remote_read`.
2. Querying Prometheus đọc raw series từ RECEIVER rồi tính PromQL.
3. Dữ liệu đó **không được thêm vào local blocks của READER** chỉ vì từng được query.

### Một phép thử lỗi có kiểm soát

Chỉ trên **lab riêng**, không trên production:

```bash
docker compose stop receiver
```

Sau đó thử trên READER:

```bash
curl -sS -iG \
  --data-urlencode 'query=demo_remote_queue_depth{cluster="course-lab"}' \
  'http://127.0.0.1:9092/api/v1/query'
```

Tùy Prometheus/remote-read error handling và thời điểm request, query có thể **trả lỗi** (HTTP/JSON error) hoặc không cung cấp dữ liệu remote; không coi mẫu remote đã nằm trong local reader. Nếu READER tự có data demo từ một nguồn ingestion khác (không phải lab này), kết quả có thể khác.

Khôi phục receiver:

```bash
docker compose start receiver
```

Khi receiver ready và backlog remote write phục hồi, query reader có thể lại thấy data. **Lưu ý source vẫn tiếp tục scrape và queue remote-write khi receiver down**, nên thí nghiệm này đồng thời tạo một sự cố tạm thời cho đường remote write; cần quan sát cả hai phía.

## 27. Thí nghiệm 4: khi receiver lỗi, SOURCE local vẫn có dữ liệu

Vẫn trong lab, sau khi dừng receiver, trên SOURCE query:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_remote_requests_total{job="demo-exporter"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Nếu exporter còn UP và local TSDB khỏe, SOURCE **tiếp tục nhận samples local** dù không gửi được remote ngay. Đồng thời kiểm tra trên SOURCE:

```promql
prometheus_remote_storage_samples_pending
```

```promql
increase(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
increase(prometheus_remote_storage_samples_failed_total[5m])
```

**Giải thích:** pending tăng là dấu hiệu backlog; retried có thể tăng vì lỗi transient; `failed_total` theo các Prometheus versions thường đếm **send failures non-recoverable**, không nên đồng nhất với mọi lần retry. Các metric labels có thể chứa `remote_name`, `url` hoặc tên config tùy phiên bản; xem raw series trước khi aggregate.

### Khi receiver phục hồi

```bash
docker compose start receiver
```

Theo dõi pending samples giảm và receiver nhận lại samples. **Không cam kết mọi samples sẽ phục hồi** sau bất kỳ outage dài nào: điều này phụ thuộc queue/WAL retention, backoff, throughput sau phục hồi và receiver capacity.

### So sánh ba kết quả có ý nghĩa

| Nơi quan sát | Khi receiver down | Khi receiver phục hồi |
| --- | --- | --- |
| SOURCE local | Tiếp tục có demo samples nếu scrape khỏe | Vẫn có |
| SOURCE remote-write queue | Có thể pending/retry, backlog tăng | Có thể drain |
| RECEIVER TSDB | Không nhận samples mới trong outage | Bắt đầu nhận batches khi source gửi lại |
| READER remote_read | Query có thể lỗi/không lấy được demo data | Query có thể thấy data khi receiver sẵn sàng |

**Không có tình huống nào trong bảng tự biến reader thành một nơi lưu demo samples local.**

### Quan sát HTTP status thay vì chỉ HTTP 200

Khi debug remote read, dùng `curl -i` để xem headers/status nếu query lỗi. Với remote write, lệnh curl JSON thô tới `/api/v1/write` **không phải** một bài test hợp lệ của protocol. Nên xem source remote-write metrics và receiver logs/status, hoặc sử dụng client thật/protocol compliance test khi cần.

## 28. Monitoring đường remote write: backlog, throughput và failures

Remote write cần **self-monitoring metrics**, không chỉ `up` của Prometheus source hoặc tình trạng `/api/v1/query` cục bộ.

Các metric names phổ biến của Prometheus remote-write client (kiểm tra thực tế theo version):

```promql
prometheus_remote_storage_samples_pending
```

```promql
rate(prometheus_remote_storage_samples_in_total[5m])
```

```promql
rate(prometheus_remote_storage_succeeded_samples_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_failed_total[5m])
```

### Đọc theo ý nghĩa, không chỉ tên

| Metric/nhóm metric | Câu hỏi | Cảnh giác |
| --- | --- | --- |
| `samples_pending` | Có bao nhiêu samples chờ remote write? | Pending thấp không tự chứng minh receiver có đủ historical data |
| `samples_in_total` | Dữ liệu đi vào queue bao nhiêu? | Có thể đã bị `write_relabel_configs` lọc |
| `succeeded_samples_total` | Samples nào đã được tính là gửi thành công? | Không phải mọi backend cùng durability semantics |
| `samples_retried_total` | Bao nhiêu samples phải thử lại? | Retry không mặc định là mất dữ liệu |
| `samples_failed_total` | Bao nhiêu samples thất bại non-recoverable? | Một số failures/rejections có thể xuất hiện tại receiver hoặc layer khác |
| Queue shards/desired shards | Concurrency có bị đẩy tới limit không? | Tăng shards không bảo đảm receiver chịu nổi |
| Send duration/batch metrics | Chậm ở network hay receiver? | Phụ thuộc labels/version |
| Highest sent timestamp | Dữ liệu gửi tới remote tiến sát wall clock tới đâu? | Cần phân biệt clock/time skew và source silent |

### Cách đo độ trễ gửi

Trong các Prometheus versions có metric `prometheus_remote_storage_highest_timestamp_in_seconds`, có thể dùng:

```promql
time() - prometheus_remote_storage_highest_timestamp_in_seconds
```

Biểu thức cho biết khoảng cách giữa **wall clock của PromQL engine** và mốc timestamp cao nhất remote-write client ghi nhận đã gửi, theo semantics metric/version. Nó **không phải bằng chứng chắc chắn backend đã durable/replicated**, và không có giá trị tốt nếu upstream metric im lặng hợp lệ hoặc clock lệch.

Nếu metric không có ở version đang dùng, đừng suy giá trị bằng 0; đọc raw `/metrics` và chỉ số thay thế trong bản phát hành tương ứng.

### Đo throughput từ receiver để đối chiếu

Trên RECEIVER, có thể query metric `demo_remote_requests_total` hoặc các self-monitoring ingestion metrics để biết data thật sự đã đến. Không chỉ dùng `samples_succeeded_total` tại SOURCE làm kiểm chứng duy nhất; một pipeline bền vững cần **đối chiếu** giữa gửi và nhận theo phạm vi labels/time.

### Một biểu đồ nhận diện vấn đề queue

```text
Remote endpoint healthy:
pending       __    __
sent/s        /──────────────
failed/s      0

Remote endpoint slow/down:
pending       / / / / / increasing
sent/s        ──┐___
retried/s     ___/^^^^^

Recovery:
pending       \\____
sent/s        /^^^^^ then settles
```

Đây là hình vẽ khái niệm, không phải đường biểu diễn thực của metric. Queue có thể co giãn shards và tạo dạng dao động khác. Muốn kết luận “đã hồi phục”, kiểm tra **pending về mức bình thường, highest sent timestamp tiến lên và receiver query thật sự thấy samples**.

## 29. Tuning remote-write queue một cách có cơ sở

Các tham số tuning quen thuộc:

```yaml
remote_write:
  - name: receiver-lab
    url: https://metrics.example.invalid/api/v1/write
    queue_config:
      capacity: 10000
      max_shards: 8
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
```

**Các giá trị trên là minh họa để đọc cấu hình**, không phải khuyến nghị bắt buộc. Đối chiếu schema/promtool của phiên bản đang chạy và đo thực tế trước rollout.

### `capacity`

Tăng `capacity` tạo thêm chỗ đệm **mỗi shard**; có thể giúp chống burst nhưng tăng RAM và làm reshard/recover tốn thời gian. Không tăng lên hàng triệu chỉ để che một receiver chronically slow.

### `max_shards`

Tăng có thể giúp gửi nhiều batches đồng thời, nhưng:

- Receiver có thể bị quá tải bởi concurrency.
- Network/proxy có thể rate-limit.
- Memory tăng do mỗi shard có queue/buffers.
- Một số backends/tenants có throughput caps; tăng shards không thắng quota.

### `max_samples_per_send`

Batch lớn có thể giảm số HTTP requests nhưng cũng tăng request body size, latency và memory. Nếu proxy có giới hạn body, batch quá lớn gây HTTP 413 hoặc timeout. Cần xem histogram send durations và lỗi receiver.

### `batch_send_deadline`

Với ít samples, chờ deadline giúp gom batch. Deadline ngắn tăng tần suất requests; dài tăng latency. Tối ưu theo yêu cầu freshness của dashboard và chi phí network.

### Backoff/retry

Backoff giúp tránh thác lũ requests khi receiver thất bại. Nhưng queue không có bộ nhớ vô hạn, nên một outage kéo dài cần **sự cố được cảnh báo và xử lý**, không phải cứ tăng backoff và hy vọng không mất dữ liệu.

### Cảnh giác với retry mọi HTTP 4xx

Một lỗi 400 vì sample out-of-order/duplicate hoặc 401 do token sai là lỗi **không tự hết** chỉ bằng retry. Một số mã khác như 429 có chính sách retry nếu cấu hình và receiver phù hợp. Client protocol/backend version quyết định behavior; không suy ngược từ một con số HTTP.

## 30. Tính nhất quán thời gian, retention và backfill

### Dòng thời gian mẫu

Giả sử:

```text
09:00 - source scrape sample A
09:00 - local query thấy A
09:01 - remote queue gửi A
09:01 - receiver ingest A
09:01 - reader remote_read query thấy A
```

Thứ tự trên chỉ là một **kịch bản thuận lợi**. Khi receiver down:

```text
09:00 - local có A
09:01 - remote write retry, receiver chưa có A
09:30 - remote receiver trở lại
09:30+ - backlog drain nếu samples còn trong WAL/recovery window
```

Remote-query mới nhất có thể **chậm sau local** do pipeline. Hãy thiết kế SLO cho **data freshness**, không chỉ cho API availability.

### Khi retention local xóa blocks

Nếu source giữ dữ liệu local 2 ngày và receiver giữ 180 ngày, sample 10 ngày trước không còn ở source local nhưng có thể còn ở remote. Tuy nhiên, **sau outage dài hoặc config filter sai**, receiver có thể thiếu những samples đó và source đã hết retention. Remote write không tự copy lại blocks cũ để sửa khoảng trống.

### Remote read không tự backfill

Một reader query 10 ngày trước qua remote read thấy samples. Việc query **không tạo local TSDB blocks** với 10 ngày đó. Khi remote endpoint down, reader không tự lấy bản đã query hôm qua làm dữ liệu bền vững để phục vụ tiếp hôm nay.

### Recording rules và historical reports

Recording rule chạy trên source có thể tạo derived series local, và **remote_write** sẽ gửi chúng nếu filter cho phép. Nếu chỉ gửi raw metrics, reader có thể tính PromQL trực tiếp khi query; nếu gửi recorded metrics, receiver có thêm precomputed series theo từng evaluation timestamp.

Một remote-write receiver nhận lại samples muộn hoặc replay không làm **recording rules ở source/reader tự đánh giá lại các timestamp lịch sử**. Cần plan backfill riêng nếu báo cáo SLO yêu cầu dữ liệu quá khứ được tái tính.

### Chọn retention theo nhu cầu

| Nơi giữ dữ liệu | Mục tiêu | Điểm cần xác minh |
| --- | --- | --- |
| Local source TSDB | Debug nhanh, local alerts, query recent | Disk, retention, data loss khi node hỏng |
| Remote receiver | Lưu lâu, tập trung nhiều clusters | Durability, replication, long-term cost |
| Querying reader TSDB | Chỉ self-scrape/metrics riêng, nếu lab này | Không tự lưu những samples đọc từ remote |
| Object storage blocks (tùy backend) | Block shipping/archival và retention dài | Không phải remote-write queue mặc định |

## 31. HA, duplicate series và labels across clusters

### Hai nguồn cùng scrape một target

```text
Prometheus A → remote_write → backend
Prometheus B → remote_write → backend
```

Nếu A/B cùng scrape exporter thì time series có thể giống nhau về mặt business, nhưng timestamps không hoàn toàn bằng nhau do lịch scrape. Receiver thường cần **HA dedup logic** nếu muốn một logical timeseries; không nên tự xóa nhãn `replica` và mong việc ghi xen kẽ vào cùng labelset hoạt động đúng.

### Labelset bảo toàn identity

Một hợp đồng hợp lý có:

```text
cluster
environment
namespace
job
instance
service
replica (tùy topology HA/dedup)
```

Không phải mọi label trên đều cần trong mọi metric. Quan trọng là **mỗi nguồn độc lập có danh tính không xung đột**, và backend dedup hiểu nhãn nào chỉ biểu thị replica.

### Những lỗi thường thấy

- **Không có `cluster`**: hai clusters gửi cùng `job/instance` trùng labelset.
- **Có `replica` nhưng không dedup**: query tổng throughput có thể đếm đôi.
- **Xóa `instance` qua write relabel**: mất thông tin nguồn và có nguy cơ collision.
- **Đổi `team`/`cluster` giữa hai versions**: lịch sử bị chia thành các series identities khác nhau.
- **Ghi metric chưa chuẩn hóa units**: cùng metric name có dữ liệu ms và seconds ở hai clusters, tổng hợp sai.
- **Thêm raw URL/user ID**: cardinality và network cost remote write tăng mạnh.

### Không dùng remote write như protocol đồng bộ HA

Remote write không phải một distributed consensus/leader election protocol. Receiver nhận samples, nhưng việc chọn replica healthy, dedup, HA failover và query fan-out là trách nhiệm của **backend/architecture**. Nếu storage không hỗ trợ, cần cấu hình tránh double ingestion hoặc điều chỉnh query có bằng chứng.

## 32. Khi nào chọn Agent mode thay vì server + remote write?

Với một số triển khai edge, bạn chỉ cần scrape và chuyển metrics đến trung tâm, không cần local PromQL/rules hoặc retention dài. Prometheus **Agent mode** là một kiến trúc được thiết kế cho workflow này, với lưu trữ/đường ghi và khả năng truy vấn khác server mode.

| Tiêu chí | Server mode có remote write | Agent mode |
| --- | --- | --- |
| Local PromQL query | Có trong server mode | Không có cùng query engine/TSDB server đầy đủ |
| Recording/alerting rules | Có thể đánh giá local | Không cùng chức năng rule engine server |
| Local retention blocks | Có TSDB local | Hạn chế theo agent storage/WAL model |
| Gửi metrics ra backend | Có | Có; trọng tâm của Agent |
| Phụ thuộc backend khi xem dữ liệu | Có thể xem local khi backend lỗi | Thường phụ thuộc query tại backend |
| Vận hành | Hữu ích khi cần local alerts/debug | Hữu ích khi muốn scrape/forward đơn giản |

**Không thay server bằng Agent chỉ để tiết kiệm disk** nếu bạn đang dùng local recording rules, alerting rules hoặc Grafana query local. Cần kiểm tra chức năng cụ thể, flags, WAL behavior, scaling và failure mode theo phiên bản Prometheus trước khi migrate.

## 33. Runbook: remote write không tới, remote read không có dữ liệu

| Triệu chứng | Khả năng cao | Cách kiểm tra |
| --- | --- | --- |
| SOURCE có data, RECEIVER không có | Queue chưa gửi, endpoint sai, receiver chưa bật | Source remote-write metrics/logs, receiver flag |
| `404` khi remote_write | Dùng sai path hoặc receiver flag chưa bật | `/api/v1/write` và `--web.enable-remote-write-receiver` |
| `401/403` | Token, mTLS, RBAC hoặc tenant mismatch | Gateway auth/access logs (che credentials) |
| TLS certificate error | CA/trust store/SNI/hostname sai | Certificate chain, server name, secret mounts |
| `400` from receiver | Payload/protocol, duplicate/out-of-order, invalid labels | Receiver logs và HTTP error category |
| `415` | Protobuf content type/version không hỗ trợ | Sender `protobuf_message` và receiver capabilities |
| `429` | Receiver quota/rate limit | Ingest limits, tenant quota, retry policy |
| `5xx`, network timeout | Receiver quá tải, DNS, network, proxy | Connectivity, receiver health, pending/retries |
| Pending samples tăng | Receiver chậm/down hoặc send rate quá thấp | Queue shards, send latency, resource saturation |
| Pending giảm nhưng receiver thiếu lịch sử | Dữ liệu cũ đã hết WAL recovery, bị filter, gửi lỗi | So timestamps, reject counters, receiver query |
| SOURCE có `up`, RECEIVER không có `up` | `write_relabel_configs` đã lọc | Kiểm tra source write relabel |
| RECEIVER có metric, READER rỗng | `read_recent:false`, required matchers, remote-read lỗi | Reader config/query time/logs |
| READER query báo lỗi network | Không kết nối được receiver hoặc URL sai | `receiver:9090/api/v1/read` và reader logs |
| READER báo no data khi query recent | `read_recent` chưa phù hợp | Bật có chủ đích trong reader lab |
| READER có data nhưng local TSDB không | Remote read chỉ phục vụ query | Đúng thiết kế, không phải bug |
| Data source Grafana chỉ thấy recent | Grafana còn trỏ source local | Kiểm tra data source/backend query path |
| Tổng throughput bị nhân đôi | Hai HA replicas gửi dữ liệu, thiếu dedup | External labels, backend HA config |
| Series trùng giữa hai clusters | Thiếu `cluster` / identity labels | Review source/external/write labels |
| Receiver query chậm trên range dài | Storage/query scale hoặc remote read chuyển raw samples quá nhiều | Giảm selector breadth, dùng distributed query engine |
| Remote read trả kết quả lạ ở khoảng overlap | Local/remote labelsets và timestamp chồng lấp | So raw series từng nơi, scope query |
| Rules ở source không thấy dữ liệu remote-only | Source chưa có remote_read hoặc rule query chỉ local | Xem query topology và rules locations |
| Receiver có Counter nhưng p95/alerts khác | Sample lag, reset, recording rule lịch đánh giá riêng | So raw time ranges và evaluation timestamps |
| Remote read client lỗi sau khi đổi backend | Protocol/chunk/headers/version mismatch | Receiver documentation, supported response types |

### Bước 1 — Xác định **đường lỗi**

Chia thành ba tình huống:

1. **Scrape/local ingest lỗi:** SOURCE không có demo metric.
2. **Remote write lỗi:** SOURCE có metric nhưng RECEIVER không có hoặc rất trễ.
3. **Remote read lỗi:** RECEIVER có metric nhưng READER không lấy được.

Đừng thay cả ba cấu hình cùng lúc. Mỗi lỗi cần **định vị nguyên nhân đầu tiên** trong chuỗi dữ liệu.

### Bước 2 — Kiểm tra local scrape của SOURCE

```promql
up{job="demo-exporter"}
```

```promql
demo_remote_requests_total{job="demo-exporter"}
```

Nếu nguồn chưa phát metric, không có sample để remote write. Kiểm tra exporter port, `metrics_path`, labels, `metric_relabel_configs`, scrape errors và TSDB ingestion counters.

### Bước 3 — Kiểm tra remote write queue

```promql
prometheus_remote_storage_samples_pending
```

```promql
increase(prometheus_remote_storage_samples_failed_total[10m])
```

```promql
increase(prometheus_remote_storage_samples_retried_total[10m])
```

Nếu metric không tồn tại trên Prometheus version này, đọc self-metrics thực trước khi dùng query thay thế. Khi viết alerts, cần phân biệt **metric missing** và counter có giá trị bằng 0.

### Bước 4 — Đọc logs có kiểm soát

Trong lab:

```bash
docker compose logs --tail=80 source
docker compose logs --tail=80 receiver
docker compose logs --tail=80 reader
```

Xác định HTTP status, DNS/timeout, TLS, partial write, rejected samples và các flags/config đang chạy. **Không dán logs chứa bearer tokens, tenant IDs hay nhãn nhạy cảm lên hệ thống công khai**.

### Bước 5 — So thực sự dữ liệu receiver và source

```promql
# Trên SOURCE
demo_remote_queue_depth{job="demo-exporter"}
```

```promql
# Trên RECEIVER
demo_remote_queue_depth{cluster="course-lab"}
```

Nếu RECEIVER rỗng, kiểm tra `write_relabel_configs`, receiver flag và queue. Nếu RECEIVER có dữ liệu nhưng không có nhãn cần tìm, kiểm tra external labels và label conflicts.

### Bước 6 — Kiểm tra remote read độc lập

```promql
# Trên READER
demo_remote_queue_depth{cluster="course-lab"}
```

Kiểm tra remote read endpoint, `read_recent`, `required_matchers`, query time range và TLS/auth. Nếu query READER lỗi, không gọi nó là “TSDB local bị mất data” khi local reader vốn không ingest demo metrics.

### Bước 7 — Điều tra dữ liệu thiếu lịch sử

So timestamps từ source và receiver, thời điểm queue ngừng gửi, WAL recovery/truncation và retention source/receiver. Remote-write backlog kéo dài có thể vượt khả năng khôi phục, và remote read **không** tự khôi phục những samples chưa từng đến receiver.

### Bước 8 — Kiểm soát hiệu năng

Nếu queue chậm, kiểm tra receiver capacity, CPU/RAM/network, send latency, shards và batch size. Nếu remote read chậm, xem raw series volume/regex, time range, query timeout, backend index và xem có cần query engine phân tán.

### Bước 9 — Xử lý HA/labels

So `cluster`/`replica`/`instance` trên SOURCE, RECEIVER và READER. Nếu HA duplicate, phải có dedup policy; không drop nhãn tùy tiện để “cho mất cảnh báo”, vì có thể làm xung đột time series và sai dữ liệu.

### Bước 10 — Lưu bằng chứng và kiểm tra hồi phục

Sau khi sửa, xác minh **SOURCE raw**, **receiver raw**, **reader query**, pending backlog và dashboard/alerts cùng khoảng thời gian. Lưu regression test cho cấu hình remote endpoint, labels và các loại lỗi đã xảy ra.

## 34. Bài tập thực hành có đáp án

### Bài 1 — Chiều dữ liệu

`remote_write` gửi hay nhận samples?

**Đáp án:** Prometheus source **gửi** time series samples tới receiver đã cấu hình. Giao diện này không làm receiver tự đồng bộ ngược về TSDB của source.

### Bài 2 — Remote read làm gì?

`remote_read` có sao chép mọi series về local TSDB để query offline về sau không?

**Đáp án:** **không**. Nó lấy raw series/chunks cho query execution; dữ liệu đó không mặc định được ingest thành local blocks/WAL chỉ vì đã đọc một lần.

### Bài 3 — Có cần bật đồng thời hai cấu hình?

Đã bật `remote_write`, Prometheus có tự truy vấn được remote storage không?

**Đáp án:** không. `remote_read` là cấu hình **độc lập**; ngoài ra Grafana có thể dùng Query API của backend từ xa trực tiếp, nếu backend hỗ trợ.

### Bài 4 — Local TSDB có còn không?

Một Prometheus server mode bật remote write và vẫn scrape application. Metrics local có biến mất ngay sau khi gửi thành công không?

**Đáp án:** **không**. TSDB head/WAL/blocks và retention local vẫn hoạt động. Remote write không tự xóa sample sau khi receiver nhận.

### Bài 5 — Remote write có bảo đảm 180 ngày dữ liệu không?

Source đặt remote_write tới backend nhưng không biết cấu hình backend retention. Có thể kết luận data giữ 180 ngày không?

**Đáp án:** không. Retention và durability của receiver **độc lập**; phải xác minh storage backend, replication, quotas và chính sách retention.

### Bài 6 — WAL và queue

Remote write lấy dữ liệu từ thành phần nào của Prometheus source?

**Đáp án:** đọc từ **WAL** qua tailer rồi đẩy batches vào queue/shards để gửi tới remote endpoint. Không phải cứ nhìn local TSDB blocks là có một lệnh gửi tất cả blocks lịch sử.

### Bài 7 — Source có data, receiver rỗng

Trong lab, SOURCE query `demo_remote_queue_depth` được value 7 nhưng RECEIVER rỗng. Điều tra thứ tự nào?

**Đáp án:** xem source remote-write queue/logs, `write_relabel_configs`, URL `receiver:9090/api/v1/write`, flag receiver, receiver logs và time lag; không bắt đầu bằng sửa `remote_read` của reader.

### Bài 8 — Source local còn `up`, receiver không

Vì sao receiver lab không có `up{job="source-self"}` dù SOURCE có?

**Đáp án:** `write_relabel_configs` chỉ `keep` những metrics `demo_remote_*`; `up` vẫn nằm trong SOURCE local TSDB nhưng không được gửi tới receiver.

### Bài 9 — Nhãn external

SOURCE có external label `cluster=course-lab` nhưng local `demo_remote_requests_total` không có nhãn đó. RECEIVER có. Đây có phải bug?

**Đáp án:** không nhất thiết. `external_labels` được áp dụng vào các đường tích hợp như remote write; local metric scrape không tự được gắn nhãn theo cùng cách.

### Bài 10 — Docker hostname

Tại sao source container phải gọi `http://receiver:9090/api/v1/write` thay vì `http://127.0.0.1:9091/api/v1/write`?

**Đáp án:** `127.0.0.1` trong container là chính container đó. `receiver:9090` là DNS tên service trong Compose network; port `9091` là port host publish, không phải port nội bộ receiver.

### Bài 11 — Remote-write receiver flag

SOURCE nhận HTTP 404 khi gửi `/api/v1/write` tới Prometheus receiver. Cấu hình nào cần xem?

**Đáp án:** xác minh receiver thật sự hỗ trợ remote write và đã bật `--web.enable-remote-write-receiver`, đúng URL/path và proxy routes. Không thay bằng `--web.enable-admin-api`.

### Bài 12 — `read_recent`

Một READER không scrape application, chỉ remote_read tới RECEIVER. Query current samples rỗng khi `read_recent:false`. Tại sao lab đặt `true`?

**Đáp án:** `read_recent:true` cho phép hỏi remote cho khoảng thời gian gần hiện tại, nơi Prometheus có thể mặc định kỳ vọng local đầy đủ khi `false`.

### Bài 13 — `required_matchers`

Reader có `required_matchers: {cluster: prod-eu}`. Một query chỉ có `service="checkout"` liệu có gửi remote read tới endpoint đó không?

**Đáp án:** **không** theo policy required equality matchers; thiếu `cluster="prod-eu"` nên reader có thể không dùng nguồn remote đó. Không kết luận backend mất data chỉ từ vector rỗng.

### Bài 14 — Remote read có chạy PromQL ở backend không?

Với Prometheus remote-read truyền thống, biểu thức `sum(rate(Counter[5m]))` được đánh giá tại đâu?

**Đáp án:** Prometheus **đang truy vấn** tải raw series/chunks từ remote rồi đánh giá `rate`/`sum`. Đây là nguyên nhân remote read có giới hạn scaling cho queries rộng.

### Bài 15 — Vì sao không bật `read_recent:true` mọi nơi?

Một server có cả local và remote chứa cùng series. Rủi ro?

**Đáp án:** tăng tải raw-data transfer, query latency và xử lý **overlap/duplicate series**. Cần chiến lược query topology/label contract, không coi remote read là cache trong suốt.

### Bài 16 — Dừng receiver

Receiver lab bị dừng. SOURCE còn scrape exporter UP. SOURCE local có ngừng nhận metrics ngay không?

**Đáp án:** **không** nếu local TSDB/scrape vẫn khỏe. Remote-write queue có thể backlog/retry độc lập với local read path.

### Bài 17 — Khi receiver bị dừng lâu

Có bảo đảm mọi samples trong backlog sẽ được gửi lại sau vài ngày downtime không?

**Đáp án:** **không**. WAL retention/truncation, queue memory, max throughput và failure policy giới hạn khả năng phục hồi. Cần giám sát lag và kiểm tra data gaps ở receiver.

### Bài 18 — Counter pending

`prometheus_remote_storage_samples_pending` tăng liên tục nói lên điều gì?

**Đáp án:** số samples chờ chuyển remote tăng. Có thể do receiver/network chậm, shard saturation hoặc lỗi gửi; cần xem retries/failures/send durations/receiver health.

### Bài 19 — Retry so với failed

`samples_retried_total` tăng có chứng minh remote đã mất data không?

**Đáp án:** **không**. Retry là nỗ lực gửi lại, có thể thành công sau đó. Non-recoverable failures và kiểm tra receiver samples/timestamps mới liên quan data loss.

### Bài 20 — HA double count

Hai Prometheus replicas scrape cùng một application rồi remote-write với labels `replica=a`/`b`. Dùng `sum(rate(requests_total[5m]))` trên backend không có dedup có thể sai thế nào?

**Đáp án:** có thể **đếm đôi throughput** do hai series replicas. Cần dedup policy/backend hỗ trợ hoặc query/grouping phù hợp; remote write không tự dedup.

### Bài 21 — Dữ liệu lịch sử trước khi bật remote write

SOURCE có TSDB blocks từ sáu tháng trước. Hôm nay thêm remote_write. Receiver có tự nhận toàn bộ sáu tháng không?

**Đáp án:** **không**. Remote write chủ yếu tail WAL và không phải công cụ tự import toàn bộ TSDB blocks quá khứ. Backfill/migration cần quy trình riêng.

### Bài 22 — Payload JSON

Có thể POST `{"metric":"requests_total","value":1}` tới `/api/v1/write` rồi xem đó là remote-write request hợp lệ?

**Đáp án:** **không**. Remote write dùng binary protobuf, encoding/headers và message schema tương ứng; HTTP JSON thông thường không phải wire format của protocol.

### Bài 23 — Agent mode

Đội chỉ muốn scrape ở edge rồi gửi metrics lên central, không cần local recording/alerting/query. Kiến trúc nào đáng cân nhắc?

**Đáp án:** **Prometheus Agent mode** có thể phù hợp, nhưng phải xem giới hạn query/rule/storage và đường gửi của phiên bản. Không thay server mode khi còn phụ thuộc local PromQL/alerts.

### Bài 24 — Test lab thế nào là thành công?

SOURCE thấy Gauge 7, RECEIVER thấy Gauge 7 có `cluster="course-lab"`, READER query Gauge 7 dù không scrape exporter. Có thể kết luận gì?

**Đáp án:** đã chứng minh **local scrape → remote_write → receiver TSDB → remote_read → PromQL query** hoạt động trong lab. Chưa chứng minh production durability, HA, security, retention dài hạn hoặc tải hàng triệu series.

## 35. Checklist thiết kế và triển khai remote storage

### A. Kiến trúc và trách nhiệm dữ liệu

- [ ] Đã xác định **Prometheus nào scrape**, Prometheus/backend nào **nhận remote write**, nơi nào **chạy PromQL**.
- [ ] Biết `remote_write` là đường **ghi ra ngoài** từ WAL/queues, không phải migration toàn bộ TSDB blocks.
- [ ] Biết `remote_read` là đường **đọc raw data từ xa** cho query engine, không import samples vào local head.
- [ ] Không giả định bật remote write tự bật remote read hoặc ngược lại.
- [ ] Có contract retention riêng cho local source, backend và query reader.
- [ ] Có SLO về data delivery lag và historical completeness, không chỉ kiểm tra receiver UP.
- [ ] Đã chọn giữa **Grafana query API backend trực tiếp** và Prometheus `remote_read` có căn cứ về chi phí/khả năng tương thích.
- [ ] Với nhiều clusters, đã kiểm tra labels `cluster`, `replica` và HA dedup semantics.
- [ ] Không dùng remote write như distributed consensus, backup bit-for-bit hoặc bản sao quy tắc/Alertmanager state.

### B. Cấu hình source và queue

- [ ] `remote_write` đặt ở **top-level** trong `prometheus.yml`, URL đúng remote-write receiver path.
- [ ] Không nhầm `/api/v1/write` với `/api/v1/query`, `/api/v1/read` hoặc `/metrics`.
- [ ] `write_relabel_configs` được review theo từng metric cần gửi; biết local TSDB vẫn giữ samples bị lọc khỏi remote.
- [ ] `external_labels` có danh tính cluster/replica đúng và không ghi đè dữ liệu của môi trường khác.
- [ ] Đã chạy `promtool check config` trên đúng Prometheus version.
- [ ] Kiểm tra effective config và endpoints thực sự được truy cập bằng network policy.
- [ ] `capacity`, `max_shards`, `max_samples_per_send`, `batch_send_deadline` có lý do tuning/baseline.
- [ ] Queue memory và series cache nằm trong RAM budget, không tăng shard/batch vô hạn.
- [ ] Có alerts cho pending backlog, retry/failure rate và send-lag phù hợp version.
- [ ] Có kế hoạch khi receiver outage kéo dài vượt giới hạn WAL/recovery.
- [ ] Biết remote_write không đảm bảo tự backfill những blocks lịch sử trước khi cấu hình.

### C. Receiver, remote read và query correctness

- [ ] Receiver thực hỗ trợ remote-write protocol/Protobuf version đã chọn.
- [ ] Nếu receiver là Prometheus lab, đã bật `--web.enable-remote-write-receiver` theo đúng giới hạn môi trường.
- [ ] `remote_read` chỉ được cấu hình khi backend hỗ trợ remote-read endpoint.
- [ ] `read_recent` được chọn có chủ đích; lab reader không scrape application nên dùng `true`.
- [ ] Khi có `required_matchers`, dashboard/query có các equality matchers cần thiết.
- [ ] Không suy rằng query remote-read là backend chạy toàn bộ PromQL; đã đo volume raw series và RAM query frontend.
- [ ] Đã kiểm tra local/remote data overlap, labels khác nhau và nguy cơ double counting.
- [ ] Đã thử remote-read timeout/network failure và hiểu tác động lên query API/Grafana.
- [ ] Đã kiểm tra Counter `rate`, recording/alerting rules và data lag khi dữ liệu remote tới muộn.
- [ ] Nếu cần long-range/distributed query, đã đánh giá query engine/backend phù hợp thay vì đẩy raw series quá lớn về một Prometheus.

### D. An toàn và dữ liệu

- [ ] Bảo vệ receiver bằng TLS/auth/tenant isolation, giới hạn ingest rate/cardinality và quyền query.
- [ ] Không hard-code tokens vào YAML/Markdown/command history hoặc log verbose.
- [ ] Không tắt TLS verification để bỏ qua lỗi certificate.
- [ ] Đã loại PII, user IDs, raw URL/query strings hoặc trace IDs khỏi metric labels có cardinality lớn.
- [ ] Có cơ chế dedup, replication và backup/restore thực sự nếu yêu cầu DR/HA.
- [ ] Không mở remote-write receiver không xác thực ra Internet.
- [ ] Không thử stop/delete/restart TSDB production chỉ để kiểm tra lab.

### E. Kiểm thử lab và vận hành

- [ ] SOURCE/RECEIVER/READER có config và **TSDB volumes riêng**.
- [ ] SOURCE scrape `demo-exporter` UP và query được hai Counters + một Gauge.
- [ ] RECEIVER **không** tự scrape exporter, chỉ nhận demo metrics sau remote write.
- [ ] READER **không** scrape exporter, chỉ thấy demo metrics nhờ `remote_read`.
- [ ] Source local metric có thể thiếu external labels trong khi receiver/reader có `cluster="course-lab"`.
- [ ] `write_relabel_configs` giữ demo metrics nhưng không chuyển `up{job="source-self"}`.
- [ ] Đã đo send lag và khớp labels/timestamps giữa source, receiver và reader.
- [ ] Khi receiver dừng trong lab, source vẫn scrape local và remote-write queue có dấu hiệu backlog/retry.
- [ ] Khi receiver phục hồi, đã kiểm tra backlog drain **và** data thực đến receiver.
- [ ] Khi đọc remote bị lỗi, không diễn giải dữ liệu rỗng là “không có metric tại source”.
- [ ] Có runbook và regression tests cho endpoint, auth, filter, HA labels, retention và receiver outage.

## 36. Kết thúc lab, nguồn tham khảo và kết luận

### Dừng containers an toàn

Trong thư mục `prometheus-remote-storage-lab`:

```bash
docker compose down
```

Lệnh trên dừng/xóa containers/network nhưng **không xóa named volumes mặc định**. Nếu sau này chạy lại cùng volumes, receiver có thể đã chứa metric samples cũ, còn Python exporter khởi tạo Counter từ 0. Prometheus sẽ xử lý resets và retention theo semantics của nó; lab mới không còn hoàn toàn sạch. Để tái lập từ đầu, dùng **Compose project/volumes mới** và tránh xung đột host ports, hoặc cleanup *chỉ những lab volumes đã kiểm tra ownership*. **Không dùng `docker compose down --volumes` trên production hoặc project không chắc nguồn gốc dữ liệu.**

### Câu trả lời trong một bảng

| Câu hỏi | Kết luận |
| --- | --- |
| `remote_write` làm gì? | Gửi samples từ WAL/queue tới receiver ngoài |
| `remote_read` làm gì? | Lấy samples/chunks từ remote để PromQL engine sử dụng |
| Bật write có tự bật read? | **Không** |
| Có xóa local TSDB sau write? | **Không** |
| Query remote read có nhập data local? | **Không** |
| Write có tự gửi blocks cũ không? | **Không có full historical backfill mặc định** |
| Remote endpoint down có dừng scrape ngay? | Không nếu local scrape/TSDB khỏe, nhưng queue có thể backlog |
| WAL có buffer mãi mãi? | **Không**; outage kéo dài có rủi ro mất unsent samples |
| External labels hiển thị trong local query? | Không tự có trên raw local series chỉ vì cấu hình external labels |
| HA remote write tự dedup? | **Không**; backend/contract quyết định |
| `read_recent:true` dùng khi nào? | Khi thật sự cần remote data cho các khoảng local được kỳ vọng đầy đủ |
| Remote read có chạy distributed PromQL không? | **Không theo mô hình chuẩn**; Prometheus xử lý PromQL trên raw data đã lấy |
| Receiver Prometheus cần gì? | Flag `--web.enable-remote-write-receiver` trong bài lab |
| Production long-term storage chọn gì? | Backend có retention, replication, query/dedup và security đáp ứng SLO |

### Tài liệu chính thức

- **Prometheus Storage — remote read/write overview, data paths và receiver endpoints:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Configuration — `remote_write`, `remote_read`, queue và HTTP auth/TLS:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Remote Write Tuning:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus Remote-Write 1.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec/
- **Prometheus Remote-Write 2.0 specification và compatibility notes:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **Prometheus native histograms:** https://prometheus.io/docs/specs/native_histograms/
- **Prometheus HTTP API `/api/v1/query` và `query_range`:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **PromQL querying basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus configuration flags/receiver enablement:** https://prometheus.io/docs/prometheus/latest/command-line/prometheus/

Tài liệu `latest` có thể nói về các phiên bản, Protobuf message types và metrics chưa được hỗ trợ trên server/backend hiện tại của bạn. Đặc biệt, Remote-Write 2.0 và những thay đổi về metadata/exemplars/native histograms cần được kiểm thử end-to-end trên **sender và receiver cụ thể**, không chỉ dựa vào việc file YAML vượt qua syntax validation.

**Kết luận:** `remote_write` và `remote_read` là hai hướng tích hợp bổ sung cho TSDB cục bộ, **không phải hai tên của cùng một chức năng**. Trong server mode, Prometheus vẫn scrape và lưu vào local head/WAL/blocks; `remote_write` lấy dữ liệu từ WAL, xếp hàng rồi gửi đến receiver, với độ trễ và nguy cơ backlog/mất mẫu khi outage kéo dài. `remote_read` cho phép Prometheus query tải raw samples/chunks từ một remote endpoint để chạy PromQL nhưng **không sao chép chúng thành TSDB local**. Muốn mở rộng observability qua nhiều clusters, cần thiết kế labels/external labels và dedup rõ, retention độc lập, monitoring queue/receiver và giới hạn query, đồng thời kiểm chứng bằng mẫu thực ở **SOURCE → RECEIVER → READER**. Hiểu đúng các ranh giới đó giúp Grafana, recording/alerting rules, TSDB và hệ lưu trữ dài hạn làm việc cùng nhau mà không nhầm dữ liệu đã scrape với dữ liệu đã gửi hoặc dữ liệu chỉ được đọc từ xa.
