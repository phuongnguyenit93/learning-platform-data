# Luồng đọc WAL, hàng đợi, shard và gửi lô đến hệ thống nhận

Một Prometheus Server scrape 80.000 samples/giây. Dữ liệu vẫn truy vấn được trong TSDB cục bộ, nhưng biểu đồ ở kho metrics tập trung chậm hơn dữ liệu thật 15 phút. Endpoint remote storage có lúc trả HTTP 429/503; số shard tăng dần và hàng đợi ngày càng đầy. Nên tăng `max_shards`, `capacity`, `max_samples_per_send`, hay giảm tải phía receiver? Nếu mạng đứt kéo dài, liệu WAL giữ mẫu mãi mãi để đồng bộ lại?

Để trả lời chính xác cần hiểu **đường dữ liệu remote write**: mỗi đích `remote_write` có một **queue manager** đọc các bản ghi trong **Write-Ahead Log (WAL)**, tái dựng nhãn của series, phân samples theo **shards**, tạo **batches** rồi gửi qua HTTP tới **receiver tương thích Remote-Write**. Khi một shard bị nghẽn, backpressure có thể chặn luồng đọc WAL của đích đó. Khi backlog lớn, các giới hạn về thời gian tồn tại của dữ liệu trong WAL đặt ra **rủi ro mất samples ở phía remote**, dù local TSDB vẫn có dữ liệu lịch sử.

Bài thuộc chương **Lưu trữ từ xa** trong module `OBSERVABILITY_METRICS_PROMETHEUS`, từ thu thập chuỗi thời gian qua scrape, discovery, relabeling đến PromQL, TSDB, Grafana, recording/alerting rules và quản trị hiệu năng/cardinality. Trọng tâm **không phải cách query từ remote storage** mà là **cơ chế đẩy dữ liệu ra ngoài theo thứ tự, hàng đợi, shard và batch**, cách xác minh tiến độ gửi, kiểm soát lỗi và tránh mất dữ liệu.

**Tóm tắt tư duy:** `scrape → local append/WAL → WAL watcher → per-destination queue manager → per-shard buffer → batch encode/compress → HTTP POST → remote receiver`. Hãy quan sát cả hai đầu của đường truyền: sender có thể báo gửi thành công nhưng backend chỉ xác nhận đã **nhận/accept**, chưa chắc đã làm dữ liệu truy vấn được ngay nếu có ingestion pipeline bất đồng bộ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ đúng đường đi từ **samples trong TSDB/WAL** tới một hoặc nhiều remote-write receivers.
2. Phân biệt **WAL vật lý**, **WAL watcher/reader**, **queue manager**, **shard**, **batch** và **receiver**.
3. Giải thích vì sao mỗi cấu hình `remote_write` có queue riêng và việc một đích chậm không tự có nghĩa đích khác chậm.
4. Hiểu cơ chế gán **cùng series vào shard thích hợp** để giữ thứ tự timestamps, trong khi nhiều series được gửi song song.
5. Cấu hình đúng `capacity`, `min_shards`, `max_shards`, `max_samples_per_send`, `batch_send_deadline`, `min_backoff`, `max_backoff` và `remote_timeout`.
6. Tính gần đúng throughput cần thiết, số batches/giây, số concurrent shards và buffer memory theo giả định.
7. Phân biệt **retryable HTTP 5xx/429**, lỗi **4xx không retry**, các trường hợp partial acceptance và remote-write protocol version 1/2.
8. Giải thích mối liên hệ giữa **WAL retention/compaction**, outage kéo dài và nguy cơ **mất dữ liệu trên receiver**.
9. Theo dõi backlog, queue lag, shards desired/current/max, retry/failed samples, batch latency và receiver acceptance.
10. Xây runbook từng chặng cho sự cố mạng, receiver quá tải, auth/TLS sai, label cardinality cao và thay đổi cấu hình.

## 2. Sơ đồ đường đi dữ liệu remote write

```mermaid
flowchart LR
    EXP["Application / Exporter"] --> SCR["Scrape / metric relabeling"]
    SCR --> HEAD["TSDB Head + WAL"]
    HEAD --> WAL["WAL reader / watcher"]
    WAL --> Q["Queue manager cho remote A"]
    Q --> SH1["Shard 1 queue"]
    Q --> SH2["Shard 2 queue"]
    Q --> SHN["Shard N queue"]
    SH1 --> B1["Batch + encode + HTTP POST"]
    SH2 --> B2["Batch + encode + HTTP POST"]
    SHN --> BN["Batch + encode + HTTP POST"]
    B1 --> REMOTE["Remote-write receiver A"]
    B2 --> REMOTE
    BN --> REMOTE
    WAL --> Q2["Queue manager cho remote B"]
    Q2 --> REMOTE2["Remote-write receiver B"]
    HEAD --> QUERY["Local PromQL query"]
```

Prometheus **vẫn scrape theo mô hình pull** từ exporters. Remote write là đường **push sau khi local ingest**, không thay thế việc scrape ứng dụng. Trong **Server mode**, local PromQL có thể tiếp tục hoạt động dù remote receiver tạm thời unavailable; tuy nhiên remote write backlog/lỗi có thể tăng CPU, RAM và I/O của cùng tiến trình.

| Tầng | Dữ liệu giữ / xử lý | Vấn đề có thể phát sinh |
|---|---|---|
| Exporter, scrape | Exposition samples, target labels | Scrape timeout, metrics mất |
| Local TSDB Head + WAL | Mẫu mới, series references, log append | WAL disk, compaction, ingest pressure |
| WAL watcher | Đọc records theo tiến độ từ WAL | Chậm hơn WAL writer, không còn records cũ |
| Queue manager | Cache series IDs → labels, quản lý shards | Churn gây cache memory, resharding, lệnh reload |
| Per-shard queues | Đệm samples chờ gửi | Buffer đầy, backpressure |
| Batch sender | Gom mẫu, encode protobuf, nén, HTTP POST | Batch quá nhỏ/lớn, retries, timeout |
| Receiver | Nhận, kiểm tra, lưu/chuyển dữ liệu | 429, 4xx, 5xx, queue backend, ingestion limit |

**Đừng nhầm `remote_write` với `remote_read`:** remote read dùng để truy xuất samples từ nơi lưu ngoài khi truy vấn; nó không phải worker gửi samples từ WAL.

## 3. Một mẫu mới được append và đi vào WAL như thế nào?

Xét:

```text
http_requests_total{job="checkout",instance="checkout-a",code="200"} 1025
```

Sau scrape/relabel, TSDB xác định **series identity** từ metric name (`__name__`) và labels, rồi append sample với timestamp. WAL lưu các records cần thiết cho việc replay, ví dụ thông tin series và samples; labels không cần được lặp lại dưới dạng chuỗi đầy đủ trên mọi record sample.

```text
Series ref 73:
  labels:
    __name__="http_requests_total"
    job="checkout"
    instance="checkout-a"
    code="200"

Sample append:
  series ref=73, timestamp=..., value=1025
```

Đây là **sơ đồ logic**, không phải bản dump byte-for-byte của WAL. Remote-write reader cần ánh xạ **series reference → labelset** khi chuyển một sample sang request gửi qua mạng. Bản đồ nhãn này là một trong các lý do memory usage tăng khi bật remote write, nhất là lúc nhiều series mới xuất hiện liên tục.

### 3.1. Các vai trò riêng của WAL

- **Local TSDB:** WAL giúp khôi phục các append gần đây chưa được lưu hoàn chỉnh vào persistent blocks.
- **Remote write:** WAL là nguồn tuần tự để watcher đọc samples mới và chuyển vào queue.
- **WAL không phải message broker giữ vô hạn:** local TSDB có vòng đời cắt WAL/checkpoint/compaction và không đảm bảo mọi dữ liệu đều còn đọc được nếu receiver down kéo dài.

Đừng coi remote write như hệ thống “đọc mọi block lịch sử và gửi lại” tự động. Theo mô hình thông thường, nó **bám dòng append của WAL**; nếu một khoảng dữ liệu không còn trong WAL trước khi sender đọc được, việc thêm shard sau đó không tạo lại những records đã mất khỏi luồng.

### 3.2. WAL watcher khác WAL writer

```text
Scrape → WAL writer (ghi sample mới)
               |
               └→ WAL watcher của remote A → shard queues → receiver A
               └→ WAL watcher của remote B → shard queues → receiver B
```

Writer và các watchers có **tiến độ riêng**. Việc local append tiếp tục không bảo đảm watcher A đang đọc kịp, cũng không bảo đảm receiver A đã lưu được sample. Muốn quan sát phải kiểm tra metrics riêng về WAL-reader progress, backlog và sent timestamps.

## 4. Một hay nhiều remote-write destinations?

```yaml
remote_write:
  - name: metrics-primary
    url: https://remote-a.example.internal/api/v1/push
  - name: metrics-secondary
    url: https://remote-b.example.internal/api/v1/push
```

**URLs chỉ minh họa, không phải endpoint chuẩn bắt buộc.** Mỗi receiver sản phẩm (Prometheus receiver, Mimir/Cortex/Thanos Receive hoặc managed service) công bố path, auth, tenant headers và giới hạn riêng.

Về mô hình, **mỗi entry `remote_write` tạo một queue manager**. Mỗi đích có config, shards, tiến độ và retries riêng. Vì vậy có thể:

- A nhận nhanh, B nghẽn, làm `samples_pending` của B tăng trong khi A ổn.
- A từ chối vì auth HTTP 401, B nhận 2xx.
- Cả hai cùng lỗi vì mạng/DNS của Prometheus bị gián đoạn.
- Prometheus gửi dữ liệu giống nhau tới cả A và B khi không có filtering, dẫn tới **nhân đôi tổng egress** và tăng tài nguyên sender.

Đặt `name` **duy nhất, rõ nghĩa** để dùng trong logs/labels của remote-write metrics. Khi có nhiều destinations, đọc metrics theo `remote_name`/`url` thực có trên version Prometheus đó; không `sum` toàn bộ queue rồi kết luận endpoint cụ thể bị lỗi.

### 4.1. Remote write không phải một queue duy nhất toàn cục

`capacity` và `max_shards` là **cấu hình riêng của queue theo đích**, không áp một shared queue cho mọi receivers. Việc một receiver chậm có thể tiêu thụ RAM/CPU và gián tiếp ảnh hưởng Prometheus, nhưng không nên mặc định nó làm dừng mọi queue manager độc lập.

## 5. Tái dựng series labels, external labels và write relabeling

Sau khi đọc WAL, sender biết series identity để encode request. Khi gửi ra remote, **external labels** có thể được gắn thêm và **`write_relabel_configs` được áp dụng sau external labels** trước khi gửi.

```yaml
global:
  external_labels:
    cluster: production
    prometheus_replica: replica-a

remote_write:
  - name: central
    url: https://metrics.example.internal/api/v1/push
    write_relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
```

**Diễn giải:** chỉ các series có label `environment` khớp `production` được giữ để gửi đến đích `central`. Đây là **lọc trên đường remote write**, không tự xóa mẫu khỏi **local TSDB**. Nếu metric chưa có `environment` hoặc nhãn bị thay ở bước scrape/relabel, nó sẽ bị loại khỏi remote write dù local query vẫn nhìn thấy.

**Đừng nhầm ba tầng:**

