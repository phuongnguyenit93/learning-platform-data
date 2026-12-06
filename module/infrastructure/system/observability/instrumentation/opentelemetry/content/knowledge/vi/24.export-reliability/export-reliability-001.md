# Các điểm có thể mất dữ liệu từ SDK đến backend

Một span, metric data point hoặc log record được tạo trong ứng dụng Java/Spring Boot chưa có nghĩa dữ liệu đó đã xuất hiện ở backend. Telemetry đi qua nhiều lớp: instrumentation, sampler, SDK processor/reader, exporter, mạng, Collector receiver, processor, queue, exporter downstream và hệ thống lưu trữ. Bất kỳ lớp nào cũng có thể chủ động loại dữ liệu, từ chối dữ liệu, giữ dữ liệu quá lâu hoặc mất dữ liệu khi tài nguyên cạn hay process dừng đột ngột.

Độ tin cậy đường xuất cần được đánh giá từ đầu đến cuối. Retry chỉ giúp với một số lỗi tạm thời; queue chỉ hấp thụ được burst trong giới hạn; batch có thể giảm overhead nhưng làm tăng lượng dữ liệu đang chờ; persistent queue có thể giữ dữ liệu qua một số lần restart nhưng phụ thuộc filesystem và cấu hình. Không có một tùy chọn duy nhất bảo đảm telemetry được giao đúng một lần trong mọi sự cố.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Độ tin cậy đường xuất. Nội dung lần theo các điểm có thể mất traces, metrics và logs từ SDK đến backend, phân biệt drop có chủ đích với mất ngoài ý muốn, giải thích queue/retry/backpressure/shutdown, và xây dựng cách kiểm chứng khả năng phục hồi.

## 1. Nhìn toàn bộ đường đi của telemetry

Một kiến trúc phổ biến gồm ứng dụng instrument bằng OpenTelemetry Java agent hoặc SDK, gửi OTLP đến Collector, sau đó Collector export đến backend:

~~~mermaid
flowchart LR
    A["Instrumentation"] --> B["Sampler"]
    B --> C["SDK processor / reader"]
    C --> D["SDK exporter"]
    D --> E["Network"]
    E --> F["Collector receiver"]
    F --> G["Collector processors"]
    G --> H["Sending queue"]
    H --> I["Collector exporter"]
    I --> J["Backend ingest"]
    J --> K["Storage / query"]
~~~

Dữ liệu có thể mất ở mỗi chặng:

| Chặng | Nguyên nhân có thể | Dấu hiệu cần theo dõi |
|---|---|---|
| Instrumentation | Thư viện chưa được instrument, Context bị mất | Thiếu span/log correlation |
| Sampler | Span/trace bị loại theo policy | Không có trace dù request đã chạy |
| SDK processor | Queue đầy, process bị kill | Dropped spans/log records |
| SDK exporter | Timeout, retry hết hạn, lỗi cấu hình | Export failures |
| Network | DNS, TLS, reset, partition | Connection errors, timeout |
| Collector receiver | Sai protocol, message quá lớn, receiver quá tải | Refused/failed data |
| Collector processor | Filter, sampling, transform hoặc memory pressure | Record bị drop hoặc thay đổi |
| Collector queue | Queue đầy, storage lỗi hoặc disk đầy | Enqueue failures, queue saturation |
| Collector exporter | Retry hết thời gian, backend throttle | Send failures |
| Backend ingest | Quota, validation, tenant hoặc schema rejection | Rejected data |
| Backend storage | Retention, indexing hoặc ingestion pipeline lỗi | Dữ liệu không truy vấn được |

Không phải mọi trường hợp thiếu telemetry đều là mất dữ liệu. Dữ liệu có thể bị sampling/filter có chủ đích, đang chờ trong queue, bị trễ do retry hoặc đã được nhận nhưng chưa hiển thị trong query. Cần xác định trạng thái trước khi kết luận.

## 2. Phân biệt drop có chủ đích, mất dữ liệu và dữ liệu đến trễ

Ba trạng thái này có ý nghĩa vận hành khác nhau:

- **Intentional drop:** sampler, filter hoặc policy loại dữ liệu theo thiết kế.
- **Unintentional loss:** dữ liệu đã được tạo nhưng bị mất do queue overflow, process crash, retry expiry hoặc receiver/backend từ chối.
- **Delayed delivery:** dữ liệu vẫn còn trong queue hoặc đang retry và sẽ đến sau nếu hệ thống phục hồi kịp.

Ngoài ra còn có **duplicate delivery**: client không biết request trước đã được backend ghi nhận hay chưa, retry lại và backend nhận cùng telemetry nhiều lần. Duplicate không phải loss, nhưng có thể làm sai thống kê hoặc tăng chi phí.

| Trạng thái | Ví dụ | Cách xác minh |
|---|---|---|
| Sampling | Trace bị head sampler loại | Kiểm tra sampler decision và sampling rate |
| Filter | Collector drop health-check span | Kiểm tra filter policy và drop counters |
| Loss | SDK queue đầy | Kiểm tra SDK dropped/export failure |
| Delay | Collector exporter đang retry | Kiểm tra queue depth và retry metrics |
| Duplicate | Retry sau timeout khi backend đã nhận batch | So sánh Trace ID/Span ID hoặc record identity |
| Not visible yet | Backend ingest/index/query trễ | Kiểm tra ingest status và indexing lag |

Một hệ thống có sampling đúng policy vẫn có thể bị mất dữ liệu ở tầng export. Không dùng sampling để che giấu exporter đang lỗi; cần đo riêng số lượng được tạo, được sampling, được gửi và bị drop.

## 3. Điểm mất dữ liệu trước exporter: instrumentation và Context

Trước khi bàn đến mạng, cần xác nhận telemetry thực sự được tạo ra.

Các nguyên nhân thường gặp:

- Java agent không instrument thư viện hoặc phiên bản framework đang dùng.
- Manual instrumentation không tạo span cho operation quan trọng.
- Async task không truyền OpenTelemetry Context.
- Log bridge/appender chưa được cấu hình nên log framework không vào Logs pipeline.
- Metric instrument không được ghi hoặc MetricReader chưa collection.
- Exception path bỏ qua đoạn code emit hoặc kết thúc span sai lifecycle.

Với traces, Context bị mất có thể làm span con không gắn với trace cha. Với logs, record có thể vẫn được phát nhưng không có Trace ID/Span ID. Đây là lỗi correlation, không nhất thiết là lỗi exporter.

Kiểm tra source telemetry bằng một request có canary ID trong môi trường test. Xác nhận span/log/metric xuất hiện tại SDK hoặc Collector receiver trước khi điều tra backend.

## 4. Sampling là một điểm loại dữ liệu có chủ đích

Sampler quyết định span/trace nào được ghi và export. Head sampling ở SDK thường đưa ra quyết định khi span bắt đầu; nếu trace bị loại, dữ liệu của span đó có thể không được đưa vào exporter.

Ví dụ cấu hình Java SDK:

~~~java
SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(
            Sampler.parentBased(
                Sampler.traceIdRatioBased(0.10)
            )
        )
        .addSpanProcessor(
            BatchSpanProcessor.builder(exporter).build()
        )
        .build();
~~~

Ví dụ chọn khoảng 10% trace theo ratio, đồng thời tôn trọng sampling decision của parent. Đây là ví dụ minh họa; policy cần dựa trên traffic, mục tiêu chẩn đoán và ngân sách backend.

### 4.1 Head sampling và tail sampling

- Head sampling quyết định sớm tại SDK, giảm số span cần lưu và gửi.
- Tail sampling quyết định sau khi Collector đã nhận các span của trace trong một khoảng chờ, có thể giữ trace lỗi hoặc chậm theo policy.

Tail sampling chỉ có thể quyết định trên dữ liệu Collector thực sự nhận được. Nếu một số span đã mất trên đường từ SDK đến Collector, trace có thể không đầy đủ. Khi dùng nhiều Collector tail-sampling instance, cần trace-aware routing để các span cùng Trace ID đến cùng decision point.

### 4.2 Đừng nhầm sampling với exporter failure

