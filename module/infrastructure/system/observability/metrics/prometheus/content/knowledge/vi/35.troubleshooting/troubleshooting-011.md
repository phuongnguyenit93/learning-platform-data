# remote_write bị tồn đọng và phân biệt lỗi bên gửi với lỗi bên nhận

## 1. Tình huống: Prometheus local khỏe nhưng Grafana tập trung thiếu dữ liệu

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus dùng scrape và service discovery/relabeling để thu metrics dạng time series, ghi vào TSDB/WAL, tính PromQL/recording/alerting rules, rồi có thể chuyển samples qua `remote_write` đến một backend tập trung để lưu dài hạn hoặc truy vấn đa cụm. Dữ liệu **local có đủ** không đảm bảo dữ liệu **remote được nhận, lưu và truy vấn kịp**.

Giả sử 09:00, Grafana ở hệ thống tập trung bắt đầu có khoảng trống. Prometheus edge vẫn có `up=1`, CPU bình thường và query local `rate(http_requests_total[5m])` ra dữ liệu mới. Tuy nhiên:

```promql
prometheus_remote_storage_samples_pending
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

cho thấy backlog và tuổi sample gửi thành công tăng. Ngay lập tức tăng `max_shards` lên 200 có thể **làm nặng tình hình** nếu receiver đang quá tải hoặc sender sắp OOM do bộ đệm lớn hơn.

**Mục tiêu bài học** là xác định **điểm bắt đầu lỗi** trước khi thay tham số: sender thu đủ samples không, có đưa vào remote queue không, request qua mạng/proxy thành công không, receiver có chấp nhận không, và samples sau cùng đã **queryable** chưa?

### Kết quả học tập

Sau bài này, bạn có thể:

1. Đọc đúng kiến trúc `remote_write` theo WAL, queue, shards, backoff và HTTP.
2. Phân biệt **backlog, lag, retry, drop, error, receiver ACK và remote visibility**.
3. Xây decision tree từ symptoms PromQL/logs/HTTP codes để định vị lỗi.
4. Kiểm sender: scrape, TSDB, WAL, write relabel, queue memory, CPU, network và shutdown.
5. Kiểm transport: DNS, TLS/mTLS, auth, proxy, path, HTTP 429/5xx, connection timeouts.
6. Kiểm receiver: ingestion quotas, cardinality, timestamp validation, out-of-order, capacity, storage và tenant routing.
7. Điều chỉnh `queue_config` dựa trên throughput, memory và receiver capacity, không theo phỏng đoán.
8. Thiết kế dashboard, SLO, cảnh báo, synthetic canary và quy trình khôi phục/rollback.

> **Phạm vi an toàn:** Các URLs/credentials/thresholds trong bài là ví dụ cho môi trường **lab/staging được cấp phép**. Ưu tiên thao tác **đọc trạng thái**; không tự xóa WAL/TSDB, không ép receiver nhận dữ liệu cũ, không vô hiệu hóa TLS, không tắt auth hoặc tăng concurrency trên production khi chưa có change approval.

## 2. Năm ranh giới cần tách khi điều tra

```mermaid
flowchart LR
  A["Exporters / SD"] -->|"scrape"| S["Prometheus local TSDB"]
  S -->|"WAL reader"| Q["Remote queue manager"]
  Q -->|"shards/batch/retry"| T["DNS/TLS/Proxy/Network"]
  T -->|"Remote Write POST"| R["Receiver ingest/API"]
  R -->|"Index/store/cache"| V["Remote query visibility"]
  V -->|"PromQL"| G["Grafana"]
```

| Ranh giới | Dữ liệu có thể quan sát | Nếu lỗi |
| --- | --- | --- |
| Source → local TSDB | `up`, append samples/s, metric family | Không có input để gửi |
| Local WAL → queue | WAL reader progress, pending/enqueued | Sender bị nghẽn/đọc chậm |
| Queue → HTTP | Shards, sent/retried/failed, request duration | Sender, transport hoặc rate limit |
| HTTP → receiver ingest | HTTP status, ingest counters/rejections | Receiver từ chối/quá tải hoặc yêu cầu sai |
| Receiver ingest → query | Accepted vs stored/queryable, sample age | Indexing/tenancy/cache/retention |

**Không quy trách nhiệm chỉ từ một metric.** `samples_pending` tăng không đồng nghĩa “sender có bug”; nó có thể là hậu quả **receiver chậm**. `HTTP 2xx` cũng chưa chứng minh series nhìn thấy qua remote query.

## 3. Remote Write không phải scrape, Remote Read hay OTLP

| Cơ chế | Ai khởi tạo? | Endpoint/đường dữ liệu | Phạm vi |
| --- | --- | --- | --- |
| Prometheus scrape | Prometheus → exporter | GET `/metrics` | Thu thập source metrics |
| Remote Write | Sender → receiver | HTTP POST Remote Write | Đẩy samples/metadata/exemplars/histogram theo config |
| Remote Read | Querying Prometheus → remote | Remote Read API | Đọc raw series để truy vấn |
| OTLP/HTTP | OpenTelemetry SDK/Collector → receiver | `/v1/metrics` hoặc route cụ thể | Gửi OTel metrics, khác wire format |
| Federation | Parent Prometheus → leaf | GET `/federate` | Scrape selected instant series |

Nếu receiver là **Prometheus server** đã bật `--web.enable-remote-write-receiver`, route là `POST /api/v1/write`; receiver này theo tài liệu Prometheus **không được khuyến nghị để thay toàn bộ scrape cho tải lớn**. Backend như Mimir, Thanos Receive hoặc một dịch vụ SaaS có endpoint, tenancy, quotas và hành vi khác. <https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver>.

**Không POST một JSON PromQL hoặc OTLP payload** tới Remote Write URL để “thử”; Remote Write dùng protobuf nén Snappy và HTTP headers theo protocol. Những lỗi 400/415 có thể chỉ ra **payload/protocol mismatch** chứ không phải network.

## 4. Đường đi WAL → shards và ảnh hưởng lẫn nhau

Tài liệu [Prometheus Remote Write tuning](https://prometheus.io/docs/practices/remote_write/) mô tả mỗi remote destination có **queue manager riêng**: đọc từ WAL, map series reference tới labels, phân mẫu vào các shard queues rồi gửi batches HTTP song song.

```text
Prometheus TSDB WAL
   |
   +--> Remote A queue: shard 1 / shard 2 / ... -> A endpoint
   |
   +--> Remote B queue: shard 1 / shard 2 / ... -> B endpoint
```

Một shard queue đầy có thể chặn việc đọc thêm WAL cho **queue manager của destination đó**. Receiver A bị chậm không có nghĩa receiver B luôn thất bại, nhưng cả hai có thể tranh tài nguyên CPU/RAM/WAL/host network nên vẫn có ảnh hưởng gián tiếp.

### Những thành phần dùng RAM

- Cache từ series ID trong WAL tới labelsets.
- Mỗi shard có buffer với `capacity` và batch tối đa `max_samples_per_send`.
- HTTP connections, nén và retry state.
- TSDB head/labels/các queries còn dùng RAM độc lập.

Một ước lượng **tương đối**, không phải dự báo RSS chính xác:

\[
\text{Queue buffer footprint} \propto \text{shards}\times
(\text{capacity}+\text{max samples per send})
\]

Vì vậy tăng `capacity` và `max_shards` cùng lúc có thể làm OOM ngay khi cần khôi phục backlog nhất.

## 5. Phân loại “tồn đọng” thành ba khái niệm

| Chỉ số | Ý nghĩa | Không chứng minh |
| --- | --- | --- |
| `samples_pending` | Samples đang chờ trong các queue shards | Không phản ánh toàn bộ WAL chưa đọc hoặc remote visibility |
| Highest enqueued timestamp − highest sent timestamp | Khoảng cách timestamp mà queue đang tụt lại | Không tự đo bytes/batch hoặc dữ liệu receiver đã query được |
| `time() - highest sent timestamp` | Tuổi của sample có timestamp lớn nhất được sender báo gửi thành công | Có thể lớn khi nguồn **nhàn rỗi** không tạo samples |

Tài liệu và metric names có thể khác theo version/distribution. Không gọi pending=0 là “không có backlog WAL” khi queue không đọc được, không có data đầu vào hoặc metric bị stale.

### Một ví dụ

```text
Time now:                12:00:00
WAL newest sample:       11:59:55
Highest enqueued:        11:58:40
Highest successfully sent: 11:57:00
Remote query canary:     11:54:00

Queue gap:          100s (enqueued vs sent)
Sender sample age:  180s
Remote visibility:  360s
```

Khoảng khác nhau cho thấy có thể tồn tại **hai điểm chậm**: sender gửi tụt lại và receiver query data trễ hơn. Không giải quyết cả hai bằng một flag.

## 6. Điều tra theo thứ tự để giữ bằng chứng

1. Ghi thời điểm lỗi, affected clusters/replicas/remote destinations và last-known-good sample.
2. Kiểm Prometheus process và local `up`/app metric freshness.
3. Kiểm mỗi `remote_write` queue có thực sự tồn tại/đang chạy.
4. So pending, highest queued/sent timestamps, sent rate, retries/failures/drops.
5. Xem HTTP status code/timeout/TLS logs của sender, gateway và receiver.
6. Xem receiver ingest accepted/rejected/throttled/queued rates và tenant capacity.
7. Query **một canary metric trên remote backend**; so with local sample identity/timestamp.
8. Kiểm sampling/relabelling/tenant/series labels nếu query rỗng dù HTTP thành công.
9. Ghi số liệu baseline trước thay đổi, chọn hành động ở đúng failure domain.
10. Quan sát phục hồi cho tới khi backlog drain, data freshness/coverage đạt SLO.

**Không xóa WAL, reset PVC hoặc disable remote_write chỉ để làm đồ thị pending xuống 0.** Điều đó có thể xóa bằng chứng và phá đường recovery.

## 7. Decision tree một trang cho on-call

```mermaid
flowchart TD
  A["Global Grafana missing/old data"] --> B{"Local Prometheus có sample mới?"}
  B -->|Không| C["Điều tra scrape/SD/TSDB/source trước"]
  B -->|Có| D{"Remote queue active và đang sent?"}
  D -->|Không| E["Config, write_relabel, WAL, queue state"]
  D -->|Có nhưng lag| F{"HTTP status/error?"}
  F -->|"Timeout / DNS / TLS"| G["Transport: routing, proxy, cert, auth"]
  F -->|"401/403/404/415/400"| H["Request/auth/path/protocol/sample validation"]
  F -->|"429 / 5xx"| I["Receiver quota/capacity, retry/backoff"]
  F -->|"2xx"| J{"Remote query thấy canary mới?"}
  J -->|Không| K["Receiver index/storage/tenant/cache/filter"]
  J -->|Có| L["Grafana datasource, query labels/time range"]
```

Không chỉ dựa vào “local has data?” theo `up`. Cần query **metric family của nguồn bị ảnh hưởng** vì target scrape có thể `up=1` nhưng family đã bị drop bởi metric relabel hoặc exporter thay tên.

## 8. Bảng dấu hiệu: sender, network, receiver, query

| Dấu hiệu | Khả năng ưu tiên | Xác minh |
| --- | --- | --- |
| Local metric rỗng, remote rỗng | Source/scrape/TSDB | Targets, SD, relabel, local query |
| Local tươi, sent rate=0, không có request errors | Remote config disabled, write relabel, WAL reader/queue, metric absent | Config/metrics/logs |
| Pending tăng, retries tăng, receiver 5xx | Receiver/gateway unavailable | Server logs, readiness, saturation |
| Pending tăng, 429 | Throttling/quota | Sender policy, receiver limits, Retry-After |
| 401/403 | Token, tenant, authorization | Identity/scope/gateway logs |
| 404 | Sai endpoint/path/route flag | URL rewrite, API endpoint |
| 400/415 | Payload/schema/invalid samples | Protobuf version, labels/timestamps, headers |
| TLS x509 | CA/SAN/expiry/mTLS | Cert chain/client identity |
| 2xx nhưng remote query rỗng | Receiver visibility/index/tenant/write_relabel | Canary identity và remote query |
| Một remote lỗi, remote khác tốt | Destination-specific | Compare queues by remote name |
| Cả hai remote lỗi sau CPU OOM | Sender/global resource | RSS, TSDB head, node/network |

Đây là **ưu tiên điều tra**, không phải quy tắc quy kết tuyệt đối: một HTTP 5xx có thể do ingress proxy chứ không phải TSDB backend; 400 có thể do proxy validation hoặc receiver sample validation.

## 9. Ghi nhận baseline trước khi thay queue_config

Với mỗi remote destination và mỗi Prometheus replica, ghi:

| Trường | Ví dụ đo |
| --- | --- |
| Nhận diện | `cluster,replica,remote_name,url` (không ghi token) |
| Sample append rate | samples/s local trong 5–15m |
| Remote sent rate | samples/s sau HTTP successes |
| Pending và enqueued/sent timestamp gap | counts, seconds |
| Failed/retried/dropped rate | samples/s theo reason |
| Shards actual/desired/max | count |
| HTTP status, duration, bytes | proxy/sender/receiver theo labels thực |
| RSS/CPU/WAL/PVC | bytes, %, disk headroom |
| Receiver accepted/rejected | receiver-specific |
| Canary remote visibility age | seconds |

Một bản ghi số liệu **trước/sau** giúp biết đổi `max_shards` có tăng throughput thật hay chỉ tạo thêm 429/5xx.

## 10. Phân biệt dữ liệu local “tươi” và input rate thật sự

```promql
# Success/failure của các scrape targets.
up{job=~"checkout|node-exporter"}

