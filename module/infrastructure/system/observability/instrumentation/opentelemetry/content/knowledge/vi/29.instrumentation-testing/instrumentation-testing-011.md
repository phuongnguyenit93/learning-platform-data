# Kiểm tra lấy mẫu, lỗi mạng và khả năng phục hồi

Một cấu hình OpenTelemetry chỉ được xem là đáng tin cậy khi hành vi của nó vẫn đúng trong cả điều kiện bình thường lẫn khi có lỗi. Ứng dụng Java/Spring Boot có thể tạo span đúng nhưng sampler loại dữ liệu ngoài dự kiến; exporter có thể gửi được khi backend khỏe nhưng thất bại khi mạng chập chờn; Collector có thể nhận telemetry nhưng queue đầy hoặc không drain sau khi backend phục hồi. Nếu chỉ kiểm tra một request thành công đến backend, những lỗi này thường chỉ xuất hiện khi production có tải hoặc khi một thành phần ngừng hoạt động.

Kiểm thử cần xác nhận ba điều: sampling giữ đúng loại trace theo policy; lỗi mạng được xử lý bằng timeout/retry/backoff phù hợp; và dữ liệu còn trong queue được xử lý đúng khi hệ thống phục hồi hoặc shutdown. Cần phân biệt dữ liệu bị loại có chủ đích với dữ liệu mất ngoài ý muốn, dữ liệu đến trễ và bản ghi bị gửi lặp. OpenTelemetry không cung cấp bảo đảm exactly-once xuyên suốt SDK, Collector, mạng và backend; test phải phản ánh giới hạn đó.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Kiểm thử đo lường. Nội dung hướng dẫn kiểm thử head/tail sampling, W3C propagation, SDK exporter, OTLP network, Collector retry/queue, persistent storage, graceful shutdown, fault injection và recovery bằng fixture có định danh.

## 1. Mục tiêu và phạm vi kiểm thử

Một bộ kiểm thử instrumentation nên bao phủ các lớp sau:

| Lớp | Điều cần xác nhận | Ví dụ lỗi |
|---|---|---|
| Instrumentation | Span/log/metric được tạo đúng | Thiếu span hoặc sai operation name |
| Context propagation | Trace context đi qua HTTP/async/message | Span downstream thành trace độc lập |
| Sampling | Giữ/drop theo policy | Trace lỗi bị loại |
| SDK processor/exporter | Batch, flush và timeout đúng | Queue SDK đầy hoặc flush không hoàn tất |
| Network/OTLP | Kết nối, TLS, protocol và message limit | Timeout, reset, 401, payload quá lớn |
| Collector | Processor, queue, retry và routing đúng | Drop ngoài ý muốn, queue không drain |
| Backend | Ingest và query đúng | Rejection, duplicate hoặc dữ liệu chưa index |

Không gộp tất cả lỗi thành một bài end-to-end duy nhất. Unit test giúp khoanh vùng logic; integration test xác nhận SDK/Collector kết nối thật; fault-injection test xác nhận hành vi khi dependency hỏng; load test cho biết queue và throughput có đủ capacity không.

### 1.1 Phân biệt kết quả mong đợi

Mỗi test case cần ghi rõ record thuộc trạng thái nào:

- **Kept:** record được sampling policy chọn và được export thành công.
- **Sampled out:** record bị loại theo policy đã định.
- **Delayed:** record đang chờ retry hoặc queue drain.
- **Dropped:** record bị mất do queue đầy, retry hết hạn, shutdown hoặc lỗi khác.
- **Rejected:** receiver/backend từ chối record.
- **Duplicated:** cùng một sự kiện được ingest nhiều hơn một lần.

Không coi số record ở backend luôn phải bằng số record ứng dụng tạo. Sampling, filtering, aggregation và retry có thể làm số lượng thay đổi; expected result phải mô tả rõ từng phép biến đổi.

## 2. Thiết kế test fixture có thể đối chiếu

Dùng dữ liệu synthetic với định danh ổn định để kiểm tra từng boundary. Ví dụ một fixture trace:
- Trace ID xác định.
- Một server span và một child span.
- Một span có status ERROR.
- Một span có duration vượt ngưỡng slow.
- Một log record có cùng Trace ID/Span ID.
- Một metric measurement được ghi trong active span.
- Một canary attribute không nhạy cảm.

