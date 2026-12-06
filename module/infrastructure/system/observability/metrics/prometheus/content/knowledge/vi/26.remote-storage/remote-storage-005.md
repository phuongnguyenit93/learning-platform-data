# Điều chỉnh số shard, kích thước lô và dung lượng hàng đợi

## 1. Tình huống: Prometheus scrape bình thường nhưng dữ liệu ở kho từ xa chậm 20 phút

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus scrape metrics, tổ chức nhãn và time series, lưu TSDB, chạy PromQL, recording/alerting rules rồi có thể **remote write** dữ liệu sang kho lưu trữ khác để phục vụ truy vấn tập trung hoặc retention dài hạn. Một hệ thống có thể vẫn trả `up=1` và Grafana truy vấn **local Prometheus** bình thường, trong khi dashboard dùng **remote backend** hiển thị dữ liệu trễ hoặc thiếu.

Đường gửi remote write có hàng đợi và cơ chế song song riêng. Những quyết định chủ chốt là:

- **`min_shards` / `max_shards`**: số worker gửi đồng thời tối thiểu/tối đa.
- **`max_samples_per_send`**: số samples tối đa trong một HTTP request/batch.
- **`capacity`**: số samples đệm **trên mỗi shard** trước khi quá trình đọc WAL bị chặn.
- **`batch_send_deadline`**: thời điểm gửi ngay cả khi batch chưa đầy.
- **`min_backoff` / `max_backoff`**, `remote_timeout` và `retry_on_http_429`: cách chờ/đánh giá lỗi khi receiver chậm hoặc lỗi.

Đây là **hệ thống điều khiển dòng dữ liệu**. Tăng tất cả tham số lên tối đa không phải cách tối ưu: nhiều shards có thể làm receiver quá tải, batch lớn có thể vượt request limit, capacity lớn ăn RAM và kéo dài reshard, còn backoff thấp dễ tạo retry storm.

### Mục tiêu học tập

1. Giải thích đường dữ liệu WAL → queue shards → HTTP remote write receiver.
2. Phân biệt **ingest rate**, **send throughput**, **pending**, **WAL lag** và **dữ liệu đã được remote chấp nhận**.
3. Tính số shards ban đầu bằng thông lượng, latency request và hệ số dự phòng.
4. Chọn batch size theo throughput, payload size và giới hạn receiver, không chỉ theo số samples.
5. Chọn `capacity` theo tỷ lệ khuyến nghị **3–10× batch size** nhưng không nhầm nó với dung lượng WAL trên disk.
6. Đọc self-metrics để phát hiện backlog, retries, drops, non-recoverable failures và quá tải.
7. Thực hiện tuning theo một biến mỗi lần với benchmark, rollback, bảo mật và SLO dữ liệu.
8. Hiểu giới hạn WAL/độ trễ, đặc thù Remote Write 1.0/2.0 và native histograms theo phiên bản.

## 2. Kiến trúc remote write: local ingest không đồng nghĩa remote đã nhận

```mermaid
flowchart LR
    A["Ứng dụng / Exporter"] --> B["Prometheus scrape<br/>metric relabeling"]
    B --> C["Local TSDB + WAL"]
    C --> D["WAL watcher / reader"]
    D --> E["Series cache + write relabeling"]
    E --> F["Per-destination queue manager"]
    F --> S1["Shard 1<br/>buffer + batch"]
    F --> S2["Shard 2<br/>buffer + batch"]
    F --> SN["Shard N<br/>buffer + batch"]
    S1 --> H["HTTP Remote Write"]
    S2 --> H
    SN --> H
    H --> R["Receiver / remote backend"]
    R --> Q["Long-term storage / query"]
```

Đây là **sơ đồ logic**. Các chi tiết xử lý series metadata, native histograms, exemplars và cách WAL records đi qua watcher có thể khác theo Prometheus version.

### Ba trạng thái cần phân biệt

| Tín hiệu | Cho biết | Không chứng minh |
| --- | --- | --- |
| Local ingest thành công | Prometheus đã append samples vào TSDB/WAL | Receiver đã nhận |
| Local `/api/v1/query` trả series | Local query engine tìm thấy sample | Dữ liệu có ở remote backend |
| Remote send thành công | Sender nhận phản hồi chấp nhận theo protocol | Receiver có thể truy vấn ngay trên mọi frontend/replica |

**Không dùng `up{job="api"}=1` trên local Prometheus làm healthcheck duy nhất cho remote write.** Phải theo dõi queue lag và kiểm chứng **remote query/read-after-write** theo SLO của backend.

## 3. Mỗi remote write destination có queue manager riêng

Một Prometheus có thể cấu hình nhiều điểm đến:

```yaml
remote_write:
  - name: metrics-primary
    url: https://rw-primary.example.invalid/api/v1/push
  - name: metrics-disaster-recovery
    url: https://rw-dr.example.invalid/api/v1/push
```

Các URL trên **chỉ là placeholder tài liệu**; phải thay bằng endpoint được phê duyệt và có xác thực. Mỗi destination có queue/shards, các metrics và đặc điểm network/receiver riêng.

### Hệ quả

- Một destination có thể khỏe, destination khác chậm hoặc lỗi.
- Tổng RAM có thể tăng theo **số remote write destinations**, không chỉ tổng shards của một queue.
- Một thay đổi ở `metrics-primary` không mặc định chỉnh `metrics-disaster-recovery`.
- Khi so metrics, giữ label `remote_name`/`url` hoặc các labels tương ứng theo phiên bản để phân biệt đích. Đừng `sum` mọi destination rồi làm mất tín hiệu một bên lỗi.
- Nếu dùng hai remote backends vì HA/DR, phải thiết kế **mục tiêu dữ liệu và phản ứng lỗi riêng**.

**Remote write không phải cơ chế đồng bộ transaction hai hệ thống lưu trữ**. Một đích có thể xác nhận batch trước đích kia.

## 4. Hàng đợi nằm ở RAM, WAL mới là lớp bảo vệ bền vững

Theo tài liệu Prometheus, mỗi destination đọc records từ **WAL**, đưa samples vào **in-memory queue** thuộc các shards rồi gửi thành HTTP requests. Khi một shard queue đầy, quá trình đọc WAL vào các shards có thể bị chặn, khiến tiến độ gửi không theo kịp ingest.

```text
WAL trên disk (durability, giới hạn bởi retention/truncation)
   -> in-memory queue per shard (capacity)
      -> HTTP batch (max_samples_per_send)
         -> remote receiver
```

**Ba khái niệm không được đồng nhất:**

1. `capacity` đếm **sample slots trên một shard** trong **RAM**.
2. `max_samples_per_send` đếm số samples **trong mỗi HTTP batch**.
3. WAL lưu dữ liệu/records trên **disk**, có vòng checkpoint/truncation riêng.

Tăng `capacity` **không kéo dài thời gian bảo tồn WAL**, và không tạo ra một queue **bền vững vô hạn**. Nếu receiver down quá lâu, dữ liệu chưa gửi có thể bị mất khi WAL được truncate.

### Cảnh báo mất dữ liệu sau thời gian dài

Tài liệu remote write tuning của Prometheus cảnh báo: khi receiver không thể nhận dữ liệu **quá khoảng 2 giờ**, WAL có thể bị cắt và những samples chưa gửi sẽ mất khỏi đường remote write. Đây là **rủi ro vận hành cần chủ động monitor**, không phải một SLA bảo đảm chính xác “2h00 là mất” cho mọi phiên bản hoặc chế độ Agent. Không tăng batch/shards để giải quyết một receiver down thật sự kéo dài hàng giờ.

## 5. Các tham số `queue_config` được xác minh theo tài liệu hiện hành

| Trường | Mặc định Prometheus hiện hành | Ý nghĩa |
| --- | ---: | --- |
| `min_shards` | `1` | Shards tối thiểu; dùng khi khởi động queue |
| `max_shards` | `50` | Trần độ song song gửi requests |
| `capacity` | `10000` | Sample slots **mỗi shard** trong RAM |
| `max_samples_per_send` | `2000` | Samples tối đa trong một batch |
| `batch_send_deadline` | `5s` | Khoảng chờ tối đa để gửi batch chưa đầy, không tính retries sau đó |
| `min_backoff` | `30ms` | Delay retry ban đầu với lỗi có thể retry |
| `max_backoff` | `5s` | Trần delay exponential retry |
| `retry_on_http_429` | `false` | Có retry khi receiver phản hồi HTTP 429? |
| `sample_age_limit` | `0s` | `0s` nghĩa không chủ động drop do tuổi sample bởi setting này |

Thêm một tham số ở cấp `remote_write` (không nằm trong `queue_config`):

```yaml
remote_timeout: 30s
```

Đây là default thời gian timeout của một remote write HTTP request theo docs hiện hành. **Không chuyển `remote_timeout` vào trong `queue_config`**: đó là sai schema YAML.

**Quan trọng về phiên bản:** Trước khi áp dụng, kiểm tra [configuration reference đúng bản Prometheus](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) và `promtool check config`. Các giá trị/mức hỗ trợ có thể thay đổi.

## 6. File YAML ví dụ khởi đầu: giữ defaults có chủ đích

```yaml
# Trích đoạn prometheus.yml minh họa, KHÔNG phải deployment hoàn chỉnh.
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    remote_timeout: 30s
    # Ví dụ cấu hình xác thực qua file secret đã mount:
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    queue_config:
      min_shards: 1
      max_shards: 50
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: false
      sample_age_limit: 0s
```

**Đây là cấu hình minh họa**, không có endpoint/token thực và không giả định tất cả remote backends hỗ trợ cùng protocol hoặc URL path. Mọi thay đổi cần approval và kiểm tra quyền file secrets.

### Vì sao ví dụ cố tình giữ mặc định?

- Defaults Prometheus thường phù hợp phần lớn receiver.
- Tuning chỉ có ý nghĩa khi **có bằng chứng** pending/lag, lỗi, throttling hoặc memory pressure.
- Nếu không có workload measurement, tăng `max_shards` lên 500 có thể gây overload receiver, retry storm và OOM cho Prometheus.

**Thứ tự quyết định tốt:** đo → xác định bottleneck → đặt giả thuyết → sửa **một** tham số/nhóm tương quan → đo lại.

## 7. `min_shards` và `max_shards`: độ song song chứ không phải số targets

Prometheus ước tính số shards cần chạy theo ingest rate, dữ liệu còn đọng và thời gian gửi batches. Nó có cơ chế **autoscaling** trong khoảng `min_shards` tới `max_shards`.