# Rate samples đã append vào TSDB local (nếu self-metrics này có).
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Tuổi sample một metric đại diện.
time() - timestamp(http_requests_total{job="checkout"})
```

### Các bẫy

- `up=1` không chứng minh một custom metric family vẫn tồn tại.
- `samples_appended/s` không phải events/s; một counter có thể đại diện hàng nghìn requests.
- `time()-timestamp(metric)` rỗng khi series biến mất; thiếu data không phải freshness bằng 0.
- Nếu ingestion từ OTLP/remote write và app metric có explicit timestamps, sample timestamp có thể cũ dù local vừa append.

**Chỉ chuyển sang remote queue sau khi đã chứng minh source metrics mới thực sự có trong local TSDB.**

## 11. Dashboard tối thiểu để quan sát từng remote destination

Một bảng điều khiển tốt cần tách `cluster`, `replica` và `remote_name`/`url`. Không chỉ tổng hợp mọi destination thành một số.

```promql
# Pending: số samples đang nằm trong shard queues.
prometheus_remote_storage_samples_pending

# Timestamps của sample mới nhất đã xếp hàng và gửi thành công.
prometheus_remote_storage_queue_highest_timestamp_seconds
prometheus_remote_storage_queue_highest_sent_timestamp_seconds

# Số shard đang hoạt động và shard đề xuất.
prometheus_remote_storage_shards
prometheus_remote_storage_shards_desired
prometheus_remote_storage_shards_max
```

**Chú thích version:** `queue_highest_timestamp_seconds` và một số tên metrics, labels có thể khác ở Prometheus version/distribution. Xác minh `/metrics` của binary đang chạy; không sao chép panel rỗng rồi kết luận remote healthy.

### Cách trình bày

| Hàng | Panels | Mục đích |
| --- | --- | --- |
| Trạng thái | Remote last-sent age, pending, error rate | Có trễ/lỗi không? |
| Throughput | Samples in/s, sent/s, failed/retried/s | Dữ liệu vào hay ra nghẽn? |
| Parallelism | Actual/desired/max shards, queue capacity | Đã chạm giới hạn concurrency? |
| Hạ tầng | Sender CPU/RSS/WAL, receiver CPU/RAM/tenant usage | Resource bottleneck |
| End-to-end | Local canary vs remote query timestamp | ACK có tới người truy vấn? |

## 12. `samples_pending` là một gauge, không phải toàn bộ số mẫu chưa gửi

```promql
prometheus_remote_storage_samples_pending{remote_name="primary"}
```

Gauge cho biết **mẫu đang chờ trong các shard queues** ở thời điểm scrape. Nếu WAL reader tắc, queue chưa kịp enqueue dữ liệu mới, pending có thể không tăng đúng mức **tổng WAL backlog**.

### Ví dụ gây hiểu nhầm

```text
Remote A:
  samples_pending = 0
  sent rate = 0
  highest-sent age = 1200s
  local append rate = 20000/s

Không thể kết luận "không backlog".
Có thể remote queue đã bị dừng/không cấu hình,
chưa đọc WAL, drop qua write relabel hoặc metrics stale.
```

**Không đặt alert chỉ `samples_pending > 0`**: batch bình thường luôn có một lượng pending. Cần kết hợp tốc độ tăng, timestamps, error rate và SLO receiver visibility.

## 13. Hai phép đo lag cần hiểu về thời gian

```promql
# Khoảng cách source enqueued so với successfully sent:
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)

# Tuổi sample mới nhất đã gửi thành công:
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Các phép trừ mặc định match theo **toàn bộ labelset**. Nếu hai gauges có labels khác nhau, PromQL có thể trả vector rỗng; khi đó dùng `on(...)` hay recording rules chuẩn hóa **theo identity thực**. Không dùng `ignoring(remote_name)` làm mất cặp remote, vì có thể trộn A và B.

### Khi không có input mới

Nếu một cluster hoàn toàn nhàn rỗi, highest-sent age có thể tăng mà không phải lỗi. Muốn kết luận, cần một **heartbeat metric có sample định kỳ**, hoặc so có dữ liệu mới thực sự đi vào WAL. Không giả định mọi target app đều luôn tạo mẫu.

### Khi queue chưa từng gửi

Gauge có thể bằng 0 theo implementation, khiến `time()-0` thành con số cực lớn. Dashboard nên phân biệt `never-sent` với `lag≥threshold`; xem `highest_sent_timestamp > 0` và `absent` riêng.

## 14. Tỷ lệ gửi thành công và input khác nhau có lý do hợp lệ

Các metrics thường gặp:

```promql
rate(prometheus_remote_storage_samples_in_total[5m])

rate(prometheus_remote_storage_samples_total[5m])

rate(prometheus_remote_storage_samples_failed_total[5m])

rate(prometheus_remote_storage_samples_retried_total[5m])

rate(prometheus_remote_storage_samples_dropped_total[5m])
```

Tên counter/labels phải được xác minh với version thực. Trong Prometheus source, `samples_failed_total` thường tính **lỗi gửi không thể phục hồi**, `samples_retried_total` tính lỗi có thể retry, và `samples_dropped_total` có thể do write relabel, tuổi sample hoặc reference ID; chúng **không giống nhau**.

### Vì sao `samples_in_total` khác `samples_total`?

- Batching: samples in và sent không khớp từng giây.
- Write relabel lọc một số series **theo chủ đích**.
- Một số data types như exemplars/histograms có counters riêng.
- Sender đang catch-up backlog: sent/s tạm cao hơn new-input/s.
- Queue bị kẹt: input/s vẫn cao nhưng sent/s thấp.

**Không tính “loss = samples_in - samples_total” trong cửa sổ 1 phút** rồi tuyên bố dữ liệu mất; cần chú ý pending, queue age, dropped/failed và cửa sổ phục hồi.

## 15. Dấu hiệu lỗi có thể phục hồi so với mất dữ liệu thực

| Metric/response | Ý nghĩa ưu tiên | Hành động |
| --- | --- | --- |
| `samples_retried_total` tăng | Lỗi được retry, backlog có thể recover | Xem 429/5xx/timeout, queue và window |
| `samples_failed_total` tăng | Nonrecoverable sending failures | Chặn nguồn lỗi, đánh giá data loss |
| `samples_dropped_total{reason=...}` tăng | Samples không được gửi sau WAL read | Kiểm write relabel, too old, unknown ref |
| Pending tăng, dropped không tăng | Dữ liệu **đang chờ**, chưa chắc mất | Tính RPO risk và capacity |
| Sent/s tăng sau recovery | Queue đang drain | Theo dõi receiver load, freshness |
| Receiver accepted tăng, remote query vẫn cũ | Ingest/index/query lag | Kiểm receiver tier/cache/tenant |

**Cẩn trọng:** “Retry có thể phục hồi” chỉ đúng nếu backlog còn trong cửa sổ WAL/retention thực tế và sender vẫn đang hoạt động. Không có cam kết lưu vô hạn.

## 16. Retry semantics và status codes từ protocol

Theo [Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/) và [Remote Write 2.0 experimental specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/):

| HTTP status | Diễn giải thông thường | Hành vi sender |
| --- | --- | --- |
| 2xx | Request được xử lý thành công ở API layer | Không retry chỉ vì HTTP success |
| 400 | Invalid samples/labels/timestamps/payload | Không retry nguyên request mù quáng |
| 401 | Thiếu/sai authentication | Sửa sender auth |
| 403 | Thiếu quyền tenant/route/quota policy | Sửa authorization, không tăng backoff |
| 404 | Sai URL path, rewrite hoặc endpoint disabled | Kiểm routing và receiver config |
| 413 | Payload vượt body size | Kiểm batch/request limits |
| 415 | Content-Type/encoding/protobuf không hỗ trợ | Kiểm protocol negotiation |
| 429 | Rate limit/quota | Retry **tùy sender policy/version** và bảo vệ receiver |
| 5xx | Receiver/gateway error, thường có khả năng retry | Retry backoff, đồng thời chữa receiver |
| TCP/TLS timeout | Network, proxy hoặc receiver không trả kịp | Kiểm path/timing/retry impact |

### Một bẫy nghiêm trọng

HTTP `400` có thể do **chỉ một tập samples không hợp lệ** trong batch lớn. Một số receivers hỗ trợ partial writes; log receiver và protocol 2.0 written-count headers giúp hiểu số mẫu được chấp nhận. Không tự retry mãi toàn bộ batch 400 vì có thể lặp lại lỗi và tăng tải.

## 17. HTTP 429: retry hay drop không có câu trả lời chung

Trong một số phiên bản Prometheus, `queue_config.retry_on_http_429` có mặc định `false` và được đánh dấu experimental; hành vi còn phụ thuộc chính sách sender/version và receiver. **Kiểm docs/binary hiện hành**, không giả định 429 luôn được retry.

```yaml
remote_write:
  - url: https://receive.example.invalid/api/v1/push
    name: primary
    queue_config:
      retry_on_http_429: false
```

### Hai quyết định cần cân bằng

**Retry 429:** có cơ hội giảm mất samples khi rate limit tạm thời, nhưng nếu receiver liên tục ít capacity hơn sender input, backlog cứ tăng đến WAL risk, RAM và disk pressure.

**Không retry 429:** sender có thể tiến tiếp qua batches; có thể mất samples bị throttled theo protocol/implementation, phải coi là **data loss policy**, không phải tối ưu miễn phí.

Nếu receiver trả `Retry-After`, hỗ trợ của sender không đồng nhất; xác minh implementation. Giải pháp bền vững là **giảm input, sửa quota hoặc tăng receiver capacity**, không chỉ đổi boolean.

## 18. HTTP 5xx: xác định lỗi nằm ở ingress hay backend

Một response `503 Service Unavailable` có thể đến từ:

- Ingress/gateway không tìm thấy healthy receiver Pod.
- Receiver tenant-distributor quá tải.
- Backend ingester/TSDB lỗi hoặc full disk.
- Proxy connection pool kiệt, max connections đạt giới hạn.
- Dependency object storage/metadata store không hoạt động.

### Triangulation

1. Sender log: endpoint, status, duration, request ID nếu có.
2. Gateway log: upstream target/status vs downstream status; biết `503` do ai phát.
3. Receiver log: request accepted/rejected, tenant, error class.
4. Receiver metrics: CPU/RSS, capacity, request queue, 5xx, throttling.
5. Backend storage/index: writable/quorum/compaction/disk/object store.

**Không tự tăng max_shards** nếu receiver đã trả 5xx vì overload. Nhiều concurrent batches có thể làm 503 tăng nhanh hơn.

## 19. HTTP 401/403 và cơ chế tenant routing

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

### Điều cần kiểm

- Token/credential path có tồn tại, được đọc và đã rotate đúng không?
- Token audience/scope có đúng tenant?
- Receiver dùng authorization header hay custom tenant header?
- Reverse proxy có strip/chuyển header không?
- Sender có gửi tới đúng regional/tenant endpoint không?
- mTLS client cert (nếu dùng) có SAN và CA đúng?
- App proxy/IAM có đổi chính sách gần thời điểm lỗi?

**Đừng dùng một token admin toàn cục để làm 403 biến mất.** Chỉ cấp scope Remote Write cần thiết, không log credential vào ticket/artifact.

## 20. HTTP 404/415: phân biệt endpoint bị tắt với sai wire format

Remote Write receiver Prometheus dùng `/api/v1/write` khi bật `--web.enable-remote-write-receiver`; Thanos/Mimir/compatible SaaS có route khác.

```text
Prometheus receiver:
  /api/v1/write                 Remote Write protocol
  /api/v1/otlp/v1/metrics       OTLP/HTTP metrics, khác giao thức
```

**404:** Có thể URL bị rewrite, path sai, backend đứng sau load balancer không bật receiver hoặc ingress route chưa có. Kiểm upstream mapping trước khi thay config Prometheus.

**415:** Receiver không hỗ trợ Content-Type, compression hoặc protobuf message hiện dùng. Prometheus có cấu hình `protobuf_message` chọn `prometheus.WriteRequest` (Remote Write 1.0) hoặc `io.prometheus.write.v2.Request` (Remote Write 2.0) theo phiên bản. Không nâng v2 chỉ để “tăng hiệu năng” khi receiver chưa hỗ trợ.

**Không thử POST thủ công bằng JSON hay payload rỗng** rồi kết luận 415 do receiver hỏng; đó là lỗi ở phép thử, không phải remote write hợp lệ.

## 21. TLS handshake, DNS và network timeout phải điều tra theo thứ tự

Một sender có thể báo `context deadline exceeded` hoặc `connection reset by peer` mà receiver không hề log request. Chạy kiểm tra **từ network namespace của sender** hoặc debug Pod cùng network/security context trong lab.

```text
Prometheus Pod
  -> DNS lookup receiver hostname
  -> TCP 443 / outbound proxy
  -> TLS handshake / SNI / client certificate
  -> HTTP POST /write path
  -> Receiver gateway / auth
  -> Backend ingester
```