Sampling làm giảm số telemetry theo policy; exporter failure làm giảm số telemetry so với những gì sampler đã quyết định giữ. Hai tỷ lệ cần được quan sát riêng.

Không đặt sampler `always_off` hoặc giảm sampling rate chỉ để giảm queue pressure mà không ghi nhận thay đổi policy. Cách đó làm giảm khả năng điều tra và che lấp nguyên nhân gốc.

## 5. SDK processor và queue trong ứng dụng Java

BatchSpanProcessor giữ các span đã kết thúc trong queue trước khi gửi theo batch. Queue có giới hạn; khi producer tạo span nhanh hơn exporter gửi đi và queue đầy, SDK có thể drop span mới. Queue trong SDK thông thường là bộ nhớ process, không phải durable storage.

Ví dụ cấu hình:

~~~java
BatchSpanProcessor spanProcessor =
    BatchSpanProcessor.builder(otlpSpanExporter)
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(256)
        .setScheduleDelay(5, TimeUnit.SECONDS)
        .setExporterTimeout(10, TimeUnit.SECONDS)
        .build();
~~~

Các tham số thường dùng:

| Tham số | Ý nghĩa | Tác động |
|---|---|---|
| Max queue size | Số span tối đa chờ export | Queue lớn hấp thụ burst nhưng dùng nhiều heap |
| Max export batch size | Số span tối đa trong một batch | Batch lớn giảm số request nhưng tăng payload |
| Schedule delay | Khoảng chờ tối đa trước khi export batch | Delay dài tăng độ trễ |
| Exporter timeout | Giới hạn thời gian export | Quá ngắn gây fail; quá dài giữ tài nguyên lâu |

Tên method/đơn vị cần đồng bộ với OpenTelemetry Java SDK version. Logs có BatchLogRecordProcessor riêng; metrics thường dùng MetricReader theo chu kỳ. Không giả định cấu hình `OTEL_BSP_*` của traces áp dụng cho logs hoặc metrics.

### 5.1 Queue đầy

Khi Collector/backend ngừng nhận dữ liệu, SDK exporter có thể lỗi và BatchSpanProcessor tiếp tục tích lũy span cho đến khi queue đạt giới hạn. Khi đó:

- Span mới có thể bị drop.
- Heap có thể tăng theo queue size và payload.
- Export latency và failure tăng.
- Khi backend phục hồi, queue có thể cần thời gian để drain.

Tăng queue chỉ giúp hấp thụ gián đoạn ngắn. Nếu tốc độ tạo telemetry trung bình vẫn cao hơn tốc độ export, queue sẽ tiếp tục đầy. Cần xử lý throughput, sampling, payload size hoặc capacity downstream.

## 6. Exporter retry và timeout ở phía SDK

Exporter có thể gặp lỗi tạm thời như UNAVAILABLE, timeout hoặc server throttling. OTLP quy định hành vi retry cho các lỗi retryable; implementation và cấu hình SDK quyết định chi tiết backoff, retry window và timeout. Không phải mọi lỗi đều nên retry.

| Lỗi | Diễn giải thường gặp | Hướng xử lý |
|---|---|---|
| UNAVAILABLE | Receiver/backend tạm thời không sẵn sàng | Retry có backoff |
| DEADLINE_EXCEEDED | Request vượt deadline | Kiểm tra latency, timeout và capacity |
| RESOURCE_EXHAUSTED | Quota hoặc giới hạn message/tài nguyên | Phân biệt rate limit với message quá lớn |
| UNAUTHENTICATED / PERMISSION_DENIED | Credential hoặc quyền truy cập sai | Sửa authentication/authorization |
| INVALID_ARGUMENT | Payload hoặc cấu hình không hợp lệ | Sửa dữ liệu/cấu hình, không retry vô hạn |
| DNS/TLS error | Endpoint hoặc trust chain lỗi | Sửa network/certificate |

Retry có thể giúp vượt qua lỗi tạm thời nhưng không tạo ra bảo đảm exactly-once. Nếu backend đã nhận batch nhưng response bị mất trên mạng, client có thể retry cùng batch. Backend có thể thấy duplicate tùy semantics và khả năng deduplication.

