# CPU, bộ nhớ và lưu trữ cho từng loại xử lý

OpenTelemetry Collector tiêu thụ tài nguyên khác nhau tùy loại dữ liệu, tốc độ ingest và component đang chạy. Receiver Prometheus tốn CPU theo số target và tần suất scrape; `filelog` tốn CPU cho đọc và parse; `k8sattributes` giữ cache metadata; `tail_sampling` giữ trạng thái trace trong bộ nhớ; exporter queue cần RAM hoặc disk để hấp thụ lúc backend chậm. Vì vậy, sizing Collector phải dựa trên workload thực tế và pipeline đang triển khai, không thể chọn một cấu hình CPU/RAM cố định cho mọi service.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot gửi traces, metrics và logs đến Collector để xử lý và export. Bài này hướng dẫn ước lượng CPU, bộ nhớ và lưu trữ theo từng nhóm receiver, processor, connector và exporter; phân biệt batch buffer, tail-sampling state, persistent sending queue và filelog checkpoint; sau đó chuyển số liệu đo được thành resource requests/limits và kế hoạch kiểm thử tải.

## 1. Bắt đầu từ workload, không bắt đầu từ cấu hình máy

Trước khi chọn CPU, RAM hoặc dung lượng disk, hãy mô tả lượng dữ liệu Collector phải xử lý:

- Số spans/giây và kích thước trung bình của span.
- Số metric datapoints/giây, số time series và số lượng attributes/labels.
- Số log records/giây, kích thước trung bình và tỷ lệ log multiline.
- Số Prometheus targets, scrape interval và kích thước response mỗi lần scrape.
- Số ứng dụng/pod gửi OTLP đồng thời và số kết nối đang mở.
- Số pipeline, processor, connector và exporter được kích hoạt.
- Lưu lượng tăng đột biến, thời gian backend có thể gián đoạn và thời gian cần giữ queue.

Ví dụ, hai Collector cùng nhận 20.000 telemetry items/giây có thể cần tài nguyên rất khác nhau. Một pipeline chỉ nhận OTLP rồi batch/export thường nhẹ hơn pipeline phải parse JSON logs, tra Kubernetes metadata, chạy OTTL transform, tail sampling và tạo span metrics.

### 1.1. Đo tốc độ và kích thước dữ liệu

Với mỗi signal, ghi nhận ít nhất:

| Đại lượng | Cách dùng trong sizing |
|---|---|
| Items/second | Ước lượng số lần xử lý và overhead per-record |
| Bytes/second | Ước lượng network throughput và storage backlog |
| Average item size | Ước lượng kích thước batch và queue |
| Peak/average ratio | Xác định headroom cho burst |
| Attribute/label cardinality | Ước lượng cache, aggregation state và backend series |
| Export success rate | Xác định tốc độ queue tăng khi backend chậm |

Đừng chỉ dùng throughput trung bình. Một hệ thống có burst lớn có thể làm đầy queue hoặc tăng bộ nhớ dù trung bình theo phút vẫn thấp. Nên đo cả giờ cao điểm, deploy/restart và các đợt lỗi backend.

## 2. Ba nhóm tài nguyên và cách chúng liên hệ

| Tài nguyên | Bị chi phối bởi | Dấu hiệu thiếu tài nguyên |
|---|---|---|
| CPU | Decode/encode, scrape, parse, OTTL, sampling, compression, TLS | CPU throttling, tăng xử lý trễ, queue tăng |
| RAM | In-flight batches, batch processor, tail sampling, caches, queues trong RAM, runtime | Memory limiter từ chối dữ liệu, GC pressure, OOM/restart |
| Disk | Persistent exporter queues, filelog checkpoints, source log files, temporary storage | Queue không ghi được, disk đầy, filelog đọc lại hoặc mất checkpoint |

Ba tài nguyên có thể thay thế một phần cho nhau nhưng không hoàn toàn. Queue trong RAM dùng bộ nhớ để hấp thụ burst; persistent queue chuyển một phần backlog sang disk nhưng cần I/O và vẫn có giới hạn. Tăng disk không giải quyết CPU thiếu, và tăng RAM không khắc phục backend có throughput thấp kéo dài.

