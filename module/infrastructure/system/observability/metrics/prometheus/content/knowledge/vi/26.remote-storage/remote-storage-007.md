# Theo dõi độ trễ, dữ liệu chờ và số mẫu gửi thất bại

## Mục tiêu bài học

Trong chương **Lưu trữ từ xa** của module **OBSERVABILITY_METRICS_PROMETHEUS**, sau khi Prometheus scrape các metrics, cập nhật TSDB và có thể chạy PromQL/recording/alerting rules, dữ liệu thường còn được gửi đến một hệ lưu trữ từ xa bằng `remote_write`. Một hệ thống có thể **scrape thành công tại chỗ nhưng remote_write bị chậm**, đang **tích hàng đợi**, **thử gửi lại nhiều lần**, hoặc đã **loại bỏ một số samples**. Nếu chỉ theo dõi `up` của Prometheus mà bỏ qua đường truyền từ WAL đến remote receiver, nhóm vận hành dễ tưởng rằng hệ quan sát đã đầy đủ dữ liệu.

Bài này tập trung vào ba câu hỏi trực tiếp của tiêu đề:

1. **Độ trễ (lag):** timestamp mới nhất đã được queue chấp nhận/gửi thành công cách xa dữ liệu đang tới bao nhiêu?
2. **Dữ liệu chờ (backlog):** bao nhiêu mẫu đang đợi trong các shard queues, WAL watcher có bị tụt sau ingestion không, và liệu có đủ tốc độ gửi để bắt kịp?
3. **Gửi thất bại (failure):** lỗi nào được retry, lỗi nào không thể phục hồi, mẫu nào bị drop do chính sách hoặc do sự cố, và remote receiver thực sự đã chấp nhận những gì?

Ngoài các câu hỏi này, người học sẽ biết phân biệt send latency với lag, nhận diện queue saturation, thiết kế dashboard/alerts, tính ngân sách phục hồi, đọc sự khác biệt giữa Remote Write 1.0 và 2.0, và xử lý sự cố mà không thay đổi dữ liệu hoặc cấu hình production một cách liều lĩnh.

Sau bài học, bạn có thể:

- Mô tả đường đi `scrape → WAL → WAL watcher → queue shards → batch HTTP → remote receiver`, gồm khi một shard đầy.
- Nhận diện các self-metrics `prometheus_remote_storage_*` và nhãn định danh destination (`remote_name`, `url` theo phiên bản).
- Viết PromQL đo lag từ `queue_highest_timestamp_seconds` và `queue_highest_sent_timestamp_seconds`, đồng thời hiểu giới hạn của cách lấy `time() - highest_sent_timestamp`.
- Theo dõi `samples_pending`, `enqueue_retries_total`, shard count, `shards_desired` và `shards_max`.
- Phân biệt `samples_failed_total`, `samples_retried_total` và `samples_dropped_total{reason=...}`; không gọi mọi retry là mất dữ liệu vĩnh viễn.
- Tính send throughput từ `samples_total`, HTTP batch latency qua `sent_batch_duration_seconds` và so tốc độ ingest để dự đoán backlog tăng hay giảm.
- Hiểu rủi ro giới hạn vòng đời WAL khi remote outage kéo dài; không hứa dữ liệu luôn an toàn chỉ vì Prometheus local còn đọc được.
- Dùng dashboard, alert rules, runbook và một lab read-only để xác định nguồn lỗi do sender, mạng, proxy, receiver, cấu hình queue hay write relabeling.
- Kiểm tra tương thích `protobuf_message` v1/v2 và ý nghĩa response headers về số samples/histograms/exemplars được receiver chấp nhận.
- Thiết kế chính sách an toàn cho secret, endpoint labels và việc tự giám sát sender khi remote_write đang lỗi.

**Phạm vi:** Đây là tài liệu kiến thức độc lập tiếng Việt dành cho Prometheus server/remote-write sender. Tên metric, labels và hành vi chi tiết cần đối chiếu `/metrics`, Prometheus version và receiver thực tế; Thanos, Grafana Mimir, Cortex, VictoriaMetrics, Grafana Alloy và các cloud receivers có các ngưỡng, giới hạn, retention và cách xác nhận ingest khác nhau. Các URL, hostnames, tokens và số đo trong bài chỉ mang tính minh họa, không phải kết quả kiểm tra trên hệ thống thật.

## 1. Kiến trúc luồng remote_write và ba nhóm tín hiệu

### 1.1. Bên gửi và bên nhận là hai vai trò khác nhau

Prometheus server scrape metric targets, ghi samples vào local TSDB/WAL và có thể hoạt động query/alert độc lập với hệ lưu trữ từ xa. Khi bật `remote_write`, mỗi destination có một đường gửi riêng với queue manager đọc từ WAL.

```mermaid
flowchart LR
  A["Exporters / applications"] --> B["Prometheus scrape"]
  B --> C["Local TSDB Head + WAL"]
  C --> D["WAL watcher cho destination"]
  D --> E["Queue shard 1"]
  D --> F["Queue shard 2"]
  D --> G["Queue shard N"]
  E --> H["Batch HTTP remote_write"]
  F --> H
  G --> H
  H --> I["TLS / proxy / network"]
  I --> J["Remote receiver"]
  J --> K["Remote backend ingest, storage, query"]
  C --> L["Local PromQL / recording / alerting"]
```

- **Local ingest khỏe** không chứng minh **remote ingest khỏe**.
- **HTTP request gửi thành công** xác nhận mức chấp nhận theo giao thức/receiver, không tự bảo đảm dữ liệu đã được nhân bản hoặc lưu vĩnh viễn trên mọi backend.
- **Remote read/query khỏe** không chứng minh một destination khác không đang tụt lại.
- Một server cấu hình nhiều `remote_write` destinations cần giám sát **từng destination**, không cộng chung rồi che destination lỗi.

### 1.2. Ba loại thời gian không được nhập làm một

| Thuật ngữ | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Scrape timestamp | 10:00:00 | Thời điểm sample phản ánh metric |
| Send request duration | 230 ms | Thời gian batch HTTP gửi/nhận phản hồi |
| Remote-write lag | 90 s | Khoảng cách timestamp giữa tiến độ queue và mẫu đã gửi |
| Remote receiver visibility delay | 120 s | Độ trễ đến khi backend query thấy dữ liệu, có thể gồm ingest/index/cache |
| Alert evaluation time | 10:02:00 | Thời điểm rule kiểm tra biểu thức, không phải timestamp sample đã gửi |

**Send request duration thấp không đảm bảo lag thấp**: một queue tồn 500.000 samples có thể gửi mỗi batch chỉ 100 ms mà vẫn tụt sau vài phút. Ngược lại, một batch mất 1 giây trong hệ ít dữ liệu chưa nhất thiết có backlog.

### 1.3. Ba câu hỏi triage ngắn nhất

1. **Có backlog?** Xem `prometheus_remote_storage_samples_pending` và WAL watcher position.
2. **Có lag?** Xem cặp `prometheus_remote_storage_queue_highest_timestamp_seconds` / `queue_highest_sent_timestamp_seconds`, cùng nguồn ingest.
3. **Có lỗi hoặc drop?** Xem `samples_failed_total`, `samples_retried_total`, `samples_dropped_total` với `reason` và logs/HTTP status.

Điều tra phải trả lời cả ba, chứ không chỉ lấy một ngưỡng mẫu pending mặc định cho mọi hệ thống.

## 2. Cấu hình tối thiểu và danh tính destination

### 2.1. Một remote_write có tên rõ ràng

Đoạn cấu hình minh họa trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-a
    prometheus_replica: replica-1

remote_write:
  - name: longterm-a
    url: https://metrics-receiver.example.org/api/v1/push
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 50
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
```

Cấu hình trên là **minh họa để giải thích trường**, không nên thay nguyên văn vào production. Giá trị mặc định thay đổi theo phiên bản và receiver; không phải các số ở đây đều cần khai báo thủ công. Địa chỉ là placeholder, chưa chứa authentication/TLS trust chain hoặc cơ chế secret thực tế.

`name` có tác dụng giúp phân biệt destinations trong metrics/logs. Prometheus thường gắn nhãn `remote_name` và `url` cho các self-metrics queue manager; **xác minh labels thực tế** bằng query Table trước khi dùng selector. Không gán token vào `url`/custom headers khi thực hành; secrets nên nằm trong secret manager/file tham chiếu được bảo vệ.

### 2.2. Hai destinations phải được giám sát riêng

```yaml
remote_write:
  - name: regional-a
    url: https://rw-a.example.org/api/v1/push
  - name: archive-b
    url: https://rw-b.example.org/api/v1/push
```

Nếu receiver A hoạt động còn B lỗi, `sum(prometheus_remote_storage_samples_total)` có thể vẫn tăng, khiến dashboard tổng trông bình thường. Cần vẽ:

```promql
rate(prometheus_remote_storage_samples_total[5m])

prometheus_remote_storage_samples_pending

prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

giữ nhãn destination và server (`job`, `instance`, `remote_name`/`url`) để biết nơi nào bị ảnh hưởng.

### 2.3. Write relabeling làm thay đổi tập dữ liệu được gửi

`write_relabel_configs` được áp dụng trên samples trước khi gửi đi và **sau external labels**. Ví dụ giảm phạm vi metric:

```yaml
remote_write:
  - name: longterm-a
    url: https://metrics-receiver.example.org/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_.*|up'
        action: keep
```

Đây là **thay đổi lựa chọn dữ liệu**: các metric không khớp bị loại **có chủ đích**, không được xem là lỗi remote receiver. Nếu dashboard remote storage thiếu `node_cpu_seconds_total`, kiểm tra `write_relabel_configs` trước khi kết luận queue đang mất dữ liệu.

### 2.4. Nguy cơ tự giám sát khi remote_write gặp sự cố

Nếu `prometheus_remote_storage_*` chỉ được gửi tới đúng receiver đang lỗi rồi Grafana lại query receiver đó, nhóm trực có thể **không thấy tín hiệu lỗi mới nhất**. Cần một đường quan sát **độc lập**:
- Prometheus local self-scrape và local alerting rules.
- Alertmanager receiver độc lập với remote storage đang bị sự cố.
- Hoặc external monitoring/secondary channel đã được thiết kế HA.

**Không** gọi remote receiver là nguồn duy nhất cho dashboard sức khỏe chính đường gửi tới receiver đó.

## 3. Từ WAL tới queue: vì sao pending không bằng toàn bộ backlog?

### 3.1. Đường đọc WAL theo destination

Mỗi destination có WAL watcher đọc các records samples/metadata phù hợp, đưa dữ liệu vào các shard queues để gửi theo batch. Queue manager có thể tự điều chỉnh số shards dựa trên lượng dữ liệu đến, backlog và thời gian gửi.

Giả sử:
- Local Prometheus ingest 20.000 samples/s.
- Receiver có thể nhận ổn định 15.000 samples/s.
- Chênh lệch 5.000 samples/s tích lại theo thời gian.

Trong 10 phút lý tưởng:

\[
B = (20\,000 - 15\,000) \times 600 = 3\,000\,000\ \text{samples}
\]

Đây là **ước lượng backlog tổng** chưa tính relabeling, mẫu dropped, retry, histograms/exemplars và việc blocking. **Không** kỳ vọng `samples_pending` bằng đúng 3 triệu khi queues chỉ chứa một phần dữ liệu đã đọc từ WAL.

### 3.2. Một shard đầy có thể chặn đọc WAL của tất cả shards

Tài liệu Prometheus mô tả khi queue của một shard đầy, quá trình đọc WAL vào các shards có thể bị **chặn** cho đến khi có chỗ trống. Điều này làm backlog tồn tại **ở phía WAL**, không chỉ trong `samples_pending`.

Do đó:

- `samples_pending` lớn: các shard queues đang chứa nhiều samples chưa gửi.
- `samples_pending` gần trần và `enqueue_retries_total` tăng: queue có khả năng đang blocking.
- `samples_pending` không quá lớn nhưng WAL watcher tụt xa: có thể đã bị chặn/không đọc kịp, backlog chưa vào memory queues.
- `samples_pending=0` khi không có lưu lượng: thường bình thường; nhưng nếu kết hợp sent timestamp rất cũ cần kiểm tra sender còn nhận data hay không.

### 3.3. Đọc dấu vết WAL position

Các metrics thường được dùng:

```promql
prometheus_tsdb_wal_segment_current

prometheus_wal_watcher_current_segment
```

Metric thứ nhất cho biết segment WAL mới nhất TSDB đang ghi (tùy phiên bản); metric thứ hai cho biết segment WAL watcher remote write đang đọc. Khoảng cách segment giúp xác định watcher tụt lại, nhưng **chênh lệch số segment không chuyển trực tiếp thành giây hoặc samples**: kích thước/throughput mỗi segment khác nhau.

Ở server hiện đại hoặc các thành phần không dùng local TSDB WAL truyền thống, tên/nhãn khác hoặc metrics có thể vắng. Hãy kiểm tra chính phiên bản và receiver/sender.

### 3.4. Hàng đợi trong RAM không thay thế retention WAL

`queue_config.capacity` là số samples queue có thể buffer **mỗi shard**, không phải số samples Prometheus đảm bảo lưu trên đĩa sau crash. `WAL` có vòng đời truncation/compaction riêng; khi receiver outage dài, sender có thể không còn đọc được những WAL records cũ chưa gửi.

**Không** tăng queue capacity để “bảo đảm dữ liệu không bao giờ mất”: nó làm tăng RAM, không làm WAL tồn tại vô hạn.

## 4. Những metric quan trọng và đơn vị đo

Bảng dưới đây dựa trên tài liệu Prometheus và implementation queue manager hiện hành. Một số exporters khác có tên ngược thứ tự `failed_samples_total`, còn metric của **Prometheus server** là `prometheus_remote_storage_samples_failed_total` — phải kiểm tra từ `/metrics`, không dựa vào blog viết cho phiên bản khác.