### 6.1 Exponential backoff và giới hạn retry

Backoff tăng khoảng cách giữa các lần retry, giúp tránh tạo bão request khi backend vừa phục hồi. Retry cần có giới hạn thời gian hoặc số lần phù hợp. Nếu retry window hết hạn, batch có thể bị bỏ và SDK tiếp tục với dữ liệu mới.

Không đặt retry vô hạn nếu queue có giới hạn. Queue bị chiếm lâu có thể khiến telemetry mới bị drop và kéo dài quá trình phục hồi.

### 6.2 Retry không sửa được lỗi vĩnh viễn

Các lỗi như sai endpoint, certificate không tin cậy, token hết hạn, message vượt giới hạn hoặc payload không hợp lệ sẽ tiếp tục thất bại nếu không thay đổi điều kiện. Kiểm tra status code và error details trước khi tăng retry.

## 7. Mạng và OTLP receiver của Collector

Sau SDK exporter, dữ liệu đi qua network đến OTLP receiver. Các điểm có thể thất bại:

- DNS không phân giải được service name.
- Network policy/firewall chặn port.
- Receiver bind vào loopback thay vì interface ứng dụng truy cập.
- gRPC/HTTP protocol hoặc port không khớp.
- TLS certificate hết hạn, hostname không khớp hoặc CA thiếu.
- HTTP proxy/gateway giới hạn body.
- gRPC receiver từ chối message quá lớn.
- Receiver quá tải hoặc restart.

Ví dụ Java agent gửi gRPC:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

OTLP/HTTP Protobuf thường dùng cổng 4318 và signal path tương ứng. Kiểm tra endpoint và protocol theo đúng exporter đang dùng.

### 7.1 Receiver từ chối dữ liệu

HTTP 413 hoặc gRPC RESOURCE_EXHAUSTED có thể chỉ ra giới hạn body/message. HTTP 429 hoặc RESOURCE_EXHAUSTED cũng có thể biểu thị throttling/quota. Cần xem response message, receiver logs và cấu hình để phân biệt.

Nếu receiver từ chối request, exporter có thể retry theo status và policy. Payload quá lớn thường không tự nhỏ lại sau retry; cần giảm batch hoặc payload, hoặc điều chỉnh limit có kiểm soát.

### 7.2 Receiver nhận không đồng nghĩa backend đã nhận

Response thành công từ Collector receiver chỉ xác nhận request đã được receiver chấp nhận ở chặng đó. Dữ liệu vẫn có thể bị processor drop hoặc exporter downstream thất bại. Cần theo dõi từng stage và xác nhận cuối tại backend.

## 8. Processor có thể drop hoặc thay đổi dữ liệu

Sau receiver, processors có thể loại bỏ hoặc biến đổi telemetry:

- Filter processor drop spans/metrics/logs theo điều kiện.
- Tail sampling giữ hoặc loại toàn trace theo policy.
- Transform processor có thể thay đổi body/attributes hoặc gặp OTTL errors.
- Attributes/redaction processor có thể xóa fields.
- Memory limiter có thể tạo backpressure hoặc từ chối dữ liệu khi memory pressure cao.
- Routing có thể gửi record đến nhánh khác hoặc default branch.
- Connector có thể chuyển đổi signal và thay đổi số lượng record.

Cần phân biệt biến đổi dự kiến với mất dữ liệu. Ví dụ spanmetrics chuyển một tập spans thành metric data points, nên số lượng đầu ra không bằng số span đầu vào. Filter drop health checks là có chủ đích; filter expression sai có thể drop nhiều hơn dự kiến.

### 8.1 Error mode và dữ liệu chưa được xử lý

Nếu OTTL statement lỗi, error mode quyết định processor tiếp tục, bỏ qua lỗi hay propagate. Với dữ liệu nhạy cảm, việc bỏ qua lỗi có thể khiến record chưa được sanitize tiếp tục đi đến exporter. Với telemetry cần bảo vệ, thiết kế fail-closed có thể phù hợp hơn nhưng cũng có thể làm mất record khi rule lỗi.

