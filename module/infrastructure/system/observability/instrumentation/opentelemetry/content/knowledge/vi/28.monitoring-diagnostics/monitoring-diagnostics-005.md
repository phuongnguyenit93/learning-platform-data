# Hàng đợi, mức sử dụng bộ nhớ và tình trạng backpressure

Telemetry không đi thẳng từ ứng dụng đến backend trong một bước. Java SDK hoặc Java agent có thể giữ spans trong batch queue; Collector tiếp tục giữ dữ liệu trong receiver, processor và exporter sending queue; backend lại có giới hạn ingestion riêng. Khi một tầng xử lý chậm hơn tầng trước, queue tăng. Nếu backlog kéo dài, memory hoặc disk có thể cạn, exporter bắt đầu retry, receiver từ chối dữ liệu và telemetry có thể bị drop.

Muốn chẩn đoán đúng, cần phân biệt ba hiện tượng: **queue backlog** là dữ liệu đang chờ xử lý; **memory pressure** là process gần chạm giới hạn tài nguyên; **backpressure** là tín hiệu hoặc hành vi khiến upstream giảm tốc, chờ hoặc nhận lỗi vì downstream không thể tiếp tục nhận dữ liệu. Chúng có thể xuất hiện cùng nhau nhưng không đồng nghĩa. Một queue tăng chưa chắc đã có backpressure; memory limiter từ chối dữ liệu chưa chắc khiến ứng dụng upstream tự giảm tải nếu client không retry đúng cách.

## 1. Theo dõi queue trên toàn bộ đường telemetry

Trong ứng dụng Java/Spring Boot, dữ liệu có thể đi qua các tầng sau:

```mermaid
flowchart LR
    A[Business code / instrumentation] --> B[SDK BatchSpanProcessor queue]
    B --> C[OTLP exporter]
    C --> D[Collector receiver]
    D --> E[Processors]
    E --> F[Exporter sending queue]
    F --> G[Exporter workers / network]
    G --> H[Backend ingestion]
```

Mỗi tầng có capacity, đơn vị đo và cách xử lý khi đầy khác nhau:

| Tầng | Dữ liệu được giữ | Đơn vị/capacity thường gặp | Khi quá tải |
|---|---|---|---|
| Java SDK `BatchSpanProcessor` | Spans chờ export | Số spans trong queue | Span mới có thể bị drop khi queue đầy |
| SDK log/metric pipeline | Log records hoặc metric aggregation state | Phụ thuộc SDK processor/reader | Có thể drop, aggregate hoặc chậm theo implementation |
| Collector receiver | Request/batch đang decode và chuyển vào pipeline | Message size, concurrent requests, memory | Từ chối request, trả lỗi hoặc chịu áp lực memory |
| Collector processors | Batch và state đang xử lý | Memory, số traces/records, CPU | Chậm, refuse, drop hoặc tăng latency tùy processor |
| Collector exporter `sending_queue` | Request/batch chờ gửi | Số request/batch queue | Enqueue thất bại hoặc áp dụng overflow behavior đã cấu hình |
| Backend | Request đang ingest, index hoặc persist | Quota, concurrency, ingest rate | Trả lỗi, throttling hoặc tăng ingestion lag |

Queue của `BatchSpanProcessor` và queue của Collector không phải một queue dùng chung. Tăng capacity ở một tầng có thể chỉ chuyển backlog sang tầng kế tiếp. Hãy đo từng tầng và tìm điểm đầu tiên mà tốc độ xử lý thấp hơn tốc độ đầu vào.

## 2. Phân biệt backlog, memory pressure và backpressure

| Hiện tượng | Dấu hiệu | Ý nghĩa |
|---|---|---|
| Queue backlog | Queue size tăng, queue utilization cao, export latency tăng | Dữ liệu đang chờ vì consumer/exporter không theo kịp producer |
| Memory pressure | Heap/RSS tăng, GC dày, memory limiter refuse, container gần OOM | Process thiếu headroom để tiếp tục nhận và xử lý dữ liệu |
| Backpressure | Receiver/exporter trả lỗi hoặc block; upstream retry/chậm gửi; refused counters tăng | Tầng downstream đang yêu cầu upstream giảm tốc hoặc không nhận thêm dữ liệu |
| Data loss | Dropped/refused counters tăng, queue overflow, SDK queue drops | Một phần telemetry không được chuyển tiếp |
| Backend lag | Thời gian từ event đến ingestion tăng | Dữ liệu có thể vẫn đang đi qua queue/retry hoặc bị backend throttle |