| Metric | Kiểu | Ý nghĩa chính |
| --- | --- | --- |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge timestamp Unix seconds | Timestamp lớn nhất đã **enqueue** vào queue của destination |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge timestamp Unix seconds | Timestamp lớn nhất queue ghi nhận **gửi thành công** |
| `prometheus_remote_storage_samples_pending` | Gauge | Số **float samples** đang chờ trong các shard queues |
| `prometheus_remote_storage_samples_total` | Counter | Tổng số float samples ghi nhận đã gửi tới remote storage |
| `prometheus_remote_storage_samples_failed_total` | Counter | Float samples lỗi khi gửi do nguyên nhân **non-recoverable** |
| `prometheus_remote_storage_samples_retried_total` | Counter | Float samples gửi lỗi nhưng **được retry** vì lỗi recoverable |
| `prometheus_remote_storage_samples_dropped_total` | CounterVec, `reason` | Samples bị drop sau khi đọc WAL trước khi gửi, gồm policy/unknown ref |
| `prometheus_remote_storage_enqueue_retries_total` | Counter | Lượt enqueue thất bại do shard queue đầy |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram | Thời gian các lệnh gửi batch đến receiver |
| `prometheus_remote_storage_shards` | Gauge | Số shards hiện dùng |
| `prometheus_remote_storage_shards_desired` | Gauge | Số shards được thuật toán ước tính cần có |
| `prometheus_remote_storage_shards_min` / `_max` | Gauge | Giới hạn shard count cấu hình |
| `prometheus_remote_storage_shard_capacity` | Gauge | Capacity từng shard |
| `prometheus_remote_storage_max_samples_per_send` | Gauge | Trần số samples trong một request |
| `prometheus_remote_storage_bytes_total` | Counter | Số bytes dữ liệu đã gửi sau compression |
| `prometheus_remote_storage_samples_in_total` | Counter | Samples đi vào remote storage queue path |
| `prometheus_remote_storage_histograms_*` | Gauge/Counter theo suffix | Các thống kê riêng cho native histograms |
| `prometheus_remote_storage_exemplars_*` | Gauge/Counter theo suffix | Các thống kê riêng cho exemplars |

**Cảnh báo version:** Legacy `prometheus_remote_storage_highest_timestamp_in_seconds` có thể vẫn xuất hiện nhưng đã được chú thích **deprecated** trong mã nguồn Prometheus; ưu tiên `queue_highest_timestamp_seconds` vì per-destination chính xác hơn. Một số tên metrics/labels có thể được đổi bởi các agents/remote systems khác, vì vậy phải đọc `HELP` và labels thực tại sender.

### 4.1. Float samples không đại diện mọi loại dữ liệu

Trên hệ dùng **native histograms** và exemplars, chỉ nhìn `samples_total`/`samples_pending` sẽ bỏ sót các loại dữ liệu riêng. Cần thêm các cặp:
- `histograms_total`, `histograms_pending`, `histograms_failed_total`, `histograms_retried_total`, `histograms_dropped_total`.
- `exemplars_total`, `exemplars_pending`, `exemplars_failed_total`, `exemplars_retried_total`, `exemplars_dropped_total`.

Đừng cộng một histogram sample với một float sample rồi suy ra bytes hoặc payload size bằng nhau. Native histogram có khối lượng và semantics riêng; chi phí wire/CPU tùy bucket layout và phiên bản giao thức.

### 4.2. Nhãn `remote_name` và `url`

Một ví dụ labelset:

```text
prometheus_remote_storage_samples_pending{
  job="prometheus",
  instance="prom-a:9090",
  remote_name="longterm-a",
  url="https://metrics-receiver.example.org/api/v1/push"
} 32000
```

Đây chỉ là minh họa cấu trúc. Trong hệ thực, `url` có thể chứa đường dẫn nội bộ, thông tin tenant không nhạy cảm và được Prometheus kiểm soát. Không export self-metrics này ra hệ quan sát công khai nếu URL/labels hé lộ topology hoặc tên hệ thống nhạy cảm.

### 4.3. Nguyên tắc không mất định danh khi aggregation

Nếu vận hành nhiều Prometheus replicas và nhiều destinations, không làm:

```promql
sum(prometheus_remote_storage_samples_pending)
```

rồi gọi đó là “pending của remote endpoint A”. Nó cộng tất cả các endpoint/instances, có thể che nguồn gây lỗi. Hãy ưu tiên giữ:

```promql
sum by (job, instance, remote_name, url) (
  prometheus_remote_storage_samples_pending
)
```

Trên một số hệ `url` có độ dài lớn hoặc labels khác, có thể chỉ giữ `instance,remote_name` khi `remote_name` unique theo server. Kiểm tra tính duy nhất trước khi bỏ chiều identity.

## 5. Đo độ trễ: hai timestamp của queue và ngữ nghĩa của chúng

### 5.1. Độ trễ tiến độ queue (queue-to-sent lag)

Prometheus hiện hành cung cấp hai gauge trên **mỗi remote_write destination**:

```promql
prometheus_remote_storage_queue_highest_timestamp_seconds

prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Giải nghĩa:
- `queue_highest_timestamp_seconds`: timestamp lớn nhất **đã được enqueue**, tức đã đi đến queue path của remote destination.
- `queue_highest_sent_timestamp_seconds`: timestamp lớn nhất mà queue **ghi nhận đã gửi thành công**.
- Cả hai là **Unix timestamp seconds**, không phải “số giây trễ” tự thân.
- Theo mã nguồn, gauge có thể được khởi tạo bằng **0** khi chưa có dữ liệu.

Một biểu thức cơ bản:

```promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

Kết quả tính bằng **giây**. Chẳng hạn enqueued=1.800.000.120 và sent=1.800.000.030, độ trễ tiến độ là 90 giây. `clamp_min` ngăn các giá trị âm bất ngờ trong giai đoạn startup/resharding, nhưng **không** thay điều kiện hợp lệ của hai gauges.

**Quan trọng:** Phép trừ vector chỉ match các series có labelsets tương ứng. Không cố `sum` timestamp của nhiều destinations; tổng Unix timestamps không có ý nghĩa. Kiểm tra nhãn `remote_name`/`url` và server identity trước khi dùng aggregation.

### 5.2. Lọc những queue chưa có mốc timestamp hợp lệ

Để tránh nhận một giá trị lớn giả tạo khi gauge `highest_sent_timestamp` vẫn bằng 0, có thể dùng:

```promql
(
  clamp_min(
    prometheus_remote_storage_queue_highest_timestamp_seconds
    -
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
    0
  )
)
and
(
  prometheus_remote_storage_queue_highest_timestamp_seconds > 0
)
and
(
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
)
```

Các phép `and` ghép series có cùng labelset, chỉ giữ khi hai timestamps đều dương. Tuy nhiên, **lọc một queue chưa gửi lần đầu** làm biểu thức rỗng, không phải healthy: cần **một alert riêng** cho trường hợp nguồn có dữ liệu nhưng sent timestamp vẫn 0 qua một thời gian.

### 5.3. Độ tươi tuyệt đối: `time() - sent_timestamp`

Một biểu thức thường gặp:

```promql
time()
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Nó cho biết **tuổi của timestamp mẫu mới nhất đã được queue ghi nhận gửi thành công**, tính từ thời điểm query. Đây là *freshness age* của dữ liệu, không thuần là queue lag.

Điểm khác:
- Nếu traffic ngừng hoàn toàn lúc nửa đêm nhưng remote_write đã gửi hết mọi samples trước đó, `time() - sent` **tăng mãi**, trong khi queue có thể đang rỗng và khỏe.
- Nếu samples được tạo với timestamp **lệch đồng hồ** hoặc backfill dữ liệu cũ, tuổi này không phản ánh network latency.
- Nếu `sent=0`, nó gần bằng epoch seconds hiện tại (con số rất lớn), không nên gán nhãn “trễ hàng chục năm”.
- Nếu timestamp từ tương lai, kết quả âm; cần điều tra clock skew/timestamp nguồn, không cứ ép về 0 rồi bỏ qua.

Dùng freshness age như **tín hiệu bổ sung**, đặc biệt khi cùng lúc có bằng chứng nguồn ingest còn hoạt động.

### 5.4. Nguy cơ khi dùng chỉ timestamp cao nhất

Từ “highest sent timestamp” nói về **timestamp lớn nhất**, không phải bằng chứng mọi sample **cũ hơn** nó đã đến đủ và được receiver ghi bền vững.

Một queue có thể:
- Lỗi một số series, vẫn tiếp tục tiến timestamp tối đa.
- Drop samples theo relabeling hoặc age limit.
- Gửi retries/overlap khiến timestamp và counts không đơn giản một-một.
- Có native histogram/exemplar metrics riêng không được phản ánh trong float sample counters.

Do vậy, **lag thấp là điều kiện cần nhưng không đủ** để kết luận không mất dữ liệu. Luôn kết hợp `failed`, `retried`, `dropped`, WAL watcher và kiểm chứng dữ liệu tại receiver.

### 5.5. Phân biệt các mốc timestamp cũ/mới

Trong một số tài liệu/bài blog cũ, công thức phổ biến là:

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Metric `highest_timestamp_in_seconds` là **metric global legacy** (được source mới đánh dấu deprecated). Cách đo tốt hơn trong Prometheus hiện hành là **queue highest timestamp** từ đúng destination vì global timestamp có thể đại diện một đường ingest khác.

Không thay tên metric theo kinh nghiệm nếu Prometheus server của bạn chưa hỗ trợ; cần xác minh chính version bằng `/metrics` và lưu chú thích migration.

### 5.6. Bảng so sánh ba thước đo độ trễ

| Thước đo | PromQL/nguồn | Dùng để |
| --- | --- | --- |
| Queue progress lag | `queue_highest_timestamp_seconds - queue_highest_sent_timestamp_seconds` | Queue đã enqueue mới tới đâu, sender đã gửi thành công tới đâu |
| Sent sample freshness | `time() - queue_highest_sent_timestamp_seconds` | Mẫu mới nhất đã gửi có timestamp cũ bao lâu |
| Receiver visibility delay | So sample timestamp/truy vấn tại receiver hoặc ingestion lag metric backend | Receiver đã chấp nhận và query thấy dữ liệu sau bao lâu |
| HTTP batch latency | `sent_batch_duration_seconds` | Một batch mất bao lâu để hoàn tất lệnh gửi |

**Không** trình bày cả bốn bằng một ô “remote write latency” mà không ghi rõ nghĩa và đơn vị.

## 6. Theo dõi backlog: pending, WAL segment và xu hướng

### 6.1. Số samples đang chờ trong shard queues

```promql
prometheus_remote_storage_samples_pending
```

Đây là gauge **số float samples đang đợi** để gửi. Một con số pending cao có thể bình thường trong peak ingest ngắn, đặc biệt nếu sau đó nhanh chóng trở về baseline.

Khi có nhiều endpoints, giữ nhãn destination. Đừng lấy một giá trị cố định, ví dụ “pending > 1000 luôn là lỗi”, cho mọi sender: 1000 samples ở 10 samples/s khác hoàn toàn 1000 samples ở 100.000 samples/s.

### 6.2. Tốc độ tăng/giảm backlog

```promql
delta(prometheus_remote_storage_samples_pending[10m])
```

Vì pending là **gauge**, `delta` phù hợp để ước tính chênh lệch đầu-cuối (Prometheus có thể extrapolate biên của khoảng). Tăng +60.000 trong 10 phút nghĩa queue pending có xu hướng tích thêm samples; giảm -60.000 nghĩa đang thoát queue.

`delta` không phải “số mẫu bị mất” và không phản ánh toàn bộ WAL backlog khi watcher đã bị chặn. Nên xem **đường Time series** của pending, không chỉ một delta snapshot.

Có thể dùng `deriv` để xem slope dài hạn:

```promql
deriv(prometheus_remote_storage_samples_pending[30m])
```

Kết quả xấp xỉ samples/giây thay đổi của gauge theo hồi quy. Nếu backlog tăng/giảm nhiều lần, slope trung bình có thể che spike; kết hợp max và series gốc.

### 6.3. Pending so với capacity của các shards

Với metrics:

```promql
prometheus_remote_storage_shards

prometheus_remote_storage_shard_capacity
```

Một chỉ số tham khảo:

```promql
prometheus_remote_storage_samples_pending
/
(
  prometheus_remote_storage_shards
  *
  prometheus_remote_storage_shard_capacity
)
```

Đây là **ước tính tỷ lệ lấp đầy queue** dựa trên số shards và capacity, không phải công thức đảm bảo của mọi implementation. Nó không tính chính xác samples đang gửi, backlog còn trong WAL, native histograms/exemplars và những thời điểm resharding; mẫu số có thể đổi khi autoscale.

Nếu metric capacity/shards chưa có, không fill 0 rồi kết luận “0% capacity”. Nếu số shards bằng 0 hoặc queue đang khởi động, kết quả có thể rỗng/NaN.

### 6.4. `enqueue_retries_total` là tín hiệu queue đầy

```promql
rate(prometheus_remote_storage_enqueue_retries_total[5m])
```

Metric này tăng khi enqueue bị thất bại do **shard queue đầy** theo implementation hiện hành, không phải số lần HTTP retry. Cần phân biệt:
- `enqueue_retries_total`: thất bại khi đưa samples vào queue, thường do capacity/backpressure.
- `samples_retried_total`: samples gửi HTTP lỗi recoverable rồi được retry.

Cùng tăng có thể là receiver chậm làm queue đầy; chỉ `enqueue_retries` tăng có thể do logic shard/watcher hoặc batch sizing cần điều tra.

### 6.5. WAL watcher position so với head writer position

```promql
prometheus_tsdb_wal_segment_current