### Bảng khoanh vùng

| Triệu chứng | Kiểm tra đầu |
| --- | --- |
| `no such host` | DNS resolver/service/egress policy |
| `i/o timeout` trước connect | Routing, firewall, NetworkPolicy, target IP/port |
| `x509: certificate signed by unknown authority` | CA bundle/certificate chain |
| `x509: certificate is valid for X, not Y` | URL hostname/SNI/SAN |
| `tls: bad certificate` | mTLS client identity, cert/key rotation |
| `connection refused` | Listener/service endpoint/port |
| `EOF`/`connection reset` | Proxy or server connection closes, timeout/body limits |
| `context deadline exceeded` khi POST | `remote_timeout`, proxy/receiver latency, backpressure |

**Không thêm `insecure_skip_verify: true` để sửa certificate**. Nếu đường kết nối được TLS terminate ở gateway, kiểm tiếp proxy→receiver có bảo mật phù hợp và không bypass direct endpoints.

## 22. Kiểm tra connectivity an toàn, không giả lập protocol bằng curl JSON

Trong lab đã cấp quyền, chỉ chạy những lệnh **không gửi dữ liệu thật** để kiểm transport:

```bash
# Kiểm DNS của hostname đã phê duyệt.
getent hosts receive.example.invalid

# Kiểm TLS chain/SNI và thời hạn certificate; không in secrets.
openssl s_client \
  -connect receive.example.invalid:443 \
  -servername receive.example.invalid \
  -brief </dev/null
```

`openssl s_client` chỉ chứng minh đường TLS tới endpoint; nó **không** có Remote Write payload/auth hợp lệ, không chứng minh receiver ingest.

### Vì sao không `curl -XPOST /api/v1/write -d '{}'`?

Đó là payload **không đúng protocol**. Receiver trả 400/415 là kết quả bình thường. Muốn test end-to-end hãy dùng **Prometheus sender/Collector remote write exporter** với một synthetic metric canary ở staging, rồi query backend.

### Tránh lộ secrets

Đừng bật `curl -v` trên command có Authorization token vào CI logs; kiểm lỗi 401/403 qua gateway sanitized logs và credential reference.

## 23. Kiểm phía gửi trước khi đổ lỗi receiver

### Checklist sender

1. Remote Write config có được load sau thay đổi không? `prometheus_config_last_reload_successful`.
2. `remote_write` có đúng `url`/`name` và enabled mode?
3. Có `write_relabel_configs` lọc metric đang kiểm?
4. `external_labels` đã thay khiến receiver/tenant query selector khác?
5. Remote queue self-metrics đang present và có timestamp mới?
6. Local TSDB có family cần gửi không?
7. WAL còn giữ sample chưa gửi? Có thông báo replay/truncation/reader errors?
8. Sender CPU/RAM/disk/FD/network sockets có bị giới hạn?
9. `queue_config` có chạm `max_shards` và queues capacity?
10. Sau rollout/restart, đã theo dõi remote queue manager khởi động/reshard?

### Dấu hiệu kết luận sender

- Lỗi xuất hiện **trước HTTP** (không có outgoing requests ở proxy/receiver).
- `samples_dropped_total` tăng do `write_relabel` hoặc sample age.
- Config không chứa destination đang mong đợi hoặc queue stopped.
- Sender OOM/CPU throttling/chạm FD limit; receiver có capacity còn dư.

Không vì “sender có metrics pending” mà khẳng định **sender là nguyên nhân gốc**. Pending có thể là phản ứng bình thường khi receiver throttle.

## 24. `write_relabel_configs`: dữ liệu biến mất có thể là chủ đích

Trong Prometheus, write relabeling được áp **sau external labels** và trước khi gửi tới remote.

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "http_requests_total|up"
        action: keep
```

Chỉ metric names match regex được giữ. Local Prometheus vẫn query được một family khác, nhưng remote không nhận family đó vì **policy**, không phải transport failure.

### Một lỗi phổ biến

```yaml
write_relabel_configs:
  - source_labels: [cluster]
    regex: prod-hcm
    action: keep
```

Nếu `cluster` chỉ được thêm qua `external_labels`, rule có thể hợp lệ; nhưng nếu label đổi từ `prod-hcm` sang `production-hcm`, toàn bộ series bị lọc. Không tự chuyển `action: keep` thành `drop` để làm queue hoạt động!

### Kiểm chính xác

So `/api/v1/status/config` hoặc deployed rendered config (chỉ read-only với quyền), relabel output/expected series, sender dropped counters và receiver query. **Một query remote rỗng với queue healthy** có thể do write relabel.

## 25. `sample_age_limit`: một cơ chế bỏ dữ liệu cũ có chủ ý

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    queue_config:
      sample_age_limit: 0s
```

Theo config reference, `0s` là mặc định **không đặt giới hạn tuổi** trong queue option này; khi đặt giá trị dương, samples **cũ hơn giới hạn sẽ không được gửi**, kể cả khi receiver có thể nhận.

### Khi outage kéo dài

Nếu receiver mất 45 phút và `sample_age_limit: 30m`, một số backlog trở thành quá cũ và bị drop theo policy. Tăng `max_shards` sau khi dữ liệu đã drop **không phục hồi** samples đó.

### Tradeoff

- Giới hạn tuổi có thể bảo vệ remote backend khỏi việc replay quá lâu hoặc phù hợp RPO policy.
- Nhưng giới hạn quá thấp biến outage ngắn thành **mất lịch sử** dù WAL vẫn còn.
- Khi thay option phải có owner approval, ghi RPO, test queue recovery trong staging.

## 26. Đồng hồ, timestamp và out-of-order samples

Receiver có thể từ chối batch vì:

- Sample timestamp quá xa trong tương lai so receiver clock.
- Sample quá cũ so TSDB acceptance window/retention.
- Duplicate sample tại cùng labelset/timestamp nhưng khác value.
- Out-of-order timestamp cho cùng logical series.
- Một số labels bị đổi/mất khiến nhiều senders bị gộp identity.

### Checklist

1. Đồng bộ NTP/clock ở senders và receivers.
2. Kiểm explicit timestamps của exporter/OTel SDK.
3. So `cluster`/`replica`/`instance` sau relabel và receiver dedup.
4. Đọc receiver error logs có metric/tenant/timestamp details không chứa PII.
5. Kiểm nhiều Prometheus replicas cùng gửi **cùng labelset**.
6. Kiểm queue replay sau restart và remote receiver idempotency.
7. Nếu bật out-of-order window, ghi rõ backend/version/cost trước khi thay đổi.

**Không tự bật allow-out-of-order hay nới retention để “chữa 400”** nếu nguyên nhân là identity collision giữa HA senders.

## 27. HA: hai replicas phải có identity và dedup contract rõ

```text
Exporter ──scrape──> Prometheus replica 0 ──RW──> Backend
         └─scrape──> Prometheus replica 1 ──RW──> Backend
```

Nếu hai replicas gửi các samples có **labels giống hệt** và timestamps tương tự, receiver có thể:

- Gặp duplicate/out-of-order errors.
- Nhân đôi logical series hoặc samples tùy storage model.
- Dựa vào HA dedup logic với labels chính xác để chọn một replica.

### Mẫu external labels

```yaml
global:
  external_labels:
    cluster: prod-hcm
    replica: "0"
```

Replica khác dùng `replica: "1"`. Backend HA dedup (nếu có) có thể yêu cầu label names/semantics riêng; **không tự xóa replica label** từ sender cho “giảm cardinality” nếu backend dựa vào nó.

### Khi chỉ một replica tồn đọng

So CPU, WAL/queue metrics, network path, token và timestamps riêng theo replica. Tổng `sum(samples_pending)` across replicas che mất “replica 1 đang tụt”.

## 28. Remote Write 1.0 và 2.0: tương thích protocol phải được xác minh

Prometheus config hiện đại có thể chọn:

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    protobuf_message: prometheus.WriteRequest
```

hoặc `protobuf_message: io.prometheus.write.v2.Request` **nếu sender và receiver cùng hỗ trợ**.

### So sánh

| Thuộc tính | Remote Write 1.0 | Remote Write 2.0 |
| --- | --- | --- |
| Protobuf message | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Metadata | Có cấu hình cơ chế riêng | Payload mới hỗ trợ metadata/start time tốt hơn |
| Native histograms/exemplars | Phụ thuộc flags/version | Có representation/semantics được mở rộng |
| Written-count response headers | Không phải guarantee của 1.0 receiver | Cơ chế xác nhận count theo spec 2.0 |
| Compatibility | Hầu hết receivers lâu đời hỗ trợ | Phải kiểm receiver/proxy version |

Tại thời điểm tài liệu tham chiếu (tháng 12/2026), [Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/) còn gắn nhãn **experimental**. Không mặc định triển khai v2 trên môi trường chưa thử end-to-end.

## 29. Remote Write 2.0: HTTP 2xx và written-count headers

Đặc tả 2.0 mô tả các response headers:

```text
X-Prometheus-Remote-Write-Samples-Written: <count>
X-Prometheus-Remote-Write-Histograms-Written: <count>
X-Prometheus-Remote-Write-Exemplars-Written: <count>
```

Khi sử dụng message v2, các headers giúp phân biệt **thành phần đã được ghi** và partial write cases. Nhưng:

- Receiver/HTTP proxy phải tuân chuẩn; không phải mọi vendor hỗ trợ giống nhau.
- `202 Accepted` với xử lý async có thể **chưa đảm bảo** số mẫu đã được lưu/query.
- Sender v1 với receiver v1 không có cùng nghĩa headers.
- 2xx là **API-level ACK**, không đồng nhất với query visibility nếu storage index/cache bất đồng bộ.

**Cẩn trọng khi thay protocol:** một receiver v1 không xác minh content-type có thể trả 2xx sai cho payload v2. Cần test canary và header/accepted-count behavior, không dùng một request thành công giả tạo để thông qua production change.

## 30. Bẫy partial write: một batch có thể vừa nhận vừa từ chối

Ví dụ batch có 2.000 samples:

```text
1.900 valid samples
100 invalid timestamps / labels
Receiver accepts 1.900, rejects 100
HTTP status: non-2xx theo partial-write contract
```

Nếu sender retry toàn batch, receiver cần idempotent handling với phần đã được ghi. Một receiver có thể từ chối toàn request, một số hệ thống ghi partial trước khi báo lỗi. Chính sách retry phụ thuộc error code và protocol.

### Cách điều tra

1. Giữ request ID/tenant/time range, không log raw series labels nhạy cảm.
2. Xem receiver accepted/rejected counters và reason.
3. Với v2, xem written-count headers nếu thực sự hỗ trợ.
4. Tách một job/metric family gây invalid sample.
5. Sửa source timestamps, identity, label validity.
6. Query remote canary và sample coverage sau fix.

Không tính mỗi lần HTTP `400` là **2.000 samples mất** khi receiver đã partial write; ngược lại không coi 1.900 accepted là đủ để bỏ qua 100 rejected.

## 31. WAL backlog và nguy cơ mất dữ liệu sau outage kéo dài

Tài liệu [Remote Write tuning](https://prometheus.io/docs/practices/remote_write/) cảnh báo: nếu remote endpoint không hoạt động đủ lâu, dữ liệu chưa gửi có thể bị **truncation/compaction WAL**, với mô tả ngưỡng thực hành khoảng **hai giờ** cho implementation được tài liệu đó đề cập.

### Diễn giải đúng

- **WAL không phải queue vô hạn hay SLA giữ dữ liệu 2h tuyệt đối.**
- Thời gian có nguy cơ mất còn phụ thuộc version, checkpoint/segment lifecycle, storage pressure, sender downtime, queue state và configuration.
- Nếu receiver mất dữ liệu vì `write_relabel_configs` hoặc nonrecoverable 400, **không cần chờ hai giờ** mới có loss.
- Nếu remote lag trên một giờ, không coi hệ thống “an toàn còn 60 phút” mà phải triage ngay.
- Có thể tồn tại local historical TSDB block sau WAL compaction nhưng Remote Write **không tự backfill toàn bộ lịch sử từ blocks** chỉ vì receiver đã phục hồi.

### Không làm

Không xóa WAL/chunks, giảm retention mù quáng hoặc restart liên tiếp để “reset backlog”. Những thao tác này có thể làm mất cơ hội recover và khiến Prometheus không scrape được.

## 32. Ước lượng time-to-drain bằng tốc độ ròng

Gọi:

- `B` = backlog samples thực sự cần gửi (ước lượng từ queues/WAL; `samples_pending` là **lower-scope gauge**, không phải toàn bộ B).
- `λ` = tốc độ đầu vào trung bình samples/s.
- `μ` = tốc độ gửi thành công trung bình samples/s trong điều kiện recovery.

Khi `μ > λ`:

\[
T_{\mathrm{drain}}\approx\frac{B}{\mu-\lambda}
\]

Khi `μ ≤ λ`, không có mức backlog hữu hạn nào được xóa sạch **với tốc độ giữ nguyên**.

### Ví dụ

```text
Input rate  = 50.000 samples/s
Send rate   = 40.000 samples/s
Backlog grows by 10.000 samples/s

Sau 20 phút:
  10.000 × 1.200 = 12.000.000 samples mới bị tụt lại

