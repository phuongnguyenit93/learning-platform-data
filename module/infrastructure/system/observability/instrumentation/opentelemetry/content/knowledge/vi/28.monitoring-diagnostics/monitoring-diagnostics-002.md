# debug exporter để quan sát dữ liệu ngay tại pipeline

Khi ứng dụng Java/Spring Boot gửi telemetry tới OpenTelemetry Collector, dữ liệu có thể đi qua receiver, nhiều processor rồi mới tới exporter. Nếu backend không hiển thị trace, metric hoặc log như mong đợi, cần biết Collector thực sự nhận được gì và dữ liệu đã thay đổi ra sao trước khi export. `debug` exporter giúp in nội dung telemetry ra log của tiến trình Collector tại điểm cuối pipeline.

`debug` exporter đặc biệt hữu ích trong phát triển, staging và điều tra sự cố có thời hạn. Nó cho phép xem Resource attributes, instrumentation scope, span, metric data point và log record sau các processor đã cấu hình. Tuy nhiên, output của debug exporter không chứng minh backend đã nhận dữ liệu; nó chỉ chứng minh pipeline đã chuyển dữ liệu tới exporter đó. Cần kết hợp với log nội bộ, trạng thái exporter và truy vấn backend để xác định chính xác điểm lỗi.

## 1. `debug` exporter nằm ở đâu trong pipeline?

Một Collector pipeline có các thành phần chính: receiver nhận dữ liệu, processor xử lý dữ liệu theo thứ tự khai báo và exporter chuyển dữ liệu ra ngoài. `debug` là exporter, nên được khai báo ở top-level `exporters` và được tham chiếu trong `service.pipelines.<signal>.exporters`.

```mermaid
flowchart LR
    A[Java Agent / SDK] --> B[OTLP receiver]
    B --> C[Processors]
    C --> D{Exporter fan-out}
    D --> E[debug exporter]
    D --> F[OTLP backend exporter]
    E --> G[Collector stdout / container logs]
    F --> H[Telemetry backend]
```

Khi pipeline tham chiếu cả `debug` và exporter backend, cùng dữ liệu sau chuỗi processor được chuyển tới cả hai nhánh. Debug output cho biết nội dung tại điểm export; backend exporter vẫn chịu trách nhiệm gửi dữ liệu tới hệ thống lưu trữ.

Vị trí này rất quan trọng: debug exporter quan sát dữ liệu sau các processor đứng trước nó. Nếu `filter` đã loại span hoặc `attributes` processor đã xóa một thuộc tính, debug output cũng không còn phần dữ liệu đó. `debug` không phải receiver hoặc processor có thể chèn giữa hai processor trong cùng pipeline.

## 2. Cấu hình tối thiểu

Ví dụ sau nhận OTLP qua gRPC, gom batch rồi in traces ra log Collector:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 1s
    send_batch_size: 256

exporters:
  debug/inspect:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug/inspect]