- `min_shards`: mức tối thiểu; tăng có thể giảm giai đoạn warm-up lag khi biết trước receiver cần concurrency cao.
- `max_shards`: giới hạn tối đa; tăng chỉ hữu ích nếu backend và network **còn khả năng xử lý** nhiều requests đồng thời.
- Số shards thực tế có thể thay đổi trong khoảng, không được coi là luôn bằng `max_shards`.

### Một ví dụ không đúng

```text
500 scrape targets => phải đặt max_shards=500  # SAI
```

Shards là workers gửi **HTTP batches** tới **một remote destination**, không phải workers scrape targets. Số targets, số series và label cardinality ảnh hưởng input throughput, nhưng không xác định trực tiếp độ song song tối ưu.

### Tăng quá nhiều shards có thể gây gì?

1. Tăng đồng thời HTTP requests tại receiver, ảnh hưởng CPU và rate limit.
2. Tăng RAM queues và buffers ở Prometheus.
3. Tăng connection/concurrency pressure ở load balancer, TLS proxy, network.
4. Gia tăng số requests bị `429`/`503` khi receiver không đủ năng lực.
5. Tăng thời gian/độ phức tạp reshard và nguy cơ các queues đầy.

**Quy tắc:** nếu `shards` đã chạm `max_shards` mà lag tăng **và receiver còn headroom**, xem xét tăng trần từng bước. Nếu `429`/`5xx` tăng, **không mặc định** tăng trần.

## 8. Công thức gần đúng để ước tính nhu cầu shards

Giả sử trong benchmark:

- `R`: samples cần gửi / giây (**sau write relabeling**) đến một destination.
- `B`: số samples trung bình **mỗi request thành công**.
- `L`: thời gian một request/batch chiếm một sender shard (giây), bao gồm thực tế network/backend.
- `F`: hệ số dự phòng, ví dụ `1,2–1,5` do team chọn theo burst/latency.

Thông lượng gần đúng mỗi shard khi luôn có batch đầy:

\[
\mu_{\mathrm{shard}}\approx \frac{B}{L}\quad\mathrm{samples/s}.
\]

Số shards tối thiểu mang tính **ước tính ban đầu**:

\[
S_{\mathrm{needed}}\approx
\left\lceil \frac{R}{B/L}\times F\right\rceil.
\]

**Không phải công thức autoscaler nội bộ Prometheus.** Nó bỏ qua partial batches, reshard, retries, rate limit, histograms, per-series ordering và queue scheduling.

### Ví dụ

```text
R        = 60.000 samples/s
B        = 2.000 samples/request
L        = 0,20s/request
F        = 1,5
mu/shard = 2.000 / 0,20 = 10.000 samples/s
S        = ceil(60.000 / 10.000 × 1,5) = 9 shards
```

Nếu muốn đủ room cho burst và receiver cho phép, `max_shards` tối thiểu **cao hơn mức shards thực tế mong đợi**. Không tự kết luận nên đặt đúng 9 hay 50 khi chưa đo CPU/RAM/receiver concurrency.

## 9. Kiểm tra giới hạn receiver trước khi tăng shards

Sender chỉ là một nửa của pipeline. Receiver có thể giới hạn:

| Giới hạn phía receiver | Triệu chứng | Điều chỉnh ưu tiên |
| --- | --- | --- |
| Max concurrent requests | `429`, queue length tăng, latency tăng theo shards | Giới hạn shards, xin thêm capacity, backoff |
| Ingest samples/s theo tenant | `429` hoặc tenant throttling | Kiểm tra quota, giảm cardinality, tăng quota đúng quy trình |
| Max payload bytes/request | `413 Payload Too Large` | Giảm `max_samples_per_send` hoặc payload labels/histogram |
| Request timeouts | `504`/`503`/network timeout | Điều tra backend/network, chọn batch/shards hợp lý |
| Per-series ordering/out-of-order constraints | Non-retryable errors | Giải quyết timestamps, HA/replica labels, compatibility |
| Backend disk/compaction pressure | 5xx và ingest latency tăng | Scale/tối ưu receiver, không chỉ tăng shards |

### Một trần thông lượng đơn giản

Nếu receiver chỉ nhận tối đa `R_backend=40.000 samples/s` còn sender ingest `R=60.000 samples/s` liên tục:

\[
\Delta R = R-R_{\mathrm{backend}}=20000\ \mathrm{samples/s}
\]

thì backlog tăng **khoảng 20.000 samples mỗi giây**, dù `max_shards` nâng lên 200. Capacity lớn chỉ **trì hoãn** lúc bị chặn; **không giải quyết** thiếu năng lực lâu dài.

**Điều đúng phải làm:** xử lý quota/scale backend, giảm telemetry không thiết yếu trước remote write hoặc thay đổi thiết kế sharding/tenancy, đồng thời định nghĩa hành vi khi data loss risk.

## 10. `max_samples_per_send`: kích thước lô theo samples

`max_samples_per_send` giới hạn số samples gom vào một request gửi. Tăng batch có thể:

- Giảm số HTTP requests/giây, chi phí headers/TLS/protobuf overhead.
- Cải thiện throughput khi receiver xử lý batch lớn hiệu quả.
- Tăng payload size, RAM buffer, thời gian encode/decode và tail latency.
- Gây `413` hoặc timeout nếu receiver/proxy có giới hạn kích thước.

### So sánh khái niệm

Với `R=60.000 samples/s` và giả sử **toàn bộ batches đều đầy**:

| Batch size | Requests/s ước tính trên toàn destination | Đổi lại |
| --- | ---: | --- |
| 500 | 120 | Nhiều requests, payload nhỏ |
| 1.000 | 60 | Mức trung gian |
| 2.000 | 30 | Mặc định tham khảo |
| 4.000 | 15 | Ít requests, payload lớn |
| 8.000 | 7,5 | Payload lớn hơn; phải có receiver benchmark |

Đây là **request count nếu đạt batch đầy và không retry**. Thực tế có partial batches, retries, exemplars/histograms và receiver limits nên requests/s cao hơn.

### Chọn batch size theo payload bytes

`2.000 float samples` với labels ngắn có thể nhẹ hơn rất nhiều so với `2.000 native histogram samples` có nhiều buckets/metadata. Một cấu hình “2.000 samples” **không xác định** kích thước HTTP body cố định. Đo bytes/request thực và kiểm tra reverse proxy `client_max_body_size`/backend request limit.

## 11. `batch_send_deadline`: độ trễ khi tốc độ thấp

Shard gửi khi batch đủ điều kiện hoặc đến mốc deadline, ngay cả khi **chưa gom đủ** `max_samples_per_send`.

Ví dụ một shard chỉ nhận 100 samples/s:

```text
max_samples_per_send = 2000
batch_send_deadline  = 5s

Sau 5 giây nhận khoảng 500 samples, shard có thể gửi partial batch.
```

Nếu đặt deadline 30s để giảm requests thì batch có thể đủ 2.000 samples sau 20s, và được gửi sớm hơn mốc 30s. **Deadline là giới hạn chờ để flush partial batch, không phải lịch cố định chỉ gửi 30s/lần**.

### Tradeoff

| Điều chỉnh | Lợi ích tiềm năng | Rủi ro |
| --- | --- | --- |
| `5s → 1s` | Remote sample có thể đến sớm hơn ở tải thấp | Nhiều partial requests và overhead |
| `5s → 10s` | Batches đầy hơn, ít requests | Remote query có thể trễ hơn |
| `max_samples_per_send` tăng nhưng deadline giữ 5s | Không nhất thiết có batch lớn hơn khi tải thấp | Ít lợi ích và memory footprint cao hơn |

**Tổng delay** còn gồm scrape interval, WAL reader, queue backlog, network, retry, receiver ingestion và query visibility. Không báo “end-to-end freshness ≤batch_send_deadline”.

## 12. `capacity`: số sample slots trên từng shard

`capacity=10000` nghĩa **mỗi shard** có tối đa khoảng 10.000 samples chờ trong in-memory queue (bên cạnh batches đang được chuẩn bị/gửi). Với `S` shards:

\[
Q_{\mathrm{slots}}\approx S\times capacity.
\]

Ví dụ `S=16`, `capacity=10000`:

```text
16 × 10.000 = 160.000 buffered sample slots
```

Một phép chia thô khi `R=60.000 samples/s`:

\[
\mathrm{buffer\ time}\approx160000/60000\approx2.67s.
\]

**Không diễn giải 2,67 giây là “đủ chịu mất kết nối 2,67 giây” có bảo đảm.** Dữ liệu phân phối theo shards không đều, batches và WAL reader có hành vi riêng; khi một shard đầy, **toàn bộ WAL read vào các shards** có thể bị chặn. WAL trên disk vẫn là nơi có backlog lịch sử chưa gửi.

### Hướng dẫn tỷ lệ capacity/batch

Prometheus khuyến nghị `capacity` khoảng **3–10 lần `max_samples_per_send`**. Với batch 2.000:

```text
3 × 2.000 = 6.000
5 × 2.000 = 10.000   # mặc định
10× 2.000 = 20.000
```

Quy tắc này là **guideline**, không phải hard validation. Tăng capacity vượt xa 10× không nhất thiết có ích và có thể trì hoãn quá trình reshard.

## 13. Capacity tăng không chữa được receiver downtime kéo dài

Giả sử receiver down 5 phút, ingest `60.000 samples/s`:

\[
60000\times300=18\,000\,000\ \mathrm{samples\ chưa\ gửi}.
\]

Với `16×10000=160000` slots, queue RAM chỉ chứa một **phần nhỏ** của số samples phát sinh. Những records chưa được queue đọc tiếp vẫn nằm trong WAL trong phạm vi còn được giữ. **Không thể tăng `capacity` từ 10.000 lên một triệu mà xem đó là thiết kế durable 5 phút**: memory sẽ tăng mạnh, vẫn có WAL truncation risk.

### Tính thời gian catch-up sau khi receiver phục hồi

Nếu sender/backend có thể gửi `R_send=90.000 samples/s`, trong khi ingest vẫn `R_in=60.000 samples/s`:

\[
R_{\mathrm{net\ drain}}=90000-60000=30000\ \mathrm{samples/s}.
\]

Để xử lý backlog 18 triệu samples (bỏ qua hạn chế khác):

\[
t_{\mathrm{catchup}}\approx18000000/30000=600s=10\ \mathrm{phút}.
\]

Nếu `R_send≤R_in`, backlog **không thể giảm bền vững**, dù sender có nhiều shards. Thêm shards chỉ có ích khi backend và network còn năng lực.

## 14. Bộ nhớ remote write: không chỉ các phần tử trong queue

Prometheus lưu series ID → labels mapping cho các series xuất hiện trong WAL để đóng gói requests, đồng thời duy trì queues/batches và các cấu trúc runtime khác.