Sau khi receiver khỏe, send rate = 70.000 samples/s:
  Net drain = 70.000 - 50.000 = 20.000 samples/s
  12.000.000 / 20.000 = 600s = 10 phút
```

**Chỉ là mô hình đơn giản**, không tính variable batch sizes, WAL reader blocking, rejection, metadata, histogram/exemplar payload và receiver throttling động. Dùng nó để **kiểm tính khả thi** trước khi chọn queue tuning, không làm chính xác RPO.

## 33. Little's Law giúp hiểu pending, không thay đo end-to-end

Trong một hệ thống ổn định có luồng gửi đều:

\[
L\approx\lambda W
\]

Với `L` là số phần tử chờ/đang xử lý trung bình, `λ` throughput hữu ích và `W` thời gian tồn tại trung bình trong queue/system.

Ví dụ 30.000 samples/s, thời gian queueing trung bình 2s → có thể có khoảng 60.000 samples đang chờ/xử lý mà **không phải sự cố**. Nhưng nếu pending tăng liên tục đồng thời last-sent age tăng thì steady-state assumption không còn.

### Áp dụng

- Chọn threshold theo **baseline và SLO freshness**, không chỉ số samples.
- Kết hợp pending với trend `deriv(samples_pending[10m])` (gauge có reshard reset, không nhất thiết mượt).
- Khi sample arrival rate thay đổi theo giờ, chuẩn hóa theo load để tránh false positives.
- Với queue ở nhiều remote endpoints, tính riêng `remote_name`/`url` và HA replica.

## 34. Queue tuning: sáu tham số cần hiểu trước khi đổi

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 20
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: false
```

**Mẫu tham khảo**, không phải config tối ưu mặc định. `max_shards: 20` khác với default trên một số phiên bản; các con số phải quyết định theo capacity thật và yêu cầu nhà cung cấp receiver.

| Tham số | Ảnh hưởng | Rủi ro khi tăng |
| --- | --- | --- |
| `capacity` | Số samples chờ mỗi shard trước khi WAL reader bị block | Memory/reshard drain lâu |
| `max_shards` | Mức concurrency tối đa gửi | Bão HTTP, receiver 429/5xx, memory |
| `min_shards` | Shards khởi đầu | Idle overhead và có thể overload ngay khi start |
| `max_samples_per_send` | Batch size | 413/body limit, timeout, receiver CPU |
| `batch_send_deadline` | Thời gian chờ tối đa trước gửi batch chưa đầy | Latency cho low-volume streams |
| `min_backoff`/`max_backoff` | Backoff retry | Quá thấp: retry storm; quá cao: recovery chậm |

### Chính sách thay đổi

Chỉnh **một nhóm tham số mỗi lần**, ghi baseline/after metrics và rollback condition. `retry_on_http_429` hoặc `sample_age_limit` thay đổi **loss semantics**, cần phê duyệt chứ không chỉ performance tuning.

## 35. Tại sao không tăng `max_shards` trước tiên?

Giả sử receiver có giới hạn **40.000 samples/s** do CPU/storage, sender tạo **60.000/s**. Tăng shards từ 10 lên 50 không làm receiver tăng capacity từ 40.000 lên 60.000.

```text
Sender input:       60.000/s
Receiver sustainable capacity: 40.000/s

With 10 shards:     backlog +20.000/s
With 50 shards:     still backlog +20.000/s,
                    potentially +429/+5xx/+RAM
```

**Cần tăng capacity receiver, giảm sample cardinality/rate hoặc chia workload/tenant đúng cách.** Tăng parallelism chỉ hữu ích khi bottleneck thuộc **sender concurrency** trong khi receiver còn headroom.

### Dấu hiệu sender chưa đủ shards

- Receiver CPU thấp, accepted throughput còn dưới quota.
- Sender `shards == max_shards` và queue age tăng.
- HTTP success latency ổn, 429/5xx gần như không có.
- Sender CPU/network chưa bão hòa.
- Canary receiver ingest/query path healthy.

Khi đủ điều kiện này, tăng `max_shards` **từng bước nhỏ** với giám sát receiver CPU/p95 và sender memory là hợp lý.

## 36. Tại sao tăng `capacity` có thể làm tình trạng khó phục hồi?

Capacity chỉ quyết định **buffer memory per shard** và thời điểm blocking WAL reader. Nó không tự tăng remote throughput.

Ví dụ:

```text
capacity = 10.000 samples/shard
max_shards = 20
max_samples_per_send = 2.000

Queue+batch upper-scope slots ~
  20 * (10.000 + 2.000) = 240.000 samples
```

Không được coi 240.000 là số samples đang pending thực hoặc memory bytes chính xác; data structures, cache và per-series labels góp phần lớn vào RSS.

### Rủi ro

- Tăng capacity 10 lần có thể nhân nhiều lần queue RAM cùng với shard count.
- Quá nhiều buffered samples kéo dài thời gian reshard/flush.
- Khi receiver vẫn chậm, buffer chỉ **dời thời điểm blocking**, không chữa throughput.

Hãy theo dõi `go_memstats_alloc_bytes`, `process_resident_memory_bytes` và container memory/OOM với queue metrics khi test.

## 37. Tối ưu `max_samples_per_send` theo receiver thực

Batch lớn hơn giúp giảm overhead HTTP/TLS/compression per sample **nếu receiver có khả năng ingest nhanh**. Nhưng:

- Có thể gặp `413 Request Entity Too Large` ở proxy/receiver.
- Receiver phải giải nén và validate batch lớn, gây CPU peaks.
- Request duration tăng đến `remote_timeout`.
- 1 sample invalid có thể làm cả batch khó chẩn đoán (theo partial-write behavior).
- Batch lớn cộng concurrency lớn gây request bursts/ingester queue spikes.

### Quy trình canary

1. Giữ `max_shards` không đổi.
2. Tăng batch size vừa phải trong staging.
3. Đo requests/s, sent samples/s, request p95, 413, 429, 5xx và RSS.
4. So receiver accepted/queryable rate, không chỉ sender HTTP success.
5. Nếu latency/429 tăng nhanh, rollback.

**Không xem “càng lớn càng tốt”**; batch size tối ưu phụ thuộc backend, network và compression implementation.

## 38. `batch_send_deadline`: batch nhỏ với stream ít dữ liệu

Với remote destination chỉ có 100 samples/s và `max_samples_per_send=2000`, queue có thể chưa đủ mẫu để gửi theo batch size. `batch_send_deadline` làm flush theo thời gian, giảm freshness lag.

### Nếu đặt quá cao

```text
Input: 100 samples/s
Batch: 2.000
Deadline: 60s

Tốn khoảng 20s mới đủ batch (khi không có phân tán shards);
freshness có thể kém hơn dùng deadline 5s.
```

Một queue thực còn có nhiều shards và varying load; đây là mô hình tối giản. Đừng đánh đổi SLO freshness vì giảm vài requests/s nếu dashboard cần dữ liệu mỗi 15–30s.

## 39. `min_backoff` và `max_backoff`: tránh retry storm

Khi receiver trả 503, sender retry theo backoff tăng dần tới mức tối đa. `min_backoff` quá nhỏ có thể làm receiver vừa restart lập tức nhận hàng nghìn requests lặp lại; `max_backoff` quá lớn làm phục hồi chậm.

### Nguyên tắc

- Chọn backoff theo receiver recovery behavior/SLO, không tùy tiện.
- Monitor `samples_retried_total` cùng receiver 5xx/429 để thấy retry amplification.
- Với nhiều HA senders cùng lỗi, sự đồng bộ retries có thể tạo bursts; platform có thể hỗ trợ jitter/throttle tại gateway.
- Không retry nonrecoverable 400/401/403 bằng vòng ngoài vô hạn.
- Nếu backend yêu cầu Retry-After, xác minh sender implementation có tuân thủ hay không.

**Khi receiver bền vững không đủ throughput, backoff chỉ giúp hạn chế thiệt hại**, không bảo đảm queue drain.

## 40. Receiver side: chứng minh ingest capacity và quota có thật

Backend nhận Remote Write có thể gồm gateway → distributor → ingesters → storage/index; nhưng **kiến trúc cụ thể tùy vendor**. Muốn quy lỗi về receiver, cần bằng chứng ở đúng nơi:

| Tầng | Cần kiểm |
| --- | --- |
| Gateway/Ingress | HTTP status/latency, body size, auth, upstream selection |
| Tenant distributor | Request rate, per-tenant limits, 429/rejections |
| Ingester | CPU/RAM, ingest queue, OOO/duplicate validation, WAL |
| Storage | Disk/PVC, object storage, compaction, write quorum |
| Query layer | Index/cache/read consistency, tenant matching, query latency |
| Control plane | Config changes, rollout, services/endpoints, certificates |

### Triệu chứng “receiver quá tải”

- 429 hoặc 503 tăng đồng thời với CPU/RSS/queue pressure.
- Accepted rate có plateau dưới sender offered load.
- Sender shards tăng tới max, nhưng samples/s thành công không tăng.
- Receiver query latency/ingest delay tăng, có dấu hiệu discard/reject.

### Chú ý

HTTP 2xx của ingress có thể phản ánh **accepted at gateway** trong một kiến trúc bất đồng bộ, chưa phải stored/queryable. Dùng end-to-end canary và receiver-specific SLO.

## 41. Receiver báo thành công nhưng metric remote không xuất hiện

**Triệu chứng:** Prometheus `samples_total` tăng, retries/failed gần 0, HTTP 2xx, nhưng Grafana remote query không tìm được `http_requests_total`.

### Các nguyên nhân thường gặp

1. `write_relabel_configs` đã lọc family tại sender.
2. `external_labels`/metric relabel đổi tên hoặc label identity.
3. Sender dùng sai tenant header; data nằm ở tenant khác.
4. Backend ingest/ACK nhưng asynchronous indexing hoặc query cache chậm.
5. Query frontend đang đọc region/shard khác hoặc remote datasource sai.
6. Query range/step/timezone không chứa timestamps vừa gửi.
7. Receiver retention, out-of-order hoặc sample age policy không chấp nhận data.
8. Native histogram/exemplar không được receiver hoặc query layer hỗ trợ như kỳ vọng.
9. Một rules/recording output đã bị đổi tên ở nguồn.
10. Receiver nhận **một phần** batch, caller nhầm status/headers.

### Cách xác minh

Chọn **một synthetic metric có label identity và timestamp rõ**. Query trên local rồi query remote tại cùng logical time và labelset, tránh chỉ so hai screenshots.

## 42. Cách làm canary đo toàn đường

Tạo một exporter/SDK canary trong lab (không cần ghi trực tiếp TSDB):

```text
monitoring_remote_write_heartbeat{
  cluster="lab-a",
  source="rw-canary"
} 1

monitoring_remote_write_event_timestamp_seconds{
  cluster="lab-a",
  source="rw-canary"
} 1790000000
```

Con số event timestamp chỉ là **ví dụ**; generator thật phải cập nhật value thành Unix event time ở mỗi chu kỳ. Không ghi một timestamp cố định vào production rồi gọi đó là heartbeat.

### Hai truy vấn ở hai tầng

```promql
# Local Prometheus: metric có sample gần hiện tại không?
time() - timestamp(monitoring_remote_write_heartbeat{
  cluster="lab-a",source="rw-canary"
})

# Remote backend: sự kiện canary mới nhất visible cách đây bao lâu?
time() - monitoring_remote_write_event_timestamp_seconds{
  cluster="lab-a",source="rw-canary"
}
```

**Lưu ý:** Query thứ hai đo freshness của event timestamp value, khác tuổi sample ingestion. Dùng cùng labels/tenant, xác nhận generator không đứng yên. Nếu sample remote bị mất hoàn toàn, query age **rỗng**; cần expected presence alert, không coi rỗng là 0s.

## 43. Receiver query lag không đồng nghĩa receiver ingest lag

Một backend có thể phản hồi `202 Accepted` sau khi đưa batch vào ingestion queue, và index/query chỉ thấy samples sau vài chục giây. Cũng có hệ thống ghi synchronous durable trước khi 2xx. **Không dùng mô hình của vendor A cho vendor B**.

### Đặt ba timestamp

```text
T0 = sample event/source time
T1 = sender highest successfully sent
T2 = first time remote query returns sample

Sender lag:    T1 - T0 (cần đồng nhất cohorts)
Visibility lag: T2 - T0
Backend lag:    T2 - T1 (xấp xỉ, cần request correlation)
```

Các mốc không nhất thiết cùng sample nếu chỉ lấy two highest gauges. Để có phép đo chuẩn, dùng **canary sample identity + event time/sequence** và receiver acknowledgment/query event, không suy `T2-T1` chính xác từ hai aggregate series.

## 44. Ranh giới multi-tenancy: 200 ở tenant A, query ở tenant B

Backend multi-tenant thường dùng một trong các cơ chế:

- Per-tenant URL/path/subdomain.
- HTTP header chứa tenant/org ID.
- Bearer token scope map sang tenant.
- mTLS client identity kết hợp gateway mapping.

```text
Sender token -> tenant=lab-a
Query datasource -> tenant=prod-a

HTTP 2xx accepted vào lab-a
Grafana prod-a query rỗng
```

Không kết luận receiver drop dữ liệu khi chưa so **tenant identity của write và read**. Không tự tắt tenant isolation để “xem được hết” vì sẽ gây lộ metrics đa khách hàng.