```

`debug/inspect` là component ID của một debug exporter instance. Phần `debug` xác định loại exporter, còn `inspect` là tên instance để phân biệt nếu có nhiều cấu hình. `verbosity: detailed` yêu cầu in chi tiết dữ liệu; khi chỉ cần xác nhận pipeline có nhận telemetry, có thể chọn mức ít chi tiết hơn.

Ví dụ dùng `debug` exporter hiện hành. Các bản Collector cũ có thể gặp cấu hình `logging` exporter; hãy theo tài liệu của binary đang chạy và ưu tiên `debug` exporter trên các phiên bản hiện hành. Không giả định một component có mặt trong mọi Collector distribution.

## 3. Gửi dữ liệu đồng thời tới debug và backend

Trong thực tế, thường muốn quan sát payload mà vẫn giữ đường export tới backend. Thêm debug exporter vào cùng danh sách exporter của pipeline:

```yaml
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
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  debug/inspect:
    verbosity: detailed
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug/inspect]
```

`insecure: true` chỉ minh họa cho môi trường thử nghiệm có kiểm soát. Production cần TLS và xác thực phù hợp. Nếu backend đang hoạt động, debug exporter bổ sung một nhánh quan sát; nó không thay thế `otlp/backend`.

Một exporter ID chỉ có thể được tham chiếu trong signal mà component hỗ trợ. Debug exporter hỗ trợ traces, metrics và logs trong các bản phân phối có component này. Khi cấu hình pipeline nhiều signal, xác minh component hiện diện trong binary và kiểm tra cấu hình trước khi rollout.

## 4. Chỉ bật debug cho signal cần điều tra

Không nhất thiết in cả ba signal. Nếu đang điều tra việc trace bị thiếu span, chỉ thêm debug exporter vào traces pipeline. Nếu metric histogram có bucket sai, thêm vào metrics pipeline. Nếu log record thiếu trace context, thêm vào logs pipeline.

Ví dụ cấu hình cả ba signal để minh họa:

```yaml
exporters:
  debug/inspect:
    verbosity: normal

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces_backend, debug/inspect]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics_backend, debug/inspect]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs_backend, debug/inspect]
```

Đây là phần `exporters` và `service.pipelines` minh họa; các receiver, processor và backend exporter tương ứng phải được khai báo đầy đủ trong cấu hình triển khai. Khi chỉ điều tra traces, không thêm debug exporter vào metrics và logs vì có thể tạo lượng log lớn không cần thiết.

## 5. Chọn mức verbosity

Debug exporter có các mức verbosity để cân bằng độ chi tiết với lượng log sinh ra. Schema và default cần được xác minh theo phiên bản Collector; các mức thường dùng gồm:

| Mức | Mục đích | Khi nên dùng |
|---|---|---|
| `basic` | Xác nhận dữ liệu và một số thông tin tổng quát | Kiểm tra nhanh xem pipeline có nhận dữ liệu |
| `normal` | Hiển thị thông tin có ích để đọc cấu trúc telemetry | Điều tra thông thường trong staging |
| `detailed` | In nhiều trường và attributes hơn | Điều tra ngắn hạn khi cần xem nội dung cụ thể |

Bắt đầu với mức ít chi tiết, sau đó tăng lên khi cần. `detailed` có thể in nội dung log, span attributes, exception details và các trường khác có dữ liệu nhạy cảm. Không bật mức chi tiết cao trên pipeline production có lưu lượng lớn nếu chưa kiểm soát dữ liệu và lượng log.

## 6. Đọc output của traces

Với traces, debug output giúp xem các thành phần của trace và từng span. Những trường thường cần kiểm tra:

- Resource attributes như `service.name`, `service.version`, `deployment.environment.name`.
- Instrumentation scope name/version.
- Trace ID và Span ID.
- Parent Span ID để kiểm tra quan hệ cha/con.
- Span name, kind, start/end time và status.
- Span attributes, events và links.

Output rút gọn dưới đây chỉ minh họa cấu trúc; định dạng thực tế có thể thay đổi theo phiên bản:

```text
ResourceSpans
  Resource attributes:
    service.name = "order-service"
    service.version = "1.4.2"
  ScopeSpans
    Span
      Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
      Span ID: 00f067aa0ba902b7
      Parent Span ID: 00f067aa0ba902b6
      Name: POST /orders/{orderId}
      Kind: Server
      Status: Error
      Attributes:
        http.request.method = "POST"
        http.route = "/orders/{orderId}"