prometheus_wal_watcher_current_segment
```

Cách đọc:
1. TSDB WAL writer đang tạo segment mới nào?
2. Watcher của destination đang đọc segment nào?
3. Khoảng cách có **tăng trong nhiều phút** hay chỉ dao động bình thường?
4. Pending và sent timestamps có cùng cho thấy tụt sau không?
5. Có restart/config reload/resharding/backfill giải thích chênh lệch không?

Không trừ segment IDs rồi đặt đơn vị “giây”; phải đo timestamp lag riêng. Segment mới có thể chứa lượng dữ liệu rất khác nhau.

### 6.6. Dự báo thời gian bắt kịp backlog

Giả sử queue đã chờ 120.000 float samples, nguồn phát sinh 10.000 samples/s, sender đang đẩy 14.000 samples/s **ổn định**, và tạm bỏ qua drops/retries/histograms:

\[
R_{\mathrm{drain}} = 14\,000 - 10\,000 = 4\,000\ \text{samples/s}
\]

\[
T_{\mathrm{catchup}} = 120\,000 / 4\,000 = 30\ \text{s}
\]

Đây chỉ là **ước tính cho phần pending**. Nếu WAL watcher còn tụt hàng triệu samples thì tổng thời gian khôi phục dài hơn nhiều. Nếu tốc độ gửi không vượt đầu vào, backlog **không thể tự về 0** dù shard queue đang tăng.

## 7. Theo dõi lỗi: failed, retried, dropped là ba nhóm khác nhau

### 7.1. Lỗi gửi không thể phục hồi

```promql
rate(prometheus_remote_storage_samples_failed_total[5m])

increase(prometheus_remote_storage_samples_failed_total[15m])
```

Theo mã nguồn queue manager hiện hành, metric này đếm **float samples không gửi được vì lỗi non-recoverable**. Khi tăng, cần xem HTTP status, receiver logs và sample/label validation. Nó là một **dấu hiệu nguy cơ mất dữ liệu thực** trên destination, không phải chỉ “đã thử thêm một lần”.

Tuy nhiên, không dùng `increase` làm bản kiểm toán chính xác mọi sample mất: có thể có retries/partial writes, drops, version differences, receiver-specific semantics và Counter reset. `increase` extrapolate ở các biên và có thể cho giá trị thập phân.

### 7.2. Lỗi có thể phục hồi và retry

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

Metric đếm những samples gửi lỗi nhưng **được thử gửi lại** vì lỗi được coi recoverable. Một mẫu có thể được thử lại nhiều lần, nên số lần được tính ở counter này không nhất thiết tương đương **số mẫu duy nhất** bị ảnh hưởng. Tăng đột biến có thể do:
- HTTP 5xx từ receiver.
- Timeout hoặc network/TLS transient.
- HTTP 429 nếu cấu hình sender cho phép retry tương ứng.
- Backend overload/quota, backoff và recovery.

**Không gọi mọi retry là mất dữ liệu.** Nếu retry xử lý thành công trước khi WAL quá hạn và không có permanent failure/drop, dữ liệu có thể vẫn đến đủ; nhưng backlog/lag có thể đã ảnh hưởng độ tươi của dashboard và alerts ở remote backend.

### 7.3. Samples bị drop: phải tách `reason`

```promql
sum by (instance, remote_name, url, reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

Trong mã nguồn Prometheus hiện hành có các lý do như:

| `reason` | Diễn giải thường gặp | Định hướng điều tra |
| --- | --- | --- |
| `dropped_series` | Series đã được chủ ý loại qua relabeling | Xác nhận policy, có thể bình thường |
| `too_old` | Sample cũ quá giới hạn `sample_age_limit` | Kiểm tra backlog, WAL outage, age policy |
| `unintentionally_dropped_series` | Không còn mapping series ref/không được drop chủ đích | Kiểm tra watcher/WAL/restart/bug |
| `nhcb_in_rw1_not_supported` | Kiểu native histogram đặc biệt không hỗ trợ trong đường RW1 | Kiểm tra protocol/receiver và histogram options |
| `nhcb_to_classic_conversion_error` | Chuyển NHCB sang classic lỗi | Kiểm tra bucket compatibility/conversion |

Danh sách có thể thay đổi theo phiên bản/giao thức. Không hardcode một alert chỉ xem `reason="too_old"` rồi bỏ qua mọi lý do khác.

### 7.4. Drop chủ đích khác drop bất thường

- Drop `reason="dropped_series"` theo `write_relabel_configs` có thể **đúng thiết kế**, vì metric đó không được gửi tới destination.
- Drop `reason="too_old"` trong một hệ không mong muốn bỏ dữ liệu cũ là **một dạng mất dữ liệu do chính sách/lag**, thường cần xử lý.
- Drop `unintentionally_dropped_series` đáng điều tra vì không nằm trong dự kiến relabel.
- Permanent send failures tăng là tín hiệu lỗi HTTP/receiver không thể phục hồi.

Một dashboard tốt tách **expected filtered samples** khỏi **unexpected dropped samples**; nếu cộng tất cả vào “data loss”, dễ cảnh báo giả và che vấn đề thật.

### 7.5. Đừng bỏ quên histograms, exemplars, metadata

Đối với native histograms:

```promql
rate(prometheus_remote_storage_histograms_failed_total[5m])

rate(prometheus_remote_storage_histograms_retried_total[5m])

sum by (reason) (
  rate(prometheus_remote_storage_histograms_dropped_total[5m])
)
```

Exemplars cũng có counters `exemplars_failed_total`, `exemplars_retried_total`, `exemplars_dropped_total`. Khi gửi metadata theo Remote Write 1.0, có nhóm `metadata_*`, nhưng **một số metadata metrics đã deprecated/chỉ áp dụng RW1**; với RW2, metadata được mang cùng message theo cơ chế khác.

Một hệ có `samples_failed_total=0` nhưng `histograms_failed_total>0` có thể bị lỗi phân phối latency trong khi CPU/Gauge time series vẫn đến đủ. Cần giám sát từng loại dữ liệu thực sự được cấu hình gửi.

### 7.6. Ví dụ ba triệu chứng và kết luận ban đầu

| Pending | Retries | Failed/Unexpected drop | Diễn giải |
| --- | --- | --- | --- |
| Tăng | Tăng | Không | Receiver/network recoverable đang chậm; nguy cơ lag |
| Tăng | Ít/không | Không | Capacity/bandwidth/shard/watcher hoặc receiver chậm nhưng chưa báo lỗi |
| Giảm | Giảm | Không | Có thể đang bắt kịp; kiểm tra timestamp lag và receiver visibility |
| Gần 0 | Không | Failed tăng | Samples có thể bị từ chối nhanh; queue rỗng không phải khỏe |
| Gần 0 | Không | Drop `dropped_series` tăng | Có thể write relabeling đúng thiết kế |
| Bất kỳ | Bất kỳ | `too_old` tăng | Samples quá tuổi bị bỏ; xác định ảnh hưởng và recovery |

## 8. Tốc độ gửi và latency của batch HTTP

### 8.1. Float samples sent per second

```promql
rate(prometheus_remote_storage_samples_total[5m])
```

Đơn vị: **float samples/giây** mà queue ghi nhận đã gửi tới remote storage. Nếu có nhiều destinations, mỗi series tương ứng destination riêng; không cộng nhiều endpoints rồi xem như throughput của **một receiver**.

Để vẽ trend, dùng Grafana **Range/Time series**. Để xem snapshot thông lượng trung bình gần nhất, có thể dùng **Instant/Stat** với cùng `rate(...[5m])`. Cửa sổ rate là 5 phút, không có nghĩa server chỉ gửi một batch mỗi 5 phút.

### 8.2. So với tốc độ samples đi vào queue

Một số phiên bản có:

```promql
rate(prometheus_remote_storage_samples_in_total[5m])
```

Nó giúp ước tính samples đi vào remote queue manager path. Một phép so ban đầu:

```promql
rate(prometheus_remote_storage_samples_in_total[5m])
-
rate(prometheus_remote_storage_samples_total[5m])
```

Nếu dương kéo dài, có thể đang nhập nhanh hơn gửi; nếu âm trong recovery, queue có thể đang bắt kịp.

**Đây không phải công thức đo chính xác “số samples sẽ mất”**. Các counter có thể khác pha accounting, samples bị drop/relabel, retries, native histograms/exemplars và thay đổi shard/remote config có thể làm không khớp. Ưu tiên xem trend pending, lag, drops và actual receiver acceptance cùng lúc.

### 8.3. HTTP batch send latency từ histogram

Metric:

```promql
prometheus_remote_storage_sent_batch_duration_seconds
```

Nếu ở dạng histogram classic có `_bucket`, `_sum`, `_count`, lấy mean:

```promql
rate(prometheus_remote_storage_sent_batch_duration_seconds_sum[10m])
/
rate(prometheus_remote_storage_sent_batch_duration_seconds_count[10m])
```

Kết quả **seconds/batch**, không phải seconds/sample.

Đo p95 theo destination/server:

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, remote_name, url, le) (
    rate(
      prometheus_remote_storage_sent_batch_duration_seconds_bucket[10m]
    )
  )
)
```

Đây là p95 **duration của batch send calls** được histogram quan sát, không phải p95 lag của samples hoặc thời gian remote query thấy dữ liệu. Nếu destination có rất ít batches trong 10 phút, percentile có độ không chắc chắn cao; chọn window đủ sự kiện và đối chiếu batch count.

### 8.4. Batch duration cao không chắc do receiver CPU

Thời gian lệnh gửi có thể gồm:
- DNS lookup, TCP/TLS handshake hoặc connection pooling.
- HTTP proxy/LB queueing, path qua mạng.
- Receiver request validation, authorization, ingestion.
- Thời gian chờ HTTP response hoặc server-side overload.
- Các lần retry/backoff có thể được đo bởi những metrics khác tùy implementation.

Phân biệt bằng sender logs/timings, proxy access logs, receiver HTTP latency, quota metrics và network errors. Không quy mọi batch chậm là “receiver database chậm” khi chưa có receiver telemetry.

### 8.5. Byte throughput và kích thước payload

```promql
rate(prometheus_remote_storage_bytes_total[5m])

rate(prometheus_remote_storage_bytes_total[5m])
/
rate(prometheus_remote_storage_samples_total[5m])
```

Query đầu có đơn vị **bytes/s đã truyền** (theo metric remote storage), query thứ hai là **bytes trên mỗi float sample gửi** nếu cùng destination và có float samples. Nhưng nếu message còn native histograms, exemplars hoặc data types khác, phép chia không biểu thị kích thước payload mỗi sample thật. Khi denominator=0 có thể NaN/Inf.

Đừng dùng tỷ lệ một lần đo để khẳng định mọi samples luôn có cùng compression ratio. Cardinality, labels, metadata, histogram layout và batching ảnh hưởng bytes/sample.

### 8.6. Kiểm tra Counter reset

Tất cả các metrics có suffix `_total` là Counter; dùng `rate`/`increase` trên **mỗi server/destination** trước khi aggregate. Khi Prometheus restart hoặc remote_write reload tạo queue mới, các counters có thể reset hoặc labelsets biến mất/đổi.

Không lấy:

```promql
rate(
  (sum(prometheus_remote_storage_samples_total))[5m:]
)
```

để so nhiều senders vì cộng Counter trước có thể che reset. Đúng hơn:

```promql
sum by (remote_name) (
  rate(prometheus_remote_storage_samples_total[5m])
)
```

**Chỉ tổng hợp** khi thực sự muốn throughput cộng trên nhiều Prometheus instances có chung remote name. Nếu muốn debug từng sender, giữ `instance`/`job`/`cluster`.

## 9. Shard autoscaling và backpressure

### 9.1. Shard là đơn vị concurrency gửi

Mỗi remote_write destination có các queue shards, mỗi shard giữ samples và gửi các batches. Prometheus có bộ điều chỉnh số shards tùy tốc độ dữ liệu đến, backlog và thời gian gửi.

Các gauges:

```promql
prometheus_remote_storage_shards

prometheus_remote_storage_shards_desired

prometheus_remote_storage_shards_min