Tài liệu remote write tuning nêu nhiều deployments thấy **RAM tăng khoảng 25%** khi bật remote write, nhưng **không phải cam kết** vì phụ thuộc số series/churn và topology.

Một mô hình định tính:

\[
M_{\mathrm{remote}}\propto
M_{\mathrm{series\ cache}}+
S\times(capacity+maxSamplesPerSend)\times b_{\mathrm{inmem}}+
M_{\mathrm{overhead}}.
\]

Trong đó `b_inmem` là bytes/sample trong bộ nhớ, **không** là 1–2 B/sample nén của TSDB blocks. Nó bao gồm object/queue representations, label references và runtime overhead theo implementation.

### Ví dụ tổng slots

| Max shards | Capacity | Batch | Slots tương đối ≈ `S×(capacity+batch)` |
| ---: | ---: | ---: | ---: |
| 8 | 10.000 | 2.000 | 96.000 |
| 16 | 10.000 | 2.000 | 192.000 |
| 32 | 10.000 | 2.000 | 384.000 |
| 32 | 20.000 | 4.000 | 768.000 |

Đây là **số slots tham khảo, không phải dung lượng bytes chính xác**. Không coi “192.000 slots × 2 bytes TSDB” là mức memory cần; chi phí labels/cache có thể lớn hơn nhiều.

**Tuning an toàn:** khi tăng batch/capacity, xem lại `max_shards` cùng lúc trong kế hoạch capacity, kiểm tra `process_resident_memory_bytes`/container memory/oom và series churn.

## 15. Resharding không miễn phí: tránh cấu hình gây churn

Prometheus tự động thay đổi số shards theo throughput và backlog. Resharding có thể cần **drain các queues đang hoạt động và lập lại phân phối**, ảnh hưởng memory và latency.

Nếu `capacity` quá lớn:

- Có nhiều samples đang đệm cần xử lý trước khi hoàn tất reshard.
- Backend đang chậm có thể kéo dài việc drain.
- Tăng shard count không ngay lập tức mang lại throughput kỳ vọng.

Nếu `max_shards` quá cao:

- Các đợt backlog ngắn có thể dẫn đến nhiều HTTP workers, tạo tải đột biến cho receiver.
- Hệ thống có thể dao động giữa scaling và throttling.

Nếu `min_shards` quá cao:

- Giữ nhiều goroutines/requests/queues ngay cả khi traffic thấp.
- Receiver phải chịu concurrency không cần thiết khi Prometheus vừa restart.

**Chọn mặc định làm baseline; chỉ điều chỉnh min shards khi startup lag được chứng minh và có đủ receiver capacity.**

## 16. Backoff và retry: đặt đúng để không tạo bão yêu cầu

Các trường:

```yaml
queue_config:
  min_backoff: 30ms
  max_backoff: 5s
```

Khi nhận lỗi được xem là **retryable** theo sender/protocol, Prometheus dùng exponential backoff giữa các lần thử, tăng dần cho tới trần `max_backoff`.

Mô hình minh họa:

```text
30ms -> 60ms -> 120ms -> 240ms -> 480ms
-> 960ms -> 1,92s -> 3,84s -> tối đa ~5s
```

Thứ tự thực tế có thể khác do jitter/version và logic sender; đây là **mô tả hành vi**, không phải trace exact từng retry.

### Chọn backoff theo loại sự cố

| Sự cố | Điều cần kiểm tra | Tuning nào có thể phù hợp |
| --- | --- | --- |
| Packet loss/timeout thoáng qua | Lỗi ngắn, retry thành công | Defaults thường đủ |
| `503` backend overload | CPU/IO/rate limit backend | Backoff dài hơn, giảm concurrency |
| `429` tenant quota | Quota/throttle, `Retry-After` nếu receiver cung cấp | Chỉ bật retry 429 khi hiểu chính sách |
| `400` invalid sample | Nhãn/timestamp/protocol | **Không** coi tăng backoff là cách chữa |
| `401`/`403` auth | Token/permissions/expiry | Sửa auth, không lặp request vô hạn |
| `413` payload too large | Request body size | Giảm batch hoặc histogram/labels |

**Retry không làm receiver khỏe lên.** Một backend đã overload có thể bị đẩy nặng thêm nếu nhiều senders đều retry liên tục.

## 17. `retry_on_http_429` không phải cờ sửa mọi quota issue

Theo tài liệu cấu hình hiện hành, `retry_on_http_429` mặc định **false** và khả năng này được đánh dấu có thể thay đổi theo version. Khi bật:

```yaml
queue_config:
  retry_on_http_429: true
```

Sender có thể retry khi receiver từ chối với HTTP **429 Too Many Requests**. Nhưng nếu quota nhỏ hơn ingest rate lâu dài, backlog sẽ **không bao giờ bắt kịp**; dữ liệu có nguy cơ quá tuổi WAL hoặc `sample_age_limit`.

### Quy trình quyết định

1. Xác minh 429 do **quota có thể tạm thời phục hồi** hay giới hạn cứng.
2. Xem `remote_name`, tenant và receiver-specific error details.
3. Đo `R_in` so với throughput backend đã được cấp.
4. Làm rõ receiver có bảo đảm idempotency/retry và cần backoff ra sao.
5. Nếu phù hợp, bật 429 retry có kiểm soát trên staging/canary.
6. Monitor pending/lag, retries, failed/dropped và áp lực RAM.

**Không bật retry 429 rồi kết luận data loss đã được giải quyết**. Khi ingest > quota liên tục, phải giảm nguồn hoặc tăng năng lực/quota.

## 18. `sample_age_limit`: tránh gửi quá cũ nhưng có thể tự làm mất dữ liệu

Mặc định:

```yaml
queue_config:
  sample_age_limit: 0s
```

`0s` nghĩa sender **không cố ý loại sample vì tuổi** theo cấu hình này.

Nếu đặt:

```yaml
queue_config:
  sample_age_limit: 30m
```

những samples đã quá 30 phút so với thời điểm xét có thể bị **drop** thay vì tiếp tục gửi. Điều này đôi khi phục vụ workload ưu tiên freshness hơn backfill, nhưng **không phải cách “tăng tốc remote write” miễn phí**: nó chính thức đánh đổi **tính đầy đủ của dữ liệu**.

### Khi nào không nên dùng?

- SLO, kiểm toán hoặc phân tích lịch sử yêu cầu ingest đủ.
- Remote backend thường mất kết nối trên 30 phút.
- Chưa có alert về dropped samples và documented data-loss policy.

**Một queue ngắn và số samples_pending thấp có thể là do dữ liệu đã bị drop**, không phải vì receiver khỏe. Phải xem dropped/failed counters.

## 19. Công thức sizing tổng quan theo ba tầng

Để lập kế hoạch từ workload tới cấu hình:

```text
Lớp 1 — Source:
  R_local_ingest       = accepted samples/s vào TSDB
  R_remote_destination = samples/s sau write_relabel_configs

Lớp 2 — Network/Receiver:
  B_effective          = samples/batch thành công
  L_effective          = seconds/batch khi receiver hoạt động
  S_required           ≈ ceil(R_remote × L_effective / B_effective × F)

Lớp 3 — Buffer:
  capacity_per_shard  ≈ 3–10 × max_samples_per_send
  RAM_slots_budget    ≈ max_shards × (capacity + max_samples_per_send)
  WAL_backlog         phụ thuộc thời gian outage/throughput và WAL truncation
```

**Không thể rút gọn thành một tham số “queue size = số samples trong 2h”.** WAL không phải RAM queue, và receiver có thể có batch byte limits/tenant quotas khó dự báo bằng số samples đơn thuần.

## 20. Tuning theo triệu chứng, không theo cảm giác

| Triệu chứng đo được | Giả thuyết ưu tiên | Điều chỉnh phù hợp |
| --- | --- | --- |
| `samples_pending` tăng, shards đạt max, receiver còn rảnh | Sender thiếu parallelism | Tăng `max_shards` từng bước |
| Pending tăng và receiver `429`/CPU 100% | Receiver throttling | Giảm shards/tốc độ gửi, scale/quota/backend |
| Requests/s quá cao, batch nhỏ, latency ổn | Batch overhead đáng kể | Tăng `max_samples_per_send` hoặc deadline phù hợp |
| `413` từ receiver | Payload lớn | Giảm `max_samples_per_send` |
| Nhiều partial batches ở low traffic, dữ liệu không cần realtime | Deadline quá ngắn | Tăng `batch_send_deadline` |
| Remote data đến trễ ở low traffic dù queue không backlog | Deadline/receiver visibility | Cân nhắc giảm deadline |
| Queue thường đầy trong spike vài giây nhưng backend bắt kịp | Capacity thiếu burst buffer | Tăng `capacity` trong RAM budget |
| Queue đầy liên tục, gửi < ingest nhiều giờ | Thiếu throughput bền vững | Capacity đơn thuần không đủ; xử lý receiver |
| OOM sau khi tăng shards/batch/capacity | Memory budget vượt | Giảm shards/capacity, kiểm tra series cache/churn |
| Retry tăng với 5xx | Receiver quá tải/lỗi | Backoff, giảm concurrency, khắc phục backend |
| Non-retryable failed/dropped tăng | Input/auth/protocol/age limit | Sửa nguyên nhân; không thêm shard mù quáng |

**Đừng điều chỉnh 5 tham số trong cùng một deployment** rồi không biết thay đổi nào giúp hay gây lỗi. Benchmark theo canary/step và có rollback.

## 21. Bộ self-metrics quan trọng của remote write queue

Prometheus expose những metrics thuộc namespace `prometheus_remote_storage_*`; tên/labels có thể khác theo phiên bản và số destinations. **Kiểm tra trực tiếp `/metrics` của Prometheus đang chạy trước khi đưa query vào dashboard**.

| Metric | Loại | Câu hỏi vận hành |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Gauge | Hiện còn bao nhiêu float samples trong queue shards chưa gửi? |
| `prometheus_remote_storage_samples_total` | Counter | Bao nhiêu float samples đã gửi từ queue? |
| `prometheus_remote_storage_samples_retried_total` | Counter | Những samples nào từng phải thử gửi lại do lỗi có thể recover? |
| `prometheus_remote_storage_samples_failed_total` | Counter | Những samples nào gặp lỗi gửi không recoverable? |
| `prometheus_remote_storage_samples_dropped_total` | Counter theo `reason` | Đã loại samples do relabel, quá tuổi hoặc nguyên nhân khác? |
| `prometheus_remote_storage_enqueue_retries_total` | Counter | Đã bao nhiêu lần enqueue không thành công vì shard queue đầy? |
| `prometheus_remote_storage_shards` | Gauge | Hiện đang chạy bao nhiêu shards? |
| `prometheus_remote_storage_shards_desired` | Gauge | Autoscaler đang muốn bao nhiêu shards? |
| `prometheus_remote_storage_shards_max` | Gauge | Trần shards đã cấu hình là bao nhiêu? |
| `prometheus_remote_storage_shard_capacity` | Gauge | Capacity mỗi shard đang dùng? |
| `prometheus_remote_storage_max_samples_per_send` | Gauge | Batch maximum được cấu hình? |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram | Mỗi lần send mất bao lâu? |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge | Timestamp mới nhất được enqueue đến destination? |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge | Timestamp mới nhất đã được sender báo gửi thành công? |
| `prometheus_remote_storage_bytes_total` | Counter | Bytes remote send đã truyền, theo cách đo của implementation? |

