# Theo dõi remote_write, dữ liệu chờ và độ trễ tới hệ thống nhận

## 1. Tình huống: Prometheus scrape tốt nhưng dashboard tập trung thiếu dữ liệu

Dịch vụ `checkout` có hai Prometheus HA replicas ở hai availability zones. Cả hai scrape exporter và ghi TSDB local; mỗi bản gửi dữ liệu qua `remote_write` tới hệ thống nhận trung tâm. Sau khi remote receiver bị giới hạn tài nguyên, người trực thấy:

- Trang **Targets** ở mỗi Prometheus vẫn xanh, `up=1`.
- Truy vấn PromQL **trực tiếp Prometheus** có các samples mới.
- Grafana dùng remote backend chỉ có dữ liệu đến khoảng 12 phút trước.
- Metric `prometheus_remote_storage_samples_pending` tăng rồi có lúc đứng yên.
- Log xuất hiện 429/503, timeouts, đôi khi 401 sau đổi credentials.
- Người trực định tăng `queue_config.capacity` thật lớn để “giữ đủ dữ liệu”.

Điều gì thực sự xảy ra? Samples đã được scrape nhưng có thể đang:

1. Nằm trong WAL local, **chưa được WAL watcher đọc tới**.
2. Đã đọc từ WAL nhưng **đang chờ trong các shard queues**.
3. Đang được gửi hoặc retry vì lỗi mạng/receiver.
4. Đã được remote HTTP endpoint xác nhận nhưng **chưa query được** qua hệ thống nhận.
5. Bị loại theo `write_relabel_configs`, `sample_age_limit` hoặc lỗi không thể phục hồi.
6. Chưa từng được scrape, nên không có gì để gửi bù.

Bài này thuộc chương **Giám sát nội bộ** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nó nối quá trình scrape/discovery/relabel, WAL/TSDB, PromQL, recording/alerting rules, Grafana, remote storage và bài toán hiệu năng/cardinality thành một phương pháp vận hành **remote_write theo từng endpoint và replica**.

### Sau khi học, bạn có thể

- Vẽ đường đi của sample từ exporter tới remote receiver và hệ thống truy vấn.
- Phân biệt **pending trong RAM**, **WAL backlog**, **độ trễ sample-time**, **độ trễ wall-clock** và **receiver query freshness**.
- Hiểu chính xác các counter `samples_total`, `samples_failed_total`, `samples_retried_total`, `samples_dropped_total`, `enqueue_retries_total`.
- Quan sát shard count hiện tại/mong muốn/tối đa, batch latency, CPU/RAM và WAL watcher progress.
- Viết dashboard và PromQL alerts cho remote write lag, permanent failures, no-data, max shards, stalled sender và receiver freshness.
- Ước lượng thời gian catch-up, capacity cần thiết và nguy cơ backlog vượt giới hạn WAL.
- Phân biệt receiver 5xx/429 với 401/403, lỗi tenant, quá hạn sample và mạng.
- Thực hiện runbook an toàn, không xóa WAL, nâng concurrency mù quáng hoặc tự tuyên bố remote đã đủ dữ liệu chỉ vì 2xx.
- Giám sát hai replicas HA và nhiều `remote_write` destinations độc lập.
- Thiết kế bài lab, test failover và checklist trước khi triển khai production.

## 2. Kiến trúc đường ghi: một queue manager cho mỗi remote_write

~~~mermaid
flowchart TB
    E["Exporter / Applications"] -->|"Scrape"| S["Prometheus TSDB head / WAL"]
    S -->|"WAL watcher per remote destination"| W["Remote write queue manager"]
    W --> Q1["Shard queue 1"]
    W --> Q2["Shard queue 2"]
    W --> QN["Shard queue N"]
    Q1 --> H["HTTP Remote Write client"]
    Q2 --> H
    QN --> H
    H -->|"HTTPS, protobuf + snappy"| R["Receiver / Distributor"]
    R --> I["Ingestion / Replication / Storage"]
    I --> Q["Query API / Grafana"]
    M["Independent monitor"] -. "Scrape /metrics" .-> S
    M -. "Receiver health" .-> R
    M -. "Query canary" .-> Q
~~~