## 3. CPU theo loại receiver

Receiver có chi phí CPU khác nhau tùy cách nhận và chuyển đổi dữ liệu.

| Receiver | Thành phần chi phí CPU | Yếu tố làm tăng tải |
|---|---|---|
| `otlp` | Decode protobuf, xử lý request gRPC/HTTP, tạo pdata và xác thực | Số clients, items/second, payload lớn, TLS, số attributes |
| `prometheus` | Lập lịch scrape, HTTP requests, parse exposition format, chuyển samples | Số targets, scrape interval ngắn, response lớn, nhiều series |
| `filelog` | Đọc file, tách record, parse JSON/regex, multiline recombine | Bytes/second, số dòng, regex phức tạp, stack traces dài |
| `hostmetrics` | Đọc counters/metrics từ hệ điều hành và thiết bị | Số scraper, tần suất scrape, số filesystem/interface/process được theo dõi |
| Receiver khác | Protocol parsing và chuyển đổi dữ liệu riêng | Định dạng, kích thước payload và số nguồn |

### 3.1. OTLP receiver

OTLP receiver nhận telemetry từ Java agent, Spring Boot starter hoặc SDK. CPU phụ thuộc số request, kích thước batch, TLS và số attributes trong payload. Khi nhiều ứng dụng cùng export theo chu kỳ, các batch có thể đến đồng thời và tạo burst.

Để giảm burst:

- Cấu hình batch/export interval ở SDK phù hợp với lưu lượng.
- Dùng Collector agent/gateway topology để phân tán kết nối.
- Tránh gửi attributes không cần thiết hoặc payload log quá lớn.
- Theo dõi receiver accepted/refused và exporter queue để biết điểm nghẽn nằm ở đâu.

### 3.2. Prometheus receiver

Prometheus receiver chủ động scrape target. Ước lượng tải theo số targets, scrape interval, thời gian phản hồi và số samples mỗi lần scrape. Tăng số targets gấp đôi hoặc giảm interval từ 30 giây xuống 15 giây có thể gần như nhân đôi số lần scrape, nhưng CPU thực tế còn phụ thuộc response size và số series.

Nếu nhiều targets có cùng scrape schedule, request có thể dồn vào một thời điểm. Có thể phân bổ scrape interval hoặc dùng sharding để tránh dồn tải. Không giảm interval tùy tiện vì scrape quá thường xuyên có thể tăng tải cho cả Collector lẫn ứng dụng được scrape.

### 3.3. Filelog receiver

Filelog CPU phụ thuộc lượng bytes đọc, số records và parser operators. JSON parser thường có chi phí khác regex parser; regex phức tạp hoặc multiline recombine có thể tốn nhiều CPU khi logs lớn hoặc pattern không phù hợp.

Thực hành tốt:

- Dùng structured JSON một event trên một dòng nếu ứng dụng có thể kiểm soát format.
- Tránh regex backtracking phức tạp.
- Chỉ include các file cần thu thập.
- Kiểm tra file rotation và multiline rule để tránh parser xử lý lại dữ liệu quá mức.
- Theo dõi parse errors và tốc độ đọc file.

## 4. CPU theo loại processor và connector

| Component | CPU profile | Bộ nhớ liên quan |
|---|---|---|
| `memory_limiter` | Thấp, kiểm tra định kỳ | Theo dõi trạng thái bộ nhớ; không phải kho chứa dữ liệu |
| `batch` | Thấp đến vừa, tùy số batch/flush | Giữ records chờ đủ size hoặc timeout |
| `resource` / `attributes` | Thường thấp, thao tác metadata | Có thể tạo thêm attributes và tăng payload |
| `filter` | Từ thấp đến cao theo số điều kiện và độ phức tạp | Thường ít state lâu dài |
| `transform` / OTTL | Phụ thuộc số statements, hàm và kiểu chuyển đổi | Có thể tạo bản sao/giá trị trung gian trong lúc xử lý |
| `k8sattributes` | Tra cứu cache và xử lý association | Cache pod/namespace/node metadata có thể lớn |
| `resourcedetection` | Thường tập trung lúc khởi tạo hoặc theo detector | Lưu metadata phát hiện được |
| `tail_sampling` | Có thể cao do tìm trace, policy evaluation và eviction | Giữ spans của trace chưa ra quyết định |
| `spanmetrics` | Tăng theo spans và số dimension | Giữ aggregation state và histogram buckets |
| `servicegraph` | Phụ thuộc số spans và edge relationships | Giữ trạng thái liên kết service/peer |