Ví dụ bảng fixture:

| Fixture | Trace | Span | Kỳ vọng |
|---|---|---|---|
| `trace-success-001` | Thành công | 2 spans | Theo success sampling policy |
| `trace-error-001` | Có lỗi | 2 spans, một span ERROR | Được giữ theo error policy |
| `trace-slow-001` | Chậm | Duration vượt threshold | Được giữ theo slow policy |
| `trace-parent-drop-001` | Parent unsampled | Child spans | Tôn trọng parent-based policy |
| `trace-async-001` | Có async boundary | Parent/child hoặc link | Context được truyền đúng |
| `trace-network-001` | Gửi khi backend lỗi | Nhiều spans | Đến trễ hoặc drop theo retry window |

Fixture nên chứa một event ID hoặc attribute canary như `test.case.id`. Không dùng dữ liệu khách hàng thật, token hoặc thông tin bí mật trong test telemetry.

### 2.1 Đặt assertion ở nhiều điểm

Ghi lại kết quả tại:
1. Instrumentation trong ứng dụng.
2. SDK processor/exporter.
3. Collector receiver.
4. Collector sau processors.
5. Collector exporter/queue.
6. Backend ingest/query.

Nếu chỉ assert backend có một trace, sẽ khó biết lỗi nằm ở sampler, exporter, receiver, processor hay backend. Dùng test sink hoặc debug exporter trong môi trường cô lập để quan sát output ở từng tầng.

## 3. Unit test instrumentation bằng InMemorySpanExporter

OpenTelemetry Java SDK có thể được kiểm tra mà không cần Collector hoặc backend. Thêm dependency test tương ứng của OpenTelemetry SDK, rồi dùng `InMemorySpanExporter` để giữ các span đã kết thúc.

Ví dụ JUnit minh họa:

~~~java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(Sampler.alwaysOn())
        .addSpanProcessor(SimpleSpanProcessor.create(exporter))
        .build();

OpenTelemetrySdk openTelemetry =
    OpenTelemetrySdk.builder()
        .setTracerProvider(tracerProvider)
        .build();

Tracer tracer = openTelemetry.getTracer("orders-test");

Span parent = tracer.spanBuilder("orders.submit").startSpan();
try (Scope scope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("inventory.reserve").startSpan();
    try {
        child.setAttribute("test.case.id", "trace-success-001");
    } finally {
        child.end();
    }
} finally {
    parent.end();
}

List<SpanData> spans = exporter.getFinishedSpanItems();
assertEquals(2, spans.size());

tracerProvider.close();
~~~

Ví dụ tập trung kiểm tra span lifecycle và parent-child relationship. Trong test thực tế, đặt cleanup trong `@AfterEach` hoặc try/finally để provider luôn được đóng và exporter được reset giữa các test.

### 3.1 Những assertion cơ bản

Với từng span, kiểm tra:
- Span name và SpanKind.
- Trace ID và Span ID hợp lệ.
- Parent Span ID đúng.
- Start/end timestamps và duration hợp lý.
- Attributes bắt buộc có mặt và đúng kiểu.
- Events/links được thêm đúng.
- Status và exception event phù hợp.
- Resource và instrumentation scope đúng.

Không chỉ kiểm tra số span. Hai span có thể tồn tại nhưng sai parent, sai Resource hoặc sai semantic attributes.

### 3.2 Kiểm tra log correlation

Tạo một log trong active span rồi xác nhận LogRecord có Trace ID/Span ID. Nếu test logging qua MDC, kiểm tra MDC trong request và sau khi request hoàn tất để bảo đảm Context cũ không rò sang task/thread kế tiếp. Nếu dùng stdout JSON và Filelog, kiểm tra cả mapping từ JSON fields sang LogRecord trace context.

### 3.3 Kiểm tra metrics

Dùng reader/exporter test phù hợp để thu metric data points. Xác nhận:
- Metric name, type, unit và aggregation.
- Resource identity.
- Attribute dimensions có cardinality kiểm soát.
- Exemplar xuất hiện khi SDK filter/reservoir và Context cho phép.
- Không có Trace ID/Span ID dưới dạng metric labels thông thường.