| Cơ chế | Khi nào | Ảnh hưởng |
|---|---|---|
| `relabel_configs` trong `scrape_configs` | Trước scrape / target discovery | Target và labels đích |
| `metric_relabel_configs` | Sau parse scrape, trước local append | Samples được giữ/loại **trước TSDB** |
| `write_relabel_configs` | Trước gửi remote, sau external labels | Samples gửi đến **một remote destination** |

### 5.1. Labelset và sharding

Prometheus phải giữ thứ tự samples theo timestamp **cho cùng một series** khi gửi Remote-Write. Vì vậy sharding gán các samples của một series vào luồng gửi phù hợp, trong khi nhiều series khác nhau có thể đi qua nhiều shards song song. Không coi một shard tương đương một exporter, job hay remote destination: **một shard chứa nhiều series**, và một remote destination có nhiều shards.

Việc thay `write_relabel_configs` có thể giảm queue load tới một đích nhưng cũng thay **tập labels/series receiver nhìn thấy**. Cần kiểm chứng dashboards, alerting rules và truy vấn tại backend trước khi dùng filtering để “tối ưu”.

## 6. Queue manager: bộ điều phối đọc WAL và phân shard

Một sơ đồ đơn giản:

```text
Remote A:
  WAL watcher → queue manager → shard 0: [sample A1, A2, ...]
                               → shard 1: [sample B1, C1, ...]
                               → shard 2: [sample D1, D2, ...]
                                        └→ HTTP batches → A
```

Queue manager chịu trách nhiệm:

1. Đọc records từ WAL và tra cứu labels của series.
2. Áp dụng các chính sách lọc/nhãn liên quan tới remote-write destination.
3. Phân samples tới shards theo quy tắc giữ **per-series ordering**.
4. Điều chỉnh **số shards động** dựa trên tốc độ ingress, backlog và throughput/latency outbound.
5. Quản lý batch sends, retries/backoff, metrics và quá trình resharding.

### 6.1. Tại sao phải có nhiều shards?

Một receiver hoặc đường mạng có thể xử lý mỗi HTTP request với độ trễ đáng kể. Nếu chỉ có **một** worker gửi tuần tự, throughput có thể bị giới hạn bởi số samples/batch chia cho thời gian mỗi batch. Nhiều shards cho phép **nhiều requests đồng thời** tới receiver, miễn vẫn giữ thứ tự trong từng series.

Ví dụ:

```text
Mỗi request chứa ~2.000 samples.
Độ trễ một request ~200 ms.
Một shard gửi tuần tự tối đa lý thuyết ~2.000 / 0,2 = 10.000 samples/s.
Tám shards lý tưởng có thể đạt ~80.000 samples/s nếu receiver/network
chịu được và không có overhead, retries, giới hạn backend.
```

Đây chỉ là **ước lượng trần lý tưởng**, không phải benchmark. Receiver có thể chịu giới hạn số requests/giây, CPU nén/giải mã, ingestion rate hoặc throttling; throughput **không tăng tuyến tính** vô hạn với số shards.

### 6.2. Vì sao phải giữ thứ tự trong mỗi series?

```text
Series {instance="a"}:
  (t1, 100), (t2, 105), (t3, 110)
```

Receiver thường cần samples của một series **đúng thứ tự timestamp**. Nếu t3 được gửi trước t2 và receiver từ chối out-of-order, dữ liệu bị mất/không thể ghi. Remote-Write 1.0 và 2.0 cho phép requests cho **những series khác nhau** song song, nhưng yêu cầu samples cho **một series** theo thứ tự.

Trong resharding, queue manager cần xử lý drain/rebuild appropriately để bảo vệ ordering. **Đừng phân phối từng sample ngẫu nhiên trên nhiều HTTP workers** khi tự xây sender hoặc proxy.

## 7. Backpressure: một shard đầy có thể chặn WAL reader

```mermaid
flowchart TD
    W["WAL watcher đọc mẫu"] --> E{"Shard cần enqueue còn capacity?"}
    E -->|Có| Q["Đưa sample vào shard queue"]
    Q --> B["Batch POST / retry"]
    B --> R["Receiver"]
    E -->|Không| BLOCK["Block đọc WAL cho destination"]
    BLOCK --> LAG["WAL reader lag tăng"]
    LAG --> RISK["Rủi ro hết thời gian giữ records"]
```

Theo hướng dẫn tuning của Prometheus, **khi một shard queue đầy, việc đọc WAL vào các shards của queue manager đó bị chặn**. Điều này tạo backpressure:

- Queue không thể nhận thêm samples từ WAL.
- Local WAL writer/scrape có thể vẫn tiến, nên chênh lệch giữa **WAL mới nhất** và **reader position** tăng.
- Thời gian backlog càng dài thì nguy cơ records cũ biến mất khỏi WAL do compaction càng lớn.

**Quan trọng:** khi xem `prometheus_remote_storage_samples_pending`, đó là số samples **đang chờ trong các shard queues** theo metric, **không nhất thiết tính toàn bộ samples chưa được watcher đọc từ WAL**. Queue có thể gần đầy và không tăng thêm pending vì WAL reader đã bị chặn, trong khi lag thật vẫn tiếp tục tăng.

### 7.1. Tăng capacity không khắc phục throughput thiếu lâu dài

Nếu ingestion 60.000 samples/s nhưng receiver chỉ giữ được 45.000 samples/s:

```text
Backlog tăng theo tốc độ:
60.000 - 45.000 = 15.000 samples/s
Mỗi phút ≈ 900.000 samples chưa gửi được
Sau 10 phút ≈ 9.000.000 samples backlog tích lũy
```

Một queue có tổng buffer 100.000 samples sẽ chỉ hấp thụ dao động ngắn; receiver chậm **liên tục** khiến backlog không có giới hạn nếu không thay đổi năng lực hoặc nguồn tải. Chỉ tăng buffer làm **chậm thời điểm chặn reader**, không thay đổi tốc độ âm backlog.

## 8. Các tham số queue cấu hình đúng tầng

Cấu hình `remote_write[].queue_config` thường có các trường:

| Tham số | Ý nghĩa | Mặc định tài liệu Prometheus hiện hành* |
|---|---|---:|
| `capacity` | Số samples đệm tối đa **mỗi shard** trước khi block WAL enqueue | 10.000 |
| `min_shards` | Số shards tối thiểu, cũng là số lúc khởi động queue | 1 |
| `max_shards` | Giới hạn số shards song song tối đa | 50 |
| `max_samples_per_send` | Kích thước batch tối đa theo **số samples** mỗi request | 2.000 |
| `batch_send_deadline` | Thời gian tối đa giữa các lần gửi khi batch chưa đầy | 5s |
| `min_backoff` | Delay retry ban đầu | 30ms |
| `max_backoff` | Trần delay retry theo lũy thừa | 5s |
| `retry_on_http_429` | Cho phép retry 429 throttling (tùy bản/cấu hình) | false |
| `sample_age_limit` | Bỏ sample quá tuổi giới hạn; 0 nghĩa không đặt ngưỡng này | 0s |

*Mặc định được mô tả trong tài liệu cấu hình gần đây; kiểm tra `prometheus --version` và tài liệu tương ứng trước triển khai vì có thể thay đổi. `remote_timeout` nằm ở **mức remote-write endpoint**, không phải một trường của `queue_config`.

### 8.1. Capacity khuyến nghị khoảng 3–10 lần batch

Tài liệu tuning gợi ý:

```text
capacity ≈ 3–10 × max_samples_per_send
```

Nếu `max_samples_per_send=2.000`, `capacity=10.000` là năm batches theo dung lượng mẫu cho **mỗi shard**. Mục tiêu là giữ đủ backlog nhỏ để sender không bị đói khi một request đang gửi, đồng thời không cấp RAM quá lớn.

**Không nhầm:** `capacity=10.000` **không phải** giới hạn toàn bộ remote-write queue khi có 20 shards. Khi số shards tăng, khả năng đệm tổng cũng tăng.

### 8.2. Dynamic sharding

Sender liên tục ước lượng số shards cần dựa trên **samples vào, số outstanding và thời gian gửi**. Nó tăng/giảm số shards trong khoảng `min_shards`…`max_shards`. Không phải mọi lúc nó chạy đúng `max_shards`.

`max_shards` cao quá có thể:

- Tăng RAM buffers và series bookkeeping.
- Tạo nhiều concurrent requests, đè receiver hoặc gây 429.
- Tăng network/CPU/TLS overhead và bất ổn lúc reshard.

`max_shards` thấp quá có thể giới hạn throughput mặc dù receiver/network còn khả năng xử lý. Cần xem **`shards_desired`, `shards`, `shards_max`, latency và errors** trước khi thay đổi.

## 9. Một cấu hình minh họa đầy đủ

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: learning-lab
    prometheus_replica: replica-a

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: [localhost:9090]

remote_write:
  - name: metrics-lab
    url: https://metrics-receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    remote_timeout: 30s
    send_exemplars: false
    send_native_histograms: false
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 10
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: true
      sample_age_limit: 0s
    tls_config:
      ca_file: /etc/prometheus/certs/ca.crt
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-token
```

**Đây là bản mẫu học thuật, không phải cấu hình được bảo đảm chạy:** `metrics-receiver.example.internal` là placeholder và chỉ hoạt động nếu bạn có receiver thật hỗ trợ **Remote-Write 1.0**, TLS/Bearer auth như cấu hình. `/api/v1/write` **không phải path cố định cho mọi vendor**; một số hệ sử dụng `/api/v1/push` hoặc một endpoint khác.

Lựa chọn `protobuf_message: prometheus.WriteRequest` giúp minh họa tương thích phiên bản 1.0. Khi receiver hỗ trợ 2.0, cần kiểm tra định dạng, metadata, histograms, protocol mode/headers và chính sách tương thích, không đổi tùy tiện trên production.

**Đừng nhầm `retry_on_http_429: true` là biện pháp tăng năng lực:** retry có kiểm soát sẽ giữ backlog và thử lại, nhưng nếu receiver luôn throttling thì queue vẫn lùi; cần xử lý capacity/quota phía receiver hoặc giảm tốc độ gửi.

### 9.1. Kiểm tra cú pháp trước thay đổi

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Lệnh xác minh cấu trúc/cú pháp; **không kiểm tra receiver reachable, TLS certificate chain thực tế, token hợp lệ hay năng lực ingest**. Kiểm tra URL từ đúng network namespace của Prometheus rồi tiến hành canary trước rollout.

## 10. Vì sao batch giúp tăng hiệu quả?

Gửi một HTTP POST cho mỗi sample tạo quá nhiều requests, header overhead, TLS/cpu/network cost. Remote-write sender **gom nhiều samples vào một protobuf request**, nén rồi gửi. Với một shard, batch có thể được gửi khi:

- Đạt số lượng `max_samples_per_send`; hoặc
- Đến `batch_send_deadline` dù chưa đầy; hoặc
- Có cơ chế flush/drain khi resharding/shutdown, tùy quá trình vận hành.

Trong thực tế deadline không phải cam kết “mọi sample được gửi trong đúng 5 giây”: retry/backoff, shard queue nghẽn, WAL reader chậm và network delays có thể làm trễ thêm.

### 10.1. Toán học về batches/giây

Giả sử cần gửi `R=48.000` float samples/s, mỗi batch tối đa `B=2.000` samples:

```text
Requests/s lý tưởng nếu mọi batch đầy = R / B
                                   = 48.000 / 2.000
                                   = 24 requests/s