Các con số CPU/RAM không thể suy ra chỉ từ tên component. Cần benchmark với payload, policy, cardinality và phiên bản Collector thực tế.

### 4.1. Enrichment và transform

`resource`, `attributes` và các thao tác đơn giản thường rẻ hơn việc parse lại payload hoặc chạy nhiều OTTL statements. Nhưng khi pipeline có nhiều rule, regex, conversion hoặc copy dữ liệu, chi phí tăng theo số records và độ phức tạp biểu thức.

Chỉ chạy enrichment cần thiết. Nếu metadata Kubernetes đã được bổ sung ở agent, không nhất thiết lặp lại cùng thao tác ở gateway trừ khi gateway cần xác thực hoặc chuẩn hóa dữ liệu.

### 4.2. Kubernetes attributes cache

`k8sattributes` cần cache metadata Kubernetes để liên kết telemetry với pod/workload. Bộ nhớ tăng theo số objects được theo dõi, phạm vi namespace và số metadata/labels được trích xuất. RBAC rộng và theo dõi toàn cluster có thể khiến cache lớn hơn cấu hình giới hạn namespace.

Giảm phạm vi bằng namespace filters, chỉ lấy metadata cần thiết và allowlist labels/annotations. Tránh trích xuất toàn bộ labels nếu nhiều giá trị biến động hoặc không phục vụ truy vấn.

### 4.3. Tail sampling

Tail sampling giữ spans trong bộ nhớ cho đến khi đủ điều kiện đưa ra quyết định. RAM phụ thuộc số trace đồng thời, spans mỗi trace, kích thước span và `decision_wait`. Nếu tăng `decision_wait` hoặc lượng trace mới mỗi giây, số trace đang được giữ có thể tăng.

Các tham số như `decision_wait`, `num_traces` và `expected_new_traces_per_sec` cần được đặt dựa trên throughput thực tế. Khi vượt capacity, processor có thể phải eviction hoặc từ chối trạng thái trace theo semantics phiên bản; điều này ảnh hưởng quyết định sampling và tính đầy đủ của trace.

Tail sampling cũng cần CPU để áp dụng policies và tìm trace. Tất cả spans cùng trace phải được route đến cùng sampling instance; tăng replicas mà không có trace-aware routing có thể làm trace bị chia nhỏ.

### 4.4. Spanmetrics và servicegraph

Connector tạo metrics từ traces cần giữ state theo dimension/edge. Cardinality cao làm tăng RAM và CPU aggregation. Ví dụ thêm `user.id`, `order.id` hoặc URL raw vào dimension có thể tạo rất nhiều metric series và làm Collector/backend quá tải.

Chỉ dùng dimensions có tập giá trị giới hạn và có ý nghĩa vận hành, chẳng hạn HTTP method, route template, status class hoặc service name. Kiểm tra số series sau khi bật connector và so sánh trước/sau khi thêm dimension.

## 5. CPU ở exporter và network layer

Exporter cũng tiêu thụ CPU:

- Protobuf encoding và chuyển đổi payload.
- TLS handshake và mã hóa dữ liệu.
- Compression nếu bật.
- Retry/backoff và queue management.
- Kết nối đến nhiều backend hoặc endpoint.

TLS/compression có thể tăng CPU nhưng giảm rủi ro bảo mật hoặc network bandwidth. Đo trên workload thực tế trước khi thay đổi. Không tắt TLS hoặc xác minh chứng thư chỉ để giảm CPU.

Nếu CPU Collector cao nhưng exporter throughput thấp, kiểm tra backend latency, retries, DNS/TLS và queue. Nếu CPU thấp nhưng queue tăng, bottleneck có thể là backend/network thay vì khả năng xử lý của Collector.