Với native histograms/exemplars, kiểm tra thêm `prometheus_remote_storage_histograms_pending`, `histograms_total`, `histograms_failed_total`, `histograms_retried_total` và các equivalents cho exemplars nếu phiên bản hỗ trợ. **Đừng dùng duy nhất float `samples_pending` để kết luận queue native histogram hoàn toàn không backlog**.

### Nhãn destination

Metrics thường có labels `remote_name` và `url`. Một query chỉ theo một destination minh họa:

```promql
prometheus_remote_storage_samples_pending{
  remote_name="metrics-central"
}
```

Nếu thiếu `remote_name`, đừng thay bằng label tưởng tượng; mở `/metrics` để xem tên và labels thực. Có thể có nhiều Prometheus instances với cùng `remote_name`, nên panel/alert còn cần label phân biệt sender `job/instance/cluster`.

## 22. PromQL để theo dõi pending, send rate và retries

```promql
# Số samples đang chờ trong RAM queue của từng destination.
prometheus_remote_storage_samples_pending

# Tốc độ samples đã gửi từ queue, per destination.
rate(prometheus_remote_storage_samples_total[5m])

# Lỗi retryable; counter phải dùng increase/rate.
increase(prometheus_remote_storage_samples_retried_total[15m])

# Lỗi không recoverable.
increase(prometheus_remote_storage_samples_failed_total[15m])

# Samples bị drop, phân biệt lý do.
sum by (remote_name, reason) (
  increase(prometheus_remote_storage_samples_dropped_total[15m])
)

# Queue enqueue bị full.
increase(prometheus_remote_storage_enqueue_retries_total[15m])
```

### Không cộng mọi destinations khi đang tìm một đích bị lỗi

```promql
# Có thể che 1 destination hỏng khi destination khác gửi bình thường:
sum(rate(prometheus_remote_storage_samples_total[5m]))

# Thường hữu ích hơn để phân biệt từng destination:
sum by (remote_name, url) (
  rate(prometheus_remote_storage_samples_total[5m])
)
```

**Lưu ý metric naming theo implementation:** `samples_total` là float samples đã gửi; native histograms và exemplars có counters riêng trong các phiên bản hỗ trợ. Tổng remote traffic không phải lúc nào bằng mỗi `rate(samples_total)`, đặc biệt khi workload có nhiều histogram samples.

## 23. Đọc số shards thực, desired và max để tìm trần

```promql
# Số worker đang gửi.
prometheus_remote_storage_shards

# Autoscaler muốn bao nhiêu worker.
prometheus_remote_storage_shards_desired

# Trần đang cấu hình.
prometheus_remote_storage_shards_max

# Số slots mỗi queue shard.
prometheus_remote_storage_shard_capacity
```

### Ví dụ A: sender bị giới hạn concurrency

```text
shards         = 16
shards_desired = 30
shards_max     = 16
samples_pending tăng
receiver CPU 40%, không 429/5xx
```

Đây là **dấu hiệu** cần thử tăng max shards ở canary, vì autoscaler muốn tăng và receiver còn capacity. Nhưng cũng kiểm tra network/payload bytes/latency và tránh giả định CPU 40% = receiver có 60% ingest headroom.

### Ví dụ B: receiver quá tải

```text
shards         = 50
shards_desired = 80 (desired có thể vượt trần)
shards_max     = 50
HTTP 429 tăng
receiver throttling/quota đã đầy
```

Không nên nâng max lên 100 để “đáp ứng desired”. Hãy xử lý quota/backend, giảm traffic không quan trọng, và điều chỉnh backoff/throttle. **Desired là phép ước tính phía sender, không phải cam kết receiver có thể chịu số shards đó.**

### Nếu desired thấp nhưng queue vẫn có spike?

Autoscaler có độ trễ cập nhật theo điều kiện đo; burst ngắn có thể xuất hiện trước khi shard count tăng. Capacity có thể hấp thụ spike nhỏ, nhưng cần kiểm tra thời gian và tần suất spike thay vì tăng min shards ngay.

## 24. Đo backlog age, không chỉ `samples_pending`

Hai gauges quan trọng:

```promql
prometheus_remote_storage_queue_highest_timestamp_seconds
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Ý nghĩa:**

- `queue_highest_timestamp_seconds`: timestamp mới nhất đã được enqueue vào queue.
- `queue_highest_sent_timestamp_seconds`: timestamp mới nhất đã được queue gửi thành công.

Độ lệch **trong phạm vi queue đã đọc**:

```promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Kết quả là số **giây theo timestamp của samples**, không phải số giây wall-clock HTTP request chờ trong một queue.

### Cần kiểm tra cả độ cũ so với thời điểm hiện tại

```promql
# Trường hợp workload scrape liên tục, xem sample mới nhất đã gửi cũ bao lâu.
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds

# Xem WAL reader/enqueue đã đến mốc sample mới chưa.
time() - prometheus_remote_storage_queue_highest_timestamp_seconds
```

**Ba cảnh báo đo lường quan trọng:**

1. Các gauges có thể là **0 khi chưa có samples**; `time()-0` cho số giây rất lớn nhưng không có ý nghĩa lag. Chỉ xét sau khi destination đã hoạt động.
2. Nếu một shard đầy khiến **WAL reader bị chặn**, `queue_highest_timestamp` cũng có thể **đứng yên**. Difference giữa hai queue timestamps có thể nhỏ dù dữ liệu mới còn đọng trong WAL. Vì vậy phải quan sát cả độ cũ so với `time()` và input rate.
3. Nếu nguồn metric hiếm khi phát sample hoặc timestamp nguồn bị trễ/sai clock, `time()-highest_sent` không phải pure network lag. Cần biết cadence và timestamp semantics của workload.

### Vì sao không dùng metric cũ một cách mù quáng?

Một số version có `prometheus_remote_storage_highest_timestamp_in_seconds` nhưng trong mã Prometheus hiện đại metric này được **đánh dấu deprecated**, nên ưu tiên các gauges `queue_highest_*` phù hợp và xác minh server version.

## 25. Phân biệt `pending`, `WAL backlog` và `receiver visibility`

Giả sử:

```text
R_in       = 60k samples/s
R_sent     = 40k samples/s
queue      = gần đầy
WAL reader = bị chặn vì một shard đầy
receiver   = nhận thành công nhưng ingest chưa được query ngay
```

Chúng ta có ít nhất ba lớp độ trễ:

| Độ trễ | Vị trí | Dấu hiệu |
| --- | --- | --- |
| **WAL → queue** | Reader chưa đưa records mới vào shards | Enqueued timestamp cũ so với local source |
| **Queue → receiver ACK** | Shards đọng batches/retries | Pending, sent timestamp cũ, retries |
| **Receiver ACK → query visibility** | Backend xử lý/index/cache/replicate | Sender đã gửi nhưng remote query chưa thấy |

**Đừng mặc định remote ACK = sample đã query được mọi nơi**. Backend có thể có write-to-query visibility lag và replication delay; cần synthetic end-to-end probe hoặc query phía remote theo SLO.

### Một metric “pending thấp” chưa đủ

Pending thấp có thể có nghĩa:

- Receiver thực sự xử lý nhanh.
- WAL reader bị chặn/bị lỗi và chưa enqueue data mới.
- `sample_age_limit` đã loại quá nhiều samples.
- `write_relabel_configs` drop hầu hết source samples.
- Metric đó thuộc **destination khác** so với dashboard đang xem.

Phải nhìn **tổng hợp nhiều signals**, không phán đoán từ một gauge.

## 26. Tính request duration từ histogram

Với metric `prometheus_remote_storage_sent_batch_duration_seconds`:

```promql
# Trung bình thời gian send/batch trong 5 phút, per destination.
rate(prometheus_remote_storage_sent_batch_duration_seconds_sum[5m])
/
rate(prometheus_remote_storage_sent_batch_duration_seconds_count[5m])
```

Nếu histogram xuất classic `_bucket`, xem p95:

```promql
histogram_quantile(
  0.95,
  sum by (remote_name, le) (
    rate(prometheus_remote_storage_sent_batch_duration_seconds_bucket[5m])
  )
)
```

**Không coi p95 200ms trên batches là p95 end-to-end sample delivery**. Thời gian này đo **send call**, chưa gồm chờ đầy batch, WAL backlog, backoff, receiver query visibility.

### Khi duration tăng sau khi tăng batch

Một batch lớn có thể giảm requests/s nhưng tăng duration. Hãy đo:

\[
\mathrm{effective\ throughput}\approx
\frac{\mathrm{samples\ successfully\ sent}}{\mathrm{second}}
\]

và compare với `R_in`, không chỉ tối ưu requests/s hay p95 request duration riêng lẻ.

## 27. Kiểm tra batch payload và network cost

```promql
# Tốc độ bytes sent sau compression theo self-metric.
rate(prometheus_remote_storage_bytes_total[5m])

# Bytes/sample trung bình của float sample đã gửi;
# không dùng như hard estimate cho histogram-heavy workload.
rate(prometheus_remote_storage_bytes_total[5m])
/
rate(prometheus_remote_storage_samples_total[5m])
```

### Những yếu tố làm bytes/sample thay đổi

- Độ dài labels và số unique label values.
- Series churn (cache metadata, repeated labels).
- Kiểu sample: float so với native histogram.
- Remote Write 1.0/2.0 protobuf encoding, metadata/exemplars.
- Compression và batch packing hiệu quả.

**Trong RW2.0**, bytes metric có thể bao gồm metadata trong request; phép chia bytes/samples có thể phóng đại nếu workload nhiều histograms/exemplars. Không lấy nó làm đúng kích thước mỗi data point ở receiver để quyết định memory/retention.

### Benchmark cần biết giới hạn bytes request

Nếu gateway có giới hạn 1 MiB per request, batch 8.000 histogram samples có thể vượt dù batch 8.000 float samples vẫn qua. Đo actual body sizes ở receiver/proxy nếu tooling hỗ trợ, không nhúng credentials/token vào logs.