```

Nếu receiver có latency trung bình 250 ms một request và mỗi shard gửi tuần tự, throughput lý tưởng:

```text
Một shard = 2.000 / 0,25 = 8.000 samples/s
Số shards tối thiểu theo lý tưởng = 48.000 / 8.000 = 6
```

Đây là **giới hạn dưới sơ bộ**; để ổn định cần headroom cho variance, retries và receiver throttling. Nếu mỗi shard chỉ gửi batch 500 samples do traffic phân tán/deadline, phép ước lượng phải dùng **batch size thực**, không dùng max.

### 10.2. Chọn `batch_send_deadline`

Một đích nhận dữ liệu ít, ví dụ 200 samples/s, có `max_samples_per_send=2000`:

```text
Nếu một shard và traffic đều: cần khoảng 10 giây để đầy 2.000 samples.
Với batch_send_deadline=5s: batch có thể gửi sớm với ~1.000 samples.
```

Giảm deadline có thể cải thiện độ trễ delivery nhưng tăng requests/giây; tăng deadline có thể tăng mức đầy batch nhưng gây trễ metric tại receiver. Với workloads có nhiều shards, số samples **mỗi shard** càng ít, nên batches có thể thường xuyên được gửi vì deadline.

### 10.3. Protocol không phải JSON hoặc PromQL HTTP API

Remote-Write sender gửi **binary protobuf qua HTTP POST** với định dạng nén được protocol hỗ trợ. Không gửi JSON như:

```json
{"metric":"up","value":1}
```

đến `/api/v1/write` rồi kỳ vọng receiver nhận. HTTP API `/api/v1/query`/`query_range` là **đường đọc PromQL**, không phải format remote write. Khi debug bằng `curl`, nên dùng nó để kiểm tra readiness/TLS/auth **theo endpoint phù hợp**, không chế một request JSON rồi kết luận Remote-Write hỏng do 400.

## 11. Retry, backoff và phân loại HTTP responses

Remote write cần vừa tránh mất data vì lỗi tạm thời vừa không làm backend quá tải. Một số nhóm:

| HTTP / lỗi | Ngữ nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| `2xx` | Receiver chấp nhận request theo contract | Đếm sent; xác minh backend data accessibility riêng |
| `500/502/503` | Receiver/gateway lỗi có thể khôi phục | Retry với exponential backoff trong giới hạn thực tế |
| `429 Too Many Requests` | Receiver throttling | Chỉ retry nếu policy/version cho phép; xử lý quota/capacity |
| `400 Bad Request` | Payload sai, samples invalid, out-of-order, unsupported content | **Không retry mù**; sửa protocol/labels/timestamps |
| `401/403` | Thiếu quyền hoặc secret sai | Khắc phục auth/permissions |
| `404` | Endpoint path sai | Sửa URL/ingress rewrite |
| `415` | Schema/content type/encoding không hỗ trợ | Kiểm tra Remote-Write 1.0 vs 2.0 và encoding |
| Timeout/network refused | Kết nối mất hoặc receiver không phản hồi | Kiểm tra network, DNS, TLS, `remote_timeout` và retries |

Với **Remote-Write 1.0**, đặc tả yêu cầu retry 5xx có backoff; 4xx ngoài 429 **không được retry**. Thực thi Prometheus có `retry_on_http_429`: tùy phiên bản, mặc định thường **false**, nên nếu receiver thường xuyên trả 429 phải xác định rõ chiến lược thay vì tin rằng sender sẽ luôn chờ rồi gửi lại.

### 11.1. Exponential backoff không phải rate limit chính xác

```text
min_backoff: 30ms
max_backoff: 5s

Sau lỗi liên tiếp (sơ đồ):
30ms → 60ms → 120ms → 240ms → ... → tối đa 5s
```

Đây là **quy luật nhân đôi có trần**, không cam kết timestamp thực vì code/phiên bản có thể dùng jitter và có thời gian request chờ `remote_timeout`. Backoff làm giảm nhịp gửi khi lỗi, nhưng backlog vẫn tăng nếu incoming rate vượt khả năng xử lý.

### 11.2. Phân biệt retried với failed và dropped

- `samples_retried_total`: samples gửi lỗi **tạm thời** và được đưa vào retry; không có nghĩa tất cả đã thực sự được nhận ở receiver cuối cùng.
- `samples_failed_total`: samples gửi thất bại bởi lỗi **không thể retry**; thường cần điều tra mất dữ liệu ở receiver.
- `samples_dropped_total`: samples bị **loại sau khi đọc WAL trước khi gửi**, có thể do `write_relabel_configs`, tuổi sample hoặc lỗi reference, tùy nhãn `reason`.
- `enqueue_retries_total`: số lần enqueue vào shard queue không thành công vì queue đầy, giúp nhận diện backpressure.

**Lưu ý:** các metrics này đo các sự kiện ở sender, không phải tổng số samples thiếu trong toàn bộ khoảng lịch sử. Đặc biệt, nếu reader đã tụt lại phía sau và records bị WAL compaction loại bỏ trước khi watcher đọc, phải đối chiếu thêm **WAL progress** và **receiver coverage**, không chỉ nhìn `samples_failed_total`.

## 12. WAL retention/compaction đặt ra giới hạn phục hồi

Tài liệu tuning Prometheus mô tả rằng nếu endpoint không phục hồi sau khoảng **hai giờ**, WAL có thể đã được compact và phần samples chưa gửi bị mất khỏi luồng Remote-Write. Cần hiểu đây là **cảnh báo vận hành quan trọng**, không phải SLA rằng Prometheus bảo đảm giữ dữ liệu remote write đúng 120 phút trong mọi hoàn cảnh.

```text
08:00  Receiver down.
08:00–08:10  Shards retry, queue đầy, WAL watcher chậm lại.
08:10–09:00  WAL writer tiếp tục append local metrics.
09:00–10:00  Backlog WAL ngày càng lớn.
Sau một thời gian đủ dài:
  WAL checkpoint/compaction có thể loại records chưa được watcher đọc.
Receiver phục hồi nhưng sender không còn tất cả records cần replay.
```

**Rủi ro:** remote receiver có **lỗ dữ liệu** trong khoảng outage; local TSDB Server có thể vẫn chứa samples đó trong các blocks theo retention cục bộ. Tuy nhiên remote write **không tự quét các blocks lịch sử để backfill** khi WAL đã mất phần tương ứng.

### 12.1. Vì sao `retention_time=15d` không đồng nghĩa replay remote 15 ngày?

`--storage.tsdb.retention.time` hoặc cấu hình retention local chi phối **blocks lịch sử**; WAL là vùng nhật ký phục vụ Head/replay và được compact/checkpoint theo lifecycle riêng. Chính sách local retention dài **không kéo dài vô hạn** thời gian phục hồi remote write.

Khi cần backfill vì đã mất WAL, phải dùng **quy trình backfill riêng** của receiver/remote-write tool tương thích và có kiểm soát ordering, duplication, sample types. **Không xóa thủ công WAL, không tự phát HTTP requests để “đọc lại blocks”**.

### 12.2. `sample_age_limit` ảnh hưởng đường gửi thế nào?

```yaml
queue_config:
  sample_age_limit: 30m
```

Thiết lập này yêu cầu **không gửi samples đã quá tuổi 30 phút**. Có thể hữu ích khi receiver chỉ chấp nhận dữ liệu mới và muốn giảm catch-up backlog, nhưng nó chủ động **chấp nhận mất dữ liệu cũ ở remote**.

Nếu để `sample_age_limit: 0s` theo mặc định, sender **không đặt chính sách loại mẫu theo tuổi này**. Điều đó **không** làm WAL lưu vô hạn, không vượt giới hạn backend và không sửa được outage quá dài.

### 12.3. Recovery có cần nhiều throughput hơn incoming?

Giả sử outage tạo 10 triệu samples backlog. Khi receiver trở lại:

```text
Incoming mới            = 30.000 samples/s
Receiver outbound ổn định = 50.000 samples/s
Throughput dư              = 20.000 samples/s
Backlog 10 triệu / 20.000 ≈ 500s ≈ 8 phút 20 giây
```

Đây là **thời gian xả backlog lý tưởng** nếu WAL vẫn còn đủ records, receiver nhận đều, không có retries/resharding overhead, và 50.000 samples/s là throughput **trên cùng destination**. Nếu outbound chỉ 25.000 samples/s, backlog vẫn **tăng 5.000/s**, không thể “tự bắt kịp” dù đã hết outage mạng.

## 13. Remote Write 1.0 và 2.0: tương thích wire format

Hai thông số cần kiểm tra trước khi thay receiver/protocol:

```yaml
# Chọn định dạng 1.0 (mặc định nhiều bản Prometheus hiện hành).
protobuf_message: prometheus.WriteRequest
```

```yaml
# Chỉ dùng khi sender và receiver cùng hỗ trợ định dạng 2.0.
protobuf_message: io.prometheus.write.v2.Request
```

Đặc tả Remote Write 2.0 vẫn mang trạng thái **experimental** trong tài liệu được tham khảo (tháng 10/2026); một số tính năng có thể tiếp tục thay đổi. Đừng mặc định một receiver “Prometheus-compatible” đã hỗ trợ mọi schema/headers mới. Tra tài liệu và **chạy canary end-to-end**.

| Khía cạnh | Remote-Write 1.0 | Remote-Write 2.0 |
|---|---|---|
| Protobuf message | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Nén | Snappy block theo spec 1.0 | Snappy bắt buộc; spec 2.0 bổ sung khả năng negotiated encodings |
| Samples/labels | Timeseries và samples, nhãn gửi trong request | Symbol table tối ưu strings, cấu trúc hỗ trợ metadata/start timestamp |
| Metric metadata | Có cơ chế `metadata_config` riêng | Metadata gửi cùng message theo cấu trúc 2.0 |
| Native histograms | Phụ thuộc config `send_native_histograms`/compatibility | Truyền theo định dạng mới mặc định, phải bảo đảm receiver hỗ trợ |
| Written response headers | Không phải contract của 1.0 | Các `X-Prometheus-Remote-Write-*-Written` headers để xác nhận số accepted |
| Đổi định dạng an toàn | Khi receiver 1.0 hỗ trợ | Phải kiểm tra `Content-Type`, schema, headers, server policy |

### 13.1. Tại sao response 2xx chưa đủ để xác minh dữ liệu?

Một reverse proxy/receiver cũ có thể không validate đúng `Content-Type` và có trường hợp giải mã nhầm request 2.0 thành empty message nhưng vẫn trả HTTP 2xx. Vì thế Remote Write 2.0 có các headers đếm samples/histograms/exemplars đã ghi:

```text
X-Prometheus-Remote-Write-Samples-Written: <count>
X-Prometheus-Remote-Write-Histograms-Written: <count>
X-Prometheus-Remote-Write-Exemplars-Written: <count>
```

Đây là tên headers theo spec (các giá trị `<count>` là placeholder). Chúng xác nhận lượng receiver **accepted** theo ngữ nghĩa protocol; **không bảo đảm dữ liệu đã fsync lên đĩa** hoặc được query thành công từ một backend có pipeline bất đồng bộ. Với HTTP `202 Accepted`, spec mới có ngoại lệ cho receiver xử lý bất đồng bộ và có thể chưa biết counts ngay.

### 13.2. Receiver có thể trả partial-write error

Một batch gồm nhiều series có thể gặp một số samples invalid. Receiver có thể chấp nhận phần hợp lệ nhưng phải báo lỗi theo protocol. Nếu sender retry nguyên request với một lỗi tạm thời, receiver cần xử lý **idempotency/deduplication** tương ứng để tránh duplicate samples. Các lỗi 400 do data invalid không nên retry vô hạn; cần xem nhãn/timestamps/limits và xử lý tại nguồn.

**Không nhầm** Remote-Write với `/api/v1/query`, cũng không đổi `protobuf_message` mà chỉ nhìn request count/s. Đọc source/receiver metrics và end-to-end sample validation.

## 14. Receiver có cần bật gì không?

Remote write **yêu cầu một HTTP receiver nhận protocol đúng**. Các hệ thống phổ biến có:

- Backend chuyên nhận metrics như Grafana Mimir, Cortex, Thanos Receive hoặc managed TSDB, mỗi nơi có path/auth/tenant/quota khác nhau.
- Prometheus Server có endpoint receiver **`/api/v1/write`** khi bật `--web.enable-remote-write-receiver`.

Prometheus docs cảnh báo built-in receiver không phải giải pháp ingest hiệu quả cho workload push lớn; dùng trong **lab hoặc khối lượng có kiểm soát**, không coi nó là lựa chọn thay thế kiến trúc scrape/remote backend chuyên dụng.

### 14.1. Một mẫu lab gửi vào Prometheus receiver (không production)

Giả sử một Prometheus A gửi tới Prometheus B trên máy thử nghiệm, và B được khởi chạy với:

```bash
prometheus --config.file=/etc/prometheus/prometheus-b.yml \
  --storage.tsdb.path=/tmp/prometheus-b-tsdb \
  --web.listen-address=127.0.0.1:9091 \
  --web.enable-remote-write-receiver