Test cả nhánh thành công và lỗi kiểu dữ liệu. Theo dõi transform errors và xác minh output bằng fixture.

## 9. Collector exporter queue và retry

Collector exporter thường có sending queue và retry_on_failure. Queue giúp tách tốc độ receiver khỏi tốc độ backend; retry giúp gửi lại khi lỗi tạm thời.

Ví dụ cấu hình minh họa:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Cấu hình này minh họa persistent sending queue dùng file_storage. Các field và mức hỗ trợ phụ thuộc exporter helper, Collector distribution và version. Hãy kiểm tra config reference của đúng component. Một số exporter có queue/retry khác hoặc không hỗ trợ mọi tùy chọn.

### 9.1 Queue trong memory và persistent queue

| Loại queue | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|
| In-memory | Đơn giản, nhanh | Mất dữ liệu đang chờ khi process/container bị kill |
| Persistent queue | Có thể khôi phục dữ liệu đã ghi ra storage sau restart | Phụ thuộc disk, filesystem, permissions, dung lượng và write behavior |
| Không queue | Ít memory/storage overhead | Backend chậm/lỗi có thể làm export thất bại ngay |

Persistent queue không phải backup vô hạn. Disk đầy, volume mất, corruption, permission sai hoặc queue bị cấu hình sai vẫn có thể làm mất dữ liệu. Kiểm tra volume có tồn tại sau khi container thay thế và có được mount đúng đường dẫn hay không.

### 9.2 Queue size và disk budget

Queue lớn tăng khả năng hấp thụ outage ngắn nhưng cần tính theo throughput và thời gian gián đoạn dự kiến. Ước lượng sơ bộ:

[
	ext{Required capacity} approx
	ext{incoming data rate} 	imes 	ext{outage duration}
]

Nếu đo theo bytes/second, capacity là bytes; nếu đo theo requests/second, capacity là số request. Thực tế cần cộng headroom cho burst, payload size biến thiên và overhead storage.

Không chỉ tăng queue_size mà không theo dõi disk usage, queue utilization và thời gian drain sau phục hồi.

## 10. Backpressure: khi downstream chậm hơn upstream

Backpressure xảy ra khi tốc độ dữ liệu đến lớn hơn khả năng xử lý/export của tầng downstream. Queue sẽ tăng cho đến khi đạt giới hạn. Khi đó hệ thống phải từ chối, drop hoặc làm chậm upstream tùy cơ chế.

~~~mermaid
flowchart TD
    A["SDK tạo telemetry"] --> B["Collector receiver"]
    B --> C["Processor"]
    C --> D["Exporter queue"]
    D --> E{"Queue còn chỗ?"}
    E -->|Có| F["Gửi đến backend"]
    E -->|Không| G["Retry / refuse / drop theo cơ chế"]
    F --> H["Queue drain"]
    G --> I["Theo dõi loss và backpressure"]
~~~

Một số cách giảm backpressure:

- Tăng capacity của backend hoặc Collector exporter.
- Giảm payload không cần thiết.
- Điều chỉnh batch và số consumers.
- Chọn sampling phù hợp với mục tiêu quan sát.
- Tăng queue nếu có đủ memory/disk và outage ngắn là nguyên nhân.
- Scale Collector theo cách giữ được routing/trace affinity cần thiết.

Không tăng đồng thời queue, batch, consumers và retry window mà không đo. Những thay đổi đó có thể làm memory, disk hoặc tải backend tăng đột ngột khi hệ thống phục hồi.

### 10.1 Queue drain sau outage

Khi backend phục hồi, Collector cần gửi backlog đồng thời với telemetry mới. Nếu drain rate chỉ nhỉnh hơn incoming rate, queue sẽ mất nhiều thời gian mới về bình thường. Nếu tăng quá mạnh, backend có thể tiếp tục bị quá tải.

Theo dõi:
- Queue utilization/depth.
- Enqueue failures.
- Export request duration và failure.
- Retry count.
- Collector memory/disk.
- Backend ingest latency và rejection.
- Thời gian queue trở về mức bình thường.