## 28. So sánh tốc độ local append và remote send cẩn thận

Local accepted samples rate:

```promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))
```

Remote float samples send rate, per destination:

```promql
sum by (remote_name) (
  rate(prometheus_remote_storage_samples_total[5m])
)
```

**Không mặc định phải bằng nhau** vì:

1. `write_relabel_configs` có thể drop samples trước gửi remote.
2. Native histograms/exemplars có counters riêng.
3. Remote queue có backlog, đang drain dữ liệu lịch sử hoặc retry.
4. Recording rules tạo derived samples được append vào TSDB và có thể được remote write.
5. Một Prometheus có **nhiều destinations**, mỗi bên filters khác nhau.
6. Input/local và output có thể được đo với nhịp scrape khác nhau.

**Điều cần đo là rate kỳ vọng của từng destination** sau các filters và contract, rồi so với send/lag thực, không dùng tổng TSDB head appends làm ngưỡng tuyệt đối cho mọi remote queue.

## 29. `write_relabel_configs` giảm outbound nhưng không giảm local TSDB

Ví dụ gửi một subset metrics:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'go_.*|process_.*'
        action: drop
    queue_config:
      max_shards: 16
      capacity: 10000
      max_samples_per_send: 2000
```

**Chỉ là ví dụ**, không nên copy filter này vào production vì có thể vô tình bỏ metrics mà dashboard/SLO thực sự cần.

Thứ tự tương đối:

```text
Exporters -> scrape -> metric_relabel_configs
  -> local TSDB/WAL append
     -> remote_write external labels + write_relabel_configs
        -> remote queue + receiver
```

### Hai loại relabel khác nhau

| Bộ lọc | Xảy ra ở đâu? | Ảnh hưởng local TSDB |
| --- | --- | --- |
| `metric_relabel_configs` | Trước ingest sample vào TSDB | Có thể giảm local samples/series |
| `write_relabel_configs` | Trước remote send | **Không giảm** phần đã ingest local |

**Không chữa local TSDB OOM bằng cách chỉ drop tại remote write**. Remote write cardinality có thể giảm, nhưng local head/index/WAL vẫn nhận những series ấy.

### Không dùng `write_relabel_configs` để che sự cố SLO

Khi giảm outbound samples, inventory phải ghi rõ remote backend **không còn đủ** các metrics bị drop. Một dashboard remote báo “No data” khi local còn sample là kết quả policy, không nhất thiết queue bị lỗi.

## 30. Remote Write 1.0, 2.0 và kiểu sample ảnh hưởng tuning

Remote Write có nhiều phiên bản protocol, và `queue_config` không thể tự biến receiver cũ thành receiver hiểu định dạng mới.

Trong các phiên bản Prometheus hiện hành:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    # Default hiện hành: prometheus.WriteRequest (Remote Write 1.0).
    protobuf_message: prometheus.WriteRequest
```

Nếu **receiver xác nhận hỗ trợ RW2.0**:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    protobuf_message: io.prometheus.write.v2.Request
```

Đây là **hai ví dụ cấu hình thay thế nhau**, không đặt hai entries trùng đích nếu không muốn nhân đôi dữ liệu.

### Điểm khác nhau đáng quan tâm

| Thuộc tính | RW1.0 payload | RW2.0 payload |
| --- | --- | --- |
| Protobuf message | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Metadata/native histograms | Có phụ thuộc sender options/khả năng tương thích | Thiết kế hỗ trợ trực tiếp nhiều metadata/exemplars/histograms |
| Mức độ tương thích | Phổ biến với nhiều receiver cũ | Cần receiver support đúng message/spec |
| HTTP content negotiation | Theo protocol 1.x | Định danh protobuf message trong Content-Type |
| Ứng dụng tuning | Các yếu tố queue/batch/shards vẫn phải đo | Encoding/payload bytes có thể khác, cần benchmark mới |

**Không nhầm Remote Write 2.0 với remote read, Prometheus HTTP API `/api/v1/query` hoặc Prometheus Agent mode**. Chúng là các khái niệm khác nhau.

### Chú ý tình trạng đặc tả

Tại thời điểm biên soạn, đặc tả Remote Write 2.0 được công bố với trạng thái **experimental/RC** ở một số tài liệu. Hãy kiểm tra **chính phiên bản sender/receiver** trước khi bật trên hệ thống quan trọng; không chỉ thấy option trong config mà khẳng định protocol interop hoàn toàn.

## 31. Native histograms và exemplars không phải “một sample float bình thường”

Một native histogram sample có cấu trúc bucket/count/sum và metadata khác float sample. Dù nhìn từ góc độ time series, payload có thể lớn hơn nhiều và được đo bằng counters riêng:

```promql
prometheus_remote_storage_histograms_pending

rate(prometheus_remote_storage_histograms_total[5m])

increase(prometheus_remote_storage_histograms_failed_total[15m])

increase(prometheus_remote_storage_histograms_retried_total[15m])
```

**Ghi nhớ:**

- `send_native_histograms` và tính năng scrape native histogram có behavior/default khác nhau theo version và protobuf message.
- Với `io.prometheus.write.v2.Request`, `send_native_histograms` được mô tả là no-op vì protocol thiết kế để gửi native histograms.
- Receiver/gateway có thể có limit theo **bytes** hoặc schema histogram; cùng batch 2.000 samples không có footprint tương đương float-only.
- Không coi `prometheus_remote_storage_samples_pending=0` là “không có pending” nếu histogram queue còn tồn tại.

### Nếu chuyển RW1.0 → RW2.0

Benchmark lại **bytes/s, request duration, sample/histogram counters, receiver accept/reject behavior và freshness**, vì message encoding khác có thể thay đổi điểm cân bằng batch/shard.

## 32. HTTP lỗi nào có thể retry, lỗi nào cần sửa?

| HTTP/result | Nguyên nhân thường gặp | Hành động |
| --- | --- | --- |
| 2xx + response đúng protocol | Request được xử lý thành công ở mức transport | Tiếp tục theo dõi lag/remote query visibility |
| `429 Too Many Requests` | Quota/throttling | Đánh giá `retry_on_http_429`, backoff, quota, concurrency |
| `500–504` | Backend/proxy lỗi hoặc overload | Retry/backoff nếu phù hợp, chẩn đoán receiver |
| `400 Bad Request` | Label/timestamp/remote write encoding sai | Sửa metrics/protocol, không tăng shards |
| `401 Unauthorized` | Token sai/hết hạn | Sửa auth và quyền |
| `403 Forbidden` | Quyền tenant/ingest bị từ chối | Sửa policy, không bypass auth |
| `413 Payload Too Large` | Batch body quá lớn | Giảm batch hoặc payload; kiểm tra limit |
| `415 Unsupported Media Type` | Receiver không hiểu protobuf/content type | Kiểm tra RW1/RW2 protocol |
| TLS/network timeout | Network/CA/routing, receiver không phản hồi | Kiểm tra trust/network, retry có hạn |

**Không viết một danh sách “mọi 5xx đều luôn retry mãi” như hợp đồng tuyệt đối.** Sender/version, receiver retry semantics, `remote_timeout` và policy vận hành quyết định số lần thử; quá lâu có thể vượt giới hạn WAL hoặc age limit.

### RW2.0 có thêm ngữ nghĩa xác nhận số đã ghi

Với Remote Write 2.0, các response headers dạng `X-Prometheus-Remote-Write-*-Written` có thể đóng vai trò xác nhận số float/histogram/exemplar samples đã thực sự ghi. Receiver không hỗ trợ đúng headers/protocol có thể khiến sender báo lỗi hoặc gây tương thích sai.

**Điều quan trọng:** Không tự chế một receiver trả `HTTP 200` khi chưa ghi samples, rồi cho rằng sender đã đảm bảo mọi điểm đến được persist. Kiểm tra protocol conformance và kết quả query backend trong lab.

## 33. Thay remote write tuning cần validate file và bảo vệ endpoint

Ví dụ Prometheus cấu hình remote write với TLS và authorization:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    queue_config:
      min_shards: 2
      max_shards: 16
      capacity: 12000
      max_samples_per_send: 3000
      batch_send_deadline: 5s
      min_backoff: 100ms
      max_backoff: 10s
      retry_on_http_429: true
```

**Cấu hình là một phương án benchmark giả định, không phải recommendation dùng đại trà.** Ở đây capacity/batch=4× trong khoảng guideline, nhưng muốn dùng thực tế phải xác minh backend quota/concurrency, token, memory và retry behavior.

### Không tắt TLS validation cho “nhanh”

Tránh `insecure_skip_verify: true` hoặc `curl -k` trong production. Dùng CA/trust store hợp lệ, cấu hình server name và credential files có permissions phù hợp. Nếu reverse proxy yêu cầu header tenant/authorization, đặt theo spec của provider; không đẩy secrets vào URLs, metrics labels hoặc Grafana screenshots.

### Validate trước deploy

```bash
promtool check config ./prometheus.yml
```

Sau đó triển khai theo GitOps/Operator/change-management có quyền. Prometheus có thể reload config bằng SIGHUP hoặc `POST /-/reload` khi HTTP lifecycle được bật; **không phải lệnh nào trong bài được chạy trên production**.

**Tránh reload lặp liên tục để “chữa queue lag”**. Nó có thể làm queues phải tái tạo/drain và gây gián đoạn ngắn.

## 34. Lab tính toán A: tìm shards ban đầu

**Môi trường:** sử dụng số liệu giả lập; **không cần tạo remote receiver**.

Cho:

```text
Samples sau write_relabel   R = 48.000 samples/s
Mỗi request đầy            B = 2.000 samples
Thời gian gửi thành công    L = 0,25s/request
Hệ số dự phòng              F = 1,5
Receiver max concurrency       16 requests
```

### Tính throughput/shard

\[
\mu=2000/0.25=8000\ \mathrm{samples/s/shard}.
\]

### Tính nhu cầu shards

\[
S=\left\lceil(48000/8000)\times1.5\right\rceil=9.
\]

**Đáp án:** cần thử khoảng **9 active shards** theo mô hình sơ bộ. Có thể giữ max trên 9 nhưng dưới trần receiver 16 để autoscaler có biên tăng; chọn thực tế theo benchmark.

### Thử nếu latency tăng lên 0,50s

```text
mu/shard = 2.000 / 0,50 = 4.000 samples/s
S        = ceil(48.000 / 4.000 × 1,5) = 18
```

Nếu receiver chỉ cho 16 concurrent requests, `18 >16`: không nên ép 18 shards; cần tối ưu backend/batch hoặc giảm nguồn. **Tăng parallelism có thể làm latency tăng thêm**, nên phép tính không giải quyết vòng feedback này.