```

Khi đó A có thể cấu hình:

```yaml
remote_write:
  - name: lab-b
    url: http://127.0.0.1:9091/api/v1/write
    queue_config:
      max_shards: 2
      max_samples_per_send: 200
      capacity: 1000
      batch_send_deadline: 2s
```

**Chỉ đúng nếu A và B cùng chạy trực tiếp trên một host hoặc có port forward phù hợp.** Trong container, `127.0.0.1` là loopback riêng của container, không phải container khác. Trong lab nhiều containers phải thay hostname/port và bảo đảm receiver có listen/address policy đúng.

**An toàn:** Receiver flag mở một write API; hạn chế truy cập mạng, bảo vệ auth/TLS và không dùng production TSDB path chung cho hai processes. **Không chạy hai Prometheus trên cùng một thư mục TSDB**.

## 15. Memory, CPU, network: cái giá của queue/shard

Remote write dùng thêm:

1. **Cache series IDs → labels** để dựng request từ WAL; high cardinality/churn làm cache lớn.
2. **Per-shard queue buffers**; RAM tăng theo số shards và capacity.
3. **Batch encode buffers** cho protobuf/compression và các requests đang gửi/retry.
4. TLS, HTTP client connections, remote-write timers và metadata/exemplar/histogram processing.

Tài liệu tuning mô tả chi phí RAM của shard queue **tỷ lệ gần**:

```text
Number of shards × (capacity + max_samples_per_send)
```

Đây là đại lượng về **số phần tử mẫu/buffer** để so configs, **không phải bytes RAM chính xác**. Tổng RSS còn label cache, Go heap/GC, Head, TSDB mmap, query load và các destination khác.

### 15.1. So hai cấu hình bằng buffer units

```text
Config A:
  max_shards = 10
  capacity = 10.000
  max_samples_per_send = 2.000
  Upper-bound comparison units ≈ 10 × (10.000 + 2.000) = 120.000

Config B:
  max_shards = 50
  capacity = 50.000
  max_samples_per_send = 5.000
  Units ≈ 50 × (50.000 + 5.000) = 2.750.000