```

Khi trace bị đứt, so sánh Trace ID giữa các span. Nếu downstream span có Trace ID khác, kiểm tra context propagation ở HTTP client/server, messaging hoặc async boundary. Nếu span không có Parent Span ID như dự kiến, xác định xem đó có phải root span hợp lệ hay context đã bị mất.

Nếu span không xuất hiện trong debug output, kiểm tra Java agent có instrument thư viện đó không, sampler có giữ span không, OTLP exporter có gửi tới đúng receiver không và processor có filter span trước exporter hay không.

## 7. Đọc output của metrics

Với metrics, kiểm tra:

- Resource và instrumentation scope.
- Metric name, description và unit.
- Metric type: Sum, Gauge, Histogram hoặc ExponentialHistogram.
- Temporality và monotonicity đối với Sum.
- Data point attributes.
- Timestamp, start timestamp và value.
- Với Histogram: count, sum, explicit bounds và bucket counts.

Ví dụ output khái niệm:

```text
ResourceMetrics
  Resource attributes:
    service.name = "order-service"
  ScopeMetrics
    Metric
      Name: http.server.request.duration
      Unit: s
      Type: Histogram
      DataPoint
        Attributes:
          http.request.method = "POST"
          http.route = "/orders/{orderId}"
          http.response.status_code = 200
        Count: 120
        Sum: 8.4
        Explicit bounds: [0.1, 0.3, 0.5, 1.0]
        Bucket counts: [35, 50, 20, 10, 5]
```

Các con số chỉ minh họa. Khi kiểm tra histogram, số phần tử `bucket_counts` phải bằng số boundaries cộng một; tổng bucket counts phải bằng count. Kiểm tra unit và temporality trước khi kết luận metric bị sai. Nếu metric có attributes như request ID hoặc user ID, cần sửa instrumentation/cardinality thay vì chỉ dựa vào debug output.

## 8. Đọc output của logs

Với logs, debug output giúp xác nhận log record đã tới Collector và xem Resource, scope, severity, body và trace context.

Các trường cần quan sát:

- Timestamp và observed timestamp.
- Severity number/text.
- Body và log attributes.
- Resource attributes như `service.name`.
- Trace ID và Span ID nếu log được ghi trong context của span.
- Event name nếu instrumentation cung cấp.

Ví dụ khái niệm:

```text
ResourceLogs
  Resource attributes:
    service.name = "order-service"
  ScopeLogs
    LogRecord
      SeverityText: ERROR
      Body: "Payment authorization failed"
      Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
      Span ID: 00f067aa0ba902b7
      Attributes:
        error.type = "payment_declined"
```

Nếu log có body nhưng Trace ID/Span ID trống, kiểm tra logging bridge, MDC integration và việc log được ghi khi span đang active. Nếu log tới Collector nhưng không tới backend, kiểm tra logs pipeline và exporter riêng cho logs.

## 9. Debug exporter khác log nội bộ của Collector

Hai loại output này thường bị nhầm:

| Thành phần | Nội dung được ghi | Cách dùng |
|---|---|---|
| `debug` exporter | Nội dung telemetry được pipeline chuyển tới exporter | Xem span, metric point và log record sau processor |
| Collector internal logs | Sự kiện vận hành của Collector như startup, config, retry, lỗi exporter | Tìm lỗi component, kết nối và vận hành |
| Collector internal metrics | Số liệu về receiver, processor, exporter, queue và runtime | Theo dõi sức khỏe và throughput của Collector |

`service.telemetry.logs.level: debug` điều chỉnh độ chi tiết của log nội bộ Collector; nó không tự in payload traces/metrics/logs. Muốn xem payload, thêm debug exporter. Muốn xem Collector có retry hoặc exporter thất bại, xem internal logs và metrics tương ứng.

Ví dụ cấu hình log level nội bộ (schema có thể thay đổi theo phiên bản):

```yaml
service:
  telemetry:
    logs:
      level: info