Metrics có collection cycle riêng; test cần gọi collection/force flush theo API reader thay vì giả định nó xuất ngay khi instrument ghi measurement.

## 4. Kiểm thử head sampling

Head sampler quyết định khi span bắt đầu. Unit test nên xác nhận policy với các trường hợp xác định được:

- `alwaysOn`: giữ span.
- `alwaysOff`: không ghi span.
- `traceIdRatioBased`: chọn trace theo ratio.
- `parentBased`: child tôn trọng sampled decision của parent theo cấu hình.

Với unit test xác định, dùng trực tiếp hai sampler cực trị để xác nhận đường đi của processor/exporter:

~~~java
Sampler keepAll = Sampler.alwaysOn();
Sampler dropAll = Sampler.alwaysOff();

SdkTracerProvider keepProvider = SdkTracerProvider.builder()
    .setSampler(keepAll)
    .addSpanProcessor(SimpleSpanProcessor.create(keepExporter))
    .build();

SdkTracerProvider dropProvider = SdkTracerProvider.builder()
    .setSampler(dropAll)
    .addSpanProcessor(SimpleSpanProcessor.create(dropExporter))
    .build();
~~~

Kỳ vọng: span tạo bởi `keepProvider` được exporter nhận; span tạo bởi `dropProvider` không xuất hiện trong exporter. Hai provider/exporter là hai fixture riêng để kết quả test không lẫn nhau.

Ví dụ cấu hình parent-based sampler:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(sampler)
        .addSpanProcessor(SimpleSpanProcessor.create(exporter))
        .build();
~~~

Ví dụ chọn tỷ lệ 10% cho trace root; con số chỉ để minh họa. Parent-based sampler thường giúp giữ tính nhất quán giữa các service khi trace context được propagate đúng.

### 4.1 Không kiểm tra ratio bằng một trace duy nhất

Với ratio sampler, một trace cụ thể có thể được giữ hoặc loại theo Trace ID. Không viết test kiểu "10% thì cứ 10 request phải có đúng một trace"; sampling không phải round-robin. Với test đơn vị, dùng sampler deterministic hoặc các Trace ID đã biết để kiểm tra decision. Với statistical test, chạy đủ số lượng lớn, đặt tolerance hợp lý và chỉ kiểm tra xu hướng.

### 4.2 Kiểm tra parent sampled và unsampled

Tạo hai parent SpanContext:
- Parent có sampled flag.
- Parent không có sampled flag.

Tạo child span với parent-based sampler và xác nhận child decision tuân theo cấu hình. Test này phát hiện trường hợp mỗi service tự dùng sampler độc lập làm trace bị đứt hoặc thiếu span.

### 4.3 Kiểm tra propagation qua HTTP

Dùng W3C Trace Context propagator để inject và extract header `traceparent`. Test xác nhận:
- Header được inject khi có active span.
- Server side extract đúng Trace ID và Parent Span ID.
- Child span giữ cùng Trace ID.
- Trace flags được xử lý đúng.
- Header không hợp lệ được xử lý theo quy tắc propagator.

Không chỉ assert header tồn tại; parse context và so sánh Trace ID/Span ID để xác nhận nội dung.

## 5. Kiểm thử tail sampling ở Collector

Tail sampling quyết định sau khi Collector nhận span của trace và chờ một khoảng thời gian. Test cần xác nhận policy với trace lỗi, trace chậm, trace bình thường và trace thiếu span.

Ví dụ cấu hình minh họa:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 5s
    num_traces: 10000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: sample-normal
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
~~~

Cấu hình policy và semantics kết hợp phụ thuộc Collector version. Hãy xác nhận schema bằng binary đúng distribution/version và kiểm tra policy composition bằng fixture. Không giả định ví dụ trên giữ trace theo đúng cách mong muốn nếu chưa chạy test.

### 5.1 Kiểm tra trace completeness

Tail sampler cần nhận các span liên quan trước khi ra quyết định. Test:
- Các span đến trong khoảng decision wait.
- Một span đến trễ sau khi decision đã được đưa ra.
- Một span bị mất trên network.
- Các span cùng Trace ID bị gửi đến hai Collector instance.
- Trace có nhiều service và nhiều span.