Một Collector có thể có queue backlog lớn nhưng memory vẫn ổn nếu queue nằm trên disk. Ngược lại, memory có thể tăng dù exporter queue chưa đầy vì receiver đang decode payload lớn hoặc processor giữ state. Một queue đầy cũng không tự động tạo backpressure hữu hiệu: nếu upstream bỏ qua lỗi hoặc không retry, dữ liệu sẽ mất.

## 3. Queue tăng khi nào?

Backlog thường tăng khi tốc độ đến lớn hơn tốc độ xử lý:

\[
\text{Backlog growth rate} = \text{Arrival rate} - \text{Service rate}
\]

Nếu kết quả dương trong thời gian dài, queue tiếp tục tăng. Nếu service rate lớn hơn arrival rate, queue sẽ giảm. Ví dụ Collector nhận trung bình 8.000 batches/phút nhưng exporter chỉ gửi được 6.000 batches/phút thì backlog tăng khoảng 2.000 batches/phút khi các con số này được đo cùng một đơn vị.

Khi backend phục hồi, queue chỉ drain nếu exporter có capacity dư:

\[
\text{Drain rate} = \text{Service rate} - \text{Arrival rate}
\]

Nếu hệ thống vẫn nhận telemetry ở 6.000 batches/phút và exporter gửi 8.000 batches/phút, backlog chỉ giảm 2.000 batches/phút. Thời gian drain ước tính:

\[
\text{Drain time} \approx \frac{\text{Current backlog}}{\text{Drain rate}}
\]

Các phép tính này cần dùng cùng đơn vị và cửa sổ thời gian. Batch có kích thước khác nhau nên số batch không phản ánh chính xác byte hoặc số spans; hãy theo dõi thêm throughput theo bytes và records nếu có.

## 4. Đọc queue size và queue capacity đúng cách

Queue size cho biết lượng phần tử đang chờ tại thời điểm đo. Queue capacity là giới hạn tối đa. Tỷ lệ sử dụng:

\[
\text{Queue utilization} = \frac{\text{Queue size}}{\text{Queue capacity}} \times 100\%
\]

Ví dụ queue có 750 phần tử trên capacity 1.000 thì utilization là 75%. Tuy nhiên, 75% không tự nó nói rằng hệ thống sắp mất dữ liệu. Cần kết hợp:

- Tốc độ queue tăng hoặc giảm.
- Số lượng phần tử được gửi thành công mỗi giây.
- Kích thước trung bình và phân vị cao của mỗi batch.
- Thời gian queue giữ dữ liệu lâu nhất.
- Retry count và export latency.
- Memory/disk còn trống.
- Tỷ lệ enqueue failures và dropped data.

Queue utilization 90% nhưng đang giảm nhanh sau khi backend phục hồi có thể ít rủi ro hơn queue 40% nhưng tăng liên tục. Alert nên xét cả ngưỡng và tốc độ thay đổi.

## 5. Queue trong Java SDK: BatchSpanProcessor

Java SDK thường dùng `BatchSpanProcessor` để gom spans và export bất đồng bộ. Queue trong processor nằm trong memory của ứng dụng. Nếu exporter chậm, queue tăng; khi đạt `maxQueueSize`, spans mới có thể bị drop. Việc tăng queue chỉ cho phép giữ thêm spans trong một khoảng thời gian, đồng thời làm tăng heap usage.

Ví dụ cấu hình qua environment variables cho Java SDK/autoconfigure:

```bash
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
```

Ví dụ Java builder:

```java
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.export.SpanExporter;
import java.time.Duration;

SpanExporter exporter = createOtlpExporter();

BatchSpanProcessor processor = BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(Duration.ofSeconds(5))
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();
```

Các giá trị chỉ minh họa. Tên property và API builder cần được kiểm tra theo phiên bản Java SDK/agent. Queue lớn hơn làm tăng memory cần thiết; batch quá lớn có thể tạo payload OTLP lớn và gây thêm áp lực ở receiver.

Nếu SDK queue drops tăng nhưng Collector receiver không có refused data, điểm nghẽn có thể nằm ở ứng dụng hoặc exporter client trước khi dữ liệu đến Collector. Kiểm tra export errors, timeout và khả năng kết nối từ từng service.

## 6. Collector memory_limiter và soft limit

`memory_limiter` processor giúp Collector bảo vệ memory budget. Processor kiểm tra mức dùng memory theo chu kỳ và từ chối telemetry khi vượt ngưỡng theo semantics của phiên bản. Việc từ chối có thể tạo backpressure ngược về receiver/client nếu protocol và upstream xử lý lỗi phù hợp.

Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1800
    spike_limit_mib: 300

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

Các con số cần được sizing theo container memory limit và workload. `limit_mib` nên chừa headroom cho Go runtime, networking, exporter và các allocation ngoài phạm vi processor đo. `spike_limit_mib` xác định khoảng dự phòng cho burst theo phiên bản processor; không sao chép giá trị ví dụ vào production mà chưa đo.

Đặt memory limiter sớm trong pipeline để phát hiện memory pressure trước khi các processor tốn tài nguyên giữ thêm dữ liệu. Tuy nhiên, memory limiter không phải giới hạn tổng memory cứng của container và không thay thế Kubernetes memory limit. Nếu container limit quá thấp, process vẫn có thể bị OOMKilled trước khi có đủ thời gian phản ứng.

## 7. Collector exporter sending queue

Exporter helper có thể dùng `sending_queue` để giữ request/batch trước khi gửi đến backend. Queue hữu hạn giúp hấp thụ outage ngắn, còn retry policy xử lý lỗi tạm thời.

Ví dụ:

```yaml
exporters:
  otlp:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 1000
      num_consumers: 10
    retry_on_failure:
      enabled: true
      initial_interval: 2s
      max_interval: 30s
      max_elapsed_time: 5m
```

`queue_size` thường biểu diễn số request/batch trong queue, không phải byte. Một batch có 50 spans và một batch có 5.000 spans có thể cùng chiếm một slot nhưng sử dụng memory khác nhau. `num_consumers` tăng số worker gửi song song; tăng quá cao có thể làm backend quá tải hoặc tăng số kết nối và memory.

Các trường queue, retry, overflow và đơn vị cấu hình thay đổi theo Collector version/exporter. Kiểm tra schema của binary đang chạy. Nếu dùng persistent storage, cần khai báo storage extension và volume đúng cách; queue RAM và queue bền vững có failure characteristics khác nhau.

## 8. Batch processor không phải queue durability

Batch processor gom telemetry theo kích thước hoặc timeout để giảm số lần gọi exporter. Nó không thay thế sending queue và không tự cung cấp persistence qua restart.

```yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

`send_batch_size` là ngưỡng kích hoạt gửi batch; `send_batch_max_size` giới hạn batch size nếu phiên bản hỗ trợ trường này. Batch lớn có thể tăng peak memory và OTLP message size. Batch nhỏ có thể tăng số request và overhead network.

Khi backend chậm, batch processor có thể tiếp tục tạo các batch trong khi exporter queue tích lũy. Để hiểu backlog, theo dõi exporter queue riêng; đừng dùng batch size như chỉ báo duy nhất cho queue health.

## 9. Retry và backpressure ở OTLP

OTLP exporter thường retry một số lỗi tạm thời theo quy tắc của protocol/SDK, chẳng hạn lỗi unavailable hoặc throttling có thể retry. Nhưng retry cần dữ liệu còn trong queue và còn thời hạn retry. Khi queue đầy, client có thể nhận lỗi từ Collector; việc client có retry hay không phụ thuộc SDK/exporter và status trả về.

Backpressure có thể xuất hiện theo chuỗi:

```mermaid
sequenceDiagram
    participant A as Java SDK
    participant C as Collector
    participant Q as Exporter queue
    participant B as Backend
    A->>C: Export OTLP batch
    C->>Q: Enqueue batch
    Q->>B: Send batch
    B-->>Q: Unavailable / throttled
    Note over Q: Queue backlog tăng
    Q-->>C: Retry hoặc queue-full error
    C-->>A: OTLP response/error nếu receiver không thể nhận
    Note over A: Retry/backoff hoặc export failure theo SDK policy