```

Chỉ tăng internal log level khi cần và trong thời gian ngắn. Internal logs quá chi tiết cũng có thể tăng dung lượng và che khuất lỗi quan trọng.

## 10. Quan sát output trong Kubernetes

Nếu Collector chạy trong Kubernetes, debug exporter ghi ra stdout/stderr của Collector process tùy logger/runtime. Dùng `kubectl logs` để xem log của Pod:

```bash
kubectl get pods -n observability
kubectl logs -n observability <collector-pod-name> --since=5m
```

Nếu Pod có nhiều container, chỉ rõ container:

```bash
kubectl logs -n observability <collector-pod-name> -c collector --since=5m
```

Với Collector chạy dạng Deployment nhiều replica, xác định Pod nhận traffic trước khi đọc log. Mỗi Pod có thể in một phần telemetry khác nhau. Đừng chỉ đọc một replica rồi kết luận toàn nhóm không nhận dữ liệu.

Nếu cần xem log của Pod đã restart:

```bash
kubectl logs -n observability <collector-pod-name> -c collector --previous
```

`--previous` chỉ có log của container instance trước nếu Kubernetes còn giữ log đó. Log retention phụ thuộc node/container runtime và hệ thống thu thập log của cluster.

## 11. Quy trình điều tra theo từng chặng

Khi telemetry không xuất hiện ở backend, đi theo đường dữ liệu thay vì chỉ xem một log:

1. **Ứng dụng:** xác nhận Java Agent/SDK tạo telemetry và exporter gửi đúng endpoint/protocol.
2. **Receiver:** kiểm tra OTLP receiver đang bật đúng signal và cổng.
3. **Debug exporter:** thêm debug vào signal pipeline để xác nhận dữ liệu đến được cuối chuỗi processor.
4. **Processors:** kiểm tra filter, sampling, transform, attributes và batch có loại hoặc thay đổi dữ liệu không.
5. **Backend exporter:** xem internal logs, retry, queue và export failures.
6. **Backend:** truy vấn theo service, trace ID, metric name hoặc log marker để xác nhận ingest/index.

Nếu debug exporter in ra span nhưng backend không có trace, lỗi có thể nằm ở backend exporter, network, authentication, queue hoặc ingest. Nếu debug exporter không in dữ liệu, kiểm tra từ ứng dụng tới receiver và processor chain. Debug exporter giúp thu hẹp vùng lỗi, nhưng không tự xác định nguyên nhân của mọi chặng.

## 12. Dùng debug exporter để kiểm tra processor

Vì exporter nằm cuối pipeline, output phản ánh dữ liệu sau toàn bộ processor đã khai báo. Ví dụ:

```yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
  filter/drop_health_checks:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/actuator/health"'
  batch:
    timeout: 1s

exporters:
  debug/inspect:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/redact, filter/drop_health_checks, batch]
      exporters: [debug/inspect]