prometheus_remote_storage_shards_max
```

Có thể đọc:
- `shards`: số shards đang dùng.
- `shards_desired`: số shards thuật toán cho rằng cần để theo kịp tải.
- `shards_max`: trần do `queue_config.max_shards` đặt.
- `shards_min`: sàn do `queue_config.min_shards` đặt.

Một desired count lớn hơn max trong nhiều phút, cùng pending/lag tăng, là tín hiệu **đường gửi không đủ năng lực trong cấu hình hiện tại** — nhưng chưa chứng minh tăng max sẽ giúp nếu receiver đã quá tải.

### 9.2. Khi nào trần shards là nút thắt?

```promql
prometheus_remote_storage_shards_desired
>
prometheus_remote_storage_shards_max
```

Trả những queues có mức desired lớn hơn giới hạn. Một snapshot ngắn có thể do spike/resharding; kết hợp:

```promql
max_over_time(
  (
    prometheus_remote_storage_shards_desired
    /
    prometheus_remote_storage_shards_max
  )[15m:]
)
```

Đây là một ví dụ subquery để xem mức trần đã bị vượt qua ở bất kỳ thời điểm nào trong 15 phút; với nhiều series/systems, subquery cũng có chi phí. Nếu mục tiêu chỉ cần alert về điều kiện liên tục, dùng PromQL comparison với `for` đơn giản hơn.

### 9.3. Mô hình năng lực đơn giản

Giả sử:
- Mỗi batch trung bình 2.000 float samples.
- Một shard hoàn tất trung bình 5 batches/s (bao gồm thời gian gửi và overhead).
- Có 4 shards hoạt động.

Thông lượng lý tưởng:

\[
R_\mathrm{send}\approx 2\,000\times5\times4
=40\,000\ \text{samples/s}
\]

Nếu nguồn tiếp nhận 30.000 samples/s, có biên lý thuyết 10.000/s để bắt kịp. Nhưng thực tế:
- Batch thường không đầy.
- Receiver có quota per-tenant/per-connection.
- HTTP 429/5xx buộc backoff/retry.
- WAL watcher chưa chắc đọc đủ nhanh.
- Encoding/compression và mạng có thể là bottleneck.
- Nhiều shards có thể cạnh tranh với cùng một receiver.

Đó là công thức **hình dung**, không phải SLA. Hãy đo `samples_total`, `sent_batch_duration_seconds`, pending và CPU/RAM trước khi đổi shard max.

### 9.4. Tăng shards có thể làm hệ thống tệ hơn

Tăng `max_shards`:
- Thêm concurrent HTTP requests tới receiver.
- Tăng memory cho queue buffers và series cache.
- Tăng CPU mã hóa/compression và network connections.
- Có thể đẩy receiver vào 429/5xx, làm retry/backoff nhiều hơn.
- Có thể làm toàn Prometheus chậm nếu RAM/CPU cạnh tranh với TSDB/query.

Vì vậy, chỉ thử tăng sau khi có bằng chứng receiver còn khả năng nhận, network không nghẽn, resource budget đủ và rollout được kiểm soát. Không tự tăng từ 50 lên 500 chỉ vì pending cao.

### 9.5. Capacity và max samples per send có quan hệ

Prometheus khuyến nghị capacity thường trong khoảng **3–10 lần `max_samples_per_send`** để đủ buffer cho nhiều requests. Đây là heuristic, không phải công thức tối ưu chung.

Ví dụ:
- `capacity=10000` samples/shard.
- `max_samples_per_send=2000` samples/batch.
- Tỷ lệ buffer/batch = 5.

Với 20 shards:

\[
\text{queued sample slots}\approx20\times10\,000=200\,000
\]

Tài liệu remote write tuning mô tả bộ nhớ queue tỷ lệ khoảng:

\[
N_\mathrm{shards}\times(\mathrm{capacity}+\mathrm{max\_samples\_per\_send})
\]

Chưa tính series ID→label cache, head/WAL, metadata, histogram samples và Go runtime overhead. Không quy ra “chính xác x bytes” chỉ bằng số slots.

### 9.6. `batch_send_deadline` và `max_samples_per_send`

- `max_samples_per_send`: cỡ batch tối đa, tùy receiver support.
- `batch_send_deadline`: thời gian tối đa chờ trước khi gửi batch chưa đầy.
- Batching lớn có thể giảm HTTP overhead/giây nếu receiver xử lý tốt, nhưng có thể tăng per-request latency, CPU encode và memory.
- Deadline dài có thể cải thiện hiệu quả ở workload thấp nhưng làm tăng độ tươi của samples gửi đi.

Nếu SLO yêu cầu remote visibility dưới một phút, một deadline quá dài ở workload ít là cấu hình không phù hợp. Ngược lại, một hệ analytics lịch sử không yêu cầu realtime có thể chấp nhận batching lâu hơn.

### 9.7. Backoff phải cân bằng recovery với overload

`min_backoff` và `max_backoff` điều khiển thời gian giữa retries theo exponential backoff. Khi receiver vừa hồi phục sau outage, quá nhiều clients retry ngay có thể gây **thundering herd**.

Không ép `min_backoff=0` hoặc vô hiệu retry/backoff chỉ để queue về 0 nhanh hơn. Cần đọc logs/HTTP codes và quota; điều chỉnh trong phạm vi receiver chịu được.

## 10. Vòng đời WAL và nguy cơ mất dữ liệu khi outage kéo dài

### 10.1. WAL không phải hàng đợi vô hạn

Remote write dựa vào WAL local để tái đọc samples sau sự cố tạm thời. Tuy nhiên WAL phục vụ TSDB local còn có vòng đời checkpoint/truncation. Tài liệu thực hành remote write Prometheus cảnh báo: khi destination **không nhận được dữ liệu liên tục vượt khoảng hai giờ**, có thể mất những WAL records chưa được gửi do cơ chế dọn WAL.

**Không hứa chính xác “mọi hệ có đúng 2 giờ”**. Mốc hai giờ là **hướng dẫn rủi ro quan trọng của mô hình WAL mặc định**, không thay thế kiểm tra bản phát hành, server mode, storage configuration, đường remote write của agent khác, và recovery design.

### 10.2. Timeline hậu quả outage

```text
00:00  Sender khỏe, sent timestamp theo kịp enqueued.
00:05  Remote endpoint bắt đầu 503/timeout.
00:06  samples_retried_total tăng; batch duration tăng.
00:10  samples_pending tăng; shards_desired tăng.
00:20  Một shard đầy; enqueue_retries_total tăng.
00:30  WAL watcher tụt xa; pending có thể đứng ở mức trần.
01:30  Nguy cơ WAL backlog và disk pressure cao.
02:10  Nếu các records cũ đã bị truncation trước khi đọc/gửi,
       có thể mất remote samples không phục hồi qua queue thường.
02:15  Receiver phục hồi; tốc độ gửi cao hơn ingest mới.
02:30  Pending giảm nhưng cần kiểm tra permanent failures/drops.
```

Timeline minh họa cơ chế, **không phải replay của phiên bản cụ thể**. Một receiver có thể hồi phục trước khi sender mất dữ liệu; một hệ nhiều nguồn/blocks/backfill có tình huống khác.

### 10.3. Vì sao tăng retention time local không tự kéo dài WAL remote backlog?

`storage.tsdb.retention.time` quản lý thời gian giữ **completed TSDB blocks**. Nó không biến WAL replay window của `remote_write` thành thời gian không giới hạn, vì WAL có checkpoint/truncation theo Head lifecycle.

Tăng retention local có thể giữ khả năng query dữ liệu cũ **trong local Prometheus**, nhưng **không tự gửi lại** tất cả samples đã mất khỏi remote queue. Nếu cần backfill một khoảng đã mất, phải dùng kế hoạch import/backfill/remote storage provider được phê duyệt, kiểm tra duplicate/out-of-order handling, không copy các block files vào remote endpoint.

### 10.4. Khác nhau giữa recovery backlog và data gap

- **Recovery backlog:** samples chưa gửi vẫn có trong WAL/queue và có thể tiếp tục được chuyển khi receiver hồi phục.
- **Permanent gap:** samples đã bị drop/không còn record cần gửi hoặc receiver đã reject vĩnh viễn; queue khỏe trở lại không tự điền lại khoảng đó.
- **Receiver visibility gap:** sender ghi đã gửi thành công nhưng backend chưa query thấy do indexing/cache/tenant mismatch hoặc receiver failure; phải điều tra tại receiver.

Đừng chỉ nhìn pending về 0 rồi kết luận toàn bộ dữ liệu lịch sử đã được phục hồi. Cần query tại receiver cho cùng labelset/timestamps và kiểm tra counters failures/drops.

### 10.5. Runbook nếu outage gần giới hạn WAL

Ưu tiên:
1. Đánh giá nhanh **remote-write lag**, watcher segment gap và thời gian outage.
2. Bảo vệ **local Prometheus ingestion**, disk và khả năng query local; tránh gây thêm lỗi.
3. Liên hệ owner receiver/platform, kiểm tra 429/5xx/network/auth/quota.
4. Không xóa WAL, queue hoặc disable remote_write để "giảm lỗi".
5. Nếu receiver chưa thể phục hồi, kích hoạt kế hoạch DR/alternate destination đã được phê duyệt, xác nhận semantics duplicate/backfill.
6. Khi receiver hồi phục, giám sát throughput recovery, dropped `too_old`, permanent failures và visibility.
7. Đối chiếu data gap thực, lập ticket mất dữ liệu nếu không thể backfill.

## 11. Remote Write 1.0 và 2.0: vì sao việc gửi “thành công” cần được xác nhận

### 11.1. Hai protobuf messages

Prometheus configuration có trường:

```yaml
remote_write:
  - name: longterm-a
    url: https://metrics-receiver.example.org/api/v1/push
    protobuf_message: prometheus.WriteRequest
```

Giá trị legacy mặc định theo tài liệu hiện hành là `prometheus.WriteRequest` (Remote Write 1.0). Tùy khả năng tương thích, có thể chọn:

```yaml
protobuf_message: io.prometheus.write.v2.Request
```

Remote Write 2.0 hỗ trợ message hiệu quả hơn, gửi metadata/start timestamps/native histograms theo semantics mới. **Không đổi chỉ vì nghe RW2 nhanh hơn**: receiver phải hỗ trợ message mới và response headers/validation đúng.

Đặc biệt, **đặc tả Remote Write 2.0 đang ở trạng thái experimental/release candidate theo tài liệu tháng 10/2026**; kiểm tra version/spec và provider implementation trước khi rollout. Các loại sample/ack header có thể ảnh hưởng chính sách dữ liệu.

### 11.2. V2 xác nhận số loại phần tử được chấp nhận

Remote Write 2.0 specification mô tả response headers:

```text
X-Prometheus-Remote-Write-Samples-Written: <number>
X-Prometheus-Remote-Write-Histograms-Written: <number>
X-Prometheus-Remote-Write-Exemplars-Written: <number>
```

Đây là mẫu định dạng **header**, không phải dữ liệu gửi request trong YAML. Các headers cho biết số phần tử tương ứng **receiver đã chấp nhận ghi theo hợp đồng receiver**. Chúng không khẳng định bản sao lưu offsite đã hoàn tất hoặc retention sẽ giữ mãi.

Một response 2xx với header thiếu/zero không luôn có nghĩa toàn bộ data đã được xử lý:
- Với receiver đồng bộ, đặc tả quy định các headers phải được khai báo theo semantics phù hợp.
- `202 Accepted` với xử lý bất đồng bộ có ngoại lệ: không bắt buộc đồng bộ tính đủ số phần tử.
- Sender RW2 có thể phát hiện receiver RW1 cũ trả 2xx nhưng không hiểu đúng protobuf mới; cần kiểm tra compat/detect 415.

### 11.3. Mã HTTP và hướng retry ban đầu

| HTTP / lỗi | Ý nghĩa thường gặp | Điều tra |
| --- | --- | --- |
| 2xx | Receiver chấp nhận theo contract | Kiểm tra ack headers (RW2) và data visibility |
| 400 Bad Request / 422 | Validation, labels, out-of-order, invalid samples | Xem receiver body/logs; có thể non-recoverable |
| 401 / 403 | Authentication/authorization sai | Secret/tenant/permissions; đừng tăng shards |
| 404 | Sai endpoint path/route | URL proxy, protocol, receiver config |
| 415 | Unsupported protobuf/content type | RW1/RW2 compatibility, content negotiation |
| 429 | Rate limit/overload | Sender option `retry_on_http_429`, Retry-After, quota |
| 5xx | Receiver failure/overload | Retry/backoff, receiver health/capacity |
| TCP/TLS timeout | Network, proxy, certificate, DNS | TCP/TLS diagnostics, proxy logs, retry |
| Deadline exceeded | `remote_timeout` hoặc network/receiver chậm | Batch duration/timeout, payload size và server logs |

**Chi tiết retry phụ thuộc phiên bản sender và giao thức.** Trong cấu hình Prometheus hiện hành, `retry_on_http_429` là tùy chọn experimental với mặc định `false`; không mặc định mọi 429 đều retry. Remote Write 2.0 spec cho phép retry 429 và yêu cầu retry 5xx với backoff, nhưng implementation phải được xác minh.

### 11.4. Không lẫn accepted với query-visible

Bước kiểm chứng cần cả hai bên:
1. Sender gửi batch, queue nhận ack và cập nhật `samples_total` / highest sent.
2. Receiver ghi nhận accepted samples/histograms/exemplars và HTTP status.
3. Backend hoàn tất ingress/validation/indexing/replication tùy kiến trúc.
4. Query remote backend đúng tenant/labelset/time range để thấy mẫu.
5. Nếu có gap, đối chiếu relabeling, dedup, receiver quota, data retention và latency của query layer.

`samples_total` tăng là bằng chứng **sender cho rằng đã gửi thành công**; không thay kiểm thử end-to-end từ góc nhìn người dùng.

## 12. Dashboard Grafana và PromQL cho remote_write

Một dashboard tốt không chỉ có một ô “remote write healthy”. Nó cần **mỗi hàng một destination/sender** để thấy đúng nguồn đang bị ảnh hưởng, và ít nhất các nhóm **lag, queue, throughput, errors, shards, sender WAL position**.

### 12.1. Bảng thiết kế 10 panels

| Panel | PromQL chính | Kiểu trình bày | Unit |
| --- | --- | --- | --- |
| Queue lag | `queue_highest_timestamp_seconds - queue_highest_sent_timestamp_seconds` | Time series theo destination | seconds |
| Sent data freshness | `time() - queue_highest_sent_timestamp_seconds` | Stat/Time series, chỉ khi đã có data | seconds |
| Samples pending | `prometheus_remote_storage_samples_pending` | Time series | samples |
| Watcher vs TSDB WAL | `prometheus_wal_watcher_current_segment` và `prometheus_tsdb_wal_segment_current` | Time series/Table | segment index |
| Successful float send rate | `rate(prometheus_remote_storage_samples_total[5m])` | Time series | samples/s |
| Permanent errors | `rate(prometheus_remote_storage_samples_failed_total[5m])` | Time series | samples/s |
| Retry events | `rate(prometheus_remote_storage_samples_retried_total[5m])` | Time series | attempts-related samples/s |
| Drops by reason | `sum by(remote_name,reason)(rate(...samples_dropped_total[5m]))` | Stacked bar/time series | samples/s |
| Batch p95 | `histogram_quantile(0.95,sum by(remote_name,le)(rate(...duration_seconds_bucket[10m])))` | Time series | seconds |
| Shard pressure | `shards`, `shards_desired`, `shards_max` | Time series | shards |

Các dấu `...` trong bảng là **mô tả rút gọn**, không phải metric names đầy đủ. Các đoạn bên dưới là PromQL có thể chỉnh theo nhãn thực.

### 12.2. Panel lag với điều kiện timestamp có giá trị

```promql
(
  clamp_min(
    prometheus_remote_storage_queue_highest_timestamp_seconds
    -
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
    0
  )
)
and
(
  prometheus_remote_storage_queue_highest_timestamp_seconds > 0
)
and
(
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
)
```

Chọn **Range/Time series** để quan sát lag tăng rồi giảm. Legend nên có ít nhất `instance` và `remote_name`; nếu `remote_name` không unique, thêm `url`/`cluster` được cho phép. Unit seconds; không đặt unit “milliseconds” trên giá trị tính bằng giây.

### 12.3. Panel pending và enqueue pressure

```promql
prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_enqueue_retries_total[5m])
```

Hai queries cần **hai trục hoặc hai panels** vì một chỉ số là samples đang chờ (gauge), một là enqueue failures/s (Counter rate). Nếu vẽ chung mà không tách unit, người đọc có thể hiểu sai.

Đánh dấu thời điểm deploy/restart/config reload trên dashboard để phân biệt spike tạm thời với degradation kéo dài.

### 12.4. Panel lỗi permanent và retry riêng

```promql
sum by (instance, remote_name) (
  rate(prometheus_remote_storage_samples_failed_total[5m])
)