Với tail sampling, cần trace-aware routing để các span cùng Trace ID đi đến cùng decision point. Nếu các span bị chia giữa các instance, policy có thể quyết định trên trace không đầy đủ.

### 5.2 Kiểm tra decision wait và capacity

Decision wait quá ngắn có thể làm trace chưa hoàn chỉnh; quá dài làm tăng memory giữ trace. Tăng `num_traces` cũng làm tăng memory. Test với:
- Số trace đồng thời thấp và cao.
- Span đến theo thứ tự khác nhau.
- Trace có số span lớn.
- Burst request.
- Collector restart khi còn trace đang chờ quyết định.

Theo dõi memory, decision cache, dropped spans và trace completeness trong thời gian test.

## 6. Kiểm thử exporter và timeout

Exporter cần được test với backend khỏe và backend chậm/lỗi. Các kịch bản:
- Request thành công trong timeout.
- Server phản hồi chậm hơn deadline.
- Connection refused.
- DNS lookup thất bại.
- TLS certificate không hợp lệ hoặc hết hạn.
- HTTP/gRPC protocol không khớp.
- Backend trả 401/403 do credential/quyền sai.
- Backend throttling hoặc resource exhausted.
- Payload vượt message size limit.

Timeout quá ngắn có thể gây lỗi giả khi backend có độ trễ bình thường; timeout quá dài làm giữ tài nguyên và queue lâu. Đặt timeout dựa trên latency thực tế và SLA của đường export.

### 6.1 Phân biệt lỗi retryable và lỗi cấu hình

| Tình huống | Hành vi cần kiểm tra |
|---|---|
| UNAVAILABLE / connection reset | Có retry theo policy và backoff không |
| `DEADLINE_EXCEEDED` / deadline exceeded | Queue có bị giữ quá lâu không |
| RESOURCE_EXHAUSTED / throttling | Có retry khi server cho biết retryable không |
| UNAUTHENTICATED / PERMISSION_DENIED | Có báo lỗi cấu hình và tránh retry vô ích không |
| INVALID_ARGUMENT | Có phát hiện payload/cấu hình sai không |
| TLS validation failure | Có báo lỗi và giữ certificate validation không |
| Message too large | Có giảm batch/payload hoặc báo lỗi rõ không |

Không coi mọi HTTP 429, 5xx hoặc gRPC status là giống nhau. Retry behavior phụ thuộc OTLP exporter, response metadata và component/version. Kiểm tra implementation thực tế và quan sát số lần retry, thời gian backoff, queue age và final failure.

## 7. Fault injection cho lỗi mạng

Dùng test server hoặc proxy cục bộ để chủ động tạo lỗi. Không cần làm hỏng network production.

| Fault | Cách mô phỏng | Kết quả cần xác nhận |
|---|---|---|
| Backend unavailable | Dừng test backend | Export thất bại, queue/retry tăng |
| Connection refused | Đóng port | Lỗi kết nối được ghi nhận |
| Network reset | Reset connection qua proxy test | Retry/backoff theo policy |
| Slow response | Delay acknowledgement | Timeout và queue behavior |
| DNS failure | Dùng hostname test không phân giải | Lỗi endpoint được nhận diện |
| TLS failure | Dùng CA/hostname sai trong test | Handshake fail, không bypass validation |
| 401/403 | Server test trả auth error | Báo credential/permission issue |
| 429/503 | Server test trả throttle/unavailable | Kiểm tra retry policy |
| Oversized payload | Hạ message limit test | Receiver/exporter từ chối có kiểm soát |

Test server nên ghi lại request count, payload identity và thời điểm nhận để đối chiếu retry. Dùng canary IDs, không dùng credential hoặc payload thật.

### 7.1 Kiểm tra phục hồi sau khi backend hoạt động lại

Một kịch bản recovery:
1. Khởi động Collector và backend test.
2. Gửi một tập canary telemetry.
3. Tạm dừng backend.
4. Tiếp tục gửi một lượng telemetry có kiểm soát.
5. Quan sát SDK exporter và Collector queue/retry.
6. Khởi động lại backend.
7. Đo thời gian queue drain.
8. Đối chiếu ID đã phát, ID đã nhận, ID bị thiếu và ID bị lặp.