## 6. Bộ nhớ: mô hình các vùng dữ liệu đang được giữ

RAM của Collector không chỉ là kích thước batch. Có thể hình dung bộ nhớ cần cho:

1. Go runtime, goroutines, network buffers và component baseline.
2. Dữ liệu đang được receiver xử lý và chuyển qua pipeline.
3. Batch processor buffers.
4. Exporter queues trong RAM.
5. Tail-sampling trace state.
6. Kubernetes/resource detection caches.
7. Spanmetrics/servicegraph aggregation state.
8. Temporary allocations khi parse, transform, encode và export.

Một mô hình ước lượng khái quát:

\[
M_{total} \approx M_{runtime} + M_{inflight} + M_{batch} + M_{queue} + M_{sampling} + M_{cache} + M_{aggregation} + M_{overhead}
\]

Đây là mô hình tư duy, không phải công thức dự đoán chính xác. Các vùng có thể chia sẻ object hoặc cấp phát tạm thời; phải đo peak memory khi tải thực tế.

## 7. Batch buffer và in-flight data

Batch processor giữ dữ liệu cho đến khi đạt điều kiện flush. RAM phụ thuộc số pipeline, số batch đang mở, số records và kích thước record. Ba signal traces/metrics/logs có batch processor riêng, nên không nên chỉ nhìn `send_batch_size` của một pipeline để tính tổng bộ nhớ.

Ví dụ:

```yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

`send_batch_size` là ngưỡng kích hoạt gửi batch, không phải giới hạn cứng kích thước tối đa. `send_batch_max_size` đặt giới hạn tối đa khi được cấu hình. Kích thước byte thực tế còn phụ thuộc attributes, body và encoding.

Batch lớn có thể tăng hiệu quả export nhưng cũng làm tăng RAM và latency. Batch nhỏ làm flush thường xuyên, tăng request overhead. Chọn theo payload size và mục tiêu latency, rồi đo queue và memory.

## 8. memory_limiter và giới hạn container

`memory_limiter` giúp Collector phản ứng trước áp lực bộ nhớ bằng cách từ chối tạm thời dữ liệu khi tiến gần ngưỡng. Nó không thay thế giới hạn RAM của container và không đảm bảo process không bao giờ bị OOM.

Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1400
    spike_limit_mib: 300
```

Nếu container có memory limit 2 GiB, không nên đặt `limit_mib` bằng toàn bộ 2 GiB. Collector còn cần bộ nhớ cho runtime, goroutines, buffers, queues và các cấp phát không được processor tính theo cùng cách. Chừa headroom dựa trên đo đạc peak; không có một tỷ lệ dự phòng cố định đúng cho mọi workload.

Đặt `memory_limiter` sớm trong mỗi pipeline. Theo dõi refused data, memory usage, GC và OOM events. Nếu processor từ chối dữ liệu thường xuyên, xác định nguyên nhân: burst, queue quá lớn, tail sampling, cache, cardinality hoặc backend chậm.

## 9. Exporter queue: RAM hay persistent disk?

Exporter sending queue giữ batch khi backend chưa nhận được ngay. Queue có thể ở memory hoặc dùng storage extension nếu exporter/component hỗ trợ.

| Loại queue | Tài nguyên chính | Hành vi khi restart |
|---|---|---|
| Queue trong RAM | RAM | Thường mất nội dung queue khi process dừng |
| Persistent queue | Disk I/O và dung lượng volume | Có thể tiếp tục từ dữ liệu đã ghi bền vững nếu storage và component hỗ trợ |