```

Trong output, `user.email` đã bị xóa và span health check đã bị loại. Đây là bằng chứng dữ liệu tới exporter sau processor chain. Nếu muốn so sánh trước và sau một processor, có thể dựng pipeline chẩn đoán riêng trong môi trường thử nghiệm, nhưng cần lưu ý cùng receiver có thể fan-out dữ liệu vào nhiều pipeline và làm tăng xử lý/duplicate output.

Không di chuyển debug exporter vào giữa danh sách `processors`; cấu hình đó không hợp lệ vì exporter không phải processor. Muốn quan sát một điểm khác trong luồng, dùng pipeline riêng hoặc cấu hình thử nghiệm được tách biệt.

## 13. Kiểm tra component và validate cấu hình

Debug exporter phải có trong Collector binary đang chạy. Collector core, Contrib và các distribution tùy biến có tập component khác nhau. Nếu config báo unknown exporter type `debug`, kiểm tra distribution/image và danh sách component trước khi thay đổi pipeline.

Với binary hỗ trợ lệnh validate, kiểm tra file cấu hình trước khi rollout:

```bash
otelcol-contrib validate --config=collector.yaml
```

Tên binary và CLI options phụ thuộc image. Dùng đúng binary đang chạy, ví dụ `otelcol` hoặc `otelcol-contrib`, và kiểm tra trợ giúp của phiên bản đó. Validate cấu hình không chứng minh backend reachable hoặc authentication thành công; cần kiểm tra runtime sau khi khởi động.

Khi triển khai bằng OpenTelemetry Operator, cập nhật `OpenTelemetryCollector` custom resource theo schema của Operator/CRD đang dùng, sau đó xác nhận Collector Pod đã reconcile cấu hình mới. Không giả định thay ConfigMap hoặc custom resource sẽ có hiệu lực nếu Operator quản lý nguồn cấu hình khác.

## 14. Giới hạn output và bảo vệ dữ liệu

Debug exporter có thể in toàn bộ nội dung telemetry được chuyển tới nó. `detailed` có thể làm lộ:

- User ID, email, tenant ID hoặc order ID.
- HTTP headers, query parameters và request attributes.
- Exception message, SQL hoặc payload nghiệp vụ.
- Log body có token, cookie hoặc dữ liệu cá nhân.
- Baggage hoặc attributes do client truyền vào.

Trước khi bật debug:

- Chọn staging hoặc một khoảng điều tra production được phê duyệt.
- Chỉ bật cho signal và pipeline cần thiết.
- Dùng verbosity thấp nhất đáp ứng mục tiêu.
- Redact dữ liệu nhạy cảm trước debug exporter nếu chính sách yêu cầu.
- Giới hạn thời gian bật và dung lượng log retention.
- Hạn chế quyền đọc log Collector.
- Không sao chép output chứa secret vào ticket/chat công khai.
- Tắt debug exporter hoặc giảm verbosity sau khi điều tra.

Nếu cần quan sát dữ liệu trước redaction, chỉ thực hiện trong môi trường kiểm thử với dữ liệu giả hoặc đã được phép xử lý. Không dùng debug exporter như một cách bỏ qua chính sách bảo vệ dữ liệu.

## 15. Tác động hiệu năng và chi phí

In telemetry ra stdout tạo thêm công việc serialize/format, I/O và log ingestion. Khi lưu lượng lớn, debug exporter có thể:

- Tăng CPU của Collector.
- Tăng stdout/stderr volume và disk usage trên node.
- Tăng chi phí hệ thống thu thập container logs.
- Làm log vận hành khó đọc vì payload telemetry chiếm phần lớn.
- Tăng độ trễ hoặc gây áp lực I/O cho Collector.
- Làm lộ dữ liệu nếu log được chuyển tới hệ thống có quyền truy cập rộng hơn.

`verbosity: detailed` đặc biệt tốn kém với traces có nhiều span/events/attributes, metrics có nhiều data points và logs có body lớn. Không để debug exporter là nhánh export thường trực trong production trừ khi có mục tiêu, giới hạn và retention được thiết kế rõ.

## 16. Debug exporter không thay thế health check

Debug exporter cho biết pipeline đã đưa telemetry tới exporter. Nó không cho biết Collector có sẵn sàng nhận traffic, queue còn dung lượng hay backend đang khỏe.

| Câu hỏi | Công cụ/chỉ dấu phù hợp |
|---|---|
| Collector process đã khởi động? | Container/Pod status và internal logs |
| Collector có sẵn sàng nhận traffic? | Health check extension/probe phù hợp |
| Receiver có nhận telemetry? | Receiver internal metrics/logs và debug output |
| Processor có làm thay đổi dữ liệu? | Debug exporter sau processor chain |
| Exporter có gửi thành công? | Exporter internal metrics/logs, queue/retry và backend |
| Backend đã ingest/index? | Query trực tiếp backend |

Health check extension, zPages hoặc internal telemetry có schema và mức hỗ trợ tùy distribution/version. Dùng chúng cho mục tiêu vận hành tương ứng; không coi việc thấy debug output là bằng chứng toàn bộ Collector khỏe mạnh.

## 17. Ví dụ chẩn đoán trace thiếu span

Giả sử request từ `order-service` gọi `inventory-service`, nhưng backend chỉ hiển thị span phía order. Có thể thêm debug exporter tạm thời vào traces pipeline:

```yaml
exporters:
  debug/trace_check:
    verbosity: detailed
  otlp/traces_backend:
    endpoint: traces-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces_backend, debug/trace_check]