Expected result cần tính đến sampling/filter và retry expiry. Không yêu cầu mọi record được giao đúng một lần nếu kiến trúc không cung cấp deduplication/idempotency.

~~~mermaid
flowchart TD
    A["Gửi canary telemetry"] --> B["Backend unavailable"]
    B --> C["SDK / Collector retry và queue"]
    C --> D{"Backend phục hồi trước retry expiry?"}
    D -->|Có| E["Queue drain"]
    D -->|Không| F["Record có thể bị drop"]
    E --> G["Đối chiếu ID thiếu và ID trùng"]
    F --> G
~~~

## 8. Kiểm thử SDK batch queue và force flush

BatchSpanProcessor gom span trước khi export. Cần test:
- Batch được gửi khi đủ kích thước.
- Batch được gửi khi schedule delay hết.
- Queue hoạt động khi exporter chậm.
- Queue full có hành vi drop được ghi nhận.
- Force flush gửi dữ liệu còn chờ.
- Shutdown hoàn tất trong deadline.

Ví dụ:

~~~java
BatchSpanProcessor processor =
    BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(256)
        .setMaxExportBatchSize(64)
        .setScheduleDelay(1, TimeUnit.SECONDS)
        .setExporterTimeout(5, TimeUnit.SECONDS)
        .build();

SdkTracerProvider provider =
    SdkTracerProvider.builder()
        .addSpanProcessor(processor)
        .build();

// Sau khi tạo và kết thúc các span:
provider.forceFlush().join(5, TimeUnit.SECONDS);
provider.shutdown().join(5, TimeUnit.SECONDS);
~~~

Các giá trị là cấu hình test minh họa. Kiểm tra API của OpenTelemetry Java SDK version đang dùng. Trong test queue pressure, exporter cần được làm chậm có chủ đích để tạo backlog và xác minh giới hạn.

### 8.1 Queue full

Tạo exporter giả lập chậm hoặc không phản hồi, sau đó phát spans nhanh hơn tốc độ export. Kiểm tra:
- Queue depth đạt ngưỡng.
- Span mới bị drop theo SDK behavior.
- Ứng dụng không tăng heap vô hạn.
- Dropped span metrics/logs xuất hiện nếu SDK cung cấp.
- Khi exporter phục hồi, backlog còn lại được gửi.

Không chỉ tăng queue size để test pass. Mục tiêu là biết rõ điểm bắt đầu mất dữ liệu và giới hạn tài nguyên.

## 9. Kiểm thử Collector queue và retry

Collector exporter có thể dùng sending queue và retry_on_failure. Ví dụ:

~~~yaml
exporters:
  otlp/backend:
    endpoint: backend-test:4317
    sending_queue:
      enabled: true
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 5s
      max_elapsed_time: 30s
~~~

Schema và default behavior phụ thuộc exporter helper/Collector version. Validate bằng đúng binary và đọc internal telemetry của Collector. Test các trường hợp:
- Queue nhận được dữ liệu khi backend tạm unavailable.
- Retry dùng backoff.
- Queue drain sau recovery.
- Retry window hết hạn.
- Queue đầy.
- Exporter bị disable hoặc config sai.
- Nhiều exporter có trạng thái thành công/thất bại khác nhau.

### 9.1 Persistent queue

Nếu cần phục hồi qua Collector restart, có thể dùng file_storage extension làm queue storage:

~~~yaml
extensions:
  file_storage/queue:
    directory: /tmp/otelcol-test-queue

exporters:
  otlp/backend:
    endpoint: backend-test:4317
    sending_queue:
      enabled: true
      queue_size: 1000
      storage: file_storage/queue

service:
  extensions: [file_storage/queue]
~~~

Đây là ví dụ test cục bộ. Trong production, dùng volume bền vững, permission phù hợp, disk alert và bảo vệ dữ liệu lưu trên disk. Persistent queue không bảo đảm chống mất dữ liệu khi disk hỏng, đầy hoặc volume bị xóa.

### 9.2 Test restart