Ví dụ persistent queue:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage]
```

Ví dụ là khung cấu hình; schema và khả năng persistent queue phụ thuộc exporter helper/version. Cần mount volume bền vững, cấp quyền ghi cho Collector và đặt cảnh báo dung lượng. Persistent queue không phải kho lưu trữ vô hạn và không bảo đảm exactly-once delivery.

### 9.1. Ước lượng dung lượng queue

Một ước lượng ban đầu cho queue disk:

\[
D_{queue} \approx R_{bytes/sec} \times T_{outage} \times F_{safety}
\]

Trong đó:

- `R_bytes/sec` là tốc độ dữ liệu thực tế được enqueue sau processing/encoding.
- `T_outage` là thời gian backend có thể không sẵn sàng mà hệ thống muốn hấp thụ.
- `F_safety` là hệ số dự phòng cho burst, metadata và biến động payload.

Ví dụ nếu exporter enqueue trung bình 2 MB/s và muốn chịu gián đoạn 10 phút, dữ liệu thô tương đương khoảng 1.2 GB trước khi tính overhead và safety factor. Đây chỉ là ước lượng; đo tốc độ queue trên hệ thống thật và xác nhận disk usage của storage extension.

Nếu queue đầy, exporter có thể từ chối batch hoặc làm backpressure lan ngược về receiver. Cần quyết định rõ ưu tiên: bảo vệ ứng dụng, giữ telemetry lâu hơn hay giới hạn disk.

## 10. Filelog checkpoint khác với durable sending queue

Khi dùng `filelog`, Collector cần lưu offset để biết đã đọc đến đâu trong file. Checkpoint storage giúp receiver tiếp tục theo dõi file sau restart.

Checkpoint chỉ lưu trạng thái đọc file; nó không đồng nghĩa với lưu bền vững nội dung log đã đọc nhưng chưa export thành công. Persistent exporter queue mới là nơi giữ batch đang chờ gửi khi cấu hình được hỗ trợ.

| Storage state | Lưu gì? | Nếu mất storage |
|---|---|---|
| Filelog checkpoint | Offset/identity của file đã đọc | Có thể đọc lại hoặc bỏ qua đoạn file tùy `start_at` và trạng thái file |
| Exporter persistent queue | Batch telemetry đang chờ export | Queue chưa export có thể mất |
| Application log file | Nội dung log nguồn | Có thể mất log nếu rotation/xóa file trước khi Collector đọc |

Không dùng chung khái niệm “persistent storage” cho ba mục đích này. Cần xác định retention, volume và quyền truy cập riêng cho file nguồn, checkpoint và exporter queue.

## 11. Lưu trữ cho filelog và source log files

`filelog` đọc file do ứng dụng hoặc runtime tạo ra. Collector không tự quản lý retention của file nguồn trừ khi có hệ thống khác chịu trách nhiệm. Dung lượng source logs phụ thuộc bytes/second, thời gian giữ file và compression/rotation.

Ví dụ ước lượng dung lượng source logs:

\[
D_{logs} \approx R_{log-bytes/sec} \times T_{retention}
\]

Nếu app ghi 500 KB/s và giữ file 24 giờ, dữ liệu thô khoảng 43.2 GB trước overhead và compression. Cần xác định Collector có đọc nhanh hơn tốc độ ghi trong giờ cao điểm không; nếu không, file có thể bị rotate/xóa trước khi đọc.

Các yếu tố cần tính:

- Tốc độ ghi log trung bình và peak.
- Rotation size/interval và số file giữ lại.
- Tốc độ đọc/parse của Collector.
- Shared volume throughput và IOPS.
- Checkpoint durability.
- Quy tắc xóa file cũ và khả năng Collector bị gián đoạn.

## 12. Disk I/O và contention

Persistent queue và filelog có thể cùng dùng một volume. Filelog đọc tuần tự, còn persistent queue có thể tạo nhiều thao tác ghi/đọc nhỏ tùy storage implementation. Khi volume chậm hoặc IOPS thấp, exporter queue latency tăng và receiver filelog có thể chậm theo.

Nếu workload lớn:

- Tách volume cho source logs và persistent queue khi có contention.
- Chọn storage class/volume có throughput và IOPS phù hợp.
- Theo dõi disk utilization, latency, queue depth và filesystem free space.
- Tránh đặt queue trên filesystem ephemeral nếu cần sống qua reschedule/recreate pod.
- Kiểm tra filesystem permissions và ownership trong container.
- Đặt cảnh báo trước khi volume đầy.

Không chỉ dựa vào dung lượng GB. Một volume còn nhiều dung lượng nhưng IOPS thấp vẫn có thể làm Collector chậm và queue tăng.

## 13. Sizing theo topology: agent, sidecar và gateway

| Topology | Workload | Cách phân bổ tài nguyên |
|---|---|---|
| Agent/DaemonSet | Nhận telemetry từ workloads trên một node, enrich host/Kubernetes metadata | Sizing theo số pods và throughput mỗi node; tránh một agent nhận quá nhiều namespace/node |
| Sidecar | Xử lý telemetry của một pod hoặc ứng dụng | Giới hạn CPU/RAM theo workload; tính overhead nhân lên theo số replicas |
| Gateway | Nhận telemetry từ nhiều nodes/services, sampling hoặc routing tập trung | Sizing theo tổng throughput, queue, tail-sampling state và số kết nối; scale ngang có kiểm soát |

Agent giảm network hops và có thể association theo pod connection IP, nhưng tổng số Collector instances tăng theo node. Gateway giảm số endpoint cần cấu hình ở app nhưng tập trung CPU, RAM, network và queue. Sidecar cô lập workload tốt hơn nhưng làm tăng tổng footprint của cluster.

Nếu dùng tail sampling ở gateway, scale ngang cần trace-aware routing để spans cùng trace đến cùng instance. HPA chỉ dựa CPU có thể không phản ánh tail-sampling memory pressure hoặc queue backlog; nên cân nhắc nhiều tín hiệu capacity.

## 14. Kubernetes requests, limits và replica count

`resources.requests` ảnh hưởng scheduling; `resources.limits` đặt giới hạn container. CPU limit quá thấp có thể gây throttling, làm tăng latency và queue dù node còn CPU. Memory limit quá thấp có thể gây OOMKilled trước khi pipeline kịp backpressure.

Ví dụ Deployment resource block:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "2"
    memory: "2Gi"
```