### Checklist

1. Sender destination name/URL/header mapping.
2. Gateway xác thực token/client cert thành tenant nào.
3. Receiver accepted samples theo tenant.
4. Remote query datasource với tenant tương ứng.
5. Query selectors có thêm `cluster`/`environment` chính xác.
6. Query visibility sau cache TTL.

## 45. Receiver budgets: series cardinality và sample rate là hai giới hạn khác

Receiver có thể giới hạn:

| Quota | Triệu chứng | Không nên sửa bằng |
| --- | --- | --- |
| Samples/sec | 429, throttling, accepted rate plateau | Tăng shards vô hạn |
| Active series/tenant | Rejected series, memory high | Tăng batch size |
| Labels/sample | 400 invalid labels | Tăng retries |
| Request size | 413, gateway 502 | Tăng capacity |
| Concurrent writes | 429/503, queue growth | Tăng parallelism |
| Timestamp window | 400 old/new/future | Tắt clock checks |
| Disk/compaction | 500/503, high latency | Đổi remote URL ngẫu nhiên |
| Query limits | Write ACK nhưng query rỗng/lỗi | Kết luận mất ingest ngay |

**Số series và throughput khác nhau:** 100.000 series cập nhật mỗi 15s tạo khoảng 6.667 samples/s, nhưng 100.000 series mỗi 1s tạo 100.000 samples/s. Ngược lại dynamic labels có thể tạo rất nhiều series dù samples/s không cao.

## 46. Egress và network policies: sender bị chặn trước khi request tới receiver

Một thay đổi NetworkPolicy/firewall có thể khiến tất cả Remote Write queues tăng:

```text
Prometheus Pod
  -> DNS UDP/TCP 53 (resolver)
  -> HTTPS TCP 443 (receiver gateway/proxy)

Receiver:
  Ingress from approved sender namespace/Pod identity
```

### Điều tra

1. DNS resolve từ sender network namespace.
2. TCP connect/TLS handshake tới receiver hostname đúng.
3. NetworkPolicy source egress + receiver ingress (nếu cùng cluster).
4. Cloud firewall, VPC peering, VPN, NAT egress và proxy route.
5. Gateway ingress/listener/Backend Service endpoints.
6. CNI flow logs cho denied connections.

**Nếu receiver không có request logs trong khoảng outage**, nghi network/proxy hoặc sender chưa phát request; vẫn cần xác nhận logging đủ. Không tự mở egress `0.0.0.0/0:443` để chữa một hostname.

## 47. Sender CPU/RAM/WAL: khi nào chính Prometheus là điểm nghẽn?

```promql
process_resident_memory_bytes

rate(process_cpu_seconds_total[5m])

prometheus_tsdb_head_series

prometheus_tsdb_wal_storage_size_bytes

prometheus_remote_storage_shards
```

### Gợi ý

- High series churn → remote write series ref cache và queue RAM tăng.
- Queries/rules expensive → thiếu CPU cho scrape/WAL reader/send.
- OOMKill/restarts → queuing không tiến đều, metadata cache rebuild.
- Disk I/O/compaction lag → WAL read và TSDB append chịu áp lực.
- File descriptors/sockets limit → HTTP connections fail hoặc bị throttled.
- Một sender có nhiều destinations có thể tranh resource dù mỗi destination queue độc lập.

**Phải kiểm receiver capacity đồng thời.** Sender RSS cao có thể là hậu quả retries/queues quá lớn do receiver fail, không chỉ là nguyên nhân đầu tiên.

## 48. Kiểm phản hồi của receiver đúng layer, không chỉ HTTP code

| Tầng xác nhận | Thông tin | Mức tin cậy |
| --- | --- | --- |
| TCP connection | Mạng nối được | Không chứng minh HTTP hợp lệ |
| TLS handshake | Có trust và encryption theo cert | Không chứng minh token có quyền |
| HTTP 2xx | Request được receiver/gateway chấp nhận ở API layer | Chưa chắc queryable |
| Remote Write 2.0 written-count | Số entities ghi theo header/contract | Phụ thuộc receiver hỗ trợ đúng spec |
| Receiver ingestion counters | Sample/histogram accepted/rejected theo tenant | Chưa chứng minh query visibility |
| Query canary | Sample mới trả ra ở read path | Chứng minh visibility của **canary**, chưa phải mọi series |
| Full coverage audit | Expected series/labels vs actual | Chứng minh tập quan sát theo contract |

Một pipeline đáng tin cần **positive evidence** từ ít nhất sender, ingest và query layer, cùng negative alerts khi một lớp biến mất hoàn toàn.

## 49. Phân biệt một queue lỗi và toàn hệ thống lỗi

Khi có hai destinations:

```yaml
remote_write:
  - name: primary
    url: https://primary.example.invalid/api/v1/push
  - name: archive
    url: https://archive.example.invalid/api/v1/push
```

Xem riêng:

```promql
prometheus_remote_storage_samples_pending

time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Nếu chỉ `archive` lag, không thay mọi destinations `queue_config` như nhau. Kiểm archive quota/SLA/network và local resources. Nếu cả primary/archive lag cùng thời điểm với CPU throttling của sender, ưu tiên local/global bottleneck và NetworkPolicy/DNS.

**Không sum sent timestamps across queues.** Timestamp gauges phải biểu diễn từng destination; lấy `max` toàn hệ thống có thể che destination chậm nhất.

## 50. Nguyên tắc cảnh báo: lag, pending, error và no-data

Không có một alert duy nhất đủ:

- **Backlog:** queue đang chờ nhiều và kéo dài.
- **Sender lag:** timestamps đã gửi tụt so nguồn mới.
- **Nonrecoverable drop/failure:** data loss risk ngay.
- **Receiver 429/5xx:** congestion/downstream fault.
- **Remote visibility lag:** canary query mới nhất không đạt SLO.
- **No Data:** metrics của remote queue/self-scrape **mất hoàn toàn**.

### Các mức xử lý tham khảo

| Mức | Điều kiện minh họa | Thao tác |
| --- | --- | --- |
| Info | Pending spike dưới một phút và tự drain | Theo dõi |
| Warning | Sent age >2m, input vẫn liên tục | Triage queue/backend |
| Critical | Sent age >15m hoặc nonrecoverable drops tăng | Page owner/RPO response |
| Urgent | Wal-risk window sắp chạm hoặc toàn remote path mất | Incident + recovery plan |

Ngưỡng **chỉ minh họa**; điều chỉnh theo scrape interval, network latency, tenant SLO, WAL behavior và downstream criticality. Không dùng sent-age đơn độc khi workload có lúc không gửi gì.

## 51. Alerting rules mẫu cho Remote Write stalls

```yaml
groups:
  - name: remote-write-health
    interval: 1m
    rules:
      - alert: PrometheusRemoteWriteSamplesFailed
        expr: |
          increase(prometheus_remote_storage_samples_failed_total[5m]) > 0
        for: 2m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: "Remote Write có samples gửi lỗi không thể phục hồi"

      - alert: PrometheusRemoteWriteSamplesRetried
        expr: |
          rate(prometheus_remote_storage_samples_retried_total[5m]) > 100
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote Write retry nhiều samples/s kéo dài"

      - alert: PrometheusRemoteWriteSentSampleLag
        expr: |
          (
            time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 300
          and on (instance, remote_name, url)
          (
            rate(prometheus_remote_storage_samples_in_total[5m]) > 0
          )
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote Write lag >5m khi có input đang gửi"
```

### Điều kiện áp dụng

- Metrics trên phải có ở **Prometheus version thực**, và labels `instance,remote_name,url` phải match giữa các series. Nếu không, sửa `on(...)` theo identity đã xác minh, **không dùng global sum**.
- Label `url` có thể chứa địa chỉ backend nhạy cảm; annotation chỉ nên hiện `remote_name` được chuẩn hóa, không lộ credentials.
- `sent_sample_lag` có thể báo sai khi timestamps nguồn cũ nhưng input vẫn đang vào; xem source/clock behavior và canary.
- `samples_failed_total` không gộp toàn bộ causes của receiver, có thể thiếu loss do các lý do khác; cần thêm dropped/receiver alerts.
- **Một Prometheus bị OOM không tự đánh giá được rules này**. Gửi self-metrics sang monitor **độc lập** khi cần bảo đảm page.

### Kiểm rules

```bash
promtool check rules remote-write-health.rules.yml
```

Đây là thao tác cho **repo lab** chứa rule mẫu, không yêu cầu tạo hoặc chạy file production trong bài học.

## 52. Alert bảo vệ “không có số liệu” của sender

Metric queue biến mất khỏi instant vector không tương đương pending=0. Nếu monitor **độc lập** scrape một Prometheus cụ thể:

```promql
# Target Prometheus chính đang được scrape nhưng thất bại:
up{job="prometheus-main"} == 0

# Không còn bất kỳ series up nào cho job:
absent(up{job="prometheus-main"})
```

`absent(up{job="prometheus-main"})` trả 1 nếu **toàn bộ selector rỗng**, không biết mỗi HA replica/mỗi cluster bị mất riêng. Để phát hiện một replica cụ thể, cần expected identity:

```promql
monitoring_expected_prometheus_instance
  unless on (cluster, instance)
up{job="prometheus-main"}
```

**Nguồn expected inventory phải độc lập với cùng discovery đang hỏng.** Nếu cả `monitoring_expected_prometheus_instance` cũng biến mất, query này không tự firing; thêm inventory generator freshness alert ở watchdog.

## 53. Incident severity theo RPO và business criticality

Trong hạ tầng metrics, Remote Write outage ảnh hưởng hai nhóm:

1. **Local operational monitoring** có thể vẫn hoạt động nếu Prometheus server còn TSDB/rules.
2. **Global querying/long-term historical data** có thể stale và sau WAL truncation có data gaps vĩnh viễn.

### Mẫu severity

| Trạng thái | Tác động | Incident handling |
| --- | --- | --- |
| Sender lag <2m, recover nhanh | Dashboard global trễ ngắn | Warning hoặc theo dõi |
| Lag >15m, remote SLO trượt | Cross-cluster observability mất tính mới | High-priority investigation |
| Nonrecoverable drops hoặc WAL window risk | RPO/data loss | Critical incident |
| Local Prometheus down + remote stale | Mất cả giám sát edge và trung tâm | Page ngay + independent watchdog |
| Chỉ archive destination chậm, primary tốt | Lịch sử/DR risk | Theo archive SLO, không đồng nhất mọi team |

**Đừng đồng nhất Remote Write lag với outage trực tiếp của ứng dụng.** Nếu service thực tế khỏe nhưng monitoring bị blind, severity phản ánh rủi ro mất visibility/incident detection và các nghĩa vụ giữ dữ liệu.

## 54. Quy trình 15 phút đầu: giữ tính liên tục và bằng chứng

```text
00–02 phút: Xác định affected remote destinations/replicas/tenants.
02–04 phút: Local metrics/freshness và Prometheus process healthy?
04–06 phút: Pending, queue highest-sent lag, sent/retried/failed/dropped.
06–08 phút: HTTP status/network/TLS/receiver logs và quotas.
08–10 phút: Receiver ingest accepted/rejected vs remote canary query.
10–12 phút: Estimate catch-up feasibility và RPO risk.
12–15 phút: Chọn mitigations + owner, ghi stop/rollback conditions.
```

Các mốc chỉ là **ví dụ workflow phân công trong incident**, không cam kết khắc phục sau 15 phút. Nếu **local monitoring cũng chết hoặc đang OOM**, phải ưu tiên phục hồi monitoring/safety ngay, không đợi hoàn tất checklist.

### Mẫu ghi chú incident

```text
Impact:
  Remote destination=primary, clusters=lab-a/lab-b
  Global query freshness lag 18m; local metrics fresh

Evidence:
  Pending rising; sender retry/5xx spike at 10:02 UTC
  Gateway 503 -> receiver ingester pods unavailable
  Receiver query canary age=20m

Mitigation:
  Restore receiver capacity; keep sender queue config unchanged
  Verify accepted rate > input rate and backlog decreasing

Risk:
  WAL window and data gap; assess RPO from oldest unsent sample

Done:
  Receiver canary age <SLO; pending recovers; no new 5xx
```

## 55. Rollback sau queue tuning: cần so throughput và memory cùng nhau

Một canary change tăng `max_shards: 20 → 30` chỉ được giữ nếu:

- Remote accepted/sent useful samples/s tăng **bền vững**.
- Receiver 429/5xx và p95 request latency không vượt budget.
- Sender process RSS/container memory và CPU còn headroom.
- Pending/queue age **giảm**, không chỉ traffic tăng.
- Độ mới của remote canary query tốt lên.
- Các destinations khác không bị ảnh hưởng xấu.

### Stop conditions

Nếu receiver 503 tăng, sender OOM, dropped samples tăng hoặc queue tuổi xấu hơn → rollback **về revision đã duyệt**, đồng thời điều tra receiver bottleneck.

**Một thay đổi queue tuning không phải đã thành công chỉ vì max_shards được chấp nhận trong config.** Dữ liệu thực và receiver health quyết định.

## 56. Runbook A — Receiver trả 429 và backlog tăng

**Triệu chứng:** `samples_pending`, `samples_retried_total` (hoặc failed/dropped tùy sender policy) tăng; gateway logs cho thấy HTTP 429.

### Khoanh nguyên nhân

1. Xác định tenant/remote destination nào bị 429; không gộp mọi URLs.
2. Kiểm `retry_on_http_429`, Prometheus version và response `Retry-After`.
3. So input samples/s với receiver tenant quota/accepted samples/s.
4. Kiểm 429 do **rate limit** hay **concurrency limit**.
5. So sender shard actual/desired/max với receiver CPU/ingester queues.
6. Kiểm rollout mới thêm metric families, shorter scrape interval hoặc labels động.
7. Đo `time()-highest_sent_timestamp` và backlog growth slope.
8. Tính catch-up: receiver sustainable throughput có vượt input?
9. Nếu không, quyết định giảm input/allowlist labels/tăng receiver quota/capacity theo approval.
10. Không tăng `max_shards` trong khi 429 tăng do overload.
11. Sau fix, xác minh 429 giảm, sent rate tăng, pending và age đều giảm.
12. Query remote canary để kiểm **visibility**, không chỉ gateway success.

### Không nên

Không tắt rate limit toàn hệ thống hoặc chuyển 429 sang vô hạn retry như giải pháp mặc định. Nếu nguồn tạo quá nhiều samples, action có thể làm receiver ngưng phục vụ toàn bộ tenants.

## 57. Runbook B — 503/504 hoặc remote timeout trong đợt cao tải

**Triệu chứng:** `prometheus_remote_storage_samples_retried_total` tăng; sender logs `503`, `504` hoặc `context deadline exceeded`.

### Lần theo request

1. Ghi sender endpoint, affected `remote_name` và correlation/request ID nếu có.
2. Kiểm DNS/TCP/TLS phía sender; đảm bảo request **thực tới gateway**.
3. Ở gateway, tách downstream status code và upstream/receiver status.
4. Kiểm upstream Pods health/readiness, connection pool, body limits.
5. Ở receiver, kiểm ingestion queues, CPU/RSS, replicas, storage/disk.
6. So accepted rate với offered load, có plateau không?
7. Xem `remote_timeout` sender có quá thấp so receiver p95 không.
8. Kiểm network loss/proxy timeout và thay đổi ingress/mesh gần đây.
9. Phục hồi receiver/gateway trước khi tăng sender parallelism.
10. Quan sát retry/5xx giảm, backlog drain, remote query canary tươi.

### Phân biệt người chịu trách nhiệm

Nếu gateway trả 503 vì không có healthy upstream, đó là **routing/receiver availability**. Nếu gateway không thấy request mà sender báo DNS timeout, đó là **sender egress/network path**. Nếu receiver ghi samples thành công nhưng query remote chậm, đó là **read path/storage visibility**.

## 58. Runbook C — WAL reader mắc kẹt, pending không phản ánh đầy đủ

**Triệu chứng:** local TSDB tiếp tục append, remote highest sent timestamp dừng tăng, `samples_pending` thấp hoặc dao động bất thường.

### Kiểm tra

1. Xác nhận sender process còn sống và self-metrics còn được scrape.
2. Kiểm `remote_write` destination có xuất hiện trong runtime config không.
3. Kiểm last successful config reload và logs queue manager startup/shutdown.
4. Kiểm WAL read errors, checkpoints/truncation và disk I/O/permissions.
5. Kiểm full shard queue/resharding đang block WAL reader.
6. Kiểm `samples_in_total` có tăng không, sent/retry có thực chạy không.
7. Kiểm write relabel/drop counters.
8. Kiểm CPU/RAM/OOMKill và fd/socket resource exhaustion.
9. Nếu queue bị dừng do config, sửa source-of-truth, không restart mò.
10. Khi hồi phục, ghi backlog risk/data gap và query receiver canary.

### Cần thận trọng

Một queue bị đầy có thể chặn đọc thêm WAL theo cấu trúc Remote Write. **Pending bằng 0 không chứng minh WAL reader đã đọc kịp**. Không xóa WAL để làm số liệu mới “sạch”.

## 59. Runbook D — HTTP 400/415 và invalid samples

**Triệu chứng:** sender nonrecoverable failure tăng, receiver báo malformed protobuf, duplicate/out-of-order, unsupported encoding hoặc native histogram không hỗ trợ.

### Điều tra phân lớp

1. Kiểm chính xác remote write endpoint/path, không nhầm `/api/v1/write` với OTLP.
2. Kiểm sender `protobuf_message` và receiver có hỗ trợ v1/v2 hay không.
3. Kiểm `Content-Type`, compression, proxy header/body rewrites bằng sanitized logs.
4. Nếu 415: kiểm supported protocol/content negotiation.
5. Nếu 400: xem logs receiver cho tenant, metric, timestamp, reason.
6. Xác minh NTP/clock source/receiver và sample age.
7. Kiểm HA replica label collision/duplicate timestamps.
8. Kiểm labels invalid, limit label length/count, unsupported data types.
9. Với partial writes, xem receiver accepted/rejected counts và v2 headers nếu hỗ trợ.
10. Sửa instrument/identity/protocol source, không tự retry batch 400 mãi.
11. Viết regression test ở staging cho chính case lỗi.
12. Sau sửa, xác nhận nonrecoverable failures không tăng, canary visible.

**Không tắt timestamp validation hoặc nới schema vô hạn** chỉ để hết 400. Một receiver chấp nhận dữ liệu sai có thể làm sai PromQL/alerts cho cả hệ thống.

## 60. Runbook E — HTTP 2xx, sender healthy nhưng Grafana remote No Data

**Triệu chứng:** sent rate bình thường, errors thấp, queries local tươi, nhưng remote Grafana panels rỗng/stale.

### Phân biệt bốn tình huống

1. **Sender drop:** `write_relabel_configs`, `sample_age_limit`, per-series filtering.
2. **Tenant mismatch:** sender ghi tenant A, Grafana đọc tenant B.
3. **Receiver read lag:** index/cache/query path khác ingestion ACK.
4. **Query semantics:** metric renamed, labels external changed, wrong time range, histogram type.

### Các bước

1. Chọn một canary name/cluster/source có identity ổn định.
2. Query local và ghi sample value/timestamp.
3. Xác minh write relabel policy không drop canary.
4. Kiểm tenant routing của sender/gateway/receiver.
5. Xem receiver ingestion accepted/rejected counters cho canary tenant.
6. Query remote backend **trực tiếp**, không qua Grafana trước.
7. Nếu remote trực tiếp có data nhưng Grafana không, kiểm datasource UID, authorization, variables/cache.
8. Nếu remote trực tiếp không có data, kiểm backend indexing/storage/read consistency.
9. Không thay queue tuning khi sender đã gửi đủ; chữa đúng read/tenant path.

**HTTP 2xx không phải bằng chứng remote query visibility**, đặc biệt khi backend nhận bất đồng bộ.

## 61. Runbook F — HA replicas bị duplicate/out-of-order

**Triệu chứng:** receiver báo duplicate sample timestamp, out-of-order hoặc rejected series sau khi thêm replica Prometheus.

### Kiểm

1. Lấy `global.external_labels` thực tế của từng replica.
2. Kiểm `replica` label có khác nhau và backend HA dedup có hiểu label đó không.
3. Kiểm `cluster`/`tenant` consistent và không bị write relabel xóa.
4. Xem liệu hai Prometheus đang scrape **cùng nguồn** theo HA hay hai nguồn khác nhưng labelset bị gộp.
5. So clock/timestamps ở senders, exporter `honor_timestamps` và restart timeline.
6. Kiểm ingestion protocol/backend có hỗ trợ HA replica ingestion như thiết kế không.
7. Nếu dùng Thanos/Mimir/remote backend, kiểm dedup policies theo vendor version.
8. Test một cluster lab với hai replicas và canary series.
9. Chỉ sau khi có identity/tenant contract, sửa external labels có change review.
10. Xác nhận accepted/rejected counters, global query không double count.

### Không nên

Không bật out-of-order ingestion rộng hoặc bỏ hết `replica` labels chỉ để 400 biến mất. Điều đó có thể làm data sai và che quá trình ghi trùng.

## 62. Runbook G — Sau write relabel, một số metric families mất khỏi remote

**Triệu chứng:** remote queue khỏe, các series hệ thống vẫn query được nhưng một số SLI/rule output hoàn toàn biến mất.

### Các bước

1. Query local một sample thuộc metric family bị ảnh hưởng.
2. Kiểm `write_relabel_configs` trong runtime config đã load.
3. So metric name, `external_labels` và labels nguồn trước/sau rule.
4. Xem `samples_dropped_total` theo `reason` trên version thực.
5. So remote query với metric family **khác** không bị filter để chứng minh path alive.
6. Kiểm remote datasource tenant và query selectors.
7. Nếu rule lọc theo `cluster` mới, sửa regex/label contract có kiểm thử.
8. Canary test trên staging: expected families được giữ, filtered families được drop.
9. Sau sửa, chỉ samples **mới** chắc chắn được forward; lịch sử đã drop không tự backfill.
10. Ghi data gap và thông báo dashboard/alert owners.

**Đừng nhầm “intentional drop by policy” với receiver outage**, nhưng nếu policy sai thì vẫn là incident mất visibility.

## 63. Runbook H — Receiver disk/ingester pressure sau đợt cardinality tăng

**Triệu chứng:** receiver 429/5xx tăng, active series và memory tăng sau OTel resource promotion hoặc exporter thêm dynamic labels.

### Hành động

1. Đo receiver per-tenant series/chunks/WAL/ingest rate và disk headroom.
2. So sender `prometheus_tsdb_head_series`, series created/s và scrape samples.
3. Xem metric labels mới, ví dụ `request_id`, `user_id`, Pod UID, random path.
4. Kiểm batch histogram buckets/native histograms và exemplar volume.
5. Đánh giá receiver rate/series quotas hiện tại và node scaling strategy.
6. Ưu tiên sửa **nguồn cardinality** bằng SDK metric views/OTel Collector transform/metric relabel theo hợp đồng.
7. Trong khi phục hồi, bảo vệ tenants khác bằng quota/capacity adjustments đã duyệt.
8. Không tăng sender parallelism trong khi receiver 503.
9. Theo dõi accepted rate > offered input khi catch-up, pending drain và remote data visibility.
10. Không xóa storage/WAL của receiver để “nhả disk” không qua DR plan.

### Phân biệt hai thay đổi

Nếu samples/s tăng 3× nhưng active series gần ổn, có thể do scrape interval/traffic. Nếu active series tăng 100× dù samples/s chỉ tăng nhẹ, có thể do **label explosion**; cách xử lý khác.

## 64. Runbook I — TLS/network policy khiến tất cả remotes timeout

**Triệu chứng:** sau rollout firewall/CNI/certificate, nhiều remote endpoints cùng `context deadline exceeded`, TLS errors hoặc no such host.

### Điều tra

1. Ghi thời điểm NetworkPolicy/proxy/certificate changes.
2. Kiểm local Prometheus self-scrape và container network namespace.
3. DNS resolver reachable không? UDP/TCP 53 có được phép?
4. Sender TCP 443 tới gateway/proxy route đúng không?
5. TLS SNI/SAN/CA/client certificate đã rotate khớp không?
6. Outbound proxy có block body size/HTTP2/protobuf headers không?
7. Receiver gateway logs có thấy request của sender không?
8. So CNI flow records/cloud security groups/VPC route.
9. Chỉ restore đúng allowlist/cert chain, không mở toàn Internet.
10. Khi path khôi phục, đo backlog drain và RPO/data gaps.

**HTTP 401/403 sau TLS handshake nghĩa là network path đã qua một lớp HTTP**, cần sửa auth/tenant permissions, không phải mở thêm tất cả ports.

## 65. Runbook J — Sau nâng phiên bản, Remote Write 2.0 không ingest đúng

**Triệu chứng:** đổi `protobuf_message` sang v2, sender reports 200 hoặc 415, nhưng remote metrics mất hoặc native histograms không thấy.

### Thứ tự

1. Ghi sender/receiver versions, deployed image digests và protocol settings.
2. Kiểm receiver có hỗ trợ `io.prometheus.write.v2.Request` thực sự không.
3. Kiểm headers `Content-Type`/`Content-Encoding`/`X-Prometheus-Remote-Write-*`.
4. Với 415, dùng capabilities/documentation của receiver để chọn protocol tương thích.
5. Với 200 nhưng không có written-count headers, xem cảnh báo compatibility của v2 spec.
6. Kiểm receiver accepted counts, not only 2xx.
7. So canary classic samples, histogram samples, exemplars và metadata riêng.
8. Nếu receiver không hỗ trợ v2, rollback sender message type về v1 đã duyệt.
9. Test resend/retry semantics trong staging trước rollout lại.
10. Ghi data gaps/partial writes và kiểm global query correctness.

**Không bật v2 chỉ vì bản mới hỗ trợ ở sender.** Cần vendor receiver compatibility và end-to-end tests, nhất là khi đặc tả v2 còn thay đổi.

## 66. Lab A — Đọc bảng số liệu và chỉ ra failure domain

**Môi trường:** ba Prometheus senders/lab remotes với data giả lập. Không gửi load thực.

| Case | Local sample freshness | Pending | Sent age | HTTP | Receiver query |
| --- | --- | ---: | ---: | --- | --- |
| A | 20s | 0 | 15m | Không request mới | Không có |
| B | 10s | 500k | 12m | 429 tăng | Stale |
| C | 12s | 0 | 10s | 2xx | Không có canary |
| D | Không có series | 0 | 5m | Không request mới | Không có |

### Câu hỏi

1. Case nào nghiêng về quota receiver?
2. Case nào cần kiểm sender config/WAL/queue hơn là receiver?
3. Case nào nghiêng về remote visibility, write relabel hoặc tenant mismatch?
4. Case nào không nên bắt đầu từ Remote Write?

### Đáp án giải thích

- **B**: receiver/gateway đang 429, phải đo quota/capacity và retry policy, không tăng shards mù quáng.
- **A**: input local mới nhưng queue không gửi, xem `remote_write` có active, `write_relabel_configs`, WAL reader, sender errors/metrics.
- **C**: 2xx và sent age nhỏ nhưng canary invisible, kiểm sender filtering/tenant/backend indexing/query frontend.
- **D**: thiếu data ngay local, điều tra scrape/SD/TSDB và source instrumentation trước.

**Không có row nào cho phép khẳng định nguyên nhân 100%** mà không xem logs/runtime config và identity.

## 67. Lab B — Tính lag và tránh kết luận nhầm do cluster idle

Cho:

```text
now                 = 12:00:00
highest enqueued    = 11:59:00
highest sent        = 11:55:00
source last emitted = 11:59:30
```

### Bài toán

```text
Queue timestamp gap  = 4 phút
Sender highest-sent sample age = 5 phút
```

Hai con số tăng khi source mới phát samples ⇒ **có nguy cơ sender tụt**. Nếu source last emitted là 10:00:00 do cluster không có target nào active, highest-sent age 2h **không tự chứng minh** backlog.

### Query

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds

clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

### Nghiệm thu

Biểu đồ có annotation **input active/inactive** và missing-series check; không tô đỏ idle fleet chỉ vì time since last successful send lớn.

## 68. Lab C — Ước lượng backlog drain khi receiver phục hồi

### Input

```text
Sender continuously generates: 25.000 samples/s
Receiver sustainable send rate after recovery: 40.000/s
Backlog estimated: 9.000.000 samples
```

### Tính

\[
T=\frac{9{,}000{,}000}{40{,}000-25{,}000}
=600\ \mathrm{s}=10\ \mathrm{phút}
\]

Nếu receiver chỉ phục hồi ở 20.000/s, thì `μ < λ`: backlog **tiếp tục tăng**, không thể drain.

### Câu hỏi thay đổi tuning

Có nên tăng `max_shards` nếu receiver 40.000/s là do CPU/quota đã chạm tối đa?

**Đáp án:** Không. Shards không làm tăng backend sustainable capacity. Nếu receiver còn headroom nhưng sender bị concurrency cap thì có thể thử tăng dần dưới canary.

### Quan sát thực

Các metrics phải chứng minh **sent accepted/s** > **new input/s**, pending/oldest age giảm và không có drop mới.

## 69. Lab D — 429 với hai cấu hình retry

Giả sử trong staging receiver được phép trả 429 theo bài kiểm thử được kiểm soát.

| Cấu hình | Kỳ vọng |
| --- | --- |
| `retry_on_http_429: false` | Có thể không retry 429, nhận nonrecoverable failures/drop theo implementation |
| `retry_on_http_429: true` | Có thể retry 429, giữ backlog lâu hơn, RPO risk nếu overload kéo dài |

### Kịch bản

```text
Sender offers: 60k samples/s
Receiver quota: 30k samples/s
After 10m overload:
  theoretical under-capacity = 30k/s * 600s
                             = 18 million samples
```

### Câu hỏi

Tại sao không chỉ bật retry và tăng capacity để tránh mất data?

**Đáp án:** Input > receiver quota bền vững ⇒ backlog tăng liên tục. Retry có thể dời thời điểm mất dữ liệu nhưng không tạo throughput; tăng queue chỉ tốn memory. Phải tăng receiver quota/capacity, giảm samples hoặc phân chia tenant/traffic đúng.

### Nghiệm thu

So failed/retried/dropped counters theo version, receiver accepted quota, samples pending và remote canary; không chỉ nhìn HTTP 429 count.

## 70. Lab E — HTTP 2xx nhưng remote data không visible

### Bốn tình huống

```text
S1: Sender write_relabel_configs drops canary.
S2: Sender writes tenant "lab-a", query datasource uses "lab-b".
S3: Receiver accepts canary, indexing is delayed 2 minutes.
S4: Remote backend has canary, Grafana panel filters wrong cluster.
```

### Lộ trình xác minh

1. Query canary ở local Prometheus, ghi sample value/time/labels.
2. Kiểm write relabel có giữ metric này không.
3. Kiểm sender sent/dropped counters và HTTP status.
4. Query receiver bằng tenant identity đúng và time range rộng vừa đủ.
5. Nếu remote query trống, kiểm backend accepted/index/storage metrics.
6. Nếu remote query có data, kiểm Grafana datasource UID/ACL/variables.

### Bảng kết luận

| Case | Failure domain | Bằng chứng then chốt |
| --- | --- | --- |
| S1 | Sender config/policy | Drop counter/rule và local family present |
| S2 | Auth/tenant routing | Ingest tenant khác query tenant |
| S3 | Receiver read/index path | Accepted trước, visible sau |
| S4 | Grafana query layer | Direct remote query có data |

**Bài học:** “HTTP thành công nhưng remote rỗng” không mặc định do receiver mất data; phải so đúng tenant và series identity.

## 71. Lab F — Phân biệt out-of-order do HA với lỗi giao thức

### Input giả lập

```text
Prometheus replica-0:
  external_labels: cluster=lab-a, replica=0
  sample: http_requests_total{job=orders} @12:00 = 100

Prometheus replica-1:
  external_labels: cluster=lab-a, replica=1
  sample: http_requests_total{job=orders} @12:00 = 101

Receiver expects two replica streams with HA dedup.
```

### Mutation

Thử **trên staging** một write relabel rule xóa `replica` trước khi gửi:

```yaml
write_relabel_configs:
  - action: labeldrop
    regex: replica
```

Khi đó hai samples có thể trùng `cluster=lab-a,job=orders` và timestamp nhưng khác value → receiver có thể báo duplicate/out-of-order hoặc ingest logic không đúng.

### Nghiệm thu

- Khôi phục identity contract.
- Receiver errors giảm.
- Global query có dedup đúng theo backend logic.
- CI có test để chặn người khác xóa `replica` lần sau.

**Không thực hiện thao tác labeldrop này trên production**. Nó chỉ là mutation test giải thích sự cố.

## 72. Lab G — Canary đo end-to-end và tình huống sender nhàn rỗi

### Chuẩn bị

Trong staging, sinh một gauge có value là **Unix timestamp của sự kiện mới nhất** cập nhật mỗi 15s:

```text
monitoring_remote_write_event_timestamp_seconds{
  source="lab-canary",
  cluster="lab-a"
} <current-unix-seconds>
```

### Các điểm kiểm

| Điểm | Query/đo | Pass |
| --- | --- | --- |
| Local Prometheus | `time()-metric_value` | <30s |
| Sender HTTP | Sent samples progress, queue age | Không tăng lag |
| Receiver | Accepted/rejected counters theo tenant | Accepted |
| Remote query | `time()-metric_value` | <60s |
| Grafana | Query đúng remote datasource | Có data tươi |

Các threshold chỉ là **minh họa**.

### Test no-data

Trong staging, stop **canary generator test** được cấp phép; sample metric sẽ ngừng được cập nhật và có thể vẫn xuất hiện một thời gian theo lookback. Dashboard phải chuyển **Stale/No Data**, không coi giá trị cũ là bằng chứng remote healthy.

### Test idle source

Không dùng một ứng dụng không phát samples làm phép đo remote_write freshness. Canary phải **phát đều**, và independent watchdog phải giám sát chính canary generator.

## 73. Lab H — Quy trình recovery và ghi nhận RPO sau gián đoạn receiver

**Chỉ trong staging/lab có receiver riêng**, không ngắt một remote backend dùng chung production.

### Chuẩn bị

- Baseline local sample rate, receiver accepted rate, pending và canary age.
- Receiver có ability được cấp phép để mô phỏng 5xx tạm thời.
- RPO budget, observation window và rollback plan rõ.
- Có dashboard độc lập nếu Prometheus sender bị ảnh hưởng.

### Thực hành

1. Ghi UTC time `T0` khi bắt đầu lab.
2. Mô phỏng receiver unavailable trong một khoảng ngắn **dưới safety budget**.
3. Quan sát sender retries, queue pending, highest-sent age.
4. Không xóa/restart sender/WAL.
5. Khôi phục receiver, ghi UTC time `T1`.
6. Đo sent rate, accepted rate, pending slope và remote canary query age.
7. Quan sát khi backlog được drain và canary freshness quay về SLO.
8. So remote query sample timestamps với local trong outage window.
9. Ghi data gaps hoặc partial errors nếu có, không dùng interpolated Grafana graph làm chứng cứ “không mất”.
10. Lưu lab report có sender/receiver versions, logs sanitized, metric snapshots và rollback notes.

### Điều kiện hoàn thành

```text
RESULT=RECOVERED_WITH_VERIFIED_DATA
  - Receiver accepted new samples
  - Remote query canary recent and correct tenant
  - Sender queue drains, no new nonrecoverable drops
  - Data gap assessed separately
```

**Không hứa zero data loss chỉ vì pending trở về 0.** Pending có thể hết nhờ drop hoặc WAL truncation; phải kiểm accepted/query coverage và các counters loss.

## 74. Bài tập kiểm tra kiến thức (30 câu có đáp án)

### Bài 1 — Local Prometheus có data, remote Grafana trống: lỗi chắc chắn ở receiver?

**Đáp án:** Không. Có thể sender chưa queue, write relabel drop, network/auth/protocol, receiver ingest/index hoặc query datasource sai tenant/labels. Cần lần theo từng ranh giới.

### Bài 2 — `samples_pending=0` chứng minh không còn dữ liệu chờ gửi?

**Đáp án:** Không. Gauge phản ánh các shard queues, không nhất thiết toàn bộ WAL chưa đọc; cũng có thể queue disabled, hết input hoặc metric stale.

### Bài 3 — `highest-sent age` tăng khi không có mẫu mới có phải outage?

**Đáp án:** Không tự động. Source idle có thể khiến timestamp đứng yên. Dùng regular heartbeat/inventory để phân biệt không có input với không gửi được.

### Bài 4 — Một shard queue đầy ảnh hưởng gì?

**Đáp án:** Có thể chặn WAL reader tiến tiếp trong queue manager của destination đó, dù những shards khác có headroom, theo cấu trúc Remote Write.

### Bài 5 — 429 có luôn retry trên Prometheus?

**Đáp án:** Không. `retry_on_http_429` có version-specific default/policy; theo protocol retry 429 là optional. Kiểm receiver quota và RPO trước khi đổi.

### Bài 6 — 503 và 429 khác nhau thế nào?

**Đáp án:** 503 thường biểu diễn lỗi availability/internal/proxy/ingester; 429 thường là rate/quota/throttling. Cả hai có thể do receiver overload nhưng cơ chế và remediation phải xác định qua logs/metrics.

### Bài 7 — HTTP 403 thì tăng `max_shards`?

**Đáp án:** Không. `403` là authorization/tenant/gateway policy; phải sửa identity/scope/header, không tăng throughput.

### Bài 8 — HTTP 415 thường kiểm gì?

**Đáp án:** Content-Type, compression, protobuf message/Remote Write protocol version và receiver compatibility; không thử bằng JSON POST.

### Bài 9 — Receiver Prometheus nhận Remote Write ở đâu?

**Đáp án:** `POST /api/v1/write` khi bật `--web.enable-remote-write-receiver`; đây không phải endpoint OTLP.

### Bài 10 — Prometheus receiver có phải default backend ingest push quy mô lớn?

**Đáp án:** Không. Prometheus docs cảnh báo built-in receiver không phù hợp để thay toàn bộ scrape quy mô lớn; dùng backend phù hợp capacity.

### Bài 11 — `samples_failed_total` và `samples_retried_total` khác nhau?

**Đáp án:** Failed thường biểu thị lỗi gửi **không thể phục hồi**, retried biểu thị lỗi **được thử lại**. Kiểm help text/version cho semantics chính xác.

### Bài 12 — `samples_dropped_total` có phải do receiver từ chối?

**Đáp án:** Không nhất thiết. Có thể do `write_relabel_configs`, `sample_age_limit`, reference ID; phân tích `reason` và runtime config.

### Bài 13 — WAL giữ backlog vô hạn nếu có đủ disk?

**Đáp án:** Không. WAL lifecycle/truncation có thể làm mất samples chưa gửi trong outage kéo dài, tài liệu tuning cảnh báo ngưỡng thực hành khoảng 2h theo implementation; không coi đây là SLA cứng.

### Bài 14 — Đổi `sample_age_limit: 30m` tác động gì?

**Đáp án:** Samples quá 30m trong queue có thể bị drop thay vì gửi. Đây là quyết định về dữ liệu/RPO, không đơn thuần hiệu năng.

### Bài 15 — Tăng `max_shards` có làm receiver quota 30k/s thành 60k/s?

**Đáp án:** Không. Parallelism giúp nếu sender concurrency là bottleneck và receiver còn headroom, không thay capacity bền vững của backend.

### Bài 16 — Capacity tăng 10 lần khi shards giữ nguyên, hệ quả?

**Đáp án:** Mỗi shard có thêm queue buffer → sender RAM/resharding time tăng, throughput receiver không tự tăng. Cần sizing theo memory headroom.

### Bài 17 — `max_samples_per_send` lớn quá có thể gặp lỗi gì?

**Đáp án:** 413/body limits, request timeout, receiver CPU peaks, partial-write blast radius và memory pressure. Test canary theo batch size.

### Bài 18 — Input 50k/s, receiver gửi 40k/s, backlog thay đổi ra sao?

**Đáp án:** Tăng xấp xỉ 10k samples/s nếu không có drops và rates ổn định.

### Bài 19 — Backlog 12 triệu, input 50k/s, send 70k/s thì drain bao lâu?

**Đáp án:** `12.000.000/(70.000−50.000)=600s=10m`, dưới giả định rates bền vững.

### Bài 20 — Sender báo 200, remote query không có data; check đầu tiên?

**Đáp án:** Kiểm canary family ở local, write relabel, sender/receiver tenant identity và query trực tiếp remote. 200 không bảo đảm query visibility.

### Bài 21 — Remote Write v1 và v2 giống nhau về protobuf payload?

**Đáp án:** Không. v1 dùng `prometheus.WriteRequest`; v2 dùng `io.prometheus.write.v2.Request`, có headers written counts/semantics mới và cần receiver support.

### Bài 22 — Remote Write 2.0 có partial writes, 2xx chứng minh gì?

**Đáp án:** Theo compatible implementation, 2xx có ý nghĩa request accepted/written trong protocol; nhưng asynchronous receiver/202 và query lag vẫn có thể khiến sample chưa queryable. Cần kiểm written-count headers và remote canary.

### Bài 23 — HA replicas cùng labelset/timestamp nhưng values khác có rủi ro gì?

**Đáp án:** Duplicate/out-of-order rejection, identity collision hoặc double count. Kiểm cluster/replica labels và dedup contract của backend.

### Bài 24 — Tại sao `write_relabel_configs` có thể drop metric dù local vẫn query?

**Đáp án:** Nó lọc samples trước khi Remote Write gửi (sau external labels), không xóa local TSDB. Lỗi logic keep/drop có thể chỉ ảnh hưởng global visibility.

### Bài 25 — Lỗi DNS timeout, receiver logs không có request; bên nào cần điều tra đầu?

**Đáp án:** Sender DNS/egress/network/proxy path, đồng thời xác minh receiver request logs đáng tin. Chưa đủ bằng chứng receiver application lỗi.

### Bài 26 — Pending tăng, receiver 429 và input > quota; bật retry đã giải quyết?

**Đáp án:** Không. Backlog còn tăng khi sustainable accepted throughput < offered load; cần giảm data rate hoặc tăng capacity/quotas theo review.

### Bài 27 — Prometheus Agent và Prometheus server khác gì khi điều tra?

**Đáp án:** Agent mode thiên về scrape/forward, không có local queryable TSDB/rules tương đương server. Dùng agent self-metrics, remote backend và independent canary thay vì giả định local PromQL đầy đủ.

### Bài 28 — Receiver tenant A trả 2xx, Grafana query tenant B trống là data loss?

**Đáp án:** Không đủ cơ sở. Có thể là tenant mismatch; kiểm authenticated write identity và read datasource tenant, không nới isolation.

### Bài 29 — Pending về 0 sau outage, có thể đóng incident?

**Đáp án:** Chưa. Kiểm failed/dropped counters, WAL risk và remote query coverage/freshness; pending về 0 cũng có thể là **drop** chứ không phải gửi thành công.

### Bài 30 — Định nghĩa recovery hoàn chỉnh cho remote_write là gì?

**Đáp án:** Sender local khỏe; receiver HTTP accepted hợp lệ với error/drop rate về baseline; backlog và last-sent lag giảm về SLO; canary remote query đúng tenant/name/labels/timestamps; data gaps/RPO được đánh giá và incident evidence được lưu.

## 75. Checklist nghiệm thu điều tra remote_write tồn đọng (80 điểm)

### A. Phạm vi và nguồn dữ liệu

1. Đã xác định Prometheus server hay Agent đang gửi?
2. Đã ghi sender binary/version, remote receiver vendor/version?
3. Có phân biệt remote write với remote read, scrape, OTLP, federation?
4. Đã liệt kê các `remote_write` destinations hiện có và owner?
5. Các URLs được so khớp đúng route/tenant nhưng không lộ tokens?
6. Đã xác định affected `cluster/replica/remote_name` độc lập?
7. Có timestamp UTC bắt đầu và last-known-good?
8. Local Prometheus `/-/ready` và process health còn ổn?
9. Local TSDB có fresh samples cho đúng metric family bị ảnh hưởng?
10. `up=1` không bị dùng như bằng chứng đủ cho mọi application series?
11. Đã kiểm actual input sample rate và active series count?
12. Có expected source inventory hoặc canary heartbeat độc lập?

### B. Queue/WAL và metrics sender

13. `prometheus_remote_storage_samples_pending` có tồn tại trên version thật?
14. Pending được xem riêng theo destination/replica, không sum bừa?
15. Đã xem `queue_highest_sent_timestamp_seconds` cho từng queue?
16. Đã xem `queue_highest_timestamp_seconds` hoặc WAL input progress tương ứng?
17. Có tính timestamp gap và last-sent age đúng labels?
18. Có phân biệt idle source với sender stalled?
19. Có nhận biết gauge highest-sent=0 nghĩa chưa gửi?
20. Samples-in/s và sent/s được so trên cửa sổ hợp lý?
21. Retry samples và nonrecoverable failed samples được phân biệt?
22. Dropped samples theo `reason` được điều tra?
23. Có kiểm `write_relabel_configs` và `external_labels`?
24. Có kiểm `sample_age_limit` và khả năng drop samples cũ?
25. Có kiểm full shard queues/WAL read blocking?
26. Có kiểm WAL read/checkpoint/truncation errors và disk headroom?
27. Có xem sender process OOM/restarts/CPU/FD/network saturation?
28. Có kiểm config reload success và queue manager đang active?
29. Có phân biệt backlog shards với tổng data chưa gửi trong WAL?
30. Có ước lượng thời điểm nguy cơ mất samples khi receiver downtime dài?

### C. HTTP, bảo mật và protocol

31. Đã xem HTTP status/timeout và request duration theo destination?
32. DNS resolution đã được kiểm từ sender namespace/network path?
33. TCP route/NetworkPolicy/firewall/VPC/proxy egress được đối chiếu?
34. TLS CA/SAN/SNI/client cert có đúng?
35. Không dùng `insecure_skip_verify` để sửa x509 lỗi?
36. Token/tenant authorization đã được xác minh an toàn?
37. Có phân biệt 401 authentication với 403 authorization?
38. Có phân biệt 404 wrong endpoint với receiver down?
39. Có xác minh 400 invalid samples/timestamps/labels thay vì retry vô hạn?
40. Có xác minh 413 body-size/batch-size limits?
41. Có xác minh 415 content-type/protobuf compatibility?
42. `retry_on_http_429` được hiểu theo sender version/config?
43. Có phân biệt 429 quota/rate limit và 5xx availability errors?
44. Với 5xx, đã xác định status do gateway hay backend phát?
45. Không gửi JSON/empty body tới Remote Write URL như integration test?

### D. Receiver và query visibility

46. Receiver/gateway accepted/rejected/throttled rates được đo theo tenant?
47. Có so offered input rate với sustainable receiver capacity?
48. Receiver CPU/RAM/ingester queues/concurrency đã được kiểm?
49. Receiver WAL/TSDB/object storage/disk/quorum có khỏe?
50. Có phân biệt receiver synchronous ACK và async acceptance?
51. Nếu dùng Remote Write 2.0, sender và receiver cùng hỗ trợ schema?
52. Written-count headers có được kiểm theo spec, không giả định luôn có?
53. Có điều tra partial write và số samples rejected thực?
54. Có kiểm timestamp validation/OOO/duplicates và label count limits?
55. Có kiểm clock/NTP giữa source, sender và receiver?
56. Có kiểm HA replica identity và dedup policies của receiver?
57. Tenant identity của write/read đã được so đúng?
58. Có truy vấn canary trực tiếp từ remote query API?
59. Remote canary timestamp/value/labels có tương ứng local?
60. Có phân biệt backend read/index/cache lag với sender lag?
61. Có xác minh Grafana datasource UID, permissions và query selectors?
62. Data visibility được kiểm trên mỗi destination quan trọng, không chỉ primary?

### E. Tuning và quyết định khôi phục

63. `max_shards` được xem cùng receiver 429/5xx/CPU headroom?
64. Có tránh tăng shards khi receiver đã chạm quota?
65. `capacity` được sizing theo sender RAM và shard count?
66. `max_samples_per_send` được thử với body-size/timeout/receiver p95?
67. `batch_send_deadline` phù hợp freshness SLO?
68. Retry backoff không gây retry storm hoặc recovery delay quá lớn?
69. Có tính điều kiện `successful send rate > new sample rate` để drain?
70. Có estimate `T_drain≈backlog/(send−input)` với giả định được ghi?
71. Có plan giảm cardinality/sample volume khi receiver thiếu capacity?
72. Thay `sample_age_limit`/429 policy có owner review vì ảnh hưởng RPO?
73. Có stop conditions nếu sender RSS/receiver errors tăng sau tuning?
74. Rollback về source-of-truth revision đúng và lưu baseline?

### F. Kết luận và bàn giao

75. Sau recovery, pending và lag giảm thay vì chỉ HTTP 2xx tăng?
76. Nonrecoverable failures/drops đã ngừng tăng và causes được giải quyết?
77. Remote query canary **mới, đúng tenant, đúng labels/time**?
78. Historical gaps/partial writes/WAL risk được đánh giá, không che bằng đồ thị?
79. Đã ghi incident timeline, root cause, evidence và test regression?
80. Chỉ đóng sự cố khi **local source, sender, transport, receiver ingest và query visibility** được xác minh theo hợp đồng?

## 76. Kết luận: không sửa queue trước khi biết samples mắc ở đâu

Khi `remote_write` tồn đọng, việc đầu tiên không phải tăng `max_shards` hay tăng `capacity`. Cần chứng minh samples đang dừng ở đâu:

```text
Local metrics fresh?
  no  -> exporter/scrape/SD/local TSDB
  yes -> WAL/queue đang gửi?
           no  -> sender config, write relabel, WAL reader, resources
           yes -> HTTP có lỗi?
                    DNS/TLS/timeout -> transport/sender egress/proxy
                    401/403/404/415/400 -> auth/path/protocol/data validation
                    429/5xx -> quota, receiver availability/capacity
                    2xx -> đã query visible chưa?
                              no -> receiver index, tenant, filters, cache
                              yes -> Grafana selectors/datasource hoặc đã khỏe
```

Ba nguyên tắc quyết định:

1. **Phân biệt signal và nguyên nhân.** `samples_pending` là lượng chờ trong shards; highest-sent lag còn phụ thuộc source activity. Chỉ có logs/metrics hai phía và canary mới giúp định vị sender/receiver/read path.
2. **Tuning không tạo capacity.** Nếu receiver nhận ít samples/s hơn tốc độ sender tạo ra, backlog sẽ tăng. Tăng concurrency/buffers chỉ có ích khi receiver còn headroom và sender thực sự là nút thắt; nếu không, có thể gây 429/503/OOM.
3. **ACK không bằng dữ liệu đúng và đủ.** HTTP 2xx/headers/counters là bằng chứng từng tầng. Muốn đóng incident phải query canary **trên remote** và xác định historical data gaps, nonrecoverable drops, WAL truncation/RPO.

Một điều tra có chất lượng lưu được bảng **trước/sau** theo cluster/replica/destination, request errors, sender/receiver throughput, time-to-drain, labels/protocol versions, canary visibility, incident timeline và phương án ngăn lỗi tái diễn. Không phải mọi outage sẽ phục hồi toàn bộ lịch sử; nếu có loss phải báo đúng thay vì để Grafana tự nối đường dữ liệu.

### Tài liệu chính thức đối chiếu theo version

- [Prometheus — Remote Write tuning: queue managers, shards, memory, WAL window](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration reference: remote_write, queue_config, write relabel, protocol](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — HTTP API: Remote Write receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver)
- [Prometheus — Storage: TSDB, WAL, Remote Read and Write](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification (experimental)](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus — Prometheus CLI flags and remote-write options](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — PromQL basics: selectors, timestamps and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL functions: rate, increase, timestamp, absent](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Alerting rules and for semantics](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules and promtool](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — OpenTelemetry backend: OTLP differs from Remote Write](https://prometheus.io/docs/guides/opentelemetry/)
- [Prometheus — Security model: API and remote endpoints](https://prometheus.io/docs/operating/security/)
- [Prometheus — Remote queue manager instrumentation (source reference)](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Prometheus Operator — Prometheus/PrometheusAgent CR configuration reference](https://prometheus-operator.dev/docs/api-reference/api/)
- [Kubernetes — NetworkPolicy: ingress and egress semantics](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Grafana — Prometheus data source troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