```

Config B có mức đệm theo model **khoảng 22,9 lần** A khi chạy đến max shards, không có nghĩa RSS tăng chính xác 22,9 lần. Nó cũng có thể làm receiver bị overload vì 50 sends song song. Nếu cần batch lớn hơn, phải đánh giá **giảm max_shards hoặc capacity**, không tăng cả ba vô hạn.

### 15.2. Series churn có thể tốn RAM dù pending thấp

Nếu mỗi phút xuất hiện 100.000 labelsets mới do `request_id`, remote-write label cache vẫn phải theo dõi series mapping liên quan. Hàng đợi có thể xả nhanh và `samples_pending≈0` nhưng RSS tăng vì metadata/index/cache churn.

**Giải pháp:** sửa instrumentation/labels gốc, chuẩn hóa `route`; `write_relabel_configs` có thể giảm dữ liệu gửi remote nhưng **không giảm local TSDB ingest** và không thay thế việc sửa metrics cardinality ngay từ nguồn.

## 16. Metrics sender quan trọng cần giám sát

Trên `/metrics` của Prometheus Server có remote write đang bật, tìm các tên metric thực có. Những tên thường thấy theo phiên bản gần đây:

| Metric | Loại | Điều cần đọc |
|---|---|---|
| `prometheus_remote_storage_samples_pending` | Gauge | Samples đang nằm trong shard queues chờ gửi |
| `prometheus_remote_storage_samples_total` | Counter | Samples đã gửi thành công theo sender |
| `prometheus_remote_storage_samples_retried_total` | Counter | Samples bị lỗi tạm thời và được retry |
| `prometheus_remote_storage_samples_failed_total` | Counter | Samples lỗi không thể khôi phục do send |
| `prometheus_remote_storage_samples_dropped_total` | Counter, thường có `reason` | Samples bị loại sau WAL reader trước khi gửi |
| `prometheus_remote_storage_enqueue_retries_total` | Counter | Enqueue retry vì shard queue đầy |
| `prometheus_remote_storage_shards` | Gauge | Số shards đang sử dụng |
| `prometheus_remote_storage_shards_desired` | Gauge | Số shards thuật toán muốn dùng |
| `prometheus_remote_storage_shards_max` | Gauge | Cấu hình trần shards |
| `prometheus_remote_storage_shard_capacity` | Gauge | Capacity của từng shard |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge (timestamp) | Timestamp cao nhất đã đưa vào queue |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge (timestamp) | Timestamp cao nhất đã gửi thành công từ queue |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram | Thời gian request gửi batch |
| `prometheus_remote_storage_bytes_total` | Counter | Compressed bytes gửi ra remote |

**Cảnh báo phiên bản:** một số dashboards cũ dùng metric `prometheus_remote_storage_highest_timestamp_in_seconds` hoặc tên khác; các phiên bản mới có `queue_highest_timestamp_seconds`. Các tên và labels có thể thay đổi, nên **đọc `/metrics` thực tế** trước khi thiết kế alert. Nếu có samples loại histogram hoặc exemplars, server còn có những `..._histograms_*` và `..._exemplars_*` tương ứng, không nên mặc định sample-only metrics đã bao hết data.

### 16.1. Hai metrics khác nhau cho vị trí WAL

Nếu Prometheus build có:

```promql
prometheus_tsdb_wal_segment_current
```

```promql
prometheus_wal_watcher_current_segment
```

so **WAL writer segment** với **remote-write WAL watcher current segment** theo đúng labels/queue. Khoảng cách segment lớn có thể là bằng chứng **reader chậm**. Tuy nhiên segment index không phải thời gian hay số samples chính xác; phải kết hợp timestamps, pending, retry và logs.

**Một backlog có thể không nằm trong `samples_pending`:** khi queue đầy reader bị chặn, samples chưa enqueue vẫn trong WAL; vì vậy ưu tiên cùng xem **WAL lag** và **receiver sent timestamp**.

### 16.2. Theo dõi đúng label queue

Metrics remote write thường có labels như `remote_name` hoặc `url` tùy build. Ví dụ lọc:

```promql
prometheus_remote_storage_samples_pending{
  remote_name="metrics-lab"
}
```

Chỉ dùng nếu server thực sự export `remote_name="metrics-lab"`. Không gộp các remote destinations khi tìm một receiver hỏng; nếu cần tổng, đặt tên panel “**tổng pending của mọi destinations**”, không ghi “số samples duy nhất chưa gửi”.

## 17. Các truy vấn PromQL giám sát queue và throughput

**Pending samples của từng remote destination:**

```promql
prometheus_remote_storage_samples_pending
```

**Thành công samples/s:**

```promql
rate(prometheus_remote_storage_samples_total[5m])
```

**Retry samples/s:**

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

**Permanent failed samples trong 15 phút:**

```promql
increase(prometheus_remote_storage_samples_failed_total[15m])
```

**Dropped samples theo nguyên nhân:**

```promql
sum by (remote_name, reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

Trong thực tế, hãy kiểm tra có `remote_name`/`reason` không; nếu metric thiếu label, PromQL grouping vẫn hợp lệ nhưng không thể tự “biết” nguồn. **Dropped do intentional relabeling** phải tách khỏi dropped do age/unknown reference; chúng có mức độ sự cố khác nhau.

**Shard count so với desired/max:**

```promql
prometheus_remote_storage_shards
```

```promql
prometheus_remote_storage_shards_desired
```

```promql
prometheus_remote_storage_shards_max
```

Nếu `shards_desired` luôn lớn hơn `shards_max` và pending/lag tăng, có thể chạm giới hạn concurrency; **chưa đủ** để tự động tăng max vì receiver có thể đang throttling.

### 17.1. So timestamp enqueued và sent

```promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
    -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

Đơn vị **giây chênh timestamp của các samples** (không phải số giây HTTP request chạy). Trong điều kiện queue đang nhận dữ liệu có timestamps gần hiện tại, độ chênh tăng có thể gợi ý send lag.

**Giới hạn rất quan trọng:**

- Nếu WAL reader **bị chặn trước khi enqueue** samples mới, `highest_timestamp_seconds` có thể đứng yên trong khi WAL writer tiếp tục; chênh lệch ở trên **không biểu diễn backlog đang nằm ngoài queue**.
- Nếu receiver chưa từng nhận sample, timestamp sent có thể là 0; biểu thức cho một số khổng lồ, cần xử lý riêng “not initialized”.
- Nếu source metrics có timestamps cũ/đến tương lai, khoảng chênh không luôn bằng latency từ scrape đến receiver.
- Phải đối chiếu cùng **labelset remote queue**; không lấy timestamp của A trừ B.

Để tìm mức **freshness so với đồng hồ hiện tại**, có thể xem:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Nhưng query này **báo stale giả khi hệ thống không còn samples mới**, hoặc samples dùng timestamp cũ. Chỉ dùng khi biết có dữ liệu đầu vào liên tục và đã xử lý trường hợp timestamp 0.

### 17.2. Batch latency trung bình

```promql
rate(
  prometheus_remote_storage_sent_batch_duration_seconds_sum[5m]
)
/
rate(
  prometheus_remote_storage_sent_batch_duration_seconds_count[5m]
)
```

Đơn vị seconds/batch theo số lần gửi được quan sát. Nếu denominator là 0 (chưa có sends), kết quả không đại diện cho latency bình thường. Để xem p95 với classic histogram buckets:

```promql
histogram_quantile(
  0.95,
  sum by (remote_name, le) (
    rate(
      prometheus_remote_storage_sent_batch_duration_seconds_bucket[5m]
    )
  )
)
```

Chỉ dùng công thức classic `_bucket` nếu server export buckets; nếu metric được export dạng native histogram thì phải dùng cấu trúc/hàm phù hợp. Quan sát bộ nhãn thật để không gộp lẫn các destinations.

### 17.3. Egress compressed bytes/s

```promql
rate(prometheus_remote_storage_bytes_total[5m])
```

Đơn vị bytes/s theo cách sender ghi nhận; **không phải** tổng network bytes trên dây bao gồm toàn bộ HTTP/TLS headers và retries theo mọi tình huống. Với Remote Write 2.0, metadata có thể được tính cùng data bytes; luôn đọc `HELP` của metric trên version thực tế.

## 18. Chẩn đoán theo từng chặng, không chỉ nhìn remote dashboard

Một đường remote write khỏe cần **có mẫu nguồn, có WAL, reader đọc kịp, queue không kẹt, requests được nhận, backend truy vấn được dữ liệu**. Vì thế kiểm tra lần lượt:

### Chặng 1 — Samples có vào Prometheus Server không?

```promql
up{job="application"}
```

```promql
rate(
  prometheus_tsdb_head_samples_appended_total[5m]
)
```

Xác nhận scrape thành công và TSDB append được samples. Nếu `up=0` hoặc series đích không xuất hiện, đây có thể là **scrape/discovery/relabeling failure**, không phải remote-write queue.

### Chặng 2 — Lọc remote có làm mất series?

Xem `global.external_labels` và `write_relabel_configs`. Một series có thể truy vấn được cục bộ nhưng không được đẩy vì remote write chỉ giữ `environment="production"` còn exporter không có label này. Nếu có:

```promql
rate(prometheus_remote_storage_samples_dropped_total[5m])
```

kiểm tra nhãn `reason` của các samples bị drop và so với filter policy.

### Chặng 3 — WAL watcher theo kịp writer?

So `prometheus_wal_watcher_current_segment` với `prometheus_tsdb_wal_segment_current` khi metrics tồn tại, đồng thời xem `samples_pending` và `enqueue_retries_total`.

**Nếu watcher chậm nhưng queue pending không cao**, có thể có vấn đề đọc WAL, label cache, reload hoặc các giai đoạn trước enqueue; không kết luận receiver tự nhiên khỏe.

### Chặng 4 — Shards có xả queue không?

```promql
prometheus_remote_storage_samples_pending
```

```promql
prometheus_remote_storage_shards
```

```promql
prometheus_remote_storage_shards_desired
```

Nếu pending tăng lâu, so sent throughput và lỗi HTTP. Nếu shards desired cao hơn max, có thể thiếu parallelism; nếu cùng lúc retry/throttling cao, tăng shard count có thể **làm receiver tệ hơn**.

### Chặng 5 — Requests thành công hay retry/fail?

```promql
rate(prometheus_remote_storage_samples_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
increase(prometheus_remote_storage_samples_failed_total[15m])
```

Đối chiếu logs sender và access logs/metrics receiver để phân biệt HTTP 429, 5xx, 401/403 hoặc 400 invalid samples. **Đừng chỉ xem `samples_total` tăng** rồi kết luận receiver đã có tất cả series; có thể chỉ một phần các samples đang đi được.

### Chặng 6 — Receiver có thể query dữ liệu được chưa?

Trên **backend đọc riêng của receiver**, query một metric kiểm thử có định danh ổn định theo đúng tenant/namespace. Ví dụ:

```promql
up{job="prometheus",cluster="learning-lab"}
```

Mẫu chỉ mang nhãn `cluster` nếu external labels đã đi cùng, không bị `write_relabel_configs` drop, và backend giữ được nhãn đó. Một query trả rỗng có thể do **tenant header/query tenant sai, ingest delay, rules/retention/relabeling**; phải xác minh cả request acceptance và datasource đang đọc.

**Tiêu chí end-to-end:** thấy sample với labels/timestamp đúng ở receiver, độ trễ trong SLO cho phép, và không có failed/dropped ngoài chính sách.

## 19. Bộ bằng chứng vận hành

| Chặng | Dấu hiệu khỏe | Khi bất thường, hỏi gì |
|---|---|---|
| Scrape và append | `up`/append rate phù hợp baseline | Target/relabel/TSDB local có lỗi không? |
| WAL writer | Đang append và quay segment hợp lý | Disk đầy, IO chậm, WAL replay? |
| WAL watcher | Đọc gần writer, không tụt segment liên tục | Bị queue block? Worker reader có lỗi? |
| Label cache | Cardinality/churn phù hợp | Có nhãn động, OOM hay eviction/reload? |
| Queue | Pending dao động và được xả | Đầy một shard? `enqueue_retries_total` tăng? |
| Shards | Desired/current/max không bị chặn lâu | Receiver có đủ capacity không? |
| Batch | Latency/batch size bình thường | Deadline, network, remote_timeout? |
| HTTP sender | Retry thấp, permanent failure gần 0 | 429, 5xx, 400, TLS/auth? |
| Receiver | Đã tiếp nhận samples đúng | Tenant/labels/quotas/ingestion backlog? |
| Freshness | Remote nhận samples gần thời gian thật | Timestamp gốc cũ, WAL lag hay query delay? |

**Đừng gom tất cả thành một “remote write health = 1” duy nhất**. Một API HTTP 200 từ receiver chỉ chứng minh một tầng; một bộ warning từ sender có thể cho thấy phần dữ liệu bị lọc hoặc mất dù receiver vẫn nhận một số batches.

## 20. Resharding: thay đổi số shards trong khi đang gửi

Queue manager có thể tăng/giảm số shards khi workload thay đổi. Điều đó có liên quan tới:

- **Series-to-shard mapping:** nếu số shards thay đổi, series có thể được ánh xạ sang shard khác cho các samples tương lai.
- **Per-series order:** các requests cũ phải được xử lý/drain phù hợp trước khi gửi phần tiếp theo trên shard mapping mới.
- **Temporary memory/latency:** trong quá trình chuyển đổi, queues/buffers đang hoạt động có thể làm throughput dao động.
- **Queue restart sau reload:** một thay đổi `remote_write` có thể khiến queue manager bị khởi tạo lại theo cơ chế config reload; cần kiểm tra logs và các đích thực tế.

**Sai lầm:** thấy `shards` giảm hoặc đổi liên tục rồi cố khóa `min_shards=max_shards=50` cho “ổn định”. Điều đó có thể tăng memory và request rate không cần thiết; trước tiên xác minh **số shards desired, incoming/s, outbound/s và batch duration**.

### 20.1. Một cảnh báo về đổi `max_shards` khi backend đang overload

Giả sử remote có 80% requests trả 429. Nếu tăng `max_shards: 20 → 60`:

1. Sender có thể tạo thêm nhiều concurrent requests.
2. Receiver vốn quá tải có thể càng trả nhiều 429.
3. Retry/backoff tăng và queue không được xả bền vững.
4. Memory buffers tăng theo shards.

**Hướng đúng:** kiểm tra **throttle/quota** tại receiver trước. Nếu receiver có headroom và concurrency cap sender thực sự là bottleneck thì mới tăng `max_shards` sau benchmark.

## 21. Timeout và lỗi network

`remote_timeout` thuộc từng remote-write endpoint và kiểm soát deadline của request tới receiver:

```yaml
remote_write:
  - name: central
    url: https://metrics.example.internal/api/v1/push
    remote_timeout: 30s
```

Không nhầm `remote_timeout` với:

- `scrape_timeout`: thời hạn Prometheus chờ exporter trả metrics.
- `--query.timeout`: giới hạn thực thi PromQL.
- `batch_send_deadline`: mốc flush một batch chưa đầy.
- `min_backoff`/`max_backoff`: khoảng nghỉ giữa các retries.
- Reverse proxy/server timeout hoặc `Retry-After`/rate limits theo receiver.

### 21.1. Timeout dài không đồng nghĩa ít mất samples

Nếu receiver không phản hồi, mỗi request có thể giữ shard bận tới lúc timeout; backlog tăng. Tăng `remote_timeout` lên vài phút có thể khiến concurrency bị chiếm lâu hơn mà không nâng khả năng xử lý. Ngược lại, timeout quá ngắn có thể làm những batches hợp lệ liên tục bị retry khi backend có latency cao.

**Đo thời gian batch thực tế**, read/write timeouts ở gateway, receiver processing time và network RTT; chọn mức cân bằng, không để sender vô thời hạn chờ một request.

### 21.2. DNS, TLS và quyền truy cập

| Lỗi | Bằng chứng | Kiểm tra |
|---|---|---|
| DNS không phân giải | Log name resolution failure | DNS từ **host/pod sender** |
| Connection refused | Socket không listen, sai port | Receiver service, ingress, NetworkPolicy |
| TLS cert invalid | x509/hostname/unknown CA | CA bundle, cert SAN/expiry, SNI |
| HTTP 401/403 | Unauthorized/forbidden | Bearer secret/tenant token, RBAC |
| HTTP 404 | Không có route write | Endpoint path/ingress rewrite |
| HTTP 415 | Schema/encoding không khớp | Remote-Write 1 vs 2 content type |
| HTTP 429 | Receiver throttling | Quota/ingest capacity/Retry policy |
| HTTP 5xx | Receiver/gateway overload/error | Server logs, availability, capacity |

Không tắt TLS certificate verification bằng `insecure_skip_verify: true` để “thử nhanh” trên production. Không paste tokens vào curl arguments/logs shell history.

## 22. Bảo mật và danh tính dữ liệu ở receiver

Một remote-write request có thể chứa **labels, metric metadata, exemplars và các giá trị vận hành có thể nhạy cảm**. Bảo vệ:

1. HTTPS/mTLS hoặc cơ chế auth được backend hỗ trợ.
2. Token từ file/secret manager (`authorization.credentials_file`) thay vì plaintext hardcoded.
3. Tenant isolation ở receiver; đừng giả định token của tenant A có thể đọc tenant B.
4. Egress policy/DNS pinning hợp lý; hạn chế endpoint thành nguồn exfiltration.
5. Không đưa PII vào label values và exemplars thiếu kiểm soát.
6. Quản lý `external_labels` để tránh va chạm cluster/replica/tenant identities.
7. Truy cập receiver/query API với least privilege và audit logs.

### 22.1. Config remote write dùng secret

```yaml
remote_write:
  - name: production-central
    url: https://metrics.example.internal/api/v1/push
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/pki/ca.crt
    remote_timeout: 30s
```

Đây là config **điển hình có điều kiện**: receiver/proxy phải xác thực Bearer token và cung cấp certificate chain tin cậy. Nếu backend yêu cầu basic auth, mTLS, SigV4 hoặc tenant header, dùng đúng cơ chế tương ứng trong tài liệu backend; không thêm nhiều auth methods xung đột.

## 23. Server mode, Agent mode và remote write

| Khía cạnh | Prometheus Server mode | Prometheus Agent mode |
|---|---|---|
| Scrape targets | Có | Có |
| Remote write | Có | Trọng tâm của chế độ |
| TSDB local queryable Head/blocks | Có | Không theo mô hình Server; Agent dùng WAL/log để chuyển tiếp |
| Local PromQL/alerting rules | Có | Không cung cấp theo mô hình Server |
| Nơi người dùng query dữ liệu | Prometheus Server hoặc remote layer | Remote backend |
| WAL backlog/rủi ro outage | Có | Có, nhưng cơ chế Agent có các tùy chọn/giới hạn riêng |

**Không lấy mô tả WAL replay của Server mode rồi áp nguyên xi cho Agent mode.** Agent mode có định dạng/retention WAL tối ưu cho remote write; phải tra tài liệu phiên bản Agent về `agent wal` và quản trị dữ liệu khi receiver down.

### 23.1. Remote write không phải long-term query layer

Remote write truyền samples đến receiver; việc query từ Grafana có thể dùng **endpoint backend** riêng (Mimir/Thanos/managed service). Nó không mặc định chuyển query PromQL của Server sang receiver. Một dashboard ở local Prometheus và một dashboard ở remote backend có thể khác nhau khi backlog, relabeling/tenancy hoặc retention khác.

## 24. Khi nào nên điều chỉnh tham số nào?

| Quan sát | Ưu tiên điều tra | Cân nhắc điều chỉnh |
|---|---|---|
| Batch quá nhỏ, HTTP requests/s cao, receiver khỏe | Batch size thực và `batch_send_deadline` | Tăng deadline hoặc `max_samples_per_send` có kiểm chứng |
| Shards desired cao hơn max, receiver còn capacity | Concurrency/latency và network | Tăng `max_shards` từng bước, kiểm tra RAM |
| Shards gần max, receiver trả 429 | Quota/receiver overload | **Không tăng shards trước**; giảm rate hoặc nâng quota receiver |
| Queue thường xuyên đầy ngắn hạn, receiver bắt kịp sau burst | Burst pattern, `enqueue_retries_total` | Tăng `capacity` trong giới hạn RAM |
| Queue đầy liên tục, reader lag tăng | Outbound < incoming | Sửa bottleneck bền vững; buffer không giải quyết |
| Retry dày vì lỗi mạng tạm | Backoff/network health | Điều chỉnh `min_backoff`/`max_backoff` có benchmark |
| Permanent failed samples tăng | HTTP 4xx, labels/timestamps/schema | Sửa **nguyên nhân**; retry không giúp |
| Dropped do sample_age_limit | Chính sách chấp nhận mất samples cũ | Tăng/loại age cap chỉ khi hiểu WAL/receiver constraints |
| RAM cao do label cache/churn | Cardinality labels, dynamic IDs | Sửa instrumentation; không chỉ giảm batch buffer |
| V2 2xx nhưng data rỗng | Receiver v1 nuốt schema hoặc tenant sai | Kiểm tra Written headers, content-type, receiver compatibility |
| Data missing sau outage dài | WAL records đã bị compact | Xác minh lỗ dữ liệu, lập kế hoạch backfill có kiểm soát |
| Send throughput giảm sau reload | Queue managers restart/reshard | Xem reload logs, replay/queue stats, config diff |

### 24.1. Thứ tự thay đổi an toàn

1. Lưu baseline **per destination**: samples/s, pending, shards, retries, batch latency, RSS và receiver ingest.
2. Xác định bottleneck: sender CPU/RAM/network, receiver capacity, auth/TLS hay dữ liệu invalid.
3. Thay **một tham số** hoặc một nhóm phụ thuộc được lập kế hoạch (ví dụ max_shards đi cùng RAM cap).
4. Chạy canary/khung tải thực và so dữ liệu trước/sau.
5. Theo dõi thêm giai đoạn reshard/reload, không đánh giá ngay một phút đầu như steady state.
6. Rollback nếu backlog, failed samples, latency hoặc receiver 429/5xx xấu hơn.
7. Tài liệu hóa impact lên freshness/retention/cost của endpoint đó.

## 25. Bài thực hành A — dựng đường gửi end-to-end trong lab

**Mục tiêu:** xác nhận **Prometheus A scrape + append → remote-write WAL queue → Prometheus B receiver → query ở B**. Đây là lab lưu lượng nhỏ, không phải kiến trúc đề xuất cho production.

### 25.1. Chuẩn bị

- Hai Prometheus processes A và B với **TSDB paths tách biệt**.
- Hai cổng khác nhau, ví dụ A :9090 và B :9091.
- Receiver B đã bật `--web.enable-remote-write-receiver`, chỉ mở trong mạng lab.
- A có `remote_write` chỉ tới B và `name` rõ ràng.
- Không có token/tenant/quota production liên quan.
- Biết rõ `localhost` chỉ hợp lệ khi thật sự chạy cùng host; trong Docker/Kubernetes cần dùng service DNS.

### 25.2. File A — scrape chính nó và gửi cho B

```yaml
# prometheus-a.yml — cấu hình học tập, chỉ dùng trong lab.
global:
  scrape_interval: 5s
  external_labels:
    cluster: remote-write-lab
    replica: a

scrape_configs:
  - job_name: prometheus-a
    static_configs:
      - targets: [127.0.0.1:9090]

remote_write:
  - name: lab-to-b
    url: http://127.0.0.1:9091/api/v1/write
    queue_config:
      min_shards: 1
      max_shards: 2
      capacity: 1000
      max_samples_per_send: 200
      batch_send_deadline: 2s
```

### 25.3. File B — receiver chỉ để test

```yaml
# prometheus-b.yml — không có remote_write để tránh tạo vòng gửi.
global:
  scrape_interval: 15s

scrape_configs: []
```

### 25.4. Lệnh mẫu

```bash
promtool check config /etc/prometheus/prometheus-a.yml
promtool check config /etc/prometheus/prometheus-b.yml

# Hai tiến trình chạy độc lập trong lab. Có thể chạy bằng hai terminal.
prometheus \
  --config.file=/etc/prometheus/prometheus-b.yml \
  --storage.tsdb.path=/tmp/remote-write-lab-b \
  --web.listen-address=127.0.0.1:9091 \
  --web.enable-remote-write-receiver

# Terminal khác:
prometheus \
  --config.file=/etc/prometheus/prometheus-a.yml \
  --storage.tsdb.path=/tmp/remote-write-lab-a \
  --web.listen-address=127.0.0.1:9090
```

**Điều kiện quan trọng:** chỉ chạy trên lab có filesystem/ports rõ ràng; nếu paths chưa tồn tại, mount/config phải được chuẩn bị trước. Không dùng `/tmp` cho production và không cho các tiến trình cùng dùng một TSDB directory.

### 25.5. Các bước xác minh

1. Query `http://127.0.0.1:9090/api/v1/query?query=up` tại A: thấy target self-scrape.
2. Query `http://127.0.0.1:9090/metrics` để tìm `prometheus_remote_storage_samples_pending`, `samples_total` và `shards`.
3. Kiểm tra readiness B: `GET http://127.0.0.1:9091/-/ready`.
4. Query tại **B**:

   ```promql
   up{job="prometheus-a",cluster="remote-write-lab"}
   ```

5. Đối chiếu timestamp/value của `up` tại A và B. Vì có queue/batch delay, không đòi tất cả timestamps xuất hiện đồng thời ngay giây đầu.
6. Quan sát `samples_pending` của A: thường dao động nhỏ quanh việc gom batch nếu receiver khỏe.
7. Dừng lab và thu hồi dữ liệu/ports theo quy trình an toàn của môi trường; không mở receiver ra mạng công cộng.

**Tiêu chí đạt:** A đang tạo samples; queue của A gửi thành công; B có thể query những series đúng nhãn và thời gian, không chỉ trả HTTP 200 trên readiness.

## 26. Bài thực hành B — tính số shards, batches và backlog

### Dữ kiện

```text
Incoming rate (R):       72.000 samples/s
Average batch size (B):   1.800 samples/request
Average request latency:  0,30s
Current shards:           8
capacity/shard:           10.000 samples
max_samples_per_send:      2.000 samples
Receiver max sustainable: 65.000 samples/s
```

### Câu 1 — Số HTTP requests/giây tối thiểu

```text
R / B = 72.000 / 1.800 = 40 requests/s
```

Đây là **40 request/s giả định** nếu tất cả batches thực có average size 1.800. Metadata/exemplars/other payload và không đều tải sẽ làm thực tế khác.

### Câu 2 — Throughput lý tưởng của một shard

```text
B / latency = 1.800 / 0,30 = 6.000 samples/s mỗi shard.
8 shards lý tưởng = 8 × 6.000 = 48.000 samples/s.
Số shards lý tưởng để theo kịp R = ceil(72.000 / 6.000) = 12.
```

**Nhưng** receiver chỉ xử lý bền vững 65.000 samples/s. Dù tăng 8 → 12 shards, tổng throughput thực vẫn có thể bị chặn ở **65.000**, thậm chí làm 429/latency tăng. Không giải quyết được backlog bền vững nếu receiver không tăng capacity hoặc incoming không giảm.

### Câu 3 — Backlog tăng bao nhiêu?

```text
Net backlog growth ≥ 72.000 - 65.000 = 7.000 samples/s.
Sau 10 phút: 7.000 × 600 = 4.200.000 samples.
```

Giả định đã tối ưu sender đạt hết năng lực 65.000/s của receiver. Với 8 shards hiện tại chỉ đạt 48.000/s theo mô hình lý tưởng, backlog có thể tăng **24.000/s** trước khi cân nhắc bottlenecks khác.

### Câu 4 — Queue buffer toàn bộ hiện có?

```text
8 shards × 10.000 samples/shard = 80.000 samples queue capacity.
Nếu 24.000 samples/s không được xả: 80.000 / 24.000 ≈ 3,33 giây.
```

**Đây chỉ là bài toán “buffer trống ban đầu, không có send”**; thực tế nhiều shard gửi liên tục và samples phân bố không đều, nên một shard có thể đầy trước dù tổng capacity chưa đầy.

### Câu 5 — Nếu sửa `max_shards: 8 → 50`?

Nhu cầu buffer comparison ở max shards:

```text
50 × (capacity + max_samples_per_send)
= 50 × (10.000 + 2.000)
= 600.000 sample/buffer units
```

Không được quy trực tiếp thành 600.000 bytes. Tăng shard count còn tăng concurrent requests và có thể làm receiver overload. **Đáp án tốt:** điều tra và nâng năng lực receiver/giảm input; chỉ tăng shard count có benchmark khi receiver thật sự còn headroom.

## 27. Bài thực hành C — mô phỏng outage và recovery theo lý thuyết

**Không được cố ý ngắt remote-write production chỉ để thử bài học.** Trong lab A→B của mục 25, có thể chủ động dừng **B** trong khoảng rất ngắn, theo dõi:

1. A vẫn scrape/append cục bộ hay không?
2. `prometheus_remote_storage_samples_retried_total` có tăng không?
3. `prometheus_remote_storage_samples_pending` tăng rồi chạm giới hạn không?
4. `prometheus_remote_storage_enqueue_retries_total` có tăng không?
5. Nếu WAL reader bị chặn, `queue_highest_timestamp_seconds` có thể đứng yên trong khi local WAL tiếp tục tăng không?
6. Khởi động lại B: pending giảm và B nhận dữ liệu ra sao?
7. Receiver B có thiếu những samples cuối lúc outage không, hay tất cả vẫn trong cửa sổ WAL phục hồi?

**Giữ outage ngắn và giới hạn tải**. Không kéo dài tới khi WAL compaction gây mất dữ liệu để “chứng minh 2 giờ”; phân tích phần rủi ro dài hạn bằng sơ đồ ở mục 12.

### 27.1. Kịch bản bài toán phục hồi

```text
Local ingest:    20.000 samples/s
Remote outage:   8 phút
Backlog lý tưởng: 20.000 × 480 = 9.600.000 samples

Sau hồi phục:
Remote sustainable send: 40.000 samples/s
New incoming:            20.000 samples/s
Net catch-up:            20.000 samples/s
Ideal drain time:        9.600.000 / 20.000 = 480s = 8 phút
```

Đây là ước lượng tối ưu **nếu không có sample drops, WAL vẫn giữ đủ records, sender đạt throughput và receiver chấp nhận tất cả**. Một số sample timestamps có thể cũ hoặc receiver có giới hạn out-of-order/retention; khi đó gửi 2xx không chứng minh ingest đầy đủ trong mọi trường hợp.

### 27.2. Điều gì xảy ra nếu outage kéo dài?

Với WAL compaction/retention, backlog có thể mất phần records cũ. Local TSDB vẫn có thể query lịch sử đó, nhưng **remote write không tự backfill từ blocks**. Khi receiver hồi phục, kiểm tra:

- Khoảng timestamps trong receiver có gaps không?
- Sender đã báo `samples_dropped_total`, permanent failures hoặc WAL-read problems không?
- Có cần quy trình backfill theo công cụ/vendor hỗ trợ không?
- Quá trình backfill có làm duplicate/out-of-order không?

Không dùng cách “tăng `sample_age_limit` lên 30d” rồi cho rằng đủ WAL để replay 30 ngày; age limit và WAL retention là hai điều kiện khác nhau.

## 28. Bài thực hành D — nhận diện protocol mismatch

### Kịch bản

Sender A đổi cấu hình:

```yaml
protobuf_message: io.prometheus.write.v2.Request
```

nhưng receiver B chỉ hỗ trợ request format `prometheus.WriteRequest` của 1.0.

### Điều cần kiểm tra

1. Receiver có trả `415 Unsupported Media Type` hoặc `400 Bad Request` không?
2. Nếu trả 2xx, receiver có thật sự đọc được samples không? Kiểm tra query backend.
3. Có các `X-Prometheus-Remote-Write-*-Written` headers theo spec 2.0 không?
4. Sender có tăng `samples_failed_total`/`samples_retried_total` không?
5. Cần **khôi phục `protobuf_message: prometheus.WriteRequest`** cho tương thích hay nâng receiver?
6. Với native histograms, receiver hỗ trợ loại sample/schema nào? Có cần thay cấu hình gửi/metadata không?

### Đáp án

- **Chính xác nhất:** dùng định dạng mà receiver công bố hỗ trợ; thử canary và query kết quả từ receiver.
- HTTP 2xx đơn độc không đủ chứng minh toàn bộ payload 2.0 đã được xử lý.
- Spec 2.0 có headers Written để giúp xác minh receiver **chấp nhận** bao nhiêu float/histogram/exemplar samples; có ngoại lệ cho `202 Accepted` từ receiver bất đồng bộ.
- Không suy “remote write hỏng mạng” khi lỗi đến từ **protobuf schema/content type**.
- Không dùng `retry_on_http_429` để sửa HTTP 415 hoặc 400.

## 29. Bài thực hành E — phân tích quyết định tuning

Trong năm trường hợp sau, chọn việc cần làm **trước tiên**, không chọn tăng mọi tham số:

| Quan sát | Câu trả lời ưu tiên |
|---|---|
| `samples_pending` tăng, `shards_desired > shards_max`, receiver latency ổn, 429≈0 | Thử tăng `max_shards` từng bước và đo RAM/receiver throughput |
| `samples_pending` tăng, receiver trả 429 dày, shards gần max | Tìm nguyên nhân/quota phía receiver, giảm áp lực; không tăng shards trước |
| Pending thường nhấp nhô do burst ngắn nhưng sender xả hết ngay | Có thể tăng `capacity` vừa phải, đo memory |
| Batch 100 samples gửi mỗi giây qua mạng latency cao | Đánh giá tăng `batch_send_deadline`/`max_samples_per_send` nếu không vi phạm freshness SLO |
| `samples_failed_total` tăng cùng HTTP 400 out-of-order | Sửa timestamps/labels/receiver constraints, không retry mù |

**Giải thích bổ sung:** “desired > max” là một dấu hiệu, nhưng không chứng minh receiver còn năng lực. Quan sát metrics sender/receiver **cùng thời gian** và thử thay đổi từng bước.

## 30. Sự cố thực tế: phân biệt ba nơi backlog có thể xuất hiện

### 30.1. Case A — backlog trong shard queues

```text
samples_pending tăng
enqueue_retries_total tăng
queue_highest_sent_timestamp_seconds đứng yên hoặc tiến chậm
HTTP sends lỗi/receiver chậm
```

**Nguyên nhân có thể:** buffer đầy vì outbound chậm. **Hành động:** xem retry codes, batch latency, receiver capacity; chỉ tăng `capacity` khi cần hấp thụ burst ngắn.

### 30.2. Case B — backlog đã ở WAL nhưng chưa enqueue

```text
WAL writer segment tiếp tục tăng
WAL watcher current segment tụt lại
samples_pending không tăng thêm vì queue đã đầy
```

**Nguyên nhân có thể:** queue manager bị backpressure, reader dừng. **Hành động:** ưu tiên khôi phục outbound và theo dõi nguy cơ WAL compaction; đừng kết luận “pending không tăng ⇒ hết backlog”.

### 30.3. Case C — receiver đã chấp nhận nhưng query còn trễ

```text
Sender samples_total tăng và pending gần 0
Receiver HTTP 2xx
Grafana/query trên backend chưa thấy sample mới
```

**Nguyên nhân có thể:** backend ingestion/query pipeline asynchronous, tenant khác, cache, retention hoặc label filtering. **Hành động:** theo dõi receiver ingest lag, đúng tenant/query path, đối chiếu labels và timestamps.

**Không quy cả ba case thành “remote write queue lag” rồi tăng max_shards**. Mỗi vị trí cần bằng chứng và giải pháp khác.

## 31. Bảng troubleshooting cho WAL, queue, shard và batch

| Triệu chứng | Giả thuyết cần xác minh | Bằng chứng/cách xử lý đầu tiên |
|---|---|---|
| Không có metric remote storage | Chưa cấu hình remote write, chưa có queue, selector sai | Xem config/reload logs và `/metrics` của đúng sender |
| Local `up` tốt, receiver không có metrics | Lọc `write_relabel_configs`, auth/path sai, queue chưa gửi | So source labelsets, remote queue, receiver API |
| `samples_pending` tăng liên tục | Outbound throughput nhỏ hơn incoming | So `samples_total` rate, retry, batch duration |
| Pending đứng ở ngưỡng nhưng WAL lag tăng | Một shard đầy chặn WAL reader | `enqueue_retries_total`, watcher segment |
| `shards_desired` vượt `shards_max` | Concurrency limit có thể bóp throughput | Chỉ tăng sau khi receiver có headroom |
| Shards max nhưng 429 tăng | Receiver throttle/quota | Điều tra receiver quotas, không tăng concurrency trước |
| HTTP 5xx liên tục | Receiver/backend mất khả dụng | Retry/backoff, capacity, incident response |
| HTTP 401/403 | Token hoặc tenant auth sai | Secrets, auth method, quyền receiver |
| HTTP 400 out-of-order | Timestamp/labelset/trùng samples không hợp lệ | So source timestamps và receiver ordering policy |
| HTTP 404 | `url` path sai | Route, ingress path rewrite |
| HTTP 415 khi bật v2 | Receiver không hỗ trợ proto/encoding mới | Content type/schema, rollback v1 hoặc nâng receiver |
| Network/TLS timeout | DNS/CA/firewall/proxy/listener | Test từ đúng sender namespace và receiver logs |
| `samples_failed_total` tăng | Permanent send failures | Sửa nguyên nhân, kiểm tra gaps tại receiver |
| `samples_dropped_total{reason="..."}` tăng | Relabel, age cap hoặc ref mapping problem | Xem `reason` thực và filter/labels |
| Chỉ số sent tăng mà dữ liệu thiếu | Receiver async ingest, tenant/query sai, filter | Cross-check timestamp/labels/query receiver |
| Receiver outage kéo dài nhiều giờ | WAL records chưa gửi có thể bị compact | Đánh giá gaps, backfill theo quy trình |
| Chỉ samples_pending thấp, RAM tăng cao | Series cache/churn, query/mmap, buffers | Head series/churn, Go heap, RSS |
| Reload config xong samples/s giảm | Queue restart/reshard, auth/url mới | Diff config, restart logs, monitor backlog |
| Một remote destination lỗi, destination khác tốt | Mỗi queue có config/receiver riêng | Phân tách metrics theo `remote_name` |
| `batch_send_deadline` quá ngắn | Nhiều small batches, HTTP overhead | Đo batch size, latency, request rate |
| `max_samples_per_send` quá cao | Large request/413/timeout/receiver limits | Kiểm tra receiver max request size và reduce batch |
| CPU cao dù queue không pending | Protobuf encode/compression, labels, churn | Profiling có kiểm soát, network bytes, cardinality |
| WAL disk tăng bất thường | Ingest cao, compaction/checkpoint chậm | Local TSDB metrics, disk I/O; không xóa WAL thủ công |

### 31.1. Thứ tự triage khi remote storage bị thiếu dữ liệu

1. Xác định **sender và remote destination** cụ thể: config `name`, URL, labels `remote_name`/`url`.
2. Xác nhận **mẫu có trong local TSDB** tại timestamp cần kiểm tra.
3. Kiểm tra **write relabeling** và external labels có loại/thay series không.
4. Xem **WAL watcher/read lag** so với writer và logs queue.
5. Xem **pending, enqueue retries, shards desired/current/max**.
6. Xem **samples total/retried/failed/dropped** và mã lỗi HTTP.
7. Xem **batch duration/bytes, CPU/RAM/network** phía sender.
8. Kiểm tra **receiver ingestion/quota/tenant** và query sample cụ thể.
9. Nếu đã quá WAL retention window, xác nhận gaps và lên kế hoạch backfill.
10. Chỉ sau khi có bằng chứng bottleneck mới thay `capacity`/`max_shards`/`batch`/`backoff`.

## 32. Cảnh báo vận hành: đặt theo baseline và SLO

Các rule sau **chỉ là ví dụ**, không phải thresholds đúng cho mọi hệ. Kiểm tra metrics có tồn tại trên version của bạn, và tách các destinations theo labels.

### 32.1. Permanent remote-write failures

```yaml
groups:
  - name: remote-write-health
    interval: 1m
    rules:
      - alert: PrometheusRemoteWriteSamplesFailed
        expr: |
          increase(
            prometheus_remote_storage_samples_failed_total[10m]
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Remote write gửi mẫu thất bại vĩnh viễn"
          description: "Xem remote_name/url, receiver HTTP 4xx, payload và timestamps."
```

**Lưu ý:** biểu thức tăng trên cửa sổ 10 phút, `for: 5m` yêu cầu giá trị truy vấn tiếp tục dương theo từng lần đánh giá. Nó không ngăn hoàn toàn false positives khi Counter reset/restart; kiểm tra alert source availability.

### 32.2. Backlog pending kéo dài (ngưỡng minh họa)

```yaml
- alert: PrometheusRemoteWriteQueueBackedUp
  expr: |
    prometheus_remote_storage_samples_pending > 100000
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Hàng đợi remote write của {{ $labels.remote_name }} tồn đọng"
    description: "Pending cao; kiểm tra shard capacity, WAL lag và HTTP errors."
```

**Ngưỡng 100.000 là ví dụ**, có thể vô nghĩa với queue tổng buffer nhỏ hơn 100.000 hoặc receiver rất lớn. Chọn threshold theo lượng ingest, số shards và freshness SLO; kiểm tra `pending` có thể đứng yên khi WAL reader bị block.

### 32.3. Thời gian chưa gửi tăng (điều kiện được khởi tạo)

```promql
(
  prometheus_remote_storage_queue_highest_timestamp_seconds
    -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds
) > 120
and
prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
```

Biểu thức cho **chênh timestamps của mẫu enqueued/sent >120 giây**, khi sent timestamp đã được khởi tạo. Nó **không thấy phần WAL chưa enqueue**; cần thêm WAL watcher metrics và receiver coverage. Hãy giữ đúng labelsets khi dùng toán tử vector binary.

### 32.4. Receiver outage và missing metrics

Khi Prometheus Server mất hoàn toàn, nó không thể tự đánh giá những rule phía trên. Một hệ thống production có khả năng phát hiện sự cố đáng tin cần **giám sát từ ngoài**: Prometheus khác, blackbox checks, heartbeat/dead-man's switch hoặc monitor receiver độc lập.

**Không đổi mọi “No data” thành “0 pending”** trong Grafana; nếu sender `/metrics` không được scrape, các truy vấn remote write health rỗng cũng là tín hiệu cần điều tra.

## 33. Bộ câu hỏi tự kiểm tra

1. **Prometheus remote write lấy samples từ đâu?** Từ luồng local TSDB append được đọc thông qua WAL.
2. **Mỗi `remote_write` URL có chia sẻ toàn bộ một queue với URL khác không?** Không; mỗi cấu hình đích có queue manager riêng.
3. **Shard là một target hay một job?** Không; shard là luồng gửi có queue riêng, chứa samples của nhiều series.
4. **Vì sao cùng một series cần được gửi theo thứ tự?** Receiver thường yêu cầu timestamps không đảo; tránh out-of-order rejects.
5. **`capacity` giới hạn toàn bộ queue hay từng shard?** Từng shard.
6. **Nếu một shard đầy, WAL reader của destination có thể tiếp tục enqueue cho các shards khác vô hạn không?** Không; backpressure có thể block toàn bộ reader cho queue manager đó.
7. **`max_shards` là số shards đang chạy hay trần?** Trần; số chạy thực tế tự điều chỉnh.
8. **`max_samples_per_send=2000` nghĩa là mỗi HTTP POST chắc chắn có đủ 2.000 samples?** Không; deadline có thể flush batch chưa đầy.
9. **`batch_send_deadline` là timeout của HTTP request?** Không; `remote_timeout` xử lý deadline request.
10. **HTTP 429 luôn được retry theo mặc định không?** Không; xem `retry_on_http_429` và phiên bản.
11. **HTTP 400 invalid samples có nên retry vô hạn không?** Không; sửa dữ liệu/schema/timestamps.
12. **Khi receiver down 4 giờ, tăng buffer sau khi receiver hồi phục có bảo đảm lấy lại mọi samples không?** Không; WAL records có thể đã bị compact.
13. **Retention local 15 ngày có bảo đảm remote write replay 15 ngày không?** Không; WAL lifecycle khác blocks.
14. **`sample_age_limit=0s` có bảo đảm không bao giờ drop samples không?** Không; chỉ không đặt giới hạn tuổi riêng này.
15. **`samples_pending=0` có chắc không có lag từ WAL không?** Không; có thể chưa enqueue hoặc không còn dữ liệu mới.
16. **`samples_failed_total` và `samples_retried_total` có cùng nghĩa không?** Không; permanent failures khác recoverable retries.
17. **`write_relabel_configs` có xóa samples khỏi local TSDB không?** Không; chỉ lọc trước remote destination.
18. **Hai receivers A/B có thể nhận throughput khác nhau từ cùng sender không?** Có; queue/receiver policies và errors riêng.
19. **Bật Remote Write 2.0 trên sender có chắc receiver 1.0 đọc được không?** Không; cần compatibility và content type đúng.
20. **Vì sao 2xx ở v2 có thể cần kiểm tra Written headers?** Để xác minh receiver chấp nhận bao nhiêu samples/histograms/exemplars theo protocol.
21. **HTTP 202 bất đồng bộ có chứng minh dữ liệu đã query được chưa?** Chưa.
22. **Tăng `max_shards` khi receiver đang 429 liên tục là biện pháp đầu tiên đúng không?** Thường không; ưu tiên quota/capacity receiver.
23. **Tại sao high series churn làm remote-write RAM tăng?** Sender cần cache series IDs → labels và quản lý queue/chunk processing.
24. **Agent mode có cùng local queryable TSDB như Server mode không?** Không; Agent tối ưu scrape + remote write.
25. **Muốn kiểm tra end-to-end cần gì ngoài sender samples_total?** Query sample thực ở backend đúng tenant/labels/timestamp và xem receiver ingest.

## 34. Checklist vận hành trước khi thay đổi remote write

| Hạng mục | Tiêu chí đạt |
|---|---|
| Đích | URL/path thật được receiver công bố, config `name` duy nhất |
| Auth/TLS | Token/CA/tenant đúng, secrets không nằm trong Git/log |
| Protocol | Receiver hỗ trợ `protobuf_message` và content encoding/headers |
| Exposition | Samples có ở local TSDB trước khi remote write |
| Filtering | `write_relabel_configs` giữ đúng series cần gửi, external labels nhất quán |
| WAL | Reader đang theo kịp writer, không có backlog kéo dài |
| Capacity | `capacity` đủ cho bursts, không tiêu RAM quá mức |
| Shards | `min_shards`/`max_shards` phù hợp receiver headroom và RAM |
| Batch | `max_samples_per_send`, deadline phù hợp freshness và request limits |
| Retry | Backoff/HTTP 429 policy rõ, không retry 4xx sai |
| Timeout | `remote_timeout` đồng bộ receiver/gateway và quan sát latency |
| Sample age | `sample_age_limit` có chủ đích; hiểu khi nào drop data |
| Freshness | Timestamp sent gần kỳ vọng và receiver có samples đúng |
| Error metrics | Permanent failed/dropped/retry và queue lag được giám sát |
| Queue diagnostics | Pending, enqueue retry, desired/current/max shards |
| Buffer memory | Đã xem RAM/cache/churn khi tăng shards/capacity |
| Receiver load | Quota, latency, ingestion concurrency, out-of-order/retention |
| Reload | Có kế hoạch canary/rollback và theo dõi queue restart/reshard |
| Outage response | Runbook WAL window, đánh giá gaps và backfill có kiểm soát |
| Multi-destination | Theo dõi từng `remote_name`, không trộn queue metrics |
| HA | Phân biệt local replicas, external labels, duplicate/tenant policy |
| Query verification | Kiểm chứng samples ở đúng backend và datasource |
| Security | Không gửi nhãn PII/secret, egress giới hạn |
| Lab isolation | Không dùng receiver production cho failure injection |
| Documentation | Ghi version/config/baseline và kết quả thử nghiệm |

## 35. Những sai lầm hay gặp

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Remote write gửi từng sample bằng một HTTP POST.” | Shard **gom batches** rồi encode/compress POST |
| “Có một queue chung cho toàn bộ remote URLs.” | Mỗi destination có queue manager riêng |
| “Một shard tương ứng một metric name.” | Shard chứa nhiều series, bảo đảm per-series ordering |
| “Capacity là tổng buffer của mọi shards.” | Capacity tính **mỗi shard** |
| “Tăng max shards luôn tăng throughput.” | Receiver/network/CPU có trần, thêm shard có thể gây overload |
| “Batch deadline là timeout HTTP.” | `batch_send_deadline` khác `remote_timeout` |
| “Pending thấp chắc chắn không có WAL backlog.” | Reader có thể bị chặn trước enqueue |
| “WAL giữ mọi dữ liệu theo retention block.” | WAL bị checkpoint/compact theo lifecycle riêng |
| “4xx là lỗi tạm thời nên retry mọi lần.” | Đa số 4xx là lỗi không retry; 429 tùy policy |
| “Bật retry 429 là giải quyết được quota.” | Không; quota receiver vẫn giới hạn tốc độ |
| “HTTP 2xx bảo đảm data query ngay.” | Receiver có thể xử lý bất đồng bộ hoặc có query lag |
| “Remote Write 2.0 tự tương thích mọi v1 receiver.” | Phải kiểm tra schema/content type và Written headers |
| “write relabeling giảm RAM local TSDB.” | Nó chỉ lọc đường remote write, không giảm local ingest |
| “samples_total bằng số metric names.” | Đó là số sample send events, không phải series count |
| “Remote receiver là Prometheus Alerts API.” | Không; đó là một protocol write riêng |
| “Prometheus B dùng built-in receiver là cách ingest push scale lớn.” | Docs không khuyến nghị; chỉ phù hợp trường hợp có kiểm soát |

## 36. Tài liệu tham khảo chính thức

- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): **nguồn cốt lõi** về WAL → queues → shards → remote endpoint, backpressure, memory, backlog và tham số tuning.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `remote_write`, `queue_config`, `remote_timeout`, `protobuf_message`, auth/TLS, `write_relabel_configs`, exemplars/histograms.
- [Prometheus — Storage / Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/): vai trò của remote write, remote read, receiver và TSDB local.
- [Prometheus — Remote-Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): ordered samples per series, protobuf/Snappy HTTP POST, status codes, retries/backoff.
- [Prometheus — Remote-Write 2.0 specification (experimental)](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): `io.prometheus.write.v2.Request`, content negotiation, batch response counts, partial failures và protocol modes.
- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): WAL/remote-write pipeline khi dùng scrape-only agent.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): receiver `/api/v1/write` khi bật, query readback để xác minh end-to-end.
- [Prometheus — Prometheus command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--web.enable-remote-write-receiver`, TSDB/WAL/Agent mode flags theo phiên bản.
- [Prometheus — Internal architecture](https://github.com/prometheus/prometheus/blob/main/documentation/internal_architecture.md): queue manager theo mỗi cấu hình remote write và dynamic sharding.
- [Prometheus source — Remote queue manager](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go): triển khai, metrics sender và cơ chế shard/batch; cần đối chiếu source của phiên bản đang chạy.
- [Prometheus source — WAL watcher](https://github.com/prometheus/prometheus/blob/main/storage/remote/wal_watcher.go): đọc WAL và cấp dữ liệu cho queue manager.

**Ghi nhớ:** Remote write không đơn thuần là “Prometheus POST metrics đến backend”. **WAL watcher** đọc mẫu đã append, **queue manager** quản lý series/labels, **shards** cho phép gửi song song mà vẫn giữ thứ tự theo series, **batches** giảm chi phí HTTP và có deadline riêng. Khi outbound chậm, **shard queue đầy gây backpressure lên WAL reader**; lag có thể tăng vượt phạm vi WAL còn giữ và tạo **lỗ dữ liệu ở receiver**. Đọc cả pending **và** WAL progress, sent timestamps, retries/failures và receiver query results. Tối ưu đúng bottleneck; không tăng đồng thời capacity, shard count và batch size mà chưa đo memory và năng lực receiver.