## 35. Lab tính toán B: chọn batch và capacity

**Giả định:** destination ingest `48.000 samples/s`, receiver chịu body có tối đa 5.000 float samples/batch trong trường hợp này.

### Phương án 1 — Giữ defaults

```yaml
queue_config:
  max_shards: 16
  max_samples_per_send: 2000
  capacity: 10000
  batch_send_deadline: 5s
```

Ở 16 active shards:

```text
Max RAM queue slots (không tính batches) = 16×10.000 = 160.000
RAM slots tham khảo gồm batches        = 16×(10.000+2.000) = 192.000
Full batches needed/s                   = 48.000/2.000 = 24
```

### Phương án 2 — Batch 4.000 và capacity 20.000

```yaml
queue_config:
  max_shards: 16
  max_samples_per_send: 4000
  capacity: 20000
  batch_send_deadline: 5s
```

Khi batches đầy:

```text
Full batches needed/s         = 48.000/4.000 = 12
Capacity/batch ratio          = 20.000/4.000 = 5×
RAM slots incl. batch         = 16×(20.000+4.000) = 384.000
RAM slots delta vs option 1   = +192.000 slots
```

### Câu hỏi

**Có nên chọn phương án 2 ngay?**

**Đáp án:** Chưa đủ cơ sở. Giảm requests/s nhưng tăng slot footprint **2×**, body bytes có thể vượt receiver limit với histograms, và request duration có thể tăng. Chỉ chọn nếu benchmark chứng minh throughput/freshness cải thiện mà memory/latency/throttling đạt SLO.

## 36. Lab tính toán C: capacity chịu được burst bao lâu?

Giả sử:

```text
Current active shards = 12
capacity              = 10.000 per shard
Ingest rate            = 36.000 samples/s
Receiver tạm ngưng     = 20s
```

Slots tổng:

\[
Q=12\times10000=120000\ \mathrm{samples}.
\]

Samples đến trong 20s:

\[
N=36000\times20=720000\ \mathrm{samples}.
\]

**Kết luận:** RAM queues không đủ giữ 720.000 samples. Khi đầy, WAL watcher bị chặn và các records còn lại chờ trong WAL. **Không diễn giải là 600.000 samples chắc chắn mất ngay**; mất dữ liệu xảy ra khi dữ liệu chưa gửi bị loại/già theo retention/WAL/age limit hoặc gặp lỗi khác.

### Đố thêm

Nếu receiver phục hồi có thể gửi 54.000/s trong khi ingest còn 36.000/s:

\[
R_{\mathrm{drain}}=54000-36000=18000/s.
\]

720.000 samples backlog cần khoảng **40s** để xử lý theo mô hình đơn giản (bỏ qua overhead), không phải 20s. Nếu send capacity chỉ 30.000/s, backlog **tiếp tục tăng**.

## 37. Lab PromQL chỉ đọc: xác minh sender đang khỏe

**Điều kiện:** một Prometheus lab có remote write destination và được phép đọc. Nếu không có server/receiver, làm lab trên fixtures và các công thức ở các mục trước; **không tạo thêm file bên ngoài hai tệp được giao** trong bước tạo bài này.

### Bước 1 — Kiểm tra queue metrics tồn tại

```promql
prometheus_remote_storage_shards
prometheus_remote_storage_shards_max
prometheus_remote_storage_samples_pending
```

Nếu queries rỗng, xác minh `remote_write` đã cấu hình, self-scrape và version. **Không thay rỗng bằng 0**.

### Bước 2 — Xem send và errors

```promql
rate(prometheus_remote_storage_samples_total[5m])
increase(prometheus_remote_storage_samples_retried_total[15m])
increase(prometheus_remote_storage_samples_failed_total[15m])
increase(prometheus_remote_storage_samples_dropped_total[15m])
```

### Bước 3 — Xem lag

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
time() - prometheus_remote_storage_queue_highest_timestamp_seconds
```

Chỉ diễn giải khi gauges khác 0 và nguồn có cadence đủ thường xuyên.

### Bước 4 — Xem receiver

Kiểm tra ingest rate, `429`/`5xx`, latency, errors, quota và memory/CPU từ **backend riêng**; sender không thể tự chứng minh receiver đã index/query được.

### Bước 5 — Ghi baseline

```text
Destination: ...
Version sender/receiver: ...
R_in after write relabel: ... samples/s
R_sent: ... samples/s
Current / desired / max shards: ... / ... / ...
Pending: ... samples
Enqueue retries: ... / 15m
Non-recoverable failed: ... / 15m
Dropped by reason: ...
Lag age (queue/enqueued/sent): ... seconds
Receiver HTTP 429/5xx: ...
CPU/memory/egress cost: ...
```

**Không đổi config khi chưa có baseline.** Không nên dùng một phút ít traffic để đặt max shards cho giờ cao điểm.

## 38. Quy trình tuning theo một vòng đo lường có kiểm soát

Một lần điều chỉnh remote write có thể ảnh hưởng **khả năng giữ dữ liệu dài hạn, SLA báo cáo và chi phí receiver**. Quy trình đúng:

```mermaid
flowchart TD
    A["Đo baseline sender + receiver"] --> B["Xác định bottleneck"]
    B --> C{"Vấn đề chính?"}
    C -->|"Concurrency sender"| D["Thử max_shards"]
    C -->|"HTTP batch overhead"| E["Thử max_samples_per_send"]
    C -->|"Burst nhỏ làm queue đầy"| F["Thử capacity"]
    C -->|"Backend throttle / lỗi"| G["Sửa backend/quota, retry/backoff"]
    D --> H["Staging/canary và so before/after"]
    E --> H
    F --> H
    G --> H
    H --> I{"Đạt SLO và giới hạn memory?"}
    I -->|Có| J["Rollout dần + theo dõi"]
    I -->|Không| K["Rollback + điều tra tiếp"]
```

### Bước 1 — Ghi mục tiêu có thể đo

Ví dụ SLO nội bộ minh họa:

```text
Remote freshness p95 < 30s khi receiver khỏe
Không có non-recoverable failed/dropped ngoài policy
Pending backlog trở về baseline sau burst 5m
Receiver HTTP 429 và 5xx không tăng
Sender không OOM; CPU/memory trong ngân sách
```

Các ngưỡng này **không phải mặc định Prometheus**; phải thống nhất theo yêu cầu doanh nghiệp và backend.

### Bước 2 — Chỉ đổi một nhóm tham số có liên hệ

Ví dụ thử `max_samples_per_send: 2000 → 3000`. Vì guideline capacity/batch, giữ `capacity=10000` (tỷ lệ ~3,33×) có thể hợp lý; **không đồng thời tăng max_shards lên 200** nếu mục tiêu chỉ đánh giá batch size.

### Bước 3 — Đối chiếu cùng tải

Theo dõi ít nhất một chu kỳ normal và peak có thể quan sát được, xét variation:

- Samples/s theo traffic thực.
- HTTP send batch latency và bytes/s.
- Shards actual/desired/max.
- Pending, lag age, WAL enqueue progress.
- Receiver 429/5xx, CPU/memory và queue visibility.
- Sender RAM/CPU và local scrape/query health.

### Bước 4 — Quyết định có số liệu

Giữ thay đổi nếu **throughput/freshness cải thiện** và không làm failure, costs hoặc data loss risk tăng quá giới hạn. Nếu không, **rollback config** bằng cùng source-of-truth và xác minh counters/lag sau khi trở về baseline.

## 39. Runbook A — Pending tăng nhưng receiver còn sức chứa

**Triệu chứng:**

```text
samples_pending tăng nhiều phút
shards_desired > shards_max
shards == shards_max
receiver CPU và quota còn headroom
429/5xx thấp, batch send latency bình thường
```

### Hướng xử lý

1. Đối chiếu remote destination chính xác và nhãn `remote_name`.
2. Kiểm tra `R_in` sau write relabel và `R_sent`; nhìn backlog trend.
3. Xác minh receiver có thể nhận thêm concurrent sends, gồm cả proxy giới hạn connections.
4. Tính `S_needed≈ceil(R×L/B×F)` từ số đo thực.
5. Tăng `max_shards` **từng bước**; không bật mức quá cao ngay.
6. Giữ capacity/batch ratio trong vùng hợp lý, kiểm tra RAM.
7. Quan sát shards scale up, `R_sent` tăng, pending và lag **giảm bền vững**.
8. Nếu receiver bắt đầu 429/5xx, rollback và xử lý backend thay vì tăng tiếp.

### Khi nào không phải thiếu shards?

Nếu shards còn thấp dù desired không tăng, pending chỉ spike ngắn, có thể autoscaler đang điều chỉnh và queue có đủ buffer. Nếu send latency tăng gấp đôi sau khi tăng shards, receiver đang bị saturation; công thức throughput trên mỗi shard phải đo lại.

## 40. Runbook B — Sender liên tục nhận HTTP 429

**Triệu chứng:** retry counters tăng, receiver trả 429 do tenant quota hoặc concurrency.

### Quy trình

1. Xem receiver response cụ thể, service/tenant, quota và có hay không `Retry-After`.
2. Đo ingest samples/s thực so với quota được cấp.
3. Nếu bursts ngắn và receiver có thể phục hồi, đánh giá `retry_on_http_429` với backoff theo contract receiver.
4. Nếu limit bền vững thấp hơn `R_in`, giảm samples không quan trọng hoặc xin tăng capacity/quota.
5. Xem `max_shards` có đang đẩy quá nhiều concurrent requests làm 429 tăng không.
6. Nếu `sample_age_limit` đang bật, theo dõi dropped samples vì backlog có thể qua tuổi.
7. Monitor WAL reader lag/time since sent; không chỉ pending.
8. Không che alarm bằng cách chỉ đổi `min_backoff` từ 30ms thành 1s.

**Nhớ:** retry 429 là cơ chế đối phó lỗi tạm thời, không phải giấy phép vượt quota.

## 41. Runbook C — Receiver down 90 phút

Giả sử remote destination không nhận requests trong 90 phút; local Prometheus còn scrape bình thường.

### Nguy cơ

- Remote write queue đầy và WAL reader bị chặn.
- Backlog tăng trong WAL.
- Receiver có thể phục hồi nhưng cần **catch-up capacity** lớn hơn ingest hiện tại.
- Nếu outage tiếp tục vượt vùng dữ liệu còn giữ được trong WAL, samples chưa gửi có nguy cơ mất.

### Hành động theo mức độ ưu tiên

1. Xác minh **outage receiver/network/auth** bằng logs/HTTP status.
2. Không cho nhiều sender đồng loạt gửi retry storms khiến receiver vừa phục hồi lại ngã.
3. Giữ local Prometheus và WAL khỏe: disk free, CPU, memory, replay/compaction.
4. Bảo đảm receiver có thể tiếp nhận backlog khi phục hồi; chuẩn bị quota hoặc scale thích hợp.
5. Kiểm tra `sample_age_limit` có drop data chủ động hay không.
6. Đo remote send rate > ongoing ingest rate sau phục hồi; ước lượng catch-up time.
7. Theo dõi **remote data coverage** ở các khoảng outage; nếu có gap, ghi incident/data loss event.
8. Không xóa WAL/chunks/head bằng shell để “reset queue”.

### Phép tính minh họa

```text
R_in = 20.000 samples/s
Outage = 90m = 5.400s
Backlog ≈ 108.000.000 samples