```

Gửi một request thử nghiệm và kiểm tra:

1. Có server span của `order-service` không?
2. Span có trace ID và span ID hợp lệ không?
3. Có client span gọi inventory không?
4. Có server span từ `inventory-service` trong cùng trace ID không?
5. Nếu thiếu span, edge Collector nào nhận request và tail sampler/filter có loại span không?
6. Nếu debug có đủ span nhưng backend thiếu, kiểm tra exporter/ingest phía sau.

Nếu hai service gửi tới hai Collector khác nhau, debug output ở một instance chỉ phản ánh dữ liệu instance đó nhận. Cần xem đúng Pod/replica và đúng tầng Collector trong topology.

## 18. Ví dụ chẩn đoán metric histogram sai

Giả sử dashboard hiển thị request duration luôn bằng 0 hoặc p95 không hợp lý. Dùng debug exporter ở metrics pipeline để kiểm tra:

- Metric name có đúng instrument mong muốn không?
- Unit có phải giây hay millisecond?
- Metric type có phải Histogram không?
- Count và sum có tăng theo request không?
- Explicit bounds có đúng thứ tự và đúng đơn vị không?
- Bucket counts có tổng bằng count không?
- Attributes có route template và status code đúng không?
- Temporality có phù hợp với backend/query không?

Nếu debug output cho thấy dữ liệu đúng nhưng dashboard sai, chuyển sang kiểm tra exporter mapping, backend histogram representation, query và aggregation. Nếu dữ liệu sai ngay trong debug output, quay lại SDK View, instrument name/unit, Resource và attributes ở ứng dụng.

## 19. Ví dụ chẩn đoán log không có trace context

Nếu log record tới Collector nhưng Trace ID/Span ID rỗng:

1. Kiểm tra log được ghi trong lúc span có active context hay không.
2. Kiểm tra Java Agent hoặc logging bridge có inject trace context vào log record/MDC không.
3. Kiểm tra log appender/encoder có giữ trace fields không.
4. Kiểm tra OTLP logs exporter có gửi trace context không.
5. Kiểm tra Collector logs pipeline có transform/filter xóa trường không.
6. Dùng debug exporter để xem LogRecord sau processor chain.

Nếu Trace ID có trong debug output nhưng backend không hiển thị, kiểm tra mapping/index của backend. Nếu ID đã mất trước debug exporter, điều tra ở ứng dụng hoặc processor.

## 20. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có output từ debug exporter | Exporter chưa được khai báo/tham chiếu hoặc pipeline không nhận dữ liệu | Kiểm tra component ID, signal pipeline và receiver |
| Config báo unknown exporter `debug` | Binary không chứa component hoặc distribution không đúng | Dùng distribution có debug exporter và validate lại |
| Chỉ traces có output | Debug chỉ được thêm vào traces pipeline | Thêm vào metrics/logs pipeline nếu cần |
| Debug có dữ liệu nhưng backend trống | Backend exporter lỗi, auth/network/queue hoặc backend ingest | Kiểm tra exporter internal logs/metrics và truy vấn backend |
| Span mất attributes | Processor trước debug đã xóa/đổi thuộc tính | Kiểm tra thứ tự processor và cấu hình transform/redaction |
| Span bị thiếu | Filter/sampling/upstream SDK hoặc receiver path | So sánh output theo từng tầng và kiểm tra sampler/filter |
| Log Collector quá nhiều | Verbosity detailed hoặc bật nhiều signal | Giảm verbosity, giới hạn signal và tắt sau điều tra |
| Không thấy debug output qua `kubectl logs` | Đọc nhầm Pod/container hoặc log driver/retention | Xác định đúng replica, container và khoảng thời gian |
| Output chứa dữ liệu nhạy cảm | Debug exporter in toàn bộ attributes/body | Redact trước export, giới hạn quyền và tắt debug |
| Collector chậm sau khi bật debug | CPU/stdout I/O/log ingestion tăng | Giảm mức chi tiết, thời gian bật và phạm vi pipeline |
| Không xác định được lỗi trước hay sau processor | Debug chỉ ở cuối pipeline | Dùng pipeline chẩn đoán riêng trong staging và lưu ý fan-out |

## 21. Quy trình bật và tắt debug có kiểm soát

1. Xác định signal và câu hỏi cần trả lời.
2. Chọn đúng Collector instance/replica nhận telemetry.
3. Kiểm tra binary có debug exporter và cấu hình hợp lệ.
4. Thêm debug exporter vào đúng pipeline, giữ backend exporter nếu cần.
5. Chọn verbosity thấp nhất đáp ứng nhu cầu.
6. Redact dữ liệu nhạy cảm trước điểm debug.
7. Apply config và xác nhận Collector đã reconcile/restart thành công.
8. Gửi một request hoặc marker thử nghiệm.
9. Đọc đúng Pod/container logs và đối chiếu Trace ID/metric name/log marker.
10. Kiểm tra backend exporter và backend riêng biệt.
11. Ghi lại kết quả cần thiết, không lưu secret hoặc payload nhạy cảm.
12. Gỡ debug exporter hoặc giảm verbosity, rollout lại và xác nhận log volume trở về bình thường.

Nếu cấu hình được quản lý bằng GitOps hoặc Operator, cập nhật nguồn cấu hình chính thức; thay đổi trực tiếp trong Pod có thể bị reconcile ghi đè. Sau khi điều tra, xóa thay đổi khỏi cấu hình quản lý để debug không vô tình được bật lại ở lần rollout sau.

## 22. Checklist production

- [ ] Debug exporter chỉ được bật khi có mục tiêu điều tra rõ ràng.
- [ ] Đã xác minh binary có component `debug`.
- [ ] Exporter ID được khai báo và tham chiếu đúng signal pipeline.
- [ ] Đã hiểu output phản ánh dữ liệu sau processor chain.
- [ ] Backend exporter vẫn được cấu hình nếu cần tiếp tục export thật.
- [ ] Verbosity thấp nhất đáp ứng nhu cầu.
- [ ] Dữ liệu nhạy cảm được redact hoặc không được đưa vào output.
- [ ] Quyền đọc Collector/container logs được giới hạn.
- [ ] Đã giới hạn signal, replica và thời gian bật debug.
- [ ] Đã kiểm tra log volume, CPU, memory và stdout I/O.
- [ ] Đã phân biệt debug output với internal logs/metrics và backend ingest.
- [ ] Có quy trình tắt debug và xác minh cấu hình sau điều tra.

## 23. Nguyên tắc thiết kế

`debug` exporter là công cụ quan sát telemetry tại điểm cuối của Collector pipeline. Khai báo component ở top-level `exporters`, sau đó thêm component ID vào `service.pipelines.<signal>.exporters`. Khi dùng cùng backend exporter, pipeline fan-out dữ liệu đã qua processor tới cả backend và debug output. Debug exporter giúp xem cấu trúc Resource, scope, spans, metric data points và log records để xác định dữ liệu Collector thực sự chuyển tới exporter.

Hãy nhớ output phản ánh dữ liệu sau processor chain và không chứng minh backend đã ingest thành công. Phân biệt debug exporter với internal Collector logs/metrics, chọn đúng Pod/replica, dùng verbosity vừa đủ và bảo vệ dữ liệu nhạy cảm. Bật debug trong phạm vi nhỏ, có thời hạn, đo tác động log volume rồi tắt sau khi điều tra. Kết hợp debug output với receiver/exporter health và truy vấn backend sẽ giúp xác định lỗi nằm ở ứng dụng Java/Spring Boot, Collector pipeline hay hệ thống lưu trữ.