## 11. Shutdown, restart và flush dữ liệu còn chờ

Ứng dụng có thể kết thúc khi SDK vẫn còn spans/log records trong batch queue. Nếu process bị kill ngay, dữ liệu trong memory có thể mất. Collector cũng có thể bị terminate khi exporter queue chưa drain.

Trong Java SDK, gọi `forceFlush()` hoặc `shutdown()` theo lifecycle để yêu cầu processor/exporter đẩy dữ liệu đang chờ. Ví dụ:

~~~java
SdkTracerProvider tracerProvider = /* configured provider */;

// Khi ứng dụng dừng có kiểm soát:
tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
~~~

API cụ thể trả về `CompletableResultCode` và overload timeout có thể thay đổi theo version. Trong Spring Boot, quản lý provider như bean có lifecycle shutdown; tránh tạo nhiều provider hoặc đóng provider trước khi các request đang chạy hoàn tất.

### 11.1 Flush không bảo đảm tuyệt đối

Force flush là yêu cầu flush các processor/exporter đang quản lý; nó không thể bảo đảm backend đã lưu dữ liệu bền vững nếu:
- Network bị ngắt.
- Export timeout.
- Backend đã nhận nhưng chưa commit.
- Queue đầy hoặc exporter đã drop batch.
- Process bị kill -9 trước khi flush hoàn tất.
- Shutdown deadline của orchestrator ngắn hơn thời gian drain.

Cần cấu hình termination grace period phù hợp, dừng nhận request mới, chờ request đang chạy, force flush/shutdown SDK và cho Collector đủ thời gian drain queue.

### 11.2 Kubernetes termination

Khi pod bị terminate:
1. Readiness chuyển sang not-ready để giảm traffic mới.
2. Ứng dụng ngừng nhận công việc mới.
3. Hoàn tất hoặc timeout các request đang xử lý.
4. Flush/shutdown telemetry SDK.
5. Collector sidecar/agent cần đủ thời gian flush queue.
6. Container kết thúc trước termination grace period.

Nếu ứng dụng và Collector chạy ở container riêng, thứ tự shutdown cần được thiết kế theo lifecycle nền tảng. Không giả định sidecar luôn sống đủ lâu sau khi app container dừng hoặc ngược lại; kiểm thử hành vi của runtime/orchestrator đang dùng.

## 12. At-least-once, best-effort và exactly-once

Trong hệ thống telemetry phân tán, retry có thể tạo duplicate khi kết quả của lần gửi trước không rõ. Queue và persistence giúp tăng khả năng giao lại, nhưng không tự tạo semantics exactly-once.

- **Best-effort:** ưu tiên ít overhead; dữ liệu có thể mất khi lỗi hoặc shutdown.
- **At-least-once tendency:** retry và durable queue cố gắng gửi lại cho đến khi thành công hoặc hết policy; có thể có duplicate.
- **Exactly-once:** cần cơ chế deduplication/idempotency và transactional semantics xuyên suốt; không được mặc định OTLP/Collector cung cấp bảo đảm này.

Không diễn giải response thành công ở receiver như cam kết backend đã lưu bền vững. Xác định rõ mỗi chặng xác nhận điều gì và giới hạn của acknowledgement.

### 12.1 Duplicate sau retry

Một tình huống:
1. Collector gửi batch đến backend.
2. Backend ghi batch thành công.
3. Response bị mất trên network.
4. Collector không biết backend đã commit và retry.
5. Backend có thể nhận batch lần hai.

Backend có thể deduplicate theo record identity hoặc không; điều này phụ thuộc sản phẩm và pipeline. Khi tính số lượng logs/metrics hoặc billing, cần biết cách backend xử lý duplicate.

## 13. Reliability khác nhau giữa traces, metrics và logs

Ba signal có đặc điểm và hậu quả mất dữ liệu khác nhau.