sum by (instance, remote_name) (
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
```

Hai câu không nên cộng thành “mẫu lỗi” chung: chúng có mức độ nghiêm trọng và ý nghĩa khác nhau. Label sender phải được giữ khi có HA replicas, tránh làm mờ một replica lỗi bằng replica khỏe.

### 12.5. Panel phân loại dropped samples

```promql
sum by (instance, remote_name, reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

Legend như `{{instance}} / {{remote_name}} / {{reason}}` giúp thấy `dropped_series` do relabeling khác `too_old` và `unintentionally_dropped_series`. Nếu backend không export `reason` trong phiên bản cũ, ghi chú giới hạn và chỉ điều tra theo metric/HELP.

### 12.6. Panel shard pressure

```promql
prometheus_remote_storage_shards

prometheus_remote_storage_shards_desired

prometheus_remote_storage_shards_max
```

Khi desired bám/ vượt max trong nhiều phút cùng lag tăng, có thể sender thiếu năng lực — nhưng nếu receiver trả 429/503 thì tăng shards có thể làm tệ hơn. Bên cạnh đó hiển thị p95 batch duration để phân biệt queue bị chặn bởi receiver latency.

### 12.7. Panel data loại khác

Nếu `send_native_histograms`/RW2 hay `send_exemplars` được bật, thêm:

```promql
prometheus_remote_storage_histograms_pending

rate(prometheus_remote_storage_histograms_total[5m])

rate(prometheus_remote_storage_histograms_failed_total[5m])

prometheus_remote_storage_exemplars_pending

rate(prometheus_remote_storage_exemplars_total[5m])
```

Đừng kết luận “native histogram đang được chuyển đủ” chỉ từ float `samples_total`. Đơn vị của histograms là số histogram samples, không phải bucket counts.

### 12.8. Quy ước không giấu No data

Dashboard không tự dùng `or vector(0)` cho mọi panel. Nếu self-scrape bị hỏng, **không có metric** khác với **metric ghi nhận giá trị 0**:
- `samples_pending=0`: queue metric có mặt, hiện không còn float samples đợi trong shard queues.
- `samples_pending` vắng: sender self-metrics có thể không được scrape hoặc remote_write config không tồn tại.
- `samples_failed_total=0`: có Counter và chưa ghi failure kể từ khi khởi tạo (hoặc mới reset).
- `increase(samples_failed_total[5m])=0`: không thấy Counter tăng trong window, **không chứng minh receiver đã nhận dữ liệu**.

Dùng một panel riêng theo dõi `up{job="prometheus"}`/availability của self-scrape và trạng thái config remote_write.

## 13. Alerting rules: lag, backlog, permanent failures và drop

Các rules dưới đây là **mẫu giám sát sender**, giả định Prometheus có self-scrape và nhãn `remote_name`. Điều chỉnh thresholds/`for` theo SLO được phê duyệt và ingest scale. Đặc biệt, alert routes phải hoạt động **không phụ thuộc** vào remote receiver đang sự cố.

### 13.1. Rule group hoàn chỉnh tham khảo

```yaml
groups:
  - name: remote-write-health
    interval: 30s
    rules:
      - alert: PrometheusRemoteWriteLagging
        expr: |
          (
            prometheus_remote_storage_queue_highest_timestamp_seconds
            -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 120
          and
          prometheus_remote_storage_queue_highest_timestamp_seconds > 0
          and
          prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Remote write lag tại {{ $labels.instance }} / {{ $labels.remote_name }}'
          description: >-
            Độ trễ queue-to-sent vượt 120 giây liên tục 10 phút.
            Kiểm tra pending, retry, WAL watcher, shards và receiver health.
          runbook_url: 'https://runbooks.example.org/prometheus/remote-write-lag'

      - alert: PrometheusRemoteWriteNeverSent
        expr: |
          (prometheus_remote_storage_queue_highest_timestamp_seconds > 0)
          and
          (prometheus_remote_storage_queue_highest_sent_timestamp_seconds == 0)
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Remote write chưa gửi thành công {{ $labels.remote_name }}'
          description: >-
            Queue đã enqueue samples nhưng sent timestamp vẫn bằng 0.
            Kiểm tra cấu hình, quyền, HTTP errors và receiver compatibility.

      - alert: PrometheusRemoteWritePermanentFailures
        expr: |
          increase(
            prometheus_remote_storage_samples_failed_total[15m]
          ) > 0
        for: 2m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: 'Lỗi gửi không phục hồi ở {{ $labels.remote_name }}'
          description: >-
            Có samples gửi lỗi non-recoverable trong 15 phút gần đây.
            Xem HTTP response code, receiver logs và nhãn/metadata của samples.

      - alert: PrometheusRemoteWriteTooOldDrops
        expr: |
          increase(
            prometheus_remote_storage_samples_dropped_total{
              reason="too_old"
            }[15m]
          ) > 0
        for: 2m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: 'Remote write loại samples vì quá tuổi'
          description: >-
            Destination {{ $labels.remote_name }} tại {{ $labels.instance }}
            đang drop samples vượt sample_age_limit; kiểm tra data gap,
            WAL backlog và khả năng backfill.

      - alert: PrometheusRemoteWriteQueueBackpressure
        expr: |
          (
            prometheus_remote_storage_samples_pending > 100000
          )
          and
          (
            rate(
              prometheus_remote_storage_enqueue_retries_total[5m]
            ) > 0
          )
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Queue remote_write quá tải ở {{ $labels.remote_name }}'
          description: >-
            Pending trên 100000 samples cùng enqueue retries tăng.
            Đây là ngưỡng ví dụ; đối chiếu shards/capacity và WAL lag.
```

**Kiểm tra trước production:**
- PromQL so sánh không `bool` để alert chỉ sinh phần tử khi điều kiện đúng.
- `$labels.instance` và `$labels.remote_name` phải thực sự có trong output; không giả định mọi environment sử dụng cùng labels.
- Ngưỡng 100.000 samples chỉ là ví dụ, **không** dùng cho một queue max capacity vài nghìn.
- `for` kiểm tra điều kiện qua nhiều evaluations; `increase(...[15m])` có thể duy trì dương sau một failure đơn lẻ trong phần còn lại của cửa sổ.
- Nếu queue metrics **không có dữ liệu**, alerts trên có thể không firing. Cần giám sát self-scrape/missing metrics riêng.
- Trong một số thực tế, `samples_failed_total` tăng vì receiver reject ngay; không nhất thiết pending cao.
- Việc triển khai Alertmanager routing/silences/inhibitions nằm ngoài STEP 4 knowledge lesson.

### 13.2. Cảnh báo chưa có sample của một destination bắt buộc

Giả sử chỉ có một destination với name `longterm-a`:

```promql
absent(
  prometheus_remote_storage_samples_pending{
    remote_name="longterm-a"
  }
)
```

`absent` tạo tín hiệu khi selector rỗng. Nó **không** cho biết lý do: Prometheus self-scrape lỗi, destination chưa được cấu hình, metrics đổi tên, hoặc queue bị remove. Kết hợp `up` self-scrape và config/status kiểm tra trước khi sửa remote-write.

Trong nhiều Prometheus HA replicas, selector `remote_name` chỉ đủ để kết luận **mọi replicas** mất metric, không phát hiện một replica riêng bị mất nếu replica khác vẫn có metric. Cần kiểm tra inventory theo sender instance hoặc rule riêng cho expected targets.

### 13.3. Không lấy tốc độ retry làm bằng chứng data loss chắc chắn

Ví dụ:

```promql
rate(prometheus_remote_storage_samples_retried_total[5m]) > 1000
```

Có thể là một cảnh báo **degradation** nếu retries rate ổn định quá cao, nhưng không nên đặt `severity=critical` với thông điệp “đã mất 1000 mẫu/s”. Mỗi retry có thể được khôi phục thành công. Nhìn thêm lag, pending, failures, drops, recovery trend và receiver visibility.

### 13.4. Tách alert chất lượng native histograms

```yaml
- alert: PrometheusRemoteWriteHistogramFailures
  expr: |
    increase(
      prometheus_remote_storage_histograms_failed_total[15m]
    ) > 0
  for: 2m
  labels:
    severity: warning
    team: observability
  annotations:
    summary: 'Remote write native histogram gửi lỗi'
    description: >-
      Float samples có thể vẫn gửi thành công trong khi histogram samples lỗi.
      Kiểm tra giao thức, receiver histogram support và HTTP response.
```

Đây là **fragment của danh sách `rules:`**, chỉ ghép vào rule group hoàn chỉnh sau khi kiểm tra syntax. Đừng dùng rule này trên hệ không gửi native histograms rồi giả định thiếu metric đồng nghĩa 0 lỗi.

### 13.5. Kiểm thử rule trước rollout

```bash
promtool check rules remote-write-alerts.yml
promtool test rules remote-write-test.yml
```

`promtool check rules` kiểm tra cú pháp, còn `promtool test rules` cần bộ test có `input_series` và `alert_rule_test` phù hợp. Để test lag, cung cấp cặp gauges của **cùng labelset** và mốc 0/giá trị dương, kiểm tra pending/firing theo `for`.

Không chạy các commands này trong nhiệm vụ tạo Markdown; đó là hướng dẫn để người học thực hành trên file lab riêng với quyền phù hợp.

## 14. Các nhóm cấu hình tác động trực tiếp tới ba tín hiệu

Đây không phải hướng dẫn “tăng tất cả thông số khi lag cao”; mỗi tham số có tác động và chi phí riêng.

| Tham số | Vai trò | Rủi ro khi tăng/đổi sai |
| --- | --- | --- |
| `queue_config.capacity` | Buffer per shard trong RAM | RAM tăng, resharding chậm, không kéo dài WAL |
| `queue_config.max_shards` | Trần concurrency gửi | Receiver overload, 429/5xx, CPU/RAM tăng |
| `queue_config.min_shards` | Số shards khởi đầu/sàn | Overhead khi workload nhỏ |
| `queue_config.max_samples_per_send` | Cỡ batch tối đa | Payload quá lớn, timeout/receiver reject |
| `queue_config.batch_send_deadline` | Đợi trước khi gửi batch chưa đầy | Tăng độ trễ dữ liệu ở throughput thấp |
| `queue_config.min_backoff` | Đợi retry ban đầu | Quá ngắn gây retry storm, quá dài recovery chậm |
| `queue_config.max_backoff` | Trần backoff | Recovery chậm hoặc quá dồn dập tùy giá trị |
| `queue_config.retry_on_http_429` | Retry khi receiver rate limit (experimental) | Có thể tăng backlog trong outage kéo dài |
| `queue_config.sample_age_limit` | Bỏ samples quá tuổi | Tăng `dropped_total{reason="too_old"}` |
| `remote_timeout` | Timeout request gửi | Quá thấp làm retries, quá cao kéo dài request chậm |
| `protobuf_message` | RW1/RW2 message format | Receiver không hỗ trợ: reject/ingest thiếu |
| `write_relabel_configs` | Lọc/đổi nhãn trước gửi | Dữ liệu thiếu chủ đích hoặc regex sai |
| `send_native_histograms`/`send_exemplars` | Loại sample được gửi | Receiver không hỗ trợ hoặc chi phí tăng |

### 14.1. Một bản cấu hình staging để thử capacity/batch

```yaml
remote_write:
  - name: longterm-staging
    url: https://metrics-staging.example.org/api/v1/push
    queue_config:
      capacity: 12000
      min_shards: 1
      max_shards: 20
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
```

Đoạn này chỉ nhằm giải thích **tỷ lệ capacity/batch = 6** và giới hạn shards, chưa có TLS/auth/tenant policies. Không đề xuất nó làm cấu hình mặc định của mọi hệ.

### 14.2. Quy trình thay một tham số an toàn

1. Chọn một giả thuyết có bằng chứng (ví dụ desired shards chạm max, receiver CPU còn nhiều).
2. Ghi baseline 30–60 phút: lag, pending, send rate, retries/failures/drops, batch duration, RSS/CPU.
3. Xác minh receiver quota/backpressure/throughput budget.
4. Thay **một tham số** ở staging/canary; không tăng cả shards, batch và capacity cùng lúc.
5. Kiểm tra config/reload theo quy trình được phê duyệt.
6. So cùng time window/ingest rate; đo thêm memory và data visibility.
7. Nếu latency hoặc error rate xấu hơn, rollback.
8. Cập nhật runbook/owner và lưu bằng chứng.

Không dùng phương pháp “tăng capacity đến khi hết pending” vì pending có thể bị đẩy về WAL watcher và hệ có thể OOM.

### 14.3. Cẩn trọng với `sample_age_limit`

Theo cấu hình hiện hành, `sample_age_limit: 0s` nghĩa là **không áp dụng giới hạn tuổi theo tham số này**. Đặt `sample_age_limit: 1h` có thể drop dữ liệu hơn một giờ tuổi mà queue đọc tới sau outage; điều đó giảm khối lượng backlog nhưng **cố ý chấp nhận mất dữ liệu cũ**.

Không thay `sample_age_limit` để “sửa remote lag” khi chưa có quyết định của owner về tính đầy đủ dữ liệu. Nếu cần freshness quan trọng hơn history, phải ghi rõ **data loss policy**.

### 14.4. Thử retry 429 cần thỏa thuận receiver

Nếu receiver trả 429 và sender mặc định không retry, có thể có permanent failures. Bật `retry_on_http_429: true` khi phiên bản hỗ trợ sẽ thay đổi chính sách, có thể giúp phục hồi khi quota hồi lại, nhưng cũng kéo dài backlog và áp lực lên WAL.

Trước khi bật:
- Kiểm tra receiver `Retry-After` và giới hạn tenant.
- Xác nhận thời gian outage/retry không vượt khả năng recovery WAL.
- Đặt dashboard theo dõi `samples_retried_total`, pending/lag, drops.
- Chuẩn bị tăng quota/throttle sender ở **nguyên nhân gốc** thay vì chỉ retry mãi.

### 14.5. Đừng thay `protobuf_message` không có test

Nếu sender chuyển sang `io.prometheus.write.v2.Request` nhưng receiver chưa hiểu protobuf mới, sender có thể thấy 415 hoặc trong một số implementation lỗi 2xx không có ack headers. Phải test headers/sample visibility và compatibility trên staging; một nút “RW2 enabled” trong config không chứng minh backend đã ingest đúng.

## 15. Phân tích tình huống từ các mẫu tín hiệu

Phần này giúp chuyển một dashboard có nhiều đồ thị thành **chẩn đoán ban đầu**, nhưng mọi kết luận cần đối chiếu logs/receiver/backend.

### 15.1. Receiver timeout hoặc 503 trong 15 phút

Ví dụ số đo giả định:

```text
T0:
  pending: 5,000 samples
  lag: 4 s
  send rate: 10,000 samples/s
  retries rate: gần 0
T0+5m:
  pending: 190,000 samples
  lag: 210 s
  send rate: 800 samples/s
  retries rate: 16,000 attempts-related samples/s
  batch p95: 30 s
  receiver: 503/timeout
```

Diễn giải:
- Receiver hoặc đường truyền gặp lỗi recoverable.
- Sender thử lại và queue tăng vì ingress > delivery.
- Max shards có thể tăng do autoscaler, nhưng **nếu receiver 503 vì overload**, tăng shards có thể làm overload nặng hơn.
- Kiểm tra receiver request duration, CPU, index/backpressure, proxy timeout, TLS và network.

Khi khôi phục, theo dõi pending/lag giảm, không có `samples_failed_total` hay `samples_dropped_total{reason="too_old"}` tăng. Nếu đã vượt khả năng WAL recovery, kiểm tra data gaps riêng.

### 15.2. Queue rỗng nhưng permanent failure tăng

```text
pending: 0–100
lag: nhỏ hoặc không thấy
samples_failed_total: tăng đều
samples_retried_total: gần 0
remote logs: HTTP 400/403
```

Đây **không phải khỏe**. Receiver có thể từ chối samples **ngay** vì auth/tenant/invalid labels/protocol, nên pending không tăng nhiều. Xem `samples_failed_total` và logs, kiểm tra remote endpoint, token scope, HTTP body/schema, RW1/RW2 compatibility.

### 15.3. Samples pending cao nhưng batch latency thấp

```text
pending: 150,000
sent batch p95: 60 ms
samples sent rate: 8,000/s
samples in rate: 13,000/s
desired shards: 40
max shards: 20
```

Khả năng sender chưa đủ parallelism/bandwidth hoặc receiver có quota. Vì batch nhanh, có thể thử tăng concurrency trên staging **nếu receiver còn capacity** và RAM/bandwidth đủ, nhưng phải theo dõi 429/5xx sau thay đổi.

Không kết luận chỉ từ p95 mà không xem batch size thực và HOL blocking.

### 15.4. Pending thấp nhưng WAL watcher tụt rất xa

```text
samples_pending: 300
WAL writer segment: 18,420
WAL watcher segment: 18,350
queue highest timestamp: 10:00:00
highest sent timestamp: 09:59:59
Now: 10:25:00
```

Queue-to-sent lag ~1s có vẻ đẹp, nhưng queue đang xử lý **dữ liệu đã enqueued từ 25 phút trước**; watcher tụt sau TSDB WAL. `time()-sent_timestamp` ~25 phút cảnh báo sự khác biệt. Cần kết hợp segment gap, sender input rate và local scrape health.

**Đây là ví dụ quan trọng:** Một phép trừ hai timestamps queue có thể nhỏ trong khi **end-to-end freshness vẫn kém** vì queue chưa đọc tới WAL mới nhất.

### 15.5. Desired shards cao hơn max nhưng không có errors

Có thể receiver phản hồi thành công nhưng throughput chỉ kịp một phần lượng ingest. Kiểm tra:
- `samples_pending` và queue lag tăng theo giờ.
- `enqueue_retries_total` và segment gap.
- Băng thông/TLS/CPU sender và receiver.
- Server-side ingest quota.
- Workload tăng do cardinality sau deploy.

Nếu nâng max shards, làm theo canary và theo dõi thực tế. Nếu receiver không thể nhận nhanh hơn, **mở rộng receiver/giảm dữ liệu chủ đích** mới là hướng xử lý.

### 15.6. Mất dữ liệu do `sample_age_limit`

Ví dụ team đặt `sample_age_limit: 30m`, receiver outage 45 phút, khi kết nối lại:
- Một số samples quá 30 phút tuổi bị bỏ.
- `dropped_total{reason="too_old"}` tăng.
- Pending có thể giảm nhanh nhưng remote data có **gap**.

Đây có thể là đúng chính sách nếu team chỉ cần near-real-time và chấp nhận bỏ lịch sử cũ, nhưng **không đúng** với yêu cầu lưu giữ data đầy đủ. Cần ghi rõ SLO/RPO, không chỉ nhìn dashboard “recovered”.

### 15.7. Remote Write 2.0 migration lỗi một loại data

Giả sử:
- Float `samples_total` tăng đều.
- `histograms_failed_total` tăng.
- Receiver báo payload/unsupported schema.
- Remote dashboard SLO latency thiếu histogram.

Không gọi tuyến gửi khỏe chỉ vì sample count floats đẹp. Kiểm tra protobuf v1/v2, receiver ack headers cho histograms, bật `send_native_histograms`/conversion options và phiên bản receiver. Không fallback sang classic histogram mà không đo duplicate series/cost/trùng dữ liệu.

### 15.8. WAL disk gần đầy nhưng samples pending nhỏ

WAL tăng khi local scrape ingest nhiều, checkpoint/truncation, Head lifecycle hoặc remote watcher lag. Nếu pending nhỏ, vẫn cần xem segment positions, local disk usage, TSDB compaction, WAL replay và remote write failures. Không xóa WAL thủ công để “giải phóng queue”.

### 15.9. HA Prometheus replicas không tự khôi phục một sender bị mất

Hai Prometheus replicas có thể scrape cùng targets, mỗi replica có `external_labels.prometheus_replica` khác nhau, và cùng remote_write tới một backend. Nếu một replica lỗi:
- Replica còn lại có thể gửi dữ liệu, nhưng không bảo đảm mọi labelset, timestamp và exemplar đều giống.
- Backend có thể dedup HA replicas hoặc không, tùy cấu hình.
- Tổng samples sent có thể vẫn tăng, che một sender bị failure.
- Cần giám sát **per instance/replica** và kiểm tra receiver dedup/tenant.

Không dùng tổng hai replicas để kết luận “zero data loss” khi chưa hiểu HA protocol và gaps.

## 16. Kiểm chứng end-to-end tại remote receiver

### 16.1. Tại sao sender self-metrics là chưa đủ?

Sender ghi nhận HTTP exchange. Receiver có thể:
- Chấp nhận request nhưng xử lý async.
- Có ingest queue và index/cache trễ.
- Áp dụng tenant routing, quotas, dedup hoặc relabeling riêng.
- Không hỗ trợ một data type, hoặc response headers không đầy đủ.
- Có retention/query limits khác local TSDB.

**Phải kiểm tra nguồn dữ liệu tại receiver** khi cần bảo đảm tính đầy đủ, không chỉ dashboards của sender.

### 16.2. Chọn một canary metric ổn định

Một metric tự giám sát như:

```promql
up{job="prometheus"}
```

có thể dùng nếu write relabeling cho phép gửi `up`. Nhưng nó không chứng minh các metrics khác/histograms gửi đầy đủ; đây là một sentinel.

Chọn:
- Metric có series đều đặn, labels ổn định.
- Không chứa thông tin bí mật.
- Có mặt ở sender local và được policy cho gửi remote.
- Có cluster/replica/tenant dimensions rõ ràng.
- Có retention đủ dài để so cùng historical timestamp.

### 16.3. So đúng timestamp và labelset

Trên sender local và backend remote (nếu hỗ trợ PromQL API), lần lượt chạy:

```promql
up{job="prometheus"}

count_over_time(up{job="prometheus"}[30m])

timestamp(up{job="prometheus"})
```

Để so có ý nghĩa:
1. Cố định **evaluation timestamp**, không so hai lệnh “now” chạy cách nhau 30s.
2. Sử dụng cùng labelset sau external labels/relabeling/dedup theo thiết kế.
3. Chấp nhận backend remote có query aggregation/HA dedup riêng; không so raw series count trực tiếp nếu được thiết kế dedup.
4. Kiểm tra các samples được chấp nhận trong retention/window remote.
5. Với Counter, kiểm tra reset behavior và metric type; với histogram, kiểm tra bucket/native sample tương thích.

**Quan trọng:** `timestamp(up)` trả timestamp sample chọn theo instant selector. Nhưng nếu receiver có delay hoặc remote API chọn sample khác do staleness/lookback, query result khác không nhất thiết là data loss; đối chiếu raw samples tại cùng khoảng.

### 16.4. Đo remote visibility age

Nếu backend cung cấp PromQL/API và canary ổn định:

```promql
time() - timestamp(up{job="prometheus"})
```

được đánh giá **trên receiver** để ước tính tuổi sample mới nhất đang query được. Đây là “sample freshness tại backend” theo selector và query timestamp, không phải phép đo thuần remote-write network lag. Cần xác minh scrape interval, exporter timestamp, remote relabeling và time skew.

Không so `time() - timestamp(...)` của một series đang bị target down/stale và kết luận remote backend chậm khi chính sender không có sample mới.

### 16.5. Receiver-specific ingest telemetry

Với Mimir/Thanos Receive/Cortex/VictoriaMetrics/cloud provider, tìm các metrics của **receiver** liên quan:
- HTTP request rate/latency/code.
- Ingester append rate/success/failure.
- Per-tenant rate limit/quota, 429/5xx.
- Samples rejected due out-of-order/duplicate/timestamp-too-old.
- Ingest queue/replication, object storage write latency.
- Query visibility delay theo tenant.

Tên metrics khác nhau; **không invent một tên `remote_ingest_lag_seconds` chung** rồi xem nó luôn có trong mọi backend. Dùng docs đúng sản phẩm/version.

### 16.6. Khung bằng chứng đối chiếu

```text
SENDER:
  prometheus version/instance:
  remote_name / endpoint:
  queue highest timestamp:
  highest sent timestamp:
  samples pending:
  sent samples/s:
  failed/retried/dropped rates and reasons:
  WAL watcher vs writer segments:

RECEIVER:
  product/version/tenant:
  response code/headers:
  accepted samples per second:
  rejected samples by reason:
  ingest queue/replication status:
  query-visible newest sample timestamp:
  retention and remote relabeling:

CROSS-CHECK:
  metric/labels:
  exact UTC time window:
  expected vs observed samples:
  known dedup/HA semantics:
  missing-gap decision:
  owner / next action:
```

Không đưa raw bearer tokens, full tenant credentials hoặc logs chứa PII vào phiếu này.

## 17. Lab chỉ đọc: từ self-metrics đến nhận diện backlog

### 17.1. Chuẩn bị và giới hạn

Lab dành cho một Prometheus có remote_write đang hoạt động hoặc có bộ số liệu staging đã được phép đọc. **Không làm thí nghiệm phá receiver, chặn mạng, thay secret hoặc tăng queue trên production chỉ để nhìn lỗi**.

Điều kiện:
- Có quyền read-only tới Prometheus expression browser/API.
- Có self-scrape của sender `/metrics`.
- Biết expected remote_write destinations và nhãn thực.
- Có quyền đọc remote backend nếu phần đối chứng receiver được thực hiện.
- Xác định Prometheus version để phân biệt tên metrics cũ/mới.
- Đọc alerting/query chính xác với UTC timestamps.

### 17.2. Bước 1 — Xem self-metrics thực

Trong Prometheus expression browser:

```promql
prometheus_remote_storage_samples_pending

prometheus_remote_storage_queue_highest_timestamp_seconds

prometheus_remote_storage_queue_highest_sent_timestamp_seconds

prometheus_remote_storage_samples_total

prometheus_remote_storage_samples_failed_total

prometheus_remote_storage_samples_retried_total

prometheus_remote_storage_samples_dropped_total
```

Chọn **Table** để xem labelsets `job`, `instance`, `remote_name`, `url`, `reason`. Không chỉ xem graph vì các labels có thể bị legend che.

Nếu những metrics này không có:
- Kiểm tra `up` self-scrape.
- Xác nhận server đã cấu hình remote_write.
- Kiểm tra version/mode (Prometheus vs Agent/Alloy).
- Xem `/metrics` trực tiếp (khi được phép).
- Không tự điền số 0 vào mọi mục.

### 17.3. Bước 2 — Đo lag hợp lệ

Chạy:

```promql
(
  clamp_min(
    prometheus_remote_storage_queue_highest_timestamp_seconds
    -
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
    0
  )
)
and
prometheus_remote_storage_queue_highest_timestamp_seconds > 0
and
prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
```

Ghi value seconds cho từng destination, rồi chạy thêm:

```promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Câu hỏi:** Nếu queue lag 2s nhưng sent freshness 20m, có thể vì WAL watcher tụt sau hoặc không còn new samples; cần so WAL writer, remote input, self-scrape và hoạt động traffic.

### 17.4. Bước 3 — So queue pending và input/output rates

```promql
prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_samples_in_total[5m])

rate(prometheus_remote_storage_samples_total[5m])

delta(prometheus_remote_storage_samples_pending[10m])
```

Ghi chuỗi theo destination. Đừng gọi `rate(samples_in_total)-rate(samples_total)` là mất dữ liệu; chỉ dùng như dấu hiệu cơ chế backlog có đang tăng do input > output không.

### 17.5. Bước 4 — Xem phân loại lỗi

```promql
increase(prometheus_remote_storage_samples_failed_total[15m])

increase(prometheus_remote_storage_samples_retried_total[15m])

sum by (instance,remote_name,reason) (
  increase(prometheus_remote_storage_samples_dropped_total[15m])
)
```

Ghi riêng:
- Non-recoverable failures.
- Recoverable retries.
- Drops expected by relabeling.
- Drops unexpected như `too_old`.

Nếu không có errors trong lab, **đó là baseline khỏe** chứ không phải thiếu một bước cần cố ý phá receiver để tạo lỗi.

### 17.6. Bước 5 — Kiểm tra shards và latency

```promql
prometheus_remote_storage_shards

prometheus_remote_storage_shards_desired

prometheus_remote_storage_shards_max

rate(prometheus_remote_storage_sent_batch_duration_seconds_count[10m])
```

Và p95:

```promql
histogram_quantile(
  0.95,
  sum by (instance,remote_name,le) (
    rate(prometheus_remote_storage_sent_batch_duration_seconds_bucket[10m])
  )
)
```

Nếu `_count` gần 0, p95 ít có ý nghĩa; ghi **INSUFFICIENT_DATA** cho percentile thay vì gắn “p95=0”.

### 17.7. Bước 6 — WAL watcher

```promql
prometheus_tsdb_wal_segment_current

prometheus_wal_watcher_current_segment
```

Xác nhận nhãn của watcher và TSDB WAL khác nhau; không cố dùng phép trừ 2 metrics nếu labelsets không match. Có thể vẽ hai Time series cạnh nhau hoặc dựng phép join đúng identity theo nhãn và version sau kiểm chứng.

### 17.8. Bước 7 — Gọi API read-only (tùy chọn)

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_remote_storage_samples_pending'

curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=prometheus_remote_storage_samples_pending' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=30s'
```

Thay URL/time theo môi trường có dữ liệu. `query` trả Instant snapshot, `query_range` trả lịch sử. Những câu lệnh này **không được thực thi trong lúc soạn bài** và không thay đổi remote storage.

### 17.9. Bước 8 — Đối chứng receiver nếu có quyền

Lấy một metric canary đã được policy cho gửi:
- Query tại sender local theo fixed UTC timestamp.
- Query tại remote backend đúng tenant/labels/dedup.
- So cửa sổ có samples, timestamps và values.
- Nếu có discrepancy, ghi metadata receiver và investigation, không mặc định sender mất data.

### 17.10. Mẫu báo cáo lab

```text
PROMETHEUS_VERSION:
SENDER_INSTANCE:
REMOTE_NAME / URL:
EXPECTED_REMOTE_WRITE:
QUEUE_HIGHEST_TS:
HIGHEST_SENT_TS:
QUEUE_TO_SENT_LAG_SEC:
SENT_FRESHNESS_AGE_SEC:
PENDING_SAMPLES:
DELTA_PENDING_10M:
SAMPLES_IN_RATE:
SAMPLES_SENT_RATE:
FAILED_15M:
RETRIED_15M:
DROPPED_BY_REASON_15M:
SHARDS / DESIRED / MAX:
BATCH_P95_SECONDS:
WAL_WRITER_SEGMENT:
WAL_WATCHER_SEGMENT:
RECEIVER_VISIBLE_SAMPLE_TS:
RECEIVER_REJECT_ERRORS:
DATA_GAP_CHECK:
VERDICT: PASS | NEEDS_ACTION | INSUFFICIENT_DATA
```

**PASS** đòi có dữ liệu quan sát phù hợp và các chỉ số được diễn giải đúng; không điền số liệu giả lập vào phiếu rồi nói đã chạy lab thật.

## 18. Runbook vận hành: sender bị lag, queue đầy hoặc gửi lỗi

### 18.1. Mục tiêu và thứ tự ưu tiên

Khi nhận cảnh báo RemoteWriteLagging/TooOldDrops/PermanentFailures, mục tiêu là **khôi phục khả năng gửi dữ liệu mà không làm mất thêm samples và không khiến local Prometheus ngừng scrape**.

Thứ tự xử lý:
1. Xác nhận local ingestion và tính sẵn có của alerting.
2. Định danh **server + destination** gặp lỗi.
3. Đọc lag, pending, WAL watcher, retries/failures/drops và receiver response codes.
4. Ước lượng rủi ro mất dữ liệu do outage kéo dài vượt khả năng WAL.
5. Sửa nguyên nhân gốc receiver/network/auth/quota/sender config.
6. Xác minh throughput recovery và dữ liệu query-visible, không chỉ pending về 0.
7. Có owner, log sự cố, thời gian recovery và quyết định backfill/data gap.

### 18.2. Quy trình 12 bước on-call

1. **Kiểm tra ảnh hưởng:** Remote backend đang phục vụ alerting, dashboards, SLO hay chỉ lưu trữ lịch sử? Nếu local alerts vẫn hoạt động thì phải duy trì khả năng đó.
2. **Xác nhận instance:** `up` sender self-scrape, `remote_name`, `url`, cluster, tenant và replica. Không điều tra nhầm endpoint.
3. **Đo queue lag:** Hiệu `queue_highest_timestamp_seconds - queue_highest_sent_timestamp_seconds` với điều kiện hai timestamps hợp lệ.
4. **Đo freshness:** `time() - highest_sent_timestamp`, so nguồn mới đến/ingestion và watcher position; tránh lầm dữ liệu cũ không còn traffic với sender bị chậm.
5. **Đo pending:** `samples_pending`, xu hướng 10–30 phút và `enqueue_retries_total`.
6. **Kiểm tra WAL backlog:** `prometheus_wal_watcher_current_segment` so với `prometheus_tsdb_wal_segment_current` và server logs.
7. **Phân loại lỗi:** `samples_failed_total`, `samples_retried_total`, `samples_dropped_total` theo `reason` và histograms/exemplars nếu có.
8. **Xem HTTP/receiver:** 401/403/404/415/429/5xx/timeout, proxy/TLS/auth, tenant quota, per-receiver ingest metrics và logs.
9. **Đo năng lực gửi:** `samples_total`/s, `sent_batch_duration_seconds`, shard actual/desired/max, RSS/CPU/network; quyết định sender hay receiver mới là nút thắt.
10. **Bảo vệ WAL/data:** Nếu outage kéo dài, kích hoạt phương án DR/backfill đã phê duyệt; không xóa WAL hoặc tự disable remote_write.
11. **Khôi phục có kiểm soát:** Phối hợp owner receiver, thử thay **một** tham số/thao tác cấu hình trên staging/canary nếu cần, theo dõi pending/lag/counters và chuẩn bị rollback.
12. **Đối chứng end-to-end:** Query cùng metric/timestamps ở sender và remote backend, phân loại gap tạm thời vs không phục hồi, lập biên bản và cập nhật thresholds/runbook.

### 18.3. Quyết định theo HTTP status

| Nhóm lỗi | Biện pháp đầu tiên | Điều nên tránh |
| --- | --- | --- |
| 401/403 | Kiểm tra secret/tenant permission/rotation | Tăng max shards, retry vô hạn |
| 404/415 | Xác minh URL path, protocol v1/v2, proxy route | Gửi lại cùng payload lỗi liên tục |
| 400/422 | Đọc receiver validation logs, labels, out-of-order/duplicates | Xóa series labels tùy tiện để né lỗi |
| 429 | Quota/rate limit, retry config và receiver scaling policy | Tạo retry storm làm receiver sập thêm |
| 5xx | Receiver logs/resource, retry/backoff và recovery capacity | Gọi là permanent loss khi chưa có bằng chứng |
| TLS/DNS/timeout | Network, trust chain, DNS, proxy/LB | Tắt TLS verification để “sửa nhanh” |
| Samples too old | `sample_age_limit`, WAL backlog, incident length | Đổi age limit rồi tuyên bố dữ liệu đầy đủ |
| Ack mismatch RW2 | Response headers, receiver implementation | Tin 2xx là đầy đủ khi header chỉ 0 hoặc không phù hợp |

### 18.4. Khi nào phải coi là data loss incident?

Báo escalation khi có một hoặc nhiều bằng chứng:
- `samples_failed_total` tăng do lỗi non-recoverable.
- `samples_dropped_total{reason="too_old"}` hoặc unexpected drops tăng.
- Outage dài hơn khả năng WAL giữ records chưa gửi, kèm gap tại receiver.
- RW2 receiver nhận không đủ samples/histograms/exemplars theo các header/metrics được xác minh.
- Remote query thiếu samples ở timestamp cố định dù sender local có, đã loại trừ relabeling/dedup/retention/query lag.

**Không** suy ra mất data chỉ từ pending tăng hoặc một lần HTTP 503. Nhưng cũng không khẳng định “zero loss” chỉ từ pending đã giảm.

### 18.5. Những thao tác không nên thực hiện

- Xóa `wal`, `chunks_head` hoặc completed block để giải phóng queue.
- Tự sửa Prometheus config production khi chưa có quyền/thử nghiệm an toàn.
- Tắt TLS verify, bỏ authentication hoặc public admin API để “cho gửi lại”.
- Tăng `max_shards`/`capacity` hàng loạt khi receiver đang trả 429/503.
- Giảm `sample_age_limit` hoặc set giá trị nhỏ để xóa backlog khi chưa chấp nhận data loss.
- Bật `retry_on_http_429` mà không kiểm tra receiver quota/retry plan.
- Dùng log chứa secrets/tenant credentials/raw series nhạy cảm trong ticket công khai.
- Cố gây outage trên production chỉ để test một alert.
- Lấy một metric `samples_total` ở receiver A rồi coi receiver B cũng khỏe.
- Khẳng định mọi mất dữ liệu có thể khôi phục bằng cách tăng retention local.

### 18.6. Mẫu ticket/postmortem

```text
INCIDENT_UTC_START:
SENDER_INSTANCE / CLUSTER:
REMOTE_NAME / RECEIVER_URL:
PRODUCT_VERSIONS / PROTOCOL:
TENANT / AUTH_METHOD (without secrets):
LOCAL_SCRAPE_HEALTH:
WAL_WRITER_SEGMENT:
WAL_WATCHER_SEGMENT:
QUEUE_HIGHEST_TS:
HIGHEST_SENT_TS:
LAG_SECONDS:
SENT_FRESHNESS_AGE_SECONDS:
PENDING_AND_DELTA:
INPUT_RATE / OUTPUT_RATE:
BATCH_LATENCY_P95:
SHARDS_ACTUAL / DESIRED / MAX:
HTTP_STATUS_DISTRIBUTION:
FAILED / RETRIED / DROPPED_BY_REASON:
HISTOGRAMS_AND_EXEMPLARS_STATUS:
RECEIVER_ACCEPTANCE_AND_INGEST:
REMOTE_QUERY_VISIBLE_TIMESTAMP:
WAL_RECOVERY_RISK:
SUSPECTED_ROOT_CAUSE:
AUTHORIZED_CHANGE_AND_ROLLBACK:
DATA_GAP_VERIFIED:
RECOVERY_TIMESTAMP:
FOLLOW_UP_OWNER:
```

## 19. Bài tập tình huống có đáp án

### Bài 1 — Lag và send duration

Một queue lag 8 phút nhưng p95 batch duration chỉ 80ms. Có mâu thuẫn?

**Đáp án:** Không. Batch request nhanh nhưng queue vẫn có thể backlog rất lớn vì ingress vượt send throughput hoặc WAL watcher tụt sau. Lag là khoảng cách tiến độ timestamp; duration là thời gian gửi một batch.

### Bài 2 — Pending không phải toàn bộ WAL backlog

`samples_pending=3.000` nhưng WAL watcher lùi 100 segments so với WAL writer. Có thể có hàng triệu samples chờ không?

**Đáp án:** Có thể. Pending chỉ đếm samples trong shard queues, không bao gồm tất cả WAL records chưa được watcher đưa vào queues. Chênh segment chưa thể chuyển thành số samples/giây chính xác.

### Bài 3 — Tính queue lag

Enqueued timestamp 1.800.000.120; highest sent timestamp 1.800.000.000. Lag?

**Đáp án:** 120 giây. Đây không phải HTTP request latency và không chứng minh mọi sample trước mốc sent đã gửi đủ.

### Bài 4 — Queue mới khởi động

`queue_highest_sent_timestamp_seconds=0` còn highest enqueue timestamp >0. Tính `time()-sent` ra con số rất lớn; có phải remote lag hàng thập kỷ?

**Đáp án:** Không. Gauge có thể khởi tạo 0 khi chưa gửi thành công. Cần kiểm tra trạng thái never-sent, lỗi HTTP và pending, không diễn giải epoch 0 như timestamp sample thật.

### Bài 5 — Queue lag gần 0 nhưng data cũ 20 phút

Hai queue timestamps chênh nhau 1 giây, nhưng `time()-sent` = 1200 giây. Điều tra gì?

**Đáp án:** WAL watcher có thể tụt sau hoặc nguồn ingest thực sự không còn mẫu mới. Xem WAL writer/watcher, samples input, self-scrape và clock skew. Queue lag không đại diện end-to-end freshness khi chưa enqueue dữ liệu mới nhất.

### Bài 6 — Pending tăng dương liên tục

`delta(samples_pending[10m])` khoảng +60.000. Điều này nói gì?

**Đáp án:** Số samples trong queue tăng khoảng 60.000 theo phép `delta`; không phải 60.000 samples đã mất. So rates input/output và segment gap.

### Bài 7 — Ingress 15.000/s, sent 10.000/s

Sau 20 phút, backlog lý thuyết tăng bao nhiêu nếu không có drop và giữ rates ổn định?

**Đáp án:** (15.000 − 10.000) × 1200 = **6.000.000 samples**. Số mẫu pending in-memory có thể không tới 6 triệu do queue capacity chặn WAL watcher.

### Bài 8 — Catch-up

Backlog 600.000 samples, incoming 10.000/s, sent 12.000/s. Tối thiểu lý thuyết bao lâu để tiêu backlog?

**Đáp án:** 600.000/(12.000−10.000)=300s=5 phút, chỉ khi send surplus ổn định và backlog đã đo đủ, không chỉ pending.

### Bài 9 — Retry 5xx tăng

`samples_retried_total` tăng, `samples_failed_total` không tăng, pending đang giảm. Có thể dữ liệu đã tới đủ không?

**Đáp án:** Có thể. Retry không đồng nghĩa mất vĩnh viễn. Nhưng cần đối chiếu unexpected drops, WAL horizon và query-visible data trước khi kết luận đầy đủ.

### Bài 10 — Pending bằng 0 nhưng failed tăng

Receiver trả 403 vì token sai, queue nhanh chóng xử lý lỗi non-recoverable. Pending thấp có nghĩa khỏe?

**Đáp án:** Không. `samples_failed_total` tăng là tín hiệu nghiêm trọng; kiểm tra auth/tenant và receiver logs, không tăng shards.

### Bài 11 — Dropped reason `dropped_series`

Metric này tăng sau một `write_relabel_configs` có action `keep` chỉ gửi một subset. Có phải lỗi?

**Đáp án:** Không nhất thiết. Có thể đó là drop **có chủ đích**. So policy với inventory metric mong đợi, không lẫn với `too_old` hoặc `unintentionally_dropped_series`.

### Bài 12 — Dropped reason `too_old`

Sender sau outage 45 phút bắt đầu drop samples do `sample_age_limit=30m`. Cần báo gì?

**Đáp án:** Có dữ liệu lịch sử bị loại theo policy; cảnh báo data loss risk, kiểm tra receiver data gaps, nguyên nhân outage, và quyết định backfill/retention với owner.

### Bài 13 — Shards desired > max

`shards_desired=60`, `shards_max=30`, queue pending tăng, receiver có CPU idle và không có 429/5xx. Hướng thử?

**Đáp án:** Kiểm tra network/send batch và resource budget; có thể thử tăng `max_shards` có kiểm soát trên staging/canary rồi đo latency/errors/RAM. Không khẳng định tăng max luôn tốt nếu receiver bị bottleneck khác.

### Bài 14 — Desired vượt max nhưng 429 dày

Receiver từ chối nhiều requests vì quota. Có nên tăng shards?

**Đáp án:** Không ưu tiên. Tăng concurrency có thể làm 429/overload nặng hơn. Phối hợp quota/throttle/batching và retry policy với receiver owner.

### Bài 15 — Phân biệt enqueue retry và sample retry

`enqueue_retries_total` tăng nhưng `samples_retried_total` không đổi. Ý nghĩa?

**Đáp án:** Enqueue đang bị chặn do shard queue đầy; không phải bằng chứng HTTP retries. Kiểm tra capacity/resharding/WAL watcher và send throughput.

### Bài 16 — Capacity = 10.000, max batch = 2.000

Tỷ lệ buffer/batch?

**Đáp án:** 5:1. Nằm trong heuristic khoảng 3–10 lần batch từ hướng dẫn tuning, nhưng không bảo đảm phù hợp mọi receiver.

### Bài 17 — 20 shards, capacity 10.000

Có thể buffer tối đa bao nhiêu sample slots trong shards, bỏ qua đang-send?

**Đáp án:** Xấp xỉ 200.000 slots. Đây không phải hard bound cho WAL backlog hoặc tổng RAM.

### Bài 18 — Sample send p95 cao nhưng requests/s thấp

Receiver phản hồi 2 giây/batch nhưng chỉ có 10 samples mỗi phút, queue không tích. Đây có luôn là outage không?

**Đáp án:** Không. Receiver có latency cao nhưng workload nhỏ có thể chưa vi phạm freshness SLO; cần xem requirements, `batch_send_deadline`, lag và data visibility. Vẫn cần xử lý nếu SLO yêu cầu nhanh hơn.

### Bài 19 — Byte/sample ratio quá lớn

`bytes_total/samples_total` cao trên system dùng native histograms. Kết luận label compression kém?

**Đáp án:** Chưa đủ. Payload có histograms/exemplars/metadata với kích thước khác floats. So data types, batching và chi phí bytes theo receiver, không coi số chia là kích thước một float sample chuẩn.

### Bài 20 — WAL outage hơn hai giờ

Receiver không nhận dữ liệu nhiều giờ, sender sau khi hồi phục pending giảm về 0. Có chắc không mất dữ liệu?

**Đáp án:** Không. Tài liệu Prometheus cảnh báo WAL có thể truncate records chưa gửi sau outage dài, dẫn tới gap. Kiểm tra `too_old`/failed/dropped, watcher và receiver query gaps; xử lý backfill theo quy trình nếu cần.

### Bài 21 — Bật Remote Write 2.0

Sender chọn `io.prometheus.write.v2.Request` nhưng receiver cũ trả 2xx không có Written headers, remote query thấy thiếu samples. Có nên coi gửi thành công?

**Đáp án:** Không. Có nguy cơ receiver không decode đúng message; kiểm tra 2.0 spec, `Content-Type`, response headers/415, sender/receiver version và thử ở staging. Không dùng 2xx đơn lẻ để chứng minh data completeness.

### Bài 22 — 202 Accepted

Receiver gửi 202 nhưng chưa trả đầy đủ Written headers. Có luôn là lỗi vi phạm 2.0 spec không?

**Đáp án:** Không nhất thiết. Đặc tả cho receiver xử lý **asynchronous** một số ngoại lệ với 202 khi chưa biết counts ngay; cần kiểm tra trạng thái ingest và lỗi qua kênh receiver khác.

### Bài 23 — Native histogram lỗi, float khỏe

`samples_failed_total=0`, `histograms_failed_total>0`. Hệ khỏe?

**Đáp án:** Không toàn diện. Histogram samples có đường gửi lỗi riêng; có thể làm thiếu latency distributions/SLO. Kiểm tra receiver/protobuf/native histogram support và dashboard.

### Bài 24 — Một replica lỗi, một replica khỏe

Tổng `sum(samples_total)` vẫn tăng. Có đủ để chứng minh cả cụm HA khỏe?

**Đáp án:** Không. Giữ label `instance`/replica, kiểm tra từng destination và HA dedup/tenant semantics. Một sender bị lỗi có thể bị che bởi sender còn lại.

### Bài 25 — Thiếu metric self-scrape

`prometheus_remote_storage_samples_pending` không trả kết quả. Có nên ép bằng `or vector(0)` rồi cho dashboard xanh?

**Đáp án:** Không. Missing data có thể vì self-scrape down, remote_write chưa cấu hình, hoặc metric khác phiên bản. Phải kiểm tra `up` và inventory; zero không tương đương absent.

### Bài 26 — Bật `retry_on_http_429`

Bật retry 429 có thể giải quyết mất data tự động không?

**Đáp án:** Không bảo đảm. Nó có thể chuyển permanent rejection thành retry/backpressure, nhưng receiver quota và WAL recovery vẫn giới hạn. Phải kiểm tra rate-limit policy, backoff và backlog.

### Bài 27 — Đo “độ trễ” bằng timestamp series

Team dùng `time()-highest_sent_timestamp` để cảnh báo, một service scrape ngừng hoàn toàn theo kế hoạch nên alert firing dù queue rỗng.

**Đáp án:** Đây là **sample freshness**, không thuần queue lag. Phải có điều kiện expected input/source freshness và thiết kế chính sách khi không có lưu lượng.

### Bài 28 — Khi nào PASS?

Sau thay đổi `max_shards`, pending giảm và lag giảm nhưng failed_total tăng, remote query thiếu 10 phút dữ liệu.

**Đáp án:** Chưa PASS; hiệu năng gửi có thể cải thiện nhưng data completeness bị vi phạm. Cần phân tích rejects/drops, khôi phục data nếu có thể và rollback nếu cấu hình gây failure.

## 20. Checklist trước khi nghiệm thu remote_write monitoring

- [ ] Biết đường đi scrape → WAL → watcher → queues → HTTP → receiver.
- [ ] Có dashboard và alerts giám sát **mỗi destination**/Prometheus instance riêng.
- [ ] Đã xác minh `remote_name`/`url` và các labels nhận diện sender, không aggregate che lỗi.
- [ ] Có đường giám sát sender **độc lập** với remote receiver đang được giám sát.
- [ ] `queue_highest_timestamp_seconds` và `queue_highest_sent_timestamp_seconds` được hiểu là Unix timestamps, không phải durations.
- [ ] Không diễn giải gauge timestamp 0 là một sample xảy ra ở Unix epoch.
- [ ] Queue lag được tính bằng hiệu timestamps của cùng destination.
- [ ] Sample freshness `time()-highest_sent_timestamp` được phân biệt với queue lag.
- [ ] Biết queue lag thấp có thể che WAL watcher đang tụt sau.
- [ ] Có quan sát `samples_pending` và xu hướng tăng/giảm, không chỉ ngưỡng cứng.
- [ ] Có theo dõi `enqueue_retries_total` để phát hiện shard queue blocking.
- [ ] Biết pending là phần trong RAM queues, không phải toàn bộ WAL backlog.
- [ ] Có quan sát WAL writer vs watcher segment theo version hỗ trợ.
- [ ] Có sent throughput `rate(samples_total)` và so với samples input.
- [ ] Có histogram batch duration, dùng p95 với window đủ events.
- [ ] Không gọi batch latency là end-to-end remote sample freshness.
- [ ] `samples_failed_total` và `samples_retried_total` nằm trên **hai panels/cảnh báo riêng**.
- [ ] `samples_dropped_total` được xem theo `reason`, tách `dropped_series` chủ đích và unexpected drops.
- [ ] Nếu gửi native histograms/exemplars, có metrics riêng và không chỉ nhìn float samples.
- [ ] Self-metrics absent không được biến thành 0 bằng fallback chung.
- [ ] Không coi pending=0 là bằng chứng remote backend đủ mọi dữ liệu.
- [ ] `shards`, `shards_desired` và `shards_max` được theo dõi cùng errors/receiver capacity.
- [ ] Khi max shards bị chạm, đã xác định receiver/network/sender bottleneck trước khi tăng.
- [ ] Capacity/batch sizing được đo kèm RSS/CPU, không tăng vô hạn.
- [ ] `sample_age_limit` có policy rõ, biết giới hạn này có thể chủ động drop samples quá tuổi.
- [ ] `retry_on_http_429` được xử lý theo version/receiver quota; không coi luôn retry mặc định.
- [ ] Giới hạn cửa sổ WAL recovery được đưa vào runbook outage kéo dài.
- [ ] Không xóa WAL, blocks hoặc disable remote_write tùy tiện để giải phóng backlog.
- [ ] Đã phân biệt Remote Write 1.0/2.0 và kiểm tra receiver compatibility trước khi đổi protobuf.
- [ ] Với RW2, có quy trình kiểm tra Written headers và ngoại lệ `202 Accepted`.
- [ ] Có cách đọc receiver HTTP logs, per-tenant ingest rate/quota/reject reasons.
- [ ] Có metric canary và phương pháp so sender/receiver cùng timestamp/labels.
- [ ] Biết HA replica dedup/remote tenant có thể khiến raw series counts khác.
- [ ] Có alert lag, never-sent, permanent failures, unexpected drops và backpressure thích hợp.
- [ ] Ngưỡng pending/lag/`for` dựa trên workload/SLO, không sao chép cứng từ ví dụ.
- [ ] Đã kiểm tra `promtool check rules` và unit tests trước production nếu có triển khai rules.
- [ ] Nếu chưa có staging/receiver access, ghi **INSUFFICIENT_DATA**, không giả lập PASS.
- [ ] Có owner, canary, rollback, alert routing độc lập và post-incident report.
- [ ] Không để lộ URLs nội bộ, credentials, tenant IDs hoặc labels nhạy cảm trong ticket công khai.
- [ ] Báo kết luận rõ **PASS / NEEDS_ACTION / INSUFFICIENT_DATA**, phân biệt delivery recovered và data gap.

## 21. Tài liệu tham khảo chính thức

- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): mô hình WAL→sharded queues, backpressure, giới hạn dữ liệu khi outage dài, memory/CPU và cách chọn capacity, shards, batch, backoff.
- [Prometheus — Configuration, remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `name`, `url`, `queue_config`, `remote_timeout`, `protobuf_message`, `sample_age_limit`, `retry_on_http_429`, `write_relabel_configs`, histogram/exemplar options.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/remote_write_spec/): định dạng gửi samples và semantics retry.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/): message `io.prometheus.write.v2.Request`, acknowledgement headers, partial writes, 202 và 429/5xx; kiểm tra trạng thái experimental của bản 2026.
- [Prometheus source — queue manager metrics](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go): tên metrics chính xác `samples_failed_total`, `samples_retried_total`, `samples_dropped_total{reason}`, timestamps, pending, shards, batch duration.
- [Prometheus source — remote write storage](https://github.com/prometheus/prometheus/blob/main/storage/remote/write.go): queue/storage timestamps và ghi chú metric global deprecated.
- [Prometheus — TSDB storage](https://prometheus.io/docs/prometheus/latest/storage/): WAL/Head/block lifecycle, retention và các giới hạn phục hồi local.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): timestamp, instant/range queries, staleness và No data.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `delta`, `deriv`, `histogram_quantile` và xử lý Counters/Gauges.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): so sánh, vector matching, `and`, `by` và ý nghĩa giữ nhãn.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, labels, annotations, và điều kiện firing.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): kiểm tra các alerts có pending/firing bằng `promtool test rules`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): truy vấn snapshot/range và kiểm tra samples theo thời gian.
- [Grafana Labs — Troubleshooting remote write](https://grafana.com/blog/how-to-troubleshoot-remote-write-issues-in-prometheus/): phân tích WAL watcher position, sharding, highest timestamps, pending, retries, receiver bottlenecks.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): dựng panels Instant/Range, variables và Query inspector.
- [Prometheus Operator — Prometheus Remote Write Behind](https://runbooks.prometheus-operator.dev/runbooks/prometheus/prometheusremotewritebehind/): runbook cảnh báo sender tụt sau và các tín hiệu liên quan.
- [Prometheus Operator — Prometheus Remote Write Desired Shards](https://runbooks.prometheus-operator.dev/runbooks/prometheus/prometheusremotewritedesiredshards/): cách nhận diện desire/max shard pressure.