1. Gửi canary vào Collector khi backend đang dừng.
2. Xác nhận queue có dữ liệu.
3. Restart Collector một cách có kiểm soát.
4. Xác nhận queue được khôi phục từ storage.
5. Khởi động backend.
6. Đối chiếu canary đã được export.
7. Lặp lại với memory queue để xác nhận khác biệt.
8. Test disk full/permission error trong môi trường cô lập.

Không giả định restart thành công chỉ vì file queue tồn tại. Kiểm tra exporter thực sự đọc lại và drain dữ liệu.

## 10. Kiểm thử graceful shutdown

Ứng dụng và Collector có thể dừng khi còn telemetry đang chờ. Test:
- Dừng nhận request mới.
- Chờ request đang chạy hoàn tất.
- Gọi `forceFlush()`.
- Gọi `shutdown()`.
- Chờ kết quả đến deadline.
- Đối chiếu số spans/logs/metrics đã export.
- Khởi động lại và xác nhận không còn provider cũ giữ thread/resource.

Với Spring Boot, quản lý lifecycle provider qua bean destroy hook hoặc lifecycle integration. Không đóng provider trước khi request/task đang chạy kết thúc. Nếu orchestrator gửi SIGTERM rồi kill process sau grace period, kiểm tra flush có hoàn thành trước deadline đó không.

### 10.1 Graceful và abrupt termination

So sánh hai kịch bản:
- Graceful shutdown: provider flush và shutdown trước khi process thoát.
- Abrupt termination: process bị kill trước khi flush hoàn tất.

SDK queue trong memory có thể mất khi process bị kill. Collector persistent queue có thể giữ dữ liệu đã được ghi bền vững nhưng không cứu được dữ liệu chưa đến Collector. Test phải phân biệt dữ liệu nằm ở app SDK với dữ liệu nằm ở Collector queue.

## 11. Kiểm thử logs và metrics khi sampling/network lỗi

Không chỉ traces cần test:
- Logs có thể export qua appender/Logs SDK riêng.
- Metrics thường export theo MetricReader interval.
- Một signal có thể hoạt động trong khi signal khác bị lỗi do endpoint hoặc pipeline riêng.

Test cả ba signal:
- Traces được sampling theo policy.
- Logs giữ Trace ID/Span ID khi có active span.
- Metrics giữ Resource và dimensions đúng.
- Export failure của một signal không làm mất signal khác ngoài dự kiến.
- Collector có pipeline riêng và exporter status được theo dõi.
- Metric temporality/aggregation không bị thay đổi ngoài ý muốn sau recovery.

Với metrics, không giả định mọi data point sẽ được replay giống span queue. Cách giữ dữ liệu phụ thuộc reader, temporality, exporter và backend. Xác nhận bằng test data points và timestamp thực tế.

## 12. Kiểm tra duplicate và at-least-once behavior

Khi sender gửi batch nhưng acknowledgement bị mất, retry có thể làm backend nhận lại dữ liệu đã được chấp nhận trước đó. Test nên:
- Tạo event ID/canary ID ổn định.
- Làm mất response sau khi test backend đã ghi record.
- Quan sát sender retry.
- Đếm ID duy nhất và tổng số bản ghi.
- Ghi nhận backend có deduplication hay không.

OpenTelemetry/OTLP không mặc định bảo đảm exactly-once qua mọi chặng. Đặt assertion theo semantics thật của hệ thống:
- Có thể chấp nhận duplicate trong một giới hạn đã biết.
- Có thể deduplicate ở backend nếu sản phẩm hỗ trợ.
- Không được để duplicate âm thầm làm sai business metrics hoặc audit data.

Nếu log/metric là audit record cần bảo đảm riêng, dùng hệ thống audit có semantics phù hợp; không dựa vào telemetry pipeline thay thế.

## 13. Test matrix cho sampling, network và recovery

Một test matrix giúp tránh bỏ sót các trường hợp quan trọng:

| Nhóm | Kịch bản | Assertion chính |
|---|---|---|
| Head sampling | Always on/off | Số span đúng policy |
| Ratio sampling | Nhiều Trace ID | Tỷ lệ nằm trong tolerance |
| Parent-based | Parent sampled/unsampled | Child decision nhất quán |
| Tail sampling | Error/slow/success | Giữ/drop đúng policy |
| Propagation | HTTP traceparent | Trace ID và parent đúng |
| Network | Timeout/reset/DNS/TLS | Lỗi được phân loại, retry có giới hạn |
| Auth | 401/403 | Không retry vô ích vô hạn |
| Throttle | 429/RESOURCE_EXHAUSTED | Backoff và queue behavior đúng |
| Queue | Slow backend/full queue | Không tăng tài nguyên vô hạn |
| Recovery | Backend phục hồi | Queue drain, canary đến đích |
| Persistent queue | Collector restart | Dữ liệu đã persist được đọc lại |
| Shutdown | Graceful/abrupt | Flush trong deadline hoặc loss được đo |
| Duplicate | Ambiguous acknowledgement | Đếm duplicate và xác nhận semantics |
| Metrics/logs | Export từng signal | Resource/context và signal độc lập đúng |

## 14. Đo lường trong khi kiểm thử

Theo dõi cả telemetry của ứng dụng lẫn Collector:
- SDK dropped spans/log records.
- Export success/failure và duration.
- Collector receiver accepted/refused data.
- Processor errors/dropped records.
- Exporter queue size/utilization.
- Enqueue failures.
- Retry count và retry age.
- Persistent queue disk usage/errors.
- Collector memory/CPU.
- Backend ingest/rejection/indexing delay.

Tên metric cụ thể thay đổi theo SDK/Collector version. Dùng internal telemetry của bản triển khai và xác minh metric names trước khi viết alert. Không dùng một dashboard cũ làm bằng chứng rằng component mới đang expose cùng metric.

### 14.1 Đối chiếu số lượng

Ghi số liệu ở từng stage:

| Boundary | Số lượng cần ghi |
|---|---|
| Ứng dụng tạo | Spans/logs/measurements trước sampling |
| Sau sampling | Records được giữ |
| SDK exporter | Export attempts và success/failure |
| Collector receiver | Accepted/refused |
| Collector processors | Kept/dropped/transformed |
| Collector exporter | Sent/failed/enqueued |
| Backend | Ingested/rejected/queried |

Nếu số lượng chênh lệch, giải thích bằng sampling, filter, aggregation hoặc retry. Đừng coi mọi chênh lệch là bug, nhưng cũng không bỏ qua drop không có policy.

## 15. Load test và soak test

Unit/integration test xác nhận logic; load test xác nhận capacity. Tạo traffic gần production về:
- Request rate.
- Số spans/request.
- Attribute/event/link size.
- Tỷ lệ lỗi.
- Log volume.
- Metric cardinality.
- Backend latency.

Tăng tải theo từng mức:
1. Baseline không có telemetry hoặc profile tối thiểu.
2. Sampling và instrumentation dự kiến.
3. Burst ngắn.
4. Backend chậm.
5. Backend unavailable rồi recovery.
6. Soak test kéo dài để phát hiện memory/disk leak.

Đo CPU/heap/GC của ứng dụng, Collector queue, network bytes, backend ingest và dropped telemetry. Không chỉ đo throughput ứng dụng; instrumentation có thể ảnh hưởng latency và resource usage.

### 15.1 Soak test

Chạy đủ lâu để queue, persistent storage và periodic metrics export trải qua nhiều chu kỳ. Theo dõi:
- Queue có tăng liên tục không.
- Memory có trở về baseline sau drain không.
- File storage có tăng không kiểm soát không.
- Exporter retry có giữ connection/thread quá lâu không.
- Log/metric volume có tăng theo thời gian không.
- Shutdown/restart sau soak có hoàn tất không.

## 16. Kiểm thử trong CI và staging

Một cấu trúc pipeline có thể gồm:

- **Unit tests:** span attributes, parent-child, sampler, propagation, log context.
- **Component tests:** SDK processor/exporter và Collector config với test sink.
- **Integration tests:** ứng dụng Spring Boot + Collector + backend giả lập.
- **Fault tests:** network timeout, auth, queue full, restart.
- **Staging tests:** load, canary và dashboard verification.

Giữ test deterministic trong CI. Test statistical sampling có thể chạy riêng hoặc dùng tolerance đủ rộng. Không phụ thuộc vào backend SaaS production để xác nhận mỗi commit; dùng local test collector hoặc fake OTLP server.