| Signal | Điểm cần chú ý | Hậu quả khi mất |
|---|---|---|
| Traces | Sampling, span queue, trace affinity, partial traces | Mất khả năng theo dõi request xuyên dịch vụ |
| Metrics | Collection interval, temporality, aggregation, cardinality | Mất điểm đo hoặc tạo khoảng trống trong time series |
| Logs | Log bridge, batch processor, body size, severity/context | Thiếu sự kiện hoặc mất bằng chứng lỗi chi tiết |

### 13.1 Traces

Trace có thể thiếu một phần nếu một số span bị drop hoặc đi đến Collector khác. Tail sampling cần trace completeness; routing sai có thể làm decision không chính xác. Kiểm tra số span theo trace, dropped spans và sampling policy.

### 13.2 Metrics

Metrics SDK thường export theo MetricReader interval. Khi một lần export thất bại, cách dữ liệu được giữ hoặc được phản ánh trong lần collection tiếp theo phụ thuộc reader, exporter và temporality. Không giả định mọi metric point sẽ được replay như span trong BatchSpanProcessor.

Cần kiểm tra:
- Collection/export interval.
- Export failures.
- Cumulative hay delta temporality.
- Backend ingest gaps.
- Cardinality/series limits.
- Histogram aggregation và bucket consistency.

### 13.3 Logs

Logs có thể đến từ OpenTelemetry Logs API hoặc bridge/appender của SLF4J/Logback/Log4j. Nếu bridge chưa cấu hình, log không bao giờ vào OTLP pipeline. BatchLogRecordProcessor có queue/lifecycle riêng. Kiểm tra dropped records, appender errors, body size và shutdown flush.

## 14. Theo dõi chính đường xuất telemetry

Không thể đánh giá reliability nếu không quan sát exporter và Collector. Cần theo dõi cả dữ liệu nghiệp vụ lẫn telemetry nội bộ của pipeline.

Các chỉ số hữu ích:
- Số spans/log records/data points được tạo hoặc nhận.
- Số spans/log records bị drop ở SDK processor.
- Exporter success/failure count.
- Export duration và retry count.
- SDK/Collector queue utilization và enqueue failures.
- Collector receiver accepted/refused data.
- Collector processor errors/dropped records.
- Collector exporter send failures và queue depth.
- Collector memory, CPU, disk và storage errors.
- Backend ingest/rejection/indexing lag.

Tên metric cụ thể có thể thay đổi theo SDK, Collector version và exporter helper. Dùng internal telemetry của bản triển khai hiện tại, kiểm tra tài liệu component và dashboard tương ứng.

### 14.1 Alert theo triệu chứng và xu hướng

Alert hữu ích:
- Export failures tăng liên tục.
- Queue utilization vượt ngưỡng trong thời gian kéo dài.
- Dropped spans/log records tăng.
- Collector refused data.
- Retry age hoặc queue oldest item vượt SLA.
- Backend rejection/429 tăng.
- Persistent queue disk gần đầy.
- Telemetry volume giảm đột ngột trong khi request rate không giảm.

Không chỉ alert khi queue đã 100%. Cảnh báo sớm theo xu hướng queue tăng giúp xử lý trước khi overflow.

## 15. Kiểm thử khả năng phục hồi

Reliability cần được kiểm tra bằng fault injection trong môi trường test/staging, không chỉ bằng happy path.

| Thử nghiệm | Cách tạo lỗi | Kết quả cần quan sát |
|---|---|---|
| Collector unavailable | Dừng receiver tạm thời | SDK retry/queue, dropped telemetry |
| Backend unavailable | Chặn endpoint downstream | Collector queue/retry và drain sau phục hồi |
| Network partition | Chặn kết nối giữa app và Collector | Export failures, queue saturation |
| Slow backend | Giới hạn tốc độ nhận | Backpressure và queue growth |
| Receiver size limit | Gửi batch lớn hơn limit | RESOURCE_EXHAUSTED/413 và cách xử lý |
| Queue full | Tạo tải lớn hơn throughput | Enqueue failure/drop metrics |
| Process restart | Restart Collector có queue memory/persistent | Khác biệt dữ liệu sau restart |
| Abrupt termination | Kill process trong lúc export | Mức dữ liệu mất so với graceful shutdown |
| Disk full | Làm persistent queue storage hết dung lượng ở môi trường test | Storage error và exporter behavior |
| Invalid credentials | Thu hồi token hoặc certificate | Authentication failure, retry behavior |