Các giá trị chỉ là ví dụ minh họa, không phải khuyến nghị sizing chung. Hãy chạy load test và chọn requests gần mức sử dụng ổn định cần đảm bảo; limits cần đủ headroom cho burst nhưng vẫn nằm trong capacity cluster.

Số replicas không nên được quyết định chỉ bằng CPU. Kiểm tra throughput mỗi replica, memory per replica, queue utilization, tail sampling state, số kết nối và khả năng routing. Khi scale gateway, bảo đảm exporter endpoint, load balancing và tail sampling semantics không bị phá vỡ.

## 15. Theo dõi tài nguyên và điểm nghẽn

Theo dõi Collector internal telemetry và metrics của nền tảng. Tên metric có thể thay đổi theo phiên bản, nhưng cần các nhóm tín hiệu:

| Nhóm | Cần quan sát | Dấu hiệu cần điều tra |
|---|---|---|
| CPU | Usage, throttling, per-core saturation | Queue tăng cùng CPU throttling hoặc processor latency |
| Memory | RSS/working set, Go heap, GC, OOM | Memory limiter refused, heap tăng, restart |
| Receiver | Accepted/refused items, scrape errors, parse errors | Ingest rate thấp hơn nguồn gửi hoặc target DOWN |
| Processor | Dropped items, processing errors, tail-sampling traces in memory | Filter/OTTL lỗi hoặc sampling capacity chạm ngưỡng |
| Exporter | Send failures, retries, queue size/capacity | Queue tăng liên tục, backend không theo kịp |
| Disk | Free space, IOPS, latency, write errors | Persistent queue chậm hoặc không ghi được |
| Pipeline | Throughput và end-to-end delay | Backlog tăng hoặc dữ liệu đến backend trễ |

Health endpoint chỉ cho biết trạng thái process/extension theo cách health check được cấu hình; nó không chứng minh exporter không bị lỗi hoặc queue còn capacity.

## 16. Quy trình capacity planning

Một quy trình sizing có thể lặp lại:

1. Đo throughput traces, metrics và logs ở giờ bình thường và peak.
2. Đo average payload size, số attributes, metric series và log parsing complexity.
3. Liệt kê component thực sự được kích hoạt trong từng pipeline.
4. Ước lượng CPU theo receiver, processor, connector, TLS/compression và exporter.
5. Ước lượng RAM cho runtime, in-flight, batch, queue, tail sampling, caches và aggregation state.
6. Ước lượng disk cho persistent queue, filelog checkpoints và source logs theo retention riêng.
7. Chọn topology agent/sidecar/gateway và số replicas ban đầu.
8. Cấu hình memory limiter, batch, queue và storage phù hợp với container/volume limits.
9. Load test với payload thực tế, burst, backend slowdown và restart.
10. Tăng tải cho đến khi xác định bottleneck CPU, RAM, disk, network hoặc backend.
11. Đặt alert cho queue growth, refused/dropped data, memory, CPU throttling và disk usage.
12. Lặp lại sizing sau khi thêm processor, dimension, signal hoặc tăng số ứng dụng.

## 17. Kịch bản kiểm thử tải cần có

| Kịch bản | Điều cần xác nhận |
|---|---|
| Baseline traffic | CPU/RAM ổn định và queue không tăng liên tục |
| Peak burst | Batch và queue hấp thụ burst mà không vượt memory/disk budget |
| Backend chậm hoặc ngắt ngắn | Retry/queue hoạt động và backlog được drain sau phục hồi |
| Backend ngắt dài | Queue capacity và hành vi khi đầy được hiểu rõ |
| Kubernetes API chậm | k8sattributes cache/API errors không làm sụp pipeline |
| Tail sampling bật | RAM theo số trace đang giữ nằm trong capacity |
| Cardinality tăng | spanmetrics/servicegraph không tạo state/series vượt ngưỡng |
| Collector restart | Persistent queue/checkpoint phục hồi theo thiết kế |
| File rotation | filelog không bỏ sót hoặc đọc trùng ngoài dự kiến |
| Scale replicas | Throughput tăng và trace-aware routing vẫn đúng |

Kiểm thử nên dùng dữ liệu đại diện và có giới hạn an toàn. Không tạo OOM hoặc làm đầy production disk để xác định capacity.

## 18. Ví dụ cấu hình Collector có giới hạn tài nguyên và queue

Ví dụ sau minh họa một pipeline traces/metrics/logs có memory limiter, batch và persistent exporter queue:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1400
    spike_limit_mib: 300
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Đây là khung để thảo luận capacity, không phải cấu hình production hoàn chỉnh. Xác nhận exporter hỗ trợ persistent queue, storage extension đúng version, TLS/authentication backend, volume mount và quyền ghi. `limit_mib` phải thấp hơn memory limit của container đủ để chừa headroom cho runtime và overhead; batch/queue values cần benchmark với payload thực tế.

## 19. Những điểm cần ghi nhớ

- Sizing phụ thuộc throughput, payload size, burst, cardinality và component thực sự được kích hoạt.
- OTLP decode, Prometheus scrape, filelog parsing, OTTL, TLS và compression có profile CPU khác nhau.
- Tail sampling, Kubernetes caches, batch, in-memory queues và spanmetrics aggregation là các vùng cần chú ý về RAM.
- `memory_limiter` tạo backpressure nhưng không thay thế container memory limit hoặc bảo đảm không OOM.
- Batch buffer và queue trong RAM mất khi process dừng; persistent queue cần disk và storage extension.
- Filelog checkpoint chỉ lưu offset đọc file; nó khác persistent exporter queue và nội dung source log.
- Ước lượng disk queue từ bytes/second nhân thời gian outage, sau đó cộng overhead/headroom và kiểm chứng thực tế.
- Disk capacity và IOPS/latency đều quan trọng; volume đầy có thể làm queue ngừng ghi.
- Agent, sidecar và gateway có footprint và khả năng scale khác nhau; tail sampling cần trace-aware routing.
- Requests/limits phải dựa trên load test, CPU throttling, memory peak, queue và disk telemetry.
- Theo dõi refused/dropped data, exporter retries, queue growth, memory, CPU và disk để tìm bottleneck.
- Re-size sau khi thêm processor, connector, signal hoặc dimensions có cardinality cao.