Theo tài liệu [Prometheus remote write tuning](https://prometheus.io/docs/practices/remote_write/), mỗi endpoint trong cấu hình `remote_write` có một queue manager. Nó đọc WAL, phân mẫu vào **queues trong bộ nhớ theo shards**, gửi batches song song, retry những lỗi recoverable và điều chỉnh số shards theo tốc độ/độ trễ.

### 2.1. Local ingest và remote delivery là hai thành công khác nhau

~~~text
Scrape thành công -> local append/WAL thành công
               != remote request đã được receiver chấp nhận
               != sample đã hiển thị trong remote query API
~~~

`up{job="checkout"}=1` chứng minh gần nhất Prometheus scrape exporter thành công. Nó **không** bảo đảm token receiver đúng, network egress khỏe hay mọi mẫu đã lên remote.

Một request `remote_write` trả 2xx thể hiện receiver đã chấp nhận request theo hợp đồng API. Nó **không thay thế** việc kiểm tra mẫu có thể truy vấn được: nhiều hệ thống có pipeline distributor → ingester → blocks/store gateway, ring replication, cache, query frontend và tenant mapping.

### 2.2. Khi shard queue đầy

~~~mermaid
flowchart LR
    A["WAL reader"] --> B{"Shard queue còn capacity?"}
    B -->|"Có"| C["Enqueue sample"]
    B -->|"Không"| D["Block WAL reader<br/>không nạp thêm vào shards"]
    C --> E["Batch send / retry"]
    E -->|"Receiver chậm / lỗi"| F["Pending + backlog tăng"]
    F --> D
    E -->|"Gửi thành công"| G["Queue giải phóng chỗ"]
    G --> B
~~~

Khi một shard đầy, việc đọc WAL vào các shards có thể bị chặn. Lúc đó **`samples_pending` có thể đạt trần hoặc đứng ngang**, nhưng **khoảng cách từ WAL writer đến watcher vẫn đang tăng**. Điều này bác bỏ suy luận “pending không tăng tức đã hết backlog”.

### 2.3. Backpressure không đồng nghĩa local TSDB ngừng ghi

Trong Prometheus server mode, local scrape/WAL có thể vẫn ghi trong khi remote write không theo kịp, miễn CPU, memory, disk còn đủ và TSDB không hỏng. Nhưng remote backlog lâu có thể làm tăng disk pressure, CPU/Goroutines/memory và cuối cùng ảnh hưởng chính local ingestion.

Nếu chạy **Prometheus Agent Mode**, kiến trúc chỉ ghi/tạm giữ để gửi khác server TSDB (không có đầy đủ local query/rules). Không áp toàn bộ semantics local TSDB, compaction và “hai giờ” của Prometheus server một cách mù quáng cho Agent hoặc các phiên bản sender khác.

### 2.4. Tách sender, transport, receiver và query path

| Tầng | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Scrape/append | Mẫu có được thu và ghi local? | Targets, `up`, TSDB append counters |
| WAL watcher | Writer đi trước reader bao xa? | WAL segment writer vs watcher, queue timestamps |
| In-memory queue | Bao nhiêu mẫu chờ trong shards? | `samples_pending`, capacity, enqueue retries |
| HTTP transport | Đã gửi thành công, retry hay fail? | Sent/retried/failed counters, batch duration, logs |
| Receiver ingestion | Remote có nhận/ghi mẫu đúng tenant? | Receiver ingest/reject metrics, ring/quota, logs |
| Remote query | Mẫu đã query được và còn đủ thời gian/series? | Query canary, latest sample timestamp, warnings |

Một dashboard “Prometheus health” chỉ có process up và CPU **không đủ** để chứng minh remote_write khỏe.

## 3. Năm khái niệm số lượng/độ trễ không được trộn lẫn

### 3.1. Pending trong bộ nhớ

`prometheus_remote_storage_samples_pending` là **gauge đếm samples đang chờ trong shard queues**, không phải mọi sample đã lưu WAL mà chưa lên receiver.

- Pending bằng 0 có thể vì queue đã flush **hoặc sender không còn nhận samples**.
- Pending bằng 5.000 có thể chỉ là burst bình thường.
- Pending đạt trần có thể làm WAL reader block, trong khi WAL backlog tăng hơn rất nhiều.
- Native histograms, exemplars và metadata có counters/queues riêng; không được coi sample pending là mọi loại dữ liệu.

### 3.2. WAL backlog

Khái niệm: những records/samples đã được ghi vào WAL nhưng chưa được sender xử lý thành công. Đây **không phải một gauge chuẩn** có thể lấy bằng một phép `sum(samples_pending)`.

Để quan sát tiến độ:

- `prometheus_tsdb_wal_segment_current`: segment TSDB đang ghi (Prometheus server/version hỗ trợ).
- `prometheus_wal_watcher_current_segment`: segment mà remote WAL watcher đang đọc.
- Mốc `prometheus_remote_storage_queue_highest_timestamp_seconds`: timestamp cao nhất đã vào queue.
- Mốc `prometheus_remote_storage_queue_highest_sent_timestamp_seconds`: timestamp cao nhất đã gửi thành công.

Chênh lệch segment là **tín hiệu tiến độ thô**, không phải số samples hoặc byte backlog chính xác; segment có kích thước/loại record khác nhau và self-metrics có thể thay đổi theo version. Phải kết hợp với throughput và timestamp lag.

### 3.3. Queue timestamp lag — chênh lệch giữa đầu vào và đầu ra

Ký hiệu:

~~~text
T_queue = highest enqueued sample timestamp
T_sent  = highest successfully sent sample timestamp

L_queue = T_queue - T_sent                 (đơn vị giây)
~~~

PromQL cho **cùng remote_name/endpoint/Prometheus instance**:

~~~promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
-
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
~~~

Đây là độ chênh timestamp của những mẫu cao nhất enqueued/sent. Với queue đang có dữ liệu gần hiện tại, nó là một **leading indicator** quan trọng của lag.

**Giới hạn:** Gauges được khởi tạo bằng 0 khi chưa có mẫu; hệ thống im lặng/nhãn mất hoặc mẫu có timestamp quá khứ có thể làm phép tính lệch kỳ vọng. High-watermark không cho biết *mọi sample* cũ đã được gửi đủ nếu có drops, write relabeling hoặc out-of-order behavior.

### 3.4. Wall-clock age — mốc gửi thành công cách hiện tại bao lâu

~~~promql
time() -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Phép này đo tuổi mốc sample-time gửi thành công so với thời điểm query. Nó hữu ích khi **chắc chắn có samples mới liên tục**, nhưng không đủ để kết luận backlog khi workload nhàn rỗi.

Ví dụ:

~~~text
System A không có input mới 45 phút, mọi mẫu cũ đã gửi đủ:
  T_queue = 10:00, T_sent = 10:00, now = 10:45
  L_queue = 0, wall-age = 45 phút

System B có input mới liên tục, receiver chậm:
  T_queue = 10:45, T_sent = 10:30, now = 10:45
  L_queue = 15 phút, wall-age = 15 phút
~~~

Hai hệ thống có wall-age tăng nhưng nguyên nhân khác. Khi có mẫu **backdated** (historical timestamps) hoặc đồng hồ lệch, wall-age cũng không đại diện network latency thuần.

### 3.5. Receiver freshness và end-to-end visibility

Receiver có thể **chấp nhận** batch nhưng query layer chưa hiển thị ngay do buffering, replication, object storage/query frontend/caches. Muốn đo data availability cho consumer, cần synthetic canary có timestamp nguồn, gửi qua **cùng đường remote_write**, rồi query nó **từ remote backend**:

~~~promql
time() - observability_remote_canary_timestamp_seconds
~~~

`observability_remote_canary_timestamp_seconds` là **metric tự định nghĩa ở nguồn**, không phải built-in Prometheus. Phải cập nhật định kỳ, có nhãn phân biệt tenant/replica/shard, và có alert riêng cho trường hợp series **vắng mặt**. Nếu giá trị canary cố định, phép trừ chỉ đo thời gian từ lần phát cũ chứ không đo delivery freshness.

### 3.6. Ba bài toán vận hành độc lập

| Bài toán | Tín hiệu trung tâm | Hành động |
| --- | --- | --- |
| **Backlog/latency** | `T_queue - T_sent` tăng; watcher chậm | Xem throughput, retries, shards, receiver |
| **Permanent loss** | `failed_total` hoặc `dropped_total` tăng | Phân loại error/policy; đối soát mất mẫu |
| **Query invisibility** | Sender gửi thành công nhưng remote canary cũ/missing | Debug receiver/tenant/ring/query path |

Một cảnh báo “remote_write lag” không thay thế cảnh báo **permanent failed samples** và **receiver query completeness**.

## 4. Tên và nhãn metrics cần kiểm tra trên Prometheus thực

Hãy đọc `/metrics` của **mỗi Prometheus sender** hoặc từ một **monitor độc lập scrape những senders**. Các ví dụ dưới đây dựa trên metrics được Prometheus remote queue manager phát ra; một số metrics phụ thuộc version/feature/data type.

### 4.1. Bảng các self-metrics quan trọng

| Metric | Type/đơn vị | Ý nghĩa |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Gauge, samples | Mẫu chờ **trong shard queues** |
| `prometheus_remote_storage_samples_total` | Counter, samples | Số mẫu float được gửi tới remote thành công theo queue manager |
| `prometheus_remote_storage_samples_failed_total` | Counter, samples | Mẫu gửi thất bại kiểu **non-recoverable** |
| `prometheus_remote_storage_samples_retried_total` | Counter, samples | Mẫu bị lỗi recoverable và đã retry |
| `prometheus_remote_storage_samples_dropped_total` | Counter, samples, label `reason` | Mẫu drop sau khi đọc WAL: relabel, age limit, unknown series ref... |
| `prometheus_remote_storage_enqueue_retries_total` | Counter, retry events | Số lần enqueue retry vì shard queue đầy |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge, Unix seconds | Timestamp cao nhất đã enqueued |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge, Unix seconds | Timestamp cao nhất đã gửi thành công |
| `prometheus_remote_storage_shards` | Gauge, shards | Shards active hiện tại |
| `prometheus_remote_storage_shards_desired` | Gauge, shards | Số shards thuật toán mong muốn |
| `prometheus_remote_storage_shards_max` | Gauge, shards | Giới hạn cấu hình |
| `prometheus_remote_storage_shard_capacity` | Gauge, samples/shard | Capacity của mỗi shard |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram, seconds | Phân phối thời gian gọi remote send |
| `prometheus_remote_storage_bytes_total` | Counter, bytes | Dữ liệu gửi sau nén |
| `prometheus_wal_watcher_current_segment` | Gauge, segment index | Reader đang ở WAL segment nào |
| `prometheus_tsdb_wal_segment_current` | Gauge, segment index | TSDB đang ghi WAL segment nào |
| `prometheus_tsdb_head_samples_appended_total` | Counter, samples, label `type` | Local appends (không đồng nhất payload remote) |

Đọc các metrics của native histograms/exemplars riêng khi dùng, ví dụ `prometheus_remote_storage_histograms_total`, `histograms_pending`, `histograms_failed_total`, `exemplars_total`... Chỉ đếm `samples_total` rồi tuyên bố tổng remote payload là đủ là sai với workload có native histograms.

### 4.2. Nhãn quan sát remote destination

Self-metrics của mỗi queue thường có `remote_name`, `url`; khi scrape Prometheus A/B từ bên ngoài có thêm các nhãn `job`/`instance` do monitor gắn. Xem labels thực thay vì giả định có nhãn `cluster` hay `replica` trong TSDB local.

**Chú ý external labels**: `global.external_labels` trong Prometheus dùng cho giao tiếp ra ngoài, không tự gắn vào tất cả self-metrics trong local TSDB. Muốn so A/B, monitor bên ngoài cần label phân biệt source như `instance="prom-a:9090"`, `instance="prom-b:9090"`; đừng bật query dedup mà che một replica đang lỗi.

Ví dụ tìm một queue:

~~~promql
prometheus_remote_storage_samples_pending{
  remote_name="primary"
}
~~~

Tên `primary` phải đúng cấu hình `remote_write.name` hoặc label thực. Không đưa bearer token/tenant secret vào `remote_name` hay URL vì metric labels có thể hiện ở UI/logs.

### 4.3. Kiểm tra metrics thực bằng API

Trên host/lab được phép truy cập Prometheus sender:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/metrics \
  | grep '^prometheus_remote_storage_'
~~~

Hoặc API để khám phá series theo tên:

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode \
  'match[]=prometheus_remote_storage_samples_pending' \
  | jq '.data'
~~~

Nếu không thấy metric, phân biệt: không cấu hình remote_write, queue chưa khởi tạo, Prometheus process không được scrape, thiếu permission, đổi metric name/version hoặc truy vấn sai TSDB/labels. **Không quy giá trị vắng mặt thành 0** trước khi xác minh sender tồn tại.

## 5. Dashboard PromQL: nhìn đồng thời queue, lag và throughput

Một Grafana dashboard cho `remote_write` không nên chỉ có một biểu đồ pending. Thiết kế ít nhất bốn hàng: **delivery freshness**, **pending/backpressure**, **throughput/errors** và **capacity/receiver**. Chọn data source đang đọc các **self-metrics sender** một cách độc lập: nếu remote backend chính đang down, chính Grafana truy vấn remote backend cũng có thể mất mọi chỉ số chẩn đoán.

### 5.1. Panel 1 — Queue lag (giây sample-time)

~~~promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
-
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
~~~

Hiển thị time series theo `instance,remote_name,url` hoặc labels thực. Đặt unit = seconds, nhận diện rõ sender và endpoint. Đường tăng kéo dài khi **input còn tiếp tục** cho thấy remote send bị chậm.

**Không sum lag của hai remote endpoints**: một endpoint sau 10 giây, một endpoint sau 300 giây không có nghĩa “lag tổng 310 giây”. Có thể dùng `max by(remote_name)` để xem endpoint nào tệ nhất, nhưng phải giữ đường per-instance để không che A/B bất đối xứng.

### 5.2. Panel 2 — Wall-clock age of latest sent sample

~~~promql
time() -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Chỉ diễn giải khi queue có hoạt động input phù hợp. Tạo panel khác:

~~~promql
time() -
  prometheus_remote_storage_queue_highest_timestamp_seconds
~~~

Nếu **hai đường cùng già đi** nhưng chênh lệch giữa chúng gần 0, khả năng không có sample timestamp mới được enqueued (workload idle, WAL watcher kẹt, writer dừng hoặc query self-metrics lỗi). Nếu chỉ `T_sent` già đi trong khi `T_queue` mới, nghi sender/receiver backlog.

Lúc queue mới khởi tạo, gauge có thể bằng 0 → `time()-0` thành hàng chục năm. Dùng điều kiện high watermark > 0 ở dashboard hoặc mask initial invalid state; không coi 50 năm lag là một outage thực.

### 5.3. Panel 3 — Samples pending

~~~promql
prometheus_remote_storage_samples_pending
~~~

Nếu một shard queue kẹt, số pending có thể tăng. Nếu đã đạt trần RAM queue, pending có thể **đứng ngang** và WAL watcher tiếp tục tụt lại. Vì thế thêm panel enqueue retries:

~~~promql
rate(
  prometheus_remote_storage_enqueue_retries_total[5m]
)
~~~

Giá trị tăng cho thấy việc nạp samples từ WAL vào shards bị retry vì queue đầy. Đây là tín hiệu backpressure sát nguyên nhân hơn việc chỉ thấy pending.

### 5.4. Panel 4 — Send throughput

~~~promql
rate(
  prometheus_remote_storage_samples_total[5m]
)
~~~

So riêng từng remote destination. Khi queue đang backlog mà throughput bền vững thấp hơn incoming eligible samples, hệ thống **không thể bắt kịp**; nếu bằng 0 dù có input, cần điều tra receiver/network/auth.

Không sử dụng metric này làm “toàn bộ số metrics được lưu” nếu ứng dụng gửi native histograms/exemplars/metadata; những loại đó có counters riêng, và write relabeling có thể loại bớt samples trước sending.

### 5.5. Panel 5 — Failed, retried và dropped

~~~promql
rate(
  prometheus_remote_storage_samples_failed_total[5m]
)
~~~

~~~promql
rate(
  prometheus_remote_storage_samples_retried_total[5m]
)
~~~

~~~promql
sum by(instance,remote_name,url,reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
~~~

Những biểu thức có thể thay grouping nếu labels thực khác. **Failed** = nonrecoverable send; **retried** = recoverable attempt; **dropped** = bị loại sau WAL vì relabeling, age hoặc unknown ref, bao gồm cả loại có chủ ý. Không cộng failed+retried+dropped như “tổng số samples mất”, vì retried không đồng nghĩa mất, dropped có thể chính sách và các counters phản ánh các giai đoạn khác nhau.

### 5.6. Panel 6 — Shard pressure

~~~promql
prometheus_remote_storage_shards
~~~

~~~promql
prometheus_remote_storage_shards_desired
~~~

~~~promql
prometheus_remote_storage_shards_max
~~~

Muốn xem desired vượt max:

~~~promql
prometheus_remote_storage_shards_desired
>
prometheus_remote_storage_shards_max
~~~

Toán tử `>` **lọc** và chỉ giữ các series vượt ngưỡng; muốn biểu diễn 0/1 dùng `> bool`. Hai metrics phải cùng nhãn hoặc dùng vector matching được xác minh, không cộng shard counts của các destinations rồi kết luận concurrency mỗi endpoint.

### 5.7. Panel 7 — Remote batch latency

Histogram classic được Prometheus phát theo một số phiên bản:

~~~promql
histogram_quantile(
  0.95,
  sum by(instance,remote_name,url,le) (
    rate(
      prometheus_remote_storage_sent_batch_duration_seconds_bucket[5m]
    )
  )
)
~~~

Đây là độ trễ các **HTTP send calls** theo batch, không phải thời gian một sample đợi từ scrape đến query. Phân biệt batch duration với end-to-end sample freshness. Nếu một phiên bản dùng native histogram hoặc labels khác, phải sửa query cho format thực tế; không áp cú pháp classic histogram bất chấp dữ liệu.

### 5.8. Panel 8 — Queue capacity/headroom

~~~promql
prometheus_remote_storage_shard_capacity
~~~

~~~promql
prometheus_remote_storage_shards
~~~

~~~promql
prometheus_remote_storage_shards_desired
/
clamp_min(
  prometheus_remote_storage_shards_max, 1
)
~~~

Ratio cuối là **desired concurrency / configured maximum**, không phải tỷ lệ bytes hoặc queue utilization. Thấy ratio tiến sát 1 cần điều tra network/receiver, chưa đủ căn cứ tăng `max_shards`.

### 5.9. Grafana panels cần nhãn và quy tắc no-data

| Panel | Unit | Grouping | No data |
| --- | --- | --- | --- |
| Queue timestamp gap | Seconds | Instance + remote endpoint | Unknown/monitor missing, không tự 0 |
| Wall age enqueued/sent | Seconds | Instance + endpoint | Xác minh input |
| Pending samples | Samples | Instance + endpoint | Unknown |
| Enqueue retry rate | Events/s | Instance + endpoint | Phân biệt queue không tồn tại |
| Sent rate | Samples/s | Instance + endpoint | 0 có thể idle hoặc stalled |
| Failed/retried/dropped rates | Samples/s | Instance + endpoint, reason | Missing khác true zero |
| Shards current/desired/max | Count | Instance + endpoint | Không sum lẫn |
| Receiver canary freshness | Seconds | Tenant + shard/cluster | Alert missing canary |
| CPU/memory/disk | CPU, bytes | Sender Pod/node | Resource saturation |

Trong Grafana, dùng biến `remote_name` để chọn destination nhưng **giữ instance** khi so HA replicas. Không đặt token vào panel URL, dashboard variable hoặc metric labels.

## 6. Đọc đúng các counters: success, retry, failure và drop

### 6.1. Thành công là sample send, không phải "mỗi sample đã query được"

`prometheus_remote_storage_samples_total` tăng khi queue manager gửi samples thành công theo định nghĩa implementation. Nó là tín hiệu **transport accepted**; receiver có thể còn pipeline ingest/index/querier phía sau. Với Remote Write 2.0, cần xem thêm các header/receiver semantics và metrics của native histograms/exemplars nếu bật.

### 6.2. Retry không có nghĩa đã mất

Ví dụ receiver tạm trả HTTP 503:

~~~text
T=00s:  2.000 samples gửi lỗi recoverable
T=01s:  client retry với backoff
T=04s:  receiver hồi phục, 2.000 samples được chấp nhận
~~~

Counter `samples_retried_total` có thể tăng, nhưng số samples **mất vĩnh viễn** vẫn bằng 0 nếu chưa quá giới hạn replay và cuối cùng receiver ingest đầy đủ. Một batch có thể được retry nhiều lần, nên không đồng nhất `retried_total` với số **unique samples** từng bị lỗi.

### 6.3. Failed nonrecoverable cần xử lý ngay

Theo mã nguồn queue manager, `samples_failed_total` đếm samples **không gửi được do lỗi nonrecoverable**. Ví dụ lỗi authorization 401/403 thường là lỗi không thể tự sửa bằng retry, tùy sender/receiver implementation.

Trường hợp cần phân biệt:

- 400 invalid protobuf/unsupported message: lỗi format/protocol; gửi lại cùng payload không sửa vấn đề.
- 401/403: sai token/tenant/quyền, yêu cầu sửa identity/scope.
- 404: sai URL/route trên backend.
- 429: có thể không retry tùy `retry_on_http_429` (mặc định false trong Prometheus config), receiver quotas.
- 5xx/timeouts: thường recoverable, theo backoff/retry nhưng có giới hạn WAL.

**Không gộp tất cả HTTP failures thành một trạng thái.** Quan sát response code có redaction, logs và receiver metrics. HTTP 2xx vẫn cần query canary để xác minh data end-to-end.

### 6.4. Dropped có thể là cấu hình đúng hoặc data loss ngoài ý muốn

Metric `prometheus_remote_storage_samples_dropped_total{reason=...}` có thể tăng khi:

- `write_relabel_configs` cố ý loại metrics khỏi remote (ví dụ high-cardinality labels).
- `sample_age_limit` loại samples cũ sau backlog.
- Một WAL record tham chiếu series ref không thể giải mã/đã quá cũ theo implementation.
- Các chính sách/filtering nội bộ khác tùy version.

Với **write relabeling có chủ ý**, đừng page chỉ vì counter tăng. Đặt baseline/allowlist theo `reason`; tăng đột biến sau rollout có thể là thay đổi cấu hình ngoài ý muốn. Nếu drop vì **age/unknown reference**, cần điều tra data quality và nguy cơ mất mốc lịch sử.

### 6.5. So throughput với local append cần hiểu sample type và filtering

Ví dụ trên **Prometheus server local**:

~~~promql
sum by(instance,type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

Self metric này cho thấy appends theo loại sample (nếu version có label `type`). Nhưng nó **không phải mẫu đầu vào remote tương đương 1:1**:

- Có nhiều remote endpoints nhận cùng stream.
- `write_relabel_configs` loại samples theo đích.
- External labels được áp trên đường gửi, có thể thêm labels.
- Native histograms/exemplars có counters riêng.
- Một số samples hoặc metadata không đi như simple float samples.
- WAL watcher đang tụt lại, counters không cùng giai đoạn.

Vì vậy tỉ lệ `rate(remote_samples_total)/rate(local_appended_total)` chỉ là **heuristic có điều kiện**, không phải loss ratio chính thức.

### 6.6. Một loại data khác không được bỏ quên: native histograms

Nếu đang dùng native histogram:

~~~promql
rate(prometheus_remote_storage_histograms_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_histograms_failed_total[5m])
~~~

Tên metrics như trên xuất hiện trong queue manager của Prometheus hiện hành; nhưng phải xác minh sender/Agent version và protobuf message type. Với Remote Write 1.0, native histogram support có thể yêu cầu flags/config khác Remote Write 2.0; với receiver không hỗ trợ, cần migration/protocol compatibility rõ ràng.

**Đừng lấy 100% success float samples làm bằng chứng các histogram buckets/exemplars cũng đến đủ.**

## 7. Queue configuration: tăng concurrency không phải phép chữa mọi lỗi

### 7.1. Một cấu hình minh họa

~~~yaml
remote_write:
  - name: primary
    url: https://metrics-receiver.example.internal/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write/token
    queue_config:
      capacity: 10000
      max_shards: 50
      min_shards: 1
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: false
      sample_age_limit: 0s
    remote_timeout: 30s
~~~

Đây là **các giá trị minh họa tương thích với defaults thường thấy** trong tài liệu Prometheus, **không phải khuyến nghị tăng hoặc áp y nguyên cho production**. Validate với phiên bản thật bằng `promtool check config`. Nếu backend dùng đường remote_write khác, `url`/auth/tenant/TLS cần đổi cho đúng; `remote_timeout` và queue params phải cân đối với receiver SLO.

### 7.2. `capacity` là số samples per shard trong RAM

Khi tăng:

- Có thể hấp thụ burst và tránh WAL reader bị block sớm.
- Nhưng làm tăng memory proportional với `shards × (capacity + max_samples_per_send)`.
- Có thể tăng thời gian drain queues hoặc reshard.
- Không kéo dài **WAL replay retention** vô hạn.
- Không khắc phục receiver không nhận do 401/403 hay schema invalid.

Tài liệu remote write tuning khuyến nghị `capacity` khoảng **3–10 lần `max_samples_per_send`** như điểm bắt đầu; vẫn phải đo traffic, giới hạn RAM và receiver throughput.

### 7.3. `max_shards` là giới hạn song song

Khi input tăng/receiver chậm, Prometheus tự tính shards mong muốn. Nếu desired > max, có thể thiếu concurrency. Tuy nhiên:

- Nếu receiver đã CPU/network/quota saturated, tăng concurrency **có thể làm tệ hơn**.
- Nếu sender memory thấp, tăng shards tạo queue memory pressure và OOM.
- Nếu 401/403 sai credentials, nhiều shards chỉ tạo nhiều requests lỗi hơn.
- Nếu 429 do quota/rate-limit, tăng shards thường không phải hướng sửa.
- Shard rebalancing có overhead; tránh tuning qua lại liên tục.

Chỉ nâng max_shards khi có bằng chứng receiver còn headroom, network RTT/batch size cần thêm parallelism và sizing sender đáp ứng.

### 7.4. `max_samples_per_send` và `batch_send_deadline`

- Batch lớn có thể cải thiện amortized network/compression overhead.
- Batch quá lớn có thể tăng p95 request latency, retry overhead hoặc vượt receiver limits.
- Batch deadline thấp giúp giảm độ trễ cho traffic thấp; quá thấp có thể tăng request overhead.
- Nếu receiver áp max payload size, phải khớp limit theo vendor/backend.
- Một batch liên quan đến native histogram/exemplar có kích cỡ bytes không chỉ dựa trên số float samples.

Không đánh đổi memory/CPU để giảm latency mà không quan sát receiver reject/timeout và cost.

### 7.5. `retry_on_http_429` và backoff

Prometheus config có `retry_on_http_429`, thường mặc định false trong tài liệu, được đánh dấu experimental ở một số phiên bản. Khi true, 429 được retry theo backoff, có thể phù hợp nếu receiver rate limit ngắn hạn và WAL còn đủ. Khi false, 429 có thể được xem như nonrecoverable và samples bị mất.

Tuy nhiên **không bật retry vô hạn để che quota vượt capacity**. Nếu input > receiver steady-state ingestion, backlog sẽ tăng và cuối cùng không thể catch-up. Giải quyết bằng capacity/quota/metrics budget và phối hợp với receiver owner.

### 7.6. `sample_age_limit` có thể âm thầm loại backlog

Với:

~~~yaml
sample_age_limit: 30m
~~~

mẫu timestamp quá 30 phút khi gửi có thể bị drop vì age limit; receiver có thể không thấy historical gap được lấp sau outage 45 phút. Mặc định `0s` trong tài liệu nghĩa không áp **giới hạn này** (không có nghĩa WAL replay vô hạn). Theo dõi `samples_dropped_total{reason=...}` và kiểm tra labels `reason` thực.

### 7.7. `write_relabel_configs` áp dụng riêng từng destination

~~~yaml
remote_write:
  - name: primary
    url: https://metrics.example.internal/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

Trong Prometheus, write relabeling áp **sau external labels** và trước remote send. Các series debug bị loại theo thiết kế; remote có ít samples hơn local. Đừng hiểu drop đúng chính sách là data loss ngẫu nhiên.

Nếu nguồn có nhãn rất high-cardinality (trace_id/order_id), nên sửa instrumentation/labels ở nguồn trước. Write relabeling giúp giới hạn remote egress nhưng **không sửa cardininality đã tồn tại trong local TSDB**.

## 8. Giới hạn WAL/backlog và nguy cơ mất dữ liệu thật

### 8.1. Remote WAL queue có giới hạn thời gian replay

Tài liệu Remote Write Tuning cảnh báo nếu remote endpoint **không hoạt động quá khoảng hai giờ** trong Prometheus server, WAL có thể bị checkpoint/compaction/truncation và những samples chưa gửi bị mất. Đây là cảnh báo vận hành quan trọng, **không phải timer cam kết chính xác tại mốc 120 phút** hay SLA áp cho mọi phiên bản/mode.

Một outage ngắn có thể được bù khi receiver hồi phục, nhưng điều kiện là samples còn có thể đọc được, không bị filtered/dropped và sender có đủ throughput catch-up.

### 8.2. Retention local 15 ngày không đồng nghĩa remote tự backfill 15 ngày

Local TSDB có thể giữ chunks/blocks nhiều ngày, trong khi WAL-based sender **không tự quét các persisted blocks** để gửi bù nếu WAL reader đã mất mốc cũ. Nếu cần backfill phải dùng quy trình được remote backend hỗ trợ, xử lý duplicate/out-of-order samples, labels/tenant và quotas.

**Không xóa WAL, không copy blocks từ Prometheus khác sang sender đang chạy** để “đẩy lại dữ liệu”. Các thao tác này có nguy cơ mất data và corruption.

### 8.3. Restart/reload trong thời gian nghẽn

Remote queues có thể bị tái tạo khi cấu hình remote_write được reload; một lần restart còn có WAL replay/TSDB startup delay. Có thể thấy spike pending, resharding, temporary lag. Không gọi một đợt lag ngắn sau restart là data loss nếu không có failed/dropped counters hoặc remote gaps đã đối soát.

Ngược lại khi queue bị block lâu, đừng nghĩ restart Prometheus là cách giải quyết gốc. Receiver vẫn 503/429 hoặc quota không đổi; restart chỉ thêm gián đoạn và chi phí replay.

### 8.4. Khi WAL watcher tụt lại

Cùng monitor sender (và kiểm tra metrics có sẵn):

~~~promql
prometheus_tsdb_wal_segment_current
-
prometheus_wal_watcher_current_segment
~~~

Hai counters/gauges segment có scope labels khác nhau, nên phép trừ **chỉ hoạt động khi vector matching được thống nhất**; ví dụ trong dashboard có thể chọn riêng một Prometheus instance, một remote queue, hoặc dùng `on(instance) group_right(...)` sau khi xác nhận labels. Nói cách khác, **đừng copy phép trừ rồi tin kết quả nếu vector rỗng**. Segment difference là chỉ báo thô, không phải bytes/samples chính xác.

### 8.5. Bốn tình huống dữ liệu thiếu cần tách

| Tình huống | Local scrape | Remote visibility | Hậu quả |
| --- | --- | --- | --- |
| Target không scrape được | Không có sample ứng dụng hợp lệ | Không có gì để gửi | **Scrape gap**, không thể tự tạo lịch sử |
| Local có sample, remote sender đang chờ WAL | Có | Trễ | Có thể replay/catch-up nếu còn WAL |
| Sample bị nonrecoverable fail/drop | Có | Mốc bị thiếu | Có thể cần manual backfill/reconciliation |
| Receiver đã nhận, query frontend/store lỗi | Có | Query không thấy/đang partial | Data có thể còn, cần sửa read path |

### 8.6. Receiver HA dedup không xóa chi phí hai senders

Với Prometheus A/B HA:

- Mỗi sender có TSDB/WAL/queue manager và remote request riêng.
- Nếu backend như Mimir bật HA tracker, có thể **chỉ ingest elected replica** nhưng A/B vẫn scrape và gửi.
- Pending/lag của A và B khác nhau; một healthy replica có thể che degradation của bản còn lại trong global query.
- Không dùng `sum by(remote_name)(samples_pending)` rồi bỏ `instance` để xem như trạng thái của “một queue”.
- Khi elected replica down, receiver có failover timeout; cần quan sát remote continuity và gaps.

**Nguyên tắc:** self-monitor cả A/B riêng và kiểm tra canary từ receiver, không chỉ nhìn một biểu đồ global đã HA-dedup.

## 9. Recording rules cho self-monitoring không lệ thuộc remote backend

### 9.1. Đặt rule ở đúng nơi

Với Prometheus **server** có thể đánh giá recording/alerting rules trên self-metrics, nhưng nếu tiến trình ấy hỏng, nó không thể tự gửi cảnh báo. Với **Agent Mode**, không có PromQL/rule evaluation local như server; cần monitor/Ruler khác. Vì thế các alerts quan trọng về remote_write nên chạy trên **một hệ thống giám sát độc lập**, trực tiếp scrape cả hai sender và sử dụng một đường notification không phụ thuộc receiver đang gặp sự cố.

Recording rules giúp dùng chung cách tính queue lag, throughput, failed samples cho Grafana và alerting, đồng thời giữ các labels `instance,remote_name,url` để không che lỗi một HA replica.

### 9.2. File rule ví dụ

~~~yaml
groups:
  - name: remote-write-observability
    interval: 30s
    rules:
      - record: instance_remote_write:queue_lag_seconds
        expr: |
          clamp_min(
            prometheus_remote_storage_queue_highest_timestamp_seconds
            -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
            0
          )
      - record: instance_remote_write:sent_samples_per_second
        expr: |
          rate(prometheus_remote_storage_samples_total[5m])
      - record: instance_remote_write:retry_samples_per_second
        expr: |
          rate(prometheus_remote_storage_samples_retried_total[5m])
      - record: instance_remote_write:failed_samples_10m
        expr: |
          increase(prometheus_remote_storage_samples_failed_total[10m])
      - record: instance_remote_write:pending_samples
        expr: |
          prometheus_remote_storage_samples_pending
~~~

Các `instance_remote_write:*` là **tên recording metric tự định nghĩa của bài**, không phải built-in. Nếu labels per remote destination khác version/backend, kiểm chứng kết quả trước khi dùng ở production. Không `sum without(instance)` nếu cần phân biệt sender A và sender B.

Kiểm tra rules ở **lab hoặc môi trường được phép**:

~~~bash
promtool check rules remote-write-observability.rules.yml
~~~

Một rule hợp lệ về syntax vẫn chưa chứng minh series đầu vào tồn tại hoặc backend remote thấy dữ liệu; dùng Prometheus API Rules và trực tiếp query expressions.

### 9.3. Không có self-metrics là một trạng thái lỗi khác zero

Nếu một monitor không scrape được Prometheus A, recording series của A **biến mất**, không tự bằng 0. Cần `up{job="prometheus-self"}==0` và expected-sender inventory để biết khi nào sender/queue đã biến mất.

Nếu mọi self-metrics chỉ được gửi vào **chính remote backend đang lỗi**, một dashboard remote-write health có thể cũng No data. Thiết kế failure domain riêng cho monitor và notification là điều kiện cần.

## 10. Alerting rules cho lag, loss, backpressure và mất monitoring

### 10.1. Đặt SLO và ngưỡng rõ ràng

Ví dụ minh họa, **không phải defaults của Prometheus**:

| SLI | Ngưỡng giả định | Gợi ý mức độ |
| --- | --- | --- |
| Queue timestamp lag bền vững | Lớn hơn 120 giây trong 15 phút | Warning |
| Permanent failed samples | Có thêm samples thất bại trong 10 phút | Critical hoặc investigate ngay |
| Dropped samples ngoài expected filtering | Có drop bất thường trong 15 phút | Warning |
| Desired shards > max | Kéo dài 15 phút | Warning về capacity |
| Remote query canary freshness | Cũ hơn 180 giây hoặc mất | Critical tùy consumer |
| Không scrape được sender A/B | Hai chu kỳ monitor | Critical khi mất redundancy |
| WAL remote backlog tiến tới vùng rủi ro | Tăng kéo dài, đối chiếu time window | Critical/incident |

Đặt các ngưỡng theo nhu cầu SLO của dữ liệu, receiver throughput, scrape interval và thời hạn WAL, không copy các con số minh họa vô điều kiện.

### 10.2. Alert sample timestamp lag theo tinh thần Prometheus Mixin

~~~yaml
groups:
  - name: remote-write-alerts
    interval: 30s
    rules:
      - alert: PrometheusRemoteWriteBehind
        expr: |
          (
            max_over_time(
              prometheus_remote_storage_queue_highest_timestamp_seconds[5m]
            )
            -
            max_over_time(
              prometheus_remote_storage_queue_highest_sent_timestamp_seconds[5m]
            )
          ) > 120
          and
          (
            max_over_time(
              prometheus_remote_storage_queue_highest_timestamp_seconds[5m]
            ) > 0
          )
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Remote write chậm ở {{ $labels.instance }}"
          description: "Remote {{ $labels.remote_name }}:{{ $labels.url }} bị chậm khoảng {{ $value }} giây theo sample timestamp."
~~~

Dùng `max_over_time` giúp giảm nhạy cảm với một lần monitor scrape hụt như cách Prometheus Mixin làm. Nó không tạo dữ liệu khi toàn bộ sender mất. Kiểm tra `queue_highest_timestamp_seconds > 0` để tránh một số trường hợp chưa khởi tạo; cần test với queue restart và nguồn không có mẫu.

### 10.3. Alert permanent failures

Thêm một rule vào `rules:` của group phù hợp:

~~~yaml
- alert: PrometheusRemoteWritePermanentFailures
  expr: |
    increase(prometheus_remote_storage_samples_failed_total[10m]) > 0
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "Remote write có samples nonrecoverable"
    description: "Sender {{ $labels.instance }}, remote {{ $labels.remote_name }}, {{ $value }} samples trong 10 phút."
~~~

Lưu ý đoạn YAML bắt đầu bằng `- alert` là **một phần của danh sách rules**, không phải một file hoàn chỉnh để chạy `promtool check rules` riêng. Nếu metric `failed_total` không xuất hiện (queue chưa tạo, self-metrics bị mất), alert này không firing; cần rule no-data riêng.

### 10.4. Alert dropped samples có phân loại reason

~~~yaml
- alert: PrometheusRemoteWriteDropsChanged
  expr: |
    increase(prometheus_remote_storage_samples_dropped_total[15m]) > 0
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Remote write có samples bị drop"
    description: "Kiểm tra reason={{ $labels.reason }} ở {{ $labels.remote_name }}."
~~~

Counter có label `reason`. Có thể tăng vì `write_relabel_configs` cố ý loại metrics; do đó **không page critical nếu chưa lọc/baseline reasons** theo chính sách. Khác với `retried_total`: retry có thể thành công và không mất mẫu.

### 10.5. Alert shards mong muốn vượt giới hạn

~~~yaml
- alert: PrometheusRemoteWriteDesiredShardsExceeded
  expr: |
    prometheus_remote_storage_shards_desired
      >
    prometheus_remote_storage_shards_max
  for: 15m
  labels:
    severity: warning
  annotations:
    summary: "Remote write yêu cầu nhiều shards hơn giới hạn"
    description: "Xem CPU/RAM/network/receiver quota trước khi nâng max_shards."
~~~

Một kết quả positive là tín hiệu áp lực concurrency, **không tự chứng minh max_shards là root cause**.

### 10.6. Phát hiện input tiếp tục đến nhưng sender không tiến triển

Một truy vấn heuristics để tìm high-watermark enqueued tăng nhưng sent đứng yên:

~~~promql
(
  max_over_time(
    prometheus_remote_storage_queue_highest_timestamp_seconds[10m]
  )
  -
  min_over_time(
    prometheus_remote_storage_queue_highest_timestamp_seconds[10m]
  )
) > 60
and
(
  max_over_time(
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds[10m]
  )
  -
  min_over_time(
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds[10m]
  )
) < 1
~~~

Khi queue restart/reset về 0, `max-min` có thể gây kết quả giả. Không dùng riêng truy vấn này để page production; cần kiểm tra `process_start_time_seconds`, WAL watcher, `failed/retried` và receiver.

### 10.7. Không để alert biến mất khi sender chết

Monitor ngoài cặp Prometheus có thể dùng:

~~~promql
up{job="prometheus-self"} == 0
~~~

Nếu target bị loại khỏi discovery, `up==0` có thể không xuất hiện. Với inventory cụ thể, ví dụ:

~~~promql
absent_over_time(
  prometheus_remote_storage_samples_pending{
    job="prometheus-self",
    instance="prom-a:9090",
    remote_name="primary"
  }[10m]
)
~~~

Truy vấn này báo **không có sample nào trong 10 phút**, khác với pending = 0. Một remote_write destination bị chủ động loại khỏi config cũng có thể kích hoạt; inventory và alert phải cập nhật theo deployment.

### 10.8. Canary query từ chính hệ thống nhận

Giả sử tổ chức tạo metric cập nhật định kỳ ở nguồn:

~~~promql
time() - observability_remote_canary_timestamp_seconds > 180
~~~

và kiểm tra trường hợp biến mất:

~~~promql
absent_over_time(
  observability_remote_canary_timestamp_seconds{
    cluster="production-a",
    flow="primary"
  }[5m]
)
~~~

`observability_remote_canary_timestamp_seconds` cùng labels là **metric mẫu tự định nghĩa**, không phải built-in. Eval expression trong backend nhận dữ liệu và thêm probe bên ngoài để phát hiện backend query down. Nếu giá trị canary không được source làm mới định kỳ, freshness không có nghĩa.

### 10.9. Tránh gộp alert của hai HA replicas sai cách

Nếu A chậm 10 phút còn B vẫn tốt, chủ sở hữu cần thấy **degraded redundancy A**, không phải tổng max/sum làm mất nhãn source. Alertmanager có thể dedup những alerts mang cùng labels, nhưng không nên xóa nhãn `instance` nếu cần chỉ đúng sender gặp lỗi.

## 11. Ước lượng backlog và thời gian bắt kịp bằng toán

### 11.1. Mô hình với đơn vị rõ ràng

~~~text
R_in       tốc độ mẫu đủ điều kiện remote gửi [samples/s]
R_out      tốc độ mẫu receiver chấp nhận [samples/s]
B          backlog chưa gửi thành công [samples]
T_outage   thời gian receiver không nhận [s]
T_drain    thời gian xả backlog sau khi hồi phục [s]
~~~

Với giả thiết tốc độ ổn định và receiver ngừng nhận hoàn toàn:

~~~text
B ≈ R_in × T_outage

T_drain ≈ B / (R_out - R_in), nếu R_out > R_in
~~~

Đây là **mô hình capacity** có điều kiện, không phải công thức tính backlog thực từ `samples_pending`. Nó bỏ qua variable input rates, histogram payloads, write relabel, retries, receiver quotas và WAL truncation.

### 11.2. Outage 20 phút nhưng catch-up cần 40 phút

~~~text
R_in = 8.000 samples/s
T_outage = 20 phút = 1.200s
R_out sau hồi phục = 12.000 samples/s

B ≈ 8.000 × 1.200 = 9.600.000 samples
Throughput dư = 12.000 - 8.000 = 4.000 samples/s
T_drain ≈ 9.600.000 / 4.000 = 2.400s = 40 phút
~~~

Ngay cả khi receiver trả HTTP 2xx trở lại, remote query có thể còn chậm trong thời gian catch-up. Nếu WAL còn và tất cả samples eventually được nhận, **RPO sample-loss có thể bằng 0**, nhưng freshness SLO đã vi phạm.

### 11.3. Receiver hồi phục nhưng capacity không đủ

~~~text
R_in = 20.000 samples/s
R_out = 16.000 samples/s
Backlog tiếp tục tăng = 4.000 samples/s

Trong 30 phút:
Delta B = 4.000 × 1.800 = 7.200.000 samples
~~~

Tăng `queue_config.capacity` chỉ tăng chỗ chờ RAM, không đổi bất đẳng thức `R_out < R_in`. Muốn backlog bớt phải nâng receiver steady-state capacity hoặc giảm eligible samples đúng chính sách. Tăng shards khi receiver đã saturated/quota-limit có thể làm tệ hơn.

### 11.4. RAM queue sizing: slots không phải bytes

~~~text
max_shards = 50
capacity = 10.000 samples mỗi shard
max_samples_per_send = 2.000 samples mỗi shard

50 × (10.000 + 2.000) = 600.000 sample slots
~~~

Đây **không phải** 600.000 bytes, cũng không phải buffer bền vững thay WAL. RAM thực gồm series-label caches, batch payload, native histogram, compression, Go heap/GC. Theo dõi `process_resident_memory_bytes` và sender OOM events trước/sau tuning.

### 11.5. Sizing network bằng compressed bytes thực

~~~promql
rate(prometheus_remote_storage_bytes_total[5m])
~~~

Metric này hữu ích đo throughput compressed payload, nhưng network interface còn overhead HTTP/TLS/TCP/IP và retries. Bytes/sample thay đổi theo số labels, series churn, histogram format và request batching. Không dùng một hằng số “bytes per sample” cho mọi dịch vụ.

### 11.6. Local append không phải eligible remote input

~~~promql
sum by(instance,type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

so với:

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

Hai metrics có scope khác nhau vì nhiều destinations, write relabel, native histograms/exemplars, stale/late samples và WAL watcher lag. Chỉ dùng so sánh làm **heuristic sau khi hiểu dataset**, không tự công bố một “loss percentage” từ phép trừ hai counters.

### 11.7. WAL replay có giới hạn

Tài liệu Prometheus cảnh báo remote receiver down **quá khoảng hai giờ** có thể khiến WAL bị checkpoint/truncate và samples chưa gửi bị mất. Đây là vùng rủi ro, không phải bảo đảm timer đúng 7.200 giây cho mọi version/Agent.

Muốn giảm nguy cơ:

1. Phát hiện lag/sender outage sớm.
2. Đảm bảo `R_out > R_in` sau recovery.
3. Theo dõi timestamp gap và WAL reader progress.
4. Kiểm tra `samples_failed_total`, `samples_dropped_total`, sample age.
5. Đối soát remote query canary sau catch-up.
6. Nếu data đã mất ngoài WAL, dùng backend-supported backfill/reconciliation nếu cần.
7. Không xóa WAL hoặc restart hàng loạt để chữa receiver capacity.

## 12. Ba kiểu "remote lag" rất khác nhau

### 12.1. Receiver down, source vẫn liên tục ghi

~~~text
T_queue tăng gần thời gian thực
T_sent đứng yên hoặc đi chậm
T_queue - T_sent tăng
samples_pending tăng, có thể đạt plateau khi queues đầy
enqueue retries tăng
samples_total rate giảm
failed/retried tùy HTTP status
~~~

Kết luận sơ bộ: remote transport/receiver bị nghẽn. Cần HTTP status/receiver health mới phân biệt 503, 429, 401 và network timeout.

### 12.2. Không có eligible input hoặc WAL watcher không tiến

~~~text
T_queue đứng yên
T_sent đứng yên
T_queue - T_sent gần 0
time() - T_sent tăng
pending thấp hoặc 0
~~~

Không kết luận receiver down. Có thể workload idle, exporter mất, write relabel loại mọi samples, source Prometheus stopped, watcher đang kẹt ở WAL segment cũ hoặc self-metrics không còn được scrape. Kiểm tra `up`, local append rate, current WAL segment, watcher progress và presence của queue.

### 12.3. HTTP send thành công nhưng remote query không thấy samples

~~~text
T_queue ≈ T_sent
pending thấp
samples_total rate > 0
failed_total không tăng
remote canary vẫn stale/missing
~~~

Nghi receiver tenant/quota/ring, HA dedup election, query frontend/store gateway/cache hoặc sai label filters. Không sửa `max_shards` khi sender đã hoàn thành công việc.

### 12.4. Native histogram / exemplar failure bị che

Float sample send healthy không chứng minh exemplars/native histograms cũng đến. Kiểm tra các counters histograms/exemplars và Remote Write protocol support khi chuyển v1/v2 hoặc bật native histograms.

### 12.5. Hai HA replicas không đồng đều

~~~text
Prometheus A: pending=200.000, queue lag=900s, failed_total tăng
Prometheus B: pending=0, queue lag=0s, sent throughput bình thường
~~~

Khi backend HA-dedup dùng dữ liệu B, Grafana có thể vẫn hiện series liên tục. Nhưng A đã mất redundancy. Không loại nhãn sender `instance` khỏi mọi dashboards/alerts; kiểm tra AZ network egress, credentials/tenant, CPU/RAM và queue config của riêng A.

## 13. Ma trận nguyên nhân: cùng "lag cao" nhưng hành động khác nhau

| Quan sát | Nguyên nhân khả dĩ | Kiểm tra tiếp theo | Hành động ban đầu |
| --- | --- | --- | --- |
| Queue lag tăng, `retried_total` tăng, HTTP 503 | Receiver quá tải/down | Receiver pods, logs, rate, ingress | Khôi phục receiver; kiểm tra backlog |
| Lag tăng, 429 nhiều, `retry_on_http_429=false` | Quota/rate limit, khả năng nonrecoverable | Tenant ingest quota, rejected samples | Điều chỉnh quota/capacity/sender load |
| Lag cao, 401 | Credential expired/sai | Authorization/token, secret rotation | Sửa auth, đối soát permanent failures |
| Lag cao, 403 | Tenant/role không được phép | Tenant header, RBAC, policy | Sửa quyền tối thiểu đúng endpoint |
| Lag cao, 400 | Payload/schema/protobuf không hợp lệ | Remote Write 1.0/2.0 support, receiver response | Sửa protocol/data type, không tăng retry |
| Lag cao, network timeout/TLS error | DNS/firewall/proxy/CA/mTLS | Network vantage, cert SAN, TLS logs | Khôi phục đường kết nối/trust |
| Pending sát trần + enqueue retries tăng | Shard queues đầy | Receiver RTT, shard capacity, WAL watcher | Giải nghẽn endpoint; tuning sau |
| Desired shards vượt max, receiver còn headroom | Sender concurrency giới hạn | CPU/RAM/network, batch duration | Tuning max_shards có kiểm thử |
| Desired shards vượt max, receiver đang quota-limit | Receiver không có capacity | Quota, CPU, 429/5xx | Không chỉ tăng shards |
| `T_queue=T_sent` nhưng wall age cao | Source nhàn rỗi, không input mới | Local samples appended, targets | Không alert backlog bằng wall age đơn độc |
| `T_queue` đứng, TSDB WAL segment đi trước watcher | WAL watcher bị block/đứng | Logs, enqueue retry, watcher progress | Tìm backpressure, tránh restart mù |
| `failed_total` tăng nhưng retry rate không tăng | Nonrecoverable HTTP/protocol errors | Status 400/401/403/429, rejected samples | Xác minh data loss và sửa root cause |
| `dropped_total{reason=...}` tăng sau config rollout | Write relabel/sample age/unknown refs | Diff config, reason labels | Kiểm tra drop intended vs unexpected |
| Sent rate > 0, queue lag thấp, remote query thiếu | Receiver/query pipeline hoặc tenant | Ingest metrics, remote canary, query logs | Điều tra bên nhận, không tuning sender |
| Một HA replica lag, bản kia tốt | Lỗi AZ, token, queue hoặc egress riêng | So per-instance metrics/Secrets | Sửa replica; duy trì redundancy |
| Tất cả remote destinations lag | Common failure: sender CPU/WAL hoặc network | Process resources, DNS, WAL | Khoanh shared dependency |
| Chỉ một remote destination lag | Endpoint auth/quota/backend riêng | Queue `remote_name`/`url`, receiver | Không làm gián đoạn các destinations khỏe |
| Queue metrics biến mất | Sender down, queue removed, scrape monitoring lỗi | `up`, config, expected inventory | Alert missing sender/queue |
| TSDB disk đầy, high WAL replay | Local resource pressure | Disk/WAL/compaction/OS | Ưu tiên dữ liệu local an toàn, capacity |
| Spikes sau rollout version | Metrics/labels/protocol thay đổi | Changelog, self-metrics, message type | Kiểm thử backward compatibility |

Bảng này là **hypothesis map**, không phải chẩn đoán tự động. Ví dụ HTTP 400 cũng có thể do sender gửi timestamp ngoài khoảng receiver cho phép; phải xem mã lỗi cụ thể và backend contract.

### 13.1. Một số dạng lỗi dễ bị gộp nhầm

**HTTP 400:** Cấu hình protobuf message, label validation, timestamp too old/future, out-of-order hoặc receiver-specific policy. Retry cùng payload thường không sửa được.

**HTTP 401/403:** Xác thực/ủy quyền; Secret rotation của Prometheus có thể cập nhật một replica chậm hơn replica khác. Không log bearer token/Authorization header khi debug.

**HTTP 429:** Rate limiting, quota hoặc backpressure. `retry_on_http_429` thuộc `queue_config` và semantics phải kiểm chứng trên phiên bản thật; bật retry cũng không giúp nếu receiver chỉ nhận đều thấp hơn input.

**HTTP 5xx/timeouts:** Thường recoverable nhưng không phải vô hạn. Một giai đoạn retry kéo dài hơn khả năng WAL sẽ tạo nguy cơ không thể replay.

**HTTP 2xx:** Chấp nhận remote request nhưng không chứng minh mọi metric đã truy vấn được. Cần receiver-side ingestion and canary.

### 13.2. Lỗi hệ thống giám sát chính nó

Nếu Prometheus A gửi toàn bộ self-metrics vào remote receiver đang down, dashboard remote có thể không thấy *cả triệu chứng lẫn cảnh báo*. Thiết kế khuyến nghị:

~~~text
Prometheus A -----> remote backend đang lỗi
      |
      +-- /metrics --> Independent monitor --> Alertmanager khác vùng lỗi

Prometheus B -----> remote backend đang lỗi
      |
      +-- /metrics --> Independent monitor
~~~

Nếu monitor độc lập cũng dùng duy nhất receiver đó cho rules/notifications, chưa thực sự độc lập. Cần kiểm tra query/rule/notification failure domains từ góc độ vận hành.

## 14. Runbook: remote_write đang trễ hoặc dữ liệu chờ tăng

### Bước 1 — Xác định thời điểm, phạm vi và ảnh hưởng

Lập bảng incident:

~~~text
Incident start / last known healthy:
Prometheus version/mode: server / agent / vendor
Sender instance/cluster/replica/shard:
remote_write name and destination URL (không có token):
Tenant/environment/receiver:
Scrape interval and sample volume:
T_queue, T_sent, L_queue:
Pending and enqueue retries:
Sent/retried/failed/dropped rates:
Current/desired/max shards:
Receiver HTTP status and auth errors:
WAL writer/watch segment state:
Local scrape/TSDB status:
Remote query canary freshness and completeness:
Data SLO/RPO/owner:
~~~

**Tránh log credential, personal data và full labels high-cardinality.** Dùng remote name, non-sensitive endpoint hostname, timestamp, correlation ID.

### Bước 2 — Xác minh sender vẫn scrape và lưu local

Trên **Prometheus sender**:

~~~promql
up{job="checkout"}
~~~

~~~promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Xem Targets/SD, disk usage, WAL corruption/compaction errors, CPU/memory. Nếu source không có samples, `time()-T_sent` có thể tăng do idle; không vội đổ lỗi receiver.

### Bước 3 — Đọc đúng queue metrics theo endpoint

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
~~~

~~~promql
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_enqueue_retries_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

Lọc theo `remote_name`, `instance`, `url` hoặc labels thực. Nếu có nhiều Prometheus replicas, mở riêng A và B; không query qua HA-dedup endpoint rồi coi là tình trạng của từng sender.

### Bước 4 — Phân loại retry, failure, drop

~~~promql
increase(prometheus_remote_storage_samples_failed_total[10m])
~~~

~~~promql
increase(prometheus_remote_storage_samples_retried_total[10m])
~~~

~~~promql
sum by(reason) (
  increase(prometheus_remote_storage_samples_dropped_total[10m])
)
~~~

- Failed mới: tìm HTTP status/payload/auth và đánh giá permanent loss.
- Retried tăng: tìm receiver/network/5xx/429 và độ tuổi backlog.
- Dropped tăng: nhìn reason, write relabel và sample age policy.
- Không có metrics: trước hết xác minh queue thực sự tồn tại/sender đang scrape được.

### Bước 5 — Kiểm tra logs và receiver, không chỉ sender

Trong Kubernetes, ví dụ read-only:

~~~bash
kubectl -n monitoring get pods -o wide

kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --since=30m \
  | grep -Ei 'remote|queue|wal|failed|retry'
~~~

Pod/container chỉ minh họa, lấy tên thực từ cluster. Không in token hoặc payload sample labels nhạy cảm vào ticket. Kiểm tra receiver ingress, auth service, distributor/ingester health, quotas, network policy, DNS và TLS.

**Không** dùng `curl POST` với một payload remote_write giả tới production để “test” vì có thể tạo series rác; ưu tiên canary đầu vào đã được kiểm soát.

### Bước 6 — So shard/queue capacity với receiver throughput

~~~promql
prometheus_remote_storage_shards
~~~

~~~promql
prometheus_remote_storage_shards_desired
~~~

~~~promql
prometheus_remote_storage_shards_max
~~~

~~~promql
prometheus_remote_storage_sent_batch_duration_seconds_count
~~~

Nếu desired > max nhưng receiver vẫn còn CPU/quota và sender còn RAM, có thể thử nâng max_shards theo change procedure. Nếu receiver đang quota-limit hoặc 401, phải sửa backend/identity trước. Theo dõi memory và retry amplification khi tuning.

### Bước 7 — Chọn hành động có rollback

| Điều kiện | Ưu tiên |
| --- | --- |
| Auth 401/403 | Sửa Secret/tenant/scope, verify 2xx và sample query |
| Receiver 503 | Phục hồi service/quorum/ingest capacity, tránh sender restart |
| Receiver 429 | Điều chỉnh quota và eligible sample rate; bật retry nếu policy phù hợp |
| Network/TLS fail | Sửa DNS/routes/trust CA/SAN/mTLS |
| CPU sender cao | Giảm cardinality/churn, xem concurrency và memory limits |
| Queue config lệch workload | Tune batch/shards/capacity bằng benchmark |
| Disk/WAL gần cạn | Ưu tiên giữ TSDB an toàn và giảm áp lực, không xóa files đang sử dụng |
| Dropped vì write relabel | Xác minh đó là filter chủ ý, sửa nguồn nếu sai |
| Receiver HTTP 2xx nhưng query thiếu | Debug receiver/tenant/query pipeline |

### Bước 8 — Xác minh recovery thật

Các điều kiện:

1. `T_queue-T_sent` thu hẹp, không chỉ pending ngừng tăng.
2. `R_out > R_in` một thời gian đủ để xả backlog.
3. `enqueue_retries_total` không tiếp tục tăng do queue đầy.
4. Failed/dropped counters không tăng ngoài chính sách.
5. WAL watcher không tiếp tục tụt sau writer.
6. Receiver xác nhận ingest theo đúng tenant/labels.
7. Remote query canary cùng các business metrics có timestamp mới.
8. Các series lịch sử trong outage được đối soát; nếu đã mất, ghi RPO violation.
9. Lỗi không còn xuất hiện trên cả hai HA replicas/destinations bắt buộc.
10. Có log change, owner, rollback và bài học hậu kiểm.

### Bước 9 — Đóng incident dựa trên SLO

Một receiver HTTP 200 trở lại **chưa đủ** để đóng incident nếu backlog vẫn kéo dài hoặc remote query vẫn thiếu data. Chỉ đóng khi freshness/completeness trong SLO, permanent loss đã được xác định, và hệ thống còn năng lực chịu lỗi tiếp theo.

## 15. Giám sát đa đích, HA, Agent Mode và Remote Write protocol

### 15.1. Một Prometheus có nhiều remote_write queues

Ví dụ:

~~~yaml
remote_write:
  - name: primary
    url: https://primary-receiver.example.internal/api/v1/push
    queue_config:
      capacity: 10000
      max_shards: 40
  - name: disaster-recovery
    url: https://dr-receiver.example.internal/api/v1/push
    queue_config:
      capacity: 10000
      max_shards: 20
~~~

Mỗi destination có queue metrics và failure domains riêng. Một đích 401 không đồng nghĩa đích còn lại cũng lỗi. Không cộng `samples_pending` của primary và DR rồi dùng tổng như “một queue”; trong một sender có thể có **hai bản copy cùng samples** đang đi đến hai receivers.

### 15.2. Hai Prometheus HA replicas không tự giảm lượng remote egress

~~~text
Exporter target X -> Prometheus A -> Remote backend
                  -> Prometheus B -> Remote backend
~~~

Cả A/B scrape và gửi, nếu bật HA tracker ở backend như Mimir, backend có thể chỉ **ingest elected replica**, nhưng hai máy vẫn chịu chi phí scrape/WAL/egress. Nếu A đang lag và B tốt, global query vẫn có thể khỏe. Cần alert về **mất redundancy A** và xem queue metrics per replica.

Một điều kiện đúng ở receiver không nhất thiết xác nhận cả hai queues khỏe: HA dedup có thể che một sender hỏng từ góc nhìn dữ liệu nghiệp vụ.

### 15.3. Chọn group labels đúng khi sharding kết hợp HA

Nếu có hai shards, mỗi shard hai replicas:

~~~text
shard-0: prom-0a + prom-0b
shard-1: prom-1a + prom-1b
~~~

Đây là **4 Prometheus instances**, mỗi shard có HA pair. Khi backend dùng HA tracker, cần group ID khác nhau cho mỗi shard để không nhầm các tập targets khác nhau là replicas và drop data hợp lệ. Remote write self-metrics phải giữ nhận diện `shard` và `replica` ở monitor độc lập.

### 15.4. Prometheus Agent Mode không phải Prometheus server đầy đủ

Agent được thiết kế thu thập và remote write, **không cung cấp đầy đủ local TSDB query, recording và alerting rules** như server. Không viết runbook “query local TSDB để đối soát lịch sử” cho Agent khi không có khả năng đó; cần một monitor/Ruler/remote backend khác.

Agent cũng có WAL và buffering nhưng lifecycle/retention không nhất thiết giống lời cảnh báo “WAL 2 giờ” của Prometheus server. Xác minh flags về Agent storage và behavior theo phiên bản trước khi tính RPO. Một rollout Agent bị mất mạng lâu cần phép thử thực nghiệm chứ không suy tự động backfill tất cả.

### 15.5. Remote Write 1.0 và 2.0 khác data model

Cấu hình Prometheus hiện hành có thể chọn:

~~~yaml
remote_write:
  - name: receiver-v2
    url: https://metrics.example.internal/api/v1/push
    protobuf_message: io.prometheus.write.v2.Request
~~~

Hãy **xác minh receiver hỗ trợ Remote Write 2.0** trước khi đổi. Protocol v2 có sự khác biệt về metadata, native histograms và response semantics. Không áp câu chuyện thành công chỉ dựa trên `samples_total` của float samples nếu workload còn histograms/exemplars. Khi migration, so counters theo loại sample và receiver ingest metrics.

Nếu receiver chỉ hỗ trợ Remote Write 1.0, không thay message type tùy tiện: requests có thể bị reject thành lỗi không retry được.

### 15.6. Cardinality và series churn tác động sender như thế nào?

Prometheus remote write có cache series ID → labels. Một ứng dụng xuất label `order_id`, `trace_id` hoặc IP động có thể tạo hàng triệu series mới dù rate samples/s không tăng nhiều. Khi đó:

- Series cache và memory tăng, sender OOM.
- WAL có nhiều series records, watcher/replay tốn CPU.
- Payload và receiver indexing cost tăng.
- Query dashboard bị chậm; queue tuning chỉ chữa triệu chứng.
- HA replicas cùng chịu gấp đôi resource pressure.

Khắc phục bền vững: **sửa instrumentation**, dùng route templates, giới hạn label cardinality, cân nhắc `metric_relabel_configs`/`write_relabel_configs` theo nhu cầu, sample/label limits và mục tiêu SLO. Đừng dựa vào `max_shards` để che một nhãn vô hạn.

### 15.7. Phân biệt self-monitor source và sink

Để quan sát remote_write của mọi sender:

~~~mermaid
flowchart LR
    PA["Prometheus A"] -->|"remote_write"| R["Receiver"]
    PB["Prometheus B"] -->|"remote_write"| R
    MON["Independent monitor"] -->|"scrape /metrics"| PA
    MON -->|"scrape /metrics"| PB
    MON -->|"probe/query"| R
    MON --> AM["Alertmanager / Paging"]
    R --> G["Grafana remote dashboards"]
~~~

Nếu independent monitor vẫn cần receiver R để query/alert, nó không độc lập về **failure domain**. Có thể dùng local recording/alerting ở monitor, một Alertmanager khác hoặc một external synthetic check cho receiver trong kiến trúc nhiều vùng.

## 16. Bài lab kiểm chứng remote_write có kiểm soát

**Không gây lỗi có chủ đích lên production receiver, thay TLS/tenant credentials, xóa WAL hoặc bật fault injection nếu chưa có change approval.** Các lab dưới đây giả định môi trường test và có đường rollback.

### Lab A — Thiết lập self-monitor cho hai senders

1. Dựng hai Prometheus instances A/B scrape cùng exporter test, storage tách biệt.
2. Mỗi sender có một `remote_write.name=primary`.
3. Dùng một monitor độc lập scrape `/metrics` của A/B, giữ labels `instance` riêng.
4. Tạo dashboard queue timestamp lag, pending, sent rate, failed/retried/dropped và shards.
5. Xác minh lúc khỏe: input tiếp tục, sent high watermark theo sát enqueued, receiver query canary còn mới.
6. Tắt A trong lab, kiểm tra monitor báo A mất mà B vẫn healthy.
7. Khôi phục A, xem WAL/queue recovery và query continuity.

**Tiêu chí đạt:** không dùng một global HA-dedup query để tuyên bố cả hai senders khỏe; nhận ra trạng thái degraded khi một bản mất.

### Lab B — Receiver 503 trong 2–5 phút

1. Trong lab, cho receiver endpoint trả lỗi recoverable 503 tạm thời.
2. Đặt một exporter test có input đều (dùng metric/counter synthetic đơn giản).
3. Quan sát `samples_retried_total`, `samples_pending`, `T_queue-T_sent` và enqueue retries.
4. Khôi phục receiver và đo send throughput, queue lag thu hẹp.
5. Query remote test metric trước/during/sau outage và xác minh mốc lịch sử.
6. Đo `T_drain` rồi so với mô hình `B/(R_out-R_in)`.

**Tiêu chí đạt:** không nhầm retry với loss, chứng minh receiver hồi phục và backlog đã được gửi.

### Lab C — Receiver 401/403 hoặc sai tenant

1. Dùng receiver lab yêu cầu token test và tenant test.
2. Thay bằng token sai **trong lab**.
3. Xem response status và permanent failed counters.
4. Khôi phục token, kiểm tra samples mới lại 2xx.
5. Đối soát những timestamps trong lúc token sai; có thể đã bị drop.
6. Không in token vào CLI arguments/logs; dùng cơ chế Secret/file đã chuẩn bị.

**Tiêu chí đạt:** phân biệt 401/403 không thể chữa bằng `max_shards` và hiểu vì sao sửa credential không tự backfill mẫu bị mất.

### Lab D — Receiver quota 429 và max_shards

1. Thiết lập receiver lab với quota có thể điều chỉnh.
2. Cho input vượt quota để tạo HTTP 429.
3. Kiểm tra `retry_on_http_429` behavior của version đang chạy.
4. So shards desired/current/max và sender RAM.
5. Giảm input hoặc nâng quota **trong lab**, kiểm tra backlog có giảm.
6. Nếu thử max_shards, đảm bảo receiver còn headroom và ghi hiệu năng trước/sau.

**Tiêu chí đạt:** có bằng chứng về bottleneck, không chỉ tăng concurrency rồi gây thêm 429.

### Lab E — Pending plateau, WAL watcher tụt lại

1. Tạo một receiver test đọc chậm để queue bắt đầu đầy.
2. Quan sát pending tăng rồi tiệm cận capacity.
3. Ghi enqueue retries, queue timestamp gap và WAL writer/watch segment.
4. Khi receiver tăng throughput, theo dõi queue giải phóng và watcher tiến lại.
5. Không cố tình giữ receiver down quá dài để gây WAL truncation.
6. Xác minh remote canary sau khi backlog về mức bình thường.

**Tiêu chí đạt:** giải thích pending plateau **không phải** “không còn backlog”.

### Lab F — Write relabel/drop và sample_age_limit

1. Tạo một metric có tên `debug_lab_metric_total` trong exporter test.
2. Cấu hình `write_relabel_configs` loại `debug_.*` trên remote destination lab.
3. So local query vẫn có metric, remote query không có.
4. Quan sát `samples_dropped_total{reason=...}` khi version phát metric.
5. Trong lab riêng, thử sample_age_limit phù hợp để thấy backlogged old samples có thể bị loại.
6. Khôi phục config và chạy `promtool check config` trước reload.

**Tiêu chí đạt:** hiểu drop theo chính sách khác với drop do lỗi nonrecoverable.

### Lab G — Data đã nhận nhưng remote query vẫn thiếu

1. Dùng receiver có ingester và query API trong lab.
2. Gửi đều một synthetic timestamp metric có labels nguồn/tenant.
3. Đo sender queue lag, sent rate và receiver ingest counters.
4. Làm query layer trễ/cached hoặc tạm không truy cập được trong lab, giữ receiver healthy.
5. Quan sát sender vẫn gửi thành công nhưng canary remote query stale/missing.
6. Khôi phục query, đối soát data availability.

**Tiêu chí đạt:** tách **transport success** khỏi **end-to-end remote query freshness**.

### Lab H — Recording/alerting rules và No data

1. Tạo một rules file trên monitor độc lập chứa `PrometheusRemoteWriteBehind`.
2. Validate bằng `promtool check rules` và xem Rules API.
3. Test sender queue lag trên endpoint lab, kiểm tra alert Pending/Firing sau `for`.
4. Dừng sender A, xem queue lag metric của A biến mất.
5. Đảm bảo `up{job="prometheus-self"}==0` hoặc inventory guard báo sender down.
6. Đảm bảo Alertmanager nhận notification dù remote receiver lab đang down.

**Tiêu chí đạt:** alert được phát khi cần và không tự chuyển No data thành zero; đường paging không phụ thuộc receiver lỗi.

## 17. Câu hỏi tự kiểm tra và đáp án

### Câu 1 — `up=1` chứng minh gì?

Exporter có `up=1` nhưng Grafana remote thiếu metrics mới. Điều nào chắc chắn đúng?

**Đáp án:** Prometheus scrape exporter thành công tại lần scrape gần nhất. Nó **không chứng minh** remote_write đã gửi hay remote query đã hiển thị samples.

### Câu 2 — `samples_pending` là toàn bộ WAL backlog?

`prometheus_remote_storage_samples_pending=10.000` có nghĩa chỉ còn 10.000 samples chưa gửi?

**Đáp án:** Không. Đó là samples trong các shard queues RAM; WAL watcher có thể còn rất nhiều records chưa đọc khi queue đầy.

### Câu 3 — Pending đạt plateau

Pending đứng ở 500.000 samples suốt 30 phút, nhưng queue timestamp lag tăng. Có phải backlog không còn tăng?

**Đáp án:** Không. Queue có thể đạt capacity và chặn WAL reader; backlog nằm trong WAL tiếp tục tăng.

### Câu 4 — Hai timestamp gauges

Ý nghĩa của `prometheus_remote_storage_queue_highest_timestamp_seconds` là gì?

**Đáp án:** High watermark timestamp của samples **đã được enqueued**, không phải mốc samples được remote query thấy.

### Câu 5 — Highest sent

`prometheus_remote_storage_queue_highest_sent_timestamp_seconds` là gì?

**Đáp án:** High watermark timestamp của samples mà queue manager **đã gửi thành công** theo remote HTTP writer, không bảo đảm end-to-end remote query visibility.

### Câu 6 — Queue lag

Cho `T_queue=10:25:00` và `T_sent=10:20:30`. Queue timestamp lag là bao lâu?

**Đáp án:** 4 phút 30 giây = **270 giây**.

### Câu 7 — Wall age ở workload idle

Queue enqueued/sent đều dừng lúc 09:00 và hiện tại 10:00, vì workload không có samples mới. `time()-T_sent=3600` có chứng minh receiver down không?

**Đáp án:** Không. Queue timestamp lag = 0; wall-age tăng có thể chỉ vì không có input. Kiểm tra local append/source activity.

### Câu 8 — Timestamps bằng 0

Queue vừa khởi tạo, highest sent = 0. Dùng `time()-0` để tạo alert high lag có an toàn không?

**Đáp án:** Không. Gauge chưa initialized tạo giá trị tuổi vô nghĩa; phải guard nonzero và kiểm tra queue presence/activity.

### Câu 9 — Retries có nghĩa mất mẫu?

Receiver trả 503 một lần rồi chấp nhận batch sau retry. `samples_retried_total` tăng, có chắc mất mẫu không?

**Đáp án:** Không. Có thể cuối cùng nhận đầy đủ; dùng failed/dropped, WAL progress và remote reconciliation để kết luận.

### Câu 10 — Failed vs retried

Metric nào thường thể hiện samples không gửi được do **nonrecoverable errors**?

**Đáp án:** `prometheus_remote_storage_samples_failed_total`, theo queue manager semantics; cần xét lỗi cụ thể/receiver version.

### Câu 11 — Dropped theo reason

`samples_dropped_total{reason=...}` tăng sau khi thêm `write_relabel_configs` loại debug metrics. Có phải sự cố data loss ngoài dự kiến không?

**Đáp án:** Không nhất thiết. Có thể là filtering chủ đích; kiểm tra reason và policy trước khi page.

### Câu 12 — Sample-age limit

`queue_config.sample_age_limit: 30m` được bật. Receiver down 45 phút. Mọi mẫu trong khoảng đó có tự gửi sau hồi phục không?

**Đáp án:** Không chắc; samples quá tuổi theo cấu hình có thể bị drop ngay khi queue xử lý.

### Câu 13 — 429 mặc định

Trong cấu hình Prometheus đang tham khảo, `retry_on_http_429` mặc định là gì?

**Đáp án:** Tài liệu hiện hành ghi **false** trong queue_config. Phải xác minh version; 429 có thể dẫn tới nonrecoverable failure nếu không bật retry.

### Câu 14 — 401

Receiver trả 401 cho mọi batches. Có nên chỉ tăng `max_shards` để retry mạnh hơn không?

**Đáp án:** Không. Cần sửa authentication/secret/token/tenant. Thêm shards chỉ tạo thêm requests sai.

### Câu 15 — 503

Receiver trả 503 và sent throughput gần 0, pending tăng. Điều tra ưu tiên gì?

**Đáp án:** Receiver health/quorum/CPU/ingress/network và WAL backpressure; không restart sender hàng loạt theo phản xạ.

### Câu 16 — 400 payload

Sau đổi protobuf_message sang Remote Write 2.0, receiver chỉ hỗ trợ v1 và trả 400. Có nên bật retry vô hạn không?

**Đáp án:** Không. Phải khớp protocol/backend support; retry cùng payload không tương thích không sửa lỗi.

### Câu 17 — Desired shards > max

`shards_desired=80`, `shards_max=50`. Có thể khẳng định tăng max_shards là tốt không?

**Đáp án:** Không. Cần xác minh receiver có headroom, sender RAM/CPU, request latency và quota. Nếu receiver saturated, tăng shards có thể làm tệ hơn.

### Câu 18 — Capacity RAM

Tăng `capacity` từ 10.000 lên 100.000 có kéo dài WAL replay retention vô hạn không?

**Đáp án:** Không. Nó tăng buffer RAM per shard, có nguy cơ OOM; không thay WAL lifecycle.

### Câu 19 — Batch size

Batch lớn luôn giảm latency tới receiver?

**Đáp án:** Không. Có thể giảm overhead nhưng làm tăng per-request time/retry payload và vượt receiver payload limit.

### Câu 20 — Max samples per send

`max_samples_per_send=2000` là giới hạn số bytes mỗi request?

**Đáp án:** Không. Là số samples theo cấu hình queue, không phải bytes; histogram/labels khiến kích thước request thay đổi.

### Câu 21 — Retry backoff

Receiver lỗi tạm thời, tăng `max_backoff` có tác dụng gì?

**Đáp án:** Tăng khoảng chờ tối đa giữa retries, giảm pressure trên receiver nhưng có thể tăng thời gian catch-up. Cần tradeoff với WAL/RPO và receiver recovery.

### Câu 22 — WAL retention 15 ngày

Prometheus local TSDB giữ 15 ngày. Có bảo đảm remote sender tự resend 15 ngày sau outage không?

**Đáp án:** Không. Remote WAL reader có giới hạn; khi WAL đã truncate, local blocks không tự được gửi lại như một job backfill.

### Câu 23 — Giới hạn ~2 giờ

Tài liệu remote write tuning cảnh báo receiver down quá khoảng 2 giờ. Có nghĩa **chính xác** 120 phút là thời điểm mất một sample không?

**Đáp án:** Không. Đó là vùng rủi ro từ cơ chế WAL checkpoint/truncation trong Prometheus server, không phải timer chính xác hoặc bảo đảm cho mọi Agent/version.

### Câu 24 — Catch-up math

Receiver down 20 phút, input 8.000/s, sau phục hồi gửi được 12.000/s. Thời gian drain backlog lý tưởng là bao lâu?

**Đáp án:** B = 9,6 triệu samples; throughput dư 4.000/s; **40 phút**.

### Câu 25 — Throughput thiếu

Input 20.000/s, receiver chỉ nhận 16.000/s, sau 30 phút backlog tăng bao nhiêu?

**Đáp án:** (20.000 - 16.000) × 1.800 = **7,2 triệu samples**.

### Câu 26 — Backlog 0 nhưng remote query thiếu

Queue timestamp gap ≈ 0, sent rate > 0, remote canary stale. Nghi lỗi ở đâu?

**Đáp án:** Receiver ingest/tenant/ring/query frontend/cache hoặc canary metric; không chỉ sender queue.

### Câu 27 — Two remote destinations

Cùng Prometheus gửi primary và DR, primary lag 600s còn DR 0s. Có nên lấy `sum(lag)` rồi gán kết quả cho “remote write toàn cụm”?

**Đáp án:** Không. Lag phải xem từng destination và sender; sum time-lags không có semantics hữu ích.

### Câu 28 — HA dedup che lỗi

Backend chọn replica B có dữ liệu khỏe, A remote_write lag 30 phút. Tại sao cần alert A?

**Đáp án:** Cặp HA đã mất redundancy; nếu B tiếp tục lỗi có nguy cơ mất data. Query đầy đủ từ B không chứng minh A khỏe.

### Câu 29 — External labels

Prometheus A có `external_labels.replica=a`. Tại sao self-metrics local chưa chắc có nhãn `replica=a`?

**Đáp án:** External labels áp cho giao tiếp ra ngoài, không mặc nhiên ghi vào mọi local TSDB series. Monitor độc lập cần nhãn source rõ.

### Câu 30 — WAL segment difference

`prometheus_tsdb_wal_segment_current - prometheus_wal_watcher_current_segment` = 10 có nghĩa 10 MB hay 10.000 samples backlog?

**Đáp án:** Không. Chỉ là khoảng cách **segment index** thô; cần nhãn matching và không suy số samples/bytes chính xác.

### Câu 31 — Native histogram

`samples_total` tăng đều. Có bảo đảm native histogram/exemplars cũng được gửi?

**Đáp án:** Không. Các loại đó có counters/support protocol riêng, cần kiểm tra histograms/exemplars metrics và receiver support.

### Câu 32 — High cardinality

Thêm nhãn `order_id` làm series churn tăng, sender RAM và queue lag tăng. Tăng max_shards là giải pháp bền vững?

**Đáp án:** Không. Cần sửa instrumentation/label cardinality tại nguồn và tối ưu scrape/remote filtering theo SLO.

### Câu 33 — Monitor sender mất

Sender A chết; mọi `prometheus_remote_storage_*` series của A biến mất. Alert chỉ kiểm tra lag > 120s có còn firing?

**Đáp án:** Có thể không, vì vector input rỗng. Cần alert `up==0`/expected inventory/no-data từ monitor độc lập.

### Câu 34 — Canaries

`vector(1)` trên remote query API trả thành công. Đã chứng minh receiver có đủ samples từ Prometheus A chưa?

**Đáp án:** Không. Query không cần đọc time series; cần canary time series đi qua đúng sender/receiver/tenant.

### Câu 35 — Agent Mode

Một Prometheus Agent bị lag remote_write. Có nên query TSDB local đầy đủ và kiểm tra local alerting rules trên Agent như server?

**Đáp án:** Không. Agent Mode có khả năng query/rules khác Prometheus server; dùng remote backend/independent monitor và xác minh Agent WAL semantics/version.

### Câu 36 — Khi đóng incident

Receiver vừa trở lại HTTP 2xx, nhưng queue lag còn 30 phút và receiver query canary vẫn cũ. Đã phục hồi theo freshness SLO chưa?

**Đáp án:** Chưa. Cần backlog drain, kiểm tra remote query end-to-end và đối soát permanent loss/RPO.

## 18. Checklist nghiệm thu remote_write self-monitoring

### Nguồn và đường đi dữ liệu

- [ ] Xác định đúng Prometheus server/Agent version, scrape interval, workload và remote endpoints.
- [ ] Có sơ đồ scrape → TSDB/WAL → WAL watcher → shard queues → remote HTTP → receiver → query.
- [ ] Biết các loại samples cần gửi: float, native histogram, exemplars và metadata nếu dùng.
- [ ] Có số liệu local append/scrape để phân biệt thiếu input với sender bị nghẽn.
- [ ] Không coi `up=1` chứng minh remote_write thành công.
- [ ] Không coi remote HTTP 2xx chứng minh mẫu đã query được.
- [ ] Có canary đi qua đúng sender, tenant và receiver để kiểm tra freshness.
- [ ] Có expected inventory cho sender/endpoint/cluster; no-data không tự bằng 0.

### Queue, WAL và lag

- [ ] Đọc đúng `prometheus_remote_storage_samples_pending` là **queue RAM**, không phải toàn bộ backlog WAL.
- [ ] Theo dõi `queue_highest_timestamp_seconds` và `queue_highest_sent_timestamp_seconds` trên cùng queue.
- [ ] Dùng queue timestamp gap thay vì chỉ `time()-highest_sent` để xác định nghẽn khi nguồn idle.
- [ ] Chặn/diễn giải trường hợp gauges = 0 lúc queue chưa khởi tạo.
- [ ] Hiểu high-watermark không chứng minh mọi sample lịch sử đã được gửi đầy đủ.
- [ ] Theo dõi enqueue retries khi queues đầy.
- [ ] Theo dõi WAL watcher segment và TSDB WAL segment đúng labels/version.
- [ ] Không biến segment difference thành bytes/samples chính xác.
- [ ] Biết pending có thể plateau trong khi WAL backlog vẫn tăng.
- [ ] Có cảnh báo sớm trước vùng nguy cơ WAL truncation.
- [ ] Không coi local TSDB retention dài là remote backfill tự động.

### Success, retry, failed và dropped

- [ ] Theo dõi sent rate, retried rate, failed rate và dropped rate riêng.
- [ ] Biết retry có thể thành công, không phải permanent loss.
- [ ] Biết failed counter phản ánh lỗi nonrecoverable theo implementation.
- [ ] Phân loại dropped theo `reason` và write-relabel policy.
- [ ] Không page critical vì dropped intentionally filtered mà chưa xét baseline.
- [ ] Biết xử lý 400/401/403/429/5xx/timeouts khác nhau.
- [ ] Không cho phép secrets/token lộ qua labels, logs hoặc dashboard URLs.
- [ ] Xem histograms/exemplars counters khi dùng, không chỉ float samples.
- [ ] Xác minh receiver hỗ trợ protobuf v1/v2 trước khi đổi message type.
- [ ] Khi có permanent fail/drop, đối soát khoảng data bị mất và RPO.

### Queue tuning và capacity

- [ ] Đặt `queue_config.capacity` và `max_samples_per_send` theo benchmark/budget.
- [ ] Kiểm tra `shards_desired`, `shards` và `shards_max` theo endpoint.
- [ ] Không tự tăng max_shards khi receiver đã saturated/quota-limit.
- [ ] Theo dõi batch duration, sender CPU, memory, network và WAL disk.
- [ ] Hiểu memory ước lượng phụ thuộc shards × (capacity + max_samples_per_send), cộng caches.
- [ ] Biết `retry_on_http_429` và `sample_age_limit` thuộc `queue_config` ở cấu hình tham khảo.
- [ ] Biết sample_age_limit có thể làm mất các samples cũ khi backlog dài.
- [ ] Có throughput headroom sau recovery để `R_out > R_in` và drain backlog.
- [ ] Dùng compressed bytes metrics để sizing egress, không giả định byte/sample cố định.
- [ ] Không dùng queue capacity để giải quyết receiver không đủ steady-state throughput.
- [ ] Không lạm dụng restart/reload/xóa WAL khi chỉ có bottleneck receiver.

### HA, Receiver, query và cảnh báo

- [ ] Có panel/alerts phân biệt từng `instance,remote_name,url`; không che HA replica đang lỗi.
- [ ] Giám sát mỗi remote destination độc lập, đặc biệt primary/DR.
- [ ] Khi có Mimir HA tracker, hiểu elected replica và receiver-side dedup semantics.
- [ ] Với sharding + HA, các shards có HA group ID đúng và labels khác biệt.
- [ ] Với Agent Mode, dùng nguồn khác để đánh giá rules/query thay vì giả định có local TSDB như server.
- [ ] Có giám sát độc lập scrape `/metrics` của A/B và có đường alert không phụ thuộc remote đang lỗi.
- [ ] Có alert queue lag, permanent failures, unexpected drops và desired shards saturation.
- [ ] Có alert sender/queue missing, `up==0`, expected inventory và no-data.
- [ ] Có alert remote canary stale/missing hoặc query probe độc lập.
- [ ] Grafana không zero-fill No data thành 0 khi nguồn metrics biến mất.
- [ ] Query canary chứng minh đúng tenant/data mới, không chỉ `vector(1)`.
- [ ] Receiver-side quota, ingest/reject metrics và query frontend/storage health đều có owner.
- [ ] Đã thử receiver 503, 401, 429, queue full và query stale trong lab có quyền.
- [ ] Có runbook phân loại lỗi, rollback và điều kiện kết thúc incident.
- [ ] Có kế hoạch backfill được backend hỗ trợ nếu đã vượt giới hạn WAL replay.
- [ ] Phục hồi được xác nhận bằng lag giảm, throughput đủ, remote query freshness và data completeness.
- [ ] Incident report nêu rõ scrape gap, transport lag, permanent loss và vi phạm SLO.

**Tóm lược:** Để theo dõi `remote_write` đúng, cần kết hợp **queue timestamp gap, WAL watcher, pending, sent/retried/failed/dropped, shards và receiver query freshness**. `samples_pending` không phải tổng backlog, `time() - highest_sent` không phải lag thuần khi nguồn idle, retry không đồng nghĩa loss, HTTP 2xx không đồng nghĩa query đầy đủ. Khi receiver gặp sự cố, ưu tiên khôi phục đường ghi và xác minh catch-up trước khi tăng memory/shards. Đặc biệt với HA, hãy quan sát **từng sender và từng remote endpoint**, không để một bản khỏe che một bản lỗi.

## 19. Tài liệu tham khảo

- [Prometheus — Remote write tuning: WAL → queues, shards, capacity, memory và giới hạn replay](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration: remote_write, queue_config, retry_on_http_429, sample_age_limit](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Storage: local TSDB, WAL, remote write receiver](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/)
- [Prometheus — Agent Mode và khác biệt với server](https://prometheus.io/docs/prometheus/latest/feature_flags/)
- [Prometheus — PromQL functions: rate, increase, max_over_time, absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL operators: vector matching, comparisons và set operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — HTTP API, Runtime Config và query endpoints](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — promtool check config/rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus project source — remote queue manager metrics](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Prometheus project source — remote write storage metrics and WAL watcher](https://github.com/prometheus/prometheus/blob/main/storage/remote/write.go)
- [Prometheus Mixin — alerts for RemoteWriteBehind and DesiredShards](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet)
- [Prometheus — Internal architecture, remote write queue managers](https://github.com/prometheus/prometheus/blob/main/documentation/internal_architecture.md)
- [Grafana Labs — How to troubleshoot remote write issues in Prometheus](https://grafana.com/blog/how-to-troubleshoot-remote-write-issues-in-prometheus/)
- [Grafana Mimir — Configure high-availability deduplication](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/)
- [Kubernetes — Secrets and identity for Kubernetes applications](https://kubernetes.io/docs/concepts/configuration/secret/)