### 16.1 Validate Collector config

Dùng đúng Collector distribution/version trong CI:

~~~bash
otelcol-contrib validate --config=./collector-test.yaml
~~~

Validate kiểm tra cú pháp và component/config support; nó không chứng minh retry, queue hoặc recovery hoạt động đúng. Cần chạy integration/fault tests để kiểm tra behavior.

### 16.2 Tránh test flaky

- Dùng timeout có giới hạn và retry assertion có deadline.
- Không dùng sleep cố định dài nếu có thể chờ điều kiện.
- Reset in-memory exporter và test backend giữa các test.
- Dùng port ngẫu nhiên/isolated network.
- Đặt queue size nhỏ trong test queue-full có kiểm soát.
- Dùng Trace ID/event ID cố định cho fixture.
- Tách test statistical khỏi unit test deterministic.
- Đóng provider, server và Collector sau test.

## 17. Quy trình xử lý khi test thất bại

Khi assertion không đạt:
1. Xác định record đã được tạo chưa.
2. Kiểm tra sampling decision.
3. Kiểm tra Context/Trace ID và parent relationship.
4. Kiểm tra SDK queue và exporter result.
5. Kiểm tra network response/status.
6. Kiểm tra Collector receiver và processors.
7. Kiểm tra exporter queue/retry.
8. Kiểm tra backend ingest/query.
9. Phân loại sampled out, delayed, dropped, rejected hay duplicate.
10. Sửa đúng boundary và chạy lại fixture tối thiểu trước khi chạy full matrix.

Không tăng retry, queue hoặc timeout một cách đồng loạt khi chưa xác định lỗi. Thay đổi nhiều biến cùng lúc làm mất khả năng biết nguyên nhân và có thể che lỗi cấu hình vĩnh viễn.

## 18. Checklist nghiệm thu khả năng phục hồi

### Sampling và propagation
- [ ] Always-on/off và ratio sampler được kiểm tra.
- [ ] Parent-based sampling giữ quyết định giữa service.
- [ ] Error/slow trace được giữ theo policy.
- [ ] Tail sampling được test với trace thiếu span và span đến trễ.
- [ ] Trace-aware routing đưa cùng Trace ID đến đúng decision point.
- [ ] W3C traceparent inject/extract đúng.

### Network và exporter
- [ ] Timeout, reset, DNS và TLS failure được test.
- [ ] Auth errors được phân biệt với lỗi tạm thời.
- [ ] Retry/backoff có giới hạn.
- [ ] Message too large được xử lý rõ.
- [ ] Queue full không làm tài nguyên tăng vô hạn.
- [ ] Backend recovery làm queue drain.

### Persistence và shutdown
- [ ] Memory queue và persistent queue được phân biệt.
- [ ] Collector restart test xác nhận dữ liệu đã persist.
- [ ] Disk full/permission failure được test trong môi trường cô lập.
- [ ] Graceful shutdown gọi flush/shutdown.
- [ ] Abrupt termination có mức loss được đo.
- [ ] Kubernetes termination grace period đủ dài.

### Data correctness và operations
- [ ] Canary ID được đối chiếu qua từng boundary.
- [ ] Sampled-out records được phân biệt với lost records.
- [ ] Duplicate behavior được đo và hiểu.
- [ ] Traces, metrics và logs được test riêng.
- [ ] SDK/Collector internal telemetry được theo dõi.
- [ ] Load/soak tests không phát hiện queue/memory/disk growth bất thường.
- [ ] CI validate Collector config và chạy integration/fault tests.

Kiểm tra lấy mẫu, lỗi mạng và khả năng phục hồi cần chứng minh cả policy lẫn hành vi khi có sự cố. Hãy dùng fixture định danh để xác nhận trace nào được giữ, kiểm thử retry/timeout bằng lỗi mạng có kiểm soát, làm đầy queue và phục hồi backend, rồi đo dữ liệu thiếu/trễ/trùng ở từng boundary. Khi test bao phủ SDK, OTLP, Collector và backend, nhóm phát triển sẽ biết rõ telemetry được giữ theo policy nào, mất ở đâu và hệ thống cần bao lâu để phục hồi.