### 15.1 Đo loss bằng canary sequence

Phát một dãy canary có ID duy nhất trong test, ví dụ `otel-reliability-0001` đến `otel-reliability-1000`. Ghi lại số ID đã phát, số được Collector nhận và số backend lưu.

Sau mỗi fault:
- Tính ID thiếu.
- Đếm ID trùng.
- Xác định thời gian đến trễ.
- So sánh kết quả giữa memory queue và persistent queue.
- Ghi nhận lỗi và queue metrics cùng thời điểm.

Không dùng dữ liệu nhạy cảm thật cho fault test. Canary nên là synthetic record có thể nhận diện mà không chứa token hoặc thông tin cá nhân.

## 16. Thiết kế reliability theo từng lớp

Một chiến lược thực tế nên đặt bảo vệ ở nhiều lớp:

1. Instrumentation tạo telemetry đúng và giữ Context.
2. Sampling policy có chủ đích, được đo riêng.
3. SDK batch queue đủ cho burst ngắn.
4. Exporter timeout/retry phù hợp với lỗi tạm thời.
5. Network/TLS ổn định và endpoint đúng.
6. Collector receiver có capacity và giới hạn message hợp lý.
7. Processor không drop ngoài policy.
8. Collector exporter queue/retry được cấu hình.
9. Persistent queue dùng storage bền vững nếu yêu cầu recovery cần thiết.
10. Backend có ingest capacity, quota và retention phù hợp.
11. Shutdown lifecycle cho phép flush và drain.
12. Internal telemetry/alerts phát hiện queue growth và data loss.

Không có cấu hình queue/retry nào thay thế được việc kiểm soát lượng telemetry. Nếu tạo dữ liệu nhanh hơn năng lực xử lý trong thời gian dài, hệ thống cuối cùng sẽ phải throttle hoặc drop.

## 17. Checklist đánh giá một đường export

### Ứng dụng và SDK
- [ ] Instrumentation phát đúng signal.
- [ ] Sampling policy được ghi nhận và đo riêng.
- [ ] Batch processor/reader có queue và interval phù hợp.
- [ ] Exporter endpoint, protocol, TLS và credentials đúng.
- [ ] Retry/timeout được hiểu theo SDK version.
- [ ] Dropped spans/log records được quan sát.
- [ ] Shutdown/forceFlush có thời gian hoàn tất.

### Collector
- [ ] Receiver accepted/refused data được theo dõi.
- [ ] Processor drop/filter/sampling đúng policy.
- [ ] Batch/memory limiter không tạo drop ngoài ý muốn.
- [ ] Exporter queue và retry có giới hạn rõ.
- [ ] Persistent queue có volume, permission và disk alert.
- [ ] Backend endpoint và credentials hợp lệ.
- [ ] Queue drain sau outage được đo.

### Backend và end-to-end
- [ ] Ingest quota và rate limit được biết.
- [ ] Rejected data và indexing lag được theo dõi.
- [ ] Duplicate semantics được hiểu.
- [ ] Retention đủ cho mục tiêu vận hành.
- [ ] Fault injection xác nhận loss/delay/duplicate.
- [ ] Có canary để đo dữ liệu thiếu.
- [ ] SLA/SLO telemetry delivery được xác định.

Dữ liệu telemetry có thể mất trước khi đến backend ở sampler, SDK queue, exporter, mạng, Collector receiver, processor, sending queue hoặc backend ingest. Retry và queue làm tăng khả năng phục hồi nhưng có giới hạn; queue trong memory mất khi process bị dừng đột ngột, persistent queue phụ thuộc storage, còn retry có thể tạo duplicate khi kết quả lần gửi trước không rõ. Muốn đánh giá độ tin cậy, hãy đo từng chặng, phân biệt intentional drop với loss/delay, kiểm tra graceful shutdown và fault-injection bằng canary để biết chính xác dữ liệu nào đến backend, dữ liệu nào bị mất và vì sao.