Backend sau phục hồi gửi được 50.000 samples/s
Net drain = 50.000 - 20.000 = 30.000 samples/s
Catch-up ≈ 108.000.000 / 30.000 = 3.600s = 60 phút
```

**Một giờ catch-up là ước lượng trong điều kiện không có thêm lỗi**, không phải deadline được Prometheus bảo đảm. Remote backend có thể bỏ quá cũ do retention/accepted timestamp limits hoặc quá tải khi backfill.

## 42. Runbook D — Tăng shard/batch làm Prometheus OOM

**Bối cảnh:** sau rollout `max_shards: 50→200`, `capacity: 10000→50000`, `max_samples_per_send: 2000→8000`, Prometheus RSS tăng rất mạnh.

### So slots lý thuyết

Trước:

\[
50\times(10000+2000)=600000\ \mathrm{slots}.
\]

Sau:

\[
200\times(50000+8000)=11\,600\,000\ \mathrm{slots}.
\]

So với trước, số slot tiềm năng tăng:

\[
11600000/600000\approx19.33\ \mathrm{lần}.
\]

**Không có nghĩa RAM thực tăng chính xác 19,33×**, vì actual shards có thể không chạm max, cache series độc lập và object sizes khác nhau. Nhưng đây là tín hiệu thiết kế config **rất rủi ro**.

### Điều tra

1. Xem memory RSS, GC, container limit/OOMKilled.
2. Xem actual shards vs configured max.
3. Xem queue pending/capacity, series churn và metadata cache.
4. Kiểm tra bên receiver có throughput tăng tương xứng không.
5. Rollback qua pipeline có quyền, tránh restart dồn dập.
6. Chia nhỏ tuning: khôi phục capacity/batch gần defaults, thử max shards theo bước.

**Nếu local Prometheus OOM liên tục, cả scrape/query/alerting đều có thể bị ảnh hưởng**, nên remote write performance không được tối ưu bằng cách phá khả năng vận hành Prometheus cốt lõi.

## 43. Runbook E — Pending thấp nhưng dữ liệu remote bị thiếu

Tình huống:

```text
prometheus_remote_storage_samples_pending ≈ 0
Grafana dùng remote backend có gaps
Local Prometheus vẫn còn metric nguồn
```

**Không kết luận “remote write hoàn toàn khỏe”.** Làm theo thứ tự:

1. Xác định đúng remote destination, tenant và thời gian.
2. Kiểm tra `write_relabel_configs` có chủ động lọc metric/labels không.
3. Xem `samples_dropped_total{reason=...}` và `sample_age_limit`.
4. Xem `samples_failed_total` (non-retryable) và logs invalid labels/timestamp.
5. Kiểm tra `queue_highest_timestamp`/`queue_highest_sent_timestamp` có đang đứng yên; WAL reader có thể đã ngừng tiến.
6. Kiểm tra receiver ACK/partial ingestion, index visibility và thời gian compaction.
7. Với RW2.0, kiểm tra receiver response headers đúng spec và compatibility.
8. Kiểm tra remote query dedup/HA replica labels, retention và tenant ACL.
9. Nếu outage dài, đánh giá nguy cơ WAL đã truncate trước khi data được gửi.
10. Ghi nhận data gaps và hậu quả với SLO/alerts; không tự backfill từ local TSDB bằng công cụ không tương thích.

### Vì sao dễ bị đánh lừa?

Counter `samples_total` tăng chỉ nói sender đã gửi samples theo metric; backend query có thể trả thiếu do tenant khác, retention khác hoặc write accepted chưa query-visible. Ngược lại, receiver đọc được metric hôm nay không chứng minh **không có gap của ngày hôm qua**.

## 44. Alerting rules tham khảo cho remote write

Những alert này là **mẫu cần chỉnh nhãn và ngưỡng**, không phải file có thể copy thẳng vào production. Tốt nhất monitor remote write từ **hệ thống bên ngoài**, vì nếu chính Prometheus sender down, self-metrics/rules của nó cũng dừng.

```yaml
groups:
  - name: remote-write-health
    interval: 1m
    rules:
      - alert: RemoteWriteQueueHasBacklog
        expr: |
          prometheus_remote_storage_samples_pending > 50000
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote write queue backlog: {{ $labels.remote_name }}"
          description: |
            Pending samples đã cao kéo dài.
            Kiểm tra shards, receiver 429/5xx, và WAL lag.

      - alert: RemoteWriteNonRecoverableFailures
        expr: |
          increase(prometheus_remote_storage_samples_failed_total[10m]) > 0
        for: 1m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote write có samples gửi thất bại"

      - alert: RemoteWriteEnqueueBlocked
        expr: |
          increase(prometheus_remote_storage_enqueue_retries_total[10m]) > 0
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote write queue thường bị đầy"

      - alert: RemoteWriteSentTimestampOld
        expr: |
          (
            time() -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 120
          and
          prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote write gửi sample cũ hơn 2 phút"
```

### Những giới hạn của mẫu

- Pending `50000` không phải ngưỡng phổ quát; phụ thuộc `capacity×shards` và expected burst.
- `sent_timestamp_old>120s` **không phù hợp** nếu metric được phép rất thưa hoặc timestamp nguồn đã trễ.
- Bài mẫu chưa có alert về `samples_dropped_total` hay native histograms; cần bổ sung theo workload.
- Rule self-monitoring trên cùng Prometheus có thể ngừng khi chính server down; cần external monitors.
- Với nhiều senders và destinations, phải giữ labels đủ để route tới đúng owner, không gộp mù mọi queues.

## 45. Dashboard Grafana: những panels tối thiểu

| Panel | PromQL / nguồn | Mục đích |
| --- | --- | --- |
| Samples pending | `prometheus_remote_storage_samples_pending` | Áp lực queue RAM |
| Active/desired/max shards | `shards` / `shards_desired` / `shards_max` | Xem autoscaling có chạm trần |
| Send throughput | `rate(samples_total[5m])` | Tốc độ float samples đã gửi |
| Retryable errors | `rate(samples_retried_total[5m])` | Chất lượng đường HTTP |
| Non-recoverable errors | `increase(samples_failed_total[15m])` | Mất samples do gửi thất bại |
| Dropped by reason | `sum by(reason)(rate(samples_dropped_total[5m]))` | Nhận diện policy/error data drop |
| Enqueue retries | `rate(enqueue_retries_total[5m])` | Dấu hiệu queue full |
| Queue lag | `time() - queue_highest_sent_timestamp_seconds` | Freshness, với ngữ cảnh nguồn |
| Batch p50/p95 duration | `sent_batch_duration_seconds` | Backend/network latency |
| Sender RAM/CPU | Process/container metrics | OOM, GC, CPU overhead |
| Receiver 429/5xx/quota | Backend ingress/ingest metrics | Xác định giới hạn bên nhận |
| Remote query age/coverage | Synthetic query qua remote backend | End-to-end SLO |

### Cần đọc theo chuỗi thời gian

Đặt khoảng xem **1h** để thấy burst, **24h** để thấy lịch công việc và **7d** để so deployments/quota changes. Hãy gắn annotations khi đổi config để phân biệt tối ưu thực với thời điểm traffic tự giảm.

**Không dùng dashboard tự query qua remote backend duy nhất để báo khi remote backend down.** Một hệ thống independent nên monitor sender/receiver và gửi cảnh báo ngoài đường phụ thuộc đang hỏng.

## 46. Bài tập tình huống có đáp án

### Bài 1 — Shards liên quan targets không?

**Đề:** Prometheus có 300 scrape targets. Có phải đặt `max_shards=300`?

**Đáp án:** Không. Shards là workers gửi batches tới mỗi remote destination; sizing dựa trên samples/s, batch latency, receiver quota và memory.

### Bài 2 — Mặc định

**Đề:** `min_shards`, `max_shards`, `max_samples_per_send` mặc định là gì trong docs hiện hành?

**Đáp án:** `1`, `50` và `2000`; cần kiểm tra phiên bản thực khi triển khai.

### Bài 3 — Hệ số capacity/batch

**Đề:** Batch=3.000 samples, muốn capacity trong guideline 3–10×. Khoảng là gì?

**Đáp án:** **9.000–30.000** slots mỗi shard. Đây là hướng dẫn, không bắt buộc luôn đặt 10×.

### Bài 4 — Tính throughput per shard

**Đề:** Batch 2.000 samples, duration 0,25s.

**Đáp án:** `2000/0.25=8000 samples/s/shard` theo giả định batches đầy và không retry.

### Bài 5 — Tính shards

**Đề:** Input 48.000/s, per-shard 8.000/s, margin 1,5.

**Đáp án:** `ceil(48000/8000×1.5)=9` shards tham khảo, còn tùy backend concurrency.

### Bài 6 — Receiver chỉ chịu 40.000/s

**Đề:** Sender có 60.000/s, tăng `max_shards` rất cao có giải quyết được không?

**Đáp án:** Không; backlog tăng ròng khoảng **20.000/s** nếu receiver limit là hard cap. Cần thêm receiver capacity hoặc giảm source/filtered outbound.

### Bài 7 — Tăng batch

**Đề:** Với 60.000 samples/s, tăng batch 2.000→4.000, requests/s full batch ra sao?

**Đáp án:** Từ khoảng **30** xuống **15 requests/s** nếu không retry và batch luôn đầy; chưa chứng minh throughput/latency cải thiện.

### Bài 8 — Deadline với ít traffic

**Đề:** 100 samples/s, batch max 2.000, deadline 5s. Khi nào gửi?

**Đáp án:** Có thể gửi partial batch khoảng **500 samples** theo deadline 5s, không phải đợi đủ 2.000.

### Bài 9 — Deadline 30s nhưng đủ batch sau 20s

**Đáp án:** Shard có thể gửi khi batch đầy sau **20s**, không phải bắt buộc chờ 30s.

### Bài 10 — Capacity của 12 shards

**Đề:** `capacity=10000`, active shards=12.

**Đáp án:** Khoảng **120.000 RAM queue slots**, chưa kể batches và series cache.

### Bài 11 — 20 giây outage

**Đề:** Input 36.000/s, outage 20s, queues chỉ 120.000 slots.

**Đáp án:** Có 720.000 samples tới; RAM queues không chứa hết. WAL giữ backlog trong phạm vi retention/truncation; **không có nghĩa 600.000 samples mất ngay**.

### Bài 12 — Catch-up

**Đề:** Backlog 720.000, sender sau phục hồi gửi 54.000/s khi ingest 36.000/s.

**Đáp án:** Net drain 18.000/s; cần khoảng **40s** theo mô hình đơn giản.

### Bài 13 — `samples_pending=0` luôn tốt?

**Đáp án:** Không. Có thể records không được đọc, filtered/dropped, source không phát dữ liệu hoặc metrics sai destination. Kiểm tra sent/enqueued timestamps, dropped/errors và remote query.

### Bài 14 — Desired shards trên trần

**Đề:** `desired=80`, `max=50`, receiver liên tục 429. Có nên tăng max=100?

**Đáp án:** Không mặc định. 429 cho thấy throttling; cần quota/concurrency/backoff/backend capacity trước.

### Bài 15 — Mất dữ liệu do `sample_age_limit`

**Đề:** Đặt `sample_age_limit=30m` rồi receiver down 2h.

**Đáp án:** Samples quá tuổi có thể bị **drop**, tạo gaps ngay cả khi WAL vẫn còn records. Setting này đánh đổi completeness để ưu tiên freshness.

### Bài 16 — Retry 429 mặc định

**Đáp án:** `retry_on_http_429=false` theo docs cấu hình hiện hành; chỉ đổi khi backend retry semantics/quota và data-loss policy đã rõ.

### Bài 17 — HTTP 413

**Đề:** Sender tăng batch, receiver trả `413 Payload Too Large`.

**Đáp án:** Giảm `max_samples_per_send` hoặc payload bytes/histogram complexity, kiểm tra proxy/body limit. Tăng shards không chữa request body quá lớn.

### Bài 18 — Thế nào là slowest stage?

**Đề:** Sender gửi 100.000/s, receiver ACK nhanh nhưng remote query nhìn dữ liệu trễ 2 phút.

**Đáp án:** Khả năng nghẽn ở **receiver query visibility/index/replication**, không nhất thiết queue sender. Cần monitor remote end-to-end.

### Bài 19 — Memory slots sau tuning

**Đề:** Max shards=200, capacity=50.000, batch=8.000.

**Đáp án:** `200×(50000+8000)=11.600.000` slots lý thuyết; memory bytes thực còn phụ thuộc representation/cache và active shards.

### Bài 20 — Remote Write 2.0

**Đề:** Receiver chỉ hiểu RW1 payload nhưng sender đổi `protobuf_message=io.prometheus.write.v2.Request`.

**Đáp án:** Có thể lỗi content type/protobuf và mất dữ liệu gửi. Phải xác minh compatibility và thử end-to-end trước rollout, không coi việc có option trong sender là bằng chứng receiver hỗ trợ.

### Bài 21 — Write relabeling

**Đề:** Đã drop 80% metrics bằng `write_relabel_configs`. Local TSDB disk có giảm 80% không?

**Đáp án:** Không. Write relabeling xảy ra **sau local ingest**; nó giảm outbound remote samples chứ không giảm phần đã ghi local.

### Bài 22 — Float sample counters và native histograms

**Đề:** `samples_pending=0` và `histograms_pending=5000`.

**Đáp án:** Remote queue **vẫn có pending histogram data**. Phải đọc tất cả sample types liên quan và receiver schema.

### Bài 23 — Mất dữ liệu sau outage dài

**Đề:** Receiver down quá thời gian WAL còn giữ và samples cũ không được gửi.

**Đáp án:** Có nguy cơ mất data remote do WAL truncation; **queue_config không tạo durable replay vô hạn**. Cần khắc phục outage, xác minh gaps và incident response.

### Bài 24 — Alert cần người quan sát bên ngoài

**Đề:** Rule trên chính Prometheus cảnh báo remote queue lag. Khi Prometheus crash, rule có tiếp tục không?

**Đáp án:** Không. Cần monitor từ Prometheus HA/nguồn bên ngoài, hoặc independent receiver monitoring để phát hiện khi sender mất.

## 47. Checklist nghiệm thu cấu hình shards, batch và queue

1. Đã xác định **Prometheus version**, server/agent mode và protocol remote write tương thích?
2. Có inventory từng `remote_write.name`/`url`/tenant và owner?
3. Đã xác minh receiver hỗ trợ RW1.0 hay RW2.0 đúng protobuf message?
4. Nếu dùng RW2.0, đã thử headers/ACK và remote query visibility?
5. Có metric contract cho float, native histogram, exemplar và metadata?
6. Đã biết `R_in` **sau write relabeling** cho từng destination?
7. Đã đo `R_sent`/`samples_total` và loại sample nào được đếm?
8. Đã đo p50/p95 batch duration và request payload bytes?
9. Đã đối chiếu max concurrent HTTP requests/quota của receiver?
10. Có dùng `S≈ceil(R×L/B×F)` chỉ làm **sizing baseline**, không coi là autoscaler exact?
11. Đã đọc `shards`, `shards_desired` và `shards_max` cùng lúc?
12. Không tăng max shards khi receiver đang bị `429`/`5xx` do overload?
13. Có kiểm tra RAM khi tăng `max_shards` và số destinations?
14. `max_samples_per_send` có nằm trong sample/payload byte limits của receiver?
15. Có so số requests/s trước/sau batch change với workload tương đương?
16. `batch_send_deadline` có phù hợp data freshness ở tải thấp?
17. Đã hiểu deadline chỉ quyết định flush partial batch, **không phải end-to-end freshness SLA**?
18. `capacity` có được tính **trên mỗi shard**, không phải tổng queue?
19. Capacity/batch ratio có trong guideline **3–10×** hoặc có lý do khác đã benchmark?
20. Có tính `max_shards×(capacity+batch)` làm chỉ báo memory exposure?
21. Đã tính series ID/labels cache và cardinality churn, không dùng 1–2 B/sample TSDB để đo RAM?
22. Có biết WAL reader có thể bị chặn **khi một shard queue đầy**?
23. Có phân biệt RAM queue buffer với backlog đang nằm trong WAL?
24. Đã hiểu WAL truncation có thể làm mất dữ liệu sau outage dài?
25. `sample_age_limit` có giá trị phù hợp data-loss policy, không drop ngầm?
26. Có đánh giá `retry_on_http_429` theo receiver quota và idempotency?
27. `min_backoff`/`max_backoff` có giúp tránh retry storm?
28. `remote_timeout` được đặt đúng cấp `remote_write`, không bên trong `queue_config`?
29. Có alert `samples_failed_total`, `samples_dropped_total` và enqueue retries?
30. Có quan sát cả `queue_highest_timestamp` và `queue_highest_sent_timestamp`?
31. Có tránh lấy `time()-0` thành lag khi chưa gửi samples?
32. Có phân biệt WAL reader lag, queue send lag và receiver query visibility lag?
33. Có cách kiểm tra remote query end-to-end cùng tenant/labels?
34. Có phát hiện data gaps, không chỉ kiểm tra “có mẫu mới nhất”?
35. Có dashboard xem local samples/s và remote sent riêng, giải thích write relabel differences?
36. Có kiểm tra `write_relabel_configs` không drop metrics SLO/alerts cần thiết?
37. Có biết write relabeling không giảm local TSDB/head/WAL?
38. Có log/audit deployment thay đổi queue config, không ghi bearer token?
39. Có TLS/CA hợp lệ, không dùng insecure validation làm giải pháp production?
40. Có `promtool check config` trước rollout?
41. Đã test staging/canary và chỉ thay một nhóm tham số liên quan mỗi lần?
42. Có so before/after ở cùng peak/normal traffic và cùng số destinations?
43. Có rollback plan khi receiver 429, memory pressure hoặc queue lag tăng?
44. Có policy scale/quota receiver nếu throughput bền vững thiếu?
45. Có kiểm tra Prometheus local scrape, TSDB và recording/alerting rules **không bị ảnh hưởng** bởi tuning?
46. Có external monitoring nếu chính Prometheus sender down?
47. Đã ghi owner, SLO data freshness, loss allowance, runbook và hậu kiểm?

## 48. Tổng kết: không tối ưu từng knob tách rời

Remote write là đường gửi **bất đồng bộ**: Prometheus ghi local TSDB/WAL, rồi queue manager chia samples qua các shards, đóng batches và gửi HTTP tới receiver. Vì vậy, **local scrape khỏe không chứng minh remote storage đã nhận dữ liệu đầy đủ**.

Quyết định có hiệu quả xuất phát từ **workload đã đo**:

- **Shards** điều khiển **concurrency**; tăng khi sender thực sự thiếu parallelism và receiver còn capacity.
- **Batch size** điều khiển **samples/request**; tăng nếu network/request overhead lớn và receiver chịu được payload.
- **Capacity** điều khiển **RAM queue slots mỗi shard**; chọn khoảng **3–10× batch size** ban đầu, không coi là WAL retention.
- **Batch deadline** đánh đổi **độ trễ của partial batches** với request overhead.
- **Retry/backoff/429 policy** giúp chống lỗi tạm thời; không thể khắc phục receiver quota thấp hơn nguồn ingest lâu dài.
- **WAL và age policy** quyết định khả năng hồi phục backlog, nhưng **không lưu mãi** khi receiver outage kéo dài.

Một thay đổi chỉ được coi là tốt khi cải thiện **throughput/freshness và data completeness** mà không tạo thêm **429/5xx, OOM, WAL lag hay data loss**. Hãy benchmark cả sender **và receiver**, giữ nguyên tắc bảo mật, có rollback và kiểm tra dữ liệu **query được ở backend** sau cùng.

### Tài liệu tham khảo chính thức và nơi xác minh

- [Prometheus — Remote write tuning: shards, capacity, batches, WAL, memory và backoff](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration reference: remote_write và queue_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification (kiểm tra trạng thái RC/experimental)](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus — Native histograms and compatibility](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Storage: WAL, head block, compaction và retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Agent mode: khác biệt với server mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Configuration management và relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus — Self-metrics của remote queue manager, nguồn mã](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Prometheus — HTTP API cho kiểm tra read-only](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — promtool check config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Security model và xác thực TLS](https://prometheus.io/docs/operating/security/)