```

Sơ đồ mô tả khả năng tổng quát, không phải mọi lỗi exporter đều truyền ngược ngay đến SDK. Nếu Collector đã nhận và acknowledge một batch nhưng sau đó export thất bại, SDK có thể không còn bản sao để retry; Collector queue/retry sẽ chịu trách nhiệm. Nếu receiver từ chối trước khi nhận, SDK có thể thử lại nếu lỗi retryable. Hãy xác định chính xác acknowledgement boundary trong từng cấu hình.

## 10. Đặt alert theo queue và memory

Alert nên kết hợp mức sử dụng, tốc độ tăng và bằng chứng mất dữ liệu. Một ma trận tham khảo:

| Tín hiệu | Cảnh báo sớm | Cảnh báo nghiêm trọng |
|---|---|---|
| Exporter queue utilization | Cao liên tục hoặc tăng nhanh | Gần capacity kèm enqueue failure |
| Queue growth rate | Arrival rate lớn hơn service rate kéo dài | Backlog không drain sau khi backend phục hồi |
| Collector memory | Tiến gần soft limit | OOM risk, memory limiter refusals tăng mạnh |
| Exporter send failures | Tăng trên baseline | Retry cạn, dropped items tăng |
| SDK span queue drops | Khác 0 hoặc tăng bất thường | Tăng liên tục trên nhiều instance |
| Backend ingestion latency | Tăng theo thời gian | Backend throttle hoặc unavailable |
| Disk queue | Dung lượng tăng nhanh | Volume gần đầy hoặc storage errors |

Ngưỡng cụ thể phụ thuộc SLO và capacity. Không đặt một ngưỡng chung cho mọi service. Alert theo tỷ lệ queue capacity, thời gian backlog tồn tại và tốc độ drop thường hữu ích hơn chỉ cảnh báo một giá trị tuyệt đối.

## 11. Internal metrics cần quan sát

Collector phát internal telemetry về receiver, processor, exporter, queue và process. Một số metric names thường gặp trong các phiên bản Collector gồm:

| Metric family/name thường gặp | Dùng để xem |
|---|---|
| `otelcol_exporter_queue_size` | Số phần tử đang chờ trong exporter queue |
| `otelcol_exporter_queue_capacity` | Capacity của exporter queue |
| `otelcol_exporter_enqueue_failed_*` | Số lần enqueue thất bại theo signal/phiên bản |
| `otelcol_exporter_send_failed_*` | Số lần export/send thất bại |
| `otelcol_receiver_accepted_*` | Số telemetry receiver đã chấp nhận |
| `otelcol_receiver_refused_*` | Số telemetry receiver từ chối |
| `otelcol_processor_refused_*` | Số telemetry processor từ chối |
| Process runtime metrics | Memory, CPU, GC và goroutines của Collector |

Tên chính xác, suffix, labels và trạng thái deprecated có thể thay đổi theo Collector release. Xác minh metric names từ internal telemetry endpoint của đúng binary; không copy dashboard từ phiên bản khác mà không kiểm tra. Theo dõi counter bằng rate/increase thay vì chỉ nhìn tổng số tích lũy.

Với Java SDK, quan sát export errors và SDK telemetry/internal metrics nếu phiên bản/runtime cung cấp. Queue drops ở `BatchSpanProcessor` có thể không xuất hiện dưới cùng tên metric như Collector exporter queue; cần xem log và diagnostics của SDK/agent.

## 12. Chẩn đoán theo triệu chứng

### Queue tăng, memory ổn định

Khả năng cao backend hoặc exporter consumer chậm hơn ingest. Kiểm tra backend latency, retry count, exporter worker concurrency, queue capacity và network. Nếu queue nằm trên disk, memory có thể ổn định trong khi disk utilization tăng.

### Memory tăng, queue không tăng rõ

Kiểm tra payload lớn ở receiver, batch size, processor state, tail sampling `num_traces`, transform/regex, concurrent requests và Go runtime heap. Queue metric không phản ánh mọi object đang nằm trong process.

### Memory limiter refused tăng

Kiểm tra Collector memory limit, container memory limit, burst traffic, processor ordering và thời gian check interval. Xem receiver/client có nhận lỗi và retry không. Nếu refused counter tăng nhưng upstream không giảm tốc, cần điều chỉnh retry/backoff hoặc bảo vệ ingress.

### Exporter queue đầy và send failures tăng

Kiểm tra backend health/quota, endpoint/TLS/auth, network latency, retry duration và consumer count. Tăng queue chỉ khi có memory/disk headroom và outage window cần hấp thụ; đồng thời xử lý nguyên nhân service rate thấp.

### SDK queue drops tăng nhưng Collector queue thấp

Kiểm tra ứng dụng có kết nối đến Collector không, OTLP exporter timeout, batch processor queue size, export errors và shutdown flush. Nghẽn có thể nằm trước Collector.

## 13. Phân tích queue bằng thời gian drain

Ví dụ exporter queue có 60.000 requests đang chờ. Khi backend phục hồi, exporter có thể gửi 5.000 requests/phút, trong khi ingest mới vẫn tạo 2.000 requests/phút. Drain rate là 3.000 requests/phút, nên thời gian drain ước tính khoảng 20 phút.

Nếu ingest mới tăng lên 4.500 requests/phút thì drain rate chỉ còn 500 requests/phút và cần khoảng 120 phút để xóa backlog. Nếu arrival rate bằng hoặc cao hơn service rate, queue không thể drain dù backend đã healthy.

Điều này cho thấy recovery không chỉ là “backend xanh trở lại”. Cần đủ spare capacity để vừa xử lý traffic mới vừa drain backlog. Có thể tạm giảm telemetry không thiết yếu, scale exporter/Collector hoặc backend, nhưng phải tránh scale quá nhanh gây thêm kết nối và áp lực downstream.

## 14. Backpressure có thể ảnh hưởng đến request nghiệp vụ như thế nào?

Telemetry thường được export bất đồng bộ để không giữ request thread chờ backend. Tuy nhiên, khi SDK queue đầy hoặc Collector từ chối liên tục, telemetry có thể bị drop. Nếu ứng dụng dùng synchronous exporter hoặc tự ghi telemetry đồng bộ, lỗi backend có thể làm tăng latency request nghiệp vụ.

Nguyên tắc thiết kế:

- Không gọi OTLP exporter đồng bộ trong business request path.
- Dùng batch/asynchronous processors và queue hữu hạn.
- Giới hạn thời gian flush khi shutdown.
- Đảm bảo telemetry exporter errors không làm request nghiệp vụ thất bại ngoài yêu cầu đã định.
- Không dùng retry vô hạn ở SDK vì có thể giữ tài nguyên ứng dụng và gây retry storm.
- Theo dõi SDK drops để biết khi nào observability bị suy giảm.

Đối với telemetry ingestion service chuyên dụng, có thể chấp nhận backpressure rõ ràng để bảo vệ hạ tầng. Đối với ứng dụng nghiệp vụ, thường cần ưu tiên bảo vệ request và chấp nhận một chính sách drop telemetry có kiểm soát khi hệ thống observability quá tải.

## 15. Shutdown, restart và persistent queue

In-memory queue mất khi process dừng đột ngột. Java SDK nên flush/shutdown provider theo lifecycle ứng dụng trong khoảng thời gian được cấp; Collector cũng cần grace period để drain queue và đóng storage.

Nếu cần giữ dữ liệu qua Collector restart, dùng persistent sending queue với storage extension và volume bền vững. Khi đó cần giám sát cả disk queue và RAM. Persistent queue giảm nguy cơ mất dữ liệu khi process restart nhưng không bảo vệ khỏi disk/volume loss, queue đầy hoặc retention hết.

Trong Kubernetes, bảo đảm volume lifecycle gắn với đúng Collector replica. Không cho nhiều Collector process ghi cùng một file storage directory nếu extension không hỗ trợ multi-writer. Khi rollout, drain pod có kiểm soát và kiểm tra queue trước khi terminate nếu SLO yêu cầu.

## 16. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ nhìn memory, bỏ qua queue | Không thấy backlog tăng trên disk hoặc queue request | Theo dõi queue size/capacity, growth rate và disk usage |
| Chỉ nhìn queue size | Không biết batch nặng hay nhẹ, không thấy memory ở processor | Theo dõi payload bytes, memory, CPU và service rate |
| Tăng queue vô hạn | Memory/disk cạn và recovery kéo dài | Queue hữu hạn, capacity plan và overflow policy |
| Tăng `num_consumers` quá cao | Backend bị dồn tải, nhiều connection và memory | Tăng có kiểm soát theo backend capacity |
| Đặt `memory_limiter` quá sát container limit | OOM xảy ra trước khi limiter phản ứng | Chừa headroom và load test memory profile |
| Nhầm batch size với queue capacity | Đánh giá sai khả năng giữ backlog | Theo dõi batch processor và exporter queue riêng |
| Cho rằng memory limiter tự retry upstream | Dữ liệu bị refused/drop khi client không retry | Kiểm tra OTLP response và SDK retry behavior |
| Queue đầy nhưng không có alert | Mất telemetry âm thầm | Alert enqueue failures, refused và drops |
| Backend phục hồi nhưng queue không giảm | Arrival rate vẫn bằng/cao hơn service rate | Tính drain rate và tăng spare capacity hoặc giảm ingest |
| Chỉ dùng RAM queue khi cần restart durability | Mất backlog khi Collector restart | Persistent storage/PVC hoặc broker theo yêu cầu |

## Checklist vận hành

- [ ] Đo riêng SDK queue, Collector receiver/processors và exporter sending queue.
- [ ] Theo dõi queue size, capacity, utilization, growth rate và drain rate.
- [ ] Đo batch/payload bytes để hiểu chi phí memory thực tế.
- [ ] Theo dõi Collector memory, container limit, GC và OOM events.
- [ ] Đặt `memory_limiter` sớm và chừa headroom dưới container limit.
- [ ] Cấu hình exporter queue hữu hạn, retry/backoff và consumer count phù hợp.
- [ ] Phân biệt enqueue failure, send failure, receiver refusal và SDK queue drops.
- [ ] Kiểm tra OTLP retry/acknowledgement behavior khi receiver từ chối.
- [ ] Tính thời gian drain sau outage và duy trì spare capacity.
- [ ] Cảnh báo trước khi queue hoặc volume đạt capacity.
- [ ] Dùng persistent queue nếu cần giữ dữ liệu qua restart; quản lý PVC đúng cách.
- [ ] Load test backend outage, queue full, memory pressure và graceful shutdown.
- [ ] Bảo đảm telemetry backpressure không làm hỏng request nghiệp vụ ngoài policy.

Queue cho biết dữ liệu đang chờ ở đâu; memory metrics cho biết process còn đủ tài nguyên hay không; backpressure cho biết downstream có đang làm upstream giảm tốc hoặc từ chối dữ liệu không. Theo dõi ba nhóm tín hiệu cùng tốc độ ingest/export sẽ giúp tìm đúng tầng nghẽn, ước lượng thời gian drain và quyết định nên giảm tải, tăng capacity hay thay đổi queue/storage. Với Java/Spring Boot và OpenTelemetry Collector, queue hữu hạn, memory headroom, retry có kiểm soát và cảnh báo dropped/refused data là nền tảng để giữ pipeline ổn định khi backend chậm hoặc gặp outage.
